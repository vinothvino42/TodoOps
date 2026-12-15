"""Map service errors to HTTP responses."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from todoops.services.todo_service import TodoNotFoundError
from todoops.services.vault_transit import VaultUnavailableError


def _todo_not_found(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Todo not found"}, status_code=status.HTTP_404_NOT_FOUND)


def _vault_unavailable(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        {"detail": "Notes encryption is unavailable"},
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(TodoNotFoundError, _todo_not_found)
    app.add_exception_handler(VaultUnavailableError, _vault_unavailable)
