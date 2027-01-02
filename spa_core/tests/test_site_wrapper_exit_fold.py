# LLM_FORBIDDEN
"""Реестр проблем: код 1 обёртки сторожа сайта — эхо его же находок, а не вторая проблема.

Замер 28.12: запись `com.spa.site_freshness|exit_nonzero:1` набрала 1640 наблюдений рядом с
содержательной записью сайта и по построению не могла закрыться раньше неё. Свёртка
fail-CLOSED: запись убирается ТОЛЬКО когда код 1 полностью объяснён свежим отчётом без
недоставок; каждая сцена ниже, где это не так, — положительный контроль «сбой не молчит».
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from spa_core.monitoring import problem_store as ps

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
WRAPPER = "com.spa.site_freshness|exit_nonzero:1"
SHELF = {"code": "SHELF_OVERDUE", "severity": "WARNING", "detail": "витрина просрочена"}


def _iso(minutes_ago: float) -> str:
    return (NOW - timedelta(minutes=minutes_ago)).isoformat()


def _agent(label: str, exit_code: int, log_age=20.0) -> dict:
    return {"label": label, "status": "WARNING" if exit_code else "OK", "pid": 0,
            "last_exit": exit_code, "log_age_min": log_age, "category": "scheduled",
            "loaded": True, "issue": f"last_exit={exit_code}" if exit_code else ""}


def _keys(tmp_path, agents: list, site) -> list:
    (tmp_path / "agent_health.json").write_text(json.dumps({"agents": agents}), encoding="utf-8")
    (tmp_path / "system_health.json").write_text(json.dumps({"domains": {}}), encoding="utf-8")
    (tmp_path / "self_heal_status.json").write_text(json.dumps({}), encoding="utf-8")
    if site is not None:
        text = site if isinstance(site, str) else json.dumps(site, ensure_ascii=False)
        (tmp_path / "site_freshness_report.json").write_text(text, encoding="utf-8")
    conditions, _ = ps.collect(tmp_path, now=NOW)
    return sorted(f"{c['agent']}|{c['cause_code']}" for c in conditions)


SITE_AGENT = _agent(ps.SITE_WRAPPER_LABEL, 1)


def test_the_echo_is_folded_and_the_real_finding_stays(tmp_path):
    keys = _keys(tmp_path, [SITE_AGENT, _agent("com.spa.rules_watchdog", 1, 3.0)],
                 {"ts": _iso(10), "ok": False, "fails": [SHELF]})
    assert keys == ["com.spa.rules_watchdog|exit_nonzero:1", "site_freshness|SHELF_OVERDUE"]


def test_fully_confirmed_delivery_still_folds(tmp_path):
    site = {"ts": _iso(10), "ok": False, "fails": [SHELF],
            "delivery": [{"what": "алерт", "delivered": True}]}
    assert _keys(tmp_path, [SITE_AGENT], site) == ["site_freshness|SHELF_OVERDUE"]


@pytest.mark.parametrize("site", [
    # недоставка: код 1 может быть ИМЕННО о ней
    {"ts": _iso(10), "ok": False, "fails": [SHELF], "delivery": [{"what": "x", "delivered": False}]},
    # отчёт ok, а код 1 всё равно есть — находками он не объяснён
    {"ts": _iso(10), "ok": True, "fails": [], "delivery": [{"what": "x", "delivered": False}]},
    {"ts": _iso(10), "ok": True, "fails": []},
    # упавший сторож оставляет на диске СТАРЫЙ отчёт
    {"ts": _iso(1200), "ok": False, "fails": [SHELF]},
    # отчёт из будущего и отчёт без отметки времени — не измерено
    {"ts": _iso(-90), "ok": False, "fails": [SHELF]},
    {"ok": False, "fails": [SHELF]},
    # не `ok`, но ни одной содержательной находки
    {"ts": _iso(10), "ok": False, "fails": []},
    # форма доставки не список
    {"ts": _iso(10), "ok": False, "fails": [SHELF], "delivery": "да"},
    None,           # отчёта нет
    "не JSON",      # отчёт не читается
])
def test_an_unexplained_exit_is_never_silenced(tmp_path, site):
    assert WRAPPER in _keys(tmp_path, [SITE_AGENT], site)


@pytest.mark.parametrize("log_age", [None, True, "20"])
def test_unmeasured_agent_activity_keeps_the_wrapper(tmp_path, log_age):
    agent = dict(SITE_AGENT, log_age_min=log_age)
    assert WRAPPER in _keys(tmp_path, [agent], {"ts": _iso(10), "ok": False, "fails": [SHELF]})


def test_other_exit_codes_and_other_agents_are_untouched(tmp_path):
    agents = [_agent(ps.SITE_WRAPPER_LABEL, 2), _agent("com.spa.daily_cycle", 6, 40.0),
              _agent("com.spa.rules_watchdog", 1, 3.0)]
    keys = _keys(tmp_path, agents, {"ts": _iso(10), "ok": False, "fails": [SHELF]})
    assert keys == ["com.spa.daily_cycle|exit_nonzero:6", "com.spa.rules_watchdog|exit_nonzero:1",
                    "com.spa.site_freshness|exit_nonzero:2", "site_freshness|SHELF_OVERDUE"]
