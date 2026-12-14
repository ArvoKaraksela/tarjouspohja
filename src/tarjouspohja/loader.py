"""JSON <-> Quote. Strict: unknown or malformed fields give a clear error, never a silent default."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from tarjouspohja.calc import parse_decimal
from tarjouspohja.models import Line, Party, Quote


class LoadError(ValueError):
    pass


def _party(data: dict[str, Any], where: str) -> Party:
    if not isinstance(data, dict) or "name" not in data:
        raise LoadError(f"{where}: needs at least a 'name'")
    allowed = {"name", "business_id", "contact", "email", "phone", "address"}
    extra = set(data) - allowed
    if extra:
        raise LoadError(f"{where}: unknown fields {sorted(extra)}")
    return Party(**{k: str(v) for k, v in data.items()})


def _number(value: Any, where: str) -> Decimal:
    try:
        return parse_decimal(str(value))
    except ValueError:
        raise LoadError(f"{where}: not a number: {value!r}") from None


def quote_from_dict(data: dict[str, Any]) -> Quote:
    try:
        lines = tuple(
            Line(
                description=str(item["description"]),
                quantity=_number(item["quantity"], f"lines[{i}].quantity"),
                unit=str(item.get("unit", "kpl")),
                unit_price=_number(item["unit_price"], f"lines[{i}].unit_price"),
                vat_rate=_number(item.get("vat_rate", "25.5"), f"lines[{i}].vat_rate"),
            )
            for i, item in enumerate(data["lines"], start=1)
        )
        return Quote(
            number=str(data["number"]),
            issue_date=date.fromisoformat(str(data["issue_date"])),
            valid_days=int(data.get("valid_days", 30)),
            supplier=_party(data["supplier"], "supplier"),
            customer=_party(data["customer"], "customer"),
            subject=str(data["subject"]),
            summary=str(data.get("summary", "")),
            lines=lines,
            vat_registered=bool(data.get("vat_registered", True)),
            payment_terms_days=int(data.get("payment_terms_days", 14)),
            delivery_note=str(data.get("delivery_note", "")),
            notes=str(data.get("notes", "")),
            iban=str(data.get("iban", "")),
        )
    except KeyError as exc:
        raise LoadError(f"missing required field: {exc.args[0]}") from None
    except (TypeError, ValueError) as exc:
        if isinstance(exc, LoadError):
            raise
        raise LoadError(str(exc)) from None


def load_quote(path: Path) -> Quote:
    return quote_from_dict(json.loads(path.read_text(encoding="utf-8")))


def load_supplier(path: Path) -> Party:
    """A saved supplier profile (your own company details), so you type them once."""
    return _party(json.loads(path.read_text(encoding="utf-8")), "supplier")
