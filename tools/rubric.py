#!/usr/bin/env python3
"""Score prompts with the clueability rubric (docs/prompt-guidelines.md) through llmemo.

    uv run python tools/rubric.py preview "Cash cow" [--phase screen|rank]  # print the request
    uv run python tools/rubric.py score played --phase rank   # score a set (replays from the cache)
    uv run python tools/rubric.py all                         # replay every run, rewrite outcomes
    uv run python tools/rubric.py eval played                 # check the scores against play
    uv run python tools/rubric.py formulas 35a52d0            # other points formulas, level cuts
    uv run python tools/rubric.py models ineg-sample sol luna  # other models (rubric-models.md)
    uv run python tools/rubric.py outcomes                    # write the outcome tables

Sets: `played` (prompts with human guessers in playtests/), `pilot` (5 of them),
`ineg-trial` (20 IneG/concept targets, the first of `ineg-sample`), `ineg-sample`
(about 100 targets, a third per band), `ineg-confirm` (the next 100 in the same order,
fresh targets for confirming a finding), `ineg` (all of them),
and `pool` (every prompt in data/prompts.csv that isn't rejected).

Phases: `screen` (Sonnet, low effort, 1 sample: gates, D1, D2 ratings, D3) and `rank`
(Opus, high effort, 3 samples: the full rubric). Code computes G4, points, level, and
quality, and checks every grid code, retrying invalid replies.

Each request is the game rules, the rubric (from "Clueability rubric" through "Levels
in practice"), the `list` board reference, and the phase's instructions as the system
text, and only the prompt as the message. The rubric and board docs are read at a
pinned git revision (`docs_rev` in the run file), so old runs keep replaying after the
docs change. Recording refuses uncommitted changes to those docs.

Our prompts use `sim-playtests/cache/` and write `rubric/runs/<set>-<phase>-<rev>.json`
and `.md`. IneG sets use `private/ineg-concept/cache/` and
`private/ineg-concept/rubric/`, and their labels and tags never name a prompt. To
record, set `LLMEMO_MODE=record` on one command and pass `--spend-limit`.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
import unicodedata
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from notation import NotationError, normalize_code
from outcomes import LEVELS, PROMPTS_CSV

ROOT = Path(__file__).resolve().parent.parent
TEXTS = Path(__file__).resolve().parent / "rubric_prompts"
RULES = Path(__file__).resolve().parent / "sim_prompts" / "rules.md"
GUIDELINES = "docs/prompt-guidelines.md"
BOARD_ICONS = "docs/board-icons.md"
PICTURED = "docs/pictured-elements.md"
DOCS = (GUIDELINES, BOARD_ICONS, PICTURED)

RUBRIC_DIR = ROOT / "rubric"
CACHE_DIR = ROOT / "sim-playtests" / "cache"
PRIVATE = ROOT / "private" / "ineg-concept"
INEG_RUBRIC_DIR = PRIVATE / "rubric"
INEG_CACHE_DIR = PRIVATE / "cache"

MAX_ATTEMPTS = 3
MAX_LENGTH = 24  # G4
MAX_GUESS = 40  # first_guess: one guess, not a sentence
SETS = ("played", "pilot", "ineg-trial", "ineg-sample", "ineg-confirm", "ineg-explore", "ineg",
        "pool")
# The pilot: played prompts of different kinds and results that the rubric doesn't name.
PILOT = ("Lego", "Drone", "Hospital", "Sloth", "Rat race")
INEG_SAMPLE_PER_BAND = {"Blue": 33, "Red": 33, "Black": 34}
# The trial: the first targets of each band in the sample's order, so it's a subset of
# the sample, and its calls replay when the sample is scored.
INEG_TRIAL_PER_BAND = {"Blue": 7, "Red": 7, "Black": 6}


@dataclass(frozen=True)
class Phase:
    name: str
    model: str
    effort: str
    samples: int


PHASES = {
    "screen": Phase("screen", "claude-sonnet-5-5", "low", 1),
    "rank": Phase("rank", "claude-opus-5-5", "high", 3),
}


@dataclass(frozen=True)
class Model:
    """A model for the rank phase other than its default (docs/rubric-models.md). `name`
    goes into run names. OpenRouter models set `max_tokens`, since OpenRouter reserves
    credit for it; `batch` sends them through the Batch API (about half price, replies
    in minutes to hours)."""

    name: str
    backend: str  # "claude-cli" or "openrouter"
    model: str
    effort: str
    max_tokens: int | None = None
    batch: bool = False


_STRONG_TOKENS = 12000
_CHEAP_TOKENS = 8000
MODELS = {m.name: m for m in (
    # Claude, on the Pro plan. `opus` is the rank phase's own model: its runs share the
    # default run's calls but are written under their own name (e.g. with more samples).
    Model("opus", "claude-cli", "claude-opus-5-5", "high"),
    Model("sonnet-low", "claude-cli", "claude-sonnet-5-5", "low"),
    Model("haiku-low", "claude-cli", "claude-haiku-5-5", "low"),
    # For improvement (strong models).
    Model("astra", "openrouter", "openai/gpt-6.3-astra", "medium", _STRONG_TOKENS, True),
    Model("sol", "openrouter", "openai/gpt-6.2-sol", "high", _STRONG_TOKENS, True),
    Model("argon", "openrouter", "google/gemini-4-argon", "high", _STRONG_TOKENS, True),
    Model("hydrogen", "openrouter", "google/gemini-4-hydrogen", "high", _STRONG_TOKENS, True),
    # For the screen (cheap models). Gemma has no batch endpoint.
    Model("luna", "openrouter", "openai/gpt-6-luna", "medium", _CHEAP_TOKENS, True),
    Model("terra", "openrouter", "openai/gpt-6.1-terra", "medium", _CHEAP_TOKENS, True),
    Model("flash-lite", "openrouter", "google/gemini-3.5-flash-lite", "medium", _CHEAP_TOKENS, True),
    Model("flash", "openrouter", "google/gemini-3.8-flash", "medium", _CHEAP_TOKENS, True),
    Model("gemma", "openrouter", "google/gemma-4-31b-it", "medium", _CHEAP_TOKENS),
    Model("deepseek-flash", "openrouter", "deepseek/deepseek-v4.1-flash", "medium",
          _CHEAP_TOKENS, True),
    # On ineg-sample a third of its replies spent all 8000 tokens reasoning.
    Model("deepseek-flash-16k", "openrouter", "deepseek/deepseek-v4.1-flash", "medium",
          16000, True),
)}
OPENROUTER_TIMEOUT_S = 300  # whole call, for models not batched (high effort is slow)


# Docs at a revision -------------------------------------------------------------------


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout


def docs_rev() -> str:
    """The last commit that changed any of the docs the requests are built from."""
    return git("rev-list", "-1", "HEAD", "--", *DOCS).strip()


def dirty_docs() -> list[str]:
    return [line[3:] for line in git("status", "--porcelain", "--", *DOCS).splitlines()]


@dataclass(frozen=True)
class Docs:
    rev: str
    guidelines: str
    board_icons: str
    pictured: str


def load_docs(rev: str) -> Docs:
    return Docs(rev, *(git("show", f"{rev}:{path}") for path in DOCS))


def section(text: str, start: str, stop: str) -> str:
    """The part of a Markdown doc from heading `start` up to heading `stop`. Raises
    ValueError if either is missing, so a renamed heading can't change the request."""
    i = text.index(f"\n{start}\n")
    j = text.index(f"\n{stop}\n", i)
    return text[i:j].strip() + "\n"


def rubric_text(guidelines: str) -> str:
    """The rubric as sent: "Clueability rubric" through "Levels in practice"."""
    return section(guidelines, "## Clueability rubric", "## Good prompt types")


def system_parts(docs: Docs, phase: str) -> list[str]:
    """llmemo stores each part once and joins them with nothing between, so each part
    ends with a blank line."""
    from board import reference_list

    parts = [
        RULES.read_text(encoding="utf-8"),
        "# Clueability rubric (from the project's prompt guidelines)\n\n"
        + rubric_text(docs.guidelines).split("\n", 1)[1].lstrip(),
        reference_list(docs.board_icons, docs.pictured),
        (TEXTS / f"{phase}.md").read_text(encoding="utf-8"),
    ]
    return [p.rstrip("\n") + "\n\n" for p in parts]


# Requests -----------------------------------------------------------------------------

_STR = {"type": "string"}
_BOOL = {"type": "boolean"}
_CODES = {"type": "array", "items": _STR}
_RATING = {"type": "string", "enum": ["direct", "built", "far", "none"]}
_GATES = {
    "g1_recognition": {"type": "integer", "minimum": 0, "maximum": 5},
    "g2_durable": _BOOL,
    "g3_family_friendly": _BOOL,
    "g6_pictured": _BOOL,
    "g6_icon": _STR,
}
_TAIL = {
    "one_icon_gives_away": _BOOL,
    "level": {"type": "string", "enum": list(LEVELS)},
}


def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


SCHEMAS: dict[str, dict[str, Any]] = {
    "screen": _obj({
        **_GATES,
        "main_concept": _STR,
        "d1_foothold": {"type": "integer", "minimum": 0, "maximum": 3},
        "d2_parts": {"type": "array", "minItems": 1,
                     "items": _obj({"part": _STR, "rating": _RATING})},
        "d3_exact_wording": {"type": "integer", "minimum": 0, "maximum": 1},
        **_TAIL,
    }),
    "rank": _obj({
        **_GATES,
        "route": _obj({"main_concept": _STR, "supporting": _CODES, "plan": _STR}),
        "d1_foothold": {"type": "integer", "minimum": 0, "maximum": 3},
        "d2_parts": {"type": "array", "minItems": 1,
                     "items": _obj({"part": _STR, "rating": _RATING, "icons": _CODES})},
        "d3_exact_wording": {"type": "integer", "minimum": 0, "maximum": 1},
        "d4_neighbors": {"type": "array", "minItems": 1, "maxItems": 3,
                         "items": _obj({"neighbor": _STR, "separating_icons": _CODES})},
        "q1_routes": {"type": "integer", "minimum": 1},
        "q2_aha_neighbor": _BOOL,
        "q3_picture_play": _BOOL,
        "q4_new_angle": _BOOL,
        "one_icon_gives_away": _BOOL,
        "first_guess": _STR,
        "level": _TAIL["level"],
    }),
}


def loosened(schema: dict[str, Any]) -> dict[str, Any]:
    """The schema without `minItems`, `maxItems`, `minimum`, and `maximum`, at any depth:
    strict JSON-schema modes don't support them on every provider. `parse_reply` still
    checks them and retries a reply outside them."""
    if isinstance(schema, dict):
        return {k: loosened(v) for k, v in schema.items()
                if k not in ("minItems", "maxItems", "minimum", "maximum")}
    if isinstance(schema, list):
        return [loosened(v) for v in schema]
    return schema


def request(docs: Docs, phase: str, prompt: str, *, error: str = "",
            model: Model | None = None) -> dict[str, Any]:
    """A rubric request. With `model`, for that model (rank phase only); an OpenRouter
    model gets the same system text and message as a chat request."""
    from llmemo import ClaudeCli

    p = PHASES[phase]
    message = f"Prompt: {prompt}"
    if error:
        message += f"\n\nYour last reply was rejected: {error}. Reply again."
    if model is None or model.backend == "claude-cli":
        name, effort = (p.model, p.effort) if model is None else (model.model, model.effort)
        return ClaudeCli.request(name, message, system=system_parts(docs, phase),
                                 json_schema=SCHEMAS[phase], effort=effort)
    from simplay import Role, openrouter_request

    role = Role(model.model, model.effort, "openrouter", model.max_tokens)
    return openrouter_request(role, system_parts(docs, phase), message, loosened(SCHEMAS[phase]))


# Replies and scores -------------------------------------------------------------------


class Invalid(ValueError):
    pass


def _code(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise Invalid(f"{where} must be a grid code or color name")
    try:
        return normalize_code(value.strip())
    except NotationError:
        raise Invalid(f"{where}: {value!r} isn't a grid code (A1–H14) or color name") from None


def _codes(value: object, where: str) -> list[str]:
    if not isinstance(value, list):
        raise Invalid(f"{where} must be a list of codes")
    return [_code(v, f"{where}[{i}]") for i, v in enumerate(value)]


def _int(r: dict[str, Any], key: str, lo: int, hi: int) -> int:
    v = r.get(key)
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        raise Invalid(f"{key} must be an integer from {lo} to {hi}")
    return v


def _bool(r: dict[str, Any], key: str) -> bool:
    v = r.get(key)
    if not isinstance(v, bool):
        raise Invalid(f"{key} must be true or false")
    return v


def parse_reply(reply: object, phase: str) -> dict[str, Any]:
    """The reply with codes normalized, or Invalid saying what to fix."""
    if not isinstance(reply, dict):
        raise Invalid("expected a JSON object")
    r = reply
    out: dict[str, Any] = {
        "g1_recognition": _int(r, "g1_recognition", 0, 5),
        "g2_durable": _bool(r, "g2_durable"),
        "g3_family_friendly": _bool(r, "g3_family_friendly"),
        "g6_pictured": _bool(r, "g6_pictured"),
    }
    out["g6_icon"] = _code(r.get("g6_icon"), "g6_icon") if out["g6_pictured"] else ""
    if phase == "rank":
        route = r.get("route")
        if not isinstance(route, dict) or not isinstance(route.get("plan"), str):
            raise Invalid("route must have main_concept, supporting, and plan")
        out["route"] = {
            "main_concept": _code(route.get("main_concept"), "route.main_concept"),
            "supporting": _codes(route.get("supporting"), "route.supporting"),
            "plan": route["plan"],
        }
    else:
        out["main_concept"] = _code(r.get("main_concept"), "main_concept")
    out["d1_foothold"] = _int(r, "d1_foothold", 0, 3)
    parts = r.get("d2_parts")
    if not isinstance(parts, list) or not parts:
        raise Invalid("d2_parts must list at least one part")
    out["d2_parts"] = []
    for i, p in enumerate(parts):
        if not isinstance(p, dict) or not isinstance(p.get("part"), str):
            raise Invalid(f"d2_parts[{i}] must have a part and a rating")
        rating = p.get("rating")
        if rating not in ("direct", "built", "far", "none"):
            raise Invalid(f"d2_parts[{i}].rating must be direct, built, far, or none")
        part: dict[str, Any] = {"part": p["part"], "rating": rating}
        if phase == "rank":
            part["icons"] = _codes(p.get("icons"), f"d2_parts[{i}].icons")
            if rating != "none" and not part["icons"]:
                raise Invalid(f"d2_parts[{i}] is {rating}, so name the icons the route uses for it")
        out["d2_parts"].append(part)
    out["d3_exact_wording"] = _int(r, "d3_exact_wording", 0, 1)
    if phase == "rank":
        neighbors = r.get("d4_neighbors")
        if not isinstance(neighbors, list) or not 1 <= len(neighbors) <= 3:
            raise Invalid("d4_neighbors must list 1 to 3 neighbors")
        out["d4_neighbors"] = []
        for i, n in enumerate(neighbors):
            if not isinstance(n, dict) or not isinstance(n.get("neighbor"), str):
                raise Invalid(f"d4_neighbors[{i}] must have a neighbor and separating_icons")
            out["d4_neighbors"].append({
                "neighbor": n["neighbor"],
                "separating_icons": _codes(n.get("separating_icons"),
                                           f"d4_neighbors[{i}].separating_icons"),
            })
        q1 = r.get("q1_routes")
        if not isinstance(q1, int) or isinstance(q1, bool) or q1 < 1:
            raise Invalid("q1_routes must be an integer of at least 1")
        out["q1_routes"] = q1
        for key in ("q2_aha_neighbor", "q3_picture_play", "q4_new_angle"):
            out[key] = _bool(r, key)
        guess = r.get("first_guess")
        if not isinstance(guess, str) or not guess.strip():
            raise Invalid("first_guess must be a guess")
        if len(guess) > MAX_GUESS or re.search(r"[/(;]| then ", guess):
            raise Invalid(f"first_guess must be one guess, as a player would say it, not"
                          f" {guess!r}: no explanation or alternatives")
        out["first_guess"] = guess.strip()
    out["one_icon_gives_away"] = _bool(r, "one_icon_gives_away")
    if r.get("level") not in LEVELS:
        raise Invalid(f"level must be one of: {', '.join(LEVELS)}")
    out["level"] = r["level"]
    return out


# The fewest points for medium and for hard. Since 2026-12-16 easy is 0 points only (the
# rubric text the model reads still says 0–1, so its own level keeps the old cuts):
# fit on stored replies, see rubric/compare/formulas-35a52d0.md.
CUTS = (1, 4)
TOO_HARD_POINTS = 6


def level_of(points: float, *, too_easy: bool, too_hard: bool,
             cuts: tuple[int, int] = CUTS) -> str:
    if too_easy:
        return "too easy"
    if too_hard or points >= TOO_HARD_POINTS:
        return "too hard"
    return "hard" if points >= cuts[1] else "medium" if points >= cuts[0] else "easy"


def compute(score: dict[str, Any], prompt: str) -> dict[str, Any]:
    """What code works out from a parsed reply: gate failures (G4 included), part
    counts, difficulty points, level, and quality (rank only). The screen has no D4, so
    its points leave out neighbors and are a lower bound."""
    ratings = [p["rating"] for p in score["d2_parts"]]
    built, far, none = (ratings.count(k) for k in ("built", "far", "none"))
    open_neighbors = sum(not n["separating_icons"] for n in score.get("d4_neighbors", []))
    points = (3 - score["d1_foothold"]) + built + 3 * far + score["d3_exact_wording"] + open_neighbors
    too_easy = score["one_icon_gives_away"] or score["g6_pictured"]
    level = level_of(points, too_easy=too_easy, too_hard=score["d1_foothold"] == 0 or none > 0)
    gates = []
    g1 = score["g1_recognition"]
    if g1 < 3 or (g1 < 4 and level != "hard"):  # 3 of 5 is enough only for Black
        gates.append("G1")
    if not score["g2_durable"]:
        gates.append("G2")
    if not score["g3_family_friendly"]:
        gates.append("G3")
    if len(prompt) > MAX_LENGTH:
        gates.append("G4")
    if score["g6_pictured"]:
        gates.append("G6")
    out: dict[str, Any] = {"built": built, "far": far, "none": none, "points": points,
                           "level": level, "gates_failed": gates}
    if "d4_neighbors" in score:
        out["open_neighbors"] = open_neighbors
        out["quality"] = (min(score["q1_routes"], 3) + score["q2_aha_neighbor"]
                          + score["q3_picture_play"] + score["q4_new_angle"])
    return out


def median_level(levels: Sequence[str]) -> str:
    ranks = sorted(LEVELS.index(lv) for lv in levels)
    return LEVELS[ranks[(len(ranks) - 1) // 2]]


def summarize(prompt: str, samples: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Across samples: the median level (computed and the model's own), mean points,
    the spread of levels, and the gates most samples failed."""
    ok = [s for s in samples if s.get("score")]
    if not ok:
        return {"prompt": prompt, "error": True}
    computed = [s["computed"] for s in ok]
    levels = [c["level"] for c in computed]
    ranks = [LEVELS.index(lv) for lv in levels]
    gates = sorted({g for c in computed for g in c["gates_failed"]
                    if sum(g in c2["gates_failed"] for c2 in computed) * 2 > len(computed)})
    out: dict[str, Any] = {
        "prompt": prompt,
        "level": median_level(levels),
        "model_level": median_level([s["score"]["level"] for s in ok]),
        "levels": levels,
        "spread": max(ranks) - min(ranks),
        "points": round(statistics.mean(c["points"] for c in computed), 2),
        "gates_failed": gates,
    }
    if "quality" in computed[0]:
        out["quality"] = round(statistics.mean(c["quality"] for c in computed), 2)
    return out


def match_text(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def named_in(text: str, prompts: Sequence[str]) -> list[str]:
    """Prompts that appear in `text` as a whole word or phrase, ignoring case and
    accents (prompt-pipeline.md, "Prompts named in the rubric text")."""
    hay = match_text(text)
    return [p for p in prompts
            if re.search(r"(?<![a-z0-9])" + re.escape(match_text(p)) + r"(?![a-z0-9])", hay)]


# Sets ---------------------------------------------------------------------------------


def is_ineg(set_name: str) -> bool:
    return set_name.startswith("ineg")


def ineg_sample(targets: dict[str, Any], per_band: dict[str, int] = INEG_SAMPLE_PER_BAND,
                skip: dict[str, int] | None = None) -> list[str]:
    """A fixed sample, a third per band, from targets played at least twice (their
    effort averages over more rounds), in an order set by a hash of the prompt. A
    smaller `per_band` gives a subset of a larger one; `skip` starts each band after
    that many, so `ineg-confirm` (skipping `ineg-sample`) shares no target with it."""
    out = []
    for band, n in per_band.items():
        pool = [p for p, t in targets.items() if t.band == band and len(t.rounds) >= 2]
        pool.sort(key=lambda p: hashlib.sha256(p.encode()).hexdigest())
        start = (skip or {}).get(band, 0)
        if start + n > len(pool):
            raise ValueError(f"only {len(pool)} {band} targets played twice; need {start + n}")
        out += sorted(pool[start:start + n])
    return out


def set_prompts(set_name: str) -> list[str]:
    if set_name in ("played", "pilot"):
        from playtest_logs import human_guessed

        played = list(human_guessed())
        if set_name == "played":
            return played
        missing = [p for p in PILOT if p not in played]
        if missing:
            raise ValueError(f"pilot prompts not played: {missing}")
        return list(PILOT)
    if set_name in ("ineg", "ineg-sample", "ineg-trial", "ineg-confirm", "ineg-explore"):
        from outcomes import load_ineg

        targets = load_ineg()
        if set_name == "ineg":
            return sorted(targets)
        if set_name == "ineg-explore":  # everything outside ineg-confirm
            confirm = set(ineg_sample(targets, INEG_SAMPLE_PER_BAND, skip=INEG_SAMPLE_PER_BAND))
            return sorted(p for p in targets if p not in confirm)
        if set_name == "ineg-confirm":
            return ineg_sample(targets, INEG_SAMPLE_PER_BAND, skip=INEG_SAMPLE_PER_BAND)
        return ineg_sample(targets, INEG_TRIAL_PER_BAND if set_name == "ineg-trial" else INEG_SAMPLE_PER_BAND)
    if set_name == "pool":
        with PROMPTS_CSV.open(newline="", encoding="utf-8") as f:
            return [r["prompt"] for r in csv.DictReader(f) if r["status"] not in ("rejected", "example")]
    raise ValueError(f"set must be one of {', '.join(SETS)}, not {set_name!r}")


# Running ------------------------------------------------------------------------------

# (request, sample, attempt) -> the structured reply (None if there was none)
Ask = Callable[[dict[str, Any], int, int], Awaitable[object]]


async def score_prompt(ask: Ask, docs: Docs, phase: str, prompt: str, sample: int,
                       model: Model | None = None) -> dict[str, Any]:
    """One sample: ask until the reply is valid, at most MAX_ATTEMPTS times, telling the
    model why its last reply was rejected."""
    from llmemo import BackendError, InsufficientCredit, UsageLimitReached

    invalid: list[str] = []
    error = ""
    for attempt in range(MAX_ATTEMPTS):
        try:
            reply = await ask(request(docs, phase, prompt, error=error, model=model), sample,
                              attempt)
        except (UsageLimitReached, InsufficientCredit):
            raise
        except BackendError as e:
            invalid.append(f"backend: {e}")
            continue
        try:
            score = parse_reply(reply, phase)
        except Invalid as e:
            error = str(e)
            invalid.append(error)
            continue
        return {"sample": sample, "score": score, "computed": compute(score, prompt),
                "invalid": invalid}
    return {"sample": sample, "score": None, "computed": None, "invalid": invalid}


def run_id(set_name: str, phase: str, rev: str, model: str | None = None) -> str:
    """`<set>-<phase>-<rev>`, plus `-<model>` for a model from MODELS."""
    return f"{set_name}-{phase}-{rev[:7]}" + (f"-{model}" if model else "")


def runs_dir(set_name: str) -> Path:
    return (INEG_RUBRIC_DIR if is_ineg(set_name) else RUBRIC_DIR) / "runs"


async def score_set(
    set_name: str, phase: str, prompts: Sequence[str], docs: Docs, *,
    spend_limit: float = 0.0, concurrency: int = 3, samples: int | None = None,
    model: Model | None = None,
) -> tuple[dict[str, Any], Any]:
    """Score every prompt with `samples` samples each (the phase's default if None);
    returns the run (as written to the runs folder) and the cache's totals. Sample k
    is the same call whatever the count, so a later run with more samples replays the
    first ones."""
    from llmemo import (BackendError, Cache, ClaudeCli, Ledger, OpenRouter, OpenRouterBatch, Result,
                        git_code_version)
    from simplay import UsageProbe, in_daemon_thread

    rid = run_id(set_name, phase, docs.rev, model.name if model else None)
    entries: set[str] = set()
    usage: dict[str, Any] = {"calls": 0, "cost_usd": 0.0}
    costs: list[float] = []  # summed once at the end: calls finish in any order
    tokens: dict[str, int] = {}

    def used(result: Result) -> None:
        entries.add(result.entry_id)

    claude = ClaudeCli()
    ledger = Ledger(ROOT / "llm-spend")
    probe = UsageProbe(claude, ledger, f"rubric {rid}")  # names the set, never a prompt
    cache = Cache(
        INEG_CACHE_DIR if is_ineg(set_name) else CACHE_DIR,
        mode="replay",  # LLMEMO_MODE=record overrides this for one command
        failures="replay",
        spend_limit=spend_limit,
        ledger=ledger,
        code_version=git_code_version(ROOT),
        tags={"run": rid},  # names the set, never a prompt
        on_entry_used=used,
        before_record=probe.before_record,
        log_calls="misses",
    )
    probe.spend_limit = cache.spend_limit
    sem = asyncio.Semaphore(concurrency)
    backend: Callable[[Any], Awaitable[Any]] = claude.acall
    if model is not None and model.backend == "openrouter":
        if model.batch:
            backend = OpenRouterBatch().acall
        else:
            openrouter = OpenRouter(timeout_s=OPENROUTER_TIMEOUT_S)

            async def direct(req: Any) -> Any:
                """A hard limit on the whole call; some providers trickle replies."""
                try:
                    return await asyncio.wait_for(in_daemon_thread(openrouter, req),
                                                  OPENROUTER_TIMEOUT_S)
                except TimeoutError:
                    raise BackendError("timeout", f"no reply within {OPENROUTER_TIMEOUT_S} s") from None

            backend = direct

    async def ask(req: dict[str, Any], sample: int, attempt: int) -> object:
        from simplay import structured

        result = await cache.acall(req, backend, label=f"rubric-{phase}",
                                   variant=f"sample-{sample}", attempt=attempt)
        meta = result.meta
        usage["calls"] += 1
        if isinstance(meta.get("costUsd"), (int, float)):
            costs.append(meta["costUsd"])
        for k, v in (meta.get("usage") or {}).items():
            if isinstance(v, int):
                tokens[k] = tokens.get(k, 0) + v
        return structured(result.reply)

    async def one(prompt: str, sample: int) -> dict[str, Any]:
        async with sem:
            return await score_prompt(ask, docs, phase, prompt, sample, model)

    samples = samples or PHASES[phase].samples
    try:
        done = await asyncio.gather(*(one(p, s) for p in prompts for s in range(1, samples + 1)))
    finally:
        probe.end()
    usage["cost_usd"] = round(math.fsum(costs), 6)  # exact sum, the same in any order
    results = []
    for i, p in enumerate(prompts):
        mine = list(done[i * samples:(i + 1) * samples])
        results.append({"prompt": p, "summary": summarize(p, mine), "samples": mine})
    rubric = rubric_text(docs.guidelines)
    run = {
        "id": rid,
        "set": set_name,
        "phase": phase,
        "model": model.model if model else PHASES[phase].model,
        "effort": model.effort if model else PHASES[phase].effort,
        **({"model_name": model.name, "backend": model.backend, "batch": model.batch}
           if model else {}),
        "samples": samples,
        "docs_rev": docs.rev,
        "prompts": list(prompts),
        "named_in_rubric": named_in(rubric, prompts),
        "usage": {**usage, "tokens": tokens},
        "results": results,
        "entries": sorted(entries),
    }
    return run, cache.stats.total


def run_markdown(run: dict[str, Any]) -> str:
    rank = run["phase"] == "rank"
    named = set(run["named_in_rubric"])
    out = [
        f"# Rubric run: {run['id']}",
        "",
        "Generated by `tools/rubric.py` from the llmemo cache. Contains answers.",
        "",
        f"- Set: {run['set']} · phase {run['phase']} · {run['model']} (effort {run['effort']})"
        f" · {run['samples']} sample(s) per prompt",
        f"- Docs revision: {run['docs_rev']}",
        f"- Usage: {run['usage']['calls']} calls, ${run['usage']['cost_usd']:.2f} API-equivalent",
        "- \\* named in the rubric text (a sanity check, not evidence)",
        "",
        "| Prompt | Level | Model's level | Samples | Points | "
        + ("Quality | Main Concept | First guess | " if rank else "Main Concept | ")
        + "Gates failed |",
        "|---|---|---|---|---|" + ("---|---|---|" if rank else "---|") + "---|",
    ]
    for r in run["results"]:
        s = r["summary"]
        star = "\\*" if r["prompt"] in named else ""
        if s.get("error"):
            out.append(f"| {r['prompt']}{star} | (no valid reply) |")
            continue
        first = next(x["score"] for x in r["samples"] if x["score"])
        main = first["route"]["main_concept"] if rank else first["main_concept"]
        row = (f"| {r['prompt']}{star} | {s['level']} | {s['model_level']} |"
               f" {', '.join(s['levels'])} | {s['points']} |")
        if rank:
            row += f" {s['quality']} | {main} | {first['first_guess']} |"
        else:
            row += f" {main} |"
        out.append(row + f" {', '.join(s['gates_failed'])} |")
    retried = sum(len(x["invalid"]) for r in run["results"] for x in r["samples"])
    out += ["", f"Invalid replies retried: {retried}", ""]
    return "\n".join(out)


def write_run(run: dict[str, Any]) -> Path:
    d = runs_dir(run["set"])
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{run['id']}.json"
    path.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / f"{run['id']}.md").write_text(run_markdown(run), encoding="utf-8")
    return path


def recording() -> bool:
    return os.environ.get("LLMEMO_MODE") == "record"


# CLI ----------------------------------------------------------------------------------


def cmd_preview(prompt: str, phase: str) -> int:
    docs = load_docs(docs_rev())
    req = request(docs, phase, prompt)
    for i, part in enumerate(req["system"], 1):
        print(f"=== system part {i} ({len(part)} characters) ===")
        print(part)
    print("=== message ===")
    print(req["prompt"])
    print("=== schema ===")
    print(json.dumps(req["jsonSchema"], indent=2))
    chars = sum(map(len, req["system"])) + len(req["prompt"])
    print(f"\n{PHASES[phase].model}, effort {PHASES[phase].effort}; about {chars} characters"
          f" (~{chars // 4} tokens) of input; docs revision {docs.rev[:7]}")
    dirty = dirty_docs()
    if dirty:
        print(f"note: uncommitted changes in {', '.join(dirty)} are not in the request")
    return 0


def cmd_score(set_name: str, phase: str, rev: str | None, spend_limit: float,
              concurrency: int, prompts: Sequence[str] | None = None,
              samples: int | None = None, model_name: str | None = None,
              first: int | None = None) -> int:
    from llmemo import CacheMiss, InsufficientCredit, UsageLimitReached
    from simplay import call_summary

    if is_ineg(set_name) and not PRIVATE.exists():
        print("error: IneG sets need private/ineg-concept/ (see docs/prompt-pipeline.md)")
        return 1
    if recording():
        if spend_limit <= 0:
            print("error: recording needs --spend-limit (US dollars, API-equivalent)")
            return 1
        if rev is None and (dirty := dirty_docs()):
            print(f"error: commit the changes to {', '.join(dirty)} before recording")
            return 1
    model = MODELS[model_name] if model_name else None
    if model is not None and phase != "rank":
        print("error: --model is for the rank phase")
        return 1
    docs = load_docs(rev or docs_rev())
    prompts = list(prompts) if prompts is not None else set_prompts(set_name)
    if first is not None:
        prompts = prompts[:first]
    try:
        run, totals = asyncio.run(score_set(set_name, phase, prompts, docs, spend_limit=spend_limit,
                                            concurrency=concurrency, samples=samples, model=model))
    except UsageLimitReached as e:
        when = e.resets_at.astimezone().strftime("%Y-%m-%d %H:%M %Z") if e.resets_at else "unknown"
        print(f"stopped: the Claude usage limit was reached ({e}). Resets at {when}; rerun"
              " then, and everything recorded so far replays.")
        return 2
    except InsufficientCredit as e:
        print(f"stopped: the account can't pay for the call ({e}). Add credits or switch"
              " models, then rerun; everything recorded so far replays.")
        return 2
    except CacheMiss:
        print(f"{run_id(set_name, phase, docs.rev, model_name)}: not in the cache (nothing written). To"
              " record it, set LLMEMO_MODE=record on this one command and pass --spend-limit.")
        return 1
    path = write_run(run)
    print(f"{run['id']}: {call_summary(totals)}; wrote {path.relative_to(ROOT)} and .md")
    return 0


def cmd_all() -> int:
    """Rewrite the outcome tables, then replay every run with its own docs revision and
    prompt list (not today's set), so it comes out the same."""
    status = cmd_outcomes()
    paths = [p for d in (RUBRIC_DIR / "runs", INEG_RUBRIC_DIR / "runs") if d.exists()
             for p in sorted(d.glob("*.json"))]
    if not paths:
        print("no recorded rubric runs")
    for path in paths:
        old = json.loads(path.read_text(encoding="utf-8"))
        status |= cmd_score(old["set"], old["phase"], old["docs_rev"], 0.0, 3, old["prompts"],
                            old.get("samples"), old.get("model_name"))
    from rubric_eval import write_index

    write_index()
    return status


def cmd_outcomes() -> int:
    from outcomes import load_ineg, our_outcomes, outcomes_markdown, write_ineg_effort

    RUBRIC_DIR.mkdir(exist_ok=True)
    (RUBRIC_DIR / "outcomes.md").write_text(outcomes_markdown(our_outcomes()), encoding="utf-8")
    print("wrote rubric/outcomes.md")
    if (PRIVATE / "logs").exists():
        write_ineg_effort(load_ineg(), INEG_RUBRIC_DIR)
        print("wrote private/ineg-concept/rubric/effort.csv and effort.md")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preview", help="print a request without calling a model")
    p.add_argument("prompt")
    p.add_argument("--phase", choices=list(PHASES), default="rank")
    p = sub.add_parser("score", help="score a set of prompts (replays unless recording)")
    p.add_argument("set", choices=SETS)
    p.add_argument("--phase", choices=list(PHASES), required=True)
    p.add_argument("--rev", help="score with the docs at this commit (default: the latest)")
    p.add_argument("--spend-limit", type=float, default=0.0,
                   help="US dollars, API-equivalent; required when recording")
    p.add_argument("--concurrency", type=int, default=3)
    p.add_argument("--samples", type=int, help="samples per prompt (default: the phase's)")
    p.add_argument("--model", choices=list(MODELS),
                   help="rank phase with another model (docs/rubric-models.md); the run is"
                        " named <set>-rank-<rev>-<model>")
    p.add_argument("--first", type=int, help="only the set's first N prompts (a trial)")
    sub.add_parser("all", help="replay every run and rewrite the outcome tables")
    p = sub.add_parser("compare", help="compare rubric versions on the same prompts")
    p.add_argument("revs", nargs="+", help="docs revisions, oldest first; the first is the baseline")
    p.add_argument("--samples", type=int, help="use only each run's first N samples")
    p = sub.add_parser("models", help="compare other models' runs on a set (docs/rubric-models.md)")
    p.add_argument("set", choices=SETS)
    p.add_argument("models", nargs="+", help="models from the model table")
    p.add_argument("--rev", default="35a52d0", help="the docs revision of the runs")
    p.add_argument("--samples", type=int, help="use only each model's first N samples")
    p = sub.add_parser("formulas", help="compare points formulas and level cuts on stored replies (no calls)")
    p.add_argument("rev", help="the docs revision of the runs")
    p = sub.add_parser("eval", help="check a set's scores against play")
    p.add_argument("set", choices=SETS)
    p.add_argument("--rev", help="the docs revision of the runs (default: the latest run)")
    sub.add_parser("outcomes", help="write the outcome tables (no calls)")
    args = parser.parse_args(argv)
    if args.cmd == "preview":
        return cmd_preview(args.prompt, args.phase)
    if args.cmd == "score":
        return cmd_score(args.set, args.phase, args.rev, args.spend_limit, args.concurrency,
                         samples=args.samples, model_name=args.model, first=args.first)
    if args.cmd == "compare":
        from rubric_compare import cmd_compare

        return cmd_compare(args.revs, args.samples)
    if args.cmd == "models":
        from rubric_models import cmd_models

        return cmd_models(args.set, args.rev, args.models, args.samples)
    if args.cmd == "formulas":
        from rubric_formulas import cmd_formulas

        return cmd_formulas(args.rev)
    if args.cmd == "all":
        return cmd_all()
    if args.cmd == "eval":
        from rubric_eval import cmd_eval

        return cmd_eval(args.set, args.rev)
    return cmd_outcomes()


if __name__ == "__main__":
    sys.exit(main())
