# Codebase Structure

**Analysis Date:** 2026-08-31

## Directory Layout

```
needle-server/
├── app/                         # FastAPI application, API contracts, catalog helpers, inference policy
│   ├── __init__.py               # Python package marker
│   ├── main.py                   # Application factory, endpoints, and Uvicorn startup
│   ├── schemas.py                # Pydantic request and response models
│   ├── config.py                 # Tool catalog loading and structural validation
│   └── needle_service.py         # Needle adapter, fallback, and clarification rules
├── config/
│   └── tools.json                # Built-in intent/tool catalog
├── tests/                        # pytest API and service behavior tests
│   ├── test_api.py               # FastAPI TestClient contract tests
│   └── test_service.py           # Needle service and catalog unit tests
├── docs/superpowers/plans/       # Development planning documentation
├── .planning/codebase/           # Generated GSD codebase reference documents
├── README.md                     # Service usage, contract, configuration, and Java guidance
├── pyproject.toml                # Project metadata, dependencies, pytest configuration
├── requirements.txt              # Runtime dependency install list
├── Dockerfile                    # Python slim production image
└── docker-compose.yml            # Local container-stack configuration
```

## Directory Purposes

**`app/`:**
- Purpose: Houses all runtime Python code for request processing and intent interpretation.
- Contains: FastAPI endpoints, Pydantic models, catalog helpers, and the external-model adapter.
- Key files: `app/main.py`, `app/schemas.py`, `app/config.py`, `app/needle_service.py`.
- Add production Python behavior here; do not place route policy or model handling in `config/`.

**`config/`:**
- Purpose: Holds declarative, repository-provided default intent definitions.
- Contains: JSON tool catalog files.
- Key files: `config/tools.json`.
- Keep catalog-only additions or changes in this directory when no code policy must change.

**`tests/`:**
- Purpose: Verifies API and service behavior without downloading or invoking a real Needle model.
- Contains: pytest test modules, local fakes, and monkeypatch usage.
- Key files: `tests/test_api.py`, `tests/test_service.py`.
- Add a focused regression test for every changed response branch, catalog rule, or clarification case.

**`docs/superpowers/plans/`:**
- Purpose: Stores development plan documentation.
- Contains: Dated Markdown plan files.
- Key files: `docs/superpowers/plans/2026-08-31-needle-server.md`.

**`.planning/codebase/`:**
- Purpose: Stores generated GSD reference documents that describe the current repository.
- Contains: Uppercase Markdown analysis documents such as `ARCHITECTURE.md` and `STRUCTURE.md`.
- Key files: `.planning/codebase/ARCHITECTURE.md`, `.planning/codebase/STRUCTURE.md`.

## Key File Locations

**Entry Points:**
- `app/main.py`: Defines `create_app`, the module-level ASGI `app`, `/health`, `/v1/complete`, and direct Uvicorn launch.
- `Dockerfile`: Starts the module with `python -m app.main` in the container.

**Configuration:**
- `config/tools.json`: Default supported intents, parameter schemas, enums, and optional aliases.
- `app/config.py`: Reads and validates configured catalog files.
- `pyproject.toml`: Defines Python version, dependencies, optional testing extras, and pytest test path.
- `Dockerfile`: Sets runtime environment defaults, including the container `TOOLS_PATH`.
- `docker-compose.yml`: Defines local multi-container/runtime configuration.

**Core Logic:**
- `app/needle_service.py`: Normalizes Needle output, performs alias fallback, and decides clarification state.
- `app/main.py`: Coordinates request-level/default catalogs and process-local inference serialization.
- `app/schemas.py`: Defines API validation and stable response fields.

**Testing:**
- `tests/test_api.py`: Uses `fastapi.testclient.TestClient` and fake services to test routes and validation.
- `tests/test_service.py`: Uses `monkeypatch` to replace `needle.Needle` and checks catalog and policy branches.

## Naming Conventions

**Files:**
- Python runtime modules use lowercase `snake_case` filenames, for example `app/needle_service.py` and `app/main.py`.
- Test modules use pytest's `test_*.py` convention, for example `tests/test_api.py`.
- Intent catalog filenames are lowercase JSON, for example `config/tools.json`.
- Generated codebase documents are uppercase Markdown names, for example `.planning/codebase/ARCHITECTURE.md`.

**Directories:**
- Runtime packages use lowercase names, for example `app/`.
- Test code is centralized in the top-level `tests/` directory.
- Configuration data is centralized in the top-level `config/` directory.

## Where to Add New Code

**New Feature:**
- API endpoint: `app/main.py` if it belongs to the compact existing HTTP surface; keep the handler thin and delegate interpretation/policy to a service module under `app/`.
- Intent behavior: `app/needle_service.py` for model-output normalization, fallback, clarification, or confidence policy.
- Default catalog intent: `config/tools.json` when the feature is purely declarative and fits the existing JSON tool schema.
- Request/response fields: `app/schemas.py`, then wire the contract through `app/main.py` and `app/needle_service.py`.
- Tests: `tests/test_api.py` for endpoint/validation behavior and `tests/test_service.py` for direct service/catalog behavior.

**New Component/Module:**
- Implementation: Add a lowercase `snake_case` Python module under `app/` when a responsibility no longer fits `app/main.py`, then import it from the narrowest consumer.
- Public contract model: Add the Pydantic model to `app/schemas.py` while the codebase remains small; split only once related models form an independently coherent module.

**Utilities:**
- Catalog parsing and validation helpers: `app/config.py`.
- Intent-specific pure helpers: colocate as private underscore-prefixed methods on `NeedleIntentService` in `app/needle_service.py` until they merit a dedicated `app/` module.

## Special Directories

**`app/__pycache__/`:**
- Purpose: Python bytecode cache created by local execution.
- Generated: Yes.
- Committed: No; it is not application source.

**`tests/__pycache__/`:**
- Purpose: Python bytecode cache created while running tests.
- Generated: Yes.
- Committed: No; it is not test source.

**`.pytest_cache/`:**
- Purpose: pytest's local execution cache.
- Generated: Yes.
- Committed: No; it is not part of the tested application.

**`.planning/`:**
- Purpose: GSD planning and generated repository-intelligence artifacts.
- Generated: Partly; workflow-owned documents are generated or updated by GSD commands.
- Committed: Project workflow dependent; preserve existing planning artifacts and do not mix service runtime code into this directory.

---

*Structure analysis: 2026-08-31*
