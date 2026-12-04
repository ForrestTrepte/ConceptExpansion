"""Tests for tools/overlap.py."""

from __future__ import annotations

from pathlib import Path

import overlap
import pytest
from cards import Prompt


def prompt(line: int, text: str, notes: str = "", card: int | None = 1) -> Prompt:
    return Prompt(line, card, "red", text, "x", "original", "x", "approved", notes)


def test_key_words_stem_plurals_and_drop_stop_words() -> None:
    assert overlap.key_words("When pigs fly") == {"pig", "fly"}
    assert overlap.key_words("Time flies") == {"time", "fly"}
    assert overlap.key_words("Bull in a china shop") == {"bull", "china", "shop"}


def test_shared_words_include_compounds() -> None:
    assert overlap.shared_words("Time flies", "When pigs fly") == ["fly"]
    assert overlap.shared_words("Bat", "Batman") == ["bat < batman"]
    assert overlap.shared_words("Igloo", "Robot") == []


def test_note_codes_read_clue_and_hard_fields() -> None:
    labels = overlap.label_codes()
    notes = ("Clue: Expression + Fauna (pig) + Flying x2 + !Zero; Hard: pig = Fauna + Pink + Nose;"
             " Neighbors: Pigs in a blanket → Food")
    assert overlap.note_codes(notes, labels) == {"B8", "A4", "B11", "E11", "Pink", "D13"}
    assert overlap.note_codes("Clue: Night/Space + Drawing-Cartoon + Ground transportation", labels) == {
        "E2", "B6", "A12"}


def test_flags_within_round_and_against_earlier(tmp_path: Path) -> None:
    (tmp_path / "2026-01-01-tabletop.md").write_text(
        "### Card 1, #4: Snow day\n- Clue-giver: human · Guessed: yes\n- Clues:\n"
        "  ```\n  ?g A10\n  + E1\n  + C1\n  ```\n")
    prompts = [
        prompt(2, "Snow day", "Clue: Date + Cold + Child + School"),
        prompt(3, "Snowball", "Clue: Game + Cold + Sphere"),
        prompt(4, "Sled", "Clue: Child + Cold + Date + Game"),
        prompt(5, "Hammer", "Clue: Tool + Metal", card=2),
        prompt(6, "Hammock", "Clue: Fabric + Tree", card=2),
        prompt(7, "Day off", "Clue: Work + Zero", card=2),
        prompt(8, "Field day", "Clue: Child + Cold + Date + School", card=2),
        prompt(9, "Ice age", "Clue: Cold + Past", card=3),
    ] + [prompt(10 + i, f"Filler {i}", f"Clue: {c}", card=4)
         for i, c in enumerate(["Food", "Water", "Fire", "Wood", "Music", "Hand"])]

    def pairs(found: list[overlap.Flag]) -> dict[tuple[str, str], overlap.Flag]:
        return {(f.a.prompt, f.b.prompt): f for f in found}

    within = pairs(overlap.flags(prompts, {1}, logs_dir=tmp_path, reviewed={}))
    assert within[("Snow day", "Snowball")].words == ("snow < snowball",)
    route = within[("Snow day", "Sled")]  # A10, E1, C1 shared, from the notes and the log
    assert route.words == () and route.route_flagged and route.shared_icons == ("A10", "C1", "E1")
    assert all(f.within_round for f in within.values()) and ("Hammer", "Hammock") not in within

    found = overlap.flags(prompts, {1}, {2}, logs_dir=tmp_path, reviewed={})
    against = pairs(found)
    assert against[("Snow day", "Day off")].words == ("day",)  # exact word counts across rounds
    assert not against[("Snow day", "Field day")].within_round
    assert ("Snowball", "Hammer") not in against and ("Snow day", "Ice age") not in against
    assert found[0].within_round  # pairs within the round come first
    reviewed = {overlap.pair_key("Snowball", "Snow day"): "ok"}
    assert ("Snow day", "Snowball") not in pairs(overlap.flags(prompts, {1}, logs_dir=tmp_path, reviewed=reviewed))


def test_compound_words_only_within_round() -> None:
    assert overlap.shared_words("Bat", "Batman", compounds=False) == []
    assert overlap.shared_words("Time flies", "When pigs fly", compounds=False) == ["fly"]


def test_conflicts_on_cards_and_reviewed_file(tmp_path: Path) -> None:
    path = tmp_path / "reviewed.csv"
    path.write_text("prompt_a,prompt_b,decision,date,note\nSnow day,Sled,conflict,2026-01-01,\n")
    reviewed = overlap.load_reviewed(path)
    both = [prompt(2, "Snow day"), prompt(3, "Sled", card=2)]
    assert len(overlap.conflicts_on_cards(both, reviewed)) == 1
    assert overlap.conflicts_on_cards([both[0], prompt(3, "Sled", card=None)], reviewed) == []
    path.write_text("prompt_a,prompt_b,decision,date,note\nSnow day,Sled,maybe,2026-01-01,\n")
    with pytest.raises(ValueError, match="decision must be one of"):
        overlap.load_reviewed(path)
