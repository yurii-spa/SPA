#!/usr/bin/env python3
"""Перепись класса «проба печатает ПРИЧИНУ, которой не мерила, при НАЗВАННОЙ причине
у мерящей двери» (ADR-1221, цикл #1387).

ЧТО ЗА КЛАСС И ОТКУДА ОН ВЗЯЛСЯ
--------------------------------
Замер 2026-12-09 на чистом `origin/main` `da2b7c21d`: свод §50 приказа владельца
«Portfolio CIO» дал **6 · 10 · 4**, а все циклы с #1337 по #1385 мерили **7 · 10 · 3**.
Критерий `daily_report_carries_every_cio_item` потерял ✅ и ушёл в НЕ ИЗМЕРЕНО с причиной:

    «ни одного ИЗМЕРЕННОГО отказа нет, а доходимость не измерена
     (нет рендера с ≥3 значащими цифрами): {'Break-even': None} — НЕ ИЗМЕРЕНО»

Причина НЕВЕРНА, и неверна она не в мелочи. У пункта `Break-even` сегодня
`payback_days = None`, потому что ход дня теряет деньги (`gain_pp = -1.865`), и срок
окупаемости НЕ СУЩЕСТВУЕТ — лента решений так и пишет: `payback_too_long:undefined`.
Рендера нет не оттого, что цифр мало, а оттого, что ЧИСЛА НЕТ ВОВСЕ. И мерящая дверь
(`spa_core.analytics.daily_report_census`) это ИЗМЕРИЛА и НАЗВАЛА — поле строки
`reach_reason`: «последняя запись ленты значения не несёт». Проба эту причину
ВЫБРОСИЛА и подставила свою.

Население дня, по которому класс кусает, ИЗМЕРЕНО по ленте: `payback_days is None`
у **36 из 227** записей (15,9 %), и все 36 — дни с отрицательным `gain_pp`. То есть
состояние не случайность одного утра, а штатная шестая часть дней, в которые свод §50
читается как «стало хуже», а названная причина отправляет читателя искать короткие
цифры там, где искать нечего.

ЧЕМ ЭТО ОТЛИЧАЕТСЯ ОТ СОСЕДНИХ КЛАССОВ
---------------------------------------
Инвариант #17 требует, чтобы «не измерено» было ОТЛИЧИМО от нуля и от успеха. Здесь
вердикт как раз честен — `unmeasured`, а не «исполнено». Предмет другой и на уровень
глубже: **ПРИЧИНА неизмеренности напечатана, но не измерена**, хотя рядом лежит
измеренная. Три разных мира («значения не существует» · «значение есть, цифр мало» ·
«ярлыка в тексте нет») печатаются ОДНОЙ фразой, и читатель не может ни разделить их,
ни починить.

РАЗЛИЧАЮЩИЙ КОНТРОЛЬ НАЙДЕН В ТОМ ЖЕ ФАЙЛЕ, а не выдуман. Соседняя проба на ОДИН
пункт `_probe_cio_report_item_has_producer_and_reaches` читает ту же дверь и печатает
`row.get('reach_reason')` — измеренную причину. Две пробы, один файл, одна дверь:
одна берёт причину у двери, другая её сочиняла. Значит дело не в том, что причины нет
и не в том, что её негде взять.

ЧТО МЕРИТ ЭТОТ ПРИБОР
----------------------
Единица населения — **ВЕТКА ВЕРДИКТА пробы, выбранная по полю ДОХОДИМОСТИ**: внутри
функции `_probe_*` стои́т `return <ВЕРДИКТ>, <причина>`, и решение этой ветки зависит
от поля, чьё имя несёт `reach`, сравнённого с `None` / `True` / `False`. Вопрос к
единице один: **читает ли напечатанная причина хоть одно поле причины мерящей двери**
(имя несёт `reason` либо `evidence`).

Разбор СИНТАКСИЧЕСКИЙ (AST), не текстовый: фраза в причине — это то, что класс
ПРОИЗВОДИТ, и опознавать член по ней значило бы мерить свой же вывод. Имена
разрешаются по локальным привязкам ДО НЕПОДВИЖНОЙ ТОЧКИ (у §34 печатаемый перечень
отстоит от ветки на ДВА хопа: `unknown` ← `unreached` ← сравнение с `None`), предел
глубины объявлен входом и ПЕЧАТАЕТСЯ.

Исходы различимы (инв. #17):

* ``cause_from_the_door`` — причина взята у двери (не находка, и это КОНТРОЛЬ: класс
  не «так устроено везде»);
* ``cause_not_read_from_the_door`` — **НАХОДКА**: ветка выбрана по доходимости, а
  напечатанная причина не читает ни одного поля причины. Счёт этого исхода есть
  ВЕРХНЯЯ граница предмета: вторая половина класса («а НАЗЫВАЕТ ли дверь причину
  вообще») AST-меркой не спрашивается, и у одной двери её нет вовсе — см. ниже;
* ``not_reach_gated`` — ветка решается не доходимостью, в население не входит;
* ``unmeasured`` — с НАЗВАННОЙ причиной: файл не разобран · имя в ветке не разрешено
  (тогда «не входит в население» сказать НЕЛЬЗЯ) · у корня охвата нет ни одной пробы.

Чего прибор НЕ ДОКЛАДЫВАЕТ. **НАЗЫВАЕТ ли дверь причину вообще** — шага в рантайм у
мерки нет, поэтому счёт «не читается у двери» есть ВЕРХНЯЯ граница предмета. Замер
#1387 по рукам: у `daily_report_census` строка несёт `reach_reason`, у
`owner_ui_census` — `main_reach_evidence["reason"]` (ОБА названы ⇒ ОБА предмет), а у
`portfolio_kpi_census.bound_word_reach` поля причины НЕТ ни одного, и печатающая оттуда
`carrier_outcome` проба отдаёт ЛУЧШЕЕ ИЗМЕРЕННОЕ ⇒ предметом НЕ является.

Отсюда ДВА замера #1387, и оба датированы нарочно — чтобы строка про границы не стала
ложью после починки (урок ADR-1219 (цикл #1384)): **ДО правки** предмет **3** пробы / 6 веток при
верхней границе **7**; **ПОСЛЕ** предмет **0** при верхней границе **1** (та самая
проба §33, у чьей двери причины нет). Ноль здесь ИЗМЕРЕН, а не предположен, и держат
его калибровка (4 пробы, ослепление = код 2) и батарея контролей в обе стороны.

· ВЕРНА ли причина, взятая у двери (он спрашивает, взята ли
она ОТТУДА, а не правду ли говорит дверь) · причину, добытую через ПОМОЩНИКА за
границей функции — виден ОДИН уровень локальных привязок внутри тела пробы, и это та
же граница, о которую спотыкается сторож претензии `injected-clock` · ветку, чей
вердикт собран не литеральным именем `UNMEASURED`/`NOT_SATISFIED` · ОБЛАСТИ ВИДИМОСТИ:
привязки собираются обходом ВСЕГО тела пробы, поэтому локальное имя вложенной функции
видно и снаружи — ошибка идёт в сторону «имя разрешено», то есть в сторону «не входит в
население», и это НАЗВАНО, а не спрятано (цена измерена сценой: имя, привязанное только
внутри `def _inner`, уводило ветку из третьего исхода в `not_reach_gated`) · поверхности за
пределами НАЗВАННЫХ входом корней — их пустота этим прибором НЕ измеряется, и нулём
не считается.

Прибор только ЧИТАЕТ: ни пробы, ни приборы, ни карточки, ни `data/` им не правятся.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from typing import Any, Dict, Iterable, List, Optional, Tuple

#: Охват по УМОЛЧАНИЮ. Это именно умолчание, а не свойство класса: корни берутся
#: входом `--surface`, печатаются в ответе, и «за этими корнями пусто» прибор НЕ
#: утверждает (урок ADR-1219 — охват, живущий константой, делает вопрос «а что за
#: охватом» незадаваемым).
DEFAULT_SURFACES: Tuple[str, ...] = ("spa_core/monitoring/card_acceptance.py",)

#: Имя функции-пробы. Реестр `card_acceptance.PROBES` зовёт их по значению, а не по
#: имени, но объявлены они этим префиксом, и префикс — ВХОД (`--probe-prefix`).
DEFAULT_PROBE_PREFIX = "_probe_"

#: Поле, по которому ветка решает о ДОХОДИМОСТИ.
REACH_RE = re.compile(r"reach", re.IGNORECASE)

#: Поле, НЕСУЩЕЕ измеренную причину. `reason` — прямое имя (`reach_reason`,
#: `locality_reason`), `evidence` — словарь улики, у которого причина внутри
#: (`main_reach_evidence["reason"]`): читатель, взявший улику целиком, причину взял.
#:
#: Мерка РЕГИСТРОЗАВИСИМА, и это не косметика. Первая редакция спрашивала
#: `re.IGNORECASE`, и ярлык пункта владельца `"Reason"` — ключ словаря ПУНКТОВ §34, а
#: не поле причины — прошёл за поле: проба `_probe_owner_report_reason_reaches_the_owner`
#: вышла КОНТРОЛЕМ, хотя печатает «(рендера нет)» литералом и отдаёт `kind` вместо
#: причины. Ложный контроль СКРЫЛ третьего члена класса, то есть ошибка шла в сторону
#: «чисто» — ровно та, против которой весь этот класс и написан. Поля в проекте
#: snake_case, ярлыки владельца — английские фразы с большой буквы, и различие это
#: ИЗМЕРЕНО, а не предположено.
CAUSE_RE = re.compile(r"(?:^|_)reason$|evidence")

#: Литеральные имена вердиктов, у которых ЕСТЬ печатаемая причина. `SATISFIED` сюда не
#: входит намеренно: он не утверждает о неизмеренности, и спрашивать у него причину
#: значило бы раздуть население ветками, которых класс не касается.
VERDICTS_WITH_A_CAUSE: Tuple[str, ...] = ("UNMEASURED", "NOT_SATISFIED")

#: Предел раскрытия локальных привязок. ВХОД (`--bind-depth`), а не константа: у §34
#: печатаемый перечень отстоит от сравнения с `None` на ДВА хопа, и предел, выбранный
#: молча, решал бы за меру, видит она класс или нет.
DEFAULT_BIND_DEPTH = 6

CAUSE_FROM_THE_DOOR = "cause_from_the_door"
#: Исход назван ТЕМ, ЧТО ИЗМЕРЕНО: ветка причину у двери НЕ ЧИТАЕТ. «Выдумал» — вывод
#: на полшага дальше, и он требует ВТОРОЙ половины («а дверь её называет?»), которой у
#: AST-мерки нет: у двери `portfolio_kpi_census.bound_word_reach` поля причины НЕТ
#: ВОВСЕ (замер #1387 — ключи `carrier, carrier_outcome, const, out_key, reaches,
#: silent, surfaces, surfaces_declared, unmeasured, word`), и проба, печатающая оттуда
#: `carrier_outcome`, отдаёт ЛУЧШЕЕ ИЗМЕРЕННОЕ, а не сочиняет. Поэтому счёт этого
#: исхода есть ВЕРХНЯЯ граница предмета, ошибка идёт в сторону НАХОДКИ, и это сказано
#: вслух, а не спрятано в вердикт.
CAUSE_NOT_READ = "cause_not_read_from_the_door"
NOT_REACH_GATED = "not_reach_gated"
UNMEASURED = "unmeasured"

OUTCOMES: Tuple[str, ...] = (CAUSE_FROM_THE_DOOR, CAUSE_NOT_READ, NOT_REACH_GATED, UNMEASURED)

#: КАЛИБРОВКА прибора: пробы, чьи ветки, решаемые доходимостью, он ОБЯЗАН ВИДЕТЬ В
#: НАСЕЛЕНИИ — любым из двух предметных исходов (`cause_from_the_door` либо
#: `cause_not_read_from_the_door`). Выпала ветка в `not_reach_gated` либо в
#: `unmeasured` ⇒ мера ОСЛЕПЛА, и отвечать о населении она не вправе.
#:
#: Почему калибровка именно такая, а не «эти пробы обязаны быть НАХОДКАМИ». Вторая
#: форма стои́т того же дефекта, что ADR-1219 (цикл #1384) нашёл у строки «НЕ ДОКЛАДЫВАЕТ»:
#: утверждение, датированное замером ДО починки, становится ложью ПОСЛЕ неё. Первая
#: редакция так и была написана — и прибор выдал код 2 на СВОЕЙ ЖЕ починке, объявив
#: «потеряны члены» ровно потому, что члены ПОЧИНЕНЫ. Калибровка обязана переживать
#: исправление предмета, иначе она мерит не зрение прибора, а состояние мира.
#:
#: ЗАМЕР #1387 (09.12, вершина `da2b7c21d`) — число, а не гейт: у первых трёх проб ОБЕ
#: ветки были `cause_not_read_from_the_door` (6 веток из 2429), после починки — все
#: шесть `cause_from_the_door`. Четвёртая читала причину у двери и ДО правки.
KNOWN_IN_POPULATION: Tuple[Tuple[str, str], ...] = (
    ("spa_core/monitoring/card_acceptance.py", "_probe_daily_report_carries_every_cio_item"),
    ("spa_core/monitoring/card_acceptance.py", "_probe_owner_main_screen_is_owner_first"),
    # Третьего нашёл НЕ глаз, а сужение мерки: при `re.IGNORECASE` ярлык пункта
    # `"Reason"` проходил за поле причины, и эта проба числилась КОНТРОЛЕМ.
    ("spa_core/monitoring/card_acceptance.py", "_probe_owner_report_reason_reaches_the_owner"),
    # Проба-КОНТРОЛЬ дня находки: она читала `reach_reason` ещё до правки, и её потеря
    # первой редакцией мерки («сравнение по ИМЕНИ, а не по разрешённому ключу»)
    # показала, что счёт находок БЕЗ контроля неотличим от «прибор красит всё».
    ("spa_core/monitoring/card_acceptance.py", "_probe_cio_report_item_has_producer_and_reaches"),
)


# ─────────────────────────── разбор выражений ────────────────────────────────

def _field_names(node: ast.AST) -> List[str]:
    """Имена ПОЛЕЙ, прочитанных в выражении: аргумент-литерал у `.get(...)`,
    литеральный ключ подписки и имя атрибута. Имя локальной переменной полем НЕ
    является — его раскрывает `_expand`."""
    out: List[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) \
                and sub.func.attr == "get" and sub.args:
            first = sub.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                out.append(first.value)
        elif isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.Constant) \
                and isinstance(sub.slice.value, str):
            out.append(sub.slice.value)
        elif isinstance(sub, ast.Attribute):
            out.append(sub.attr)
    return out


def _names_read(node: ast.AST) -> List[str]:
    """Локальные имена, ПРОЧИТАННЫЕ в выражении."""
    return [n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)]


def _expand(node: ast.AST, binds: Dict[str, ast.AST], known: Iterable[str], depth: int
            ) -> Tuple[List[ast.AST], List[str]]:
    """Выражение ВМЕСТЕ с правыми частями всех локальных имён, которые оно читает —
    до неподвижной точки, но не глубже ``depth``.

    Возвращает (узлы, НЕРАЗРЕШЁННЫЕ имена). Неразрешённое имя — НЕ «его там нет»: это
    третий исход, из-за которого ветка уходит в `unmeasured`, а не в «не входит в
    население» (иначе мера врала бы в сторону «чисто»).

    ``known`` — имена, про которые ИЗМЕРЕНО, что выражения у них в теле пробы нет ПО
    ПОСТРОЕНИЮ: параметры функции · модульные привязки и импорты файла · встроенные ·
    цели цикла, разбора исключения, `with` и включения. Считать их неразрешёнными
    значило бы объявить НЕ ИЗМЕРЕННОЙ каждую ветку, у которой в условии стои́т `arg`
    или `os` (замер первой редакции: таких 100 %), то есть ответить «нечем судить» о
    мере, которой судить было чем.
    """
    known_set = set(known)
    nodes: List[ast.AST] = [node]
    seen: set[int] = {id(node)}
    unresolved: List[str] = []
    frontier: List[ast.AST] = [node]
    for _ in range(max(0, depth)):
        nxt: List[ast.AST] = []
        for cur in frontier:
            for name in _names_read(cur):
                rhs = binds.get(name)
                if rhs is None:
                    if name not in known_set:
                        unresolved.append(name)
                    continue
                if id(rhs) in seen:
                    continue
                seen.add(id(rhs))
                nodes.append(rhs)
                nxt.append(rhs)
        if not nxt:
            break
        frontier = nxt
    return nodes, sorted(set(unresolved))


def _reach_gated(nodes: Iterable[ast.AST], binds: Dict[str, ast.AST],
                 known: Iterable[str], depth: int) -> Optional[str]:
    """Решается ли ветка полем ДОХОДИМОСТИ. Возврат — улика (текст сравнения) либо
    ``None``.

    Требуется ИМЕННО сравнение с `None`/`True`/`False` через `is`/`is not`, а не
    просто упоминание поля: «поле прочитано» и «по полю принято решение» — разные
    утверждения, и первое раздуло бы население любой веткой, которая поле печатает.

    ЛЕВАЯ ЧАСТЬ сравнения раскрывается ТЕМИ ЖЕ привязками, что и всё выражение. Без
    этого контроль терялся: у соседней пробы стои́т `reach = row.get("report_reach")`,
    а потом `if reach is False` — сравнение по ИМЕНИ, и мерка, читавшая только
    литеральные ключи у `Compare.left`, объявляла её «решается не доходимостью». Форма,
    теряющая известный КОНТРОЛЬ, так же негодна, как теряющая известного члена: число
    находок без контроля неотличимо от «прибор красит всё, что видит».
    """
    for node in nodes:
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Compare):
                continue
            # Набор операторов ШИРЕ пары `is`/`is not` намеренно: `== None` и
            # `!= None` решают о доходимости ровно так же, и мерка, знавшая только
            # тождество, ошибалась бы в сторону «чисто» — то есть скрывала бы члена
            # (урок ложного КОНТРОЛЯ, § `CAUSE_RE`). Шире этого набора брать нельзя:
            # `>`/`in` по полю доходимости решения о НЕЙ не принимают, и счёт раздуло
            # бы любой веткой, которая поле просто упоминает.
            if not any(isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq))
                       for op in sub.ops):
                continue
            if not any(isinstance(c, ast.Constant) and (c.value is None or c.value is True
                                                        or c.value is False)
                       for c in sub.comparators):
                continue
            left_nodes, _unres = _expand(sub.left, binds, known, depth)
            fields = [f for ln in left_nodes for f in _field_names(ln) if REACH_RE.search(f)]
            if fields:
                try:
                    return f"{ast.unparse(sub)}"
                except Exception:  # noqa: BLE001 — улика не вердикт
                    return f"сравнение по полю {fields[0]!r}"
    return None


def _cause_fields(nodes: Iterable[ast.AST]) -> List[str]:
    """Поля ПРИЧИНЫ, прочитанные напечатанным сообщением."""
    out: List[str] = []
    for node in nodes:
        out.extend(f for f in _field_names(node) if CAUSE_RE.search(f))
    return sorted(set(out))


# ─────────────────────────── обход одной пробы ───────────────────────────────

def _collect_binds(fn: ast.AST) -> Dict[str, ast.AST]:
    """Локальные привязки тела пробы: `имя = <выражение>`.

    Повторное присваивание одного имени оставляет ПОСЛЕДНЮЮ правую часть — и это
    названный выбор: перечитывать значение в точке ветки прибор не умеет, поэтому
    ошибаться он обязан в сторону НАХОДКИ (взяв более поздний, обычно более богатый
    вид), а не в сторону «чисто».
    """
    binds: Dict[str, ast.AST] = {}
    for sub in ast.walk(fn):
        if isinstance(sub, ast.Assign) and len(sub.targets) == 1 \
                and isinstance(sub.targets[0], ast.Name):
            binds[sub.targets[0].id] = sub.value
        elif isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name) \
                and sub.value is not None:
            # Реестр, объявленный `NAME: type = {...}`, читателю `ast.Assign` НЕ ВИДЕН —
            # тот же дефект, что нашёлся у переписи сцен (ADR-1182).
            binds[sub.target.id] = sub.value
        elif isinstance(sub, ast.NamedExpr) and isinstance(sub.target, ast.Name):
            binds[sub.target.id] = sub.value
    return binds


def _bound_without_expression(fn: ast.AST) -> set[str]:
    """Имена, ПРИВЯЗАННЫЕ в теле пробы формой, у которой правой части нет: параметр ·
    цель цикла · цель включения · имя разбора исключения · `with ... as` · `AugAssign`.

    Это ИЗМЕРЕНИЕ, а не допущение: про такое имя известно, что выражения в теле нет ПО
    ПОСТРОЕНИЮ, поэтому «не разрешено» о нём было бы ложным третьим исходом.
    """
    out: set[str] = set()
    args = getattr(fn, "args", None)
    if args is not None:
        for group in (getattr(args, "posonlyargs", []), args.args, args.kwonlyargs):
            out.update(a.arg for a in group)
        for extra in (args.vararg, args.kwarg):
            if extra is not None:
                out.add(extra.arg)
    for sub in ast.walk(fn):
        if isinstance(sub, (ast.For, ast.AsyncFor)):
            out.update(n.id for n in ast.walk(sub.target) if isinstance(n, ast.Name))
        elif isinstance(sub, ast.comprehension):
            out.update(n.id for n in ast.walk(sub.target) if isinstance(n, ast.Name))
        elif isinstance(sub, ast.ExceptHandler) and sub.name:
            out.add(sub.name)
        elif isinstance(sub, ast.withitem) and sub.optional_vars is not None:
            out.update(n.id for n in ast.walk(sub.optional_vars) if isinstance(n, ast.Name))
        elif isinstance(sub, ast.AugAssign) and isinstance(sub.target, ast.Name):
            out.add(sub.target.id)
        elif isinstance(sub, ast.Import):
            # Пробы ввозят свои приборы ЛОКАЛЬНО (`from … import x as drc`) — ровно
            # затем, чтобы «прибор не ввезён» был отдельным исходом. Считать такое имя
            # неразрешённым значило бы объявить НЕ ИЗМЕРЕННОЙ каждую пробу проекта.
            out.update((a.asname or a.name.split(".")[0]) for a in sub.names)
        elif isinstance(sub, ast.ImportFrom):
            out.update((a.asname or a.name) for a in sub.names)
        elif isinstance(sub, ast.Assign):
            # Распаковка (`a, b = …`) и присваивание в атрибут/подписку: имя привязано,
            # а ОДНОГО выражения за ним нет — `_collect_binds` такие формы не берёт
            # намеренно, и молчать о них нельзя.
            for tgt in sub.targets:
                if isinstance(tgt, ast.Name):
                    continue
                out.update(n.id for n in ast.walk(tgt) if isinstance(n, ast.Name)
                           and isinstance(n.ctx, ast.Store))
        elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) \
                and sub is not fn:
            inner = getattr(sub, "args", None)
            if inner is not None:
                for group in (getattr(inner, "posonlyargs", []), inner.args, inner.kwonlyargs):
                    out.update(a.arg for a in group)
            name = getattr(sub, "name", None)
            if name:
                out.add(name)
    return out


def _module_level_names(tree: ast.AST) -> set[str]:
    """Модульные привязки и импорты файла — выражения у них есть, но ВНЕ тела пробы.
    Прибор видит ОДИН уровень локальных привязок и говорит это вслух."""
    out: set[str] = set()
    for sub in ast.iter_child_nodes(tree):
        if isinstance(sub, ast.Assign):
            out.update(n.id for t in sub.targets for n in ast.walk(t) if isinstance(n, ast.Name))
        elif isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name):
            out.add(sub.target.id)
        elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(sub.name)
        elif isinstance(sub, ast.Import):
            out.update((a.asname or a.name.split(".")[0]) for a in sub.names)
        elif isinstance(sub, ast.ImportFrom):
            out.update((a.asname or a.name) for a in sub.names)
        elif isinstance(sub, (ast.If, ast.Try)):
            for leaf in ast.walk(sub):
                if isinstance(leaf, ast.Import):
                    out.update((a.asname or a.name.split(".")[0]) for a in leaf.names)
                elif isinstance(leaf, ast.ImportFrom):
                    out.update((a.asname or a.name) for a in leaf.names)
                elif isinstance(leaf, ast.Assign):
                    out.update(n.id for t in leaf.targets for n in ast.walk(t)
                               if isinstance(n, ast.Name))
    return out


def _verdict_returns(fn: ast.AST) -> List[Tuple[str, ast.AST, List[ast.AST]]]:
    """Ветки вердикта пробы: (имя вердикта, выражение причины, объемлющие условия).

    Объемлющие условия собираются СТЕКОМ при обходе, а не поиском родителя: у AST
    родительских ссылок нет, и «ближайший `If` по номеру строки» дал бы ветку соседа.
    """
    found: List[Tuple[str, ast.AST, List[ast.AST]]] = []

    def walk(node: ast.AST, tests: List[ast.AST]) -> None:
        # Разбор идёт по САМОМУ узлу, а не по его детям. Первая редакция спрашивала
        # `isinstance` у детей — и условие ВЕРХНЕГО уровня тела пробы в стек не
        # попадало ни разу: все 2022 ветки вышли «решается не доходимостью», то есть
        # мера отвечала «класс пуст» о поверхности, которой не видела. Поймал это
        # контроль ИЗВЕСТНЫХ членов, а не чтение глазами.
        if isinstance(node, ast.If):
            # И `body`, и `orelse` решаются ТЕМ ЖЕ условием: полярность для вопроса
            # «зависит ли решение от доходимости» не важна.
            for stmt in node.body:
                walk(stmt, tests + [node.test])
            for stmt in node.orelse:
                walk(stmt, tests + [node.test])
            return
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple) \
                and len(node.value.elts) == 2 \
                and isinstance(node.value.elts[0], ast.Name) \
                and node.value.elts[0].id in VERDICTS_WITH_A_CAUSE:
            found.append((node.value.elts[0].id, node.value.elts[1], list(tests)))
            return
        for _field, value in ast.iter_fields(node):
            items = value if isinstance(value, list) else [value]
            for item in items:
                if isinstance(item, ast.AST):
                    walk(item, tests)

    for stmt in getattr(fn, "body", []):
        walk(stmt, [])
    return found


def classify_probe(fn: ast.AST, rel: str, depth: int,
                   module_names: Iterable[str] = ()) -> List[Dict[str, Any]]:
    """Ветки ОДНОЙ пробы с исходом у каждой."""
    binds = _collect_binds(fn)
    # Dunder-имена модуля (`__file__`, `__name__`) привязывает интерпретатор, и
    # выражения у них в дереве нет ПО ПОСТРОЕНИЮ: замер — 30 веток из 33 «НЕ ИЗМЕРЕНО»
    # держал один `__file__`, то есть мера молчала о population из-за имени, которое
    # ИЗВЕСТНО.
    known = (_bound_without_expression(fn) | set(module_names)
             | set(dir(__import__("builtins")))
             | {"__file__", "__name__", "__doc__", "__package__", "__spec__", "__loader__"})
    rows: List[Dict[str, Any]] = []
    for verdict, msg, tests in _verdict_returns(fn):
        test_nodes: List[ast.AST] = []
        unresolved: List[str] = []
        for t in tests:
            nodes, unres = _expand(t, binds, known, depth)
            test_nodes.extend(nodes)
            unresolved.extend(unres)
        msg_nodes, msg_unres = _expand(msg, binds, known, depth)
        evidence = _reach_gated(test_nodes, binds, known, depth)
        causes = _cause_fields(msg_nodes)
        line = getattr(msg, "lineno", getattr(fn, "lineno", 0))
        row: Dict[str, Any] = {
            "file": rel, "probe": getattr(fn, "name", "?"), "line": line,
            "verdict": verdict, "reach_evidence": evidence,
            "cause_fields": causes,
            "unresolved_names": sorted(set(unresolved + msg_unres)),
        }
        if evidence is None:
            if row["unresolved_names"]:
                row["outcome"] = UNMEASURED
                row["reason"] = (f"решение ветки по доходимости НЕ ОПРОВЕРГНУТО: имена "
                                 f"{row['unresolved_names']} в условии не разрешены "
                                 f"локальной привязкой при пределе глубины {depth} — "
                                 f"«не входит в население» сказать нечем")
            else:
                row["outcome"] = NOT_REACH_GATED
                row["reason"] = "ни одно условие ветки не сравнивает поле доходимости с None/True/False"
        elif causes:
            row["outcome"] = CAUSE_FROM_THE_DOOR
            row["reason"] = (f"ветка выбрана по доходимости ({evidence}), и причина читает "
                             f"поля мерящей двери {causes}")
        else:
            row["outcome"] = CAUSE_NOT_READ
            row["reason"] = (f"ветка выбрана по доходимости ({evidence}), а напечатанная "
                             f"причина НЕ читает ни одного поля причины мерящей двери; "
                             f"НАЗЫВАЕТ ли дверь причину — вопрос ВТОРОЙ, этой мерой НЕ "
                             f"измеренный (у неё нет шага в рантайм), поэтому счёт есть "
                             f"ВЕРХНЯЯ граница предмета")
        rows.append(row)
    return rows


# ─────────────────────────────── вердикт ─────────────────────────────────────

def verdict(repo_root: str, surfaces: Iterable[str], *, probe_prefix: str = DEFAULT_PROBE_PREFIX,
            bind_depth: int = DEFAULT_BIND_DEPTH) -> Dict[str, Any]:
    """Ответ о классе целиком. Корни охвата — ВХОД и ПЕЧАТАЮТСЯ."""
    roots = [s for s in surfaces]
    rows: List[Dict[str, Any]] = []
    unmeasured_files: List[Dict[str, str]] = []
    files_read = 0
    probes_seen = 0
    for rel in roots:
        path = os.path.join(repo_root, rel)
        targets: List[str] = []
        if os.path.isdir(path):
            for dirpath, _dirnames, filenames in os.walk(path):
                for fname in sorted(filenames):
                    if fname.endswith(".py"):
                        targets.append(os.path.relpath(os.path.join(dirpath, fname), repo_root))
        elif os.path.isfile(path):
            targets.append(rel)
        else:
            unmeasured_files.append({"file": rel, "reason": "пути нет в дереве"})
            continue
        for tgt in sorted(targets):
            full = os.path.join(repo_root, tgt)
            try:
                src = open(full, encoding="utf-8").read()
            except Exception as exc:  # noqa: BLE001
                unmeasured_files.append({"file": tgt, "reason": f"не прочитан: {type(exc).__name__}: {exc}"})
                continue
            try:
                tree = ast.parse(src)
            except SyntaxError as exc:
                unmeasured_files.append({"file": tgt, "reason": f"не разобран: {exc}"})
                continue
            files_read += 1
            module_names = _module_level_names(tree)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                        and node.name.startswith(probe_prefix):
                    probes_seen += 1
                    rows.extend(classify_probe(node, tgt, bind_depth, module_names))

    counts = {o: sum(1 for r in rows if r["outcome"] == o) for o in OUTCOMES}
    findings = [r for r in rows if r["outcome"] == CAUSE_NOT_READ]
    controls = [r for r in rows if r["outcome"] == CAUSE_FROM_THE_DOOR]

    # Известные члены и контроль — ЗАМЕР, и прибор обязан их видеть. Потерял ⇒ отвечать
    # о населении не вправе: при такой форме его число есть ответ о поверхности,
    # которой он не видел.
    in_population = {(r["file"], r["probe"]) for r in rows
                     if r["outcome"] in (CAUSE_FROM_THE_DOOR, CAUSE_NOT_READ)}
    scoped = {rel for rel in roots}

    def _in_scope(fname: str) -> bool:
        return any(fname == rel or fname.startswith(rel.rstrip("/") + "/") for rel in scoped)

    calibration = [c for c in KNOWN_IN_POPULATION if _in_scope(c[0])]
    blind = [c for c in calibration if c not in in_population]

    doc: Dict[str, Any] = {
        "surfaces_declared": roots,
        "probe_prefix": probe_prefix,
        "bind_depth": bind_depth,
        "files_read": files_read,
        "probes_seen": probes_seen,
        "branches": len(rows),
        "counts": counts,
        "findings": findings,
        "controls": controls,
        "rows": rows,
        "files_unmeasured": unmeasured_files,
        "calibration_in_scope": [list(c) for c in calibration],
        "calibration_blind": [list(c) for c in blind],
    }

    if blind:
        doc["outcome"] = UNMEASURED
        doc["reason"] = (f"прибор ОСЛЕП на калибровочных пробах {[list(c) for c in blind]}: их "
                         f"ветки, решаемые доходимостью, не попали в население ни одним "
                         f"предметным исходом — при такой форме число есть ответ о "
                         f"поверхности, которой мера не видела")
    elif probes_seen == 0:
        # Корень БЕЗ проб — ТРЕТИЙ исход, а не ноль находок (урок ADR-1219: `landing`
        # без `*.py` и `landing` с 42 файлами давали ОДИН и тот же ноль).
        doc["outcome"] = UNMEASURED
        doc["reason"] = (f"у объявленных корней {roots} нет ни одной функции с префиксом "
                         f"{probe_prefix!r} (прочитано файлов {files_read}) — населения этой "
                         f"меры там НЕТ, и это НЕ ноль находок")
    elif unmeasured_files and not rows:
        doc["outcome"] = UNMEASURED
        doc["reason"] = f"ни один файл охвата не разобран: {unmeasured_files}"
    elif findings:
        doc["outcome"] = CAUSE_NOT_READ
        doc["reason"] = (f"веток, НЕ ЧИТАЮЩИХ причину у двери, {len(findings)} из {len(rows)} "
                         f"— это ВЕРХНЯЯ граница предмета: «называет ли дверь причину» "
                         f"AST-меркой не спрашивается")
    else:
        doc["outcome"] = CAUSE_FROM_THE_DOOR
        doc["reason"] = (f"ИЗМЕРЕННЫЙ ноль: все {counts[CAUSE_FROM_THE_DOOR]} ветк(и), "
                         f"решаемые доходимостью, читают причину у мерящей двери")
    return doc


def exit_code(doc: Dict[str, Any]) -> int:
    if doc.get("outcome") == UNMEASURED:
        return 2
    return 1 if doc.get("findings") else 0


# ─────────────────────────────── печать ──────────────────────────────────────

def render(doc: Dict[str, Any]) -> str:
    out: List[str] = []
    out.append("Класс «проба печатает ПРИЧИНУ, которой не мерила, при НАЗВАННОЙ причине "
               "у мерящей двери» (ADR-1221)")
    out.append(f"  охват ОБЪЯВЛЕН входом: {doc['surfaces_declared']} · префикс пробы "
               f"{doc['probe_prefix']!r} · предел глубины привязок {doc['bind_depth']}")
    out.append(f"  файлов прочитано {doc['files_read']} · проб {doc['probes_seen']} · "
               f"веток вердикта с причиной {doc['branches']}")
    c = doc["counts"]
    out.append(f"  ИСХОДЫ: причина У ДВЕРИ {c[CAUSE_FROM_THE_DOOR]} · НЕ ЧИТАЕТСЯ У ДВЕРИ "
               f"{c[CAUSE_NOT_READ]} (ВЕРХНЯЯ граница предмета) · решается не доходимостью "
               f"{c[NOT_REACH_GATED]} · НЕ ИЗМЕРЕНО {c[UNMEASURED]}")
    for r in doc["findings"]:
        out.append(f"  🚨 НАХОДКА {r['file']}:{r['line']} {r['probe']} [{r['verdict']}]")
        out.append(f"       {r['reason']}")
    for r in doc["controls"]:
        out.append(f"  ✅ КОНТРОЛЬ {r['file']}:{r['line']} {r['probe']} [{r['verdict']}] "
                   f"→ поля причины {r['cause_fields']}")
    for r in doc["rows"]:
        if r["outcome"] == UNMEASURED:
            out.append(f"  [НЕ ИЗМЕРЕНО] {r['file']}:{r['line']} {r['probe']}: {r['reason']}")
    for f in doc["files_unmeasured"]:
        out.append(f"  [НЕ ИЗМЕРЕНО] файл {f['file']}: {f['reason']}")
    out.append(f"  КАЛИБРОВКА (прибор обязан видеть их ветки в населении): проб "
               f"{len(doc['calibration_in_scope'])} · ОСЛЕП на {doc['calibration_blind']}")
    out.append(f"  ВЕРДИКТ: {doc['outcome']} — {doc['reason']}")
    out.append("  НЕ ДОКЛАДЫВАЕТ: НАЗЫВАЕТ ли дверь причину вообще (шага в рантайм у мерки "
               "нет ⇒ счёт «не читается» есть ВЕРХНЯЯ граница) · верна ли причина, взятая "
               "у двери · причину за границей функции (виден ОДИН уровень локальных "
               "привязок) · ветку, чей вердикт собран не литеральным именем · пустоту "
               "поверхностей ВНЕ объявленных корней")
    out.append("  ADVISORY: прибор только ЧИТАЕТ — ни проб, ни приборов, ни карточек, "
               "ни data/ им не правятся")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--repo-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    help="дерево, о котором отвечает прибор (ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface", action="append", default=None,
                    help="корень охвата (файл или каталог), можно несколько; "
                         f"умолчание {list(DEFAULT_SURFACES)}")
    ap.add_argument("--probe-prefix", default=DEFAULT_PROBE_PREFIX)
    ap.add_argument("--bind-depth", type=int, default=DEFAULT_BIND_DEPTH)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    surfaces = args.surface if args.surface else list(DEFAULT_SURFACES)
    doc = verdict(args.repo_root, surfaces, probe_prefix=args.probe_prefix,
                  bind_depth=args.bind_depth)
    doc["repo_root"] = args.repo_root
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    else:
        print(f"дерево: {args.repo_root}")
        print(render(doc))
    return exit_code(doc)


if __name__ == "__main__":
    sys.exit(main())
