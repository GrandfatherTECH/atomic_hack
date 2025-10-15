import os
import sys
from pathlib import Path

# Add the app directory to the Python path so we can import our modules
sys.path.append(str(Path(__file__).parent))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import our custom modules
from app.core.config import Config
from app.core.logger import setup_logger
from app.core.opensearch_client import opensearch_client
from app.core.task_queue import task_queue

# Import API routes
from app.api import routes

# Middleware для обработки proxy headers (Cloudflare, nginx и т.д.)
class ProxyHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        # Проверяем X-Forwarded-Proto от прокси
        forwarded_proto = request.headers.get("x-forwarded-proto")
        if forwarded_proto:
            request.scope["scheme"] = forwarded_proto
        
        # Проверяем CF-Visitor от Cloudflare
        cf_visitor = request.headers.get("cf-visitor")
        if cf_visitor and "https" in cf_visitor:
            request.scope["scheme"] = "https"
            
        response = await call_next(request)
        return response

# Ensure data directories exist at startup
Config.DATA_DIR.mkdir(parents=True, exist_ok=True)
Config.PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="AutoPresentation API",
    description="""
## 🚀 AutoPresentation API - Полная документация

Автоматическая генерация презентаций на основе загруженных документов.

### Основные возможности:
- 📁 **Управление проектами**: создание, удаление, настройки
- 📤 **Загрузка файлов**: PDF, DOCX, XLSX, PPTX
- 🔍 **Индексация**: OpenSearch + векторные embeddings
- 🎨 **Генерация слайдов**: AI-powered структура и контент
- 📊 **Экспорт**: PPTX, PDF презентации
- ⚙️ **Асинхронные задачи**: RQ worker для фоновой обработки

### Архитектура:
- **Backend**: FastAPI + Python 3.11+
- **Queue**: Redis Queue (RQ)
- **Search**: OpenSearch
- **AI**: Viberouter API (multi-model routing)

### Поддержка:
- GitHub: [KOSFin/atomic-hak-3.0](https://github.com/KOSFin/atomic-hak-3.0)
- Production: https://present.ruka.me
    """,
    version="3.0.0",
    contact={
        "name": "AutoPresentation Team",
        "url": "https://github.com/KOSFin/atomic-hak-3.0",
    },
    license_info={
        "name": "MIT",
    },
    servers=[
        {
            "url": "https://api-hak-3.ruka.me",
            "description": "Production API"
        },
        {
            "url": "http://localhost:8000",
            "description": "Local development"
        }
    ],
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    root_path="",
    redirect_slashes=False
)
logger = setup_logger(__name__)

# Добавляем middleware для proxy headers ПЕРВЫМ
app.add_middleware(ProxyHeadersMiddleware)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "https://present.ruka.me",
        "http://present.ruka.me",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all API routes
app.include_router(routes.models.router, prefix="/api")
app.include_router(routes.projects.router, prefix="/api/projects")
app.include_router(routes.files.router, prefix="/api/projects") 
app.include_router(routes.index.router, prefix="/api/projects")
app.include_router(routes.structure.router, prefix="/api/projects")
app.include_router(routes.slides.router, prefix="/api/projects")
app.include_router(routes.export.router, prefix="/api/projects")
app.include_router(routes.status.router, prefix="/api")

@app.get("/")
def read_root():
    logger.info("Root endpoint accessed")
    return {"message": "Welcome to AutoPresentation API", "status": "running"}

@app.get("/health")
@app.get("/api/health")
def health_check():
    """Health check endpoint that also tests our services"""
    try:
        # Test OpenSearch connection
        opensearch_status = opensearch_client.get_client().ping()
        
        # Test Redis connection
        redis_conn = task_queue.get_redis_connection()
        redis_status = redis_conn.ping()
        
        status = {
            "status": "healthy",
            "opensearch": "connected" if opensearch_status else "disconnected",
            "redis": "connected" if redis_status else "disconnected"
        }
        
        logger.info("Health check performed")
        return status
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {"status": "unhealthy", "error": str(e)}

@app.get("/test-opensearch")
def test_opensearch():
    """Test endpoint to verify OpenSearch connection"""
    try:
        client = opensearch_client.get_client()
        info = client.info()
        logger.info("OpenSearch connection test successful")
        return {"opensearch_info": info}
    except Exception as e:
        logger.error(f"OpenSearch connection test failed: {str(e)}")
        return {"error": str(e)}

@app.get("/test-redis")
def test_redis():
    """Test endpoint to verify Redis connection"""
    try:
        conn = task_queue.get_redis_connection()
        ping_result = conn.ping()
        logger.info("Redis connection test successful")
        return {"redis_ping": ping_result}
    except Exception as e:
        logger.error(f"Redis connection test failed: {str(e)}")
        return {"error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)