from decimal import Decimal

import pytest

from app.planning.models import Assumption, Plan
from app.planning.service import accepta_assumptions, procent_efectiv


def test_procent_efectiv_uses_manual_when_present() -> None:
    a = Assumption(
        metric="venituri",
        procent_calculat=Decimal("5.0"),
        procent_manual=Decimal("8.5"),
    )
    assert procent_efectiv(a) == Decimal("8.5")


def test_procent_efectiv_falls_back_to_calculat() -> None:
    a = Assumption(metric="venituri", procent_calculat=Decimal("5.0"))
    assert procent_efectiv(a) == Decimal("5.0")


def test_procent_efectiv_manual_zero_is_respected() -> None:
    # A manual 0% is an explicit override, not "missing".
    a = Assumption(
        metric="venituri",
        procent_calculat=Decimal("5.0"),
        procent_manual=Decimal("0"),
    )
    assert procent_efectiv(a) == Decimal("0")


def test_accepta_assumptions_produces_twelve_months_per_metric() -> None:
    plan = Plan(
        an=2026,
        assumptions=[
            Assumption(metric="venituri", procent_calculat=Decimal("10")),
            Assumption(metric="cheltuieli", procent_calculat=Decimal("0")),
        ],
    )
    baze = {"venituri": Decimal("1000"), "cheltuieli": Decimal("400")}
    outlook = accepta_assumptions(plan, baze)
    assert len(outlook) == 24
    venituri = [ln for ln in outlook if ln.metric == "venituri"]
    assert [ln.luna for ln in venituri] == list(range(1, 13))
    assert all(ln.an == 2026 for ln in venituri)


def test_accepta_assumptions_compounds_monthly_growth() -> None:
    plan = Plan(
        an=2026,
        assumptions=[Assumption(metric="venituri", procent_calculat=Decimal("10"))],
    )
    outlook = accepta_assumptions(plan, {"venituri": Decimal("1000")})
    luna1 = next(ln for ln in outlook if ln.luna == 1)
    luna2 = next(ln for ln in outlook if ln.luna == 2)
    assert luna1.valoare == Decimal("1100.00")  # 1000 * 1.10
    assert luna2.valoare == Decimal("1210.00")  # 1100 * 1.10


def test_accepta_assumptions_manual_override_changes_outlook() -> None:
    plan = Plan(
        an=2026,
        assumptions=[
            Assumption(
                metric="venituri",
                procent_calculat=Decimal("10"),
                procent_manual=Decimal("0"),
            )
        ],
    )
    outlook = accepta_assumptions(plan, {"venituri": Decimal("1000")})
    assert all(ln.valoare == Decimal("1000.00") for ln in outlook)


def test_accepta_assumptions_requires_base_for_each_metric() -> None:
    plan = Plan(
        an=2026,
        assumptions=[Assumption(metric="venituri", procent_calculat=Decimal("10"))],
    )
    with pytest.raises(KeyError):
        accepta_assumptions(plan, {})
