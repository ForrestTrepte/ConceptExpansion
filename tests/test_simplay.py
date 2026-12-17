"""Tests for tools/simplay.py with scripted models: no LLM calls, no cache."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest
import simplay
from notation import Board
from playtest_logs import LogGame
from simplay import Role, Spec


def spec(mode: simplay.Mode = "model-clues", **kw: Any) -> Spec:
    return Spec(
        id="test",
        mode=mode,
        prompts=("Pizza",),
        guesser=Role("claude-haiku-5-5", "low"),
        clue_giver=Role("claude-sonnet-5-5") if mode == "model-clues" else None,
        **kw,
    )


class Script:
    """A fake model: replies come from per-role queues, and requests are kept."""

    def __init__(self, **replies: Sequence[object]) -> None:
        self.replies = {role.replace("_", "-"): list(r) for role, r in replies.items()}
        self.requests: list[tuple[str, dict[str, Any], int]] = []

    async def __call__(self, role: str, request: dict[str, Any], attempt: int) -> object:
        self.requests.append((role, request, attempt))
        return self.replies[role].pop(0)

    def prompts(self, role: str) -> list[str]:
        return ["".join(r["prompt"]) for ro, r, _ in self.requests if ro == role]


def first(lines: list[str], action: str = "clue", confidence: int = 4) -> dict[str, Any]:
    return {"confidence": confidence, "action": action, "plan": "food first", "lines": lines}


def nxt(verdict: str, lines: list[str], yes_to: str = "", action: str = "clue") -> dict[str, Any]:
    return {"verdict": verdict, "yes_to": yes_to, "action": action, "plan": "p", "lines": lines}


def guess(*g: str) -> dict[str, Any]:
    return {"guesses": list(g)}


def judged(*correct: bool) -> dict[str, Any]:
    return {"correct": list(correct)}


def run_full(script: Script, answer: str = "Pizza", **kw: Any) -> simplay.Game:
    return asyncio.run(simplay.play_model_clues(script, spec(**kw), answer, 1))


def test_solved_by_exact_guess_without_judging() -> None:
    script = Script(clue_giver=[first(["?g A14", "+ H4"])], guesser=[guess("Pie", "pizza")])
    game = run_full(script)
    assert (game.outcome, game.solved_at, game.confidence) == ("solved", 1, 4)
    assert [r for r, _, _ in script.requests] == ["clue-giver", "guesser"]


def test_yes_then_solved_by_judge() -> None:
    script = Script(
        clue_giver=[first(["?g A14"]), nxt("yes", ["+ H4"], yes_to="pie")],
        guesser=[guess("Pie", "Cake"), guess("Pizza pie")],
        judge=[judged(False, False), judged(True)],
    )
    game = run_full(script)
    assert (game.outcome, game.solved_at) == ("solved", 2)
    assert game.turns[0].yes_to == "Pie"
    assert (game.turns[1].correct_by, game.turns[1].correct_guess) == ("judge", "Pizza pie")
    assert [r for r, _, _ in script.requests] == [
        "clue-giver", "guesser", "judge", "clue-giver", "guesser", "judge"
    ]
    guesser_view = script.prompts("guesser")[1]
    assert "Clue-giver: Yes: Pie" in guesser_view
    assert "food first" not in guesser_view  # the plan is private
    assert "Pizza" not in "".join(script.requests[1][1]["system"]) + guesser_view


def test_invalid_lines_are_retried_with_the_error() -> None:
    script = Script(
        clue_giver=[first(["?g A14 it is round"]), first(["?g A14"])],
        guesser=[guess("Pizza")],
    )
    game = run_full(script)
    assert game.outcome == "solved"
    assert [a for _, _, a in script.requests] == [0, 1, 0]
    assert "rejected" in script.prompts("clue-giver")[1]
    assert len(game.invalid) == 1


def test_error_after_max_attempts() -> None:
    script = Script(clue_giver=[first(["nope"])] * simplay.MAX_ATTEMPTS)
    game = run_full(script)
    assert game.outcome == "error"


def test_judge_sees_only_answer_and_guesses() -> None:
    script = Script(
        clue_giver=[first(["?g A14"])], guesser=[guess("Pizza pie", "Pie")], judge=[judged(True, False)]
    )
    run_full(script)
    _, req, _ = script.requests[-1]
    assert req["model"] == simplay.JUDGE.model
    assert req["prompt"].startswith("Answer: Pizza\n\nGuesses:\n1. Pizza pie\n2. Pie")
    assert "A14" not in req["prompt"] + req["system"]


def test_judge_reply_must_cover_every_guess() -> None:
    script = Script(
        clue_giver=[first(["?g A14"])],
        guesser=[guess("Pizza pie", "Pie")],
        judge=[judged(True), judged(True, False)],
    )
    game = run_full(script)
    assert game.outcome == "solved"
    assert game.invalid[0]["role"] == "judge"


def test_yes_to_must_be_a_guess() -> None:
    script = Script(
        clue_giver=[first(["?g A14"]), nxt("yes", [], yes_to="Pizza"), nxt("no", ["+ H4"])],
        guesser=[guess("Cake"), guess("Pizza")],
        judge=[judged(False)],
    )
    game = run_full(script)
    assert game.outcome == "solved"
    assert game.invalid[0]["role"] == "clue-giver"


def test_skip_and_give_up_and_pass() -> None:
    assert run_full(Script(clue_giver=[first([], action="skip", confidence=1)])).outcome == "skipped"
    gave_up = Script(
        clue_giver=[first(["?g A14"]), nxt("no", [], action="give_up")],
        guesser=[guess("Cake")],
        judge=[judged(False)],
    )
    assert run_full(gave_up).outcome == "gave_up"
    passed = Script(clue_giver=[first(["?g A14"])], guesser=[{"guesses": []}])
    assert run_full(passed).outcome == "passed"


def test_out_of_rounds_after_last_judging() -> None:
    script = Script(
        clue_giver=[first(["?g A14"]), nxt("no", ["+ H4"])],
        guesser=[guess("Cake"), guess("Pie")],
        judge=[judged(False), judged(False)],
    )
    game = run_full(script, max_rounds=2)
    assert game.outcome == "out_of_rounds"
    assert script.requests[-1][0] == "judge"


def test_clue_giver_cannot_say_correct() -> None:
    script = Script(
        clue_giver=[first(["?g A14"]), nxt("correct", []), nxt("no", [], action="give_up")],
        guesser=[guess("Cake")],
        judge=[judged(False)],
    )
    game = run_full(script)
    assert game.outcome == "gave_up"
    assert game.invalid[0]["role"] == "clue-giver"


def test_human_clues_use_logged_steps_then_extra_rounds() -> None:
    human = LogGame(
        prompt="Break the ice",
        card=1,
        number=7,
        source="playtests/x.md:9",
        kind="claude-clues",
        result="solved",
        solved_step=9,
        clues=(("?g B8", "+ F8"), ("!r E5 [on the rock]",)),
        yes=("Hail",),
    )
    script = Script(
        guesser=[guess("Breakup"), guess("hail"), guess("Ice"), guess("Break the ice!")],
        judge=[judged(False), judged(False), judged(False)],
    )
    game = asyncio.run(simplay.play_human_clues(script, spec("human-clues", extra_rounds=2), human, 1))
    assert (game.outcome, game.solved_at, game.source) == ("solved", 4, "playtests/x.md:9")
    assert game.turns[1].verdict == "yes" and game.turns[1].yes_to == "hail"
    assert game.turns[2].lines == []
    assert "[on the rock]" in script.prompts("guesser")[1]


def test_too_many_guesses_rejected() -> None:
    with pytest.raises(simplay.Invalid):
        simplay.parse_guesses(guess("a", "b", "c", "d"), 3)
    assert simplay.parse_guesses(guess("Cat", "cat", "Dog"), 3) == (["Cat", "Dog"], False)


def test_match_key() -> None:
    assert simplay.matches("the spiderman", ["Spider-Man"])
    assert simplay.matches("Deja vu", ["Déjà vu"])
    assert not simplay.matches("Ice", ["Break the ice"])


def test_board_reference_leaves_out_worklists() -> None:
    ref = simplay.board_reference()
    assert "| A4 | Fauna / Animal |" in ref and "| A4 | Octopus;" in ref
    for word in ("Audit", "Compounds to re-band", "Lighthouse", "Clue mechanics"):
        assert word not in ref


def test_system_parts_are_separated() -> None:
    parts = simplay.system("role")
    assert all(p.endswith("\n\n") for p in parts)


def test_specs_load() -> None:
    paths = [*simplay.SPECS_DIR.glob("*.toml"), *simplay.PRIVATE_SPECS_DIR.glob("*.toml")]
    for path in paths:
        s = simplay.load_spec(path.stem)
        assert s.spend_limit_usd > 0


def test_markdown_report() -> None:
    script = Script(clue_giver=[first(["?g A14"])], guesser=[guess("Pizza pie")], judge=[judged(True)])
    game = run_full(script)
    run = {"spec": asdict(spec()), "games": [asdict(game)], "entries": []}
    md = simplay.markdown(run)
    assert "| Pizza | 1/1 | 1 |" in md
    assert "Guesses: Pizza pie → Correct (judge: Pizza pie)" in md


def test_usage_limit_stops_the_run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from datetime import UTC, datetime

    from llmemo import UsageLimitReached

    async def refused(_spec: Spec) -> tuple[dict[str, Any], object]:
        raise UsageLimitReached("limit", resets_at=datetime(2026, 11, 23, 4, 0, tzinfo=UTC))

    monkeypatch.setattr(simplay, "run_spec", refused)
    monkeypatch.setattr(simplay, "write_run", lambda _run: pytest.fail("wrote a partial run"))
    assert simplay.cmd_run(["dry-run-model-clues"]) == 2
    out = capsys.readouterr().out
    assert "usage limit" in out and "2026-11-2" in out


def test_insufficient_credit_stops_the_run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from llmemo import InsufficientCredit

    async def refused(_spec: Spec) -> tuple[dict[str, Any], object]:
        raise InsufficientCredit("credit too low", http_status=402)

    monkeypatch.setattr(simplay, "run_spec", refused)
    monkeypatch.setattr(simplay, "write_run", lambda _run: pytest.fail("wrote a partial run"))
    assert simplay.cmd_run(["dry-run-model-clues"]) == 2
    assert "Add credits" in capsys.readouterr().out


def test_agreement_with_humans() -> None:
    def g(human: str, outcome: str, comments: bool = False) -> dict[str, Any]:
        return {"human_result": human, "outcome": outcome, "clue_comments": comments}

    games = [g("solved", "solved"), g("failed", "solved"), g("failed", "out_of_rounds", True)]
    rows = simplay.agreement(games)
    assert "| All games | 1/1 | 1/2 | 2/3 (67%) |" in rows
    assert "| Without clue comments | 1/1 | 1/1 | 1/2 (50%) |" in rows


def test_one_guess_wording() -> None:
    req = simplay.guesser_request(spec(max_guesses=1, guesser_prompt="guesser-instinct"), [])
    assert "Give up to 1 guess, best first" in req["prompt"]
    assert "say up to 1 guess:" in req["system"][-1]
    assert req["jsonSchema"]["properties"]["guesses"]["maxItems"] == 1


def test_list_reference() -> None:
    req = simplay.clue_giver_request(spec(reference="list"), "Pizza", [])
    ref = req["system"][1]
    assert "A4: Fauna / Animal. Picture: Octopus;" in ref
    assert "Sky, grass" not in ref  # backgrounds are left out
    assert "Clear: Transparent / Invisible / Glass." in ref
    assert len([line for line in ref.splitlines() if ":" in line[:7]]) == 118
    default = simplay.clue_giver_request(spec(), "Pizza", [])
    assert "| A4 | Fauna / Animal |" in default["system"][1]  # existing runs unchanged


def test_openrouter_guesser_request() -> None:
    s = replace(spec("human-clues"), guesser=Role("openai/gpt-6-luna", "low", "openrouter", 2000))
    req = simplay.guesser_request(s, [simplay.Turn(["?g A1"], "?g A1")])
    assert req["backend"] == "openrouter" and req["endpoint"] == "chat/completions"
    body = req["body"]
    assert body["model"] == "openai/gpt-6-luna"
    assert body["reasoning"] == {"effort": "low"} and body["max_tokens"] == 2000
    system, user = body["messages"]
    claude = simplay.guesser_request(spec("human-clues"), [simplay.Turn(["?g A1"], "?g A1")])
    assert system["content"] == "".join(claude["system"]) and user["content"] == claude["prompt"]
    schema = body["response_format"]["json_schema"]["schema"]
    assert "maxItems" not in schema["properties"]["guesses"]


def test_structured_reply_from_either_backend() -> None:
    assert simplay.structured({"structured_output": {"guesses": []}}) == {"guesses": []}
    fenced = {"choices": [{"message": {"content": '```json\n{"guesses": ["Cat"]}\n```'}}]}
    assert simplay.structured(fenced) == {"guesses": ["Cat"]}
    assert simplay.structured({"choices": [{"message": {"content": "Cat!"}}]}) is None
    assert simplay.structured("nope") is None


def test_openrouter_clue_giver(tmp_path: Path) -> None:
    (tmp_path / "x.toml").write_text(
        'mode = "model-clues"\nprompts = []\nspend_limit_usd = 1.0\n'
        '[clue_giver]\nmodel = "openai/gpt-6.2-sol"\nbackend = "openrouter"\neffort = "high"\ntimeout_s = 300\n'
        '[guesser]\nmodel = "claude-haiku-5-5"\n'
    )
    s = simplay.load_spec("x", tmp_path)
    assert s.clue_giver is not None and s.clue_giver.timeout_s == 300
    req = simplay.clue_giver_request(s, "Pizza", [])
    assert req["backend"] == "openrouter"
    body = req["body"]
    assert body["model"] == "openai/gpt-6.2-sol" and body["reasoning"] == {"effort": "high"}
    claude = simplay.clue_giver_request(spec(), "Pizza", [])
    assert body["messages"][0]["content"] == "".join(claude["system"])
    assert body["messages"][1]["content"] == claude["prompt"]
    confidence = body["response_format"]["json_schema"]["schema"]["properties"]["confidence"]
    assert "minimum" not in confidence and "maximum" not in confidence
    # Out-of-range confidence, no longer stopped by the schema, is rejected and retried.
    script = Script(clue_giver=[first(["?g A14"], confidence=7), first(["?g A14"])],
                    guesser=[guess("Pizza")])
    game = run_full(script)
    assert game.outcome == "solved" and "confidence must be 1-5" in game.invalid[0]["error"]


def test_skipping_off() -> None:
    off = simplay.clue_giver_request(spec(skip=False), "Pizza", [])
    on = simplay.clue_giver_request(spec(), "Pizza", [])
    assert "Skip if" in on["system"][-1]  # recorded runs unchanged
    assert "Skip" not in off["system"][-1] and "rate your confidence" in off["system"][-1]
    assert on["prompt"].endswith("markers, or skip.") and off["prompt"].endswith("first markers.")
    assert off["jsonSchema"]["properties"]["action"]["enum"] == ["clue"]
    script = Script(clue_giver=[first([], action="skip", confidence=1), first(["?g A14"], confidence=1)],
                    guesser=[guess("Pizza")])
    game = run_full(script, skip=False)
    assert game.outcome == "solved" and game.confidence == 1
    assert "skipping is off" in game.invalid[0]["error"]


def test_ineg_specs_are_private(tmp_path: Path) -> None:
    body = ('mode = "model-clues"\nprompt_set = "ineg-trial"\nspend_limit_usd = 1.0\nskip = false\n'
            '[clue_giver]\nmodel = "claude-opus-5-5"\n[guesser]\nmodel = "claude-haiku-5-5"\n')
    (tmp_path / "x.toml").write_text(body)
    with pytest.raises(ValueError, match="private"):
        simplay.load_spec("x", tmp_path)
    s = simplay.load_spec("x", tmp_path, private=True)
    assert s.private and not s.skip and s.prompts == ()
    assert s.cache_dir == simplay.PRIVATE_CACHE_DIR and s.runs_dir == simplay.PRIVATE_RUNS_DIR
    (tmp_path / "y.toml").write_text(body.replace('skip = false\n', 'prompts = ["Pizza"]\n'))
    with pytest.raises(ValueError, match="without prompts"):
        simplay.load_spec("y", tmp_path, private=True)
    (tmp_path / "z.toml").write_text(body.replace("ineg-trial", "played"))
    with pytest.raises(ValueError, match="prompt_set must be"):
        simplay.load_spec("z", tmp_path, private=True)


def test_specs_are_found_in_either_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    public, private = tmp_path / "public", tmp_path / "private"
    public.mkdir()
    private.mkdir()
    monkeypatch.setattr(simplay, "SPECS_DIR", public)
    monkeypatch.setattr(simplay, "PRIVATE_SPECS_DIR", private)
    body = 'mode = "model-clues"\nprompts = []\nspend_limit_usd = 1.0\n[clue_giver]\nmodel = "m"\n[guesser]\nmodel = "m"\n'
    (public / "a.toml").write_text(body)
    (private / "b.toml").write_text(body)
    assert not simplay.load_spec("a").private and simplay.load_spec("b").private
    (private / "a.toml").write_text(body)
    with pytest.raises(ValueError, match="both"):
        simplay.load_spec("a")
    with pytest.raises(ValueError, match="no spec"):
        simplay.load_spec("c")


def test_usage_by_role() -> None:
    u: dict[str, Any] = {}
    simplay._add_usage(u, {"costUsd": 0.02}, "clue-giver")
    simplay._add_usage(u, {"costUsd": 0.001}, "guesser")
    simplay._add_usage(u, {"costUsd": 0.03}, "clue-giver")
    assert u["calls"] == 3 and u["by_role"]["clue-giver"] == {"calls": 2, "cost_usd": 0.05}


def test_openrouter_reasoning_off() -> None:
    s = replace(spec("human-clues"), guesser=Role("google/gemma-4-26b-a4b-it", "none", "openrouter"))
    body = simplay.guesser_request(s, [])["body"]
    assert body["reasoning"] == {"enabled": False}
    assert set(body["response_format"]["json_schema"]["schema"]["properties"]) == {"guesses"}


def test_backend_error_counts_as_a_failed_attempt() -> None:
    from llmemo import BackendError

    calls: list[int] = []

    async def flaky(role: str, request: dict[str, Any], attempt: int) -> object:
        calls.append(attempt)
        if role == "guesser" and attempt == 0:
            raise BackendError("timeout", "took over 60 s")
        return {"clue-giver": first(["?g A14"]), "guesser": guess("Pizza")}[role]

    game = asyncio.run(simplay.play_model_clues(flaky, spec(), "Pizza", 1))
    assert game.outcome == "solved"
    assert game.invalid == [{"role": "guesser", "attempt": "0", "error": "backend: timeout: took over 60 s"}]


def test_usage_limit_is_not_retried() -> None:
    from llmemo import UsageLimitReached

    async def limited(role: str, request: dict[str, Any], attempt: int) -> object:
        raise UsageLimitReached("limit")

    with pytest.raises(UsageLimitReached):
        asyncio.run(simplay.play_model_clues(limited, spec(), "Pizza", 1))


def test_insufficient_credit_is_not_retried() -> None:
    from llmemo import InsufficientCredit

    calls: list[int] = []

    async def broke(role: str, request: dict[str, Any], attempt: int) -> object:
        calls.append(attempt)
        raise InsufficientCredit("credit too low", http_status=402)

    with pytest.raises(InsufficientCredit):
        asyncio.run(simplay.play_model_clues(broke, spec(), "Pizza", 1))
    assert calls == [0]


def test_in_daemon_thread() -> None:
    import time

    async def main() -> tuple[object, bool]:
        value = await simplay.in_daemon_thread(lambda x: x * 2, 21)
        try:
            await asyncio.wait_for(simplay.in_daemon_thread(time.sleep, 5), 0.1)
            timed_out = False
        except TimeoutError:
            timed_out = True
        return value, timed_out

    start = time.monotonic()
    assert asyncio.run(main()) == (42, True)
    assert time.monotonic() - start < 2  # the sleeping thread doesn't hold up the end


def test_in_daemon_thread_passes_errors() -> None:
    def boom(_: object) -> None:
        raise ValueError("no")

    async def main() -> None:
        await simplay.in_daemon_thread(boom, None)

    with pytest.raises(ValueError, match="no"):
        asyncio.run(main())


def test_call_summary() -> None:
    from llmemo import Totals

    replayed = Totals(hits=186, cached_cost_usd=0.4213)
    assert simplay.call_summary(replayed) == "186 calls (186 cached, 0 recorded), $0.42 API-equivalent"
    mixed = Totals(hits=10, misses=5, cached_cost_usd=0.1, uncached_cost_usd=0.05)
    assert simplay.call_summary(mixed).endswith("$0.15 API-equivalent, $0.05 spent now")


def test_usage_probe_reads_before_the_first_backend_call_and_at_the_end() -> None:
    calls: list[str] = []

    class FakeClaude:
        def record_usage(self, ledger: object, *, source: str, spend_limit: object) -> None:
            calls.append(source)

    probe = simplay.UsageProbe(FakeClaude(), object(), "simplay x")
    probe.end()
    assert calls == []  # only replays: no readings
    probe.before_record(None)
    probe.before_record(None)
    probe.end()
    assert calls == ["simplay x start", "simplay x end"]


def test_notation_reminder() -> None:
    plain = simplay.clue_giver_request(spec(), "Pizza", [])
    reminded = simplay.clue_giver_request(spec(notation_reminder=True), "Pizza", [])
    assert "Lines hold notation only" not in plain["system"][-1]  # recorded runs unchanged
    text = reminded["system"][-1]
    assert simplay.NOTATION_REMINDER in text
    assert text.index("Never use words to hint.") < text.index("Lines hold notation only")
    # with skipping off too
    both = simplay.clue_giver_text(skip=False, reminder=True)
    assert "Lines hold notation only" in both and "Skip if" not in both


def test_lenient_lines() -> None:
    board = Board()
    board.apply_all(["?g A14", "!k B5", "+ C3"])
    lines, warnings = simplay.lenient_lines(
        ["No", "Yes: Lego", "-!k all", "-?g A14", "-!k C3", "+r D4", "notes"], board)
    assert lines == ["-k all", "-?g", "-!k C3", "+r D4", "notes"]  # wrong pawn code kept
    assert len(warnings) == 4
    assert "verdict as a line" in warnings[0] and "code on a pawn removal" in warnings[3]


def test_lenient_game_counts_warnings_instead_of_retrying() -> None:
    def script() -> Script:
        return Script(
            clue_giver=[first(["?g A14"]), nxt("no", ["No", "-!g all", "?g B5"])],
            guesser=[["Lego", "Drone"], guess("Pizza")],
            judge=[judged(False, False)],
        )

    strict = run_full(script())  # the bare list is rejected; the retry gets "Pizza"
    assert len(strict.invalid) == 1 and not strict.warnings and strict.solved_at == 1
    lenient = run_full(script(), lenient=True)
    assert lenient.outcome == "solved" and lenient.solved_at == 2
    assert not lenient.invalid
    assert [w["role"] for w in lenient.warnings] == ["guesser", "clue-giver", "clue-giver"]


def test_new_settings_left_out_of_old_runs(tmp_path: Path) -> None:
    body = ('mode = "model-clues"\nprompts = ["Pizza"]\nspend_limit_usd = 1.0\n'
            '[clue_giver]\nmodel = "claude-opus-5-5"\n[guesser]\nmodel = "claude-haiku-5-5"\n')
    (tmp_path / "old.toml").write_text(body)
    (tmp_path / "new.toml").write_text("lenient = true\nnotation_reminder = true\n" + body)
    old, new = simplay.load_spec("old", tmp_path), simplay.load_spec("new", tmp_path)
    assert not old.lenient and not old.notation_reminder
    assert new.lenient and new.notation_reminder
    old_d = {k: v for k, v in asdict(old).items()
             if not (k in ("notation_reminder", "lenient") and v is False)}
    assert "lenient" not in old_d and "notation_reminder" not in old_d
