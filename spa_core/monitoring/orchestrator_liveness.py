"""Жив ли оркестратор — по журналу исходов, а не по коду последнего запуска.

Замер (A5, декабрь 2026): 124 прогона подряд с причиной ``auth_expired``,
22.12 04:41 → 27.12 11:09 UTC. Пульс видел «exit 1» без причины: поле ``cause``
журнала ``data/claude_runs.jsonl`` вне обёртки не читал никто. Пропущенный запуск
(сон машины, launchd не доставил) не оставляет записи вовсе и событием не был.

Прибор отвечает на два вопроса и только на них:

* текущая серия одинаковых исходов — это истёкший вход?
* давно ли был последний запуск любого исхода?

**Чего прибор НЕ делает.** Не шлёт сообщений, не заводит карточек, не трогает
вход, не перезапускает агента, не читает временные журналы. Читает один файл
и не пишет ни одного: вердикт сохраняет пульс в своём отчёте, рядом с
остальными системными проверками.

**«Не измерено» не равно «в порядке».** Журнала нет, он пуст или записей
оркестратора в нём нет — вердикт ``NOT_MEASURED``, а не ``OK``.

Время — ВХОД: ``now`` передаётся вызывающим, модуль часы не читает.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

__all__ = [
    "LEDGER_FILENAME",
    "ORCHESTRATOR_LABEL",
    "VERDICT_OK",
    "VERDICT_AUTH_EXPIRED",
    "VERDICT_NO_RUNS",
    "VERDICT_NOT_MEASURED",
    "AUTH_STREAK_MIN",
    "NO_RUNS_MINUTES",
    "read_ledger",
    "evaluate",
    "check",
    "issue_line",
    "exit_code",
]

LEDGER_FILENAME = "claude_runs.jsonl"
ORCHESTRATOR_LABEL = "orchestrator"

VERDICT_OK = "OK"
VERDICT_AUTH_EXPIRED = "AUTH_EXPIRED"
VERDICT_NO_RUNS = "NO_RUNS"
VERDICT_NOT_MEASURED = "NOT_MEASURED"

CAUSE_OK = "ok"
CAUSE_AUTH = "auth_expired"

#: Один сбой входа — дребезг; серия из двух и больше — событие.
AUTH_STREAK_MIN = 2
#: Два интервала запуска (2 × 60 минут) плюс запас. Ночной сон машины даст
#: предупреждение — так задумано; порог вынесен в аргумент.
NO_RUNS_MINUTES = 150.0

OWNER_ACTION_AUTH = "войти заново в Claude Code на машине"


def _parse_ts(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def read_ledger(path: Path, label: str = ORCHESTRATOR_LABEL) -> Optional[List[dict]]:
    """Записи журнала с нужной меткой, в порядке файла. ``None`` — журнал не прочитан.

    Битая строка пропускается: журнал дописывается построчно, и одна оборванная
    запись не должна ослепить прибор на все остальные.
    """
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    out: List[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("label") == label:
            out.append(rec)
    return out


def _not_measured(now: datetime, why: str) -> Dict[str, Any]:
    return {
        "measured_at": now.isoformat(),
        "verdict": VERDICT_NOT_MEASURED,
        "not_measured_reason": why,
        "last_ok_ended_at": None,
        "hours_since_ok": None,
        "streak_cause": None,
        "streak_len": 0,
        "streak_since": None,
        "last_started_at": None,
        "minutes_since_start": None,
    }


def evaluate(records: Optional[Iterable[dict]], now: datetime, *,
             auth_streak_min: int = AUTH_STREAK_MIN,
             no_runs_minutes: float = NO_RUNS_MINUTES) -> Dict[str, Any]:
    """Вердикт по записям оркестратора. Чистая функция: ни диска, ни часов."""
    if records is None:
        return _not_measured(now, "журнал исходов не прочитан")
    rows = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        started = _parse_ts(rec.get("started_at"))
        if started is None:
            continue
        rows.append((started, rec))
    if not rows:
        return _not_measured(now, "в журнале нет записей оркестратора")
    rows.sort(key=lambda pair: pair[0])

    last_started, last_rec = rows[-1]
    streak_cause = last_rec.get("cause")
    streak_len = 0
    streak_since = last_started
    for started, rec in reversed(rows):
        if rec.get("cause") != streak_cause:
            break
        streak_len += 1
        streak_since = started

    last_ok_ended: Optional[datetime] = None
    for _started, rec in reversed(rows):
        if rec.get("cause") == CAUSE_OK:
            last_ok_ended = _parse_ts(rec.get("ended_at"))
            break

    minutes_since_start = (now - last_started).total_seconds() / 60.0
    hours_since_ok = (None if last_ok_ended is None
                      else round((now - last_ok_ended).total_seconds() / 3600.0, 2))

    # Порядок важен: истёкший вход называется первым — у него есть действие
    # владельца, а «запусков нет» при нём было бы следствием, а не причиной.
    if streak_cause == CAUSE_AUTH and streak_len >= auth_streak_min:
        verdict = VERDICT_AUTH_EXPIRED
    elif minutes_since_start > no_runs_minutes:
        verdict = VERDICT_NO_RUNS
    else:
        verdict = VERDICT_OK

    result: Dict[str, Any] = {
        "measured_at": now.isoformat(),
        "verdict": verdict,
        "last_ok_ended_at": None if last_ok_ended is None else last_ok_ended.isoformat(),
        "hours_since_ok": hours_since_ok,
        "streak_cause": streak_cause if isinstance(streak_cause, str) else None,
        "streak_len": streak_len,
        "streak_since": streak_since.isoformat(),
        "last_started_at": last_started.isoformat(),
        "minutes_since_start": round(minutes_since_start, 1),
    }
    if verdict == VERDICT_AUTH_EXPIRED:
        result["owner_action"] = OWNER_ACTION_AUTH
    return result


def check(data_dir: Path, now: datetime, *,
          auth_streak_min: int = AUTH_STREAK_MIN,
          no_runs_minutes: float = NO_RUNS_MINUTES) -> Dict[str, Any]:
    """Прочитать журнал в ``data_dir`` и вынести вердикт. Только чтение."""
    records = read_ledger(Path(data_dir) / LEDGER_FILENAME)
    return evaluate(records, now, auth_streak_min=auth_streak_min,
                    no_runs_minutes=no_runs_minutes)


def issue_line(result: Dict[str, Any]) -> Optional[str]:
    """Строка для отчёта пульса. ``None`` — говорить не о чем.

    ``NOT_MEASURED`` строки не даёт намеренно: журнал пишется только там, где
    обёртка его назвала, и его отсутствие на машине без оркестратора — не событие.
    Само слово при этом остаётся в поле проверки и «в порядке» не означает.
    """
    verdict = result.get("verdict")
    if verdict == VERDICT_AUTH_EXPIRED:
        return ("оркестратор: вход истёк — {} запуск(ов) подряд с {} без результата; "
                "нужно: {}".format(result.get("streak_len"), result.get("streak_since"),
                                   OWNER_ACTION_AUTH))
    if verdict == VERDICT_NO_RUNS:
        return ("оркестратор: запусков нет {:.0f} мин (последний старт {})".format(
            float(result.get("minutes_since_start") or 0.0), result.get("last_started_at")))
    return None


def exit_code(result: Dict[str, Any]) -> int:
    """0 — ``OK``; 1 — предупреждение; 2 — ``NOT_MEASURED``."""
    verdict = result.get("verdict")
    if verdict == VERDICT_OK:
        return 0
    if verdict == VERDICT_NOT_MEASURED:
        return 2
    return 1
