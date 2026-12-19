#!/usr/bin/env python3
"""scripts/dynamic_import_battery_census.py — НАСЕЛЕНИЕ ФОРМЫ «БАТАРЕЯ ВВОЗИТ ПРИБОР ДИНАМИЧЕСКИ».

# LLM_FORBIDDEN

Вопрос, на который отвечает прибор
----------------------------------
«Сколько батарей дерева ввозят свой прибор не оператором `import` и не
загрузчиком по пути, а ДИНАМИЧЕСКИ — точечным именем в СТРОКЕ?»

Откуда взят вопрос
------------------
Карточка `inbox-izmerit-naselenie-formy-batareya-vvozit` (ADR-1302, цикл
#1483). Правка направления файловой двери разрешила 13 из 41 неразобранной
позиции, и у разрешения была названная цена: шесть привязок «прибор × батарея»
снято. Пять снятий верны, ШЕСТОЕ — настоящая привязка, снятая ЧУЖОЙ слепотой:

    spa_core/monitoring/rule_second_copy_census.py
      × spa_core/tests/test_literal_neighbour_row_control.py

Батарея прибор ДЕЙСТВИТЕЛЬНО исполняет — через
`__import__("spa_core.monitoring.rule_second_copy_census", fromlist=["x"])`.
Ни `battery_bindings` (искала оператор `import`), ни дверь роли пути (ищет
литерал ПУТИ) об этой форме не задавали НИ ОДНОГО вопроса. До ADR-1302 пару
держал СЛУЧАЙНЫЙ третий исход по позиции, и слепота была замаскирована.

Почему перечисление ПО ИМЕНИ МЕТОДА мерой НЕ является
-----------------------------------------------------
Дословно урок ADR-1074: совпадение по имени зова даёт ЛОЖНУЮ поверхность —
`__import__("tempfile")` и `__import__("ast")` суть зовы той же формы и к
приборам отношения не имеют (замер 18.12: литеральных динамических зовов в
батареях **184**, из них на прибор поверхности — **17**). Поэтому прибор
спрашивает АРГУМЕНТ зова и сверяет его с `subject_keys(rel)` — ТОЙ ЖЕ дверью,
которой батареи и привязываются.

Замер 2026-12-18 (цикл #1484, вершина `82b15286a9`, поверхность
`spa_core/tests/_population_verdict_surface.py`, 137 приборов)
-------------------------------------------------------------
* пар «прибор × батарея» в форме — **10**;
* из них НЕ ПРИВЯЗАНА НИ ОДНОЙ дверью до ADR-1303 — **8** (известным членом
  карточка называла РОВНО ОДИН: проза заказа не есть замер). Число снято
  ДИФФЕРЕНЦИАЛЬНО — привязанных пар `753 → 761`, ушедших `0`, — потому что
  после правки эта ось отвечает нулём ПО ПОСТРОЕНИЮ: третья дверь сама и
  привязывает такую пару. Прибор печатает СТОЯЧЕЕ население формы (10), а не
  исторический долг;
* третий исход — **52** зова в **37** файлах (точечное имя не литерал).

То есть «известный член РОВНО ОДИН» было верно про то, что кто-то ЗАМЕТИЛ, и
неверно про население: семь пар той же формы не видел никто.

Коды возврата
-------------
* **0** — ЗАМЕР НУЛЯ: форма в поверхности не встретилась ни разу;
* **1** — население НАЗВАНО (пары перечислены поимённо);
* **2** — НЕ ИЗМЕРЕНО с названной причиной (поверхность не прочитана).
"""

from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

_REPO = pathlib.Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from spa_core.monitoring import known_member_probe_census as kmp  # noqa: E402
from spa_core.utils.observation import observed  # noqa: E402
from spa_core.tests import _population_verdict_surface as pvs  # noqa: E402

EXIT_ZERO = 0
EXIT_FOUND = 1
EXIT_UNMEASURED = 2


class Unmeasured(Exception):
    """Поверхность не прочитана — это НЕ «формы нет»."""


def surface_subjects(repo_root: pathlib.Path) -> tuple[list[str], str]:
    """Приборы поверхности — ВХОД меры, а не её умолчание (урок ADR-1219).

    Охват берётся у ЕДИНСТВЕННОГО объявления (`_population_verdict_surface`),
    а не перечисляется здесь заново: своя копия охвата не умеет состариться
    вместе с источником, и перепись хвалила бы охват, которого больше нет.
    """
    try:
        census = pvs.measure(str(repo_root))
    except Exception as exc:  # pragma: no cover - причина печатается
        raise Unmeasured(
            f"поверхность приборов НЕ ПРОЧИТАНА в {repo_root}: "
            f"{type(exc).__name__}: {exc}") from exc
    subjects = sorted({s.rel for s in census.subjects if s.outcome == pvs.IN_FORM})
    if not subjects:
        raise Unmeasured(
            f"поверхность приборов ПУСТА в {repo_root} — ноль здесь был бы "
            "свойством входа, а не дерева")
    return subjects, "spa_core/tests/_population_verdict_surface.py"


def measure(repo_root: pathlib.Path) -> dict:
    """Пары в форме, их сегодняшняя дверь и третий исход — одним проходом."""
    subjects, source = surface_subjects(repo_root)
    keymap: dict[str, set[str]] = {}
    for rel in subjects:
        for key in kmp.subject_keys(rel):
            keymap.setdefault(key, set()).add(rel)
    try:
        batteries = kmp.battery_files(repo_root)
    except kmp.Refused as exc:
        raise Unmeasured(str(exc)) from exc

    bound, unparsed = kmp.batteries_of(repo_root, subjects)
    labels, labels_why = _form_labels()
    rows: list[dict] = []
    third: list[dict] = []
    for battery in batteries:
        path = repo_root / battery
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            third.append({"battery": battery, "line": 0,
                          "why": f"НЕ РАЗОБРАН: {type(exc).__name__}: {exc}",
                          "form": _third_form(FORM_UNPARSED, labels, labels_why),
                          # Зова нет вовсе — спрашивать о его префиксе нечего,
                          # и ноль кандидатов здесь был бы ЛОЖНЫМ исключением.
                          "narrowing": no_call_narrowing(),
                          "leaf": no_call_leafing()})
            continue
        for site in kmp.dynamic_import_sites(tree):
            if site.outcome == kmp.DYN_UNMEASURED:
                leaf = _leafing(site, keymap)
                third.append({
                    "battery": battery, "line": site.lineno, "why": site.why,
                    "form": _third_form(getattr(site, "form", None), labels,
                                        labels_why),
                    "narrowing": _narrowing(site, keymap),
                    "leaf": leaf})
                # Имя, СОБРАННОЕ целиком из значения листа, есть настоящий ввоз
                # — ровно того же рода, что литерал в зове. Поэтому пара идёт в
                # `rows`, а не в отдельный отчёт: завести ей своё население
                # значило бы спросить «а привязана ли она» вторым местом.
                for rel in leaf["probers"]:
                    rows.append({
                        "prober": rel, "battery": battery,
                        "line": site.lineno, "outcome": kmp.DYN_BINDS,
                        "why": ("имя СОБРАНО из префикса и ЗНАЧЕНИЙ листа "
                                f"({leaf['src']}): {', '.join(leaf['names'])}"),
                        "via": kmp.VIA_LEAF,
                        "door_today": bound.get(rel, {}).get(battery)
                        or "НЕ ПРИВЯЗАНА",
                    })
                continue
            for rel in sorted(keymap.get(site.dotted or "", ())):
                rows.append({
                    "prober": rel, "battery": battery, "line": site.lineno,
                    "outcome": site.outcome, "why": site.why, "via": site.via,
                    "door_today": bound.get(rel, {}).get(battery) or "НЕ ПРИВЯЗАНА",
                })
    pairs = {(r["prober"], r["battery"]) for r in rows}
    unbound = {(r["prober"], r["battery"]) for r in rows
               if r["door_today"] == "НЕ ПРИВЯЗАНА"}
    return {
        "repo_root": str(repo_root), "surface_source": source,
        "subjects": len(subjects), "batteries": len(batteries),
        "rows": rows, "pairs": sorted(pairs), "unbound": sorted(unbound),
        "third": third, "unparsed_batteries": unparsed,
        # Ось РОДА названа отдельным значением: «ярлыки прочитаны у двери» и
        # «ярлыков нет» обязаны быть различимы у самого прибора, а не только в
        # каждой строке остатка.
        "form_axis": form_axis_verdict(labels_why)[0],
        "form_axis_measured": form_axis_verdict(labels_why)[1],
        # Ось СУЖЕНИЯ (ADR-1306) названа отдельным значением по той же причине,
        # что и ось рода: «префикс читается у двери» и «поля префикса у двери
        # нет» обязаны быть различимы у САМОГО прибора, а не только построчно.
        "prefix_axis": _prefix_axis(third),
        "prefix_axis_measured": all(
            narrowing_of(t)["ground"] != GROUND_NO_FIELD for t in third),
        # Ось ЛИСТА (ADR-1307) названа отдельным значением по той же причине,
        # что и две соседние: «значения читаются у двери» и «поля у двери нет»
        # обязаны быть различимы у САМОГО прибора, а не только построчно.
        "leaf_axis": _leaf_axis(third),
        "leaf_axis_measured": all(
            leaf_of(t)["ground"] != LEAF_NO_FIELD for t in third),
    }


def _axis_of(census: dict) -> str:
    """Вердикт оси ЛИСТА о себе — или НАЗВАННОЕ его отсутствие (ADR-1308).

    Второй жёсткий индекс того же предмета: отчёт доставал `census["leaf_axis"]`
    и у переписи, собранной зовущим без оси листа, падал тем же `KeyError`.
    Обе половины правки нужны порознь — сцена #1489 (`{"third": [...]}`) не
    несёт НИ вердикта у строк, НИ ключа оси, и починка одной половины оставила
    бы отчёт красным по другой.
    """
    axis = observed(census, "leaf_axis", kind=str)
    if axis is None:
        return ("НЕ ИЗМЕРЕНА: перепись не несёт ключа `leaf_axis` — её собрал "
                "зовущий, который оси ADR-1307 не знает")
    return axis


def _form_axis_of(census: dict) -> str:
    """Вердикт оси РОДА о себе — или НАЗВАННОЕ его отсутствие (ADR-1313).

    ТРЕТИЙ жёсткий индекс того же предмета, и он пережил ЧЕТЫРЕ прибора семьи
    (ADR-1309…1312): отчёт доставал `census["form_axis"]` напрямую, то есть у
    переписи, собранной зовущим без оси рода, умирал тем же `KeyError`, что
    предмет ADR-1308, — и уносил с собой ось СУЖЕНИЯ, печатаемую строкой ниже.

    Прибор ВТОРОЙ оси (`scripts/param_axis_index_census.py`, ADR-1310) эту
    позицию ВИДЕЛ и назвал `clean` с причиной «ключ ставят ВСЕ найденные
    производители» — ответ ВЕРНЫЙ о своём вопросе и мимо нужного: живой уликой
    ADR-1308 была перепись, собранная СЦЕНОЙ СОСЕДА, а сцену ни один обход
    производителей не перечисляет. «Все НАЙДЕННЫЕ» не есть «все».
    """
    axis = observed(census, "form_axis", kind=str)
    if axis is None:
        return ("НЕ ИЗМЕРЕНА: перепись не несёт ключа `form_axis` — её собрал "
                "зовущий, который оси ADR-1305 не знает")
    return axis


def _prefix_axis_of(census: dict) -> str:
    """Вердикт оси СУЖЕНИЯ о себе — или НАЗВАННОЕ его отсутствие (ADR-1313).

    У этой оси до ADR-1313 не было читателя ВООБЩЕ — ни теста, ни отчёта:
    `_prefix_axis()` клал строку в перепись, а `_narrowing_report()` печатал
    СВОЮ, другую — счёт «префикс НАЗВАН у N из M». Счёт и вердикт суть разные
    утверждения, и совпадение их смысла ничем не держалось: мутация, у которой
    `_prefix_axis` всегда отвечает «префикс ЧИТАЕТСЯ у двери», не красила НИ
    ОДНОЙ проверки — замер 19.12 по AST, 6024 файла, читателей НОЛЬ.
    """
    axis = observed(census, "prefix_axis", kind=str)
    if axis is None:
        return ("НЕ ИЗМЕРЕНА: перепись не несёт ключа `prefix_axis` — её собрал "
                "зовущий, который оси ADR-1306 не знает")
    return axis


def _leaf_axis(third: list[dict]) -> str:
    """Вердикт оси ЛИСТА о себе самой — из ЗНАЧЕНИЙ полей, а не из прозы."""
    blind = [t for t in third if leaf_of(t)["ground"] == LEAF_NO_FIELD]
    if blind:
        return (f"разрешение ЛИСТОМ НЕ ИЗМЕРЕНО у {len(blind)} зов(ов): у двери "
                "нет поля `leaf_values` — это НЕ «листа нет» и НЕ «не разрешили»")
    return "значения ЛИСТА ЧИТАЮТСЯ у двери как ЗНАЧЕНИЕ (ADR-1307)"


#: Род ОСТАТКА, который производит САМ прибор, а не дверь: файл не разобран —
#: зова нет вовсе, и спрашивать о его форме нечего.
FORM_UNPARSED = "unparsed_file"

#: Ярлык этого рода живёт здесь по той же причине, по какой остальные живут у
#: двери: его производит тот, кто его ЗНАЕТ.
_UNPARSED_LABEL = "файл НЕ РАЗОБРАН"


def _form_labels() -> tuple[dict[str, str], str]:
    """Ярлыки родов — У ДВЕРИ, и её отсутствие есть ТРЕТИЙ ИСХОД (ADR-1305).

    Прежде род остатка добывался ПОДСТРОКОЙ из текста причины, и иглы таблицы
    были набраны под написание, которое правка цикла #1485 сняла как избыточный
    повтор: 21 зов из 42 стал «род НЕ РАЗОБРАН прибором» МОЛЧА. Поэтому ярлыки
    читаются у двери, а «у двери нет поля рода» называется вслух — это НЕ
    «родов нет» и НЕ «род разобран».
    """
    labels = getattr(kmp, "FORM_LABELS", None)
    if not isinstance(labels, dict) or not labels:
        return {}, ("род НЕ ИЗМЕРЕН: у двери нет словаря `FORM_LABELS` — "
                    "выводить род подстрокой из причины значило бы вернуть "
                    "предмет ADR-1305")
    return dict(labels), ""


def form_axis_verdict(labels_why: str) -> tuple[str, bool]:
    """Вердикт оси РОДА о СЕБЕ САМОЙ: (строка, измерена ли) — ADR-1313.

    ОТДЕЛЬНАЯ дверь, а не выражение внутри `measure()`, и это несущая половина
    правки. Выражением вердикт можно было спросить ровно одним способом —
    прогоном по ЖИВОМУ дереву, где `FORM_LABELS` у двери есть ВСЕГДА, то есть
    `labels_why` пуст ВСЕГДА: ветка «ось НЕ ИЗМЕРЕНА» была НЕДОСТИЖИМА в любой
    сцене, и контроля у неё не могло быть ни одного. Замер 19.12 по AST (6024
    файла, НЕ РАЗОБРАНО 0) это подтвердил: читателей у `form_axis` и
    `form_axis_measured` — НОЛЬ, тогда как у обоих соседей (`prefix_axis_measured`,
    `leaf_axis_measured`) контроль ЕСТЬ. Дверь извлёк ещё автор ADR-1305 (цикл
    #1486) через восемь минут ПОСЛЕ своего пуша и умер, не доставив её; эта
    редакция кладёт её на ТЕКУЩУЮ вершину, не откатывая ADR-1306…1312.

    Исходов ДВА и они различимы (инв. #17): причина слепоты НАЗВАНА ⇒ ось НЕ
    ИЗМЕРЕНА · причины нет ⇒ ось ИЗМЕРЕНА и названа дверью. Третьего здесь нет
    по построению — `_form_labels()` уже свела всё незнание в ОДНУ причину.
    """
    return (labels_why or "род ЧИТАЕТСЯ у двери (ADR-1305)"), not labels_why


def _third_form(site_form: str | None, labels: dict[str, str],
                why_unmeasured: str) -> str:
    """Род остатка — ЧИТАЕТСЯ у двери как ЗНАЧЕНИЕ, а не выводится из прозы.

    Исходов ТРИ, и они различимы (инв. #17): род НАЗВАН · род НЕ ИЗМЕРЕН с
    названной причиной (у двери нет поля либо нет ярлыка) · род производит САМ
    прибор (`FORM_UNPARSED`: зова нет вовсе, спрашивать о его форме нечего).
    """
    if site_form == FORM_UNPARSED:
        return _UNPARSED_LABEL
    if why_unmeasured:
        return why_unmeasured
    if site_form is None:
        return ("род НЕ ИЗМЕРЕН: у зова двери нет поля `form` — выводить род "
                "подстрокой из причины значило бы вернуть предмет ADR-1305")
    label = labels.get(site_form)
    if label is None:
        return (f"род НЕ ИЗМЕРЕН: дверь назвала род {site_form!r}, а ярлыка у "
                "неё для него нет")
    return label


#: ОСНОВАНИЕ сужения — ПОЛЕ, а не подстрока собственной прозы. Первая редакция
#: этого читателя спрашивала у себя `"нет поля `prefix`" in why`, то есть
#: доставала основание ПОДСТРОКОЙ из текста, который сама же и печатает, —
#: дословно предмет ADR-1305 на шаг выше: правка формулировки снимала бы разбор
#: МОЛЧА, и ни один сторож этого не сказал бы.
GROUND_NAMED = "prefix_named"        #: префикс НАЗВАН — сужение измерено
GROUND_NO_LITERAL = "no_literal"     #: литерального начала нет (сказала ДВЕРЬ)
GROUND_NO_FIELD = "door_has_no_field"  #: у двери нет поля (говорит ЧИТАТЕЛЬ)
GROUND_NO_CALL = "no_call_at_all"    #: файл не разобран — зова нет вовсе
#: У САМОЙ СТРОКИ нет вердикта СУЖЕНИЯ (ADR-1309). Тот же род, что
#: `LEAF_NO_ROW` у оси листа, и по той же причине отдельный от
#: `GROUND_NO_FIELD`: там дверь спрошена и ответить не смогла, здесь её не
#: спрашивал НИКТО. ADR-1308 назвал этот жёсткий индекс своим долгом и чинить
#: его прицепом не стал; перепись класса (#1490) нашла у него 14 производителей
#: без оси за ОДИН ХОП, и долг закрыт тем же швом, что и у листа.
GROUND_NO_ROW = "row_has_no_verdict"


def _prefix_axis(third: list[dict]) -> str:
    """Вердикт оси сужения о себе самой — ОДНОЙ строкой, из ЗНАЧЕНИЙ полей."""
    blind = [t for t in third
             if narrowing_of(t)["ground"] == GROUND_NO_FIELD]
    if blind:
        return (f"сужение НЕ ИЗМЕРЕНО у {len(blind)} зов(ов): у двери нет поля "
                "`prefix` — это НЕ «начала нет» и НЕ «не сузили»")
    return "префикс ЧИТАЕТСЯ у двери как ЗНАЧЕНИЕ (ADR-1306)"


def excluded_by_prefix(third: list[dict]) -> list[dict]:
    """Остатки, ИЗМЕРЕННО не способные скрыть пару: под префиксом НЕТ приборов.

    Это единственное, что сужение вправе утверждать. Обратное направление
    («кандидат ровно один ⇒ он и ввезён») привязкой НЕ является — см.
    `known_member_probe_census.remainder_prefix`.
    """
    return [t for t in third
            if narrowing_of(t)["ground"] == GROUND_NAMED
            and not narrowing_of(t)["candidates"]]


#: Сколько кандидатов остаётся под префиксом — ЗНАЧЕНИЕ, а не вердикт. Ноль
#: здесь есть ИЗМЕРЕННОЕ исключение: прибор, не попадающий под префикс, этим
#: зовом ввезён быть не может. Любое ДРУГОЕ число — кандидаты, и НЕ привязка.
NARROW_UNMEASURED = None


def no_call_narrowing() -> dict:
    """Сужение у файла, который НЕ РАЗОБРАН: зова нет вовсе (ADR-1306).

    Отдельная дверь, а не словарь по месту: ноль кандидатов здесь был бы ЛОЖНЫМ
    исключением (зов, у которого был бы префикс, не существует), а своя копия
    формы стареет отдельно от `_narrowing` — и мутацию её рода не закрыла бы ни
    одна сцена, потому что собрать такой же словарь умеет и тест.
    """
    return {"prefix": None, "candidates": NARROW_UNMEASURED,
            "ground": GROUND_NO_CALL,
            "why": ("сужение НЕ ИЗМЕРЕНО: файл не разобран — зова, у которого "
                    "был бы префикс, нет")}


def narrowing_of(row: dict) -> dict:
    """ЕДИНСТВЕННАЯ дверь к вердикту СУЖЕНИЯ У СТРОКИ переписи (ADR-1309).

    Близнец `leaf_of` (ADR-1308) и написан по тому же предмету: читатель
    доставал вердикт индексом — `row["narrowing"]`, — а строку мог произвести
    зовущий, который оси сужения не знает вовсе. ADR-1308 назвал этот жёсткий
    индекс своим долгом вслух и чинить его прицепом НЕ СТАЛ (ADR-1278/1301),
    потому что население класса было НЕ ИЗМЕРЕНО. Перепись класса
    (`scripts/row_axis_index_census.py`, цикл #1490) его измерила: у этой оси
    **14** производителей строки БЕЗ поля `narrowing` за ОДИН ХОП — сцены
    `card_acceptance.py`, отдающие свой список в `resolved_by_leaf` и
    `excluded_by_leaf`. Сегодня они до читателя СУЖЕНИЯ не доходят (род
    `subject_latent`), поэтому долг и был назван долгом, а не падением; шов
    ставится тот же, что у листа, чтобы первый же новый читатель не превратил
    долг в `KeyError`.

    Отсутствие наблюдения обязано быть ОТДЕЛЬНЫМ значением, а не падением
    (инв. #17). Читает канонической дверью `observed`: ключа нет, значение
    `None` или оно не словарь — наблюдения НЕТ, и `or {}` склеило бы «вердикта
    нет» с «вердикт пуст».
    """
    verdict = observed(row, "narrowing", kind=dict)
    if verdict is None:
        return {"prefix": None, "candidates": NARROW_UNMEASURED,
                "ground": GROUND_NO_ROW,
                "why": ("сужение НЕ ИЗМЕРЕНО: у СТРОКИ переписи нет вердикта "
                        "сужения — её произвёл зовущий, который оси ADR-1306 "
                        "не знает; дверь при этом не спрошена ни разу")}
    return verdict


#: ЧЕМ разрешён зов остатка — ПОЛЕ, а не подстрока собственной прозы (урок
#: ADR-1305/1306, поймано на себе уже дважды). Родов ПЯТЬ, и они различимы.
LEAF_RESOLVED = "leaf_resolved"          #: значения НАЗВАНЫ, имена собраны
LEAF_NO_LEAF = "no_leaf"                 #: листа нет (сказала ДВЕРЬ)
LEAF_UNMEASURED = "values_unmeasured"    #: лист есть, значений нет (ДВЕРЬ)
LEAF_NO_FIELD = "door_has_no_field"      #: у двери нет поля (ЧИТАТЕЛЬ)
#: У САМОЙ СТРОКИ нет вердикта листа (ADR-1308). Это НЕ «у двери нет поля»:
#: там дверь спрошена и ответить не смогла, здесь её не спрашивал НИКТО —
#: строку произвёл зовущий, который оси листа не знает вовсе. Починки у двух
#: родов РАЗНЫЕ (научить дверь против научить производителя строки), и
#: склеить их значило бы послать починку не туда — ровно тот довод, которым
#: ADR-1307 держит свои четыре рода порознь.
LEAF_NO_ROW = "row_has_no_verdict"


def leaf_of(row: dict) -> dict:
    """ЕДИНСТВЕННАЯ дверь к вердикту листа У СТРОКИ переписи (ADR-1308).

    **Предмет.** Читатель отчёта доставал вердикт индексом — `row["leaf"]`, — и
    у строки, которую произвёл зовущий без оси листа, это НЕ третий исход, а
    `KeyError`: отчёт умирает целиком и уносит с собой ось СОСЕДА (ADR-1306),
    которая к листу отношения не имеет. Замер цикла #1489 на живом дереве:
    `test_remainder_prefix_narrowing.py::test_the_fork_line_prints_both_ends`
    строит сцену СВОЕЙ оси (поле `narrowing` есть, поля `leaf` нет) и краснел
    `KeyError: 'leaf'` — то есть ось ADR-1306 была уронена осью ADR-1307.

    Отсутствие наблюдения обязано быть ОТДЕЛЬНЫМ значением, а не падением
    (инв. #17): падение не есть ни «измерено», ни «измерено и равно нулю», ни
    «не измерено с названной причиной» — у него нет причины вовсе. Читает
    канонической дверью `observed` (`spa_core/utils/observation.py`): ключа
    нет, значение `None` или оно не словарь — наблюдения НЕТ, и подставлять
    сюда `or {}` значило бы склеить «вердикта нет» с «вердикт пуст».
    """
    verdict = observed(row, "leaf", kind=dict)
    if verdict is None:
        return {"names": [], "probers": [], "ground": LEAF_NO_ROW, "src": "",
                "why": ("разрешение ЛИСТОМ НЕ ИЗМЕРЕНО: у СТРОКИ переписи нет "
                        "вердикта листа — её произвёл зовущий, который оси "
                        "ADR-1307 не знает; дверь при этом не спрошена ни разу")}
    return verdict


def _leafing(site, keymap: dict) -> dict:
    """РАЗРЕШЕНИЕ зова ЗНАЧЕНИЕМ ЛИСТА (ADR-1307), а не мощностью набора.

    Сужение префиксом (ADR-1306) ограничивает кандидатов СВЕРХУ и привязкой не
    является ни при каком их числе. Разрешает зов только ЗНАЧЕНИЕ листа: полное
    имя собирается из `префикс + значение + хвост`, и лишь попав по нему в
    прибор поверхности, пара становится НАСТОЯЩЕЙ.

    **Неполный набор значений не даёт даже исключения** — дверь такого набора
    не отдаёт вовсе (`sequence_has_a_non_literal_element`), и читать её
    молчание как «кандидатов нет» значило бы снять привязку вердиктом, которого
    никто не мерил.

    Исходы ЧЕТЫРЕ (инв. #17): имена СОБРАНЫ · листа нет · значения НЕ ИЗМЕРЕНЫ ·
    у двери нет поля (это говорит ЧИТАТЕЛЬ, и это не то же самое, что «листа
    нет»: вернуть сюда подстроку из прозы значило бы вернуть предмет ADR-1305).
    """
    if not hasattr(site, "leaf_values") or not hasattr(site, "leaf_tail"):
        return {"names": [], "probers": [], "ground": LEAF_NO_FIELD, "src": "",
                "why": ("разрешение ЛИСТОМ НЕ ИЗМЕРЕНО: у зова двери нет поля "
                        "`leaf_values` — доставать значения из текста причины "
                        "значило бы вернуть предмет ADR-1305")}
    values = site.leaf_values
    if values is None:
        why = getattr(site, "leaf_values_why", "") or getattr(
            site, "leaf_why", "")
        ground = LEAF_UNMEASURED if getattr(site, "leaf_why", "") == "" \
            else LEAF_NO_LEAF
        return {"names": [], "probers": [], "ground": ground,
                "src": getattr(site, "leaf_src", ""),
                "why": why or "дверь не назвала причину"}
    prefix = getattr(site, "prefix", None)
    if prefix is None:
        return {"names": [], "probers": [], "ground": LEAF_UNMEASURED,
                "src": getattr(site, "leaf_src", ""),
                "why": ("значения листа НАЗВАНЫ, а литерального НАЧАЛА нет — "
                        "полного имени из них не собрать")}
    names = sorted(f"{prefix}{value}{site.leaf_tail}" for value in values)
    probers = sorted({rel for name in names for rel in keymap.get(name, ())})
    return {"names": names, "probers": probers, "ground": LEAF_RESOLVED,
            "src": getattr(site, "leaf_src", ""), "why": ""}


def resolved_by_leaf(third: list[dict]) -> list[dict]:
    """Зовы, чьё имя СОБРАНО целиком, и в нём есть прибор поверхности."""
    return [t for t in third
            if leaf_of(t)["ground"] == LEAF_RESOLVED and leaf_of(t)["probers"]]


def excluded_by_leaf(third: list[dict]) -> list[dict]:
    """Зовы, ИЗМЕРЕННО не способные скрыть пару: имена собраны, приборов нет.

    Это ВТОРОЕ снятие верхней границы и оно СИЛЬНЕЕ первого: префикс снимает
    зов, под началом которого нет ни одного прибора, а лист — зов, у которого
    известно КАЖДОЕ полное имя. Снятия не складываются вслепую: зов, снятый
    префиксом, снят и листом, и считать его дважды значило бы завысить работу.
    """
    return [t for t in third
            if leaf_of(t)["ground"] == LEAF_RESOLVED
            and not leaf_of(t)["probers"]]


def no_call_leafing() -> dict:
    """Разрешение листом у файла, который НЕ РАЗОБРАН: зова нет вовсе.

    Отдельная дверь по той же причине, что `no_call_narrowing`: пустой список
    имён здесь был бы ЛОЖНЫМ исключением — зова, у которого был бы лист, не
    существует, а «имён не собрано» читалось бы как «собрано и промахнулось».
    """
    return {"names": [], "probers": [], "ground": LEAF_NO_LEAF, "src": "",
            "why": ("разрешение ЛИСТОМ НЕ ИЗМЕРЕНО: файл не разобран — зова, у "
                    "которого был бы лист, нет")}


def _narrowing(site, keymap: dict) -> dict:
    """Сужение кандидатского набора ПРЕФИКСОМ остатка (ADR-1306).

    Исходов ЧЕТЫРЕ, и они различимы (инв. #17):

    * префикс НАЗВАН, кандидатов **0** — зов ИЗМЕРЕННО не может скрыть пару;
    * префикс НАЗВАН, кандидатов N — они перечислены, и привязкой это НЕ
      является даже при N = 1 (урок ADR-1299: «ровно один» есть кандидат, а не
      имя; объявить его привязкой значило бы ВЫДУМАТЬ находку);
    * литерального начала НЕТ — причина названа дверью, сужения нет;
    * у двери НЕТ ПОЛЯ `prefix` — причина названа ЧИТАТЕЛЕМ, и это не то же
      самое, что «начала нет»: вернуть сюда подстроку из прозы значило бы
      вернуть предмет ADR-1305 на новом месте.
    """
    if not hasattr(site, "prefix"):
        return {"prefix": None, "candidates": NARROW_UNMEASURED,
                "ground": GROUND_NO_FIELD,
                "why": ("сужение НЕ ИЗМЕРЕНО: у зова двери нет поля `prefix` — "
                        "доставать начало имени из текста причины значило бы "
                        "вернуть предмет ADR-1305")}
    prefix = site.prefix
    if prefix is None:
        return {"prefix": None, "candidates": NARROW_UNMEASURED,
                "ground": GROUND_NO_LITERAL,
                "why": (getattr(site, "prefix_why", "")
                        or "сужение НЕ ИЗМЕРЕНО: дверь не назвала причину")}
    hits = sorted({rel for key, rels in keymap.items()
                   if key.startswith(prefix) for rel in rels})
    return {"prefix": prefix, "candidates": hits,
            "ground": GROUND_NAMED, "why": ""}


def _leaf_report(census: dict) -> list[str]:
    """Что РАЗРЕШИЛ лист — и чем это отличается от сужения."""
    third = census["third"]
    resolved = [t for t in third if leaf_of(t)["ground"] == LEAF_RESOLVED]
    hit = resolved_by_leaf(third)
    missed = excluded_by_leaf(third)
    by_prefix = excluded_by_prefix(third)
    # Снятия НЕ складываются вслепую: зов, снятый префиксом, снят и листом.
    # Сложи их — и работа была бы завышена ровно на пересечение.
    removed = {(t["battery"], t["line"]) for t in by_prefix} | {
        (t["battery"], t["line"]) for t in missed}
    srcs: dict[str, int] = {}
    for item in resolved:
        srcs[leaf_of(item)["src"]] = 1 + srcs.get(leaf_of(item)["src"], 0)
    out = [
        f"      ось ЛИСТА (ADR-1307): {_axis_of(census)}",
        f"      имя СОБРАНО целиком у {len(resolved)} из {len(third)} зов(ов) "
        f"остатка — по источникам: "
        + (", ".join(f"{k or 'без источника'}={v}"
                     for k, v in sorted(srcs.items())) or "ни одного"),
        f"      ВЕРХНЯЯ ГРАНИЦА скрытых пар: {len(third)} → "
        f"{len(third) - len(removed)} — из них ПРЕФИКСОМ снято "
        f"{len(by_prefix)}, ЛИСТОМ ещё {len(removed) - len(by_prefix)} "
        "(пересечение НЕ сложено: зов, снятый префиксом, снят и листом)",
    ]
    for item in sorted(missed, key=lambda t: (t["battery"], t["line"])):
        out.append(f"      ⬜ ИМЯ СОБРАНО, ПРИБОРА НЕТ {item['battery']}:"
                   f"{item['line']} — {len(leaf_of(item)['names'])} имя/имён "
                   f"из `{leaf_of(item)['src']}`, ни одно не прибор поверхности")
    for item in sorted(hit, key=lambda t: (t["battery"], t["line"])):
        out.append(f"      🚨 РАЗРЕШЕНО ЛИСТОМ {item['battery']}:{item['line']}"
                   f" — приборы: {', '.join(leaf_of(item)['probers'])}")
    if not hit:
        out.append("      ЗАМЕР НУЛЯ по привязкам: ни одно собранное имя не "
                   "попало в прибор поверхности — это ИЗМЕРЕННЫЙ ноль, а не "
                   "«лист ничего не разрешает»")
    grounds: dict[str, int] = {}
    for item in third:
        grounds[leaf_of(item)["ground"]] = 1 + grounds.get(
            leaf_of(item)["ground"], 0)
    out.append("      по исходам листа: " + ", ".join(
        f"{k}={v}" for k, v in sorted(grounds.items())))
    out.append("      РАЗРЕШАЕТ ЗНАЧЕНИЕ, А НЕ МОЩНОСТЬ НАБОРА: ни одна строка "
               "выше не выведена из числа кандидатов под префиксом, и НЕПОЛНЫЙ "
               "набор значений не дал даже исключения")
    return out


def _narrowing_report(census: dict) -> list[str]:
    """Что сужение ИЗМЕРИЛО — и чего оно не утверждает ни при каком числе."""
    third = census["third"]
    excluded = excluded_by_prefix(third)
    named = [t for t in third if narrowing_of(t)["ground"] == GROUND_NAMED]
    unmeasured = [t for t in third
                  if narrowing_of(t)["ground"] != GROUND_NAMED]
    out = [
        # ВЕРДИКТ оси и СЧЁТ по ней — разные утверждения, и до ADR-1313 отчёт
        # печатал только счёт: произведённая `_prefix_axis()` строка не
        # доходила НИ ДО КОГО. Читается она ДВЕРЬЮ, потому что эту же функцию
        # зовут сцены соседей формой `{"third": [...]}` — переписью БЕЗ ключа
        # оси; жёсткий индекс убил бы их тем самым `KeyError`, который и есть
        # предмет ADR-1308.
        f"      ось СУЖЕНИЯ (ADR-1306): {_prefix_axis_of(census)}",
        f"      ось СУЖЕНИЯ — счёт: префикс НАЗВАН у {len(named)} из "
        f"{len(third)} зов(ов) остатка, сужение НЕ ИЗМЕРЕНО у {len(unmeasured)}",
        f"      ВЕРХНЯЯ ГРАНИЦА скрытых пар: {len(third)} → "
        f"{len(third) - len(excluded)} — {len(excluded)} зов(ов) под своим "
        "префиксом НЕ ДЕРЖАТ НИ ОДНОГО прибора поверхности, то есть скрыть "
        "пару не могут; снятие ИЗМЕРЕНО, а не предположено",
    ]
    for item in sorted(excluded, key=lambda t: (t["battery"], t["line"])):
        out.append(f"      ⬜ НЕ МОЖЕТ СКРЫТЬ ПАРУ {item['battery']}:"
                   f"{item['line']} — под `{narrowing_of(item)['prefix']}` "
                   "приборов поверхности нет")
    for item in sorted((t for t in named if narrowing_of(t)["candidates"]),
                       key=lambda t: (t["battery"], t["line"])):
        cands = narrowing_of(item)["candidates"]
        out.append(f"      ◻️ КАНДИДАТЫ {len(cands)} {item['battery']}:"
                   f"{item['line']} — под `{narrowing_of(item)['prefix']}`: "
                   f"{', '.join(cands[:3])}"
                   f"{' …' if len(cands) > 3 else ''}")
    out.extend(_leaf_report(census))
    out.append("      СУЗИТЬ — НЕ ЗНАЧИТ РАЗРЕШИТЬ: «под префиксом ровно один "
               "кандидат» привязкой НЕ является, и ни одна строка выше пар не "
               "добавила (урок ADR-1299 — ложное имя СНИМАЕТ настоящую привязку, "
               "а выдуманное её ПРИДУМЫВАЕТ)")
    for item in sorted(unmeasured, key=lambda t: (t["battery"], t["line"])):
        out.append(f"      [НЕ ИЗМЕРЕНО] {item['battery']}:{item['line']} — "
                   f"{narrowing_of(item)['why']}")
    return out


def report(census: dict) -> list[str]:
    out = [
        f"Батареи, ввозящие прибор ДИНАМИЧЕСКИ (дерево {census['repo_root']}):",
        f"  охват (ВЫБОР НАПЕЧАТАН): {census['surface_source']} — "
        f"приборов {census['subjects']}, батарей {census['batteries']}",
        f"  пар «прибор × батарея» в форме: {len(census['pairs'])} · "
        f"из них НЕ ПРИВЯЗАНЫ НИ ОДНОЙ дверью: {len(census['unbound'])}",
        "  (ноль здесь — следствие ТРЕТЬЕЙ двери, ADR-1303, а не отсутствие "
        "долга: цена слепоты мерена ДИФФЕРЕНЦИАЛЬНО против чистой вершины и "
        "названа в решении — 8 пар)",
        f"  из них имя добыто ОДНИМ ХОПОМ (ADR-1304): "
        f"{sum(1 for r in census['rows'] if r.get('via') == kmp.VIA_HOP)} зов(ов) — "
        "литерал лежал в МОДУЛЬНОЙ КОНСТАНТЕ, и «какой модуль ввезён» есть чем сказать",
        f"  из них имя СОБРАНО из ЗНАЧЕНИЙ ЛИСТА (ADR-1307): "
        f"{sum(1 for r in census['rows'] if r.get('via') == kmp.VIA_LEAF)} "
        "зов(ов) — префикс литерал, а значения листа перечислены источником "
        "итерации",
    ]
    for row in sorted(census["rows"], key=lambda r: (r["prober"], r["battery"], r["line"])):
        mark = "🚨" if row["door_today"] == "НЕ ПРИВЯЗАНА" else "✅"
        out.append(f"  {mark} {row['prober']} × {row['battery']}:{row['line']} — "
                   f"{row['outcome']} · дверь сегодня: {row['door_today']}")
    out.append(f"  [НЕ ИЗМЕРЕНО] {len(census['third'])} зов(ов) в "
               f"{len({t['battery'] for t in census['third']})} файл(ах): точечное имя "
               "НЕ ЛИТЕРАЛ — «ввоза нет» отсюда НЕ следует")
    forms: dict[str, int] = {}
    for item in census["third"]:
        forms[item.get("form", "род НЕ РАЗОБРАН прибором")] = 1 + forms.get(
            item.get("form", "род НЕ РАЗОБРАН прибором"), 0)
    for label, count in sorted(forms.items(), key=lambda kv: (-kv[1], kv[0])):
        out.append(f"      · {count} — {label}")
    out.append("      (долг НАЗВАН по родам, а не одним числом: ОДНО число "
               "неотличимо от «формы нет» и чинить его нечем)")
    out.append(f"      ось РОДА (ADR-1305): {_form_axis_of(census)}")
    out.extend(_narrowing_report(census))
    if not census["pairs"]:
        out.append("  ✅ ЗАМЕР НУЛЯ: формы нет ни у одной пары поверхности")
    out.append("— прибор только ЧИТАЕТ: ни дерева, ни карточек, ни data/ —")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево замера; умолчание — дерево прибора, и оно ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = pathlib.Path(args.repo_root).resolve() if args.repo_root else _REPO
    if args.repo_root is None:
        print(f"дерево НЕ НАЗВАНО — умолчание: {root} (ВЫБОР НАПЕЧАТАН)")
    try:
        census = measure(root)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}")
        return EXIT_UNMEASURED
    if args.json:
        print(json.dumps(census, ensure_ascii=False, indent=2, sort_keys=True))
    for line in report(census):
        print(line)
    return EXIT_FOUND if census["pairs"] else EXIT_ZERO


if __name__ == "__main__":
    raise SystemExit(main())
