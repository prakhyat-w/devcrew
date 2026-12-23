"""Money is an int number of cents everywhere. Convert only at the API edge."""

from decimal import Decimal, InvalidOperation

from ledger.errors import Invalid


def parse_amount(text):
    """'19.99' -> 1999. Rejects negatives, more than two decimals and anything else."""
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise Invalid(f"not an amount: {text!r}") from None
    if not value.is_finite() or value < 0 or value != value.quantize(Decimal("0.01")):
        raise Invalid(f"not an amount: {text!r}")
    return int(value * 100)


def format_cents(cents):
    """1999 -> '19.99'."""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"
