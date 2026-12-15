import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from todoops.db.base import Base
from todoops.db.session import get_session
from todoops.main import app
from todoops.services.vault_transit import VaultUnavailableError, get_transit


class FakeTransit:
    """In-memory stand-in for Vault Transit."""

    def __init__(self) -> None:
        self.available = True

    def encrypt(self, plaintext: str) -> str:
        self._check()
        return f"vault:v1:{plaintext[::-1]}"

    def decrypt(self, ciphertext: str) -> str:
        self._check()
        return ciphertext.removeprefix("vault:v1:")[::-1]

    def is_ready(self) -> bool:
        return self.available

    def _check(self) -> None:
        if not self.available:
            raise VaultUnavailableError("down")


@pytest.fixture
def engine() -> Iterator[Engine]:
    """A PostgreSQL engine confined to a new schema that is dropped after the test."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_DATABASE_URL to a PostgreSQL database (see app/README.md)")
    schema = f"test_{uuid4().hex}"
    admin = create_engine(url)
    with admin.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        Base.metadata.create_all(engine)
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        admin.dispose()


@pytest.fixture
def transit() -> FakeTransit:
    return FakeTransit()


@pytest.fixture
def client(engine: Engine, transit: FakeTransit) -> Iterator[TestClient]:
    def session_override() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_transit] = lambda: transit
    # Not used as a context manager, so the lifespan never touches a real database.
    yield TestClient(app)
    app.dependency_overrides.clear()
