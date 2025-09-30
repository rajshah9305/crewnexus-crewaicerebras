from typing import List, Optional
from uuid import UUID
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.database import User, PerformanceMetric, ExecutionLog
from app.schemas.monitoring import (
    PerformanceMetricRequest, PerformanceMetricResponse,
    DashboardMetricsResponse, SystemHealthResponse,
    LogQueryRequest, LogQueryResponse
)
from app.services.monitoring_service import MonitoringService

router = APIRouter()


@router.get("/dashboard", response_model=DashboardMetricsResponse)
async def get_dashboard_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    monitoring_service: MonitoringService = Depends()
):
    """Get comprehensive dashboard metrics"""
    
    metrics = await monitoring_service.get_dashboard_metrics(db)
    return metrics


@router.get("/health", response_model=SystemHealthResponse)
async def get_system_health(
    monitoring_service: MonitoringService = Depends()
):
    """Get system health status"""
    
    health = await monitoring_service.get_system_health()
    return health


@router.post("/metrics", response_model=PerformanceMetricResponse, status_code=status.HTTP_201_CREATED)
async def record_metric(
    metric: PerformanceMetricRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    monitoring_service: MonitoringService = Depends()
):
    """Record a performance metric"""
    
    await monitoring_service.record_metric(metric, db)
    
    # Get the recorded metric
    metrics = await monitoring_service.get_performance_metrics(
        metric_name=metric.metric_name,
        start_time=datetime.utcnow() - timedelta(minutes=1),
        end_time=datetime.utcnow(),
        db=db
    )
    
    if metrics:
        return metrics[0]
    
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Failed to record metric"
    )


@router.get("/metrics", response_model=List[PerformanceMetricResponse])
async def get_metrics(
    metric_name: Optional[str] = Query(None, description="Filter by metric name"),
    agent_id: Optional[UUID] = Query(None, description="Filter by agent ID"),
    crew_id: Optional[UUID] = Query(None, description="Filter by crew ID"),
    workflow_id: Optional[UUID] = Query(None, description="Filter by workflow ID"),
    start_time: Optional[datetime] = Query(None, description="Start time filter"),
    end_time: Optional[datetime] = Query(None, description="End time filter"),
    limit: int = Query(100, ge=1, le=1000, description="Number of metrics to return"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    monitoring_service: MonitoringService = Depends()
):
    """Get performance metrics with filtering"""
    
    # Set default time range if not provided
    if not start_time:
        start_time = datetime.utcnow() - timedelta(hours=24)
    if not end_time:
        end_time = datetime.utcnow()
    
    # Build query
    query = select(PerformanceMetric).where(
        and_(
            PerformanceMetric.recorded_at >= start_time,
            PerformanceMetric.recorded_at <= end_time
        )
    )
    
    if metric_name:
        query = query.where(PerformanceMetric.metric_name == metric_name)
    
    if agent_id:
        query = query.where(PerformanceMetric.agent_id == agent_id)
    
    if crew_id:
        query = query.where(PerformanceMetric.crew_id == crew_id)
    
    if workflow_id:
        query = query.where(PerformanceMetric.workflow_id == workflow_id)
    
    query = query.order_by(PerformanceMetric.recorded_at.desc()).limit(limit)
    
    result = await db.execute(query)
    metrics = result.scalars().all()
    
    return metrics


@router.get("/metrics/names")
async def get_metric_names(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all available metric names"""
    
    result = await db.execute(
        select(PerformanceMetric.metric_name)
        .distinct()
        .order_by(PerformanceMetric.metric_name)
    )
    
    metric_names = result.scalars().all()
    return {"metric_names": metric_names}


@router.get("/logs", response_model=LogQueryResponse)
async def query_logs(
    workflow_execution_id: Optional[UUID] = Query(None),
    agent_id: Optional[UUID] = Query(None),
    crew_id: Optional[UUID] = Query(None),
    log_type: Optional[str] = Query(None),
    search_term: Optional[str] = Query(None),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Query execution logs with filtering and pagination"""
    
    # Set default time range
    if not start_time:
        start_time = datetime.utcnow() - timedelta(hours=24)
    if not end_time:
        end_time = datetime.utcnow()
    
    # Build query
    query = select(ExecutionLog).where(
        and_(
            ExecutionLog.timestamp >= start_time,
            ExecutionLog.timestamp <= end_time
        )
    )
    
    if workflow_execution_id:
        query = query.where(ExecutionLog.workflow_execution_id == workflow_execution_id)
    
    if agent_id:
        query = query.where(ExecutionLog.agent_name == str(agent_id))
    
    if crew_id:
        query = query.where(ExecutionLog.crew_name == str(crew_id))
    
    if log_type:
        query = query.where(ExecutionLog.log_type == log_type)
    
    if search_term:
        query = query.where(ExecutionLog.message.ilike(f"%{search_term}%"))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_count = await db.scalar(count_query)
    
    # Get paginated results
    offset = (page - 1) * page_size
    query = query.order_by(ExecutionLog.timestamp.desc()).offset(offset).limit(page_size)
    
    result = await db.execute(query)
    logs = result.scalars().all()
    
    total_pages = (total_count + page_size - 1) // page_size
    
    return LogQueryResponse(
        logs=[
            {
                "id": log.id,
                "timestamp": log.timestamp,
                "type": log.log_type.value,
                "message": log.message,
                "details": log.details,
                "agent_name": log.agent_name,
                "crew_name": log.crew_name,
                "task_name": log.task_name
            }
            for log in logs
        ],
        total_count=total_count,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )


@router.get("/analytics/success-rate")
async def get_success_rate_analytics(
    time_range: str = Query("24h", regex="^(1h|24h|7d|30d)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get success rate analytics for different time ranges"""
    
    # Calculate time range
    now = datetime.utcnow()
    if time_range == "1h":
        start_time = now - timedelta(hours=1)
    elif time_range == "24h":
        start_time = now - timedelta(hours=24)
    elif time_range == "7d":
        start_time = now - timedelta(days=7)
    elif time_range == "30d":
        start_time = now - timedelta(days=30)
    
    # Get execution counts by status
    from app.models.database import WorkflowExecution
    
    query = select(
        WorkflowExecution.status,
        func.count(WorkflowExecution.id)
    ).where(
        WorkflowExecution.created_at >= start_time
    ).group_by(WorkflowExecution.status)
    
    result = await db.execute(query)
    status_counts = result.all()
    
    # Calculate success rate
    total_executions = sum(count for _, count in status_counts)
    successful_executions = sum(
        count for status, count in status_counts
        if status.value == "completed"
    )
    
    success_rate = (successful_executions / total_executions * 100) if total_executions > 0 else 0
    
    return {
        "time_range": time_range,
        "total_executions": total_executions,
        "successful_executions": successful_executions,
        "success_rate": success_rate,
        "status_breakdown": [
            {"status": status.value, "count": count}
            for status, count in status_counts
        ]
    }


@router.get("/analytics/performance")
async def get_performance_analytics(
    metric_name: str = Query(..., description="Metric name to analyze"),
    time_range: str = Query("24h", regex="^(1h|24h|7d|30d)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    monitoring_service: MonitoringService = Depends()
):
    """Get performance analytics for a specific metric"""
    
    # Calculate time range
    now = datetime.utcnow()
    if time_range == "1h":
        start_time = now - timedelta(hours=1)
    elif time_range == "24h":
        start_time = now - timedelta(hours=24)
    elif time_range == "7d":
        start_time = now - timedelta(days=7)
    elif time_range == "30d":
        start_time = now - timedelta(days=30)
    
    # Get metrics
    metrics = await monitoring_service.get_performance_metrics(
        metric_name=metric_name,
        start_time=start_time,
        end_time=now,
        db=db
    )
    
    if not metrics:
        return {
            "metric_name": metric_name,
            "time_range": time_range,
            "data_points": 0,
            "average": 0,
            "min": 0,
            "max": 0,
            "std_dev": 0
        }
    
    values = [metric.metric_value for metric in metrics]
    
    return {
        "metric_name": metric_name,
        "time_range": time_range,
        "data_points": len(values),
        "average": sum(values) / len(values),
        "min": min(values),
        "max": max(values),
        "std_dev": (
            sum((x - sum(values) / len(values)) ** 2 for x in values) / len(values)
        ) ** 0.5
    }


@router.get("/real-time/executions")
async def get_real_time_executions(
    limit: int = Query(20, ge=1, le=100)
):
    """Get real-time execution data from Redis"""
    
    # This would query Redis for real-time execution data
    # For now, return sample data
    return {
        "active_executions": [],
        "recent_completions": [],
        "system_load": 0.25
    }


@router.get("/real-time/metrics")
async def get_real_time_metrics(
    monitoring_service: MonitoringService = Depends()
):
    """Get real-time system metrics"""
    
    health = await monitoring_service.get_system_health()
    
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "system_status": health.status,
        "cpu_usage": health.cpu_usage,
        "memory_usage": health.memory_usage,
        "active_connections": 0,  # Would get from Redis
        "queue_size": 0,  # Would get from Redis
        "error_rate": 0.0  # Would calculate from recent data
    }