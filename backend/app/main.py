import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any

import uvicorn
from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import engine, Base, get_db
from app.core.logging import setup_logging, get_logger
from app.core.redis import redis_client
from app.api.v1 import agents, crews, workflows, monitoring, auth
from app.api.websocket import websocket_manager
from app.services.cerebras_service import CerebrasService
from app.services.crewai_service import CrewAIService
from app.services.monitoring_service import MonitoringService
from app.services.workflow_engine import WorkflowEngine

# Setup logging
setup_logging()
logger = get_logger(__name__)

# Global services
cerebras_service: CerebrasService = None
crewai_service: CrewAIService = None
monitoring_service: MonitoringService = None
workflow_engine: WorkflowEngine = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    
    # Startup
    logger.info("Starting CrewNexus API...", app_name=settings.APP_NAME, version=settings.APP_VERSION)
    
    try:
        # Initialize Redis
        await redis_client.initialize()
        
        # Initialize services
        global cerebras_service, crewai_service, monitoring_service, workflow_engine
        
        cerebras_service = CerebrasService()
        await cerebras_service.initialize()
        
        crewai_service = CrewAIService(cerebras_service)
        
        monitoring_service = MonitoringService()
        await monitoring_service.initialize()
        
        workflow_engine = WorkflowEngine(crewai_service, monitoring_service)
        
        # Create database tables
        logger.info("Creating database tables...")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        logger.info("Database tables created successfully")
        
        logger.info("CrewNexus API started successfully")
        
        yield
        
    except Exception as e:
        logger.error("Failed to start CrewNexus API", error=str(e))
        raise
    
    finally:
        # Shutdown
        logger.info("Shutting down CrewNexus API...")
        
        # Cleanup services
        if cerebras_service:
            await cerebras_service.cleanup()
        
        if monitoring_service:
            await monitoring_service.cleanup()
        
        # Close Redis connection
        await redis_client.close()
        
        # Close database connection
        await engine.dispose()
        
        logger.info("CrewNexus API shut down successfully")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="Multi-Agent Orchestration Platform with CrewAI and Cerebras AI",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions"""
    
    logger.error(
        "HTTP exception occurred",
        status_code=exc.status_code,
        detail=exc.detail,
        path=request.url.path
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.status_code,
                "message": exc.detail,
                "path": request.url.path
            }
    }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions"""
    
    logger.error(
        "Unhandled exception occurred",
        error=str(exc),
        error_type=type(exc).__name__,
        path=request.url.path
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": 500,
                "message": "Internal server error",
                "path": request.url.path
            }
        }
    )


# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["authentication"])
app.include_router(agents.router, prefix="/api/agents", tags=["agents"])
app.include_router(crews.router, prefix="/api/crews", tags=["crews"])
app.include_router(workflows.router, prefix="/api/workflows", tags=["workflows"])
app.include_router(monitoring.router, prefix="/api/monitoring", tags=["monitoring"])


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint"""
    
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
        "status": "operational"
    }


# Health check endpoint
@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """Health check endpoint"""
    
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.APP_VERSION,
        "components": {}
    }
    
    # Check database
    try:
        await db.execute("SELECT 1")
        health_status["components"]["database"] = "healthy"
    except Exception as e:
        health_status["components"]["database"] = f"unhealthy: {str(e)}"
        health_status["status"] = "degraded"
    
    # Check Redis
    try:
        await redis_client._client.ping()
        health_status["components"]["redis"] = "healthy"
    except Exception as e:
        health_status["components"]["redis"] = f"unhealthy: {str(e)}"
        health_status["status"] = "degraded"
    
    # Check Cerebras API
    try:
        if cerebras_service:
            cerebras_health = await cerebras_service.check_health()
            health_status["components"]["cerebras_api"] = cerebras_health["status"]
            if cerebras_health["status"] != "healthy":
                health_status["status"] = "degraded"
        else:
            health_status["components"]["cerebras_api"] = "not_initialized"
    except Exception as e:
        health_status["components"]["cerebras_api"] = f"unhealthy: {str(e)}"
        health_status["status"] = "degraded"
    
    return health_status


# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    
    await websocket_manager.connect(websocket)
    
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
            
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)


# Metrics endpoint for Prometheus
@app.get("/metrics")
async def get_metrics():
    """Prometheus metrics endpoint"""
    
    # This would return metrics in Prometheus format
    # For now, return basic metrics
    return """
# HELP crewnexus_api_requests_total Total number of API requests
# TYPE crewnexus_api_requests_total counter
crewnexus_api_requests_total 1000

# HELP crewnexus_api_request_duration_seconds API request duration in seconds
# TYPE crewnexus_api_request_duration_seconds histogram
crewnexus_api_request_duration_seconds_bucket{le="0.1"} 900
crewnexus_api_request_duration_seconds_bucket{le="0.5"} 950
crewnexus_api_request_duration_seconds_bucket{le="1.0"} 990
crewnexus_api_request_duration_seconds_bucket{le="+Inf"} 1000
crewnexus_api_request_duration_seconds_sum 45.2
crewnexus_api_request_duration_seconds_count 1000
    """


# Service dependencies
def get_cerebras_service():
    """Get Cerebras service instance"""
    return cerebras_service


def get_crewai_service():
    """Get CrewAI service instance"""
    return crewai_service


def get_monitoring_service():
    """Get monitoring service instance"""
    return monitoring_service


def get_workflow_engine():
    """Get workflow engine instance"""
    return workflow_engine


# Add service dependencies to app state
app.dependency_overrides = {
    CerebrasService: get_cerebras_service,
    CrewAIService: get_crewai_service,
    MonitoringService: get_monitoring_service,
    WorkflowEngine: get_workflow_engine
}


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info" if not settings.DEBUG else "debug"
    )