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
граница ОХВАТА, а не замер его пустоты. И смысла рода прибор не знает: имя, под
которым оба рода верны по замыслу, он назовёт предметом — разрешает это
читатель документа, а не мерка.

## ГЛУБИНА ПЕРЕЧНЯ — ВХОД `--max-depth` (ADR-1328)

Прежде здесь стояло «перечни строк дверь ищет на ОДИН ХОП (её собственный
объявленный предел)». Предел был НАЗВАН и это честно, но жил КОНСТАНТОЙ, то
есть спросить «а за хопом?» было НЕЧЕМ (урок `ADR-1219`). Теперь глубина —
вход, умолчание — `DEPTH_ONE_HOP` САМОЙ ДВЕРИ (своей копии числа у прибора
нет), и выбранное значение ПЕЧАТАЕТСЯ вместе с тем, вход это или умолчание.

**Мерка за хопом ДИФФЕРЕНЦИАЛЬНАЯ.** При `--max-depth > 1` прибор меряет ДВАЖДЫ
— на объявленной глубине и на одном хопе — и называет РАЗНИЦУ поимённо: какие
документы и какие адреса пришли ТОЛЬКО из-за хопа. Одно число за хопом
читалось бы как «стало хуже», тогда как предмет не вырос — вырос ВОПРОС.

Замер #1510 (167 артефактов, прод-каталог): глубина 1 — носителей **7**,
коллизий **10**; глубина 6 (насыщение) — **10** и **22**. Три носителя
(`list_identity_census`, `rule_second_copy_census`, `claim_release_census`)
живут ТОЛЬКО за первым хопом.

Неразбираемая глубина, ноль и отрицательное — **ОТКАЗ код 2 с НАЗВАННОЙ
причиной**, а не молчаливый возврат к умолчанию (инв. #17). Разбирает её сам
прибор, а не `argparse type=int`: код выхода argparse тоже **2**, и тогда
«вход не понят» стало бы неотличимо от «НЕ ИЗМЕРЕНО» (дословный урок ADR-897
п. 2 — рассогласование докладывалось как находка о проводке).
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


def parse_max_depth(raw, default_depth: int):
    """Глубина перечня — ВХОД (ADR-1328). Возвращает `(глубина, причина)`.

    `None` на входе = умолчание САМОЙ ДВЕРИ: своей копии числа у прибора нет.
    Неразбираемое, пустое, нулевое и отрицательное — ОШИБКА с НАЗВАННОЙ
    причиной, а не молчаливый возврат к умолчанию (инв. #17).
    """
    if raw is None:
        return default_depth, None
    text = str(raw).strip()
    if not text:
        return None, "вход --max-depth пуст: это НЕ умолчание, а не названное значение"
    try:
        depth = int(text)
    except ValueError:
        return None, f"вход --max-depth не разобран как целое: {raw!r}"
    if depth < 1:
        return None, (f"вход --max-depth={depth} меньше одного хопа: областей "
                      f"у документа не бывает ноль, и ноль здесь не «не искать», "
                      f"а не названное намерение")
    return depth, None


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


def measure(manifest_path: Path, data_dir: Path, now, door, max_depth: int):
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
        verdict = door(doc, max_depth)
        record["rows_seen"] = verdict["rows_seen"]
        record["scopes_seen"] = verdict.get("scopes_seen")
        record["by_scope"] = [b for b in verdict.get("by_scope", [])
                              if b["verdict"] == "collisions"]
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
    report["max_depth"] = max_depth
    report["addresses"] = sum(len(r.get("by_scope", []))
                              for r in report["subjects"])
    return report


def beyond_one_hop(deep, shallow, one_hop: int):
    """РАЗНИЦА между объявленной глубиной и одним хопом — поимённо.

    Одно число за хопом читалось бы как «стало хуже»: предмет не вырос, вырос
    ВОПРОС. Поэтому разница называет ДОКУМЕНТЫ и АДРЕСА, пришедшие только
    из-за хопа, а при глубине в один хоп честно отвечает `None` — сравнивать
    замер с самим собой значило бы объявить «роста нет» там, где ничего не
    мерили (инв. #17).
    """
    if deep["max_depth"] <= one_hop:
        return None
    was = {r["path"] for r in shallow["subjects"]}
    now_paths = {r["path"] for r in deep["subjects"]}
    was_addr = {(r["path"], b["scope"], b["name"])
                for r in shallow["subjects"] for b in r.get("by_scope", [])}
    now_addr = {(r["path"], b["scope"], b["name"])
                for r in deep["subjects"] for b in r.get("by_scope", [])}
    return {"documents_came": sorted(now_paths - was),
            "documents_left": sorted(was - now_paths),
            "addresses_came": sorted(now_addr - was_addr),
            "addresses_left": sorted(was_addr - now_addr),
            "documents_one_hop": len(was), "documents_deep": len(now_paths),
            "addresses_one_hop": len(was_addr), "addresses_deep": len(now_addr)}


def verdict_of(report) -> int:
    """Код возврата. «Не измерено» не выдаётся за «чисто» ни в одну сторону."""
    if report["unmeasured_surface"] is not None:
        return EXIT_UNMEASURED
    if report["subjects"]:
        return EXIT_SUBJECT
    if report["judged"] == 0:
        return EXIT_UNMEASURED
    return EXIT_CLEAN


def render(report, manifest_path, data_dir, now, now_declared,
           depth_declared=False, delta=None) -> list:
    out = [
        f"поверхность: {manifest_path} (ВЫБОР НАПЕЧАТАН, не угадан)",
        f"документы:   {data_dir}",
        f"момент:      {now.isoformat()} "
        f"({'ВХОД --now' if now_declared else 'УМОЛЧАНИЕ: стенные часы'})",
        f"глубина:     {report.get('max_depth')} хоп(ов) "
        f"({'ВХОД --max-depth' if depth_declared else 'УМОЛЧАНИЕ двери'})",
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
            for found in rec.get("by_scope") or []:
                out.append(f"       область {found['scope']} · имя "
                           f"`{found['name']}`: ШАПКА {found['header']} · "
                           f"СТРОКА {', '.join(found['rows'])}")
    for rec in report["unmeasured"]:
        out.append(f"  ◻️ НЕ ИЗМЕРЕНО  {rec['path']}: {rec['why']}")
    low = len(subjects)
    out.append(f"ВИЛКА населения: {low} … {low + len(report['unmeasured'])} — "
               f"НЕ ИЗМЕРЕННОЕ нулём не считается (инв. #17)")
    out.append(f"адресов (область+имя) у предмета: {report.get('addresses')} — "
               f"документ и адрес суть РАЗНЫЕ счётчики: один документ несёт "
               f"имя в нескольких областях")
    if delta is None:
        out.append("ЗА ХОПОМ: не мерено — глубина равна одному хопу, и "
                   "сравнивать замер с самим собой было бы «роста нет» там, "
                   "где ничего не мерили")
    else:
        out.append(
            f"ЗА ХОПОМ (дифференциал к глубине 1): документов "
            f"{delta['documents_one_hop']} → {delta['documents_deep']} "
            f"(пришло {len(delta['documents_came'])}, ушло "
            f"{len(delta['documents_left'])}) · адресов "
            f"{delta['addresses_one_hop']} → {delta['addresses_deep']} "
            f"(пришло {len(delta['addresses_came'])}, ушло "
            f"{len(delta['addresses_left'])})")
        for path in delta["documents_came"]:
            out.append(f"  ➕ ТОЛЬКО ЗА ХОПОМ  {path} — одним хопом не судился "
                       f"НИ ОДНИМ вопросом")
        for path in delta["documents_left"]:
            out.append(f"  ➖ УШЁЛ С ГЛУБИНОЙ  {path} — это НЕ починка, а смена "
                       f"вопроса: разбирать поимённо")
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
    parser.add_argument("--max-depth", default=None,
                        help="глубина поиска перечней строк в хопах (ADR-1328); "
                             "умолчание — DEPTH_ONE_HOP самой двери, и оно "
                             "ПЕЧАТАЕТСЯ. Разбирает сам прибор, а не argparse: "
                             "код выхода argparse тоже 2")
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
        from spa_core.tests._one_name_two_kinds import (
            one_name_two_kinds as door, DEPTH_ONE_HOP)
    except Exception as exc:                       # дверь не ввезена — третий исход
        print(f"🚨 НЕ ИЗМЕРЕНО: дверь вопроса не ввезена из {repo_root}: {exc}",
              file=sys.stderr)
        return EXIT_UNMEASURED

    max_depth, why = parse_max_depth(args.max_depth, DEPTH_ONE_HOP)
    if max_depth is None:
        print(f"🚨 НЕ ИЗМЕРЕНО: {why}", file=sys.stderr)
        return EXIT_UNMEASURED

    report = measure(manifest_path, data_dir, now, door, max_depth)
    # Дифференциал к одному хопу — ВТОРОЙ зов той же меры, а не вычитание из
    # памяти: «пришло/ушло» обязано быть сведено ПОИМЁННО (урок ADR-1298).
    delta = None
    if max_depth > DEPTH_ONE_HOP and report["unmeasured_surface"] is None:
        shallow = measure(manifest_path, data_dir, now, door, DEPTH_ONE_HOP)
        delta = beyond_one_hop(report, shallow, DEPTH_ONE_HOP)
    code = verdict_of(report)
    if args.json:
        print(json.dumps({**report, "exit_code": code,
                          "manifest": str(manifest_path),
                          "data_dir": str(data_dir), "now": now.isoformat(),
                          "beyond_one_hop": delta},
                         ensure_ascii=False, indent=2))
    else:
        print("\n".join(render(report, manifest_path, data_dir, now,
                               args.now is not None,
                               args.max_depth is not None, delta)))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
