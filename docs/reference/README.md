# Reference inputs for FP&A ingestion — DROP FILES HERE

`app/semantic/extract/` is built against the **real** files placed in this
folder, not against assumptions. Until they exist, ingestion is on hold (per
`docs/spec/2026-06-08-fpa-semantic-finance-layer-design.md` §5, §9).

## What to drop here

1. **The 3 linked reports** (no real numbers needed — structure is what matters):
   - e.g. `pnl-sample.xlsx`, `balance-sheet-sample.xlsx`, `cash-flow-sample.xlsx`
   - keep them connected/linked as in the original so reconciliation ties can be
     derived (§4 cross-report reconciliation).
2. **The account-mapping Excel** (one mapping per report):
   - e.g. `account-mapping.xlsx`
   - this becomes both the canonical-chart seed and the mapper's labelled
     regression set (§10 acceptance criteria 3).

CSV exports are fine too if Excel is inconvenient.

## What I need to read off them (the §9 open questions)

These drive the parser and the canonical seed; I'll answer them from the files,
but if anything is non-obvious, a one-line note in the file helps:

- Column layout: which column holds the account label vs. the account code.
- Period orientation: **wide** (one column per month) or **long** (a period
  column + a value column)?
- The canonical chart: codes, labels, categories, and any hierarchy/rollups.
- The documented tie relationships between the 3 reports (e.g. P&L net result →
  BS movement → CF), so reconciliation asserts the right identity.
- Whether assumptions should sit per canonical account, per category, or per a
  smaller set of headline metrics.

## Note

This folder is for **format/structure reference**. If any file contains real,
confidential figures, say so — it should not be committed to git; I'll add it to
`.gitignore` and work from it locally only.
