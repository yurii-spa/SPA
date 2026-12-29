#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Перепись: РОД записи ГРАНИЦЫ оси контекста — АДРЕС или НЕ-АДРЕС.

ADR-1351…ADR-1353 научили ось контекста открывать местных помощников, встроенные
имена и один хоп через ввоз. Всё, чего ось открыть не может, она честно кладёт в
``blocked`` и ПЕЧАТАЕТ — это объявленная граница, а не молчание.

**Чего у границы не было — РОДА.** Запись ``blocked`` печаталась ОДНОЙ строкой
над несколькими разными состояниями, и читатель не мог отличить

* «граница НАЗВАЛА АДРЕС» — написание указывает на имя, которое можно искать
  дальше (ввезённый помощник — ADR-1352, встроенное имя — ADR-1324, точечное имя
  — ADR-1322, **местный класс того же модуля**), от
* «граница АДРЕСА НЕ НАЗВАЛА» — зовомое добыто ВЫРАЖЕНИЕМ (метод литерала,
  элемента таблицы, результата зова; таблица функций; ``getattr``; лямбда), и
  искать дальше нечего НИКАКИМ написанием.

Ошибка шла в ОПАСНУЮ сторону: ``blocked`` выглядел списком адресов, которые
кто-то однажды догонит, — дословно дефект ADR-1348 (одна причина над двумя
состояниями), только у границы, а не у параметра.

**Долг назван заказом владельца** (G1307 п. 10, СЕМНАДЦАТЫЙ): «зов, добытый НЕ
ПО ИМЕНИ и не методом (``getattr``, таблица функций, ``functools.partial``),
осью не судится вовсе — население НЕ ИЗМЕРЕНО». Эта перепись его меряет.

**РАЗБОР — ЕДИНСТВЕННОЙ ДВЕРЬЮ ПРОИЗВОДИТЕЛЯ** :func:`origin_tip_read_census.
border_kind`, ввезённой из дерева ЗАПУЩЕННОГО CLI (ADR-796). Своей копии здесь
НЕТ ни одной: разойдись она с осью — перепись называла бы предметом не то, что
судит ось, и «население» отвечало бы о ДРУГОЙ двери.

**ОХВАТ — ВХОД, а не константа** (урок ADR-1219: прибор с зашитым охватом не
умеет ответить на вопрос «а за ним?»). Умолчание ПЕЧАТАЕТСЯ.

**Прибор только ЧИТАЕТ:** ни карточек (инв. #14), ни risk-логики, ни ``data/``,
ни одного пуша. Только stdlib (инв. #4).

Коды возврата: **0** — ЗАМЕР нуля С НАСЕЛЕНИЕМ · **1** — предмет НАЗВАН ·
**2** — НЕ ИЗМЕРЕНО с названной причиной.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util as _ilu
import json
import sys
from pathlib import Path

#: Производитель ЕДИНСТВЕННОЙ двери разбора рода (ADR-796).
PRODUCER_REL = "scripts/origin_tip_read_census.py"

#: Охват ПО УМОЛЧАНИЮ — модули доставки. ВХОД (`--surface`), выбор ПЕЧАТАЕТСЯ.
DEFAULT_SURFACE = ("push_to_github.py", "scripts/push_to_github.py",
                   "push_to_github_batch.py", "scripts/safe_site_push.py")

MEASURED_EXIT = 0
SUBJECT_EXIT = 1
UNMEASURED_EXIT = 2

#: Вердикт → код возврата. **ОБЪЯВЛЕНИЕ ОДНО.** Первая редакция выводила код
#: заново (`SUBJECT_EXIT if got["nonaddress"] else MEASURED_EXIT`), то есть
#: правило «безадресных нет ⇒ предмета нет» стояло ДВАЖДЫ — в вердикте и в
#: коде. Нашёл это мутационный прогон #1541 (M21, «убита НЕ ТЕМ»): мутация,
#: заклинившая ВЕРДИКТ на `measured_zero`, оставляла код возврата ВЕРНЫМ, то
#: есть отчёт и код расходились МОЛЧА. Дословно находка M13 ADR-1355.
EXIT_BY_VERDICT = {"measured_zero": MEASURED_EXIT,
                   "subject": SUBJECT_EXIT,
                   "unmeasured": UNMEASURED_EXIT}


def load_producer(root: Path):
    """Ввезти производителя → ``(модуль, why)``. Отсутствие — ТРЕТИЙ исход.

    Дверь берётся ИЗ ДЕРЕВА, НАЗВАННОГО ВХОДОМ, а не по ``sys.path`` прибора:
    ответил бы второй — перепись судила бы предмет копией производителя,
    установленной на машине, а не той, о которой задан вопрос.

    **Отсутствие двери есть НЕ ИЗМЕРЕНО, а не ноль** (инв. #17): перепись без
    двери разбора ответила бы «предмета нет», ничего не измерив, — тише
    красного отказа и потому опаснее (урок ``pyflakes``).
    """
    path = Path(root) / PRODUCER_REL
    if not path.exists():
        return None, (f"производителя `{PRODUCER_REL}` нет в дереве {root} — "
                      f"ЕДИНСТВЕННОЙ двери разбора рода нет: НЕ ИЗМЕРЕНО")
    try:
        spec = _ilu.spec_from_file_location("_border_kind_producer", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                    # noqa: BLE001
        return None, (f"производитель `{PRODUCER_REL}` не ввезён "
                      f"({type(exc).__name__}: {exc}) — НЕ ИЗМЕРЕНО")
    for need in ("border_kind", "context_reach", "declared_doors",
                 "BORDER_KINDS", "BORDER_NONADDRESS_FORMS", "CONTEXT_MAX_HOPS"):
        if getattr(mod, need, None) is None:
            return None, (f"у производителя `{PRODUCER_REL}` нет `{need}` — "
                          f"судить род нечем: НЕ ИЗМЕРЕНО")
    return mod, ""


def census_file(producer, path: Path, hops: int, prefixes) -> dict:
    """Один файл охвата → роды его границы. Байты не разбираются ⇒ НЕ ИЗМЕРЕНО.

    Двери ПЕРЕЧИСЛЯЮТСЯ дверью производителя ``declared_doors``, а не набраны
    списком: набранный перечень укорачивается молча, и перепись отвечала бы о
    дверях, которые помнил автор (урок ADR-1347 о замкнутом перечне проводки).
    """
    try:
        src = path.read_text(encoding="utf-8")
    except Exception as exc:                                    # noqa: BLE001
        return {"why": f"байты не прочитаны ({type(exc).__name__}: {exc})"}
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return {"why": f"байты не разбираются ({exc})"}
    doors = [d if isinstance(d, str) else d[0]
             for d in producer.declared_doors(src, prefixes)]
    tally, sites = {}, []
    for door in doors:
        reach = producer.context_reach(tree, door, hops)
        for rec in reach["blocked_kinds"]:
            tally[rec["kind"]] = tally.get(rec["kind"], 0) + 1
            sites.append({**rec, "door": door})
    return {"doors": doors, "tally": tally, "sites": sites, "why": ""}


def census(root: Path, surface, hops: int, prefixes) -> dict:
    """Свод по охвату. Три исхода РАЗЛИЧИМЫ (инв. #17)."""
    producer, why = load_producer(root)
    if producer is None:
        return {"verdict": "unmeasured", "why": why, "root": str(root)}
    if hops is None:
        hops = producer.CONTEXT_MAX_HOPS
    tally = {kind: 0 for kind in producer.BORDER_KINDS}
    per_file, unmeasured, subject = {}, [], []
    for rel in surface:
        path = Path(root) / rel
        if not path.exists():
            unmeasured.append({"file": rel, "why": "пути нет в дереве"})
            continue
        got = census_file(producer, path, hops, prefixes)
        if got["why"]:
            unmeasured.append({"file": rel, "why": got["why"]})
            continue
        per_file[rel] = {"doors": len(got["doors"]), "tally": got["tally"]}
        for kind, num in got["tally"].items():
            tally[kind] = tally.get(kind, 0) + num
        for rec in got["sites"]:
            if rec["kind"] in producer.BORDER_NONADDRESS_FORMS:
                subject.append({"file": rel, **rec})
    nonaddress = sum(tally.get(k, 0) for k in producer.BORDER_NONADDRESS_FORMS)
    address = sum(tally.get(k, 0) for k in producer.BORDER_ADDRESS_FORMS)
    #: «Ни одного файла охвата не прочитано» есть НЕ ИЗМЕРЕНО, а не ЗАМЕР нуля:
    #: пустой ответ о пустой поверхности неотличим от пустого ответа о полной.
    if not per_file:
        return {"verdict": "unmeasured", "root": str(root),
                "surface": list(surface), "unmeasured": unmeasured,
                "why": ("ни один путь охвата не прочитан — судить род нечем: "
                        "НЕ ИЗМЕРЕНО")}
    return {"verdict": "subject" if nonaddress else "measured_zero",
            "root": str(root), "surface": list(surface), "hops": hops,
            "tally": tally, "address": address, "nonaddress": nonaddress,
            "per_file": per_file, "subject": subject,
            "unmeasured": unmeasured, "why": ""}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--surface", action="append",
                    help="путь охвата (повторяемый); умолчание ПЕЧАТАЕТСЯ")
    ap.add_argument("--context-depth", type=int, default=None,
                    help="предел хопа оси контекста; умолчание — "
                         "CONTEXT_MAX_HOPS производителя, и оно ПЕЧАТАЕТСЯ")
    ap.add_argument("--door-prefix", action="append",
                    help="приставка имени двери (повторяемая)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    chosen = tuple(args.surface) if args.surface else DEFAULT_SURFACE
    origin = "ВХОД" if args.surface else "УМОЛЧАНИЕ"
    got = census(root, chosen, args.context_depth,
                 tuple(args.door_prefix) if args.door_prefix else None)

    if args.json:
        print(json.dumps({**got, "surface_origin": origin},
                         ensure_ascii=False, indent=2))
    else:
        print(f"охват: {origin} — {', '.join(chosen)} · дерево {root}")
        if got["verdict"] == "unmeasured":
            print(f"⚠️ НЕ ИЗМЕРЕНО: {got['why']}")
            for rec in got.get("unmeasured", []):
                print(f"    {rec['file']}: {rec['why']}")
            return EXIT_BY_VERDICT[got["verdict"]]
        print(f"РОД ЗАПИСИ ГРАНИЦЫ ОСИ КОНТЕКСТА (предел хопа {got['hops']})")
        for rel, info in sorted(got["per_file"].items()):
            named = sum(info["tally"].values())
            print(f"  {rel}: дверей {info['doors']} · записей границы {named}")
        print(f"  АДРЕС НАЗВАН: {got['address']} · "
              f"АДРЕСА НЕТ: {got['nonaddress']}")
        for kind, num in got["tally"].items():
            mark = "🔎" if num and kind.startswith("nonaddress") else "  "
            print(f"    {mark} {kind}: {num}")
        for rec in got.get("unmeasured", []):
            print(f"  [НЕ ИЗМЕРЕНО] {rec['file']}: {rec['why']}")
        if got["nonaddress"]:
            print(f"  🔎 ПРЕДМЕТ: {got['nonaddress']} запис(ь/и/ей) границы "
                  f"АДРЕСА НЕ НАЗЫВАЮТ — искать дальше нечего никаким "
                  f"написанием")
            for rec in got["subject"][:8]:
                print(f"      {rec['file']}:{rec['lineno']} "
                      f"[{rec['kind']}] в `{rec['carrier']}` — {rec['code']}")
        else:
            print("  ✅ ЗАМЕР НУЛЯ: каждая запись границы НАЗВАЛА АДРЕС")
        print("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни risk-логики, "
              "ни data/ —")
    return EXIT_BY_VERDICT[got["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
