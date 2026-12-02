#!/usr/bin/env python3
"""Root cause: ЗАФИКСИРОВАН ли он — то есть можно ли его ПЕРЕМЕРИТЬ по его адресам.

Критерий §50 приказа владельца «Portfolio CIO»
(`inbox-task-portfolio-cio-dynamic-capital-alloc`) — дословно
**«Зафиксирован root cause.»** До цикла #1294 мерки у него не было, и он
остался ПОСЛЕДНИМ таким критерием §50: сводка `scripts/cio_dod_rollup.py`
печатала «пробы нет / мерки нет» (замер на вершине `b8a9512bf`: ВЫПОЛНЕНО 4 ·
НЕ ВЫПОЛНЕНО 11 · НЕ ИЗМЕРЕНО 5, из них «мерки нет» — РОВНО ОДИН).

Дешёвая дорога спрошена ПЕРВОЙ и ответила «пусто» — это ЗАМЕР
------------------------------------------------------------------------------
Класс ADR-1133 («критерий без мерки ПРИ живой пробе своего предмета») по этому
критерию ИСЧЕРПАН: калиброванная ось ADR-1137
(`scripts/s50_measure_candidate_census.py`) дала **кандидатов 0** по остатку
§50 в двух предыдущих циклах (#1292, #1293). Мерку надо ПИСАТЬ, а не находить.

Вербальная ось по ТЕЛУ раздела ОПРОВЕРГНУТА, и опровержение здесь ПОВТОРЯТЬ НЕЧЕМ
------------------------------------------------------------------------------
Цикл #1292 проверил и ОТБРОСИЛ прямую дорогу «прочитать тело раздела и понять,
какое из его утверждений объявлено корнем»: ось дала ЛОЖНОЕ СРАБАТЫВАНИЕ и
ЛОЖНЫЙ ПРОПУСК у ТОЙ САМОЙ альтернативы, которую носитель объявляет корнем
(§2.3 носителя — опровергнутая гипотеза «трим убивает ход», §2.4 — корень).
Мерка, врущая в сторону НАХОДКИ, хуже отсутствия мерки, и поэтому ни одна ось
этого прибора не читает ТЕЛО раздела ни на одном исходе: судятся **АДРЕСА**,
которые раздел называет сам, и их род.

«Зафиксирован» — это про ПЕРЕМЕРЯЕМОСТЬ, и у слова есть измеримое содержание
------------------------------------------------------------------------------
Запись причины, которую нельзя перемерить, не «отстаёт» и не «расходится» — она
молча перестаёт быть правдой, и ни один сторож об этом не скажет
(`.claude/rules/site-numbers.md`). Поэтому критерий читается как конъюнкция
ДВУХ наблюдений, и они отвечают на РАЗНЫЕ вопросы:

* **РОД ЗАПИСИ** — среди адресов раздела есть адрес МЕХАНИЗМА (код либо
  политика), а не только сегодняшнего СОСТОЯНИЯ (`data/*.json`). Владелец
  спросил «почему ВОЗМОЖНО состояние», а возможность живёт в коде и политике;
  сегодняшний JSON записывает СИМПТОМ и меняется каждые сутки. Раздел,
  адресованный только артефактами данных, зафиксировал симптом, а не корень.
* **ЦЕЛОСТНОСТЬ АДРЕСА** — КАЖДЫЙ названный адрес разрешается СЕГОДНЯ: файл
  читается, названный ключ есть в живом артефакте, названный символ определён в
  модуле, названный флаг прибора существует. Адрес, который больше не
  разрешается, означает, что запись стои́т на том, чего нет.

Одна половина была бы меркой УЖЕ критерия (урок ADR-1070): «адреса живы» без
рода записи зелено у раздела, перечислившего четыре сегодняшних JSON-а, а
«есть адрес кода» без целостности — у раздела, назвавшего удалённый модуль.

Чем эта мера НЕ является (замер ширины, ADR-1070)
------------------------------------------------------------------------------
* `cio_as_is_deliverable_is_whole` (мера критерия «Выполнена диагностика
  текущей системы») судит ЦЕЛОСТНОСТЬ §6: шесть разделов названы заголовком, у
  каждого есть якорь `Замер:`, ни один путь не выдуман. Его ось **СУЩЕСТВОВАНИЕ
  ПУТИ В ДЕРЕВЕ КОДА**, и пути `data/` он не проверяет ВОВСЕ
  (`RUNTIME_PREFIXES = ('data/',)`), а про ключи внутри артефактов, символы
  внутри модулей и флаги приборов не знает ни одной осью. Здесь судится
  РАЗРЕШИМОСТЬ адреса целиком и РОД набора адресов — ни то, ни другое из его
  ответа не выводится.
* `day65_state_and_share_cause_are_explained` (ADR-1145) стои́т на том же
  разделе носителя, но спрашивает ОТВЕТ: названа ли причина доли СЛОВАРЁМ
  ВЛАДЕЛЬЦА из §5, предъявлено ли состояние дня приказа, объявлен ли спор
  носителей. «Причина названа словарём владельца» и «причина записана
  перемеряемо» — разные утверждения: первое может быть верно при мёртвом
  адресе, второе — при пересказе своими словами.
* `target_architecture_is_recorded_and_approved` (ADR-1146) стои́т на ДРУГОМ
  разделе того же носителя (§6 «Recommended architecture»), который владелец
  развёл своей рукой.

Чего прибор НЕ мерит, и это НАЗВАНО, а не умолчано
------------------------------------------------------------------------------
* **ВЕРЕН ли корень.** «Почему возможно 39.7 % под 2.7 %» — суждение о деньгах
  и риске: это money-path и предмет №1 границы ADR-285, прибор только ЧИТАЕТ.
* **ПОЛОН ли корень** — покрывает ли запись ВСЕ сегодняшние связывающие
  причины. Чтобы ответить, пришлось бы объявить ПОПУЛЯЦИЮ живых причин своей
  рукой, а это шкала автора прибора, не владельца: она врала бы в сторону
  находки ровно там, где носитель назвал причину адресом КОДА, а не ключом
  артефакта. Поэтому ось печатается ВТОРЫМ ВОПРОСОМ и в вердикт не входит НИ
  ОДНИМ исходом.
* **ОСМЫСЛЕННОСТЬ записи.** Раздел, назвавший живые адреса и не являющийся
  отчётом о системе, прибор пропустит — та же названная слепота, что у соседа.
* **ЧТО ИМЕННО утверждает раздел.** Тело не читается ни на одном исходе (см.
  выше, опровержение #1292).
* **МЕХАНИЗМ ли это денежного пути.** Род `code` присваивается ЛЮБОМУ `*.py`,
  поэтому «воспроизводится прибором `scripts/cio_as_is_deliverable.py`» тоже
  считается адресом механизма. Отделить механизм пути от прибора, который его
  воспроизводит, значило бы судить СМЫСЛ адреса; половина сегодня держится и
  без него (адресов механизма 4, из них два — символы живого аллокатора и один
  — политика), и это ПЕЧАТАЕТСЯ поимённо, чтобы читатель видел состав, а не
  только число.
* **ОБЪЯВЛЕН ли флаг именно argparse-ом.** Флаг ищется как строковая константа
  модуля (AST), поэтому флаг, помянутый в докстринге, прибор зачтёт. Ошибка
  здесь идёт в сторону «адрес жив», то есть ПРОТИВ находки, — и это названный
  выбор, а не недосмотр.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

#: Карточка приказа. Относительный путь — чтобы дерево оставалось ВХОДОМ.
ORDER_CARD_REL = (
    "nimbalyst-local/tracker/inbox-task-portfolio-cio-dynamic-capital-alloc.md"
)

#: Критерий §50 ДОСЛОВНО. Сверяется с карточкой: разойдись он — шкала переехала,
#: и вердикт о прежней формулировке был бы ответом не о приказе (урок ADR-1139).
OWNER_CRITERION = "Зафиксирован root cause."

#: § ТЗ, в котором владелец назвал носитель и раздел.
OWNER_SECTION_NUMBER = 6

#: Заголовок раздела — слово ВЛАДЕЛЬЦА из §6. Литералом стои́т здесь только как
#: ПРИТЯЗАНИЕ: сверяется с телом §6 карточки. Переименовал владелец раздел ⇒
#: `Unmeasured`, а не вердикт о разделе, которого он больше не просит.
OWNER_SECTION_TITLE = "Root cause"

#: Рода адреса, которые считаются адресом МЕХАНИЗМА (а не сегодняшнего
#: состояния). Возможность живёт в коде и политике; `data/*.json` — состояние.
MECHANISM_KINDS = ("code", "policy")

#: Префиксы, по которым адрес читается как ПОЛИТИКА (правило или решение).
POLICY_PREFIXES = (".claude/rules/", "docs/decisions/")

#: Токены имени ключа, по которым ВТОРОЙ ВОПРОС ищет в живом артефакте
#: причину-носителя. Это шкала АВТОРА ПРИБОРА, не владельца, и ровно поэтому
#: она в вердикт не входит: объяви её мерой — и носитель, назвавший причину
#: адресом КОДА, получил бы находку на верном состоянии.
REASON_KEY_TOKENS = ("reason", "reasons", "refusal", "refusals", "violation",
                     "violations", "block", "blocks", "refused")

_HEADING_RX = re.compile(r"^#{1,6}\s+(?P<text>.+?)\s*$", re.M)
#: Содержимое обратных кавычек. Якорь `Замер:` называет адреса ТОЛЬКО так —
#: прозаическая скобка («потолки v1.0») адресом не является по построению.
_TICK_RX = re.compile(r"`([^`]+)`")
#: Путь внутри спана. Форма взята у ЕДИНСТВЕННОЙ двери `cio_as_is_deliverable`
#: и там же сверяется (`door_parity`): своя копия разошлась бы молча.
_SYMBOL_RX = re.compile(r"^(?P<path>[^\s:]+)::(?P<symbol>[A-Za-z_][\w.]*)$")
_FLAG_RX = re.compile(r"(--[a-z0-9][a-z0-9-]*)")


class Unmeasured(RuntimeError):
    """Прибор не смог ИЗМЕРИТЬ. Отдельный исход, а не ноль и не успех (инв. #17)."""


def _default_repo_root() -> str:
    return str(Path(__file__).resolve().parents[2])


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _import_anchor_door(repo_root: "str | None" = None):
    """Ввезти ЕДИНСТВЕННУЮ дверь разбора разделов и якорей носителя.

    Своей копии нет намеренно: разойдись разбор разделов с тем, которым сосед
    судит целостность §6, — два прибора отвечали бы о разных разделах одного
    файла. Дверь валидируется ОТДЕЛЬНО от ввоза, чтобы сцена «дверь подана без
    нужной функции» была достижима (урок #1217), и ввозится ИЗ НАЗВАННОГО
    дерева — ввоз по имени мерил бы чужое дерево (класс ADR-1127).
    """
    root = Path(repo_root or _default_repo_root()).resolve()
    target = root / "scripts" / "cio_as_is_deliverable.py"
    if not target.is_file():
        raise Unmeasured(
            f"двери разбора носителя в НАЗВАННОМ дереве нет: {target} — "
            "измерять нечем"
        )
    # Загрузка ПО ПУТИ, а не `import` по имени: имя взялось бы из
    # `sys.modules`, то есть прибор ответил бы о ЧУЖОМ дереве при названном
    # своём (класс ADR-1127, та же форма, что ADR-796 внутри процесса).
    # Ключ модуля несёт путь, иначе два дерева делили бы одну запись кэша.
    import importlib.util
    key = "spa_core_rootcause_door_" + str(abs(hash(str(target))))
    try:
        spec = importlib.util.spec_from_file_location(key, target)
        if spec is None or spec.loader is None:
            raise ImportError(f"спецификация не построена для {target}")
        door = importlib.util.module_from_spec(spec)
        sys.modules[key] = door
        spec.loader.exec_module(door)
    except BaseException as exc:  # noqa: BLE001 — нечем измерить ≠ «раздела нет»
        raise Unmeasured(
            f"дверь разбора носителя {target} не ввезена: "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    return _validate_anchor_door(door)


def _validate_anchor_door(door):
    """Сверить, что у ввезённой двери есть то, ради чего её ввезли."""
    missing = [name for name in ("section_blocks", "ANCHOR_RE", "PATH_RE")
               if getattr(door, name, None) is None]
    if missing:
        raise Unmeasured(
            f"у двери {getattr(door, '__name__', door)!s} нет "
            + ", ".join(missing)
            + " — разбор разошёлся с писателем, НЕ ИЗМЕРЕНО"
        )
    return door


def owner_requirement(card_text: str) -> dict:
    """Что владелец ПОТРЕБОВАЛ: §6 ТЗ называет носитель и раздел «Root cause».

    Читается из карточки, а не из литералов прибора. Пояснение владельца
    («Почему возможно состояние: 39.7% portfolio at 2.7% APY …») ПЕЧАТАЕТСЯ,
    но меркой не является: носитель вправе задать тот же вопрос своей
    типографикой, и требовать дословной цитаты значило бы покрасить верное
    состояние.
    """
    if OWNER_CRITERION not in (card_text or ""):
        raise Unmeasured(
            "критерий §50 дословно не найден в карточке приказа — шкала "
            f"переехала: {OWNER_CRITERION!r}"
        )
    marker = f"\n{OWNER_SECTION_NUMBER}. Deliverable"
    head = card_text.find(marker)
    if head < 0:
        raise Unmeasured(
            f"§{OWNER_SECTION_NUMBER} ТЗ («Deliverable после Investigation») в "
            "карточке не найден — носитель и раздел назвать нечем"
        )
    tail = card_text.find(f"\n{OWNER_SECTION_NUMBER + 1}. ", head)
    body = card_text[head:tail if tail > head else head + 4000]
    names = re.findall(r"(?P<name>[A-Za-z0-9_]+\.md)", body)
    if not names:
        raise Unmeasured(
            f"§{OWNER_SECTION_NUMBER} ТЗ не называет ни одного документа "
            "`*.md` — носитель принадлежит владельцу, выдумать его прибор не "
            "вправе"
        )
    if OWNER_SECTION_TITLE not in body:
        raise Unmeasured(
            f"§{OWNER_SECTION_NUMBER} ТЗ больше не называет раздела "
            f"{OWNER_SECTION_TITLE!r} — раздел переименован владельцем, и "
            "прежнее притязание прибора НЕ ИЗМЕРЯЕТ ничего"
        )
    gloss = _owner_gloss(body)
    return {
        "deliverable": names[0],
        "deliverables_named": sorted(set(names)),
        "section_title": OWNER_SECTION_TITLE,
        "section_gloss": gloss,
        "tz_section": OWNER_SECTION_NUMBER,
    }


def _owner_gloss(section_body: str) -> str:
    """Вопрос владельца под заголовком раздела — ОДНО предложение, не N строк.

    Предел берётся из ПУНКТУАЦИИ владельца (строки до первой, кончающейся
    точкой), а не числом строк: «взять три строки» было бы шкалой автора
    прибора, и на следующем абзаце §6 она молча захватила бы чужой раздел —
    ровно это и печаталось в первой редакции («…opportunities. Existing
    reusable components Что уже существует…»).
    """
    at = (section_body or "").find(OWNER_SECTION_TITLE)
    if at < 0:
        return ""
    lines = section_body[at + len(OWNER_SECTION_TITLE):].splitlines()
    taken: list = []
    for line in lines:
        line = line.strip()
        if not line:
            if taken:
                break
            continue
        taken.append(line)
        if line.endswith("."):
            break
    return " ".join(taken)


# ─────────────────────────── разбор адресов ────────────────────────────

def parse_addresses(block: str, door) -> dict:
    """Адреса, названные якорями ``Замер:`` раздела, С КВАЛИФИКАТОРАМИ.

    Дверь соседа отдаёт только ПУТИ (`::symbol`, имена ключей и флаги она
    отбрасывает — ей они не нужны), поэтому здесь разбираются ТЕ ЖЕ строки
    якорей ТОЙ ЖЕ двери, а не свой текст. Квалификатор берётся ТОЛЬКО из
    обратных кавычек: прозаическая скобка адресом не является.

    Спан, который не удалось отнести ни к адресу, ни к квалификатору, — ТРЕТИЙ
    ИСХОД (`unclassified`), а не молчаливый пропуск: «не разобрано» не имеет
    права совпасть ни с «адрес жив», ни с «адрес мёртв».
    """
    addresses: list[dict] = []
    unclassified: list[str] = []
    for line in door.ANCHOR_RE.findall(block or ""):
        current: "dict | None" = None
        for span in _TICK_RX.findall(line):
            span = span.strip()
            if not span:
                continue
            paths = door.PATH_RE.findall(span)
            if paths:
                path = paths[0]
                symbol = None
                hit = _SYMBOL_RX.match(span)
                if hit and hit.group("path").endswith(path):
                    symbol = hit.group("symbol")
                flags = _FLAG_RX.findall(span)
                current = {
                    "path": path,
                    "kind": _kind_of(path),
                    "symbol": symbol,
                    "flags": flags,
                    "keys": [],
                    "span": span,
                }
                addresses.append(current)
                continue
            if current is None:
                unclassified.append(span)
                continue
            token = span.split("=")[0].strip().strip(",;")
            if not token or " " in token:
                unclassified.append(span)
                continue
            if current["kind"] == "state":
                current["keys"].append(token)
            elif current["kind"] in MECHANISM_KINDS and current["symbol"] is None:
                current["symbol"] = token
            else:
                unclassified.append(span)
    return {"addresses": addresses, "unclassified": unclassified}


def _kind_of(path: str) -> str:
    """Род адреса: СОСТОЯНИЕ (сегодняшний артефакт) · МЕХАНИЗМ · прочее."""
    if path.startswith("data/"):
        return "state"
    if path.startswith(POLICY_PREFIXES):
        return "policy"
    if path.endswith(".py"):
        return "code"
    return "other"


def _key_present(doc, key: str) -> bool:
    """Есть ли названный ключ в документе.

    Сперва как ТОЧЕЧНЫЙ путь от корня, затем — как ИМЯ на любой глубине.
    Вторая дорога обязательна и не является снисхождением: носитель называет
    `tier` имея в виду поле КАЖДОЙ записи реестра, и судить его как ключ
    верхнего уровня значило бы соврать в сторону находки.
    """
    cur = doc
    ok = True
    for part in key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            ok = False
            break
    if ok:
        return True
    name = key.split(".")[-1]
    return _name_anywhere(doc, name) or _name_anywhere(doc, key)


def _name_anywhere(node, name: str) -> bool:
    if isinstance(node, dict):
        if name in node:
            return True
        return any(_name_anywhere(value, name) for value in node.values())
    if isinstance(node, list):
        return any(_name_anywhere(item, name) for item in node)
    return False


def _module_names(path: Path) -> "set[str] | None":
    """Имена, определённые модулем на верхнем уровне. ``None`` — не разобран."""
    try:
        tree = ast.parse(_read_text(path))
    except (OSError, SyntaxError, ValueError):
        return None
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def _flag_declared(path: Path, flag: str) -> "bool | None":
    """Объявлен ли флаг прибором. ``None`` — модуль не разобран."""
    try:
        tree = ast.parse(_read_text(path))
    except (OSError, SyntaxError, ValueError):
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value == flag:
                return True
    return False


def _load_state(target: Path):
    """Артефакт состояния: ОДИН документ либо ЛЕНТА записей (`.jsonl`).

    Лента — не «json с лишними данными», а последовательность документов по
    строке, и `json.loads` на ней падает `Extra data` НА ВТОРОЙ строке. До
    ADR-1169 это давало `unmeasured` у КАЖДОГО адреса-ленты, то есть мера
    отказывала fail-CLOSED о формате, которым в этом дереве записан живой
    журнал ходов. Исход «не разобрано» ОСТАЁТСЯ: битая строка поднимает
    `ValueError` и доходит до вызывающего — различимость трёх исходов
    (инв. #17) не ослаблена, добавлена СПОСОБНОСТЬ читать второй формат.

    Род выбирается СУФФИКСОМ, а не пробой «вышло ли»: проба молча читала бы
    первую строку ленты как весь документ и отвечала о ОДНОЙ записи вместо
    всех.
    """
    text = _read_text(target)
    if target.suffix != ".jsonl":
        return json.loads(text)
    records = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except ValueError as exc:
            raise ValueError(f"лента {target.name}, строка {lineno}: {exc}") from None
    return records


def resolve(address: dict, root: Path, data: Path) -> dict:
    """Разрешается ли адрес СЕГОДНЯ. Три исхода, и они различимы (инв. #17)."""
    out = dict(address)
    path = address["path"]
    if address["kind"] == "state":
        # `data/` читается из НАЗВАННОГО каталога данных: из worktree живого
        # `data/` нет по построению, канон в git ЗАМОРОЖЕН, и судить адрес по
        # замороженному июню значило бы отвечать не о той записи.
        target = data / path[len("data/"):]
    else:
        target = root / path
    out["resolved_from"] = str(target)
    if not target.is_file():
        out["state"] = "dead"
        out["reason"] = f"файла нет: {target}"
        return out
    if address["kind"] == "state":
        try:
            doc = _load_state(target)
        except (OSError, ValueError) as exc:
            out["state"] = "unmeasured"
            out["reason"] = f"артефакт не разобран: {type(exc).__name__}: {exc}"
            return out
        dead = [key for key in address["keys"] if not _key_present(doc, key)]
        if dead:
            out["state"] = "dead"
            out["reason"] = (f"артефакт есть, но названного ключа в нём НЕТ "
                             f"ни на одной глубине: {dead}")
            return out
        out["state"] = "alive"
        out["reason"] = (f"артефакт читается, ключи на месте: "
                         f"{address['keys'] or '— (ключ не назван)'}")
        return out

    names = _module_names(target)
    if names is None:
        out["state"] = "unmeasured"
        out["reason"] = f"модуль не разобран интерпретатором: {target}"
        return out
    if address["symbol"] and address["symbol"] not in names:
        out["state"] = "dead"
        out["reason"] = (f"модуль есть, а символа {address['symbol']!r} в нём "
                         f"НЕТ — запись стои́т на том, чего нет")
        return out
    for flag in address["flags"]:
        declared = _flag_declared(target, flag)
        if declared is None:
            out["state"] = "unmeasured"
            out["reason"] = f"модуль не разобран, флаг {flag!r} не проверен"
            return out
        if not declared:
            out["state"] = "dead"
            out["reason"] = f"прибор есть, а флага {flag!r} он не объявляет"
            return out
    out["state"] = "alive"
    out["reason"] = ("модуль читается"
                     + (f", символ {address['symbol']!r} определён"
                        if address["symbol"] else "")
                     + (f", флаги {address['flags']} объявлены"
                        if address["flags"] else ""))
    return out


# ─────────────────────────── половины вердикта ────────────────────────────

def kind_axis(resolved: list) -> dict:
    """Половина «РОД ЗАПИСИ»: назван ли адрес МЕХАНИЗМА, а не только состояния.

    У этой половины исходов ДВА, и третьего у неё нет ПО ПОСТРОЕНИЮ: род
    разобранного адреса определён его путём, и «не знаю рода» тут взяться
    неоткуда. Пустой набор адресов — ИЗМЕРЕННОЕ отсутствие механизма, а не
    неспособность измерить: раздел есть, и он не называет ничего. Слить это с
    `unmeasured` значило бы выдавать измеренное отсутствие за «мерить нечем» —
    ровно дефект, который сосед нашёл у себя пробой
    `test_the_probe_does_not_pass_by_substring`, а здесь поймала сцена
    `test_section_without_anchors_is_prose`. Неспособность измерить живёт у
    ДРУГОЙ половины (нечитаемый артефакт, неразобранный модуль) и у `census`
    (нет карточки, носителя, двери, каталога данных).
    """
    axis = {"axis": "РОД ЗАПИСИ", "state": "unmeasured", "reason": ""}
    if not resolved:
        axis["state"] = "incomplete"
        axis["reason"] = ("раздел не называет ни одного адреса: адреса "
                          "механизма НЕТ, и это ИЗМЕРЕННОЕ отсутствие, а не "
                          "неспособность измерить — записана проза")
        return axis
    counts: dict = {}
    for item in resolved:
        counts[item["kind"]] = counts.get(item["kind"], 0) + 1
    axis["kinds"] = counts
    mechanism = [item for item in resolved if item["kind"] in MECHANISM_KINDS]
    axis["mechanism"] = [f"{item['path']}"
                         + (f"::{item['symbol']}" if item["symbol"] else "")
                         for item in mechanism]
    if mechanism:
        axis["state"] = "complete"
        axis["reason"] = (
            f"адресов механизма {len(mechanism)} из {len(resolved)}: "
            + ", ".join(axis["mechanism"][:4])
            + " — «почему ВОЗМОЖНО» адресовано кодом и политикой, а не только "
              "сегодняшним состоянием"
        )
        return axis
    axis["state"] = "incomplete"
    axis["reason"] = (
        f"ни одного адреса механизма: все {len(resolved)} адрес(а/ов) — "
        f"сегодняшнее СОСТОЯНИЕ ({counts}); записан симптом, а не корень: "
        "возможность живёт в коде и политике, а артефакт меняется каждые сутки"
    )
    return axis


def integrity_axis(resolved: list, unclassified: list) -> dict:
    """Половина «ЦЕЛОСТНОСТЬ АДРЕСА»: разрешается ли КАЖДЫЙ названный адрес."""
    axis = {"axis": "ЦЕЛОСТНОСТЬ АДРЕСА", "state": "unmeasured", "reason": ""}
    axis["unclassified"] = list(unclassified)
    if not resolved:
        axis["reason"] = ("раздел не называет ни одного адреса — это ПРОЗА, и "
                          "перемерить её нечем")
        axis["state"] = "incomplete"
        return axis
    dead = [item for item in resolved if item["state"] == "dead"]
    unknown = [item for item in resolved if item["state"] == "unmeasured"]
    alive = [item for item in resolved if item["state"] == "alive"]
    axis["counts"] = {"alive": len(alive), "dead": len(dead),
                      "unmeasured": len(unknown)}
    if unknown:
        axis["reason"] = (
            f"адресов, о которых сказать НЕЧЕМ: {len(unknown)} — "
            + " · ".join(f"{item['path']}: {item['reason']}"
                         for item in unknown[:3])
        )
        return axis
    if dead:
        axis["state"] = "incomplete"
        axis["reason"] = (
            f"адресов, которые СЕГОДНЯ не разрешаются: {len(dead)} из "
            f"{len(resolved)} — "
            + " · ".join(f"{item['path']}"
                         + (f"::{item['symbol']}" if item["symbol"] else "")
                         + f": {item['reason']}" for item in dead)
        )
        return axis
    axis["state"] = "complete"
    axis["reason"] = (
        f"все {len(alive)} адрес(а/ов) раздела разрешаются сегодня"
        + (f"; спанов НЕ РАЗОБРАНО {len(unclassified)}: {unclassified[:3]}"
           if unclassified else "; спанов не разобрано 0")
    )
    return axis


def second_question(resolved: list, data: Path) -> dict:
    """ВТОРОЙ вопрос — ПОЛНОТА. В вердикт НЕ входит ни одним исходом.

    У артефактов, которые раздел называет САМ, перечисляются ключи-носители
    причины, и печатается, какие из них раздел не назвал. Шкала токенов —
    АВТОРА ПРИБОРА, и объявить её мерой значило бы покрасить верное состояние:
    носитель вправе назвать причину адресом КОДА, который этот ключ пишет.
    """
    out = {"axis": "ПОЛНОТА (второй вопрос, вне вердикта)",
           "state": "unmeasured", "reason": "", "tokens": list(REASON_KEY_TOKENS)}
    artefacts = [item for item in resolved if item["kind"] == "state"]
    if not artefacts:
        out["reason"] = "раздел не называет ни одного артефакта состояния"
        return out
    named_keys = {key.split(".")[-1] for item in artefacts
                  for key in item["keys"]}
    found: dict = {}
    unread: list = []
    for item in artefacts:
        target = data / item["path"][len("data/"):]
        try:
            doc = _load_state(target)
        except (OSError, ValueError) as exc:
            unread.append(f"{item['path']}: {type(exc).__name__}")
            continue
        for key in _reason_keys(doc):
            if key.split(".")[-1] not in named_keys:
                found.setdefault(item["path"], []).append(key)
    out["unnamed"] = {path: sorted(set(keys))[:8] for path, keys in found.items()}
    out["unread"] = unread
    out["state"] = "measured" if not unread else "partial"
    total = sum(len(keys) for keys in out["unnamed"].values())
    out["reason"] = (
        f"ключей-носителей причины, которых раздел НЕ называет: {total} в "
        f"{len(out['unnamed'])} артефакт(ах) — {out['unnamed'] or '—'}"
        + (f"; НЕ ПРОЧИТАНО {unread}" if unread else "")
        + " (шкала токенов — автора прибора; в вердикт не входит)"
    )
    return out


def _reason_keys(node, prefix: str = "") -> list:
    out: list = []
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}.{key}" if prefix else key
            if str(key).lower() in REASON_KEY_TOKENS:
                out.append(path)
            out.extend(_reason_keys(value, path))
    elif isinstance(node, list):
        for item in node[:20]:
            out.extend(_reason_keys(item, prefix))
    return out


def census(repo_root: "str | None" = None, *,
           data_dir: "str | None" = None) -> dict:
    """Собрать замер. Вердикт — КОНЪЮНКЦИЯ двух половин."""
    root = Path(repo_root or _default_repo_root()).resolve()
    data = Path(data_dir).resolve() if data_dir else (root / "data")
    card = root / ORDER_CARD_REL
    if not card.is_file():
        raise Unmeasured(f"карточка приказа не прочитана: {card}")
    requirement = owner_requirement(_read_text(card))
    if not data.is_dir():
        raise Unmeasured(
            f"каталог данных не прочитан: {data} — адреса `data/` судить нечем, "
            "и подставлять замороженный канон вместо живого трека прибор не вправе"
        )

    door = _import_anchor_door(str(root))
    candidates = [root / "docs" / requirement["deliverable"],
                  root / requirement["deliverable"]]
    doc_path = next((item for item in candidates if item.is_file()), None)
    if doc_path is None:
        raise Unmeasured(
            "носитель, названный владельцем в §"
            f"{requirement['tz_section']}, не прочитан: "
            + " · ".join(str(item) for item in candidates)
        )
    text = _read_text(doc_path)
    if not _HEADING_RX.search(text):
        raise Unmeasured(
            f"в носителе `{doc_path.name}` нет ни одного markdown-заголовка — "
            "неизвестно, что здесь является разделом"
        )
    block = (door.section_blocks(text) or {}).get(requirement["section_title"])
    if block is None:
        parsed = {"addresses": [], "unclassified": []}
        resolved: list = []
        halves = [
            {"axis": "РОД ЗАПИСИ", "state": "incomplete",
             "reason": (f"в носителе нет раздела «{requirement['section_title']}», "
                        f"которого владелец требует в §{requirement['tz_section']} "
                        "— корень НЕ ЗАФИКСИРОВАН")},
            {"axis": "ЦЕЛОСТНОСТЬ АДРЕСА", "state": "incomplete",
             "reason": "раздела нет — адресов не существует"},
        ]
        second = {"axis": "ПОЛНОТА (второй вопрос, вне вердикта)",
                  "state": "unmeasured", "reason": "раздела нет"}
    else:
        parsed = parse_addresses(block, door)
        resolved = [resolve(item, root, data) for item in parsed["addresses"]]
        halves = [kind_axis(resolved),
                  integrity_axis(resolved, parsed["unclassified"])]
        second = second_question(resolved, data)

    unmeasured = [half["axis"] for half in halves
                  if half["state"] == "unmeasured"]
    if unmeasured:
        # Конъюнкция, у которой член НЕИЗВЕСТЕН, НЕИЗВЕСТНА (инв. #17).
        verdict = "unmeasured"
    elif all(half["state"] == "complete" for half in halves):
        verdict = "root_cause_is_recorded_remeasurably"
    else:
        verdict = "root_cause_is_not_recorded_remeasurably"

    return {
        "repo_root": str(root),
        "repo_named": bool(repo_root),
        "data_dir": str(data),
        "data_named": bool(data_dir),
        "criterion": OWNER_CRITERION,
        "requirement": requirement,
        "carrier": str(doc_path),
        "section_present": block is not None,
        "verdict": verdict,
        "halves": halves,
        "addresses": resolved,
        "unclassified": parsed["unclassified"],
        "second_question": second,
        "unmeasured": unmeasured,
    }


def verdict_code(report: dict) -> int:
    """Код вердикта ОТЧЁТА. Дверь ОДНА и живёт здесь, а не в ``main()``.

    Живи шкала внутри ``main()`` — проба приёмки обязана была бы разбирать
    печатный вывод (он отвечает одинаково и на верный замер, и на сломанный
    прибор, ADR-333) либо держать ВТОРУЮ копию шкалы (ADR-220).

    0 — записан перемеряемо · 1 — НЕТ · 2 — НЕ ИЗМЕРЕНО (включая незнакомый
    вердикт: молчать о нём нельзя).
    """
    verdict = (report or {}).get("verdict")
    if verdict == "root_cause_is_recorded_remeasurably":
        return 0
    if verdict == "root_cause_is_not_recorded_remeasurably":
        return 1
    return 2


def door_parity(repo_root: "str | None" = None) -> dict:
    """Сверка с ЕДИНСТВЕННОЙ дверью: те ли ПУТИ, что видит сосед.

    Прибор разбирает ТЕ ЖЕ строки якорей, но извлекает из них больше (символы,
    ключи, флаги). Разойдись множество ПУТЕЙ — значит разошёлся разбор, и два
    прибора отвечали бы о разных разделах одного файла. Это не вердикт, а
    контроль самой двери.
    """
    root = Path(repo_root or _default_repo_root()).resolve()
    door = _import_anchor_door(str(root))
    doc = root / "docs" / "PORTFOLIO_CIO_AS_IS.md"
    if not doc.is_file():
        raise Unmeasured(f"носитель не прочитан: {doc}")
    block = (door.section_blocks(_read_text(doc)) or {}).get(OWNER_SECTION_TITLE)
    if block is None:
        raise Unmeasured(f"раздела «{OWNER_SECTION_TITLE}» в носителе нет")
    theirs = list(door.anchors(block))
    mine = [item["path"] for item in parse_addresses(block, door)["addresses"]]
    return {"door": sorted(set(theirs)), "mine": sorted(set(mine)),
            "agree": sorted(set(theirs)) == sorted(set(mine))}


def render(report: dict) -> str:
    marks = {"complete": "✅", "incomplete": "🚨", "unmeasured": "⚠️ ",
             "measured": "ℹ️ ", "partial": "ℹ️ "}
    requirement = report.get("requirement") or {}
    out = ["Root cause — критерий §50 «" + str(report.get("criterion")) + "»",
           "  дерево " + str(report.get("repo_root"))
           + ("" if report.get("repo_named") else " (УМОЛЧАНИЕ прибора)"),
           "  данные " + str(report.get("data_dir"))
           + ("" if report.get("data_named") else " (УМОЛЧАНИЕ прибора)"),
           "  носитель и раздел — слова ВЛАДЕЛЬЦА из §"
           + str(requirement.get("tz_section")) + ": "
           + str(requirement.get("deliverable")) + " · «"
           + str(requirement.get("section_title")) + "»",
           "  вопрос владельца: " + str(requirement.get("section_gloss"))[:160]]
    for half in report.get("halves") or []:
        out.append("  " + marks.get(str(half.get("state")), "⚠️ ") + " "
                   + str(half.get("axis")) + ": " + str(half.get("state")))
        if half.get("reason"):
            out.append("       " + str(half.get("reason")))
    for item in report.get("addresses") or []:
        out.append(f"     · [{item['state']}] {item['path']}"
                   + (f"::{item['symbol']}" if item.get("symbol") else "")
                   + (f" {item['flags']}" if item.get("flags") else "")
                   + (f" keys={item['keys']}" if item.get("keys") else "")
                   + f" — {item['reason']}")
    second = report.get("second_question") or {}
    out.append("  " + marks.get(str(second.get("state")), "⚠️ ") + " "
               + str(second.get("axis")) + ": " + str(second.get("reason")))
    out.append("ВЕРДИКТ: " + str(report.get("verdict")))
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
    parser.add_argument("--data-dir", default=None,
                        help="каталог живых данных; из worktree его нет по "
                             "построению, канон в git ЗАМОРОЖЕН")
    parser.add_argument("--door-parity", action="store_true",
                        help="сверить множество путей с единственной дверью")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.repo_root is None:
        print("[дерево НЕ НАЗВАНО] умолчание: " + _default_repo_root(),
              file=sys.stderr)
    if args.data_dir is None:
        print("[каталог данных НЕ НАЗВАН] умолчание: data/ дерева замера",
              file=sys.stderr)

    try:
        if args.door_parity:
            parity = door_parity(args.repo_root)
            print(json.dumps(parity, ensure_ascii=False, indent=2))
            return 0 if parity["agree"] else 1
        report = census(args.repo_root, data_dir=args.data_dir)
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
