#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПЕРЕПИСЬ ФОРМ ЗАГОЛОВКА — чем именно страница ОБЪЯВЛЯЕТ свой раздел.

ЗАЧЕМ. Ось СУБЪЕКТА ПРАВКИ (ADR-1375) спрашивает «то же ли это ДЕЛО», и с
ADR-1376 у разметки есть грамматика имён: единица — НОМЕР РЕЕСТРА, названный
заголовком (``Заказ:G1328``, ``Цикл:#1565``, ``ADR:1376``,
``Сессия:cycle-70036``). Реестров ЧЕТЫРЕ, и сам ADR-1376 назвал свой предел
вслух: **население номеров за их пределами НЕ ИЗМЕРЕНО**, а снятая им верхняя
граница — «по 3682 страницам заголовков 37 842, имя опознано у 7 106 (18 %), НЕ
опознано у 30 736» — есть ВЕРХНЯЯ ГРАНИЦА формы, а не её замер: сколько из этих
тридцати тысяч объявляют раздел ИНАЧЕ (имя файла, дата, номер документа,
идентификатор кода), а сколько не объявляют ничего, из того числа не следует.

**Разница существенна, и ошибается она в ОПАСНУЮ сторону.** Заголовок,
объявляющий предмет формой, которой ось не знает, попадает у неё в род
``no_subject`` — «дерево не объявляет имён вовсе», то есть в ИЗМЕРЕННЫЙ НОЛЬ.
Ось при этом молчит ВЕРНО по своей мерке и МИМО по предмету: имя есть, спросили
не тем. Отличить «имени нет» от «имя есть, и оно не нашей грамматики» счётом
неопознанных заголовков НЕЛЬЗЯ — нужна ПЕРЕПИСЬ ФОРМ, и ею написан этот прибор
(заказ G1329 п. 1 (1): «мерить это надо ПЕРЕПИСЬЮ форм, а не глазами»).

ЧТО ЗДЕСЬ ПРЕДМЕТ, А ЧТО НЕТ. Формы делятся не по удобству, а по тому, что они
ОБЪЯВЛЯЮТ, и деление проходит по ОДНОМУ вопросу: **различает ли эта форма две
страницы**.

* **ИДЕНТИЧНОСТЬ** — форма называет ПРЕДМЕТ (номер реестра, файл, символ кода,
  день, документ). Такую форму ось обязана уметь спрашивать, и формы сверх
  реестра суть ПРЕДМЕТ этой переписи — НИЖНЯЯ граница класса «ось субъекта
  слепа к этой форме имени».
* **НЕ ИДЕНТИЧНОСТЬ** — форма называет ПОЗИЦИЮ (``6.``, ``§8``, ``4.2``) либо
  РОЛЬ раздела в шаблоне (``Как понять, что готово``). Две страницы с разделом
  ``## 3.`` говорят о РАЗНОМ, а тысяча карточек с разделом «Как понять, что
  готово» — об одном и том же месте в шаблоне, а не об одном предмете. Учить
  ось такой форме значило бы объявить КАЖДУЮ карточку одним субъектом с каждой
  другой, то есть вернуть ровно тот дефект, против которого ADR-1376 написан.
* **НЕ РАЗОБРАНО** — третий исход (инв. #17). Нулём он не считается и
  схлопывать его во «второй» нельзя: за ним может стоять ещё одна форма
  идентичности, и именно поэтому население называется ВИЛКОЙ, а не числом.

**РУБРИКА ОПОЗНАЁТСЯ ПОВТОРЯЕМОСТЬЮ, А НЕ СЛОВАРЁМ.** Список слов («Решение»,
«Приёмка», «Контекст») был бы догадкой о шаблонах, и он гнил бы с каждым новым
шаблоном. Повторяемость же есть ЗАМЕР той самой границы, по которой идёт
деление: заголовок, встреченный на ``K`` разных страницах охвата, не различает
их ПО ПОСТРОЕНИЮ, то есть идентичностью быть не может. Порог ``K`` — ВХОД, и он
ПЕЧАТАЕТСЯ.

**ПОРЯДОК ВОПРОСОВ ОБЪЯВЛЕН, И ПЕРВОЕ СОВПАДЕНИЕ ПОБЕЖДАЕТ.** Идентичность
спрашивается РАНЬШЕ позиции и роли: «4.2 Модель стоимости хода
(``_move_cost_usd``)» объявляет и позицию, и символ, и предметом тут является
символ — позиция у него служебная. Обратный порядок утопил бы находку в
``ordinal``.

**НОМЕР РЕЕСТРА СПРАШИВАЕТСЯ ЕДИНСТВЕННОЙ ДВЕРЬЮ** оси
(``edit_subject_provenance_census.names_by_grammar``), а не копией её образцов.
Разойдись копия с осью — перепись мерила бы населението НЕ ТОЙ оси, и «ось
этого не знает» стало бы утверждением о мерке, а не о мире.

**ГОЛОВА ПУТИ СВЕРЯЕТСЯ С ДЕРЕВОМ, А НЕ СО СПИСКОМ ИЗ ГОЛОВЫ.** Какие имена
верхнего уровня у репозитория есть — вопрос к репозиторию; зашитый перечень
устарел бы молча и назвал бы путём любую строку с косой чертой. Перечень
ИЗМЕРЕН и ПЕЧАТАЕТСЯ.

ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, КОТОРОГО ТРЕБУЕТ ЗАКАЗ. Форма, которую ось когда-нибудь
выучит, обязана на ШТАТНОЙ РОТАЦИИ давать ``same_subject``: ротация, сменившая
один лишь СТАТУС заголовка, предметом не является, и мера, краснеющая на ней,
учит себя игнорировать (это и есть урок ADR-1376 про грамматику СТРОКИ). Ось
``--rotation-control BEFORE AFTER PATH`` отвечает на этот вопрос ПОФОРМЕННО и
ДО всякой проводки: какая форма на настоящей ротации молчит (безопасна к
проводке), а какая рождает новое имя (шумна). Вердикта переписи она не меняет —
это отдельное наблюдение, и печатается оно отдельно.

ЧЕГО ПРИБОР НЕ ОТВЕЧАЕТ. Он судит ФОРМУ, а не ОСМЫСЛЕННОСТЬ: заголовок
``## scripts/net_does_not_exist.py`` он назовёт путём, потому что форма пути у
него есть, и правда ли такой файл существует — другой вопрос. Охват ОБЪЯВЛЕН
(``*.md``), и население за ним НЕ ИЗМЕРЕНО — это граница ОХВАТА, а не замер её
пустоты. Прибор ничего не чинит и ни одного байта не пишет.

СУЖЕНИЕ ВИЛКИ СО СТОРОНЫ ``unclassified`` (ADR-1378, заказ G1330 п. 1 (1)).
Замер ADR-1377 назвал вилку **2 683 … 14 629** и сказал вслух, что верхний её
конец — ``unclassified`` (11 946) — есть ВЕРХНЯЯ ГРАНИЦА формы, а не её замер:
за неразобранным может стоять ещё одна форма ИДЕНТИЧНОСТИ. Сузить вилку можно
только с этой стороны и только ОДНОЙ объявленной формой за раз.

Форма, добавленная ADR-1378, — **НОМЕР ЧУЖОГО РЕЕСТРА**
(:data:`FORM_FOREIGN`): заглавная приставка, дефис, цифры — ``AP-001``,
``INT-01``, ``RM-TRUTH-01``, ``ADR-YL-008``, ``MP-384``, ``KI-004``,
``RFC-054``, ``ERC-4626``. Это РОВНО та же природа, что у четырёх реестров оси
(``ADR-1325``, ``Заказ G1328``), только реестр другой, и ADR-1376 назвал этот
предел вслух: «население номеров ЗА их пределами НЕ ИЗМЕРЕНО».

**Спрашивается она ВТОРОЙ, сразу за реестром оси, и порядок тут — не вкус.**
Обобщённая форма включает номера САМОЙ оси (``ADR-1325`` подходит под неё
дословно), и спроси её первой — 3 981 заголовок из рода ``registry`` уехал бы в
«ось этого не знает», то есть мера соврала бы в ОПАСНУЮ сторону, раздув предмет
вчетверо. Замер движения (вершина ``692b944b4``, охват ``**/*.md``): формой
опознаются 4 285 заголовков, из них **3 981 остаются ``registry``** (первое
совпадение побеждает), а приходят **304**: 196 из ``unclassified``, 47 из
``date``, 27 из ``code_name``, 17 из ``rubric``, 15 из ``ordinal``, 2 из
``path``.

**Ложных срабатываний на охвате ИЗМЕРЕНО НОЛЬ.** Все 304 заголовка разобраны
поимённо: 45 приставок (``MP`` 57 · ``ADR-YL`` 52 · ``RM-TRUTH`` 31 · ``AP`` 18
· ``INT`` 16 · ``AUDIT`` 15 …), и каждая есть настоящий реестр — антипаттерны,
книга намерений владельца, находки аудита, известные дефекты, RFC, стандарты
ERC. Ни одного «T-10» в смысле «минус десять» и ни одного диапазона.

⚠️ **ЧТО ПРОВЕРЕНО И ОТВЕРГНУТО, и отвергнуто ЗАМЕРОМ, а не вкусом.** Второй
кандидат на сужение выглядел крупнее: решётка и ДВЕ цифры — «номер цикла,
которого ось не знает» (её образец требует трёх-пяти цифр), и внутри ``unclassified`` таких
заголовков **287**. Разбор поимённо показал, что номером цикла из них не
является НИ ОДИН: это ``инв. #14``, ``инв. #16``, ``инв. #17`` — ссылки на
ИНВАРИАНТ, то есть на РОЛЬ правила, а не на предмет страницы. Выучи ось такой
форме — и каждая страница, сославшаяся на инвариант #17, объявила бы себя одним
субъектом с каждой другой: ровно тот дефект, против которого написан ADR-1376.
Форму отвергает ЗАМЕР населения, а не чутьё, и записана она здесь затем, чтобы
следующий цикл не «сузил вилку» на 287 ложных.

**ЕДИНИЦА ПОЛОЖИТЕЛЬНОГО КОНТРОЛЯ У ЭТОЙ ФОРМЫ — НОМЕР, А НЕ СТРОКА
ЗАГОЛОВКА**, и это несущая половина ADR-1378. Контроль (:func:`rotation_control`)
берёт у форм-не-реестров ТЕКСТ заголовка целиком, потому что своего имени у
них нет; у формы, которая номер ОБЪЯВЛЯЕТ, такая единица вернула бы дефект
ADR-1376 с новой стороны — строка несёт СТАТУС, и штатная ротация
(``INT-04 · …`` → ``INT-04 · … (закрыт)``) рождала бы «новое имя» каждый день.
Имя поэтому добывается дверью :func:`foreign_registry_names` и несёт ПРИСТАВКУ
(``AP:001``, ``ADR-YL:008``): номера разных реестров совпадают, и склеить
``AUDIT-002`` с ``MON-002`` значило бы объявить субъект известным там, где
вершина знает другое. Разница ИЗМЕРЕНА на живой истории носителей формы, а не
предположена, и печатается она обеими единицами сразу.

Коды возврата: 0 — ЗАМЕР НУЛЯ (ни одной формы идентичности сверх реестра) ·
1 — ПРЕДМЕТ НАЗВАН · 2 — НЕ ИЗМЕРЕНО с названной причиной.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

#: Охват по умолчанию. ВХОД (`--surface`), и умолчание ПЕЧАТАЕТСЯ: урок ADR-1219
#: («охват — вход, а не константа») и ADR-1332.
DEFAULT_SURFACE = ("**/*.md",)

#: Каталоги, которые охват не перечисляет НИКОГДА: это не страницы дерева, а
#: его служебное нутро и чужой ввоз. Названо, чтобы «страниц 3908» не зависело
#: от того, лежит ли рядом распакованный `node_modules`.
SKIP_DIRS = (".git", "node_modules", ".venv", "__pycache__", "dist", ".astro")

#: Порог РУБРИКИ по умолчанию: заголовок, встреченный на стольких РАЗНЫХ
#: страницах охвата, их не различает, то есть идентичностью не является. Два —
#: наименьшее число, при котором различение уже провалено. ВХОД, ПЕЧАТАЕТСЯ.
DEFAULT_RUBRIC_PAGES = 2

#: Рода формы. Порядок кортежа ЕСТЬ порядок вопросов, и он ПЕЧАТАЕТСЯ: первое
#: совпадение побеждает, а идентичность спрашивается раньше позиции и роли.
FORM_REGISTRY = "registry"          # номер реестра — ось ADR-1376 ЗНАЕТ
FORM_FOREIGN = "foreign_registry"   # номер ЧУЖОГО реестра — ИДЕНТИЧНОСТЬ
FORM_PATH = "path"                  # имя файла дерева — ИДЕНТИЧНОСТЬ
FORM_CODE = "code_name"             # идентификатор кода — ИДЕНТИЧНОСТЬ
FORM_DATE = "date"                  # календарная отметка — ИДЕНТИЧНОСТЬ
FORM_DOC = "doc_number"             # номер нумерованного документа — ИДЕНТИЧНОСТЬ
FORM_ORDINAL = "ordinal"            # позиция в странице — НЕ идентичность
FORM_RUBRIC = "rubric"              # роль раздела в шаблоне — НЕ идентичность
FORM_NONE = "unclassified"          # НЕ РАЗОБРАНО — третий исход
FORM_UNMEASURED = "unmeasured"      # дверь оси не ответила — НЕ ИЗМЕРЕНО

#: Формы, объявляющие ИДЕНТИЧНОСТЬ. Ось ADR-1376 знает из них РОВНО ОДНУ
#: (`registry`), и разность этих двух множеств есть ПРЕДМЕТ переписи.
IDENTITY_FORMS = (FORM_REGISTRY, FORM_FOREIGN, FORM_PATH, FORM_CODE,
                  FORM_DATE, FORM_DOC)

#: Формы идентичности, которых ось НЕ спрашивает НИ ОДНИМ образцом. Это и есть
#: НИЖНЯЯ граница класса «ось субъекта слепа к этой форме имени».
SUBJECT_FORMS = (FORM_FOREIGN, FORM_PATH, FORM_CODE, FORM_DATE, FORM_DOC)

#: ⚠️ ОБРАЗЦЫ ЖИВУТ СТРОКАМИ, А НЕ `re.compile`: сторож «прибор не ИСПОЛНЯЕТ
#: байты, которые судит» банит ИМЯ `compile`, и он прав по предмету. `re`
#: кэширует образцы сам.
#:
#: Заголовок разметки и ограждённый блок спрашиваются ТЕМИ ЖЕ образцами, что у
#: оси (`MARKUP_HEADING` / `MARKUP_FENCE`): перепись обязана видеть РОВНО те
#: заголовки, которые видит ось, иначе её «не опознано» было бы о другом
#: множестве.

#: Календарная отметка. `dd.mm` требует ДВУХ цифр с каждой стороны и разумных
#: границ: иначе «4.2 Модель стоимости» читалось бы датой, а это ПОЗИЦИЯ.
DATE_PATTERNS = (
    r"\b\d{4}-\d{2}-\d{2}\b",
    r"\b\d{4}-W\d{2}\b",
    r"\b(?:0[1-9]|[12]\d|3[01])\.(?:0[1-9]|1[0-2])\.\d{4}\b",
    r"\b(?:0[1-9]|[12]\d|3[01])\.(?:0[1-9]|1[0-2])\b",
)

#: Номер ЧУЖОГО реестра (ADR-1378): заглавная приставка (возможно составная,
#: через дефис), дефис, НЕ МЕНЬШЕ ДВУХ цифр — `AP-001`, `INT-01`,
#: `RM-TRUTH-01`, `ADR-YL-008`, `MP-384`, `KI-004`, `RFC-054`, `ERC-4626`.
#:
#: ⚠️ ДВЕ ЦИФРЫ — НЕ КРУГЛОЕ ЧИСЛО, А ГРАНИЦА ФОРМЫ. Одна цифра впустила бы
#: диапазоны и подписи шкал (`B-5`, `P-0`), у которых номера реестра нет вовсе;
#: замер на охвате при пороге ДВУХ цифр дал 45 приставок и НИ ОДНОГО ложного
#: срабатывания.
#:
#: ⚠️ ПРИСТАВКА ВХОДИТ В ИМЯ. Номера разных реестров совпадают (`AUDIT-002` и
#: `MON-002` — разные предметы), и склеить их значило бы объявить субъект
#: известным вершине там, где вершина знает ДРУГОЕ. Это дословно правило
#: `MARKUP_REGISTRIES` у оси, перенесённое вместе с его причиной.
FOREIGN_REGISTRY_PATTERN = r"\b([A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*)-(\d{2,})\b"

#: Номер нумерованного документа `docs/NN_*` — идентичность ДОКУМЕНТА, и форма
#: у неё своя: две цифры, подчёркивание, латинское слово.
DOC_NUMBER_PATTERN = r"\b(\d{2})_[A-Za-z][A-Za-z0-9_]*"

#: Порядковый номер раздела — ПОЗИЦИЯ. Четыре подформы, и каждая названа:
#: `6. `, `§8`, `4.2 `, `(а) ` / `п. 3`.
ORDINAL_PATTERNS = (
    r"^\d{1,2}[.)]\s",
    r"§\s*\d+",
    r"^\d{1,2}\.\d{1,2}[.)]?\s",
    r"^\(\s*[а-яёa-z0-9]{1,3}\s*\)\s",
    r"\bп\.\s*\d+",
)

#: Идентификатор кода. ЧЕТЫРЕ подформы, каждая названа; ошибаться мера обязана
#: в сторону НАХОДКИ (урок ADR-479 «правило намеренно ГРУБОЕ»), поэтому сюда
#: входит и голый `SCREAMING_SNAKE`, и `snake_case`, и вызов `имя()`.
CODE_IN_BACKTICKS = r"`([^`]+)`"
CODE_SCREAMING = r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b"
CODE_SNAKE = r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b"
CODE_CALL = r"\b[A-Za-z_][A-Za-z0-9_]*\(\)"

#: Какие суффиксы делают токен с косой чертой ПУТЁМ, даже если его голова
#: дереву неизвестна. Голова всё равно спрашивается у дерева — это второй
#: признак, а не замена первому.
PATH_SUFFIXES = (".py", ".json", ".md", ".yml", ".yaml", ".sh", ".js",
                 ".astro", ".jsonl", ".txt", ".toml", ".cfg")

#: Сколько представителей рода печатается поимённо. Остальные — числом: родов
#: с десятками тысяч вхождений здесь два, и строка на каждое превратила бы
#: отчёт в нечитаемую простыню (урок #367).
SAMPLES_NAMED = 6


def axis_door():
    """ЕДИНСТВЕННАЯ дверь к грамматике имён оси — ввозится, а не копируется.

    Возвращает (модуль, причина-НЕ-ИЗМЕРЕНО). Исключение НЕ поднимается:
    «прибор оси не ввезён» обязано дойти до читателя третьим исходом, а не
    падением.
    """
    try:
        import edit_subject_provenance_census as axis
    except Exception as exc:                                # noqa: BLE001
        return None, (f"прибор оси субъекта не ввезён ({exc}) — номер реестра "
                      f"спросить НЕЧЕМ, и своей копии образцов у переписи нет "
                      f"намеренно: она мерила бы не ту ось")
    for name in ("MARKUP_HEADING", "MARKUP_FENCE", "names_by_grammar",
                 "GRAMMAR_MARKUP"):
        if not hasattr(axis, name):
            return None, (f"у прибора оси нет двери {name!r} — перепись мерила "
                          f"бы СВОЮ грамматику вместо грамматики оси")
    return axis, None


def tree_heads(root):
    """ИЗМЕРЕННЫЙ перечень имён верхнего уровня дерева (головы путей).

    Зашитый список устарел бы молча; поэтому голова пути сверяется с тем, что в
    дереве ЕСТЬ, и перечень ПЕЧАТАЕТСЯ.
    """
    try:
        names = sorted(n for n in os.listdir(root) if not n.startswith("."))
    except OSError as exc:                                  # noqa: BLE001
        return (), f"перечень верхнего уровня не прочитан ({exc}) — НЕ ИЗМЕРЕНО"
    return tuple(names), None


#: Сколько значений отдаёт дверь оси. ⚠️ ФОРМА ВОЗВРАТА СПРАШИВАЕТСЯ У ДВЕРИ,
#: А НЕ УГАДЫВАЕТСЯ: `names_by_grammar` отдаёт ТРОЙКУ `(имена, подробности,
#: причина)`, и первая редакция этой переписи проверяла её на истинность
#: ЦЕЛИКОМ — непустой кортеж истинен ВСЕГДА, поэтому все 40 168 заголовков
#: получили род `registry`, а замер дня вышел «ЗАМЕР НУЛЯ» при настоящих
#: тридцати двух тысячах. Арность поэтому СВЕРЯЕТСЯ, и расхождение есть
#: НЕ ИЗМЕРЕНО с названной причиной, а не молчаливая подстановка.
AXIS_DOOR_ARITY = 3


def _registry_names(axis, text):
    """(имена, причина-НЕ-ИЗМЕРЕНО) — номер реестра дверью оси, без копии.

    Исключение НЕ поднимается: «дверь не ответила» обязано дойти до читателя
    третьим исходом.
    """
    try:
        got = axis.names_by_grammar(axis.GRAMMAR_MARKUP, "# " + text,
                                    where="заголовок")
    except Exception as exc:                                # noqa: BLE001
        return frozenset(), (f"дверь оси не ответила о заголовке "
                             f"{text[:60]!r} ({exc}) — НЕ ИЗМЕРЕНО")
    if not isinstance(got, tuple) or len(got) != AXIS_DOOR_ARITY:
        return frozenset(), (f"дверь оси отдала не {AXIS_DOOR_ARITY} значения, "
                             f"а {type(got).__name__}/{len(got) if isinstance(got, tuple) else '?'}"
                             f" — форма возврата РАЗОШЛАСЬ с объявленной, и "
                             f"угадывать её перепись не станет: НЕ ИЗМЕРЕНО")
    names, _detail, why = got
    if why:
        return frozenset(), f"дверь оси: {why}"
    return frozenset(names), None


def foreign_registry_names(text):
    """ИМЕНА чужих реестров, объявленные заголовком: ``{ПРИСТАВКА}:{НОМЕР}``.

    ЕДИНСТВЕННАЯ дверь к имени этой формы, и заведена она ради ПОЛОЖИТЕЛЬНОГО
    КОНТРОЛЯ: единица сравнения у формы, которая номер ОБЪЯВЛЯЕТ, есть НОМЕР, а
    не строка заголовка. Возьми строку — и штатная ротация (`INT-04 · …` →
    `INT-04 · … (закрыт)`) рождала бы «новое имя» каждый день, то есть вернулся
    бы дефект ADR-1376 с новой стороны. Разница ИЗМЕРЕНА на живой истории
    носителей формы: 157 страниц, 422 пары вершин, где форма видна, — **4**
    пары, где СТРОКА рождает имя, а НОМЕР молчит (и ни одной обратной).

    Имя несёт ПРИСТАВКУ по той же причине, по какой её несут имена оси: номера
    разных реестров совпадают.
    """
    return frozenset(f"{prefix}:{number}" for prefix, number
                     in re.findall(FOREIGN_REGISTRY_PATTERN, text))


def _is_path(text, heads):
    """Форма ПУТИ: токен с косой чертой, чья ГОЛОВА дереву известна либо чей
    суффикс есть суффикс кода. Второй признак нужен затем, что страница вправе
    назвать путь дерева, которого рядом нет (чужой клон, архив)."""
    for tok in re.findall(r"[A-Za-z0-9_./-]*/[A-Za-z0-9_./-]+", text):
        head = tok.strip("`").lstrip("./").split("/", 1)[0]
        if head and head in heads:
            return True
        if any(tok.endswith(suf) for suf in PATH_SUFFIXES):
            return True
    return False


def _is_code_name(text):
    """Форма ИДЕНТИФИКАТОРА КОДА — четыре подформы, каждая названа."""
    for inner in re.findall(CODE_IN_BACKTICKS, text):
        if re.search(CODE_SCREAMING, inner) or re.search(CODE_SNAKE, inner) \
                or re.search(CODE_CALL, inner):
            return True
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", inner.strip()):
            return True
    if re.search(CODE_SCREAMING, text):
        return True
    if re.search(CODE_SNAKE, text):
        return True
    if re.search(CODE_CALL, text):
        return True
    return False


def classify(text, *, axis, heads, rubric_pages, pages_seen):
    """(род, причина) формы ОДНОГО заголовка.

    Первое совпадение побеждает; порядок вопросов объявлен кортежем
    `FORM_ORDER` и ПЕЧАТАЕТСЯ. Причина не пуста РОВНО у рода
    `FORM_UNMEASURED` — «дверь оси не ответила» обязано дойти до читателя
    третьим исходом, а не стать молчаливым `unclassified` (инв. #17): иначе
    отказ двери был бы неотличим от измеренного «форма не опознана»."""
    if axis is not None:
        names, why = _registry_names(axis, text)
        if why:
            return FORM_UNMEASURED, why
        if names:
            return FORM_REGISTRY, None
    # Чужой реестр спрашивается ВТОРЫМ, сразу за реестром оси, и порядок тут не
    # вкус: обобщённая форма включает номера САМОЙ оси (`ADR-1325` подходит под
    # неё дословно), и спроси её первой — 3981 заголовок уехал бы из рода
    # `registry` в «ось этого не знает», раздув предмет вчетверо. Перед путём,
    # символом и датой она стоит потому, что номер реестра есть идентичность
    # РАЗДЕЛА, а путь/символ/дата в таком заголовке — его содержание
    # (`AUDIT-001: 254 local ``_atomic_write`` implementations`).
    if foreign_registry_names(text):
        return FORM_FOREIGN, None
    if _is_path(text, heads):
        return FORM_PATH, None
    if _is_code_name(text):
        return FORM_CODE, None
    for pat in DATE_PATTERNS:
        if re.search(pat, text):
            return FORM_DATE, None
    if re.search(DOC_NUMBER_PATTERN, text):
        return FORM_DOC, None
    for pat in ORDINAL_PATTERNS:
        if re.search(pat, text):
            return FORM_ORDINAL, None
    if pages_seen >= rubric_pages:
        return FORM_RUBRIC, None
    return FORM_NONE, None


#: Порядок вопросов. Объявлен ОДНИМ кортежем и печатается: разойдись он с телом
#: `classify`, читатель судил бы о мерке, которой нет.
FORM_ORDER = (FORM_REGISTRY, FORM_FOREIGN, FORM_PATH, FORM_CODE, FORM_DATE,
              FORM_DOC, FORM_ORDINAL, FORM_RUBRIC, FORM_NONE, FORM_UNMEASURED)


def headings_of(text, axis):
    """Заголовки страницы — ТЕМИ ЖЕ образцами, что у оси.

    Ограждённый блок заголовков не содержит: `### …` внутри лога есть байты
    улики, а не раздел страницы (правило оси, перенесённое дословно вместе с
    её образцом).
    """
    out = []
    inside = False
    for num, line in enumerate(text.splitlines(), 1):
        if re.match(axis.MARKUP_FENCE, line):
            inside = not inside
            continue
        if inside:
            continue
        m = re.match(axis.MARKUP_HEADING, line)
        if m:
            out.append((num, m.group(1).strip()))
    return out


def _matches(rel, pat):
    r"""Совпадает ли путь ОТНОСИТЕЛЬНО дерева с образцом охвата.

    ⚠️ `fnmatch` не знает про `**`: он переводит `**/*.md` в `.*/.*\.md`, то
    есть ТРЕБУЕТ косую черту, и страница в КОРНЕ дерева под такой охват не
    попадает ВОВСЕ. Первая редакция этой переписи так потеряла все страницы
    верхнего уровня (`CLAUDE.md` в их числе), и потеря была МОЛЧАЛИВОЙ: число
    «страниц 3879» выглядело замером охвата. Поэтому приставка `**/` значит
    «ноль или больше каталогов», и образец спрашивается ОБЕИМИ формами.
    """
    import fnmatch
    if fnmatch.fnmatch(rel, pat):
        return True
    if pat.startswith("**/") and fnmatch.fnmatch(rel, pat[3:]):
        return True
    return False


def _walk(root, patterns):
    """Страницы охвата. Возвращает (пути, причины-НЕ-ИЗМЕРЕНО)."""
    import fnmatch
    unmeasured = []
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            for pat in patterns:
                if _matches(rel, pat):
                    found.append(full)
                    break
    if not found:
        unmeasured.append(
            f"охват {list(patterns)!r} не дал НИ ОДНОЙ страницы в {root} — "
            f"это НЕ «предмета нет», а НЕ ИЗМЕРЕНО по этому охвату")
    return sorted(set(found)), unmeasured


def census(root, patterns, *, rubric_pages=DEFAULT_RUBRIC_PAGES):
    """Перепись форм заголовка по охвату. Ничего не пишет и не исполняет."""
    root = os.path.abspath(root)
    axis, axis_why = axis_door()
    heads, heads_why = tree_heads(root)
    report = {
        "root": root,
        "surface": list(patterns),
        "rubric_pages": rubric_pages,
        "form_order": list(FORM_ORDER),
        "identity_forms": list(IDENTITY_FORMS),
        "subject_forms": list(SUBJECT_FORMS),
        "tree_heads": list(heads),
        "pages": 0, "headings": 0,
        "tally": {name: 0 for name in FORM_ORDER},
        "samples": {name: [] for name in FORM_ORDER},
        "unmeasured": [c for c in (axis_why, heads_why) if c],
    }
    if axis is None:
        return report

    paths, why = _walk(root, patterns)
    report["unmeasured"] += why

    # Первый проход — тексты заголовков и число РАЗНЫХ страниц у каждого.
    # Повторяемость есть ЗАМЕР охвата, поэтому проходов два: род рубрики нельзя
    # назвать, не дочитав охват до конца.
    rows = []
    pages_of = collections.defaultdict(set)
    for path in paths:
        rel = os.path.relpath(path, root)
        try:
            raw = open(path, "rb").read()
        except OSError as exc:                              # noqa: BLE001
            report["unmeasured"].append(f"{rel}: страница не прочитана ({exc})"
                                        f" — НЕ ИЗМЕРЕНО")
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            report["unmeasured"].append(f"{rel}: байты не декодируются "
                                        f"({exc.reason}) — НЕ ИЗМЕРЕНО")
            continue
        report["pages"] += 1
        for num, head in headings_of(text, axis):
            rows.append((rel, num, head))
            pages_of[head].add(rel)

    # Второй проход — род каждого заголовка.
    for rel, num, head in rows:
        report["headings"] += 1
        kind, why = classify(head, axis=axis, heads=heads,
                             rubric_pages=rubric_pages,
                             pages_seen=len(pages_of[head]))
        report["tally"][kind] += 1
        if why and len(report["unmeasured"]) < 200:
            report["unmeasured"].append(f"{rel}:{num}: {why}")
        if len(report["samples"][kind]) < SAMPLES_NAMED:
            report["samples"][kind].append(
                {"path": rel, "line": num, "heading": head[:120],
                 "pages": len(pages_of[head])})
    return report


def fork(report):
    """ВИЛКА населения: (низ, верх). Низ — формы идентичности, которых ось не
    знает; верх — он же плюс НЕ РАЗОБРАНО, потому что за неразобранным может
    стоять ещё одна форма идентичности."""
    lo = sum(report["tally"].get(name, 0) for name in SUBJECT_FORMS)
    return lo, lo + report["tally"].get(FORM_NONE, 0)


def verdict(report):
    """Код возврата и одна строка о нём. Находки и НЕ ИЗМЕРЕНО не сливаются."""
    lo, hi = fork(report)
    if lo and report["unmeasured"]:
        return 1, (f"ПРЕДМЕТ НАЗВАН: {lo} заголовк(ов) объявляют предмет формой, "
                   f"которой ось не знает — и это НИЖНЯЯ граница: НЕ ИЗМЕРЕНО "
                   f"{len(report['unmeasured'])}")
    if lo:
        return 1, (f"ПРЕДМЕТ НАЗВАН: {lo} заголовк(ов) объявляют предмет формой, "
                   f"которой ось не знает (вилка {lo} … {hi})")
    if report["unmeasured"]:
        return 2, (f"НЕ ИЗМЕРЕНО {len(report['unmeasured'])} и больше ничего — "
                   f"нулём это не считается")
    return 0, (f"ЗАМЕР НУЛЯ: ни одной формы идентичности сверх реестра "
               f"(заголовков {report['headings']})")


def rotation_control(root, before, after, path, *, rubric_pages=DEFAULT_RUBRIC_PAGES):
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, которого требует заказ: что скажет КАЖДАЯ форма
    на ШТАТНОЙ РОТАЦИИ.

    Безопасна к проводке та форма, которая на ротации, сменившей один лишь
    СТАТУС заголовка, НОВОГО имени не рождает (``same_subject``). Форма, дающая
    новое имя каждый день, краснела бы находкой всегда — ровно тот дефект,
    который ADR-1376 нашёл у грамматики СТРОКИ.

    Вердикта переписи эта ось НЕ меняет: это отдельное наблюдение, и оно
    печатается отдельно.
    """
    axis, axis_why = axis_door()
    heads, _ = tree_heads(root)
    out = {"before": before, "after": after, "path": path, "forms": {},
           "unmeasured": [c for c in (axis_why,) if c]}
    if axis is None:
        return out
    # ⚠️ К git перепись СВОЕЙ двери НЕ ЗАВОДИТ: она зовёт ЕДИНСТВЕННУЮ дверь
    # оси (`_git`). Своя означала бы ВТОРУЮ личность, читающую историю,
    # и храповик провенанса ссылок (ADR-362/1112) был бы прав, назвав её
    # ростом долга: читатель кода не смог бы сказать, КАКАЯ из двух отвечает.
    # Стороны здесь — НЕИЗМЕНЯЕМЫЕ sha, пришедшие ВХОДОМ, а не имена ссылок.
    if not hasattr(axis, "_git"):
        out["unmeasured"].append("у прибора оси нет двери `_git` — историю "
                                 "спросить НЕЧЕМ, своей двери перепись не "
                                 "заводит: НЕ ИЗМЕРЕНО")
        return out
    sides = {}
    for label, sha in (("before", before), ("after", after)):
        code, text, err = axis._git(root, "show", f"{sha}:{path}")
        if code != 0:
            out["unmeasured"].append(
                f"{label} {sha}:{path} не прочитан дверью оси (код "
                f"{code}: {err.strip()[:80]}) — НЕ ИЗМЕРЕНО")
            return out
        sides[label] = text

    named = {}
    for label, text in sides.items():
        by_form = collections.defaultdict(set)
        for _num, head in headings_of(text, axis):
            # ОДНА страница: повторяемость ВНУТРИ страницы рубрикой не делает —
            # рубрика есть свойство ОХВАТА, а контроль судит один путь.
            kind, why = classify(head, axis=axis, heads=heads,
                                 rubric_pages=rubric_pages, pages_seen=1)
            if why:
                out["unmeasured"].append(f"{label} {head[:60]!r}: {why}")
                continue
            # ⚠️ ЕДИНИЦА СРАВНЕНИЯ — ТА, ЧТО ФОРМА ОБЪЯВЛЯЕТ. У формы,
            # которая номер ОБЪЯВЛЯЕТ, единицей обязан быть НОМЕР: строка
            # заголовка несёт СТАТУС, и на штатной ротации она рождала бы новое
            # имя каждый день (дефект ADR-1376). Формам, у которых своего имени
            # нет, остаётся текст заголовка — другой единицы у них не бывает.
            if kind == FORM_REGISTRY:
                names, _why = _registry_names(axis, head)
                by_form[kind] |= names
            elif kind == FORM_FOREIGN:
                by_form[kind] |= foreign_registry_names(head)
            else:
                by_form[kind].add(head)
        named[label] = by_form

    for form in FORM_ORDER:
        if form in (FORM_RUBRIC,):
            continue
        before_names = named["before"].get(form, set())
        after_names = named["after"].get(form, set())
        grew = sorted(after_names - before_names)
        # ⚠️ «НИЧЕГО НЕ УВИДЕЛ» И «УВИДЕЛ И СМОЛЧАЛ» — РАЗНЫЕ УТВЕРЖДЕНИЯ, и
        # `same_subject` у формы, которой на этой ротации нет ВОВСЕ, контролем
        # не является: он вакуумный. Поэтому печатается ещё и СКОЛЬКО имён
        # формы ротация видела — без этого числа зелёный вердикт нечитаем.
        seen = len(before_names | after_names)
        out["forms"][form] = {
            "new_names": grew[:SAMPLES_NAMED],
            "new_count": len(grew),
            "seen": seen,
            "subject_verdict": "other_subject" if grew else (
                "same_subject" if seen else "vacuous"),
        }
    return out


def render(report, control=None):
    lo, hi = fork(report)
    lines = [
        f"ПЕРЕПИСЬ ФОРМ ЗАГОЛОВКА (дерево {report['root']}):",
        f"  охват (ВЫБОР НАПЕЧАТАН): {', '.join(report['surface'])} — "
        f"страниц {report['pages']}, заголовков {report['headings']}",
        f"  порог РУБРИКИ (ВХОД): заголовок на ≥{report['rubric_pages']} "
        f"РАЗНЫХ страницах охвата идентичностью не является",
        f"  порядок вопросов (первое совпадение побеждает): "
        f"{' → '.join(report['form_order'])}",
        f"  головы путей ИЗМЕРЕНЫ у дерева ({len(report['tree_heads'])}): "
        f"{', '.join(report['tree_heads'][:12])}"
        + (" …" if len(report["tree_heads"]) > 12 else ""),
    ]
    for form in FORM_ORDER:
        n = report["tally"].get(form, 0)
        if form == FORM_REGISTRY:
            mark, what = "✅", "ИДЕНТИЧНОСТЬ · ось ADR-1376 ЗНАЕТ"
        elif form in SUBJECT_FORMS:
            mark, what = "🚨", "ИДЕНТИЧНОСТЬ · ось НЕ знает — ПРЕДМЕТ"
        elif form == FORM_NONE:
            mark, what = "❔", "НЕ РАЗОБРАНО — третий исход, нулём не считается"
        elif form == FORM_UNMEASURED:
            mark, what = "❌", "дверь оси не ответила — НЕ ИЗМЕРЕНО"
        else:
            mark, what = "◻️", "НЕ идентичность (позиция/роль) — не находка"
        lines.append(f"  {mark} {form:<16} {n:>6}  {what}")
        for s in report["samples"].get(form, [])[:3]:
            lines.append(f"        {s['path']}:{s['line']} (стр. {s['pages']}) "
                         f"— {s['heading'][:84]}")
    lines.append(f"  ВИЛКА населения: {lo} … {hi} — НЕ РАЗОБРАНО есть ВЕРХНЯЯ "
                 f"граница формы, а не её замер")
    for cause in report["unmeasured"][:10]:
        lines.append(f"  ❌ НЕ ИЗМЕРЕНО: {cause}")
    if len(report["unmeasured"]) > 10:
        lines.append(f"  … и ещё {len(report['unmeasured']) - 10} причин(ы) "
                     f"(`--json`, ключ `unmeasured`)")
    if control is not None:
        lines.append(f"  — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ на ШТАТНОЙ РОТАЦИИ "
                     f"{control['before'][:9]} → {control['after'][:9]} "
                     f"({control['path']}) —")
        for form, row in control["forms"].items():
            verdict_mark = {"same_subject": "✅", "vacuous": "➖"}.get(
                row["subject_verdict"], "⚠️")
            lines.append(f"  {verdict_mark} {form:<16} "
                         f"{row['subject_verdict']:<14} имён ВИДЕЛ "
                         f"{row.get('seen', 0)}, новых {row['new_count']}"
                         + (f": {', '.join(map(str, row['new_names'][:3]))}"
                            if row["new_names"] else ""))
        for cause in control["unmeasured"][:5]:
            lines.append(f"  ❌ КОНТРОЛЬ НЕ ИЗМЕРЕН: {cause}")
    code, why = verdict(report)
    lines.append(f"  вердикт: {why} (код {code})")
    lines.append("— прибор только ЧИТАЕТ: ни одного байта не пишет, "
                 "ни карточек, ни risk-логики, ни data/ —")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Перепись ФОРМ заголовка: чем именно страница объявляет "
                    "свой раздел и какие из этих форм ось субъекта не знает.")
    ap.add_argument("--repo-root", default=os.getcwd(),
                    help="дерево замера (умолчание — текущий каталог; ВЫБОР "
                         "ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface", action="append", default=None,
                    help="glob охвата относительно дерева; можно несколько. "
                         "Умолчание ПЕЧАТАЕТСЯ")
    ap.add_argument("--rubric-pages", type=int, default=DEFAULT_RUBRIC_PAGES,
                    help="порог рубрики в РАЗНЫХ страницах охвата "
                         f"(умолчание {DEFAULT_RUBRIC_PAGES}, ПЕЧАТАЕТСЯ)")
    ap.add_argument("--rotation-control", nargs=3,
                    metavar=("BEFORE", "AFTER", "PATH"),
                    help="положительный контроль на ШТАТНОЙ РОТАЦИИ: какая "
                         "форма молчит (безопасна к проводке), а какая рождает "
                         "новое имя каждый день")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.rubric_pages < 1:
        print(f"НЕ ИЗМЕРЕНО: порог рубрики {args.rubric_pages} < 1 — "
              f"повторяемость такой меркой не спрашивается вовсе",
              file=sys.stderr)
        return 2

    patterns = list(args.surface) if args.surface else list(DEFAULT_SURFACE)
    report = census(args.repo_root, patterns, rubric_pages=args.rubric_pages)
    control = None
    if args.rotation_control:
        control = rotation_control(args.repo_root, *args.rotation_control,
                                   rubric_pages=args.rubric_pages)
        report["rotation_control"] = control
    code, _why = verdict(report)
    report["exit_code"] = code
    report["fork"] = list(fork(report))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report, control))
    return code


if __name__ == "__main__":
    sys.exit(main())
