from __future__ import annotations

from pathlib import Path

import pytest

import embed_board


def test_board_texts_split_labels_and_pictures() -> None:
    with_details = embed_board.board_texts(details=True)
    without = embed_board.board_texts(details=False)
    labels_only = embed_board.board_texts(pictures=False)
    assert ("A4", "Fauna") in labels_only and ("A4", "Animal") in labels_only
    assert ("A4", "Octopus") in with_details and ("A4", "Octopus") not in labels_only
    # B14's windows are a small detail: in R3a, not in R3b.
    assert ("B14", "windows") in with_details and ("B14", "windows") not in without
    assert ("Red", "Red") in labels_only  # colors are labels too, with no picture


def test_whole_icon_texts() -> None:
    assert embed_board.whole_icon_texts()["A4"] == "Fauna, Animal"


def test_picture_input_keeps_the_picture_by_hash_only() -> None:
    from llmemo import HashOnly

    item = embed_board.picture_input("data:image/png;base64,AAAA", "Fauna / Animal")
    text, image = item["content"]
    assert text == {"type": "text", "text": "Fauna / Animal"}
    assert isinstance(image["image_url"]["url"], HashOnly)


def test_request_options() -> None:
    req = embed_board.request("openai", "Pizza", dimensions=1024)
    body = req["body"]
    assert body["model"] == "openai/text-embedding-3-large"
    assert body["input"] == "Pizza" and body["dimensions"] == 1024
    assert "input_type" not in body


def test_vectors_come_back_in_input_order() -> None:
    reply = {"data": [{"index": 1, "embedding": [0.0, 1.0]}, {"index": 0, "embedding": [1.0, 0.0]}]}
    assert embed_board.vectors(reply) == [[1.0, 0.0], [0.0, 1.0]]


def test_cosine() -> None:
    assert embed_board.cosine([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert embed_board.cosine([1.0, 0.0], [0.0, 2.0]) == pytest.approx(0.0)


def test_leaked_finds_a_needle(tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text("xx NEEDLE xx")
    (tmp_path / "b.json").write_text("nothing")
    assert embed_board.leaked("NEEDLE", [tmp_path, tmp_path / "missing"]) == [tmp_path / "a.json"]


@pytest.mark.llm
def test_replays_a_recorded_embedding() -> None:
    # Recorded by `embed_board.py smoke`; the 1024-dimension option took effect.
    embedder = embed_board.Embedder()
    (vec,) = embedder.embed(embed_board.request("openai", "Animal", dimensions=1024))
    assert len(vec) == 1024
    (full,) = embedder.embed(embed_board.request("openai", "Animal"))
    assert len(full) == 3072
