#!/usr/bin/env python3
"""Сверка, живущая ЗА ОДИН ХОП, мерке ролей НЕ ВИДНА — и перечень молча уходит с поверхности.

ПРЕДМЕТ
───────────────────────────────────────────────────────────────────────────────
`scripts/known_member_list_census.py` судит роль закрытого перечня по
НАПРАВЛЕНИЮ сверки (`classify_role` → `comparison_sites`), и это верная мерка:
она отделяет положительный контроль (`NAME - computed`) от белого списка
(`computed - NAME`). Но спрашивает она сверку, стоящую РЯДОМ С ИМЕНЕМ — в том
же дереве, тем же именем. Сверка, уехавшая за ОДИН ХОП (перечень связан с
локальным псевдонимом либо передан аргументом в функцию того же модуля, и
сверяется уже ПСЕВДОНИМ или ПАРАМЕТР), для неё не существует, и перечень
получала роль `no_comparison` — то есть ПОКИДАЛА поверхность класса,
который тот же прибор и мерит. С ADR-1289 мерка за этот хоп ХОДИТ (раздел
ниже); прибор остался мерой ФОРМЫ.

**Член класса ИЗМЕРЕН, а не предположен.** 16.12 (ADR-1287) три читателя
одного вопроса были сведены в единственную дверь `surface_sentencing`, и
сверки `keys - set(ADJUDICATED)` / `set(ADJUDICATED) - keys` переехали в её
тело, где второй операнд стал параметром:

    sentences = ADJUDICATED if adjudicated is None else adjudicated
    ...
    sorted(keys - set(sentences))        # роль: positive_control

Роль `ADJUDICATED` в тот же миг сменилась `positive_control` → `no_comparison`,
и ADR-1287 назвал это ЦЕНОЙ единственной двери вслух. **Население такой формы
за пределами этого одного имени осталось НЕ ИЗМЕРЕННЫМ, и нулём это не
считается** (инв. #17) — заказ G1243 п. 4. Этот прибор его мерит.

ЧТО ИЗМЕНИЛ ADR-1289: МЕРКА ЗА ЭТОТ ХОП ТЕПЕРЬ ХОДИТ
───────────────────────────────────────────────────────────────────────────────
Первая редакция этого прибора мерку ролей НЕ чинила ни байтом — и это было
верно: «учить сторожа разрешено только ПОСЛЕ замера класса»
(`.claude/rules/deployment.md` § девятая дверь, п. 3). Замер есть (предмет 23
поимённо, вилка 23 … 535), и ADR-1289 мерку научил: `classify_role` соседа
спрашивает ЕДИНСТВЕННУЮ дверь `restore_role` НИЖЕ, то есть роль, уехавшая за
один хоп, больше не теряется. Цена названа замером: `no_comparison` 3098 → 3075,
`positive_control` 167 → 173, `allowlist` 895 → 912 (вершина 9ef45e38f).

**Предмет прибора от этого НЕ схлопнулся, и это устроено нарочно.** Прямую роль
перепись спрашивает `classify_role_direct` — дверью БЕЗ хопа; спроси она
`classify_role`, её число стало бы ответом о собственной починке, а не о классе
(дословный урок ADR-1074/#1218: мера, отвечающая на свой вопрос). Поэтому
`role_direct` / `role_one_hop` по-прежнему делят ФОРМУ — ГДЕ живёт сверка, — а
не «видит ли её мерка».

ЧЕГО ЭТОТ ПРИБОР НЕ ДЕЛАЕТ
───────────────────────────────────────────────────────────────────────────────
Он не судит ШИРИНУ совпадения и не чинит ВТОРОЙ хоп: его население
по-прежнему НЕ ИЗМЕРЕНО, и нулём это не считается.

ДВЕРЬ ОДНА, И ОНА ВВЕЗЕНА, А НЕ ПОВТОРЕНА
───────────────────────────────────────────────────────────────────────────────
Разбор сверок берётся ЕДИНСТВЕННОЙ дверью `comparison_sites` соседа, ввезённой
из дерева ЗАПУЩЕННОГО файла (ADR-796). Своя копия обхода означала бы, что
перепись называет предметом те сверки, которых мерка ролей не считает сверками
вовсе, — то есть отвечала бы на СВОЙ вопрос, а не на нужный. Нет двери ⇒
**НЕ ИЗМЕРЕНО** с названной причиной, а не ноль.

ХОП — ОДИН, И ЭТО НАЗВАННАЯ ГРАНИЦА
───────────────────────────────────────────────────────────────────────────────
Разбираются ровно две формы, обе внутри ОДНОГО модуля:

  `alias`     перечень связан с локальным именем (`x = NAME`, `x = NAME if … else y`,
              `x = y if … else NAME`), и сверяется это локальное имя. Область —
              ОБЪЕМЛЮЩАЯ ФУНКЦИЯ присваивания, а не весь модуль: `sentences`
              встречается и у соседей, и считать их сверки было бы подменой.
  `argument`  перечень передан аргументом в функцию, ОПРЕДЕЛЁННУЮ в этом же
              модуле, и сверяется соответствующий ПАРАМЕТР. Область — тело
              вызванной функции.

Второй хоп (псевдоним псевдонима, помощник за помощником, зов в чужом модуле)
НЕ разбирается, и его население НЕ ИЗМЕРЕНО — это граница ОХВАТА, а не замер
её пустоты. Та же граница названа у соседних приборов (ADR-1074 поправка,
ADR-1286) и у сторожа претензии `injected-clock`.

ИСХОДЫ РАЗЛИЧИМЫ (инв. #17)
───────────────────────────────────────────────────────────────────────────────
  `role_direct`    мерка ролей УЖЕ видит сверку ⇒ вне предмета;
  `role_one_hop`   прямой сверки нет, а за ОДИН хоп она НАХОДИТСЯ ⇒ **ПРЕДМЕТ**,
                   и восстановленная роль называется;
  `no_hop`         ни сверки, ни хопа ⇒ обычная константа, ИЗМЕРЕННЫЙ ноль;
  `hop_unmeasured` хоп ЕСТЬ, а разобрать его нечем (зов не на имя, `*args`,
                   функции-получателя в модуле нет) ⇒ третий исход с причиной.

Отдельно различимы причины уровня ФАЙЛА (не читается · не разбирается) и
уровня ОХВАТА (каталога нет · в названном корне нет ни одного `*.py`).

ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ — НАСТОЯЩАЯ ИСТОРИЯ, А НЕ ВЫДУМАННАЯ СЦЕНА
───────────────────────────────────────────────────────────────────────────────
`scripts/known_member_list_census.py::ADJUDICATED` обязан оказаться В ПРЕДМЕТЕ
с восстановленной ролью `positive_control`. Потерян ⇒ перепись **ОТКАЗЫВАЕТ**
(код 2): при такой форме её число было бы ответом о поверхности, которой она
не видела (дословный урок ADR-1074/#1218). Контроль применяется, только если
НОСИТЕЛЬ лежит в названном охвате; носителя нет ⇒ это НАЗВАННЫЙ третий исход
(«контроль НЕ ПРИМЕНЁН»), а не молчаливый зелёный — одноразовая сцена вправе
не нести соседа, и краснеть на ней было бы краснотой на ВЕРНОМ состоянии.

КОДЫ ВОЗВРАТА
───────────────────────────────────────────────────────────────────────────────
  0 — предмета нет (ЗАМЕР нуля) · 1 — предмет НАЗВАН · 2 — НЕ ИЗМЕРЕНО.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import json
import pathlib
import sys
from typing import Iterable

#: Сосед, у которого живёт ЕДИНСТВЕННАЯ дверь разбора сверок.
DOOR_REL = "scripts/known_member_list_census.py"
#: Охват по умолчанию. Это ВХОД (`--surface-root`), а не константа: прибор,
#: у которого охват зашит, на вопрос «а что ЗА охватом» ответить не может
#: (ADR-1219).
SURFACE_DIRS: tuple[str, ...] = ("scripts", "spa_core")

ROLE_DIRECT = "role_direct"
ROLE_ONE_HOP = "role_one_hop"
NO_HOP = "no_hop"
HOP_UNMEASURED = "hop_unmeasured"
OUTCOMES: tuple[str, ...] = (ROLE_DIRECT, ROLE_ONE_HOP, NO_HOP, HOP_UNMEASURED)

ALIAS = "alias"
ARGUMENT = "argument"

#: Встроенные имена. Зов встроенного ПОТРЕБИТЕЛЯ (`len`, `dict`, `sorted`)
#: хопом к сверке НЕ является и в «НЕ ИЗМЕРЕНО» не идёт — и это ЗАМЕР, а не
#: удобство: первая редакция прибора считала такой зов неразобранным хопом, и
#: потолок вилки вышел 1090 при 23 разобранных, причём 713 из 1067 неизмеренных
#: были РОВНО `dict`/`list`/`len`/`set`/`sorted`/`zip`/`frozenset`/`enumerate`/
#: `tuple`. Такое число отвечает на вопрос «часто ли перечень передают в
#: `len()`», а не на нужный — дословно урок #1218, где 547 зовов `ast.walk`
#: вошли в «поверхность перечисления каталогов». Встроенное имя не несёт
#: сверки НАД перечнем зовущего и роли ему присвоить не может; производное
#: значение, если оно сверяется, ловится ветвью `alias` (`x = sorted(NAME)`).
#: Имя, ПЕРЕКРЫТОЕ своей `def` в модуле, встроенным не считается.
_BUILTIN_NAMES: frozenset[str] = frozenset(dir(builtins))

#: Член класса, ИЗМЕРЕННЫЙ 16.12 на настоящих байтах (ADR-1287): ключ и
#: роль, которая обязана восстановиться за один хоп.
KNOWN_MEMBERS: dict[str, str] = {
    f"{DOOR_REL}::ADJUDICATED": "positive_control",
}


# ───────────────────────────── ЕДИНСТВЕННАЯ ДВЕРЬ ───────────────────────────
def import_door(rel: str = DOOR_REL):
    """`(модуль | None, причина НЕ ИЗМЕРЕНО)` — дверь разбора сверок соседа.

    Берётся из дерева ЗАПУЩЕННОГО файла (ADR-796), а НЕ из дерева замера:
    одноразовая сцена несёт предмет, а не инструмент.
    """
    import importlib.util

    tool = pathlib.Path(__file__).resolve().parent.parent / rel
    if not tool.is_file():
        return None, f"двери разбора сверок нет: {tool} отсутствует"
    try:
        spec = importlib.util.spec_from_file_location("spa_role_hop_door", tool)
        mod = importlib.util.module_from_spec(spec)       # type: ignore[arg-type]
        sys.modules["spa_role_hop_door"] = mod
        spec.loader.exec_module(mod)                      # type: ignore[union-attr]
    except BaseException as exc:  # noqa: BLE001 — причина обязана быть названа
        return None, (f"дверь разбора сверок не импортируется: "
                      f"{type(exc).__name__}: {exc}")
    missing = [n for n in ("comparison_sites", "classify_role",
                           "classify_role_direct",
                           "_is_closed_string_collection", "MIN_ENTRIES",
                           "NO_COMPARISON")
               if not hasattr(mod, n)]
    if missing:
        return None, (f"у {rel} нет двери(ей) {', '.join(missing)} — разбор "
                      "сверок брать неоткуда")
    return mod, ""


# ───────────────────────────────── РАЗБОР ───────────────────────────────────
class Finding:
    """Одно вхождение закрытого перечня с ИСХОДОМ по оси одного хопа."""

    __slots__ = ("path", "name", "entries", "direct_role", "outcome",
                 "hop_kind", "hop_via", "hop_role", "detail")

    def __init__(self, path: str, name: str, entries: int, direct_role: str,
                 outcome: str, hop_kind: str = "", hop_via: str = "",
                 hop_role: str = "", detail: str = "") -> None:
        self.path, self.name, self.entries = path, name, entries
        self.direct_role, self.outcome = direct_role, outcome
        self.hop_kind, self.hop_via = hop_kind, hop_via
        self.hop_role, self.detail = hop_role, detail

    @property
    def key(self) -> str:
        return f"{self.path}::{self.name}"

    def as_dict(self) -> dict:
        return {"path": self.path, "name": self.name, "entries": self.entries,
                "direct_role": self.direct_role, "outcome": self.outcome,
                "hop_kind": self.hop_kind, "hop_via": self.hop_via,
                "hop_role": self.hop_role, "detail": self.detail}


def _module_closed_lists(door, tree: ast.AST) -> dict[str, int]:
    """Закрытые перечни МОДУЛЬНОГО уровня: имя → число элементов."""
    closed: dict[str, int] = {}
    for stmt in getattr(tree, "body", []):
        if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            continue
        if stmt.value is None:
            continue
        targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
        n = door._is_closed_string_collection(stmt.value)
        if n is None or n < door.MIN_ENTRIES:
            continue
        for t in targets:
            if isinstance(t, ast.Name):
                closed[t.id] = n
    return closed


def _functions(tree: ast.AST) -> dict[str, ast.AST]:
    """Функции, ОПРЕДЕЛЁННЫЕ в этом модуле: имя → узел."""
    out: dict[str, ast.AST] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.setdefault(node.name, node)
    return out


def _enclosing_scope(target: ast.AST, tree: ast.AST) -> ast.AST:
    """Объемлющая функция узла — либо сам модуль, если функции нет."""
    best: ast.AST = tree
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if any(child is target for child in ast.walk(node)):
            best = node
    return best


def _carries(value: ast.AST, name: str) -> bool:
    """Значение ПРОИСХОДИТ от `name`: само имя либо ветвь тернарного выбора.

    Контейнер происхождением НЕ является — дословный урок стража претензии
    `injected-clock`: `{"k": NAME}` рядом со сверкой происхождением назвать
    нельзя, иначе оправдана была бы ровно та форма, против которой мера.
    """
    if isinstance(value, ast.Name):
        return value.id == name
    if isinstance(value, ast.IfExp):
        return _carries(value.body, name) or _carries(value.orelse, name)
    if isinstance(value, ast.BoolOp):
        return any(_carries(v, name) for v in value.values)
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) \
            and value.func.id in {"set", "frozenset", "list", "tuple", "dict"} \
            and value.args:
        return _carries(value.args[0], name)
    return False


def _alias_hops(tree: ast.AST, name: str) -> list[tuple[str, ast.AST]]:
    """Пары «локальный псевдоним · область его жизни» для перечня `name`."""
    hops: list[tuple[str, ast.AST]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or node.value is None:
            continue
        if not _carries(node.value, name):
            continue
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id != name:
                hops.append((t.id, _enclosing_scope(node, tree)))
    return hops


def _argument_hops(tree: ast.AST, name: str,
                   funcs: dict[str, ast.AST],
                   ) -> tuple[list[tuple[str, ast.AST, str]], list[str],
                              list[str]]:
    """`(хопы, причины НЕ ИЗМЕРЕНО, зовы встроенного потребителя)`.

    Третий член возвращается ОТДЕЛЬНО, а не растворяется ни в предмете, ни в
    неизмеренном: «перечень передали в `len()`» есть НАЗВАННЫЙ род, и
    сложить его с «тела функции не видно» значило бы выдать одно за другое.
    """
    hops: list[tuple[str, ast.AST, str]] = []
    unmeasured: list[str] = []
    consumed: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        carried_pos = [i for i, a in enumerate(node.args) if _carries(a, name)]
        carried_kw = [k.arg for k in node.keywords
                      if k.arg and _carries(k.value, name)]
        starred = any(isinstance(a, ast.Starred) and _carries(a.value, name)
                      for a in node.args)
        if not carried_pos and not carried_kw and not starred:
            continue
        callee = node.func.id if isinstance(node.func, ast.Name) else None
        if callee is None:
            unmeasured.append("перечень уходит в зов НЕ ПО ИМЕНИ "
                              f"({type(node.func).__name__}) — получателя "
                              "по дереву не назвать")
            continue
        if callee not in funcs:
            if callee in _BUILTIN_NAMES:
                consumed.append(f"{callee}(…)")
                continue
            unmeasured.append(f"перечень уходит в `{callee}(...)`, а функции "
                              "с таким именем в этом модуле НЕТ (ввезена из "
                              "чужого модуля) — второй хоп не разбирается")
            continue
        if starred:
            unmeasured.append(f"перечень уходит в `{callee}(*…)` — какому "
                              "параметру он достанется, по дереву не видно")
            continue
        func = funcs[callee]
        args = getattr(func, "args", None)
        positional = list(getattr(args, "posonlyargs", [])) + \
            list(getattr(args, "args", []))
        for i in carried_pos:
            if i < len(positional):
                hops.append((positional[i].arg, func, f"{callee}(…)"))
            else:
                unmeasured.append(f"перечень уходит в `{callee}(...)` позицией "
                                  f"{i}, а параметров там {len(positional)}")
        kwnames = {a.arg for a in positional} | \
            {a.arg for a in getattr(args, "kwonlyargs", [])}
        for k in carried_kw:
            if k in kwnames:
                hops.append((k, func, f"{callee}({k}=…)"))
            else:
                unmeasured.append(f"перечень уходит в `{callee}({k}=…)`, а "
                                  f"параметра `{k}` у неё нет")
    return hops, unmeasured, consumed


class HopRole:
    """Роль, ВОССТАНОВЛЕННАЯ за один хоп, либо названная причина её отсутствия.

    Отдельный тип, а не кортеж: у ответа ЧЕТЫРЕ различимых исхода (инв. #17),
    и складывать «роль не восстановлена» с «хоп есть, а разобрать нечем» в одно
    значение значило бы потерять ровно ту границу, ради которой прибор написан.
    """

    __slots__ = ("role", "kind", "via", "why", "unmeasured", "consumed",
                 "reasons", "sites")

    def __init__(self, role: str | None = None, kind: str = "", via: str = "",
                 why: str = "", unmeasured: list[str] | None = None,
                 consumed: list[str] | None = None,
                 reasons: list[str] | None = None,
                 sites: list[tuple[str, object]] | None = None) -> None:
        self.role, self.kind, self.via, self.why = role, kind, via, why
        self.unmeasured = unmeasured or []
        self.consumed = consumed or []
        self.reasons = reasons or []
        #: САЙТЫ сверки, найденные за хопом, в форме двери `comparison_sites`.
        #: Нужны ТРЕТЬЕЙ половине соседа (`measure_sources`): провенанс судится
        #: у ОПЕРАНДА, и без узла она доложила бы «сверка роли не воспроизведена»
        #: о перечне, чью роль сама же и восстановила — то есть «не измерено» у
        #: ИЗМЕРЕННОГО. Узел живёт в том же дереве МОДУЛЯ, поэтому карта
        #: родителей соседа его накрывает.
        self.sites = sites or []


def restore_role(door, tree: ast.AST, name: str, names: set[str]) -> HopRole:
    """ЕДИНСТВЕННАЯ дверь восстановления роли за ОДИН ХОП.

    Вызывается ДВУМЯ читателями: переписью (`classify_one_hop`, которая мерит
    НАСЕЛЕНИЕ формы) и самой меркой ролей соседа (`classify_role`, которая по
    ADR-1289 за этот хоп ходит). Своя копия у любого из них означала бы, что
    перепись мерит население ОДНОЙ формы, а мерка ходит за ДРУГОЙ, — то есть
    вернулся бы предмет ADR-1288 на новом месте.

    Прямую роль функция НЕ спрашивает: это дело вызывающего, и спроси она её
    сама у `door.classify_role`, которая с ADR-1289 ходит за хопом, вышла бы
    бесконечная рекурсия.
    """
    funcs = _functions(tree)
    reasons: list[str] = []

    for alias, scope in _alias_hops(tree, name):
        sites = list(door.comparison_sites(scope, alias, names))
        role = _vote_role(door, {v for v, _ in sites})
        if role is not None:
            return HopRole(role, ALIAS, alias,
                           f"псевдоним `{alias}` сверяется в области "
                           f"`{_scope_label(scope)}`", sites=sites)
        reasons.append(f"псевдоним `{alias}` ни с чем не сверяется")

    arg_hops, arg_unmeasured, consumed = _argument_hops(tree, name, funcs)
    reasons.extend(arg_unmeasured)
    for param, func, how in arg_hops:
        sites = list(door.comparison_sites(func, param, names))
        role = _vote_role(door, {v for v, _ in sites})
        if role is not None:
            return HopRole(role, ARGUMENT, param,
                           f"параметр `{param}` сверяется в теле "
                           f"`{getattr(func, 'name', '?')}` — зов {how}",
                           sites=sites)
        reasons.append(f"параметр `{param}` функции "
                       f"`{getattr(func, 'name', '?')}` ни с чем не сверяется")

    return HopRole(None, unmeasured=arg_unmeasured, consumed=consumed,
                   reasons=reasons)


def classify_one_hop(door, tree: ast.AST, name: str,
                     closed: dict[str, int]) -> Finding:
    """ИСХОД по оси одного хопа для перечня `name` в разобранном модуле.

    Прямая роль спрашивается `classify_role_direct` — дверью БЕЗ хопа. С
    ADR-1289 сама `classify_role` за хоп ходит, и спроси перепись её, предмет
    схлопнулся бы в ноль ПО ПОСТРОЕНИЮ: она мерила бы не население формы, а
    собственную починку.
    """
    names = set(closed)
    direct = door.classify_role_direct(tree, name, names)
    if direct != door.NO_COMPARISON:
        return Finding("", name, closed[name], direct, ROLE_DIRECT)

    hop = restore_role(door, tree, name, names)
    if hop.role is not None:
        return Finding("", name, closed[name], direct, ROLE_ONE_HOP,
                       hop.kind, hop.via, hop.role, hop.why)
    if hop.unmeasured:
        return Finding("", name, closed[name], direct, HOP_UNMEASURED,
                       detail="; ".join(sorted(set(hop.unmeasured))))
    reasons = list(hop.reasons)
    if hop.consumed:
        reasons.append("перечень уходит только во встроенных потребителей: "
                       + ", ".join(sorted(set(hop.consumed))[:5]))
    return Finding("", name, closed[name], direct, NO_HOP,
                   detail="; ".join(reasons[:3]))


def _vote_role(door, votes: set[str]) -> str | None:
    """Роль, восстановленная голосами сверок, либо `None` — сверок нет.

    Порядок предпочтения тот же, что у `classify_role` соседа: своя шкала
    означала бы, что восстановленная роль и прямая роль — РАЗНЫЕ утверждения
    под одним словом.
    """
    for role in (door.POSITIVE_CONTROL, door.UNRESOLVED_ROLE, door.ALLOWLIST):
        if role in votes:
            return role
    return None


def _scope_label(scope: ast.AST) -> str:
    return getattr(scope, "name", "<модуль>")


# ─────────────────────────────── ПЕРЕПИСЬ ───────────────────────────────────
def measure(root: pathlib.Path, door,
            surface_dirs: Iterable[str] = SURFACE_DIRS,
            ) -> tuple[list[Finding], list[str], int]:
    """`(вхождения, причины НЕ ИЗМЕРЕНО уровня файла/охвата, число файлов)`."""
    out: list[Finding] = []
    unmeasured: list[str] = []
    seen_py = 0
    for d in surface_dirs:
        base = root / d
        if not base.is_dir():
            unmeasured.append(f"{d}: каталога нет в названном дереве")
            continue
        for p in sorted(base.rglob("*.py")):
            rel = p.relative_to(root).as_posix()
            seen_py += 1
            try:
                tree = ast.parse(p.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
                unmeasured.append(f"{rel}: {type(exc).__name__}: {exc}")
                continue
            closed = _module_closed_lists(door, tree)
            for name in sorted(closed):
                f = classify_one_hop(door, tree, name, closed)
                f.path = rel
                out.append(f)
    if seen_py == 0 and not unmeasured:
        unmeasured.append("в названном корне нет ни одного `*.py` — это НЕ ноль "
                          "предмета, а отсутствие поверхности")
    return out, unmeasured, seen_py


def control_verdict(findings: list[Finding], paths_seen: set[str],
                    known: dict[str, str] | None = None,
                    ) -> tuple[str, list[str]]:
    """`(вердикт контроля, строки объяснения)` — потерян член ⇒ `lost`.

    Контроль применяется ТОЛЬКО когда носитель известного члена лежит в
    названном охвате: одноразовая сцена вправе соседа не нести.
    """
    members = KNOWN_MEMBERS if known is None else known
    by_key = {f.key: f for f in findings}
    lines: list[str] = []
    lost: list[str] = []
    skipped: list[str] = []
    for key, want_role in sorted(members.items()):
        carrier = key.split("::", 1)[0]
        if carrier not in paths_seen:
            skipped.append(key)
            lines.append(f"  ◻️ контроль НЕ ПРИМЕНЁН: носителя `{carrier}` нет "
                         "в названном охвате — это третий исход, а не зелёный")
            continue
        f = by_key.get(key)
        if f is None:
            lost.append(key)
            lines.append(f"  🚨 известный член ПОТЕРЯН: `{key}` не найден вовсе")
        elif f.outcome != ROLE_ONE_HOP:
            lost.append(key)
            lines.append(f"  🚨 известный член ПОТЕРЯН: `{key}` — исход "
                         f"`{f.outcome}`, а не `{ROLE_ONE_HOP}`")
        elif f.hop_role != want_role:
            lost.append(key)
            lines.append(f"  🚨 известный член ПОТЕРЯН: `{key}` — роль за хоп "
                         f"`{f.hop_role}`, объявлена `{want_role}`")
        else:
            lines.append(f"  ✅ известный член ВНУТРИ предмета: `{key}` "
                         f"({f.hop_kind} `{f.hop_via}` → {f.hop_role})")
    if lost:
        return "lost", lines
    if skipped and len(skipped) == len(members):
        return "not_applied", lines
    return "held", lines


def render(root: pathlib.Path, findings: list[Finding], unmeasured: list[str],
           surface_dirs: Iterable[str], files: int, default_surface: bool,
           control: tuple[str, list[str]]) -> tuple[str, int]:
    """Человеческий отчёт и код возврата."""
    dirs = tuple(surface_dirs)
    lines = [
        "Сверка за ОДИН ХОП: перечни, чью роль мерка ролей НЕ ВИДИТ",
        f"  дерево: {root}  (ВЫБОР НАПЕЧАТАН, не угадан)",
        f"  охват: {', '.join(dirs)}"
        + ("  (УМОЛЧАНИЕ — это ВХОД `--surface-root`, а не свойство дерева)"
           if default_surface else "  (НАЗВАН входом)"),
        f"  файлов `*.py` прочитано: {files}",
        "",
    ]
    by_outcome = {o: [f for f in findings if f.outcome == o] for o in OUTCOMES}
    lines.append(f"закрытых перечней найдено: {len(findings)}")
    for o in OUTCOMES:
        lines.append(f"    {o}: {len(by_outcome[o])}")
    lines.append("")

    subject = by_outcome[ROLE_ONE_HOP]
    lines.append("— КОНТРОЛЬ (настоящая история, а не выдуманная сцена) —")
    lines.extend(control[1])
    lines.append("")

    if subject:
        lines.append(f"ПРЕДМЕТ ПОИМЁННО — {len(subject)}:")
        for f in sorted(subject, key=lambda f: (f.path, f.name)):
            lines.append(f"  🔎 {f.key} ({f.entries} эл.) — роль за хоп "
                         f"`{f.hop_role}`, хоп `{f.hop_kind}`")
            lines.append(f"      {f.detail}")
    else:
        lines.append("✅ предмета нет: ни один перечень не теряет роль за один хоп")
    lines.append("")

    hop_unm = by_outcome[HOP_UNMEASURED]
    if hop_unm:
        lines.append(f"НЕ ИЗМЕРЕНО на хопе — {len(hop_unm)} (это НЕ ноль):")
        for f in sorted(hop_unm, key=lambda f: (f.path, f.name))[:20]:
            lines.append(f"  ? {f.key} — {f.detail}")
        if len(hop_unm) > 20:
            lines.append(f"  … и ещё {len(hop_unm) - 20} (`--json`, ключ "
                         "`hop_unmeasured`)")
        lines.append("")

    lo = len(subject)
    hi = lo + len(hop_unm)
    lines.append(f"ВИЛКА населения: {lo} … {hi} — снизу РАЗОБРАННЫЕ хопы, "
                 "сверху плюс неразобранные")
    lines.append("⚠️ ВТОРОЙ хоп (псевдоним псевдонима, помощник за помощником, "
                 "зов в ЧУЖОМ модуле) НЕ разбирается, и его население "
                 "НЕ ИЗМЕРЕНО — это граница ОХВАТА, а не замер её пустоты.")
    if unmeasured:
        lines.append("")
        lines.append(f"НЕ ИЗМЕРЕНО уровня файла/охвата — {len(unmeasured)}:")
        for why in unmeasured[:20]:
            lines.append(f"  ? {why}")
        if len(unmeasured) > 20:
            lines.append(f"  … и ещё {len(unmeasured) - 20}")
    lines.append("")
    lines.append("— прибор только ЧИТАЕТ: мерку ролей не правит, карточек не "
                 "двигает (инв. #14), ни risk-логики, ни data/ —")

    if control[0] == "lost":
        lines.append("")
        lines.append("🚨 НЕ ИЗМЕРЕНО: известный член класса ПОТЕРЯН — при такой "
                     "форме число есть ответ о поверхности, которой перепись "
                     "не видела (урок ADR-1074).")
        return "\n".join(lines), 2
    if unmeasured and files == 0:
        return "\n".join(lines), 2
    return "\n".join(lines), (1 if subject else 0)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево замера (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface-root", action="append", default=None,
                    metavar="DIR",
                    help="каталог охвата; можно повторять. Умолчание "
                         f"{', '.join(SURFACE_DIRS)} — ВХОД, а не константа")
    ap.add_argument("--json", action="store_true", help="машинный ответ")
    args = ap.parse_args(argv)

    root = pathlib.Path(args.repo_root).resolve() if args.repo_root else \
        pathlib.Path(__file__).resolve().parent.parent
    dirs = tuple(args.surface_root) if args.surface_root else SURFACE_DIRS
    default_surface = args.surface_root is None

    door, why = import_door()
    if door is None:
        payload = {"verdict": "unmeasured", "reason": why}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json
              else f"НЕ ИЗМЕРЕНО: {why}")
        return 2

    findings, unmeasured, files = measure(root, door, dirs)
    seen_paths = {f.path for f in findings}
    control = control_verdict(findings, seen_paths)

    if args.json:
        subject = [f.as_dict() for f in findings if f.outcome == ROLE_ONE_HOP]
        hop_unm = [f.as_dict() for f in findings if f.outcome == HOP_UNMEASURED]
        payload = {
            "root": str(root),
            "surface_dirs": list(dirs),
            "surface_is_default": default_surface,
            "files_read": files,
            "counts": {o: sum(1 for f in findings if f.outcome == o)
                       for o in OUTCOMES},
            "subject": subject,
            "hop_unmeasured": hop_unm,
            "population_floor": len(subject),
            "population_ceiling": len(subject) + len(hop_unm),
            "control": control[0],
            "control_lines": control[1],
            "unmeasured": unmeasured,
            "second_hop": "НЕ ИЗМЕРЕНО — граница охвата, а не замер пустоты",
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        if control[0] == "lost":
            return 2
        if unmeasured and files == 0:
            return 2
        return 1 if subject else 0

    text, code = render(root, findings, unmeasured, dirs, files,
                        default_surface, control)
    print(text)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
