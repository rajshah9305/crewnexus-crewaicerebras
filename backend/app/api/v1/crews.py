from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, delete

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.database import CrewModel, CrewMember, AgentModel, User
from app.schemas.crew import (
    CrewCreate, CrewUpdate, CrewResponse, CrewSummary,
    CrewMemberCreate, CrewMemberResponse, CrewExecutionRequest, CrewExecutionResponse
)
from app.services.crewai_service import CrewAIService
from app.services.monitoring_service import MonitoringService

router = APIRouter()


@router.post("/", response_model=CrewResponse, status_code=status.HTTP_201_CREATED)
async def create_crew(
    crew: CrewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    crewai_service: CrewAIService = Depends()
):
    """Create a new crew"""
    
    # Validate crew configuration
    validation_result = await crewai_service.validate_crew_config(crew.model_dump())
    if not validation_result["is_valid"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"errors": validation_result["errors"]}
        )
    
    # Create crew
    db_crew = CrewModel(
        **crew.model_dump(exclude={"members"}),
        owner_id=current_user.id
    )
    
    db.add(db_crew)
    await db.flush()  # Get crew ID without committing
    
    # Add members
    crew_members = []
    for member_data in crew.members:
        # Verify agent exists and belongs to user
        agent_query = select(AgentModel).where(
            and_(
                AgentModel.id == member_data.agent_id,
                AgentModel.owner_id == current_user.id
            )
        )
        agent_result = await db.execute(agent_query)
        agent = agent_result.scalar_one_or_none()
        
        if not agent:
            # Check if it's a public agent
            public_agent_query = select(AgentModel).where(
                and_(
                    AgentModel.id == member_data.agent_id,
                    AgentModel.is_public == True
                )
            )
            public_agent_result = await db.execute(public_agent_query)
            agent = public_agent_result.scalar_one_or_none()
            
            if not agent:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Agent {member_data.agent_id} not found"
                )
        
        # Create crew member
        crew_member = CrewMember(
            crew_id=db_crew.id,
            agent_id=member_data.agent_id,
            role_in_crew=member_data.role_in_crew,
            order_index=member_data.order_index
        )
        
        db.add(crew_member)
        crew_members.append(crew_member)
    
    await db.commit()
    await db.refresh(db_crew)
    
    # Add members to response
    db_crew.members = crew_members
    
    return db_crew


@router.get("/", response_model=List[CrewSummary])
async def list_crews(
    skip: int = Query(0, ge=0, description="Number of crews to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of crews to return"),
    process_type: Optional[str] = Query(None, description="Filter by process type"),
    is_template: Optional[bool] = Query(None, description="Filter by template status"),
    is_public: Optional[bool] = Query(None, description="Filter by public status"),
    search: Optional[str] = Query(None, description="Search in crew names and descriptions"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List crews with filtering and pagination"""
    
    query = select(CrewModel).where(
        and_(
            CrewModel.owner_id == current_user.id,
            CrewModel.is_public == False
        )
    )
    
    # Add filters
    if process_type:
        query = query.where(CrewModel.process_type == process_type)
    
    if is_template is not None:
        query = query.where(CrewModel.is_template == is_template)
    
    if is_public is not None:
        query = query.where(CrewModel.is_public == is_public)
    
    if search:
        query = query.where(
            and_(
                CrewModel.name.ilike(f"%{search}%"),
                CrewModel.description.ilike(f"%{search}%")
            )
        )
    
    # Add public crews
    public_query = select(CrewModel).where(CrewModel.is_public == True)
    
    # Combine queries
    combined_query = query.union(public_query).offset(skip).limit(limit)
    
    result = await db.execute(combined_query)
    crews = result.scalars().all()
    
    # Add member counts
    crew_summaries = []
    for crew in crews:
        # Get member count
        member_count = await db.scalar(
            select(func.count())
            .select_from(CrewMember)
            .where(CrewMember.crew_id == crew.id)
        )
        
        crew_summaries.append({
            **crew.model_dump(),
            "member_count": member_count or 0
        })
    
    return crew_summaries


@router.get("/templates", response_model=List[CrewSummary])
async def list_crew_templates(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db)
):
    """List public crew templates"""
    
    query = select(CrewModel).where(
        and_(
            CrewModel.is_template == True,
            CrewModel.is_public == True
        )
    ).offset(skip).limit(limit)
    
    result = await db.execute(query)
    templates = result.scalars().all()
    
    # Add member counts
    template_summaries = []
    for template in templates:
        member_count = await db.scalar(
            select(func.count())
            .select_from(CrewMember)
            .where(CrewMember.crew_id == template.id)
        )
        
        template_summaries.append({
            **template.model_dump(),
            "member_count": member_count or 0
        })
    
    return template_summaries


@router.get("/{crew_id}", response_model=CrewResponse)
async def get_crew(
    crew_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a specific crew"""
    
    query = select(CrewModel).where(CrewModel.id == crew_id)
    result = await db.execute(query)
    crew = result.scalar_one_or_none()
    
    if not crew:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crew not found"
        )
    
    # Check access permissions
    if crew.owner_id != current_user.id and not crew.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Load members
    member_query = select(CrewMember).where(CrewMember.crew_id == crew_id)
    member_result = await db.execute(member_query)
    crew.members = member_result.scalars().all()
    
    return crew


@router.put("/{crew_id}", response_model=CrewResponse)
async def update_crew(
    crew_id: UUID,
    crew_update: CrewUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    crewai_service: CrewAIService = Depends()
):
    """Update a crew"""
    
    query = select(CrewModel).where(
        and_(
            CrewModel.id == crew_id,
            CrewModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    crew = result.scalar_one_or_none()
    
    if not crew:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crew not found"
        )
    
    # Validate updated configuration
    update_data = crew_update.model_dump(exclude_unset=True)
    if update_data:
        validation_result = await crewai_service.validate_crew_config(
            {**crew.model_dump(), **update_data}
        )
        if not validation_result["is_valid"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"errors": validation_result["errors"]}
            )
    
    # Update crew
    for field, value in update_data.items():
        if field != "members":
            setattr(crew, field, value)
    
    # Handle member updates
    if "members" in update_data:
        # Delete existing members
        await db.execute(delete(CrewMember).where(CrewMember.crew_id == crew_id))
        
        # Add new members
        for member_data in update_data["members"]:
            # Verify agent exists and belongs to user
            agent_query = select(AgentModel).where(
                and_(
                    AgentModel.id == member_data["agent_id"],
                    AgentModel.owner_id == current_user.id
                )
            )
            agent_result = await db.execute(agent_query)
            agent = agent_result.scalar_one_or_none()
            
            if not agent:
                # Check if it's a public agent
                public_agent_query = select(AgentModel).where(
                    and_(
                        AgentModel.id == member_data["agent_id"],
                        AgentModel.is_public == True
                    )
                )
                public_agent_result = await db.execute(public_agent_query)
                agent = public_agent_result.scalar_one_or_none()
                
                if not agent:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Agent {member_data['agent_id']} not found"
                    )
            
            # Create crew member
            crew_member = CrewMember(
                crew_id=crew_id,
                agent_id=member_data["agent_id"],
                role_in_crew=member_data.get("role_in_crew"),
                order_index=member_data.get("order_index", 0)
            )
            
            db.add(crew_member)
    
    await db.commit()
    await db.refresh(crew)
    
    # Load updated members
    member_query = select(CrewMember).where(CrewMember.crew_id == crew_id)
    member_result = await db.execute(member_query)
    crew.members = member_result.scalars().all()
    
    return crew


@router.delete("/{crew_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_crew(
    crew_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a crew"""
    
    query = select(CrewModel).where(
        and_(
            CrewModel.id == crew_id,
            CrewModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    crew = result.scalar_one_or_none()
    
    if not crew:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crew not found"
        )
    
    await db.delete(crew)
    await db.commit()


@router.post("/{crew_id}/execute", response_model=CrewExecutionResponse)
async def execute_crew(
    crew_id: UUID,
    execution_request: CrewExecutionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    crewai_service: CrewAIService = Depends()
):
    """Execute a crew with specific inputs"""
    
    # Get crew
    crew_query = select(CrewModel).where(CrewModel.id == crew_id)
    crew_result = await db.execute(crew_query)
    crew = crew_result.scalar_one_or_none()
    
    if not crew:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crew not found"
        )
    
    # Check access permissions
    if crew.owner_id != current_user.id and not crew.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Get crew members
    member_query = select(CrewMember).where(CrewMember.crew_id == crew_id)
    member_result = await db.execute(member_query)
    crew_members = member_result.scalars().all()
    
    if not crew_members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Crew has no members"
        )
    
    # Create agents
    agents = []
    for member in crew_members:
        agent_config = {
            "name": member.agent.name,
            "role": member.agent.role.value,
            "goal": member.agent.goal,
            "backstory": member.agent.backstory or "",
            "tools": member.agent.tools,
            "llm_config": member.agent.llm_config,
            "max_iterations": member.agent.max_iterations,
            "temperature": member.agent.temperature,
            "verbose": crew.verbose
        }
        
        agent = crewai_service.create_agent(agent_config)
        agents.append(agent)
    
    # Create crew
    crew_config = {
        "name": crew.name,
        "process_type": crew.process_type,
        "verbose": crew.verbose,
        "memory": True,
        "cache": True
    }
    
    crewai_crew = crewai_service.create_crew(crew_config, agents)
    
    # Create tasks
    tasks = []
    for i, member in enumerate(crew_members):
        task_config = {
            "description": f"Task for {member.agent.name}: {execution_request.inputs.get('task', 'Complete assigned task')}",
            "expected_output": execution_request.inputs.get('expected_output', 'Complete the task successfully'),
            "tools": member.agent.tools,
            "async_execution": False
        }
        
        task = crewai_service.create_task(task_config, agents[i])
        tasks.append(task)
    
    # Execute crew
    crew_result = await crewai_service.execute_crew(
        crew=crewai_crew,
        tasks=tasks,
        inputs=execution_request.inputs,
        context=execution_request.context
    )
    
    # Record execution in database
    from app.models.database import CrewExecution
    
    crew_execution = CrewExecution(
        id=crew_result["execution_id"],
        crew_id=crew_id,
        workflow_execution_id=None,  # Standalone execution
        process_type=crew.process_type,
        verbose=crew.verbose,
        final_output=crew_result.get("result"),
        token_usage=crew_result.get("token_usage"),
        execution_time_seconds=crew_result["execution_time_seconds"],
        started_at=crew_result["started_at"],
        completed_at=crew_result["completed_at"]
    )
    
    db.add(crew_execution)
    await db.commit()
    
    return CrewExecutionResponse(
        execution_id=crew_result["execution_id"],
        crew_id=crew_id,
        process_type=crew.process_type,
        verbose=crew.verbose,
        final_output=crew_result.get("result"),
        token_usage=crew_result.get("token_usage"),
        execution_time_seconds=crew_result["execution_time_seconds"],
        status=crew_result["status"],
        started_at=crew_result["started_at"],
        completed_at=crew_result["completed_at"]
    )


@router.get("/{crew_id}/metrics")
async def get_crew_metrics(
    crew_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get performance metrics for a crew"""
    
    # Get crew
    crew_query = select(CrewModel).where(CrewModel.id == crew_id)
    crew_result = await db.execute(crew_query)
    crew = crew_result.scalar_one_or_none()
    
    if not crew:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crew not found"
        )
    
    # Check access permissions
    if crew.owner_id != current_user.id and not crew.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Get execution statistics
    from app.models.database import CrewExecution
    
    executions_query = select(CrewExecution).where(
        CrewExecution.crew_id == crew_id
    )
    
    executions_result = await db.execute(executions_query)
    executions = executions_result.scalars().all()
    
    total_executions = len(executions)
    successful_executions = len([e for e in executions if e.final_output is not None])
    
    # Calculate metrics
    success_rate = (successful_executions / total_executions * 100) if total_executions > 0 else 0
    
    execution_times = [e.execution_time_seconds for e in executions if e.execution_time_seconds is not None]
    avg_execution_time = sum(execution_times) / len(execution_times) if execution_times else 0
    
    total_tokens = sum(
        e.token_usage.get("total_tokens", 0) for e in executions
        if e.token_usage
    )
    
    last_execution = max(executions, key=lambda e: e.created_at) if executions else None
    
    return {
        "crew_id": crew_id,
        "total_executions": total_executions,
        "successful_executions": successful_executions,
        "success_rate": success_rate,
        "average_execution_time": avg_execution_time,
        "total_tokens_used": total_tokens,
        "last_execution_at": last_execution.completed_at if last_execution else None
    }


@router.post("/{crew_id}/duplicate", response_model=CrewResponse)
async def duplicate_crew(
    crew_id: UUID,
    new_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Duplicate an existing crew"""
    
    # Get original crew
    crew_query = select(CrewModel).where(
        and_(
            CrewModel.id == crew_id,
            CrewModel.owner_id == current_user.id
        )
    )
    
    crew_result = await db.execute(crew_query)
    original_crew = crew_result.scalar_one_or_none()
    
    if not original_crew:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crew not found"
        )
    
    # Create duplicate
    duplicate_data = original_crew.model_dump()
    duplicate_data["name"] = new_name
    duplicate_data["id"] = None  # Generate new ID
    duplicate_data["is_public"] = False  # Duplicates are private by default
    duplicate_data["is_template"] = False  # Duplicates are not templates
    
    duplicate_crew = CrewModel(**duplicate_data, owner_id=current_user.id)
    
    db.add(duplicate_crew)
    await db.flush()  # Get new crew ID
    
    # Duplicate members
    member_query = select(CrewMember).where(CrewMember.crew_id == crew_id)
    member_result = await db.execute(member_query)
    original_members = member_result.scalars().all()
    
    for member in original_members:
        duplicate_member = CrewMember(
            crew_id=duplicate_crew.id,
            agent_id=member.agent_id,
            role_in_crew=member.role_in_crew,
            order_index=member.order_index
        )
        db.add(duplicate_member)
    
    await db.commit()
    await db.refresh(duplicate_crew)
    
    # Load members for response
    member_query = select(CrewMember).where(CrewMember.crew_id == duplicate_crew.id)
    member_result = await db.execute(member_query)
    duplicate_crew.members = member_result.scalars().all()
    
    return duplicate_crew