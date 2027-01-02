"""system_health_monitor.py — SPA end-to-end SYSTEM health monitor (12-hourly).

Outcome / semantic monitoring — answers "is the system producing correct
results end-to-end?" — complementing the process-level liveness watchdog
``agent_health_monitor.py`` (hourly).

Non-duplication contract (per spec): this module MUST NOT re-check launchd
load state, PIDs, LastExitStatus, plist parseability or per-agent log
freshness. The one deliberate overlap — "did the daily cycle run today?" — is
evaluated here by OUTCOME (last equity-curve date), not by process state.

Design rules (per CLAUDE.md):
  * stdlib only — no external deps; network via urllib.request
  * atomic writes via spa_core.utils.atomic.atomic_save (tmp + os.replace)
  * fail-safe: run() never raises; process always exits 0
  * read-only w.r.t. allocator / risk / execution; only file written is
    data/system_health.json (+ tmp). Kill-switch invoked DRY (read-only) only.
  * LLM FORBIDDEN (monitoring component) — no model calls anywhere
  * Telegram via spa_core.alerts.telegram_client._post_message (HTML)

CLI:
    python3 -m spa_core.monitoring.system_health_monitor --check   # compute+write+print, NO telegram
    python3 -m spa_core.monitoring.system_health_monitor --run     # compute+write+SEND telegram
    python3 -m spa_core.monitoring.system_health_monitor --run --data-dir <dir>
"""
from __future__ import annotations

import argparse
import glob
import gzip
import hashlib
import json
import logging
import math
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from dataclasses import dataclass, field
from datetime import datetime, timezone, date, timedelta
from pathlib import Path
from typing import Any, Optional

from spa_core.utils.observation import observed, observed_number

log = logging.getLogger("spa.monitoring.system_health")

# Allow direct-script invocation (python3 path/to/system_health_monitor.py) in
# addition to `-m spa_core.monitoring.system_health_monitor`: ensure the project
# root is importable so `import spa_core...` resolves either way.
_PROJECT_ROOT_FOR_PATH = str(Path(__file__).resolve().parents[2])
if _PROJECT_ROOT_FOR_PATH not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT_FOR_PATH)

# ---------------------------------------------------------------------------
# Severity constants
# ---------------------------------------------------------------------------
CRITICAL = "CRITICAL"
WARNING = "WARNING"
INFO = "INFO"
OK = "OK"
SKIPPED = "SKIPPED"                       # sentinel — excluded from roll-up
_SEV = {OK: 0, INFO: 1, WARNING: 2, CRITICAL: 3}

# Shared red-flag severity vocabulary (single source — N8). is_critical() matches
# the critical SET (CRITICAL/CRIT/FATAL/...) so a writer renaming the level cannot
# silently disable critical detection here. Import lazily-tolerant: if the shared
# module is somehow unavailable, fall back to the historical critical literals.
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


def _worst(statuses) -> str:
    """Highest-severity status among args, ignoring SKIPPED."""
    real = [s for s in statuses if s in _SEV]
    return max(real, key=lambda s: _SEV[s]) if real else OK


# ---------------------------------------------------------------------------
# Constants (single source — top of module)
# ---------------------------------------------------------------------------
PAPER_REAL_START = date(2026, 6, 10)
_HISTORY_MAX = 30

# Capital corridor (capital corruption tripwire)
EQUITY_MIN = 99_000.0
EQUITY_MAX = 110_000.0

# Adapter APY plausibility window (after normalization), percent
APY_RANGE_MIN = 0.5
APY_RANGE_MAX = 25.0

STATUS_FRESH_H = 26.0                     # paper_trading_status staleness
DERISK_FRESH_H = 26.0                     # derisk_status.json staleness (cycle-written, daily)
# DFB (DeFi Board, Lane 2) freshness + feed-outage canary thresholds.
# The dfb_capture agent runs daily (09:30 UTC) — pools.json must refresh within ~26h
# (one daily cadence + slack), mirroring the daily-cycle staleness window. Beyond that
# the capture agent is presumed down → WARNING (fail-CLOSED), never silently OK.
DFB_FRESH_H = 30.0                        # data/dfb/pools.json staleness (daily capture + slack)
# UNKNOWN-ratio canary: a feed outage shows as a SPIKE in UNKNOWN-graded pools (the overlay
# fails CLOSED to UNKNOWN when it cannot resolve a kind / build a risk surface). A modest
# baseline is normal (unresolved kinds); a runaway ratio means the live feed is broken.
DFB_UNKNOWN_RATIO_WARN = 0.60            # > 60% UNKNOWN → feed-outage canary (WARNING)
RISKWIRE_MEASUREMENTS_FRESH_H = 30.0     # data/riskwire/measurements.json staleness (WS1.2 cadence + slack)
RISKWIRE_DAY30_FRESH_D = 8.0             # data/riskwire/day30_review.json staleness in DAYS (weekly-ish + slack)

# Off-site track-backup observability (d1.track_backup.offsite). Pure/stdlib and
# deliberately separate from this file: it holds the freshness window, the
# streak threshold and their justifications in one place.
from spa_core.monitoring import offsite_backup_observability as _offsite

# Concentration caps — single source of truth is RiskConfig (spa_core/risk/policy.py).
# The monitor previously restated its own numbers (30/50) against a DEPLOYED-capital base,
# while the authoritative gate divides by TOTAL capital (policy.concentration_pct) — the
# denominator mismatch produced false alarms (morpho 40% of total == 47.1% of deployed).
from spa_core.risk.policy import RiskConfig as _RC

#: Контракт агента (ADR-154/158): что этот агент ПРОИЗВОДИТ.
#: Объявление, а не вывод из кода. Источники: запись, видимая в этом модуле,
#: и авторская карта AGENT_OUTPUT_FILES в spa_core/monitoring/uptime_monitor.py.
#: Сверка — spa_core/monitoring/artifact_contract.py.
PRODUCES = (
    "data/system_health.json",
    # #443: домен d5 зовёт обоих деплой-сторожей их ПЕРСИСТЯЩИМИ входами, поэтому
    # квитанции — тоже продукт этого агента. Контракт ОБЪЯВЛЯЮТ, а не выводят из
    # кода (ADR-154/158): не дописать сюда — значит завести артефакт, у которого
    # по бумагам нет производителя, и спросить о его свежести будет не с кого.
    "data/deployment_acceptance.json",
    "data/deployment_drift.json",
)
ALLOC_CAP_T1_PCT = _RC.max_concentration_t1 * 100.0   # 40% of TOTAL capital
ALLOC_CAP_T2_PCT = _RC.max_concentration_t2 * 100.0   # 20% of TOTAL capital
ALLOC_CAP_APPROACH = 0.85                              # INFO above 85% of cap (mirrors policy.py)
T2_CAP_PCT = _RC.max_total_t2_allocation * 100.0       # 50% of TOTAL capital (ADR-019)
PORTFOLIO_HEALTH_FLOOR = 70.0
DEVIATION_PCT = 50.0                      # stored vs live APY deviation
TREND_DECLINE_PCT = -1.0                 # 7-day decline tripwire
KANBAN_STALE_DAYS = 7
LOGS_SIZE_LIMIT_BYTES = 500 * 1024 * 1024
SCRIPTS_CLUTTER_LIMIT = 25
GITHUB_RATE_FLOOR = 100

# Per-call / per-domain budgets (seconds)
NET_TIMEOUT = 10
SUBPROC_TIMEOUT = 20
_DOMAIN_BUDGET = {
    "d1": 5, "d2": 20, "d3": 3, "d4": 25, "d5": 30, "d6": 15, "d7": 5,
    "d_dfb": 5,
    "d_riskwire": 5,
}

# Network endpoints
DEFILLAMA_POOLS = "https://yields.llama.fi/pools"
EARNDEFI = "https://earn-defi.com/"
GITHUB_RAW = "https://raw.githubusercontent.com/yurii-spa/SPA/main/data/adapter_status.json"
GITHUB_API_RATE = "https://api.github.com/rate_limit"
LOCAL_API = "http://127.0.0.1:8765/health"

_SECRET_RE = re.compile(r"(token|secret|key|password)", re.I)
# This is a FILENAME heuristic for accidentally-left secret-DUMP files (the
# 2026-06-10 PAT leak was in .md/.html/.command files). Source modules named for
# what they do (e.g. spa_core/utils/keychain.py) are legit code, not leaked
# secrets, and are gated by code review — exclude source extensions here.
_SECRET_SAFE_SUFFIXES = (".lock", ".py")


# ===========================================================================
# CheckResult
# ===========================================================================
@dataclass
class CheckResult:
    id: str
    domain: str
    status: str = OK
    title: str = ""
    value: Any = None
    expected: Any = None
    evidence: dict = field(default_factory=dict)
    error: Optional[str] = None
    skipped_reason: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "domain": self.domain,
            "status": self.status,
            "title": self.title,
            "value": self.value,
            "expected": self.expected,
            "evidence": self.evidence or {},
            "error": self.error,
            "skipped_reason": self.skipped_reason,
        }


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _now() -> datetime:
    return datetime.now(timezone.utc)


def _local_now() -> datetime:
    """Местное время машины (без пояса) — то же, в котором launchd читает calendar-расписания
    и в котором `date.today()` считает сутки. Отдельная функция, чтобы время было входом теста."""
    return datetime.now()


#: Агент дневного цикла в `architecture/manifest.json`; оттуда берётся час старта.
CYCLE_AGENT_LABEL = "com.spa.daily_cycle"
#: Час старта, если манифест не прочитался или расписание в нём не `calendar:ЧЧ:ММ`.
CYCLE_DEFAULT_START = (8, 0)
#: Сколько минут после старта цикл считается «ещё идёт», а не «пропущен». Длительность
#: цикла не замерялась (SPA-HEALTH-HOUR-22, «Что не проверено»), поэтому это параметр,
#: а не факт: утренний отчёт стоит на той же минуте, что и цикл, и снимается за секунды.
CYCLE_START_GRACE_MIN = 60
_CALENDAR_RE = re.compile(r"^calendar:(\d{1,2}):(\d{2})$")


def _is_finite_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _normalize_tier(raw: Any) -> tuple[str, bool]:
    """Return (tier, unknown_flag). 1|"1"|"T1"->T1; 2|"2"|"T2"->T2; else T2+flag."""
    s = str(raw).strip().upper()
    if s in ("1", "T1"):
        return "T1", False
    if s in ("2", "T2"):
        return "T2", False
    return "T2", True


def _normalize_apy(apy: Any, siblings: Optional[list] = None) -> Optional[float]:
    """Normalize APY to PERCENT. Some older adapters store decimal (e.g. 0.03);
    if 0 < apy < 0.5 and a sibling (live/fallback) is ~100x larger, it's decimal."""
    if not _is_finite_number(apy):
        return None
    apy = float(apy)
    if 0 < apy < 0.5:
        sibs = [s for s in (siblings or []) if _is_finite_number(s)]
        if any(s >= apy * 50 for s in sibs) or not sibs:
            return apy * 100.0
    return apy


def _parse_ts(raw: Any) -> Optional[datetime]:
    if not isinstance(raw, str) or not raw:
        return None
    s = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        try:
            dt = datetime.fromisoformat(s[:19])
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _age_hours(raw: Any) -> Optional[float]:
    dt = _parse_ts(raw)
    if dt is None:
        return None
    return (_now() - dt).total_seconds() / 3600.0


def _http_get(url: str, timeout: int = NET_TIMEOUT, want_headers: bool = False,
              extra_headers: Optional[dict] = None):
    """GET a URL. Returns (status_code, body_bytes_or_None, headers_dict).
    gzip is sniffed via magic bytes and decompressed (DeFiLlama hazard).
    ``extra_headers`` (e.g. Authorization) merge on top of the default UA."""
    hdrs = {"User-Agent": "spa-health/1.0"}
    if extra_headers:
        hdrs.update(extra_headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", None)
        if status is None:
            status = resp.getcode()
        raw = resp.read()
        hdrs = {k.lower(): v for k, v in dict(resp.headers).items()} if want_headers else {}
    if raw[:2] == b"\x1f\x8b":            # gzip magic
        try:
            raw = gzip.decompress(raw)
        except OSError:
            pass
    return status, raw, hdrs


# ===========================================================================
# Monitor
# ===========================================================================
class SystemHealthMonitor:
    def __init__(self, data_dir: str | os.PathLike | None = None,
                 project_root: str | os.PathLike | None = None,
                 now: Optional[datetime] = None):
        self.project_root = Path(project_root) if project_root else Path(__file__).resolve().parents[2]
        self.data_dir = Path(data_dir) if data_dir else self.project_root / "data"
        self.src: dict[str, Any] = {}     # loaded sources, populated by _prelude
        self._git_untracked: list[str] = []
        self._prev_cache: Optional[dict] = None
        # Off-site backup day series; None until d1 computes it this run.
        self._offsite_backup_days: Optional[dict] = None
        # Injected clock for the off-site backup check. ``None`` (production)
        # means the real clock, so this is inert outside tests.
        #
        # Why it exists: the off-site check is the one judgement here that both
        # spans calendar DAYS and is asserted on by day key. A test that cannot
        # choose the instant can only ask "is it today?" — and "today" is a
        # different day from the snapshot's own day for one hour after UTC
        # midnight, which is exactly how two tests here went red at 00:28 UTC on
        # 2026-08-09 (card `inbox-ryad-dnei-offsite-bekapa-klyuchuetsya-lo`).
        # Time is an INPUT, not the environment (`.claude/rules/deployment.md`,
        # preference #1).
        self._now_override: Optional[datetime] = now

    # -- source loading -----------------------------------------------------
    def _load_json(self, name: str) -> tuple[Any, Optional[str]]:
        path = self.data_dir / name
        try:
            if not path.exists():
                return None, "missing"
            return json.loads(path.read_text(encoding="utf-8")), None
        except Exception as exc:           # noqa: BLE001
            return None, repr(exc)

    def _prelude(self) -> None:
        """Load all local sources once; snapshot git untracked files."""
        for key, fname in [
            ("equity", "equity_curve_daily.json"),
            ("adapter", "adapter_status.json"),
            ("status", "paper_trading_status.json"),
            ("golive", "golive_status.json"),
            ("red_flags", "red_flags.json"),
            ("positions", "current_positions.json"),
            ("portfolio_health", "portfolio_health.json"),
        ]:
            data, err = self._load_json(fname)
            self.src[key] = {"data": data, "error": err}

        # tournament: strategy_tournament.json, fallback tournament_results.json
        t, terr = self._load_json("strategy_tournament.json")
        if t is None:
            t2, terr2 = self._load_json("tournament_results.json")
            if t2 is not None:
                t, terr = t2, None
            else:
                terr = terr2 or terr
        self.src["tournament"] = {"data": t, "error": terr}

        # git untracked snapshot (for d5/d7)
        try:
            out = subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=all"],
                cwd=str(self.project_root), capture_output=True, text=True,
                timeout=SUBPROC_TIMEOUT,
            )
            self._git_untracked = [
                line[3:] for line in out.stdout.splitlines() if line.startswith("??")
            ]
        except Exception as exc:           # noqa: BLE001
            log.warning("git snapshot failed: %s", exc)
            self._git_untracked = []

    # ======================================================================
    # DOMAIN 1 — Data Pipeline Integrity
    # ======================================================================
    def check_d1_data_pipeline(self) -> list[CheckResult]:
        D = "d1_data_pipeline"
        out: list[CheckResult] = []

        # --- equity file ---------------------------------------------------
        eq = self.src["equity"]
        if eq["data"] is None:
            out.append(CheckResult("d1.equity.exists", D, CRITICAL,
                                   "equity_curve_daily.json missing/unparseable",
                                   error=eq["error"]))
            for cid in ("d1.equity.count", "d1.equity.range", "d1.equity.nan", "d1.equity.dates"):
                out.append(CheckResult(cid, D, SKIPPED,
                                       skipped_reason="upstream d1.equity.exists failed"))
        else:
            data = eq["data"]
            daily = data.get("daily") or []
            summary = data.get("summary") or {}
            out.append(CheckResult("d1.equity.exists", D, OK,
                                   f"equity_curve_daily.json loaded ({len(daily)} bars)"))

            # count — honest track days (real_days = EVIDENCED bars, anchored at
            # summary.evidenced_anchor, the HONESTY-CAPSTONE reset 2026-06-22), not the raw
            # bar count (num_days): 06-10..06-21 bars are backfill/reconstructed and are
            # excluded from real_days by design, so expecting from PAPER_REAL_START
            # produced a permanent phantom ~12-day deficit.
            anchor_iso = summary.get("evidenced_anchor") or summary.get("first_real_date")
            try:
                anchor = date.fromisoformat(anchor_iso) if anchor_iso else PAPER_REAL_START
            except (TypeError, ValueError):
                anchor = PAPER_REAL_START
            expected = (date.today() - anchor).days + 1
            real = [b for b in daily if b.get("evidenced", not b.get("is_warmup", False))]
            num_days = summary.get("real_days", len(real) if real else len(daily))
            if isinstance(num_days, int) and num_days < expected - 1:
                out.append(CheckResult("d1.equity.count", D, WARNING,
                                       f"only {num_days} track days (expected ~{expected})",
                                       value=num_days, expected=expected))
            else:
                out.append(CheckResult("d1.equity.count", D, OK,
                                       f"{num_days} track days", value=num_days, expected=expected))

            closes = [b.get("close_equity") for b in daily]
            # range
            bad = [c for c in closes if _is_finite_number(c) and not (EQUITY_MIN <= c <= EQUITY_MAX)]
            if bad:
                out.append(CheckResult("d1.equity.range", D, CRITICAL,
                                       f"{len(bad)} equity value(s) outside ${EQUITY_MIN:,.0f}-${EQUITY_MAX:,.0f}",
                                       value=bad[0], evidence={"outliers": bad[:5]}))
            else:
                out.append(CheckResult("d1.equity.range", D, OK, "equity within corridor"))
            # nan / inf
            nans = [c for c in closes if c is not None and not _is_finite_number(c)]
            if nans:
                out.append(CheckResult("d1.equity.nan", D, CRITICAL,
                                       f"{len(nans)} non-finite equity value(s)"))
            else:
                out.append(CheckResult("d1.equity.nan", D, OK, "no NaN/inf in equity"))
            # dates strictly ascending, no dup, no gap > 1 day
            out.append(self._check_equity_dates(daily, D))

        # --- adapter file --------------------------------------------------
        ad = self.src["adapter"]
        if ad["data"] is None or not isinstance(ad["data"].get("adapters"), dict):
            out.append(CheckResult("d1.adapter.present", D, WARNING,
                                   "adapter_status.json missing/unreadable",
                                   error=ad["error"] or "no adapters key"))
            for cid in ("d1.adapter.apy_range", "d1.adapter.apy_none"):
                out.append(CheckResult(cid, D, SKIPPED,
                                       skipped_reason="upstream adapter load failed"))
        else:
            adapters = ad["data"]["adapters"]
            expected_t1 = self._expected_t1_adapters()
            missing = [n for n in expected_t1 if n not in adapters]
            if missing:
                out.append(CheckResult("d1.adapter.present", D, CRITICAL,
                                       f"T1 adapter(s) absent: {', '.join(missing)}",
                                       evidence={"missing": missing}))
            else:
                out.append(CheckResult("d1.adapter.present", D, OK,
                                       f"all {len(expected_t1)} T1 adapters present"))
            # apy range + none
            out.extend(self._check_adapter_apys(adapters, D))

        # --- tournament ----------------------------------------------------
        tn = self.src["tournament"]
        if tn["data"] is None:
            out.append(CheckResult("d1.tournament.demo", D, WARNING,
                                   "tournament file missing/unreadable", error=tn["error"]))
            out.append(CheckResult("d1.tournament.populated", D, SKIPPED,
                                   skipped_reason="upstream tournament load failed"))
        else:
            tdata = tn["data"]
            if tdata.get("is_demo", False) is not False:
                out.append(CheckResult("d1.tournament.demo", D, CRITICAL,
                                       "tournament is_demo != false",
                                       value=tdata.get("is_demo")))
            else:
                out.append(CheckResult("d1.tournament.demo", D, OK, "tournament real (is_demo=false)"))
            strat = strat_list(tdata)
            # "winner" is the de-facto top-ranked strategy. The ranked file may not
            # carry an explicit "winner" key — derive it from the ranking (top_5 /
            # ranked_strategies / shadow_active_strategies) so a fully-populated
            # tournament isn't flagged as having "no valid winner".
            winner = tdata.get("winner")
            if not winner:
                for _key in ("top_5", "ranked_strategies", "shadow_active_strategies"):
                    _ranked = tdata.get(_key) or []
                    if _ranked and isinstance(_ranked[0], dict):
                        winner = (_ranked[0].get("id") or _ranked[0].get("strategy_id")
                                  or _ranked[0].get("strategy_key"))
                        if winner:
                            break
            if not strat or not winner:
                out.append(CheckResult("d1.tournament.populated", D, WARNING,
                                       "no strategies or no valid winner",
                                       value=len(strat)))
            else:
                out.append(CheckResult("d1.tournament.populated", D, OK,
                                       f"{len(strat)} strategies, winner={winner}"))

        # --- status --------------------------------------------------------
        stt = self.src["status"]
        if stt["data"] is None:
            out.append(CheckResult("d1.status.demo", D, CRITICAL,
                                   "paper_trading_status.json missing/unparseable",
                                   error=stt["error"]))
            out.append(CheckResult("d1.status.equity", D, SKIPPED,
                                   skipped_reason="upstream status load failed"))
            out.append(CheckResult("d1.status.fresh", D, SKIPPED,
                                   skipped_reason="upstream status load failed"))
        else:
            sd = stt["data"]
            if sd.get("is_demo", False) is not False:
                out.append(CheckResult("d1.status.demo", D, CRITICAL,
                                       "status is_demo != false", value=sd.get("is_demo")))
            else:
                out.append(CheckResult("d1.status.demo", D, OK, "status real (is_demo=false)"))
            eqv = sd.get("current_equity")
            if _is_finite_number(eqv) and not (EQUITY_MIN <= eqv <= EQUITY_MAX):
                out.append(CheckResult("d1.status.equity", D, CRITICAL,
                                       f"status equity ${eqv:,.0f} outside corridor", value=eqv))
            else:
                out.append(CheckResult("d1.status.equity", D, OK,
                                       f"status equity ${eqv:,.0f}" if _is_finite_number(eqv) else "status equity ok",
                                       value=eqv))
            age = _age_hours(sd.get("last_cycle_ts") or sd.get("last_updated") or sd.get("generated_at"))
            if age is not None and age > STATUS_FRESH_H:
                out.append(CheckResult("d1.status.fresh", D, WARNING,
                                       f"status {age:.1f}h old (> {STATUS_FRESH_H}h)", value=round(age, 1)))
            else:
                out.append(CheckResult("d1.status.fresh", D, OK,
                                       f"status fresh ({age:.1f}h)" if age is not None else "status fresh",
                                       value=round(age, 1) if age is not None else None))

        # --- golive count regression --------------------------------------
        gl = self.src["golive"]
        if gl["data"] is None:
            out.append(CheckResult("d1.golive.count", D, WARNING,
                                   "golive_status.json missing/unreadable", error=gl["error"]))
        else:
            passed = gl["data"].get("passed")
            total = gl["data"].get("total")
            prev_passed = self._prev_golive_passed()
            if isinstance(passed, int) and isinstance(prev_passed, int) and passed < prev_passed:
                out.append(CheckResult("d1.golive.count", D, WARNING,
                                       f"golive regressed {prev_passed}->{passed}",
                                       value=passed, expected=prev_passed))
            elif isinstance(passed, int) and passed == total:
                out.append(CheckResult("d1.golive.count", D, INFO,
                                       f"golive {passed}/{total} — all pass",
                                       value=passed, expected=total))
            else:
                out.append(CheckResult("d1.golive.count", D, OK,
                                       f"golive {passed}/{total}", value=passed, expected=total))

        # --- track.db mirror health (MP-109) ------------------------------
        # The SQLite mirror is the machine's crash-recovery copy of the track.
        # A historical silent bug left it at 0 bytes while the cycle still
        # logged status:ok. _persist_track now writes an observable flag
        # (track_persist_status.json) AND the file itself is stat'd here so a
        # stale/empty mirror surfaces in monitoring instead of hiding.
        out.append(self._check_track_db_mirror(D))

        # --- off-site backup of the track (separate signal, NOT the mirror) --
        # ``backup_status`` / ``backup_errors`` in the same status file had two
        # writers and ZERO readers (measured 2026-08-05): the last line of
        # recovery for the live track could fail for weeks in total silence.
        # This lives BESIDE the mirror check on purpose — the decoupling of
        # mirror_ok from the off-site backup (cycle_runner._default_track_persister)
        # is deliberate and is not touched.
        out.append(self._check_offsite_backup(D))
        return out

    def _check_offsite_backup(self, D: str) -> CheckResult:
        cid = "d1.track_backup.offsite"
        prev = getattr(self, "_prev_cache", None) or {}
        try:
            verdict, history = _offsite.assess(
                self.data_dir, prev.get("offsite_backup_days"),
                now=self._now_override)
        except Exception as exc:               # noqa: BLE001 — health check must never raise
            # Fail-CLOSED: an unexpected failure of the check is "not measured",
            # never a quiet pass.
            self._offsite_backup_days = prev.get("offsite_backup_days")
            return CheckResult(cid, D, WARNING,
                               "off-site backup UNCHECKED — check raised",
                               error=repr(exc))
        # Carried into the report the monitor already writes (system_health.json)
        # so the day series survives between runs without a second state file.
        self._offsite_backup_days = history
        return CheckResult(cid, D, verdict.severity, verdict.title,
                           value=verdict.evidence.get("streak_days"),
                           expected=_offsite.FAIL_STREAK_CRITICAL_DAYS,
                           evidence=verdict.evidence)

    def _check_track_db_mirror(self, D: str) -> CheckResult:
        cid = "d1.track_db.mirror"
        db = self.data_dir / "track.db"
        flag = self.data_dir / "track_persist_status.json"
        # Prefer the explicit cycle-written flag (carries the reason); fall back
        # to stat'ing track.db directly so a missing flag never hides a 0-byte db.
        try:
            if flag.exists():
                with open(flag, "r", encoding="utf-8") as fh:
                    fd = json.load(fh)
                if fd.get("track_persist_ok") is False:
                    return CheckResult(cid, D, CRITICAL,
                                       f"track.db mirror unhealthy: {fd.get('reason')}",
                                       value=fd.get("db_size_bytes"))
        except Exception as exc:  # noqa: BLE001 — health check must never raise
            return CheckResult(cid, D, WARNING,
                               "track_persist_status.json unreadable", error=str(exc))
        try:
            size = db.stat().st_size if db.exists() else 0
        except OSError as exc:
            return CheckResult(cid, D, WARNING, "track.db stat failed", error=str(exc))
        if size == 0:
            return CheckResult(cid, D, CRITICAL,
                               "track.db is 0 bytes (empty/stub mirror)", value=size)
        return CheckResult(cid, D, OK, f"track.db mirror healthy ({size:,} bytes)", value=size)

    def _check_equity_dates(self, daily: list, D: str) -> CheckResult:
        dates: list[date] = []
        for b in daily:
            dt = _parse_ts((b.get("date") or "") + "T00:00:00") if b.get("date") else None
            if dt:
                dates.append(dt.date())
        issues = []
        for i in range(1, len(dates)):
            delta = (dates[i] - dates[i - 1]).days
            if delta <= 0:
                issues.append(f"non-ascending/dup at {dates[i]}")
            elif delta > 1:
                issues.append(f"gap {delta}d before {dates[i]}")
        if issues:
            return CheckResult("d1.equity.dates", D, WARNING,
                               f"{len(issues)} date anomaly(ies): {issues[0]}",
                               evidence={"issues": issues[:5]})
        return CheckResult("d1.equity.dates", D, OK, "dates strictly ascending, no gaps")

    def _check_adapter_apys(self, adapters: dict, D: str) -> list[CheckResult]:
        out_of_range = []
        none_apys = []
        for name, info in adapters.items():
            if not isinstance(info, dict):
                continue
            apy = info.get("apy")
            if apy is None or not _is_finite_number(apy):
                none_apys.append(name)
                continue
            norm = _normalize_apy(apy, [info.get("live_apy"), info.get("fallback_apy")])
            if norm is not None and not (APY_RANGE_MIN <= norm <= APY_RANGE_MAX):
                out_of_range.append((name, round(norm, 2)))
        res = []
        if out_of_range:
            res.append(CheckResult("d1.adapter.apy_range", D, WARNING,
                                   f"{len(out_of_range)} adapter APY(s) out of {APY_RANGE_MIN}-{APY_RANGE_MAX}%",
                                   evidence={"out_of_range": out_of_range[:8]}))
        else:
            res.append(CheckResult("d1.adapter.apy_range", D, OK, "adapter APYs in plausible range"))
        if none_apys:
            sev = CRITICAL if len(none_apys) >= 3 else WARNING
            res.append(CheckResult("d1.adapter.apy_none", D, sev,
                                   f"{len(none_apys)} adapter(s) with no APY",
                                   evidence={"none": none_apys[:8]}))
        else:
            res.append(CheckResult("d1.adapter.apy_none", D, OK, "all adapters report APY"))
        return res

    # ======================================================================
    # DOMAIN 2 — Protocol Connectivity (network)
    # ======================================================================
    def check_d2_connectivity(self) -> list[CheckResult]:
        D = "d2_connectivity"
        out: list[CheckResult] = []
        # reach
        live_pools = None
        try:
            status, body, _ = _http_get(DEFILLAMA_POOLS, timeout=NET_TIMEOUT)
            if status == 200 and body:
                payload = json.loads(body.decode("utf-8", "replace"))
                live_pools = payload.get("data") if isinstance(payload, dict) else payload
                out.append(CheckResult("d2.defillama.reach", D, OK, "DeFiLlama reachable"))
            else:
                out.append(CheckResult("d2.defillama.reach", D, WARNING,
                                       f"DeFiLlama HTTP {status}"))
        except Exception as exc:           # noqa: BLE001
            out.append(CheckResult("d2.defillama.reach", D, WARNING,
                                   "DeFiLlama unreachable", error=repr(exc)))

        if live_pools is None:
            out.append(CheckResult("d2.defillama.deviation", D, SKIPPED,
                                   skipped_reason="upstream d2.defillama.reach failed"))
            return out

        ad = self.src["adapter"]
        if ad["data"] is None or not isinstance(ad["data"].get("adapters"), dict):
            out.append(CheckResult("d2.defillama.deviation", D, SKIPPED,
                                   skipped_reason="upstream adapter load failed"))
            return out

        out.append(self._check_defillama_deviation(ad["data"]["adapters"], live_pools, D))
        return out

    def _check_defillama_deviation(self, adapters: dict, live_pools, D: str) -> CheckResult:
        # Build a project->live apy map for aave/compound USDC pools (sample)
        # Pick the pool an adapter would actually track: symbol EXACTLY "USDC" and
        # the deepest one for that project.
        #
        # The previous rule — substring "USDC" + first match wins — compared our
        # aave_v3 (3.4315 %) against `SYRUPUSDC` on Monad at 0 % and reported a
        # 100 % deviation: a different asset on a different chain, locked in
        # because it happened to come first in the API's order. The real Ethereum
        # USDC pool sat in the same response at 3.29996 %, i.e. our number was
        # right. An alarm about a comparison it never made is worse than silence:
        # it teaches everyone to ignore the deviation check, or to "fix" a correct
        # value. Deepest-TVL is the honest proxy for "the pool we are in".
        live_by_project: dict[str, float] = {}
        try:
            best_tvl: dict[str, float] = {}
            for p in live_pools:
                if not isinstance(p, dict):
                    continue
                if str(p.get("symbol", "")).strip().upper() != "USDC":
                    continue
                proj = str(p.get("project", "")).lower()
                apy = p.get("apy")
                if not (_is_finite_number(apy) and proj):
                    continue
                tvl = p.get("tvlUsd")
                tvl = float(tvl) if _is_finite_number(tvl) else 0.0
                if proj not in live_by_project or tvl > best_tvl.get(proj, -1.0):
                    live_by_project[proj] = float(apy)
                    best_tvl[proj] = tvl
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d2.defillama.deviation", D, WARNING,
                               "could not parse live pools", error=repr(exc))

        sample = {"aave_v3": "aave-v3", "compound_v3": "compound-v3"}
        worst = None
        for local_name, proj_key in sample.items():
            info = adapters.get(local_name)
            if not isinstance(info, dict):
                continue
            stored = _normalize_apy(info.get("apy"), [info.get("live_apy"), info.get("fallback_apy")])
            live = live_by_project.get(proj_key)
            if stored is None or live is None or stored == 0:
                continue
            dev = abs(live - stored) / stored * 100.0
            if worst is None or dev > worst[2]:
                worst = (local_name, proj_key, dev, stored, live)
        if worst and worst[2] > DEVIATION_PCT:
            n, key, dev, stored, live = worst
            return CheckResult("d2.defillama.deviation", D, WARNING,
                               f"{n} stored {stored:.2f}% vs live {live:.2f}% ({dev:+.0f}%)",
                               value=live, expected=stored,
                               evidence={"pool": key, "live": live, "stored": stored,
                                         "deviation_pct": round(dev, 1)})
        return CheckResult("d2.defillama.deviation", D, OK, "stored APYs track live within tolerance")

    # ======================================================================
    # DOMAIN 3 — Strategy Execution Quality
    # ======================================================================
    def check_d3_strategy_quality(self) -> list[CheckResult]:
        D = "d3_strategy_quality"
        out: list[CheckResult] = []
        eq = self.src["equity"]

        # cycle.ran_today + trend7 depend on equity
        if eq["data"] is None:
            out.append(CheckResult("d3.cycle.ran_today", D, SKIPPED,
                                   skipped_reason="upstream d1.equity.exists failed"))
            out.append(CheckResult("d3.equity.trend7", D, SKIPPED,
                                   skipped_reason="upstream d1.equity.exists failed"))
        else:
            daily = eq["data"].get("daily") or []
            out.append(self._check_cycle_ran_today(daily, D))
            out.append(self._check_trend7(daily, D))

        # tournament differentiated
        tn = self.src["tournament"]
        if tn["data"] is None:
            out.append(CheckResult("d3.tournament.differentiated", D, SKIPPED,
                                   skipped_reason="upstream tournament load failed"))
        else:
            out.append(self._check_differentiated(tn["data"], D))

        # alloc cap (from current_positions)
        out.append(self._check_alloc_cap(D))
        return out

    def _check_cycle_ran_today(self, daily: list, D: str) -> CheckResult:
        if not daily:
            return CheckResult("d3.cycle.ran_today", D, CRITICAL, "no equity bars at all")
        last_raw = daily[-1].get("date")
        last_dt = _parse_ts((last_raw or "") + "T00:00:00") if last_raw else None
        if last_dt is None:
            return CheckResult("d3.cycle.ran_today", D, WARNING, "last bar date unparseable")
        now_local = _local_now()
        stale_days = (now_local.date() - last_dt.date()).days
        if stale_days >= 2:
            # Пропущен как минимум вчерашний цикл — настоящая тревога в любой час,
            # в том числе в окне старта сегодняшнего.
            return CheckResult("d3.cycle.ran_today", D, CRITICAL,
                               f"cycle stale {stale_days}d (last {last_raw})", value=stale_days)
        if stale_days == 1:
            # Вчерашний бар есть, сегодняшнего нет. Это пропуск ТОЛЬКО если срок
            # сегодняшнего цикла уже вышел. Утренний отчёт стоит в расписании на той
            # же минуте, что и цикл, и доходит сюда за секунды: до срока «бара за
            # сегодня ещё нет» — ожидаемое состояние, а не предупреждение.
            hh, mm, src = self._cycle_start()
            start = now_local.replace(hour=hh, minute=mm, second=0, microsecond=0)
            deadline = start + timedelta(minutes=CYCLE_START_GRACE_MIN)
            evidence = {"cycle_start": f"{hh:02d}:{mm:02d}", "cycle_start_source": src,
                        "grace_min": CYCLE_START_GRACE_MIN,
                        "deadline_local": deadline.strftime("%Y-%m-%dT%H:%M"),
                        "now_local": now_local.strftime("%Y-%m-%dT%H:%M:%S")}
            if now_local < start:
                evidence["phase"] = "before_start"
                return CheckResult("d3.cycle.ran_today", D, INFO,
                                   f"cycle not due yet: starts {hh:02d}:{mm:02d} (last {last_raw})",
                                   value=stale_days, evidence=evidence)
            if now_local < deadline:
                evidence["phase"] = "starting"
                return CheckResult("d3.cycle.ran_today", D, INFO,
                                   f"cycle starting: scheduled {hh:02d}:{mm:02d}, due by "
                                   f"{deadline.strftime('%H:%M')} (last {last_raw})",
                                   value=stale_days, evidence=evidence)
            evidence["phase"] = "missed"
            return CheckResult("d3.cycle.ran_today", D, WARNING,
                               f"cycle did not run today (last {last_raw})", value=stale_days,
                               evidence=evidence)
        return CheckResult("d3.cycle.ran_today", D, OK, f"cycle ran today ({last_raw})", value=0)

    def _cycle_start(self) -> tuple[int, int, str]:
        """(час, минута, откуда) старта дневного цикла. Никогда не бросает.

        Читается расписание агента ``CYCLE_AGENT_LABEL`` из манифеста проекта. Любой
        сбой — файла нет, не JSON, агента нет, расписание не ``calendar:ЧЧ:ММ`` —
        даёт ``CYCLE_DEFAULT_START`` и называет причину в третьем поле: проверка
        цикла не должна краснеть или молчать из-за нечитаемого манифеста.
        """
        hh, mm = CYCLE_DEFAULT_START
        try:
            doc = json.loads((self.project_root / "architecture" / "manifest.json")
                             .read_text(encoding="utf-8"))
            for agent in (doc.get("agents") or []):
                if isinstance(agent, dict) and agent.get("label") == CYCLE_AGENT_LABEL:
                    m = _CALENDAR_RE.match(str(agent.get("schedule") or ""))
                    if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
                        return int(m.group(1)), int(m.group(2)), "manifest"
                    return hh, mm, f"default (schedule={agent.get('schedule')!r})"
            return hh, mm, "default (agent not in manifest)"
        except Exception as exc:  # noqa: BLE001
            return hh, mm, f"default ({type(exc).__name__})"

    def _check_trend7(self, daily: list, D: str) -> CheckResult:
        closes = [b.get("close_equity") for b in daily if _is_finite_number(b.get("close_equity"))]
        if len(closes) < 2:
            return CheckResult("d3.equity.trend7", D, INFO, "insufficient data for trend")
        window = closes[-8:] if len(closes) >= 8 else closes
        start, end = window[0], window[-1]
        pct = (end - start) / start * 100.0 if start else 0.0
        if pct < TREND_DECLINE_PCT:
            return CheckResult("d3.equity.trend7", D, WARNING,
                               f"7d equity declining {pct:.2f}%", value=round(pct, 2))
        direction = "growing" if pct > 0.05 else "flat"
        return CheckResult("d3.equity.trend7", D, INFO,
                           f"7d equity {direction} ({pct:+.2f}%)", value=round(pct, 2))

    def _check_differentiated(self, tdata: dict, D: str) -> CheckResult:
        strat = strat_list(tdata)
        apys = []
        for s in strat:
            if isinstance(s, dict):
                v = s.get("paper_apy", s.get("apy"))
                if _is_finite_number(v):
                    apys.append(float(v))
        if len(apys) < 2:
            return CheckResult("d3.tournament.differentiated", D, INFO,
                               "insufficient strategies to assess differentiation")
        spread = max(apys) - min(apys)
        if spread < 1e-9:
            return CheckResult("d3.tournament.differentiated", D, WARNING,
                               "all strategy APYs identical (engine likely stuck)",
                               value=0.0)
        return CheckResult("d3.tournament.differentiated", D, OK,
                           f"strategy APYs differentiated (spread {spread:.2f}%)",
                           value=round(spread, 3))

    def _check_alloc_cap(self, D: str) -> CheckResult:
        pos = self.src["positions"]
        if pos["data"] is None or not isinstance(pos["data"].get("positions"), dict):
            return CheckResult("d3.alloc.cap", D, WARNING,
                               "current_positions.json missing/unreadable",
                               error=(pos["error"] or "no positions key"))
        positions = {k: v for k, v in pos["data"]["positions"].items() if _is_finite_number(v)}
        # Denominator = TOTAL capital (same base as policy.concentration_pct); a deployed-only
        # base overstates weights whenever cash > 0. No fallback to the deployed sum — an
        # invented denominator is what produced the original false positive.
        capital = pos["data"].get("capital_usd")
        if not _is_finite_number(capital) or capital <= 0:
            return CheckResult("d3.alloc.cap", D, SKIPPED,
                               skipped_reason="no usable capital_usd in current_positions.json")
        adapters = (self.src["adapter"]["data"] or {}).get("adapters") \
            if self.src["adapter"]["data"] else None
        over, approaching = [], []
        for k, v in positions.items():
            pct = v / capital * 100.0
            tier_raw = adapters.get(k, {}).get("tier") if isinstance(adapters, dict) else None
            tier, _unknown = _normalize_tier(tier_raw)
            cap = ALLOC_CAP_T1_PCT if tier == "T1" else ALLOC_CAP_T2_PCT
            if pct > cap + 1e-9:
                over.append((k, round(pct, 1), cap))
            elif pct > ALLOC_CAP_APPROACH * cap:
                approaching.append((k, round(pct, 1), cap))
        if over:
            over.sort(key=lambda x: -x[1])
            return CheckResult("d3.alloc.cap", D, WARNING,
                               f"{over[0][0]} weight {over[0][1]}% of total > {over[0][2]:.0f}% cap",
                               value=over[0][1], evidence={"over_cap": over[:5]})
        if approaching:
            approaching.sort(key=lambda x: -x[1])
            return CheckResult("d3.alloc.cap", D, INFO,
                               f"{approaching[0][0]} at {approaching[0][1]}% of total "
                               f"(>= {ALLOC_CAP_APPROACH:.0%} of {approaching[0][2]:.0f}% cap)",
                               value=approaching[0][1],
                               evidence={"approaching": approaching[:5]})
        return CheckResult("d3.alloc.cap", D, OK,
                           "all allocations within tier caps of total capital")

    # ======================================================================
    # DOMAIN 4 — External Services (network, independent probes)
    # ======================================================================
    def check_d4_external(self) -> list[CheckResult]:
        D = "d4_external"
        probes = [
            ("d4.earndefi", self._probe_earndefi),
            ("d4.github_raw", self._probe_github_raw),
            ("d4.github_rate", self._probe_github_rate),
            ("d4.local_api", self._probe_local_api),
        ]
        results: dict[str, CheckResult] = {}
        with ThreadPoolExecutor(max_workers=5) as ex:
            futs = {ex.submit(fn): cid for cid, fn in probes}
            for fut, cid in list(futs.items()):
                try:
                    results[cid] = fut.result(timeout=NET_TIMEOUT + 5)
                except Exception as exc:   # noqa: BLE001
                    results[cid] = CheckResult(cid, D, WARNING,
                                               "probe failed/timeout", error=repr(exc))
        return [results[cid] for cid, _ in probes]

    def _probe_earndefi(self) -> CheckResult:
        D = "d4_external"
        try:
            status, _, _ = _http_get(EARNDEFI, timeout=NET_TIMEOUT)
            if status == 200:
                return CheckResult("d4.earndefi", D, OK, "earn-defi.com 200")
            return CheckResult("d4.earndefi", D, WARNING, f"earn-defi.com HTTP {status}")
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d4.earndefi", D, WARNING, "earn-defi.com unreachable", error=repr(exc))

    def _probe_github_raw(self) -> CheckResult:
        D = "d4_external"
        try:
            status, _, _ = _http_get(GITHUB_RAW, timeout=NET_TIMEOUT)
            if status == 200:
                return CheckResult("d4.github_raw", D, OK, "github raw 200")
            return CheckResult("d4.github_raw", D, WARNING, f"github raw HTTP {status}")
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d4.github_raw", D, WARNING, "github raw unreachable", error=repr(exc))

    def _probe_github_rate(self) -> CheckResult:
        D = "d4_external"
        # Authenticate via Keychain PAT when available: the autopush pipeline uses
        # the same authenticated token (ceiling 5000/hr), so this probe must measure
        # the budget actually consumed by the system — NOT the anonymous 60/hr pool,
        # which is structurally below GITHUB_RATE_FLOOR (100) and would WARN forever.
        extra_headers = None
        authed = False
        try:
            from spa_core.utils.keychain import get_github_pat
            pat = get_github_pat()
            if pat:
                extra_headers = {"Authorization": f"Bearer {pat}"}
                authed = True
        except Exception:                  # noqa: BLE001 — Keychain absent (CI/sandbox)
            extra_headers = None
        try:
            status, body, hdrs = _http_get(GITHUB_API_RATE, timeout=NET_TIMEOUT,
                                           want_headers=True, extra_headers=extra_headers)
            remaining = hdrs.get("x-ratelimit-remaining")
            limit_hdr = hdrs.get("x-ratelimit-limit")
            if (remaining is None or limit_hdr is None) and body:
                try:
                    rate = json.loads(body.decode()).get("rate", {})
                    remaining = remaining if remaining is not None else rate.get("remaining")
                    limit_hdr = limit_hdr if limit_hdr is not None else rate.get("limit")
                except Exception:          # noqa: BLE001
                    pass
            rem = int(remaining) if remaining is not None else None
            limit = int(limit_hdr) if limit_hdr is not None else None
            # Unauthenticated ceiling is 60/hr — strictly below the 100 floor, so a
            # "low" reading there is an expected environment property (no PAT), not a
            # system fault. Report it as INFO/advisory rather than a domain WARNING.
            if not authed and limit is not None and limit <= GITHUB_RATE_FLOOR:
                return CheckResult("d4.github_rate", D, INFO,
                                   f"GitHub rate unauthenticated ({rem}/{limit}) — no PAT, advisory",
                                   value=rem, expected=limit)
            if rem is not None and rem <= GITHUB_RATE_FLOOR:
                return CheckResult("d4.github_rate", D, WARNING,
                                   f"GitHub rate-limit low ({rem}/{limit})", value=rem,
                                   expected=limit)
            return CheckResult("d4.github_rate", D, OK,
                               f"GitHub rate-limit ok ({rem}/{limit})", value=rem,
                               expected=limit)
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d4.github_rate", D, WARNING, "GitHub rate API unreachable", error=repr(exc))

    def _probe_local_api(self) -> CheckResult:
        D = "d4_external"
        try:
            status, _, _ = _http_get(LOCAL_API, timeout=NET_TIMEOUT)
            return CheckResult("d4.local_api", D, OK, f"local API {status}")
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d4.local_api", D, WARNING, "local API (8765) no response", error=repr(exc))

    # ======================================================================
    # DOMAIN 5 — Code Integrity (subprocess + fs)
    # ======================================================================
    def check_d5_code_integrity(self) -> list[CheckResult]:
        D = "d5_code_integrity"
        out: list[CheckResult] = []
        out.append(self._probe_import_adapters(D))
        out.append(self._probe_import_cycle_runner(D))
        out.append(self._check_secrets(D))
        out.append(self._probe_deployment_drift(D))
        # «Это тот код, который мы приняли?» и «способен ли флот стартовать?» —
        # два РАЗНЫХ вопроса (`.claude/rules/deployment.md`), и до #443 второй
        # никто не задавал по расписанию. Порядок соседства намеренный: рядом
        # видно, что зелёный drift ничего не говорит о способности стартовать.
        out.append(self._probe_deployment_acceptance(D))
        out.append(self._check_pat_rotation(D))
        # Соседство намеренное и оно же — урок 24.11 (ADR-1094): выше спрашивают
        # КАЛЕНДАРЬ («прошло ли 90 дней от нашей записи»), ниже — СОСТОЯНИЕ («принимает
        # ли GitHub наш ключ прямо сейчас»). Зелёный ответ на первый вопрос не говорит
        # о втором ничего: 24.11 записанная дата совпала со смертью ключа случайно.
        out.append(self._check_pat_token_alive(D))
        # Третий вопрос о ТОМ ЖЕ ключе, и соседство опять намеренное: выше —
        # «принимает ли GitHub ключ», здесь — «а УМЕЕТ ли принятый ключ то, ради
        # чего он у нас есть». Замер 2026-11-28 (ADR-1128): оба сторожа выше зелены
        # на ключе, которым НЕЛЬЗЯ заказать контрольный прогон CI (`dispatches` →
        # 403), то есть «вердикт CI о моём коммите» выходит НЕ ИЗМЕРЕН у каждого
        # цикла. «Ключ ЖИВ» не говорит о способности ровно так же, как «ключ ЕСТЬ»
        # не говорил о живости (ADR-1094).
        out.append(self._check_pat_token_capable(D))
        return out

    def _check_pat_rotation(self, D: str) -> CheckResult:
        """Is the GitHub PAT (the key that pushes our own code) overdue for rotation?

        Until 2026-08-26 nothing called ``scripts/pat_rotation_helper.py`` at all — it
        sat in ``unwired_scripts_baseline.json`` as a guard with no caller
        (`inbox-podklyuchit-strazha-rotatsii-pat-k-ezhed`). A stale credential going
        unnoticed is exactly the kind of silent failure this domain exists to catch.

        Fail-CLOSED per this repo's convention: "date not known" is WARNING, not OK —
        an unmeasured rotation date must never read as a healthy one.
        """
        name = "d5.security.pat_rotation"
        # Дверь к стражу ОДНА на оба вопроса о ключе (`_load_pat_guard`): своя копия
        # ввоза у каждого означала бы, что календарный и состоянческий вердикты могут
        # прийти из РАЗНЫХ деревьев, и расхождение деревьев читалось бы как
        # расхождение о ключе.
        prh, load_err = self._load_pat_guard()
        if prh is None:
            return CheckResult(name, D, WARNING,
                               "PAT rotation guard unavailable in this checkout — "
                               "rotation date is UNVERIFIED",
                               error=load_err)
        try:
            status = prh._compute_status(prh._load_state())
        except Exception as exc:  # noqa: BLE001 — a probe never breaks the monitor
            return CheckResult(name, D, WARNING,
                               "PAT rotation check raised — rotation date is UNVERIFIED",
                               error="{}: {}".format(type(exc).__name__, exc))
        if not status.get("rotation_date_known"):
            return CheckResult(name, D, WARNING,
                               "PAT rotation date NOT KNOWN — run "
                               "`python3 scripts/pat_rotation_helper.py --mark-rotated` "
                               "after the next real rotation",
                               error=status.get("unknown_reason"))
        if status["is_overdue"]:
            return CheckResult(name, D, CRITICAL,
                               f"PAT rotation overdue since {status['next_rotation']}")
        # Лестница сдвинута ADR-1094. До 24.11 CRITICAL начинался ТОЛЬКО с `is_overdue`,
        # то есть на СЛЕДУЮЩИЙ день после срока: в день смерти ключа этот сторож сказал
        # `WARNING … (0 days)` — девятым предупреждением из девяти, и доставка встала
        # через 45 минут. Авария обязана наступать ДО остановки, а не после.
        window = status.get("is_critical_window")
        if window is None:
            # Ключа нет ⇒ сдвиг лестницы НЕ ИЗМЕРЕН этим деревом; молча вернуться к
            # прежнему порогу значило бы снять ADR-1094 без единой строки об этом.
            if status["needs_rotation_soon"]:
                return CheckResult(name, D, WARNING,
                                   f"PAT rotation due soon: {status['next_rotation']} "
                                   f"({status['days_until_rotation']} days)",
                                   error="is_critical_window отсутствует: сторож в этом "
                                         "дереве старше ADR-1094, порог аварии НЕ ИЗМЕРЕН")
        elif window:
            return CheckResult(name, D, CRITICAL,
                               f"PAT rotation due in {status['days_until_rotation']} days "
                               f"({status['next_rotation']}) — delivery stops when it lapses")
        if status["needs_rotation_soon"]:
            return CheckResult(name, D, WARNING,
                               f"PAT rotation due soon: {status['next_rotation']} "
                               f"({status['days_until_rotation']} days)")
        return CheckResult(name, D, OK,
                           f"PAT rotation OK — next due {status['next_rotation']} "
                           f"({status['days_until_rotation']} days)")

    def _check_pat_token_alive(self, D: str) -> CheckResult:
        """Does GitHub still ACCEPT the key that pushes our code? (2026-11-24, ADR-1094)

        A different question from ``_check_pat_rotation`` above, and the difference is
        the whole point. On 2026-11-24 the single ``GITHUB_PAT_SPA`` died, every road to
        origin closed, and the rotation guard — in the very build taken 45 minutes
        earlier — said ``WARNING "PAT rotation due soon: 2026-11-24 (0 days)"``. It was
        right about its own question and silent about this one: the recorded due date
        matched the death by coincidence, and nothing in this repository had ever asked
        GitHub for the token's actual state (ADR-1093).

        Three outcomes, never collapsed (invariant #17):
          · rejected  — the service refuses the key ⇒ CRITICAL, delivery is stopped;
          · unmeasured — no key in the keychain, no network, or an answer that is
            neither acceptance nor refusal ⇒ WARNING with the named reason. Never OK:
            "not measured" must not read as "the key is fine";
          · alive     — OK, and the expiration the SERVICE declares is reported, because
            that is the real deadline; ours is a note we wrote ourselves.
        """
        name = "d5.security.pat_token_alive"
        prh, err = self._load_pat_guard()
        if prh is None:
            return CheckResult(name, D, WARNING,
                               "PAT guard unavailable in this checkout — whether GitHub "
                               "still accepts the delivery key is UNMEASURED",
                               error=err)
        if not hasattr(prh, "probe_token_liveness"):
            return CheckResult(name, D, WARNING,
                               "PAT guard in this checkout cannot ask GitHub about the "
                               "key (pre-ADR-1094) — token state is UNMEASURED",
                               error="scripts/pat_rotation_helper.probe_token_liveness отсутствует")
        try:
            status = prh._compute_status(prh._load_state())
            result = prh.probe_token_liveness(
                recorded_next_rotation=status.get("next_rotation"))
        except Exception as exc:  # noqa: BLE001 — a probe never breaks the monitor
            return CheckResult(name, D, WARNING,
                               "PAT token probe raised — token state is UNMEASURED",
                               error="{}: {}".format(type(exc).__name__, exc))

        liveness = result.get("liveness")
        evidence = {k: v for k, v in result.items() if k != "reason"}

        if liveness == getattr(prh, "TOKEN_REJECTED", "rejected"):
            return CheckResult(name, D, CRITICAL,
                               "GitHub REJECTS the delivery key — no push, no site "
                               "publish, no CI run until it is replaced",
                               value=liveness, expected="alive",
                               evidence=evidence, error=result.get("reason"))
        if liveness == getattr(prh, "TOKEN_ALIVE", "alive"):
            declared = result.get("declared_expiration") or "not declared by the service"
            title = f"GitHub accepts the delivery key — service-declared expiry {declared}"
            if result.get("record_vs_declared") == "differs":
                # Расхождение записи с объявленным сроком — САМОСТОЯТЕЛЬНАЯ находка:
                # наш календарь считает не про этот ключ. Тихо переписать запись
                # значило бы стереть единственный след этого.
                return CheckResult(name, D, WARNING, title + " — but our recorded date "
                                   "disagrees with it", value=liveness,
                                   evidence=evidence,
                                   error=result.get("record_vs_declared_detail"))
            return CheckResult(name, D, OK, title, value=liveness, evidence=evidence)
        return CheckResult(name, D, WARNING,
                           "Whether GitHub accepts the delivery key is UNMEASURED",
                           value=liveness, expected="alive",
                           evidence=evidence, error=result.get("reason"))

    def _check_pat_token_capable(self, D: str) -> CheckResult:
        """Does the LIVE key still CARRY the rights we use it with? (2026-11-28, ADR-1128)

        The third question about one key, and the third is not implied by the first
        two. On 2026-11-28 both siblings above were green on the key the owner had
        just issued — and ``POST /actions/workflows/ci-control.yml/dispatches``
        answered **403 "Resource not accessible by personal access token"**: no
        control CI run can be ordered, so every cycle's "CI verdict about my commit"
        comes out UNMEASURED. The cause was ours: the rotation card and
        ``docs/GITHUB_CREDENTIALS.md`` asked the owner for Contents RW + Workflows
        RW, and ``workflow_dispatch`` is gated by the **Actions** permission, which
        no line ever asked for.

        The write-permission probe does not write: it sends a request of the SAME
        SHAPE at a deliberately ABSENT target, because GitHub checks the grant before
        the target exists (403 ⇒ no right · 404/422 "no such target" ⇒ right present).

        Three outcomes, never collapsed (invariant #17): a named missing right is
        CRITICAL — delivery of a measurement is stopped, and only the owner can grant
        it; unmeasured is WARNING with the reason; all probed doors green is OK, and
        the OK line states its own denominator, because doors answered by the public
        repo's visibility prove nothing about the grant.
        """
        name = "d5.security.pat_token_capable"
        prh, err = self._load_pat_guard()
        if prh is None:
            return CheckResult(name, D, WARNING,
                               "PAT guard unavailable in this checkout — whether the "
                               "delivery key CARRIES the rights we use is UNMEASURED",
                               error=err)
        if not hasattr(prh, "probe_token_capabilities"):
            return CheckResult(name, D, WARNING,
                               "PAT guard in this checkout cannot ask GitHub what the "
                               "key is ALLOWED to do (pre-ADR-1128) — capability is "
                               "UNMEASURED",
                               error="scripts/pat_rotation_helper.probe_token_capabilities "
                                     "отсутствует")
        try:
            result = prh.probe_token_capabilities()
        except Exception as exc:  # noqa: BLE001 — a probe never breaks the monitor
            return CheckResult(name, D, WARNING,
                               "PAT capability probe raised — capability is UNMEASURED",
                               error="{}: {}".format(type(exc).__name__, exc))

        verdict = result.get("verdict")
        denominator = ("doors declared {declared_doors}, with a harmless probe "
                       "{measured_doors} (visibility answers {answered_by_visibility}, "
                       "no harmless probe {no_safe_probe})").format(**{
                           k: result.get(k) for k in
                           ("declared_doors", "measured_doors",
                            "answered_by_visibility", "no_safe_probe")})
        evidence = {k: v for k, v in result.items() if k != "doors"}
        evidence["doors"] = [
            {"key": r.get("key"), "state": r.get("state"),
             "permission": r.get("permission"), "http_status": r.get("http_status")}
            for r in result.get("doors", [])
        ]

        if verdict == getattr(prh, "CAP_CANNOT", "cannot"):
            missing = [r for r in result.get("doors", [])
                       if r.get("state") == getattr(prh, "CAP_CANNOT", "cannot")]
            named = ", ".join("{} ({})".format(r.get("key"), r.get("permission"))
                              for r in missing)
            lower_bound = ""
            if result.get("unmeasured"):
                lower_bound = (" — and {} door(s) UNMEASURED beside it, so this count "
                               "is a stated lower bound").format(result["unmeasured"])
            return CheckResult(name, D, CRITICAL,
                               "The LIVE delivery key LACKS a right we use it with: "
                               + named + lower_bound
                               + " — only the owner can grant it",
                               value=verdict, expected="can",
                               evidence=evidence,
                               error="; ".join(str(r.get("reason")) for r in missing))
        if verdict == getattr(prh, "CAP_CAN", "can"):
            return CheckResult(name, D, OK,
                               "The delivery key carries every right we could probe "
                               "without writing — " + denominator,
                               value=verdict, evidence=evidence)
        unmeasured = [r for r in result.get("doors", [])
                      if r.get("state") == getattr(prh, "CAP_UNMEASURED", "unmeasured")]
        return CheckResult(name, D, WARNING,
                           "Whether the delivery key carries the rights we use is "
                           "UNMEASURED — " + denominator,
                           value=verdict, expected="can", evidence=evidence,
                           error="; ".join(str(r.get("reason")) for r in unmeasured)
                                 or result.get("verdict"))

    def _load_pat_guard(self):
        """Ввозит `scripts/pat_rotation_helper.py` ИЗ ТОГО ЖЕ дерева. ``(mod|None, err)``.

        Одна дверь на оба вопроса о ключе: разойдись они — один сторож судил бы по
        одному сторожу, второй по другому, и расхождение деревьев читалось бы как
        расхождение вердиктов.
        """
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "_pat_rotation_helper_probe",
                str(self.project_root / "scripts" / "pat_rotation_helper.py"),
            )
            prh = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(prh)
            return prh, None
        except Exception as exc:  # noqa: BLE001
            return None, "{}: {}".format(type(exc).__name__, exc)

    def _probe_deployment_drift(self, D: str) -> CheckResult:
        """Is the code running here the code that was delivered? (2026-08-03)

        This domain is called "Code Integrity", and until now it only probed that
        modules IMPORT — "does the code run?", never "is this the code we shipped?".
        A green light on the wrong question: three accepted ADRs sat on origin/main
        while the daily cycle ran a checkout 409 commits behind on another branch,
        still ranking 40 % of the book on a literal, and every check stayed green.

        Fail-CLOSED: if the comparison cannot be made, report UNCHECKED — never OK.
        """
        name = "d5.deployment.drift"
        try:
            from spa_core.monitoring.deployment_drift_monitor import (
                CRITICAL as _DRIFT_CRITICAL,
                OK as _DRIFT_OK,
                UNCHECKED as _DRIFT_UNCHECKED,
                run_deployment_drift_monitor,
            )
        except Exception as exc:  # noqa: BLE001
            return CheckResult(
                name, D, WARNING,
                "deployment-drift guard unavailable in this checkout — the "
                "version of the running code is UNVERIFIED",
                error="{}: {}".format(type(exc).__name__, exc))
        try:
            # Персистящий вариант, а НЕ `check_deployment_drift`. Замер 31.08 (#443):
            # `data/deployment_drift.json` протух на 19 суток (12.08) — проверка жила
            # внутри этого зонда, а файл, по которому её видно снаружи, не обновлял
            # никто. Артефакт с этого момента пишет тот, кто проверку и запускает.
            # Каталог назван ЯВНО, в отличие от приёмки ниже: у дрейфа `data_dir`
            # — это только «куда писать», никакой свежести по нему не судят, а
            # `run_deployment_drift_monitor` при `None` берёт корень СВОЕГО модуля
            # и промахивается мимо дерева, о котором спросили.
            doc = run_deployment_drift_monitor(
                data_dir=Path(self.data_dir), repo_root=self.project_root)
        except Exception as exc:  # noqa: BLE001 — a probe never breaks the monitor
            return CheckResult(name, D, WARNING,
                               "deployment-drift check raised — version UNVERIFIED",
                               error="{}: {}".format(type(exc).__name__, exc))

        unchecked_reason = doc.get("unchecked_reason")
        detail = "; ".join(doc.get("reasons") or []) or (unchecked_reason or "")
        status = doc.get("status")
        if status == _DRIFT_OK:
            return CheckResult(name, D, OK,
                               "running code matches {}".format(doc.get("remote_ref")))
        if status == _DRIFT_UNCHECKED:
            return CheckResult(name, D, WARNING,
                               "deployment drift UNCHECKED — version unverified",
                               error=unchecked_reason)
        if status == _DRIFT_CRITICAL:
            return CheckResult(name, D, CRITICAL,
                               "running code is NOT the delivered code", error=detail)
        return CheckResult(name, D, WARNING, "delivered work is not running here",
                           error=detail)

    def _acceptance_data_dir(self):
        """Каталог для приёмки — и когда его НЕ называть.

        `None` означает «спроси у `repo_root`», и это не мелочь: `run_acceptance`
        решает по `data_dir is None`, мерит ли она живое дерево прода или
        git-checkout (`measuring_from_worktree`). Назвать каталог явно, когда он
        и так дефолтный, значит снять этот вопрос — и получить уверенное
        «просроченных артефактов нет», посчитанное по worktree, где mtime свеж
        ПО ПОСТРОЕНИЮ (см. `deployment_acceptance._data_dir_for`). Явный каталог
        передаётся только тогда, когда вызывающий действительно указал другой
        (тесты, песочница), — иначе адресат тот же, а заслон остался бы снят.
        """
        default = self.project_root / "data"
        return None if Path(self.data_dir) == default else Path(self.data_dir)

    def _probe_deployment_acceptance(self, D: str) -> CheckResult:
        """Способен ли этот флот вообще СТАРТОВАТЬ? (2026-08-31, цикл #443)

        Третий из трёх деплой-вопросов `.claude/rules/deployment.md`, и до сегодня
        единственный без вызывающего: замер 28.08 (`inbox-storozh-sposoben-li-flot-
        startovat-nikem`) не нашёл ни launchd-агента, ни шага цикла, ни workflow —
        `deployment_acceptance` работал ровно тогда, когда о нём вспоминала живая
        сессия. Соседи по вопросу подключены оба (`deployment_drift` — этим же
        доменом, `agent_health` — своим агентом), так что дыра была именно здесь.

        Правило само говорит, что ни один из трёх не заменяет другого: «это тот
        код, который мы приняли» (drift), «способен ли флот стартовать»
        (acceptance) и «агенты реально работают» (health) — три разных вопроса.
        Зелёный ответ на один никогда не есть ответ на два других; на этом
        04.08 потеряли пять часов при 67 мёртвых агентах из 69.

        Установка отдельного launchd-агента автономному циклу запрещена (инв. 12),
        поэтому сторож зовётся шагом уже существующего дважды-в-сутки прогона.
        Стоимость измерена 31.08 в проде: d5 без него 1.6–2.7 с, сама приёмка
        4.6 с ⇒ ~6.3 с при бюджете домена 30 с. Бюджет НЕ трогаем: подкрутить
        циферблат под новую проверку — это починить отчёт, а не систему.

        Fail-CLOSED: всё, что не удалось установить, — не зачёт.
        """
        name = "d5.deployment.acceptance"
        try:
            from spa_core.monitoring.deployment_acceptance import (
                CRITICAL as _ACC_CRITICAL,
                OK as _ACC_OK,
                WARNING as _ACC_WARNING,
                run_acceptance,
            )
        except Exception as exc:  # noqa: BLE001
            return CheckResult(
                name, D, WARNING,
                "deployment-acceptance guard unavailable in this checkout — "
                "whether the fleet can start is UNVERIFIED",
                error="{}: {}".format(type(exc).__name__, exc))
        try:
            # write=True: квитанция `data/deployment_acceptance.json` и есть то,
            # чем сторожа видно снаружи. Без файла «сторож молчит» неотличимо от
            # «сторож согласен» — ровно та слепота, из-за которой он и завёлся.
            doc = run_acceptance(data_dir=self._acceptance_data_dir(),
                                 repo_root=self.project_root, write=True)
        except Exception as exc:  # noqa: BLE001 — a probe never breaks the monitor
            return CheckResult(name, D, WARNING,
                               "deployment-acceptance check raised — whether the "
                               "fleet can start is UNVERIFIED",
                               error="{}: {}".format(type(exc).__name__, exc))

        status = doc.get("status")
        detail = "; ".join(doc.get("reasons") or [])
        if status == _ACC_OK:
            return CheckResult(
                name, D, OK,
                "fleet can start: {} entrypoints executable, {} agent(s) import "
                "their launch target".format(doc.get("entrypoints_total"),
                                             doc.get("entrypoint_imports_ok")),
                evidence=detail or None)
        if status == _ACC_CRITICAL:
            return CheckResult(name, D, CRITICAL,
                               "fleet CANNOT start — agents are dead or die on launch",
                               error=detail)
        if status == _ACC_WARNING:
            return CheckResult(name, D, WARNING,
                               "fleet start-ability only PARTLY established",
                               error=detail)
        # Незнакомый статус — не зачёт (fail-CLOSED, инв. #2).
        return CheckResult(name, D, WARNING,
                           "deployment acceptance returned an unknown verdict "
                           "{!r} — treated as UNVERIFIED".format(status),
                           error=detail)

    def _run_import(self, code: str) -> tuple[bool, str]:
        try:
            res = subprocess.run([sys.executable, "-c", code],
                                 cwd=str(self.project_root), capture_output=True,
                                 text=True, timeout=SUBPROC_TIMEOUT)
            return res.returncode == 0, (res.stderr or res.stdout).strip()[-300:]
        except subprocess.TimeoutExpired:
            return False, "import timed out"
        except Exception as exc:           # noqa: BLE001
            return False, repr(exc)

    def _probe_import_adapters(self, D: str) -> CheckResult:
        modules = self._t1_adapter_modules()
        code = "import importlib\n" + "".join(
            f"importlib.import_module({m!r})\n" for m in modules
        ) + "print('OK')"
        ok, msg = self._run_import(code)
        if ok:
            return CheckResult("d5.import.adapters", D, OK,
                               f"{len(modules)} T1 adapter modules import clean")
        return CheckResult("d5.import.adapters", D, CRITICAL,
                           "T1 adapter import failed", error=msg)

    def _probe_import_cycle_runner(self, D: str) -> CheckResult:
        ok, msg = self._run_import("import spa_core.paper_trading.cycle_runner; print('OK')")
        if ok:
            return CheckResult("d5.import.cycle_runner", D, OK, "cycle_runner imports clean")
        return CheckResult("d5.import.cycle_runner", D, CRITICAL,
                           "cycle_runner import failed", error=msg)

    # A credential-shaped value: a long run of high-entropy characters, or an
    # explicit assignment to a secret-ish key. Deliberately broad — a false
    # CONFIRMATION is cheap (a human looks), a missed real key is not.
    _SECRET_VALUE_RE = re.compile(
        r"(?:[A-Za-z0-9_\-]{32,}"                       # long opaque token / hex / base64
        r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"           # PEM key
        r"|(?:api[_-]?key|secret|token|password|passwd|pat)\s*[:=]\s*[\"\']?[A-Za-z0-9_\-]{16,})",
        re.IGNORECASE)
    _SECRET_SCAN_BYTES = 65536

    # ── Публичные по построению формы (ADR-281) ─────────────────────────────────────
    # Ветка «длинная непрозрачная строка» ловит ЛЮБОЙ прогон из 32+ символов, а этот
    # проект сам пишет такие строки в карточки, ADR и журналы: адреса контрактов,
    # хеши цепочки (`entry_hash`, `commitment_hash`), `pool_id` из DeFiLlama. Замер
    # 2026-09-09: единственный CRITICAL утреннего отчёта — карточка владельца
    # `owner-decision-chetyre-tysyachi-dollarov-edut-v-token-f.md`, и её единственное
    # совпадение — публичный адрес контракта. Будучи единственным CRITICAL, он красил
    # владельцу ВЕСЬ отчёт («КРИТИЧНО — сбой: целостность кода») и заслонял остальное —
    # ровно тот эффект, про который предупреждает докстринг `_check_secrets` ниже.
    #
    # Поэтому такие формы вырезаются из текста ПЕРЕД поиском. Это не ослабление: у них
    # нет свойства секрета — они публикуются нами же и проверяются третьей стороной.
    # Настоящие ключи (PAT `ghp_…`, AWS `AKIA…`, PEM, присваивание `token: …`) сохраняют
    # прежний вердикт, и на каждую форму стоит контроль в обе стороны.
    _PUBLIC_BY_CONSTRUCTION_RE = re.compile(
        r"0x[0-9a-fA-F]{40}\b"                                                  # адрес EVM
        r"|0x[0-9a-fA-F]{64}\b"                                                  # хеш транзакции
        r"|\b[0-9a-f]{64}\b"                                                     # sha256 (наши цепочки)
        r"|\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",    # UUID (pool_id)
    )

    def _file_holds_secret_value(self, path: str) -> Optional[bool]:
        """Does the file actually CONTAIN something credential-shaped?

        ``None`` when it could not be read — unknown is never reported as clean.
        """
        try:
            # NB: the attribute is ``project_root`` — a wrong name here made every
            # file unreadable, and "unreadable ⇒ suspected" then reported clean
            # files as confirmed credentials. Fail-CLOSED only helps when the
            # path resolves; otherwise it manufactures the alarm it should catch.
            root = str(getattr(self, "project_root", ""))
            full = os.path.join(root, path) if not os.path.isabs(path) else path
            if os.path.isdir(full):
                return None
            with open(full, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read(self._SECRET_SCAN_BYTES)
            # ADR-281: публичные по построению строки не являются учётными данными.
            # Вырезаются ДО поиска, а не после: иначе они же и дают совпадение.
            text = self._PUBLIC_BY_CONSTRUCTION_RE.sub(" ", text)
            return bool(self._SECRET_VALUE_RE.search(text))
        except Exception:  # noqa: BLE001 — unreadable ⇒ unknown, not clean
            return None

    def _check_secrets(self, D: str) -> CheckResult:
        """Untracked files that look like credentials — confirmed by CONTENT.

        The name alone is not evidence. This check matched only the BASENAME, so a
        markdown card titled "rotate the exposed secret" and a protocol
        `token_emission_log.json` both raised CRITICAL — and being the only
        CRITICAL, they masked the rest of the report. Meanwhile neither holds a
        credential.

        The protection is NOT weakened: a real key file still trips, because a key
        is a long high-entropy string and that is what is now looked for. What
        changed is the burden of proof — CRITICAL is reserved for a file whose
        CONTENT is credential-shaped; a name-only match is reported as WARNING
        (visible, named, actionable) rather than silence or alarm. Unreadable
        files count as suspected, never as clean.

        **Второй заход на тот же дефект (ADR-281, 2026-09-09).** Содержимое стало
        доказательством, но «длинная непрозрачная строка» — не только ключ: этот
        проект сам пишет в карточки и решения адреса контрактов, хеши своих цепочек и
        `pool_id`. Единственный CRITICAL утреннего отчёта владельцу оказался публичным
        адресом контракта в его же карточке — и, будучи единственным CRITICAL, красил
        весь отчёт. Публичные по построению формы теперь вырезаются до поиска
        (``_PUBLIC_BY_CONSTRUCTION_RE``); всё остальное судится как прежде.
        """
        confirmed, suspected = [], []
        for path in self._git_untracked:
            base = os.path.basename(path.rstrip("/"))
            if path.endswith(_SECRET_SAFE_SUFFIXES):
                continue
            if not _SECRET_RE.search(base):
                continue
            holds = self._file_holds_secret_value(path)
            (confirmed if holds is not False else suspected).append(path)
        if confirmed:
            return CheckResult("d5.security.secrets", D, CRITICAL,
                               f"{len(confirmed)} untracked file(s) hold a credential-shaped value",
                               evidence={"paths": confirmed[:10], "name_only": suspected[:10]})
        if suspected:
            return CheckResult("d5.security.secrets", D, WARNING,
                               f"{len(suspected)} untracked file(s) named like a secret "
                               f"but holding no credential-shaped value",
                               evidence={"paths": suspected[:10]})
        return CheckResult("d5.security.secrets", D, OK, "no untracked secret-like files")

    # ======================================================================
    # DOMAIN 6 — Financial Risk Gates
    # ======================================================================
    def check_d6_risk_gates(self) -> list[CheckResult]:
        D = "d6_risk_gates"
        # Each gate is isolated: a transient error in ONE sub-check (e.g. a
        # data/*.json being rewritten under us by a live agent during a test or
        # an in-flight cycle) is reported as a WARNING for THAT gate only — it
        # must NOT abort the whole domain and blank the other gates' verdicts.
        # On the happy path (all sub-checks succeed) the output is identical, so
        # this only changes the rare error path and makes d6 order/state-robust.
        gates = (
            ("d6.t2.cap", self._check_t2_cap),
            ("d6.health", self._check_portfolio_health),
            ("d6.red_flags", self._check_red_flags),
            ("d6.killswitch", self._check_killswitch),
            ("d6.safety_state", self._check_safety_state),
            ("d6.swarm", self._check_swarm),
        )
        out: list[CheckResult] = []
        for cid, fn in gates:
            try:
                out.append(fn(D))
            except Exception as exc:           # noqa: BLE001 — one bad gate must not blind the rest
                out.append(CheckResult(cid, D, WARNING,
                                       "gate check raised (transient/state)", error=repr(exc)))
        return out

    def _check_t2_cap(self, D: str) -> CheckResult:
        ad = self.src["adapter"]
        pos = self.src["positions"]
        if ad["data"] is None or not isinstance(ad["data"].get("adapters"), dict):
            return CheckResult("d6.t2.cap", D, SKIPPED,
                               skipped_reason="upstream adapter load failed")
        if pos["data"] is None or not isinstance(pos["data"].get("positions"), dict):
            return CheckResult("d6.t2.cap", D, WARNING,
                               "current_positions.json missing — cannot compute T2 concentration",
                               error=(pos["error"] or "no positions key"))
        adapters = ad["data"]["adapters"]
        positions = {k: v for k, v in pos["data"]["positions"].items() if _is_finite_number(v)}
        # Same base as policy.t2_concentration_pct: TOTAL capital, not the deployed sum
        # (deployed-only inflated T2 by cash share → 2.9pp from a false CRITICAL).
        total = pos["data"].get("capital_usd")
        if not _is_finite_number(total) or total <= 0:
            return CheckResult("d6.t2.cap", D, SKIPPED,
                               skipped_reason="no usable capital_usd in current_positions.json")
        t2_sum = 0.0
        for name, val in positions.items():
            info = adapters.get(name)
            tier_raw = info.get("tier") if isinstance(info, dict) else None
            tier, _unknown = _normalize_tier(tier_raw)
            if tier == "T2":
                t2_sum += val
        t2_pct = t2_sum / total * 100.0
        if t2_pct > T2_CAP_PCT:
            return CheckResult("d6.t2.cap", D, CRITICAL,
                               f"T2 concentration {t2_pct:.1f}% > {T2_CAP_PCT}% (ADR-019 breach)",
                               value=round(t2_pct, 1), expected=T2_CAP_PCT)
        return CheckResult("d6.t2.cap", D, OK,
                           f"T2 concentration {t2_pct:.1f}% <= {T2_CAP_PCT}%",
                           value=round(t2_pct, 1), expected=T2_CAP_PCT)

    def _check_portfolio_health(self, D: str) -> CheckResult:
        ph = self.src["portfolio_health"]
        if ph["data"] is None:
            return CheckResult("d6.health", D, WARNING,
                               "no portfolio health score (absence != breach)", error=ph["error"])
        data = ph["data"]
        # Read the ACTUAL key the writer emits (health_score) via the one shared
        # helper both monitors use — not a per-module key guess (N8).
        score = _read_portfolio_health_score(data)
        if not _is_finite_number(score):
            return CheckResult("d6.health", D, WARNING, "portfolio health score not numeric")
        if score < PORTFOLIO_HEALTH_FLOOR:
            # ADR-123 (owner, 2026-08-22): the composite quality score below the floor is
            # WARNING in BOTH monitors — agent_health_monitor already said WARNING for the
            # same number, and CRITICAL here made "d6_risk_gates: CRITICAL" read as a gate
            # refusal while policy_compliant was true. CRITICAL in d6 is reserved for real
            # gate refusals (t2 cap, killswitch, held-protocol red flag, safety state).
            return CheckResult("d6.health", D, WARNING,
                               f"portfolio health {score} < {PORTFOLIO_HEALTH_FLOOR}",
                               value=score, expected=PORTFOLIO_HEALTH_FLOOR)
        return CheckResult("d6.health", D, OK, f"portfolio health {score}",
                           value=score, expected=PORTFOLIO_HEALTH_FLOOR)

    def _check_red_flags(self, D: str) -> CheckResult:
        rf = self.src["red_flags"]
        if rf["data"] is None:
            return CheckResult("d6.red_flags", D, WARNING,
                               "red_flags.json unreadable", error=rf["error"])
        flags = rf["data"].get("red_flags") if isinstance(rf["data"], dict) else rf["data"]
        if not isinstance(flags, list):
            return CheckResult("d6.red_flags", D, WARNING, "red_flags not a list")
        # Match the SET of critical severities (CRITICAL/CRIT/FATAL/...) from the
        # shared vocabulary — NOT a single literal — so a red_flag_monitor change
        # to the exact spelling cannot silently disable critical detection (N8).
        crit = [f for f in flags if isinstance(f, dict)
                and _is_critical_severity(f.get("severity"))]
        if crit:
            # A red flag concerns an EXTERNAL protocol's market conditions, not a
            # failure of SPA itself. It is CRITICAL only when it hits a protocol we
            # actually hold; flags on protocols we don't hold — or from fallback/
            # bootstrap data (live feed down) — are advisory (WARNING). Mirrors
            # agent_health_monitor's red-flag handling.
            pos = self.src.get("positions", {}).get("data") or {}
            held = {str(k).lower() for k in (pos.get("positions") or {})}
            fallback = bool(rf["data"].get("fallback_used")) if isinstance(rf["data"], dict) else False

            def _hits_held(flag: dict) -> bool:
                proto = str(flag.get("protocol", "")).lower().replace("-", "_")
                return any(h and (h in proto or proto in h) for h in held)

            held_crit = [] if fallback else [f for f in crit if _hits_held(f)]
            if held_crit:
                return CheckResult("d6.red_flags", D, CRITICAL,
                                   f"{len(held_crit)} CRITICAL red flag(s) on HELD protocols",
                                   evidence={"flags": [f.get("message", f.get("protocol", "?")) for f in held_crit[:5]]})
            # Flags only on EXTERNAL (non-held) protocols are market intelligence, not
            # a risk-gate defect. They are advisory context (INFO) and MUST NOT escalate
            # the d6 domain to WARNING — the gates themselves (health/t2.cap/killswitch)
            # are what gate live risk. Mirrors agent_health_monitor's advisory handling.
            return CheckResult("d6.red_flags", D, INFO,
                               f"{len(crit)} red flag(s) on external protocols (advisory)",
                               evidence={"flags": [f.get("message", f.get("protocol", "?")) for f in crit[:5]]})
        return CheckResult("d6.red_flags", D, OK,
                           f"no CRITICAL red flags ({len(flags)} total)")

    def _check_swarm(self, D: str) -> CheckResult:
        """SPA Swarm immune-layer rollup (docs/SWARM_ARCHITECTURE.md). The swarm is ADVISORY
        (paper-only, zero authority over live) so its problems are never CRITICAL here — but a
        silently dead monitoring swarm is worse than none (consumers keep reading yesterday's
        'all calm'), so missing/stale/WARNING surfaces as WARNING in the daily health reports."""
        path = self.data_dir / "swarm" / "swarm_health.json"
        try:
            doc = json.loads(path.read_text())
        except FileNotFoundError:
            return CheckResult("d6.swarm", D, WARNING,
                               "swarm_health.json missing — swarm immune layer never ran?")
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d6.swarm", D, WARNING,
                               "swarm_health.json unreadable", error=repr(exc))
        age_h = None
        try:
            ts = datetime.fromisoformat(str(doc.get("as_of_utc")))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age_h = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
        except (ValueError, TypeError):
            pass
        if age_h is None or age_h > 3.0:
            return CheckResult("d6.swarm", D, WARNING,
                               f"swarm_health stale ({age_h and round(age_h, 1)}h > 3h) — "
                               "hourly immune agent not ticking",
                               evidence={"age_hours": age_h})
        if doc.get("overall") != "OK":
            bad = [name for name, o in (doc.get("organs") or {}).items()
                   if isinstance(o, dict) and not o.get("ok")]
            return CheckResult("d6.swarm", D, WARNING,
                               f"swarm immune layer WARNING (organs: {', '.join(bad) or '?'})",
                               evidence={"organs": bad})
        return CheckResult("d6.swarm", D, OK,
                           f"swarm OK ({len(doc.get('organs') or {})} organs, "
                           f"{round(age_h, 2)}h old; advisory domain)")

    def _check_killswitch(self, D: str) -> CheckResult:
        """DRY read-only probe: KillSwitchChecker.is_kill_switch_active() evaluates
        all triggers and returns (bool, reason) WITHOUT writing/activating anything."""
        code = (
            "from spa_core.governance.kill_switch import KillSwitchChecker\n"
            "c = KillSwitchChecker(data_dir=%r)\n"
            "t, r = c.is_kill_switch_active()\n"
            "print('KS', bool(t), repr(r))\n" % str(self.data_dir)
        )
        try:
            res = subprocess.run([sys.executable, "-c", code],
                                 cwd=str(self.project_root), capture_output=True,
                                 text=True, timeout=SUBPROC_TIMEOUT)
        except subprocess.TimeoutExpired:
            return CheckResult("d6.killswitch", D, CRITICAL, "kill-switch dry probe timed out")
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d6.killswitch", D, CRITICAL,
                               "kill-switch dry probe error", error=repr(exc))
        if res.returncode != 0 or "KS " not in res.stdout:
            return CheckResult("d6.killswitch", D, CRITICAL,
                               "kill-switch probe did not report a plan",
                               error=(res.stderr or res.stdout).strip()[-300:])
        line = [l for l in res.stdout.splitlines() if l.startswith("KS ")][-1]
        triggered = "True" in line.split(" ", 2)[1]
        if triggered:
            return CheckResult("d6.killswitch", D, CRITICAL,
                               "kill-switch DRY reports a trigger active",
                               evidence={"report": line[3:]})
        return CheckResult("d6.killswitch", D, OK,
                           "kill-switch DRY responds (no trigger)", evidence={"report": line[3:]})

    def _check_safety_state(self, D: str) -> CheckResult:
        """Make the TWO-TIER safety state OBSERVABLE (D3-T3, ADR-034).

        A safety state the owner can't SEE is a blind spot. The two-tier
        kill-switch added two new persisted states that were invisible to the
        health surface until now:

          * SOFT de-risk (``data/derisk_status.json`` ``active=true``) — the
            cycle has halted new allocations / blocked increases on a 5–15%
            evidenced drawdown (NOT all-cash). Reported as **WARNING**.
          * HARD kill / all-cash (``data/kill_switch_active.json`` present with
            ``active != False``, or ``kill_switch_status.json`` ``triggered``)
            — the book is closed to cash. Reported as **CRITICAL**.

        Read-only, fail-CLOSED, and edge-honest:
          * Both files absent/clear → OK ("no safety state active").
          * A de-risk file that is STALE (its ``generated_at`` is older than
            DERISK_FRESH_H, or unparseable) is flagged — a stale safety snapshot
            must look stale, never silently authoritative. A stale *active*
            de-risk stays WARNING (its claim may be outdated, but a possibly-live
            de-risk is worth surfacing); a stale *inactive* de-risk is INFO.
          * A corrupt/unreadable status file is reported WARNING (cannot verify),
            never silently OK.

        This is the OBSERVABILITY surface; it never writes/activates anything
        and is parallel to ``_check_killswitch`` (which DRY-evaluates triggers).
        """
        cid = "d6.safety_state"

        # ── HARD kill / all-cash state (highest severity) ─────────────────────
        active_doc, active_err = self._load_json("kill_switch_active.json")
        kill_active = False
        if active_doc is not None:
            # File present. active=False is an explicit deactivation marker.
            if isinstance(active_doc, dict) and active_doc.get("active") is False:
                kill_active = False
            else:
                kill_active = True
        elif active_err and active_err != "missing":
            # Unreadable kill-switch marker → cannot verify, fail-loud (WARNING).
            return CheckResult(cid, D, WARNING,
                               "kill_switch_active.json unreadable — cannot verify kill state",
                               error=active_err)

        # Corroborate with kill_switch_status.json (cycle-written verdict).
        status_doc, _status_err = self._load_json("kill_switch_status.json")
        status_triggered = (isinstance(status_doc, dict)
                            and status_doc.get("triggered") is True)

        if kill_active or status_triggered:
            reason = ""
            if isinstance(active_doc, dict):
                reason = str(active_doc.get("reason") or "")
            if not reason and isinstance(status_doc, dict):
                reason = str(status_doc.get("reason") or "")
            return CheckResult(cid, D, CRITICAL,
                               "HARD kill ACTIVE — book is all-cash"
                               + (f": {reason}" if reason else ""),
                               value="HARD_KILL",
                               evidence={"reason": reason,
                                         "kill_switch_active": kill_active,
                                         "status_triggered": status_triggered})

        # ── SOFT de-risk state ────────────────────────────────────────────────
        derisk_doc, derisk_err = self._load_json("derisk_status.json")
        if derisk_doc is None:
            if derisk_err and derisk_err != "missing":
                return CheckResult(cid, D, WARNING,
                                   "derisk_status.json unreadable — cannot verify de-risk state",
                                   error=derisk_err)
            # Absent entirely → de-risk never fired (clean). No kill either → OK.
            return CheckResult(cid, D, OK,
                               "no safety state active (no de-risk, no kill)",
                               value="CLEAR")

        if not isinstance(derisk_doc, dict):
            return CheckResult(cid, D, WARNING,
                               "derisk_status.json malformed — cannot verify de-risk state")

        derisk_active = bool(derisk_doc.get("active"))
        tier = derisk_doc.get("tier")
        dr_reason = str(derisk_doc.get("reason") or "")
        age = _age_hours(derisk_doc.get("generated_at"))
        stale = (age is None) or (age > DERISK_FRESH_H)
        ev = {"tier": tier, "reason": dr_reason,
              "age_hours": round(age, 1) if age is not None else None,
              "stale": stale}

        if derisk_active:
            # A stale-but-active de-risk is still surfaced as WARNING (a possibly
            # live de-risk the owner must see), with the staleness noted.
            suffix = f": {dr_reason}" if dr_reason else ""
            if stale:
                return CheckResult(cid, D, WARNING,
                                   "SOFT de-risk ACTIVE (snapshot STALE — verify cycle)"
                                   + suffix, value="SOFT_DERISK", evidence=ev)
            return CheckResult(cid, D, WARNING,
                               "SOFT de-risk ACTIVE — new allocations/increase halted"
                               + suffix, value="SOFT_DERISK", evidence=ev)

        # Inactive de-risk. If the snapshot is stale, flag it (INFO) so a frozen
        # writer doesn't masquerade as a confidently-clear state; else OK.
        if stale:
            return CheckResult(cid, D, INFO,
                               "de-risk inactive but snapshot STALE (cycle may be lagging)",
                               value="CLEAR", evidence=ev)
        return CheckResult(cid, D, OK,
                           "no safety state active (de-risk inactive, fresh)",
                           value="CLEAR", evidence=ev)

    # ======================================================================
    # DOMAIN 7 — Operational Hygiene
    # ======================================================================
    def check_d7_hygiene(self) -> list[CheckResult]:
        D = "d7_hygiene"
        return [self._check_kanban(D), self._check_logs(D), self._check_clutter(D),
                self._check_lead_channel(D)]

    def _check_lead_channel(self, D: str) -> CheckResult:
        """Дойдёт ли до владельца заявка, оставленная на сайте прямо сейчас.

        Решение владельца 2026-08-22 (вариант 1: «канал настроен — поставь сторожа, который
        закричит, если он ОТВАЛИТСЯ потом»). Измерение живое, а не чтение артефакта: у файла
        статуса был бы свой класс протухания, и «сторож молчит» стало бы неотличимо от
        «сторож давно не запускался».

        Тяжесть берётся ИЗ ПРОБЫ (`lead_channel_watch.PROBE_SEVERITY`), а не назначается
        здесь: пустая связка ключей — внешняя тихая авария (CRITICAL), сломанная нами же
        проводка — наша доставка и владельца не зовёт (WARNING, прецедент ADR-084).
        «Не измерено» (нет `security`, чужая среда) ⇒ SKIPPED с названной причиной, а не OK.
        """
        try:
            from spa_core.monitoring import lead_channel_watch as LCW
            verdict = LCW.check()
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d7.lead_channel", D, SKIPPED, "сторож канала заявок не запустился",
                               skipped_reason=repr(exc), error=repr(exc))
        evidence = {"probes": [p.to_dict() for p in verdict.probes]}
        if verdict.status == LCW.BROKEN:
            status = CRITICAL if verdict.severity == "CRITICAL" else WARNING
            return CheckResult("d7.lead_channel", D, status,
                               f"канал заявок с сайта сломан: {verdict.summary()}",
                               value=verdict.status, expected=LCW.OK, evidence=evidence)
        if verdict.status == LCW.UNCHECKED:
            return CheckResult("d7.lead_channel", D, SKIPPED,
                               f"канал заявок НЕ измерен: {verdict.summary()}",
                               value=verdict.status, evidence=evidence,
                               skipped_reason=verdict.summary())
        return CheckResult("d7.lead_channel", D, OK, verdict.summary(),
                           value=verdict.status, evidence=evidence)

    def _check_kanban(self, D: str) -> CheckResult:
        path = self.project_root / "KANBAN.json"
        try:
            if not path.exists():
                return CheckResult("d7.kanban.stale", D, WARNING, "KANBAN.json missing")
            kb = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d7.kanban.stale", D, WARNING, "KANBAN.json unreadable", error=repr(exc))
        ip = (kb.get("columns") or {}).get("in_progress") or []
        stale = []
        for task in ip:
            if not isinstance(task, dict):
                continue
            age = _age_hours(task.get("moved_to_in_progress") or task.get("started_at"))
            if age is not None and age / 24.0 > KANBAN_STALE_DAYS:
                stale.append((task.get("id", "?"), round(age / 24.0, 1)))
        if stale:
            return CheckResult("d7.kanban.stale", D, WARNING,
                               f"{len(stale)} task(s) in_progress > {KANBAN_STALE_DAYS}d",
                               evidence={"stale": stale[:5]})
        return CheckResult("d7.kanban.stale", D, OK,
                           f"no stale in_progress tasks ({len(ip)} active)")

    def _check_logs(self, D: str) -> CheckResult:
        total = 0
        try:
            for p in glob.glob("/tmp/spa_*.log"):
                try:
                    total += os.path.getsize(p)
                except OSError:
                    pass
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d7.logs.size", D, WARNING, "log scan failed", error=repr(exc))
        mb = total / 1024 / 1024
        if total > LOGS_SIZE_LIMIT_BYTES:
            return CheckResult("d7.logs.size", D, WARNING,
                               f"/tmp/spa_*.log total {mb:.0f}MB > 500MB", value=round(mb, 1))
        return CheckResult("d7.logs.size", D, OK, f"/tmp/spa_*.log total {mb:.0f}MB", value=round(mb, 1))

    def _check_clutter(self, D: str) -> CheckResult:
        try:
            n = len(glob.glob(str(self.project_root / "push_*")))
        except Exception as exc:           # noqa: BLE001
            return CheckResult("d7.scripts.clutter", D, INFO, "clutter scan failed", error=repr(exc))
        if n > SCRIPTS_CLUTTER_LIMIT:
            return CheckResult("d7.scripts.clutter", D, INFO,
                               f"{n} push_* scripts in repo root (> {SCRIPTS_CLUTTER_LIMIT})", value=n)
        return CheckResult("d7.scripts.clutter", D, OK, f"{n} push_* scripts in repo root", value=n)

    # ======================================================================
    # DOMAIN d_dfb — DFB (DeFi Board, Lane 2) standing-pipeline health
    # ======================================================================
    def check_d_dfb_defi_board(self) -> list[CheckResult]:
        """Health of the STANDING DFB risk-overlay pipeline (Lane 2).

        Four fail-CLOSED checks over the snapshot the dfb_capture agent maintains:

          * d_dfb.snapshot.fresh   — data/dfb/pools.json present + refreshed within
            DFB_FRESH_H (the daily-capture cadence + slack). A STALE / missing snapshot
            means the capture agent is down → WARNING (NEVER silently OK).
          * d_dfb.chain.valid      — the snapshot's own `chain_valid` flag is True
            (the per-row proof chain re-derives). A broken/absent chain → WARNING.
          * d_dfb.unknown.canary   — the UNKNOWN-graded ratio is below the feed-outage
            canary. A runaway UNKNOWN ratio = the live feed broke (the overlay fails
            CLOSED to UNKNOWN) → WARNING.
          * d_dfb.capture.heartbeat — the dfb_capture agent wrapper log
            (/tmp/spa_dfb_capture.log) was written within DFB_FRESH_H. A cold/absent
            heartbeat → WARNING (the standing agent is not running).

        Each sub-check is isolated (one error never blinds the rest). All read-only;
        this domain writes / activates nothing. fail-CLOSED throughout: a missing
        artifact is a WARNING, never a silent pass.
        """
        D = "d_dfb_defi_board"
        checks = (
            ("d_dfb.snapshot.fresh", self._check_dfb_snapshot),
            ("d_dfb.chain.valid", self._check_dfb_chain),
            ("d_dfb.unknown.canary", self._check_dfb_unknown_canary),
            ("d_dfb.capture.heartbeat", self._check_dfb_capture_heartbeat),
        )
        out: list[CheckResult] = []
        for cid, fn in checks:
            try:
                out.append(fn(D))
            except Exception as exc:           # noqa: BLE001 — one bad check must not blind the rest
                out.append(CheckResult(cid, D, WARNING, f"{cid} raised — cannot verify",
                                       error=repr(exc)))
        return out

    def _load_dfb_pools(self) -> tuple[Optional[dict], Optional[str]]:
        """Load data/dfb/pools.json (the overlay snapshot wrapper). Cached per-run."""
        cache = getattr(self, "_dfb_cache", "unset")
        if cache != "unset":
            return cache
        doc, err = self._load_json("dfb/pools.json")
        self._dfb_cache = (doc, err)
        return self._dfb_cache

    def _check_dfb_snapshot(self, D: str) -> CheckResult:
        """data/dfb/pools.json present + fresh (capture agent ran within its cadence)."""
        cid = "d_dfb.snapshot.fresh"
        doc, err = self._load_dfb_pools()
        if doc is None:
            # Missing OR unreadable → cannot verify the board is being maintained.
            return CheckResult(cid, D, WARNING,
                               "dfb/pools.json missing/unreadable — capture agent may be down",
                               error=err)
        if not isinstance(doc, dict):
            return CheckResult(cid, D, WARNING, "dfb/pools.json malformed (not an object)")
        age = _age_hours(doc.get("generated_at"))
        n_pools = doc.get("n_pools")
        ev = {"n_pools": n_pools,
              "age_hours": round(age, 1) if age is not None else None,
              "generated_at": doc.get("generated_at")}
        if age is None:
            return CheckResult(cid, D, WARNING,
                               "dfb/pools.json has no parseable generated_at — cannot verify freshness",
                               evidence=ev)
        if age > DFB_FRESH_H:
            return CheckResult(cid, D, WARNING,
                               f"dfb/pools.json STALE ({age:.1f}h > {DFB_FRESH_H:.0f}h) — "
                               "capture agent presumed down", value=round(age, 1), evidence=ev)
        return CheckResult(cid, D, OK,
                           f"dfb/pools.json fresh ({age:.1f}h, {n_pools} pools)",
                           value=round(age, 1), evidence=ev)

    def _check_dfb_chain(self, D: str) -> CheckResult:
        """The snapshot's per-row proof chain re-derives (chain_valid == True)."""
        cid = "d_dfb.chain.valid"
        doc, err = self._load_dfb_pools()
        if not isinstance(doc, dict):
            return CheckResult(cid, D, WARNING,
                               "dfb/pools.json absent/malformed — cannot verify proof chain",
                               error=err)
        chain_valid = doc.get("chain_valid")
        if chain_valid is True:
            return CheckResult(cid, D, OK, "dfb overlay proof chain valid (chain_valid=true)")
        return CheckResult(cid, D, WARNING,
                           "dfb overlay proof chain NOT valid (chain_valid != true) — "
                           "a row may be forged/reordered/dropped", value=chain_valid)

    def _check_dfb_unknown_canary(self, D: str) -> CheckResult:
        """UNKNOWN-ratio feed-outage canary: a runaway UNKNOWN ratio = the live feed broke."""
        cid = "d_dfb.unknown.canary"
        doc, err = self._load_dfb_pools()
        if not isinstance(doc, dict):
            return CheckResult(cid, D, WARNING,
                               "dfb/pools.json absent/malformed — cannot evaluate UNKNOWN canary",
                               error=err)
        n_pools = doc.get("n_pools")
        n_unknown = doc.get("n_unknown")
        if not isinstance(n_pools, int) or n_pools <= 0:
            # No pools at all → the board is empty; the freshness check already WARNs,
            # but an empty universe also cannot be graded → fail-CLOSED here too.
            return CheckResult(cid, D, WARNING,
                               "dfb universe empty/uncountable — cannot evaluate UNKNOWN canary",
                               value=n_pools)
        if not isinstance(n_unknown, int):
            return CheckResult(cid, D, WARNING,
                               "dfb n_unknown missing — cannot evaluate feed-outage canary")
        ratio = n_unknown / n_pools
        ev = {"n_unknown": n_unknown, "n_pools": n_pools, "ratio": round(ratio, 3)}
        if ratio > DFB_UNKNOWN_RATIO_WARN:
            return CheckResult(cid, D, WARNING,
                               f"UNKNOWN ratio {ratio:.0%} > {DFB_UNKNOWN_RATIO_WARN:.0%} — "
                               "feed-outage canary (live overlay feed may be down)",
                               value=round(ratio, 3), evidence=ev)
        return CheckResult(cid, D, OK,
                           f"UNKNOWN ratio {ratio:.0%} within canary "
                           f"({n_unknown}/{n_pools})", value=round(ratio, 3), evidence=ev)

    def _check_dfb_capture_heartbeat(self, D: str) -> CheckResult:
        """The dfb_capture agent wrapper log (/tmp/spa_dfb_capture.log) was written recently."""
        cid = "d_dfb.capture.heartbeat"
        log_path = "/tmp/spa_dfb_capture.log"
        try:
            if not os.path.exists(log_path):
                return CheckResult(cid, D, WARNING,
                                   "dfb_capture agent log absent — agent never ran on this host",
                                   value=None)
            mtime = os.path.getmtime(log_path)
        except OSError as exc:
            return CheckResult(cid, D, WARNING, "dfb_capture log unreadable — cannot verify heartbeat",
                               error=repr(exc))
        age_h = (_now().timestamp() - mtime) / 3600.0
        ev = {"log": log_path, "age_hours": round(age_h, 1)}
        if age_h > DFB_FRESH_H:
            return CheckResult(cid, D, WARNING,
                               f"dfb_capture heartbeat STALE ({age_h:.1f}h > {DFB_FRESH_H:.0f}h) — "
                               "standing agent not running", value=round(age_h, 1), evidence=ev)
        return CheckResult(cid, D, OK,
                           f"dfb_capture heartbeat fresh ({age_h:.1f}h)",
                           value=round(age_h, 1), evidence=ev)

    # ======================================================================
    # DOMAIN d_riskwire — RISKWIRE (measurement-as-a-product, L3) standing health
    # ======================================================================
    def check_d_riskwire(self) -> list[CheckResult]:
        """Health of the STANDING RISKWIRE product line (WS1.5 — the fail-CLOSED d_riskwire domain).

        Four read-only, fail-CLOSED checks over the two RISKWIRE deliverables under data/riskwire/:

          * d_riskwire.measurements.fresh — data/riskwire/measurements.json (WS1.2 unified snapshot)
            present + refreshed within RISKWIRE_MEASUREMENTS_FRESH_H. Missing/STALE → the facade is
            not being maintained → WARNING (NEVER silently OK).
          * d_riskwire.day30.fresh — data/riskwire/day30_review.json (WS1.3 review) present + refreshed
            within RISKWIRE_DAY30_FRESH_D days. Missing/STALE → WARNING.
          * d_riskwire.proof.valid — EVERY RISKWIRE proof chain re-derives (rows chain + head_hash +
            artifact_hash) via spa_core.riskwire.proof.verify_all. A broken/absent chain → WARNING —
            "don't trust us, check us" must hold or the whole product is suspect.
          * d_riskwire.no_fork — RISKWIRE agrees with the SEEDS: every POOL measurement carries a
            non-empty seed_proof_hash, and (where the DFB seed snapshot is present) its risk_class /
            native_verdict matches the seed's OWN verbatim verdict for the same subject. Any divergence
            = RISKWIRE forked the risk engine → WARNING.

        Each sub-check is isolated (one error never blinds the rest). READ-ONLY; this domain writes /
        activates nothing. fail-CLOSED throughout: a missing artifact is a WARNING, never a silent pass.
        """
        D = "d_riskwire"
        checks = (
            ("d_riskwire.measurements.fresh", self._check_riskwire_measurements),
            ("d_riskwire.day30.fresh", self._check_riskwire_day30),
            ("d_riskwire.proof.valid", self._check_riskwire_proof),
            ("d_riskwire.no_fork", self._check_riskwire_no_fork),
        )
        out: list[CheckResult] = []
        for cid, fn in checks:
            try:
                out.append(fn(D))
            except Exception as exc:           # noqa: BLE001 — one bad check must not blind the rest
                out.append(CheckResult(cid, D, WARNING, f"{cid} raised — cannot verify",
                                       error=repr(exc)))
        return out

    def _load_riskwire_measurements(self) -> tuple[Optional[dict], Optional[str]]:
        """Load data/riskwire/measurements.json (the unified snapshot wrapper). Cached per-run."""
        cache = getattr(self, "_riskwire_cache", "unset")
        if cache != "unset":
            return cache
        doc, err = self._load_json("riskwire/measurements.json")
        self._riskwire_cache = (doc, err)
        return self._riskwire_cache

    def _check_riskwire_measurements(self, D: str) -> CheckResult:
        """data/riskwire/measurements.json present + fresh (the WS1.2 facade snapshot is maintained)."""
        cid = "d_riskwire.measurements.fresh"
        doc, err = self._load_riskwire_measurements()
        if doc is None:
            return CheckResult(cid, D, WARNING,
                               "riskwire/measurements.json missing/unreadable — facade snapshot absent",
                               error=err)
        if not isinstance(doc, dict):
            return CheckResult(cid, D, WARNING, "riskwire/measurements.json malformed (not an object)")
        age = _age_hours(doc.get("generated_at"))
        n = doc.get("n_measurements")
        ev = {"n_measurements": n, "age_hours": round(age, 1) if age is not None else None,
              "generated_at": doc.get("generated_at")}
        if age is None:
            return CheckResult(cid, D, WARNING,
                               "riskwire/measurements.json has no parseable generated_at — "
                               "cannot verify freshness", evidence=ev)
        if age > RISKWIRE_MEASUREMENTS_FRESH_H:
            return CheckResult(cid, D, WARNING,
                               f"riskwire measurements STALE ({age:.1f}h > "
                               f"{RISKWIRE_MEASUREMENTS_FRESH_H:.0f}h) — facade not refreshing",
                               value=round(age, 1), evidence=ev)
        return CheckResult(cid, D, OK,
                           f"riskwire measurements fresh ({age:.1f}h, {n} subjects)",
                           value=round(age, 1), evidence=ev)

    def _check_riskwire_day30(self, D: str) -> CheckResult:
        """data/riskwire/day30_review.json present + fresh (the WS1.3 review pipeline is maintained)."""
        cid = "d_riskwire.day30.fresh"
        doc, err = self._load_json("riskwire/day30_review.json")
        if doc is None:
            return CheckResult(cid, D, WARNING,
                               "riskwire/day30_review.json missing/unreadable — review pipeline absent",
                               error=err)
        if not isinstance(doc, dict):
            return CheckResult(cid, D, WARNING, "riskwire/day30_review.json malformed (not an object)")
        age = _age_hours(doc.get("generated_at"))
        # WS1.3 (spa_core.riskwire.day30_review) publishes state / ready_for_review, not "verdict".
        state = doc.get("state")
        ev = {"state": state, "ready_for_review": doc.get("ready_for_review"),
              "age_hours": round(age, 1) if age is not None else None,
              "generated_at": doc.get("generated_at")}
        if age is None:
            return CheckResult(cid, D, WARNING,
                               "riskwire/day30_review.json has no parseable generated_at — "
                               "cannot verify freshness", evidence=ev)
        fresh_h = RISKWIRE_DAY30_FRESH_D * 24.0
        if age > fresh_h:
            return CheckResult(cid, D, WARNING,
                               f"riskwire day-30 review STALE ({age/24.0:.1f}d > "
                               f"{RISKWIRE_DAY30_FRESH_D:.0f}d) — review pipeline not refreshing",
                               value=round(age, 1), evidence=ev)
        return CheckResult(cid, D, OK,
                           f"riskwire day-30 review fresh ({age/24.0:.1f}d, state={state})",
                           value=round(age, 1), evidence=ev)

    def _check_riskwire_proof(self, D: str) -> CheckResult:
        """EVERY RISKWIRE deliverable re-derives its OWN published proof — verify_all (measurements:
        row-chain + head + artifact_hash; day30_review: WS1.3's review_hash). fail-CLOSED on any
        broken/absent artifact."""
        cid = "d_riskwire.proof.valid"
        try:
            from spa_core.riskwire import proof as rw_proof
        except Exception as exc:               # noqa: BLE001
            return CheckResult(cid, D, WARNING,
                               "spa_core.riskwire.proof unimportable — cannot verify chains",
                               error=repr(exc))
        res = rw_proof.verify_all(data_dir=self.data_dir)
        arts = res.get("artifacts", {})
        # fail-CLOSED: an absent/broken artifact makes verify_all.all_ok False; surface WHICH one.
        if not res.get("all_ok"):
            broken = [f"{name}({info.get('note')})" for name, info in arts.items()
                      if not info.get("valid")]
            return CheckResult(cid, D, WARNING,
                               "riskwire proof NOT valid — a deliverable is broken/absent: " +
                               "; ".join(broken), value=False, evidence=arts)

        def _anchor(v: dict) -> str:
            # each deliverable exposes its own anchor: artifact_hash (measurements) or review_hash (day30)
            a = v.get("artifact_hash") or v.get("review_hash") or ""
            return a[:16] if isinstance(a, str) else ""
        return CheckResult(cid, D, OK,
                           "riskwire proofs valid (measurements chain + day-30 review_hash re-derive)",
                           value=True, evidence={k: {"anchor": _anchor(v)} for k, v in arts.items()})

    def _check_riskwire_no_fork(self, D: str) -> CheckResult:
        """NO-FORK invariant: RISKWIRE never diverges from the seeds.

        (1) every POOL measurement carries a non-empty seed_proof_hash (it was produced by, not
            independent of, the DFB seed); and (2) where the DFB seed snapshot (data/dfb/pools.json) is
            present, RISKWIRE's risk_class for a pool subject matches the seed's OWN verbatim risk_class
            for the same underlying pool. A mismatch = RISKWIRE silently re-scored → WARNING."""
        cid = "d_riskwire.no_fork"
        doc, err = self._load_riskwire_measurements()
        if not isinstance(doc, dict):
            return CheckResult(cid, D, WARNING,
                               "riskwire/measurements.json absent/malformed — cannot verify no-fork",
                               error=err)
        rows = doc.get("measurements")
        if not isinstance(rows, list):
            return CheckResult(cid, D, WARNING,
                               "riskwire measurements list absent — cannot verify no-fork")
        pool_rows = [r for r in rows if isinstance(r, dict) and r.get("kind") == "pool"]
        # (1) seed_proof_hash present on every pool subject
        missing_anchor = [r.get("subject_id") for r in pool_rows
                          if not (isinstance(r.get("seed_proof_hash"), str) and r.get("seed_proof_hash"))]
        if missing_anchor:
            return CheckResult(cid, D, WARNING,
                               f"{len(missing_anchor)} pool measurement(s) carry NO seed_proof_hash — "
                               "RISKWIRE may have graded independently of the seed",
                               value=len(missing_anchor),
                               evidence={"missing_anchor": missing_anchor[:10]})
        # (2) cross-check risk_class against the DFB seed snapshot where joinable
        dfb, _dfb_err = self._load_dfb_pools()
        checked = 0
        forks: list[str] = []
        if isinstance(dfb, dict) and isinstance(dfb.get("pools"), list):
            seed_by_pool = {p.get("pool_id"): p for p in dfb["pools"] if isinstance(p, dict)}
            for r in pool_rows:
                native = (r.get("native_ref") or {}).get("pool_id")
                # subject_id is "pool::<native id>"; fall back to that if native_ref has no pool_id
                if native is None and isinstance(r.get("subject_id"), str):
                    native = r["subject_id"].split("::", 1)[-1]
                seed = seed_by_pool.get(native)
                if not isinstance(seed, dict):
                    continue
                checked += 1
                if seed.get("risk_class") != r.get("risk_class"):
                    forks.append(f"{r.get('subject_id')}: riskwire={r.get('risk_class')} "
                                 f"seed={seed.get('risk_class')}")
        if forks:
            return CheckResult(cid, D, WARNING,
                               f"NO-FORK VIOLATION — {len(forks)} pool verdict(s) diverge from the DFB "
                               "seed (RISKWIRE re-scored): " + "; ".join(forks[:5]),
                               value=len(forks), evidence={"forks": forks[:10]})
        note = (f"no-fork OK — {len(pool_rows)} pool subject(s) seed-anchored"
                + (f", {checked} cross-checked vs DFB seed (0 divergence)" if checked
                   else " (DFB seed snapshot absent — anchor-presence checked only)"))
        return CheckResult(cid, D, OK, note,
                           evidence={"n_pool": len(pool_rows), "n_cross_checked": checked})

    # ======================================================================
    # registry helpers
    # ======================================================================
    def _registry(self):
        try:
            from spa_core.adapters import ADAPTER_REGISTRY
            return list(ADAPTER_REGISTRY)
        except Exception as exc:           # noqa: BLE001
            log.warning("ADAPTER_REGISTRY unavailable: %s", exc)
            return []

    def _expected_t1_adapters(self) -> list[str]:
        reg = self._registry()
        t1 = [n for (n, t, _c) in reg if _normalize_tier(t)[0] == "T1"]
        return t1 or ["aave_v3", "compound_v3", "morpho_steakhouse"]

    def _t1_adapter_modules(self) -> list[str]:
        reg = self._registry()
        mods = []
        for (n, t, c) in reg:
            if _normalize_tier(t)[0] == "T1":
                mod = getattr(c, "__module__", None)
                if mod and mod not in mods:
                    mods.append(mod)
        return mods or ["spa_core.adapters.aave_v3"]

    # ======================================================================
    # previous-run helpers
    # ======================================================================
    def _load_previous(self) -> Optional[dict]:
        path = self.data_dir / "system_health.json"
        try:
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:           # noqa: BLE001
            log.warning("could not load previous health: %s", exc)
        return None

    def _prev_golive_passed(self) -> Optional[int]:
        prev = getattr(self, "_prev_cache", None)
        if prev is None:
            prev = self._load_previous()
            self._prev_cache = prev
        if prev and isinstance(prev.get("trend"), dict):
            return prev["trend"].get("golive_passed")
        return None

    # ======================================================================
    # collect / run
    # ======================================================================
    def collect(self) -> dict:
        started = _now()
        self._prev_cache = self._load_previous()
        self._prelude()

        domain_methods = [
            ("d1", "d1_data_pipeline", self.check_d1_data_pipeline),
            ("d2", "d2_connectivity", self.check_d2_connectivity),
            ("d3", "d3_strategy_quality", self.check_d3_strategy_quality),
            ("d4", "d4_external", self.check_d4_external),
            ("d5", "d5_code_integrity", self.check_d5_code_integrity),
            ("d6", "d6_risk_gates", self.check_d6_risk_gates),
            ("d7", "d7_hygiene", self.check_d7_hygiene),
            ("d_dfb", "d_dfb_defi_board", self.check_d_dfb_defi_board),
            ("d_riskwire", "d_riskwire", self.check_d_riskwire),
        ]

        checks: list[CheckResult] = []
        domains: dict[str, dict] = {}
        for short, dname, method in domain_methods:
            d_start = _now()
            budget = _DOMAIN_BUDGET.get(short, 30)
            timed_out = False
            try:
                # The worker is ABANDONED on timeout, not awaited: `with
                # ThreadPoolExecutor(...)` joins on __exit__, so the old code paid
                # the full unbounded cost AND discarded the answer (an observed run:
                # d2 budget 20s, real ms=158971). shutdown(wait=False) makes the
                # budget mean what it says. Safe to abandon: check methods only READ
                # self — every shared attribute is populated by _prelude() above.
                ex = ThreadPoolExecutor(max_workers=1)
                try:
                    results = ex.submit(method).result(timeout=budget)
                finally:
                    ex.shutdown(wait=False)
            except FuturesTimeout:
                # Fail-CLOSED (invariant #2 refusal-first): a domain that did not run
                # is UNKNOWN, never healthy. This used to be SKIPPED — which _worst()
                # excludes from the roll-up — so the domain was published as OK and
                # SYSTEM_BRIEFING (it lists only status not in OK/INFO) hid the fact
                # that connectivity had never been checked at all.
                timed_out = True
                results = [CheckResult(f"{short}.budget", dname, WARNING,
                                       f"{dname} NOT CHECKED: exceeded {budget}s budget "
                                       f"(unknown, not healthy)",
                                       value=budget)]
            except Exception as exc:       # noqa: BLE001
                results = [CheckResult(f"{short}.error", dname, WARNING,
                                       f"{dname} raised", error=repr(exc))]
            ms = int((_now() - d_start).total_seconds() * 1000)
            checks.extend(results)
            # A domain whose every check was SKIPPED measured nothing — _worst()
            # would fall back to OK. Publish it as WARNING + an explicit `unchecked`
            # flag so downstream surfaces (briefing, /health) cannot read "no data"
            # as "healthy".
            unchecked = timed_out or not any(r.status in _SEV for r in results)
            entry = {"status": WARNING if unchecked else _worst([r.status for r in results]),
                     "ms": ms}
            if unchecked:
                entry["unchecked"] = True
            domains[dname] = entry

        # roll-up. Same fail-CLOSED rule at run level: if not a single check produced
        # a real status, the run measured nothing and must not report OK.
        overall = WARNING if not any(c.status in _SEV for c in checks) \
            else _worst([c.status for c in checks])
        counts = {CRITICAL: 0, WARNING: 0, INFO: 0, SKIPPED: 0, OK: 0}
        for c in checks:
            counts[c.status] = counts.get(c.status, 0) + 1

        fingerprint = self._fingerprint(checks)
        trend = self._build_trend(checks)
        run_id = started.strftime("%Y%m%dT%H%M")
        duration_ms = int((_now() - started).total_seconds() * 1000)

        report = {
            "schema_version": 1,
            "generated_at": started.isoformat().replace("+00:00", "Z"),
            "generated_by": "system_health_monitor",
            "run_id": run_id,
            "overall_status": overall,
            "fingerprint": fingerprint,
            "duration_ms": duration_ms,
            "counts": counts,
            "domains": domains,
            "checks": [c.to_dict() for c in sorted(checks, key=lambda x: x.id)],
            "trend": trend,
            "history": self._build_history(run_id, overall, counts, fingerprint, trend),
            # Day series for the off-site track backup. Carried forward UNCHANGED
            # when d1 did not produce it (a timed-out domain is abandoned, not
            # awaited) — losing the series would silently reset a running streak
            # to zero, which is the one failure mode this signal must not have.
            "offsite_backup_days": self._offsite_backup_days_for_report(),
        }
        return report

    def _fingerprint(self, checks: list[CheckResult]) -> str:
        keys = sorted(f"{c.id}:{c.status}" for c in checks if c.status in (CRITICAL, WARNING))
        return hashlib.sha1("|".join(keys).encode()).hexdigest()[:8]

    @staticmethod
    def _critical_ids(checks_or_report) -> set:
        if isinstance(checks_or_report, dict):
            items = checks_or_report.get("checks", [])
            return {c["id"] for c in items if c.get("status") == CRITICAL}
        return {c.id for c in checks_or_report if c.status == CRITICAL}

    def _build_trend(self, checks: list[CheckResult]) -> dict:
        eq7 = None
        direction = "unknown"
        for c in checks:
            if c.id == "d3.equity.trend7" and _is_finite_number(c.value):
                eq7 = c.value
                direction = ("declining" if eq7 < TREND_DECLINE_PCT
                             else "growing" if eq7 > 0.05 else "flat")
        gl = self.src.get("golive", {}).get("data") or {}
        passed = gl.get("passed")
        total = gl.get("total")
        prev_passed = self._prev_golive_passed()
        delta = (passed - prev_passed) if isinstance(passed, int) and isinstance(prev_passed, int) else 0
        return {
            "equity_7d_pct": eq7,
            "equity_direction": direction,
            "golive_passed": passed,
            "golive_total": total,
            "golive_delta": delta,
        }

    def _offsite_backup_days_for_report(self) -> dict:
        """The off-site day series to publish.

        Prefer what this run computed; fall back to the PREVIOUS report's series
        when d1 never produced one (domain timeout / raise). Dropping it would
        reset a running failure streak to zero on exactly the runs where the
        system is already unwell — the streak must not be erasable by a timeout.
        """
        cur = getattr(self, "_offsite_backup_days", None)
        if isinstance(cur, dict):
            return cur
        prev = getattr(self, "_prev_cache", None) or {}
        carried = prev.get("offsite_backup_days")
        return _offsite.sanitize_history(carried)

    def _build_history(self, run_id, overall, counts, fingerprint, trend) -> list:
        prev = self._prev_cache or {}
        hist = list(observed(prev, "history", kind=list) or [])
        hist.append({
            "run_id": run_id,
            "overall_status": overall,
            "counts": {k: counts.get(k, 0) for k in (CRITICAL, WARNING, INFO)},
            "fingerprint": fingerprint,
            "equity_7d_pct": trend.get("equity_7d_pct"),
        })
        return hist[-_HISTORY_MAX:]

    def _new_critical(self, report: dict, prev: Optional[dict]) -> bool:
        """Page ONLY when a genuinely NEW critical appeared since the previous run.

        Returns True iff ``current_criticals - previous_criticals`` is non-empty.
        Using set difference (rather than set inequality) means:
          * the documented pre-dawn self-healing dip — which transiently drops the
            golive count and then RECOVERS the same critical set — does NOT re-page
            on every run that shares an unchanged (or shrinking) critical set;
          * a critical CLEARING (set shrinks) is not a page;
          * a NEW critical id (set grows) IS a page.
        This stops the false-CRITICAL spam that erodes trust and burns the
        Telegram budget, while still paging on real new failures. (N9)
        """
        cur = self._critical_ids(report)
        if not cur:
            return False
        prev_set = self._critical_ids(prev) if prev else set()
        new_criticals = cur - prev_set
        return bool(new_criticals)

    def _grouped_page(self, report: dict, prev: Optional[dict] = None) -> tuple:
        """(page text, dedup_key, silent) — page grouped by Problem, key by escalation.

        Fail-safe by construction: ANY failure here returns the plain page, ``None`` and
        ``False`` — exactly the pre-grouping behaviour. Grouping may never silence the alert.
        """
        page = self._format_page(report)
        try:
            import html as _html
            from spa_core.telegram import problem_grouping as _pg
            from spa_core.telegram import push_policy as _pp
            try:
                store = json.loads((self.data_dir / "problems.json").read_text(encoding="utf-8"))
            except Exception:              # noqa: BLE001 — no store ⇒ no block, key by ids only
                store = {}
            records = store.get("problems") if isinstance(store, dict) else None
            known = _pg.open_problems(records, ("system_health",))
            prev_key = _pp.current_record("system_critical").get("fingerprint")
            crit_ids = self._critical_ids(report)
            prev_ids = self._critical_ids(prev) if isinstance(prev, dict) else None
            key, action = _pg.plan(crit_ids, known, prev_key, prev_ids)
            if action == _pg.ACTION_REKEY:
                # Молчаливое запоминание суженного набора (`send=False`) НЕ используется:
                # в `push_policy` оно тратит единицу дневного потолка без сообщения, а при
                # исчерпанном потолке ставит `coalesced_sent`, не отправив ни слова, — после
                # чего настоящая критическая тревога того же дня ушла бы в сводку без
                # уведомления. Ворота отправки эта правка не трогает, поэтому ключ остаётся
                # прежним (тишина, как до правки). Цена названа: проверка, ушедшая и
                # вернувшаяся внутри ОДНОГО плохого эпизода, второй раз не объявляется —
                # ровно как сейчас. Ни одна тревога, которая уходила раньше, не теряется.
                key, action = prev_key, _pg.ACTION_KEEP
            added, gone = _pg.changes(crit_ids, known, prev_key)
            if added:
                page += ("\n\n<b>Добавилось с прошлой тревоги:</b> "
                         + _html.escape(", ".join(added)))
            if gone:
                page += "\n<b>Ушло с прошлой тревоги:</b> " + _html.escape(", ".join(gone))
            block = _pg.group_block(known)
            if block:
                page += "\n\n" + block
            return page, key, False
        except Exception as exc:           # noqa: BLE001
            log.warning("system_health: problem grouping failed, sending ungrouped: %s", exc)
            return self._format_page(report), None, False

    # -- formatting ---------------------------------------------------------
    def _format_page(self, report: dict) -> str:
        crit = [c for c in report["checks"] if c["status"] == CRITICAL]
        lines = [f"🚨 <b>SPA SYSTEM HEALTH — CRITICAL</b> ({report['run_id']})"]
        for c in crit:
            lines.append(f"• <code>{c['id']}</code>: {c['title']}")
        return "\n".join(lines)

    def _format_summary(self, report: dict) -> str:
        emoji = {OK: "✅", INFO: "ℹ️", WARNING: "⚠️", CRITICAL: "🚨"}
        st = report["overall_status"]
        c = report["counts"]
        lines = [
            f"{emoji.get(st, '❔')} <b>SPA System Health</b> — {st} ({report['run_id']})",
            f"C{c.get(CRITICAL,0)} · W{c.get(WARNING,0)} · I{c.get(INFO,0)} · "
            f"S{c.get(SKIPPED,0)} · OK{c.get(OK,0)}",
        ]
        drow = " ".join(f"{k.split('_')[0]}:{v['status'][0]}" for k, v in report["domains"].items())
        lines.append(f"<code>{drow}</code>")
        problems = [c for c in report["checks"] if c["status"] in (CRITICAL, WARNING)]
        for p in problems[:12]:
            ic = "🚨" if p["status"] == CRITICAL else "⚠️"
            lines.append(f"{ic} <code>{p['id']}</code>: {p['title']}")
        t = report["trend"]
        e7 = t.get("equity_7d_pct")
        lines.append(f"📈 7d {e7:+.2f}% ({t.get('equity_direction')}) · "
                     f"GoLive {t.get('golive_passed')}/{t.get('golive_total')}"
                     if _is_finite_number(e7) else
                     f"GoLive {t.get('golive_passed')}/{t.get('golive_total')}")
        return "\n".join(lines)

    def run(self, send: bool = True) -> dict:
        report = self.collect()
        prev = self._prev_cache
        if send:
            try:
                # Phase-1 Telegram rebuild: CRITICAL system health is a genuine
                # Tier-1 interrupt → push_policy (edge-triggered: one push on
                # entry, silent while it persists, RESOLVED on recovery). The
                # twice-daily summary is informational → digest queue (folded
                # into the one daily digest), never pushed.
                if report["overall_status"] == CRITICAL:
                    page, dedup_key, silent = self._grouped_page(report, prev)
                    if dedup_key is None:
                        # Группировка не дала ключа ⇒ вызов побайтно прежний (один аргумент).
                        _push_system_critical(page)
                    else:
                        try:
                            _push_system_critical(page, dedup_key=dedup_key, silent=silent)
                        except Exception as exc:   # noqa: BLE001 — тревога важнее группировки
                            log.warning("system_health: grouped push failed, sending plain: %s", exc)
                            _push_system_critical(page)
                else:
                    _resolve_system_critical()
                _digest_summary(self._format_summary(report))
            except Exception as exc:       # noqa: BLE001
                log.warning("telegram dispatch failed: %s", exc)
        try:
            from spa_core.utils.atomic import atomic_save
            atomic_save(report, str(self.data_dir / "system_health.json"))
        except Exception as exc:           # noqa: BLE001
            log.warning("atomic_save failed: %s", exc)
        return report


# ---------------------------------------------------------------------------
# Module-level helpers for tournament shape (tolerant to both file variants)
# ---------------------------------------------------------------------------
def strat_list(tdata: dict) -> list:
    if not isinstance(tdata, dict):
        return []
    for key in ("ranked_strategies", "strategies", "results"):
        v = tdata.get(key)
        if isinstance(v, list):
            return v
        if isinstance(v, dict):
            return list(v.values())
    return []


def _push_system_critical(msg: str, dedup_key: Optional[str] = None,
                          silent: bool = False) -> bool:
    """Route CRITICAL system health through the SINGLE push authority (Tier-1).

    ``dedup_key`` (``problem_grouping.plan``) makes a NEW critical check or a reopened
    Problem audible inside a long CRITICAL episode; ``None`` keeps the old class-level
    edge. ``silent`` records a SHRUNK incident key without sending (``send=False``), so a
    check that left and later returns is announced again. The edge state stays where
    ``_resolve_system_critical`` reads it — entry and RESOLVED share one record.
    """
    try:
        from spa_core.telegram import push_policy
        kwargs: dict = {}
        if dedup_key is not None:
            kwargs["dedup_key"] = dedup_key
            if silent:
                kwargs["send"] = False
        return bool(
            push_policy.push_critical(
                "system_critical",
                "CRITICAL",
                "SPA System Health — CRITICAL",
                msg,
                **kwargs,
            )
        )
    except Exception as exc:               # noqa: BLE001
        log.warning("system_health: push_policy send failed: %s", exc)
        return False


def _resolve_system_critical() -> None:
    """Emit the single edge-triggered RESOLVED when health recovers (no-op else)."""
    try:
        from spa_core.telegram import push_policy
        push_policy.resolve(
            "system_critical",
            "SPA System Health — recovered",
            "System health is OK again.",
        )
    except Exception:                      # noqa: BLE001
        pass


def _digest_summary(msg: str) -> None:
    """Route the twice-daily health summary to the digest queue (never a push)."""
    try:
        from spa_core.telegram import push_policy
        push_policy._enqueue_digest(
            push_policy._tg_dir(),
            {
                "ts": push_policy._now_iso(),
                "event_key": "system_health_summary",
                "severity": "INFO",
                "title": "System health summary",
                "body": (msg or "")[:500],
                "reason": "system_health_summary_digest",
            },
        )
    except Exception:                      # noqa: BLE001
        pass


# ===========================================================================
# CLI
# ===========================================================================
def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(description="SPA system-level health monitor (semantic/outcome).")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="compute + write + print, NO telegram")
    g.add_argument("--run", action="store_true", help="compute + write + SEND telegram")
    p.add_argument("--data-dir", default=None)
    a = p.parse_args(argv)
    try:
        mon = SystemHealthMonitor(data_dir=a.data_dir)
        report = mon.run(send=bool(a.run))
        if not a.run:                       # --check (default) prints summary
            print(f"overall_status: {report['overall_status']}  "
                  f"fingerprint={report['fingerprint']}  ({report['duration_ms']}ms)")
            print("counts:", json.dumps(report["counts"]))
            print("domains:")
            for d, info in report["domains"].items():
                print(f"  {d:24s} {info['status']:8s} {info['ms']:>6}ms")
            print("non-OK checks:")
            for c in report["checks"]:
                if c["status"] not in (OK,):
                    print(f"  [{c['status']:8s}] {c['id']:32s} {c['title']}")
    except Exception as exc:               # noqa: BLE001 — ultimate fail-safe
        logging.exception("system_health crashed: %s", exc)
    return 0                                # ALWAYS exit 0


if __name__ == "__main__":
    sys.exit(main())
