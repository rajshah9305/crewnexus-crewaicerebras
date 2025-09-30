from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from app.models.database import WorkflowStatus


class WorkflowBase(BaseModel):
    """Base workflow schema"""
    name: str = Field(..., min_length=1, max_length=255, description="Workflow name")
    description: Optional[str] = Field(None, description="Workflow description")
    crew_id: UUID = Field(..., description="Associated crew ID")
    workflow_config: Dict[str, Any] = Field(default_factory=dict, description="Workflow configuration")
    is_scheduled: bool = Field(default=False, description="Is workflow scheduled")
    cron_expression: Optional[str] = Field(None, description="Cron expression for scheduling")
    is_active: bool = Field(default=True, description="Is workflow active")
    is_public: bool = Field(default=False, description="Is workflow public")
    tags: List[str] = Field(default_factory=list, description="Workflow tags")
    
    @validator('cron_expression')
    def validate_cron(cls, v, values):
        if values.get('is_scheduled') and not v:
            raise ValueError('Cron expression is required when workflow is scheduled')
        return v


class WorkflowCreate(WorkflowBase):
    """Schema for creating a workflow"""
    pass


class WorkflowUpdate(BaseModel):
    """Schema for updating a workflow"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    crew_id: Optional[UUID] = None
    workflow_config: Optional[Dict[str, Any]] = None
    is_scheduled: Optional[bool] = None
    cron_expression: Optional[str] = None
    is_active: Optional[bool] = None
    is_public: Optional[bool] = None
    tags: Optional[List[str]] = None
    
    @validator('cron_expression')
    def validate_cron(cls, v, values):
        if values.get('is_scheduled') and not v:
            raise ValueError('Cron expression is required when workflow is scheduled')
        return v


class WorkflowResponse(WorkflowBase):
    """Workflow response schema"""
    id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class WorkflowSummary(BaseModel):
    """Workflow summary for listings"""
    id: UUID
    name: str
    description: Optional[str]
    is_active: bool
    is_public: bool
    is_scheduled: bool
    tags: List[str]
    execution_count: int
    last_execution_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class WorkflowExecutionRequest(BaseModel):
    """Request schema for workflow execution"""
    input_data: Dict[str, Any] = Field(default_factory=dict, description="Input data for workflow")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Execution context")
    triggered_by: Optional[str] = Field(None, description="Who triggered the execution")
    
    @validator('context')
    def validate_context(cls, v):
        if v is None:
            return {}
        return v


class WorkflowExecutionResponse(BaseModel):
    """Response schema for workflow execution"""
    execution_id: UUID
    workflow_id: UUID
    status: WorkflowStatus
    input_data: Optional[Dict[str, Any]]
    output_data: Optional[Dict[str, Any]]
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_seconds: Optional[float]
    created_at: datetime
    
    class Config:
        from_attributes = True


class WorkflowExecutionDetail(WorkflowExecutionResponse):
    """Detailed workflow execution response"""
    logs: List['ExecutionLogResponse'] = []
    agent_executions: List['AgentExecutionResponse'] = []
    crew_executions: List['CrewExecutionResponse'] = []


class ExecutionLogResponse(BaseModel):
    """Execution log response schema"""
    id: UUID
    log_type: str
    message: str
    details: Optional[Dict[str, Any]]
    agent_name: Optional[str]
    crew_name: Optional[str]
    task_name: Optional[str]
    timestamp: datetime
    
    class Config:
        from_attributes = True


class AgentExecutionResponse(BaseModel):
    """Agent execution response schema"""
    id: UUID
    agent_id: UUID
    task_description: str
    expected_output: Optional[str]
    result: Optional[str]
    token_usage: Optional[Dict[str, int]]
    execution_time_seconds: Optional[float]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class CrewExecutionResponse(BaseModel):
    """Crew execution response schema"""
    id: UUID
    crew_id: UUID
    process_type: str
    verbose: bool
    final_output: Optional[str]
    token_usage: Optional[Dict[str, int]]
    execution_time_seconds: Optional[float]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class WorkflowMetrics(BaseModel):
    """Workflow metrics schema"""
    workflow_id: UUID
    total_executions: int
    successful_executions: int
    failed_executions: int
    average_duration: Optional[float]
    success_rate: float
    last_execution_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class WorkflowTemplate(BaseModel):
    """Workflow template schema"""
    id: UUID
    name: str
    description: Optional[str]
    workflow_config: Dict[str, Any]
    is_public: bool
    tags: List[str]
    
    class Config:
        from_attributes = True


# Update forward references
WorkflowExecutionDetail.model_rebuild()