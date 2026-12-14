"""Command line: asks the questions, validates, writes the quotation.

    python -m tarjouspohja                         # interview
    python -m tarjouspohja --supplier yritys.json  # skip your own details
    python -m tarjouspohja --from-json tarjous.json
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from tarjouspohja.calc import parse_decimal, totals, format_eur
from tarjouspohja.loader import LoadError, load_quote, load_supplier
from tarjouspohja.models import Line, Party, Quote
from tarjouspohja.render import PdfUnavailable, html_to_pdf, render_html
from tarjouspohja.validate import validate_quote

# (question, default) -> answer. Empty answer means "use the default".
Ask = Callable[[str, str], str]


def input_ask(question: str, default: str) -> str:
    suffix = f" [{default}]" if default else ""
    return input(f"{question}{suffix}: ").strip()


def _text(ask: Ask, question: str, default: str = "") -> str:
    return ask(question, default).strip() or default


def _number(ask: Ask, question: str, default: str) -> Decimal:
    while True:
        answer = _text(ask, question, default)
        try:
            return parse_decimal(answer)
        except ValueError:
            print(f"  '{answer}' ei ole luku, yritä uudelleen.")


def _yes(ask: Ask, question: str, default: bool) -> bool:
    answer = _text(ask, f"{question} (k/e)", "k" if default else "e").lower()
    return answer.startswith("k")


def _party(ask: Ask, role: str, *, business_id_default: str = "") -> Party:
    return Party(
        name=_text(ask, f"{role}: nimi"),
        business_id=_text(ask, f"{role}: Y-tunnus (tyhjä jos ei ole)", business_id_default),
        contact=_text(ask, f"{role}: yhteyshenkilö"),
        email=_text(ask, f"{role}: sähköposti"),
        phone=_text(ask, f"{role}: puhelin") if role == "Tarjoaja" else "",
        address=_text(ask, f"{role}: osoite (esim. Katu 1, 90100 Oulu)"),
    )


def interview(ask: Ask, today: date, supplier: Party | None = None) -> Quote:
    """Ask everything a basic quotation needs, in the order people think about it."""
    if supplier is None:
        supplier = _party(ask, "Tarjoaja")
    vat_registered = _yes(ask, "Oletko arvonlisäverovelvollinen", True)
    customer = _party(ask, "Asiakas")
    subject = _text(ask, "Tarjouksen otsikko (mitä tarjotaan)")
    summary = _text(ask, "Lyhyt kuvaus kohteesta (valinnainen)")

    lines: list[Line] = []
    print("Lisää rivit. Tyhjä kuvaus lopettaa.")
    while True:
        description = _text(ask, f"Rivi {len(lines) + 1}: kuvaus")
        if not description:
            break
        lines.append(
            Line(
                description=description,
                quantity=_number(ask, "  määrä", "1"),
                unit=_text(ask, "  yksikkö", "kpl"),
                unit_price=_number(ask, "  à-hinta ilman alv:ta (€)", "0"),
                vat_rate=_number(ask, "  alv-%", "25,5") if vat_registered else Decimal(0),
            )
        )

    return Quote(
        number=_text(ask, "Tarjousnumero", f"{today.year}-001"),
        issue_date=today,
        valid_days=int(_number(ask, "Voimassaolo (päivää)", "30")),
        supplier=supplier,
        customer=customer,
        subject=subject,
        summary=summary,
        lines=tuple(lines),
        vat_registered=vat_registered,
        payment_terms_days=int(_number(ask, "Maksuehto (päivää netto)", "14")),
        delivery_note=_text(ask, "Toimitus ja aikataulu (valinnainen)"),
        notes=_text(ask, "Lisätiedot (valinnainen)"),
        iban=_text(ask, "IBAN (valinnainen)"),
    )


def _safe_name(number: str) -> str:
    return re.sub(r"[^\w.-]", "-", number).strip("-") or "tarjous"


def main(argv: Sequence[str], ask: Ask = input_ask, today: date | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tarjouspohja", description="Tee tarjous kysyttyjen tietojen pohjalta.")
    parser.add_argument("--from-json", type=Path, help="lue tarjous JSON-tiedostosta (ei kysymyksiä)")
    parser.add_argument("--supplier", type=Path, help="oman yrityksen tiedot JSON-tiedostosta")
    parser.add_argument("--out", type=Path, default=Path("out"), help="kansio tuloksille (oletus: out)")
    parser.add_argument("--no-pdf", action="store_true", help="tee vain HTML")
    args = parser.parse_args(list(argv))

    try:
        if args.from_json:
            quote = load_quote(args.from_json)
        else:
            supplier = load_supplier(args.supplier) if args.supplier else None
            quote = interview(ask, today or date.today(), supplier)
    except (LoadError, OSError) as exc:
        print(f"Virhe: {exc}", file=sys.stderr)
        return 2

    problems = validate_quote(quote)
    if problems:
        print("Tarjousta ei tehty, korjaa nämä:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem.message}", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    base = args.out / f"tarjous-{_safe_name(quote.number)}"
    html_path = base.with_suffix(".html")
    html_path.write_text(render_html(quote), encoding="utf-8")
    print(f"Kokonaishinta: {format_eur(totals(quote).gross)}")
    print(f"HTML: {html_path}")

    if not args.no_pdf:
        pdf_path = base.with_suffix(".pdf")
        try:
            html_to_pdf(html_path, pdf_path)
            print(f"PDF:  {pdf_path}")
        except PdfUnavailable as exc:
            print(f"PDF:  ohitettu. {exc}")
    return 0


def run() -> None:
    raise SystemExit(main(sys.argv[1:]))
