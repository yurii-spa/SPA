"""Недоставленное сообщение о восстановлении повторяется, пока не дойдёт, — но ограниченно.

До правки: сбой связи на восстановлении → запись становится «ok», следующий вызов
видит «плохого состояния не было» и молчит. Владелец получил тревогу и не получил отбой.
Транспорт подменён: ничего не отправляется.
"""
from __future__ import annotations

from datetime import timedelta

from spa_core.telegram import push_policy as pp
from spa_core.tests import test_grouping_sequence_pinned as t
from spa_core.tests import test_problem_episode_and_alert_safety as base


def _marks(attempts):
    return [(n, ok, "✅" in text) for n, ok, text in attempts]


def test_failed_recovery_is_retried_until_delivered_and_then_silent(tmp_path, monkeypatch):
    out, attempts, ceil = t._drive(tmp_path, monkeypatch, [{"a"}, set(), set(), set(), set()], fail_at={1, 2})
    assert _marks(attempts) == [(0, True, False), (1, False, True), (2, False, True), (3, True, True)]
    assert out == [True, False, False, True, False]         # дошло на шаге 3, дальше тишина
    assert ceil["pushed"] == 1                              # восстановление потолок не тратит
    rec = pp.current_record("system_critical", data_dir=tmp_path)
    assert rec["state"] == "ok" and "resolved_pending" not in rec and "resolved_gave_up" not in rec


def test_delivered_recovery_is_not_repeated(tmp_path, monkeypatch):
    out, attempts, _ = t._drive(tmp_path, monkeypatch, [{"a"}, set(), set(), set()])
    assert _marks(attempts) == [(0, True, False), (1, True, True)] and out == [True, True, False, False]


def test_resolve_without_prior_alarm_stays_silent(tmp_path, monkeypatch):
    out, attempts, _ = t._drive(tmp_path, monkeypatch, [set(), set(), set()], fail_at={0, 1})
    assert attempts == [] and out == [False, False, False]


def test_retry_is_bounded_by_attempts(tmp_path, monkeypatch):
    n = pp.RESOLVED_RETRY_MAX
    seq = [{"a"}] + [set()] * (n + 4)
    out, attempts, _ = t._drive(tmp_path, monkeypatch, seq, fail_at=set(range(1, n + 5)))
    assert len([a for a in attempts if "✅" in a[2]]) == n  # ровно столько попыток, потом отказ
    rec = pp.current_record("system_critical", data_dir=tmp_path)
    assert rec["state"] == "ok" and rec.get("resolved_gave_up") is True and "resolved_pending" not in rec


def test_retry_is_bounded_by_age(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(pp, "_send", lambda text: sent.append(text) or len(sent) == 1)   # только тревога доходит
    kw = dict(data_dir=tmp_path, send=True)
    assert pp.push_critical("system_critical", "CRITICAL", "t", "b", now=base.T0, dedup_key="k", **kw) is True
    assert pp.push_critical("system_critical", "OK", "t", "", resolved=True, now=base.T0 + timedelta(minutes=5), **kw) is False
    late = base.T0 + timedelta(hours=pp.RESOLVED_RETRY_HOURS + 1)
    assert pp.push_critical("system_critical", "OK", "t", "", resolved=True, now=late, **kw) is False
    assert len(sent) == 2                                   # позже срока повторной попытки не было
    assert pp.current_record("system_critical", data_dir=tmp_path).get("resolved_gave_up") is True


def test_new_alarm_cancels_pending_recovery(tmp_path, monkeypatch):
    out, attempts, _ = t._drive(tmp_path, monkeypatch, [{"a"}, set(), {"b"}, {"b"}, set()], fail_at={1})
    assert _marks(attempts) == [(0, True, False), (1, False, True), (2, True, False), (4, True, True)]
    assert "resolved_pending" not in pp.current_record("system_critical", data_dir=tmp_path)
    # устаревшее «всё в порядке» после новой тревоги не уходит: на шаге 3 тишина
    assert out == [True, False, True, False, True]


def test_send_false_does_not_leave_pending(tmp_path):
    kw = dict(data_dir=tmp_path, send=False)
    pp.push_critical("system_critical", "CRITICAL", "t", "b", dedup_key="k", **kw)
    pp.push_critical("system_critical", "OK", "t", "", resolved=True, **kw)
    assert "resolved_pending" not in pp.current_record("system_critical", data_dir=tmp_path)
