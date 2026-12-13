#!/usr/bin/env python3
"""Перепись класса «мера читает ВЕРШИНУ origin и НЕ ДОБИРАЕТ ОБЪЕКТ».

Заказ G1218 п. 4 приказа владельца «Portfolio CIO» (первая ветка выбора),
остаток решения **ADR-1261**, последний абзац «Последствия»:

> Население класса «мера, читающая вершину origin, у которой нет шага добора
> объекта» ЗА ПРЕДЕЛАМИ `card_acceptance.PROBES` **НЕ ИЗМЕРЕНО** — нулём это
> не считается.

ЧТО ЗА КЛАСС И ПОЧЕМУ У НЕГО ДВА РАЗНЫХ ВОПРОСА
─────────────────────────────────────────────────────────────────────────────
Вершину `origin/<ветка>` честно спрашивают У СЕРВЕРА (`git ls-remote`): кэш
`refs/remotes/origin/*` отстаёт, а `git fetch` внутри гейта ЗАПРЕЩЁН — он
сдвинул бы ссылку, на которую в том же прогоне опираются соседние гейты
(`.claude/rules/deployment.md` § тринадцатая дверь, п. 4).

Но **«сервер назвал вершину» и «объект этой вершины есть в клоне» — РАЗНЫЕ
наблюдения** (инв. #17). Пуш идёт через GitHub API, поэтому клон, который
отправил коммит, своего коммита НЕ ПОЛУЧАЕТ: `ls-remote` вершину НАЗЫВАЕТ,
`cat-file -e` её ОТРИЦАЕТ. Замер #1430 (ADR-1261): один и тот же код пробы дал
ТРИ вердикта на одних байтах — `not_satisfied` → **`unmeasured`** → `satisfied`
(после `git fetch origin main --deepen=20`).

Мера, которая спросила вершину и пошла читать ПО НЕЙ содержимое (`archive`,
`cat-file blob`, `show`), обязана различать «объекта нет» ОТДЕЛЬНЫМ исходом.
Не различает ⇒ отсутствие объекта попадает в вердикт: либо ложным зелёным
(тише красного, поэтому опаснее), либо выдуманной находкой.

ЧТО ИМЕННО МЕРИТСЯ, И ПОЧЕМУ НЕ ПОДСТРОКОЙ
─────────────────────────────────────────────────────────────────────────────
Литеральное УПОМИНАНИЕ подкоманды не есть её ЗОВ — урок ADR-1257, и он тут
несущий: словари подкоманд живут в `scripts/python_git_ref_provenance.py`
(`UPDATERS`, `MUTATORS`), в `scripts/git_path_coordinate_census.py`
(`NETWORK_SUBCOMMANDS`) и в этом самом файле. Мерка подстрокой нашла бы их все
и **покраснела бы на себе**.

Поэтому предмет опознаётся **AST-зовом**: токен обязан стоять в argv-позиции
РЕАЛЬНОГО вызова — прямым строковым аргументом (`git(root, "rev-list", …)`)
либо элементом списка/кортежа, ПЕРЕДАННОГО в вызов
(`subprocess.run(["git", …, "ls-remote", …])`). Токен во множестве, словаре,
модульной константе или докстринге предметом НЕ является.

РОДЫ (их четыре, и третий во второй не схлопывается)
─────────────────────────────────────────────────────────────────────────────
    ┌─ `door`     вершина берётся КАНОНИЧЕСКОЙ дверью `origin_tip_sha`
    │             (`push_to_github.py`) — она САМА спрашивает `cat-file -e` и
    │             отвечает третьим исходом. НЕ предмет ПО ПОСТРОЕНИЮ.
    ├─ `guarded`  свой `ls-remote` + чтение объекта + проба существования
    │             (`cat-file -e`) ЛИБО шаг добора (`fetch`). НЕ предмет.
    ├─ `tip_only` свой `ls-remote`, и ни одного чтения объекта: мера сверяет
    │             ШЕСТНАДЦАТЕРИЧНЫЕ СТРОКИ, вопрос «а объект есть?» у неё не
    │             возникает вовсе. НАЗВАННЫЙ род, НЕ находка.
    └─ `subject`  свой `ls-remote` + чтение объекта + НИ пробы, НИ добора.

ПОЧЕМУ `subject` — ЭТО ВИЛКА, А НЕ ЧИСЛО ДЕФЕКТОВ
─────────────────────────────────────────────────────────────────────────────
Чтение объекта числится в предмете, если оно есть В ТОМ ЖЕ ФАЙЛЕ, — связь
«именно ЭТОТ sha ушёл именно в ЭТОТ `archive`» потоком данных НЕ меряется, и
выдумывать её значило бы отвечать на вопрос, которого прибор не задавал.
Правило намеренно ГРУБОЕ и ошибается **в сторону находки** (тот же выбор, что у
`test_declared_git_environment.py`). Отсюда и форма ответа: **ВИЛКА
`subject` … `subject + unmeasured`**, а не одно число.

И отдельно: `subject` ≠ дефект. Мера может назвать третий исход НА ОТКАЗЕ
САМОГО ЧТЕНИЯ (`archive` вышел ненулевым ⇒ «НЕ ИЗМЕРЕНО»), и это честная форма
без `cat-file -e`. Прибор отвечает на вопрос «есть ли ШАГ ДОБОРА или ПРОБА
СУЩЕСТВОВАНИЯ» — ровно тот, что назван классом ADR-1261; «назван ли третий
исход у чтения» есть ВТОРОЙ вопрос, и он печатается как второй.

ГРАНИЦЫ, СКАЗАННЫЕ ВСЛУХ
─────────────────────────────────────────────────────────────────────────────
* **ОДИН ХОП.** Мера, добывшая вершину через ОБЩЕГО помощника, числится вне
  поверхности — та же граница, что у сторожа претензии `injected-clock`.
  Помощника сегодня нет (ADR-1261 проверил неподвижной точкой), но это ЗАМЕР
  вчерашнего дня, а не свойство прибора: помощник, добавленный завтра, уведёт
  меру из поверхности МОЛЧА.
* **Охват — `*.py` в дереве.** Оболочка (`scripts/*.sh`), у которой есть свой
  сторож `scripts/shell_git_ref_provenance.py`, этой мерой НЕ судится, и
  население там НЕ ИЗМЕРЕНО — нулём это не считается.
* **argv из переменной невидим.** `CMD = [...]; run(CMD)` — список не стои́т в
  argv-позиции зова, и такой зов числится `opaque` (печатается отдельно, в
  предмет не входит, нулём не считается).

Коды возврата: **0** — предмет ПУСТ с НАЗВАННЫМ населением · **1** — предмет
назван поимённо · **2** — НЕ ИЗМЕРЕНО (положительный контроль потерян, корень
не прочитан, ни одного файла).

Прибор только ЧИТАЕТ: ни `data/`, ни карточек (инв. #14), ни risk-логики, ни
сети — `ls-remote` он сам не зовёт НИ РАЗУ, он его ИЩЕТ.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

#: Подкоманда, которой вершину спрашивают У СЕРВЕРА. Токены живут здесь как
#: ДАННЫЕ прибора; предметом они становятся только в argv-позиции ЗОВА (см.
#: докстринг) — иначе прибор нашёл бы сам себя, и это ровно класс ADR-1257.
TIP_SUBCOMMANDS = frozenset({"ls-remote"})

#: Подкоманды, которым нужен ОБЪЕКТ в клоне: без него они отказывают.
#:
#: `rev-parse` сюда НЕ входит, и это ЗАМЕР, а не вкус: он РАЗРЕШАЕТ ИМЯ, а
#: `rev-parse <40 шестнадцатеричных>` отвечает тем же sha и при отсутствующем
#: объекте. Первая редакция прибора держала его здесь и назвала предметом
#: `spa_core/studio_os/repo_status.py` (сверка СТРОК) и сцену
#: `test_reap_stale_worktrees.py` (та же сверка строк) — обе ошибки шли от
#: токена, который объекта не требует.
OBJECT_SUBCOMMANDS = frozenset({"archive", "cat-file", "show", "rev-list",
                                "ls-tree", "merge-base", "diff-tree"})

#: Шаг ДОБОРА объекта. `--deepen`/`--unshallow` печатаются отдельно: усечённому
#: клону нужен первый, полному — ничего, и различать их полезно читателю.
FETCH_SUBCOMMANDS = frozenset({"fetch"})

#: Имя КАНОНИЧЕСКОЙ двери (ADR-1112 п. 4). Она сама спрашивает `cat-file -e`.
DOOR_NAMES = frozenset({"origin_tip_sha"})

#: Каталоги, в которые перепись не заходит вовсе.
SKIP_DIRS = frozenset({".git", "__pycache__", ".pytest_cache", "node_modules",
                       ".venv", "venv", ".mypy_cache", "landing"})

#: ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: роды, которые обязаны выйти у известных мер. Потерян
#: хоть один ⇒ прибор ОТКАЗЫВАЕТ (код 2): при такой мерке число предмета есть
#: ответ о поверхности, которой она не видела (урок ADR-1074).
KNOWN_KINDS = {
    # сама дверь: свой `ls-remote` + `cat-file -e` + чтение объекта
    "push_to_github.py": "guarded",
    # реестр проб: вершину берёт ДВЕРЬЮ, своего `ls-remote` не зовёт ни разу
    "spa_core/monitoring/card_acceptance.py": "door",
}


class NotMeasured(Exception):
    """Третий исход: прибор НЕ СМОГ ответить, и говорит это вслух."""


def _literal_tokens(call: ast.Call) -> tuple[frozenset[str], bool]:
    """Строковые токены argv, ВИДИМЫЕ в этом зове → ``(токены, непрозрачен)``.

    Видимым считается токен, стоящий в argv-позиции РЕАЛЬНОГО вызова:

    * прямым строковым аргументом — ``git(root, "rev-list", *names)``;
    * элементом списка/кортежа, ПЕРЕДАННОГО в вызов —
      ``subprocess.run(["git", "-C", root, "ls-remote", "origin", ref])``.

    Токен из множества, словаря, модульной константы или докстринга сюда НЕ
    попадает: это УПОМИНАНИЕ, а не зов (ADR-1257).

    Второе значение — «в argv есть элемент, которого прибор не видит»
    (переменная, f-строка, распаковка). Такой зов печатается как `opaque` и в
    предмет не входит: нулём это не считается.
    """
    tokens: set[str] = set()
    opaque = False
    for arg in list(call.args) + [kw.value for kw in call.keywords]:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            tokens.add(arg.value)
        elif isinstance(arg, (ast.List, ast.Tuple)):
            for el in arg.elts:
                if isinstance(el, ast.Constant) and isinstance(el.value, str):
                    tokens.add(el.value)
                else:
                    opaque = True
        elif isinstance(arg, ast.Starred):
            opaque = True
    return frozenset(tokens), opaque


def _callee_name(call: ast.Call) -> str:
    node = call.func
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _names_in(node: ast.AST) -> set[str]:
    """Все имена, прочитанные в поддереве — включая f-строки и конкатенации."""
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _derived_names(tree: ast.AST, tip_calls: list[ast.Call]) -> set[str]:
    """Имена, ПРОИСХОДЯЩИЕ от ответа `ls-remote` — до неподвижной точки.

    Тот же приём, которым `spa_core/tests/_injected_clock.py` прослеживает
    якорь времени: якорь → привязка → зов, получивший её аргументом. Здесь
    якорь — сам зов `ls-remote`, а привязка — любое присваивание, чья правая
    часть содержит якорь либо уже выведенное имя.

    КОНТЕЙНЕР привязкой тоже считается (в отличие от `_injected_clock`): sha
    кладут в кортеж и в словарь буквально по дороге к чтению объекта, и
    отбросить контейнер значило бы потерять самую частую форму.
    """
    anchors = set(map(id, tip_calls))
    derived: set[str] = set()
    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                value = node.value
                if value is None:
                    continue
                rhs_anchor = any(id(c) in anchors for c in ast.walk(value)
                                 if isinstance(c, ast.Call))
                if not (rhs_anchor or (_names_in(value) & derived)):
                    continue
                targets = (node.targets if isinstance(node, ast.Assign)
                           else [node.target])
                for tgt in targets:
                    for nm in ast.walk(tgt):
                        if isinstance(nm, ast.Name) and nm.id not in derived:
                            derived.add(nm.id)
                            changed = True
    return derived


def _argv_touches(call: ast.Call, derived: set[str],
                  anchors: set[int]) -> bool:
    """Зов получает вершину: имя-производное ЛИБО сам якорь в его argv."""
    for arg in list(call.args) + [kw.value for kw in call.keywords]:
        if _names_in(arg) & derived:
            return True
        if any(id(c) in anchors for c in ast.walk(arg)
               if isinstance(c, ast.Call)):
            return True
    return False


def _scope_calls(tree: ast.AST) -> list[tuple[str, int, list[ast.Call]]]:
    """Зовы, разложенные по ОБЛАСТИ, которой они принадлежат НАПРЯМУЮ.

    Область — модуль либо тело функции; вложенная функция получает СВОЮ область,
    и зов из неё родителю НЕ приписывается.
    """
    scopes: list[tuple[str, int, list[ast.Call]]] = []

    def walk(node, owner):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                mine: list[ast.Call] = []
                scopes.append((child.name, child.lineno, mine))
                walk(child, mine)
            else:
                if isinstance(child, ast.Call):
                    owner.append(child)
                walk(child, owner)

    top: list[ast.Call] = []
    scopes.append(("<модуль>", 0, top))
    walk(tree, top)
    return scopes


def classify_source(src: str, label: str = "<байты>") -> dict:
    """Один файл → РОД по ТРЁМ осям и улики. Не разобралось ⇒ :class:`NotMeasured`.

    Оси три, и ни одна не схлопывается в соседнюю — каждая ошибается в СВОЮ
    сторону, поэтому население класса есть ВИЛКА между ними:

    * **ПОТОК** (`subject`, нижняя граница): ответ `ls-remote` ПРОСЛЕЖЕН до
      argv чтения объекта, и ни пробы `cat-file -e` на том же значении, ни
      шага `fetch` в файле нет. Это ПРЕДМЕТ замера;
    * **ОБЛАСТЬ** (`candidate`): вершина и чтение объекта стоят в ОДНОЙ
      области, но поток не прослежен (sha ушёл в сравнение строк, в словарь,
      наружу функции). Доставку не держит, нулём не считается;
    * **ФАЙЛ** (`loose`): та же пара где угодно в файле. Самая грубая, даёт
      верхнюю границу.

    Замер #1431 на живом дереве показал, зачем нужны все три: грубая ось
    назвала предметом `spa_core/studio_os/repo_status.py`, чей `ls-remote`
    отдаёт sha в СРАВНЕНИЕ СТРОК, — одна она объявила бы находкой то, что ею
    не является; одна узкая промолчала бы о мере, где вершина и чтение
    разъехались по функциям.
    """
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        raise NotMeasured(f"{label}: не разбирается интерпретатором "
                          f"({exc.msg}, строка {exc.lineno}) — род НЕ ИЗМЕРЕН")

    scopes = _scope_calls(tree)
    door_tip: list[int] = []
    file_tip: list[int] = []
    file_reads: list[tuple[int, str]] = []
    file_presence: list[int] = []
    file_fetch: list[tuple[int, bool]] = []
    opaque_calls: list[int] = []
    tip_calls: list[ast.Call] = []
    read_calls: list[tuple[ast.Call, str]] = []
    presence_calls: list[ast.Call] = []
    scope_pairs: list[dict] = []

    for scope_name, scope_line, calls in scopes:
        s_tip: list[int] = []
        s_reads: list[tuple[int, str]] = []
        s_guard = False
        for node in calls:
            if _callee_name(node) in DOOR_NAMES:
                door_tip.append(node.lineno)
                continue
            tokens, opaque = _literal_tokens(node)
            if opaque and (tokens & (TIP_SUBCOMMANDS | OBJECT_SUBCOMMANDS)
                           or "git" in tokens):
                opaque_calls.append(node.lineno)
            if tokens & TIP_SUBCOMMANDS:
                tip_calls.append(node)
                s_tip.append(node.lineno)
                file_tip.append(node.lineno)
            if "cat-file" in tokens and "-e" in tokens:
                presence_calls.append(node)
                file_presence.append(node.lineno)
                s_guard = True
            elif tokens & OBJECT_SUBCOMMANDS:
                sub = sorted(tokens & OBJECT_SUBCOMMANDS)[0]
                read_calls.append((node, sub))
                s_reads.append((node.lineno, sub))
                file_reads.append((node.lineno, sub))
            if tokens & FETCH_SUBCOMMANDS:
                deep = "--unshallow" in tokens or any(
                    t.startswith("--deepen") for t in tokens)
                file_fetch.append((node.lineno, deep))
                s_guard = True
        if s_tip and s_reads and not s_guard:
            scope_pairs.append({"scope": scope_name, "scope_line": scope_line,
                                "tip_lines": s_tip, "object_reads": s_reads})

    derived = _derived_names(tree, tip_calls) if tip_calls else set()
    anchors = set(map(id, tip_calls))
    flow_reads = [(c.lineno, sub) for c, sub in read_calls
                  if _argv_touches(c, derived, anchors)]
    flow_guard = [c.lineno for c in presence_calls
                  if _argv_touches(c, derived, anchors)]

    # Порядок ветвей есть часть МЕРЫ. `guarded` требует ЗАЩИТЫ НА ВЕРШИНЕ
    # (проба `cat-file -e`, получившая то самое значение, либо шаг `fetch` в
    # файле): проба `cat-file -e` НА ДРУГОМ значении вершину не охраняет
    # ничем, и зачесть её за защиту значило бы отбелить предмет чужой уликой.
    if not file_tip:
        kind = "door" if door_tip else "outside"
    elif flow_reads:
        kind = "guarded" if (flow_guard or file_fetch) else "subject"
    elif scope_pairs:
        kind = "candidate"
    elif file_reads:
        kind = "loose"
    else:
        kind = "tip_only"

    return {
        "kind": kind,
        "narrow_hits": scope_pairs,
        "flow_reads": flow_reads,
        "flow_guard_lines": flow_guard,
        "derived_names": sorted(derived),
        "own_tip_lines": file_tip,
        "door_tip_lines": door_tip,
        "object_reads": file_reads,
        "presence_probe_lines": file_presence,
        "fetch_lines": [ln for ln, _ in file_fetch],
        "fetch_deepens": [ln for ln, deep in file_fetch if deep],
        "opaque_call_lines": opaque_calls,
    }


def iter_python(root: Path):
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        yield path


def census(root: Path) -> dict:
    root = root.resolve()
    if not root.is_dir():
        raise NotMeasured(f"корень {root} не читается как каталог — "
                          f"поверхность НЕ ИЗМЕРЕНА")
    buckets: dict[str, list[dict]] = {k: [] for k in
                                      ("subject", "candidate", "loose",
                                       "guarded", "tip_only", "door")}
    unmeasured: list[dict] = []
    seen = 0
    for path in iter_python(root):
        rel = path.relative_to(root).as_posix()
        try:
            src = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            unmeasured.append({"path": rel,
                               "why": f"байты не прочитаны "
                                      f"({type(exc).__name__}: {exc})"})
            continue
        seen += 1
        try:
            verdict = classify_source(src, rel)
        except NotMeasured as exc:
            unmeasured.append({"path": rel, "why": str(exc)})
            continue
        if verdict["kind"] == "outside":
            continue
        verdict["path"] = rel
        buckets[verdict["kind"]].append(verdict)

    if not seen:
        raise NotMeasured(f"в {root} не прочитан НИ ОДИН `*.py` — пустая "
                          f"поверхность ответом о классе НЕ является")

    # Положительный контроль ДО всякого вердикта: мерка, потерявшая известного
    # члена, отвечает о поверхности, которой не видела.
    found = {v["path"]: v["kind"] for b in buckets.values() for v in b}
    lost = {p: (want, found.get(p, "ВНЕ ПОВЕРХНОСТИ"))
            for p, want in KNOWN_KINDS.items() if found.get(p) != want}

    return {
        "root": str(root),
        "python_files_read": seen,
        "buckets": buckets,
        "unmeasured": unmeasured,
        "known_lost": lost,
        "fork_low": len(buckets["subject"]),
        "fork_high": (len(buckets["subject"]) + len(buckets["candidate"])
                      + len(buckets["loose"]) + len(unmeasured)),
    }


def render(rep: dict) -> str:
    out = [f"охват: `*.py` дерева {rep['root']} (ВЫБОР НАПЕЧАТАН); "
           f"прочитано файлов: {rep['python_files_read']}",
           "ось — AST-ЗОВ в argv-позиции, не подстрока: словарь подкоманд и "
           "докстринг предметом не являются (ADR-1257)"]
    b = rep["buckets"]
    own = sum(len(b[k]) for k in ("guarded", "tip_only", "subject",
                                  "candidate", "loose"))
    out.append(f"вершину origin читают: {sum(len(v) for v in b.values())} "
               f"файл(ов) — дверью {len(b['door'])} · со своим `ls-remote` "
               f"{own}")
    out.append("оси ТРИ: ПОТОК (ответ `ls-remote` прослежен до argv чтения "
               "объекта) — предмет; ОБЛАСТЬ (пара в одной функции, поток не "
               "прослежен); ФАЙЛ (пара где угодно) — верхняя граница вилки")
    for kind, title in (("door", "дверью `origin_tip_sha` (третий исход ПО "
                                 "ПОСТРОЕНИЮ, НЕ предмет)"),
                        ("guarded", "свой `ls-remote` + проба `cat-file -e` "
                                    "либо добор `fetch` (НЕ предмет)"),
                        ("tip_only", "свой `ls-remote` без чтения объекта "
                                     "(НАЗВАННЫЙ род, НЕ находка)")):
        out.append(f"  — {title}: {len(b[kind])}")
        for v in b[kind]:
            extra = ""
            if kind == "guarded":
                extra = (f" [проба {v['presence_probe_lines']} · "
                         f"на вершине {v['flow_guard_lines']} · "
                         f"fetch {v['fetch_lines']} · "
                         f"--deepen {v['fetch_deepens']}]")
            out.append(f"      {v['path']}{extra}")
    if rep["known_lost"]:
        out.append("🚨 ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ ПОТЕРЯН — число предмета "
                   "населением класса НЕ является:")
        for p, (want, got) in sorted(rep["known_lost"].items()):
            out.append(f"      {p}: ждали `{want}`, вышло `{got}`")
    if b["subject"]:
        out.append(f"🚨 ПРЕДМЕТ ({len(b['subject'])}, ось ПОТОК) — ответ "
                   f"`ls-remote` ДОХОДИТ до чтения объекта, и НИ пробы "
                   f"существования на нём, НИ добора:")
        for v in b["subject"]:
            reads = ", ".join(f"{sub}@{ln}" for ln, sub in v["flow_reads"][:4])
            out.append(f"      {v['path']}: `ls-remote` строк "
                       f"{v['own_tip_lines']} · чтения объекта ПО ВЕРШИНЕ "
                       f"{reads}")
        out.append("      ВТОРОЙ вопрос (прибор его НЕ задаёт): назван ли у "
                   "этих мер третий исход на ОТКАЗЕ самого чтения")
    else:
        out.append("✅ ПРЕДМЕТ ПУСТ (ось ПОТОК) — ни одной меры, где вершина "
                   "ДОХОДИТ до чтения объекта без пробы/добора")
    for kind, title in (("candidate", "ось ОБЛАСТЬ: пара в одной функции, "
                                      "поток НЕ прослежен"),
                        ("loose", "ось ФАЙЛ: пара разъехалась по областям")):
        if b[kind]:
            out.append(f"⚠️ {title.upper()} ({len(b[kind])}) — доставку НЕ "
                       f"держат, но нулём НЕ считаются:")
            for v in b[kind]:
                reads = ", ".join(f"{sub}@{ln}"
                                  for ln, sub in v["object_reads"][:4])
                out.append(f"      {v['path']}: `ls-remote` строк "
                           f"{v['own_tip_lines']} · чтения объекта {reads}")
    if rep["unmeasured"]:
        out.append(f"[НЕ ИЗМЕРЕНО] {len(rep['unmeasured'])} — это НЕ ноль:")
        for u in rep["unmeasured"][:10]:
            out.append(f"      {u['path']}: {u['why']}")
    opaque = sorted(v["path"] for bucket in b.values() for v in bucket
                    if v["opaque_call_lines"])
    if opaque:
        out.append(f"[argv НЕ ВИДЕН ЦЕЛИКОМ] {len(opaque)} файл(ов) несут "
                   f"git-зов с невидимым элементом argv — род назван по "
                   f"ВИДИМОМУ, нулём остаток не считается")
    out.append(f"ИТОГ: предмет {rep['fork_low']} · область "
               f"{len(b['candidate'])} · файл {len(b['loose'])} · НЕ ИЗМЕРЕНО "
               f"{len(rep['unmeasured'])} ⇒ население класса — ВИЛКА "
               f"{rep['fork_low']}…{rep['fork_high']}")
    out.append("границы: ОДИН ХОП (помощник в середине уводит меру из "
               "поверхности МОЛЧА) · охват `*.py` (оболочка — у неё свой "
               "сторож `shell_git_ref_provenance.py`, население там НЕ "
               "ИЗМЕРЕНО)")
    out.append("— прибор только ЧИТАЕТ: ни data/, ни карточек (инв. #14), ни "
               "сети: `ls-remote` он ИЩЕТ, а не зовёт —")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--surface-root", default=None,
                    help="дерево поверхности; умолчание — дерево САМОГО "
                         "прибора, и выбор ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.surface_root:
        root = Path(args.surface_root)
        whence = "НАЗВАН флагом"
    else:
        root = Path(__file__).resolve().parent.parent
        whence = "УМОЛЧАНИЕ: дерево самого прибора"
    try:
        rep = census(root)
    except NotMeasured as exc:
        print(f"⚠️ НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    rep["root_whence"] = whence
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"корень: {whence}")
        print(render(rep))
    if rep["known_lost"]:
        return 2
    return 1 if rep["buckets"]["subject"] else 0


if __name__ == "__main__":
    sys.exit(main())
