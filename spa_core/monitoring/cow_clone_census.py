#!/usr/bin/env python3
"""spa_core/monitoring/cow_clone_census.py — перепись зовов `cp` с флагом клона (ADR-1171).

ВОПРОС, И ОН ОДИН: есть ли в дереве зов `cp` с флагом `-c` (clonefile) МИМО единственной
двери `spa_core/utils/tree_clone.py`. Такой зов отвечает по-разному на macOS и на GNU
`cp` раннера, и разойдись обращение с флагом — вердикт сторожа начинает зависеть от
ХОСТА (класс `.claude/rules/deployment.md` § «GIT-ОКРУЖЕНИЕ в тестах»).

ЧЕМ МЕРИТСЯ. Только AST. Подстрокой нельзя: упоминание `cp -Rc` в докстринге или в
объяснении рядом зовом не является, и зачесть его значило бы повторить дефект, который
#1217 нашёл у СВОЕЙ ЖЕ пробы («искала имя двери ПОДСТРОКОЙ и зачла докстринг за зов»).
Байты НЕ ИСПОЛНЯЮТСЯ: исполнить файл, чтобы узнать, что он про себя говорит, значит
поверить ему на слово.

ИЗВЕСТНЫЕ ЧЛЕНЫ ВОСПРОИЗВОДЯТСЯ, иначе мера ПОДМЕНЯЕТ класс, а не сужает его (урок
ADR-1074). `KNOWN_CALLERS` — четыре сайта, которые до ADR-1171 задавали этот вопрос
каждый по-своему; после починки КАЖДЫЙ обязан звать дверь. Потерян хоть один ⇒ ОТКАЗ:
форма, ошибающаяся на известном члене, о населении не отвечает.

ТРИ ИСХОДА РАЗЛИЧИМЫ (инв. #17): предмет ПУСТ · предмет НАЗВАН поимённо · НЕ ИЗМЕРЕНО с
названной причиной (каталог не прочитан · файл не разобран · двери в дереве нет). «Файлов
разобрано ноль» — это `unmeasured`, а не «чисто»: пустая поверхность совпала бы с чистой.

ЧЕГО ПЕРЕПИСЬ НЕ ГОВОРИТ. Охват — каталоги `SOURCE_DIRS`; `landing/`, `docs/` и
`nimbalyst-local/` в него не входят, и это граница ОХВАТА, а не замер их пустоты.
Спрашивается ОДИН флаг (`-c`): население класса «вердикт зависит от диалекта `cp`» за его
пределами НЕ ИЗМЕРЕНО и нулём не считается. И видит она ОДИН хоп — зов `cp -Rc` за общим
помощником числится вне поверхности (та же граница, что у сторожа претензии
`injected-clock`).
"""

from __future__ import annotations

import argparse
import ast
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

#: Единственная дверь. Её собственные зовы `cp -c` / `cp -Rc` предметом НЕ являются.
DOOR_REL = "spa_core/utils/tree_clone.py"
#: Имя, зов которого считается обращением к двери.
DOOR_CALL = "clone_tree"

#: Каталоги охвата. Границу называем вслух — это НЕ замер пустоты остальных.
SOURCE_DIRS = ("spa_core", "scripts", "tests", "studio_shell", "research")

#: Файл, которому зов `cp` с флагом клона РАЗРЕШЁН, и причина — в самом словаре.
#: Это НЕ список умолчаний: исключение обязано быть ЗАРАБОТАННЫМ. Если названный файл
#: перестал содержать такой зов, перепись ОТКАЗЫВАЕТ — опустевшее исключение продолжало
#: бы прикрывать неизвестно что, и именно так списки исключений молча растут. Батарея
#: двери зовёт старую форму НАМЕРЕННО: её предмет — ДОКАЗАТЬ, что без флага та форма
#: умирает (положительный контроль аварии 46798083534), то есть зов мимо двери она не
#: совершает, а МЕРИТ.
SUBJECT_EXEMPT = {
    "spa_core/tests/test_tree_clone_door.py":
        "батарея самой двери: старая форма зовётся как положительный контроль аварии",
}

#: Сайты, задававшие вопрос каждый по-своему до ADR-1171. После починки КАЖДЫЙ зовёт
#: дверь; потерян хоть один — перепись ОТКАЗЫВАЕТ (мера, ошибающаяся на известном члене,
#: класс ПОДМЕНЯЕТ).
KNOWN_CALLERS = (
    "spa_core/tests/test_reach_door_evidence_census.py",
    "spa_core/monitoring/green_by_construction_census.py",
    "spa_core/monitoring/edition_cause.py",
)


def _is_clone_flag(token: str) -> bool:
    """Короткий флаг `cp`, несущий `c` (клон copy-on-write): `-c`, `-Rc`, `-cR`.

    Длинные опции (`--…`) исключены намеренно: у `cp` клон живёт только в коротком
    кластере, и считать `--copy-contents` клоном значило бы выдумать находку.
    """
    return token.startswith("-") and not token.startswith("--") and "c" in token[1:]


def _argv_parts(node: ast.AST) -> Optional[Dict[str, object]]:
    """Разбор `["cp", …]`: литеральные токены и ЧИСЛО нелитеральных. Иначе `None`.

    **Требовать литералов ЦЕЛИКОМ было бы ответом о мере, а не о дереве.** Первая
    редакция так и делала — и сцена поломки этой же пробы поймала её сразу: у настоящих
    сайтов пути складываются выражениями (`str(REPO / "spa_core")`, `os.path.join(...)`),
    поэтому «все элементы литералы» дало бы НОЛЬ находок при четырёх живых зовах, то есть
    соврало бы в сторону ЧИСТОГО — хуже, чем в сторону находки.

    Флаги при этом почти всегда литеральны, а нелитеральны ПУТИ. Поэтому правило
    называется вслух: судим по литеральным флагам, а зов, у которого литерального флага
    НЕТ ВОВСЕ при наличии нелитеральных элементов, — третий исход `unresolved`, а не ноль
    (инв. #17).
    """
    if not isinstance(node, (ast.List, ast.Tuple)) or not node.elts:
        return None
    head = node.elts[0]
    if not (isinstance(head, ast.Constant) and head.value == "cp"):
        return None
    literals: List[str] = []
    unknown = 0
    for el in node.elts[1:]:
        if isinstance(el, ast.Constant) and isinstance(el.value, str):
            literals.append(el.value)
        else:
            unknown += 1
    return {"literals": literals, "unknown": unknown,
            "literal_flags": [t for t in literals if t.startswith("-")]}


def _clone_calls(tree: ast.AST) -> List[Dict[str, object]]:
    """Зовы `cp` с ЛИТЕРАЛЬНЫМ флагом клона. Ответ — только о том, что видно."""
    found: List[Dict[str, object]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        for arg in list(node.args) + [kw.value for kw in node.keywords]:
            parts = _argv_parts(arg)
            if parts is None:
                continue
            flags = [t for t in parts["literal_flags"] if _is_clone_flag(t)]
            if flags:
                found.append({"line": getattr(node, "lineno", 0),
                              "literals": parts["literals"], "flags": flags})
    return found


def _unresolved_calls(tree: ast.AST) -> List[Dict[str, object]]:
    """Зовы `cp`, у которых НИ ОДНОГО литерального флага при нелитеральных элементах.

    Третий исход класса: сказать о таком зове «клона нет» значило бы подставить
    неизвестное нулём. Он печатается ВИЛКОЙ рядом с предметом, а не внутри него.
    """
    found: List[Dict[str, object]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        for arg in list(node.args) + [kw.value for kw in node.keywords]:
            parts = _argv_parts(arg)
            if parts is None or parts["literal_flags"] or not parts["unknown"]:
                continue
            found.append({"line": getattr(node, "lineno", 0),
                          "literals": parts["literals"], "unknown": parts["unknown"]})
    return found


def _calls_the_door(tree: ast.AST) -> bool:
    """Зовёт ли файл дверь. По AST: упоминание имени в тексте зовом не является."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Name) and fn.id == DOOR_CALL:
            return True
        if isinstance(fn, ast.Attribute) and fn.attr == DOOR_CALL:
            return True
    return False


def measure(repo_root: str | os.PathLike) -> dict:
    """Замер дерева. Дерево — ВХОД, и выбор ПЕЧАТАЕТСЯ зовущим (класс ADR-796)."""
    root = Path(repo_root)
    doc: Dict[str, object] = {
        "measured": False, "reason": None, "repo_root": str(root),
        "parsed": 0, "unparsed": [], "subject": [], "unresolved": [], "exempt": [],
        "door": "absent", "known_callers": {},
        "source_dirs": list(SOURCE_DIRS),
    }
    if not root.is_dir():
        doc["reason"] = f"НЕ ИЗМЕРЕНО: дерево не читается как каталог: {root}"
        return doc
    if not (root / DOOR_REL).is_file():
        doc["reason"] = (f"НЕ ИЗМЕРЕНО: единственной двери в дереве нет ({DOOR_REL}) — "
                         "спрашивать «мимо двери» не о чем")
        return doc
    doc["door"] = "present"

    parsed, unparsed, subject, unresolved, exempt = 0, [], [], [], []
    doors_calling: Dict[str, bool] = {}
    for sub in SOURCE_DIRS:
        base = root / sub
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            rel = path.relative_to(root).as_posix()
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
                unparsed.append({"file": rel, "why": f"{type(exc).__name__}: {exc}"})
                continue
            parsed += 1
            if rel in KNOWN_CALLERS:
                doors_calling[rel] = _calls_the_door(tree)
            if rel == DOOR_REL:
                continue                      # сама дверь предметом не является
            bucket = exempt if rel in SUBJECT_EXEMPT else subject
            for hit in _clone_calls(tree):
                bucket.append({"file": rel, **hit})
            for hit in _unresolved_calls(tree):
                unresolved.append({"file": rel, **hit})

    doc["parsed"], doc["unparsed"], doc["subject"] = parsed, unparsed, subject
    doc["unresolved"], doc["exempt"] = unresolved, exempt
    if parsed == 0:
        doc["reason"] = ("НЕ ИЗМЕРЕНО: разобрано НОЛЬ файлов — пустая поверхность "
                         "совпала бы с чистой")
        return doc

    # Исключение ОБЯЗАНО быть заработанным: опустевшее прикрывало бы неизвестно что.
    for rel, why in sorted(SUBJECT_EXEMPT.items()):
        if not (root / rel).is_file():
            doc["reason"] = (f"ОТКАЗ: исключение названо файлом, которого в дереве нет "
                             f"({rel}) — снять исключение, а не держать его мёртвым")
            return doc
        if not any(h["file"] == rel for h in exempt):
            doc["reason"] = (f"ОТКАЗ: исключение ОПУСТЕЛО — в {rel} зова `cp` с флагом "
                             f"клона больше нет, значит причина «{why}» больше не "
                             f"действует; снять исключение, а не держать его")
            return doc

    known: Dict[str, str] = {}
    for rel in KNOWN_CALLERS:
        if not (root / rel).is_file():
            known[rel] = "missing"
        elif doors_calling.get(rel):
            known[rel] = "calls_door"
        else:
            known[rel] = "no_door_call"
    doc["known_callers"] = known
    lost = [r for r, v in known.items() if v != "calls_door"]
    if lost:
        doc["reason"] = ("ОТКАЗ: известные члены не воспроизведены — "
                         + ", ".join(f"{r}: {known[r]}" for r in lost)
                         + "; форма, ошибающаяся на известном члене, класс ПОДМЕНЯЕТ")
        return doc

    doc["measured"] = True
    return doc


def verdict_line(doc: dict) -> str:
    """Одна строка вердикта — та же фраза у CLI и у пробы (своей копии нет)."""
    if not doc.get("measured"):
        return str(doc.get("reason") or "НЕ ИЗМЕРЕНО: причина не названа")
    subject = doc.get("subject") or []
    unres = doc.get("unresolved") or []
    tail = (f"разобрано {doc.get('parsed')} файл(ов), охват {'/'.join(SOURCE_DIRS)}, "
            f"известных членов {len(KNOWN_CALLERS)} из {len(KNOWN_CALLERS)} зовут дверь, "
            f"НЕ РАЗОБРАНО {len(doc.get('unparsed') or [])}, "
            f"флаг НЕ ЛИТЕРАЛЕН у {len(unres)} зов(ов) — вилка "
            f"{len(subject)} … {len(subject) + len(unres)}, "
            f"ЗАРАБОТАННЫХ исключений {len(SUBJECT_EXEMPT)} "
            f"({len(doc.get('exempt') or [])} зов(ов), причина у каждого в словаре)")
    if subject:
        names = "; ".join(f"{s['file']}:{s['line']} {s['flags']}" for s in subject[:8])
        return f"ПРЕДМЕТ {len(subject)}: зов `cp` с флагом клона МИМО двери — {names} ({tail})"
    return f"предмет ПУСТ: зова `cp` с флагом клона мимо двери нет ({tail})"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[2]),
                    help="дерево замера (умолчание ПЕЧАТАЕТСЯ)")
    ns = ap.parse_args(argv)
    doc = measure(ns.repo_root)
    print(f"дерево: {doc['repo_root']} (ВЫБОР НАПЕЧАТАН, не угадан)")
    print(verdict_line(doc))
    for item in (doc.get("unparsed") or [])[:10]:
        print(f"  [НЕ РАЗОБРАНО] {item['file']}: {item['why']}")
    if not doc.get("measured"):
        return 2
    return 1 if doc.get("subject") else 0


if __name__ == "__main__":
    sys.exit(main())
