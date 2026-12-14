"""Data types for a quotation. Immutable, money is always Decimal (never float)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Party:
    """A seller or a customer."""

    name: str
    business_id: str = ""  # Y-tunnus, e.g. "0116510-6"
    contact: str = ""
    email: str = ""
    phone: str = ""
    address: str = ""


@dataclass(frozen=True)
class Line:
    """One priced row. `unit_price` is the price WITHOUT VAT; `vat_rate` is a percentage."""

    description: str
    quantity: Decimal
    unit: str
    unit_price: Decimal
    vat_rate: Decimal


@dataclass(frozen=True)
class Quote:
    number: str
    issue_date: date
    valid_days: int
    supplier: Party
    customer: Party
    subject: str
    summary: str
    lines: tuple[Line, ...]
    vat_registered: bool = True
    payment_terms_days: int = 14
    delivery_note: str = ""
    notes: str = ""
    iban: str = ""
