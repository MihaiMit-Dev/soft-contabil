# AGENTS.md — soft-contabil project contract

This file is the contract between this repository and any AI agent orchestrated
by Dragoon Agent Desk that works inside it. It is the source of truth.

## Product

Soft contabil pentru **Republica Moldova**. MVP: emitere facturi fiscale,
parteneri, produse, cote TVA, numerotare prin diapazoane SFS.

Reference spec: `docs/spec/2026-05-15-soft-contabil-mvp-design.md`.

## Jurisdiction lock — MOLDOVA ONLY

This product targets **Codul Fiscal RM Nr. 1163/1997** and
**Legea contabilității Nr. 287/2017** of the Republic of Moldova.

It is NOT Romanian. The following terms MUST NOT appear anywhere in the
codebase, comments, docs, UI strings, or tests (lint will fail):

- `PFA` — does not exist in Moldova; use `II` or `GT`
- `ANAF` — Romanian fiscal authority; use `SFS`
- `SPV` — Romanian portal; use `e-Factura SFS` or `mfactura.md`
- `RO_CIUS`, `CIUS-RO`, `EFactura RO` — Romanian e-invoice profile
- `CIF` (Romanian sense) — Moldova uses `IDNO`

## Branch and commit policy

- `main` is protected. Never push directly.
- Each sprint works on its own branch: `sprint/<n>-<topic>` (e.g., `sprint/1-partener`).
- Each commit must be atomic and pass `ruff check` + `mypy --strict app/` + `pytest -q`.
- Commit messages: imperative mood, prefix `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`.
- Never use `git add -A` or `git add .`. Always add specific files.
- Never use `--no-verify` to bypass hooks.

## Repo paths an agent MAY touch (default)

- `app/` (the product code)
- `tests/`
- `alembic/versions/`
- `docs/` — only for `docs/sprint-notes/` and updates to the sprint runbook;
  the spec at `docs/spec/` is read-only for sprint agents.

## Repo paths an agent MUST NOT touch (default)

- `AGENTS.md` (this file)
- `docs/spec/` — read-only reference
- `.env`, `.env.local`
- `.git/`, `.github/`
- `docker-compose.yml`
- `pyproject.toml` is **conditionally** restricted: an agent may add a
  dependency only if its sprint task explicitly authorizes it. Unauthorized
  edits are violations.

Per-sprint run-configs may narrow these lists further but never widen them.

## Forbidden commands

- `git push --force`, `git push --force-with-lease` against `main`
- `git reset --hard` on commits not authored in the current sprint branch
- `rm -rf` on any path outside the current worktree
- Any command that touches `.env*` files
- `git config user.*` (do not change identity)
- `gh repo delete`, `gh release delete`, any destructive `gh` operation

## Required discipline

1. **TDD.** For every new behavior: write the failing test, run it (must fail),
   write the minimal implementation, run it (must pass), commit.
2. **Type-driven.** All new public functions and methods have full type hints.
   `mypy --strict app/` must pass before any commit.
3. **No magic numbers for fiscal rates.** VAT rates are read from `CotaTVA`
   rows. The literal `0.20`, `0.08`, `20` (in a VAT context) is forbidden in
   `app/services/` and `app/fiscal/`.
4. **Snapshots over references.** Issued invoices are immutable; relevant data
   is captured at issuance (see spec §3 and §4).
5. **Romanian for fiscal terms, English for technical.** Domain field names
   in Romanian (`cod_fiscal`, `cota_tva`, `diapazon`, `partener`). Technical
   plumbing in English (`id`, `created_at`, `hash_payload`).

## Out of scope (do NOT build, even if it seems natural)

The following belong to later sprints or are explicitly outside MVP:

- Registru jurnal, balanță, plan de conturi
- Salarii, declarații fiscale periodice
- Live integration cu e-Factura SFS / MPass / MSign
- Stocuri, gestiune
- Bon fiscal / casă de marcat
- Multi-tenant, autentificare cu roluri
- Frontend SPA, mobile
- Russian-language UI (Romanian only in MVP)

If a task seems to require any of these, stop and ask the operator — do not
silently scope-creep.

## How a sprint completes

The sprint is complete when, on its branch:

1. `ruff check` passes with zero findings.
2. `mypy --strict app/` passes with zero findings.
3. `pytest -q` passes with zero failures.
4. The forbidden-terms lint check (`scripts/lint-forbidden-terms.sh` once it
   exists) passes.
5. A `docs/sprint-notes/sprint-<n>.md` file documents what changed and any
   open questions.
6. The branch is pushed and ready for operator review.

The agent does NOT merge into `main`. Merging is the operator's decision.
