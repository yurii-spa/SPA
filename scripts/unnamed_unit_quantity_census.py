#!/usr/bin/env python3
"""Население класса «величина БЕЗ единицы в ИМЕНИ мерке ADR-1213 невидима» (ADR-1217).

Прибор ADR-1213 (``scripts/one_predicate_axis_census.py``) ищет пару
«порог × величина» по СЕГМЕНТУ ИМЕНИ: единица обязана стоять в имени ключа
(``_s``, ``_usd``, ``_ms``, ``_pct`` …). Сегмент вместо подстроки — верное
решение (на подстроке ``capital_usd`` давал ложную пару ``turnover_usd ×
capital_usd``), но у него есть обратная сторона, названная вслух самим прибором
строкой «НЕ ДОКЛАДЫВАЕТ … величина, у которой единицы в ИМЕНИ нет вовсе»:
**такая величина мерке не видна ПО ПОСТРОЕНИЮ.**

Известный член класса найден замером 08.12 прямо в предмете ADR-1215 —
``scripts/bounded_countdown_probe.py::primitive_control``:

.. code-block:: python

    rows.append({"kind": kind, "work_s": work_s, "limit_s": limit_s,
                 "got": bool(got), "seconds": round(seconds, 6), …})

Строка несёт ключ ИСХОДА (``got``), ОБЪЯВЛЕННЫЙ порог с единицей (``limit_s``)
и ИЗМЕРЕННУЮ длину (``seconds``) — и ``unit_of("seconds")`` молчит, потому что
в словаре стоит ``_s`` с подчёркиванием. Класс там БЫЛ: ярлык ``honoured``
ставился по ответу ``got is False``, а длина (0.041739 … 0.089368 с при сроке
0.01 с, пересижено 10/10) не входила ни в один вердикт. Дверь закрыта осью
ADR-1215 — но закрыта она РУКАМИ читателя, а не находкой прибора.

Мерка и её ГРАНИЦЫ
------------------

**Единственная дверь разбора строки — ЧУЖАЯ.** Классификацию ключей
(«порог» · «величина» · «величина без единицы») прибор ВВОЗИТ у ADR-1213
(:func:`one_predicate_axis_census.row_split`), своей копии у него нет ни одной.
Разойдись копия — этот прибор мерил бы класс по СВОЕМУ определению порога, и
«величина мерке невидима» стало бы утверждением о его копии, а не о мерке
ADR-1213 (урок ADR-1174: род, сверенный сам с собой, есть тавтология).

**Предмет и верхняя граница — РАЗНЫЕ роды, и сливать их нельзя** (инв. #17).
Величина без единицы в имени бывает двух природ, и соизмеримость с порогом
читается из имени только у первой:

======================  ==============================================
род                     что это
======================  ==============================================
``unit_word_unlisted``  единица в имени ЕСТЬ, но в написании, которого
                        нет в словаре ``UNITS`` (``seconds`` против
                        ``_s``), И она ТА ЖЕ, что у порога строки.
                        Пара НАЗЫВАЕМА — это ПРЕДМЕТ, нижняя граница
``no_unit_word``        единицы в имени нет вовсе (``wall``, ``elapsed``,
                        ``age``). Соизмеримость из ИМЕНИ не читается
                        ничем — ВЕРХНЯЯ граница, а не находка
======================  ==============================================

**Словарь написаний НЕ расширяет словарь ADR-1213 и не трогает его ни байтом.**
Расширять ``UNITS`` в лоб запрещено замером: так ошиблись ТРИ редакции оси
ADR-1213 (поверхность 55 → 13 → 8, предмет 21 → 3 → 2). Здесь словарь живёт у
СВОЕГО прибора, печатается, и срабатывает ТОЛЬКО когда в той же строке стоит
ОБЪЯВЛЕННЫЙ порог ТОЙ ЖЕ единицы. Имя без единицы соизмеримо далеко не со
всяким порогом — поэтому «любой ключ без единицы» находкой не объявляется
никогда, и мерка не превращается в ту, которую первый же читатель отключит.

**КАЛИБРОВКА обязательна и идёт ДО замера.** Форма проверяется на ИЗВЕСТНОМ
ЧЛЕНЕ (``seconds × limit_s``) и на его ПОЧИНЕННОМ двойнике (``wall_s ×
limit_s`` — пару с единицей в имени ADR-1213 видит сам). Форма, теряющая
известного члена, класс не сужает, а ПОДМЕНЯЕТ (урок G1172 п. 5), поэтому
потеря калибровки есть **третий исход** (``calibration_lost``, код 2), а не
ноль: прибор, который «что-то нашёл», меркой себя не подтверждает.

Чего прибор НЕ говорит
----------------------

* ВЕРНО ли сравнение и осмысленна ли пара — он спрашивает, НАЗЫВАЕМА ли она;
* **население за границами охвата СПРАШИВАЕТСЯ входом** ``--surface-root``
  (ADR-1219): охват перестал быть константой, умолчание ПЕЧАТАЕТСЯ, и у
  КАЖДОГО корня печатается число ОСМОТРЕННЫХ файлов. Замер 09.12 по
  ``tests`` · ``spa_core/tests`` · ``scripts/tests`` · ``studio_shell`` ·
  ``landing``: предмет **0** при **3231** осмотренном файле, вилка **0…6**,
  щедрость границы 3 из 6, и ``landing`` — ТРЕТИЙ ИСХОД (``no_python_files``:
  корень есть, ``*.py`` в нём нет, и ноль находок там не замер). Прежняя
  редакция печатала у ``landing`` (0 файлов), ``scripts/tests`` (42) и
  ``studio_shell`` (14) ОДИН И ТОТ ЖЕ ноль;
* население за ОДНИМ хопом и ГЛУБЖЕ строки-литерала — по-прежнему НЕ ИЗМЕРЕНО,
  и нулём это не считается;
* население за помощником ГЛУБЖЕ строки-литерала: дверь ADR-1213 читает
  словарь-литерал, и величина, собранная по частям, вне поверхности;
* ДОЕЗЖАЕТ ли величина до вердикта — это ось 2 ADR-1216, и спрашивать её
  вторым местом значило бы развести два места для одного вопроса.

ADVISORY: прибор только ЧИТАЕТ. Ни risk-логики, ни стоп-крана, ни аллокатора,
ни живого трека, ни ``landing/``, ни карточек он не трогает.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Set, Tuple

_REPO = Path(__file__).resolve().parents[1]

#: Корни охвата. ОБЪЯВЛЕНЫ и ПЕЧАТАЮТСЯ — «предмет пуст» без охвата есть ответ
#: об охвате (ADR-1179). Те же, что у ADR-1213: класс живёт на его поверхности.
SURFACE_ROOTS: Tuple[str, ...] = ("scripts", "spa_core")

#: Написания единицы, которых в словаре `UNITS` прибора ADR-1213 НЕТ, —
#: сегмент имени → множество РАВНОСИЛЬНЫХ единиц этого словаря. Срабатывает
#: только при пороге ТОЙ ЖЕ единицы в ТОЙ ЖЕ строке (см. модульный докстринг).
UNIT_SPELLINGS: Dict[str, Tuple[str, ...]] = {
    "seconds": ("_s", "_sec"), "second": ("_s", "_sec"),
    "secs": ("_s", "_sec"), "sec": ("_s", "_sec"),
    "millis": ("_ms",), "milliseconds": ("_ms",), "millisecond": ("_ms",),
    "ms": ("_ms",),
    "usd": ("_usd",), "dollars": ("_usd",), "dollar": ("_usd",),
    "pct": ("_pct",), "percent": ("_pct",), "percentage": ("_pct",),
    "pp": ("_pp",),
    "hours": ("_h", "_hours"), "hour": ("_h", "_hours"),
    "hrs": ("_h", "_hours"), "hr": ("_h", "_hours"),
    "days": ("_days",), "day": ("_days",),
    "bytes": ("_bytes",), "byte": ("_bytes",),
    "chars": ("_chars",), "characters": ("_chars",), "char": ("_chars",),
    "mb": ("_mb",), "gb": ("_gb",), "kb": ("_kb",),
}

#: Роды величины без единицы в имени. Словарь объявлен ЗДЕСЬ и ввозится
#: читателями по имени: род, сверенный сам с собой, есть тавтология (ADR-1174).
NATURES: Tuple[str, ...] = ("unit_word_unlisted", "no_unit_word",
                            "derived_from_threshold")
_N_SPELLING, _N_NONE, _N_SCENE = NATURES

#: Природы третьего исхода — у ПРОИЗВОДИТЕЛЯ, не у читателя.
UNMEASURED_NATURES: Tuple[str, ...] = ("not_read", "not_parsed",
                                       "no_surface_root", "no_python_files",
                                       "door_absent", "calibration_lost")

VERDICTS: Tuple[str, ...] = ("UNNAMED_UNIT_FOUND", "UNNAMED_UNIT_NONE",
                             "UNNAMED_UNIT_UNMEASURED")
_V_FOUND, _V_NONE, _V_UNMEASURED = VERDICTS

EXIT_NONE, EXIT_FOUND, EXIT_UNMEASURED = 0, 1, 2

#: Известный член класса — калибровочный якорь. Форма, его теряющая, класс
#: ПОДМЕНЯЕТ, а не сужает (урок G1172 п. 5).
KNOWN_MEMBER_SCENE = (
    "LIMIT_S = 0.01\n"
    "\n"
    "def primitive_control(*, work_s: float, limit_s: float = LIMIT_S):\n"
    "    t0 = clock()\n"
    "    got = lock.acquire(True, limit_s)\n"
    "    seconds = clock() - t0\n"
    "    return {'work_s': work_s, 'limit_s': limit_s, 'got': bool(got),\n"
    "            'seconds': round(seconds, 6)}\n")

#: ПОЧИНЕННЫЙ двойник того же члена: единица стоит в имени, и пару видит сам
#: ADR-1213. Мерка, объявляющая находкой ЭТО, ошибается в сторону НАХОДКИ.
NAMED_UNIT_SCENE = KNOWN_MEMBER_SCENE.replace("seconds", "wall_s")


# ── ЕДИНСТВЕННАЯ дверь разбора — ВВЕЗЕНА у ADR-1213 ─────────────────────────

def load_door(repo_root: str | os.PathLike[str]):
    """Ввезти прибор ADR-1213 как ЕДИНСТВЕННУЮ дверь разбора строки.

    Своей копии классификации у этого прибора нет ни одной: разойдись она —
    класс мерился бы по ЧУЖОМУ определению порога (см. модульный докстринг).
    """
    path = os.path.join(str(repo_root), "scripts", "one_predicate_axis_census.py")
    spec = importlib.util.spec_from_file_location("_opac_for_unnamed_unit", path)
    if spec is None or spec.loader is None:
        return None, f"прибор ADR-1213 не ввезти из {path}"
    try:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except BaseException as exc:  # noqa: BLE001 — нечем измерить != «чисто»
        return None, f"прибор ADR-1213 не ввозится: {exc!r}"
    for door in ("row_split", "observation_rows", "unit_of", "is_threshold",
                 "module_numeric_constants", "params_with_declared_default"):
        if not callable(getattr(module, door, None)):
            return None, (f"у прибора ADR-1213 нет двери {door!r} — класс мерить "
                          "нечем, кроме своей копии, а копия расходится молча")
    return module, None


# ── словарь написаний ───────────────────────────────────────────────────────

def spelled_units(key: str) -> Tuple[str, ...]:
    """Единицы, НАЗВАННЫЕ в имени ключа написанием вне словаря ADR-1213.

    По СЕГМЕНТУ, а не по подстроке — ровно тот урок, которым ADR-1213 закрыл
    ложную пару ``turnover_usd × capital_usd``: подстрока ``ms`` живёт внутри
    ``terms``, ``items`` и ``params``, и соизмеримой величиной их не делает.
    """
    out: List[str] = []
    for segment in key.lower().strip("_").split("_"):
        for unit in UNIT_SPELLINGS.get(segment, ()):
            if unit not in out:
                out.append(unit)
    return tuple(out)


def nature_of(key: str, threshold_units: Set[str]) -> str:
    """Род величины без единицы в имени — ПРЕДМЕТ либо ВЕРХНЯЯ граница.

    Предметом имя становится, только если названная им единица ТА ЖЕ, что у
    ОБЪЯВЛЕННОГО порога той же строки: имя без единицы соизмеримо далеко не со
    всяким порогом, и «любой ключ без единицы» был бы меркой, которую первый же
    читатель отключит.
    """
    if set(spelled_units(key)) & threshold_units:
        return _N_SPELLING
    return _N_NONE


def derived_from(value: ast.expr, threshold_names: Set[str], door) -> Set[str]:
    """Пороги, НАЗВАННЫЕ в самом выражении величины.

    Это разделитель СЦЕНЫ и наблюдения, и он не выдуман: НАСТОЯЩАЯ величина
    мерится НЕЗАВИСИМО от порога (у известного члена — `round(seconds, 6)` от
    часов), а величина СЦЕНЫ выводится ИЗ порога, чтобы вынудить нужный исход
    (замер 08.12: `"seconds": limit_s * 20` у заглушки `_prim` в пробе
    приёмки). Величина, посчитанная ИЗ порога, не может из вердикта выпасть:
    она и есть этот вердикт, записанный числом.

    Упоминание спрашивается ЕДИНСТВЕННОЙ дверью ADR-1213
    (:func:`one_predicate_axis_census.mentions`), а не своим обходом.
    """
    return door.mentions(value, threshold_names)


# ── разбор ──────────────────────────────────────────────────────────────────

def analyse(tree: ast.AST, door) -> Dict[str, List[Dict[str, object]]]:
    """Находки ОДНОГО разобранного модуля, по родам.

    Строка идёт в счёт только когда в ней ЕСТЬ объявленный порог с единицей:
    без порога сравнивать нечего, и «величина невидима» было бы утверждением
    ни о чём.
    """
    consts = (door.module_numeric_constants(tree)
              if isinstance(tree, ast.Module) else set())
    declared_params = door.params_with_declared_default(tree, consts)
    subject: List[Dict[str, object]] = []
    band: List[Dict[str, object]] = []
    scene: List[Dict[str, object]] = []
    for items in door.observation_rows(tree):
        split = door.row_split(items, consts, declared_params)
        thresholds = split["thresholds"]
        if not thresholds:
            continue
        threshold_units = {unit for _, unit in thresholds}
        if split["quantities"]:
            # Пару этой строки ADR-1213 УЖЕ называет сам — класса здесь нет.
            # Судить такую строку значило бы объявить находкой видимое.
            if {unit for _, unit in split["quantities"]} & threshold_units:
                continue
        threshold_names = {name for name, _ in thresholds}
        outcome_keys = set(getattr(door, "OUTCOME_KEYS", ()))
        for key, _ in split["unitless"]:
            # Ключ ИСХОДА величиной не является ПО ПОСТРОЕНИЮ: он и делает
            # словарь СТРОКОЙ НАБЛЮДЕНИЯ (дверь ADR-1213 узнаёт строку по
            # нему). Считать `got`/`ok`/`status` величиной значило бы раздуть
            # ВЕРХНЮЮ границу тем, что никто и не собирался сравнивать.
            # Словарь ключей ВВЕЗЁН, а не набран здесь.
            if key in outcome_keys:
                continue
            named = sorted(derived_from(items[key], threshold_names, door))
            nature = _N_SCENE if named else nature_of(key, threshold_units)
            row = {"quantity": key, "nature": nature,
                   "thresholds": sorted(threshold_names),
                   "string_valued": looks_string_valued(items[key]),
                   "line": _line_of(items)}
            if nature == _N_SCENE:
                row["derived_from"] = named
                scene.append(row)
            elif nature == _N_SPELLING:
                subject.append(row)
            else:
                band.append(row)
    return {"subject": subject, "band": band, "scene": scene}


def looks_string_valued(expr: ast.expr) -> bool:
    """Выражение, у которого ЧИСЛА нет ни одного, а СТРОКА есть.

    Это НЕ «род значения» — род из AST не читается вовсе (значение может
    прийти из зова). Это ИЗМЕРИМАЯ щедрость ВЕРХНЕЙ границы: ключ, чьё
    выражение не содержит ни одного числа, величиной почти наверняка не
    является (`reason`, `error`, `invoked_by` замера 08.12), и считать его
    кандидатом — ошибаться в сторону НАХОДКИ. Число отсюда — НИЖНЯЯ граница
    щедрости, а не точная: зов, вернувший строку, этой меркой не виден.
    """
    has_str = has_num = False
    for node in ast.walk(expr):
        if isinstance(node, ast.JoinedStr):
            has_str = True
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                has_str = True
            elif isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                has_num = True
    return has_str and not has_num


def _line_of(items: Dict[str, ast.expr]) -> Optional[int]:
    """Строка исходника у любого значения ряда — чтобы находку можно было открыть."""
    for value in items.values():
        line = getattr(value, "lineno", None)
        if isinstance(line, int):
            return line
    return None


def python_files(root: str, surface_roots: Tuple[str, ...]) -> Iterator[str]:
    """Файлы охвата. Корень, которого НЕТ, — третий исход, а не пустота."""
    for rel in surface_roots:
        base = os.path.join(root, rel)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in sorted(dirnames)
                           if d not in {"__pycache__", "tests", ".git"}]
            for name in sorted(filenames):
                if name.endswith(".py"):
                    yield os.path.join(dirpath, name)


def scanned_per_root(root: str, surface_roots: Tuple[str, ...]
                     ) -> Dict[str, int]:
    """Сколько файлов ОСМОТРЕНО у каждого корня охвата.

    Без этого числа «находок нет» у корня, который СУЩЕСТВУЕТ и не несёт ни
    одного ``*.py``, читается РОВНО как у корня, осмотренного целиком, —
    «измерено и равно нулю» становится неотличимо от «мерить было нечего»
    (инв. #17). Замер 09.12: ``landing/`` даёт 0 файлов при 42 у
    ``scripts/tests/`` и 14 у ``studio_shell/``, и прежняя редакция прибора
    печатала у всех трёх ОДИН И ТОТ ЖЕ ноль.
    """
    out: Dict[str, int] = {}
    for rel in surface_roots:
        out[rel] = sum(1 for _ in python_files(root, (rel,)))
    return out


# ── калибровка ──────────────────────────────────────────────────────────────

def calibrate(door) -> Dict[str, object]:
    """Различает ли форма ИЗВЕСТНОГО члена и его ПОЧИНЕННОГО двойника.

    Два вопроса, и оба обязательны: мерка, не находящая известного члена, слепа;
    мерка, находящая починенный двойник, ошибается в сторону НАХОДКИ — и это
    выглядит как успех прибора (урок G1174 п. 4).
    """
    try:
        known = analyse(ast.parse(KNOWN_MEMBER_SCENE), door)
        named = analyse(ast.parse(NAMED_UNIT_SCENE), door)
    except BaseException as exc:  # noqa: BLE001
        return {"ok": False, "reason": f"сцены калибровки не разобраны: {exc!r}"}
    found = len(known["subject"])
    false_positive = len(named["subject"]) + len(named["band"])
    if found != 1:
        return {"ok": False, "found": found, "false_positive": false_positive,
                "reason": ("форма ТЕРЯЕТ известного члена `seconds × limit_s`: "
                           f"найдено {found} вместо 1 — класс она не сужает, а "
                           "ПОДМЕНЯЕТ (урок G1172 п. 5)")}
    if false_positive:
        return {"ok": False, "found": found, "false_positive": false_positive,
                "reason": ("форма объявила находкой ПОЧИНЕННЫЙ двойник "
                           "`wall_s × limit_s`, который ADR-1213 видит сам: "
                           "мерка ошибается в сторону НАХОДКИ")}
    return {"ok": True, "found": found, "false_positive": false_positive}


# ── вердикт ─────────────────────────────────────────────────────────────────

def verdict(root: str, surface_roots: Tuple[str, ...]
            ) -> Tuple[int, List[str], Dict[str, object]]:
    """Код возврата, строки отчёта и документ замера."""
    door, why = load_door(root)
    if door is None:
        doc: Dict[str, object] = {"verdict": _V_UNMEASURED, "tree": root,
                                  "surface_roots": list(surface_roots),
                                  "unmeasured": [{"nature": "door_absent",
                                                  "reason": why}],
                                  "subject": [], "band": [], "scene": [], "surface": []}
        return EXIT_UNMEASURED, report_lines(doc), doc

    cal = calibrate(door)
    if not cal.get("ok"):
        doc = {"verdict": _V_UNMEASURED, "tree": root,
               "surface_roots": list(surface_roots),
               "unmeasured": [{"nature": "calibration_lost",
                               "reason": str(cal.get("reason"))}],
               "calibration": cal, "subject": [], "band": [], "scene": [], "surface": []}
        return EXIT_UNMEASURED, report_lines(doc), doc

    roots_missing = [rel for rel in surface_roots
                     if not os.path.isdir(os.path.join(root, rel))]
    subject: List[Dict[str, object]] = []
    band: List[Dict[str, object]] = []
    scene: List[Dict[str, object]] = []
    surface: List[str] = []
    unmeasured: List[Dict[str, object]] = [
        {"nature": "no_surface_root", "reason": f"корня охвата нет: {rel}"}
        for rel in roots_missing]

    # Сколько файлов ОСМОТРЕНО у каждого корня. Корень, который СУЩЕСТВУЕТ и не
    # несёт ни одного `*.py`, — третий исход, а НЕ измеренный ноль (инв. #17).
    scanned = scanned_per_root(root, tuple(
        rel for rel in surface_roots if rel not in roots_missing))
    unmeasured.extend(
        {"nature": "no_python_files", "file": rel,
         "reason": (f"корень охвата {rel!r} существует и не несёт ни одного "
                    "*.py — мерить было НЕЧЕМ, и ноль находок здесь не замер")}
        for rel in surface_roots if scanned.get(rel) == 0)

    for path in python_files(root, surface_roots):
        rel = os.path.relpath(path, root)
        try:
            text = Path(path).read_text(encoding="utf-8")
        except BaseException as exc:  # noqa: BLE001
            unmeasured.append({"nature": "not_read", "file": rel,
                               "reason": repr(exc)})
            continue
        try:
            tree = ast.parse(text)
        except BaseException as exc:  # noqa: BLE001
            unmeasured.append({"nature": "not_parsed", "file": rel,
                               "reason": repr(exc)})
            continue
        got = analyse(tree, door)
        if got["subject"] or got["band"] or got["scene"]:
            surface.append(rel)
        for row in got["subject"]:
            subject.append(dict(row, file=rel))
        for row in got["band"]:
            band.append(dict(row, file=rel))
        for row in got["scene"]:
            scene.append(dict(row, file=rel))

    doc = {"verdict": _V_FOUND if subject else _V_NONE,
           "tree": root, "surface_roots": list(surface_roots),
           "scanned_per_root": scanned,
           "scanned_total": sum(scanned.values()),
           "calibration": cal, "subject": subject, "band": band,
           "scene": scene, "surface": surface, "unmeasured": unmeasured,
           "fork": [len(subject), len(subject) + len(band)]}
    if unmeasured:
        doc["verdict"] = _V_UNMEASURED
        return EXIT_UNMEASURED, report_lines(doc), doc
    return (EXIT_FOUND if subject else EXIT_NONE), report_lines(doc), doc


def report_lines(doc: Dict[str, object]) -> List[str]:
    """Отчёт читателю. Вилка печатается ДВУМЯ границами в СВОЕЙ строке."""
    subject = doc.get("subject") or []
    band = doc.get("band") or []
    unmeasured = doc.get("unmeasured") or []
    low, high = len(subject), len(subject) + len(band)
    lines = ["— величина БЕЗ единицы в ИМЕНИ: что мерке ADR-1213 невидимо (ADR-1217) —"]

    cal = doc.get("calibration") or {}
    if cal.get("ok"):
        lines.append("калибровка: известный член `seconds × limit_s` НАЙДЕН (1), "
                     "починенный двойник `wall_s × limit_s` НЕ назван (0)")
        lines.append("   ✅ форма РАЗЛИЧАЕТ: известного члена не теряет и видимое "
                     "находкой не объявляет")
    else:
        lines.append(f"   ❌ КАЛИБРОВКА ПОТЕРЯНА: {cal.get('reason')}")

    scanned = doc.get("scanned_per_root") or {}
    chosen = doc.get("surface_roots") or []
    shown = " · ".join(f"{rel} ({scanned[rel]} файл.)" if rel in scanned else rel
                       for rel in chosen)
    default = tuple(chosen) == SURFACE_ROOTS
    lines.append("охват ОБЪЯВЛЕН и НАПЕЧАТАН: " + shown
                 + f" (дерево {doc.get('tree')}; "
                 + ("УМОЛЧАНИЕ" if default else "НАЗВАН входом --surface-root")
                 + ")")
    lines.append(f"ОСМОТРЕНО файлов ВСЕГО: {doc.get('scanned_total', 0)} — без "
                 "этого числа «находок нет» у корня без питоновых файлов "
                 "читается как замер (инв. #17)")
    lines.append(f"поверхность (модулей, несущих величину без единицы рядом с "
                 f"ОБЪЯВЛЕННЫМ порогом): {len(doc.get('surface') or [])}")
    lines.append(f"ПРЕДМЕТ (единица в имени ЕСТЬ, написания нет в словаре "
                 f"ADR-1213): {low}")
    for row in subject:
        lines.append(f"  ПРЕДМЕТ {row.get('file')}: «{row.get('quantity')}» против "
                     f"порога {', '.join(row.get('thresholds') or [])} "
                     f"(строка {row.get('line')})")
    scene = doc.get("scene") or []
    lines.append(f"СЦЕНА, НЕ НАБЛЮДЕНИЕ (величина выведена ИЗ порога — из вердикта "
                 f"выпасть не может): {len(scene)} — НЕ находка и НЕ граница")
    for row in scene:
        lines.append(f"  СЦЕНА {row.get('file')}: «{row.get('quantity')}» = "
                     f"выражение от {', '.join(row.get('derived_from') or [])} "
                     f"(строка {row.get('line')})")
    lines.append(f"ВЕРХНЯЯ ГРАНИЦА (единицы в имени нет ВОВСЕ — соизмеримость из "
                 f"имени не читается ничем): {len(band)}")
    for row in band[:12]:
        lines.append(f"  ГРАНИЦА {row.get('file')}: «{row.get('quantity')}» против "
                     f"порога {', '.join(row.get('thresholds') or [])} "
                     f"(строка {row.get('line')})")
    if len(band) > 12:
        lines.append(f"  … и ещё {len(band) - 12} — полный перечень в `--json`")
    lines.append(f"НАСЕЛЕНИЕ КЛАССА — ВИЛКА {low}…{high}: снизу пары НАЗЫВАЕМЫЕ, "
                 "сверху — вместе с теми, чью соизмеримость из имени не прочитать")
    strings = sum(1 for row in band if row.get("string_valued"))
    lines.append(f"ЩЕДРОСТЬ ВЕРХНЕЙ ГРАНИЦЫ ИЗМЕРЕНА: у {strings} из {len(band)} "
                 "кандидатов границы в выражении НЕТ НИ ОДНОГО числа, а строка есть — "
                 "величиной они почти наверняка не являются. Это НИЖНЯЯ граница "
                 "щедрости: зов, вернувший строку, этой мерке не виден")
    if unmeasured:
        lines.append(f"НЕ ИЗМЕРЕНО: {len(unmeasured)} — нулём это не считается "
                     "(инв. #17)")
        for row in unmeasured[:8]:
            lines.append(f"  [{row.get('nature')}] {row.get('file', '')} "
                         f"{row.get('reason')}")
    else:
        lines.append("НЕ ИЗМЕРЕНО: 0 — это ИЗМЕРЕННЫЙ ноль по объявленному охвату")
    lines.append("НЕ ДОКЛАДЫВАЕТ: ОСМЫСЛЕННОСТЬ пары (прибор спрашивает, НАЗЫВАЕМА "
                 "ли она) · величину, собранную за помощником ГЛУБЖЕ "
                 "строки-литерала · население за ОДНИМ хопом · доезжает ли "
                 "величина до вердикта (это ось 2 ADR-1216, и второе место для "
                 "одного вопроса расходится молча). Охват БОЛЬШЕ не граница "
                 "молчания: он ВХОД `--surface-root` (ADR-1219), и замер 09.12 по "
                 "`tests` · `spa_core/tests` · `scripts/tests` · `studio_shell` · "
                 "`landing` дал предмет 0 при 3231 осмотренном файле, вилку 0…6 и "
                 "`landing` третьим исходом")
    lines.append("ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, ни стоп-кран, ни "
                 "аллокатор, ни живой трек, ни landing/, ни карточки им не трогаются")
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=str(_REPO),
                        help="дерево замера (умолчание ПЕЧАТАЕТСЯ)")
    parser.add_argument("--json", action="store_true", help="документ замера")
    parser.add_argument("--surface-root", action="append", metavar="REL",
                        help="корень охвата (можно несколько); умолчание — "
                             + " ".join(SURFACE_ROOTS) + ", и оно ПЕЧАТАЕТСЯ")
    args = parser.parse_args(argv)
    root = os.path.abspath(args.repo_root)
    if not os.path.isdir(root):
        print(f"НЕ ИЗМЕРЕНО: дерева нет: {root}", file=sys.stderr)
        return EXIT_UNMEASURED
    roots = tuple(args.surface_root) if args.surface_root else SURFACE_ROOTS
    code, lines, doc = verdict(root, roots)
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    else:
        for line in lines:
            print(line)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
