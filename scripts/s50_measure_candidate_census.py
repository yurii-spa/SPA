#!/usr/bin/env python3
"""Перепись населения класса ADR-1133: у какого критерия §50 «мерки нет» ПРИ УЖЕ
ЖИВОЙ пробе его предмета — то есть долг равен ОДНОЙ строке объявления, а не работе.

Класс нашли три цикла подряд, и каждый раз — вопросом к дереву, не вычиткой:
§22 (ADR-1133, разрыв 17 дней) · §27 (ADR-1135, 19 дней) · §50-сцены (ADR-1136,
17 дней). У всех трёх проба или прибор предмета УЖЕ отвечали не «не знаю», а
`not_satisfied`/`CRITICAL`, и всё это время критерий §50 числился «мерки нет»,
потому что сводка ищет меру в АТРИБУТЕ (`s50_criterion`), а не в докстринге и не
по имени модуля.

**Население класса оставалось НЕ ИЗМЕРЕННЫМ**, и это названо вслух трижды: #1283
записал, что три пробованные оси дали поверхности 44 · 82 · 31 и ни одна
населением не является. Прибор отвечает на этот вопрос — и ровно на него.

## Ось, и почему именно она

Связь «критерий §50 ↔ § ТЗ» меряется ОДНИМ способом: общие СТЕМЫ (первые
``STEM`` символов) между текстом критерия и **ЗАГОЛОВКОМ** §, не меньше
``MIN_SHARED`` штук, стоп-слова выброшены. Все три настройки печатаются.

Самоссылка исключается: §, в чьём ТЕЛЕ лежит сама строка критерия, из оси
выбрасывается — критерий живёт в §50, и без исключения §50 выигрывал бы ПО
ПОСТРОЕНИЮ. **На сегодняшней карточке это исключение ИНЕРТНО, и это измерено:**
самоссылка есть у 20 критериев из 20, а ответ она не меняет НИ У ОДНОГО (0 из
20), потому что у §50 заголовок «Definition of Done» и общих стемов с
критериями у него нет. Сторож оставлен не «на всякий случай»: он становится
несущим в тот миг, когда совпадёт и ЗАГОЛОВОК, — и ровно это показывает его
сцена, на одной паре и в двух состояниях.

**Тело § осью НЕ является, и это ЗАМЕР, а не вкус.** Первая редакция оси брала
тело: §49 «Acceptance criteria» упоминает в своём теле и `risk policy`, и
`yield gap`, поэтому к нему привязывался почти любой критерий, а §49 называют
десятки проб — ось выдала **7** «кандидатов» из 10, и дефектом объявления не был
ни один. Та же форма ошибки, что у наивного грепа в `cio_tz_section_census`:
первая редакция переписи врёт в сторону НАХОДКИ.

## Калибровка — ИЗ ДЕРЕВА, а не списком известных членов

Закрытый перечень известных членов зелен по построению, поэтому его здесь нет.
Калибровочный набор берётся у самой сводки: КАЖДЫЙ критерий §50, у которого мера
УЖЕ объявлена, есть пара «критерий ↔ § , названный его пробой в докстринге», и
ось обязана эту пару воспроизвести. Замер 2026-11-29: воспроизводит **9 из 10**.

Единственный промах ОБЪЯВЛЕН вместе с измеренной причиной (``ALLOWED_MISSES``):
у «Выполнена диагностика текущей системы.» и §6 «Deliverable после Investigation»
общих стемов **НОЛЬ** — связь там смысловая, и вербальная ось не способна её
увидеть ни при каком пороге. Любой ДРУГОЙ промах ⇒ перепись ОТКАЗЫВАЕТ (код 2):
при потерянной паре её число было бы ответом о поверхности, которой она не видела
(урок ADR-1074).

## Что прибор НЕ отвечает

**ШИРИНУ совпадения он не судит.** «Проба называет тот же §» и «проба спрашивает
то же, что критерий» — ДВА разных утверждения, и склеить их значило бы объявить
измеренным то, что не измерено. Поэтому исход пары — `candidate`, а не `member`:
ширину решает независимый читатель, и ADR-1136 отделил §49 от §50 именно деревом,
а не рассуждением.

Отсюда и форма ответа: население класса — **ВИЛКА**. Снизу её держит число
кандидатов, у которых ширина ПОДТВЕРЖДЕНА (прибор таких не производит — ноль),
сверху — число кандидатов. И сверху вилка открыта ещё раз, на величину промахов
оси: recall 9/10 означает, что среди критериев без мерки ось МОЖЕТ не увидеть
кандидата той же природы, что §6. Это НЕ ноль.

## Исходы (инв. #17)

* `candidate` — у связанного § есть проба, не объявленная мерой НИ ОДНОГО критерия;
* `work` — § связаны, но каждую их пробу уже забрал другой критерий, либо проб нет:
  долг равен РАБОТЕ, а не строке объявления;
* `unmeasured` — ось не связала ни одного § (класс §6: связь смысловая);
* отказ всей переписи (`NotMeasured`, код 2): карточка не прочитана · цепь §-ов не
  найдена · реестр проб не ввезён · калибровочный набор ПУСТ (ноль кандидатов был
  бы зелен по построению) · ось потеряла НЕОБЪЯВЛЕННУЮ пару.

## Коды возврата

* **0** — кандидатов нет: остаток §50 есть РАБОТА, а не объявления.
* **1** — кандидаты НАЗВАНЫ поимённо (ширину каждого проверяет читатель).
* **2** — переписи НЕТ ВОВСЕ (`unmeasured`).

ADVISORY: только читает. Ни строки risk-логики, стоп-крана, аллокатора, живого
трека или `landing/**`; карточек не двигает (инв. #14).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)


class NotMeasured(RuntimeError):
    """Переписи нет вовсе: причина названа, нулём это не считается."""


#: Длина стема. Короче 4 — «test» и «testing» сливались бы с «текст»; длиннее —
#: «scenario»/«scenarios» и «tests»/«testing» перестают быть одним словом, и ось
#: теряет пару §37, подтверждённую калибровкой.
STEM = 4

#: Сколько общих стемов делают связь объявленной.
MIN_SHARED = 2

#: Стоп-слова. Перечень ОБЪЯВЛЕН и ПЕЧАТАЕТСЯ: это настройка оси, а не тайна.
#: Слова короче трёх символов выбрасываются и без него, а «apy» — нет, и это
#: несущая деталь: без трёхсимвольных слов §35 «Paper APY cleanup» давал бы один
#: общий стем вместо двух.
STOPWORDS = (
    "the", "and", "for", "все", "нет", "без", "как", "что", "для", "при",
    "есть", "его", "над", "под", "или", "это", "так",
)

#: Пары калибровки, которые ось НЕ воспроизводит, с ИЗМЕРЕННОЙ причиной.
#: Любой промах вне этого объявления — отказ переписи.
ALLOWED_MISSES = {
    "Выполнена диагностика текущей системы.":
        "§6 «Deliverable после Investigation» — общих стемов НОЛЬ: связь "
        "смысловая («диагностика выполнена» ↔ «что сдать после исследования»), "
        "и вербальная ось не увидит её ни при каком пороге",
    #: Промах ИЗМЕРЕН циклом #1290 тем же прибором `stems`, а не перенесён из
    #: ADR-1143: у пары с §13 «Transaction economics» общий стем РОВНО ОДИН
    #: (`econ`) при пороге MIN_SHARED=2, у пары с §14 «Учитывать round trip» —
    #: НОЛЬ. (ADR-1143 называл это «стемов НОЛЬ»; число иное, вывод тот же.)
    #: Поднять порог до 1 нельзя: он связал бы критерий с каждым §, где есть
    #: любое из четырёх слов, и ось перестала бы различать.
    "Реализован rebalance economics layer.":
        "§13 «Transaction economics» — общих стемов ОДИН (`econ`) при пороге 2; "
        "§14 «Учитывать round trip» — НОЛЬ. Связь смысловая: «rebalance "
        "economics layer» и «Transaction economics» суть одна вещь, не делящая "
        "двух слов, и вербальная ось не увидит её без потери различимости",
    #: Тот же замер цикла #1290 о своей собственной паре — объявление написано
    #: ПОСЛЕ замера, а не вместо него: стемы критерия `cio · gap · yiel · новы ·
    #: пока · поня` не пересекаются НИ ОДНИМ словом ни с §33 «Portfolio KPIs»
    #: (`kpis · port`), ни с §49 «Owner visibility» (`owne · visi`), ни с §36
    #: «Owner UI» (`owne`). Ноль общих стемов у ВСЕХ трёх названных пробой §-ов.
    "Новый CIO показывает понятный Yield Gap.":
        "§33 «Portfolio KPIs», §49 «Owner visibility», §36 «Owner UI» — общих "
        "стемов НОЛЬ у каждого: владелец назвал критерий ВЕЛИЧИНОЙ («Yield "
        "Gap»), а §-ы названы РАЗДЕЛАМИ («KPIs», «visibility»), и вербальная ось "
        "не увидит эту связь ни при каком пороге",
    #: Замер цикла #1291 тем же прибором `stems`, и он сделан ДО объявления:
    #: стемы критерия `aave · day · объя · прич · сост · теку` не пересекаются НИ
    #: ОДНИМ словом с заголовками §-ов, названных пробой, — §5 «Этап 1 — As-Is
    #: Investigation» и §6 «Deliverable после Investigation», — и, более того, ни
    #: с одним из ВСЕХ 52 §-ов цепи (максимум общих стемов по цепи = 0). Это тот
    #: же род промаха, что у §6 первой строки: владелец назвал критерий ПРЕДМЕТОМ
    #: («состояние Day 65», «причины Aave 39.7%»), а §-ы — ЭТАПАМИ работы.
    #: Объявление не ослабляет ось: оно переводит пару в её же ТРЕТИЙ исход
    #: («связь смысловая»), и кандидатом критерий от этого не становится.
    #: Замер цикла #1292 тем же прибором `stems`, и он сделан ДО объявления.
    #: Число здесь ДРУГОЕ, чем у соседей, и переписывать их «ноль» было бы
    #: ошибкой: стемы критерия `arch · targ · запи · утве` делят с §-ами цепи
    #: максимум ОДИН стем — `arch` с §45 «Architecture constraints» и `targ` с
    #: §8 «Разделить Target Allocation и Rebalancing», — при пороге
    #: MIN_SHARED=2. У §-ов, которые называет сама проба (§6 «Deliverable после
    #: Investigation», §46 «Минимальный proposed component map»), общих стемов
    #: НОЛЬ у каждого. Род промаха тот же, что у §6 первой строки: владелец
    #: назвал критерий ПРЕДМЕТОМ и его СОСТОЯНИЕМ («target architecture»,
    #: «утверждена и записана»), а §-ы — ЭТАПОМ СДАЧИ и КАРТОЙ КОМПОНЕНТОВ.
    #: Понизить порог до 1 нельзя: тогда критерий связался бы с §45 и §8, то
    #: есть ось перестала бы различать «та же вещь» от «то же слово».
    "Target architecture утверждена и записана.":
        "§6 «Deliverable после Investigation», §46 «Минимальный proposed "
        "component map» — общих стемов НОЛЬ у каждого; максимум по ВСЕЙ цепи "
        "из 52 §-ов — ОДИН (`arch` у §45, `targ` у §8) при пороге 2. Владелец "
        "назвал критерий ПРЕДМЕТОМ и СОСТОЯНИЕМ, а §-ы — ЭТАПОМ сдачи и картой "
        "компонентов, и вербальная ось не увидит эту связь без потери "
        "различимости",
    "Объяснено текущее состояние Day 65 и причины Aave 39.7%.":
        "§5 «Этап 1 — As-Is Investigation», §6 «Deliverable после "
        "Investigation» — общих стемов НОЛЬ у каждого, и НОЛЬ по всем 52 §-ам "
        "цепи: владелец назвал критерий ПРЕДМЕТОМ («состояние Day 65», «причины "
        "Aave 39.7%»), а §-ы — ЭТАПАМИ работы, и вербальная ось не увидит эту "
        "связь ни при каком пороге",
    #: Замер цикла #1294 тем же прибором `stems` — ПЕРЕМЕРЕН, а не перенесён из
    #: ADR-1147 (урок ADR-1074: соседское число переписывать нельзя). Пара была
    #: НЕОБЪЯВЛЕНА с доставки #1293, и из-за неё ось ОТКАЗЫВАЛА целиком (код 2,
    #: «ось ПОТЕРЯЛА необъявленную калибровочную пару 1 из 19»), то есть
    #: обязательная дешёвая дорога ADR-1133 была закрыта для КАЖДОГО цикла
    #: после #1293. Числа замера: стемы критерия `cio · cond · mark · port ·
    #: дока · неск · рабо · реал` делят с §-ами ВСЕЙ цепи из 52 максимум ОДИН
    #: стем (`port` у §33 «Portfolio KPIs» и §15 «Portfolio optimization
    #: objective», `рабо` у §21 «Частота работы», `реал` у §2 «Реальная
    #: проблема») при пороге MIN_SHARED=2. Понизить порог до 1 нельзя: критерий
    #: связался бы с четырьмя §-ами, из которых НИ ОДИН не про доказательство
    #: работы на разных условиях, — ось перестала бы различать «та же вещь» от
    #: «то же слово».
    "Реальная работа Portfolio CIO доказана на нескольких market conditions.":
        "максимум общих стемов по ВСЕЙ цепи из 52 §-ов — ОДИН (`port` у §33 и "
        "§15, `рабо` у §21, `реал` у §2) при пороге 2. Владелец назвал критерий "
        "УТВЕРЖДЕНИЕМ О ДОКАЗАННОСТИ («доказана на нескольких market "
        "conditions»), а §-ы — РАЗДЕЛАМИ предмета, и вербальная ось не увидит "
        "эту связь без потери различимости",
    #: Замер цикла #1294 тем же прибором `stems`, и он сделан ДО объявления.
    #: Число здесь ДРУГОЕ, чем у соседа выше, и переписывать его «один» было бы
    #: ровно уроком ADR-1074: стемы критерия `caus · root · зафи` не делят НИ
    #: ОДНОГО стема ни с одним из 52 заголовков цепи — максимум по цепи НОЛЬ.
    #: Причина измерима и названа: владелец назвал критерий АНГЛИЙСКИМ ТЕРМИНОМ
    #: («root cause») внутри русской фразы, а §-ы цепи названы по-русски либо
    #: другими английскими терминами; единственное место, где термин владельца
    #: встречается, — ТЕЛО §6, а ось связывает по ЗАГОЛОВКАМ. Понизить порог до
    #: 1 нельзя и бесполезно: при НУЛЕ общих стемов порог не меняет ничего.
    "Зафиксирован root cause.":
        "§6 «Deliverable после Investigation» — общих стемов НОЛЬ, и НОЛЬ по "
        "всем 52 §-ам цепи: термин владельца («root cause») живёт в ТЕЛЕ §6, а "
        "ось связывает по ЗАГОЛОВКАМ, и при нуле общих стемов порог не меняет "
        "ничего",
}


def _import_doors():
    """Ввезти ЕДИНСТВЕННЫЕ двери: население §50, цепь §-ов ТЗ, реестр проб.

    Своей копии ни у одной нет намеренно. Разойдись разбор §50 с тем, которым
    сводка выносит вердикты, — перепись отвечала бы про другое население.
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)
    try:
        import cio_dod_rollup as dod
    except Exception as exc:  # noqa: BLE001 — нечем измерить ≠ «кандидатов нет»
        raise NotMeasured(f"дверь населения §50 (cio_dod_rollup) не ввезена: "
                          f"{type(exc).__name__}: {exc}") from exc
    try:
        import cio_tz_section_census as tz
    except Exception as exc:  # noqa: BLE001
        raise NotMeasured(f"дверь цепи §-ов ТЗ (cio_tz_section_census) не ввезена: "
                          f"{type(exc).__name__}: {exc}") from exc
    try:
        from spa_core.monitoring import card_acceptance as ca
    except Exception as exc:  # noqa: BLE001
        raise NotMeasured(f"реестр проб (card_acceptance) не ввезён: "
                          f"{type(exc).__name__}: {exc}") from exc
    return _validate_doors((dod, tz, ca))


def _validate_doors(doors):
    """Сверить, что у каждой двери есть та функция, ради которой её ввезли.

    Проверка стои́т ЗДЕСЬ, а не в `_import_doors`, намеренно: иначе ВВЕЗЁННАЯ
    дверь судилась бы, а ПЕРЕДАННАЯ — нет, и сцена «прибор подан без двери
    разбора» была бы недостижима по построению (урок #1217: ни одна сцена не
    подавала прибор БЕЗ двери разбора).
    """
    dod, tz, ca = doors
    for mod, name in ((dod, "read_population"), (tz, "section_population")):
        if not hasattr(mod, name):
            raise NotMeasured(
                f"у двери {getattr(mod, '__name__', mod)!s} нет функции {name} — "
                f"разбор разошёлся с писателем, перепись НЕ ИЗМЕРЕНА")
    for name in ("PROBES", "probes_by_s50_criterion", "probes_by_s49_criterion"):
        if not hasattr(ca, name):
            raise NotMeasured(f"у реестра проб нет {name} — перепись НЕ ИЗМЕРЕНА")
    return dod, tz, ca


SECTION_REF_RE = re.compile(r"§\s?(\d{1,2})(?![\d.])")


def stems(text: str, *, stem: int = STEM,
          stopwords: "tuple[str, ...]" = STOPWORDS) -> set:
    """Стемы строки: слова длиной ≥3, не стоп-слова, обрезанные до ``stem``."""
    folded = unicodedata.normalize("NFKD", text or "").casefold()
    out = set()
    for word in re.split(r"[^0-9a-zа-яё]+", folded):
        if len(word) < 3 or word in stopwords:
            continue
        out.add(word[:stem])
    return out


def sections_named_by(doc: "str | None") -> set:
    """Номера §-ов, названные докстрингом пробы."""
    return {int(num) for num in SECTION_REF_RE.findall(doc or "")}


def link(criterion: str, sections, *, stem: int = STEM,
         min_shared: int = MIN_SHARED,
         stopwords: "tuple[str, ...]" = STOPWORDS) -> dict:
    """Связать критерий с §-ами ТЗ по ЗАГОЛОВКАМ. Самоссылка исключается.

    §, в чьём ТЕЛЕ лежит сама строка критерия, выбрасывается: критерий живёт в
    §50, и без этого исключения §50 побеждал бы ПО ПОСТРОЕНИЮ — сцена, чей
    ответ вычислен из самой проверяемой строки, тавтологична.
    """
    own = stems(criterion, stem=stem, stopwords=stopwords)
    linked, self_ref = [], []
    text = (criterion or "").strip()
    for entry in sections:
        if text and text in (entry.get("body") or ""):
            self_ref.append(entry["section"])
            continue
        shared = own & stems(entry.get("title") or "", stem=stem,
                             stopwords=stopwords)
        if len(shared) >= min_shared:
            linked.append({"section": entry["section"],
                           "title": entry.get("title") or "",
                           "shared": sorted(shared)})
    linked.sort(key=lambda row: (-len(row["shared"]), row["section"]))
    return {"linked": linked, "self_reference": sorted(self_ref)}


def calibrate(criteria, declared50, probes, sections, **axis) -> dict:
    """Проверить ось на парах, которые дерево уже знает.

    Калибровочная пара — критерий §50 с ОБЪЯВЛЕННОЙ мерой и §-ы, названные его
    пробой. Ось обязана связать критерий хотя бы с одним из них.
    """
    rows, misses, stale = [], [], []
    for criterion in criteria:
        names = declared50.get(criterion)
        if not names:
            continue
        probe_sections = set()
        for name in names:
            probe_sections |= sections_named_by(
                getattr(probes.get(name), "__doc__", None))
        if not probe_sections:
            # Проба не называет НИ ОДНОГО § — пары для калибровки нет, и считать
            # это промахом оси было бы претензией к чужому докстрингу.
            rows.append({"criterion": criterion, "probes": sorted(names),
                         "probe_sections": [], "hit": None,
                         "reason": "проба не называет § в докстринге — пары нет"})
            continue
        found = link(criterion, sections, **axis)["linked"]
        hit = sorted({row["section"] for row in found} & probe_sections)
        rows.append({"criterion": criterion, "probes": sorted(names),
                     "probe_sections": sorted(probe_sections),
                     "linked": [row["section"] for row in found],
                     "hit": hit})
        if hit:
            if criterion in ALLOWED_MISSES:
                stale.append(criterion)
        else:
            misses.append(criterion)

    pairs = [row for row in rows if row.get("hit") is not None]
    if not pairs:
        raise NotMeasured(
            "калибровочный набор ПУСТ: ни у одного критерия §50 мера не объявлена "
            "либо ни одна объявленная проба не называет § — ось не проверена ничем, "
            "а непроверенная ось дала бы «кандидатов нет» зелёным по построению")

    unexpected = [name for name in misses if name not in ALLOWED_MISSES]
    if unexpected:
        raise NotMeasured(
            "ось ПОТЕРЯЛА необъявленную калибровочную пару "
            f"({len(unexpected)} из {len(pairs)}): "
            + " · ".join(f"{name!r}" for name in unexpected)
            + ". Число кандидатов при потерянной паре есть ответ о поверхности, "
              "которой ось не видела (урок ADR-1074), поэтому оно НЕ ВЫДАЁТСЯ")

    return {"pairs": len(pairs), "reproduced": len(pairs) - len(misses),
            "misses": sorted(misses), "stale_declarations": sorted(stale),
            "rows": rows}


def census(repo_root: str = REPO_ROOT, *, ref: "str | None" = None,
           card_rel: "str | None" = None, doors=None, **axis) -> dict:
    """Перепись: у какого критерия §50 без мерки есть УЖЕ ЖИВАЯ проба предмета."""
    dod, tz, ca = (_validate_doors(doors) if doors is not None
                   else _import_doors())
    card = card_rel or getattr(dod, "CARD_REL")
    reference = ref if ref is not None else getattr(dod, "ORIGIN_REF")

    try:
        population = dod.read_population(repo_root, ref=reference, card_rel=card)
    except Exception as exc:  # noqa: BLE001 — любая причина называется, не глотается
        raise NotMeasured(f"население §50 НЕ ПРОЧИТАНО: "
                          f"{type(exc).__name__}: {exc}") from exc

    card_path = os.path.join(repo_root, card)
    try:
        with open(card_path, encoding="utf-8", errors="replace") as handle:
            card_text = handle.read()
    except OSError as exc:
        raise NotMeasured(f"карточка приказа {card_path} не прочитана: {exc}") from exc
    try:
        sections, naive = tz.section_population(card_text)
    except Exception as exc:  # noqa: BLE001
        raise NotMeasured(f"цепь §-ов ТЗ не прочитана: "
                          f"{type(exc).__name__}: {exc}") from exc

    probes = ca.PROBES
    declared50 = ca.probes_by_s50_criterion()
    declared49 = ca.probes_by_s49_criterion()
    claimed = set()
    for mapping in (declared50, declared49):
        for names in mapping.values():
            claimed.update(names)

    by_section = {}
    for name, func in probes.items():
        for number in sections_named_by(getattr(func, "__doc__", None)):
            by_section.setdefault(number, []).append(name)

    calibration = calibrate(population["criteria"], declared50, probes, sections,
                            **axis)

    rows = []
    for criterion in population["criteria"]:
        if declared50.get(criterion):
            continue
        found = link(criterion, sections, **axis)
        free, taken = {}, {}
        for entry in found["linked"]:
            for name in by_section.get(entry["section"], []):
                bucket = taken if name in claimed else free
                bucket.setdefault(name, []).append(entry["section"])
        if free:
            outcome, reason = "candidate", (
                "у связанного § есть проба, не объявленная мерой ни одного "
                "критерия — долг МОЖЕТ равняться строке объявления; ШИРИНУ "
                "совпадения прибор НЕ судит")
        elif found["linked"]:
            outcome, reason = "work", (
                "§ связаны, но свободной пробы у них нет (все забраны другими "
                "критериями либо проб нет вовсе) — долг равен РАБОТЕ")
        else:
            outcome, reason = "unmeasured", (
                "ось не связала ни одного § : общих стемов с заголовками меньше "
                f"{axis.get('min_shared', MIN_SHARED)} — связь может быть "
                "смысловой (класс §6 калибровки), и нулём это не считается")
        rows.append({"criterion": criterion, "outcome": outcome, "reason": reason,
                     "linked": found["linked"],
                     "self_reference": found["self_reference"],
                     "free_probes": {k: sorted(v) for k, v in sorted(free.items())},
                     "taken_probes": sorted(taken)})

    candidates = [row for row in rows if row["outcome"] == "candidate"]
    return {
        "repo_root": repo_root, "card_rel": card, "ref": reference,
        "card_sources": population.get("sources"),
        "comparison": population.get("comparison"),
        "sections": len(sections), "sections_naive": naive,
        "criteria_total": len(population["criteria"]),
        "criteria_with_measure": sum(1 for c in population["criteria"]
                                     if declared50.get(c)),
        "criteria_without_measure": len(rows),
        "axis": {"where": "ЗАГОЛОВОК § (тело НЕ ось — замер: 7 ложных из 10)",
                 "stem": axis.get("stem", STEM),
                 "min_shared": axis.get("min_shared", MIN_SHARED),
                 "stopwords": sorted(axis.get("stopwords", STOPWORDS))},
        "calibration": calibration,
        "rows": rows,
        "candidates": [row["criterion"] for row in candidates],
        "population_fork": {
            "lower": 0,
            "upper": len(candidates),
            "why": "снизу — кандидаты с ПОДТВЕРЖДЁННОЙ шириной, а ширину прибор не "
                   "судит ни у одного; сверху — все кандидаты. Вилка открыта ещё "
                   f"раз на промахи оси ({len(calibration['misses'])} из "
                   f"{calibration['pairs']} калибровочных пар): кандидат природы §6 "
                   "осью НЕ ВИДЕН, и это НЕ ноль",
        },
    }


_OUTCOME_MARK = {"candidate": "🔎 КАНДИДАТ", "work": "🛠 РАБОТА",
                 "unmeasured": "⚠️  НЕ ИЗМЕРЕНО"}


def render(report: dict) -> str:
    lines = [
        "перепись населения класса ADR-1133 — критерий §50 «мерки нет» ПРИ живой "
        "пробе предмета",
        f"  карточка: {report['card_rel']} (копии: "
        f"{', '.join(report.get('card_sources') or ['—'])})",
        f"  {report.get('comparison')}",
        f"  §-ов ТЗ в цепи: {report['sections']} (наивный греп дал бы "
        f"{report['sections_naive']})",
        f"  критериев §50: {report['criteria_total']} · мера объявлена у "
        f"{report['criteria_with_measure']} · без мерки "
        f"{report['criteria_without_measure']}",
        f"  ось: {report['axis']['where']}, стем {report['axis']['stem']}, общих "
        f"стемов ≥ {report['axis']['min_shared']}; стоп-слова: "
        f"{', '.join(report['axis']['stopwords'])}",
    ]
    cal = report["calibration"]
    lines.append(f"  КАЛИБРОВКА из дерева: пар {cal['pairs']} · воспроизведено "
                 f"{cal['reproduced']} · промахов {len(cal['misses'])}")
    for name in cal["misses"]:
        lines.append(f"     объявленный промах: {name!r} — {ALLOWED_MISSES[name]}")
    for name in cal["stale_declarations"]:
        lines.append(f"     ⚠️  объявление промаха УСТАРЕЛО: ось теперь связывает "
                     f"{name!r} — строку из ALLOWED_MISSES пора снять")
    lines.append("")
    for row in report["rows"]:
        lines.append(f"{_OUTCOME_MARK[row['outcome']]}: {row['criterion']}")
        if row["linked"]:
            shown = ", ".join(f"§{e['section']} «{e['title']}» {e['shared']}"
                              for e in row["linked"])
            lines.append(f"     §§ связаны: {shown}")
        if row["free_probes"]:
            lines.append(f"     НЕОБЪЯВЛЕННЫЕ пробы: {row['free_probes']}")
        if row["taken_probes"]:
            lines.append(f"     пробы §§ уже забраны другими критериями: "
                         f"{len(row['taken_probes'])}")
        lines.append(f"     {row['reason']}")
    fork = report["population_fork"]
    lines += [
        "",
        f"ИТОГ: кандидатов {fork['upper']} · население класса — ВИЛКА "
        f"{fork['lower']}…{fork['upper']}",
        f"  {fork['why']}",
        "НЕ ДОКЛАДЫВАЕТ: ШИРИНУ совпадения (проба называет тот же § ≠ проба "
        "спрашивает то же) · выполнен ли критерий (это scripts/cio_dod_rollup.py) · "
        "кандидатов, чья связь с § смысловая, а не вербальная",
        "ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, ни стоп-кран, ни "
        "аллокатор, ни живой трек, ни landing/, ни карточки им не трогаются",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="население класса ADR-1133: у какого критерия §50 «мерки нет» "
                    "при УЖЕ живой пробе его предмета")
    parser.add_argument("--repo-root", default=REPO_ROOT,
                        help="дерево, о котором отвечает перепись (умолчание — "
                             "дерево этого файла; выбор ПЕЧАТАЕТСЯ)")
    parser.add_argument("--ref", default=None,
                        help="ветка, с которой дочитывается вторая копия карточки")
    parser.add_argument("--json", action="store_true", help="машинный отчёт")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.repo_root)
    try:
        report = census(root, ref=args.ref)
    except NotMeasured as exc:
        payload = {"measured": False, "reason": str(exc), "repo_root": root}
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"❌ НЕ ИЗМЕРЕНО ({root}): {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=sorted))
    else:
        print(f"дерево: {root} (НАЗВАНО)")
        print(render(report))
    return 1 if report["candidates"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
