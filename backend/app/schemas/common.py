"""Shared Pydantic schemas and validation helpers."""

from typing import Generic, List, TypeVar

from pydantic import BaseModel


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Consistent paginated list envelope for collection endpoints."""

    items: List[T]
    total: int
    skip: int
    limit: int


class MessageResponse(BaseModel):
    """Simple operational status response."""

    message: str


def clean_text(value: str) -> str:
    """Strip outer whitespace from input text."""
    return value.strip()
