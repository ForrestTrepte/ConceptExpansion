#!/usr/bin/env python3
"""Read the playtest logs in `playtests/` and check their format.

    uv run python tools/playtest_logs.py check

The format is in docs/playtesting.md (Recording results). Each prompt is an entry:

    ### Card 3, #7: Piece of cake
    - Clue-giver: Claude · Guessed: yes (step 4) · Verdict: keep
    - Clues:
      ```
      ?g B8
      + F9

      + A14
      ```
    - Notable guesses: Birthday party (Yes), Slice

Tabletop entries may add player and rating lines right after the first line, each
optional (see docs/playtesting.md). Time is minutes and seconds (`1:25`) when it was
timed, or whole minutes (`3 min`) when it was estimated; a rating may be followed by a
comment in parentheses:

    - Players: clue-giver B; guessers Forrest, C
    - Time: 1:25
    - Difficulty: hard (we nearly had it)
    - Interest: high

A blank line in a clue block is a pause: the guesser replied there. Only text playtests
have pauses. At the table the clue-giver keeps placing markers while people guess, so
tabletop logs never have them; `steps` splits a tabletop game at each change of group
instead, as an assumption for simulated guessers. Other `###` headings (such as "Card 5
observations") are not entries.

A guess line (`> Wasp, Fly (Yes), Bee (Correct)`) in a clue block lists the guesses
made at that point and also counts as a pause. Guess lines right after one another (or
after a pause) belong to the same step, a blank line after one is optional, and a block
may end with one. Our own logs rarely use them; converted IneG/concept games
(`private/ineg-concept/logs/ineg-<game>.md`, headed `### IneG card N, <band>: Prompt`)
list every guess this way.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NamedTuple

from notation import Board, NotationError

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "playtests"

Kind = Literal["tabletop", "claude-clues", "human-clues", "ineg"]
Result = Literal["solved", "failed", "skipped", "not played"]
Mark = Literal["", "Yes", "Correct"]
BANDS = ("Blue", "Red", "Black")
# Logs in playtests/ whose guessers were people, so their games are evidence about human
# guessing. (IneG games have human guessers too, but are kept apart: see prompt-pipeline.md.)
HUMAN_GUESSERS: tuple[Kind, ...] = ("tabletop", "claude-clues")

_FILE = re.compile(r"^(?:\d{4}-\d{2}-\d{2}-(tabletop|claude-clues|human-clues)|(ineg)-\d+)\.md$")
_ENTRY = re.compile(r"^### (?:Card (\d+), #(\d)|Pool|IneG card (\d+), (Blue|Red|Black)): (.+)$")
_MARK = re.compile(r"^(.*?) \((Yes|Correct)\)$")


class Guess(NamedTuple):
    text: str
    mark: Mark = ""
_STATUS = re.compile(
    r"^- Clue-giver: (Claude|human)(?: \([^)]*\))? · Guessed: (yes|no|skipped|not played)"
    r"(?: \(([^)]*)\))?(?: · Verdict: .+)?$"
)
_RATING_LINE = re.compile(r"^- (Players|Time|Difficulty|Interest): (.*)$")
_PLAYERS = re.compile(r"^clue-giver (?P<giver>[^;]+); guessers (?P<guessers>.+)$")
_TIME = re.compile(r"^(?:(?P<min>\d+) min|(?P<m>\d+):(?P<s>[0-5]\d))$")
DIFFICULTIES = ("too easy", "easy", "medium", "hard", "too hard")
INTERESTS = ("low", "medium", "high", "fantastic")
_CLUES = re.compile(r"^- Clues(?: \([^)]*\))?:$")
_RESULTS: dict[str, Result] = {
    "yes": "solved",
    "no": "failed",
    "skipped": "skipped",
    "not played": "not played",
}


class LogFormatError(ValueError):
    pass


def time_seconds(time: str) -> int | None:
    """Seconds for a logged time ("1:25" or "3 min"), or None for ""."""
    if not (m := _TIME.match(time)):
        return None
    if m["min"] is not None:
        return int(m["min"]) * 60
    return int(m["m"]) * 60 + int(m["s"])


@dataclass(frozen=True)
class LogGame:
    prompt: str  # as it was played, which may differ from data/prompts.csv today
    card: int | None  # None for a prompt from the unassigned pool
    number: int | None
    source: str  # path and entry, e.g. "playtests/x.md, card 1 #7" or "playtests/x.md, pool"
    kind: Kind
    result: Result
    solved_step: int | None  # from "Guessed: yes (step N)", if given
    clues: tuple[tuple[str, ...], ...]  # the logged pauses; one part if there were none
    yes: tuple[str, ...]  # guesses marked (Yes), from guess lines and notable guesses
    clue_giver_name: str = ""  # from the Players line (tabletop), e.g. "B"
    guessers: tuple[str, ...] = ()
    time: str = ""  # time taken as logged, e.g. "1:25" (timed) or "3 min" (estimated)
    difficulty: str = ""  # one of DIFFICULTIES
    interest: str = ""  # one of INTERESTS
    # Guesses from `>` lines, one tuple per part of `clues` (empty where none were logged)
    guesses: tuple[tuple[Guess, ...], ...] = ()
    band: str = ""  # IneG games: the card band, one of BANDS

    @property
    def seconds(self) -> int | None:
        """The time in seconds (whole minutes count as N × 60), or None if not logged."""
        return time_seconds(self.time)

    @property
    def lines(self) -> tuple[str, ...]:
        return tuple(line for part in self.clues for line in part)

    @property
    def steps(self) -> tuple[tuple[str, ...], ...]:
        """The clues split where a guesser takes a turn: the logged pauses, or for a
        tabletop game (which has none) a new step at each change of group."""
        if self.kind != "tabletop":
            return self.clues
        return split_at_group_changes(self.lines)


def split_at_group_changes(lines: tuple[str, ...]) -> tuple[tuple[str, ...], ...]:
    board = Board()
    steps: list[list[str]] = []
    for line in lines:
        before = board.last_group
        board.apply(line, comments=True)
        if not steps or board.last_group != before:
            steps.append([])
        steps[-1].append(line)
    return tuple(tuple(s) for s in steps)


def _split_guesses(text: str) -> list[str]:
    """Split on commas that aren't inside parentheses."""
    parts, depth, cur = [], 0, ""
    for ch in text:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    return [p for p in parts if p]


def parse_guesses(text: str) -> list[Guess]:
    """`Wasp, Fly (Yes), Bee (Correct)` -> guesses with their marks."""
    out = []
    for g in _split_guesses(text):
        m = _MARK.match(g)
        out.append(Guess(m[1], m[2]) if m else Guess(g))  # type: ignore[arg-type]
    return out


def format_guesses(guesses: Sequence[Guess]) -> str:
    return ", ".join(g.text + (f" ({g.mark})" if g.mark else "") for g in guesses)


def parse_log(path: Path) -> list[LogGame]:
    m = _FILE.match(path.name)
    if not m:
        raise LogFormatError(
            f"{path.name}: name must be YYYY-MM-DD-<tabletop|claude-clues|human-clues>.md or ineg-<game>.md"
        )
    kind: Kind = m[1] or m[2]  # type: ignore[assignment]
    rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    lines = path.read_text(encoding="utf-8").splitlines()
    games: list[LogGame] = []
    i = 0

    def fail(n: int, msg: str) -> LogFormatError:
        return LogFormatError(f"{rel}:{n + 1}: {msg}")

    while i < len(lines):
        if not lines[i].startswith("### "):
            i += 1
            continue
        head = _ENTRY.match(lines[i])
        if head and (kind == "ineg") != bool(head[3]):
            raise fail(i, "IneG headings ('### IneG card N, <band>: Prompt') go in ineg-<game>.md only")
        if not head:
            if lines[i].startswith(("### Card", "### Pool", "### IneG")) and "observations" not in lines[i]:
                raise fail(
                    i, f"entry heading must be '### Card N, #K: Prompt' or '### Pool: Prompt': {lines[i]!r}"
                )
            i += 1
            continue
        start = i
        end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("#")), len(lines))
        body = lines[i + 1 : end]
        i = end
        if not body or not (status := _STATUS.match(body[0])):
            raise fail(start + 1, "the line after the heading must be '- Clue-giver: … · Guessed: …'")
        result = _RESULTS[status[2]]
        step = re.search(r"\bstep (\d+)\b", status[3] or "")
        giver, guessers = "", tuple[str, ...]()
        time = ""
        rated = {"difficulty": "", "interest": ""}
        allowed = {"difficulty": DIFFICULTIES, "interest": INTERESTS}
        k = 1
        while k < len(body) and (line := _RATING_LINE.match(body[k])):
            field, value = line[1].lower(), re.sub(r"\s*\([^)]*\)$", "", line[2].strip())
            if field == "players":
                if not (players := _PLAYERS.match(value)):
                    raise fail(start + 1 + k, "players line must be '- Players: clue-giver X; guessers Y, Z'")
                giver = players["giver"].strip()
                guessers = tuple(g.strip() for g in players["guessers"].split(","))
            elif field == "time":
                if not _TIME.match(value):
                    raise fail(start + 1 + k, "time must be minutes and seconds or whole minutes,"
                               " e.g. '- Time: 1:25' or '- Time: 3 min'")
                time = value
            else:
                if value not in allowed[field]:
                    raise fail(start + 1 + k, f"{field} must be one of: {', '.join(allowed[field])}")
                rated[field] = value
            k += 1
        clue_at = [k for k, b in enumerate(body) if _CLUES.match(b)]
        clues: list[list[str]] = []
        if clue_at:
            k = clue_at[0] + 1
            if k >= len(body) or body[k].strip() != "```":
                raise fail(start + 1 + k, "a code block must follow '- Clues:'")
            indent = body[k][: len(body[k]) - len(body[k].lstrip())]
            k += 1
            clues = [[]]
            guesses: list[list[Guess]] = [[]]
            after_guess = False  # the line before was a guess line
            while k < len(body) and body[k].strip() != "```":
                text = body[k].removeprefix(indent).rstrip()
                if text.startswith(">"):
                    if kind == "tabletop":
                        raise fail(start + 1 + k, "tabletop logs have no guess lines")
                    said = parse_guesses(text.removeprefix(">").strip())
                    if not said:
                        raise fail(start + 1 + k, "a guess line needs at least one guess")
                    if clues[-1]:
                        guesses[-1] += said
                        clues.append([])
                        guesses.append([])
                    elif len(clues) > 1:
                        guesses[-2] += said  # more guesses in the same step
                    else:
                        raise fail(start + 1 + k, "guesses must come after a clue line")
                    after_guess = True
                elif text:
                    clues[-1].append(text)
                    after_guess = False
                elif after_guess:
                    after_guess = False  # optional blank line after a guess line
                elif clues[-1]:
                    clues.append([])
                    guesses.append([])
                else:
                    raise fail(start + 1 + k, "a pause must come after a clue line, once")
                k += 1
            if k >= len(body):
                raise fail(start + 1 + k, "clue block isn't closed")
            if not clues[-1]:
                if not guesses[-2] or body[k - 1].strip() == "":
                    raise fail(start + k, "a clue block can't end with a pause")
                clues.pop()
                guesses.pop()
        if len(clue_at) > 1:
            raise fail(start + 1 + clue_at[1], "one '- Clues:' block per entry")
        played = result in ("solved", "failed")
        if clues and not played:
            raise fail(start + 1, "skipped games have no clue block")
        if played and not clues and kind != "tabletop":
            # Tabletop games from player sheets (round 2 on) have no board photo.
            raise fail(start + 1, "played games need a clue block (only tabletop logs may leave it out)")
        if kind == "tabletop" and len(clues) > 1:
            raise fail(start + 1, "tabletop logs have no pauses (blank lines in clue blocks)")
        board = Board()
        for part in clues:
            try:
                board.apply_all(part, comments=True)
            except NotationError as e:
                raise fail(start, f"{head[3]}: {e}") from None
        yes: list[str] = [g.text for step in guesses for g in step if g.mark == "Yes"] if clues else []
        for b in body:
            if b.startswith("- Notable guesses: "):
                for g in _split_guesses(b.removeprefix("- Notable guesses: ")):
                    if g.endswith(" (Yes)") and g.removesuffix(" (Yes)") not in yes:
                        yes.append(g.removesuffix(" (Yes)"))
        if head[1]:
            card, number, where = int(head[1]), int(head[2]), f"card {head[1]} #{head[2]}"
        elif head[3]:
            card, number, where = int(head[3]), None, f"IneG card {head[3]}"
        else:
            card, number, where = None, None, "pool"
        games.append(
            LogGame(
                prompt=head[5],
                card=card,
                number=number,
                source=f"{rel}, {where}",
                kind=kind,
                result=result,
                solved_step=int(step[1]) if step and result == "solved" else None,
                clues=tuple(tuple(p) for p in clues),
                yes=tuple(yes),
                clue_giver_name=giver,
                guessers=guessers,
                time=time,
                **rated,
                guesses=tuple(tuple(g) for g in guesses) if clues else (),
                band=head[4] or "",
            )
        )
    return games


def format_entry(
    prompt: str,
    *,
    clue_giver: str,
    result: Result,
    steps: Sequence[Sequence[str]],
    solved_step: int | None = None,
    verdict: str = "",
    guesses: Sequence[tuple[str, bool]] = (),
    extra: Sequence[str] = (),
) -> str:
    """A log entry for a pool prompt in the format `parse_log` reads: steps separated by
    pauses, notable guesses with `(Yes)` marks, and extra bullets (e.g. comments)."""
    word = {"solved": "yes", "failed": "no", "skipped": "skipped", "not played": "not played"}[result]
    if solved_step is not None:
        word += f" (step {solved_step})"
    status = f"- Clue-giver: {clue_giver} · Guessed: {word}"
    if verdict:
        status += f" · Verdict: {verdict}"
    out = [f"### Pool: {prompt}", status]
    if steps:
        out += ["- Clues:", "  ```"]
        out += "\n\n".join("\n".join(f"  {line}" for line in step) for step in steps).split("\n")
        out = [line if line.strip() else "" for line in out]
        out.append("  ```")
    if guesses:
        out.append(
            "- Notable guesses: " + ", ".join(g + (" (Yes)" if yes else "") for g, yes in guesses)
        )
    out += [f"- {e}" for e in extra]
    return "\n".join(out) + "\n"


def load_logs(logs_dir: Path = LOGS) -> list[LogGame]:
    return [g for p in sorted(logs_dir.glob("*.md")) for g in parse_log(p)]


def human_guessed(logs_dir: Path = LOGS) -> dict[str, list[LogGame]]:
    """Games with human guessers, by prompt as played, in log order."""
    out: dict[str, list[LogGame]] = {}
    for g in load_logs(logs_dir):
        if g.kind in HUMAN_GUESSERS and g.result != "not played":
            out.setdefault(g.prompt, []).append(g)
    return out


def main(argv: list[str]) -> int:
    if argv != ["check"]:
        print(__doc__.split("\n\n")[1])
        return 2
    try:
        games = load_logs()
    except LogFormatError as e:
        print(f"error: {e}")
        return 1
    files = sorted({g.source.split(",")[0] for g in games})
    human = sum(g.kind in HUMAN_GUESSERS and g.result in ("solved", "failed") for g in games)
    print(f"ok: {len(games)} entries in {len(files)} logs; {human} played with human guessers")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
