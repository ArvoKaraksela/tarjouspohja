from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from tarjouspohja.calc import (
    cents,
    format_eur,
    format_number,
    line_net,
    parse_decimal,
    totals,
    valid_until,
)
from tarjouspohja.models import Line, Party, Quote


def make_quote(*lines: Line, vat_registered: bool = True) -> Quote:
    return Quote(
        number="1",
        issue_date=date(2026, 12, 15),
        valid_days=30,
        supplier=Party("S", "1618033-3"),
        customer=Party("C"),
        subject="x",
        summary="",
        lines=tuple(lines),
        vat_registered=vat_registered,
    )


def line(qty: str, price: str, vat: str = "25.5") -> Line:
    return Line("x", Decimal(qty), "kpl", Decimal(price), Decimal(vat))


def test_rounding_is_half_up_not_bankers() -> None:
    assert cents(Decimal("0.125")) == Decimal("0.13")
    assert cents(Decimal("0.135")) == Decimal("0.14")


def test_line_net_multiplies_and_rounds() -> None:
    assert line_net(line("2.5", "65")) == Decimal("162.50")
    assert line_net(line("3", "0.333")) == Decimal("1.00")


def test_totals_single_rate() -> None:
    t = totals(make_quote(line("1", "100")))
    assert (t.net, t.vat_total, t.gross) == (Decimal("100.00"), Decimal("25.50"), Decimal("125.50"))


def test_vat_is_calculated_per_rate_on_summed_net() -> None:
    # Three rows of 0.10 at 25.5 %: per-row VAT would round each to 0.03 (=0.09),
    # per-rate on the sum gives 0.30 * 25.5 % = 0.0765 -> 0.08.
    t = totals(make_quote(line("1", "0.10"), line("1", "0.10"), line("1", "0.10")))
    assert t.vat_by_rate == {Decimal("25.5"): Decimal("0.08")}


def test_mixed_rates_and_zero_rate() -> None:
    t = totals(make_quote(line("1", "100", "25.5"), line("1", "200", "13.5"), line("1", "50", "0")))
    assert t.net == Decimal("350.00")
    assert t.vat_by_rate == {Decimal("13.5"): Decimal("27.00"), Decimal("25.5"): Decimal("25.50")}
    assert t.gross == Decimal("402.50")


def test_not_vat_registered_means_no_vat_at_all() -> None:
    t = totals(make_quote(line("1", "100", "25.5"), vat_registered=False))
    assert (t.vat_total, t.gross) == (Decimal(0), Decimal("100.00"))


def test_valid_until() -> None:
    assert valid_until(make_quote(line("1", "1"))) == date(2027, 1, 14)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1 234,50", "1234.50"), ("25,5", "25.5"), ("12.5", "12.5"), ("1 000 €", "1000"), ("25,5 %", "25.5")],
)
def test_parse_decimal_accepts_finnish_input(text: str, expected: str) -> None:
    assert parse_decimal(text) == Decimal(expected)


def test_parse_decimal_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        parse_decimal("abc")


def test_formatting() -> None:
    assert format_eur(Decimal("1234.5")) == "1 234,50 €"
    assert format_eur(Decimal("-5")) == "-5,00 €"
    assert format_eur(Decimal("1234567.891")) == "1 234 567,89 €"
    assert format_number(Decimal("25.50")) == "25,5"
    assert format_number(Decimal("100")) == "100"
