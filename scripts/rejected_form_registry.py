#!/usr/bin/env python3
"""ТРЕТИЙ ГЕЙТ НА ПРИНЯТИЕ ФОРМЫ — «а не отвергнута ли она уже?».

Принятие формы заголовка в ось субъекта (ADR-1375/1376) проходит сегодня через
ДВА механизированных гейта и ОДИН, который не спрашивал НИКТО, кроме
человеческой памяти:

============  ==================================  ==========================
гейт          вопрос                              кто спрашивает
============  ==================================  ==========================
население     сколько форма достаёт ВООБЩЕ        ``unclassified_form_population_census`` (ADR-1382)
цена единицы  какой ценой                         ``heading_unit_name_cost`` (ADR-1381)
**отвергнутое**  **не отвергнута ли она уже**     **ЭТОТ прибор** (до него — память)
============  ==================================  ==========================

**Зачем это понадобилось, и это ЗАМЕР, а не опасение.** Прибор населения
называет крупнейшим кандидатом форму ``invariant`` (номер инварианта
``CLAUDE.md``) — 258 заголовков у цикла #1573, вчетверо больше принятой
ADR-1378 формы. А ADR-1378 **ровно эту форму измерил поимённо и ОТВЕРГ ПО
СУЩЕСТВУ**: ``инв. #14``/``#16``/``#17`` суть ссылки на РОЛЬ правила, и выучи
ось такой форме — каждая страница, сославшаяся на инвариант #17, объявила бы
себя ОДНИМ СУБЪЕКТОМ с каждой другой. Запись об этом жила ПРОЗОЙ — в теле
ADR-1378 и в шапке переписи, — то есть гейт держался на том, что следующий цикл
эту прозу ПРОЧТЁТ и ВСПОМНИТ. Цикл #1572 чуть не принял форму, которую цикл
#1567 уже отверг.

**Механизируется ВОПРОС, а не решение.** Прибор форм не принимает, переписи не
правит и ничьего вердикта не меняет: он отвечает на один вопрос о ОДНОЙ форме и
называет ADR с ПРИЧИНОЙ. Решение остаётся за сессией и её ADR.

Роды ответа — ТРИ, и третий во второй НЕ схлопывается (инв. #17):

``rejected``
    Реестр форму НАЗЫВАЕТ, названный ADR в дереве ЕСТЬ и его байты несут ОБА
    объявленных якоря. Это ОТВЕРГНУТАЯ форма: принимать её — значит повторять
    работу, которую уже сделали и признали ложной.

``not_asked``
    Реестра форму НЕ называет. Это **«НЕ СПРАШИВАЛИ»**, а НЕ «принимать
    можно»: реестр есть перечень ОТВЕРГНУТОГО, а не перечень разрешённого, и
    отсутствие строки в нём не есть разрешение — это отсутствие наблюдения.

``unmeasured``
    Претензию реестра проверить НЕЧЕМ, и причина НАЗЫВАЕТСЯ: у записи нет
    причины · у записи нет ADR · названного ADR в дереве НЕТ · байты ADR не
    прочитаны · якоря в байтах ADR НЕТ · форма ОДНОВРЕМЕННО числится родом
    переписи (запись противоречит проводке). Ни один из шести исходом
    «отвергнута» не является.

**Претензия реестра СВЕРЯЕТСЯ С ДЕРЕВОМ, а не принимается на слово.** Запись,
назвавшая ADR, которого нет, и запись, назвавшая ADR, который этой формы не
касается, — это ``unmeasured`` с названной причиной. Без сверки реестр был бы
вторым местом, где живёт утверждение, и расходился бы с ADR молча — ровно тот
класс, против которого написаны оба соседних гейта.

**Своих дверей к грамматике у прибора нет ни одной.** Перечень кандидатских
форм — у прибора населения (``CANDIDATE_SHAPES``), перечень ПРОВЕДЁННЫХ родов —
у переписи (``FORM_ORDER``), и оба ввозятся ЕДИНСТВЕННЫМИ дверями. Скопируй
любой сюда — и под одним именем оказались бы ДВА перечня, расходящихся молча.

Коды возврата: 0 — ЗАМЕР (ни одна из опрошенных форм не отвергнута, в т. ч.
ЗАМЕР НУЛЯ) · 1 — ОТВЕРГНУТАЯ ФОРМА НАЗВАНА · 2 — НЕ ИЗМЕРЕНО с названной
причиной.
"""

from __future__ import annotations

import argparse
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

EXIT_MEASURED = 0
EXIT_REJECTED_NAMED = 1
EXIT_UNMEASURED = 2

#: Род ответа о ОДНОЙ форме. ТРИ, и «не спрашивали» не есть «можно».
KIND_REJECTED = "rejected"
KIND_NOT_ASKED = "not_asked"
KIND_UNMEASURED = "unmeasured"
KIND_ORDER = (KIND_REJECTED, KIND_NOT_ASKED, KIND_UNMEASURED)

#: РЕЕСТР ОТВЕРГНУТОГО — ЕДИНСТВЕННОЕ объявление, и каждая запись обязана
#: назвать ТРИ вещи (заказ G1337 п. 1 (1)): ФОРМУ · ADR, которым она отвергнута
#: · ПРИЧИНУ. Четвёртое поле — ЯКОРЯ: литералы, которые байты названного ADR
#: обязаны нести, чтобы претензия записи была проверяема деревом, а не принята
#: на слово. Якорей ДВА по построению: один называет ФОРМУ, второй — сам факт
#: отказа; совпади только первый, запись доказывала бы, что ADR форму упоминает,
#: а не что он её ОТВЕРГ.
REJECTED_FORMS = (
    {
        "form": "invariant",
        "adr": 1378,
        "reason": (
            "номер инварианта есть ссылка на РОЛЬ правила, а не на предмет "
            "страницы: выучи ось этой форме — и каждая страница, сославшаяся "
            "на инвариант #17, объявила бы себя ОДНИМ СУБЪЕКТОМ с каждой "
            "другой (разобрано поимённо: номером цикла не является НИ ОДИН "
            "из 287 заголовков кандидата)"),
        "anchors": ("инв. #14", "ОТВЕРГНУТ"),
    },
)


def population_door():
    """ЕДИНСТВЕННАЯ дверь к ПЕРЕЧНЮ КАНДИДАТСКИХ ФОРМ — ввозится, не копируется.

    Возвращает (модуль, причина-НЕ-ИЗМЕРЕНО). Исключение НЕ поднимается:
    «прибор населения не ввезён» обязано дойти до читателя третьим исходом.

    ⚠️ ВВОЗ ЛЕНИВЫЙ, И ЭТО УСЛОВИЕ РАБОТЫ, А НЕ СТИЛЬ: прибор населения ввозит
    ЭТОТ модуль своей дверью, и верхнеуровневый ввоз отсюда замкнул бы кольцо и
    уронил ОБА прибора на импорте.
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import unclassified_form_population_census as population
    except Exception as exc:                                # noqa: BLE001
        return None, (f"прибор населения не ввезён ({exc}) — перечень "
                      f"кандидатских форм спросить НЕЧЕМ, а своей копии "
                      f"перечня у гейта нет намеренно: он опрашивал бы СВОЙ "
                      f"список вместо того, по которому формы и предлагаются")
    if not hasattr(population, "CANDIDATE_SHAPES"):
        return None, ("у прибора населения нет двери 'CANDIDATE_SHAPES' — "
                      "гейт опрашивал бы СВОЙ перечень форм вместо чужого")
    return population, None


def wired_forms_door():
    """ЕДИНСТВЕННАЯ дверь к ПРОВЕДЁННЫМ родам переписи — ввозится, не копируется.

    Нужна ровно для одного вопроса: не называет ли реестр отвергнутой форму,
    которая В ОСЬ УЖЕ ПРОВЕДЕНА. Такая запись внутренне противоречива, и
    молчать о ней нельзя — «отвергнута» и «принята» об одной форме разом есть
    НЕ ИЗМЕРЕНО, а не одно из двух.
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import heading_form_census as census
    except Exception as exc:                                # noqa: BLE001
        return None, (f"перепись форм не ввезена ({exc}) — спросить, не "
                      f"проведена ли отвергнутая форма в ось, НЕЧЕМ")
    if not hasattr(census, "FORM_ORDER"):
        return None, ("у переписи нет двери 'FORM_ORDER' — перечень "
                      "ПРОВЕДЁННЫХ родов спросить нечем, а своей копии его у "
                      "гейта нет намеренно")
    return census, None


def adr_path(root, number):
    """Страница решения по номеру — (путь, причина-НЕ-ИЗМЕРЕНО).

    Имя файла решения несёт ещё и слаг, поэтому адрес ИЩЕТСЯ образцом, а не
    собирается из номера: собери — и «ADR есть, но назван иначе» стало бы
    неотличимо от «ADR нет».
    """
    hits = sorted(glob.glob(os.path.join(
        root, "docs", "decisions", f"ADR-{number}-*.md")))
    if not hits:
        return None, (f"названного ADR-{number} в дереве НЕТ "
                      f"(docs/decisions/ADR-{number}-*.md) — претензию записи "
                      f"проверить НЕЧЕМ")
    return hits[0], None


def entry_for(form, registry=REJECTED_FORMS):
    """Запись реестра о форме либо None. Ни одного вердикта здесь нет."""
    for entry in registry:
        if entry.get("form") == form:
            return entry
    return None


def entry_is_evidenced(entry, *, root):
    """СВЕРКА ПРЕТЕНЗИИ ЗАПИСИ С ДЕРЕВОМ — (проверяема ли, причина-НЕ-ИЗМЕРЕНО).

    Отвечает на ОДИН вопрос: несут ли байты названного записью решения ОБА её
    якоря, то есть проверяема ли деревом претензия «этот ADR эту форму отверг»,
    а не принята на слово. ``True`` значит «претензия СВЕРЕНА», и причина тогда
    ``None``; иначе причина НАЗВАНА и она одна из пяти (нет причины · нет ADR ·
    названного ADR в дереве НЕТ · байты не прочитаны · якоря нет либо он в
    байтах отсутствует).

    ⚠️ ВОПРОСА О ПРОВОДКЕ ФОРМЫ ЗДЕСЬ НЕТ НИ ОДНОГО, И ЭТО НАЗВАННЫЙ ВЫБОР.
    Он задаётся ОТДЕЛЬНО и ЗОВУЩИМ, потому что у двух читателей реестра он
    РАЗНЫЙ: прибору населения (тот, кто форму ПРЕДЛАГАЕТ) «форма ещё и
    проведена» есть внутреннее противоречие записи, то есть ``unmeasured``, а
    точке ПРИНЯТИЯ (``heading_form_census.ADOPTED_UNIT_FORMS``) — ровно та
    НАХОДКА, ради которой гейт туда и проведён (ADR-1386). Склей два вопроса в
    один — и второй читатель получил бы «НЕ ИЗМЕРЕНО» там, где у него находка,
    то есть гейт молчал бы о предмете, ради которого поставлен.

    Дверь ОДНА на обоих читателей: своя копия сверки якорей означала бы ДВА
    правила принятия претензии, расходящихся молча (урок ADR-1326).
    """
    form = entry.get("form")
    reason = (entry.get("reason") or "").strip()
    if not reason:
        return False, (
            f"запись о форме {form!r} не назвала ПРИЧИНУ — «отвергнута» без "
            f"причины нечем отличить от вкуса, и принять такой отказ значило "
            f"бы поверить ему на слово")
    number = entry.get("adr")
    if not number:
        return False, (
            f"запись о форме {form!r} не назвала ADR — утверждение без "
            f"адреса перемерить нечем")

    path, why = adr_path(root, number)
    if path is None:
        return False, why
    try:
        with open(path, "r", encoding="utf-8") as fh:
            body = fh.read()
    except Exception as exc:                                # noqa: BLE001
        return False, (
            f"байты ADR-{number} не прочитаны ({exc}) — претензию записи "
            f"сверить с деревом нечем")
    anchors = tuple(entry.get("anchors") or ())
    if not anchors:
        return False, (
            f"запись о форме {form!r} не назвала ни одного ЯКОРЯ — претензия "
            f"«этот ADR эту форму отверг» осталась бы непроверяемой")
    missing = [a for a in anchors if a not in body]
    if missing:
        return False, (
            f"байты ADR-{number} НЕ НЕСУТ якор(я/ей) {missing!r} — запись "
            f"называет решение, текст которого этого отказа не содержит; "
            f"«назван ADR» и «этот ADR форму отверг» суть РАЗНЫЕ утверждения")

    return True, None


def rejection_verdict(form, *, root, registry=REJECTED_FORMS, census=None):
    """ОТВЕТ О ОДНОЙ ФОРМЕ — (род, запись, причина).

    ``census`` — модуль переписи для вопроса о проведённых родах; None значит
    «спросить дверью». Передаётся он ради сцен, а не ради удобства: подменить
    дверь в пробе иначе нечем.
    """
    entry = entry_for(form, registry)
    if entry is None:
        return KIND_NOT_ASKED, None, (
            f"реестр отвергнутого формы {form!r} НЕ НАЗЫВАЕТ — это «НЕ "
            f"СПРАШИВАЛИ», а НЕ «принимать можно»: реестр перечисляет "
            f"ОТВЕРГНУТОЕ, и отсутствие строки в нём разрешением не является")

    ok, why = entry_is_evidenced(entry, root=root)
    if not ok:
        return KIND_UNMEASURED, entry, why

    if census is None:
        census, why = wired_forms_door()
        if census is None:
            return KIND_UNMEASURED, entry, why
    if form in tuple(census.FORM_ORDER):
        return KIND_UNMEASURED, entry, (
            f"форма {form!r} ОДНОВРЕМЕННО числится родом переписи "
            f"(FORM_ORDER) — запись реестра противоречит проводке, и "
            f"«отвергнута» с «принята» об одной форме разом есть НЕ "
            f"ИЗМЕРЕНО, а не одно из двух")

    return KIND_REJECTED, entry, (
        f"форма {form!r} ОТВЕРГНУТА ADR-{entry.get('adr')}: "
        f"{(entry.get('reason') or '').strip()}")


def measure(root, forms=None, *, registry=REJECTED_FORMS, census=None,
            population=None):
    """Отчёт: род ответа по КАЖДОЙ опрошенной форме.

    Перечень форм — ВХОД; None значит «взять кандидатские формы у прибора
    населения ЕДИНСТВЕННОЙ дверью», и ВЫБОР ПЕЧАТАЕТСЯ.
    """
    report = {
        "root": os.path.abspath(root),
        "forms_source": None,
        "forms": [],
        "answers": [],
        "tally": {k: 0 for k in KIND_ORDER},
        "registry_size": len(registry),
        "unmeasured": [],
    }
    if forms is None:
        if population is None:
            population, why = population_door()
            if population is None:
                report["forms_source"] = "НЕ ИЗМЕРЕНО"
                report["unmeasured"].append(why)
                return report
        forms = tuple(name for name, _p, _w in population.CANDIDATE_SHAPES)
        report["forms_source"] = (
            "умолчание: кандидатские формы прибора населения "
            "(CANDIDATE_SHAPES, ADR-1382)")
    else:
        forms = tuple(forms)
        report["forms_source"] = "ВХОД --forms"
    report["forms"] = list(forms)

    for form in forms:
        kind, entry, why = rejection_verdict(
            form, root=root, registry=registry, census=census)
        report["tally"][kind] += 1
        report["answers"].append({
            "form": form,
            "kind": kind,
            "adr": (entry or {}).get("adr"),
            "why": why,
        })
        if kind == KIND_UNMEASURED:
            report["unmeasured"].append(f"{form}: {why}")

    #: Записи реестра, о форме которых никто не спрашивал, — НЕ находка, но и
    #: не пустота: реестр может называть форму, которой в перечне кандидатов
    #: сегодня нет, и молчать об этом значило бы выдать «не спрашивали» за
    #: «такой записи нет».
    report["registry_unasked"] = [
        e.get("form") for e in registry if e.get("form") not in set(forms)]
    return report


def verdict(report):
    """(код, строка). Находки и НЕ ИЗМЕРЕНО не сливаются."""
    if report["forms_source"] == "НЕ ИЗМЕРЕНО":
        why = report["unmeasured"][0] if report["unmeasured"] else \
            "перечень форм не добыт, причина не названа"
        return EXIT_UNMEASURED, f"НЕ ИЗМЕРЕНО: {why}"
    t = report["tally"]
    if t[KIND_REJECTED]:
        named = ", ".join(
            f"{a['form']} (ADR-{a['adr']})"
            for a in report["answers"] if a["kind"] == KIND_REJECTED)
        return EXIT_REJECTED_NAMED, (
            f"ОТВЕРГНУТАЯ ФОРМА НАЗВАНА: {named} — принимать её значит "
            f"повторять работу, уже признанную ложной; НЕ СПРАШИВАЛИ про "
            f"{t[KIND_NOT_ASKED]}, НЕ ИЗМЕРЕНО {t[KIND_UNMEASURED]}")
    if t[KIND_UNMEASURED]:
        return EXIT_UNMEASURED, (
            f"НЕ ИЗМЕРЕНО у {t[KIND_UNMEASURED]} форм(ы): "
            f"{report['unmeasured'][0]}")
    if not report["forms"]:
        return EXIT_MEASURED, (
            "ЗАМЕР НУЛЯ: опрошено НОЛЬ форм — «реестр чист» о них НЕ сказано, "
            "сказано «спрашивать было не о чем»")
    return EXIT_MEASURED, (
        f"ЗАМЕР: ни одна из {len(report['forms'])} опрошенных форм реестром "
        f"отвергнутого НЕ НАЗВАНА — это «НЕ СПРАШИВАЛИ» у всех, а НЕ "
        f"«принимать можно»")


def render(report):
    out = []
    a = out.append
    a("РЕЕСТР ОТВЕРГНУТОГО — ТРЕТИЙ ГЕЙТ НА ПРИНЯТИЕ ФОРМЫ (ADR-1385)")
    a(f"  дерево (ВЫБОР НАПЕЧАТАН): {report['root']}")
    a(f"  перечень форм (ВЫБОР НАПЕЧАТАН): {report['forms_source']}")
    a(f"  записей в реестре: {report['registry_size']}")
    for ans in report["answers"]:
        mark = {KIND_REJECTED: "🚨", KIND_NOT_ASKED: "◻️",
                KIND_UNMEASURED: "❌"}[ans["kind"]]
        a(f"  {mark} {ans['form']:12s} {ans['kind']:12s} {ans['why']}")
    if report.get("registry_unasked"):
        a(f"  ⚠️ реестр называет формы, о которых НЕ СПРАШИВАЛИ в этом "
          f"прогоне: {', '.join(report['registry_unasked'])}")
    code, line = verdict(report)
    a(f"  вердикт: {line} (код {code})")
    a("— прибор только ЧИТАЕТ: форм не принимает, переписи и оси не правит, "
      "ни карточек, ни risk-логики, ни data/ —")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Третий гейт на принятие формы заголовка: не отвергнута "
                    "ли она уже (реестр отвергнутого, ADR-1385)")
    ap.add_argument("--repo-root", default=os.path.dirname(HERE),
                    help="дерево замера (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--forms", default=None,
                    help="формы через запятую; умолчание — кандидатские формы "
                         "прибора населения, и ВЫБОР ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true", help="отчёт документом")
    args = ap.parse_args(argv)

    forms = None
    if args.forms is not None:
        forms = tuple(f.strip() for f in args.forms.split(",") if f.strip())
        if not forms:
            print("НЕ ИЗМЕРЕНО: вход --forms не назвал НИ ОДНОЙ формы — это "
                  "отказ с причиной, а не возврат к умолчанию", file=sys.stderr)
            return EXIT_UNMEASURED
    report = measure(args.repo_root, forms)
    if args.json:
        import json
        print(json.dumps(report, ensure_ascii=False, indent=1, default=list))
    else:
        print(render(report))
    return verdict(report)[0]


if __name__ == "__main__":
    sys.exit(main())
