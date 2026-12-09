"""Tests for tools/cards.py: rubric examples and the rubric-name check."""

from __future__ import annotations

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
