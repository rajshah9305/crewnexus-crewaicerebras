from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class CrewMemberBase(BaseModel):
    """Base crew member schema"""
    agent_id: UUID = Field(..., description="Agent ID")
    role_in_crew: Optional[str] = Field(None, description="Role in crew")
    order_index: int = Field(default=0, ge=0, description="Execution order")


class CrewMemberCreate(CrewMemberBase):
    """Schema for creating crew member"""
    pass


class CrewMemberUpdate(BaseModel):
    """Schema for updating crew member"""
    role_in_crew: Optional[str] = None
    order_index: Optional[int] = Field(None, ge=0)


class CrewMemberResponse(CrewMemberBase):
    """Crew member response schema"""
    id: UUID
    crew_id: UUID
    created_at: datetime
    
    class Config:
        from_attributes = True


class CrewBase(BaseModel):
    """Base crew schema"""
    name: str = Field(..., min_length=1, max_length=255, description="Crew name")
    description: Optional[str] = Field(None, description="Crew description")
    process_type: str = Field(default="sequential", description="Process type")
    verbose: bool = Field(default=False, description="Verbose mode")
    is_template: bool = Field(default=False, description="Is this a template crew")
    is_public: bool = Field(default=False, description="Is this crew public")
    tags: List[str] = Field(default_factory=list, description="Crew tags")


class CrewCreate(CrewBase):
    """Schema for creating a crew"""
    members: List[CrewMemberCreate] = Field(default_factory=list, description="Crew members")


class CrewUpdate(BaseModel):
    """Schema for updating a crew"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    process_type: Optional[str] = None
    verbose: Optional[bool] = None
    is_template: Optional[bool] = None
    is_public: Optional[bool] = None
    tags: Optional[List[str]] = None
    members: Optional[List[CrewMemberCreate]] = None


class CrewResponse(CrewBase):
    """Crew response schema"""
    id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: datetime
    members: List[CrewMemberResponse] = []
    
    class Config:
        from_attributes = True


class CrewSummary(BaseModel):
    """Crew summary for listings"""
    id: UUID
    name: str
    description: Optional[str]
    process_type: str
    is_template: bool
    is_public: bool
    tags: List[str]
    member_count: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class CrewExecutionRequest(BaseModel):
    """Request schema for crew execution"""
    inputs: Dict[str, Any] = Field(default_factory=dict, description="Input parameters")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Execution context")
    
    @validator('context')
    def validate_context(cls, v):
        if v is None:
            return {}
        return v


class CrewExecutionResponse(BaseModel):
    """Response schema for crew execution"""
    execution_id: UUID
    crew_id: UUID
    process_type: str
    final_output: Optional[str]
    token_usage: Optional[Dict[str, int]]
    execution_time_seconds: Optional[float]
    status: str
    started_at: datetime
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class CrewTemplate(BaseModel):
    """Crew template schema"""
    id: UUID
    name: str
    description: Optional[str]
    process_type: str
    verbose: bool
    tags: List[str]
    member_templates: List[Dict[str, Any]]
    
    class Config:
        from_attributes = True


class CrewMetrics(BaseModel):
    """Crew performance metrics"""
    crew_id: UUID
    total_executions: int
    average_execution_time: float
    success_rate: float
    total_tokens_used: int
    last_execution_at: Optional[datetime]
    
    class Config:
        from_attributes = True