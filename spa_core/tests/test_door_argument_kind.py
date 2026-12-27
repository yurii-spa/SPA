# -*- coding: utf-8 -*-
"""Приёмка ADR-1339: ЧЕМ ИМЕННО прибор семейства зовёт дверь доставки.

Предмет. Оба прибора семейства (`scripts/origin_tip_read_census.py` —
ось порождений, `scripts/tree_index_cost_census.py` — оси чтения и обхода)
звали КАЖДУЮ из тринадцати дверей ОДНИМ соглашением: список уезжающих путей.
Двенадцать дверей объявляют первым параметром `list`, а тринадцатая —
`enforce_delivery_parses_under_declared_python` — объявляет `dict`, СЛЕПОК
`путь → bytes`, уже снятый ЕДИНСТВЕННОЙ дверью ADR-774. Отсюда
``AttributeError: 'list' object has no attribute 'items'`` и ВЕЧНОЕ
«НЕ ИЗМЕРЕНО» по ОБЕИМ осям у ОБОИХ приборов (замер #1523, воспроизведён
своим зовом на вершине `6e01c36e9`).

Каждая проба — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: сцена воспроизводит состояние, ради
которого мера написана, И обратную половину, где мера обязана МОЛЧАТЬ. Мера,
никогда не видевшая настоящей поломки, — украшение
(`.claude/rules/deployment.md` § «Проверка сторожа сторожей»).

Свойства САМОЙ меры, закреплённые здесь, потому что без них она отвечала бы о
другом:

* род читается С ОБЪЯВЛЕНИЯ (аннотация первого параметра), а НЕ с ИМЕНИ двери:
  имя о роде аргумента не говорит ничего, и догадка по имени была бы той же
  подменой «претензия вместо замера», что `python3.11` в имени файла вместо
  спрошенного интерпретатора (§ «ЛИЧНОСТЬ ПРОЦЕССА»);
* незнакомый род — «НЕ ИЗМЕРЕНО» с НАЗВАННОЙ причиной, а не подстановка
  списка: подстановка и вернула бы предмет ADR-1339 молча (инв. #17);
* слепок ЗАХВАТЫВАЕТСЯ у зовущего, а не строится копией: фильтр по расширению
  и чтение байтов живут в модуле доставки, и повторить их в приборе значило бы
  судить ДРУГУЮ нагрузку, чем уезжает (предмет ADR-774 на новом месте);
* писец НЕ ПЕРЕЖИВАЕТ сцену (§ «СОСЕД ПО ПРОЦЕССУ»: подмена, пережившая
  сцену, есть дефект, даже когда она зелена);
* реализация ОДНА на оба прибора, и «та же ли она» отвечает ТОЛЬКО `is`:
  сверка имён (`__qualname__`) пережила бы мутанта со своей `def` под тем же
  именем — дословный урок ADR-1239.
"""
from __future__ import annotations

import ast
import importlib.util
import textwrap
import types
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


otrc = _load("origin_tip_read_census")
ticc = _load("tree_index_cost_census")


# ───────────────────────── род снимается с ОБЪЯВЛЕНИЯ ────────────────────────

def test_the_kind_comes_from_the_annotation_not_from_the_door_name():
    """ОБЕ половины: имя намекает на одно, объявление говорит другое.

    Сцена построена так, что имя и аннотация РАСХОДЯТСЯ намеренно: дверь с
    «питоньим» именем объявляет список, а дверь с невинным именем — слепок.
    Мера, читающая имя, ответила бы наоборот на обеих.
    """
    src = textwrap.dedent('''
        def enforce_delivery_parses_under_declared_python(file_args: list):
            return []

        def enforce_delivery_board_row(payload: dict):
            return []
    ''')
    a = otrc.declared_arg_kind(src, "enforce_delivery_parses_under_declared_python")
    b = otrc.declared_arg_kind(src, "enforce_delivery_board_row")
    assert a["state"] == "declared" and a["kind"] == otrc.ARG_PATH_LIST
    assert b["state"] == "declared" and b["kind"] == otrc.ARG_BYTE_PIN


def test_the_real_delivery_module_declares_exactly_one_pin_door():
    """ЖИВОЙ замер, а не сцена: 12 дверей зовут списком, ОДНА — слепком.

    Это и есть число, из-за которого прибор ошибался. Станет дверей больше или
    меньше — проба скажет об этом, а не промолчит.
    """
    src = (_ROOT / "push_to_github.py").read_text(encoding="utf-8")
    kinds = {}
    for door in otrc.declared_doors(src):
        got = otrc.declared_arg_kind(src, door)
        assert got["state"] == "declared", (door, got)
        kinds.setdefault(got["kind"], []).append(door)
    assert kinds[otrc.ARG_BYTE_PIN] == [
        "enforce_delivery_parses_under_declared_python"]
    assert len(kinds[otrc.ARG_PATH_LIST]) == len(otrc.declared_doors(src)) - 1


@pytest.mark.parametrize("src, door, needle", [
    ("def enforce_delivery_x(file_args):\n    return []\n",
     "enforce_delivery_x", "род не ОБЪЯВЛЯЕТ"),
    ("def enforce_delivery_x():\n    return []\n",
     "enforce_delivery_x", "нет ни одного позиционного"),
    ("def enforce_delivery_x(thing: set):\n    return []\n",
     "enforce_delivery_x", "прибор такого рода не строит"),
    ("def enforce_delivery_y(file_args: list):\n    return []\n",
     "enforce_delivery_x", "нет в разобранном модуле"),
])
def test_an_unknown_kind_is_unmeasured_with_a_named_reason(src, door, needle):
    """Четыре немоты РАЗЛИЧИМЫ, и ни одна не подставляет список (инв. #17).

    Подстановка списка здесь зелена по виду и есть ровно предмет ADR-1339:
    дверь поднимет `AttributeError`, а читатель прочтёт «дверь сломана» вместо
    «прибор позвал её не тем».
    """
    got = otrc.declared_arg_kind(src, door)
    assert got["state"] == "unmeasured"
    assert needle in got["reason"]
    assert "kind" not in got


# ──────────────────────── слепок ЗАХВАТЫВАЕТСЯ у зовущего ────────────────────

def _pin_scene():
    """Модуль-сцена: внешняя дверь строит слепок и зовёт внутреннюю."""
    mod = types.ModuleType("scene")
    src = textwrap.dedent('''
        def enforce_delivery_inner(payload: dict):
            return sorted(payload)

        def enforce_delivery_outer(file_args: list):
            payload = {p: b"x = 1\\n" for p in file_args if p.endswith(".py")}
            return enforce_delivery_inner(payload)
    ''')
    exec(compile(src, "scene", "exec"), mod.__dict__)
    return mod, src


def test_the_pin_argument_is_captured_from_the_caller_not_rebuilt():
    """Захваченный объект — РОВНО тот, что построила внешняя дверь.

    Сцена несёт фильтр по расширению, которого у прибора НЕТ: построй прибор
    слепок своей копией — и в нём оказался бы `.md`, то есть судилась бы
    ДРУГАЯ нагрузка.
    """
    mod, src = _pin_scene()
    got = otrc.door_argument(mod, src, "enforce_delivery_inner",
                             ["a.py", "b.md", "c.py"])
    assert got["state"] == "built"
    assert got["kind"] == otrc.ARG_BYTE_PIN
    assert sorted(got["arg"]) == ["a.py", "c.py"]
    assert got["path"] == "enforce_delivery_outer → enforce_delivery_inner"


def test_a_path_list_door_is_called_with_the_probers_own_payload():
    """Обратная половина: списочной двери захват НЕ НУЖЕН и не делается.

    Тождество (`is`) существенно: вернув копию, прибор судил бы набор, который
    сам же и пересобрал.
    """
    mod, src = _pin_scene()
    payload = ["a.py", "b.md"]
    got = otrc.door_argument(mod, src, "enforce_delivery_outer", payload)
    assert got["state"] == "built"
    assert got["kind"] == otrc.ARG_PATH_LIST
    assert got["arg"] is payload


def test_the_scribe_does_not_outlive_the_scene():
    """Подмена возвращается — и ПОСЛЕ успеха, и ПОСЛЕ отказа зовущего.

    Переживи писец сцену, прибор мерил бы дверь, которой подменил саму себя, и
    это было бы ЗЕЛЕНО (§ «СОСЕД ПО ПРОЦЕССУ»).
    """
    mod, src = _pin_scene()
    original = mod.enforce_delivery_inner
    otrc.door_argument(mod, src, "enforce_delivery_inner", ["a.py"])
    assert mod.enforce_delivery_inner is original

    def exploding(file_args: list):
        raise RuntimeError("зовущий отказал")

    mod.enforce_delivery_outer = exploding
    got = otrc.door_argument(mod, src, "enforce_delivery_inner", ["a.py"])
    assert got["state"] == "unmeasured" and "RuntimeError" in got["reason"]
    assert mod.enforce_delivery_inner is original


def test_a_pin_door_nobody_calls_is_unmeasured_not_guessed():
    """Захватить не у кого ⇒ НЕ ИЗМЕРЕНО с названной причиной, а не список."""
    mod = types.ModuleType("lonely")
    src = "def enforce_delivery_inner(payload: dict):\n    return []\n"
    exec(compile(src, "lonely", "exec"), mod.__dict__)
    got = otrc.door_argument(mod, src, "enforce_delivery_inner", ["a.py"])
    assert got["state"] == "unmeasured"
    assert "не зовёт ни одна функция модуля" in got["reason"]
    assert "arg" not in got


def test_door_callers_finds_the_caller_and_does_not_name_the_door_itself():
    """Рекурсивная дверь себя зовущей НЕ объявляет — иначе захват шёл бы у неё."""
    src = textwrap.dedent('''
        def enforce_delivery_inner(payload: dict):
            return enforce_delivery_inner(payload)

        def enforce_delivery_outer(file_args: list):
            return enforce_delivery_inner({})
    ''')
    assert otrc.door_callers(src, "enforce_delivery_inner") == [
        "enforce_delivery_outer"]


# ───────────────────────── реализация ОДНА на два прибора ────────────────────

def test_the_cost_prober_requires_and_calls_the_neighbours_door():
    """Прибор цены ТРЕБУЕТ дверь у соседа И зовёт ЕГО, а не что-то одноимённое.

    ⚠️ `is` между двумя НЕЗАВИСИМЫМИ ввозами одного файла здесь НЕПРИМЕНИМ, и
    первая редакция этой пробы покраснела на ВЕРНОМ коде ровно поэтому: два
    ввоза дают РАЗНЫЕ объекты (дословный урок ADR-1239, записанный в шапке
    этого файла — и повторённый мной на себе). Вопрос «та же ли реализация»
    разрешим здесь только СТРУКТУРНО: своей копии нет (проба ниже), дверь
    СПРОШЕНА у соседа при ввозе, и зов идёт ЧЕРЕЗ него.
    """
    neighbour, why = ticc._neighbour(_SCRIPTS)
    assert neighbour is not None, why
    assert hasattr(neighbour, "door_argument")

    src = (_SCRIPTS / "tree_index_cost_census.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    required = ast.literal_eval(
        [n for n in ast.walk(tree)
         if isinstance(n, ast.For) and isinstance(n.target, ast.Name)
         and n.target.id == "attr"][0].iter)
    assert "door_argument" in required, (
        "дверь НЕ спрошена у соседа при ввозе: разойдись они, прибор звал бы "
        "двери РАЗНЫМИ соглашениями и мерил бы разные нагрузки")

    through = [n for n in ast.walk(tree)
               if isinstance(n, ast.Call)
               and isinstance(n.func, ast.Attribute)
               and n.func.attr == "door_argument"
               and isinstance(n.func.value, ast.Name)
               and n.func.value.id == "neighbour"]
    assert len(through) == 1, (
        "зов двери аргумента обязан идти ЧЕРЕЗ соседа и быть РОВНО ОДИН")


def test_the_cost_prober_has_no_second_copy_of_the_argument_door():
    """Своей `def door_argument` у прибора цены нет — меряется AST, не глазами."""
    src = (_SCRIPTS / "tree_index_cost_census.py").read_text(encoding="utf-8")
    own = [n.name for n in ast.walk(ast.parse(src))
           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
           and n.name in {"door_argument", "declared_arg_kind", "door_callers"}]
    assert own == []


# ─────────── ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ КЛАССА: сцена аварии целиком ─────────────

_SCENE = '''
def pin_delivery_bytes(file_args: list, allow_drift: bool = False,
                       runner_file: str | None = None) -> dict:
    return {{}}


def enforce_delivery_inner(payload: dict, allow: bool = False,
                           workflows_dir: str | None = None) -> list:
    #: Авария: прежний прибор звал ЭТУ дверь списком путей, и `.items()`
    #: поднимал AttributeError — дверь выходила ВЕЧНЫМ «НЕ ИЗМЕРЕНО».
    out = []
    for key, data in payload.items():
        out.append((key, len(data)))
    with open(r"{probe}", "rb") as fh:
        fh.read()
    return out


def enforce_delivery_outer(file_args: list, allow: bool = False,
                           workflows_dir: str | None = None) -> list:
    payload = {{}}
    for path in file_args:
        if not path.endswith(".py"):
            continue
        with open(path, "rb") as fh:
            payload[path] = fh.read()
    return enforce_delivery_inner(payload, allow=allow)
'''


def _scene_tree(tmp_path):
    root = tmp_path / "tree"
    (root / "pages").mkdir(parents=True)
    probe = root / "pages" / "outside.txt"
    probe.write_text("ВНЕ НАБОРА", encoding="utf-8")
    made = []
    for i in range(4):
        page = root / "pages" / f"{i}.py"
        page.write_text("X = 1\n", encoding="utf-8")
        made.append(str(page))
    (root / "fake_delivery.py").write_text(
        _SCENE.format(probe=str(probe)), encoding="utf-8")
    return root, made


def test_the_pin_door_is_measured_instead_of_raising(tmp_path):
    """ОБЕ половины на ОДНОЙ сцене: внутренняя дверь МЕРИТСЯ, а не падает.

    Обратная половина здесь — не вторая сцена, а ВТОРОЙ прогон той же: прибор
    без двери аргумента (ADR-1339) обязан дать РОВНО ту аварию, против которой
    решение написано. Без этой половины проба зелена и на приборе, который
    просто перестал звать внутреннюю дверь вовсе.
    """
    root, pages = _scene_tree(tmp_path)
    neighbour, why = ticc._neighbour(_SCRIPTS)
    assert neighbour is not None, why

    got = ticc.measure(root, "fake_delivery.py", pages, neighbour)
    assert got["outcome"] == "measured", got.get("why")
    rows = {r["door"]: r for r in got["rows"]}
    inner = rows["enforce_delivery_inner"]
    assert inner["state"] == "ok", inner.get("why")
    assert inner["payload"] == 0 and inner["tree"] == 1

    #: ПРЕЖНЕЕ соглашение, воспроизведённое дословно: список вместо слепка.
    src = (root / "fake_delivery.py").read_text(encoding="utf-8")
    was = neighbour.door_argument

    def one_convention_for_all(mod, source, door, payload):
        return {"state": "built", "arg": payload, "kind": "path_list",
                "whence": "прежнее соглашение"}

    neighbour.door_argument = one_convention_for_all
    try:
        before = ticc.measure(root, "fake_delivery.py", pages, neighbour)
    finally:
        neighbour.door_argument = was
    broken = {r["door"]: r for r in before["rows"]}["enforce_delivery_inner"]
    assert broken["state"] == "raised"
    assert "AttributeError" in broken["why"]
    assert src.count("payload.items()") == 1


def test_a_door_without_a_declared_kind_is_unmeasured_at_the_measure_level(tmp_path):
    """Немота доходит до ОТЧЁТА с МОЕЙ причиной, а не тонет в «ok».

    Исходы РАЗЛИЧИМЫ: «аргумент не построен» и «дверь подняла исключение» —
    две РАЗНЫЕ немоты, и склеить их значило бы послать читателя чинить дверь
    вместо прибора (инв. #17).
    """
    root, pages = _scene_tree(tmp_path)
    src = (root / "fake_delivery.py").read_text(encoding="utf-8")
    (root / "fake_delivery.py").write_text(
        src.replace("def enforce_delivery_outer(file_args: list,",
                    "def enforce_delivery_outer(file_args,"), encoding="utf-8")
    neighbour, why = ticc._neighbour(_SCRIPTS)
    assert neighbour is not None, why

    got = ticc.measure(root, "fake_delivery.py", pages, neighbour)
    rows = {r["door"]: r for r in got["rows"]}
    outer = rows["enforce_delivery_outer"]
    assert outer["state"] == "unbuilt"
    assert "род не ОБЪЯВЛЯЕТ" in outer["why"]
    assert "дверь подняла" not in outer["why"]


def test_the_scribe_adds_no_execution_of_the_door(tmp_path):
    """Писец ЗАПИСЫВАЕТ аргумент и НЕ ИСПОЛНЯЕТ дверь — считано ЗОВАМИ.

    ⚠️ Проба закрывает ДЫРУ СЦЕНЫ, найденную мутацией M15 (#1523): мутант
    `return fn(arg, *a, **k)` вместо `return None` ПЕРЕЖИЛ батарею, и полные
    отчёты ОБОИХ приборов совпали **до строки** — 0 расхождений на 13 дверях.
    Совпадение отчётов эквивалентности НЕ ДОКАЗЫВАЕТ: захват идёт ДО обнуления
    счёта, поэтому работа двери в фазе захвата выпадает из отчёта ПО
    ПОСТРОЕНИЮ, и различить мутанта можно только СЧЁТОМ ЗОВОВ самой двери.

    ⚠️ **Ожидаемое число — ДВА, и первая редакция этой пробы требовала ОДИН,
    то есть краснела на ВЕРНОМ коде.** Внутренняя дверь законно исполняется
    ДВАЖДЫ за один `measure`: один раз, когда прибор мерит её ЗОВУЩЕГО
    (`enforce_delivery_compiles` зовёт её сам), и один раз как СВОЙ измеренный
    зов. Писец не добавляет НИ ОДНОГО — вот утверждение пробы; «ровно один»
    было моей догадкой о чужом счёте, а не замером.

    Считает САМА сцена и пишет счёт НА ДИСК: `measure` берёт `fn` ДО зова
    двери аргумента, поэтому подмена атрибута модуля измеренного зова уже не
    застаёт.

    Цена различия не косметическая: у живой тринадцатой двери каждый лишний
    зов есть лишний ПОДПРОЦЕСС к объявленному интерпретатору с таймаутом 600 с.
    """
    root, pages = _scene_tree(tmp_path)
    ledger = root / "calls.log"
    src = (root / "fake_delivery.py").read_text(encoding="utf-8")
    (root / "fake_delivery.py").write_text(
        src.replace(
            "    out = []",
            f'    with open(r"{ledger}", "a") as _fh:\n'
            f'        _fh.write("call\\n")\n'
            f'    out = []'),
        encoding="utf-8")
    neighbour, why = ticc._neighbour(_SCRIPTS)
    assert neighbour is not None, why

    got = ticc.measure(root, "fake_delivery.py", pages, neighbour)
    assert got["outcome"] == "measured", got.get("why")
    rows = {r["door"]: r for r in got["rows"]}
    assert rows["enforce_delivery_inner"]["state"] == "ok", rows[
        "enforce_delivery_inner"].get("why")
    clean = ledger.read_text(encoding="utf-8").count("call")
    assert clean == 2, (
        f"зовов внутренней двери {clean}, а законных ДВА (зовущий + свой "
        f"измеренный) — писец либо исполняет дверь, либо её зов пропал")

    #: ОБРАТНАЯ половина: писец, ИСПОЛНЯЮЩИЙ дверь, обязан дать ТРЕТИЙ зов.
    #: Без неё проба зелена и на приборе, который захват не делает вовсе.
    ledger.write_text("", encoding="utf-8")
    real = neighbour.door_argument

    def executing_scribe(mod, source, door, payload):
        kind = neighbour.declared_arg_kind(source, door)
        if kind.get("kind") != neighbour.ARG_BYTE_PIN:
            return real(mod, source, door, payload)
        fn, seen = getattr(mod, door), {}

        def scribe(arg, *a, **k):
            seen.setdefault("arg", arg)
            return fn(arg, *a, **k)

        for outer in neighbour.door_callers(source, door):
            setattr(mod, door, scribe)
            try:
                getattr(mod, outer)(payload)
            finally:
                setattr(mod, door, fn)
        return {"state": "built", "arg": seen["arg"],
                "kind": neighbour.ARG_BYTE_PIN, "whence": "исполняющий писец",
                "path": f"{door}"}

    neighbour.door_argument = executing_scribe
    try:
        ticc.measure(root, "fake_delivery.py", pages, neighbour)
    finally:
        neighbour.door_argument = real
    assert ledger.read_text(encoding="utf-8").count("call") == clean + 1
