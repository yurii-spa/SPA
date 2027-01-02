#!/usr/bin/env python3
"""Очередь Problem-карточек в промпте: правило выбора замкнуто и по умолчанию молчит.

Вопрос узкий — «как названные входы превращаются в префикс» — и задаётся прямым вызовом
`scripts/lib/problem_queue_prefix.py` (та же причина, что у классификаторов шагов 0a-ГОЛОД
и 0a: тело обёртки исполнимо только через песочницу).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_LIB = _REPO / "scripts" / "lib" / "problem_queue_prefix.py"
_WRAPPER = _REPO / "scripts" / "agent_orchestrator.sh"


def _load():
    spec = importlib.util.spec_from_file_location("_problem_queue_prefix", _LIB)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pq = _load()


def _card(tracker: Path, name: str, status: str) -> None:
    tracker.mkdir(parents=True, exist_ok=True)
    (tracker / name).write_text(
        f"---\ntitle: x\nstatus: {status}\nsource: problem_store\n---\n\nstatus: done\n",
        encoding="utf-8")


def _scene(tmp_path: Path, *, problems: dict, ok_cycles: int = 0, bad_cycles: int = 0):
    data = tmp_path / "data"
    data.mkdir(parents=True)
    (data / "problems.json").write_text(json.dumps({"problems": problems}), encoding="utf-8")
    lines = [json.dumps({"label": "orchestrator", "cause": "ok", "rc": 0})] * ok_cycles
    lines += [json.dumps({"label": "orchestrator", "cause": "auth_expired", "rc": 1})] * bad_cycles
    lines += ["{не json", json.dumps({"label": "other", "cause": "ok"})]
    (data / "claude_runs.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data, tmp_path / "tracker"


def _p(pid: str, *, status="OPEN", card=None, severity="WARNING", first="2026-12-01T00:00:00+00:00"):
    return {"problem_id": pid, "status": status, "card_path": card, "severity": severity,
            "first_seen": first}


def _prefix(data: Path, tracker: Path, *, mode: str, starve_rc="0", cockpit=""):
    return pq.build_prefix(mode=mode, problems_path=data / "problems.json", tracker_dir=tracker,
                           ledger=data / "claude_runs.jsonl", starve_rc=starve_rc,
                           cockpit_card=cockpit)[0]


def test_off_is_silent_even_with_a_ready_card(tmp_path):
    data, tracker = _scene(tmp_path, problems={"a|x": _p("a.x", card="/prod/t/c-a.md")}, ok_cycles=4)
    _card(tracker, "c-a.md", "backlog")
    assert _prefix(data, tracker, mode="off") == ""


def test_undeclared_mode_is_silent(tmp_path):
    data, tracker = _scene(tmp_path, problems={"a|x": _p("a.x", card="c-a.md")})
    _card(tracker, "c-a.md", "backlog")
    assert _prefix(data, tracker, mode="always") == ""


def test_free_names_the_card_only_when_the_cycle_is_free(tmp_path):
    data, tracker = _scene(tmp_path, problems={"a|x": _p("a.x", card="/prod/t/c-a")})
    _card(tracker, "c-a.md", "backlog")
    free = _prefix(data, tracker, mode="free", starve_rc="0")
    assert "c-a.md" in free and "problem_absent:a.x" in free
    assert "НЕ опережает" in free and "СЛОТ" not in free
    # голод найден, голод не измерен, пустой код — цикл НЕ свободен
    for rc in ("3", "1", "127", ""):
        assert _prefix(data, tracker, mode="free", starve_rc=rc) == "", rc


def test_cockpit_card_always_wins(tmp_path):
    data, tracker = _scene(tmp_path, problems={"a|x": _p("a.x", card="c-a.md")}, ok_cycles=4)
    _card(tracker, "c-a.md", "backlog")
    for mode in ("free", "every4"):
        assert _prefix(data, tracker, mode=mode, cockpit="cockpit-card.md") == ""


def test_every4_slot_counts_only_completed_cycles(tmp_path):
    problems = {"a|x": _p("a.x", card="c-a.md")}
    data, tracker = _scene(tmp_path, problems=problems, ok_cycles=4, bad_cycles=9)
    _card(tracker, "c-a.md", "backlog")
    slot = _prefix(data, tracker, mode="every4", starve_rc="3")
    assert "СЛОТ" in slot and "c-a.md" in slot and "следующему циклу" in slot
    data2, tracker2 = _scene(tmp_path / "s2", problems=problems, ok_cycles=5, bad_cycles=3)
    _card(tracker2, "c-a.md", "backlog")
    assert _prefix(data2, tracker2, mode="every4", starve_rc="3") == ""
    # вне слота every4 ведёт себя как free
    assert "цикл свободен" in _prefix(data2, tracker2, mode="every4", starve_rc="0")
    assert pq.is_slot(0) is False and pq.is_slot(8) is True


def test_only_open_problems_with_a_backlog_card_are_candidates(tmp_path):
    problems = {
        "closed|x": _p("closed.x", status="CLOSED", card="c-closed.md"),
        "nocard|x": _p("nocard.x", card=None),
        "missing|x": _p("missing.x", card="c-missing.md"),
        "blocked|x": _p("blocked.x", card="c-blocked.md", first="2026-10-01T00:00:00+00:00"),
        "owner|x": _p("owner.x", card="c-owner.md", first="2026-10-02T00:00:00+00:00"),
        "ready|x": _p("ready.x", card="c-ready.md", first="2026-12-20T00:00:00+00:00"),
    }
    data, tracker = _scene(tmp_path, problems=problems)
    _card(tracker, "c-closed.md", "backlog")
    _card(tracker, "c-blocked.md", "blocked")
    _card(tracker, "c-owner.md", "needs-owner")
    _card(tracker, "c-ready.md", "backlog")
    chosen, skipped = pq.select(pq.load_problems(data / "problems.json"), tracker)
    assert chosen["problem_id"] == "ready.x"
    assert len(skipped) == 4
    # строка `status: done` в ТЕЛЕ карточки ничего не значит
    assert pq.card_status(tracker / "c-ready.md") == "backlog"


def test_order_is_critical_then_oldest_then_id(tmp_path):
    problems = {
        "b|x": _p("b.x", card="c-b.md", first="2026-11-01T00:00:00+00:00"),
        "a|x": _p("a.x", card="c-a.md", first="2026-11-01T00:00:00+00:00"),
        "old|x": _p("old.x", card="c-old.md", first="2026-10-01T00:00:00+00:00"),
        "crit|x": _p("crit.x", card="c-crit.md", severity="CRITICAL", first="2026-12-25T00:00:00+00:00"),
    }
    data, tracker = _scene(tmp_path, problems=problems)
    for n in ("c-a.md", "c-b.md", "c-old.md", "c-crit.md"):
        _card(tracker, n, "backlog")
    loaded = pq.load_problems(data / "problems.json")
    assert pq.select(loaded, tracker)[0]["problem_id"] == "crit.x"
    del loaded["crit|x"]
    assert pq.select(loaded, tracker)[0]["problem_id"] == "old.x"
    del loaded["old|x"]
    assert pq.select(loaded, tracker)[0]["problem_id"] == "a.x"


def test_unreadable_store_is_not_measured_not_empty(tmp_path):
    data, tracker = _scene(tmp_path, problems={})
    (data / "problems.json").write_text("{broken", encoding="utf-8")
    assert "НЕ ИЗМЕРЕН" in _prefix(data, tracker, mode="free")
    (data / "problems.json").unlink()
    assert "НЕ ИЗМЕРЕН" in _prefix(data, tracker, mode="free")
    # а пустая очередь — это тишина, а не «не измерено»
    (data / "problems.json").write_text(json.dumps({"problems": {}}), encoding="utf-8")
    assert _prefix(data, tracker, mode="free") == ""


def _fake_reader(table):
    def read(name):
        return table.get(name, (None, pq.READ_ABSENT))
    return read


def test_status_is_asked_where_the_session_reads_not_in_the_prod_tree(tmp_path):
    """Замер 27.12: карточка на origin `done`, в прод-дереве `backlog`. Решает origin."""
    problems = {"o|x": _p("o.x", card="c-o.md", first="2026-10-14T00:00:00+00:00"),
                "r|x": _p("r.x", card="c-r.md", first="2026-12-08T00:00:00+00:00")}
    data, tracker = _scene(tmp_path, problems=problems)
    _card(tracker, "c-o.md", "backlog")          # прод-дерево врёт
    _card(tracker, "c-r.md", "backlog")
    reader = _fake_reader({"c-o.md": ("done", pq.READ_OK), "c-r.md": ("backlog", pq.READ_OK)})
    chosen, skipped = pq.select(pq.load_problems(data / "problems.json"), tracker, reader)
    assert chosen["problem_id"] == "r.x" and skipped[0].startswith("busy:")


def test_undelivered_cards_are_counted_and_named_in_the_prefix(tmp_path):
    problems = {"a|x": _p("a.x", card="c-a.md"), "s|x": _p("s.x", card="c-s.md")}
    data, tracker = _scene(tmp_path, problems=problems)
    reader = _fake_reader({"c-a.md": ("backlog", pq.READ_OK)})   # c-s.md на origin нет
    text = pq.build_prefix(mode="free", problems_path=data / "problems.json", tracker_dir=tracker,
                           ledger=data / "claude_runs.jsonl", starve_rc="0", cockpit_card="",
                           reader=reader)[0]
    assert "c-a.md" in text and "Ещё 1 Problem-карточ" in text


def test_unreadable_ref_is_not_measured_not_an_empty_queue(tmp_path):
    problems = {"a|x": _p("a.x", card="c-a.md")}
    data, tracker = _scene(tmp_path, problems=problems)
    reader = _fake_reader({"c-a.md": (None, pq.READ_UNMEASURED)})
    text = pq.build_prefix(mode="free", problems_path=data / "problems.json", tracker_dir=tracker,
                           ledger=data / "claude_runs.jsonl", starve_rc="0", cockpit_card="",
                           reader=reader)[0]
    assert "НЕ ИЗМЕРЕН" in text and "c-a.md" not in text
    # ref_reader на каталоге без git отвечает третьим исходом, а не «карточки нет»
    assert pq.ref_reader(tmp_path, "origin/main")("c-a.md") == (None, pq.READ_UNMEASURED)


def test_done_card_of_a_reopened_problem_is_offered_with_an_order_to_reopen_it(tmp_path):
    reopened = _p("o.x", card="c-o.md")
    reopened["reopened_at"] = "2026-12-22T05:34:00+00:00"
    never = _p("n.x", card="c-n.md")             # done и НЕ открывалась повторно — не кандидат
    data, tracker = _scene(tmp_path, problems={"o|x": reopened, "n|x": never})
    reader = _fake_reader({"c-o.md": ("done", pq.READ_OK), "c-n.md": ("done", pq.READ_OK)})
    text = pq.build_prefix(mode="free", problems_path=data / "problems.json", tracker_dir=tracker,
                           ledger=data / "claude_runs.jsonl", starve_rc="0", cockpit_card="",
                           reader=reader)[0]
    assert "c-o.md" in text and "done→backlog" in text and "c-n.md" not in text


def test_main_never_exits_nonzero(tmp_path, capsys):
    assert pq.main(["--mode", "free"]) == 0
    assert "НЕ ИЗМЕРЕН" in capsys.readouterr().out
    data, tracker = _scene(tmp_path, problems={})
    assert pq.main(["--mode", "off", "--problems", str(data / "problems.json"), "--ref", "",
                    "--tracker-dir", str(tracker), "--ledger", str(data / "claude_runs.jsonl")]) == 0
    assert capsys.readouterr().out == ""


def test_wrapper_is_off_by_default_and_names_the_prefix_in_the_prompt():
    text = _WRAPPER.read_text(encoding="utf-8")
    assert 'PROBLEM_QUEUE_MODE="${SPA_PROBLEM_QUEUE_MODE:-off}"' in text
    assert 'if [ "$PROBLEM_QUEUE_MODE" != "off" ]; then' in text
    assert 'PROMPT="${COCKPIT_PREFIX}${PROBLEM_PREFIX}${STARVE_PREFIX}' in text
    assert '--ref "${SPA_PROBLEM_QUEUE_REF:-origin/main}"' in text
    # текст шага (3) не даёт сессии выбирать Problem-карточку самой
    assert "бери ТОЛЬКО ту, что названа строкой «ШАГ 0a-ПРОБЛЕМЫ»" in text
