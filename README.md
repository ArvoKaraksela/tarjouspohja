# tarjouspohja

Asks for the details and builds a clean Finnish quotation (*tarjous*) as HTML and PDF.
The point is not the layout: it is that the numbers are right and the input is checked before anything is produced.

Example output: [`examples/esimerkki.pdf`](examples/esimerkki.pdf) (all data is fictional).

## How it was made

Built with Claude Code as a small work sample. I decided what a basic quotation needs and what must be validated, reviewed the output, and kept the scope small enough to read end to end. My own Python is at a basic level.

## Use

```
pip install -e ".[dev]"

python -m tarjouspohja                               # answer the questions
python -m tarjouspohja --supplier examples/yritys.json   # skip your own company details
python -m tarjouspohja --from-json examples/esimerkki.json   # no questions, read a file
```

Output goes to `out/` as `tarjous-<number>.html` and, if Chrome/Chromium is installed, `.pdf`. Without Chrome, open the HTML in any browser and print to PDF.

## What it checks

- **Money:** `Decimal` everywhere, half-up rounding to cents. VAT is calculated once per rate on the summed net amounts, the usual way on Finnish invoices, not per row. Input like `1 234,50` and `25,5 %` is accepted.
- **VAT rates:** 0, 10, 13.5 and 25.5 %. The list lives in one place (`validate.py`); 13.5 % replaced 14 % on 1 January 2026; check vero.fi when rates change. A seller who is not VAT-registered gets a quotation without VAT lines and with a note saying so.
- **Y-tunnus:** the checksum is verified, not just the format.
- **All problems at once:** missing names, bad e-mail, invalid dates or rates, no lines. The user sees the whole list in Finnish and nothing is written until it is fixed.
- **Safe output:** all user text is HTML-escaped.

## Tests

```
pytest
mypy
```

38 tests: rounding and VAT grouping, input parsing, the Y-tunnus checksum against real and generated numbers, validation, HTML contents and escaping, the interview with scripted answers, and the JSON loader.

## Limits

- One currency (EUR), Finnish output only.
- It does not number quotations for you across runs; the number is asked for (default `<year>-001`).
- It is not accounting software: no invoices, no customer database.
