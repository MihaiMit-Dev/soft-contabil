# Soft Contabil Moldova — MVP Design Spec

- Date: 2026-05-15
- Owner: Mihai Tugui (mihai.tugui@mit-dev.com)
- Status: Draft — pending user approval
- Repo (controlled): `https://github.com/MihaiMit-Dev/soft-contabil`
- Repo (orchestrator): `dragoon-agent-desk` (this repo)

## 1. Context and goal

Build a minimal accounting/invoicing product for entities operating under Moldovan fiscal law (Codul Fiscal RM Nr. 1163/1997, Legea contabilității Nr. 287/2017). The product will be constructed via Dragoon Agent Desk orchestrating CLI agents against the controlled repo `soft-contabil`. This spec covers **the product MVP only**. A separate spec (`*-soft-contabil-orchestration-design.md`) will cover the desk run-configs, sprint structure, and policy contracts used to build it.

Non-goal of this spec: defining *how* the desk drives construction. That belongs to the orchestration spec.

## 2. Scope

### In scope (MVP)

1. **Parteneri** (clients and suppliers) — CRUD, IDNO/IDNP capture and validation, addresses, bank details.
2. **Produse / servicii** — catalog with unit, default price, VAT rate (configurable from a rates table).
3. **Factura fiscală** — issue, list, view, cancel (annulare cu motivare); follow the OMF 118/2017 rechizite list; PDF render conformant with the prescribed layout.
4. **Numerotare cu diapazon SFS** — ingest series + number ranges allocated by SFS, consume chronologically, block out-of-range issuance.
5. **VAT logic** — rates table (20% / 8% / 0% / scutit fără drept), per-line VAT calculation, invoice-level totals (subtotal, VAT breakdown by rate, total). Reverse-charge marker for electricity/gas B2B (LP139/2025).
6. **Currency handling** — MDL primary; foreign-currency invoices store BNM exchange rate of the operation date and MDL-equivalent for accounting/VAT base.
7. **Document retention** — 6-year retention guarantee; immutable storage of issued invoices (status `emisă` cannot be edited, only annulated).
8. **Minimal UI** — server-rendered Jinja2 templates for parteneri, produse, facturi (list / create / view / annulate). Swagger at `/docs` for API users.
9. **Audit trail** — append-only event log on issuance and annulation (who, when, payload hash).

### Out of scope (explicit — do NOT build in MVP)

1. Plan de conturi, registru-jurnal, balanță, monografie contabilă (require qualified accountant).
2. Salarii, raportare fiscală periodică (IPC, TVA12, VEN12, declarații).
3. Stocuri, NIR-uri, gestiune cantitativă.
4. Live integration with **e-Factura SFS** (efactura.sfs.md). MVP only structures the data so a future adapter can serialize it; no SOAP client, no MPass/MSign integration.
5. Bon fiscal / casă de marcat integration.
6. Multi-tenant / multi-company isolation in the same DB.
7. Mobile or PWA front-ends.
8. Internationalization beyond Romanian-language UI. (Russian-language UI deferred; documents themselves may follow legal bilingualism in a later phase.)
9. Reports beyond a simple invoice list with filters (date, partener, status).
10. Payment tracking / reconciliation (`achitat` flag is captured; matching to bank statements is not).

## 3. Domain model

All identifiers in IDNO/IDNP are 13 numeric digits; the distinguishing flag is the entity type.

```
Partener
  id (uuid)
  tip                       enum: PERSOANA_JURIDICA | PERSOANA_FIZICA | NEREZIDENT
  forma_juridica            enum?: SRL | SA | II | GT | SNC | SC | CP | CI | IS | IM | ALTA (null if PERSOANA_FIZICA)
  cod_fiscal                str(13)        # IDNO if PERSOANA_JURIDICA, IDNP if PERSOANA_FIZICA, free for NEREZIDENT
  cod_fiscal_tip            enum: IDNO | IDNP | TAX_ID_STRAIN
  platitor_tva              bool
  denumire                  str
  adresa_juridica           str
  cont_bancar               str?           # IBAN MD
  banca                     str?
  persoana_contact          str?
  email, telefon            str?
  created_at, updated_at    timestamptz

Produs
  id (uuid)
  cod                       str unique
  denumire                  str
  unitate_masura            str            # buc, kg, l, ore, set, lună
  pret_unitar               decimal(18,4)
  moneda                    enum: MDL | EUR | USD | RON | ALTA
  cota_tva_id               fk -> CotaTVA
  activ                     bool
  created_at, updated_at    timestamptz

CotaTVA
  id (uuid)
  cod                       str unique     # "STANDARD_20", "REDUSA_8", "ZERO", "SCUTIT_FARA_DREPT", "REVERSE_CHARGE"
  procent                   decimal(5,2)   # 20.00, 8.00, 0.00, 0.00, 0.00
  cu_drept_deducere         bool
  reverse_charge            bool
  descriere                 str
  activ_de_la, activ_pana   date?          # rates may be time-bounded
  ordine_afisare            int

DiapazonSerie
  id (uuid)
  serie                     str            # e.g. "AAA"
  numar_inceput             int
  numar_sfarsit             int
  alocat_de_sfs_la          date
  status                    enum: ACTIV | EPUIZAT | ANULAT
  consumate                 int            # cached counter
  note                      str?

Factura
  id (uuid)
  serie                     str            # references DiapazonSerie.serie
  numar                     int            # consumed from active diapazon
  data_emiterii             date
  data_livrarii             date           # may differ from data_emiterii
  partener_id               fk -> Partener
  partener_snapshot         jsonb          # frozen copy of partener fields at issuance
  emitent_snapshot          jsonb          # frozen copy of own-entity fields
  moneda                    enum: MDL | EUR | USD | RON | ALTA
  curs_bnm                  decimal(18,6)? # required if moneda != MDL
  subtotal_mdl              decimal(18,2)
  tva_total_mdl             decimal(18,2)
  total_mdl                 decimal(18,2)
  subtotal_valuta           decimal(18,2)?
  tva_total_valuta          decimal(18,2)?
  total_valuta              decimal(18,2)?
  status                    enum: CIORNA | EMISA | ANULATA
  emisa_la, anulata_la      timestamptz?
  motiv_anulare             str?
  reverse_charge            bool            # true if all lines are reverse-charge
  observatii                str?
  hash_payload              str             # sha256 of frozen invoice payload at issuance
  created_at, updated_at    timestamptz

LiniaFactura
  id (uuid)
  factura_id                fk -> Factura
  ordine                    int
  produs_id                 fk -> Produs?  # nullable for free-text lines
  descriere                 str
  cantitate                 decimal(18,4)
  unitate_masura            str
  pret_unitar               decimal(18,4)  # in moneda facturii
  cota_tva_id               fk -> CotaTVA
  procent_tva               decimal(5,2)   # snapshot of rate at issuance
  subtotal                  decimal(18,2)  # in moneda facturii
  tva                       decimal(18,2)  # in moneda facturii
  total                     decimal(18,2)  # in moneda facturii

EvenimentAudit
  id (uuid)
  entitate                  str            # "Factura", "DiapazonSerie", etc.
  entitate_id               uuid
  actiune                   enum: CREATED | UPDATED | ISSUED | ANNULLED | DIAPAZON_INGESTED
  payload_hash              str
  detalii                   jsonb
  utilizator                str            # placeholder until auth: "system" in MVP
  created_at                timestamptz
```

### Invariants enforced at the service layer

1. A `Factura` with `status = EMISA` is immutable except for the transition `EMISA → ANULATA`. The only valid status transitions are `CIORNA → EMISA`, `EMISA → ANULATA`, and `CIORNA → (deleted)`. A `CIORNA` annulation is a hard delete; the `ANULATA` status is reserved for invoices that were ever `EMISA`.
2. `Factura.numar` is allocated atomically from the active `DiapazonSerie` for its `serie` at issuance time (transactional select-and-bump). Out-of-range allocation must raise.
3. `Factura.curs_bnm` is required when `Factura.moneda != MDL` and must be non-zero.
4. Sum of line `subtotal` equals `Factura.subtotal_valuta` (or `subtotal_mdl` when MDL); same for VAT and total. Computed and persisted at issuance.
5. `hash_payload` is computed from a canonical JSON serialization of the invoice and lines at issuance and stored. Any future change to fields blocked above is impossible by design.
6. `Partener.cod_fiscal` validation: regex `^\d{13}$` when `cod_fiscal_tip` is IDNO or IDNP; free-form for `TAX_ID_STRAIN`.
7. Initial `CotaTVA` seed data ships in a migration; rates may be deactivated but not deleted (immutable history).

## 4. Architecture

### Stack

- Python 3.13, `uv` for dependency and venv management.
- FastAPI 0.115+ for HTTP and OpenAPI.
- SQLAlchemy 2.x (async) + Alembic for migrations.
- Postgres 16 (separate container from the desk's Postgres; different DB name).
- Pydantic v2 for input/output schemas.
- Jinja2 + HTMX for the minimal server-rendered UI (no SPA, no build step).
- WeasyPrint for PDF rendering of the fiscal invoice.
- pytest + pytest-asyncio + httpx for tests.
- ruff + mypy strict in CI.

### Project layout (`soft-contabil`)

```
soft-contabil/
  app/
    api/
      __init__.py
      parteneri.py
      produse.py
      cote_tva.py
      diapazoane.py
      facturi.py
    core/
      config.py
      db.py
      logging.py
    fiscal/
      validators.py       # IDNO/IDNP, IBAN MD, regex
      vat.py              # rate lookups, reverse-charge logic
      numerotare.py       # diapazon allocation
      curs_bnm.py         # placeholder; reads from a stub provider in MVP
    models/
      __init__.py
      partener.py
      produs.py
      cota_tva.py
      diapazon.py
      factura.py
      audit.py
    schemas/
      ...
    services/
      partener_service.py
      produs_service.py
      factura_service.py  # issuance, annulation
      diapazon_service.py
    render/
      pdf.py
      templates/
        factura_fiscala.html
        styles.css
    ui/
      routers.py          # Jinja2 server-rendered routes
      templates/
        base.html
        parteneri/
        produse/
        facturi/
    main.py
  alembic/
  tests/
    unit/
    integration/
    fixtures/
  docker-compose.yml      # Postgres only
  pyproject.toml
  README.md
  AGENTS.md               # contract read by Dragoon Agent Desk
  .env.example
```

### API surface (first cut)

```
GET    /api/parteneri
POST   /api/parteneri
GET    /api/parteneri/{id}
PATCH  /api/parteneri/{id}

GET    /api/produse
POST   /api/produse
GET    /api/produse/{id}
PATCH  /api/produse/{id}

GET    /api/cote-tva
GET    /api/diapazoane
POST   /api/diapazoane                  # ingest a new series allocated by SFS

GET    /api/facturi?filter=...
POST   /api/facturi                     # creates CIORNA
POST   /api/facturi/{id}/emite          # transitions to EMISA, consumes diapazon number
POST   /api/facturi/{id}/anuleaza       # requires motiv_anulare
GET    /api/facturi/{id}
GET    /api/facturi/{id}/pdf            # rendered factura fiscală

GET    /health
GET    /docs                            # Swagger
```

### Data flow at issuance (the riskiest path)

1. UI/API call `POST /api/facturi/{id}/emite` on a `CIORNA`.
2. Service opens a single transaction.
3. Reload partener and produs rows; snapshot into `partener_snapshot` and per-line fields.
4. Recompute totals from line values.
5. `SELECT ... FOR UPDATE` the active `DiapazonSerie` for the given series; if `consumate >= numar_sfarsit - numar_inceput + 1`, set status `EPUIZAT` and raise `DiapazonEpuizatError`.
6. Allocate the next `numar = numar_inceput + consumate`; increment `consumate`.
7. If `moneda != MDL`, fetch and snapshot `curs_bnm` (MVP: stub provider returns a fixture; orchestration spec will wire a BNM scraper as a separate run).
8. Compute `hash_payload` from canonical JSON.
9. Update `Factura` to `EMISA`, persist fields.
10. Append `EvenimentAudit` row.
11. Commit.

Any failure rolls back: number is not consumed, status stays `CIORNA`.

## 5. Validation and edge cases

| Concern | Rule |
|---|---|
| Negative or zero quantities | Rejected at schema layer |
| Negative prices | Allowed only on annulation/credit invoices — out of MVP scope. Reject in MVP. |
| Lines mixing reverse-charge with normal | Allowed but `Factura.reverse_charge` is true only when **all** lines are reverse-charge |
| Annulate a `CIORNA` | Hard-deletes the draft row and its lines. Does not consume a diapazon number. Logged as `ANNULLED` in audit. The `ANULATA` status is only used for `EMISA → ANULATA`. |
| Annulate an `EMISA` | Sets `ANULATA`, the number stays consumed (legally cannot be reused) |
| Issue an invoice with zero lines | Reject at the service layer before any diapazon allocation |
| Issue against an `EPUIZAT` diapazon | Reject; UI prompts to ingest a new diapazon |
| IDNO format wrong | Reject; show field-level error |
| Foreign-currency invoice without `curs_bnm` | Reject; UI surfaces a "Curs BNM lipsă" warning before issuance |
| Cota TVA inactive at `data_emiterii` | Reject |

## 6. UI surface (Jinja2 + HTMX)

Pages:

- `/` — dashboard with counts (parteneri, produse, facturi emise this month, diapazoane active).
- `/parteneri` — list + filter; modal/form for create/edit.
- `/produse` — list + filter; modal/form for create/edit.
- `/cote-tva` — read-only list (managed via seed/migrations in MVP).
- `/diapazoane` — list; form to ingest a new SFS allocation.
- `/facturi` — list with filters (status, partener, perioadă); button "Creează ciornă".
- `/facturi/{id}` — view a draft with editable lines; buttons "Emite", "Anulează", "PDF".

HTMX is used for in-place row inserts/edits and modal forms. No SPA framework.

## 7. Risks and mitigations

| Risk | Why it matters here | Mitigation |
|---|---|---|
| Agent invents free-form invoice template | Factura fiscală is government-mandated (OMF 118/2017). Wrong template = legally invalid invoice. | The PDF template is built once from the verbatim OMF 118/2017 layout (verification task in the orchestration spec). Subsequent agent runs cannot modify `app/render/templates/factura_fiscala.html` without a policy override. |
| Agent generates invoice numbers freely | SFS pre-allocates series. Free generation = invoices outside the allocated diapazon = legally invalid. | `Factura.numar` is **never** accepted from input. It is always assigned by `diapazon_service.allocate_next()`. Schema layer drops the field; service layer enforces. |
| Agent hard-codes VAT 20% | Rates can change; reverse charge logic was added in 2026. | All VAT logic reads from `CotaTVA`. No literal `0.20` in services. Lint check (orchestration spec) forbids the literal. |
| Agent conflates RO and MD fiscal rules | Codul Fiscal RM differs from RO; field names, forms, e-Factura platforms are all different. | `AGENTS.md` in the controlled repo declares "MD only" and lists forbidden RO-specific terms ("PFA", "ANAF", "SPV", "RO_CIUS"). Policy lint rejects mentions. |
| Agent stores plaintext fiscal codes in logs | IDNP is personal data under Moldovan data-protection rules. | Logging config redacts `cod_fiscal` fields. Test asserts logs don't leak. |
| Currency conversion done with stale rates | BNM rate must be that of the operation date. | `curs_bnm` is snapshotted at issuance and immutable. Stub in MVP returns from a fixture; real BNM client is a later task. |

## 8. Open fiscal questions (TODO before production, not blocking MVP build)

These were identified during research and remain unverified against primary text. The MVP must be built so that resolving any of them is a data change, not a schema change.

1. Full verbatim list of rechizite from Codul Fiscal art. 117 alin. (2) and OMF 118/2017 Anexa 2 — current spec uses the documented widely-accepted superset.
2. Existence of a 12% reduced VAT rate in 2025-2026 — secondary source mentioned it; SFS/MF references only 20% and 8%. `CotaTVA` is data-driven so adding/removing is migration-only.
3. Year-reset rule for invoice numbering — assumed continuous within a diapazon; verify against OMF 118/2017 Anexa 2.
4. General B2B e-Factura mandate timeline for 2026 — unverified from primary sources. Out of MVP scope regardless.
5. e-Factura sandbox URL — request from CTIF when the integration phase begins.
6. Russian-language primary document clause in Legea 287/2017 art. 11 — UI is Romanian-only for MVP; legal-bilingualism on documents revisited later.
7. Buyer IDNP on B2C invoices — current rule is "include when buyer is identified; otherwise allow anonymous B2C line on the invoice".
8. Reverse-charge invoice presentation requirements beyond the "Taxare inversă" mention — verify on a sample.

## 9. Acceptance criteria

The MVP is considered complete when:

1. A clean clone of `soft-contabil` can run `docker compose up -d`, `uv sync`, `uv run alembic upgrade head`, `uv run uvicorn app.main:app`, and serve a working UI and OpenAPI doc.
2. End-to-end test passes: create partener → create produs → create CIORNA → emite → render PDF → annulate; under both MDL and EUR (with snapshot `curs_bnm`).
3. Diapazon depletion test passes: ingest a 5-number diapazon, issue 5 invoices, attempt a 6th → rejected with `DiapazonEpuizatError`; ingest a new diapazon → 6th succeeds.
4. Reverse-charge invoice test passes: all lines on a reverse-charge rate produce a PDF with "Taxare inversă" marker and zero VAT lines.
5. Property test: for any sequence of mixed VAT rates, `sum(lines.total) == Factura.total_*` to two decimal places.
6. IDNO/IDNP validation test passes for valid and invalid 13-digit strings.
7. Audit log contains an `ISSUED` event with non-empty `hash_payload` for every `EMISA` invoice.
8. `ruff check` and `mypy --strict app/` pass with zero findings.
9. No code path in `app/services/` contains a literal numeric VAT rate (lint check).
10. No mentions of "PFA", "ANAF", "SPV", or "RO_CIUS" anywhere in the codebase (lint check).
11. README documents the bring-up and the MVP scope, with a "What this MVP does NOT do" section that mirrors §2 here.

## 10. What gets built next (after MVP)

In rough order, not part of this spec:

1. e-Factura SFS adapter — XML serializer, MPass/MSign auth, SOAP client, send/get/cancel operations.
2. Real BNM rate provider — daily scraper, cache, exchange-rate history.
3. Reports — TVA breakdown per period, list export to CSV/XLSX.
4. Bon fiscal / casă de marcat connector (if relevant to user base).
5. Multi-user with role-based auth.
6. Multi-company / multi-tenant.

## 11. Bibliography (primary sources verified during research)

- Codul Fiscal RM Nr. 1163/1997 — `https://www.legis.md/cautare/getResults?doc_id=117030&lang=ro`
- LP139/2025 (reverse charge) — `https://www.legis.md/cautare/getResults?doc_id=149259&lang=ro`
- Modificările Codului fiscal 2026, MF — `https://www.mf.gov.md/ro/content/modific%C4%83rile-efectuate-%C3%AEn-codul-fiscal-pentru-anul-2026-privind-impozitul-pe-venit-tva`
- SFS — cote TVA — `https://www.sfs.md/ro/intrebare-baza-de-date-generalizare/9`
- OMF 118/2017 — `https://www.legis.md/cautare/getResults?lang=ro&doc_id=119580`
- Legea contabilității 287/2017 — `https://www.legis.md/cautare/getResults?lang=ro&doc_id=125231`
- Legea 220/2007 (înregistrare persoane juridice) — `https://www.legis.md/cautare/getResults?lang=ro&doc_id=17339`
- e-Factura — SFS XML notice — `https://sfs.md/ro/stiri/in-atentia-contribuabililor-care-emit-e-factura-in-baza-fisierului-xml`
- e-Factura B2G obligatorie — `https://sfs.md/en/news/e-factura-obligatorie-incepand-cu-1-iulie-2020`
- CTIF — integrare e-Factura — `https://www.ctif.gov.md/ro/integrarea-sistemelor-de-contabilitate-ale-agentilor-economici-cu-noua-versiune-sistemului-e`
- BNM — rate de schimb — `https://www.bnm.md/ro/content/ratele-de-schimb`
- ASP — verifică IDNO / IDNP — `https://e-services.md/`
- Trade.gov.md — înregistrare persoane juridice — `https://trade.gov.md/ro/articles/inregistrarea-de-stat-a-persoanei-juridice`

## 12. Companion spec

`docs/superpowers/specs/2026-05-15-soft-contabil-orchestration-design.md` (to be written) defines:

- How `soft-contabil` is registered as a controlled project in `dragoon-agent-desk`.
- The `AGENTS.md` contract inside `soft-contabil`.
- Sprint decomposition (Partener → Produs → CotaTVA → Diapazon → Factura → Render → Annulate → Tests).
- The run-config YAML(s) used to drive each sprint.
- Policy rules: denied paths, dangerous commands, branch protection, lint forbids.
