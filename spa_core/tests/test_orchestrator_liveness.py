"""A5: живость оркестратора по журналу исходов. У каждого правила — обратная сторона."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from spa_core.monitoring import orchestrator_liveness as ol
from spa_core.monitoring.agent_health_monitor import OK, WARNING, check_system

NOW = datetime(2026, 12, 27, 12, 0, 0, tzinfo=timezone.utc)


def _rec(minutes_ago: float, cause: str, label: str = "orchestrator", dur: float = 3.0) -> dict:
    started = NOW - timedelta(minutes=minutes_ago)
    return {
        "cause": cause,
        "label": label,
        "rc": 0 if cause == "ok" else 1,
        "run_id": f"{label}-{minutes_ago}",
        "started_at": started.isoformat(),
        "ended_at": (started + timedelta(seconds=dur)).isoformat(),
    }


def _write(tmp_path: Path, records) -> Path:
    path = tmp_path / ol.LEDGER_FILENAME
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return path


# ── правила вердикта ────────────────────────────────────────────────────────

def test_two_auth_failures_in_a_row_are_auth_expired():
    res = ol.evaluate([_rec(200, "ok"), _rec(70, "auth_expired"), _rec(10, "auth_expired")], NOW)
    assert res["verdict"] == ol.VERDICT_AUTH_EXPIRED
    assert res["streak_len"] == 2
    assert res["streak_cause"] == "auth_expired"
    assert res["owner_action"] == ol.OWNER_ACTION_AUTH
    assert ol.exit_code(res) == 1


def test_single_auth_failure_is_bounce_not_event():
    res = ol.evaluate([_rec(70, "ok"), _rec(10, "auth_expired")], NOW)
    assert res["verdict"] == ol.VERDICT_OK
    assert "owner_action" not in res
    assert ol.exit_code(res) == 0


def test_auth_streak_broken_by_ok_is_not_auth_expired():
    res = ol.evaluate(
        [_rec(190, "auth_expired"), _rec(130, "auth_expired"), _rec(10, "ok")], NOW)
    assert res["verdict"] == ol.VERDICT_OK
    assert res["streak_cause"] == "ok"
    assert res["streak_len"] == 1


def test_last_start_three_hours_ago_is_no_runs():
    res = ol.evaluate([_rec(240, "ok"), _rec(180, "ok")], NOW)
    assert res["verdict"] == ol.VERDICT_NO_RUNS
    assert res["minutes_since_start"] == 180.0
    assert ol.exit_code(res) == 1


def test_last_start_within_threshold_is_ok():
    res = ol.evaluate([_rec(149, "ok")], NOW)
    assert res["verdict"] == ol.VERDICT_OK


def test_threshold_is_an_argument():
    recs = [_rec(100, "ok")]
    assert ol.evaluate(recs, NOW)["verdict"] == ol.VERDICT_OK
    assert ol.evaluate(recs, NOW, no_runs_minutes=90)["verdict"] == ol.VERDICT_NO_RUNS


def test_auth_expired_is_named_before_no_runs():
    res = ol.evaluate([_rec(400, "auth_expired"), _rec(300, "auth_expired")], NOW)
    assert res["verdict"] == ol.VERDICT_AUTH_EXPIRED


def test_generic_error_streak_is_not_called_auth():
    res = ol.evaluate([_rec(70, "error"), _rec(10, "error")], NOW)
    assert res["verdict"] == ol.VERDICT_OK
    assert res["streak_cause"] == "error"
    assert res["streak_len"] == 2


def test_hours_since_ok_counts_from_end_of_last_ok_run():
    res = ol.evaluate([_rec(120, "ok", dur=600), _rec(10, "auth_expired")], NOW)
    assert res["hours_since_ok"] == round((120 * 60 - 600) / 3600.0, 2)


# ── «не измерено» не равно «в порядке» ──────────────────────────────────────

def test_missing_ledger_is_not_measured(tmp_path):
    res = ol.check(tmp_path, NOW)
    assert res["verdict"] == ol.VERDICT_NOT_MEASURED
    assert ol.exit_code(res) == 2


def test_empty_ledger_is_not_measured(tmp_path):
    _write(tmp_path, [])
    assert ol.check(tmp_path, NOW)["verdict"] == ol.VERDICT_NOT_MEASURED


def test_ledger_without_orchestrator_records_is_not_measured(tmp_path):
    _write(tmp_path, [_rec(10, "ok", label="novel_edge_rnd")])
    assert ol.check(tmp_path, NOW)["verdict"] == ol.VERDICT_NOT_MEASURED


def test_other_labels_do_not_mask_orchestrator(tmp_path):
    _write(tmp_path, [_rec(70, "auth_expired"), _rec(20, "auth_expired"),
                      _rec(5, "ok", label="novel_edge_rnd")])
    assert ol.check(tmp_path, NOW)["verdict"] == ol.VERDICT_AUTH_EXPIRED


def test_broken_line_does_not_blind_the_device(tmp_path):
    path = _write(tmp_path, [_rec(70, "auth_expired"), _rec(20, "auth_expired")])
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"cause": "ok", "label": "orch')
    assert ol.check(tmp_path, NOW)["verdict"] == ol.VERDICT_AUTH_EXPIRED


def test_record_without_start_time_is_not_counted():
    bad = _rec(5, "ok")
    bad["started_at"] = "не время"
    res = ol.evaluate([_rec(70, "auth_expired"), _rec(20, "auth_expired"), bad], NOW)
    assert res["verdict"] == ol.VERDICT_AUTH_EXPIRED


# ── повторяемость и отсутствие побочных действий ────────────────────────────

def test_same_data_gives_same_result_except_measurement_time(tmp_path):
    _write(tmp_path, [_rec(70, "auth_expired"), _rec(20, "auth_expired")])
    a = ol.check(tmp_path, NOW)
    b = ol.check(tmp_path, NOW)
    assert a == b


def test_check_writes_nothing(tmp_path):
    _write(tmp_path, [_rec(70, "auth_expired"), _rec(20, "auth_expired")])
    before = sorted(p.name for p in tmp_path.iterdir())
    ol.check(tmp_path, NOW)
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_issue_line_only_for_warnings():
    assert ol.issue_line({"verdict": ol.VERDICT_OK}) is None
    assert ol.issue_line({"verdict": ol.VERDICT_NOT_MEASURED}) is None
    auth = ol.evaluate([_rec(70, "auth_expired"), _rec(10, "auth_expired")], NOW)
    assert "вход истёк" in ol.issue_line(auth)
    gap = ol.evaluate([_rec(200, "ok")], NOW)
    assert "запусков нет" in ol.issue_line(gap)


# ── проводка в пульс ────────────────────────────────────────────────────────

def _system(tmp_path):
    return check_system(tmp_path, NOW, autopush_log=str(tmp_path / "нет.log"),
                        code_freshness=lambda: {}, pid_alive=lambda _pid: False)


def test_pulse_reports_auth_expired_with_reason(tmp_path):
    _write(tmp_path, [_rec(70, "auth_expired"), _rec(20, "auth_expired")])
    checks, status, issues = _system(tmp_path)
    assert checks["orchestrator_liveness"] == ol.VERDICT_AUTH_EXPIRED
    assert checks["orchestrator_streak_len"] == 2
    assert any("вход истёк" in line for line in issues)
    assert status != OK


def test_pulse_is_silent_about_healthy_orchestrator(tmp_path):
    _write(tmp_path, [_rec(20, "ok")])
    base_checks, base_status, base_issues = _system(tmp_path)
    assert base_checks["orchestrator_liveness"] == ol.VERDICT_OK
    assert not any("оркестратор" in line for line in base_issues)


def test_pulse_without_ledger_says_not_measured_and_adds_no_issue(tmp_path):
    checks, _status, issues = _system(tmp_path)
    assert checks["orchestrator_liveness"] == ol.VERDICT_NOT_MEASURED
    assert not any("оркестратор" in line for line in issues)


def test_pulse_survives_a_broken_device(tmp_path, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("прибор сломан")
    monkeypatch.setattr(ol, "check", boom)
    checks, _status, issues = _system(tmp_path)
    assert checks["orchestrator_liveness"] == ol.VERDICT_NOT_MEASURED
    assert not any("оркестратор" in line for line in issues)


def test_orchestrator_warning_does_not_lower_a_worse_status(tmp_path):
    _write(tmp_path, [_rec(70, "auth_expired"), _rec(20, "auth_expired")])
    (tmp_path / "kill_switch_active.json").write_text('{"reason": "тест"}', encoding="utf-8")
    _checks, status, _issues = _system(tmp_path)
    assert status == "CRITICAL"
    assert WARNING != status
