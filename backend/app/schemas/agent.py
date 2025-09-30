from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from app.models.database import AgentRole


class AgentBase(BaseModel):
    """Base agent schema"""
    name: str = Field(..., min_length=1, max_length=255, description="Agent name")
    role: AgentRole = Field(..., description="Agent role")
    goal: str = Field(..., min_length=1, description="Agent's primary goal")
    backstory: Optional[str] = Field(None, description="Agent's background story")
    tools: List[str] = Field(default_factory=list, description="Available tools")
    llm_config: Dict[str, Any] = Field(default_factory=dict, description="LLM configuration")
    max_iterations: int = Field(default=10, ge=1, le=100, description="Maximum iterations")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Temperature setting")
    is_template: bool = Field(default=False, description="Is this a template agent")
    is_public: bool = Field(default=False, description="Is this agent public")
    tags: List[str] = Field(default_factory=list, description="Agent tags")


class AgentCreate(AgentBase):
    """Schema for creating an agent"""
    pass


class AgentUpdate(BaseModel):
    """Schema for updating an agent"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    role: Optional[AgentRole] = None
    goal: Optional[str] = Field(None, min_length=1)
    backstory: Optional[str] = None
    tools: Optional[List[str]] = None
    llm_config: Optional[Dict[str, Any]] = None
    max_iterations: Optional[int] = Field(None, ge=1, le=100)
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    is_template: Optional[bool] = None
    is_public: Optional[bool] = None
    tags: Optional[List[str]] = None


class AgentResponse(AgentBase):
    """Agent response schema"""
    id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AgentSummary(BaseModel):
    """Agent summary for listings"""
    id: UUID
    name: str
    role: AgentRole
    goal: str
    is_template: bool
    is_public: bool
    tags: List[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AgentExecutionRequest(BaseModel):
    """Request schema for agent execution"""
    task: str = Field(..., min_length=1, description="Task description")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Execution context")
    expected_output: Optional[str] = Field(None, description="Expected output format")
    
    @validator('context')
    def validate_context(cls, v):
        if v is None:
            return {}
        return v


class AgentExecutionResponse(BaseModel):
    """Response schema for agent execution"""
    execution_id: UUID
    agent_id: UUID
    task: str
    result: Optional[str]
    token_usage: Optional[Dict[str, int]]
    execution_time_seconds: Optional[float]
    status: str
    started_at: datetime
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class AgentTemplate(BaseModel):
    """Agent template schema"""
    id: UUID
    name: str
    role: AgentRole
    goal: str
    backstory: Optional[str]
    tools: List[str]
    llm_config: Dict[str, Any]
    max_iterations: int
    temperature: float
    tags: List[str]
    
    class Config:
        from_attributes = True


class AgentMetrics(BaseModel):
    """Agent performance metrics"""
    agent_id: UUID
    total_executions: int
    average_execution_time: float
    success_rate: float
    total_tokens_used: int
    last_execution_at: Optional[datetime]
    
    class Config:
        from_attributes = True