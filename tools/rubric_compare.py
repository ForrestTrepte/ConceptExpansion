"""Compare rubric versions on the same prompts (`rubric.py compare <rev> <rev> ...`).

Each version is a docs revision with rank-phase runs of the `played` and `ineg-sample`
sets. Only prompts every version scored, and that no version's rubric names, count, so
the versions are compared on exactly the same items:

- **Tabletop:** our prompts with tabletop games: ρ with the outcome (solved in one step
  < solved < failed < skipped) and with the group's difficulty rating.
- **IneG:** the sample's targets: ρ with the guess and step ratios. Counts and
  statistics only, never a target, so the report can be committed.

Intervals are 95% percentile intervals from bootstrap resamples of the prompts. Every
version uses the same resamples, so the differences between versions are paired. With
`--samples N`, only each run's first N samples are used, so a 1-sample run of a new
version can be compared with sample 1 of an older one. See docs/prompt-pipeline.md,
"Comparing rubric versions".
"""

from __future__ import annotations

import csv
import json
import random
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from outcomes import LEVELS, TargetEffort, our_outcomes
from playtest_logs import DIFFICULTIES
from rubric import PRIVATE, RUBRIC_DIR, ROOT, git, run_id, runs_dir, summarize
from rubric_eval import auc, features, our_items, spearman

BOOT = 2000
SEED = 0  # fixed, so a report comes out the same every time
VERSIONS = RUBRIC_DIR / "versions.csv"  # rev, label, name, description of each version
MEASURES = ("points", "level", "model_level", "d1_foothold", "built", "far", "d3_exact_wording")
HEADLINE = "points"
BAND_LEVEL = {"Blue": LEVELS.index("easy"), "Red": LEVELS.index("medium"), "Black": LEVELS.index("hard")}


@dataclass
class Section:
    """One set of shared items: per-version features, and the outcomes to check them
    against (each maps an item to a value; items without one are skipped)."""
    title: str
    feats: list[dict[str, dict[str, float]]]  # per version: item -> measure -> value
    items: list[str]
    outcomes: list[tuple[str, dict[str, float]]]
    unsolved: dict[str, bool]
    level_truth: dict[str, float]  # item -> level index the prediction should match
    truth_name: str
    left_out: int  # items scored by every version but named in some rubric
    unsolved_name: str = "unsolved"


@dataclass(frozen=True)
class Version:
    """How reports name a rubric version: a short label (a letter) and a name, from
    rubric/versions.csv. A version that isn't listed is labeled by its short rev."""
    rev: str
    label: str
    name: str = ""
    description: str = ""

    @property
    def head(self) -> str:
        return f"{self.label}: {self.name}" if self.name else self.label


def load_versions(path: Path = VERSIONS) -> dict[str, Version]:
    """Listed versions by their 7-character rev."""
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = {r["rev"][:7]: Version(r["rev"][:7], r["label"], r["name"], r["description"]) for r in rows}
    labels = [v.label for v in out.values()]
    if len(set(labels)) != len(labels) or len(out) != len(rows):
        raise ValueError(f"{path}: each rev and label must appear once")
    return out


def name_versions(revs: Sequence[str], listed: dict[str, Version]) -> list[Version]:
    out = [listed.get(r[:7], Version(r[:7], r[:7])) for r in revs]
    if len({v.label for v in out}) != len(out):
        raise ValueError("two versions have the same label")
    return out


def full_rev(rev: str) -> str:
    return git("rev-parse", "--verify", f"{rev}^{{commit}}").strip()


def truncated_feats(run: dict[str, Any], samples: int | None) -> dict[str, dict[str, float]]:
    """Features per prompt from the run's first `samples` samples (all if None)."""
    out = {}
    for r in run["results"]:
        mine = r["samples"][:samples] if samples else r["samples"]
        f = features({"samples": mine, "summary": summarize(r["prompt"], mine)})
        if f is not None:
            out[r["prompt"]] = f
    return out


def shared(runs: Sequence[dict[str, Any]], feats: Sequence[dict[str, dict[str, float]]],
           wanted: Callable[[str], bool]) -> tuple[list[str], int]:
    """Items every version scored and `wanted` accepts, minus those any rubric names
    (sorted); and how many were left out for being named."""
    common = set.intersection(*(set(f) for f in feats))
    common = {p for p in common if wanted(p)}
    named = set().union(*(set(r["named_in_rubric"]) for r in runs))
    return sorted(common - named), len(common & named)


def draws(n: int, boot: int = BOOT, seed: int = SEED) -> list[list[int]]:
    rng = random.Random(seed)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(boot)]


def interval(values: Sequence[float]) -> tuple[float, float] | None:
    if len(values) < 20:
        return None
    s = sorted(values)
    return s[int(0.025 * (len(s) - 1))], s[int(0.975 * (len(s) - 1))]


Stat = Callable[[Sequence[int]], "float | None"]
Interval = tuple[float, float] | None


def bootstrap(stats: Sequence[Stat], n: int,
              idx: Sequence[Sequence[int]]) -> list[tuple[float | None, Interval, Interval]]:
    """For each stat: its value on all items, its interval, and the interval of its
    difference from the first stat (paired: the same resamples for all)."""
    whole = [s(range(n)) for s in stats]
    per: list[list[float]] = [[] for _ in stats]
    diff: list[list[float]] = [[] for _ in stats]
    for d in idx:
        vals = [s(d) for s in stats]
        for i, v in enumerate(vals):
            if v is not None:
                per[i].append(v)
                if vals[0] is not None:
                    diff[i].append(v - vals[0])
    return [(whole[i], interval(per[i]), interval(diff[i]) if i else None) for i in range(len(stats))]


def rho_stat(xs: Sequence[float], ys: Sequence[float | None]) -> Stat:
    def stat(d: Sequence[int]) -> float | None:
        a, b = [], []
        for i in d:
            y = ys[i]
            if y is not None:
                a.append(xs[i])
                b.append(y)
        return spearman(a, b)
    return stat


def auc_stat(xs: Sequence[float], bad: Sequence[bool]) -> Stat:
    return lambda d: auc([xs[i] for i in d if bad[i]], [xs[i] for i in d if not bad[i]])


def bias_stat(xs: Sequence[float], truth: Sequence[float | None]) -> Stat:
    def stat(d: Sequence[int]) -> float | None:
        gaps = [xs[i] - t for i in d if (t := truth[i]) is not None]
        return statistics.mean(gaps) if gaps else None
    return stat


def num(x: float | None, digits: int = 2) -> str:
    return "–" if x is None else f"{x:+.{digits}f}"


def ci(c: tuple[float, float] | None, digits: int = 2) -> str:
    return "" if c is None else f" [{num(c[0], digits)}, {num(c[1], digits)}]"


def verdict(c: tuple[float, float] | None) -> str:
    if c is None:
        return "not enough data"
    if c[0] > 0:
        return "better"
    if c[1] < 0:
        return "worse"
    return "no clear difference"


def section_markdown(s: Section, labels: Sequence[str], boot: int = BOOT,
                     heads: Sequence[str] | None = None) -> list[str]:
    """`labels` name the versions in differences ("b − a"); `heads` (default: the
    labels) head their columns and rows."""
    heads = list(heads or labels)
    n = len(s.items)
    unsolved = sum(s.unsolved.get(p, False) for p in s.items)
    out = [f"## {s.title}: {n} prompts, {unsolved} {s.unsolved_name}", ""]
    if s.left_out:
        out += [f"{s.left_out} more were left out because a version's rubric names them.", ""]
    if n < 4:
        return out + ["Too few shared prompts to compare.", ""]
    idx = draws(n, boot)

    def col(v: int) -> list[float]:
        return [s.feats[v][p][HEADLINE] for p in s.items]

    vs = range(len(labels))

    # Headline: points against each outcome, per version, and each version minus the first.
    out += [f"**Points against play.** ρ per version, then each version minus {heads[0]}"
            " (a positive difference means it tracks play better).", ""]
    out += ["| Outcome | " + " | ".join(heads) + " | " + " | ".join(f"{labels[v]} − {labels[0]}" for v in vs if v) + " |",
            "|---|" + "---|" * (2 * len(labels) - 1)]
    rows: list[tuple[str, list[Stat]]] = []
    for name, outcome in s.outcomes:
        ys = [outcome.get(p) for p in s.items]
        rows.append((f"ρ {name}", [rho_stat(col(v), ys) for v in vs]))
    bad = [s.unsolved.get(p, False) for p in s.items]
    if 0 < sum(bad) < n:
        rows.append((f"AUC {s.unsolved_name}", [auc_stat(col(v), bad) for v in vs]))
    for label, stats in rows:
        res = bootstrap(stats, n, idx)
        cells = [num(w) + ci(c) for w, c, _ in res]
        diffs = [f"{num(w - res[0][0] if w is not None and res[0][0] is not None else None)}{ci(d)}: {verdict(d)}"
                 for w, _, d in res[1:]]
        out.append(f"| {label} | " + " | ".join(cells + diffs) + " |")
    out.append("")

    # Level bias: predicted level minus the truth, in levels (+1 = one level too hard).
    truth = [s.level_truth.get(p) for p in s.items]
    if any(t is not None for t in truth):
        lv = [[s.feats[v][p]["level"] for p in s.items] for v in vs]
        res = bootstrap([bias_stat(lv[v], truth) for v in vs], n, idx)
        out += [f"**Level bias** against {s.truth_name}: the mean of predicted level minus it,"
                " in levels (−1 means a full level too easy).", "",
                "| | " + " | ".join(heads) + " |", "|---|" + "---|" * len(labels),
                "| Bias | " + " | ".join(num(w) + ci(c) for w, c, _ in res) + " |", ""]
        out += ["Predicted levels (count of prompts):", "",
                "| Version | " + " | ".join(LEVELS) + " |", "|---|" + "---|" * len(LEVELS)]
        for v in vs:
            counts = [sum(1 for x in lv[v] if x == i) for i in range(len(LEVELS))]
            out.append(f"| {heads[v]} | " + " | ".join(str(c) for c in counts) + " |")
        out.append("")

    # Every measure, point estimates only.
    out += ["**Every measure** (ρ, no intervals). (↓): high values should mean easier.", "",
            "| Measure | Outcome | " + " | ".join(heads) + " |", "|---|---|" + "---|" * len(labels)]
    for m in MEASURES:
        for name, outcome in s.outcomes:
            ys = [outcome.get(p) for p in s.items]
            cells = [num(rho_stat([s.feats[v][p][m] for p in s.items], ys)(range(n))) for v in vs]
            arrow = " (↓)" if m == "d1_foothold" else ""
            out.append(f"| {m}{arrow} | {name} | " + " | ".join(cells) + " |")
    out.append("")
    return out


def tabletop_section(runs: Sequence[dict[str, Any]], samples: int | None) -> Section:
    games = [g for g in our_outcomes() if g.kind == "tabletop"]
    items = dict(our_items(games))
    feats = [truncated_feats(r, samples) for r in runs]
    prompts, left_out = shared(runs, feats, lambda p: p in items)
    return Section(
        "Tabletop", feats, prompts,
        [("outcome", {p: items[p]["effort"] for p in prompts}),
         ("difficulty rating", {p: items[p]["difficulty"] for p in prompts if "difficulty" in items[p]})],
        {p: bool(items[p]["unsolved"]) for p in prompts},
        {p: items[p]["difficulty"] for p in prompts if "difficulty" in items[p]},
        "the group's difficulty rating", left_out)


def ineg_section(runs: Sequence[dict[str, Any]], samples: int | None,
                 targets: dict[str, TargetEffort]) -> Section:
    feats = [truncated_feats(r, samples) for r in runs]
    prompts, left_out = shared(runs, feats, lambda p: p in targets)
    return Section(
        "IneG sample", feats, prompts,
        [("guess ratio", {p: statistics.mean(targets[p].guess_ratios) for p in prompts}),
         ("step ratio", {p: statistics.mean(targets[p].step_ratios) for p in prompts})],
        {p: targets[p].found_rate < 1 for p in prompts},
        {p: float(BAND_LEVEL[targets[p].band]) for p in prompts},
        "the designers' band (Blue = easy, Red = medium, Black = hard)", left_out,
        "given up at least once")


def load_run(set_name: str, rev: str) -> dict[str, Any] | None:
    path = runs_dir(set_name) / f"{run_id(set_name, 'rank', rev)}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def report(revs: Sequence[str], samples: int | None) -> str:
    versions = name_versions(revs, load_versions())
    out = [
        "# Rubric comparison: " + ", ".join(v.head for v in versions),
        "",
        "Generated by `tools/rubric.py compare`; don't edit by hand. Rank phase, "
        + (f"first {samples} sample(s) of each run." if samples else "every sample of each run."),
        "",
        "**How to read it.** ρ (Spearman) near +1 means prompts with more points took more"
        " effort in play; 0 means no relation. AUC is the chance an unsolved prompt scores"
        " more points than a solved one (0.5 = no signal). Brackets are 95% intervals from"
        f" {BOOT:,} resamples of the prompts; every version uses the same resamples, so a"
        " difference whose interval stays above 0 is a real improvement, below 0 a real"
        " loss, and across 0 within noise. Only prompts every version scored and no"
        " version's rubric names are used. Versions are named in `rubric/versions.csv`.",
        "",
    ]
    for v, rev in zip(versions, revs):
        date, subject = git("show", "-s", "--format=%cs%n%s", rev).strip().split("\n", 1)
        out.append(f"- **{v.head}** (`{rev[:7]}`, {date}): {v.description or subject}")
    out.append("")
    letters = [v.label for v in versions]
    heads = [v.head for v in versions]
    played = [load_run("played", r) for r in revs]
    found = [r for r in played if r is not None]
    if len(found) == len(revs):
        out += section_markdown(tabletop_section(found, samples), letters, heads=heads)
    else:
        missing = [rev[:7] for rev, r in zip(revs, played) if r is None]
        out += ["## Tabletop", "", f"Not scored yet at {', '.join(missing)} (`played` set).", ""]
    if (PRIVATE / "logs").exists():
        from outcomes import load_ineg

        ineg = [load_run("ineg-sample", r) for r in revs]
        found = [r for r in ineg if r is not None]
        if len(found) == len(revs):
            out += section_markdown(ineg_section(found, samples, load_ineg()), letters, heads=heads)
        else:
            missing = [rev[:7] for rev, r in zip(revs, ineg) if r is None]
            out += ["## IneG sample", "", f"Not scored yet at {', '.join(missing)} (`ineg-sample` set).", ""]
    else:
        out += ["## IneG sample", "", "Left out: `private/` isn't present.", ""]
    return "\n".join(out)


def cmd_compare(revs: Sequence[str], samples: int | None) -> int:
    full = [full_rev(r) for r in revs]
    text = report(full, samples)
    name = "-".join(r[:7] for r in full) + (f"-s{samples}" if samples else "")
    path = RUBRIC_DIR / "compare" / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"\nwrote {Path(path).relative_to(ROOT)}")
    return 0
