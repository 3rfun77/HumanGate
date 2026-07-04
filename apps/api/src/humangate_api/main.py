from fastapi import FastAPI

from humangate_api.api.admin import router as admin_router
from humangate_api.api.health import router as health_router
from humangate_api.api.public import router as public_router
from humangate_api.api.widget import router as widget_router
from humangate_api.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=settings.version)
    app.include_router(health_router)
    app.include_router(widget_router)
    app.include_router(public_router, prefix="/api")
    app.include_router(admin_router, prefix="/admin")
    return app


app = create_app()
