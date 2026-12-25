#!/usr/bin/env python3
"""Compare models on the rubric (`rubric.py models <set> <model> ...`), for the plan in
docs/rubric-models.md.

Each model's run is `<set>-rank-<rev>-<model>`; the baseline is the default Opus run
(`<set>-rank-<rev>`) at its first 3 samples, and the control is Opus with one more
sample (the `-opus` run, 4 samples), so a gain from adding a model's one sample can be
told apart from averaging one more Opus sample.

- **Reply health** (any set): prompts scored, invalid replies retried, prompts lost,
  cost and tokens per call. No scores, so it can be run on held-out sets.
- **Against effort** (IneG sets only; statistics only, never a target): each model's
  points alone, their agreement with Opus, and Opus + the model by mean rank, as ρ with
  the mean of the guess and step ratios (the pass marks' measure), with paired 95%
  bootstrap intervals; level bias against the designers' band; and the keep rate (when
  the model drops its hardest third, the share of Opus's easiest two thirds by points
  that it keeps; 67% is what chance gives, 100% means the same choice as Opus).
"""

from __future__ import annotations

import json
import statistics
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from rubric import MODELS, RUBRIC_DIR, is_ineg, run_id, runs_dir, set_prompts
from rubric_compare import (BAND_LEVEL, BOOT, Stat, bootstrap, ci, draws, full_rev, num,
                            truncated_feats)
from rubric_eval import ranks, spearman

BASE_SAMPLES = 3


def label(name: str) -> str:
    """A table row's model: its run name, the model ID, effort, and any token limit."""
    m = MODELS.get(name)
    if m is None:
        return name
    tokens = f", {m.max_tokens // 1000}k tokens" if m.max_tokens else ""
    return f"{name} (`{m.model}`, {m.effort}{tokens})"


# Larger sets whose model runs also cover a set's prompts, nearest first.
MODEL_SUPERSETS = {"ineg-trial": ("ineg-sample", "ineg-explore"), "ineg-sample": ("ineg-explore",)}


def load(set_name: str, rev: str, model: str | None) -> dict[str, Any] | None:
    """A set's run; for a model, else the part of a larger set's run covering the set
    (marked `from_set`, with no calls or totals of its own)."""
    path = runs_dir(set_name) / f"{run_id(set_name, 'rank', rev, model)}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]
    if model is None:
        return None
    for big in MODEL_SUPERSETS.get(set_name, ()):
        path = runs_dir(big) / f"{run_id(big, 'rank', rev, model)}.json"
        if path.exists():
            return part_of(json.loads(path.read_text(encoding="utf-8")), big,
                           set(set_prompts(set_name)))
    return None


def part_of(run: dict[str, Any], big: str, prompts: set[str]) -> dict[str, Any]:
    return {**run, "from_set": big, "prompts": [p for p in run["prompts"] if p in prompts],
            "results": [r for r in run["results"] if r["prompt"] in prompts]}


# Sets whose Opus scores live in a larger set's run (ineg-trial is part of ineg-sample).
SUPERSETS = {"ineg-trial": "ineg-sample"}


def load_opus(set_name: str, rev: str, model: str | None) -> dict[str, Any] | None:
    """Opus's run for the set (model None: the default run; "opus": more samples), or
    for the larger set that contains it."""
    run = load(set_name, rev, model)
    if run is None and set_name in SUPERSETS:
        run = load(SUPERSETS[set_name], rev, model)
    return run


def health_row(name: str, run: dict[str, Any]) -> str:
    results = run["results"]
    samples = [s for r in results for s in r["samples"]]
    valid = sum(1 for s in samples if s["score"])
    retried = sum(len(s["invalid"]) for s in samples)
    lost = sum(1 for r in results if r["summary"].get("error"))
    calls = run["usage"]["calls"] or 1
    tokens = run["usage"].get("tokens", {})
    out_tokens = tokens.get("outputTokens", 0) / calls
    reasoning = tokens.get("reasoningTokens", 0) / calls
    batch = "batch" if run.get("batch") else run.get("backend", "claude-cli")
    whole = "from_set" not in run
    n_calls = run["usage"]["calls"] if whole else f"(in {run['from_set']})"
    total = f"${run['usage']['cost_usd']:.3f}" if whole else "–"
    return (f"| {label(name)} | {batch} | {len(results)} | {valid}/{len(samples)} | {retried} | {lost} |"
            f" {n_calls} | ${run['usage']['cost_usd'] / calls:.4f} |"
            f" {total} | {out_tokens:.0f} ({reasoning:.0f}) |")


def health(runs: dict[str, dict[str, Any]]) -> list[str]:
    out = ["## Reply health and cost", "",
           "Calls include retries. Cost is what was charged (Claude: API-equivalent, on the"
           " Pro plan). Output tokens per call, reasoning in parentheses.", "",
           "| Model | Backend | Prompts | Valid samples | Retried | Lost prompts | Calls |"
           " $/call | $ total | Output tokens |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    out += [health_row(name, run) for name, run in runs.items()]
    return out + [""]


def mean_rank(a: Sequence[float], b: Sequence[float]) -> list[float]:
    return [(x + y) / 2 for x, y in zip(ranks(a), ranks(b))]


def effort_stat(xs: Sequence[float], guess: Sequence[float], step: Sequence[float]) -> Stat:
    """ρ with the guess ratio and with the step ratio, averaged."""
    def stat(d: Sequence[int]) -> float | None:
        a = spearman([xs[i] for i in d], [guess[i] for i in d])
        b = spearman([xs[i] for i in d], [step[i] for i in d])
        return None if a is None or b is None else (a + b) / 2
    return stat


def rho_with(xs: Sequence[float], ys: Sequence[float]) -> Stat:
    return lambda d: spearman([xs[i] for i in d], [ys[i] for i in d])


def easiest(xs: Sequence[float], share: float) -> set[int]:
    """The indexes of the lowest-scoring `share` of items, ties broken by order."""
    order = sorted(range(len(xs)), key=lambda i: (xs[i], i))
    return set(order[:round(len(xs) * share)])


def keep_rate(model: Sequence[float], opus: Sequence[float]) -> float | None:
    """When the model drops the third it scores hardest, the share of Opus's easiest two
    thirds (by points) that it keeps."""
    good = easiest(opus, 2 / 3)
    if not good:
        return None
    kept = easiest(model, 2 / 3)
    return len(good & kept) / len(good)


def effort_section(set_name: str, rev: str, runs: dict[str, dict[str, Any]],
                   samples: int | None, boot: int = BOOT) -> list[str]:
    from outcomes import load_ineg

    targets = load_ineg()
    opus3 = load_opus(set_name, rev, None)
    if opus3 is None:
        return alone_section(set_name, rev, runs, samples, targets, boot)
    base = truncated_feats(opus3, BASE_SAMPLES)
    control_run = load_opus(set_name, rev, "opus")
    control = truncated_feats(control_run, BASE_SAMPLES + 1) if control_run else None
    if control is not None and control_run is not None and control_run["samples"] < BASE_SAMPLES + 1:
        control = None
    out = ["## Against people's effort", "",
           "ρ is with the mean of the guess and step ratios (each model's own targets with"
           " Opus, so each row is paired). *Opus + model* combines Opus's 3 samples and the"
           " model's points by mean rank. Δ columns are differences from Opus at 3 samples and"
           " from Opus at 4 (the control); intervals are paired 95% bootstrap intervals"
           f" ({boot} resamples). Selection optimism isn't removed: with this many models, the"
           " best will look better than it is.", ""]
    if control is None:
        out += ["(No Opus run with a 4th sample yet, so no control column.)", ""]
    out += ["| Model | Targets | ρ alone | Agreement with Opus | Opus + model | Δ vs Opus 3 |"
            " Δ vs Opus 4 | Level bias | Keep rate |",
            "|---|---|---|---|---|---|---|---|---|"]
    for name, run in runs.items():
        feats = truncated_feats(run, samples)
        items = sorted(p for p in feats if p in base and p in targets
                       and (control is None or p in control))
        n = len(items)
        if n < 20:
            out.append(f"| {label(name)} | {n} | (too few) |")
            continue
        guess = [statistics.mean(targets[p].guess_ratios) for p in items]
        step = [statistics.mean(targets[p].step_ratios) for p in items]
        mine = [feats[p]["points"] for p in items]
        opus = [base[p]["points"] for p in items]
        both = mean_rank(opus, mine)
        stats = [effort_stat(opus, guess, step), effort_stat(mine, guess, step),
                 effort_stat(both, guess, step)]
        if control is not None:
            stats.append(effort_stat([control[p]["points"] for p in items], guess, step))
        idx = draws(n, boot)
        res = bootstrap(stats, n, idx)
        alone = num(res[1][0]) + ci(res[1][1])
        combo = num(res[2][0]) + ci(res[2][1])
        d3 = num(None if res[2][0] is None or res[0][0] is None else res[2][0] - res[0][0]) + ci(res[2][2])
        d4 = "–"
        if control is not None:
            vs4 = bootstrap([stats[3], stats[2]], n, idx)
            d4 = num(None if vs4[1][0] is None or vs4[0][0] is None else vs4[1][0] - vs4[0][0]) + ci(vs4[1][2])
        agree = num(rho_with(mine, opus)(range(n)))
        bias = statistics.mean(feats[p]["level"] - BAND_LEVEL[targets[p].band] for p in items)
        keep = keep_rate(mine, opus)
        out.append(f"| {label(name)} | {n} | {alone} | {agree} | {combo} | {d3} | {d4} | {num(bias)} |"
                   f" {'–' if keep is None else f'{keep:.0%}'} |")
    mine0 = set().union(*(set(r["prompts"]) for r in runs.values())) if runs else set(base)
    keys0 = sorted(p for p in base if p in targets and p in mine0)
    n0 = len(keys0)
    guess0 = [statistics.mean(targets[p].guess_ratios) for p in keys0]
    step0 = [statistics.mean(targets[p].step_ratios) for p in keys0]
    pts0 = [base[p]["points"] for p in keys0]
    res0 = bootstrap([effort_stat(pts0, guess0, step0)], n0, draws(n0, boot))
    out += ["", f"Opus at 3 samples on all {n0} targets: ρ {num(res0[0][0])}{ci(res0[0][1])}.", ""]
    return out


def alone_section(set_name: str, rev: str, runs: dict[str, dict[str, Any]],
                  samples: int | None, targets: dict[str, Any], boot: int) -> list[str]:
    """Without an Opus run: each model's points alone (the screen's measure) and level bias."""
    out = ["## Against people's effort", "",
           f"No default Opus run for {set_name} at {rev[:7]}, so each model is shown alone:"
           " ρ of its points with the mean of the guess and step ratios, with a 95% bootstrap"
           f" interval ({boot} resamples), and level bias against the designers' band.", "",
           "| Model | Targets | ρ alone | ρ with guesses | ρ with steps | Level bias |",
           "|---|---|---|---|---|---|"]
    for name, run in runs.items():
        feats = truncated_feats(run, samples)
        items = sorted(p for p in feats if p in targets)
        n = len(items)
        if n < 20:
            out.append(f"| {label(name)} | {n} | (too few) |")
            continue
        guess = [statistics.mean(targets[p].guess_ratios) for p in items]
        step = [statistics.mean(targets[p].step_ratios) for p in items]
        mine = [feats[p]["points"] for p in items]
        res = bootstrap([effort_stat(mine, guess, step)], n, draws(n, boot))
        bias = statistics.mean(feats[p]["level"] - BAND_LEVEL[targets[p].band] for p in items)
        out.append(f"| {label(name)} | {n} | {num(res[0][0])}{ci(res[0][1])} |"
                   f" {num(spearman(mine, guess))} | {num(spearman(mine, step))} | {num(bias)} |")
    return out + [""]


def report(set_name: str, rev: str, models: Sequence[str], samples: int | None) -> str:
    runs = {m: r for m in models if (r := load(set_name, rev, m)) is not None}
    missing = [m for m in models if m not in runs]
    out = [f"# Models on the rubric: {set_name} at {rev[:7]}", "",
           "Generated by `tools/rubric.py models`; don't edit by hand. See"
           " [docs/rubric-models.md](../../docs/rubric-models.md).",
           "" if not samples else f"\nFirst {samples} sample(s) of each model's run.", ""]
    if missing:
        out += [f"Not recorded yet: {', '.join(missing)}.", ""]
    out += health(runs)
    if is_ineg(set_name):
        out += effort_section(set_name, rev, runs, samples)
    return "\n".join(out)


def cmd_models(set_name: str, rev: str, models: Sequence[str], samples: int | None,
               out_dir: Path = RUBRIC_DIR / "compare") -> int:
    unknown = [m for m in models if m not in MODELS]
    if unknown:
        print(f"error: unknown models {unknown}; choose from {', '.join(MODELS)}")
        return 1
    full = full_rev(rev)
    text = report(set_name, full, models, samples)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"models-{set_name}-{full[:7]}.md"
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path.relative_to(RUBRIC_DIR.parent)}")
    return 0
