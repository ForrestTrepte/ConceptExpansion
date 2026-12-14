"""Compare difficulty-points formulas and level cuts on one rubric version's stored
replies (`rubric.py formulas <rev>`). No model calls: code turns the measures each
reply scored into points and levels, so any formula can be computed from old runs.

- **Formulas** are compared like rubric versions (`rubric.py compare`): each one's
  points against play, on the tabletop prompts and the IneG sets, with paired bootstrap
  intervals for its difference from the current formula.
- **Level cuts** (the fewest points for medium and for hard) are fit for each formula
  by minimizing the mean absolute level error, averaged with equal weight over the
  group's difficulty ratings (tabletop) and the designers' bands (IneG). Held-out
  error: tabletop by leave-one-out, IneG on `ineg-confirm` with cuts fit on
  `ineg-sample`. The too-hard rules don't change.

The report states the pass marks of 2026-12-14 (README, Decisions) and whether each
candidate meets them. Its IneG sections give statistics only, never a target. See
docs/prompt-pipeline.md, "Testing a points formula".
"""

from __future__ import annotations

import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from outcomes import LEVELS, TargetEffort, our_outcomes
from rubric import CUTS, PRIVATE, RUBRIC_DIR, ROOT, TOO_HARD_POINTS, level_of, median_level
from rubric_compare import (BAND_LEVEL, Stat, auc_stat, bootstrap, ci, draws, full_rev, load_run,
                            num, rho_stat, verdict)
from rubric_eval import our_items

Sample = dict[str, Any]
Cuts = tuple[int, int]

# Pass marks (README, Decisions, 2026-12-14).
FORMULA_GAIN = 0.05  # mean ρ gain over the guess and step ratios on ineg-confirm
TABLETOP_SLACK = 0.05  # how much lower its ρ with the tabletop outcome may be
CUTS_GAIN = 0.05  # how much lower the held-out level error must be, in levels
CONFIRM = "ineg-confirm"


@dataclass(frozen=True)
class Formula:
    key: str  # short, for differences ("F1 − now")
    text: str
    points: Callable[[Sample], int]


def _foothold(s: Sample) -> int:
    return 3 - int(s["score"]["d1_foothold"])


FORMULAS = (
    Formula("now", "(3 − D1) + built + 3 × far + D3 + open neighbors (current)",
            lambda s: int(s["computed"]["points"])),
    Formula("F1", "(3 − D1) + built + 3 × far",
            lambda s: _foothold(s) + s["computed"]["built"] + 3 * s["computed"]["far"]),
    Formula("F2", "(3 − D1) + built",
            lambda s: _foothold(s) + s["computed"]["built"]),
)
CANDIDATE = "F1"  # the formula the pass mark is for


def valid(samples: Sequence[Sample]) -> list[Sample]:
    return [s for s in samples if s.get("score")]


def prompt_points(f: Formula, samples: Sequence[Sample]) -> float:
    return statistics.mean(f.points(s) for s in samples)


def prompt_level(f: Formula, samples: Sequence[Sample], cuts: Cuts) -> int:
    """The median of the samples' levels (as `summarize` takes it), as an index into LEVELS."""
    levels = [level_of(f.points(s), cuts=cuts,
                       too_easy=bool(s["score"]["one_icon_gives_away"] or s["score"]["g6_pictured"]),
                       too_hard=s["score"]["d1_foothold"] == 0 or s["computed"]["none"] > 0)
              for s in samples]
    return LEVELS.index(median_level(levels))


@dataclass
class Dataset:
    """One set's items (each prompt's valid samples) and what to check them against."""
    name: str
    samples: dict[str, list[Sample]]
    outcomes: list[tuple[str, dict[str, float]]]
    unsolved: dict[str, bool]
    unsolved_name: str
    truth: dict[str, float]  # item -> the level index a prediction should match
    truth_name: str
    mean_of_outcomes: bool = False  # add a row for the mean of the outcomes' ρ (IneG)

    @property
    def items(self) -> list[str]:
        return sorted(self.samples)


def run_samples(run: dict[str, Any], wanted: Callable[[str], bool]) -> dict[str, list[Sample]]:
    named = set(run["named_in_rubric"])
    return {r["prompt"]: ok for r in run["results"]
            if wanted(r["prompt"]) and r["prompt"] not in named and (ok := valid(r["samples"]))}


def tabletop_data(run: dict[str, Any]) -> Dataset:
    games = [g for g in our_outcomes() if g.kind == "tabletop"]
    items = dict(our_items(games))
    samples = run_samples(run, lambda p: p in items)
    return Dataset(
        "Tabletop", samples,
        [("outcome", {p: items[p]["effort"] for p in samples}),
         ("difficulty rating", {p: items[p]["difficulty"] for p in samples if "difficulty" in items[p]})],
        {p: bool(items[p]["unsolved"]) for p in samples}, "unsolved",
        {p: items[p]["difficulty"] for p in samples if "difficulty" in items[p]},
        "the group's difficulty rating")


def ineg_data(name: str, run: dict[str, Any], targets: dict[str, TargetEffort]) -> Dataset:
    samples = run_samples(run, lambda p: p in targets)
    return Dataset(
        name, samples,
        [("guess ratio", {p: statistics.mean(targets[p].guess_ratios) for p in samples}),
         ("step ratio", {p: statistics.mean(targets[p].step_ratios) for p in samples})],
        {p: targets[p].found_rate < 1 for p in samples}, "given up at least once",
        {p: float(BAND_LEVEL[targets[p].band]) for p in samples},
        "the designers' band", mean_of_outcomes=True)


# Points against play ------------------------------------------------------------------


def mean_stat(stats: Sequence[Stat]) -> Stat:
    def stat(d: Sequence[int]) -> float | None:
        vals = [s(d) for s in stats]
        return None if any(v is None for v in vals) else statistics.mean(v for v in vals if v is not None)
    return stat


def points_rows(data: Dataset, formulas: Sequence[Formula],
                boot: int) -> list[tuple[str, list[tuple[float | None, Any, Any]]]]:
    """Per row (each outcome's ρ, their mean for IneG, the AUC): each formula's value,
    interval, and paired difference from the first formula."""
    items = data.items
    n = len(items)
    idx = draws(n, boot)
    cols = [[prompt_points(f, data.samples[p]) for p in items] for f in formulas]
    rows: list[tuple[str, list[Stat]]] = []
    for name, outcome in data.outcomes:
        ys = [outcome.get(p) for p in items]
        rows.append((f"ρ {name}", [rho_stat(c, ys) for c in cols]))
    if data.mean_of_outcomes:
        rows.append(("ρ mean of the two", [mean_stat([stats[i] for _, stats in rows])
                                           for i in range(len(formulas))]))
    bad = [data.unsolved[p] for p in items]
    if 0 < sum(bad) < n:
        rows.append((f"AUC {data.unsolved_name}", [auc_stat(c, bad) for c in cols]))
    return [(label, bootstrap(stats, n, idx)) for label, stats in rows]


def points_markdown(data: Dataset, formulas: Sequence[Formula], boot: int) -> list[str]:
    n = len(data.items)
    bad = sum(data.unsolved[p] for p in data.items)
    keys = [f.key for f in formulas]
    out = [f"### {data.name}: {n} prompts, {bad} {data.unsolved_name}", "",
           "| | " + " | ".join(keys) + " | " + " | ".join(f"{k} − {keys[0]}" for k in keys[1:]) + " |",
           "|---|" + "---|" * (2 * len(keys) - 1)]
    for label, res in points_rows(data, formulas, boot):
        cells = [num(w) + ci(c) for w, c, _ in res]
        diffs = [f"{num(None if w is None or res[0][0] is None else w - res[0][0])}{ci(d)}: {verdict(d)}"
                 for w, _, d in res[1:]]
        out.append(f"| {label} | " + " | ".join(cells + diffs) + " |")
    return out + [""]


def gain(rows: Sequence[tuple[str, list[tuple[float | None, Any, Any]]]], label: str, i: int) -> float | None:
    """Formula i's value minus the first formula's in the row with this label."""
    res = dict(rows)[label]
    a, b = res[0][0], res[i][0]
    return None if a is None or b is None else b - a


# Level cuts ---------------------------------------------------------------------------


def grid() -> list[Cuts]:
    return [(a, b) for a in range(1, TOO_HARD_POINTS) for b in range(a + 1, TOO_HARD_POINTS + 1)]


def mae(f: Formula, data: Dataset, cuts: Cuts, items: Sequence[str] | None = None) -> float | None:
    """Mean absolute level error against the dataset's truth, over items that have one."""
    xs = [abs(prompt_level(f, data.samples[p], cuts) - data.truth[p])
          for p in (data.items if items is None else items) if p in data.truth]
    return statistics.mean(xs) if xs else None


def bias(f: Formula, data: Dataset, cuts: Cuts) -> float:
    return statistics.mean(prompt_level(f, data.samples[p], cuts) - t for p, t in data.truth.items())


def loss(f: Formula, cuts: Cuts, tabletop: tuple[Dataset, Sequence[str]],
         ineg: Sequence[Dataset]) -> float:
    """Equal weight to the tabletop error and the IneG error (its sets pooled)."""
    tt = mae(f, tabletop[0], cuts, tabletop[1])
    pooled = [abs(prompt_level(f, d.samples[p], cuts) - d.truth[p]) for d in ineg for p in d.truth]
    assert tt is not None and pooled
    return (tt + statistics.mean(pooled)) / 2


def fit(f: Formula, tabletop: Dataset, ineg: Sequence[Dataset], leave_out: str | None = None) -> Cuts:
    """The cuts with the lowest loss; ties go to the cuts nearest the current ones."""
    items = [p for p in tabletop.truth if p != leave_out]
    return min(grid(), key=lambda c: (round(loss(f, c, (tabletop, items), ineg), 9),
                                      abs(c[0] - CUTS[0]) + abs(c[1] - CUTS[1]), c))


@dataclass
class CutsResult:
    formula: Formula
    fitted: Cuts  # on tabletop + ineg-sample, the cuts the held-out check tests
    loo_agree: int  # leave-one-out folds that chose the same cuts
    final: Cuts  # on every set, for use if adopted
    now_tt: float  # current cuts' error: tabletop, ineg-confirm, and their mean
    now_confirm: float
    held_tt: float  # fitted cuts' held-out error: tabletop leave-one-out, ineg-confirm
    held_confirm: float

    @property
    def now(self) -> float:
        return (self.now_tt + self.now_confirm) / 2

    @property
    def held(self) -> float:
        return (self.held_tt + self.held_confirm) / 2

    @property
    def passes(self) -> bool:
        return self.held <= self.now - CUTS_GAIN


def fit_cuts(f: Formula, tabletop: Dataset, sample: Dataset, confirm: Dataset) -> CutsResult:
    fitted = fit(f, tabletop, [sample])
    folds = {p: fit(f, tabletop, [sample], leave_out=p) for p in tabletop.truth}
    loo = [abs(prompt_level(f, tabletop.samples[p], c) - tabletop.truth[p]) for p, c in folds.items()]
    now_tt, now_confirm = mae(f, tabletop, CUTS), mae(f, confirm, CUTS)
    held_confirm = mae(f, confirm, fitted)
    assert now_tt is not None and now_confirm is not None and held_confirm is not None
    return CutsResult(f, fitted, sum(c == fitted for c in folds.values()),
                      fit(f, tabletop, [sample, confirm]), now_tt, now_confirm,
                      statistics.mean(loo), held_confirm)


def cuts_name(c: Cuts) -> str:
    return f"easy 0–{c[0] - 1}, medium {c[0]}–{c[1] - 1}, hard {c[1]}–{TOO_HARD_POINTS - 1}"


def cuts_markdown(results: Sequence[CutsResult], sets: Sequence[Dataset]) -> list[str]:
    out = ["| Formula | Fitted cuts | LOO folds agreeing | Error now: tabletop / confirm / mean"
           " | Held out: tabletop LOO / confirm / mean | Pass | Cuts fit on every set |",
           "|---|---|---|---|---|---|---|"]
    for r in results:
        out.append(f"| {r.formula.key} | {cuts_name(r.fitted)} | {r.loo_agree} of {len(sets[0].truth)}"
                   f" | {r.now_tt:.2f} / {r.now_confirm:.2f} / {r.now:.2f}"
                   f" | {r.held_tt:.2f} / {r.held_confirm:.2f} / {r.held:.2f}"
                   f" | {'yes' if r.passes else 'no'} | {cuts_name(r.final)} |")
    out += ["", "Level bias (mean predicted level minus the truth; −1 is a full level too easy)"
            " and predicted levels (too easy / easy / medium / hard / too hard), with the"
            " current cuts and with the cuts fit on every set:", "",
            "| Formula | Set | Bias now | Bias fitted | Levels now | Levels fitted |",
            "|---|---|---|---|---|---|"]
    for r in results:
        for d in sets:
            counts = [[sum(prompt_level(r.formula, d.samples[p], c) == i for p in d.items)
                       for i in range(len(LEVELS))] for c in (CUTS, r.final)]
            out.append(f"| {r.formula.key} | {d.name} | {num(bias(r.formula, d, CUTS))}"
                       f" | {num(bias(r.formula, d, r.final))}"
                       f" | {' / '.join(map(str, counts[0]))} | {' / '.join(map(str, counts[1]))} |")
    return out + [""]


# Report -------------------------------------------------------------------------------


def report(rev: str, tabletop: Dataset, sample: Dataset | None, confirm: Dataset | None,
           boot: int = 2000) -> str:
    keys = [f.key for f in FORMULAS]
    out = [
        f"# Points formulas and level cuts at `{rev[:7]}`",
        "",
        "Generated by `tools/rubric.py formulas`; don't edit by hand. Rank phase, every"
        " sample of each run, re-scored by code with no new calls.",
        "",
        *[f"- **{f.key}:** {f.text}" for f in FORMULAS],
        "",
        "Brackets are 95% intervals from resamples of the prompts, the same resamples for"
        " every formula, so differences are paired. Prompts the rubric names are left out.",
        "",
        "## Points against play",
        "",
    ]
    sets = [d for d in (tabletop, sample, confirm) if d is not None]
    for d in sets:
        out += points_markdown(d, FORMULAS, boot)
    i = keys.index(CANDIDATE)
    out += ["**Pass mark** (README, 2026-12-14): on `ineg-confirm`, the mean ρ gain over the"
            f" guess and step ratios is at least +{FORMULA_GAIN:.2f}; on tabletop, ρ with the"
            f" outcome is no more than {TABLETOP_SLACK:.2f} lower.", ""]
    if confirm is None:
        out += [f"Not judged: `{CONFIRM}` isn't available.", ""]
    else:
        g = gain(points_rows(confirm, FORMULAS, boot), "ρ mean of the two", i)
        t = gain(points_rows(tabletop, FORMULAS, boot), "ρ outcome", i)
        ok = g is not None and t is not None and g >= FORMULA_GAIN and t >= -TABLETOP_SLACK
        out += [f"- {CANDIDATE}: confirm gain {num(g)}, tabletop {num(t)}: "
                f"**{'passes' if ok else 'fails'}**.", ""]
    out += ["## Level cuts", "",
            f"Current cuts: {cuts_name(CUTS)}; too hard at {TOO_HARD_POINTS} or more, foothold 0,"
            " or a part with no route; too easy when one icon gives it away. Cuts are fit to"
            " the mean absolute level error, the group's ratings and the designers' bands"
            " weighted equally. **Pass mark:** the held-out error is at least"
            f" {CUTS_GAIN:.2f} levels below the current cuts' error on the same prompts.", ""]
    if sample is None or confirm is None:
        out += ["Not fit: the IneG sets aren't available.", ""]
    else:
        out += cuts_markdown([fit_cuts(f, tabletop, sample, confirm) for f in FORMULAS], sets)
    return "\n".join(out)


def cmd_formulas(rev: str) -> int:
    full = full_rev(rev)
    played = load_run("played", full)
    if played is None:
        print(f"no rank-phase run of `played` at {full[:7]}")
        return 1
    sample = confirm = None
    if (PRIVATE / "logs").exists():
        from outcomes import load_ineg

        targets = load_ineg()
        runs = {name: load_run(name, full) for name in ("ineg-sample", CONFIRM)}
        if (s := runs["ineg-sample"]) is not None:
            sample = ineg_data("IneG sample", s, targets)
        if (c := runs[CONFIRM]) is not None:
            confirm = ineg_data("IneG confirm", c, targets)
    text = report(full, tabletop_data(played), sample, confirm)
    path = RUBRIC_DIR / "compare" / f"formulas-{full[:7]}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"\nwrote {Path(path).relative_to(ROOT)}")
    return 0
