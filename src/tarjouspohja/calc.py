"""Money maths. All rounding is half-up to whole cents, VAT is calculated once per rate
on the summed net amounts (the usual way on Finnish invoices), not per row."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from tarjouspohja.models import Line, Quote

CENT = Decimal("0.01")
HUNDRED = Decimal(100)


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_decimal(text: str) -> Decimal:
    """Parse numbers the way people type them in Finland: '1 234,50', '25,5', '12.5'."""
    cleaned = re.sub(r"[\s €%]", "", text).replace(",", ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"not a number: {text!r}") from None


def line_net(line: Line) -> Decimal:
    return cents(line.quantity * line.unit_price)


@dataclass(frozen=True)
class Totals:
    net: Decimal
    vat_by_rate: dict[Decimal, Decimal]  # rate % -> VAT amount, only rates > 0
    net_by_rate: dict[Decimal, Decimal]  # rate % -> net amount the VAT was calculated from
    vat_total: Decimal
    gross: Decimal


def totals(quote: Quote) -> Totals:
    net_by_rate: dict[Decimal, Decimal] = {}
    for line in quote.lines:
        rate = line.vat_rate if quote.vat_registered else Decimal(0)
        net_by_rate[rate] = net_by_rate.get(rate, Decimal(0)) + line_net(line)
    vat_by_rate = {
        rate: cents(net * rate / HUNDRED) for rate, net in net_by_rate.items() if rate > 0
    }
    net = sum(net_by_rate.values(), Decimal(0))
    vat_total = sum(vat_by_rate.values(), Decimal(0))
    return Totals(
        net=net,
        vat_by_rate=dict(sorted(vat_by_rate.items())),
        net_by_rate=dict(sorted(net_by_rate.items())),
        vat_total=vat_total,
        gross=net + vat_total,
    )


def valid_until(quote: Quote) -> date:
    return quote.issue_date + timedelta(days=quote.valid_days)


def format_eur(value: Decimal) -> str:
    """1234.5 -> '1 234,50 €' (non-breaking spaces so it never wraps)."""
    whole, frac = f"{cents(value):.2f}".split(".")
    sign = "-" if whole.startswith("-") else ""
    digits = whole.lstrip("-")
    groups: list[str] = []
    while digits:
        groups.insert(0, digits[-3:])
        digits = digits[:-3]
    return f"{sign}{chr(0xA0).join(groups)},{frac} €"


def format_number(value: Decimal) -> str:
    """Quantities and rates: drop pointless zeros, decimal comma ('25,5', '2')."""
    text = format(value.normalize(), "f")
    return text.replace(".", ",")


def format_date(value: date) -> str:
    return f"{value.day}.{value.month}.{value.year}"
