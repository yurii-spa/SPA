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
                          "form": _third_form(FORM_UNPARSED, labels, labels_why),
                          # Зова нет вовсе — спрашивать о его префиксе нечего,
                          # и ноль кандидатов здесь был бы ЛОЖНЫМ исключением.
                          "narrowing": no_call_narrowing()})
            continue
        for site in kmp.dynamic_import_sites(tree):
            if site.outcome == kmp.DYN_UNMEASURED:
                third.append({
                    "battery": battery, "line": site.lineno, "why": site.why,
                    "form": _third_form(getattr(site, "form", None), labels,
                                        labels_why),
                    "narrowing": _narrowing(site, keymap)})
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
        # Ось СУЖЕНИЯ (ADR-1306) названа отдельным значением по той же причине,
        # что и ось рода: «префикс читается у двери» и «поля префикса у двери
        # нет» обязаны быть различимы у САМОГО прибора, а не только построчно.
        "prefix_axis": _prefix_axis(third),
        "prefix_axis_measured": all(
            t["narrowing"]["ground"] != GROUND_NO_FIELD for t in third),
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


#: ОСНОВАНИЕ сужения — ПОЛЕ, а не подстрока собственной прозы. Первая редакция
#: этого читателя спрашивала у себя `"нет поля `prefix`" in why`, то есть
#: доставала основание ПОДСТРОКОЙ из текста, который сама же и печатает, —
#: дословно предмет ADR-1305 на шаг выше: правка формулировки снимала бы разбор
#: МОЛЧА, и ни один сторож этого не сказал бы.
GROUND_NAMED = "prefix_named"        #: префикс НАЗВАН — сужение измерено
GROUND_NO_LITERAL = "no_literal"     #: литерального начала нет (сказала ДВЕРЬ)
GROUND_NO_FIELD = "door_has_no_field"  #: у двери нет поля (говорит ЧИТАТЕЛЬ)
GROUND_NO_CALL = "no_call_at_all"    #: файл не разобран — зова нет вовсе


def _prefix_axis(third: list[dict]) -> str:
    """Вердикт оси сужения о себе самой — ОДНОЙ строкой, из ЗНАЧЕНИЙ полей."""
    blind = [t for t in third
             if t["narrowing"]["ground"] == GROUND_NO_FIELD]
    if blind:
        return (f"сужение НЕ ИЗМЕРЕНО у {len(blind)} зов(ов): у двери нет поля "
                "`prefix` — это НЕ «начала нет» и НЕ «не сузили»")
    return "префикс ЧИТАЕТСЯ у двери как ЗНАЧЕНИЕ (ADR-1306)"


def excluded_by_prefix(third: list[dict]) -> list[dict]:
    """Остатки, ИЗМЕРЕННО не способные скрыть пару: под префиксом НЕТ приборов.

    Это единственное, что сужение вправе утверждать. Обратное направление
    («кандидат ровно один ⇒ он и ввезён») привязкой НЕ является — см.
    `known_member_probe_census.remainder_prefix`.
    """
    return [t for t in third
            if t["narrowing"]["ground"] == GROUND_NAMED
            and not t["narrowing"]["candidates"]]


#: Сколько кандидатов остаётся под префиксом — ЗНАЧЕНИЕ, а не вердикт. Ноль
#: здесь есть ИЗМЕРЕННОЕ исключение: прибор, не попадающий под префикс, этим
#: зовом ввезён быть не может. Любое ДРУГОЕ число — кандидаты, и НЕ привязка.
NARROW_UNMEASURED = None


def no_call_narrowing() -> dict:
    """Сужение у файла, который НЕ РАЗОБРАН: зова нет вовсе (ADR-1306).

    Отдельная дверь, а не словарь по месту: ноль кандидатов здесь был бы ЛОЖНЫМ
    исключением (зов, у которого был бы префикс, не существует), а своя копия
    формы стареет отдельно от `_narrowing` — и мутацию её рода не закрыла бы ни
    одна сцена, потому что собрать такой же словарь умеет и тест.
    """
    return {"prefix": None, "candidates": NARROW_UNMEASURED,
            "ground": GROUND_NO_CALL,
            "why": ("сужение НЕ ИЗМЕРЕНО: файл не разобран — зова, у которого "
                    "был бы префикс, нет")}


def _narrowing(site, keymap: dict) -> dict:
    """Сужение кандидатского набора ПРЕФИКСОМ остатка (ADR-1306).

    Исходов ЧЕТЫРЕ, и они различимы (инв. #17):

    * префикс НАЗВАН, кандидатов **0** — зов ИЗМЕРЕННО не может скрыть пару;
    * префикс НАЗВАН, кандидатов N — они перечислены, и привязкой это НЕ
      является даже при N = 1 (урок ADR-1299: «ровно один» есть кандидат, а не
      имя; объявить его привязкой значило бы ВЫДУМАТЬ находку);
    * литерального начала НЕТ — причина названа дверью, сужения нет;
    * у двери НЕТ ПОЛЯ `prefix` — причина названа ЧИТАТЕЛЕМ, и это не то же
      самое, что «начала нет»: вернуть сюда подстроку из прозы значило бы
      вернуть предмет ADR-1305 на новом месте.
    """
    if not hasattr(site, "prefix"):
        return {"prefix": None, "candidates": NARROW_UNMEASURED,
                "ground": GROUND_NO_FIELD,
                "why": ("сужение НЕ ИЗМЕРЕНО: у зова двери нет поля `prefix` — "
                        "доставать начало имени из текста причины значило бы "
                        "вернуть предмет ADR-1305")}
    prefix = site.prefix
    if prefix is None:
        return {"prefix": None, "candidates": NARROW_UNMEASURED,
                "ground": GROUND_NO_LITERAL,
                "why": (getattr(site, "prefix_why", "")
                        or "сужение НЕ ИЗМЕРЕНО: дверь не назвала причину")}
    hits = sorted({rel for key, rels in keymap.items()
                   if key.startswith(prefix) for rel in rels})
    return {"prefix": prefix, "candidates": hits,
            "ground": GROUND_NAMED, "why": ""}


def _narrowing_report(census: dict) -> list[str]:
    """Что сужение ИЗМЕРИЛО — и чего оно не утверждает ни при каком числе."""
    third = census["third"]
    excluded = excluded_by_prefix(third)
    named = [t for t in third if t["narrowing"]["ground"] == GROUND_NAMED]
    unmeasured = [t for t in third
                  if t["narrowing"]["ground"] != GROUND_NAMED]
    out = [
        f"      ось СУЖЕНИЯ (ADR-1306): префикс НАЗВАН у {len(named)} из "
        f"{len(third)} зов(ов) остатка, сужение НЕ ИЗМЕРЕНО у {len(unmeasured)}",
        f"      ВЕРХНЯЯ ГРАНИЦА скрытых пар: {len(third)} → "
        f"{len(third) - len(excluded)} — {len(excluded)} зов(ов) под своим "
        "префиксом НЕ ДЕРЖАТ НИ ОДНОГО прибора поверхности, то есть скрыть "
        "пару не могут; снятие ИЗМЕРЕНО, а не предположено",
    ]
    for item in sorted(excluded, key=lambda t: (t["battery"], t["line"])):
        out.append(f"      ⬜ НЕ МОЖЕТ СКРЫТЬ ПАРУ {item['battery']}:"
                   f"{item['line']} — под `{item['narrowing']['prefix']}` "
                   "приборов поверхности нет")
    for item in sorted((t for t in named if t["narrowing"]["candidates"]),
                       key=lambda t: (t["battery"], t["line"])):
        cands = item["narrowing"]["candidates"]
        out.append(f"      ◻️ КАНДИДАТЫ {len(cands)} {item['battery']}:"
                   f"{item['line']} — под `{item['narrowing']['prefix']}`: "
                   f"{', '.join(cands[:3])}"
                   f"{' …' if len(cands) > 3 else ''}")
    out.append("      СУЗИТЬ — НЕ ЗНАЧИТ РАЗРЕШИТЬ: «под префиксом ровно один "
               "кандидат» привязкой НЕ является, и ни одна строка выше пар не "
               "добавила (урок ADR-1299 — ложное имя СНИМАЕТ настоящую привязку, "
               "а выдуманное её ПРИДУМЫВАЕТ)")
    for item in sorted(unmeasured, key=lambda t: (t["battery"], t["line"])):
        out.append(f"      [НЕ ИЗМЕРЕНО] {item['battery']}:{item['line']} — "
                   f"{item['narrowing']['why']}")
    return out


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
    out.extend(_narrowing_report(census))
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
