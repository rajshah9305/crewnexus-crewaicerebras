import asyncio
import json
from typing import Dict, Set, List
from datetime import datetime
from uuid import UUID
from fastapi import WebSocket, WebSocketDisconnect

from app.core.logging import get_logger
from app.schemas.monitoring import WebSocketMessage, ExecutionUpdateMessage, MetricsUpdateMessage

logger = get_logger(__name__)


class ConnectionManager:
    """WebSocket connection manager for real-time updates"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.subscriptions: Dict[str, Set[str]] = {
            "executions": set(),
            "metrics": set(),
            "alerts": set(),
            "logs": set()
        }
        self._broadcast_task: asyncio.Task = None
    
    async def connect(self, websocket: WebSocket):
        """Accept new WebSocket connection"""
        await websocket.accept()
        connection_id = str(id(websocket))
        self.active_connections[connection_id] = websocket
        
        logger.info("WebSocket connection established", connection_id=connection_id)
        
        # Send welcome message
        await self.send_personal_message(
            connection_id,
            WebSocketMessage(
                type="connected",
                data={"message": "Connected to CrewNexus real-time updates", "timestamp": datetime.utcnow().isoformat()}
            )
        )
        
        # Start broadcast task if not already running
        if not self._broadcast_task:
            self._broadcast_task = asyncio.create_task(self._broadcast_loop())
    
    def disconnect(self, websocket: WebSocket):
        """Remove WebSocket connection"""
        connection_id = str(id(websocket))
        
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
            
            # Remove from all subscriptions
            for subscription_type in self.subscriptions:
                self.subscriptions[subscription_type].discard(connection_id)
            
            logger.info("WebSocket connection closed", connection_id=connection_id)
        
        # Stop broadcast task if no connections
        if not self.active_connections and self._broadcast_task:
            self._broadcast_task.cancel()
            self._broadcast_task = None
    
    async def send_personal_message(self, connection_id: str, message: WebSocketMessage):
        """Send message to specific connection"""
        
        if connection_id in self.active_connections:
            try:
                await self.active_connections[connection_id].send_text(message.model_dump_json())
            except Exception as e:
                logger.error("Failed to send personal message", connection_id=connection_id, error=str(e))
                self.disconnect(self.active_connections[connection_id])
    
    async def broadcast(self, message: WebSocketMessage, subscription_type: str = None):
        """Broadcast message to all connected clients or specific subscription"""
        
        if subscription_type and subscription_type in self.subscriptions:
            connection_ids = self.subscriptions[subscription_type]
        else:
            connection_ids = self.active_connections.keys()
        
        disconnected = []
        
        for connection_id in connection_ids:
            if connection_id in self.active_connections:
                try:
                    await self.active_connections[connection_id].send_text(message.model_dump_json())
                except Exception as e:
                    logger.error("Failed to broadcast message", connection_id=connection_id, error=str(e))
                    disconnected.append(connection_id)
        
        # Clean up disconnected clients
        for connection_id in disconnected:
            if connection_id in self.active_connections:
                self.disconnect(self.active_connections[connection_id])
    
    async def subscribe(self, connection_id: str, subscription_type: str):
        """Subscribe connection to a specific update type"""
        
        if subscription_type in self.subscriptions:
            self.subscriptions[subscription_type].add(connection_id)
            
            await self.send_personal_message(
                connection_id,
                WebSocketMessage(
                    type="subscribed",
                    data={"subscription_type": subscription_type}
                )
            )
    
    async def unsubscribe(self, connection_id: str, subscription_type: str):
        """Unsubscribe connection from a specific update type"""
        
        if subscription_type in self.subscriptions:
            self.subscriptions[subscription_type].discard(connection_id)
            
            await self.send_personal_message(
                connection_id,
                WebSocketMessage(
                    type="unsubscribed",
                    data={"subscription_type": subscription_type}
                )
            )
    
    async def _broadcast_loop(self):
        """Background loop for broadcasting periodic updates"""
        
        while True:
            try:
                await asyncio.sleep(30)  # Broadcast every 30 seconds
                
                # Send heartbeat
                await self.broadcast(
                    WebSocketMessage(
                        type="heartbeat",
                        data={"timestamp": datetime.utcnow().isoformat()}
                    )
                )
                
                # Send metrics update
                metrics_message = MetricsUpdateMessage(
                    type="metrics_update",
                    metrics={
                        "active_connections": len(self.active_connections),
                        "subscriptions": {
                            sub_type: len(connections)
                            for sub_type, connections in self.subscriptions.items()
                        }
                    },
                    labels={"source": "connection_manager"}
                )
                
                await self.broadcast(metrics_message, subscription_type="metrics")
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Error in broadcast loop", error=str(e))
    
    async def handle_message(self, connection_id: str, message_data: str):
        """Handle incoming WebSocket message"""
        
        try:
            message = json.loads(message_data)
            message_type = message.get("type")
            
            if message_type == "subscribe":
                subscription_type = message.get("subscription_type")
                if subscription_type:
                    await self.subscribe(connection_id, subscription_type)
            
            elif message_type == "unsubscribe":
                subscription_type = message.get("subscription_type")
                if subscription_type:
                    await self.unsubscribe(connection_id, subscription_type)
            
            elif message_type == "ping":
                await self.send_personal_message(
                    connection_id,
                    WebSocketMessage(
                        type="pong",
                        data={"timestamp": datetime.utcnow().isoformat()}
                    )
                )
            
            else:
                logger.warning("Unknown message type", connection_id=connection_id, message_type=message_type)
                
        except json.JSONDecodeError:
            logger.error("Invalid JSON received", connection_id=connection_id)
        except Exception as e:
            logger.error("Error handling message", connection_id=connection_id, error=str(e))


class ExecutionUpdateManager:
    """Manager for execution-related WebSocket updates"""
    
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
    
    async def send_execution_update(
        self,
        execution_id: UUID,
        workflow_id: UUID,
        status: str,
        progress: Optional[float] = None,
        message: Optional[str] = None,
        details: Optional[Dict] = None
    ):
        """Send execution update to subscribed clients"""
        
        update_message = ExecutionUpdateMessage(
            type="execution_update",
            execution_id=execution_id,
            workflow_id=workflow_id,
            status=status,
            progress=progress,
            message=message,
            data=details or {}
        )
        
        await self.connection_manager.broadcast(update_message, subscription_type="executions")
    
    async def send_execution_started(self, execution_id: UUID, workflow_id: UUID, workflow_name: str):
        """Send execution started notification"""
        
        await self.send_execution_update(
            execution_id=execution_id,
            workflow_id=workflow_id,
            status="started",
            message=f"Workflow '{workflow_name}' execution started"
        )
    
    async def send_execution_progress(
        self,
        execution_id: UUID,
        workflow_id: UUID,
        progress: float,
        message: str,
        current_task: Optional[str] = None
    ):
        """Send execution progress update"""
        
        await self.send_execution_update(
            execution_id=execution_id,
            workflow_id=workflow_id,
            status="running",
            progress=progress,
            message=message,
            details={"current_task": current_task}
        )
    
    async def send_execution_completed(
        self,
        execution_id: UUID,
        workflow_id: UUID,
        duration_seconds: float,
        result: Optional[str] = None
    ):
        """Send execution completed notification"""
        
        await self.send_execution_update(
            execution_id=execution_id,
            workflow_id=workflow_id,
            status="completed",
            message=f"Workflow execution completed in {duration_seconds:.2f} seconds",
            details={
                "duration_seconds": duration_seconds,
                "result": result
            }
        )
    
    async def send_execution_failed(
        self,
        execution_id: UUID,
        workflow_id: UUID,
        error: str,
        duration_seconds: Optional[float] = None
    ):
        """Send execution failed notification"""
        
        await self.send_execution_update(
            execution_id=execution_id,
            workflow_id=workflow_id,
            status="failed",
            message=f"Workflow execution failed: {error}",
            details={
                "error": error,
                "duration_seconds": duration_seconds
            }
        )
    
    async def send_agent_execution_update(
        self,
        execution_id: UUID,
        agent_name: str,
        task: str,
        status: str,
        result: Optional[str] = None
    ):
        """Send agent execution update"""
        
        await self.send_execution_update(
            execution_id=execution_id,
            workflow_id=execution_id,  # Use execution_id as workflow_id for agent updates
            status=status,
            message=f"Agent '{agent_name}' {status}: {task[:100]}...",
            details={
                "agent_name": agent_name,
                "task": task,
                "result": result
            }
        )


class AlertManager:
    """Manager for alert-related WebSocket updates"""
    
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
    
    async def send_alert(self, alert_type: str, message: str, severity: str, details: Optional[Dict] = None):
        """Send alert to subscribed clients"""
        
        alert_message = WebSocketMessage(
            type="alert",
            data={
                "alert_type": alert_type,
                "message": message,
                "severity": severity,
                "details": details or {},
                "timestamp": datetime.utcnow().isoformat()
            }
        )
        
        await self.connection_manager.broadcast(alert_message, subscription_type="alerts")
    
    async def send_system_alert(self, message: str, severity: str = "warning"):
        """Send system-level alert"""
        
        await self.send_alert("system", message, severity)
    
    async def send_performance_alert(self, metric_name: str, value: float, threshold: float):
        """Send performance alert"""
        
        await self.send_alert(
            "performance",
            f"Performance alert: {metric_name} = {value} (threshold: {threshold})",
            "warning",
            {
                "metric_name": metric_name,
                "value": value,
                "threshold": threshold
            }
        )


# Global instances
connection_manager = ConnectionManager()
execution_update_manager = ExecutionUpdateManager(connection_manager)
alert_manager = AlertManager(connection_manager)


# Export managers
websocket_manager = connection_manager
execution_manager = execution_update_manager
alert_manager_instance = alert_manager