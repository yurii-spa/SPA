#!/usr/bin/env python3
"""one_predicate_axis_census.py — мерка с ОДНИМ предикатом там, где их ДВА.

ПРЕДМЕТ
───────────────────────────────────────────────────────────────────────────────
Наблюдение бывает подписано ДВУМЯ разными утверждениями, и сводить второе к
первому нельзя:

  * «ИСХОД зова не соврал» — зов не сказал `ok`, когда должен был сказать иное;
  * «ПРЕДЕЛ зова соблюдён» — измеренная величина не больше объявленного порога.

Замер, из которого класс родился (ADR-1212, цикл #1373): прибор
`scripts/bounded_countdown_probe.py` искал место потери отсчёта ТОЛЬКО у строк,
где соврал ИСХОД. На том хосте исход был честен (`ok` 0 из 10), прибор вышел
`COUNTDOWN_UNMEASURED` и кодом 2 — а в ТОЙ ЖЕ печати стояло «предел 0.001 с ·
`start()` 0.022837 … 0.078231 с», то есть бюджет пробит в 22…78× на 10 строках
из 10. **Число ПЕЧАТАЛОСЬ и не входило НИ В ОДИН вердикт.**

**Опасность класса в том, что он молчит в сторону «чисто».** Мерка с одним
предикатом не краснеет: она честно отвечает на свой вопрос, и зелёный ответ
читается как ответ на нужный. Красного теста при этом нет ни одного, поэтому
класс не находится прогоном — его находят ЗАМЕРОМ.

Карточка заказа: `inbox-izmerit-naselenie-klassa-odin-predikat-na`; метод замера
назван в ней и исполнен здесь дословно.

ЧТО СЧИТАЕТСЯ ЧЛЕНОМ (четыре оси, и все четыре обязательны)
───────────────────────────────────────────────────────────────────────────────
1. **СТРОКА НАБЛЮДЕНИЯ** — словарь-литерал, несущий ключ ИСХОДА
   (:data:`OUTCOME_KEYS`). Без исхода это не наблюдение, а сцена: словарь
   объявленных входов рядом с порогом порождал бы пары «порог × вход», которых
   никто и не собирался сравнивать (замер: 4 ложные пары `switch_interval_s`
   у известного члена, снятые ровно этой осью).
2. **ПОРОГ ОБЪЯВЛЕН** — ключ с пороговым СЕГМЕНТОМ имени
   (:data:`THRESHOLD_WORDS`) и единицей (:data:`UNITS`), чьё значение в строке
   есть ПРОНОС (имя/константа), а не счёт. Сегмент, а не подстрока: `capital_usd`
   содержит `cap` и порогом не является — первая редакция оси поймала на этом
   ложную пару `turnover_usd × capital_usd` (урок «личность берётся из
   СЕГМЕНТА»).
3. **ВЕЛИЧИНА ИЗМЕРЕНА** — ключ той же единицы, без порогового сегмента, чьё
   значение ВЫЧИСЛЕНО (зов, арифметика, условие). Пронос объявленного входа
   величиной наблюдения не является.
4. **ПАРА НЕ СУДИТСЯ** — в модуле нет ни одного `ast.Compare`, сводящего эти
   два имени. Сравнение ищется по именам, их псевдонимам (до неподвижной точки)
   и по СВЯЗКЕ КЛЮЧА С ИМЕНАМИ ЕГО ВЫРАЖЕНИЯ (один хоп, см. ниже).

ДВЕ ГРАНИЦЫ ВМЕСТО ОДНОГО ЧИСЛА (инв. #17)
───────────────────────────────────────────────────────────────────────────────
  ПРЕДМЕТ (НИЖНЯЯ граница) — пара напечатана в ОДНОМ выражении: читатель видит
  порог и величину рядом, и всё равно их никто не сводит.

  ВИЛКА (ВЕРХНЯЯ граница) — пара напечатана в РАЗНЫХ выражениях модуля. Это
  по-прежнему «число печатается и в вердикт не входит», но соседство в глазах
  читателя не доказано. Пара ADR-1212 (`wall_s` × `limit_s`) лежит именно
  здесь: её печать стои́т в ДРУГОЙ ветке того же `if/else`, и форма, объявившая
  бы это НЕ-находкой, потеряла бы названную ADR-1212 пару.

  НЕ ИЗМЕРЕНО — файл не прочитан или не разобран, с НАЗВАННОЙ причиной. Нулём
  это не считается.

КАЛИБРОВКА ОБЯЗАТЕЛЬНА, И ОНА ОТКАЗЫВАЕТ
───────────────────────────────────────────────────────────────────────────────
:func:`self_check` прогоняет мерку по ДВУМ синтетическим сценам одной формы —
до починки ADR-1212 и после. Не нашла первую либо нашла столько же во второй ⇒
прибор ОТКАЗЫВАЕТ кодом 2 и числа не печатает: мерка, потерявшая известного
члена, класс не сужает, а ПОДМЕНЯЕТ. Сцены синтетические НАМЕРЕННО — байты
допочиночной версии живут только в истории, а прод-клон УСЕЧЁН и на вопрос об
истории отвечать не способен (`.claude/rules/deployment.md`, поправка #1031).

ЧЕГО ЭТА МЕРА НЕ ДЕЛАЕТ
───────────────────────────────────────────────────────────────────────────────
* **Не судит ОСМЫСЛЕННОСТЬ сравнения.** Величина сцены, заведомо превышающая
  предел (у известного члена это `child_work_s` — ребёнок работает 0.05 с при
  пределе 0.001 с), от забытого бюджета этой мерой НЕ отличается. Поэтому
  найденное — КАНДИДАТЫ, а не доказанные дефекты, и ошибка идёт в сторону
  НАХОДКИ: правку зовут к ВЕРНОМУ коду. Решает человек, читая пару.
* **Не спрашивает, доходит ли сравнение до ВЕРДИКТА.** Судится «сравнения нет
  ВОВСЕ». Пара, которую сравнивают, но чьё сравнение до вердикта не доезжает,
  этой мерой не ловится, и население за этой границей НЕ ИЗМЕРЕНО.
* **ОДИН ХОП.** Связка ключа с именами его выражения прослеживается на один
  зов; сравнение, спрятанное за общим помощником глубже, мерке не видно — та же
  граница, что у сторожа претензии `injected-clock`.
* Охват ОБЪЯВЛЕН (:data:`SURFACE_ROOTS`) и ПЕЧАТАЕТСЯ: иначе «предмет 1» было
  бы ответом об охвате, а не о мире (ADR-1178/1179).
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Set, Tuple

_REPO = Path(__file__).resolve().parents[1]

#: Корни охвата. ОБЪЯВЛЕНЫ и ПЕЧАТАЮТСЯ — «предмет пуст» без охвата есть ответ
#: об охвате (ADR-1179). Тесты из охвата исключены: сцена, печатающая порог
#: рядом с величиной, — её работа, а не дефект.
SURFACE_ROOTS: Tuple[str, ...] = ("scripts", "spa_core")

#: Единицы величины. Пара обязана быть ОДНОЙ единицы: несоизмеримые числа никто
#: и не собирался сравнивать.
UNITS: Tuple[str, ...] = ("_ms", "_sec", "_s", "_usd", "_pct", "_pp", "_hours",
                          "_h", "_days", "_bytes", "_chars", "_n", "_x",
                          "_mb", "_gb", "_kb")

#: Пороговые СЕГМЕНТЫ имени (не подстроки — урок ложной пары `capital_usd`).
THRESHOLD_WORDS: Tuple[str, ...] = ("limit", "limits", "budget", "ceiling",
                                    "threshold", "cap", "caps", "floor", "slo",
                                    "deadline", "timeout", "quota", "horizon",
                                    "max", "maximum", "min", "minimum",
                                    "allowed", "predel")

#: Ключи ИСХОДА. Их наличие в словаре и делает его СТРОКОЙ НАБЛЮДЕНИЯ.
OUTCOME_KEYS: Tuple[str, ...] = ("outcome", "ok", "approved", "passed", "got",
                                 "satisfied", "success", "verdict", "state",
                                 "status")

#: Контейнеры, ВНУТРЬ которых связка значения не прослеживается: контейнер
#: привязкой НЕ является (`.claude/rules/deployment.md`, § про injected-clock —
#: авария 2026-08-04 имеет ровно форму «ключ лежит в словаре рядом»).
_CONTAINERS = (ast.Dict, ast.List, ast.Set, ast.Tuple, ast.DictComp,
               ast.ListComp, ast.SetComp, ast.GeneratorExp)

#: Природы третьего исхода. Род живёт У ПРОИЗВОДИТЕЛЯ и читателем ВВОЗИТСЯ по
#: имени атрибута: род, сверенный сам с собой, есть тавтология (урок ADR-1174).
UNMEASURED_NATURES: Tuple[str, ...] = ("not_read", "not_parsed", "no_surface_root",
                                       "calibration_lost", "reach_not_resolved")

#: Роды ДОСТИЖИМОСТИ вердикта результатом сравнения (вторая ось, ADR-1216).
#: Словарь объявлен ЗДЕСЬ и ввозится читателями по имени: род, сверенный сам с
#: собой, есть тавтология (урок ADR-1174).
REACHES: Tuple[str, ...] = ("verdict", "control", "dead")
_R_VERDICT, _R_CONTROL, _R_DEAD = REACHES

VERDICTS: Tuple[str, ...] = ("ONE_PREDICATE_FOUND", "ONE_PREDICATE_NONE",
                             "ONE_PREDICATE_UNMEASURED")
_V_FOUND, _V_NONE, _V_UNMEASURED = VERDICTS

EXIT_NONE, EXIT_FOUND, EXIT_UNMEASURED = 0, 1, 2


# ── словарь имён ────────────────────────────────────────────────────────────

def unit_of(key: str) -> Optional[str]:
    """Единица ключа по СУФФИКСУ, самый длинный сначала (`_hours` раньше `_h`)."""
    for unit in sorted(UNITS, key=len, reverse=True):
        if key.lower().endswith(unit) and len(key) > len(unit):
            return unit
    return None


def is_threshold(key: str) -> bool:
    """Пороговое ли имя — по СЕГМЕНТУ, а не по подстроке.

    `capital_usd` содержит `cap` подстрокой и порогом не является; первая
    редакция этой оси на нём и ошиблась, в сторону НАХОДКИ.
    """
    return bool(set(key.lower().strip("_").split("_")) & set(THRESHOLD_WORDS))


# ── разбор ──────────────────────────────────────────────────────────────────

def walk_outside_containers(node: ast.AST) -> Iterator[ast.AST]:
    """Обход, НЕ заходящий внутрь контейнерных литералов."""
    yield node
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _CONTAINERS):
            continue
        yield from walk_outside_containers(child)


def mentions(node: ast.AST, keys: Set[str], *, blind: bool = True) -> Set[str]:
    """Какие из `keys` УПОМЯНУТЫ в выражении — строкой-ключом или именем."""
    found: Set[str] = set()
    walker = walk_outside_containers(node) if blind else ast.walk(node)
    for sub in walker:
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and sub.value in keys:
            found.add(sub.value)
        elif isinstance(sub, ast.Name) and sub.id in keys:
            found.add(sub.id)
    return found


def module_numeric_constants(tree: ast.Module) -> Set[str]:
    """Имена модульного уровня, которым присвоено ЧИСЛО-литерал."""
    out: Set[str] = set()
    for node in getattr(tree, "body", []):
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, (int, float))
                and not isinstance(node.value.value, bool)):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out.add(target.id)
    return out


def params_with_declared_default(tree: ast.AST, consts: Set[str]) -> Set[str]:
    """Параметры, чьё умолчание — число или модульная числовая константа."""
    out: Set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        spec = node.args
        pairs: List[Tuple[ast.arg, Optional[ast.expr]]] = []
        if spec.defaults:
            positional = spec.posonlyargs + spec.args
            pairs += list(zip(positional[len(positional) - len(spec.defaults):],
                              spec.defaults))
        pairs += list(zip(spec.kwonlyargs, spec.kw_defaults))
        for arg, default in pairs:
            if default is None:
                continue
            if isinstance(default, ast.Constant) and isinstance(default.value, (int, float)):
                out.add(arg.arg)
            elif isinstance(default, ast.Name) and default.id in consts:
                out.add(arg.arg)
    return out


def is_computed(expr: ast.AST) -> bool:
    """ВЫЧИСЛЕНО ли значение: зов, арифметика или условие внутри."""
    return any(isinstance(n, (ast.Call, ast.BinOp, ast.IfExp, ast.Compare))
               for n in ast.walk(expr))


def is_passthrough(expr: ast.AST) -> bool:
    """ПРОНОС: имя, атрибут или литерал — ничего не считается."""
    return isinstance(expr, (ast.Name, ast.Attribute, ast.Constant))


def observation_rows(tree: ast.AST) -> Iterator[Dict[str, ast.expr]]:
    """Словари-литералы, несущие ключ ИСХОДА, — то есть СТРОКИ НАБЛЮДЕНИЯ."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        items: Dict[str, ast.expr] = {}
        for key, value in zip(node.keys, node.values):
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                items[key.value] = value
        # Охранник «ключей не меньше двух» СНЯТ как ИЗБЫТОЧНЫЙ, и равенство
        # ИЗМЕРЕНО (цикл #1374): пара требует ключа ИСХОДА плюс порога плюс
        # величины, то есть не меньше ТРЁХ ключей, поэтому `>= 2` не отсекал
        # ничего. Прогон полной поверхности с охранником и без него дал
        # побайтово одинаковые поверхность, предмет, вилку и неизмеренное.
        # Мутация этого охранника выживала — так поступают с ЭКВИВАЛЕНТНЫМ
        # мутантом: ему снимают гейт, а не выдумывают сцену.
        if set(items) & set(OUTCOME_KEYS):
            yield items


def row_split(items: Dict[str, ast.expr], consts: Set[str],
              declared_params: Set[str]) -> Dict[str, List[Tuple[str, str]]]:
    """ЕДИНСТВЕННАЯ дверь разбора СТРОКИ НАБЛЮДЕНИЯ на три рода ключа.

    Вынесено циклом #1380 (ADR-1217) ровно затем, чтобы у соседнего прибора
    населения не было СВОЕЙ копии этой классификации: разойдись копия — сосед
    мерил бы класс по другому определению порога, и «величина невидима мерке»
    стало бы утверждением о его копии, а не о мерке ADR-1213.

    Три рода, и третий — предмет ADR-1217:

    * ``thresholds`` — ОБЪЯВЛЕННЫЙ порог с единицей в ИМЕНИ (пара ADR-1213);
    * ``quantities`` — ИЗМЕРЕННАЯ величина с единицей в ИМЕНИ (пара ADR-1213);
    * ``unitless`` — ИЗМЕРЕННАЯ величина, у которой единицы в имени НЕТ ВОВСЕ,
      то есть :func:`unit_of` о ней молчит. Единица у неё пустая строка: имя
      не назвало её ни одной. Этот род ADR-1213 не видит ПО ПОСТРОЕНИЮ, и
      известный член класса — ``seconds`` рядом с ``limit_s`` у
      ``scripts/bounded_countdown_probe.py::primitive_control``.

    Порог и величина судятся ТЕМ ЖЕ предикатом, что и прежде; поведение
    :func:`candidate_pairs` этой правкой не меняется ни на байт.
    """
    thresholds: List[Tuple[str, str]] = []
    quantities: List[Tuple[str, str]] = []
    unitless: List[Tuple[str, str]] = []
    for key, value in items.items():
        unit = unit_of(key)
        if unit is None:
            # Величина БЕЗ единицы в имени: предмет ADR-1217. Порогом такое
            # имя не считаем — порог обязан быть ОБЪЯВЛЕН, а объявление
            # неизмеримой единицы читателю не проверить.
            if not is_threshold(key) and is_computed(value):
                unitless.append((key, ""))
            continue
        if is_threshold(key):
            declared = (isinstance(value, ast.Constant)
                        or (isinstance(value, ast.Name)
                            and (value.id in consts or value.id in declared_params
                                 or value.id == key)))
            if is_passthrough(value) and declared:
                thresholds.append((key, unit))
        elif is_computed(value):
            quantities.append((key, unit))
    return {"thresholds": thresholds, "quantities": quantities,
            "unitless": unitless}


def candidate_pairs(tree: ast.AST) -> Set[Tuple[str, str]]:
    """Пары «ИЗМЕРЕННАЯ величина × ОБЪЯВЛЕННЫЙ порог» одной единицы."""
    consts = module_numeric_constants(tree) if isinstance(tree, ast.Module) else set()
    declared_params = params_with_declared_default(tree, consts)
    pairs: Set[Tuple[str, str]] = set()
    for items in observation_rows(tree):
        split = row_split(items, consts, declared_params)
        thresholds, quantities = split["thresholds"], split["quantities"]
        for threshold, t_unit in thresholds:
            for quantity, q_unit in quantities:
                if t_unit != q_unit or quantity == threshold:
                    continue
                # Исключение «одинаковая ОСНОВА» СНЯТО как ИЗБЫТОЧНОЕ, и это
                # доказано и построением, и замером (цикл #1374): равенство
                # основ означает тождество СЕГМЕНТОВ имени, а тождество
                # сегментов означает одинаковый ответ `is_threshold` — то есть
                # оба имени были бы порогами либо оба величинами, и в одну пару
                # они не попали бы вовсе. Прогон полной поверхности без этого
                # исключения дал побайтово тот же вердикт.
                pairs.add((quantity, threshold))
    return pairs


def name_aliases(tree: ast.AST, keys: Set[str]) -> Dict[str, Set[str]]:
    """Имена, ЗНАЧЕНИЕ которых происходит от ключа, — до неподвижной точки.

    Контейнерный литерал привязкой НЕ является: `doc = {"wall_s": …}` не делает
    `doc` величиной, иначе любое `doc[...] == x` читалось бы как сравнение пары.
    """
    alias: Dict[str, Set[str]] = {}

    def derived(expr: ast.AST) -> Set[str]:
        got = mentions(expr, keys)
        for sub in walk_outside_containers(expr):
            if isinstance(sub, ast.Name) and sub.id in alias:
                got |= alias[sub.id]
        return got

    for _ in range(8):
        changed = False
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            if (isinstance(node.value, ast.Tuple) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Tuple)
                    and len(node.targets[0].elts) == len(node.value.elts)):
                for target, value in zip(node.targets[0].elts, node.value.elts):
                    if not isinstance(target, ast.Name):
                        continue
                    got = derived(value)
                    if got and not got <= alias.get(target.id, set()):
                        alias[target.id] = alias.get(target.id, set()) | got
                        changed = True
                continue
            if isinstance(node.value, _CONTAINERS):
                continue
            got = derived(node.value)
            if not got:
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and not got <= alias.get(target.id, set()):
                    alias[target.id] = alias.get(target.id, set()) | got
                    changed = True
        if not changed:
            break
    return alias


def row_value_bindings(tree: ast.AST, keys: Set[str]) -> Dict[str, Set[str]]:
    """Ключ строки СВЯЗАН с именами своего ВЫРАЖЕНИЯ-значения (ОДИН хоп).

    Без этого хопа мерка видит лишь одинаково НАПИСАННЫЕ имена: строка
    `{"age_hours": round(age_h, 3), "max_age_hours": max_age_h}` рядом со
    сравнением `age_h <= max_age_h` читалась бы как НЕсравнённая пара. Это была
    ложная находка на `spa_core/paper_trading/cycle_reporting.py`, и ошибка шла
    в сторону НАХОДКИ — то есть звала правку ВЕРНОГО кода.
    """
    out: Dict[str, Set[str]] = {}
    for items in observation_rows(tree):
        for key, value in items.items():
            if key not in keys:
                continue
            for sub in walk_outside_containers(value):
                if isinstance(sub, ast.Name):
                    out.setdefault(sub.id, set()).add(key)
    return out


def pair_comparisons(tree: ast.AST,
                     keys: Set[str]) -> Dict[frozenset, List[ast.Compare]]:
    """Пары имён → ВСЕ `ast.Compare`, которые их сводят.

    Считается и сведение на ОДНОЙ стороне (`wall / limit > 1.0` — законное
    суждение отношением), и на разных сторонах (`wall <= limit`).

    **Дверь ОДНА на обе оси.** Первая ось спрашивает «сравнения нет ВОВСЕ»,
    вторая — «доезжает ли РЕЗУЛЬТАТ сравнения до вердикта». Своя копия поиска
    у второй оси означала бы, что оси молча расходятся в том, какая пара вообще
    сравнена, — и тогда «пара сравнена» у одной и «пара не сравнена» у другой
    стали бы одновременно верны (урок ADR-1211).
    """
    alias = name_aliases(tree, keys)
    for name, bound in row_value_bindings(tree, keys).items():
        alias[name] = alias.get(name, set()) | bound

    def expand(expr: ast.AST) -> Set[str]:
        got = mentions(expr, keys)
        for sub in walk_outside_containers(expr):
            if isinstance(sub, ast.Name) and sub.id in alias:
                got |= alias[sub.id]
        return got

    out: Dict[frozenset, List[ast.Compare]] = {}

    def note(x: str, y: str, node: ast.Compare) -> None:
        if x == y:
            return
        out.setdefault(frozenset((x, y)), []).append(node)

    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        sides = [expand(node.left)] + [expand(c) for c in node.comparators]
        for i, left in enumerate(sides):
            for x in left:
                for y in left:
                    note(x, y, node)
            for j, right in enumerate(sides):
                if i >= j:
                    continue
                for x in left:
                    for y in right:
                        note(x, y, node)
    return out


def judged_pairs(tree: ast.AST, keys: Set[str]) -> Set[frozenset]:
    """Пары, СВЕДЁННЫЕ хотя бы одним сравнением. Тонкая обёртка над дверью."""
    return set(pair_comparisons(tree, keys))


# ── вторая ось: доезжает ли РЕЗУЛЬТАТ сравнения до вердикта ─────────────────

def parents_of(tree: ast.AST) -> Dict[int, ast.AST]:
    """Карта «узел → его родитель». Нужна, чтобы идти ВВЕРХ от сравнения."""
    out: Dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            out[id(child)] = node
    return out


def _assign_targets(node: ast.AST) -> List[ast.expr]:
    if isinstance(node, ast.Assign):
        return list(node.targets)
    target = getattr(node, "target", None)
    return [target] if target is not None else []


def _outcome_subscript(target: ast.AST) -> bool:
    """Цель вида `row["outcome"]` — то есть САМ вердикт."""
    for sub in ast.walk(target):
        if not isinstance(sub, ast.Subscript):
            continue
        index = sub.slice
        if (isinstance(index, ast.Constant) and isinstance(index.value, str)
                and index.value in OUTCOME_KEYS):
            return True
    return False


def verdict_reading_names(tree: ast.AST) -> Set[str]:
    """Имена, чьё ЗНАЧЕНИЕ читает вердикт — назад до неподвижной точки.

    Старт — имена в выражении-значении ключа ИСХОДА строки наблюдения: это и
    есть «значение, которое читает вердикт» из формулировки класса. Дальше
    срез идёт НАЗАД: присваивание имени из набора вносит в набор имена своего
    выражения. `row["ok"] = …` вердиктом является САМО, поэтому его правая
    часть тоже читается вердиктом.
    """
    read: Set[str] = set()
    for items in observation_rows(tree):
        for key, value in items.items():
            if key not in OUTCOME_KEYS:
                continue
            read |= {n.id for n in ast.walk(value) if isinstance(n, ast.Name)}
    for _ in range(8):
        before = set(read)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                continue
            value = getattr(node, "value", None)
            if value is None:
                continue
            targets = _assign_targets(node)
            named = {n.id for t in targets for n in ast.walk(t)
                     if isinstance(n, ast.Name)}
            if (named & read) or any(_outcome_subscript(t) for t in targets):
                read |= {n.id for n in ast.walk(value) if isinstance(n, ast.Name)}
        if read == before:
            break
    return read


def enclosing_function(node: ast.AST,
                       parents: Dict[int, ast.AST]) -> Optional[ast.AST]:
    """Функция, ВНУТРИ которой стоит узел (ближайшая). Нет — `None`."""
    cur: Optional[ast.AST] = parents.get(id(node))
    for _ in range(128):
        if cur is None:
            return None
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return cur
        cur = parents.get(id(cur))
    return None


def mentioned_names(tree: ast.AST) -> Set[str]:
    """Все имена, которые где-либо ЧИТАЮТСЯ (`ast.Load`)."""
    return {n.id for n in ast.walk(tree)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def branch_carries_a_verdict(branch: Sequence[ast.stmt],
                            verdict_names: Set[str]) -> bool:
    """Несёт ли ВЕТКА вердикт: `return` / `raise` / `break` / `continue` либо
    присваивание имени, которое читает вердикт (или `row["ok"] = …`).

    Без этого вопроса `if wall_s <= limit_s: return "honoured"` читалось бы как
    «результат ушёл в ветку и до вердикта не доехал» — ложная находка НА
    ИЗВЕСТНОМ ЧЛЕНЕ: ровно эту форму ADR-1212 и ADR-1215 в
    `scripts/bounded_countdown_probe.py` УЖЕ ПОЧИНИЛИ. Первая редакция этой оси
    так и ответила: 6 находок в одном починенном файле. Мерка, объявляющая
    находкой починенное, класс не сужает, а ПОДМЕНЯЕТ (урок G1172 п. 5).
    """
    for stmt in branch:
        for sub_node in ast.walk(stmt):
            if isinstance(sub_node, (ast.Return, ast.Raise, ast.Break,
                                     ast.Continue)):
                return True
            if isinstance(sub_node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = _assign_targets(sub_node)
                named = {n.id for t in targets for n in ast.walk(t)
                         if isinstance(n, ast.Name)}
                if (named & verdict_names) or any(_outcome_subscript(t)
                                                  for t in targets):
                    return True
    return False


def reach_of(node: ast.Compare, parents: Dict[int, ast.AST],
             verdict_names: Set[str], loaded: Set[str]) -> str:
    """Докуда доезжает РЕЗУЛЬТАТ сравнения: вердикт · ветка/печать · никуда.

    Идём ВВЕРХ от сравнения до первого узла, который результат ПОТРЕБЛЯЕТ.

    * `verdict` — результат лёг в значение ключа ИСХОДА, в `return`, в `raise`
      или в `assert` (последние два — вердикт fail-CLOSED), либо присвоен
      имени, которое читает вердикт, либо в `row["ok"] = …`;
    * `control` — результат ушёл в ветку (`if`/`while`/тернарник/`comprehension`),
      в зов, в печать или в имя, которое кто-то читает, но НЕ вердикт;
    * `dead` — результат отброшен: сравнение-инструкция либо имя, которое не
      читается нигде.

    Ошибка этой мерки намеренно идёт в сторону «ЧИСТО»: всё, в чём есть хоть
    шанс оказаться вердиктом (зов, передача аргументом), названо `control`, то
    есть попадает в ВЕРХНЮЮ границу вилки, а не в предмет. Мера, объявляющая
    находкой каждую вторую строку, будет отключена первым же читателем —
    так ошиблись ТРИ редакции первой оси (ADR-1213).
    """
    cur: ast.AST = node
    for _ in range(64):
        parent = parents.get(id(cur))
        if parent is None:
            return _R_DEAD
        if isinstance(parent, (ast.Return, ast.Raise, ast.Assert)):
            return _R_VERDICT
        if isinstance(parent, ast.Dict):
            for key, value in zip(parent.keys, parent.values):
                if value is not cur:
                    continue
                if (isinstance(key, ast.Constant) and isinstance(key.value, str)
                        and key.value in OUTCOME_KEYS):
                    return _R_VERDICT
            return _R_CONTROL
        if isinstance(parent, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = _assign_targets(parent)
            named = {n.id for t in targets for n in ast.walk(t)
                     if isinstance(n, ast.Name)}
            if (named & verdict_names) or any(_outcome_subscript(t) for t in targets):
                return _R_VERDICT
            return _R_CONTROL if (named & loaded) else _R_DEAD
        if isinstance(parent, (ast.If, ast.While)) and parent.test is cur:
            branches = list(parent.body) + list(getattr(parent, "orelse", []))
            if branch_carries_a_verdict(branches, verdict_names):
                return _R_VERDICT
            return _R_CONTROL
        if isinstance(parent, ast.IfExp) and parent.test is cur:
            # Тернарник сам есть ЗНАЧЕНИЕ: кто его потребляет, решает вопрос,
            # поэтому идём вверх дальше, а не отвечаем за потребителя.
            cur = parent
            continue
        if isinstance(parent, ast.comprehension):
            if any(test is cur for test in parent.ifs):
                return _R_CONTROL
        if isinstance(parent, ast.Call):
            return _R_CONTROL
        if isinstance(parent, (ast.JoinedStr, ast.FormattedValue)):
            return _R_CONTROL
        if isinstance(parent, ast.Expr):
            return _R_DEAD
        cur = parent
    return ""  # цепь родителей не разобрана — третий исход, а не вердикт


def printed_statements(tree: ast.AST) -> List[ast.AST]:
    """Выражения уровня инструкции, в которых есть f-строка, — то есть ПЕЧАТЬ."""
    out: List[ast.AST] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Expr, ast.Assign, ast.AugAssign, ast.Return)):
            continue
        value = getattr(node, "value", None)
        if value is None:
            continue
        if any(isinstance(sub, ast.JoinedStr) for sub in ast.walk(value)):
            out.append(node)
    return out


def analyse(tree: ast.AST) -> Dict[str, Any]:
    """Разбор ОДНОГО дерева: ДВЕ оси.

    Ось 1 (ADR-1213): пара не сведена сравнением ВОВСЕ ⇒ `subject` / `band`.
    Ось 2 (ADR-1216): пара СВЕДЕНА, но результат сравнения до вердикта не
    доезжает ⇒ `unreached` (результат отброшен) / `unreached_band` (результат
    ушёл в ветку, зов или печать, но не в вердикт).
    """
    pairs = candidate_pairs(tree)
    doc: Dict[str, Any] = {"pairs_n": len(pairs), "subject": [], "band": [],
                           "unreached": [], "unreached_band": [],
                           "lenient_only": [], "reach_unmeasured": []}
    if not pairs:
        return doc
    keys = {name for pair in pairs for name in pair}
    comparisons = pair_comparisons(tree, keys)
    judged = set(comparisons)
    parents = parents_of(tree)
    verdict_names = verdict_reading_names(tree)
    loaded = mentioned_names(tree)
    statements = printed_statements(tree)
    printed_in: Dict[str, List[int]] = {}
    for statement in statements:
        for name in mentions(statement, keys, blind=False):
            printed_in.setdefault(name, []).append(getattr(statement, "lineno", 0))
    for quantity, threshold in sorted(pairs):
        pair = frozenset((quantity, threshold))
        if pair in judged:
            reaches = [reach_of(node, parents, verdict_names, loaded)
                       for node in comparisons[pair]]
            at = min((getattr(n, "lineno", 0) for n in comparisons[pair]),
                     default=0)
            item = {"quantity": quantity, "threshold": threshold,
                    "compared_at": at}
            if _R_VERDICT in reaches:
                # ЩЕДРОСТЬ МЕРКИ ИЗМЕРЕНА, а не объявлена. Имена, которые
                # читает вердикт, собираются по ВСЕМУ модулю: `result` в
                # `spa_core/risk/capacity_limits.py` попадает в набор из чужой
                # строки наблюдения, и пара объявляется чистой ИМЕННО поэтому.
                # Ошибка такой мерки идёт в сторону «ЧИСТО», значит измеренный
                # ноль был бы НИЖНЕЙ границей, молча выданной за точную.
                # Поэтому тот же вопрос задаётся ВТОРОЙ раз, с набором имён
                # РОВНО той функции, где стои́т сравнение, и расхождение
                # ПЕЧАТАЕТСЯ третьей границей.
                strict = []
                for node in comparisons[pair]:
                    func = enclosing_function(node, parents)
                    names = (verdict_reading_names(func) if func is not None
                             else verdict_names)
                    strict.append(reach_of(node, parents, names, loaded))
                if _R_VERDICT not in strict:
                    doc["lenient_only"].append(dict(item, strict_reach=sorted(
                        r for r in set(strict) if r)))
                continue
            if "" in reaches and not (set(reaches) - {""}):
                doc["reach_unmeasured"].append(item)
            elif _R_CONTROL in reaches:
                doc["unreached_band"].append(item)
            else:
                doc["unreached"].append(item)
            continue
        together = [getattr(s, "lineno", 0) for s in statements
                    if {quantity, threshold} <= mentions(s, keys, blind=False)]
        if together:
            doc["subject"].append({"quantity": quantity, "threshold": threshold,
                                   "printed_together_at": min(together)})
        elif quantity in printed_in and threshold in printed_in:
            doc["band"].append({"quantity": quantity, "threshold": threshold,
                                "quantity_printed_at": min(printed_in[quantity]),
                                "threshold_printed_at": min(printed_in[threshold])})
    return doc


# ── калибровка: известный член обязан находиться ────────────────────────────

#: Сцена «до ADR-1212»: строка наблюдения несёт исход, объявленный предел и
#: измеренную стену; печать показывает предел рядом с величиной; сравнения НЕТ.
_SCENE_BEFORE = '''
LIMIT_S = 0.001

def trace(*, limit_s: float = LIMIT_S):
    t0 = clock()
    outcome = "ok" if wait(limit_s) else "timeout"
    return {"outcome": outcome, "limit_s": limit_s,
            "wall_s": round(clock() - t0, 6)}

def report(rows):
    row = rows[0]
    return f"предел {row['limit_s']} с · стена {row['wall_s']} с"
'''

#: Та же сцена ПОСЛЕ починки: добавлен ВТОРОЙ предикат. Первый не тронут.
_SCENE_AFTER = _SCENE_BEFORE + '''
def classify(row):
    wall, limit = row.get("wall_s"), row.get("limit_s")
    if wall is None or limit is None:
        return "unmeasured"
    return "honoured" if wall <= limit else "blown"
'''


#: Сцена ВТОРОЙ оси: пара СВЕДЕНА сравнением, а результат ОТБРОШЕН
#: (сравнение-инструкция). Первая ось здесь молчит ВЕРНО — сравнение есть.
_SCENE_REACH_DEAD = '''
LIMIT_S = 0.001

def trace(*, limit_s: float = LIMIT_S):
    t0 = clock()
    row = {"outcome": "ok", "limit_s": limit_s, "wall_s": round(clock() - t0, 6)}
    row["wall_s"] <= row["limit_s"]
    return row
'''

#: Единственный ВХОД, которым три сцены второй оси отличаются друг от друга:
#: ПОТРЕБИТЕЛЬ результата сравнения. Сцены строятся заменой РОВНО этой строки,
#: поэтому «различаются одним входом» — свойство построения, а не обещание.
_REACH_CONSUMER = '    row["wall_s"] <= row["limit_s"]'

#: Та же сцена, где результат сравнения ушёл В ВЕТКУ, которая его ПЕЧАТАЕТ, и
#: вердикта в ветке нет: ни `return`, ни `raise`, ни присваивания имени,
#: которое читает вердикт. Это ВЕРХНЯЯ граница населения оси 2.
_SCENE_REACH_CONTROL = _SCENE_REACH_DEAD.replace(
    _REACH_CONSUMER,
    '    if row["wall_s"] <= row["limit_s"]:\n'
    '        note(f"уложился в {row[\'limit_s\']} с")')

#: Та же сцена, где результат сравнения ЛЁГ В ВЕРДИКТ.
_SCENE_REACH_VERDICT = _SCENE_REACH_DEAD.replace(
    _REACH_CONSUMER,
    '    row["outcome"] = row["wall_s"] <= row["limit_s"]')


def self_check() -> Tuple[bool, List[str]]:
    """Калибровка ОБЕИХ осей: находит ли мерка известного члена и теряет ли
    его ПОСЛЕ починки.

    Обе половины обязательны у КАЖДОЙ оси. Нашлась только первая ⇒ мерка слепа;
    нашлись обе одинаково ⇒ мерка не различает починку, то есть отвечает не на
    тот вопрос.

    **У второй оси известный член СИНТЕТИЧЕСКИЙ, и это сказано вслух:** класс
    «сравнение есть, до вердикта не доезжает» назван границей прибора ADR-1213
    и НИ ОДНОГО члена в дереве за ним не названо — ровно поэтому население и
    меряется. Сцена поэтому несёт ФОРМУ вреда (результат отброшен), а не копию
    чужого файла.
    """
    lines: List[str] = []
    before = analyse(ast.parse(_SCENE_BEFORE))
    after = analyse(ast.parse(_SCENE_AFTER))
    before_n = len(before["subject"]) + len(before["band"])
    after_n = len(after["subject"]) + len(after["band"])
    lines.append(f"калибровка: сцена ДО починки — найдено {before_n}, "
                 f"сцена ПОСЛЕ — найдено {after_n}")
    if before_n < 1:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: известный член класса (форма ADR-1212 "
                     "до починки) мерке НЕ ВИДЕН — числа не печатаются")
        return False, lines
    if after_n >= before_n:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: починка ADR-1212 мерку не двигает — "
                     "она отвечает не на тот вопрос; числа не печатаются")
        return False, lines
    lines.append("   ✅ ось 1: известный член найден ДО починки и снят ПОСЛЕ — различает")

    dead = analyse(ast.parse(_SCENE_REACH_DEAD))
    held = analyse(ast.parse(_SCENE_REACH_CONTROL))
    live = analyse(ast.parse(_SCENE_REACH_VERDICT))
    dead_n = len(dead["unreached"]) + len(dead["unreached_band"])
    held_n = len(held["unreached"]) + len(held["unreached_band"])
    live_n = len(live["unreached"]) + len(live["unreached_band"])
    lines.append(f"калибровка оси 2 (достижимость вердикта), три сцены одним входом "
                 f"— ПОТРЕБИТЕЛЬ результата: ОТБРОШЕН — найдено {dead_n} "
                 f"(нижних {len(dead['unreached'])}), ВЕТКА С ПЕЧАТЬЮ — найдено "
                 f"{held_n} (верхних {len(held['unreached_band'])}), В ВЕРДИКТЕ — "
                 f"найдено {live_n}")
    if dead["reach_unmeasured"] or held["reach_unmeasured"] or live["reach_unmeasured"]:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: на сцене оси 2 цепь потребителей "
                     "результата НЕ РАЗОБРАНА — числа не печатаются")
        return False, lines
    if dead_n < 1:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: форма вреда оси 2 (сравнение есть, "
                     "результат отброшен) мерке НЕ ВИДНА — числа не печатаются")
        return False, lines
    if live_n >= dead_n:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: ось 2 не различает починку — результат "
                     "в вердикте читается так же, как отброшенный; числа не печатаются")
        return False, lines
    if len(dead["unreached"]) < 1 or dead["unreached_band"]:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: отброшенный результат попал НЕ в нижнюю "
                     "границу — границы перепутаны; числа не печатаются")
        return False, lines
    if len(held["unreached_band"]) < 1 or held["unreached"]:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: результат, ушедший в ветку с печатью, "
                     "попал НЕ в верхнюю границу — мерка не различает «отброшен» от "
                     "«не доехал»; числа не печатаются")
        return False, lines
    if live_n:
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: результат, ЛЁГШИЙ В ВЕРДИКТ, назван "
                     "находкой — мерка ошибается в сторону НАХОДКИ; числа не печатаются")
        return False, lines
    if (dead["subject"] or dead["band"] or held["subject"] or held["band"]
            or live["subject"] or live["band"]):
        lines.append("   КАЛИБРОВКА ПОТЕРЯНА: ось 1 нашла находку на сценах оси 2, где "
                     "сравнение ЕСТЬ — оси перепутаны; числа не печатаются")
        return False, lines
    lines.append("   ✅ ось 2: три исхода РАЗЛИЧЕНЫ — отброшен (низ) · ветка/печать "
                 "(верх) · в вердикте (чисто)")
    return True, lines


# ── перепись дерева ─────────────────────────────────────────────────────────

def surface(repo: Path, roots: Sequence[str] = SURFACE_ROOTS) -> Dict[str, Any]:
    """Пройти объявленные корни и собрать поверхность, предмет и вилку."""
    doc: Dict[str, Any] = {"roots": list(roots), "repo": str(repo),
                           "surface": [], "subject": [], "band": [],
                           "unreached": [], "unreached_band": [],
                           "lenient_only": [], "unmeasured": []}
    seen_root = False
    for root in roots:
        base = repo / root
        if not base.is_dir():
            doc["unmeasured"].append({"path": root, "nature": "no_surface_root",
                                      "reason": f"корня охвата нет в дереве: {base}"})
            continue
        seen_root = True
        for path in sorted(base.rglob("*.py")):
            rel = str(path.relative_to(repo))
            if f"{os.sep}tests{os.sep}" in f"{os.sep}{rel}" or path.name.startswith("test_"):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as exc:
                doc["unmeasured"].append({"path": rel, "nature": "not_read",
                                          "reason": f"{type(exc).__name__}: {exc}"})
                continue
            try:
                tree = ast.parse(text)
            except SyntaxError as exc:
                doc["unmeasured"].append({"path": rel, "nature": "not_parsed",
                                          "reason": f"{type(exc).__name__}: {exc}"})
                continue
            found = analyse(tree)
            if not found["pairs_n"]:
                continue
            doc["surface"].append(rel)
            for item in found["subject"]:
                doc["subject"].append({"path": rel, **item})
            for item in found["band"]:
                doc["band"].append({"path": rel, **item})
            for item in found["unreached"]:
                doc["unreached"].append({"path": rel, **item})
            for item in found["unreached_band"]:
                doc["unreached_band"].append({"path": rel, **item})
            for item in found["lenient_only"]:
                doc["lenient_only"].append({"path": rel, **item})
            for item in found["reach_unmeasured"]:
                doc["unmeasured"].append({
                    "path": rel, "nature": "reach_not_resolved",
                    "reason": f"пара «{item['quantity']}» × «{item['threshold']}» "
                              f"СВЕДЕНА сравнением (строка {item['compared_at']}), "
                              f"а цепь потребителей результата не разобрана — "
                              f"это НЕ «доезжает» и НЕ «не доезжает»"})
    if not seen_root:
        doc["unmeasured"].append({"path": str(repo), "nature": "no_surface_root",
                                  "reason": "ни одного корня охвата нет в дереве — "
                                            "поверхность не обойдена"})
    return doc


def verdict(repo: Optional[Path] = None,
            roots: Sequence[str] = SURFACE_ROOTS) -> Tuple[int, List[str], Dict[str, Any]]:
    """ЕДИНСТВЕННАЯ дверь вердикта — на оба читателя (CLI и шаг 0-офис).

    Своего `surface` и своей печати у читателя быть не должно: второй путь был
    бы местом, где печать CLI и печать шага расходятся МОЛЧА (урок ADR-1211).
    """
    repo = Path(repo) if repo is not None else _REPO
    calibrated, lines = self_check()
    if not calibrated:
        return EXIT_UNMEASURED, lines, {"verdict": _V_UNMEASURED,
                                        "nature": "calibration_lost",
                                        "calibration_lines": lines}
    doc = surface(repo, roots)
    found = bool(doc["subject"] or doc["band"]
                 or doc["unreached"] or doc["unreached_band"])
    doc["verdict"] = _V_FOUND if found else _V_NONE
    doc["calibration_lines"] = lines
    out = lines + report_lines(doc)
    if found:
        return EXIT_FOUND, out, doc
    if doc["unmeasured"]:
        return EXIT_UNMEASURED, out, doc
    return EXIT_NONE, out, doc


def report_lines(doc: Dict[str, Any]) -> List[str]:
    """Печать: охват НАЗВАН, границы ОБЕ у КАЖДОЙ оси, члены ПОИМЁННО."""
    out: List[str] = []
    subject, band, unmeasured = doc["subject"], doc["band"], doc["unmeasured"]
    unreached = doc.get("unreached", [])
    unreached_band = doc.get("unreached_band", [])
    lenient_only = doc.get("lenient_only", [])
    low, high = len(subject), len(subject) + len(band)
    out.append(f"охват ОБЪЯВЛЕН и НАПЕЧАТАН: {' · '.join(doc['roots'])} "
               f"(дерево {doc['repo']}; тесты вне охвата намеренно)")
    out.append(f"поверхность (модулей со строкой наблюдения, несущей порог и величину "
               f"одной единицы): {len(doc['surface'])}")
    if low == high:
        out.append(f"ПРЕДМЕТ: {low} пар(а/ы) — вилка {low}…{high} СОШЛАСЬ")
    else:
        out.append(f"ПРЕДМЕТ: ВИЛКА {low}…{high} пар — нижняя граница напечатана в ОДНОМ "
                   f"выражении с порогом, верхняя добавляет печать в РАЗНЫХ выражениях")
    for item in subject:
        out.append(f"  ПРЕДМЕТ {item['path']}: «{item['quantity']}» против порога "
                   f"«{item['threshold']}» — напечатаны ВМЕСТЕ (строка "
                   f"{item['printed_together_at']}), сравнения НЕТ ни одного")
    for item in band:
        out.append(f"  ВИЛКА+ {item['path']}: «{item['quantity']}» (печать строка "
                   f"{item['quantity_printed_at']}) против порога «{item['threshold']}» "
                   f"(печать строка {item['threshold_printed_at']}) — печать в РАЗНЫХ "
                   f"выражениях, сравнения НЕТ ни одного")
    u_low, u_high = len(unreached), len(unreached) + len(unreached_band)
    if u_low == u_high:
        out.append(f"ОСЬ 2 «сравнение ЕСТЬ, до ВЕРДИКТА не доезжает»: {u_low} "
                   f"пар(а/ы) — вилка {u_low}…{u_high} СОШЛАСЬ")
    else:
        out.append(f"ОСЬ 2 «сравнение ЕСТЬ, до ВЕРДИКТА не доезжает»: ВИЛКА "
                   f"{u_low}…{u_high} пар — нижняя граница: результат сравнения "
                   f"ОТБРОШЕН; верхняя добавляет результат, ушедший в ветку, зов "
                   f"или печать, но НЕ в значение, которое читает вердикт")
    for item in unreached:
        out.append(f"  ОСЬ2-ПРЕДМЕТ {item['path']}: «{item['quantity']}» против порога "
                   f"«{item['threshold']}» — СРАВНЕНЫ (строка {item['compared_at']}), "
                   f"а результат сравнения ОТБРОШЕН")
    for item in unreached_band:
        out.append(f"  ОСЬ2-ВИЛКА+ {item['path']}: «{item['quantity']}» против порога "
                   f"«{item['threshold']}» — СРАВНЕНЫ (строка {item['compared_at']}), "
                   f"результат ушёл в ветку/зов/печать, но до значения, которое "
                   f"читает вердикт, не доехал")
    if lenient_only:
        out.append(f"ЩЕДРОСТЬ МЕРКИ ИЗМЕРЕНА: {len(lenient_only)} пар(а/ы) чисты "
                   f"ТОЛЬКО потому, что имя вердикта объявлено ВНЕ их функции — "
                   f"третья граница населения, и нулём она не считается")
        for item in lenient_only:
            out.append(f"  ЩЕДРОСТЬ {item['path']}: «{item['quantity']}» против порога "
                       f"«{item['threshold']}» (строка {item['compared_at']}) — при "
                       f"наборе имён РОВНО своей функции результат доезжает лишь до "
                       f"{', '.join(item['strict_reach']) or 'ничего'}")
    else:
        out.append("ЩЕДРОСТЬ МЕРКИ ИЗМЕРЕНА: 0 — ни одна пара не стала чистой за счёт "
                   "имени вердикта из чужой функции; это ИЗМЕРЕННЫЙ ноль")
    if unmeasured:
        out.append(f"НЕ ИЗМЕРЕНО: {len(unmeasured)} — нулём это не считается")
        for item in unmeasured[:10]:
            out.append(f"  [{item['nature']}] {item['path']}: {item['reason']}")
    else:
        out.append("НЕ ИЗМЕРЕНО: 0 — это ИЗМЕРЕННЫЙ ноль по объявленному охвату")
    out.append("НЕ ДОКЛАДЫВАЕТ: ОСМЫСЛЕННОСТЬ сравнения (величина сцены, заведомо "
               "превышающая предел, от забытого бюджета неотличима) · ВЕРНО ли "
               "сравнение (ось 2 спрашивает, ДОЕЗЖАЕТ ли результат, а не прав ли он) · "
               "сравнение и его потребитель за помощником ГЛУБЖЕ одного хопа · "
               "величина, у которой единицы в ИМЕНИ нет вовсе (карточка "
               "inbox-izmerit-naselenie-klassa-velichina-bez-e)")
    out.append("ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, ни стоп-кран, ни "
               "аллокатор, ни живой трек, ни landing/, ни карточки им не трогаются")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", default=str(_REPO),
                        help="дерево замера; умолчание ПЕЧАТАЕТСЯ")
    parser.add_argument("--roots", default=",".join(SURFACE_ROOTS),
                        help="корни охвата через запятую")
    parser.add_argument("--json", action="store_true", help="машинный вывод")
    parser.add_argument("--self-check", action="store_true",
                        help="только калибровка на известном члене класса")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.self_check:
        ok, lines = self_check()
        for line in lines:
            print(line)
        return EXIT_NONE if ok else EXIT_UNMEASURED

    repo = Path(args.repo_root).resolve()
    if not repo.is_dir():
        print(f"[{_V_UNMEASURED}] названное дерево не читается: {repo}", file=sys.stderr)
        return EXIT_UNMEASURED
    roots = tuple(r.strip() for r in args.roots.split(",") if r.strip())
    code, lines, doc = verdict(repo, roots)
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    else:
        print("— мерка с ОДНИМ предикатом там, где их ДВА (ADR-1212 → класс) —")
        for line in lines:
            print(line)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
