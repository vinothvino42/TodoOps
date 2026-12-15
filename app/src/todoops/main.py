from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from todoops.api.errors import register_error_handlers
from todoops.api.routes import health, todos
from todoops.db.base import Base
from todoops.db.session import get_engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(get_engine())
    yield


app = FastAPI(title="TodoOps", lifespan=lifespan)
register_error_handlers(app)
app.include_router(health.router)
app.include_router(todos.router)
