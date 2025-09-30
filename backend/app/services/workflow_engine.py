import asyncio
import json
from typing import Dict, Any, Optional, List
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.core.logging import LoggerMixin
from app.core.redis import redis_client
from app.models.database import (
    WorkflowModel, WorkflowExecution, AgentExecution, CrewExecution,
    ExecutionLog, WorkflowStatus, ExecutionType
)
from app.services.crewai_service import CrewAIService
from app.services.monitoring_service import MonitoringService
from app.schemas.workflow import WorkflowExecutionRequest


class WorkflowEngine(LoggerMixin):
    """Workflow execution engine with real orchestration"""
    
    def __init__(self, crewai_service: CrewAIService, monitoring_service: MonitoringService):
        super().__init__()
        self.crewai_service = crewai_service
        self.monitoring_service = monitoring_service
        self.active_executions: Dict[str, asyncio.Task] = {}
    
    async def execute_workflow(
        self,
        workflow_id: UUID,
        request: WorkflowExecutionRequest,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """Execute a workflow with real orchestration"""
        
        execution_id = uuid4()
        start_time = datetime.utcnow()
        
        try:
            # Get workflow from database
            workflow_result = await db.execute(
                select(WorkflowModel).where(WorkflowModel.id == workflow_id)
            )
            workflow = workflow_result.scalar_one_or_none()
            
            if not workflow:
                raise ValueError(f"Workflow {workflow_id} not found")
            
            # Create workflow execution record
            execution = WorkflowExecution(
                id=execution_id,
                workflow_id=workflow_id,
                status=WorkflowStatus.PENDING,
                input_data=request.input_data,
                triggered_by=request.triggered_by,
                execution_context=request.context
            )
            db.add(execution)
            await db.commit()
            
            self.log_operation(
                "workflow_execution_started",
                workflow_id=str(workflow_id),
                execution_id=str(execution_id)
            )
            
            # Start execution in background
            execution_task = asyncio.create_task(
                self._run_workflow_execution(execution_id, workflow, request, db)
            )
            self.active_executions[str(execution_id)] = execution_task
            
            # Return immediate response
            return {
                "execution_id": execution_id,
                "workflow_id": workflow_id,
                "status": "started",
                "message": "Workflow execution started",
                "started_at": start_time
            }
            
        except Exception as e:
            self.log_error(e, "workflow_execution_initiation_failed", workflow_id=str(workflow_id))
            raise
    
    async def _run_workflow_execution(
        self,
        execution_id: UUID,
        workflow: WorkflowModel,
        request: WorkflowExecutionRequest,
        db: AsyncSession
    ):
        """Run the actual workflow execution"""
        
        start_time = datetime.utcnow()
        
        try:
            # Update execution status to running
            execution_result = await db.execute(
                select(WorkflowExecution).where(WorkflowExecution.id == execution_id)
            )
            execution = execution_result.scalar_one()
            execution.status = WorkflowStatus.RUNNING
            execution.started_at = start_time
            await db.commit()
            
            # Log execution start
            await self._log_execution_event(
                execution_id, ExecutionType.INFO,
                f"Workflow '{workflow.name}' execution started",
                db
            )
            
            # Execute the workflow based on its configuration
            result = await self._execute_workflow_logic(
                execution_id, workflow, request, db
            )
            
            # Update execution with results
            end_time = datetime.utcnow()
            execution.status = WorkflowStatus.COMPLETED
            execution.completed_at = end_time
            execution.duration_seconds = (end_time - start_time).total_seconds()
            execution.output_data = result
            await db.commit()
            
            # Log completion
            await self._log_execution_event(
                execution_id, ExecutionType.INFO,
                f"Workflow '{workflow.name}' execution completed successfully",
                db
            )
            
            # Send metrics
            await self.monitoring_service.record_workflow_completion(
                workflow_id=workflow.id,
                execution_id=execution_id,
                duration_seconds=execution.duration_seconds,
                success=True
            )
            
        except Exception as e:
            end_time = datetime.utcnow()
            
            # Update execution with error
            execution_result = await db.execute(
                select(WorkflowExecution).where(WorkflowExecution.id == execution_id)
            )
            execution = execution_result.scalar_one()
            execution.status = WorkflowStatus.FAILED
            execution.completed_at = end_time
            execution.duration_seconds = (end_time - start_time).total_seconds()
            execution.error_message = str(e)
            await db.commit()
            
            # Log error
            await self._log_execution_event(
                execution_id, ExecutionType.ERROR,
                f"Workflow '{workflow.name}' execution failed: {str(e)}",
                db,
                details={"error": str(e), "error_type": type(e).__name__}
            )
            
            # Send metrics
            await self.monitoring_service.record_workflow_completion(
                workflow_id=workflow.id,
                execution_id=execution_id,
                duration_seconds=execution.duration_seconds,
                success=False,
                error=str(e)
            )
            
            self.log_error(e, "workflow_execution_failed", execution_id=str(execution_id))
        
        finally:
            # Clean up active execution
            if str(execution_id) in self.active_executions:
                del self.active_executions[str(execution_id)]
    
    async def _execute_workflow_logic(
        self,
        execution_id: UUID,
        workflow: WorkflowModel,
        request: WorkflowExecutionRequest,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """Execute the core workflow logic"""
        
        workflow_config = workflow.workflow_config or {}
        
        # Get the crew for this workflow
        crew = workflow.crew
        if not crew:
            raise ValueError("Workflow has no associated crew")
        
        # Create CrewAI agents from crew members
        agents = []
        crew_members = crew.members
        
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
            
            agent = self.crewai_service.create_agent(agent_config)
            agents.append(agent)
        
        # Create CrewAI crew
        crew_config = {
            "name": crew.name,
            "process_type": crew.process_type,
            "verbose": crew.verbose,
            "memory": workflow_config.get("memory", True),
            "cache": workflow_config.get("cache", True)
        }
        
        crewai_crew = self.crewai_service.create_crew(crew_config, agents)
        
        # Create tasks based on workflow configuration
        tasks = self._create_workflow_tasks(
            workflow_config, agents, request.input_data, execution_id, db
        )
        
        # Execute the crew
        crew_result = await self.crewai_service.execute_crew(
            crew=crewai_crew,
            tasks=tasks,
            inputs=request.input_data,
            context=request.context
        )
        
        # Record crew execution
        await self._record_crew_execution(execution_id, crew, crew_result, db)
        
        return {
            "crew_result": crew_result,
            "workflow_config": workflow_config,
            "execution_metadata": {
                "crew_name": crew.name,
                "agent_count": len(agents),
                "task_count": len(tasks),
                "process_type": crew.process_type
            }
        }
    
    def _create_workflow_tasks(
        self,
        workflow_config: Dict[str, Any],
        agents: List,
        inputs: Dict[str, Any],
        execution_id: UUID,
        db: AsyncSession
    ) -> List:
        """Create tasks based on workflow configuration"""
        
        tasks = []
        task_configs = workflow_config.get("tasks", [])
        
        if not task_configs:
            # Create a default task if no configuration provided
            default_task = {
                "description": f"Execute workflow task with inputs: {inputs}",
                "expected_output": "Complete the assigned task based on the inputs",
                "agent_index": 0
            }
            task_configs = [default_task]
        
        for i, task_config in enumerate(task_configs):
            if i < len(agents):
                agent = agents[i]
            else:
                agent = agents[0]  # Use first agent if not enough agents
            
            task_description = task_config.get("description", "")
            expected_output = task_config.get("expected_output", "")
            
            # Replace template variables in task description
            task_description = self._replace_template_vars(task_description, inputs)
            expected_output = self._replace_template_vars(expected_output, inputs)
            
            task_config_data = {
                "description": task_description,
                "expected_output": expected_output,
                "tools": task_config.get("tools", []),
                "async_execution": task_config.get("async_execution", False)
            }
            
            task = self.crewai_service.create_task(task_config_data, agent)
            tasks.append(task)
            
            # Log task creation
            self._log_execution_event(
                execution_id, ExecutionType.INFO,
                f"Created task: {task_description[:100]}...",
                db
            )
        
        return tasks
    
    def _replace_template_vars(self, template: str, inputs: Dict[str, Any]) -> str:
        """Replace template variables in task descriptions"""
        
        if not template:
            return template
        
        # Simple template replacement - in production, use a proper templating engine
        for key, value in inputs.items():
            placeholder = f"{{{key}}}"
            template = template.replace(placeholder, str(value))
        
        return template
    
    async def _record_crew_execution(
        self,
        execution_id: UUID,
        crew,
        crew_result: Dict[str, Any],
        db: AsyncSession
    ):
        """Record crew execution in database"""
        
        crew_execution = CrewExecution(
            id=uuid4(),
            crew_id=crew.id,
            workflow_execution_id=execution_id,
            process_type=crew.process_type,
            verbose=crew.verbose,
            final_output=crew_result.get("result"),
            token_usage=crew_result.get("token_usage"),
            execution_time_seconds=crew_result.get("execution_time_seconds"),
            started_at=crew_result.get("started_at"),
            completed_at=crew_result.get("completed_at")
        )
        
        db.add(crew_execution)
        await db.commit()
    
    async def _log_execution_event(
        self,
        execution_id: UUID,
        log_type: ExecutionType,
        message: str,
        db: AsyncSession,
        details: Dict[str, Any] = None
    ):
        """Log an execution event"""
        
        log_entry = ExecutionLog(
            id=uuid4(),
            workflow_execution_id=execution_id,
            log_type=log_type,
            message=message,
            details=details or {},
            timestamp=datetime.utcnow()
        )
        
        db.add(log_entry)
        await db.commit()
        
        # Also send to monitoring service
        await self.monitoring_service.record_execution_log(
            execution_id=execution_id,
            log_type=log_type,
            message=message,
            details=details
        )
    
    async def get_execution_status(self, execution_id: UUID, db: AsyncSession) -> Dict[str, Any]:
        """Get the status of a workflow execution"""
        
        execution_result = await db.execute(
            select(WorkflowExecution).where(WorkflowExecution.id == execution_id)
        )
        execution = execution_result.scalar_one_or_none()
        
        if not execution:
            return {"error": "Execution not found"}
        
        # Get logs
        logs_result = await db.execute(
            select(ExecutionLog)
            .where(ExecutionLog.workflow_execution_id == execution_id)
            .order_by(ExecutionLog.timestamp.desc())
            .limit(50)
        )
        logs = logs_result.scalars().all()
        
        return {
            "execution_id": execution_id,
            "status": execution.status.value,
            "started_at": execution.started_at,
            "completed_at": execution.completed_at,
            "duration_seconds": execution.duration_seconds,
            "input_data": execution.input_data,
            "output_data": execution.output_data,
            "error_message": execution.error_message,
            "logs": [
                {
                    "timestamp": log.timestamp,
                    "type": log.log_type.value,
                    "message": log.message,
                    "details": log.details
                }
                for log in logs
            ]
        }
    
    async def cancel_execution(self, execution_id: UUID) -> Dict[str, Any]:
        """Cancel a running workflow execution"""
        
        if str(execution_id) in self.active_executions:
            task = self.active_executions[str(execution_id)]
            task.cancel()
            
            try:
                await task
            except asyncio.CancelledError:
                pass
            
            del self.active_executions[str(execution_id)]
            
            return {
                "execution_id": execution_id,
                "status": "cancelled",
                "message": "Execution cancelled successfully"
            }
        
        return {
            "execution_id": execution_id,
            "status": "not_found",
            "message": "Execution not found or already completed"
        }
    
    async def get_workflow_metrics(self, workflow_id: UUID, db: AsyncSession) -> Dict[str, Any]:
        """Get metrics for a workflow"""
        
        # Get execution statistics
        executions_result = await db.execute(
            select(WorkflowExecution)
            .where(WorkflowExecution.workflow_id == workflow_id)
        )
        executions = executions_result.scalars().all()
        
        total_executions = len(executions)
        successful_executions = len([e for e in executions if e.status == WorkflowStatus.COMPLETED])
        failed_executions = len([e for e in executions if e.status == WorkflowStatus.FAILED])
        
        # Calculate success rate
        success_rate = (successful_executions / total_executions * 100) if total_executions > 0 else 0
        
        # Calculate average duration
        completed_executions = [e for e in executions if e.duration_seconds is not None]
        avg_duration = (
            sum(e.duration_seconds for e in completed_executions) / len(completed_executions)
            if completed_executions else None
        )
        
        return {
            "workflow_id": workflow_id,
            "total_executions": total_executions,
            "successful_executions": successful_executions,
            "failed_executions": failed_executions,
            "success_rate": success_rate,
            "average_duration_seconds": avg_duration,
            "last_execution_at": max([e.created_at for e in executions]) if executions else None
        }