from conftest import FakeTransit
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from todoops.models import Todo


def test_create_and_get(client: TestClient) -> None:
    created = client.post("/todos", json={"title": "Write tests", "notes": "n"})
    assert created.status_code == 201
    assert created.json()["completed"] is False

    fetched = client.get(f"/todos/{created.json()['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Write tests"


def test_list_is_paginated(client: TestClient) -> None:
    for title in ("a", "b", "c"):
        client.post("/todos", json={"title": title, "notes": "n"})

    response = client.get("/todos", params={"offset": 1, "limit": 1})

    assert [todo["title"] for todo in response.json()] == ["b"]


def test_partial_update(client: TestClient) -> None:
    todo_id = client.post("/todos", json={"title": "a", "description": "d", "notes": "n"}).json()[
        "id"
    ]

    response = client.patch(f"/todos/{todo_id}", json={"completed": True})

    assert response.status_code == 200
    assert response.json()["completed"] is True
    assert response.json()["description"] == "d"


def test_delete(client: TestClient) -> None:
    todo_id = client.post("/todos", json={"title": "a", "notes": "n"}).json()["id"]

    assert client.delete(f"/todos/{todo_id}").status_code == 204
    assert client.get(f"/todos/{todo_id}").status_code == 404


def test_missing_todo_returns_404(client: TestClient) -> None:
    assert client.get("/todos/999").status_code == 404
    assert client.patch("/todos/999", json={"title": "x"}).status_code == 404
    assert client.delete("/todos/999").status_code == 404


def test_invalid_input_is_rejected(client: TestClient) -> None:
    assert client.post("/todos", json={"title": ""}).status_code == 422
    todo_id = client.post("/todos", json={"title": "a", "notes": "n"}).json()["id"]
    assert client.patch(f"/todos/{todo_id}", json={"title": None}).status_code == 422
    assert client.patch(f"/todos/{todo_id}", json={"completed": None}).status_code == 422


def test_notes_are_stored_encrypted(client: TestClient, engine: Engine) -> None:
    created = client.post("/todos", json={"title": "a", "notes": "secret"}).json()

    assert created["notes"] == "secret"
    with Session(engine) as session:
        todo = session.get_one(Todo, created["id"])
        assert todo.notes_ciphertext == "vault:v1:terces"


def test_notes_are_required(client: TestClient) -> None:
    assert client.post("/todos", json={"title": "a"}).status_code == 422
    assert client.post("/todos", json={"title": "a", "notes": None}).status_code == 422
    assert client.post("/todos", json={"title": "a", "notes": ""}).status_code == 422


def test_notes_can_be_changed_but_not_cleared(client: TestClient) -> None:
    todo_id = client.post("/todos", json={"title": "a", "notes": "one"}).json()["id"]

    assert client.patch(f"/todos/{todo_id}", json={"notes": "two"}).json()["notes"] == "two"
    assert client.patch(f"/todos/{todo_id}", json={"notes": None}).status_code == 422
    assert client.patch(f"/todos/{todo_id}", json={"notes": ""}).status_code == 422


def test_vault_outage(client: TestClient, engine: Engine, transit: FakeTransit) -> None:
    transit.available = False

    assert client.post("/todos", json={"title": "a", "notes": "secret"}).status_code == 503
    with Session(engine) as session:
        assert session.scalar(select(func.count(Todo.id))) == 0


def test_health_and_readiness(client: TestClient, transit: FakeTransit) -> None:
    assert client.get("/ready").json() == {"database": "ok", "vault": "ok"}

    transit.available = False

    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 503
