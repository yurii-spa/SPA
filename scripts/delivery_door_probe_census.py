#!/usr/bin/env python3
"""
scripts/delivery_door_probe_census.py — перепись «У КАКОЙ ДВЕРИ ДОСТАВКИ НЕТ
ПРОБЫ В `PROBES`» (ADR-1245, заказ G1201 п. 5 вариант 2 / п. 16).

ADR-1244 поставил приёмочную пробу семнадцатой двери доставки и ТУТ ЖЕ назвал
остаток вслух: «население класса "дверь доставки БЕЗ пробы в `PROBES`"
НЕ ИЗМЕРЕНО и нулём не считается: соседей с пробой названо ЧЕТВЕРО
(ADR-1200/1220/1239 + эта), остальные двенадцать НЕ СПРОШЕНЫ — и спрашивать
надо прибором, а не глазами».

Это и есть прибор. Он отвечает на ОДИН вопрос и ни на какой другой.

ПОЧЕМУ ВОПРОС ВАЖЕН — ЧИТАТЕЛЬ, А НЕ КРАСОТА
=============================================
У двери доставки есть ДВА наблюдателя, и они читаются с РАЗНОЙ частотой:

  * своя тест-батарея — живёт в ПРЕДПИСАННОМ прогоне, а он НЕ ИЗМЕРЯЕТСЯ
    целиком: ~148 000 тестов, внутри один длиной 27 мин (G1201 п. 9, та же
    причина у #1387…#1412). «Батарея есть» и «батарея прогнана» — разные
    утверждения;
  * проба в `card_acceptance.PROBES` — реестр, который шаг 0-офис читает
    КАЖДЫЙ цикл (ADR-208).

Дверь без зарегистрированной пробы — дверь, чей ИСХОД никто не меряет в такте
цикла. Это ровно тот класс «отказ fail-CLOSED БЕЗ ЧИТАТЕЛЯ = тишина», против
которого написано правило приёмки.

ЧЕМ ЭТО НЕ ЯВЛЯЕТСЯ
===================
Рядом живёт `scripts/push_door_census.py` (цикл #571), и он отвечает на ДРУГОЙ
вопрос теми же словами. Там «дверь» — это CLI (корневой пушер · батч · шим), а
страж — `guard_overwrite`; вопрос «пишет ли дверь в origin и лежит ли страж на
её пути». Здесь «дверь» — ОТДЕЛЬНЫЙ ГЕЙТ внутри CLI (`enforce_delivery_*`,
`pin_delivery_bytes`, `resolve_delivery_path`), а наблюдатель — реестр `PROBES`.
Составы не совпадают и совпадать не обязаны; подменить один вопрос другим
значило бы ответить зелёным на СВОЙ вопрос вместо нужного.

ЧТО ИМЕННО МЕРИТСЯ
==================
1. **ПОВЕРХНОСТЬ ДВЕРЕЙ — ВХОД, а не константа** (`--cli`, `--door-prefix`;
   ВЫБОР ПЕЧАТАЕТСЯ). Константа охвата — дефект ADR-1217, названный ADR-1219:
   с ней нельзя задать вопрос «а в другом CLI?».
   Дверь = функция модуля из объявленной семьи, ДОСТИЖИМАЯ от `main()` по
   графу зовов САМОГО модуля. Недостижимая — не находка, а измеренный пустой
   набор зовущих, и он назван так прямо (тот же порядок, что у
   `push_door_census`: «дверь без запускающего — не находка»).

2. **РЕЕСТР ЧИТАЕТСЯ КАК `Assign` И КАК `AnnAssign`.** `PROBES` объявлен
   формой `PROBES: dict[...] = {...}`, и читатель, знающий только
   `ast.Assign`, увидел бы НОЛЬ проб — то есть объявил бы предметом ВСЕ
   двери. Ошибка пошла бы в сторону громкой находки, но числом она врала бы
   вчетверо.

3. **ДОСТИЖИМОСТЬ ДВЕРИ ПРОБОЙ — по AST, и ПОДСТРОКОЙ НЕ ПРОХОДИТ.**
   Принимаются РОВНО три формы наименования двери в теле пробы:
     * `ptg.enforce_delivery_compiles` (`Attribute.attr`);
     * `enforce_delivery_compiles` (`Name.id`, если ввезено имя);
     * строковая константа, равная имени двери, И стоящая АРГУМЕНТОМ ЗОВА
       (`getattr(ptg, "enforce_delivery_compiles")`).
   **Докстринги исключены**, и свободная строка-проза — тоже. Иначе проба,
   которая всего лишь УПОМИНАЕТ дверь в объяснении, зачлась бы покрытием, а
   мерка стала бы тавтологией (дословный урок «подстрока по ВСЕМУ тексту
   отказа»). То же касается самого этого файла: он называет имена дверей в
   прозе десяток раз.

4. **ОДИН ХОП через помощника реестра** (`--hops`, умолчание 1): проба может
   звать дверь не сама, а через функцию того же модуля. Делегирование прячет
   покрытие от прибора одного хопа — и это НАЗВАННАЯ граница, а не ноль
   (`hop_boundary` в выводе).

5. **ТРАНЗИТИВНЫЙ ГРАФ ЗОВОВ САМОГО CLI.** Назвала проба дверь `D` — значит
   она мерит ИСХОД и всех дверей, которые `D` зовёт. Так покрыта
   `enforce_delivery_parses_under_declared_python`: её НЕ НАЗЫВАЕТ ни одна
   проба, но её зовёт `enforce_delivery_compiles`, которую называют две. Путь
   ПЕЧАТАЕТСЯ целиком (`probe → D → D2`) — «покрыта» без пути было бы
   утверждением, которое нельзя перемерить.

6. **ОСЬ «ПРОБА ЕСТЬ, В РЕЕСТРЕ ЕЁ НЕТ».** Функция `_probe_*`, называющая
   дверь, но НЕ перечисленная в `PROBES`, шагом 0-офис не читается вовсе.
   Покрытием она НЕ считается, и это отдельная строка вывода: иначе
   «написана» слилось бы с «читается».

7. **ПРОБА, ИСПОЛНЯЮЩАЯ CLI ЦЕЛИКОМ, — ТРЕТИЙ РОД, А НЕ ПОКРЫТИЕ.**
   Первая редакция этого прибора дала ЛОЖНУЮ находку и нашла её на себе:
   `resolve_delivery_path` была объявлена предметом, хотя её меряет проба
   `delivery_refuses_an_unnamed_tree` (ADR-796) — та поднимает `mod.main()`
   через драйвер-СТРОКУ и имени двери не называет НИ РАЗУ. Мерка отвечала на
   вопрос «НАЗЫВАЕТ ли проба дверь», а звучала как «МЕРЯЕТСЯ ли исход двери».
   Это ровно тот класс, против которого написан весь файл.

   Поэтому родов ТРИ, и третий во второй НЕ схлопывается:
     * `named`    — проба обращается к двери ПРЯМО (или к той, из которой эта
                    достижима по графу зовов CLI): связь ИЗМЕРЕНА;
     * `cli_wide` — проба исполняет `main()` CLI, на пути которого дверь
                    стои́т, но НЕ НАЗЫВАЕТ её: исход двери в вердикт пробы
                    попадает, а РАЗЛИЧАЕТ ли проба эту дверь — **НЕ ИЗМЕРЕНО**.
                    Ответ на это даёт только МУТАЦИЯ (сломать дверь и
                    посмотреть, чей зелёный стал не зелёным), и прибор её НЕ
                    ДЕЛАЕТ — это названная граница, а не ноль;
     * `unprobed` — ПРЕДМЕТ: ни названия, ни исполнения CLI.

   **Детектор третьего рода нарочно ГРУБЫЙ** — непустая строка-литерал (не
   докстринг), содержащая имя файла CLI. Драйвер пробы живёт СТРОКОЙ
   (`"mod.main()\n"`), и зова `main` в AST нет вовсе: дверь, спрятанная в
   константе, переписи невидима. Грубость направлена В ОДНУ сторону: ошибка
   уводит дверь в «НЕ ИЗМЕРЕНО», и мерка не умеет НИ выдумать находку, НИ
   объявить чистоту. Вилка «предмет 0…N» честнее одного числа.

ТРИ ИСХОДА У КАЖДОЙ ДВЕРИ (инв. #17)
====================================
  * `named`      — покрытие ИЗМЕРЕНО (путь назван);
  * `cli_wide`   — НЕ ИЗМЕРЕНО: проба исполняет путь, двери не называя;
  * `unprobed`   — ПРЕДМЕТ класса.
  Плюс `unmeasured` у самого замера — с НАЗВАННОЙ причиной.

КОДЫ ВОЗВРАТА
=============
  0 — ПРЕДМЕТ ПУСТ **и** НЕ ИЗМЕРЕНО нет. «Пусто» при непустом «не измерено»
      выдало бы неизвестное за ноль;
  1 — находки названы (при ненулевом «не измерено» печатается НИЖНЯЯ ГРАНИЦА,
      тот же порядок, что у шага 1е-2);
  2 — НЕ ИЗМЕРЕНО: вердикта о классе нет (реестр не прочитан · CLI не
      разобран · `main()` не найден · ни одного `--cli`).

Прибор только ЧИТАЕТ: ни карточек (инв. #14), ни `data/`, ни risk-логики, ни
самих дверей. Он не чинит класс, он делает его ИЗМЕРИМЫМ.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections.abc import Sequence
from pathlib import Path

# Семья имён — УМОЛЧАНИЕ, а не константа охвата: каждое печатается, и `--door-prefix`
# позволяет задать вопрос о другой семье. Читатели (`read_delivery_*`) в умолчание
# НЕ входят намеренно: `read_delivery_bytes` — единственная дверь К БАЙТАМ (ADR-774),
# но сама она не ОТКАЗЫВАЕТ, а гейтом является тот, кто её зовёт. Это граница
# ОХВАТА, а не замер её пустоты.
DEFAULT_DOOR_PREFIXES = ("enforce_delivery_", "pin_delivery_", "resolve_delivery_")

# Двери доставки живут в корневом пушере; батч их ИМПОРТИРУЕТ (своей копии нет —
# это держат сторожа ADR-1060/1073/1220/1239). Оба объявлены входом, выбор печатается.
DEFAULT_CLIS = ("push_to_github.py", "push_to_github_batch.py")

DEFAULT_REGISTRY = "spa_core/monitoring/card_acceptance.py"
REGISTRY_NAME = "PROBES"

NAMED = "named"
CLI_WIDE = "cli_wide"
UNPROBED = "unprobed"
UNMEASURED = "unmeasured"

EXIT_EMPTY = 0
EXIT_FINDINGS = 1
EXIT_UNMEASURED = 2


# ─────────────────────────── общие читатели AST ───────────────────────────────

def _parse(path: Path) -> tuple[ast.Module | None, str | None]:
    """Разобрать файл. Вернуть (дерево, причина отказа) — ровно одно непусто."""
    try:
        src = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"файл не прочитан: {type(exc).__name__}: {exc}"
    except UnicodeDecodeError as exc:
        return None, f"байты не декодируются: {exc}"
    try:
        return ast.parse(src, filename=str(path)), None
    except SyntaxError as exc:
        return None, f"не разбирается интерпретатором: строка {exc.lineno}: {exc.msg}"


def _module_functions(tree: ast.Module) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """Функции УРОВНЯ МОДУЛЯ. Вложенные — часть тела своей внешней."""
    return {
        n.name: n
        for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def _reexported(tree: ast.Module, prefixes: tuple[str, ...]) -> list[str]:
    """Имена семьи, ВВЕЗЁННЫЕ пере-экспортом (`D = _root_push.D`), а не `def`.

    Батч-CLI так ввозит все двери: 781 строка и РОВНО один `def`. Без этой оси
    строка «семьи 0» читалась бы как «у батча дверей нет», хотя сказано другое —
    «двери определены не здесь». Ровно та разница, которую `push_door_census`
    называет «ПЕРЕ-ЭКСПОРТ ≠ ВЫЗОВ».
    """
    out: list[str] = []
    for stmt in tree.body:
        if not isinstance(stmt, ast.Assign):
            continue
        for tgt in stmt.targets:
            if isinstance(tgt, ast.Name) and tgt.id.startswith(prefixes):
                out.append(tgt.id)
    return sorted(set(out))


def _docstring_nodes(fn: ast.AST) -> set[int]:
    """`id()` узлов-докстрингов внутри `fn`, включая вложенные def/class.

    Докстринг — это `Expr(Constant(str))` ПЕРВЫМ элементом тела. Исключить его
    обязательно: иначе проба, УПОМИНАЮЩАЯ дверь в объяснении, зачлась бы
    покрытием, и мерка стала бы тавтологией.
    """
    out: set[int] = set()
    for node in ast.walk(fn):
        body = getattr(node, "body", None)
        if not isinstance(body, list) or not body:
            continue
        if not isinstance(node, (ast.Module, ast.FunctionDef,
                                 ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        first = body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                and isinstance(first.value.value, str):
            out.add(id(first.value))
    return out


def _called_names(fn: ast.AST) -> set[str]:
    """Имена, которые тело `fn` ЗОВЁТ (`f()` / `obj.f()`)."""
    out: set[str] = set()
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Name):
            out.add(f.id)
        elif isinstance(f, ast.Attribute):
            out.add(f.attr)
    return out


def _named_targets(fn: ast.AST, vocabulary: set[str]) -> set[str]:
    """Имена из `vocabulary`, НАЗВАННЫЕ телом `fn` в ОДНОЙ из трёх форм.

    Докстринги и свободная проза не считаются (см. п. 3 модуля). Строковая
    константа принимается ТОЛЬКО аргументом зова — это измеренная форма
    `getattr(mod, "<дверь>")`, а не упоминание.
    """
    skip = _docstring_nodes(fn)
    literal_args: set[int] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            for arg in list(node.args) + [kw.value for kw in node.keywords]:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    literal_args.add(id(arg))

    out: set[str] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Attribute):
            if node.attr in vocabulary:
                out.add(node.attr)
        elif isinstance(node, ast.Name):
            if node.id in vocabulary:
                out.add(node.id)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) in skip or id(node) not in literal_args:
                continue
            if node.value in vocabulary:
                out.add(node.value)
    return out


def _cli_literals(fn: ast.AST, cli_names: Sequence[str]) -> set[str]:
    """Имена CLI, УПОМЯНУТЫЕ строкой-литералом в теле `fn` (докстринги — нет).

    Детектор ТРЕТЬЕГО РОДА и он нарочно ГРУБЫЙ: драйвер пробы живёт СТРОКОЙ
    (`"…mod.main()\\n"`), поэтому зова `main` в AST нет вовсе, а имя файла CLI
    внутри такой строки — единственный наблюдаемый признак того, что проба
    поднимает путь доставки целиком.

    Грубость направлена В ОДНУ сторону: лишнее совпадение уводит дверь в
    «НЕ ИЗМЕРЕНО», то есть мерка не умеет ни выдумать находку, ни объявить
    чистоту. Пропуск же вернул бы ЛОЖНУЮ находку — ровно ту, на которой
    первая редакция прибора поймала себя.
    """
    skip = _docstring_nodes(fn)
    out: set[str] = set()
    for node in ast.walk(fn):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in skip:
            continue
        for cli in cli_names:
            if cli in node.value:
                out.add(cli)
    return out


def _reachable(start: str, graph: dict[str, set[str]]) -> dict[str, list[str]]:
    """Достижимые от `start` имена → ПУТЬ до каждого (без самого `start`).

    Путь печатается: «покрыта» без пути нельзя перемерить.
    """
    paths: dict[str, list[str]] = {}
    queue: list[tuple[str, list[str]]] = [(start, [start])]
    seen = {start}
    while queue:
        node, path = queue.pop(0)
        for nxt in sorted(graph.get(node, ())):
            if nxt in seen:
                continue
            seen.add(nxt)
            paths[nxt] = path + [nxt]
            queue.append((nxt, path + [nxt]))
    return paths


# ─────────────────────────── поверхность дверей ───────────────────────────────

def door_surface(cli_paths: Sequence[Path], prefixes: tuple[str, ...]) -> dict:
    """Двери доставки: функции объявленной семьи, ДОСТИЖИМЫЕ от `main()`.

    Возвращает словарь с тремя различимыми исходами по каждому CLI.
    """
    doors: dict[str, dict] = {}
    declared_no_caller: list[dict] = []
    unmeasured: list[dict] = []
    call_graph: dict[str, set[str]] = {}
    per_cli: list[dict] = []

    for path in cli_paths:
        tree, why = _parse(path)
        if tree is None:
            unmeasured.append({"cli": path.name, "reason": why})
            per_cli.append({"cli": path.name, "state": UNMEASURED, "reason": why})
            continue

        funcs = _module_functions(tree)
        family = {n for n in funcs if n.startswith(prefixes)}
        graph = {n: _called_names(fn) for n, fn in funcs.items()}
        for name, callees in graph.items():
            call_graph.setdefault(name, set()).update(callees)

        if "main" not in funcs:
            # Здесь молчание было бы хуже отказа: без `main()` неизвестно, какие
            # функции семьи вообще стоят на пути доставки.
            why = f"функция `main()` в {path.name} не найдена — путь доставки неизвестен"
            unmeasured.append({"cli": path.name, "reason": why})
            per_cli.append({"cli": path.name, "state": UNMEASURED, "reason": why,
                            "family": sorted(family)})
            continue

        reach = _reachable("main", graph)
        named_here, orphan_here = [], []
        for name in sorted(family):
            if name in reach:
                entry = doors.setdefault(name, {"door": name, "clis": [], "path": None})
                entry["clis"].append(path.name)
                if entry["path"] is None:
                    entry["path"] = reach[name]
                named_here.append(name)
            else:
                orphan_here.append(name)
                declared_no_caller.append({"door": name, "cli": path.name})
        per_cli.append({
            "cli": path.name, "state": "measured",
            "functions": len(funcs), "family": len(family),
            "doors": named_here, "declared_no_caller": orphan_here,
            "reexported": _reexported(tree, prefixes),
        })

    return {
        "doors": doors,
        "declared_no_caller": declared_no_caller,
        "unmeasured": unmeasured,
        "call_graph": call_graph,
        "per_cli": per_cli,
    }


# ─────────────────────────── реестр проб ──────────────────────────────────────

def registry_probes(path: Path) -> dict:
    """Пробы, которые ЧИТАЕТ шаг 0-офис: `PROBES` как `Assign` И как `AnnAssign`."""
    tree, why = _parse(path)
    if tree is None:
        return {"state": UNMEASURED, "reason": why, "probes": {}, "functions": {}}

    node = None
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            targets = stmt.targets
        elif isinstance(stmt, ast.AnnAssign):
            # Форма `PROBES: dict[...] = {...}`. Читатель, знающий только
            # `ast.Assign`, увидел бы НОЛЬ проб и объявил предметом ВСЕ двери.
            targets = [stmt.target]
        else:
            continue
        if any(isinstance(t, ast.Name) and t.id == REGISTRY_NAME for t in targets):
            node = stmt.value
            break

    if node is None:
        return {"state": UNMEASURED,
                "reason": f"`{REGISTRY_NAME}` в {path.name} не найден ни как "
                          f"`Assign`, ни как `AnnAssign` — какие пробы читает шаг "
                          f"0-офис, НЕИЗВЕСТНО (fail-CLOSED)",
                "probes": {}, "functions": {}}
    if not isinstance(node, ast.Dict):
        return {"state": UNMEASURED,
                "reason": f"`{REGISTRY_NAME}` объявлен не словарём, а "
                          f"`{type(node).__name__}` — перечень проб не читается",
                "probes": {}, "functions": {}}

    probes: dict[str, str] = {}
    opaque: list[dict] = []
    for key, value in zip(node.keys, node.values):
        if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
            opaque.append({"probe": None, "reason": "ключ реестра не строковый литерал"})
            continue
        if isinstance(value, ast.Name):
            probes[key.value] = value.id
        elif isinstance(value, ast.Attribute):
            probes[key.value] = value.attr
        else:
            opaque.append({"probe": key.value,
                           "reason": f"значение реестра — `{type(value).__name__}`, "
                                     f"имя функции из него не читается"})

    return {
        "state": "measured",
        "reason": None,
        "probes": probes,
        "opaque": opaque,
        "functions": _module_functions(tree),
        "tree": tree,
    }


# ─────────────────────────── достижимость ─────────────────────────────────────

def probe_reach(registry: dict, doors: set[str], hops: int,
                cli_names: Sequence[str] | None = None) -> dict:
    """Какую дверь НАЗЫВАЕТ каждая проба — сама или через `hops` помощников.

    Заодно собирает ТРЕТИЙ РОД: какие CLI проба упоминает строкой-литералом
    (признак того, что она поднимает путь доставки целиком, не называя дверей).
    """
    funcs: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = registry["functions"]
    clis = cli_names or []
    direct = {name: _named_targets(fn, doors) for name, fn in funcs.items()}
    runs = {name: _cli_literals(fn, clis) for name, fn in funcs.items()}
    calls = {name: _called_names(fn) for name, fn in funcs.items()}

    # Один хоп: помощник уровня модуля, которого зовёт проба. Граница НАЗВАНА —
    # делегирование глубже прячет покрытие от прибора одного хопа.
    effective: dict[str, dict[str, list[str]]] = {}
    effective_runs: dict[str, set[str]] = {}
    for name in funcs:
        found: dict[str, list[str]] = {d: [name] for d in sorted(direct[name])}
        ran = set(runs[name])
        frontier, seen = [name], {name}
        for _ in range(max(0, hops)):
            nxt = []
            for cur in frontier:
                for helper in sorted(calls.get(cur, ())):
                    if helper in seen or helper not in funcs:
                        continue
                    seen.add(helper)
                    nxt.append(helper)
                    for d in sorted(direct[helper]):
                        found.setdefault(d, [name, helper])
                    ran |= runs[helper]
            frontier = nxt
        effective[name] = found
        effective_runs[name] = ran
    return {"direct": direct, "effective": effective, "runs": effective_runs}


def census(repo_root: Path, cli_names: Sequence[str], registry_rel: str,
           prefixes: tuple[str, ...], hops: int) -> dict:
    """Полный замер. Решение о коде возврата принимает `verdict_exit_code`."""
    cli_paths = [repo_root / n for n in cli_names]
    missing = [p.name for p in cli_paths if not p.exists()]
    present = [p for p in cli_paths if p.exists()]

    surface = door_surface(present, prefixes) if present else {
        "doors": {}, "declared_no_caller": [], "call_graph": {}, "per_cli": [],
        "unmeasured": [{"cli": "—", "reason": "ни одного объявленного CLI не найдено"}],
    }
    for name in missing:
        surface["unmeasured"].append({"cli": name, "reason": "объявленного CLI нет в дереве"})

    reg = registry_probes(repo_root / registry_rel)
    doors = set(surface["doors"])

    if reg["state"] == UNMEASURED or not doors:
        return {
            "repo_root": str(repo_root), "clis": list(cli_names),
            "registry": registry_rel, "door_prefixes": list(prefixes), "hops": hops,
            "surface": surface, "registry_state": reg["state"],
            "registry_reason": reg.get("reason"),
            "per_door": [], "subject": [],
            "unmeasured": surface["unmeasured"] + (
                [] if reg["state"] != UNMEASURED
                else [{"cli": registry_rel, "reason": reg["reason"]}]),
            "unregistered_reach": [],
            "registered_probes": len(reg.get("probes", {})),
            "verdict": UNMEASURED,
        }

    reach = probe_reach(reg, doors, hops, cli_names)
    registered_fns = set(reg["probes"].values())
    probe_of_fn: dict[str, list[str]] = {}
    for probe_name, fn_name in reg["probes"].items():
        probe_of_fn.setdefault(fn_name, []).append(probe_name)

    # Дверь ДОСТИГНУТА, если ЗАРЕГИСТРИРОВАННАЯ проба назвала её — либо назвала
    # дверь, из которой она достижима по графу зовов САМОГО CLI.
    cli_graph = {k: v & doors for k, v in surface["call_graph"].items()}
    door_reach = {d: _reachable(d, cli_graph) for d in doors}

    hits: dict[str, list[dict]] = {d: [] for d in doors}
    unregistered: list[dict] = []
    for fn_name, found in reach["effective"].items():
        if not found:
            continue
        registered = fn_name in registered_fns
        for named_door, hop_path in found.items():
            entries = [(named_door, [])] + [
                (far, path[1:]) for far, path in door_reach[named_door].items()
            ]
            for target, tail in entries:
                rec = {
                    "probe": sorted(probe_of_fn.get(fn_name, [])) or None,
                    "function": fn_name,
                    "named": named_door,
                    "hop_path": hop_path,
                    "cli_path": [named_door] + tail,
                }
                if registered:
                    hits[target].append(rec)
                elif target == named_door:
                    unregistered.append({**rec, "door": target})

    # ТРЕТИЙ РОД: какие CLI поднимают ЗАРЕГИСТРИРОВАННЫЕ пробы целиком.
    cli_runners: dict[str, list[str]] = {}
    for fn_name, ran in reach["runs"].items():
        if fn_name not in registered_fns:
            continue
        for cli in ran:
            cli_runners.setdefault(cli, []).extend(
                sorted(probe_of_fn.get(fn_name, [])) or [fn_name])

    per_door, subject, cli_wide = [], [], []
    for name in sorted(doors):
        got = hits[name]
        on_cli = surface["doors"][name]["clis"]
        runners = sorted({p for cli in on_cli for p in cli_runners.get(cli, ())})
        if got:
            state = NAMED
        elif runners:
            state = CLI_WIDE
        else:
            state = UNPROBED
        entry = {
            "door": name,
            "clis": on_cli,
            "main_path": surface["doors"][name]["path"],
            "state": state,
            "by": got,
            "cli_runners": runners,
        }
        per_door.append(entry)
        if state == UNPROBED:
            subject.append(name)
        elif state == CLI_WIDE:
            cli_wide.append(name)

    unmeasured = list(surface["unmeasured"])
    for item in reg.get("opaque", []):
        unmeasured.append({"cli": registry_rel,
                           "reason": f"запись реестра `{item['probe']}`: {item['reason']}"})

    return {
        "repo_root": str(repo_root), "clis": list(cli_names), "registry": registry_rel,
        "door_prefixes": list(prefixes), "hops": hops,
        "surface": surface, "registry_state": reg["state"], "registry_reason": None,
        "registered_probes": len(reg["probes"]),
        "per_door": per_door, "subject": subject, "cli_wide": cli_wide,
        "unregistered_reach": unregistered,
        "unmeasured": unmeasured,
        "verdict": UNPROBED if subject else (
            UNMEASURED if (cli_wide or unmeasured) else NAMED),
    }


def verdict_exit_code(result: dict) -> int:
    """0 — предмет ПУСТ и НЕ ИЗМЕРЕНО нет · 1 — находки · 2 — НЕ ИЗМЕРЕНО.

    «Пусто» при непустом «не измерено» выдало бы неизвестное за ноль (инв. #17),
    поэтому ноль требует ОБОИХ условий.
    """
    if result["registry_state"] == UNMEASURED or not result["per_door"]:
        return EXIT_UNMEASURED
    if result["subject"]:
        return EXIT_FINDINGS
    if result.get("cli_wide") or result["unmeasured"]:
        return EXIT_UNMEASURED
    return EXIT_EMPTY


# ─────────────────────────── печать ───────────────────────────────────────────

def render(result: dict) -> str:
    out: list[str] = []
    out.append(f"ДВЕРЬ ДОСТАВКИ БЕЗ ПРОБЫ В `{REGISTRY_NAME}` — перепись ADR-1245")
    out.append(f"  дерево: {result['repo_root']}  (ВЫБОР НАПЕЧАТАН, не угадан)")
    out.append(f"  CLI: {', '.join(result['clis'])} · реестр: {result['registry']}"
               f" · хопов: {result['hops']}")
    out.append(f"  семья имён (ВХОД, не константа): {', '.join(result['door_prefixes'])}")

    if result["registry_state"] == UNMEASURED:
        out.append(f"  🚨 НЕ ИЗМЕРЕНО: {result['registry_reason']}")
        return "\n".join(out)

    for cli in result["surface"]["per_cli"]:
        if cli["state"] == UNMEASURED:
            out.append(f"  [НЕ ИЗМЕРЕНО] {cli['cli']}: {cli['reason']}")
        else:
            out.append(f"  {cli['cli']}: функций {cli['functions']}, семьи "
                       f"{cli['family']}, дверей от `main()` {len(cli['doors'])}, "
                       f"объявлено без зова {len(cli['declared_no_caller'])}, "
                       f"ввезено ПЕРЕ-ЭКСПОРТОМ {len(cli.get('reexported', []))} "
                       f"(дверь определена не здесь — это НЕ «дверей нет»)")

    out.append(f"  зарегистрированных проб в реестре: {result['registered_probes']}")
    named = [d for d in result["per_door"] if d["state"] == NAMED]
    out.append(f"  дверей: {len(result['per_door'])} · НАЗВАНА пробой {len(named)} · "
               f"НЕ ИЗМЕРЕНО (только путь CLI) {len(result.get('cli_wide', []))} · "
               f"ПРЕДМЕТ {len(result['subject'])}")

    for d in result["per_door"]:
        if d["state"] != NAMED:
            continue
        best = min(d["by"], key=lambda r: (len(r["cli_path"]), len(r["hop_path"])))
        chain = " → ".join(best["cli_path"])
        probe = (best["probe"] or ["<не в реестре>"])[0]
        hop = "" if len(best["hop_path"]) < 2 else f" (через {best['hop_path'][1]})"
        out.append(f"  ✅ {d['door']} ← проба `{probe}`{hop}: {chain}")

    for d in result["per_door"]:
        if d["state"] != CLI_WIDE:
            continue
        runners = ", ".join(f"`{p}`" for p in d["cli_runners"][:3])
        more = "" if len(d["cli_runners"]) <= 3 else f" и ещё {len(d['cli_runners']) - 3}"
        out.append(f"  ❔ НЕ ИЗМЕРЕНО {d['door']}: ни одна проба её НЕ НАЗЫВАЕТ, но "
                   f"путь `main()` поднимают {runners}{more} — РАЗЛИЧАЮТ ли они эту "
                   f"дверь, отвечает только мутация, и прибор её НЕ ДЕЛАЕТ")

    for name in result["subject"]:
        out.append(f"  🚨 ПРЕДМЕТ {name}: ни одна ЗАРЕГИСТРИРОВАННАЯ проба её не "
                   f"достигает НИ ОДНОЙ формой — исход двери в такте цикла не меряется")

    orphans = result["surface"]["declared_no_caller"]
    if orphans:
        names = ", ".join(sorted({o["door"] for o in orphans}))
        out.append(f"  ⬜ семьи, но НЕ от `main()`: {len(orphans)} ({names}) — "
                   f"измеренный пустой набор зовущих, не находка")

    if result["unregistered_reach"]:
        rows = sorted({(r["door"], r["function"]) for r in result["unregistered_reach"]})
        out.append(f"  ⚠️ проба НАПИСАНА, но в реестре её НЕТ: {len(rows)} — шаг "
                   f"0-офис её не читает, покрытием не считается")
        for door, fn in rows[:10]:
            out.append(f"       {door} ← {fn}")

    for item in result["unmeasured"]:
        out.append(f"  [НЕ ИЗМЕРЕНО] {item['cli']}: {item['reason']}")

    lo = len(result["subject"])
    hi = lo + len(result.get("cli_wide", []))
    if hi > lo:
        out.append(f"  ВИЛКА: предмет НЕ МЕНЬШЕ {lo} и НЕ БОЛЬШЕ {hi} — одно число "
                   f"вместо вилки выдало бы неизвестное за ноль либо за находку")
    elif not result["unmeasured"]:
        out.append("  ✅ ИЗМЕРЕННЫЙ ноль: каждая дверь от `main()` НАЗВАНА "
                   "зарегистрированной пробой")

    out.append(f"  граница ОХВАТА: хопов {result['hops']} — делегирование глубже "
               f"прибору НЕ ВИДНО, и нулём это не считается")
    out.append("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/, ни "
               "risk-логики, ни самих дверей —")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Перепись «у какой двери доставки НЕТ пробы в PROBES» (ADR-1245)")
    ap.add_argument("--repo-root", default=None,
                    help="корень дерева; умолчание — дерево ЗАПУЩЕННОГО прибора "
                         "(ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--cli", action="append", default=None,
                    help=f"CLI доставки; умолчание {', '.join(DEFAULT_CLIS)}. "
                         f"Охват — ВХОД, не константа")
    ap.add_argument("--registry", default=DEFAULT_REGISTRY,
                    help="модуль с реестром PROBES")
    ap.add_argument("--door-prefix", action="append", default=None,
                    help=f"семья имён дверей; умолчание {', '.join(DEFAULT_DOOR_PREFIXES)}")
    ap.add_argument("--hops", type=int, default=1,
                    help="сколько звеньев помощников проходить от тела пробы (умолчание 1)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve() if args.repo_root \
        else Path(__file__).resolve().parents[1]
    clis = args.cli or list(DEFAULT_CLIS)
    prefixes = tuple(args.door_prefix or DEFAULT_DOOR_PREFIXES)

    result = census(root, clis, args.registry, prefixes, args.hops)
    code = verdict_exit_code(result)
    result["exit_code"] = code

    if args.json:
        payload = {k: v for k, v in result.items() if k != "surface"}
        payload["surface"] = {k: v for k, v in result["surface"].items()
                              if k not in ("call_graph",)}
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    else:
        print(render(result))
    return code


if __name__ == "__main__":
    sys.exit(main())
