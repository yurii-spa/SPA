"""Устаревший источник не создаёт нового наблюдения и не закрывает проблему.

Источник: SPA-PROBLEM-FRESHNESS-22 (FRESH.md): реестр проблем не сравнивал время
файла источника с текущим — старый, но читаемый файл считался измерением и
отмечал запись «наблюдалась сейчас» временем прогона реестра.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from spa_core.monitoring import problem_store as ps

T0 = datetime(2026, 12, 30, 18, 0, 0, tzinfo=timezone.utc)
KEY = ps.problem_key("system_health", "domains_degraded")


def _sh(generated_at, status="WARNING") -> dict:
    doc = {"schema_version": 1, "overall_status": status,
           "domains": {"d1_data": {"status": status}}, "checks": []}
    if generated_at is not ...:
        doc["generated_at"] = generated_at
    return doc


def _iso(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def _put(d: Path, doc: dict, name="system_health.json") -> None:
    (d / name).write_text(json.dumps(doc), encoding="utf-8")


def _run(d: Path, now: datetime) -> dict:
    rep = ps.run_once(d, now=now, create_cards=False)
    assert "error" not in rep
    return rep


def _entry(d: Path) -> dict:
    return ps.load_store(d)["problems"][KEY]


def test_stale_source_is_not_measured_and_adds_no_observation(tmp_path):
    _put(tmp_path, _sh(_iso(T0)))
    _run(tmp_path, T0 + timedelta(hours=1))
    _run(tmp_path, T0 + timedelta(hours=2))
    before = dict(_entry(tmp_path))
    assert before["occurrences"] == 2 and before["status"] == ps.STATUS_OPEN
    # производитель остановился: тот же файл через 27, 28 и 50 часов (срок 26 ч)
    for h in (27, 28, 50):
        rep = _run(tmp_path, T0 + timedelta(hours=h))
        src = rep["sources"]["system_health"]
        assert src["status"] == "not_measured" and src["freshness"] == "stale"
        assert "устарел" in src["reason"] and src["max_age_hours"] == 26.0
    after = _entry(tmp_path)
    assert after["occurrences"] == 2                       # ложных наблюдений нет
    assert after["last_seen"] == before["last_seen"]       # «видели сейчас» не подделано
    assert after["recent_observations"] == before["recent_observations"]
    assert after["status"] == ps.STATUS_OPEN and after["last_check"] == "not_measured"


def test_stale_clean_source_does_not_close_the_problem(tmp_path):
    _put(tmp_path, _sh(_iso(T0)))
    _run(tmp_path, T0 + timedelta(minutes=5))
    _run(tmp_path, T0 + timedelta(minutes=10))
    ps.record_rca(tmp_path, agent="system_health", cause_code="domains_degraded",
                  cause="причина", now=T0 + timedelta(minutes=11))
    # файл «всё чисто», но собран давно: чистые прогоны по нему не засчитываются
    _put(tmp_path, _sh(_iso(T0 - timedelta(hours=40)), status="OK"))
    for m in (20, 30, 40, 50):
        _run(tmp_path, T0 + timedelta(minutes=m))
    e = _entry(tmp_path)
    assert e["status"] == ps.STATUS_OPEN and e["consecutive_absences"] == 0
    # свежий чистый файл — закрытие идёт обычным порядком
    for m in (60, 70):
        _put(tmp_path, _sh(_iso(T0 + timedelta(minutes=m)), status="OK"))
        _run(tmp_path, T0 + timedelta(minutes=m + 1))
    assert _entry(tmp_path)["status"] == ps.STATUS_CLOSED


def test_stale_source_does_not_open_a_new_problem(tmp_path):
    _put(tmp_path, _sh(_iso(T0 - timedelta(hours=30))))
    for h in (0, 1, 2):
        _run(tmp_path, T0 + timedelta(hours=h))
    assert KEY not in ps.load_store(tmp_path)["problems"]


def test_fresh_source_behaves_as_before(tmp_path):
    for i in range(3):
        now = T0 + timedelta(hours=12 * i)
        _put(tmp_path, _sh(_iso(now - timedelta(minutes=1))))
        rep = _run(tmp_path, now)
        assert rep["sources"]["system_health"]["status"] == "measured"
        assert rep["sources"]["system_health"]["freshness"] == "fresh"
    e = _entry(tmp_path)
    assert e["occurrences"] == 3 and e["distinct_measurements"] == 3
    assert e["status"] == ps.STATUS_OPEN and e["last_seen"] == (T0 + timedelta(hours=24)).isoformat()


@pytest.mark.parametrize("stamp, why", [
    (..., "нет отметки времени"),
    (None, "нет отметки времени"),
    ("", "нет отметки времени"),
    ("вчера утром", "не читается"),
    (12345, "не читается"),
])
def test_missing_or_unreadable_timestamp_is_unknown_not_stale(tmp_path, stamp, why):
    _put(tmp_path, _sh(stamp))
    for h in (0, 100):                                     # возраст не доказать — как прежде
        rep = _run(tmp_path, T0 + timedelta(hours=h))
        src = rep["sources"]["system_health"]
        assert src["status"] == "measured" and src["freshness"] == "unknown"
        assert why in src["freshness_reason"] and src["source_ts"] is None
    e = _entry(tmp_path)
    assert e["occurrences"] == 2 and "distinct_measurements" not in e


def test_age_boundary_is_inclusive(tmp_path):
    _put(tmp_path, _sh(_iso(T0)))
    rep = _run(tmp_path, T0 + timedelta(hours=26))
    assert rep["sources"]["system_health"]["freshness"] == "fresh"
    rep = _run(tmp_path, T0 + timedelta(hours=26, seconds=1))
    assert rep["sources"]["system_health"]["freshness"] == "stale"


def test_timestamp_from_the_future_is_fresh(tmp_path):
    _put(tmp_path, _sh(_iso(T0 + timedelta(minutes=23))))
    rep = _run(tmp_path, T0)
    src = rep["sources"]["system_health"]
    assert src["freshness"] == "fresh" and src["age_hours"] < 0


def test_timestamp_without_zone_is_read_as_utc(tmp_path):
    _put(tmp_path, _sh("2026-12-30T17:00:00"))
    assert _run(tmp_path, T0)["sources"]["system_health"]["age_hours"] == 1.0


def test_same_file_read_many_times_is_one_measurement(tmp_path):
    # пример из отчёта: файл 07:00, реестр идёт каждый час до 18:26 — двенадцать прогонов
    made = datetime(2026, 12, 30, 7, 0, 5, tzinfo=timezone.utc)
    _put(tmp_path, _sh(_iso(made), status="CRITICAL"))
    for i in range(12):
        _run(tmp_path, made + timedelta(minutes=13, hours=i))
    e = _entry(tmp_path)
    assert e["occurrences"] == 12                          # правило повторяемости не менялось
    assert e["distinct_measurements"] == 1 and e["last_source_ts"] == made.isoformat()


def test_stale_source_does_not_touch_records_of_other_sources(tmp_path):
    now = T0
    _put(tmp_path, _sh(_iso(now - timedelta(hours=30))))
    ah = {"timestamp": _iso(now - timedelta(minutes=5)), "overall_status": "CRITICAL",
          "system_issues": [],
          "agents": [{"label": "com.spa.x", "status": "CRITICAL", "pid": 0, "last_exit": 1,
                      "log_age_min": 0.0, "category": "daily", "loaded": True,
                      "issue": "last_exit=1"}]}
    _put(tmp_path, ah, "agent_health.json")
    rep = _run(tmp_path, now)
    assert rep["sources"]["system_health"]["status"] == "not_measured"
    assert rep["sources"]["agent_health"]["status"] == "measured"
    probs = ps.load_store(tmp_path)["problems"]
    assert any(k.startswith("com.spa.x|") for k in probs) and KEY not in probs


def test_each_source_uses_its_own_field_and_manifest_term():
    manifest = Path(ps.__file__).resolve().parents[2] / "architecture" / "manifest.json"
    doc = json.loads(manifest.read_text(encoding="utf-8"))
    slo: dict[str, set] = {}
    for agent in doc.get("agents", []):
        for prod in agent.get("produces") or []:
            if isinstance(prod, dict) and prod.get("artifact") and prod.get("slo_hours") is not None:
                slo.setdefault(Path(prod["artifact"]).name, set()).add(float(prod["slo_hours"]))
    assert set(ps.SOURCE_TS_FIELD) == set(ps.ARTIFACT_BY_SOURCE) == set(ps.SOURCE_MAX_AGE_HOURS)
    for source, fname in ps.ARTIFACT_BY_SOURCE.items():
        assert slo[fname] == {ps.SOURCE_MAX_AGE_HOURS[source]}, (source, slo[fname])


@pytest.mark.parametrize("made", [
    datetime(2026, 12, 30, 23, 30, tzinfo=timezone.utc),       # обычная полночь
    datetime(2026, 12, 31, 23, 30, tzinfo=timezone.utc),       # смена года
    datetime(2028, 2, 28, 23, 30, tzinfo=timezone.utc),        # перед 29 февраля
])
def test_midnight_between_file_and_run_does_not_make_it_stale(tmp_path, made):
    # возраст считается в часах, а не по календарной дате: файл «вчерашний», но ему час
    _put(tmp_path, _sh(_iso(made)))
    rep = _run(tmp_path, made + timedelta(hours=1))
    src = rep["sources"]["system_health"]
    assert src["status"] == "measured" and src["freshness"] == "fresh" and src["age_hours"] == 1.0
    assert _entry(tmp_path)["occurrences"] == 1


def test_term_of_26_hours_across_two_midnights(tmp_path):
    made = datetime(2026, 12, 29, 23, 0, tzinfo=timezone.utc)
    _put(tmp_path, _sh(_iso(made)))
    # 31.12 00:30 — позавчерашняя дата, но 25,5 ч: свежий; 01:00:01 — 26 ч и секунда: устарел
    assert _run(tmp_path, datetime(2026, 12, 31, 0, 30, tzinfo=timezone.utc))["sources"]["system_health"]["freshness"] == "fresh"
    rep = _run(tmp_path, datetime(2026, 12, 31, 1, 0, 1, tzinfo=timezone.utc))
    assert rep["sources"]["system_health"]["status"] == "not_measured"
    assert rep["sources"]["system_health"]["freshness"] == "stale"


def test_same_calendar_day_does_not_make_a_short_term_source_fresh(tmp_path):
    # срок agent_health — 3 ч: файл и прогон в одних сутках, но файлу 3 ч и секунда
    made = datetime(2026, 12, 30, 9, 0, tzinfo=timezone.utc)
    ah = {"timestamp": _iso(made), "overall_status": "CRITICAL", "system_issues": [],
          "agents": [{"label": "com.spa.x", "status": "CRITICAL", "pid": 0, "last_exit": 1,
                      "log_age_min": 0.0, "category": "daily", "loaded": True,
                      "issue": "last_exit=1"}]}
    _put(tmp_path, ah, "agent_health.json")
    rep = ps.run_once(tmp_path, now=made + timedelta(hours=3), create_cards=False)
    assert rep["sources"]["agent_health"]["freshness"] == "fresh"
    rep = ps.run_once(tmp_path, now=made + timedelta(hours=3, seconds=1), create_cards=False)
    assert rep["sources"]["agent_health"]["status"] == "not_measured"
    assert rep["sources"]["agent_health"]["freshness"] == "stale"


def test_short_term_source_across_midnight(tmp_path):
    made = datetime(2026, 12, 30, 22, 0, tzinfo=timezone.utc)
    ah = {"timestamp": _iso(made), "overall_status": "OK", "system_issues": [], "agents": []}
    _put(tmp_path, ah, "agent_health.json")
    ok = ps.run_once(tmp_path, now=datetime(2026, 12, 31, 0, 59, tzinfo=timezone.utc), create_cards=False)
    late = ps.run_once(tmp_path, now=datetime(2026, 12, 31, 1, 0, 1, tzinfo=timezone.utc), create_cards=False)
    assert ok["sources"]["agent_health"]["freshness"] == "fresh"
    assert late["sources"]["agent_health"]["freshness"] == "stale"
