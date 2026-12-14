"""Validation. Returns ALL problems at once, in Finnish, so the user fixes them in one go."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from tarjouspohja.models import Party, Quote

# Finnish VAT rates. Kept in one place on purpose: check vero.fi when rates change.
ALLOWED_VAT_RATES: frozenset[Decimal] = frozenset(
    {Decimal(0), Decimal(10), Decimal("13.5"), Decimal("25.5")}
)

_BUSINESS_ID = re.compile(r"^(\d{7})-(\d)$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_WEIGHTS = (7, 9, 10, 5, 8, 4, 2)


def is_valid_business_id(value: str) -> bool:
    """Checksum of a Finnish Y-tunnus ('0116510-6'). Weights 7,9,10,5,8,4,2 and mod 11."""
    match = _BUSINESS_ID.match(value.strip())
    if not match:
        return False
    digits, check = match.group(1), int(match.group(2))
    remainder = sum(int(d) * w for d, w in zip(digits, _WEIGHTS, strict=True)) % 11
    if remainder == 1:
        return False  # no valid check digit exists for this number
    expected = 0 if remainder == 0 else 11 - remainder
    return check == expected


@dataclass(frozen=True)
class Problem:
    field: str
    message: str


def _check_party(role: str, party: Party, *, name_required: bool = True) -> list[Problem]:
    problems: list[Problem] = []
    if name_required and not party.name.strip():
        problems.append(Problem(f"{role}.name", f"{role}: nimi puuttuu"))
    if party.business_id and not is_valid_business_id(party.business_id):
        problems.append(
            Problem(f"{role}.business_id", f"{role}: Y-tunnus '{party.business_id}' ei ole kelvollinen")
        )
    if party.email and not _EMAIL.match(party.email.strip()):
        problems.append(Problem(f"{role}.email", f"{role}: sähköpostiosoite '{party.email}' ei kelpaa"))
    return problems


def validate_quote(quote: Quote) -> list[Problem]:
    problems: list[Problem] = []
    if not quote.number.strip():
        problems.append(Problem("number", "Tarjousnumero puuttuu"))
    if not quote.subject.strip():
        problems.append(Problem("subject", "Tarjouksen otsikko puuttuu"))
    if not 1 <= quote.valid_days <= 365:
        problems.append(Problem("valid_days", "Voimassaoloajan pitää olla 1–365 päivää"))
    if not 0 <= quote.payment_terms_days <= 90:
        problems.append(Problem("payment_terms_days", "Maksuehdon pitää olla 0–90 päivää"))
    problems += _check_party("Tarjoaja", quote.supplier)
    problems += _check_party("Asiakas", quote.customer)
    if quote.vat_registered and not quote.supplier.business_id:
        problems.append(Problem("Tarjoaja.business_id", "Tarjoaja: Y-tunnus puuttuu (tarvitaan alv-tarjouksessa)"))
    if not quote.lines:
        problems.append(Problem("lines", "Tarjouksella pitää olla vähintään yksi rivi"))
    for i, line in enumerate(quote.lines, start=1):
        if not line.description.strip():
            problems.append(Problem(f"lines[{i}]", f"Rivi {i}: kuvaus puuttuu"))
        if line.quantity <= 0:
            problems.append(Problem(f"lines[{i}]", f"Rivi {i}: määrän pitää olla suurempi kuin 0"))
        if line.unit_price < 0:
            problems.append(Problem(f"lines[{i}]", f"Rivi {i}: hinta ei voi olla negatiivinen"))
        if line.vat_rate not in ALLOWED_VAT_RATES:
            allowed = ", ".join(str(r) for r in sorted(ALLOWED_VAT_RATES))
            problems.append(Problem(f"lines[{i}]", f"Rivi {i}: alv-kanta {line.vat_rate} % ei kelpaa ({allowed})"))
    return problems
