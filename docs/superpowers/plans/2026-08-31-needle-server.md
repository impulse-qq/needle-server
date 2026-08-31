# Needle Server Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Docker-ready Python HTTP service that exposes Needle intent recognition to the existing Java chatbot.

**Architecture:** FastAPI owns HTTP validation, friendly clarification responses, and a small in-memory pending-intent store. Needle owns natural-language intent and argument extraction; Java remains responsible for business execution and final authorization. Tool schemas are loaded from a JSON configuration so the command catalog can evolve without changing the HTTP layer.

**Tech Stack:** Python 3.11, FastAPI, Uvicorn, Pydantic, cactus-needle, pytest, Docker.

**Spec:** The approved design in the conversation: create `/home/impulse/workspace/railgun/needle-server`, expose `/health` and `/v1/complete`, return intent/arguments/confidence/clarification fields, configure tools independently, and provide Docker support.

## Global Constraints

- The project must not modify existing projects under `/home/impulse/workspace/railgun`.
- Java clients communicate with JSON over HTTP.
- The service must validate commands and parameters before returning an executable intent.
- Missing parameters must produce a friendly Chinese clarification containing allowed enum values.
- Model inference must not execute robot or chatbot business actions.
- The container must listen on `0.0.0.0` and use configurable `PORT`.

### Task 1: Project skeleton and configuration

**Files:**
- Create: `pyproject.toml`
- Create: `requirements.txt`
- Create: `.dockerignore`
- Create: `config/tools.json`
- Create: `.env.example`

**Interfaces:**
- Produces a Python package named `needle-server` with runtime dependencies and a JSON tool catalog consumed by the API.

- [ ] **Step 1: Create the package metadata and runtime dependencies**

Include FastAPI, Uvicorn, Pydantic, and `cactus-needle` in the runtime dependency list, plus pytest and httpx in the test extra.

- [ ] **Step 2: Define the initial tool catalog**

Add `sync_credits` with optional enum `doctor` values `好医生` and `医博云`, and include the alias `同步学费` in its description. Add representative `set_volume` and `stop_playback` tools to demonstrate extension.

- [ ] **Step 3: Add environment examples and Docker exclusions**

Document `HOST`, `PORT`, `LOG_LEVEL`, and `NEEDLE_TELEMETRY`; exclude caches, virtual environments, tests, and local model artifacts from Docker context.

- [ ] **Step 4: Verify the configuration parses**

Run `python -m json.tool config/tools.json` and `python -m pip install -r requirements.txt --dry-run` where supported.

### Task 2: Needle adapter and response contract

**Files:**
- Create: `app/__init__.py`
- Create: `app/config.py`
- Create: `app/schemas.py`
- Create: `app/needle_service.py`

**Interfaces:**
- `load_tools(path: str) -> list[dict]`
- `NeedleIntentService.complete(text: str) -> dict`
- `CompleteRequest(text: str, session_id: str | None)`
- `CompleteResponse(intent: str | None, arguments: dict, confidence: float | None, needs_clarification: bool, reply: str | None, raw: dict | None)`

- [ ] **Step 1: Write contract tests for tool loading and normalization**

Test that the JSON catalog loads, required fields exist, and an empty or malformed catalog raises a clear configuration error.

- [ ] **Step 2: Implement config loading and Pydantic contracts**

Use strict request validation for non-empty text and bounded text length. Keep `raw` available for debugging while returning a stable top-level contract for Java.

- [ ] **Step 3: Implement the Needle adapter**

Construct one `needle.Needle` agent from the configured raw schemas. Extract the first function call, preserve arguments and confidence, and return a refusal when Needle produces no usable call.

- [ ] **Step 4: Add deterministic missing-enum clarification**

When `sync_credits` is selected without `doctor`, return `needs_clarification=true` and `你想同步哪个平台的学分？可选平台有：好医生、医博云。`. Never execute a business function in this layer.

- [ ] **Step 5: Run adapter tests without requiring the downloaded model**

Mock `needle.Needle` and verify call, refusal, low-confidence, and missing-parameter response shapes.

### Task 3: HTTP API and health endpoint

**Files:**
- Create: `app/main.py`
- Create: `tests/test_api.py`

**Interfaces:**
- `GET /health` returns `{"status":"ok"}`.
- `POST /v1/complete` accepts `{"text": string, "session_id": string | null}` and returns `CompleteResponse` JSON.

- [ ] **Step 1: Write API tests**

Cover health, successful intent extraction, missing parameter clarification, unsupported input, malformed request, and oversized text.

- [ ] **Step 2: Implement FastAPI application startup**

Load the tool catalog once during application creation, instantiate the service once, and make the configured host/port available to Uvicorn.

- [ ] **Step 3: Implement endpoint error handling**

Return HTTP 422 for invalid request data, HTTP 200 with a clarification/refusal contract for understandable-but-unactionable text, and HTTP 500 only for unexpected server faults.

- [ ] **Step 4: Run the API test suite**

Run `pytest -q` from the project root and confirm all tests pass with the model adapter mocked.

### Task 4: Docker packaging and developer documentation

**Files:**
- Create: `Dockerfile`
- Create: `README.md`
- Create: `docker-compose.yml`

**Interfaces:**
- `docker build -t needle-server .` builds the service image.
- `docker run --rm -p 9000:9000 needle-server` serves the API.

- [ ] **Step 1: Write the Dockerfile**

Use `python:3.11-slim`, install dependencies without cache, copy only application/config files, set `NEEDLE_TELEMETRY=0` by default, expose port 9000, and run Uvicorn on `0.0.0.0`.

- [ ] **Step 2: Add a compose file**

Provide a development service with port mapping, environment variables, and a named volume for the Hugging Face/Needle cache so the model is not downloaded on every container recreation.

- [ ] **Step 3: Document Java integration**

Include curl examples, request/response JSON, missing-parameter behavior, confidence handling, and the boundary that Java must revalidate command names and arguments.

- [ ] **Step 4: Build and smoke-test the image**

Run `docker build -t needle-server .`; start the container; call `/health` and `/v1/complete`; record any platform-specific model download limitation clearly.

### Task 5: Final verification

**Files:**
- Modify: any files needed to address verification failures only.

- [ ] **Step 1: Run formatting and tests**

Run `python -m compileall app`, `pytest -q`, and inspect the generated OpenAPI schema with the application import.

- [ ] **Step 2: Verify repository isolation**

Run `git -C /home/impulse/workspace/railgun status --short` and confirm no existing sibling project was changed.

- [ ] **Step 3: Verify the Docker startup contract**

Confirm the process binds to `0.0.0.0`, the health endpoint responds, and the README command matches the actual image entrypoint.
