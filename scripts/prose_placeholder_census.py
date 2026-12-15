#!/usr/bin/env python3
"""Перепись: ЗАГЛУШКА ВНУТРИ ПРОЗЫ — население формы, которую шестнадцатая дверь
не видит по построению (ADR-1283, находка цикла #1455).

**Зачем прибор.** Шестнадцатая дверь доставки (ADR-1239) судит строку, ВСЯ
содержательная часть которой есть токен-заглушка, и свой предел объявляет сама:
«Население формы „заглушка внутри прозы" НЕ ИЗМЕРЕНО и нулём это не считается».
15.12 у этого населения появился ПЕРВЫЙ ИЗМЕРЕННЫЙ ЧЛЕН, и пришёл он из
почти-аварии на пути к `main`: мёртвый цикл #1454 оставил в строке приёмки
заказа подстановочную переменную вместо числа мутаций. Нашёл её ЧЕЛОВЕК при
чтении — ни гейт, ни храповик о ней не сказали.

**Ось СВОЯ, и она ПРОВЕНАНСНАЯ.** Счёт пяти токенов `PLACEHOLDER_MARKS` внутри
прозы ПРОПУСТИЛ БЫ первого измеренного члена: его токен не совпадает ни с одним
из пяти. Поэтому вопрос другой — «кто производит это значение»: в позиции
доказательства стои́т ЗАГЛАВНОЕ ИМЯ, которого НЕ ПРОИЗВОДИТ НИЧТО В СИСТЕМЕ.
Три отвергнутые редакции и их замеры перечислены в самой двери разбора
(`spa_core/tests/_evidence_placeholder.py`, § «СЕМНАДЦАТАЯ ОСЬ»).

**Разбор — ЕДИНСТВЕННОЙ дверью.** Прибор своей копии правила не имеет: разойдись
она с дверью доставки — перепись мерила бы не то, что гейтит пуш.

**Охват — ВХОД, а не константа** (`--surface-root`, урок ADR-1219): вопрос «а за
этим корнем?» обязан быть задаваемым. Умолчание ПЕЧАТАЕТСЯ.

**Коды возврата.** 0 — предмет ПУСТ (ЗАМЕР нуля с названным охватом) · 1 —
предмет НАЗВАН · 2 — НЕ ИЗМЕРЕНО с причиной (корень не каталог, байты не
прочитаны, словарь кода пуст). Пустой словарь кода есть именно `unmeasured`:
на нём ось объявила бы заглушкой КАЖДЫЙ вердикт системы.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна ось не судит о свежести,
# часы не читаются, литеральных дат в сравнениях нет.
"""

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

#: Дверь разбора — та же, что у шестнадцатой оси доставки.
DOOR_REL = "spa_core/tests/_evidence_placeholder.py"

#: Умолчание охвата: страницы, которые человек читает как доказательство.
DEFAULT_SURFACE = ("docs", "nimbalyst-local", ".claude")

#: Умолчание корней кода: откуда спрашивается «кто производит это значение».
DEFAULT_CODE_ROOTS = ("spa_core", "scripts")


def load_door(repo_root: str):
    """``(модуль, причина)`` — ЕДИНСТВЕННАЯ дверь разбора из НАЗВАННОГО дерева."""
    path = Path(repo_root) / DOOR_REL
    try:
        spec = importlib.util.spec_from_file_location("_evph_census", path)
        if spec is None or spec.loader is None:
            return None, f"дверь разбора `{DOOR_REL}` не ввезена из {repo_root}"
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                            # noqa: BLE001
        return None, (f"дверь разбора `{DOOR_REL}` не ввезена "
                      f"({type(exc).__name__}: {exc})")
    for attr in ("prose_placeholder_rows", "code_produced_names",
                 "PROSE_INCIDENT_TOKEN"):
        if not hasattr(mod, attr):
            return None, (f"дверь `{DOOR_REL}` ввезена, но {attr!r} в ней нет "
                          f"— население НЕ ИЗМЕРИТЬ")
    return mod, None


def census(repo_root: str, surface_roots, code_roots):
    """Перепись по НАЗВАННОМУ охвату → словарь вердикта."""
    out = {
        "repo_root": repo_root,
        "surface_roots": list(surface_roots),
        "code_roots": list(code_roots),
        "scanned": 0,
        "subject": [],
        "weak": [],
        "unmeasured": [],
    }
    door, why = load_door(repo_root)
    if door is None:
        out["unmeasured"].append(why)
        return out

    produced, vocab_unmeasured = door.code_produced_names(
        [os.path.join(repo_root, r) for r in code_roots])
    out["unmeasured"].extend(vocab_unmeasured)
    out["code_names"] = len(produced)
    if not produced:
        out["unmeasured"].append(
            "словарь кода ПУСТ — на нём ось объявила бы заглушкой каждый "
            "вердикт системы; ответа о населении НЕТ")
        return out

    for rel in surface_roots:
        base = Path(repo_root) / rel
        if not base.is_dir():
            out["unmeasured"].append(
                f"{base}: НЕ ИЗМЕРЕНО — корень поверхности не каталог")
            continue
        seen = 0
        for page in sorted(base.rglob("*.md")):
            try:
                text = page.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                out["unmeasured"].append(
                    f"{page}: НЕ ИЗМЕРЕНО — байты не прочитаны: {exc}")
                continue
            seen += 1
            out["scanned"] += 1
            subject, weak = door.prose_placeholder_rows(text, produced)
            shown = os.path.relpath(page, repo_root)
            for row in subject:
                out["subject"].append(dict(row, page=shown))
            for row in weak:
                out["weak"].append(dict(row, page=shown))
        if seen == 0:
            out["unmeasured"].append(
                f"{base}: НЕ ИЗМЕРЕНО — ни одной страницы `*.md`")
    if out["scanned"] == 0 and not out["unmeasured"]:
        out["unmeasured"].append(
            "НЕ ИЗМЕРЕНО — поверхность пуста: корней не подано ни одного")
    return out


def verdict_code(out) -> int:
    """0 — предмет пуст (ЗАМЕР нуля) · 1 — предмет назван · 2 — НЕ ИЗМЕРЕНО.

    `unmeasured` ПЕРЕВЕШИВАЕТ пустой предмет и НЕ перевешивает непустой: нечем
    отличить «чисто» от «не смотрели», а названная находка остаётся находкой и
    при неполном охвате (нижняя граница сказана).
    """
    if out["subject"]:
        return 1
    if out["unmeasured"]:
        return 2
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo-root", default=os.getcwd(),
                    help="дерево, о котором отвечает перепись (ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface-root", action="append", default=None,
                    help="корень поверхности; можно несколько (ВХОД, не константа)")
    ap.add_argument("--code-root", action="append", default=None,
                    help="корень кода для словаря «кто производит значение»")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    args = ap.parse_args(argv)

    surface = args.surface_root or list(DEFAULT_SURFACE)
    code_roots = args.code_root or list(DEFAULT_CODE_ROOTS)
    declared = "НАЗВАН входом" if args.surface_root else "УМОЛЧАНИЕ"

    out = census(os.path.abspath(args.repo_root), surface, code_roots)
    code = verdict_code(out)
    out["exit_code"] = code

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return code

    print(f"охват: {declared} — {', '.join(surface)}; дерево {out['repo_root']}")
    print(f"корни кода: {', '.join(code_roots)} → заглавных имён "
          f"{out.get('code_names', 0)}")
    print(f"страниц `*.md` разобрано: {out['scanned']}")
    for row in out["subject"]:
        print(f"  🚨 ПРЕДМЕТ  {row['token']} — {row['page']}:{row['line']}")
    weak_why = {}
    for row in out["weak"]:
        weak_why[row["why"]] = weak_why.get(row["why"], 0) + 1
    for why, n in sorted(weak_why.items(), key=lambda kv: -kv[1]):
        print(f"  ◻️ слабая ось · {why}: {n}")
    for why in out["unmeasured"][:20]:
        print(f"  [НЕ ИЗМЕРЕНО] {why}")
    if len(out["unmeasured"]) > 20:
        print(f"  [НЕ ИЗМЕРЕНО] … и ещё {len(out['unmeasured']) - 20} причин(ы)")
    print(f"ВИЛКА населения: {len(out['subject'])} … "
          f"{len(out['subject']) + len(out['weak'])} — слабая ось есть ВЕРХНЯЯ "
          f"граница, а не находка")
    if code == 0:
        print("вердикт: предмет ПУСТ — и это ЗАМЕР нуля по НАЗВАННОМУ охвату, "
              "а не умолчание (код 0)")
    elif code == 1:
        print(f"вердикт: предмет НАЗВАН — {len(out['subject'])} (код 1)")
    else:
        print(f"вердикт: НЕ ИЗМЕРЕНО — {len(out['unmeasured'])} причин(а) "
              "названы (код 2); нулём это не считается")
    print("— прибор только ЧИТАЕТ: ни страниц, ни карточек, ни data/ не "
          "правит —")
    return code


if __name__ == "__main__":
    sys.exit(main())
