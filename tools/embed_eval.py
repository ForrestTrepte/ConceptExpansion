"""Stages 1 and 2 of docs/embedding-similarity.md.

Stage 1: does each embedding space rank the icons people placed near the top?

For each played round, every board code (106 icons and 12 colors) is ranked by its
similarity to the target, and the report gives where the icons people used land:
recall of the first step's icons in the top 5 and top 10, and the reciprocal rank of
the first Main Concept icon. An icon-popularity baseline (the icons most used in other
targets' rounds) is reported beside them. Nothing here looks at effort.

    uv run python tools/embed_eval.py stage1            # replay; lists missing calls
    LLMEMO_MODE=record uv run python tools/embed_eval.py stage1 --spend-limit 1.5

IneG targets (all but `ineg-confirm`, which stays fresh for stage 4) and their glosses
go only to the private cache, and the committed report gives statistics only.

Stage 2: for the variants stage 1 kept, measures of each explore target's closeness to
the board (foothold, breadth, weakest part, composition, findability) and simple
baselines, against people's effort, alone and combined with the rubric's points.

    uv run python tools/embed_eval.py stage2
    LLMEMO_MODE=record uv run python tools/embed_eval.py stage2 --spend-limit 0.25

Findability ranks a target among wordfreq's common words, embedded in fixed batches in
an uncommitted cache. The targets where the best measure and people disagree most go
to a private file.
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import math
import os
import re
import sys
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import numpy as np

import embed_board as eb
from board import code_order, icon_meanings
from notation import CODES

ROOT = eb.ROOT
PRIVATE_CACHE = ROOT / "private" / "ineg-concept" / "cache"
GLOSS_CACHE = ROOT / "sim-playtests" / "cache"  # our prompts' glosses, with the other LLM calls
REPORT = ROOT / "embeddings" / "reports" / "stage1.md"
REPORT2 = ROOT / "embeddings" / "reports" / "stage2.md"
VOCAB_CACHE = ROOT / "output" / "embeddings-cache"  # the fixed vocabulary; not committed
DISAGREE = ROOT / "private" / "ineg-concept" / "embeddings" / "stage2-disagreements.md"

# Query and document input types per model (None: no option). Cohere's default is its
# document type; Qwen takes an instruction in the query text instead.
QUERY_TYPE = {"gemini": "query", "cohere": "search_query"}
DOC_TYPE = {"gemini": "document"}
QWEN_INSTRUCT = ("Instruct: Given a word or phrase from a party guessing game, find the"
                 " board icons a player could use to clue it\nQuery: ")
TYPED = ("gemini", "cohere", "qwen")
REPS = ("R1", "R2", "R3a", "R3b", "R4", "R5")
REP_NAMES = {
    "R1": "labels", "R2": "whole icon", "R3a": "labels + pictures + details",
    "R3b": "labels + pictures", "R4": "picture", "R5": "picture + labels",
}

GLOSS_MODEL = "claude-haiku-5-5"
GLOSS_SYSTEM = "You explain words and phrases from a party guessing game in plain language."
GLOSS_SCHEMA = {
    "type": "object",
    "properties": {"gloss": {"type": "string"}},
    "required": ["gloss"],
    "additionalProperties": False,
}
GLOSS_ATTEMPTS = 3


# Rounds -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Round:
    target: str
    first_step: frozenset[str]  # board codes placed in the first step
    main: str | None  # the first Main Concept icon


def _round(target: str, first_step: Sequence[str], mains: Sequence[str]) -> Round:
    return Round(target, frozenset(c for c in first_step if c in CODES),
                 next((m for m in mains if m in CODES), None))


def ineg_rounds() -> list[Round]:
    """Rounds of every IneG target but `ineg-confirm`'s."""
    from outcomes import load_ineg
    from rubric import set_prompts

    confirm = set(set_prompts("ineg-confirm"))
    return [_round(t.prompt, r.first_step, r.main_concepts)
            for t in load_ineg().values() if t.prompt not in confirm for r in t.rounds]


def our_rounds() -> list[Round]:
    """Our games with a person's clues logged (tabletop and human-clues)."""
    from outcomes import round_effort
    from playtest_logs import LOGS, load_logs

    out = []
    for g in load_logs(LOGS):
        if g.kind in ("tabletop", "human-clues") and g.clues:
            r = round_effort(g)
            out.append(_round(g.prompt, r.first_step, r.main_concepts))
    return out


# Requests -----------------------------------------------------------------------------


@dataclass(frozen=True)
class BoardItem:
    code: str
    text: str | None  # label or picture text (None for a picture alone)
    picture: bool


def board_items(rep: str) -> list[BoardItem]:
    meanings = icon_meanings()
    if rep == "R1":
        return [BoardItem(c, t, False) for c, t in eb.board_texts(pictures=False)]
    if rep == "R2":
        return [BoardItem(c, t, False) for c, t in eb.whole_icon_texts().items()]
    if rep in ("R3a", "R3b"):
        return [BoardItem(c, t, False) for c, t in eb.board_texts(details=rep == "R3a")]
    if rep == "R4":
        return [BoardItem(c, None, True) for c in code_order()]
    if rep == "R5":
        return [BoardItem(c, meanings[c], True) for c in code_order()]
    raise ValueError(rep)


def reps_for(model: str) -> tuple[str, ...]:
    return REPS if eb.MODELS[model].images else REPS[:4]


def board_request(model: str, item: BoardItem, typed: bool, urls: dict[str, str],
                  dims: int | None = eb.DIMENSIONS) -> dict[str, Any]:
    kind = DOC_TYPE.get(model) if typed else None
    if item.picture:
        return eb.request(model, [eb.picture_input(urls[item.code], item.text)],
                          dimensions=dims, input_type=kind)
    assert item.text is not None
    return eb.request(model, item.text, dimensions=dims, input_type=kind)


def query_request(model: str, text: str | list[str], typed: bool,
                  dims: int | None = eb.DIMENSIONS) -> dict[str, Any]:
    """A query embedding of one text, or of a fixed batch (the vocabulary)."""
    if typed and model == "qwen":
        inst = QWEN_INSTRUCT + text if isinstance(text, str) else [QWEN_INSTRUCT + t for t in text]
        return eb.request(model, inst, dimensions=dims)
    kind = QUERY_TYPE.get(model) if typed else None
    return eb.request(model, text, dimensions=dims, input_type=kind)


def gloss_request(prompt: str) -> dict[str, Any]:
    from llmemo import ClaudeCli

    return ClaudeCli.request(
        GLOSS_MODEL,
        f"Word or phrase: {prompt}\n\nIn one sentence of plain words, say what it means"
        " and what it brings to mind for a typical American adult.",
        system=GLOSS_SYSTEM, json_schema=GLOSS_SCHEMA, effort="low")


# Scoring ------------------------------------------------------------------------------


def code_scores(queries: np.ndarray, board: np.ndarray, codes: Sequence[str],
                order: Sequence[str]) -> np.ndarray:
    """(targets × codes in `order`): each code's best cosine over its board items."""
    q = queries / np.linalg.norm(queries, axis=1, keepdims=True)
    b = board / np.linalg.norm(board, axis=1, keepdims=True)
    sims = q @ b.T
    out = np.full((len(q), len(order)), -np.inf)
    index = {c: i for i, c in enumerate(order)}
    for j, code in enumerate(codes):
        i = index[code]
        out[:, i] = np.maximum(out[:, i], sims[:, j])
    return out


def ranks(scores: np.ndarray) -> np.ndarray:
    """Rank of each code per row, 1 = best; ties go to the earlier code."""
    order = np.argsort(-scores, axis=1, kind="stable")
    r = np.empty_like(order)
    rows = np.arange(scores.shape[0])[:, None]
    r[rows, order] = np.arange(1, scores.shape[1] + 1)
    return r


@dataclass(frozen=True)
class RoundScore:
    recall5: float | None
    recall10: float | None
    rr: float | None


def score_round(rank_of: dict[str, int], r: Round) -> RoundScore:
    def recall(k: int) -> float | None:
        if not r.first_step:
            return None
        return sum(rank_of[c] <= k for c in r.first_step) / len(r.first_step)

    rr = 1 / rank_of[r.main] if r.main else None
    return RoundScore(recall(5), recall(10), rr)


def popularity_ranks(rounds: Sequence[Round], order: Sequence[str]) -> dict[str, dict[str, int]]:
    """Per target, codes ranked by how often other targets' rounds used them: first-step
    icons for recall, first Main Concepts for the reciprocal rank (as `main:<code>`)."""
    step = Counter(c for r in rounds for c in r.first_step)
    main = Counter(r.main for r in rounds if r.main)
    out: dict[str, dict[str, int]] = {}
    for target in {r.target for r in rounds}:
        own = [r for r in rounds if r.target == target]
        s = step - Counter(c for r in own for c in r.first_step)
        m = main - Counter(r.main for r in own if r.main)
        by_step = sorted(order, key=lambda c: (-s[c], order.index(c)))
        by_main = sorted(order, key=lambda c: (-m[c], order.index(c)))
        ranked = {c: i + 1 for i, c in enumerate(by_step)}
        ranked.update({f"main:{c}": i + 1 for i, c in enumerate(by_main)})
        out[target] = ranked
    return out


def by_target(rounds: Sequence[Round], scores: dict[str, list[RoundScore]]) -> dict[str, RoundScore]:
    """Each target's mean over its rounds, so targets weigh equally."""
    def mean(xs: list[float | None]) -> float | None:
        vals = [x for x in xs if x is not None]
        return sum(vals) / len(vals) if vals else None

    return {t: RoundScore(mean([s.recall5 for s in ss]), mean([s.recall10 for s in ss]),
                          mean([s.rr for s in ss])) for t, ss in scores.items()}


def summary(per_target: dict[str, RoundScore], targets: Sequence[str],
            idx: np.ndarray) -> dict[str, tuple[float, tuple[float, float] | None]]:
    """Mean of each measure over targets, with a bootstrap interval over targets
    (`idx`: one row of target indices per resample)."""
    from rubric_compare import interval

    out: dict[str, tuple[float, tuple[float, float] | None]] = {}
    for name in ("recall5", "recall10", "rr"):
        vals = np.array([np.nan if (x := getattr(per_target[t], name)) is None else x
                         for t in targets], dtype=float)
        if np.all(np.isnan(vals)):
            out[name] = (float("nan"), None)
            continue
        boot = np.nanmean(vals[idx], axis=1)
        out[name] = (float(np.nanmean(vals)), interval([float(b) for b in boot if not np.isnan(b)]))
    return out


# Running ------------------------------------------------------------------------------

T = TypeVar("T")


async def limited(n: int, jobs: Sequence[Callable[[], Awaitable[T]]]) -> list[T]:
    sem = asyncio.Semaphore(n)

    async def one(job: Callable[[], Awaitable[T]]) -> T:
        async with sem:
            return await job()

    return list(await asyncio.gather(*(one(j) for j in jobs)))


@dataclass
class Tally:
    missing: int = 0
    failed: int = 0


class Runner:
    """Embeds and glosses through five caches: ours and the private IneG one, for
    embeddings (OpenRouter) and glosses (Claude CLI), plus the uncommitted vocabulary
    cache. One spend limit covers them all."""

    def __init__(self, spend_limit: float | None, private: set[str],
                 run: str = "embed-stage1") -> None:
        from llmemo import Cache, ClaudeCli, Ledger, SpendLimit, git_code_version
        from simplay import UsageProbe

        self.private = private  # texts that are IneG targets or their glosses
        limit = SpendLimit(spend_limit) if spend_limit else None
        self.ours = eb.Embedder(spend_limit=limit, run=run, failures="discard")
        self.ineg = eb.Embedder(PRIVATE_CACHE, spend_limit=limit, run=run, failures="discard")
        self.vocab = eb.Embedder(VOCAB_CACHE, spend_limit=limit, run=run, failures="discard")
        self.claude = ClaudeCli()
        ledger = Ledger(eb.LEDGER_DIR)
        self.probe = UsageProbe(self.claude, ledger, "embed stage1")
        self.probe.spend_limit = limit

        def gloss_cache(root: Path) -> Cache:
            return Cache(root, mode="replay", failures="discard", spend_limit=limit,
                         ledger=ledger, code_version=git_code_version(ROOT),
                         tags={"run": run}, before_record=self.probe.before_record,
                         log_calls="misses")

        self.gloss_ours, self.gloss_ineg = gloss_cache(GLOSS_CACHE), gloss_cache(PRIVATE_CACHE)
        self.tally = Tally()

    async def embed(self, req: dict[str, Any], private: bool) -> np.ndarray | None:
        """The vector of a one-text request, in our cache or the private one."""
        out = await self.embed_all(req, "ineg" if private else "ours")
        return None if out is None else out[0]

    async def embed_all(self, req: dict[str, Any], where: str, n: int = 1) -> np.ndarray | None:
        """All `n` vectors of a request (rows), from the cache named by `where`: "ours",
        "ineg", or "vocab". A reply with the wrong number of vectors counts as failed."""
        from llmemo import BackendError, CacheMiss, InsufficientCredit, UsageLimitReached

        embedder = {"ours": self.ours, "ineg": self.ineg, "vocab": self.vocab}[where]
        try:
            vecs = await embedder.aembed(req)
        except CacheMiss:
            self.tally.missing += 1
            return None
        except (InsufficientCredit, UsageLimitReached):
            raise
        except BackendError:
            self.tally.failed += 1
            return None
        if len(vecs) != n:
            self.tally.failed += 1
            return None
        return np.asarray(vecs, dtype=np.float32)

    async def gloss(self, prompt: str, private: bool) -> str | None:
        from llmemo import BackendError, CacheMiss, InsufficientCredit, UsageLimitReached

        cache = self.gloss_ineg if private else self.gloss_ours
        for attempt in range(GLOSS_ATTEMPTS):
            try:
                result = await cache.acall(gloss_request(prompt), self.claude.acall,
                                           label="gloss", attempt=attempt)
            except CacheMiss:
                self.tally.missing += 1
                return None
            except (InsufficientCredit, UsageLimitReached):
                raise
            except BackendError:
                continue
            out = result.reply.get("structured_output") if isinstance(result.reply, dict) else None
            if isinstance(out, dict) and isinstance(out.get("gloss"), str) and out["gloss"].strip():
                return str(out["gloss"]).strip()
        self.tally.failed += 1
        return None


@dataclass
class Variant:
    model: str
    rep: str
    text: str  # "prompt" or "gloss"
    typed: bool
    full: bool = False  # the model's full vector size instead of DIMENSIONS

    @property
    def name(self) -> str:
        return (f"{self.model} {self.rep} {self.text}{' typed' if self.typed else ''}"
                f"{' (full size)' if self.full else ''}")

    @property
    def dims(self) -> int | None:
        return None if self.full else eb.DIMENSIONS

    @property
    def space(self) -> str:  # vectors are shared by variants with the same space
        return f"{self.model}{'/full' if self.full else ''}"


# Stage 1's check that 1024 dimensions lose nothing, on the leading 1024 variant.
FULL_SIZE_CHECK = Variant("openai", "R2", "gloss", False, full=True)


def variants() -> list[Variant]:
    out = []
    for model in eb.MODELS:
        for typed in (False, True) if model in TYPED else (False,):
            for rep in reps_for(model):
                for text in ("prompt", "gloss"):
                    out.append(Variant(model, rep, text, typed))
    out.append(FULL_SIZE_CHECK)
    return out


async def run_stage1(spend_limit: float | None) -> tuple[str | None, Tally]:
    ineg, ours = ineg_rounds(), our_rounds()
    ineg_targets = sorted({r.target for r in ineg})
    our_targets = sorted({r.target for r in ours})
    private = set(ineg_targets) - set(our_targets)
    runner = Runner(spend_limit, private)
    try:
        # Glosses first: the gloss embeddings need them.
        targets = ineg_targets + [t for t in our_targets if t not in private]
        glosses_list = await limited(4, [
            functools.partial(runner.gloss, t, t in private) for t in targets])
        glosses = {t: g for t, g in zip(targets, glosses_list) if g is not None}
        unglossed: set[tuple[str, bool, str]] = set()  # gloss embeddings that wait on a gloss

        urls = {c: eb.picture_url(c) for c in code_order()}
        vecs: dict[tuple[str, bool, str, str], np.ndarray] = {}  # (model, typed, kind, key)
        jobs: list[Callable[[], Awaitable[None]]] = []
        seen: set[tuple[str, bool, str, str]] = set()

        def add(key: tuple[str, bool, str, str], req: dict[str, Any], private_: bool) -> None:
            if key in seen:
                return
            seen.add(key)

            async def job() -> None:
                v = await runner.embed(req, private_)
                if v is not None:
                    vecs[key] = v

            jobs.append(job)

        for v in variants():
            for item in board_items(v.rep):
                key = (v.space, v.typed, "board", f"{item.code}|{item.text}|{item.picture}")
                add(key, board_request(v.model, item, v.typed, urls, v.dims), False)
            for t in targets:
                text = t if v.text == "prompt" else glosses.get(t)
                if text is None:
                    unglossed.add((v.space, v.typed, t))
                    continue
                add((v.space, v.typed, v.text, t), query_request(v.model, text, v.typed, v.dims),
                    t in private)
        runner.tally.missing += len(unglossed)
        await limited(16, jobs)
    finally:
        runner.probe.end()
    if runner.tally.missing or runner.tally.failed:
        return None, runner.tally
    return report(ineg, ours, vecs), runner.tally


def report(ineg: Sequence[Round], ours: Sequence[Round],
           vecs: dict[tuple[str, bool, str, str], np.ndarray]) -> str:
    from rubric_compare import draws

    order = code_order()
    sections = [("IneG (all targets but `ineg-confirm`)", ineg), ("Our games with people's clues", ours)]
    lines = [
        "# Embedding similarity, stage 1: do people's icons rank high?",
        "",
        "Generated by `tools/embed_eval.py stage1` (see "
        "[docs/embedding-similarity.md](../../docs/embedding-similarity.md)). For each played "
        "round, every board code (106 icons and 12 colors) is ranked by similarity to the "
        "target. **R@5, R@10:** share of the first step's icons in the top 5 and 10. "
        "**MRR:** mean reciprocal rank of the first Main Concept icon. Each target counts "
        "once (the mean of its rounds); brackets are 95% bootstrap intervals over targets. "
        f"Vectors at {eb.DIMENSIONS} dimensions. IneG: statistics only.",
        "",
        "Boards: " + "; ".join(f"{k} {v}" for k, v in REP_NAMES.items()) + ". Text: the "
        "prompt itself or a one-line gloss by Haiku. Typed: query and document input types "
        "(Gemini, Cohere) or a task instruction (Qwen).",
        "",
    ]
    for title, rounds in sections:
        targets = sorted({r.target for r in rounds})
        idx = np.array(draws(len(targets)))
        rows: list[tuple[float, str]] = []
        pop = popularity_ranks(rounds, order)
        per: dict[str, list[RoundScore]] = {}
        for r in rounds:
            p = pop[r.target]
            rank_of = {c: p[c] for c in order}
            s = score_round(rank_of, r)
            rr = 1 / p[f"main:{r.main}"] if r.main else None
            per.setdefault(r.target, []).append(RoundScore(s.recall5, s.recall10, rr))
        base = summary(by_target(rounds, per), targets, idx)
        rows.append((base["recall10"][0], _row("popularity baseline", base)))
        for v in variants():
            items = board_items(v.rep)
            keys = [(v.space, v.typed, "board", f"{i.code}|{i.text}|{i.picture}") for i in items]
            board = np.stack([vecs[k] for k in keys])
            q = np.stack([vecs[(v.space, v.typed, v.text, t)] for t in targets])
            rk = ranks(code_scores(q, board, [i.code for i in items], order))
            row_of = {t: i for i, t in enumerate(targets)}
            per = {}
            for r in rounds:
                rank_of = {c: int(rk[row_of[r.target], j]) for j, c in enumerate(order)}
                per.setdefault(r.target, []).append(score_round(rank_of, r))
            stats = summary(by_target(rounds, per), targets, idx)
            rows.append((stats["recall10"][0], _row(v.name, stats)))
        rows.sort(key=lambda x: -x[0])
        lines += [f"## {title}", "",
                  f"{len(targets)} targets, {len(rounds)} rounds. Sorted by R@10.", "",
                  "| Variant | R@5 | R@10 | MRR |", "|---|---|---|---|"]
        lines += [row for _, row in rows] + [""]
    return "\n".join(lines)


def _row(name: str, s: dict[str, tuple[float, tuple[float, float] | None]]) -> str:
    def cell(k: str) -> str:
        v, ci = s[k]
        if v != v:  # nan: no round has this measure
            return "–"
        return f"{v:.3f}" + (f" [{ci[0]:.3f}, {ci[1]:.3f}]" if ci else "")

    return f"| {name} | {cell('recall5')} | {cell('recall10')} | {cell('rr')} |"


def cmd_stage1(spend_limit: float | None) -> int:
    from llmemo import InsufficientCredit, SpendLimitExceeded, UsageLimitReached

    if os.environ.get("LLMEMO_MODE") == "record" and not spend_limit:
        print("error: recording needs --spend-limit (US dollars)")
        return 1
    try:
        text, tally = asyncio.run(run_stage1(spend_limit))
    except (InsufficientCredit, UsageLimitReached, SpendLimitExceeded) as e:
        print(f"stopped: {type(e).__name__}: {e}. Rerun later; everything recorded replays.")
        return 2
    if text is None:
        print(f"not complete: {tally.missing} calls not in the cache, {tally.failed} failed."
              " To record, set LLMEMO_MODE=record on this one command and pass --spend-limit.")
        return 1
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(text, encoding="utf-8")
    print(f"wrote {REPORT.relative_to(ROOT)}")
    return 0


# Stage 2: measures against effort -----------------------------------------------------

# The variants stage 1 kept (docs/embedding-similarity.md).
KEPT = (
    Variant("openai", "R2", "gloss", False),
    Variant("gemini", "R1", "prompt", False),
    Variant("cohere", "R3b", "gloss", True),
)
VOCAB_SIZE = 10_000  # wordfreq's most common English words (only plain words kept)
VOCAB_BATCH = 100  # fixed batches: one request each
BATCH_LIMIT = {"cohere": 96}  # models that take fewer inputs per request
BATCH_CHECK = (0, 50, -1)  # positions in the first batch also embedded alone
COMPOSE = 5  # icons picked greedily for the composition and findability measures
FIND_AT = (1, 3, 5)
Z_HIGH = 2.0
WORD_STOP = frozenset({"a", "an", "the", "of", "and", "in", "on", "to", "for", "at", "by",
                       "with", "from", "or", "into", "out", "off", "its", "his", "her"})

# name: (family, sign); the sign makes higher mean harder, as expected beforehand.
MEASURES: dict[str, tuple[str, int]] = {
    "best icon": ("Foothold", -1),
    "top-3 mean": ("Foothold", -1),
    "best icon (z)": ("Foothold", -1),
    f"icons at z ≥ {Z_HIGH:g}": ("Breadth", -1),
    "softmax entropy": ("Breadth", 1),
    "weakest word": ("Weakest part", -1),
    "mean word": ("Weakest part", -1),
    "composed cosine": ("Composition", -1),
    "rise after first icon": ("Composition", 1),
    **{f"closer words, {k} icon{'s' if k > 1 else ''}": ("Findability", 1) for k in FIND_AT},
}
BASELINES = ("word count", "letter count", "rarity (−Zipf)", "proper noun", "designers' band")
BAND_LEVEL = {"Blue": 1.0, "Red": 2.0, "Black": 3.0}
PEOPLE = ("guesses", "steps", "markers + guesses", "restarts", "(Yes) + near")


def vocabulary() -> list[str]:
    from wordfreq import top_n_list

    return [w for w in top_n_list("en", VOCAB_SIZE) if re.fullmatch(r"[a-z][a-z'-]*", w)]


def vocab_batches(model: str, vocab: Sequence[str]) -> list[list[str]]:
    size = BATCH_LIMIT.get(model, VOCAB_BATCH)
    return [list(vocab[i:i + size]) for i in range(0, len(vocab), size)]


def content_words(prompt: str) -> list[str]:
    """The words of a prompt without function words, as written (all words if every
    one is a function word)."""
    toks = re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*", prompt)
    return [t for t in toks if t.lower() not in WORD_STOP] or toks


def baselines(prompt: str, band: str) -> dict[str, float]:
    from wordfreq import zipf_frequency

    words = content_words(prompt)
    later = prompt.split()[1:]
    return {
        "word count": float(len(prompt.split())),
        "letter count": float(sum(c.isalpha() for c in prompt)),
        "rarity (−Zipf)": -float(np.mean([zipf_frequency(w.lower(), "en") for w in words])),
        # Capitalized words after the first (prompts capitalize only the first word
        # otherwise), so a one-word name isn't counted.
        "proper noun": float(any(w[:1].isupper() and w.lower() not in WORD_STOP for w in later)),
        "designers' band": BAND_LEVEL.get(band, float("nan")),
    }


@dataclass(frozen=True)
class Board:
    vecs: np.ndarray  # one unit row per board item
    codes: list[str]  # each row's code
    order: list[str]  # every code, in board order


def unit(x: np.ndarray) -> np.ndarray:
    return np.asarray(x / np.linalg.norm(x, axis=-1, keepdims=True))


def compose(q: np.ndarray, board: Board, n: int = COMPOSE) -> tuple[list[float], list[np.ndarray]]:
    """Greedily add board items (each code once) whose summed vectors best match `q`,
    stopping when no icon raises the cosine: the cosine and the summed vector after
    each of `n` icons (repeating the last once it stops)."""
    q = unit(q)
    codes = np.array(board.codes)
    acc = np.zeros_like(q)
    used: list[str] = []
    cos: list[float] = []
    sums: list[np.ndarray] = []
    for _ in range(n):
        cand = acc + board.vecs
        c = cand @ q / np.linalg.norm(cand, axis=1)
        if used:
            c[np.isin(codes, used)] = -np.inf
        i = int(np.argmax(c))
        if cos and c[i] <= cos[-1]:
            cos.append(cos[-1])
            sums.append(sums[-1])
            continue
        acc = cand[i]
        used.append(board.codes[i])
        cos.append(float(c[i]))
        sums.append(acc.copy())
    return cos, sums


def target_measures(q: np.ndarray, plain: np.ndarray, words: Sequence[np.ndarray], board: Board,
                    vocab: np.ndarray, skip: int | None) -> dict[str, float]:
    """Every measure of one target, oriented so higher means harder. `q`: the target in
    the variant's text (prompt or gloss); `plain`: the prompt itself, which findability
    ranks among the unit `vocab` rows (`skip`: the prompt's own row, if it is there)."""
    s = code_scores(q[None], board.vecs, board.codes, board.order)[0]
    top = np.sort(s)[::-1]
    z = (s - s.mean()) / s.std()
    e = np.exp(z - z.max())
    p = e / e.sum()
    best_word = [float(code_scores(w[None], board.vecs, board.codes, board.order)[0].max())
                 for w in words]
    cos, sums = compose(q, board)
    pn = unit(plain)
    raw = {
        "best icon": float(top[0]),
        "top-3 mean": float(top[:3].mean()),
        "best icon (z)": float(z.max()),
        f"icons at z ≥ {Z_HIGH:g}": float((z >= Z_HIGH).sum()),
        "softmax entropy": float(-(p * np.log(p)).sum()),
        "weakest word": min(best_word),
        "mean word": float(np.mean(best_word)),
        "composed cosine": cos[-1],
        "rise after first icon": cos[-1] - cos[0],
    }
    for k in FIND_AT:
        c = unit(sums[k - 1])
        sims = vocab @ c
        if skip is not None:
            sims[skip] = -np.inf
        raw[f"closer words, {k} icon{'s' if k > 1 else ''}"] = float(np.log1p((sims > c @ pn).sum()))
    return {name: sign * raw[name] for name, (_, sign) in MEASURES.items()}


# Statistics (numpy: thousands of resamples of a few hundred targets)


def avg_ranks(a: np.ndarray) -> np.ndarray:
    """Ranks from 1, ties sharing their mean rank."""
    order = np.argsort(a, kind="stable")
    s = a[order]
    new = np.concatenate(([True], s[1:] != s[:-1]))
    starts = np.flatnonzero(new)
    ends = np.append(starts[1:], len(a))
    r = np.empty(len(a))
    r[order] = ((starts + ends + 1) / 2)[np.cumsum(new) - 1]
    return r


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    d = math.sqrt(float((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d else float("nan")


def spearman_np(x: np.ndarray, y: np.ndarray) -> float:
    return _pearson(avg_ranks(x), avg_ranks(y))


def partial_spearman(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> float:
    """Spearman ρ of x and y with z's ranks regressed out of both."""
    rx, ry, rz = avg_ranks(x), avg_ranks(y), avg_ranks(z)
    rz = rz - rz.mean()
    if not (rz * rz).sum():
        return spearman_np(x, y)

    def resid(r: np.ndarray) -> np.ndarray:
        r = r - r.mean()
        return np.asarray(r - rz * (r @ rz) / (rz @ rz))

    return _pearson(resid(rx), resid(ry))


Value = tuple[float, tuple[float, float] | None]


def boot(stat: Callable[[np.ndarray], float], n: int, idx: np.ndarray) -> Value:
    """A statistic on all n items, with its 95% bootstrap interval over `idx` rows."""
    from rubric_compare import interval

    vals = [v for d in idx if not math.isnan(v := stat(d))]
    return stat(np.arange(n)), interval(vals)


def mean_rank_np(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.asarray((avg_ranks(a) + avg_ranks(b)) / 2)


def gain(m: np.ndarray, points: np.ndarray, ys: Sequence[np.ndarray], idx: np.ndarray) -> Value:
    """Change in ρ from points alone to points combined with `m` by mean rank, averaged
    over `ys`, with a paired bootstrap interval."""
    both = mean_rank_np(m, points)

    def stat(d: np.ndarray) -> float:
        return float(np.mean([spearman_np(both[d], y[d]) - spearman_np(points[d], y[d]) for y in ys]))

    return boot(stat, len(m), idx)


def _fmt(v: Value) -> str:
    x, ci = v
    if math.isnan(x):
        return "–"
    return f"{x:+.2f}" + (f" [{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else "")


# Running


async def run_stage2(spend_limit: float | None) -> tuple[str | None, Tally]:
    from outcomes import load_ineg
    from rubric import set_prompts

    confirm = set(set_prompts("ineg-confirm"))
    effort = {p: t for p, t in load_ineg().items() if p not in confirm}
    targets = sorted(effort)
    private = set(targets) - {r.target for r in our_rounds()}
    vocab = vocabulary()
    runner = Runner(spend_limit, private, run="embed-stage2")
    vecs: dict[tuple[str, bool, str, str], np.ndarray] = {}
    try:
        glosses_list = await limited(4, [
            functools.partial(runner.gloss, t, t in private) for t in targets])
        glosses = {t: g for t, g in zip(targets, glosses_list) if g is not None}
        runner.tally.missing += sum(len(targets) - len(glosses) for v in KEPT if v.text == "gloss")
        jobs: list[Callable[[], Awaitable[None]]] = []
        seen: set[tuple[str, bool, str, str]] = set()

        def add(key: tuple[str, bool, str, str], req: dict[str, Any], where: str, n: int = 1) -> None:
            if key in seen:
                return
            seen.add(key)

            async def job() -> None:
                v = await runner.embed_all(req, where, n)
                if v is not None:
                    vecs[key] = v

            jobs.append(job)

        for v in KEPT:
            for item in board_items(v.rep):
                add((v.space, v.typed, "board", f"{item.code}|{item.text}|{item.picture}"),
                    board_request(v.model, item, v.typed, {}, v.dims), "ours")
            for t in targets:
                where = "ineg" if t in private else "ours"
                add((v.space, v.typed, "prompt", t), query_request(v.model, t, v.typed, v.dims), where)
                if v.text == "gloss" and t in glosses:
                    add((v.space, v.typed, "gloss", t),
                        query_request(v.model, glosses[t], v.typed, v.dims), where)
                for w in content_words(t):
                    add((v.space, v.typed, "word", w), query_request(v.model, w, v.typed, v.dims), where)
            batches = vocab_batches(v.model, vocab)
            for i, b in enumerate(batches):
                add((v.space, v.typed, "vocab", str(i)), query_request(v.model, b, v.typed, v.dims),
                    "vocab", len(b))
            for i in BATCH_CHECK:
                w = batches[0][i]
                add((v.space, v.typed, "check", w), query_request(v.model, w, v.typed, v.dims), "vocab")
        await limited(16, jobs)
    finally:
        runner.probe.end()
    if runner.tally.missing or runner.tally.failed:
        return None, runner.tally
    return stage2_report(effort, targets, vecs, glosses, vocab), runner.tally


def batch_agreement(v: Variant, vecs: dict[tuple[str, bool, str, str], np.ndarray],
                    vocab: Sequence[str]) -> float:
    """The lowest cosine between a word's vector from the first vocabulary batch and
    the same word embedded alone (1.0 if batches keep order and content)."""
    first = vocab_batches(v.model, vocab)[0]
    batch = unit(vecs[(v.space, v.typed, "vocab", "0")])
    return min(float(batch[i] @ unit(vecs[(v.space, v.typed, "check", first[i])][0]))
               for i in BATCH_CHECK)


def variant_measures(v: Variant, targets: Sequence[str], vecs: dict[tuple[str, bool, str, str], np.ndarray],
                     vocab: Sequence[str]) -> dict[str, np.ndarray]:
    items = board_items(v.rep)
    board = Board(unit(np.stack([vecs[(v.space, v.typed, "board", f"{i.code}|{i.text}|{i.picture}")][0]
                                 for i in items])),
                  [i.code for i in items], code_order())
    nb = len(vocab_batches(v.model, vocab))
    vmat = unit(np.concatenate([vecs[(v.space, v.typed, "vocab", str(i))] for i in range(nb)]))
    row = {w: i for i, w in enumerate(vocab)}
    cols: dict[str, list[float]] = {m: [] for m in MEASURES}
    for t in targets:
        plain = vecs[(v.space, v.typed, "prompt", t)][0]
        q = vecs[(v.space, v.typed, v.text, t)][0]
        words = [vecs[(v.space, v.typed, "word", w)][0] for w in content_words(t)]
        for m, x in target_measures(q, plain, words, board, vmat, row.get(t.lower())).items():
            cols[m].append(x)
    return {m: np.array(xs) for m, xs in cols.items()}


def top_codes(v: Variant, t: str, vecs: dict[tuple[str, bool, str, str], np.ndarray], k: int = 5) -> list[str]:
    items = board_items(v.rep)
    b = np.stack([vecs[(v.space, v.typed, "board", f"{i.code}|{i.text}|{i.picture}")][0] for i in items])
    s = code_scores(vecs[(v.space, v.typed, v.text, t)], b, [i.code for i in items], code_order())[0]
    order = code_order()
    return [order[j] for j in np.argsort(-s)[:k]]


def stage2_report(effort: dict[str, Any], targets: Sequence[str],
                  vecs: dict[tuple[str, bool, str, str], np.ndarray], glosses: dict[str, str],
                  vocab: Sequence[str]) -> str:
    from rubric_compare import draws
    from sim_ineg import load_points

    n = len(targets)
    idx = np.array(draws(n))
    eff = [effort[t] for t in targets]
    people = {
        "guesses": np.array([np.mean(e.guess_ratios) for e in eff]),
        "steps": np.array([np.mean(e.step_ratios) for e in eff]),
        "markers + guesses": np.array([np.mean(e.effort_ratios) for e in eff]),
        "restarts": np.array([e.mean("restarts") for e in eff]),
        "(Yes) + near": np.array([e.mean("yes") + e.mean("near") for e in eff]),
    }
    y = (people["guesses"] + people["steps"]) / 2
    bands = np.array([e.band for e in eff])
    base = [baselines(t, e.band) for t, e in zip(targets, eff)]
    cols: dict[str, np.ndarray] = {b: np.array([x[b] for x in base]) for b in BASELINES}
    words_n = cols["word count"]
    checks = {v.name: batch_agreement(v, vecs, vocab) for v in KEPT}
    for v in KEPT:
        cols |= {f"{v.name}: {m}": x for m, x in variant_measures(v, targets, vecs, vocab).items()}

    points = load_points("ineg-sample")
    sample = [i for i, t in enumerate(targets) if t in points]
    sidx = np.array(draws(len(sample)))
    pts = np.array([points[targets[i]] for i in sample])
    sy = [people["guesses"][sample], people["steps"][sample]]

    def within_bands(x: np.ndarray) -> float:
        return float(np.mean([spearman_np(x[bands == b], y[bands == b]) for b in BAND_LEVEL]))

    def row(name: str, x: np.ndarray) -> tuple[str, float]:
        ok = ~np.isnan(x)
        if not ok.all():  # the band, for a target without one
            x, yy, wn = x[ok], y[ok], words_n[ok]
        else:
            yy, wn = y, words_n
        alone = boot(lambda d: spearman_np(x[d], yy[d]), len(x), idx if ok.all() else np.array(draws(len(x))))
        part = boot(lambda d: partial_spearman(x[d], yy[d], wn[d]), len(x),
                    idx if ok.all() else np.array(draws(len(x))))
        others = " | ".join(_fmt((spearman_np(x, people[h][ok]), None)) for h in PEOPLE)
        xs = cols[name][sample]
        g = gain(xs, pts, sy, sidx) if name != "designers' band" else (float("nan"), None)
        return (f"| {name} | {_fmt(alone)} | {_fmt(part)} | {_fmt((within_bands(cols[name]), None))}"
                f" | {others} | {_fmt((spearman_np(xs, (sy[0] + sy[1]) / 2), None))} | {_fmt(g)} |",
                alone[0])

    header = ("| Measure | ρ | partial ρ (word count) | within bands | " + " | ".join(PEOPLE)
              + " | ρ on sample | Δ with points |\n|---|" + "---|" * (len(PEOPLE) + 5))
    pts_rho = boot(lambda d: float(np.mean([spearman_np(pts[d], s[d]) for s in sy])), len(sample), sidx)
    lines = [
        "# Embedding similarity, stage 2: measures against people's effort",
        "",
        "Generated by `tools/embed_eval.py stage2` (see "
        "[docs/embedding-similarity.md](../../docs/embedding-similarity.md)). Explore set: "
        f"the {n} IneG targets not in `ineg-confirm`; statistics only. Every measure is "
        "oriented so that higher should mean harder (a negative ρ means the opposite "
        "direction held).",
        "",
        "**ρ:** Spearman with the mean of the guess and step ratios (each target's mean "
        "over its rounds, each round as a ratio to its game's median), with a 95% "
        "bootstrap interval over targets. **Partial ρ:** the same with word count "
        "regressed out. **Within bands:** the mean of ρ within Blue, Red, and Black. The "
        "five columns after it are ρ with each of people's measures alone (ratios for "
        "the first three; restarts and (Yes) + near-word guesses are means per round). "
        f"**On sample:** the {len(sample)} targets of `ineg-sample`, which have (c) points: "
        "ρ alone, and the change in ρ when the measure is combined with points by mean "
        "rank, over points alone, averaged over the guess and step ratios, with a paired "
        f"interval. Points alone on the sample: {_fmt(pts_rho)}.",
        "",
        f"Vectors at {eb.DIMENSIONS} dimensions. Composition and findability pick up to "
        f"{COMPOSE} icons greedily; findability counts the vocabulary words ({len(vocab)}: "
        f"wordfreq's {VOCAB_SIZE:,} most common English words, plain words only) closer to "
        "the composed clue than the prompt itself, as log(1 + count). Batch check (lowest "
        "cosine between a word in a batch and alone): "
        + ", ".join(f"{k} {c:.4f}" for k, c in checks.items()) + ".",
        "",
        "## Baselines",
        "",
        header,
    ]
    lines += [row(b, cols[b])[0] for b in BASELINES]
    best: tuple[float, str] = (-2.0, "")
    for v in KEPT:
        lines += ["", f"## {v.name}", "", header]
        for m, (fam, _) in MEASURES.items():
            text, r = row(f"{v.name}: {m}", cols[f"{v.name}: {m}"])
            lines.append(text.replace(f"| {v.name}: ", f"| {fam}: ", 1))
            best = max(best, (r, f"{v.name}: {m}"))
    write_disagreements(best[1], targets, cols[best[1]], y, effort, vecs, glosses)
    return "\n".join(lines) + "\n"


def write_disagreements(name: str, targets: Sequence[str], x: np.ndarray, y: np.ndarray,
                        effort: dict[str, Any], vecs: dict[tuple[str, bool, str, str], np.ndarray],
                        glosses: dict[str, str], k: int = 12) -> None:
    """Private: the targets where the best measure and people disagree most by rank,
    with the measure's top icons and the icons people placed first."""
    meanings = icon_meanings()
    v = next(v for v in KEPT if name.startswith(v.name + ":"))
    gap = avg_ranks(x) - avg_ranks(y)  # positive: the measure says harder than people found
    lines = [f"# Stage 2 disagreements: {name}", "",
             "Private (IneG targets). Rank gap = measure rank − people's rank (of "
             f"{len(targets)}).", ""]
    for title, sel in (("Measure says hard, people found it easy", np.argsort(-gap)[:k]),
                       ("Measure says easy, people found it hard", np.argsort(gap)[:k])):
        lines += [f"## {title}", ""]
        for i in sel:
            t = targets[int(i)]
            firsts = Counter(c for r in effort[t].rounds for c in r.first_step).most_common(5)
            lines += [
                f"- **{t}** ({effort[t].band}; gap {gap[i]:+.0f}; effort {y[i]:.2f})",
                f"  - gloss: {glosses.get(t, '–')}",
                "  - top icons: " + "; ".join(f"{c} ({meanings.get(c, c)[:40]})" for c in top_codes(v, t, vecs)),
                "  - people's first step: " + "; ".join(f"{c}×{n}" for c, n in firsts),
            ]
        lines.append("")
    DISAGREE.parent.mkdir(parents=True, exist_ok=True)
    DISAGREE.write_text("\n".join(lines), encoding="utf-8")


def cmd_stage2(spend_limit: float | None) -> int:
    from llmemo import InsufficientCredit, SpendLimitExceeded, UsageLimitReached

    if os.environ.get("LLMEMO_MODE") == "record" and not spend_limit:
        print("error: recording needs --spend-limit (US dollars)")
        return 1
    try:
        text, tally = asyncio.run(run_stage2(spend_limit))
    except (InsufficientCredit, UsageLimitReached, SpendLimitExceeded) as e:
        print(f"stopped: {type(e).__name__}: {e}. Rerun later; everything recorded replays.")
        return 2
    if text is None:
        print(f"not complete: {tally.missing} calls not in the cache, {tally.failed} failed."
              " To record, set LLMEMO_MODE=record on this one command and pass --spend-limit.")
        return 1
    REPORT2.parent.mkdir(parents=True, exist_ok=True)
    REPORT2.write_text(text, encoding="utf-8")
    print(f"wrote {REPORT2.relative_to(ROOT)} and {DISAGREE.relative_to(ROOT)} (private)")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_ in (("stage1", "rank the board for each played round"),
                        ("stage2", "measures against people's effort on the explore set")):
        s = sub.add_parser(name, help=help_)
        s.add_argument("--spend-limit", type=float, default=None)
    args = p.parse_args(argv)
    return (cmd_stage1 if args.cmd == "stage1" else cmd_stage2)(args.spend_limit)


if __name__ == "__main__":
    sys.exit(main())
