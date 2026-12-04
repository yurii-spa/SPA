"""
spa_core.paper_trading.regime_journal
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Журнал НАБЛЮДЕНИЙ рыночного режима — append-only, ВПЕРЁД (ADR-1184).

Зачем он есть (пробел НАЗВАН самим кодом, а не рассуждением)
---------------------------------------------------------------------------
Живой цикл режим НАБЛЮДАЕТ каждый прогон (MP-534, `cycle_runner`): зовёт
`MarketRegimeDetector.detect()` на ставках дня и кладёт ответ в
`data/market_regime.json`. Этот файл **ПЕРЕЗАПИСЫВАЕТСЯ**, поэтому в системе
всегда ровно ОДНА отметка, а «режим сменился» есть утверждение о ДВУХ. Два
места говорят это вслух:

* `spa_core/paper_trading/rebalance_trigger.py` — у триггера RT-02 стои́т
  честный пробел `"смена режима требует ДВУХ отметок; market_regime.json несёт
  одну (…) — истории режимов не пишет никто"`, то есть триггер «сменился
  режим» на живом пути не срабатывал НИ РАЗУ и не мог;
* критерий §50 приказа владельца «Portfolio CIO» («реальная работа доказана на
  НЕСКОЛЬКИХ market conditions») — ADR-1147/1181: писатель условия ДНЯ рядом с
  решением появился, но накопления РАЗНЫХ условий держать негде.

Замер цикла #1337 показал цену молчания: 29.11 снимок несёл `STABLE`,
04.12 — `VOLATILE`. Режим СМЕНИЛСЯ, и наблюдения смены не осталось ни одного:
обе отметки были одним и тем же перезаписанным файлом.

Почему журнал НОВЫЙ, а не `data/hy_regime_log.json`
---------------------------------------------------------------------------
Рядом живёт похожий по имени журнал — `data/hy_regime_log.json`
(`spa_core/risk/regime_gate.py`), и он ДРУГОЙ ОБЪЕКТ: его словарь —
`ENTER`/`EXIT` рукава Carry/HY (Engine B), ключ записи — `state`, а поля
`regime` в его 500 записях нет ни у одной. Со словарём режима рынка
(`STABLE`/`HIGH_YIELD`/`COMPRESSED_YIELD`/`VOLATILE`) он не пересекается
ни одним ярлыком. Писать наблюдение режима рынка туда значило бы завести
«одно имя — два объекта» (`.claude/rules/adapters.md`, цикл #274), на котором
три месяца врал `house_view_gap`.

Почему ТОЛЬКО ВПЕРЁД, и почему это несущая половина
---------------------------------------------------------------------------
Историю режимов МОЖНО было бы вычислить задним числом: у детектора есть
`regime_history(...)` по сохранённому ряду ставок. Это запрещено: ответ модели,
подставленный на место наблюдения того дня, есть ровно дефект ADR-580 C2
(`kind="backtest"` под меткой «замер»), и карточка
`inbox-uslovie-rynka-nikto-ne-zapisyvaet-ryadom` говорит это дословно —
«задним числом условие не вписывается ни в одну из 3942 строк». Поэтому
журнал начинается ПУСТЫМ и наполняется наблюдениями по одному в прогон; пока
отметок меньше двух, читатель обязан отвечать «не измерено», а не «режим не
менялся».

Три исхода различимы у ОБЕИХ дверей (инв. #17)
---------------------------------------------------------------------------
* писатель: `recorded` (новая отметка) · `duplicate` (ТА ЖЕ отметка —
  повторный прогон того же наблюдения) · `unmeasured` с НАЗВАННОЙ причиной;
* читатель: отметок ≥2 и смена РАЗРЕШИМА · отметок меньше двух (причина
  названа) · журнал не прочитан / не разобран (`unmeasured_reason`).

Битый журнал — это `unmeasured`, а НЕ «журнал пуст»: `atomic_append_ring`
глотает `JSONDecodeError` и молча начинает список заново, то есть потеря
истории выглядела бы как её отсутствие (fail-OPEN тише красного и потому
опаснее).

Чего этот модуль НЕ делает
---------------------------------------------------------------------------
* **Не взводит RT-02.** Дать существующему триггеру вход — отдельное решение:
  §22 ТЗ («persistence и anti-churn gates») на замер 04.12 отвечает
  `НЕ ВЫПОЛНЕНО`, то есть тормоза у перекладки нет, и включать новый
  срабатывающий триггер без тормоза — предмет владельца, а не правка цикла.
  Читатель RT-02 здесь получает МЕРЕНУЮ причину вместо замороженной претензии,
  а `measured` остаётся `False` с названным остатком.
* **Не судит, верен ли сам детектор** и полон ли его словарь.
* **Не чинит меру §50** (инв. #16): прибор ADR-1147 не трогается ни байтом.
* **Не знает часов ни одной дверью, кроме объявленной** (`now=`): срок,
  свежесть и «сегодня» этим модулем не судятся вовсе, поэтому бомбой
  замедленного действия он стать не может (`.claude/rules/deployment.md`,
  §§ КАЛЕНДАРЬ и ИНЪЕКЦИЯ ЧАСОВ).

stdlib-only; запись — канонической дверью `atomic_save` (инв. #5).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

#: Имя снимка и словарь режима берутся у писателя условия дня
#: (`allocation_rationale`, ADR-1181) ЕДИНСТВЕННОЙ дверью: вторая копия имени
#: или перечень ярлыков литералом и есть «второе место», на котором писатель
#: кладёт ярлык, которого читатель не знает, и молчит об этом.
from spa_core.paper_trading.allocation_rationale import (
    REGIME_OBSERVATION_FILENAME,
    regime_vocabulary,
)
from spa_core.utils.atomic import atomic_save
from spa_core.utils.observation import observed

#: Журнал наблюдений режима. Имя НЕ совпадает ни с `market_regime.json`
#: (снимок, одна отметка), ни с `hy_regime_log.json` (Engine B, другой словарь).
REGIME_JOURNAL_FILENAME = "market_regime_journal.json"
#: Ключи отметки. `as_of` — момент САМОГО наблюдения (`detected_at` снимка),
#: `recorded_at` — момент записи. Это РАЗНЫЕ утверждения, и слить их значило бы
#: выдать «когда мы заметили» за «когда наблюдалось» (урок витрины чисел сайта:
#: `measured_at` против `published_at`).
MARK_LABEL_KEY = "regime"
MARK_AS_OF_KEY = "as_of"
MARK_RECORDED_AT_KEY = "recorded_at"
MARKS_KEY = "marks"

#: Кольцо. Отметка в сутки ⇒ 4000 отметок это ~11 лет; но кольцо ЕСТЬ кольцо:
#: переполнившись, оно теряет САМЫЕ СТАРЫЕ наблюдения, и сказать это надо
#: вслух, а не обнаружить потом как «истории нет».
MARKS_CAP = 4000

#: Маркер причины RT-02 — ЕДИНСТВЕННАЯ дверь к признаку «причина СЧИТАНА у
#: журнала, а не набрана литералом». Читатель претензии (проба приёмки) берёт
#: его ОТСЮДА: набери он ту же фразу у себя — и расхождение двух копий сделало
#: бы меру зелёной на сломанном читателе.
RT02_REASON_MARKER = "журнал режимов"

_SCHEMA_VERSION = 1
_DESCRIPTION = (
    "Наблюдения режима рынка, по одному на прогон цикла, ТОЛЬКО ВПЕРЁД "
    "(ADR-1184). Задним числом не дописывается: вывод модели на месте "
    "наблюдения дня есть дефект ADR-580 C2."
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def journal_path(data_dir) -> Path:
    """Путь журнала в НАЗВАННОМ каталоге данных (дерево — вход, не окружение)."""
    return Path(data_dir) / REGIME_JOURNAL_FILENAME


def _load_journal(data_dir) -> tuple[Optional[dict], Optional[str]]:
    """``(документ, причина-почему-нет)``. Отсутствие файла — НЕ ошибка.

    Пустой журнал и НЕПРОЧИТАННЫЙ журнал — разные состояния, и второе обязано
    нести причину: ветка «не разобралось ⇒ начинаем список заново» потеряла бы
    историю молча.
    """
    path = journal_path(data_dir)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {MARKS_KEY: []}, None
    except OSError as exc:
        return None, (f"журнал режимов не прочитан ({REGIME_JOURNAL_FILENAME}): "
                      f"{type(exc).__name__}: {exc}")
    try:
        doc = json.loads(text)
    except (ValueError, TypeError) as exc:
        return None, (f"журнал режимов не разбирается "
                      f"({REGIME_JOURNAL_FILENAME}): {exc}")
    if not isinstance(doc, dict):
        return None, (f"журнал режимов несёт {type(doc).__name__}, а не "
                      f"документ — отметки взять неоткуда")
    return doc, None


def _marks_of(doc: dict) -> tuple[list, int]:
    """Разобранные отметки и число НЕРАЗОБРАННЫХ строк (нулём не считается)."""
    raw = doc.get(MARKS_KEY)
    if not isinstance(raw, list):
        return [], 0
    marks: list = []
    unparsed = 0
    for row in raw:
        if not isinstance(row, dict):
            unparsed += 1
            continue
        label = observed(row, MARK_LABEL_KEY, kind=str)
        as_of = observed(row, MARK_AS_OF_KEY, kind=str)
        if not isinstance(label, str) or not label.strip():
            unparsed += 1
            continue
        if not isinstance(as_of, str) or not as_of.strip():
            unparsed += 1
            continue
        marks.append({MARK_LABEL_KEY: label.strip(),
                      MARK_AS_OF_KEY: as_of.strip(),
                      MARK_RECORDED_AT_KEY: row.get(MARK_RECORDED_AT_KEY)})
    return marks, unparsed


def _snapshot_observation(data_dir) -> tuple[Optional[dict], Optional[str]]:
    """Наблюдение режима из снимка цикла. Ярлык сверяется со СЛОВАРЁМ."""
    path = Path(data_dir) / REGIME_OBSERVATION_FILENAME
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, (f"наблюдение режима не прочитано "
                      f"({REGIME_OBSERVATION_FILENAME}): "
                      f"{type(exc).__name__}: {exc}")
    try:
        doc = json.loads(text)
    except (ValueError, TypeError) as exc:
        return None, f"наблюдение режима не разбирается: {exc}"
    if not isinstance(doc, dict):
        return None, (f"наблюдение режима несёт {type(doc).__name__}, а не "
                      f"документ")
    as_of = observed(doc, "detected_at", kind=str)
    if not isinstance(as_of, str) or not as_of.strip():
        return None, ("у наблюдения режима нет момента (`detected_at`) — "
                      "о каком наблюдении отметка, сказать нечем")
    label = observed(doc, "regime", kind=str)
    if not isinstance(label, str) or not label.strip():
        return None, "наблюдение режима не называет ярлык (`regime`)"
    labels, voc_why = regime_vocabulary()
    if voc_why is not None:
        return None, voc_why
    if label.strip() not in labels:
        return None, (f"ярлык {label.strip()!r} не принадлежит словарю режима "
                      f"({', '.join(sorted(labels))}) — записать его значило бы "
                      f"смешать шкалы")
    return {MARK_LABEL_KEY: label.strip(), MARK_AS_OF_KEY: as_of.strip()}, None


def record_observation(data_dir, *, observation: Optional[dict] = None,
                       now: Optional[Callable[[], str]] = None) -> dict:
    """Записать ОДНО наблюдение режима в журнал. Идемпотентно по ``as_of``.

    ``observation`` — вход, а не окружение: умолчание читает снимок цикла
    (`market_regime.json`) из НАЗВАННОГО каталога. ``now`` даёт только поле
    `recorded_at` и ни на один вердикт не влияет.

    Идемпотентность спрашивается у ``as_of`` НАБЛЮДЕНИЯ, а не у стенных часов:
    снимок перезаписывается каждым прогоном, и повторный прогон того же
    наблюдения, записанный второй отметкой, СФАБРИКОВАЛ бы «смену режима» из
    одного наблюдения — ровно то, чего RT-02 ждать не вправе.

    Возвращает ``{"state": recorded|duplicate|unmeasured, "reason": …,
    "regime": …, "as_of": …, "marks_total": …}``.
    """
    if observation is None:
        observation, why = _snapshot_observation(data_dir)
        if observation is None:
            return {"state": "unmeasured", "reason": why,
                    MARK_LABEL_KEY: None, MARK_AS_OF_KEY: None,
                    "marks_total": None}
    else:
        label = observed(observation, MARK_LABEL_KEY, kind=str)
        as_of = observed(observation, MARK_AS_OF_KEY, kind=str)
        if not isinstance(label, str) or not label.strip():
            return {"state": "unmeasured",
                    "reason": (f"переданное наблюдение не называет ярлык "
                               f"({MARK_LABEL_KEY!r})"),
                    MARK_LABEL_KEY: None, MARK_AS_OF_KEY: None,
                    "marks_total": None}
        if not isinstance(as_of, str) or not as_of.strip():
            return {"state": "unmeasured",
                    "reason": (f"переданное наблюдение не называет момент "
                               f"({MARK_AS_OF_KEY!r})"),
                    MARK_LABEL_KEY: None, MARK_AS_OF_KEY: None,
                    "marks_total": None}
        labels, voc_why = regime_vocabulary()
        if voc_why is not None:
            return {"state": "unmeasured", "reason": voc_why,
                    MARK_LABEL_KEY: None, MARK_AS_OF_KEY: None,
                    "marks_total": None}
        if label.strip() not in labels:
            return {"state": "unmeasured",
                    "reason": (f"ярлык {label.strip()!r} не принадлежит словарю "
                               f"режима ({', '.join(sorted(labels))})"),
                    MARK_LABEL_KEY: None, MARK_AS_OF_KEY: None,
                    "marks_total": None}
        observation = {MARK_LABEL_KEY: label.strip(),
                       MARK_AS_OF_KEY: as_of.strip()}

    doc, why = _load_journal(data_dir)
    if doc is None:
        return {"state": "unmeasured", "reason": why,
                MARK_LABEL_KEY: observation[MARK_LABEL_KEY],
                MARK_AS_OF_KEY: observation[MARK_AS_OF_KEY],
                "marks_total": None}

    marks, unparsed = _marks_of(doc)
    if any(m[MARK_AS_OF_KEY] == observation[MARK_AS_OF_KEY] for m in marks):
        return {"state": "duplicate",
                "reason": (f"наблюдение {observation[MARK_AS_OF_KEY]} уже "
                           f"записано — повторный прогон того же наблюдения "
                           f"второй отметкой не становится"),
                MARK_LABEL_KEY: observation[MARK_LABEL_KEY],
                MARK_AS_OF_KEY: observation[MARK_AS_OF_KEY],
                "marks_total": len(marks)}

    stamp = (now or _utc_now_iso)()
    row = dict(observation)
    row[MARK_RECORDED_AT_KEY] = stamp
    rows = [r for r in (doc.get(MARKS_KEY) or []) if isinstance(r, dict)]
    rows.append(row)
    dropped = max(0, len(rows) - MARKS_CAP)
    if dropped:
        rows = rows[-MARKS_CAP:]
    out = dict(doc)
    out["version"] = _SCHEMA_VERSION
    out["description"] = _DESCRIPTION
    out[MARKS_KEY] = rows
    try:
        atomic_save(out, str(journal_path(data_dir)))
    except OSError as exc:
        return {"state": "unmeasured",
                "reason": (f"журнал режимов не записан "
                           f"({REGIME_JOURNAL_FILENAME}): "
                           f"{type(exc).__name__}: {exc}"),
                MARK_LABEL_KEY: observation[MARK_LABEL_KEY],
                MARK_AS_OF_KEY: observation[MARK_AS_OF_KEY],
                "marks_total": None}
    result = {"state": "recorded", "reason": None,
              MARK_LABEL_KEY: observation[MARK_LABEL_KEY],
              MARK_AS_OF_KEY: observation[MARK_AS_OF_KEY],
              "marks_total": len(rows)}
    if unparsed:
        result["rows_unparsed"] = unparsed
    if dropped:
        result["dropped_oldest"] = dropped
    return result


def journal_marks(data_dir) -> dict:
    """Отметки журнала и РАЗРЕШИМОСТЬ смены режима. Читает и ничего не пишет.

    ``transition`` отвечает на вопрос RT-02 «сменился ли режим»: он есть
    только когда отметок не меньше ДВУХ. Меньше двух ⇒ ``transition is None``
    и ``shortfall_reason`` НАЗВАНА: «не измерено» без причины было бы тем же
    молчанием, из которого этот модуль и родился.
    """
    out: dict = {"path": str(journal_path(data_dir)),
                 "marks": [], "marks_total": 0, "rows_unparsed": 0,
                 "unmeasured_reason": None, "shortfall_reason": None,
                 "transition": None}
    doc, why = _load_journal(data_dir)
    if doc is None:
        out["unmeasured_reason"] = why
        return out
    marks, unparsed = _marks_of(doc)
    out["marks"] = marks
    out["marks_total"] = len(marks)
    out["rows_unparsed"] = unparsed
    if len(marks) < 2:
        out["shortfall_reason"] = (
            f"смена режима требует ДВУХ отметок, в журнале "
            f"{REGIME_JOURNAL_FILENAME} их {len(marks)}"
            + (f" (неразобранных строк {unparsed})" if unparsed else ""))
        return out
    prev, last = marks[-2], marks[-1]
    out["transition"] = {
        "from": prev[MARK_LABEL_KEY],
        "to": last[MARK_LABEL_KEY],
        "from_as_of": prev[MARK_AS_OF_KEY],
        "to_as_of": last[MARK_AS_OF_KEY],
        "changed": prev[MARK_LABEL_KEY] != last[MARK_LABEL_KEY],
    }
    return out


def rt02_regime_reason(data_dir) -> str:
    """Причина пробела RT-02 — ИЗМЕРЕННАЯ, а не претензия в литерале.

    До ADR-1184 здесь стояла строка «истории режимов не пишет никто», и она
    была верна в день написания. Строка, которая НЕ ПЕРЕМЕРЯЕТСЯ, устаревает
    молча: заведи журнал — и триггер продолжал бы утверждать, что писателя
    нет. Поэтому причина СЧИТАЕТСЯ у журнала каждый раз.

    Остаток назван в самой причине: вход у RT-02 теперь появится, но взвод
    триггера — отдельное решение (§22 anti-churn `НЕ ВЫПОЛНЕНО`, тормоза нет),
    и до него `measured` остаётся `False`.
    """
    marks = journal_marks(data_dir)
    if marks["unmeasured_reason"]:
        return (f"{RT02_REASON_MARKER}: НЕ ИЗМЕРЕН — "
                f"{marks['unmeasured_reason']}; смена режима требует ДВУХ "
                f"отметок")
    if marks["transition"] is None:
        return (f"{RT02_REASON_MARKER}: {marks['shortfall_reason']} — "
                f"наполняется ВПЕРЁД (ADR-1184), задним числом отметки не "
                f"дописываются")
    tr = marks["transition"]
    verdict = "СМЕНИЛСЯ" if tr["changed"] else "не менялся"
    return (f"{RT02_REASON_MARKER}: отметок {marks['marks_total']}, последние "
            f"две {tr['from']}({tr['from_as_of'][:10]}) → {tr['to']}"
            f"({tr['to_as_of'][:10]}) — режим {verdict}. Триггер НЕ ВЗВЕДЁН "
            f"намеренно: §22 anti-churn НЕ ВЫПОЛНЕНО, включение RT-02 без "
            f"тормоза — решение владельца (ADR-1184)")
