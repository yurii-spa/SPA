#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ОДНО ИМЯ — ДВА РОДА В ОДНОМ ДОКУМЕНТЕ: перепись населения формы (ADR-1327).

ЗАЧЕМ. `ADR-1326` (цикл #1506, приёмку перемерил #1507) починил ОДИН документ:
`slo_keepability` отвечал под именами `schedule_axis` / `cadence_axis` /
`curated_vs_floor` ДВУМЯ родами — ШАПКА несла перепись (словарь), СТРОКА того же
документа несла вердикт (строку), и читатель не мог узнать, что он получил, не
заглянув в производителя. И тот же ADR назвал свой предел вслух:

> «население формы „одно имя — два рода в ОДНОМ документе" у ДРУГИХ
> производителей **НЕ ИЗМЕРЕНО** — ADR-1326 закрыл ОДИН документ, и нулём это
> не считается; мерка у класса УЖЕ ЕСТЬ, не хватает ПОВЕРХНОСТИ».

Этот прибор и есть та поверхность. Он НИЧЕГО не чинит: читает объявленные
артефакты конституции, задаёт КАЖДОМУ тот же вопрос ЕДИНСТВЕННОЙ дверью и
называет поимённо каждое имя, под которым документ отвечает двумя родами.

## Поверхность — ОБЪЯВЛЕННЫЕ артефакты, и это ВХОД, а не константа

Урок `ADR-1219` дословно: охват переписи обязан быть ВХОДОМ, иначе вопрос «а в
другом месте?» нельзя задать. Поверхность здесь — список `artifacts` из
`architecture/manifest.json`: у каждой записи назван ПУТЬ документа и его
ПРОИЗВОДИТЕЛЬ, то есть ровно те две вещи, которых не хватало ADR-1326. И
`--manifest`, и `--data-dir`, и `--repo-root` — входы, а умолчания ПЕЧАТАЮТСЯ.

Дверь вопроса ОДНА — `spa_core.tests._one_name_two_kinds.one_name_two_kinds`,
ввезённая из дерева ЗАПУЩЕННОГО прибора (`ADR-796`). Своей копии здесь нет ни
одной: разойдись она с той, что держит тест формы, — перепись пускала бы через
себя ровно те документы, из-за которых написана.

## Ось СВЕЖЕСТИ документа — ВТОРОЙ вопрос, и он НЕ схлопывается в первый

Байты на диске и код производителя суть **ДВА РАЗНЫХ утверждения**, и цена
смешения измерена в день написания прибора: живой `data/slo_keepability.json`
снят **2026-10-29** и несёт форму ДО починки, тогда как код того же
производителя уже пишет `*_tally`. Производитель `com.spa.decision_loop`
ВЫКЛЮЧЕН с 29.10 (карточка владельца открыта с 25.11), поэтому его артефакты
стоят на месте. Перепись, не спросившая о возрасте, доложила бы о ПОЧИНЕННОМ
производителе как о предмете — ошибка в ОПАСНУЮ сторону.

Поэтому предмет делится по оси возраста на ТРИ рода, и третий не схлопывается
во второй:

* ``subject_fresh``   — документ внутри объявленного срока ⇒ претензия о СЕГОДНЯ;
* ``subject_stale``   — документ СТАРШЕ срока ⇒ претензия о ПРОШЛОМ производителя,
  и проверять её надо у КОДА, а не у этих байтов;
* ``subject_unaged``  — коллизия есть, возраст **НЕ ИЗМЕРЕН** (нет отметки, она
  не разбирается либо срок не объявлен) — это не «свежий» и не «устаревший».

## Момент — ВХОД, а не стенные часы

`--now <ISO-8601>` (`ADR-897`): прибор судит о свежести, значит момент обязан
приходить входом, иначе его вердикт меняется от календаря. Неразбираемое и
пустое значение — **ОТКАЗ код 2 с причиной**, а не молчаливый возврат к часам
(инв. #17). Умолчание — настоящие часы, и это ПЕЧАТАЕТСЯ.

## Коды возврата

* **0** — судили и предмета нет (вилка печатается: `НЕ ИЗМЕРЕНО` нулём не считается);
* **1** — предмет НАЗВАН (любого из трёх родов);
* **2** — **НЕ ИЗМЕРЕНО**: поверхность не прочитана · дверь не ввезена · ни один
  документ не судился · якорь `--now` не разобран. Причина называется всегда.

## Чего прибор НЕ закрывает

Он судит ДОКУМЕНТЫ, а не КОД: производитель, который пишет спорную форму, но
чей документ сегодня на диске не лежит, этой мерой не судится, и **население
такой формы НЕ ИЗМЕРЕНО** — нулём это не считается. Поверхность — ОБЪЯВЛЕННЫЕ
артефакты: документ, которого конституция не называет, вне охвата, и это
граница ОХВАТА, а не замер его пустоты. Перечни строк дверь ищет на ОДИН ХОП
(её собственный объявленный предел). И смысла рода прибор не знает: имя, под
которым оба рода верны по замыслу, он назовёт предметом — разрешает это
читатель документа, а не мерка.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

#: Коды возврата — по одному на исход, чтобы «не измерено» не слилось с «чисто».
EXIT_CLEAN = 0
EXIT_SUBJECT = 1
EXIT_UNMEASURED = 2

#: Ключ отметки, по которому документ сообщает о себе возраст. Имя взято у
#: ПИСАТЕЛЕЙ артефактов (`atomic_save`-документы системы), а не придумано.
STAMP_KEY = "generated_at"


def default_repo_root() -> Path:
    """Дерево ЗАПУЩЕННОГО прибора (ADR-796), а не прод-константа."""
    return Path(__file__).resolve().parents[1]


def parse_now(raw):
    """Момент — ВХОД (ADR-897). Возвращает `(moment, error)`.

    `None` на входе = стенные часы (боевой путь не меняется ни одним вызовом).
    Пустая или неразбираемая строка — ОШИБКА с причиной, а не возврат к часам.
    """
    if raw is None:
        return _dt.datetime.now(_dt.timezone.utc), None
    text = raw.strip()
    if not text:
        return None, "якорь --now пуст: это НЕ «сейчас», а не названное значение"
    try:
        moment = _dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        return None, f"якорь --now не разобран ({exc}): {raw!r}"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=_dt.timezone.utc)
    return moment, None


def read_surface(manifest_path: Path):
    """Объявленные артефакты. Возвращает `(записи, причина_неизмеримости)`."""
    try:
        raw = manifest_path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"манифест не прочитан: {exc}"
    try:
        doc = json.loads(raw)
    except ValueError as exc:
        return None, f"манифест не разобран как JSON: {exc}"
    if not isinstance(doc, dict):
        return None, "манифест не словарь — перечня артефактов в нём нет"
    items = doc.get("artifacts")
    if not isinstance(items, list):
        return None, "в манифесте нет перечня `artifacts` в объявленной форме"
    named = [a for a in items if isinstance(a, dict) and a.get("path")]
    if not named:
        return None, "перечень `artifacts` не несёт ни одной записи с путём"
    return named, None


def document_age_hours(doc, now):
    """Возраст документа в часах по его СОБСТВЕННОЙ отметке.

    Возвращает `(часы, причина)`. Часы `None` ⇒ возраст НЕ ИЗМЕРЕН, и причина
    названа — отсутствие отметки родом возраста не является (инв. #17).
    """
    stamp = doc.get(STAMP_KEY)
    if stamp is None:
        return None, f"документ не несёт отметки `{STAMP_KEY}`"
    if not isinstance(stamp, str):
        return None, f"отметка `{STAMP_KEY}` не строка: {type(stamp).__name__}"
    try:
        moment = _dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError as exc:
        return None, f"отметка `{STAMP_KEY}` не разобрана ({exc})"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=_dt.timezone.utc)
    return (now - moment).total_seconds() / 3600.0, None


def age_verdict(doc, declared_slo, now):
    """Род предмета по оси возраста: `fresh` · `stale` · `unaged` (+ причина)."""
    hours, why = document_age_hours(doc, now)
    if hours is None:
        return "unaged", None, why
    if not isinstance(declared_slo, (int, float)) or isinstance(declared_slo, bool):
        return "unaged", hours, "конституция не объявила срок (`slo_hours`)"
    if hours <= float(declared_slo):
        return "fresh", hours, None
    return "stale", hours, None


def measure(manifest_path: Path, data_dir: Path, now, door):
    """Перепись. Ничего не пишет и ничего не чинит."""
    surface, why = read_surface(manifest_path)
    if surface is None:
        return {"unmeasured_surface": why, "declared": 0, "judged": 0,
                "subjects": [], "agree": [], "nothing": [], "unmeasured": []}
    report = {"unmeasured_surface": None, "declared": len(surface),
              "subjects": [], "agree": [], "nothing": [], "unmeasured": []}
    for entry in surface:
        path = entry["path"]
        producer = entry.get("producer")
        # `--data-dir` ЕСТЬ каталог, в котором лежат объявленные `data/...`
        # пути: из worktree живого `data/` нет по построению, и прибор обязан
        # уметь спросить ПРОД-каталог, не переставая отвечать о СВОЁМ дереве.
        rel = path[len("data/"):] if path.startswith("data/") else path
        target = data_dir / rel
        record = {"path": path, "producer": producer,
                  "status": entry.get("status"), "slo_hours": entry.get("slo_hours")}
        try:
            raw = target.read_text(encoding="utf-8")
        except OSError as exc:
            record["why"] = f"документ не прочитан: {exc}"
            report["unmeasured"].append(record)
            continue
        try:
            doc = json.loads(raw)
        except ValueError as exc:
            record["why"] = f"документ не разобран как JSON: {exc}"
            report["unmeasured"].append(record)
            continue
        if not isinstance(doc, dict):
            record["why"] = (f"верхний уровень документа не словарь "
                             f"({type(doc).__name__}) — имён шапки у него нет")
            report["unmeasured"].append(record)
            continue
        verdict = door(doc)
        record["rows_seen"] = verdict["rows_seen"]
        if verdict["collisions"]:
            age, hours, why_age = age_verdict(doc, entry.get("slo_hours"), now)
            record["collisions"] = verdict["collisions"]
            record["age"] = age
            record["age_hours"] = None if hours is None else round(hours, 1)
            record["age_why"] = why_age
            report["subjects"].append(record)
        elif verdict["agree"] or verdict["unmeasured"]:
            record["agree"] = sorted(verdict["agree"])
            record["name_unmeasured"] = sorted(verdict["unmeasured"])
            report["agree"].append(record)
        else:
            record["why"] = "ни одно имя шапки не встречено в строках"
            report["nothing"].append(record)
    report["judged"] = (len(report["subjects"]) + len(report["agree"])
                        + len(report["nothing"]))
    return report


def verdict_of(report) -> int:
    """Код возврата. «Не измерено» не выдаётся за «чисто» ни в одну сторону."""
    if report["unmeasured_surface"] is not None:
        return EXIT_UNMEASURED
    if report["subjects"]:
        return EXIT_SUBJECT
    if report["judged"] == 0:
        return EXIT_UNMEASURED
    return EXIT_CLEAN


def render(report, manifest_path, data_dir, now, now_declared) -> list:
    out = [
        f"поверхность: {manifest_path} (ВЫБОР НАПЕЧАТАН, не угадан)",
        f"документы:   {data_dir}",
        f"момент:      {now.isoformat()} "
        f"({'ВХОД --now' if now_declared else 'УМОЛЧАНИЕ: стенные часы'})",
    ]
    if report["unmeasured_surface"] is not None:
        out.append(f"🚨 НЕ ИЗМЕРЕНО: {report['unmeasured_surface']}")
        return out
    subjects = report["subjects"]
    by_age = {"fresh": [], "stale": [], "unaged": []}
    for rec in subjects:
        by_age[rec["age"]].append(rec)
    out.append(
        f"объявленных артефактов: {report['declared']} · "
        f"СУДИЛИ {report['judged']} · рода СОШЛИСЬ {len(report['agree'])} · "
        f"судить нечего {len(report['nothing'])} · "
        f"НЕ ИЗМЕРЕНО {len(report['unmeasured'])}"
    )
    out.append(
        f"ПРЕДМЕТ {len(subjects)}: документ СВЕЖИЙ {len(by_age['fresh'])} "
        f"(претензия о СЕГОДНЯ) · документ УСТАРЕЛ {len(by_age['stale'])} "
        f"(претензия о ПРОШЛОМ) · возраст НЕ ИЗМЕРЕН {len(by_age['unaged'])}"
    )
    for label, key in (("ПРЕДМЕТ · СВЕЖИЙ", "fresh"),
                       ("ПРЕДМЕТ · УСТАРЕЛ", "stale"),
                       ("ПРЕДМЕТ · ВОЗРАСТ НЕ ИЗМЕРЕН", "unaged")):
        for rec in by_age[key]:
            age = ("возраст НЕ ИЗМЕРЕН: " + (rec["age_why"] or "причина не названа")
                   if rec["age_hours"] is None
                   else f"возраст {rec['age_hours']} ч при сроке {rec['slo_hours']} ч")
            out.append(f"  🚨 {label}  {rec['path']} ← {rec['producer']} ({age})")
            for name, kinds in sorted(rec["collisions"].items()):
                out.append(f"       имя `{name}`: ШАПКА {kinds['header']} · "
                           f"СТРОКА {', '.join(kinds['rows'])}")
    for rec in report["unmeasured"]:
        out.append(f"  ◻️ НЕ ИЗМЕРЕНО  {rec['path']}: {rec['why']}")
    low = len(subjects)
    out.append(f"ВИЛКА населения: {low} … {low + len(report['unmeasured'])} — "
               f"НЕ ИЗМЕРЕННОЕ нулём не считается (инв. #17)")
    if not subjects and report["judged"]:
        out.append("✅ предмета нет среди СУДИМЫХ документов — это замер, "
                   "а не молчание")
    out.append("— прибор только ЧИТАЕТ: ни data/, ни risk-логики, "
               "ни карточек (инв. #14) —")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Перепись формы «одно имя — два рода в ОДНОМ документе» "
                    "(ADR-1327): поверхность — объявленные артефакты конституции.")
    parser.add_argument("--repo-root", default=None,
                        help="дерево прибора; умолчание — дерево запущенного файла")
    parser.add_argument("--manifest", default=None,
                        help="манифест конституции; умолчание — "
                             "<repo-root>/architecture/manifest.json")
    parser.add_argument("--data-dir", default=None,
                        help="каталог документов; умолчание — <repo-root>/data")
    parser.add_argument("--now", default=None,
                        help="якорь момента ISO-8601 (ADR-897); "
                             "умолчание — стенные часы, и оно ПЕЧАТАЕТСЯ")
    parser.add_argument("--json", action="store_true",
                        help="машинный отчёт вместо текста")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else default_repo_root()
    manifest_path = (Path(args.manifest).resolve() if args.manifest
                     else repo_root / "architecture" / "manifest.json")
    data_dir = (Path(args.data_dir).resolve() if args.data_dir
                else repo_root / "data")

    now, why = parse_now(args.now)
    if now is None:
        print(f"🚨 НЕ ИЗМЕРЕНО: {why}", file=sys.stderr)
        return EXIT_UNMEASURED

    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    try:
        from spa_core.tests._one_name_two_kinds import one_name_two_kinds as door
    except Exception as exc:                       # дверь не ввезена — третий исход
        print(f"🚨 НЕ ИЗМЕРЕНО: дверь вопроса не ввезена из {repo_root}: {exc}",
              file=sys.stderr)
        return EXIT_UNMEASURED

    report = measure(manifest_path, data_dir, now, door)
    code = verdict_of(report)
    if args.json:
        print(json.dumps({**report, "exit_code": code,
                          "manifest": str(manifest_path),
                          "data_dir": str(data_dir), "now": now.isoformat()},
                         ensure_ascii=False, indent=2))
    else:
        print("\n".join(render(report, manifest_path, data_dir, now,
                               args.now is not None)))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
