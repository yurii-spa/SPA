"""Утренняя проверка «цикл сегодня отработал» различает старт и настоящий пропуск.

Источник: SPA-HEALTH-HOUR-22 (HOUR.md): дневной цикл и утренний отчёт стоят в
манифесте на одном времени (calendar:08:00), отчёт снимается за секунды и до
правки каждое утро давал WARNING «cycle did not run today».
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from spa_core.monitoring import system_health_monitor as shm

D = "d3_strategy_quality"


def _mon(tmp_path, schedule="calendar:08:00", manifest=True):
    if manifest:
        (tmp_path / "architecture").mkdir(exist_ok=True)
        body = schedule if isinstance(schedule, str) and schedule.startswith("{") else json.dumps(
            {"agents": [{"label": "com.spa.other", "schedule": "calendar:03:00"},
                        {"label": "com.spa.daily_cycle", "schedule": schedule}]})
        (tmp_path / "architecture" / "manifest.json").write_text(body, encoding="utf-8")
    return shm.SystemHealthMonitor(data_dir=tmp_path / "data", project_root=tmp_path)


def _check(monkeypatch, mon, now: datetime, last_bar: str | None):
    monkeypatch.setattr(shm, "_local_now", lambda: now)
    daily = [] if last_bar is None else [{"date": "2026-12-01"}, {"date": last_bar}]
    return mon._check_cycle_ran_today(daily, D)


NOW = datetime(2026, 12, 30, 8, 0, 5)          # утренний отчёт: через 5 секунд после старта цикла
YDAY, TODAY, TWO_AGO = "2026-12-29", "2026-12-30", "2026-12-28"


def test_morning_report_at_cycle_start_is_not_a_warning(tmp_path, monkeypatch):
    r = _check(monkeypatch, _mon(tmp_path), NOW, YDAY)
    assert r.status == shm.INFO and r.evidence["phase"] == "starting"
    assert r.evidence["cycle_start"] == "08:00" and r.evidence["cycle_start_source"] == "manifest"
    assert r.evidence["deadline_local"] == "2026-12-30T09:00" and "did not run" not in r.title


@pytest.mark.parametrize("hh, mm, ss, status, phase", [
    (0, 0, 30, shm.INFO, "before_start"),      # сразу после полуночи: вчерашний цикл был
    (3, 38, 0, shm.INFO, "before_start"),      # внеплановый ночной прогон отчёта
    (7, 59, 59, shm.INFO, "before_start"),
    (8, 0, 0, shm.INFO, "starting"),
    (8, 59, 59, shm.INFO, "starting"),
    (9, 0, 0, shm.WARNING, "missed"),          # срок вышел — настоящий пропуск
    (20, 0, 5, shm.WARNING, "missed"),         # вечерний отчёт
    (23, 59, 59, shm.WARNING, "missed"),
])
def test_boundaries_of_the_start_window(tmp_path, monkeypatch, hh, mm, ss, status, phase):
    r = _check(monkeypatch, _mon(tmp_path), datetime(2026, 12, 30, hh, mm, ss), YDAY)
    assert (r.status, r.evidence["phase"]) == (status, phase)
    if status == shm.WARNING:
        assert r.title == f"cycle did not run today (last {YDAY})"   # текст тревоги прежний


@pytest.mark.parametrize("now", [NOW, datetime(2026, 12, 30, 0, 0, 30), datetime(2026, 12, 30, 20, 0)])
def test_missed_yesterday_is_critical_even_inside_the_start_window(tmp_path, monkeypatch, now):
    r = _check(monkeypatch, _mon(tmp_path), now, TWO_AGO)
    assert r.status == shm.CRITICAL and r.value == 2 and "stale 2d" in r.title


def test_bar_for_today_is_ok_at_any_hour(tmp_path, monkeypatch):
    for now in (NOW, datetime(2026, 12, 30, 20, 0)):
        assert _check(monkeypatch, _mon(tmp_path), now, TODAY).status == shm.OK


def test_no_bars_and_unreadable_date_keep_their_verdicts(tmp_path, monkeypatch):
    mon = _mon(tmp_path)
    assert _check(monkeypatch, mon, NOW, None).status == shm.CRITICAL
    assert _check(monkeypatch, mon, NOW, "не дата").status == shm.WARNING
    monkeypatch.setattr(shm, "_local_now", lambda: NOW)
    assert mon._check_cycle_ran_today([{"amount": 1}], D).status == shm.WARNING   # даты в баре нет


def test_day_rollover_right_after_a_missed_day(tmp_path, monkeypatch):
    mon = _mon(tmp_path)
    late = datetime(2026, 12, 30, 23, 59, 59)
    assert _check(monkeypatch, mon, late, YDAY).status == shm.WARNING             # 30-го цикла не было
    # через секунду наступило 31-е: последний бар — за 29-е, пропущен целый день
    assert _check(monkeypatch, mon, late + timedelta(seconds=1), YDAY).status == shm.CRITICAL


def test_start_hour_follows_the_manifest(tmp_path, monkeypatch):
    mon = _mon(tmp_path, schedule="calendar:06:30")
    assert _check(monkeypatch, mon, datetime(2026, 12, 30, 7, 29, 59), YDAY).status == shm.INFO
    r = _check(monkeypatch, mon, datetime(2026, 12, 30, 7, 30, 0), YDAY)
    assert r.status == shm.WARNING and r.evidence["cycle_start"] == "06:30"


@pytest.mark.parametrize("schedule, manifest", [
    ("interval:3600s", True), ("calendar:25:00", True), ("{не json", True), ("", False),
])
def test_unreadable_manifest_falls_back_to_the_default_hour(tmp_path, monkeypatch, schedule, manifest):
    mon = _mon(tmp_path, schedule=schedule, manifest=manifest)
    r = _check(monkeypatch, mon, NOW, YDAY)
    assert r.status == shm.INFO and r.evidence["cycle_start"] == "08:00"
    assert r.evidence["cycle_start_source"].startswith("default")
    assert _check(monkeypatch, mon, datetime(2026, 12, 30, 9, 0), YDAY).status == shm.WARNING


def test_repo_manifest_still_names_the_cycle_hour():
    mon = shm.SystemHealthMonitor()
    hh, mm, src = mon._cycle_start()
    assert src == "manifest" and (hh, mm) == (8, 0)
