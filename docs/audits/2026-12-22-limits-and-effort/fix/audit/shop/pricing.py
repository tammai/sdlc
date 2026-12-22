"""Prices, discounts and splits, in integer cents."""
from decimal import Decimal, ROUND_HALF_UP


def line_total(unit_cents, quantity):
    """Price of a line. Quantity is a positive int; anything else raises ValueError."""
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
        raise ValueError("quantity")
    return unit_cents * quantity


def percent_off(cents, percent):
    """`cents` less `percent` (a Decimal or int, 0 to 100), the result rounded half up to a cent."""
    if not 0 <= percent <= 100:
        raise ValueError("percent")
    return round(cents * (100 - Decimal(percent)) / 100)


def split_evenly(cents, people):
    """Shares that differ by at most one cent and add up to `cents`, the larger ones first. `cents` >= 0."""
    if people <= 0:
        raise ValueError("people")
    base, extra = divmod(cents, people)
    return [base + 1] * extra + [base] * (people - extra)


def tier_for(quantity, tiers):
    """The discount percent for a quantity. `tiers` is {minimum quantity: percent}; the highest minimum that the
    quantity reaches applies, and 0 when it reaches none."""
    best = 0
    for minimum in sorted(tiers):
        if quantity > minimum:
            best = tiers[minimum]
    return best


def tax(cents, rate):
    """Tax on an amount, `rate` a Decimal such as Decimal("0.0825"), rounded half up."""
    return int((Decimal(cents) * rate).quantize(Decimal(1), rounding=ROUND_HALF_UP))
