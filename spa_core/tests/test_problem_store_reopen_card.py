#!/usr/bin/env python3
"""Повторно открытая Problem возвращает СВОЮ карточку в работу — и никогда её не закрывает."""
from __future__ import annotations

from pathlib import Path

from spa_core.monitoring import problem_store as ps


def _card(tracker: Path, name: str, status: str) -> Path:
    tracker.mkdir(parents=True, exist_ok=True)
    card = tracker / name
    card.write_text(f"---\ntrackerStatus:\n  type: agent-task\ntitle: x\nstatus: {status}\n"
                    f"source: problem_store\n---\n\nтело\n", encoding="utf-8")
    return card


def _status(card: Path) -> str:
    for line in card.read_text(encoding="utf-8").splitlines():
        if line.startswith("status:"):
            return line.split(":", 1)[1].strip()
    return ""


def _entry(name: str, *, reopened="2026-12-22T05:34:00+00:00", status=ps.STATUS_OPEN):
    return {"problem_id": "a.x", "status": status, "reopened_at": reopened,
            "card_path": f"/prod/nimbalyst-local/tracker/{name}"}


def test_done_card_of_a_reopened_problem_returns_to_backlog(tmp_path):
    card = _card(tmp_path, "c.md", "done")
    store, report = {"problems": {"a|x": _entry("c.md")}}, {}
    ps._reconcile_reopened(store, report, tracker_dir=tmp_path)
    assert _status(card) == "backlog"
    assert report["cards_reconciled"] == [{"problem_id": "a.x", "outcome": ps.CARD_RETURNED}]
    assert store["problems"]["a|x"]["card_reconciled_for"] == "2026-12-22T05:34:00+00:00"


def test_visible_statuses_are_never_touched(tmp_path):
    for st in ("backlog", "in-progress", "blocked", "needs-owner"):
        card = _card(tmp_path / st, "c.md", st)
        store, report = {"problems": {"a|x": _entry("c.md")}}, {}
        ps._reconcile_reopened(store, report, tracker_dir=tmp_path / st)
        # Статус видимой карточки не трогается НИКОГДА; с правки «отметка об эпизоде» в тело
        # дописывается одна строка о повторном открытии — и только она попадает в отчёт.
        assert _status(card) == st
        assert report == {"cards_reconciled": [{"problem_id": "a.x", "outcome": ps.CARD_NOTED}]}


def test_never_moves_a_card_to_done(tmp_path):
    card = _card(tmp_path, "c.md", "backlog")
    for status in (ps.STATUS_CLOSED, ps.STATUS_MITIGATED, ps.STATUS_INCIDENT):
        store, report = {"problems": {"a|x": _entry("c.md", status=status)}}, {}
        ps._reconcile_reopened(store, report, tracker_dir=tmp_path)
        assert _status(card) == "backlog" and report == {}


def test_once_per_episode_a_deliberately_closed_card_is_not_dragged_back(tmp_path):
    card = _card(tmp_path, "c.md", "done")
    store = {"problems": {"a|x": _entry("c.md")}}
    ps._reconcile_reopened(store, {}, tracker_dir=tmp_path)
    card.write_text(card.read_text(encoding="utf-8").replace("status: backlog", "status: done"),
                    encoding="utf-8")
    ps._reconcile_reopened(store, {}, tracker_dir=tmp_path)
    assert _status(card) == "done"
    # новый эпизод — новая сверка
    store["problems"]["a|x"]["reopened_at"] = "2026-12-30T00:00:00+00:00"
    ps._reconcile_reopened(store, {}, tracker_dir=tmp_path)
    assert _status(card) == "backlog"


def test_never_reopened_problem_is_left_alone(tmp_path):
    card = _card(tmp_path, "c.md", "done")
    store, report = {"problems": {"a|x": _entry("c.md", reopened=None)}}, {}
    ps._reconcile_reopened(store, report, tracker_dir=tmp_path)
    assert _status(card) == "done" and report == {}


def test_missing_card_is_named_and_retried(tmp_path):
    store, report = {"problems": {"a|x": _entry("нет-такой.md")}}, {}
    ps._reconcile_reopened(store, report, tracker_dir=tmp_path)
    assert report["cards_reconciled"][0]["outcome"] == ps.CARD_MISSING
    assert "card_reconciled_for" not in store["problems"]["a|x"]
