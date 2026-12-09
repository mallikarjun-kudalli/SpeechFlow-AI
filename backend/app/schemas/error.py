"""Standardized error response schema."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Uniform JSON error structure returned by global exception handlers."""

    detail: str = Field(description="Human-readable summary of the error.")
    error_code: str = Field(description="Machine-readable error category identifier.")
    status_code: int = Field(description="HTTP status code associated with the error.")
    errors: list[dict[str, Any]] | None = Field(
        default=None,
        description="Optional field-level validation error details.",
    )
