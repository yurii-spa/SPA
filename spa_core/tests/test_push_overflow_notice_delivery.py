"""Уведомление о переполнении дневного потолка отмечается отправленным ТОЛЬКО при успехе.

Источник: SPA-PUSH-GATE-KEY-22 (GATE.md, вывод В2): флаг ставился независимо от
результата отправки — при сбое связи уведомление терялось и в этот день не
повторялось. Транспорт подменён: ничего не отправляется.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from spa_core.telegram import push_policy as pp


class Transport:
    """Подмена отправки: очередь исходов (True/False); когда кончилась — True."""

    def __init__(self, outcomes=()):
        self.outcomes = list(outcomes)
        self.calls: list[str] = []

    def __call__(self, text: str) -> bool:
        self.calls.append(text)
        return self.outcomes.pop(0) if self.outcomes else True

    def notices(self) -> list[str]:
        return [t for t in self.calls if "лимит уведомлений" in t.lower()]


@pytest.fixture
def tr(monkeypatch):
    t = Transport()
    monkeypatch.setattr(pp, "_send", t)
    return t


def _dt(h=12, m=0, s=0, day=1):
    return datetime(2026, 6, day, h, m, s, tzinfo=timezone.utc)


def _fill(tmp_path, n, *, day=1):
    """Потратить n единиц потолка разными разовыми событиями (доставка удачна)."""
    for i in range(n):
        assert pp.push_critical("pilot_request", "INFO", f"lead {i}", "b",
                                data_dir=str(tmp_path), daily_ceiling=n, now=_dt(day=day)) is True


def _ceil(tmp_path):
    return pp._load_state(pp._tg_dir(tmp_path))["ceiling"]


def test_failed_notice_is_not_marked_and_is_retried_until_delivered(tmp_path, tr):
    _fill(tmp_path, 2)
    tr.outcomes = [False, False, True]          # два сбоя связи, затем успех
    for i in range(5):
        assert pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                                daily_ceiling=2, now=_dt(12, i + 1), dedup_key="k1") is False
        c = _ceil(tmp_path)
        assert c["coalesced_sent"] is (i >= 2), f"вызов {i}"
    assert len(tr.notices()) == 3                # 2 неудачные попытки + 1 удачная, дальше тишина
    c = _ceil(tmp_path)
    assert c["coalesced_failed"] == 2 and c["coalesced_sent_at"] == _dt(12, 3).isoformat()


def test_delivered_notice_goes_once_per_day(tmp_path, tr):
    _fill(tmp_path, 2)
    for i in range(4):
        pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                         daily_ceiling=2, now=_dt(13, i), dedup_key=f"k{i}")
    assert len(tr.notices()) == 1 and _ceil(tmp_path)["coalesced_sent"] is True


def test_oneshot_path_also_retries_a_failed_notice(tmp_path, tr):
    _fill(tmp_path, 2)
    tr.outcomes = [False, True]
    for i in range(3):
        pp.push_critical("pilot_request", "INFO", f"over {i}", "b", data_dir=str(tmp_path),
                         daily_ceiling=2, now=_dt(14, i))
    assert len(tr.notices()) == 2 and _ceil(tmp_path)["coalesced_sent"] is True


def test_failed_notice_keeps_the_alarm_pending(tmp_path, tr):
    _fill(tmp_path, 2)
    tr.outcomes = [False]
    pp.push_critical("system_critical", "CRITICAL", "авария", "b", data_dir=str(tmp_path),
                     daily_ceiling=2, now=_dt(15), dedup_key="k1")
    rec = pp.current_record("system_critical", data_dir=str(tmp_path))
    assert rec["state"] == "bad" and rec["entry_pushed"] is False   # тревога ждёт повтора
    assert rec["fingerprint"] == "k1"


def test_day_boundary_resets_flag_and_delivers_the_held_alarm(tmp_path, tr):
    _fill(tmp_path, 2)
    tr.outcomes = [False]
    pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                     daily_ceiling=2, now=_dt(23, 59, 59), dedup_key="k1")
    assert _ceil(tmp_path)["coalesced_sent"] is False
    before = len(tr.calls)
    # 00:00:00 следующих суток UTC: потолок новый, недоставленная тревога уходит сама
    assert pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                            daily_ceiling=2, now=_dt(0, 0, 0, day=2), dedup_key="k1") is True
    c = _ceil(tmp_path)
    assert c["date"] == "2026-06-02" and c["pushed"] == 1 and c["coalesced_sent"] is False
    assert "coalesced_failed" not in c           # счётчик сбоев не переезжает в новые сутки
    assert len(tr.calls) == before + 1 and not tr.notices()[1:]


def test_send_false_mode_is_unchanged(tmp_path, tr):
    for i in range(2):
        pp.push_critical("pilot_request", "INFO", f"l{i}", "b", data_dir=str(tmp_path),
                         daily_ceiling=2, now=_dt(), send=False)
    pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                     daily_ceiling=2, now=_dt(), send=False, dedup_key="k")
    assert tr.calls == [] and _ceil(tmp_path)["coalesced_sent"] is True


def test_works_without_an_injected_clock(tmp_path, tr):
    # метка времени не передана: ворота берут текущее время сами и не падают
    for i in range(2):
        assert pp.push_critical("pilot_request", "INFO", f"l{i}", "b",
                                data_dir=str(tmp_path), daily_ceiling=2) is True
    tr.outcomes = [False, True]
    for _ in range(2):
        assert pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                                daily_ceiling=2, dedup_key="k") is False
    assert len(tr.notices()) == 2 and _ceil(tmp_path)["coalesced_sent"] is True
