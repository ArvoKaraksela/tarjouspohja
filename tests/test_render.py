from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from tarjouspohja.models import Line, Party, Quote
from tarjouspohja.render import render_html


def quote(**overrides: object) -> Quote:
    base = Quote(
        number="2026-001",
        issue_date=date(2026, 12, 15),
        valid_days=30,
        supplier=Party("Esimerkki Tmi", "1618033-3"),
        customer=Party("Mallikas Oy"),
        subject="Myyntimateriaali",
        summary="",
        lines=(
            Line("Esitys", Decimal(1), "kpl", Decimal(480), Decimal("25.5")),
            Line("Muutokset", Decimal("2.5"), "h", Decimal(65), Decimal("25.5")),
        ),
        delivery_note="5 arkipäivää",
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def test_html_contains_key_figures() -> None:
    html = render_html(quote())
    assert "TARJOUS" in html
    assert "2026-001" in html
    assert "15.12.2026" in html and "14.1.2027" in html  # issue date and valid-until
    assert "642,50 €" in html  # net: 480 + 162.50
    assert "163,84 €" in html  # VAT 25.5 % of 642.50 = 163.8375
    assert "806,34 €" in html  # gross
    assert "Arvonlisävero 25,5 %" in html


def test_user_text_is_html_escaped() -> None:
    html = render_html(quote(subject="<script>alert(1)</script> & co"))
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html and "&amp; co" in html


def test_non_vat_registered_quote_has_no_vat_lines_and_a_note() -> None:
    html = render_html(quote(vat_registered=False))
    assert "Arvonlisävero" not in html
    assert "ei ole arvonlisäverovelvollinen" in html
    assert "642,50 €" in html


def test_optional_sections_are_left_out_when_empty() -> None:
    html = render_html(quote(delivery_note=""))
    assert "Toimitus ja aikataulu" not in html
    assert "IBAN" not in html
