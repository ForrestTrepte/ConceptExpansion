"""Tests for tools/cards.py: rubric examples, the rubric-name check, and G5."""

from __future__ import annotations

from pathlib import Path

import cards
from cards import Prompt


def prompt(line: int, text: str, status: str, card: int | None = None) -> Prompt:
    return Prompt(line, card, "red", text, "object", "original", "CC-BY-NC-SA-4.0", status, "")


def test_an_example_on_a_card_is_an_error() -> None:
    errors, _ = cards.check([prompt(2, "Mall", "example", card=30)])
    assert any("example prompts must not be assigned to a card" in e for e in errors)


def test_the_rubric_may_name_examples_and_unplayed_rejected_prompts_only() -> None:
    prompts = [
        prompt(2, "Mall", "example"),
        prompt(3, "Anchor", "rejected"),
        prompt(4, "Octopus", "rejected"),
        prompt(5, "Lamp", "draft"),
        prompt(6, "Kite", "approved", card=7),
    ]
    named = ["Mall", "Anchor", "Octopus", "Lamp", "Kite"]
    errors = cards.rubric_name_errors(prompts, named, played={"octopu"})
    assert [e.split(" is named")[0] for e in errors] == [
        "line 4 ('Octopus', played)",
        "line 5 ('Lamp', draft)",
        "line 6 ('Kite', approved, card 7)",
    ]


def test_an_example_must_never_be_played() -> None:
    errors = cards.rubric_name_errors([prompt(2, "Mall", "example")], [], played={"mall"})
    assert errors == ["line 2 ('Mall'): examples must never be played"]


# G5, on invented words: tests are committed, so they must never hold base-game prompts.
BASE = ["The Zorbel", "Quandle Trees", "Frimp nest", "Glorvax"]


def test_g5_key_ignores_case_accents_punctuation_articles_and_plurals() -> None:
    assert cards.g5_key("Zorbels") == cards.g5_key("the zorbel")
    assert cards.g5_key("Quändle-tree") == cards.g5_key("Quandle Trees")
    assert cards.g5_key("Puppies") == cards.g5_key("puppy")
    assert cards.g5_key("Glass") != cards.g5_key("Glas")  # "ss" isn't a plural


def test_g5_matches_are_errors_that_never_name_the_prompt() -> None:
    ps = [prompt(2, "Zorbels", "approved", card=4), prompt(3, "Quandle tree", "draft"),
          prompt(4, "Glorvax", "rejected"), prompt(5, "Wibble", "draft")]
    result = cards.g5(ps, BASE)
    assert [p.line for p in result.matches] == [2, 3]  # rejected prompts are skipped
    errors, _ = cards.g5_problems(result, {})
    assert errors[0].startswith("line 2 (card 4, red, approved): matches a base-game prompt")
    assert not any(w in e.lower() for e in errors for w in ("zorbel", "quandle"))


def test_g5_near_matches_are_flagged_until_reviewed() -> None:
    assert cards.g5_near("Nest frimp", "Frimp nest") == "same words in another order"
    assert cards.g5_near("Frimp nest egg", "Frimp nest") == "the same words plus one"
    assert cards.g5_near("Glorvaks", "Glorvax") == "similar spelling"
    assert cards.g5_near("Wibble", "Glorvax") is None
    assert cards.g5_near("Frimp", "Frimp nest") is None  # one word inside a longer prompt is fine
    ps = [prompt(2, "Nest frimp", "draft"), prompt(3, "Glorvaks", "draft"), prompt(4, "Frimp nest egg", "draft")]
    result = cards.g5(ps, BASE)
    reviewed = {("Nest frimp", "Frimp nest"): "duplicate", ("Glorvaks", "Glorvax"): "ok"}
    errors, warnings = cards.g5_problems(result, reviewed)
    assert errors == ["line 2 (pool, draft): reviewed as a duplicate of a base-game prompt (G5)"]
    assert warnings[0] == "line 4 (pool, draft): close to a base-game prompt (the same words plus one); review it (G5)"


def test_g5_report_names_both_sides() -> None:
    result = cards.g5([prompt(2, "Zorbel", "draft"), prompt(3, "Nest frimp", "draft")], BASE)
    text = cards.g5_report(result, {})
    assert "| 2 |  | red | draft | Zorbel |" in text and "| Nest frimp | Frimp nest |" in text


def test_g5_adds_unreviewed_near_matches_with_blank_verdicts(tmp_path: Path) -> None:
    f = tmp_path / "g5-reviewed.csv"
    result = cards.g5([prompt(2, "Nest frimp", "draft"), prompt(3, "Glorvaks", "draft")], BASE)
    assert cards.add_g5_rows(result, f) == 2
    assert cards.load_g5_reviewed(f) == {}  # blank verdicts aren't reviews
    f.write_text(f.read_text(encoding="utf-8").replace("Glorvaks,Glorvax,,", "Glorvaks,Glorvax,ok,"), encoding="utf-8")
    assert cards.load_g5_reviewed(f) == {("Glorvaks", "Glorvax"): "ok"}
    assert cards.add_g5_rows(result, f) == 0  # nothing new, and the verdict is kept
    assert cards.load_g5_reviewed(f) == {("Glorvaks", "Glorvax"): "ok"}
