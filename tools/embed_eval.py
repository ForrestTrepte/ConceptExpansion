"""Stage 1 of docs/embedding-similarity.md: does each embedding space rank the icons
people placed near the top?

For each played round, every board code (106 icons and 12 colors) is ranked by its
similarity to the target, and the report gives where the icons people used land:
recall of the first step's icons in the top 5 and top 10, and the reciprocal rank of
the first Main Concept icon. An icon-popularity baseline (the icons most used in other
targets' rounds) is reported beside them. Nothing here looks at effort.

    uv run python tools/embed_eval.py stage1            # replay; lists missing calls
    LLMEMO_MODE=record uv run python tools/embed_eval.py stage1 --spend-limit 1.5

IneG targets (all but `ineg-confirm`, which stays fresh for stage 4) and their glosses
go only to the private cache, and the committed report gives statistics only.
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import os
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


def query_request(model: str, text: str, typed: bool,
                  dims: int | None = eb.DIMENSIONS) -> dict[str, Any]:
    if typed and model == "qwen":
        return eb.request(model, QWEN_INSTRUCT + text, dimensions=dims)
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
    """Embeds and glosses through four caches: ours and the private IneG one, for
    embeddings (OpenRouter) and glosses (Claude CLI). One spend limit covers them all."""

    def __init__(self, spend_limit: float | None, private: set[str]) -> None:
        from llmemo import Cache, ClaudeCli, Ledger, SpendLimit, git_code_version
        from simplay import UsageProbe

        self.private = private  # texts that are IneG targets or their glosses
        limit = SpendLimit(spend_limit) if spend_limit else None
        self.ours = eb.Embedder(spend_limit=limit, run="embed-stage1", failures="discard")
        self.ineg = eb.Embedder(PRIVATE_CACHE, spend_limit=limit, run="embed-stage1",
                                failures="discard")
        self.claude = ClaudeCli()
        ledger = Ledger(eb.LEDGER_DIR)
        self.probe = UsageProbe(self.claude, ledger, "embed stage1")
        self.probe.spend_limit = limit

        def gloss_cache(root: Path) -> Cache:
            return Cache(root, mode="replay", failures="discard", spend_limit=limit,
                         ledger=ledger, code_version=git_code_version(ROOT),
                         tags={"run": "embed-stage1"}, before_record=self.probe.before_record,
                         log_calls="misses")

        self.gloss_ours, self.gloss_ineg = gloss_cache(GLOSS_CACHE), gloss_cache(PRIVATE_CACHE)
        self.tally = Tally()

    async def embed(self, req: dict[str, Any], private: bool) -> np.ndarray | None:
        from llmemo import BackendError, CacheMiss, InsufficientCredit, UsageLimitReached

        try:
            vecs = await (self.ineg if private else self.ours).aembed(req)
        except CacheMiss:
            self.tally.missing += 1
            return None
        except (InsufficientCredit, UsageLimitReached):
            raise
        except BackendError:
            self.tally.failed += 1
            return None
        return np.asarray(vecs[0], dtype=np.float32)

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


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stage1", help="rank the board for each played round")
    s.add_argument("--spend-limit", type=float, default=None)
    args = p.parse_args(argv)
    return cmd_stage1(args.spend_limit)


if __name__ == "__main__":
    sys.exit(main())
