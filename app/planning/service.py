"""Planning service: resolve effective percents and expand a plan into a
12-month outlook when the user accepts the assumptions."""

from decimal import ROUND_HALF_UP, Decimal

from app.planning.models import Assumption, OutlookLine, Plan

LUNI_AN = 12
_BANI = Decimal("0.01")


def procent_efectiv(assumption: Assumption) -> Decimal:
    """The percent actually applied: the manual cell if set, else the computed one.

    A manual ``Decimal("0")`` is an explicit override and is honored — only
    ``None`` falls back to the computed value.
    """
    if assumption.procent_manual is not None:
        return assumption.procent_manual
    return assumption.procent_calculat


def accepta_assumptions(plan: Plan, baze: dict[str, Decimal]) -> list[OutlookLine]:
    """Expand each assumption into 12 monthly outlook lines for the plan year.

    Growth compounds month over month from the metric's base value:
    ``valoare(luna_n) = baza * (1 + r) ** n`` where ``r`` is the effective
    percent. ``baze`` must contain a base value for every assumption's metric.
    """
    outlook: list[OutlookLine] = []
    for assumption in plan.assumptions:
        baza = baze[assumption.metric]  # KeyError if a base is missing — intentional
        rata = procent_efectiv(assumption) / Decimal("100")
        factor = Decimal("1") + rata
        valoare = baza
        for luna in range(1, LUNI_AN + 1):
            valoare = valoare * factor
            outlook.append(
                OutlookLine(
                    an=plan.an,
                    luna=luna,
                    metric=assumption.metric,
                    valoare=valoare.quantize(_BANI, rounding=ROUND_HALF_UP),
                )
            )
    return outlook
