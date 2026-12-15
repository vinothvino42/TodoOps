# CLAUDE.md — TodoOps

Guidance for Claude Code when working in this repository.

## Project overview

TodoOps is a deliberately small to-do REST API (FastAPI + PostgreSQL). The app exists to exercise a full DevOps toolchain on a local **Minikube** cluster: GitHub Actions, Helm, Argo CD (GitOps), HashiCorp Vault (KV v2, Transit, PKI), cert-manager, Istio and Datadog.

Keep the application simple. When in doubt, favour work on the delivery platform over new app features.

Each to-do has a private `notes` field that is **encrypted with Vault Transit** before it is stored and decrypted on read.

**Done when:** a `git push` runs the tests, builds the image into Minikube, and publishes the Helm chart to GHCR. Argo CD then deploys it over HTTPS with Vault-issued certificates.

## Hard rules (decided, do not change without asking)

- **No Terraform.** Infrastructure is Minikube + Helm + Argo CD + shell scripts.
- **GitHub only** (GitHub Actions, GHCR). No GitLab.
- **No Trivy** or other image-scanning step in CI.
- **Images are never pushed to a registry.** CI runs on a **self-hosted runner on the Minikube machine**, builds the image and loads it with `minikube image load`. Charts must use `imagePullPolicy: IfNotPresent`.
- **The Helm chart is published to GHCR as an OCI artifact** (`oci://ghcr.io/<owner>/charts`), and Argo CD pulls it from there.
- Never commit secrets. Secrets live in Vault (KV v2) and reach pods through the Vault Agent Injector. `docker-compose` uses Vault in dev mode with throwaway values only.

## Stack

| Area | Tooling |
|---|---|
| App | Python 3.12, uv (package manager), FastAPI, SQLAlchemy, Pydantic, `hvac` (Vault client), `ddtrace` |
| Tests / lint | pytest, ruff (lint), black (format), mypy, pre-commit |
| Local dev | Docker (multi-stage, non-root), docker-compose (app + Postgres + Vault dev) |
| CI | GitHub Actions on a self-hosted runner |
| Cluster | Minikube with the `ingress` addon |
| Packaging | Helm 3, chart pushed to GHCR (OCI) |
| CD | Argo CD, app-of-apps |
| Secrets / PKI | Vault: KV v2, Transit, PKI (root + intermediate CA) with Kubernetes auth |
| TLS / mesh | cert-manager (`Issuer` backed by Vault PKI), Istio (gateway, strict mTLS, canary) |
| Observability | Datadog Agent (Helm), APM via `ddtrace`, logs, dashboards, monitors |

## Repository layout

```
app/
  src/todoops/
    main.py            # FastAPI app, lifespan, router wiring
    api/               # routes/ (todos, health), deps.py, errors.py
    services/          # todo_service.py, vault_transit.py (hvac encrypt/decrypt)
    models/            # SQLAlchemy models
    schemas/           # Pydantic request/response schemas
    db/                # base.py, session.py (engine/session setup)
    core/config.py     # settings from env (pydantic-settings)
  tests/
  Dockerfile           # multi-stage, runs as non-root
  pyproject.toml
docker-compose.yml     # app + postgres + vault (dev mode)
.github/workflows/     # lint, test, build + minikube image load, helm package/push, bump targetRevision
charts/todoops/
  Chart.yaml
  values.yaml, values-*.yaml
  templates/           # deployment, service, hpa, vault annotations,
                       # istio gateway/virtualservice, certificate
gitops/
  root-app.yaml        # app-of-apps
  apps/                # Argo CD Applications (todoops, vault, cert-manager, istio, datadog)
  platform/            # values for vault, cert-manager, istio, datadog
  values-dev.yaml, values-prod.yaml  # todoops env values used by Argo CD
vault/
  policies/            # kv.hcl, transit.hcl, pki.hcl
  scripts/             # enable engines, k8s auth, roles
scripts/
  minikube-up.sh       # start minikube + addons
  bootstrap.sh         # install Argo CD and apply root-app
docs/
.pre-commit-config.yaml
README.md
```

## Roadmap phases

1. **App + Docker:** CRUD endpoints and `/health`, pytest tests, multi-stage Dockerfile, docker-compose with Postgres.
2. **GitHub Actions:** lint, then test, then build the image tagged with the commit SHA, on the self-hosted runner, then `minikube image load`.
3. **Minikube + Helm:** Minikube with ingress. Chart with Deployment, Service, Ingress, HPA and probes, `imagePullPolicy: IfNotPresent`. Postgres installed from a Helm chart.
4. **Chart publishing to GHCR:** the workflow sets `appVersion` to the image SHA, bumps chart `version`, runs `helm package` and `helm push` to `oci://ghcr.io/<owner>/charts` using `GITHUB_TOKEN`.
5. **Argo CD:** the Application pulls the `todoops` chart from GHCR with values from `gitops/`. CI commits the new chart version to `targetRevision`, and Argo CD auto-syncs. App-of-apps also manages Vault, cert-manager and Istio.
6. **Vault:** Helm install, Kubernetes auth, one policy per engine.
   - KV v2: Postgres password and Datadog API key, injected by the Agent Injector. Practise versioning and rollback.
   - Transit: notes encryption with `hvac`. Practise key rotation and rewrap.
   - PKI: root CA, intermediate CA, role for `*.todoops.local`.
7. **cert-manager + Istio:** `Issuer` pointing at Vault PKI issues gateway certs. Strict mTLS. 90/10 canary rollout.
8. **Datadog:** Agent via Helm with the API key from Vault KV. APM (`ddtrace`), logs, dashboard, monitors on error rate, latency and Vault health.

Check `docs/` and the README for which phase is current before starting work, and don't jump ahead to later phases unless asked.

## Common commands

```bash
# App (from app/)
uv sync
uv run ruff check . && uv run black --check .
uv run mypy src
uv run pytest -q

# Local stack
docker compose up --build

# Cluster
./scripts/minikube-up.sh
docker build -t todoops:$(git rev-parse --short HEAD) app/
minikube image load todoops:$(git rev-parse --short HEAD)

# Helm
helm lint charts/todoops
helm template todoops charts/todoops -f gitops/values-dev.yaml
helm package charts/todoops && helm push todoops-<version>.tgz oci://ghcr.io/<owner>/charts
```

## Conventions

**App**
- Configuration only through environment variables read in `core/config.py`. No hard-coded URLs, passwords or tokens.
- All Vault Transit calls go through `services/vault_transit.py`. Store ciphertext (`vault:v1:...`) in the DB and never log plaintext notes.
- `/health` must not depend on Vault, so liveness stays green while Vault is sealed. Put dependency checks in a readiness endpoint.
- Every endpoint change gets a pytest test. Mock Vault in unit tests.

**Docker**
- Multi-stage build, slim base, non-root user, no secrets in layers.
- Image tag is the short commit SHA. Never use `latest` in charts.

**CI (GitHub Actions)**
- Jobs run in this order: lint, test, build, image load, chart package/push, bump `targetRevision`.
- Runs on `runs-on: self-hosted`. Don't add `docker push` or registry login for images.
- `helm push` to GHCR uses the built-in `GITHUB_TOKEN` with `packages: write`.
- The bump commit to `gitops/` should be skipped by CI (e.g. `[skip ci]` or path filters) to avoid loops.

**Helm**
- Chart `version` is bumped on every publish. `appVersion` is the image SHA.
- Environment differences go in `gitops/values-dev.yaml` / `values-prod.yaml`, not in templates.
- Vault Agent Injector annotations, Istio resources and the `Certificate` are templated and toggled by values.
- Always run `helm lint` and `helm template` after editing the chart.

**GitOps / Argo CD**
- Git is the source of truth. Don't `kubectl apply` or `helm install` app resources by hand, except during bootstrap (`scripts/bootstrap.sh`).
- Platform components (Vault, cert-manager, Istio, Datadog) are Argo CD Applications under `gitops/apps/` with values in `gitops/platform/`.

**Vault**
- One policy per engine (`kv.hcl`, `transit.hcl`, `pki.hcl`) bound to Kubernetes auth roles with least privilege.
- Setup is scripted under `vault/scripts/` and should be idempotent.
- Never print root tokens, unseal keys or secret values in scripts, logs or docs.

**General**
- Shell scripts start with `set -euo pipefail`.
- Keep the domain `*.todoops.local`.
- Keep commits small and use Conventional Commits (`feat:`, `fix:`, `ci:`, `chore:`, `docs:`).
