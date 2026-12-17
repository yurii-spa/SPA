#!/usr/bin/env python3
"""Полон ли ЗАКРЫТЫЙ перечень известных членов класса — и спрашивает ли об этом кто-нибудь.

ПРЕДМЕТ
───────────────────────────────────────────────────────────────────────────────
У переписи есть перечень «известных членов класса» — случаи, найденные руками.
Он стои́т ПОЛОЖИТЕЛЬНЫМ КОНТРОЛЕМ: потерян хоть один ⇒ перепись обязана
ОТКАЗАТЬ, а не печатать число.

Замер 26.11 (ADR-1113) нашёл дефект у самого механизма: такой перечень **ЗАКРЫТ
и сам не растёт**. У переписи производных артефактов (ADR-1074) он был заморожен
на трёх членах, четвёртый (ADR-1112) найден через три дня и в перечень не попал —
а строка «✅ все 3 известных члена ВНУТРИ предмета» оставалась ПРАВДОЙ. Она
отвечала о СПИСКЕ, а не о КЛАССЕ: **контроль, не знающий о члене, не может быть
им опровергнут — он зелен ПО ПОСТРОЕНИЮ.**

Население класса за пределами той одной переписи до этого прибора было
НЕ ИЗМЕРЕНО, и нулём это не считалось (инв. #17). Карточка —
`inbox-zakrytyi-perechen-izvestnyh-chlenov-klas`, заказ G1088 п. 2.

ТРИ ПОЛОВИНЫ, И ОНИ ОТВЕЧАЮТ НА РАЗНЫЕ ВОПРОСЫ
───────────────────────────────────────────────────────────────────────────────
  `--surface`   НАСЕЛЕНИЕ: какие перечни стоя́т положительным контролем и
                НЕ спрашивают, полны ли они.
  `--verdict`   ВЕРДИКТ по перечню, ОБЪЯВИВШЕМУ источник полноты:
                ПОЛОН на сегодня · ОТСТАЛ (пропущенные названы поимённо) ·
                НЕ ИЗМЕРЕНО с названной причиной.
  `--sources`   ЕСТЬ ЛИ внешний источник полноты ВООБЩЕ у перечня ФОРМЫ
                (ADR-1115, заказ G1089 п. 2). Мерится ПРОВЕНАНС второго
                операнда сверки; признак «операнд извне» НЕОБХОДИМ и НЕ
                ДОСТАТОЧЕН, поэтому ведро зовётся КАНДИДАТОМ, а приговор
                каждому объявлен в `ADJUDICATED` с причиной.

РОЛЬ, А НЕ ИМЯ (п. 1 метода карточки)
───────────────────────────────────────────────────────────────────────────────
Искать по слову `KNOWN` значило бы ответить на вопрос «как называется
константа» — дословный урок ADR-1074 (`ast.walk` вместо каталога) и ADR-1096
(белый список имён). Поэтому роль решает **НАПРАВЛЕНИЕ сверки**, и оно же
отделяет наш класс от соседнего:

    ┌─ `positive_control`  перечень обязан быть ВНУТРИ вычисленного предмета
    │                      (`NAME - computed`, `for k in NAME: if k not in …`)
    │                      ⇒ ЭТО наш класс: потеря члена меняет вердикт;
    ├─ `allowlist`         наоборот, ПРЕДМЕТ обязан быть внутри перечня
    │                      (`computed - NAME`, `if x not in NAME`) ⇒ это
    │                      храповик/белый список: его полнота — другой вопрос;
    ├─ `no_comparison`     имя ни с чем не сверяется ⇒ обычная константа;
    └─ `unresolved_role`   сверка есть, второй операнд НЕ РАЗОБРАН ⇒ **третий
                           исход** (инв. #17): вилка, а не ноль и не «не член».

**Ошибка сужения выбрана в сторону БОЛЬШЕЙ поверхности:** перечень, у которого
нашлись ОБА направления, числится положительным контролем, и это ПЕЧАТАЕТСЯ.
Мера, ошибающаяся в сторону меньшей, умеет сказать «поверхность исчерпана» про
поверхность, которой не видела.

ПОЛНОТА СПРАШИВАЕТСЯ У РЕЕСТРА РЕШЕНИЙ, А НЕ У САМОЙ МЕРКИ (п. 2 метода)
───────────────────────────────────────────────────────────────────────────────
Член класса рождается ADR-ом, значит у вопроса «все ли ADR-ы этого класса
названы» есть ВНЕШНИЙ источник — реестр решений. Сверять перечень с самим собой
было бы тавтологией.

Но **ОДНОГО совпадения по слову заголовка для вердикта НЕ ХВАТАЕТ, и это
ИЗМЕРЕНО:** строк реестра со словом «доставк» — 34, и заказ G1088 п. 5 прямо
говорит, что четыре двери доставки «по узкой оси одним классом НЕ являются».
Генератор-одиночка объявил бы членами 30 чужих решений — ровно та подмена,
против которой написан п. 1.

Поэтому объявление несёт ДВЕ части, и обе проверяемы:

  1. **генератор** — чем узнаётся КАНДИДАТ в реестре (слова заголовка);
  2. **приговор каждому кандидату** — `members` (член, с причиной) либо
     `non_members` (НЕ член, с причиной).

Тогда «полон на сегодня» = каждая строка реестра, которую производит
генератор, ПРИГОВОРЕНА. Реестр растёт извне; выросшая и не приговорённая
строка есть НАХОДКА, а не молчание. Это не тавтология: источник чужой.

ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ — НАСТОЯЩАЯ ИСТОРИЯ, А НЕ ВЫДУМАННАЯ СЦЕНА (п. 4)
───────────────────────────────────────────────────────────────────────────────
На вершине `fbb0fa45a` (26.11, вход цикла #1259) реестр УЖЕ нёс строку
ADR-1112, а `KNOWN_MEMBERS` переписи производных артефактов нёс ТРИ члена.
Прибор, не сказавший про эту вершину «ОТСТАЛ, пропущен ADR-1112», ОПРОВЕРГНУТ:
он не находит отставания, которое там БЫЛО.

КОДЫ ВОЗВРАТА
───────────────────────────────────────────────────────────────────────────────
  0 — находок нет (население класса пусто, все объявления ПОЛНЫ)
  1 — находки НАЗВАНЫ (население непусто либо перечень ОТСТАЛ)
  2 — НЕ ИЗМЕРЕНО с названной причиной (нечитаемое названное дерево, реестр не
      прочитан, объявление расходится со своим перечнем, генератор опровергнут)

Прибор только ЧИТАЕТ: ни одного перечня он не правит, в `data/` не пишет, сети
и часов не спрашивает.
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
import sys
import types
from collections.abc import Sequence

# ── объявленный ОХВАТ (граница, а не замер пустоты остального) ───────────────
SOURCE_DIRS: tuple[str, ...] = ("scripts", "spa_core")
REGISTRY_PATHS: tuple[str, ...] = (
    "docs/decisions/INDEX.md",
    "docs/decisions/INDEX-ARCHIVE.md",
)
#: имя объявления источника полноты — ЕДИНСТВЕННАЯ дверь, по которой прибор
#: узнаёт, что перечень о своей полноте спрашивает.
DECLARATION_NAME = "KNOWN_MEMBERS_SOURCE"
MIN_ENTRIES = 2

POSITIVE_CONTROL = "positive_control"
ALLOWLIST = "allowlist"
NO_COMPARISON = "no_comparison"
UNRESOLVED_ROLE = "unresolved_role"
ROLES: tuple[str, ...] = (POSITIVE_CONTROL, ALLOWLIST, NO_COMPARISON, UNRESOLVED_ROLE)

COMPLETE = "ПОЛОН"
LAGGING = "ОТСТАЛ"
UNMEASURED = "НЕ ИЗМЕРЕНО"
VERDICTS: tuple[str, ...] = (COMPLETE, LAGGING, UNMEASURED)

_ADR_RE = re.compile(r"ADR-[0-9]{2,4}")
_ROW_RE = re.compile(r"^\|\s*(ADR-[0-9A-Za-z.\- ()]+?)\s*\|\s*(.*?)\s*\|")


# ─────────────────────────── реестр решений (внешний источник) ───────────────
def read_registry(root: pathlib.Path,
                  paths: tuple[str, ...] = REGISTRY_PATHS,
                  ) -> tuple[dict[str, str], list[str]]:
    """Строки реестра `{номер: заголовок}` и причины НЕ ИЗМЕРЕНО.

    Реестр живёт в ДВУХ файлах (ADR-1046: решения ≤ 900 переехали в архивную
    часть). Прочитать только `INDEX.md` значило бы потерять ADR-889, то есть
    молча недосчитать известного члена — поэтому отсутствие ЛЮБОГО объявленного
    файла есть названная причина, а не ноль.
    """
    rows: dict[str, str] = {}
    unreadable: list[str] = []
    for rel in paths:
        p = root / rel
        try:
            text = p.read_text(encoding="utf-8")
        except OSError as exc:
            unreadable.append(f"{rel}: {type(exc).__name__}: {exc}")
            continue
        except UnicodeDecodeError as exc:
            unreadable.append(f"{rel}: не декодируется ({exc})")
            continue
        for line in text.splitlines():
            m = _ROW_RE.match(line)
            if m:
                rows.setdefault(m.group(1).strip(), m.group(2))
    return rows, unreadable


def generated_candidates(rows: dict[str, str], generator: dict) -> list[str]:
    """Кандидаты класса: строки реестра, которые производит ОБЪЯВЛЕННЫЙ генератор."""
    need_all = tuple(str(w).lower() for w in generator.get("all", ()))
    need_any = tuple(str(w).lower() for w in generator.get("any", ()))
    out = []
    for num, title in rows.items():
        low = title.lower()
        if need_all and not all(w in low for w in need_all):
            continue
        if need_any and not any(w in low for w in need_any):
            continue
        out.append(num)
    return sorted(out)


def verdict_for_declaration(decl: dict,
                            rows: dict[str, str],
                            named_in_list: set[str],
                            *,
                            unreadable: tuple[str, ...] = (),
                            ) -> tuple[str, str]:
    """ПОЛОН / ОТСТАЛ / НЕ ИЗМЕРЕНО — вердикт об ОДНОМ объявлении.

    `named_in_list` — номера ADR, названные в самом перечне, который объявление
    описывает. Разойдись они с `members` — объявление говорит о другом перечне,
    и это НЕ ИЗМЕРЕНО, а не «полон»: прозу, отставшую от списка, нельзя читать
    как ответ о списке.
    """
    if unreadable:
        return UNMEASURED, "реестр решений не прочитан: " + "; ".join(unreadable)
    if not rows:
        return UNMEASURED, "реестр решений не дал ни одной строки в объявленной форме"
    if not isinstance(decl.get("generator"), dict):
        return UNMEASURED, "объявление не несёт генератора кандидатов"
    members = dict(decl.get("members") or {})
    non_members = dict(decl.get("non_members") or {})
    if not members:
        return UNMEASURED, "объявление не называет ни одного члена класса"
    for num, why in list(members.items()) + list(non_members.items()):
        if not str(why).strip():
            return UNMEASURED, f"приговор {num} объявлен без причины"

    candidates = generated_candidates(rows, decl["generator"])
    if not candidates:
        return UNMEASURED, "генератор не производит ни одной строки реестра — мерка слепа"

    # Контроль генератора: он ОБЯЗАН производить каждого объявленного члена.
    # Иначе объявление и генератор говорят о разных классах, и «приговорены
    # все кандидаты» было бы правдой о пустом пересечении.
    lost = sorted(set(members) - set(candidates))
    if lost:
        return UNMEASURED, ("генератор НЕ производит объявленного члена "
                            f"{', '.join(lost)} — мерка опровергнута")

    if set(members) != set(named_in_list):
        only_decl = sorted(set(members) - named_in_list)
        only_list = sorted(named_in_list - set(members))
        return UNMEASURED, ("объявление расходится со своим перечнем: "
                            f"только в объявлении {only_decl or '—'}, "
                            f"только в перечне {only_list or '—'}")

    unjudged = [c for c in candidates if c not in members and c not in non_members]
    if unjudged:
        return LAGGING, ("кандидаты реестра без приговора: "
                         + ", ".join(unjudged)
                         + f" (кандидатов {len(candidates)}, членов {len(members)}, "
                           f"НЕ членов {len(non_members)})")
    return COMPLETE, (f"приговорены все {len(candidates)} кандидат(а/ов) "
                      f"ОБЪЯВЛЕННОГО ГЕНЕРАТОРА "
                      f"(членов {len(members)}, НЕ членов {len(non_members)})")


# ───────── двери СВОЕГО семейства: кандидат НЕ из заголовка реестра ──────────
#
# ПРЕДМЕТ (ADR-1280, замер 15.12, цикл #1452)
# ───────────────────────────────────────────────────────────────────────────
# Генератор выше производит кандидата ПО СЛОВУ В ЗАГОЛОВКЕ реестра, и этого
# МАЛО: вердикт `ПОЛОН` отвечает о ГЕНЕРАТОРЕ, а не о КЛАССЕ — ровно та
# подмена, против которой написан сам прибор (ADR-1113).
#
# Замер на вершине `7697c2e07`: правило доставки называет **10** дверей своего
# семейства, все десять есть в реестре, а объявленный генератор производит
# СЕМЬ. Про `ADR-796`, `ADR-897` и `ADR-1220` вопрос о членстве не задавался
# ВООБЩЕ, и вердикт при этом был `ПОЛОН` — «приговорены все 25 кандидатов».
#
# Шире взять СЛОВО нельзя, и это ИЗМЕРЕНО: заголовок `ADR-1220` («Двойник
# заголовка в тетради…») не несёт ни «доставк», ни «двер», а слабая ось по
# одному слову «двер» даёт **94** лишних строки и `ADR-1220` среди них ВСЁ
# РАВНО НЕТ. Форма, теряющая известного сиблинга, класс не сужает, а ПОДМЕНЯЕТ
# (дословно урок ADR-1074).
#
# Поэтому вторая ось — НЕ слово заголовка, а **правило, которое это семейство
# и ведёт**: каждый его раздел-дверь называет СВОЁ решение канонической
# формулой «до ADR-NNNN её не охранял никто / не охранялась ничем». Источник
# чужой перечню, значит сверка не тавтологична.
#
# Ось отвечает на вопрос «ЗАДАН ли вопрос о членстве», а НЕ «член ли он»:
# приговор каждой двери по-прежнему объявлен в `members`/`non_members` с
# ПРИЧИНОЙ, и ось его не выносит.
FAMILY_RULE_PATH = ".claude/rules/deployment.md"
#: Канонический самоназыв двери в правиле семейства. Форма ОБЪЯВЛЕНА: дверь,
#: названная иначе, этой осью не находится — это ГРАНИЦА ОХВАТА, а не замер
#: пустоты остального, и ошибается она в сторону МЕНЬШЕГО числа дверей, то
#: есть в сторону более слабого контроля. Сказано вслух намеренно.
_FAMILY_DOOR_RE = re.compile(
    r"до\s+`?(ADR-[0-9]{2,4})`?\s+(?:её\s+|его\s+|их\s+)?не\s+охранял")


def family_doors(root: pathlib.Path,
                 rel: str = FAMILY_RULE_PATH,
                 ) -> tuple[list[str], str]:
    """Двери семейства, названные ПРАВИЛОМ: `(номера, причина НЕ ИЗМЕРЕНО)`.

    Три исхода различимы (инв. #17): двери НАЗВАНЫ · правило НЕ ПРОЧИТАНО ·
    ни одного самоназыва в объявленной форме (**fail-CLOSED**: неизвестно,
    называет ли это правило двери вообще, и «ноль дверей» читалось бы как
    «ось чиста»).
    """
    path = root / rel
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [], f"{rel}: {type(exc).__name__}: {exc}"
    except UnicodeDecodeError as exc:
        return [], f"{rel}: не декодируется ({exc})"
    doors = sorted({m.group(1) for m in _FAMILY_DOOR_RE.finditer(text)},
                   key=lambda n: int(n.split("-")[1]))
    if not doors:
        return [], (f"{rel}: ни одного самоназыва двери в объявленной форме "
                    "(«до ADR-NNNN … не охранял») — ось слепа")
    return doors, ""


def family_door_gap(root: pathlib.Path,
                    rows: dict[str, str],
                    decl: dict,
                    *,
                    rel: str = FAMILY_RULE_PATH,
                    ) -> tuple[list[str], list[str], str]:
    """`(приговорённые двери, двери БЕЗ приговора, причина НЕ ИЗМЕРЕНО)`.

    Дверь, которой нет в реестре решений, этой осью не судится: приговор
    выносится СТРОКЕ реестра, а строки нет — это вопрос к реестру, не к
    перечню, и молча считать её приговорённой нельзя. Такие названы отдельно
    причиной НЕ ИЗМЕРЕНО.
    """
    doors, why = family_doors(root, rel)
    if why:
        return [], [], why
    if not rows:
        return [], [], "реестр решений не дал ни одной строки в объявленной форме"
    judged = set(decl.get("members") or {}) | set(decl.get("non_members") or {})
    absent = [d for d in doors if d not in rows]
    known = [d for d in doors if d in rows]
    sentenced = [d for d in known if d in judged]
    unjudged = [d for d in known if d not in judged]
    if absent:
        return sentenced, unjudged, (
            "дверей семейства нет в реестре решений: " + ", ".join(absent)
            + " — приговор выносится СТРОКЕ реестра, а её нет")
    return sentenced, unjudged, ""


# ───────────── РАЗДЕЛ-ДВЕРЬ: о ком формула вообще задала вопрос (ADR-1281) ──
# Ось выше (ADR-1280) спрашивает ФОРМУЛУ: «кого правило назвало дверью словами
# „до ADR-NNNN … не охранял“». Её собственный недобор ИЗМЕРЕН 15.12 на вершине
# `cfc7b38f6`: правило ведёт **16** разделов-дверей, формулой названы **10**, и
# о ШЕСТИ вопрос о членстве не задавался ВООБЩЕ при зелёном «двери семейства
# приговорены все 10». Это ровно дефект ADR-1113/1280 ещё уровнем выше: ответ
# о ФОРМУЛЕ подан как ответ о ПРАВИЛЕ.
#
# **Счёт формулы на этот вопрос не отвечает по построению:** «названы 10» и
# «разделов 10» — РАЗНЫЕ утверждения, и первое было ВЕРНЫМ всё время. Поэтому
# ось спрашивает САМИ РАЗДЕЛЫ, а формулу — у каждого из них по отдельности.
#
# **Опознаётся раздел-дверь ОБЪЯВЛЕНИЕМ, а не прозой тела.** Тело двери
# перечисляет предшественниц («Девять разделов выше: КАЛЕНДАРЬ · …»), и ось по
# всему телу считает ПЕРЕСКАЗ: замер 15.12 — по телу 14 разделов, причём у
# одиннадцатой двери находится и «девятая дверь», то есть номер у такой оси
# неоднозначен. Объявление живёт в ДВУХ местах, и оба — НЕ проза: заголовок
# (12 разделов из 16 несли его и до ADR-1281) либо блок-цитата СРАЗУ ПОД
# заголовком (четыре дописаны этим циклом — там же, где объявляется «решения
# нет»). **Заголовки при этом НЕ ТРОНУТЫ ни байтом:** страж перезаписи
# переименование заголовка от снятия раздела отличить не может и отказал ВЕРНО,
# а ссылки `§ «…»` в докстрингах зовут раздел по ИМЕНИ.
_SECTION_ORDINAL_RE = re.compile(
    r"\b(?:перв|втор|трет|четвёрт|четверт|пят|шест|седьм|восьм|девят|десят|"
    r"одиннадцат|двенадцат|тринадцат|четырнадцат|пятнадцат|шестнадцат|"
    r"семнадцат|восемнадцат|девятнадцат|двадцат)\w*\s+(?:дверь|член)\b",
    re.IGNORECASE)
#: Объявленное «решения у этой двери НЕТ» + ПРИЧИНА после двоеточия. Нужно
#: разделам, написанным ДО практики ADR для этого семейства (календарь и
#: литеральный pid: строки в реестре решений у них нет вовсе — замер 15.12).
#: Без причины объявление не принимается: «нет решения» без причины
#: неотличимо от «забыли дописать формулу».
_NO_DECISION_RE = re.compile(r"решения у этой двери нет\s*:\s*(\S[^\n]*)",
                             re.IGNORECASE)


def _rule_sections(text: str) -> list[tuple[str, str]]:
    """`[(заголовок, тело)]` — та же нарезка, что у `family_door_sections`."""
    heads = [(m.start(), m.end(), m.group(0))
             for m in re.finditer(r"^##+ .*$", text, re.MULTILINE)]
    bounds = [h[0] for h in heads] + [len(text)]
    return [(heads[i][2].strip(), text[heads[i][1]:bounds[i + 1]])
            for i in range(len(heads))]


def _read_rule_text(root: pathlib.Path, rel: str) -> tuple[str, str]:
    """`(текст правила, причина НЕ ИЗМЕРЕНО)` — ЕДИНСТВЕННЫЙ читатель байтов."""
    path = root / rel
    try:
        return path.read_text(encoding="utf-8"), ""
    except OSError as exc:
        return "", f"{rel}: {type(exc).__name__}: {exc}"
    except UnicodeDecodeError as exc:
        return "", f"{rel}: не декодируется ({exc})"


def _leading_quote(body: str) -> str:
    """Блок-цитата СРАЗУ ПОД заголовком — и ничего больше.

    Проза телом объявлением не является: именно она перечисляет
    предшественниц. Поэтому читается ровно первый непустой блок, и только если
    он — цитата (`>`).
    """
    out: list[str] = []
    for line in body.split("\n"):
        stripped = line.strip()
        if not stripped:
            if out:
                break
            continue
        if not stripped.startswith(">"):
            break
        out.append(stripped)
    return "\n".join(out)


def family_door_sections(root: pathlib.Path,
                         rel: str = FAMILY_RULE_PATH,
                         *,
                         text: str | None = None,
                         ) -> tuple[list[tuple[str, str, str]], list[str], str]:
    """`(отчитавшиеся, НЕ отчитавшиеся, причина НЕ ИЗМЕРЕНО)`.

    Отчитавшийся раздел — кортеж `(заголовок, номер решения | "", как
    отчитался)`. Исходы различимы (инв. #17): номер НАЗВАН формулой ·
    объявлено «решения нет» С ПРИЧИНОЙ · раздел НЕ ОТЧИТАЛСЯ (находка) ·
    правило не прочитано либо ни одного раздела-двери в объявленной форме
    (**fail-CLOSED**: «ноль разделов» читалось бы как «ось чиста»).
    """
    # Байты правила читает ОДНА дверь. Вызывающий, уже прочитавший их, передаёт
    # их `text=` — иначе о НЕЧИТАЕМОМ правиле отвечали бы ДВА читателя, и
    # мутация, снявшая причину у первого, получала бы ЧУЖУЮ причину от второго
    # (измерено циклом #1459: мутация «нечитаемое правило молчит» выжила ровно
    # так, и это был избыточный гейт, а не дефект сцены).
    if text is None:
        text, why_read = _read_rule_text(root, rel)
        if why_read:
            return [], [], why_read
    accounted: list[tuple[str, str, str]] = []
    unaccounted: list[str] = []
    for head, body in _rule_sections(text):
        if not (_SECTION_ORDINAL_RE.search(head)
                or _SECTION_ORDINAL_RE.search(_leading_quote(body))):
            continue
        formula = [m.group(1) for m in _FAMILY_DOOR_RE.finditer(body)]
        if formula:
            accounted.append((head, formula[0], "формула"))
            continue
        no_decision = _NO_DECISION_RE.search(body)
        if no_decision:
            accounted.append((head, "", "решения нет: "
                              + no_decision.group(1).strip()))
            continue
        unaccounted.append(head)
    if not accounted and not unaccounted:
        return [], [], (f"{rel}: ни одного раздела-двери в объявленной форме "
                        "(порядковое числительное + «дверь»/«член» в "
                        "ЗАГОЛОВКЕ) — ось слепа")
    return accounted, unaccounted, ""


# ──────── ДВЕРЬ ЖИВЁТ В КОДЕ, А НЕ В ПРАВИЛЕ: четвёртая ось (ADR-1285) ──────
# Три оси выше берут ЗНАМЕНАТЕЛЬ из ПРАВИЛА: заголовок реестра (ADR-1113),
# формулу самоназыва (ADR-1280), сами разделы (ADR-1281). У всех трёх один и
# тот же предел, и он ИЗМЕРЕН 15.12 на вершине `2a94ff3fe`: **дверь доставки
# живёт в КОДЕ**, и правило о ней может не знать ВОВСЕ — тогда ни один вопрос
# о ней не задаётся, а вердикт звучит зелёным.
#
# | ось | ответ на вершине | о чём молчит |
# |---|---|---|
# | формула самоназыва (ADR-1280) | «приговорены все 14» | о двери, которой правило не называет |
# | разделы-двери (ADR-1281) | «отчитались все 16» | о разделе БЕЗ объявления и о двери БЕЗ раздела |
# | гейты, достижимые от `main()` | **14** | — |
# | из них правилом НЕ НАЗВАНЫ | **3** | `enforce_delivery_toolchain` · `enforce_delivery_ci_claim_identity` (ADR-1126, код 21) · `enforce_delivery_order_successor_exists` (ADR-1243, код 24) |
# | раздел ЕСТЬ, объявления НЕТ | **1** | `enforce_delivery_no_prose_placeholder` — заголовок назвал её «семнадцатой ОСЬЮ», а объявление требует «дверь»/«член», и обе прежние оси её НЕ ВИДЯТ |
#
# **Счёт разделов на этот вопрос не отвечает ПО ПОСТРОЕНИЮ** — дословно урок
# ADR-1281 ещё уровнем выше: «разделов 16» и «дверей 14» суть утверждения о
# РАЗНЫХ населениях, и оба были ВЕРНЫ. Поэтому знаменатель берётся у КОДА.
#
# **Перечисляет гейты ЕДИНСТВЕННАЯ дверь — ввезённая** `door_surface`
# (`scripts/delivery_door_probe_census.py`, ADR-1245). Своей копии здесь нет
# намеренно: разойдись она с тем прибором — эта ось пускала бы через себя
# ровно те двери, из-за которых написана (тот же порядок, что у ADR-1060 с
# `board_status_map` и у ADR-1073 с `census_names_from_source`).
DOOR_PROBER_REL = "scripts/delivery_door_probe_census.py"
#: Род находки. Два, и второй НЕ схлопывается в первый: «раздела нет вовсе» и
#: «раздел есть, а объявления не несёт» чинятся РАЗНЫМ действием (написать
#: раздел против дописать объявление), и склей их — починка одного читалась бы
#: как нерешённая у другого.
NO_SECTION = "раздела НЕТ"
SECTION_UNDECLARED = "раздел БЕЗ объявления"


def _import_door_prober(rel: str = DOOR_PROBER_REL):
    """`(модуль | None, причина НЕ ИЗМЕРЕНО)`.

    Прибор берётся из дерева ЗАПУЩЕННОГО файла (ADR-796), а НЕ из дерева
    замера: сцена пробы несёт только правило и CLI, и чтение перечислителя
    оттуда сделало бы ось неизмеримой на любой одноразовой сцене.
    """
    import importlib.util

    tool = pathlib.Path(__file__).resolve().parent.parent / rel
    if not tool.is_file():
        return None, (f"перечислителя дверей нет: {tool} отсутствует — "
                      "знаменатель брать неоткуда")
    try:
        spec = importlib.util.spec_from_file_location("spa_kmlc_door_surface", tool)
        mod = importlib.util.module_from_spec(spec)      # type: ignore[arg-type]
        sys.modules["spa_kmlc_door_surface"] = mod
        spec.loader.exec_module(mod)                     # type: ignore[union-attr]
    except BaseException as exc:  # noqa: BLE001 — причина обязана быть названа
        return None, (f"перечислитель дверей не импортируется: "
                      f"{type(exc).__name__}: {exc}")
    if not hasattr(mod, "door_surface"):
        return None, (f"у {rel} нет двери `door_surface` — перечисление гейтов "
                      "не проведено вовсе")
    return mod, ""


def doors_without_a_section(root: pathlib.Path,
                            rel: str = FAMILY_RULE_PATH,
                            *,
                            clis: Sequence[str] | None = None,
                            prefixes: tuple[str, ...] | None = None,
                            ) -> tuple[list[tuple[str, str]],
                                       list[tuple[str, str, str]], str, str]:
    """`(названные, находки, причина НЕ ИЗМЕРЕНО, причина «судить нечего»)`.

    Названная дверь — `(имя, заголовок раздела)`. Находка —
    `(имя, род, подробность)`, род ∈ `NO_SECTION` / `SECTION_UNDECLARED`.

    **Исходов ЧЕТЫРЕ, и четвёртый не схлопывается в третий** (инв. #17):
    названы ВСЕ · находки НАЗВАНЫ ПОИМЁННО · **НЕ ИЗМЕРЕНО** с причиной
    (перечислителя нет либо он не ввозится · правило не прочитано · ни одного
    гейта в поверхности при живом CLI — **fail-CLOSED**: «ноль дверей»
    читалось бы как «ось чиста», а это ровно тот зелёный, против которого ось
    написана) · **СУДИТЬ НЕЧЕГО** — в дереве замера нет НИ ОДНОГО CLI
    доставки, то есть у вопроса нет ПРЕДМЕТА. Последнее есть измеренный ноль
    ПОВЕРХНОСТИ, а не несработавшая мера, и кода возврата он не держит: иначе
    любая одноразовая сцена соседней оси получала бы «не измерено» от чужого
    вопроса.

    Дверь судится ПО ИМЕНИ, найденному в ТЕЛЕ раздела, а не по порядковому
    числительному: имя гейта однозначно, а числительные правила с порядком
    рождения дверей УЖЕ разошлись (ADR-1126 назвала себя «14-й дверью», а
    заголовок «четырнадцатая дверь» носит раздел ADR-1200).
    """
    prober, why = _import_door_prober()
    if why:
        return [], [], why, ""
    names = tuple(clis) if clis else tuple(prober.DEFAULT_CLIS)
    pref = prefixes if prefixes else tuple(prober.DEFAULT_DOOR_PREFIXES)
    cli_paths = [root / n for n in names]
    present = [p for p in cli_paths if p.is_file()]
    if not present:
        return [], [], "", (f"ни одного CLI доставки в дереве замера "
                            f"({', '.join(names)}) — у вопроса нет ПРЕДМЕТА, "
                            "и это ИЗМЕРЕННЫЙ ноль поверхности, а не "
                            "несработавшая мера")
    text, read_why = _read_rule_text(root, rel)
    if read_why:
        return [], [], read_why, ""
    surface = prober.door_surface(present, pref)
    doors = sorted(surface.get("doors") or {})
    if not doors:
        return [], [], (f"{rel}: перечислитель не нашёл НИ ОДНОГО гейта, "
                        f"достижимого от `main()` (CLI: "
                        f"{', '.join(p.name for p in present)}) — ось слепа"), ""
    accounted, _unaccounted, why_sec = family_door_sections(root, rel, text=text)
    if why_sec:
        return [], [], why_sec, ""
    declared_heads = {head for head, _num, _how in accounted}
    sections = _rule_sections(text)
    named: list[tuple[str, str]] = []
    findings: list[tuple[str, str, str]] = []
    for door in doors:
        naming = [head for head, body in sections
                  if re.search(rf"\b{re.escape(door)}\b", body)]
        if not naming:
            findings.append((door, NO_SECTION,
                             "ни один раздел правила не называет её по имени"))
            continue
        if not any(head in declared_heads for head in naming):
            findings.append((door, SECTION_UNDECLARED,
                             "называет её " + "; ".join(naming)))
            continue
        named.append((door, next(h for h in naming if h in declared_heads)))
    return named, findings, "", ""


# ─────────────────────────── поверхность: роль вхождения ────────────────────
def _is_closed_string_collection(node: ast.AST) -> int | None:
    """Число элементов, если узел — ЗАКРЫТЫЙ литерал строк; иначе `None`."""
    if isinstance(node, ast.Dict):
        keys = node.keys
        if keys and all(isinstance(k, ast.Constant) and isinstance(k.value, str)
                        for k in keys):
            return len(keys)
        return None
    if isinstance(node, (ast.Set, ast.List, ast.Tuple)):
        elts = node.elts
        if elts and all(isinstance(e, ast.Constant) and isinstance(e.value, str)
                        for e in elts):
            return len(elts)
        return None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in {"frozenset", "set", "dict", "tuple", "list"} \
            and len(node.args) == 1:
        return _is_closed_string_collection(node.args[0])
    return None


def _root_name(node: ast.AST) -> str | None:
    """Имя, от которого берётся значение: `NAME`, `NAME.items()`, `set(NAME)`."""
    seen = 0
    while seen < 4:
        seen += 1
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            node = node.value
            continue
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr in {
                    "items", "keys", "values"}:
                node = node.func.value
                continue
            if isinstance(node.func, ast.Name) and node.func.id in {
                    "set", "frozenset", "list", "tuple", "sorted"} and node.args:
                node = node.args[0]
                continue
        return None
    return None


def _computed(node: ast.AST, names: set[str]) -> bool:
    """Второй операнд ВЫЧИСЛЕН, а не является другим закрытым литералом."""
    if _is_closed_string_collection(node) is not None:
        return False
    root = _root_name(node)
    if root is not None and root in names:
        return False
    return True


def comparison_sites(tree: ast.AST, name: str, closed_names: set[str],
                     ) -> list[tuple[str, ast.expr | None]]:
    """Пары «голос за роль · ВТОРОЙ ОПЕРАНД сверки» для имени `name`.

    ЕДИНСТВЕННАЯ дверь к сверкам, и у неё ДВА потребителя: роль вхождения
    (`classify_role`) и провенанс источника полноты (`measure_sources`). Своя
    копия обхода у второго означала бы, что половины судят о РАЗНЫХ наборах
    сверок, а счётчики при этом складываются — то есть расходились бы молча.
    Второй операнд у голоса `allowlist` отсутствует (`None`): там перечень сам
    является правой стороной, и спрашивать его провенанс не о чем.
    """
    sites: list[tuple[str, ast.expr | None]] = []

    for node in ast.walk(tree):
        # NAME - computed  /  computed - NAME
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
            left, right = _root_name(node.left), _root_name(node.right)
            if left == name:
                sites.append((POSITIVE_CONTROL if _computed(node.right, closed_names)
                              else UNRESOLVED_ROLE, node.right))
            elif right == name:
                sites.append((ALLOWLIST if _computed(node.left, closed_names)
                              else UNRESOLVED_ROLE, node.left))

        # for k in NAME: ... k not in computed     (включая comprehension)
        gens: list[ast.comprehension] = []
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp,
                             ast.GeneratorExp)):
            gens = list(node.generators)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            gens = [ast.comprehension(target=node.target, iter=node.iter,
                                      ifs=_tests_in(node), is_async=0)]
        for gen in gens:
            if _root_name(gen.iter) != name:
                continue
            bound = _bound_names(gen.target)
            for test in gen.ifs:
                for cmp_node in ast.walk(test):
                    if not isinstance(cmp_node, ast.Compare):
                        continue
                    for op, comparator in zip(cmp_node.ops, cmp_node.comparators):
                        if not isinstance(op, (ast.In, ast.NotIn)):
                            continue
                        if _root_name(cmp_node.left) in bound:
                            sites.append(
                                (POSITIVE_CONTROL if _computed(comparator, closed_names)
                                 else UNRESOLVED_ROLE, comparator))

        # x not in NAME  — предмет обязан быть внутри перечня (белый список)
        if isinstance(node, ast.Compare):
            for op, comparator in zip(node.ops, node.comparators):
                if isinstance(op, (ast.In, ast.NotIn)) \
                        and _root_name(comparator) == name \
                        and _root_name(node.left) != name:
                    sites.append((ALLOWLIST, None))

    return sites


def classify_role_direct(tree: ast.AST, name: str,
                         closed_names: set[str]) -> str:
    """Роль по сверке, стоящей РЯДОМ С ИМЕНЕМ — без хопа.

    Это та мерка, какой `classify_role` была до ADR-1289, и она остаётся
    отдельной дверью НАРОЧНО: перепись населения формы
    (`scripts/role_one_hop_census.py`) обязана спрашивать прямую роль, иначе
    её предмет схлопнулся бы в ноль ПО ПОСТРОЕНИЮ — она мерила бы собственную
    починку, а не класс.
    """
    votes = {vote for vote, _ in comparison_sites(tree, name, closed_names)}
    for role in (POSITIVE_CONTROL, UNRESOLVED_ROLE, ALLOWLIST):
        if role in votes:
            return role
    return NO_COMPARISON


#: Сосед, у которого живёт ЕДИНСТВЕННАЯ дверь восстановления роли за один хоп.
#: Направление ввоза здесь ОБРАТНОЕ переписи (она ввозит разбор сверок отсюда),
#: и копии ни у одной из сторон нет: разойдись они — мерка ходила бы за ОДНОЙ
#: формой, а перепись мерила население ДРУГОЙ.
HOP_DOOR_REL = "scripts/role_one_hop_census.py"
_HOP_DOOR: tuple[object | None, str] | None = None


def hop_door(rel: str = HOP_DOOR_REL) -> tuple[object | None, str]:
    """`(модуль | None, причина НЕ ИЗМЕРЕНО)` — дверь разбора ОДНОГО хопа.

    Берётся из дерева ЗАПУЩЕННОГО файла (ADR-796), а НЕ из дерева замера:
    одноразовая сцена несёт предмет, а не инструмент. Двери нет ⇒ роли за хоп
    НЕ ИЗМЕРЕНЫ, и это НАЗЫВАЕТСЯ вслух; роль при этом остаётся прямой
    (fail-CLOSED — выдумать её было бы хуже, чем не измерить).
    """
    global _HOP_DOOR
    if _HOP_DOOR is not None:
        return _HOP_DOOR
    import importlib.util

    tool = pathlib.Path(__file__).resolve().parent.parent / rel
    if not tool.is_file():
        _HOP_DOOR = (None, f"двери разбора хопа нет: {tool} отсутствует")
        return _HOP_DOOR
    try:
        spec = importlib.util.spec_from_file_location("spa_kmlc_hop_door", tool)
        mod = importlib.util.module_from_spec(spec)       # type: ignore[arg-type]
        sys.modules["spa_kmlc_hop_door"] = mod
        spec.loader.exec_module(mod)                      # type: ignore[union-attr]
    except BaseException as exc:  # noqa: BLE001 — причина обязана быть названа
        _HOP_DOOR = (None, f"дверь разбора хопа не импортируется: "
                           f"{type(exc).__name__}: {exc}")
        return _HOP_DOOR
    if not hasattr(mod, "restore_role"):
        _HOP_DOOR = (None, f"у {rel} нет двери `restore_role` — разбор хопа "
                           "брать неоткуда")
        return _HOP_DOOR
    _HOP_DOOR = (mod, "")
    return _HOP_DOOR


def _direct_view() -> types.SimpleNamespace:
    """Вид ЭТОГО модуля, в котором `classify_role` хопа НЕ делает.

    Именно он передаётся двери хопа: получи она мерку, ходящую за хопом, —
    вышла бы бесконечная рекурсия. Шкала ролей при этом остаётся ОДНА, здешняя.
    """
    return types.SimpleNamespace(
        comparison_sites=comparison_sites,
        classify_role=classify_role_direct,
        classify_role_direct=classify_role_direct,
        POSITIVE_CONTROL=POSITIVE_CONTROL,
        UNRESOLVED_ROLE=UNRESOLVED_ROLE,
        ALLOWLIST=ALLOWLIST,
        NO_COMPARISON=NO_COMPARISON,
    )


def classify_role(tree: ast.AST, name: str, closed_names: set[str], *,
                  follow_hop: bool = True) -> str:
    """Роль вхождения имени `name` — по НАПРАВЛЕНИЮ сверки, включая ОДИН ХОП.

    До ADR-1289 спрашивалась только сверка РЯДОМ С ИМЕНЕМ, и перечень, чья
    сверка уехала за один хоп (связан с локальным псевдонимом либо передан
    аргументом в функцию того же модуля), получал `no_comparison` — то есть
    МОЛЧА покидал поверхность класса, который этот же прибор и мерит. Население
    формы ИЗМЕРЕНО ADR-1288 (предмет 23 поимённо при вилке 23 … 535), и только
    после замера сторожа учат ходить дальше
    (`.claude/rules/deployment.md` § девятая дверь, п. 3).

    `follow_hop=False` возвращает прямую мерку дословно — она нужна тому, кто
    мерит САМУ форму, а не судит роль.
    """
    direct = classify_role_direct(tree, name, closed_names)
    if direct != NO_COMPARISON or not follow_hop:
        return direct
    door, _why = hop_door()
    if door is None:
        return direct
    restored = door.restore_role(_direct_view(), tree, name, set(closed_names))
    return restored.role if restored.role is not None else direct


def _tests_in(node: ast.For | ast.AsyncFor) -> list[ast.expr]:
    """Условия `if` в теле цикла — тот же смысл, что `ifs` у comprehension."""
    return [stmt.test for stmt in ast.walk(node) if isinstance(stmt, ast.If)]


def _bound_names(target: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(target) if isinstance(n, ast.Name)}


# ───────── провенанс ВТОРОГО ОПЕРАНДА: есть ли внешний источник ВООБЩЕ ──────
# Замер ADR-1114 назвал ФОРМУ класса (157 перечней) и честно сказал, что реестр
# решений об их полноте ответить НЕ МОЖЕТ: ни одного ADR в элементах нет. Заказ
# G1089 п. 2 запретил выдумывать им мерку до того, как задан предыдущий вопрос:
# **есть ли у такого перечня внешний источник полноты ВООБЩЕ.** У «обязательных
# полей отчёта» им был бы КОНТРАКТ артефакта, а не реестр; у списка слов-маркеров
# его нет вовсе, и объявить такой перечень «неполным» значило бы родить находку,
# которой в мире нет.
#
# Вопрос измерим: внешний источник живёт там, откуда берётся ВТОРОЙ ОПЕРАНД
# сверки. Поэтому мерится ПРОВЕНАНС операнда, а НЕ имя константы — искать по
# словам `REQUIRED`/`FIELDS`/`MARKERS` значило бы повторить дословно урок
# ADR-1074 (`ast.walk` вместо каталога) и ADR-1096 (белый список имён).
EXTERNAL_READ = "external_read"      # операнд ЧИТАЕТСЯ извне модуля (файл, каталог, процесс)
IMPORTED = "imported"                # операнд ВВЕЗЁН из другого модуля
PARAMETER = "parameter"              # операнд — ПАРАМЕТР: источник есть КОНТРАКТ зовущего
MODULE_LOCAL = "module_local"        # операнд собран в этом же модуле
HAYSTACK = "haystack"                # операнд — СТРОКА: полнота НЕ ОПРЕДЕЛЕНА как вопрос
SEVERAL = "several"                  # привязок несколько и они РАЗНЫЕ
PROV_UNRESOLVED = "prov_unresolved"  # не разобрано
PROVENANCES: tuple[str, ...] = (EXTERNAL_READ, IMPORTED, PARAMETER, MODULE_LOCAL,
                                HAYSTACK, SEVERAL, PROV_UNRESOLVED)

#: операнд приходит ИЗВНЕ модуля. Это КАНДИДАТ, а НЕ вердикт «источник есть»:
#: признак НЕОБХОДИМ, но НЕ ДОСТАТОЧЕН, и замер это показал. Из 10 кандидатов
#: ручной приговор подтвердил ДВА: у остальных прочитанное извне есть СТОГ —
#: один экземпляр артефакта либо текст, в котором ищут элементы перечня, — а
#: один экземпляр полного набора не определяет. Объявить все 10 «источник есть»
#: значило бы пригласить мерку туда, где её не определить: первая редакция так и
#: сделала, и ошибка шла в сторону НАХОДКИ.
OPERAND_FROM_OUTSIDE: frozenset[str] = frozenset({EXTERNAL_READ, IMPORTED})
#: вопрос «полон ли» не определён вовсе ⇒ это НЕ находка и мерки не требует
NO_QUESTION: frozenset[str] = frozenset({HAYSTACK})

#: двери НАРУЖУ модуля. Имя двери ПЕЧАТАЕТСЯ в подробности, чтобы «внешний»
#: не приходилось принимать на слово.
_READ_DOORS: frozenset[str] = frozenset({
    "read_text", "read_bytes", "readlines", "readline", "load", "loads",
    "open", "glob", "rglob", "iterdir", "listdir", "walk", "scandir",
    "check_output", "run", "getenv", "environ", "parse_file",
})
#: сборка СТРОКИ: у строки нет элементов, поэтому «полнота» к ней не применима
_STR_BUILDERS: frozenset[str] = frozenset({"join", "lower", "upper", "format",
                                           "strip", "casefold", "read_text"})


CONFIRMED = "ПОДТВЕРЖДЁН"
REJECTED = "ОТКЛОНЁН"

#: Приговор КАЖДОМУ кандидату (операнд приходит извне модуля). Устроен так же,
#: как объявление источника полноты у соседней половины: кандидатов производит
#: ПРИБОР, а приговор выносит человек — значит выросший и НЕ ПРИГОВОРЁННЫЙ
#: кандидат есть НАХОДКА, а не молчание, и устаревший приговор тоже называется.
#: Это и есть ответ на собственный класс: перечень спрашивает о своей полноте у
#: внешнего источника (замера), а не у себя.
ADJUDICATED: dict[str, tuple[str, str]] = {
    "scripts/cartographer/brief.py::REQUIRED_DIFF_KEYS": (
        CONFIRMED,
        "писатель diff.json объявляет СВОЙ контракт `diff_mod.DIFF_SCHEMA`, и он "
        "сверяется двумя строками выше: источник полноты есть ПРОИЗВОДИТЕЛЬ"),
    "spa_core/tests/test_site_snapshot_view_shape.py::NOT_IN_VIEW": (
        CONFIRMED,
        "живой снимок — власть над тем, какие пути существуют; объявленное "
        "исключение, которого в снимке нет, названо УСТАРЕВШИМ"),
    "scripts/cartographer/brief.py::REACHING_MODULES": (
        REJECTED,
        "`sys.modules` — СТОГ (что случилось загрузиться), а не власть над тем, "
        "какие модули считаются тянущимися наружу"),
    "scripts/cartographer/portal.py::REACHING_MODULES": (
        REJECTED, "то же, что у соседа: `sys.modules` есть стог, а не источник"),
    "spa_core/monitoring/card_acceptance.py::_LPC_OFFICE_ANCHORS": (
        REJECTED,
        "якоря ищутся ПОДСТРОКОЙ в исходнике чужого модуля: текст есть стог, "
        "полнота набора якорей им не определяется"),
    "spa_core/monitoring/rule_second_copy_census.py::FRESHNESS_STAMPS": (
        REJECTED,
        "один документ несёт те отметки, какие несёт; набор ВСЕХ имён отметок "
        "одним экземпляром не определяется"),
    "spa_core/monitoring/slo_keepability.py::ATTRIBUTION_CODE_KEYS": (
        REJECTED, "то же: ключи ОДНОГО прочитанного документа — экземпляр, не контракт"),
    "spa_core/monitoring/slo_keepability.py::DOMAIN_DATE_KEYS": (
        REJECTED, "то же: ключи ОДНОГО прочитанного документа — экземпляр, не контракт"),
    "spa_core/tests/_framework_entry.py::DECLARATION": (
        REJECTED,
        "ввезённый `fates.SILENCING_FATES` — власть над ЗНАЧЕНИЕМ поля `fate`, "
        "а не над составом объявленных родов входа"),
    "spa_core/tests/test_digest_wrapper_honest_exit.py::WRAPPERS": (
        REJECTED,
        "имя обёртки ищется ПОДСТРОКОЙ в прочитанном тексте: стог, не контракт"),
    # Приговор вынесен 15.12 (цикл #1451): кандидат пришёл на поверхность и
    # двое суток стоял БЕЗ приговора, краснив `main`. Он и есть тот самый
    # положительный контроль, ради которого перечень спрашивает о своей
    # полноте, — и ответ на него ИЗМЕРЕН, а не выведен из имени константы.
    "scripts/edge_track_validity_budgeted.py::FIXTURE_BOOKS": (
        REJECTED,
        "ввезённый `fx._SPEC` — КАТАЛОГ существующих фикстур, а не власть над "
        "тем, какие книги образуют запасную панель. ИЗМЕРЕНО: `_SPEC` несёт 6 "
        "ключей, `FIXTURE_BOOKS` — 5, и шестой (`thin_new`) сам объявляет себя "
        "вырожденной фикстурой («only 6 forward days. Must read "
        "INSUFFICIENT_DATA, not a Sharpe») — книгой панели он не является. "
        "Новый ключ в `_SPEC` в эту панель не входит по построению, поэтому "
        "полноту перечня каталог не определяет"),
}


#: РОДЫ находки приговора — ТРИ, и схлопывать их друг в друга нельзя: каждый
#: чинится ДРУГИМ действием. «Без приговора» ⇒ вынести приговор · «приговор
#: устарел» ⇒ снять строку · «приговор без причины» ⇒ дописать причину. Слей
#: их — и починка одного читалась бы как нерешённость другого (урок ADR-1220 п. 5
#: о третьем роде, который не схлопывается во второй).
UNSENTENCED = "БЕЗ ПРИГОВОРА"
SENTENCE_STALE = "ПРИГОВОР УСТАРЕЛ"
SENTENCE_WITHOUT_REASON = "ПРИГОВОР БЕЗ ПРИЧИНЫ"
SENTENCING_GENERA: tuple[str, ...] = (UNSENTENCED, SENTENCE_STALE,
                                      SENTENCE_WITHOUT_REASON)


class Sentencing:
    """Ответ ЕДИНСТВЕННОЙ двери о приговорах кандидатам поверхности.

    Исходы РАЗЛИЧИМЫ (инв. #17): измерено · измерено и находок НОЛЬ ·
    **судить нечего** (ни одного кандидата) · **НЕ ИЗМЕРЕНО** с названной
    причиной. Четвёртый от третьего отделён намеренно: дерево без единого
    кандидата предмета не имеет, а нечитаемый приговор — это незнание, и
    выдать одно за другое значило бы объявить чистым то, чего не мерили.
    """

    __slots__ = ("candidates", "confirmed", "rejected", "unsentenced", "stale",
                 "without_reason", "unmeasured")

    def __init__(self, candidates: list[str], confirmed: list[str],
                 rejected: list[str], unsentenced: list[str], stale: list[str],
                 without_reason: list[str], unmeasured: list[str]) -> None:
        self.candidates, self.confirmed, self.rejected = candidates, confirmed, rejected
        self.unsentenced, self.stale = unsentenced, stale
        self.without_reason, self.unmeasured = without_reason, unmeasured

    @property
    def measured(self) -> bool:
        """Причины НЕТ ⇒ ответ дан. Пустой список находок сам по себе ответом не является."""
        return not self.unmeasured

    @property
    def no_subject(self) -> bool:
        """Судить нечего: кандидатов нет ВООБЩЕ, и это ЗАМЕР, а не «чисто»."""
        return self.measured and not self.candidates

    @property
    def findings(self) -> list[tuple[str, str]]:
        """``(род, ключ)`` по ВСЕМ трём родам — перечень родов берётся из
        ``SENTENCING_GENERA``, а не набирается здесь второй раз."""
        by_genus = {UNSENTENCED: self.unsentenced,
                    SENTENCE_STALE: self.stale,
                    SENTENCE_WITHOUT_REASON: self.without_reason}
        return [(genus, key) for genus in SENTENCING_GENERA
                for key in by_genus[genus]]


def _sentence_pair(sentence) -> tuple | None:
    """Пара «вердикт, причина» либо ``None`` — форму спрашивают ТИПОМ, не индексом.

    Строка индексируется, поэтому `sentence[0]` на ней ВЕРНЁТ БУКВУ, и причина
    отказа вышла бы ЛОЖНОЙ: вердикт честен («не измерено»), а названная при нём
    причина — «вердикт `'н'` не из объявленных» — выдумана. Дефект нашла
    собственная проба этой двери, а не чтение глазами.
    """
    if isinstance(sentence, (str, bytes)) or not isinstance(sentence,
                                                            (tuple, list)):
        return None
    if len(sentence) < 2:
        return None
    return sentence[0], sentence[1]


def surface_sentencing(verdicts, adjudicated: dict | None = None) -> Sentencing:
    """ЕДИНСТВЕННАЯ дверь вопроса «приговорён ли КАЖДЫЙ кандидат поверхности».

    До ADR-1287 этот вопрос задавали ТРИ читателя СВОИМИ копиями, и ответы у
    них РАСХОДИЛИСЬ — замер 16.12 на настоящих байтах вершины ``d192c9f61``:

    | читатель | устаревший приговор | приговор без причины |
    |---|---|---|
    | человеческий рендер ``--sources`` | НАЗВАН, код 1 | **молчит** |
    | машинная половина ``--json --sources`` | **ключа нет ВОВСЕ** | **молчит** |
    | сторож ``test_..._every_candidate_sentenced`` | красный | красный |

    Слепее всех оказалась ровно та половина, которую читает прибор, — дословно
    класс «мера отвечает на СВОЙ вопрос, а не на нужный».

    Приговоры — ВХОД (``adjudicated``), умолчание ``ADJUDICATED``: без этого
    положительный контроль пришлось бы ставить подменой модульного атрибута,
    то есть дверью, пережившей бы сцену (ADR-1075, двенадцатая дверь).
    """
    sentences = ADJUDICATED if adjudicated is None else adjudicated
    if not isinstance(sentences, dict):
        return Sentencing([], [], [], [], [], [], [
            f"приговоры не словарь: {type(sentences).__name__}"])
    unmeasured: list[str] = []
    keys: set[str] = set()
    try:
        items = list(verdicts)
    except TypeError as exc:
        return Sentencing([], [], [], [], [], [], [
            f"кандидаты не перечислимы: {type(exc).__name__}: {exc}"])
    for v in items:
        try:
            key = f"{v.path}::{v.name}"
            provenance = v.provenance
        except AttributeError as exc:
            unmeasured.append(f"запись кандидата без поля: {exc}")
            continue
        if provenance in OPERAND_FROM_OUTSIDE:
            keys.add(key)
    confirmed, rejected, without_reason = [], [], []
    for key in sorted(keys & set(sentences)):
        sentence = sentences[key]
        pair = _sentence_pair(sentence)
        if pair is None:
            unmeasured.append(f"{key}: приговор не пара «вердикт, причина»: "
                              f"{sentence!r}")
            continue
        verdict, why = pair
        if not isinstance(why, str) or not why.strip():
            without_reason.append(key)
        if verdict == CONFIRMED:
            confirmed.append(key)
        elif verdict == REJECTED:
            rejected.append(key)
        else:
            unmeasured.append(f"{key}: вердикт `{verdict!r}` не из объявленных "
                              f"({CONFIRMED!r}, {REJECTED!r})")
    # Приговор БЕЗ ПРИЧИНЫ спрашивается и у тех, чей кандидат УЖЕ УШЁЛ: иначе
    # устаревшая строка без причины прошла бы молча оба рода сразу.
    for key in sorted(set(sentences) - keys):
        pair = _sentence_pair(sentences[key])
        if pair is None:
            unmeasured.append(f"{key}: приговор не пара «вердикт, причина»: "
                              f"{sentences[key]!r}")
            continue
        why = pair[1]
        if not isinstance(why, str) or not why.strip():
            without_reason.append(key)
    return Sentencing(sorted(keys), confirmed, rejected,
                      sorted(keys - set(sentences)),
                      sorted(set(sentences) - keys),
                      sorted(without_reason), unmeasured)


def _parents(tree: ast.AST) -> dict[int, ast.AST]:
    """Карта «узел → родитель» (по `id`): нужна, чтобы найти объемлющую функцию."""
    out: dict[int, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            out[id(child)] = parent
    return out


def _enclosing_function(node: ast.AST, parents: dict[int, ast.AST]):
    """Ближайшая объемлющая функция узла, либо `None` — узел на уровне модуля."""
    cur = parents.get(id(node))
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return cur
        cur = parents.get(id(cur))
    return None


def _read_door_in(node: ast.AST) -> str | None:
    """Имя двери наружу, если узел её зовёт; иначе `None`."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            func = sub.func
            if isinstance(func, ast.Attribute) and func.attr in _READ_DOORS:
                return func.attr
            if isinstance(func, ast.Name) and func.id in _READ_DOORS:
                return func.id
    return None


def _is_string_build(node: ast.AST) -> bool:
    """Узел даёт СТРОКУ: f-строка, строковый литерал, `sep.join(...)`, `.lower()`."""
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return _is_string_build(node.left) or _is_string_build(node.right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
            and node.func.attr in _STR_BUILDERS:
        # `"x".join(...)` и `s.lower()` — строка; `path.read_text()` тоже строка,
        # но у неё ЕСТЬ внешний источник, и он сильнее: решает вызывающий код.
        #
        # ⚠️ Оговорка ИЗМЕРЕНА (#1261, мутация M17): этот `!= "read_text"` в
        # решающем пути НЕДОСТИЖИМ, и мутант «вернуть True» ЭКВИВАЛЕНТЕН —
        # вердикт не меняется НИ У ОДНОГО из 158 перечней живого дерева. Причина
        # в ПОРЯДКЕ вопросов у `operand_provenance`: дверь наружу по привязке
        # спрашивается ДО сборки строки, а `read_text` сама есть дверь наружу,
        # поэтому до этой строки такой случай не доходит. Оговорка оставлена
        # защитой на случай смены порядка и сторожем НЕ считается.
        return node.func.attr != "read_text"
    return False


def _imported_names(tree: ast.AST) -> set[str]:
    """Имена, привязанные `import` на любом уровне модуля."""
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                out.add(alias.asname or alias.name.split(".")[0])
    return out


def _assignments_to(name: str, scope: ast.AST) -> list[ast.expr]:
    """Правые части всех привязок имени `name` внутри области `scope`."""
    out: list[ast.expr] = []
    for node in ast.walk(scope):
        if isinstance(node, ast.Assign) and node.value is not None:
            if any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
                out.append(node.value)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            if isinstance(node.target, ast.Name) and node.target.id == name:
                out.append(node.value)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            if name in _bound_names(node.target):
                out.append(node.iter)
        elif isinstance(node, ast.withitem) and node.optional_vars is not None:
            if name in _bound_names(node.optional_vars):
                out.append(node.context_expr)
    return out


def _params_of(func) -> set[str]:
    a = func.args
    names = {p.arg for p in (*a.posonlyargs, *a.args, *a.kwonlyargs)}
    for extra in (a.vararg, a.kwarg):
        if extra is not None:
            names.add(extra.arg)
    return names


def operand_provenance(operand: ast.expr, tree: ast.AST,
                       parents: dict[int, ast.AST],
                       imported: set[str]) -> tuple[str, str]:
    """Провенанс второго операнда: ведро + ПОДРОБНОСТЬ, которой его можно поверить.

    Порядок вопросов не произволен. Сперва спрашивается сам операнд: дверь
    наружу в НЁМ сильнее любой привязки (`NAME - set(json.load(f))` внешний,
    как бы ни звалось промежуточное имя). Только потом разбирается имя.
    """
    door = _read_door_in(operand)
    if door is not None:
        return EXTERNAL_READ, f"дверь наружу в самом операнде: {door}()"

    root = _root_name(operand)
    if root is None:
        return PROV_UNRESOLVED, "корневое имя операнда не разобрано"
    if root in imported:
        return IMPORTED, f"имя `{root}` ввезено import-ом"

    func = _enclosing_function(operand, parents)
    if func is not None:
        if root in _params_of(func):
            return PARAMETER, (f"`{root}` — параметр `{func.name}()`: источник "
                               f"полноты есть КОНТРАКТ зовущего, а не этот модуль")
        local = _assignments_to(root, func)
        if local:
            for rhs in local:
                inner = _read_door_in(rhs)
                if inner is not None:
                    return EXTERNAL_READ, (f"`{root}` привязан в `{func.name}()` "
                                           f"через {inner}()")
            if all(_is_string_build(rhs) for rhs in local):
                return HAYSTACK, (f"`{root}` в `{func.name}()` — СТРОКА: у строки "
                                  f"нет элементов, «полнота» к ней не применима")
            for rhs in local:
                nested = _root_name(rhs)
                if nested is not None and nested in imported:
                    return IMPORTED, f"`{root}` взят от ввезённого `{nested}`"
            return MODULE_LOCAL, f"`{root}` собран внутри `{func.name}()`"

    at_module = _assignments_to(root, tree)
    if at_module:
        for rhs in at_module:
            inner = _read_door_in(rhs)
            if inner is not None:
                return EXTERNAL_READ, f"`{root}` на уровне модуля через {inner}()"
        return MODULE_LOCAL, f"`{root}` — имя уровня модуля"
    return PROV_UNRESOLVED, f"привязка имени `{root}` не найдена в разобранной области"


class SourceVerdict:
    __slots__ = ("path", "name", "entries", "provenance", "detail", "sites")

    def __init__(self, path: str, name: str, entries: int, provenance: str,
                 detail: str, sites: int) -> None:
        self.path, self.name, self.entries = path, name, entries
        self.provenance, self.detail, self.sites = provenance, detail, sites


def _hop_operands(tree: ast.AST, name: str,
                  closed: set[str]) -> list[ast.expr]:
    """Операнды положительного контроля, найденные ЗА ОДИН ХОП (ADR-1289).

    Двери нет ⇒ пустой список: это «не измерено», и вызывающий доложит его
    своей причиной — выдумывать операнд было бы хуже (инв. #17).
    """
    door, _why = hop_door()
    if door is None:
        return []
    hop = door.restore_role(_direct_view(), tree, name, closed)
    # Гейта «роль не положительный контроль ⇒ операндов нет» здесь НЕТ, и это
    # ЗАМЕР, а не недосмотр: `_vote_role` предпочитает `positive_control` первым,
    # значит роль, НЕ равная ему, означает, что ни один сайт за него не голосовал,
    # и фильтр ниже и так пуст. Равенство ИЗМЕРЕНО на шести сценах (обе формы
    # хопа × оба направления сверки, «хопа нет», «хоп не разобран») — нарушений
    # ноль. Два избыточных гейта на одно утверждение означают, что мутация
    # ЛЮБОГО из них выживает, то есть мутационный счёт молча врёт.
    return [op for vote, op in hop.sites
            if vote == POSITIVE_CONTROL and op is not None]


def measure_sources(root: pathlib.Path, entries: list["Entry"],
                    ) -> tuple[list[SourceVerdict], list[str]]:
    """Провенанс источника полноты у перечней ФОРМЫ. Второе — причины НЕ ИЗМЕРЕНО.

    Поверхность — РОВНО форма (`positive_control` без объявленного источника):
    спрашивать провенанс у белого списка значило бы мерить другой класс, а у
    объявившего источник он уже назван и сверяется половиной `--verdict`.
    """
    form = [e for e in entries if e.role == POSITIVE_CONTROL and not e.declares]
    by_file: dict[str, list[Entry]] = {}
    for e in form:
        by_file.setdefault(e.path, []).append(e)

    out: list[SourceVerdict] = []
    unmeasured: list[str] = []
    for rel, group in sorted(by_file.items()):
        try:
            tree = ast.parse((root / rel).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
            unmeasured.append(f"{rel}: {type(exc).__name__}: {exc}")
            continue
        closed = {e.name for e in group}
        for stmt in tree.body:
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and stmt.value is not None:
                targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                # Порог MIN_ENTRIES обязан быть ТОТ ЖЕ, что у `measure_surface`.
                # Без него `closed` здесь ШИРЕ, `_computed()` чаще отвечает
                # «не вычислен», и роль не воспроизводится: первая редакция так
                # потеряла 3 перечня из 157 и доложила их как НЕ ИЗМЕРЕНО.
                n = _is_closed_string_collection(stmt.value)
                if n is not None and n >= MIN_ENTRIES:
                    closed.update(t.id for t in targets if isinstance(t, ast.Name))
        parents = _parents(tree)
        imported = _imported_names(tree)
        for e in group:
            operands = [op for vote, op in comparison_sites(tree, e.name, closed)
                        if vote == POSITIVE_CONTROL and op is not None]
            if not operands:
                # Роль могла быть восстановлена ЗА ОДИН ХОП (ADR-1289) — тогда
                # операнд живёт в теле вызванной функции или в области
                # псевдонима, а не рядом с именем. Спроси сюда только прямую
                # дверь — и третья половина доложила бы «сверка не
                # воспроизведена» о перечне, чью роль ПЕРВАЯ половина только что
                # измерила, то есть «не измерено» у ИЗМЕРЕННОГО. Узлы берутся
                # ТОЙ ЖЕ дверью `restore_role`, своего обхода здесь нет.
                operands = _hop_operands(tree, e.name, closed)
            if not operands:
                unmeasured.append(f"{rel}::{e.name}: сверка роли не воспроизведена "
                                  f"при повторном разборе")
                continue
            judged = [operand_provenance(op, tree, parents, imported)
                      for op in operands]
            buckets = {b for b, _ in judged}
            if len(buckets) == 1:
                bucket, detail = judged[0][0], judged[0][1]
            else:
                # Несколько РАЗНЫХ привязок — третий исход, а не выбор стороны.
                # Выбрать «внешний» значило бы пригласить мерку туда, где её,
                # возможно, не определить; выбрать «нет источника» — списать
                # настоящий пробел. Обе ошибки вредны, и ни одна не честнее.
                bucket = SEVERAL
                detail = "разные привязки: " + "; ".join(sorted(buckets))
            out.append(SourceVerdict(rel, e.name, e.entries, bucket, detail,
                                     len(operands)))
    return out, unmeasured


class Entry:
    __slots__ = ("path", "name", "entries", "role", "declares", "adr_backed")

    def __init__(self, path: str, name: str, entries: int, role: str,
                 declares: bool, adr_backed: bool) -> None:
        self.path, self.name, self.entries = path, name, entries
        self.role, self.declares = role, declares
        #: перечень НАЗЫВАЕТ ADR-ы в своих элементах ⇒ у вопроса «полон ли он»
        #: есть ВНЕШНИЙ источник (реестр решений), то есть это класс карточки в
        #: узком смысле. Не называет ⇒ реестр ответить не может, и это ТРЕТЬЕ
        #: ведро, а не ноль и не член.
        self.adr_backed = adr_backed


def measure_surface(root: pathlib.Path,
                    source_dirs: tuple[str, ...] = SOURCE_DIRS,
                    ) -> tuple[list[Entry], list[str]]:
    """Все закрытые перечни объявленного охвата с их РОЛЬЮ. Второе — причины НЕ РАЗОБРАНО."""
    out: list[Entry] = []
    unparsed: list[str] = []
    for d in source_dirs:
        base = root / d
        if not base.is_dir():
            unparsed.append(f"{d}: каталога нет в названном дереве")
            continue
        for p in sorted(base.rglob("*.py")):
            rel = p.relative_to(root).as_posix()
            try:
                tree = ast.parse(p.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
                unparsed.append(f"{rel}: {type(exc).__name__}: {exc}")
                continue
            closed: dict[str, int] = {}
            for stmt in tree.body:
                if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                    targets = stmt.targets if isinstance(stmt, ast.Assign) \
                        else [stmt.target]
                    if stmt.value is None:
                        continue
                    n = _is_closed_string_collection(stmt.value)
                    if n is None or n < MIN_ENTRIES:
                        continue
                    for t in targets:
                        if isinstance(t, ast.Name):
                            closed[t.id] = n
            if not closed:
                continue
            # «Объявил источник полноты» — свойство ПЕРЕЧНЯ, а не модуля.
            # Первая редакция прибора читала наличие объявления у ФАЙЛА и
            # зачла соседний `SANDBOX_MARKERS` в том же модуле как спрашивающий
            # о своей полноте — дефект МОЕЙ меры в сторону «чисто». Объявление
            # называет описываемый перечень полем `describes`, и зачитывается
            # РОВНО он.
            described = _described_by_declaration(tree)
            literals = _module_literals(tree)
            for name, n in closed.items():
                if name == DECLARATION_NAME:
                    continue
                blob = json.dumps(literals.get(name), ensure_ascii=False,
                                  default=str)
                out.append(Entry(rel, name, n,
                                 classify_role(tree, name, set(closed)),
                                 name == described,
                                 bool(_ADR_RE.search(blob))))
    return out, unparsed


def _described_by_declaration(tree: ast.AST) -> str | None:
    """Имя перечня, о котором говорит объявление источника полноты."""
    for stmt in getattr(tree, "body", []):
        if isinstance(stmt, ast.Assign) and stmt.value is not None \
                and DECLARATION_NAME in {t.id for t in stmt.targets
                                         if isinstance(t, ast.Name)}:
            try:
                decl = ast.literal_eval(stmt.value)
            except (ValueError, SyntaxError):
                return None
            if isinstance(decl, dict) and isinstance(decl.get("describes"), str):
                return decl["describes"]
    return None


def _module_literals(tree: ast.AST) -> dict[str, object]:
    """Значения закрытых литералов модуля — чтобы спросить, назван ли в них ADR."""
    out: dict[str, object] = {}
    for stmt in getattr(tree, "body", []):
        if isinstance(stmt, ast.Assign) and stmt.value is not None:
            try:
                value = ast.literal_eval(stmt.value)
            except (ValueError, SyntaxError):
                continue
            for t in stmt.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = value
    return out


# ────────────────────────────────── печать ──────────────────────────────────
def _hop_door_line() -> str:
    """Строка о ТРЕТЬЕМ исходе: измерены ли роли за ОДИН ХОП вообще.

    Код возврата переписи этот исход НАМЕРЕННО не держит: одноразовая сцена
    вправе нести предмет без соседа, и краснеть на ней значило бы краснеть на
    ВЕРНОМ состоянии (урок ADR-1073). Зато «не измерено» не выдаётся за
    «измерено и равно нулю» — причина названа словами (инв. #17).
    """
    door, why = hop_door()
    if door is not None:
        return ("дверь ОДНОГО ХОПА ВВЕЗЕНА (ADR-1289): роль, уехавшая за "
                f"псевдоним или параметр, ВИДНА — {HOP_DOOR_REL}")
    return (f"дверь ОДНОГО ХОПА НЕ ВВЕЗЕНА ⇒ роли за хоп НЕ ИЗМЕРЕНЫ "
            f"(роль остаётся прямой, не выдумывается): {why}")


def render_surface(root: pathlib.Path, entries: list[Entry],
                   unparsed: list[str]) -> tuple[str, int]:
    counts = {r: sum(1 for e in entries if e.role == r) for r in ROLES}
    form = [e for e in entries if e.role == POSITIVE_CONTROL and not e.declares]
    # КЛАСС КАРТОЧКИ УЖЕ ФОРМЫ, и смешивать их значило бы объявить членами 156
    # перечней «обязательных полей», у которых внешнего источника полноты нет
    # ВОВСЕ. Член класса рождается ADR-ом (п. 2 метода), поэтому предметом
    # числится перечень, НАЗЫВАЮЩИЙ ADR в своих элементах: только у него реестр
    # способен ответить «полон ли он».
    subject = [e for e in form if e.adr_backed]
    no_source = [e for e in form if not e.adr_backed]
    asking = [e for e in entries if e.role == POSITIVE_CONTROL and e.declares]
    fork_hi = len(subject) + counts[UNRESOLVED_ROLE]

    lines = [
        f"дерево: {root}  (ВЫБОР НАПЕЧАТАН, не угадан)",
        f"охват: {', '.join(SOURCE_DIRS)} — это ГРАНИЦА охвата, а не замер пустоты "
        "остальных каталогов",
        _hop_door_line(),
        f"закрытых перечней ({MIN_ENTRIES}+ строковых элементов) найдено: {len(entries)}",
        "  по РОЛИ вхождения (направление сверки, не имя константы):",
    ]
    for r in ROLES:
        lines.append(f"    {r}: {counts[r]}")
    lines.append("")
    lines.append(f"ФОРМА (положительный контроль БЕЗ объявленного источника "
                 f"полноты): {len(form)}")
    lines.append(f"  из них ПРЕДМЕТ класса — называют ADR, то есть реестр способен "
                 f"ответить: {len(subject)}")
    lines.append(f"  внешнего источника полноты НЕТ ВОВСЕ (ADR не назван) — третье "
                 f"ведро, не ноль и не член: {len(no_source)}")
    lines.append(f"  спрашивают о своей полноте: {len(asking)}")
    lines.append(f"  ВИЛКА населения предмета: {len(subject)} … {fork_hi} "
                 f"(+{counts[UNRESOLVED_ROLE]} НЕ РАЗОБРАННОЙ роли — это не ноль)")
    if unparsed:
        lines.append(f"  НЕ РАЗОБРАНО файлов: {len(unparsed)} — "
                     f"{'; '.join(unparsed[:3])}")
    if asking:
        lines.append("")
        lines.append("ОБЪЯВИЛИ ИСТОЧНИК ПОЛНОТЫ:")
        for e in asking:
            lines.append(f"  • {e.path}::{e.name} ({e.entries} элемент(а/ов))")
    unres = [e for e in entries if e.role == UNRESOLVED_ROLE]
    if unres:
        lines.append("")
        lines.append("ВИЛКА ПОИМЁННО (роль НЕ РАЗОБРАНА — второй операнд сверки не "
                     "привязан; это не ноль):")
        for e in unres:
            lines.append(f"  ? {e.path}::{e.name} ({e.entries} элемент(а/ов))")
    if subject:
        lines.append("")
        lines.append("ПРЕДМЕТ ПОИМЁННО (называет ADR, полноту не спрашивает никто):")
        for e in subject:
            lines.append(f"  • {e.path}::{e.name} ({e.entries} элемент(а/ов))")
    code = 2 if unparsed and not entries else (1 if subject or unparsed else 0)
    return "\n".join(lines), code


MEASURE_ABSENT = "МЕРКИ НЕТ"

#: ТРЕТЬЯ ось того же вопроса (ADR-1116). `ADJUDICATED` отвечает «есть ли у кого
#: спрашивать», и ADR-1115 закончил прозой: «мерки у них по-прежнему нет». Проза
#: вердиктом не является и устарела в тот же день — перемер цикла #1262 показал, что у
#: второго подтверждённого мерка ЕСТЬ и давно. Поэтому АДРЕС мерки объявляется здесь и
#: ПРОВЕРЯЕТСЯ: файл обязан существовать и НАЗЫВАТЬ перечень (разбором, не подстрокой —
#: упоминание в докстринге зовом не является). Три исхода: адрес назван и найден ·
#: `MEASURE_ABSENT` = долг НАЗВАН (находка, а не молчание) · адрес есть, а перечня не
#: называет ⇒ находка со своей причиной.
MEASURES: dict[str, tuple[str, str]] = {
    "scripts/cartographer/brief.py::REQUIRED_DIFF_KEYS": (
        "spa_core/tests/test_brief_required_diff_keys_complete.py",
        "контракт ПРОИЗВОДИТЕЛЯ спрашивается ДВУМЯ дверьми (настоящий прогон "
        "`compare()` + AST литерала), и пара «требуем / освобождено С ПРИЧИНОЙ» обязана "
        "его исчерпать; расхождение дверей — НЕ ИЗМЕРЕНО (ADR-1116)"),
    "spa_core/tests/test_site_snapshot_view_shape.py::NOT_IN_VIEW": (
        "spa_core/tests/test_site_snapshot_view_shape.py",
        "снимок ⊆ переходник ∪ объявленное · объявленное ⊆ снимка (устаревшее названо) · "
        "у каждого исключения причина · положительный контроль снятием НАСТОЯЩЕГО поля. "
        "Мерка ЕСТЬ и ИСПОЛНЯЕТСЯ; «мерка есть» и «мерка зелена» — разные наблюдения"),
}


def _measure_names_the_list(root: pathlib.Path, rel: str,
                            listname: str) -> tuple[bool, str]:
    """Называет ли мерка перечень — РАЗБОРОМ. Подстрока зачла бы докстринг за зов."""
    path = root / rel
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
        return False, f"адрес не разобран: {type(exc).__name__}: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == listname:
            return True, "перечень назван именем"
        if isinstance(node, ast.Attribute) and node.attr == listname:
            return True, "перечень назван атрибутом модуля"
    return False, f"адрес есть, а имени `{listname}` в нём не названо"


def render_measures(root: pathlib.Path, confirmed: list[str]) -> tuple[list[str], int]:
    """Спросить у КАЖДОГО подтверждённого источника, названа ли его мерка и жива ли она."""
    lines = ["", "ЕСТЬ ЛИ У ПОДТВЕРЖДЁННОГО ИСТОЧНИКА МЕРКА (ось ADR-1116):"]
    undeclared = sorted(set(confirmed) - set(MEASURES))
    stale = sorted(set(MEASURES) - set(confirmed))
    named = absent = broken = 0
    for key in confirmed:
        if key not in MEASURES:
            continue
        rel, why = MEASURES[key]
        if rel == MEASURE_ABSENT:
            absent += 1
            lines.append(f"  🚨 {key} — МЕРКИ НЕТ: {why}")
            continue
        ok, detail = _measure_names_the_list(root, rel, key.split("::", 1)[1])
        if ok:
            named += 1
            lines.append(f"  ✅ {key} → {rel} ({detail})")
            lines.append(f"      {why}")
        else:
            broken += 1
            lines.append(f"  🚨 {key} → {rel}: {detail} — объявленный адрес мерки "
                         f"мерки не содержит")
    lines.append(f"  итог: мерка НАЗВАНА и найдена {named} · долг НАЗВАН {absent} · "
                 f"адрес не подтверждён {broken} · подтверждённый без объявления "
                 f"{len(undeclared)} · объявление устарело {len(stale)}")
    for key in undeclared:
        lines.append(f"  🚨 ПОДТВЕРЖДЁННЫЙ БЕЗ ОБЪЯВЛЕНИЯ МЕРКИ: {key} — источник "
                     f"есть, а спросили его или нет, не сказано")
    for key in stale:
        lines.append(f"  ⚠️ ОБЪЯВЛЕНИЕ МЕРКИ УСТАРЕЛО: {key} — подтверждённым "
                     f"кандидатом он в этом замере не является")
    code = 1 if (absent or broken or undeclared or stale) else 0
    return lines, code


def render_sources(root: pathlib.Path, verdicts: list[SourceVerdict],
                   unmeasured: list[str],
                   sentencing: "Sentencing | None" = None) -> tuple[str, int]:
    """Ответ на вопрос G1089 п. 2: есть ли у перечня ФОРМЫ внешний источник ВООБЩЕ.

    Приговор — ВХОД (`sentencing`, умолчание — ответ единственной двери):
    положительный контроль родов ставится СЦЕНОЙ, а не подменой модульного
    атрибута, которая пережила бы сцену (ADR-1075, двенадцатая дверь).
    """
    counts = {b: sum(1 for v in verdicts if v.provenance == b) for b in PROVENANCES}
    has = [v for v in verdicts if v.provenance in OPERAND_FROM_OUTSIDE]
    # ЕДИНСТВЕННАЯ дверь вопроса (ADR-1287): своя копия здесь и была причиной
    # расхождения трёх читателей — человеческий рендер знал два рода из трёх.
    if sentencing is None:
        sentencing = surface_sentencing(verdicts)
    unsentenced, stale = sentencing.unsentenced, sentencing.stale
    without_reason, sent_unmeasured = (sentencing.without_reason,
                                       sentencing.unmeasured)
    confirmed = sentencing.confirmed
    none_q = [v for v in verdicts if v.provenance in NO_QUESTION]
    one_hop = [v for v in verdicts
               if v.provenance in (PARAMETER, MODULE_LOCAL)]
    unres = [v for v in verdicts
             if v.provenance in (SEVERAL, PROV_UNRESOLVED)]

    lines = [
        f"дерево: {root}  (ВЫБОР НАПЕЧАТАН, не угадан)",
        f"охват: {', '.join(SOURCE_DIRS)} — ГРАНИЦА охвата, а не замер пустоты остального",
        f"перечней ФОРМЫ под вопросом: {len(verdicts)}",
        "",
        "ЕСТЬ ЛИ ВНЕШНИЙ ИСТОЧНИК ПОЛНОТЫ ВООБЩЕ (провенанс ВТОРОГО ОПЕРАНДА сверки):",
        f"  ИСТОЧНИК ПОДТВЕРЖДЁН ручным приговором: {len(confirmed)}",
        f"  операнд ИЗВНЕ модуля — КАНДИДАТ, не вердикт: {len(has)}",
        f"      {EXTERNAL_READ}: {counts[EXTERNAL_READ]} · {IMPORTED}: {counts[IMPORTED]}",
        f"  ВОПРОСА НЕТ — операнд СТРОКА, «полнота» не определена (НЕ находка): "
        f"{len(none_q)}",
        f"  ОДИН ХОП — источник у зовущего либо в этом же модуле: {len(one_hop)}",
        f"      {PARAMETER}: {counts[PARAMETER]} · {MODULE_LOCAL}: {counts[MODULE_LOCAL]}",
        f"  НЕ РАЗОБРАНО — третий исход, НЕ ноль: {len(unres)}",
        f"      {SEVERAL}: {counts[SEVERAL]} · {PROV_UNRESOLVED}: "
        f"{counts[PROV_UNRESOLVED]}",
    ]
    if unmeasured:
        lines.append(f"  НЕ ИЗМЕРЕНО (файл/сверка не прочитаны): {len(unmeasured)} — "
                     f"{'; '.join(unmeasured[:3])}")
    if unsentenced:
        lines.append("")
        lines.append(f"🚨 КАНДИДАТ БЕЗ ПРИГОВОРА: {len(unsentenced)} — перечень вырос, "
                     f"а приговор ему не вынесен. Это НАХОДКА, не молчание:")
        for k in unsentenced:
            lines.append(f"  ! {k}")
    if stale:
        lines.append("")
        lines.append(f"⚠️ ПРИГОВОР УСТАРЕЛ: {len(stale)} — приговорённого кандидата "
                     f"в замере больше нет (сверка ушла или сменила форму):")
        for k in stale:
            lines.append(f"  ~ {k} — {ADJUDICATED[k][0]}: {ADJUDICATED[k][1]}")
    if without_reason:
        lines.append("")
        lines.append(f"🚨 {SENTENCE_WITHOUT_REASON}: {len(without_reason)} — "
                     f"приговор без причины приговором НЕ ЯВЛЯЕТСЯ, и род этот "
                     f"ЧИНИТСЯ ДРУГИМ действием, чем два выше:")
        for k in without_reason:
            lines.append(f"  ! {k}")
    if sent_unmeasured:
        lines.append("")
        lines.append(f"[НЕ ИЗМЕРЕНО] приговор не прочитан: {len(sent_unmeasured)} — "
                     f"это НЕ ноль и НЕ находка:")
        for why in sent_unmeasured:
            lines.append(f"  ? {why}")
    lines.append("")
    lines.append(f"ВИЛКА предмета мерки: {len(confirmed)} … "
                 f"{len(has) + len(one_hop) + len(unres)} — нижняя граница это те, "
                 f"у кого источник НАЗВАН; верхняя включает один хоп и неразобранное")
    lines.append("")
    lines.append("⚠️ `ADJUDICATED` этого прибора БОЛЬШЕ НЕ ЧИСЛИТСЯ членом ФОРМЫ, "
                 "и это ЦЕНА единственной двери, НАЗВАННАЯ замером (ADR-1287). "
                 "Пока сверка «приговор без кандидата» стояла в теле читателя, "
                 "роль вхождения была `positive_control`; с переездом сверки в "
                 "`surface_sentencing` её операнд стал ПАРАМЕТРОМ `sentences`, и "
                 "та же мерка ролей отвечает `no_comparison` — замер 16.12: роль "
                 "сменилась РОВНО у этого имени, ушло 1, пришло 1. Это ОДИН ХОП, "
                 "граница признака, уже названная соседними приборами, а НЕ потеря "
                 "вопроса: полноту `ADJUDICATED` теперь спрашивают ТРИ рода "
                 "единственной двери И проба приёмки "
                 "`every_surface_candidate_is_sentenced`, то есть строже, чем "
                 "прежняя роль-прокси. Пин — `test_the_cost_of_the_one_door_is_"
                 "named_not_hidden`.")
    lines.append("")
    lines.append("⚠️ Ведро «ВОПРОСА НЕТ» мерки НЕ ТРЕБУЕТ и находкой НЕ является: "
                 "у строки нет элементов, и объявить такой перечень неполным значило "
                 "бы родить находку, которой в мире нет (G1089 п. 2).")
    if has:
        lines.append("")
        lines.append("КАНДИДАТЫ С ПРИГОВОРОМ — ПОИМЁННО (признак НЕОБХОДИМ, но не "
                     "ДОСТАТОЧЕН: прочитанный экземпляр полного набора не определяет):")
        for v in sorted(has, key=lambda v: (v.path, v.name)):
            key = f"{v.path}::{v.name}"
            sentence, why = ADJUDICATED.get(key, ("БЕЗ ПРИГОВОРА", "не приговорён"))
            mark = "•" if sentence == CONFIRMED else ("!" if sentence ==
                                                      "БЕЗ ПРИГОВОРА" else "×")
            lines.append(f"  {mark} {key} ({v.entries} эл.) — {v.provenance}: "
                         f"{v.detail}")
            lines.append(f"      ПРИГОВОР {sentence}: {why}")
    if none_q:
        lines.append("")
        lines.append("ВОПРОСА О ПОЛНОТЕ НЕТ — ПОИМЁННО (мерку им не выдумывать):")
        for v in sorted(none_q, key=lambda v: (v.path, v.name)):
            lines.append(f"  · {v.path}::{v.name} ({v.entries} эл.) — {v.detail}")
    if unres:
        lines.append("")
        lines.append("НЕ РАЗОБРАНО — ПОИМЁННО (это не ноль):")
        for v in sorted(unres, key=lambda v: (v.path, v.name)):
            lines.append(f"  ? {v.path}::{v.name} ({v.entries} эл.) — "
                         f"{v.provenance}: {v.detail}")
    # Код 1 — «находки НАЗВАНЫ»: перечень, у которого внешний источник ЕСТЬ, а
    # спросить его никто не спрашивает, и есть предмет следующей работы. Пустой
    # замер при НЕ ИЗМЕРЕНО нулём не объявляется (инв. #17).
    # Код 1 — находки НАЗВАНЫ: кандидат без приговора, устаревший приговор ЛИБО
    # подтверждённый источник, которого НИКТО НЕ СПРАШИВАЕТ. Кандидат с приговором
    # ОТКЛОНЁН находкой НЕ является: у него внешнего источника полноты нет, и мерки
    # он не требует (G1089 п. 2).
    #
    # ADR-1116: «которого никто не спрашивает» до сих пор заменялось ПРОКСИ — само
    # наличие подтверждённого источника (`1 if confirmed`). Прокси был верен, пока ни
    # у одного из них мерки не было, и стал неверен в тот день, когда она появилась:
    # он не умеет сказать «спросили» и держал бы код 1 навсегда. Теперь вопрос
    # задаётся ПРЯМО (`render_measures`), и код 1 поднимает именно его ответ —
    # долг, неподтверждённый адрес, подтверждённый без объявления, устаревшее
    # объявление. Это УТОЧНЕНИЕ условия, а не снятие проверки: новый подтверждённый
    # кандидат без строки в `MEASURES` по-прежнему даёт код 1.
    measure_lines, measure_code = render_measures(root, confirmed)
    lines.extend(measure_lines)
    code = 2 if (unmeasured and not verdicts) or sent_unmeasured else (
        1 if unsentenced or stale or without_reason or unmeasured
        or measure_code else 0)
    return "\n".join(lines), code


def _declaration_of(root: pathlib.Path, rel: str) -> tuple[dict | None, set[str], str]:
    """Объявление и номера ADR самого перечня — РАЗБОРОМ, без исполнения байтов.

    Исполнять уезжающий модуль, чтобы узнать, что он о себе говорит, значило бы
    поверить ему на слово (дословный порядок ADR-1073 п. 4).
    """
    p = root / rel
    try:
        tree = ast.parse(p.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
        return None, set(), f"{rel} не разобран: {type(exc).__name__}: {exc}"
    decl = None
    named: set[str] = set()
    described = None
    for stmt in tree.body:
        if not isinstance(stmt, ast.Assign) or stmt.value is None:
            continue
        names = {t.id for t in stmt.targets if isinstance(t, ast.Name)}
        if DECLARATION_NAME in names:
            try:
                decl = ast.literal_eval(stmt.value)
            except (ValueError, SyntaxError) as exc:
                return None, set(), (f"{rel}: объявление {DECLARATION_NAME} не "
                                     f"является литералом ({exc})")
            if isinstance(decl, dict):
                described = decl.get("describes")
    if decl is None:
        return None, set(), f"{rel}: объявления {DECLARATION_NAME} нет"
    if not described:
        return None, set(), (f"{rel}: объявление не называет поля `describes` — "
                             "неизвестно, о каком перечне оно говорит")
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and described in {
                t.id for t in stmt.targets if isinstance(t, ast.Name)}:
            try:
                value = ast.literal_eval(stmt.value)
            except (ValueError, SyntaxError) as exc:
                return None, set(), (f"{rel}: перечень `{described}` не является "
                                     f"литералом ({exc})")
            blob = json.dumps(value, ensure_ascii=False)
            named = set(_ADR_RE.findall(blob))
            return decl, named, ""
    return None, set(), f"{rel}: перечня `{described}`, о котором говорит объявление, нет"


def render_verdicts(root: pathlib.Path, entries: list[Entry]) -> tuple[str, int]:
    rows, unreadable = read_registry(root)
    lines = [f"дерево: {root}  (ВЫБОР НАПЕЧАТАН, не угадан)",
             f"реестр решений: {len(rows)} строк(и) из {len(REGISTRY_PATHS)} файл(ов)"]
    if unreadable:
        lines.append("  НЕ ПРОЧИТАНО: " + "; ".join(unreadable))
    paths = sorted({e.path for e in entries if e.declares})
    if not paths:
        lines.append("ни один перечень охвата не объявил источника полноты — "
                     f"вердикт выносить нечему (НЕ ИЗМЕРЕНО)")
        return "\n".join(lines), 2
    worst = 0
    for rel in paths:
        decl, named, why = _declaration_of(root, rel)
        if decl is None:
            lines.append(f"  {UNMEASURED}  {rel}: {why}")
            worst = max(worst, 2)
            continue
        verdict, detail = verdict_for_declaration(
            decl, rows, named, unreadable=tuple(unreadable))
        mark = {COMPLETE: "✅", LAGGING: "🚨", UNMEASURED: "⚠️"}[verdict]
        lines.append(f"  {mark} {verdict}  {rel}::{decl.get('describes')} — {detail}")
        worst = max(worst, {COMPLETE: 0, LAGGING: 1, UNMEASURED: 2}[verdict])

        # Вторая ось: ЗАДАН ли вопрос о дверях СВОЕГО семейства (ADR-1280).
        # Она НЕ выносит приговора — она ловит кандидата, которого генератор
        # по слову заголовка не производит вовсе, а вердикт выше при этом
        # говорит `ПОЛОН`. Замер 15.12: таких было ТРИ.
        sentenced, unjudged, why_gap = family_door_gap(root, rows, decl)
        if why_gap:
            lines.append(f"     ⚠️ {UNMEASURED} (двери семейства): {why_gap}")
            worst = max(worst, 2)
        if unjudged:
            lines.append(
                f"     🚨 двери СВОЕГО семейства БЕЗ ПРИГОВОРА: "
                + ", ".join(unjudged)
                + f" (названо правилом {FAMILY_RULE_PATH}, приговорено "
                  f"{len(sentenced)}) — вопрос о членстве НЕ ЗАДАН, "
                  "а вердикт выше отвечает о ГЕНЕРАТОРЕ")
            worst = max(worst, 1)
        elif not why_gap:
            lines.append(
                f"     ✅ двери семейства приговорены все {len(sentenced)} "
                f"(источник — {FAMILY_RULE_PATH}, не заголовок реестра)")

        # ТРЕТЬЯ ось: отчитался ли КАЖДЫЙ раздел-дверь правила (ADR-1281).
        # Ось выше спрашивает ФОРМУЛУ самоназыва и отвечает о НЕЙ; эта
        # спрашивает САМИ РАЗДЕЛЫ. Замер 15.12: разделов 16, формулой названы
        # 10 — о ШЕСТИ вопрос о членстве не задавался ВООБЩЕ при зелёном
        # «приговорены все 10». Счёт формулы на этот вопрос не отвечает по
        # построению: «названы 10» и «разделов 10» — РАЗНЫЕ утверждения.
        accounted, unaccounted, why_sec = family_door_sections(root)
        if why_sec:
            lines.append(f"     ⚠️ {UNMEASURED} (разделы-двери): {why_sec}")
            worst = max(worst, 2)
        elif unaccounted:
            lines.append(
                "     🚨 разделы-двери БЕЗ ОТЧЁТА о своём решении: "
                + "; ".join(unaccounted)
                + f" (всего разделов {len(accounted) + len(unaccounted)}, "
                  "отчитались "
                + f"{len(accounted)}) — о них вопрос о членстве НЕ ЗАДАВАЛСЯ "
                  "ВООБЩЕ, а ось выше отвечает о ФОРМУЛЕ")
            worst = max(worst, 1)
        else:
            named = sum(1 for _h, num, _k in accounted if num)
            lines.append(
                f"     ✅ разделы-двери отчитались все {len(accounted)} "
                f"(номер назван формулой {named} · объявлено «решения нет» с "
                f"причиной {len(accounted) - named})")

        # ЧЕТВЁРТАЯ ось: у КАЖДОЙ ли двери, которую зовёт КОД, есть раздел
        # (ADR-1285). Три оси выше берут знаменатель у ПРАВИЛА и о двери, про
        # которую правило не знает, молчат по построению. Замер 15.12 на
        # вершине `2a94ff3fe`: гейтов, достижимых от `main()`, — 14, правилом
        # НЕ НАЗВАНЫ 3, и ещё у одной раздел ЕСТЬ, а объявления НЕТ, при
        # зелёном «отчитались все 16» у оси выше.
        door_named, door_gaps, why_doors, no_subject = doors_without_a_section(root)
        if why_doors:
            lines.append(f"     ⚠️ {UNMEASURED} (двери КОДА): {why_doors}")
            worst = max(worst, 2)
        elif no_subject:
            # Четвёртый исход, и он НЕ «не измерено»: предмета нет. Кода
            # возврата он не держит намеренно — иначе одноразовая сцена
            # соседней оси получала бы отказ от ЧУЖОГО вопроса.
            lines.append(f"     ◻️ двери КОДА: судить нечего — {no_subject}")
        elif door_gaps:
            for door, kind, detail in door_gaps:
                lines.append(f"     🚨 дверь доставки `{door}` — {kind}: {detail}")
            lines.append(
                f"        (гейтов, достижимых от `main()`, "
                f"{len(door_named) + len(door_gaps)} · раздел НАЗВАЛ "
                f"{len(door_named)}) — знаменатель взят у КОДА, а оси выше "
                "берут его у ПРАВИЛА и об этих дверях молчат по построению")
            worst = max(worst, 1)
        else:
            lines.append(
                f"     ✅ двери КОДА названы разделами все {len(door_named)} "
                f"(перечислитель — {DOOR_PROBER_REL}, ввезён, своей копии нет)")
    return "\n".join(lines), worst


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево замера; умолчание — дерево этого файла (ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface", action="store_true", help="население класса")
    ap.add_argument("--verdict", action="store_true",
                    help="ПОЛОН / ОТСТАЛ / НЕ ИЗМЕРЕНО по объявившим источник")
    ap.add_argument("--sources", action="store_true",
                    help="есть ли у перечня ФОРМЫ внешний источник полноты ВООБЩЕ")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    default_root = pathlib.Path(__file__).resolve().parent.parent
    root = pathlib.Path(args.repo_root).resolve() if args.repo_root else default_root
    if not root.is_dir():
        print(f"НЕ ИЗМЕРЕНО: названного дерева нет: {root}", file=sys.stderr)
        return 2
    if args.repo_root is None:
        print(f"дерево НЕ НАЗВАНО — умолчание {root} (печатается, а не угадывается)")

    entries, unparsed = measure_surface(root)
    if args.json:
        rows, unreadable = read_registry(root)
        payload = {
            "root": str(root),
            "scope": list(SOURCE_DIRS),
            "counts": {r: sum(1 for e in entries if e.role == r) for r in ROLES},
            "form": [f"{e.path}::{e.name}" for e in entries
                     if e.role == POSITIVE_CONTROL and not e.declares],
            "subject": [f"{e.path}::{e.name}" for e in entries
                        if e.role == POSITIVE_CONTROL and not e.declares
                        and e.adr_backed],
            "no_external_source": [f"{e.path}::{e.name}" for e in entries
                                   if e.role == POSITIVE_CONTROL
                                   and not e.declares and not e.adr_backed],
            "declaring": [f"{e.path}::{e.name}" for e in entries
                          if e.role == POSITIVE_CONTROL and e.declares],
            "unparsed": unparsed,
            "registry_rows": len(rows),
            "registry_unreadable": unreadable,
        }
        if args.sources:
            verdicts, src_unmeasured = measure_sources(root, entries)
            _sentencing = surface_sentencing(verdicts)
            payload["sources"] = {
                "counts": {b: sum(1 for v in verdicts if v.provenance == b)
                           for b in PROVENANCES},
                "candidates": [f"{v.path}::{v.name}" for v in verdicts
                               if v.provenance in OPERAND_FROM_OUTSIDE],
                # ТА ЖЕ дверь, что у человеческого рендера (ADR-1287). Своя
                # копия здесь знала ОДИН род из трёх: устаревшего приговора и
                # приговора без причины в машинном ответе не было КЛЮЧА ВОВСЕ,
                # то есть прибор-читатель получал «чисто» там, где человек
                # видел находку.
                "confirmed": _sentencing.confirmed,
                "rejected": _sentencing.rejected,
                "unsentenced": _sentencing.unsentenced,
                "stale": _sentencing.stale,
                "without_reason": _sentencing.without_reason,
                "sentencing_unmeasured": _sentencing.unmeasured,
                "sentencing_no_subject": _sentencing.no_subject,
                "no_question": [f"{v.path}::{v.name}" for v in verdicts
                                if v.provenance in NO_QUESTION],
                "unmeasured": src_unmeasured,
            }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if payload["subject"] or unparsed else 0

    codes = []
    if args.sources:
        verdicts, src_unmeasured = measure_sources(root, entries)
        text, code = render_sources(root, verdicts, src_unmeasured)
        print("— ЕСТЬ ЛИ У ПЕРЕЧНЯ ФОРМЫ ВНЕШНИЙ ИСТОЧНИК ПОЛНОТЫ ВООБЩЕ —")
        print(text)
        return code
    if args.verdict or not args.surface:
        text, code = render_verdicts(root, entries)
        print("— ВЕРДИКТ по объявившим источник полноты —")
        print(text)
        codes.append(code)
    if args.surface or not args.verdict:
        text, code = render_surface(root, entries, unparsed)
        print("— НАСЕЛЕНИЕ класса «закрытый перечень не спрашивает, полон ли он» —")
        print(text)
        codes.append(code)
    return max(codes) if codes else 0


if __name__ == "__main__":
    raise SystemExit(main())
