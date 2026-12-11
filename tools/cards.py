#!/usr/bin/env python3
"""Validate the prompt data and build printable card sheets.

Usage:
    uv run python tools/cards.py check [--data data/prompts.csv]
    uv run python tools/cards.py g5    [--data data/prompts.csv]
    uv run python tools/cards.py pdf   [--data data/prompts.csv] [--out output/cards.pdf]
                                [--cards 1-25] [--status draft,approved] [--no-cut-lines]

See docs/data-and-printing.md for the file format and print settings.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = ROOT / "data" / "prompts.csv"
DEFAULT_OUT = ROOT / "output" / "cards.pdf"
VERSION_FILE = ROOT / "data" / "VERSION"  # content version, printed after the set mark
BASE_GAME = ROOT / "private" / "base-game" / "prompts.csv"  # never committed; G5 is skipped without it
G5_REVIEWED = ROOT / "private" / "base-game" / "g5-reviewed.csv"  # near matches a person decided
G5_REPORT = ROOT / "private" / "base-game" / "g5-report.md"  # names both sides, so it stays private

COLUMNS = ["card", "difficulty", "prompt", "category", "source", "license", "status", "notes"]
DIFFICULTIES = ["blue", "red", "black"]  # band order on the card, top to bottom
STATUSES = {"draft", "approved", "rejected", "example"}  # example: reserved for the rubric, never on cards
MAX_PROMPT_CHARS = 24
SET_MARK = "NN"  # New Notions
CARD_WIDTH_MM = 60.5
CARD_HEIGHT_MM = 85.9

# --- Data -------------------------------------------------------------------


@dataclass
class Prompt:
    line: int
    card: int | None
    difficulty: str
    prompt: str
    category: str
    source: str
    license: str
    status: str
    notes: str


def read_version(path: Path = VERSION_FILE) -> str:
    """The deck's content version (e.g. "0.1") from data/VERSION."""
    version = path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+", version):
        raise ValueError(f"{path.name}: version must look like 0.1 or 1.0, got {version!r}")
    return version


def normalize(text: str) -> str:
    """Lowercase, strip punctuation/articles and a trailing plural 's' for duplicate checks."""
    t = re.sub(r"[^a-z0-9 ]", "", text.lower())
    t = re.sub(r"^(the|a|an) ", "", t)
    words = [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in t.split()]
    return " ".join(words)


# --- G5: base-game duplicates (prompt-guidelines.md, "G5 in detail") ----------------
# Checked by code only: the base-game list must never go into an LLM request. Errors and
# warnings name prompts by line and card, never by text, since a match reveals a
# base-game prompt; `cards.py g5` writes the names to a private report.

G5_STOPWORDS = {"the", "a", "an", "of", "and", "in", "on", "to", "for", "at", "by", "with", "from", "or"}
G5_SIMILAR = 0.85  # string similarity of keys that is flagged for review


def singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("ss", "us", "is")):
        return word
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def g5_words(text: str) -> list[str]:
    """Lowercase words without accents or punctuation, a leading article dropped, each
    made singular."""
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    words = re.sub(r"[^a-z0-9 ]", " ", t.replace("-", " ")).split()
    if len(words) > 1 and words[0] in ("the", "a", "an"):
        words = words[1:]
    return [singular(w) for w in words]


def g5_key(text: str) -> str:
    """The normalized form G5 rejects on: so "Bees", "Lion King", and "Deja vu" match
    "Bee", "The Lion King", and "Déjà vu"."""
    return "".join(g5_words(text))


def g5_near(text: str, base: str) -> str | None:
    """Why `text` is close to the base-game prompt `base` without matching it, or None."""
    k, kb = g5_key(text), g5_key(base)
    if k == kb:
        return None
    cw = [w for w in g5_words(text) if w not in G5_STOPWORDS]
    cb = [w for w in g5_words(base) if w not in G5_STOPWORDS]
    if len(cw) >= 2 and sorted(cw) == sorted(cb):
        return "same words in another order"
    if min(len(cw), len(cb)) >= 2 and abs(len(cw) - len(cb)) == 1 and (set(cw) <= set(cb) or set(cb) <= set(cw)):
        return "the same words plus one"
    if min(len(k), len(kb)) >= 5 and difflib.SequenceMatcher(None, k, kb).ratio() >= G5_SIMILAR:
        return "similar spelling"
    return None


@dataclass
class G5Result:
    matches: list[Prompt]  # equal keys: rejected by G5
    near: list[tuple[Prompt, str, str]]  # (prompt, base-game prompt, why): for a person to decide


def load_base_game(path: Path = BASE_GAME) -> list[str] | None:
    if not path.exists():
        return None
    with path.open(newline="", encoding="utf-8") as f:
        return [row["prompt"].strip() for row in csv.DictReader(f) if row["prompt"].strip()]


G5_VERDICTS = ("ok", "duplicate")  # ok: not a duplicate; blank: not reviewed yet


def load_g5_reviewed(path: Path = G5_REVIEWED) -> dict[tuple[str, str], str]:
    """(prompt, base-game prompt) -> "ok" or "duplicate"; rows with a blank verdict
    aren't reviewed yet and are left out."""
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        out = {}
        for row in csv.DictReader(f):
            verdict = (row["verdict"] or "").strip().lower()
            if verdict and verdict not in G5_VERDICTS:
                raise ValueError(f"{path.name}: verdict must be ok, duplicate, or blank, got {verdict!r}")
            if verdict:
                out[(row["prompt"].strip(), row["base_prompt"].strip())] = verdict
        return out


def add_g5_rows(result: G5Result, path: Path = G5_REVIEWED) -> int:
    """Add each near match the file doesn't list yet, with a blank verdict for a person
    to fill in; returns how many were added."""
    rows: list[dict[str, str]] = []
    if path.exists():
        with path.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    listed = {(r["prompt"].strip(), r["base_prompt"].strip()) for r in rows}
    new = [{"prompt": p.prompt, "base_prompt": b, "verdict": "", "why": why}
           for p, b, why in result.near if (p.prompt, b) not in listed]
    if new:
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["prompt", "base_prompt", "verdict", "why"], extrasaction="ignore")
            w.writeheader()
            w.writerows(rows + new)
    return len(new)


def g5(prompts: list[Prompt], base: list[str]) -> G5Result:
    """Matches and near matches of every prompt not already rejected."""
    keys = {g5_key(b) for b in base}
    result = G5Result([], [])
    for p in prompts:
        if p.status == "rejected" or not p.prompt:
            continue
        if g5_key(p.prompt) in keys:
            result.matches.append(p)
            continue
        for b in base:
            if why := g5_near(p.prompt, b):
                result.near.append((p, b, why))
    return result


def place(p: Prompt) -> str:
    """Where a prompt is, without its text."""
    return f"line {p.line} ({f'card {p.card}, {p.difficulty}' if p.card else 'pool'}, {p.status})"


def g5_problems(result: G5Result, reviewed: dict[tuple[str, str], str]) -> tuple[list[str], list[str]]:
    """Errors (matches, and near matches reviewed as duplicates) and warnings (near
    matches nobody has reviewed), without prompt text."""
    errors = [f"{place(p)}: matches a base-game prompt (G5)" for p in result.matches]
    warnings = []
    for p, b, why in result.near:
        verdict = reviewed.get((p.prompt, b))
        if verdict == "duplicate":
            errors.append(f"{place(p)}: reviewed as a duplicate of a base-game prompt (G5)")
        elif verdict is None:
            warnings.append(f"{place(p)}: close to a base-game prompt ({why}); review it (G5)")
    if errors or warnings:
        warnings.append(f"G5: names are in {G5_REPORT.relative_to(ROOT)} after `cards.py g5`")
    return errors, warnings


def g5_report(result: G5Result, reviewed: dict[tuple[str, str], str]) -> str:
    """Markdown naming both sides of every match and near match, for private/ only."""
    out = ["# G5: base-game duplicates", "", "Private: names base-game prompts. Generated by"
           " `cards.py g5`, so don't edit it: record decisions on near matches in"
           " `g5-reviewed.csv`, whose verdict column takes ok (not a duplicate) or duplicate.", "",
           f"## Matches ({len(result.matches)}): rejected by G5", "",
           "| Line | Card | Band | Status | Prompt |", "|---|---|---|---|---|"]
    for p in sorted(result.matches, key=lambda p: (p.card is None, p.card or 0, p.line)):
        out.append(f"| {p.line} | {p.card or ''} | {p.difficulty} | {p.status} | {p.prompt} |")
    out += ["", f"## Near matches ({len(result.near)}): a person decides", "",
            "| Line | Card | Status | Prompt | Base-game prompt | Why | Reviewed |", "|---|---|---|---|---|---|---|"]
    for p, b, why in result.near:
        out.append(f"| {p.line} | {p.card or ''} | {p.status} | {p.prompt} | {b} | {why} |"
                   f" {reviewed.get((p.prompt, b), '')} |")
    return "\n".join(out) + "\n"


def load(path: Path) -> tuple[list[Prompt], list[str]]:
    errors: list[str] = []
    prompts: list[Prompt] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            errors.append(f"{path.name}: header must be exactly: {','.join(COLUMNS)}")
            return prompts, errors
        for i, row in enumerate(reader, start=2):
            row = {k: (v or "").strip() for k, v in row.items()}
            card = None
            if row["card"]:
                if not row["card"].isdigit() or int(row["card"]) < 1:
                    errors.append(f"line {i}: card must be a positive integer or blank")
                    continue
                card = int(row["card"])
            prompts.append(Prompt(i, card, row["difficulty"].lower(), row["prompt"], row["category"],
                                  row["source"], row["license"], row["status"].lower(), row["notes"]))
    return prompts, errors


def check(prompts: list[Prompt]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen: dict[str, Prompt] = {}
    by_card: dict[int, list[Prompt]] = defaultdict(list)
    for p in prompts:
        where = f"line {p.line} ({p.prompt!r})"
        if not p.prompt:
            errors.append(f"line {p.line}: prompt is empty")
        if p.difficulty not in DIFFICULTIES:
            errors.append(f"{where}: difficulty must be one of {', '.join(DIFFICULTIES)}")
        if p.status not in STATUSES:
            errors.append(f"{where}: status must be one of {', '.join(sorted(STATUSES))}")
        if not p.source or not p.license:
            errors.append(f"{where}: source and license are required")
        if p.prompt and not p.prompt[0].isupper() and not p.prompt[0].isdigit():
            warnings.append(f"{where}: should start with a capital letter")
        if len(p.prompt) > MAX_PROMPT_CHARS:
            warnings.append(f"{where}: longer than {MAX_PROMPT_CHARS} characters")
        if p.status in ("rejected", "example"):
            if p.card is not None:
                errors.append(f"{where}: {p.status} prompts must not be assigned to a card")
            if p.status == "rejected":
                continue
        key = normalize(p.prompt)
        if key in seen:
            errors.append(f"{where}: duplicate of line {seen[key].line} ({seen[key].prompt!r})")
        else:
            seen[key] = p
        if p.card is not None:
            by_card[p.card].append(p)
    for card, items in sorted(by_card.items()):
        for d in DIFFICULTIES:
            n = sum(1 for p in items if p.difficulty == d)
            if n != 3:
                errors.append(f"card {card}: has {n} {d} prompts, needs exactly 3")
    return errors, warnings


def rubric_name_errors(prompts: list[Prompt], named: list[str], played: set[str]) -> list[str]:
    """The rubric may name only reserved examples and rejected prompts nobody has played,
    and examples are never played (prompt-guidelines.md, "Rubric examples"). `named` is
    the prompts the rubric text names; `played` holds normalized prompts from the logs."""
    by_prompt = {p.prompt: p for p in prompts}
    errors = []
    for name in named:
        p = by_prompt[name]
        if p.status == "example" or (p.status == "rejected" and normalize(name) not in played):
            continue
        why = "played" if normalize(name) in played else p.status + (f", card {p.card}" if p.card else "")
        errors.append(f"line {p.line} ({name!r}, {why}) is named in the rubric; only examples and"
                      " unplayed rejected prompts may be (reword, or use an example)")
    for p in prompts:
        if p.status == "example" and normalize(p.prompt) in played:
            errors.append(f"line {p.line} ({p.prompt!r}): examples must never be played")
    return errors


def cards_from(prompts: list[Prompt]) -> dict[int, list[Prompt]]:
    """Card number -> its 9 prompts in print order (blue, red, black; file order within a band)."""
    by_card: dict[int, list[Prompt]] = defaultdict(list)
    for p in prompts:
        if p.card is not None and p.status != "rejected":
            by_card[p.card].append(p)
    return {c: sorted(items, key=lambda p: (DIFFICULTIES.index(p.difficulty), p.line))
            for c, items in sorted(by_card.items())}


def parse_ranges(spec: str) -> set[int]:
    out: set[int] = set()
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


# --- PDF --------------------------------------------------------------------

def build_pdf(cards: dict[int, list[Prompt]], out: Path, cut_lines: bool, version: str) -> int:
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch, mm
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen.canvas import Canvas

    # MTG size is 63.5 x 88.9 mm; 3 mm smaller each way so hand-cut cards slide into sleeves easily
    card_w, card_h = CARD_WIDTH_MM * mm, CARD_HEIGHT_MM * mm
    cols, rows = 3, 3
    page_w, page_h = letter
    x0 = (page_w - cols * card_w) / 2            # side margins
    y0 = (page_h - rows * card_h) / 2            # 0.25 in top/bottom margins

    band_colors = {"blue": HexColor("#1f78c8"), "red": HexColor("#d0312d"), "black": HexColor("#222222")}
    band_fills = {"blue": HexColor("#eaf3fb"), "red": HexColor("#fcebea"), "black": HexColor("#e4e4e4")}
    font, bold = "Helvetica", "Helvetica-Bold"

    def fit_size(text: str, max_w: float, size: float, min_size: float = 6.5) -> float:
        while size > min_size and stringWidth(text, font, size) > max_w:
            size -= 0.25
        return size

    def draw_card(c: Canvas, x: float, y: float, number: int, prompts: list[Prompt]) -> None:
        pad = 0.13 * inch
        header_h = 0.24 * inch
        gap = 0.06 * inch
        # header: set mark and card number
        c.setFillColor(HexColor("#666666"))
        c.setFont(bold, 7)
        c.drawString(x + pad, y + card_h - pad - 7, SET_MARK)
        c.setFont(font, 7)
        c.drawString(x + pad + stringWidth(SET_MARK + " ", bold, 7), y + card_h - pad - 7, f"v{version}")
        c.drawRightString(x + card_w - pad, y + card_h - pad - 7, f"#{number:03d}")
        # bands
        top = y + card_h - pad - header_h
        band_h = (top - (y + pad) - 2 * gap) / 3
        for b, diff in enumerate(DIFFICULTIES):
            by = top - (b + 1) * band_h - b * gap
            bx, bw = x + pad, card_w - 2 * pad
            c.setStrokeColor(band_colors[diff])
            c.setFillColor(band_fills[diff])
            c.setLineWidth(1.2)
            c.roundRect(bx, by, bw, band_h, 6, stroke=1, fill=1)
            items = [p for p in prompts if p.difficulty == diff]
            line_h = band_h / 3
            for i, p in enumerate(items):
                n = b * 3 + i + 1
                cy = by + band_h - (i + 0.5) * line_h
                r = 0.075 * inch
                cx = bx + 0.06 * inch + r
                c.setFillColor(band_colors[diff])
                c.circle(cx, cy, r, stroke=0, fill=1)
                c.setFillColor(white)
                c.setFont(bold, 7)
                c.drawCentredString(cx, cy - 2.5, str(n))
                tx = cx + r + 0.06 * inch
                max_w = bx + bw - 0.06 * inch - tx
                size = fit_size(p.prompt, max_w, 10.5)
                c.setFillColor(HexColor("#111111"))
                c.setFont(font, size)
                c.drawString(tx, cy - size * 0.35, p.prompt)

    def draw_cut_marks(c: Canvas) -> None:
        c.setStrokeColor(HexColor("#888888"))
        c.setLineWidth(0.4)
        off, ln = 0.04 * inch, 0.18 * inch
        xs = [x0 + i * card_w for i in range(cols + 1)]
        ys = [y0 + j * card_h for j in range(rows + 1)]
        for xv in xs:
            c.line(xv, y0 - off, xv, y0 - off - ln)
            c.line(xv, y0 + rows * card_h + off, xv, y0 + rows * card_h + off + ln)
        for yv in ys:
            c.line(x0 - off, yv, x0 - off - ln, yv)
            c.line(x0 + cols * card_w + off, yv, x0 + cols * card_w + off + ln, yv)

    out.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(out), pagesize=letter)
    c.setTitle(f"New Notions v{version}: an unofficial fan expansion for Concept")
    items = list(cards.items())
    per_page = cols * rows
    pages = 0
    corners: set[tuple[float, float]] = set()
    for start in range(0, len(items), per_page):
        for k, (number, prompts) in enumerate(items[start:start + per_page]):
            col, row = k % cols, k // cols
            x = x0 + col * card_w
            y = y0 + (rows - 1 - row) * card_h
            if cut_lines:  # faint "+" at each card corner, so marks survive the first round of cuts
                corners.update({(x, y), (x + card_w, y), (x, y + card_h), (x + card_w, y + card_h)})
            draw_card(c, x, y, number, prompts)
        c.setStrokeColor(HexColor("#d4d4d4"))
        c.setLineWidth(0.3)
        arm = 1.5 * mm
        for cx, cy in corners:
            c.line(cx - arm, cy, cx + arm, cy)
            c.line(cx, cy - arm, cx, cy + arm)
        corners.clear()
        draw_cut_marks(c)
        c.setFillColor(HexColor("#999999"))
        c.setFont(font, 6)
        # rotated into the left margin, alongside the middle row, clear of the cut marks
        c.saveState()
        c.translate(x0 / 2 + 2, page_h / 2)
        c.rotate(90)
        c.drawCentredString(0, 0, "Print at 100% / Actual size. Unofficial fan expansion for Concept. CC BY-NC-SA 4.0")
        c.restoreState()
        c.showPage()
        pages += 1
    c.save()
    return pages


# --- CLI --------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "pdf", "g5"):
        sp = sub.add_parser(name)
        sp.add_argument("--data", type=Path, default=DEFAULT_DATA)
        if name == "pdf":
            sp.add_argument("--out", type=Path, default=DEFAULT_OUT)
            sp.add_argument("--cards", help="card numbers to print, e.g. 1-9,12")
            sp.add_argument("--status", default="draft,approved",
                            help="only print cards whose prompts all have one of these statuses")
            sp.add_argument("--no-cut-lines", dest="cut_lines", action="store_false",
                            help="omit the faint + marks at card corners (margin cut marks only)")
    args = ap.parse_args(argv)

    prompts, errors = load(args.data)
    version = ""
    try:
        version = read_version()
    except (OSError, ValueError) as e:
        errors.append(str(e))
    if not errors:
        check_errors, warnings = check(prompts)
        errors += check_errors
        if args.data == DEFAULT_DATA:  # reviewed overlap conflicts (data/overlap-reviewed.csv)
            import overlap

            try:
                errors += overlap.conflicts_on_cards(prompts, overlap.load_reviewed())
            except ValueError as e:
                errors.append(str(e))
            import playtest_logs
            import rubric

            text = rubric.rubric_text((ROOT / rubric.GUIDELINES).read_text(encoding="utf-8"))
            played = {normalize(g.prompt) for g in playtest_logs.load_logs()}
            errors += rubric_name_errors(prompts, rubric.named_in(text, [p.prompt for p in prompts]), played)
        base = load_base_game()
        if base is None:
            print(f"note: {BASE_GAME.relative_to(ROOT)} is missing, so G5 is skipped", file=sys.stderr)
            if args.cmd == "g5":
                return 1
        else:
            try:
                reviewed = load_g5_reviewed()
            except ValueError as e:
                errors.append(str(e))
                reviewed = {}
            result = g5(prompts, base)
            g5_errors, g5_warnings = g5_problems(result, reviewed)
            errors += g5_errors
            warnings += g5_warnings
            if args.cmd == "g5":
                G5_REPORT.write_text(g5_report(result, reviewed), encoding="utf-8")
                added = add_g5_rows(result)
                if added:
                    print(f"G5: added {added} near matches to {G5_REVIEWED.relative_to(ROOT)};"
                          " set each verdict to ok or duplicate")
                open_near = sum(1 for p, b, _ in result.near if (p.prompt, b) not in reviewed)
                print(f"G5: {len(result.matches)} matches, {len(result.near)} near matches"
                      f" ({open_near} not reviewed); names in {G5_REPORT.relative_to(ROOT)}")
                return 0
        for w in warnings:
            print(f"warning: {w}", file=sys.stderr)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if errors:
        return 1

    cards = cards_from(prompts)
    if args.cmd == "check":
        pool = sum(1 for p in prompts if p.card is None and p.status not in ("rejected", "example"))
        print(f"OK: v{version}, {len(prompts)} prompts, {len(cards)} cards, {pool} unassigned")
        return 0

    allowed = {s.strip() for s in args.status.split(",")}
    cards = {n: ps for n, ps in cards.items() if all(p.status in allowed for p in ps)}
    if args.cards:
        wanted = parse_ranges(args.cards)
        cards = {n: ps for n, ps in cards.items() if n in wanted}
    if not cards:
        print("error: no cards match the filters", file=sys.stderr)
        return 1
    pages = build_pdf(cards, args.out, args.cut_lines, version)
    print(f"Wrote {args.out} (v{version}, {len(cards)} cards, {pages} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
