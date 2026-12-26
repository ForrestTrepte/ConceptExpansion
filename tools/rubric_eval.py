"""Check rubric scores against what happened in play (`rubric.py eval <set>`).

See docs/prompt-pipeline.md, "Evaluate and revise" and "How to calibrate on IneG".
Each measure is checked on its own, as well as the points and levels:

- **Our games:** rank correlation (Spearman's rho) with the outcome (solved in one step
  < solved < failed < skipped), how well it separates unsolved games from solved ones
  (AUC), and for tabletop games, correlation with the group's difficulty rating and,
  for quality measures, their interest rating. Tabletop and model-clued games are
  reported apart, and prompts named in the rubric text apart from both.
- **IneG:** rank correlation with each target's effort (guesses and steps as a ratio to
  their game's median, restarts, `(Yes)` and near-word guesses), the same within each
  band (does the rubric add anything to the designers' band?), AUC for targets that were
  ever given up on, and whether the rubric's routes and neighbors match what people
  did. The report names base-game prompts, so it is written to private/ only.

Small samples: with about 15 tabletop prompts, only large effects mean anything.
"""

from __future__ import annotations

import json
import subprocess
import statistics
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from outcomes import EFFORT, LEVELS, OurOutcome, TargetEffort, our_outcomes
from playtest_logs import DIFFICULTIES, INTERESTS
from rubric import INEG_RUBRIC_DIR, PHASES, ROOT, RUBRIC_DIR, is_ineg, runs_dir
from simplay import match_key

# Measures whose high values should mean *easier*: expect negative rho, AUC below 0.5.
EASIER_WHEN_HIGH = {"d1_foothold", "g1_recognition"}
QUALITY = ("quality", "q1_routes", "q2_aha_neighbor", "q3_picture_play", "q4_new_angle")


# Statistics ---------------------------------------------------------------------------


def ranks(xs: Sequence[float]) -> list[float]:
    """Ranks from 1, ties sharing their average rank."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Spearman's rho, or None with fewer than 4 pairs or a constant side."""
    if len(xs) < 4 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return float(num / den)


def auc(positive: Sequence[float], negative: Sequence[float]) -> float | None:
    """The chance that a positive (e.g. unsolved) item scores higher than a negative
    one, ties counting half. None if either side is empty."""
    if not positive or not negative:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in positive for n in negative)
    return wins / (len(positive) * len(negative))


def fmt(x: float | None, digits: int = 2) -> str:
    return "–" if x is None else f"{x:+.{digits}f}" if digits == 2 else f"{x:.{digits}f}"


# Features from runs -------------------------------------------------------------------


def load_runs(set_name: str, rev: str | None) -> dict[str, dict[str, Any]]:
    """The set's runs by phase, at `rev` (a prefix is enough) or at the newest revision
    among its runs."""
    d = runs_dir(set_name)
    runs = [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(d.glob(f"{set_name}-*.json"))] if d.exists() else []
    runs = [r for r in runs if r["set"] == set_name and "model_name" not in r]  # default models only
    if rev:
        runs = [r for r in runs if r["docs_rev"].startswith(rev)]
    if not runs:
        raise SystemExit(f"no runs for {set_name}" + (f" at {rev}" if rev else "")
                         + f" in {d.relative_to(ROOT)}; score the set first")
    if not rev:
        from rubric import git

        def when(r: dict[str, Any]) -> int:
            return int(git("show", "-s", "--format=%ct", r["docs_rev"]).strip())

        newest = max(runs, key=when)["docs_rev"]
        runs = [r for r in runs if r["docs_rev"] == newest]
    return {r["phase"]: r for r in runs}


def features(result: dict[str, Any]) -> dict[str, float] | None:
    """Each measure's mean over a prompt's valid samples, with the computed and model
    levels as their median rank (0 = too easy … 4 = too hard)."""
    ok = [s for s in result["samples"] if s["score"]]
    if not ok:
        return None
    summary = result["summary"]

    def mean(get: Callable[[dict[str, Any]], float]) -> float:
        return statistics.mean(float(get(s)) for s in ok)

    out = {
        "level": float(LEVELS.index(summary["level"])),
        "model_level": float(LEVELS.index(summary["model_level"])),
        "points": mean(lambda s: s["computed"]["points"]),
        "d1_foothold": mean(lambda s: s["score"]["d1_foothold"]),
        "built": mean(lambda s: s["computed"]["built"]),
        "far": mean(lambda s: s["computed"]["far"]),
        "d3_exact_wording": mean(lambda s: s["score"]["d3_exact_wording"]),
        "g1_recognition": mean(lambda s: s["score"]["g1_recognition"]),
        "spread": float(summary["spread"]),
    }
    if "quality" in ok[0]["computed"]:
        out["open_neighbors"] = mean(lambda s: s["computed"]["open_neighbors"])
        out["quality"] = mean(lambda s: s["computed"]["quality"])
        out["q1_routes"] = mean(lambda s: min(s["score"]["q1_routes"], 3))
        for q in ("q2_aha_neighbor", "q3_picture_play", "q4_new_angle"):
            out[q] = statistics.mean(float(s["score"][q]) for s in ok)
    return out


def by_prompt(run: dict[str, Any]) -> dict[str, dict[str, float]]:
    return {r["prompt"]: f for r in run["results"] if (f := features(r)) is not None}


# Our games ----------------------------------------------------------------------------


def measure_rows(
    feats: dict[str, dict[str, float]], items: Sequence[tuple[str, dict[str, float]]],
    *, tabletop: bool,
) -> list[str]:
    """One row per measure: rho with effort, AUC for unsolved, and for tabletop games
    rho with the difficulty and interest ratings. `items` pairs each prompt with its
    outcome values (effort, unsolved, and optionally difficulty, interest)."""
    names = list(next(iter(feats.values())))
    rows = []
    for name in names:
        pairs = [(feats[p][name], o) for p, o in items if p in feats]
        xs = [x for x, _ in pairs]
        rho = spearman(xs, [o["effort"] for _, o in pairs])
        a = auc([x for x, o in pairs if o["unsolved"]], [x for x, o in pairs if not o["unsolved"]])
        row = f"| {name}{' (↓)' if name in EASIER_WHEN_HIGH else ''} | {fmt(rho)} | {fmt(a, 3)} |"
        if tabletop:
            rated = [(x, o) for x, o in pairs if "difficulty" in o]
            rho_d = spearman([x for x, _ in rated], [o["difficulty"] for _, o in rated])
            liked = [(x, o) for x, o in pairs if "interest" in o]
            rho_i = (spearman([x for x, _ in liked], [o["interest"] for _, o in liked])
                     if name in QUALITY else None)
            row += f" {fmt(rho_d)} | {fmt(rho_i)} |"
        rows.append(row)
    return rows


def our_items(games: Sequence[OurOutcome]) -> list[tuple[str, dict[str, float]]]:
    """One item per prompt: mean effort over its games, unsolved if any game was, and
    the mean of any ratings."""
    out = []
    prompts = list(dict.fromkeys(g.prompt for g in games))
    for p in prompts:
        gs = [g for g in games if g.prompt == p]
        o: dict[str, float] = {
            "effort": statistics.mean(EFFORT[g.effort] for g in gs),
            "unsolved": float(any(g.result != "solved" for g in gs)),
        }
        if rated := [DIFFICULTIES.index(g.difficulty) for g in gs if g.difficulty]:
            o["difficulty"] = statistics.mean(rated)
        if liked := [INTERESTS.index(g.interest) for g in gs if g.interest]:
            o["interest"] = statistics.mean(liked)
        out.append((p, o))
    return out


def eval_ours(runs: dict[str, dict[str, Any]], games: Sequence[OurOutcome]) -> str:
    any_run = next(iter(runs.values()))
    named = set(any_run["named_in_rubric"])
    groups = [
        ("Tabletop games", [g for g in games if g.kind == "tabletop" and g.prompt not in named], True),
        ("Model-clued games", [g for g in games if g.kind == "claude-clues" and g.prompt not in named], False),
        ("Prompts named in the rubric (sanity check, all kinds)", [g for g in games if g.prompt in named], False),
    ]
    out = [
        f"# Rubric evaluation: {any_run['set']} at {any_run['docs_rev'][:7]}",
        "",
        "Generated by `tools/rubric.py eval`. ρ: Spearman rank correlation with the outcome"
        " (solved in 1 step < solved < failed < skipped). AUC: chance an unsolved prompt"
        " scores higher than a solved one (0.5 = no signal). (↓): high values should mean"
        " easier, so expect ρ < 0 and AUC < 0.5. Ratings are the group's (tabletop only).",
        "",
        f"Named in the rubric text ({len(named)}): {', '.join(sorted(named)) or 'none'}",
        "",
    ]
    for phase in PHASES:
        if phase not in runs:
            continue
        run = runs[phase]
        feats = by_prompt(run)
        out += [f"## Phase: {phase} ({run['model']}, effort {run['effort']}, "
                f"{run['samples']} sample(s))", ""]
        for title, gs, tabletop in groups:
            items = [(p, o) for p, o in our_items(gs) if p in feats]
            if not items or not feats:
                continue
            unsolved = sum(o["unsolved"] for _, o in items)
            out += [f"### {title}: {len(items)} prompts, {unsolved:.0f} unsolved", ""]
            head = "| Measure | ρ outcome | AUC unsolved |"
            sep = "|---|---|---|"
            if tabletop:
                head += " ρ difficulty rating | ρ interest |"
                sep += "---|---|"
            out += [head, sep, *measure_rows(feats, items, tabletop=tabletop), ""]
        out += level_table(run, games, named)
    out += prompt_table(runs, games, named)
    return "\n".join(out)


def level_table(run: dict[str, Any], games: Sequence[OurOutcome], named: set[str]) -> list[str]:
    """Predicted level against what happened, for tabletop games not named in the rubric:
    the group's rating, or failed / skipped."""
    levels = {r["prompt"]: r["summary"]["level"] for r in run["results"]
              if not r["summary"].get("error")}
    cols = ["skipped", "failed", *DIFFICULTIES]
    counts: Counter[tuple[str, str]] = Counter()
    for g in games:
        if g.kind == "tabletop" and g.prompt in levels and g.prompt not in named:
            actual = g.result if g.result != "solved" else g.difficulty or "solved"
            counts[(levels[g.prompt], actual)] += 1
    if not counts:
        return []
    out = ["Predicted level (rows) against tabletop results: a skip, a failure, or the"
           " group's difficulty rating for solved prompts.", "",
           "| Predicted | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for lv in LEVELS:
        if any(counts[(lv, c)] for c in cols):
            out.append(f"| {lv} | " + " | ".join(str(counts[(lv, c)] or "") for c in cols) + " |")
    return out + [""]


def prompt_table(runs: dict[str, dict[str, Any]], games: Sequence[OurOutcome], named: set[str]) -> list[str]:
    summaries = {ph: {r["prompt"]: r["summary"] for r in run["results"]} for ph, run in runs.items()}
    phases = [ph for ph in PHASES if ph in runs]
    out = ["## Prompts", "", "\\* named in the rubric text", "",
           "| Prompt | Kind | Result | Steps | Rating | "
           + " | ".join(f"{ph} level (points)" for ph in phases) + " | Model's level |",
           "|---|---|---|---|---|" + "---|" * len(phases) + "---|"]
    for g in games:
        cells = []
        for ph in phases:
            s = summaries[ph].get(g.prompt)
            cells.append("" if not s or s.get("error") else f"{s['level']} ({s['points']})")
        last = summaries[phases[-1]].get(g.prompt) or {}
        star = "\\*" if g.prompt in named else ""
        out.append(f"| {g.prompt}{star} | {g.kind} | {g.result} | {g.steps or ''} |"
                   f" {g.difficulty} | " + " | ".join(cells) + f" | {last.get('model_level', '')} |")
    return out + [""]


# IneG ---------------------------------------------------------------------------------

INEG_OUTCOMES: tuple[tuple[str, Callable[[TargetEffort], float]], ...] = (
    ("guess ratio", lambda t: statistics.mean(t.guess_ratios)),
    ("step ratio", lambda t: statistics.mean(t.step_ratios)),
    ("restarts", lambda t: t.mean("restarts")),
    ("yes + near", lambda t: t.mean("yes") + t.mean("near")),
)


def eval_ineg(runs: dict[str, dict[str, Any]], targets: dict[str, TargetEffort]) -> str:
    any_run = next(iter(runs.values()))
    named = set(any_run["named_in_rubric"])
    out = [
        f"# Rubric evaluation (private): {any_run['set']} at {any_run['docs_rev'][:7]}",
        "",
        "Generated by `tools/rubric.py eval`. Contains base-game prompts: never commit.",
        "ρ: Spearman with each effort measure (per target, mean over rounds). Within band:"
        " the mean of ρ with guess ratio inside each band. AUC: chance a target that was"
        " ever given up on scores higher. (↓): high values should mean easier.",
        f"Named in the rubric text and left out ({len(named)}): {', '.join(sorted(named)) or 'none'}",
        "",
    ]
    for phase in PHASES:
        if phase not in runs:
            continue
        run = runs[phase]
        feats = {p: f for p, f in by_prompt(run).items() if p in targets and p not in named}
        if not feats:
            continue
        ts = [targets[p] for p in feats]
        band = {p: float(("Blue", "Red", "Black").index(targets[p].band)) for p in feats}
        names = ["band (designers' label)", *next(iter(feats.values()))]
        out += [f"## Phase: {phase} ({len(feats)} targets)", "",
                "| Measure | " + " | ".join(f"ρ {n}" for n, _ in INEG_OUTCOMES)
                + " | ρ within band | AUC ever failed |",
                "|---|" + "---|" * (len(INEG_OUTCOMES) + 2)]
        for name in names:
            xs = [band[t.prompt] if name.startswith("band") else feats[t.prompt][name] for t in ts]
            cells = [fmt(spearman(xs, [get(t) for t in ts])) for _, get in INEG_OUTCOMES]
            within = [rho for b in ("Blue", "Red", "Black")
                      if (rho := spearman([x for x, t in zip(xs, ts) if t.band == b],
                                          [statistics.mean(t.guess_ratios) for t in ts if t.band == b]))
                      is not None]
            failed = [x for x, t in zip(xs, ts) if t.found_rate < 1]
            solved = [x for x, t in zip(xs, ts) if t.found_rate == 1]
            label = f"{name}{' (↓)' if name in EASIER_WHEN_HIGH else ''}"
            out.append(f"| {label} | " + " | ".join(cells)
                       + f" | {fmt(statistics.mean(within) if within else None)} | {fmt(auc(failed, solved), 3)} |")
        out.append("")
        lv = {r["prompt"]: r["summary"]["level"] for r in run["results"]
              if r["prompt"] in feats and not r["summary"].get("error")}
        counts = Counter((lv[p], targets[p].band) for p in lv)
        out += ["Predicted level against the designers' band:", "",
                "| Predicted | Blue | Red | Black |", "|---|---|---|---|"]
        for level in LEVELS:
            out.append(f"| {level} | " + " | ".join(str(counts[(level, b)] or "") for b in ("Blue", "Red", "Black")) + " |")
        out.append("")
        if phase == "rank":
            out += route_checks(run, targets, set(feats))
    out += target_table(runs, targets, named)
    return "\n".join(out)


def target_table(runs: dict[str, dict[str, Any]], targets: dict[str, TargetEffort],
                 named: set[str]) -> list[str]:
    """One row per scored target, by band, then from the most effort to the least (guess
    ratio), so the rubric's biggest misses are easy to find. Private: it names targets."""
    phases = [ph for ph in PHASES if ph in runs]
    by_phase = {ph: {r["prompt"]: r for r in runs[ph]["results"]} for ph in phases}
    scored = [p for p in runs[phases[-1]]["prompts"] if p in targets]
    bands = ("Blue", "Red", "Black")
    scored.sort(key=lambda p: (bands.index(targets[p].band), -statistics.mean(targets[p].guess_ratios)))
    out = ["## Targets", "",
           "\\* named in the rubric text (left out of the statistics). Human `?g`: the most"
           " common first Main Concept over the target's rounds.", "",
           "| Target | Band | Rounds | Found | Guess ratio | Step ratio | "
           + " | ".join(f"{ph} level (points)" for ph in phases)
           + " | Model's level | Spread | Rubric `?g` | Human `?g` |",
           "|---|---|---|---|---|---|" + "---|" * len(phases) + "---|---|---|---|"]
    for p in scored:
        t = targets[p]
        cells = []
        for ph in phases:
            s = by_phase[ph].get(p, {}).get("summary", {})
            cells.append("" if not s or s.get("error") else f"{s['level']} ({s['points']})")
        last = by_phase[phases[-1]][p]
        s = last["summary"]
        scores = [x["score"] for x in last["samples"] if x["score"]]
        key = "route" if scores and "route" in scores[0] else ""
        mains = Counter(x["route"]["main_concept"] if key else x["main_concept"] for x in scores)
        humans = Counter(r.main_concepts[0] for r in t.rounds if r.main_concepts)
        star = "\\*" if p in named else ""
        out.append(
            f"| {p}{star} | {t.band} | {len(t.rounds)} | {t.found_rate:.2f} |"
            f" {statistics.mean(t.guess_ratios):.2f} | {statistics.mean(t.step_ratios):.2f} | "
            + " | ".join(cells)
            + f" | {s.get('model_level', '')} | {s.get('spread', '')} |"
            f" {mains.most_common(1)[0][0] if mains else ''} |"
            f" {humans.most_common(1)[0][0] if humans else ''} |"
        )
    return out + [""]


def route_checks(run: dict[str, Any], targets: dict[str, TargetEffort], keep: set[str]) -> list[str]:
    """Does the rubric's best route look like what clue-givers did, and were its
    predicted neighbors actually guessed?"""
    main_top = main_any = icons_first = rounds = guessed = predicted = 0
    n = 0
    for r in run["results"]:
        if r["prompt"] not in keep:
            continue
        t = targets[r["prompt"]]
        scores = [s["score"] for s in r["samples"] if s["score"]]
        n += 1
        mains = Counter(rd.main_concepts[0] for rd in t.rounds if rd.main_concepts)
        top = mains.most_common(1)[0][0] if mains else ""
        ours = Counter(s["route"]["main_concept"] for s in scores).most_common(1)[0][0]
        main_top += ours == top
        main_any += any(ours in rd.main_concepts for rd in t.rounds)
        route = {s["route"]["main_concept"] for s in scores} | {c for s in scores for c in s["route"]["supporting"]}
        for rd in t.rounds:
            rounds += 1
            icons_first += bool(route & set(rd.first_step))
        wrong = {match_key(w) for rd in t.rounds for w in rd.wrong}
        for s in scores:
            for nb in s["d4_neighbors"]:
                predicted += 1
                guessed += match_key(nb["neighbor"]) in wrong
    if not n:
        return []
    return [
        "Routes and neighbors (rank phase):", "",
        f"- Rubric Main Concept = the most common human first `?g`: {main_top}/{n} targets",
        f"- Rubric Main Concept used as a `?g` in some round: {main_any}/{n} targets",
        f"- Rounds whose first step used an icon of the rubric's route: {icons_first}/{rounds}",
        f"- Predicted neighbors that someone guessed: {guessed}/{predicted}",
        "",
    ]


def cmd_eval(set_name: str, rev: str | None) -> int:
    runs = load_runs(set_name, rev)
    rid = f"{set_name}-{next(iter(runs.values()))['docs_rev'][:7]}"
    if is_ineg(set_name):
        from outcomes import load_ineg

        report = eval_ineg(runs, load_ineg())
        path = INEG_RUBRIC_DIR / "evals" / f"{rid}.md"
    else:
        report = eval_ours(runs, our_outcomes())
        path = RUBRIC_DIR / "evals" / f"{rid}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report + "\n", encoding="utf-8")
    print(report)
    print(f"\nwrote {path.relative_to(ROOT)}")
    write_index()
    return 0


SET_NOTES = {
    "pilot": "5 played prompts, for the first recording",
    "played": "every prompt with human guessers in `playtests/`",
    "ineg-trial": "20 IneG targets (7/7/6 per band), a subset of `ineg-sample`",
    "ineg-sample": "100 IneG targets played at least twice (33/33/34 per band)",
    "ineg-confirm": "the next 100 IneG targets after `ineg-sample` (33/33/34 per band), none shared with it",
    "ineg": "all 533 IneG targets",
    "pool": "every prompt in `data/prompts.csv` that isn't rejected or a rubric example",
}


def index_markdown(ours: Sequence[Path], ineg: Sequence[Path] | None) -> str:
    """The evals index: a row per report, our own and (if `private/` is present) IneG."""
    from rubric import git

    def rows(paths: Sequence[Path], prefix: str) -> list[str]:
        out = ["| Report | Set | Docs revision |", "|---|---|---|"]
        for path in paths:
            set_name, rev = path.stem.rsplit("-", 1)
            try:
                date = git("show", "-s", "--format=%cs", rev).strip()
            except subprocess.CalledProcessError:
                date = ""
            out.append(f"| [{path.name}]({prefix}{path.name}) | `{set_name}`: "
                       f"{SET_NOTES.get(set_name, '')} | {rev}" + (f" ({date})" if date else "") + " |")
        return out

    out = [
        "# Rubric evaluations",
        "",
        "Generated by `tools/rubric.py eval` (and `all`); don't edit by hand. Each report",
        "compares one set's rubric scores, at one revision of the docs the requests are built",
        "from, with what happened in play. How they're read:",
        "[prompt-pipeline.md](../../docs/prompt-pipeline.md#5-evaluate-and-revise). The",
        "outcomes they're checked against: [outcomes.md](../outcomes.md).",
        "",
        "## Our prompts",
        "",
        *rows(ours, ""),
        "",
        "## IneG/concept (private)",
        "",
        "These name base-game prompts, so they're in the private repo. The links work only",
        "when it's cloned into `private/` (see",
        "[Backup](../../docs/prompt-pipeline.md#the-inegconcept-dataset)). Findings at the",
        "level of measures, with no prompts, are in",
        "[IneG calibrations](../../docs/prompt-pipeline.md#ineg-calibrations).",
        "",
        *rows(ineg or [], "../../private/ineg-concept/rubric/evals/"),
        "",
    ]
    return "\n".join(out)


def write_index() -> None:
    """Rewrite rubric/evals/README.md. Skipped without `private/`, so a clone without
    the private repo doesn't drop the IneG rows."""
    ineg_dir = INEG_RUBRIC_DIR / "evals"
    if not INEG_RUBRIC_DIR.parent.exists():
        print("note: private/ isn't present, so rubric/evals/README.md wasn't rewritten")
        return
    ours = sorted((RUBRIC_DIR / "evals").glob("*.md"))
    ours = [p for p in ours if p.name != "README.md"]
    ineg = sorted(ineg_dir.glob("*.md")) if ineg_dir.exists() else []
    path = RUBRIC_DIR / "evals" / "README.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(index_markdown(ours, ineg), encoding="utf-8")
