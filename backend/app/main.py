"""BLOODLINK FastAPI application entrypoint."""

import logging

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.routers import (
    admin_router,
    auth_router,
    donors_router,
    hospitals_router,
    inventory_router,
    notifications_router,
    requests_router,
    search_router,
    shortage_router,
    traceability_router,
)


logger = logging.getLogger(__name__)

app = FastAPI(
    title="BLOODLINK API",
    description=(
        "Verified blood availability, donor connection, and hospital inventory "
        "management platform."
    ),
    version="1.0.0",
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    """Return safe JSON errors without leaking stack traces or secrets."""
    logger.exception("Unhandled error while processing request: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(donors_router)
app.include_router(hospitals_router)
app.include_router(inventory_router)
app.include_router(requests_router)
app.include_router(search_router)
app.include_router(shortage_router)
app.include_router(traceability_router)
app.include_router(notifications_router)
app.include_router(admin_router)


@app.get("/", tags=["Health"])
def home():
    """Root service status endpoint."""
    return {
        "message": "Welcome to BLOODLINK API",
        "status": "running",
        "version": "1.0.0",
    }


@app.get("/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    """Verify service and database connectivity."""
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unavailable"
    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "service": "BLOODLINK backend",
        "database": db_status,
    }
