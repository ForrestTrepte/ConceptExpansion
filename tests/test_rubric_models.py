"""The cross-model report's statistics (tools/rubric_models.py)."""

from __future__ import annotations

import rubric_models


def test_keep_rate_compares_the_kept_two_thirds_with_opuss_easiest() -> None:
    opus = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]  # easiest two thirds: items 0-3
    assert rubric_models.keep_rate(opus, opus) == 1.0
    model = [0.0, 1.0, 5.0, 2.0, 4.0, 3.0]  # keeps 0, 1, 3, 5: three of Opus's four
    assert rubric_models.keep_rate(model, opus) == 0.75


def test_keep_rate_breaks_ties_instead_of_keeping_everything() -> None:
    assert rubric_models.keep_rate([1.0] * 6, [1.0] * 6) == 1.0
    assert rubric_models.keep_rate([1.0] * 6, [5.0, 4.0, 3.0, 2.0, 1.0, 0.0]) == 0.5


def test_effort_stat_averages_the_guess_and_step_rhos() -> None:
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    guess = [1.0, 2.0, 3.0, 4.0, 5.0]  # rho +1
    step = [5.0, 4.0, 3.0, 2.0, 1.0]  # rho -1
    assert rubric_models.effort_stat(xs, guess, step)(range(5)) == 0.0


def test_mean_rank_averages_the_two_rankings() -> None:
    assert rubric_models.mean_rank([1.0, 2.0, 3.0], [3.0, 2.0, 1.0]) == [2.0, 2.0, 2.0]


def test_label_names_the_model() -> None:
    assert rubric_models.label("deepseek-flash") == (
        "deepseek-flash (`deepseek/deepseek-v4.1-flash`, medium, 8k tokens)")
    assert rubric_models.label("opus") == "opus (`claude-opus-5-5`, high)"
    assert rubric_models.label("unknown") == "unknown"


def test_part_of_keeps_only_the_sets_prompts() -> None:
    run = {"prompts": ["a", "b", "c"], "usage": {"calls": 3},
           "results": [{"prompt": p, "samples": []} for p in "abc"]}
    part = rubric_models.part_of(run, "big", {"a", "c"})
    assert part["from_set"] == "big"
    assert part["prompts"] == ["a", "c"]
    assert [r["prompt"] for r in part["results"]] == ["a", "c"]
    assert run["prompts"] == ["a", "b", "c"]  # the whole run is unchanged
