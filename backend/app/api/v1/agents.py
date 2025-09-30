from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.database import AgentModel, User
from app.schemas.agent import (
    AgentCreate, AgentUpdate, AgentResponse, AgentSummary,
    AgentExecutionRequest, AgentExecutionResponse
)
from app.services.crewai_service import CrewAIService
from app.services.monitoring_service import MonitoringService

router = APIRouter()


@router.post("/", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(
    agent: AgentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    crewai_service: CrewAIService = Depends()
):
    """Create a new AI agent"""
    
    # Validate agent configuration
    validation_result = await crewai_service.validate_agent_config(agent.model_dump())
    if not validation_result["is_valid"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"errors": validation_result["errors"]}
        )
    
    # Create agent in database
    db_agent = AgentModel(
        **agent.model_dump(),
        owner_id=current_user.id
    )
    
    db.add(db_agent)
    await db.commit()
    await db.refresh(db_agent)
    
    return db_agent


@router.get("/", response_model=List[AgentSummary])
async def list_agents(
    skip: int = Query(0, ge=0, description="Number of agents to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of agents to return"),
    role: Optional[str] = Query(None, description="Filter by agent role"),
    is_template: Optional[bool] = Query(None, description="Filter by template status"),
    is_public: Optional[bool] = Query(None, description="Filter by public status"),
    search: Optional[str] = Query(None, description="Search in agent names and goals"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List agents with filtering and pagination"""
    
    query = select(AgentModel).where(
        and_(
            AgentModel.owner_id == current_user.id,
            AgentModel.is_public == False
        )
    )
    
    # Add filters
    if role:
        query = query.where(AgentModel.role == role)
    
    if is_template is not None:
        query = query.where(AgentModel.is_template == is_template)
    
    if is_public is not None:
        query = query.where(AgentModel.is_public == is_public)
    
    if search:
        query = query.where(
            and_(
                AgentModel.name.ilike(f"%{search}%"),
                AgentModel.goal.ilike(f"%{search}%")
            )
        )
    
    # Add public agents
    public_query = select(AgentModel).where(AgentModel.is_public == True)
    
    # Combine queries
    combined_query = query.union(public_query).offset(skip).limit(limit)
    
    result = await db.execute(combined_query)
    agents = result.scalars().all()
    
    return agents


@router.get("/templates", response_model=List[AgentSummary])
async def list_agent_templates(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db)
):
    """List public agent templates"""
    
    query = select(AgentModel).where(
        and_(
            AgentModel.is_template == True,
            AgentModel.is_public == True
        )
    ).offset(skip).limit(limit)
    
    result = await db.execute(query)
    templates = result.scalars().all()
    
    return templates


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a specific agent"""
    
    query = select(AgentModel).where(
        and_(
            AgentModel.id == agent_id,
            AgentModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    agent = result.scalar_one_or_none()
    
    if not agent:
        # Check if it's a public agent
        public_query = select(AgentModel).where(
            and_(
                AgentModel.id == agent_id,
                AgentModel.is_public == True
            )
        )
        public_result = await db.execute(public_query)
        agent = public_result.scalar_one_or_none()
        
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Agent not found"
            )
    
    return agent


@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: UUID,
    agent_update: AgentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    crewai_service: CrewAIService = Depends()
):
    """Update an agent"""
    
    query = select(AgentModel).where(
        and_(
            AgentModel.id == agent_id,
            AgentModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    agent = result.scalar_one_or_none()
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    # Validate updated configuration
    update_data = agent_update.model_dump(exclude_unset=True)
    if update_data:
        validation_result = await crewai_service.validate_agent_config(
            {**agent.model_dump(), **update_data}
        )
        if not validation_result["is_valid"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"errors": validation_result["errors"]}
            )
    
    # Update agent
    for field, value in update_data.items():
        setattr(agent, field, value)
    
    await db.commit()
    await db.refresh(agent)
    
    return agent


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete an agent"""
    
    query = select(AgentModel).where(
        and_(
            AgentModel.id == agent_id,
            AgentModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    agent = result.scalar_one_or_none()
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    await db.delete(agent)
    await db.commit()


@router.post("/{agent_id}/execute", response_model=AgentExecutionResponse)
async def execute_agent(
    agent_id: UUID,
    execution_request: AgentExecutionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    crewai_service: CrewAIService = Depends()
):
    """Execute an agent with a specific task"""
    
    # Get agent
    query = select(AgentModel).where(
        and_(
            AgentModel.id == agent_id,
            AgentModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    agent = result.scalar_one_or_none()
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    # Create agent configuration
    agent_config = {
        "name": agent.name,
        "role": agent.role.value,
        "goal": agent.goal,
        "backstory": agent.backstory,
        "tools": agent.tools,
        "llm_config": agent.llm_config,
        "max_iterations": agent.max_iterations,
        "temperature": agent.temperature
    }
    
    # Create agent
    crewai_agent = crewai_service.create_agent(agent_config)
    
    # Create task
    task_config = {
        "description": execution_request.task,
        "expected_output": execution_request.expected_output or "",
        "tools": agent.tools
    }
    
    task = crewai_service.create_task(task_config, crewai_agent)
    
    # Execute task
    execution_result = await crewai_service.execute_agent_task(
        agent=crewai_agent,
        task=task,
        context=execution_request.context
    )
    
    # Record execution in database
    agent_execution = AgentExecution(
        id=execution_result["execution_id"],
        agent_id=agent_id,
        workflow_execution_id=None,  # Standalone execution
        task_description=execution_request.task,
        expected_output=execution_request.expected_output,
        result=execution_result["result"],
        token_usage=execution_result.get("token_usage"),
        execution_time_seconds=execution_result["execution_time_seconds"],
        started_at=execution_result["started_at"],
        completed_at=execution_result["completed_at"]
    )
    
    db.add(agent_execution)
    await db.commit()
    
    return AgentExecutionResponse(
        execution_id=execution_result["execution_id"],
        agent_id=agent_id,
        task=execution_request.task,
        result=execution_result["result"],
        token_usage=execution_result.get("token_usage"),
        execution_time_seconds=execution_result["execution_time_seconds"],
        status=execution_result["status"],
        started_at=execution_result["started_at"],
        completed_at=execution_result["completed_at"]
    )


@router.get("/{agent_id}/metrics")
async def get_agent_metrics(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get performance metrics for an agent"""
    
    # Get agent
    query = select(AgentModel).where(
        and_(
            AgentModel.id == agent_id,
            AgentModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    agent = result.scalar_one_or_none()
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    # Get execution statistics
    executions_query = select(AgentExecution).where(
        AgentExecution.agent_id == agent_id
    )
    
    executions_result = await db.execute(executions_query)
    executions = executions_result.scalars().all()
    
    total_executions = len(executions)
    successful_executions = len([e for e in executions if e.result is not None])
    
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
        "agent_id": agent_id,
        "total_executions": total_executions,
        "successful_executions": successful_executions,
        "success_rate": success_rate,
        "average_execution_time": avg_execution_time,
        "total_tokens_used": total_tokens,
        "last_execution_at": last_execution.completed_at if last_execution else None
    }


@router.post("/{agent_id}/duplicate", response_model=AgentResponse)
async def duplicate_agent(
    agent_id: UUID,
    new_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Duplicate an existing agent"""
    
    # Get original agent
    query = select(AgentModel).where(
        and_(
            AgentModel.id == agent_id,
            AgentModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    original_agent = result.scalar_one_or_none()
    
    if not original_agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found"
        )
    
    # Create duplicate
    duplicate_data = original_agent.model_dump()
    duplicate_data["name"] = new_name
    duplicate_data["id"] = None  # Generate new ID
    duplicate_data["is_public"] = False  # Duplicates are private by default
    duplicate_data["is_template"] = False  # Duplicates are not templates
    
    duplicate_agent = AgentModel(**duplicate_data, owner_id=current_user.id)
    
    db.add(duplicate_agent)
    await db.commit()
    await db.refresh(duplicate_agent)
    
    return duplicate_agent