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
