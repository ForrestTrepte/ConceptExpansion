from __future__ import annotations

import numpy as np

import embed_eval as ee
from board import code_order

# Rounds here are made up, on our own words; none come from IneG.


def test_round_keeps_board_codes_only() -> None:
    r = ee._round("Volcano", ["A1", "zz", "B2"], ["zz", "B2"])
    assert r.first_step == frozenset({"A1", "B2"}) and r.main == "B2"


def test_code_scores_take_each_codes_best_item() -> None:
    order = ["A1", "A2", "A3"]
    board = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8], [-1.0, 0.0]])
    codes = ["A1", "A2", "A2", "A3"]  # A2 has two items
    q = np.array([[2.0, 0.0]])  # not unit length: scores are cosines
    s = ee.code_scores(q, board, codes, order)
    assert np.allclose(s, [[1.0, 0.6, -1.0]])


def test_ranks_are_one_based_with_ties_to_the_earlier_code() -> None:
    r = ee.ranks(np.array([[0.1, 0.9, 0.9, 0.5]]))
    assert r.tolist() == [[4, 1, 2, 3]]


def test_score_round() -> None:
    rank_of = {"A1": 1, "A2": 7, "A3": 20}
    r = ee.Round("Volcano", frozenset({"A1", "A2", "A3"}), "A2")
    s = ee.score_round(rank_of, r)
    assert s.recall5 == 1 / 3 and s.recall10 == 2 / 3 and s.rr == 1 / 7
    empty = ee.score_round(rank_of, ee.Round("Volcano", frozenset(), None))
    assert empty == ee.RoundScore(None, None, None)


def test_popularity_leaves_the_target_out() -> None:
    order = ["A1", "A2", "A3"]
    rounds = [
        ee.Round("Volcano", frozenset({"A3"}), "A3"),
        ee.Round("Volcano", frozenset({"A3"}), "A3"),
        ee.Round("Lighthouse", frozenset({"A2"}), "A2"),
        ee.Round("Barista", frozenset({"A2", "A1"}), "A1"),
    ]
    pop = ee.popularity_ranks(rounds, order)
    # Volcano's own A3 uses don't count: A2 (2 uses) leads, then A1, then A3.
    assert [pop["Volcano"][c] for c in order] == [2, 1, 3]
    assert pop["Volcano"]["main:A1"] == 1 and pop["Volcano"]["main:A2"] == 2
    # For Lighthouse, A3 (2) beats A1 and A2 (1 each, ties by board order).
    assert [pop["Lighthouse"][c] for c in order] == [2, 3, 1]


def test_targets_weigh_equally() -> None:
    rounds = [ee.Round("Volcano", frozenset({"A1"}), None)] * 3 + [
        ee.Round("Barista", frozenset({"A1"}), None)]
    per = {"Volcano": [ee.RoundScore(1.0, 1.0, None)] * 3,
           "Barista": [ee.RoundScore(0.0, 0.0, None)]}
    means = ee.by_target(rounds, per)
    idx = np.array([[0, 1], [0, 0], [1, 1]])
    s = ee.summary(means, ["Volcano", "Barista"], idx)
    assert s["recall10"][0] == 0.5
    assert s["rr"] == (s["rr"][0], None) and np.isnan(s["rr"][0])
    assert "| x | 0.500" in ee._row("x", s) and ee._row("x", s).endswith("| – |")


def test_board_items_cover_every_code() -> None:
    order = set(code_order())
    for rep in ee.REPS:
        items = ee.board_items(rep)
        assert {i.code for i in items} == order, rep
        assert all(i.picture == (rep in ("R4", "R5")) for i in items)
    assert all(i.text is None for i in ee.board_items("R4"))


def test_variants() -> None:
    vs = ee.variants()
    assert len({v.name for v in vs}) == len(vs) == 73
    assert not any(v.model in ("qwen", "openai") and v.rep in ("R4", "R5") for v in vs)
    assert not any(v.model == "openai" and v.typed for v in vs)


def test_query_requests_by_model() -> None:
    assert ee.query_request("qwen", "Volcano", True)["body"]["input"].startswith("Instruct:")
    assert ee.query_request("cohere", "Volcano", True)["body"]["input_type"] == "search_query"
    assert "input_type" not in ee.query_request("cohere", "Volcano", False)["body"]


# Stage 2 (made-up vectors and words)


def test_content_words() -> None:
    assert ee.content_words("Fire station") == ["Fire", "station"]
    assert ee.content_words("Out of the blue") == ["blue"]
    assert ee.content_words("Spider-Man") == ["Spider-Man"]
    assert ee.content_words("The") == ["The"]  # all function words: keep them


def test_baselines() -> None:
    b = ee.baselines("Fire station", "Red")
    assert b["word count"] == 2 and b["letter count"] == 11 and b["designers' band"] == 2
    assert b["proper noun"] == 0 and ee.baselines("Golden Gate Bridge", "Black")["proper noun"] == 1
    assert ee.baselines("Bee", "Blue")["rarity (−Zipf)"] > ee.baselines("Cat", "Blue")["rarity (−Zipf)"]


def test_avg_ranks_share_ties() -> None:
    assert ee.avg_ranks(np.array([3.0, 1.0, 3.0, 2.0])).tolist() == [3.5, 1.0, 3.5, 2.0]


def test_spearman_and_partial() -> None:
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    assert ee.spearman_np(x, x ** 3) == 1.0 and ee.spearman_np(x, -x) == -1.0
    assert np.isnan(ee.spearman_np(x, np.ones(5)))
    # x and y both follow z; with z regressed out, little of their link is left.
    z = np.arange(8.0)
    x = z + np.array([0, 2, -2, 0, 2, -2, 0, 0]) * 0.4
    y = z + np.array([1, -1, 0, 2, -2, 0, 1, -1]) * 0.4
    assert abs(ee.partial_spearman(x, y, z)) < ee.spearman_np(x, y)


def test_compose_picks_icons_that_sum_to_the_target() -> None:
    board = ee.Board(ee.unit(np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0.9, 0.1], [0, 0, 1.0]])),
                     ["A1", "A2", "A2", "A3"], ["A1", "A2", "A3"])
    cos, sums = ee.compose(np.array([1.0, 1.0, 0]), board, n=3)
    assert cos[1] > cos[0] and np.isclose(cos[1], 1.0)  # A1 + A2 is the target
    assert np.allclose(sums[1], [1.0, 1.0, 0])
    # Nothing more helps (A3 would lower it), so the third step repeats the second.
    assert cos[2] == cos[1] and np.allclose(sums[2], sums[1])


def test_target_measures_orientation() -> None:
    board = ee.Board(ee.unit(np.eye(3)), ["A1", "A2", "A3"], ["A1", "A2", "A3"])
    vocab = ee.unit(np.array([[1.0, 0, 0], [0.7, 0.7, 0], [0, 0, 1.0]]))
    near = np.array([1.0, 0.05, 0])
    far = np.array([0.5, 0.5, 0.6])
    m_near = ee.target_measures(near, near, [near], board, vocab, None)
    m_far = ee.target_measures(far, far, [far], board, vocab, None)
    assert set(m_near) == set(ee.MEASURES)
    # An icon that matches well: easier (lower) foothold and weakest part.
    assert m_near["best icon"] < m_far["best icon"]
    assert m_near["weakest word"] < m_far["weakest word"]
    # The vocabulary's first word sits right on the near target's composed clue.
    skip = ee.target_measures(near, near, [near], board, vocab, 0)
    assert skip["closer words, 1 icon"] <= m_near["closer words, 1 icon"]


def test_gain_of_points_with_itself_is_zero() -> None:
    from rubric_compare import draws

    pts = np.array([0.0, 1, 2, 2, 3, 4, 5, 1, 3, 2, 4, 0, 5, 3, 1, 2, 4, 3, 0, 5, 2])
    y = pts + np.linspace(0, 1, len(pts))
    d, ci = ee.gain(pts, pts, [y], np.array(draws(len(pts), boot=50)))
    assert d == 0.0 and ci == (0.0, 0.0)
