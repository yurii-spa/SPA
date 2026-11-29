#!/usr/bin/env python3
"""Разбор блокировок RiskPolicy по ДЕВЯТИ полям владельца — и что из них журнал несёт.

Критерий §50 приказа владельца «Portfolio CIO»
(`inbox-task-portfolio-cio-dynamic-capital-alloc`) — дословно **«Разобраны 9
risk_policy_blocks.»** До цикла #1286 мерки у него не было: сводка
`scripts/cio_dod_rollup.py` печатала «пробы нет / мерки нет», то есть вердикт
было взять неоткуда.

Чего ждёт владелец — сказано в §5 ТЗ, и это ДЕВЯТЬ полей на КАЖДУЮ блокировку
------------------------------------------------------------------------------
    Risk blocks
    Открыть и проанализировать: risk_policy_blocks.json для Day 65.
    Разобрать все 9 блокировок. Для каждой показать:
      timestamp · proposed action · source · destination · amount ·
      rule that blocked · reason · whether block was correct ·
      economic consequence
    Определить: блокирует ли Risk Policy потенциально разумные portfolio
    reallocations.

То есть критерий — не «назвать причину девятки», а **разобрать каждую
блокировку по девяти названным полям и вынести вердикт о Risk Policy**.

Чем этот прибор НЕ является (замер ширины, цикл #1286)
------------------------------------------------------------------------------
Рядом лежит `docs/research/RS-portfolio-cio-diagnosis.md` §2 «Кто даёт
`blocked_by_policy` и „9 block events/день“». Он жив и отвечает — но на ДРУГОЙ
вопрос: он называет ПРЕДПОЛАГАЕМУЮ природу девятки («≈ число недоказанных пулов
в тот день»), сам признаёт, что «точный состав „девятки“ за 13.08 в git не
доехал», и ни одного из девяти полей владельца ни по одной блокировке не
показывает. Объявить его мерой этого критерия было бы ложным усилением
(ADR-1070): «природа девятки названа» и «девять блокировок разобраны по девяти
полям» — РАЗНЫЕ утверждения.

И этот же документ опровергается выжившей популяцией: он объясняет девятку
пустым фидом (`APY 0.0% below minimum` + `TVL $0 below minimum`), а в журнале
сегодня **100 из 100** блокировок несут ОДНУ И ТУ ЖЕ, другую причину —
концентрацию на одной сети. Гипотеза осталась непроверенной, и её предмет
исчез.

ПОПУЛЯЦИЯ ПРИКАЗА УТРАЧЕНА, и это измерено, а не предположено
------------------------------------------------------------------------------
`Day 65` владелец назвал сам, в своём же отчёте внутри карточки приказа
(«SPA Daily Report — Day 65 (2026-08-13)» · «Risk gate: 9 block event(s)
today»), поэтому и день, и число **читаются из карточки**, а не набираются
здесь литералом: число, набранное прибором, было бы ответом о прозе автора, а
не о приказе.

Журнал `data/risk_policy_blocks.json` — **кольцевой буфер на 100 записей**
(`spa_core/paper_trading/risk_gate.py::_record_policy_block`,
`MAX_POLICY_BLOCKS`). Он переполнился: самая ранняя выжившая запись — позже
дня приказа, то есть девяти блокировок Day 65 **не существует ни в живом
файле, ни в каноне git** (канон `data/` заморожен с июня). Разобрать их нечем,
и это ТРЕТИЙ исход оси, а не ноль.

Почему вердикт при этом НЕ «навсегда НЕ ИЗМЕРЕНО» — решение агента, названное
------------------------------------------------------------------------------
Граница ADR-285 оставляет владельцу три предмета; «какую популяцию считать
предметом разбора» ни в один не входит, поэтому решает агент и ЗАПИСЫВАЕТ
(ADR-1139). Решено так: девятка была СРЕДСТВОМ, а цель владелец назвал
следующей строкой — «определить, блокирует ли Risk Policy потенциально
разумные portfolio reallocations». Цель измерима на выжившей популяции, и она
ШИРЕ утраченной (сто событий за тринадцать дней против девяти за один).
Поэтому:

* разбор судится по **наблюдаемой** популяции целиком — каждое событие, все
  девять полей;
* **подстановка обязана быть НАПЕЧАТАНА в самом разборе**: документ, который
  не объявляет утрату дня приказа, выдаёт одну популяцию за другую, и это
  `incomplete`, а не `complete`. Молчаливая подстановка хуже отказа —
  читатель не узнает, о чьей девятке ему ответили (урок поправки ADR-918).

Пять осей, и ни одна не выводится из другой
------------------------------------------------------------------------------
1. **ПРИТЯЗАНИЕ ПРИКАЗА** — день и число блокировок, прочитанные из карточки.
2. **ПОПУЛЯЦИЯ** — что журнал несёт сегодня: сколько событий, с какого дня по
   какой. Утрата дня приказа называется здесь.
3. **ПОЛЯ ВЛАДЕЛЬЦА У ПИСАТЕЛЯ** — каждое из девяти полей на каждом событии:
   `recorded` (писатель пишет его дословно) · `derived` (выводится из
   записанного НАЗВАННЫМ выводом) · `unobservable` (входа нет вовсе, причина
   названа). Поле, которого нет ни в записи, ни в выводе, — долг ПИСАТЕЛЯ
   журнала, а не разбора.
4. **РАЗБОР** — существует ли документ, который называет каждое событие и
   каждое поле, объявляет утрату дня приказа и несёт вердикт о Risk Policy.
5. **ВЕРДИКТ ВЛАДЕЛЬЦА** — посчитан ли ответ на его последний вопрос:
   блокировались ли ходы, улучшавшие доходность.

Чего прибор НЕ докладывает (назвать слепоту — часть замера)
------------------------------------------------------------------------------
* **ПРАВДИВОСТЬ разбора.** Ось 4 судит ПРИСУТСТВИЕ и ПОЛНОТУ (каждое событие
  названо, каждое поле названо, подстановка объявлена), а не верность каждой
  клетки: верность судит независимый читатель, и выдумывать для неё меру
  значило бы завести сторожа, который отвечает «я не умею» под видом «чисто».
* **КАКИМ ДОЛЖЕН БЫТЬ порог и что писателю дописать.** Журнал блокировок пишет
  risk-гейт; и прибор, и проба только ЧИТАЮТ (предмет №1 ADR-285).
* **ПРАВИЛЬНОСТЬ блокировки вне записи.** Поле «whether block was correct»
  судится ЗАПИСЬЮ: названный предел сверяется с каноном, а превышение — с
  собственными числами записи. Печатная точность записи — одна десятая
  процента, поэтому событие, где «после хода» равно пределу, даёт **третий
  исход** (`not_confirmed_by_record`): код гейта сравнивает СТРОГО, значит
  запас лежит ниже разрешения печати, и запись своей правоты не доказывает.
  Это НЕ «блокировка неверна».
* **ИСТОРИЮ, КОТОРОЙ НЕТ.** Утраченную девятку прибор не восстанавливает ни из
  чего: появится копия (резерв, чужой клон) — ось 2 ответит о ней сама.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

#: Предмет прибора — ДОСЛОВНО критерий §50, ради которого он написан. Проба
#: сверяет его, а не имя модуля: имя можно переименовать, предмет нет.
OWNER_CRITERION = "Разобраны 9 risk_policy_blocks."

#: § ТЗ, из которого предмет собран: §5 «Этап 1 — As-Is Investigation»,
#: подраздел «Risk blocks».
OWNER_SECTIONS = (5,)

#: Девять полей владельца — ДОСЛОВНО и В ЕГО ПОРЯДКЕ. Перечень есть предмет
#: оси 3: укорачивание его здесь было бы ослаблением меры молча (инв. #16).
OWNER_FIELDS = (
    "timestamp",
    "proposed action",
    "source",
    "destination",
    "amount",
    "rule that blocked",
    "reason",
    "whether block was correct",
    "economic consequence",
)

ARTIFACT_REL = "risk_policy_blocks.json"
APY_SERIES_REL = "apy_series_daily.json"
DELIVERABLE_REL = "docs/PORTFOLIO_CIO_RISK_BLOCK_BREAKDOWN.md"
ORDER_CARD_REL = (
    "nimbalyst-local/tracker/inbox-task-portfolio-cio-dynamic-capital-alloc.md"
)

#: Токен, которым разбор ОБЪЯВЛЯЕТ подстановку популяции. Присутствия дня
#: приказа в тексте НЕДОСТАТОЧНО: день упоминается и в цитате ТЗ.
SUBSTITUTION_TOKEN = "ПОПУЛЯЦИЯ ПРИКАЗА УТРАЧЕНА"

#: Токен вердикта о Risk Policy — последний вопрос владельца в §5.
VERDICT_TOKEN = "ВЕРДИКТ О RISK POLICY"

#: Форма записи гейта: `<протокол>: Chain concentration on <сеть> after trade
#: X% exceeds single-chain limit Y%`. Разбор по ФОРМЕ, а не по подстроке:
#: подстрока «single-chain limit» нашлась бы и в предупреждении.
_VIOLATION_RX = re.compile(
    r"^(?P<proto>[A-Za-z0-9_]+):\s*Chain concentration on (?P<chain>[A-Za-z0-9_]+) "
    r"after trade (?P<after>[0-9.]+)% exceeds single-chain limit "
    r"(?P<limit>[0-9.]+)%$"
)

#: Притязание приказа: день отчёта владельца и число блокировок в нём.
_CLAIM_DAY_RX = re.compile(
    r"SPA Daily Report\s*[—–-]\s*Day\s*(?P<label>\d+)\s*\((?P<day>\d{4}-\d{2}-\d{2})\)"
)
_CLAIM_COUNT_RX = re.compile(
    r"Risk gate:\s*(?P<count>\d+)\s*block event\(s\)\s*today"
)

#: Денег в журнале нет мельче цента; порог сравнения — половина цента, чтобы
#: округление писателя (`round(..., 2)`) не рождало фантомных ходов.
_MOVE_EPS = 0.005


class Unmeasured(RuntimeError):
    """Прибор не смог ИЗМЕРИТЬ. Отдельный исход, а не ноль и не успех (инв. #17)."""


def _default_repo_root() -> str:
    return str(Path(__file__).resolve().parents[2])


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


# ── Ось 1: ПРИТЯЗАНИЕ ПРИКАЗА ────────────────────────────────────────────────

def order_claim(card_text: str) -> dict:
    """День и число блокировок — из СЛОВ ВЛАДЕЛЬЦА, а не из литерала прибора.

    Оба числа стоя́т в его собственном отчёте, вклеенном в карточку приказа.
    Нет хотя бы одного ⇒ `unmeasured` с названной причиной: притязание,
    которое прибор додумал, есть ответ о прозе автора.
    """
    day = _CLAIM_DAY_RX.search(card_text or "")
    count = _CLAIM_COUNT_RX.search(card_text or "")
    if not day:
        return {"axis": "притязание приказа", "state": "unmeasured",
                "reason": ("в карточке приказа нет строки «SPA Daily Report — "
                           "Day N (ГГГГ-ММ-ДД)» — день приказа взять неоткуда")}
    if not count:
        return {"axis": "притязание приказа", "state": "unmeasured",
                "reason": ("в карточке приказа нет строки «Risk gate: N block "
                           "event(s) today» — число блокировок взять неоткуда")}
    return {"axis": "притязание приказа", "state": "measured",
            "day": day.group("day"), "day_label": f"Day {day.group('label')}",
            "count": int(count.group("count"))}


# ── Ось 2: ПОПУЛЯЦИЯ ─────────────────────────────────────────────────────────

def population(artifact: object, claim: dict) -> dict:
    """Что журнал несёт СЕГОДНЯ и есть ли в нём день приказа.

    Три исхода оси различимы: день приказа ЕСТЬ (его события и есть предмет) ·
    день приказа УТРАЧЕН (кольцевой буфер перелился; причина названа числами) ·
    НЕ ИЗМЕРЕНО (журнал не список либо не прочитан).
    """
    if not isinstance(artifact, list):
        return {"axis": "популяция", "state": "unmeasured",
                "reason": (f"журнал блокировок не список, а "
                           f"{type(artifact).__name__} — популяцию взять неоткуда")}
    events = [e for e in artifact if isinstance(e, dict) and e.get("ts")]
    dropped = len(artifact) - len(events)
    dates = sorted({str(e.get("date") or "")[:10] for e in events} - {""})
    out = {"axis": "популяция", "events": len(events), "dropped": dropped,
           "dates": dates, "earliest": dates[0] if dates else None,
           "latest": dates[-1] if dates else None}
    if not events:
        out.update(state="unmeasured",
                   reason="в журнале блокировок нет ни одной записи с отметкой времени")
        return out
    if claim.get("state") != "measured":
        out.update(state="unmeasured",
                   reason="притязание приказа не прочитано — сверять популяцию не с чем")
        return out
    day = claim["day"]
    on_day = [e for e in events if str(e.get("date") or "")[:10] == day]
    out["order_day"] = day
    out["order_day_events"] = len(on_day)
    if on_day:
        out.update(state="order_day_present",
                   reason=(f"день приказа {day} в журнале ЕСТЬ: событий "
                           f"{len(on_day)}, приказ называл {claim['count']}"))
        return out
    out.update(state="order_day_lost",
               reason=(f"дня приказа {day} в журнале НЕТ: самая ранняя "
                       f"выжившая запись {out['earliest']}, кольцевой буфер "
                       f"{ARTIFACT_REL} держит последние {len(events)} событий "
                       f"(писатель risk_gate._record_policy_block) — девять "
                       f"блокировок {claim['day_label']} разобрать НЕЧЕМ"))
    return out


# ── Ось 3: ДЕВЯТЬ ПОЛЕЙ ВЛАДЕЛЬЦА НА КАЖДОМ СОБЫТИИ ─────────────────────────

def _apy_on(series: dict, protocol: str, day: str):
    """Живая ставка протокола в этот день. Нет наблюдения ⇒ ``None``.

    Пропуски в серии НЕ интерполируются — так объявил сам артефакт («gaps =
    feed was down that day (never interpolated)»), и подставить соседний день
    значило бы выдать вычисленное за наблюдённое (инв. #17).
    """
    for row in (series or {}).get(protocol) or ():
        if isinstance(row, (list, tuple)) and len(row) >= 2 and str(row[0]) == day:
            try:
                return float(row[1])
            except (TypeError, ValueError):
                return None
    return None


def event_breakdown(event: dict, series: dict, canon: dict) -> dict:
    """Девять полей владельца у ОДНОГО события, каждое со своим исходом.

    Канон передаётся ОСЬЮ, а не числом: у «канон не прочитан» и «канон равен
    90 %» разные последствия для поля «whether block was correct», и схлопнуть
    их в `None` значило бы объявить блокировку верной, ничего не сверив.
    """
    day = str(event.get("date") or "")[:10]
    target = {k: float(v) for k, v in (event.get("blocked_target_usd") or {}).items()
              if isinstance(v, (int, float))}
    held = {k: float(v) for k, v in (event.get("held_positions_usd") or {}).items()
            if isinstance(v, (int, float))}
    delta = {p: round(target.get(p, 0.0) - held.get(p, 0.0), 2)
             for p in set(target) | set(held)}
    source = sorted(p for p, v in delta.items() if v < -_MOVE_EPS)
    destination = sorted(p for p, v in delta.items() if v > _MOVE_EPS)
    amount = round(sum(v for v in delta.values() if v > _MOVE_EPS), 2)

    fields: dict = {}

    def put(name, state, value=None, reason=None):
        fields[name] = {"state": state, "value": value, "reason": reason}

    put("timestamp", "recorded", event.get("ts"))

    if source or destination:
        put("proposed action", "derived",
            {"decrease": source, "increase": destination},
            "вывод: знак (blocked_target_usd − held_positions_usd) по протоколу")
        put("source", "derived", source, "протоколы с отрицательной дельтой")
        put("destination", "derived", destination, "протоколы с положительной дельтой")
        put("amount", "derived", amount, "сумма положительных дельт, USD")
    else:
        why = ("предложение гейта совпало с held — ход в записи не выражен "
               "(blocked_target_usd и held_positions_usd равны по каждому протоколу)")
        for name in ("proposed action", "source", "destination", "amount"):
            put(name, "unobservable", None, why)

    violations = [v for v in (event.get("violations") or []) if isinstance(v, str)]
    parsed = [m for m in (_VIOLATION_RX.match(v) for v in violations) if m]
    if not violations:
        put("rule that blocked", "unobservable", None,
            "у записи нет ни одного нарушения — правило взять неоткуда")
        put("reason", "unobservable", None, "у записи нет ни одного нарушения")
        put("whether block was correct", "unobservable", None,
            "нечего проверять: нарушения в записи нет")
    else:
        put("reason", "recorded", violations)
        if parsed:
            put("rule that blocked", "derived",
                sorted({"single-chain concentration limit" for _ in parsed}),
                "вывод: разбор формы нарушения, а не поиск подстроки")
            if (canon or {}).get("state") != "measured":
                put("whether block was correct", "unobservable", None,
                    f"канон предела не прочитан: {(canon or {}).get('reason')} "
                    f"— сверять правоту блокировки не с чем")
            else:
                put("whether block was correct", "derived",
                    _correctness(parsed, canon["value"]),
                    "сверка: названный предел против канона + собственные числа "
                    "записи")
        else:
            put("rule that blocked", "unobservable", None,
                (f"ни одно из {len(violations)} нарушений не разобрано "
                 f"объявленной формой — правило названо текстом, но не разобрано"))
            put("whether block was correct", "unobservable", None,
                "правило не разобрано — сверять с каноном нечего")

    econ = _economic_consequence(source, destination, delta, series, day)
    put("economic consequence", econ.pop("state"), econ.pop("value", None),
        econ.pop("reason", None))

    return {"ts": event.get("ts"), "date": day, "fields": fields,
            "capital_usd": event.get("capital_usd"),
            "policy_version": event.get("policy_version")}


def _correctness(parsed, canon_limit_pct) -> dict:
    """Правоту блокировки судит ЗАПИСЬ, и у приговора ТРИ исхода.

    `confirmed` — названный предел равен канону И «после хода» СТРОГО больше
    него · `not_confirmed_by_record` — равно пределу в печатной точности
    (гейт сравнивает строго, значит запас ниже разрешения печати: запись своей
    правоты не доказывает, но и не опровергает) · `refuted` — «после хода»
    меньше предела либо названный предел каноном не подтверждён.
    """
    rows = []
    for m in parsed:
        after = float(m.group("after"))
        limit = float(m.group("limit"))
        canon_ok = abs(limit - float(canon_limit_pct)) < 1e-9
        if not canon_ok:
            state = "refuted"
            why = (f"названный предел {limit}% не равен каноническому "
                   f"{canon_limit_pct}% — блокировка сослалась на границу, "
                   f"которой в политике нет")
        elif after > limit:
            state = "confirmed"
            why = f"{after}% строго больше предела {limit}%"
        elif after == limit:
            state = "not_confirmed_by_record"
            why = (f"{after}% РАВНО пределу {limit}% в печатной точности записи "
                   f"(0.1 пп), а код гейта сравнивает СТРОГО — запас лежит ниже "
                   f"разрешения печати, запись своей правоты не доказывает")
        else:
            state = "refuted"
            why = f"{after}% МЕНЬШЕ предела {limit}% — запись опровергает себя"
        rows.append({"protocol": m.group("proto"), "chain": m.group("chain"),
                     "after_pct": after, "limit_pct": limit,
                     "state": state, "reason": why})
    worst = ("refuted" if any(r["state"] == "refuted" for r in rows)
             else "not_confirmed_by_record"
             if any(r["state"] == "not_confirmed_by_record" for r in rows)
             else "confirmed")
    return {"verdict": worst, "rows": rows}


def _economic_consequence(source, destination, delta, series, day) -> dict:
    """Цена блокировки: сколько годовой доходности ход не принёс.

    Наблюдение ставок берётся у `apy_series_daily.json` ЗА ТОТ ЖЕ ДЕНЬ. Нет
    ставки хотя бы у одного участника ⇒ поле `unobservable` с ИМЕНАМИ
    непронаблюдённых: подставить соседний день значило бы выдать интерполяцию
    за наблюдение (артефакт сам запрещает это в своей же пометке).
    """
    if not (source and destination):
        return {"state": "unobservable", "reason": (
            "ход в записи не выражен — считать упущенную доходность не от чего")}
    missing = [p for p in sorted(set(source) | set(destination))
               if _apy_on(series, p, day) is None]
    if missing:
        return {"state": "unobservable", "reason": (
            f"живой ставки за {day} нет у участников {missing} — упущенная "
            f"доходность НЕ НАБЛЮДАЕМА (пропуски серии не интерполируются)")}
    out_usd = sum(-v for p, v in delta.items() if v < -_MOVE_EPS)
    in_usd = sum(v for p, v in delta.items() if v > _MOVE_EPS)
    if out_usd <= 0 or in_usd <= 0:
        return {"state": "unobservable", "reason": (
            "одна из сторон хода нулевая — ставку взвесить нечем")}
    src_apy = sum(-delta[p] * _apy_on(series, p, day)
                  for p in source) / out_usd
    dst_apy = sum(delta[p] * _apy_on(series, p, day)
                  for p in destination) / in_usd
    moved = min(out_usd, in_usd)
    return {"state": "derived",
            "value": {"source_apy_pct": round(src_apy, 4),
                      "destination_apy_pct": round(dst_apy, 4),
                      "spread_pp": round(dst_apy - src_apy, 4),
                      "moved_usd": round(moved, 2),
                      "foregone_usd_per_year": round(
                          moved * (dst_apy - src_apy) / 100.0, 2)},
            "reason": ("вывод: взвешенные по сумме живые ставки сторон за тот же "
                       "день × перемещаемая сумма")}


def field_axis(rows: list) -> dict:
    """Девять полей владельца, сведённые по исходам НА ВСЕЙ популяции."""
    per_field = {}
    for name in OWNER_FIELDS:
        counts = {"recorded": 0, "derived": 0, "unobservable": 0}
        reasons = {}
        for row in rows:
            cell = row["fields"].get(name) or {}
            state = cell.get("state")
            if state in counts:
                counts[state] += 1
            if state == "unobservable" and cell.get("reason"):
                reasons[cell["reason"]] = reasons.get(cell["reason"], 0) + 1
        per_field[name] = {"counts": counts,
                           "unobservable_reasons": reasons}
    produced_everywhere = [n for n in OWNER_FIELDS
                           if per_field[n]["counts"]["unobservable"] == 0]
    never_produced = [n for n in OWNER_FIELDS
                      if per_field[n]["counts"]["recorded"] == 0
                      and per_field[n]["counts"]["derived"] == 0]
    partial = [n for n in OWNER_FIELDS
               if n not in produced_everywhere and n not in never_produced]
    state = "measured" if rows else "unmeasured"
    return {"axis": "поля владельца", "state": state,
            "reason": None if rows else "популяции нет — поля мерить не на чем",
            "fields": per_field, "produced_everywhere": produced_everywhere,
            "partial": partial, "never_produced": never_produced,
            "events": len(rows)}


# ── Ось 5: ВЕРДИКТ ВЛАДЕЛЬЦА ─────────────────────────────────────────────────

def owner_verdict_axis(rows: list) -> dict:
    """Блокировались ли ходы, УЛУЧШАВШИЕ доходность — последний вопрос §5.

    «Потенциально разумная перекладка» определена ОДНИМ наблюдаемым признаком:
    взвешенная ставка стороны-получателя выше ставки стороны-источника. Это
    НЕ полный ответ о разумности (цена хода, устойчивость ставки, риск — другие
    вопросы и другие §), и прибор говорит это вслух, вместо того чтобы выдать
    один признак за приговор.
    """
    if not rows:
        return {"axis": "вердикт о Risk Policy", "state": "unmeasured",
                "reason": "популяции нет — вердикт выносить не о чем"}
    judged = improving = harmful = flat = 0
    foregone = 0.0
    distinct = set()
    distinct_improving = set()
    for row in rows:
        cell = row["fields"].get("economic consequence") or {}
        move = (tuple(row["fields"]["source"].get("value") or ()),
                tuple(row["fields"]["destination"].get("value") or ()),
                row["fields"]["amount"].get("value"))
        distinct.add(move)
        if cell.get("state") != "derived":
            continue
        judged += 1
        spread = (cell.get("value") or {}).get("spread_pp") or 0.0
        if spread > 0:
            improving += 1
            distinct_improving.add(move)
            foregone += (cell["value"] or {}).get("foregone_usd_per_year") or 0.0
        elif spread < 0:
            harmful += 1
        else:
            flat += 1
    return {"axis": "вердикт о Risk Policy", "state": "measured",
            "events": len(rows), "judged": judged,
            "unjudged": len(rows) - judged,
            "yield_improving_blocked": improving,
            "yield_harmful_blocked": harmful, "flat": flat,
            "distinct_moves": len(distinct),
            "distinct_improving_moves": len(distinct_improving),
            "foregone_usd_per_year_sum_over_events": round(foregone, 2),
            "reason": (f"из {len(rows)} блокировок цена хода наблюдаема у "
                       f"{judged}; из них ход улучшал доходность у {improving}, "
                       f"ухудшал у {harmful}, не менял у {flat}; РАЗЛИЧНЫХ "
                       f"ходов {len(distinct)} (улучшавших "
                       f"{len(distinct_improving)})"),
            "not_answered": ("признак один — знак разницы ставок; цена хода, "
                             "устойчивость ставки и риск этим признаком НЕ "
                             "судятся (§17, §19, §22 — другие вопросы). И сумма "
                             "упущенного взята ПО СОБЫТИЯМ: один и тот же ход "
                             "предлагается каждый цикл заново, поэтому сумма "
                             "есть верхняя граница по событиям, а ценой для "
                             "портфеля НЕ является")}


# ── Ось 4: РАЗБОР ───────────────────────────────────────────────────────────

def deliverable_axis(root: Path, rows: list, population_axis: dict) -> dict:
    """Существует ли разбор, и называет ли он КАЖДОЕ событие и КАЖДОЕ поле.

    Судится ПРИСУТСТВИЕ и ПОЛНОТА, а не правдивость клеток (см. шапку модуля).
    Отдельным условием — объявлена ли подстановка популяции: документ, молча
    разобравший ДРУГУЮ популяцию, выдаёт её за популяцию приказа.
    """
    path = root / DELIVERABLE_REL
    if not path.exists():
        return {"axis": "разбор", "state": "absent", "path": str(path),
                "reason": (f"документа разбора нет: {DELIVERABLE_REL} — девять "
                           f"полей владельца ни по одной блокировке не показаны")}
    try:
        text = _read_text(path)
    except OSError as exc:
        return {"axis": "разбор", "state": "unmeasured", "path": str(path),
                "reason": f"документ разбора не прочитан: {exc}"}

    missing_events = [r["ts"] for r in rows if str(r["ts"]) not in text]
    missing_fields = [f for f in OWNER_FIELDS if f not in text]
    declares_substitution = SUBSTITUTION_TOKEN in text
    carries_verdict = VERDICT_TOKEN in text
    lost = population_axis.get("state") == "order_day_lost"

    gaps = []
    if missing_events:
        gaps.append(f"не названо событий: {len(missing_events)} из {len(rows)}")
    if missing_fields:
        gaps.append(f"не названо полей владельца: {missing_fields}")
    if lost and not declares_substitution:
        gaps.append(f"утрата дня приказа НЕ ОБЪЯВЛЕНА (токен {SUBSTITUTION_TOKEN!r} "
                    f"не найден) — разбор выдаёт выжившую популяцию за популяцию приказа")
    if not carries_verdict:
        gaps.append(f"вердикта о Risk Policy нет (токен {VERDICT_TOKEN!r} не найден)")

    return {"axis": "разбор", "path": str(path),
            "state": "complete" if not gaps else "incomplete",
            "missing_events": missing_events[:20],
            "missing_events_total": len(missing_events),
            "missing_fields": missing_fields,
            "declares_substitution": declares_substitution,
            "carries_verdict": carries_verdict,
            "reason": "; ".join(gaps) if gaps else (
                f"разбор называет все {len(rows)} событий и все "
                f"{len(OWNER_FIELDS)} полей владельца, подстановка объявлена, "
                f"вердикт о Risk Policy на месте")}


# ── Канон предела, свой читатель ─────────────────────────────────────────────

#: Граница, которой судится правота блокировки, и её адрес в исходнике канона.
CANON_BOUNDARY = "max_single_chain_allocation"
POLICY_REL = "spa_core/risk/policy.py"


def canon_single_chain_limit_pct(root: Path) -> dict:
    """Канонический потолок одной сети НАЗВАННОГО дерева, в процентах.

    Читается из ИСХОДНИКА `spa_core/risk/policy.py` этого дерева, а НЕ ввозом
    `from spa_core.risk.policy import RiskConfig`: ввоз по имени отдаёт тот
    модуль, который уже лежит в `sys.modules`, то есть мерил бы ЧУЖОЕ дерево —
    ровно класс ADR-1127. На сцене с подменённым каноном такой прибор ответил бы
    про канон процесса и был бы зелен по построению.

    Читатель — ЕДИНСТВЕННАЯ дверь `risk_policy_compatibility_census
    .boundaries_from_source` (ADR-1138). Своя копия разбора здесь означала бы
    две редакции одного правила (ADR-220), и расхождение между ними читалось бы
    как расхождение записи с каноном.

    Нет файла · не разбирается · границы в нём нет ⇒ ТРЕТИЙ ИСХОД с названной
    причиной: правоту блокировки тогда сверять не с чем, и это не «верна».
    """
    path = Path(root) / POLICY_REL
    try:
        text = _read_text(path)
    except OSError as exc:
        return {"state": "unmeasured", "value": None,
                "reason": (f"исходник канона не прочитан: {path}: {exc} — правоту "
                           f"блокировки сверять не с чем")}
    try:
        from spa_core.analytics.risk_policy_compatibility_census import (  # noqa: PLC0415
            boundaries_from_source)
        found = boundaries_from_source(text, where=str(path))
    except BaseException as exc:  # noqa: BLE001 — разбор канона это отдельный исход
        return {"state": "unmeasured", "value": None,
                "reason": (f"исходник канона {path} не разобран: "
                           f"{type(exc).__name__}: {exc}")}
    if CANON_BOUNDARY not in found:
        return {"state": "unmeasured", "value": None,
                "reason": (f"в каноне {path} нет границы {CANON_BOUNDARY!r} "
                           f"(полей разобрано {len(found)}) — сверять нечем")}
    try:
        value = float(found[CANON_BOUNDARY]) * 100.0
    except (TypeError, ValueError):
        return {"state": "unmeasured", "value": None,
                "reason": (f"граница {CANON_BOUNDARY} в каноне {path} не число: "
                           f"{found[CANON_BOUNDARY]!r}")}
    return {"state": "measured", "value": round(value, 4),
            "reason": (f"канон {CANON_BOUNDARY} дерева {root} = {value}% "
                       f"(читатель ADR-1138, по AST исходника)")}


# ── Сборка ──────────────────────────────────────────────────────────────────

def census(repo_root: "str | None" = None, *,
           data_dir: "str | None" = None) -> dict:
    """Вердикт о критерии §50 по пяти осям. Три исхода различимы (инв. #17)."""
    root = Path(repo_root or _default_repo_root())
    if not root.is_dir():
        raise Unmeasured(
            f"НАЗВАННОЕ дерево не читается: {root} — молчаливый возврат к "
            f"своему ответил бы о ДРУГОМ дереве")
    ddir = Path(data_dir) if data_dir else root / "data"

    card = root / ORDER_CARD_REL
    if not card.exists():
        raise Unmeasured(
            f"карточки приказа нет в дереве замера: {card} — притязание "
            f"владельца (день и число блокировок) взять неоткуда")
    claim = order_claim(_read_text(card))

    artifact_path = ddir / ARTIFACT_REL
    try:
        artifact = json.loads(_read_text(artifact_path))
    except FileNotFoundError:
        raise Unmeasured(
            f"журнала блокировок нет: {artifact_path} — предмета разбора нет, "
            f"и это НЕ «блокировок не было»") from None
    except (OSError, ValueError) as exc:
        raise Unmeasured(f"журнал блокировок не прочитан: {artifact_path}: "
                         f"{exc}") from None

    series_path = ddir / APY_SERIES_REL
    try:
        series = (json.loads(_read_text(series_path)) or {}).get("series") or {}
        series_state = "measured"
    except (OSError, ValueError) as exc:
        series, series_state = {}, f"unmeasured: {exc}"

    pop = population(artifact, claim)
    canon = canon_single_chain_limit_pct(root)
    events = [e for e in artifact if isinstance(e, dict) and e.get("ts")] \
        if isinstance(artifact, list) else []
    rows = [event_breakdown(e, series, canon) for e in events]

    axes = [claim, pop, field_axis(rows), deliverable_axis(root, rows, pop),
            owner_verdict_axis(rows)]

    unmeasured = [a["axis"] for a in axes if a["state"] == "unmeasured"]
    deliverable = axes[3]
    if unmeasured:
        verdict = "unmeasured"
    elif deliverable["state"] == "complete":
        verdict = "broken_down"
    else:
        verdict = "not_broken_down"

    return {"repo_root": str(root), "data_dir": str(ddir),
            "criterion": OWNER_CRITERION,
            "owner_sections": list(OWNER_SECTIONS),
            "owner_fields": list(OWNER_FIELDS),
            "apy_series": series_state, "canon": canon,
            "verdict": verdict, "axes": axes, "unmeasured": unmeasured,
            "rows": rows}


def verdict_code(report: dict) -> int:
    """Код вердикта ОТЧЁТА. Дверь заведена здесь, а не в ``main()``, намеренно.

    Живи шкала внутри ``main()`` — она была бы достижима только подпроцессом, и
    проба приёмки обязана была бы либо разбирать печатный вывод (он отвечает
    одинаково и на верный замер, и на сломанный прибор — ADR-333), либо завести
    ВТОРУЮ копию шкалы (ADR-220).

    0 — разобрано · 1 — НЕ разобрано · 2 — НЕ ИЗМЕРЕНО (включая незнакомый
    вердикт: молчать о нём нельзя).
    """
    verdict = (report or {}).get("verdict")
    if verdict == "broken_down":
        return 0
    if verdict == "not_broken_down":
        return 1
    return 2


# ── Разбор как ДОКУМЕНТ ─────────────────────────────────────────────────────

def _cap(text) -> str:
    """Первая буква заглавная. Причина оси склеивается во ФРАЗУ документа."""
    text = str(text or "")
    return text[:1].upper() + text[1:]


def _cell_text(cell: dict) -> str:
    state = cell.get("state")
    value = cell.get("value")
    if state == "unobservable":
        return f"НЕ НАБЛЮДАЕМО — {cell.get('reason')}"
    if isinstance(value, dict) and "verdict" in value:
        rows = "; ".join(f"{r['protocol']}@{r['chain']} {r['after_pct']}% vs "
                         f"{r['limit_pct']}% → {r['state']}"
                         for r in value.get("rows") or ())
        return f"{value['verdict']} ({rows})"
    if isinstance(value, dict):
        return "; ".join(f"{k}={v}" for k, v in value.items())
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) or "—"
    return str(value)


def emit(report: dict) -> str:
    """Текст разбора. Документ ГЕНЕРИРУЕТСЯ, а не набирается руками.

    Девятьсот клеток, набранных руками, были бы прозой о журнале, а не его
    разбором: каждая цифра здесь приходит из записи или из НАЗВАННОГО вывода.
    """
    pop = report["axes"][1]
    fields_axis = report["axes"][2]
    verdict_axis = report["axes"][4]
    claim = report["axes"][0]
    lines = [
        "# PORTFOLIO_CIO_RISK_BLOCK_BREAKDOWN — разбор блокировок RiskPolicy "
        "по девяти полям владельца",
        "",
        "> **СГЕНЕРИРОВАН ЗАМЕРОМ, руками не набран.** Источник — "
        f"`data/{ARTIFACT_REL}` и `data/{APY_SERIES_REL}`; генератор — "
        "`python3 -m spa_core.analytics.risk_block_breakdown_census --emit`.",
        "> Правь генератор, а не этот файл: девятьсот клеток, набранных руками, "
        "были бы прозой о журнале, а не его разбором.",
        "",
        f"Критерий §50 приказа «Portfolio CIO»: **«{report['criterion']}»**. "
        "Девять полей на каждую блокировку названы владельцем в §5 ТЗ "
        "(подраздел «Risk blocks»).",
        "",
        f"## {SUBSTITUTION_TOKEN}",
        "",
    ]
    if claim.get("state") == "measured":
        lines += [
            f"Владелец назвал предметом **{claim['count']} блокировок** за "
            f"**{claim['day_label']} ({claim['day']})** — числа прочитаны из его "
            f"же отчёта в карточке приказа, а не набраны здесь.",
        ]
    if pop.get("state") == "order_day_lost":
        lines += [
            "",
            f"**Этого дня в журнале НЕТ.** {_cap(pop['reason'])}",
            "",
            "Поэтому разбор ниже сделан по **выжившей** популяции, и это ДРУГАЯ "
            "популяция: сто событий за тринадцать дней против девяти за один. "
            "Подстановка объявлена здесь нарочно — документ, молча разобравший "
            "другую популяцию, выдавал бы её за популяцию приказа.",
        ]
    elif pop.get("state") == "order_day_present":
        lines += ["", f"День приказа в журнале есть: {pop['reason']}"]
    lines += [
        "",
        f"Выжившая популяция: **{pop.get('events')}** событий, "
        f"{pop.get('earliest')} … {pop.get('latest')} "
        f"({len(pop.get('dates') or [])} дней).",
        "",
        f"Источник этого замера НАЗВАН: `{report['data_dir']}` — разбор "
        f"читается вместе со своим каталогом данных, иначе «сто событий» было бы "
        f"утверждением ни об одном из существующих деревьев.",
        "",
        "## Девять полей владельца — что журнал несёт",
        "",
        "| поле владельца | записано | выведено | НЕ НАБЛЮДАЕМО |",
        "|---|---:|---:|---:|",
    ]
    for name in report["owner_fields"]:
        c = fields_axis["fields"][name]["counts"]
        lines.append(f"| {name} | {c['recorded']} | {c['derived']} | "
                     f"{c['unobservable']} |")
    lines += [
        "",
        f"Поля, производимые у КАЖДОГО события: "
        f"{', '.join(fields_axis['produced_everywhere']) or '—'}.",
        f"Поля, не производимые НИ У ОДНОГО: "
        f"{', '.join(fields_axis['never_produced']) or '—'}.",
        "",
        f"## {VERDICT_TOKEN}",
        "",
        f"Последний вопрос §5 — «блокирует ли Risk Policy потенциально разумные "
        f"portfolio reallocations». {_cap(verdict_axis.get('reason'))}.",
        "",
        f"Упущенная годовая доходность, сумма ПО СОБЫТИЯМ: "
        f"**${verdict_axis.get('foregone_usd_per_year_sum_over_events')}** в год "
        f"при {verdict_axis.get('distinct_moves')} различных ходах "
        f"({verdict_axis.get('distinct_improving_moves')} улучшавших).",
        "",
        f"Чего этот вердикт НЕ отвечает: {verdict_axis.get('not_answered')}.",
        "",
        "## Разбор по событиям",
        "",
    ]
    for row in report["rows"]:
        lines.append(f"### {row['ts']}")
        lines.append("")
        lines.append("| поле | значение |")
        lines.append("|---|---|")
        for name in report["owner_fields"]:
            lines.append(f"| {name} | {_cell_text(row['fields'][name])} |")
        lines.append("")
    return "\n".join(lines) + "\n"


_MARK = {"measured": "✅", "order_day_present": "✅", "complete": "✅",
         "order_day_lost": "🚨", "incomplete": "🚨", "absent": "🚨",
         "unmeasured": "⚠️ "}


def render(report: dict) -> str:
    """Человеческий отчёт. Дерево, каталог данных и исходы осей ПЕЧАТАЮТСЯ."""
    lines = [f"разбор блокировок RiskPolicy по девяти полям владельца "
             f"(дерево {report['repo_root']}, данные {report['data_dir']})",
             f"  критерий §50: «{report['criterion']}»",
             f"  канон предела: {report['canon']['reason']}",
             f"  серия ставок: {report['apy_series']}"]
    for axis in report["axes"]:
        lines.append(f"  {_MARK.get(axis['state'], '  ')} {axis['axis']}: "
                     f"{axis['state']}")
        if axis.get("reason"):
            lines.append(f"       {axis['reason']}")
    fields_axis = report["axes"][2]
    if fields_axis["state"] == "measured":
        for name in report["owner_fields"]:
            c = fields_axis["fields"][name]["counts"]
            lines.append(f"       {name}: записано {c['recorded']} · выведено "
                         f"{c['derived']} · НЕ НАБЛЮДАЕМО {c['unobservable']}")
    lines.append(f"ИТОГ: {report['verdict']}"
                 + (f" · НЕ ИЗМЕРЕНО: {', '.join(report['unmeasured'])}"
                    if report["unmeasured"] else ""))
    lines.append("ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, ни стоп-кран, "
                 "ни аллокатор, ни живой трек, ни landing/ им не трогаются")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ and __doc__.split("\n")[0])
    parser.add_argument("--repo-root", default=None,
                        help="дерево замера; умолчание ПЕЧАТАЕТСЯ")
    parser.add_argument("--data-dir", default=None,
                        help="каталог данных; из worktree живого data/ нет "
                             "по построению")
    parser.add_argument("--emit", action="store_true",
                        help=f"записать разбор в {DELIVERABLE_REL}")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = args.repo_root
    if root is None:
        root = _default_repo_root()
        print(f"[дерево НЕ НАЗВАНО] умолчание: {root}", file=sys.stderr)

    try:
        report = census(root, data_dir=args.data_dir)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2

    if args.emit:
        out = Path(root) / DELIVERABLE_REL
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(emit(report), encoding="utf-8")
        tmp.replace(out)
        print(f"разбор записан → {out}", file=sys.stderr)
        report = census(root, data_dir=args.data_dir)

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str)
          if args.json else render(report))
    # Шкала ОДНА и живёт в `verdict_code`: своя копия здесь означала бы, что
    # печатный вывод и код возврата могут разойтись молча.
    return verdict_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
