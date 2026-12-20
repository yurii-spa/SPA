"""§34 приказа владельца «Portfolio CIO»: пункт «Expected persistence: X days».

Владелец спросил ДВА раза и в двух местах, и оба раза своими словами:

* §34 «Owner daily report» — формат пункта дословно: ``Expected persistence: X days``,
  и стои́т он РЯДОМ с ``Break-even: X days``. То есть число обязано быть в ДНЯХ и
  сравнимым с окупаемостью: иначе пункт не отвечает на вопрос, для которого
  поставлен («успеет ли ход окупиться, пока преимущество живо»).
* §10/§20 «APY Persistence / Confidence» — ТРЕБОВАНИЯ К МЕТОДУ: «Система должна
  определять, насколько вероятно, что преимущество сохранится. Первая версия
  должна быть ПРОЗРАЧНОЙ И ДЕТЕРМИНИРОВАННОЙ. Не использовать opaque ML как
  обязательный компонент v1», и далее ПЕРЕЧЕНЬ допустимых ингредиентов, из
  которого этот модуль берёт РОВНО ОДИН — **duration above threshold**.

Поэтому шкала здесь не выдумана: она ПРОЧИТАНА из карточки приказа, как и велит
урок ADR-1137 («мерку ПИШУТ, шкалу ЧИТАЮТ из карточки»). Замер #1322 до работы:
прибор §34 (`daily_report_census`) числил пункт ``absent`` с причиной «ни одно
поле записи не несёт ожидаемую длительность преимущества; ближайшее — apy_as_of
(возраст ставок), но это свежесть входа, не устойчивость выхода» — и подставить
``apy_as_of`` значило бы ответить на ДРУГОЙ вопрос, то есть совершить ровно ту
подмену, которую прибор назвал.

Население — СВОЯ ЖЕ лента решений (`allocation_rationale_history.jsonl`): ничего
нового наблюдать не нужно, «преимущество есть» уже записано каждым циклом полями
``gain_pp`` и ``required_gain_pp`` (это ровно гейт ``gain_above_band``). Замер
#1322 на живой ленте: 119 дней подряд БЕЗ единого календарного разрыва,
преимущество было в 38 днях, эпизодов 26 (те же ноги) / 19 (любое преимущество).

**Вилка, а не одно число, и публикуется НИЖНИЙ её конец.** «Преимущество
сохранилось» читается двумя способами, и они дают РАЗНЫЕ числа:

===================  ==========================================================
``same_legs``        тот же ход (та же пара ног) остаётся выгодным — НИЖНИЙ конец
``any_advantage``    хоть какое-то допустимое преимущество есть — ВЕРХНИЙ конец
===================  ==========================================================

Склеить их в одно число нельзя: верхний конец отвечает «в рынке что-то есть», а
владелец у этого пункта решает судьбу КОНКРЕТНОГО хода. Публикуется нижний конец,
и направление ошибки тут несущее: завысив устойчивость, мера склоняла бы к сделке,
а это ровно тот род дефекта, который §14 уже назвал на соседнем приборе («входов,
у которых „не измерено“ разрешается В ПОЛЬЗУ СДЕЛКИ»). Верхний конец не прячется —
он лежит в основании записи рядом.

**Цензурирование названо, а не сглажено.** Эпизод, упирающийся в первый или
последний наблюдённый день, ДЛИННЕЕ наблюдённого на неизвестную величину, и
считать его длину за истинную значило бы занижать ответ молча. Такие эпизоды
исключаются из медианы и ПЕРЕСЧИТЫВАЮТСЯ отдельным числом. По той же причине
календарный разрыв в ленте ОБРЫВАЕТ эпизод и помечает обе половины: был ли это
один эпизод или два — лентой не решается, и выдумывать тут нечего.

Модуль ЧИТАЕТ и считает. Он не трогает ни RiskPolicy, ни стоп-кран, ни аллокатор,
ни живой трек, ни ворота цикла: число advisory, капитал им не двигается, и ни одна
дверь исполнения его не спрашивает. Часов у модуля нет вовсе — он судит о датах
ЛЕНТЫ, поэтому ни стенные часы, ни их инъекция тут не при чём (класс § «КАЛЕНДАРЬ»
`.claude/rules/deployment.md` этому модулю не страшен по построению).
"""

from __future__ import annotations

import statistics
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

#: Ингредиент из перечня владельца (§10/§20), на котором стои́т мера. Назван
#: ДОСЛОВНО и по-английски — ровно так, как он стои́т в приказе: пересказ своими
#: словами сделал бы непроверяемым утверждение «метод взят у владельца».
OWNER_INGREDIENT = "duration above threshold"

#: Оси чтения «преимущество сохранилось». Порядок НЕСУЩИЙ: первая — нижний конец
#: вилки, она же публикуемая. Перечень замкнут: третья ось означала бы третий
#: ответ на один вопрос владельца, а вилка с тремя концами вилкой не является.
AXES: Tuple[str, ...] = ("same_legs", "any_advantage")

#: Публикуемая ось — НИЖНИЙ конец вилки (см. модульную докстрингу: направление
#: ошибки обязано вести к отказу от сделки, а не к ней).
PUBLISHED_AXIS = "same_legs"

#: Сколько НЕЦЕНЗУРИРОВАННЫХ эпизодов должно быть, чтобы медиана была замером, а
#: не пересказом одного случая. Порог НАЗВАН, а не подобран: при двух эпизодах
#: медиана есть их полусумма, то есть утверждение о популяции из двух точек.
MIN_EPISODES = 3

#: Род числа — он объявляется ВМЕСТЕ со значением (ADR-580 §C2: у ставки и у
#: срока обязан быть объявлен род, иначе выведенное читается как наблюдённое).
#: Это не наблюдение («столько держится») и не цель, а ВЫВЕДЕННОЕ из наблюдений.
NUMBER_KIND = "modelled"

#: Имя поля записи и ключ основания здесь НЕ объявляются намеренно: ярлык пункта
#: есть свойство ЗАПИСИ, он объявлен ОДИН раз у ПИСАТЕЛЯ
#: (`spa_core.paper_trading.allocation_rationale.PERSISTENCE_FIELD`), и прибор его
#: ВВОЗИТ (порядок ADR-1167). Второе объявление разошлось бы молча, и перепись §34
#: читала бы не то поле, которое писатель пишет.

#: Поля ленты, из которых мера собрана. Названы перечнем, потому что именно их
#: отсутствие есть «НЕ ИЗМЕРЕНО», а не ноль дней.
REQUIRED_FIELDS: Tuple[str, ...] = ("cycle_date", "gain_pp", "required_gain_pp")

#: Поля строки опоры в основании — ОДИН перечень на обе оси. Вторая копия разошлась
#: бы молча, и читатель одной оси спрашивал бы поле, которого у соседней нет.
BASIS_ROW_FIELDS: Tuple[str, ...] = (
    "days", "max_days", "mean_days", "episodes", "uncensored",
    "left_censored", "right_censored", "gap_bounded", "reason")


def _is_num(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _leg_pair(row: dict) -> Tuple[str, ...]:
    """Личность хода — ОТСОРТИРОВАННАЯ пара «направление:протокол».

    Сортировка несущая: порядок ног в записи — свойство писателя, а не хода, и
    без сортировки один и тот же ход читался бы как два разных, то есть нижний
    конец вилки занижался бы молча.
    """
    legs = row.get("legs") or []
    return tuple(sorted(f"{lg.get('direction')}:{lg.get('protocol')}"
                        for lg in legs if isinstance(lg, dict)))


def daily_states(rows: Sequence[dict]) -> Tuple[List[dict], List[str]]:
    """Лента → по ОДНОМУ состоянию на календарный день, плюс причины отброшенного.

    День берётся ПОСЛЕДНЕЙ своей записью: внутри дня цикл может писать не раз, и
    итогом дня является последний его вердикт. Строка без обязательного поля не
    превращается в «преимущества не было» — она ОТБРАСЫВАЕТСЯ с названной причиной
    (инв. #17): склей её с «нет преимущества» — и дыра в записи удлиняла бы
    эпизоды, которых не наблюдали.
    """
    skipped: List[str] = []
    by_day: Dict[date, dict] = {}
    for idx, row in enumerate(rows or ()):
        if not isinstance(row, dict):
            skipped.append(f"строка {idx}: не словарь")
            continue
        raw = row.get("cycle_date")
        try:
            day = date.fromisoformat(str(raw))
        except (TypeError, ValueError):
            skipped.append(f"строка {idx}: cycle_date {raw!r} не разбирается")
            continue
        if not (_is_num(row.get("gain_pp")) and _is_num(row.get("required_gain_pp"))):
            skipped.append(f"{day.isoformat()}: gain_pp/required_gain_pp не числа")
            continue
        by_day[day] = row
    out = []
    for day in sorted(by_day):
        row = by_day[day]
        out.append({"day": day,
                    "advantage": float(row["gain_pp"]) >= float(row["required_gain_pp"]),
                    "pair": _leg_pair(row),
                    "gain_pp": float(row["gain_pp"]),
                    "band_pp": float(row["required_gain_pp"])})
    return out, skipped


def episodes(states: Sequence[dict], axis: str) -> List[dict]:
    """Эпизоды «преимущество держалось» по одной оси.

    Эпизод обрывают ТРИ разных события, и они не взаимозаменяемы:

    * преимущества в этот день не было — эпизод кончился, и это ИЗМЕРЕНО;
    * календарного дня в ленте НЕТ — эпизод оборван НАБЛЮДЕНИЕМ, а не миром:
      половины помечаются ``gap_bounded``, их длина истинной не является;
    * (ось ``same_legs``) ход сменился — это НОВЫЙ эпизод, а не продолжение.

    Края ленты дают ``left_censored`` / ``right_censored``: истинная длина такого
    эпизода ``>=`` наблюдённой, и в медиану он не идёт.
    """
    if axis not in AXES:
        raise ValueError(f"ось {axis!r} не объявлена: {AXES}")
    same = axis == "same_legs"
    out: List[dict] = []
    cur: Optional[dict] = None
    last = len(states) - 1
    for i, st in enumerate(states):
        contiguous = i > 0 and (st["day"] - states[i - 1]["day"]).days == 1
        if not st["advantage"]:
            if cur is not None:
                out.append(cur)
                cur = None
            continue
        if cur is not None and contiguous and not (same and st["pair"] != cur["pair"]):
            cur["days"] += 1
            cur["end"] = st["day"]
            cur["end_i"] = i
        else:
            if cur is not None:
                out.append(cur)
            cur = {"days": 1, "pair": st["pair"], "start": st["day"], "end": st["day"],
                   "start_i": i, "end_i": i,
                   # Разрыв ленты ПЕРЕД началом эпизода делает его левую границу
                   # ненаблюдённой так же, как край ленты: предыдущий день мог
                   # быть выгодным, и лента об этом не говорит.
                   "gap_bounded": i > 0 and not contiguous}
    if cur is not None:
        out.append(cur)
    for ep in out:
        ep["left_censored"] = ep["start_i"] == 0
        ep["right_censored"] = ep["end_i"] == last
        ep["uncensored"] = not (ep["left_censored"] or ep["right_censored"]
                                or ep["gap_bounded"])
    return out


def _axis_verdict(states: Sequence[dict], axis: str) -> Dict[str, Any]:
    eps = episodes(states, axis)
    unc = [ep["days"] for ep in eps if ep["uncensored"]]
    row: Dict[str, Any] = {
        "axis": axis,
        "episodes": len(eps),
        "uncensored": len(unc),
        "left_censored": sum(1 for ep in eps if ep["left_censored"]),
        "right_censored": sum(1 for ep in eps if ep["right_censored"]),
        "gap_bounded": sum(1 for ep in eps if ep["gap_bounded"]),
        "lengths": sorted(unc),
    }
    if len(unc) < MIN_EPISODES:
        row.update({"days": None, "max_days": None, "mean_days": None,
                    "reason": (f"нецензурированных эпизодов {len(unc)} < {MIN_EPISODES} "
                               f"(всего {len(eps)}) — медиана была бы пересказом одного "
                               f"случая, а не замером")})
        return row
    row.update({"days": float(statistics.median(unc)),
                "max_days": float(max(unc)),
                "mean_days": round(float(statistics.mean(unc)), 4),
                "reason": None})
    return row


def measure(rows: Sequence[dict]) -> Dict[str, Any]:
    """Вердикт о длительности преимущества — ТРИ исхода, различимых по построению.

    * ``days is None`` и ``unmeasured`` названо — мерить было нечем (ленты нет,
      обязательных полей нет, нецензурированных эпизодов меньше порога);
    * ``days`` есть и ``advantage_today is False`` — число отвечает «КОГДА
      преимущество появляется, оно держится столько», и это сказано вслух: иначе
      владелец прочитал бы срок жизни того, чего сегодня нет;
    * ``days`` есть и преимущество сегодня есть — прямой ответ пункта §34.

    Ноль днями здесь не бывает ни на одном исходе: эпизод короче суток лентой не
    наблюдаем, и напечатать «0» значило бы сказать «преимущество не держится», чего
    мера не измеряла.
    """
    states, skipped = daily_states(rows)
    out: Dict[str, Any] = {
        "ingredient": OWNER_INGREDIENT,
        "number_kind": NUMBER_KIND,
        "min_episodes": MIN_EPISODES,
        "published_axis": PUBLISHED_AXIS,
        "rows_in": len(rows or ()),
        "rows_skipped": len(skipped),
        "skipped_reasons": skipped[:5],
    }
    if len(states) < 2:
        out.update({"days": None, "fork": None, "axes": {}, "population": None,
                    "advantage_today": None,
                    "unmeasured": (f"дней ленты {len(states)} — эпизод требует хотя бы двух "
                                   f"наблюдённых дней; отброшено строк {len(skipped)}")})
        return out
    gaps = sum(1 for i in range(1, len(states))
               if (states[i]["day"] - states[i - 1]["day"]).days != 1)
    axes = {axis: _axis_verdict(states, axis) for axis in AXES}
    out["axes"] = axes
    out["population"] = {
        "ledger_days": len(states),
        "first_day": states[0]["day"].isoformat(),
        "last_day": states[-1]["day"].isoformat(),
        "days_with_advantage": sum(1 for st in states if st["advantage"]),
        "calendar_gaps": gaps,
    }
    out["advantage_today"] = bool(states[-1]["advantage"])
    pub = axes[PUBLISHED_AXIS]
    lo, hi = axes["same_legs"]["days"], axes["any_advantage"]["days"]
    out["fork"] = ([lo, hi] if lo is not None and hi is not None else None)
    out["days"] = pub["days"]
    out["unmeasured"] = pub["reason"]
    return out


def basis(verdict: Dict[str, Any]) -> Dict[str, Any]:
    """Основание пункта — чтобы читатель записи мог ПЕРЕМЕРИТЬ число, не читая этот
    модуль. Когда значения нет, основание несёт ПРИЧИНУ: «не сложили» не должно
    читаться как «нечего складывать» (тот же порядок, что у ADR-1154).
    """
    axes = verdict.get("axes") or {}
    pop = verdict.get("population") or {}
    if verdict.get("days") is None:
        method: object = f"НЕ ИЗМЕРЕНО: {verdict.get('unmeasured')}"
    else:
        method = (
            f"медиана длительности НЕЦЕНЗУРИРОВАННЫХ эпизодов «gain_pp >= required_gain_pp» "
            f"по оси «{PUBLISHED_AXIS}» (тот же ход), в днях ленты решений; ингредиент "
            f"владельца §10/§20 — «{OWNER_INGREDIENT}»; род числа «{NUMBER_KIND}»")
    return {
        "method": method,
        "owner_ingredient": OWNER_INGREDIENT,
        "number_kind": NUMBER_KIND,
        "published_axis": PUBLISHED_AXIS,
        "fork_days": verdict.get("fork"),
        "fork_meaning": ("нижний конец — тот же ход остаётся выгодным (публикуется: завысив "
                         "устойчивость, мера склоняла бы к сделке); верхний — есть хоть какое-то "
                         "допустимое преимущество"),
        # Строка опоры лежит под ИМЕНЕМ СВОЕЙ оси, а не под ярлыком «публикуемая /
        # соседняя»: прежняя редакция клала сюда `axes[PUBLISHED_AXIS]` под ключом
        # `same_legs`, то есть РАСХОДИЛАСЬ с объявлением `published_axis`, как только
        # публикуемой становилась другая ось. Читатель, спросивший объявленную ось
        # (`basis[basis["published_axis"]]`), получал бы тогда опору СОСЕДНЕЙ — то же
        # «одно значение, набранное дважды», только внутри одного словаря. Перечень
        # осей ВВОЗИТСЯ из `AXES`: третьей оси здесь появиться неоткуда.
        **{axis: {k: (axes.get(axis) or {}).get(k) for k in BASIS_ROW_FIELDS}
           for axis in AXES},
        "population": pop,
        "advantage_today": verdict.get("advantage_today"),
        "advantage_today_note": (
            "преимущества сегодня НЕТ: число отвечает «когда оно появляется, держится столько», "
            "а не «осталось столько»"
            if verdict.get("advantage_today") is False else
            "преимущество сегодня есть" if verdict.get("advantage_today") else
            "НЕ ИЗМЕРЕНО, есть ли преимущество сегодня"),
        "censoring": ("эпизод у края ленты либо за календарным разрывом ДЛИННЕЕ наблюдённого на "
                      "неизвестную величину и в медиану НЕ идёт — его длина не является истинной"),
    }


#: Ответ двери, когда число посчитано. Слово — ДОСЛОВНО то, которого ждёт прибор
#: §34 (`daily_report_census.DERIVED_MEASURED`), и оно здесь НЕ ввозится намеренно:
#: ввоз прибора производителем сделал бы круг ввоза, а копия одного слова — не
#: второе объявление МЕРЫ, а исполнение чужого контракта. Контроль совпадения —
#: `test_the_door_speaks_the_word_the_census_waits_for`.
DOOR_MEASURED = "measured"

#: Ключ, под которым дверь отдаёт число дней. Прибор §34 читает его ПО ИМЕНИ из
#: своей спецификации (`derived_value_key`), поэтому имя есть часть контракта, а не
#: деталь реализации.
DOOR_VALUE_KEY = "days"


def expected_persistence_of_the_day(record: Any,
                                    history: Optional[Sequence[dict]]) -> Dict[str, Any]:
    """Пункт §34 «Expected persistence: X days» — ЕДИНСТВЕННАЯ дверь для обоих читателей.

    Форма носителя выбрана не здесь: её задали ADR-1174 и ADR-1175 — пункт §34,
    которого запись решения не несёт полем, производит **ADVISORY-модуль**, и
    дверь у него ОДНА на двух потребителей (писатель CIO-секции утреннего отчёта
    и перепись §34). Дописать поле в запись решения было НЕЛЬЗЯ: её пишет
    денежный путь, предмет №1 ADR-285, — и это причина, по которой мёртвая
    сессия #1322, построившая саму меру, довезти её не успела: её вариант правил
    писателя записи.

    **Население меры — ВСЯ лента, а не последняя строка**, и этим пункт
    отличается от «Risk» и «Confidence»: те выводятся из долей ОДНОЙ записи, а
    длительность есть свойство ПОСЛЕДОВАТЕЛЬНОСТИ дней. Поэтому дверь принимает
    ленту ВХОДОМ и своего чтения файла не имеет ни одного: прочитай она ленту
    сама — у ленты появился бы третий маршрут, расходящийся с двумя живыми
    (`shadow_trigger_eval.load_history` у судьи взвода и `load_carriers` у
    переписи), и «не измерено» у одного читателя стало бы «измерено» у другого.

    ``history`` обязана быть ПОЛНОЙ лентой, последняя строка которой и есть
    ``record``. Несовпадение — НАЗВАННЫЙ отказ, а не тихая правка: два
    потребителя, разошедшиеся в том, какой день считать сегодняшним, печатали бы
    владельцу разные числа под одним ярлыком, и прибор §34 сверял бы доходимость
    со вторым написанием одного ответа (класс ADR-774, «одно значение, набранное
    дважды»).

    Три исхода различимы (инв. #17):

    * ленты не передали · последняя строка не ``record`` · мера ответила
      «нечем мерить» ⇒ ``kind="unmeasured"`` с НАЗВАННОЙ причиной и ``days=None``;
    * число посчитано ⇒ ``kind="measured"``, ``days`` — медиана НИЖНЕГО конца вилки;
    * нуля днями не бывает ни на одном исходе: эпизод короче суток лентой не
      наблюдаем (см. ``measure``), и «0 дней» читалось бы как «не держится вовсе».

    Своих чисел дверь не печатает и не округляет: точность рендера — дело
    потребителя, а род числа (``modelled``) объявлен ``NUMBER_KIND`` и уезжает в
    основании. Ни RiskPolicy, ни стоп-кран, ни аллокатор, ни живой трек дверью не
    трогаются.
    """
    def refuse(reason: str) -> Dict[str, Any]:
        return {"kind": "unmeasured", DOOR_VALUE_KEY: None, "reason": reason,
                "number_kind": NUMBER_KIND, "basis": None}

    if history is None:
        return refuse("ленту решений двери не передали — длительность преимущества "
                      "мерить нечем (это НЕ «ноль дней»)")
    rows = list(history)
    if not rows:
        return refuse("лента решений пуста — эпизодов нет ни одного")
    if record is not None and rows[-1] != record:
        return refuse("последняя строка переданной ленты не совпала с записью дня — "
                      "два читателя разошлись в том, какой день считать сегодняшним; "
                      "вердикт не выдаётся, пока вход не согласован")
    verdict = measure(rows)
    days = verdict.get(DOOR_VALUE_KEY)
    if days is None:
        return refuse(str(verdict.get("unmeasured")
                          or "мера причины не назвала — это дефект меры, не ответ о мире"))
    return {"kind": DOOR_MEASURED, DOOR_VALUE_KEY: float(days), "reason": None,
            "number_kind": NUMBER_KIND, "basis": basis(verdict)}
