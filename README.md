# soft-contabil

Soft contabil pentru Republica Moldova — MVP de facturare.

## Status

Foundation in place. Sprint 1 (Partener CRUD) is the first feature sprint.

Run by AI agents orchestrated via
[Dragoon Agent Desk](https://github.com/anthropic/dragoon-agent-desk) — see
`AGENTS.md` for the contract and `docs/spec/` for the design.

## Quick start (operator)

```bash
# 1. Postgres
docker compose up -d postgres

# 2. Python deps
uv sync

# 3. Migrations (when they exist)
uv run alembic upgrade head

# 4. Run the API
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# 5. Open Swagger
open http://127.0.0.1:8000/docs
```

## Layout

```
app/
  api/        FastAPI routers
  core/       config, db session
  fiscal/     MD-specific: VAT, IDNO/IDNP, BNM rates
  models/     SQLAlchemy entities
  schemas/    Pydantic models
  services/   business logic
  render/     PDF generation (later sprint)
  ui/         Jinja2 + HTMX (later sprint)
alembic/      DB migrations
tests/        pytest
docs/
  spec/         design specs (read-only reference for agents)
  sprint-notes/ per-sprint notes
```

## What this MVP does NOT do

See `docs/spec/2026-05-15-soft-contabil-mvp-design.md` §2 — explicit
out-of-scope items including no e-Factura live integration, no
registers/journals, no payroll, no multi-tenant.
