# Semantic Finance Layer & Planning — propunere

- Date: 2026-06-08
- Origine: feedback Sanda (email) — direcție de produs FP&A, distinctă de MVP-ul de facturare
- Status: schelet de domeniu construit (TDD); persistență + UI + extracție de date — follow-up

## De ce e separat de MVP-ul de facturare

`AGENTS.md` blochează explicit, în MVP-ul de facturare RM, "plan de conturi,
rapoarte, planning". Cererile Sandei (semantic finance layer peste rapoarte,
mapare de conturi, planning lunar) sunt o **direcție de produs diferită**, nu o
extensie a facturării. De aceea codul nou trăiește în pachete separate
(`app/semantic/`, `app/planning/`) și **nu** atinge scope-ul blocat al
facturării. Nimic nu e merge-uit în `main`.

## Ce s-a construit acum (independent de atașamente)

### `app/semantic/` — semantic finance layer

- `models.py` — `ContCanonic` (planul de conturi unificat, identic între firme),
  `ContSursa` (linia de cont brut dintr-un raport de firmă), `MapareCont`
  (decizia sursă→canonic cu proveniență: scor, `AI`/`MANUAL`, `confirmat`,
  `necesita_revizuire`).
- `normalize.py` — normalizare text (lowercase, fără diacritice, fără
  stopwords) ca să fie comparabile "Sales revenue" și "Venituri din vânzări".
- `mapper.py` — `AccountMapper` (Protocol) + `HeuristicMapper` determinist
  (overlap de concepte + lexicon de sinonime RO/EN, scor Jaccard, prag de
  încredere). **Auto-maparea "cu AI" e un hook pluggable**: un mapper LLM peste
  planul canonic implementează același Protocol fără să schimbe restul stratului
  — exact tiparul stub-provider din spec (`curs_bnm`). Conturile nepotrivite
  rămân rânduri explicit "nemapate / necesită revizuire", nu sunt aruncate.
- `service.py` — `construieste_tabel_mapare` (pipeline complet),
  `aplica_corectie_manuala` (corecția user-ului suprascrie/confirmă maparea AI;
  devine `MANUAL`, scor 1.0, `confirmat`), `statistici_mapare` (progres pentru
  ecranul de review).

Acoperă cererea: *"conturile sunt la fel → mapăm automat (poate AI) și user-ul
poate corecta dacă ceva e mapat greșit."*

### `app/planning/` — planning lunar

- `models.py` — `Assumption` cu **două celule de procent**: `procent_calculat`
  (derivat) și `procent_manual` (celula editabilă de user). Manual câștigă,
  inclusiv 0% explicit; `None` cade pe calculat. `Plan` (an + assumptions),
  `OutlookLine` (an, lună, metric, valoare).
- `service.py` — `procent_efectiv` (rezolvă celula efectivă),
  `accepta_assumptions` (la accept, expandează fiecare assumption în **outlook pe
  12 luni**, creștere compusă lună-de-lună).

Acoperă cererile: *"la accept assumptions să se schimbe outlook-ul pe un an
întreg, pe lună"* și *"încă un cell unde user-ul poate adăuga manual procentul."*

### Test & calitate

- 20 teste unitare (`tests/unit/`), rulează fără Postgres.
- `ruff check` curat, `mypy --strict` curat pe ambele pachete.

## Blocat — necesită input extern (nu s-a inventat nimic)

1. **Extracție reală de date / NetSuite** — Sanda întreabă startup-ul de acces.
   Când există, se adaugă un connector în spatele unei interfețe de extracție
   (același tiparul stub→real).
2. **Cele 3 rapoarte + Excel-ul de account mapping** — nu sunt în repo. Sunt
   sursa de adevăr pentru: formatul concret de `ContSursa`, planul real de
   conturi canonice (seed-ul `ContCanonic`), și un set de regresie pentru
   acuratețea mapper-ului. **Pune-le în `docs/reference/`** și calibrez
   sinonimele + pragul pe ele.

## Follow-up (după ce sosesc atașamentele / accesul)

- Persistență SQLAlchemy + Alembic pentru `ContCanonic` / `ContSursa` /
  `MapareCont` / `Plan` / `OutlookLine` (acum sunt dataclasses, intenționat
  DB-independent).
- Pagina separată pentru planul pe lună (cerere Sanda) — UI peste `OutlookLine`.
- Endpoint-uri API + ecran de review pentru maparea conturilor (accept/corect).
- Mapper LLM real în spatele `AccountMapper`, calibrat pe rapoartele reale.
- Parser de rapoarte (NetSuite / Excel) → `list[ContSursa]`.
