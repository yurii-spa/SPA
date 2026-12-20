#!/usr/bin/env python3
"""spa_core/telegram/reports/daily.py — THE one daily digest (Tier 2).

Single canonical daily Telegram message (~08:10 UTC, after the 08:00 cycle).
Collapses the former four+ duplicate daily-report senders into one:

  * builds the rich day summary by PROMOTING the clean read-only builder
    ``spa_core.reporting.daily_telegram_report`` (track day, equity, P&L, APY,
    positions, go-live, cycle health, Base chain);
  * folds in any events ``push_policy`` demoted to the digest queue
    (``data/telegram/digest_queue.json``) as a «События за сутки» section —
    a count + the few most important bodies in words instead of N pushes;
  * sends the morning as TWO messages via ``telegram_client`` (the only
    transport): first a ≤900-char Russian HEADLINE (:func:`build_headline_message`
    — is the system healthy, what changed, what waits for the owner, the paper
    track), then the full report as «Подробности» (аудит 08.09: 56 lines of
    mixed-language text with the day's only real alert on line 51 were unreadable);
  * is idempotent — a date-stamp guard (``data/.last_daily_digest``) refuses to
    send twice for the same UTC date even if the launchd agent double-fires.

Allowlisted Telegram sender (see test_telegram_single_authority): it is one of
the digest builders permitted to call the transport directly.

stdlib only · deterministic · fail-safe (never raises) · atomic guard write.

CLI::

    python3 -m spa_core.telegram.reports.daily --check   # print, no send
    python3 -m spa_core.telegram.reports.daily --run     # send (idempotent/day)
    python3 -m spa_core.telegram.reports.daily --run --force   # ignore date guard
"""
from __future__ import annotations

import argparse
import html
import json
import logging
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from spa_core.utils.observation import observed, observed_number
from spa_core.utils.presentation import fmt_pct as _canon_pct

from spa_core.reporting.daily_telegram_report import (
    _fmt_money,
    _fmt_pct,
    build_report_data,
    format_daily_message,
)
from spa_core.telegram import push_policy
from spa_core.telegram.reports import owner_words
from spa_core.utils.atomic import atomic_load, atomic_save

#: Контракт агента (ADR-154/158): что этот агент ПРОИЗВОДИТ.
#: Объявление, а не вывод из кода. Источники: запись, видимая в этом модуле,
#: и авторская карта AGENT_OUTPUT_FILES в spa_core/monitoring/uptime_monitor.py.
#: Сверка — spa_core/monitoring/artifact_contract.py.
PRODUCES = (
    "data/telegram_alert_state.json",
)

log = logging.getLogger("spa.telegram.reports.daily")

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_DATA_DIR = _REPO_ROOT / "data"
GUARD_FILENAME = ".last_daily_digest"
ALERT_STATE_FILENAME = "telegram_alert_state.json"


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=False)


# ── digest-queue → section ───────────────────────────────────────────────────
_TAG_RE = re.compile(r"<[^>]+>")
# Строки тела, которые не несут смысла события (подвал дашборд-алерта, рамки).
_EVENT_NOISE_PREFIXES = ("📊 Portfolio", "🤖 Agents", "━", "─")
_EVENT_SIGNAL_MARKS = ("🔴", "🟠", "🟡", "⚠️", "❌", "🛑", "⛔")
_EVENT_SIGNAL_WORDS = ("CRITICAL", "WARNING", "DOWN", "FAIL", "ERROR")
_EVENT_GISTS_SHOWN = 3


def _event_gist(item: dict) -> str:
    """Одна строка события СЛОВАМИ (не event_key): что случилось.

    Тело — чужой HTML в несколько строк; берём строку с сигналом (эмодзи
    статуса / CRITICAL / DOWN …), иначе первую содержательную. Пустое тело →
    заголовок события. Never raises on a malformed item.
    """
    body = _TAG_RE.sub("", str(item.get("body") or ""))
    lines = [ln.strip() for ln in body.splitlines()]
    lines = [ln for ln in lines
             if ln and not ln.startswith(_EVENT_NOISE_PREFIXES)
             and any(ch.isalnum() for ch in ln)]
    if not lines:
        return _TAG_RE.sub("", str(item.get("title") or item.get("event_key") or "?")).strip()
    for ln in lines:
        if ln.startswith(_EVENT_SIGNAL_MARKS) or any(w in ln.upper() for w in _EVENT_SIGNAL_WORDS):
            return ln
    return lines[0]


def _format_digest_section(items: list[dict]) -> str:
    """Render the queued (demoted) events as a compact summary section.

    Аудит 08.09: секция перечисляла внутренние ключи (dashboard_watch ×34…),
    а 15 из 62 тел несли CRITICAL — и этого владелец не видел. Теперь: одна
    строка счёта «N событий, из них M с CRITICAL» + до трёх самых важных тел
    словами (CRITICAL первыми, одинаковые схлопнуты с ×N). Гистограмма по
    event_key остаётся только когда тел меньше трёх — тогда она и есть всё,
    что известно. Never lists each event individually — a flapping detector
    would otherwise re-create the flood inside the digest.
    """
    if not items:
        return ""
    n_crit = sum(1 for i in items if "CRITICAL" in str(i.get("body") or "").upper())
    lines = ["", "🗂️ <b>События за сутки</b>"]
    lines.append(f"  событий с прошлого отчёта: {len(items)}, из них с CRITICAL: {n_crit}")
    with_body = [i for i in items if str(i.get("body") or "").strip()]
    if len(with_body) < _EVENT_GISTS_SHOWN:
        by_key: Counter[str] = Counter(str(i.get("event_key", "?")) for i in items)
        for key, n in sorted(by_key.items(), key=lambda kv: (-kv[1], kv[0])):
            suffix = f" ×{n}" if n > 1 else ""
            lines.append(f"  • {_esc(key)}{suffix}")
        return "\n".join(lines)
    gists: Counter[str] = Counter(_event_gist(i)[:120] for i in with_body)
    ranked = sorted(gists.items(),
                    key=lambda kv: ("CRITICAL" not in kv[0].upper(), -kv[1], kv[0]))
    for gist, n in ranked[:_EVENT_GISTS_SHOWN]:
        suffix = f" ×{n}" if n > 1 else ""
        lines.append(f"  • {_esc(gist)}{suffix}")
    rest = len(ranked) - _EVENT_GISTS_SHOWN
    if rest > 0:
        lines.append(f"  • …и ещё разных событий: {rest}")
    return "\n".join(lines)


def build_digest_message(
    date_str: Optional[str] = None,
    *,
    data_dir: Optional[str | Path] = None,
    now: Optional[datetime] = None,
    drain: bool = True,
) -> tuple[str, dict]:
    """Build the DETAILS message («Подробности») + structured data. Never raises.

    ``drain`` clears the digest queue once consumed (set False for --check).
    Returns ``(html_message, data)``. The headline that precedes it is built
    by :func:`build_headline_message` (see :func:`build_digest_messages`).
    """
    ddir = Path(data_dir) if data_dir else _DEFAULT_DATA_DIR
    try:
        data = build_report_data(date_str, data_dir=str(ddir), now=now)
        base_msg = format_daily_message(data)
    except Exception as exc:  # noqa: BLE001 — degrade, never raise
        log.warning("daily digest: base report build failed: %s", exc)
        data = {}
        base_msg = "📊 <b>SPA — отчёт за день</b>\n⚠️ сводка недоступна"

    try:
        queued = push_policy.drain_digest_queue(data_dir=str(ddir), clear=drain)
    except Exception:  # noqa: BLE001
        queued = []
    data["digest_queue_count"] = len(queued)

    section = _format_digest_section(queued)
    message = base_msg + ("\n" + section if section else "")

    office, consumed = _build_office_section(ddir)
    if office:
        message += "\n\n" + office  # пустая строка отделяет блок надзора от событий
    data["office_consumed"] = consumed

    factory = _build_factory_section(ddir)
    if factory:
        message += "\n" + factory

    oversight = _build_oversight_section(ddir)
    if oversight:
        message += "\n" + oversight

    cio = _build_cio_section(ddir)
    if cio:
        message += "\n\n" + cio  # §34: CIO-секция ниже надзора, существующие части СОХРАНЕНЫ

    # Самопроверка стандарта живёт в data (её читают тесты и сторожа), а в ТЕКСТ
    # больше не идёт: строка «📋 Стандарт отчёта: не хватает — 3 трека» была
    # вечной ложной тревогой (аудит 08.09) — маркер «3 трека» не производил
    # никто, блок рендерился как «Пакеты (3 независимые книги)». Маркер починен
    # ниже; если дыра появится по-настоящему, её назовёт data, а не владелец.
    data["report_standard_gaps"] = _standard_gaps(message)
    # §36: два ПОСЛЕДНИХ вывода основного экрана («изменится ли риск» · «нужна ли моя
    # реакция»). Считаются РОВНО ЗДЕСЬ и ровно ОДИН раз, а печатает их `_advice_lines`
    # из этого же `data` — чтобы носитель, который мерит прибор §36, и строка, которую
    # читает владелец, говорили об ОДНОМ значении, а не о двух одноимённых (ADR-1173).
    data.update(_owner_risk_and_reaction_keys(ddir))
    return message, data


def build_digest_messages(
    date_str: Optional[str] = None,
    *,
    data_dir: Optional[str | Path] = None,
    now: Optional[datetime] = None,
    drain: bool = True,
) -> tuple[str, str, dict]:
    """Both morning messages: ``(headline, details, data)``. Never raises."""
    ddir = Path(data_dir) if data_dir else _DEFAULT_DATA_DIR
    details, data = build_digest_message(date_str, data_dir=ddir, now=now, drain=drain)
    headline = build_headline_message(data, ddir)
    return headline, details, data


# ── §34 приказа владельца «Portfolio CIO»: CIO-секция отчёта ─────────────────
#: Лента решений CIO — ЕДИНСТВЕННЫЙ носитель пунктов секции, и отчёт их только
#: РЕНДЕРИТ. Посчитай он здесь хоть одно число — отчёт стал бы ТРЕТЬИМ местом
#: для чисел (`.claude/rules/site-numbers.md`), то есть ровно тем дефектом,
#: против которого правило и написано. Поэтому доли в процентах и строка «Cash»
#: примера владельца ниже НЕ печатаются числом: их не складывает никто, и
#: сказать это вслух честнее, чем сложить их тут (инв. #17 — «нет
#: производителя» есть ОТДЕЛЬНОЕ значение, а не ноль и не пропуск строки).
_CIO_RECORD_FILENAME = "allocation_rationale_history.jsonl"
_CIO_NO_PRODUCER = "нет производителя"


def _cio_return_horizons() -> "tuple[str, ...]":
    """Порядок горизонтов пункта «Expected incremental return» — У ПИСАТЕЛЯ ленты.

    Свой список здесь был бы ВТОРЫМ объявлением одного и того же: разойдись он с
    писателем — отчёт молча перестал бы печатать горизонт, который в записи есть.
    Ввоз не удался ⇒ пустой кортеж, и рендер печатает ключи записи как они лежат:
    «порядок не из писателя» лучше, чем выдуманный порядок.
    """
    try:
        from spa_core.paper_trading.allocation_rationale import OWNER_RETURN_HORIZONS
    except Exception:  # noqa: BLE001 — отчёт не вправе падать от чужого ввоза
        return ()
    return tuple(OWNER_RETURN_HORIZONS)


def _cio_records(ddir: Path) -> "list[dict]":
    """ВСЯ лента решений CIO, в порядке записи. Пустой список — лента НЕ ПРОЧИТАНА.

    Дверь к ленте внутри отчёта ОДНА (ADR-1176): пункту «Expected persistence»
    нужна последовательность дней, а не последняя строка, и своё второе чтение
    того же файла разошлось бы с этим по правилам отбора строк — тогда «сегодня»
    у двух пунктов одной секции означало бы разные дни. ``_cio_last_record``
    ПРОИЗВОДНА от этого чтения и своего разбора не имеет.

    Нечитаемая строка ОТБРАСЫВАЕТСЯ, а не обрывает ленту: половина истории лучше,
    чем «ленты нет», и это тот же порядок, что у прежнего читателя. Never raises.
    """
    try:
        raw = (ddir / _CIO_RECORD_FILENAME).read_text(encoding="utf-8")
    except OSError:
        return []
    out: "list[dict]" = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def _cio_last_record(ddir: Path) -> "dict | None":
    """Последняя запись ленты решений CIO. ``None`` — лента НЕ ПРОЧИТАНА.

    Отличать «ленты нет» от «лента пуста» вызывающему не нужно: оба ответа
    означают, что секцию рендерить нечем, и оба обязаны стать строкой-сигналом,
    а не молчанием. Never raises.
    """
    recs = _cio_records(ddir)
    return recs[-1] if recs else None


def _cio_num(value: Any, decimals: int, unit: str = "") -> str:
    """Русский рендер числа ленты: тысячи пробелом, дробь запятой.

    Числа НЕ ИЗ ленты здесь не появляются — функция только печатает. Не число
    (``None``, строка, пусто) есть `_CIO_NO_PRODUCER`, а не ноль: ноль тут был
    бы утверждением о мире, которого запись не делала.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return _CIO_NO_PRODUCER
    ru = f"{float(value):,.{decimals}f}".replace(",", " ").replace(".", ",")
    return f"{ru}{unit}"


def _cio_risk_sides(rec: "dict | None") -> str:
    """Пункт §34 «Risk (before · after)» — СТРОКА из производителя, без своих чисел.

    Производитель — ``owner_risk_and_reaction.risk_before_after`` (ADVISORY: читает
    запись решения, ничего не двигает). Он отдаёт пары «до/после» по каждой
    объявленной оси И точность, с которой ось печатается; отчёт подставляет их в
    русский рендер ``_cio_num`` и не считает ни одного знака.

    Три исхода различимы (инв. #17): пары посчитаны ⇒ они и печатаются · мера
    ответила «не измерено» ⇒ печатается ЕЁ причина, а не ``_cio_no_producer``
    («нечем посчитать» и «никто не считает» — разные ответы) · производитель не
    ввезён ⇒ сказано и это. Стороны риска ВНЕ замера названы поимённо тем же
    производителем — их число печатается рядом, чтобы вердикт нельзя было
    прочитать как ответ о риске целиком.

    Never raises: отчёт не вправе падать от чужого ввоза.
    """
    if rec is None:
        return f"{_CIO_NO_PRODUCER} — ленты решений нет"
    try:
        from spa_core.analytics import owner_risk_and_reaction as orr
    except Exception as exc:  # noqa: BLE001 — «нечем прочесть» ≠ «производителя нет»
        return f"НЕ ИЗМЕРЕН: производитель §34 не ввезён ({_type_name(exc)})"
    try:
        doc = orr.risk_before_after(rec)
    except Exception as exc:  # noqa: BLE001
        return f"НЕ ИЗМЕРЕН: производитель §34 отказал ({_type_name(exc)})"
    if doc.get("kind") != "measured":
        return f"НЕ ИЗМЕРЕН: {doc.get('reason') or 'производитель причины не назвал'}"
    shown = " · ".join(
        f"{row['owner_word']} {_cio_num(row['before'], row['decimals'])}"
        f" → {_cio_num(row['after'], row['decimals'], row['unit'])}"
        for row in doc.get("rows") or ())
    outside = len(doc.get("not_measured") or ())
    return (f"{shown} — осей {len(doc.get('rows') or ())}, "
            f"сторон риска ВНЕ замера {outside} (названы производителем)")


def _cio_confidence(rec: "dict | None") -> str:
    """Пункт §34 ``Confidence`` — СЛОВО из производителя, со своей опорой рядом.

    Производитель — ``owner_confidence.confidence_of_the_day`` (ADVISORY: читает
    запись решения, ничего не двигает). Отчёт здесь только ПЕЧАТАЕТ: собери слово
    писатель сам — у вывода появилось бы второе место, и прибор §34 сверял бы
    доходимость со ВТОРЫМ написанием одного ответа.

    Рядом со словом печатаются ТРИ числа опоры — сработавших поводов, НЕ
    ИЗМЕРЕННЫХ и сторон уверенности ВНЕ замера. Без них строку можно прочитать
    как ответ об уверенности целиком, а она есть ответ о перечисленных поводах;
    и «HIGH при двух неизмеренных поводах» обязано быть видно, а не угадываться.

    Три исхода различимы (инв. #17): слово · НЕ ИЗМЕРЕНО с причиной САМОГО
    производителя · ленты решений нет вовсе («нечем прочесть» ≠ «никто не
    считает»).

    Never raises: отчёт не вправе падать от чужого ввоза.
    """
    if rec is None:
        return f"{_CIO_NO_PRODUCER} — ленты решений нет"
    try:
        from spa_core.analytics import owner_confidence as oc
    except Exception as exc:  # noqa: BLE001 — «нечем прочесть» ≠ «производителя нет»
        return f"НЕ ИЗМЕРЕНА: производитель §34 не ввезён ({_type_name(exc)})"
    try:
        doc = oc.confidence_of_the_day(rec)
    except Exception as exc:  # noqa: BLE001
        return f"НЕ ИЗМЕРЕНА: производитель §34 отказал ({_type_name(exc)})"
    if doc.get("kind") != "measured":
        return f"НЕ ИЗМЕРЕНА: {doc.get('reason') or 'производитель причины не назвал'}"
    return (f"{doc.get('word')} — поводов сработало {len(doc.get('flagged') or ())}, "
            f"НЕ ИЗМЕРЕНО {len(doc.get('unknown') or ())} из "
            f"{len(doc.get('grounds') or ())}, сторон уверенности ВНЕ замера "
            f"{len(doc.get('not_measured') or ())} (шкала АГЕНТСКАЯ)")


def _cio_published_axis_row(basis: Any) -> "tuple[Optional[str], dict, Optional[str]]":
    """Опора ТОЙ оси, которую производитель §34 ОБЪЯВИЛ публикуемой.

    Класс — ADR-1313: вердикт оси объявлен и не спрошен НИКЕМ. Производитель
    (`advantage_persistence`) объявляет ось публикации полем ``published_axis``
    и в вердикте (`measure`), и в основании (`basis`), а отчёт доставал опору
    ЖЁСТКИМ ИНДЕКСОМ ``basis["same_legs"]`` — то есть знал ответ вместо того,
    чтобы его спросить. Пока обе стороны совпадают, строка верна; разойдись они
    (ось публикации у производителя одна, индекс у читателя другой) — владелец
    получил бы ЧИСЛО одной оси с ОПОРОЙ другой под одним ярлыком, молча. Это
    ровно класс ADR-1308 («вердикт оси достают жёстким индексом»), и совпадение
    двух написаний одного ответа не держалось ничем.

    Возвращает ``(ось, опора, причина_НЕ_ИЗМЕРЕНО)``. Три исхода различимы
    (инв. #17):

    * ось НАЗВАНА и опора под этим именем есть ⇒ ``(ось, строка, None)``;
    * ось названа, а опоры под этим именем в основании НЕТ ⇒ причина НАЗВАНА:
      опора соседней оси опорой ЭТОЙ не является, и подставить её значило бы
      повторить тот же дефект на шаг позже;
    * поля ``published_axis`` нет вовсе ⇒ причина НАЗВАНА: какой осью получено
      число — не известно, и «не измерено» здесь не есть «как раньше».

    Ключ спрашивается канонической `observed` (инв. #17): жёсткий индекс унёс бы
    ВЕСЬ пункт исключением там, где честный ответ — одна названная причина.

    Never raises: основание не того рода — тоже отсутствие наблюдения, а не
    падение отчёта.
    """
    axis = observed(basis, "published_axis", kind=str)
    if axis is None or not axis.strip():
        return None, {}, ("ось публикации НЕ ОБЪЯВЛЕНА — основание §34 не несёт поля "
                          "`published_axis` либо оно пусто, и какой осью получено "
                          "число, не известно")
    row = observed(basis, axis, kind=dict)
    if row is None:
        return axis, {}, (f"ось публикации объявлена «{axis}», а опоры под этим именем "
                          f"в основании НЕТ — опора соседней оси опорой этой не является")
    return axis, row, None


def _cio_persistence(rec: "dict | None", history: "list[dict] | None") -> str:
    """Пункт §34 ``Expected persistence: X days`` — ЧИСЛО из производителя.

    Производитель — ``advantage_persistence.expected_persistence_of_the_day``
    (ADVISORY: читает переданную ленту, ничего не двигает). Отчёт здесь только
    ПЕЧАТАЕТ: посчитай он хоть один эпизод сам — у числа появилось бы второе
    место, и прибор §34 сверял бы доходимость со вторым написанием одного ответа.

    Население этого пункта — ВСЯ лента, а не запись дня, поэтому дверь получает
    ленту ВХОДОМ от того же читателя (``_cio_records``), которым взята запись:
    второй маршрут к файлу означал бы, что «сегодня» у двух пунктов одной секции
    — разные дни.

    Рядом с числом печатается ОПОРА: верхний конец вилки и число
    нецензурированных эпизодов. Без них строку можно прочитать как «преимущество
    живёт столько» — а она отвечает «КОГДА оно появляется, держится столько по
    НИЖНЕМУ концу вилки». Отдельно печатается оговорка, если преимущества сегодня
    нет вовсе: иначе владелец прочитал бы срок жизни того, чего нет.

    Три исхода различимы (инв. #17): число · НЕ ИЗМЕРЕНО с причиной САМОГО
    производителя · ленты решений нет вовсе («нечем прочесть» ≠ «никто не
    считает»).

    Never raises: отчёт не вправе падать от чужого ввоза.
    """
    if rec is None or not history:
        return f"{_CIO_NO_PRODUCER} — ленты решений нет"
    try:
        from spa_core.analytics import advantage_persistence as ap
    except Exception as exc:  # noqa: BLE001 — «нечем прочесть» ≠ «производителя нет»
        return f"НЕ ИЗМЕРЕНА: производитель §34 не ввезён ({_type_name(exc)})"
    try:
        doc = ap.expected_persistence_of_the_day(rec, history)
    except Exception as exc:  # noqa: BLE001
        return f"НЕ ИЗМЕРЕНА: производитель §34 отказал ({_type_name(exc)})"
    if doc.get("kind") != "measured":
        return f"НЕ ИЗМЕРЕНА: {doc.get('reason') or 'производитель причины не назвал'}"
    basis = doc.get("basis") or {}
    fork = basis.get("fork_days") or []
    upper = fork[1] if len(fork) == 2 and fork[1] is not None else None
    axis, lower, axis_why = _cio_published_axis_row(basis)
    shown = _cio_num(doc.get("days"), 2, " дн")
    tail = (f" (верхний конец вилки {_cio_num(upper, 2, ' дн')})"
            if upper is not None else " (верхний конец вилки НЕ ИЗМЕРЕН)")
    note = ("" if basis.get("advantage_today") else
            f" — {basis.get('advantage_today_note')}")
    support = (f"медиана НЕЦЕНЗУРИРОВАННЫХ эпизодов {lower.get('uncensored')} из "
               f"{lower.get('episodes')} по оси «{axis}»" if axis_why is None else
               f"опора НЕ ИЗМЕРЕНА: {axis_why}")
    return (f"{shown}{tail} — {support}, род числа "
            f"«{doc.get('number_kind')}»{note}")


def _type_name(exc: BaseException) -> str:
    return type(exc).__name__


def _build_cio_section(ddir: Path) -> str:
    """Секция «🧠 Portfolio CIO» в утренний отчёт — §34 приказа владельца.

    Замер #1299 (`spa_core.analytics.daily_report_census`, живой каталог
    данных): из тринадцати пунктов секции производится **8**, до владельца
    доходил **0**, самой секции в отчёте не было вовсе. Числа лежали в ленте
    решений и доходили до дашборда (`/api/live/books/brief`), то есть ровно
    форма ADR-808: «объяснение доходит до дашборда, но не до отчёта».

    Что секция делает и чего НЕ делает:

    * печатает ТРИНАДЦАТЬ пунктов в порядке примера владельца — включая те,
      у которых производителя нет. Пропустить такую строку значило бы выдать
      «никто не считает» за «нечего сказать»;
    * ни одного числа не вычисляет. Пункты `Target allocation` (доли в % и
      «Cash») и `Expected incremental return` (доллары по 7d/30d/90d) в записи
      есть СЛАГАЕМЫМИ, а числа владельца не складывает никто — и так и
      написано;
    * `Decision` печатается ДОСЛОВНО из ленты (`HOLD`), а не переводится в
      словарь примера (`REBALANCE`/`KEEP`): перевод был бы утверждением о
      смысле чужого вердикта, которого замер не делал. Расхождение словарей
      названо строкой рядом.

    Never raises: недоступная лента — честная строка-сигнал, не молчание.
    """
    # Лента читается ОДИН раз и ОДНОЙ дверью: запись дня есть её последняя строка,
    # а пункту «Expected persistence» нужна вся последовательность (ADR-1176).
    # Прочти секция файл дважды — «сегодня» у двух её пунктов могло бы разойтись.
    history = _cio_records(ddir)
    rec = history[-1] if history else None
    if rec is None:
        return ("<b>🧠 Portfolio CIO</b>: ленты решений нет — это сигнал "
                f"(не прочитан data/{_CIO_RECORD_FILENAME})")

    book = _esc(rec.get("book_id") or "?")
    # Заголовок владельца («🧠 Portfolio CIO») стои́т ОДНОЙ подстрокой внутри
    # жирного, а не разрезан тегом: `🧠 <b>Portfolio CIO</b>` читается человеком
    # так же, но для читателя БАЙТОВ заголовка в отчёте нет — и прибор §34
    # честно отвечал «секции нет» при полностью напечатанной секции.
    head = (f"<b>🧠 Portfolio CIO</b> — книга {book}, замер "
            f"{_esc(_fmt_ts(rec.get('generated_at')))}")
    lines: list[str] = [head]

    lines.append(f"• Current expected net APY: <b>{_esc(_cio_num(rec.get('book_apy_pp'), 3, ' пп'))}</b>"
                 " — род ставки (gross/net) запись не объявляет")
    lines.append(f"• Optimal policy-compliant APY: <b>{_esc(_cio_num(rec.get('target_apy_pp'), 3, ' пп'))}</b>")
    lines.append(f"• Yield gap: <b>{_esc(_cio_num(rec.get('gain_pp'), 3, ' пп'))}</b>"
                 f" при пороге {_esc(_cio_num(rec.get('required_gain_pp'), 3, ' пп'))}")
    # ADR-1156: род ДВУХ чисел выше печатается СЛОВОМ НОСИТЕЛЯ, а не своей строкой.
    # До 30.11 здесь стояла ВТОРАЯ КОПИЯ объявления («НИЖНЯЯ граница оптимума (поиск
    # перебирает подмножества)»), и она висела ТОЛЬКО у строки «Optimal», а «Yield gap» —
    # KPI, выделенный владельцем словами «Особенно важен», — молчал о роде ВОВСЕ. Копия
    # хуже молчания: поверхность ВЫГЛЯДИТ объясняющей, и второй раз туда никто не смотрит,
    # а разойдись две копии — сверка слова носителя стала бы сверкой опечаток. Носитель
    # объявляет род сам (`cio_brief.OWNER_OPTIMUM_BOUND`, ADR-1155) и кладёт его в выдачу;
    # отчёт его ПЕЧАТАЕТ и не пересчитывает ни одного знака.
    try:
        from spa_core.paper_trading.cio_brief import OWNER_OPTIMUM_BOUND
    except Exception as exc:  # noqa: BLE001 — «нечем прочесть» ≠ «рода нет»
        # Третий исход назван (инв. #17): своя проза здесь была бы ровно той копией,
        # которую эта правка и снимает, а молчание выдало бы нижнюю границу за оптимум.
        lines.append(f"• Род двух чисел выше — НЕ ИЗМЕРЕН: объявление носителя не ввезено "
                     f"({_esc(type(exc).__name__)})")
    else:
        lines.append(f"• {_esc(OWNER_OPTIMUM_BOUND)}")

    # ADR-1154: доли в % и строку «Cash» складывает ПИСАТЕЛЬ ленты, отчёт их только
    # ПЕЧАТАЕТ. Посчитай он их здесь — и отчёт стал бы ТРЕТЬИМ местом для чисел
    # (`.claude/rules/site-numbers.md`) рядом с лентой и слоем дашборда. Поля нет ⇒
    # печатается прежняя честная строка: это запись ДО того писателя, а не «нечего
    # сказать».
    shares = rec.get("target_allocation")
    target = rec.get("target_positions")
    if isinstance(shares, dict) and shares:
        parts = " · ".join(f"{_esc(k)} {_esc(_cio_num(v, 3, ' %'))}"
                           for k, v in sorted(shares.items()))
        lines.append(f"• Target allocation: {parts}")
    elif isinstance(target, dict) and target:
        parts = " · ".join(f"{_esc(k)} {_esc(_cio_num(v, 2, ' $'))}"
                           for k, v in sorted(target.items()))
        lines.append(f"• Target allocation: {parts} — доли в % и строка «Cash»: "
                     f"{_CIO_NO_PRODUCER}")
    else:
        lines.append(f"• Target allocation: {_CIO_NO_PRODUCER}")

    verdict = rec.get("verdict")
    # Слова словаря примера владельца здесь НЕ печатаются ни одним: напечатай их
    # пояснением — и читатель доходимости найдёт вердикт в МОЕЙ ПРОЗЕ, а не в
    # рендере значения, то есть ответит «дошло» про то, чего лента не говорила.
    # Нашёл это обратный контроль `test_absent_values_do_not_reach_by_the_same_door`.
    lines.append(f"• Decision: <b>{_esc(verdict) if verdict else _CIO_NO_PRODUCER}</b>"
                 " — словарь примера владельца лентой не произносится")

    legs = rec.get("legs")
    if isinstance(legs, list) and legs:
        moves = " · ".join(
            # `or 0` здесь был НОВЫМ местом класса инв. #17 (храповик
            # `test_absent_observation_ratchet` краснел на ЧИСТОМ `origin/main` после
            # доставки ADR-1153) и при этом ИЗБЫТОЧЕН по построению: условие
            # генератора ниже уже требует от `delta_usd` быть числом, поэтому
            # подставлять нечему. Правка поведения не меняет ни на один рендер и
            # снимает место класса у ПИСАТЕЛЯ, а не дописывает базу (инв. #16).
            f"{_esc(lg.get('protocol'))} {'+' if float(lg['delta_usd']) >= 0 else '−'}"
            f"{_esc(_cio_num(abs(float(lg.get('delta_usd'))), 2, ' $'))}"
            for lg in legs
            if isinstance(lg, dict) and isinstance(lg.get("delta_usd"), (int, float)))
        lines.append(f"• Recommended: {moves or _CIO_NO_PRODUCER}")
    else:
        lines.append(f"• Recommended: {_CIO_NO_PRODUCER}")

    # ADR-1154: нетто-прирост по горизонтам владельца. Складывает писатель, отчёт
    # печатает; порядок горизонтов берётся У ПИСАТЕЛЯ, а не выдумывается здесь —
    # свой список стал бы вторым объявлением одного и того же.
    inc = rec.get("expected_incremental_return_usd")
    if isinstance(inc, dict) and inc:
        order = [h for h in _cio_return_horizons() if h in inc]
        order += [h for h in inc if h not in order]
        shown = " · ".join(f"{_esc(h)} {_esc(_cio_num(inc.get(h), 2, ' $'))}" for h in order)
        lines.append(f"• Expected incremental return (нетто, за вычетом стоимости "
                     f"переключения): {shown}")
    else:
        lines.append(f"• Expected incremental return (7d · 30d · 90d): {_CIO_NO_PRODUCER} "
                     "(в записи только слагаемые)")
    lines.append(f"• Switching cost: <b>{_esc(_cio_num(rec.get('cost_usd'), 2, ' $'))}</b>")
    lines.append(f"• Break-even: <b>{_esc(_cio_num(rec.get('payback_days'), 2, ' дн'))}</b>")
    # §34, пункт «Expected persistence» (ADR-1176). До 03.12 здесь стоял
    # `_CIO_NO_PRODUCER` — и стоял ВЕРНО: длительность преимущества не считал никто,
    # а ближайшее в записи (`apy_as_of`) есть свежесть ВХОДА, не устойчивость ВЫХОДА.
    # Меру построила мёртвая сессия #1322 и довезти не успела: её вариант правил
    # писателя денежной записи (предмет №1 ADR-285) — здесь мера та же, а форма
    # носителя переведена на ADVISORY-модуль по precedent ADR-1174/1175.
    # Население пункта — ВСЯ лента, поэтому она едет производителю ВХОДОМ от того
    # же читателя, которым взята запись дня.
    lines.append(f"• Expected persistence: {_esc(_cio_persistence(rec, history))}")
    # §34, пункт «Risk (before · after)» (ADR-1174). До 03.12 здесь стоял
    # `_CIO_NO_PRODUCER` — и стоял ВЕРНО: меры риска «до/после» не было нигде. Её
    # произвёл ADR-1173 для §36, но §36 спрашивает у меры СЛОВО («риск ниже»), а
    # §34 — ДВА ЧИСЛА у каждой стороны. Пары собирает ЕДИНСТВЕННАЯ дверь
    # производителя (`risk_before_after`), она же объявляет точность печати: посчитай
    # отчёт хоть один знак сам — у чисел появилось бы второе место
    # (`.claude/rules/site-numbers.md`), и прибор §34 сверял бы доходимость со вторым
    # написанием. Отчёт здесь только ПЕЧАТАЕТ.
    lines.append(f"• Risk (до · после): {_esc(_cio_risk_sides(rec))}")
    # §34, пункт «Confidence» (ADR-1175). До 03.12 здесь стоял `_CIO_NO_PRODUCER` —
    # и стоял ВЕРНО: слова уверенности и его шкалы не производил никто, а ближайшее
    # («все ли ставки цели доказаны») есть ДА/НЕТ про входы, а не уверенность.
    # Слово собирает ЕДИНСТВЕННАЯ дверь производителя, шкала объявлена там же и
    # названа АГЕНТСКОЙ; отчёт здесь только ПЕЧАТАЕТ.
    lines.append(f"• Confidence: {_esc(_cio_confidence(rec))}")

    reasons = [str(r) for r in (rec.get("reasons") or []) if str(r).strip()]
    lines.append("• Reason: " + (" · ".join(_esc(r) for r in reasons)
                                 if reasons else _CIO_NO_PRODUCER))
    return "\n".join(lines)


def _build_factory_section(ddir: Path, repo_root: "Path | None" = None) -> str:
    """AI1 гл.19/гл.3 (мандат владельца 20.08): экономика цеха + паспорта агентов.

    Обе строки — из детерминированных модулей мониторинга; артефакт свежее —
    берём его, иначе считаем на месте (git/manifest локальны и дёшевы).
    Never raises; недоступность источника — честная строка, не молчание.
    """
    lines: list[str] = []
    try:
        try:
            from spa_core.monitoring import fleet_economics as fe

            art = ddir / fe.ARTIFACT_REL
            eco = (json.loads(art.read_text(encoding="utf-8")) if art.is_file()
                   else fe.summary(repo_root))
            if eco.get("commits") is None:
                lines.append("⚙️ Цех: экономика не измерена (git недоступен — это сигнал)")
            else:
                cost = eco.get("cost_estimate_usd")
                tail = (f" · ~${cost}" if cost is not None
                        else " · стоимость не оценена (SPA_COST_PER_CYCLE_USD)")
                lines.append(
                    f"⚙️ Цех за 24ч: циклов <b>{_esc(eco.get('cycles'))}</b> · "
                    f"коммитов {_esc(eco.get('commits'))}{tail}")
        except Exception:  # noqa: BLE001
            lines.append("⚙️ Цех: экономика недоступна (нет данных — это сигнал)")
        try:
            from spa_core.monitoring import agent_passports as ap

            mp = (Path(repo_root) / ap.MANIFEST_REL) if repo_root else None
            pa = ap.audit(mp)
            if pa.get("total") is None:
                lines.append("🪪 Паспорта агентов: не измерено (манифест не прочитан)")
            else:
                missing = pa.get("missing") or []
                tail = ""
                if missing:
                    shown = ", ".join(m.replace("com.spa.", "") for m in missing[:3])
                    more = f" +{len(missing) - 3}" if len(missing) > 3 else ""
                    tail = f" · без паспорта: {_esc(shown)}{_esc(more)}"
                lines.append(
                    f"🪪 Паспорта агентов: <b>{_esc(pa.get('with_passport'))}/"
                    f"{_esc(pa.get('total'))}</b>{tail}")
        except Exception:  # noqa: BLE001
            lines.append("🪪 Паспорта агентов: недоступно (нет данных — это сигнал)")
    except Exception:  # noqa: BLE001
        return ""
    return "\n".join(lines)


# Обязательные блоки дневного отчёта (AI1 гл.10, мандат владельца 20.08):
# «хороший результат позволяет начать работу без уточняющих вопросов».
# Маркер отсутствует ⇒ отчёт НАЗЫВАЕТ дыру сам — владелец не должен спрашивать
# «а где три пакета?» (его живой вопрос 19.08, с него стандарт и начался).
#
# Маркер обязан быть подстрокой того, что РЕНДЕРИТСЯ. Аудит 08.09: маркер
# «3 трека» не производил никто (блок называется «Пакеты (3 независимые книги)»,
# daily_telegram_report._books_lines), и отчёт год называл дыру, которой не было.
_REQUIRED_BLOCKS: "list[tuple[str, str]]" = [
    ("отчёт за день", "сводка портфеля"),
    ("Офис", "постура офиса"),
    ("Архитектура", "сторож архитектуры"),
    ("Цех", "экономика цеха"),
    ("Паспорта агентов", "паспорта агентов"),
    ("Пакеты (3 независимые книги)", "3 трека (Cons/Bal/Agg)"),
    # Мандат владельца 29.08: надзор должен быть ВИДЕН каждый день, а не
    # лежать в data/, куда не смотрит ни один читатель.
    ("Надзор аллокации", "надзор аллокации"),
    ("Доказанность APY", "доказанность APY"),
    ("Гейт доказательств", "гейт доказательств (ADR-169)"),
    ("Скачки APY", "сторож скачков APY"),
    # ADR-183: цена газа должна быть видна владельцу каждый день.
    ("Цена газа", "цена газа (ADR-183)"),
]


def _build_oversight_section(ddir: Path) -> str:
    """Три строки надзора в отчёт владельцу (AI1, мандат владельца 29.08).

    Сторож, который говорит только в файл, — это файл. Аудитор аллокации и
    доказанность APY писали свои вердикты в `data/`, где их не читал НИКТО:
    на весь отчётный слой было ноль упоминаний обоих. Сторож скачков APY имел
    верный порог (8 % для compound_v3, и он сработал бы на 9.2007 %), но его
    не звал вообще никто.

    Владелец выбрал: не новый канал в Telegram, а три строки в том отчёте,
    который он и так читает каждый день.

    Скачки считаются ВЫЗОВОМ `check_spikes()` — она читает `adapter_status` и
    ничего не пишет (ни телеграма, ни диска), поэтому отчёту можно её звать.
    Never raises; недоступность источника — честная строка, не молчание.
    """
    lines: list[str] = []

    # 1. Аудитор аллокации (ADR-055 / allocation_auditor)
    try:
        raw = json.loads((ddir / "allocation_audit_daily.json").read_text(encoding="utf-8"))
        counts = observed(raw, "counts", kind=dict) or {}
        verdict = str(raw.get("verdict") or "?")
        # Ключи именно такие: `rule_id`/`verdict` (см. allocation_auditor).
        # Первая редакция читала `rule`/`status` и молча давала пустой хвост —
        # строка выглядела рабочей, а самого нарушения не называла.
        bad = [f"{f.get('rule_id')} ({f.get('subject')})"
               for f in (raw.get("findings") or [])
               if isinstance(f, dict) and f.get("verdict") == "VIOLATION"]
        mark = {"OK": "✅", "VIOLATION": "❌", "UNCHECKED": "❓"}.get(verdict, "❓")
        tail = f" · нарушено: {_esc(', '.join(str(b) for b in bad[:3]))}" if bad else ""
        lines.append(
            f"🔎 Надзор аллокации: {mark} <b>{_esc(verdict)}</b> — "
            f"норм {_esc(counts.get('OK', 0))} · нарушений {_esc(counts.get('VIOLATION', 0))} · "
            f"не измерено {_esc(counts.get('UNCHECKED', 0))}{tail}")
    except Exception:  # noqa: BLE001
        lines.append("🔎 Надзор аллокации: нет данных — это сигнал "
                     "(allocation_auditor не отработал)")

    # 2. Доказанность APY (ADR-061 / apy_evidencer)
    try:
        raw = json.loads((ddir / "apy_evidence.json").read_text(encoding="utf-8"))
        counts = observed(raw, "counts", kind=dict) or {}
        pct = raw.get("quotable_pct")
        pct_s = _canon_pct(pct, "ru", unknown="не измерено")
        lines.append(
            f"📐 Доказанность APY: цитировать можно <b>{_esc(pct_s)}</b> чисел "
            f"(наблюдено {_esc(counts.get('L2', 0))} · косвенно {_esc(counts.get('L1', 0))} · "
            f"литерал {_esc(counts.get('L0', 0))} · не измерено {_esc(counts.get('UNCHECKED', 0))})")
    except Exception:  # noqa: BLE001
        lines.append("📐 Доказанность APY: нет данных — это сигнал "
                     "(apy_evidencer не отработал)")

    # 2б. ADR-169: САМОЕ опасное состояние — гейт доказательств выключен.
    # Уровни выше говорят «насколько доказаны числа»; здесь другой вопрос —
    # «работал ли вообще отбор по доказанности». Выключенный гейт значит, что
    # покрытие обвалилось и мы подозреваем СВОЮ поломку: капитал в этот цикл
    # раскладывался по устаревшей вселенной. Молчать об этом нельзя.
    try:
        # Файл ЗАМЕРЕН, а не угадан: `_build_feed_coverage()` уезжает в
        # `current_positions.json` под ключом `feed_coverage`. Первая редакция
        # читала `target_allocation.json` — такого файла в проде нет вовсе, и
        # строка была бы вечно «не измерен», выглядя при этом рабочей.
        raw = json.loads((ddir / "current_positions.json").read_text(encoding="utf-8"))
        cov = (observed(observed(raw, "feed_coverage", kind=dict) or {},
                    "evidence_coverage", kind=dict) or {})
        if not cov:
            lines.append("🚦 Гейт доказательств: не измерен — это сигнал")
        elif cov.get("gate_applied"):
            lines.append(
                f"🚦 Гейт доказательств: ✅ применён "
                f"({_esc(cov.get('evidenced'))} из {_esc(cov.get('attempted'))} "
                f"наблюдений, нужно {_esc(cov.get('required'))})")
        else:
            lines.append(
                f"🚦 Гейт доказательств: ⚠️ <b>НЕ применён</b> — покрытие "
                f"{_esc(cov.get('evidenced'))} из {_esc(cov.get('attempted'))} "
                f"при нужных {_esc(cov.get('required'))}: подозрение на поломку "
                f"НАШЕГО производителя, раскладка шла по устаревшей вселенной")
    except Exception:  # noqa: BLE001
        lines.append("🚦 Гейт доказательств: не измерен — это сигнал")

    # 3. Скачки APY (сторож был написан и не позван ни разу)
    try:
        from spa_core.alerts.apy_spike_monitor import APYSpikeMonitor

        spikes = APYSpikeMonitor(base_dir=str(ddir.parent)).check_spikes()
        if not spikes:
            lines.append("⚡ Скачки APY: порогов никто не превысил")
        else:
            named = ", ".join(
                f"{s.protocol} {_canon_pct(s.current_apy, 'ru', unknown='?')} > {_canon_pct(s.threshold, 'ru', unknown='?')}"
                for s in spikes[:3])
            more = f" +{len(spikes) - 3}" if len(spikes) > 3 else ""
            lines.append(f"⚡ Скачки APY: <b>{len(spikes)}</b> — {_esc(named)}{_esc(more)}")
    except Exception:  # noqa: BLE001
        lines.append("⚡ Скачки APY: не измерено — это сигнал (сторож не отработал)")

    # 4. Цена газа (ADR-183): агент меряет каждые 30 мин — отчёт показывает.
    # Затяжное «не измерено» обязано быть видно владельцу, а не только файлу:
    # отказ источников агент честно пишет как unchecked, и эта строка — его
    # единственный человеческий читатель до подключения алертов.
    try:
        raw = json.loads((ddir / "gas_price_history.json").read_text(encoding="utf-8"))
        chains = raw.get("chains") or {}
        if not chains:
            lines.append("⛽ Цена газа: нет данных — это сигнал "
                         "(gas_price_agent не отработал)")
        else:
            _REGIME_RU = {"cheap": "дёшево", "normal": "обычно",
                          "expensive": "ДОРОГО", "insufficient_history": "мало истории",
                          "unmeasured": "не измерено"}
            parts: list[str] = []
            dark: list[str] = []
            for c in ("ethereum", "base", "arbitrum", "optimism"):
                e = chains.get(c) or {}
                if e.get("source") == "live":
                    leg = e.get("usd_per_leg")
                    leg_s = (f" ${float(leg):.2f}/ногу"
                             if isinstance(leg, (int, float)) else "")
                    parts.append(f"{c[:3]} {_REGIME_RU.get(str(e.get('regime') or ''), '?')}{leg_s}")
                else:
                    dark.append(c)
            body = " · ".join(parts) if parts else "все сети не измерены — это сигнал"
            tail = f" · не измерено: {', '.join(dark)}" if dark else ""
            lines.append(f"⛽ Цена газа: {_esc(body + tail)}")
    except Exception:  # noqa: BLE001
        lines.append("⛽ Цена газа: нет данных — это сигнал "
                     "(gas_price_agent не отработал)")

    return "\n".join(lines)


def _standard_gaps(message: str) -> "list[str]":
    """Каких обязательных блоков в собранном отчёте нет. Never raises."""
    try:
        return [human for marker, human in _REQUIRED_BLOCKS if marker not in message]
    except Exception:  # noqa: BLE001
        return []


def _build_office_section(ddir: Path) -> tuple[str, list[str]]:
    """ADR-066 Фаза 2: строка house_view + строка conformance в дайджест владельца.

    Возвращает (html-секция, [repo-relative пути УСПЕШНО прочитанных файлов]) —
    квитанции по ним пишет run_daily_digest ПОСЛЕ фактической отправки.
    Файл не прочитан ⇒ честная строка «нет данных», в consumed не попадает.
    Never raises.
    """
    lines: list[str] = []
    consumed: list[str] = []
    try:
        hv_rel = "data/investment_os/chief_investment.json"
        try:
            hv = json.loads((ddir / "investment_os" / "chief_investment.json").read_text())
            view = hv.get("house_view") or {}
            conflicts = view.get("conflicts") or []
            tail = f" · конфликт: {_esc(str(conflicts[0])[:80])}" if conflicts else ""
            lines.append(f"🏛 Офис: постура <b>{_esc(view.get('overall_posture'))}</b>{tail}")
            consumed.append(hv_rel)
        except Exception:  # noqa: BLE001
            lines.append("🏛 Офис: house_view недоступен (нет данных — это сигнал)")
        conf_rel = "data/architecture_conformance.json"
        try:
            conf = json.loads((ddir / "architecture_conformance.json").read_text())
            c = observed(conf, "counts", kind=dict) or {}
            lines.append(
                f"🏗 Архитектура: <b>{_esc(conf.get('overall'))}</b> — "
                f"critical {c.get('critical', '?')} · warn {c.get('warn', '?')} · "
                f"unchecked {c.get('unchecked', '?')}")
            consumed.append(conf_rel)
        except Exception:  # noqa: BLE001
            lines.append("🏗 Архитектура: отчёт сторожа недоступен (нет данных — это сигнал)")
        health_rel = "data/investment_os/_health.json"
        try:
            json.loads((ddir / "investment_os" / "_health.json").read_text())
            consumed.append(health_rel)  # читается ради квитанции офис-здоровья
        except Exception:  # noqa: BLE001
            pass
        loop_rel = "data/loop_health.json"
        try:
            lh = json.loads((ddir / "loop_health.json").read_text())
            fate = lh.get("cards_fate") or {}
            lines.append(
                f"🔁 Петля: открыто {lh.get('open_cards', '?')} · "
                f"взято в работу {fate.get('in_progress', 0) + fate.get('done_by_human', 0)} · "
                f"рецидивов {lh.get('recurrences_total', '?')}")
            consumed.append(loop_rel)
        except Exception:  # noqa: BLE001
            pass  # петля моложе дайджеста — до первого прогона строки честно нет
    except Exception:  # noqa: BLE001
        return "", []
    return "\n".join(lines), consumed


# ── headline: первое утреннее сообщение ──────────────────────────────────────
#
# Аудит 08.09: владелец получал 56 строк, где английские шапки мешались с
# русским хвостом, единственная настоящая тревога дня стояла 51-й строкой
# кодом правила, а «жива ли система» не отвечал никто (system_health.json
# CRITICAL и 74/77 агентов не читались вовсе). Заголовок — ≤HEADLINE_MAX_CHARS
# знаков, по-русски, самое важное первым. Каждый источник, которого нет, — «не
# измерено» (третий исход), никогда догадка.
#
# Бюджет поднят 1000 → 1100 циклом #1324 (ADR-1173) — вторая НАМЕРЕННАЯ правка этого
# числа, по той же причине и тем же порядком (инв. #16, запись в журнале недели).
# Замер, который её потребовал: §36 приказа владельца требует девять выводов основного
# экрана, последние ДВА («изменится ли риск» · «нужна ли моя реакция») не производились
# никем, и с ними компактная форма даёт 989 знаков — запас 11, то есть одно слово в
# заголовке чужой карточки или одно имя протокола, и _drop_trailing_lines КАЖДОЕ УТРО
# снимал бы строку трека. Выбор тот же, что у #1316: «подрезать слова владельца под
# число» либо «назвать число». 1100 знаков телефон читает так же (предел Telegram —
# 4096). Порог остаётся ЖЁСТКИМ контрактом: усечение и компактная форма не отменены ни
# одной веткой, и запас сегодня 111 знаков — он ИЗМЕРЕН, а не назначен.
#
# Бюджет поднят 900 → 1000 циклом #1316 (ADR-1167), и это НАМЕРЕННАЯ правка чужого
# числа (инв. #16, запись в журнале недели). Замер, который её потребовал: пять
# выводов §36 приказа владельца («что советует», расчётный потолок, выигрыш,
# стоимость, срок окупаемости) на экран не доходили ВОВСЕ; с ними компактная форма
# даёт 929 знаков, то есть при пороге 900 _drop_trailing_lines КАЖДОЕ УТРО снимал бы
# последнюю строку трека. Выбор был между «подрезать слова владельца под число» и
# «назвать число»: 1000 знаков телефон читает так же (предел Telegram — 4096), а
# терять строку трека каждый день ради 29 знаков бюджета — цена не та. Порог
# остаётся ЖЁСТКИМ контрактом: усечение и компактная форма не отменены ни одной
# веткой, и запас сегодня 71 знак — он ИЗМЕРЕН, а не назначен.
HEADLINE_MAX_CHARS = 1100
HEADLINE_FOOTER = "📄 Подробности — следующим сообщением."
_UNMEASURED = "не измерено"

# One table for the report and the cockpit (ADR-612): owner_language owns the wording.
from spa_core.studio_os.owner_language import SYSTEM_DOMAIN_RU as _DOMAIN_RU  # noqa: E402
_STATUS_MARK = {"OK": "🟢", "INFO": "🟢", "WARNING": "🟠", "CRITICAL": "🔴"}
_STATUS_WORD = {"OK": "в порядке", "INFO": "в порядке",
                "WARNING": "есть предупреждения", "CRITICAL": "КРИТИЧНО"}
# Советующие пакеты — paper, капитал не двигают (инвариант #9).
_ADVISORY_BOOKS = ("balanced", "aggressive")


def _load_json(ddir: Path, name: str) -> Any:
    """Документ из ``ddir/name`` или ``None`` — третий исход, не догадка."""
    try:
        return json.loads((ddir / name).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — missing/corrupt ⇒ «не измерено»
        return None


def _clip(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _fmt_ts(iso: Any) -> str:
    """'2026-09-08T17:27:38+00:00' → '08.09 19:27 Мадрид'; непарсибельное — как есть.

    Время для владельца — Europe/Madrid, CET/CEST сами (ADR-660); в данных отметка остаётся UTC."""
    from spa_core.utils.presentation import to_owner_time
    local = to_owner_time(iso) if isinstance(iso, str) else None
    if local is None:
        return _clip(str(iso), 25)
    return local.strftime("%d.%m %H:%M") + " Мадрид"


def _system_line(ddir: Path, compact: bool = False) -> str:
    """«🟢/🟠/🔴 Система: …» из system_health.json — статус + домены словами."""
    sh = _load_json(ddir, "system_health.json")
    sh = sh if isinstance(sh, dict) else {}
    status = str(sh.get("overall_status") or "").upper()
    if not status:
        # §36: имя артефакта на основном экране — implementation path. Что именно
        # не прочитано, видно в «Подробнее» и в журнале агента, а владельцу нужен
        # третий исход, а не путь к файлу.
        return f"⚪ Система: {_UNMEASURED} (состояние системы не прочитано)"
    domains: dict = sh.get("domains") if isinstance(sh.get("domains"), dict) else {}
    by_status: dict[str, list[str]] = {"CRITICAL": [], "WARNING": []}
    for key, doc in domains.items():
        st = str(doc.get("status") or "").upper() if isinstance(doc, dict) else ""
        if st in by_status:
            by_status[st].append(_DOMAIN_RU.get(str(key), str(key)))
    crit_checks = [str(c.get("id")) for c in (sh.get("checks") or [])
                   if isinstance(c, dict) and str(c.get("status") or "").upper() == "CRITICAL"
                   and c.get("id")]
    parts: list[str] = []
    if by_status["CRITICAL"]:
        ids = f" ({', '.join(crit_checks[:2])})" if (crit_checks and not compact) else ""
        parts.append("сбой: " + ", ".join(by_status["CRITICAL"]) + ids)
    if by_status["WARNING"] and not compact:
        parts.append("предупреждения: " + ", ".join(by_status["WARNING"]))
    elif by_status["WARNING"]:
        parts.append(f"предупреждений: {len(by_status['WARNING'])}")
    head = f"{_STATUS_MARK.get(status, '⚪')} Система: {_STATUS_WORD.get(status, status)}"
    return _esc(head + (" — " + " · ".join(parts) if parts else ""))


def _fleet_line(ddir: Path, data: dict) -> str:
    """Агенты · последний цикл · стоп-кран · аварийный статус — одной строкой."""
    parts: list[str] = []
    ah = _load_json(ddir, "agent_health.json")
    if (isinstance(ah, dict) and isinstance(ah.get("healthy_count"), int)
            and isinstance(ah.get("total_agents"), int)):
        parts.append(f"агенты {ah['healthy_count']} из {ah['total_agents']} в порядке")
    else:
        parts.append(f"агенты: {_UNMEASURED}")
    st = _load_json(ddir, "paper_trading_status.json")
    ts = st.get("last_cycle_ts") if isinstance(st, dict) else None
    parts.append(f"цикл {_fmt_ts(ts)}" if ts else f"цикл: {_UNMEASURED}")
    # Контракт governance/kill_switch.check_manual_trigger: файл есть и в нём
    # не сказано active:false ⇒ стоп-кран включён.
    ks_path = ddir / "kill_switch_active.json"
    if ks_path.exists():
        ks = _load_json(ddir, "kill_switch_active.json")
        off = isinstance(ks, dict) and ks.get("active") is False
        parts.append("стоп-кран не включён" if off else "🛑 СТОП-КРАН ВКЛЮЧЁН")
    else:
        parts.append("стоп-кран не включён")
    em = _load_json(ddir, "emergency_status.json")
    em_status = str(em.get("status") or "").upper() if isinstance(em, dict) else ""
    if not em_status:
        parts.append(f"аварийный статус: {_UNMEASURED}")
    elif em_status == "CLEAR":
        parts.append("аварий нет")
    else:
        parts.append(f"аварийный статус {em_status}")
    return "🤖 " + _esc(" · ".join(parts))


def _display_names(ddir: Path) -> dict[str, str]:
    doc = _load_json(ddir, "adapter_status.json")
    adapters = doc.get("adapters") if isinstance(doc, dict) else None
    if not isinstance(adapters, dict):
        return {}
    return {str(k): str(v.get("display_name") or k)
            for k, v in adapters.items() if isinstance(v, dict)}


def _positions_diff(ddir: Path) -> "tuple[str, list[str]] | None":
    """(«07.09 → 08.09», строки «• имя: $a → $b») по двум последним барам; None — не измерено."""
    eq = _load_json(ddir, "equity_curve_daily.json")
    daily = eq.get("daily") if isinstance(eq, dict) else None
    if not isinstance(daily, list) or len(daily) < 2:
        return None
    prev, last = daily[-2], daily[-1]
    if not (isinstance(prev, dict) and isinstance(last, dict)):
        return None
    p0, p1 = prev.get("positions"), last.get("positions")
    if not (isinstance(p0, dict) and isinstance(p1, dict)):
        return None
    names = _display_names(ddir)
    changes: list[tuple[float, str, float, float]] = []
    for key in set(p0) | set(p1):
        a, b = p0.get(key, 0.0), p1.get(key, 0.0)
        if not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            continue
        if abs(float(b) - float(a)) >= 1.0:
            changes.append((abs(float(b) - float(a)), names.get(str(key), str(key)), float(a), float(b)))
    changes.sort(key=lambda c: (-c[0], c[1]))
    span = f"{_short_date(prev.get('date'))} → {_short_date(last.get('date'))}"
    return span, [f"• {_esc(name)}: {_fmt_money(a)} → {_fmt_money(b)}" for _, name, a, b in changes]


def _short_date(value: Any) -> str:
    s = str(value or "")
    return f"{s[8:10]}.{s[5:7]}" if len(s) >= 10 else (s or "?")


def _oversight_lines(ddir: Path, compact: bool = False) -> list[str]:
    """Только НЕ-OK находки надзора аллокации — СЛОВАМИ ВЛАДЕЛЬЦА (§36 ТЗ «Portfolio CIO»).

    Эти строки идут ТОЛЬКО на основной экран (единственный зов — ``_changed_lines``
    внутри ``_compose_headline``), а там владелец запретил видеть optimizer internals,
    technical IDs и прочие четыре класса. Поэтому проза находки и подписи предметов
    проходят через ОДНУ дверь :mod:`spa_core.telegram.reports.owner_words`, а код
    правила и ключ протокола на экран НЕ печатаются вовсе: техническая личность
    находки уже стоит во втором сообщении («Подробнее»), где владелец её разрешил —
    ``🔎 Надзор аллокации: … нарушено: ECON-10 (compound_v3)``. Ничего не теряется,
    меняется ЭКРАН, на который это попадает.

    Отказ двери (осталось латинское слово вне словаря владельца) гасит не находку, а
    только её ПРОЗУ: владелец всё равно узнаёт, что нарушение ЕСТЬ, и куда смотреть.
    """
    raw = _load_json(ddir, "allocation_audit_daily.json")
    if not isinstance(raw, dict):
        # §36: `allocation_auditor` — snake_case-идентификатор, запрещённый класс.
        return [f"❓ Надзор аллокации: {_UNMEASURED} (надзор не отработал)"]
    findings = [f for f in (raw.get("findings") or [])
                if isinstance(f, dict) and f.get("verdict") != "OK"]
    if not findings:
        return ["✅ Надзор аллокации: нарушений нет"]
    viol = [f for f in findings if f.get("verdict") == "VIOLATION"]
    other = [f for f in findings if f.get("verdict") != "VIOLATION"]
    limit = 90 if compact else 160
    names = _display_names(ddir)
    out: list[str] = []
    for f in viol[:2]:
        detail = str(f.get("detail") or "").strip()
        shown, rest, _why = owner_words.for_owner_screen(detail, names=names)
        if shown is not None:
            out.append(f"⚠️ Нарушение: {_esc(_clip(shown, limit))}")
        elif rest:
            # ОТКАЗ: проза есть, но набрана не словами владельца (остаток назван).
            out.append("⚠️ Нарушение надзора аллокации есть — названо техническими "
                       "словами, они в подробностях")
        else:
            # НЕ ИЗМЕРЕНО: прозы у находки нет вовсе — это другой исход (инв. #17),
            # и путать его с отказом значило бы соврать владельцу о причине.
            out.append("⚠️ Нарушение надзора аллокации есть — словами оно не "
                       "описано, подробности следующим сообщением")
    if len(viol) > 2:
        out.append(f"⚠️ …и ещё нарушений: {len(viol) - 2}")
    if other:
        # UNCHECKED — третий исход: правило не посчитано, а не «всё хорошо».
        shown_subjects, hidden = owner_words.owner_safe_subset(
            [f.get("subject") for f in other[:3]], names=names)
        tail = ", ".join(_esc(s) for s in shown_subjects)
        if hidden:
            # Скрытые НЕ умалчиваются: их столько-то, и они в подробностях.
            tail = (tail + " · " if tail else "") + f"и ещё {len(hidden)} — в подробностях"
        out.append(f"❓ Не измерено правил надзора: {len(other)} ({tail})")
    return out


def _frontmatter(path: Path) -> dict[str, str]:
    """Плоские ключи YAML-шапки карточки (status/title/created); без YAML-парсера."""
    out: dict[str, str] = {}
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            first = fh.readline().strip()
            if first != "---":
                return out
            for _ in range(60):
                line = fh.readline()
                if not line or line.strip() == "---":
                    break
                m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*$", line)
                if m:
                    out[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    except OSError:
        return {}
    return out


def _owner_queue(ddir: Path, tracker_dir: "Path | None" = None) -> "tuple[int, str] | None":
    """(сколько карточек ждёт владельца, заголовок самой новой) или None — не измерено.

    Источник — карточки ``nimbalyst-local/tracker/*.md`` со ``status: needs-owner``
    в ДЕРЕВЕ этого кода; запасной — ``data/owner_queue*.json``, если такой артефакт
    вообще есть (на 08.09 его нет).
    """
    tdir = tracker_dir if tracker_dir is not None else _REPO_ROOT / "nimbalyst-local" / "tracker"
    if not tdir.is_dir():
        return _owner_queue_fallback(ddir)
    cards: list[tuple[str, float, str]] = []
    try:
        for p in tdir.glob("*.md"):
            fm = _frontmatter(p)
            if fm.get("status") != "needs-owner":
                continue
            cards.append((fm.get("created", ""), p.stat().st_mtime, fm.get("title") or p.stem))
    except OSError:
        return _owner_queue_fallback(ddir)
    cards.sort(reverse=True)
    return len(cards), (cards[0][2] if cards else "")


def _owner_queue_fallback(ddir: Path) -> "tuple[int, str] | None":
    for p in sorted(ddir.glob("owner_queue*.json")):
        doc = _load_json(ddir, p.name)
        items = doc.get("items") if isinstance(doc, dict) else doc
        if isinstance(items, list):
            open_ = [i for i in items if isinstance(i, dict)
                     and i.get("status", "needs-owner") == "needs-owner"]
            title = str(open_[0].get("title") or "") if open_ else ""
            return len(open_), title
    return None


def _owner_line(ddir: Path, compact: bool = False) -> str:
    q = _owner_queue(ddir)
    if q is None:
        return f"🧑‍⚖️ Ждут тебя: {_UNMEASURED} (очередь карточек не прочитана)"
    n, newest = q
    if n == 0:
        return "🧑‍⚖️ Ждут тебя: карточек нет"
    tail = f" · новая: «{_esc(_clip(newest, 40 if compact else 80))}»" if newest else ""
    return f"🧑‍⚖️ Ждут тебя: карточек {n}{tail}"


def _evidenced_return(ddir: Path) -> "tuple[float, int, str] | None":
    """(накопленный %, подтверждённых дней, якорь) по golive_status + equity_curve; None — не измерено."""
    gl = _load_json(ddir, "golive_status.json")
    if not isinstance(gl, dict):
        return None
    days, anchor = gl.get("real_track_days"), gl.get("evidenced_anchor")
    if not (isinstance(days, int) and isinstance(anchor, str)):
        return None
    eq = _load_json(ddir, "equity_curve_daily.json")
    daily = eq.get("daily") if isinstance(eq, dict) else None
    if not isinstance(daily, list) or not daily:
        return None
    first = next((b for b in daily if isinstance(b, dict) and str(b.get("date", "")) >= anchor), None)
    last = daily[-1] if isinstance(daily[-1], dict) else None
    if first is None or last is None:
        return None
    base = first.get("open_equity", first.get("close_equity"))
    close = last.get("close_equity", last.get("equity"))
    if not (isinstance(base, (int, float)) and isinstance(close, (int, float)) and base > 0):
        return None
    return (float(close) / float(base) - 1.0) * 100.0, days, anchor


def _track_lines(data: dict, ddir: Path) -> list[str]:
    """«💰 Бумажный трек» — те же числа, что в подробностях, только короче."""
    lines = ["💰 <b>Бумажный трек</b> (paper, капитал виртуальный)"]
    ev = _evidenced_return(ddir)
    cum = (f"{_canon_pct(ev[0], 'ru', signed=True)} за {ev[1]} подтверждённых дн. (с {_esc(ev[2])})" if ev
           else f"накопленный % за подтверждённые дни: {_UNMEASURED}")
    lines.append(f"{_fmt_money(data.get('equity_usd'))} · "
                 f"{_fmt_money(data.get('daily_pnl_usd'), signed=True)} за день · {cum}")
    lines.append(f"APY сегодня {_fmt_pct(data.get('apy_today_pct'))} · "
                 f"среднее за 7 дн. {_fmt_pct(data.get('apy_7day_avg_pct'))}")
    books = (data.get("books_summary") or {}).get("books") if isinstance(data.get("books_summary"), dict) else None
    if isinstance(books, dict):
        adv = [books[k] for k in _ADVISORY_BOOKS
               if isinstance(books.get(k), dict) and books[k].get("available")
               and isinstance(books[k].get("equity"), (int, float))]
        total = sum(float(b["equity"]) for b in adv)
        lines.append("Советующие пакеты (paper, капитал не двигают): "
                     f"Σ {_fmt_money(total) if adv else _UNMEASURED}")
    else:
        lines.append(f"Советующие пакеты (paper): {_UNMEASURED}")
    return lines


def _changed_lines(ddir: Path, compact: bool = False) -> list[str]:
    diff = _positions_diff(ddir)
    if diff is None:
        # §36: `equity_curve` — имя артефакта; владельцу нужны «два дня трека».
        head = [f"📌 <b>Что изменилось</b>: позиции — {_UNMEASURED} (нужны два дня трека)"]
    else:
        span, rows = diff
        head = [f"📌 <b>Что изменилось</b> (позиции {span})"]
        if not rows:
            head.append("• позиции без изменений")
        elif compact and len(rows) > 4:
            # Схлопывать есть смысл, только если хвост длиннее одной строки.
            head.extend(rows[:3])
            head.append(f"• …и ещё изменений: {len(rows) - 3}")
        else:
            head.extend(rows)
    return head + _oversight_lines(ddir, compact=compact)


#: Ключи ``data``, которыми сборщик отчёта несёт два ПОСЛЕДНИХ вывода §36. Объявлены
#: ЗДЕСЬ один раз: прибор §36 (``owner_ui_census.OUTPUT_SPEC``) называет их носителем,
#: и разойдись два написания — он честно доложил бы «производителя нет».
OWNER_RISK_KEY = "owner_risk_shift_phrase"
OWNER_REACTION_KEY = "owner_reaction_phrase"
#: Причины рядом с фразами: владельцу на экран они не идут (§36 — там только слова
#: владельца), но в ``data`` лежат, чтобы «почему так» было перемеряемо без запуска
#: производителя заново.
OWNER_RISK_WHY_KEY = "owner_risk_shift_why"
OWNER_REACTION_WHY_KEY = "owner_reaction_why"


def _owner_risk_and_reaction_keys(ddir: Path) -> dict:
    """Два вывода §36 ключами ``data`` — ``None`` означает НЕ ИЗМЕРЕНО с причиной.

    Производитель — ``spa_core.analytics.owner_risk_and_reaction`` (ADVISORY: читает
    запись решения и ничего не двигает). Ввоз не удался либо ленты нет ⇒ фразы
    ``None``, а ПРИЧИНА всё равно ложится в ``data``: «ключ есть, значения нет» и
    «ключа нет вовсе» — разные ответы (инв. #17), и прибор §36 их различает.

    Never raises: отчёт не вправе падать от чужого ввоза.
    """
    out: dict[str, "str | None"] = {
        OWNER_RISK_KEY: None, OWNER_REACTION_KEY: None,
        OWNER_RISK_WHY_KEY: None, OWNER_REACTION_WHY_KEY: None}
    try:
        from spa_core.analytics import owner_risk_and_reaction as orr
    except Exception as exc:  # noqa: BLE001
        why = f"производитель §36 не ввезён: {type(exc).__name__}: {exc}"
        out[OWNER_RISK_WHY_KEY] = out[OWNER_REACTION_WHY_KEY] = why
        return out
    try:
        doc = orr.owner_outputs(_cio_last_record(ddir))
    except Exception as exc:  # noqa: BLE001
        why = f"производитель §36 отказал: {type(exc).__name__}: {exc}"
        out[OWNER_RISK_WHY_KEY] = out[OWNER_REACTION_WHY_KEY] = why
        return out
    out[OWNER_RISK_KEY] = doc["risk"].get("phrase")
    out[OWNER_REACTION_KEY] = doc["reaction"].get("phrase")
    out[OWNER_RISK_WHY_KEY] = doc["risk"].get("reason")
    out[OWNER_REACTION_WHY_KEY] = doc["reaction"].get("reason")
    return out


def _advice_lines(ddir: Path, compact: bool = False, data: "dict | None" = None) -> list[str]:
    """«🧠 Что система советует» — ПЯТЬ выводов §36, у которых производитель ЕСТЬ,
    а до ОСНОВНОГО экрана владельца они не доходили.

    Замер прибора §36 (``spa_core/analytics/owner_ui_census.py``, живое состояние
    2026-12-02, ADR-1166): объявлено 9 выводов основного экрана, производится 7, на
    экране — **2**. Пять остальных лежали в ленте решений и доходили до «Подробнее» и
    до дашборда, то есть ровно форма ADR-808: «объяснение доходит до соседа, но не до
    того, кому оно адресовано». Это и есть CRITICAL §36 — ДОХОДИМОСТЬ, а не форма.

    Что блок делает и чего НЕ делает:

    * ни одного числа не вычисляет (третье место для чисел запрещено,
      ``.claude/rules/site-numbers.md``) — числа берутся из записи решения как они там
      лежат, рендер русский и ОДНОЙ дверью (:func:`_cio_num`). Ставка печатается
      ГОДОВОЙ и помечена как годовая: ставка без периода — намерение, а не число;
    * вердикт печатается СЛОВОМ ВЛАДЕЛЬЦА через единственную дверь
      :func:`spa_core.telegram.reports.owner_words.verdict_for_owner`. Внутреннее слово
      (``HOLD``) на основной экран не попадает ВОВСЕ — §36 его там запретил, — и не
      теряется: оно стои́т в «Подробнее», где владелец его разрешил сам;
    * каждый пункт несёт свой ЯРЛЫК, и ярлык не набран здесь, а взят у двери
      (``owner_words.screen_label``). Благодаря ярлыку доходимость двух чисел, у
      которых точного рендера нет ПО ПОСТРОЕНИЮ («Выигрыш от хода» 0,008 пп и
      «Стоимость хода» 36,00 $), становится ИЗМЕРИМОЙ — без понижения порога точной
      оси (инв. #16): у ярлыка сверяется РАВЕНСТВО, а не вхождение подстроки.

    **Дверь слов владельца спрашивается о ПРОЗЕ пункта, а не о собранной строке** — тот
    же порядок, что у :func:`_oversight_lines`, и причина та же: дверь судит СЛОВА, а
    разметка (``<b>``) и значок пункта словами не являются. Шапка блока — литерал без
    подстановок: протечь в неё нечему, а латиница в ней ровно одна и это токен
    честности ``paper`` (он объявлен словом владельца у двери).

    Три исхода различимы у каждого пункта (инв. #17): число есть · производителя у
    числа нет (``нет производителя`` — СЛОВО, а не ноль) · ленты решений нет вовсе,
    и тогда блок есть ОДНА строка-сигнал, а не молчание.

    Never raises.
    """
    rec = _cio_last_record(ddir)
    if rec is None:
        # §36: имя артефакта на экран владельца не печатается — владельцу нужна ЛЕНТА.
        return [f"🧠 <b>Что система советует</b>: {_UNMEASURED} (лента решений не прочитана)"]

    advice = owner_words.screen_label("Что система предлагает сделать") or "Сейчас советует"
    word, why = owner_words.verdict_for_owner(rec.get("verdict"))
    if word is not None:
        verdict_line = f"{advice}: {_esc(_owner_prose(word))}"
    else:
        # ОТКАЗ («слово есть, перевода нет») и НЕ ИЗМЕРЕНО («вердикта нет») различимы
        # причиной двери, и причина печатается владельцу, а не глотается.
        verdict_line = (f"{advice}: {_UNMEASURED} "
                        f"({_esc(_owner_prose(why or 'причина не названа'))})")

    items: list[tuple[str, object, int, str]] = [
        ("Потенциальная доходность", rec.get("target_apy_pp"), 2, " % годовых"),
        ("Сколько это даст", rec.get("gain_pp"), 3, " пп"),
        ("Сколько стоит", rec.get("cost_usd"), 2, " $"),
        ("Когда окупится", rec.get("payback_days"), 1, " дн."),
    ]
    rendered: list[str] = []
    for output, value, decimals, unit in items:
        mark = owner_words.screen_label(output)
        if mark is None:
            # Ярлык объявляет дверь; без подписи число привязать не к чему, и печатать
            # его безымянным значило бы выдать улику, которой нет (docs/37).
            continue
        rendered.append(_esc(_owner_prose(f"{mark} {_cio_num(value, decimals, unit)}")))

    # §36, два ПОСЛЕДНИХ вывода (ADR-1173). Числа здесь не рождаются и фразы тоже:
    # оба значения посчитаны ОДИН раз в `build_digest_message` и взяты из `data` как
    # они там лежат. `data` не подан (``build_headline_message`` это разрешает) ⇒
    # «не измерено» СЛОВОМ, а не молчание и не пропуск пункта.
    for output, key in (("Изменится ли риск", OWNER_RISK_KEY),
                        ("Нужна ли моя реакция", OWNER_REACTION_KEY)):
        mark = owner_words.screen_label(output)
        if mark is None:
            continue
        phrase = (data or {}).get(key)
        said = str(phrase) if isinstance(phrase, str) and phrase.strip() else _UNMEASURED
        rendered.append(_esc(_owner_prose(f"{mark}: {said}")))

    head = "🧠 <b>Что система советует</b> (paper, капитал не двигает)"
    if compact:
        # Схлопывать есть смысл только В ОДНУ строку, и привязка от склейки не
        # страдает: ярлык остаётся при своём числе, а сверяется РАВЕНСТВО.
        return [head, " · ".join([verdict_line] + rendered)]
    return [head, verdict_line] + [f"• {r}" for r in rendered]


def _owner_prose(text: str) -> str:
    """Проза пункта, прошедшая дверь слов владельца; отказ — НАЗВАННАЯ замена.

    Отказ гасит ПРОЗУ пункта, а не сам пункт: владелец всё равно узнаёт, что пункт
    есть и где его читать. Молча пропустить строку значило бы соврать умолчанием.
    """
    shown, _rest, _why = owner_words.for_owner_screen(text)
    return shown if shown is not None else "пункт назван техническими словами — он в подробностях"


def _compose_headline(data: dict, ddir: Path, compact: bool) -> str:
    blocks = [
        [_system_line(ddir, compact=compact), _fleet_line(ddir, data)],
        _changed_lines(ddir, compact=compact),
        _advice_lines(ddir, compact=compact, data=data),
        [_owner_line(ddir, compact=compact)],
        _track_lines(data, ddir),
        [HEADLINE_FOOTER],
    ]
    return "\n\n".join("\n".join(b) for b in blocks)


def _drop_trailing_lines(msg: str) -> str:
    """Последний рубеж бюджета: снимать ЦЕЛЫЕ строки с конца тела (подвал остаётся).

    Строки в заголовке идут по убыванию важности, поэтому теряется хвост трека,
    а не «жива ли система». Резать строку посередине — нечитаемо.
    """
    body = msg[: msg.rfind("\n\n" + HEADLINE_FOOTER)]
    lines = body.split("\n")
    while lines and len("\n".join(lines)) + len(HEADLINE_FOOTER) + 3 > HEADLINE_MAX_CHARS:
        lines.pop()
        while lines and not lines[-1].strip():
            lines.pop()
    return "\n".join(lines) + "\n…\n\n" + HEADLINE_FOOTER


def build_headline_message(data: dict, ddir: "str | Path") -> str:
    """Первое утреннее сообщение: ≤``HEADLINE_MAX_CHARS`` знаков, по-русски.

    ``data`` — результат ``build_report_data`` (может быть ``{}``: тогда числа
    трека честно «—»/«не измерено»); ``ddir`` — каталог ``data/``. Порядок:
    жива ли система → что изменилось (позиции + не-OK надзор словами) → что
    ждёт владельца → бумажный трек → «Подробности — следующим сообщением».
    Длина — жёсткий контракт: сначала компактный вариант, затем усечение тела
    с сохранением подвала. Never raises.
    """
    ddir = Path(ddir)
    try:
        msg = _compose_headline(data or {}, ddir, compact=False)
        if len(msg) > HEADLINE_MAX_CHARS:
            msg = _compose_headline(data or {}, ddir, compact=True)
        if len(msg) > HEADLINE_MAX_CHARS:
            msg = _drop_trailing_lines(msg)
        return msg
    except Exception as exc:  # noqa: BLE001 — never raise, never guess
        log.warning("daily digest: headline build failed: %s", exc)
        # §36: текст исключения на экране владельца не ограничен ничем — он несёт
        # пути, имена полей и значения перечислений. Поэтому он проходит ТУ ЖЕ дверь,
        # а при отказе владелец получает факт («не собрался») и адрес причины —
        # журнал агента, куда она уже записана строкой выше.
        shown, _rest, _why = owner_words.for_owner_screen(_clip(str(exc), 80))
        tail = shown if shown is not None else "причина в журнале агента"
        return (f"⚪ Система: {_UNMEASURED} (заголовок не собрался: {_esc(tail)})"
                f"\n\n{HEADLINE_FOOTER}")


# ── idempotency guard ────────────────────────────────────────────────────────
def _guard_path(ddir: Path) -> Path:
    return ddir / GUARD_FILENAME


def _already_sent_today(ddir: Path, today: str) -> bool:
    try:
        doc = atomic_load(str(_guard_path(ddir)), default={})
        if isinstance(doc, dict):
            return doc.get("date") == today
    except Exception:  # noqa: BLE001
        pass
    return False


def _mark_sent_today(ddir: Path, today: str, now_iso: str) -> None:
    try:
        atomic_save({"date": today, "sent_at": now_iso}, str(_guard_path(ddir)))
    except Exception:  # noqa: BLE001
        log.warning("daily digest: guard write failed", exc_info=True)


def _days_between(prev_iso: str, today_iso: str) -> int | None:
    """Whole UTC days from ``prev_iso`` (YYYY-MM-DD) to ``today_iso``, or None."""
    try:
        d0 = datetime.strptime(prev_iso[:10], "%Y-%m-%d").date()
        d1 = datetime.strptime(today_iso[:10], "%Y-%m-%d").date()
        return (d1 - d0).days
    except (ValueError, TypeError):
        return None


def _detect_and_record_miss(ddir: Path, today: str, now_iso: str) -> dict:
    """Make a SILENTLY missed digest day VISIBLE (logged + flagged in state).

    WS-2.4 digest-miss guard: on each run we compare the last successfully-sent
    ``daily_summary`` date against today. If more than one calendar day elapsed
    (e.g. state jumped 06-26 → 06-28, so 06-27 was never sent), at least one day
    was silently missed. We DO NOT fabricate a sent-state for the missed day
    (honesty); instead we record the gap under ``daily_summary_misses`` (an
    append-only, capped list of {detected_at, last_sent, today, days_missed})
    and emit a WARNING so the miss is observable, never silent.

    Returns a dict ``{"days_missed": int, "last_sent": str|None}`` describing the
    detected gap (``days_missed == 0`` when there is no miss). Fail-safe.
    """
    info: dict[str, object] = {"days_missed": 0, "last_sent": None}
    try:
        path = ddir / ALERT_STATE_FILENAME
        doc = atomic_load(str(path), default={})
        if not isinstance(doc, dict):
            doc = {}
        last_sent = str(doc.get("daily_summary", "") or "")[:10]
        info["last_sent"] = last_sent or None
        if not last_sent:
            return info  # never sent → no "miss" to record (first-run, not a gap)
        gap = _days_between(last_sent, today)
        if gap is None or gap <= 1:
            return info  # 0 = already today, 1 = consecutive day — no miss
        days_missed = gap - 1
        info["days_missed"] = days_missed
        log.warning(
            "daily digest: %d day(s) silently MISSED — last successful daily "
            "summary %s, today %s (no send recorded for the gap)",
            days_missed, last_sent, today,
        )
        misses = doc.get("daily_summary_misses")
        if not isinstance(misses, list):
            misses = []
        misses.append({
            "detected_at": now_iso,
            "last_sent": last_sent,
            "today": today,
            "days_missed": days_missed,
        })
        doc["daily_summary_misses"] = misses[-50:]  # cap the audit list
        atomic_save(doc, str(path))
    except Exception:  # noqa: BLE001
        log.warning("daily digest: miss-guard write failed", exc_info=True)
    return info


def _mark_daily_summary_sent(ddir: Path, today: str) -> None:
    """Record that today's daily Telegram summary went out.

    Updates ``data/telegram_alert_state.json`` setting ``daily_summary`` to the
    UTC date, atomically, PRESERVING the other state keys (red_flag, gap_alert,
    weekly_report, daily_summary_misses). This is the state the go-live gate
    (``GoLiveChecker._check_telegram_alert_today``) reads — the RETIRED legacy
    daily-report agents used to write it, so the new digest must take that over
    or ``telegram_alert_today`` could never pass again. Honest: only called on a
    SUCCESSFUL send, so the criterion reflects "the summary actually went out
    today", never force-passed. Fail-safe (never raises).
    """
    try:
        path = ddir / ALERT_STATE_FILENAME
        doc = atomic_load(str(path), default={})
        if not isinstance(doc, dict):
            doc = {}
        doc["daily_summary"] = today
        doc["daily_summary_sent_at"] = datetime.now(timezone.utc).isoformat()
        atomic_save(doc, str(path))
    except Exception:  # noqa: BLE001
        log.warning("daily digest: alert-state write failed", exc_info=True)


# ── transport (allowlisted) ──────────────────────────────────────────────────
def _send_html(message: str) -> bool:
    try:
        from spa_core.alerts.telegram_client import _post_message
        return bool(_post_message({"text": message, "parse_mode": "HTML"}))
    except Exception as exc:  # noqa: BLE001
        log.warning("daily digest: send failed: %s", exc)
        return False


def run_daily_digest(
    date_str: Optional[str] = None,
    *,
    data_dir: Optional[str | Path] = None,
    send: bool = True,
    force: bool = False,
    now: Optional[datetime] = None,
) -> dict:
    """Build + (optionally) send the morning pair (headline, then details).
    Idempotent per UTC date.

    Returns ``{"sent", "skipped", "headline", "message", "data", "error"}``
    (``message`` is the details text, as before). Never raises.
    """
    ddir = Path(data_dir) if data_dir else _DEFAULT_DATA_DIR
    now_dt = now or datetime.now(timezone.utc)
    today = now_dt.date().isoformat()
    result: dict[str, Any] = {
        "sent": False, "skipped": False, "headline": "", "message": "", "data": {},
        "error": None,
    }
    try:
        if send and not force and _already_sent_today(ddir, today):
            result["skipped"] = True
            log.info("daily digest: already sent for %s — skipping", today)
            # Still build the messages (for observability) but do not drain/send.
            head, msg, data = build_digest_messages(date_str, data_dir=ddir, now=now_dt, drain=False)
            result["headline"], result["message"], result["data"] = head, msg, data
            return result

        # Drain only when we will actually send (so --check doesn't lose the queue).
        head, msg, data = build_digest_messages(date_str, data_dir=ddir, now=now_dt, drain=bool(send))
        result["headline"], result["message"], result["data"] = head, msg, data
        if send:
            # WS-2.4 miss-guard: BEFORE today's send overwrites the state, detect
            # whether the previous successful day was >1 day ago (a silently
            # missed digest day) and make it visible (log + flagged state). We do
            # NOT fabricate a sent-state for the missed day.
            miss = _detect_and_record_miss(ddir, today, now_dt.isoformat())
            result["days_missed"] = miss["days_missed"]
            # Заголовок ПЕРВЫМ, подробности ВТОРЫМ. Дневной страж ставится, как
            # только заголовок ушёл: повторный запуск не должен прислать его
            # владельцу второй раз, даже если подробности не дошли — об этом
            # честно скажет error, а не дубль в чате.
            head_ok = _send_html(head)
            if head_ok:
                _mark_sent_today(ddir, today, now_dt.isoformat())
            ok = head_ok and _send_html(msg)
            result["sent"] = ok
            if ok:
                # ADR-066 Фаза 2: квитанции потребления — ТОЛЬКО после реальной
                # отправки (превью/--check не потребление) и только за то, что
                # реально прочитано в сообщение.
                try:
                    from spa_core.monitoring.consumption_receipts import write_receipt
                    for rel in data.get("office_consumed", []):
                        write_receipt(rel, "digest_daily", root=str(ddir.parent))
                except Exception:  # noqa: BLE001
                    pass
                # The go-live gate's telegram_alert_today criterion reads
                # data/telegram_alert_state.json:daily_summary — record that the
                # daily summary went out today so it can pass (the retired legacy
                # daily-report agents used to own this write).
                _mark_daily_summary_sent(ddir, today)
            else:
                result["error"] = ("Telegram send returned False (headline)" if not head_ok
                                   else "Telegram send returned False (details)")
    except Exception as exc:  # noqa: BLE001 — never raises
        log.warning("daily digest: unexpected error: %s", exc)
        result["error"] = str(exc)
    return result


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="telegram.reports.daily", description="SPA single daily digest."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="print preview, no send")
    group.add_argument("--run", action="store_true", help="send (idempotent per day)")
    parser.add_argument("--date", default=None, help="YYYY-MM-DD (default: today UTC)")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--force", action="store_true", help="ignore date-stamp guard")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.check:
        head, msg, _ = build_digest_messages(args.date, data_dir=args.data_dir, drain=False)
        print(_TAG_RE.sub("", head))
        print(f"\n──── сообщение 2/2 ({len(head)} знаков в заголовке) ────\n")
        print(_TAG_RE.sub("", msg))
        return 0

    res = run_daily_digest(args.date, data_dir=args.data_dir, send=True, force=args.force)
    if res["skipped"]:
        print("↺ Daily digest already sent today — skipped")
    elif res["sent"]:
        print("✅ Daily digest sent")
    else:
        print(f"⚠️  Not sent: {res['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
