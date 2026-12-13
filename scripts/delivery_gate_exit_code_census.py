#!/usr/bin/env python3
"""Перепись «сколько у доставки ГЕЙТОВ, если спрашивать КОДОМ ОТКАЗА» (ADR-1251).

Перепись ADR-1245 отвечает на вопрос «у какой двери доставки нет пробы в `PROBES`»,
и ключом двери у неё служит **СЕМЬЯ ИМЁН** (`enforce_delivery_`, `pin_delivery_`,
`resolve_delivery_`). Семья — ВХОД, а не константа, и это верно; неверно другое:
**имя не есть свойство гейта.** Гейт доставки — это функция, из-за которой пушер
ОТКАЗЫВАЕТ доставить набор, и как её зовут, зависит от того, кто её писал.

Замер 2026-12-12 (цикл #1419, живой `origin/main` `19509aac2`, оба CLI доставки):

| ось | дверей | ПРЕДМЕТ (вилка) |
|---|---|---|
| семья имён по умолчанию (ADR-1245) | **13** | 0…1 |
| семья имён, расширенная до `enforce_` | 17 | 0…5 |
| **код отказа (эта перепись)** | **измеряется ниже** | — |

`publication_gate_verdict` (коды 3 и 13) не попадает НИ В ОДНУ семью имён
`*_delivery_*`/`enforce_*` — то есть расширением префикса этот класс не
закрывается в принципе. Страж перезаписи (код 4), сверка доставленного (код 6) и
сайтовый owner-gate (код 3, внешний скрипт) не имеют своей функции в пушере вовсе:
первые два приходят исключениями из `batch_push`, третий — подпроцессом.

**Ось этой переписи — КОД ВОЗВРАТА, которым пушер отказывает.** Он объявлен в
самом пушере константой либо литералом, он печатается читателю отказа, и он
обязан быть различим у каждого гейта (`ADR-871`: «ДВЕРЬ ОТКАЗАЛА» и «ДВЕРЬ НЕ
ОТВЕТИЛА» делили один код, и отказ называл причиной ту, которой дверь не
говорила). Поэтому код отказа есть то, что у гейта ЕСТЬ по построению, а имя —
то, что у него может быть любым.

**Чего перепись НЕ делает.** Она не судит, ВЕРНО ли гейт отказывает, и не
отвечает, РАЗЛИЧАЕТ ли его проба — на второе отвечает только мутация
(`scripts/delivery_door_mutation_probe.py`, ADR-1246), и поэтому «проба
поднимает путь CLI, но гейта не называет» остаётся здесь ТРЕТЬИМ ИСХОДОМ, а не
находкой: выдать его за находку значило бы ЗАВЫСИТЬ предмет (ось ADR-1242).

Двери разбора реестра проб НЕ КОПИРУЮТСЯ: `registry_probes` и `probe_reach`
ввозятся из `scripts/delivery_door_probe_census.py`. Разойдись копия с
оригиналом — перепись считала бы названными ровно те гейты, из-за которых
понадобилась.

Коды возврата САМОЙ переписи: 0 — предмет пуст · 1 — находки названы ·
2 — НЕ ИЗМЕРЕНО с названной причиной (fail-CLOSED).
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Iterable, Sequence

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

# ЕДИНСТВЕННАЯ дверь разбора реестра проб — ввезена, не скопирована (ADR-1245).
from delivery_door_probe_census import (  # noqa: E402
    DEFAULT_CLIS,
    DEFAULT_DOOR_PREFIXES,
    DEFAULT_REGISTRY,
    door_surface,
    probe_reach,
    registry_probes,
)

#: Коды возврата пушера, которые НЕ являются суждением о доставляемом наборе.
#: Это ВХОД, а не зашитая константа: читатель вправе расширить или сузить его,
#: и выбор ПЕЧАТАЕТСЯ. Молча выбросить код значило бы уменьшить знаменатель
#: тем же способом, каким его уменьшает семья имён.
DEFAULT_NON_GATE_CODES: tuple[int, ...] = (0, 1, 2)

#: Почему каждый из них не гейт — причина обязана быть НАЗВАНА, «и так понятно»
#: причиной не является.
NON_GATE_REASONS = {
    0: "успех доставки",
    1: "общий сбой доставки (HTTP, сеть) — не суждение о наборе",
    2: "ключ доставки не добыт — не суждение о наборе",
}

NAMED = "named"
CLI_WIDE = "cli_wide"
#: Имя гейта лишь УПОМЯНУТО пробой строкой-литералом. Это ТРЕТИЙ РОД улики
#: (`delivery_door_probe_census._cli_literals`), и его собственная докстрина
#: объявляет грубость безопасной ровно потому, что «лишнее совпадение уводит
#: дверь в НЕ ИЗМЕРЕНО». У ВНЕШНЕГО гейта эта же улика до ADR-1257 поднималась
#: до `NAMED`, то есть грубость начинала ошибаться в сторону «ЧИСТО» —
#: противоположную той, для которой она объявлена безопасной. Род отдельный,
#: в покрытие НЕ идёт, в вилку идёт (её схлопывает мутация, ADR-1246).
LITERAL_ONLY = "literal_only"
UNPROBED = "unprobed"
UNMEASURED = "unmeasured"

EXIT_EMPTY = 0
EXIT_FINDINGS = 1
EXIT_UNMEASURED = 2


# ─────────────────────────── разбор ───────────────────────────────────────────

def _parse(path: Path) -> tuple[ast.Module | None, str | None]:
    """Разобрать файл. Нечитаемый файл — НЕ ИЗМЕРЕНО с причиной, а не пустота."""
    try:
        src = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"{path} не прочитан: {exc}"
    try:
        return ast.parse(src), None
    except SyntaxError as exc:
        return None, f"{path} не разбирается: {exc}"


def _module_function_names(tree: ast.Module) -> set[str]:
    return {n.name for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _module_alias_sources(tree: ast.Module) -> dict[str, str]:
    """Псевдоним модуля → ФАЙЛ, из которого он загружен `spec_from_file_location`.

    Форма ввоза у batch-CLI именно такая, и это не экзотика, а объявленный способ
    держать ОДНУ реализацию доставки на два CLI: `sys.path` в launchd-окружении
    не гарантирован, поэтому канонический модуль грузится по явному пути.
    """
    out: dict[str, str] = {}
    spec_of: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        value = node.value
        if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)):
            continue
        if value.func.attr == "spec_from_file_location":
            lits = _script_literals([value])
            if lits:
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        spec_of[t.id] = lits[0]
        elif value.func.attr == "module_from_spec":
            named = None
            for arg in value.args:
                if isinstance(arg, ast.Name) and arg.id in spec_of:
                    named = spec_of[arg.id]
            if named:
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        out[t.id] = named
    return out


def _imported_names(tree: ast.Module) -> dict[str, tuple[str, str]]:
    """ЛОКАЛЬНОЕ имя → (файл-источник, имя В ИСТОЧНИКЕ). Форм ввоза ТРИ.

    Без этой двери batch-CLI выглядит дверью без единого гейта: он сам в шапке
    объясняет, что «реализация доставки у обоих CLI ОДНА», и ввозит и гейты, и
    коды возврата. Читатель, знающий только определения ЭТОГО модуля, ответил бы
    «кто отказал, НЕ ИЗМЕРЕНО» о 32 площадках из 37 — честно по своей мерке и
    мимо по предмету.

    Формы:
      1. `from X import name` — точечный модуль;
      2. `from X import name as alias`;
      3. `name = <псевдоним модуля>.name`, где псевдоним загружен
         `importlib.util.spec_from_file_location` по ФАЙЛУ. Именно так ввозит
         batch-CLI, и читатель, знающий только форму 1, его не видит ВОВСЕ —
         ровно тот дефект, против которого написана вся эта перепись: мерка,
         отвечающая на свой вопрос, выданная за ответ на нужный.
    """
    out: dict[str, tuple[str, str]] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module:
            path = stmt.module.replace(".", "/") + ".py"
            for alias in stmt.names:
                out[alias.asname or alias.name] = (path, alias.name)

    aliases = _module_alias_sources(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        value = node.value
        if not (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name)):
            continue
        source = aliases.get(value.value.id)
        if source is None:
            continue
        for t in node.targets:
            if isinstance(t, ast.Name):
                # Ключ — ЛОКАЛЬНОЕ имя, значение несёт имя В ИСТОЧНИКЕ:
                # переименование при ввозе (`local = mod.other`) иначе
                # разрешалось бы не туда и молча.
                out[t.id] = (source, value.attr)
    return out


def _parents(root: ast.AST) -> dict[int, ast.AST]:
    """Связь «ребёнок → родитель» по id узла: нужна, чтобы подниматься от
    площадки отказа к объемлющему `except`/`if`."""
    link: dict[int, ast.AST] = {}
    for node in ast.walk(root):
        for child in ast.iter_child_nodes(node):
            link[id(child)] = node
    return link


def _exit_code(node: ast.Call, consts: dict[str, int]) -> tuple[int | None, str]:
    """Код возврата площадки отказа: литерал либо ИМЕНОВАННАЯ константа модуля.

    Имя, значения которого в модуле нет, — третий исход: его нельзя считать
    ни кодом, ни отсутствием кода.
    """
    if not node.args:
        return None, "`sys.exit()` без аргумента — код не объявлен"
    arg = node.args[0]
    if isinstance(arg, ast.Constant) and isinstance(arg.value, int):
        return arg.value, "литерал"
    if isinstance(arg, ast.Name):
        if arg.id in consts:
            return consts[arg.id], f"константа `{arg.id}`"
        return None, f"имя `{arg.id}` не разрешилось в целое значение в модуле"
    return None, f"код задан выражением `{ast.unparse(arg)}` — значение не читается"


def _int_constants(tree: ast.Module) -> dict[str, int]:
    """Целые константы уровня модуля: `NAME = 7` и `NAME: int = 7`."""
    out: dict[str, int] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            targets, value = stmt.targets, stmt.value
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
            targets, value = [stmt.target], stmt.value
        else:
            continue
        if isinstance(value, ast.Constant) and isinstance(value.value, int):
            for t in targets:
                if isinstance(t, ast.Name):
                    out[t.id] = value.value
    return out


def _calls_in(body: Iterable[ast.AST], known: set[str]) -> list[str]:
    """Имена функций МОДУЛЯ, которые зовёт этот блок. Порядок — исходный."""
    found: list[str] = []
    for stmt in body:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in known and node.func.id not in found:
                    found.append(node.func.id)
    return found


def _script_literals(body: Iterable[ast.AST]) -> list[str]:
    """Литералы вида `...py`, названные в этом блоке: внешний гейт-подпроцесс."""
    found: list[str] = []
    for stmt in body:
        for node in ast.walk(stmt):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and node.value.endswith(".py") and node.value not in found):
                found.append(node.value)
    return found


def _bindings(fn: ast.AST, known: set[str]) -> dict[str, str]:
    """Переменная → имя функции модуля, чьим вызовом она получила значение.

    Контейнером привязка НЕ считается (дословно урок `_injected_clock`): значение
    обязано ПРОИСХОДИТЬ от зова, а не просто лежать рядом с ним.
    """
    out: dict[str, str] = {}
    for node in ast.walk(fn):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        value = node.value
        if value is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
            if value.func.id in known:
                for t in targets:
                    if isinstance(t, ast.Name):
                        out[t.id] = value.func.id
        elif (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Call)
              and isinstance(value.value.func, ast.Name)
              and value.value.func.id in known):
            for t in targets:
                if isinstance(t, ast.Name):
                    out[t.id] = value.value.func.id
    return out


def _subprocess_script_bindings(fn: ast.AST) -> dict[str, str]:
    """Переменная → внешний скрипт, чей КОД ВОЗВРАТА она несёт.

    Форма `_rc = subprocess.run([... , _guard, ...]).returncode`, где `_guard`
    собран из литерала `<name>.py`. Без этой формы сайтовый owner-gate и ему
    подобные остались бы «НЕ ИЗМЕРЕНО», то есть внешний гейт был бы неотличим
    от неразобранной площадки.
    """
    script_of: dict[str, str] = {}
    for node in ast.walk(fn):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        value = node.value
        if value is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        lits = _script_literals([value])
        if lits:
            for t in targets:
                if isinstance(t, ast.Name):
                    script_of[t.id] = lits[0]
    out: dict[str, str] = {}
    for node in ast.walk(fn):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        value = node.value
        if value is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not (isinstance(value, ast.Attribute) and value.attr == "returncode"):
            continue
        named: str | None = None
        for inner in ast.walk(value):
            if isinstance(inner, ast.Constant) and isinstance(inner.value, str) \
                    and inner.value.endswith(".py"):
                named = inner.value
                break
            if isinstance(inner, ast.Name) and inner.id in script_of:
                named = script_of[inner.id]
                break
        if named is None:
            continue
        for t in targets:
            if isinstance(t, ast.Name):
                out[t.id] = named
    return out


def _names_in(node: ast.AST) -> list[str]:
    return [n.id for n in ast.walk(node) if isinstance(n, ast.Name)]


def _resolve_gate(site: ast.Call, link: dict[int, ast.AST], main_fn: ast.AST,
                  known: set[str]) -> dict:
    """Кто ОТКАЗАЛ на этой площадке: функция модуля, внешний скрипт либо НЕ ИЗМЕРЕНО.

    Четыре формы, и четвёртая — именно третий исход, а не пустота:
      A. площадка внутри `except` ⇒ гейт зовётся в теле СВОЕГО `try`;
      B. площадка внутри `if`, чей тест читает значение, ПРОИСХОДЯЩЕЕ от зова;
      C. то же, но значение несёт код возврата внешнего скрипта-гейта;
      D. разобрать не вышло ⇒ `unmeasured` с НАЗВАННОЙ причиной.
    """
    bindings = _bindings(main_fn, known)
    scripts = _subprocess_script_bindings(main_fn)

    cur: ast.AST | None = site
    while cur is not None:
        parent = link.get(id(cur))
        if parent is None:
            break
        if isinstance(parent, ast.ExceptHandler):
            owner = link.get(id(parent))
            if isinstance(owner, ast.Try):
                calls = _calls_in(owner.body, known)
                exc = ast.unparse(parent.type) if parent.type is not None else "<bare>"
                if len(calls) == 1:
                    return {"kind": "function", "gate": calls[0], "exc": exc,
                            "form": "A", "detail": f"except {exc}"}
                if len(calls) > 1:
                    return {"kind": "function", "gate": calls[0], "exc": exc,
                            "form": "A", "detail": f"except {exc}; в теле `try` "
                                                   f"зовов несколько: {calls}",
                            "ambiguous": calls}
                return {"kind": UNMEASURED, "gate": None, "exc": exc, "form": "A",
                        "detail": f"тело `try` при `except {exc}` не зовёт ни одной "
                                  f"функции модуля — кто отказал, НЕ ИЗМЕРЕНО"}
        if isinstance(parent, ast.If):
            test = parent.test
            for name in _names_in(test):
                if name in scripts:
                    return {"kind": "external", "gate": scripts[name], "form": "C",
                            "detail": f"код возврата подпроцесса через `{name}`"}
            for name in _names_in(test):
                if name in bindings:
                    return {"kind": "function", "gate": bindings[name], "form": "B",
                            "detail": f"тест читает `{name}`, значение от зова"}
            direct = _calls_in([test], known)
            if len(direct) == 1:
                return {"kind": "function", "gate": direct[0], "form": "B",
                        "detail": "зов прямо в тесте `if`"}
            lits = _script_literals([parent.test])
            if len(lits) == 1:
                return {"kind": "external", "gate": lits[0], "form": "C",
                        "detail": "скрипт назван литералом в тесте"}
        cur = parent

    return {"kind": UNMEASURED, "gate": None, "form": "D",
            "detail": "площадка отказа не лежит ни в `except`, ни в `if`, чей тест "
                      "происходит от зова — кто отказал, НЕ ИЗМЕРЕНО"}


def _resolved_environment(tree: ast.Module, cli_path: Path,
                          repo_root: Path) -> tuple[dict[str, int], set[str], list[str]]:
    """Коды и имена функций, видимые этому CLI: СВОИ плюс ОБЪЯВЛЕННО ВВЕЗЕННЫЕ.

    Возвращает (константы, имена функций, причины НЕ ИЗМЕРЕНО по импортам).
    Модуль, объявленный импортом и не найденный на диске, — третий исход с
    НАЗВАННОЙ причиной: считать его пустым значило бы выдать «не прочитали» за
    «там ничего нет».
    """
    consts = _int_constants(tree)
    known = _module_function_names(tree)
    why: list[str] = []

    imported = _imported_names(tree)
    for source in sorted({src for src, _ in imported.values()}):
        candidate = repo_root / source
        if not candidate.is_file():
            candidate = cli_path.parent / Path(source).name
        if not candidate.is_file():
            # Чужой/стандартный модуль — не предмет: гейты доставки живут в репо.
            continue
        sub_tree, sub_why = _parse(candidate)
        if sub_tree is None:
            why.append(f"{cli_path.name} ввозит из `{source}`, но {sub_why}")
            continue
        sub_consts = _int_constants(sub_tree)
        sub_funcs = _module_function_names(sub_tree)
        for local, (src, origin) in imported.items():
            if src != source:
                continue
            if origin in sub_consts and local not in consts:
                consts[local] = sub_consts[origin]
            if origin in sub_funcs:
                known.add(local)
    return consts, known, why


def refusal_sites(cli_path: Path, non_gate_codes: Sequence[int],
                  repo_root: Path | None = None) -> dict:
    """Площадки отказа в `main()` этого CLI, с кодом и ИМЕНЕМ отказавшего.

    Площадка с кодом из `non_gate_codes` остаётся в выдаче родом `not_a_gate`:
    молча выброшенная площадка неотличима от неразобранной.
    """
    tree, why = _parse(cli_path)
    if tree is None:
        return {"state": UNMEASURED, "reason": why, "sites": []}

    mains = [n for n in tree.body
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
             and n.name == "main"]
    if not mains:
        return {"state": UNMEASURED,
                "reason": f"{cli_path.name}: функции `main()` нет — где отказывает "
                          f"доставка, НЕИЗВЕСТНО (fail-CLOSED)",
                "sites": []}

    main_fn = mains[0]
    root = repo_root or cli_path.parent
    consts, known, import_why = _resolved_environment(tree, cli_path, root)
    link = _parents(main_fn)

    sites: list[dict] = []
    for node in ast.walk(main_fn):
        if not isinstance(node, ast.Call):
            continue
        if not (isinstance(node.func, ast.Attribute) and node.func.attr == "exit"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "sys"):
            continue
        code, how = _exit_code(node, consts)
        entry = {"line": node.lineno, "code": code, "code_source": how,
                 "cli": cli_path.name}
        if code is None:
            entry.update({"role": UNMEASURED, "gate": None,
                          "detail": f"код возврата не прочитан: {how}"})
            sites.append(entry)
            continue
        if code in non_gate_codes:
            entry.update({"role": "not_a_gate", "gate": None,
                          "detail": NON_GATE_REASONS.get(code, "объявлен не гейтом")})
            sites.append(entry)
            continue
        resolved = _resolve_gate(node, link, main_fn, known)
        entry.update({"role": "gate" if resolved["kind"] != UNMEASURED else UNMEASURED,
                      "gate": resolved["gate"], "gate_kind": resolved["kind"],
                      "form": resolved["form"], "detail": resolved["detail"],
                      "exc": resolved.get("exc")})
        if resolved.get("ambiguous"):
            entry["ambiguous"] = resolved["ambiguous"]
        sites.append(entry)

    return {"state": "measured", "reason": None, "sites": sites,
            "import_unmeasured": import_why,
            "main_span": [main_fn.lineno, main_fn.end_lineno]}


# ─────────────────────────── перепись ─────────────────────────────────────────

def census(repo_root: Path, cli_names: Sequence[str], registry_rel: str,
           non_gate_codes: Sequence[int], hops: int,
           name_prefixes: Sequence[str] = DEFAULT_DOOR_PREFIXES) -> dict:
    """Гейты доставки по оси КОДА ОТКАЗА, и что о них говорит ось ИМЕНИ."""
    unmeasured: list[str] = []
    sites: list[dict] = []
    cli_paths = [repo_root / n for n in cli_names]

    for path in cli_paths:
        part = refusal_sites(path, non_gate_codes, repo_root)
        if part["state"] == UNMEASURED:
            unmeasured.append(part["reason"])
            continue
        unmeasured.extend(part.get("import_unmeasured", ()))
        sites.extend(part["sites"])

    # гейт → коды, которыми он отказывает, и площадки
    gates: dict[tuple[str, str], dict] = {}
    for s in sites:
        if s["role"] != "gate":
            continue
        key = (s["gate_kind"], s["gate"])
        slot = gates.setdefault(key, {"kind": s["gate_kind"], "gate": s["gate"],
                                      "codes": [], "lines": [], "clis": [],
                                      "forms": [], "excs": []})
        if s["code"] not in slot["codes"]:
            slot["codes"].append(s["code"])
        slot["lines"].append(s["line"])
        if s["cli"] not in slot["clis"]:
            slot["clis"].append(s["cli"])
        if s["form"] not in slot["forms"]:
            slot["forms"].append(s["form"])
        if s.get("exc") and s["exc"] not in slot["excs"]:
            slot["excs"].append(s["exc"])

    registry_path = repo_root / registry_rel
    registry = registry_probes(registry_path)
    if registry["state"] == UNMEASURED:
        unmeasured.append(f"реестр проб: {registry['reason']}")

    func_gates = {g["gate"] for g in gates.values() if g["kind"] == "function"}
    ext_gates = {g["gate"] for g in gates.values() if g["kind"] == "external"}

    reach = {"effective": {}, "runs": {}}
    reach_ext = {"effective": {}}
    if registry["state"] != UNMEASURED:
        reach = probe_reach(registry, set(func_gates), hops, list(cli_names))
        reach_ext = probe_reach(registry, set(ext_gates), hops, list(ext_gates))

    probes_of: dict[str, list[str]] = {}
    #: Отдельная книга для ТРЕТЬЕГО РОДА улики: имя гейта УПОМЯНУТО литералом.
    #: Слить её с `probes_of` (как было до ADR-1257) значит повысить грубый
    #: детектор до покрытия — и у ВНЕШНЕГО гейта это ошибается в сторону
    #: «ЧИСТО». Замер 2026-12-12: `delivery_door_fork_collapses_by_mutation`
    #: (приёмка мутационного прибора ADR-1246) упоминает
    #: `scripts/check_owner_gate.py` в своей МУТАЦИОННОЙ СПЕЦИФИКАЦИИ, и этого
    #: хватало, чтобы внешний owner-gate — предмет №2 границы ADR-285 — читался
    #: `✅ НАЗВАН пробой`. Тот же прогон прибора при этом докладывал, что эта
    #: проба НЕ ЧИТАЕТ мерного дерева ВООБЩЕ, а #1425 мутацией намерил дверь
    #: ПРЕДМЕТОМ: прибор обелял свой же предмет тем, что взял его в спецификацию.
    mentions_of: dict[str, list[str]] = {}
    for probe, fn in registry.get("probes", {}).items():
        for gate in reach["effective"].get(fn, {}):
            probes_of.setdefault(gate, []).append(probe)
        for gate in reach_ext["effective"].get(fn, {}):
            probes_of.setdefault(gate, []).append(probe)
        for gate in reach_ext.get("runs", {}).get(fn, ()):
            mentions_of.setdefault(gate, []).append(probe)

    cli_raisers: list[str] = []
    for probe, fn in registry.get("probes", {}).items():
        if reach.get("runs", {}).get(fn):
            cli_raisers.append(probe)

    rows: list[dict] = []
    for key in sorted(gates, key=lambda k: (k[0], k[1] or "")):
        slot = gates[key]
        named = sorted(set(probes_of.get(slot["gate"], ())))
        mentions = sorted(set(mentions_of.get(slot["gate"], ())))
        #: ГРАНИЦА ОСИ — ИСПОЛНЯЕТСЯ, а не только объявляется (ADR-1258).
        #: Сильная улика покрытия у `_named_targets` — ИМЯ (`ast.Name`/
        #: `ast.Attribute`); строковую константу она принимает лишь АРГУМЕНТОМ
        #: зова, как измеренную форму `getattr(mod, "<дверь>")`. Имя ВНЕШНЕГО
        #: гейта — имя ФАЙЛА, оно содержит точку и идентификатором Python не
        #: является НИКОГДА, поэтому совпасть по имени не может ни при какой
        #: пробе: любое попадание пришло из строкового литерала, то есть это
        #: ТРЕТИЙ РОД улики. До ADR-1258 эту невозможность отчёт ОБЪЯВЛЯЛ строкой
        #: «граница ОСИ» и тут же её нарушал: 13.12 проба, которая гейт
        #: действительно ЗАПУСКАЕТ, подняла его в `НАЗВАН` зовом
        #: `MUTATIONS.get("check_owner_gate.py")` — улика-литерал, к запуску
        #: отношения не имеющая. Цена нарушения ровно та, что у ADR-1257: дверь
        #: уходит из ВИЛКИ, и мутация — ЕДИНСТВЕННОЕ, что её покрытие мерит, —
        #: больше не делается вовсе. Поэтому род понижается, а не верится на
        #: слово; условие проверяется ЗАМЕРОМ имени, а не родом строки.
        #: Переносить `named` в `mentions` НЕ НАДО, и это ИЗМЕРЕНО, а не опущено:
        #: `_cli_literals` обходит ВСЕ нестроковые-докстринг константы с проверкой
        #: ВХОЖДЕНИЯ, а строковая ветка `_named_targets` — лишь константы-АРГУМЕНТЫ
        #: зова с проверкой РАВЕНСТВА; равенство влечёт вхождение, аргументы зова
        #: суть подмножество всех констант, докстринги обе пропускают одной дверью.
        #: Значит `named ⊆ mentions` по построению, и объединение было ИЗБЫТОЧНЫМ
        #: ГЕЙТОМ: мутация, снявшая его, пережила весь набор, и НИ ОДНА сцена её не
        #: закроет (урок ADR-1237 — такой гейт СНИМАЮТ, равенство ИЗМЕРЯЮТ; замер
        #: 13.12 на живом реестре: функций с непустым `named` 1, нарушений
        #: включения 0). Держат равенство две проверки, называющие ИСТОЧНИК улики:
        #: сузься `_cli_literals` — покраснеют обе.
        if named and not str(slot["gate"]).isidentifier():
            named = []
        if named:
            verdict = NAMED
        elif not cli_raisers:
            # Вилку схлопывать нечем: путь `main()` не поднимает ни одна проба,
            # и УПОМИНАНИЕ имени этого не меняет — предмет остаётся предметом.
            verdict = UNPROBED
        elif mentions:
            verdict = LITERAL_ONLY
        else:
            verdict = CLI_WIDE
        rows.append({**slot, "verdict": verdict, "probes": named,
                     "mentions": mentions, "codes": sorted(slot["codes"])})

    # ─── ось ИМЕНИ: что увидела бы перепись ADR-1245 на этих же байтах ────────
    name_axis = door_surface(cli_paths, tuple(name_prefixes))
    name_doors = set(name_axis.get("doors", ()) or ())
    blind = sorted(g["gate"] for g in rows
                   if g["kind"] == "function" and g["gate"] not in name_doors)
    blind_ext = sorted(g["gate"] for g in rows if g["kind"] == "external")

    subject = [r for r in rows if r["verdict"] == UNPROBED]
    literal_only = [r for r in rows if r["verdict"] == LITERAL_ONLY]
    #: ВИЛКА — объединение двух РОДОВ: «путь поднимают, дверь не названа» и
    #: «имя лишь упомянуто литералом». Оба отвечают на вопрос «РАЗЛИЧАЕТ ли её
    #: проба» одинаково — НЕ ИЗМЕРЕНО, — и схлопывает их одна и та же мутация
    #: (ADR-1246), поэтому прибору отдаётся ОДИН перечень: своя копия вилки
    #: разошлась бы с переписью при первой же правке. Роды при этом остаются
    #: РАЗЛИЧИМЫ — и в строках (`verdict`), и отдельным ключом ниже: слей их, и
    #: починка «улику перестали считать покрытием» читалась бы как нерешённая.
    cli_wide = [r for r in rows if r["verdict"] == CLI_WIDE] + literal_only

    return {
        "repo_root": str(repo_root),
        "clis": list(cli_names),
        "registry": registry_rel,
        "registry_state": registry["state"],
        "non_gate_codes": list(non_gate_codes),
        "hops": hops,
        "name_prefixes": list(name_prefixes),
        "sites": sites,
        "gates": rows,
        "probe_count": len(registry.get("probes", {})),
        "name_axis_doors": sorted(name_doors),
        "blind_to_name_axis": blind,
        "blind_external": blind_ext,
        "subject": [r["gate"] for r in subject],
        "cli_wide": [r["gate"] for r in cli_wide],
        "named_by_literal_only": [r["gate"] for r in literal_only],
        # Пробы, поднимающие путь `main()` целиком. Считались и прежде, но
        # наружу НЕ ВЫХОДИЛИ, и мутационному прибору (ADR-1246) приходилось бы
        # считать их СВОЕЙ копией — разойдись копия с переписью, прибор мерил бы
        # дверь голосами проб, которых перепись не числит поднимающими, и два
        # числа об одном классе расходились бы молча (ADR-1256).
        "cli_raisers": sorted(set(cli_raisers)),
        "unmeasured": unmeasured,
        "unmeasured_sites": [s for s in sites if s["role"] == UNMEASURED],
    }


def verdict_exit_code(result: dict) -> int:
    """0 — предмет пуст · 1 — находки · 2 — НЕ ИЗМЕРЕНО (fail-CLOSED).

    «НЕ ИЗМЕРЕНО» СИЛЬНЕЕ находки: ответ о предмете при нечитаемом входе был бы
    ответом о поверхности, которой прибор не видел.
    """
    if result["unmeasured"] or result["unmeasured_sites"]:
        return EXIT_UNMEASURED
    if result["subject"] or result["blind_to_name_axis"] or result["blind_external"]:
        return EXIT_FINDINGS
    return EXIT_EMPTY


# ─────────────────────────── печать ──────────────────────────────────────────

def render(result: dict) -> str:
    out: list[str] = []
    out.append("ГЕЙТ ДОСТАВКИ ПО ОСИ КОДА ОТКАЗА — перепись ADR-1251")
    out.append(f"  дерево: {result['repo_root']}  (ВЫБОР НАПЕЧАТАН, не угадан)")
    out.append(f"  CLI: {', '.join(result['clis'])} · реестр: {result['registry']} "
               f"· хопов: {result['hops']}")
    codes = ", ".join(f"{c} ({NON_GATE_REASONS.get(c, 'объявлен не гейтом')})"
                      for c in result["non_gate_codes"])
    out.append(f"  коды, объявленные НЕ гейтом (ВХОД, не константа): {codes}")
    out.append(f"  зарегистрированных проб в реестре: {result['probe_count']}")

    sites = result["sites"]
    gate_sites = [s for s in sites if s["role"] == "gate"]
    out.append(f"  площадок отказа в `main()`: {len(sites)} · из них гейт: "
               f"{len(gate_sites)} · объявлено не гейтом: "
               f"{len([s for s in sites if s['role'] == 'not_a_gate'])} · "
               f"НЕ ИЗМЕРЕНО: {len(result['unmeasured_sites'])}")

    rows = result["gates"]
    out.append(f"  ГЕЙТОВ по оси кода отказа: {len(rows)} · "
               f"ось ИМЕНИ ({', '.join(result['name_prefixes'])}) видит "
               f"{len(result['name_axis_doors'])}")
    lit = result.get("named_by_literal_only") or []
    out.append(f"  НАЗВАН пробой {len([r for r in rows if r['verdict'] == NAMED])} · "
               f"НЕ ИЗМЕРЕНО (только путь CLI) "
               f"{len(result['cli_wide']) - len(lit)} · "
               f"НЕ ИЗМЕРЕНО (имя лишь УПОМЯНУТО литералом) {len(lit)} · "
               f"ПРЕДМЕТ {len(result['subject'])}")

    for r in rows:
        codes = ", ".join(str(c) for c in r["codes"])
        label = r["gate"] if r["kind"] == "function" else f"{r['gate']} (внешний)"
        if r.get("excs"):
            # Отказ приходит ИСКЛЮЧЕНИЕМ, и имя исключения называет СТОРОЖА, а
            # разрешение одного хопа называет ЗВАТОГО. Печатать надо оба: иначе
            # «страж перезаписи» читался бы как «batch_push».
            label += f" [{', '.join(r['excs'])}]"
        if r["verdict"] == NAMED:
            out.append(f"  ✅ код {codes} ← {label} ← проба "
                       f"`{'`, `'.join(r['probes'])}`")
        elif r["verdict"] == LITERAL_ONLY:
            out.append(f"  ❔ НЕ ИЗМЕРЕНО код {codes} ← {label}: имя гейта лишь "
                       f"УПОМЯНУТО литералом в пробе "
                       f"`{'`, `'.join(r['mentions'])}` — это ТРЕТИЙ РОД улики, и у "
                       f"внутренней двери тот же род даёт вилку, а не покрытие "
                       f"(ADR-1257); РАЗЛИЧАЕТ ли проба этот гейт, отвечает только "
                       f"мутация (ADR-1246), и перепись её НЕ ДЕЛАЕТ")
        elif r["verdict"] == CLI_WIDE:
            out.append(f"  ❔ НЕ ИЗМЕРЕНО код {codes} ← {label}: ни одна проба её НЕ "
                       f"НАЗЫВАЕТ, но путь `main()` пробы поднимают — РАЗЛИЧАЮТ ли "
                       f"они этот гейт, отвечает только мутация (ADR-1246), и "
                       f"перепись её НЕ ДЕЛАЕТ")
        else:
            out.append(f"  🚨 ПРЕДМЕТ код {codes} ← {label}: пробы нет, и путь CLI "
                       f"не поднимает ни одна")

    if result["blind_to_name_axis"] or result["blind_external"]:
        out.append("")
        out.append("  🚨 НАХОДКА — гейт есть, а ось ИМЕНИ его НЕ ВИДИТ "
                   "(знаменатель переписи ADR-1245 уже этого):")
        for g in result["blind_to_name_axis"]:
            row = next(r for r in rows if r["gate"] == g)
            out.append(f"       {g} — отказывает кодом "
                       f"{', '.join(str(c) for c in row['codes'])}, "
                       f"в семью имён не входит")
        for g in result["blind_external"]:
            row = next(r for r in rows if r["gate"] == g)
            out.append(f"       {g} — ВНЕШНИЙ гейт (подпроцесс), кодом "
                       f"{', '.join(str(c) for c in row['codes'])}: своей функции "
                       f"в пушере нет вовсе, поэтому НИ ОДНА семья имён его не "
                       f"выразит ни при каком префиксе")

    for s in result["unmeasured_sites"]:
        out.append(f"  ❔ НЕ ИЗМЕРЕНО площадка {s['cli']}:{s['line']} — {s['detail']}")
    for why in result["unmeasured"]:
        out.append(f"  ❔ НЕ ИЗМЕРЕНО {why}")

    lo = len(result["subject"])
    hi = lo + len(result["cli_wide"])
    out.append(f"  ВИЛКА: предмет НЕ МЕНЬШЕ {lo} и НЕ БОЛЬШЕ {hi} — одно число "
               f"вместо вилки выдало бы неизвестное за ноль либо за находку")
    multi = [r for r in rows if len(r.get("excs", ())) > 1]
    out.append(f"  граница ОХВАТА: хопов {result['hops']} — делегирование глубже "
               f"прибору НЕ ВИДНО, и нулём это не считается")
    if result["blind_external"]:
        # Сказано ВСЛУХ, потому что иначе читатель ждёт от внешнего гейта `✅`,
        # которого эта ось выдать не может: сильная улика покрытия — ИМЯ ФУНКЦИИ
        # гейта в теле пробы, а у внешнего скрипта функции в пушере нет вовсе.
        out.append(f"  граница ОСИ (ИСПОЛНЯЕТСЯ, ADR-1258): внешний гейт "
                   f"({', '.join(result['blind_external'])}) по этой оси НЕ МОЖЕТ "
                   f"получить `НАЗВАН` ни при какой пробе — сильная улика покрытия "
                   f"есть ИМЯ ФУНКЦИИ в теле пробы, а имя внешнего гейта есть имя "
                   f"ФАЙЛА и идентификатором Python не является; совпадение по нему "
                   f"приходит ТОЛЬКО из строкового литерала и понижается до третьего "
                   f"рода. Его вилку схлопывает ТОЛЬКО мутация (ADR-1246/1257), и это "
                   f"не замер его покрытия")
    out.append(f"  ЧИСЛО ГЕЙТОВ — НИЖНЯЯ граница: отказ приходит ИСКЛЮЧЕНИЕМ, и "
               f"разрешение одного хопа называет ЗВАТОГО, а не сторожа внутри него; "
               f"гейтов с НЕСКОЛЬКИМИ исключениями {len(multi)}"
               + (f" ({', '.join(r['gate'] for r in multi)})" if multi else "")
               + " — каждый из них может быть не одним сторожем, а несколькими")
    out.append("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/, "
               "ни risk-логики, ни самих гейтов —")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Перепись «сколько у доставки гейтов по оси КОДА ОТКАЗА» (ADR-1251)")
    ap.add_argument("--repo-root", default=None,
                    help="корень дерева; умолчание — дерево ЗАПУЩЕННОГО прибора "
                         "(ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--cli", action="append", default=None,
                    help="CLI доставки; умолчание push_to_github.py, "
                         "push_to_github_batch.py. Охват — ВХОД, не константа")
    ap.add_argument("--registry", default=DEFAULT_REGISTRY,
                    help="модуль с реестром PROBES")
    ap.add_argument("--non-gate-code", action="append", type=int, default=None,
                    help="код возврата, объявленный НЕ гейтом; умолчание 0, 1, 2")
    ap.add_argument("--door-prefix", action="append", default=None,
                    help="семья имён оси ИМЕНИ (для сравнения знаменателей); "
                         "умолчание — семья ADR-1245")
    ap.add_argument("--hops", type=int, default=1,
                    help="сколько звеньев помощников проходить от тела пробы")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve() if args.repo_root else _HERE.parent
    result = census(root,
                    args.cli or list(DEFAULT_CLIS),
                    args.registry,
                    args.non_gate_code or list(DEFAULT_NON_GATE_CODES),
                    args.hops,
                    tuple(args.door_prefix) if args.door_prefix
                    else DEFAULT_DOOR_PREFIXES)
    rc = verdict_exit_code(result)
    if args.json:
        print(json.dumps({**result, "exit_code": rc}, ensure_ascii=False, indent=2))
    else:
        print(render(result))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
