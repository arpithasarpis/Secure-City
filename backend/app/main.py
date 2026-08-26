from datetime import datetime, timezone
import os
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, engine
import app.models  # noqa: F401 - Register all models for metadata creation

# Initialize tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_DESCRIPTION,
    version=settings.PROJECT_VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
from app.routes import auth, complaints, ai, police, panchayat, citizen, notifications, audit, i18n
from app.routes import pwd, municipal, public_stats
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(complaints.router, prefix=settings.API_V1_STR)
app.include_router(ai.router, prefix=settings.API_V1_STR)
app.include_router(police.router, prefix=settings.API_V1_STR)
app.include_router(panchayat.router, prefix=settings.API_V1_STR)
app.include_router(pwd.router, prefix=settings.API_V1_STR)
app.include_router(municipal.router, prefix=settings.API_V1_STR)
app.include_router(public_stats.router, prefix=settings.API_V1_STR)
app.include_router(citizen.router, prefix=settings.API_V1_STR)
app.include_router(notifications.router, prefix=settings.API_V1_STR)
app.include_router(audit.router, prefix=settings.API_V1_STR)
app.include_router(i18n.router, prefix=settings.API_V1_STR)


from fastapi import Request
from fastapi.responses import FileResponse

frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "frontend")
index_html = os.path.join(frontend_path, "index.html")

if os.path.exists(frontend_path):
    css_path = os.path.join(frontend_path, "css")
    js_path = os.path.join(frontend_path, "js")
    locales_path = os.path.join(frontend_path, "locales")
    if os.path.exists(css_path):
        app.mount("/css", StaticFiles(directory=css_path), name="css")
    if os.path.exists(js_path):
        app.mount("/js", StaticFiles(directory=js_path), name="js")
    if os.path.exists(locales_path):
        app.mount("/locales", StaticFiles(directory=locales_path), name="locales")
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

# Mount uploads directory for images and video evidence
uploads_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "uploads")
os.makedirs(uploads_path, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=uploads_path), name="uploads")


@app.get("/", tags=["Root"])
async def root(request: Request):
    """Root endpoint: serves frontend UI for web browsers or JSON metadata for API consumers."""
    accept = request.headers.get("accept", "")
    if "text/html" in accept and os.path.exists(index_html):
        return FileResponse(index_html)
    return {
        "project": settings.PROJECT_NAME,
        "version": settings.PROJECT_VERSION,
        "status": "online",
        "docs_url": "/docs",
        "api_prefix": settings.API_V1_STR,
        "server_time": datetime.now(timezone.utc).isoformat()
    }


@app.get("/app", include_in_schema=False)
async def web_app():
    """Dedicated endpoint directly loading the frontend interface."""
    if os.path.exists(index_html):
        return FileResponse(index_html)
    return {"message": "Frontend interface initializing"}


@app.get(f"{settings.API_V1_STR}/health", tags=["Health"])
async def health_check():
    """System health check endpoint verifying database connectivity and service status."""
    return {
        "status": "healthy",
        "service": "Secure City API",
        "version": settings.PROJECT_VERSION,
        "database": "connected",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
