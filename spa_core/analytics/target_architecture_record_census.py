#!/usr/bin/env python3
"""Target architecture: ЗАПИСАНА ли она и УТВЕРЖДЕНА ли — ДВА разных наблюдения.

Критерий §50 приказа владельца «Portfolio CIO»
(`inbox-task-portfolio-cio-dynamic-capital-alloc`) — дословно **«Target
architecture утверждена и записана.»** До цикла #1292 мерки у него не было:
сводка `scripts/cio_dod_rollup.py` печатала «пробы нет / мерки нет», то есть
вердикт было взять неоткуда.

Дешёвая дорога спрошена ПЕРВОЙ и ответила «пусто» — это ЗАМЕР
------------------------------------------------------------------------------
Заказ класса ADR-1133 велит ПЕРЕД тем, как объявлять критерий §50 долгом
работы, спросить дерево, нет ли уже живой пробы его предмета. Спрошено
калиброванной осью ADR-1137 (`scripts/s50_measure_candidate_census.py`, замер
цикла #1292): **кандидатов 0**, и у ЭТОГО критерия ось не связала ни одного §
ТЗ — общих стемов с заголовками меньше двух. Класс ADR-1133 по нему ИСЧЕРПАН,
мерку надо ПИСАТЬ, а не находить. Нулём это не считается: связь могла быть
смысловой (ровно класс промаха §6 в калибровке самой оси).

Владелец назвал ДВА условия, и союз «и» здесь несущий
------------------------------------------------------------------------------
«утверждена **и** записана» — это конъюнкция двух РАЗНЫХ наблюдений, и они
принадлежат разным субъектам:

* **ЗАПИСАНА** — работа АГЕНТА. Носитель назван владельцем в §6 ТЗ («До
  реализации подготовить документ: PORTFOLIO_CIO_AS_IS.md»), и там же назван
  раздел — «Recommended architecture / Минимально необходимое архитектурное
  изменение.»
* **УТВЕРЖДЕНА** — акт ВЛАДЕЛЬЦА, и агент его совершить не может по
  построению (инв. #14, предмет №1 границы ADR-285). Поэтому дверь к нему —
  не документ, а ОЧЕРЕДЬ ВЛАДЕЛЬЦА.

Мерить одну половину вместо двух значило бы объявить критерий выполненным от
того, что агент написал документ сам себе. Это ровно класс ADR-1103: «ответ
ПОЛУЧЕН» ≠ «действие СОСТОЯЛОСЬ», здесь — «архитектура ЗАПИСАНА» ≠
«архитектура УТВЕРЖДЕНА».

Почему вердикт стои́т на КАРТОЧКЕ, а не на ADR
------------------------------------------------------------------------------
ADR пишет АГЕНТ. Объявить утверждение по наличию ADR значило бы спросить у
агента, утвердил ли владелец, — тот же дефект, что снимок реестра агентов в
шаге 1з (ADR-1080): производитель отвечал бы о себе. Поэтому ADR спрашивается
ВТОРЫМ вопросом — «что ОБЪЯВЛЕНО», — и в вердикт не входит НИ ОДНИМ исходом.

Трекер — ВХОД, и это не удобство
------------------------------------------------------------------------------
Живые статусы карточек пишутся в ПРОД-дерево; из worktree их нет по
построению, а git-канон `nimbalyst-local/` отстаёт. Та же причина, по которой
`--tracker-dir` обязателен у шага 1з (ADR-1103) и `--data-dir` у шагов
1д/1е. Умолчание ПЕЧАТАЕТСЯ, нечитаемый названный каталог — `unmeasured` с
причиной, а не молчаливый возврат к своему.

Чем эта мера НЕ является (замер ширины, ADR-1070)
------------------------------------------------------------------------------
* `cio_as_is_deliverable_is_whole` (мера критерия «Выполнена диагностика
  текущей системы») судит ЦЕЛОСТНОСТЬ §6: шесть разделов владельца названы
  заголовком, у каждого есть якорь `Замер:`, ни один путь не выдуман.
  «Документ цел» ШИРЕ, чем «target architecture записана и утверждена», и
  главного — акта владельца — он не спрашивает вовсе. Поэтому ось «у раздела
  есть якорь замера с существующим путём» здесь НЕ ПОВТОРЯЕТСЯ: она выводима
  из его ответа, а выводимую ось объявлять своей значило бы ложное усиление.
* `day65_state_and_share_cause_are_explained` (ADR-1145) стои́т на разделе
  «Root cause» того же носителя и на §5 ТЗ. Разделы развёл владелец своей
  рукой в §6, поэтому ширина делится его рукой, а не моей.

Чего прибор НЕ мерит, и это НАЗВАНО, а не умолчано
------------------------------------------------------------------------------
* **Верна ли сама архитектура.** «Минимально необходимое изменение» —
  суждение о деньгах и риске; прибор только ЧИТАЕТ.
* **Покрыт ли компонентный граф §46 ТЗ.** Проверено и ОТБРОШЕНО как мерка:
  носитель называет АДРЕСАТОВ изменения путями кода (`POLLED_ADAPTERS`,
  `spa_core/risk/policy.py`), а §46 называет компоненты РОЛЯМИ («Portfolio
  Optimizer», «Execution Planner»); вербальная ось по ТЕЛУ раздела тут врёт в
  сторону находки — у соседней оси тот же замер дал **7 ложных из 10**
  (`scripts/s50_measure_candidate_census.py`, «тело НЕ ось»).
* **Правдива ли карточка, которой владелец отвечает.** Прибор читает её
  СТАТУС, а не её прозу.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

#: Карточка приказа. Относительный путь — чтобы дерево оставалось ВХОДОМ.
ORDER_CARD_REL = (
    "nimbalyst-local/tracker/inbox-task-portfolio-cio-dynamic-capital-alloc.md"
)

#: Критерий §50 ДОСЛОВНО. Сверяется с карточкой: разойдись он — шкала переехала,
#: и вердикт о прежней формулировке был бы ответом не о приказе.
OWNER_CRITERION = "Target architecture утверждена и записана."

#: § ТЗ, в котором владелец назвал носитель и раздел.
OWNER_SECTION_NUMBER = 6

#: Заголовок раздела и его ПОЯСНЕНИЕ — слова ВЛАДЕЛЬЦА из §6. Литералами они
#: стоя́т здесь только как ПРИТЯЗАНИЕ: оба сверяются с телом §6 карточки, и если
#: владелец переименовал раздел, прибор отвечает `unmeasured`, а не судит о
#: разделе, которого владелец больше не просит (урок ADR-1139).
OWNER_SECTION_TITLE = "Recommended architecture"
OWNER_SECTION_GLOSS = "Минимально необходимое архитектурное изменение."

#: Статусы, в которых карточка владельца означает СОСТОЯВШИЙСЯ акт утверждения.
#: `ingested` сюда НЕ входит: он означает «ответ инжестирован агентом», то есть
#: ровно то, что ADR-1103 запретил считать действием владельца.
OWNER_TERMINAL = ("owner-done", "owner-accepted")

#: Статусы, в которых вопрос ЗАДАН и ждёт владельца.
OWNER_PENDING = ("needs-owner", "ingested", "waiting-owner")

#: Префиксы имён карточек очереди владельца. Прочие рода (`inbox-*`, `agent-*`)
#: закрывает не владелец, и считать их утверждением значило бы вернуть инв. #14.
OWNER_CARD_PREFIXES = ("own-", "owner-decision-")

_STATUS_RX = re.compile(r"^status:\s*(?P<value>[A-Za-z_-]+)\s*$", re.M)
_CREATED_RX = re.compile(r"^created:\s*(?P<value>[0-9]{4}-[0-9]{2}-[0-9]{2})", re.M)
_HEADING_RX = re.compile(r"^#{1,6}\s+(?P<text>.+?)\s*$", re.M)
#: Имя носителя внутри §6: строка-токен, кончающаяся `.md`. Выдумывать его
#: литералом здесь нельзя — носитель принадлежит владельцу (урок ADR-1139).
_DELIVERABLE_RX = re.compile(r"(?P<name>[A-Za-z0-9_]+\.md)")


class Unmeasured(RuntimeError):
    """Прибор не смог ИЗМЕРИТЬ. Отдельный исход, а не ноль и не успех (инв. #17)."""


def _default_repo_root() -> str:
    return str(Path(__file__).resolve().parents[2])


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _import_section_door():
    """Ввезти ЕДИНСТВЕННУЮ дверь разбора цепи §-ов ТЗ.

    Своей копии нет намеренно: разойдись разбор §-ов с тем, которым сводка
    §50 выносит вердикты, — прибор отвечал бы про другой §6. Дверь валидируется
    ОТДЕЛЬНО от ввоза, чтобы сцена «дверь подана без нужной функции» была
    достижима (урок #1217).
    """
    root = _default_repo_root()
    scripts = str(Path(root) / "scripts")
    for entry in (scripts, root):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    try:
        import cio_tz_section_census as door
    except Exception as exc:  # noqa: BLE001 — нечем измерить ≠ «раздела нет»
        raise Unmeasured(
            f"дверь цепи §-ов ТЗ (cio_tz_section_census) не ввезена: "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    return _validate_section_door(door)


def _validate_section_door(door):
    """Сверить, что у ввезённой двери есть та функция, ради которой её ввезли."""
    if not hasattr(door, "section_population"):
        raise Unmeasured(
            f"у двери {getattr(door, '__name__', door)!s} нет функции "
            "section_population — разбор разошёлся с писателем, НЕ ИЗМЕРЕНО"
        )
    return door


def owner_requirement(card_text: str, *, door=None) -> dict:
    """Что владелец ПОТРЕБОВАЛ — читается из §6 карточки, а не из литералов.

    Возвращает носитель (имя файла), заголовок раздела и его пояснение. Любое
    из трёх не найдено в §6 ⇒ `Unmeasured` с названной причиной: судить о
    разделе, которого владелец не просит, прибор права не имеет.
    """
    if OWNER_CRITERION not in (card_text or ""):
        raise Unmeasured(
            "критерий §50 дословно не найден в карточке приказа — шкала "
            f"переехала: {OWNER_CRITERION!r}"
        )
    door = door or _import_section_door()
    sections, naive = door.section_population(card_text)
    body = None
    for entry in sections:
        if int(entry.get("section") or 0) == OWNER_SECTION_NUMBER:
            body = entry.get("body") or ""
            break
    if body is None:
        raise Unmeasured(
            f"§{OWNER_SECTION_NUMBER} ТЗ не найден в цепи (цепь {len(sections)}, "
            f"наивных кандидатов {naive}) — носитель назвать нечем"
        )
    names = _DELIVERABLE_RX.findall(body)
    if not names:
        raise Unmeasured(
            f"§{OWNER_SECTION_NUMBER} ТЗ не называет ни одного документа `*.md` "
            "— носитель принадлежит владельцу, и выдумать его прибор не вправе"
        )
    missing = [claim for claim in (OWNER_SECTION_TITLE, OWNER_SECTION_GLOSS)
               if claim not in body]
    if missing:
        raise Unmeasured(
            f"§{OWNER_SECTION_NUMBER} ТЗ больше не называет "
            + " и ".join(repr(item) for item in missing)
            + " — раздел переименован владельцем, прежнее притязание прибора "
              "НЕ ИЗМЕРЯЕТ ничего"
        )
    return {
        "deliverable": names[0],
        "section_title": OWNER_SECTION_TITLE,
        "section_gloss": OWNER_SECTION_GLOSS,
        "tz_section": OWNER_SECTION_NUMBER,
        "deliverables_named": sorted(set(names)),
    }


def _section_body(doc_text: str, title: str) -> "str | None":
    """Тело раздела носителя по его заголовку. Нет заголовка ⇒ ``None``."""
    headings = list(_HEADING_RX.finditer(doc_text or ""))
    for index, match in enumerate(headings):
        if title.lower() in (match.group("text") or "").lower():
            start = match.end()
            end = (headings[index + 1].start()
                   if index + 1 < len(headings) else len(doc_text))
            return doc_text[start:end]
    return None


def recorded_axis(root: Path, requirement: dict) -> dict:
    """Половина «ЗАПИСАНА»: носитель владельца несёт ЕГО раздел и ЕГО вопрос.

    Три подвопроса, и ни один не выводится из ответа соседа
    `cio_as_is_deliverable_is_whole`: тот судит ЦЕЛОСТНОСТЬ шести разделов и
    существование путей в якорях, а здесь спрашивается, ЦИТИРУЕТ ли раздел
    требование владельца дословно. Раздел, переставший его цитировать, отвечает
    на свой вопрос, а не на вопрос приказа, — и соседу это невидимо.
    """
    axis = {"axis": "ЗАПИСАНА", "state": "unmeasured", "reason": "",
            "deliverable": requirement["deliverable"]}
    candidates = [root / "docs" / requirement["deliverable"],
                  root / requirement["deliverable"]]
    path = next((item for item in candidates if item.is_file()), None)
    if path is None:
        axis["reason"] = (
            "носитель, названный владельцем, не прочитан: "
            + " · ".join(str(item) for item in candidates)
        )
        return axis
    axis["path"] = str(path)
    try:
        text = _read_text(path)
    except OSError as exc:
        axis["reason"] = f"носитель {path} не прочитан: {exc}"
        return axis

    body = _section_body(text, requirement["section_title"])
    if body is None:
        axis["state"] = "incomplete"
        axis["reason"] = (
            f"в носителе нет раздела «{requirement['section_title']}», которого "
            f"владелец требует в §{requirement['tz_section']} — target "
            "architecture НЕ ЗАПИСАНА"
        )
        return axis
    axis["section_chars"] = len(body.strip())
    if requirement["section_gloss"] not in body:
        axis["state"] = "incomplete"
        axis["reason"] = (
            f"раздел «{requirement['section_title']}» есть, но не цитирует "
            f"требование владельца «{requirement['section_gloss']}» — он "
            "отвечает на свой вопрос, а не на вопрос приказа"
        )
        return axis
    if not axis["section_chars"]:
        axis["state"] = "incomplete"
        axis["reason"] = "раздел пуст — заголовок записью не является"
        return axis
    axis["state"] = "complete"
    axis["reason"] = (
        f"раздел «{requirement['section_title']}» есть в {path.name}, цитирует "
        f"требование владельца дословно, тело {axis['section_chars']} символ(ов)"
    )
    return axis


def owner_queue_cards(tracker_dir: Path, deliverable: str) -> dict:
    """Карточки ОЧЕРЕДИ ВЛАДЕЛЬЦА, называющие носитель. Дверь к акту владельца.

    Связь «пункт архитектуры ↔ карточка» мерится ИМЕНЕМ НОСИТЕЛЯ, а не прозой:
    карточка владельца пишется простым русским по инв. #15, поэтому
    дословных формулировок носителя в ней нет и быть не должно — сверка по
    фразам опровергла бы себя на верном состоянии. Имя файла носителя — токен,
    и он в карточке есть либо нет.
    """
    if not tracker_dir.is_dir():
        raise Unmeasured(f"каталог трекера не прочитан: {tracker_dir}")
    try:
        names = sorted(os.listdir(tracker_dir))
    except OSError as exc:
        raise Unmeasured(f"каталог трекера не прочитан: {tracker_dir}: {exc}")
    owner_cards, parsed, unreadable = [], 0, []
    for name in names:
        if not name.endswith(".md"):
            continue
        if not name.startswith(OWNER_CARD_PREFIXES):
            continue
        parsed += 1
        try:
            text = _read_text(tracker_dir / name)
        except OSError as exc:
            unreadable.append(f"{name}: {exc}")
            continue
        if deliverable not in text:
            continue
        status = _STATUS_RX.search(text)
        created = _CREATED_RX.search(text)
        owner_cards.append({
            "card": name,
            "status": status.group("value") if status else None,
            "created": created.group("value") if created else None,
        })
    if not parsed:
        raise Unmeasured(
            f"в {tracker_dir} нет ни одной карточки очереди владельца "
            f"(префиксы {list(OWNER_CARD_PREFIXES)}) — акт владельца измерить "
            "нечем, и нулём это не считается"
        )
    return {"cards": owner_cards, "owner_cards_scanned": parsed,
            "unreadable": unreadable}


def _age_days(created: "str | None", now: datetime) -> "float | None":
    if not created:
        return None
    try:
        born = datetime.strptime(created, "%Y-%m-%d").replace(
            tzinfo=timezone.utc)
    except ValueError:
        return None
    return round((now - born).total_seconds() / 86400.0, 1)


def approved_axis(tracker_dir: Path, requirement: dict, *,
                  now: "datetime | None" = None) -> dict:
    """Половина «УТВЕРЖДЕНА»: СОСТОЯЛСЯ ли акт ВЛАДЕЛЬЦА.

    Исходы РАЗЛИЧИМЫ (инв. #17), и среди них есть два, которые легко слить в
    один, а сливать нельзя: «спрошено и ждёт владельца» (держит ВЛАДЕЛЕЦ) и
    «не спрошено вовсе» (держит АГЕНТ). Первое работой агента не снимается, и
    выдать его за долг агента значило бы отправить цикл делать то, чего он
    сделать не может (инв. #14).
    """
    now = now or datetime.now(timezone.utc)
    axis = {"axis": "УТВЕРЖДЕНА", "state": "unmeasured", "reason": "",
            "tracker_dir": str(tracker_dir), "blocking_party": None}
    try:
        found = owner_queue_cards(tracker_dir, requirement["deliverable"])
    except Unmeasured as exc:
        axis["reason"] = str(exc)
        return axis
    axis["owner_cards_scanned"] = found["owner_cards_scanned"]
    if found["unreadable"]:
        axis["unreadable"] = found["unreadable"]
    cards = found["cards"]
    for card in cards:
        card["age_days"] = _age_days(card.get("created"), now)
    axis["cards"] = cards
    if not cards:
        axis["state"] = "not_asked"
        axis["blocking_party"] = "агент"
        axis["reason"] = (
            f"ни одна из {found['owner_cards_scanned']} карточек очереди "
            f"владельца не называет носитель {requirement['deliverable']} — "
            "утверждение не ОТКАЗАНО, оно не СПРОШЕНО, и это долг агента"
        )
        return axis
    terminal = [card for card in cards
                if (card.get("status") or "") in OWNER_TERMINAL]
    if terminal:
        axis["state"] = "approved"
        axis["reason"] = "акт владельца СОСТОЯЛСЯ: " + " · ".join(
            f"{card['card']}[{card['status']}]" for card in terminal)
        return axis
    pending = [card for card in cards
               if (card.get("status") or "") in OWNER_PENDING]
    if pending:
        axis["state"] = "pending_owner"
        axis["blocking_party"] = "владелец"
        axis["reason"] = (
            "вопрос ЗАДАН и ждёт владельца: " + " · ".join(
                f"{card['card']}[{card['status']}]"
                + (f", {card['age_days']} дн" if card.get("age_days") is not None
                   else ", возраст НЕ ИЗМЕРЕН")
                for card in pending)
            + " — работой агента этот критерий не снимается (инв. #14)"
        )
        return axis
    axis["reason"] = (
        "носитель назван карточками очереди владельца, но ни одного статуса из "
        f"объявленных не прочитано: "
        + " · ".join(f"{card['card']}[{card['status']}]" for card in cards)
        + f" — утверждено {list(OWNER_TERMINAL)}, ждёт {list(OWNER_PENDING)}"
    )
    return axis


def declared_axis(root: Path, requirement: dict) -> dict:
    """ВТОРОЙ вопрос — «что ОБЪЯВЛЕНО». В вердикт НЕ входит ни одним исходом.

    ADR пишет АГЕНТ, поэтому «ADR есть» на вопрос «владелец утвердил?» не
    отвечает: это производитель, отвечающий о себе (урок ADR-1080). Строка
    печатается ради читателя — чтобы «решение записано» и «решение принято»
    стояли рядом и не сливались.
    """
    axis = {"axis": "ОБЪЯВЛЕНО (второй вопрос, вне вердикта)",
            "state": "unmeasured", "reason": "", "adrs": []}
    decisions = root / "docs" / "decisions"
    if not decisions.is_dir():
        axis["reason"] = f"реестр решений не прочитан: {decisions}"
        return axis
    named = []
    for path in sorted(decisions.glob("ADR-*.md")):
        try:
            if requirement["deliverable"] in _read_text(path):
                named.append(path.name)
        except OSError:
            continue
    axis["adrs"] = named
    axis["state"] = "named" if named else "not_named"
    axis["reason"] = (
        f"решений, называющих носитель: {len(named)}"
        + (" (" + ", ".join(named[:5]) + ")" if named else "")
    )
    return axis


def census(repo_root: "str | None" = None, *,
           tracker_dir: "str | None" = None,
           now: "datetime | None" = None) -> dict:
    """Собрать замер. Вердикт — КОНЪЮНКЦИЯ двух половин владельца."""
    root = Path(repo_root or _default_repo_root()).resolve()
    card = root / ORDER_CARD_REL
    if not card.is_file():
        raise Unmeasured(f"карточка приказа не прочитана: {card}")
    requirement = owner_requirement(_read_text(card))

    tracker = Path(tracker_dir).resolve() if tracker_dir else (
        root / "nimbalyst-local" / "tracker")
    recorded = recorded_axis(root, requirement)
    approved = approved_axis(tracker, requirement, now=now)
    declared = declared_axis(root, requirement)

    halves = [recorded, approved]
    unmeasured = [half["axis"] for half in halves
                  if half["state"] == "unmeasured"]
    if unmeasured:
        # Конъюнкция, у которой член НЕИЗВЕСТЕН, НЕИЗВЕСТНА (инв. #17,
        # ADR-1143): «не измерено» нельзя разрешать ни в одну сторону.
        verdict = "unmeasured"
    elif recorded["state"] == "complete" and approved["state"] == "approved":
        verdict = "recorded_and_approved"
    else:
        verdict = "not_recorded_or_not_approved"

    return {
        "repo_root": str(root),
        "tracker_dir": str(tracker),
        "tracker_named": bool(tracker_dir),
        "criterion": OWNER_CRITERION,
        "requirement": requirement,
        "verdict": verdict,
        "halves": halves,
        "second_question": declared,
        "unmeasured": unmeasured,
        "blocking_party": approved.get("blocking_party"),
    }


def verdict_code(report: dict) -> int:
    """Код вердикта ОТЧЁТА. Дверь ОДНА и живёт здесь, а не в ``main()``.

    Живи шкала внутри ``main()`` — она была бы достижима только подпроцессом, и
    проба приёмки обязана была бы либо разбирать печатный вывод (он отвечает
    одинаково и на верный замер, и на сломанный прибор — ADR-333), либо держать
    ВТОРУЮ копию шкалы (ADR-220).

    0 — записана И утверждена · 1 — НЕТ · 2 — НЕ ИЗМЕРЕНО (включая незнакомый
    вердикт: молчать о нём нельзя).
    """
    verdict = (report or {}).get("verdict")
    if verdict == "recorded_and_approved":
        return 0
    if verdict == "not_recorded_or_not_approved":
        return 1
    return 2


def render(report: dict) -> str:
    marks = {"complete": "✅", "approved": "✅", "named": "ℹ️ ",
             "not_named": "ℹ️ ", "incomplete": "🚨", "not_asked": "🚨",
             "pending_owner": "⏳"}
    out = ["Target architecture — критерий §50 «"
           + str(report.get("criterion")) + "»",
           "  дерево " + str(report.get("repo_root")),
           "  трекер " + str(report.get("tracker_dir"))
           + (" (НАЗВАН)" if report.get("tracker_named")
              else " (УМОЛЧАНИЕ — живых статусов из worktree нет по построению)"),
           "  носитель и раздел — слова ВЛАДЕЛЬЦА из §"
           + str((report.get("requirement") or {}).get("tz_section"))
           + ": " + str((report.get("requirement") or {}).get("deliverable"))
           + " · «" + str((report.get("requirement") or {}).get("section_title"))
           + "»"]
    for half in report.get("halves") or []:
        out.append("  " + marks.get(str(half.get("state")), "⚠️ ") + " "
                   + str(half.get("axis")) + ": " + str(half.get("state")))
        if half.get("reason"):
            out.append("       " + str(half.get("reason")))
    second = report.get("second_question") or {}
    out.append("  " + marks.get(str(second.get("state")), "⚠️ ") + " "
               + str(second.get("axis")) + ": " + str(second.get("reason")))
    out.append("ВЕРДИКТ: " + str(report.get("verdict")))
    if report.get("blocking_party"):
        out.append("  держит: " + str(report.get("blocking_party")))
    if report.get("unmeasured"):
        out.append("  НЕ ИЗМЕРЕНО по половинам: "
                   + ", ".join(report.get("unmeasured")))
    out.append("ADVISORY: прибор только ЧИТАЕТ — ни RiskPolicy, ни стоп-кран, "
               "ни аллокатор, ни живой трек, ни landing/, ни карточки им не "
               "трогаются (инв. #14)")
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__ and __doc__.split("\n")[0])
    parser.add_argument("--repo-root", default=None,
                        help="дерево замера; умолчание ПЕЧАТАЕТСЯ")
    parser.add_argument("--tracker-dir", default=None,
                        help="каталог трекера; из worktree живых статусов нет "
                             "по построению")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = args.repo_root
    if root is None:
        root = _default_repo_root()
        print("[дерево НЕ НАЗВАНО] умолчание: " + str(root), file=sys.stderr)
    if args.tracker_dir is None:
        print("[трекер НЕ НАЗВАН] умолчание: дерево замера", file=sys.stderr)

    try:
        report = census(root, tracker_dir=args.tracker_dir)
    except Unmeasured as exc:
        print("НЕ ИЗМЕРЕНО: " + str(exc), file=sys.stderr)
        return 2

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str)
          if args.json else render(report))
    # Шкала ОДНА и живёт в `verdict_code`: своя копия здесь означала бы, что
    # печатный вывод и код возврата могут разойтись молча.
    return verdict_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
