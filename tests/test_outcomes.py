"""Tests for tools/outcomes.py: outcome tables from playtest logs, no LLM calls."""

from __future__ import annotations

from pathlib import Path

import outcomes
from playtest_logs import parse_log

TABLETOP = """# Test

### Card 2, #5: Drone
- Clue-giver: human · Guessed: yes · Verdict: keep
- Players: clue-giver B; guessers Forrest
- Time: 2 min
- Difficulty: medium
- Interest: high
- Clues:
  ```
  ?g A1
  + B2
  !r C3
  ```

### Card 2, #8: Taco
- Clue-giver: human · Guessed: skipped · Verdict: drop
"""

PLAY = """# Test

### Pool: Sloth
- Clue-giver: Claude (claude-opus-5-5, effort high) · Guessed: no · Verdict: unclear
- Clues:
  ```
  ?g A4
  + D3

  + D3
  ```
"""

# An invented round on one of our own prompts, in the converted IneG log format (never
# copy rounds or base-game prompts from the dataset into committed files), plus the
# rulebook's Bee example.
INEG = """# IneG test

### IneG card 1, Red: Food truck
- Clue-giver: human · Guessed: yes (step 3)
- Clues:
  ```
  ?g C5
  > Car

  -g all
  ?g A14
  > Picnic, Trucker (Yes)

  + C5
  > Diner, Food truck (Correct)
  ```

### IneG card 2, Blue: Bee
- Clue-giver: human · Guessed: yes (step 1)
- Clues:
  ```
  ?g A4
  > Bee (Correct)
  ```
"""


def test_our_outcomes_one_row_per_game(tmp_path: Path) -> None:
    (tmp_path / "2026-01-01-tabletop.md").write_text(TABLETOP)
    (tmp_path / "2026-01-02-claude-clues.md").write_text(PLAY)
    csv = tmp_path / "prompts.csv"
    csv.write_text("card,difficulty,prompt,category,source,license,status,notes\n"
                   ",black,Sloth,animal,original,x,draft,\n")
    rows = outcomes.our_outcomes(tmp_path, csv)
    drone, taco, sloth = rows
    # Tabletop steps are counted at each change of group.
    assert (drone.band, drone.result, drone.steps, drone.time, drone.difficulty) == (
        "Red", "solved", 2, "2 min", "medium")
    assert drone.effort == "solved"
    assert (taco.band, taco.effort, taco.steps) == ("Black", "skipped", None)
    assert (sloth.kind, sloth.band, sloth.steps, sloth.effort) == ("claude-clues", "Black", 2, "failed")
    md = outcomes.outcomes_markdown(rows)
    assert "## Tabletop games (2: 1 solved, 1 skipped)" in md
    assert "| Drone | Red | solved | 2 | 2 min | medium | high |" in md


def test_ineg_effort_per_round_and_target(tmp_path: Path) -> None:
    log = tmp_path / "ineg-1.md"
    log.write_text(INEG)
    games = parse_log(log)
    truck = outcomes.round_effort(games[0])
    assert (truck.found, truck.steps, truck.guesses) == (True, 3, 5)
    assert truck.clues == 3 and truck.restarts == 2  # ?g again, and a group cleared
    assert truck.yes == 1 and truck.near == 1  # Trucker: truck ~ trucker
    assert truck.main_concepts == ("C5", "A14") and truck.first_step == ("C5",)
    assert truck.wrong == ("Car", "Picnic", "Trucker", "Diner")
    targets = outcomes.ineg_effort(games)
    # The game's median guesses is (5 + 1) / 2 = 3.
    assert targets["Food truck"].guess_ratios == [5 / 3]
    assert targets["Bee"].row()["guess_ratio"] == "0.33"
    bee = outcomes.round_effort(games[1])
    # Markers and markers + guesses, each against the game's median.
    med_c = max((truck.clues + bee.clues) / 2, 1)
    med_e = max((truck.clues + truck.guesses + bee.clues + bee.guesses) / 2, 1)
    assert targets["Food truck"].clue_ratios == [truck.clues / med_c]
    assert targets["Food truck"].effort_ratios == [(truck.clues + truck.guesses) / med_e]
    assert set(targets["Bee"].row()) >= {"clue_ratio", "effort_ratio"}
    outcomes.write_ineg_effort(targets, tmp_path / "out")
    assert "| Red | 1 | 1 |" in (tmp_path / "out" / "effort.md").read_text()
