#!/usr/bin/env python3
"""reach_door_evidence_census.py — население класса «мера спрашивает дверь доходимости и
ВЫБРАСЫВАЕТ улику».

Заказ G1120 приказа владельца «Portfolio CIO» оставил классу ДВА честных остатка, и оба
сказаны словами «НЕ ИЗМЕРЕНО, и нулём это не считается»:

* **п. 5** — «класс „мера выбрасывает своё же слагаемое“ за пределами рода „ноги хода“
  НЕ ИЗМЕРЕН»;
* **п. 6** — «население (а) на ИНЫХ поверхностях НЕ ИЗМЕРЕНО: ``owner_ui_census.py``
  меры локальности не имеет вовсе».

Прибор отвечает ровно на этот вопрос и ни на какой другой.

Предмет
=======
Ось читателя живёт за ЕДИНСТВЕННОЙ дверью ``daily_report_census.reach_evidence``: она
возвращает вердикт ВМЕСТЕ с уликой — ``token`` (какой рендер найден), ``sites`` (в каких
строках), ``locality`` (у СВОЕГО ярлыка или в ЧУЖОЙ строке), ``token_fit``, причину.
Рядом стои́т тонкая обёртка ``value_reaches``, которая зовёт ту же дверь и возвращает
``["reach"]`` — то есть **улику ВЫЧИСЛЯЕТ и выбрасывает**.

Разница не в стиле. Мера, взявшая обёртку, не может быть спрошена «чьё это число»
**ПО ПОСТРОЕНИЮ**: улики у неё нет ни в выдаче, ни в отчёте, и читателю нечего оспорить.
Класс ADR-1160 («вердикт верен, улика ЧУЖАЯ») на такой поверхности не кусает не потому,
что он там пуст, а потому, что его **нечем спросить**, и это РАЗНЫЕ утверждения (инв. #17).

Две оси, и складывать их нельзя
===============================
* **улика** (``evidence``): ``read`` — мера держит выдачу двери и читает хотя бы один
  ключ помимо ``reach`` · ``dropped`` — улика недостижима на месте зова (дверь теряет её
  по построению либо у выдачи взят только ``reach``) · ``unmeasured`` с НАЗВАННОЙ
  причиной;
* **ярлык** (``label``): ``passed`` — зов называет ярлык пункта, то есть локальность
  спросима · ``absent`` — ярлык не назван, и тогда дверь честно отвечает «отнести улику
  нечем» · ``unmeasured``.

Это РАЗНЫЕ вопросы: зов может держать улику и не назвать ярлык (локальность
``unmeasured``), а может назвать ярлык и выбросить улику (спросить нечем). Одно число на
два вопроса было бы подменой.

Двери спрашиваются У ПИСАТЕЛЯ, а не берутся списком
===================================================
«Какая дверь теряет улику» и «на каком месте у двери стои́т ярлык» — свойства ИСХОДНИКА
``daily_report_census``, а не знание автора переписи. Поэтому:

* форма двери (``lossy``/``lossless``) меряется её собственным ``return``: дверь теряет
  улику, если хоть один её возврат есть ВЗЯТИЕ КЛЮЧА у зова другой двери
  (``return reach_evidence(...)["reach"]``);
* позиция ярлыка берётся из подписи двери (у ``reach_evidence`` он четвёртый, у
  ``anchored_reach`` — второй, у ``evidence_sites`` — третий).

Перепиши писатель обёртку так, чтобы она отдавала всю выдачу, — и перепись сама скажет,
что класс опустел. Своей копии этих знаний здесь нет намеренно (``одно имя — один
объект``, ``.claude/rules/adapters.md``).

Чего прибор НЕ делает
=====================
Только ЧИТАЕТ исходники: ни одного модуля не ИСПОЛНЯЕТ (исполнить уезжающие байты, чтобы
узнать, что они про себя говорят, значит поверить им на слово), ничего не правит, вердиктов
доходимости не трогает, порог ``MIN_SIGNIFICANT_DIGITS`` не видит вовсе (инв. #16).
Карточку владельцу не заводит: форма меры — advisory-слой, работа агента.

Границы, названные вслух
========================
* Поверхность — ``spa_core/`` и ``scripts/`` БЕЗ тестов: тест, зовущий дверь, есть СЦЕНА,
  а не мера, и считать его членом класса значило бы врать в сторону находки.
* Виден ОДИН хоп: зов двери через общего помощника числится вне поверхности — та же
  граница, что у сторожа претензии ``injected-clock`` (``.claude/rules/deployment.md``
  § девятая дверь). **Население за её пределами НЕ ИЗМЕРЕНО и нулём не считается.**
* Внутренние зовы самих дверей исключены и ПЕРЕСЧИТАНЫ: они есть тело двери, а не мера.
* Класс «мера выбрасывает своё же слагаемое» ШИРЕ этой переписи — здесь судится ровно
  дверь доходимости. Иные двери НЕ ИЗМЕРЕНЫ.
* Получатель двери разрешается ПО ИМЕНИ ввоза, а не по привязке: модуль, ввезённый по
  пути (``importlib``) и связанный ДРУГИМ именем, перепись опознать не может — такой зов
  получает род ``unmeasured`` с названной причиной и входит в ВЕРХНИЙ край вилки, а не
  пропускается молча.

Коды возврата
=============
``0`` — находок нет · ``1`` — находки НАЗВАНЫ · ``2`` — НЕ ИЗМЕРЕНО либо ОТКАЗ (потерян
известный член: при такой форме число предмета было бы ответом о поверхности, которой
перепись не видела).
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

OK, FINDINGS, UNMEASURED_RC = 0, 1, 2

#: Модуль-писатель оси читателя. Единственный источник знаний о форме дверей.
DOOR_MODULE_REL = os.path.join("spa_core", "analytics", "daily_report_census.py")

#: Двери оси читателя. Перечень ОБЪЯВЛЕН, и каждое имя СВЕРЯЕТСЯ с модулем-писателем:
#: имени нет ⇒ ОТКАЗ, потому что перепись мерила бы не ту дверь, что отвечает владельцу.
DOOR_NAMES: Tuple[str, ...] = ("reach_evidence", "value_reaches", "anchored_reach",
                               "evidence_sites")

#: Каталоги поверхности. Тесты исключены НАЗВАННО (сцена мерой не является).
SOURCE_DIRS: Tuple[str, ...] = ("spa_core", "scripts")

#: Известные члены класса и ОЖИДАЕМЫЙ им род — контроль ВЕРДИКТА, а не только
#: поверхности. Первая редакция этой переписи прошла контроль поверхности и ОШИБЛАСЬ
#: родом: зов ``reach_evidence`` в ``measure_items`` стои́т ТЕЛОМ условного выражения, а
#: не его ПРОВЕРКОЙ, и выдача там привязана именем ``ev``, у которого читаются семь
#: ключей улики. Контроль поверхности этого не видит ПО ПОСТРОЕНИЮ (память:
#: «контроль ПОВЕРХНОСТИ не отвечает за ВЕРДИКТ»), поэтому ожидание названо ПОИМЁННО.
#: Разошёлся хоть один ⇒ перепись ОТКАЗЫВАЕТ: форма, ошибающаяся на известном члене,
#: класс не сужает, а ПОДМЕНЯЕТ (урок ADR-1074).
KNOWN_SITES: Tuple[Tuple[str, str, str, str], ...] = (
    # ПОЧИНЕНЫ циклом #1313 (заказ G1124 п. 1) ОДНИМ заходом — они в одном модуле и в
    # одной мере §36: `_reach` и `_brief_reach` спрашивают улику дверью `reach_evidence`
    # и ЧИТАЮТ её ключи ТАМ ЖЕ, где позвали (урок G1124 п. 4). Члены ПЕРЕВЕДЕНЫ с
    # НАЗВАННЫМ родом `read`, а НЕ удалены (G1122 п. 3): удали строку — и регрессия
    # обратно в `dropped` прошла бы молча (инв. #16, перечень только УТОЧНЯЕТСЯ), а
    # возврат к `value_reaches` теряет известный член и прибор ОТКАЖЕТ кодом 2.
    # Вердикт доходимости правкой не сдвинут ни на байт, контроль —
    # `test_owner_ui_evidence_does_not_move_the_verdict`.
    (os.path.join("spa_core", "analytics", "owner_ui_census.py"),
     "reach_evidence", "_reach", "read"),
    (os.path.join("spa_core", "analytics", "owner_ui_census.py"),
     "reach_evidence", "_brief_reach", "read"),
    # ПОЧИНЕН циклом #1311 (заказ G1122 п. 1): мера §34 «существующие части» спрашивает
    # улику дверью `reach_evidence` и ЧИТАЕТ её ключи. Член ПЕРЕВЕДЁН с НАЗВАННЫМ родом
    # `read`, а НЕ удалён (G1122 п. 3): удали строку — и регрессия обратно в `dropped`
    # прошла бы молча (инв. #16, перечень только УТОЧНЯЕТСЯ). Вердикт доходимости
    # правкой не сдвинут ни на байт, контроль —
    # `test_preserved_evidence_does_not_move_the_verdict`.
    (os.path.join("spa_core", "analytics", "daily_report_census.py"),
     "reach_evidence", "measure_preserved", "read"),
    # ПОЧИНЕН циклом #1312 (заказ G1123 п. 1): мера §33 KPI спрашивает улику дверью
    # `reach_evidence` и ЧИТАЕТ её ключи через дверь переноса `_word_reach_evidence`.
    # Член ПЕРЕВЕДЁН с НАЗВАННЫМ родом `read`, а НЕ удалён (G1122 п. 3): удали строку —
    # и регрессия обратно в `dropped` прошла бы молча (инв. #16, перечень только
    # УТОЧНЯЕТСЯ). Вердикт доходимости правкой не сдвинут ни на байт, контроль —
    # `test_word_evidence_does_not_move_the_verdict`.
    (os.path.join("spa_core", "analytics", "portfolio_kpi_census.py"),
     "reach_evidence", "carrier_word_reaches_owner", "read"),
    # ПОЧИНЕН циклом #1310 (заказ G1121 п. 3): мера §35 спрашивает улику дверью
    # `reach_evidence` и ЧИТАЕТ её ключи. Член не УДАЛЁН из перечня, а ПЕРЕВЕДЁН с
    # НАЗВАННЫМ ожидаемым родом `read` — удали строку, и регрессия обратно в `dropped`
    # прошла бы молча (инв. #16: ослаблять проверку запрещено, перечень только
    # УТОЧНЯЕТСЯ). Вердикт доходимости правкой не сдвинут ни на байт, контроль —
    # `test_value_evidence_does_not_move_the_verdict`.
    (os.path.join("spa_core", "analytics", "paper_apy_census.py"),
     "reach_evidence", "measure_surfaces", "read"),
    (os.path.join("spa_core", "analytics", "daily_report_census.py"),
     "reach_evidence", "measure_items", "read"),
)

EVIDENCE_READ, EVIDENCE_DROPPED, EVIDENCE_UNMEASURED = "read", "dropped", "unmeasured"
EVIDENCE_SCENE = "scene"            # зов внутри ЗАРЕГИСТРИРОВАННОЙ пробы приёмки
LABEL_PASSED, LABEL_ABSENT, LABEL_UNMEASURED = "passed", "absent", "unmeasured"


# ───────────────────────────── форма дверей — у ПИСАТЕЛЯ ──────────────────────

def _call_name(node: ast.AST) -> Optional[str]:
    """Имя зываемого: ``f(...)`` → ``f`` · ``m.f(...)`` → ``f`` · иначе ``None``."""
    if not isinstance(node, ast.Call):
        return None
    fn = node.func
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return None


def door_shapes(source: str) -> Dict[str, Dict[str, Any]]:
    """Форма КАЖДОЙ двери по её собственному исходнику.

    ``lossy`` — дверь теряет улику: хоть один её ``return`` есть ВЗЯТИЕ КЛЮЧА у зова
    другой двери (``return reach_evidence(...)["reach"]``). ``label_pos`` — номер
    позиционного места ярлыка в подписи (``None`` — ярлыка у двери нет).

    Спрашивать это списком из головы было бы тем же дефектом, против которого прибор
    написан: перепиши писатель обёртку — и список соврал бы молча.
    """
    tree = ast.parse(source)
    out: Dict[str, Dict[str, Any]] = {}
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name not in DOOR_NAMES:
            continue
        args = [a.arg for a in node.args.args]
        lossy_keys: List[str] = []
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Return) or sub.value is None:
                continue
            val = sub.value
            if (isinstance(val, ast.Subscript) and isinstance(val.value, ast.Call)
                    and _call_name(val.value) in DOOR_NAMES):
                key = val.slice
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    lossy_keys.append(key.value)
                else:
                    lossy_keys.append("<не константа>")
        out[node.name] = {
            "lossy": bool(lossy_keys),
            "lossy_keys": sorted(set(lossy_keys)),
            "label_pos": args.index("label") if "label" in args else None,
            "args": args,
        }
    return out


# ───────────────────────────── поверхность: один файл ─────────────────────────

def _door_aliases(tree: ast.Module) -> Tuple[set, set]:
    """Чем в ЭТОМ файле зовут модуль-писателя и какие двери ввезены ПО ИМЕНИ."""
    mod_aliases, direct = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if (node.module or "").endswith("analytics") or (node.module or "").endswith(
                    "daily_report_census"):
                for a in node.names:
                    if a.name == "daily_report_census":
                        mod_aliases.add(a.asname or a.name)
                    elif a.name in DOOR_NAMES:
                        direct.add(a.asname or a.name)
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.endswith("daily_report_census"):
                    mod_aliases.add(a.asname or a.name.split(".")[-1])
    return mod_aliases, direct


def _provenance_aliases(tree: ast.Module) -> set:
    """Имена, чьё ЗНАЧЕНИЕ происходит от модуля-писателя, — до неподвижной точки.

    Ввоз по пути (``spec_from_file_location(..., <…>/daily_report_census.py)``) связывает
    модуль ИМЕНЕМ, которого в ``import``-ах файла нет вовсе, и зов ``mod.value_reaches(…)``
    остался бы неопознанным. Дорога значения прослеживается так же, как у сторожа
    претензии ``injected-clock``: якорь — литерал, называющий модуль-писателя; дальше
    помечается всякое имя, чьё присваивание упоминает уже помеченное.

    Контейнер привязкой НЕ считать нельзя и здесь: ввоз идёт через словарь путей
    (``paths[…] = root / … / "daily_report_census.py"``), поэтому база подписи помеченного
    ``Subscript``-присваивания тоже помечается. Ошибка такой пометки идёт в сторону
    находки и безвредна: имена дверей объявляет ровно один модуль.
    """
    stem = os.path.splitext(os.path.basename(DOOR_MODULE_REL))[0]
    marked: set = set()
    for _ in range(8):                       # неподвижная точка: глубина ввоза мала
        grew = False
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            if node.value is None:
                continue
            try:
                rhs = ast.unparse(node.value)
            except Exception:                # noqa: BLE001
                continue
            if stem not in rhs and not any(m in rhs for m in marked):
                continue
            targets = ([node.target] if isinstance(node, ast.AnnAssign)
                       else list(node.targets))
            for t in targets:
                for sub in ast.walk(t):
                    name = (sub.id if isinstance(sub, ast.Name)
                            else (sub.value.id if isinstance(sub, ast.Subscript)
                                  and isinstance(sub.value, ast.Name) else None))
                    if name and name not in marked:
                        marked.add(name)
                        grew = True
        if not grew:
            break
    return marked


def registered_probes(tree: ast.Module) -> set:
    """Имена функций, которые реестр проб приёмки ОБЪЯВЛЯЕТ пробами.

    Зов двери внутри зарегистрированной пробы есть СЦЕНА, а не мера: проба нарочно
    дёргает тонкую обёртку, чтобы доказать, что она тонкая. Считать её членом класса
    значило бы врать в сторону находки (ровно так эта перепись и ошиблась в первой
    редакции, объявив поверхность 25 при предмете 6).

    Перечень берётся ИЗ РЕЕСТРА (словарь ``PROBES``), а не из формы имени: правило
    «имя начинается с ``_probe_``» было бы слабой дверью — она зеленела бы от
    переименования (память: «литерал пути в батарее = слабая дверь прибора»).
    """
    out: set = set()
    for node in ast.walk(tree):
        # Реестр объявлен АННОТИРОВАННЫМ присваиванием (`PROBES: dict[...] = {...}`), и
        # первая редакция читателя смотрела только `Assign` — отвечала «сцен 0» при
        # десяти сценах, то есть врала в сторону НАХОДКИ. Обе формы читаются.
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        else:
            continue
        if "PROBES" not in names or not isinstance(node.value, ast.Dict):
            continue
        for val in node.value.values:
            if isinstance(val, ast.Name):
                out.add(val.id)
            elif isinstance(val, ast.Attribute):
                out.add(val.attr)
    return out


def _parents(tree: ast.Module) -> Dict[int, ast.AST]:
    out: Dict[int, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            out[id(child)] = parent
    return out


def _enclosing_def(node: ast.AST, parents: Dict[int, ast.AST]) -> Optional[ast.AST]:
    cur = parents.get(id(node))
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return cur
        cur = parents.get(id(cur))
    return None


def _reads_evidence(scope: Optional[ast.AST], name: str) -> List[str]:
    """Какие ключи ПОМИМО ``reach`` читают у привязанного имени в его области.

    Единица чтения — ``name["k"]`` и ``name.get("k")``. Чтение целиком (передали дальше,
    напечатали) ключом не является: о нём перепись говорит отдельной причиной.
    """
    if scope is None:
        return []
    keys: List[str] = []
    for sub in ast.walk(scope):
        if (isinstance(sub, ast.Subscript) and isinstance(sub.value, ast.Name)
                and sub.value.id == name and isinstance(sub.slice, ast.Constant)
                and isinstance(sub.slice.value, str)):
            keys.append(sub.slice.value)
        elif (isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
              and sub.func.attr == "get" and isinstance(sub.func.value, ast.Name)
              and sub.func.value.id == name and sub.args
              and isinstance(sub.args[0], ast.Constant)
              and isinstance(sub.args[0].value, str)):
            keys.append(sub.args[0].value)
    return sorted({k for k in keys if k != "reach"})


def _label_axis(call: ast.Call, shape: Dict[str, Any]) -> Tuple[str, str]:
    pos = shape.get("label_pos")
    if pos is None:
        return (LABEL_UNMEASURED,
                "у подписи двери места `label` нет — локальность она не обещает вовсе")
    if any(kw.arg == "label" for kw in call.keywords):
        return LABEL_PASSED, "ярлык назван именованным аргументом `label=`"
    if len(call.args) > pos:
        return LABEL_PASSED, f"ярлык назван {pos + 1}-м позиционным аргументом"
    if any(kw.arg is None for kw in call.keywords):
        return (LABEL_UNMEASURED,
                "аргументы раскрыты из словаря (`**`) — назван ли ярлык, статикой не видно")
    return (LABEL_ABSENT,
            "ярлык не назван — дверь ответит «отнести улику к своему пункту нечем»")


#: Куда уходит значение зова: истинностная позиция (улика выброшена) против
#: позиции ЗНАЧЕНИЯ (улика ещё может быть прочитана выше). Различие несущее: первая
#: редакция переписи объявила выброшенной выдачу, стоявшую ТЕЛОМ условного выражения.
TRUTHINESS, VALUE, CONSUMER = "truthiness", "value", "consumer"


def _step_up(node: ast.AST, parent: Optional[ast.AST]) -> Tuple[str, Optional[str]]:
    """Один шаг наверх от ``node`` к ``parent``: истинностная позиция · проброс
    значения · потребитель (выше идти не надо).

    ``and``: значение пробрасывает ТОЛЬКО последний операнд, остальные спрашиваются на
    истинность. ``or``: пробрасывает любой — значение всего выражения есть значение
    первого истинного. Путать это нельзя, иначе перепись объявит выброшенным то, что
    читается, и наоборот.
    """
    if parent is None:
        return CONSUMER, "зов стои́т вне выражения — проследить статикой нечем"
    if isinstance(parent, ast.IfExp):
        if node is parent.test:
            return TRUTHINESS, "ПРОВЕРКОЙ условного выражения"
        return VALUE, None
    if isinstance(parent, ast.BoolOp):
        op = "and" if isinstance(parent.op, ast.And) else "or"
        if op == "or" or node is parent.values[-1]:
            return VALUE, None
        return TRUTHINESS, "операндом `and` в коротком замыкании"
    if isinstance(parent, (ast.If, ast.While)) and node is parent.test:
        return TRUTHINESS, f"ПРОВЕРКОЙ `{type(parent).__name__.lower()}`"
    if isinstance(parent, ast.Assert) and node is parent.test:
        return TRUTHINESS, "ПРОВЕРКОЙ `assert`"
    if isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.Not):
        return TRUTHINESS, "под `not`"
    if isinstance(parent, ast.Compare):
        return TRUTHINESS, "сравнением выдачи целиком"
    if isinstance(parent, ast.comprehension):
        return TRUTHINESS, "условием включения в перечисление"
    if isinstance(parent, ast.Attribute):
        return VALUE, None          # `<выдача>.get("k")`: получатель ключа — ВЫШЕ
    return CONSUMER, None


def _evidence_axis(call: ast.Call, door: str, shape: Dict[str, Any],
                   parents: Dict[int, ast.AST], scope: Optional[ast.AST]
                   ) -> Tuple[str, str, List[str]]:
    """Достижима ли УЛИКА на месте зова. Три исхода, и третий назван причиной."""
    if shape.get("lossy"):
        keys = ", ".join(repr(k) for k in (shape.get("lossy_keys") or [])) or "?"
        return (EVIDENCE_DROPPED,
                f"дверь `{door}` теряет улику ПО ПОСТРОЕНИЮ: возвращает только [{keys}] "
                f"выдачи другой двери", [])

    # Подъём к НАСТОЯЩЕМУ потребителю: тело условного выражения и последний операнд
    # `and` пробрасывают значение наверх, а проверка — нет.
    node: ast.AST = call
    hops = 0
    while True:
        parent = parents.get(id(node))
        kind, why = _step_up(node, parent)
        if kind == TRUTHINESS:
            return (EVIDENCE_DROPPED,
                    f"выдача двери спрошена ТОЛЬКО на истинность ({why}) — улика вычислена "
                    f"в коротком замыкании и неспросима по построению", [])
        if kind == CONSUMER:
            if parent is None:
                return EVIDENCE_UNMEASURED, why or "потребителя не видно", []
            break
        node, hops = parent, hops + 1       # проброс значения: идём выше
        if hops > 8:
            return (EVIDENCE_UNMEASURED,
                    "значение пробрасывается глубже восьми уровней — проследить чтение "
                    "улики статикой нечем", [])

    if isinstance(parent, ast.Subscript) and isinstance(parent.slice, ast.Constant):
        key = parent.slice.value
        if key == "reach":
            return (EVIDENCE_DROPPED,
                    "у выдачи двери на месте взят только ['reach'] — улика вычислена и "
                    "выброшена", [])
        return EVIDENCE_READ, f"у выдачи двери на месте взят ключ улики [{key!r}]", [str(key)]
    if (isinstance(parent, ast.Call) and isinstance(parent.func, ast.Attribute)
            and parent.func is node and parent.func.attr != "get"):
        return (EVIDENCE_UNMEASURED,
                f"у выдачи двери вызван метод `.{parent.func.attr}` — какие ключи улики "
                f"он читает, статикой не видно", [])
    if (isinstance(parent, ast.Call) and isinstance(parent.func, ast.Attribute)
            and parent.func.attr == "get" and parent.args
            and isinstance(parent.args[0], ast.Constant)):
        key = parent.args[0].value
        if key == "reach":
            return (EVIDENCE_DROPPED,
                    "у выдачи двери на месте взят только .get('reach') — улика вычислена и "
                    "выброшена", [])
        return EVIDENCE_READ, f"у выдачи двери на месте взят ключ улики .get({key!r})", [str(key)]
    if isinstance(parent, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
        targets = ([parent.target] if isinstance(parent, (ast.AnnAssign, ast.NamedExpr))
                   else list(parent.targets))
        names = [t.id for t in targets if isinstance(t, ast.Name)]
        if not names:
            return (EVIDENCE_UNMEASURED,
                    "выдача двери привязана не простым именем — проследить чтение улики "
                    "статикой нечем", [])
        read = sorted({k for n in names for k in _reads_evidence(scope, n)})
        if read:
            return (EVIDENCE_READ,
                    f"выдача привязана как `{names[0]}`, и у неё читаются ключи улики: "
                    f"{', '.join(read)}", read)
        return (EVIDENCE_DROPPED,
                f"выдача привязана как `{names[0]}`, но ни один ключ помимо `reach` у неё "
                f"не читается — улика вычислена и выброшена", [])
    if isinstance(parent, ast.Expr):
        return (EVIDENCE_DROPPED,
                "выдача двери выброшена отдельным выражением-инструкцией", [])
    return (EVIDENCE_UNMEASURED,
            f"выдача двери уходит в `{type(parent).__name__}` без привязки именем — "
            f"проследить чтение улики статикой нечем (видно ОДИН хоп)", [])


def sites_in_source(rel: str, source: str, shapes: Dict[str, Dict[str, Any]]
                    ) -> Tuple[List[Dict[str, Any]], int]:
    """Зовы дверей в ОДНОМ файле. Второе значение — исключённые ВНУТРЕННИЕ зовы двери."""
    tree = ast.parse(source)
    mod_aliases, direct = _door_aliases(tree)
    mod_aliases |= _provenance_aliases(tree)
    probes = registered_probes(tree)
    in_door_module = rel.replace("\\", "/").endswith(DOOR_MODULE_REL.replace("\\", "/"))
    parents = _parents(tree)
    rows: List[Dict[str, Any]] = []
    internal = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        door: Optional[str] = None
        unresolved: Optional[str] = None
        if isinstance(fn, ast.Attribute) and fn.attr in DOOR_NAMES:
            if isinstance(fn.value, ast.Name) and fn.value.id in mod_aliases:
                door = fn.attr
            else:
                # Имя двери ЕСТЬ, а получатель не разрешается статикой (ввоз по пути под
                # своим именем, атрибут атрибута, выражение). Молча пропустить значило бы
                # спрятать «не измерено» внутри «чисто» (инв. #17).
                unresolved = fn.attr
        elif isinstance(fn, ast.Name) and fn.id in DOOR_NAMES:
            if in_door_module or fn.id in direct:
                door = fn.id
            else:
                unresolved = fn.id
        if unresolved is not None:
            scope = _enclosing_def(node, parents)
            rows.append({"file": rel, "line": node.lineno, "door": unresolved,
                         "scope": getattr(scope, "name", None),
                         "evidence": EVIDENCE_UNMEASURED,
                         "evidence_reason": (f"имя двери `{unresolved}` есть, а получатель "
                                             f"статикой не разрешается — чья это дверь, "
                                             f"перепись не знает"),
                         "evidence_keys": [],
                         "label": LABEL_UNMEASURED,
                         "label_reason": "дверь не опознана — место ярлыка неизвестно"})
            continue
        if door is None or door not in shapes:
            continue
        scope = _enclosing_def(node, parents)
        if in_door_module and isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and scope.name in DOOR_NAMES:
            internal += 1                   # тело двери, а не мера, её спросившая
            continue
        # Область чтения привязанного имени — функция, а у зова НА УРОВНЕ МОДУЛЯ ею
        # является сам модуль. Подставь здесь `None` — и чтение улики на уровне модуля
        # стало бы неотличимо от её выбрасывания.
        ev, ev_why, keys = _evidence_axis(node, door, shapes[door], parents,
                                          scope if scope is not None else tree)
        lab, lab_why = _label_axis(node, shapes[door])
        if getattr(scope, "name", None) in probes:
            ev, ev_why = EVIDENCE_SCENE, (
                f"зов внутри пробы `{scope.name}`, ОБЪЯВЛЕННОЙ реестром `PROBES` этого "
                f"модуля: это СЦЕНА контроля двери, а не мера, отвечающая читателю "
                f"(прежний род был бы {ev!r})")
        rows.append({"file": rel, "line": node.lineno, "door": door,
                     "scope": getattr(scope, "name", None),
                     "evidence": ev, "evidence_reason": ev_why, "evidence_keys": keys,
                     "label": lab, "label_reason": lab_why})
    return rows, internal


# ───────────────────────────── перепись ───────────────────────────────────────

def _is_test(rel: str) -> bool:
    parts = rel.replace("\\", "/").split("/")
    return "tests" in parts or parts[-1].startswith("test_")


def measure(repo_root: str) -> Dict[str, Any]:
    door_path = os.path.join(repo_root, DOOR_MODULE_REL)
    if not os.path.isfile(door_path):
        return {"measured": False,
                "reason": f"модуля-писателя оси читателя нет в названном дереве: {door_path}"}
    try:
        with open(door_path, "r", encoding="utf-8") as fh:
            door_src = fh.read()
        shapes = door_shapes(door_src)
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        return {"measured": False,
                "reason": f"модуль-писатель не разобран: {type(exc).__name__}: {exc}"}
    missing = [d for d in DOOR_NAMES if d not in shapes]
    if missing:
        return {"measured": False,
                "reason": (f"у модуля-писателя нет объявленных дверей {missing} — перепись "
                           f"мерила бы не ту дверь, что отвечает владельцу (ОТКАЗ)")}

    rows: List[Dict[str, Any]] = []
    unparsed: List[Dict[str, str]] = []
    internal = 0
    scanned = 0
    for d in SOURCE_DIRS:
        base = os.path.join(repo_root, d)
        if not os.path.isdir(base):
            unparsed.append({"file": d, "reason": "каталога поверхности нет в дереве"})
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [x for x in dirnames if x not in ("__pycache__", "tests")]
            for fn in sorted(filenames):
                if not fn.endswith(".py"):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, repo_root)
                if _is_test(rel) or os.path.basename(rel) == os.path.basename(__file__):
                    continue
                scanned += 1
                try:
                    with open(full, "r", encoding="utf-8") as fh:
                        src = fh.read()
                    got, inner = sites_in_source(rel, src, shapes)
                except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
                    unparsed.append({"file": rel,
                                     "reason": f"{type(exc).__name__}: {exc}"})
                    continue
                rows.extend(got)
                internal += inner

    # Контроль ДВУХ родов: известный член обязан быть ВНУТРИ поверхности И получить
    # ОЖИДАЕМЫЙ род. Первое без второго зелено по построению (память: «контроль
    # ПОВЕРХНОСТИ не отвечает за ВЕРДИКТ»).
    index = {(r["file"].replace("\\", "/"), r["door"], r["scope"]): r for r in rows}
    lost, wrong = [], []
    for f, d, scope, expect in KNOWN_SITES:
        got = index.get((f.replace("\\", "/"), d, scope))
        if got is None:
            lost.append(f"{f}:{d} в `{scope}`")
        elif got["evidence"] != expect:
            wrong.append(f"{f}:{got['line']} `{d}` в `{scope}` — ожидался род {expect!r}, "
                         f"перепись дала {got['evidence']!r} ({got['evidence_reason']})")
    if lost:
        return {"measured": False,
                "reason": (f"ОТКАЗ: поверхность потеряла известные члены {lost} — при такой "
                           f"форме число предмета было бы ответом о поверхности, которой "
                           f"перепись не видела (урок ADR-1074)")}
    if wrong:
        return {"measured": False,
                "reason": ("ОТКАЗ: род известного члена не воспроизведён — " +
                           "; ".join(wrong))}

    dropped = [r for r in rows if r["evidence"] == EVIDENCE_DROPPED]
    read = [r for r in rows if r["evidence"] == EVIDENCE_READ]
    unm = [r for r in rows if r["evidence"] == EVIDENCE_UNMEASURED]
    scenes = [r for r in rows if r["evidence"] == EVIDENCE_SCENE]
    labelled = [r for r in rows if r["label"] == LABEL_PASSED]
    unlabelled = [r for r in rows if r["label"] == LABEL_ABSENT]
    lab_unm = [r for r in rows if r["label"] == LABEL_UNMEASURED]
    return {"measured": True, "repo_root": repo_root, "files_scanned": scanned,
            "surface": len(rows), "rows": rows,
            "door_shapes": shapes, "internal_calls_excluded": internal,
            "evidence_read": len(read), "evidence_dropped": len(dropped),
            "evidence_unmeasured": len(unm), "evidence_scene": len(scenes),
            "label_passed": len(labelled), "label_absent": len(unlabelled),
            "label_unmeasured": len(lab_unm),
            "lower_bound": len(dropped), "upper_bound": len(dropped) + len(unm),
            "unparsed": unparsed,
            "known_sites_inside": [f"{f}:{d}@{s}={e}" for f, d, s, e in KNOWN_SITES]}


def _print(doc: Dict[str, Any]) -> None:
    if not doc.get("measured"):
        print(f"НЕ ИЗМЕРЕНО: {doc.get('reason')}")
        return
    print(f"Класс «мера спрашивает дверь доходимости и ВЫБРАСЫВАЕТ улику» "
          f"(дерево {doc['repo_root']}):")
    lossy = [n for n, s in doc["door_shapes"].items() if s["lossy"]]
    print(f"  двери спрошены У ПИСАТЕЛЯ ({DOOR_MODULE_REL}): всего "
          f"{len(doc['door_shapes'])}, теряют улику по построению: "
          f"{', '.join(sorted(lossy)) or '—'}")
    for name in sorted(doc["door_shapes"]):
        s = doc["door_shapes"][name]
        pos = "нет" if s["label_pos"] is None else f"{s['label_pos'] + 1}-й аргумент"
        print(f"    `{name}`: улика {'ТЕРЯЕТСЯ' if s['lossy'] else 'сохраняется'} · "
              f"место ярлыка — {pos}")
    print(f"  поверхность — зовов двери в {doc['files_scanned']} файл(ах) "
          f"{', '.join(SOURCE_DIRS)} БЕЗ тестов: {doc['surface']} "
          f"(внутренних зовов самих дверей исключено {doc['internal_calls_excluded']})")
    print(f"  ось УЛИКИ: читается {doc['evidence_read']} · ВЫБРОШЕНА "
          f"{doc['evidence_dropped']} · СЦЕНА пробы {doc['evidence_scene']} · "
          f"НЕ ИЗМЕРЕНО {doc['evidence_unmeasured']}")
    print(f"  население класса — ВИЛКА {doc['lower_bound']} … {doc['upper_bound']} "
          f"(НЕ ИЗМЕРЕНО нулём не считается, инв. #17)")
    print(f"  ОТДЕЛЬНАЯ ось — ЯРЛЫК (локальность спросима вообще): назван "
          f"{doc['label_passed']} · НЕ назван {doc['label_absent']} · НЕ ИЗМЕРЕНО "
          f"{doc['label_unmeasured']}. Складывать с осью улики нельзя: держать улику и не "
          f"назвать ярлык — не то же, что назвать ярлык и выбросить улику")
    for r in doc["rows"]:
        mark = {EVIDENCE_DROPPED: "🚨 ВЫБРОШЕНА",
                EVIDENCE_READ: "✅ читается  ",
                EVIDENCE_SCENE: "🎬 сцена    "}.get(r["evidence"], "⬜ НЕ ИЗМЕР ")
        print(f"    {mark} {r['file']}:{r['line']} `{r['door']}` в "
              f"`{r['scope'] or '<модуль>'}` · ярлык {r['label']}: {r['evidence_reason']}")
    if doc["unparsed"]:
        print(f"  НЕ РАЗОБРАНО файлов: {len(doc['unparsed'])} — это ЧИСЛО, а не ноль:")
        for u in doc["unparsed"][:10]:
            print(f"    ⬜ {u['file']}: {u['reason']}")
    print(f"  контроль: известные члены ВНУТРИ поверхности — "
          f"{len(doc['known_sites_inside'])} из {len(doc['known_sites_inside'])} "
          f"({', '.join(doc['known_sites_inside'])})")
    print("— прибор только ЧИТАЕТ исходники: ни один модуль не исполняется, вердикты "
          "доходимости и порог значащих цифр не тронуты (инв. #16) —")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево, о котором спрашиваем (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--surface", action="store_true",
                    help="печатать только поверхность, без вердикта о классе")
    args = ap.parse_args(argv)

    default_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root = args.repo_root or default_root
    if args.repo_root is None:
        print(f"[дерево НЕ НАЗВАНО — взято умолчание: {root}]", file=sys.stderr)
    if not os.path.isdir(root):
        print(f"НЕ ИЗМЕРЕНО: названного дерева нет: {root}", file=sys.stderr)
        return UNMEASURED_RC

    doc = measure(root)
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    elif args.surface:
        for r in doc.get("rows", []):
            print(f"{r['file']}:{r['line']}\t{r['door']}\t{r['evidence']}\t{r['label']}")
    else:
        _print(doc)
    if not doc.get("measured"):
        return UNMEASURED_RC
    if doc["evidence_dropped"] or doc["evidence_unmeasured"] or doc["unparsed"]:
        return FINDINGS
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
