"""Quote -> standalone HTML (A4, print-ready) and optional PDF via a local Chrome/Chromium."""

from __future__ import annotations

import shutil
import subprocess
from html import escape
from pathlib import Path

from tarjouspohja.calc import (
    format_date,
    format_eur,
    format_number,
    line_net,
    totals,
    valid_until,
)
from tarjouspohja.models import Party, Quote

_CSS = """
@page { size: A4; margin: 16mm 16mm 18mm; }
* { box-sizing: border-box; }
body { font-family: "Liberation Sans", Arial, Helvetica, sans-serif; font-size: 10pt; color: #1a1a1a;
       line-height: 1.4; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
header { display: flex; justify-content: space-between; align-items: flex-start;
         border-bottom: 3px solid #1e4b8f; padding-bottom: 10px; }
h1 { font-size: 24pt; letter-spacing: 1px; color: #1e4b8f; margin: 0; }
.meta { text-align: right; font-size: 9.5pt; }
.meta b { display: inline-block; min-width: 82px; text-align: left; }
.parties { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin: 16px 0 10px; }
.party h3, h2 { font-size: 8.5pt; text-transform: uppercase; letter-spacing: 1.2px; color: #1e4b8f; margin: 0 0 4px; }
.party .n { font-weight: 700; font-size: 11pt; }
.party div { white-space: pre-line; }
.subject { margin: 14px 0 4px; font-size: 13pt; font-weight: 700; }
.summary { margin: 0 0 12px; white-space: pre-line; }
table { width: 100%; border-collapse: collapse; }
th { text-align: left; font-size: 8.5pt; text-transform: uppercase; letter-spacing: .6px; color: #fff;
     background: #1e4b8f; padding: 5px 6px; }
td { padding: 6px; border-bottom: 1px solid #d5dae1; vertical-align: top; }
.r { text-align: right; white-space: nowrap; }
.sum { width: 56%; margin: 10px 0 0 auto; }
.sum td { border: 0; padding: 3px 6px; }
.sum .grand td { border-top: 2px solid #1e4b8f; font-weight: 700; font-size: 12pt; padding-top: 6px; }
.terms { margin-top: 18px; }
.terms p { margin: 2px 0; white-space: pre-line; }
.sign { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; margin-top: 34px; break-inside: avoid; }
.sign .box { border-top: 1px solid #1a1a1a; padding-top: 4px; font-size: 8.5pt; color: #52606d; }
.small { font-size: 8.5pt; color: #52606d; margin-top: 10px; }
"""


def _party_block(title: str, party: Party) -> str:
    lines = [f'<div class="n">{escape(party.name)}</div>']
    if party.business_id:
        lines.append(f"<div>Y-tunnus {escape(party.business_id)}</div>")
    if party.address:
        lines.append(f"<div>{escape(party.address)}</div>")
    if party.contact:
        lines.append(f"<div>{escape(party.contact)}</div>")
    if party.phone:
        lines.append(f"<div>{escape(party.phone)}</div>")
    if party.email:
        lines.append(f"<div>{escape(party.email)}</div>")
    return f'<div class="party"><h3>{title}</h3>{"".join(lines)}</div>'


def render_html(quote: Quote) -> str:
    t = totals(quote)

    rows = []
    for line in quote.lines:
        vat_cell = f"<td class='r'>{format_number(line.vat_rate)} %</td>" if quote.vat_registered else ""
        rows.append(
            "<tr>"
            f"<td>{escape(line.description)}</td>"
            f"<td class='r'>{format_number(line.quantity)} {escape(line.unit)}</td>"
            f"<td class='r'>{format_eur(line.unit_price)}</td>"
            f"{vat_cell}"
            f"<td class='r'>{format_eur(line_net(line))}</td>"
            "</tr>"
        )
    vat_head = "<th class='r'>Alv</th>" if quote.vat_registered else ""

    if quote.vat_registered:
        sum_rows = [f"<tr><td>Yhteensä (alv 0 %)</td><td class='r'>{format_eur(t.net)}</td></tr>"]
        for rate, amount in t.vat_by_rate.items():
            sum_rows.append(
                f"<tr><td>Arvonlisävero {format_number(rate)} %</td><td class='r'>{format_eur(amount)}</td></tr>"
            )
        sum_rows.append(
            f"<tr class='grand'><td>Kokonaishinta (sis. alv)</td><td class='r'>{format_eur(t.gross)}</td></tr>"
        )
        vat_note = ""
    else:
        sum_rows = [f"<tr class='grand'><td>Kokonaishinta</td><td class='r'>{format_eur(t.net)}</td></tr>"]
        vat_note = '<p class="small">Tarjoaja ei ole arvonlisäverovelvollinen, joten hinnat eivät sisällä arvonlisäveroa.</p>'

    terms = [
        f"<p><b>Voimassa:</b> {format_date(valid_until(quote))} asti</p>",
        f"<p><b>Maksuehto:</b> {quote.payment_terms_days} päivää netto</p>",
    ]
    if quote.delivery_note:
        terms.append(f"<p><b>Toimitus ja aikataulu:</b> {escape(quote.delivery_note)}</p>")
    if quote.iban:
        terms.append(f"<p><b>IBAN:</b> {escape(quote.iban)}</p>")
    if quote.notes:
        terms.append(f"<p><b>Lisätiedot:</b> {escape(quote.notes)}</p>")

    summary = f'<p class="summary">{escape(quote.summary)}</p>' if quote.summary else ""

    return f"""<!DOCTYPE html>
<html lang="fi"><head><meta charset="utf-8"><title>Tarjous {escape(quote.number)}</title>
<style>{_CSS}</style></head><body>
<header>
  <h1>TARJOUS</h1>
  <div class="meta">
    <div><b>Tarjousnumero</b> {escape(quote.number)}</div>
    <div><b>Päivämäärä</b> {format_date(quote.issue_date)}</div>
    <div><b>Voimassa</b> {format_date(valid_until(quote))} asti</div>
  </div>
</header>
<section class="parties">
  {_party_block("Tarjoaja", quote.supplier)}
  {_party_block("Asiakas", quote.customer)}
</section>
<div class="subject">{escape(quote.subject)}</div>
{summary}
<table>
  <thead><tr><th>Kuvaus</th><th class="r">Määrä</th><th class="r">À-hinta (alv 0 %)</th>{vat_head}<th class="r">Yhteensä</th></tr></thead>
  <tbody>{"".join(rows)}</tbody>
</table>
<table class="sum"><tbody>{"".join(sum_rows)}</tbody></table>
{vat_note}
<section class="terms"><h2>Ehdot</h2>{"".join(terms)}</section>
<section class="sign">
  <div class="box">Hyväksyn tarjouksen<br>Paikka ja aika</div>
  <div class="box">Allekirjoitus ja nimenselvennys</div>
</section>
</body></html>
"""


class PdfUnavailable(RuntimeError):
    """No Chrome/Chromium found: the HTML file can still be printed to PDF from any browser."""


_MACOS_APPS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)


def find_chrome() -> str | None:
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        path = shutil.which(name)
        if path:
            return path
    for app in _MACOS_APPS:  # on macOS Chrome is an app, not a command on PATH
        if Path(app).is_file():
            return app
    return None


def html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    chrome = find_chrome()
    if chrome is None:
        raise PdfUnavailable("Chrome/Chromium ei löytynyt; avaa HTML-tiedosto selaimessa ja tulosta PDF:ksi.")
    subprocess.run(
        [
            chrome,
            "--headless",
            "--no-sandbox",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.resolve().as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
