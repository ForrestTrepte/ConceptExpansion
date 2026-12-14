"""Tests for tools/sim_ineg.py on invented games with our own prompts (never IneG rounds)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import sim_ineg
from outcomes import TargetEffort


def turn(lines: list[str], guesses: list[str], correct: str = "") -> dict[str, Any]:
    return {"lines": lines, "guesses": guesses, "correct_guess": correct}


def game(prompt: str, outcome: str, turns: list[dict[str, Any]], confidence: int | None = 4,
         solved_at: int | None = None, cost: float = 0.01) -> dict[str, Any]:
    return {"prompt": prompt, "outcome": outcome, "turns": turns, "confidence": confidence,
            "solved_at": solved_at, "invalid": [],
            "usage": {"cost_usd": cost, "by_role": {"clue-giver": {"calls": 2, "cost_usd": cost}}}}


def test_game_values_count_until_the_correct_guess() -> None:
    g = game("Pizza", "solved", [
        turn(["?g A14", "+ C4", "-g all"], ["Cake", "Pie", "Bread"]),
        turn(["?g A14 [again]", "!r B2"], ["Tart", "Pizza", "Pasta"], "Pizza"),
    ], solved_at=2)
    v = sim_ineg.game_values(g)
    # 3 guesses at step 1, then the correct one is second at step 2; the removal isn't a marker.
    assert v == {"steps": 2.0, "markers": 4.0, "guesses": 5.0, "markers + guesses": 9.0}
    assert sim_ineg.game_values(game("Pizza", "gave_up", [turn(["?g A14"], ["Cake"])])) == dict.fromkeys(sim_ineg.RANKED)


def test_unsolved_games_rank_below_every_solved_one() -> None:
    quick = game("Lego", "solved", [turn(["?g A1"], ["Lego"], "Lego")], confidence=5, solved_at=1)
    slow = game("Drone", "solved", [turn(["?g A1"] * 9, ["a", "b", "c"]), turn(["+ B1"], ["Drone"], "Drone")],
                confidence=3, solved_at=2)
    failed = game("Sloth", "out_of_rounds", [turn(["?g A1"], ["x"])], confidence=2)
    broken = game("Pizza", "error", [], confidence=None)
    scores = sim_ineg.target_scores([quick, slow, failed, broken])
    assert set(scores) == {"Lego", "Drone", "Sloth"}  # errors left out
    assert [scores[p]["markers + guesses"] for p in ("Lego", "Drone", "Sloth")] == [1.0, 2.0, 3.0]
    assert scores["Sloth"]["unsolved"] == 1.0 and scores["Lego"]["low confidence"] == 0.0


def effort(prompt: str, ratio: float) -> TargetEffort:
    t = TargetEffort(prompt, "Red")
    t.guess_ratios = t.step_ratios = t.clue_ratios = t.effort_ratios = [ratio]
    return t


PROMPTS = ["Pizza", "Lego", "Drone", "Sloth", "Lighthouse", "Snail"]


def fake_run(spec_id: str = "screen-a") -> dict[str, Any]:
    games = []
    for i, p in enumerate(PROMPTS):  # later prompts take more steps
        turns = [turn(["?g A1", "+ B1"], ["x", "y", "z"]) for _ in range(i)]
        turns.append(turn(["+ C1"], [p], p))
        games.append(game(p, "solved", turns, confidence=5 - i % 5, solved_at=i + 1))
    spec = {"id": spec_id, "prompt_set": "ineg-trial", "clue_giver": {"model": "m", "effort": "high"},
            "guesser": {"model": "g"}}
    return {"spec": spec, "games": games}


def test_people_section() -> None:
    targets = {p: effort(p, float(i)) for i, p in enumerate(PROMPTS)}
    points = {p: float(len(PROMPTS) - i) for i, p in enumerate(PROMPTS)}  # points backwards
    lines = sim_ineg.people_section(fake_run(), targets, points)
    md = "\n".join(lines)
    assert "6 targets" in md
    assert any(line.startswith("| markers + guesses | +1.00") for line in lines)
    assert any(line.startswith("| rubric points | -1.00") for line in lines)
    assert "**Combined with points**" in md
    # markers follow people exactly; points run backwards, so combining them gains.
    assert "**Official test:** markers combined with points, against markers + guesses ratio" in md


def test_official_verdicts() -> None:
    assert sim_ineg.official_ineg_verdict(0.12, (0.01, 0.21)) == "pass"
    assert sim_ineg.official_ineg_verdict(0.06, (-0.04, 0.16)) == "promising"
    assert sim_ineg.official_ineg_verdict(0.03, (-0.07, 0.13)) == "fail"
    assert sim_ineg.official_tabletop_verdict(0.0, (-0.1, 0.1)) == "pass"
    assert sim_ineg.official_tabletop_verdict(-0.02, None) == "fail"
    assert sim_ineg.official_ineg_verdict(None, None) == "no result"


def test_tabletop_section() -> None:
    run = fake_run()
    run["spec"] = {"id": "tabletop-a", "against_tabletop": True}
    items = {p: {"effort": float(i), **({"difficulty": float(i)} if i % 2 else {})}
             for i, p in enumerate(PROMPTS)}
    points = {p: 1.0 + i for i, p in enumerate(PROMPTS)}
    lines = sim_ineg.tabletop_section(run, items, points)
    md = "\n".join(lines)
    assert lines[0] == "## Against tabletop play"
    assert "against outcome" in md and "6 prompts" in md
    assert any(line.startswith("| markers | +1.00") for line in lines)
    # the difficulty rating column uses only the 3 prompts with a rating
    assert "| outcome | difficulty rating |" in md


def test_report(tmp_path: Path) -> None:
    (tmp_path / "screen-a.json").write_text(json.dumps(fake_run()))
    (tmp_path / "other.json").write_text(json.dumps(fake_run("other")))
    targets = {p: effort(p, float(i)) for i, p in enumerate(PROMPTS)}
    md, svg = sim_ineg.report("screen", tmp_path, targets, {p: 1.0 for p in PROMPTS})
    row = next(line for line in md.splitlines() if line.startswith("| screen-a"))
    assert "| m (high) | g | 6 | 100% | 17% | 3.5 | 0% | 0 | 0 | 0 | 0.0100 | 0.0050 | +1.00" in row
    assert row.endswith("| – | – | – (no result) |")  # one trial: no agreement; constant points
    assert "other" not in md
    assert "](screen-rho-cost.svg)" in md
    assert "6 targets, 1 trial. 95% intervals" in svg
    assert not any(p in svg for p in PROMPTS)  # aggregates only


def test_scatter_svg() -> None:
    def stats(cg: str, g: str, cost: float, rho: float | None) -> dict[str, Any]:
        return {"clue_giver": {"model": cg}, "guesser": {"model": g}, "cost_per_game": cost,
                "rho": rho, "ci": None if rho is None else (rho - 0.4, rho + 0.4)}

    svg = sim_ineg.scatter_svg([
        stats("claude-opus-5-5", "claude-haiku-5-5", 0.07, 0.10),
        stats("deepseek/deepseek-v4-flash", "deepseek/deepseek-v4-flash", 0.014, 0.45),
        stats("openai/gpt-6.1-terra", "claude-haiku-5-5", 0.021, 0.46),
        stats("vendor/new-model", "claude-haiku-5-5", 0.02, None),  # no ρ: left out
    ], "Test & plot")
    assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    assert "Test &amp; plot" in svg
    assert "Haiku guesser" in svg and "DeepSeek V4 Flash guesser" in svg
    assert svg.count("<title>") == 3
    assert "Opus + Haiku: ρ +0.10, $0.070 per game" in svg
    assert ">Terra</text>" in svg and "new-model" not in svg
    assert "95% intervals are about ±0.4" in svg
    assert "$0.01<" in svg and "$0.10<" in svg
    linear = sim_ineg.scatter_svg([stats("claude-opus-5-5", "claude-haiku-5-5", 0.07, 0.10),
                                   stats("openai/gpt-6.1-terra", "claude-haiku-5-5", 0.021, 0.46)],
                                  "Linear", log_cost=False)
    assert ">$0.00<" in linear and ">$0.07<" in linear and "log scale" not in linear


def test_trial_agreement() -> None:
    one, two = fake_run(), fake_run()
    for g in two["games"]:
        g["trial"] = 2
    games = one["games"] + two["games"]
    targets = {p: effort(p, float(i)) for i, p in enumerate(PROMPTS)}
    rhos, agreement = sim_ineg.trial_agreement(games, targets)
    assert rhos == [1.0, 1.0] and agreement == 1.0  # identical trials agree fully
    assert sim_ineg.trial_agreement(one["games"], targets) == ([], None)
