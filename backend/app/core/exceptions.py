"""Centralized application exceptions and FastAPI error handlers."""

from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger, request_id_ctx

logger = get_logger(__name__)


class AppException(Exception):
    """Base domain/application exception mapped to structured HTTP error JSON."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "APPLICATION_ERROR",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class NotFoundError(AppException):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Resource not found", details: Any = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="NOT_FOUND",
            details=details,
        )


class UnauthorizedError(AppException):
    """Raised when authentication fails or credentials are missing."""

    def __init__(self, message: str = "Authentication required", details: Any = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHORIZED",
            details=details,
        )


class ForbiddenError(AppException):
    """Raised when an authenticated user lacks permission."""

    def __init__(self, message: str = "Insufficient permissions", details: Any = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
            details=details,
        )


class ConflictError(AppException):
    """Raised when a unique constraint or state conflict occurs."""

    def __init__(self, message: str = "Resource conflict", details: Any = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT",
            details=details,
        )


class ValidationError(AppException):
    """Raised when domain or input validation rules fail."""

    def __init__(self, message: str = "Validation failed", details: Any = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_code="VALIDATION_ERROR",
            details=details,
        )


class ServiceUnavailableError(AppException):
    """Raised when an external dependency or backend service is unavailable."""

    def __init__(self, message: str = "Service temporarily unavailable", details: Any = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="SERVICE_UNAVAILABLE",
            details=details,
        )


def _error_payload(
    *,
    error_code: str,
    message: str,
    status_code: int,
    details: Any = None,
) -> dict[str, Any]:
    return {
        "success": False,
        "error": {
            "code": error_code,
            "message": message,
            "status_code": status_code,
            "details": details,
            "request_id": request_id_ctx.get(),
        },
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI application."""

    @app.exception_handler(AppException)
    async def handle_app_exception(_request: Request, exc: AppException) -> JSONResponse:
        logger.warning(
            "Application exception",
            extra={
                "extra_fields": {
                    "error_code": exc.error_code,
                    "status_code": exc.status_code,
                    "detail_message": exc.message,
                }
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                error_code=exc.error_code,
                message=exc.message,
                status_code=exc.status_code,
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", [])),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_payload(
                error_code="VALIDATION_ERROR",
                message="Request validation failed",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                details=errors,
            ),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                error_code="HTTP_ERROR",
                message=str(exc.detail),
                status_code=exc.status_code,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unhandled_exception(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception", exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                error_code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal error occurred.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ),
        )
