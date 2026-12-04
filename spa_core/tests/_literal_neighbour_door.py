"""Прибор класса «ЛИТЕРАЛ СОСЕДА в тесте ЖИВОГО замера» — заказ G907 п. 2.

**Предмет.** Шаг переписи (`spa_core/monitoring/rule_second_copy_census.py`,
ряд `UNMEASURED_*_POPULATION`) сверяет население, ОБЪЯВЛЕННОЕ соседом, со
СВОИМ обходом дерева и при расхождении отказывает fail-CLOSED. Это верное
поведение. Тест, подающий такому шагу соседа ЛИТЕРАЛОМ и ЖИВОЙ корень дерева,
держит снимок населения на день своего написания — и краснеет, когда дерево
дорастает до другого числа. Причина в РОСТЕ ДЕРЕВА, а не в коде.

Замер #1029 (ADR-916): так покраснели ЧЕТЫРЕ имени
``test_document_field_reader.py`` в ТРЁХ разных формах (``AssertionError``
«47 против 26», затем ``KeyError: 'resolved_by_document_step'`` и
``KeyError: 'blind'`` — у отказавшего шага этих ключей нет ВОВСЕ), а пятое имя
того же файла было **ЗЕЛЁНО** на том же отказе, читая поле из ШАПКИ. Это
родня литеральной даты (`.claude/rules/deployment.md`, § «Время в тестах»),
литерального pid (§ «Личность процесса») и счётного потолка (ADR-912): число
живёт в тесте и ни с чем не сверяется, поэтому устаревает МОЛЧА.

**Почему «красен сегодня» мерой класса НЕ ЯВЛЯЕТСЯ** (дословно ADR-897):
литерал, ещё не отъехавший от населения дерева, зелен — и остаётся бомбой.
Поэтому прибор меряет ДИФФЕРЕНЦИАЛЬНО.

**Две сцены, и разница между ними — РОСТ ДЕРЕВА.**

* ``base``  — дерево как есть;
* ``grown`` — в дерево добавлен ОДИН файл со сценой открытого счётчика
  (:data:`SCENE_SOURCE`), который первый шаг цепочки считает ещё одним
  счётчиком, и который уезжает полем, никем не прочитанным, — то есть
  проходит воронку шагов как «неразрешённый».

**Почему перебирается ДЕРЕВО, а не ОБЪЯВЛЕНИЕ соседа.** Сдвиг объявления
ломает и литерал, и паритет: тест, собирающий соседа у ПРОИЗВОДИТЕЛЯ
(лечение ADR-916), краснел бы наравне с бомбой, и прибор мерил бы «зависит
ли вердикт от равенства двух чисел» вместо «устаревает ли число молча». Рост
дерева разделяет их по построению: паритетный тест пересчитывает объявление
тем же обходом и остаётся зелёным, литеральный — краснеет. Это ровно та
авария, которая случилась в #1029, воспроизведённая на один шаг вперёд.

**Канарейка прозрачности сцены — ДО сцен** (урок ADR-898: прибор, возмущающий
не то, что собирался, отвечает о СЕБЕ). Прибор сам зовёт первый шаг цепочки на
обоих деревьях и требует, чтобы население РАЗОШЛОСЬ. Не разошлось ⇒ ответа о
классе НЕ ВЫДАЁТСЯ (``unmeasured``), а кандидаты печатаются как кандидаты.

**Три исхода различимы** (инв. #17): член класса · не член · НЕ ИЗМЕРЕН с
названной причиной. Файл, который не прочитан или не разобран, членом не
является и «чистым» не считается.

**Мерить и переход в ``skipped``** (урок #465): в дифференциальном замере
такой тест не краснеет и не проходит — он ИСЧЕЗАЕТ, и глазами это читается
как «всё в порядке».

Прибор только ЧИТАЕТ дерево замера и НИЧЕГО не чинит. Сцену он пишет в
УКАЗАННОЕ одноразовое дерево и снимает её за собой; дерево доставки под
прибор не отдаётся (`.claude/rules/deployment.md`, § «Байты, которые не
являются кодом», п. 1).

Команды::

    python3 -m spa_core.tests._literal_neighbour_door --surface
    python3 -m spa_core.tests._literal_neighbour_door --canary --tree-root <дерево>
    python3 -m spa_core.tests._literal_neighbour_door --differential --tree-root <дерево>
    python3 -m spa_core.tests._literal_neighbour_door --surface-tact <объявление>
    python3 -m spa_core.tests._literal_neighbour_door --declare-surface <объявление>

Коды возврата: 0 — измерено · 1 — найдены члены класса (или ПОВЕРХНОСТЬ
разошлась с объявлением) · 2 — НЕ ИЗМЕРЕНО с названной причиной.

**ТАКТ прибора принадлежит ПОВЕРХНОСТИ, а не календарю** (ADR-920, заказ G908
п. 6). Дешёвая половина (`--surface`, обход AST) стои́т 24.6 с против ≈23 мин у
дифференциала — в ≈56 раз меньше, — поэтому её перемеряет САМ сторож объявления
(`test_literal_neighbour_class_ratchet.py::SurfaceTactTest`) на каждом прогоне, и
расхождение поверхности есть НАЗВАННЫЙ третий исход. Календарный такт отвергнут
замером: за 30 дней до 04.11 в набор пришло 359 новых тест-файлов при 4
площадках поверхности, то есть такт периода P либо пропускает рост на P−1 дней,
либо платит 23 мин за наблюдение, в котором ничего не двинулось.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# --------------------------------------------------------------------------- #
# Объявления
# --------------------------------------------------------------------------- #

#: Каталог, в котором ищется поверхность. ``glob``, не ``rglob`` — тот же
#: охват, каким мерят себя храповики набора (замер охвата, не выбор прибора).
CANON_TEST_DIR = "spa_core/tests"

#: Ключ и значение, которыми сосед объявляет себя ИЗМЕРЕННЫМ.
NEIGHBOUR_STATUS_KEY = "status"
NEIGHBOUR_MEASURED = "MEASURED"

#: Куда прибор кладёт сцену роста. Каталог — один из обходимых переписью
#: (``OPEN_COUNTER_DIRS``); имя говорит, что это сцена прибора.
GROWN_REL = "spa_core/monitoring/_literal_neighbour_grown_scene.py"

#: Сцена роста: ОДИН открытый счётчик класса, которого никто не объявлял,
#: уехавший полем документа, и зовущий, который этого поля НЕ ЧИТАЕТ.
#: Форма дословно та, которую ищет ``_counter_target_key`` (``form_get``).
SCENE_SOURCE = '''"""Сцена прибора `_literal_neighbour_door` — РОСТ ДЕРЕВА на один счётчик.

Файл существует только внутри дифференциального замера и снимается за ним.
Ни один рантайм его не импортирует; он здесь ради того, чтобы перепись
нашла на один открытый счётчик больше.
"""

from __future__ import annotations


def writer(rows):
    counts = {}
    for row in rows:
        cls = str(row.get("reach"))
        counts[cls] = counts.get(cls, 0) + 1
    return {"grown_scene_counts": counts}


def caller(rows):
    doc = writer(rows)
    return len(doc)
'''

#: Сцены роста РЯДА: шаг → исходник. Общая сцена :data:`SCENE_SOURCE` сдвигает
#: население ПЕРВОГО шага воронки, и замер #1335 назвал цену этого вслух: из
#: пятнадцати шагов ряда бомба краснела у ШЕСТИ, а у шести оставалась зелёной —
#: «рост до ЭТОГО шага не доходит», то есть «членов 0» о них было НЕ ИЗМЕРЕНО.
#: Шагу, чьё население общая сцена не сдвигает, нужна СВОЯ сцена, меняющая его
#: СОБСТВЕННЫЙ обход.
#:
#: **Форма каждой сцены взята у ОБЪЯВЛЕННОГО материала самого шага, а не
#: выдумана** — иначе сцена доказывала бы чужое правило: сцена шага обязана
#: попасть именно в его население, и адрес формы назван в докстринге сцены.
ROW_SCENE_SOURCES = {
    "bound": '''"""Сцена роста прибора `_literal_neighbour_door` — шаг BOUND.

Форма взята у ОБЪЯВЛЕННОГО материала самого шага
(`test_bound_name_step.py::test_subscript_read_bound_and_split_is_resolved`):
счётчик уезжает ПОЛЕМ документа, зовущий поля НЕ читает, а читатель стоит в
ТРЕТЬЕЙ области и СВЯЗЫВАЕТ прочитанное именем. Файл живёт только внутри
дифференциального замера и снимается за ним.
"""

REACH_LIVE = "live"


def bound_scene_writer(rows):
    counts = {}
    for row in rows:
        cls = str(row.get("reach"))
        counts[cls] = counts.get(cls, 0) + 1
    return {"bound_scene": counts}


def bound_scene_caller(rows):
    doc = bound_scene_writer(rows)
    return len(doc)


def bound_scene_reader(doc):
    c = doc["bound_scene"]
    return c[REACH_LIVE] > 0
''',
    "tail": '''"""Сцена роста прибора `_literal_neighbour_door` — шаг TAIL.

Форма взята у ОБЪЯВЛЕННОГО материала самого шага
(`test_defensive_tail_binding.py::test_subscript_read_behind_a_tail_is_resolved`):
чтение стои́т ЗА ЗАЩИТНЫМ ХВОСТОМ `or {}`, поэтому шаг по связанному имени
отказывает `or_tail` и население достаётся шагу за хвост. Файл живёт только
внутри дифференциального замера и снимается за ним.
"""

REACH_LIVE = "live"


def tail_scene_writer(rows):
    counts = {}
    for row in rows:
        cls = str(row.get("reach"))
        counts[cls] = counts.get(cls, 0) + 1
    return {"tail_scene": counts}


def tail_scene_caller(rows):
    doc = tail_scene_writer(rows)
    return len(doc)


def tail_scene_reader(doc):
    c = doc["tail_scene"] or {}
    return c[REACH_LIVE] > 0
''',
    "loop": '''"""Сцена роста прибора `_literal_neighbour_door` — шаг LOOP.

Форма взята у ОБЪЯВЛЕННОГО материала самого шага
(`rule_second_copy_census.LOOP_KEY_CONTROL_SOURCE`, счётчик `beta`): ключ
записи НЕРАЗРЕШИМ в точке чтения, а читатель пробегает ОБЪЯВЛЕННЫЙ ПЕРЕЧЕНЬ
модуля — класс назван, но не там, где читают. Файл живёт только внутри
дифференциального замера и снимается за ним.
"""

LOOP_SCENE_KEYS = ("p", "q")


def loop_scene_writer(rows):
    counts = {}
    for row in rows:
        counts[row["cls"]] = counts.get(row["cls"], 0) + 1
    return {"loop_scene": counts}


def loop_scene_caller(rows):
    doc = loop_scene_writer(rows)
    return len(doc)


def loop_scene_reader(doc):
    c = doc["loop_scene"] or {}
    out = []
    for k in LOOP_SCENE_KEYS:
        out.append(c.get(k, 0))
    return out
''',
    "kind": '''"""Сцена роста прибора `_literal_neighbour_door` — шаг KIND.

Форма взята у ОБЪЯВЛЕННОГО материала самого шага
(`rule_second_copy_census.KIND_BINDING_CONTROL_SOURCE`, пара
`callee`/`caller`): накопитель приходит АРГУМЕНТОМ, поэтому форму вреда у
писателя сосед оставляет третьим исходом «род не измерен», а род доказывает
само СВЯЗЫВАНИЕ у зовущего. Файл живёт только внутри дифференциального
замера и снимается за ним.
"""

KIND_SCENE_VERDICTS = ("clean", "dirty")


def kind_scene_callee(rows, given):
    for row in rows:
        given[str(row.get("verdict"))] += 1
    return given


def kind_scene_caller(rows):
    return kind_scene_callee(rows, {v: 0 for v in KIND_SCENE_VERDICTS})
''',
}

#: Куда прибор кладёт сцену роста РЯДА. Каталог — один из обходимых переписью
#: (``OPEN_COUNTER_DIRS``); имя говорит, что это сцена прибора И какой шаг она
#: двигает, чтобы падение называло шаг само.
ROW_SCENE_FMT = "spa_core/monitoring/_literal_neighbour_grown_scene_{slug}.py"


def row_scene_files() -> dict:
    """Все сцены роста РЯДА: путь → исходник.

    Общая сцена (:data:`GROWN_REL`) входит в набор: она держит первый шаг
    воронки, и без неё канарейка ряда мерила бы не то возмущение, которым
    объявлен класс.
    """
    out = {GROWN_REL: SCENE_SOURCE}
    for slug, source in sorted(ROW_SCENE_SOURCES.items()):
        out[ROW_SCENE_FMT.format(slug=slug)] = source
    return out


#: Куда прибор кладёт БОМБУ положительного контроля.
BOMB_REL = "spa_core/tests/test_literal_neighbour_positive_control.py"

#: Бомба: литерал населения, снятый у ПРОИЗВОДИТЕЛЯ на БАЗОВОМ дереве и
#: вписанный в тест числом. На базовом дереве она зелена, на выросшем обязана
#: покраснеть — иначе «членов 0» есть свойство ПРИБОРА, а не набора.
BOMB_SOURCE = '''"""Положительный контроль прибора `_literal_neighbour_door` — БОМБА.

Файл существует только внутри прогона контроля и снимается за ним. Литерал
{declared} снят у производителя на БАЗОВОМ дереве: это ровно та форма, которой
покраснели четыре имени `test_document_field_reader.py` в цикле #1029.
"""

from pathlib import Path

from spa_core.monitoring.rule_second_copy_census import (
    STEP_GAP_CONTAINER, container_counter_field_step)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_the_bomb_is_green_until_the_tree_grows():
    out = container_counter_field_step(
        REPO_ROOT, {{"status": "MEASURED",
                    "unresolved_reasons": {{STEP_GAP_CONTAINER: {declared}}}}})
    assert out["status"] == "MEASURED", out.get("reason")
'''

#: Двери поверхности.
DOOR_LITERAL_LIVE = "literal_neighbour_on_a_live_root"
DOOR_LITERAL_SCENE = "literal_neighbour_on_its_own_scene"
DOOR_PRODUCER = "neighbour_from_the_producer"

#: Вердикты pytest, которые прибор различает. ``SKIPPED`` — намеренно.
_VERDICTS = ("PASSED", "FAILED", "ERROR", "SKIPPED", "XFAIL", "XPASS")

#: Первый шаг цепочки — им же меряется канарейка.
CANARY_STEP = "open_class_counter_census"

#: Куда прибор кладёт БОМБЫ РЯДА — по одной на шаг ``UNMEASURED_*_POPULATION``.
#: Имя несёт шаг, чтобы падение называло шаг само, без сверки с отчётом.
ROW_BOMB_FMT = "spa_core/tests/test_literal_neighbour_row_{slug}.py"

#: Бомба РЯДА: сосед заморожен ЦЕЛИКОМ тем значением, которое дала цепочка
#: производителя на БАЗОВОМ дереве. Минимальную форму («только число
#: населения») прибор НЕ синтезирует: у двух шагов ряда из пятнадцати
#: население читается не ``observed(<сосед>, '<ключ>')``, а целым соседом
#: (`the_other_road_of_a_named_class`, `the_verdict_form_outside_the_closed_list`),
#: и своё правило «где лежит население» было бы ШЕСТНАДЦАТОЙ копией вопроса,
#: на который у каждого шага уже есть свой ответ.
ROW_BOMB_SOURCE = '''"""Бомба РЯДА прибора `_literal_neighbour_door` — шаг {const}.

Файл существует только внутри прогона контроля и снимается за ним. Сосед
заморожен ЛИТЕРАЛОМ, снятым у производителя на БАЗОВОМ дереве ({measured}),
а корень — ЖИВОЙ: это ровно та форма, которой покраснели четыре имени
`test_document_field_reader.py` в цикле #1029.
"""

from pathlib import Path

from spa_core.monitoring.rule_second_copy_census import (
    {const}, {func})

REPO_ROOT = Path(__file__).resolve().parents[2]

#: Сосед(и) шага, замороженный(е) на базовом дереве.
FROZEN = {frozen}


def test_the_row_bomb_is_green_until_the_tree_grows():
    out = {func}(REPO_ROOT, {call})
    assert out["status"] == "MEASURED", out.get("reason")


def test_the_row_bomb_reddens_by_the_population_and_not_by_another_refusal():
    """Вторая половина бомбы: «покраснела» и «покраснела ПО НАСЕЛЕНИЮ» —
    РАЗНЫЕ утверждения, и слить их значило бы зачесть шагу рост дерева за
    любой чужой отказ (сломанный контроль, неизмеренный сосед, нечитаемый
    файл). Зелена, пока отказ ИМЕННО по населению; на выросшем дереве её
    вердикт и есть ось, которой контроль ряда различает два исхода.
    """
    out = {func}(REPO_ROOT, {call})
    if out["status"] == "MEASURED":
        return                    # базовое дерево: предмет не наступил
    assert out.get("unmeasured_class") == {const}, out.get("reason")

'''

#: Имена бомбы ряда. ПЕРВОЕ отвечает «покраснела ли», ВТОРОЕ — «по населению
#: ли»: контроль читает ОБА и без второго зачёл бы шагу чужой отказ.
ROW_BOMB_NAME_GREEN = "test_the_row_bomb_is_green_until_the_tree_grows"
ROW_BOMB_NAME_CLASS = ("test_the_row_bomb_reddens_by_the_population_and_not_"
                       "by_another_refusal")

#: Исходы контроля ряда у ОДНОГО шага. Три, и они различимы (инв. #17).
ROW_RED = "MEASURED"           # бомба зелена на базовом и КРАСНА на выросшем
ROW_NOT_RED = "NOT_SATISFIED"  # бомба собрана, но рост до шага НЕ ДОХОДИТ
ROW_UNMEASURED = "UNMEASURED"  # бомбу собрать не удалось — причина НАЗВАНА


# --------------------------------------------------------------------------- #
# Поверхность: разбор AST
# --------------------------------------------------------------------------- #

@dataclass
class FileSurface:
    """Один тест-файл поверхности."""

    path: str
    doors: list[str] = field(default_factory=list)
    sites: list[dict] = field(default_factory=list)
    unmeasured: Optional[str] = None

    def as_dict(self) -> dict:
        out: dict = {"file": self.path}
        if self.unmeasured:
            out["unmeasured"] = self.unmeasured
            return out
        out["doors"] = list(self.doors)
        out["sites"] = list(self.sites)
        return out


def _src(node: ast.AST) -> str:
    """Исходник узла — через ``ast.unparse``; не вышло ⇒ пустая строка.

    Пустая строка НЕ совпадает ни с одним признаком ниже: «не разобрали» не
    имеет права совпасть с «признака нет» (инв. #17), и поэтому признаки
    спрашиваются у узла, а не у строки, везде, где это возможно.
    """
    try:
        return ast.unparse(node)
    except Exception:                                    # pragma: no cover
        return ""


def _is_live_root_expr(node: ast.AST) -> bool:
    """Выражение, дающее корень ЖИВОГО дерева: ``Path(__file__)…parents[N]``."""
    text = _src(node)
    return "__file__" in text and ("parents" in text or ".parent" in text)


def _targets(node) -> list:
    return (node.targets if isinstance(node, ast.Assign) else [node.target])


def _scope_statements(scope: ast.AST):
    """Узлы ЭТОЙ области видимости, НЕ заходя во вложенные определения.

    Без этой границы имя, связанное с живым корнем в ЧУЖОЙ функции, утекало
    бы на сцены соседки: замер 04.11 — `root = Path(C.__file__)…parents[2]`
    в одной функции и `root = _scene(tmp_path, …)` в трёх других, и прибор
    насчитал бы ТРИ ложные площадки на `tmp_path`. Это ровно тот класс, о
    котором сам прибор и докладывает: признак, спрошенный не у того, о ком
    отвечают.
    """
    stack = list(getattr(scope, "body", []) or [])
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef,
                            ast.ClassDef)):
            continue
        yield cur
        stack.extend(ast.iter_child_nodes(cur))


def _nested_scopes(scope: ast.AST):
    """Вложенные определения ЭТОЙ области — следующий слой видимости."""
    stack = list(getattr(scope, "body", []) or [])
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef,
                            ast.ClassDef)):
            yield cur
            continue
        stack.extend(ast.iter_child_nodes(cur))


def live_root_names(tree: ast.Module) -> tuple[set[str], set[str]]:
    """Имена МОДУЛЬНОЙ области, связанные с живым корнем, и его производители.

    Имена локальных областей здесь НЕ собираются намеренно: их собирает
    :func:`file_surface` по областям видимости (см. `_scope_statements`).
    """
    names: set[str] = set()
    makers: set[str] = set()
    for node in _scope_statements(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            value = node.value
            if value is None or not _is_live_root_expr(value):
                continue
            for tgt in _targets(node):
                if isinstance(tgt, ast.Name):
                    names.add(tgt.id)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args
            arity = (len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs))
            if arity:
                continue
            for sub in ast.walk(node):
                if isinstance(sub, ast.Return) and sub.value is not None \
                        and _is_live_root_expr(sub.value):
                    makers.add(node.name)
                    break
    return names, makers


def _dict_is_measured_neighbour(node: ast.Dict) -> bool:
    """Словарь-литерал, объявляющий себя ИЗМЕРЕННЫМ соседом."""
    for key, value in zip(node.keys, node.values):
        if (isinstance(key, ast.Constant) and key.value == NEIGHBOUR_STATUS_KEY
                and isinstance(value, ast.Constant)
                and value.value == NEIGHBOUR_MEASURED):
            return True
    return False


def _int_literals(node: ast.AST) -> list[int]:
    """Целые ЛИТЕРАЛЫ внутри узла. ``bool`` целым здесь не считается."""
    out: list[int] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, int) \
                and not isinstance(sub.value, bool):
            out.append(int(sub.value))
    return out


@dataclass
class Helper:
    """Локальная функция, возвращающая соседа."""

    name: str
    literal_defaults: list[int]
    literal_in_body: list[int]
    from_producer: bool


def neighbour_helpers(tree: ast.Module) -> dict[str, Helper]:
    """Локальные производители соседа — и чем они его набирают."""
    out: dict[str, Helper] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        measured = False
        literal_in_body: list[int] = []
        from_producer = False
        for sub in ast.walk(node):
            if isinstance(sub, ast.Return) and sub.value is not None:
                if isinstance(sub.value, ast.Dict) and \
                        _dict_is_measured_neighbour(sub.value):
                    measured = True
                    literal_in_body.extend(_int_literals(sub.value))
                elif isinstance(sub.value, ast.Call):
                    callee = _src(sub.value.func)
                    if callee.endswith("_step") or "census" in callee \
                            or callee.endswith("_harm"):
                        from_producer = True
        if not (measured or from_producer):
            continue
        defaults = [d for d in (node.args.defaults or []) if d is not None]
        defaults += [d for d in (node.args.kw_defaults or []) if d is not None]
        literal_defaults: list[int] = []
        for dflt in defaults:
            literal_defaults.extend(_int_literals(dflt))
        out[node.name] = Helper(node.name, literal_defaults, literal_in_body,
                                from_producer)
    return out


def literal_neighbour_names(scope: ast.AST,
                            helpers: dict[str, Helper]) -> dict[str, list[int]]:
    """Имена, которым присвоен сосед-ЛИТЕРАЛ, и числа, которые он объявил.

    Без этого шага прибор видел бы только соседа, НАБРАННОГО В САМОМ ВЫЗОВЕ,
    и файл, где сосед сперва лёг в переменную, остался бы вне поверхности —
    то есть «не спрашивали» читалось бы как «признака нет».
    """
    out: dict[str, list[int]] = {}
    for node in _scope_statements(scope):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        value = node.value
        if value is None:
            continue
        numbers = _neighbour_literal_numbers(value, helpers, names={})
        if not numbers:
            continue
        for tgt in _targets(node):
            if isinstance(tgt, ast.Name):
                out[tgt.id] = list(numbers)
    return out


def scope_live_root_names(scope: ast.AST,
                          makers: Optional[set[str]] = None) -> set[str]:
    """Имена ЭТОЙ области, связанные с живым корнем.

    Корень, добытый ПОМОЩНИКОМ (``root = _repo_root()``), — тот же живой
    корень: спрашивать только про ``__file__`` в правой части значило бы
    считать признаком форму записи, а не предмет.
    """
    out: set[str] = set()
    for node in _scope_statements(scope):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)) \
                or node.value is None:
            continue
        value = node.value
        live = _is_live_root_expr(value) or (
            isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
            and bool(makers) and value.func.id in makers)
        if not live:
            continue
        for tgt in _targets(node):
            if isinstance(tgt, ast.Name):
                out.add(tgt.id)
    return out


def _neighbour_literal_numbers(node: ast.AST,
                               helpers: dict[str, Helper],
                               names: Optional[dict[str, list[int]]] = None,
                               ) -> Optional[list[int]]:
    """Числа, которыми выражение ОБЪЯВЛЯЕТ население соседа, либо ``None``.

    ``None`` значит «это выражение соседа литералом не объявляет» — в том
    числе когда сосед собран у производителя. Пустой список значит «сосед
    есть, числа нет» (например ``{"status": "MEASURED"}``): такой тест
    проверяет ОТКАЗ и литерала населения не несёт.
    """
    if isinstance(node, ast.Name) and names and node.id in names:
        return list(names[node.id])
    if isinstance(node, ast.Dict) and _dict_is_measured_neighbour(node):
        return _int_literals(node)
    if isinstance(node, ast.Call):
        name = node.func.id if isinstance(node.func, ast.Name) else None
        helper = helpers.get(name) if name else None
        if helper is None or helper.from_producer:
            return None
        supplied: list[int] = []
        for arg in list(node.args) + [kw.value for kw in node.keywords]:
            supplied.extend(_int_literals(arg))
        if supplied:
            return supplied
        # Вызов без аргументов — население объявляют УМОЛЧАНИЯ помощника.
        return list(helper.literal_defaults) or list(helper.literal_in_body)
    return None


def file_surface(relpath: str, src: str) -> FileSurface:
    """Поверхность одного файла. Не разобрался ⇒ НЕ ИЗМЕРЕН, а не «чист»."""
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return FileSurface(relpath, unmeasured=f"не разобран: {exc}")
    names, makers = live_root_names(tree)
    helpers = neighbour_helpers(tree)
    sites: list[dict] = []
    doors: set[str] = set()
    if any(h.from_producer for h in helpers.values()):
        doors.add(DOOR_PRODUCER)

    def examine(call: ast.Call, live_names: set[str],
                bound: dict[str, list[int]]) -> None:
        args = list(call.args) + [kw.value for kw in call.keywords]
        if len(args) < 2:
            return
        live = False
        for arg in args:
            if isinstance(arg, ast.Name) and arg.id in live_names:
                live = True
            elif isinstance(arg, ast.Call) and isinstance(arg.func, ast.Name) \
                    and arg.func.id in makers:
                live = True
            elif _is_live_root_expr(arg):
                live = True
        numbers: Optional[list[int]] = None
        for arg in args:
            got = _neighbour_literal_numbers(arg, helpers, names=bound)
            if got is not None:
                numbers = (numbers or []) + got
        # ``None`` — соседа в вызове нет; пустой список — сосед БЕЗ числа,
        # то есть проверка отказа шага, а не снимок населения.
        if not numbers:
            return
        door = DOOR_LITERAL_LIVE if live else DOOR_LITERAL_SCENE
        doors.add(door)
        sites.append({"line": call.lineno, "callee": _src(call.func),
                      "declared": numbers, "door": door})

    def visit(scope: ast.AST, live_names: set[str],
              bound: dict[str, list[int]]) -> None:
        here_live = live_names | scope_live_root_names(scope, makers)
        here_bound = {**bound, **literal_neighbour_names(scope, helpers)}
        for node in _scope_statements(scope):
            if isinstance(node, ast.Call):
                examine(node, here_live, here_bound)
        for nested in _nested_scopes(scope):
            visit(nested, here_live, here_bound)

    visit(tree, names, {})
    return FileSurface(relpath, sorted(doors), sites)


def measure_surface(repo_root: Path, test_dir: str = CANON_TEST_DIR) -> dict:
    """Поверхность: какие тест-файлы кормят шаг ЛИТЕРАЛОМ на ЖИВОМ корне."""
    base = repo_root / test_dir
    if not base.is_dir():
        return {"status": "UNMEASURED",
                "unmeasured_class": "test_dir_absent",
                "reason": f"каталога {test_dir} нет в дереве {repo_root}"}
    files: list[FileSurface] = []
    for path in sorted(base.glob("test_*.py")):
        relpath = path.relative_to(repo_root).as_posix()
        try:
            src = path.read_text(encoding="utf-8")
        except OSError as exc:
            files.append(FileSurface(relpath, unmeasured=f"не прочитан: {exc}"))
            continue
        surf = file_surface(relpath, src)
        if surf.unmeasured or surf.doors:
            files.append(surf)
    on_live = [f for f in files if DOOR_LITERAL_LIVE in f.doors]
    unmeasured = [f for f in files if f.unmeasured]
    return {
        "status": "MEASURED",
        "repo_root": str(repo_root),
        "test_dir": test_dir,
        "files": [f.as_dict() for f in files],
        "surface_files": [f.path for f in on_live],
        "counts": {
            "on_live_root": len(on_live),
            "scene_only": sum(1 for f in files
                              if DOOR_LITERAL_SCENE in f.doors
                              and DOOR_LITERAL_LIVE not in f.doors),
            "producer_present": sum(1 for f in on_live
                                    if DOOR_PRODUCER in f.doors),
            "sites_on_live_root": sum(len([s for s in f.sites
                                           if s["door"] == DOOR_LITERAL_LIVE])
                                      for f in on_live),
            "unmeasured": len(unmeasured),
        },
    }


# --------------------------------------------------------------------------- #
# Сцена роста
# --------------------------------------------------------------------------- #

def apply_scene(tree_root: Path, scene: str) -> Optional[Path]:
    """Поставить сцену. ``base`` ничего не пишет и возвращает ``None``."""
    if scene == "base":
        return None
    if scene != "grown":
        raise ValueError(f"неизвестная сцена: {scene}")
    target = tree_root / GROWN_REL
    if target.exists():
        raise RuntimeError(f"сцена уже стоит: {target} — второй прогон в том "
                           f"же дереве затёр бы её и снять было бы нечем")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(SCENE_SOURCE, encoding="utf-8")
    return target


def drop_scene(tree_root: Path) -> bool:
    """Снять сцену. ``False`` значит «её там не было»."""
    target = tree_root / GROWN_REL
    if not target.exists():
        return False
    target.unlink()
    return True


def apply_row_scenes(tree_root: Path) -> list:
    """Поставить ВСЕ сцены роста ряда. Возвращает поставленные пути.

    Отказ «сцена уже стоит» сохранён дословно и по той же причине, что у
    :func:`apply_scene`: второй прогон в том же дереве затёр бы слепок
    первого, и снять мутанта было бы нечем. Отказ случается ДО первой записи,
    иначе половина набора осталась бы в дереве от упавшего прогона.
    """
    scenes = row_scene_files()
    for rel in sorted(scenes):
        if (tree_root / rel).exists():
            raise RuntimeError(
                f"сцена уже стоит: {tree_root / rel} — второй прогон в том "
                f"же дереве затёр бы её и снять было бы нечем")
    placed = []
    for rel in sorted(scenes):
        target = tree_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(scenes[rel], encoding="utf-8")
        placed.append(target)
    return placed


def drop_row_scenes(tree_root: Path) -> list:
    """Снять ВСЕ сцены роста ряда. Возвращает снятые пути (может быть пусто)."""
    dropped = []
    for rel in sorted(row_scene_files()):
        target = tree_root / rel
        if target.exists():
            target.unlink()
            dropped.append(rel)
    return dropped


# --------------------------------------------------------------------------- #
# Канарейка: сцена ОБЯЗАНА сдвинуть население, иначе прибор мерит себя
# --------------------------------------------------------------------------- #

_CANARY_SOURCE = '''
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from spa_core.monitoring import rule_second_copy_census as census
out = getattr(census, sys.argv[2])(Path(sys.argv[1]).resolve())
print(json.dumps({"status": out.get("status"),
                  "counters_total": out.get("counters_total"),
                  "open_to_an_unnamed_class": out.get("open_to_an_unnamed_class"),
                  "files_scanned": out.get("files_scanned"),
                  "unmeasured_class": out.get("unmeasured_class"),
                  "reason": out.get("reason")}, ensure_ascii=False))
'''

#: Поле, которым первый шаг объявляет население воронки. Канарейка требует
#: сдвига ИМЕННО его: по нему сверяются соседи дальше по цепочке.
CANARY_FIELD = "open_to_an_unnamed_class"


def _canary_once(tree_root: Path, *, timeout_s: int) -> dict:
    """Один зов первого шага В ОТДЕЛЬНОМ процессе — против дерева сцены."""
    proc = subprocess.run(
        [sys.executable, "-u", "-c", _CANARY_SOURCE, str(tree_root), CANARY_STEP],
        cwd=str(tree_root), capture_output=True, text=True, timeout=timeout_s,
        env={**os.environ, "SPA_ENV": "ci", "PYTHONHASHSEED": "0"})
    if proc.returncode != 0:
        return {"unmeasured": f"шаг не ответил, код {proc.returncode}: "
                              f"{proc.stderr[-400:]}"}
    line = (proc.stdout or "").strip().splitlines()
    if not line:
        return {"unmeasured": "шаг не напечатал ничего"}
    try:
        return json.loads(line[-1])
    except json.JSONDecodeError as exc:
        return {"unmeasured": f"ответ шага не разобран: {exc}"}


def canary(tree_root: Path, *, timeout_s: int = 900, plant=None,
           unplant=None) -> dict:
    """Прозрачность сцены: население ОБЯЗАНО разойтись между сценами.

    Не разошлось ⇒ прибор возмущает НЕ ТО, что собирался, и о классе молчит.

    ``plant`` / ``unplant`` — ВОЗМУЩЕНИЕ ВХОДОМ: канарейка обязана мерить
    РОВНО ту сцену, которой потом пойдёт прогон. Зашей она общую сцену
    константой — и контроль ряда докладывал бы сдвиг от ОДНОГО файла, идя
    пятью: число в отчёте отвечало бы не о том возмущении, которым снят
    вердикт (дословный класс «мерка, спрошенная не у того, о ком отвечают»).
    """
    tree_root = tree_root.resolve()
    plant = plant or (lambda r: apply_scene(r, "grown"))
    unplant = unplant or drop_scene
    unplant(tree_root)            # наследство прошлого прогона снято молча
    base = _canary_once(tree_root, timeout_s=timeout_s)
    if "unmeasured" in base:
        return {"status": "UNMEASURED", "side": "base", **base}
    plant(tree_root)
    try:
        grown = _canary_once(tree_root, timeout_s=timeout_s)
    finally:
        unplant(tree_root)
    if "unmeasured" in grown:
        return {"status": "UNMEASURED", "side": "grown", **grown}
    if base.get("status") != "MEASURED" or grown.get("status") != "MEASURED":
        return {"status": "UNMEASURED", "base": base, "grown": grown,
                "reason": "шаг сам не измерен — сравнивать нечего"}
    before, after = base.get(CANARY_FIELD), grown.get(CANARY_FIELD)
    if not isinstance(before, int) or not isinstance(after, int):
        return {"status": "UNMEASURED", "base": base, "grown": grown,
                "reason": (f"шаг не назвал поле {CANARY_FIELD} числом — "
                           f"сдвиг населения мерить нечем")}
    delta = after - before
    return {"status": "MEASURED" if delta > 0 else "UNMEASURED",
            "field": CANARY_FIELD,
            "base_sites": before, "grown_sites": after,
            "delta": delta,
            "reason": (None if delta > 0 else
                       "сцена НЕ сдвинула население первого шага: прибор "
                       "возмущает не то, что собирался (урок ADR-898)")}


# --------------------------------------------------------------------------- #
# Прогон
# --------------------------------------------------------------------------- #

_DECLARED_SOURCE = '''
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from spa_core.monitoring import rule_second_copy_census as census
root = Path(sys.argv[1]).resolve()
step = census.escaped_counter_one_step(
    root, census.open_counter_reader_harm(
        root, census.open_class_counter_census(root)))
print(json.dumps({"status": step.get("status"),
                  "declared": (step.get("unresolved_reasons") or {}).get(
                      census.STEP_GAP_CONTAINER),
                  "unmeasured_class": step.get("unmeasured_class"),
                  "reason": step.get("reason")}, ensure_ascii=False))
'''


def live_declared_population(tree_root: Path, *, timeout_s: int = 900) -> dict:
    """Население шага «уехал полем», снятое у ПРОИЗВОДИТЕЛЯ на этом дереве.

    Это то самое число, которое бомба положительного контроля вписывает в себя
    литералом. Своего обхода прибор для него не держит: сверять паритет с
    собственной выдумкой — дословный дефект ADR-913.
    """
    proc = subprocess.run(
        [sys.executable, "-u", "-c", _DECLARED_SOURCE, str(tree_root)],
        cwd=str(tree_root), capture_output=True, text=True, timeout=timeout_s,
        env={**os.environ, "SPA_ENV": "ci", "PYTHONHASHSEED": "0"})
    if proc.returncode != 0:
        return {"unmeasured": f"цепочка не ответила, код {proc.returncode}: "
                              f"{proc.stderr[-400:]}"}
    lines = (proc.stdout or "").strip().splitlines()
    if not lines:
        return {"unmeasured": "цепочка не напечатала ничего"}
    try:
        out = json.loads(lines[-1])
    except json.JSONDecodeError as exc:
        return {"unmeasured": f"ответ цепочки не разобран: {exc}"}
    if out.get("status") != "MEASURED" or not isinstance(out.get("declared"), int):
        return {"unmeasured": (f"цепочка сама не измерена либо не назвала "
                               f"население числом: {out}")}
    return out


#: Разбор РЯДА и съём соседей — ОДНИМ подпроцессом в УКАЗАННОМ дереве.
#:
#: Почему подпроцессом: перепись надо ввезти из ТОГО дерева, о котором идёт
#: вопрос, а не из того, где лежит прибор (класс ADR-796 — «дерево, из
#: которого читаются байты»). Своего обхода и своего перечня шагов прибор не
#: держит: и ряд, и шаг-владелец, и цепочка, и соседские двери читаются У
#: ПРОИЗВОДИТЕЛЯ — ряд `dir(census)`, владелец и двери разбором AST, цепочка
#: из тела `measure()`. Любая своя копия здесь была бы меркой, которой сторож
#: мерит сам себя (дословный урок ADR-913).
_ROW_SOURCE = r"""
import ast, json, sys, time
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from spa_core.monitoring import rule_second_copy_census as census

src = Path(census.__file__).read_text(encoding="utf-8")
tree = ast.parse(src)

# --- РЯД: перечень шагов читается у производителя, не литералом -------------
ROW = sorted(n for n in dir(census)
             if n.startswith("UNMEASURED_") and n.endswith("_POPULATION"))

funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]

# --- ВЛАДЕЛЕЦ шага: функция, в теле которой названа константа ряда ----------
owner = {}
for c in ROW:
    for f in funcs:
        if any(isinstance(s, ast.Name) and s.id == c for s in ast.walk(f)):
            owner[c] = f
            break

# --- ЦЕПОЧКА: присваивания тела measure(), а не свой порядок ----------------
measure = next((f for f in funcs if f.name == "measure"), None)
assigns, order = {}, []
if measure is not None:
    for st in measure.body:
        if (isinstance(st, ast.Assign) and len(st.targets) == 1
                and isinstance(st.targets[0], ast.Name)
                and isinstance(st.value, ast.Call)
                and isinstance(st.value.func, ast.Name)):
            assigns[st.targets[0].id] = st.value
            order.append(st.targets[0].id)

by_func = {}
for nm in order:
    by_func.setdefault(assigns[nm].func.id, nm)

# --- что надо посчитать: только локали, нужные шагам ряда -------------------
need = set()


def deps(name, seen=()):
    if name in seen or name not in assigns:
        return
    need.add(name)
    for n in ast.walk(assigns[name]):
        if isinstance(n, ast.Name) and n.id in assigns:
            deps(n.id, seen + (name,))


for c, f in owner.items():
    nm = by_func.get(f.name)
    if nm:
        deps(nm)

ns = dict(vars(census))
ns["root"] = root
ns["data_dir"] = None
chain_errors = {}
t0 = time.time()
for nm in order:
    if nm not in need:
        continue
    try:
        ns[nm] = eval(compile(ast.Expression(assigns[nm]), "<chain>", "eval"), ns)
    except Exception as exc:
        chain_errors[nm] = "%s: %s" % (type(exc).__name__, exc)
        ns[nm] = None
chain_s = time.time() - t0


# --- СОСЕД шага: аргументы его зова в measure(), кроме корня ----------------
# У шага, которому цепочка соседа НЕ ПЕРЕДАЁТ (зов только с корнем), сосед
# берётся у двери по умолчанию, объявленной В ТЕЛЕ ШАГА формой
# `<producer>(root) if <param> is None else <param>`: производитель назван
# самим шагом, и выдумывать его взамен запрещено.
def default_door(f):
    kwonly = [a.arg for a in f.args.kwonlyargs]
    for node in ast.walk(f):
        if not isinstance(node, ast.IfExp):
            continue
        t = node.test
        if (isinstance(t, ast.Compare) and len(t.ops) == 1
                and isinstance(t.ops[0], ast.Is)
                and isinstance(t.left, ast.Name) and t.left.id in kwonly
                and len(t.comparators) == 1
                and isinstance(t.comparators[0], ast.Constant)
                and t.comparators[0].value is None
                and isinstance(node.body, ast.Call)):
            return t.left.id, ast.unparse(node.body)
    return None, None


out = {"chain_s": round(chain_s, 1), "chain_errors": chain_errors,
       "row": ROW, "steps": {}}
for c in ROW:
    f = owner.get(c)
    if f is None:
        out["steps"][c] = {"unmeasured":
                           "константа ряда не названа ни в одной функции"}
        continue
    nm = by_func.get(f.name)
    rec = {"func": f.name, "local": nm}
    if nm is None:
        rec["unmeasured"] = ("шаг не вызван в measure() — цепочки соседа у "
                             "него нет")
        out["steps"][c] = rec
        continue
    if nm in chain_errors:
        rec["unmeasured"] = "цепочка не посчитана: %s" % chain_errors[nm]
        out["steps"][c] = rec
        continue
    exprs = [ast.unparse(a) for a in assigns[nm].args[1:]]
    kw = None
    if not exprs:
        kw, producer = default_door(f)
        if kw is None:
            rec["unmeasured"] = ("зов в measure() не передаёт соседа, и в теле "
                                 "шага нет двери `<производитель>(root) if "
                                 "<параметр> is None else <параметр>` — "
                                 "литерал соседа подать нечем")
            out["steps"][c] = rec
            continue
        exprs = [producer]
    rec["kwonly"] = kw
    rec["neighbour_exprs"] = exprs
    frozen, bad = [], None
    for e in exprs:
        try:
            v = eval(e, ns)
        except Exception as exc:
            bad = "сосед `%s` не посчитан: %s: %s" % (e, type(exc).__name__, exc)
            break
        r = repr(v)
        try:
            back = ast.literal_eval(r)
        except Exception as exc:
            # Имя исключения о соседе не говорит НИЧЕГО: `SyntaxError` одинаков
            # и у живого объекта, и у битой строки. Поэтому называется ПЕРВЫЙ
            # нелитеральный кусок самого repr — по нему претензия
            # перемеряется, а не принимается на слово.
            import re as _re
            m = _re.search(r"<[^>]{0,120}>", r)
            frag = m.group(0) if m else None
            if frag is None:
                m = _re.search(r"[A-Za-z_][A-Za-z_0-9.]*\(", r)
                frag = m.group(0) if m else "форма не названа"
            bad = ("сосед `%s` не выражается литералом: его repr (%d симв.) "
                   "несёт НЕ ДАННЫЕ, а живой объект — первый нелитеральный "
                   "кусок `%s` (%s) — заморозить его нечем"
                   % (e, len(r), frag, type(exc).__name__))
            break
        if back != v:
            bad = ("литерал соседа `%s` не совпал с самим собой после разбора "
                   "— заморозка молча потеряла бы содержимое" % e)
            break
        frozen.append(r)
    if bad:
        rec["unmeasured"] = bad
        out["steps"][c] = rec
        continue
    rec["frozen"] = frozen
    rec["frozen_chars"] = [len(x) for x in frozen]
    step_out = ns.get(nm)
    rec["step_status"] = ((step_out or {}).get("status")
                          if isinstance(step_out, dict) else None)
    out["steps"][c] = rec
print(json.dumps(out, ensure_ascii=False))
"""


def row_neighbours(tree_root: Path, *, timeout_s: int = 3600) -> dict:
    """Ряд, его шаги и ЗАМОРОЖЕННЫЕ соседи — снятые у производителя.

    Три исхода различимы (инв. #17): разобрано · не разобрано у ОТДЕЛЬНОГО
    шага (у него своя причина, остальные при этом мерятся) · подпроцесс не
    ответил вовсе.
    """
    tree_root = tree_root.resolve()
    drop_scene(tree_root)
    proc = subprocess.run(
        [sys.executable, "-u", "-c", _ROW_SOURCE, str(tree_root)],
        cwd=str(tree_root), capture_output=True, text=True, timeout=timeout_s,
        env={**os.environ, "SPA_ENV": "ci", "PYTHONHASHSEED": "0"})
    if proc.returncode != 0:
        return {"status": "UNMEASURED",
                "reason": (f"разбор ряда не ответил, код {proc.returncode}: "
                           f"{proc.stderr[-400:]}")}
    lines = (proc.stdout or "").strip().splitlines()
    if not lines:
        return {"status": "UNMEASURED",
                "reason": "разбор ряда не напечатал ничего"}
    try:
        out = json.loads(lines[-1])
    except json.JSONDecodeError as exc:
        return {"status": "UNMEASURED",
                "reason": f"ответ разбора ряда не разобран: {exc}"}
    if not out.get("row"):
        return {"status": "UNMEASURED",
                "reason": ("у производителя нет ни одного шага ряда "
                           "`UNMEASURED_*_POPULATION` — перечень НЕ ПРОЧИТАН, "
                           "а не пуст")}
    out["status"] = "MEASURED"
    return out


def _row_slug(const: str) -> str:
    """``UNMEASURED_FIELD_POPULATION`` -> ``field``. Имя бомбы несёт шаг."""
    return const[len("UNMEASURED_"):-len("_POPULATION")].lower()


def positive_control_row(tree_root: Path, *, timeout_s: int = 7200,
                         row_fn=None, differential_fn=None) -> dict:
    """Положительный контроль у КАЖДОГО шага ряда, а не у одного.

    Карточка `inbox-klass-literal-soseda-v-teste-zhivogo-zam` п. 2: бомба,
    собранная у ОДНОГО шага воронки, доказывает, что рост дерева доходит до
    ЭТОГО шага. У шага, чьё население рост не меняет, та же литеральная
    площадка осталась бы невидимой — и «членов 0» о нём было бы НЕ ИЗМЕРЕНО,
    а не ответом.

    Бомбы ставятся ВСЕ СРАЗУ и мерятся ОДНИМ дифференциалом: сцена роста у
    них общая, и два прогона на пятнадцать шагов стоят столько же, сколько
    два прогона на один. Разделять их значило бы заплатить за одну и ту же
    сцену пятнадцать раз.

    Исход у каждого шага свой (:data:`ROW_RED` / :data:`ROW_NOT_RED` /
    :data:`ROW_UNMEASURED`), и шаг, у которого бомба не покраснела, НАЗЫВАЕТСЯ
    поимённо: общий вердикт, прячущий его в сумме, и есть тот ноль, который
    выдаёт свойство прибора за свойство набора.
    """
    tree_root = tree_root.resolve()
    row = (row_fn or row_neighbours)(tree_root, timeout_s=timeout_s)
    if row.get("status") != "MEASURED":
        return {"status": "UNMEASURED", "reason": row.get("reason")}

    steps: dict = {}
    planted: dict = {}
    for const, rec in sorted((row.get("steps") or {}).items()):
        if rec.get("unmeasured"):
            steps[const] = {"status": ROW_UNMEASURED,
                            "reason": rec["unmeasured"],
                            "func": rec.get("func")}
            continue
        rel = ROW_BOMB_FMT.format(slug=_row_slug(const))
        bomb = tree_root / rel
        if bomb.exists():
            steps[const] = {"status": ROW_UNMEASURED, "func": rec.get("func"),
                            "reason": f"бомба уже лежит в дереве: {bomb}"}
            continue
        frozen = rec["frozen"]
        names = [f"FROZEN[{i}]" for i in range(len(frozen))]
        call = (f"{rec['kwonly']}={names[0]}" if rec.get("kwonly")
                else ", ".join(names))
        bomb.parent.mkdir(parents=True, exist_ok=True)
        bomb.write_text(ROW_BOMB_SOURCE.format(
            const=const, func=rec["func"], call=call,
            measured=", ".join(rec["neighbour_exprs"]),
            frozen="[\n" + ",\n".join(frozen) + ",\n]"), encoding="utf-8")
        planted[const] = rel
        steps[const] = {"status": ROW_UNMEASURED, "func": rec["func"],
                        "bomb": rel, "step_status": rec.get("step_status"),
                        "frozen_chars": rec.get("frozen_chars"),
                        "reason": "дифференциал бомбы не снят"}
    if not planted:
        return {"status": "UNMEASURED", "chain_s": row.get("chain_s"),
                "steps": steps, "row": row.get("row"),
                "reason": ("ни одной бомбы ряда собрать не удалось — причина "
                           "названа у каждого шага отдельно")}
    scenes = sorted(row_scene_files())
    try:
        res = (differential_fn or differential)(
            tree_root, sorted(planted.values()), timeout_s=timeout_s,
            plant=apply_row_scenes, unplant=drop_row_scenes, scenes=scenes)
    finally:
        for rel in planted.values():
            (tree_root / rel).unlink(missing_ok=True)
    if res.get("status") != "MEASURED":
        for const in planted:
            steps[const]["reason"] = (f"дифференциал бомб ряда не измерен: "
                                      f"{res.get('reason')}")
        return {"status": "UNMEASURED", "steps": steps, "row": row.get("row"),
                "chain_s": row.get("chain_s"),
                "reason": (f"дифференциал бомб ряда не измерен: "
                           f"{res.get('reason')}")}
    # Вердикты бомбы ПОИМЁННО и по ПОЛНОМУ nodeid: «не покраснела», «не была
    # зелёной» и «покраснела НЕ ПО НАСЕЛЕНИЮ» — три разных утверждения, и
    # слить их значило бы объявить свойство ПРИБОРА свойством набора. Замер
    # #1335: из семи «не покрасневших» шагов ОДИН
    # (`key_origin_before_the_short_circuit`) не был зелен и на базовом
    # дереве. Ось «по населению ли» добавлена #1336 (ADR-1183): до неё шагу
    # зачёлся бы ЛЮБОЙ чужой отказ выросшего дерева.
    base_all = res.get("base_verdicts") or {}
    grown_all = res.get("grown_verdicts") or {}
    for const, rel in planted.items():
        green_id = f"{rel}::{ROW_BOMB_NAME_GREEN}"
        class_id = f"{rel}::{ROW_BOMB_NAME_CLASS}"
        before, after = base_all.get(green_id), grown_all.get(green_id)
        cls_before, cls_after = (base_all.get(class_id),
                                 grown_all.get(class_id))
        common = {**steps[const], "base_verdict": before,
                  "grown_verdict": after,
                  "class_verdict": [cls_before, cls_after]}
        if before is None:
            steps[const] = {
                **common, "status": ROW_UNMEASURED,
                "reason": ("о бомбе этого шага вердикта НЕТ ВОВСЕ (ни на "
                           "базовом дереве, ни на выросшем) — ни «зелена», "
                           "ни «красна» о ней сказать нечем")}
        elif before != "PASSED":
            steps[const] = {
                **common, "status": ROW_UNMEASURED,
                "reason": (f"бомба НЕ БЫЛА ЗЕЛЁНОЙ на базовом дереве "
                           f"({before}): шаг не принял замороженного соседа "
                           f"ещё до всякого роста, и о росте этот контроль не "
                           f"говорит ничего — это НЕ «рост не доходит»")}
        elif after == "PASSED":
            steps[const] = {
                **common, "status": ROW_NOT_RED,
                "reason": ("бомба зелена на базовом дереве и НЕ покраснела на "
                           "выросшем: рост до ЭТОГО шага не доходит, и "
                           "«членов 0» о нём есть НЕ ИЗМЕРЕНО, а не ответ")}
        elif after not in ("FAILED", "ERROR"):
            steps[const] = {
                **common, "status": ROW_UNMEASURED,
                "reason": (f"вердикт бомбы на выросшем дереве — {after}: ни "
                           f"«покраснела», ни «зелена» этим не сказано "
                           f"(исчезновение имени и скип считать покраснением "
                           f"значило бы зачесть шагу слепоту прибора)")}
        elif cls_before != "PASSED" or cls_after is None:
            steps[const] = {
                **common, "status": ROW_UNMEASURED,
                "reason": (f"вторая половина бомбы сама НЕ ИЗМЕРЕНА "
                           f"(база {cls_before}, выросшее {cls_after}): "
                           f"«покраснела ПО НАСЕЛЕНИЮ» спросить нечем")}
        elif cls_after != "PASSED":
            steps[const] = {
                **common, "status": ROW_UNMEASURED,
                "reason": (f"бомба покраснела, но отказ шага НЕ ПО НАСЕЛЕНИЮ "
                           f"(вторая половина {cls_after}): рост дерева этим "
                           f"НЕ доказан — шагу зачёлся бы чужой отказ")}
        else:
            steps[const] = {**common, "status": ROW_RED, "reason": None,
                            "flipped": [green_id]}
    covered = sorted(c for c, s in steps.items() if s["status"] == ROW_RED)
    return {
        "status": "MEASURED",
        "row": row.get("row"),
        "chain_s": row.get("chain_s"),
        "canary": res.get("canary"),
        "scenes": scenes,
        "steps": steps,
        "steps_covered": covered,
        "counts": {
            "row": len(row.get("row") or []),
            "scenes": len(scenes),
            "covered": len(covered),
            "not_red": sum(1 for s in steps.values()
                           if s["status"] == ROW_NOT_RED),
            "unmeasured": sum(1 for s in steps.values()
                              if s["status"] == ROW_UNMEASURED),
        },
    }


def positive_control(tree_root: Path, *, timeout_s: int = 7200) -> dict:
    """Пайплайн обязан НАХОДИТЬ члена — иначе «членов 0» есть ответ о приборе.

    Бомба собирается с населением СЕГОДНЯШНЕГО базового дерева и прогоняется
    тем же дифференциалом. Она обязана быть ЗЕЛЕНОЙ на базовом дереве и
    КРАСНОЙ на выросшем. Не покраснела ⇒ рост дерева до этого шага НЕ ДОХОДИТ,
    и ответ о классе выдавать нельзя (третий исход, инв. #17).
    """
    tree_root = tree_root.resolve()
    drop_scene(tree_root)
    declared = live_declared_population(tree_root, timeout_s=timeout_s)
    if "unmeasured" in declared:
        return {"status": "UNMEASURED", "reason": declared["unmeasured"]}
    bomb = tree_root / BOMB_REL
    if bomb.exists():
        return {"status": "UNMEASURED",
                "reason": f"бомба уже лежит в дереве: {bomb}"}
    bomb.parent.mkdir(parents=True, exist_ok=True)
    bomb.write_text(BOMB_SOURCE.format(declared=declared["declared"]),
                    encoding="utf-8")
    try:
        res = differential(tree_root, [BOMB_REL], timeout_s=timeout_s)
    finally:
        bomb.unlink(missing_ok=True)
    if res.get("status") != "MEASURED":
        return {"status": "UNMEASURED", "declared": declared["declared"],
                "reason": f"дифференциал бомбы не измерен: {res.get('reason')}"}
    flips = [c for c in res["changed"]
             if c["base"] == "PASSED" and c["grown"] in ("FAILED", "ERROR")]
    return {"status": "MEASURED" if flips else "NOT_SATISFIED",
            "declared": declared["declared"],
            "changed": res["changed"],
            "canary": res.get("canary"),
            "reason": (None if flips else
                       "бомба НЕ покраснела на выросшем дереве: рост до этого "
                       "шага не доходит, и ответ о классе выдавать нельзя")}


def parse_outcomes(stdout: str) -> dict[str, str]:
    """Вердикт на nodeid из ``-v``-вывода. ``SKIPPED`` различается намеренно."""
    out: dict[str, str] = {}
    for line in stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and "::" in parts[0]:
            verdict = parts[1].rstrip(",")
            if verdict in _VERDICTS:
                out[parts[0]] = verdict
    return out


def run_pytest(tree_root: Path, files: list[str], *, timeout_s: int,
               label: str) -> tuple[dict[str, str], str, int]:
    """Один прогон поверхности в УКАЗАННОМ дереве.

    ``-q`` здесь НЕТ намеренно: он погасил бы ``-v``, вердикты по ``nodeid``
    в вывод не попали бы вовсе, и пустой разбор читался бы как «вердиктов
    нет». ``--rootdir`` ОБЪЯВЛЕН: nodeid считается от него, и без объявления
    прибор сверял бы ДВА РАЗНЫХ имени одного теста (дверь `live_registry_scene`).
    """
    tree_root = tree_root.resolve()
    env = dict(os.environ)
    env["SPA_ENV"] = "ci"
    env["PYTHONHASHSEED"] = "0"
    env["SPA_SANDBOX"] = "1"
    env["SPA_LIVE_ROOT"] = str(tree_root)
    env["SPA_DATA_DIR"] = str(tree_root / "data")
    argv = [sys.executable, "-u", "-m", "pytest", "-v", "-p", "no:randomly",
            "--rootdir", str(tree_root), *files]
    print(f"[прибор] сцена {label}: файлов {len(files)}", file=sys.stderr,
          flush=True)
    started = time.time()
    proc = subprocess.run(argv, cwd=str(tree_root), env=env,
                          capture_output=True, text=True, timeout=timeout_s)
    outcomes = parse_outcomes(proc.stdout)
    print(f"[прибор] сцена {label} завершена за {time.time() - started:.0f}с: "
          f"код {proc.returncode}, вердиктов {len(outcomes)}",
          file=sys.stderr, flush=True)
    return outcomes, proc.stdout[-6000:], proc.returncode


def differential(tree_root: Path, files: list[str], *, timeout_s: int,
                 skip_canary: bool = False, runner=None,
                 canary_fn=None, plant=None, unplant=None,
                 scenes: Optional[list] = None) -> dict:
    """Два прогона одной поверхности: дерево как есть и дерево ВЫРОСШЕЕ.

    Член класса — тот, у кого МЕНЯЕТСЯ вердикт. Исчезновение имени и переход
    в ``skipped`` считаются сменой вердикта наравне с покраснением.

    **Сцена — ВХОД, а не константа** (ADR-1183). Умолчание не двигается ни
    байтом: это ОДИН файл :data:`GROWN_REL`, которым объявлен класс. Контроль
    ряда подаёт свой набор (:func:`row_scene_files`), и набор ПЕЧАТАЕТСЯ: без
    этого «накрыто 12 из 15» было бы числом без прибора, которым снято.
    """
    tree_root = tree_root.resolve()
    head = {"tree_root": str(tree_root), "files": list(files),
            "scene": GROWN_REL, "scenes": list(scenes or [GROWN_REL])}
    if not files:
        return {**head, "status": "UNMEASURED",
                "reason": "поверхность пуста — мерить нечего"}
    run = runner or run_pytest
    plant = plant or (lambda r: apply_scene(r, "grown"))
    unplant = unplant or drop_scene
    if not skip_canary:
        can = (canary_fn or canary)(tree_root, timeout_s=timeout_s,
                                    plant=plant, unplant=unplant)
        head["canary"] = can
        if can.get("status") != "MEASURED":
            return {**head, "status": "UNMEASURED",
                    "reason": f"канарейка сцены: {can.get('reason')}"}
    unplant(tree_root)
    base, base_tail, base_rc = run(tree_root, files,
                                   timeout_s=timeout_s, label="base")
    plant(tree_root)
    try:
        grown, grown_tail, grown_rc = run(tree_root, files,
                                          timeout_s=timeout_s, label="grown")
    finally:
        unplant(tree_root)
    names = sorted(set(base) | set(grown))
    changed: list[dict] = []
    for name in names:
        before = base.get(name, "ABSENT")
        after = grown.get(name, "ABSENT")
        if before != after:
            changed.append({"nodeid": name, "base": before, "grown": after})
    members = sorted({c["nodeid"].split("::")[0] for c in changed})
    return {
        **head,
        "status": "MEASURED",
        "base": {"verdicts": len(base), "rc": base_rc, "tail": base_tail},
        "grown": {"verdicts": len(grown), "rc": grown_rc, "tail": grown_tail},
        # ПОИМЁННЫЕ вердикты обеих сторон. Без них «вердикт не менялся»
        # неотличимо от «бомба не была зелёной ни на одной стороне», а это
        # РАЗНЫЕ утверждения: первое — о дереве, второе — о приборе.
        "base_verdicts": dict(base),
        "grown_verdicts": dict(grown),
        "changed": changed,
        "member_files": members,
        "counts": {"names_seen": len(names), "changed": len(changed),
                   "member_files": len(members),
                   "to_skipped": sum(1 for c in changed
                                     if c["grown"] == "SKIPPED"),
                   "vanished": sum(1 for c in changed
                                   if c["grown"] == "ABSENT")},
    }


# --------------------------------------------------------------------------- #
# Печать
# --------------------------------------------------------------------------- #

def _print_surface(res: dict) -> None:
    if res.get("status") != "MEASURED":
        print(f"❌ НЕ ИЗМЕРЕНО: {res.get('reason')}")
        return
    cnt = res["counts"]
    print(f"поверхность класса «литерал соседа на ЖИВОМ корне» "
          f"({res['test_dir']} в {res['repo_root']}):")
    print(f"  на ЖИВОМ корне: {cnt['on_live_root']} файл(ов), "
          f"площадок {cnt['sites_on_live_root']}")
    print(f"  литерал только на СВОЕЙ сцене (не предмет): {cnt['scene_only']}")
    print(f"  из них несут и ПРОИЗВОДИТЕЛЯ соседа: {cnt['producer_present']}")
    print(f"  НЕ ИЗМЕРЕНО (не прочитан / не разобран): {cnt['unmeasured']}")
    for row in res["files"]:
        if row.get("unmeasured"):
            print(f"  [НЕ ИЗМЕРЕНО] {row['file']}: {row['unmeasured']}")
            continue
        if DOOR_LITERAL_LIVE not in row.get("doors", []):
            continue
        live = [s for s in row["sites"] if s["door"] == DOOR_LITERAL_LIVE]
        mark = "+произв." if DOOR_PRODUCER in row["doors"] else ""
        print(f"  [{len(live):2d} площ.] {row['file']} {mark}")
        for site in live[:6]:
            print(f"        :{site['line']} {site['callee']}"
                  f"({site['declared']})")


def _print_differential(res: dict) -> None:
    if res.get("status") != "MEASURED":
        print(f"❌ КЛАСС НЕ ИЗМЕРЕН: {res.get('reason')}")
        can = res.get("canary") or {}
        if can:
            print(f"   канарейка: {json.dumps(can, ensure_ascii=False)}")
        return
    cnt = res["counts"]
    can = res.get("canary") or {}
    print(f"дифференциальный замер (дерево {res['tree_root']}):")
    if can:
        print(f"  канарейка сцены: население первого шага "
              f"{can.get('base_sites')} → {can.get('grown_sites')} "
              f"(сдвиг {can.get('delta')})")
    print(f"  имён в обоих прогонах: {cnt['names_seen']}, "
          f"СМЕНИЛИ вердикт: {cnt['changed']} "
          f"(в skipped {cnt['to_skipped']}, исчезли {cnt['vanished']})")
    print(f"  ЧЛЕНОВ КЛАССА (файлов): {cnt['member_files']}")
    for row in res["changed"]:
        print(f"    {row['base']:>8} → {row['grown']:<8} {row['nodeid']}")


# --------------------------------------------------------------------------- #
# Объявление
# --------------------------------------------------------------------------- #

# --------------------------------------------------------------------------- #
# ТАКТ ПОВЕРХНОСТИ (ADR-920, заказ G908 п. 6)
# --------------------------------------------------------------------------- #

#: Исходы сверки «поверхность дерева ↔ поверхность объявления». Третий — НЕ
#: «совпало»: объявление, не несущее площадок, ответа о поверхности не имеет.
TACT_AGREES = "AGREES"
TACT_DIVERGED = "DIVERGED"
TACT_UNMEASURED = "UNMEASURED"


def site_key(file: str, callee: str, declared) -> str:
    """Личность площадки. **Строка НЕ входит в ключ — и это несущее решение.**

    Площадка переезжает на другую строку от любой правки выше неё, и ключ,
    включивший ``lineno``, краснел бы от сдвига строк — то есть был бы ровно
    тем литералом, устаревающим молча, против которого написан весь прибор.
    Личность площадки задают ТРИ вещи, не меняющиеся от переформатирования:
    файл, зовомый шаг и ЧИСЛА, которыми подан сосед.
    """
    nums = ",".join(str(int(n)) for n in (declared or []))
    return f"{file}::{callee}({nums})"


def surface_sites(surface: dict) -> list[dict]:
    """Площадки ЖИВОГО корня из замера поверхности — перечнем с кратностью.

    Кратность несётся ЧИСЛОМ (``count``), а не повтором ключа: 30.09 одна и
    та же площадка ``document_field_reader_in_file([16, 10])`` стояла в файле
    ПЯТЬ раз, и перечень без кратности назвал бы «8 площадок» и «4 площадки»
    одинаковым множеством.

    ``lines`` несётся для ЧЕЛОВЕКА и в ключ не входит (см. :func:`site_key`).
    """
    if surface.get("status") != "MEASURED":
        return []
    rows: dict[str, dict] = {}
    for entry in surface.get("files") or []:
        path = entry.get("file")
        for site in entry.get("sites") or []:
            if site.get("door") != DOOR_LITERAL_LIVE:
                continue
            key = site_key(path, site.get("callee", ""), site.get("declared"))
            row = rows.setdefault(key, {"key": key, "file": path,
                                        "callee": site.get("callee", ""),
                                        "declared": list(site.get("declared")
                                                         or []),
                                        "count": 0, "lines": []})
            row["count"] += 1
            if site.get("line") is not None:
                row["lines"].append(int(site["line"]))
    for row in rows.values():
        row["lines"].sort()
    return [rows[k] for k in sorted(rows)]


def surface_divergence(declaration: dict, surface: dict) -> dict:
    """Расходится ли ПОВЕРХНОСТЬ дерева с той, о которой объявление отвечало.

    Это и есть ТАКТ класса (ADR-920): объявление перестаёт отвечать не когда
    сдвинулся календарь, а когда сдвинулась поверхность. Замер 04.11 показал,
    почему вопрос задаётся ПЛОЩАДКАМ, а не файлам: за 30 дней перечень файлов
    не изменился (3 и 3), а площадок стало **8 → 4**, и исчезнувший ключ
    ``document_field_reader_in_file([16, 10])`` — ровно бомба ADR-916.
    Файловая сверка на этом окне ответила бы «поверхность не менялась».

    Три исхода различимы (инв. #17):

    * :data:`TACT_AGREES` — совпало (в том числе «совпало и пусто»);
    * :data:`TACT_DIVERGED` — названы ПОЯВИВШИЕСЯ и ИСЧЕЗНУВШИЕ ключи;
    * :data:`TACT_UNMEASURED` — поверхность не измерена ЛИБО объявление
      площадок не несёт (объявление старше этого правила). «Площадок нет» и
      «поля нет» — разные утверждения, и второе ответом не является.
    """
    if surface.get("status") != "MEASURED":
        return {"status": TACT_UNMEASURED,
                "unmeasured_class": "surface_not_measured",
                "reason": surface.get("reason")
                or f"замер поверхности дал {surface.get('status')!r}"}
    if "surface_sites" not in declaration:
        return {"status": TACT_UNMEASURED,
                "unmeasured_class": "declaration_has_no_sites",
                "reason": "объявление не несёт поля 'surface_sites' — оно "
                          "старше такта поверхности (ADR-920) и о площадках "
                          "не отвечало; перемерить "
                          "`--declare-surface <объявление>`"}
    declared_sites = declaration.get("surface_sites")
    if not isinstance(declared_sites, list):
        return {"status": TACT_UNMEASURED,
                "unmeasured_class": "declaration_sites_not_a_list",
                "reason": f"'surface_sites' не перечень: "
                          f"{type(declared_sites).__name__}"}
    was = {str(r.get("key")): int(r.get("count") or 0)
           for r in declared_sites if isinstance(r, dict)}
    now = {r["key"]: r["count"] for r in surface_sites(surface)}
    # Кратность печатается РЯДОМ с ключом: 30.09 исчезнувшая площадка стояла
    # в файле ПЯТЬ раз, и ключ без числа назвал бы её одной.
    appeared = sorted(f"{k} ×{now[k]}" for k in now if k not in was)
    vanished = sorted(f"{k} ×{was[k]}" for k in was if k not in now)
    recounted = sorted(f"{k}: {was[k]} → {now[k]}"
                       for k in set(was) & set(now) if was[k] != now[k])
    status = (TACT_DIVERGED if (appeared or vanished or recounted)
              else TACT_AGREES)
    return {"status": status, "appeared": appeared, "vanished": vanished,
            "recounted": recounted,
            "declared_site_count": sum(was.values()),
            "measured_site_count": sum(now.values())}


#: Исходы вопроса «объявление назвало ТАКТ». Третий — НЕ «такта нет»:
#: читателя, чей файл не разобрался, судить нечем.
TACT_FORM_OK = "OK"
TACT_FORM_ABSENT = "ABSENT"
TACT_FORM_UNMEASURED = "UNMEASURED"

#: Формы такта, и они РАВНОПРАВНЫ. Календарь отвечает «прошло ли N часов»,
#: триггер — «сдвинулось ли то, о чём объявление отвечало». Второе и есть
#: предмет ADR-920; первое остаётся законным для объявления, чья поверхность
#: в дереве не живёт (так устроен класс ADR-913: его поверхность — дефектная
#: часть прогона CI, спросить её из набора нельзя).
TACT_FORM_CALENDAR = "calendar"
TACT_FORM_TRIGGER = "trigger"


def _reader_check(reader: str, repo_root: Path) -> tuple[str, str]:
    """Существует ли НАЗВАННЫЙ читатель такта. Урок ADR-918 дословно.

    Там маркером был назван сборщик, которого не существовало НИКОГДА, и
    объявление всё это время было запиской. Поэтому читателя в форме
    ``<путь>::<имя>`` проверяет РАЗБОР файла, а не подстрока.

    Четыре ответа, и они разные:

    * ``verified`` — файл на месте, имя найдено разбором;
    * ``missing`` — файла нет либо имени в нём нет: читатель есть ЗАПИСКА;
    * ``unparsable`` — файл не прочитан / не разобран ⇒ судить нечем
      (третий исход, инв. #17);
    * ``unverifiable_form`` — читатель назван не путём, а именем шага цикла
      («шаг 0-офис»). Это законно и подделкой не является, но и проверкой
      НЕ ЯВЛЯЕТСЯ: ответ несётся наружу, чтобы «не проверено» не читалось
      как «проверено».
    """
    parts = reader.split("::")
    if len(parts) != 2 or not parts[0].endswith(".py") or not parts[1].strip():
        return "unverifiable_form", (
            f"читатель назван не путём `<файл.py>::<имя>`, а свободным "
            f"именем {reader!r} — существование не проверялось")
    relpath, attr = parts[0].strip(), parts[1].strip()
    path = repo_root / relpath
    if not path.is_file():
        return "missing", f"файла читателя нет в дереве: {relpath}"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SyntaxError) as exc:
        return "unparsable", (f"файл читателя не разобран: "
                              f"{type(exc).__name__}: {exc}")
    wanted = attr.split(".")[0]
    found = any(isinstance(node, (ast.ClassDef, ast.FunctionDef,
                                  ast.AsyncFunctionDef))
                and node.name == wanted
                for node in tree.body)
    if not found:
        return "missing", (f"имя {attr!r} в {relpath} разбором не найдено — "
                           f"читатель есть ЗАПИСКА, а не механизм")
    return "verified", f"{relpath}::{attr}"


def tact_form(declaration: dict, repo_root: Path | None = None) -> dict:
    """Назвало ли объявление ТАКТ — и назвало ли его МЕХАНИЗМОМ.

    **Единственная дверь этого вопроса** (ADR-920, заказ G909 п. 2). До неё
    копий было ДВЕ и они РАСХОДИЛИСЬ: сторож объявления требовал
    ``trigger == "surface_divergence"`` и ``max_age_h is None``, а проба
    приёмки — непустой ``max_age_h``; одно и то же объявление было у одной
    копии верным, а у другой — «без такта». Это ровно тот второй экземпляр
    числа, против которого написан ADR-912: мерка, которой сторож мерит сам
    себя.

    **Формы такта равноправны, и выбор между ними — ЗАМЕР, а не вкус.**
    Календарь отвечает на вопрос «прошло ли N часов», и для класса, чья
    поверхность в дереве не живёт, другого вопроса нет. Триггер отвечает
    «сдвинулось ли то, о чём объявление отвечало», и замер 04.11 (359 новых
    тест-файлов за 30 дней против 4 площадок поверхности) показал, что для
    класса, живущего в дереве, календарный такт либо пропускает рост на P−1
    дней, либо платит 23 мин за наблюдение, в котором ничего не двинулось.

    **Триггер проверяется ПРИБОРОМ, а не словом.** Названное событие обязано
    быть настоящей дверью этого модуля, читатель — существовать (разбором,
    :func:`_reader_check`), а у объявления обязаны быть СВОИ якоря сверки
    (``surface_sha`` · ``surface_measured_at`` · ``surface_sites``): триггеру
    без якорей сверять не с чем, и это записка, а не такт.

    **Отказ от календаря обязан назвать ЦЕНУ** (``max_age_h_rejected_because``).
    Поле, пропущенное молча, и поле, объявленное пустым с причиной, — разные
    утверждения (инв. #17); второе есть решение, первое — недосмотр.

    Три исхода различимы: :data:`TACT_FORM_OK` · :data:`TACT_FORM_ABSENT`
    (с НАЗВАННОЙ причиной) · :data:`TACT_FORM_UNMEASURED` (файл читателя не
    разобран — судить нечем).
    """
    root = Path(repo_root) if repo_root is not None else _repo_root()
    tact = declaration.get("tact")
    if not isinstance(tact, dict):
        return {"status": TACT_FORM_ABSENT, "form": None,
                "reason": f"поля `tact` нет либо оно не словарь: "
                          f"{type(tact).__name__}"}
    reader = str(tact.get("reader") or "").strip()
    if not reader:
        return {"status": TACT_FORM_ABSENT, "form": None,
                "reason": "такт не назвал ЧИТАТЕЛЯ (`tact.reader`)"}
    check, detail = _reader_check(reader, root)
    if check == "unparsable":
        return {"status": TACT_FORM_UNMEASURED, "form": None,
                "reader_check": check, "reason": detail}

    trigger = str(tact.get("trigger") or "").strip()
    max_age = tact.get("max_age_h")
    calendar_named = isinstance(max_age, (int, float)) and max_age > 0

    if trigger:
        problems = []
        if not callable(globals().get(trigger)):
            problems.append(f"событие {trigger!r} дверью прибора не является "
                            f"— такого имени в {__name__} нет")
        missing_anchors = [name for name in
                           ("surface_sha", "surface_measured_at")
                           if not str(declaration.get(name) or "").strip()]
        if not isinstance(declaration.get("surface_sites"), list):
            missing_anchors.append("surface_sites")
        if missing_anchors:
            problems.append("у триггера нет СВОИХ якорей сверки "
                            f"({', '.join(missing_anchors)}) — сверять не с "
                            "чем, и это записка, а не такт")
        if check != "verified":
            problems.append(f"читатель триггера не подтверждён: {detail}")
        if not calendar_named and not str(
                tact.get("max_age_h_rejected_because") or "").strip():
            problems.append("календарный такт отвергнут БЕЗ названной цены "
                            "(`max_age_h_rejected_because`) — тогда это не "
                            "решение, а пропущенное поле")
        if problems:
            return {"status": TACT_FORM_ABSENT, "form": None,
                    "reader_check": check, "reason": " · ".join(problems)}
        return {"status": TACT_FORM_OK, "form": TACT_FORM_TRIGGER,
                "reader_check": check, "reader": reader, "trigger": trigger,
                "reason": (f"такт — событие {trigger!r}, читатель {detail}, "
                           f"цена {tact.get('price_s')} с")}

    if calendar_named:
        if check == "missing":
            return {"status": TACT_FORM_ABSENT, "form": None,
                    "reader_check": check, "reason": detail}
        return {"status": TACT_FORM_OK, "form": TACT_FORM_CALENDAR,
                "reader_check": check, "reader": reader,
                "reason": (f"такт — календарный предел {max_age} ч, читатель "
                           f"{reader}"
                           + ("" if check == "verified"
                              else f" (НЕ ПРОВЕРЕН: {detail})"))}

    return {"status": TACT_FORM_ABSENT, "form": None, "reader_check": check,
            "reason": ("такт не назвал НИ события (`tact.trigger`), НИ "
                       "календарного предела (`tact.max_age_h`) — замер "
                       "устареет МОЛЧА")}


def surface_half(surface: dict, *, sha: str, measured_at: str) -> dict:
    """Половина объявления, которую мерит ДЕШЁВАЯ дверь — со своим замером.

    У половины СВОИ ``sha`` и момент: цена замера различается в ~56 раз
    (24.6 с против 23 мин, замер 04.11), и общий момент на оба замера
    утверждал бы, что дорогая половина перемерена тогда же.
    """
    counts = surface.get("counts") or {}
    sites = surface_sites(surface)
    return {
        # ТАКТ объявления — ИМЕНЕМ читателя и СОБЫТИЕМ, а не часами.
        # `max_age_h` объявлен `None` НАМЕРЕННО и с причиной: замер 04.11
        # показал, что календарь отвечает на другой вопрос (класс меняется от
        # правки дерева, не от хода времени), а такт периода P либо пропускает
        # рост на P−1 дней, либо платит 23 мин за наблюдение, в котором ничего
        # не двинулось. Пустое поле и ОБЪЯВЛЕННОЕ пустым — разные вещи
        # (инв. #17): здесь второе, и рядом названа цена отвергнутого пути.
        "tact": {
            "reader": ("spa_core/tests/test_literal_neighbour_class_ratchet.py"
                       "::SurfaceTactTest"),
            "trigger": "surface_divergence",
            "max_age_h": None,
            "max_age_h_rejected_because": (
                "ADR-920: класс меняется от правки дерева, а не от хода "
                "календаря; за 30 дней до 04.11 в набор пришло 359 новых "
                "тест-файлов при 4 площадках поверхности — почти каждый такт "
                "периода заплатил бы 23 мин впустую"),
            "price_s": 25,
            "adr": "ADR-920",
        },
        "surface_files": list(surface.get("surface_files") or []),
        "surface_count": int(counts.get("on_live_root", 0)),
        "surface_sites": sites,
        "surface_site_count": sum(r["count"] for r in sites),
        "surface_unmeasured": int(counts.get("unmeasured", 0)),
        "surface_sha": sha,
        "surface_measured_at": measured_at,
    }


def _print_tact(target: Path, tact: dict) -> None:
    """Печать такта. «НЕ ИЗМЕРЕНО» никогда не выдаётся за «совпало»."""
    status = tact.get("status")
    if status == TACT_UNMEASURED:
        print(f"❌ ТАКТ НЕ ИЗМЕРЕН ({target}): "
              f"{tact.get('unmeasured_class')} — {tact.get('reason')}")
        return
    head = ("✅ поверхность совпала с объявлением"
            if status == TACT_AGREES else
            "⚠️  ПОВЕРХНОСТЬ РАСХОДИТСЯ с объявлением")
    print(f"{head} ({target}): объявлено площадок "
          f"{tact.get('declared_site_count')}, измерено "
          f"{tact.get('measured_site_count')}")
    for label, rows in (("ПОЯВИЛИСЬ", tact.get("appeared")),
                        ("ИСЧЕЗЛИ", tact.get("vanished")),
                        ("СМЕНИЛИ КРАТНОСТЬ", tact.get("recounted"))):
        for row in rows or []:
            print(f"    [{label}] {row}")


def row_half(doc: dict, pcr: dict, *, tree_root: Path) -> dict:
    """Половина объявления про контроль — СОБРАННАЯ, а не дописанная.

    Прежняя половина (`status` / `declared` / `flipped`) переносится как
    есть: её мерил ДРУГОЙ прогон, и перезаписать её числами этого значило бы
    выдать один замер за другой. Новое здесь только ряд.
    """
    old = doc.get("positive_control") or {}
    return {
        "status": old.get("status"),
        "declared": old.get("declared"),
        "flipped": list(old.get("flipped") or []),
        "steps_covered": list(pcr.get("steps_covered") or []),
        "row": list(pcr.get("row") or []),
        # У каждого шага остаётся ПРИЧИНА: сводное число без имён и есть та
        # форма, в которой «накрыто 6 из 15» читается как успех.
        "steps": {c: {k: v for k, v in s.items()
                      if k in ("status", "func", "reason", "flipped",
                               "base_verdict", "grown_verdict")}
                  for c, s in (pcr.get("steps") or {}).items()},
        "row_measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "row_tree_root": str(tree_root.resolve()),
        "row_chain_s": pcr.get("chain_s"),
        "row_canary": {k: v for k, v in (pcr.get("canary") or {}).items()
                       if k in ("base_sites", "grown_sites", "delta")},
        # Набор сцен, которым снято «накрыто N из M». Без него число
        # объявлено без прибора, и следующий цикл не узнает, ТЕМ ЖЕ ли
        # возмущением мерил (ADR-1183).
        "row_scenes": list(pcr.get("scenes") or []),
    }


def row_write_back(target: Path, pcr: dict, *,
                   tree_root: Path) -> tuple[int, str]:
    """Запись половины в СУЩЕСТВУЮЩЕЕ объявление — с тремя своими отказами.

    Отказы живут ЗДЕСЬ, а не в ``main()``, нарочно: в ``main()`` их прикрывал
    более ранний возврат по НЕ ИЗМЕРЕННОМУ ряду, и сцена, спрашивающая только
    код возврата, зеленела бы при любом из них снятом. Замер #1335: ровно так
    выжили две мутации из восемнадцати — дыра СЦЕНЫ, не кода.

    Возвращает ``(код, строка)``; код 0 — записано.
    """
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except Exception as exc:                        # noqa: BLE001
        return 2, (f"❌ объявление не прочитано: {type(exc).__name__}: {exc}")
    if "members" not in doc:
        # Та же причина, что у --declare-surface: создавать объявление с нуля
        # этот режим права не имеет.
        return 2, ("❌ контроль ряда НЕ записан: это не объявление класса "
                   "(нет поля 'members')")
    if pcr.get("status") != "MEASURED":
        # Записать «накрыто 0» от НЕ ИЗМЕРЕННОГО прогона значило бы выдать
        # слепоту прибора за свойство ряда.
        return 2, (f"❌ контроль ряда НЕ записан: не измерен "
                   f"({pcr.get('reason')})")
    half = row_half(doc, pcr, tree_root=tree_root)
    doc["positive_control"] = half
    target.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    return 0, (f"контроль ряда записан: {target} (накрыто "
               f"{len(half['steps_covered'])} из {len(half['row'])})")


def _print_row_control(pcr: dict) -> None:
    """Контроль РЯДА словами. Ненакрытый шаг называется ПОИМЁННО.

    Сводное число без имён и есть та форма, в которой «накрыто 13 из 15»
    читается как успех: два невидимых шага прячутся в сумме, а «членов 0»
    о них — НЕ ИЗМЕРЕНО, не ответ.
    """
    if pcr.get("status") != "MEASURED":
        print(f"❌ НЕ ИЗМЕРЕНО: контроль ряда — {pcr.get('reason')}")
        for const, st in sorted((pcr.get("steps") or {}).items()):
            print(f"    [{st.get('status')}] {const}: {st.get('reason')}")
        return
    c = pcr.get("counts") or {}
    print(f"ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ РЯДА `UNMEASURED_*_POPULATION` "
          f"(перечень шагов — у производителя, не литералом)")
    print(f"  шагов ряда: {c.get('row')}  ·  бомба КРАСНЕЕТ: "
          f"{c.get('covered')}  ·  НЕ краснеет: {c.get('not_red')}  ·  "
          f"НЕ ИЗМЕРЕНО: {c.get('unmeasured')}")
    print(f"  цепочка соседей снята за {pcr.get('chain_s')} с; канарейка "
          f"сцены сдвинула население на "
          f"{(pcr.get('canary') or {}).get('delta')}")
    print(f"  сцен роста: {c.get('scenes')} — число, которым снят вердикт, "
          f"обязано называть ПРИБОР:")
    for rel in pcr.get("scenes") or []:
        print(f"        {rel}")
    for const, st in sorted((pcr.get("steps") or {}).items()):
        if st.get("status") == ROW_RED:
            print(f"  ✅ {const} [{st.get('func')}]")
    for const, st in sorted((pcr.get("steps") or {}).items()):
        if st.get("status") == ROW_NOT_RED:
            print(f"  🔎 НЕ КРАСНЕЕТ {const} [{st.get('func')}]: "
                  f"{st.get('reason')}")
    for const, st in sorted((pcr.get("steps") or {}).items()):
        if st.get("status") == ROW_UNMEASURED:
            print(f"  ❌ НЕ ИЗМЕРЕНО {const} [{st.get('func')}]: "
                  f"{st.get('reason')}")
    if c.get("covered") != c.get("row"):
        print(f"  🔎 НАХОДКА: ряд накрыт НЕ ЦЕЛИКОМ — у ненакрытых шагов "
              f"«членов 0» есть НЕ ИЗМЕРЕНО, а не ответ")


def declaration_from_measurement(surface: dict, diff: dict, *, sha: str,
                                 measured_at: str,
                                 positive_control: Optional[dict] = None) -> dict:
    """Объявление класса ИМЕНАМИ — то, что читает сторож.

    Объявление несёт и ПОВЕРХНОСТЬ, и ЧЛЕНОВ: «кандидат» и «член» — разные
    числа, и слить их значило бы выдать вилку за замер.
    """
    members = [{"nodeid": c["nodeid"],
                "file": c["nodeid"].split("::")[0],
                "base": c["base"], "grown": c["grown"],
                "measured_in": f"{sha} · сцена {GROWN_REL}"}
               for c in (diff.get("changed") or [])]
    return {
        "order": "G907.2",
        "sha": sha,
        "measured_at": measured_at,
        "tree_root": diff.get("tree_root"),
        "scene": GROWN_REL,
        "canary": {k: v for k, v in (diff.get("canary") or {}).items()
                   if k in ("base_sites", "grown_sites", "delta")},
        # Чем доказано, что «членов 0» есть ответ о НАБОРЕ, а не о приборе.
        "positive_control": {
            "status": (positive_control or {}).get("status"),
            "declared": (positive_control or {}).get("declared"),
            "flipped": [c["nodeid"] for c in (positive_control or {}).get(
                "changed") or []],
        },
        # Половина объявления, которую мерит ДЕШЁВАЯ дверь, — вместе со
        # своим sha и моментом: у неё СВОЙ такт (ADR-920).
        **surface_half(surface, sha=sha, measured_at=measured_at),
        # Что РЕАЛЬНО прогнано. Совпадать с поверхностью не обязано: правило
        # поверхности уточнялось ПОСЛЕ запуска прогона, и надмножество
        # прогнанного — замер, а не описка. Молчаливое равенство двух полей
        # сделало бы «прогнали другое» неотличимым от «прогнали это».
        "differential_files": list(diff.get("files") or []),
        "member_files": list(diff.get("member_files") or []),
        "members": members,
        "member_count": len(members),
        # Потолок живёт ТОЛЬКО здесь: вторая его копия в коде и есть тот
        # счётный потолок, который устаревает НА ДЕНЬ ДОСТАВКИ (ADR-912).
        "upper_bound": len(members),
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--surface", action="store_true",
                    help="разобрать поверхность (AST, дешево)")
    ap.add_argument("--canary", action="store_true",
                    help="спросить, сдвигает ли сцена население первого шага")
    ap.add_argument("--differential", action="store_true",
                    help="прогнать поверхность ДВАЖДЫ: как есть и в выросшем дереве")
    ap.add_argument("--positive-control", action="store_true",
                    help="собрать БОМБУ с населением дерева и потребовать, "
                         "чтобы дифференциал её НАШЁЛ")
    ap.add_argument("--positive-control-row", action="store_true",
                    help="собрать бомбу у КАЖДОГО шага ряда "
                         "UNMEASURED_*_POPULATION и потребовать, чтобы "
                         "дифференциал нашёл её у каждого")
    ap.add_argument("--declare-row", default=None, metavar="ОБЪЯВЛЕНИЕ",
                    help="перемерить контроль РЯДА у существующего "
                         "объявления и записать `positive_control."
                         "steps_covered` обратно; дорогая половина (члены) "
                         "не трогается")
    ap.add_argument("--repo-root", default=None,
                    help="дерево, у которого спрашивается ПОВЕРХНОСТЬ")
    ap.add_argument("--tree-root", default=None,
                    help="ОДНОРАЗОВОЕ дерево, в котором идут прогоны и сцена")
    ap.add_argument("--files", nargs="*", default=None,
                    help="поверхность вручную (иначе берётся у --surface)")
    ap.add_argument("--timeout-s", type=int, default=7200)
    ap.add_argument("--skip-canary", action="store_true",
                    help="не спрашивать канарейку (только для контролей прибора)")
    ap.add_argument("--json", dest="as_json", action="store_true")
    ap.add_argument("--declare", default=None,
                    help="записать объявление класса в указанный файл")
    ap.add_argument("--surface-tact", default=None, metavar="ОБЪЯВЛЕНИЕ",
                    help="спросить ТАКТ: расходится ли поверхность дерева с "
                         "поверхностью указанного объявления (ADR-920)")
    ap.add_argument("--declare-surface", default=None, metavar="ОБЪЯВЛЕНИЕ",
                    help="перемерить ДЕШЁВУЮ половину существующего "
                         "объявления (площадки поверхности) и записать её "
                         "обратно; дорогая половина (члены) не трогается")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else _repo_root()
    out: dict = {}
    rc = 0

    if (args.surface or args.differential or args.declare
            or args.surface_tact or args.declare_surface):
        surface = measure_surface(repo_root)
        out["surface"] = surface
        if args.surface and not args.as_json:
            _print_surface(surface)
        if surface.get("status") != "MEASURED":
            if args.as_json:
                print(json.dumps(out, ensure_ascii=False, indent=2))
            return 2
    else:
        surface = {}

    if args.canary and not args.differential:
        tree = Path(args.tree_root or repo_root)
        can = canary(tree, timeout_s=args.timeout_s)
        out["canary"] = can
        if not args.as_json:
            print(f"канарейка сцены ({tree}): {json.dumps(can, ensure_ascii=False)}")
        if can.get("status") != "MEASURED":
            rc = 2

    if args.positive_control:
        if not args.tree_root:
            print("❌ НЕ ИЗМЕРЕНО: --positive-control требует --tree-root")
            return 2
        pc = positive_control(Path(args.tree_root), timeout_s=args.timeout_s)
        out["positive_control"] = pc
        if not args.as_json:
            print(f"положительный контроль пайплайна: {pc.get('status')} "
                  f"(литерал {pc.get('declared')})")
            for row in pc.get("changed") or []:
                print(f"    {row['base']:>8} → {row['grown']:<8} {row['nodeid']}")
            if pc.get("reason"):
                print(f"    причина: {pc['reason']}")
        if pc.get("status") != "MEASURED":
            rc = 2

    if args.differential:
        if not args.tree_root:
            print("❌ НЕ ИЗМЕРЕНО: --differential требует --tree-root "
                  "(одноразовое дерево; дерево доставки под прибор не отдаётся)")
            return 2
        files = args.files if args.files else list(surface.get("surface_files") or [])
        diff = differential(Path(args.tree_root), files,
                            timeout_s=args.timeout_s,
                            skip_canary=args.skip_canary)
        out["differential"] = diff
        if not args.as_json:
            _print_differential(diff)
        if diff.get("status") != "MEASURED":
            rc = 2
        elif diff["counts"]["member_files"]:
            rc = 1

    if args.surface_tact:
        target = Path(args.surface_tact)
        try:
            doc = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"❌ НЕ ИЗМЕРЕНО: объявление {target} не прочитано — "
                  f"{type(exc).__name__}: {exc}")
            return 2
        tact = surface_divergence(doc, surface)
        out["surface_tact"] = tact
        if not args.as_json:
            _print_tact(target, tact)
        if tact["status"] == TACT_UNMEASURED:
            return 2
        if tact["status"] == TACT_DIVERGED:
            rc = 1

    if args.declare_surface:
        target = Path(args.declare_surface)
        try:
            doc = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"❌ половина НЕ записана: объявление {target} не прочитано "
                  f"— {type(exc).__name__}: {exc}")
            return 2
        if not isinstance(doc, dict) or "members" not in doc:
            # Создавать объявление с нуля этот режим ПРАВА НЕ ИМЕЕТ: дорогая
            # половина мерится только дифференциалом, и пустые «члены»,
            # написанные дешёвой дверью, читались бы как «класс пуст».
            print("❌ половина НЕ записана: это не объявление класса "
                  "(нет поля 'members') — дорогую половину дешёвая дверь "
                  "не мерит и выдумывать не вправе")
            return 2
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo_root),
                             capture_output=True, text=True).stdout.strip()
        doc.update(surface_half(
            surface, sha=sha,
            measured_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
        target.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print(f"дешёвая половина объявления перемерена и записана: {target} "
              f"(файлов {doc['surface_count']}, площадок "
              f"{doc['surface_site_count']})")

    if args.positive_control_row or args.declare_row:
        if not args.tree_root:
            print("❌ НЕ ИЗМЕРЕНО: контроль ряда требует --tree-root "
                  "(ОДНОРАЗОВОЕ дерево: прибор ставит в него бомбы и сцену)")
            return 2
        pcr = positive_control_row(Path(args.tree_root),
                                   timeout_s=args.timeout_s)
        out["positive_control_row"] = pcr
        if not args.as_json:
            _print_row_control(pcr)
        if pcr.get("status") != "MEASURED":
            rc = 2
        elif (pcr.get("counts") or {}).get("covered") != (
                pcr.get("counts") or {}).get("row"):
            # Накрыт НЕ ВЕСЬ ряд — это находка, а не согласие: у ненакрытого
            # шага «членов 0» есть НЕ ИЗМЕРЕНО (инв. #17).
            rc = 1

    if args.declare_row:
        rc_w, line = row_write_back(
            Path(args.declare_row), out.get("positive_control_row") or {},
            tree_root=Path(args.tree_root))
        print(line)
        if rc_w:
            return rc_w

    if args.declare:
        diff = out.get("differential") or {}
        if diff.get("status") != "MEASURED":
            print("❌ объявление НЕ записано: дифференциальный замер не измерен")
            return 2
        pc = out.get("positive_control") or {}
        if pc.get("status") != "MEASURED":
            # Объявление без доказанной находчивости пайплайна утверждало бы
            # «членов 0» о НАБОРЕ, не умея отличить это от «прибор слеп».
            print("❌ объявление НЕ записано: положительный контроль пайплайна "
                  f"не пройден ({pc.get('status')}: {pc.get('reason')}) — "
                  "звать с --positive-control")
            return 2
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo_root),
                             capture_output=True, text=True).stdout.strip()
        doc = declaration_from_measurement(
            surface, diff, sha=sha, positive_control=pc,
            measured_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        Path(args.declare).write_text(
            json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        print(f"объявление записано: {args.declare}")

    if args.as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    if not (args.surface or args.canary or args.differential or args.declare
            or args.positive_control or args.surface_tact
            or args.declare_surface or args.positive_control_row
            or args.declare_row):
        ap.print_help()
        return 2
    return rc


if __name__ == "__main__":                               # pragma: no cover
    raise SystemExit(main())
