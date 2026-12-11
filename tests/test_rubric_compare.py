"""Tests for tools/rubric_compare.py with made-up runs: no LLM calls, no files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import rubric_compare as rc


def sample(points: float, level: str) -> dict[str, Any]:
    return {
        "score": {"d1_foothold": 2, "d3_exact_wording": 1, "g1_recognition": 5, "level": level},
        "computed": {"points": points, "built": 1, "far": 0, "level": level, "gates_failed": []},
    }


def run(results: dict[str, list[dict[str, Any]]], named: list[str] | None = None) -> dict[str, Any]:
    return {"results": [{"prompt": p, "samples": s} for p, s in results.items()],
            "named_in_rubric": named or []}


def test_truncated_feats_use_only_the_first_samples() -> None:
    r = run({"Kite": [sample(1, "easy"), sample(3, "medium"), sample(5, "hard")]})
    assert rc.truncated_feats(r, 1)["Kite"]["points"] == 1
    assert rc.truncated_feats(r, 1)["Kite"]["level"] == 1.0  # easy
    assert rc.truncated_feats(r, None)["Kite"]["points"] == 3
    assert rc.truncated_feats(r, None)["Kite"]["level"] == 2.0  # the median, medium


def test_shared_items_are_scored_by_every_version_and_named_by_none() -> None:
    a = run({"Kite": [sample(1, "easy")], "Lamp": [sample(2, "medium")], "Moth": [sample(3, "medium")]},
            named=["Lamp"])
    b = run({"Kite": [sample(1, "easy")], "Lamp": [sample(2, "medium")]})
    feats = [rc.truncated_feats(r, None) for r in (a, b)]
    assert rc.shared([a, b], feats, lambda p: True) == (["Kite"], 1)


def test_identical_versions_differ_by_exactly_zero() -> None:
    xs = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    ys: list[float | None] = [1.0, 3.0, 2.0, 5.0, 4.0, 7.0, 6.0, 8.0]
    idx = rc.draws(len(xs), boot=200)
    res = rc.bootstrap([rc.rho_stat(xs, ys), rc.rho_stat(xs, ys)], len(xs), idx)
    assert res[0][0] == res[1][0] and res[0][2] is None
    assert res[1][2] == (0.0, 0.0)
    assert rc.verdict(res[1][2]) == "no clear difference"


def test_section_compares_versions_without_naming_its_items() -> None:
    items = [f"Item{i}" for i in range(12)]
    better = {p: {m: float(i) for m in rc.MEASURES} for i, p in enumerate(items)}
    worse = {p: {m: float((i * 7) % 12) for m in rc.MEASURES} for i, p in enumerate(items)}
    s = rc.Section("IneG sample", [better, worse], items,
                   [("step ratio", {p: float(i) for i, p in enumerate(items)})],
                   {p: i > 8 for i, p in enumerate(items)},
                   {p: 2.0 for p in items}, "the designers' band", 0, "given up at least once")
    text = "\n".join(rc.section_markdown(s, ["a", "b"], boot=300))
    assert "12 prompts, 3 given up at least once" in text
    assert "| ρ step ratio | +1.00" in text and "b − a" in text
    assert "AUC given up at least once" in text and "Level bias" in text
    assert not any(p in text for p in items)  # IneG reports must never name a target


def test_versions_are_named_from_the_file(tmp_path: Path) -> None:
    f = tmp_path / "versions.csv"
    f.write_text("rev,label,name,description\nabc1234,a,old way,The old way\n"
                 "def5678,b,new way,The new way\n", encoding="utf-8")
    listed = rc.load_versions(f)
    vs = rc.name_versions(["def5678aaaa", "abc1234bbbb", "0123456ccc"], listed)
    assert [v.head for v in vs] == ["b: new way", "a: old way", "0123456"]


def test_versions_file_rejects_a_repeated_label(tmp_path: Path) -> None:
    f = tmp_path / "versions.csv"
    f.write_text("rev,label,name,description\nabc1234,a,x,\ndef5678,a,y,\n", encoding="utf-8")
    with pytest.raises(ValueError):
        rc.load_versions(f)


def test_heads_name_columns_and_labels_name_differences() -> None:
    items = [f"Item{i}" for i in range(12)]
    f = {p: {m: float(i) for m in rc.MEASURES} for i, p in enumerate(items)}
    s = rc.Section("Tabletop", [f, f], items, [("outcome", {p: float(i) for i, p in enumerate(items)})],
                   {p: i > 8 for i, p in enumerate(items)}, {p: 2.0 for p in items}, "rating", 0)
    text = "\n".join(rc.section_markdown(s, ["c", "d"], boot=100, heads=["c: no examples", "d: rules"]))
    assert "| Outcome | c: no examples | d: rules | d − c |" in text
    assert "each version minus c: no examples" in text
