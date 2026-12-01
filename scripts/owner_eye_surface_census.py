#!/usr/bin/env python3
"""Сколько поверхностей печатают числа §33 ГЛАЗАМ владельца — ЗАМЕР, а не список.

Предмет — карточка `inbox-izmerit-naselenie-poverhnostei-glaz-vlad`, заказ G1117 п. 1
приказа владельца «Portfolio CIO».

Почему замер понадобился
========================
ADR-1156 завёл дверь `portfolio_kpi_census.carrier_word_reaches_owner`: доезжает ли слово
носителя о РОДЕ числа («`optimal_apy_pp` — НИЖНЯЯ ГРАНИЦА оптимума, а не оптимум») до
поверхностей, где владелец читает числа ГЛАЗАМИ. Поверхностей у двери объявлено ДВЕ, и на
обеих слово теперь доезжает: **2 из 2**.

Но перечень `OWNER_EYE_SURFACES` ЗАМКНУТ, а замкнутый перечень зелен ПО ПОСТРОЕНИЮ (урок
ADR-1113): «2 из 2» есть ответ ПРО СПИСОК, а не про мир. Сам ADR-1156 назвал это своей
границей вслух и оставил население НЕ ИЗМЕРЕННЫМ — нулём это не считается (инв. #17).

Что мерит этот прибор
=====================
Два вопроса подряд, и путать их нельзя:

1. **кто вообще ЧИТАЕТ** числа владельца — пять имён, и берутся они не литералом, а ИЗ
   НОСИТЕЛЯ (`cio_brief.OWNER_NUMBER_FIELDS`: ключи выдачи и поля журнала решений).
   Имя, набранное здесь руками, ответило бы о моей памяти, а не о дереве;
2. **кто из читателей печатает их ЧЕЛОВЕКУ.** Владелец читает РАЗМЕТКУ — HTML
   утреннего отчёта в Telegram, страницу `/admin/*`, экран пульта Director OS. Перепись,
   монитор и проба читают то же число, чтобы его СУДИТЬ, и их вывод уходит в отчёт
   агента, а не в глаза владельцу.

Дешёвой оси у класса НЕТ, и это ИЗМЕРЕНО, а не предположено
===========================================================
Поиск по трём ключам выдачи (`current_apy_pp` · `optimal_apy_pp` · `yield_gap_pp`) теряет
ИЗВЕСТНОГО члена: утренний отчёт владельцу берёт число ПОЛЕМ ЖУРНАЛА (`rec.get('gain_pp')`),
а не ключом выдачи, и в такой поверхности его нет вовсе. Форма, теряющая известного члена,
класс не сужает, а ПОДМЕНЯЕТ (дословно урок ADR-1074). Поэтому имён пять, а не три, и
контроль ставит ИЗВЕСТНЫЙ ЧЛЕН: потерян хоть один ⇒ прибор ОТКАЗЫВАЕТ (код 2), потому что
при такой форме число предмета есть ответ о поверхности, которой он не видел.

Ось «печатает человеку» — РАЗМЕТКА, и у неё есть вторая, более строгая ось
========================================================================
* ось А (несущая) — **разметка рядом с чтением**: объемлющая ИНСТРУКЦИЯ, внутри которой
  лежит чтение имени, несёт литерал разметки (`<b>`, `<div`, `</p>` …). Шаблон под
  `landing/src/pages/` разметкой является ПО УСТРОЙСТВУ — у него своя причина
  (`served_page`);
* ось Б (строгая) — **значение доезжает до экранирователя или отправителя**: прочитанное
  значение стои́т аргументом зова, чьё имя взято У ИЗВЕСТНЫХ ЧЛЕНОВ (`_esc` у отчёта,
  `esc` у страницы, `e` у пульта) плюс `html.escape`, и один хоп через локальную привязку.

Ответ печатается ВИЛКОЙ: строгая оценка — там, где СОГЛАСНЫ обе оси; широкая — где
согласна хотя бы одна. Одно число вместо вилки выдало бы неизвестное за ноль либо за
находку.

Чего прибор НЕ говорит
======================
* **ПРОЧЁЛ ли владелец** эту поверхность, и включена ли она сегодня. Пульт Director OS
  выключен (ADR-762), и это ДРУГОЙ вопрос: «опоздал» и «его нет» чинят разные люди
  (урок ADR-1121). Выключенная поверхность поверхностью быть не перестаёт;
* **ВЕРНО ли** само слово носителя и верны ли числа;
* население за границей ОДНОГО хопа и за границей просмотренных каталогов — НЕ ИЗМЕРЕНО,
  и нулём это не считается;
* у найденных поверхностей, КРОМЕ утреннего отчёта, готового текста взять негде, поэтому
  дверь ADR-1156 спрашивается у них половиной `key_consumer`: «берёт ли поверхность слово
  носителя ВООБЩЕ». Это планка НИЖЕ, чем «печатает»: взявшая слово поверхность могла его
  и не напечатать. Сказано вслух, а не спрятано в зелёном ответе.

Прибор только ЧИТАЕТ: ни одной поверхности, ни одного перечня, ни `data/` он не меняет.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

#: Третий исход — своё слово, а не ноль и не «чисто» (инв. #17).
UNMEASURED = "unmeasured"
HUMAN_SURFACE = "human_surface"
MEASURE_ONLY = "measure_only"

#: Носитель, у которого СПРАШИВАЮТСЯ имена чисел владельца. Берётся ТЕКСТ файла из
#: НАЗВАННОГО дерева и разбирается AST — ввоз по имени мерил бы дерево ЗАПУЩЕННОГО
#: процесса, а не то, о котором задан вопрос (класс ADR-1127).
CARRIER_REL = "spa_core/paper_trading/cio_brief.py"
CARRIER_FIELDS_CONST = "OWNER_NUMBER_FIELDS"

#: Дверь ADR-1156, которой задаётся вопрос каждой найденной поверхности. Своей копии
#: разбора здесь нет: разойдись она с дверью — прибор пускал бы через себя ровно те
#: поверхности, из-за которых написан.
DOOR_REL = "spa_core/analytics/portfolio_kpi_census.py"

#: ИЗВЕСТНЫЕ члены класса: обе поверхности, объявленные дверью ADR-1156. Контроль
#: полноты ставит их, а не вычитка: потерян хоть один ⇒ отказ (код 2).
KNOWN_MEMBERS: Tuple[str, ...] = (
    "spa_core/telegram/reports/daily.py",
    "landing/src/pages/admin/portfolio-summary.astro",
)

#: Каталоги просмотра. Это граница ОХВАТА, а не замер пустоты остального дерева.
SCAN_DIRS: Tuple[str, ...] = ("spa_core", "scripts", "landing/src")
PY_SUFFIXES = (".py",)
TEMPLATE_SUFFIXES = (".astro", ".js", ".mjs", ".ts", ".jsx", ".tsx", ".svelte", ".vue")

#: Исключается ТОЛЬКО то, что поверхностью не является по роду: наборы тестов (сцена —
#: не поверхность владельца) и чердак снятого кода.
EXCLUDE_PARTS = ("/tests/", "/test_", "/attic/", "/node_modules/", "/.git/")

#: Разметка: литерал, по которому инструкция опознаётся как печатающая человеку.
MARKUP_RE = re.compile(
    r"</\s*[a-zA-Z]|<\s*(?:b|i|u|em|strong|p|br|hr|div|span|h[1-6]|pre|code|a|ul|ol|li|"
    r"table|tr|td|th|tbody|thead|section|article|details|summary|img|svg)\b",
    re.I)

#: Каталог служебных страниц: шаблон отсюда отдаётся браузеру ПО УСТРОЙСТВУ.
SERVED_PAGE_PREFIX = "landing/src/pages/"

#: Имена экранирователей и отправителей для СТРОГОЙ оси. Взяты У ИЗВЕСТНЫХ ЧЛЕНОВ
#: (`_esc` — утренний отчёт, `esc` — страница владельца, `e` — пульт Director OS) плюс
#: `html.escape`. Список закрыт, и это ГРАНИЦА строгой оси, а не определение класса:
#: ровно поэтому несущей объявлена ось разметки, а ответ печатается вилкой.
EMITTER_NAMES: Tuple[str, ...] = ("_esc", "esc", "e", "escape", "quote",
                                  "send_message", "send_telegram", "send", "notify",
                                  "announce", "post")


# ─────────────────────────── чтение дерева ───────────────────────────

def read_text(path: pathlib.Path) -> Tuple[Optional[str], Optional[str]]:
    """Текст файла либо НАЗВАННАЯ причина его отсутствия — пустая строка причиной не является."""
    try:
        return path.read_text(encoding="utf-8"), None
    except FileNotFoundError:
        return None, "файла нет"
    except UnicodeDecodeError as exc:
        return None, f"не декодируется: {exc}"
    except OSError as exc:
        return None, f"не читается: {exc}"


def load_door(root: pathlib.Path) -> Tuple[Optional[Any], Optional[str]]:
    """Дверь ADR-1156 — ИЗ НАЗВАННОГО ДЕРЕВА, а не ввозом по имени.

    Ввоз `from spa_core.analytics import portfolio_kpi_census` отдал бы дверь дерева
    ЗАПУЩЕННОГО процесса, и прибор ответил бы о чужих байтах (класс ADR-1127).
    """
    path = root / DOOR_REL
    if not path.is_file():
        return None, f"двери {DOOR_REL} в названном дереве нет"
    # Дверь сама ввозит соседей пакета, поэтому НАЗВАННОЕ дерево становится первым в
    # `sys.path` на время ввоза: иначе соседи приедут из дерева ЗАПУЩЕННОГО процесса, и
    # прибор ответил бы о смеси двух деревьев — тот же класс ADR-796 внутри процесса.
    saved = list(sys.path)
    sys.path.insert(0, str(root))
    try:
        spec = importlib.util.spec_from_file_location("spa_oes_door", path)
        mod = importlib.util.module_from_spec(spec)      # type: ignore[arg-type]
        sys.modules["spa_oes_door"] = mod
        spec.loader.exec_module(mod)                     # type: ignore[union-attr]
    except BaseException as exc:                          # noqa: BLE001
        return None, f"дверь не ввозится: {type(exc).__name__}: {exc}"
    finally:
        sys.path[:] = saved
    return mod, None


def names_from_carrier(root: pathlib.Path) -> Tuple[Optional[Dict[str, List[str]]], Optional[str]]:
    """Пять имён чисел владельца — У НОСИТЕЛЯ, разбором AST.

    `OWNER_NUMBER_FIELDS` есть кортеж пар «ключ выдачи → поле журнала», и обе половины
    являются именем, под которым число читают: отчёт владельцу берёт ПОЛЕ ЖУРНАЛА, а
    страница — КЛЮЧ ВЫДАЧИ. Взять одну половину значило бы потерять известного члена.
    """
    text, why = read_text(root / CARRIER_REL)
    if text is None:
        return None, f"носитель {CARRIER_REL} не прочитан: {why}"
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return None, f"носитель {CARRIER_REL} не разбирается: {exc}"
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not any(isinstance(t, ast.Name) and t.id == CARRIER_FIELDS_CONST for t in targets):
            continue
        value = node.value
        if not isinstance(value, (ast.Tuple, ast.List)):
            return None, (f"{CARRIER_FIELDS_CONST} у носителя не является перечнем — "
                          f"имена чисел владельца НЕ ИЗМЕРЕНЫ")
        out_keys: List[str] = []
        journal_keys: List[str] = []
        for pair in value.elts:
            if not isinstance(pair, (ast.Tuple, ast.List)) or len(pair.elts) != 2:
                return None, (f"элемент {CARRIER_FIELDS_CONST} не является парой — "
                              f"имена чисел владельца НЕ ИЗМЕРЕНЫ")
            a, b = pair.elts
            if not (isinstance(a, ast.Constant) and isinstance(a.value, str)
                    and isinstance(b, ast.Constant) and isinstance(b.value, str)):
                return None, (f"пара {CARRIER_FIELDS_CONST} набрана не литералами — "
                              f"имена чисел владельца НЕ ИЗМЕРЕНЫ")
            out_keys.append(a.value)
            journal_keys.append(b.value)
        if not out_keys:
            return None, f"{CARRIER_FIELDS_CONST} пуст — имён чисел владельца НЕТ"
        return {"out_keys": out_keys, "journal_keys": journal_keys}, None
    return None, f"у носителя {CARRIER_REL} нет {CARRIER_FIELDS_CONST}"


# ─────────────────────────── ось «кто читает» ───────────────────────────

def _py_reads(tree: ast.AST, names: Sequence[str]) -> List[Tuple[str, ast.AST]]:
    """Чтения имён в python-файле: индекс по литералу · ``.get("имя")`` · атрибут.

    Строка, лежащая в докстринге или комментарии, чтением НЕ является — у AST её нет
    вовсе, и ровно поэтому мерка идёт по дереву, а не подстрокой (урок: «имя двери,
    найденное в ДОКСТРИНГЕ, зачтено за зов»).
    """
    wanted = set(names)
    hits: List[Tuple[str, ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            idx = node.slice
            if isinstance(idx, ast.Constant) and idx.value in wanted:
                hits.append((str(idx.value), node))
        elif isinstance(node, ast.Attribute):
            if node.attr in wanted:
                hits.append((node.attr, node))
        elif isinstance(node, ast.Call):
            fn = node.func
            if (isinstance(fn, ast.Attribute) and fn.attr == "get" and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value in wanted):
                hits.append((str(node.args[0].value), node))
    return hits


def _template_reads(code: str, names: Sequence[str]) -> List[str]:
    """Чтения имён в шаблоне — по КОДУ, из которого сняты комментарии.

    Мерка по тексту зачла бы пояснение, НАЗЫВАЮЩЕЕ ключ словами, за чтение, и ошибка
    пошла бы в сторону «доходит», то есть в сторону молчания сторожа (ADR-1156 п. 4
    нашёл это на себе).
    """
    return [n for n in names if n in code]


# ───────────────────── ось «печатает человеку» ─────────────────────

def _enclosing_statements(tree: ast.AST) -> List[ast.stmt]:
    """Инструкции модуля — объемлющая единица, в которой ищется разметка.

    Единицей выбрана ИНСТРУКЦИЯ, а не строка: пульт владельца печатает число внутри
    `body += ('<h3 …>' + _stats([… target.get('gain_pp') …]) + …)`, то есть разметка и
    чтение лежат в одной инструкции, но в РАЗНЫХ строках. Мерка по строке потеряла бы
    эту поверхность, а потеря идёт в сторону «чисто».
    """
    return [n for n in ast.walk(tree) if isinstance(n, ast.stmt)]


def _markup_colocated(tree: ast.AST, reads: Sequence[Tuple[str, ast.AST]]
                      ) -> Tuple[bool, Optional[str]]:
    """Ось А: лежит ли чтение в инструкции, несущей литерал разметки."""
    read_nodes = {id(n) for _, n in reads}
    for stmt in _enclosing_statements(tree):
        inner = {id(n) for n in ast.walk(stmt)}
        if not (inner & read_nodes):
            continue
        for node in ast.walk(stmt):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                m = MARKUP_RE.search(node.value)
                if m:
                    return True, f"разметка {node.value[m.start():m.start() + 24]!r} в той же инструкции"
    return False, None


def _reaches_emitter(tree: ast.AST, reads: Sequence[Tuple[str, ast.AST]]
                     ) -> Tuple[bool, Optional[str]]:
    """Ось Б (строгая): доезжает ли прочитанное значение до экранирователя/отправителя.

    Один хоп: зов, в чьих АРГУМЕНТАХ лежит чтение, — напрямую либо через одну локальную
    привязку (`x = rec.get('gain_pp')` … `_esc(x)`). Второй хоп не берётся, и это
    ГРАНИЦА оси, названная вслух: население за ней НЕ ИЗМЕРЕНО.
    """
    read_nodes = {id(n) for _, n in reads}
    wanted = set(EMITTER_NAMES)

    # прямой хоп: чтение лежит в аргументах зова экранирователя/отправителя
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
        if name not in wanted:
            continue
        for arg in list(node.args) + [kw.value for kw in node.keywords]:
            if {id(n) for n in ast.walk(arg)} & read_nodes:
                return True, f"значение доезжает до {name}(…) напрямую"

    # один хоп через локальную привязку
    bound: Dict[str, ast.AST] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            tgt = node.targets[0]
            if isinstance(tgt, ast.Name) and ({id(n) for n in ast.walk(node.value)} & read_nodes):
                bound[tgt.id] = node.value
    if bound:
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
            if name not in wanted:
                continue
            for arg in list(node.args) + [kw.value for kw in node.keywords]:
                for n in ast.walk(arg):
                    if isinstance(n, ast.Name) and n.id in bound:
                        return True, f"значение доезжает до {name}(…) через привязку {n.id!r}"
    return False, None


# ─────────────────────────── перепись ───────────────────────────

def _candidate_files(root: pathlib.Path, scan_dirs: Sequence[str]) -> List[str]:
    """Файлы охвата — отсортированные относительные пути."""
    out: List[str] = []
    for d in scan_dirs:
        base = root / d
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if any(part in f"/{rel}" for part in EXCLUDE_PARTS):
                continue
            if p.suffix in PY_SUFFIXES or p.suffix in TEMPLATE_SUFFIXES:
                out.append(rel)
    return sorted(set(out))


def measure_surface(root: pathlib.Path, door: Any,
                    names: Dict[str, List[str]],
                    scan_dirs: Sequence[str] = SCAN_DIRS) -> Dict[str, Any]:
    """Население поверхностей ГЛАЗ владельца: кто читает числа и кто печатает их человеку."""
    all_names = list(dict.fromkeys(list(names["out_keys"]) + list(names["journal_keys"])))
    records: Dict[str, Dict[str, Any]] = {}

    for rel in _candidate_files(root, scan_dirs):
        path = root / rel
        text, why = read_text(path)
        if text is None:
            continue
        if not any(n in text for n in all_names):
            continue                                  # имени нет ни одной формой — не читатель

        rec: Dict[str, Any] = {"rel": rel, "names": [], "axis_markup": False,
                               "axis_emitter": False, "why_markup": None,
                               "why_emitter": None}

        if path.suffix in TEMPLATE_SUFFIXES:
            code = door._template_code_only(text)
            hit = _template_reads(code, all_names)
            if not hit:
                rec.update({"outcome": MEASURE_ONLY, "names": [],
                            "reason": (f"{rel}: имена есть только в комментарии — чтением "
                                       f"проза не является")})
                records[rel] = rec
                continue
            rec["names"] = hit
            served = rel.startswith(SERVED_PAGE_PREFIX)
            rec["axis_markup"] = bool(served or MARKUP_RE.search(code))
            rec["why_markup"] = ("шаблон служебной страницы — разметка по устройству"
                                 if served else "разметка в теле шаблона")
            rec["axis_emitter"] = any(f"{n}(" in code for n in EMITTER_NAMES)
            rec["why_emitter"] = "экранирователь зовётся в шаблоне" if rec["axis_emitter"] else None
            rec["kind"] = door.EYE_KEY_CONSUMER
        else:
            try:
                tree = ast.parse(text)
            except SyntaxError as exc:
                rec.update({"outcome": UNMEASURED, "cause": "not_parsed",
                            "reason": f"{rel} не разбирается: {exc} — чтение НЕ ИЗМЕРЕНО"})
                records[rel] = rec
                continue
            reads = _py_reads(tree, all_names)
            if not reads:
                rec.update({"outcome": MEASURE_ONLY, "names": [],
                            "reason": (f"{rel}: имена есть только в тексте (докстринг, "
                                       f"комментарий, литерал перечня) — чтения по дереву нет")})
                records[rel] = rec
                continue
            rec["names"] = sorted({n for n, _ in reads})
            rec["axis_markup"], rec["why_markup"] = _markup_colocated(tree, reads)
            rec["axis_emitter"], rec["why_emitter"] = _reaches_emitter(tree, reads)
            rec["kind"] = (door.EYE_RENDERED_TEXT if rel == KNOWN_MEMBERS[0]
                           else door.EYE_KEY_CONSUMER)

        if rec["axis_markup"] or rec["axis_emitter"]:
            rec["outcome"] = HUMAN_SURFACE
            rec["reason"] = rec["why_markup"] or rec["why_emitter"]
        else:
            rec["outcome"] = MEASURE_ONLY
            rec["reason"] = (f"{rel}: число читается, но ни разметки рядом, ни зова "
                             f"экранирователя — вывод уходит отчётом агента, не в глаза владельцу")
        records[rel] = rec

    readers = [r for r in records.values() if r["names"]]
    human = [r for r in readers if r["outcome"] == HUMAN_SURFACE]
    strict = [r for r in human if r["axis_markup"] and r["axis_emitter"]]
    unmeasured = [r for r in records.values() if r.get("outcome") == UNMEASURED]

    return {
        "root": str(root),
        "scan_dirs": list(scan_dirs),
        "names": all_names,
        "candidates": len(records),
        "readers": len(readers),
        "records": records,
        "human": sorted(r["rel"] for r in human),
        "measure_only": sorted(r["rel"] for r in readers if r["outcome"] == MEASURE_ONLY),
        "unmeasured": sorted(r["rel"] for r in unmeasured),
        "fork_low": len(strict),
        "fork_high": len(human),
    }


def known_members_inside(surface: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Контроль полноты: ОБА известных члена обязаны оказаться среди поверхностей ГЛАЗ.

    Потерян хоть один ⇒ число предмета есть ответ о поверхности, которой прибор не
    видел, и выдавать его нельзя (урок ADR-1074).
    """
    lost = [m for m in KNOWN_MEMBERS if m not in surface["human"]]
    return (not lost), lost


def ask_the_door(root: pathlib.Path, door: Any, data_dir: str,
                 surface: Dict[str, Any], now: Any) -> Dict[str, Any]:
    """Каждой найденной поверхности — ТОТ ЖЕ вопрос дверью ADR-1156, три исхода.

    Поверхности, кроме утреннего отчёта, спрашиваются половиной `key_consumer`: готового
    текста у них взять негде. Планка ниже «печатает», и это сказано вслух.
    """
    declared = []
    for rel in surface["human"]:
        rec = surface["records"][rel]
        declared.append({"key": rel, "kind": rec["kind"], "rel": rel, "title": rel})
    # Носители и слово берутся ТЕМИ ЖЕ дверьми (`load_carriers` → `carrier_bound_disclosure`):
    # своя сборка носителя здесь была бы ВТОРЫМ ответом о том же, и разойдись она с
    # дверью — прибор судил бы поверхности по слову, которого у носителя нет.
    carriers = door.load_carriers(data_dir, str(root))
    disc = door.carrier_bound_disclosure(carriers)
    return door.carrier_word_reaches_owner(disc, str(root), data_dir, now,
                                           surfaces_declared=tuple(declared))


# ─────────────────────────── CLI ───────────────────────────

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=None,
                    help="дерево, о котором задан вопрос (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--data-dir", default=None,
                    help="каталог данных для двери ADR-1156 (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    args = ap.parse_args(argv)

    here = pathlib.Path(__file__).resolve().parents[1]
    named = args.repo_root is not None
    root = pathlib.Path(args.repo_root).resolve() if named else here
    if not root.is_dir():
        print(f"НЕ ИЗМЕРЕНО: названного дерева нет: {root}", file=sys.stderr)
        return 2

    data_dir = args.data_dir or str(root / "data")
    print(f"дерево: {root} ({'НАЗВАНО входом' if named else 'УМОЛЧАНИЕ — дерево прибора'})")
    print(f"данные: {data_dir} ({'НАЗВАН входом' if args.data_dir else 'УМОЛЧАНИЕ'})")

    door, why = load_door(root)
    if door is None:
        print(f"НЕ ИЗМЕРЕНО: {why}", file=sys.stderr)
        return 2
    names, why_names = names_from_carrier(root)
    if names is None:
        print(f"НЕ ИЗМЕРЕНО: {why_names}", file=sys.stderr)
        return 2

    surface = measure_surface(root, door, names)
    ok, lost = known_members_inside(surface)

    print(f"имена чисел владельца У НОСИТЕЛЯ ({CARRIER_REL}::{CARRIER_FIELDS_CONST}): "
          f"{len(surface['names'])} — ключи выдачи {names['out_keys']}, "
          f"поля журнала {names['journal_keys']}")
    print(f"охват: каталоги {list(surface['scan_dirs'])} · файлов с именем {surface['candidates']} · "
          f"ЧИТАТЕЛЕЙ {surface['readers']}")
    print(f"ПОВЕРХНОСТЕЙ ГЛАЗ: ВИЛКА {surface['fork_low']} … {surface['fork_high']} "
          f"(строгая — согласны ОБЕ оси; широкая — хотя бы одна) · "
          f"мера/монитор {len(surface['measure_only'])} · "
          f"НЕ ИЗМЕРЕНО {len(surface['unmeasured'])}")

    if not ok:
        print(f"ОТКАЗ: известный член класса ПОТЕРЯН поверхностью: {lost} — число предмета "
              f"было бы ответом о поверхности, которой прибор не видел", file=sys.stderr)
        return 2
    print(f"КОНТРОЛЬ: оба известных члена ВНУТРИ поверхности ({list(KNOWN_MEMBERS)})")

    for rel in surface["human"]:
        rec = surface["records"][rel]
        mark = "★" if rel in KNOWN_MEMBERS else " "
        axes = ("разметка+экранирователь" if rec["axis_markup"] and rec["axis_emitter"]
                else ("только разметка" if rec["axis_markup"] else "только экранирователь"))
        print(f"  {mark} [ГЛАЗА] {rel} ({axes}) имена {rec['names']} — {rec['reason']}")
    for rel in surface["unmeasured"]:
        print(f"    [НЕ ИЗМЕРЕНО] {surface['records'][rel]['reason']}")

    verdicts = ask_the_door(root, door, data_dir, surface, _now())
    print(f"— тот же вопрос дверью ADR-1156 у {verdicts['surfaces_declared']} поверхност(и/ей): "
          f"доезжает {verdicts['reaches']} · молчит {verdicts['silent']} · "
          f"НЕ ИЗМЕРЕНО {verdicts[UNMEASURED]} —")
    findings = 0
    for key, rec in sorted(verdicts["surfaces"].items()):
        flag = {door.REACH_REACHES: "✅", door.REACH_SILENT: "🚨"}.get(rec["outcome"], "⚠️ ")
        if rec["outcome"] == door.REACH_SILENT:
            findings += 1
        print(f"  {flag} {key}: {rec['outcome']}"
              + (f" ({rec.get('cause')}) — {rec.get('reason')}" if rec.get("reason") else ""))

    beyond = [r for r in surface["human"] if r not in KNOWN_MEMBERS]
    if beyond:
        findings += len(beyond)
        print(f"🚨 ПОВЕРХНОСТЕЙ ВНЕ ОБЪЯВЛЕННОГО ПЕРЕЧНЯ: {len(beyond)} — {beyond}; "
              f"«2 из 2» двери ADR-1156 есть ответ ПРО СПИСОК, а не про мир")
    print("ADVISORY: прибор только ЧИТАЕТ — ни перечня, ни поверхностей, ни data/ он не меняет")

    if args.json:
        payload = {k: v for k, v in surface.items() if k != "records"}
        payload["records"] = {k: {kk: vv for kk, vv in v.items()}
                              for k, v in surface["records"].items() if v["names"]}
        payload["door_verdicts"] = verdicts
        payload["known_members_inside"] = ok
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))

    if surface["unmeasured"]:
        print(f"НЕ ИЗМЕРЕНО {len(surface['unmeasured'])} — нулём это не считается", file=sys.stderr)
        return 2
    return 1 if findings else 0


def _now():
    import datetime as dt
    return dt.datetime.now(dt.timezone.utc)


if __name__ == "__main__":          # pragma: no cover
    raise SystemExit(main())
