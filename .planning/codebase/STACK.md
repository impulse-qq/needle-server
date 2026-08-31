# Technology Stack

**Analysis Date:** 2026-08-31

## Languages

**Primary:**
- Python 3.11+ - Application, HTTP API, validation, and intent-recognition integration in `app/`; the supported minimum is declared in `pyproject.toml` and the production image is `python:3.11-slim` in `Dockerfile`.

**Secondary:**
- JSON - Declarative intent/tool catalog in `config/tools.json`.
- Shell - Container command wrapper in `Dockerfile`.

## Runtime

**Environment:**
- CPython 3.11+; use Python 3.11-compatible code because `pyproject.toml` declares `requires-python = ">=3.11"` and `Dockerfile` deploys Python 3.11.

**Package Manager:**
- pip - Runtime dependencies install from `requirements.txt`; editable test installs use `python -m pip install -e '.[test]'` as documented in `README.md`.
- Lockfile: missing.

## Frameworks

**Core:**
- FastAPI >=0.115,<1 - Synchronous HTTP routes, OpenAPI metadata, exception conversion, and app state in `app/main.py`.
- Pydantic >=2.9,<3 - Request/response contracts and validation in `app/schemas.py`.
- cactus-needle >=2.0.8 - Needle model engine used by `NeedleIntentService` in `app/needle_service.py`.

**Testing:**
- pytest >=8,<9 - Test runner configured with `testpaths = ["tests"]` in `pyproject.toml`.
- httpx >=0.27,<1 - Test dependency supporting FastAPI's HTTP testing stack; API tests are in `tests/test_api.py`.

**Build/Dev:**
- Uvicorn[standard] >=0.32,<1 - ASGI server launched from `app/main.py`.
- Docker / Docker Compose - Container build and local orchestration in `Dockerfile` and `docker-compose.yml`.

## Key Dependencies

**Critical:**
- `cactus-needle` >=2.0.8 - Converts text plus tool schemas into function calls; imported as `needle` in `app/needle_service.py`.
- `fastapi` >=0.115,<1 - Exposes `GET /health` and `POST /v1/complete` in `app/main.py`.
- `pydantic` >=2.9,<3 - Rejects extra request fields and validates tool/request shapes in `app/schemas.py`.

**Infrastructure:**
- `uvicorn[standard]` >=0.32,<1 - Serves the `app.main:app` ASGI application.
- `httpx` >=0.27,<1 - Test-only HTTP client dependency declared under `[project.optional-dependencies].test` in `pyproject.toml`.
- `pytest` >=8,<9 - Test runner declared under `[project.optional-dependencies].test` in `pyproject.toml`.

## Configuration

**Environment:**
- `app/main.py` reads `HOST`, `PORT`, and `LOG_LEVEL` when starting Uvicorn.
- `app/main.py` reads `TOOLS_PATH` to select the default JSON tool catalog; its default resolves to `config/tools.json` relative to the project root.
- `NEEDLE_TELEMETRY` is configured in `Dockerfile` and `docker-compose.yml` for the Needle dependency.
- `.env.example` exists for local environment configuration; `.env` is ignored by `.gitignore` and must not be committed.

**Build:**
- `pyproject.toml` holds package metadata, runtime/test dependency ranges, and pytest discovery configuration.
- `requirements.txt` is the runtime installation manifest used by `Dockerfile`.
- `Dockerfile` builds the Python 3.11 slim production image, copies only `app/` and `config/`, exposes port 9000, and starts `python -m app.main`.
- `docker-compose.yml` builds the local `needle-server:local` image and mounts persistent model caches.

## Platform Requirements

**Development:**
- Python 3.11+, pip, and the runtime packages from `requirements.txt`; use the optional test extras from `pyproject.toml` for `pytest` and `httpx`.
- The first real Needle inference downloads/initializes model assets, while tests replace Needle with fakes as described in `README.md` and implemented in `tests/test_service.py`.

**Production:**
- Docker-compatible host running the image defined by `Dockerfile`, listening on TCP port 9000; use writable cache storage for Needle and Hugging Face assets when deploying with `docker-compose.yml`.

---

*Stack analysis: 2026-08-31*
