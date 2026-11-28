#!/usr/bin/env python3
"""Convert the IneG/concept English rounds into our playtest-log format.

    uv run python tools/ineg_logs.py

Reads `private/ineg-concept/concept_english.jsonl` and writes one log per Board Game
Arena game to `private/ineg-concept/logs/ineg-<game>.md`, in the format of
docs/playtesting.md, so `tools/playtest_logs.py` reads them like our own logs. The logs
name base-game prompts, so they stay in `private/` (see docs/prompt-pipeline.md, "The
IneG/concept dataset").

Each round becomes an entry headed `### IneG card N, <band>: Prompt`. Each BGA step
(the clues given until a guesser interrupted) becomes a part of the clue block, followed
by a guess line with every guess made in that step. Guesses BGA's players marked
"almost correct" get ` (Yes)`; the guess that matches the target gets ` (Correct)`.

BGA icon IDs become grid codes through `data/bga-icon-ids.csv`. Marker colors 1-5
become groups g, r, y, b, k (color 1 is the Main Concept). Rounds are skipped when a
clue has no icon ID (only pixel coordinates) or the round has no Main Concept pawn.

The dataset's `moves` aren't documented. About half repeat a marker placed at the same
spot; those are dropped. The rest are written as cubes with the comment `[BGA move]`,
because their source spot isn't recorded.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from notation import Board, NotationError
from playtest_logs import Guess, LogFormatError, format_guesses, parse_log

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "private" / "ineg-concept" / "concept_english.jsonl"
OUT = ROOT / "private" / "ineg-concept" / "logs"
ICON_IDS = ROOT / "data" / "bga-icon-ids.csv"

GROUP = {"1": "g", "2": "r", "3": "y", "4": "b", "5": "k"}
BAND = {"easy": "Blue", "hard": "Red", "challenging": "Black"}

INTRO = """# IneG/concept game {game}

Converted by `tools/ineg_logs.py` from the IneG/concept dataset (Board Game Arena
game logs; CC BY-NC 4.0, research use only; see `../SOURCE.md`). Never commit this
file to the public repo.

Guess lines list every guess, in order. ` (Yes)` marks a guess the clue-giver marked
"almost correct" and ` (Correct)` one matching the target. BGA players gave feedback on
only some guesses, so an unmarked guess means no feedback, not necessarily wrong.
"""


class Skip(Exception):
    """A round that can't be converted."""


def icon_codes(path: Path = ICON_IDS) -> dict[str, str]:
    with path.open(encoding="utf-8") as f:
        return {row["bga_id"]: row["code"] for row in csv.DictReader(f)}


def normalize(text: str) -> str:
    """For matching guesses to the target: lowercase, letters and digits only, no
    leading article."""
    words = re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
    if words and words[0] in ("the", "a", "an"):
        words = words[1:]
    return " ".join(words)


def clean_guess(text: str) -> str:
    """One line, no commas (they separate guesses), no backticks (they'd close the block)."""
    return " ".join(text.replace(",", ";").replace("`", "'").split())


class Round:
    """Replays one round through the notation's Board, writing notation lines."""

    def __init__(self, codes: dict[str, str]) -> None:
        self.codes = codes
        self.board = Board()
        self.moves = 0

    def code(self, hint: dict[str, Any]) -> str:
        sid = hint.get("sId")
        if sid is None or str(sid) not in self.codes:
            raise Skip("clue without an icon ID")
        return self.codes[str(sid)]

    def emit(self, line: str, out: list[str]) -> None:
        # Standard form: a cube line names its group when it changes, and at a step's start.
        out.append(self.board.apply(line, comments=True, name_group=not out))

    def place(self, hint: dict[str, Any], out: list[str]) -> None:
        group, code = GROUP[str(hint["mColor"])], self.code(hint)
        if str(hint["mType"]) == "0":
            pawn = "?" if group == "g" else "!"
            have = self.board.groups.get(group)
            if have is not None and have.pawn is not None:
                self.emit(f"-{pawn}{group}", out)  # BGA moves a pawn by placing it again
            self.emit(f"{pawn}{group} {code}", out)
        else:
            self.emit(f"+{group} {code}", out)

    def remove(self, hint: dict[str, Any], out: list[str]) -> None:
        group, code = GROUP[str(hint["mColor"])], self.code(hint)
        have = self.board.groups.get(group)
        if str(hint["mType"]) == "0":
            if have is not None and have.pawn == code:
                self.emit(f"-{'?' if group == 'g' else '!'}{group}", out)
        elif have is not None and code in have.cubes:
            self.emit(f"-{group} {code}", out)

    def move(self, move: dict[str, Any], out: list[str]) -> None:
        group, code = GROUP[str(move["mColor"])], self.code(move)
        have = self.board.groups.get(group)
        if have is not None and code in (have.pawn, *have.cubes):
            return  # repeats a marker already there
        self.moves += 1
        self.emit(f"+{group} {code} [BGA move]", out)

    def step(self, step: dict[str, Any]) -> list[str]:
        """The notation lines for one BGA step, in action order."""
        events: list[tuple[float, int, Any]] = []
        for c in step["clues"]:
            events.append((float(c["id"]), 0, c))
        for d in step["deletes"]:
            events.append((float(d["id"]), 1, d["removed_hint"]))
        for c in step["clears"]:
            ids = [float(h["id"]) for h in c["removed_hints"]] or [0.0]
            events.append((max(ids) + 0.5, 2, c["color"]))
        out: list[str] = []
        for _, kind, item in sorted(events, key=lambda e: (e[0], e[1])):
            if kind == 0:
                self.place(item, out)
            elif kind == 1:
                self.remove(item, out)
            elif GROUP[str(item)] in self.board.groups:
                self.emit(f"-{GROUP[str(item)]} all", out)
        for m in step["moves"]:
            self.move(m, out)
        return out


def convert_round(row: dict[str, Any], codes: dict[str, str]) -> tuple[str, Counter[str]]:
    """One log entry, and counts of what was dropped or converted."""
    meta = row["metadata"]
    target = normalize(row["item_name"])
    rnd = Round(codes)
    stats: Counter[str] = Counter()
    blocks: list[tuple[list[str], list[Guess]]] = []
    steps = row["steps"]
    for key in sorted(steps, key=int):
        step = steps[key]
        try:
            lines = rnd.step(step)
        except NotationError as e:
            raise Skip(f"doesn't replay: {e}") from None
        marks = {str(f["guess_id"]): int(f["feedback_code"]) for f in step["feedbacks"]}
        said = []
        for g in step["guesses"]:
            text = clean_guess(g["guess_text"])
            if not text:
                continue
            code = marks.get(str(g["guess_id"]), -1)
            mark = "Correct" if code == 2 or normalize(text) == target else "Yes" if code == 1 else ""
            said.append(Guess(text, mark))  # type: ignore[arg-type]
        if lines:
            blocks.append((lines, said))
        elif blocks:
            blocks[-1][1].extend(said)  # guesses with no new clues join the step before
        elif said:
            stats["guesses before any clue (dropped)"] += len(said)
    if not any(line.startswith("?g") for lines, _ in blocks for line in lines):
        raise Skip("no Main Concept pawn")
    stats["moves written as cubes"] += rnd.moves
    found = bool(meta["found"])
    result = f"yes (step {len(blocks)})" if found else "no"
    body = []
    for i, (lines, said) in enumerate(blocks):
        body += [f"  {line}" for line in lines]
        if said:
            body.append(f"  > {format_guesses(said)}")
        if i < len(blocks) - 1:
            body.append("")
    entry = [
        f"### IneG card {meta['card']}, {BAND[meta['difficulty']]}: {row['item_name'].strip()}",
        f"- Clue-giver: human · Guessed: {result}",
        "- Clues:",
        "  ```",
        *body,
        "  ```",
    ]
    if rnd.moves:
        entry.append(f"- Comments: {rnd.moves} undocumented BGA moves written as cubes ([BGA move])")
    return "\n".join(entry) + "\n", stats


def first_clue_id(row: dict[str, Any]) -> int:
    ids = [int(c["id"]) for s in row["steps"].values() for c in s["clues"]]
    return min(ids, default=0)


def main() -> int:
    if not DATA.is_file():
        print(f"error: {DATA.relative_to(ROOT)} not found (see docs/prompt-pipeline.md)")
        return 1
    codes = icon_codes()
    games: dict[str, list[dict[str, Any]]] = {}
    with DATA.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                games.setdefault(str(row["metadata"]["game_ID"]), []).append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("ineg-*.md"):
        old.unlink()
    totals: Counter[str] = Counter()
    for game, rows in sorted(games.items()):
        entries = []
        for row in sorted(rows, key=first_clue_id):
            try:
                entry, stats = convert_round(row, codes)
            except Skip as e:
                totals[f"rounds skipped: {e}"] += 1
                continue
            entries.append(entry)
            totals.update(stats)
            totals["rounds converted"] += 1
        path = OUT / f"ineg-{game}.md"
        path.write_text(INTRO.format(game=game) + "\n" + "\n".join(entries), encoding="utf-8")
        try:
            parse_log(path)
        except LogFormatError as e:
            print(f"error: converted log doesn't read back: {e}")
            return 1
    print(f"Wrote {len(games)} logs to {OUT.relative_to(ROOT)}/")
    for k, v in sorted(totals.items()):
        print(f"  {v:6}  {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
