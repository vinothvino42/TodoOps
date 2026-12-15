from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from todoops.api.deps import SessionDep, TransitDep

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness: must not depend on the database or Vault."""
    return {"status": "ok"}


@router.get("/ready")
def ready(response: Response, session: SessionDep, transit: TransitDep) -> dict[str, str]:
    """Readiness: checks the database and Vault."""
    checks = {"database": "ok", "vault": "ok"}
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        checks["database"] = "unavailable"
    if not transit.is_ready():
        checks["vault"] = "unavailable"
    if "unavailable" in checks.values():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return checks
