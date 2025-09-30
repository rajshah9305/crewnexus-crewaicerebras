from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.database import WorkflowModel, User
from app.schemas.workflow import (
    WorkflowCreate, WorkflowUpdate, WorkflowResponse, WorkflowSummary,
    WorkflowExecutionRequest, WorkflowExecutionResponse, WorkflowExecutionDetail
)
from app.services.workflow_engine import WorkflowEngine
from app.services.monitoring_service import MonitoringService

router = APIRouter()


@router.post("/", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    workflow: WorkflowCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new workflow"""
    
    # Check if crew exists and belongs to user
    from app.models.database import CrewModel
    crew_query = select(CrewModel).where(
        and_(
            CrewModel.id == workflow.crew_id,
            CrewModel.owner_id == current_user.id
        )
    )
    crew_result = await db.execute(crew_query)
    crew = crew_result.scalar_one_or_none()
    
    if not crew:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crew not found or doesn't belong to you"
        )
    
    # Create workflow
    db_workflow = WorkflowModel(
        **workflow.model_dump(),
        owner_id=current_user.id
    )
    
    db.add(db_workflow)
    await db.commit()
    await db.refresh(db_workflow)
    
    return db_workflow


@router.get("/", response_model=List[WorkflowSummary])
async def list_workflows(
    skip: int = Query(0, ge=0, description="Number of workflows to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of workflows to return"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    is_public: Optional[bool] = Query(None, description="Filter by public status"),
    search: Optional[str] = Query(None, description="Search in workflow names and descriptions"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List workflows with filtering and pagination"""
    
    query = select(WorkflowModel).where(
        and_(
            WorkflowModel.owner_id == current_user.id,
            WorkflowModel.is_public == False
        )
    )
    
    # Add filters
    if is_active is not None:
        query = query.where(WorkflowModel.is_active == is_active)
    
    if is_public is not None:
        query = query.where(WorkflowModel.is_public == is_public)
    
    if search:
        query = query.where(
            and_(
                WorkflowModel.name.ilike(f"%{search}%"),
                WorkflowModel.description.ilike(f"%{search}%")
            )
        )
    
    # Add public workflows
    public_query = select(WorkflowModel).where(WorkflowModel.is_public == True)
    
    # Combine queries
    combined_query = query.union(public_query).offset(skip).limit(limit)
    
    result = await db.execute(combined_query)
    workflows = result.scalars().all()
    
    # Add execution counts
    workflow_summaries = []
    for workflow in workflows:
        # Get execution count
        exec_count = await db.scalar(
            select(func.count())
            .select_from(WorkflowExecution)
            .where(WorkflowExecution.workflow_id == workflow.id)
        )
        
        # Get last execution
        last_execution = await db.scalar(
            select(WorkflowExecution)
            .where(WorkflowExecution.workflow_id == workflow.id)
            .order_by(WorkflowExecution.created_at.desc())
            .limit(1)
        )
        
        workflow_summaries.append({
            **workflow.model_dump(),
            "execution_count": exec_count or 0,
            "last_execution_at": last_execution.completed_at if last_execution else None
        })
    
    return workflow_summaries


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a specific workflow"""
    
    query = select(WorkflowModel).where(WorkflowModel.id == workflow_id)
    result = await db.execute(query)
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Check access permissions
    if workflow.owner_id != current_user.id and not workflow.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    return workflow


@router.put("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: UUID,
    workflow_update: WorkflowUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update a workflow"""
    
    query = select(WorkflowModel).where(
        and_(
            WorkflowModel.id == workflow_id,
            WorkflowModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Check crew ownership if crew_id is being updated
    if workflow_update.crew_id:
        from app.models.database import CrewModel
        crew_query = select(CrewModel).where(
            and_(
                CrewModel.id == workflow_update.crew_id,
                CrewModel.owner_id == current_user.id
            )
        )
        crew_result = await db.execute(crew_query)
        if not crew_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Crew not found or doesn't belong to you"
            )
    
    # Update workflow
    update_data = workflow_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(workflow, field, value)
    
    await db.commit()
    await db.refresh(workflow)
    
    return workflow


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a workflow"""
    
    query = select(WorkflowModel).where(
        and_(
            WorkflowModel.id == workflow_id,
            WorkflowModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    await db.delete(workflow)
    await db.commit()


@router.post("/{workflow_id}/execute", response_model=Dict[str, Any])
async def execute_workflow(
    workflow_id: UUID,
    execution_request: WorkflowExecutionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    workflow_engine: WorkflowEngine = Depends()
):
    """Execute a workflow"""
    
    # Get workflow
    query = select(WorkflowModel).where(WorkflowModel.id == workflow_id)
    result = await db.execute(query)
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Check access permissions
    if workflow.owner_id != current_user.id and not workflow.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Check if workflow is active
    if not workflow.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workflow is not active"
        )
    
    # Execute workflow
    result = await workflow_engine.execute_workflow(
        workflow_id=workflow_id,
        request=execution_request,
        db=db
    )
    
    return result


@router.get("/{workflow_id}/executions", response_model=List[WorkflowExecutionResponse])
async def list_workflow_executions(
    workflow_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    status: Optional[str] = Query(None, description="Filter by execution status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List executions for a workflow"""
    
    # Get workflow
    workflow_query = select(WorkflowModel).where(WorkflowModel.id == workflow_id)
    workflow_result = await db.execute(workflow_query)
    workflow = workflow_result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Check access permissions
    if workflow.owner_id != current_user.id and not workflow.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Get executions
    from app.models.database import WorkflowExecution
    
    query = select(WorkflowExecution).where(
        WorkflowExecution.workflow_id == workflow_id
    )
    
    if status:
        query = query.where(WorkflowExecution.status == status)
    
    query = query.order_by(WorkflowExecution.created_at.desc()).offset(skip).limit(limit)
    
    result = await db.execute(query)
    executions = result.scalars().all()
    
    return executions


@router.get("/{workflow_id}/executions/{execution_id}", response_model=WorkflowExecutionDetail)
async def get_workflow_execution(
    workflow_id: UUID,
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    workflow_engine: WorkflowEngine = Depends()
):
    """Get detailed information about a workflow execution"""
    
    # Get workflow
    workflow_query = select(WorkflowModel).where(WorkflowModel.id == workflow_id)
    workflow_result = await db.execute(workflow_query)
    workflow = workflow_result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Check access permissions
    if workflow.owner_id != current_user.id and not workflow.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Get execution status
    execution_status = await workflow_engine.get_execution_status(execution_id, db)
    
    if "error" in execution_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution not found"
        )
    
    return execution_status


@router.post("/{workflow_id}/executions/{execution_id}/cancel")
async def cancel_workflow_execution(
    workflow_id: UUID,
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    workflow_engine: WorkflowEngine = Depends()
):
    """Cancel a running workflow execution"""
    
    # Get workflow
    workflow_query = select(WorkflowModel).where(WorkflowModel.id == workflow_id)
    workflow_result = await db.execute(workflow_query)
    workflow = workflow_result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Check access permissions
    if workflow.owner_id != current_user.id and not workflow.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Cancel execution
    result = await workflow_engine.cancel_execution(execution_id)
    
    return result


@router.get("/{workflow_id}/metrics")
async def get_workflow_metrics(
    workflow_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    workflow_engine: WorkflowEngine = Depends()
):
    """Get performance metrics for a workflow"""
    
    # Get workflow
    workflow_query = select(WorkflowModel).where(WorkflowModel.id == workflow_id)
    workflow_result = await db.execute(workflow_query)
    workflow = workflow_result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Check access permissions
    if workflow.owner_id != current_user.id and not workflow.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Get metrics
    metrics = await workflow_engine.get_workflow_metrics(workflow_id, db)
    
    return metrics


@router.post("/{workflow_id}/duplicate", response_model=WorkflowResponse)
async def duplicate_workflow(
    workflow_id: UUID,
    new_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Duplicate an existing workflow"""
    
    # Get original workflow
    workflow_query = select(WorkflowModel).where(
        and_(
            WorkflowModel.id == workflow_id,
            WorkflowModel.owner_id == current_user.id
        )
    )
    
    workflow_result = await db.execute(workflow_query)
    original_workflow = workflow_result.scalar_one_or_none()
    
    if not original_workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    # Create duplicate
    duplicate_data = original_workflow.model_dump()
    duplicate_data["name"] = new_name
    duplicate_data["id"] = None  # Generate new ID
    duplicate_data["is_public"] = False  # Duplicates are private by default
    duplicate_data["is_active"] = False  # Duplicates are inactive by default
    
    duplicate_workflow = WorkflowModel(**duplicate_data, owner_id=current_user.id)
    
    db.add(duplicate_workflow)
    await db.commit()
    await db.refresh(duplicate_workflow)
    
    return duplicate_workflow


@router.post("/{workflow_id}/enable")
async def enable_workflow(
    workflow_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Enable a workflow"""
    
    query = select(WorkflowModel).where(
        and_(
            WorkflowModel.id == workflow_id,
            WorkflowModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    workflow.is_active = True
    await db.commit()
    await db.refresh(workflow)
    
    return {"message": "Workflow enabled successfully", "workflow": workflow}


@router.post("/{workflow_id}/disable")
async def disable_workflow(
    workflow_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Disable a workflow"""
    
    query = select(WorkflowModel).where(
        and_(
            WorkflowModel.id == workflow_id,
            WorkflowModel.owner_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    workflow.is_active = False
    await db.commit()
    await db.refresh(workflow)
    
    return {"message": "Workflow disabled successfully", "workflow": workflow}