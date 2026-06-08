from decimal import Decimal

from app.semantic.mapper import HeuristicMapper, suggest_mappings
from app.semantic.models import ContCanonic, ContSursa, SursaMapare


def _plan_conturi() -> list[ContCanonic]:
    return [
        ContCanonic(cod="611", denumire="Venituri din vânzări", categorie="VENITURI"),
        ContCanonic(cod="711", denumire="Costul vânzărilor", categorie="CHELTUIELI"),
        ContCanonic(cod="713", denumire="Cheltuieli administrative", categorie="CHELTUIELI"),
        ContCanonic(cod="531", denumire="Datorii salariale", categorie="DATORII"),
    ]


def test_heuristic_maps_exact_synonym_with_high_confidence() -> None:
    mapper = HeuristicMapper(_plan_conturi())
    sursa = ContSursa(cod_extern="4000", denumire="Sales revenue", raport="P&L")
    sugestie = mapper.suggest(sursa)
    assert sugestie is not None
    assert sugestie.cont_canonic_cod == "611"
    assert sugestie.scor >= Decimal("0.6")
    assert sugestie.sursa == SursaMapare.AI


def test_heuristic_matches_romanian_name_overlap() -> None:
    mapper = HeuristicMapper(_plan_conturi())
    sursa = ContSursa(
        cod_extern="7100", denumire="Cheltuieli generale administrative", raport="P&L"
    )
    sugestie = mapper.suggest(sursa)
    assert sugestie is not None
    assert sugestie.cont_canonic_cod == "713"


def test_heuristic_returns_none_below_threshold() -> None:
    mapper = HeuristicMapper(_plan_conturi(), prag=Decimal("0.5"))
    sursa = ContSursa(cod_extern="9999", denumire="Mango import licensing fees", raport="P&L")
    assert mapper.suggest(sursa) is None


def test_suggest_mappings_covers_all_sources() -> None:
    plan = _plan_conturi()
    surse = [
        ContSursa(cod_extern="4000", denumire="Sales revenue", raport="P&L"),
        ContSursa(cod_extern="6000", denumire="Payroll liabilities", raport="BS"),
        ContSursa(cod_extern="9999", denumire="Total unrelated zzz", raport="P&L"),
    ]
    maples = suggest_mappings(surse, plan, mapper=HeuristicMapper(plan))
    assert len(maples) == 3
    by_cod = {m.cont_sursa_cod: m for m in maples}
    assert by_cod["4000"].cont_canonic_cod == "611"
    assert by_cod["6000"].cont_canonic_cod == "531"
    # Unmatched source is returned as an explicit unmapped row, not dropped.
    assert by_cod["9999"].cont_canonic_cod is None
    assert by_cod["9999"].necesita_revizuire is True
