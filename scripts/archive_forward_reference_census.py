#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ССЫЛКА ВПЕРЁД ИЗ АРХИВА В КАРТОЧКУ — адресата не судит НИ ОДИН ПРИБОР.

ЗАЧЕМ. Снимая тело заказа из тетради (ADR-1206) в архив
``docs/journal/CARD-archive-*.md``, цикл дописывает в АРХИВ строку о том, ГДЕ
теперь живой заказ: «Живой заказ — **G1280** в карточке», «Живой заказ
следующему циклу — **G1091** выше». Это ссылка ВПЕРЁД: она указывает из
документа о ПРОШЛОМ на адрес, который обязан существовать СЕГОДНЯ. Читатель
(следующий цикл) по ней и находит, что перемеривать.

АВАРИЯ, ради которой прибор написан (21.12, цикл #1510, записано в заказ
G1280 п. 4). На чистом ``origin/main`` ``e05704d0a`` архив
``CARD-archive-portfolio-cio-orders-2026-12-21.md`` нёс раздел «Перенесено
циклом #1508 … Живой заказ — **G1280** в карточке», а КАРТОЧКА несла полное
тело ``G1279`` в живой форме: ротацию доставили НАПОЛОВИНУ — #1509 поднял
архивную половину и не поднял карточную. Номер ``G1280`` встречался во всём
репозитории РОВНО ОДИН раз — в этой самой ссылке вперёд.

**Молчали все и каждый ВЕРНО:**

* ADR-1220 (двойник заголовка) и ADR-1243 (цепь преемников) охватывают
  ТЕТРАДЬ ``nimbalyst-local/tracker/*.md`` — архив вне охвата ПО ПОСТРОЕНИЮ;
* ADR-1275 (заглушка живой формы) судит ТЕЛО живой формы, а у архивной копии
  тело полное;
* ``guard_card_section_loss`` (ADR-729) спрашивает ПОТЕРЮ раздела — ничего не
  потеряно;
* ADR-1239/1283 (заглушка в доказательстве) судят ТОКЕН, а здесь стои́т
  настоящий номер — просто его нет на свете.

Нашёл это не прибор, а порядок G1059 п. 6 («адрес спрошен ПЕРВЫМ, вхождение
ожидается РОВНО ОДНО»): вхождений оказалось ДВА. **Население класса осталось
НЕ ИЗМЕРЕНО**, и нулём это не считалось — его и меряет этот прибор.

ЧТО ИМЕННО СУДИТСЯ. Претензия разбирается на ТРИ части, и каждая отвечает на
свой вопрос:

===================  ====================================================
часть претензии      вопрос
===================  ====================================================
**номер** ``G<N>``   кого называют
**адрес**            ГДЕ он обязан быть: ``card`` (тетрадь) или ``self``
                     (тот же архив — «выше», «ниже», «этот», «сюда»)
**исход**            есть ли там заголовок ``### Заказ G<N>``
===================  ====================================================

АДРЕС — ЧАСТЬ ПРЕТЕНЗИИ, А НЕ ДОГАДКА. Склей оба адреса в один вопрос «есть
ли номер хоть где-нибудь» — и ``misaddressed`` (номер есть, но НЕ ТАМ, куда
послали читателя) исчезнет из меры молча, а ровно он и отличает эту дверь от
ADR-1243: тот судит ссылку ВНУТРИ тетради, где адрес один и спрашивать его не
о чем.

РОДЫ (инв. #17 — три исхода различимы, и «не измерено» нулём не считается):

* ``resolved`` — заголовок адресата ЕСТЬ по названному адресу. Печатается с
  разбивкой «живой формы / заглушка»: **заглушка адресатом является**, и это
  не поблажка — цепь «архив → заглушка → … → живой заказ» штатна по
  построению (урок ADR-1243), а требование живой формы объявило бы находкой
  РОВНО ту работу, которую цикл делает правильно;
* ``dangling`` — **НАХОДКА**: заголовка адресата нет по названному адресу ни в
  одной форме. Это дословно состояние 21.12;
* ``misaddressed`` — **НАХОДКА**: заголовок существует, но у ДРУГОГО адреса.
  Читателя послали не туда — он не найдёт заказ и не узнает, что искать надо
  в другом файле;
* ``address_unnamed`` — номер назван, адрес НЕТ: **``unmeasured``**, а не
  «чисто». Куда смотреть, прибор не знает, и угадать «наверное, в карточке»
  значило бы выдать догадку за замер;
* ``unmeasured`` с названной причиной — архивов в охвате нет · файл не
  прочитан · байты не декодируются · дверь разбора заголовков не ввезена ·
  тетрадь не прочитана · в тетради ни одного заголовка заказа (тогда
  неизвестно, что ЯВЛЯЕТСЯ заказом, и «висячих нет» было бы утверждением о
  замере, которого не было).

ВИЛКА НАСЕЛЕНИЯ. Претензия опознаётся ОБЪЯВЛЕННОЙ формой «живой заказ … —
G<N>» (``CLAIM_RE``) — это НИЖНЯЯ граница. Верхнюю даёт СЛАБАЯ ось: любое
предложение с корнем «жив» и номером (двери соседа ADR-1243
``LIVE_CLAIM_RE``/``SENTENCE_RE``, своей копии здесь нет). Замер 21.12 на
``origin/main`` ``107ac7e29``: объявленная форма — 30, слабая ось — 475.
Слабая ось есть ГРАНИЦА, а не находка: «Ни один ЖИВОЙ заказ не тронут: G1091
объявлен живым целиком» номер называет, а ГДЕ он живёт — не утверждает вовсе.

Прибор только ЧИТАЕТ: карточек не двигает (инв. #14), ни risk-логики, ни
``data/``. Только stdlib.

Коды возврата: ``0`` — находок нет · ``1`` — находки названы (даже если рядом
есть НЕ ИЗМЕРЕНО: находка — ИЗМЕРЕННЫЙ факт, и прятать её за кодом «не
измерено» значило бы терять её у читателя ``$?``; нижняя граница тогда
СКАЗАНА) · ``2`` — находок нет И что-то НЕ ИЗМЕРЕНО.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

#: Охват — УМОЛЧАНИЕ, а не константа предмета (урок ADR-1219 о прибровом
#: охвате ADR-1217): вопрос «а в другом архиве?» обязан задаваться входом
#: `--archive-glob`, не правкой прибора.
ARCHIVE_GLOB = "docs/journal/CARD-archive-*.md"

#: Тетрадь — ЕДИНСТВЕННЫЙ член класса (ADR-1206); тоже вход (`--card`).
NOTEBOOK_REL = ("nimbalyst-local/tracker/"
                "inbox-task-portfolio-cio-dynamic-capital-alloc.md")

#: Дверь разбора заголовков заказа. ЕДИНСТВЕННАЯ: `ANY_ORDER_RE` (любой
#: заголовок, ADR-1243) и `LIVE_ORDER_RE` (живая форма, ADR-1220) берутся у
#: соседей, а не набираются здесь. Разойдись копия с дверью — прибор судил бы
#: о другом множестве заголовков, чем гейт доставки, и расхождение было бы
#: молчаливым.
SUCCESSOR_CENSUS_REL = "order_successor_reference_census.py"

#: ОБЪЯВЛЕННАЯ форма ссылки вперёд: «живой заказ … — G<N>». Тире обязательно —
#: именно оно отличает УТВЕРЖДЕНИЕ о том, где заказ, от упоминания номера в
#: прозе («Ни один ЖИВОЙ заказ не тронут: G1091 …»). Хвост до тире ограничен,
#: чтобы «живой» и номер не склеились через пол-абзаца.
#: Регистр ЗДЕСЬ — отдельная ось, и первая редакция на ней ошиблась В СТОРОНУ
#: ТИШИНЫ: шаблон `[Жж]ив` не видел «**ЖИВОЙ заказ — G1204**» вовсе, и замер
#: недосчитал претензий. Нашла это не проза, а мутация M13 (её сцена оказалась
#: тавтологичной именно из-за регистра). Корень поэтому
#: регистронезависим, а ТИРЕ остаётся обязательным — оно и отличает
#: УТВЕРЖДЕНИЕ о месте от упоминания номера в прозе.
CLAIM_RE = re.compile(
    r"жив\w*(?:\s+из\s+него)?\s+заказ\w*[^—\n]{0,48}?—\s*\**(G\d+)\**",
    re.IGNORECASE)

#: Адрес претензии. Спрашивается у ХВОСТА после номера и у головы претензии:
#: «в карточке» — тетрадь, «выше/ниже/этот/сюда/здесь» — тот же архив.
CARD_ADDRESS_RE = re.compile(r"в\s*>?\s*карточк", re.IGNORECASE)
SELF_ADDRESS_RE = re.compile(r"\b(?:выше|ВЫШЕ|ниже|НИЖЕ|этот|ЭТОТ|сюда|здесь)\b")
#: Адрес бывает и в ГОЛОВЕ претензии — «живой заказ КАРТОЧКИ — G1210»
#: (родительный падеж вместо «в карточке»). Замер 21.12: такая форма одна из
#: пяти, что иначе уходят в `address_unnamed`. Шаблон УЗКИЙ намеренно: голый
#: корень «карточк» в хвосте поймал бы «…, карточка владельца закрыта» и
#: выдал бы догадку за адрес.
CARD_ADDRESS_HEAD_RE = re.compile(r"заказ\w*\s+карточк", re.IGNORECASE)


def quoted_spans(seg: str) -> list:
    """Отрезки ``[начало, конец)``, занятые ЦИТАТОЙ: «…», „…“ и ``…``.

    ЦИТАТА формы предметом НЕ является — дословный урок семнадцатой двери
    доставки (ADR-1283: «рассказ о классе краснил бы сторожа класса»). Замер
    21.12 нашёл ровно такой случай: архивная запись ПЕРЕСКАЗЫВАЕТ форму —
    «…притязание НЕСУТ 24 (форма „ЖИВОЙ заказ — G1213 выше“)…» — и редакция
    без этого рода зачла пересказ за претензию и выдала ЧЕТВЁРТУЮ находку,
    ЛОЖНУЮ. Отличить цитату от претензии БАЙТАМИ здесь МОЖНО (кавычки — это
    байты), поэтому род НАЗВАН, а не угадан.
    """
    spans, stack = [], []
    for i, ch in enumerate(seg):
        if ch in "«„":
            stack.append(i)
        elif ch in "»“" and stack:
            spans.append((stack.pop(), i + 1))
    #: Ограждённый отрезок в обратных кавычках — тоже цитата. Пары берутся
    #: подряд: нечётная кавычка оставляется БЕЗ пары, потому что угадывать её
    #: закрытие значило бы объявить цитатой весь хвост предложения.
    marks = [i for i, ch in enumerate(seg) if ch == "`"]
    for a, b in zip(marks[0::2], marks[1::2]):
        spans.append((a, b + 1))
    return spans


def _in_quotes(seg: str, pos: int) -> bool:
    """Стои́т ли позиция внутри цитаты."""
    return any(a <= pos < b for a, b in quoted_spans(seg))


def _successor_door(dir_path: Path):
    """Ввозит дверь ADR-1243 → ``(модуль, причина)``.

    Берётся из каталога ЗАПУЩЕННОГО прибора: судья и его инструмент приходят
    из одного дерева (ADR-796), иначе «что измерено» и «чем измерено»
    разошлись бы молча.
    """
    path = dir_path / SUCCESSOR_CENSUS_REL
    try:
        spec = importlib.util.spec_from_file_location(
            "_successor_census_for_archives", path)
        if spec is None or spec.loader is None:
            return None, (f"дверь заголовков `{SUCCESSOR_CENSUS_REL}` не "
                          f"ввезена из {dir_path} — ссылки вперёд НЕ ИЗМЕРЕНЫ")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:                        # noqa: BLE001 — причина важнее
        return None, (f"дверь заголовков `{SUCCESSOR_CENSUS_REL}` не ввезена "
                      f"({type(e).__name__}: {e}) — ссылки вперёд НЕ ИЗМЕРЕНЫ")
    for attr in ("ANY_ORDER_RE", "SENTENCE_RE", "LIVE_CLAIM_RE", "_order_door"):
        if not hasattr(mod, attr):
            return None, (f"дверь `{SUCCESSOR_CENSUS_REL}` ввезена, но разбора "
                          f"(`{attr}`) в ней НЕТ — ссылки вперёд НЕ ИЗМЕРЕНЫ")
    #: «Живая ли форма заголовка» живёт у ADR-1220, и сосед ADR-1243 ввозит её
    #: СВОЕЙ дверью `_order_door`. Зову её ту же, а не повторяю путь: иначе на
    #: один вопрос стало бы два ввоза, и они разошлись бы молча.
    collision, why = mod._order_door(dir_path)
    if collision is None:
        return None, why
    if not hasattr(collision, "LIVE_ORDER_RE"):
        return None, ("дверь живой формы ввезена, но `LIVE_ORDER_RE` в ней "
                      "НЕТ — ссылки вперёд НЕ ИЗМЕРЕНЫ")
    #: Фасад НЕ КОПИРУЕТ шаблоны, а ссылается на те же объекты: тождество
    #: мерится `is` (урок ADR-1220 — сверка по ИМЕНИ мутанта переживает).
    mod.LIVE_ORDER_RE = collision.LIVE_ORDER_RE
    return mod, None


def read_text(path: Path) -> tuple:
    """``(текст, причина)``. Нечитаемое и недекодируемое — НЕ пустая строка.

    Пустая строка прошла бы разбор и дала «претензий 0», то есть превратила бы
    «не прочитали» в вердикт — ровно подмена, против которой инв. #17.
    """
    try:
        raw = path.read_bytes()
    except OSError as e:
        return None, f"{path} не прочитан ({type(e).__name__}: {e})"
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError as e:
        return None, f"байты {path} не декодируются как UTF-8 ({e})"


def headings(text: str, door) -> tuple:
    """``(все номера, живые номера)`` заголовков заказа в тексте."""
    allnum, live = set(), set()
    for m in door.ANY_ORDER_RE.finditer(text):
        allnum.add(m.group(1))
        if door.LIVE_ORDER_RE.match(m.group(0)):
            live.add(m.group(1))
    return allnum, live


def claims(text: str, door) -> list:
    """``[{number, address, line, sentence}]`` — претензии ОБЪЯВЛЕННОЙ формы.

    Предложение режется дверью соседа (`SENTENCE_RE`), а не своей копией
    правила: «что есть одно предложение» — утверждение, у которого уже есть
    читатель, и вторая копия разошлась бы с ним молча.
    """
    out = []
    flat = " ".join(text.split("\n"))
    for seg in door.SENTENCE_RE.split(flat):
        for m in CLAIM_RE.finditer(seg):
            number = m.group(1)
            if _in_quotes(seg, m.start()):
                out.append({"number": number, "address": "cited",
                            "sentence": seg.strip()[:160],
                            "line": _line_of(text, number, seg)})
                continue
            tail = seg[m.end():]
            #: Адрес спрашивается У ХВОСТА: «в карточке» стои́т ПОСЛЕ номера
            #: («— **G1280** в карточке»), «выше» — тоже. Голова претензии
            #: адреса не несёт, поэтому искать его там значило бы ловить
            #: соседнюю фразу.
            if CARD_ADDRESS_RE.search(tail) or \
                    CARD_ADDRESS_HEAD_RE.search(m.group(0)):
                address = "card"
            elif SELF_ADDRESS_RE.search(tail):
                address = "self"
            else:
                address = None
            out.append({"number": number, "address": address,
                        "sentence": seg.strip()[:160],
                        "line": _line_of(text, number, seg)})
    return out


def _line_of(text: str, number: str, seg: str) -> int:
    """Номер СТРОКИ претензии в исходном тексте, 1-индексно.

    Предложение склеено из строк (`SENTENCE_RE` работает по плоскому тексту),
    поэтому строка ищется по первому вхождению номера в непустой окрестности.
    Не нашли ⇒ ``0`` — «строка не определена», а не выдуманная единица.
    """
    idx = text.find(number)
    return text.count("\n", 0, idx) + 1 if idx >= 0 else 0


def weak_claims(text: str, door) -> int:
    """ВЕРХНЯЯ граница населения: любое предложение «жив» + номер.

    Это ГРАНИЦА, а не находка: предложение может называть номер и не
    утверждать о нём ничего про место.
    """
    n = 0
    flat = " ".join(text.split("\n"))
    for seg in door.SENTENCE_RE.split(flat):
        if door.LIVE_CLAIM_RE.search(seg) and re.search(r"G\d+", seg):
            n += 1
    return n


def verdict(archives, card_numbers, *, door=None, card_why=None,
            resolve=()) -> dict:
    """Вердикт по НАБОРУ архивов. ``archives`` = ``[(имя, текст|None, причина)]``.

    ``card_numbers`` — ``(все, живые)`` номера заголовков тетради либо
    ``None``, если тетрадь не измерена.

    ``resolve`` — ВСЕЛЕННАЯ РАЗРЕШЕНИЯ: страницы ``[(имя, текст|None,
    причина)]``, чьи ЗАГОЛОВКИ пополняют индекс ``where``, но чьи ПРЕТЕНЗИИ не
    читаются. Умолчание ``()`` — поведение прежнее ДО БАЙТА (ADR-1331).

    **Зачем роль отделена (ADR-1331, замер #1514).** До неё охват служил ДВУМ
    вопросам сразу: чьи претензии ЧИТАЮТСЯ и ГДЕ ВООБЩЕ лежит заголовок. Пока
    предмет совпадал с умолчанием, вопросы не расходились; стоило спросить
    население за охватом (долг G1282 п. 6) — и архивы уходили из ВСЕЛЕННОЙ
    вместе с предметом, а номер, чей заголовок лежит в архиве, объявлялся
    ``dangling`` («нет НИГДЕ»).

    **Ошибка шла в ОПАСНУЮ сторону — мера РОЖДАЛА находку, а не прятала.**
    ``dangling`` есть САМЫЙ тяжёлый род (форма аварии 21.12), и он ЕЩЁ и
    ставит ``standing = True`` принудительно: «номера, которого нет НИГДЕ, не
    было никогда». Замер #1514 на ``0202fbbf6``, претензия
    ``docs/journal/2026-W49.md:1416`` за ``G1112``, ОДНИ И ТЕ ЖЕ БАЙТЫ:

    ====================================  ===================================
    охват                                 род
    ====================================  ===================================
    ``docs/journal/2026-W*.md``           🚨 СТОЯЧАЯ ВИСЯЧАЯ, «НЕТ НИГДЕ»
    ``docs/journal/*.md``                 о ПРОШЛОМ НЕ ТОТ АДРЕС (заголовок
                                          лежит в двух НАЗВАННЫХ архивах)
    ====================================  ===================================

    Это дословно класс ADR-918: «усечение не прячет дефект, а РОЖДАЕТ его».
    """
    base = {"archives": 0, "resolve_pages": 0, "claims": 0, "weak": 0,
            "resolved": [], "dangling": [], "misaddressed": [],
            "address_unnamed": [], "cited": [], "unmeasured": []}
    if door is None:
        base["unmeasured"].append("дверь разбора заголовков не передана — "
                                  "ссылки вперёд НЕ ИЗМЕРЕНЫ")
        return base
    if not archives:
        base["unmeasured"].append(
            "ни одного архива в охвате — что здесь ЯВЛЯЕТСЯ архивом, НЕ "
            "ИЗМЕРЕНО (это не «ссылок нет»)")
        return base
    if card_numbers is None:
        base["unmeasured"].append(card_why or "тетрадь НЕ ИЗМЕРЕНА")
    card_all = card_numbers[0] if card_numbers else set()
    card_live = card_numbers[1] if card_numbers else set()

    #: Где ВООБЩЕ лежит заголовок каждого номера. Индекс нужен затем, что
    #: «адресата по названному адресу нет» распадается на ДВА РАЗНЫХ состояния,
    #: и склеить их значило бы соврать НЕПУСТЫМ ответом: номер, лежащий в
    #: СОСЕДНЕМ архиве, назвать «не существует нигде» хуже, чем промолчать.
    #: Авария 21.12 — именно `dangling`: `G1280` не встречался НИГДЕ.
    where = {number: ["тетрадь"] for number in card_all}
    readable = []
    for name, text, why in archives:
        if text is None:
            base["unmeasured"].append(why or f"{name} НЕ ИЗМЕРЕН")
            continue
        base["archives"] += 1
        self_all, self_live = headings(text, door)
        readable.append((name, text, self_all, self_live))
        for number in self_all:
            where.setdefault(number, []).append(name)

    #: ВСЕЛЕННАЯ РАЗРЕШЕНИЯ сверх предмета: заголовки читаются, претензии — НЕТ.
    #: Страница, уже прочитанная как предмет, второй раз в индекс не идёт —
    #: иначе `elsewhere` называл бы её сам себе соседом и `resolved`
    #: превращался бы в `misaddressed` на ровном месте.
    seen = {name for name, _t, _a, _l in readable}
    for name, text, why in resolve:
        if name in seen:
            continue
        #: Нечитаемая страница ВСЕЛЕННОЙ — `unmeasured` с названной причиной, а
        #: НЕ молчаливый пропуск: номер, чей заголовок лежит именно в ней, иначе
        #: был бы объявлен `dangling`, то есть мера СНОВА родила бы самый
        #: тяжёлый род из собственной слепоты (инв. #17).
        if text is None:
            base["unmeasured"].append(
                why or f"{name} вселенной разрешения НЕ ИЗМЕРЕНА")
            continue
        base["resolve_pages"] += 1
        for number in headings(text, door)[0]:
            where.setdefault(number, []).append(name)

    for name, text, self_all, self_live in readable:
        base["weak"] += weak_claims(text, door)
        for claim in claims(text, door):
            base["claims"] += 1
            row = dict(claim, archive=name)
            number = claim["number"]
            if claim["address"] == "cited":
                base["cited"].append(row)
                continue
            if claim["address"] is None:
                base["address_unnamed"].append(row)
                continue
            if claim["address"] == "card":
                here, here_live = card_all, card_live
                addr_name = "тетрадь"
            else:
                here, here_live = self_all, self_live
                addr_name = name
            #: СТОЯЧАЯ претензия — та, чей номер и есть ЖИВОЙ заказ тетради
            #: СЕГОДНЯ. Остальные суть записи о ПРОШЛОМ: когда их писали, они
            #: были верны. Склей два рода — и дверь кричала бы о всей истории
            #: ротаций, то есть кричала бы ВСЕГДА (урок ADR-1073: краснота на
            #: ВЕРНОМ состоянии учит отключать сторожа).
            #:
            #: ⚠️ ВИСЯЧАЯ ссылка этой осью НЕ СУДИТСЯ и всегда СТОЯЧАЯ, и это
            #: несущая половина: номера, которого нет НИГДЕ, не было никогда —
            #: записью о прошлом такая претензия быть НЕ МОЖЕТ. Авария 21.12
            #: ровно такова (`G1280` нигде), а живым заказом карточки был
            #: `G1279` — то есть по совпадению с живым номером сама авария
            #: прочлась бы как «о ПРОШЛОМ», и дверь промолчала бы о том, ради
            #: чего написана. Вопрос «был ли номер когда-нибудь» и вопрос «тот
            #: ли это номер, что живёт сейчас» — РАЗНЫЕ.
            row["standing"] = number in card_live
            if number in here:
                row["live_at_address"] = number in here_live
                base["resolved"].append(row)
                continue
            elsewhere = [place for place in where.get(number, [])
                         if place != addr_name]
            if elsewhere:
                row["found_at"] = elsewhere
                base["misaddressed"].append(row)
            else:
                row["standing"] = True
                base["dangling"].append(row)
    return base


def has_findings(v: dict) -> bool:
    """Находка — ВИСЯЧАЯ ссылка либо НЕ ТОТ АДРЕС. Роды не складываются."""
    return bool(v["dangling"]) or bool(v["misaddressed"])


def _render(v: dict, whence: str) -> None:
    print(f"охват: {whence}")
    print(f"ССЫЛКА ВПЕРЁД ИЗ АРХИВА В КАРТОЧКУ — архивов прочитано: "
          f"{v['archives']}")
    live_at = sum(1 for r in v["resolved"] if r.get("live_at_address"))
    print(f"  претензий ОБЪЯВЛЕННОЙ формы: {v['claims']} · слабая ось "
          f"(верхняя граница): {v['weak']}")
    print(f"  адресат ЕСТЬ по названному адресу: {len(v['resolved'])} "
          f"(из них в ЖИВОЙ форме {live_at}, заглушкой "
          f"{len(v['resolved']) - live_at} — заглушка адресатом ЯВЛЯЕТСЯ)")
    print(f"  адрес НЕ НАЗВАН: {len(v['address_unnamed'])} (НЕ ИЗМЕРЕНО, "
          f"нулём не считается) · ЦИТАТА формы: {len(v['cited'])} "
          f"(названный род, НЕ находка)")
    #: Печатается ВСЕГДА, в том числе нулём: «0 страниц сверх предмета» есть
    #: ЗАМЕР совпадения предмета со вселенной, а молчание было бы неотличимо от
    #: «вселенную не спрашивали вовсе» (ADR-1331, инв. #17).
    print(f"  вселенная разрешения сверх предмета: {v['resolve_pages']} "
          f"страниц(ы) — их заголовки ИЩУТСЯ, претензии НЕ читаются")
    acute = [r for r in v["dangling"] + v["misaddressed"] if r.get("standing")]
    past = [r for r in v["dangling"] + v["misaddressed"]
            if not r.get("standing")]
    print(f"  находок: СТОЯЧИХ {len(acute)} (ссылка на СЕГОДНЯШНИЙ живой "
          f"заказ) · записей о ПРОШЛОМ {len(past)} (названный долг)")
    for row in acute + past:
        mark = "🚨 СТОЯЧАЯ" if row.get("standing") else "◻️ о ПРОШЛОМ"
        addr = "тетрадь" if row["address"] == "card" else "тот же архив"
        if "found_at" in row:
            print(f"  {mark} НЕ ТОТ АДРЕС  {row['archive']}:{row['line']} "
                  f"посылает за {row['number']} в {addr}, а заголовок лежит "
                  f"в: {', '.join(row['found_at'])} — «{row['sentence']}»")
        else:
            print(f"  {mark} ВИСЯЧАЯ ССЫЛКА  {row['archive']}:{row['line']} "
                  f"называет {row['number']} по адресу {addr}, а заголовка "
                  f"НЕТ НИГДЕ в охвате ни в одной форме — «{row['sentence']}»")
    for why in v["unmeasured"]:
        print(f"  [НЕ ИЗМЕРЕНО] {why}")
    if v["claims"]:
        print(f"  ВИЛКА населения: {v['claims']} … {v['weak']} — слабая ось "
              f"есть ВЕРХНЯЯ граница, а не находка")
    if not has_findings(v) and not v["unmeasured"] and not v["address_unnamed"]:
        print("  ✅ каждая ссылка вперёд ведёт туда, куда послали")
    print("— прибор только ЧИТАЕТ: карточек не двигает (инв. #14), ни "
          "risk-логики, ни data/ —")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="ССЫЛКА ВПЕРЁД ИЗ АРХИВА В КАРТОЧКУ — существует ли "
                    "адресат по НАЗВАННОМУ адресу")
    ap.add_argument("--repo-root", default=None,
                    help="корень дерева для умолчаний; по умолчанию дерево "
                         "ЗАПУЩЕННОГО прибора (ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--archive-glob", default=None,
                    help=f"охват архивов; умолчание {ARCHIVE_GLOB}")
    ap.add_argument("--resolve-glob", default=None,
                    help="ВСЕЛЕННАЯ РАЗРЕШЕНИЯ: где ИЩЕТСЯ заголовок адресата "
                         f"(претензии оттуда НЕ читаются); умолчание — предмет "
                         f"плюс {ARCHIVE_GLOB} (ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--card", default=None,
                    help="путь к тетради; умолчание — карточка ADR-1206")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = (Path(args.repo_root) if args.repo_root
            else Path(__file__).resolve().parents[1])
    glob = args.archive_glob or ARCHIVE_GLOB
    card = Path(args.card) if args.card else root / NOTEBOOK_REL

    #: ВСЕЛЕННАЯ РАЗРЕШЕНИЯ (ADR-1331). Умолчание — предмет ПЛЮС объявленный
    #: охват архивов: при предмете-умолчании объединение равно ему самому, то
    #: есть прежний зов отвечает ДО БАЙТА тем же; при расширенном предмете
    #: архивы из вселенной больше НЕ УХОДЯТ, и `misaddressed` перестаёт
    #: схлопываться в `dangling`.
    resolve_glob = args.resolve_glob or ARCHIVE_GLOB
    whence = (f"дерево {root} · архивы {glob}"
              f"{' (умолчание)' if args.archive_glob is None else ' (вход)'}"
              f" · вселенная разрешения {resolve_glob}"
              f"{' (умолчание)' if args.resolve_glob is None else ' (вход)'}"
              f" · тетрадь {card}"
              f"{' (умолчание)' if args.card is None else ' (вход)'}")

    door, door_why = _successor_door(Path(__file__).resolve().parent)

    archives = []
    for path in sorted(root.glob(glob)):
        text, why = read_text(path)
        archives.append((str(path.relative_to(root)), text, why))

    resolve = []
    for path in sorted(root.glob(resolve_glob)):
        text, why = read_text(path)
        resolve.append((str(path.relative_to(root)), text, why))

    card_numbers, card_why = None, None
    card_text, card_read_why = read_text(card)
    if card_text is None:
        card_why = card_read_why
    elif door is not None:
        allnum, live = headings(card_text, door)
        if not allnum:
            card_why = (f"в тетради {card} ни одного заголовка `### Заказ "
                        f"G<номер>` — что ЯВЛЯЕТСЯ заказом, НЕ ИЗМЕРЕНО")
        else:
            card_numbers = (allnum, live)

    v = verdict(archives, card_numbers, door=door, card_why=card_why,
                resolve=resolve)
    if door is None:
        v["unmeasured"] = [door_why]

    if args.json:
        print(json.dumps(dict(v, whence=whence), ensure_ascii=False, indent=2))
    else:
        _render(v, whence)
        if has_findings(v) and v["unmeasured"]:
            print("нижняя граница СКАЗАНА: находки измерены, рядом есть НЕ "
                  "ИЗМЕРЕНО — код 1 отдаётся находкам, а не тишине")

    #: Находка старше «не измерено»: она ИЗМЕРЕННЫЙ факт, и спрятать её за
    #: кодом «не измерено» значило бы потерять её у читателя `$?`.
    if has_findings(v):
        return 1
    return 2 if (v["unmeasured"] or v["address_unnamed"]) else 0


if __name__ == "__main__":
    sys.exit(main())
