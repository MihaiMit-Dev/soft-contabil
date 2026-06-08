# FP&A — Semantic Finance Layer & Planning — Design Spec

- Date: 2026-06-08
- Owner: Mihai Tugui (mihai.tugui@mit-dev.com)
- Status: Draft — pending user approval
- Origin: product feedback (Sanda) — a financial-planning & analysis direction
  distinct from the Moldovan facturare MVP
- Repo (controlled): `soft-contabil`
- Foundation already built: `app/semantic/`, `app/planning/`, `tests/unit/`
  (branch `feat/semantic-finance-layer-and-planning`)

## 0. Relationship to the facturare MVP

This is a **separate product direction**, not an extension of the invoicing MVP.
The facturare MVP (`docs/spec/2026-05-15-soft-contabil-mvp-design.md`) emits
Moldovan fiscal invoices and its `AGENTS.md` explicitly bars "plan de conturi,
rapoarte, planning" from that scope. The FP&A direction:

- ingests **already-produced** financial reports from third-party systems
  (NetSuite, Excel exports) rather than producing primary fiscal documents;
- is **jurisdiction-neutral** — it maps any company's chart to a canonical one,
  regardless of country (the facturare MVP is Moldova-locked);
- lives in its own packages (`app/semantic/`, `app/planning/`) and shares only
  the generic plumbing (`app/core/`, DB engine, FastAPI app).

The two can ship from the same repo but must not entangle scopes. If they
diverge enough to need different deploy/auth/tenancy models, this spec's §11
flags the split point.

## 1. Context and goal

Build an FP&A layer that turns heterogeneous company financial reports into a
**single comparable model**, then plans forward on top of it. The two hard
problems, stated by the user:

1. *"Fiecare firmă are o structură diferită a rapoartelor, dar conturile sunt la
   fel."* — Every company labels and groups accounts differently, but the
   underlying economic accounts are the same. We need a **semantic finance
   layer** that maps each company's report accounts onto a canonical chart
   automatically (assisted by AI), and lets a human correct any mis-mapping.
2. *"Când dai accept la assumptions să se schimbe outlook-ul planului pe un an
   întreg, pe lună."* — Planning where accepting growth assumptions expands into
   a 12-month outlook, with a dedicated monthly-plan page and a manual cell where
   the user can type the growth percent directly.

Non-goal of this spec: defining the orchestration desk run-configs. That belongs
to the orchestration spec, as with the facturare MVP.

## 2. Scope

### In scope

1. **Data ingestion** — pull/parse financial reports from:
   - NetSuite (Saved Search / SuiteAnalytics export) once access is granted;
   - Excel/CSV report exports (the immediate, access-free path);
   normalized into a common `ContSursa` (source-account) shape per report.
2. **Canonical chart** — a unified `ContCanonic` chart that every company's
   accounts map onto. Seeded from the user-provided account-mapping Excel.
3. **Semantic mapping** — automatic source→canonical mapping with a confidence
   score, via a pluggable mapper (heuristic default, LLM mapper later), plus a
   **human review & correction** workflow. Mappings are remembered per company.
4. **Reconciliation across reports** — the three sample reports are linked; the
   layer validates that mapped totals tie out across them (e.g. P&L net income
   flows to the balance sheet / cash flow).
5. **Planning** — per-metric growth assumptions with a manual-override percent
   cell, expanded into a 12-month outlook on accept; a dedicated monthly-plan
   view; scenario support (at least base vs. manual-adjusted).
6. **Review/UI surface** — a mapping-review screen, an assumptions screen, and a
   monthly-plan page.

### Out of scope (this spec)

1. Writing back to NetSuite or any source system (read-only ingestion).
2. Consolidation across legal entities / eliminations / intercompany.
3. Multi-currency translation methods (CTA, historical-rate equity) beyond
   storing a report's reporting currency.
4. Actuals-vs-plan variance automation beyond storing both series (variance
   reporting is a fast follow, not MVP).
5. Auth/roles, multi-tenant isolation — deferred to the same later phase as the
   facturare MVP, unless §11 forces an earlier split.
6. Statistical/ML forecasting of the assumptions themselves — the user drives
   assumptions; `procent_calculat` is a simple historical derivation, not a model.

## 3. Domain model

Two bounded contexts: **semantic** (mapping) and **planning**. Currently
implemented as persistence-agnostic dataclasses so the logic is unit-testable
without a DB; this spec adds the persistence shape they get promoted to.

### 3.1 Semantic context

```
ContCanonic                       # the unified chart — same across companies
  id (uuid)
  cod                       str unique      # canonical account code, e.g. "611"
  denumire                  str             # canonical label
  categorie                 enum: VENITURI | CHELTUIELI | ACTIVE | DATORII | CAPITAL
  parinte_id                fk -> ContCanonic?   # hierarchy (subtotals/rollups)
  semn_normal               enum: DEBIT | CREDIT
  ordine                    int
  activ                     bool

Companie                          # one reporting entity (multi-company from day 1 here)
  id (uuid)
  denumire                  str
  moneda_raportare          str(3)          # ISO 4217, e.g. "MDL", "USD"
  sursa_date                enum: NETSUITE | EXCEL | MANUAL
  created_at, updated_at

ContSursa                         # a raw account line from one company's report
  id (uuid)
  companie_id               fk -> Companie
  cod_extern                str             # account id/number in the source system
  denumire                  str             # label exactly as it appears
  raport                    str             # "P&L" | "BS" | "CF" (free string)
  perioada                  date?           # report period, if known
  created_at

MapareCont                        # one source→canonical decision, with provenance
  id (uuid)
  companie_id               fk -> Companie
  cont_sursa_id             fk -> ContSursa
  cont_canonic_id           fk -> ContCanonic?   # null = unmapped, needs review
  scor                      decimal(4,3)    # confidence in [0, 1]
  sursa                     enum: AI | MANUAL
  confirmat                 bool            # a human has accepted/corrected it
  necesita_revizuire        bool            # surfaced to the review screen
  motiv                     str?            # optional note on a manual correction
  created_at, updated_at

ValoareSursa                      # a numeric value for a source account in a period
  id (uuid)
  cont_sursa_id             fk -> ContSursa
  perioada                  date            # period start (monthly granularity)
  valoare                   decimal(18,2)
  moneda                    str(3)
```

The current code (`app/semantic/models.py`) already has `ContCanonic`,
`ContSursa`, `MapareCont`, `SugestieMapare`, `SursaMapare` as dataclasses with
these field names. Promotion to SQLAlchemy keeps the names; adds `id`,
`companie_id`, timestamps, and the `ValoareSursa`/`Companie` entities.

### 3.2 Planning context

```
Plan
  id (uuid)
  companie_id               fk -> Companie
  an                        int
  scenariu                  str             # "BASE", "UPSIDE", etc.
  status                    enum: CIORNA | ACCEPTAT
  acceptat_la               timestamptz?
  created_at, updated_at

Assumption
  id (uuid)
  plan_id                   fk -> Plan
  metric                    str             # a canonical metric/account key
  procent_calculat          decimal(7,4)    # historical-derived growth %, whole-number form
  procent_manual            decimal(7,4)?   # the user-editable override cell; null = use calculat
  nota                      str?

OutlookLine                       # generated on accept; the monthly outlook
  id (uuid)
  plan_id                   fk -> Plan
  an                        int
  luna                      int             # 1..12
  metric                    str
  valoare                   decimal(18,2)
```

`app/planning/models.py` already has `Assumption` (with `procent_calculat` /
`procent_manual`), `Plan` (`an`, `assumptions`), and `OutlookLine` as
dataclasses. Promotion adds `id`, `companie_id`, `scenariu`, `status`.

### Invariants enforced at the service layer

1. **Manual wins, including zero.** `procent_efectiv(assumption)` returns
   `procent_manual` whenever it is non-null — `Decimal("0")` is a real 0%
   override, only `None` falls back to `procent_calculat`. (Implemented and
   tested: `app/planning/service.py`, `test_procent_efectiv_manual_zero_is_respected`.)
2. **No source dropped.** Every `ContSursa` produces exactly one `MapareCont`;
   an unmatched source becomes an explicit unmapped row with
   `necesita_revizuire = True`, never silently omitted. (Implemented:
   `suggest_mappings`, `test_suggest_mappings_covers_all_sources`.)
3. **Manual correction is authoritative and non-destructive.**
   `aplica_corectie_manuala` returns a *new* record (`sursa = MANUAL`,
   `confirmat = True`, `scor = 1.0`, `necesita_revizuire = False`); the AI
   suggestion is never mutated in place. (Implemented; frozen dataclasses.)
4. **Accept expands deterministically.** `accepta_assumptions` produces exactly
   12 `OutlookLine` per assumption (`luna` 1..12), compounding month over month
   from a required base value; a missing base raises `KeyError` rather than
   guessing. (Implemented: `test_accepta_assumptions_*`.)
5. **Mappings are remembered.** Once confirmed for a `(companie, cod_extern)`,
   re-ingesting the same report reuses the confirmed mapping instead of
   re-asking the mapper.
6. **Confidence is honest.** `scor` is the mapper's own similarity, in `[0, 1]`;
   AI rows below a per-deployment threshold are flagged `necesita_revizuire`.

## 4. Architecture

### Stack

Same as the facturare MVP — reuse, don't fork: Python 3.13 + `uv`, FastAPI,
SQLAlchemy 2.x async + Alembic, Postgres 16, Pydantic v2, Jinja2 + HTMX, pytest,
ruff + mypy strict. The semantic mapper's LLM backend uses the Anthropic SDK
(latest Claude models) behind the `AccountMapper` protocol; no SDK dependency is
added until that backend is built.

### Project layout (additions only)

```
app/
  semantic/
    models.py        # ContCanonic, ContSursa, MapareCont, SugestieMapare  [built]
    normalize.py     # diacritic/stopword normalization                    [built]
    mapper.py        # AccountMapper protocol, HeuristicMapper, suggest_mappings  [built]
    service.py       # build table, manual correction, stats               [built]
    extract/         # report ingestion -> list[ContSursa]                 [next]
      excel.py       #   Excel/CSV parser
      netsuite.py    #   NetSuite client (behind an interface; stub first)
    llm_mapper.py    # AccountMapper impl backed by Claude                 [next]
    repo.py          # SQLAlchemy persistence for the semantic entities    [next]
  planning/
    models.py        # Assumption, Plan, OutlookLine                       [built]
    service.py       # procent_efectiv, accepta_assumptions                [built]
    repo.py          # SQLAlchemy persistence for plans/outlook            [next]
  api/
    semantic.py      # mapping review + correction endpoints               [next]
    planning.py      # assumptions + accept + monthly-plan endpoints       [next]
  ui/
    templates/
      mapare/        # mapping-review screen                               [next]
      planning/      # assumptions screen + monthly-plan page              [next]
```

### The mapper contract (the extensibility hinge)

`AccountMapper` is a `Protocol` with a single method
`suggest(sursa: ContSursa) -> SugestieMapare | None`. Two implementations:

- `HeuristicMapper` (built) — deterministic, key-free: normalizes labels, folds
  RO/EN finance synonyms onto shared concept tokens, scores by Jaccard overlap,
  returns the best match above a threshold. This is the **always-available
  fallback** and the offline test oracle.
- `LlmMapper` (next) — sends the source label + the canonical chart to Claude,
  asks for the best canonical `cod` and a confidence. Same return type; the rest
  of the pipeline (`suggest_mappings`, `service.py`, the review screen) is
  unchanged. This mirrors the facturare spec's `curs_bnm` stub→real pattern.

A deployment can run heuristic-only, LLM-only, or LLM-with-heuristic-fallback
(use the LLM, drop to heuristic on API failure). The review screen treats all
identically — every AI row is correctable.

### Data flow: ingest → map → review → plan

1. **Ingest.** `extract/` parses a report into `list[ContSursa]` plus
   `ValoareSursa` rows, tagged with `companie_id` and `perioada`.
2. **Map.** `construieste_tabel_mapare(surse, plan_canonic, mapper)` produces a
   `MapareCont` per source. Already-confirmed mappings for the company are
   reused (invariant 5); only new/unconfirmed sources hit the mapper.
3. **Review.** The review screen lists rows where `necesita_revizuire` or
   `confirmat == False`, sorted by ascending `scor` (worst first). The user
   accepts or corrects via `aplica_corectie_manuala`.
4. **Aggregate.** Confirmed mappings + `ValoareSursa` roll source values up to
   `ContCanonic` per period — the comparable model.
5. **Plan.** On the canonical series, the user sets `Assumption`s (typing into
   `procent_manual` where desired). `accepta_assumptions(plan, baze)` expands a
   12-month `OutlookLine` series; the monthly-plan page renders it. Re-accepting
   after editing a manual percent regenerates the outlook (invariant 1 + 4).

### Cross-report reconciliation

The three sample reports are linked (P&L → BS → CF). After mapping, a
`reconciliere` check asserts the documented ties (e.g. `Σ VENITURI − Σ CHELTUIELI`
equals the period's net result line on the BS movement) within a tolerance, and
flags breaks for review. Built once the real report relationships are confirmed
from the samples.

## 5. Data extraction

| Source | Path | Status |
|---|---|---|
| Excel / CSV export | `extract/excel.py` — header detection, account column + period columns → `ContSursa` + `ValoareSursa` | Immediate; access-free. Needs the 3 sample reports + mapping Excel as fixtures. |
| NetSuite | `extract/netsuite.py` — Saved Search / SuiteAnalytics REST behind an interface; deterministic stub returns a fixture until access exists | Blocked on the startup granting access (user is requesting it). |

Both implement one interface, `ReportExtractor.extract(...) -> ExtractedReport`,
so the pipeline downstream of extraction never branches on the source.

## 6. Planning detail

- **Assumptions screen.** One row per metric: label, `procent_calculat` (shown,
  read-only, derived from history), and an editable `procent_manual` cell. The
  effective percent shown live is `procent_efectiv`.
- **Accept.** "Accept assumptions" sets `Plan.status = ACCEPTAT` and regenerates
  `OutlookLine`s for all 12 months. Editing a manual percent and re-accepting
  recomputes the whole year — the outlook is always a pure function of the
  accepted assumptions + base values (no hand-edited outlook cells in MVP).
- **Monthly-plan page.** A dedicated page (user request: *"o pagină separată
  pentru planul pe lună"*) rendering the 12-month `OutlookLine` grid per metric,
  with annual totals. Read-only projection of the accepted plan.
- **Growth semantics.** Percents are whole-number form (`10` == 10%). MVP
  compounds monthly: `valoare(n) = baza · (1 + r)^n`. A future toggle for
  annual-rate-spread-evenly vs. monthly-compounding is a data field, not a
  rewrite.
- **Scenarios.** `Plan.scenariu` lets the same company hold BASE and adjusted
  scenarios side by side; the monthly-plan page can diff two scenarios (fast
  follow).

## 7. Validation and edge cases

| Concern | Rule |
|---|---|
| Source label maps to nothing confident | Row kept, `cont_canonic_cod = None`, `necesita_revizuire = True`; never dropped |
| Two sources map to the same canonical account | Allowed — many source lines roll up to one canonical account |
| Re-ingesting an already-mapped report | Confirmed mappings reused; only unconfirmed/new sources re-mapped |
| Manual percent left blank | Falls back to `procent_calculat` |
| Manual percent set to 0 | Honored as a real 0% (flat line) |
| Manual percent negative | Allowed (decline scenario); outlook decays |
| `accepta_assumptions` with a missing base value | Raises `KeyError` — no silent zero/guess |
| Mixed reporting currencies across companies | Stored per company/report; cross-company comparison requires a translation step (out of scope here, flagged) |
| Reconciliation tie breaks | Flagged for review, does not block mapping |

## 8. Risks and mitigations

| Risk | Why it matters | Mitigation |
|---|---|---|
| LLM mapper hallucinates a confident-but-wrong mapping | A wrong account silently corrupts every downstream total and the plan | Confidence threshold + mandatory human review of low-score and unmapped rows; manual correction is authoritative and remembered; heuristic available as a deterministic cross-check |
| Mapper accuracy unmeasured | "Looks fine" is not a metric | The user-provided mapping Excel becomes a labelled regression set; report mapper precision/recall against it before trusting auto-map |
| NetSuite assumptions baked in before access | Building against an imagined schema wastes work | Extraction is behind `ReportExtractor`; Excel path ships first; NetSuite client is a stub returning fixtures until real access + a real Saved Search shape exist |
| Cross-report ties hard-coded wrong | Reconciliation that asserts the wrong identity is worse than none | Tie rules derived from the actual sample reports, encoded as data, verified against the samples before enabling |
| Scope bleed into the facturare MVP | Two products in one repo entangle and both rot | Separate packages; no imports from `app/api` facturare routers; §11 split criteria |
| Multi-company without isolation | FP&A is multi-company from day 1; facturare MVP is single-tenant | `companie_id` on every FP&A entity from the start; shared-DB isolation acceptable for MVP, real tenancy in the later auth phase |

## 9. Open questions (resolve with the samples / access, not blocking the build)

1. Exact column layout and period orientation (wide vs. long) of the 3 sample
   reports — drives `extract/excel.py`.
2. The real canonical chart: codes, hierarchy, categories — seeded from the
   mapping Excel.
3. The documented tie relationships between the 3 linked reports — drives §4
   reconciliation.
4. NetSuite access method actually granted (token-based REST vs. Saved Search
   export) — drives `extract/netsuite.py`.
5. Whether assumptions are per canonical account, per category, or per a smaller
   set of headline metrics — drives the assumptions screen granularity.
6. Whether the user needs annual-rate-even-spread in addition to monthly
   compounding.
7. Reporting-currency policy for cross-company views (single currency assumed?).

## 10. Acceptance criteria

The FP&A MVP is complete when:

1. A clean clone runs the existing bring-up plus the new Alembic migrations and
   serves the mapping-review and monthly-plan pages.
2. Ingest test: an Excel sample parses into the expected `ContSursa` /
   `ValoareSursa` rows.
3. Mapping test: running the mapper over the sample accounts reproduces the
   user-provided mapping Excel at/above an agreed precision; misses surface as
   `necesita_revizuire`.
4. Correction test: correcting a mapped row flips it to `MANUAL`/`confirmat` and
   re-ingestion preserves the correction.
5. Reconciliation test: mapped totals tie across the 3 sample reports within
   tolerance; an injected break is flagged.
6. Planning test: setting a manual percent (incl. 0 and negative) and accepting
   produces the exact 12-month outlook; re-accepting after an edit regenerates it.
7. The monthly-plan page renders the 12-month grid with annual totals for a
   given plan/scenario.
8. `ruff check` and `mypy --strict app/` pass with zero findings.
9. The semantic/planning packages have no imports from the facturare invoicing
   routers/services (scope-separation lint).
10. README/docs document the FP&A bring-up and its scope boundary vs. facturare.

The unit-tested core (§3 invariants 1–4) is **already met** on the foundation
branch: 20 passing tests, ruff + mypy clean.

## 11. When FP&A should split from the facturare repo

Keep both in `soft-contabil` until any one of these is true, then extract FP&A
to its own repo/service:

- FP&A needs real multi-tenant auth while facturare is still single-tenant;
- the two need different deploy cadences or DB clusters;
- a shared dependency upgrade is blocked by the other product;
- the jurisdiction-neutral FP&A starts importing Moldova-specific facturare code
  (a sign the boundary is being violated).

Until then, the package boundary (§4) and the scope-separation lint (§10.9) hold
the line.

## 12. Build sequence (rough, not orchestration)

1. **[done]** Semantic + planning core: models, normalize, heuristic mapper,
   mapping service, planning service, unit tests.
2. Persistence: `Companie`, `ValoareSursa`, SQLAlchemy promotion of all
   entities, Alembic migrations, `semantic/repo.py` + `planning/repo.py`.
3. Excel ingestion (`extract/excel.py`) against the real sample reports.
4. Mapping-review API + UI; mapping memory per company.
5. Planning API + assumptions screen + monthly-plan page.
6. Cross-report reconciliation from the real samples.
7. `LlmMapper` (Claude) behind `AccountMapper`; measure vs. the labelled set.
8. NetSuite extractor once access is granted.

## 13. References

- Product feedback (Sanda), 2026-06-08.
- Facturare MVP spec: `docs/spec/2026-05-15-soft-contabil-mvp-design.md`.
- Foundation modules: `app/semantic/`, `app/planning/`.
- Proposal note: `docs/proposals/2026-06-08-semantic-finance-layer-and-planning.md`.
