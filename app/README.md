# TodoOps API

To-do REST API built with FastAPI, SQLAlchemy and Pydantic. Each to-do has a private `notes`
field that is encrypted with Vault Transit before it is stored.

## How to run

Run every command from this `app/` folder.

### 1. Install the tools

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (`brew install uv` on macOS). It
  also installs Python 3.12 if needed.
- Docker, to run PostgreSQL and Vault.

### 2. Install the dependencies

```bash
uv sync
```

This creates `.venv/`. `uv run` uses it, so there is nothing to activate.

### 3. Start PostgreSQL

The passwords and token in this file are throwaway values for local use only.

```bash
docker run -d --name todoops-postgres -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=todoops -e POSTGRES_PASSWORD=local-only -e POSTGRES_DB=todoops \
  postgres:17
```

To use a PostgreSQL server you already have, skip this and change `DATABASE_URL` below.

### 4. Start Vault

Every to-do has `notes`, which Vault encrypts, so the app needs Vault to run.

```bash
docker run -d --name todoops-vault -p 127.0.0.1:8200:8200 \
  -e VAULT_DEV_ROOT_TOKEN_ID=local-only hashicorp/vault:1.19

# Wait a few seconds, then enable Transit and create the key
docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=local-only todoops-vault \
  vault secrets enable transit
docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=local-only todoops-vault \
  vault write -f transit/keys/todoops
```

### 5. Start the app

```bash
DATABASE_URL=postgresql+psycopg://todoops:local-only@127.0.0.1:5432/todoops \
VAULT_ADDR=http://127.0.0.1:8200 \
VAULT_TOKEN=local-only \
uv run uvicorn todoops.main:app --reload
```

### 6. Check that it works

In a second terminal:

```bash
curl http://127.0.0.1:8000/ready
```

Interactive API docs: http://127.0.0.1:8000/docs

### 7. Stop

Press `Ctrl+C` to stop the app. To remove the containers, which also deletes their data:

```bash
docker rm -f todoops-postgres todoops-vault
```

Tables are created at startup. There are no migrations, so a model change does not alter an
existing table. A Vault dev server keeps its keys in memory: if it restarts, notes saved earlier
can no longer be decrypted.

## Configuration

Settings come from environment variables.

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | yes | PostgreSQL URL, e.g. `postgresql+psycopg://user:password@host:5432/db` |
| `VAULT_ADDR` | yes | Vault address |
| `VAULT_TOKEN` | yes | Vault token |
| `VAULT_TRANSIT_KEY` | no | Transit key name (default `todoops`) |

`notes` are only stored encrypted. If Vault is unreachable, requests that write or read to-dos
return 503.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/todos` | Create (`title` and `notes` are required) |
| GET | `/todos?offset=0&limit=50` | List (`limit` up to 100) |
| GET | `/todos/{id}` | Read |
| PATCH | `/todos/{id}` | Partial update |
| DELETE | `/todos/{id}` | Delete |
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness (database and Vault) |

Example:

```bash
curl -X POST http://127.0.0.1:8000/todos \
  -H 'content-type: application/json' \
  -d '{"title": "Write the Dockerfile", "notes": "Use a multi-stage build"}'
```

## Project structure

```
src/todoops/
  main.py              # app setup: lifespan, routers, error handlers
  api/
    routes/todos.py    # CRUD endpoints
    routes/health.py   # /health and /ready
    deps.py            # shared dependencies
    errors.py          # service errors to HTTP responses
  services/
    todo_service.py    # to-do operations
    vault_transit.py   # notes encryption (the only Vault Transit caller)
  models/todo.py       # SQLAlchemy model
  schemas/todo.py      # Pydantic request/response schemas
  db/base.py           # declarative base
  db/session.py        # engine and session
  core/config.py       # settings from environment variables
tests/                 # pytest, using PostgreSQL and a fake Vault
```

## Checks

```bash
uv run ruff check .       # lint
uv run black --check .    # formatting (drop --check to apply)
uv run mypy src
TEST_DATABASE_URL=postgresql+psycopg://todoops:local-only@127.0.0.1:5432/todoops \
uv run pytest -q
```

The tests need a running PostgreSQL. Each test creates its own schema in that database and drops
it afterwards.
