#!/usr/bin/env python3
"""Население ВТОРОГО САЙТА класса «путь-данное читается как путь-инструмент».

ADR-1296. Первая дверь класса (ADR-1295, `battery_path_role`) судит ПРИВЯЗКУ
батареи к прибору и стои́т РАНЬШЕ. Внутри УЖЕ ПРИВЯЗАННОЙ батареи вопрос о роли
отдельного ЗОВА до ADR-1296 не задавался ни разу: `is_instrument_call` объявлял
зов «зовом прибора», если литерал пути встречался в subtree ЛЮБОГО аргумента,
поэтому `self.assertIn("scripts/foo.py", rows)` читался так же, как
`subprocess.run([sys.executable, "scripts/foo.py"])`.

Прибор ЧИТАЕТ и считает: предмет — зовы роли `mention` (путь лежит ДАННЫМ),
ВЕРХ ВИЛКИ — они же плюс `role_unread` (позиция НЕ РАЗОБРАНА, и зов прибором
считаться ПРОДОЛЖАЕТ — третий исход привязку не снимает, инв. #17).

Роль спрашивается ЕДИНСТВЕННОЙ дверью `known_member_probe_census
.instrument_call_role`, ввезённой ИЗ НАЗВАННОГО ДЕРЕВА (ADR-796): своя копия
разбора означала бы, что прибор меряет НЕ ту дверь, которую чинили.

Коды возврата: 0 — ЗАМЕР нуля · 1 — предмет назван · 2 — НЕ ИЗМЕРЕНО с причиной.
"""
from __future__ import annotations

import argparse
import ast
import collections
import importlib.util
import json
import pathlib
import sys

DOOR_REL = "spa_core/monitoring/known_member_probe_census.py"


class Unmeasured(Exception):
    """Третий исход: причина обязана быть НАЗВАНА, нулём это не считается."""


def load_door(root: pathlib.Path):
    """Дверь разбора ИЗ НАЗВАННОГО дерева, а не из `sys.path` (ADR-796)."""
    path = root / DOOR_REL
    if not path.is_file():
        raise Unmeasured(f"двери разбора нет в дереве: {path} отсутствует")
    try:
        spec = importlib.util.spec_from_file_location("spa_kmpc_call_role", path)
        mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
        sys.modules["spa_kmpc_call_role"] = mod
        spec.loader.exec_module(mod)                         # type: ignore[union-attr]
    except BaseException as exc:  # noqa: BLE001 — причина обязана быть названа
        raise Unmeasured(f"дверь разбора не ввозится: {type(exc).__name__}: {exc}") from exc
    for name in ("instrument_call_role", "path_occurrences_in_call",
                 "ROLE_TOOL", "ROLE_MENTION", "ROLE_UNREAD",
                 "subject_keys", "battery_bindings", "batteries_of",
                 "surface_subjects", "Refused",
                 "file_door_direction", "DIR_SOURCE", "DIR_SINK", "DIR_UNNAMED",
                 "_role_parents", "HORIZON_EXHAUSTED", "HORIZON_UNNAMED"):
        if not hasattr(mod, name):
            raise Unmeasured(
                f"у двери нет имени `{name}` — ось роли ЗОВА не проведена вовсе")
    return mod


def _dotted(func: ast.AST) -> str:
    chain: list[str] = []
    node = func
    while isinstance(node, ast.Attribute):
        chain.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        chain.append(node.id)
    return ".".join(reversed(chain))


def horizon_axis(mention: int, unread: int, resolved_tool: int,
                 resolved_mention: int, blind_unread: int,
                 blind_horizon: int) -> dict:
    """Ось ГОРИЗОНТА: что НАЗВАННЫЙ горизонт разрешил, и какой была вилка без него.

    Отдельной функцией, а не строками внутри обхода, по одной причине: это
    АРИФМЕТИКА, и у неё обязан быть свой убийца. Тождества, которые она держит,
    проверяются сценой без обхода дерева:

    * `resolved_total = resolved_tool + resolved_mention`;
    * `blind_subject_count = mention − resolved_mention` — упоминание,
      разрешённое горизонтом, ПРИШЛО в предмет, значит без горизонта его там не
      было;
    * `blind_fork_top = blind_subject_count + blind_unread` — верх вилки есть
      предмет ПЛЮС неразобранное, и это то же тождество, что у вилки класса.
    """
    blind_subject = mention - resolved_mention
    return {
        "named": "дерево батареи",
        "blind_unread": blind_unread,
        "blind_horizon_exhausted": blind_horizon,
        "resolved_tool": resolved_tool,
        "resolved_mention": resolved_mention,
        "resolved_total": resolved_tool + resolved_mention,
        "blind_fork_top": blind_subject + blind_unread,
        "blind_subject_count": blind_subject,
        "fork_top": mention + unread,
    }


def measure(root: pathlib.Path, *, subjects: list[str] | None = None) -> dict:
    """Перепись: зов × роль, по ПРИВЯЗАННЫМ парам «прибор × батарея»."""
    mod = load_door(root)
    source = "вход"
    if subjects is None:
        try:
            subjects, source = mod.surface_subjects(root)
        except mod.Refused as exc:
            raise Unmeasured(f"поверхность НЕ ПРОЧИТАНА: {exc}") from exc
    subjects = sorted(set(subjects))
    if not subjects:
        raise Unmeasured(
            "перечень приборов ПУСТ: ноль здесь был бы свойством входа, а не дерева")
    try:
        batteries, unparsed = mod.batteries_of(root, subjects)
    except mod.Refused as exc:
        raise Unmeasured(f"привязки НЕ ПРОЧИТАНЫ: {exc}") from exc

    roles = collections.Counter()
    addressees: dict[str, collections.Counter] = collections.defaultdict(
        collections.Counter)
    rows: list[dict] = []
    resolved_rows: list[dict] = []
    resolved = collections.Counter()
    blind_unread = 0
    blind_horizon = 0
    parents: dict[str, dict] = {}
    trees: dict[str, ast.AST] = {}
    bad: dict[str, str] = dict(unparsed)
    pairs = 0

    for rel in subjects:
        for battery in sorted(batteries.get(rel, {})):
            pairs += 1
            if battery not in trees:
                try:
                    trees[battery] = ast.parse(
                        (root / battery).read_text(encoding="utf-8"))
                except (OSError, SyntaxError, UnicodeDecodeError) as exc:
                    # ⚠️ Ветка НЕДОСТИЖИМА для `SyntaxError`, и это ИЗМЕРЕНО
                    # (мутация M22 цикла #1477 ВЫЖИЛА, причина названа): батарею,
                    # чей `ast.parse` падает, `batteries_of` тем же парсером уже
                    # не разобрал — она НЕ ПРИВЯЗАНА и лежит в `unparsed`, которым
                    # `bad` ЗАСЕВАЕТСЯ. Остаётся гонка ввода-вывода между двумя
                    # чтениями ОДНОГО файла, и сцены на неё нет. Ветка оставлена
                    # НАМЕРЕННО: снять её значило бы превратить гонку в молчаливый
                    # пропуск, то есть выдать НЕ ИЗМЕРЕНО за «судить нечего».
                    bad[battery] = f"{type(exc).__name__}: {exc}"
                    trees[battery] = None            # type: ignore[assignment]
            tree = trees[battery]
            if tree is None:
                continue
            keys = mod.subject_keys(rel)
            mods, funcs = mod.battery_bindings(tree, keys)
            path_strs = frozenset({rel, pathlib.PurePath(rel).name})
            # ГОРИЗОНТ роли НАЗВАН деревом батареи (ADR-1297). Прибор спрашивает
            # дверь ДВАЖДЫ — с названным горизонтом и без него — и это не сверка
            # меры с самой собой, а замер ЦЕНЫ ВХОДА: разница двух ответов и есть
            # население класса «горизонт исчерпан, а код выше горизонта есть».
            if battery not in parents:
                parents[battery] = mod._role_parents(tree)
            par = parents[battery]
            for call in ast.walk(tree):
                if not isinstance(call, ast.Call):
                    continue
                if not mod.path_occurrences_in_call(call, path_strs):
                    continue        # путь в аргументах не назван — не этот сайт
                dotted = _dotted(call.func) or "?"
                head = dotted.split(".")[0]
                names_it = (dotted in mods or head in mods
                            or ".".join(dotted.split(".")[:-1]) in mods
                            or (isinstance(call.func, ast.Name)
                                and call.func.id in funcs))
                if names_it:
                    continue        # True даёт ГОЛОВА зова, а не ветка пути
                role, why = mod.instrument_call_role(
                    call, mods, funcs, path_strs, scope=tree, par=par)
                blind, blind_why = mod.instrument_call_role(
                    call, mods, funcs, path_strs)
                roles[role] += 1
                addressees[dotted][role] += 1
                if blind == mod.ROLE_UNREAD:
                    blind_unread += 1
                    if mod.HORIZON_UNNAMED in blind_why:
                        blind_horizon += 1
                    if role != mod.ROLE_UNREAD:
                        resolved[role] += 1
                        resolved_rows.append({
                            "subject": rel, "battery": battery,
                            "line": getattr(call, "lineno", -1),
                            "callee": dotted, "role": role, "why": why,
                            "blind_why": blind_why,
                        })
                rows.append({
                    "subject": rel, "battery": battery,
                    "line": getattr(call, "lineno", -1),
                    "callee": dotted, "role": role, "why": why,
                })

    return {
        "schema": "spa-instrument-call-role-census/1",
        "repo_root": str(root),
        "surface_source": source,
        "subjects": len(subjects),
        "bound_pairs": pairs,
        "calls": sum(roles.values()),
        "roles": {mod.ROLE_TOOL: roles[mod.ROLE_TOOL],
                  mod.ROLE_MENTION: roles[mod.ROLE_MENTION],
                  mod.ROLE_UNREAD: roles[mod.ROLE_UNREAD]},
        "subject_count": roles[mod.ROLE_MENTION],
        "fork_top": roles[mod.ROLE_MENTION] + roles[mod.ROLE_UNREAD],
        "unparsed_batteries": bad,
        "horizon": horizon_axis(
            roles[mod.ROLE_MENTION], roles[mod.ROLE_UNREAD],
            resolved[mod.ROLE_TOOL], resolved[mod.ROLE_MENTION],
            blind_unread, blind_horizon),
        "horizon_rows": resolved_rows,
        "addressees": {name: dict(counter) for name, counter in
                       sorted(addressees.items(),
                              key=lambda kv: (-sum(kv[1].values()), kv[0]))},
        "rows": rows,
        "role_names": {"tool": mod.ROLE_TOOL, "mention": mod.ROLE_MENTION,
                       "unread": mod.ROLE_UNREAD},
    }


def format_report(r: dict, limit: int = 12) -> str:
    names = r["role_names"]
    lines = [
        f"РОЛЬ ЗОВА у привязанных батарей (дерево {r['repo_root']}):",
        f"  охват: приборов {r['subjects']} (поверхность: {r['surface_source']}) · "
        f"привязанных пар «прибор × батарея» {r['bound_pairs']}",
        f"  зовов, называющих путь АРГУМЕНТОМ (голова зова прибор НЕ называет): "
        f"{r['calls']}",
        f"  роли: инструмент {r['roles'][names['tool']]} · "
        f"УПОМИНАНИЕ (предмет) {r['roles'][names['mention']]} · "
        f"НЕ РАЗОБРАНО (зов прибором ОСТАЁТСЯ, верх вилки) "
        f"{r['roles'][names['unread']]}",
        f"  ВИЛКА населения: {r['subject_count']} … {r['fork_top']} — "
        "неразобранная позиция есть ВЕРХНЯЯ граница, а не находка",
    ]
    hz = r.get("horizon")
    if hz:
        lines += [
            f"  ГОРИЗОНТ роли НАЗВАН: {hz['named']} (ADR-1297) — цена входа "
            "ИЗМЕРЕНА тем же прибором, двумя зовами одной двери:",
            f"     при горизонте-ЗОВЕ неразобранных {hz['blind_unread']}, "
            f"из них «горизонт исчерпан» {hz['blind_horizon_exhausted']}",
            f"     названный горизонт РАЗРЕШИЛ {hz['resolved_total']}: "
            f"инструмент {hz['resolved_tool']} · упоминание {hz['resolved_mention']}",
            f"     ВИЛКА при горизонте-зове была {hz['blind_subject_count']} … "
            f"{hz['blind_fork_top']}",
        ]
        if not hz["resolved_total"]:
            lines.append("     ✅ ЗАМЕР нуля: названный горизонт не разрешил "
                         "НИ ОДНОЙ позиции — это замер, а не отсутствие оси")
    if r["unparsed_batteries"]:
        lines.append(f"  НЕ ИЗМЕРЕНО (батарей не разобрано): "
                     f"{len(r['unparsed_batteries'])}")
        for battery, why in sorted(r["unparsed_batteries"].items())[:5]:
            lines.append(f"     {battery} — {why}")
    if r["addressees"]:
        lines.append("  адресаты (кого зовут), по убыванию:")
        for name, counter in list(r["addressees"].items())[:limit]:
            parts = " · ".join(f"{role} {num}" for role, num in sorted(counter.items()))
            lines.append(f"     {name}: {parts}")
        if len(r["addressees"]) > limit:
            lines.append(f"     … и ещё {len(r['addressees']) - limit} адресат(ов) "
                         "(`--json`, ключ `addressees`)")
    subject_rows = [row for row in r["rows"] if row["role"] == names["mention"]]
    for row in subject_rows[:limit]:
        lines.append(f"  [предмет] {row['battery']}:{row['line']} → "
                     f"{row['callee']} ({row['why']}) — прибор {row['subject']}")
    if len(subject_rows) > limit:
        lines.append(f"  … и ещё {len(subject_rows) - limit} строк(и) предмета "
                     "(`--json`, ключ `rows`)")
    if not r["calls"]:
        lines.append("  ✅ ЗАМЕР нуля: ни один зов не называет путь прибора "
                     "аргументом — это замер, а не отсутствие вопроса")
    lines.append("— прибор только ЧИТАЕТ: ни детектора, ни его базы, "
                 "ни карточек, ни живого data/ —")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево замера (умолчание — дерево запущенного прибора, "
                         "и выбор ПЕЧАТАЕТСЯ)")
    ap.add_argument("--subjects", nargs="*", default=None,
                    help="перечень приборов (умолчание — перепись поверхности)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.repo_root:
        root = pathlib.Path(args.repo_root).resolve()
        chosen = "НАЗВАНО входом"
    else:
        root = pathlib.Path(__file__).resolve().parent.parent
        chosen = "УМОЛЧАНИЕ: дерево запущенного прибора"
    print(f"дерево: {root}  ({chosen})")
    if not root.is_dir():
        print(f"НЕ ИЗМЕРЕНО — названного дерева нет: {root}")
        return 2
    try:
        r = measure(root, subjects=args.subjects)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО — {exc}")
        return 2
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    print(format_report(r))
    return 1 if r["subject_count"] or r["unparsed_batteries"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
