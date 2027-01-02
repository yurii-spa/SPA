"""spa_core/monitoring/problem_store.py — C6 Problem-store (ADR-580 §C6, REVIEW_1 amendment).

Проблема, которую это чинит (A4_reliability.md §2, замер 2026-10-05): цикл надёжности
обрывается на алерте. `agent_health` / `system_health` / `site_freshness` / `self_heal`
каждый час честно шлют ERROR в Telegram через edge-триггер (`push_policy`), но ПОСЛЕ
алерта ничего не происходит: нет PROBLEM-записи, нет RCA, повтор той же причины снова
будит владельца тем же сообщением (замер: 14+14 CRIT/recovered флапов, 7 «bootstrap
failed» за 35 минут). `findings_bridge` — единственная машина в доме, умеющая превращать
повторяющуюся находку в ОДНУ запись с критерием закрытия, но она (а) читает только
architecture_conformance/house_view_gap/loop_retro/tier_curator, НИКОГДА fleet-health;
(б) сама работает 3ч+ с логом 3.8 GB (она и есть писатель INC-1) — грузить её ещё
нагрузкой запрещено амендментом REVIEW_1 к C6.

Поэтому Problem-store — ОТДЕЛЬНЫЙ лёгкий шаг, не новый launchd-агент. Он читает
ЧЕТЫРЕ уже существующих read-only артефакта:

    data/agent_health.json        — per-agent WARN/CRIT + issue-строка
    data/system_health.json       — domains{status}
    data/site_freshness_report.json — fails[{code,severity,detail}]
    data/self_heal_status.json    — failures[str]

и ОДИН раз в час вызывается хвостом уже существующего ежечасного монитора
(`agent_health_monitor.main()` → `_write_problem_store`, рядом с уже работающими
side-car'ами `_write_fleet_economics`/`_write_orphaned_pytest` — тот же шаблон:
try/except, честный отказ, пульс флота важнее). Выбор этой точки, а не нового агента
и не findings_bridge: `agent_health_monitor` уже ходит ежечасно ровно в эти же
источники (он сам производит `agent_health.json`), деплой нового агента — отдельный
owner-gated шаг (инвариант #12), а нагружать decision_loop/findings_bridge запрещено
явно.

Семантика (C6, amendment):
  * ключ Problem — ``(agent, cause_code)``, НЕ просто event_key;
  * условие, увиденное ОДИН раз, — occurrence внутри уже существующей/новой записи,
    статус ``INCIDENT`` (карточки ещё нет);
  * ``>= OPEN_THRESHOLD`` occurrences в скользящем окне ``WINDOW_DAYS`` → Problem
    открывается ОДИН раз (``OPEN``), рождается ОДНА agent-карточка с
    ``acceptance_probe: problem_absent:<problem_id>``, заданным ПРИ РОЖДЕНИИ
    (ADR-208, `.claude/rules/acceptance.md`);
  * повтор ТОЙ ЖЕ причины инкрементирует ``occurrences`` существующей записи — НЕ
    создаёт вторую карточку;
  * закрытие («CLOSED») требует rca ≠ null И отсутствия условия
    ``CLOSE_ABSENT_STREAK`` прогонов подряд; без RCA очищенное условие уходит в
    ``MITIGATED``, не в ``CLOSED`` (явная амендмент-формулировка REVIEW_1);
  * находки о флоте — agent-карточки (`type: agent-task`), НЕ owner-decision: fleet
    health не входит ни в один из трёх предметов владельца ADR-285.

Третий исход (инвариант #17): источник, который не прочитался в этом прогоне,
НИКОГДА не читается как «условия нет». Запись, чей источник сегодня НЕ ИЗМЕРЕН, не
двигает ни occurrences, ни consecutive_absences — её статус просто не меняется
(`store["sources"][source]["status"] == "not_measured"`).

Только stdlib. Атомарная запись — ``spa_core.utils.atomic.atomic_save``. LLM
запрещён (учёт и сверка, не суждение).
"""
# LLM_FORBIDDEN
from __future__ import annotations

import contextlib
import fcntl
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from spa_core.utils.atomic import atomic_save
from spa_core.utils.live_paths import live_data_dir as _live_data_dir
from spa_core.utils.observation import observed

log = logging.getLogger("spa.monitoring.problem_store")

_REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_FILENAME = "problems.json"
#: Замок «прочитать → изменить → записать» хранилища. Писателей два — ежечасный
#: `run_once` (из agent_health) и `record_rca` (сессия, записывающая RCA), — и оба
#: живут в ЭТОМ модуле, поэтому замок уважают все писатели по построению, а не по
#: договорённости. Без него `record_rca`, попавший между load и save хода, терялся молча
#: (или стирал ход): `atomic_save` защищает файл от порчи, но не от потерянного обновления.
LOCK_FILENAME = "problems.json.lock"
LOCK_TIMEOUT_S = 60.0


def _default_data_dir() -> Path:
    """Живой каталог состояния — resolved AT CALL TIME via
    ``live_paths.live_data_dir`` (ADR-580 §C8, F3 REVIEW_1 amendment).

    Problem-store читает PROD-артефакты мониторинга (``agent_health.json`` и
    трое соседей), поэтому умолчание — прод-дерево (``live_data_dir`` honours
    ``SPA_DATA_DIR``/``SPA_LIVE_ROOT`` и САМ отказывает, если песочничный
    маркер C8 всё равно резолвится в прод). Литерал ``_REPO_ROOT / "data"``,
    вычисленный при ИМПОРТЕ модуля (как было здесь до F3), заслон тестов
    (autouse ``SPA_DATA_DIR``) не увидит никогда: переменная выставляется на
    каждый тест уже ПОСЛЕ импорта — ровно та бомба, из-за которой INC-1 увёл
    запись G97-зонда в прод. ``spa_core/tests/test_data_dir_env_ratchet.py``
    проверяет именно это свойство."""
    return _live_data_dir(_REPO_ROOT)

# Параметры храповика recurrence — документированные и настраиваемые, а не вшитые
# в формулу (REVIEW_1: «configurable, documented»). Имена зеркалят уже существующий
# словарь findings_bridge (REQUIRED_SIGHTINGS/REQUIRED_ABSENCES) — тот же дом, тот
# же смысл слов.
WINDOW_DAYS = 7
OPEN_THRESHOLD = 2          # >=N occurrences внутри WINDOW_DAYS -> Problem открывается
CLOSE_ABSENT_STREAK = 2     # >=N чистых прогонов подряд (после RCA) -> CLOSED

STATUS_INCIDENT = "INCIDENT"     # увидено, ниже порога — карточки ещё нет
STATUS_OPEN = "OPEN"             # Problem открыта — карточка есть
STATUS_MITIGATED = "MITIGATED"   # условие ушло, RCA нет
STATUS_CLOSED = "CLOSED"         # условие ушло, RCA есть, выдержан absent-streak

_STATUSES = (STATUS_INCIDENT, STATUS_OPEN, STATUS_MITIGATED, STATUS_CLOSED)

SOURCE_AGENT_HEALTH = "agent_health"
SOURCE_SYSTEM_HEALTH = "system_health"
SOURCE_SITE_FRESHNESS = "site_freshness"
SOURCE_SELF_HEAL = "self_heal"

#: источник → имя файла в data_dir. Единственное место, где это сопоставление
#: записано — проба и сборщик читают ОТСЮДА, а не по своей копии.
ARTIFACT_BY_SOURCE = {
    SOURCE_AGENT_HEALTH: "agent_health.json",
    SOURCE_SYSTEM_HEALTH: "system_health.json",
    SOURCE_SITE_FRESHNESS: "site_freshness_report.json",
    SOURCE_SELF_HEAL: "self_heal_status.json",
}

#: источник → поле с отметкой времени, которую производитель пишет В САМ файл.
#: Время файла на диске сознательно не используется: его меняет любая копия и
#: восстановление из резерва, и о моменте измерения оно ничего не говорит.
SOURCE_TS_FIELD = {
    SOURCE_AGENT_HEALTH: "timestamp",
    SOURCE_SYSTEM_HEALTH: "generated_at",
    SOURCE_SITE_FRESHNESS: "ts",
    SOURCE_SELF_HEAL: "ts",
}

#: источник → предельный возраст в часах. Числа — `slo_hours` тех же файлов в
#: `architecture/manifest.json` (сверяет тест `test_problem_store_source_freshness`):
#: порог свежести не изобретается здесь, а повторяет уже принятый срок файла.
SOURCE_MAX_AGE_HOURS = {
    SOURCE_AGENT_HEALTH: 3.0,
    SOURCE_SYSTEM_HEALTH: 26.0,
    SOURCE_SITE_FRESHNESS: 13.0,
    SOURCE_SELF_HEAL: 26.0,
}

FRESH = "fresh"
FRESH_UNKNOWN = "unknown"
FRESH_STALE = "stale"

#: Charset пробы (`card_acceptance._ARG_RE`): буквы/цифры/`_.+-`, без `:`/`|`. Любой
#: символ сверх этого в агенте/cause_code заменяется на `_`, а не отбрасывается —
#: отбросить значило бы, что два разных агента могут схлопнуться в один problem_id.
_ID_UNSAFE_RE = re.compile(r"[^A-Za-z0-9_.+-]+")


def problem_key(agent: str, cause_code: str) -> str:
    """Ключ записи в ``store["problems"]`` — человекочитаемый, НЕ тот же текст, что
    отдаётся пробе (та требует charset без ``|``)."""
    return f"{agent}|{cause_code}"


def problem_id(agent: str, cause_code: str) -> str:
    """Id для ``acceptance_probe: problem_absent:<problem_id>`` — внутри charset пробы."""
    raw = f"{agent}.{cause_code}"
    safe = _ID_UNSAFE_RE.sub("_", raw).strip("_") or "problem"
    # 27.10: кириллический код причины («маячку … не крутится») вырождался в ПУСТОЙ хвост —
    # `com.spa.x.` — и две разные такие причины одного агента делили бы один id (а с ним
    # пробу и `record_rca`). Хвост без единой буквы/цифры получает короткий хеш причины.
    # Существующие id (в хвосте есть буквы/цифры) НЕ меняются: на них ссылаются пробы карточек.
    tail = _ID_UNSAFE_RE.sub("_", str(cause_code or ""))
    if not any(ch.isascii() and ch.isalnum() for ch in tail):
        import hashlib
        safe = f"{safe.rstrip('._')}.c{hashlib.sha1(str(cause_code).encode('utf-8')).hexdigest()[:10]}"
    return safe[:120]


# ── чтение источников (read-only, никогда не пишет) ──────────────────────────

def _read_json(path: Path) -> tuple[Optional[dict], Optional[str]]:
    """(doc, error). ``doc`` is ``None`` on ЛЮБОЙ сбой — никогда пустой dict, иначе
    «файла нет» и «файл пуст» склеились бы (инвариант #17)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"{type(exc).__name__}: {exc}"
    try:
        import json
        return json.loads(text), None
    except ValueError as exc:
        return None, f"invalid JSON: {exc}"


def source_freshness(source: str, doc: dict, now: datetime) -> dict:
    """Свежесть источника по ЕГО СОБСТВЕННОЙ отметке времени. Чистая функция.

    Возврат: ``{"freshness": fresh|unknown|stale, "source_ts", "age_hours",
    "max_age_hours", "freshness_reason"}``.

    * ``stale`` — отметка есть, читается, и файл старше своего срока. Такой файл
      описывает прошлое: по нему нельзя ни подтвердить проблему «наблюдалась
      сейчас», ни засчитать чистый прогон.
    * ``unknown`` — отметки нет или она не читается. Устаревание НЕ доказано,
      поэтому источник обрабатывается как прежде; причина названа в статусе, а
      не проглочена (инвариант #17).
    * Отметка из будущего (часы машин расходятся, снимок снят позже прогона) —
      ``fresh``: отрицательный возраст устареванием не является.
    """
    field_name = SOURCE_TS_FIELD.get(source)
    limit = SOURCE_MAX_AGE_HOURS.get(source)
    out = {"freshness": FRESH_UNKNOWN, "source_ts": None, "age_hours": None,
           "max_age_hours": limit, "freshness_reason": None}
    raw = doc.get(field_name) if field_name else None
    if raw is None or raw == "":
        out["freshness_reason"] = f"в файле нет отметки времени ({field_name})"
        return out
    dt = _parse_iso(raw) if isinstance(raw, str) else None
    if dt is None:
        out["freshness_reason"] = f"отметка времени не читается ({field_name}={raw!r})"
        return out
    age_h = (now - dt).total_seconds() / 3600.0
    out["source_ts"] = dt.isoformat()
    out["age_hours"] = round(age_h, 3)
    if limit is not None and age_h > limit:
        out["freshness"] = FRESH_STALE
        out["freshness_reason"] = (f"источник устарел: собран {dt.isoformat()}, "
                                   f"возраст {age_h:.1f} ч, срок {limit:g} ч")
    else:
        out["freshness"] = FRESH
    return out


_STALE_LOG_RE = re.compile(r"log stale")
_EXIT_RE = re.compile(r"last_exit=(-?\d+)")


# Дробь целиком (``70.0/100``) — раньше одиночных чисел, иначе уходит только
# числитель и остаётся висящий ``/100``.
_FRACTION_RE = re.compile(r"\d+(?:[.,]\d+)?\s*/\s*\d+(?:[.,]\d+)?")
# Число + необязательная короткая единица, приклеенная без пробела (``3.3d``,
# ``27.3h``, ``70.0``) — буквы Unicode (``\w`` минус цифра/``_``), не только ASCII,
# чтобы ловить и русские суффиксы.
_VOLATILE_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?[^\W\d_]{0,3}")


def _strip_volatile_numbers(text: str) -> str:
    """Убрать дрейфующие числа (возраст/доля/счёт) из свободного текста — F1
    (ADR-580 §C6, REVIEW_1): `equity_curve stale 27.3h` и `equity_curve stale
    41.0h` — ОДНА причина, не две. Числа, которые САМИ являются причиной
    различия (например код выхода), нормализует отдельная ветка выше и эта
    функция их не трогает."""
    text = _FRACTION_RE.sub(" ", text)
    text = _VOLATILE_NUMBER_RE.sub(" ", text)
    return text


def cause_from_agent_issue(issue: str) -> Optional[str]:
    """Нормализовать `issue`-строку `agent_health.json` в стабильный `cause_code`.

    Публичная (без `_`): `agent_health_monitor._push_via_policy` зовёт ЭТУ же
    функцию, чтобы найти Problem, соответствующую текущей алерт-строке — вызовом,
    а не копией regex (иначе прибор и мерка разойдутся молча), и ТАКЖЕ зовёт её,
    чтобы построить дедуп-отпечаток пуша: дрейф числа внутри НЕИЗМЕННОЙ причины
    (`log stale 3.3d` → `3.5d`, `portfolio_health 70.0/100` → `68.0/100`) не
    обязан выглядеть новым инцидентом (F1).
    """
    issue = (issue or "").strip()
    if not issue:
        return None
    if _STALE_LOG_RE.search(issue):
        return "stale_log"
    m = _EXIT_RE.search(issue)
    if m:
        code = m.group(1)
        if code == "0":
            return None
        return f"exit_nonzero:{code}"
    stripped = _strip_volatile_numbers(issue.lower())
    cleaned = re.sub(r"\s+", "_", stripped)[:40].strip("_")
    return cleaned or None


#: Per-agent issue, written by `agent_health_monitor._retired_but_loaded()`, for a
#: ``RETIRED_LABELS`` agent launchd still has loaded — the EXACT SAME real-world fact
#: as the fleet-level "fleet parity DRIFT (… retired-still-installed …)" system issue
#: below, computed by a second, independent code path (live launchctl vs
#: `fleet_parity.json`). F10 (ADR-580 §C6, REVIEW_1 amendment): before this guard, BOTH
#: paths fed `collect()`, so N retired-but-loaded agents opened N+1 Problems (N
#: per-agent + 1 fleet-level) for ONE violation — measured on a copy of prod data,
#: +3 extra cards after deploy (digest_weekly, tier1_digest, weekly_backup).
_RETIRED_BUT_LOADED_RE = re.compile(r"^retired_but_loaded\b")


def _conditions_from_agent_health(doc: dict) -> list[dict]:
    out: list[dict] = []
    retired_loaded_agents: list[str] = []
    for a in (observed(doc, "agents", kind=list) or []):
        if not isinstance(a, dict):
            continue
        status = a.get("status")
        if status not in ("WARNING", "CRITICAL"):
            continue
        label = a.get("label")
        if not label:
            continue
        issue = a.get("issue") or ""
        if _RETIRED_BUT_LOADED_RE.match(issue.strip()):
            # Fold into the ONE fleet-level Problem below — never a per-agent one.
            retired_loaded_agents.append(label)
            continue
        cause = cause_from_agent_issue(issue) or f"status_{str(status).lower()}"
        out.append({"agent": label, "cause_code": cause, "severity": status,
                    "detail": issue or status, "source": SOURCE_AGENT_HEALTH})
    # retired-but-loaded (A4 §1, `weekly_backup`): всплывает внутри agent_health КАК
    # МИНИМУМ двумя путями — системной строкой fleet_parity DRIFT (без имени агента)
    # И per-agent WARNING-строками (отфильтрованными выше). Один факт ⇒ ОДНА запись,
    # что бы из двух путей его ни увидело — `detail` называет агентов поимённо, когда
    # они известны, точнее, чем агрегатный счётчик fleet_parity.
    #
    # 27.10: строка fleet_parity DRIFT несёт РАЗНЫЕ классы, и складывать их под одним кодом
    # `retired_but_loaded` было неверно: после того как сторож перестал считать карантин
    # «выведенным, но устанавливаемым» (5/5 ложных), в DRIFT остались только живые агенты,
    # которых не знает установщик — и Problem продолжала бы звать это «выведен, но загружен».
    # Код причины теперь следует за классом: выведенное ⇒ `retired_but_loaded`, всё прочее
    # расхождение установщика с флотом ⇒ `fleet_parity_drift`.
    retired_drift_detail = None
    other_drift_detail = None
    for issue in (observed(doc, "system_issues", kind=list) or []):
        if not isinstance(issue, str):
            continue
        if "retired-still-installed" in issue:
            retired_drift_detail = issue
        if "fleet parity DRIFT" in issue and any(
                k in issue for k in ("orphan-plist", "declared-no-plist", "declared-not-running",
                                     "see fleet_parity.json")):
            other_drift_detail = issue
    if retired_loaded_agents or retired_drift_detail:
        parts = []
        if retired_loaded_agents:
            parts.append("загружены: " + ", ".join(sorted(set(retired_loaded_agents))))
        if retired_drift_detail:
            parts.append(retired_drift_detail)
        out.append({"agent": "fleet", "cause_code": "retired_but_loaded",
                    "severity": "WARNING", "detail": "; ".join(parts),
                    "source": SOURCE_AGENT_HEALTH})
    if other_drift_detail:
        out.append({"agent": "fleet", "cause_code": "fleet_parity_drift",
                    "severity": "WARNING", "detail": other_drift_detail,
                    "source": SOURCE_AGENT_HEALTH})
    return out


def _conditions_from_system_health(doc: dict) -> list[dict]:
    """Деградация доменов `system_health` — ОДНА причина, а не по Problem на домен.

    Домены d1…d7 — это срезы одного вердикта одного производителя, и их WARNING почти всегда
    вытекают из общих корней (публикация, флот, данные), которые уже ловят свои источники.
    Замер 2026-10-05 на копии прода: семь доменных WARNING открыли бы семь Problem и семь
    карточек на один и тот же вердикт (поправка владельца к RM-TRUTH-01, Wave 0: «не создавать
    пятнадцать Problem, если семь — одна причина»). Поэтому ключ — ``system_health|domains_degraded``,
    а список доменов уходит в `detail`; тяжесть — худшая из доменов.
    """
    domains = observed(doc, "domains", kind=dict) or {}
    bad = []
    for dom_id, dom in domains.items():
        if not isinstance(dom, dict):
            continue
        status = dom.get("status")
        if status in ("WARNING", "CRITICAL"):
            bad.append((str(dom_id), str(status)))
    if not bad:
        return []
    sev = "CRITICAL" if any(st == "CRITICAL" for _, st in bad) else "WARNING"
    detail = "домены: " + ", ".join(f"{d} {st}" for d, st in sorted(bad))
    out = [{"agent": "system_health", "cause_code": "domains_degraded", "severity": sev,
            "detail": detail, "source": SOURCE_SYSTEM_HEALTH}]
    out.extend(_conditions_from_named_checks(doc))
    return out


#: Проверки, чей CRITICAL обязан стать СВОЕЙ Problem, а не растворяться в
#: `domains_degraded`. Перечень ЗАМКНУТ и каждая строка в нём — названная авария, а не
#: «на всякий случай»: поправка владельца к RM-TRUTH-01 («не создавать пятнадцать
#: Problem, если семь — одна причина») остаётся в силе и именно поэтому исключение
#: перечисляется поимённо.
#:
#: `d5.security.pat_token_alive` (ADR-1094) — ключ доставки отклонён сервисом. 24.11
#: этот род уже стои́л дня: доставка встала, а голосом об этом было девятое
#: предупреждение из девяти внутри ОДНОЙ свёрнутой записи `domains_degraded`, которая
#: к тому моменту была открыта месяцами и ни одной новой карточки не рождала. Авария,
#: которую нельзя отличить от соседа, действием не является.
NAMED_CHECK_CAUSES: dict[str, str] = {
    "d5.security.pat_token_alive": "pat_token_rejected",
}


def _conditions_from_named_checks(doc: dict) -> list[dict]:
    """CRITICAL у поимённо названной проверки — ОТДЕЛЬНАЯ Problem со своим ключом.

    Читается `checks[]` (список вердиктов по проверкам), а НЕ `domains{}`: домен несёт
    худший статус из своих проверок, и по нему нельзя сказать, какая именно
    покраснела. Нет `checks` / не список / проверки нет в списке ⇒ условия нет, и это
    НЕ «ключ в порядке»: отсутствие условия означает лишь, что о нём не наблюдали, а
    судит о состоянии ключа свой сторож.
    """
    checks = observed(doc, "checks", kind=list)
    if not checks:
        return []
    out: list[dict] = []
    for check in checks:
        if not isinstance(check, dict):
            continue
        cause = NAMED_CHECK_CAUSES.get(str(check.get("id")))
        if cause is None or check.get("status") != "CRITICAL":
            continue
        detail = str(check.get("error") or check.get("title") or check.get("id"))
        out.append({"agent": "system_health", "cause_code": cause,
                    "severity": "CRITICAL", "detail": detail,
                    "source": SOURCE_SYSTEM_HEALTH})
    return out


#: Коды `site_freshness`, которые суть ОДИН корень — «публичная витрина отстала от канона».
#: PUBLISHER_STUCK (сайт стоит, снимок ушёл вперёд), SITE_BEHIND_SNAPSHOT (то же глазами
#: даты) и SHELF_NOT_ON_ORIGIN (полка не доставлена на origin) — разные взгляды на одну
#: остановившуюся публикацию; три Problem на неё научили бы читать Problem как шум.
SITE_PUBLICATION_FAMILY = frozenset({"PUBLISHER_STUCK", "SITE_BEHIND_SNAPSHOT",
                                     "SHELF_NOT_ON_ORIGIN"})


def _conditions_from_site_freshness(doc: dict) -> list[dict]:
    out: list[dict] = []
    family: list[tuple[str, str, str]] = []
    for f in (observed(doc, "fails", kind=list) or []):
        if not isinstance(f, dict):
            continue
        code = f.get("code")
        if not code:
            continue
        sev = "CRITICAL" if f.get("severity") == "CRITICAL" else "WARNING"
        if str(code) in SITE_PUBLICATION_FAMILY:
            family.append((str(code), sev, f.get("detail") or str(code)))
            continue
        out.append({"agent": "site_freshness", "cause_code": str(code), "severity": sev,
                    "detail": f.get("detail") or str(code), "source": SOURCE_SITE_FRESHNESS})
    if family:
        sev = "CRITICAL" if any(sv == "CRITICAL" for _, sv, _ in family) else "WARNING"
        codes = sorted({c for c, _, _ in family})
        out.append({"agent": "site_freshness", "cause_code": "publication_behind",
                    "severity": sev,
                    "detail": "; ".join([", ".join(codes)] + [d for _, _, d in family])[:500],
                    "source": SOURCE_SITE_FRESHNESS})
    return out


_SELF_HEAL_LABEL_RE = re.compile(r"(com\.spa\.[A-Za-z0-9_]+)\s*$")


def _cause_from_self_heal_failure(text: str) -> tuple[str, str]:
    m = _SELF_HEAL_LABEL_RE.search(text or "")
    agent = m.group(1) if m else "self_heal"
    reason = text[: m.start()].strip() if m else text.strip()
    cause = re.sub(r"[^a-z0-9]+", "_", reason.lower()).strip("_") or "failure"
    return agent, cause


def _conditions_from_self_heal(doc: dict) -> list[dict]:
    out: list[dict] = []
    for f in (observed(doc, "failures", kind=list) or []):
        if not isinstance(f, str) or not f.strip():
            continue
        agent, cause = _cause_from_self_heal_failure(f)
        out.append({"agent": agent, "cause_code": cause, "severity": "WARNING",
                    "detail": f, "source": SOURCE_SELF_HEAL})
    return out


_EXTRACTORS = {
    SOURCE_AGENT_HEALTH: _conditions_from_agent_health,
    SOURCE_SYSTEM_HEALTH: _conditions_from_system_health,
    SOURCE_SITE_FRESHNESS: _conditions_from_site_freshness,
    SOURCE_SELF_HEAL: _conditions_from_self_heal,
}


#: Обёртка сторожа сайта (`scripts/site_freshness_monitor.py::exit_code`) возвращает 1 в
#: ДВУХ разных случаях: отчёт не `ok` (есть содержательные находки) ИЛИ что-то не доставлено.
#: Первый случай — не сбой агента, а эхо находок, у каждой из которых уже есть СВОЯ Problem
#: (`_conditions_from_site_freshness`). До этой правки эхо открывало вторую Problem
#: `com.spa.site_freshness|exit_nonzero:1`, которая по построению не могла закрыться раньше
#: содержательной (замер 28.12: 1640 наблюдений с 06.10 при записанном RCA). Тот же класс,
#: что F10 (`retired_but_loaded`) и свёртка `domains_degraded`: один факт ⇒ одна запись.
SITE_WRAPPER_LABEL = "com.spa.site_freshness"
SITE_WRAPPER_CAUSE = "exit_nonzero:1"
#: Насколько отчёт сайта может быть старше последней активности агента (минуты).
SITE_WRAPPER_REPORT_SLACK_MIN = 30.0


def _fold_site_wrapper_exit(conditions: list[dict], docs: dict, source_status: dict,
                            now: datetime) -> list[dict]:
    """Убрать условие «обёртка сторожа сайта вышла с кодом 1», когда оно — эхо находок сайта.

    Fail-CLOSED: условие убирается ТОЛЬКО если всё измерено и объяснено —
      * оба источника (`agent_health`, `site_freshness`) прочитаны в этом прогоне;
      * отчёт сайта не `ok` и дал хотя бы одно содержательное условие;
      * в отчёте нет ни одной недоставки (иначе код 1 может быть ИМЕННО о ней);
      * отчёт написан тем же или более свежим прогоном, чем последняя активность агента
        (упавший сторож оставляет на диске СТАРЫЙ отчёт — его находки аварию не объясняют).
    Во всех прочих случаях условие остаётся как было: сбой обёртки молчать не должен.
    """
    wrapper = [c for c in conditions
               if c.get("source") == SOURCE_AGENT_HEALTH and c.get("agent") == SITE_WRAPPER_LABEL
               and c.get("cause_code") == SITE_WRAPPER_CAUSE]
    if not wrapper:
        return conditions
    for source in (SOURCE_AGENT_HEALTH, SOURCE_SITE_FRESHNESS):
        if (source_status.get(source) or {}).get("status") != "measured":
            return conditions
    site = docs.get(SOURCE_SITE_FRESHNESS)
    health = docs.get(SOURCE_AGENT_HEALTH)
    if not isinstance(site, dict) or not isinstance(health, dict) or site.get("ok") is not False:
        return conditions
    if not any(c.get("source") == SOURCE_SITE_FRESHNESS for c in conditions):
        return conditions
    delivery = site.get("delivery")
    if delivery is not None and (not isinstance(delivery, list) or any(
            not (isinstance(n, dict) and n.get("delivered")) for n in delivery)):
        return conditions
    agent = next((a for a in (observed(health, "agents", kind=list) or [])
                  if isinstance(a, dict) and a.get("label") == SITE_WRAPPER_LABEL), None)
    log_age = agent.get("log_age_min") if agent else None
    report_at = _parse_iso(site.get("ts"))
    if report_at is None or isinstance(log_age, bool) or not isinstance(log_age, (int, float)):
        return conditions
    report_age_min = (now - report_at).total_seconds() / 60.0
    if report_age_min < 0 or report_age_min > float(log_age) + SITE_WRAPPER_REPORT_SLACK_MIN:
        return conditions
    return [c for c in conditions if not any(c is w for w in wrapper)]


def collect(data_dir: Path, *, now: Optional[datetime] = None) -> tuple[list[dict], dict]:
    """Прочитать ЧЕТЫРЕ источника. Возврат — (conditions, source_status).

    ``source_status[source] = {"status": "measured"|"not_measured", "reason", "checked_at"}``.
    Нечитаемый источник НИКОГДА не превращается в пустой (= «чисто») список условий —
    он называется ``not_measured`` именованной причиной (инвариант #17) и исключается
    из обеих частей recurrence-счёта (`update_store`) для записей, которые от него зависят.
    """
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat()
    conditions: list[dict] = []
    source_status: dict[str, dict] = {}
    docs: dict[str, dict] = {}
    for source, filename in ARTIFACT_BY_SOURCE.items():
        doc, err = _read_json(Path(data_dir) / filename)
        if not isinstance(doc, dict):
            source_status[source] = {
                "status": "not_measured",
                "reason": err or "корень артефакта не объект",
                "checked_at": now_iso,
            }
            continue
        try:
            fresh = source_freshness(source, doc, now)
        except Exception as exc:  # noqa: BLE001 — сбой проверки свежести — НЕ ИЗМЕРЕНО
            source_status[source] = {
                "status": "not_measured",
                "reason": f"свежесть не проверена: {type(exc).__name__}: {exc}",
                "checked_at": now_iso,
            }
            continue
        if fresh["freshness"] == FRESH_STALE:
            # Старый, но читаемый файл — НЕ измерение текущего состояния. Раньше
            # он отмечал запись «наблюдалась сейчас» временем прогона реестра и
            # засчитывал чистые прогоны для закрытия. Теперь это «не измерено» с
            # названной причиной: `update_store` такие записи не трогает вовсе.
            source_status[source] = {
                "status": "not_measured", "reason": fresh["freshness_reason"],
                "checked_at": now_iso, **fresh,
            }
            continue
        source_status[source] = {"status": "measured", "reason": None,
                                 "checked_at": now_iso, **fresh}
        docs[source] = doc
        try:
            conditions.extend(_EXTRACTORS[source](doc))
        except Exception as exc:  # noqa: BLE001 — сбой разбора — НЕ ИЗМЕРЕНО, не падение хука
            source_status[source] = {
                "status": "not_measured",
                "reason": f"{type(exc).__name__}: {exc}",
                "checked_at": now_iso,
            }
    return _fold_site_wrapper_exit(conditions, docs, source_status, now), source_status


# ── хранилище (data/problems.json), атомарное ─────────────────────────────────

def load_store(data_dir: Path | str) -> dict:
    doc, _err = _read_json(Path(data_dir) / OUTPUT_FILENAME)
    if not isinstance(doc, dict):
        return {"problems": {}}
    if not isinstance(doc.get("problems"), dict):
        doc["problems"] = {}
    return doc


def save_store(data_dir: Path | str, store: dict) -> None:
    atomic_save(store, str(Path(data_dir) / OUTPUT_FILENAME))


class StoreLockTimeout(RuntimeError):
    """Замок хранилища не взят за отведённое время — записи НЕ было (fail-CLOSED)."""


@contextlib.contextmanager
def store_lock(data_dir: Path | str, *, timeout_s: Optional[float] = None):
    """Исключительный замок на цикл «прочитать → изменить → записать» хранилища.

    Не взят за ``timeout_s`` ⇒ :class:`StoreLockTimeout`, ничего не записано: писать без
    замка значило бы вернуть ровно ту гонку, ради которой он заведён.
    """
    timeout_s = LOCK_TIMEOUT_S if timeout_s is None else timeout_s
    path = Path(data_dir) / LOCK_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+", encoding="utf-8") as fh:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise StoreLockTimeout(
                        f"{path}: замок не взят за {timeout_s:.0f} с — запись не выполнена")
                time.sleep(0.05)
        try:
            yield
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _prune_window(timestamps: list[str], now: datetime, window_days: int) -> list[str]:
    cutoff = now - timedelta(days=window_days)
    out = []
    for ts in timestamps:
        dt = _parse_iso(ts)
        if dt is not None and dt >= cutoff:
            out.append(ts)
    return out


@dataclass
class ProblemEvent:
    """Одна Problem, впервые перешедшая в ``OPEN`` в этом прогоне (ещё без карточки)."""
    problem_id: str
    key: str
    agent: str
    cause_code: str
    entry: dict


def _rca_covers_episode(p: dict) -> bool:
    """RCA относится к ТЕКУЩЕМУ эпизоду: записан не раньше повторного открытия.

    Замер 27.12: `com.spa.orchestrator|exit_nonzero:1` открыта повторно 22.12 (124 прогона
    подряд с истёкшим входом), а 27.12 закрыта двумя чистыми прогонами — по RCA октября,
    в котором причина названа «НЕ УСТАНОВЛЕНА». Причину декабрьского эпизода никто не
    записал, а запись уже CLOSED. RCA прошлого эпизода нынешний не закрывает: без своего
    RCA очищенное условие — MITIGATED, никогда CLOSED (то же правило REVIEW_1).

    Не открывалась повторно ⇒ любой записанный RCA годится (поведение прежнее). Момент
    записи RCA не прочитан ⇒ RCA НЕ засчитывается (fail-closed: лишний MITIGATED дешевле
    закрытой без причины записи).
    """
    rca = p.get("rca")
    if not rca:
        return False
    reopened = p.get("reopened_at")
    if not reopened:
        return True
    # `_parse_iso`, а не голый `fromisoformat`: метка с `Z` и метка без пояса читаются одинаково
    # (иначе сравнение «с поясом / без пояса» бросало TypeError и RCA молча не засчитывался).
    recorded = _parse_iso(rca.get("recorded_at")) if isinstance(rca, dict) else None
    since = _parse_iso(reopened)
    if recorded is None or since is None:
        return False
    return recorded >= since


def update_store(
    store: dict,
    conditions: list[dict],
    source_status: dict,
    *,
    now: Optional[datetime] = None,
    window_days: int = WINDOW_DAYS,
    open_threshold: int = OPEN_THRESHOLD,
    close_absent_streak: int = CLOSE_ABSENT_STREAK,
) -> tuple[dict, list[ProblemEvent]]:
    """Обновить `store` ПО ПРАВИЛАМ C6. Чистая функция по состоянию: не читает диск,
    не пишет диск, не создаёт карточек — это (вместе) делает `run_once`.

    Третий исход в деле: запись, чей `source` в этом прогоне `not_measured`, —
    `continue` СРАЗУ, без единого изменения occurrences/consecutive_absences/status.
    """
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat()
    problems: dict = store.setdefault("problems", {})
    store["generated_at"] = now_iso
    store["window_days"] = window_days
    store["open_threshold"] = open_threshold
    store["close_absent_streak"] = close_absent_streak
    store["sources"] = source_status

    observed_by_key: dict[str, dict] = {}
    for c in conditions:
        observed_by_key[problem_key(c["agent"], c["cause_code"])] = c

    # Завести запись для КАЖДОГО впервые увиденного ключа.
    for key, cond in observed_by_key.items():
        if key in problems:
            continue
        pid = problem_id(cond["agent"], cond["cause_code"])
        problems[key] = {
            "problem_id": pid,
            "agent": cond["agent"],
            "cause_code": cond["cause_code"],
            "source": cond["source"],
            "status": STATUS_INCIDENT,
            "occurrences": 0,
            "first_seen": now_iso,
            "last_seen": now_iso,
            "recent_observations": [],
            "consecutive_absences": 0,
            "detail": cond["detail"],
            "severity": cond["severity"],
            "rca": None,
            "card_path": None,
            "acceptance_probe": f"problem_absent:{pid}",
        }

    newly_opened: list[ProblemEvent] = []

    for key, p in list(problems.items()):
        source = p.get("source")
        src = source_status.get(source) if source else None
        if src is not None and src.get("status") != "measured":
            # Инвариант #17: НЕ ИЗМЕРЕНО не может сойти ни за присутствие, ни за
            # отсутствие. Запись просто не трогается этот прогон.
            p["last_check"] = "not_measured"
            continue

        cond = observed_by_key.get(key)
        if cond is not None:
            p["last_check"] = "present"
            p["detail"] = cond["detail"]
            p["severity"] = cond["severity"]
            p["occurrences"] = int(p.get("occurrences", 0)) + 1
            p["last_seen"] = now_iso
            p["consecutive_absences"] = 0
            p["recent_observations"] = _prune_window(
                list(p.get("recent_observations") or []) + [now_iso], now, window_days)
            # Сколько РАЗНЫХ версий источника подтвердили запись. `occurrences`
            # считает прогоны реестра (правило повторяемости не меняется), а это
            # поле — измерения: один файл, прочитанный двенадцать раз, даёт здесь 1.
            src_ts = (src or {}).get("source_ts")
            if src_ts is not None and src_ts != p.get("last_source_ts"):
                p["distinct_measurements"] = int(p.get("distinct_measurements", 0)) + 1
                p["last_source_ts"] = src_ts
            prev_status = p["status"]
            if prev_status == STATUS_INCIDENT:
                if len(p["recent_observations"]) >= open_threshold:
                    p["status"] = STATUS_OPEN
            elif prev_status in (STATUS_MITIGATED, STATUS_CLOSED):
                p["status"] = STATUS_OPEN
                p["reopened_at"] = now_iso
            # OPEN остаётся OPEN.
            if p["status"] == STATUS_OPEN and p.get("card_path") is None:
                newly_opened.append(ProblemEvent(
                    problem_id=p["problem_id"], key=key, agent=p["agent"],
                    cause_code=p["cause_code"], entry=p))
        else:
            p["last_check"] = "absent"
            p["consecutive_absences"] = int(p.get("consecutive_absences", 0)) + 1
            if p["status"] in (STATUS_OPEN, STATUS_MITIGATED):
                if _rca_covers_episode(p):
                    if p["consecutive_absences"] >= close_absent_streak:
                        p["status"] = STATUS_CLOSED
                    else:
                        p["status"] = STATUS_OPEN
                else:
                    # Амендмент REVIEW_1, буквально: без RCA очищенное условие —
                    # MITIGATED, НИКОГДА CLOSED.
                    p["status"] = STATUS_MITIGATED
            elif (p["status"] == STATUS_CLOSED and p.get("reopened_at")
                  and not _rca_covers_episode(p)):
                # Запись закрыта ДО этого правила причиной ПРОШЛОГО эпизода (замер 30.12:
                # 13 записей CLOSED с RCA от 27.10 при повторном открытии в ноябре–декабре).
                # Закрытие отзывается: условие ушло, причины этого эпизода нет ⇒ MITIGATED.
                # Проба `problem_absent` читает статус, поэтому карточку такой записью
                # больше не закрыть. Прежний RCA не стирается.
                p["status"] = STATUS_MITIGATED
                p["closure_revoked_at"] = now_iso
            # INCIDENT (порог не набран) / CLOSED — отсутствие больше ничего не меняет.

    return store, newly_opened


def record_rca(
    data_dir: Path | str,
    *,
    problem_id: Optional[str] = None,  # noqa: A002 — читаемое имя важнее линта
    agent: Optional[str] = None,
    cause_code: Optional[str] = None,
    cause: str,
    fix_ref: str = "",
    regression_test: str = "",
    now: Optional[datetime] = None,
) -> dict:
    """Записать RCA — ЕДИНСТВЕННЫЙ писатель поля ``rca``. Обязателен для CLOSED.

    Поиск — по ``problem_id`` (уникален) либо по паре ``(agent, cause_code)``.
    ``KeyError`` — Problem не заведена (RCA нельзя привязать к тому, что не открывалось).
    """
    data_dir = Path(data_dir)
    with store_lock(data_dir):
        return _record_rca_locked(data_dir, problem_id=problem_id, agent=agent,
                                  cause_code=cause_code, cause=cause, fix_ref=fix_ref,
                                  regression_test=regression_test, now=now)


def _record_rca_locked(data_dir: Path, *, problem_id, agent, cause_code, cause, fix_ref,
                       regression_test, now) -> dict:
    store = load_store(data_dir)
    problems = store.setdefault("problems", {})
    key = None
    if problem_id is not None:
        key = next((k for k, p in problems.items()
                   if isinstance(p, dict) and p.get("problem_id") == problem_id), None)
    if key is None and agent is not None and cause_code is not None:
        cand = problem_key(agent, cause_code)
        key = cand if cand in problems else None
    if key is None:
        raise KeyError(
            f"Problem не найдена (problem_id={problem_id!r}, agent={agent!r}, "
            f"cause_code={cause_code!r}) — RCA нельзя привязать к незаведённой записи")
    now = now or datetime.now(timezone.utc)
    previous = problems[key].get("rca")
    if previous:
        # Причина прошлого эпизода остаётся в истории, а не затирается новой.
        problems[key].setdefault("rca_history", []).append(previous)
    problems[key]["rca"] = {
        "cause": cause, "fix_ref": fix_ref, "regression_test": regression_test,
        "recorded_at": now.isoformat(),
    }
    save_store(data_dir, store)
    return problems[key]


# ── карточка (agent-task, НЕ owner-decision — ADR-285) ────────────────────────

def _card_body(entry: dict, *, window_days: int, open_threshold: int,
               close_absent_streak: int) -> str:
    agent, cause_code = entry["agent"], entry["cause_code"]
    pid, key = entry["problem_id"], problem_key(agent, cause_code)
    return (
        f"## Что случилось\n"
        f"Условие `{cause_code}` у `{agent}` повторилось {open_threshold}+ раз за "
        f"{window_days} дн. (источник: `{entry['source']}`). Это Problem C6 "
        f"(ADR-580 §C6), ключ `{key}` — повторяющаяся причина, не разовый сбой.\n\n"
        f"## Почему это важно\n"
        f"Раньше повтор просто слал владельцу тот же алерт заново (замер A4_reliability.md: "
        f"14+14 CRIT/recovered флапов, 7 «bootstrap failed» за 35 минут). Эта карточка — "
        f"ОДНА на `({agent}, {cause_code})`: повтор инкрементирует `occurrences` в "
        f"`data/problems.json`, а не плодит вторую карточку на тот же повод.\n\n"
        f"**Что это НЕ означает** (F10, ADR-580 §C6 REVIEW_1 amendment — прежняя формулировка "
        f"здесь была неточной): сама карточка Telegram НЕ глушит, и её `status` на это не "
        f"влияет. Тишину при повторе ТОЙ ЖЕ причины даёт `push_policy`'s собственный "
        f"edge-триггер — и только когда зовущий передаёт УСТОЙЧИВЫЙ `dedup_key` (так с F1 "
        f"устроен `agent_health_critical`: отпечаток строится из кода причины "
        f"`cause_from_agent_issue`, а не из дрейфующего текста). У источника "
        f"`{entry['source']}` может быть своя, независимая проводка `push_policy` (другой "
        f"`event_key`, свой `dedup_key` или вовсе прямой зов без дедупа) — закрыть ЭТУ "
        f"карточку или оставить её открытой НЕ переключает тишину Telegram ни в одну "
        f"сторону; проверять надо `push_state.json` того `event_key`, а не статус Problem.\n\n"
        f"## Что нужно сделать\n"
        f"Найти корневую причину и записать её "
        f"(`spa_core.monitoring.problem_store.record_rca(problem_id={pid!r}, cause=..., "
        f"fix_ref=..., regression_test=...)`), затем починить так, чтобы условие "
        f"перестало наблюдаться.\n\n"
        f"## Как понять, что готово\n"
        f"Проба `problem_absent:{pid}` отвечает `satisfied`: RCA записан И условие не "
        f"наблюдалось {close_absent_streak} прогона(ов) подряд "
        f"(`data/problems.json → problems[\"{key}\"]`).\n"
    )


def _create_problem_card(
    entry: dict,
    *,
    tracker_dir: Optional[Path | str] = None,
    now: Optional[datetime] = None,
    window_days: int = WINDOW_DAYS,
    open_threshold: int = OPEN_THRESHOLD,
    close_absent_streak: int = CLOSE_ABSENT_STREAK,
) -> Optional[str]:
    """Создать ОДНУ agent-карточку. ``None`` — не создана (проба отвергнута / сбой
    записи); никогда не бросает — вызывающий (`run_once`) не имеет права упасть
    из-за того, что не получилось завести карточку."""
    try:
        from spa_core.monitoring.card_acceptance import validate_spec
        from spa_core.owner_queue.queue import create_card
    except Exception as exc:  # noqa: BLE001
        log.warning("problem_store: owner_queue/card_acceptance не импортированы: %s: %s",
                    type(exc).__name__, exc)
        return None

    probe_spec = entry["acceptance_probe"]
    reason = validate_spec(probe_spec)
    if reason is not None:
        log.warning("problem_store: карточка не создана — проба отвергнута: %s", reason)
        return None

    title = f"Повторяющийся сбой {entry['agent']}: {entry['cause_code']}"
    body = _card_body(entry, window_days=window_days, open_threshold=open_threshold,
                      close_absent_streak=close_absent_streak)
    extra = {
        "acceptance_probe": probe_spec,
        "problem_id": entry["problem_id"],
        "agent": entry["agent"],
        "cause_code": entry["cause_code"],
        # "problem_source", NOT "source": `create_card`'s own `source=` kwarg below
        # already writes a `source:` frontmatter line (card provenance — who/what
        # CREATED the card: "nimbalyst"/"obsidian"/"problem_store"). A second field
        # of the same name would silently double-write the key.
        "problem_source": entry["source"],
    }
    try:
        path = create_card("agent-task", title, body, status="backlog",
                           source="problem_store", extra_fields=extra,
                           tracker_dir=tracker_dir, now=now)
    except Exception as exc:  # noqa: BLE001 — «не создана» — не «упал хук»
        log.warning("problem_store: create_card упал: %s: %s", type(exc).__name__, exc)
        return None
    return str(path)


# ── повторное открытие: карточка возвращается в работу, НИКОГДА не закрывается ──

#: Исходы сверки карточки с повторно открытой Problem.
CARD_RETURNED = "returned_to_backlog"
CARD_ALREADY_OPEN = "already_open"
CARD_MISSING = "card_missing"
CARD_NOT_MEASURED = "not_measured"
CARD_NOTED = "episode_noted"

_EPISODE_MARK = "<!-- problem-episode:{episode} -->"


def _note_episode(card: Path, entry: dict) -> bool:
    """Дописать в карточку ОДНУ отметку о нынешнем эпизоде. True — дописано сейчас.

    До этой правки повтор менял только `data/problems.json`: карточка в `backlog` не узнавала,
    что условие вернулось и что прежняя причина этот эпизод не закрывает. Отметка —
    добавление в КОНЕЦ тела; фронтматтер, статус и прежний текст не трогаются. Маркер делает
    запись идемпотентной: один эпизод — одна отметка.
    """
    episode = str(entry.get("reopened_at") or "")
    mark = _EPISODE_MARK.format(episode=episode)
    text = card.read_text(encoding="utf-8", errors="replace")
    if not episode or mark in text:
        return False
    key = problem_key(str(entry.get("agent")), str(entry.get("cause_code")))
    note = (
        f"\n\n## Повторное открытие {episode[:19]}\n"
        f"Условие вернулось: запись `{key}` снова OPEN (наблюдений всего: "
        f"{entry.get('occurrences')}). Причина прошлого эпизода этот эпизод НЕ закрывает — "
        f"нужна новая запись причины (`record_rca`), иначе запись останется MITIGATED и проба "
        f"`problem_absent:{entry.get('problem_id')}` не ответит `satisfied`.\n{mark}\n")
    tmp = card.with_name(card.name + ".tmp-episode")
    tmp.write_text(text.rstrip("\n") + note, encoding="utf-8")
    tmp.replace(card)
    return True


def _card_file(entry: dict, tracker_dir: Optional[Path | str]) -> Optional[Path]:
    """Файл карточки записи. ``tracker_dir`` назван ⇒ ищем по ИМЕНИ в нём (сцены и
    вызывающий, у которого трекер не там, где его записал реестр)."""
    raw = entry.get("card_path")
    if not raw:
        return None
    path = Path(str(raw))
    if tracker_dir is not None:
        path = Path(tracker_dir) / path.name
    if path.suffix != ".md":
        path = path.with_name(path.name + ".md")
    return path


def _reconcile_reopened_card(entry: dict, *, tracker_dir: Optional[Path | str] = None) -> str:
    """Problem открыта ПОВТОРНО, а её карточка стоит `done` ⇒ вернуть карточку в `backlog`.

    Замер 24.12: `com.spa.orchestrator|exit_nonzero:1` закрыта пробой 24.11, сбой вернулся
    22.12 — запись снова OPEN, а карточка осталась `done`: `update_store` заводит карточку
    только при ``card_path is None``. Problem открыта, работы по ней нет ни у кого.

    Движение ОДНО и только в сторону «в работу»: `done → backlog` (переход разрешён
    таблицей очереди — «reopened card is visible, a vanished one is not»). Любой другой
    статус не трогается: `backlog`/`in-progress`/`blocked`/`needs-owner` уже видимы. В
    `done` эта функция не переводит НИКОГДА — закрывает только проба. Не бросает.
    """
    card = _card_file(entry, tracker_dir)
    if card is None or not card.is_file():
        return CARD_MISSING
    try:
        from spa_core.owner_queue.queue import (
            _parse_frontmatter, _split_frontmatter, set_status)
        fm_lines, _ = _split_frontmatter(card.read_text(encoding="utf-8", errors="replace"))
        status = _parse_frontmatter(fm_lines).get("status") if fm_lines else None
        if str(status).strip() != "done":
            return CARD_NOTED if _note_episode(card, entry) else CARD_ALREADY_OPEN
        set_status(card, "backlog")
        _note_episode(card, entry)
        return CARD_RETURNED
    except Exception as exc:  # noqa: BLE001 — «не сверено» — не «упал хук»
        log.warning("problem_store: карточка %s не сверена: %s: %s",
                    card.name, type(exc).__name__, exc)
        return CARD_NOT_MEASURED


def _reconcile_reopened(store: dict, report: dict, *, tracker_dir) -> None:
    """Сверить карточки ВСЕХ повторно открытых Problem, по разу на эпизод.

    Эпизод — значение ``reopened_at``. Сверенный эпизод помечается в записи
    (``card_reconciled_for``), поэтому карточка, которую после этого осознанно закрыли,
    назад не дёргается до СЛЕДУЮЩЕГО повторного открытия. «Не измерено» и «карточки нет»
    эпизод НЕ помечают — попытка повторится на следующем тике.
    """
    for p in store.get("problems", {}).values():
        if not isinstance(p, dict) or p.get("status") != STATUS_OPEN:
            continue
        episode = p.get("reopened_at")
        if not episode or not p.get("card_path") or p.get("card_reconciled_for") == episode:
            continue
        outcome = _reconcile_reopened_card(p, tracker_dir=tracker_dir)
        if outcome in (CARD_RETURNED, CARD_ALREADY_OPEN, CARD_NOTED):
            p["card_reconciled_for"] = episode
        if outcome != CARD_ALREADY_OPEN:
            report.setdefault("cards_reconciled", []).append(
                {"problem_id": p.get("problem_id"), "outcome": outcome})


# ── единственная точка входа хука ─────────────────────────────────────────────

def run_once(
    data_dir: Optional[Path | str] = None,
    *,
    now: Optional[datetime] = None,
    tracker_dir: Optional[Path | str] = None,
    create_cards: bool = True,
    window_days: int = WINDOW_DAYS,
    open_threshold: int = OPEN_THRESHOLD,
    close_absent_streak: int = CLOSE_ABSENT_STREAK,
) -> dict:
    """Один тик хука: прочитать 4 артефакта → обновить `data/problems.json` → завести
    ОДНУ agent-карточку на каждую впервые ОТКРЫВШУЮСЯ Problem.

    Fail-safe, как соседние side-car'ы `agent_health_monitor` (`_write_fleet_economics`,
    `_write_orphaned_pytest`): НИКОГДА не бросает наружу — падение здесь не имеет права
    уронить пульс флота. Возврат — отчёт; `report["error"]` присутствует ТОЛЬКО когда
    что-то пошло не так (инвариант #17 — отсутствие ошибки не печатается как `None`,
    поле просто не появляется).

    ``data_dir=None`` (умолчание) резолвится В МОМЕНТ ВЫЗОВА через
    ``_default_data_dir()`` (F3) — НЕ при определении функции: значение по
    умолчанию в сигнатуре вычисляется один раз при импорте модуля, а именно
    так заслон SPA_DATA_DIR теряется молча (см. докстринг `_default_data_dir`).
    """
    data_dir = Path(data_dir) if data_dir is not None else _default_data_dir()
    now = now or datetime.now(timezone.utc)
    report: dict = {
        "generated_at": now.isoformat(), "newly_opened": [], "cards_created": [],
        "sources": {}, "written": False,
    }
    try:
        conditions, source_status = collect(data_dir, now=now)
        report["sources"] = source_status
        with store_lock(data_dir):
            store = _run_once_locked(
                data_dir, conditions, source_status, report, now=now, tracker_dir=tracker_dir,
                create_cards=create_cards, window_days=window_days,
                open_threshold=open_threshold, close_absent_streak=close_absent_streak)
        report["open_count"] = sum(
            1 for p in store["problems"].values()
            if isinstance(p, dict) and p.get("status") == STATUS_OPEN)
    except Exception as exc:  # noqa: BLE001 — пульс флота важнее Problem-стора
        log.warning("problem_store.run_once упал: %s: %s", type(exc).__name__, exc)
        report["error"] = f"{type(exc).__name__}: {exc}"
    return report


def _run_once_locked(data_dir: Path, conditions, source_status, report: dict, *, now,
                     tracker_dir, create_cards, window_days, open_threshold,
                     close_absent_streak) -> dict:
    """Тело хода под замком хранилища: load → update → карточки → save."""
    store = load_store(data_dir)
    store, events = update_store(
        store, conditions, source_status, now=now, window_days=window_days,
        open_threshold=open_threshold, close_absent_streak=close_absent_streak)
    if create_cards:
        for ev in events:
            path = _create_problem_card(
                ev.entry, tracker_dir=tracker_dir, now=now, window_days=window_days,
                open_threshold=open_threshold, close_absent_streak=close_absent_streak)
            if path:
                ev.entry["card_path"] = path
                report["cards_created"].append({"problem_id": ev.problem_id, "path": path})
        _reconcile_reopened(store, report, tracker_dir=tracker_dir)
    save_store(data_dir, store)
    report["written"] = True
    report["newly_opened"] = [e.problem_id for e in events]
    return store


def main(argv: Optional[list] = None) -> int:
    """Ручной прогон для отладки (НЕ новый launchd-агент — расписание у `agent_health`)."""
    import argparse
    import json as _json

    parser = argparse.ArgumentParser(description="SPA Problem-store (C6) — ручной прогон")
    parser.add_argument("--data-dir", default=str(_default_data_dir()))
    parser.add_argument("--no-cards", action="store_true")
    args = parser.parse_args(argv)
    from spa_core.utils.live_paths import refuse_if_sandbox_leaks  # ADR-1000: дверь песочницы, транш 1
    refuse_if_sandbox_leaks(args.data_dir, who="problem_store")
    report = run_once(Path(args.data_dir), create_cards=not args.no_cards)
    print(_json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if "error" not in report else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
