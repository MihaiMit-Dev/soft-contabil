"""Domain models for the semantic finance layer.

These are deliberately persistence-agnostic dataclasses: the layer's value is
the mapping logic, which must be unit-testable without a database. Persistence
wiring (SQLAlchemy + Alembic) is a follow-up once the real report formats are
confirmed — see docs/proposals/.
"""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class SursaMapare(StrEnum):
    """Where a mapping decision came from."""

    AI = "AI"
    MANUAL = "MANUAL"


@dataclass(frozen=True)
class ContCanonic:
    """A canonical account in the unified chart — the target of every mapping.

    The chart is the same across companies; only the report labels differ.
    """

    cod: str
    denumire: str
    categorie: str  # e.g. VENITURI | CHELTUIELI | ACTIVE | DATORII | CAPITAL


@dataclass(frozen=True)
class ContSursa:
    """A raw account line as it appears in one company's report."""

    cod_extern: str
    denumire: str
    raport: str  # which source report it came from, e.g. "P&L", "BS", "CF"


@dataclass(frozen=True)
class SugestieMapare:
    """A mapper's proposal for one source account before it becomes a MapareCont."""

    cont_canonic_cod: str
    scor: Decimal
    sursa: SursaMapare = SursaMapare.AI


@dataclass(frozen=True)
class MapareCont:
    """A single source→canonical mapping decision, with provenance.

    ``necesita_revizuire`` flags rows the user must look at (no confident AI
    match, or an unmapped source). ``confirmat`` is set once a human accepts or
    corrects the row. Frozen so a confirmed correction never mutates the AI
    record in place — the service returns a fresh instance.
    """

    cont_sursa_cod: str
    denumire_sursa: str
    cont_canonic_cod: str | None
    scor: Decimal
    sursa: SursaMapare
    confirmat: bool
    necesita_revizuire: bool
