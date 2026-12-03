#!/usr/bin/env python3
"""empty_verdict_coverage_census.py — несёт ли вердикт «класс ПУСТ» свой ОХВАТ.

ПРЕДМЕТ
───────────────────────────────────────────────────────────────────────────────
Прибор, способный напечатать «предмет класса ПУСТ», обязан в ТОМ ЖЕ выводе
назвать ОХВАТ, из которого этот ноль получен. Иначе «0» есть ответ об ОХВАТЕ,
а не о мире — и читатель этого не узнает.

Замер, из которого правило родилось (ADR-1178, цикл #1329): перепись
`scripts/named_data_dir_census.py` отвечала «предмет 0» по ДВУМ каталогам
(`scripts`, `spa_core/monitoring`), и в выводе это не стояло. Расширение охвата
до пакетов дало поверхность 130 → 416 и предмет НЕ ПУСТ первым же прогоном.
Заказ G1134 п. 3 велел искать ту же форму у КАЖДОЙ переписи, объявляющей класс
пустым, и прямо сказал: население класса за пределами той одной переписи
НЕ ИЗМЕРЕНО, и нулём это не считается (инв. #17).

ДВЕ ПОЛОВИНЫ, И ОНИ ОТВЕЧАЮТ НА РАЗНЫЕ ВОПРОСЫ
───────────────────────────────────────────────────────────────────────────────
  ``--surface``  НАСЕЛЕНИЕ (РАЗБОР ИСХОДНИКА): кто СПОСОБЕН объявить пустоту и
                 ходит по дереву по ОБЪЯВЛЕННОМУ набору корней.
  умолчание      ВЕРДИКТ (НАБЛЮДЕНИЕ): прибор ЗАПУСКАЕТСЯ в названном дереве
                 прогона, и вопрос задаётся его СОБСТВЕННОМУ выводу.

ПОЧЕМУ ВЕРДИКТ — НАБЛЮДЕНИЕ, А НЕ РАЗБОР
───────────────────────────────────────────────────────────────────────────────
«Печатается ли охват» есть свойство ВЫВОДА, и разбор на этот вопрос отвечает
мимо. Замер 03.12 на живом `scripts/git_column_door_census.py`: имя охвата
(`DEFAULT_SUBTREES`) ДОХОДИТ до `print` — но до того, который срабатывает
ТОЛЬКО в ветке раннего отказа «ни одного из подкаталогов нет в дереве». На
штатном прогоне эта ветка не берётся, и охват не печатается ни разу. Разбор
сказал бы «назван», наблюдение говорит «молчит», и право наблюдение.

ТРИ ИСХОДА РАЗЛИЧИМЫ (инв. #17), И ВИЛКА НАЗВАНА
───────────────────────────────────────────────────────────────────────────────
  ``COVERAGE_NAMED``    КАЖДЫЙ набор охвата объявлен в выводе как НАБОР ⇒ НЕ член
  ``COVERAGE_PARTIAL``  часть наборов ⇒ ВЕРХНЯЯ граница вилки
  ``COVERAGE_SILENT``   ни один ⇒ **ПРЕДМЕТ** (нижняя граница)
  ``UNMEASURED``        с НАЗВАННОЙ природой из :data:`UNMEASURED_NATURES`

**ОБЪЯВЛЕНИЕМ считается ПЕРЕЧЕНЬ, то есть ``sep.join(roots)``**
(:data:`DECLARATION_SEPARATORS`), и обе прежние редакции оси ошибались, в РАЗНЫЕ
стороны: `root in text` зачёл случайные упоминания корня внутри путей находок
(ложно «назван» у `git_column_door_census.py`), а «граница токена» отвергла
живое объявление, склеенное через `/` (ложно «молчит» у `cow_clone_census.py` —
ошибка в сторону НАХОДКИ, то есть зов к правке ВЕРНОГО кода). Формы держат
сцены `incidental` и `slash_joined`.

Природа живёт у ПРОИЗВОДИТЕЛЯ (этот модуль) и читателем ВВОЗИТСЯ по имени
атрибута: род, сверенный сам с собой, есть тавтология (урок ADR-1174).

ЧЕГО ЭТА МЕРА НЕ ДЕЛАЕТ
───────────────────────────────────────────────────────────────────────────────
* Не судит, ВЕРЕН ли охват прибора и достаточен ли он. Вопрос один: узнаёт ли
  о нём читатель вердикта.
* Охват САМОГО этого прибора ОБЪЯВЛЕН (:data:`SURFACE_PACKAGES`) и ПЕЧАТАЕТСЯ —
  иначе прибор был бы первым членом своего же класса.
* ОДИН ХОП — граница в обе стороны (`.claude/rules/deployment.md`, § девятая
  дверь, и поправка ADR-1178): охват, уходящий в помощника ГЛУБЖЕ одного зова,
  приводом обхода не числится, и население за этой границей НЕ ИЗМЕРЕНО.
* Прибор, у которого охвата в объявленной форме нет вовсе, — это ``UNMEASURED``
  с природой ``COVERAGE_NOT_DECLARED``, а НЕ член: искать в выводе нечего, и
  назвать его членом значило бы ошибиться в сторону НАХОДКИ, то есть позвать
  правку ВЕРНОГО кода (дословно урок ADR-1177/ADR-1178).
* Полнота перечня живых членов НЕ ИЗМЕРЕНА. Самоконтроль держат СЦЕНЫ
  (:func:`self_check`), а не список имён: закрытый перечень известных членов
  зелен по построению (ADR-1113).

ADVISORY: прибор только ЧИТАЕТ и ЗАПУСКАЕТ чужие приборы в НАЗВАННОМ дереве
прогона. Ни risk-логики, ни стоп-крана, ни аллокатора, ни живого трека, ни
`landing/` он не трогает.

Коды возврата: 0 — предмет ПУСТ (измерено) · 1 — предмет НАЗВАН ·
2 — НЕ ИЗМЕРЕНО (включая непройденный самоконтроль), fail-CLOSED.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

#: Охват ЭТОГО прибора. Объявлен, а не найден обходом диска, и ПЕЧАТАЕТСЯ.
SURFACE_PACKAGES: Tuple[str, ...] = ("scripts", "spa_core", "research", "studio_shell")

#: Каталоги, которые из охвата исключены НАМЕРЕННО, с причиной.
#: Тесты — одноразовые сцены: «прибор» там не живёт, а литералы вердикта есть.
EXCLUDED_SUBSTRINGS: Tuple[Tuple[str, str], ...] = (
    ("/tests/", "одноразовые сцены, а не приборы: вердикт пустоты там — фикстура"),
    ("/archive/", "архив: код не зовётся ни одним шагом"),
)

#: Словарь вердикта пустоты. Расширение словаря ЕСТЬ усиление проверки.
EMPTINESS_PATTERNS: Tuple[str, ...] = (
    r"предмет[^\n]{0,80}?пуст",
    r"пуст[^\n]{0,80}?предмет",
    r"класс[^\n]{0,40}?пуст",
    r"пуст[^\n]{0,40}?класс",
    r"население[^\n]{0,40}?пуст",
)

_EMPTINESS_RE = tuple(re.compile(p, re.IGNORECASE) for p in EMPTINESS_PATTERNS)

#: Имена методов/функций обхода дерева.
WALK_CALLS: Tuple[str, ...] = ("rglob", "glob", "iterdir", "walk", "scandir")

#: Вердикты оси.
COVERAGE_NAMED = "COVERAGE_NAMED"
COVERAGE_PARTIAL = "COVERAGE_PARTIAL"
COVERAGE_SILENT = "COVERAGE_SILENT"
UNMEASURED = "UNMEASURED"
OUT_OF_SURFACE = "OUT_OF_SURFACE"

VERDICTS: Tuple[str, ...] = (COVERAGE_NAMED, COVERAGE_PARTIAL, COVERAGE_SILENT, UNMEASURED)

#: Природы «НЕ ИЗМЕРЕНО» — словарь ПРОИЗВОДИТЕЛЯ. Читатель ввозит его отсюда.
UNMEASURED_NATURES: Dict[str, str] = {
    "SOURCE_NOT_PARSED": "исходник не разобран интерпретатором",
    "COVERAGE_NOT_DECLARED": "обход дерева есть, объявленного набора корней нет — "
                             "искать в выводе нечего",
    "RUN_PRODUCED_NO_OUTPUT": "прогон не напечатал ни одного байта — "
                              "вердикта пустоты в выводе нет, судить не о чем",
    "RUN_TIMED_OUT": "прогон не уложился в объявленный предел",
    "RUN_NOT_LAUNCHED": "прогон не состоялся: интерпретатор не поднялся",
    "RUN_TREE_NOT_NAMED": "дерево прогона НЕ НАЗВАНО входом --run-tree",
}


# ─────────────────────────────────────────────────────────── разбор исходника

def _docstring_nodes(tree: ast.AST) -> set:
    """id() строковых узлов, которые являются ДОКСТРИНГАМИ.

    Докстринг напечатать нельзя, не позвав ``__doc__``; считать его вердиктом
    значило бы объявить способным КАЖДЫЙ прибор, который про класс лишь
    рассказывает.
    """
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", None)
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                out.add(id(body[0].value))
    return out


def _literal_text(node: ast.AST) -> Optional[str]:
    """Текст строкового литерала либо постоянная часть f-строки."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(p.value for p in node.values
                       if isinstance(p, ast.Constant) and isinstance(p.value, str))
    return None


def declares_emptiness(tree: ast.AST) -> List[str]:
    """Литералы вердикта пустоты, которые модуль СПОСОБЕН напечатать."""
    skip = _docstring_nodes(tree)
    hits: List[str] = []
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        text = _literal_text(node)
        if text and any(rx.search(text) for rx in _EMPTINESS_RE):
            hits.append(" ".join(text.split())[:120])
    return hits


def _calls_in(node: ast.AST) -> List[ast.Call]:
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)]


def _is_walk_call(call: ast.Call) -> bool:
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr in WALK_CALLS:
        return True
    if isinstance(func, ast.Name) and func.id in WALK_CALLS:
        return True
    return False


def _function_defs(tree: ast.AST) -> List[ast.AST]:
    return [n for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _names_loaded(node: ast.AST) -> set:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _called_names(node: ast.AST) -> set:
    out = set()
    for call in _calls_in(node):
        func = call.func
        if isinstance(func, ast.Name):
            out.add(func.id)
        elif isinstance(func, ast.Attribute):
            out.add(func.attr)
    return out


def _looks_like_root(value: str, repo: Path) -> bool:
    """Похож ли литерал на КОРЕНЬ ОБХОДА, а не на любую строку.

    Признак намеренно узкий: существующий каталог дерева либо глоб с путём.
    «Похоже на путь» без проверки дерева впустило бы в охват половину словарей.
    """
    if not value or " " in value or "\n" in value or value.startswith("/"):
        return False
    if "*" in value or "?" in value:
        return "/" in value
    return (repo / value.rstrip("/")).is_dir()


def declared_coverages(tree: ast.AST, repo: Path) -> Dict[str, List[str]]:
    """Имя → набор корней, ОБЪЯВЛЕННЫЙ на уровне модуля и ВЕДУЩИЙ обход.

    «Ведёт обход» решает РОЛЬ, а не имя (урок ADR-1074): имя обязано быть
    прочитано внутри функции, которая обходит дерево, либо стоять умолчанием
    параметра такой функции, либо дойти до неё ОДНИМ ХОПОМ. Глубже одного
    хопа мера не смотрит и говорит это вслух.
    """
    candidates: Dict[str, List[str]] = {}
    for node in ast.walk(tree):
        targets: Sequence[ast.AST]
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        if len(targets) != 1 or not isinstance(targets[0], ast.Name):
            continue
        name = targets[0].id
        value = node.value
        if not isinstance(value, (ast.Tuple, ast.List)):
            continue
        roots = [_literal_text(e) for e in value.elts]
        if not roots or any(r is None for r in roots):
            continue
        if not all(_looks_like_root(r, repo) for r in roots):  # type: ignore[arg-type]
            continue
        candidates[name] = [r.rstrip("/") for r in roots]  # type: ignore[union-attr]

    if not candidates:
        return {}

    funcs = _function_defs(tree)
    walkers = [f for f in funcs if any(_is_walk_call(c) for c in _calls_in(f))]
    walker_names = {getattr(f, "name", "") for f in walkers}

    driving: Dict[str, List[str]] = {}
    for name, roots in candidates.items():
        if any(name in _names_loaded(f) for f in walkers):
            driving[name] = roots
            continue
        hop = False
        for f in funcs:
            if f in walkers:
                continue
            defaults = []
            args = getattr(f, "args", None)
            if args is not None:
                defaults = [d for d in list(args.defaults) + list(args.kw_defaults) if d]
            reads = any(name in _names_loaded(d) for d in defaults) or name in _names_loaded(f)
            if reads and (_called_names(f) & walker_names):
                hop = True
                break
        if hop:
            driving[name] = roots
    return driving


# ─────────────────────────────────────────────────────────────── наблюдение

class Row:
    """Строка замера.

    Намеренно НЕ ``@dataclass``: пробы приёмки ввозят этот модуль
    ``spec_from_file_location`` без регистрации в ``sys.modules``, а декоратор
    ``dataclass`` в этом режиме падает на ``sys.modules[cls.__module__]``.
    Прибор, который нельзя ввезти, мерить нечем.
    """

    def __init__(self, path: str, verdict: str,
                 coverage: Optional[Dict[str, List[str]]] = None,
                 named_roots: Optional[List[str]] = None,
                 silent_roots: Optional[List[str]] = None,
                 nature: Optional[str] = None,
                 detail: str = "",
                 emptiness_shown: Optional[bool] = None) -> None:
        self.path = path
        self.verdict = verdict
        self.coverage = coverage or {}
        self.named_roots = named_roots or []
        self.silent_roots = silent_roots or []
        self.nature = nature
        self.detail = detail
        self.emptiness_shown = emptiness_shown


def _run_prober(script: Path, run_tree: Path, timeout_s: float) -> Tuple[Optional[str], Optional[str]]:
    """Запустить прибор и вернуть (вывод, природа отказа).

    Вывод — stdout и stderr вместе: охват печатают и туда, и туда.

    **Предел времени бьёт по ГРУППЕ процессов, а не по ребёнку.** Часть приборов
    поднимает СВОИХ детей (`import_time_anchor_bombs.py` зовёт дочерний
    `pytest`), и те наследуют ту же трубу. `subprocess.run(timeout=…)` убивает
    ТОЛЬКО ребёнка, а потом ждёт закрытия трубы — которую держит ВНУК. Замер
    03.12: с таким пределом прогон встал на 180-секундном приборе и не двигался
    семь минут, то есть «предел» не ограничивал ничего. Поэтому ребёнок
    запускается в СВОЕЙ сессии (`start_new_session`), и по сроку убивается вся
    группа.
    """
    import signal

    env = dict(os.environ)
    env.setdefault("SPA_ENV", "ci")
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.Popen(
            [sys.executable, str(script)],
            cwd=str(run_tree), env=env, start_new_session=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
    except OSError:
        return None, "RUN_NOT_LAUNCHED"
    timed_out = False
    try:
        out, _ = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        # ГРУППА убивается только ЧУЖАЯ. Сними `start_new_session` — и ребёнок
        # окажется в НАШЕЙ группе, а `killpg` снесёт и сам прибор: замер 03.12,
        # мутационный прогон умер сигналом 9 вместе с батареей. Это не теория.
        try:
            child_group = os.getpgid(proc.pid)
            if child_group != os.getpgid(0):
                os.killpg(child_group, signal.SIGKILL)
            else:
                proc.kill()
        except (ProcessLookupError, PermissionError):
            proc.kill()
        try:
            out, _ = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            return None, "RUN_TIMED_OUT"
    if timed_out:
        return None, "RUN_TIMED_OUT"
    text = (out or b"").decode("utf-8", errors="replace")
    if not text.strip():
        return None, "RUN_PRODUCED_NO_OUTPUT"
    return text, None


def _root_is_named_in(window: str, root: str) -> bool:
    """Стои́т ли корень в тексте КАК ИМЯ ОХВАТА, а не как начало пути находки.

    Различие несущее: `spa_core` внутри `spa_core/monitoring/x.py:308` — это
    НАЙДЕННЫЙ ФАЙЛ, и читателю он не говорит про охват ничего; `spa_core` в
    перечне «поверхность: scripts, spa_core, research» — объявление. Признак —
    граница токена: слева не продолжение пути и не буква, справа не `/` и не
    буква.
    """
    before_bad = set("/.-_0123456789abcdefghijklmnopqrstuvwxyz"
                     "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    after_bad = set("/_0123456789abcdefghijklmnopqrstuvwxyz"
                    "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    start = 0
    while True:
        pos = window.find(root, start)
        if pos < 0:
            return False
        start = pos + 1
        left_ok = pos == 0 or window[pos - 1] not in before_bad
        end = pos + len(root)
        right_ok = end >= len(window) or window[end] not in after_bad
        if left_ok and right_ok:
            return True


#: Чем код СКЛЕИВАЕТ перечень корней, когда печатает охват. Список ОБЪЯВЛЕН, а
#: не угадан: объявление охвата в этом дереве — это `sep.join(ROOTS)`, и формы
#: взяты с живых приборов (`", "` — named_data_dir, `"/"` — cow_clone).
DECLARATION_SEPARATORS: Tuple[str, ...] = (", ", " · ", "/", " | ", ", ", ",", " ")


def _declares_together(text: str, roots: Sequence[str]) -> bool:
    """Стои́т ли НАБОР корней в выводе КАК ПЕРЕЧЕНЬ, а не вразнобой.

    **Обе прежние редакции оси ошибались, и в РАЗНЫЕ стороны — это измерено.**

    1. `root in text` дал ЛОЖНЫЙ ОТРИЦАТЕЛЬНЫЙ ответ на том самом приборе, из-за
       которого класс и завели: `git_column_door_census.py` вышел
       `COVERAGE_NAMED`, потому что слова `scripts` и `spa_core` стоя́т в его
       выводе сотни раз внутри путей НАЙДЕННЫХ ФАЙЛОВ
       (`scripts/memory_backup.py:231`). Случайное упоминание объявлением не
       является: читателю оно не говорит, что `research/` не смотрели вовсе.
    2. «граница токена в окне строк» дала ЛОЖНОЕ СРАБАТЫВАНИЕ — и это хуже:
       `cow_clone_census.py` печатает «охват spa_core/scripts/tests/studio_shell/research»,
       то есть склеивает перечень через `/`, а правило читало `/` как
       продолжение пути. Ошибка в сторону НАХОДКИ зовёт правку ВЕРНОГО кода.

    Поэтому объявлением считается ровно то, чем оно является в коде:
    ``sep.join(roots)`` при каком-нибудь объявленном разделителе
    (:data:`DECLARATION_SEPARATORS`), в объявленном либо отсортированном порядке.
    У набора из ОДНОГО корня склейки нет, и там признак слабее — граница
    токена; это сказано вслух в ADR.
    """
    if not roots:
        return False
    if len(roots) == 1:
        return _root_is_named_in(text, roots[0])
    orders = (list(roots), sorted(roots))
    for order in orders:
        for sep in DECLARATION_SEPARATORS:
            if sep.join(order) in text:
                return True
    return False


def _judge_output(text: str, coverage: Dict[str, List[str]]) -> Tuple[str, List[str], List[str]]:
    """Вердикт по выводу. Судится КАЖДЫЙ набор охвата ОТДЕЛЬНО.

    Наборов у прибора бывает несколько, и каждый — свой охват своей оси. Слить их
    в объединение значило бы спросить про охват, которого нет ни у одной оси.
    """
    named = [name for name, roots in coverage.items() if _declares_together(text, roots)]
    silent = [name for name in coverage if name not in named]
    if coverage and not silent:
        return COVERAGE_NAMED, named, silent
    if named:
        return COVERAGE_PARTIAL, named, silent
    return COVERAGE_SILENT, named, silent


def _shows_emptiness(text: str) -> bool:
    return any(rx.search(text) for rx in _EMPTINESS_RE)


# ───────────────────────────────────────────────────────────────── поверхность

def surface(repo: Path, packages: Sequence[str]) -> List[Tuple[Path, Dict[str, List[str]], List[str], Optional[str]]]:
    """Население: (путь, охват, литералы пустоты, природа «не измерено»)."""
    found: List[Tuple[Path, Dict[str, List[str]], List[str], Optional[str]]] = []
    for pkg in packages:
        base = repo / pkg
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            rel = str(path.relative_to(repo))
            if any(marker in "/" + rel for marker, _reason in EXCLUDED_SUBSTRINGS):
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError, OSError):
                found.append((path, {}, [], "SOURCE_NOT_PARSED"))
                continue
            if not any(isinstance(n, ast.If) and "__main__" in ast.dump(n.test)
                       for n in ast.walk(tree)):
                continue
            hits = declares_emptiness(tree)
            if not hits:
                continue
            walks = any(_is_walk_call(c) for c in _calls_in(tree))
            if not walks:
                continue
            coverage = declared_coverages(tree, repo)
            nature = None if coverage else "COVERAGE_NOT_DECLARED"
            found.append((path, coverage, hits, nature))
    return found


def measure(repo: Path, run_tree: Optional[Path], packages: Sequence[str],
            timeout_s: float, trace: bool = False) -> List[Row]:
    """Замер. ``trace`` печатает ход в stderr без буфера.

    Долгий прогон обязан быть ВИДЕН (`.claude/rules/deployment.md`, § «ОКНО
    МУТАЦИОННОГО ПРИБОРА», п. 8): «работает» и «умер» иначе выглядят одинаково,
    и неразличимость приглашает неверное действие.
    """
    rows: List[Row] = []
    found = surface(repo, packages)
    for index, (path, coverage, hits, nature) in enumerate(found, start=1):
        rel = str(path.relative_to(repo))
        if trace:
            print(f"[перепись] {index}/{len(found)} {rel}", file=sys.stderr, flush=True)
        if nature:
            rows.append(Row(rel, UNMEASURED, coverage, nature=nature,
                            detail=UNMEASURED_NATURES[nature]))
            continue
        if run_tree is None:
            rows.append(Row(rel, UNMEASURED, coverage, nature="RUN_TREE_NOT_NAMED",
                            detail=UNMEASURED_NATURES["RUN_TREE_NOT_NAMED"]))
            continue
        target = run_tree / rel
        if not target.exists():
            rows.append(Row(rel, UNMEASURED, coverage, nature="RUN_NOT_LAUNCHED",
                            detail=f"в дереве прогона нет файла {rel}"))
            continue
        text, fail = _run_prober(target, run_tree, timeout_s)
        if fail:
            rows.append(Row(rel, UNMEASURED, coverage, nature=fail,
                            detail=UNMEASURED_NATURES[fail]))
            continue
        verdict, named, silent = _judge_output(text or "", coverage)
        rows.append(Row(rel, verdict, coverage, named_roots=named, silent_roots=silent,
                        emptiness_shown=_shows_emptiness(text or ""),
                        detail="; ".join(f"{k}={v}" for k, v in coverage.items())))
    return rows


# ─────────────────────────────────────────────────────────── самоконтроль оси

_SCENE_PRELUDE = """\
import pathlib, sys
ROOTS = ("alpha", "beta")
def walk(root):
    out = []
    for r in ROOTS:
        out += list((root / r).rglob("*.py"))
    return out
def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    files = walk(root)
"""

SCENES: Dict[str, Tuple[str, str]] = {
    # имя сцены → (исходник, ожидаемый вердикт)
    "named": (_SCENE_PRELUDE + """\
    print("охват: " + ", ".join(ROOTS))
    print("предмет класса ПУСТ (файлов %d)" % len(files))
main()
""", COVERAGE_NAMED),
    "silent": (_SCENE_PRELUDE + """\
    print("предмет класса ПУСТ (файлов %d)" % len(files))
main()
""", COVERAGE_SILENT),
    # Два НАБОРА охвата: один объявлен как набор, второй — нет.
    "partial": ("""\
import pathlib, sys
ROOTS_A = ("alpha",)
ROOTS_B = ("beta",)
def walk(root, roots):
    out = []
    for r in roots:
        out += list((root / r).rglob("*.py"))
    return out
def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    files = walk(root, ROOTS_A) + walk(root, ROOTS_B)
    print("охват первой оси: " + ", ".join(ROOTS_A))
    print("предмет класса ПУСТ (файлов %d)" % len(files))
main()
""", COVERAGE_PARTIAL),
    # Живая форма `cow_clone_census.py`: перечень склеен через `/`.
    # Это ложное СРАБАТЫВАНИЕ второй редакции оси (03.12) — опаснее первого.
    "slash_joined": (_SCENE_PRELUDE + """\
    print("охват " + "/".join(ROOTS))
    print("предмет класса ПУСТ (файлов %d)" % len(files))
main()
""", COVERAGE_NAMED),
    # ОДИН корень, и он стои́т в выводе ТОЛЬКО внутри пути находки.
    # Склейки у набора из одного корня нет, поэтому здесь работает ГРАНИЦА
    # ТОКЕНА, и без неё путь находки сошёл бы за объявление.
    "incidental_single": ("""\
import pathlib, sys
ROOTS = ("alpha",)
def walk(root):
    out = []
    for r in ROOTS:
        out += list((root / r).rglob("*.py"))
    return out
def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    files = walk(root)
    print("найдено: alpha/x.py:1 — что-то")
    print("предмет класса ПУСТ (файлов %d)" % len(files))
main()
""", COVERAGE_SILENT),
    # Корни стоя́т в выводе ТОЛЬКО внутри путей находок, вразнобой.
    # Это и есть ложный отрицательный ответ первой редакции оси (03.12).
    "incidental": (_SCENE_PRELUDE + """\
    print("найдено:")
    print("  alpha/x.py:1 — что-то")
    print("  …")
    print("  beta/x.py:1 — что-то ещё")
    print("предмет класса ПУСТ (файлов %d)" % len(files))
main()
""", COVERAGE_SILENT),
    "mute": (_SCENE_PRELUDE + """\
    verdict = "предмет класса ПУСТ (файлов %d)" % len(files)
    sys.stderr.write("")
main()
""", UNMEASURED),
    "undeclared": ("""\
import pathlib, sys
def walk(root):
    out = []
    for r in ("alpha", "beta"):
        out += list((root / r).rglob("*.py"))
    return out
def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    print("предмет класса ПУСТ (файлов %d)" % len(walk(root)))
main()
""", UNMEASURED),
    "incapable": (_SCENE_PRELUDE + """\
    print("охват: " + ", ".join(ROOTS))
    print("находок нет (файлов %d)" % len(files))
main()
""", OUT_OF_SURFACE),
}


def self_check(timeout_s: float = 60.0) -> Tuple[bool, List[str]]:
    """Прогнать сцены: ось обязана РАЗЛИЧАТЬ формы, иначе отвечает о себе."""
    notes: List[str] = []
    ok = True
    with tempfile.TemporaryDirectory(prefix="spa_evc_scene_") as tmp:
        root = Path(tmp)
        (root / "scripts").mkdir()
        for sub in ("alpha", "beta"):
            (root / sub).mkdir()
            (root / sub / "x.py").write_text("x = 1\n", encoding="utf-8")
        for name, (src, expected) in SCENES.items():
            # `if __name__ == "__main__"` обязателен — поверхность требует CLI.
            body = src + '\nif __name__ == "__main__":\n    pass\n'
            (root / "scripts" / f"scene_{name}.py").write_text(body, encoding="utf-8")
        rows = {r.path: r for r in measure(root, root, ("scripts",), timeout_s)}
        for name, (_src, expected) in SCENES.items():
            rel = f"scripts/scene_{name}.py"
            got = rows.get(rel)
            if expected == OUT_OF_SURFACE:
                if got is None:
                    notes.append(f"{name} → ВНЕ ПОВЕРХНОСТИ ✓")
                else:
                    ok = False
                    notes.append(f"{name} → ОЖИДАЛОСЬ вне поверхности, вышло {got.verdict}")
                continue
            if got is None:
                ok = False
                notes.append(f"{name} → ОЖИДАЛОСЬ {expected}, сцена в поверхность НЕ ПОПАЛА")
            elif got.verdict != expected:
                ok = False
                notes.append(f"{name} → ОЖИДАЛОСЬ {expected}, вышло {got.verdict} ({got.nature})")
            else:
                notes.append(f"{name} → {expected} ✓")
    return ok, notes


# ───────────────────────────────────────────────────────────────────── вывод

def _print_report(repo: Path, run_tree: Optional[Path], packages: Sequence[str],
                  timeout_s: float, rows: List[Row], notes: List[str]) -> None:
    print("Вердикт «класс ПУСТ» без названного ОХВАТА (ADR-1179):")
    print(f"  дерево разбора: {repo}")
    print(f"  дерево прогона: {run_tree if run_tree else 'НЕ НАЗВАНО (--run-tree)'}")
    # Охват САМОГО прибора печатается — иначе он первый член своего же класса.
    print(f"  охват этой переписи: {', '.join(packages)}"
          f" (исключено намеренно: {', '.join(m for m, _ in EXCLUDED_SUBSTRINGS)})")
    print(f"  предел прогона: {timeout_s:.0f} с на прибор")
    print(f"  самоконтроль оси: {' · '.join(notes)}")
    buckets = {v: [r for r in rows if r.verdict == v] for v in VERDICTS}
    print(f"  поверхность: {len(rows)}"
          f" — НАЗВАН {len(buckets[COVERAGE_NAMED])}"
          f" · ЧАСТИЧНО {len(buckets[COVERAGE_PARTIAL])}"
          f" · МОЛЧИТ {len(buckets[COVERAGE_SILENT])}"
          f" · НЕ ИЗМЕРЕНО {len(buckets[UNMEASURED])}")
    low = len(buckets[COVERAGE_SILENT])
    high = low + len(buckets[COVERAGE_PARTIAL])
    print(f"  ПРЕДМЕТ {low} · ВИЛКА {low} … {high}"
          " (верхняя граница — «часть корней названа»: читатель видит охват НЕ ЦЕЛИКОМ)")
    for row in buckets[COVERAGE_SILENT]:
        shown = "вердикт пустоты В ВЫВОДЕ" if row.emptiness_shown else "вердикт пустоты сегодня не печатался"
        print(f"  🔴 {row.path} — охват молчит: {row.detail}; {shown}")
    for row in buckets[COVERAGE_PARTIAL]:
        print(f"  🟠 {row.path} — названо {row.named_roots}, молчит {row.silent_roots}")
    for row in buckets[UNMEASURED]:
        print(f"  ❔ {row.path} — НЕ ИЗМЕРЕНО [{row.nature}]: {row.detail}")
    for row in buckets[COVERAGE_NAMED]:
        print(f"  ✅ {row.path} — охват назван: {row.named_roots}")
    print("ADVISORY: прибор только ЧИТАЕТ исходники и ЗАПУСКАЕТ чужие приборы в"
          " НАЗВАННОМ дереве прогона; risk-логика, стоп-кран, живой трек и landing/ не трогаются")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", default=None,
                        help="дерево, ИСХОДНИКИ которого разбираются (умолчание — дерево прибора, ПЕЧАТАЕТСЯ)")
    parser.add_argument("--run-tree", default=None,
                        help="дерево, в котором приборы ЗАПУСКАЮТСЯ. Без него вердикт НЕ ИЗМЕРЕН: "
                             "чужой прибор пишет артефакты, и дереву доставки под прогоном жить нельзя")
    parser.add_argument("--packages", default=None,
                        help="охват переписи через запятую (умолчание — SURFACE_PACKAGES)")
    parser.add_argument("--timeout-s", type=float, default=180.0)
    parser.add_argument("--surface", action="store_true",
                        help="только НАСЕЛЕНИЕ (разбор исходника), без прогонов")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    repo = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[1]
    run_tree = Path(args.run_tree).resolve() if args.run_tree else None
    packages = tuple(p.strip() for p in args.packages.split(",")) if args.packages else SURFACE_PACKAGES
    if not repo.is_dir():
        print(f"НЕ ИЗМЕРЕНО: дерево разбора не прочитано: {repo}", file=sys.stderr)
        return 2
    if run_tree is not None and not run_tree.is_dir():
        print(f"НЕ ИЗМЕРЕНО: названное дерево прогона не прочитано: {run_tree}", file=sys.stderr)
        return 2

    if args.surface:
        found = surface(repo, packages)
        payload = {
            "repo_root": str(repo),
            "packages": list(packages),
            "excluded": [m for m, _ in EXCLUDED_SUBSTRINGS],
            "surface": [{"path": str(p.relative_to(repo)), "coverage": c,
                         "emptiness_literals": h, "unmeasured_nature": n}
                        for p, c, h, n in found],
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"поверхность (разбор исходника) в {', '.join(packages)}: {len(found)}")
            for p, c, _h, n in found:
                mark = f"[{n}]" if n else f"охват={c}"
                print(f"  {p.relative_to(repo)} {mark}")
        return 0

    ok, notes = self_check(min(args.timeout_s, 60.0))
    if not ok:
        print("НЕ ИЗМЕРЕНО: самоконтроль оси НЕ ПРОЙДЕН — "
              f"ось отвечала бы о себе: {' · '.join(notes)}", file=sys.stderr)
        return 2

    rows = measure(repo, run_tree, packages, args.timeout_s, trace=True)
    if args.json:
        print(json.dumps({
            "repo_root": str(repo),
            "run_tree": str(run_tree) if run_tree else None,
            "packages": list(packages),
            "self_check": notes,
            "unmeasured_natures": UNMEASURED_NATURES,
            "rows": [r.__dict__ for r in rows],
        }, ensure_ascii=False, indent=2))
    else:
        _print_report(repo, run_tree, packages, args.timeout_s, rows, notes)

    if run_tree is None:
        return 2
    if any(r.verdict == COVERAGE_SILENT for r in rows):
        return 1
    if all(r.verdict == UNMEASURED for r in rows) and rows:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
