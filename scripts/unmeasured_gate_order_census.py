#!/usr/bin/env python3
"""Перепись класса «проба отдаёт НЕ ИЗМЕРЕНО при уже известном ЛОЖНОМ члене конъюнкции».

Заказ — карточка `inbox-izmerit-naselenie-klassa-proba-otdaet-ne` (создана циклом #1297,
ADR-1151). Там измерен ОДИН член класса: проба §34 приказа владельца «Portfolio CIO»
ставила ворота «доходимость не измерена» ПЕРЕД проверкой измеренных отказов, и один
неизвестный член отменял вердикт об одиннадцати известных. По трёхзначной логике Клини
`unknown ∧ false = false`: **конъюнкция с ИЗМЕРЕННЫМ ложным членом ЛОЖНА**, и неизвестный
член её не спасает. Население класса за пределами §34 было НЕ ИЗМЕРЕНО.

Что мерит прибор
================

Поверхность — `spa_core.monitoring.card_acceptance.PROBES`. Предмет класса — ворота,
**чьё условие НЕ является предпосылкой измерения**: они читают ПОДМНОЖЕСТВО того же
населения, по которому ниже считается `not_satisfied`.

Машинная форма предмета (и она же — граница прибора):

1. имя привязано **комприхеншеном с фильтром** над населением `P`
   (`{n: … for n, r in P.items() if <условие>}`) — фильтр обязателен: комприхеншен без
   него выбирает население ЦЕЛИКОМ, то есть говорит «измерять нечего вовсе», а это
   верная предпосылка, а не предмет;
2. это имя стои́т условием ворот, возвращающих `UNMEASURED`;
3. НИЖЕ по тексту есть ворота, возвращающие `NOT_SATISFIED`, чьё условие привязано
   таким же комприхеншеном над **ТЕМ ЖЕ** населением `P`.

**Дешёвая ось врёт в сторону находки и мерой не является** (урок поправки ADR-1074 к
числу «652»): «в теле пробы `return UNMEASURED` встречается раньше `return
NOT_SATISFIED`» отвечает «да» у 174 проб из 178 — ворота «прибор не ввезён» и «носитель
не прочитан» стоят первыми ВЕРНО и всегда. Эта ось отличает предмет от верных ворот тем,
что спрашивает ПРОИСХОЖДЕНИЕ операнда, а не порядок слов.

Анкер известного члена — СЛЕПОК КОДА, а не состояние дерева
===========================================================

Память #1150 (ADR-1150): контроль, анкерованный на члене, которого ЧИНИШЬ, краснеет
НАВСЕГДА — перепись объявит «известный член ПОТЕРЯН мерой» ровно за то, что дефекта
больше нет. Поэтому известный член живёт здесь ДВУМЯ слепками исходника (:data:`ANCHORS`),
и мера сверяется с ними ДО всякого обхода дерева:

* положительный слепок — редакция §34 ДО ADR-1151 (ворота `unreached` впереди) ⇒ `subject`;
* отрицательный слепок — та же проба ПОСЛЕ ADR-1151 (ворота переставлены) ⇒ НЕ `subject`.

Любой слепок, классифицированный неверно ⇒ **код 2 (НЕ ИЗМЕРЕНО)**: при такой мере число
предмета было бы ответом о поверхности, которой она не видела (память #1131: контроль
ПОВЕРХНОСТИ не отвечает за ВЕРДИКТ). Перечня-исключений у прибора нет намеренно.

Исходы (инв. #17)
=================

* **0** — предмет ПУСТ, и это ЗАМЕР с названной поверхностью, а не «похоже, больше нигде нет»;
* **1** — предмет НЕПУСТ, члены названы поимённо (файл, строка, население, оба имени ворот);
* **2** — НЕ ИЗМЕРЕНО с названной причиной (реестр не ввезён · исходник не разобран ·
  слепок-анкер классифицирован неверно · ни одна проба не разобрана).

Население предмета печатается **ВИЛКОЙ** `[предмет … предмет + НЕ РАЗОБРАНО]`:
неразобранные пробы нулём не считаются.

Прибор только ЧИТАЕТ: ни одной пробы, ни одного порога, ни одной карточки, ни `data/` он
не трогает.
"""
from __future__ import annotations

import argparse
import ast
import inspect
import json
import os
import sys

# Вердикты, по которым узнаются ворота. Имена — те же, что в реестре проб; сверяются по
# ast.Name/ast.Attribute, потому что проба может звать их и через модуль.
UNMEASURED = "UNMEASURED"
NOT_SATISFIED = "NOT_SATISFIED"
SATISFIED = "SATISFIED"
VERDICT_NAMES = (UNMEASURED, NOT_SATISFIED, SATISFIED)

COMPREHENSIONS = (ast.DictComp, ast.ListComp, ast.SetComp, ast.GeneratorExp)

#: Слепки известного члена класса. Ключ — ярлык, значение — (исходник, ожидание `subject`).
#: Это КОД, а не состояние дерева: см. докстринг, память #1150.
ANCHORS: dict[str, tuple[str, bool]] = {
    # §34 ДО ADR-1151: ворота неполноты (`unreached`) стоят ПЕРЕД измеренным отказом
    # (`missing`). Оба имени привязаны комприхеншеном с фильтром над ОДНИМ населением
    # `rows` — это и есть предмет класса.
    "cio_item_probe_before_ADR_1151": ("""
def _probe_daily_report_carries_every_cio_item(arg, *, data_dir=None):
    rows = items.get("items") or {}
    unmeasured = {n: r.get("reason") for n, r in rows.items() if r.get("kind") == UNMEASURED}
    if unmeasured:
        return UNMEASURED, "род пункта не измерен"
    unreached = {n: r.get("value") for n, r in rows.items()
                 if r.get("kind") in drc.PRODUCED_KINDS and r.get("report_reach") is None}
    if unreached:
        return UNMEASURED, "доходимость не измерена"
    missing = {n: r["kind"] for n, r in rows.items()
               if r.get("kind") not in drc.PRODUCED_KINDS or r.get("report_reach") is not True}
    if missing:
        return NOT_SATISFIED, "не исполнено"
    return SATISFIED, "все пункты доходят"
""", True),
    # Та же проба ПОСЛЕ ADR-1151 по ОДНОЙ оси `unreached`: ворота неполноты переставлены
    # ЗА измеренный отказ. Отрицательный слепок — чтобы мера не звала предметом сам
    # порядок слов «UNMEASURED где-то выше».
    "cio_item_reach_gate_after_ADR_1151": ("""
def _probe_daily_report_carries_every_cio_item(arg, *, data_dir=None):
    rows = items.get("items") or {}
    unreached = {n: r.get("value") for n, r in rows.items()
                 if r.get("kind") in drc.PRODUCED_KINDS and r.get("report_reach") is None}
    missing = {n: r["kind"] for n, r in rows.items()
               if r.get("kind") not in drc.PRODUCED_KINDS or r.get("report_reach") is False}
    if missing:
        return NOT_SATISFIED, "не исполнено"
    if unreached:
        return UNMEASURED, "ни одного ИЗМЕРЕННОГО отказа нет"
    return SATISFIED, "все пункты доходят"
""", False),
    # Верные ворота-ПРЕДПОСЫЛКА: носитель не прочитан вовсе. Операнд — вход прибора, а не
    # подмножество населения; такая проба предметом не является, и этот слепок держит
    # границу с той стороны (иначе мера покрасила бы 174 пробы из 178).
    "premise_gate_is_not_the_subject": ("""
def _probe_premise(arg, *, data_dir=None):
    doc = tool.run(data_dir=data_dir)
    if not doc.get("carriers_read"):
        return UNMEASURED, "носитель не прочитан — НЕ ИЗМЕРЕНО"
    rows = doc.get("rows") or {}
    missing = {n: r["kind"] for n, r in rows.items() if r.get("kind") != "ok"}
    if missing:
        return NOT_SATISFIED, "не исполнено"
    return SATISFIED, "всё на месте"
""", False),
}


def _population_name(node: ast.AST) -> str | None:
    """Снять с выражения обёртки (`.items()`, `sorted(x)`, `x[k]`) и назвать базовое имя.

    `rows.items()` есть `Call(func=Attribute(value=Name('rows')))` — у такого вызова НЕТ
    аргументов, поэтому снимать надо `func`, а не `args[0]`. Первая редакция этой функции
    снимала только `args[0]` и население `rows` не видела ВОВСЕ: мера отвечала «общего
    населения нет» у всех четырёх настоящих членов класса.
    """
    for _ in range(12):
        if isinstance(node, ast.Call):
            node = node.args[0] if node.args else node.func
            continue
        if isinstance(node, ast.Attribute):
            node = node.value
            continue
        if isinstance(node, ast.Subscript):
            node = node.value
            continue
        break
    return node.id if isinstance(node, ast.Name) else None


def filtered_comprehension_bindings(fn: ast.AST) -> dict:
    """Имена, привязанные комприхеншеном С ФИЛЬТРОМ, и население каждого.

    Фильтр обязателен: комприхеншен без `if` выбирает население ЦЕЛИКОМ и говорит
    «измерять нечего вовсе» — верная предпосылка, не предмет.
    """
    out: dict[str, frozenset] = {}
    for node in ast.walk(fn):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, COMPREHENSIONS)):
            continue
        gens = node.value.generators
        if not any(g.ifs for g in gens):
            continue
        pops = {_population_name(g.iter) for g in gens}
        pops.discard(None)
        if pops:
            out[node.targets[0].id] = frozenset(pops)
    return out


def verdict_gates(fn: ast.AST) -> list:
    """Ворота вида `if <имя>: … return <ВЕРДИКТ>` — (строка, имя, вердикт).

    Условие обязано быть ОДНИМ именем: `if unmeasured and rows:` есть другое утверждение,
    и звать его тем же предметом значило бы судить о том, чего мера не разбирала.
    """
    gates = []
    for node in ast.walk(fn):
        if not (isinstance(node, ast.If) and isinstance(node.test, ast.Name)):
            continue
        for stmt in node.body:
            if not (isinstance(stmt, ast.Return) and stmt.value is not None):
                continue
            value = stmt.value
            elts = value.elts if isinstance(value, ast.Tuple) else [value]
            for part in elts:
                name = (part.id if isinstance(part, ast.Name)
                        else part.attr if isinstance(part, ast.Attribute) else None)
                if name in VERDICT_NAMES:
                    gates.append((node.lineno, node.test.id, name))
                    break
    gates.sort()
    return gates


def classify(fn: ast.AST) -> dict:
    """Разобрать ОДНУ функцию-пробу. Возврат несёт вердикт класса и его улики."""
    bindings = filtered_comprehension_bindings(fn)
    gates = verdict_gates(fn)
    unmeasured_gates = [g for g in gates if g[2] == UNMEASURED and g[1] in bindings]
    refusal_gates = [g for g in gates if g[2] == NOT_SATISFIED and g[1] in bindings]
    for gate in unmeasured_gates:
        for refusal in refusal_gates:
            if gate[0] >= refusal[0]:
                continue
            shared = bindings[gate[1]] & bindings[refusal[1]]
            if shared:
                return {"verdict": "subject", "line": gate[0],
                        "unmeasured_gate": gate[1], "refusal_gate": refusal[1],
                        "refusal_line": refusal[0], "population": sorted(shared)}
    return {"verdict": "premise",
            "unmeasured_gates_over_population": [g[1] for g in unmeasured_gates],
            "refusal_gates_over_population": [g[1] for g in refusal_gates]}


def _anchor_verdicts() -> tuple[list, list]:
    """Классифицировать слепки-анкеры. Возврат — (строки отчёта, расхождения)."""
    lines, broken = [], []
    for label, (source, expect_subject) in ANCHORS.items():
        try:
            tree = ast.parse(source)
            fn = next(n for n in ast.walk(tree)
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
        except Exception as exc:  # noqa: BLE001 — слепок не разобран ≠ «анкер цел»
            broken.append(f"{label}: слепок не разобран: {type(exc).__name__}: {exc}")
            continue
        got = classify(fn)["verdict"] == "subject"
        lines.append(f"   {'✅' if got == expect_subject else '🚨'} анкер {label}: "
                     f"ожидали subject={expect_subject}, мера сказала subject={got}")
        if got != expect_subject:
            broken.append(f"{label}: ожидали subject={expect_subject}, мера сказала subject={got}")
    return lines, broken


def census() -> dict:
    """Пройти реестр проб. Возврат — документ переписи (ничего не пишет на диск)."""
    doc = {"anchor_report": [], "anchor_broken": [], "unmeasured": [],
           "subject": [], "premise": [], "surface": 0, "module": None}
    doc["anchor_report"], doc["anchor_broken"] = _anchor_verdicts()
    if doc["anchor_broken"]:
        return doc
    try:
        from spa_core.monitoring import card_acceptance as CA
    except Exception as exc:  # noqa: BLE001 — реестр не ввезён ≠ «предмет пуст»
        doc["unmeasured"].append(f"реестр проб не ввезён: {type(exc).__name__}: {exc}")
        return doc
    path = getattr(CA, "__file__", None)
    doc["module"] = path
    if not path:
        # Реестр без исходника (собран, вшит, подменён) — разобрать нечем, и нулём это не
        # считается: fail-CLOSED с названной причиной, а не «предмет пуст».
        doc["unmeasured"].append("у реестра проб нет __file__ — исходник разобрать нечем")
        return doc
    try:
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
    except Exception as exc:  # noqa: BLE001
        doc["unmeasured"].append(f"исходник реестра не разобран: {type(exc).__name__}: {exc}")
        return doc
    funcs = {n.name: n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    probes = getattr(CA, "PROBES", {}) or {}
    doc["surface"] = len(probes)
    for name in sorted(probes):
        fn_obj = probes[name]
        qual = getattr(fn_obj, "__name__", None)
        node = funcs.get(qual) if qual else None
        if node is None:
            where = getattr(inspect.getmodule(fn_obj), "__name__", "?")
            doc["unmeasured"].append(
                f"{name}: тела не нашлось в исходнике реестра (имя {qual!r}, модуль {where})")
            continue
        verdict = classify(node)
        verdict["probe"] = name
        verdict["function"] = qual
        doc[verdict.pop("verdict")].append(verdict)
    return doc


def report(doc: dict) -> int:
    """Напечатать перепись и вернуть код возврата (0 · 1 · 2)."""
    print("Перепись класса «НЕ ИЗМЕРЕНО при уже известном ЛОЖНОМ члене конъюнкции» "
          "(заказ ADR-1151)")
    for line in doc["anchor_report"]:
        print(line)
    if doc["anchor_broken"]:
        print("🚨 НЕ ИЗМЕРЕНО: слепок-анкер классифицирован неверно — при такой мере число "
              "предмета было бы ответом о поверхности, которой она не видела:")
        for why in doc["anchor_broken"]:
            print(f"   - {why}")
        return 2
    if not doc["surface"]:
        print("🚨 НЕ ИЗМЕРЕНО: " + "; ".join(doc["unmeasured"] or ["реестр проб пуст"]))
        return 2
    subject, unmeasured = doc["subject"], doc["unmeasured"]
    print(f"поверхность: {doc['surface']} проб(ы) реестра · разобрано "
          f"{doc['surface'] - len(unmeasured)} · НЕ РАЗОБРАНО {len(unmeasured)}")
    print(f"реестр: {doc['module']}")
    if not (doc["subject"] or doc["premise"]):
        print("🚨 НЕ ИЗМЕРЕНО: ни одна проба не разобрана — нулём это не считается")
        return 2
    print(f"НАСЕЛЕНИЕ ПРЕДМЕТА — ВИЛКА {len(subject)} … {len(subject) + len(unmeasured)} "
          f"(НЕ РАЗОБРАННЫЕ нулём не считаются, инв. #17)")
    for row in sorted(subject, key=lambda r: r["line"]):
        print(f"  🚨 ПРЕДМЕТ {row['probe']} (строка {row['line']}): ворота "
              f"`if {row['unmeasured_gate']}: return UNMEASURED` стоят ПЕРЕД "
              f"`if {row['refusal_gate']}: return NOT_SATISFIED` (строка {row['refusal_line']}), "
              f"и оба имени — подмножества ОДНОГО населения {row['population']}")
    for why in unmeasured:
        print(f"  [НЕ РАЗОБРАНО] {why}")
    if not subject:
        print("✅ предмет ПУСТ — это ЗАМЕР с названной поверхностью, а не «похоже, больше "
              "нигде нет»; граница формы названа в докстринге прибора")
    print("— прибор только ЧИТАЕТ: ни пробы, ни порога, ни карточки, ни data/ он не трогает —")
    return 1 if subject else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=((__doc__ or "").splitlines() or ["перепись класса ADR-1151"])[0])
    parser.add_argument("--surface", action="store_true",
                        help="напечатать поверхность и вилку населения предмета (умолчание)")
    parser.add_argument("--json", action="store_true", help="машинный вывод")
    args = parser.parse_args(argv)
    doc = census()
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True))
        if doc["anchor_broken"] or not doc["surface"] or not (doc["subject"] or doc["premise"]):
            return 2
        return 1 if doc["subject"] else 0
    return report(doc)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    raise SystemExit(main())
