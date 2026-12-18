"""The cross-model report's statistics (tools/rubric_models.py)."""

from __future__ import annotations

import rubric_models


def test_keep_rate_drops_exactly_the_hardest_third() -> None:
    # Six prompts; Opus rates the first four easy or medium (level <= 2).
    model = [0.0, 1.0, 5.0, 2.0, 4.0, 3.0]
    opus_level = [1.0, 2.0, 2.0, 2.0, 3.0, 4.0]
    # The model drops its two hardest (5.0 and 4.0): of Opus's four, the third is lost.
    assert rubric_models.keep_rate(model, opus_level) == 0.75


def test_keep_rate_breaks_ties_instead_of_keeping_everything() -> None:
    assert rubric_models.keep_rate([1.0] * 6, [1.0] * 6) == 4 / 6


def test_effort_stat_averages_the_guess_and_step_rhos() -> None:
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    guess = [1.0, 2.0, 3.0, 4.0, 5.0]  # rho +1
    step = [5.0, 4.0, 3.0, 2.0, 1.0]  # rho -1
    assert rubric_models.effort_stat(xs, guess, step)(range(5)) == 0.0


def test_mean_rank_averages_the_two_rankings() -> None:
    assert rubric_models.mean_rank([1.0, 2.0, 3.0], [3.0, 2.0, 1.0]) == [2.0, 2.0, 2.0]
