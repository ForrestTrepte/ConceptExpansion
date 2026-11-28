"""Tests for tools/ineg_logs.py: converting IneG/concept rounds into our log format.
The rounds here are made up; the dataset itself stays in private/."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from ineg_logs import Skip, clean_guess, convert_round, icon_codes, normalize
from playtest_logs import parse_log

CODES = icon_codes()


def clue(id: int, color: str, kind: str, sid: int | None) -> dict[str, Any]:
    return {"id": id, "mId": id, "mColor": color, "mType": kind, "x": "0", "y": "0", "sId": sid}


def step(clues: list[dict[str, Any]] = [], guesses: list[str] = [], **extra: Any) -> dict[str, Any]:
    return {
        "clues": clues,
        "moves": extra.get("moves", []),
        "deletes": extra.get("deletes", []),
        "clears": extra.get("clears", []),
        "guesses": [{"guess_id": i, "guess_raw": "", "guess_text": g} for i, g in enumerate(guesses)],
        "feedbacks": extra.get("feedbacks", []),
    }


def round_(steps: list[dict[str, Any]], found: bool = True) -> dict[str, Any]:
    return {
        "item_name": "The Bee",
        "metadata": {"difficulty": "hard", "card": 7, "found": found, "game_ID": "1"},
        "steps": {str(i): s for i, s in enumerate(steps)},
    }


def test_icon_table_is_complete() -> None:
    assert len(CODES) == 118 and len(set(CODES.values())) == 118
    assert (CODES["0"], CODES["28"], CODES["84"], CODES["85"], CODES["117"]) == ("A1", "A2", "G4", "H4", "Clear")


def test_convert_round(tmp_path: Path) -> None:
    row = round_(
        [
            step([clue(1, "1", "0", 6), clue(2, "1", "1", 21)], ["Bird", "Fly, maybe"],
                 feedbacks=[{"guess_id": 0, "feedback_code": 1, "feedback_label": "almost correct"}]),
            step([clue(3, "2", "0", 7), clue(4, "1", "1", 108)], ["Wasp"],
                 deletes=[{"id": "5", "removed_hint": clue(2, "1", "1", 21)}]),
            step([], ["Hornet"]),  # guesses with no new clues
            step([clue(6, "1", "0", 61)], ["bee"], moves=[{"mColor": "2", "sId": "61", "sId_label": ""}]),
        ]
    )
    entry, stats = convert_round(row, CODES)
    path = tmp_path / "ineg-1.md"
    path.write_text(entry, encoding="utf-8")
    (game,) = parse_log(path)
    assert (game.card, game.band, game.result, game.solved_step) == (7, "Red", "solved", 3)
    assert game.steps == (
        ("?g A4", "+ B11"),
        ("!r B4", "+g Yellow", "- B11"),
        ("-?g", "?g F3", "+r F3 [BGA move]"),
    )
    assert [[g.text for g in s] for s in game.guesses] == [["Bird", "Fly; maybe"], ["Wasp", "Hornet"], ["bee"]]
    assert game.guesses[0][0].mark == "Yes" and game.guesses[2][0].mark == "Correct"
    assert stats["moves written as cubes"] == 1


def test_repeated_move_is_dropped() -> None:
    row = round_([step([clue(1, "1", "0", 6)], ["x"], moves=[{"mColor": "1", "sId": "6", "sId_label": ""}])])
    entry, stats = convert_round(row, CODES)
    assert "BGA move" not in entry and stats["moves written as cubes"] == 0


@pytest.mark.parametrize(
    "steps",
    [
        [step([clue(1, "1", "0", None)])],  # pixel position only
        [step([clue(1, "2", "0", 6)])],  # no Main Concept pawn
    ],
)
def test_skipped_rounds(steps: list[dict[str, Any]]) -> None:
    with pytest.raises(Skip):
        convert_round(round_(steps), CODES)


def test_text_helpers() -> None:
    assert normalize("The Lion-King!") == normalize("lion king")
    assert clean_guess(" a,b  `c` ") == "a;b 'c'"
