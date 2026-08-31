# External Integrations

**Analysis Date:** 2026-08-31

## APIs & External Services

**Machine-learning inference:**
- Needle - In-process semantic intent recognition against the supplied JSON tool schemas.
  - SDK/Client: `cactus-needle` (imported as `needle` in `app/needle_service.py`)
  - Auth: Not detected; `app/needle_service.py` constructs `needle.Needle(tools=tools)` without application-managed credentials.
- Hugging Face asset cache - Needle model assets are persisted in the `needle-hf-cache` volume defined by `docker-compose.yml`; `README.md` states that the first call downloads and initializes the engine.
  - SDK/Client: Transitive dependency of `cactus-needle`; no direct import in `app/`.
  - Auth: Not detected in repository-managed application configuration.

**Caller-facing HTTP API:**
- Java chatbot caller - The service exposes `GET /health` and `POST /v1/complete` from `app/main.py`; Java is an external caller and performs business actions outside this service.
  - SDK/Client: Any HTTP client; a Java 11 `HttpClient` example appears in `README.md`.
  - Auth: No inbound authentication mechanism is implemented in `app/main.py`.

## Data Storage

**Databases:**
- Not detected. `app/` has no database client, ORM, or connection configuration.

**File Storage:**
- Local filesystem only for the intent catalog loaded by `app/config.py` from `config/tools.json` (or the `TOOLS_PATH` override).
- Docker named volumes `needle-cache` and `needle-hf-cache` persist external model/cache data in `docker-compose.yml`.

**Caching:**
- Needle and Hugging Face filesystem caches only; `docker-compose.yml` maps them to `/root/.cache/cactus-needle` and `/root/.cache/huggingface` inside the container.
- No application-level distributed cache is detected.

## Authentication & Identity

**Auth Provider:**
- Not detected.
  - Implementation: `CompleteRequest` accepts an optional `session_id` in `app/schemas.py`, but `app/main.py` does not authenticate or authorize it.

## Monitoring & Observability

**Error Tracking:**
- None detected.

**Logs:**
- Python standard-library logging; `app/main.py` calls `logging.exception` for unhandled intent-recognition failures.
- Uvicorn logging level is controlled by `LOG_LEVEL` in `app/main.py` and `docker-compose.yml`.

## CI/CD & Deployment

**Hosting:**
- Containerized ASGI service built by `Dockerfile`; local deployment/orchestration is defined in `docker-compose.yml`.

**CI Pipeline:**
- Not detected; no repository CI configuration is present in the scanned files.

## Environment Configuration

**Required env vars:**
- No environment variable is strictly required for the default local configuration.
- `HOST`, `PORT`, and `LOG_LEVEL` optionally configure Uvicorn in `app/main.py`.
- `TOOLS_PATH` optionally overrides the default catalog path in `app/main.py`.
- `NEEDLE_TELEMETRY` configures telemetry behavior for the Needle runtime in `Dockerfile` and `docker-compose.yml`.

**Secrets location:**
- No application secret store is detected. `.env.example` is present and `.env` is ignored by `.gitignore`; do not commit credentials or real environment files.

## Webhooks & Callbacks

**Incoming:**
- None. `app/main.py` contains health and synchronous completion routes only.

**Outgoing:**
- None implemented by the application. Any model asset retrieval happens inside the Needle dependency during its initial setup, as documented in `README.md`.

---

*Integration audit: 2026-08-31*
