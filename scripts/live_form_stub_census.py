#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ЗАГЛУШКА, СОХРАНИВШАЯ ЖИВУЮ ФОРМУ ЗАГОЛОВКА — спрашивать надо ТЕЛО.

ЗАЧЕМ. Цикл #1445 (ADR-1274) нашёл в карточке приказа «Portfolio CIO» ШЕСТЬ
строк объявленной живой формы ``### Заказ G<N> (следующему циклу)``, а заказ в
них был ровно ОДИН: пять тел давно уехали в архив, но СТРОКА осталась живой,
потому что циклы правили ТЕЛО и не трогали ЗАГОЛОВОК. Это четвёртое состояние,
выглядящее как первое (урок ADR-1239): объект объявляет себя живым, а его
собственное тело говорит «снято».

**Соседи молчат, и каждый ВЕРНО.** ADR-1220 судит ДВОЙНИКОВ одного номера, а не
КРАТНОСТЬ живой формы. ADR-1243 (ссылка на преемника) живость принимает ВХОДОМ.
``guard_card_section_loss`` (ADR-729) судит ПОТЕРЮ раздела — заглушка ничего не
теряет, она ЗАПОЛНЯЕТ. Храповик веса карточки (ADR-1066) мерит ЦЕНУ ЧТЕНИЯ.
ADR-1239 судит ТОКЕН-заглушку в позиции доказательства, а здесь тело честно
СКАЗАЛО о себе правду — лжёт ЗАГОЛОВОК.

ЧТО ЗДЕСЬ ПРЕДМЕТ, А ЧТО НЕТ. «Заголовок и тело расходятся» само по себе
вредом не является: расхождение вредит там, где по ФОРМЕ ЗАГОЛОВКА кто-то
ВЫБИРАЕТ. Поэтому форма объявляется вместе со своим ЧИТАТЕЛЕМ (таблица
``FORMS``, поле ``reader``), и имя читателя ПЕЧАТАЕТСЯ: форма без читателя —
это не «чисто», это другой вопрос.

ЗАМЕР, ради которого прибор написан (цикл #1446, вершина ``5095ae4dda`` —
то есть УЖЕ ПОСЛЕ починки ADR-1274; охват по умолчанию, 3 271 страница):

=====================================================  =======
ось                                                     ответ
=====================================================  =======
разделов читаемой формы, живых по телу                 **1 196**
ПРЕДМЕТ — заглушка в живой форме                       **15**
  из них В КАРТОЧКЕ ПРИКАЗА (форма ``post_record``)     **4**
  из них в архивных страницах                          **11**
живая форма ЗАКАЗА в самой карточке приказа             **0** (приёмка ADR-1274)
кандидаты СЛАБОЙ оси                                   **31**
страниц, где судить нечего                             **2 541**
**ВИЛКА**                                             **15 … 46**
=====================================================  =======

**ПОЧИНКА ADR-1274 БЫЛА НЕПОЛНОЙ, и это ИЗМЕРЕНО дифференциально на настоящей
истории.** Байты карточки у родителя ``4305a997e7``: живых 0 · ЗАГЛУШЕК **5**
(``G1068``, ``G1069``, ``G1227``, ``G1228``, ``G1229`` — ровно те пять, что
назвал #1445). Байты у самой починки ``13e3801453``: живых 1 · заглушек **0**.
То есть ось ЗАКАЗА закрыта. А в ТОЙ ЖЕ тетради соседний словарь
``### Контрольный прогон цикла #N (вписано ПОСЛЕ доставки)`` несёт ЧЕТЫРЕ
заглушки (циклы ``#1381``, ``#1237``, ``#1233``, ``#1232``): #1445 мерил ОДНУ
форму, а не КЛАСС, и форма ``— В АРХИВЕ`` у соседей рядом ЕСТЬ, то есть эти
четыре не забыты автором правила, а пропущены меркой.

**ПОЧИНКА ADR-1274 БЫЛА НЕПОЛНОЙ, и это ИЗМЕРЕНО:** в ТОЙ ЖЕ тетради живая
форма ``### Контрольный прогон цикла #N (вписано ПОСЛЕ доставки)`` несёт ЧЕТЫРЕ
заглушки (``#1381``, ``#1237``, ``#1233``, ``#1232``). #1445 вернул форму
``— В АРХИВЕ`` заголовкам ЗАКАЗОВ и не тронул соседний словарь — ровно потому,
что мерил ОДНУ форму, а не класс.

ТРИ РОДА ОТВЕТА, И ТРЕТИЙ НЕ СХЛОПЫВАЕТСЯ ВО ВТОРОЙ (инв. #17):

* ``live`` — тело содержанием своим живость подтверждает;
* ``stub`` — заглушка в живой форме: НАХОДКА;
* ``nothing_to_judge`` — у страницы нет НИ ОДНОГО заголовка читаемой формы;
  это «судить нечего», а не «судили, чисто», и склеить их значило бы выдать
  молчание за чистоту;
* ``unmeasured`` с НАЗВАННОЙ причиной — файл не прочитан · байты не
  декодируются · у объявленной формы не назван читатель.

ПОЧЕМУ ТЕЛО СУДИТСЯ «ОДНИМ АБЗАЦЕМ, КОТОРЫЙ ГОВОРИТ О СНЯТИИ», А НЕ
ВХОЖДЕНИЕМ СЛОВА. Мерка «в теле встречается „снято“» краснеет на ПРОЗЕ О
КЛАССЕ — и это ИЗМЕРЕНО, а не предположено: под ней ЖИВОЙ заказ ``G1231``,
чьё тело рассказывает про пять снятых заглушек, читается как заглушка сам, и
находка превращается в свою противоположность (тот же дефект, который ADR-1239
назвал у формы «заглушка ВНУТРИ прозы» и отбросил НАМЕРЕННО). Заглушка есть
УКАЗАТЕЛЬ: её тело состоит РОВНО из заявления о снятии и адреса. Поэтому
предмет — ``абзацев ровно один И он заявляет о снятии``, а «первый абзац
заявляет, но абзацев больше» — СЛАБАЯ ось, то есть ВЕРХНЯЯ граница вилки, и
она печатается отдельно.

ГРАНИЦА ТЕЛА ПЕРЕМЕРЕНА НА СВОЁМ ПРЕДМЕТЕ (урок ADR-1220 п. 8: правило,
взятое у соседа дословно, приносит и его дефект). Правило «следующая строка с
РЕШЁТКАМИ И ПРОБЕЛОМ» сохранено — хроника тетради пишет ``#1384`` с начала
строки, и такая строка заголовком не является. Но у ЭТОГО предмета нашлась
вторая дверь, которой у соседа не было: **строка-заголовок ВНУТРИ блока кода**.
Замер по умолчанию: из 33 142 строк формы ``^#{1,6} `` внутри ```````-блоков
лежат **606** в 85 файлах. Такая строка обрывает тело настоящего раздела: тело
теряет хвост, и заявление о снятии, стоявшее за примером, в мерку не попадает
вовсе. Поэтому блоки кода вычёркиваются ДО разбора.

**Цена этого правила на СЕГОДНЯШНЕМ охвате — НОЛЬ, и это ЗАМЕР, а не
умолчание:** прогон с ``--keep-fenced`` даёт те же 1 196 / 15 / 31 — ни одна из
606 фенсованных строк не держит ЧИТАЕМУЮ форму. Правило оставлено потому, что
оно единственное отличает заголовок от ПРИМЕРА заголовка, и первый же пример
живой формы в документации сделал бы его несущим; обратная половина — не замер
на живом дереве (он нулевой), а сцена батареи с таким примером.

Прибор только ЧИТАЕТ: карточек не двигает (инв. #14), ни ``data/``, ни
risk-логики, ни доставки. Только stdlib.

Коды возврата: ``0`` — предмета нет · ``1`` — находки названы (вместе с
неизмеренным — тогда названа НИЖНЯЯ граница) · ``2`` — НЕ ИЗМЕРЕНО и больше
ничего.
"""
from __future__ import annotations

import argparse
import glob as _glob
import json
import os
import re
import sys

#: Охват ОБЪЯВЛЕН входом (`--surface`), а не зашит константой предмета: иначе
#: вопрос «а в другой тетради?» нельзя было бы задать, не правя прибор, — ровно
#: дефект, названный ADR-1219 у охвата прибора ADR-1217. Умолчание —
#: ПЕЧАТАЕТСЯ.
DEFAULT_SURFACE = (
    "nimbalyst-local/tracker/*.md",
    "docs/journal/*.md",
    "docs/decisions/*.md",
    "docs/*.md",
    ".claude/rules/*.md",
)

#: Форма ЖИВОГО заголовка объявляется ВМЕСТЕ СО СВОИМ ЧИТАТЕЛЕМ. Форма без
#: читателя предметом не является: расхождение «заголовок ↔ тело» вредит ровно
#: там, где по форме заголовка кто-то ВЫБИРАЕТ. Читатели измерены зовом
#: `grep -rn --include='*.py' -E "r['\"]\^#" scripts spa_core` (цикл #1446).
FORMS: "dict[str, dict]" = {
    "live_order": {
        "re": r"^### Заказ G\d+ \(следующему циклу\)[ \t]*$",
        "reader": "scripts/order_heading_collision_census.py::LIVE_ORDER_RE "
                  "(ADR-1220) + `grep -rn \"^### Заказ G…\"` порядка G1059 п. 6",
        "what": "живой заказ владельца",
    },
    "any_order": {
        "re": r"^### Заказ G\d+\b",
        "reader": "scripts/order_successor_reference_census.py::ANY_ORDER_RE "
                  "(ADR-1243)",
        "what": "любой заказ (надмножество live_order)",
    },
    "post_record": {
        "re": r"^### (?:Контрольный прогон|ПОСТ-ЗАПИСЬ)\b",
        "reader": "push_to_github.CARD_SECTION_RE (страж потери разделов, "
                  "ADR-729/1066)",
        "what": "пост-запись цикла в тетради",
    },
    "what_you_need": {
        "re": r"^## Что от тебя нужно",
        "reader": "scripts/repair_phantom_intake_cards.py · "
                  "scripts/cartographer/work.py",
        "what": "раздел карточки «что от тебя нужно»",
    },
    "next_step": {
        "re": r"^## Следующий шаг",
        "reader": "spa_core/studio_os/build_loop.py · company_truth.py · "
                  "mission_control.py",
        "what": "раздел «следующий шаг»",
    },
}

#: Заголовок, САМ объявивший снятие, предметом не является: противоречия нет.
#: Словарь общий у заголовка и у тела намеренно — класс и есть «форма говорит
#: одно, тело другое», поэтому обе стороны спрашиваются ОДНИМИ словами.
HEAD_RETIRED_RE = re.compile(
    r"(?:В\s+АРХИВЕ|—\s*СНЯТО|^###\s+АРХИВ\b|\(снято\)|SUPERSEDED|DEPRECATED)")

#: Заявление тела О СЕБЕ. Вокабуляр узкий НАМЕРЕННО: широкий ловит прозу о
#: классе (см. докстринг), а «не измерено» никогда не выдаётся за «чисто» —
#: недобор словаря показывает СЛАБАЯ ось, то есть верхняя граница вилки.
#:
#: Словарь объявлен ОДНОЙ строкой, и обе мерки собраны из неё: разойдись они —
#: «сильная» и «слабая» оси спрашивали бы РАЗНОЕ, и вилка перестала бы быть
#: вилкой ОДНОГО предмета.
REMOVED_WORDS = (r"[Тт]ело\s+(?:снято|перенесено)"
                 r"|[Тт]екст\s+снят"
                 r"|[Сс]одержимое\s+перенесено"
                 r"|[Сс]нято\s+циклом"
                 r"|[Пп]еренесено\s+(?:в\s+архив|циклом)")

BODY_REMOVED_RE = re.compile(r"(?:" + REMOVED_WORDS + r")")

#: То же заявление, но В НАЧАЛЕ тела: заглушка ОТКРЫВАЕТСЯ им, живой раздел —
#: содержанием. Разрешены только знаки разметки (`>` цитата, `**` жирность,
#: обратная кавычка) и пробелы — ни одного СЛОВА.
#:
#: Почему не «первый абзац» и не «абзац ровно один» — ИЗМЕРЕНО, а не выбрано:
#: тела приказов пишутся сплошняком БЕЗ пустых строк, поэтому «абзац ровно
#: один» у ЖИВОГО заказа истинно, и под той меркой живые ``G1228``/``G1229``/
#: ``G1230`` архива читались как заглушки (замер #1446: предмет 18 против 15,
#: три ЛОЖНЫХ — ровно та подмена находки на её противоположность, которой
#: ADR-1239 опасался у «заглушки ВНУТРИ прозы»).
OPEN_REMOVED_RE = re.compile(r"^[\s>*_`]{0,10}(?:" + REMOVED_WORDS + r")")

#: Граница тела: следующая строка, начинающаяся с РЕШЁТОК И ПРОБЕЛА.
HEADING_RE = re.compile(r"^(#{1,6})[ \t]([^\n]*)$", re.MULTILINE)

#: Открытие/закрытие блока кода. Строка формы заголовка внутри такого блока
#: заголовком НЕ ЯВЛЯЕТСЯ — замер #1446: 606 таких строк в 85 файлах охвата.
FENCE_RE = re.compile(r"^(?:```|~~~)[^\n]*$", re.MULTILINE)

LIVE, STUB, WEAK, NOTHING, UNMEASURED = (
    "live", "stub", "weak", "nothing_to_judge", "unmeasured")


def fenced_spans(text: str) -> "list[tuple[int, int]]":
    """Полуинтервалы байт… точнее символов, занятых блоками кода.

    Незакрытый блок тянется до конца файла — это НЕ «блока нет»: иначе хвост
    такого файла разбирался бы как размеченный текст.
    """
    spans = []
    open_at = None
    for m in FENCE_RE.finditer(text):
        if open_at is None:
            open_at = m.end()
        else:
            spans.append((open_at, m.start()))
            open_at = None
    if open_at is not None:
        spans.append((open_at, len(text)))
    return spans


def _inside(pos: int, spans: "list[tuple[int, int]]") -> bool:
    return any(a <= pos < b for a, b in spans)


def heading_sections(text: str, *, skip_fenced: bool = True) -> list:
    """``[(уровень, заголовок, тело, номер_строки)]`` в порядке появления.

    ЕДИНСТВЕННАЯ дверь разбора. Кратность значима и не схлопывается: предмет —
    КОНКРЕТНЫЙ раздел, а не множество его имён.

    ``skip_fenced=False`` оставлен ВХОДОМ ради положительного контроля: без
    него «блоки кода вычёркиваются» было бы утверждением без замера.
    """
    spans = fenced_spans(text) if skip_fenced else []
    heads = [m for m in HEADING_RE.finditer(text) if not _inside(m.start(), spans)]
    out = []
    for i, m in enumerate(heads):
        start = m.end()
        stop = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.append((len(m.group(1)), m.group(0), text[start:stop],
                    text.count("\n", 0, m.start()) + 1))
    return out


def paragraphs(body: str) -> "list[str]":
    """Абзацы тела — блоки подряд идущих НЕПУСТЫХ строк."""
    out: "list[str]" = []
    cur: "list[str]" = []
    for line in body.splitlines():
        if line.strip():
            cur.append(line)
        elif cur:
            out.append("\n".join(cur))
            cur = []
    if cur:
        out.append("\n".join(cur))
    return out


def body_verdict(body: str) -> str:
    """Что тело говорит О СЕБЕ. Три ответа, и слабый НЕ схлопнут в сильный.

    * ``STUB`` — тело ОТКРЫВАЕТСЯ заявлением о снятии: оно есть указатель;
    * ``WEAK`` — заявление в теле ЕСТЬ, но не в его начале: словарь мог не
      добрать форму, и это ВЕРХНЯЯ граница вилки, а не находка;
    * ``LIVE`` — тело содержанием своим живость подтверждает.

    Пустое тело — ``LIVE``: «под заголовком ничего» есть ДРУГОЙ дефект (потеря
    раздела, ADR-729), и назвать его заглушкой значило бы ответить на чужой
    вопрос своим именем.
    """
    stripped = body.strip()
    if not stripped:
        return LIVE
    if OPEN_REMOVED_RE.match(stripped):
        return STUB
    return WEAK if BODY_REMOVED_RE.search(stripped) else LIVE


def form_patterns(names: "list[str] | None") -> "tuple[dict, list[str]]":
    """Формы к замеру. Форма без НАЗВАННОГО читателя — ``unmeasured``."""
    chosen = list(names) if names else list(FORMS)
    use, unmeasured = {}, []
    for name in chosen:
        spec = FORMS.get(name)
        if spec is None:
            unmeasured.append(f"форма {name!r} не объявлена в FORMS — "
                              f"мерить нечем")
            continue
        if not (spec.get("reader") or "").strip():
            unmeasured.append(f"у формы {name!r} не назван ЧИТАТЕЛЬ — "
                              f"предмет НЕ ИЗМЕРЕН: форма без читателя есть "
                              f"другой вопрос, а не чистота")
            continue
        use[name] = dict(spec, compiled=re.compile(spec["re"]))
    return use, unmeasured


def scan_text(text: str, forms: dict, *, skip_fenced: bool = True) -> dict:
    """Разбор ОДНОЙ страницы. Возврат — счётчики и перечень находок."""
    res = {"live": 0, "stub": [], "weak": [], "seen": 0}
    for _level, head, body, line_no in heading_sections(
            text, skip_fenced=skip_fenced):
        hit = [n for n, s in forms.items() if s["compiled"].match(head)]
        if not hit:
            continue
        res["seen"] += 1
        if HEAD_RETIRED_RE.search(head):
            continue
        verdict = body_verdict(body)
        row = {"line": line_no, "heading": head.strip(), "forms": sorted(hit)}
        if verdict == STUB:
            res["stub"].append(row)
        elif verdict == WEAK:
            row["paragraphs"] = len(paragraphs(body))
            res["weak"].append(row)
        else:
            res["live"] += 1
    return res


def census(root: str, patterns: "list[str]", forms: dict, *,
           skip_fenced: bool = True) -> dict:
    """Замер по охвату. Исходы РАЗЛИЧИМЫ (инв. #17)."""
    out = {
        "root": os.path.abspath(root),
        "surface": list(patterns),
        "forms": {n: {"re": s["re"], "reader": s["reader"], "what": s["what"]}
                  for n, s in forms.items()},
        "files": 0, "live": 0, "subject": [], "weak": [],
        "nothing_to_judge": 0, "unmeasured": [],
    }
    paths: "list[str]" = []
    for pat in patterns:
        found = sorted(_glob.glob(os.path.join(out["root"], pat)))
        if not found:
            out["unmeasured"].append(
                f"охват {pat!r} не дал НИ ОДНОГО файла в {out['root']} — "
                f"это НЕ «предмета нет», а НЕ ИЗМЕРЕНО по этому охвату")
        paths += found
    for path in sorted(set(paths)):
        if not os.path.isfile(path):
            continue
        out["files"] += 1
        rel = os.path.relpath(path, out["root"])
        try:
            raw = open(path, "rb").read()
        except OSError as exc:
            out["unmeasured"].append(f"{rel}: файл не прочитан ({exc}) — "
                                     f"НЕ ИЗМЕРЕНО")
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            out["unmeasured"].append(f"{rel}: байты не декодируются "
                                     f"({exc.reason}) — НЕ ИЗМЕРЕНО")
            continue
        res = scan_text(text, forms, skip_fenced=skip_fenced)
        if res["seen"] == 0:
            out["nothing_to_judge"] += 1
            continue
        out["live"] += res["live"]
        for row in res["stub"]:
            out["subject"].append(dict(row, path=rel))
        for row in res["weak"]:
            out["weak"].append(dict(row, path=rel))
    return out


def verdict(report: dict) -> "tuple[int, str]":
    """Код возврата и одна строка о нём. Находки и НЕ ИЗМЕРЕНО не сливаются."""
    n = len(report["subject"])
    if n and report["unmeasured"]:
        return 1, (f"находок {n} — и это НИЖНЯЯ граница: НЕ ИЗМЕРЕНО "
                   f"{len(report['unmeasured'])}")
    if n:
        return 1, f"находок {n}"
    if report["unmeasured"]:
        return 2, (f"НЕ ИЗМЕРЕНО {len(report['unmeasured'])} и больше ничего — "
                   f"нулём это не считается")
    return 0, "предмета нет"


def render(report: dict) -> str:
    lines = [
        f"Заглушки, сохранившие ЖИВУЮ форму заголовка "
        f"(дерево {report['root']}):",
        f"  охват (ВЫБОР НАПЕЧАТАН): {', '.join(report['surface'])} — "
        f"страниц {report['files']}",
    ]
    for name, spec in report["forms"].items():
        lines.append(f"  форма {name}: {spec['what']} · ЧИТАТЕЛЬ — "
                     f"{spec['reader']}")
    lines.append(f"  разделов в живой форме: {report['live']} живых · "
                 f"{len(report['subject'])} ЗАГЛУШЕК · "
                 f"кандидатов слабой оси {len(report['weak'])}")
    lines.append(f"  страниц, где судить нечего (ни одного заголовка "
                 f"читаемой формы): {report['nothing_to_judge']}")
    for row in report["subject"]:
        lines.append(f"  🚨 ЗАГЛУШКА В ЖИВОЙ ФОРМЕ  {row['path']}:{row['line']} "
                     f"[{', '.join(row['forms'])}] — {row['heading'][:100]}")
    for row in report["weak"][:10]:
        lines.append(f"  ◻️ кандидат слабой оси  {row['path']}:{row['line']} "
                     f"(абзацев {row['paragraphs']}) — {row['heading'][:80]}")
    if len(report["weak"]) > 10:
        lines.append(f"  … и ещё {len(report['weak']) - 10} кандидат(ов) "
                     f"слабой оси (`--json`, ключ `weak`)")
    for cause in report["unmeasured"][:10]:
        lines.append(f"  ❌ НЕ ИЗМЕРЕНО: {cause}")
    lo = len(report["subject"])
    hi = lo + len(report["weak"])
    lines.append(f"  ВИЛКА населения: {lo} … {hi} — слабая ось есть ВЕРХНЯЯ "
                 f"граница, а не находка")
    code, why = verdict(report)
    lines.append(f"  вердикт: {why} (код {code})")
    return "\n".join(lines)


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(
        description="Население класса «заглушка, сохранившая живую форму "
                    "заголовка»: спрашивается ТЕЛО, а не заголовок.")
    ap.add_argument("--repo-root", default=os.getcwd(),
                    help="дерево замера (умолчание — текущий каталог; ВЫБОР "
                         "ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface", action="append", default=None,
                    help="glob охвата относительно дерева; можно несколько. "
                         "Умолчание печатается")
    ap.add_argument("--form", action="append", default=None,
                    help=f"форма из объявленных: {', '.join(FORMS)}")
    ap.add_argument("--keep-fenced", action="store_true",
                    help="НЕ вычёркивать блоки кода (положительный контроль: "
                         "показать цену правила)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    forms, form_unmeasured = form_patterns(args.form)
    patterns = list(args.surface) if args.surface else list(DEFAULT_SURFACE)
    if not forms:
        report = {"root": os.path.abspath(args.repo_root),
                  "surface": patterns, "forms": {}, "files": 0, "live": 0,
                  "subject": [], "weak": [], "nothing_to_judge": 0,
                  "unmeasured": form_unmeasured or
                  ["ни одной формы к замеру — предмет НЕ ИЗМЕРЕН"]}
    else:
        report = census(args.repo_root, patterns, forms,
                        skip_fenced=not args.keep_fenced)
        report["unmeasured"] = form_unmeasured + report["unmeasured"]
    report["skip_fenced"] = not args.keep_fenced
    code, _why = verdict(report)
    report["exit_code"] = code
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return code


if __name__ == "__main__":
    sys.exit(main())
