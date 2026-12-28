# LLM_FORBIDDEN
"""Код 1 сторожа правил — ВЕРДИКТ «правило нарушено» (`rules_watchdog.run_watchdog`), а не сбой агента.

Замер 28.12: 463 наблюдения голого `last_exit=1`, ни одного названного правила. Сигнал НЕ глушится:
статус WARNING и ключ реестра `exit_nonzero:1` прежние, добавлены только имена нарушенных правил.
Отчёт не измерен ⇒ прежняя голая строка (fail-CLOSED).
"""
from __future__ import annotations

import json
from datetime import timedelta

import pytest

from spa_core.monitoring import agent_health_monitor as ahm
from spa_core.monitoring import problem_store as ps
from spa_core.tests.test_cycle_exit_taxonomy import NOW, _fresh_log, _lc

LABEL = ahm.RULES_WATCHDOG_LABEL


def _plist(tmp_path):
    return {"StartInterval": 300, "StandardOutPath": str(_fresh_log(tmp_path, "rw.log"))}


def _report(minutes_ago: float, overall: str, checks) -> dict:
    return {"checked_at": (NOW - timedelta(minutes=minutes_ago)).isoformat(), "overall": overall,
            "checks": [{"check": n, "status": s, "message": "", "detail": {}} for n, s in checks]}


def _data(tmp_path, history):
    d = tmp_path / "data"
    d.mkdir()
    if history is not None:
        text = history if isinstance(history, str) else json.dumps(history, ensure_ascii=False)
        (d / ahm.RULES_WATCHDOG_REPORT).write_text(text, encoding="utf-8")
    return d


def _check(tmp_path, history, exit_code=1, label=LABEL):
    return ahm.check_agent(label, _plist(tmp_path), True, _lc(label, pid=0, exit_code=exit_code), NOW,
                           data_dir=_data(tmp_path, history))


BREACH = [_report(60, "OK", []),
          _report(3, "CRITICAL", [("position_limits", "OK"), ("circuit_breaker", "CRITICAL")])]


def test_breach_is_named_and_the_signal_stays_under_the_same_key(tmp_path):
    h = _check(tmp_path, BREACH)
    assert h.status == ahm.WARNING                                  # сигнал не скрыт
    assert "нарушено: circuit_breaker" in h.issue and "не сбой агента" in h.issue
    assert ps.cause_from_agent_issue(h.issue) == "exit_nonzero:1"   # запись и карточка не раздваиваются


def test_every_breached_rule_is_named_and_warnings_are_not(tmp_path):
    history = [_report(3, "CRITICAL", [("t1_concentration", "CRITICAL"), ("circuit_breaker", "CRITICAL"),
                                       ("apy_coherence", "WARNING")])]
    assert ahm.rules_breach_words(_data(tmp_path, history), NOW) == "нарушено: circuit_breaker, t1_concentration"


@pytest.mark.parametrize("history", [
    None,                                                               # отчёта нет
    "не JSON",                                                          # не читается
    [],                                                                 # пустая история
    [_report(3, "OK", [("circuit_breaker", "OK")])],                    # вердикт не CRITICAL
    [_report(120, "CRITICAL", [("circuit_breaker", "CRITICAL")])],      # старше 30 минут
    [_report(-90, "CRITICAL", [("circuit_breaker", "CRITICAL")])],      # из будущего
    [_report(3, "CRITICAL", [("circuit_breaker", "WARNING")])],         # правило не названо
    [{"overall": "CRITICAL", "checked_at": "вчера", "checks": []}],     # время не разбирается
])
def test_unmeasured_report_falls_back_to_the_bare_exit(tmp_path, history):
    h = _check(tmp_path, history)
    assert h.status == ahm.WARNING and "last_exit=1" in h.issue
    assert "вердикт сторожа правил" not in h.issue
    assert ps.cause_from_agent_issue(h.issue) == "exit_nonzero:1"


def test_no_data_dir_is_unmeasured():
    assert ahm.rules_breach_words(None, NOW) is None


def test_other_exit_codes_stay_a_failure(tmp_path):
    h = _check(tmp_path, BREACH, exit_code=2)
    assert h.status == ahm.WARNING and "last_exit=2" in h.issue and "вердикт" not in h.issue
    assert ps.cause_from_agent_issue(h.issue) == "exit_nonzero:2"


def test_exit_zero_is_ok(tmp_path):
    h = _check(tmp_path, BREACH, exit_code=0)
    assert h.status == ahm.OK and h.issue == ""


def test_the_meaning_applies_only_to_rules_watchdog(tmp_path):
    h = _check(tmp_path, BREACH, label="com.spa.some_other_agent")
    assert h.status == ahm.WARNING and "last_exit=1" in h.issue and "вердикт" not in h.issue


def test_the_literal_label_in_the_consumer_equals_the_constant():
    import inspect
    assert 'label == "com.spa.rules_watchdog"' in inspect.getsource(ahm.check_agent)
    assert ahm.RULES_WATCHDOG_LABEL == "com.spa.rules_watchdog"
