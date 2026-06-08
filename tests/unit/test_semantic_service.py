from decimal import Decimal

from app.semantic.mapper import HeuristicMapper
from app.semantic.models import ContCanonic, ContSursa, MapareCont, SursaMapare
from app.semantic.service import (
    aplica_corectie_manuala,
    construieste_tabel_mapare,
    statistici_mapare,
)


def _plan() -> list[ContCanonic]:
    return [
        ContCanonic(cod="611", denumire="Venituri din vânzări", categorie="VENITURI"),
        ContCanonic(cod="713", denumire="Cheltuieli administrative", categorie="CHELTUIELI"),
    ]


def test_construieste_tabel_mapare_runs_full_pipeline() -> None:
    plan = _plan()
    surse = [ContSursa(cod_extern="4000", denumire="Sales revenue", raport="P&L")]
    tabel = construieste_tabel_mapare(surse, plan, mapper=HeuristicMapper(plan))
    assert len(tabel) == 1
    assert tabel[0].cont_canonic_cod == "611"


def test_aplica_corectie_manuala_overrides_ai_suggestion() -> None:
    ai = MapareCont(
        cont_sursa_cod="4000",
        denumire_sursa="Sales revenue",
        cont_canonic_cod="611",
        scor=Decimal("0.7"),
        sursa=SursaMapare.AI,
        confirmat=False,
        necesita_revizuire=False,
    )
    corectat = aplica_corectie_manuala(ai, cont_canonic_cod="713")
    assert corectat.cont_canonic_cod == "713"
    assert corectat.sursa == SursaMapare.MANUAL
    assert corectat.confirmat is True
    assert corectat.necesita_revizuire is False
    assert corectat.scor == Decimal("1.0")
    # Original is untouched (immutability of the AI suggestion record).
    assert ai.cont_canonic_cod == "611"


def test_aplica_corectie_manuala_can_confirm_existing_ai_mapping() -> None:
    ai = MapareCont(
        cont_sursa_cod="4000",
        denumire_sursa="Sales revenue",
        cont_canonic_cod="611",
        scor=Decimal("0.7"),
        sursa=SursaMapare.AI,
        confirmat=False,
        necesita_revizuire=False,
    )
    confirmat = aplica_corectie_manuala(ai, cont_canonic_cod="611")
    assert confirmat.cont_canonic_cod == "611"
    assert confirmat.sursa == SursaMapare.MANUAL
    assert confirmat.confirmat is True


def test_statistici_mapare_counts_states() -> None:
    tabel = [
        MapareCont("1", "a", "611", Decimal("0.9"), SursaMapare.AI, False, False),
        MapareCont("2", "b", "713", Decimal("1.0"), SursaMapare.MANUAL, True, False),
        MapareCont("3", "c", None, Decimal("0"), SursaMapare.AI, False, True),
    ]
    stats = statistici_mapare(tabel)
    assert stats["total"] == 3
    assert stats["mapate"] == 2
    assert stats["confirmate"] == 1
    assert stats["necesita_revizuire"] == 1
