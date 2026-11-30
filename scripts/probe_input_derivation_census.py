#!/usr/bin/env python3
"""Перепись класса «умолчание входа-дерева пробы ВЫВОДИТСЯ из другого входа».

Зачем прибор существует
---------------------------------------------------------------------------
`run_probe` доводит до пробы РОВНО те деревья, которые она объявила входом
(:func:`spa_core.monitoring.card_acceptance.probe_tree_inputs`), и фильтрует
`None`. Значит у каждой пробы есть состояние «вход ОБЪЯВЛЕН, но НЕ ДОШЁЛ», и
отвечать на него она обязана СВОИМ умолчанием, а не чужим входом.

ADR-1149 (цикл #1295) нашёл РУКОЙ одного члена класса: у
`cio_yield_gap_is_shown_and_intelligible` дерево КОДА выводилось из каталога
ДАННЫХ —

    base = data_dir or os.path.join(REPO_ROOT, "data")
    root = repo_root or (os.path.dirname(base.rstrip(os.sep)) or REPO_ROOT)

— то есть читатель, назвавший только `data_dir`, получал вердикт о дереве,
которого не называл, и об этом ему не говорил никто. #1295 закрыл дверь у
ВЫЗЫВАЮЩЕГО (оба сводных прибора приёмки теперь передают оба дерева), а
умолчание самой пробы оставил намеренно и завёл карточку
`inbox-umolchanie-proby-vyvodit-derevo-koda-iz`: **население класса НЕ ИЗМЕРЕНО,
и нулём это не считается** (инв. #17, заказ G1112 п. 5).

Этот прибор его МЕРИТ.

Чем мерка отличается от трёх своих дешёвых подделок
---------------------------------------------------------------------------
Каждая из трёх ошибается в сторону «чисто» либо в сторону находки, и все три
опровергнуты замером (цикл #1296):

* **«проба принимает `repo_root`»** — это 110 проб из 177, и населением класса
  не является вовсе: предмет — ВЫВОД одного объявленного входа из другого, а не
  наличие входа. Форма названа негодной прямо в карточке.
* **«правая часть присваивания упоминает ДВА объявленных входа»** — даёт 3
  кандидата, из них дефектом кода НИ ОДИН (два — f-строки, печатающие оба имени),
  и **ИЗВЕСТНОГО ЧЛЕНА ТЕРЯЕТ**: у него вывод идёт через ПРОМЕЖУТОЧНУЮ привязку
  (`base`), и в одном присваивании двух входов не стои́т. Форма, теряющая
  известного члена, класс не сужает, а ПОДМЕНЯЕТ.
* **подстрока по тексту модуля** — зачтёт упоминание имени входа в докстринге за
  вывод; дословный дефект мерки, найденный циклом #1217.

Поэтому мерка — ПРОВЕНАНС ДО НЕПОДВИЖНОЙ ТОЧКИ, как у `_injected_clock.py`:
имя, чьё значение происходит от входа `A`, прослеживается через любое число
промежуточных привязок, и предметом объявляется развилка `B or <…A…>`, где `B`
— другой объявленный вход. Контейнер привязкой не является по той же причине,
что и там.

Два РОДА внутри предмета, и лечатся они по-разному
---------------------------------------------------------------------------
Склеить их одним числом значило бы предложить одно лечение двум болезням:

* **`foreign_tree`** — дерево КОДА (`repo_root`) выводится из каталога ДАННЫХ
  или КАРТОЧЕК. Полученный путь лежит ВНЕ всего, что читатель называл: он
  сказал «вот живой `data/`», а получил вердикт о прод-дереве. Это дословный
  класс `.claude/rules/deployment.md` § «ДЕРЕВО, ИЗ КОТОРОГО ЧИТАЮТСЯ БАЙТЫ»
  (шестая дверь, ADR-796), только внутри пробы, а не у доставки.
* **`inside_named_tree`** — каталог ДАННЫХ или КАРТОЧЕК выводится из НАЗВАННОГО
  дерева кода. Путь лежит внутри дерева, которое читатель назвал, но САМ каталог
  он не называл, и на worktree это git-ЗАМОРОЖЕННЫЙ канон вместо живого трека —
  дефект, называвшийся девять циклов подряд (`--data-dir` у шагов 1д/1е).

Оба — члены класса: оба выдают вердикт о входе, которого читатель не называл, и
оба делают это МОЛЧА. Разделены они потому, что у первого лечение «не выводить
вовсе», а у второго — «ПЕЧАТАТЬ, откуда взято» (падать нельзя: честное
умолчание у пробы есть).

Три исхода различимы (инв. #17)
---------------------------------------------------------------------------
* **0** — предмет ПУСТ (ни одной развилки ни одного рода);
* **1** — предмет НАЗВАН поимённо;
* **2** — **НЕ ИЗМЕРЕНО** с названной причиной. Сюда же — НЕ РАЗОБРАННАЯ часть
  поверхности (тогда число предмета есть НИЖНЯЯ граница, а не население) и провал КОНТРОЛЯ
  ФОРМЫ (:func:`form_control`): при форме, не видящей известного члена, число
  предмета есть ответ о поверхности, которой мерка не видела, и выдавать его
  за население класса запрещено. Контроль спрашивается у ИСТОРИЧЕСКОГО слепка,
  а не у сегодняшнего дерева: ADR-1150 починил известного члена тем же циклом,
  и вопрос «он внутри предмета?» стал бы красным навсегда — ровно за то, что
  дефекта больше нет.

Чего прибор НЕ закрывает
---------------------------------------------------------------------------
* Разбирается ОДИН хоп: вывод, спрятанный за общим помощником (`_root_for(...)`),
  виден лишь потому, что аргумент помощника остаётся в правой части развилки;
  вывод ВНУТРИ чужой функции числится вне поверхности — та же граница, что у
  сторожа претензии `injected-clock`.
* Поверхность — реестр `PROBES` ОДНОГО модуля (`card_acceptance`). Население
  класса у прочих приборов, принимающих деревья входом, НЕ ИЗМЕРЕНО, и нулём
  это не считается.
* Прибор только ЧИТАЕТ: ни карточек, ни `data/`, ни risk-логики он не трогает
  и вердикта о правдивости самих проб не выносит.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import sys

#: Известные члены класса, найденные РУКОЙ до этой переписи. Список короток не
#: потому, что класс узок, а потому, что до #1296 его никто не мерил: #1295
#: нашёл ровно одного, дифференциально. Перечень НЕ является населением класса
#: (урок: закрытый перечень известных членов зелен ПО ПОСТРОЕНИЮ) и спрашивается
#: ровно об одном: попал ли известный член в ПОВЕРХНОСТЬ, то есть объявляет ли
#: он сегодня два входа-дерева. Увидит ли его ФОРМА мерки — вопрос другой, и
#: задаётся он ниже, на историческом слепке.
KNOWN_MEMBERS = ("cio_yield_gap_is_shown_and_intelligible",)

#: ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ ФОРМЫ — дословный слепок кода, который был дефектом.
#:
#: Контроль на сегодняшнем дереве спрашивать НЕЛЬЗЯ, и это замер, а не
#: осторожность: ADR-1150 тем же циклом ПОЧИНИЛ известного члена, и проверка «он
#: внутри предмета» мгновенно стала бы красной НАВСЕГДА — мерка объявляла бы «не
#: измерено» ровно за то, что дефекта больше нет. Поэтому вопрос «способна ли
#: форма увидеть члена такой формы» задаётся слепку ДО починки
#: (`spa_core/monitoring/card_acceptance.py` на вершине `7d2e98bea`, строки
#: 3895–3896, дословно), и ответ на него от состояния дерева не зависит вовсе.
#:
#: Форма, не нашедшая этого слепка, класс не сужает, а ПОДМЕНЯЕТ: именно его
#: теряет дешёвая ось «правая часть упоминает два входа» — вывод идёт через
#: ПРОМЕЖУТОЧНУЮ привязку `base`.
FORM_CONTROL_SOURCE = '''
def _probe_cio_yield_gap_is_shown_and_intelligible(
        arg=None, *, now=None, data_dir=None, repo_root=None):
    base = data_dir or os.path.join(REPO_ROOT, "data")
    root = repo_root or (os.path.dirname(base.rstrip(os.sep)) or REPO_ROOT)
    return root, base
'''

#: Что контроль формы обязан увидеть в слепке выше.
FORM_CONTROL_EXPECTED = {"input": "repo_root", "derived_from": ["data_dir"],
                         "kind": "foreign_tree"}


def form_control() -> tuple[bool, str]:
    """Способна ли мерка увидеть ИЗВЕСТНУЮ форму? Ответ не зависит от дерева."""
    try:
        node = ast.parse(FORM_CONTROL_SOURCE).body[0]
    except SyntaxError as exc:
        return False, f"слепок контроля не разбирается: {exc}"
    hits = forks(node, ("repo_root", "data_dir"))
    want = FORM_CONTROL_EXPECTED
    for hit in hits:
        if (hit["input"] == want["input"]
                and hit["derived_from"] == want["derived_from"]
                and hit["kind"] == want["kind"]):
            return True, (f"контроль формы ПРОЙДЕН на историческом слепке "
                          f"(умолчание `{want['input']}` выведено из "
                          f"{want['derived_from']}, род {want['kind']})")
    return False, (f"КОНТРОЛЬ ФОРМЫ НЕ ПРОЙДЕН: на историческом слепке "
                   f"известного члена мерка нашла {hits or 'ничего'} вместо "
                   f"{want} — при такой форме число предмета есть ответ о "
                   f"поверхности, которой мерка не видела, и населением класса "
                   f"оно не является")

#: Род входа: что он называет. Нужен, чтобы отличить «вывели дерево кода из
#: каталога данных» от «вывели каталог данных из названного дерева кода».
INPUT_KIND = {"repo_root": "tree", "data_dir": "dir", "tracker_dir": "dir"}

KIND_FOREIGN = "foreign_tree"
KIND_INSIDE = "inside_named_tree"

#: Коды возврата.
EXIT_EMPTY, EXIT_FOUND, EXIT_UNMEASURED = 0, 1, 2

MODULE_REL = os.path.join("spa_core", "monitoring", "card_acceptance.py")


def _targets(node: ast.AST) -> list:
    """Имена, которым присваивает узел. Распаковка не разбирается намеренно:
    привязка `a, b = …` не даёт сказать, ОТКУДА каждая половина, и считать её
    происхождением значило бы оправдать догадку."""
    if isinstance(node, ast.Assign):
        return [t.id for t in node.targets if isinstance(t, ast.Name)]
    if isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
        return [node.target.id] if isinstance(node.target, ast.Name) else []
    return []


def _names(node: ast.AST) -> set:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def provenance(fnode: ast.AST, declared) -> dict:
    """Имя → множество объявленных входов, от которых происходит его значение.

    Ищется ДО НЕПОДВИЖНОЙ ТОЧКИ: `base = data_dir or …` даёт `base ← data_dir`,
    и следующий проход доносит это до всякого, кто читает `base`. Без этого
    известный член класса не находится вовсе — у него вывод через `base`.
    """
    prov = {d: {d} for d in declared}
    assigns = [(_targets(n), n.value) for n in ast.walk(fnode)
               if isinstance(n, (ast.Assign, ast.AnnAssign, ast.NamedExpr))
               and n.value is not None]
    changed = True
    while changed:
        changed = False
        for tgts, value in assigns:
            if not tgts:
                continue
            src: set = set()
            for nm in _names(value):
                src |= prov.get(nm, set())
            if not src:
                continue
            for t in tgts:
                merged = prov.get(t, set()) | src
                if merged != prov.get(t, set()):
                    prov[t] = merged
                    changed = True
    return prov


def _kind_of(fallen_back: str, origins) -> str:
    """Род развилки: вывели ДЕРЕВО из каталога, или каталог из дерева."""
    if INPUT_KIND.get(fallen_back) == "tree" and any(
            INPUT_KIND.get(o) == "dir" for o in origins):
        return KIND_FOREIGN
    return KIND_INSIDE


def forks(fnode: ast.AST, declared) -> list:
    """Развилки `B or <…A…>`, где `A` — другой объявленный вход."""
    prov = provenance(fnode, declared)
    out = []
    for node in ast.walk(fnode):
        if not (isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or)):
            continue
        head = node.values[0]
        if not (isinstance(head, ast.Name) and head.id in declared):
            continue
        fallen_back = head.id
        for tail in node.values[1:]:
            origins: set = set()
            for nm in _names(tail):
                origins |= {d for d in prov.get(nm, set()) if d != fallen_back}
            if not origins:
                continue
            out.append({
                "line": node.lineno,
                "input": fallen_back,
                "derived_from": sorted(origins),
                "kind": _kind_of(fallen_back, origins),
                "expr": ast.unparse(node)[:200],
            })
    return out


def load_module(repo_root: str):
    """Ввезти `card_acceptance` ИЗ НАЗВАННОГО дерева и ДОКАЗАТЬ это.

    Класс ADR-1127: ввоз по имени мерит то дерево, которое первым оказалось в
    `sys.path` (а при уже загруженном модуле — вообще никакое новое). Поэтому
    подлинность спрашивается ПЕРВОЙ, и ответ ПЕЧАТАЕТСЯ: «мерил вот этот файл».
    """
    want = os.path.realpath(os.path.join(repo_root, MODULE_REL))
    if not os.path.isfile(want):
        return None, f"в названном дереве нет {MODULE_REL}: {want}"
    # Путь поиска возвращается ВСЕГДА (ADR-1075, «сосед по процессу»): прибор
    # зовут и из `run_probe`, то есть в процессе, где после него ввозят ещё
    # десятки модулей `spa_core.*`. Оставить чужое дерево в `sys.path[0]`
    # значило бы отдать СОСЕДУ по процессу модуль из дерева, которого он не
    # называл, — ровно тот класс, который этот прибор и мерит, только изнутри.
    added = os.path.realpath(repo_root)
    sys.path.insert(0, added)
    try:
        from spa_core.monitoring import card_acceptance as mod
    except Exception as exc:  # noqa: BLE001 — ввоз не удался это «не измерено»
        return None, f"модуль не ввозится: {type(exc).__name__}: {exc}"
    finally:
        try:
            sys.path.remove(added)
        except ValueError:                      # кто-то убрал раньше — не беда
            pass
    got = os.path.realpath(getattr(mod, "__file__", "") or "")
    if got != want:
        return None, (f"ввезён модуль ЧУЖОГО дерева: {got or '—'} вместо {want} "
                      f"(класс ADR-1127)")
    return mod, got


def measure(probes: dict, door, funcs: dict, *, repo_root: str = "",
            module: str = "") -> dict:
    """Ядро замера: три входа — реестр, ДВЕРЬ объявленных входов, тела функций.

    Вынесено отдельно не для красоты, а чтобы сцены могли подать реестр, у
    которого тела функции в AST НЕТ, и проверить, что такая проба будет
    НАЗВАНА, а не молча выпадет из поверхности. Через :func:`census` эта ветка
    недостижима на здоровом дереве по построению.
    """
    surface, subjects, unmeasured = {}, [], []
    for name in probes:
        declared: tuple = tuple(door(name) or ())  # type: ignore[arg-type]
        if len(declared) < 2:
            continue                      # вывести один вход из другого нечем
        surface[name] = list(declared)
        fname = getattr(probes[name], "__name__", None)
        fnode = funcs.get(fname or "")
        if fnode is None:
            unmeasured.append(f"{name}: тела функции {fname!r} нет в AST модуля "
                              f"(обёртка/частичное применение?) — развилки не "
                              f"разобрать")
            continue
        hit = forks(fnode, declared)
        if hit:
            subjects.append({"probe": name, "function": fname,
                             "declared": list(declared), "forks": hit})

    found = {s["probe"] for s in subjects}
    absent = [k for k in KNOWN_MEMBERS if k not in surface]
    form_ok, form_why = form_control()

    report = {
        "repo_root": os.path.realpath(repo_root) if repo_root else repo_root,
        "module": module,
        "probes_total": len(probes),
        "surface": surface,
        "subjects": subjects,
        "kinds": {
            KIND_FOREIGN: sorted({s["probe"] for s in subjects
                                  for f in s["forks"] if f["kind"] == KIND_FOREIGN}),
            KIND_INSIDE: sorted({s["probe"] for s in subjects
                                 for f in s["forks"] if f["kind"] == KIND_INSIDE}),
        },
        "known_members": list(KNOWN_MEMBERS),
        "known_in_surface": sorted(k for k in KNOWN_MEMBERS if k in surface),
        "known_in_subject": sorted(k for k in KNOWN_MEMBERS if k in found),
        "form_control": {"passed": form_ok, "reason": form_why},
        "unmeasured": unmeasured,
    }
    if not form_ok:
        report["outcome"] = "unmeasured"
        report["unmeasured"] = unmeasured + [form_why]
        return report
    if absent:
        report["outcome"] = "unmeasured"
        report["unmeasured"] = unmeasured + [
            f"ИЗВЕСТНЫЙ ЧЛЕН не попал в поверхность вовсе: {', '.join(absent)} — "
            f"пробы нет в реестре либо она объявляет меньше двух входов-деревьев"]
        return report
    if unmeasured:
        # Непонятая проба делает число предмета НИЖНЕЙ границей, а не населением.
        # Поэтому исход здесь `unmeasured`, а не «найдено»: код возврата читателя
        # обязан отличать «предмет назван» от «часть поверхности не разобрана»
        # (инв. #17). Сам перечень предмета при этом ПЕЧАТАЕТСЯ — «не измерено»
        # не значит «нечего сказать».
        report["outcome"] = "unmeasured"
        return report
    report["outcome"] = "found" if subjects else "empty"
    return report


def census(repo_root: str) -> dict:
    """Замер НАЗВАННОГО дерева: ввоз + разбор + :func:`measure`."""
    mod, where = load_module(repo_root)
    if mod is None:
        return {"outcome": "unmeasured", "unmeasured": [where],
                "repo_root": repo_root}
    try:
        tree = ast.parse(open(where, encoding="utf-8").read())
    except Exception as exc:  # noqa: BLE001
        return {"outcome": "unmeasured", "repo_root": repo_root,
                "module": where,
                "unmeasured": [f"модуль не разбирается: {type(exc).__name__}: {exc}"]}

    funcs: dict = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.setdefault(node.name, node)

    probes = getattr(mod, "PROBES", None)
    door = getattr(mod, "probe_tree_inputs", None)
    if not isinstance(probes, dict) or not callable(door):
        return {"outcome": "unmeasured", "repo_root": repo_root, "module": where,
                "unmeasured": ["в модуле нет реестра PROBES либо двери "
                               "probe_tree_inputs — поверхность не построить"]}
    return measure(probes, door, funcs, repo_root=repo_root, module=where)


def differential(mod, report: dict, data_dir: str | None,
                 tracker_dir: str | None) -> dict:
    """Позвать каждый предмет ДВАЖДЫ, различив РОВНО выведенный вход.

    Предмет дифференциала — тот, у кого МЕНЯЕТСЯ вердикт ЛИБО исход переходит в
    `unmeasured` (урок #465: такой случай не краснеет и не проходит — он
    ИСЧЕЗАЕТ, и мерить переход обязательно).
    """
    out = {"rows": [], "unmeasured": []}
    for subj in report.get("subjects", []):
        name = subj["probe"]
        full = {"repo_root": report["repo_root"]}
        if data_dir:
            full["data_dir"] = data_dir
        if tracker_dir:
            full["tracker_dir"] = tracker_dir
        missing = sorted({f["input"] for f in subj["forks"]})
        absent_inputs = [i for i in subj["declared"] if i not in full]
        if absent_inputs:
            out["unmeasured"].append(
                f"{name}: вход(ы) {absent_inputs} не названы флагами — "
                f"дифференциал о них ответить не может")
            continue
        with_all = mod.run_probe(name, **full)
        minus = {k: v for k, v in full.items() if k not in missing}
        without = mod.run_probe(name, **minus)
        changed = (with_all[0] != without[0])
        out["rows"].append({
            "probe": name, "withheld": missing,
            "verdict_with": with_all[0], "verdict_without": without[0],
            "changed": changed,
            "became_unmeasured": (without[0] == mod.UNMEASURED
                                  and with_all[0] != mod.UNMEASURED),
            "detail_differs": (with_all[1] != without[1]),
        })
    return out


def _print(report: dict, diff: dict | None) -> None:
    print(f"Перепись класса «умолчание входа-дерева пробы выводится из другого "
          f"входа»")
    print(f"  дерево НАЗВАНО: {report.get('repo_root')}")
    print(f"  мерил файл: {report.get('module') or '—'}  (подлинность спрошена "
          f"ПЕРВОЙ, класс ADR-1127)")
    if report.get("outcome") == "unmeasured" and "surface" not in report:
        for why in report.get("unmeasured", []):
            print(f"  ⚠️  НЕ ИЗМЕРЕНО: {why}")
        return
    surface, subjects = report["surface"], report["subjects"]
    print(f"  проб в реестре {report['probes_total']}; объявили ≥2 входа-дерева "
          f"(поверхность) {len(surface)}; ПРЕДМЕТ {len(subjects)}")
    print(f"  известные члены {report['known_members']} → в ПОВЕРХНОСТИ "
          f"{report['known_in_surface']}, в ПРЕДМЕТЕ "
          f"{report['known_in_subject']} (пусто после ADR-1150 — починено, а не "
          f"потеряно; способность формы спрошена отдельно)")
    print(f"  контроль формы: {report['form_control']['reason']}")
    kinds = report["kinds"]
    print(f"  род `{KIND_FOREIGN}` (дерево КОДА выведено из каталога): "
          f"{len(kinds[KIND_FOREIGN])}")
    print(f"  род `{KIND_INSIDE}` (каталог выведен из НАЗВАННОГО дерева): "
          f"{len(kinds[KIND_INSIDE])}")
    for subj in sorted(subjects, key=lambda s: (
            0 if any(f["kind"] == KIND_FOREIGN for f in s["forks"]) else 1,
            s["probe"])):
        for fork in subj["forks"]:
            mark = "🚨" if fork["kind"] == KIND_FOREIGN else "•"
            print(f"  {mark} {subj['probe']}  [{fork['kind']}]")
            print(f"       стр.{fork['line']}: умолчание `{fork['input']}` "
                  f"выводится из {fork['derived_from']}")
            print(f"       {fork['expr']}")
    for why in report.get("unmeasured", []):
        print(f"  ⚠️  НЕ ИЗМЕРЕНО: {why}")
    if not report.get("unmeasured"):
        print("  НЕ РАЗОБРАНО: 0")
    if diff is not None:
        print("  — дифференциал (позвать ДВАЖДЫ, различив РОВНО выведенный "
              "вход) —")
        for row in diff["rows"]:
            flag = ("ВЕРДИКТ СМЕНИЛСЯ" if row["changed"]
                    else "вердикт тот же, ПОЯСНЕНИЕ разошлось"
                    if row["detail_differs"] else "ответ не изменился")
            print(f"       {row['probe']}: без {row['withheld']} → "
                  f"{row['verdict_without']} против {row['verdict_with']} — {flag}")
        for why in diff["unmeasured"]:
            print(f"       ⚠️  НЕ ИЗМЕРЕНО: {why}")
    print("ADVISORY: прибор только ЧИТАЕТ — ни карточек, ни data/, ни "
          "risk-логики он не трогает")


def main(argv=None) -> int:
    here = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    ap = argparse.ArgumentParser(
        description=(__doc__ or "перепись").splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево, О КОТОРОМ выносится вердикт (умолчание — "
                         "дерево ЗАПУЩЕННОГО прибора, и оно ПЕЧАТАЕТСЯ)")
    ap.add_argument("--data-dir", default=None,
                    help="живой data/ для дифференциального зова")
    ap.add_argument("--tracker-dir", default=None,
                    help="каталог живых карточек для дифференциального зова")
    ap.add_argument("--differential", action="store_true",
                    help="позвать каждый предмет ДВАЖДЫ и сверить вердикты")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    repo_root = args.repo_root or here
    named = "названо флагом" if args.repo_root else "УМОЛЧАНИЕ (дерево прибора)"
    report = census(repo_root)
    report["repo_root_source"] = named

    diff = None
    if args.differential:
        mod, _why = load_module(repo_root)
        if mod is None:
            diff = {"rows": [], "unmeasured": [_why]}
        else:
            diff = differential(mod, report, args.data_dir, args.tracker_dir)
        report["differential"] = diff

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"  вход repo_root: {named}")
        _print(report, diff)

    if report.get("outcome") == "unmeasured":
        return EXIT_UNMEASURED
    return EXIT_FOUND if report.get("subjects") else EXIT_EMPTY


if __name__ == "__main__":
    raise SystemExit(main())
