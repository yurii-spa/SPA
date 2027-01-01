#!/usr/bin/env python3
"""ЦЕНА ЕДИНИЦЫ-ИМЕНИ у формы заголовка — ДВА направления ошибки (ADR-1381).

ADR-1376 установил несущую половину оси субъекта: форма, которая ИМЯ
объявляет, обязана сравниваться ПО ИМЕНИ, а не по СТРОКЕ заголовка, — строка
несёт СТАТУС, и на штатной ротации она рождала бы новое имя каждый день.
ADR-1380 завёл дверь `unit_names` и принял по ней `moment`. Заказ G1333 п. 1
(1) назвал следующей работой «дать извлекатель» ещё четырём формам и
потребовал у каждой СВОЙ замер населения.

**Этот прибор и есть тот замер, и он отвечает НЕ ТЕМ, чего ждал заказ.**
У единицы-ИМЕНИ ДВА направления ошибки, и они НЕ РАВНЫ по цене:

  (a) строка ЗАМЕНЕНА при ТОМ ЖЕ имени — предмет тот же, а единица-СТРОКА
      кричит `other_subject`. Имя было бы ВЕРНЕЕ: это ШУМ, который имя СНИМЕТ.
  (b) строка ДОБАВЛЕНА при ТОМ ЖЕ имени — предмет НОВЫЙ, и единица-СТРОКА
      отвечает ВЕРНО, а единица-ИМЯ СМОЛЧАЛА БЫ. Это МОЛЧАНИЕ, которое имя
      ПРИНЕСЁТ.

Считать только (a) значило бы мерить выгоду, не спросив о цене, — ровно та
односторонность, на которой стоит весь разбор «мера отвечает на СВОЙ вопрос,
а не на нужный». Замер 2027-01-01 (цикл #1570, история `SPA_mirror`, охват 40
страниц на форму): `date` 14 против **270** · `code_name` 2 против **21** ·
`path` 0/0 · `doc_number` ни одной пары. Поэтому ни одна из четырёх форм
извлекателя НЕ ПОЛУЧИЛА, и единица-СТРОКА у них ОСТАЁТСЯ — это ЗАМЕР, а не
пропуск.

ТРИ ИСХОДА РАЗЛИЧИМЫ (инв. #17):
  код 0 — ИЗМЕРЕНО: цена названа (в том числе ИЗМЕРЕННЫЙ ноль пар)
  код 1 — ЦЕНА НАЗВАНА: род (b) не пуст ⇒ принять имя значило бы ОСЛАБИТЬ
  код 2 — НЕ ИЗМЕРЕНО с названной причиной

⚠️ КЛОН СПРАШИВАЕТСЯ О СВОЕЙ СПОСОБНОСТИ ОТВЕЧАТЬ. Прод-клон и каждый его
worktree УСЕЧЕНЫ (`.claude/rules/deployment.md` § поправка #1031), а усечённый
граф отвечает «истории нет» КОДОМ 0 и без предупреждения. Усечение здесь —
ТРЕТИЙ ИСХОД, а не ответ; выбор клона ПЕЧАТАЕТСЯ.

⚠️ СВОЕЙ ДВЕРИ К GIT У ПРИБОРА НЕТ. Он зовёт ЕДИНСТВЕННУЮ дверь оси
(`edit_subject_provenance_census._git`): своя означала бы ВТОРУЮ личность,
читающую историю, и храповик провенанса ссылок (ADR-362/1112) был бы прав,
назвав её ростом долга. Ни одной ссылки ПО ИМЕНИ прибор не читает — стороны
приходят неизменяемыми sha из `git log` по пути.

⚠️ ЕДИНИЦА БЕРЁТСЯ У ПЕРЕПИСИ ФОРМ, А НЕ ВЫДУМЫВАЕТСЯ ЗДЕСЬ
(`heading_form_census.CANDIDATE_UNIT_NAMES`). Своя копия правила означала бы
ДВА правила, и вердикт был бы о копии, а не о той единице, которую приняли бы
(урок ADR-1330 п. 4).

Прибор только ЧИТАЕТ: ни байта не пишет, ни карточек, ни risk-логики, ни
`data/`.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

EXIT_MEASURED = 0
EXIT_COST_NAMED = 1
EXIT_UNMEASURED = 2

#: Сколько страниц формы берётся в охват по умолчанию. ВХОД, и он ПЕЧАТАЕТСЯ:
#: константа охвата была дефектом прибора ADR-1217 (ADR-1219), и повторять его
#: здесь значило бы лишить читателя вопроса «а на других страницах?».
DEFAULT_SCOPE_PAGES = 40

#: Сколько пар печатается поимённо; остальные — числом.
SAMPLES_NAMED = 6


def census_door():
    """ЕДИНСТВЕННАЯ дверь к формам и кандидатским единицам. Ввозится.

    Возвращает (модуль, причина-НЕ-ИЗМЕРЕНО). Исключение НЕ поднимается:
    «прибор форм не ввезён» обязано дойти до читателя третьим исходом.
    """
    try:
        import heading_form_census as census
    except Exception as exc:                                   # noqa: BLE001
        return None, (f"прибор форм заголовка не ввезён "
                      f"({type(exc).__name__}: {exc}) — НЕ ИЗМЕРЕНО")
    for name in ("CANDIDATE_UNIT_NAMES", "candidate_unit_names",
                 "ADOPTED_UNIT_FORMS", "classify", "headings_of",
                 "tree_heads", "axis_door"):
        if not hasattr(census, name):
            return None, (f"у прибора форм нет двери `{name}` — спрашивать "
                          f"единицу НЕЧЕМ, своей копии прибор не заводит: "
                          f"НЕ ИЗМЕРЕНО")
    return census, None


def history_completeness(git, root):
    """Способен ли клон отвечать об истории. (способен, причина).

    Усечение есть ТРЕТИЙ ИСХОД: на усечённом графе `git log` по пути молчит
    кодом 0, и «истории нет» неотличимо от «коммитов не было».
    """
    code, out, err = git(root, "rev-parse", "--is-shallow-repository")
    if code != 0:
        return False, (f"клон {root} о своей полноте не ответил (код {code}: "
                       f"{err.strip()[:80]}) — НЕ ИЗМЕРЕНО")
    if out.strip() == "true":
        return False, (f"клон {root} УСЕЧЁН (`is-shallow-repository` = true): "
                       f"на усечённом графе история пути молчит КОДОМ 0 — "
                       f"НЕ ИЗМЕРЕНО, а не «пар нет»")
    if out.strip() != "false":
        return False, (f"клон {root} ответил о полноте непонятным "
                       f"{out.strip()[:40]!r} — НЕ ИЗМЕРЕНО")
    return True, None


def pages_with_form(census, axis, measure_tree, form, surface):
    """Страницы дерева замера, несущие форму, и число её заголовков на каждой.

    Рубрика есть свойство ОХВАТА, поэтому повторяемость заголовка считается по
    ВСЕМУ охвату — ровно как в самой переписи, иначе «форма» была бы о другом
    множестве.
    """
    heads, _ = census.tree_heads(measure_tree)
    paths, unmeasured = census._walk(measure_tree, surface)
    seen = collections.Counter()
    per_page = {}
    for full in paths:
        rel = os.path.relpath(full, measure_tree)
        try:
            text = open(full, encoding="utf-8").read()
        except Exception as exc:                               # noqa: BLE001
            unmeasured.append(f"{rel}: не прочитана ({type(exc).__name__})")
            continue
        hs = census.headings_of(text, axis)
        per_page[rel] = hs
        for _num, head in hs:
            seen[head] += 1
    counts = collections.Counter()
    for rel, hs in per_page.items():
        for _num, head in hs:
            kind, why = census.classify(head, axis=axis, heads=heads,
                                        rubric_pages=2,
                                        pages_seen=seen[head])
            if why:
                unmeasured.append(f"{rel}: {why}")
                continue
            if kind == form:
                counts[rel] += 1
    return counts, heads, unmeasured


def _side(census, axis, heads, text, form, unit):
    """(строки формы, имена формы) у ОДНОЙ стороны пары.

    Повторяемость ВНУТРИ одной страницы рубрикой не делает — контроль судит
    один путь, а рубрика есть свойство охвата (правило самой переписи).
    """
    lines, names, why_all = set(), set(), []
    for _num, head in census.headings_of(text, axis):
        kind, why = census.classify(head, axis=axis, heads=heads,
                                    rubric_pages=2, pages_seen=1)
        if why:
            why_all.append(why)
            continue
        if kind != form:
            continue
        lines.add(head)
        names |= unit(head, heads)
    return lines, names, why_all


def measure(measure_tree, history_root, form, *, scope_pages, surface,
            git=None, census=None):
    """Замер цены единицы-ИМЕНИ у ОДНОЙ формы."""
    report = {
        "form": form,
        "measure_tree": measure_tree,
        "history_root": history_root,
        "scope_pages_input": scope_pages,
        "surface": list(surface),
        "unmeasured": [],
        "pairs": 0,
        "replaced": 0,
        "added": 0,
        "both": 0,
        "samples_replaced": [],
        "samples_added": [],
        "pages_in_scope": 0,
        "pages_with_form": 0,
        "headings_with_form": 0,
        # ⚠️ «ПАР РАЗОБРАНО» НА ВОПРОС НЕ ОТВЕЧАЕТ. Пара, на которой формы нет
        # вовсе либо единица-ИМЯ тоже назвала бы новое имя, РАЗНИЦЫ между
        # строкой и именем не щупает — она ВАКУУМНА, и зачесть её за
        # свидетельство значило бы объявить имя безопасным, ничего не измерив
        # (урок «обратная половина, НИЧЕГО не увидевшая, половиной не
        # является»). Поэтому пары считаются ТРЕМЯ числами, а не одним.
        "pairs_form_seen": 0,
        "pairs_discriminating": 0,
    }
    if census is None:
        census, why = census_door()
        if census is None:
            report["unmeasured"].append(why)
            return report
    axis, axis_why = census.axis_door()
    if axis is None:
        report["unmeasured"].append(axis_why)
        return report
    if git is None:
        if not hasattr(axis, "_git"):
            report["unmeasured"].append(
                "у прибора оси нет двери `_git` — историю спросить НЕЧЕМ, "
                "своей двери прибор не заводит: НЕ ИЗМЕРЕНО")
            return report
        git = axis._git

    ok, why = history_completeness(git, history_root)
    if not ok:
        report["unmeasured"].append(why)
        return report

    if form in census.ADOPTED_UNIT_FORMS:
        report["unmeasured"].append(
            f"форма {form} единицу-ИМЯ уже ПРИНЯЛА (`ADOPTED_UNIT_FORMS`) — "
            f"вопрос «какой ценой принять» у неё не стои́т: НЕ ИЗМЕРЕНО")
        return report
    unit = census.CANDIDATE_UNIT_NAMES.get(form)
    if unit is None:
        report["unmeasured"].append(
            f"у формы {form} кандидатского извлекателя не объявлено "
            f"(`CANDIDATE_UNIT_NAMES`) — мерить НЕЧЕМ: НЕ ИЗМЕРЕНО")
        return report

    counts, heads, unm = pages_with_form(census, axis, measure_tree, form,
                                         surface)
    report["unmeasured"].extend(unm)
    report["pages_with_form"] = len(counts)
    report["headings_with_form"] = sum(counts.values())
    scope = [rel for rel, _ in counts.most_common(scope_pages)]
    report["pages_in_scope"] = len(scope)

    for page in scope:
        code, out, err = git(history_root, "log", "--format=%H", "--", page)
        if code != 0:
            report["unmeasured"].append(
                f"{page}: история не прочитана (код {code}: "
                f"{err.strip()[:80]})")
            continue
        shas = out.split()
        for i in range(len(shas) - 1):
            after, before = shas[i], shas[i + 1]
            c1, t1, e1 = git(history_root, "show", f"{before}:{page}")
            c2, t2, e2 = git(history_root, "show", f"{after}:{page}")
            if c1 or c2:
                report["unmeasured"].append(
                    f"{page} {before[:9]}->{after[:9]}: сторона не прочитана "
                    f"({(e1 or e2).strip()[:60]})")
                continue
            report["pairs"] += 1
            l1, k1, w1 = _side(census, axis, heads, t1, form, unit)
            l2, k2, w2 = _side(census, axis, heads, t2, form, unit)
            report["unmeasured"].extend(w1 + w2)
            if not (l1 | l2):
                # формы на этой паре нет ВОВСЕ — вакуум, не наблюдение
                continue
            report["pairs_form_seen"] += 1
            new_lines = l2 - l1
            if not new_lines or (k2 - k1):
                # единица-ИМЯ тоже назвала бы новое имя ⇒ формы расходятся не
                # в этом, и пара предметом разбора не является
                continue
            report["pairs_discriminating"] += 1
            gone_names = [unit(g, heads) for g in (l1 - l2)]
            n_repl = sum(1 for n in new_lines if unit(n, heads) in gone_names)
            n_add = len(new_lines) - n_repl
            rec = {"page": page, "before": before[:9], "after": after[:9],
                   "replaced": n_repl, "added": n_add,
                   "names_seen": len(k1 | k2)}
            if n_repl and n_add:
                report["both"] += 1
            elif n_repl:
                report["replaced"] += 1
                if len(report["samples_replaced"]) < SAMPLES_NAMED:
                    report["samples_replaced"].append(rec)
            else:
                report["added"] += 1
                if len(report["samples_added"]) < SAMPLES_NAMED:
                    report["samples_added"].append(rec)
    return report


def verdict(report):
    """(код, строка). Цена НАЗВАНА ⇒ код 1; НЕ ИЗМЕРЕНО ⇒ код 2.

    ⚠️ «ПАР РАЗОБРАНО» НА ВОПРОС НЕ ОТВЕЧАЕТ, и первая редакция этого вердикта
    на том и ошиблась: у формы `path` она насчитала 32 пары, НИ ОДНОЙ
    различающей, и объявила «единицу-ИМЯ принять МОЖНО». Это ровно та подмена,
    против которой написан весь прибор — «не измерено», выданное за ответ.
    Поэтому зелёный вердикт требует РАЗЛИЧАЮЩИХ пар, а их отсутствие есть
    ВАКУУМ и своя строка.
    """
    if report["unmeasured"] and not report["pairs"]:
        return EXIT_UNMEASURED, (
            "НЕ ИЗМЕРЕНО: " + report["unmeasured"][0])
    silences = report["added"] + report["both"]
    if silences:
        return EXIT_COST_NAMED, (
            f"ЦЕНА НАЗВАНА: принять единицу-ИМЯ у формы {report['form']} "
            f"значило бы СНЯТЬ {report['replaced']} ложных тревог и ПРИНЕСТИ "
            f"{silences} молчаний — это ОСЛАБЛЕНИЕ (инв. #16), а не починка")
    if not report["pairs_discriminating"]:
        return EXIT_MEASURED, (
            f"ИЗМЕРЕНО и ВАКУУМНО: у формы {report['form']} в истории охвата "
            f"НИ ОДНОЙ пары, щупающей разницу между строкой и именем "
            f"(пар разобрано {report['pairs']}, форму видели на "
            f"{report['pairs_form_seen']}) — «оснований принять имя НЕТ», а "
            f"НЕ «имя безопасно»")
    return EXIT_MEASURED, (
        f"ИЗМЕРЕНО: молчаний имя не приносит (различающих пар "
        f"{report['pairs_discriminating']}, ложных тревог строки "
        f"{report['replaced']}) — единицу-ИМЯ принять МОЖНО, и решение об "
        f"этом есть отдельная строка в `unit_names`")


def render(report):
    out = []
    a = out.append
    a(f"ЦЕНА ЕДИНИЦЫ-ИМЕНИ У ФОРМЫ ЗАГОЛОВКА (ADR-1381)")
    a(f"  форма (ВХОД): {report['form']}")
    a(f"  дерево замера формы (ВЫБОР НАПЕЧАТАН): {report['measure_tree']}")
    a(f"  клон истории (ВЫБОР НАПЕЧАТАН): {report['history_root']}")
    a(f"  охват (ВХОД): {report['scope_pages_input']} страниц на форму · "
      f"поверхность {', '.join(report['surface'])}")
    if report["pages_with_form"]:
        a(f"  страниц с этой формой: {report['pages_with_form']} · "
          f"в охвате {report['pages_in_scope']} · заголовков формы "
          f"{report['headings_with_form']}")
    a(f"  пар вершин разобрано: {report['pairs']} · форму ВИДЕЛИ на "
      f"{report['pairs_form_seen']} · РАЗЛИЧАЮЩИХ строку и имя "
      f"{report['pairs_discriminating']}")
    a(f"  (a) строка ЗАМЕНЕНА при ТОМ ЖЕ имени — ложная тревога СТРОКИ, "
      f"имя её СНИМЕТ: {report['replaced']}")
    a(f"  (b) строка ДОБАВЛЕНА при ТОМ ЖЕ имени — предмет НОВЫЙ, имя "
      f"СМОЛЧАЛО БЫ: {report['added']}")
    a(f"  (c) оба рода в одной паре: {report['both']}")
    for label, key in (("a", "samples_replaced"), ("b", "samples_added")):
        for rec in report[key]:
            a(f"    ({label}) {rec['before']} -> {rec['after']}  "
              f"{rec['page']}  замен {rec['replaced']}, добавлений "
              f"{rec['added']}, имён ВИДЕЛ {rec['names_seen']}")
    if report["unmeasured"]:
        a(f"  НЕ ИЗМЕРЕНО: {len(report['unmeasured'])} — нулём это не "
          f"считается")
        for why in report["unmeasured"][:SAMPLES_NAMED]:
            a(f"    ❌ {why}")
    code, line = verdict(report)
    a(f"  вердикт: {line} (код {code})")
    a("— прибор только ЧИТАЕТ: ни байта не пишет, ни карточек, ни "
      "risk-логики, ни data/ —")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Цена единицы-ИМЕНИ у формы заголовка: ДВА направления "
                    "ошибки, и они не равны (ADR-1381).")
    ap.add_argument("--repo-root", default=os.getcwd(),
                    help="дерево, у которого спрашивается ФОРМА заголовка "
                         "(умолчание — текущий каталог; ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--history", default=None,
                    help="клон, у которого спрашивается ИСТОРИЯ (умолчание — "
                         "дерево замера; ВЫБОР ПЕЧАТАЕТСЯ). Усечённый клон "
                         "даёт НЕ ИЗМЕРЕНО, а не «пар нет»")
    ap.add_argument("--form", required=True,
                    help="форма заголовка (`date`, `code_name`, `path`, "
                         "`doc_number`)")
    ap.add_argument("--scope-pages", type=int, default=DEFAULT_SCOPE_PAGES,
                    help=f"сколько страниц формы брать в охват "
                         f"(умолчание {DEFAULT_SCOPE_PAGES}, ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface", action="append", default=None,
                    help="glob охвата относительно дерева; можно несколько. "
                         "Умолчание ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    surface = tuple(args.surface) if args.surface else ("**/*.md",)
    report = measure(args.repo_root, args.history or args.repo_root,
                     args.form, scope_pages=args.scope_pages,
                     surface=surface)
    code, _line = verdict(report)
    if args.json:
        report["verdict_code"] = code
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
