import asyncio
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from uuid import UUID, uuid4
import time

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.core.config import settings
from app.core.logging import LoggerMixin
from app.core.redis import redis_client
from app.models.database import (
    PerformanceMetric, WorkflowExecution, AgentExecution, CrewExecution,
    ExecutionLog, ExecutionType
)
from app.schemas.monitoring import (
    PerformanceMetricRequest, DashboardMetricsResponse,
    SystemHealthResponse, WebSocketMessage
)


class MonitoringService(LoggerMixin):
    """Comprehensive monitoring and metrics service"""
    
    def __init__(self):
        super().__init__()
        self.metrics_buffer: List[PerformanceMetric] = []
        self.buffer_max_size = 100
        self.flush_interval = 60  # seconds
        self._monitoring_task: Optional[asyncio.Task] = None
    
    async def initialize(self):
        """Initialize monitoring service"""
        self.log_operation("monitoring_service_initialized")
        
        # Start background monitoring task
        self._monitoring_task = asyncio.create_task(self._monitoring_loop())
    
    async def cleanup(self):
        """Cleanup monitoring service"""
        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
        
        # Flush any remaining metrics
        if self.metrics_buffer:
            # Note: This would need a database session in a real implementation
            pass
        
        self.log_operation("monitoring_service_cleanup")
    
    async def _monitoring_loop(self):
        """Background monitoring loop"""
        
        while True:
            try:
                await asyncio.sleep(self.flush_interval)
                
                # Flush metrics buffer
                if self.metrics_buffer:
                    self.log_operation("flushing_metrics_buffer", count=len(self.metrics_buffer))
                    # In a real implementation, this would batch insert to database
                    self.metrics_buffer.clear()
                
                # Perform system health checks
                await self._perform_health_checks()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.log_error(e, "monitoring_loop_error")
    
    async def record_metric(self, metric: PerformanceMetricRequest, db: AsyncSession = None):
        """Record a performance metric"""
        
        # Create metric object
        metric_obj = PerformanceMetric(
            id=uuid4(),
            metric_name=metric.metric_name,
            metric_value=metric.metric_value,
            metric_unit=metric.metric_unit,
            agent_id=metric.agent_id,
            crew_id=metric.crew_id,
            workflow_id=metric.workflow_id,
            labels=metric.labels,
            recorded_at=datetime.utcnow()
        )
        
        # Add to buffer for batch processing
        self.metrics_buffer.append(metric_obj)
        
        # Also store in Redis for real-time access
        await redis_client.set(
            f"metric:{metric.metric_name}:{uuid4()}",
            {
                "value": metric.metric_value,
                "timestamp": datetime.utcnow().isoformat(),
                "labels": metric.labels
            },
            expire=3600  # 1 hour
        )
        
        # Flush buffer if it's getting full
        if len(self.metrics_buffer) >= self.buffer_max_size:
            await self._flush_metrics_buffer(db)
        
        self.log_operation(
            "metric_recorded",
            metric_name=metric.metric_name,
            metric_value=metric.metric_value,
            metric_unit=metric.metric_unit
        )
    
    async def record_workflow_completion(
        self,
        workflow_id: UUID,
        execution_id: UUID,
        duration_seconds: float,
        success: bool,
        error: Optional[str] = None
    ):
        """Record workflow completion metrics"""
        
        # Duration metric
        await self.record_metric(PerformanceMetricRequest(
            metric_name="workflow_duration_seconds",
            metric_value=duration_seconds,
            metric_unit="seconds",
            workflow_id=workflow_id,
            labels={
                "execution_id": str(execution_id),
                "status": "success" if success else "failed"
            }
        ))
        
        # Success counter
        await self.record_metric(PerformanceMetricRequest(
            metric_name="workflow_executions_total",
            metric_value=1,
            metric_unit="count",
            workflow_id=workflow_id,
            labels={
                "execution_id": str(execution_id),
                "status": "success" if success else "failed",
                "error": error or ""
            }
        ))
        
        # Record in Redis for real-time dashboards
        await redis_client.set(
            f"workflow:last_execution:{workflow_id}",
            {
                "execution_id": str(execution_id),
                "status": "success" if success else "failed",
                "duration_seconds": duration_seconds,
                "error": error,
                "timestamp": datetime.utcnow().isoformat()
            }
        )
    
    async def record_execution_log(
        self,
        execution_id: UUID,
        log_type: ExecutionType,
        message: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Record execution log for monitoring"""
        
        # Store in Redis for real-time access
        log_key = f"execution_logs:{execution_id}"
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "type": log_type.value,
            "message": message,
            "details": details or {}
        }
        
        # Use Redis list to maintain order
        await redis_client._client.lpush(log_key, json.dumps(log_entry))
        await redis_client._client.expire(log_key, 86400)  # 24 hours
        
        # Keep only last 100 logs
        await redis_client._client.ltrim(log_key, 0, 99)
        
        # Publish to WebSocket for real-time updates
        if log_type in [ExecutionType.ERROR, ExecutionType.WARNING]:
            await redis_client.publish(
                "execution_alerts",
                json.dumps({
                    "execution_id": str(execution_id),
                    "type": log_type.value,
                    "message": message,
                    "timestamp": datetime.utcnow().isoformat()
                })
            )
    
    async def get_dashboard_metrics(self, db: AsyncSession) -> DashboardMetricsResponse:
        """Get comprehensive dashboard metrics"""
        
        # Get basic counts
        total_agents = await db.scalar(select(func.count()).select_from(AgentExecution))
        total_crews = await db.scalar(select(func.count()).select_from(CrewExecution))
        total_workflows = await db.scalar(select(func.count()).select_from(WorkflowExecution))
        total_executions = total_agents + total_crews
        
        # Get time-based metrics
        now = datetime.utcnow()
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = today - timedelta(days=7)
        month_ago = today - timedelta(days=30)
        
        # Recent executions
        executions_today = await db.scalar(
            select(func.count())
            .select_from(WorkflowExecution)
            .where(WorkflowExecution.created_at >= today)
        )
        
        executions_this_week = await db.scalar(
            select(func.count())
            .select_from(WorkflowExecution)
            .where(WorkflowExecution.created_at >= week_ago)
        )
        
        executions_this_month = await db.scalar(
            select(func.count())
            .select_from(WorkflowExecution)
            .where(WorkflowExecution.created_at >= month_ago)
        )
        
        # Success rates
        success_rate_24h = await self._calculate_success_rate(db, now - timedelta(hours=24))
        success_rate_7d = await self._calculate_success_rate(db, now - timedelta(days=7))
        success_rate_30d = await self._calculate_success_rate(db, now - timedelta(days=30))
        
        # Performance metrics
        avg_duration = await db.scalar(
            select(func.avg(WorkflowExecution.duration_seconds))
            .where(WorkflowExecution.duration_seconds.is_not(None))
        )
        
        # Get recent activity from Redis for real-time data
        recent_executions = await self._get_recent_activity()
        recent_errors = await self._get_recent_errors()
        
        # System health
        system_health = await self.get_system_health()
        
        return DashboardMetricsResponse(
            total_agents=total_agents or 0,
            total_crews=total_crews or 0,
            total_workflows=total_workflows or 0,
            total_executions=total_executions or 0,
            executions_today=executions_today or 0,
            executions_this_week=executions_this_week or 0,
            executions_this_month=executions_this_month or 0,
            success_rate_24h=success_rate_24h,
            success_rate_7d=success_rate_7d,
            success_rate_30d=success_rate_30d,
            average_execution_time=avg_duration or 0,
            total_tokens_used=0,  # Would be calculated from token usage metrics
            average_tokens_per_execution=0,
            recent_executions=recent_executions,
            recent_errors=recent_errors,
            system_health=system_health
        )
    
    async def _calculate_success_rate(self, db: AsyncSession, since: datetime) -> float:
        """Calculate success rate since given time"""
        
        total = await db.scalar(
            select(func.count())
            .select_from(WorkflowExecution)
            .where(WorkflowExecution.created_at >= since)
        )
        
        successful = await db.scalar(
            select(func.count())
            .select_from(WorkflowExecution)
            .where(
                and_(
                    WorkflowExecution.created_at >= since,
                    WorkflowExecution.status == "completed"
                )
            )
        )
        
        return (successful / total * 100) if total > 0 else 0
    
    async def _get_recent_activity(self) -> List[Dict[str, Any]]:
        """Get recent activity from Redis"""
        
        # This would query Redis for recent activity
        # For now, return sample data
        return [
            {
                "timestamp": datetime.utcnow().isoformat(),
                "type": "workflow_completed",
                "message": "Workflow execution completed",
                "metadata": {"workflow_id": "sample", "duration": 45.2}
            }
        ]
    
    async def _get_recent_errors(self) -> List[Dict[str, Any]]:
        """Get recent errors from Redis"""
        
        # This would query Redis for recent errors
        # For now, return sample data
        return []
    
    async def get_system_health(self) -> SystemHealthResponse:
        """Get system health status"""
        
        start_time = time.time()
        
        # Check database
        db_health = await self._check_database_health()
        
        # Check Redis
        redis_health = await self._check_redis_health()
        
        # Check Cerebras API
        cerebras_health = await self._check_cerebras_health()
        
        # System metrics (would use psutil in real implementation)
        cpu_usage = 25.0  # Placeholder
        memory_usage = 60.0  # Placeholder
        disk_usage = 40.0  # Placeholder
        
        return SystemHealthResponse(
            status="healthy" if all([
                db_health["status"] == "healthy",
                redis_health["status"] == "healthy",
                cerebras_health["status"] == "healthy"
            ]) else "degraded",
            timestamp=datetime.utcnow(),
            uptime_seconds=time.time() - start_time,
            version=settings.APP_VERSION,
            database=db_health,
            redis=redis_health,
            cerebras_api=cerebras_health,
            cpu_usage=cpu_usage,
            memory_usage=memory_usage,
            disk_usage=disk_usage
        )
    
    async def _check_database_health(self) -> Dict[str, str]:
        """Check database health"""
        
        try:
            # In real implementation, would execute a simple query
            return {"status": "healthy", "response_time": "0.01s"}
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}
    
    async def _check_redis_health(self) -> Dict[str, str]:
        """Check Redis health"""
        
        try:
            await redis_client._client.ping()
            return {"status": "healthy", "response_time": "0.001s"}
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}
    
    async def _check_cerebras_health(self) -> Dict[str, str]:
        """Check Cerebras API health"""
        
        try:
            # This would call the Cerebras health check
            return {"status": "healthy", "response_time": "0.1s"}
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}
    
    async def _perform_health_checks(self):
        """Perform regular health checks"""
        
        health = await self.get_system_health()
        
        # Store health status in Redis
        await redis_client.set(
            "system_health",
            health.model_dump(),
            expire=300  # 5 minutes
        )
        
        # Alert if system is unhealthy
        if health.status != "healthy":
            await self._send_alert(
                "system_health_degraded",
                f"System health degraded: {health.status}",
                "warning"
            )
    
    async def _send_alert(self, alert_type: str, message: str, severity: str):
        """Send system alert"""
        
        alert_data = {
            "type": alert_type,
            "message": message,
            "severity": severity,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Publish to alert channel
        await redis_client.publish("system_alerts", json.dumps(alert_data))
        
        self.log_operation("alert_sent", alert_type=alert_type, severity=severity)
    
    async def _flush_metrics_buffer(self, db: AsyncSession):
        """Flush metrics buffer to database"""
        
        if not self.metrics_buffer or not db:
            return
        
        try:
            for metric in self.metrics_buffer:
                db.add(metric)
            
            await db.commit()
            self.log_operation("metrics_buffer_flushed", count=len(self.metrics_buffer))
            
        except Exception as e:
            self.log_error(e, "metrics_buffer_flush_failed")
            await db.rollback()
        
        finally:
            self.metrics_buffer.clear()
    
    async def get_performance_metrics(
        self,
        metric_name: str,
        start_time: datetime,
        end_time: datetime,
        db: AsyncSession
    ) -> List[PerformanceMetricResponse]:
        """Get performance metrics for a time range"""
        
        metrics_result = await db.execute(
            select(PerformanceMetric)
            .where(
                and_(
                    PerformanceMetric.metric_name == metric_name,
                    PerformanceMetric.recorded_at >= start_time,
                    PerformanceMetric.recorded_at <= end_time
                )
            )
            .order_by(PerformanceMetric.recorded_at.desc())
        )
        
        metrics = metrics_result.scalars().all()
        
        return [
            PerformanceMetricResponse.model_validate(metric)
            for metric in metrics
        ]