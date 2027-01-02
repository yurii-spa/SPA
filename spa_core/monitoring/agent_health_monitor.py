"""
agent_health_monitor.py — SPA Agent Health "Heartbeat" Monitor.

Hourly watchdog over every ``com.spa.*`` launchd agent plus the core
system-state files. Detects:

  * agents not loaded into launchctl
  * always-on servers with PID == 0 (crashed / not running)
  * non-zero LastExitStatus
  * stale logs (per-agent expected freshness derived from the plist schedule)
  * malformed / unparseable plists
  * stale daily cycle / equity curve
  * low portfolio health score
  * CRITICAL red flags
  * autopush lag

Writes ``data/agent_health.json`` (atomic) and sends a Telegram alert ONLY
when the overall status is CRITICAL **or** new issues appeared since the
previous run (dedup against the prior agent_health.json) — never spams when
everything is OK.

Design rules (per CLAUDE.md):
  * stdlib only
  * atomic writes (tmp + os.replace via spa_core.utils.atomic)
  * fail-safe: never raises out of run(); always exits 0
  * read-only w.r.t. allocator / risk / execution domains
  * monitoring component → LLM FORBIDDEN

CLI:
    python3 -m spa_core.monitoring.agent_health_monitor --check   # compute+write+print, NO telegram
    python3 -m spa_core.monitoring.agent_health_monitor --run     # compute+write+SEND telegram
"""
from __future__ import annotations

import argparse
import glob
import json
import logging
import os
import plistlib
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, NamedTuple, Optional, Tuple

from spa_core.utils.observation import observed, observed_number

from spa_core.monitoring.agent_registry_refresh import refresh_if_stale
from spa_core.monitoring.cycle_lock_watch import check_cycle_lock
# Словарь исходов дневного цикла. Импорт безопасен: `cycle_exit` — чистый
# stdlib без единой зависимости (пакет `spa_core.paper_trading` пуст), money-path
# в read-only слой не тянется. Именно поэтому здесь ОДИН источник правды, а не
# вторая копия констант с parity-тестом, как в `cycle_lock_watch`.
from spa_core.paper_trading.cycle_exit import (
    CYCLE_AGENT_LABEL,
    EXIT_LOCK_REFUSED,
    describe_exit as describe_cycle_exit,
    is_by_design as cycle_exit_by_design,
)

#: Контракт агента (ADR-154/158): что этот агент ПРОИЗВОДИТ.
#: Объявление, а не вывод из кода — вывести производителя разбором нельзя
#: (замер 28.08: верно 13 из 27, одна ошибка, семья harness недостижима).
#: Сверяется с фактической записью — spa_core/monitoring/artifact_contract.py.
PRODUCES = (
    "data/agent_health.json",
    "data/agent_registry.json",
    "data/owner_decision_pending.json",
    "data/fleet_economics.json",
)

log = logging.getLogger("spa.monitoring.agent_health_monitor")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_DATA_DIR = _PROJECT_ROOT / "data"
_DEFAULT_LAUNCH_AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
_OUTPUT_FILENAME = "agent_health.json"
_AUTOPUSH_LOG = str(_PROJECT_ROOT / "logs" / "auto_push.log")

# ---------------------------------------------------------------------------
# Status constants (ordered by severity)
# ---------------------------------------------------------------------------
OK = "OK"
WARNING = "WARNING"
CRITICAL = "CRITICAL"
# Reader-side verdicts (never written by the monitor itself): a snapshot older
# than its freshness contract is STALE — its healthy counts are HISTORY, not a
# statement about the fleet right now (2026-08-05: an 8h-old "healthy 69/69"
# was displayed while 39 agents were down since 07:00Z).
STALE = "STALE"
UNCHECKED = "UNCHECKED"
_SEVERITY = {OK: 0, WARNING: 1, CRITICAL: 2}

# Snapshot freshness contract (self-describing — embedded in every report so
# consumers do not need to hard-code the monitor's cadence):
# com.spa.agent_health runs HOURLY; a snapshot older than 1 missed run + buffer
# must be treated as unknown fleet state, never as current health.
SNAPSHOT_CADENCE_MIN = 60.0
SNAPSHOT_STALE_MIN = 90.0

#: ARB 27.10: resource_guard's documented exit contract (resource_guard.py: «0 OK · 1 WARN · 2 CRITICAL or NOT MEASURED»).
RESOURCE_GUARD_LABEL = "com.spa.resource_guard"
RESOURCE_GUARD_EXIT_WARN = 1

#: У сторожа правил код выхода — ВЕРДИКТ (`rules_watchdog.run_watchdog`: «1 == rule BREACH»),
#: тот же класс, что у resource_guard выше. До этой правки строка была голым `last_exit=1`:
#: карточка «Повторяющийся сбой com.spa.rules_watchdog: exit_nonzero:1» не называла НИ ОДНОГО
#: правила, и причину записать было не из чего (замер 28.12: 463 наблюдения, причина не записана).
RULES_WATCHDOG_LABEL = "com.spa.rules_watchdog"
RULES_WATCHDOG_EXIT_BREACH = 1
RULES_WATCHDOG_REPORT = "watchdog_report.json"
#: Сторож ходит раз в 5 минут; отчёт старше этого — не про текущий код выхода.
RULES_WATCHDOG_REPORT_MAX_AGE_MIN = 30.0


def rules_breach_words(data_dir: Optional[Path], now: datetime) -> Optional[str]:
    """Имена нарушенных правил из ПОСЛЕДНЕЙ записи отчёта сторожа правил, или None.

    Fail-CLOSED: None — «не измерено», и вызывающий идёт прежней веткой голого кода. None
    возвращается, если отчёта нет, он не читается, он старше 30 минут, его вердикт не
    CRITICAL или в нём не названо ни одного правила со статусом CRITICAL.
    """
    if data_dir is None:
        return None
    try:
        with open(Path(data_dir) / RULES_WATCHDOG_REPORT, "r", encoding="utf-8") as fh:
            history = json.load(fh)
    except (OSError, ValueError):
        return None
    last = history[-1] if isinstance(history, list) and history else history
    if not isinstance(last, dict) or last.get("overall") != "CRITICAL":
        return None
    try:
        at = datetime.fromisoformat(str(last.get("checked_at")).replace("Z", "+00:00"))
    except ValueError:
        return None
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    age_min = (now - at).total_seconds() / 60.0
    if age_min < 0 or age_min > RULES_WATCHDOG_REPORT_MAX_AGE_MIN:
        return None
    checks = last.get("checks")
    names = sorted({str(c.get("check")) for c in (checks if isinstance(checks, list) else [])
                    if isinstance(c, dict) and c.get("status") == "CRITICAL" and c.get("check")})
    if not names:
        return None
    return ("нарушено: " + ", ".join(names))[:160]

# WAKE_STORM: N agents carrying a nonzero last exit at the same time = a mass
# simultaneous failure (host wake / broken deploy / exec-bit strip), a distinct
# CRITICAL signal even when each individual agent would only be WARNING.
# 2026-08-05 07:00Z: 39 of 69 agents fell in the same minute.
WAKE_STORM_MIN_AGENTS = 5

# Shared red-flag severity vocabulary + portfolio_health field reader (single
# source — N8). Matching the critical SET (not a hard-coded literal) means a
# red_flag_monitor severity rename can only widen detection, never disable it.
try:
    from spa_core.alerts.severity import is_critical as _is_critical_severity
    from spa_core.alerts.severity import (
        read_portfolio_health_score as _read_portfolio_health_score,
    )
except Exception:                          # noqa: BLE001 — never let an import gap blind the monitor
    _FALLBACK_CRIT = frozenset({"CRITICAL", "CRIT", "FATAL", "SEVERE", "EMERGENCY"})

    def _is_critical_severity(sev) -> bool:  # type: ignore[no-redef]
        return isinstance(sev, str) and sev.strip().upper() in _FALLBACK_CRIT

    def _read_portfolio_health_score(doc):   # type: ignore[no-redef]
        if not isinstance(doc, dict):
            return None
        for k in ("health_score", "score", "portfolio_health_score", "overall_score"):
            v = doc.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
        return None

# F9 (ADR-580 §C10, REVIEW_1 amendment): имя значения берётся у ПИСАТЕЛЯ
# (`resilience_status.OVERALL_SAME_HOST`), а не своим литералом — иначе
# переименование значения там разошлось бы с чтением здесь молча.
try:
    from spa_core.monitoring.resilience_status import (
        OVERALL_SAME_HOST as _RESILIENCE_SAME_HOST,
    )
except Exception:                          # noqa: BLE001 — импорт не важнее пульса флота
    _RESILIENCE_SAME_HOST = "SAME_HOST"


def _worst(*statuses: str) -> str:
    """Return the highest-severity status among the args."""
    return max(statuses, key=lambda s: _SEVERITY.get(s, 0)) if statuses else OK


# ---------------------------------------------------------------------------
# Freshness categories — derived from the plist schedule.
# Each maps to a "stale" threshold in minutes. Logs older than the threshold
# are WARNING; older than 2x are CRITICAL.
# ---------------------------------------------------------------------------
CAT_HIGH_FREQ = "high_freq"      # StartInterval <= 600s  (~5 min agents)
CAT_MID_FREQ = "mid_freq"        # 600 < StartInterval <= 7200s (15-120 min)
CAT_DAILY = "daily"              # StartCalendarInterval (hourly/daily) or interval > 7200s
CAT_WEEKLY = "weekly"            # StartCalendarInterval with Weekday key (repeating weekly)
CAT_MONTHLY = "monthly"          # StartCalendarInterval with Day (day-of-MONTH) and no Month
CAT_ONE_TIME = "one_time"        # StartCalendarInterval with specific Month+Day (runs once)
CAT_ALWAYS_ON = "always_on"      # KeepAlive server — check PID, not log age
CAT_ON_DEMAND = "on_demand"      # RunAtLoad-once, no schedule/keepalive

_FRESHNESS_THRESHOLD_MIN = {
    CAT_HIGH_FREQ: 30,          # alert if log > 30 min old
    CAT_MID_FREQ: 180,          # alert if log > 3 h old
    CAT_DAILY: 26 * 60,         # alert if log > 26 h old
    CAT_WEEKLY: 7 * 24 * 60,    # alert if log > 7 days old (CRIT at 14 days)
    # A day-of-month job fires at most once every 31 days, so its window must be a
    # MONTH, not a day. Judged by the DAILY window (26h/52h) such an agent is CRITICAL
    # ~28 days out of every 30 BY CONSTRUCTION — a permanent red that says nothing about
    # the agent (com.spa.monthly_statement, measured 2026-08-24: `log stale 2.6d (>2.2d)`
    # with `last_exit: 0`). Same class as #242/#256: the freshness budget has to come from
    # the PRODUCER's cadence. 33 days = the longest real gap (31) plus slack, so WARNING
    # means "it missed its slot" and CRITICAL (2x) means "it missed two in a row".
    CAT_MONTHLY: 33 * 24 * 60,
}

# Categories whose agents launchd keeps RESIDENT in `launchctl list` between runs:
#   * KeepAlive daemons (always_on) — a live long-running process / port.
#   * StartInterval agents (high/mid freq) — launchd holds them loaded and fires
#     them on the interval; absence from launchctl means they were never
#     bootstrapped / got unloaded → a real fault.
# Calendar/one-time agents (CAT_DAILY/WEEKLY/ONE_TIME backed by
# StartCalendarInterval + RunAtLoad:False) legitimately EXIT between scheduled
# runs and need not be resident at this instant — they are judged by LOG
# FRESHNESS (did they run within their window?), never by residency. Judging a
# correctly-idle calendar job "not loaded" is the chronic false-CRITICAL bug.
_RESIDENCY_REQUIRED_CATS = frozenset({CAT_ALWAYS_ON, CAT_HIGH_FREQ, CAT_MID_FREQ})

# Agents that have been RETIRED / superseded and must NOT be flagged or revived.
#   * com.spa.bot_commands — replaced by com.spa.telegram_bot, which runs the
#     IDENTICAL module (spa_core.telegram.bot). Running both would open two
#     getUpdates long-polls → Telegram 409 conflict. The .plist may linger on a
#     host; treat it as retired so it is neither false-flagged nor bootstrapped.
#   * com.spa.httpserver — retired (owner decision 2026-06-27): its module bound
#     :8765, the same port the apiserver (FastAPI/uvicorn) owns → EADDRINUSE
#     crash-loop. apiserver fully covers the HTTP-API surface, so httpserver is
#     retired rather than rehomed to another port.
#   * The RETIRED DAILY-REPORT fleet (Telegram rebuild 2026-06-27): the daily /
#     weekly Telegram digest is now owned SOLELY by com.spa.digest_daily
#     (@08:10 UTC → spa_core.telegram.reports.daily) and com.spa.digest_weekly
#     (Sun 10:00 → spa_core.telegram.reports.weekly), which collapse the former
#     four+ duplicate daily/weekly senders into ONE message each and route
#     everything else through push_policy. The standalone senders below ran the
#     digest BUILDERS directly (or were earlier daily reports) → duplicate sends.
#     Their .plist may linger on a host (some already *.disabled); treat them as
#     retired so they are neither false-flagged "Missing (not loaded)" nor
#     revived. (NOT retired and intentionally absent here: telegram_milestone =
#     distinct milestone celebrations via push_policy; tier1_digest = distinct
#     weekly Tier-1 strategy digest; both remain live.)
#       - com.spa.telegram_daily       → replaced by com.spa.digest_daily
#       - com.spa.telegram_weekly      → replaced by com.spa.digest_weekly
#       - com.spa.morning_digest       → old daily report (already *.disabled)
#       - com.spa.daily-paper-report   → old daily report (already *.disabled)
RETIRED_LABELS = frozenset({
    "com.spa.bot_commands",
    "com.spa.httpserver",
    "com.spa.telegram_daily",
    "com.spa.telegram_weekly",
    "com.spa.morning_digest",
    "com.spa.daily-paper-report",
    # (16.10, ARB) Здесь стояли `com.spa.tier1_digest`, `com.spa.digest_weekly` и
    # `com.spa.weekly_backup` — вывод own-21 от 15.07 и Q3-1. Его ОТМЕНИЛО более позднее решение
    # владельца 2026-08-08 («четыре — ставить», own-31, коммит 07f15532b): все три прошли гейт и
    # загружены с 08.08, манифест несёт `intent: active`, тест реконсиляции
    # (`test_architecture_conformance.py`) прямо называет локальное «retired» стёртой памятью.
    # Две записи об одном агенте разошлись, и пульс с 05.10 (C11) слал «retired_but_loaded —
    # owner: launchctl bootout» про агентов, которых владелец велел ставить. Сторож теперь
    # держит согласие сам: `test_retired_labels_agree_with_manifest.py` краснит любую метку,
    # которая здесь `retired`, а в манифесте `active`. weekly_backup к тому же единственный
    # везёт append-only ledgers (REVIEW_1 #12) — ARB 15.10 п. 5: не выгружать до доказанного
    # покрытия.
    # own-21 (owner-approved 2026-07-23): checkpoint-7day is a SPENT one-shot — schedule Month:6 Day:19
    # fired once on 2026-06-19 and will not fire again until next June. Left loaded = dead weight.
    # Unloaded + plist moved to data/retired_plists_backup/. REVERSIBLE: remove this line + re-add to
    # install_all_agents.sh + restore plist to revive.
    "com.spa.checkpoint-7day",
})


def _runs_at_load(plist: Optional[dict]) -> bool:
    """RunAtLoad value (default True — launchd's documented default when the key
    is absent). A calendar agent with RunAtLoad:False is the one that should NOT
    be expected resident between scheduled runs."""
    if not plist:
        return True
    val = plist.get("RunAtLoad")
    return True if val is None else bool(val)


def requires_residency(category: str, plist: Optional[dict]) -> bool:
    """Whether an agent should be present in `launchctl list` right now.

    KeepAlive daemons and StartInterval guardians: YES (launchd keeps them
    resident; absence = fault). Calendar/one-time agents that exit between runs
    (RunAtLoad:False): NO — judge them by log freshness instead. A calendar
    agent declared RunAtLoad:True is a boot-time one-shot we DO expect resident
    only transiently, so it is still judged by freshness, not residency.
    """
    return category in _RESIDENCY_REQUIRED_CATS

# System-check thresholds
EQUITY_STALE_H = 30.0
CYCLE_STALE_H = 26.0
PORTFOLIO_HEALTH_FLOOR = 70.0
AUTOPUSH_LAG_H = 2.0
# Track-accrual SLA: daily cadence (24h) + 6h buffer = one fully-missed cycle.
TRACK_SLA_H = 30.0
# Resilience DR-posture SLA: com.spa.resilience runs every 6h → stale past ~13h
# means it missed two runs (advisory WARNING — DR proof rotting, not money-path).
RESILIENCE_STALE_H = 13.0

# Fleet-parity freshness: the declared-vs-plist-vs-retired drift guard (Q3-2). Fleet
# composition changes rarely, so a generous window — a status older than this just means
# nobody re-ran the parity check (advisory WARNING, not money-path).
FLEET_PARITY_STALE_H = 26.0

# Допуск на расхождение часов между писателем отметки и нами. Полчаса — не
# «немножко будущего», а порог, за которым это уже не дрейф часов: артефакты
# пишет тот же Mac, а отметка, опередившая нас сильнее, приходит из испорченных
# часов, чужого часового пояса или выдуманной даты. Значение то же, каким с
# цикла #290 судит `judge_lock_refusal`, и теперь оно ОДНО на обоих читателей:
# две копии этого числа разошлись бы молча.
CLOCK_SKEW_H = 0.5


def _is_future(hours: Optional[float]) -> bool:
    """Отметка ВПЕРЕДИ наших часов больше, чем на допуск?

    Отдельный предикат, а не сравнение по месту: вопрос «свежо ли» и вопрос
    «можно ли этой отметке верить» — разные, и второй обязан звучать одинаково
    у всех четырёх проверок.
    """
    return hours is not None and hours < -CLOCK_SKEW_H


def _future_words(what: str, hours: float) -> str:
    """Одна формулировка находки «отметка из будущего» на все проверки.

    Строка стабильна (её дедупит ``should_alert``) и НАЗЫВАЕТ незнание: свежесть
    не «в порядке» и не «протухла» — она НЕ ИЗМЕРЕНА, потому что мерить нечем.
    """
    return (f"{what} stamp {-hours:.1f}h in the FUTURE — freshness NOT MEASURED "
            "(clock skew / wrong timezone / fabricated date)")


# ===========================================================================
# Dataclasses
# ===========================================================================
@dataclass
class AgentHealth:
    label: str
    status: str = OK
    pid: int = 0
    last_exit: Optional[int] = None
    log_age_min: Optional[float] = None
    category: str = CAT_ON_DEMAND
    loaded: bool = False
    issue: str = ""
    # ШТАТНЫЙ исход, о котором надо сказать, но который НЕ является проблемой
    # (цикл #219). Отдельное поле, а не `issue`: «политика отказала как положено»
    # не должно попадать в список проблем — иначе мы вернёмся ровно к тому, от
    # чего уходим. Пусто ⇒ говорить нечего.
    note: str = ""
    # ЧЕМ доказан вердикт свежести (ARB 15.10, перезагрузка 21:17:57Z). Пусто —
    # прежний путь (лог / PID / код выхода). Иначе одно из ``EVIDENCE_*``:
    # квитанция успешного выполнения, «ждёт первого планового запуска после
    # перезагрузки» или «не проверено» — три разных факта, и читатель обязан
    # видеть, какой из них стоит за OK/WARNING, а не угадывать по тексту.
    evidence: str = ""
    # Срок первого планового запуска после загрузки (UTC ISO, ARB 16.10). Есть у
    # строки, которая ждёт первого запуска или его пропустила; иначе пусто.
    due_by: str = ""

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "status": self.status,
            "pid": self.pid,
            "last_exit": self.last_exit,
            "log_age_min": (round(self.log_age_min, 1)
                            if self.log_age_min is not None else None),
            "category": self.category,
            "loaded": self.loaded,
            "issue": self.issue,
            "note": self.note,
            "evidence": self.evidence or None,
            "due_by": self.due_by or None,
        }


# ===========================================================================
# launchctl parsing
# ===========================================================================
def parse_launchctl_list(text: str) -> Dict[str, dict]:
    """Parse ``launchctl list`` tab-separated output → {label: {pid, exit}}.

    Format per line:  ``<PID>\t<Status>\t<Label>`` where PID may be ``-``.
    Header line ("PID\tStatus\tLabel") and blanks are skipped.
    """
    out: Dict[str, dict] = {}
    for line in (text or "").splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        pid_s, status_s, label = parts[0].strip(), parts[1].strip(), parts[2].strip()
        if label == "Label" or not label:
            continue  # header / blank

        try:
            pid = int(pid_s) if pid_s not in ("-", "") else 0
        except ValueError:
            pid = 0
        try:
            exit_code: Optional[int] = int(status_s) if status_s not in ("-", "") else None
        except ValueError:
            exit_code = None

        out[label] = {"pid": pid, "exit": exit_code}
    return out


def _run_launchctl_list() -> str:
    """Run ``launchctl list``; fail-safe → '' on error."""
    try:
        proc = subprocess.run(
            ["launchctl", "list"],
            capture_output=True, text=True, timeout=15,
        )
        return proc.stdout or ""
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("launchctl list failed: %s", exc)
        return ""


def parse_launchctl_disabled(text: str) -> Dict[str, bool]:
    """Parse ``launchctl print-disabled gui/<uid>`` → {label: is_disabled}.

    Lines look like ``"com.spa.x" => disabled`` (current macOS) or
    ``"com.spa.x" => true`` (older macOS, where true means disabled).
    Anything unrecognised is skipped, never guessed.
    """
    out: Dict[str, bool] = {}
    for line in (text or "").splitlines():
        m = re.match(r'\s*"([^"]+)"\s*=>\s*(\w+)', line)
        if not m:
            continue
        val = m.group(2).lower()
        if val in ("disabled", "true"):
            out[m.group(1)] = True
        elif val in ("enabled", "false"):
            out[m.group(1)] = False
    return out


def _run_launchctl_disabled() -> Optional[str]:
    """Run ``launchctl print-disabled gui/<uid>``; None = NOT MEASURED (inv. #17)."""
    try:
        proc = subprocess.run(
            ["launchctl", "print-disabled", f"gui/{os.getuid()}"],
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("launchctl print-disabled failed: %s", exc)
        return None
    return proc.stdout if proc.returncode == 0 else None


def launchd_disabled_labels(text: Optional[str] = None) -> Optional[frozenset]:
    """Labels the owner switched off with ``launchctl disable`` (persists across
    reboot). None ⇒ not measured: callers then treat NOTHING as intentionally
    off, so an unreadable override list can only over-report a down agent,
    never hide one (fail-CLOSED).

    Why this exists (2026-09-30, post-reboot audit): the owner paused
    ``com.spa.mission_tick`` with ``bootout`` + ``disable``. Without this
    notion the fleet read the pause as an outage — agent_health went CRITICAL
    for the whole fleet, self_heal tried to ``bootstrap`` it every 5 minutes
    and reboot_verify tried again at login. Only launchd's own refusal kept
    the paused workload from being revived by our healers."""
    if text is None:
        text = _run_launchctl_disabled()
        if text is None:
            return None
    return frozenset(lbl for lbl, off in parse_launchctl_disabled(text).items() if off)


# ===========================================================================
# plist discovery & classification
# ===========================================================================
def discover_plists(launch_agents_dir: Path) -> List[Path]:
    """All ``com.spa.*.plist`` files (excluding ``*.disabled``)."""
    pattern = str(Path(launch_agents_dir) / "com.spa.*.plist")
    return sorted(Path(p) for p in glob.glob(pattern) if not p.endswith(".disabled"))


def label_from_path(path: Path) -> str:
    """``.../com.spa.foo.plist`` → ``com.spa.foo``."""
    return Path(path).name[:-len(".plist")] if str(path).endswith(".plist") else Path(path).name


def _load_plist(path: Path) -> Tuple[Optional[dict], bool]:
    """Return (plist_dict, parse_ok). On malformed XML, attempt a best-effort
    regex fallback so we can still locate the log + interval."""
    try:
        with open(path, "rb") as f:
            return plistlib.load(f), True
    except Exception as exc:  # noqa: BLE001 — any parse error is non-fatal
        log.warning("plist parse failed for %s: %s", path, exc)
        return _regex_plist_fallback(path), False


def _regex_plist_fallback(path: Path) -> dict:
    """Extract StandardOutPath / StartInterval / StartCalendarInterval / KeepAlive
    from a malformed plist via regex. Best-effort only."""
    out: dict = {}
    try:
        raw = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    m = re.search(r"<key>StandardOutPath</key>\s*<string>([^<]+)</string>", raw)
    if m:
        out["StandardOutPath"] = m.group(1).strip()
    m = re.search(r"<key>StandardErrorPath</key>\s*<string>([^<]+)</string>", raw)
    if m:
        out["StandardErrorPath"] = m.group(1).strip()
    m = re.search(r"<key>StartInterval</key>\s*<integer>(\d+)</integer>", raw)
    if m:
        out["StartInterval"] = int(m.group(1))
    if re.search(r"<key>StartCalendarInterval</key>", raw):
        cal: dict = {}
        # Detect weekly schedule (Weekday key present)
        m = re.search(r"<key>Weekday</key>\s*<integer>(\d+)</integer>", raw)
        if m:
            cal["Weekday"] = int(m.group(1))
        # Detect specific date (Month + Day = one-time run)
        mm = re.search(r"<key>Month</key>\s*<integer>(\d+)</integer>", raw)
        dm = re.search(r"<key>Day</key>\s*<integer>(\d+)</integer>", raw)
        if mm:
            cal["Month"] = int(mm.group(1))
        if dm:
            cal["Day"] = int(dm.group(1))
        out["StartCalendarInterval"] = cal
    if re.search(r"<key>KeepAlive</key>\s*<true\s*/>", raw):
        out["KeepAlive"] = True
    return out


def _calendar_entry_category(entry: dict) -> str:
    """Classify ONE ``StartCalendarInterval`` dict (never an array — see
    ``classify_agent``) by which keys it carries.

    Shared by the single-dict path and the array path below, so the two can
    never silently diverge on the same entry shape.
    """
    # Specific date (Month + Day) → one-time job, no freshness alarm
    if "Month" in entry and "Day" in entry:
        return CAT_ONE_TIME
    # Weekly schedule (Weekday key)
    if "Weekday" in entry:
        return CAT_WEEKLY
    # `Day` WITHOUT `Month` is launchd's day-of-MONTH: "the 1st of every month".
    # It used to fall through to CAT_DAILY, which asks a monthly producer a daily
    # question and pins it to a permanent false CRITICAL (see _FRESHNESS_THRESHOLD_MIN).
    if "Day" in entry:
        return CAT_MONTHLY
    return CAT_DAILY


# Tightness rank for picking the category of a MULTI-entry schedule — lower is
# tighter (fires more often). A union of schedules fires at least as often as
# its tightest member, so the WHOLE agent must be judged by that member, never
# by an arbitrary one (RM-TRUTH-01 A4 reliability finding #2 / REVIEW_1 #2):
# `com.spa.novel_edge_rnd`'s plist is an ARRAY of two Weekday dicts (Tue+Fri),
# which used to miss the ``isinstance(cal, dict)`` branch entirely and fall
# through to CAT_DAILY — a permanent false CRITICAL every Fri→Tue gap (2.2
# days > the 26h daily threshold, by construction, forever). The naive
# opposite fix ("array ⇒ weekly") is ALSO wrong and was refuted by
# REVIEW_1 #2: `com.spa.aggressive_lab` is an array of four same-day Hour
# entries (0/6/12/18h) — calling that "weekly" would fail-OPEN a 6-hourly
# agent for up to two weeks before it alarms.
_CATEGORY_TIGHTNESS = {
    CAT_DAILY: 0,
    CAT_WEEKLY: 1,
    CAT_MONTHLY: 2,
    CAT_ONE_TIME: 3,
}


def classify_agent(plist: Optional[dict]) -> str:
    """Map a plist's schedule to a freshness category.

    ``StartCalendarInterval`` may be a single dict OR an array of dicts
    (launchd fires the job at the union of every entry). An array is
    classified by its TIGHTEST entry — see ``_CATEGORY_TIGHTNESS`` — never by
    a fixed rule like "array ⇒ weekly", which would hide a stale high-cadence
    agent behind a week-long grace window.
    """
    if not plist:
        return CAT_ON_DEMAND
    if plist.get("KeepAlive"):
        return CAT_ALWAYS_ON
    si = plist.get("StartInterval")
    if isinstance(si, int) and si > 0:
        if si <= 600:
            return CAT_HIGH_FREQ
        if si <= 7200:
            return CAT_MID_FREQ
        return CAT_DAILY
    cal = plist.get("StartCalendarInterval")
    if cal is None:
        return CAT_ON_DEMAND
    if isinstance(cal, dict):
        return _calendar_entry_category(cal)
    if isinstance(cal, list):
        entries = [e for e in cal if isinstance(e, dict)]
        if not entries:
            # Malformed/empty array — fail-CLOSED to the tightest category so
            # a schedule we cannot read gets the SHORTEST grace window, not
            # the longest.
            return CAT_DAILY
        cats = {_calendar_entry_category(e) for e in entries}
        return min(cats, key=lambda c: _CATEGORY_TIGHTNESS[c])
    # Unknown shape (neither dict nor list) — same fail-CLOSED choice.
    return CAT_DAILY


def _weekly_entries_max_gap_minutes(entries: List[dict]) -> Optional[int]:
    """Largest circular gap (minutes) between consecutive weekly firings.

    ``entries`` is the array of ``StartCalendarInterval`` dicts that carry a
    ``Weekday`` key (callers filter first). Several weekdays in one array
    (e.g. Tue+Fri) make the REAL worst-case gap shorter than a flat 7 days —
    judging such an agent by the single-weekday 7-day threshold would miss a
    genuinely missed run for up to a week (REVIEW_1 #2). Returns ``None`` when
    there is nothing usable to compute from (caller then keeps the flat
    CAT_WEEKLY default).

    launchd/Apple Weekday convention: 0 and 7 both mean Sunday — normalised
    with ``% 7`` so both spellings land on the same slot.
    """
    times_of_week: List[int] = []
    for entry in entries:
        wd = entry.get("Weekday")
        if wd is None:
            continue
        try:
            wd = int(wd) % 7
            hour = int(entry.get("Hour", 0) or 0)
            minute = int(entry.get("Minute", 0) or 0)
        except (TypeError, ValueError):
            continue
        times_of_week.append(wd * 24 * 60 + hour * 60 + minute)
    if not times_of_week:
        return None
    times_of_week = sorted(set(times_of_week))
    week_min = 7 * 24 * 60
    if len(times_of_week) == 1:
        return week_min
    gaps = [b - a for a, b in zip(times_of_week, times_of_week[1:])]
    gaps.append(week_min - times_of_week[-1] + times_of_week[0])
    return max(gaps)


def weekly_freshness_threshold_min(plist: Optional[dict]) -> int:
    """The WARNING threshold (minutes) for a CAT_WEEKLY agent.

    Single-Weekday schedules keep the existing flat 7-day window
    (``_FRESHNESS_THRESHOLD_MIN[CAT_WEEKLY]``, unchanged). A multi-Weekday
    array schedule (e.g. Tue+Fri) gets the MEASURED worst-case gap instead —
    computing it once here, next to ``classify_agent``, so the check loop
    never has to re-derive it and the two cannot drift apart.
    """
    default = _FRESHNESS_THRESHOLD_MIN[CAT_WEEKLY]
    if not plist:
        return default
    cal = plist.get("StartCalendarInterval")
    if not isinstance(cal, list):
        return default
    entries = [e for e in cal if isinstance(e, dict) and "Weekday" in e]
    gap = _weekly_entries_max_gap_minutes(entries)
    return gap if gap is not None else default


def plist_log_path(plist: Optional[dict]) -> Optional[str]:
    if not plist:
        return None
    return plist.get("StandardOutPath") or None


def plist_log_paths(plist: Optional[dict]) -> List[str]:
    """Both log streams (stdout + stderr) configured for an agent.

    A module that logs via Python's ``logging`` writes to stderr, so its
    StandardOutPath stays empty/frozen while StandardErrorPath is live
    (and vice-versa for ``print``-based agents). Returning both lets freshness
    be judged by whichever stream the agent actually writes to."""
    if not plist:
        return []
    paths: List[str] = []
    for key in ("StandardOutPath", "StandardErrorPath"):
        val = plist.get(key)
        if val:
            paths.append(val)
    return paths


def _agent_short_name(label: str) -> str:
    """``com.spa.foo`` → ``foo`` (the per-agent log basename)."""
    return label[len("com.spa."):] if label.startswith("com.spa.") else label


def candidate_log_paths(
    label: str,
    plist: Optional[dict],
    project_root: Path = _PROJECT_ROOT,
) -> List[str]:
    """All log paths whose mtime can evidence an agent's last run.

    After the launchd fleet migration, agents no longer write
    ``logs/<name>.log`` under ~/Documents. Each agent now logs through the
    canonical wrapper (``scripts/agent_template.sh``) to
    ``/tmp/spa_<name>.log`` while launchd captures the wrapper's stdout/stderr
    to the plist's StandardOutPath/StandardErrorPath
    (``/tmp/spa_<name>.launchd.{out,err}``).

    The wrapper redirects ALL of its python's output to ``/tmp/spa_<name>.log``,
    so the plist's ``.launchd.out``/``.launchd.err`` only get touched at the
    launchd START banner and can lag the real run — judging freshness solely by
    them falsely flags a recently-run agent stale (the migration regression).

    Resolution order (freshest mtime wins — see ``freshest_log_age_minutes``):
      1. the plist's StandardOutPath/StandardErrorPath (true new location),
      2. the wrapper log ``/tmp/spa_<name>.log`` (where the work actually logs),
      3. the legacy ``logs/<name>.log`` under the repo (pre-migration fallback).

    A genuinely-not-run agent has NONE of these → freshness is None → still
    flagged (fail-CLOSED). Order/dedup is preserved; only readable paths matter.
    """
    paths: List[str] = list(plist_log_paths(plist))
    short = _agent_short_name(label)
    for cand in (
        f"/tmp/spa_{short}.log",
        str(Path(project_root) / "logs" / f"{short}.log"),
    ):
        if cand not in paths:
            paths.append(cand)
    return paths


# ===========================================================================
# Time helpers (now & file age injectable for tests)
# ===========================================================================
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def file_age_minutes(path: Optional[str], now: datetime) -> Optional[float]:
    """Minutes since ``path`` was last modified. None if missing/unreadable."""
    if not path:
        return None
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None
    age_s = now.timestamp() - mtime
    return max(0.0, age_s / 60.0)


def freshest_log_age_minutes(paths: List[str], now: datetime) -> Optional[float]:
    """Minutes since the most-recently-written of ``paths`` was touched.

    Ignores missing/unreadable paths; returns None only when none are
    readable. Used so an agent that writes only stderr isn't judged stale by
    its empty stdout log."""
    ages = [a for a in (file_age_minutes(p, now) for p in paths) if a is not None]
    return min(ages) if ages else None


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts or not isinstance(ts, str):
        return None
    s = ts.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _hours_since(ts: Optional[str], now: datetime) -> Optional[float]:
    """ЗНАКОВЫЙ возраст отметки в часах; ``None`` — отметку не удалось прочитать.

    Раньше здесь стоял ``max(0.0, …)``, и отметка из БУДУЩЕГО читалась как
    «только что»: испорченные часы гасили ровно тот сигнал, ради которого
    проверка написана (fail-OPEN, карточка
    `inbox-otmetka-iz-buduschego-chitaetsya-kak-tol`). Зажим снят здесь, ОДНИМ
    местом, а «верить ли отметке» спрашивается отдельным предикатом
    ``_is_future`` — иначе отрицательный возраст просто проскочил бы сравнение
    «> порога» и молчание осталось бы прежним.

    Знак наружу не течёт: у всех четырёх читателей отрицательный возраст
    перехватывается ветвью «из будущего» ДО того, как попасть в ``%.1fч``.
    """
    dt = _parse_iso(ts)
    if dt is None:
        return None
    return (now - dt).total_seconds() / 3600.0


# ===========================================================================
# Доказательство работы после перезагрузки (ARB, тревога 15.10 21:21:20Z)
# ===========================================================================
# Замер, ради которого блок написан. Mac перезагрузился 15.10 в 21:17:57Z; через
# 3 мин 22 с пульс насчитал 30 «проблем» и отправил владельцу «Агенты: критическая
# проблема». Разбор: ни одна из 27 агентских строк не была сбоем. macOS чистит
# /tmp при загрузке, и вместе с /tmp/spa_<x>.log исчезло ЕДИНСТВЕННОЕ, чем пульс
# доказывал работу. Дальше два разных ложных вывода:
#   * «log missing (never ran?)» — у 20 агентов, чей первый плановый срок после
#     загрузки ещё не наступил (hourly — через час, утренние — утром);
#   * «log stale 110.9d» — у hy_cycle/lp_cycle/mass_tournament/tier1_governance/
#     tournament_engine: `candidate_log_paths` честно взял ДОМИГРАЦИОННЫЙ
#     logs/<x>.log (mtime 26.06), хотя hy_paper_trading.last_cycle_at стоял
#     21:10:55Z, а mass_tournament_results.generated_at — 04:30Z того же дня.
# Лог — косвенный признак, и перезагрузка стирает его по построению. Поэтому:
#   1. Если у агента объявлена КВИТАНЦИЯ успешного выполнения (поле времени,
#      которое агент пишет только по завершении работы, в data/ — переживает
#      перезагрузку), вердикт выносит она, а не лог. Свежий лог или живой PID
#      успехом не считаются: процесс, который давно работает без результата,
#      помечается именно так.
#   2. Если с момента загрузки не прошло первое ожидаемое окно агента, а
#      свидетельств после загрузки нет — это «ждёт первого планового запуска»,
#      не сбой. Окно прошло — пропуск настоящий и краснит, как раньше.
#   3. Квитанция объявлена, но не читается / из будущего — «НЕ ПРОВЕРЕНО»
#      (инв. #17): не OK и не CRITICAL по умолчанию.
#   4. Время загрузки не измерено (сцена без него, sysctl недоступен) — путь
#      прежний, байт в байт: fail-CLOSED, без поблажки за перезагрузку.
EVIDENCE_RECEIPT = "receipt"
EVIDENCE_AWAITING_FIRST_RUN = "awaiting_first_run"
EVIDENCE_NOT_VERIFIED = "not_verified"

#: Запас на первый запуск после загрузки сверх интервала агента (launchd грузит
#: агентов не мгновенно, а обёртка ещё синхронизирует код перед стартом).
BOOT_GRACE_MIN = 15.0

#: Квитанции успешного выполнения: метка → (файл в data/, ключ ISO-времени).
#: ОБЪЯВЛЕНИЕ, а не вывод из кода — каждая строка сверена с писателем:
#:   hy/lp_cycle — `state["last_cycle_at"]` пишется только в конце завершённого
#:     цикла (spa_core/paper_trading/hy_cycle.py, lp_cycle.py);
#:   mass_tournament — `generated_at` результатов турнира (run_backtest_tier1.sh);
#:   tier1_governance — `generated_at` политики (spa_core.governance.policy);
#:   tournament_engine — `updated_at` состояния движка турниров.
#: Агента без строки здесь судят по-прежнему: лог + окно после загрузки.
SUCCESS_RECEIPTS: Dict[str, Tuple[str, str]] = {
    "com.spa.hy_cycle": ("hy_paper_trading.json", "last_cycle_at"),
    "com.spa.lp_cycle": ("lp_paper_trading.json", "last_cycle_at"),
    "com.spa.mass_tournament": ("mass_tournament_results.json", "generated_at"),
    "com.spa.tier1_governance": ("governance_policy.json", "generated_at"),
    "com.spa.tournament_engine": ("tournament_engine_state.json", "updated_at"),
}

RECEIPT_NONE = "none"              # квитанция не объявлена (или дерево не названо)
RECEIPT_MEASURED = "measured"
RECEIPT_UNREADABLE = "unreadable"  # объявлена, но прочитать нельзя — НЕ ПРОВЕРЕНО


class ReceiptReading(NamedTuple):
    state: str
    age_min: Optional[float]   # ЗНАКОВЫЙ возраст в минутах (будущее < 0)
    source: str                # «файл:ключ» — чтобы вердикт называл, чем доказан
    reason: str = ""


def read_success_receipt(label: str, data_dir: Optional[Path],
                         now: datetime,
                         receipts: Optional[Dict[str, Tuple[str, str]]] = None,
                         ) -> ReceiptReading:
    """Возраст последнего УСПЕШНОГО выполнения по объявленной квитанции.

    ``data_dir=None`` ⇒ ``RECEIPT_NONE``: подставлять хостовый data/ нельзя —
    спрошенная про сцену проверка отвечала бы про рабочий Mac (цикл #173).
    """
    spec = (SUCCESS_RECEIPTS if receipts is None else receipts).get(label)
    if spec is None or data_dir is None:
        return ReceiptReading(RECEIPT_NONE, None, "")
    fname, key = spec
    source = f"{fname}:{key}"
    try:
        with open(Path(data_dir) / fname, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        return ReceiptReading(RECEIPT_UNREADABLE, None, source,
                              f"{fname} не прочитан: {type(exc).__name__}")
    ts = observed(doc, key, kind=str) if isinstance(doc, dict) else None
    dt = _parse_iso(ts)
    if dt is None:
        return ReceiptReading(RECEIPT_UNREADABLE, None, source,
                              f"в {fname} нет читаемого {key}")
    return ReceiptReading(RECEIPT_MEASURED, (now - dt).total_seconds() / 60.0, source)


def parse_boottime(text: Optional[str]) -> Optional[datetime]:
    """``sysctl -n kern.boottime`` → момент загрузки (UTC). Не разобрали ⇒ None."""
    if not text:
        return None
    m = re.search(r"sec\s*=\s*(\d+)", text)
    if not m:
        return None
    try:
        return datetime.fromtimestamp(int(m.group(1)), tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


#: Сколько процесс-долгожитель обязан проработать ПОСЛЕ прошлого сбоя, чтобы тот
#: перестал быть тревогой и стал пометкой (27.10). Бот, упавший один раз 18.10 и
#: неделю работавший, давал WARNING каждый час: 147 «повторов» одного сбоя.
PRIOR_CRASH_QUIET_AFTER_S = 24 * 3600.0


def parse_etime(text: Optional[str]) -> Optional[float]:
    """``ps -o etime=`` (``[[dd-]hh:]mm:ss``) → секунды. Не разобрали ⇒ None."""
    t = (text or "").strip()
    if not t:
        return None
    days = 0
    if "-" in t:
        d, t = t.split("-", 1)
        if not d.isdigit():
            return None
        days = int(d)
    parts = t.split(":")
    if not all(x.isdigit() for x in parts) or not 2 <= len(parts) <= 3:
        return None
    nums = [int(x) for x in parts]
    h, m, sec = (0, *nums) if len(nums) == 2 else nums
    return float(days * 86400 + h * 3600 + m * 60 + sec)


def _measure_proc_uptime_s(pid: int) -> Optional[float]:
    """Сколько секунд живёт процесс ``pid`` (``ps -o etime=``). Не измерено ⇒ None."""
    try:
        out = subprocess.run(["ps", "-o", "etime=", "-p", str(int(pid))],
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return parse_etime(out.stdout) if out.returncode == 0 else None


def _measure_boot_time() -> Optional[datetime]:
    """Время загрузки хоста. Недоступно ⇒ None = НЕ ИЗМЕРЕНО (поблажки нет)."""
    try:
        out = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True,
                             text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_boottime(out.stdout) if out.returncode == 0 else None


def first_run_window_min(plist: Optional[dict], threshold_min: float) -> float:
    """Сколько минут после загрузки агент вправе не иметь свидетельства работы.

    Окно = бюджет свежести категории (он уже покрывает плановый интервал), но не
    меньше собственного ``StartInterval`` + запас: агент с интервалом в двое суток
    первый раз запустится через двое суток, и бюджет в 26 ч обвинил бы его зря.
    """
    window = float(threshold_min)
    si = plist.get("StartInterval") if isinstance(plist, dict) else None
    if isinstance(si, int) and si > 0:
        window = max(window, si / 60.0 + BOOT_GRACE_MIN)
    return window


# ---------------------------------------------------------------------------
# Срок первого запуска после загрузки (ARB 16.10, п. 1 карточки
# `inbox-arb-razobrat-trevogu-telegram-posle-pere`).
# ---------------------------------------------------------------------------
# «Ждёт первого планового запуска» без СРОКА — это обещание без даты: читатель не
# видит, когда ожидание превращается в пропуск. Поэтому у ожидания есть явный
# `due_by` (UTC ISO), и он выводится из РАСПИСАНИЯ агента:
#   * StartInterval — загрузка + окно (`first_run_window_min`: интервал + запас,
#     не меньше бюджета свежести категории — тот же бюджет, по которому агента
#     судят и в обычное время);
#   * StartCalendarInterval — БЛИЖАЙШЕЕ плановое срабатывание после загрузки +
#     запас (`BOOT_GRACE_MIN`), а не фиксированный бюджет категории: утренний
#     агент, загрузившийся в 21:17, обязан отработать к утру, а не через 26 ч.
#     Календарь launchd — МЕСТНОЕ время хоста (`tz=None`), тест передаёт `tz`.
# Срок прошёл без свидетельства работы ⇒ WARNING с названным сроком; прошло
# вдвое больше (от загрузки) ⇒ CRITICAL. Расписание не разобрано ⇒ прежнее окно
# категории (срок всё равно назван).
_CAL_SEARCH_DAYS = 400   # одноразовый Month+Day — не дальше года вперёд


def _cal_day_matches(entry: dict, d) -> bool:
    month = entry.get("Month")
    if month is not None and int(month) != d.month:
        return False
    day, wd = entry.get("Day"), entry.get("Weekday")
    if day is None and wd is None:
        return True
    hits = []
    if day is not None:
        hits.append(int(day) == d.day)
    if wd is not None:
        # launchd: 0 и 7 — воскресенье; Python: понедельник = 0.
        hits.append((int(wd) % 7 - 1) % 7 == d.weekday())
    # Как в crontab(5): заданы оба — достаточно любого.
    return any(hits)


def next_calendar_run(plist: Optional[dict], after: datetime,
                      tz=None) -> Optional[datetime]:
    """Ближайшее срабатывание ``StartCalendarInterval`` СТРОГО после ``after`` (UTC).

    Пропущенный ключ — «любое значение» (семантика launchd). ``tz`` — часовой пояс
    календаря; ``None`` = местное время хоста. Не разобрали ⇒ ``None``.
    """
    from datetime import timedelta
    cal = plist.get("StartCalendarInterval") if isinstance(plist, dict) else None
    entries = [cal] if isinstance(cal, dict) else (
        [e for e in cal if isinstance(e, dict)] if isinstance(cal, list) else [])
    if not entries or after is None:
        return None
    local_after = after.astimezone(tz) if tz is not None else after.astimezone()
    best: Optional[datetime] = None
    try:
        for entry in entries:
            hours = [int(entry["Hour"])] if entry.get("Hour") is not None else range(24)
            minutes = ([int(entry["Minute"])] if entry.get("Minute") is not None
                       else range(60))
            found = None
            for off in range(_CAL_SEARCH_DAYS):
                d = (local_after + timedelta(days=off)).date()
                if not _cal_day_matches(entry, d):
                    continue
                for h in hours:
                    for m in minutes:
                        naive = datetime(d.year, d.month, d.day, h, m)
                        cand = (naive.replace(tzinfo=tz) if tz is not None
                                else naive.astimezone())
                        cand = cand.astimezone(timezone.utc)
                        if cand > after:
                            found = cand
                            break
                    if found:
                        break
                if found:
                    break
            if found is not None and (best is None or found < best):
                best = found
    except (TypeError, ValueError, OverflowError):
        return None
    return best


def first_run_due(plist: Optional[dict], boot_time: Optional[datetime],
                  threshold_min: float, tz=None) -> Optional[datetime]:
    """Срок (UTC), к которому агент обязан показать работу после загрузки.

    ``boot_time=None`` ⇒ ``None``: загрузка не измерена, срока «после
    перезагрузки» нет (и поблажки нет — путь прежний, fail-CLOSED).
    """
    from datetime import timedelta
    if boot_time is None:
        return None
    if isinstance(plist, dict) and not (
            isinstance(plist.get("StartInterval"), int) and plist["StartInterval"] > 0):
        nxt = next_calendar_run(plist, boot_time, tz)
        if nxt is not None:
            return nxt + timedelta(minutes=BOOT_GRACE_MIN)
    return boot_time + timedelta(minutes=first_run_window_min(plist, threshold_min))


def _iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z")


# ===========================================================================
# Отказ замка дневного цикла: защита сработала — или трек не пишется?
# ===========================================================================
# Состояния вердикта. Три, а не два: «не измерено» — самостоятельный исход, и
# сваливать его в любую из двух сторон значит врать (память проекта: fail-OPEN
# лечится ИМЕНЕМ «не измерено», а не эскалацией и не молчанием).
REFUSAL_PROTECTED = "protected"      # цикл отработал, отказ защитил трек → INFO
REFUSAL_TRACK_HOLE = "track_hole"    # свежего цикла нет → отказ не защитил ничего
REFUSAL_UNCHECKED = "unchecked"      # отработал ли цикл — НЕ ИЗМЕРЕНО (fail-CLOSED)


class LockRefusal(NamedTuple):
    """Вердикт об отказе замка: состояние, возраст последнего цикла, слова."""
    state: str
    cycle_age_h: Optional[float]
    words: str


def _cycle_last_run_ts(data_dir: Path) -> Optional[str]:
    """Отметка последнего ОТРАБОТАВШЕГО цикла — ОДНО определение на двух читателей.

    Её спрашивают и системная проверка свежести цикла, и вердикт об отказе замка.
    Две копии этого выражения разошлись бы молча (класс «два артефакта одного
    цикла расходятся»), поэтому оно здесь одно. Нечитаемый / чужой формы артефакт
    ⇒ ``None`` = не измерено, а не «свежего цикла нет».
    """
    cyc = _load_json(data_dir, "cycle_status.json", "cycle_health.json",
                     "paper_trading_status.json")
    if not isinstance(cyc, dict):
        return None
    ts = cyc.get("last_run") or cyc.get("last_cycle_ts")
    if ts:
        return ts
    checks = cyc.get("checks")
    gap = checks.get("cycle_gap") if isinstance(checks, dict) else None
    return gap.get("last_cycle_at") if isinstance(gap, dict) else None


def judge_lock_refusal(data_dir: Optional[Path], now: datetime,
                       stale_h: Optional[float] = None) -> LockRefusal:
    """Третий вопрос к коду 2: а цикл-то СЕГОДНЯ отработал?

    Карточка ``inbox-otkaz-zamka-tsikla-neotlichim-ot-avarii``, замер 08.08: за
    сутки цикл звали 20 раз, 18 из них — отказ замка, ни одной аварии. Владелец
    всё это время видел жёлтое ``last_exit=2`` — то есть предупреждение, на 18/18
    порождённое УСПЕШНОЙ работой защиты. Цикл #219 развёл коды (``cycle_exit``),
    но двойка так и осталась одинаковой для двух противоположных исходов:

    * второй цикл не дал затереть трек, а трек за день записан — это ХОРОШО;
    * цикл отказывает раз за разом и трека за день НЕТ — это ПЛОХО.

    Отличает их не код возврата, а отдельный факт: отработал ли РЕАЛЬНЫЙ цикл в
    своём окне. Поэтому вердикт спрашивает артефакт цикла, а не толкует цифру.

    **Чего этот вердикт НЕ делает.** Он не отвечает на вопрос «замок держит
    труп?» — на него отвечает ``cycle_lock_watch`` (цикл #164), и его CRITICAL
    остаётся на месте при любом исходе здесь: 08.08 цикл отработал в 09:52 и
    ТУТ ЖЕ встал на 68 минут отказов мёртвого держателя. Один сторож — один
    вопрос; зелёный ответ здесь никогда не означает ответа там.
    """
    if stale_h is None:
        stale_h = CYCLE_STALE_H
    if data_dir is None:
        return LockRefusal(REFUSAL_UNCHECKED, None,
                           "отработал ли цикл — НЕ ИЗМЕРЕНО (дерево не названо)")
    ts = _cycle_last_run_ts(Path(data_dir))
    # Возраст ЗНАКОВЫЙ. С цикла #291 таков и общий `_hours_since` (зажим в 0.0
    # снят у всех четырёх его читателей — карточка
    # `inbox-otmetka-iz-buduschego-chitaetsya-kak-tol`), поэтому обходить его
    # больше незачем: считаем тем же помощником, а допуск на часы берём из
    # общей константы — второй копии этого числа быть не должно.
    h = _hours_since(ts, now)
    if h is None:
        return LockRefusal(REFUSAL_UNCHECKED, None,
                           "отработал ли цикл — НЕ ИЗМЕРЕНО (артефакт цикла не прочитан)")
    # Отметка из будущего — не доказательство, а испорченные часы: принять её за
    # «цикл только что отработал» значит погасить сигнал чужой поломкой.
    if _is_future(h):
        return LockRefusal(REFUSAL_UNCHECKED, round(h, 2),
                           f"отметка цикла в БУДУЩЕМ ({-h:.1f}ч) — считать её "
                           "доказательством нельзя")
    if h <= stale_h:
        return LockRefusal(REFUSAL_PROTECTED, round(h, 2),
                           f"цикл отработал {h:.1f}ч назад — отказ защитил трек")
    return LockRefusal(REFUSAL_TRACK_HOLE, round(h, 2),
                       f"и свежего отработавшего цикла НЕТ ({h:.1f}ч > {stale_h:.0f}ч) — "
                       "отказ не защитил трек, он его заменил")


def _retired_but_loaded(label: str, entry: dict) -> AgentHealth:
    """A ``RETIRED_LABELS`` agent that launchd STILL has loaded.

    C11 (ADR-580, RM-TRUTH-01): "Retired" means unloaded AND recorded —
    retired-but-loaded is a violation, not a silent state. This is a WARNING
    finding (advisory fleet hygiene, same severity class as fleet-parity
    drift), never CRITICAL: the agent itself may be running cleanly, the
    violation is that it is running AT ALL under a label this fleet declared
    superseded.
    """
    health = AgentHealth(label=label, category=CAT_ON_DEMAND)
    health.loaded = True
    health.pid = int(entry.get("pid") or 0)
    health.last_exit = entry.get("exit")
    health.status = WARNING
    health.issue = (
        "retired_but_loaded — label is in RETIRED_LABELS but launchctl still has it "
        f"loaded (owner: launchctl bootout gui/$(id -u)/{label})"
    )
    return health


# ===========================================================================
# Per-agent check
# ===========================================================================
def check_agent(label: str, plist: Optional[dict], parse_ok: bool,
                launchctl: Dict[str, dict], now: datetime,
                project_root: Path = _PROJECT_ROOT,
                data_dir: Optional[Path] = None,
                disabled: bool = False,
                boot_time: Optional[datetime] = None,
                receipts: Optional[Dict[str, Tuple[str, str]]] = None,
                calendar_tz=None,
                proc_uptime_s=None) -> AgentHealth:
    """Classify the health of a single agent. Fail-safe.

    ``boot_time`` — момент загрузки хоста (вход, а не окружение). ``None`` = НЕ
    ИЗМЕРЕНО ⇒ поблажки «ждёт первого запуска после перезагрузки» нет, и путь
    свежести прежний (fail-CLOSED). См. блок «Доказательство работы после
    перезагрузки».

    ``data_dir`` нужен ровно для ОДНОГО вопроса — отказа замка дневного цикла
    (см. ``judge_lock_refusal``). Не передан ⇒ вопрос считается НЕ ИЗМЕРЕННЫМ, и
    отказ краснит как раньше: подставлять сюда хостовый ``data/`` по умолчанию
    нельзя — спрошенная про песочницу проверка отвечала бы про рабочий Mac (та
    самая ошибка «сужу не то дерево, о котором спросили», цикл #173).
    """
    cat = classify_agent(plist)
    health = AgentHealth(label=label, category=cat)

    entry = launchctl.get(label)
    health.loaded = entry is not None
    if entry is not None:
        health.pid = int(entry.get("pid") or 0)
        health.last_exit = entry.get("exit")

    issues: List[str] = []

    # 1) Loaded into launchctl?
    # Only KeepAlive daemons and StartInterval guardians are expected to be
    # RESIDENT at this instant — for them, absence is a real fault. Calendar /
    # one-time agents (StartCalendarInterval + RunAtLoad:False) correctly EXIT
    # between scheduled runs; "not resident right now" is their normal idle state
    # and must NOT be CRITICAL. They are judged below by log freshness — i.e. did
    # they actually run within their schedule window (fail-CLOSED: a calendar job
    # whose log is stale past its window IS still flagged).
    if not health.loaded:
        if disabled:
            # Switched off on purpose (`launchctl disable`, survives reboot):
            # a measured, intended state — said out loud, never a fault.
            health.note = "intentionally disabled (launchctl disable)"
            return health
        if requires_residency(cat, plist):
            health.status = CRITICAL
            health.issue = "not loaded in launchctl"
            return health
        # Non-resident calendar/one-time agent: installed but idle between runs.
        # Fall through to the freshness check (does NOT short-circuit). With no
        # launchctl entry there is no PID/exit to read, so skip those checks.

    # 2) Malformed plist (loaded but config unparseable) → WARNING
    if not parse_ok:
        issues.append("malformed plist")
        health.status = _worst(health.status, WARNING)

    # 3) Non-zero last exit status — an agent whose LAST exit was a failure can
    # never be OK. The ONLY carve-out is an always-on server that is currently
    # running (PID != 0) whose last exit was a SIGNAL (negative code): launchctl
    # retains the previous exit even after a successful restart, so -15 (SIGTERM
    # from a clean stop/redeploy) would produce a false alarm while the process
    # is alive. A POSITIVE nonzero exit is a real crash of the previous
    # incarnation and stays visible as WARNING even when KeepAlive restarted it
    # (2026-08-05: telegram_bot last_exit=1 was reported OK — fail-OPEN).
    _server_alive = cat == CAT_ALWAYS_ON and health.pid != 0
    _clean_signal_restart = (
        _server_alive
        and isinstance(health.last_exit, int)
        and health.last_exit < 0
    )
    # 3a) Дневной цикл сообщает исход РАЗНЫМИ кодами (цикл #219). Одна цифра
    # `1` означала сразу «политика отказала как положено» и «цикл сломался»:
    # 13.08 агент висел в WARNING круглые сутки на исправной работе, и настоящая
    # авария в этом шуме была бы неотличима от нормы. Теперь код читается
    # словарём `cycle_exit` — ОДИН исход считается штатным (отказ политики), он
    # называется вслух в `note` и НЕ красит здоровье; все прочие ненулевые коды
    # краснят как прежде, но своими словами вместо голого `last_exit=N`.
    # Fail-CLOSED: словарь применяется ТОЛЬКО к метке дневного цикла — у другого
    # агента тройка означает что угодно, и молчать о ней нельзя.
    _cycle_exit_meaning = (
        describe_cycle_exit(health.last_exit)
        if label == CYCLE_AGENT_LABEL and isinstance(health.last_exit, int)
        else None
    )
    # 3b) Отказ замка (код 2) — единственный исход, который САМ ПО СЕБЕ не
    # говорит ничего (цикл #290, карточка `inbox-otkaz-zamka-tsikla-neotlichim-
    # ot-avarii`). Он штатен ровно тогда, когда трек за день всё-таки записан
    # ДРУГИМ прогоном, поэтому судится не цифрой, а фактом: отработал ли цикл в
    # своём окне. Не измерено ⇒ краснит как прежде (fail-CLOSED).
    _lock_refusal = (
        judge_lock_refusal(data_dir, now)
        if (label == CYCLE_AGENT_LABEL
            and health.last_exit == EXIT_LOCK_REFUSED
            and not _clean_signal_restart)
        else None
    )
    if (
        label == CYCLE_AGENT_LABEL
        and cycle_exit_by_design(health.last_exit)
        and not _clean_signal_restart
    ):
        health.note = f"last_exit={health.last_exit} — {_cycle_exit_meaning}"
    elif _lock_refusal is not None and _lock_refusal.state == REFUSAL_PROTECTED:
        # Защита сработала и трек записан: сказать вслух — да, красить — нет.
        health.note = (
            f"last_exit={health.last_exit} — {_cycle_exit_meaning}; "
            f"{_lock_refusal.words}"
        )
    # literal label: the exit-code verdict census resolves the consumer's label by its literal value
    elif (label == "com.spa.resource_guard" and health.last_exit == RESOURCE_GUARD_EXIT_WARN
          and not _clean_signal_restart):
        # ARB 27.10: у resource_guard код выхода — ВЕРДИКТ замера (0 OK · 1 WARN · 2 CRITICAL или не измерено).
        # Код 1 — измеренное предупреждение о ресурсах, а не сбой агента: статус WARNING СОХРАНЁН (предупреждение
        # видно), но причина названа своими словами, а не голым `last_exit=1` («агент упал»). Код 2 и прочие —
        # прежней веткой ниже. Словарь применяется только к этой метке (fail-CLOSED, как у дневного цикла).
        issues.append("ресурсы Мака: измерено WARN (память/своп) — код 1 по договору resource_guard, не сбой агента")
        health.status = _worst(health.status, WARNING)
    # literal label: the exit-code verdict census resolves the consumer's label by its literal value
    elif (label == "com.spa.rules_watchdog" and health.last_exit == RULES_WATCHDOG_EXIT_BREACH
          and not _clean_signal_restart
          and (_rules_breach := rules_breach_words(data_dir, now)) is not None):
        # Код 1 сторожа правил — вердикт «правило нарушено», а не сбой агента. Статус WARNING СОХРАНЁН,
        # `last_exit=1` в строке оставлен намеренно: по нему реестр проблем строит тот же ключ
        # (`exit_nonzero:1`), запись и карточка не раздваиваются. Новое — только имена правил.
        # Отчёт не измерен ⇒ прежняя ветка ниже (fail-CLOSED).
        issues.append(f"last_exit={health.last_exit} — вердикт сторожа правил, не сбой агента: {_rules_breach}")
        health.status = _worst(health.status, WARNING)
    elif health.last_exit not in (None, 0) and not _clean_signal_restart:
        _exit_text = (
            f"last_exit={health.last_exit}"
            if _cycle_exit_meaning is None
            else f"last_exit={health.last_exit} ({_cycle_exit_meaning})"
        )
        if _lock_refusal is not None:
            # Отказ, за которым НЕ стоит отработавший цикл (или это не измерено):
            # причина названа в самой строке, иначе владелец снова читает голую
            # цифру и гадает, что она значит.
            _exit_text = f"{_exit_text} — {_lock_refusal.words}"
        _uptime = None
        if _server_alive and proc_uptime_s is not None:
            try:
                _uptime = proc_uptime_s(health.pid)
            except Exception:  # noqa: BLE001 — не измерено, а не «давно работает»
                _uptime = None
        if _server_alive and _uptime is not None and _uptime >= PRIOR_CRASH_QUIET_AFTER_S:
            # Прошлый сбой, после которого процесс проработал ≥ 24 ч: назван пометкой,
            # а не тревогой. Решение 05.08 («сбой не прятать») цело: первые 24 ч это
            # WARNING, а время работы НЕ ИЗМЕРЕНО ⇒ WARNING как прежде (fail-CLOSED).
            health.note = (f"{_exit_text} — прошлый сбой; процесс после перезапуска "
                           f"работает {_uptime / 3600.0:.0f} ч без сбоев")
            sev = OK
        elif _server_alive:
            # crashed previously, KeepAlive brought it back → visible, not OK
            issues.append(f"{_exit_text} (prior crash; restarted)")
            sev = WARNING
        elif cat == CAT_ALWAYS_ON:
            # always-on server NOT running with a nonzero exit → crash → CRITICAL
            issues.append(_exit_text)
            sev = CRITICAL
        else:
            issues.append(_exit_text)
            sev = WARNING
        health.status = _worst(health.status, sev)

    # 4) Always-on servers: must have a live PID
    if cat == CAT_ALWAYS_ON:
        if health.pid == 0:
            issues.append("PID=0 (server down)")
            health.status = _worst(health.status, CRITICAL)
    elif cat in _FRESHNESS_THRESHOLD_MIN:
        # 5) Scheduled agents: log freshness. Judge by the *freshest* of ALL
        # candidate logs — the plist's stdout/stderr streams PLUS the migrated
        # wrapper log /tmp/spa_<name>.log and the legacy logs/<name>.log. After
        # the fleet migration the plist's .launchd.out/.err only carry the START
        # banner and lag the real run, while the wrapper writes the actual work
        # to /tmp/spa_<name>.log — judging by the freshest avoids false "stale".
        logps = candidate_log_paths(label, plist, project_root)
        age = freshest_log_age_minutes(logps, now)
        health.log_age_min = age
        threshold = (
            weekly_freshness_threshold_min(plist)
            if cat == CAT_WEEKLY
            else _FRESHNESS_THRESHOLD_MIN[cat]
        )
        window = first_run_window_min(plist, threshold)
        since_boot = (
            (now - boot_time).total_seconds() / 60.0 if boot_time is not None else None
        )
        if since_boot is not None and since_boot < 0:
            since_boot = None  # загрузка «в будущем» — часы врут, поблажки нет
        due = first_run_due(plist, boot_time, threshold, calendar_tz) \
            if since_boot is not None else None
        if due is not None:
            # Окно = от загрузки до срока ИЗ РАСПИСАНИЯ (календарь — ближайшее
            # срабатывание после загрузки, а не бюджет категории).
            window = max((due - boot_time).total_seconds() / 60.0, 0.0)
        receipt = read_success_receipt(label, data_dir, now, receipts)
        # Свидетельств работы ПОСЛЕ загрузки нет: лога нет вовсе, или свежайший
        # из логов старше самой загрузки (domigration logs/<x>.log, 26.06) и при
        # этом не укладывается в бюджет.
        _no_evidence_since_boot = (
            since_boot is not None
            and (age is None or (age > since_boot and age > threshold))
        )
        if receipt.state == RECEIPT_MEASURED:
            _judge_by_receipt(health, issues, receipt, age, threshold, window,
                              since_boot)
            if health.evidence == EVIDENCE_AWAITING_FIRST_RUN and due is not None:
                health.due_by = _iso_z(due)
                health.note += f"; срок первого запуска {health.due_by}"
        elif receipt.state == RECEIPT_UNREADABLE:
            # Квитанция объявлена, а прочитать нельзя: о работе агента мы НЕ
            # ЗНАЕМ. Не OK (это было бы угадывание) и не CRITICAL по умолчанию
            # (это была бы тревога из-за собственного незнания) — инв. #17.
            health.evidence = EVIDENCE_NOT_VERIFIED
            issues.append(f"success receipt unreadable ({receipt.reason}) — NOT VERIFIED")
            health.status = _worst(health.status, WARNING)
        elif not logps:
            # no log configured — can't assess freshness, leave as-is
            pass
        elif _no_evidence_since_boot:
            if due is not None:
                health.due_by = _iso_z(due)
            if since_boot <= window:
                # Первый плановый срок после загрузки ещё не наступил: ничего не
                # просрочено. Говорим вслух, проблемой не считаем — но со СРОКОМ.
                health.evidence = EVIDENCE_AWAITING_FIRST_RUN
                health.note = (
                    f"ждёт первого планового запуска после перезагрузки: загрузка "
                    f"{_fmt_age(since_boot)} назад, окно {_fmt_age(window)}"
                    + (f"; срок {health.due_by}" if health.due_by else "")
                )
            else:
                # Срок после загрузки прошёл, а свидетельства работы нет —
                # настоящий пропуск планового запуска; срок назван в строке.
                # (Начало строки стабильно — по нему `problem_store` строит код
                # причины; дата идёт после 40-го знака.)
                issues.append(
                    f"no run since reboot {_fmt_age(since_boot)} (>{_fmt_age(window)})"
                    + (f" — missed first scheduled run due by {health.due_by}"
                       if health.due_by else ""))
                health.status = _worst(
                    health.status, CRITICAL if since_boot > 2 * window else WARNING)
        elif age is None:
            # No log file. For a RESIDENT guardian (high/mid-freq agent launchd
            # keeps loaded) this means it has never produced output → CRITICAL.
            # For a non-resident calendar/one-time agent, a missing log is
            # ambiguous: it may simply not have fired yet within its window, or
            # its log (often /tmp) was wiped on reboot — we cannot prove a real
            # outage, so it is an advisory WARNING (fail-closed but not a false
            # CRITICAL). A calendar agent with a STALE log past its window is
            # still flagged below — a genuine missed run is NOT masked.
            issues.append("log missing (never ran?)")
            if requires_residency(cat, plist):
                health.status = _worst(health.status, CRITICAL)
            else:
                health.status = _worst(health.status, WARNING)
        elif age > 2 * threshold:
            issues.append(f"log stale {_fmt_age(age)} (>{_fmt_age(2*threshold)})")
            health.status = _worst(health.status, CRITICAL)
        elif age > threshold:
            issues.append(f"log stale {_fmt_age(age)} (>{_fmt_age(threshold)})")
            health.status = _worst(health.status, WARNING)
    # CAT_ON_DEMAND: only loaded + exit checks above.

    health.issue = "; ".join(issues)
    return health


def _judge_by_receipt(health: AgentHealth, issues: List[str], receipt: ReceiptReading,
                      log_age: Optional[float], threshold: float, window: float,
                      since_boot: Optional[float]) -> None:
    """Вердикт свежести по КВИТАНЦИИ успешного выполнения (а не по логу).

    Квитанция главнее лога в обе стороны: свежая квитанция снимает «110 дней без
    работы», выведенные из старого logs/<x>.log; несвежая квитанция краснит даже
    при свежем логе и живом PID — процесс, который пишет в лог и не доходит до
    результата, работой не считается.
    """
    r_age = receipt.age_min
    if r_age is None or r_age < -CLOCK_SKEW_H * 60.0:
        health.evidence = EVIDENCE_NOT_VERIFIED
        issues.append(
            f"success receipt unreadable ({receipt.source} stamp in the FUTURE) "
            "— NOT VERIFIED")
        health.status = _worst(health.status, WARNING)
        return
    health.evidence = EVIDENCE_RECEIPT
    if r_age <= threshold:
        if log_age is None or log_age > threshold:
            where = "не найден" if log_age is None else f"старый ({_fmt_age(log_age)})"
            health.note = (
                f"журнал {where}, но квитанция успешного выполнения {receipt.source} "
                f"свежая ({_fmt_age(max(r_age, 0.0))} назад)")
        return
    # Квитанция несвежая. Была ли она свежей в момент загрузки, а окно после
    # загрузки ещё не прошло? Тогда агент просто не дошёл до первого срока.
    if since_boot is not None and since_boot <= window and r_age - since_boot <= threshold:
        health.evidence = EVIDENCE_AWAITING_FIRST_RUN
        health.note = (
            f"ждёт первого планового запуска после перезагрузки: загрузка "
            f"{_fmt_age(since_boot)} назад, окно {_fmt_age(window)}; последний "
            f"успех {_fmt_age(r_age)} назад ({receipt.source})")
        return
    if health.pid:
        issues.append(
            f"running (pid {health.pid}) but no successful result for "
            f"{_fmt_age(r_age)} (>{_fmt_age(threshold)})")
    else:
        issues.append(
            f"no successful result for {_fmt_age(r_age)} (>{_fmt_age(threshold)}; "
            f"receipt {receipt.source})")
    health.status = _worst(health.status, CRITICAL if r_age > 2 * threshold else WARNING)


def _fmt_age(minutes: float) -> str:
    """Human-friendly age: '25min' / '3.1h' / '1.2d'."""
    if minutes < 90:
        return f"{round(minutes)}min"
    hours = minutes / 60.0
    if hours < 36:
        return f"{hours:.1f}h"
    return f"{hours/24.0:.1f}d"


# ===========================================================================
# System-state checks
# ===========================================================================
def _load_json(data_dir: Path, *names: str) -> Optional[dict]:
    """Load the first existing JSON among ``names`` from data_dir. None if none."""
    for name in names:
        p = Path(data_dir) / name
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError) as exc:
                log.warning("failed to read %s: %s", p, exc)
                return None
    return None


def check_system(data_dir: Path, now: datetime,
                 autopush_log: str = _AUTOPUSH_LOG,
                 code_freshness: Optional[Callable[[], dict]] = None,
                 pid_alive: Optional[Callable[[int], Optional[bool]]] = None,
                 ) -> Tuple[dict, str, List[str]]:
    """Run system-state checks. Returns (system_checks, status, issue_lines)."""
    checks: dict = {
        "cycle_freshness_h": None,
        "equity_last_update_h": None,
        "portfolio_health_score": None,
        "critical_flags": 0,
        # Состояние стоп-крана (добавлено 10.08). Замер: он был включён 13 часов,
        # торговля стояла, а сторож показывал critical_flags=0 — молчал ровно о самом
        # серьёзном событии в системе. Путь уведомления чинили 07.08, но только для
        # срабатывания ВНУТРИ цикла; здесь защёлку поставил другой агент, и этот путь
        # остался немым.
        "kill_switch_active": None,
        "kill_switch_reason": None,
        "kill_switch_age_h": None,
        "autopush_lag_h": None,
        "track_fresh": None,
        "track_age_h": None,
        "resilience_posture": None,
        "resilience_age_h": None,
    }
    status = OK
    issues: List[str] = []

    # --- equity curve freshness ---
    equity = _load_json(data_dir, "equity_curve_daily.json")
    if equity:
        ts = equity.get("generated_at")
        if not ts:
            daily = equity.get("daily") or []
            if daily and isinstance(daily[-1], dict):
                ts = daily[-1].get("date")
        h = _hours_since(ts, now)
        checks["equity_last_update_h"] = round(h, 2) if h is not None else None
        if _is_future(h):
            # Отметка трека впереди наших часов: молчать здесь = погасить
            # CRITICAL о протухшем треке чужой поломкой часов. Строгость та же,
            # что у ветви «протух»: скрыт ровно тот сигнал, который она держит.
            issues.append(_future_words("equity_curve", h))
            status = _worst(status, CRITICAL)
        elif h is not None and h > EQUITY_STALE_H:
            issues.append(f"equity_curve stale {h:.1f}h (>{EQUITY_STALE_H:.0f}h)")
            status = _worst(status, CRITICAL)

    # --- cycle freshness (cycle_status.json | cycle_health.json | paper_trading_status.json) ---
    # Отметку читает ОДИН помощник — тот же, которым судит отказ замка
    # (`judge_lock_refusal`): два выражения об одном факте разошлись бы молча.
    ts = _cycle_last_run_ts(data_dir)
    if ts is not None:
        h = _hours_since(ts, now)
        checks["cycle_freshness_h"] = round(h, 2) if h is not None else None
        if _is_future(h):
            # То же для цикла — и ровно тот же вывод, к какому пришёл
            # `judge_lock_refusal` (`REFUSAL_UNCHECKED`): отметка из будущего
            # доказательством отработавшего цикла быть не может.
            issues.append(_future_words("daily cycle", h))
            status = _worst(status, CRITICAL)
        elif h is not None and h > CYCLE_STALE_H:
            issues.append(f"daily cycle stale {h:.1f}h (>{CYCLE_STALE_H:.0f}h)")
            status = _worst(status, CRITICAL)

    # --- track-accrual SLA (the one thing that matters: the honest go-live track
    # accruing a fresh EVIDENCED bar daily). Uses the shared track_freshness gate
    # so the API health endpoint and this monitor agree. Fail-CLOSED: an
    # unreadable track is stale, not silently healthy. The stable issue string is
    # deduped by should_alert() → one debounced alert, not one per run. ---
    # Only assessed when a real track surface is present — i.e. the equity-curve
    # file carries a ``daily`` bar series (the production host always does). When
    # there is no bar series there is nothing accruing to alert on here (file
    # absence / a bare generated_at file are handled by the equity/cycle
    # freshness checks above and existing fixtures), so we skip rather than
    # double-flag. When a ``daily`` series IS present, this is fail-CLOSED:
    # empty / no-evidenced-bar / stale → degraded → CRITICAL alert.
    _equity_for_track = _load_json(data_dir, "equity_curve_daily.json")
    if isinstance(_equity_for_track, dict) and isinstance(
        _equity_for_track.get("daily"), list
    ):
        try:
            from spa_core.paper_trading.track_freshness import (
                check_track_freshness,
            )

            track = check_track_freshness(data_dir, now=now, sla_hours=TRACK_SLA_H)
            checks["track_fresh"] = bool(track.get("track_fresh"))
            checks["track_age_h"] = track.get("age_hours")
            if not track.get("track_fresh"):
                age = track.get("age_hours")
                if age is None:
                    issues.append(
                        f"track accrual STALE: {track.get('reason', 'unreadable')} "
                        f"(>{TRACK_SLA_H:.0f}h SLA)"
                    )
                else:
                    issues.append(
                        f"track accrual STALE: newest evidenced bar {age:.1f}h old "
                        f"(>{TRACK_SLA_H:.0f}h SLA)"
                    )
                # Advisory WARNING (not CRITICAL): the stale-track issue is a
                # STABLE string, so should_alert() fires it exactly ONCE (deduped
                # against the prior agent_health.json) rather than every run. The
                # daily cycle / equity-curve CRITICAL checks above still catch a
                # truly dead cycle; this is the focused, debounced track-SLA signal.
                status = _worst(status, WARNING)
        except Exception as exc:  # noqa: BLE001 — never let the gate blind the monitor
            log.warning("track freshness check failed: %s", exc)
            checks["track_fresh"] = False
            issues.append("track accrual STALE: freshness check error (fail-closed)")
            status = _worst(status, WARNING)

    # --- portfolio health score ---
    ph = _load_json(data_dir, "portfolio_health.json")
    if ph:
        # Read the ACTUAL key the writer emits via the one shared helper both
        # monitors use (N8): health_score → score → … precedence.
        score = _read_portfolio_health_score(ph)
        if isinstance(score, (int, float)):
            checks["portfolio_health_score"] = round(float(score), 1)
            if score < PORTFOLIO_HEALTH_FLOOR:
                issues.append(f"portfolio_health {score:.1f}/100 (<{PORTFOLIO_HEALTH_FLOOR:.0f})")
                status = _worst(status, WARNING)

    # --- red flags (market intel — advisory unless a HELD protocol is hit) ---
    # A red flag concerns an EXTERNAL protocol's market conditions, not the health
    # of SPA's own agents. It drives SYSTEM status to CRITICAL only when it hits a
    # protocol we actually hold. Flags on protocols we don't hold — or from
    # fallback/bootstrap data (live feed down) — are surfaced at WARNING (advisory).
    rf = _load_json(data_dir, "red_flags.json")
    if rf:
        flags = rf.get("red_flags") or rf.get("flags") or []
        crit_flags = [
            f for f in flags
            if isinstance(f, dict)
            and _is_critical_severity(f.get("severity"))
        ]
        if crit_flags:
            pos = _load_json(data_dir, "current_positions.json") or {}
            held = {str(k).lower() for k in (pos.get("positions") or {})}
            fallback = bool(rf.get("fallback_used"))

            def _hits_held(flag: dict) -> bool:
                proto = str(flag.get("protocol", "")).lower().replace("-", "_")
                return any(h and (h in proto or proto in h) for h in held)

            held_crit = [] if fallback else [f for f in crit_flags if _hits_held(f)]
            advisory = len(crit_flags) - len(held_crit)
            # Only HELD-protocol flags are true system criticals. critical_flags
            # feeds critical_count, which must stay 0 ⟺ overall != CRITICAL.
            checks["critical_flags"] = len(held_crit)
            checks["advisory_flags"] = advisory
            if held_crit:
                issues.append(f"{len(held_crit)} CRITICAL red flag(s) on HELD protocols")
                status = _worst(status, CRITICAL)
            if advisory > 0:
                # Advisory ONLY: red flags on EXTERNAL (non-held) protocols — or
                # from fallback/bootstrap data — are market intel, NOT a fault in
                # SPA's own agents. They must NOT escalate the overall health
                # status (that produced false WARNING on a fully-healthy fleet).
                # Recorded for visibility (checks["advisory_flags"] + this note)
                # but deliberately kept OUT of the status-driving `issues` list.
                checks["advisory_note"] = (
                    f"{advisory} red flag(s) on external protocols "
                    f"(advisory, non-escalating)"
                )
        else:
            checks["critical_flags"] = 0

    # --- autopush lag ---
    age = file_age_minutes(autopush_log, now)
    if age is not None:
        lag_h = age / 60.0
        checks["autopush_lag_h"] = round(lag_h, 2)
        if lag_h > AUTOPUSH_LAG_H:
            issues.append(f"autopush lag {lag_h:.1f}h (>{AUTOPUSH_LAG_H:.0f}h)")
            status = _worst(status, WARNING)

    # --- resilience DR posture (Q1-10) ---
    # resilience_status.py rolls up offsite-copy + restore + fleet drills into one
    # posture. A stale rollup (com.spa.resilience not running) or a non-OK posture
    # (a drill failed / offsite unverified) is a rotting DR guarantee — surface it
    # as an advisory WARNING so a decaying posture pages rather than sitting silent
    # in a JSON nobody reads. Advisory (WARNING, not CRITICAL): DR is not the
    # money-path; the track/kill checks above own criticality. Only assessed when
    # the file is present (like the checks above) so sandbox/CI fixtures without a
    # resilience_status.json are not falsely flagged; a truly missing posture on the
    # prod host is caught by the per-agent freshness check for com.spa.resilience.
    res = _load_json(data_dir, "resilience_status.json")
    if res:
        rts = res.get("generated_at")
        rh = _hours_since(rts, now)
        checks["resilience_age_h"] = round(rh, 2) if rh is not None else None
        posture = (str(res.get("overall")).upper() if res.get("overall") else None)
        checks["resilience_posture"] = posture
        if _is_future(rh):
            # Advisory, как и соседняя ветвь «протухло»: DR — не money-path.
            # Но сказать надо: «свежо» и «мерить нечем» — разные ответы.
            issues.append(_future_words("resilience posture", rh))
            status = _worst(status, WARNING)
        elif rh is not None and rh > RESILIENCE_STALE_H:
            issues.append(
                f"resilience posture stale {rh:.1f}h (>{RESILIENCE_STALE_H:.0f}h) "
                "— DR proof-chain not fresh"
            )
            status = _worst(status, WARNING)
        elif posture == _RESILIENCE_SAME_HOST:
            # F9 (ADR-580 §C10 REVIEW_1): by construction (`resilience_status.build_posture`),
            # overall == SAME_HOST only when EVERY drill/offsite PROOF already passed —
            # the one and only thing missing is a truly remote destination. The old wording
            # here ("DR drill/offsite not passing") was simply FALSE in this branch: it told
            # the owner drills were failing when they were not. SAME_HOST is its own honest
            # state (local backup survives file corruption, not losing this one Mac mini),
            # never collapsed into the generic "proof failing" message.
            issues.append(
                "resilience posture SAME_HOST (offsite copy lives on the SAME host — "
                "drills ARE passing; losing this Mac mini loses the backup too)"
            )
            status = _worst(status, WARNING)
        elif posture and posture != OK:
            issues.append(f"resilience posture {posture} (DR drill/offsite not passing)")
            status = _worst(status, WARNING)

    # --- fleet parity drift (Q3-2) ---
    # fleet_parity_check compares the installer's DECLARED fleet vs the on-disk plists vs
    # RETIRED_LABELS (and, on the prod host, the live launchctl set). A DRIFT — a retired
    # label still installed (revival / Telegram-409 flood hazard), an orphan plist nobody
    # installs, a declared label with no plist, or a declared agent not running — currently
    # writes a JSON nobody is paged on. Surface it as an advisory WARNING (fleet hygiene is
    # not the money-path; the track/kill checks own criticality). Only assessed when present
    # so sandbox/CI fixtures without the file are not falsely flagged.
    fp = _load_json(data_dir, "fleet_parity.json")
    if fp:
        fh = _hours_since(fp.get("generated_at") or fp.get("ts"), now)
        checks["fleet_parity_age_h"] = round(fh, 2) if fh is not None else None
        fp_status = str(fp.get("status")).upper() if fp.get("status") else None
        checks["fleet_parity_status"] = fp_status
        if _is_future(fh):
            issues.append(_future_words("fleet parity", fh))
            status = _worst(status, WARNING)
        elif fh is not None and fh > FLEET_PARITY_STALE_H:
            issues.append(
                f"fleet parity stale {fh:.1f}h (>{FLEET_PARITY_STALE_H:.0f}h) — drift guard not re-run"
            )
            status = _worst(status, WARNING)
        elif fp_status == "DRIFT":
            classes = []
            for k, lbl in (("retired_but_installed", "retired-still-installed"),
                           ("orphan_plist_not_declared", "orphan-plist"),
                           ("broken_declared_no_plist", "declared-no-plist")):
                n = len(fp.get(k) or [])
                if n:
                    classes.append(f"{n} {lbl}")
            live = fp.get("live") or {}
            dnr = len(live.get("declared_not_running") or [])
            if dnr:
                classes.append(f"{dnr} declared-not-running")
            issues.append("fleet parity DRIFT (" + ", ".join(classes or ["see fleet_parity.json"]) + ")")
            status = _worst(status, WARNING)

    # --- tournament data-trust (6mo-M2 #16) ---
    # data_trust_monitor watches the tournament trustworthy flags + promotion counter. The expected
    # state today is OK (trustworthy=False, total_promotions=0). An ALERT means either the data-trust
    # claim flipped True or a strategy was promoted on untrusted data — a human-review event, surfaced
    # here as an advisory WARNING so it pages rather than sitting silent in a JSON nobody reads.
    # Advisory (WARNING, not CRITICAL): the tournament is research-only and never gates live allocation.
    # Only assessed when present (sandbox/CI fixtures without the file are not falsely flagged).
    dt = _load_json(data_dir, "data_trust_status.json")
    if dt:
        dt_status = str(dt.get("status")).upper() if dt.get("status") else None
        checks["data_trust_status"] = dt_status
        if dt_status == "ALERT":
            why = "; ".join(dt.get("reasons") or []) or "tournament data-trust ALERT"
            issues.append(f"tournament data-trust ALERT — {why} (human review)")
            status = _worst(status, WARNING)

    # --- capital efficiency (Q1-13, owner-flagged 2026-07-12) ---
    # capital_efficiency guard flags LAZY idle cash — deployable T1/T2 headroom left at 0% beyond the
    # min-cash floor — the class of silent under-earning that previously had NO check anywhere. Advisory
    # WARNING (capital efficiency is not the money-path safety plane; the track/kill checks own
    # criticality). STRUCTURAL cash (caps genuinely exhausted) is verdict OK and never flagged. Only
    # assessed when present so sandbox/CI fixtures without the file are not falsely flagged; the guard's
    # own verdict is fail-CLOSED (idle book + unreadable feed → UNKNOWN → still surfaced).
    ce = _load_json(data_dir, "capital_efficiency.json")
    if ce:
        ce_verdict = str(ce.get("verdict")).upper() if ce.get("verdict") else None
        checks["capital_efficiency"] = ce_verdict
        checks["capital_idle_excess_pct"] = ce.get("idle_excess_pct")
        # Y2 (ADR-055): when the cycle's cash attribution exists, surface it so the
        # verdict is auditable here (EXPLAINED = cash is a logged decision, no issue;
        # LAZY = the UNEXPLAINED remainder specifically, not gross idle).
        if ce.get("attribution_status") is not None:
            checks["capital_cash_attribution"] = ce.get("attribution_status")
            checks["capital_cash_unexplained_pct"] = ce.get("cash_unexplained_pct")
        if ce_verdict == "WARNING":
            fb = ce.get("forgone_yield_bps_est")
            unexpl = ce.get("cash_unexplained_pct")
            if isinstance(unexpl, (int, float)):
                issues.append(
                    "capital-efficiency LAZY: {:.1f}% of capital idle UNEXPLAINED "
                    "after attribution{} (fundable headroom left unused)".format(
                        unexpl, f" — ~{fb}bps/yr forgone" if fb else "",
                    )
                )
            else:
                issues.append(
                    "capital-efficiency LAZY: {:.0f}% deployable capital idle at 0%{} "
                    "(allocator left safe headroom unused)".format(
                        (observed_number(ce, "deployable_now_pct") or 0) * 100,
                        f" — ~{fb}bps/yr forgone" if fb else "",
                    )
                )
            status = _worst(status, WARNING)
        elif ce_verdict == "UNKNOWN":
            issues.append("capital-efficiency UNKNOWN (idle book, feed unreadable — fail-closed)")
            status = _worst(status, WARNING)

    # --- застрявший замок дневного цикла (цикл #164) ---
    # Единственный вопрос, на который здесь до сих пор не отвечал НИКТО: замок цикла
    # держит труп? Соседние проверки его не закрывают и не могут: cycle-freshness
    # молчит, пока цикл отработал хоть раз за сутки (08.08 он отработал в 09:52 — и
    # тут же встал на 68 минут отказов), а `last_exit=2` у агента одинаков и для
    # «вежливо отказал, защищая трек», и для «упал». Сторож ничего не чинит: правка
    # самого замка — money-path и ждёт владельца
    # (`owner-decision-zamok-dnevnogo-tsikla-ne-sprashivaet-zhi`).
    # CRITICAL здесь безопасен: потребителей `system_issues` у kill-switch /
    # threat_reactor нет (проверено grep'ом), self_heal читает из этого модуля
    # только общие помощники, а не вердикт — эскалация отчётности, капитал не двигает.
    # ЖИВОСТЬ ДЕРЖАТЕЛЯ — ВХОД, А НЕ ОКРУЖЕНИЕ (цикл #343). `check_cycle_lock`
    # принимал `pid_alive=` с рождения, а эта проводка — нет, и потому её
    # проверка спрашивала НАСТОЯЩУЮ ОС. Литеральный pid в фикстуре означает
    # «мёртв» ровно до того дня, когда счётчик процессов дойдёт до этого номера:
    # 22.08 pid 98535 из дословного слепка аварии 08.08 оказался занят живым
    # `siriactionsd`, сторож честно ответил `held_alive`, и проверка проводки
    # покраснела на СОСТОЯНИИ ХОСТА при неизменном коде (тот же sha прошёл в
    # 08:34 и упал в 10:00). Приём тот же, что уже применён к часам (`now=`) и к
    # бюджету свежести (#342): вход по умолчанию `None` = спрашивать ОС, как и
    # прежде, — в проде поведение не меняется ни на шаг.
    lock_verdict = (check_cycle_lock(data_dir, now) if pid_alive is None
                    else check_cycle_lock(data_dir, now, pid_alive=pid_alive))
    checks["cycle_lock_state"] = lock_verdict.state
    checks["cycle_lock_refusals"] = lock_verdict.refusals_since_lock
    if lock_verdict.issue:
        issues.append(lock_verdict.issue)
        status = _worst(status, lock_verdict.severity)

    # --- исполняет ли живой долгожитель код из дерева (цикл #177) ------------
    # ЧЕТВЁРТЫЙ вопрос доставки. Соседи его не закрывают и не могут:
    # `deployment_drift` смотрит на ДЕРЕВО, `deployment_acceptance` — на
    # способность СТАРТОВАТЬ, а этот монитор двумя строками выше — на то, что
    # агент жив. Процесс с `KeepAlive` живёт неделями и держит в памяти код,
    # набранный при старте: 08.08 владелец видел старый Телеграм через сутки
    # после доставки кнопок, и ни один сторож этого не сказал.
    #
    # ПОЧЕМУ ТОЛЬКО ДЛЯ СВОЕГО data_dir. Проверка меряет ХОСТ (launchd + ps), а
    # не каталог: спрошенная про песочницу, она всё равно отвечала бы про
    # рабочий Mac — ровно та ошибка «сужу не то дерево, о котором спросили»,
    # которую закрывал цикл #173. Поэтому хост меряется, только когда спросили
    # про хостовый `data/`; иначе поле остаётся `None` = НЕ ИЗМЕРЕНО (не ноль:
    # ноль читался бы как «несвежих нет»).
    checks["stale_code_agents"] = None
    _asked_about_host = False
    try:
        _asked_about_host = Path(data_dir).resolve() == _DEFAULT_DATA_DIR.resolve()
    except OSError:
        _asked_about_host = False
    if code_freshness is not None or _asked_about_host:
        try:
            from spa_core.monitoring.agent_code_freshness import (
                check_agent_code_freshness,
            )
            doc = (code_freshness or check_agent_code_freshness)()
            checks["stale_code_agents"] = doc.get("stale_count")
            for line in doc.get("issues", []) or []:
                issues.append(line)
            status = _worst(status, doc.get("status", OK))
        except Exception as exc:  # noqa: BLE001 — fail-CLOSED, не тихий пропуск
            log.warning("agent_code_freshness check failed: %s", exc)
            issues.append(
                "agent_code_freshness UNCHECKED: проверка свежести исполняемого "
                "кода упала ({}) — это не «код свежий»".format(type(exc).__name__))
            status = _worst(status, WARNING)

    # --- есть ли у ОСТАНОВКИ путь вверх (цикл #195) -------------------------
    # ПЯТЫЙ вопрос, и снова ничей: соседи меряют, живы ли агенты, сходил ли цикл
    # и способен ли флот стартовать, — но не то, ЖДЁТ ЛИ система человека. 10.08
    # прод встал в 00:52 UTC, а вопрос владельцу, без которого его не поднять,
    # ушёл в 12:23 — одиннадцать с половиной часов простоя, которых не измерял
    # никто. Проверка привязана к data_dir (а не к хосту), поэтому безопасна и
    # для песочницы: карточки она ищет рядом с тем же деревом.
    checks["owner_pending_count"] = None
    checks["owner_pending_oldest_h"] = None
    try:
        from spa_core.monitoring.owner_decision_pending import (
            check_pending_owner_decisions,
        )
        pending_doc = check_pending_owner_decisions(now=now, data_dir=data_dir)
        checks["owner_pending_count"] = pending_doc.get("pending_count")
        checks["owner_pending_oldest_h"] = pending_doc.get("oldest_pending_age_h")
        for line in pending_doc.get("issues", []) or []:
            issues.append(line)
        status = _worst(status, pending_doc.get("status", OK))
    except Exception as exc:  # noqa: BLE001 — fail-CLOSED, не тихий пропуск
        log.warning("owner_decision_pending check failed: %s", exc)
        issues.append(
            "owner_decision_pending UNCHECKED: проверка «есть ли у остановки путь "
            "вверх» упала ({}) — это не «путь есть»".format(type(exc).__name__))
        status = _worst(status, WARNING)

    # --- отметки ИЗ БУДУЩЕГО (C3(d)/C8(d) ADR-580, инцидент INC-1) ----------
    # G97-зонд в одноразовом дереве один раз УЖЕ увёл запись в прод:
    # `owner_decision_pending.json` получил `generated_at: 2041-11-23` — якорь
    # инъекции зонда — и простоял так 33 минуты, пока этот же монитор не
    # перезаписал файл следующим циклом. Никто из соседей не умел ЭТО заметить:
    # возраст файла (`file_age_minutes`) смотрит в прошлое, а отметка была из
    # будущего. Чтение read-only (`future_stamp_detector`), три исхода (инв. #17).
    checks["future_stamp_count"] = None
    try:
        from spa_core.monitoring.future_stamp_detector import (
            CORRUPT as _FS_CORRUPT,
            OWNER_CONTROL_FILES as _FS_OWNER_CONTROL_FILES,
            UNCHECKED as _FS_UNCHECKED,
            scan_data_dir as _scan_future_stamps,
        )
        # Область OWNER_CONTROL_HEALTH только (C3 ADR-580) — именно эти файлы, не весь
        # `data_dir`: у `equity_curve_daily.json`/`resilience_status.json`/`fleet_parity.json`
        # уже есть СВОЙ допуск (`CLOCK_SKEW_H` ниже и выше по этой же функции), и второй,
        # более строгий вердикт по тому же факту был бы вторым источником правды (C1).
        fs_doc = _scan_future_stamps(data_dir, now=now, filenames=list(_FS_OWNER_CONTROL_FILES))
        checks["future_stamp_count"] = len(fs_doc.get("corrupt") or [])
        if fs_doc.get("status") == _FS_CORRUPT:
            names = ", ".join(c.get("path", "?") for c in (fs_doc.get("corrupt") or [])[:5])
            issues.append(
                f"ОТМЕТКА ИЗ БУДУЩЕГО: {checks['future_stamp_count']} артефакт(ов) с "
                f"отметкой впереди часов больше чем на {fs_doc.get('skew_minutes')} мин "
                f"({names}) — это ровно форма INC-1 (запись из песочницы ушла в прод)")
            status = _worst(status, CRITICAL)
            checks["critical_flags"] = int(checks.get("critical_flags") or 0) + 1
        elif fs_doc.get("status") == _FS_UNCHECKED:
            checks["future_stamp_count"] = None
            log.info("future_stamp_detector UNCHECKED: %s", fs_doc.get("reason"))
    except Exception as exc:  # noqa: BLE001 — fail-CLOSED, не тихий пропуск
        log.warning("future_stamp_detector check failed: %s", exc)
        issues.append(
            "future_stamp_detector UNCHECKED: проверка отметок из будущего упала "
            "({}) — это не «отметок из будущего нет»".format(type(exc).__name__))
        status = _worst(status, WARNING)

    # Стоп-кран — ФАКТ С ДИСКА, а не мнение других проверок. Файл-защёлка существует
    # ⇒ капитал не размещается, и это критично независимо от остального.
    # Считается последним, чтобы не зависеть от порядка предыдущих проверок.
    try:
        _ks = Path(data_dir) / "kill_switch_active.json"
        if _ks.is_file():
            try:
                _kd = json.loads(_ks.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                _kd = {}
            checks["kill_switch_active"] = True
            checks["kill_switch_reason"] = str(_kd.get("reason") or "причина не записана")
            # Время — ВХОД, а не окружение (`.claude/rules/deployment.md`): берём `now`,
            # который функция уже принимает, иначе тест про возраст стал бы бомбой.
            _age = now - datetime.fromtimestamp(_ks.stat().st_mtime, timezone.utc)
            checks["kill_switch_age_h"] = round(_age.total_seconds() / 3600.0, 2)
            checks["critical_flags"] = int(checks.get("critical_flags") or 0) + 1
            issues.append(
                f"СТОП-КРАН ВКЛЮЧЁН {checks['kill_switch_age_h']}ч назад — торговля "
                f"остановлена: {checks['kill_switch_reason']}")
            status = "CRITICAL"
        else:
            checks["kill_switch_active"] = False
    except Exception as exc:  # noqa: BLE001
        # «Не смогли посмотреть» ≠ «выключен»: остаётся None (UNCHECKED).
        log.warning("kill-switch state unreadable (%s)", exc)

    return checks, status, issues


# ===========================================================================
# Report assembly
# ===========================================================================
def build_report(agents: List[AgentHealth], system_checks: dict,
                 system_status: str, system_issues: List[str],
                 now: datetime) -> dict:
    healthy = sum(1 for a in agents if a.status == OK)
    warning = sum(1 for a in agents if a.status == WARNING)
    # agent-level criticals + system-level critical_flags — maintains invariant:
    # critical_count == 0  ⟺  overall_status != CRITICAL
    critical = (sum(1 for a in agents if a.status == CRITICAL)
                + system_checks.get("critical_flags", 0))

    overall = _worst(system_status, *[a.status for a in agents]) if agents else system_status

    return {
        "timestamp": now.isoformat(),
        # Self-describing freshness contract: consumers (and load_report) judge
        # snapshot age against THIS, so a dead monitor can never keep serving
        # yesterday's "healthy 69/69" as if it were current.
        "cadence_minutes": SNAPSHOT_CADENCE_MIN,
        "stale_after_minutes": SNAPSHOT_STALE_MIN,
        "overall_status": overall,
        "healthy_count": healthy,
        "warning_count": warning,
        "critical_count": critical,
        "total_agents": len(agents),
        "agents": [a.to_dict() for a in agents],
        "system_checks": system_checks,
        "system_issues": system_issues,
    }


# ===========================================================================
# Mass simultaneous failure (WAKE_STORM)
# ===========================================================================
def detect_wake_storm(agents: List[AgentHealth],
                      min_agents: int = WAKE_STORM_MIN_AGENTS) -> Optional[dict]:
    """Detect a mass simultaneous agent failure.

    N (>= ``min_agents``) agents carrying a nonzero last exit at the same time
    is a fleet-level event (host wake storm / broken deploy / stripped exec
    bits), not N independent WARNINGs — per-agent rollup alone under-reports it
    (2026-08-04: 67/69 dead for 5h; 2026-08-05 07:00Z: 39 fell in one minute).

    Only counts agents that are actually flagged (status != OK) with a nonzero
    exit code — an alive KeepAlive server whose previous incarnation was
    SIGTERM'd is not part of a storm. Returns None when below threshold.
    """
    failed = [
        a for a in agents
        if a.status != OK and a.last_exit not in (None, 0)
    ]
    if len(failed) < max(1, int(min_agents)):
        return None
    # Best-effort simultaneity evidence: cluster the freshest-log ages (minutes)
    # of the failed agents into 15-min buckets; the biggest bucket approximates
    # the common failure timestamp.
    buckets: Dict[int, int] = {}
    for a in failed:
        if a.log_age_min is not None:
            buckets[int(a.log_age_min // 15)] = buckets.get(int(a.log_age_min // 15), 0) + 1
    cluster = max(buckets.values()) if buckets else 0
    cluster_age_min = None
    if buckets:
        top = max(buckets.items(), key=lambda kv: kv[1])[0]
        cluster_age_min = top * 15
    exit_codes: Dict[str, int] = {}
    for a in failed:
        k = str(a.last_exit)
        exit_codes[k] = exit_codes.get(k, 0) + 1
    return {
        "count": len(failed),
        "labels": sorted(a.label for a in failed)[:20],
        "exit_codes": exit_codes,
        "clustered_count": cluster,
        "cluster_age_min": cluster_age_min,
    }


# ===========================================================================
# Canonical fail-CLOSED reader for consumers of data/agent_health.json
# ===========================================================================
def load_report(data_dir: Path | str = _DEFAULT_DATA_DIR,
                now: Optional[datetime] = None) -> dict:
    """Load ``agent_health.json`` and annotate its FRESHNESS. Never raises.

    The 2026-08-05 fail-OPEN: 39 agents fell at 07:00Z, the hourly monitor was
    among them, and at 08:43 every consumer kept rendering the 8h-old snapshot's
    "healthy 69/69, critical 0" as if it were current. A snapshot's healthy
    counts are claims about the moment it was WRITTEN — consumers must go
    through this reader (or apply the same rule) so stale health is displayed
    as UNKNOWN, not as health.

    Returns the report dict with three added fields:
      * ``snapshot_age_min``  — minutes since the report's ``timestamp`` (None
        if the timestamp is missing/unparseable);
      * ``snapshot_stale``    — True when the age exceeds the report's own
        ``stale_after_minutes`` contract (default SNAPSHOT_STALE_MIN), or when
        the age cannot be established at all (fail-CLOSED);
      * ``snapshot_reason``   — human-readable staleness reason (only when stale).

    When stale, ``overall_status`` is coerced: a stale OK/WARNING becomes
    ``STALE`` (old good news must not read as current health), and the original
    is preserved in ``raw_overall_status``. A stale CRITICAL stays CRITICAL —
    old bad news never becomes reassurance. A missing/unreadable file returns a
    minimal ``UNCHECKED`` report (fail-CLOSED, never an empty "all fine").
    """
    now = now or _utcnow()
    p = Path(data_dir) / _OUTPUT_FILENAME
    doc: Optional[dict] = None
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            doc = loaded
    except (OSError, ValueError) as exc:
        log.warning("load_report: %s unreadable: %s", p, exc)
    if doc is None:
        return {
            "overall_status": UNCHECKED,
            "snapshot_age_min": None,
            "snapshot_stale": True,
            "snapshot_reason": f"{_OUTPUT_FILENAME} missing or unreadable",
        }

    ts = _parse_iso(doc.get("timestamp"))
    age_min: Optional[float] = None
    if ts is not None:
        age_min = max(0.0, (now - ts).total_seconds() / 60.0)
    try:
        stale_after = float(doc.get("stale_after_minutes") or SNAPSHOT_STALE_MIN)
    except (TypeError, ValueError):
        stale_after = SNAPSHOT_STALE_MIN

    stale = age_min is None or age_min > stale_after
    doc["snapshot_age_min"] = round(age_min, 1) if age_min is not None else None
    doc["snapshot_stale"] = stale
    if stale:
        doc["snapshot_reason"] = (
            "timestamp missing/unparseable (fail-closed)"
            if age_min is None
            else f"snapshot is {_fmt_age(age_min)} old (contract: {stale_after:.0f}min)"
        )
        if doc.get("overall_status") != CRITICAL:
            doc["raw_overall_status"] = doc.get("overall_status")
            doc["overall_status"] = STALE
    return doc


# ===========================================================================
# Dedup / alert decision
# ===========================================================================
def _issue_keys(report: dict) -> set:
    """Stable set of (label, issue) + system issue strings, for dedup."""
    keys = set()
    for a in report.get("agents", []):
        if a.get("status") != OK and a.get("issue"):
            keys.add(f"{a['label']}::{a['issue']}")
    for s in report.get("system_issues", []):
        keys.add(f"system::{s}")
    return keys


def _stable_issue_keys(report: dict) -> set:
    """Same SELECTION as ``_issue_keys`` (every agent/system issue currently
    active), but the VALUE is a stable root-cause code
    (``problem_store.cause_from_agent_issue``) instead of the raw issue text.

    F1 (ADR-580 §C6, REVIEW_1 amendment): the raw text carries volatile
    numbers (``log stale 3.3d`` → ``3.5d``, ``portfolio_health 70.0/100`` →
    ``68.0/100``) that drift every run while the ROOT CAUSE is unchanged. A
    dedup fingerprint built from that text re-pushes on every drift — the
    exact 17×/day re-fire this function exists to kill. Occurrence counting
    for a persisting cause belongs to Problem-store's own counter
    (``data/problems.json``), not to a second Telegram message.
    """
    from spa_core.monitoring import problem_store as _ps

    keys = set()
    for a in report.get("agents", []):
        if a.get("status") != OK and a.get("issue"):
            cause = _ps.cause_from_agent_issue(a["issue"]) or "unknown"
            keys.add(f"{a['label']}::{cause}")
    for s in report.get("system_issues", []):
        cause = _ps.cause_from_agent_issue(s) or "unknown"
        keys.add(f"system::{cause}")
    return keys


def should_alert(current: dict, previous: Optional[dict]) -> Tuple[bool, List[str]]:
    """Decide whether to send a Telegram alert.

    Alert when:
      * overall status is CRITICAL, OR
      * new issues appeared since the previous run.
    Never alert when everything is OK and nothing is new.
    Returns (send?, new_issue_keys).
    """
    cur_keys = _issue_keys(current)
    prev_keys = _issue_keys(previous or {})
    new_keys = sorted(cur_keys - prev_keys)

    if current.get("overall_status") == CRITICAL:
        return True, new_keys
    if new_keys:
        return True, new_keys
    return False, new_keys


# ===========================================================================
# Telegram alert formatting
# ===========================================================================
def _problem_ref_for_agent(a: dict, problem_records: dict) -> Optional[str]:
    """Problem (ADR-580 §C6) соответствующая текущей строке алерта, если она уже
    открыта — ПО ТОЙ ЖЕ нормализации, что строит сам `problem_store`, вызовом, а
    не копией regex (иначе прибор и мерка разойдутся молча, см. правило site-numbers
    про единственный адрес на значение)."""
    if not problem_records:
        return None
    try:
        from spa_core.monitoring import problem_store as _ps
    except Exception:  # noqa: BLE001 — справочная ссылка не важнее самого алерта
        return None
    status = a.get("status")
    cause = _ps.cause_from_agent_issue(a.get("issue") or "") or f"status_{str(status).lower()}"
    key = _ps.problem_key(a.get("label", ""), cause)
    p = problem_records.get(key)
    if not isinstance(p, dict):
        return None
    return p.get("problem_id")


#: Виды строк алерта. Владелец получает СЧЁТ по видам, а не 30 строк (ARB 15.10):
#: из тридцати пунктов тревоги после перезагрузки сбоем не был ни один, а читать
#: пришлось все. Вид выводится из полей отчёта (``evidence``, форма ``issue``), не
#: из догадки по тексту.
ALERT_CLASS_FAILURE = "failure"
ALERT_CLASS_UNVERIFIED = "not_verified"
ALERT_CLASS_CONFIG = "config_mismatch"
ALERT_CLASS_WAITING = "awaiting_first_run"

_ALERT_CLASS_RU = {
    ALERT_CLASS_FAILURE: "настоящие сбои",
    ALERT_CLASS_UNVERIFIED: "не проверено (не хватает доказательств)",
    ALERT_CLASS_CONFIG: "расхождение настройки (агент снят с учёта, но загружен)",
}

#: Сколько строк «критично» показать поимённо; остальное — числом.
ALERT_MAX_NAMED = 8
#: Системная строка длиннее — обрезается: 15.10 одна строка очереди владельца
#: занимала ~600 знаков, и три таких делали из тревоги простыню.
ALERT_SYS_MAX_CHARS = 160


def alert_class(a: dict) -> Optional[str]:
    """Вид строки отчёта для владельца. ``None`` — строка не про проблему."""
    if a.get("evidence") == EVIDENCE_AWAITING_FIRST_RUN and a.get("status") == OK:
        return ALERT_CLASS_WAITING
    if a.get("status") == OK:
        return None
    if str(a.get("issue") or "").startswith("retired_but_loaded"):
        return ALERT_CLASS_CONFIG
    if a.get("evidence") == EVIDENCE_NOT_VERIFIED:
        return ALERT_CLASS_UNVERIFIED
    return ALERT_CLASS_FAILURE


def _owner_time(ts: str) -> str:
    try:
        from spa_core.utils.presentation import fmt_owner_time
        return fmt_owner_time(ts, unknown=None) or ts
    except Exception:  # noqa: BLE001 — время — подпись, а не повод уронить алерт
        return ts


def format_alert(report: dict, *, problem_records: Optional[dict] = None) -> str:
    """Сообщение владельцу: что случилось, когда проверено, влияние, что система
    делает сама, нужно ли его решение — и счёт по видам вместо простыни.

    ``problem_records`` — ``data/problems.json``'s ``"problems"`` dict (ADR-580 §C6),
    read-only, optional. Когда строке алерта соответствует уже открытая Problem, в
    строку добавляется её id — владелец видит, что это НЕ новый повод, а известная
    повторяющаяся причина с карточкой."""
    agents = report.get("agents", [])
    sys_issues = report.get("system_issues", [])
    by_class: Dict[str, List[dict]] = {}
    for a in agents:
        cls = alert_class(a)
        if cls is not None:
            by_class.setdefault(cls, []).append(a)
    problems = [a for a in agents if a.get("status") != OK]
    n_crit = sum(1 for a in problems if a.get("status") == CRITICAL)
    n_issues = len(problems) + len(sys_issues)

    lines = ["🚨 <b>SPA Agent Health Alert</b>", ""]
    lines.append(
        f"<b>Что случилось:</b> проверка агентов нашла пунктов: {n_issues} "
        f"(агентов с замечаниями: {len(problems)}, из них критично: {n_crit}; "
        f"системных пунктов: {len(sys_issues)}).")
    lines.append(f"<b>Когда проверено:</b> {_owner_time(report.get('timestamp', ''))}")
    lines.append("")
    lines.append("<b>По видам:</b>")
    for cls in (ALERT_CLASS_FAILURE, ALERT_CLASS_UNVERIFIED, ALERT_CLASS_CONFIG):
        rows = by_class.get(cls) or []
        if rows:
            crit = sum(1 for a in rows if a.get("status") == CRITICAL)
            tail = f" (критично: {crit})" if crit else ""
            lines.append(f"• {_ALERT_CLASS_RU[cls]}: {len(rows)}{tail}")
    if sys_issues:
        lines.append(f"• системные пункты: {len(sys_issues)}")
    waiting = by_class.get(ALERT_CLASS_WAITING) or []
    if waiting:
        lines.append(f"• ждут первого планового запуска после перезагрузки: "
                     f"{len(waiting)} — это не сбой")

    # Поимённо — только критичное (сначала настоящие сбои). Предупреждения живут в
    # сводке и /agents; в тревоге они были бы той самой простынёй.
    crit_rows = sorted(
        (a for a in problems if a.get("status") == CRITICAL),
        key=lambda a: (alert_class(a) != ALERT_CLASS_FAILURE, a.get("label", "")))
    if crit_rows:
        lines.append("")
        lines.append("<b>Критично:</b>")
        for a in crit_rows[:ALERT_MAX_NAMED]:
            line = f"❌ {a['label']} — {a.get('issue') or a.get('status')}"
            pid = _problem_ref_for_agent(a, problem_records or {})
            if pid:
                line += f" [Problem {pid}]"
            lines.append(line)
        if len(crit_rows) > ALERT_MAX_NAMED:
            lines.append(f"…и ещё {len(crit_rows) - ALERT_MAX_NAMED}")
    # Системные пункты — поимённо, но коротко: среди них бывает и критичное
    # (просадка, трек, стоп-кран), и спрятать его за числом было бы fail-OPEN.
    if sys_issues:
        lines.append("")
        lines.append("<b>Системные пункты:</b>")
        for s in sys_issues[:ALERT_MAX_NAMED]:
            s = str(s)
            short = s if len(s) <= ALERT_SYS_MAX_CHARS else s[:ALERT_SYS_MAX_CHARS - 1] + "…"
            lines.append(f"⚠️ {short}")
        if len(sys_issues) > ALERT_MAX_NAMED:
            lines.append(f"…и ещё {len(sys_issues) - ALERT_MAX_NAMED}")
    lines.append("")
    lines.append(
        "<b>Влияние:</b> касается названных агентов; реальных денег система не "
        "двигает (капитал бумажный).")
    lines.append(
        "<b>Что система делает сама:</b> повторит проверку через час; упавших "
        "резидентных агентов перезапускает самовосстановление; это сообщение не "
        "повторится, пока не изменится набор критичных пунктов.")
    lines.append(
        "<b>Нужно ли твоё решение:</b> нет — это техническая работа агентов. "
        "Подробности: /agents.")
    return "\n".join(lines)


def format_resolved(report: dict) -> str:
    """Снятие тревоги владельцу (ARB 16.10): прежде уходило «All agents healthy again.» по-английски и
    при оставшихся предупреждениях. Теперь — что именно снято (критичных нет), когда проверено, что
    осталось по видам, и нужно ли решение."""
    agents = report.get("agents", [])
    sys_issues = report.get("system_issues", [])
    by_class: Dict[str, List[dict]] = {}
    for a in agents:
        cls = alert_class(a)
        if cls is not None:
            by_class.setdefault(cls, []).append(a)
    warn = [a for a in agents if a.get("status") not in (OK, CRITICAL)]
    lines = ["<b>Что случилось:</b> критичных сбоев агентов больше нет.",
             f"<b>Когда проверено:</b> {_owner_time(report.get('timestamp', ''))}"]
    rest = []
    for cls in (ALERT_CLASS_FAILURE, ALERT_CLASS_UNVERIFIED, ALERT_CLASS_CONFIG):
        rows = [a for a in (by_class.get(cls) or []) if a.get("status") != CRITICAL]
        if rows:
            rest.append(f"• {_ALERT_CLASS_RU[cls]}: {len(rows)} (предупреждение)")
    if sys_issues:
        rest.append(f"• системные пункты: {len(sys_issues)}")
    waiting = by_class.get(ALERT_CLASS_WAITING) or []
    if waiting:
        rest.append(f"• ждут первого планового запуска после перезагрузки: {len(waiting)} — это не сбой")
    if rest:
        lines.append(f"<b>Что осталось (не критично, предупреждений: {len(warn)}):</b>")
        lines.extend(rest)
    else:
        lines.append("<b>Что осталось:</b> замечаний нет.")
    lines.append("<b>Нужно ли твоё решение:</b> нет. Подробности: /agents.")
    return "\n".join(lines)


def alert_fingerprint(report: dict) -> Optional[str]:
    """Отпечаток СОДЕРЖАНИЯ тревоги для дедупа push_policy.

    Владельцу шлётся только CRITICAL, поэтому и отпечаток собран из того, о чём
    тревога: критичных агентских причин и системных пунктов. Предупреждения в
    отпечаток НЕ входят: 15.10 в 22:21 два новых WARNING (site_freshness,
    swarm_health) сменили отпечаток, и владельцу ушла ВТОРАЯ та же простыня из
    30 строк при неизменных критичных пунктах. Причины — стабильные коды
    (``problem_store.cause_from_agent_issue``), чтобы дрейф числа внутри той же
    причины не выглядел новым инцидентом (F1).
    """
    from spa_core.monitoring import problem_store as _ps

    keys = set()
    for a in report.get("agents", []):
        if a.get("status") == CRITICAL and a.get("issue"):
            cause = _ps.cause_from_agent_issue(a["issue"]) or "unknown"
            keys.add(f"{a['label']}::{cause}")
    for s in report.get("system_issues", []):
        cause = _ps.cause_from_agent_issue(s) or "unknown"
        keys.add(f"system::{cause}")
    return "|".join(sorted(keys)) or None


def _load_problem_records(data_dir: Path) -> dict:
    """Read-only, best-effort: `data/problems.json`'s `"problems"` dict (ADR-580 §C6).

    Never raises — a Problem-store read failure must not block the agent-health
    alert it is only here to ANNOTATE. Returns ``{}`` on any failure (import, read,
    bad shape) — an empty dict renders no ``[Problem …]`` tag, which is the correct
    degrade: the alert still fires exactly as before C6 existed.
    """
    try:
        from spa_core.monitoring import problem_store as _ps
        store = _ps.load_store(data_dir)
    except Exception:  # noqa: BLE001
        return {}
    problems = store.get("problems") if isinstance(store, dict) else None
    return problems if isinstance(problems, dict) else {}


def _push_via_policy(report: dict, data_dir: Optional[Path] = None) -> bool:
    """Route agent-health CRITICAL through the SINGLE push authority (Tier-1).

    Phase-1 rewire: agent_health no longer pushes directly. It pushes ONLY when
    the overall status is CRITICAL, via ``push_policy.push_critical`` with the
    ``agent_health_critical`` whitelisted key. push_policy is EDGE-TRIGGERED, so
    a *persistent* CRITICAL condition pushes ONCE on entry and is silent while it
    persists — this is the fix for the hourly 17×/day re-fire. WARNING-only
    states no longer push at all (their detail lives in the digest / on-demand
    ``/agents`` view); the monitor keeps WRITING agent_health.json regardless.

    ADR-580 §C6 linkage (REVIEW_1 amendment, F1 fix): the push carries a
    ``dedup_key`` built from ``alert_fingerprint`` (ARB 15.10: CRITICAL agent
    causes + system issues only — a changed WARNING set no longer re-sends the
    same alert; selection was ``_stable_issue_keys``) — root-CAUSE codes
    (``problem_store.cause_from_agent_issue``), not raw issue text. That set is
    unchanged while the SAME causes persist, EVEN AS the volatile numbers
    inside their issue text drift (age, score, duration) — so a recurrence of
    an already-open Problem stays silent exactly as the docstring always
    claimed (edge-trigger, no new behaviour needed: the Problem's own
    occurrence counter in ``data/problems.json`` is what tracks the
    recurrence, not a second Telegram message). A GENUINELY NEW cause (a
    different agent or a different cause_code — no Problem for it yet)
    changes the fingerprint, so it still alerts, same as before C6 existed.
    ``kill_switch`` and every other event_key never go through this function
    at all — they are untouched.

    One expected, acceptable re-push on first deploy: prod's
    ``push_state.json`` currently stores ``fingerprint: null`` for
    ``agent_health_critical`` (the pre-fix code never set one). The first run
    after this fix computes a real, non-null fingerprint, which differs from
    ``null`` by construction, so prod re-pushes ONE TIME even though the
    underlying CRITICAL condition did not change. Every run after that is
    silent again. This is not worth engineering around (it would mean
    special-casing a stored ``None`` to mean "any fingerprint matches", which
    would also hide a genuinely new first incident after a cold start).

    Returns whether a push was actually emitted. Fail-safe (never raises).
    """
    try:
        from spa_core.telegram import push_policy
    except Exception as exc:  # noqa: BLE001
        log.warning("push_policy import failed: %s", exc)
        return False

    overall = report.get("overall_status", OK)
    dd = Path(data_dir) if data_dir is not None else _DEFAULT_DATA_DIR
    if overall == CRITICAL:
        problem_records = _load_problem_records(dd)
        dedup_key = alert_fingerprint(report)
        return bool(
            push_policy.push_critical(
                "agent_health_critical",
                "CRITICAL",
                "SPA Agent Health — CRITICAL",
                format_alert(report, problem_records=problem_records),
                dedup_key=dedup_key,
                data_dir=dd,
            )
        )
    # Not critical anymore → emit the single edge-triggered RESOLVED (no-op if we
    # were never in a bad state).
    return bool(
        push_policy.resolve(
            "agent_health_critical",
            "SPA Agent Health — no critical issues",
            format_resolved(report),
            data_dir=dd,
        )
    )


# ===========================================================================
# Orchestration
# ===========================================================================
_UNSET = object()


class AgentHealthMonitor:
    """Heartbeat monitor over all com.spa.* launchd agents + system state."""

    def __init__(self,
                 data_dir: Path = _DEFAULT_DATA_DIR,
                 launch_agents_dir: Path = _DEFAULT_LAUNCH_AGENTS_DIR,
                 launchctl_output: Optional[str] = None,
                 autopush_log: str = _AUTOPUSH_LOG,
                 now: Optional[datetime] = None,
                 launchctl_disabled_output: Optional[str] = None,
                 boot_time: object = _UNSET):
        """``boot_time`` — вход, как и ``now``. Не передан: на живом хосте он
        МЕРИТСЯ (``sysctl kern.boottime``), а у герметичной сцены (подставлен
        ``launchctl_output``) остаётся НЕ ИЗМЕРЕННЫМ — сцена не смешивается с
        хостом, ровно как ``_disabled``."""
        self.data_dir = Path(data_dir)
        self.launch_agents_dir = Path(launch_agents_dir)
        self._launchctl_output = launchctl_output
        self._launchctl_disabled_output = launchctl_disabled_output
        self.autopush_log = autopush_log
        self.now = now or _utcnow()
        if boot_time is _UNSET:
            boot_time = None if launchctl_output is not None else _measure_boot_time()
        self.boot_time: Optional[datetime] = boot_time  # type: ignore[assignment]

    # -- inputs --------------------------------------------------------------
    def _launchctl(self) -> Dict[str, dict]:
        text = self._launchctl_output
        if text is None:
            text = _run_launchctl_list()
        return parse_launchctl_list(text)

    def _disabled(self) -> frozenset:
        # An injected `launchctl list` is a hermetic scene: never mix in the
        # host's override list unless the scene injects that too.
        if self._launchctl_disabled_output is None and self._launchctl_output is not None:
            return frozenset()
        return launchd_disabled_labels(self._launchctl_disabled_output) or frozenset()

    # -- core ----------------------------------------------------------------
    def collect(self) -> dict:
        """Build the report (no side effects beyond reading)."""
        launchctl = self._launchctl()
        disabled = self._disabled()
        agents: List[AgentHealth] = []
        for path in discover_plists(self.launch_agents_dir):
            label = label_from_path(path)
            # Retired/superseded agents (e.g. bot_commands → telegram_bot) are not
            # part of the live fleet — skip so they neither false-flag nor count.
            if label in RETIRED_LABELS:
                # C11 (ADR-580, RM-TRUTH-01): "retired" means unloaded AND
                # recorded — a retired label launchd STILL has loaded is a real
                # violation, not the normal idle state, and must stay visible.
                # Before this check, the bare `continue` made a retired-but-loaded
                # agent invisible to every one of agent_health's checks, not just
                # the residency one: `com.spa.weekly_backup` sat loaded for weeks
                # (A4/REVIEW_1 #12) while its own failing runs went unreported.
                entry = launchctl.get(label)
                if entry is not None:
                    agents.append(_retired_but_loaded(label, entry))
                continue
            plist, parse_ok = _load_plist(path)
            # `data_dir` — не украшение: без него отказ замка дневного цикла
            # остаётся НЕ ИЗМЕРЕННЫМ и краснит (fail-CLOSED, цикл #290).
            agents.append(check_agent(label, plist, parse_ok, launchctl, self.now,
                                      data_dir=self.data_dir,
                                      disabled=label in disabled,
                                      boot_time=self.boot_time,
                                      proc_uptime_s=(None if self._launchctl_output is not None
                                                     else _measure_proc_uptime_s)))

        sys_checks, sys_status, sys_issues = check_system(
            self.data_dir, self.now, self.autopush_log)

        # WAKE_STORM: a mass simultaneous failure is a fleet-level CRITICAL,
        # even when each individual agent only rates WARNING (last_exit != 0).
        storm = detect_wake_storm(agents)
        if storm:
            sys_checks["wake_storm"] = storm
            codes = ", ".join(
                f"exit {k}×{v}" for k, v in sorted(storm["exit_codes"].items()))
            sys_issues.append(
                f"WAKE_STORM: {storm['count']} agents failed simultaneously "
                f"({codes}) — mass fleet failure, not isolated crashes"
            )
            sys_status = _worst(sys_status, CRITICAL)

        report = build_report(agents, sys_checks, sys_status, sys_issues, self.now)
        # Чем мерилась поблажка «ждёт первого запуска»: None = НЕ ИЗМЕРЕНО.
        report["boot_time"] = self.boot_time.isoformat() if self.boot_time else None
        return report

    def _previous(self) -> Optional[dict]:
        p = self.data_dir / _OUTPUT_FILENAME
        if not p.exists():
            return None
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def run(self, send: bool = True) -> dict:
        """Full cycle: collect → dedup → (alert) → atomic write. Fail-safe."""
        try:
            # data/agent_registry.json — производитель В РАСПИСАНИИ (находка ADR-066
            # B2:stale, реестр протух на 482ч при SLO 26ч). Скрипт-сборщик существовал
            # и был покрыт тестами, но его не звал никто: отсутствовал не код, а вызов.
            # Место здесь, потому что этот агент уже ходит раз в час ровно в те же
            # источники (launchctl + ~/Library/LaunchAgents), а новый агент — деплой,
            # то есть owner-gated.
            #
            # ДО collect(), а не после, и это не косметика: упади сбор пульса по своей
            # причине — реестр снова начал бы молча гнить, то есть ровно та авария,
            # которую мы здесь и чиним, вернулась бы через чужую поломку.
            # refresh_if_stale НЕ бросает по контракту: пульс флота важнее свежести реестра.
            registry_refresh = refresh_if_stale(self.data_dir, now=self.now)
            previous = self._previous()
            report = self.collect()
            report["registry_refresh"] = registry_refresh
            # should_alert() is retained for observability (new_issues), but the
            # SEND decision is now owned entirely by push_policy's edge-trigger:
            # CRITICAL → one push on entry (silent while it persists), recovery →
            # one RESOLVED. This kills the hourly CRITICAL re-fire at the source.
            _, new_issues = should_alert(report, previous)
            report["alert_sent"] = False
            report["new_issues"] = new_issues
            if send:
                ok = _push_via_policy(report, data_dir=self.data_dir)
                report["alert_sent"] = bool(ok)
            self._write(report)
            return report
        except Exception as exc:  # noqa: BLE001 — never raise out of run()
            log.exception("agent_health_monitor run failed: %s", exc)
            return {
                "timestamp": self.now.isoformat(),
                "overall_status": CRITICAL,
                "error": str(exc),
            }

    def _write(self, report: dict) -> None:
        from spa_core.utils.atomic import atomic_save
        atomic_save(report, str(self.data_dir / _OUTPUT_FILENAME))
        # Отчёт «путь вверх» — отдельным артефактом, а не только строкой внутри
        # пульса: его обязан читать шаг 0-офис оркестратора (манифест ADR-066),
        # а тот читает ФАЙЛЫ. Пишется здесь, а не в collect(): collect() по
        # контракту без побочных эффектов. Падение записи не должно ронять пульс
        # флота — он важнее собственной свежести этого артефакта.
        try:
            from spa_core.monitoring.owner_decision_pending import run as _pending_run
            _pending_run(now=self.now, data_dir=self.data_dir)
        except Exception as exc:  # noqa: BLE001 — пульс важнее
            log.warning("owner_decision_pending artifact write failed: %s", exc)


# ===========================================================================
# CLI
# ===========================================================================
def _print_summary(report: dict) -> None:
    print(f"Overall: {report.get('overall_status')}  "
          f"(OK={report.get('healthy_count')} "
          f"WARN={report.get('warning_count')} "
          f"CRIT={report.get('critical_count')} "
          f"/ {report.get('total_agents')} agents)")
    for a in report.get("agents", []):
        if a.get("status") != OK:
            print(f"  [{a['status']}] {a['label']} — {a.get('issue')}")
    for s in report.get("system_issues", []):
        print(f"  [SYS] {s}")
    sc = report.get("system_checks", {})
    print(f"  system_checks: {json.dumps(sc)}")
    if report.get("alert_sent"):
        print("  telegram alert: SENT")


# Дерево, по которому МЕРИТСЯ экономика цеха. Не прод-дерево: его git-индекс отстаёт по
# построению (пуши идут на origin через API, ADR-152), и суточное окно там пусто ПО
# ПОСТРОЕНИЮ — замер 09.09: HEAD прода на 255 ч старше окна, тогда как в зеркале за те же
# сутки 44 коммита и 6 циклов. Модуль сам вернёт «не измерено» с причиной, если дерево
# отстаёт (ADR-276), поэтому подстановка ложного нуля невозможна ни в каком случае.
_ECONOMICS_TREE = Path.home() / "Documents" / "SPA_mirror"


def _write_fleet_economics(data_dir: Path) -> None:
    """Side-car: экономика цеха пишется тем же ежечасным агентом (карточка
    `inbox-podklyuchit-ekonomiku-tseha-k-agent-health`, решение владельца о границе ADR-285).

    Никогда не роняет монитор: пульс флота важнее строки о стоимости.
    """
    try:
        from spa_core.monitoring import fleet_economics as _fe
        tree = _ECONOMICS_TREE if _ECONOMICS_TREE.exists() else None
        _fe.write_artifact(data_dir, repo_root=tree)
    except Exception as exc:  # noqa: BLE001 — экономика не важнее работы цеха
        log.warning("fleet_economics не записана (%s) — пульс флота не затронут",
                    type(exc).__name__)


def _write_orphaned_pytest(data_dir: Path, report: Optional[dict] = None) -> None:
    """Side-car: брошенные прогоны pytest НАЗЫВАЮТСЯ ежечасно, а не при следующей сессии.

    Замер (карточка `owner-decision-broshennye-progony-testov…`, восьмой случай подряд):
    прогон, заказанный умершей сессией, продолжает жечь ядро часами — этой ночью два
    таких заняли по 96 % ядра больше часа, и найдены они были ГЛАЗАМИ. Проверка на них
    написана и работает (`scripts/check_concurrent_pytest.py`), но запускается только
    когда очередная сессия сама до неё дойдёт; между сессиями проходят часы.

    Здесь она получает расписание — ежечасное, вместе с пульсом флота, — и НИЧЕГО НЕ
    УБИВАЕТ. Это осознанно: монитор, который действует, перестаёт быть монитором
    (`.claude/rules/deployment.md`: «проверка НЕ ИМЕЕТ ПРАВА запускать»; снятие прогона —
    решение сессии, и сам инструмент печатает готовую команду, но не выполняет её).
    Новый агент во флот при этом не добавляется: расписание берётся у существующего.

    ``report`` — ВХОД (по умолчанию берётся у настоящей проверки). Инъекция нужна не
    для удобства: без неё тест судит о том, сколько прогонов сейчас на ХОСТЕ, и один и
    тот же sha даёт разный ответ на разных машинах. Мутация «третий исход схлопнут в
    сирот» ровно поэтому и не ловилась.

    Никогда не роняет монитор: пульс флота важнее строки о чужих прогонах.
    """
    try:
        import importlib.util as _ilu
        import sys as _sys
        spec = _ilu.spec_from_file_location(
            "_spa_check_concurrent_pytest",
            _PROJECT_ROOT / "scripts" / "check_concurrent_pytest.py")
        mod = _ilu.module_from_spec(spec)
        # Регистрация в sys.modules ДО exec_module обязательна: модуль объявляет
        # @dataclass, а `dataclasses` при разборе аннотаций смотрит
        # `sys.modules[cls.__module__].__dict__`. Без регистрации там None и разбор
        # падает AttributeError — на пустом месте и с сообщением не о том.
        _sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        rep = report if report is not None else mod.check(str(_PROJECT_ROOT))
        orphans = rep.get("orphans") or []
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "status": rep.get("status"),
            # Третий исход отдельным списком: «кому нужен прогон, НЕ ИЗМЕРЕНО» — это не
            # сирота и не порядок; смешать их значит либо звать на помощь зря, либо
            # промолчать о настоящей.
            "orphans": [{"pid": o.get("pid"), "cwd": o.get("cwd"),
                         "why": o.get("orphan_why")} for o in orphans],
            "unmeasured": [{"pid": o.get("pid"), "cwd": o.get("cwd"),
                            "why": o.get("orphan_why")}
                           for o in (observed(rep, "orphan_unmeasured", kind=list) or [])],
            "note": ("сироты только НАЗЫВАЮТСЯ; снятие — решение сессии "
                     "(kill -TERM <pid>), монитор не действует"),
        }
        from spa_core.utils.atomic import atomic_save as _atomic_save
        _atomic_save(payload, str(data_dir / "orphaned_pytest.json"))
        if orphans:
            log.warning("осиротевших прогонов pytest: %d — %s",
                        len(orphans), [o.get("pid") for o in orphans])
    except Exception as exc:  # noqa: BLE001 — чужие прогоны не важнее пульса флота
        log.warning("orphaned_pytest не записан (%s) — пульс флота не затронут",
                    type(exc).__name__)


def _write_problem_store(data_dir: Path) -> None:
    """Side-car (ADR-580 §C6 Problem-store, REVIEW_1 amendment): recurring ops
    failures get ONE record with a closing criterion + ONE agent-карточка instead
    of a fresh Telegram alert every hour (owner spam measured in A4_reliability.md:
    14+14 CRIT/recovered flaps, 7 "bootstrap failed" in 35 min).

    Это НЕ новый агент (инвариант #12 — деплой owner-gated) и НЕ нагрузка на
    `findings_bridge` (REVIEW_1 — он уже и есть писатель INC-1, 3ч+/3.8GB лог,
    грузить его ЗАПРЕЩЕНО явно). Хвост выбран намеренно: `agent_health_monitor`
    уже ходит ежечасно ровно в те источники, которые читает `problem_store`
    (он сам производит `agent_health.json`, тот же каталог даёт
    `system_health.json`/`site_freshness_report.json`/`self_heal_status.json`),
    и уже несёт ровно такой side-car шаблон (`_write_fleet_economics`,
    `_write_orphaned_pytest`) — try/except, честный отказ, пульс флота важнее.

    Читает `agent_health.json`, который сам этот прогон только что записал
    (`self._write` внутри `.run()` — до этого вызова), поэтому Problem по условию,
    впервые увиденному В ЭТОМ прогоне, появится в `data/problems.json` уже сейчас,
    а не через час.

    Никогда не роняет монитор: пульс флота важнее Problem-стора.
    """
    try:
        from spa_core.monitoring import problem_store
        report = problem_store.run_once(data_dir)
        if report.get("cards_created"):
            log.warning("problem_store: открыто %d Problem(ы), карточки: %s",
                        len(report["cards_created"]),
                        [c["path"] for c in report["cards_created"]])
        if "error" in report:
            log.warning("problem_store отработал с ошибкой: %s", report["error"])
    except Exception as exc:  # noqa: BLE001 — пульс флота важнее Problem-стора
        log.warning("problem_store не отработал (%s) — пульс флота не затронут",
                    type(exc).__name__)


def main(argv: Optional[List[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="SPA agent health heartbeat monitor")
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true",
                   help="compute + write agent_health.json + print, NO telegram")
    g.add_argument("--run", action="store_true",
                   help="compute + write + SEND telegram alert if needed")
    parser.add_argument("--data-dir", default=str(_DEFAULT_DATA_DIR))
    parser.add_argument("--launch-agents-dir", default=str(_DEFAULT_LAUNCH_AGENTS_DIR))
    args = parser.parse_args(argv)
    from spa_core.utils.live_paths import refuse_if_sandbox_leaks  # ADR-1000: дверь песочницы, транш 1
    refuse_if_sandbox_leaks(args.data_dir, who="agent_health_monitor")

    send = bool(args.run)  # default (no flag) and --check do NOT send
    monitor = AgentHealthMonitor(
        data_dir=Path(args.data_dir),
        launch_agents_dir=Path(args.launch_agents_dir),
    )
    report = monitor.run(send=send)
    _write_fleet_economics(Path(args.data_dir))
    _write_orphaned_pytest(Path(args.data_dir))
    _write_problem_store(Path(args.data_dir))
    _print_summary(report)
    return 0  # always exit 0 (fail-safe daemon)


if __name__ == "__main__":
    sys.exit(main())
