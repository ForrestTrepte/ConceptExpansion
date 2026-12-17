"""Embedding similarity to the board: see docs/embedding-similarity.md.

Board texts, icon pictures, and prompts are embedded by commercial models on
OpenRouter, every call cached through llmemo in `embeddings/cache/` (committed). Icon
pictures are sent as `HashOnly` values, so the cache keeps only their hashes, never
the artwork. IneG targets go only to the private cache.

    uv run python tools/embed_board.py smoke      # stage 0 checks, replayed
    LLMEMO_MODE=record uv run python tools/embed_board.py smoke --spend-limit 0.25

`smoke` sends a few board labels, one played prompt, and one icon picture to each
model, and reports what came back: the vector size, whether the 1024-dimension and
input-type options took effect, whether pictures are accepted, and that no picture
bytes reached the cache or the ledger.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from board import icon_meanings, pictured
from notation import COLORS

if TYPE_CHECKING:
    from llmemo import Cache, OpenRouter

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "embeddings" / "cache"
LEDGER_DIR = ROOT / "llm-spend"
ICONS_DIR = ROOT / "output" / "player-aid" / "icons"
LABEL = "embed"
DIMENSIONS = 1024  # requested where the model allows it (docs/embedding-similarity.md)


@dataclass(frozen=True)
class Model:
    id: str  # OpenRouter model ID
    images: bool  # takes pictures as well as text


MODELS = {
    "gemini": Model("google/gemini-embedding-2", images=True),
    "cohere": Model("cohere/embed-5-pro", images=True),
    "qwen": Model("qwen/qwen3-embedding-8b", images=False),
    "openai": Model("openai/text-embedding-3-large", images=False),
}


# Board texts ------------------------------------------------------------------------


def _parts(cell: str, sep: str) -> list[str]:
    return [p.strip() for p in cell.split(sep) if p.strip()]


def board_texts(*, details: bool = True, pictures: bool = True) -> list[tuple[str, str]]:
    """(code, text) for every label of every icon and color, each on its own (R1), plus
    each pictured element and look-alike (R3), and small details if `details`."""
    out: list[tuple[str, str]] = []
    pics = pictured()
    for code, meaning in icon_meanings().items():
        out += [(code, label) for label in _parts(meaning, " / ")]
        if pictures and code not in COLORS and code in pics:
            elements, looks, small = pics[code]
            out += [(code, t) for t in _parts(elements, ";") + _parts(looks, ";")]
            if details:
                out += [(code, t) for t in _parts(small, ";")]
    return out


def whole_icon_texts() -> dict[str, str]:
    """Each icon's labels in one text (R2), e.g. `A4` -> `Fauna, Animal`."""
    return {code: ", ".join(_parts(m, " / ")) for code, m in icon_meanings().items()}


def picture_url(code: str, icons_dir: Path = ICONS_DIR) -> str:
    """An icon's picture as a PNG data URL, from `tools/player_aid.py`'s output."""
    path = icons_dir / f"{code}.png"
    if not path.exists():
        raise SystemExit(f"no {path.relative_to(ROOT)}: run uv run python tools/player_aid.py")
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


# Requests ---------------------------------------------------------------------------


def picture_input(url: str, text: str | None = None) -> dict[str, Any]:
    """One input holding an icon's picture, with its labels if `text` (R5). The picture
    is `HashOnly`: OpenRouter gets it, the cache keeps only its hash."""
    from llmemo import HashOnly

    content: list[dict[str, Any]] = []
    if text:
        content.append({"type": "text", "text": text})
    content.append({"type": "image_url", "image_url": {"url": HashOnly(url)}})
    return {"content": content}


def request(model: str, inputs: str | list[Any], *, dimensions: int | None = None,
            input_type: str | None = None) -> dict[str, Any]:
    """An OpenRouter embeddings request. `inputs` is one text, a list of texts (a
    batch), or a list of picture inputs."""
    from llmemo import OpenRouter

    body: dict[str, Any] = {"model": MODELS[model].id, "input": inputs,
                            "encoding_format": "float"}
    if dimensions is not None:
        body["dimensions"] = dimensions
    if input_type is not None:
        body["input_type"] = input_type
    return OpenRouter.embeddings_request(body)


def vectors(reply: Any) -> list[list[float]]:
    """The reply's vectors, in input order."""
    data = sorted(reply["data"], key=lambda d: d.get("index", 0))
    return [list(d["embedding"]) for d in data]


class Embedder:
    """Embedding calls through one llmemo cache. Replays unless the command sets
    LLMEMO_MODE=record."""

    def __init__(self, cache_dir: Path = CACHE_DIR, *, spend_limit: Any = None,
                 run: str = "embed", failures: str = "replay") -> None:
        """`spend_limit` is US dollars or an llmemo SpendLimit shared with other caches.
        `failures="replay"` saves a refused request, so it replays as refused (the smoke
        checks); `"discard"` doesn't, so a rerun tries a failed call again."""
        from llmemo import Cache, Ledger, OpenRouter, git_code_version

        self.cache: Cache = Cache(
            cache_dir,
            mode="replay",  # LLMEMO_MODE=record overrides this for one command
            failures=failures,  # type: ignore[arg-type]
            spend_limit=spend_limit,
            ledger=Ledger(LEDGER_DIR),
            code_version=git_code_version(ROOT),
            tags={"run": run},
            log_calls="misses",
        )
        self.openrouter: OpenRouter = OpenRouter(timeout_s=60, embeddings_dtype="f32")

    def embed(self, req: dict[str, Any]) -> list[list[float]]:
        return vectors(self.cache.call(req, self.openrouter, label=LABEL).reply)

    async def aembed(self, req: dict[str, Any]) -> list[list[float]]:
        result = await self.cache.acall(req, self.openrouter.acall, label=LABEL)
        return vectors(result.reply)


# Stage 0: smoke checks ----------------------------------------------------------------


@dataclass(frozen=True)
class Check:
    model: str
    name: str
    req: dict[str, Any]
    expect: int | None = None  # vector size the option should give


TEXT = "Animal"  # a board label
PROMPT = "Pizza"  # a played prompt (card 1)
PICTURE = "A4"
PICTURE_LABELS = "Fauna / Animal"


def smoke_checks(url: str) -> list[Check]:
    checks: list[Check] = []
    for name, model in MODELS.items():
        checks += [
            Check(name, "text, full size", request(name, TEXT)),
            Check(name, f"text, {DIMENSIONS} dims", request(name, TEXT, dimensions=DIMENSIONS),
                  expect=DIMENSIONS),
        ]
        if model.images:
            checks += [
                Check(name, "text, input_type query", request(name, TEXT, input_type="query")),
                Check(name, "picture", request(name, [picture_input(url)])),
                Check(name, "picture + labels",
                      request(name, [picture_input(url, PICTURE_LABELS)])),
            ]
    checks.append(Check("openai", "batch of 3", request("openai", ["Animal", "Plant", PROMPT])))
    return checks


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def leaked(needle: str, roots: Iterable[Path]) -> list[Path]:
    """Files under `roots` that contain `needle`."""
    hits: list[Path] = []
    for root in roots:
        for path in root.rglob("*") if root.exists() else []:
            if path.is_file() and needle.encode() in path.read_bytes():
                hits.append(path)
    return hits


def cmd_smoke(spend_limit: float | None) -> int:
    from llmemo import BackendError, CacheMiss, InsufficientCredit

    recording = os.environ.get("LLMEMO_MODE") == "record"
    if recording and not spend_limit:
        print("error: recording needs --spend-limit (US dollars)")
        return 1
    url = picture_url(PICTURE)
    embedder = Embedder(spend_limit=spend_limit, run="embed-smoke")
    rows = ["| Model | Check | Result |", "|---|---|---|"]
    vecs: dict[tuple[str, str], list[list[float]]] = {}
    for c in smoke_checks(url):
        try:
            got = embedder.embed(c.req)
        except CacheMiss:
            print("not in the cache. To record, set LLMEMO_MODE=record on this one command"
                  " and pass --spend-limit.")
            return 1
        except InsufficientCredit as e:
            print(f"stopped: the account can't pay ({e}). Add credits, then rerun.")
            return 2
        except BackendError as e:
            rows.append(f"| {c.model} | {c.name} | refused: {str(e)[:120]} |")
            continue
        vecs[(c.model, c.name)] = got
        sizes = sorted({len(v) for v in got})
        note = ""
        if c.expect is not None:
            note = " (option took effect)" if sizes == [c.expect] else " (option ignored)"
        rows.append(f"| {c.model} | {c.name} | {len(got)} vector(s) of {sizes}{note} |")
    print("\n".join(rows))

    # The same text with and without input_type: identical vectors mean it was ignored.
    for name in MODELS:
        plain, typed = vecs.get((name, "text, full size")), vecs.get((name, "text, input_type query"))
        if plain and typed and len(plain[0]) == len(typed[0]):
            print(f"{name}: input_type query vs none, cosine {cosine(plain[0], typed[0]):.4f}"
                  " (1.0000 means ignored)")

    payload = url.split(",", 1)[1]
    hits = leaked(payload[100:200], [CACHE_DIR, LEDGER_DIR])
    print("picture bytes in cache or ledger: " + (", ".join(map(str, hits)) if hits else "none"))
    return 1 if hits else 0


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("smoke", help="stage 0 checks of the four models")
    s.add_argument("--spend-limit", type=float, default=None,
                   help="US dollars; needed when LLMEMO_MODE=record")
    args = p.parse_args(argv)
    if args.cmd == "smoke":
        return cmd_smoke(args.spend_limit)
    return 1


if __name__ == "__main__":
    sys.exit(main())
