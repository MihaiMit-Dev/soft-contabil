"""Domain models for monthly financial planning.

An ``Assumption`` carries both a *computed* growth percent (derived from history)
and an optional *manual* percent the user types into a dedicated cell. The manual
value, when present, wins — including an explicit 0%. Accepting the assumptions
expands them into a 12-month outlook for the plan year.
"""

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class Assumption:
    """A growth assumption for one metric.

    ``procent_manual`` is the user-editable override cell. ``None`` means "not
    set, use the computed percent"; ``Decimal("0")`` is a real 0% override.
    Percents are expressed in whole-number form (10 == 10%).
    """

    metric: str
    procent_calculat: Decimal
    procent_manual: Decimal | None = None


@dataclass(frozen=True)
class Plan:
    """A yearly plan: the set of assumptions for a given year."""

    an: int
    assumptions: list[Assumption] = field(default_factory=list)


@dataclass(frozen=True)
class OutlookLine:
    """One month of projected value for one metric."""

    an: int
    luna: int  # 1..12
    metric: str
    valoare: Decimal
