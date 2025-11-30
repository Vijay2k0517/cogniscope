from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
from typing import AsyncGenerator

from app.utils.websockets_patch import ensure_websockets_asyncio

ensure_websockets_asyncio()

from app.core.config import settings
from app.core.logging_config import setup_logging
from app.database.session import engine, Base
from app.api import auth, projects, documents, chat, analytics, reports, collaboration

# Set up logging
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    Application lifespan manager for startup and shutdown events.
    """
    # Startup
    logger.info(f"Starting {settings.APP_NAME} API server...")
    
    # Create database tables (skip if connection fails for manual testing)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.warning(f"Database connection failed during startup: {e}")
        logger.warning("API will start without database for endpoint testing")
    
    logger.info(f"API server started on {settings.API_HOST}:{settings.API_PORT}")
    
    yield
    
    # Shutdown
    logger.info("Shutting down API server...")
    try:
        await engine.dispose()
        logger.info("Database connections closed")
    except Exception as e:
        logger.warning(f"Database cleanup failed: {e}")


# Initialize FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Literature Review Assistant with RAG capabilities",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    redirect_slashes=True  # Handle both /api/projects and /api/projects/
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS.split(",") if isinstance(settings.CORS_ORIGINS, str) else settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Global exception handler for unhandled exceptions.
    """
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "message": str(exc) if settings.DEBUG else "An unexpected error occurred"
        }
    )


# Health check endpoint
@app.get("/health")
async def health_check():
    """
    Health check endpoint for monitoring.
    """
    from app.core.supabase import supabase_service
    
    supabase_status = "unknown"
    try:
        client = supabase_service.get_client()
        if client:
            # Simple query to check connection
            # client.table("papers").select("count", count="exact").limit(1).execute()
            supabase_status = "connected"
        else:
            supabase_status = "not_configured"
    except Exception as e:
        supabase_status = f"error: {str(e)}"
    
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": "1.0.0",
        "environment": settings.APP_ENV,
        "supabase": supabase_status
    }


@app.get("/")
async def root():
    """
    Root endpoint with API information.
    """
    return {
        "app": settings.APP_NAME,
        "version": "1.0.0",
        "description": "AI-powered Literature Review Assistant",
        "docs": "/docs",
        "health": "/health"
    }


# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(projects.router, prefix="/api/projects", tags=["Projects"])
app.include_router(documents.router, prefix="/api/documents", tags=["Documents"])
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(reports.router, prefix="/api/reports", tags=["Reports"])
app.include_router(collaboration.router, prefix="/api/collaboration", tags=["Collaboration"])


# Serve built frontend (SPA) from ../frontend/build if present
build_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "build"))
if os.path.exists(build_dir):
    app.mount("/static", StaticFiles(directory=os.path.join(build_dir, "static")), name="static")

    @app.get("/manifest.json")
    async def frontend_manifest():
        manifest_path = os.path.join(build_dir, "manifest.json")
        if os.path.exists(manifest_path):
            return FileResponse(manifest_path)
        return JSONResponse(status_code=404, content={"detail": "manifest.json not found"})

    # SPA fallback disabled - use frontend dev server at :3000 for development
    # Uncomment for production serving from backend:
    # @app.api_route("/{full_path:path}", methods=["GET"], include_in_schema=False)
    # async def spa_fallback(request: Request, full_path: str):
    #     if full_path.startswith("api"):
    #         raise HTTPException(status_code=404, detail="Not Found")
    #     index_path = os.path.join(build_dir, "index.html")
    #     if os.path.exists(index_path):
    #         return FileResponse(index_path)
    #     raise HTTPException(status_code=404, detail="Page not found")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
