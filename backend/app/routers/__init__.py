"""Router package exports."""

from app.routers.admin import router as admin_router
from app.routers.auth import router as auth_router
from app.routers.donors import router as donors_router
from app.routers.hospitals import router as hospitals_router
from app.routers.inventory import router as inventory_router
from app.routers.notifications import router as notifications_router
from app.routers.requests import router as requests_router
from app.routers.search import router as search_router
from app.routers.shortage import router as shortage_router
from app.routers.traceability import router as traceability_router

__all__ = [
    "admin_router",
    "auth_router",
    "donors_router",
    "hospitals_router",
    "inventory_router",
    "notifications_router",
    "requests_router",
    "search_router",
    "shortage_router",
    "traceability_router",
]
