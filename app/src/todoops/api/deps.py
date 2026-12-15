"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from todoops.db.session import get_session
from todoops.services.todo_service import TodoService
from todoops.services.vault_transit import VaultTransit, get_transit

SessionDep = Annotated[Session, Depends(get_session)]
TransitDep = Annotated[VaultTransit, Depends(get_transit)]


def get_todo_service(session: SessionDep, transit: TransitDep) -> TodoService:
    return TodoService(session, transit)


TodoServiceDep = Annotated[TodoService, Depends(get_todo_service)]
