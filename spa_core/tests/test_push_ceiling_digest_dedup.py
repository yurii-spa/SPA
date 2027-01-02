"""Одно событие за исчерпанным потолком попадает в очередь сводки один раз.

Источник: SPA-PUSH-GATE-KEY-22 (GATE.md, вывод В2, седьмая строка): пока потолок
исчерпан, каждый следующий вызов с тем же ключом снова клал то же событие в
очередь — по записи на вызов. Транспорт подменён: ничего не отправляется.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from spa_core.telegram import push_policy as pp


@pytest.fixture
def sent(monkeypatch):
    out: list[str] = []
    monkeypatch.setattr(pp, "_send", lambda text: (out.append(text), True)[1])
    return out


def _dt(h=12, m=0, s=0, day=1):
    return datetime(2026, 6, day, h, m, s, tzinfo=timezone.utc)


def _fill(tmp_path, n, day=1):
    for i in range(n):
        pp.push_critical("pilot_request", "INFO", f"lead {i}", "b",
                         data_dir=str(tmp_path), daily_ceiling=n, now=_dt(day=day))


def _crit(tmp_path, key, minute, *, title="t", day=1, h=12, ceiling=2):
    return pp.push_critical("system_critical", "CRITICAL", title, "b", data_dir=str(tmp_path),
                            daily_ceiling=ceiling, now=_dt(h, minute, day=day), dedup_key=key)


def _queued(tmp_path, event_key="system_critical"):
    q = pp.drain_digest_queue(data_dir=str(tmp_path), clear=False)
    return [i for i in q if i["event_key"] == event_key]


def test_same_incident_repeated_calls_give_one_digest_item(tmp_path, sent):
    _fill(tmp_path, 2)
    for m in range(1, 13):                       # двенадцать вызовов монитора, инцидент тот же
        assert _crit(tmp_path, "A", m) is False
    q = _queued(tmp_path)
    assert len(q) == 1 and q[0]["fingerprint"] == "A" and q[0]["reason"] == "ceiling_exceeded"


def test_different_incidents_each_keep_their_own_item(tmp_path, sent):
    _fill(tmp_path, 2)
    for m, key in enumerate(["A", "A", "B", "B", "C", "A", "B", "C"], start=1):
        _crit(tmp_path, key, m, title=f"инцидент {key}")
    q = _queued(tmp_path)
    assert [i["fingerprint"] for i in q] == ["A", "B", "C"]      # три разных, без повторов
    assert [i["title"] for i in q] == ["инцидент A", "инцидент B", "инцидент C"]


def test_first_event_over_the_ceiling_is_not_lost(tmp_path, sent):
    _fill(tmp_path, 2)
    _crit(tmp_path, "A", 1, title="первое за потолком")
    assert [i["title"] for i in _queued(tmp_path)] == ["первое за потолком"]


def test_new_episode_after_resolved_is_queued_again(tmp_path, sent):
    _fill(tmp_path, 2)
    _crit(tmp_path, "A", 1)
    pp.resolve("system_critical", "ok", data_dir=str(tmp_path), now=_dt(12, 5))
    _crit(tmp_path, "A", 10)
    _crit(tmp_path, "A", 11)
    assert len(_queued(tmp_path)) == 2           # два эпизода — две записи, не четыре


def test_call_without_incident_key_is_deduplicated_per_event_key(tmp_path, sent):
    _fill(tmp_path, 2)
    for m in range(1, 5):
        _crit(tmp_path, None, m)
    assert len(_queued(tmp_path)) == 1


def test_different_event_keys_do_not_shadow_each_other(tmp_path, sent):
    _fill(tmp_path, 2)
    _crit(tmp_path, "A", 1)
    pp.push_critical("core_agent_down", "CRITICAL", "агент", "b", data_dir=str(tmp_path),
                     daily_ceiling=2, now=_dt(12, 2), dedup_key="A")
    assert len(_queued(tmp_path)) == 1 and len(_queued(tmp_path, "core_agent_down")) == 1


def test_oneshot_events_are_all_queued(tmp_path, sent):
    _fill(tmp_path, 2)
    for i in range(3):
        pp.push_critical("pilot_request", "INFO", f"over {i}", "b", data_dir=str(tmp_path),
                         daily_ceiling=2, now=_dt(13, i))
    assert [i["title"] for i in _queued(tmp_path, "pilot_request")] == ["over 0", "over 1", "over 2"]


def test_marks_reset_on_the_utc_day_boundary(tmp_path, sent):
    _fill(tmp_path, 2)
    _crit(tmp_path, "A", 59, h=23)
    n = len(sent)
    assert _crit(tmp_path, "A", 0, h=0, day=2) is True           # новые сутки: тревога уходит
    assert len(sent) == n + 1
    assert "digest_queued" not in pp._load_state(pp._tg_dir(tmp_path))["ceiling"]
    # сутки 2: потрачена одна единица (сама тревога A); при потолке 1 он снова исчерпан
    assert _crit(tmp_path, "B", 30, h=1, day=2, ceiling=1) is False
    assert [i["fingerprint"] for i in _queued(tmp_path)] == ["A", "B"]


def test_transport_failure_of_the_notice_does_not_duplicate_the_item(tmp_path, monkeypatch):
    monkeypatch.setattr(pp, "_send", lambda text: "лимит уведомлений" not in text.lower())
    _fill(tmp_path, 2)
    for m in range(1, 6):                        # уведомление о переполнении не доходит ни разу
        _crit(tmp_path, "A", m)
    assert len(_queued(tmp_path)) == 1


def test_event_is_queued_even_when_the_notice_was_not_delivered(tmp_path, monkeypatch):
    monkeypatch.setattr(pp, "_send", lambda text: "лимит уведомлений" not in text.lower())
    _fill(tmp_path, 2)
    _crit(tmp_path, "A", 1, title="авария")
    assert [i["title"] for i in _queued(tmp_path)] == ["авария"]


def test_calls_without_a_timestamp_are_deduplicated_too(tmp_path, sent):
    # время не передано ни в одном вызове: ворота сами берут текущее
    day = datetime.now(timezone.utc).date()
    for i in range(2):
        pp.push_critical("pilot_request", "INFO", f"lead {i}", "b",
                         data_dir=str(tmp_path), daily_ceiling=2)
    for _ in range(6):
        assert pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                                daily_ceiling=2, dedup_key="A") is False
    if datetime.now(timezone.utc).date() != day:
        pytest.skip("прогон пересёк полночь UTC: счёт суток сменился посреди теста")
    q = _queued(tmp_path)
    assert len(q) == 1 and q[0]["fingerprint"] == "A" and q[0]["reason"] == "ceiling_exceeded"
    assert pp._load_state(pp._tg_dir(tmp_path))["ceiling"]["date"] == day.isoformat()


def test_timestamped_and_untimestamped_calls_of_one_day_share_the_mark(tmp_path, sent):
    # часть вызовов с временем, часть без: отметка «уже в сводке» одна на сутки
    real = datetime.now(timezone.utc)
    noon = real.replace(hour=12, minute=0, second=0, microsecond=0)
    for i in range(2):
        pp.push_critical("pilot_request", "INFO", f"lead {i}", "b", data_dir=str(tmp_path),
                         daily_ceiling=2, now=noon)
    for with_now in (True, False, True, False):
        kw = {"now": noon} if with_now else {}
        pp.push_critical("system_critical", "CRITICAL", "t", "b", data_dir=str(tmp_path),
                         daily_ceiling=2, dedup_key="A", **kw)
    if datetime.now(timezone.utc).date() != real.date():
        pytest.skip("прогон пересёк полночь UTC")
    assert len(_queued(tmp_path)) == 1
