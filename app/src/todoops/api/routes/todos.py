from typing import Annotated

from fastapi import APIRouter, Query, status

from todoops.api.deps import TodoServiceDep
from todoops.schemas import TodoCreate, TodoRead, TodoUpdate

router = APIRouter(prefix="/todos", tags=["todos"])


@router.post("", response_model=TodoRead, status_code=status.HTTP_201_CREATED)
def create_todo(payload: TodoCreate, service: TodoServiceDep) -> TodoRead:
    return service.create(payload)


@router.get("", response_model=list[TodoRead])
def list_todos(
    service: TodoServiceDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[TodoRead]:
    return service.list_page(offset, limit)


@router.get("/{todo_id}", response_model=TodoRead)
def get_todo(todo_id: int, service: TodoServiceDep) -> TodoRead:
    return service.get(todo_id)


@router.patch("/{todo_id}", response_model=TodoRead)
def update_todo(todo_id: int, payload: TodoUpdate, service: TodoServiceDep) -> TodoRead:
    return service.update(todo_id, payload)


@router.delete("/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(todo_id: int, service: TodoServiceDep) -> None:
    service.delete(todo_id)
