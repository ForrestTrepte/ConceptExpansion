"""Tests for tools/rubric.py and tools/rubric_eval.py with scripted replies: no LLM
calls, no cache."""

from __future__ import annotations

import asyncio
import copy
from pathlib import Path
from typing import Any

import pytest
import rubric
import rubric_eval
from outcomes import OurOutcome
from rubric import Docs, Invalid

ROOT = Path(__file__).resolve().parent.parent


def docs() -> Docs:
    return Docs("0" * 40, *((ROOT / p).read_text(encoding="utf-8") for p in rubric.DOCS))


def rank_reply(**kw: Any) -> dict[str, Any]:
    """Cash cow, as scored in the guidelines' worked example: 3 points, medium."""
    r: dict[str, Any] = {
        "g1_recognition": 5,
        "g2_durable": True,
        "g3_family_friendly": True,
        "g6_pictured": False,
        "g6_icon": "",
        "route": {"main_concept": "b8", "supporting": ["c8", "A4", "Black", "white"],
                  "plan": "Expression, then money + a black-and-white animal."},
        "d1_foothold": 2,
        "d2_parts": [
            {"part": "cash", "rating": "direct", "icons": ["C8"]},
            {"part": "cow", "rating": "built", "icons": ["A4", "Black", "White"]},
        ],
        "d3_exact_wording": 1,
        "d4_neighbors": [
            {"neighbor": "fat cat", "separating_icons": ["Black", "White"]},
            {"neighbor": "golden goose", "separating_icons": ["Yellow"]},
        ],
        "q1_routes": 2,
        "q2_aha_neighbor": True,
        "q3_picture_play": False,
        "q4_new_angle": False,
        "one_icon_gives_away": False,
        "first_guess": "golden goose",
        "level": "medium",
    }
    r.update(kw)
    return r


def screen_reply(**kw: Any) -> dict[str, Any]:
    r: dict[str, Any] = {
        "g1_recognition": 5, "g2_durable": True, "g3_family_friendly": True,
        "g6_pictured": False, "g6_icon": "", "main_concept": "B8", "d1_foothold": 2,
        "d2_parts": [{"part": "cash", "rating": "direct"}, {"part": "cow", "rating": "built"}],
        "d3_exact_wording": 1, "one_icon_gives_away": False, "level": "medium",
    }
    r.update(kw)
    return r


# Requests -----------------------------------------------------------------------------


def test_request_has_rules_rubric_board_and_instructions_and_only_the_prompt() -> None:
    req = rubric.request(docs(), "rank", "Cash cow")
    system = req["system"]
    assert len(system) == 4 and all(p.endswith("\n\n") for p in system)
    assert system[0].startswith("# How Concept is played")
    assert "### Gates" in system[1] and "The first-guess test" in system[1]
    assert "## Good prompt types" not in system[1]  # the rubric stops before it
    assert system[2].startswith("# Board reference") and "\nA4: " in system[2]
    assert "d4_neighbors" in system[3]
    assert req["prompt"] == "Prompt: Cash cow"
    assert req["model"] == "claude-opus-5-5" and req["effort"] == "high"
    screen = rubric.request(docs(), "screen", "Cash cow")
    assert screen["model"] == "claude-sonnet-5-5" and screen["effort"] == "low"
    assert screen["system"][:3] == system[:3]  # shared parts are stored once
    assert "d4_neighbors" not in screen["jsonSchema"]["properties"]


def test_rejected_reply_is_explained_in_the_next_request() -> None:
    req = rubric.request(docs(), "rank", "Cash cow", error="route.main_concept: 'Z9' isn't a grid code")
    assert req["prompt"].startswith("Prompt: Cash cow\n\nYour last reply was rejected: route.main_concept")


def test_section_fails_loudly_on_a_renamed_heading() -> None:
    with pytest.raises(ValueError):
        rubric.rubric_text("# Doc\n\n## Something else\n\nText\n")


# Parsing and computing ----------------------------------------------------------------


def test_parse_normalizes_codes_and_computes_the_worked_example() -> None:
    score = rubric.parse_reply(rank_reply(), "rank")
    assert score["route"]["main_concept"] == "B8"
    assert score["route"]["supporting"] == ["C8", "A4", "Black", "White"]
    c = rubric.compute(score, "Cash cow")
    assert c == {"built": 1, "far": 0, "none": 0, "points": 3, "level": "medium",
                 "gates_failed": [], "open_neighbors": 0, "quality": 3}


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"route": {"main_concept": "Z9", "supporting": [], "plan": ""}}, "route.main_concept"),
        ({"d2_parts": [{"part": "x", "rating": "built", "icons": []}]}, "name the icons"),
        ({"d2_parts": [{"part": "x", "rating": "direct", "icons": ["Q1"]}]}, "d2_parts[0].icons[0]"),
        ({"d4_neighbors": []}, "1 to 3 neighbors"),
        ({"g1_recognition": 6}, "g1_recognition"),
        ({"g6_pictured": True, "g6_icon": ""}, "g6_icon"),
        ({"level": "medium-hard"}, "level"),
        ({"q1_routes": 0}, "q1_routes"),
        ({"first_guess": "Turtle (from animal + slow), then Sloth once the tree is added"}, "first_guess"),
        ({"first_guess": "Mouse race / arms race"}, "first_guess"),
    ],
)
def test_invalid_replies_say_what_to_fix(change: dict[str, Any], error: str) -> None:
    with pytest.raises(Invalid, match=error.replace("[", r"\[").replace("]", r"\]")):
        rubric.parse_reply(rank_reply(**change), "rank")


def test_a_part_with_no_route_needs_no_icons_and_makes_it_too_hard() -> None:
    parts = [{"part": "self", "rating": "none", "icons": []}]
    c = rubric.compute(rubric.parse_reply(rank_reply(d2_parts=parts), "rank"), "Selfie")
    assert c["none"] == 1 and c["level"] == "too hard"


@pytest.mark.parametrize(
    ("change", "level"),
    [
        ({"d1_foothold": 3, "d3_exact_wording": 0, "d2_parts": [
            {"part": "food", "rating": "direct", "icons": ["A14"]}]}, "easy"),  # 0 points
        ({"d1_foothold": 0}, "too hard"),  # no foothold, whatever the points
        ({"d2_parts": [{"part": "self", "rating": "far", "icons": ["C2"]}]}, "hard"),  # 1+3+1 = 5
        ({"d2_parts": [{"part": "a", "rating": "far", "icons": ["C2"]},
                       {"part": "b", "rating": "built", "icons": ["C3"]}]}, "too hard"),  # 6
        ({"one_icon_gives_away": True}, "too easy"),
    ],
)
def test_levels_follow_the_points_table(change: dict[str, Any], level: str) -> None:
    c = rubric.compute(rubric.parse_reply(rank_reply(**change), "rank"), "Prompt")
    assert c["level"] == level


def test_gates_from_the_reply_and_length() -> None:
    reply = rank_reply(g1_recognition=3, g2_durable=False, g6_pictured=True, g6_icon="a4")
    score = rubric.parse_reply(reply, "rank")
    assert score["g6_icon"] == "A4"
    c = rubric.compute(score, "A prompt that is far too long")
    # Pictured counts as too easy, and a count of 3 is only enough for hard.
    assert c["level"] == "too easy"
    assert c["gates_failed"] == ["G1", "G2", "G4", "G6"]
    hard = rubric.compute(rubric.parse_reply(rank_reply(
        g1_recognition=3, d2_parts=[{"part": "x", "rating": "far", "icons": ["C2"]}]), "rank"), "X")
    assert hard["level"] == "hard" and hard["gates_failed"] == []


def test_screen_points_leave_out_neighbors() -> None:
    score = rubric.parse_reply(screen_reply(), "screen")
    c = rubric.compute(score, "Cash cow")
    assert c["points"] == 3 and c["level"] == "medium" and "quality" not in c


def test_summary_takes_the_median_level_and_the_gates_most_samples_failed() -> None:
    def sample(level: str, points: int, gates: list[str]) -> dict[str, Any]:
        return {"score": {"level": level}, "computed": {
            "level": level, "points": points, "gates_failed": gates, "quality": 2}}

    s = rubric.summarize("X", [sample("easy", 1, ["G1"]), sample("hard", 4, ["G1"]),
                               sample("medium", 3, []), {"score": None}])
    assert s["level"] == "medium" and s["model_level"] == "medium"
    assert s["spread"] == 2 and s["points"] == 2.67 and s["gates_failed"] == ["G1"]
    assert rubric.summarize("X", [{"score": None}]) == {"prompt": "X", "error": True}


def test_named_in_matches_whole_words_ignoring_case_and_accents() -> None:
    text = "Examples: Déjà vu, PIZZA 0, Couch potato; not *Spider-Manly*."
    assert rubric.named_in(text, ["Deja vu", "Pizza", "Couch", "Spider-Man", "Pizz"]) == [
        "Deja vu", "Pizza", "Couch"]


# Running ------------------------------------------------------------------------------


def test_score_prompt_retries_invalid_replies_with_the_reason() -> None:
    replies = [rank_reply(route={"main_concept": "Z9", "supporting": [], "plan": ""}), rank_reply()]
    seen: list[tuple[str, int, int]] = []

    async def ask(req: dict[str, Any], sample: int, attempt: int) -> object:
        seen.append((req["prompt"], sample, attempt))
        return replies.pop(0)

    out = asyncio.run(rubric.score_prompt(ask, docs(), "rank", "Cash cow", 2))
    assert [(s, a) for _, s, a in seen] == [(2, 0), (2, 1)]
    assert "rejected: route.main_concept" in seen[1][0]
    assert out["computed"]["level"] == "medium" and len(out["invalid"]) == 1


def test_score_prompt_gives_up_after_three_invalid_replies() -> None:
    async def ask(req: dict[str, Any], sample: int, attempt: int) -> object:
        return {"nonsense": True}

    out = asyncio.run(rubric.score_prompt(ask, docs(), "screen", "X", 1))
    assert out["score"] is None and len(out["invalid"]) == rubric.MAX_ATTEMPTS


def test_score_prompt_stops_when_the_account_cant_pay() -> None:
    from llmemo import InsufficientCredit

    calls: list[int] = []

    async def ask(req: dict[str, Any], sample: int, attempt: int) -> object:
        calls.append(attempt)
        raise InsufficientCredit("credit too low", http_status=402)

    with pytest.raises(InsufficientCredit):
        asyncio.run(rubric.score_prompt(ask, docs(), "rank", "X", 1))
    assert calls == [0]


def test_ineg_sample_is_a_fixed_third_per_band_of_repeat_targets() -> None:
    class T:
        def __init__(self, band: str, n: int) -> None:
            self.band, self.rounds = band, [None] * n

    targets: dict[str, Any] = {f"{b}{i}": T(b, 1 + i % 2) for b in ("Blue", "Red", "Black") for i in range(150)}
    sample = rubric.ineg_sample(targets)
    assert len(sample) == 100 and sample == rubric.ineg_sample(dict(reversed(targets.items())))
    assert all(len(targets[p].rounds) >= 2 for p in sample)
    trial = rubric.ineg_sample(targets, rubric.INEG_TRIAL_PER_BAND)
    assert len(trial) == 20 and set(trial) <= set(sample)
    # 75 repeat targets per band: the confirmation set is the next 33/33/34, none shared.
    confirm = rubric.ineg_sample(targets, skip=rubric.INEG_SAMPLE_PER_BAND)
    assert len(confirm) == 100 and not set(confirm) & set(sample)
    with pytest.raises(ValueError, match="only 75 Blue"):
        rubric.ineg_sample(targets, skip={"Blue": 50, "Red": 0, "Black": 0})


# Evaluation ---------------------------------------------------------------------------


def test_spearman_and_auc() -> None:
    assert rubric_eval.ranks([3, 1, 1, 2]) == [4, 1.5, 1.5, 3]
    assert rubric_eval.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1)
    assert rubric_eval.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1)
    assert rubric_eval.spearman([1, 1, 1, 1], [1, 2, 3, 4]) is None
    assert rubric_eval.auc([3, 4], [1, 2]) == 1 and rubric_eval.auc([1], [1]) == 0.5
    assert rubric_eval.auc([], [1]) is None


def fake_run(levels: dict[str, tuple[str, int]], named: list[str]) -> dict[str, Any]:
    results = []
    for prompt, (level, points) in levels.items():
        score = rubric.parse_reply(rank_reply(level=level), "rank")
        computed = {**rubric.compute(score, prompt), "level": level, "points": points}
        sample = {"sample": 1, "score": score, "computed": computed, "invalid": []}
        results.append({"prompt": prompt, "summary": rubric.summarize(prompt, [sample]),
                        "samples": [copy.deepcopy(sample)]})
    return {"set": "played", "phase": "rank", "model": "m", "effort": "high", "samples": 1,
            "docs_rev": "abcdef0123", "named_in_rubric": named, "results": results}


def test_eval_ours_reports_tabletop_model_clued_and_named_apart() -> None:
    def game(p: str, kind: str, result: str, steps: int | None, rating: str = "") -> OurOutcome:
        return OurOutcome(p, kind, "x", result, steps, "", rating, "high" if rating else "", "Red")

    games = [
        game("A", "tabletop", "solved", 1, "easy"),
        game("B", "tabletop", "solved", 3, "medium"),
        game("C", "tabletop", "failed", 4, "hard"),
        game("D", "tabletop", "skipped", None),
        game("E", "claude-clues", "solved", 1),
        game("F", "claude-clues", "failed", 3),
        game("Named", "tabletop", "solved", 1, "easy"),
    ]
    run = fake_run({"A": ("easy", 0), "B": ("medium", 2), "C": ("hard", 4), "D": ("too hard", 6),
                    "E": ("easy", 1), "F": ("hard", 5), "Named": ("easy", 0)}, ["Named"])
    report = rubric_eval.eval_ours({"rank": run}, games)
    assert "### Tabletop games: 4 prompts, 2 unsolved" in report
    assert "### Model-clued games: 2 prompts, 1 unsolved" in report
    assert "### Prompts named in the rubric (sanity check, all kinds): 1 prompts" in report
    # Points rise with the outcome among the tabletop games: rho 1, AUC 1.
    assert "| points | +1.00 | 1.000 | – |" in report  # only 3 rated: too few for rho
    assert "| hard |  | 1 |" in report  # C: predicted hard, failed
    assert "| Named\\* | tabletop | solved |" in report


def test_eval_ineg_lists_targets_by_band_then_effort() -> None:
    from outcomes import RoundEffort, TargetEffort

    def target(name: str, band: str, ratio: float, main: str) -> TargetEffort:
        r = RoundEffort(name, band, "g", True, 2, 4, 3, 0, 0, 0, (main,), (main,), ())
        return TargetEffort(name, band, [r], [ratio], [ratio])

    targets = {"A": target("A", "Red", 0.5, "B8"), "B": target("B", "Blue", 1.0, "A4"),
               "C": target("C", "Red", 2.0, "B8"), "D": target("D", "Black", 1.5, "C2")}
    run = fake_run({p: ("medium", 2) for p in "ABCD"}, [])
    run["set"], run["prompts"] = "ineg-sample", list("ABCD")
    report = rubric_eval.eval_ineg({"rank": run}, targets)
    rows = [line for line in report.splitlines() if line[:4] in ("| A ", "| B ", "| C ", "| D ")]
    assert [r[2] for r in rows] == ["B", "C", "A", "D"]  # Blue; Red by effort; Black
    assert rows[1].startswith("| C | Red | 1 | 1.00 | 2.00 | 2.00 | medium (2) | medium | 0 | B8 | B8 |")


def test_evals_index_links_our_reports_and_the_private_ones(tmp_path: Path) -> None:
    md = rubric_eval.index_markdown([tmp_path / "played-abc1234.md"], [tmp_path / "ineg-sample-abc1234.md"])
    assert "| [played-abc1234.md](played-abc1234.md) | `played`: every prompt" in md
    assert "(../../private/ineg-concept/rubric/evals/ineg-sample-abc1234.md)" in md


# Other models (docs/rubric-models.md) --------------------------------------------------


def test_opus_from_the_model_table_makes_the_default_request() -> None:
    # So `--model opus` runs share the default run's cached calls.
    assert rubric.request(docs(), "rank", "Cash cow", model=rubric.MODELS["opus"]) == \
        rubric.request(docs(), "rank", "Cash cow")


def test_openrouter_request_has_the_same_text_and_a_loosened_schema() -> None:
    claude = rubric.request(docs(), "rank", "Cash cow")
    req = rubric.request(docs(), "rank", "Cash cow", model=rubric.MODELS["sol"], error="bad code")
    assert req["backend"] == "openrouter" and req["endpoint"] == "chat/completions"
    body = req["body"]
    assert body["model"] == "openai/gpt-6.2-sol" and body["reasoning"] == {"effort": "high"}
    assert body["max_tokens"] == rubric.MODELS["sol"].max_tokens
    system, user = body["messages"]
    assert system == {"role": "system", "content": "".join(claude["system"])}
    assert user["content"].startswith("Prompt: Cash cow\n\nYour last reply was rejected: bad code")
    schema = body["response_format"]["json_schema"]["schema"]
    text = str(schema)
    assert all(k not in text for k in ("minItems", "maxItems", "minimum", "maximum"))
    assert schema["properties"].keys() == rubric.SCHEMAS["rank"]["properties"].keys()


def test_claude_models_from_the_table_keep_the_claude_request() -> None:
    req = rubric.request(docs(), "rank", "Cash cow", model=rubric.MODELS["haiku-low"])
    assert req["model"] == "claude-haiku-5-5" and req["effort"] == "low"
    assert req["system"] == rubric.request(docs(), "rank", "Cash cow")["system"]


def test_every_openrouter_model_sets_max_tokens_and_names_are_unique() -> None:
    assert all(m.max_tokens for m in rubric.MODELS.values() if m.backend == "openrouter")
    assert all(not m.batch for m in rubric.MODELS.values() if m.backend == "claude-cli")
    assert all(name == m.name for name, m in rubric.MODELS.items())


def test_run_names_add_the_model_and_keep_the_default() -> None:
    assert rubric.run_id("ineg-sample", "rank", "35a52d0abc") == "ineg-sample-rank-35a52d0"
    assert rubric.run_id("ineg-sample", "rank", "35a52d0abc", "sol") == "ineg-sample-rank-35a52d0-sol"


def test_eval_reads_only_the_default_models_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    for rid, extra in (("played-rank-abc1234", {}), ("played-rank-abc1234-sol", {"model_name": "sol"})):
        run = {"id": rid, "set": "played", "phase": "rank", "docs_rev": "abc1234", **extra}
        (tmp_path / f"{rid}.json").write_text(json.dumps(run), encoding="utf-8")
    monkeypatch.setattr(rubric_eval, "runs_dir", lambda set_name: tmp_path)
    monkeypatch.setattr(rubric_eval, "ROOT", tmp_path.parent)
    assert rubric_eval.load_runs("played", "abc")["rank"]["id"] == "played-rank-abc1234"
