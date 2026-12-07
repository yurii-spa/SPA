#!/usr/bin/env python3
"""scripts/lib/undelivered_prefix.py — вердикт шага 0a ДОХОДИТ ДО СЕССИИ.

**Зачем это вообще нужно.** Шаг 0a (`scripts/check_undelivered_work.py`) объявлен
ОБЯЗАТЕЛЬНЫМ в `docs/ORCHESTRATOR_PROTOCOL.md` («Шаг 0a — „объявил → доставил?“
(ОБЯЗАТЕЛЬНО, до выбора задачи)»), доставлен, покрыт тестами и отвечает ВЕРНО. Чего у
него не было — **вызывающего в том единственном месте, которое сессия читает: в
ПРОМПТЕ.** Мест объявления шага цикла два (`scripts/agent_orchestrator.sh` — текст,
который сессия исполняет, и `docs/ORCHESTRATOR_PROTOCOL.md` — документ), и по шагу 0a
они РАСХОДИЛИСЬ: документ называл его обязательным, промпт не называл вовсе.

Цена замерена 29.11 (цикл #1288, ADR-1142): в тот день НЕДОСТАВЛЕННОЙ лежала работа
ДВУХ мёртвых сессий сразу — `cycle-26651` (#1287, ADR-1140, мера §50 «Проверена
формула Paper APY», 12 файлов) и `cycle-43938` (#1282, ADR-1136→1141, мера §50
«Реализован deterministic portfolio optimization capability»). Шаг 0a называл обе
поимённо и выходил кодом 2. Его просто никто не спрашивал: он живёт в прозе заказа
карточки приказа, а не в протоколе промпта, — и ровно это та форма, о которой уже
написан комментарий к шагу 0a-ГОЛОД в самой обёртке: «протокол его называл, запускать
его было некому… сессия читает только PROMPT. Строка в логе этого не делает — цикл в
лог не смотрит».

**Почему классификатор отдельным файлом, а не тремя строками в обёртке.** По той же
причине, что у `scripts/lib/starvation_verdict.sh`: у классификации обязан быть
ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, а тело обёртки целиком запускает цикл и в тесте исполнимо
только через песочницу. Отдельный файл спрашивается прямым вызовом с конкретной парой
(код, отчёт).

**Почему python, а не sourceable-`.sh`.** Шкала кода возврата шага 0a такова, что
**код 2 ПЕРЕБИВАЕТ код 1** («что-то не измерено» сильнее «есть находки»). Значит по
одному коду нельзя узнать, есть ли находки: 29.11 шаг вышел кодом 2 И нёс 17 находок
одновременно. Классификатор, читающий только код, сказал бы «НЕ ИЗМЕРЕНО» там, где
лежит названная потерянная работа, — то есть подменил бы находку третьим исходом.
Поэтому читается СТРУКТУРНЫЙ отчёт (`--json`), а не код и не текст рендера.

**Три исхода различимы (инв. #17).**

* находки есть ⇒ они НАЗВАНЫ поимённо, и префикс велит поднять работу ДО выбора задачи;
* находок нет и всё измерено ⇒ **префикс ПУСТ** (промпт не засоряем — тот же выбор, что
  у шага 0a-ГОЛОД: иначе находка перестаёт быть сигналом);
* отчёт не прочитан / не разобран / код не число ⇒ **«ШАГ 0a НЕ ИЗМЕРЕН»** с НАЗВАННОЙ
  причиной. Молчание здесь читалось бы как «вся работа доставлена» — ровно тот
  fail-OPEN, из-за которого работа двух сессий простояла незамеченной.

**ВТОРОЙ ПРЕДМЕТ, ОТДЕЛЬНОЙ СТРОКОЙ (ADR-1208).** Шаг 0a с 07.12 спрашивает и второй
носитель того же притязания — КАТАЛОГ ПАМЯТИ, который грузится в каждую сессию: «запись
называет модуль Python — есть ли он на базе?». Этот вердикт переводится в промпт СВОЕЙ
строкой (:func:`memory_part`) и НЕ сливается с вердиктом о недоставленной работе: «память
врёт» и «работа потеряна» чинятся по-разному (у первого починка у ЗАПИСИ, у второго — у
доставки), а одна строка на два предмета научила бы читать её как одно. Раздел
`memory_claims` намеренно НЕ входит в :data:`FINDING_SECTIONS`: его отсутствие гасит вердикт
О ПАМЯТИ, а не весь шаг 0a.

Усечение списка НАЗЫВАЕТСЯ: напечатано, сколько путей не показано и какой командой
читается полный отчёт. Молча обрезанный список учит пролистывать раздел целиком.

Прибор только ЧИТАЕТ: ни карточек, ни `data/`, ни деревьев он не касается.

Использование (так его зовёт `scripts/agent_orchestrator.sh`):

    python3 scripts/check_undelivered_work.py --json > /tmp/r.json; rc=$?
    python3 scripts/lib/undelivered_prefix.py --rc "$rc" --report /tmp/r.json
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

#: Сколько недоставленных путей называть поимённо. Остальные СЧИТАЮТСЯ и число
#: печатается: усечение, о котором не сказано, неотличимо от отсутствия.
NAMED_PATHS = 8

#: Разделы отчёта, строки которых означают НАСТОЯЩУЮ недоставленную работу. Список
#: ЗАМКНУТ намеренно: разделы «объявлено, но не существовало нигде» (`nowhere`),
#: «удалено на origin» (`deleted_on_origin`), «снято объявлением `--dropped`»
#: (`dropped`) и «не истекло окно ожидания живой сессии» (`fresh`) находками НЕ
#: являются — у каждого своя названная причина в докстринге шага 0a, и тянуть их в
#: промпт значило бы учить сессию пролистывать раздел.
FINDING_SECTIONS = ("findings", "orphan_registrations")

#: Команда, которой сессия читает полный отчёт. Печатается всегда, когда список усечён
#: либо когда что-то не измерено.
FULL_REPORT_CMD = "python3 scripts/check_undelivered_work.py"

#: Раздел шага 0a о притязаниях ПАМЯТИ (ADR-1208). Намеренно НЕ входит в
#: :data:`FINDING_SECTIONS`: его отсутствие обязано гасить вердикт О ПАМЯТИ, а НЕ
#: весь шаг 0a. Внеси его туда — и отчёт отстающего дерева (прод-дерево отстаёт от
#: origin ПО ПОСТРОЕНИЮ) объявлял бы «ШАГ 0a НЕ ИЗМЕРЕН» целиком, то есть ослабил
#: бы вердикт о потерянной работе ради advisory-вердикта о записке.
MEMORY_SECTION = "memory_claims"

#: Команда прибора притязаний — печатается вместе с находкой, чтобы починка стоила
#: один зов, а не поиск (тот же порядок, что у отказов пушера).
MEMORY_PROBER_CMD = "python3 scripts/memory_named_module_census.py"


class NotMeasured(Exception):
    """Вердикт шага 0a не прочитан. Причина обязана быть названа."""


def _load(report_path: Optional[str], raw: Optional[str]) -> Dict[str, Any]:
    """Отчёт шага 0a как структура. Любая неудача — :class:`NotMeasured` с причиной."""
    if raw is None:
        if not report_path:
            raise NotMeasured("ни --report, ни отчёт на stdin не переданы")
        try:
            with open(report_path, "r", encoding="utf-8") as fh:
                raw = fh.read()
        except OSError as exc:
            raise NotMeasured(f"отчёт {report_path} не прочитан: {exc}") from exc
    if not raw.strip():
        raise NotMeasured("отчёт шага 0a ПУСТ — это не «всё доставлено», а отсутствие вердикта")
    try:
        doc = json.loads(raw)
    except (ValueError, TypeError) as exc:
        head = raw.strip().splitlines()[0][:200] if raw.strip() else ""
        raise NotMeasured(
            f"отчёт шага 0a не разобран как JSON ({exc}); первая строка: {head!r}") from exc
    if not isinstance(doc, dict):
        raise NotMeasured(f"отчёт шага 0a не объект, а {type(doc).__name__}")
    return doc


def _rows(doc: Dict[str, Any], section: str) -> List[Dict[str, Any]]:
    """Строки раздела. Раздела нет либо он не список ⇒ пусто (считает :func:`findings`)."""
    rows = doc.get(section)
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def missing_sections(doc: Dict[str, Any]) -> List[str]:
    """Разделы находок, которых в отчёте НЕТ или которые не список.

    Это НЕ «находок нет»: отчёт другой версии шага 0a (прод-дерево отстаёт от origin
    по построению) мог бы не иметь раздела вовсе, и прочитать его отсутствие как ноль
    значило бы снова превратить «не измерено» в «чисто».
    """
    out = []
    for s in FINDING_SECTIONS:
        if not isinstance(doc.get(s), list):
            out.append(s)
    return out


def findings(doc: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """Недоставленные пути: `(сессия, путь, состояние)`, в порядке отчёта, без дублей."""
    seen, out = set(), []
    for section in FINDING_SECTIONS:
        for row in _rows(doc, section):
            path = str(row.get("path") or "")
            if not path:
                continue
            key = (str(row.get("session") or ""), path)
            if key in seen:
                continue
            seen.add(key)
            out.append((key[0] or "сессия не названа", path,
                        str(row.get("state") or "состояние не названо")))
    return out


def unmeasured_count(doc: Dict[str, Any]) -> Tuple[int, int, str]:
    """`(своих строк «НЕ ИЗМЕРЕНО», строк у ЧУЖИХ клонов, причина образцом)`.

    Числа разведены намеренно: журнал объявлений у каждого клона репозитория СВОЙ, и
    сложить их в одно число значило бы выдать неизмеренное у зеркала за неизмеренное
    в своём дереве. Чужой клон, который не измерен ЦЕЛИКОМ, считается одной строкой —
    сколько у него внутри, из своего дерева не видно.
    """
    rows = _rows(doc, "unmeasured")
    sample = ""
    for r in rows:
        reason = str(r.get("reason") or "").strip()
        if reason:
            sample = reason
            break
    sibling = 0
    for s in _rows(doc, "sibling_clones"):
        if str(s.get("state") or "") != "measured":
            sibling += 1
            if not sample:
                sample = (f"чужой объявленный клон "
                          f"{s.get('root') or s.get('log') or '?'} не измерен ЦЕЛИКОМ")
            continue
        own = s.get("unmeasured")
        if isinstance(own, list) and own:
            sibling += len(own)
            if not sample:
                first = next((str(x.get("reason") or "").strip()
                              for x in own if isinstance(x, dict)), "")
                if first:
                    sample = f"у клона {s.get('root') or '?'}: {first}"
    return len(rows), sibling, sample


def memory_part(doc: Dict[str, Any]) -> str:
    """Строка промпта о притязаниях памяти. Пустая = в промпт не идёт.

    **Три исхода различимы** (инв. #17), и ровно один из них молчит:

    * притязания ЕСТЬ ⇒ записи названы поимённо, вместе с модулями, которых на базе
      нет, и с командой прибора. Ложное утверждение о состоянии мира читается
      КАЖДОЙ сессией как «класс уже измерен», и поэтому оно дороже молчания;
    * ИЗМЕРЕННЫЙ ноль ⇒ **пусто.** Тот же выбор, что у шага 0a-ГОЛОД при коде 0 и у
      находок ниже: промпт, в котором печатается каждый зелёный замер, учит
      пролистывать префикс целиком, и тогда находка перестаёт быть сигналом.
      Измеренный ноль при этом НЕ исчезает — он печатается РАЗДЕЛОМ отчёта;
    * раздела нет · он не объект · исход незнакомый · прибор объявил НЕ ИЗМЕРЕНО ⇒
      строка «вердикт о памяти НЕ ИЗМЕРЕН» с НАЗВАННОЙ причиной. Молчание здесь
      читалось бы как «память не врёт» — ровно тот fail-OPEN, против которого и
      написан прибор.
    """
    row = doc.get(MEMORY_SECTION)
    if not isinstance(row, dict):
        kind = "раздела нет" if row is None else f"раздел не объект, а {type(row).__name__}"
        return (f"ШАГ 0a: вердикт о ПАМЯТИ НЕ ИЗМЕРЕН ({kind} — версия шага 0a в дереве "
                f"не та, которую ждёт классификатор). Это НЕ «память не врёт»: "
                f"{MEMORY_PROBER_CMD}")
    outcome = str(row.get("outcome") or "")
    if outcome == "ok":
        return ""
    if outcome == "findings":
        rows = [r for r in (row.get("findings") or []) if isinstance(r, dict)]
        named = rows[:NAMED_PATHS]
        listed = " · ".join(
            f"{r.get('note')} → {', '.join(str(x) for x in (r.get('absent') or []))}"
            for r in named)
        hidden = len(rows) - len(named)
        tail = f"; ещё {hidden} запись(ей) НЕ ПОКАЗАНО" if hidden else ""
        return (f"ШАГ 0a — ПАМЯТЬ НАЗЫВАЕТ МОДУЛЬ, КОТОРОГО НЕТ НА БАЗЕ, "
                f"{len(rows)} запись(ей): {listed}{tail}. Запись грузится в КАЖДУЮ "
                f"сессию и говорит «класс уже измерен прибором» — починка у ЗАПИСИ "
                f"(назвать то, что есть, либо доставить то, что названо): "
                f"{MEMORY_PROBER_CMD}")
    why = str(row.get("why") or "").strip() or "причина не названа"
    if outcome and outcome != "unmeasured":
        why = f"исход {outcome!r} классификатору незнаком; {why}"
    return (f"ШАГ 0a: вердикт о ПАМЯТИ НЕ ИЗМЕРЕН ({why}) — нулём это не считается: "
            f"{MEMORY_PROBER_CMD}")


def prefix(rc: Any, doc_or_error: Any) -> str:
    """Префикс промпта для пары (код шага 0a, отчёт). Пустая строка = не трогать промпт.

    `doc_or_error` — либо разобранный отчёт, либо :class:`NotMeasured`.
    """
    if isinstance(doc_or_error, NotMeasured):
        return (f"ШАГ 0a НЕ ИЗМЕРЕН (код {rc}): {doc_or_error}. Это НЕ «вся работа прошлых "
                f"циклов доставлена» — спроси дерево руками ДО выбора задачи: "
                f"{FULL_REPORT_CMD}. ")
    doc = doc_or_error
    try:
        code = int(rc)
    except (TypeError, ValueError):
        return (f"ШАГ 0a НЕ ИЗМЕРЕН: код возврата {rc!r} не число — классифицировать вердикт "
                f"нечем. Это НЕ «вся работа доставлена»: {FULL_REPORT_CMD}. ")

    gaps = missing_sections(doc)
    rows = findings(doc)
    un_own, un_sibling, un_sample = unmeasured_count(doc)

    if gaps:
        return (f"ШАГ 0a НЕ ИЗМЕРЕН (код {code}): в отчёте нет раздел(ов) находок "
                f"{', '.join(gaps)} — версия шага 0a в дереве не та, которую ждёт "
                f"классификатор. Это НЕ «находок нет»: {FULL_REPORT_CMD}. ")

    parts: List[str] = []
    if rows:
        named = rows[:NAMED_PATHS]
        listed = " · ".join(f"{p} [{st}, {s}]" for s, p, st in named)
        hidden = len(rows) - len(named)
        tail = (f"; ещё {hidden} путь(ей) НЕ ПОКАЗАНО — полный отчёт: {FULL_REPORT_CMD}"
                if hidden else "")
        parts.append(
            f"ШАГ 0a — НЕДОСТАВЛЕННАЯ РАБОТА, {len(rows)} путь(ей) мёртвых сессий: {listed}"
            f"{tail}. Поднять ЕЁ до выбора своей задачи (протокол, «Шаг 0a»): работа уже "
            f"сделана и измерена, а на origin/main её нет — потерять её дороже, чем сделать "
            f"новую")
    if un_own or un_sibling:
        counted = f"{un_own} в своём дереве"
        if un_sibling:
            counted += f" + {un_sibling} у чужих объявленных клонов"
        parts.append(
            f"ШАГ 0a: НЕ ИЗМЕРЕНО {counted} — нулём это не считается"
            + (f" (образец: {un_sample})" if un_sample else "")
            + f"; полный отчёт: {FULL_REPORT_CMD}")
    # Притязания памяти — ОТДЕЛЬНАЯ строка и ОТДЕЛЬНЫЙ предмет: «память врёт» и
    # «работа потеряна» сливать нельзя (ADR-1208). Пустая строка = измеренный ноль.
    mem = memory_part(doc)
    if mem:
        parts.append(mem)
    if not parts:
        # Всё измерено и всё доставлено — промпт не засоряем: иначе находка перестаёт
        # быть сигналом (тот же выбор, что у шага 0a-ГОЛОД при коде 0).
        return ""
    return ". ".join(parts) + ". "


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Префикс промпта по вердикту шага 0a (read-only, stdlib).")
    ap.add_argument("--rc", default=None,
                    help="код возврата scripts/check_undelivered_work.py")
    ap.add_argument("--report", default=None,
                    help="файл с его --json выводом (иначе читается stdin)")
    args = ap.parse_args(argv)

    raw = None
    if not args.report:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    try:
        doc: Any = _load(args.report, raw)
    except NotMeasured as exc:
        doc = exc
    sys.stdout.write(prefix(args.rc, doc))
    # Код 0 ВСЕГДА: классификатор не выносит вердикта о работе, он его ПЕРЕВОДИТ.
    # Ненулевой код здесь обёртка прочла бы как свою поломку и промпт остался бы без
    # префикса — то есть молчание вернулось бы ровно там, где его и чинят.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
