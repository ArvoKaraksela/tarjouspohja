from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from tarjouspohja.cli import main
from tarjouspohja.loader import LoadError, quote_from_dict

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "esimerkki.json"


def scripted(answers: list[str]) -> Callable[[str, str], str]:
    it = iter(answers)

    def ask(question: str, default: str) -> str:
        return next(it)

    return ask


def test_example_json_builds_html(tmp_path: Path) -> None:
    code = main(["--from-json", str(EXAMPLE), "--out", str(tmp_path), "--no-pdf"])
    assert code == 0
    html = (tmp_path / "tarjous-2026-001.html").read_text(encoding="utf-8")
    assert "Mallikas Oy" in html and "Myyntimateriaalin suunnittelu" in html


def test_interview_produces_a_quote(tmp_path: Path) -> None:
    answers = [
        # supplier
        "Esimerkki Tmi", "1618033-3", "Erkki", "e@x.fi", "040 1", "Katu 1",
        "k",  # vat registered
        # customer
        "Mallikas Oy", "1414213-0", "Maija", "m@x.fi", "Malli 2",
        "Verkkosivut", "",  # subject, summary
        "Etusivu", "1", "kpl", "1 000,00", "25,5",  # line 1
        "",  # end of lines
        "", "", "", "", "", "", "",  # number, valid, payment, delivery, notes, iban (defaults)
    ]
    code = main(["--out", str(tmp_path), "--no-pdf"], ask=scripted(answers), today=date(2026, 12, 15))
    assert code == 0
    html = (tmp_path / "tarjous-2026-001.html").read_text(encoding="utf-8")
    assert "1 255,00 €" in html  # 1000 + 25.5 %


def test_invalid_quote_writes_nothing_and_returns_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["customer"]["business_id"] = "1234567-8"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "out"
    assert main(["--from-json", str(bad), "--out", str(out), "--no-pdf"]) == 2
    assert "Y-tunnus" in capsys.readouterr().err
    assert not out.exists()


def test_loader_reports_missing_and_unknown_fields() -> None:
    with pytest.raises(LoadError, match="missing required field"):
        quote_from_dict({"number": "1"})
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["supplier"]["colour"] = "blue"
    with pytest.raises(LoadError, match="unknown fields"):
        quote_from_dict(data)
