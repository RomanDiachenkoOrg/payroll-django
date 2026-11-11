"""Pure payroll arithmetic.

Nothing in this module touches the database, so it can be used from views,
services, the API and data migrations alike. All amounts are ``Decimal``.

Rules (monthly pay):
  * salaried: gross = annual salary / 12
  * hourly:   gross = rate * regular + rate * 1.5 * overtime, where overtime is
              every hour above 40 in a single week
  * income tax is progressive on the monthly gross (see DEFAULT_BRACKETS)
  * social contribution 5 % of gross, pension 3 % of gross when opted in
  * net = gross - tax - social - pension - other deductions
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional, Sequence

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
OVERTIME_THRESHOLD = Decimal("40")
OVERTIME_MULTIPLIER = Decimal("1.5")
DEFAULT_SOCIAL_RATE = Decimal("0.05")
DEFAULT_PENSION_RATE = Decimal("0.03")


@dataclass(frozen=True)
class Bracket:
    lower: Decimal
    upper: Optional[Decimal]
    rate: Decimal


DEFAULT_BRACKETS = (
    Bracket(Decimal("0"), Decimal("1000"), Decimal("0")),
    Bracket(Decimal("1000"), Decimal("4000"), Decimal("0.15")),
    Bracket(Decimal("4000"), None, Decimal("0.25")),
)


@dataclass(frozen=True)
class PayslipFigures:
    gross: Decimal
    income_tax: Decimal
    social: Decimal
    pension: Decimal
    other_deductions: Decimal
    net: Decimal

    @property
    def total_deductions(self):
        return self.income_tax + self.social + self.pension + self.other_deductions


def money(value) -> Decimal:
    """Round to cents, half-up."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def split_weekly_hours(total_hours) -> tuple:
    """Split the hours of one week into (regular, overtime)."""
    total = Decimal(total_hours)
    if total > OVERTIME_THRESHOLD:
        return OVERTIME_THRESHOLD, total - OVERTIME_THRESHOLD
    return total, Decimal("0")


def salaried_gross(annual_salary) -> Decimal:
    return money(Decimal(annual_salary) / 12)


def hourly_hours(weekly_totals: Iterable) -> tuple:
    regular = Decimal("0")
    overtime = Decimal("0")
    for total in weekly_totals:
        r, o = split_weekly_hours(total)
        regular += r
        overtime += o
    return regular, overtime


def hourly_gross(rate, weekly_totals: Iterable) -> Decimal:
    rate = Decimal(rate)
    regular, overtime = hourly_hours(weekly_totals)
    return money(rate * regular + rate * OVERTIME_MULTIPLIER * overtime)


def income_tax(gross, brackets: Sequence[Bracket] = DEFAULT_BRACKETS) -> Decimal:
    """Progressive (marginal) income tax on a monthly gross amount."""
    gross = Decimal(gross)
    tax = Decimal("0")
    for bracket in sorted(brackets, key=lambda b: b.lower):
        if gross <= bracket.lower:
            break
        top = gross if bracket.upper is None else min(gross, bracket.upper)
        tax += (top - bracket.lower) * bracket.rate
    return tax.quantize(CENT)


def calculate_payslip(
    gross,
    pension_opt_in: bool,
    other_deductions=ZERO,
    brackets: Sequence[Bracket] = DEFAULT_BRACKETS,
    social_rate=DEFAULT_SOCIAL_RATE,
    pension_rate=DEFAULT_PENSION_RATE,
) -> PayslipFigures:
    gross = money(gross)
    tax = income_tax(gross, brackets)
    social = money(gross * Decimal(social_rate))
    pension = money(gross * Decimal(pension_rate)) if pension_opt_in else ZERO
    other = money(other_deductions or ZERO)
    net = gross - tax - social - pension - other
    return PayslipFigures(
        gross=gross,
        income_tax=tax,
        social=social,
        pension=pension,
        other_deductions=other,
        net=money(net),
    )
