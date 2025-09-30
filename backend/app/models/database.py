from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, ForeignKey, 
    JSON, Float, Enum, Index, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.sql import func
import uuid
import enum

from app.core.database import Base


class AgentRole(str, enum.Enum):
    """Agent role types"""
    RESEARCHER = "researcher"
    WRITER = "writer"
    ANALYST = "analyst"
    DEVELOPER = "developer"
    DESIGNER = "designer"
    MANAGER = "manager"
    CUSTOM = "custom"


class WorkflowStatus(str, enum.Enum):
    """Workflow execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExecutionType(str, enum.Enum):
    """Execution log types"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    DEBUG = "debug"
    METRIC = "metric"


class User(Base):
    """User model for authentication and authorization"""
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    agents = relationship("AgentModel", back_populates="owner")
    crews = relationship("CrewModel", back_populates="owner")
    workflows = relationship("WorkflowModel", back_populates="owner")
    api_keys = relationship("APIKey", back_populates="user")


class APIKey(Base):
    """API key model for external access"""
    __tablename__ = "api_keys"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    key_name = Column(String(255), nullable=False)
    key_hash = Column(String(255), unique=True, nullable=False)
    permissions = Column(JSON, default=list, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="api_keys")


class AgentModel(Base):
    """AI Agent model"""
    __tablename__ = "agents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    role = Column(Enum(AgentRole), nullable=False, default=AgentRole.CUSTOM)
    goal = Column(Text, nullable=False)
    backstory = Column(Text, nullable=True)
    tools = Column(JSON, default=list, nullable=False)
    llm_config = Column(JSON, default=dict, nullable=False)
    max_iterations = Column(Integer, default=10, nullable=False)
    temperature = Column(Float, default=0.7, nullable=False)
    
    # Ownership
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # Metadata
    is_template = Column(Boolean, default=False, nullable=False)
    is_public = Column(Boolean, default=False, nullable=False)
    tags = Column(ARRAY(String), default=list, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    owner = relationship("User", back_populates="agents")
    crew_memberships = relationship("CrewMember", back_populates="agent")
    executions = relationship("AgentExecution", back_populates="agent")
    
    # Indexes
    __table_args__ = (
        Index("idx_agent_owner", "owner_id"),
        Index("idx_agent_role", "role"),
        Index("idx_agent_template", "is_template"),
    )


class CrewModel(Base):
    """Crew (team of agents) model"""
    __tablename__ = "crews"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    process_type = Column(String(50), default="sequential", nullable=False)
    verbose = Column(Boolean, default=False, nullable=False)
    
    # Ownership
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # Metadata
    is_template = Column(Boolean, default=False, nullable=False)
    is_public = Column(Boolean, default=False, nullable=False)
    tags = Column(ARRAY(String), default=list, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    owner = relationship("User", back_populates="crews")
    members = relationship("CrewMember", back_populates="crew", cascade="all, delete-orphan")
    workflows = relationship("WorkflowModel", back_populates="crew")
    executions = relationship("CrewExecution", back_populates="crew")
    
    # Indexes
    __table_args__ = (
        Index("idx_crew_owner", "owner_id"),
        Index("idx_crew_template", "is_template"),
    )


class CrewMember(Base):
    """Crew membership model"""
    __tablename__ = "crew_members"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    crew_id = Column(UUID(as_uuid=True), ForeignKey("crews.id"), nullable=False)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    
    # Role in crew
    role_in_crew = Column(String(100), nullable=True)
    order_index = Column(Integer, default=0, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    crew = relationship("CrewModel", back_populates="members")
    agent = relationship("AgentModel", back_populates="crew_memberships")
    
    # Constraints
    __table_args__ = (
        UniqueConstraint("crew_id", "agent_id", name="uq_crew_agent"),
        Index("idx_crew_member_crew", "crew_id"),
        Index("idx_crew_member_agent", "agent_id"),
    )


class WorkflowModel(Base):
    """Workflow model"""
    __tablename__ = "workflows"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    
    # Configuration
    crew_id = Column(UUID(as_uuid=True), ForeignKey("crews.id"), nullable=False)
    workflow_config = Column(JSON, default=dict, nullable=False)
    
    # Scheduling
    is_scheduled = Column(Boolean, default=False, nullable=False)
    cron_expression = Column(String(100), nullable=True)
    
    # Ownership
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # Metadata
    is_active = Column(Boolean, default=True, nullable=False)
    is_public = Column(Boolean, default=False, nullable=False)
    tags = Column(ARRAY(String), default=list, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    owner = relationship("User", back_populates="workflows")
    crew = relationship("CrewModel", back_populates="workflows")
    executions = relationship("WorkflowExecution", back_populates="workflow")
    
    # Indexes
    __table_args__ = (
        Index("idx_workflow_owner", "owner_id"),
        Index("idx_workflow_crew", "crew_id"),
        Index("idx_workflow_active", "is_active"),
    )


class WorkflowExecution(Base):
    """Workflow execution model"""
    __tablename__ = "workflow_executions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False)
    
    # Execution details
    status = Column(Enum(WorkflowStatus), default=WorkflowStatus.PENDING, nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_seconds = Column(Float, nullable=True)
    
    # Results
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Metadata
    triggered_by = Column(String(100), nullable=True)
    execution_context = Column(JSON, default=dict, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    workflow = relationship("WorkflowModel", back_populates="executions")
    logs = relationship("ExecutionLog", back_populates="workflow_execution")
    agent_executions = relationship("AgentExecution", back_populates="workflow_execution")
    crew_executions = relationship("CrewExecution", back_populates="workflow_execution")
    
    # Indexes
    __table_args__ = (
        Index("idx_workflow_exec_workflow", "workflow_id"),
        Index("idx_workflow_exec_status", "status"),
        Index("idx_workflow_exec_created", "created_at"),
    )


class AgentExecution(Base):
    """Individual agent execution model"""
    __tablename__ = "agent_executions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    workflow_execution_id = Column(UUID(as_uuid=True), ForeignKey("workflow_executions.id"), nullable=False)
    
    # Execution details
    task_description = Column(Text, nullable=False)
    expected_output = Column(Text, nullable=True)
    
    # Results
    result = Column(Text, nullable=True)
    token_usage = Column(JSON, nullable=True)
    execution_time_seconds = Column(Float, nullable=True)
    
    # Timestamps
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    agent = relationship("AgentModel", back_populates="executions")
    workflow_execution = relationship("WorkflowExecution", back_populates="agent_executions")
    
    # Indexes
    __table_args__ = (
        Index("idx_agent_exec_agent", "agent_id"),
        Index("idx_agent_exec_workflow", "workflow_execution_id"),
    )


class CrewExecution(Base):
    """Crew execution model"""
    __tablename__ = "crew_executions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    crew_id = Column(UUID(as_uuid=True), ForeignKey("crews.id"), nullable=False)
    workflow_execution_id = Column(UUID(as_uuid=True), ForeignKey("workflow_executions.id"), nullable=False)
    
    # Execution details
    process_type = Column(String(50), nullable=False)
    verbose = Column(Boolean, default=False, nullable=False)
    
    # Results
    final_output = Column(Text, nullable=True)
    token_usage = Column(JSON, nullable=True)
    execution_time_seconds = Column(Float, nullable=True)
    
    # Timestamps
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    crew = relationship("CrewModel", back_populates="executions")
    workflow_execution = relationship("WorkflowExecution", back_populates="crew_executions")
    
    # Indexes
    __table_args__ = (
        Index("idx_crew_exec_crew", "crew_id"),
        Index("idx_crew_exec_workflow", "workflow_execution_id"),
    )


class ExecutionLog(Base):
    """Execution log model for detailed logging"""
    __tablename__ = "execution_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_execution_id = Column(UUID(as_uuid=True), ForeignKey("workflow_executions.id"), nullable=False)
    
    # Log details
    log_type = Column(Enum(ExecutionType), default=ExecutionType.INFO, nullable=False)
    message = Column(Text, nullable=False)
    details = Column(JSON, nullable=True)
    
    # Context
    agent_name = Column(String(255), nullable=True)
    crew_name = Column(String(255), nullable=True)
    task_name = Column(String(255), nullable=True)
    
    # Metadata
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    workflow_execution = relationship("WorkflowExecution", back_populates="logs")
    
    # Indexes
    __table_args__ = (
        Index("idx_exec_log_workflow", "workflow_execution_id"),
        Index("idx_exec_log_type", "log_type"),
        Index("idx_exec_log_timestamp", "timestamp"),
    )


class PerformanceMetric(Base):
    """Performance metrics model"""
    __tablename__ = "performance_metrics"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Metric details
    metric_name = Column(String(100), nullable=False, index=True)
    metric_value = Column(Float, nullable=False)
    metric_unit = Column(String(50), nullable=True)
    
    # Context
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=True)
    crew_id = Column(UUID(as_uuid=True), ForeignKey("crews.id"), nullable=True)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=True)
    
    # Labels
    labels = Column(JSON, default=dict, nullable=False)
    
    # Timestamp
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Indexes
    __table_args__ = (
        Index("idx_metric_name", "metric_name"),
        Index("idx_metric_recorded", "recorded_at"),
    )