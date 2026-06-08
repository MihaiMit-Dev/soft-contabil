"""Service layer for the semantic finance layer: build the table, accept human
corrections, report progress."""

from dataclasses import replace
from decimal import Decimal

from app.semantic.mapper import AccountMapper, suggest_mappings
from app.semantic.models import ContCanonic, ContSursa, MapareCont, SursaMapare


def construieste_tabel_mapare(
    surse: list[ContSursa],
    plan: list[ContCanonic],
    mapper: AccountMapper,
) -> list[MapareCont]:
    """Produce the full source→canonical mapping table for one report."""
    return suggest_mappings(surse, plan, mapper)


def aplica_corectie_manuala(mapare: MapareCont, cont_canonic_cod: str) -> MapareCont:
    """Override (or confirm) a mapping with a human decision.

    A manual decision is authoritative: source becomes MANUAL, the row is marked
    confirmed, score is pinned to 1.0, and the review flag is cleared. Returns a
    new record; the original AI suggestion is left intact.
    """
    return replace(
        mapare,
        cont_canonic_cod=cont_canonic_cod,
        scor=Decimal("1.0"),
        sursa=SursaMapare.MANUAL,
        confirmat=True,
        necesita_revizuire=False,
    )


def statistici_mapare(tabel: list[MapareCont]) -> dict[str, int]:
    """Summarize mapping progress for a dashboard / review screen."""
    return {
        "total": len(tabel),
        "mapate": sum(1 for m in tabel if m.cont_canonic_cod is not None),
        "confirmate": sum(1 for m in tabel if m.confirmat),
        "necesita_revizuire": sum(1 for m in tabel if m.necesita_revizuire),
    }
