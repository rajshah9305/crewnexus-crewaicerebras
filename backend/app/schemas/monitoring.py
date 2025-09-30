from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class PerformanceMetricRequest(BaseModel):
    """Request schema for performance metrics"""
    metric_name: str = Field(..., description="Metric name")
    metric_value: float = Field(..., description="Metric value")
    metric_unit: Optional[str] = Field(None, description="Metric unit")
    agent_id: Optional[UUID] = Field(None, description="Agent ID")
    crew_id: Optional[UUID] = Field(None, description="Crew ID")
    workflow_id: Optional[UUID] = Field(None, description="Workflow ID")
    labels: Dict[str, str] = Field(default_factory=dict, description="Additional labels")


class PerformanceMetricResponse(BaseModel):
    """Response schema for performance metrics"""
    id: UUID
    metric_name: str
    metric_value: float
    metric_unit: Optional[str]
    agent_id: Optional[UUID]
    crew_id: Optional[UUID]
    workflow_id: Optional[UUID]
    labels: Dict[str, str]
    recorded_at: datetime
    
    class Config:
        from_attributes = True


class SystemHealthResponse(BaseModel):
    """System health response schema"""
    status: str
    timestamp: datetime
    uptime_seconds: float
    version: str
    
    # Component health
    database: Dict[str, str]
    redis: Dict[str, str]
    cerebras_api: Dict[str, str]
    
    # System metrics
    cpu_usage: float
    memory_usage: float
    disk_usage: float


class DashboardMetricsResponse(BaseModel):
    """Dashboard metrics response schema"""
    
    # Overview metrics
    total_agents: int
    total_crews: int
    total_workflows: int
    total_executions: int
    
    # Execution metrics
    executions_today: int
    executions_this_week: int
    executions_this_month: int
    
    # Success metrics
    success_rate_24h: float
    success_rate_7d: float
    success_rate_30d: float
    
    # Performance metrics
    average_execution_time: float
    total_tokens_used: int
    average_tokens_per_execution: float
    
    # Recent activity
    recent_executions: List[Dict[str, Any]]
    recent_errors: List[Dict[str, Any]]
    
    # System health
    system_health: SystemHealthResponse


class LogQueryRequest(BaseModel):
    """Request schema for querying logs"""
    workflow_execution_id: Optional[UUID] = Field(None, description="Filter by workflow execution")
    agent_id: Optional[UUID] = Field(None, description="Filter by agent")
    crew_id: Optional[UUID] = Field(None, description="Filter by crew")
    log_type: Optional[str] = Field(None, description="Filter by log type")
    search_term: Optional[str] = Field(None, description="Search in log messages")
    
    # Time range
    start_time: Optional[datetime] = Field(None, description="Start time filter")
    end_time: Optional[datetime] = Field(None, description="End time filter")
    
    # Pagination
    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(default=50, ge=1, le=1000, description="Page size")


class LogQueryResponse(BaseModel):
    """Response schema for log queries"""
    logs: List[Dict[str, Any]]
    total_count: int
    page: int
    page_size: int
    total_pages: int


class AlertRuleRequest(BaseModel):
    """Request schema for alert rules"""
    name: str = Field(..., description="Alert rule name")
    condition: str = Field(..., description="Alert condition")
    severity: str = Field(..., description="Alert severity")
    notification_channels: List[str] = Field(default_factory=list, description="Notification channels")
    enabled: bool = Field(default=True, description="Is alert enabled")
    

class AlertRuleResponse(BaseModel):
    """Response schema for alert rules"""
    id: UUID
    name: str
    condition: str
    severity: str
    notification_channels: List[str]
    enabled: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AlertResponse(BaseModel):
    """Alert response schema"""
    id: UUID
    rule_id: UUID
    message: str
    severity: str
    status: str
    resolved_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class WebSocketMessage(BaseModel):
    """WebSocket message schema"""
    type: str = Field(..., description="Message type")
    data: Dict[str, Any] = Field(default_factory=dict, description="Message data")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Message timestamp")


class ExecutionUpdateMessage(WebSocketMessage):
    """Execution update WebSocket message"""
    execution_id: UUID
    workflow_id: UUID
    status: str
    progress: Optional[float] = None
    message: Optional[str] = None


class MetricsUpdateMessage(WebSocketMessage):
    """Metrics update WebSocket message"""
    metrics: Dict[str, float]
    labels: Dict[str, str]