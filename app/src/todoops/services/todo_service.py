"""To-do operations. Notes are encrypted on write and decrypted on read."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from todoops.models import Todo
from todoops.schemas import TodoCreate, TodoRead, TodoUpdate
from todoops.services.vault_transit import VaultTransit


class TodoNotFoundError(Exception):
    pass


class TodoService:
    def __init__(self, session: Session, transit: VaultTransit) -> None:
        self._session = session
        self._transit = transit

    def create(self, payload: TodoCreate) -> TodoRead:
        todo = Todo(
            **payload.model_dump(exclude={"notes"}),
            notes_ciphertext=self._transit.encrypt(payload.notes),
        )
        self._session.add(todo)
        self._session.commit()
        return self._to_read(todo)

    def list_page(self, offset: int, limit: int) -> list[TodoRead]:
        query = select(Todo).order_by(Todo.id).offset(offset).limit(limit)
        return [self._to_read(todo) for todo in self._session.scalars(query)]

    def get(self, todo_id: int) -> TodoRead:
        return self._to_read(self._find(todo_id))

    def update(self, todo_id: int, payload: TodoUpdate) -> TodoRead:
        todo = self._find(todo_id)
        changes = payload.model_dump(exclude_unset=True)
        if "notes" in changes:
            todo.notes_ciphertext = self._transit.encrypt(changes.pop("notes"))
        for field, value in changes.items():
            setattr(todo, field, value)
        self._session.commit()
        return self._to_read(todo)

    def delete(self, todo_id: int) -> None:
        self._session.delete(self._find(todo_id))
        self._session.commit()

    def _find(self, todo_id: int) -> Todo:
        todo = self._session.get(Todo, todo_id)
        if todo is None:
            raise TodoNotFoundError
        return todo

    def _to_read(self, todo: Todo) -> TodoRead:
        return TodoRead(
            id=todo.id,
            title=todo.title,
            description=todo.description,
            completed=todo.completed,
            notes=self._transit.decrypt(todo.notes_ciphertext),
            created_at=todo.created_at,
            updated_at=todo.updated_at,
        )
