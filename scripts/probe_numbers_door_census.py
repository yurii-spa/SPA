#!/usr/bin/env python3
"""Перепись ДВЕРЕЙ К ДЕРЕВУ у проб приёмки (ADR-1177).

Вопрос: **скольким пробам ось «дерево ЧИСЕЛ» отвечает `НЕ ИЗМЕРЕНО» о своём
собственном вопросе.** До ADR-1177 ось спрашивала ОДНУ дверь (`data_dir`) из
трёх объявленных (`spa_core.monitoring.card_acceptance.PROBE_TREE_INPUTS`), а
`run_probe` проводит ВСЕ ТРИ — поэтому «двери нет» печаталось как «какое дерево
она прочтёт, измерить нечем» у каждой пробы, берущей дерево дверью `repo_root`
или `tracker_dir`, и у каждой, не берущей дерева вовсе.

**Что перепись утверждает.** Какое дерево ДОХОДИТ до пробы — это разрешимо по
подписи (`inspect.signature`), и ответ печатается поимённо вместе с ИМЕНЕМ
двери.

**Чего перепись НЕ утверждает, и это сказано вслух.** Что проба из дошедшего
дерева прочтёт ЧИСЛА — ВТОРОЙ вопрос, и он НЕ ИЗМЕРЕН: достижимость чтения из
байтов пробы требует графа зовов. Строгая форма («в поверхности пробы и одном
хопе нет ни одного неразрешённого зова») даёт предмет **0 из 190** — то есть
пуста ПО ПОСТРОЕНИЮ, и ответ такой формы был бы о ней, а не о мире. Дешёвая
форма («в исходнике пробы встречается подстрока `data`») теряет известного
члена в ОПАСНУЮ сторону: у `reserve_names_what_it_cannot_save` подстрока есть
ТОЛЬКО в докстринге, фразой «живое `data/` не читается», то есть проза сходила
бы за чтение.

Три исхода различимы (инв. #17): дерево НАЗВАНО (дверью, и дверь печатается) ·
дерево выведено по ОТСУТСТВИЮ дверей (дерево МОДУЛЯ — измерено, не неизвестно) ·
НЕ ИЗМЕРЕНО с названной причиной. Код возврата: 0 — неизмеренного нет · 1 —
есть пробы, чьё дерево назвать нечем · 2 — перепись не состоялась.

Прибор только ЧИТАЕТ: реестр проб, их подписи и (если назван) трекер. Ни
карточек, ни `data/`, ни risk-логики он не трогает.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def census(*, data_dir: str | None = None, repo_root: str | None = None,
           tracker_dir: str | None = None) -> dict:
    """Пройти реестр проб и назвать дверь к дереву у каждой.

    Деревья — ВХОДЫ, и ни одно не выводится из другого: умолчание `None`
    означает «вызывающий дерево НЕ НАЗВАЛ», и это самостоятельный ответ, а не
    повод подставить своё (класс ADR-1149/1150).
    """
    try:
        from spa_core.monitoring import card_acceptance as ca
    except Exception as exc:  # noqa: BLE001
        return {"state": "unmeasured",
                "reason": f"реестр проб не ввозится: {type(exc).__name__}: {exc}"}
    probes = getattr(ca, "PROBES", None)
    if not isinstance(probes, dict) or not probes:
        return {"state": "unmeasured",
                "reason": "в ввезённом модуле нет непустого реестра `PROBES` — "
                          "спрашивать подписи нечего"}
    door = getattr(ca, "probe_numbers_tree", None)
    if door is None:
        return {"state": "unmeasured",
                "reason": "у модуля нет двери `probe_numbers_tree` — своей копии "
                          "ответа перепись не делает (она разошлась бы молча)"}
    rows = []
    for name in sorted(probes):
        nt = door(name, data_dir=data_dir, repo_root=repo_root,
                  tracker_dir=tracker_dir)
        rows.append({"probe": name, "state": nt.get("state"),
                     "door": nt.get("door") or "", "root": nt.get("root"),
                     "reason": nt.get("reason") or ""})
    by_state = collections.Counter(r["state"] for r in rows)
    by_door = collections.Counter(r["door"] or "—" for r in rows)
    unmeasured = [r for r in rows if r["state"] == getattr(ca, "NUMBERS_UNMEASURED",
                                                           "unmeasured")]
    return {"state": "measured", "scanned": len(rows), "rows": rows,
            "by_state": dict(by_state), "by_door": dict(by_door),
            "unmeasured": unmeasured,
            "trees": {"data_dir": data_dir, "repo_root": repo_root,
                      "tracker_dir": tracker_dir}}


def report(result: dict) -> list[str]:
    """Строки отчёта. Совпадение печатается ВСЛУХ — молчание о нём неотличимо
    от молчания о том, что никто не мерил."""
    if result.get("state") != "measured":
        return [f"НЕ ИЗМЕРЕНО: {result.get('reason', 'причина не названа')}"]
    t = result["trees"]
    out = [f"двери к дереву у проб приёмки (проб {result['scanned']}):",
           f"  названные деревья — data_dir={t['data_dir'] or 'НЕ НАЗВАНО'} · "
           f"repo_root={t['repo_root'] or 'НЕ НАЗВАНО'} · "
           f"tracker_dir={t['tracker_dir'] or 'НЕ НАЗВАНО'}"]
    for state, n in sorted(result["by_state"].items(), key=lambda kv: -kv[1]):
        out.append(f"  {state}: {n}")
    out.append("  по двери, которой дерево дошло: " +
               " · ".join(f"{d}={n}" for d, n in
                          sorted(result["by_door"].items(), key=lambda kv: -kv[1])))
    if not result["unmeasured"]:
        out.append("  ✅ НЕ ИЗМЕРЕННЫХ нет: у каждой пробы дерево либо НАЗВАНО "
                   "дверью, либо ИЗМЕРЕНО как недоходящее (дверей к дереву у "
                   "пробы нет вовсе — чинить объявлением входа нечего)")
    else:
        for r in result["unmeasured"][:20]:
            out.append(f"  🚨 НЕ ИЗМЕРЕНО {r['probe']}: {r['reason']}")
        if len(result["unmeasured"]) > 20:
            out.append(f"  … и ещё {len(result['unmeasured']) - 20} "
                       f"(полный список — `--json`)")
    out.append("ВТОРОЙ вопрос, ВНЕ переписи: прочтёт ли проба ЧИСЛА из дошедшего "
               "дерева — НЕ ИЗМЕРЕНО, и нулём это не считается (нужен граф зовов; "
               "строгая форма даёт предмет 0 из 190, то есть пуста по построению)")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--tracker-dir", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    result = census(data_dir=args.data_dir, repo_root=args.repo_root,
                    tracker_dir=args.tracker_dir)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for line in report(result):
            print(line)
    if result.get("state") != "measured":
        return 2
    return 1 if result["unmeasured"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
