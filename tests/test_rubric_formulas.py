"""Tests for tools/rubric_formulas.py with made-up samples: no LLM calls, no files."""

from __future__ import annotations

from typing import Any

import rubric_formulas as rf
from outcomes import LEVELS
from rubric import CUTS, compute, summarize


def score(d1: int, parts: list[str], d3: int = 0, open_neighbors: int = 0,
          gives_away: bool = False) -> dict[str, Any]:
    s = {
        "g1_recognition": 5, "g2_durable": True, "g3_family_friendly": True, "g6_pictured": False,
        "one_icon_gives_away": gives_away, "d1_foothold": d1,
        "d2_parts": [{"rating": r} for r in parts], "d3_exact_wording": d3,
        "d4_neighbors": [{"separating_icons": []}] * open_neighbors
        + [{"separating_icons": ["A1"]}],
        "q1_routes": 1, "q2_aha_neighbor": False, "q3_picture_play": False, "q4_new_angle": False,
        "level": "medium",
    }
    return {"score": s, "computed": compute(s, "Kite")}


def by_key(key: str) -> rf.Formula:
    return next(f for f in rf.FORMULAS if f.key == key)


def test_the_current_formula_at_the_current_cuts_gives_the_stored_level() -> None:
    cases = [
        [score(3, ["direct"])],
        [score(2, ["built"], d3=1), score(1, ["built", "built"], open_neighbors=1)],
        [score(2, ["far"]), score(0, ["direct"]), score(3, ["none"])],
        [score(3, ["direct"], gives_away=True), score(2, ["built"], d3=1, open_neighbors=2)],
    ]
    now = by_key("now")
    for samples in cases:
        expected = LEVELS.index(summarize("Kite", samples)["level"])
        assert rf.prompt_level(now, samples, CUTS) == expected
        assert round(rf.prompt_points(now, samples), 2) == summarize("Kite", samples)["points"]


def test_the_candidates_drop_exact_wording_and_neighbors() -> None:
    s = score(1, ["built", "far"], d3=1, open_neighbors=2)
    assert [f.points(s) for f in rf.FORMULAS] == [2 + 1 + 3 + 1 + 2, 2 + 1 + 3, 2 + 1]


def dataset(name: str, points_truth: list[tuple[int, float]], outcome: str = "outcome",
            **kw: Any) -> rf.Dataset:
    """Items whose single sample has `points` built parts at foothold 3, with a truth."""
    samples = {f"{name}{i}": [score(3, ["built"] * p)] for i, (p, _) in enumerate(points_truth)}
    truth = {f"{name}{i}": t for i, (_, t) in enumerate(points_truth)}
    return rf.Dataset(name, samples, [(outcome, {p: float(i) for i, p in enumerate(samples)})],
                      {p: False for p in samples}, "unsolved", truth, "truth", **kw)


def test_fit_finds_cuts_that_match_the_truth_and_breaks_ties_toward_the_current_ones() -> None:
    # Truth: 0–2 points easy (1), 3 medium (2), 4–5 hard (3): the cuts are (3, 4).
    pts = [(0, 1.0), (1, 1.0), (2, 1.0), (3, 2.0), (4, 3.0), (5, 3.0)]
    tabletop, ineg = dataset("T", pts), dataset("I", pts)
    f = by_key("F2")
    assert rf.fit(f, tabletop, [ineg]) == (3, 4)
    assert rf.mae(f, tabletop, (3, 4)) == 0
    # With no evidence either way, the current cuts win the tie.
    flat = dataset("F", [(0, 1.0)])
    assert rf.fit(f, flat, [flat]) == CUTS


def test_fit_cuts_reports_held_out_error_and_the_pass_mark() -> None:
    pts = [(0, 1.0), (1, 1.0), (2, 1.0), (3, 2.0), (4, 3.0), (5, 3.0)] * 2
    r = rf.fit_cuts(by_key("F2"), dataset("T", pts), dataset("S", pts), dataset("C", pts))
    assert r.fitted == r.final == (3, 4)
    assert r.held == 0 and r.now > 0 and r.passes
    assert r.loo_agree == len(pts)


def test_ineg_sections_never_name_a_target() -> None:
    pts = [(i % 5, float(1 + i % 3)) for i in range(15)]

    def ineg() -> rf.Dataset:
        d = dataset("Target", pts, "step ratio", mean_of_outcomes=True)
        d.outcomes.append(("guess ratio", {p: float(-i) for i, p in enumerate(d.samples)}))
        return d

    text = rf.report("0123456789", dataset("Tab", pts), ineg(), ineg(), boot=200)
    assert "ρ mean of the two" in text and "F1 − now" in text and "Pass mark" in text
    assert not any(f"Target{i}" in text for i in range(15))
