#!/usr/bin/env python3
"""Перепись: РУЧКА МОДУЛЯ БЕЗ ВВОЗА **за охватом** оси формы + три границы.

ADR-1354 научило ось контекста роду «ручка модуля взята, а модуль НЕ ВВЕЗЁН»:
``sys.modules["x"]``, фабрика загрузчика с чужим ``spec``, ``exec`` в своё
пространство имён. Починка верна, и свой предел она назвала сама — **дважды**:

> Охват — объявленный модуль доставки и объявленные приставки. **Население за
> охватом НЕ ИЗМЕРЕНО** — это граница ОХВАТА, а не замер его пустоты.

> Три соседние формы НЕ судятся, и это ОБЪЯВЛЕННАЯ граница: ``exec_module``
> ручку НЕ БЕРЁТ, ``importlib.reload`` переисполняет уже взятую, ``eval``
> вычисляет ВЫРАЖЕНИЕ. **Население этих трёх форм НЕ ИЗМЕРЕНО.**

Ось формы спрашивается РОВНО у тел одной двери доставки и её местных
помощников (``import_reach`` строит ``bodies`` по имени двери), то есть о
дереве она не отвечает ВОВСЕ. Эта перепись задаёт тот же вопрос ОБЪЯВЛЕННОМУ
охвату и отвечает тремя РАЗНЫМИ числами (инв. #17):

* **ПРЕДМЕТ** — ручка без ввоза, судимая ЕДИНСТВЕННОЙ дверью
  :func:`origin_tip_read_census.handle_forms`, ввезённой из дерева ЗАПУЩЕННОГО
  CLI (ADR-796). Своей копии разбора здесь НЕТ ни одной: разойдись она с
  производителем — перепись считала бы предметом не то, что судит ось, и
  «население за охватом» отвечало бы о ДРУГОЙ двери;
* **ТРИ НАЗВАННЫЕ ГРАНИЦЫ** — каждая СВОИМ числом. Они НЕ находки (судить их
  значило бы красить ВЕРНОЕ состояние, урок ADR-1073), но и нулём не
  считаются: до этой переписи их население не знал никто;
* **ПСЕВДОНИМ** — ``sys.modules``, взятый НЕ каноническим написанием
  (``import sys as s`` ⇒ ``s.modules[...]``; ``sm = sys.modules`` ⇒
  ``sm[...]``; ``from sys import modules`` ⇒ ``modules[...]``). Ось сверяет
  ``ast.unparse(node.value)`` со строкой ``"sys.modules"`` и псевдоним НЕ
  ВИДИТ ПО ПОСТРОЕНИЮ — это отдельный род, названный третьей строкой предела
  ADR-1354.

**ОХВАТ — ВХОД, а не константа** (урок ADR-1219: прибор с зашитым охватом не
умеет ответить на вопрос «а за ним?»). Умолчание ПЕЧАТАЕТСЯ.

**ТЕЛА БЕРУТСЯ НЕПЕРЕСЕКАЮЩИМИСЯ.** Дверь ``handle_forms`` обходит каждое
поданное тело через ``ast.walk`` и гасит повтор по тройке «(форма, имя,
ОБЛАСТЬ)». Подай мы и внешнюю функцию, и вложенную в неё — один и тот же зов
пришёл бы ДВАЖДЫ под двумя именами области, то есть население завысилось бы
в сторону НАХОДКИ. Поэтому подаются РОВНО внешние ``def``/``class`` (те, что
не вложены в другой ``def``/``class``), а операторы модульного уровня
добирает сама дверь (``_form_scopes``) — вместе это ПОЛНОЕ и
НЕПЕРЕСЕКАЮЩЕЕСЯ покрытие файла.

**Прибор только ЧИТАЕТ:** ни карточек (инв. #14), ни risk-логики, ни ``data/``,
ни одного пуша. Только stdlib (инв. #4).

Коды возврата: **0** — ЗАМЕР нуля С НАСЕЛЕНИЕМ · **1** — предмет НАЗВАН ·
**2** — НЕ ИЗМЕРЕНО с названной причиной.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util as _ilu
import json
import sys
from pathlib import Path

#: Охват ПО УМОЛЧАНИЮ. Это ВХОД (`--surface-glob`), и выбор ПЕЧАТАЕТСЯ.
DEFAULT_SURFACE_GLOBS = ("**/*.py",)

#: Каталоги, которые не несут исходников дерева. Отсев ОБЪЯВЛЕН, а не молчалив.
SKIP_PARTS = frozenset({".git", "__pycache__", ".pytest_cache", "node_modules",
                        ".venv", "venv", ".mypy_cache"})

#: Производитель ЕДИНСТВЕННОЙ двери разбора предмета (ADR-796).
PRODUCER_REL = "scripts/origin_tip_read_census.py"

#: Имя модуля, чей словарь загруженного и есть ручка без ввоза.
HANDLE_HOST = "sys"

#: Атрибут этого модуля — сам словарь.
HANDLE_ATTR = "modules"

#: Три границы ADR-1354 § «Решение» п. 6. Каждая СВОИМ числом.
BORDER_EXEC_MODULE = "exec_module"
BORDER_RELOAD = "importlib.reload"
BORDER_EVAL = "eval"

#: ⚠️ **ОБЪЯВЛЕНИЕ ОДНО.** Перечень границ нужен ДВУМ местам — разбору
#: (:func:`border_forms`) и своду отчёта (:func:`census`), — и первая редакция
#: набирала его в обоих. Два объявления одного перечня суть ДВА ПРАВИЛА:
#: мутация, убравшая границу из разбора, оставляла её в своде нулём, то есть
#: отчёт честно печатал «`eval` 0» о форме, которую уже никто не искал —
#: немота под видом ЗАМЕРА НУЛЯ. Нашёл это мутационный прогон #1540 (M13,
#: «убита НЕ ТЕМ»), и починка — ОДИН перечень, а не вторая сверка.
BORDER_FORMS = (BORDER_EXEC_MODULE, BORDER_RELOAD, BORDER_EVAL)

MEASURED_EXIT = 0
SUBJECT_EXIT = 1
UNMEASURED_EXIT = 2


def load_producer_door(root: Path):
    """Ввезти производителя и вернуть его ``handle_forms`` → ``(дверь, why)``.

    Дверь берётся ИЗ ДЕРЕВА, НАЗВАННОГО ВХОДОМ, а не по ``sys.path`` прибора:
    ответил бы второй — перепись судила бы предмет копией производителя,
    установленной на машине, а не той, о которой задан вопрос (дословно урок
    «усечённый клон», `.claude/rules/deployment.md`, поправка #1031).

    **Отсутствие двери есть ТРЕТИЙ исход, а не ноль** (инв. #17): перепись без
    двери разбора ответила бы «предмета нет», ничего не измерив, — тише
    красного отказа и потому опаснее (урок `pyflakes`, § «ЛИЧНОСТЬ ПРОЦЕССА»).
    """
    path = Path(root) / PRODUCER_REL
    if not path.exists():
        return None, (f"производителя `{PRODUCER_REL}` нет в дереве {root} — "
                      f"ЕДИНСТВЕННОЙ двери разбора предмета нет: НЕ ИЗМЕРЕНО")
    try:
        spec = _ilu.spec_from_file_location("_handle_form_producer", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                    # noqa: BLE001
        return None, (f"производитель `{PRODUCER_REL}` не ввезён "
                      f"({type(exc).__name__}: {exc}) — НЕ ИЗМЕРЕНО")
    door = getattr(mod, "handle_forms", None)
    if door is None:
        return None, (f"у производителя `{PRODUCER_REL}` нет двери "
                      f"`handle_forms` — судить предмет нечем: НЕ ИЗМЕРЕНО")
    return door, ""


def outer_bodies(tree: ast.AST) -> list:
    """Внешние ``def``/``class`` файла — ТЕЛА БЕЗ ПЕРЕСЕЧЕНИЙ.

    «Внешний» значит «не вложенный ни в один другой ``def``/``class``». Дверь
    обходит каждое поданное тело целиком, поэтому вложенные функции приходят
    вместе со своим внешним ровно один раз; подай мы их ещё и отдельно — тот
    же зов получил бы ДВЕ области и население выросло бы без единого нового
    байта в дереве.
    """
    holder = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    nested = {id(inner) for node in ast.walk(tree) if isinstance(node, holder)
              for inner in ast.walk(node) if inner is not node
              and isinstance(inner, holder)}
    return [n for n in ast.walk(tree)
            if isinstance(n, holder) and id(n) not in nested]


def _scope_nodes(tree: ast.AST) -> list:
    """``[(имя области, узлы)]`` — то же покрытие, что подаётся двери предмета.

    Собственные оси (границы, псевдоним) обязаны спрашиваться ТЕМ ЖЕ набором
    тел, что и предмет: спроси их другим — и три числа отчёта отвечали бы о
    РАЗНЫХ поверхностях, а читатель складывал бы их как одну.
    """
    out = [(b.name, list(ast.walk(b))) for b in outer_bodies(tree)]
    holder = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    top = [n for n in getattr(tree, "body", []) if not isinstance(n, holder)]
    out.append(("<модуль>", [m for n in top for m in ast.walk(n)]))
    return out


def _reload_names(tree: ast.AST) -> set:
    """Имена, которыми в ЭТОМ модуле зовётся ``importlib.reload`` голо.

    ``from importlib import reload as r`` делает ``r(mod)`` той же границей.
    Спрашивать род у ЛЮБОГО хвоста ``reload`` нельзя: ``x.reload()`` бывает
    методом чужого объекта, и зачесть его значило бы отвечать о числе МЕТОДОВ
    под видом числа границ.
    """
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "importlib":
            for alias in node.names:
                if alias.name == "reload":
                    out.add(alias.asname or alias.name)
    return out


def border_forms(tree: ast.AST) -> dict:
    """Три НАЗВАННЫЕ границы ADR-1354 → ``{форма: [{"where", "code"}]}``.

    Они НЕ находки и вердиктом не движут — судить их значило бы красить
    ВЕРНОЕ состояние (ADR-1073): ``exec_module`` наполняет УЖЕ взятую ручку,
    ``importlib.reload`` переисполняет байты ручки, уже судимой осью, ``eval``
    вычисляет выражение и пространства имён помощника не наполняет.

    Но нулём их население тоже не считается (инв. #17), и до этой переписи
    его не знал никто. Поэтому каждая граница идёт СВОИМ числом: сложи их — и
    «``eval`` в дереве нет вовсе» стало бы неотличимо от «``eval`` есть, а
    ``reload`` нет», то есть читатель получил бы сумму вместо трёх ответов.
    """
    bare_reload = _reload_names(tree)
    found = {form: [] for form in BORDER_FORMS}
    for scope, nodes in _scope_nodes(tree):
        for node in nodes:
            if not isinstance(node, ast.Call):
                continue
            dotted = ast.unparse(node.func)
            tail = dotted.rsplit(".", 1)[-1]
            if tail == BORDER_EXEC_MODULE:
                key = BORDER_EXEC_MODULE
            elif (dotted.endswith(".reload") and "importlib" in dotted) or (
                    isinstance(node.func, ast.Name)
                    and node.func.id in bare_reload):
                key = BORDER_RELOAD
            elif isinstance(node.func, ast.Name) and node.func.id == BORDER_EVAL:
                key = BORDER_EVAL
            else:
                continue
            found[key].append({"where": scope, "code": ast.unparse(node)[:120]})
    return found


def _host_aliases(tree: ast.AST) -> set:
    """Имена, под которыми в модуле ввезён сам ``sys`` (``import sys as s``).

    Канонического ``sys`` среди них НЕТ намеренно: его написание ось уже
    видит, и вернуть его сюда значило бы объявить псевдонимом то, что
    псевдонимом не является.
    """
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == HANDLE_HOST and alias.asname:
                    out.add(alias.asname)
    return out


def _dict_aliases(tree: ast.AST, hosts: set) -> set:
    """Имена, за которыми стои́т САМ словарь загруженного.

    Два пути: ``from sys import modules [as m]`` и присваивание
    ``sm = sys.modules`` (в том числе через псевдоним самого ``sys``).
    """
    out = set()
    canon = {HANDLE_HOST} | hosts
    for node in ast.walk(tree):
        if (isinstance(node, ast.ImportFrom) and node.module == HANDLE_HOST
                and not node.level):
            for alias in node.names:
                if alias.name == HANDLE_ATTR:
                    out.add(alias.asname or alias.name)
        elif (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == HANDLE_ATTR
                and isinstance(node.value.value, ast.Name)
                and node.value.value.id in canon):
            out.add(node.targets[0].id)
    return out


def alias_handle_forms(tree: ast.AST) -> list:
    """Ручка из ``sys.modules``, взятая НЕ каноническим написанием.

    Ось сверяет ``ast.unparse(node.value)`` со строкой ``"sys.modules"``
    ДОСЛОВНО, поэтому ``s.modules["x"]`` (псевдоним модуля), ``sm["x"]``
    (псевдоним словаря) и ``modules["x"]`` (``from sys import modules``) ей
    невидимы ПО ПОСТРОЕНИЮ. Это НЕ дефект оси и не её ослабление: канон она
    судит верно — это РОД, которого у неё нет, и третья строка предела
    ADR-1354 называет его прямо.

    Род у находки ОДИН — **НЕ ИЗМЕРЕНО**: ЧТО именно взято, из написания не
    следует, а разрешать имя в дереве здесь было бы ответом о другом вопросе
    (его задаёт ``_note_form`` производителя, и ключ псевдонимной формы ему не
    приходит вовсе).
    """
    hosts = _host_aliases(tree)
    dicts = _dict_aliases(tree, hosts)
    if not hosts and not dicts:
        return []
    out = []
    for scope, nodes in _scope_nodes(tree):
        for node in nodes:
            target = None
            if isinstance(node, ast.Subscript):
                target = node.value
            elif (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "get"):
                target = node.func.value
            if target is None:
                continue
            spelled = ast.unparse(target)
            if (isinstance(target, ast.Attribute)
                    and target.attr == HANDLE_ATTR
                    and isinstance(target.value, ast.Name)
                    and target.value.id in hosts):
                pass
            elif isinstance(target, ast.Name) and target.id in dicts:
                pass
            else:
                continue
            out.append({"where": scope, "spelled": spelled,
                        "code": ast.unparse(node)[:120]})
    return out


def collect_surface(root: Path, globs) -> tuple:
    """Охват → ``(пути, why)``. Пустой охват есть НЕ ИЗМЕРЕНО, а не ноль.

    Образец, не давший ни одного файла, НАЗЫВАЕТСЯ отдельно: «перепись
    прочитала ноль файлов» и «в дереве ноль находок» — РАЗНЫЕ утверждения, и
    склей их — немота поехала бы под видом замера.
    """
    seen, out = set(), []
    for pattern in globs:
        for path in sorted(Path(root).glob(pattern)):
            if not path.is_file():
                continue
            if SKIP_PARTS & set(path.relative_to(root).parts):
                continue
            rel = path.relative_to(root).as_posix()
            if rel not in seen:
                seen.add(rel)
                out.append(rel)
    if not out:
        return [], (f"охват ({', '.join(globs)}) не дал НИ ОДНОГО файла в "
                    f"дереве {root} — НЕ ИЗМЕРЕНО")
    return out, ""


def census(root: Path, globs, door_prefix: str) -> dict:
    """Перепись по охвату → отчёт с тремя РАЗНЫМИ числами."""
    door, why = load_producer_door(root)
    if door is None:
        return {"outcome": "unmeasured", "why": why}
    surface, why = collect_surface(root, globs)
    if not surface:
        return {"outcome": "unmeasured", "why": why}

    subject, borders, aliases, unreadable = [], [], [], []
    tally = {form: 0 for form in BORDER_FORMS}
    measured = 0
    for rel in surface:
        path = Path(root) / rel
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except Exception as exc:                                # noqa: BLE001
            unreadable.append({"file": rel, "why": (
                f"{type(exc).__name__}: {exc}")})
            continue
        measured += 1
        bodies = outer_bodies(tree)
        unopened, unresolved = door(bodies, getattr(tree, "body", []), root)
        for row in unopened:
            subject.append({"file": rel, "kind": "замер",
                            "why": (f"ручка `{row['name']}` формы "
                                    f"`{row['form']}` в `{row['where']}`: "
                                    f"байтов в дереве НЕТ — ЗАМЕР")})
        for row in unresolved:
            subject.append({"file": rel, "kind": "не измерено",
                            "why": row["why"]})
        for form, rows in border_forms(tree).items():
            tally[form] += len(rows)
            for row in rows:
                borders.append({"file": rel, "form": form, **row})
        for row in alias_handle_forms(tree):
            aliases.append({"file": rel, **row})

    #: Сверка путём ДОСЛОВНО, а не по имени файла: двух ``push_to_github.py``
    #: в разных каталогах мерка по имени схлопнула бы в один, то есть
    #: приписала бы охвату оси чужой файл и ЗАНИЗИЛА долг.
    #:
    #: ⚠️ Это ВЕРХНЯЯ граница того, что ось могла увидеть: она спрашивает
    #: форму не у всего модуля, а РОВНО у тел дверей ``enforce_delivery*`` и
    #: их местных помощников. Значит «ЗА охватом» = предмет − эта граница есть
    #: НИЖНЯЯ граница долга, и ошибается она в безопасную сторону.
    inside = [r for r in subject if r["file"] == door_prefix]
    return {"outcome": "measured", "surface": len(surface),
            "measured": measured, "unreadable": unreadable,
            "subject": subject, "subject_inside_axis_scope": len(inside),
            "borders": borders, "border_tally": tally, "aliases": aliases}


def exit_code_for(report: dict) -> int:
    """Три исхода различимы, и «не прочитано» нулём не считается."""
    if report.get("outcome") != "measured":
        return UNMEASURED_EXIT
    if report["subject"] or report["aliases"] or report["unreadable"]:
        return SUBJECT_EXIT
    return MEASURED_EXIT


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--surface-glob", action="append", default=None,
                    help="образец охвата (повторяемый); умолчание ПЕЧАТАЕТСЯ")
    ap.add_argument("--axis-door-module", default="push_to_github.py",
                    help="модуль, которым охват оси формы ОГРАНИЧЕН сегодня; "
                         "перепись отделяет его от населения ЗА охватом")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    globs = list(args.surface_glob) if args.surface_glob else list(
        DEFAULT_SURFACE_GLOBS)
    whence = "ВХОД" if args.surface_glob else "умолчание"
    report = census(root, globs, args.axis_door_module)
    report.update({"repo_root": str(root), "surface_globs": globs,
                   "surface_whence": whence,
                   "axis_door_module": args.axis_door_module})

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=list))
        return exit_code_for(report)

    print(f"охват: дерево {root} · образцы {whence}: {', '.join(globs)} · "
          f"охват оси формы сегодня — модуль {args.axis_door_module}")
    if report["outcome"] != "measured":
        print(f"❔ НЕ ИЗМЕРЕНО: {report['why']}")
        return UNMEASURED_EXIT

    print(f"РУЧКА МОДУЛЯ БЕЗ ВВОЗА — файлов в охвате: {report['surface']} · "
          f"разобрано: {report['measured']} · НЕ ПРОЧИТАНО: "
          f"{len(report['unreadable'])} (нулём не считается)")
    subject = report["subject"]
    measured_rod = [r for r in subject if r["kind"] == "замер"]
    unmeasured_rod = [r for r in subject if r["kind"] == "не измерено"]
    print(f"  ПРЕДМЕТ (судит ЕДИНСТВЕННАЯ дверь handle_forms): "
          f"{len(subject)} — из них ЗАМЕР {len(measured_rod)} · "
          f"НЕ ИЗМЕРЕНО {len(unmeasured_rod)}")
    print(f"  из предмета в файле сегодняшнего охвата оси "
          f"({report['axis_door_module']}): "
          f"{report['subject_inside_axis_scope']} (ВЕРХНЯЯ граница: ось "
          f"спрашивает не весь модуль, а тела дверей) · "
          f"ЗА охватом: {len(subject) - report['subject_inside_axis_scope']} "
          f"— НИЖНЯЯ граница долга, который ось не измеряла")
    for row in subject[:8]:
        print(f"  ◻️ {row['kind']:>12}  {row['file']} — {row['why'][:150]}")
    if len(subject) > 8:
        print(f"  … и ещё {len(subject) - 8} строк(и) предмета "
              f"(`--json`, ключ `subject`)")
    tally = report["border_tally"]
    print(f"  ТРИ НАЗВАННЫЕ ГРАНИЦЫ ADR-1354 (названный род, НЕ находки): "
          f"`{BORDER_EXEC_MODULE}` {tally[BORDER_EXEC_MODULE]} · "
          f"`{BORDER_RELOAD}` {tally[BORDER_RELOAD]} · "
          f"`{BORDER_EVAL}` {tally[BORDER_EVAL]}")
    aliases = report["aliases"]
    print(f"  ПСЕВДОНИМ `{HANDLE_HOST}.{HANDLE_ATTR}` (ось его НЕ ВИДИТ по "
          f"построению): {len(aliases)}")
    for row in aliases[:5]:
        print(f"  ◻️    псевдоним  {row['file']} · {row['where']} — "
              f"`{row['spelled']}` в `{row['code'][:80]}`")
    if len(aliases) > 5:
        print(f"  … и ещё {len(aliases) - 5} псевдоним(ов) "
              f"(`--json`, ключ `aliases`)")
    for row in report["unreadable"][:5]:
        print(f"  ❔ НЕ ПРОЧИТАНО  {row['file']} — {row['why'][:120]}")
    low = len(subject) + len(aliases)
    print(f"  НИЖНЯЯ ГРАНИЦА населения: {low} (предмет + псевдоним); "
          f"НЕ ПРОЧИТАНО {len(report['unreadable'])} и три границы "
          f"({sum(tally.values())}) в неё НЕ входят и нулём не считаются")
    print("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни risk-логики, "
          "ни data/, ни одного пуша —")
    return exit_code_for(report)


if __name__ == "__main__":
    sys.exit(main())
