from fastapi import APIRouter

from app.api.routes import (
    analysis,
    items,
    login,
    private,
    projects,
    scans,
    snapshots,
    users,
    utils,
)
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(items.router)
api_router.include_router(projects.router)
api_router.include_router(scans.router)
api_router.include_router(analysis.router)
api_router.include_router(snapshots.router)


if settings.ENVIRONMENT == "local":
    api_router.include_router(private.router)
