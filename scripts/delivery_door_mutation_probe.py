#!/usr/bin/env python3
"""Схлопнуть вилку ADR-1245 ЗАМЕРОМ: РАЗЛИЧАЕТ ли проба дверь доставки.

Перепись ADR-1245 (`scripts/delivery_door_probe_census.py`) отвечает на вопрос
«называет ли дверь хоть одна зарегистрированная проба» и у двери, которой не
называет НИ ОДНА, честно останавливается на ВИЛКЕ: путь ``main()`` поднимают
несколько проб, и РАЗЛИЧАЮТ ли они эту дверь — «отвечает только мутация, и
прибор её НЕ ДЕЛАЕТ». Замер 2026-12-11 на вершине ``a1a3c1e65``: дверей 13,
названо пробой 8, вилка предмета **0…5**.

Этот прибор делает ровно ту мутацию и вилку схлопывает. Он НЕ заменяет перепись
и не спорит с ней: перечень дверей и перечень поднимающих проб он берёт
ЕДИНСТВЕННОЙ дверью — ``delivery_door_probe_census.census`` — и своей копии не
имеет ни одной. Разойдись они, прибор мерил бы дверь, которой перепись не
видит, и два числа о одном классе расходились бы молча.

Как мерится
-----------
1. **БАЗА ПЕРВОЙ.** Без неё «покраснела от мутации» неотличимо от «красна и
   так»: у пробы, красной на чистой вершине, мутация не меняет ничего, и
   молчание читалось бы как «не различает».
2. **КАНАРЕЙКА ПРОЗРАЧНОСТИ ДЕРЕВА — до мутаций и fail-CLOSED.** «Проба
   вердикта не сменила» есть ответ о ПРОБЕ только тогда, когда проба вообще
   читает ЭТО дерево. Проба, разрешающая путь от прод-дерева, моей мутации не
   увидит НИКОГДА — и промолчит ровно так же, как проба, честно не различающая
   дверь. Склей два исхода, и число предмета станет артефактом сцены, а не
   замером (инв. #17). Канарейка ломает CLI СИНТАКСИЧЕСКИ: любая проба, которая
   его грузит, обязана сменить вердикт; не сменила ⇒ она слепа к этому дереву, и
   её голос о дверях — НЕ ИЗМЕРЕНО, а не согласие.
3. **Мутация ломает дверь в сторону fail-OPEN** — дверь зовётся, отметка
   ``called`` ставится, а вердиктов не возвращается ни одного, то есть дверь
   всегда говорит «чисто». Именно так выглядит сломанная дверь, и именно это
   проба обязана заметить.
4. **Якорь обязан быть уникален В ЦЕЛОМ ФАЙЛЕ** (``src.count(old) == 1``).
   «НЕ ПРИМЕНЕНА» — это ТРЕТИЙ исход, а не «не различает»: дверь без
   применённой мутации остаётся в вилке СВЕРХУ, а не падает в предмет.
5. **Байты возвращаются и СВЕРЯЮТСЯ** после каждой мутации; окно объявлено НА
   ДИСКЕ ЕДИНСТВЕННОЙ дверью ``delta_mutation_run.open_window`` (ADR-772) —
   своей записи у прибора нет, иначе наследник мёртвой сессии читал бы две
   разные формы, а оба пушера спрашивают именно эту.

Исходы различимы (инв. #17): предмет ПУСТ (измеренный ноль) · предмет НАЗВАН ·
НЕ ИЗМЕРЕНО с названной причиной (канарейка не доказала прозрачность · байты не
вернулись · перепись не прочитана). Вилка печатается ВСЕГДА, даже сойдясь в
точку: «4…4» и «4» — разные утверждения о том, что мерили.

Прибор только ЧИТАЕТ репозиторий и МУТИРУЕТ НАЗВАННОЕ дерево: ни карточек
(инв. #14), ни ``data/``, ни risk-логики, ни стоп-крана он не трогает.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

EXIT_EMPTY = 0
EXIT_FINDINGS = 1
EXIT_UNMEASURED = 2

#: Мутация на дверь: (якорь, замена). Якорь обязан быть уникален в целом файле.
#: Дверь, которой здесь НЕТ, получает исход ``no_spec`` — она остаётся в вилке
#: СВЕРХУ и предметом не объявляется: «мутации не написано» и «мутация ничего не
#: изменила» — разные утверждения.
MUTATIONS: dict[str, tuple[str, str]] = {
    "enforce_delivery_board_row": (
        '    _BOARD_ROW_GATE["called"] = True',
        '    _BOARD_ROW_GATE["called"] = True\n    return []',
    ),
    "enforce_delivery_census_names": (
        '    _CENSUS_NAME_GATE["called"] = True',
        '    _CENSUS_NAME_GATE["called"] = True\n    return []',
    ),
    "enforce_delivery_ci_claim_identity": (
        '    _CI_CLAIM_GATE["called"] = True',
        '    _CI_CLAIM_GATE["called"] = True\n    return []',
    ),
    "enforce_delivery_ref_provenance": (
        '    _REF_PROVENANCE_GATE["called"] = True',
        '    _REF_PROVENANCE_GATE["called"] = True\n    return []',
    ),
    # Шестая дверь (ADR-796). Мутация ВОЗВРАЩАЕТ исходный дефект: относительный
    # путь молча разрешается от ПРОД-дерева, без разбора трёх кандидатов.
    "resolve_delivery_path": (
        "    prod_path = Path(trees[0][1]) / local",
        "    prod_path = Path(trees[0][1]) / local\n    return prod_path",
    ),
}

#: Канарейка: ломает разбор CLI, не трогая ни одной двери по смыслу.
CANARY = (
    "def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,",
    "def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,"
    "\n    КАНАРЕЙКА ПРОЗРАЧНОСТИ(",
)

_RUNNER = r'''
import inspect, json, sys
sys.path.insert(0, {tree!r})
import spa_core.monitoring.card_acceptance as ca
name = {name!r}
try:
    f = ca.PROBES[name]
except KeyError:
    print(json.dumps({{"probe": name, "state": "ABSENT",
                      "why": "в реестре PROBES имени нет"}}))
    raise SystemExit(0)

# `repo_root` передаётся ТОЛЬКО пробе, которая его ОБЪЯВИЛА. Передать kwarg,
# которого проба не принимает, значит получить `TypeError` в ОБЕИХ сценах и
# доложить «не различает» о пробе, не измерившей НИЧЕГО. Замер первой редакции
# этого прибора: так из 11 проб мерили 7, и четыре молчания выглядели как
# согласие. Проба без входа читает дерево СВОЕГО модуля — а он ввезён из
# названного дерева первой строкой `sys.path`, и это и есть нужное дерево;
# доказывает это КАНАРЕЙКА, а не рассуждение.
try:
    takes_root = "repo_root" in inspect.signature(f).parameters
except (TypeError, ValueError):
    takes_root = False
kw = {{"repo_root": {tree!r}}} if takes_root else {{}}
try:
    state, why = f(None, **kw)
except BaseException as exc:   # и pytest.skip, и pytest.fail — потомки BaseException
    print(json.dumps({{"probe": name, "state": "RAISED:" + type(exc).__name__,
                      "why": str(exc)[:400], "took_repo_root": takes_root}}))
    raise SystemExit(0)
print(json.dumps({{"probe": name, "state": str(state), "why": str(why)[:400],
                  "took_repo_root": takes_root}}))
'''


class NotMeasured(RuntimeError):
    """Прибор отказывается выдать вердикт и НАЗЫВАЕТ причину."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, str(path))
    if spec is None or spec.loader is None:
        raise NotMeasured(f"модуль {path} не загружается")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(path.stem, mod)
    spec.loader.exec_module(mod)
    return mod


def doors_and_probes(tool_root: Path, repo_root: Path) -> tuple[list[str], list[str], dict]:
    """Перечень дверей-в-вилке и поднимающих проб — ЕДИНСТВЕННОЙ дверью переписи.

    Прибор переписи берётся из дерева ЗАПУЩЕННОГО прибора (ADR-796), а МЕРИТСЯ
    названное дерево: иначе «что мы мутируем» и «о чём нам сказали» разошлись бы.
    """
    census_mod = _load(tool_root / "scripts" / "delivery_door_probe_census.py")
    result = census_mod.census(
        repo_root, census_mod.DEFAULT_CLIS, census_mod.DEFAULT_REGISTRY,
        census_mod.DEFAULT_DOOR_PREFIXES, 1,
    )
    fork = list(result.get("cli_wide") or [])
    runners: list[str] = []
    per_door = result.get("per_door") or {}
    rows = per_door.values() if isinstance(per_door, dict) else per_door
    for row in rows:
        if (row.get("door") in fork) or (row.get("state") == census_mod.CLI_WIDE):
            for name in row.get("cli_runners") or []:
                if name not in runners:
                    runners.append(name)
    if not fork:
        raise NotMeasured(
            "перепись ADR-1245 не назвала ни одной двери в вилке — мутировать "
            "нечего, и это НЕ «предмет пуст»: вилки, которую схлопывать, нет")
    if not runners:
        raise NotMeasured(
            f"перепись назвала {len(fork)} двер(ь/и) в вилке и НИ ОДНОЙ "
            f"поднимающей пробы — различать дверь нечем, и молчание нуля проб "
            f"согласием не является")
    return fork, sorted(runners), result


def run_probe(name: str, tree: Path, timeout: int) -> dict:
    code = _RUNNER.format(tree=str(tree), name=name)
    try:
        out = subprocess.run([sys.executable, "-c", code], cwd=str(tree),
                             capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"probe": name, "state": "TIMEOUT", "why": f"{timeout} с"}
    for line in reversed((out.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return {"probe": name, "state": "НЕ РАЗОБРАНО",
            "why": f"вывод пробы не разобран; rc={out.returncode}; "
                   f"stderr={(out.stderr or '')[-300:]}"}


def sweep(probes: list[str], tree: Path, timeout: int, label: str,
          say=print) -> dict:
    rows = {}
    for name in probes:
        rows[name] = run_probe(name, tree, timeout)
        say(f"  [{label}] {name}: {rows[name]['state']}")
    return rows


def measure(repo_root: Path, tool_root: Path, *, timeout: int = 1800,
            say=print) -> dict:
    """Схлопнуть вилку. Поднимает :class:`NotMeasured`, а не угадывает."""
    fork, probes, census_result = doors_and_probes(tool_root, repo_root)
    cli = repo_root / "push_to_github.py"
    if not cli.is_file():
        raise NotMeasured(f"CLI доставки не прочитан: {cli}")
    pristine = cli.read_bytes()
    pristine_sha = _sha(pristine)

    def restore():
        cli.write_bytes(pristine)
        got = _sha(cli.read_bytes())
        if got != pristine_sha:
            raise NotMeasured(
                f"возврат байтов НЕ СОШЁЛСЯ: {got[:12]} против {pristine_sha[:12]} "
                f"— дерево {repo_root} держит байты, которых никто не писал")

    dm = _load(tool_root / "scripts" / "delta_mutation_run.py")

    class _Mut:
        def __init__(self, name): self.name, self.file = name, "push_to_github.py"

    class _Spec:
        title = "вилка ADR-1245: различает ли проба дверь доставки"
        mutations = [_Mut(n) for n in sorted(MUTATIONS)] + [_Mut("канарейка")]

    opened = False
    try:
        # Окно принимает слепок ТЕКСТОМ (`_write_atomically` пишет str) —
        # поэтому ему отдаётся текст, а возврат байтов прибор делает СВОЕЙ
        # копией и сверяет sha256: окно есть страховка на случай смерти
        # процесса, а не основной путь возврата.
        dm.open_window(str(repo_root), _Spec(), {"push_to_github.py": str(cli)},
                       {"push_to_github.py": pristine.decode("utf-8")},
                       label="delivery_door_mutation_probe",
                       tool="scripts/delivery_door_mutation_probe.py")
        opened = True

        say(f"эталон push_to_github.py sha256 {pristine_sha[:12]}")
        say(f"\n=== БАЗА (мутаций нет) — снимается ПЕРВОЙ ===")
        base = sweep(probes, repo_root, timeout, "база", say)

        say(f"\n=== КАНАРЕЙКА: CLI доставки НЕ РАЗБИРАЕТСЯ ===")
        src = cli.read_text()
        if src.count(CANARY[0]) != 1:
            raise NotMeasured(
                f"якорь канарейки встречается {src.count(CANARY[0])} раз(а) — "
                f"прозрачность дерева НЕ ИЗМЕРЕНА, и вердикт о дверях не выдаётся")
        cli.write_text(src.replace(*CANARY))
        try:
            ast.parse(cli.read_text())
        except SyntaxError:
            pass
        else:
            raise NotMeasured(
                "канарейка не сломала разбор CLI — она не канарейка, и "
                "прозрачность дерева ею НЕ ДОКАЗАНА")
        canary = sweep(probes, repo_root, timeout, "канарейка", say)
        restore()

        blind = [n for n in probes if canary[n]["state"] == base[n]["state"]]
        seeing = [n for n in probes if n not in blind]
        say(f"\n  читают НАЗВАННОЕ дерево: {len(seeing)} из {len(probes)}")
        for n in blind:
            say(f"  ❔ НЕ ИЗМЕРЕНО {n}: вердикт не сменился даже на "
                f"НЕРАЗБИРАЕМОМ CLI — проба читает не это дерево")
        if not seeing:
            raise NotMeasured(
                f"ни одна из {len(probes)} проб не сменила вердикт на "
                f"неразбираемом CLI — ни одна не читает дерево {repo_root}, и "
                f"молчание всех о дверях согласием не является")

        mutants, no_spec, anchor_errors = {}, [], {}
        for door in fork:
            if door not in MUTATIONS:
                no_spec.append(door)
                say(f"\n  ❔ НЕ ИЗМЕРЕНО {door}: мутации не написано — "
                    f"дверь остаётся в вилке СВЕРХУ, предметом не объявляется")
                continue
            restore()
            old, new = MUTATIONS[door]
            src = cli.read_text()
            if src.count(old) != 1:
                anchor_errors[door] = src.count(old)
                say(f"\n  ❔ НЕ ПРИМЕНЕНА мутация {door}: якорь встречается "
                    f"{src.count(old)} раз(а) — это НЕ «не различает»")
                continue
            cli.write_text(src.replace(old, new))
            say(f"\n=== МУТАЦИЯ двери {door} (sha256 "
                f"{_sha(cli.read_bytes())[:12]}) ===")
            mutants[door] = sweep(probes, repo_root, timeout, door, say)
            restore()

        restore()
    finally:
        if opened:
            dm.close_window(str(repo_root))

    subject, distinguished = [], {}
    for door, rows in mutants.items():
        changed = [n for n in seeing if rows[n]["state"] != base[n]["state"]]
        if changed:
            distinguished[door] = changed
        else:
            subject.append(door)

    lo = len(subject)
    hi = lo + len(no_spec) + len(anchor_errors)
    return {
        "repo_root": str(repo_root), "tool_root": str(tool_root),
        "cli_sha256": pristine_sha,
        "fork_doors": fork, "probes": probes,
        "sees_named_tree": seeing, "blind_to_named_tree": blind,
        "base": base, "canary": canary, "mutants": mutants,
        "distinguished": distinguished, "subject": subject,
        "no_spec": no_spec, "anchor_errors": anchor_errors,
        "subject_low": lo, "subject_high": hi,
        # Вилка переписи ДО мутации — чтобы в отчёте было видно, что именно
        # схлопнули, а не только во что оно схлопнулось.
        "census_fork_doors": len(fork),
    }


def render(res: dict) -> str:
    out = ["ВИЛКА ADR-1245, СХЛОПНУТАЯ МУТАЦИЕЙ — различает ли проба дверь доставки",
           f"  дерево МЕРИТСЯ: {res['repo_root']}  (ВЫБОР НАПЕЧАТАН, не угадан)",
           f"  приборы ввезены из: {res['tool_root']}",
           f"  CLI доставки sha256 {res['cli_sha256'][:12]}",
           f"  дверей в вилке переписи: {len(res['fork_doors'])} · "
           f"поднимающих проб: {len(res['probes'])}",
           f"  читают названное дерево: {len(res['sees_named_tree'])} "
           f"(канарейка) · слепы: {len(res['blind_to_named_tree'])}"]
    for door, by in sorted(res["distinguished"].items()):
        out.append(f"  ✅ РАЗЛИЧАЮТ {door} ← {', '.join(by)}")
        for n in by:
            out.append(f"       {n}: база {res['base'][n]['state']} → "
                       f"мутант {res['mutants'][door][n]['state']}")
    for door in res["subject"]:
        out.append(f"  🚨 ПРЕДМЕТ {door}: дверь сломана в fail-OPEN, и ни одна "
                   f"из {len(res['sees_named_tree'])} видящих проб вердикта НЕ "
                   f"СМЕНИЛА — её исход не меряет никто")
    for door in res["no_spec"]:
        out.append(f"  ❔ НЕ ИЗМЕРЕНО {door}: мутации не написано")
    for door, n in sorted(res["anchor_errors"].items()):
        out.append(f"  ❔ НЕ ПРИМЕНЕНА {door}: якорь встречается {n} раз(а)")
    out.append(f"  ВИЛКА: предмет НЕ МЕНЬШЕ {res['subject_low']} и НЕ БОЛЬШЕ "
               f"{res['subject_high']}")
    out.append("— прибор мутирует НАЗВАННОЕ дерево под объявленным окном "
               "(ADR-772) и возвращает байты со сверкой; карточек (инв. #14), "
               "data/, risk-логики и стоп-крана не трогает —")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True,
                    help="дерево, которое МУТИРУЕТСЯ. Обязателен: умолчание "
                         "означало бы мутацию дерева доставки")
    ap.add_argument("--tool-root", default=None,
                    help="дерево, откуда ввозятся приборы (умолчание — дерево "
                         "запущенного прибора, ADR-796); ПЕЧАТАЕТСЯ")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-delivery-tree", action="store_true",
                    help="осознанный обход запрета мутировать дерево прибора")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    tool_root = Path(args.tool_root).resolve() if args.tool_root else \
        Path(__file__).resolve().parent.parent

    if repo_root == tool_root and not args.allow_delivery_tree:
        print(f"НЕ ИЗМЕРЕНО: мутировать дерево запущенного прибора "
              f"({repo_root}) запрещено — долгий прогон, правящий исходники НА "
              f"МЕСТЕ, не живёт в дереве доставки "
              f"(.claude/rules/deployment.md § «БАЙТЫ, КОТОРЫЕ НЕ ЯВЛЯЮТСЯ "
              f"КОДОМ» п. 1). Осознанный обход: --allow-delivery-tree",
              file=sys.stderr)
        return EXIT_UNMEASURED
    if args.allow_delivery_tree and repo_root == tool_root:
        print("⚠️ ОБХОД ОБЪЯВЛЕН (--allow-delivery-tree): мутируется дерево "
              "запущенного прибора", file=sys.stderr)

    say = (lambda *a, **k: None) if args.json else print
    try:
        res = measure(repo_root, tool_root, timeout=args.timeout, say=say)
    except NotMeasured as exc:
        payload = {"measured": False, "reason": str(exc),
                   "repo_root": str(repo_root), "tool_root": str(tool_root)}
        print(json.dumps(payload, ensure_ascii=False, indent=1) if args.json
              else f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr if not args.json else sys.stdout)
        return EXIT_UNMEASURED

    res["measured"] = True
    print(json.dumps(res, ensure_ascii=False, indent=1) if args.json
          else "\n" + render(res))
    if res["subject_high"] > res["subject_low"]:
        return EXIT_UNMEASURED
    return EXIT_FINDINGS if res["subject"] else EXIT_EMPTY


if __name__ == "__main__":
    raise SystemExit(main())
