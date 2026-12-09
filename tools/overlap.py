#!/usr/bin/env python3
"""Flag pairs of prompts in a round that may overlap, for the selecting session.

    uv run python tools/overlap.py --cards 22-24                  # within the round
    uv run python tools/overlap.py --cards 22-24 --against 19-21  # and against earlier rounds

Two prompts overlap when one replays or gives away the other (see
docs/prompt-guidelines.md, "Building cards from the pool"). Within a round, no two
prompts may share a key word or clue alike. Across the deck the rule is looser: no
pairs that clue alike or feel like the same joke. Code only flags candidates, more
strictly within the round than against earlier rounds:

- **Words:** within the round, the prompts share a word after stemming plurals
  (fly / flies), or one's word is the start or end of the other's (*Bat*, *Batman*).
  Against earlier rounds, only an exact shared word counts. Common short words are
  ignored.
- **Route:** the icons a prompt's route uses: the `Clue:` and `Hard:` fields of its
  notes, read as icon meanings from docs/board-icons.md, plus every icon in the logged
  games of that prompt. Routes sharing at least ROUTE_MIN_SHARED icons get a score:
  the weight of the shared icons over the weight of both routes together, where rarer
  icons weigh more (weighted Jaccard, weight log(N / df)), so Expression and food icons
  count for little. A pair is flagged at ROUTE_MIN_SCORE within the round and at
  ROUTE_STRONG against earlier rounds.

During selection, swap out a flagged candidate rather than ask: the pool is large.
Decisions go in data/overlap-reviewed.csv only for pairs someone wants to keep both
of, or a confirmed conflict: `ok` (both may be in the deck) or `conflict` (only one of
the two may be on a card). Reviewed pairs aren't flagged again, and `cards.py check`
fails when both prompts of a conflict are on cards. The output names prompts, so the
owner, who plays in the rounds, shouldn't run it on cards not yet played.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from board import icon_meanings
from cards import DEFAULT_DATA, Prompt, load, normalize, parse_ranges
from notation import CODES, COLORS
from playtest_logs import LOGS, load_logs

ROOT = Path(__file__).resolve().parent.parent
REVIEWED = ROOT / "data" / "overlap-reviewed.csv"
REVIEWED_COLUMNS = ["prompt_a", "prompt_b", "decision", "date", "note"]
DECISIONS = ("ok", "conflict")

ROUTE_MIN_SHARED = 3
# Set so the one known overlap (Time flies / When pigs fly, 0.29 with both games logged)
# is flagged. Retune once more pairs have been reviewed.
ROUTE_MIN_SCORE = 0.28
# Against earlier rounds: about the top 5 of the 11,781 pairs on cards 1–21 (2026-12-04).
ROUTE_STRONG = 0.45

STOP_WORDS = frozenset(
    "a an the of in on to and or for with at by from up out off over into your my his her"
    " its it is be as no not than that this who what when how all".split()
)
_ITEM_NOISE = re.compile(r"\([^)]*\)?|\bx\d+\b|!")
_LOG_TOKEN = re.compile(r"\b([A-H]\d{1,2}|" + "|".join(COLORS) + r")\b")


# Words ---------------------------------------------------------------------------------


def stem(word: str) -> str:
    word = re.sub(r"'s$", "", word)
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def key_words(prompt: str) -> set[str]:
    """The prompt's words, lowercased and stemmed, without stop words."""
    found = re.findall(r"[a-z']+", prompt.lower().replace("-", " "))
    return {stem(w) for w in found if w not in STOP_WORDS and len(w) > 1}


def shared_words(a: str, b: str, *, compounds: bool = True) -> list[str]:
    """Words the prompts share; with `compounds`, also `bat < batman` where one word
    starts or ends the other."""
    wa, wb = key_words(a), key_words(b)
    out = sorted(wa & wb)
    if not compounds:
        return out
    for x, y in itertools.product(wa, wb):
        short, long = (x, y) if len(x) <= len(y) else (y, x)
        if short != long and len(short) >= 3 and (long.startswith(short) or long.endswith(short)):
            out.append(f"{short} < {long}")
    return out


# Routes --------------------------------------------------------------------------------


def label_codes() -> dict[str, set[str]]:
    """Each icon meaning, lowercased, mapped to its codes ("past" is in two icons)."""
    out: dict[str, set[str]] = defaultdict(set)
    for code, meanings in icon_meanings().items():
        for term in re.split(r"\s*[/–]\s*", meanings):
            out[term.strip().lower()].add(code)
    for color in COLORS:
        out[color.lower()].add(color)
    return dict(out)


def _item_codes(item: str, labels: dict[str, set[str]]) -> set[str]:
    item = _ITEM_NOISE.sub(" ", item).strip().lower()
    if not item:
        return set()
    if item in labels:
        return set(labels[item])
    if item.upper() in CODES and re.fullmatch(r"[a-h]\d{1,2}", item):
        return {item.upper()}
    parts = [p.strip() for p in re.split(r"[/-]", item)]
    if len(parts) > 1 and all(p in labels for p in parts):
        return set().union(*(labels[p] for p in parts))
    out: set[str] = set()
    words, i = item.split(), 0
    while i < len(words):  # longest label first, e.g. "ground transportation"
        for n in (3, 2, 1):
            if (phrase := " ".join(words[i:i + n])) in labels:
                out |= labels[phrase]
                i += n
                break
        else:
            i += 1
    return out


def note_codes(notes: str, labels: dict[str, set[str]]) -> set[str]:
    """Icons named in the `Clue:` and `Hard:` fields (the right side of each `=`)."""
    out: set[str] = set()
    for field in notes.split(";"):
        m = re.match(r"\s*(?:Clue|Hard):\s*(.*)", field)
        if not m:
            continue
        for segment in m[1].split(","):
            segment = segment.split("=", 1)[1] if "=" in segment else segment
            for item in segment.split("+"):
                out |= _item_codes(item, labels)
    return out


def logged_codes(logs_dir: Path = LOGS) -> dict[str, set[str]]:
    """Every icon used in each prompt's logged games, by normalized prompt."""
    out: dict[str, set[str]] = defaultdict(set)
    for game in load_logs(logs_dir):
        for line in game.lines:
            out[normalize(game.prompt)] |= {t for t in _LOG_TOKEN.findall(line.split("[")[0]) if t in CODES}
    return dict(out)


# Flags ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Flag:
    a: Prompt
    b: Prompt
    words: tuple[str, ...]
    route_score: float  # 0 unless the routes share at least ROUTE_MIN_SHARED icons
    shared_icons: tuple[str, ...]
    within_round: bool  # both prompts are in the round (else one is from an earlier round)

    @property
    def route_flagged(self) -> bool:
        return self.route_score >= (ROUTE_MIN_SCORE if self.within_round else ROUTE_STRONG)


def pair_key(a: str, b: str) -> tuple[str, str]:
    x, y = normalize(a), normalize(b)
    return (x, y) if x <= y else (y, x)


def load_reviewed(path: Path = REVIEWED) -> dict[tuple[str, str], str]:
    """Reviewed pairs (normalized) -> decision."""
    if not path.exists():
        return {}
    out = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != REVIEWED_COLUMNS:
            raise ValueError(f"{path.name}: header must be exactly: {','.join(REVIEWED_COLUMNS)}")
        for i, row in enumerate(reader, start=2):
            if row["decision"] not in DECISIONS:
                raise ValueError(f"{path.name} line {i}: decision must be one of {', '.join(DECISIONS)}")
            out[pair_key(row["prompt_a"], row["prompt_b"])] = row["decision"]
    return out


def flags(prompts: list[Prompt], cards: set[int], against: set[int] | None = None, *,
          logs_dir: Path = LOGS, reviewed: dict[tuple[str, str], str] | None = None) -> list[Flag]:
    """Unreviewed flagged pairs within the round's `cards`, and between them and the
    `against` cards (earlier rounds), words first, then by route score. Icon weights
    come from every prompt that isn't rejected or a rubric example."""
    live = [p for p in prompts if p.status not in ("rejected", "example")]
    labels, logged = label_codes(), logged_codes(logs_dir)
    routes = {p.line: note_codes(p.notes, labels) | logged.get(normalize(p.prompt), set()) for p in live}
    df = Counter(code for route in routes.values() for code in route)
    weight = {code: math.log(len(live) / n) for code, n in df.items()}
    reviewed = load_reviewed() if reviewed is None else reviewed

    round_ = [p for p in live if p.card in cards]
    earlier = [p for p in live if p.card in (against or set()) and p.card not in cards]
    pairs = [(a, b, True) for a, b in itertools.combinations(round_, 2)]
    pairs += [(a, b, False) for a in round_ for b in earlier]
    out = []
    for a, b, within in pairs:
        if pair_key(a.prompt, b.prompt) in reviewed:
            continue
        shared = routes[a.line] & routes[b.line]
        score = 0.0
        if len(shared) >= ROUTE_MIN_SHARED:
            union = routes[a.line] | routes[b.line]
            score = sum(weight[c] for c in shared) / sum(weight[c] for c in union)
        words = tuple(shared_words(a.prompt, b.prompt, compounds=within))
        flag = Flag(a, b, words, score, tuple(sorted(shared)), within)
        if flag.words or flag.route_flagged:
            out.append(flag)
    return sorted(out, key=lambda f: (not f.within_round, not f.words, -f.route_score))


def conflicts_on_cards(prompts: list[Prompt], reviewed: dict[tuple[str, str], str]) -> list[str]:
    """Errors for each `conflict` pair whose two prompts are both on cards."""
    on_cards = {normalize(p.prompt): p for p in prompts if p.card is not None and p.status != "rejected"}
    errors = []
    for (x, y), decision in sorted(reviewed.items()):
        if decision == "conflict" and x in on_cards and y in on_cards:
            a, b = on_cards[x], on_cards[y]
            errors.append(f"{a.prompt!r} (card {a.card}) and {b.prompt!r} (card {b.card}) are a reviewed"
                          f" conflict in {REVIEWED.name}: only one may be on a card")
    return errors


def describe(flag: Flag) -> str:
    def where(p: Prompt) -> str:
        return f"{p.prompt} ({f'card {p.card}' if p.card is not None else 'pool'})"

    reasons = []
    if flag.words:
        reasons.append("words: " + ", ".join(flag.words))
    if flag.route_flagged:
        reasons.append(f"route {flag.route_score:.2f}: " + " ".join(flag.shared_icons))
    return f"{where(flag.a)} | {where(flag.b)} | " + "; ".join(reasons)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA)
    ap.add_argument("--cards", required=True, help="the round's cards, e.g. 22-24")
    ap.add_argument("--against", default="", help="cards of earlier rounds, e.g. 19-21")
    args = ap.parse_args(argv)
    prompts, errors = load(args.data)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    found = flags(prompts, parse_ranges(args.cards), parse_ranges(args.against) if args.against else set())
    for flag in found:
        print(("within the round | " if flag.within_round else "against earlier | ") + describe(flag))
    print(f"{len(found)} unreviewed pairs. Swap out a candidate, or record a decision in"
          f" {REVIEWED.relative_to(ROOT)}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
