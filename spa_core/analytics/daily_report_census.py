"""daily_report_census.py — §34 ТЗ «Portfolio CIO»: «Daily Report».

Вопрос владельца, поставленный дословно
=======================================
ТЗ «Portfolio CIO», §34::

    Daily Report
    Обновить SPA Daily Report.
    Сохранить существующие полезные части, но добавить CIO section.
    Пример:
    🧠 Portfolio CIO
    Current expected net APY · Optimal policy-compliant APY · Yield gap · Target allocation
    (…: %, Cash: %) · Decision: REBALANCE · Recommended (Move $X, A → B) ·
    Expected incremental return (7d · 30d · 90d) · Switching cost · Break-even ·
    Expected persistence · Risk (before · after) · Confidence
    Если ничего делать не надо: Decision: KEEP · Reason: …

Пунктов CIO-секции **ТРИНАДЦАТЬ**; у одного («Expected incremental return») три горизонта;
у «Decision» словарь владельца — REBALANCE / KEEP; существующие части отчёта владелец велел
СОХРАНИТЬ. Прибор сверяет перечень, горизонты, словарь и обе границы раздела с карточкой.

Предмет — «у КАЖДОГО пункта CIO-секции есть ПРОИЗВОДИТЕЛЬ (поле носителя с третьим исходом),
ЧИТАТЕЛЬ-ВЛАДЕЛЕЦ (пункт ДОХОДИТ до отчёта, который владелец получает каждое утро) и
третий исход», а не «есть ли дайджест». Разница существенна, и ради неё у пункта три оси:

* **производитель** — ``produced`` (поле записи решения несёт значение) ·
  ``components_only`` (слагаемые лежат в записи, число владельца не складывает никто) ·
  ``absent`` (ни поля, ни слагаемых — ближайший носитель назван) · ``unmeasured``;
* **читатель-владелец** — доходит ли ЗНАЧЕНИЕ (не подстрока имени) до утреннего отчёта
  (``spa_core.telegram.reports.daily.build_digest_messages`` — ЕДИНСТВЕННЫЙ отправитель
  владельцу, агент ``com.spa.digest_daily``) и, отдельно, до слоя дашборда
  (``cio_brief.brief_from_history`` → ``/api/live/books/brief``, ADR-488/808);
* **третий исход** — отличает ли носитель «не измерено» от «ноль» (``None``/отсутствие
  ключа наблюдены в ленте, инв. #17).

🪤 ЛОВУШКА, ради которой ось читателя меряется НАСТОЯЩИМ сборщиком отчёта
========================================================================
ADR-488 нашёл, что журнал нёс все три числа, слой отображения оставлял одно; ADR-808 — что
объяснение доходит до дашборда, но не до отчёта. Ответить «поля есть в записи, значит
владелец видит» значило бы повторить обе ошибки. Поэтому отчёт СОБИРАЕТСЯ настоящим
сборщиком на том же каталоге данных (``drain=False`` — очередь событий не очищается,
ни один файл не пишется) и в его тексте ищется РЕНДЕР значения с ≥3 значащими цифрами
(«4,01» / «4.01» / «55,000»), а не слово «Yield gap». Сборщик — ВХОД (``reader=``), по
умолчанию живой; сцена батареи подаёт своего читателя для контроля в обе стороны.

🪤 ВТОРАЯ ЛОВУШКА, И ОНА У САМОЙ ДВЕРИ (ADR-1159, цикл #1306)
=============================================================
Порог «≥3 значащих цифры» первой оси необходим ровно потому, что она ищет ПОДСТРОКУ по
всему тексту: «36» или «0» совпали бы с чем угодно. Но у двух пунктов §34 рендера с такой
точностью нет ВОВСЕ — ``Switching cost`` = 36,00 $ и ``Yield gap`` = 0,008 пп, — и мера
отвечала «НЕ ИЗМЕРЕНО» о числах, которые владелец читает каждое утро («• Switching cost:
36,00 $»). Это свойство ДВЕРИ, а не производителя, и понижать порог запрещено (инв. #16).
Поэтому у оси читателя ДВЕ половины: точный рендер по всему тексту (прежняя, не тронутая
ни байтом) и ПРИВЯЗКА к ярлыку пункта со сверкой РАВЕНСТВА на напечатанной точности
(``anchored_reach``). Равенство — утверждение, а не совпадение, поэтому второго порога
нет и не вводится. Привязка спрашивается ТОЛЬКО там, где точная ось отвечала «не
измерено»; поставь её первой — и правка стала бы сдвигом ворот.

Что прибор НЕ делает
====================
Только ЧИТАЕТ (``applied=False``): отчёт не отправляет, запись, дайджест, очередь событий и
витрину не правит ни байтом, пункты CIO не ВЫЧИСЛЯЕТ (это дало бы третье место для чисел,
`.claude/rules/site-numbers.md`). Карточку владельцу не заводит: CIO-секция отчёта —
advisory-слой, работа агента. Контрапункты ВВЕЗЕНЫ, не перемерены: нижняя граница цели
(ADR-859/979), восемь фактов объяснения (ADR-808), три числа дашборда (ADR-488), горизонты
контрфакта (ADR-977: из пяти считается один), словарь вердиктов §24.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as _html
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from spa_core.analytics import error_class_census as ecc
from spa_core.analytics import shadow_mode_census as smc
from spa_core.analytics.transaction_economics import UNMEASURED

REPO_ROOT = smc.REPO_ROOT
REPORT_REL = "data/daily_report_census.json"
CARD_REL = smc.CARD_REL
MANIFEST_REL = ecc.MANIFEST_REL

# ───────────────────────────── объявление владельца (константы) ───────────────

SECTION_HEAD = "34. Daily Report"
NEXT_SECTION_HEAD = "35. Paper APY cleanup"
OWNER_KEEP_WORDS = "Сохранить существующие полезные части"
OWNER_EXAMPLE_WORD = "Пример:"
OWNER_SECTION_TITLE = "🧠 Portfolio CIO"
OWNER_KEEP_BRANCH = "Если ничего делать не надо:"

#: Пункты CIO-секции в порядке примера владельца. Ярлык — дословно до двоеточия.
OWNER_ITEMS: Tuple[str, ...] = (
    "Current expected net APY",
    "Optimal policy-compliant APY",
    "Yield gap",
    "Target allocation",
    "Decision",
    "Recommended",
    "Expected incremental return",
    "Switching cost",
    "Break-even",
    "Expected persistence",
    "Risk",
    "Confidence",
    "Reason",
)
OWNER_ITEMS_DECLARED = 13
OWNER_HORIZONS: Tuple[str, ...] = ("7d", "30d", "90d")
OWNER_DECISION_WORDS: Tuple[str, ...] = ("REBALANCE", "KEEP")
#: Строка Cash в примере целевой раскладки — доля кэша есть пункт раскладки, не остаток.
OWNER_ALLOCATION_CASH_ROW = "Cash"

#: Заказ G967 п. 1 назвал предмет и границы (`sed -n '936,975p'`, вторая граница — §35),
#: чисел не называл — сдвиг не применим, и это печатается отдельно от «назвал верно».
ORDER_G967_NAMED: Dict[str, Any] = {"items": None, "horizons": None, "tail_read": True}

ITEM_KINDS: Tuple[str, ...] = ("produced", "components_only", "absent", UNMEASURED)
PRODUCED_KINDS: Tuple[str, ...] = ("produced",)

#: Носители.
RECORD_REL = smc.RECORD_REL                     # лента решений Conservative (отчёт — о ней)
TRACK_REL = smc.TRACK_REL
DIGEST_GUARD_REL = ".last_daily_digest"         # когда утренний отчёт отправлен в последний раз
ALERT_STATE_REL = "telegram_alert_state.json"   # PRODUCES отправителя (ADR-154/158)

#: Род ЧИСЛА (ADR-580 §C2): запись советника — ожидание в момент решения.
NUMBER_EXPECTATION = "ожидание T0 (из evidenced-ставок дня)"
NUMBER_MODEL = "оценка T0 (модель стоимости ADR-243)"
#: Род числа, которое ВЫВЕДЕНО из долей записи ADVISORY-модулем, а не лежит в ней полем.
#: Назван отдельно от ``NUMBER_EXPECTATION`` намеренно: «лежит в записи» и «посчитано из
#: записи» — разные утверждения о провенансе (ADR-580 §C2), и склеить их значило бы
#: выдать вывод модуля за наблюдение писателя ленты.
NUMBER_DERIVED = "выведено из долей записи решения (ADVISORY, ADR-1173)"
#: Род ОТВЕТА, который вовсе не число: слово из замкнутого словаря владельца,
#: собранное ADVISORY-модулем по ОБЪЯВЛЕННОЙ шкале. Назван отдельно от
#: ``NUMBER_DERIVED`` намеренно: «посчитано из записи» и «названо словом по правилу»
#: — разные утверждения о провенансе (ADR-580 §C2), и правило при этом АГЕНТСКОЕ,
#: а не владельца, что читатель обязан видеть прямо в роде ответа.
NUMBER_DERIVED_WORD = ("слово по АГЕНТСКОЙ шкале из поводов записи решения "
                       "(ADVISORY, ADR-1175)")
#: Род числа, выведенного ADVISORY-модулем не из долей ОДНОЙ записи, а из
#: ПОСЛЕДОВАТЕЛЬНОСТИ дней ленты. Назван отдельно от ``NUMBER_DERIVED`` намеренно:
#: «посчитано из сегодняшней записи» и «посчитано из наблюдённого прошлого» —
#: разные утверждения о провенансе (ADR-580 §C2), и у второго род `modelled`
#: объявляет САМ производитель, а не этот прибор.
NUMBER_DERIVED_SERIES = ("выведено из НАБЛЮДЁННОЙ ленты дней ADVISORY-модулем "
                         "(род числа `modelled`, ADR-1176)")

#: Сколько значащих цифр обязан нести рендер, чтобы совпадение в тексте отчёта считалось
#: ДОХОДИМОСТЬЮ значения, а не случайностью («4,0» совпадёт с чем угодно).
MIN_SIGNIFICANT_DIGITS = 3

#: Пункт → производитель. ``field`` — поле записи решения; ``brief_key`` — ключ слоя
#: дашборда (``cio_brief.brief_from_history``); ``components`` — слагаемые, когда числа
#: владельца никто не складывает; ``nearest`` — ближайший носитель у отсутствующего.
ITEM_SPEC: Dict[str, Dict[str, Any]] = {
    "Current expected net APY": {
        "field": "book_apy_pp", "brief_key": "current_apy_pp", "number_kind": NUMBER_EXPECTATION,
        "value_kind": "rate",
        "qualifier": ("слово владельца «net» носителем не подтверждено: запись не объявляет род "
                      "ставки (gross/net); book_apy_pp — ожидание из evidenced-ставок, стоимость "
                      "переключения у держимой книги равна нулю")},
    "Optimal policy-compliant APY": {
        "field": "target_apy_pp", "brief_key": "optimal_apy_pp", "number_kind": NUMBER_EXPECTATION,
        "value_kind": "rate",
        "qualifier": ("НИЖНЯЯ ГРАНИЦА объявленного оптимума — поиск перебирает подмножества "
                      "(ADR-859/979); унаследовано, здесь не перемеряется")},
    "Yield gap": {
        "field": "gain_pp", "brief_key": "yield_gap_pp", "number_kind": NUMBER_EXPECTATION,
        "value_kind": "rate",
        "qualifier": "нижняя граница разрыва — наследует род уменьшаемого (ADR-979)"},
    "Target allocation": {
        # ADR-1154: доли в % и строка «Cash» складывает ПИСАТЕЛЬ ленты
        # (`allocation_rationale.compose_target_allocation`). `components` остаются
        # РЯДОМ с `field`, и это не рудимент: строки, написанные ДО того писателя,
        # поля не несут вовсе, и объявить их `absent` значило бы сказать «числа
        # владельца никто не складывает» про состояние, где производитель уже есть,
        # а лента его ещё не видела (инв. #17 — третий исход отличим от обоих).
        # Слой дашборда (`where`) печатает ДЕРЖИМОЕ и ноги хода, не целевую раскладку.
        "field": "target_allocation",
        "components": ("target_positions", "capital_usd"), "brief_key": None,
        "number_kind": NUMBER_EXPECTATION, "value_kind": "allocation",
        "not_composed": ("в записи — доллары по протоколам; доли в % и строка "
                         f"«{OWNER_ALLOCATION_CASH_ROW}» (капитал − Σ позиций) "
                         "складывает писатель с ADR-1154, и ЭТА строка ленты "
                         "написана до него — поля в ней нет")},
    "Decision": {
        "field": "verdict", "brief_key": "verdict", "number_kind": "вердикт", "value_kind": "word",
        "vocabulary": OWNER_DECISION_WORDS},
    "Recommended": {
        "field": "legs", "brief_key": "where", "number_kind": NUMBER_EXPECTATION,
        "value_kind": "legs"},
    "Expected incremental return": {
        # ADR-1154: нетто-прирост по 7d/30d/90d складывает ПИСАТЕЛЬ ленты
        # (`allocation_rationale.compose_expected_incremental_return`) на ТОМ ЖЕ
        # знаменателе, что у `payback_days` гейта. `components` — см. выше.
        "field": "expected_incremental_return_usd",
        "components": ("gain_pp", "capital_usd", "cost_usd"), "brief_key": None,
        "number_kind": NUMBER_EXPECTATION, "value_kind": "allocation",
        "not_composed": ("долларовый прирост по горизонтам 7d/30d/90d складывает писатель "
                         "с ADR-1154, и ЭТА строка ленты написана до него — поля в ней нет; "
                         "контрфакт считается на одном горизонте из пяти (ADR-977)")},
    "Switching cost": {
        "field": "cost_usd", "brief_key": None, "number_kind": NUMBER_MODEL, "value_kind": "money"},
    "Break-even": {
        "field": "payback_days", "brief_key": None, "number_kind": NUMBER_EXPECTATION,
        "value_kind": "days"},
    # ADR-1176: носитель этого пункта — тоже ADVISORY-модуль, но его население НЕ
    # доли одной записи, а ПОСЛЕДОВАТЕЛЬНОСТЬ дней ленты: длительность есть свойство
    # ряда, и из сегодняшней строки её не вывести ни одним полем. Поэтому спецификация
    # объявляет ленту входом производителя (`derived_needs_history`) — прибор отдаёт
    # ему РОВНО те строки, которые прочёл сам, а не второй маршрут к файлу.
    # Значение — ОДНО число (дни), поэтому читается скалярным ключом, а не парами.
    "Expected persistence": {
        "derived": ("spa_core.analytics.advantage_persistence",
                    "expected_persistence_of_the_day"),
        "derived_needs_history": True,
        "derived_value_key": "days",
        "value_kind": "days", "number_kind": NUMBER_DERIVED_SERIES,
        "qualifier": ("НИЖНИЙ конец вилки (тот же ход остаётся выгодным) — завысив "
                      "устойчивость, мера склоняла бы к сделке; медиана только по "
                      "НЕЦЕНЗУРИРОВАННЫМ эпизодам, ингредиент владельца §10/§20 "
                      "«duration above threshold» (ADR-1176)"),
        "nearest": ("ни одно поле записи не несёт ожидаемую длительность преимущества; "
                    "ближайшее — apy_as_of (возраст ставок), но это свежесть входа, не "
                    "устойчивость выхода")},
    # ADR-1174: производитель этого пункта — НЕ поле записи решения, а ADVISORY-модуль,
    # складывающий «до/после» из долей, которые запись уже несёт (`current_positions`,
    # `target_positions`, `capital_usd`). Поле сюда дописать было НЕЛЬЗЯ: запись решения
    # пишет денежный путь (предмет №1 ADR-285), и прибор его не правит. Дверь ОДНА и та
    # же, что у писателя CIO-секции отчёта, — разойдись они, мера сверяла бы доходимость
    # со вторым написанием одного числа.
    "Risk": {
        "derived": ("spa_core.analytics.owner_risk_and_reaction", "risk_before_after"),
        "value_kind": "allocation", "number_kind": NUMBER_DERIVED,
        "qualifier": ("мера ОБЪЯВЛЕННЫХ осей риска, а не риска целиком: четыре стороны "
                      "риска ВНЕ замера названы производителем поимённо, и вердикт "
                      "монотонен — ошибается в сторону оклика (ADR-1173)")},
    # ADR-1175: носитель этого пункта — тоже ADVISORY-модуль, но его значение не
    # число, а СЛОВО из замкнутого словаря владельца (§34: «Confidence: HIGH»).
    # Поводы, из которых слово собрано, читаются из долей, которые запись решения
    # уже несёт; шкала объявлена ОДНИМ перечнем у производителя и названа АГЕНТСКОЙ —
    # своей шкалы владелец не называл.
    "Confidence": {
        "derived": ("spa_core.analytics.owner_confidence", "confidence_of_the_day"),
        "value_kind": "word", "number_kind": NUMBER_DERIVED_WORD,
        # Словарь берётся У ПРОИЗВОДИТЕЛЯ по ИМЕНИ атрибута, а не копируется сюда
        # списком: вторая копия замкнутого перечня расходится молча, а ввоз модуля
        # на уровне самого прибора убил бы его третий исход («производитель не
        # ввезён ⇒ НЕ ИЗМЕРЕНО») — прибор перестал бы импортироваться вместе с ним.
        "vocabulary_attr": "CONFIDENCE_WORDS",
        "qualifier": ("мера ОБЪЯВЛЕННЫХ поводов доверия, а не уверенности целиком: "
                      "стороны ВНЕ замера названы производителем поимённо, шкала "
                      "АГЕНТСКАЯ (владелец вправе заменить), и правило монотонно — "
                      "ошибается в сторону НИЖЕ (ADR-1175)")},
    "Reason": {
        "field": "reasons", "brief_key": "why", "number_kind": "перечень причин",
        "value_kind": "reasons"},
}

#: Существующие части отчёта, которые владелец велел СОХРАНИТЬ (по его же примеру §2 ТЗ:
#: портфель, Paper APY с 7-дневным средним, позиции) — ключ ``data`` сборщика → род.
PRESERVED_PARTS: Tuple[Tuple[str, str], ...] = (
    ("equity_usd", "money"),
    ("apy_today_pct", "rate"),
    ("apy_7day_avg_pct", "rate"),
    ("positions", "allocation"),
)


# ───────────────────────────── паритет с карточкой ────────────────────────────

_LABEL_RE = re.compile(r"^([A-Z][A-Za-z -]*?):\s*(.*)$")
_HORIZON_RE = re.compile(r"^(\d+d):")


def _section_lines(lines: List[str]) -> Tuple[Optional[List[str]], Optional[str]]:
    start = next((i for i, ln in enumerate(lines) if ln.strip() == SECTION_HEAD), None)
    if start is None:
        return None, f"в карточке не найден заголовок {SECTION_HEAD!r}"
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip() == NEXT_SECTION_HEAD), None)
    if end is None:
        return None, (f"найден {SECTION_HEAD!r}, но НЕ найдена вторая граница "
                      f"{NEXT_SECTION_HEAD!r} — пример не ограничен, и счёт по нему "
                      f"был бы счётом неизвестно чего")
    return lines[start + 1:end], None


def _example_items(body: List[str]) -> Dict[str, Any]:
    """Пункты примера владельца: ярлык до двоеточия на строке ВЕРХНЕГО уровня.

    Строка-ярлык без значения («Target allocation:», «Recommended:», «Risk:», «Reason:»)
    открывает блок: следующие непустые строки до пустой — её ДЕТИ, не пункты (так
    «Aave: 22%» и «7d: +$X» не становятся пунктами секции). Повтор ярлыка («Decision» в
    ветке KEEP) считается один раз. HTML-комментарии карточки — не строки владельца.
    """
    start = next((i for i, ln in enumerate(body) if ln.strip() == OWNER_EXAMPLE_WORD), None)
    if start is None:
        return {"items": None, "horizons": None, "allocation_rows": None, "decision_words": None}
    items: List[str] = []
    horizons: List[str] = []
    allocation_rows: List[str] = []
    decision_words: List[str] = []
    open_block: Optional[str] = None
    for ln in body[start + 1:]:
        s = ln.strip()
        if s == "⸻":
            break
        if not s:
            open_block = None
            continue
        if s.startswith("<!--") or s == OWNER_SECTION_TITLE or s == OWNER_KEEP_BRANCH:
            continue
        if open_block is not None:
            hm = _HORIZON_RE.match(s)
            if open_block == "Expected incremental return" and hm:
                horizons.append(hm.group(1))
            elif open_block == "Target allocation":
                m = _LABEL_RE.match(s)
                allocation_rows.append(m.group(1) if m else s)
            continue
        m = _LABEL_RE.match(s)
        if not m:
            continue
        label, value = m.group(1), m.group(2).strip()
        if label not in items:
            items.append(label)
        if label == "Decision" and value and value not in decision_words:
            decision_words.append(value)
        if not value:
            open_block = label
    return {"items": items, "horizons": horizons, "allocation_rows": allocation_rows,
            "decision_words": decision_words}


def owner_section_from_card(card_path: str) -> Dict[str, Any]:
    text, why = smc._read_text(card_path)
    if text is None:
        return {"measured": False, "reason": f"карточка не прочитана: {why}"}
    body, why = _section_lines(text.splitlines())
    if body is None:
        return {"measured": False, "reason": why}
    stripped = [ln.strip() for ln in body]
    out: Dict[str, Any] = {"measured": True,
                           "keep_words_present": any(OWNER_KEEP_WORDS in s for s in stripped),
                           "title_present": OWNER_SECTION_TITLE in stripped,
                           "keep_branch_present": OWNER_KEEP_BRANCH in stripped}
    out.update(_example_items(body))
    return out


def parity(card_path: str) -> Dict[str, Any]:
    parsed = owner_section_from_card(card_path)
    out: Dict[str, Any] = {"parsed": parsed, "agrees": None, "mismatches": [],
                           "order_undercount": None,
                           "order_tail_read": ORDER_G967_NAMED["tail_read"]}
    if not parsed.get("measured"):
        return out
    mism: List[str] = []
    items = parsed.get("items")
    if items is None:
        mism.append(f"в разделе нет слова владельца {OWNER_EXAMPLE_WORD!r} — пример не объявлен, "
                    f"пункты не прочитаны")
    elif list(items) != list(OWNER_ITEMS):
        mism.append(f"пункты примера {items} ≠ константам {list(OWNER_ITEMS)}")
    if items is not None and list(parsed.get("horizons") or []) != list(OWNER_HORIZONS):
        mism.append(f"горизонты примера {parsed.get('horizons')} ≠ константам {list(OWNER_HORIZONS)}")
    if items is not None and list(parsed.get("decision_words") or []) != list(OWNER_DECISION_WORDS):
        mism.append(f"словарь Decision в примере {parsed.get('decision_words')} ≠ "
                    f"константам {list(OWNER_DECISION_WORDS)}")
    if items is not None and OWNER_ALLOCATION_CASH_ROW not in (parsed.get("allocation_rows") or []):
        mism.append(f"в примере целевой раскладки нет строки {OWNER_ALLOCATION_CASH_ROW!r}")
    if not parsed.get("keep_words_present"):
        mism.append(f"в разделе нет слов владельца {OWNER_KEEP_WORDS!r}")
    if not parsed.get("title_present"):
        mism.append(f"в примере нет заголовка секции {OWNER_SECTION_TITLE!r}")
    if not parsed.get("keep_branch_present"):
        mism.append(f"в примере нет ветки {OWNER_KEEP_BRANCH!r}")
    out["mismatches"] = mism
    out["agrees"] = not mism
    if items is not None and ORDER_G967_NAMED["items"] is not None:
        out["order_undercount"] = {"items": len(items) - int(ORDER_G967_NAMED["items"])}
    return out


# ───────────────────────────── носители ──────────────────────────────────────

def load_carriers(data_dir: str, root: str = REPO_ROOT) -> Dict[str, Any]:
    """Лента решений и трек — дверью §30; отметка отправки отчёта и состояние отправителя — своими."""
    out = smc.load_carriers(data_dir)
    d = Path(data_dir)
    for key, rel in (("digest_guard", DIGEST_GUARD_REL), ("alert_state", ALERT_STATE_REL)):
        doc, why = smc._read_json(d / rel)
        ok = isinstance(doc, dict)
        out[key] = doc if ok else None
        out[f"{key}_reason"] = why if doc is None else (None if ok else f"{rel} не словарь")
    out["data_dir"] = str(d)
    out["root"] = root
    return out


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _ledger_shape(rows: List[dict], key: str) -> Dict[str, Any]:
    """Три состояния поля по ленте: число/непустое · None · ключа нет (инв. #17)."""
    numeric = sum(1 for r in rows if key in r and r.get(key) is not None and r.get(key) != [] and r.get(key) != {})
    nulls = sum(1 for r in rows if key in r and (r.get(key) is None or r.get(key) == [] or r.get(key) == {}))
    absent = sum(1 for r in rows if key not in r)
    if nulls:
        third = "наблюдён (None/пусто в ленте отличимо от значения)"
    elif absent:
        third = "только отсутствием ключа (None в ленте не наблюдён)"
    else:
        third = "не наблюдён (все строки со значением — отличимость не доказана лентой)"
    return {"rows": len(rows), "with_value": numeric, "null_rows": nulls, "absent_rows": absent,
            "third_outcome": third}


# ───────────────────────────── ось читателя: рендеры значения ────────────────

#: Теги, которые Telegram разбирает как РАЗМЕТКУ (``parse_mode=HTML``) — и только они.
#: Перечень НАЗВАН, а не угадан шаблоном ``<[^>]+>``: широкий шаблон съел бы и то, что
#: владелец читает ДОСЛОВНО. Замер #1303: значение ленты ``cooldown_active:1.0d<3d``
#: рядом с ``day_turnover_over_budget:25.0%>15%`` даёт ровно такую пару «<…>», и широкая
#: мерка вырезала бы кусок ВИДИМОГО текста, то есть ответила бы «не доходит» о том, что
#: доходит, — тот же класс, который эта дверь и закрывает, только с другой стороны.
#: Тег вне перечня разметкой НЕ считается: Telegram такое сообщение не принял бы вовсе.
TELEGRAM_MARKUP_TAGS: Tuple[str, ...] = (
    "b", "strong", "i", "em", "u", "ins", "s", "strike", "del", "span", "tg-spoiler",
    "a", "code", "pre", "blockquote", "tg-emoji")
_MARKUP_TAG_RE = re.compile(
    r"</?(?:" + "|".join(TELEGRAM_MARKUP_TAGS) + r")(?:\s[^<>]*)?/?>", re.IGNORECASE)


def owner_visible_text(markup: Optional[str]) -> Optional[str]:
    """Текст, который ВИДИТ владелец, из разметки, которую отправляет сборщик.

    Ось читателя спрашивает «ДОШЛО ли значение до владельца», а до 30.11 искала его в
    СЫРОМ HTML дайджеста — то есть отвечала на свой вопрос («лежат ли эти байты в
    разметке»), а не на нужный. Замер #1303 на живом каталоге данных: пункт §34 `Reason`
    несёт значения ``gain_below_band:0.008pp<0.500pp`` · ``cooldown_active:1.0d<3d`` ·
    ``day_turnover_over_budget:25.0%>15%``, писатель ОБЯЗАН экранировать ``<`` и ``>``
    (``parse_mode=HTML``, иначе дайджест не разберётся вовсе), Telegram печатает их
    владельцу обратно — а подстрочный поиск по разметке их не находил, и мера объявляла
    ИЗМЕРЕННОЕ «не доходит до отчёта» у пункта, который владелец читает каждое утро.
    Ошибка шла в сторону НАХОДКИ: критерий приказа владельца значился неисполненным там,
    где он исполнен.

    **Порядок двух действий — несущая часть, а не стиль.** Теги снимаются ПЕРВЫМИ,
    сущности разворачиваются ВТОРЫМИ. Сделай наоборот — и значение, которое владелец
    видит ДОСЛОВНО как ``<b>`` (писатель прислал ``&lt;b&gt;``), развернулось бы в тег и
    было бы снято как разметка, то есть мера потеряла бы ровно то значение, о котором
    спрашивает. Обратный порядок разобран тестом, а не оставлен на внимание.

    Это та же дверь, которой уже считает видимый текст отправитель
    (``spa_core.telegram.bot``, обрезка под предел Telegram): свой разбор разметки здесь
    был бы ВТОРЫМ объявлением одного и того же.

    Что дверь НЕ делает: не разворачивает сущность дважды (``&amp;lt;`` даёт ``&lt;``, а
    не ``<`` — двойное экранирование остаётся ИЗМЕРЕННЫМ отказом, и так и надо), не
    считает разметкой тег вне ``TELEGRAM_MARKUP_TAGS`` и не судит, ВЕРНО ли значение.
    ``None`` на входе — ``None`` на выходе: «отчёт не собран» не есть «пустой отчёт».
    """
    if markup is None:
        return None
    return _html.unescape(_MARKUP_TAG_RE.sub("", markup))


def _significant_digits(value: float, decimals: int) -> int:
    """Значащие цифры числа, напечатанного с ``decimals`` знаками: ведущие нули и нули,
    ДОПИСАННЫЕ форматом в дробной части, значимостью не являются («0,430» несёт две цифры,
    «55 000» — пять). Считается от ЧИСЛА, а не разбором строки: запятая в «55,000» и в
    «4,012» — разные знаки, и строка этого не знает."""
    whole, _, frac = f"{abs(value):.{decimals}f}".partition(".")
    return len((whole + frac.rstrip("0")).lstrip("0"))


def renderings(value: object, value_kind: str) -> List[str]:
    """Как число могло быть НАПЕЧАТАНО владельцу: EN/RU разделители, 0…3 знака, тысячи.
    Оставляются только рендеры с ≥``MIN_SIGNIFICANT_DIGITS`` значащими цифрами."""
    out: List[str] = []
    if value_kind in ("rate", "days", "money") and isinstance(value, (int, float)) and not isinstance(value, bool):
        v = float(value)
        for k in (0, 1, 2, 3):
            if _significant_digits(v, k) < MIN_SIGNIFICANT_DIGITS:
                continue
            plain, grouped = f"{v:.{k}f}", f"{v:,.{k}f}"
            ru = grouped.replace(",", "\u2009").replace(".", ",")   # RU: 55 000 · 4,01 — ОДНА дверь
            out.extend([plain, grouped, ru, ru.replace("\u2009", " ")])
    elif value_kind == "word" and isinstance(value, str) and value:
        out.append(value)
    uniq: List[str] = []
    for r in out:
        if r not in uniq:
            uniq.append(r)
    return uniq


#: Разделители тысяч, которые писатель печатает владельцу: узкий пробел — RU-форма
#: ``renderings``, неразрывный — наследие прежних шаблонов, обычный — EN-форма.
#: Перечень НАЗВАН, а не угадан шаблоном ``\s``: широкий класс съел бы перевод строки
#: и склеил числа ДВУХ пунктов в один токен, то есть привязка к ярлыку перестала бы
#: быть привязкой.
_GROUP_SPACES = "\u2009\u00a0 "

#: Числовой токен ВИДИМОГО текста. Начало — не за словесным символом, и это НЕСУЩЕЕ:
#: иначе «3» из ``aave_v3`` в строке «aave_v3 15 000,00 $» открыла бы жадный токен
#: «3 15 000,00», проглотив настоящее число пункта, и ответ ушёл бы в сторону
#: «не доходит» — ровно та ошибка, против которой вся эта ось написана.
_NUMBER_TOKEN_RE = re.compile(r"(?<!\w)\d(?:[\d" + _GROUP_SPACES + r",.]*\d)?")


def _token_readings(token: str) -> List[Tuple[float, int]]:
    """Как напечатанный токен ЧИТАЕТСЯ человеком: ``(значение, знаков после запятой)``.

    Две конвенции живут в одном отчёте рядом: RU («0,008» — восемь тысячных, «15 000,00»
    — пятнадцать тысяч) и EN («15,000.00» — то же число). Токен разбирается в ОБЕИХ, и
    это не угадывание: ниже сверяется РАВЕНСТВО с числом носителя на НАПЕЧАТАННОЙ
    точности, поэтому чтение, которое равенства не даёт, отваливается само. Неразобранный
    токен даёт ПУСТОЙ список — «не прочитали» остаётся отличимо от «прочитали нуль»
    (инв. #17)."""
    out: List[Tuple[float, int]] = []
    bare = token
    for ch in _GROUP_SPACES:
        bare = bare.replace(ch, "")
    for sep, group in ((".", ","), (",", ".")):       # EN: дробная точка · RU: дробная запятая
        if not _groups_well_formed(bare, group):
            continue
        s = bare.replace(group, "")
        if not s or s.count(sep) > 1 or s.endswith(sep) or s.startswith(sep):
            continue
        whole, _, frac = s.partition(sep)
        if not whole.isdigit() or (frac and not frac.isdigit()):
            continue
        try:
            out.append((float(whole + ("." + frac if frac else "")), len(frac)))
        except ValueError:                             # pragma: no cover — защита разбора
            continue
    return out


def _groups_well_formed(token: str, group: str) -> bool:
    """Правда ли ``group`` в этом токене — разделитель ТЫСЯЧ: группы 1…3 и далее ровно 3.

    Без этой проверки чтение выдумывает число: «1.2.3» под RU-конвенцией (точка —
    тысячи) прочлось бы как 123, то есть неразобранный токен превратился бы в ответ.
    Третий исход обязан остаться третьим (инв. #17): не прочитали ⇒ чтения НЕТ."""
    if group not in token:
        return True
    parts = token.split(group)
    if not parts[0] or not parts[0].isdigit() or not 1 <= len(parts[0]) <= 3:
        return False
    return all(len(p) >= 3 and p[:3].isdigit() for p in parts[1:])


def anchored_reach(value: object, label: Optional[str], text: Optional[str]) -> Dict[str, Any]:
    """Доходимость числа, ПРИВЯЗАННАЯ к ярлыку пункта, — и сверяется РАВЕНСТВО, а не
    вхождение подстроки.

    Зачем вторая ось. Первая (``renderings``) ищет подстроку по всему тексту и поэтому
    обязана требовать ≥``MIN_SIGNIFICANT_DIGITS`` значащих цифр: «36» или «0» совпали бы
    с чем угодно, и совпадение не было бы уликой. У двух пунктов §34 рендера с такой
    точностью нет ВОВСЕ — ``Switching cost`` = 36,00 $ (две цифры) и ``Yield gap`` =
    0,008 пп (одна), — и мера честно отвечала «НЕ ИЗМЕРЕНО» о числах, которые владелец
    читает каждое утро («• Switching cost: 36,00 $», «• Yield gap: 0,008 пп»). Это
    свойство ДВЕРИ, а не производителя: порог первой оси тут не при чём, и понижать его
    запрещено (инв. #16) — он защищает ровно от случайного совпадения.

    Привязка снимает случайность без порога: ярлык пункта НАЗЫВАЕТ, кому принадлежит
    число, стоящее рядом, а сверяется равенство значения носителя и напечатанного токена
    НА ТОЙ ТОЧНОСТИ, с которой токен напечатан (``0,008`` ⇒ три знака ⇒ 0.008145 → 0.008).
    Равенство — утверждение, а не совпадение, поэтому второй порог не нужен и не вводится.

    Три исхода различимы (инв. #17): число у ярлыка НАЙДЕНО · ярлык есть, равного числа у
    него НЕТ (это «не доходит», измеренное) · ярлыка в видимом тексте нет — привязать
    нечем, и это НЕ ИЗМЕРЕНО с названной причиной, а не «нет».

    Дверь только ЧИТАЕТ и не судит, ВЕРНО ли число: она отвечает «видит ли это владелец».
    Знак не сверяется (сравнивается модуль) — печатное «−15 000,00 $» несёт направление
    словом/стрелкой, и это другой вопрос.
    """
    if text is None:
        return {"reach": None, "how": "anchored", "reason": "отчёт не собран"}
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return {"reach": None, "how": "anchored",
                "reason": f"значение {_short(value)} не число — привязывать к ярлыку нечего"}
    if not label:
        return {"reach": None, "how": "anchored",
                "reason": "ярлык пункта не назван — привязать нечем"}
    lines = [ln for ln in text.splitlines() if label in ln]
    if not lines:
        return {"reach": None, "how": "anchored", "label_lines": 0,
                "reason": f"ярлыка «{label}» в видимом тексте отчёта НЕТ — привязать нечем"}
    target = abs(float(value))
    for ln in lines:
        for m in _NUMBER_TOKEN_RE.finditer(ln):
            for parsed, decimals in _token_readings(m.group(0)):
                if f"{parsed:.{decimals}f}" == f"{target:.{decimals}f}":
                    return {"reach": True, "how": "anchored", "token": m.group(0),
                            "decimals": decimals, "label_lines": len(lines),
                            "reason": (f"у ярлыка «{label}» напечатано «{m.group(0)}» — равно "
                                       f"значению носителя на напечатанной точности "
                                       f"({decimals} зн. после запятой)")}
    return {"reach": False, "how": "anchored", "label_lines": len(lines),
            "reason": (f"ярлык «{label}» в отчёте есть (строк {len(lines)}), а ни одно "
                       f"напечатанное у него число не равно значению носителя "
                       f"{_short(value)} ни на одной напечатанной точности")}


#: Локальность улики точной оси: у СВОЕГО ярлыка · в ЧУЖОЙ строке · НЕ ИЗМЕРЕНО.
#: Третий исход назван отдельным значением и нулём не считается (инв. #17).
EVIDENCE_OWN = "own"
EVIDENCE_FOREIGN = "foreign"
EVIDENCE_UNMEASURED = "unmeasured"


def evidence_sites(value: object, value_kind: str, label: Optional[str],
                   text: Optional[str]) -> Dict[str, Any]:
    """ГДЕ стои́т улика, которой ТОЧНАЯ ось вынесла вердикт «доходит» — у СВОЕГО ярлыка
    пункта или в ЧУЖОЙ строке отчёта.

    Зачем отдельный вопрос. Точная ось ищет ПОДСТРОКУ по всему видимому тексту, и порог
    ≥``MIN_SIGNIFICANT_DIGITS`` значащих цифр держит ошибку случайного совпадения, но
    НЕ отвечает, чьё это число. Замер #1306 нашёл живой пример: у ``Break-even`` =
    1613.26 вердикт ``True`` даёт рендер «1613», найденный в строке ПУНКТА ``Reason``
    («… payback_too_long:1613.3d …»), а у своего ярлыка числа нет вовсе. **Вердикт верен
    — улика ЧУЖАЯ**, и это разные утверждения: владелец видит цифру, но не рядом с тем
    пунктом, о котором мера отвечает.

    Дверь только ЧИТАЕТ и вердикта точной оси НЕ меняет ни на один байт — порядок осей
    несущий (ADR-1159), и менять его ради локальности запрещено: уже измеренные вердикты
    начали бы отвечать о другом. Здесь считается УЛИКА, а не доходимость.

    Вторая, отдельная ось того же чтения — **посадка рендера в токен**: «3,82» найдено
    внутри напечатанного «3,825», то есть улика есть ПРЕФИКС чужого числа, даже когда
    стоит в своей строке. Это ЕЩЁ не ошибка вердикта (на напечатанной точности число то
    же), но и не цельное совпадение, поэтому называется отдельно (``token_fit``:
    ``whole`` · ``partial`` · ``None`` — к словесному значению посадка не применима).

    Исходы ``locality`` различимы (инв. #17): ``own`` (хоть одно вхождение стои́т в
    строке, несущей ярлык) · ``foreign`` (вхождения есть, своего — ни одного) ·
    ``unmeasured`` с НАЗВАННОЙ причиной (отчёт не собран · рендеров с достаточной
    точностью нет, то есть вердикт выносила не точная ось · ярлык не назван · ярлыка в
    видимом тексте нет — отнести улику нечем · рендер в тексте не найден, вердикта
    «доходит» не было).
    """
    if text is None:
        return {"locality": EVIDENCE_UNMEASURED, "sites": [], "token_fit": None,
                "reason": "отчёт не собран"}
    forms = renderings(value, value_kind)
    if not forms:
        return {"locality": EVIDENCE_UNMEASURED, "sites": [], "token_fit": None,
                "reason": (f"рендера с ≥{MIN_SIGNIFICANT_DIGITS} значащими цифрами нет — "
                           f"вердикт выносила НЕ точная ось, локальность к ней не применима")}
    if not label:
        return {"locality": EVIDENCE_UNMEASURED, "sites": [], "token_fit": None,
                "reason": "ярлык пункта не назван — отнести улику к своему пункту нечем"}
    lines = text.splitlines()
    if not any(label in ln for ln in lines):
        return {"locality": EVIDENCE_UNMEASURED, "sites": [], "token_fit": None,
                "reason": (f"ярлыка «{label}» в видимом тексте отчёта НЕТ — отнести улику "
                           f"к своему пункту нечем")}
    numeric = value_kind in ("rate", "days", "money")
    sites: List[Dict[str, Any]] = []
    for idx, ln in enumerate(lines):
        at_label = label in ln
        for form in forms:
            at = ln.find(form)
            while at >= 0:
                token = None
                if numeric:
                    token = next((m.group(0) for m in _NUMBER_TOKEN_RE.finditer(ln)
                                  if m.start() <= at < m.end()), None)
                sites.append({"line": idx, "render": form, "at_label": at_label,
                              "token": token,
                              "whole_token": (token == form) if numeric else None})
                at = ln.find(form, at + 1)
    if not sites:
        return {"locality": EVIDENCE_UNMEASURED, "sites": [], "token_fit": None,
                "reason": (f"ни один из {len(forms)} рендеров значения {_short(value)} в "
                           f"видимом тексте не найден — вердикта «доходит» точная ось "
                           f"не выносила")}
    own = [s for s in sites if s["at_label"]]
    carry = own or sites                      # улику несут СВОИ вхождения, если они есть
    fits = [s["whole_token"] for s in carry if s["whole_token"] is not None]
    token_fit = None if not fits else ("whole" if any(fits) else "partial")
    if own:
        # Называется САМАЯ ТОЧНАЯ своя улика — ровно та, которую выберет печатать
        # `reach_evidence`. Назови первую по порядку перечня — и причина спорила бы с
        # напечатанным токеном того же вердикта, то есть читателя снова отослали бы
        # не туда, только на один шаг короче.
        best = max(own, key=lambda s: len(s["render"]))
        return {"locality": EVIDENCE_OWN, "sites": sites, "token_fit": token_fit,
                "reason": (f"улика «{best['render']}» стои́т в строке {best['line']}, "
                           f"несущей ярлык «{label}»"
                           + ("" if token_fit != "partial" else
                              f"; рендер — ПРЕФИКС напечатанного «{best['token']}»"))}
    return {"locality": EVIDENCE_FOREIGN, "sites": sites, "token_fit": token_fit,
            "reason": (f"вердикт «доходит» верен, а улика ЧУЖАЯ: рендер "
                       f"«{sites[0]['render']}» найден в строке {sites[0]['line']} "
                       f"(«{lines[sites[0]['line']].strip()[:80]}»), у ярлыка «{label}» "
                       f"его нет ни одного")}


def _aggregate_locality(parts: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Локальность СОСТАВНОГО рода — по слагаемым, и ошибается в сторону НАХОДКИ:
    чужая улика хотя бы у одного слагаемого делает чужой улику составного пункта."""
    seen = [p.get("locality") for p in parts]
    if EVIDENCE_FOREIGN in seen:
        return {"locality": EVIDENCE_FOREIGN,
                "reason": (f"слагаемых {len(parts)}, у "
                           f"{sum(1 for s in seen if s == EVIDENCE_FOREIGN)} улика ЧУЖАЯ")}
    if EVIDENCE_OWN in seen:
        return {"locality": EVIDENCE_OWN,
                "reason": f"слагаемых {len(parts)}, улика у каждого измеренного — своя"}
    return {"locality": EVIDENCE_UNMEASURED,
            "reason": f"слагаемых {len(parts)}, локальность ни у одного не измерена"}


def reach_evidence(value: object, value_kind: str, text: Optional[str],
                   label: Optional[str] = None) -> Dict[str, Any]:
    """ЕДИНСТВЕННАЯ дверь оси читателя: вердикт доходимости ВМЕСТЕ с тем, чем он получен.

    Порядок осей — несущая часть. Сперва спрашивается ТОЧНЫЙ рендер по всему тексту
    (прежнее поведение, ни одним байтом не изменённое: был ``True`` — остался ``True``,
    был ``False`` — остался ``False``), и только там, где рендера с достаточной точностью
    нет ВОВСЕ — то есть ровно в ветке «НЕ ИЗМЕРЕНО», — спрашивается ПРИВЯЗКА к ярлыку.
    Поставь привязку первой — и правка стала бы сдвигом ворот: вердикты, уже измеренные
    точной осью, начали бы отвечать о другом.

    ``how``: ``precise`` (точный рендер) · ``anchored`` (привязка к ярлыку) ·
    ``composite`` (составной род — вердикт по И слагаемых) · ``unmeasured``.
    """
    if text is None:
        return {"reach": None, "how": "unmeasured", "reason": "отчёт не собран"}
    if value_kind == "allocation" and isinstance(value, dict):
        amounts = [v for v in value.values() if _num(v)]
        if not amounts:
            return {"reach": None, "how": "composite",
                    "reason": "в раскладке нет ни одного числа"}
        parts = [reach_evidence(v, "money", text, label) for v in amounts]
        unm = next((p for p in parts if p["reach"] is None), None)
        if unm is not None:
            return {"reach": None, "how": "composite", "reason": unm["reason"]}
        agg = _aggregate_locality(parts)
        return {"reach": all(p["reach"] for p in parts), "how": "composite",
                "locality": agg["locality"], "token_fit": None,
                "locality_reason": agg["reason"], "sites": [],
                "reason": (f"слагаемых {len(parts)}, доходит "
                           f"{sum(1 for p in parts if p['reach'])}; "
                           f"привязкой {sum(1 for p in parts if p['how'] == 'anchored')}")}
    if value_kind == "legs" and isinstance(value, list):
        legs = [lg for lg in value if isinstance(lg, dict) and _num(lg.get("delta_usd"))]
        if not legs:
            return {"reach": None, "how": "composite", "reason": "в ходе нет ни одной ноги с суммой"}
        # Слагаемые СОХРАНЯЮТСЯ (прежде вычислялись в коротком замыкании и пропадали) —
        # вердикт от этого не меняется ни на один байт, а локальность становится спросима.
        parts = [reach_evidence(abs(float(lg["delta_usd"])), "money", text, label)
                 for lg in legs]
        hits = [(str(lg.get("protocol")) in text) and p["reach"] is True
                for lg, p in zip(legs, parts)]
        agg = _aggregate_locality(parts)
        return {"reach": all(hits), "how": "composite",
                "locality": agg["locality"], "token_fit": None,
                "locality_reason": agg["reason"], "sites": [],
                "reason": f"ног {len(legs)}, доходит {sum(1 for h in hits if h)}"}
    if value_kind == "reasons" and isinstance(value, list):
        reasons = [str(r) for r in value if str(r).strip()]
        if not reasons:
            return {"reach": None, "how": "composite", "reason": "перечень причин пуст"}
        return {"reach": all(r in text for r in reasons), "how": "composite",
                "reason": f"причин {len(reasons)}, доходит {sum(1 for r in reasons if r in text)}"}
    forms = renderings(value, value_kind)
    if forms:
        # Локальность улики — ОТДЕЛЬНОЕ чтение, НЕ влияющее на вердикт (ADR-1160).
        loc = evidence_sites(value, value_kind, label, text)
        hit = next((f for f in forms if f in text), None)
        # ПЕЧАТАЕМАЯ улика выбирается у СВОЕГО ярлыка и в самой точной форме, когда там
        # есть хоть одна. Вердикт от выбора не зависит НИ В ОДНОМ случае: он есть
        # «нашёлся ли ХОТЬ ОДИН рендер», а оба выбора берутся из одного и того же
        # непустого множества найденных (контроль — `test_reach_evidence_locality`).
        # Зачем (замер #1306, G1119 п. 4): у `Break-even` = 1613.26 печаталась улика
        # «1613» из ЧУЖОЙ строки пункта `Reason` («payback_too_long:1613.3d»), хотя у
        # своего ярлыка владелец читает «1 613,26». Вердикт был верен, улика ЧУЖАЯ —
        # и чужой её делал порядок перечня `renderings` (0 знаков идут первыми), а не
        # отчёт. Чинится ВЫБОРОМ улики, а не порогом и не порядком осей (инв. #16).
        own_renders = {s["render"] for s in loc["sites"] if s["at_label"]}
        if own_renders:
            hit = max((f for f in forms if f in own_renders), key=len)
        reported = [s for s in loc["sites"] if s["render"] == hit]
        out = {"reach": hit is not None, "how": "precise", "token": hit,
               "reason": (f"точный рендер «{hit}» найден в видимом тексте" if hit is not None
                          else (f"ни один из {len(forms)} рендеров значения {_short(value)} "
                                f"с ≥{MIN_SIGNIFICANT_DIGITS} значащими цифрами в видимом "
                                f"тексте не найден"))}
        out.update({"locality": loc["locality"], "token_fit": loc["token_fit"],
                    "locality_reason": loc["reason"], "sites": loc["sites"],
                    "reported_locality": (EVIDENCE_UNMEASURED if not reported else
                                          (EVIDENCE_OWN if any(s["at_label"] for s in reported)
                                           else EVIDENCE_FOREIGN)),
                    "reported_token_fit": next((("whole" if s["whole_token"] else "partial")
                                                for s in reported
                                                if s["whole_token"] is not None), None)})
        return out
    return anchored_reach(value, label, text)


def value_reaches(value: object, value_kind: str, text: str,
                  label: Optional[str] = None) -> Optional[bool]:
    """Доходит ли ЗНАЧЕНИЕ до текста. ``None`` — доходимость НЕ ИЗМЕРЕНА (не «нет»):
    рендера с достаточной точностью нет И привязать к ярлыку нечем.

    Тонкая обёртка над ``reach_evidence`` — своего разбора здесь НЕТ намеренно: два
    объявления одной меры разошлись бы, и вердикт зависел бы от того, какую дверь
    набрал потребитель (класс «одно имя — один объект», `.claude/rules/adapters.md`)."""
    return reach_evidence(value, value_kind, text, label)["reach"]


ReportReader = Callable[[str, dt.datetime], Tuple[Optional[str], Optional[str], Optional[Dict[str, Any]], Optional[str]]]


def live_report_reader(data_dir: str, now: dt.datetime
                       ) -> Tuple[Optional[str], Optional[str], Optional[Dict[str, Any]], Optional[str]]:
    """НАСТОЯЩИЙ сборщик утреннего отчёта владельцу, только чтение (``drain=False``).
    Возврат — (заголовок, подробности, data, причина-если-не-собрался)."""
    try:
        from spa_core.telegram.reports.daily import build_digest_messages
    except Exception as exc:  # noqa: BLE001 — нечем собрать ≠ «не доходит»
        return None, None, None, f"сборщик отчёта не импортирован: {type(exc).__name__}: {exc}"
    try:
        headline, details, data = build_digest_messages(None, data_dir=data_dir, now=now, drain=False)
    except Exception as exc:  # noqa: BLE001
        return None, None, None, f"сборщик отчёта упал: {type(exc).__name__}: {exc}"
    return headline, details, data if isinstance(data, dict) else {}, None


def brief_for(records: List[dict]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Слой дашборда — НАСТОЯЩИЙ ``cio_brief.brief_from_history`` (чистая функция, без I/O)."""
    try:
        from spa_core.paper_trading.cio_brief import brief_from_history
    except Exception as exc:  # noqa: BLE001
        return None, f"cio_brief не импортирован: {type(exc).__name__}: {exc}"
    try:
        doc = brief_from_history(list(records))
    except Exception as exc:  # noqa: BLE001
        return None, f"cio_brief упал: {type(exc).__name__}: {exc}"
    return (doc if isinstance(doc, dict) else None), (None if isinstance(doc, dict) else "brief не словарь")


def _brief_reach(spec: Dict[str, Any], value: object, brief: Optional[Dict[str, Any]]) -> Optional[bool]:
    key = spec.get("brief_key")
    if key is None or brief is None or not brief.get("available"):
        return None
    got = brief.get(key)
    kind = spec.get("value_kind")
    if kind in ("rate", "days", "money", "word"):
        return got == value if got is not None else False
    if kind in ("allocation", "legs", "reasons"):
        text = str(got or "")
        if kind == "allocation" and isinstance(value, dict):
            return all(str(k) in text for k in value) if value else None
        if kind == "legs" and isinstance(value, list):
            legs = [lg for lg in value if isinstance(lg, dict) and _num(lg.get("delta_usd"))]
            return bool(legs) and all(str(lg.get("protocol")) in text
                                      and f"{abs(float(lg['delta_usd'])):,.0f}" in text for lg in legs)
        if kind == "reasons" and isinstance(value, list):
            # слой прозы переводит коды причин словами — доходимость судится по НАЛИЧИЮ прозы
            return bool(text.strip()) if value else None
    return None


# ───────────────────────────── измерение пунктов ─────────────────────────────

#: Контракт ПРОИЗВОДНОГО носителя (``ITEM_SPEC[...]['derived']``), объявленный ЗДЕСЬ, у
#: читателя: зовомое ``(модуль, имя)`` принимает ПОСЛЕДНЮЮ запись решения и возвращает
#: словарь с ``kind`` (``"measured"`` / что угодно иное = не измерено), ``pairs`` (имя →
#: число) и ``reason``. Исполнять выдачу, чтобы узнать, что она про себя говорит, прибор
#: не вправе — он СПРАШИВАЕТ ``kind`` и ничего не достраивает за производителя.
DERIVED_MEASURED = "measured"

#: Ключ СЛОВЕСНОЙ половины того же контракта (ADR-1175). Пункт §34 бывает числом и
#: бывает СЛОВОМ (``Decision``, ``Confidence``), и у слова нет «пар»: выдать его под
#: ключом ``pairs`` значило бы назвать словарь набором чисел. Какую половину
#: спрашивать, решает ОБЪЯВЛЕННЫЙ ``value_kind`` пункта, а не угадывание по форме
#: выдачи: угадай прибор — и производитель, отдавший и то и другое, судился бы по
#: тому, что первым попалось.
DERIVED_WORD = "word"

#: Ключ спецификации: производителю нужна не последняя запись, а ВСЯ лента. Введён
#: ADR-1176: «Expected persistence» есть свойство ПОСЛЕДОВАТЕЛЬНОСТИ дней, и из одной
#: строки её не вывести. Прибор отдаёт производителю РОВНО те строки, которые прочёл
#: сам: своё чтение файла у производителя стало бы третьим маршрутом к ленте.
DERIVED_HISTORY = "derived_needs_history"
#: Ключ спецификации: имя, под которым производитель отдаёт ОДНО число. Пары
#: (`pairs`) и слово (`word`) остаются своими формами — у скаляра форма третья, и
#: читать её как «пары, которых не отдали» значило бы назвать исправный ответ
#: отказом.
DERIVED_VALUE_KEY = "derived_value_key"


def derived_item(spec: Dict[str, Any], record: Any, report_text: Optional[str],
                 label: str, history: Optional[List[dict]] = None) -> Dict[str, Any]:
    """Пункт, чей ПРОИЗВОДИТЕЛЬ — ADVISORY-модуль, а не поле записи решения.

    Зачем вторая форма носителя. Поле записи решения пишет ДЕНЕЖНЫЙ ПУТЬ (предмет №1
    ADR-285), и дописать поле ради §34 прибор не вправе; при этом «никто не считает» и
    «считает ADVISORY-модуль из долей, которые запись уже несёт» — разные состояния
    мира, и держать второе под ярлыком ``absent`` значило бы отвечать о нём ложью.

    Исходы различимы (инв. #17):

    * производитель не ввезён · не зовом · упал · вернул не словарь · вернул ``kind``
      не ``measured`` · вернул пустые ``pairs`` ⇒ ``unmeasured``, и причина НАЗВАНА
      (у последних двух — причина САМОГО производителя, не пересказ);
    * пары есть ⇒ ``produced``, и доходимость спрашивается ТОЙ ЖЕ дверью
      ``reach_evidence``, что у полей записи: ось читателя у пункта одна, иначе
      «доходит» значило бы разное у разных пунктов.

    Доходимость до ДАШБОРДА здесь ``None`` всегда, и это замер, а не пропуск: слой
    ``cio_brief`` ключа такого пункта не несёт, и выдумать ему ``brief_key`` значило бы
    спросить несуществующую поверхность.
    """
    module_name, attr = spec["derived"]
    carrier = f"{module_name}: {attr}"
    def unmeasured(reason: str) -> Dict[str, Any]:
        return {"kind": UNMEASURED, "carrier": carrier, "value": None, "reason": reason,
                "third_outcome": "производитель объявляет «не измерено» сам (ключ kind)",
                "report_reach": None, "brief_reach": None}
    try:
        module = __import__(module_name, fromlist=[attr])
    except Exception as exc:  # noqa: BLE001 — нечем измерить ≠ «производителя нет»
        return unmeasured(f"производитель не ввезён: {type(exc).__name__}: {exc}")
    producer = getattr(module, attr, None)
    if not callable(producer):
        return unmeasured(f"в {module_name} нет зовомого «{attr}» — контракт не выполнен")
    try:
        if spec.get(DERIVED_HISTORY):
            # Лента едет производителю ВХОДОМ (ADR-1176). «Ленты не передали» —
            # отказ с названной причиной, а не ноль: прибор, зовущий производителя
            # ряда без ряда, получил бы ответ о пустом мире и напечатал бы его как
            # ответ о нашем.
            if history is None:
                return unmeasured("производителю нужна ВСЯ лента, а прибор её не "
                                  "передал — это дефект проводки, не ответ о мире")
            doc = producer(record, history)
        else:
            doc = producer(record)
    except Exception as exc:  # noqa: BLE001
        return unmeasured(f"производитель отказал: {type(exc).__name__}: {exc}")
    if not isinstance(doc, dict):
        return unmeasured(f"производитель вернул {type(doc).__name__}, а не словарь — "
                          f"контракт не выполнен")
    if doc.get("kind") != DERIVED_MEASURED:
        return unmeasured(f"производитель ответил «{doc.get('kind')}»: "
                          f"{doc.get('reason') or 'причины не назвал'}")
    if spec["value_kind"] == "word":
        value = doc.get(DERIVED_WORD)
        attr_name = spec.get("vocabulary_attr")
        vocabulary = getattr(module, attr_name, None) if attr_name else None
        if not isinstance(vocabulary, (list, tuple)) or not vocabulary:
            return unmeasured(f"словарь словесного пункта не прочитан: у "
                              f"{module_name} нет перечня «{attr_name}» — сверять "
                              f"ответ {_short(value)} не с чем")
        if value not in vocabulary:
            # «Слово вне словаря» и «производителя нет» — РАЗНЫЕ состояния мира, и
            # зачесть первое за второе значило бы напечатать владельцу вывод,
            # которого никто не объявлял. Отсюда fail-CLOSED: НЕ ИЗМЕРЕНО с
            # напечатанным словарём, а не «пункт произведён».
            return unmeasured(f"производитель ответил «{DERIVED_MEASURED}», а слово "
                              f"{_short(value)} не из объявленного словаря "
                              f"{list(vocabulary)}")
    elif spec.get(DERIVED_VALUE_KEY):
        # Третья форма значения — ОДИН скаляр (ADR-1176). Ключ читается из
        # спецификации, а не угадывается по форме выдачи: угадай прибор — и
        # производитель, отдавший и пары, и скаляр, судился бы по тому, что первым
        # попалось (урок ADR-1175). Логическое значение числом здесь не считается:
        # `True` прошло бы арифметику и напечаталось бы как «1 день».
        key = spec[DERIVED_VALUE_KEY]
        value = doc.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return unmeasured(f"производитель ответил «{DERIVED_MEASURED}», а числа "
                              f"«{key}» не отдал ({_short(value)}) — величины, о "
                              f"которой отвечать, нет")
    else:
        value = doc.get("pairs")
        if not isinstance(value, dict) or not value:
            return unmeasured(f"производитель ответил «{DERIVED_MEASURED}», а пар не "
                              f"отдал ({_short(value)}) — числа, о котором отвечать, нет")
    ev = reach_evidence(value, spec["value_kind"], report_text, label=label)
    out = {"kind": "produced", "carrier": carrier, "value": value,
           "value_present_in_last": True, "reason": doc.get("reason"),
           "third_outcome": "производитель объявляет «не измерено» сам (ключ kind)",
           "brief_reach": None}
    # Поля улики читаются ПОИМЁННО по той же причине, что в `measure_items` (см. там):
    # перепись класса ADR-1160 судит ключи, взятые НА МЕСТЕ ЗОВА, и перекладка по
    # таблице для неё неотличима от «улику выбросили».
    out["report_reach"] = ev["reach"]
    out["reach_how"] = ev.get("how")
    out["reach_locality"] = ev.get("locality")
    out["reach_reported_locality"] = ev.get("reported_locality")
    out["reach_reported_token_fit"] = ev.get("reported_token_fit")
    out["reach_token_fit"] = ev.get("token_fit")
    out["reach_locality_reason"] = ev.get("locality_reason")
    out["reach_reason"] = ev.get("reason")
    out["reach_token"] = ev.get("token")
    return out


def measure_items(carriers: Dict[str, Any], report_text: Optional[str],
                  brief: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    recs = carriers.get("records")
    out: Dict[str, Any] = {}
    if not recs:
        why = f"лента решений {RECORD_REL} не прочитана/пуста: {carriers.get('records_reason') or 'нет строк'}"
        for name in OWNER_ITEMS:
            out[name] = {"kind": UNMEASURED, "reason": why}
        return _tally(out, report_text)
    last = recs[-1]
    for name in OWNER_ITEMS:
        spec = ITEM_SPEC[name]
        r: Dict[str, Any] = {"number_kind": spec.get("number_kind"), "qualifier": spec.get("qualifier")}
        if "derived" in spec:
            # Производный носитель (ADR-1174): производитель ЗОВЁТСЯ на той же
            # последней записи, что читают поля, и ось читателя у него та же дверь.
            r.update(derived_item(spec, last, report_text, name, history=recs))
        elif "field" in spec:
            key = spec["field"]
            shape = _ledger_shape(recs, key)
            value = last.get(key)
            present = key in last and value is not None and value != [] and value != {}
            produced = bool(present or shape["with_value"])
            # ТРЕТИЙ исход у пункта, у которого ЕСТЬ и поле, и слагаемые (инв. #17):
            # поля нет ни в одной строке, а слагаемые на месте ⇒ производитель написан,
            # но лента этой версии ещё не писала — это НЕ «числа владельца никто не
            # складывает» и НЕ «произведено». Склей два состояния в `absent` — и
            # доставка производителя читалась бы как регрессия (пункт «потерял»
            # слагаемые), а склей в `produced` — как исполнение того, чего в ленте нет.
            comps = {c: last.get(c) for c in (spec.get("components") or ())}
            have = [c for c, v in comps.items() if v is not None and v != {} and v != []]
            if produced:
                kind = "produced"
            elif have:
                kind = "components_only"
            else:
                kind = "absent"
            r.update({"kind": kind,
                      "carrier": f"{RECORD_REL}: {key}", "value": value if present else None,
                      "value_present_in_last": present, "ledger": shape,
                      "third_outcome": shape["third_outcome"]})
            if kind == "components_only":
                r.update({"components_present": have,
                          "carrier": f"{RECORD_REL}: {', '.join(spec['components'])}",
                          "reason": spec["not_composed"]})
            elif not present and shape["with_value"] == 0:
                r["reason"] = f"поле {key} ни в одной из {shape['rows']} записей не несёт значения"
            if spec.get("vocabulary") is not None:
                seen = sorted({str(x.get(key)) for x in recs if x.get(key) is not None})
                r["vocabulary"] = {"owner": list(spec["vocabulary"]), "ledger": seen,
                                   "agrees": bool(set(seen) & set(spec["vocabulary"]))}
            # Ярлык пункта — ВХОД оси читателя: ровно его печатает писатель секции
            # («• Switching cost: 36,00 $»), и ровно он делает число у ярлыка числом
            # ЭТОГО пункта. Без него вторая ось отвечала бы «привязать нечем».
            ev = (reach_evidence(value, spec["value_kind"], report_text, label=name)
                  if (present and report_text is not None)
                  else {"reach": None, "how": "unmeasured",
                        "reason": ("отчёт не собран" if report_text is None
                                   else "последняя запись ленты значения не несёт")})
            # ⚠️ ПОЛЯ УЛИКИ ЧИТАЮТСЯ ЗДЕСЬ ПОИМЁННО, И ЭТО РЕШЕНИЕ, А НЕ МНОГОСЛОВИЕ.
            # ADR-1174 сначала свернул эти девять строк в перекладку по объявленной
            # таблице — поведение не менялось ни на байт, а перепись класса ADR-1160
            # (`scripts/reach_door_evidence_census.py`) объявила этот зов `dropped`:
            # «улика вычислена и выброшена». И объявила ВЕРНО по своей мерке — она
            # читает, какие ключи выдачи берутся НА МЕСТЕ ЗОВА, а за хоп через таблицу
            # (ключ-переменная в `ev.get(theirs)`) пройти не может ПО ПОСТРОЕНИЮ.
            # Свёртка была косметикой; возвращать её — значило бы красить сторожа на
            # верном состоянии ради своего вкуса.
            r["report_reach"] = ev["reach"]
            r["reach_how"] = ev.get("how")
            r["reach_locality"] = ev.get("locality")
            r["reach_reported_locality"] = ev.get("reported_locality")
            r["reach_reported_token_fit"] = ev.get("reported_token_fit")
            r["reach_token_fit"] = ev.get("token_fit")
            r["reach_locality_reason"] = ev.get("locality_reason")
            r["reach_reason"] = ev.get("reason")
            r["reach_token"] = ev.get("token")
            r["brief_reach"] = _brief_reach(spec, value, brief) if present else None
        else:
            r.update({"kind": "absent", "carrier": None, "reason": spec["nearest"],
                      "third_outcome": "не применимо — производителя нет",
                      "report_reach": None, "brief_reach": None})
        out[name] = r
    return _tally(out, report_text)


def _tally(items: Dict[str, Any], report_text: Optional[str]) -> Dict[str, Any]:
    tally = {k: sum(1 for r in items.values() if r["kind"] == k) for k in ITEM_KINDS}
    produced = [n for n, r in items.items() if r["kind"] in PRODUCED_KINDS]
    reach = [n for n in produced if items[n].get("report_reach") is True]
    dash = [n for n, r in items.items() if r.get("brief_reach") is True]
    return {"items": items, "tally": tally, "declared": OWNER_ITEMS_DECLARED,
            "produced": len(produced), "reach_report": len(reach), "reach_dashboard": len(dash),
            "reach_report_names": reach, "reach_dashboard_names": dash,
            "report_built": report_text is not None,
            "section_title_in_report": (OWNER_SECTION_TITLE in report_text) if report_text is not None else None}


#: Ярлыка у существующей части НЕТ, и это свойство ТЗ, а не недосмотр: владелец велел их
#: «СОХРАНИТЬ» (§34), а не назвал, и писатель печатает их без подписи вида «Label: value» —
#: ``equity_usd`` выходит первым токеном строки «💰 Бумажный трек». Выдумать ярлык ЗАПРЕЩЕНО
#: (``docs/37``), поэтому локальность улики здесь честно остаётся ``unmeasured`` с НАЗВАННОЙ
#: причиной, а не выдаётся за ``own``/``foreign``. Это вторая, худшая по пользе, но НЕ лживая
#: дорога заказа G1122 п. 2.
PRESERVED_LABEL_REASON = ("ярлыка у существующей части нет: владелец велел её СОХРАНИТЬ, "
                          "а не назвал — выдумывать ярлык запрещено (docs/37)")


def measure_preserved(data: Optional[Dict[str, Any]], report_text: Optional[str]) -> Dict[str, Any]:
    """Существующие части отчёта (владелец: СОХРАНИТЬ) — есть ли число у сборщика и доходит ли оно.

    Улика спрашивается ВМЕСТЕ с вердиктом — дверью ``reach_evidence``, а не обёрткой
    ``value_reaches``, которая ПО ПОСТРОЕНИЮ возвращает только ``['reach']`` (ADR-1161,
    класс «мера спрашивает дверь доходимости и ВЫБРАСЫВАЕТ улику»). Вердикт от этого не
    меняется НИ НА ОДИН БАЙТ — аргументы двери те же, ярлык по-прежнему не назван, — и это
    КОНТРОЛЬ, а не рассуждение: прежняя мера объявлена НЕЗАВИСИМО в
    ``test_preserved_evidence_does_not_move_the_verdict``.

    Зачем (замер #1311): у части, которая НЕ доходит, мера печатала ровно
    ``{"kind": "produced", "reach": False}`` — ни токена, ни причины, — и находка
    ``preserved_parts_missing`` называла КЛЮЧ, не умея сказать ПОЧЕМУ. «Не доходит» и
    «рендера с ≥3 значащими цифрами нет вовсе» — разные состояния, и до этой правки они
    были неразличимы у читателя находки.
    """
    out: Dict[str, Any] = {}
    for key, kind in PRESERVED_PARTS:
        if data is None or report_text is None:
            out[key] = {"kind": UNMEASURED, "reason": "отчёт не собран"}
            continue
        value = data.get(key)
        if value is None or value == {} or value == []:
            out[key] = {"kind": "absent", "reach": None,
                        "reason": f"сборщик отчёта не дал значения по ключу {key}"}
            continue
        if kind == "allocation" and isinstance(value, dict):
            amounts = {k: (v.get("usd") if isinstance(v, dict) else v) for k, v in value.items()}
            ev = reach_evidence(amounts, "allocation", report_text)
        else:
            ev = reach_evidence(value, kind, report_text)
        # Безымянного `None` у локальности не остаётся НИ В ОДНОМ исходе: ветки
        # составного вердикта «не измерено» и привязки к ярлыку ключа `locality` не
        # несут вовсе, и `None` там был бы ЧЕТВЁРТЫМ, безымянным исходом (инв. #17).
        locality, locality_reason = ev.get("locality"), ev.get("locality_reason")
        if locality is None:
            locality = EVIDENCE_UNMEASURED
            locality_reason = (f"вердикт вынесла ось how={ev.get('how')}: локальность улики "
                               f"ТОЧНОЙ оси к этому вердикту не применима")
        out[key] = {"kind": "produced", "reach": ev["reach"],
                    "reach_how": ev.get("how"), "reach_token": ev.get("token"),
                    "reach_reason": ev.get("reason"),
                    "at_label": None, "at_label_reason": PRESERVED_LABEL_REASON,
                    "reach_locality": locality, "reach_locality_reason": locality_reason,
                    "reach_token_fit": ev.get("token_fit"),
                    "reach_reported_locality": ev.get("reported_locality"),
                    "reach_reported_token_fit": ev.get("reported_token_fit")}
    return {"parts": out,
            "all_reach": all(p.get("reach") is True for p in out.values()) if out else None}


def freshness_of(carriers: Dict[str, Any], slo: Dict[str, Optional[float]], now: dt.datetime
                 ) -> Dict[str, Any]:
    recs = carriers.get("records") or []
    rec_stamp = recs[-1].get("generated_at") if recs else None
    guard = carriers.get("digest_guard") or {}
    return {"record": ecc.freshness(rec_stamp, RECORD_REL, slo, now),
            "digest_sent": ecc.freshness(guard.get("sent_at"), ALERT_STATE_REL, slo, now)}


# ───────────────────────────── находки ───────────────────────────────────────

def _short(value: object) -> str:
    """Значение для строки находки: список/словарь — размером и первыми именами, не телом."""
    if isinstance(value, list):
        names = [str(x.get("protocol")) for x in value if isinstance(x, dict) and x.get("protocol")]
        return f"список из {len(value)}" + (f" ({', '.join(names[:3])}{'…' if len(names) > 3 else ''})" if names else "")
    if isinstance(value, dict):
        return f"словарь из {len(value)} ({', '.join(list(map(str, value))[:3])}{'…' if len(value) > 3 else ''})"
    return repr(value)


def _findings(parity_r: Dict[str, Any], items: Dict[str, Any], preserved: Dict[str, Any],
              fresh: Dict[str, Any], report_reason: Optional[str], brief_reason: Optional[str]
              ) -> Tuple[List[Dict[str, Any]], List[str]]:
    findings: List[Dict[str, Any]] = []
    unmeasured: List[str] = []

    def add(sev: str, code: str, msg: str) -> None:
        findings.append({"severity": sev, "code": code, "message": msg})

    if parity_r.get("agrees") is False:
        add("WARN", "card_parity_mismatch", "; ".join(parity_r["mismatches"]))
    elif parity_r.get("agrees") is None:
        unmeasured.append(f"паритет с карточкой: {parity_r['parsed'].get('reason')}")

    if report_reason:
        unmeasured.append(f"утренний отчёт владельцу не собран: {report_reason}")
    if brief_reason:
        unmeasured.append(f"слой дашборда не собран: {brief_reason}")

    rows = items.get("items") or {}
    measured_any = any(r["kind"] != UNMEASURED for r in rows.values())
    # Отсутствие секции — находка об ОТЧЁТЕ, но без единого измеренного пункта это пустой
    # каталог, и ответ прибора — НЕ ИЗМЕРЕНО (код 2), а не CRITICAL.
    if measured_any and items.get("report_built") and items.get("section_title_in_report") is False:
        add("CRITICAL", "cio_section_absent_from_daily_report",
            f"в утреннем отчёте владельцу (оба сообщения дайджеста) нет секции «{OWNER_SECTION_TITLE}»; "
            f"из {OWNER_ITEMS_DECLARED} пунктов до отчёта доходит {items.get('reach_report')}, "
            f"до дашборда (/api/live/books/brief, ADR-488) — {items.get('reach_dashboard')}")
    for name, r in rows.items():
        k = r["kind"]
        if k == UNMEASURED:
            unmeasured.append(f"пункт «{name}»: {r.get('reason')}")
            continue
        if k == "produced":
            reach = r.get("report_reach")
            if reach is True:
                add("INFO", f"item_reaches_report:{name}",
                    f"«{name}»: {r['carrier']} → утренний отчёт ({r.get('reach_how')}: "
                    f"{r.get('reach_reason')}); род числа «{r.get('number_kind')}»; "
                    f"третий исход: {r.get('third_outcome')}")
            elif reach is False:
                where = " (доходит до дашборда, не до отчёта — форма ADR-808)" if r.get("brief_reach") else ""
                add("CRITICAL", f"item_not_in_report:{name}",
                    f"«{name}»: производитель есть ({r['carrier']}, значение {_short(r.get('value'))}), "
                    f"до утреннего отчёта владельцу не доходит{where}; род числа «{r.get('number_kind')}»; "
                    f"третий исход: {r.get('third_outcome')}")
            else:
                # Причина НАЗВАНА дверью, а не пересказана здесь: прежняя строка
                # («отчёт не собран ЛИБО рендера нет») склеивала два разных состояния
                # в одно слово, и читатель не узнавал, которое из них измерено.
                unmeasured.append(f"доходимость пункта «{name}» НЕ ИЗМЕРЕНА: "
                                  f"{r.get('reach_reason')}")
            if r.get("qualifier"):
                add("WARN", f"item_qualifier:{name}", f"«{name}»: {r['qualifier']}")
            voc = r.get("vocabulary")
            if voc is not None and not voc["agrees"]:
                add("WARN", f"decision_vocabulary_differs:{name}",
                    f"«{name}»: словарь владельца {voc['owner']}, в ленте {voc['ledger']} — "
                    f"читатель примера не найдёт ни одного слова владельца в записи")
        elif k == "components_only":
            add("CRITICAL", f"item_components_only:{name}",
                f"«{name}»: слагаемые в записи ({', '.join(r.get('components_present') or [])}), "
                f"число владельца не складывает никто — {r.get('reason')}")
        elif k == "absent":
            add("CRITICAL", f"item_absent:{name}", f"«{name}»: {r.get('reason')}")

    parts = preserved.get("parts") or {}
    if parts:
        missing = [k for k, p in parts.items() if p.get("kind") == "absent" or p.get("reach") is False]
        unm = [k for k, p in parts.items() if p.get("kind") == UNMEASURED or (p.get("kind") == "produced" and p.get("reach") is None)]
        if parts and all(p.get("kind") in ("absent", UNMEASURED) for p in parts.values()):
            # сборщик не получил ни одного числа трека — это пустой каталог, не снятые части
            unmeasured.append("существующие части отчёта: сборщик собрал отчёт без единого числа трека "
                              f"({list(parts)}) — сохранены ли они, НЕ ИЗМЕРЕНО")
        elif missing:
            # Причина печатается ПОИМЁННО: «не доходит» и «рендера с достаточной точностью
            # нет вовсе» — разные состояния, и до ADR-1163 читатель находки их не различал.
            why = "; ".join(f"{k}: {parts[k].get('reach_reason') or parts[k].get('reason')}"
                            for k in missing)
            add("WARN", "preserved_parts_missing",
                f"существующие части отчёта, которые владелец велел сохранить, не доходят: "
                f"{missing} — {why}")
        elif unm:
            unmeasured.append(f"существующие части отчёта: не измерены {unm}")
        else:
            add("INFO", "preserved_parts_present",
                f"существующие части отчёта сохранены и доходят: {list(parts)}")

    for key, label in (("record", f"лента решений {RECORD_REL}"), ("digest_sent", "отправка утреннего отчёта")):
        fr = fresh.get(key) or {}
        if fr.get("fresh") is False:
            add("WARN", f"stale:{key}", f"{label}: {fr['age_hours']} ч при SLO {fr['slo_hours']} ч (отметка {fr['stamp']})")
        elif fr.get("fresh") is None:
            unmeasured.append(f"свежесть «{label}»: {fr.get('reason')}")

    if rows and items.get("report_built"):
        missing_items = [n for n, r in rows.items() if r["kind"] != UNMEASURED
                         and not (r["kind"] in PRODUCED_KINDS and r.get("report_reach") is True)]
        if missing_items:
            add("CRITICAL", "cio_items_declared_vs_reaching",
                f"объявлено {OWNER_ITEMS_DECLARED} пунктов CIO-секции, производится {items.get('produced')}, "
                f"до утреннего отчёта владельцу доходит {items.get('reach_report')}; не доходят: "
                + ", ".join(f"«{n}»→{rows[n]['kind']}" for n in missing_items))
    return findings, unmeasured


# ───────────────────────────── прогон ────────────────────────────────────────

def run(root: str = REPO_ROOT, data_dir: Optional[str] = None,
        card_path: Optional[str] = None, write: bool = True,
        now: Optional[dt.datetime] = None,
        reader: Optional[ReportReader] = None) -> Dict[str, Any]:
    """Полный замер §34. Только ЧИТАЕТ; ``applied=False``. ``reader`` — сборщик отчёта
    (вход; по умолчанию живой ``build_digest_messages`` с ``drain=False``)."""
    data_dir = data_dir or os.path.join(root, "data")
    card_path = card_path or os.path.join(root, CARD_REL)
    stamped = now or dt.datetime.now(dt.timezone.utc)
    read = reader or live_report_reader

    parity_r = parity(card_path)
    carriers = load_carriers(data_dir, root)
    slo = ecc.load_slo(root)
    headline, details, data, report_reason = read(data_dir, stamped)
    report_markup = (None if headline is None and details is None
                     else f"{headline or ''}\n{details or ''}")
    # Ось читателя — про то, что владелец ВИДИТ, и мерится на видимом тексте;
    # длины ниже остаются про РАЗМЕТКУ: её предел телеграмный, вопрос другой.
    report_text = owner_visible_text(report_markup)
    brief, brief_reason = brief_for(carriers.get("records") or []) if carriers.get("records") else (None, None)
    items = measure_items(carriers, report_text, brief)
    preserved = measure_preserved(data, report_text)
    fresh = freshness_of(carriers, slo, stamped)
    findings, unmeasured = _findings(parity_r, items, preserved, fresh, report_reason, brief_reason)
    counts = {
        "critical": sum(1 for f in findings if f["severity"] == "CRITICAL"),
        "warn": sum(1 for f in findings if f["severity"] == "WARN"),
        "info": sum(1 for f in findings if f["severity"] == "INFO"),
        "unmeasured": len(unmeasured),
    }
    overall = ("CRITICAL" if counts["critical"] else
               "WARNING" if counts["warn"] else
               "UNCHECKED" if counts["unmeasured"] else "OK")
    doc = {
        "schema": "daily_report_census/v1",
        "generated_at": stamped.isoformat(),
        "owner_section": SECTION_HEAD,
        "applied": False,
        "advisory": ("ADVISORY. Отвечает на §34 ТЗ «Portfolio CIO» (Daily Report). Отчёт не отправляет, "
                     "запись, дайджест, очередь событий и витрину НЕ трогает (drain=False), пункты CIO не "
                     "вычисляет; карточку владельцу не заводит — CIO-секция отчёта есть advisory-слой, "
                     "работа агента. Доходимость судится РЕНДЕРОМ значения в тексте отчёта: случайное "
                     "совпадение цифр ошибается в сторону ЗАВЫШЕНИЯ доходимости — порог "
                     f"{MIN_SIGNIFICANT_DIGITS} значащих цифр держит эту ошибку, но не исключает"),
        "overall": overall,
        "counts": counts,
        "declared": {"items": list(OWNER_ITEMS), "items_declared": OWNER_ITEMS_DECLARED,
                     "horizons": list(OWNER_HORIZONS), "decision_words": list(OWNER_DECISION_WORDS),
                     "section_title": OWNER_SECTION_TITLE, "keep_words": OWNER_KEEP_WORDS,
                     "order_g967_named": dict(ORDER_G967_NAMED),
                     "item_kinds": list(ITEM_KINDS), "produced_kinds": list(PRODUCED_KINDS),
                     "report_reader": "spa_core.telegram.reports.daily.build_digest_messages (drain=False)",
                     "dashboard_reader": "spa_core.paper_trading.cio_brief.brief_from_history",
                     "slo_source": MANIFEST_REL},
        "parity": parity_r,
        "items": items,
        "preserved": preserved,
        "freshness": fresh,
        "report": {"built": report_text is not None, "reason": report_reason,
                   "headline_chars": len(headline) if headline else None,
                   "details_chars": len(details) if details else None},
        "carriers_read": {k: (carriers.get(k) is not None)
                          for k in ("records", "daily", "digest_guard", "alert_state")},
        "findings": findings,
        "unmeasured": unmeasured,
    }
    if write:
        from spa_core.utils.atomic import atomic_save
        # Порядок аргументов — (data, path): перестановка у §26 оставляла прибор без артефакта.
        atomic_save(doc, os.path.join(root, REPORT_REL))
    return doc


def _print(doc: Dict[str, Any]) -> None:
    c = doc["counts"]
    print(f"§34 ТЗ «Portfolio CIO» (Daily Report): {doc['overall']} "
          f"(critical={c['critical']} warn={c['warn']} info={c['info']} "
          f"не измерено={c['unmeasured']})")
    p = doc["parity"]
    if p.get("agrees") is True:
        print(f"   паритет с карточкой: СОВПАЛ (пунктов {OWNER_ITEMS_DECLARED}, горизонты "
              f"{'/'.join(OWNER_HORIZONS)}, словарь {'/'.join(OWNER_DECISION_WORDS)}, строка Cash, "
              f"слова «сохранить существующие части», заголовок секции, ветка KEEP; заказ G967 "
              f"числа не называл — сдвиг не применим)")
    else:
        print(f"   паритет с карточкой: {p.get('mismatches') or p['parsed'].get('reason')}")
    it = doc["items"]
    rep = doc["report"]
    print(f"   отчёт владельцу собран: {rep.get('built')} (заголовок {rep.get('headline_chars')} зн., "
          f"подробности {rep.get('details_chars')} зн.); секция «{OWNER_SECTION_TITLE}» в нём: "
          f"{it.get('section_title_in_report')}")
    print(f"   пунктов объявлено {it.get('declared')}, производится {it.get('produced')}, до отчёта "
          f"доходит {it.get('reach_report')}, до дашборда {it.get('reach_dashboard')}; роды {it.get('tally')}")
    for name, r in (it.get("items") or {}).items():
        print(f"      «{name}»: {r['kind']} — носитель {r.get('carrier')}, значение {_short(r.get('value'))}, "
              f"отчёт {r.get('report_reach')}, дашборд {r.get('brief_reach')}")
    for fnd in doc["findings"]:
        print(f"   [{fnd['severity']}] {fnd['code']}: {fnd['message']}")
    for u in doc["unmeasured"]:
        print(f"   [НЕ ИЗМЕРЕНО] {u}")
    print(f"   {doc['advisory']}")


parse_now = smc.parse_now


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="§34 ТЗ «Portfolio CIO»: у КАЖДОГО пункта CIO-секции утреннего отчёта есть ли "
                    "производитель, читатель-владелец и третий исход")
    ap.add_argument("--root", default=REPO_ROOT)
    ap.add_argument("--data-dir", default=None,
                    help="каталог живого состояния (из worktree его НЕТ по построению — "
                         "передавать прод-дерево)")
    ap.add_argument("--card", default=None, help="карточка приказа владельца")
    ap.add_argument("--now", default=None, help="момент замера ISO-8601 (вход, не часы)")
    ap.add_argument("--no-write", action="store_true")
    ns = ap.parse_args(list(argv) if argv is not None else None)
    now, why = parse_now(ns.now)
    if why:
        print(f"НЕ ИЗМЕРЕНО: {why}")
        return 2
    doc = run(root=ns.root, data_dir=ns.data_dir, card_path=ns.card,
              write=not ns.no_write, now=now)
    _print(doc)
    if doc["overall"] in ("CRITICAL", "WARNING"):
        return 1
    if doc["overall"] == "UNCHECKED":
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
