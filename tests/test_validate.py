from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from tarjouspohja.models import Line, Party, Quote
from tarjouspohja.validate import is_valid_business_id, validate_quote


def good_quote() -> Quote:
    return Quote(
        number="2026-001",
        issue_date=date(2026, 12, 15),
        valid_days=30,
        supplier=Party("Esimerkki Tmi", "1618033-3", email="a@b.fi"),
        customer=Party("Mallikas Oy", "1414213-0"),
        subject="Työ",
        summary="",
        lines=(Line("Rivi", Decimal(1), "kpl", Decimal(100), Decimal("25.5")),),
    )


@pytest.mark.parametrize("value", ["0116510-6", "2518463-5", "2218081-5", "0875416-5", "1618033-3"])
def test_real_and_generated_business_ids_are_valid(value: str) -> None:
    assert is_valid_business_id(value)


@pytest.mark.parametrize("value", ["0116510-7", "1234567-8", "123456-7", "01165106", "", "abcdefg-1"])
def test_bad_business_ids_are_invalid(value: str) -> None:
    assert not is_valid_business_id(value)


def test_good_quote_has_no_problems() -> None:
    assert validate_quote(good_quote()) == []


def test_all_problems_are_reported_at_once() -> None:
    quote = replace(
        good_quote(),
        number=" ",
        valid_days=0,
        customer=Party("", "1234567-8", email="ei-sähköposti"),
        lines=(Line("", Decimal(0), "kpl", Decimal(-1), Decimal(24)),),
    )
    fields = {p.field for p in validate_quote(quote)}
    assert {"number", "valid_days", "Asiakas.name", "Asiakas.business_id", "Asiakas.email", "lines[1]"} <= fields


def test_quote_without_lines_is_rejected() -> None:
    assert [p.field for p in validate_quote(replace(good_quote(), lines=()))] == ["lines"]


def test_vat_registered_supplier_needs_business_id_but_non_registered_does_not() -> None:
    no_id = replace(good_quote(), supplier=Party("Esimerkki Tmi"))
    assert [p.field for p in validate_quote(no_id)] == ["Tarjoaja.business_id"]
    assert validate_quote(replace(no_id, vat_registered=False)) == []


def test_unknown_vat_rate_is_rejected() -> None:
    bad = replace(good_quote(), lines=(Line("x", Decimal(1), "kpl", Decimal(1), Decimal(24)),))
    assert "alv-kanta" in validate_quote(bad)[0].message
