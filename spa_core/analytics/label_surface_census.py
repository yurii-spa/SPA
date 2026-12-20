#!/usr/bin/env python3
"""Население класса «ярлык артефакта спорит с тем, что артефакт ДЕЛАЕТ» ЗА ПРЕДЕЛАМИ
канонической двери (ADR-1197, приказ CIO §50, заказ G1153 п. 5).

Живёт рядом с :mod:`spa_core.analytics.label_behaviour_census` НАМЕРЕННО: это один и
тот же класс на РАЗНЫХ поверхностях, и держать их в разных пакетах значило бы
пригласить вторую копию словарей.

ADR-1196 закрыл класс на ОДНОЙ поверхности — ``data/*.json`` на глубине двери оси C
(`spa_core.analytics.release_stage_census.declaration_fields`). Сам заказ назвал
остаток НЕ ИЗМЕРЕННЫМ дословно: «артефакты вне ``data/``, не-JSON и вложенные глубже
НЕ спрашивались ни разу, и нулём это не считается».

Этот прибор спрашивает ровно тот остаток, и спрашивает его ПО ОСЯМ СЛЕПОТЫ, а не
одним числом: ось называет, ЧЕМ именно дверь слепа, и потому находка указывает на
починку, а не на объём.

Четыре оси слепоты канонической двери, и каждая ИЗМЕРЕНА порознь:

===========================  ==========================================================
ось                          чем слепа дверь
===========================  ==========================================================
``nested``                   ``d.glob("*.json")`` НЕ рекурсивен: подкаталоги ``data/``
                             дверь не перечисляет вовсе
``not_json``                 расширение ``*.json`` жёсткое: ``*.jsonl`` (append-only
                             журналы) дверь не читает
``below_axis_c``             ``_walk`` обрывается на ``SCAN_DEPTH``: поле режима глубже
                             двери невидимо при любом расширении
``inside_list``              ``_walk`` спускается ТОЛЬКО в ``dict``: поле режима внутри
                             списка невидимо на ЛЮБОЙ глубине
===========================  ==========================================================

**Двери НЕ копируются, а ВВОЗЯТСЯ.** Словарь ключей объявления
(`DECLARATION_KEY_RE`), предел размера, читатель JSON, разбор ярлыка
(`classify_label`), поверхность money-path (`scan_money_path`), чтение поведения
(`behaviour_of`) и признак записки (`note_claims_not_deciding`) берутся у тех, кто их
объявил. Вторая копия разошлась бы молча — и тогда перепись отвечала бы о классе,
которого канон не знает (класс трёх ``ADAPTER_REGISTRY``, `.claude/rules/adapters.md`).
Новое здесь РОВНО ОДНО: **перечисление поверхности и обход значения**, потому что
именно они и есть слепота.

**Ответ есть ВИЛКА** (инв. #17): артефакт, о котором ось поведения сказать не может,
держит верхнюю границу открытой, а одно число выдало бы неизвестное за ноль.

**Тождество артефакта.** `behaviour_of` спрашивает money-path по BASENAME. У вложенного
артефакта basename может совпасть с артефактом верхнего уровня — тогда «кто его читает»
НЕ ИЗМЕРЕНО с названной причиной, а не присвоено соседу: приписать вложенному файлу
читателей одноимённого верхнего значило бы выдумать поведение.

ADVISORY: прибор только ЧИТАЕТ. Ни ярлыка, ни ``data/``, ни RiskPolicy, ни стоп-крана,
ни карточек он не трогает; переподписать запись money-path — предмет №1 границы
ADR-285.

Коды возврата: **0** — членов нет · **1** — члены НАЗВАНЫ · **2** — НЕ ИЗМЕРЕНО с
причиной.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from spa_core.analytics import label_behaviour_census as lbc
from spa_core.analytics import release_stage_census as rsc

UNMEASURED = "unmeasured"

#: Корень дерева кода по умолчанию. ПЕЧАТАЕТСЯ, когда достался умолчанием.
REPO_ROOT = lbc.REPO_ROOT

#: Оси слепоты, которые есть свойство ФАЙЛА: дверь не перечисляет его ВОВСЕ, и
#: спрашивать о глубине его поля бессмысленно. Их проставляет `enumerate_surface`
#: под именем ``file_axis`` — ЛИТЕРАЛОМ, и причина литерала измерена (см. комментарий
#: у места присваивания). Совпадение двух написаний держит не вера, а ПОВЕДЕНЧЕСКИЙ
#: контроль: сцена гоняет настоящий `enumerate_surface` и сверяет его вердикт с этими
#: именами, поэтому расхождение краснеет, а не расходится молча.
AXIS_NESTED = "nested"
AXIS_NOT_JSON = "not_json"

#: Оси слепоты канонической двери. Порядок — порядок печати, не важности.
AXES: Tuple[str, ...] = (AXIS_NESTED, AXIS_NOT_JSON, "below_axis_c", "inside_list")

#: Чей это вердикт. Разделение НЕСУЩЕЕ: ось файла и ось поля отвечают на РАЗНЫЕ
#: вопросы («дверь не видит файл» против «дверь не видит поле внутри файла»), а в
#: отчёте до ADR-1317 они ехали под ОДНИМ именем ``axis`` — читатель не мог спросить,
#: какого рода вердикт перед ним, и узнавал его, ЗНАЯ наизусть, какие из четырёх имён
#: файловые. Это ровно жёсткий индекс ADR-1308, только по словарю имён.
FILE_AXES: Tuple[str, ...] = (AXIS_NESTED, AXIS_NOT_JSON)
FIELD_AXES: Tuple[str, ...] = tuple(a for a in AXES if a not in FILE_AXES)

#: Расширения, которые дверь оси C не читает, а артефактами они являются.
NOT_JSON_SUFFIXES: Tuple[str, ...] = (".jsonl",)

#: Предел обхода значения. Больше двери оси C (``SCAN_DEPTH`` = 2) НАМЕРЕННО: предмет
#: оси ``below_axis_c`` живёт ровно между ними. Свой предел тоже назван и ПЕЧАТАЕТСЯ —
#: «обошли до конца» и «обход упёрся в потолок» обязаны быть различимы.
WALK_DEPTH = 12

#: Сколько строк журнала ``*.jsonl`` читать. Журналы бывают на сотни тысяч строк, и
#: «прочитали хвост» обязано быть СКАЗАНО, а не подразумеваться.
JSONL_MAX_LINES = 5000

#: Известная дверь класса, ВИДИМОСТЬ которой на этой поверхности обязана быть названа.
#: Она лежит в ``data/`` верхнего уровня, то есть по построению ВНЕ предмета этого
#: прибора — и ответ «не член, потому что не на моей поверхности» обязан быть
#: НАПЕЧАТАН, а не получиться молчанием (урок ADR-1196 п. 7: порог «дверь внутри
#: предмета» краснеет на ВЕРНОМ состоянии, судить надо ВИДИМОСТЬ).
CANON_DOOR_ARTIFACT = "allocation_rationale.json"


class Refused(Exception):
    """Прибор не смог измерить и говорит об этом вслух (код 2)."""


# ══════════════════════════ перечисление поверхности ═════════════════════════


def canonical_surface(data_dir: str) -> Dict[str, Any]:
    """Что ВИДИТ каноническая дверь. Нужна, чтобы предмет был РАЗНОСТЬЮ, а не копией.

    Зовётся сама дверь, а не её повторение: разойдись перечисление — предмет этого
    прибора пересёкся бы с предметом ADR-1196, и один класс считался бы дважды.
    """
    scan = rsc.declaration_fields(data_dir)
    if scan["kind"] == UNMEASURED:
        return {"kind": UNMEASURED, "reason": scan["reason"], "files": set(),
                "fields": set()}
    files = {f["file"] for f in scan["fields"]}
    seen = {(f["file"], f["key"]) for f in scan["fields"]}
    return {"kind": "measured", "files": files, "fields": seen,
            "scanned": scan["files"]}


def enumerate_surface(data_dir: str) -> Dict[str, Any]:
    """Артефакты, которых каноническая дверь НЕ перечисляет. Три исхода различимы."""
    d = Path(data_dir)
    if not d.is_dir():
        return {"kind": UNMEASURED, "reason": f"каталога {data_dir} нет",
                "artifacts": [], "unread": [], "too_big": []}
    artifacts: List[Dict[str, Any]] = []
    unread: List[Dict[str, str]] = []
    too_big: List[str] = []
    for path in sorted(d.rglob("*")):
        if not path.is_file():
            continue
        rel = str(path.relative_to(d))
        nested = os.sep in rel
        suffix = path.suffix.lower()
        if suffix == ".json":
            # Литерал здесь НАМЕРЕННЫЙ, и причина измерена (ADR-1317): перепись класса
            # «вердикт оси без читателя» разрешает род значения на ОДИН хоп и имени
            # константы не раскрывает — подставь сюда `AXIS_NESTED`, и род вердикта
            # станет «НЕ РАЗОБРАНО», то есть ключ уйдёт из предмета в неизмеримое,
            # а это тише красного теста. Расхождение литерала с объявленным словарём
            # держит ПОВЕДЕНЧЕСКИЙ контроль `test_the_file_axis_vocabulary_is_the_one
            # _enumerate_surface_assigns`, а не вера в то, что копии совпадают.
            axis_of_file = "nested" if nested else None
        elif suffix in NOT_JSON_SUFFIXES:
            axis_of_file = "not_json"
        else:
            continue
        if axis_of_file is None and not nested:
            # Файл верхнего уровня с расширением .json — РОВНО то, что дверь видит.
            # Он остаётся в поверхности: оси below_axis_c и inside_list живут и там.
            axis_of_file = None
        try:
            if path.stat().st_size > rsc.SCAN_MAX_BYTES:
                too_big.append(rel)
                continue
        except OSError as exc:
            unread.append({"artifact": rel, "reason": f"{type(exc).__name__}: {exc}"})
            continue
        artifacts.append({"rel": rel, "basename": path.name, "nested": nested,
                          "suffix": suffix, "file_axis": axis_of_file,
                          "path": str(path)})
    if not artifacts:
        return {"kind": UNMEASURED,
                "reason": f"в {data_dir} нет ни одного артефакта объявленных форм",
                "artifacts": [], "unread": unread, "too_big": too_big}
    return {"kind": "measured", "artifacts": artifacts, "unread": unread,
            "too_big": too_big}


# ══════════════════════════ обход значения ═══════════════════════════════════


def walk_fields(node: Any, prefix: str = "", depth: int = 0,
                in_list: bool = False) -> Tuple[List[Dict[str, Any]], bool]:
    """Поля объявления режима ВМЕСТЕ с осью, по которой они невидимы оси C.

    Возвращает ``(поля, обход_упёрся_в_потолок)``. Второе значение несущее: «полей
    глубже нет» и «глубже не смотрели» — РАЗНЫЕ ответы (инв. #17).

    Словарь ключей ВВОЗИТСЯ (`rsc.DECLARATION_KEY_RE`): свой регексп был бы вторым
    местом для словаря, и перепись называла бы полем то, чего канон полем не считает.
    """
    out: List[Dict[str, Any]] = []
    truncated = False
    if depth > WALK_DEPTH:
        return out, True
    if isinstance(node, dict):
        for key, val in node.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            if (isinstance(val, (str, int)) and not isinstance(val, bool)
                    and rsc.DECLARATION_KEY_RE.search(str(key))):
                out.append({"key": path, "value": val, "depth": depth,
                            "in_list": in_list})
            elif isinstance(val, (dict, list)):
                sub, cut = walk_fields(val, path, depth + 1, in_list)
                out.extend(sub)
                truncated = truncated or cut
    elif isinstance(node, list):
        for val in node:
            if isinstance(val, (dict, list)):
                sub, cut = walk_fields(val, f"{prefix}[]", depth + 1, True)
                out.extend(sub)
                truncated = truncated or cut
    return out, truncated


def field_axis(field: Dict[str, Any], file_axis: Optional[str]) -> str:
    """По какой ОСИ это поле невидимо канонической двери.

    Порядок проверки — от свойства ФАЙЛА к свойству ЗНАЧЕНИЯ: файл, которого дверь не
    перечисляет, невидим целиком, и спрашивать о глубине его поля бессмысленно.
    """
    if file_axis is not None:
        return file_axis
    if field["in_list"]:
        return "inside_list"
    if field["depth"] > rsc.SCAN_DEPTH:
        return "below_axis_c"
    return "visible_to_the_canonical_door"


def read_artifact(art: Dict[str, Any]) -> Tuple[Any, Optional[str], Dict[str, Any]]:
    """Значение артефакта. У ``*.jsonl`` значением является СПИСОК строк.

    Журнал — не один документ, а последовательность; склеить его в один словарь
    значило бы выдумать структуру, которой в файле нет.
    """
    meta: Dict[str, Any] = {"lines": None, "lines_truncated": False}
    path = Path(art["path"])
    if art["suffix"] == ".json":
        doc, why = rsc._read_json(path)
        return doc, why, meta
    rows: List[Any] = []
    bad = 0
    try:
        with path.open(encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                if i >= JSONL_MAX_LINES:
                    meta["lines_truncated"] = True
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except (ValueError, TypeError):
                    bad += 1
    except OSError as exc:
        return None, f"{type(exc).__name__}: {exc}", meta
    meta["lines"] = len(rows)
    meta["lines_unparsed"] = bad
    if not rows:
        return None, (f"ни одной разобранной строки (нечитаемых {bad})"
                      if bad else "журнал пуст"), meta
    return rows, None, meta


# ══════════════════════════ тождество и поведение ════════════════════════════


def identity_of(art: Dict[str, Any], canon_files: Iterable[str],
                basenames: Dict[str, List[str]]) -> Dict[str, Any]:
    """Можно ли приписать ЭТОМУ артефакту найденное поведение, не выдумав его.

    `behaviour_of` ВВЕЗЕНА как есть и спрашивает money-path по basename. Это верно
    для артефакта верхнего уровня (его basename и есть его имя) и НЕ верно для
    вложенного, чей basename носит ещё кто-то: читателей одного приписать другому
    нельзя, и это НЕ ИЗМЕРЕНО с названной причиной.
    """
    base = art["basename"]
    holders = basenames.get(base, [])
    if len(holders) > 1:
        return {"kind": UNMEASURED,
                "reason": ("тождество неоднозначно: basename носят "
                           f"{len(holders)} артефакта ({', '.join(sorted(holders)[:4])}"
                           f"{' …' if len(holders) > 4 else ''}) — читателей одного "
                           "приписать другому нельзя")}
    if art["nested"] and base in set(canon_files):
        return {"kind": UNMEASURED,
                "reason": ("тождество неоднозначно: тот же basename несёт артефакт "
                           "ВЕРХНЕГО уровня, уже учтённый осью C")}
    return {"kind": "measured", "reason": "basename принадлежит одному артефакту"}


def attributed_behaviour(art: Dict[str, Any], money: Dict[str, Any],
                         canon_files: Iterable[str],
                         basenames: Dict[str, List[str]]) -> Dict[str, Any]:
    """Поведение артефакта с проверкой ТОЖДЕСТВА — и в ПРАВИЛЬНОМ порядке звеньев.

    Порядок несущий, и он стóил цикла #1353 отдельного урока (ADR-1195): «нечем
    измерить» обязано стоять ПОСЛЕ того, что измерить ЕСТЬ чем. Спроси тождество
    первым — и артефакт с НЕОДНОЗНАЧНЫМ basename уходил бы в `unmeasured` даже
    тогда, когда money-path не называет это имя ВОВСЕ. А «имени на money-path нет»
    есть ответ сразу обо ВСЕХ носителях basename: `_mentions` — функция от одного
    basename, и ни один носитель при пустом ответе прочитан быть не может.
    Неоднозначность мешает ровно одному вопросу — «КОТОРЫЙ из носителей читают», —
    и задаётся она только тогда, когда читают хоть кого-то.
    """
    behaviour = lbc.behaviour_of(art["basename"], money)
    if behaviour["kind"] != "verdict_reaches_a_decision":
        # `not_named` и `declared_only` — ответы О BASENAME, и они верны сразу обо
        # ВСЕХ его носителях: `_mentions` есть функция одного basename, дверь ЧТЕНИЯ
        # ищется по нему же, и «двери чтения при этом имени нет вовсе» не может быть
        # истинно для одного носителя и ложно для другого. Спрашивать здесь
        # тождество значило бы объявлять `unmeasured` там, где измерено.
        return behaviour
    ident = identity_of(art, canon_files, basenames)
    if ident["kind"] != UNMEASURED:
        return behaviour
    # Читают КОГО-ТО с этим basename, а носителей несколько. Улика читателя может
    # назвать носителя сама — литералом с каталогом; тогда вопрос решён замером, а
    # не догадкой. Улика без каталога тождества не несёт, и это НЕ ИЗМЕРЕНО.
    named_me, named_other, bare = [], [], []
    for r in behaviour.get("readers", []):
        lit = _literal_of(r.get("evidence", ""))
        if lit is None or "/" not in lit:
            bare.append(r)
        elif lit.endswith(art["rel"].replace(os.sep, "/")):
            named_me.append(r)
        else:
            named_other.append(r)
    if named_me:
        return dict(behaviour, kind="verdict_reaches_a_decision", readers=named_me,
                    reason=("; ".join(f"{r['module']} ← {r['door']}({r['evidence']})"
                                      for r in named_me)
                            + " — носитель назван ПУТЁМ, не одним basename"))
    if bare:
        return {"kind": UNMEASURED,
                "reason": (f"{ident['reason']}; читателей у basename "
                           f"{len(behaviour.get('readers', []))}, и улика "
                           f"{len(bare)} из них не несёт каталога"),
                "readers": [], "writers": behaviour.get("writers", [])}
    return {"kind": "not_named", "readers": [], "writers": behaviour.get("writers", []),
            "reason": ("читатели basename назвали ПУТЬ, и ни один путь не этот "
                       f"артефакт ({len(named_other)} чит.) — читают однофамильца")}


_LITERAL_RE = re.compile(r"литерал '([^']*)'")


def _literal_of(evidence: str) -> Optional[str]:
    """Литерал из улики `_mentions`. Шаблон литералом не является и даёт ``None``."""
    m = _LITERAL_RE.search(evidence or "")
    return m.group(1) if m else None


# ══════════════════════════ замер ═════════════════════════════════════════════


def run(root: str = REPO_ROOT, data_dir: Optional[str] = None,
        now: Optional[dt.datetime] = None,
        canon_door_artifact: str = CANON_DOOR_ARTIFACT) -> Dict[str, Any]:
    """Замер населения. Отказ прибора поднимает :class:`Refused`."""
    data = data_dir or str(Path(root) / "data")
    stamp = (now or dt.datetime.now(dt.timezone.utc)).isoformat()
    canon = canonical_surface(data)
    if canon["kind"] == UNMEASURED:
        raise Refused(f"каноническая дверь не ответила: {canon['reason']}")
    surface = enumerate_surface(data)
    if surface["kind"] == UNMEASURED:
        raise Refused(f"поверхность не снята: {surface['reason']}")
    money = lbc.scan_money_path(root)
    if money["unparsed"] and not money["modules"]:
        raise Refused("ни один модуль money-path не разобран — об ОСИ ПОВЕДЕНИЯ "
                      "сказать нечем, и ноль здесь был бы ложью")

    basenames: Dict[str, List[str]] = {}
    for art in surface["artifacts"]:
        basenames.setdefault(art["basename"], []).append(art["rel"])

    rows: List[Dict[str, Any]] = []
    truncated_walk: List[str] = []
    for art in surface["artifacts"]:
        doc, why, meta = read_artifact(art)
        if doc is None:
            # Ось ФАЙЛА здесь уже снята, а ось ПОЛЯ не мерилась ВОВСЕ — артефакт не
            # прочитан. Прежняя редакция печатала `art["file_axis"] or "-"`, и прочерк
            # был неотличим от «файл дверь видит, слепоты файла нет»: «не измерено»
            # выдавалось за измеренное отсутствие (инв. #17).
            rows.append({"artifact": art["rel"],
                         "axis": art["file_axis"] or UNMEASURED,
                         "label_kind": UNMEASURED,
                         "label_evidence": f"артефакт не прочитан: {why}",
                         "behaviour_kind": UNMEASURED,
                         "behaviour_reason": "ярлыка нет — спрашивать не о чем",
                         "fields": [], "meta": meta})
            continue
        fields, cut = walk_fields(doc)
        if cut:
            truncated_walk.append(art["rel"])
        blind = []
        for f in fields:
            # ЕДИНСТВЕННЫЙ гейт разности — то, что каноническая дверь СНЯЛА САМА.
            # Своего правила «а это канон увидел бы» здесь нет НАМЕРЕННО: оно было
            # бы ВТОРОЙ КОПИЕЙ канонического обхода, и разойдись она с ним — предмет
            # этого прибора пересёкся бы с предметом ADR-1196 либо потерял бы часть
            # поверхности, не сказав об этом. Поэтому ось лишь НАЗЫВАЕТ, а гейтит
            # ответ самого канона.
            if (art["rel"], f["key"]) in canon["fields"]:
                continue
            axis = field_axis(f, art["file_axis"])
            if axis == "visible_to_the_canonical_door":
                # Канон был обязан снять это поле и не снял. Это НЕ пятая ось
                # слепоты, а расхождение прибора с каноном — и оно называется
                # отдельно, а не растворяется в четырёх осях.
                axis = "canon_missed_its_own"
            blind.append(dict(f, axis=axis))
        if not blind:
            continue
        labels = []
        for f in blind:
            kind, ev = lbc.classify_label(f["value"], f["key"].split(".")[-1])
            labels.append(dict(f, label_kind=kind, label_evidence=ev))
        order = {"claims_not_deciding": 0, "unmapped_label": 1, "unmapped_key": 2,
                 "claims_deciding": 3, "scope_only": 4}
        worst = min(labels, key=lambda l: order.get(l["label_kind"], 9))
        label_kind, label_ev = worst["label_kind"], worst["label_evidence"]
        note = lbc.note_claims_not_deciding(doc) if isinstance(doc, dict) else None
        if note and label_kind != "claims_not_deciding":
            label_kind = "claims_not_deciding"
            label_ev = note + " (ПРОЗОЙ записки)"
        behaviour = attributed_behaviour(art, money, canon["files"], basenames)
        rows.append({"artifact": art["rel"], "axis": worst["axis"],
                     "label_kind": label_kind, "label_evidence": label_ev,
                     "behaviour_kind": behaviour["kind"],
                     "behaviour_reason": behaviour["reason"],
                     "readers": behaviour.get("readers", []),
                     "fields": labels, "meta": meta})

    members = [r for r in rows if r["label_kind"] == "claims_not_deciding"
               and r["behaviour_kind"] == "verdict_reaches_a_decision"]
    doubt = [r for r in rows
             if (r["label_kind"] in ("unmapped_label", "unmapped_key")
                 and r["behaviour_kind"] == "verdict_reaches_a_decision")
             or (r["label_kind"] == "claims_not_deciding"
                 and r["behaviour_kind"] == UNMEASURED)]
    # Верхняя граница обязана включать то, о чём СПРОСИТЬ НЕ УДАЛОСЬ. Артефакт,
    # который прибор не прочитал (нечитаем · больше предела канона · обход упёрся в
    # потолок), МОГ БЫ нести ярлык и читаться money-path — и объявить про него «не
    # больше нуля» значило бы выдать НЕ ИЗМЕРЕНО за ноль (инв. #17). Множество, а не
    # сумма: один артефакт попадает в несколько причин сразу.
    unasked = sorted(
        {a["artifact"] for a in surface["unread"]}
        | set(surface["too_big"]) | set(truncated_walk)
        | {r["artifact"] for r in rows if r["label_kind"] == UNMEASURED
           and not r["fields"]})
    by_axis = {a: sum(1 for r in rows if r["axis"] == a) for a in AXES}
    canon_missed = sorted(r["artifact"] for r in rows
                          if r["axis"] == "canon_missed_its_own")
    members_by_axis = {a: sorted(r["artifact"] for r in members if r["axis"] == a)
                       for a in AXES}

    door_seen = canon_door_artifact in {r["artifact"] for r in rows}
    door_verdict = ("ВИДНА на этой поверхности" if door_seen else
                    "ВНЕ этой поверхности по построению — она на верхнем уровне "
                    "`data/*.json`, то есть предмет ADR-1196, а не этого прибора")

    return {
        "generated_at": stamp, "adr": "ADR-1197", "applied": False,
        "coverage": {
            "repo_root": root, "data_dir": data,
            "canonical_door": ("spa_core.analytics.release_stage_census."
                               "declaration_fields (ось C §40, ADR-1196)"),
            "canonical_artifacts_scanned": canon.get("scanned"),
            "axes": list(AXES),
            # Какая из четырёх осей есть свойство ФАЙЛА, а какая — ПОЛЯ. Объявлено
            # здесь, чтобы читателю не приходилось знать это наизусть: имена ролей —
            # предмет производителя, и читатель, их угадывающий, есть жёсткий индекс
            # по словарю (ADR-1308/1316).
            "axes_of_file": list(FILE_AXES),
            "axes_of_field": list(FIELD_AXES),
            "walk_depth": WALK_DEPTH, "canonical_walk_depth": rsc.SCAN_DEPTH,
            "jsonl_max_lines": JSONL_MAX_LINES,
            "not_json_suffixes": list(NOT_JSON_SUFFIXES),
            "artifacts_enumerated": len(surface["artifacts"]),
            "artifacts_unread": surface["unread"],
            "artifacts_too_big": surface["too_big"],
            "walk_truncated": truncated_walk,
            "money_path_modules": len(money["modules"]),
            "money_path_unparsed": money["unparsed"],
            "money_path_dirs_absent": money["dirs_absent"],
        },
        # Записи производителя ЕДУТ ЦЕЛИКОМ, со своим вердиктом оси ФАЙЛА под его
        # СОБСТВЕННЫМ именем ``file_axis`` (ADR-1317). Перепечатывать его в строку
        # отчёта было бы ВТОРЫМ производителем ключа, и род вердикта у переписи
        # одного хопа обратился бы в «НЕ РАЗОБРАНО» — ключ ушёл бы из предмета в
        # неизмеримое, что тише красного теста. Строка отчёта несёт ось ПОЛЯ, и
        # join по ``rel`` — то, чем читатель спрашивает РОД, а не знает его наизусть.
        "surface_artifacts": surface["artifacts"],
        "known_door": {"artifact": canon_door_artifact, "verdict": door_verdict},
        "labelled_rows": len(rows), "by_axis": by_axis,
        "canon_missed_its_own": canon_missed,
        "members": members, "members_by_axis": members_by_axis,
        "doubt": doubt, "unasked": unasked,
        "subject_low": len(members),
        "subject_high": len(members) + len(doubt) + len(unasked),
        "rows": rows,
    }


# ══════════════════════════ печать и CLI ═════════════════════════════════════


def _print(doc: Dict[str, Any], root_named: bool, data_named: bool) -> None:
    cov = doc["coverage"]
    print(f"Население класса «ярлык артефакта спорит с поведением» ЗА ПРЕДЕЛАМИ "
          f"канонической двери (ADR-1197, замер {doc['generated_at']}):")
    print(f"  дверь, чью слепоту мерим: {cov['canonical_door']}")
    print(f"  дерево кода: {cov['repo_root']} "
          f"({'НАЗВАНО входом' if root_named else 'УМОЛЧАНИЕ'})")
    print(f"  артефакты:   {cov['data_dir']} "
          f"({'НАЗВАН входом' if data_named else 'УМОЛЧАНИЕ'})")
    print(f"  ОХВАТ: перечислено {cov['artifacts_enumerated']} артефакт(ов) "
          f"(канон видел {cov['canonical_artifacts_scanned']}) · "
          f"глубина обхода {cov['walk_depth']} против {cov['canonical_walk_depth']} "
          f"у канона · не-JSON формы {', '.join(cov['not_json_suffixes'])} · "
          f"money-path {cov['money_path_modules']} модул(ь/я/ей)")
    if cov["artifacts_unread"]:
        print(f"  [НЕ ИЗМЕРЕНО] нечитаемых артефактов {len(cov['artifacts_unread'])} — "
              f"это НЕ ноль: {', '.join(a['artifact'] for a in cov['artifacts_unread'][:5])}")
    if cov["artifacts_too_big"]:
        print(f"  [НЕ ИЗМЕРЕНО] больше предела канона {len(cov['artifacts_too_big'])}: "
              f"{', '.join(cov['artifacts_too_big'][:5])}")
    if cov["walk_truncated"]:
        print(f"  [НЕ ИЗМЕРЕНО] обход упёрся в свой потолок у "
              f"{len(cov['walk_truncated'])} артефакт(ов) — глубже не смотрели: "
              f"{', '.join(cov['walk_truncated'][:5])}")
    print(f"  строк с ярлыком ВНЕ канонической двери: {doc['labelled_rows']} · "
          f"по осям {doc['by_axis']}")
    print(f"  РОД вердикта оси: свойство ФАЙЛА {cov['axes_of_file']} · "
          f"свойство ПОЛЯ {cov['axes_of_field']} — у каждой строки вердикт файла "
          f"едет под своим именем `file_axis`, и «не измерено» у непрочитанного "
          f"артефакта есть отдельное значение, а не прочерк")
    missed = doc.get("canon_missed_its_own") or []
    print(f"  расхождение с каноном (поле на ЕГО поверхности, им НЕ снятое): "
          f"{len(missed)}"
          + (f" — {', '.join(missed[:5])}" if missed else " (ЗАМЕР нуля)"))
    low, high = doc["subject_low"], doc["subject_high"]
    print(f"  ПРЕДМЕТ (вилка): НЕ МЕНЬШЕ {low} и НЕ БОЛЬШЕ {high}"
          + ("" if low == high else
             f" — одно число выдало бы неизвестное за ноль (сомнений "
             f"{len(doc['doubt'])}, НЕ СПРОШЕНО {len(doc['unasked'])})"))
    for r in doc["members"]:
        print(f"  🚨 ЧЛЕН  [{r['axis']}] {r['artifact']}: {r['label_evidence']}")
        print(f"           поведение: {r['behaviour_reason']}")
    for r in doc["doubt"]:
        print(f"  ❔ СОМНЕНИЕ  [{r['axis']}] {r['artifact']}: "
              f"ярлык {r['label_kind']} · поведение {r['behaviour_kind']} — "
              f"{r['behaviour_reason']}")
    kd = doc["known_door"]
    print(f"  🔎 известная дверь ADR-1196 / {kd['artifact']}: {kd['verdict']}")
    print("  ADVISORY: прибор только ЧИТАЕТ — ни ярлыка, ни data/, ни RiskPolicy, "
          "ни стоп-крана, ни карточек он не трогает; переподписать запись "
          "money-path — предмет №1 границы ADR-285")


def parse_now(raw: Optional[str]) -> Tuple[Optional[dt.datetime], Optional[str]]:
    """Якорь времени ВХОДОМ. Неразбираемое значение — ОТКАЗ, а не стенные часы."""
    if raw is None:
        return None, None
    try:
        return dt.datetime.fromisoformat(raw), None
    except (TypeError, ValueError) as exc:
        return None, f"--now не разобран: {exc}"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", help="дерево кода (money-path). УМОЛЧАНИЕ ПЕЧАТАЕТСЯ")
    ap.add_argument("--data-dir", help="каталог артефактов. УМОЛЧАНИЕ ПЕЧАТАЕТСЯ")
    ap.add_argument("--now", help="якорь времени ISO-8601 (инъекция часов)")
    ap.add_argument("--json", action="store_true", help="машинный вид")
    args = ap.parse_args(argv)

    now, why = parse_now(args.now)
    if why:
        print(f"НЕ ИЗМЕРЕНО: {why}", file=sys.stderr)
        return 2
    try:
        doc = run(root=args.repo_root or REPO_ROOT, data_dir=args.data_dir, now=now)
    except Refused as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    else:
        _print(doc, bool(args.repo_root), bool(args.data_dir))
    return 1 if doc["members"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
