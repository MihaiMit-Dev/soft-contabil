"""Account mappers: pluggable strategies that propose a canonical account.

``AccountMapper`` is the contract. ``HeuristicMapper`` is the deterministic,
key-free default — token-overlap scoring with a small finance synonym lexicon.
An AI-backed mapper (LLM over the canonical chart) can implement the same
protocol later; the rest of the layer never changes. This mirrors the spec's
``curs_bnm`` stub-provider pattern: a real provider can drop in behind a stable
interface.
"""

from decimal import Decimal
from typing import Protocol

from app.semantic.models import (
    ContCanonic,
    ContSursa,
    MapareCont,
    SugestieMapare,
    SursaMapare,
)
from app.semantic.normalize import tokens

# Cross-language synonyms folded onto a shared concept token before scoring.
# Keeps "Sales revenue" and "Venituri din vânzări" comparable.
SINONIME: dict[str, str] = {
    "sales": "vanzari",
    "revenue": "venituri",
    "revenues": "venituri",
    "income": "venituri",
    "expenses": "cheltuieli",
    "expense": "cheltuieli",
    "cost": "cost",
    "costs": "cost",
    "payroll": "salariale",
    "salaries": "salariale",
    "wages": "salariale",
    "liabilities": "datorii",
    "liability": "datorii",
    "administrative": "administrative",
    "general": "administrative",
    "generale": "administrative",
}

PRAG_IMPLICIT = Decimal("0.4")


def _concepte(text: str) -> set[str]:
    return {SINONIME.get(tok, tok) for tok in tokens(text)}


def _scor(a: set[str], b: set[str]) -> Decimal:
    """Jaccard similarity of two concept sets, as a Decimal in [0, 1]."""
    if not a or not b:
        return Decimal("0")
    intersectie = len(a & b)
    reuniune = len(a | b)
    return (Decimal(intersectie) / Decimal(reuniune)).quantize(Decimal("0.0001"))


class AccountMapper(Protocol):
    """A strategy that proposes a canonical account for a source account."""

    def suggest(self, sursa: ContSursa) -> SugestieMapare | None: ...


class HeuristicMapper:
    """Deterministic mapper: best concept-overlap match above a threshold."""

    def __init__(self, plan: list[ContCanonic], prag: Decimal = PRAG_IMPLICIT) -> None:
        self._prag = prag
        self._index: list[tuple[ContCanonic, set[str]]] = [
            (cont, _concepte(cont.denumire)) for cont in plan
        ]

    def suggest(self, sursa: ContSursa) -> SugestieMapare | None:
        concepte_sursa = _concepte(sursa.denumire)
        cel_mai_bun: tuple[ContCanonic, Decimal] | None = None
        for cont, concepte_cont in self._index:
            scor = _scor(concepte_sursa, concepte_cont)
            if cel_mai_bun is None or scor > cel_mai_bun[1]:
                cel_mai_bun = (cont, scor)
        if cel_mai_bun is None or cel_mai_bun[1] < self._prag:
            return None
        return SugestieMapare(
            cont_canonic_cod=cel_mai_bun[0].cod,
            scor=cel_mai_bun[1],
            sursa=SursaMapare.AI,
        )


def suggest_mappings(
    surse: list[ContSursa],
    plan: list[ContCanonic],
    mapper: AccountMapper,
) -> list[MapareCont]:
    """Run the mapper over every source account.

    Unmatched sources are kept as explicit unmapped rows flagged for review,
    never silently dropped — the user always sees the full report.
    """
    rezultat: list[MapareCont] = []
    for sursa in surse:
        sugestie = mapper.suggest(sursa)
        if sugestie is None:
            rezultat.append(
                MapareCont(
                    cont_sursa_cod=sursa.cod_extern,
                    denumire_sursa=sursa.denumire,
                    cont_canonic_cod=None,
                    scor=Decimal("0"),
                    sursa=SursaMapare.AI,
                    confirmat=False,
                    necesita_revizuire=True,
                )
            )
        else:
            rezultat.append(
                MapareCont(
                    cont_sursa_cod=sursa.cod_extern,
                    denumire_sursa=sursa.denumire,
                    cont_canonic_cod=sugestie.cont_canonic_cod,
                    scor=sugestie.scor,
                    sursa=sugestie.sursa,
                    confirmat=False,
                    necesita_revizuire=False,
                )
            )
    return rezultat
