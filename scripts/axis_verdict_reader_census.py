#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВЕРДИКТ ОСИ, ОБЪЯВЛЕННЫЙ И НЕ ПРОЧИТАННЫЙ НИКЕМ — перепись класса ADR-1313.

ЗАЧЕМ. `ADR-1313` (цикл #1493) нашёл у одного производителя
(`scripts/dynamic_import_battery_census.py`) ТРИ находки сразу: вердикт оси
РОДА доставался жёстким индексом, у оси СУЖЕНИЯ не было читателя ВООБЩЕ, а
ветка «ось НЕ ИЗМЕРЕНА» была НЕДОСТИЖИМА в любой сцене. И сам же объявил
предел своего замера вслух:

> «**Население класса „вердикт оси объявлен и не читается НИКЕМ" за пределами
> этого производителя НЕ ИЗМЕРЕНО** — нулём это не считается. Замер 19.12
> отвечает о ШЕСТИ ключах ОДНОГО файла.»

**Прибора у того замера не было ни одного.** Таблица шести ключей в ADR-1313
снята руками и живёт только в ПРОЗЕ решения: `scripts/axis_verdict_reader_census.py`
объявлен файлами цикла #1493 и на origin НЕ ПРИЕХАЛ (сессия умерла), а в её
рабочем дереве `/private/tmp/c1493` его нет вовсе — то есть он не был написан.
Перемерить «читателей нет» было нечем, и через сутки проза о шести ключах стала
неотличима от замера. Этот прибор и есть та перепись.

Он НИЧЕГО не чинит — он только ЧИТАЕТ дерево и называет поимённо каждый вердикт
оси, который объявлен производителем и которого не спрашивает НИ ОДИН файл,
кроме самого производителя.

## Что здесь считается ВЕРДИКТОМ ОСИ (род меряется, а не выводится из имени)

Урок `ADR-1309` дословно: **находку даёт АДРЕС зова, а не имя ключа.** Мерка
«ключ оканчивается на `_axis`» есть ВЕРХНЯЯ граница и ничего больше — замер
ADR-1313 по 69 переписям `scripts/` дал ею 7 позиций, из которых ЧТЕНИЕ
оставило 2 вердикта, а 5 оказались КОЛЛЕКЦИЯМИ (`blind_to_name_axis` ×3,
`producers_without_axis` ×2): население оси, а не её вердикт. Поэтому род
значения здесь ИЗМЕРЯЕТСЯ у производителя, по значению, которое он кладёт:

====================== =========================================== ==============
род                    что кладёт производитель                    предмет?
====================== =========================================== ==============
`verdict`              строка · f-строка · «да/нет» · зов местной   **ДА**
                       двери, все возвраты которой такого же рода
`collection`           список · множество · кортеж · включение      нет
`nested`               словарь (ось-ОБЪЕКТ, а не её вердикт)        нет
`number`               число · `len(...)` · арифметика              нет
`unparsed`             разобрать не вышло — ПРИЧИНА НАЗВАНА         НЕ ИЗМЕРЕНО
====================== =========================================== ==============

Род `unparsed` нулём не считается и в предмет не складывается: он даёт ВЕРХНИЙ
край вилки (инв. #17).

**ВЫБОР (`a or b`, `a if c else b`) разбирается ПОВЕТВЕННО, и не разобранная
ветвь есть ТРЕТИЙ ИСХОД всего выбора** (`ADR-1318`). Отбросить её и объявить род
по оставшимся значило бы ответить о выражении, половины которого мера не видела;
цена этого ИЗМЕРЕНА — на вершине `a6dd32b1c` такой отброс РОДИЛ находку
«производители `cause_axis` кладут РАЗНЫЕ рода», которой в мире не было.

## Кто здесь считается ПРОИЗВОДИТЕЛЕМ, и почему СЦЕНА им не является

Ключ кладут в ДВУХ разных смыслах, и склеить их нельзя. `measure()` боевого
модуля кладёт вердикт **о дереве**; дословно та же строка в тест-файле кладёт
вердикт **в сцену** — и сцена есть ровно тот контроль, отсутствие которого мы
ищем. Замер: `form_axis` на вершине `3f8071b4a` стоит ключом словаря и у
производителя (`dynamic_import_battery_census.py:174`), и у СЦЕНЫ
(`test_remainder_form_field.py:447`). Посчитай сцену производителем — и
читатели той же сцены (строки 360–361) окажутся «внутри производителя», то
есть ПОЧИНЕННАЯ ось снова прочтётся как предмет. Это и есть fail-OPEN наоборот:
мерка объявила бы находкой то, что исправлено.

Поэтому производитель — файл ВНЕ тестов (`tests/` в пути либо имя `test_*.py`),
кладущий ключ. Ключ, который кладут ТОЛЬКО тесты, получает свой род
`scene_only`: предметом он не является и НАЗВАН вслух.

## Кто здесь считается ЧИТАТЕЛЕМ, и у чтения ДВЕ СИЛЫ

Читатель — любой файл, КРОМЕ производителя, который ключ спрашивает:

* **СИЛЬНОЕ чтение** — `doc["ключ"]` (`ast.Subscript` с литеральным ключом) либо
  литерал ключа аргументом зова (`observed(doc, "ключ", kind=str)`). Ровно эти
  две формы мерил ADR-1313.
* **СЛАБОЕ чтение** — литерал ключа элементом кортежа/списка/множества
  (`for key in ("form_axis", "prefix_axis", "leaf_axis")`). Утверждения о
  ЗНАЧЕНИИ здесь нет, но и тишиной это не является: на вершине `3f8071b4a`
  ровно такой строкой (`test_remainder_form_field.py:397`) три оси проверяются
  на зов канонической `observed`.

Предмет — **ноль чтений ОБЕИХ сил**. Род `mentioned_only` (слабые есть,
сильных нет) назван отдельно и даёт ВЕРХНИЙ край вилки: сложи его с предметом —
и «контроль слабоват» стало бы неотличимо от «контроля нет», то есть починка
«усилить утверждение» читалась бы как ненайденная.

## Охват — ВХОД, а не константа

Урок `ADR-1219`: прибор с зашитым охватом отвечает о поверхности, которой не
видел, и спросить «а в другом каталоге?» нельзя. Охват называется
`--surface-root` (можно несколько раз), умолчание ПЕЧАТАЕТСЯ.

## Известные члены — калибровка, а не украшение

`ADR-1305`/`ADR-1306` объявили `form_axis`, `form_axis_measured`, `prefix_axis`;
`ADR-1313` закрыл их читателями. Мера обязана ВИДЕТЬ их в своей поверхности —
потеряла хоть одного ⇒ **ОТКАЗ код 2**: при такой форме число предмета есть
ответ о поверхности, которой она не видела. Сам ВЕРДИКТ известного члена
(предмет он сегодня или чист) при этом только ПЕЧАТАЕТСЯ и отказа не даёт —
иначе мера краснела бы на ВЕРНОМ состоянии починенного дерева.

Различение в обе стороны снято ДИФФЕРЕНЦИАЛЬНО, на НАСТОЯЩИХ байтах: вершина
`9054e80dc` (названа приёмкой ADR-1313 как «чистая вершина» ДО починки) против
`3f8071b4a`. Проба `the_axis_tells_the_fixed_tip_from_the_broken_one` держит
обе стороны.

## Чего прибор НЕ знает

* **ВЕРНОСТЬ чтения не судится.** Читатель, который ключ спрашивает и ничего о
  нём не утверждает, этой мерой зачтётся за читателя — дословная оговорка
  ADR-1313.
* **Один хоп.** Чтение ключа за общим помощником числится вне поверхности (та
  же граница, что у сторожа претензии `injected-clock`).
* **Ключ, собранный из переменной**, мерке невидим — она требует литерала.
* **Имя — ВЕРХНЯЯ граница, а не предмет.** Вердикт оси, чей ключ не кончается
  на `_axis`, этой мерой не судится вовсе, и население такой формы
  НЕ ИЗМЕРЕНО — нулём это не считается.
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE.parent) not in sys.path:  # pragma: no cover - путь к пакету
    sys.path.insert(0, str(_HERE.parent))

from spa_core.utils.observation import observed  # noqa: E402

#: Умолчание охвата. НЕ константа меры — вход `--surface-root` его перекрывает.
DEFAULT_SURFACE = ("scripts", "spa_core", "tests", "studio_shell", "research")

#: Умолчание предела ХОПА. НЕ константа меры — вход `--max-hops` его
#: перекрывает, а выбранное значение ПЕЧАТАЕТСЯ (урок ADR-1219 про охват:
#: прибор с зашитым пределом отвечает о поверхности, которой не видел, и
#: спросить «а что ЗА пределом?» нечем). Замер 20.12 (ADR-1319): подъём 1 → 2
#: меняет вердикт 5 ключей из 17, а 2 → 3 → 4 не меняет НИ ОДНОГО, то есть
#: класс НАСЫЩАЕТСЯ на втором хопе; умолчание выбрано ЗАМЕРОМ, а не круглым
#: числом.
DEFAULT_MAX_HOPS = 2

#: ПРИЧИНА, по которой род не разобран, — ПОЛЕ с замкнутым словарём, а не
#: проза (дословный урок ADR-1305: род остатка был ПРОЗОЙ, и читатель доставал
#: его ПОДСТРОКОЙ). Без поля вопрос «сколько „не разобрано" упирается в ПРЕДЕЛ
#: ХОПА, а сколько во что-то другое» задать было нечем: заказ G1271 п. 5
#: утверждал «все 17 упираются в предел хопа», а замер 20.12 нашёл ПЯТЬ.
BLOCK_HOP = "предел хопа"
BLOCK_FOREIGN = "дверь не в этом модуле"
BLOCK_BINDING = "имя не связано в этой области"
BLOCK_INDEX = "индекс не разрешается"
BLOCK_FORM = "форма значения не разобрана"
BLOCK_MIXED = "рода РАЗНЫЕ"
BLOCK_NO_PRODUCER = "боевого производителя нет"
BLOCKS = (BLOCK_HOP, BLOCK_FOREIGN, BLOCK_BINDING, BLOCK_INDEX, BLOCK_FORM,
          BLOCK_MIXED, BLOCK_NO_PRODUCER)

#: Хвосты ключа, по которым набирается ПОВЕРХНОСТЬ (верхняя граница, не предмет).
KEY_SUFFIXES = ("_axis", "_axis_measured")

KIND_VERDICT = "verdict"
KIND_COLLECTION = "collection"
KIND_NESTED = "nested"
KIND_NUMBER = "number"
KIND_UNPARSED = "unparsed"

VERDICT_SUBJECT = "ПРЕДМЕТ"
VERDICT_MENTIONED = "упомянут, но не спрошен"
VERDICT_READ = "читается"
VERDICT_SCENE_ONLY = "кладут только сцены"
VERDICT_NOT_A_VERDICT = "не вердикт"
VERDICT_UNMEASURED = "НЕ ИЗМЕРЕНО"

#: Известные члены класса: ключ → ADR, который его объявил. Присутствие КАЖДОГО
#: в поверхности есть калибровка; его сегодняшний вердикт — замер.
#:
#: **Имена СОБРАНЫ ИЗ ЧАСТЕЙ намеренно, и это не украшение.** Литерал
#: `"form_axis"` в ЭТОМ файле сделал бы прибор ПРОИЗВОДИТЕЛЕМ собственного
#: известного члена (ключ словарного литерала), а набор кортежем — его СЛАБЫМ
#: ЧИТАТЕЛЕМ. В обоих случаях мера слепнет РОВНО на своём якоре: замер на
#: вершине `9054e80dc` с литералами показал `scripts/axis_verdict_reader_census.py:151`
#: вторым производителем `form_axis` рядом с настоящим. Контроль —
#: `the_prober_does_not_speak_its_own_anchors`.
_AXIS = "_axis"
_MEASURED = "_axis_measured"
KNOWN_MEMBERS = {
    "form" + _AXIS: "ADR-1305",
    "form" + _MEASURED: "ADR-1305",
    "prefix" + _AXIS: "ADR-1306",
}

_BOOL_CALLS = frozenset({"all", "any", "bool", "isinstance"})
_STR_CALLS = frozenset({"str", "format", "repr"})
_COLLECTION_CALLS = frozenset({"sorted", "list", "set", "tuple", "frozenset"})
_NUMBER_CALLS = frozenset({"len", "sum", "min", "max", "round", "int", "float"})


def is_test_path(rel: str) -> bool:
    """Тест ли это. Сцена не является производителем (см. докстринг)."""
    parts = pathlib.PurePosixPath(rel).parts
    return "tests" in parts or pathlib.PurePosixPath(rel).name.startswith("test_")


def interesting_key(value: object) -> bool:
    """Попадает ли литерал в ПОВЕРХНОСТЬ (верхняя граница по имени).

    Литерал обязан быть ИМЕНЕМ ключа, а не куском кода: `_axis` без основы,
    `spa_core.monitoring.list_day_axis`, `rec["worker_axis"] = w_axis` — всё
    это строки, кончающиеся на `_axis`, и ни одна ключом не является. Первая
    редакция меры их не отсеивала и выдала 45 «НЕ РАЗОБРАНО» из 62, то есть
    отвечала о СВОЁМ словаре, а не о классе.
    """
    if not isinstance(value, str) or not value.endswith(KEY_SUFFIXES):
        return False
    # Голый суффикс (`_axis`) отсеивается ЭТИМ ЖЕ условием — он начинается с
    # подчёркивания. Отдельный гейт `value not in KEY_SUFFIXES` стоял здесь и
    # СНЯТ как ЭКВИВАЛЕНТНЫЙ: мутация, убравшая его, выжила при 27 зелёных, и
    # равенство доказано построением (оба суффикса начинаются с `_`).
    # Избыточный гейт означает, что мутация любого ОДНОГО выживает.
    return value.isidentifier() and not value.startswith("_")


def _literal_key(node: ast.AST) -> str | None:
    """Литеральный ключ узла-индекса или ``None``. Переменная ключом не является."""
    if isinstance(node, ast.Constant) and interesting_key(node.value):
        return str(node.value)
    return None


def _module_functions(tree: ast.Module) -> dict:
    """Имя → определение местной функции (один хоп разрешения рода)."""
    out: dict = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.setdefault(node.name, node)
    return out


def _returns_of(func: ast.AST) -> list[ast.AST]:
    """Возвращаемые выражения функции (пустые ``return`` отброшены)."""
    return [n.value for n in ast.walk(func)
            if isinstance(n, ast.Return) and n.value is not None]


def _name_bindings(scope: ast.AST) -> dict:
    """Имя → выражения, которыми его связывают В ЭТОЙ области.

    Нужен ОДИН хоп: производитель сплошь и рядом кладёт `{"x_axis": verdict}`,
    где `verdict` связан строкой двумя строками выше. Без этого хопа мера
    отвечала «значение связано именем» у двадцати с лишним ключей, то есть
    прятала за третьим исходом ровно ту форму, которая в классе преобладает.
    """
    out: dict = {}
    for node in ast.walk(scope):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and node is not scope:
            continue
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out.setdefault(target.id, []).append(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
                and node.value is not None:
            out.setdefault(node.target.id, []).append(node.value)
    return out


def value_kind(node: ast.AST, funcs: dict, depth: int = 0,
               names: dict | None = None,
               max_hops: int = DEFAULT_MAX_HOPS) -> tuple[str, str, str | None]:
    """РОД значения, которое производитель кладёт под ключ.

    Отдаёт ТРОЙКУ `(род, почему, ПРИЧИНА-блокировки)`. Третий элемент — поле
    из замкнутого словаря `BLOCKS` у рода `unparsed` и `None` у всех
    остальных: без него «не разобрано» различалось только ПРОЗОЙ, и вопрос
    «сколько ключей упирается в ПРЕДЕЛ ХОПА» приходилось задавать подстрокой
    (урок ADR-1305).

    Хопы: зов местной двери разрешается в род ЕЁ возвратов, местное имя — в род
    выражения, которым его связали. Предел — ВХОД `max_hops`, и дойдя до него
    прибор говорит это вслух третьим исходом с НАЗВАННЫМ пределом, а не
    угадывает. Причина блокировки ПРОПАГИРУЕТСЯ от самой глубокой двери: иначе
    «возвраты `f()` не разобраны» получили бы ярлык «дверь не в этом модуле»
    там, где настоящая причина лежит хопом ниже.
    """
    names = names or {}
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return KIND_VERDICT, "строковая константа", None
        if isinstance(node.value, bool):
            return KIND_VERDICT, "«да/нет» константой", None
        if isinstance(node.value, (int, float)):
            return KIND_NUMBER, "числовая константа", None
        if node.value is None:
            return KIND_VERDICT, "`None` — названное отсутствие наблюдения", None
        return (KIND_UNPARSED, f"константа рода {type(node.value).__name__}",
                BLOCK_FORM)
    if isinstance(node, ast.JoinedStr):
        return KIND_VERDICT, "f-строка", None
    if isinstance(node, (ast.UnaryOp, ast.Compare)):
        return KIND_VERDICT, "«да/нет» выражением", None
    if isinstance(node, ast.Dict):
        return KIND_NESTED, "словарь — ось-ОБЪЕКТ, а не её вердикт", None
    if isinstance(node, (ast.List, ast.Set, ast.Tuple, ast.ListComp,
                         ast.SetComp, ast.GeneratorExp, ast.DictComp)):
        return KIND_COLLECTION, "коллекция — население оси, а не её вердикт", None
    if isinstance(node, ast.BinOp):
        return KIND_NUMBER, "арифметика", None
    if isinstance(node, (ast.BoolOp, ast.IfExp)):
        parts = (node.values if isinstance(node, ast.BoolOp)
                 else [node.body, node.orelse])
        seen = [value_kind(p, funcs, depth, names, max_hops) for p in parts]
        # НЕ РАЗОБРАННАЯ ВЕТВЬ ВЫБОРА — ТРЕТИЙ ИСХОД, а не слагаемое, которое
        # отбрасывают (ADR-1318, инв. #17). До 20.12 здесь стояло
        # `kinds.discard(KIND_UNPARSED)`, и мера объявляла род ВЫБОРА, не
        # разобрав одну из его ветвей. Цена ИЗМЕРЕНА: `rep.get("cause_axis")
        # if isinstance(...) else None` отвечал «выбор из вердиктов»,
        # сталкивался с настоящим `nested` соседнего производителя того же
        # ключа и РОЖДАЛ находку «производители кладут РАЗНЫЕ рода», которой в
        # мире не было, — за ней заказ G1270 п. 5 послал следующий цикл. Три
        # соседние ветви того же разбора (зов · имя · индекс) отказывают
        # fail-CLOSED, и только эта — нет; асимметрия и была уликой.
        blind = sorted({why for kind, why, _b in seen if kind == KIND_UNPARSED})
        if blind:
            return (KIND_UNPARSED,
                    "ветвь выбора не разобрана: " + " · ".join(blind),
                    _deepest_block(seen))
        kinds = {kind for kind, _why, _b in seen}
        if kinds == {KIND_VERDICT}:
            return KIND_VERDICT, "выбор из вердиктов", None
        if len(kinds) == 1:
            return kinds.pop(), "выбор из однородных значений", None
        return (KIND_UNPARSED,
                f"выбор из РАЗНЫХ родов: {sorted(kinds)}", BLOCK_MIXED)
    if isinstance(node, ast.Await):
        return value_kind(node.value, funcs, depth, names, max_hops)
    if isinstance(node, ast.Call):
        name = (node.func.id if isinstance(node.func, ast.Name)
                else node.func.attr if isinstance(node.func, ast.Attribute)
                else None)
        if name is None:
            return KIND_UNPARSED, "зов без разрешимого имени", BLOCK_FORM
        if name in _BOOL_CALLS:
            return KIND_VERDICT, f"`{name}()` отвечает «да/нет»", None
        if name in _STR_CALLS:
            return KIND_VERDICT, f"`{name}()` отвечает строкой", None
        if name in _COLLECTION_CALLS:
            return KIND_COLLECTION, f"`{name}()` отвечает коллекцией", None
        if name in _NUMBER_CALLS:
            return KIND_NUMBER, f"`{name}()` отвечает числом", None
        if depth >= max_hops:
            return (KIND_UNPARSED, _hop_why(f"зов `{name}()`", max_hops),
                    BLOCK_HOP)
        func = funcs.get(name)
        if func is None:
            return (KIND_UNPARSED, f"`{name}()` объявлен не в этом модуле",
                    BLOCK_FOREIGN)
        returns = _returns_of(func)
        if not returns:
            return (KIND_UNPARSED,
                    f"у `{name}()` нет ни одного возврата со значением",
                    BLOCK_FORM)
        seen = [value_kind(r, funcs, depth + 1, _name_bindings(func), max_hops)
                for r in returns]
        kinds = {kind for kind, _why, _b in seen}
        if KIND_UNPARSED in kinds:
            return (KIND_UNPARSED,
                    f"возвраты `{name}()` не разобраны: {_inner_why(seen)}",
                    _deepest_block(seen))
        if len(kinds) == 1:
            only = kinds.pop()
            return only, f"`{name}()` возвращает {only}", None
        if kinds <= {KIND_VERDICT, KIND_NESTED} and KIND_NESTED in kinds:
            return (KIND_NESTED,
                    f"`{name}()` возвращает и словарь, и вердикт", None)
        return (KIND_UNPARSED,
                f"возвраты `{name}()` РАЗНОГО рода: {sorted(kinds)}",
                BLOCK_MIXED)
    if isinstance(node, ast.Name):
        if depth >= max_hops:
            return (KIND_UNPARSED, _hop_why(f"имя `{node.id}`", max_hops),
                    BLOCK_HOP)
        bound = names.get(node.id)
        if not bound:
            return (KIND_UNPARSED,
                    f"имя `{node.id}` в этой области не связывается ни одним "
                    "присваиванием", BLOCK_BINDING)
        seen = [value_kind(b, funcs, depth + 1, names, max_hops)
                for b in bound]
        kinds = {kind for kind, _why, _b in seen}
        if KIND_UNPARSED in kinds:
            return (KIND_UNPARSED,
                    f"связывание имени `{node.id}` не разобрано: "
                    f"{_inner_why(seen)}",
                    _deepest_block(seen))
        if len(kinds) == 1:
            only = kinds.pop()
            return (only, f"имя `{node.id}` связано значением рода {only}",
                    None)
        return (KIND_UNPARSED, f"имя `{node.id}` связывают РАЗНЫЕ рода: "
                f"{sorted(kinds)}", BLOCK_MIXED)
    if isinstance(node, ast.Subscript):
        index = node.slice
        if not (isinstance(index, ast.Constant)
                and isinstance(index.value, int)):
            return (KIND_UNPARSED,
                    "значение взято индексом, который прибор не разрешает",
                    BLOCK_INDEX)
        if depth >= max_hops:
            return (KIND_UNPARSED, _hop_why("значение, взятое индексом",
                                            max_hops), BLOCK_HOP)
        base = node.value
        if isinstance(base, ast.Call) and isinstance(base.func, ast.Name):
            func = funcs.get(base.func.id)
            if func is None:
                return (KIND_UNPARSED,
                        f"`{base.func.id}()` объявлен не в этом модуле",
                        BLOCK_FOREIGN)
            picked: list = []
            for ret in _returns_of(func):
                if isinstance(ret, ast.Tuple) and index.value < len(ret.elts):
                    picked.append(value_kind(ret.elts[index.value], funcs,
                                             depth + 1, _name_bindings(func),
                                             max_hops))
                else:
                    picked.append((KIND_UNPARSED,
                                   f"возврат `{base.func.id}()` не кортеж "
                                   f"длиной > {index.value}", BLOCK_FORM))
            kinds = {kind for kind, _why, _b in picked}
            if kinds == {KIND_VERDICT}:
                return (KIND_VERDICT,
                        f"`{base.func.id}()[{index.value}]` — элемент "
                        "возвращаемого кортежа вердиктов", None)
            if KIND_UNPARSED in kinds or len(kinds) != 1:
                return (KIND_UNPARSED,
                        f"элемент {index.value} возврата `{base.func.id}()` "
                        f"не разобран: {_inner_why(picked)}",
                        _deepest_block(picked) or BLOCK_MIXED)
            return (kinds.pop(), f"`{base.func.id}()[{index.value}]` — элемент "
                    "возвращаемого кортежа", None)
        return (KIND_UNPARSED, "база индекса не является зовом местной двери",
                BLOCK_FORM)
    if isinstance(node, (ast.Attribute, ast.Starred)):
        return (KIND_UNPARSED,
                f"значение связано именем ({type(node).__name__})", BLOCK_FORM)
    return (KIND_UNPARSED, f"форма значения не разобрана ({type(node).__name__})",
            BLOCK_FORM)


def _hop_why(what: str, max_hops: int) -> str:
    """Причина отказа по пределу хопа, НАЗЫВАЮЩАЯ сам предел.

    Предел — вход, поэтому прозой он не называется: редакция «за вторым хопом»
    лгала бы при любом другом `--max-hops`, а читателю нужен тот предел, о
    который замер действительно уперся.
    """
    return (f"{what} за {max_hops + 1}-м хопом — глубже прибор не ходит "
            f"(предел входа --max-hops={max_hops})")


def _inner_why(seen: list[tuple[str, str, str | None]]) -> str:
    """Причины неразобранных ветвей, как их назвала САМАЯ ГЛУБОКАЯ дверь.

    Внешняя строка вида «возвраты `f()` не разобраны» отвечает на вопрос ГДЕ и
    молчит о том ПОЧЕМУ: читателю отчёта она не говорит ничего, а поле `block`
    отвечает машине. Половина названного долга есть тот же дефект, что у рода
    остатка в ADR-1305, — поэтому внешняя причина НЕСЁТ внутреннюю.
    """
    inner = sorted({why for kind, why, _b in seen if kind == KIND_UNPARSED})
    return " · ".join(inner) if inner else "причина НЕ НАЗВАНА"


def _deepest_block(seen: list[tuple[str, str, str | None]]) -> str:
    """ПРИЧИНА самой глубокой блокировки среди разобранных ветвей.

    Склеить её с причиной внешнего узла нельзя: внешним узлом тут всегда
    является зов или имя, и ярлык «дверь не в этом модуле» встал бы на ключ,
    который на деле упёрся в ПРЕДЕЛ ХОПА двумя уровнями ниже. Предпочтение —
    пределу хопа: именно он отвечает на вопрос «что прячет предел», ради
    которого поле и заведено.
    """
    blocks = [b for kind, _why, b in seen if kind == KIND_UNPARSED and b]
    if not blocks:
        return BLOCK_FORM
    if BLOCK_HOP in blocks:
        return BLOCK_HOP
    return blocks[0]


def _scoped_nodes(tree: ast.Module) -> list[tuple[ast.AST, dict]]:
    """Узлы дерева вместе с картой имён ИХ области (один хоп разрешения).

    Область выбирается ближайшей объемлющей функцией; имена модуля видны всем.
    Без привязки к области имя разрешалось бы чужим присваиванием, и род
    значения стал бы утверждением о ДРУГОМ объекте.
    """
    module_names = _name_bindings(tree)
    out: list[tuple[ast.AST, dict]] = []

    def visit(node: ast.AST, names: dict) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names = {**names, **_name_bindings(node)}
        out.append((node, names))
        for child in ast.iter_child_nodes(node):
            visit(child, names)

    visit(tree, module_names)
    return out


def producer_sites(tree: ast.Module, rel: str,
                   max_hops: int = DEFAULT_MAX_HOPS) -> list[dict]:
    """Места, где файл КЛАДЁТ ключ: словарный литерал либо присваивание индексу."""
    funcs = _module_functions(tree)
    out: list[dict] = []
    for node, names in _scoped_nodes(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                name = _literal_key(key) if key is not None else None
                if name is None:
                    continue
                kind, why, block = value_kind(value, funcs, names=names,
                                              max_hops=max_hops)
                out.append({"file": rel, "line": getattr(key, "lineno", 0),
                            "key": name, "kind": kind, "why": why,
                            "block": block, "form": "словарный литерал"})
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if not isinstance(target, ast.Subscript):
                    continue
                name = _literal_key(target.slice)
                if name is None:
                    continue
                kind, why, block = value_kind(node.value, funcs, names=names,
                                              max_hops=max_hops)
                out.append({"file": rel, "line": target.lineno, "key": name,
                            "kind": kind, "why": why, "block": block,
                            "form": "присваивание индексу"})
    return out


def reader_sites(tree: ast.Module, rel: str) -> list[dict]:
    """Места, где файл СПРАШИВАЕТ ключ. Сила чтения — часть наблюдения."""
    # Ключ словарного литерала элементом списка/кортежа/множества не бывает по
    # построению грамматики, поэтому отдельного отсева «это КЛАДУТ, а не
    # спрашивают» слабому чтению не нужно; сильному он нужен — присваивание
    # индексу (`doc["ключ"] = …`) есть производство, а не чтение.
    assigned = {id(t.slice) for node in ast.walk(tree)
                if isinstance(node, ast.Assign)
                for t in node.targets if isinstance(t, ast.Subscript)}
    out: list[dict] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            name = _literal_key(node.slice)
            if name is not None and id(node.slice) not in assigned:
                out.append({"file": rel, "line": node.lineno, "key": name,
                            "strength": "сильное", "form": 'doc["ключ"]'})
        elif isinstance(node, ast.Call):
            for arg in list(node.args) + [kw.value for kw in node.keywords]:
                name = _literal_key(arg)
                if name is not None:
                    out.append({"file": rel, "line": node.lineno, "key": name,
                                "strength": "сильное",
                                "form": "литерал ключа аргументом зова"})
        elif isinstance(node, (ast.List, ast.Set, ast.Tuple)):
            for elt in node.elts:
                name = _literal_key(elt)
                if name is not None:
                    out.append({"file": rel, "line": getattr(elt, "lineno", 0),
                                "key": name, "strength": "слабое",
                                "form": "литерал ключа в перечне"})
    return out


def _iter_python(roots: list[pathlib.Path]) -> list[pathlib.Path]:
    seen: dict = {}
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.py")):
            seen.setdefault(path.resolve(), path)
    return list(seen.values())


def measure(repo_root: pathlib.Path, roots: list[pathlib.Path],
            surface_source: str,
            max_hops: int = DEFAULT_MAX_HOPS) -> dict:
    """Перепись. Ничего не чинит и ничего не пишет.

    `max_hops` — ВХОД, а не константа меры: он уезжает в отчёт, чтобы читатель
    знал, о каком пределе ему ответили (урок ADR-1219 про охват).
    """
    producers: dict = {}
    readers: dict = {}
    unparsed: list = []
    files_seen = 0
    files_parsed = 0
    for path in _iter_python(roots):
        files_seen += 1
        try:
            rel = str(path.relative_to(repo_root))
        except ValueError:
            rel = str(path)
        rel = rel.replace("\\", "/")
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            unparsed.append({"file": rel, "why": f"{type(exc).__name__}: {exc}"})
            continue
        files_parsed += 1
        for site in producer_sites(tree, rel, max_hops):
            producers.setdefault(site["key"], []).append(site)
        for site in reader_sites(tree, rel):
            readers.setdefault(site["key"], []).append(site)

    rows: list = []
    for key in sorted(set(producers) | set(readers)):
        puts = producers.get(key, [])
        real = [p for p in puts if not is_test_path(p["file"])]
        asks = readers.get(key, [])
        row = {
            "key": key,
            "producers": [f"{p['file']}:{p['line']}" for p in real],
            "scene_producers": [f"{p['file']}:{p['line']}"
                                for p in puts if is_test_path(p["file"])],
            "readers_strong": [], "readers_weak": [],
        }
        if not real:
            # Ключ без боевого производителя бывает ДВУХ родов, и склеить их
            # нельзя. Кладут только сцены ИЛИ спрашивают только тесты — это
            # словарь СЦЕН, предметом он не является. Спрашивает хоть один
            # боевой файл — это «читают то, чего никто не кладёт», и ответа о
            # нём у меры нет: НЕ ИЗМЕРЕНО с названной причиной.
            # Замер 19.12: без этого различения собственная батарея прибора
            # добавляла в ВЕРХНИЙ край вилки два своих же ключа (49 против 47),
            # то есть мера платила за свой словарь.
            scene_only = puts or (asks and all(is_test_path(a["file"])
                                               for a in asks))
            rows.append({**row, "kind": "—" if scene_only else KIND_UNPARSED,
                         "kind_why": ("боевого производителя нет: ключ живёт "
                                      "в сценах" if scene_only
                                      else "ключ только читают"),
                         "block": None if scene_only else BLOCK_NO_PRODUCER,
                         "verdict": VERDICT_SCENE_ONLY if scene_only
                         else VERDICT_UNMEASURED,
                         "why": ("производителя вне тестов нет, и спрашивают "
                                 "ключ только тесты — предметом не является и "
                                 "НАЗВАН" if scene_only else
                                 "ключ спрашивает боевой файл, а кто кладёт — "
                                 "не найдено")})
            continue
        producer_files = {p["file"] for p in real}
        strong = [a for a in asks if a["strength"] == "сильное"
                  and a["file"] not in producer_files]
        weak = [a for a in asks if a["strength"] == "слабое"
                and a["file"] not in producer_files]
        row["readers_strong"] = [f"{a['file']}:{a['line']}" for a in strong]
        row["readers_weak"] = [f"{a['file']}:{a['line']}" for a in weak]
        kinds = {p["kind"] for p in real}
        block = None
        if KIND_VERDICT in kinds and len(kinds) == 1:
            kind, kind_why = KIND_VERDICT, real[0]["why"]
        elif KIND_UNPARSED in kinds:
            kind = KIND_UNPARSED
            kind_why = "; ".join(sorted({p["why"] for p in real
                                         if p["kind"] == KIND_UNPARSED}))
            # Причина берётся у САМОГО производителя, а не выводится из текста:
            # у ключа с несколькими производителями блокировки бывают РАЗНЫЕ,
            # и предпочтение — пределу хопа, ради которого поле заведено.
            block = _deepest_block([(p["kind"], p["why"], p.get("block"))
                                    for p in real])
        elif len(kinds) == 1:
            kind, kind_why = kinds.pop(), real[0]["why"]
        else:
            kind = KIND_UNPARSED
            kind_why = f"производители кладут РАЗНЫЕ рода: {sorted(kinds)}"
            block = BLOCK_MIXED
        row["kind"], row["kind_why"], row["block"] = kind, kind_why, block
        if kind == KIND_UNPARSED:
            row["verdict"], row["why"] = VERDICT_UNMEASURED, kind_why
        elif kind != KIND_VERDICT:
            row["verdict"], row["why"] = VERDICT_NOT_A_VERDICT, kind_why
        elif strong:
            row["verdict"], row["why"] = VERDICT_READ, (
                f"сильных чтений {len(strong)}")
        elif weak:
            row["verdict"], row["why"] = VERDICT_MENTIONED, (
                f"слабых чтений {len(weak)}, сильных НИ ОДНОГО")
        else:
            row["verdict"], row["why"] = VERDICT_SUBJECT, (
                "вердикт оси объявлен и не спрошен НИ ОДНИМ файлом, кроме "
                "производителя")
        rows.append(row)

    return {
        "repo_root": str(repo_root), "surface_source": surface_source,
        "surface_roots": [str(r) for r in roots],
        "max_hops": max_hops,
        "files_seen": files_seen, "files_parsed": files_parsed,
        "rows": rows, "unparsed": unparsed,
    }


def known_member_state(census: dict) -> list[dict]:
    """Состояние КАЖДОГО известного члена. Потеря из поверхности = отказ."""
    rows = {row["key"]: row for row in observed(census, "rows", kind=list) or []}
    out: list = []
    for key, adr in sorted(KNOWN_MEMBERS.items()):
        row = rows.get(key)
        if row is None:
            out.append({"key": key, "adr": adr, "state": VERDICT_UNMEASURED,
                        "why": "ключа НЕТ в поверхности прибора"})
        else:
            out.append({"key": key, "adr": adr, "state": "в поверхности",
                        "why": f"{row['verdict']} — {row['why']}"})
    return out


def _count(rows: list, verdict: str) -> int:
    return sum(1 for row in rows if row["verdict"] == verdict)


def blocked_counts(census: dict) -> list[tuple[str, int]]:
    """Сколько ключей «НЕ ИЗМЕРЕНО» по КАЖДОЙ причине. Дверь ОДНА.

    Читатель (отчёт, `--json`, проба) спрашивает ЕЁ, а не считает сам: своя
    копия счёта разошлась бы с полем, и число «упирается в предел хопа» стало
    бы вторым местом правды. Порядок — по убыванию, ярлыки из `BLOCKS`.
    Строка без поля `block` идёт отдельным ярлыком, а не молчит: пропажа поля
    есть третий исход, а не ноль (инв. #17).
    """
    rows = observed(census, "rows", kind=list) or []
    tally: dict = {}
    for row in rows:
        if row["verdict"] != VERDICT_UNMEASURED:
            continue
        label = row.get("block") or "причина НЕ НАЗВАНА"
        tally[label] = tally.get(label, 0) + 1
    return sorted(tally.items(), key=lambda kv: (-kv[1], kv[0]))


def report(census: dict) -> list[str]:
    """Строки отчёта. Числа РАЗНОГО рода в одно не складываются."""
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    subject = _count(rows, VERDICT_SUBJECT)
    mentioned = _count(rows, VERDICT_MENTIONED)
    unmeasured = _count(rows, VERDICT_UNMEASURED)
    out = [
        f"охват: {census.get('surface_source')} "
        f"(файлов {census.get('files_seen')}, разобрано "
        f"{census.get('files_parsed')})",
        f"дерево: {census.get('repo_root')}  (ВЫБОР НАПЕЧАТАН, не угадан)",
        f"предел хопа: --max-hops={census.get('max_hops')} "
        f"(ВХОД, не константа; замер насыщения — ADR-1319)",
        "ВЕРДИКТ ОСИ, ОБЪЯВЛЕННЫЙ И НЕ ПРОЧИТАННЫЙ НИКЕМ — класс ADR-1313",
        f"  ключей в поверхности: {len(rows)}",
        f"  🚨 ПРЕДМЕТ (вердикт объявлен, читателя НЕТ): {subject}",
        f"  ◻️ упомянут, но не спрошен (слабое чтение есть, сильного нет): "
        f"{mentioned}",
        f"  ✅ читается: {_count(rows, VERDICT_READ)}",
        f"  ▫️ не вердикт (коллекция · словарь · число): "
        f"{_count(rows, VERDICT_NOT_A_VERDICT)}",
        f"  ▫️ кладут только сцены: {_count(rows, VERDICT_SCENE_ONLY)}",
        f"  НЕ ИЗМЕРЕНО: {unmeasured} ключ(а/ей) + {len(unparsed)} файл(ов)",
        f"  ВИЛКА населения предмета: {subject} … "
        f"{subject + mentioned + unmeasured}",
    ]
    # «Не разобрано» бывает РАЗНЫХ причин, и складывать их в одно число значит
    # терять ровно тот вопрос, ради которого предел стал входом: заказ G1271
    # п. 5 утверждал «все 17 упираются в предел хопа», а поле отвечает ПЯТЬ.
    by_block = blocked_counts(census)
    if by_block:
        out.append("  из них по ПРИЧИНЕ (поле `block`, не проза): "
                   + " · ".join(f"{name} {count}"
                                for name, count in by_block))
    for member in known_member_state(census):
        out.append(f"  известный член {member['adr']}: `{member['key']}` — "
                   f"{member['state']} ({member['why']})")
    for row in rows:
        if row["verdict"] == VERDICT_SUBJECT:
            out.append(f"  🚨 ПРЕДМЕТ  `{row['key']}` — кладёт "
                       f"{', '.join(row['producers'])}; род {row['kind']} "
                       f"({row['kind_why']}); чтений НИ ОДНОГО")
    for row in rows:
        if row["verdict"] == VERDICT_MENTIONED:
            out.append(f"  ◻️ УПОМЯНУТ  `{row['key']}` — кладёт "
                       f"{', '.join(row['producers'])}; слабые чтения: "
                       f"{', '.join(row['readers_weak'])}")
    for row in rows:
        if row["verdict"] == VERDICT_UNMEASURED:
            out.append(f"  НЕ ИЗМЕРЕНО  [{row.get('block') or 'причина НЕ НАЗВАНА'}]"
                       f"  `{row['key']}` — {row['why']}")
    for item in unparsed:
        out.append(f"  НЕ ИЗМЕРЕНО: {item['file']} — {item['why']}")
    out.append("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/, "
               "ни risk-логики, ни одной базы —")
    return out


def verdict_code(census: dict) -> tuple[int, str]:
    """Код возврата и его причина. Три исхода различимы (инв. #17)."""
    if observed(census, "files_seen", kind=int) in (None, 0):
        return 2, ("НЕ ИЗМЕРЕНО: в охвате нет ни одного файла — пустая "
                   "поверхность не есть ЗАМЕР нуля")
    for member in known_member_state(census):
        if member["state"] == VERDICT_UNMEASURED:
            return 2, (f"ИЗВЕСТНЫЙ ЧЛЕН класса потерян ({member['adr']} "
                       f"`{member['key']}`: {member['why']}) — число предмета "
                       "есть ответ о поверхности, которой мера не видела")
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    if _count(rows, VERDICT_SUBJECT):
        return 1, "предмет НАЗВАН поимённо"
    if unparsed:
        return 2, f"НЕ ИЗМЕРЕНО: не разобрано файлов {len(unparsed)}"
    if _count(rows, VERDICT_MENTIONED) or _count(rows, VERDICT_UNMEASURED):
        return 1, ("предмета нет, но ВЕРХНИЙ край вилки не ноль — "
                   "упомянутое и неизмеренное названы")
    return 0, "ЗАМЕР нуля: предмета нет и неизмеренного нет"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo-root", default=str(_HERE.parent),
                        help="дерево, о котором отвечаем (умолчание ПЕЧАТАЕТСЯ)")
    parser.add_argument("--surface-root", action="append", default=None,
                        help="охват: каталог с *.py; можно назвать несколько")
    parser.add_argument("--max-hops", type=int, default=DEFAULT_MAX_HOPS,
                        help=("предел разрешения рода в хопах (умолчание "
                              f"{DEFAULT_MAX_HOPS}, ПЕЧАТАЕТСЯ); 0 — ни "
                              "одного хопа"))
    parser.add_argument("--json", action="store_true",
                        help="машинный отчёт вместо строк")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(args.repo_root).resolve()
    if args.surface_root:
        roots = [pathlib.Path(r).resolve() for r in args.surface_root]
        source = "названо входом --surface-root"
    else:
        roots = [repo_root / part for part in DEFAULT_SURFACE]
        source = "умолчание: " + " · ".join(DEFAULT_SURFACE)

    if args.max_hops < 0:
        print("НЕ ИЗМЕРЕНО: --max-hops отрицателен — предел хопа не есть "
              "отрицательное число", file=sys.stderr)
        return 2
    census = measure(repo_root, roots, source, args.max_hops)
    code, why = verdict_code(census)
    if args.json:
        print(json.dumps({**census, "code": code, "code_why": why},
                         ensure_ascii=False, indent=2, default=str))
    else:
        for line in report(census):
            print(line)
        print(f"  вердикт: {why} (код {code})")
    return code


if __name__ == "__main__":  # pragma: no cover - CLI
    raise SystemExit(main())
