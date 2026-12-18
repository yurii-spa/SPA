#!/usr/bin/env python3
"""scripts/dynamic_import_battery_census.py — НАСЕЛЕНИЕ ФОРМЫ «БАТАРЕЯ ВВОЗИТ ПРИБОР ДИНАМИЧЕСКИ».

# LLM_FORBIDDEN

Вопрос, на который отвечает прибор
----------------------------------
«Сколько батарей дерева ввозят свой прибор не оператором `import` и не
загрузчиком по пути, а ДИНАМИЧЕСКИ — точечным именем в СТРОКЕ?»

Откуда взят вопрос
------------------
Карточка `inbox-izmerit-naselenie-formy-batareya-vvozit` (ADR-1302, цикл
#1483). Правка направления файловой двери разрешила 13 из 41 неразобранной
позиции, и у разрешения была названная цена: шесть привязок «прибор × батарея»
снято. Пять снятий верны, ШЕСТОЕ — настоящая привязка, снятая ЧУЖОЙ слепотой:

    spa_core/monitoring/rule_second_copy_census.py
      × spa_core/tests/test_literal_neighbour_row_control.py

Батарея прибор ДЕЙСТВИТЕЛЬНО исполняет — через
`__import__("spa_core.monitoring.rule_second_copy_census", fromlist=["x"])`.
Ни `battery_bindings` (искала оператор `import`), ни дверь роли пути (ищет
литерал ПУТИ) об этой форме не задавали НИ ОДНОГО вопроса. До ADR-1302 пару
держал СЛУЧАЙНЫЙ третий исход по позиции, и слепота была замаскирована.

Почему перечисление ПО ИМЕНИ МЕТОДА мерой НЕ является
-----------------------------------------------------
Дословно урок ADR-1074: совпадение по имени зова даёт ЛОЖНУЮ поверхность —
`__import__("tempfile")` и `__import__("ast")` суть зовы той же формы и к
приборам отношения не имеют (замер 18.12: литеральных динамических зовов в
батареях **184**, из них на прибор поверхности — **17**). Поэтому прибор
спрашивает АРГУМЕНТ зова и сверяет его с `subject_keys(rel)` — ТОЙ ЖЕ дверью,
которой батареи и привязываются.

Замер 2026-12-18 (цикл #1484, вершина `82b15286a9`, поверхность
`spa_core/tests/_population_verdict_surface.py`, 137 приборов)
-------------------------------------------------------------
* пар «прибор × батарея» в форме — **10**;
* из них НЕ ПРИВЯЗАНА НИ ОДНОЙ дверью до ADR-1303 — **8** (известным членом
  карточка называла РОВНО ОДИН: проза заказа не есть замер). Число снято
  ДИФФЕРЕНЦИАЛЬНО — привязанных пар `753 → 761`, ушедших `0`, — потому что
  после правки эта ось отвечает нулём ПО ПОСТРОЕНИЮ: третья дверь сама и
  привязывает такую пару. Прибор печатает СТОЯЧЕЕ население формы (10), а не
  исторический долг;
* третий исход — **52** зова в **37** файлах (точечное имя не литерал).

То есть «известный член РОВНО ОДИН» было верно про то, что кто-то ЗАМЕТИЛ, и
неверно про население: семь пар той же формы не видел никто.

Коды возврата
-------------
* **0** — ЗАМЕР НУЛЯ: форма в поверхности не встретилась ни разу;
* **1** — население НАЗВАНО (пары перечислены поимённо);
* **2** — НЕ ИЗМЕРЕНО с названной причиной (поверхность не прочитана).
"""

from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

_REPO = pathlib.Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from spa_core.monitoring import known_member_probe_census as kmp  # noqa: E402
from spa_core.tests import _population_verdict_surface as pvs  # noqa: E402

EXIT_ZERO = 0
EXIT_FOUND = 1
EXIT_UNMEASURED = 2


class Unmeasured(Exception):
    """Поверхность не прочитана — это НЕ «формы нет»."""


def surface_subjects(repo_root: pathlib.Path) -> tuple[list[str], str]:
    """Приборы поверхности — ВХОД меры, а не её умолчание (урок ADR-1219).

    Охват берётся у ЕДИНСТВЕННОГО объявления (`_population_verdict_surface`),
    а не перечисляется здесь заново: своя копия охвата не умеет состариться
    вместе с источником, и перепись хвалила бы охват, которого больше нет.
    """
    try:
        census = pvs.measure(str(repo_root))
    except Exception as exc:  # pragma: no cover - причина печатается
        raise Unmeasured(
            f"поверхность приборов НЕ ПРОЧИТАНА в {repo_root}: "
            f"{type(exc).__name__}: {exc}") from exc
    subjects = sorted({s.rel for s in census.subjects if s.outcome == pvs.IN_FORM})
    if not subjects:
        raise Unmeasured(
            f"поверхность приборов ПУСТА в {repo_root} — ноль здесь был бы "
            "свойством входа, а не дерева")
    return subjects, "spa_core/tests/_population_verdict_surface.py"


def measure(repo_root: pathlib.Path) -> dict:
    """Пары в форме, их сегодняшняя дверь и третий исход — одним проходом."""
    subjects, source = surface_subjects(repo_root)
    keymap: dict[str, set[str]] = {}
    for rel in subjects:
        for key in kmp.subject_keys(rel):
            keymap.setdefault(key, set()).add(rel)
    try:
        batteries = kmp.battery_files(repo_root)
    except kmp.Refused as exc:
        raise Unmeasured(str(exc)) from exc

    bound, unparsed = kmp.batteries_of(repo_root, subjects)
    labels, labels_why = _form_labels()
    rows: list[dict] = []
    third: list[dict] = []
    for battery in batteries:
        path = repo_root / battery
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            third.append({"battery": battery, "line": 0,
                          "why": f"НЕ РАЗОБРАН: {type(exc).__name__}: {exc}",
                          "form": _third_form(FORM_UNPARSED, labels, labels_why)})
            continue
        for site in kmp.dynamic_import_sites(tree):
            if site.outcome == kmp.DYN_UNMEASURED:
                third.append({
                    "battery": battery, "line": site.lineno, "why": site.why,
                    "form": _third_form(getattr(site, "form", None), labels,
                                        labels_why)})
                continue
            for rel in sorted(keymap.get(site.dotted or "", ())):
                rows.append({
                    "prober": rel, "battery": battery, "line": site.lineno,
                    "outcome": site.outcome, "why": site.why, "via": site.via,
                    "door_today": bound.get(rel, {}).get(battery) or "НЕ ПРИВЯЗАНА",
                })
    pairs = {(r["prober"], r["battery"]) for r in rows}
    unbound = {(r["prober"], r["battery"]) for r in rows
               if r["door_today"] == "НЕ ПРИВЯЗАНА"}
    return {
        "repo_root": str(repo_root), "surface_source": source,
        "subjects": len(subjects), "batteries": len(batteries),
        "rows": rows, "pairs": sorted(pairs), "unbound": sorted(unbound),
        "third": third, "unparsed_batteries": unparsed,
        # Ось РОДА названа отдельным значением: «ярлыки прочитаны у двери» и
        # «ярлыков нет» обязаны быть различимы у самого прибора, а не только в
        # каждой строке остатка.
        "form_axis": labels_why or "род ЧИТАЕТСЯ у двери (ADR-1305)",
        "form_axis_measured": not labels_why,
    }


#: Род ОСТАТКА, который производит САМ прибор, а не дверь: файл не разобран —
#: зова нет вовсе, и спрашивать о его форме нечего.
FORM_UNPARSED = "unparsed_file"

#: Ярлык этого рода живёт здесь по той же причине, по какой остальные живут у
#: двери: его производит тот, кто его ЗНАЕТ.
_UNPARSED_LABEL = "файл НЕ РАЗОБРАН"


def _form_labels() -> tuple[dict[str, str], str]:
    """Ярлыки родов — У ДВЕРИ, и её отсутствие есть ТРЕТИЙ ИСХОД (ADR-1305).

    Прежде род остатка добывался ПОДСТРОКОЙ из текста причины, и иглы таблицы
    были набраны под написание, которое правка цикла #1485 сняла как избыточный
    повтор: 21 зов из 42 стал «род НЕ РАЗОБРАН прибором» МОЛЧА. Поэтому ярлыки
    читаются у двери, а «у двери нет поля рода» называется вслух — это НЕ
    «родов нет» и НЕ «род разобран».
    """
    labels = getattr(kmp, "FORM_LABELS", None)
    if not isinstance(labels, dict) or not labels:
        return {}, ("род НЕ ИЗМЕРЕН: у двери нет словаря `FORM_LABELS` — "
                    "выводить род подстрокой из причины значило бы вернуть "
                    "предмет ADR-1305")
    return dict(labels), ""


def _third_form(site_form: str | None, labels: dict[str, str],
                why_unmeasured: str) -> str:
    """Род остатка — ЧИТАЕТСЯ у двери как ЗНАЧЕНИЕ, а не выводится из прозы.

    Исходов ТРИ, и они различимы (инв. #17): род НАЗВАН · род НЕ ИЗМЕРЕН с
    названной причиной (у двери нет поля либо нет ярлыка) · род производит САМ
    прибор (`FORM_UNPARSED`: зова нет вовсе, спрашивать о его форме нечего).
    """
    if site_form == FORM_UNPARSED:
        return _UNPARSED_LABEL
    if why_unmeasured:
        return why_unmeasured
    if site_form is None:
        return ("род НЕ ИЗМЕРЕН: у зова двери нет поля `form` — выводить род "
                "подстрокой из причины значило бы вернуть предмет ADR-1305")
    label = labels.get(site_form)
    if label is None:
        return (f"род НЕ ИЗМЕРЕН: дверь назвала род {site_form!r}, а ярлыка у "
                "неё для него нет")
    return label


def report(census: dict) -> list[str]:
    out = [
        f"Батареи, ввозящие прибор ДИНАМИЧЕСКИ (дерево {census['repo_root']}):",
        f"  охват (ВЫБОР НАПЕЧАТАН): {census['surface_source']} — "
        f"приборов {census['subjects']}, батарей {census['batteries']}",
        f"  пар «прибор × батарея» в форме: {len(census['pairs'])} · "
        f"из них НЕ ПРИВЯЗАНЫ НИ ОДНОЙ дверью: {len(census['unbound'])}",
        "  (ноль здесь — следствие ТРЕТЬЕЙ двери, ADR-1303, а не отсутствие "
        "долга: цена слепоты мерена ДИФФЕРЕНЦИАЛЬНО против чистой вершины и "
        "названа в решении — 8 пар)",
        f"  из них имя добыто ОДНИМ ХОПОМ (ADR-1304): "
        f"{sum(1 for r in census['rows'] if r.get('via') == kmp.VIA_HOP)} зов(ов) — "
        "литерал лежал в МОДУЛЬНОЙ КОНСТАНТЕ, и «какой модуль ввезён» есть чем сказать",
    ]
    for row in sorted(census["rows"], key=lambda r: (r["prober"], r["battery"], r["line"])):
        mark = "🚨" if row["door_today"] == "НЕ ПРИВЯЗАНА" else "✅"
        out.append(f"  {mark} {row['prober']} × {row['battery']}:{row['line']} — "
                   f"{row['outcome']} · дверь сегодня: {row['door_today']}")
    out.append(f"  [НЕ ИЗМЕРЕНО] {len(census['third'])} зов(ов) в "
               f"{len({t['battery'] for t in census['third']})} файл(ах): точечное имя "
               "НЕ ЛИТЕРАЛ — «ввоза нет» отсюда НЕ следует")
    forms: dict[str, int] = {}
    for item in census["third"]:
        forms[item.get("form", "род НЕ РАЗОБРАН прибором")] = 1 + forms.get(
            item.get("form", "род НЕ РАЗОБРАН прибором"), 0)
    for label, count in sorted(forms.items(), key=lambda kv: (-kv[1], kv[0])):
        out.append(f"      · {count} — {label}")
    out.append("      (долг НАЗВАН по родам, а не одним числом: ОДНО число "
               "неотличимо от «формы нет» и чинить его нечем)")
    out.append(f"      ось РОДА: {census['form_axis']}")
    if not census["pairs"]:
        out.append("  ✅ ЗАМЕР НУЛЯ: формы нет ни у одной пары поверхности")
    out.append("— прибор только ЧИТАЕТ: ни дерева, ни карточек, ни data/ —")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево замера; умолчание — дерево прибора, и оно ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = pathlib.Path(args.repo_root).resolve() if args.repo_root else _REPO
    if args.repo_root is None:
        print(f"дерево НЕ НАЗВАНО — умолчание: {root} (ВЫБОР НАПЕЧАТАН)")
    try:
        census = measure(root)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}")
        return EXIT_UNMEASURED
    if args.json:
        print(json.dumps(census, ensure_ascii=False, indent=2, sort_keys=True))
    for line in report(census):
        print(line)
    return EXIT_FOUND if census["pairs"] else EXIT_ZERO


if __name__ == "__main__":
    raise SystemExit(main())
