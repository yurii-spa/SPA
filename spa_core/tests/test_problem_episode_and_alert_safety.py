#!/usr/bin/env python3
"""Эпизод Problem и сохранность критических тревог (правки редактора поверх A3b, A3, A4).

1. Причина ПРОШЛОГО эпизода не закрывает нынешний — и уже закрытая ею запись отзывается.
2. Повтор обновляет карточку: одна отметка на эпизод, статус видимой карточки не меняется.
3. Сообщение называет идентификатор Problem и имя карточки, экранированные для HTML.
4. Группировка не глушит ни одну тревогу, которая уходила до неё, и ничего не шлёт молча.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from spa_core.monitoring import problem_store as ps
from spa_core.telegram import problem_grouping as pg
from spa_core.telegram import push_policy as pp

T0 = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
OLD_RCA = "2026-10-27T10:00:00+00:00"
MEASURED = {"agent_health": {"status": "measured"}}
COND = {"agent": "com.spa.x", "cause_code": "exit_nonzero:1", "source": "agent_health",
        "detail": "last_exit=1", "severity": "WARNING"}
KEY = ps.problem_key("com.spa.x", "exit_nonzero:1")
_ORIG_RECORD = pp.current_record


def _closed_by_old_rca() -> dict:
    return {"problems": {KEY: {
        "problem_id": ps.problem_id("com.spa.x", "exit_nonzero:1"), "agent": "com.spa.x",
        "cause_code": "exit_nonzero:1", "source": "agent_health", "status": ps.STATUS_CLOSED,
        "occurrences": 10, "first_seen": "2026-10-06T00:00:00+00:00",
        "last_seen": "2026-10-28T00:00:00+00:00", "recent_observations": [],
        "consecutive_absences": 5, "detail": "last_exit=1", "severity": "WARNING",
        "rca": {"cause": "октябрь", "recorded_at": OLD_RCA}, "card_path": "/t/c.md",
        "acceptance_probe": "problem_absent:x"}}}


def _tick(store, present: bool, n: int, sources=MEASURED):
    ps.update_store(store, [COND] if present else [], sources, now=T0 + timedelta(minutes=5 * n))
    return store["problems"][KEY]


def test_old_cause_does_not_close_a_new_episode_end_to_end():
    store = _closed_by_old_rca()
    p = _tick(store, True, 1)
    assert p["status"] == ps.STATUS_OPEN and p["reopened_at"]
    for n in (2, 3, 4, 5):
        p = _tick(store, False, n)
        assert p["status"] == ps.STATUS_MITIGATED, "прежняя причина закрыла новый эпизод"
    # причина ЭТОГО эпизода записана ⇒ после двух чистых прогонов запись закрывается
    p["rca"] = {"cause": "декабрь", "recorded_at": (T0 + timedelta(minutes=26)).isoformat()}
    assert _tick(store, False, 6)["status"] == ps.STATUS_CLOSED


def test_record_closed_earlier_by_an_old_cause_is_revoked_once_measured():
    store = _closed_by_old_rca()
    store["problems"][KEY]["reopened_at"] = "2026-12-22T05:34:00+00:00"
    # источник не измерен ⇒ запись не трогается (третий исход)
    p = _tick(store, False, 1, {"agent_health": {"status": "not_measured"}})
    assert p["status"] == ps.STATUS_CLOSED and "closure_revoked_at" not in p
    p = _tick(store, False, 2)
    assert p["status"] == ps.STATUS_MITIGATED and p["closure_revoked_at"]
    assert p["rca"]["cause"] == "октябрь", "прежняя причина не должна стираться"


def test_never_reopened_closed_record_stays_closed():
    store = _closed_by_old_rca()
    assert _tick(store, False, 1)["status"] == ps.STATUS_CLOSED


def test_timestamps_with_z_and_without_zone_compare():
    p = {"rca": {"recorded_at": "2026-12-30T10:00:00Z"}, "reopened_at": "2026-12-30T09:00:00"}
    assert ps._rca_covers_episode(p) is True
    p = {"rca": {"recorded_at": "2026-12-30T08:00:00"}, "reopened_at": "2026-12-30T09:00:00Z"}
    assert ps._rca_covers_episode(p) is False


def test_new_cause_keeps_the_previous_one_in_history(tmp_path):
    ps.save_store(tmp_path, _closed_by_old_rca())
    entry = ps.record_rca(tmp_path, agent="com.spa.x", cause_code="exit_nonzero:1",
                          cause="декабрь", now=T0)
    assert entry["rca"]["cause"] == "декабрь"
    assert [r["cause"] for r in entry["rca_history"]] == ["октябрь"]


def _card(tracker: Path, status: str) -> Path:
    tracker.mkdir(parents=True, exist_ok=True)
    card = tracker / "c.md"
    card.write_text(f"---\ntrackerStatus:\n  type: agent-task\ntitle: x\nstatus: {status}\n"
                    f"source: problem_store\n---\n\nтело\n", encoding="utf-8")
    return card


def test_repeat_updates_the_card_once_per_episode(tmp_path):
    card = _card(tmp_path, "backlog")
    head = card.read_text(encoding="utf-8")
    entry = {"problem_id": "com.spa.x.exit_nonzero_1", "agent": "com.spa.x",
             "cause_code": "exit_nonzero:1", "status": ps.STATUS_OPEN, "occurrences": 7,
             "reopened_at": "2026-12-30T04:10:00+00:00", "card_path": "/prod/tracker/c.md"}
    store = {"problems": {KEY: entry}}
    for _ in range(3):
        ps._reconcile_reopened(store, {}, tracker_dir=tmp_path)
    text = card.read_text(encoding="utf-8")
    assert text.startswith(head.rstrip("\n")), "прежний текст и фронтматтер изменены"
    assert text.count("## Повторное открытие") == 1 and "problem_absent:com.spa.x.exit_nonzero_1" in text
    assert "status: backlog" in text
    entry["reopened_at"] = "2027-01-02T00:00:00+00:00"          # следующий эпизод
    report: dict = {}
    ps._reconcile_reopened(store, report, tracker_dir=tmp_path)
    assert card.read_text(encoding="utf-8").count("## Повторное открытие") == 2
    assert report["cards_reconciled"] == [
        {"problem_id": "com.spa.x.exit_nonzero_1", "outcome": ps.CARD_NOTED}]


def test_alert_names_the_problem_and_a_safe_card_reference():
    block = pg.group_block([{"problem_id": "a<b>.x", "first_seen": "2026-10-06T00:00:00+00:00",
                             "occurrences": 3,
                             "card_path": "/Users/someone/SPA/tracker/agent-task-<i>.md"}])
    assert "a&lt;b&gt;.x" in block and "agent-task-&lt;i&gt;.md" in block
    assert "/Users/" not in block and "http" not in block, "в сообщении путь на диске или адрес"


class _Monitor:
    """Настоящий `_grouped_page` на подменённом хранилище состояния отправки."""

    def __init__(self, data_dir: Path, monkeypatch):
        from spa_core.monitoring import system_health_monitor as shm
        self.shm, self.data_dir = shm, data_dir
        self.m = shm.SystemHealthMonitor.__new__(shm.SystemHealthMonitor)
        self.m.data_dir = data_dir
        self.m._format_page = lambda report: "PAGE"
        monkeypatch.setattr(pp, "current_record",
                            lambda key, **_kw: _ORIG_RECORD(key, data_dir=data_dir))

    @staticmethod
    def report(ids):
        return {"overall_status": "CRITICAL" if ids else "OK",
                "checks": [{"id": i, "status": "CRITICAL"} for i in ids]}

    def step(self, ids, prev_ids, n, *, grouped: bool, calls: list) -> bool:
        now = T0 + timedelta(minutes=30 * n)
        if not ids:
            return pp.push_critical("system_critical", "OK", "t", "", resolved=True,
                                    data_dir=self.data_dir, now=now, send=False)
        kwargs: dict = {}
        if grouped:
            page, key, silent = self.m._grouped_page(self.report(ids), self.report(prev_ids))
            calls.append((key, silent))
            if key is not None:
                kwargs["dedup_key"] = key
        return pp.push_critical("system_critical", "CRITICAL", "t", "PAGE",
                                data_dir=self.data_dir, now=now, send=False, **kwargs)


SEQ = [{"a"}, {"a"}, {"a", "b"}, {"a"}, {"a"}, {"a", "b"}, set(), set(), {"a"}, {"c"}, set(),
       {"a", "b", "c"}, {"b"}, {"b"}, {"b"}, {"a", "b"}]


def test_grouping_never_loses_an_alert_that_was_sent_before(tmp_path, monkeypatch):
    plain, grouped, calls = [], [], []
    for name, out, flag in (("plain", plain, False), ("grouped", grouped, True)):
        mon, prev = _Monitor(tmp_path / name, monkeypatch), set()
        for n, ids in enumerate(SEQ):
            out.append(mon.step(ids, prev, n, grouped=flag, calls=calls))
            prev = ids
    lost = [n for n, (a, b) in enumerate(zip(plain, grouped)) if a and not b]
    assert not lost, f"тревога уходила без группировки и пропала с ней на шагах {lost}"
    assert sum(grouped) >= sum(plain)
    # вход в CRITICAL и RESOLVED слышны в обоих режимах на тех же шагах
    assert [n for n, s in enumerate(plain) if s] == [0, 6, 8, 10, 11]
    # с группировкой дополнительно слышна НОВАЯ критическая проверка внутри плохого эпизода
    assert grouped[2] and grouped[9]
    assert all(silent is False for _, silent in calls), "молчаливая запись без отправки"


def test_ceiling_is_not_spent_silently_on_a_shrunk_set(tmp_path, monkeypatch):
    mon, calls, prev = _Monitor(tmp_path, monkeypatch), [], set()
    for n, ids in enumerate([{"a", "b"}, {"a"}, {"a"}, {"a"}]):
        mon.step(ids, prev, n, grouped=True, calls=calls)
        prev = ids
    state = pp._load_state(pp._tg_dir(tmp_path))
    spent = [c.get("pushed") for c in state.values() if isinstance(c, dict) and "pushed" in c]
    assert calls[1][0] == calls[0][0] == calls[3][0], "ключ сужен без сообщения"
    assert pp.current_record("system_critical")["fingerprint"] == calls[0][0]
    assert spent in ([], [1]) or max(spent) == 1, f"потолок потрачен {spent} раз при одном сообщении"


def test_episode_note_itself_is_idempotent(tmp_path):
    card = _card(tmp_path, "backlog")
    entry = {"problem_id": "p", "agent": "a", "cause_code": "c", "occurrences": 1,
             "reopened_at": "2026-12-30T04:10:00+00:00"}
    assert ps._note_episode(card, entry) is True
    assert ps._note_episode(card, entry) is False
    assert card.read_text(encoding="utf-8").count("problem-episode:") == 1
    assert ps._note_episode(card, {**entry, "reopened_at": None}) is False
