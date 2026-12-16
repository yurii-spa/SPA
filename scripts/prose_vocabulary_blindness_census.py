#!/usr/bin/env python3
"""Перепись: ОСЛЕПЛЕНИЕ СЛОВАРЯ семнадцатой оси — население формы, которую
ADR-1283 п. 9 объявил НЕ ИЗМЕРЕННОЙ (находка цикла #1461).

**Зачем прибор.** Семнадцатая ось доставки (ADR-1283, код 26) спрашивает
ПРОВЕНАНС: «кто ПРОИЗВОДИТ это значение». Отвечает она словарём
`_evidence_placeholder.code_produced_names`, а тот собран ГРЕПОМ ПО БАЙТАМ всех
`*.py` дерева — то есть на вопрос «производит ли система это значение» он
отвечает «встречается ли это имя где-нибудь в исходниках». Это РАЗНЫЕ вопросы,
и расхождение между ними ось ОСЛЕПЛЯЕТ: имя, которое код только УПОМИНАЕТ в
комментарии или докстринге, попадает в словарь наравне с тем, которое код
ПРОИЗВОДИТ. Цикл #1456 поймал это на СОБСТВЕННОМ якоре двери ДВАЖДЫ (у
константы и у абзаца комментария) и ввёл дисциплину «токен живёт собранным из
частей», но **население формы осталось НЕ ИЗМЕРЕННЫМ, и нулём это не
считалось**.

**Что прибор меряет.** Для каждой строки СЛАБОЙ ОСИ, отведённой причиной
«токен производится кодом системы», он спрашивает КОД СТРУКТУРОЙ (AST), чем
именно является там это имя:

* **ПРОИЗВОДСТВО** — имя (`Name`/`Attribute`/`def`/`class`/аргумент/импорт) либо
  СТРОКОВОЕ ЗНАЧЕНИЕ вне докстринга. Значение вердикта система производит именно
  строковым литералом (`return "RED"`), поэтому литерал здесь — производство, а
  не упоминание;
* **УПОМИНАНИЕ** — имя встречается ТОЛЬКО в комментариях и докстрингах. Проза о
  коде не производит ничего, и отвод по ней есть ОСЛЕПЛЕНИЕ.

Предмет переписи — ровно второй род.

**Прибор НЕ судит, ложен ли отвод.** Он называет КАНДИДАТОВ: ответ «ось
ослеплена на этом имени» и ответ «проза в этом месте есть заглушка» — РАЗНЫЕ
утверждения, и второе разрешает читатель страницы, а не мера. Замер цикла #1461
назвал всех кандидатов поимённо и проверил их ГЛАЗАМИ: все четверо оказались
ЛОЖНЫМИ (определение ярлыка, имя экрана, глагол в акценте, вердикт ревью), то
есть починка словаря AST-ом внесла бы в ЖИВОЙ гейт четыре ложных отказа —
см. ADR-1286.

**Разбор — ЕДИНСТВЕННОЙ дверью.** Своей копии правила прибор не имеет: и
слабая ось, и словарь берутся у `spa_core/tests/_evidence_placeholder.py` из
НАЗВАННОГО дерева. Разойдись копия с дверью — перепись мерила бы не ту ось,
которая гейтит пуш.

**Охват — ВХОД, а не константа** (`--surface-root` / `--code-root`, урок
ADR-1219): вопрос «а за этим корнем?» обязан быть задаваемым. Умолчание
ПЕЧАТАЕТСЯ.

**Коды возврата.** 0 — предмет ПУСТ (ЗАМЕР нуля с названным охватом) · 1 —
предмет НАЗВАН · 2 — НЕ ИЗМЕРЕНО с причиной (дверь не ввезена, корень не
каталог, словарь кода пуст, байты не разбираются). Файл `*.py`, который НЕ
РАЗБИРАЕТСЯ, есть именно `unmeasured` с названной причиной, а не молчаливый
пропуск: его имена исчезли бы из словаря, и прибор ошибся бы в сторону НАХОДКИ.

⚠️ **Проза этого файла НЕ НАБИРАЕТ ни одного токена-кандидата литералом** — тот
же запрет, что у двери (ADR-1283 п. 9): литерал попал бы в словарь `*.py` и
ослепил бы ось на имени, которое прибор только что назвал. Сцены пользуются
собранными из частей якорями.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна ось не судит о свежести,
# часы не читаются, литеральных дат в сравнениях нет.
"""

import argparse
import ast
import importlib.util
import io
import json
import os
import re
import sys
import tokenize
from pathlib import Path

#: Дверь разбора — та же, что у семнадцатой оси доставки.
DOOR_REL = "spa_core/tests/_evidence_placeholder.py"

#: Умолчание охвата: страницы, которые человек читает как доказательство.
DEFAULT_SURFACE = ("docs", "nimbalyst-local", ".claude")

#: Умолчание корней кода: те же, у которых ось спрашивает словарь.
DEFAULT_CODE_ROOTS = ("spa_core", "scripts")

#: Причина отвода, чьё население и меряется. Берётся СТРОКОЙ, потому что дверь
#: объявляет род именно текстом причины; разойдись он — перепись замолчит
#: (`unmeasured` ниже), а не объявит пустоту.
WEAK_WHY_VOCABULARY = "токен производится кодом системы"

#: ЗАГЛАВНОЕ имя — та же форма, что у двери.
_CODE_NAME = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*\b")


def load_door(repo_root: str):
    """``(модуль, причина)`` — ЕДИНСТВЕННАЯ дверь разбора из НАЗВАННОГО дерева."""
    path = Path(repo_root) / DOOR_REL
    try:
        spec = importlib.util.spec_from_file_location("_evph_blind", path)
        if spec is None or spec.loader is None:
            return None, f"дверь разбора `{DOOR_REL}` не ввезена из {repo_root}"
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                            # noqa: BLE001
        return None, (f"дверь разбора `{DOOR_REL}` не ввезена "
                      f"({type(exc).__name__}: {exc})")
    for attr in ("prose_placeholder_rows", "code_produced_names"):
        if not hasattr(mod, attr):
            return None, (f"дверь `{DOOR_REL}` ввезена, но {attr!r} в ней нет "
                          f"— ослепление НЕ ИЗМЕРИТЬ")
    return mod, None


def _docstring_constants(tree):
    """Множество ``id`` узлов-докстрингов: проза о коде, а не его значение."""
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", ())
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                out.add(id(body[0].value))
    return out


def produced_names_of_source(src: str):
    """``(имена, причина)`` — что исходник ПРОИЗВОДИТ, спрошено СТРУКТУРОЙ.

    Производством считается имя в структуре (идентификатор, определение,
    аргумент, импорт) и строковое ЗНАЧЕНИЕ вне докстринга. Комментарии в AST не
    попадают вовсе, докстринги отсеяны явно — поэтому «упоминание» сюда не
    входит ПО ПОСТРОЕНИЮ.

    Байты, которые не разбираются, дают ПУСТОЕ множество и НАЗВАННУЮ причину:
    молча вернуть пустоту значило бы выдать «не измерено» за «ничего не
    производит».
    """
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError) as exc:
        return set(), (f"байты не разбираются интерпретатором "
                       f"({type(exc).__name__}: {exc})")
    docs = _docstring_constants(tree)
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            out.update(_CODE_NAME.findall(node.id))
        elif isinstance(node, ast.Attribute):
            out.update(_CODE_NAME.findall(node.attr))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                               ast.ClassDef)):
            out.update(_CODE_NAME.findall(node.name))
        elif isinstance(node, ast.arg):
            out.update(_CODE_NAME.findall(node.arg))
        elif isinstance(node, ast.keyword) and node.arg:
            out.update(_CODE_NAME.findall(node.arg))
        elif isinstance(node, ast.alias):
            out.update(_CODE_NAME.findall(node.name))
            if node.asname:
                out.update(_CODE_NAME.findall(node.asname))
        elif isinstance(node, ast.ExceptHandler) and node.name:
            out.update(_CODE_NAME.findall(node.name))
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for nm in node.names:
                out.update(_CODE_NAME.findall(nm))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) not in docs:
                out.update(_CODE_NAME.findall(node.value))
    return out, None


def mentioned_names_of_source(src: str):
    """``(имена, причина)`` — что исходник только УПОМИНАЕТ: докстринги И комментарии.

    Вердикт «производство или упоминание» даёт одно ПРОИЗВОДСТВО: чего в нём
    нет, того код не производит. Эта дверь нужна не вердикту, а АДРЕСУ — чтобы
    кандидат нёс место, где имя упомянуто, а не только своё отсутствие.
    Комментарии поэтому СПРАШИВАЮТСЯ ОТДЕЛЬНО (`tokenize`): в AST их нет вовсе,
    и первая редакция прибора оставила у кандидата, упомянутого ТОЛЬКО в
    комментарии, пустой адрес — «упомянут в: —» читалось бы как «нигде», то
    есть как ДРУГОЙ род (имя, которого нет в коде совсем).

    Три исхода РАЗЛИЧИМЫ и здесь: имена · ЗАМЕР нуля · причина НАЗВАНА.
    Комментарии, которые не токенизируются, НЕ отменяют докстринги — причина
    называется, а собранное остаётся, потому что адрес неполный честнее
    пустого.
    """
    out, trouble = set(), []
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError) as exc:
        return set(), (f"байты не разбираются интерпретатором "
                       f"({type(exc).__name__}: {exc})")
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                out.update(_CODE_NAME.findall(doc))
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.COMMENT:
                out.update(_CODE_NAME.findall(tok.string))
    except (tokenize.TokenError, IndentationError, SyntaxError) as exc:
        trouble.append(f"комментарии не разобраны ({type(exc).__name__}: {exc})")
    return out, ("; ".join(trouble) or None)


def code_provenance(code_roots, suffix: str = "*.py"):
    """``(производит → файлы, упоминает → файлы, причины)`` по корням кода.

    Три исхода РАЗЛИЧИМЫ (инв. #17): непустое производство · пустое при пустых
    причинах (ЗАМЕР нуля) · причина НАЗВАНА. Нечитаемый и неразбираемый файл —
    именно причина, а не пропуск.
    """
    produced, mentioned, unmeasured = {}, {}, []
    for root in code_roots:
        base = Path(root)
        if not base.is_dir():
            unmeasured.append(f"{base}: НЕ ИЗМЕРЕНО — корень кода не каталог")
            continue
        seen = 0
        for p in sorted(base.rglob(suffix)):
            if ".git" in p.parts:
                continue
            try:
                src = p.read_text(encoding="utf-8", errors="ignore")
            except OSError as exc:
                unmeasured.append(f"{p}: НЕ ИЗМЕРЕНО — не прочитан: {exc}")
                continue
            seen += 1
            got, why = produced_names_of_source(src)
            if why:
                unmeasured.append(f"{p}: НЕ ИЗМЕРЕНО — {why}")
                continue
            for n in got:
                produced.setdefault(n, []).append(str(p))
            said, said_why = mentioned_names_of_source(src)
            if said_why:
                unmeasured.append(f"{p}: АДРЕС НЕПОЛОН — {said_why}")
            for n in said - got:
                mentioned.setdefault(n, []).append(str(p))
        if seen == 0:
            unmeasured.append(
                f"{base}: НЕ ИЗМЕРЕНО — ни одного файла по образцу {suffix}")
    return produced, mentioned, unmeasured


def census(repo_root: str, surface_roots, code_roots):
    """Перепись по НАЗВАННОМУ охвату → словарь вердикта."""
    out = {
        "repo_root": repo_root,
        "surface_roots": list(surface_roots),
        "code_roots": list(code_roots),
        "scanned": 0,
        "weak_vocabulary_rows": 0,
        "subject": [],
        "unmeasured": [],
        "produced_names": 0,
        "mention_only_names": 0,
    }
    door, why = load_door(repo_root)
    if door is None:
        out["unmeasured"].append(why)
        return out

    roots_abs = [Path(repo_root) / r for r in code_roots]
    vocabulary, vocab_why = door.code_produced_names(roots_abs)
    out["unmeasured"].extend(vocab_why)
    if not vocabulary:
        out["unmeasured"].append(
            "НЕ ИЗМЕРЕНО — словарь ЖИВОЙ двери пуст: на нём сама ось объявила "
            "бы заглушкой КАЖДЫЙ вердикт системы, и отвода, чьё ослепление "
            "меряется, не возникло бы ни одного")
        return out

    produced, mentioned, prov_why = code_provenance(roots_abs)
    out["unmeasured"].extend(prov_why)
    out["produced_names"] = len(produced)
    if not produced:
        out["unmeasured"].append(
            "НЕ ИЗМЕРЕНО — структурный словарь пуст при НЕПУСТОМ словаре "
            "двери: ответить «ось ослеплена на всём» значило бы выдать "
            "неразобранный код за измерение")
        return out
    out["mention_only_names"] = len(set(mentioned) - set(produced))

    for root in surface_roots:
        base = Path(repo_root) / root
        if not base.is_dir():
            out["unmeasured"].append(
                f"{base}: НЕ ИЗМЕРЕНО — корень поверхности не каталог")
            continue
        found_here = 0
        for p in sorted(base.rglob("*.md")):
            try:
                text = p.read_text()
            except (OSError, UnicodeDecodeError) as exc:
                out["unmeasured"].append(
                    f"{p}: НЕ ИЗМЕРЕНО — байты не прочитаны: {exc}")
                continue
            found_here += 1
            out["scanned"] += 1
            #: ПРЕДМЕТ семнадцатой оси тут не нужен: его судит сама ось
            #: (ADR-1283), а эта перепись спрашивает ТОЛЬКО род отвода.
            weak = door.prose_placeholder_rows(text, vocabulary)[1]
            for row in weak:
                if row.get("why") != WEAK_WHY_VOCABULARY:
                    continue
                out["weak_vocabulary_rows"] += 1
                token = row["token"]
                if token in produced:
                    continue
                out["subject"].append({
                    "page": str(p.relative_to(repo_root))
                            if str(p).startswith(repo_root) else str(p),
                    "line": row["line"],
                    "token": token,
                    "text": row["text"],
                    "mentioned_in": sorted(mentioned.get(token, []))[:3],
                })
        if found_here == 0:
            out["unmeasured"].append(
                f"{base}: НЕ ИЗМЕРЕНО — ни одной страницы `*.md`")

    if out["weak_vocabulary_rows"] == 0 and not out["unmeasured"]:
        out["unmeasured"].append(
            f"НЕ ИЗМЕРЕНО — отвода «{WEAK_WHY_VOCABULARY}» нет ни одного: "
            f"либо охват пуст, либо род причины у двери переименован, и "
            f"ослепление мерить не на чем")
    return out


def verdict_code(out) -> int:
    """0 — предмет пуст (ЗАМЕР нуля) · 1 — предмет назван · 2 — НЕ ИЗМЕРЕНО.

    `unmeasured` ПЕРЕВЕШИВАЕТ пустой предмет и НЕ перевешивает непустой: нечем
    отличить «чисто» от «не смотрели», а названный кандидат остаётся кандидатом
    и при неполном охвате (нижняя граница сказана).
    """
    if out["subject"]:
        return 1
    if out["unmeasured"]:
        return 2
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "перепись ослепления словаря").split("\n")[0])
    ap.add_argument("--repo-root", default=os.getcwd(),
                    help="дерево, о котором отвечает перепись (ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface-root", action="append", default=None,
                    help="корень поверхности; можно несколько (ВХОД)")
    ap.add_argument("--code-root", action="append", default=None,
                    help="корень кода, у которого спрашивается провенанс")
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
    print(f"корни кода: {', '.join(code_roots)} → ПРОИЗВОДИМЫХ имён "
          f"{out['produced_names']} · упоминаемых И НЕ производимых "
          f"{out['mention_only_names']}")
    print(f"страниц `*.md` разобрано: {out['scanned']} · отводов "
          f"«{WEAK_WHY_VOCABULARY}»: {out['weak_vocabulary_rows']}")
    for row in out["subject"]:
        print(f"  🚨 ОСЛЕПЛЕНИЕ  {row['token']} — {row['page']}:{row['line']}")
        print(f"       упомянут в: {', '.join(row['mentioned_in']) or '—'}")
        print(f"       строка: {row['text'][:140]}")
    for why in out["unmeasured"][:20]:
        print(f"  [НЕ ИЗМЕРЕНО] {why}")
    if len(out["unmeasured"]) > 20:
        print(f"  [НЕ ИЗМЕРЕНО] … и ещё {len(out['unmeasured']) - 20} причин(ы)")
    if code == 0:
        print(f"вердикт: ослеплений НЕТ — ЗАМЕР нуля по НАЗВАННОМУ охвату на "
              f"{out['weak_vocabulary_rows']} отвод(ах) (код 0)")
    elif code == 1:
        print(f"вердикт: ослеплений {len(out['subject'])} из "
              f"{out['weak_vocabulary_rows']} отводов (код 1) — это КАНДИДАТЫ: "
              f"ложен ли отвод, судит читатель страницы, а не прибор")
    else:
        print(f"вердикт: НЕ ИЗМЕРЕНО — {len(out['unmeasured'])} причин(а) "
              "названы (код 2); нулём это не считается")
    print("— прибор только ЧИТАЕТ: ни страниц, ни карточек, ни data/, ни "
          "словаря живой двери он не правит —")
    return code


if __name__ == "__main__":
    sys.exit(main())
