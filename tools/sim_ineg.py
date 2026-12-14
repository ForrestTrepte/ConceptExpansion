#!/usr/bin/env python3
"""Simulated games on IneG targets, against people's effort and the rubric's points.

    uv run python tools/sim_ineg.py report screen   # every private run whose spec ID starts with "screen"
    uv run python tools/sim_ineg.py report screen --figure docs/images/screen-rho-cost.svg

`simplay.py` adds `people_section` to the Markdown of every IneG run. `report` writes a
table across runs to `private/ineg-concept/sim/reports/<prefix>.md`. Both name targets,
so they stay in `private/`. `report` also writes a scatterplot of ρ against cost per
game (`<prefix>-rho-cost.svg`, next to the report); it has only model names and
aggregates, so `--figure` can copy it into the docs. See docs/simulated-playtesting.md ("Checking against IneG").

Measures, per target, all oriented so that higher means harder:

- steps, markers placed, guesses (to and including the correct one, counting its
  position in the step), and markers + guesses, each as the mean over the target's
  games of the game's rank among all games in the run, with unsolved games tied below
  every solved one;
- the share of games unsolved, and low confidence (5 minus the clue-giver's rating).

People's effort uses the same counts, each as a ratio to the BGA game's median
(`outcomes.py`). Each measure is compared with each by Spearman's ρ, and combined with
the live rubric's points (mean rank of the two) to see what it adds to them.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import statistics
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from outcomes import TargetEffort
from rubric_compare import bootstrap, draws, rho_stat
from rubric_eval import ranks, spearman

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_SIM = ROOT / "private" / "ineg-concept" / "sim"
LIVE_RUBRIC = "35a52d0"  # rubric (c), no examples
RUBRIC_SAMPLES = 3

RANKED = ("steps", "markers", "guesses", "markers + guesses")
SIM_MEASURES = (*RANKED, "unsolved", "low confidence")
HUMAN_MEASURES = {
    "step ratio": "step_ratios",
    "guess ratio": "guess_ratios",
    "marker ratio": "clue_ratios",
    "markers + guesses ratio": "effort_ratios",
}
TABLETOP_MEASURES = ("outcome", "difficulty rating")
POINTS = "rubric points"
HEADLINE = ("markers + guesses", "markers + guesses ratio")
# The official test (owner, 2026-12-14): markers combined with points, against people's
# markers + guesses ratio (IneG) or the outcome (tabletop).
OFFICIAL_INEG = ("markers", "markers + guesses ratio")
OFFICIAL_TABLETOP = ("markers", "outcome")

Scores = dict[str, dict[str, float]]  # target -> measure -> value


def placed(line: str) -> bool:
    """Whether a clue line places a marker (a pawn or cube), not a removal."""
    return line.split("[")[0].strip().startswith(("+", "?", "!"))


def game_values(game: dict[str, Any]) -> dict[str, float | None]:
    """One game's counts until solved; None for an unsolved game."""
    turns = game["turns"]
    if game["outcome"] != "solved":
        return dict.fromkeys(RANKED)
    last = turns[-1]
    guesses = sum(len(t["guesses"]) for t in turns[:-1]) + last["guesses"].index(last["correct_guess"]) + 1
    markers = sum(placed(line) for t in turns for line in t["lines"])
    return {"steps": float(len(turns)), "markers": float(markers), "guesses": float(guesses),
            "markers + guesses": float(markers + guesses)}


def target_scores(games: Sequence[dict[str, Any]]) -> Scores:
    """Each simulated measure per target. Games that ended in an error are left out."""
    valid = [g for g in games if g["outcome"] != "error"]
    values = [game_values(g) for g in valid]
    out: Scores = {}
    for m in RANKED:
        r = ranks([float("inf") if v[m] is None else float(v[m] or 0) for v in values])
        by: dict[str, list[float]] = {}
        for g, x in zip(valid, r):
            by.setdefault(g["prompt"], []).append(x)
        for p, xs in by.items():
            out.setdefault(p, {})[m] = statistics.mean(xs)
    for p in out:
        mine = [g for g in valid if g["prompt"] == p]
        out[p]["unsolved"] = statistics.mean(float(g["outcome"] != "solved") for g in mine)
        conf = [g["confidence"] for g in mine if g["confidence"] is not None]
        if conf:
            out[p]["low confidence"] = 5.0 - statistics.mean(conf)
    return out


def human_scores(targets: dict[str, TargetEffort], prompts: Sequence[str]) -> Scores:
    return {p: {name: statistics.mean(getattr(targets[p], attr)) for name, attr in HUMAN_MEASURES.items()}
            for p in prompts if p in targets}


def points_set(prompt_set: str) -> str:
    """The rubric run whose points cover an IneG set (`ineg-trial` is part of the sample)."""
    return "ineg-confirm" if prompt_set == "ineg-confirm" else "ineg-sample"


def load_points(set_name: str = "ineg-sample") -> dict[str, float]:
    """Points per prompt from the live rubric's 3-sample rank run on a set (an IneG set,
    or `played` for our tabletop prompts)."""
    from rubric_compare import load_run, truncated_feats

    run = load_run(set_name, LIVE_RUBRIC)
    if run is None:
        raise SystemExit(f"no rubric run {set_name}-rank-{LIVE_RUBRIC}; record or replay it with rubric.py")
    return {p: f["points"] for p, f in truncated_feats(run, RUBRIC_SAMPLES).items()}


def mean_rank(a: Sequence[float], b: Sequence[float]) -> list[float]:
    return [(x + y) / 2 for x, y in zip(ranks(a), ranks(b))]


def cell(value: float | None, ci: tuple[float, float] | None) -> str:
    if value is None:
        return "–"
    return f"{value:+.2f}" + (f" [{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else "")


def people_section(run: dict[str, Any], targets: dict[str, TargetEffort] | None = None,
                   points: dict[str, float] | None = None) -> list[str]:
    """The run's measures against people's effort, alone and combined with points."""
    if targets is None:
        from outcomes import load_ineg

        targets = load_ineg()
    if points is None:
        points = load_points(points_set(run["spec"].get("prompt_set", "")))
    sim = target_scores(run["games"])
    prompts = sorted(p for p in sim if p in targets and p in points
                     and all(m in sim[p] for m in SIM_MEASURES))
    out = ["## Against people (IneG)", ""]
    if len(prompts) < 4:
        return out + [f"Too few targets with every measure ({len(prompts)}).", ""]
    return out + against(sim, human_scores(targets, prompts), list(HUMAN_MEASURES), points,
                         prompts, "targets", OFFICIAL_INEG, official_ineg_verdict)


def tabletop_section(run: dict[str, Any], items: dict[str, dict[str, float]] | None = None,
                     points: dict[str, float] | None = None) -> list[str]:
    """The run's measures against our tabletop games (the outcome, solved in one step <
    solved < failed < skipped, and the group's difficulty rating), alone and combined
    with the live rubric's points on `played`."""
    if items is None:
        from outcomes import our_outcomes
        from rubric_eval import our_items

        items = dict(our_items([g for g in our_outcomes() if g.kind == "tabletop"]))
    if points is None:
        points = load_points("played")
    sim = target_scores(run["games"])
    prompts = sorted(p for p in sim if p in items and p in points
                     and all(m in sim[p] for m in SIM_MEASURES))
    out = ["## Against tabletop play", ""]
    if len(prompts) < 4:
        return out + [f"Too few prompts with every measure ({len(prompts)}).", ""]
    human = {p: {"outcome": float(items[p]["effort"]),
                 **({"difficulty rating": float(items[p]["difficulty"])} if "difficulty" in items[p] else {})}
             for p in prompts}
    return out + against(sim, human, list(TABLETOP_MEASURES), points, prompts, "prompts",
                         OFFICIAL_TABLETOP, official_tabletop_verdict)


def official_ineg_verdict(d: float | None, ci: tuple[float, float] | None) -> str:
    """Pass mark (owner, 2026-12-14): the paired interval above zero; a gain of at least
    +0.05 whose interval reaches zero is promising."""
    if d is None:
        return "no result"
    if ci is not None and ci[0] > 0:
        return "pass"
    return "promising" if d >= 0.05 else "fail"


def official_tabletop_verdict(d: float | None, ci: tuple[float, float] | None) -> str:
    """Pass mark (owner, 2026-12-14): no worse than points alone (a gain of at least 0)."""
    if d is None:
        return "no result"
    return "pass" if d >= 0 else "fail"


Verdict = Callable[[float | None, tuple[float, float] | None], str]


def against(sim: Scores, human: Scores, names: Sequence[str], points: dict[str, float],
            prompts: Sequence[str], unit: str, official: tuple[str, str], verdict: Verdict
            ) -> list[str]:
    """Each measure's ρ with each of people's measures, alone and combined with points,
    with bootstrap intervals over `prompts`, led by the official test: `official`'s
    measure combined with points, against its people's measure. A people's measure a
    prompt lacks leaves that prompt out of its column."""
    def column(h: str) -> tuple[list[str], list[float]]:
        ps = [p for p in prompts if h in human[p]]
        return ps, [human[p][h] for p in ps]

    def gain(m: str, h: str) -> tuple[float | None, float | None, tuple[float, float] | None]:
        ps, ys = column(h)
        pts = [points[p] for p in ps]
        both = mean_rank([sim[p][m] for p in ps], pts)
        (v0, _, _), (v1, _, dci) = bootstrap([rho_stat(pts, ys), rho_stat(both, ys)], len(ps), draws(len(ps)))
        return v1, None if v0 is None or v1 is None else v1 - v0, dci

    m0, h0 = official
    _, d0, ci0 = gain(m0, h0)
    out = [
        f"**Official test:** {m0} combined with points, against {h0}: Δ {cell(d0, ci0)}"
        f" over points alone, **{verdict(d0, ci0)}**.",
        "",
        f"{len(prompts)} {unit}. Spearman ρ, 95% bootstrap intervals over {unit}. Every"
        " measure is oriented so that higher means harder. With few"
        f" {unit} the intervals are wide.",
        "",
        "| Measure | " + " | ".join(names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for m in (*SIM_MEASURES, POINTS):
        row = []
        for h in names:
            ps, ys = column(h)
            xs = [points[p] if m == POINTS else sim[p][m] for p in ps]
            [(v, ci, _)] = bootstrap([rho_stat(xs, ys)], len(ps), draws(len(ps)))
            row.append(cell(v, ci))
        out.append(f"| {m} | " + " | ".join(row) + " |")
    out += [
        "",
        "**Combined with points** (mean rank of the measure and points): ρ, then the change"
        " from points alone with its paired interval.",
        "",
        "| Measure | " + " | ".join(names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for m in SIM_MEASURES:
        row = []
        for h in names:
            v1, d, dci = gain(m, h)
            row.append(f"{cell(v1, None)}, Δ {cell(d, dci)}")
        out.append(f"| {m} | " + " | ".join(row) + " |")
    return out + [""]


def trial_agreement(games: Sequence[dict[str, Any]], targets: dict[str, TargetEffort]
                    ) -> tuple[list[float | None], float | None]:
    """With more than one trial: the headline ρ of each trial on its own, and the mean
    ρ between two trials' headline scores over the targets both have (how well a single
    trial's ranking repeats). With one trial, ([], None)."""
    trials = sorted({g.get("trial", 1) for g in games})
    if len(trials) < 2:
        return [], None
    per = [target_scores([g for g in games if g.get("trial", 1) == k]) for k in trials]
    common = sorted(set.intersection(*({p for p in s if HEADLINE[0] in s[p]} for s in per))
                    & set(targets))
    if len(common) < 4:
        return [None] * len(trials), None
    human = human_scores(targets, common)
    ys = [human[p][HEADLINE[1]] for p in common]
    rhos = [spearman([s[p][HEADLINE[0]] for p in common], ys) for s in per]
    pairs = [spearman([per[i][p][HEADLINE[0]] for p in common],
                      [per[j][p][HEADLINE[0]] for p in common])
             for i in range(len(per)) for j in range(i + 1, len(per))]
    found = [x for x in pairs if x is not None]
    return rhos, statistics.mean(found) if found else None


def run_stats(run: dict[str, Any], targets: dict[str, TargetEffort],
              points: dict[str, float]) -> dict[str, Any]:
    """One run's outcomes, reply problems, cost, and headline ρ with its interval."""
    spec, games = run["spec"], run["games"]
    solved = [g for g in games if g["outcome"] == "solved"]
    cg = [g["usage"].get("by_role", {}).get("clue-giver") for g in games]
    cg_calls = sum(r["calls"] for r in cg if r)
    sim = target_scores(games)
    prompts = sorted(p for p in sim if p in targets and p in points and HEADLINE[0] in sim[p])
    rho, ci = None, None
    if len(prompts) >= 4:
        human = human_scores(targets, prompts)
        xs = [sim[p][HEADLINE[0]] for p in prompts]
        ys = [human[p][HEADLINE[1]] for p in prompts]
        [(rho, ci, _)] = bootstrap([rho_stat(xs, ys)], len(prompts), draws(len(prompts)))
    official, official_ci = None, None
    ps = sorted(p for p in sim if p in targets and p in points and OFFICIAL_INEG[0] in sim[p])
    if len(ps) >= 4:
        human_o = human_scores(targets, ps)
        ys = [human_o[p][OFFICIAL_INEG[1]] for p in ps]
        pts = [points[p] for p in ps]
        both = mean_rank([sim[p][OFFICIAL_INEG[0]] for p in ps], pts)
        (v0, _, _), (v1, _, official_ci) = bootstrap(
            [rho_stat(pts, ys), rho_stat(both, ys)], len(ps), draws(len(ps)))
        official = None if v0 is None or v1 is None else v1 - v0
    return {
        "id": spec["id"],
        "clue_giver": spec["clue_giver"],
        "guesser": spec["guesser"],
        "games": len(games),
        "solved": len(solved),
        "at_step_1": sum(g["solved_at"] == 1 for g in solved),
        "mean_steps": statistics.mean(g["solved_at"] for g in solved) if solved else None,
        "gave_up": sum(g["outcome"] == "gave_up" for g in games),
        "errors": sum(g["outcome"] == "error" for g in games),
        "invalid": sum(len(g["invalid"]) for g in games),
        "warnings": sum(len(g.get("warnings", [])) for g in games),
        "cost_per_game": (statistics.mean(g["usage"].get("cost_usd", 0.0) for g in games)
                          if games else 0.0),
        "cg_per_call": sum(r["cost_usd"] for r in cg if r) / cg_calls if cg_calls else 0.0,
        "rho": rho,
        "ci": ci,
        "trial_rhos": (agreement := trial_agreement(games, targets))[0],
        "trial_agreement": agreement[1],
        "official": official,
        "official_ci": official_ci,
    }


def screen_row(stats: dict[str, Any]) -> str:
    """One run's row in the report table."""
    n = stats["games"]

    def pct(k: int) -> str:
        return f"{100 * k / n:.0f}%" if n else "–"

    cgm, gm = stats["clue_giver"], stats["guesser"]
    cells = [
        stats["id"], f"{cgm['model']} ({cgm['effort'] or 'default'})", gm["model"], str(n),
        pct(stats["solved"]), pct(stats["at_step_1"]),
        f"{stats['mean_steps']:.1f}" if stats["mean_steps"] is not None else "–",
        pct(stats["gave_up"]), str(stats["errors"]), str(stats["invalid"]),
        str(stats["warnings"]),
        f"{stats['cost_per_game']:.4f}", f"{stats['cg_per_call']:.4f}",
        cell(stats["rho"], stats["ci"]),
        " ".join("–" if r is None else f"{r:+.2f}" for r in stats["trial_rhos"]) or "–",
        "–" if stats["trial_agreement"] is None else f"{stats['trial_agreement']:+.2f}",
        cell(stats.get("official"), stats.get("official_ci"))
        + f" ({official_ineg_verdict(stats.get('official'), stats.get('official_ci'))})",
    ]
    return "| " + " | ".join(cells) + " |"


# Short names for the plot; other models show the last part of their ID.
MODEL_NAMES = {
    "claude-fable-5-2": "Fable", "claude-opus-5-5": "Opus", "claude-sonnet-5-5": "Sonnet",
    "claude-haiku-5-5": "Haiku", "openai/gpt-6.3-astra": "Astra", "openai/gpt-6.2-sol": "Sol",
    "openai/gpt-6.1-terra": "Terra", "openai/gpt-6-luna": "Luna",
    "deepseek/deepseek-v4-pro": "DeepSeek V4 Pro", "deepseek/deepseek-v4-flash": "DeepSeek V4 Flash",
}
# Categorical series colors (light, dark), in fixed order; checked for color-vision
# deficiencies with the dataviz validator. Shapes repeat the identity for print and CVD.
SERIES = [("#257de0", "#338ced"), ("#f47230", "#e76624"), ("#00b894", "#00a888"),
          ("#6a4ce2", "#9887ef")]


def model_name(model: str) -> str:
    return MODEL_NAMES.get(model, model.rsplit("/", 1)[-1])


def _marker(i: int, x: float, y: float, extra: str = "") -> str:
    """Series i's marker centered on (x, y): circle, square, diamond, or triangle."""
    cls = f's{i} ring'
    if i == 0:
        return f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="5" stroke-width="2">{extra}</circle>'
    if i == 1:
        return (f'<rect class="{cls}" x="{x - 5:.1f}" y="{y - 5:.1f}" width="10" height="10"'
                f' rx="1.5" stroke-width="2">{extra}</rect>')
    pts = ([(x, y - 6.5), (x + 6.5, y), (x, y + 6.5), (x - 6.5, y)] if i == 2
           else [(x, y - 6), (x + 6, y + 5), (x - 6, y + 5)])
    coords = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    return f'<polygon class="{cls}" points="{coords}" stroke-width="2">{extra}</polygon>'


def scatter_svg(stats: Sequence[dict[str, Any]], title: str, note: str = "",
                log_cost: bool = True) -> str:
    """ρ against cost per game (log or linear scale), one point per run, colored and
    shaped by guesser and labeled with the clue-giver. Model names and aggregates only,
    no targets."""
    rows = [s for s in stats if s["rho"] is not None and s["cost_per_game"] > 0]
    # A guesser's color and shape follow the model, in MODEL_NAMES order, not the runs'.
    order = list(MODEL_NAMES.values())
    guessers = sorted({model_name(s["guesser"]["model"]) for s in rows},
                      key=lambda n: (order.index(n) if n in order else len(order), n))
    if len(guessers) > len(SERIES):
        raise ValueError(f"more than {len(SERIES)} guessers: {guessers}")
    W, H, L, R, T, B = 720, 460, 64, 24, 64, 56
    costs = [s["cost_per_game"] for s in rows] or [0.01]
    ticks: list[tuple[float, str]] = []  # (cost, label)
    if log_cost:
        x0 = math.floor(math.log10(min(costs)) * 2) / 2
        x1 = max(math.ceil(math.log10(max(costs)) * 2) / 2, x0 + 1)  # at least a decade
        for e in range(math.floor(x0), math.ceil(x1) + 1):
            for m in (1, 2, 5):
                v = m * 10.0**e
                if x0 <= math.log10(v) <= x1 + 1e-9:
                    ticks.append((v, f"${v:.{max(2, -e)}f}"))
    else:  # from $0, in steps of 1, 2, or 5 times a power of ten, at most 8 of them
        e = math.floor(math.log10(max(costs) / 8))
        step = next(m * 10.0**e for m in (1, 2, 5, 10) if max(costs) / (m * 10.0**e) <= 8)
        n = math.ceil(max(costs) / step - 1e-9)
        x0, x1 = 0.0, n * step
        ticks = [(k * step, f"${k * step:.{max(2, -math.floor(math.log10(step)))}f}")
                 for k in range(n + 1)]
    y0 = min(0.0, math.floor(min((s["rho"] for s in rows), default=0.0) * 10) / 10)
    y1 = max(0.5, math.ceil(max((s["rho"] for s in rows), default=0.0) * 10) / 10)

    def sx(v: float) -> float:
        return L + ((math.log10(v) if log_cost else v) - x0) / (x1 - x0) * (W - L - R)

    def sy(v: float) -> float:
        return H - B - (v - y0) / (y1 - y0) * (H - T - B)

    light = "".join(f".s{i}{{fill:{c[0]}}}" for i, c in enumerate(SERIES))
    dark = "".join(f".s{i}{{fill:{c[1]}}}" for i, c in enumerate(SERIES))
    halfwidths = [ci[1] - ci[0] for s in rows if (ci := s["ci"])]
    width = f"about ±{statistics.median(halfwidths) / 2:.1f}" if halfwidths else "wide"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"'
        ' font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">',
        "<style>",
        ".bg{fill:#ffffff}.t1{fill:#191919}.t2{fill:#666666}.grid{stroke:#e6e6e6}"
        f".axis{{stroke:#bdbdbd}}.lead{{stroke:#999999}}.ring{{stroke:#ffffff}}{light}",
        "@media (prefers-color-scheme: dark){.bg{fill:#191919}.t1{fill:#efefef}"
        f".t2{{fill:#9c9c9c}}.grid{{stroke:#2e2e2e}}.axis{{stroke:#555555}}.lead{{stroke:#777777}}"
        f".ring{{stroke:#191919}}{dark}}}",
        "</style>",
        f'<rect class="bg" width="{W}" height="{H}"/>',
        f'<text class="t1" x="{L}" y="24" font-size="15" font-weight="600">{html.escape(title)}</text>',
        f'<text class="t2" x="{L}" y="42" font-size="12">{html.escape(note)}95% intervals'
        f" are {width}, so most gaps between points are noise.</text>",
    ]
    for k in range(round(y0 * 10), round(y1 * 10) + 1):
        v, y = k / 10, sy(k / 10)
        out.append(f'<line class="{"axis" if k == 0 else "grid"}" x1="{L}" x2="{W - R}"'
                   f' y1="{y:.1f}" y2="{y:.1f}" stroke-width="1"/>')
        out.append(f'<text class="t2" x="{L - 8}" y="{y + 4:.1f}" font-size="11"'
                   f' text-anchor="end">{v:+.1f}</text>')
    for v, label in ticks:
        x = L if v == 0 else sx(v)
        out.append(f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="{T}" y2="{H - B}"'
                   ' stroke-width="1"/>')
        out.append(f'<text class="t2" x="{x:.1f}" y="{H - B + 18}" font-size="11"'
                   f' text-anchor="middle">{label}</text>')
    scale = " (log scale)" if log_cost else ""
    out.append(f'<text class="t2" x="{(L + W - R) / 2:.0f}" y="{H - 14}" font-size="12"'
               f' text-anchor="middle">Cost per game, API-equivalent USD{scale}</text>')
    out.append(f'<text class="t2" font-size="12" text-anchor="middle" transform="translate(16'
               f' {(T + H - B) / 2:.0f}) rotate(-90)">ρ, {HEADLINE[0]}</text>')
    entries = [f"{g} guesser" for g in guessers]
    widths = [24 + 6.8 * len(e) for e in entries]  # marker, gap, text at 12px
    x = W - R - sum(widths) + 6
    for i, (entry, w) in enumerate(zip(entries, widths)):
        out.append(_marker(i, x, 56))
        out.append(f'<text class="t1" x="{x + 10:.0f}" y="60" font-size="12">{html.escape(entry)}</text>')
        x += w

    pts = [(sx(s["cost_per_game"]), sy(s["rho"])) for s in rows]
    boxes = [(px - 7, py - 7, px + 7, py + 7) for px, py in pts]

    def free(b: tuple[float, float, float, float]) -> bool:
        if b[0] < L or b[2] > W - R or b[1] < T or b[3] > H - B:
            return False
        return all(b[2] <= o[0] or b[0] >= o[2] or b[3] <= o[1] or b[1] >= o[3] for o in boxes)

    labels: list[str] = []
    leaders: list[str] = []
    for s, (px, py) in sorted(zip(rows, pts), key=lambda z: -z[0]["rho"]):
        name = model_name(s["clue_giver"]["model"])
        w = 6.3 * len(name)
        # The nearest free spot next to the point; else a free spot further out, joined to
        # the point by a thin leader line; else (crowded) the spot covering least of the rest.
        near = [(9, 4, "start"), (-9, 4, "end"), (0, -10, "middle"), (0, 18, "middle"),
                (9, -6, "start"), (9, 14, "start"), (-9, -6, "end"), (-9, 14, "end")]
        far = [spot for d in (26, 40, 56) for spot in [
            (d, 4, "start"), (-d, 4, "end"), (0, -d, "middle"), (0, d + 8, "middle"),
            (d, -d, "start"), (d, d + 8, "start"), (-d, -d, "end"), (-d, d + 8, "end")]]

        def box(spot: tuple[int, int, str]) -> tuple[float, float, float, float]:
            dx, dy, anchor = spot
            left = px + dx - (w if anchor == "end" else w / 2 if anchor == "middle" else 0)
            return (left, py + dy - 10, left + w, py + dy + 2)

        def overlap(b: tuple[float, float, float, float]) -> float:
            inside = (min(b[2], W - R) - max(b[0], L)) * (min(b[3], H - B) - max(b[1], T))
            return (b[2] - b[0]) * (b[3] - b[1]) - max(inside, 0.0) + sum(
                max(0.0, min(b[2], o[2]) - max(b[0], o[0]))
                * max(0.0, min(b[3], o[3]) - max(b[1], o[1])) for o in boxes)

        spot = next((s for s in near + far if free(box(s))), None)
        if spot is None:
            spot = min(near + far, key=lambda s: overlap(box(s)))
        dx, dy, anchor = spot
        b = box(spot)
        if spot not in near:  # leader from the marker's edge to the label's nearest edge
            tx, ty = min(max(px, b[0]), b[2]), min(max(py, b[1] - 1), b[3] + 1)
            dist = math.hypot(tx - px, ty - py)
            if dist > 9:
                sx0, sy0 = px + (tx - px) * 8 / dist, py + (ty - py) * 8 / dist
                leaders.append(f'<line class="lead" x1="{sx0:.1f}" y1="{sy0:.1f}"'
                               f' x2="{tx:.1f}" y2="{ty:.1f}" stroke-width="1"/>')
        boxes.append(b)
        labels.append(f'<text class="t1" x="{px + dx:.1f}" y="{py + dy:.1f}"'
                      f' font-size="11" text-anchor="{anchor}">{html.escape(name)}</text>')
    for s, (px, py) in zip(rows, pts):
        cg, g = model_name(s["clue_giver"]["model"]), model_name(s["guesser"]["model"])
        tip = (f"<title>{html.escape(cg)} + {html.escape(g)}: ρ {s['rho']:+.2f},"
               f" ${s['cost_per_game']:.3f} per game</title>")
        out.append(_marker(guessers.index(g), px, py, tip))
    out += leaders + labels
    out.append("</svg>")
    return "\n".join(out) + "\n"


def report(prefix: str, runs_dir: Path = PRIVATE_SIM / "runs",
           targets: dict[str, TargetEffort] | None = None,
           points: dict[str, float] | None = None, log_cost: bool = True) -> tuple[str, str]:
    """The report's Markdown and its scatterplot (SVG) for runs whose spec IDs start with
    `prefix`. The Markdown links the plot as `<prefix>-rho-cost.svg`."""
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs_dir.glob(f"{prefix}*.json"))]
    runs = [r for r in runs if r["spec"].get("prompt_set")]
    if not runs:
        raise SystemExit(f"no IneG runs starting with {prefix!r} in {runs_dir}")
    if targets is None:
        from outcomes import load_ineg

        targets = load_ineg()
    loaded: dict[str, dict[str, float]] = {}

    def run_points(run: dict[str, Any]) -> dict[str, float]:
        if points is not None:
            return points
        name = points_set(run["spec"].get("prompt_set", ""))
        if name not in loaded:
            loaded[name] = load_points(name)
        return loaded[name]

    stats = [run_stats(r, targets, run_points(r)) for r in runs]
    n_targets = sorted({len({g["prompt"] for g in r["games"]}) for r in runs})
    trials = sorted({r["spec"].get("trials", 1) for r in runs})
    svg = scatter_svg(stats, f"ρ with people's effort against cost per game: {prefix}* runs",
                      f"{'/'.join(map(str, n_targets))} targets,"
                      f" {'/'.join(map(str, trials))} trial{'s' if trials != [1] else ''}. ",
                      log_cost)
    out = [
        f"# Simulated IneG runs: {prefix}*",
        "",
        "Generated by `tools/sim_ineg.py report`; contains IneG targets in the run files it"
        " reads, so it stays in `private/`. Cost is API-equivalent USD, both backends.",
        f"ρ: {HEADLINE[0]} against people's {HEADLINE[1]}, 95% bootstrap interval. Each"
        " run's Markdown has every measure, alone and combined with points. Invalid replies"
        " were rejected and asked again; reply warnings are slips a lenient spec accepted."
        " With several trials, ρ uses each target's mean over them; ρ per trial is each"
        " trial alone, and trial agreement the mean ρ between two trials' scores (how well"
        " one trial's ranking repeats). Official: the official test (owner, 2026-12-14),"
        f" {OFFICIAL_INEG[0]} combined with points against people's {OFFICIAL_INEG[1]}: the"
        " gain over points alone with its paired interval; pass if the interval is above"
        " zero, promising if the gain is at least +0.05.",
        "",
        "| Spec | Clue-giver | Guesser | Games | Solved | At step 1 | Mean steps (solved) |"
        " Gave up | Errors | Invalid replies | Reply warnings | $/game | Clue-giver $/call | ρ |"
        " ρ per trial | Trial agreement | Official Δ |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    out += [screen_row(s) for s in stats]
    out += ["", f"![ρ against cost per game]({prefix}-rho-cost.svg)"]
    return "\n".join(out) + "\n", svg


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_rep = sub.add_parser("report", help="a table and scatterplot across private IneG runs")
    p_rep.add_argument("prefix", help="spec IDs starting with this")
    p_rep.add_argument("--figure", type=Path, metavar="PATH",
                       help="also write the scatterplot here (no targets in it, so it can"
                       " go in docs/)")
    p_rep.add_argument("--linear-cost", action="store_true",
                       help="plot cost per game on a linear scale instead of a log scale")
    args = parser.parse_args(argv)
    text, svg = report(args.prefix, log_cost=not args.linear_cost)
    reports = PRIVATE_SIM / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    for path, content in [(reports / f"{args.prefix}.md", text),
                          (reports / f"{args.prefix}-rho-cost.svg", svg)]:
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
    if args.figure:
        args.figure.parent.mkdir(parents=True, exist_ok=True)
        args.figure.write_text(svg, encoding="utf-8")
        print(f"wrote {args.figure}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
