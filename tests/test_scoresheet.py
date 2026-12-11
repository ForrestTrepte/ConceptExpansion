"""Tests for tools/scoresheet.py."""

from __future__ import annotations

from pathlib import Path

import pytest
import scoresheet
from cards import COLUMNS

# A made-up card, so the tests don't depend on the live deck.
WORDS = ["Kite", "Lamp", "Moth", "Quilt", "Raft", "Sled", "Tuba", "Vase", "Wand"]


@pytest.fixture
def data(tmp_path: Path) -> Path:
    path = tmp_path / "prompts.csv"
    rows = [",".join(COLUMNS)] + [f"1,{band},{w},object,original,CC-BY-NC-SA-4.0,approved,"
                                  for band, w in zip(["blue"] * 3 + ["red"] * 3 + ["black"] * 3, WORDS)]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_rows_list_prompts_by_number_and_band(data: Path) -> None:
    rows = scoresheet.rows_for([1], data)
    assert [(c, n) for c, n, _ in rows] == [(1, i) for i in range(1, 10)]
    assert [b for _, _, b in rows] == ["blue"] * 3 + ["red"] * 3 + ["black"] * 3


def test_pdf_has_no_prompt_text(tmp_path: Path, data: Path) -> None:
    from pypdf import PdfReader

    out = tmp_path / "sheet.pdf"
    assert scoresheet.main(["1", "--out", str(out), "--data", str(data)]) == 0
    text = "".join(page.extract_text() for page in PdfReader(out).pages)
    assert "1 #9" in text and "solved" in text
    assert not any(w in text for w in WORDS)


def test_unknown_card(data: Path) -> None:
    with pytest.raises(ValueError, match="no such cards"):
        scoresheet.rows_for([999], data)
