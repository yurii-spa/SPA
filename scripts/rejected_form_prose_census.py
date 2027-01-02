#!/usr/bin/env python3
"""НАСЕЛЕНИЕ ДОЛГА РЕЕСТРА ОТВЕРГНУТЫХ ФОРМ — «а что ещё отвергнуто ПРОЗОЙ?».

Третий гейт на принятие формы заголовка (``rejected_form_registry``, ADR-1385)
спрашивает реестр: «не отвергнута ли эта форма уже?». Реестр сегодня называет
РОВНО ОДНУ форму, и заказ G1339 п. 1 (1) назвал это дефектом дословно: формы,
отвергнутые ПРОЗОЙ в других решениях, реестром не названы, **и нулём это не
считается**. Этот прибор и есть замер того нуля.

**Что мерится.** Поверхность — страницы решений (охват ВХОД). Для КАЖДОЙ
кандидатской формы прибор ищет БЛОК, который несёт РАЗОМ три вещи: маркер
отказа · образец самой формы · её СОБСТВЕННОЕ ПРЕДМЕТНОЕ СЛОВО. Третье условие
есть несущее: без него мера отвечает на ДРУГОЙ вопрос — см. ниже.

**Блок ПРОЗЫ и блок НЕ-ПРОЗЫ — разные роды, и слить их значит соврать.**
Родов блока ЧЕТЫРЕ, и три последних в первый НЕ схлопываются (инв. #17):

``prose``
    Предмет. Только он идёт в вердикт.

``frontmatter``
    Шапка решения (``* **Дата:** … (цикл #1247)`` рядом с
    ``* **Статус:** … ключ GitHub отвергнут``). Отказ там про КЛЮЧ, а не про
    форму, и соседство в одном блоке — свойство РАЗМЕТКИ, а не утверждение.
    **Это ИЗМЕРЕННЫЙ дефект меры, а не опасение:** первая редакция прибора
    назвала долгом форму ``cycle`` на 14 блоках, и ВСЕ ЧЕТЫРНАДЦАТЬ оказались
    шапками — находку нашло ЧТЕНИЕ найденного, а не прогон.

``table_row``
    Строка таблицы реестра решений: у ``INDEX.md`` «абзац» есть СТРОКА, и
    несёт она ЗАГОЛОВОК, а не прозу. Без этого рода пять форм из восьми
    получали долг от двух страниц-указателей.

``citation``
    Ограждённый блок (``` ```). Цитата словаря меры от настоящего отказа
    БАЙТАМИ неотличима, и выбор сделан в сторону МОЛЧАНИЯ — иначе рассказ о
    классе краснил бы меру класса (дословно урок ADR-1239/1283).

**ПРЕДМЕТНОЕ СЛОВО ВЫВОДИТСЯ ИЗ ТОЙ ЖЕ ДВЕРИ, а не объявляется здесь.**
Описание кандидатской формы у прибора населения имеет вид «номер <предмета>»
(``номер инварианта CLAUDE.md``), и стем берётся из него. Своё объявление стало
бы ТРЕТЬИМ местом, где живёт перечень форм. Стемы ПЕЧАТАЮТСЯ: выведенное
молча есть то же напечатанное руками. Описание, из которого стем не выводится,
даёт форме род ``unmeasured`` с названной причиной, а не тихий пропуск.

**Почему предметное слово НЕСУЩЕЕ, и это ЗАМЕР.** Без него образец формы
``task`` (``\\b[A-Z]{2,}-\\d{3,}\\b``) совпадает с КАЖДОЙ ссылкой ``ADR-1378``,
то есть почти с каждым абзацем каждого решения: замер на вершине дал «долг у 7
форм из 7» и ``not_asked`` ПУСТО. Это число о МЕРЕ, а не о мире.

**Словарь «разговора о форме» ИЗМЕРЕН ИЗБЫТОЧНЫМ И СНЯТ.** Промежуточная
редакция требовала от блока ещё и слова о форме/оси/кандидате. Вердикт (состав
долга и состав «не спрашивали») от него не менялся НИ НА ОДНУ форму при
расхождении счётов — равенство ИЗМЕРЕНО, и избыточный гейт СНИМАЮТ. Снятие ещё
и верно по направлению: без него адресов НАЗЫВАЕТСЯ больше, а цена лишнего
адреса — чтение, цена пропущенного — непойманный отказ.

Роды ответа о ФОРМЕ — ЧЕТЫРЕ:

``named``
    Реестр форму НАЗЫВАЕТ. Долгом не является — это покрытый случай.

``debt``
    Проза отказ несёт, реестр молчит. **НАХОДКА**: запись о форме существует
    только в голове читателя прозы.

``not_asked``
    Реестр молчит, и прозы отказа не найдено. Это «НЕ СПРАШИВАЛИ», а НЕ
    «отказа нет»: мера видит ОДИН маркер и ОДИН род блока.

``unmeasured``
    Причина НАЗЫВАЕТСЯ (стем не выведен · страница не прочитана · дверь не
    ввезена · поверхность пуста).

**ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ — ЧАСТЬ ВЕРДИКТА, а не проба рядом.** Каждая форма,
которую реестр УЖЕ называет, обязана найтись мерой в роде ``prose``. Потеряна
хоть одна ⇒ прибор ОТКАЗЫВАЕТ (код 2): при такой мере число долга есть ответ о
поверхности, которой она не видела (дословно урок ADR-1074/1219).

Коды: 0 — ЗАМЕР (в т. ч. ЗАМЕР НУЛЯ) · 1 — ДОЛГ НАЗВАН · 2 — НЕ ИЗМЕРЕНО.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

EXIT_MEASURED = 0
EXIT_DEBT_NAMED = 1
EXIT_UNMEASURED = 2

#: Род БЛОКА. Четыре, и три последних в первый НЕ схлопываются (инв. #17).
BLOCK_PROSE = "prose"
BLOCK_FRONTMATTER = "frontmatter"
BLOCK_TABLE_ROW = "table_row"
BLOCK_CITATION = "citation"
#: Отказ в блоке ЕСТЬ, но отвергнуто им НЕ ФОРМОЙ (вариантом, критерием,
#: гипотезой, чемпионом). Пятый род, и в ``prose`` он НЕ схлопывается: слей их —
#: и мера отвечала бы «этот абзац что-то отвергает», а не «этот абзац отвергает
#: ЭТУ ФОРМУ». Ось ИЗМЕРЕНА на настоящем дереве в ОБЕ стороны (ADR-1387).
BLOCK_OTHER_SUBJECT = "other_subject"
BLOCK_ORDER = (BLOCK_PROSE, BLOCK_OTHER_SUBJECT, BLOCK_FRONTMATTER,
               BLOCK_TABLE_ROW, BLOCK_CITATION)

#: Род ответа о ФОРМЕ.
KIND_NAMED = "named"
KIND_DEBT = "debt"
KIND_NOT_ASKED = "not_asked"
KIND_UNMEASURED = "unmeasured"
KIND_ORDER = (KIND_NAMED, KIND_DEBT, KIND_NOT_ASKED, KIND_UNMEASURED)

#: МАРКЕР ОТКАЗА — ВХОД, умолчание ПЕЧАТАЕТСЯ. Стем, а не словоформа: отказ
#: пишут и «ОТВЕРГНУТ», и «отвергнутый», и «отвергли».
DEFAULT_MARKER = r"отверг"

#: ОХВАТ — ВХОД (урок ADR-1219/1332). Реестров решений в репозитории ДВА
#: (`CLAUDE.md`, 5 коллизий номеров), и спросить один значило бы ответить о
#: половине поверхности, назвав это целым.
DEFAULT_SURFACE = ("docs/decisions/*.md", "docs/adr/*.md")

#: Из описания кандидатской формы берётся ПРЕДМЕТНОЕ СЛОВО. Описание имеет вид
#: «номер <предмета> …», и стем есть это слово без родительного окончания.
SUBJECT_WORD = re.compile(r"номер\s+(\w+)")
GENITIVE_TAIL = re.compile(r"[аяи]$")

#: ЧТО ИМЕННО ОТВЕРГНУТО. Маркер отказа обязан стоять в ОДНОМ ПРЕДЛОЖЕНИИ со
#: словом, называющим ФОРМУ, — иначе мера говорит «абзац что-то отвергает».
#: Замер на вершине: ось сняла ВСЕ ПЯТЬ прозаических блоков формы `cycle`
#: (отвергнуты там ВАРИАНТ владельца · КРИТЕРИЙ `Pre-trade safety` · ДВА
#: ЧЕМПИОНА имени · ТРИ ГИПОТЕЗЫ) и СОХРАНИЛА единственный известный член —
#: ADR-1378. Положительный и отрицательный контроль сняты с настоящего дерева.
FORM_NOUN = r"форм[аеуыои]|формой|форму|кандидат|\bос[ьи]\b|заголовк"

#: Сколько страниц печатается поимённо у каждой формы; остальные — числом.
SAMPLES_NAMED = 4


def population_door():
    """ЕДИНСТВЕННАЯ дверь к КАНДИДАТСКИМ ФОРМАМ — ввозится, не копируется.

    Возвращает (модуль, причина-НЕ-ИЗМЕРЕНО): «прибор населения не ввезён»
    обязано дойти до читателя третьим исходом, а не исключением.

    ⚠️ ВВОЗ ЛЕНИВЫЙ, И ЭТО УСЛОВИЕ РАБОТЫ: прибор населения ввозит реестр
    отвергнутого своей дверью, и верхнеуровневый ввоз замкнул бы кольцо.
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import unclassified_form_population_census as population
    except Exception as exc:                                # noqa: BLE001
        return None, (f"прибор населения не ввезён ({exc}) — перечень "
                      f"кандидатских форм спросить НЕЧЕМ, а своей копии у "
                      f"переписи нет намеренно: она мерила бы СВОЙ список "
                      f"вместо того, по которому формы и предлагаются")
    if not hasattr(population, "CANDIDATE_SHAPES"):
        return None, ("у прибора населения нет двери 'CANDIDATE_SHAPES' — "
                      "перепись мерила бы СВОЙ перечень форм вместо чужого")
    return population, None


def registry_door():
    """ЕДИНСТВЕННАЯ дверь к РЕЕСТРУ ОТВЕРГНУТОГО — ввозится, не копируется.

    Нужна для ОДНОГО вопроса: называет ли реестр эту форму. Своя копия перечня
    означала бы ДВА реестра отвергнутого, расходящихся молча (урок ADR-1326).
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import rejected_form_registry as registry
    except Exception as exc:                                # noqa: BLE001
        return None, (f"реестр отвергнутого не ввезён ({exc}) — спросить, "
                      f"названа ли форма, НЕЧЕМ, и «долг» был бы измерен "
                      f"против пустоты")
    for door in ("REJECTED_FORMS", "entry_for"):
        if not hasattr(registry, door):
            return None, (f"у реестра отвергнутого нет двери {door!r} — "
                          f"перепись спрашивала бы СВОЙ перечень")
    return registry, None


def subject_stem(description):
    """ПРЕДМЕТНОЕ СЛОВО формы из описания её двери — (стем, причина).

    Выводится, а не объявляется: своё объявление стало бы ТРЕТЬИМ местом
    перечня форм. Не вывелось ⇒ причина НАЗЫВАЕТСЯ, форма получает
    ``unmeasured`` — тихий пропуск сделал бы «не спрашивали» неотличимым от
    «спросить было нечем».
    """
    text = (description or "").strip()
    found = SUBJECT_WORD.search(text)
    if not found:
        return None, (f"из описания {text!r} предметное слово НЕ ВЫВЕДЕНО "
                      f"(ожидалась форма «номер <предмета>») — спрашивать "
                      f"блок о предмете формы нечем")
    word = found.group(1)
    stem = GENITIVE_TAIL.sub("", word)
    if len(stem) < 3:
        return None, (f"стем {stem!r} из слова {word!r} короче трёх букв — "
                      f"такой образец совпал бы с чем угодно")
    return stem, None


def strip_fences(body):
    """(текст ВНЕ ограды, текст ОГРАЖДЁННЫЙ). Ни одна строка не теряется.

    Ограждённое возвращается, а не выбрасывается: род ``citation`` СЧИТАЕТСЯ и
    НАЗЫВАЕТСЯ — «молчим о цитате» и «цитат нет» суть разные утверждения.
    """
    plain, fenced, inside = [], [], False
    for line in body.split("\n"):
        if line.lstrip().startswith("```"):
            inside = not inside
            continue
        (fenced if inside else plain).append(line)
    return "\n".join(plain), "\n".join(fenced)


def sentences(block):
    """Предложения блока.

    ⚠️ ГРАНИЦА — ЗНАК КОНЦА ЛИБО ПЕРЕВОД СТРОКИ, И ЭТО ИЗМЕРЕННАЯ ПОПРАВКА.
    Первая редакция резала образцом ``[^.!?\n]*(?:[.!?]|$)``: ``$`` без
    ``MULTILINE`` стои́т только в КОНЦЕ СТРОКИ ТЕКСТА, поэтому отрезок,
    кончающийся переводом строки, не совпадал ВОВСЕ — а абзац решения переносит
    предложения по словам. Ось тогда потеряла ЕДИНСТВЕННЫЙ известный член и
    доложила «долга нет»: верный вердикт по ЛОЖНОЙ причине. Нашёл это
    положительный контроль, а не чтение кода.
    """
    return [s for s in re.split(r"[.!?]|\n", block) if s.strip()]


def block_shape(block):
    """РОД БЛОКА по его РАЗМЕТКЕ. Ни один блок не остаётся без рода."""
    lines = [ln for ln in block.split("\n") if ln.strip()]
    if not lines:
        return None
    if all(ln.lstrip().startswith("|") for ln in lines):
        return BLOCK_TABLE_ROW
    starts = [ln for ln in lines if re.match(r"\s*[*+-]\s", ln)]
    keyed = [ln for ln in starts
             if re.match(r"\s*[*+-]\s+\*\*[^*]+:\*\*", ln)]
    #: Строка, начатая С КОЛОНКИ НОЛЬ и не являющаяся маркером списка, есть
    #: проза: продолжение пункта шапки ВСЕГДА с отступом, и именно на этом
    #: первая редакция рода ошиблась — она требовала, чтобы КАЖДАЯ строка была
    #: маркером, и из четырнадцати шапок узнала ОДНУ.
    tops = [ln for ln in lines
            if not re.match(r"\s", ln) and not re.match(r"\s*[*+-]\s", ln)]
    if starts and len(keyed) == len(starts) and not tops:
        return BLOCK_FRONTMATTER
    return BLOCK_PROSE


def blocks_of(body):
    """(блок, род) по всей странице, включая ограждённое."""
    plain, fenced = strip_fences(body)
    out = []
    for block in re.split(r"\n\s*\n", plain):
        shape = block_shape(block)
        if shape is not None:
            out.append((block, shape))
    for block in re.split(r"\n\s*\n", fenced):
        if block.strip():
            out.append((block, BLOCK_CITATION))
    return out


def surface_pages(root, globs):
    """(пути, причина-НЕ-ИЗМЕРЕНО). Пустой охват — НЕ ИЗМЕРЕНО, а не ноль."""
    hits = []
    for pattern in globs:
        hits.extend(glob.glob(os.path.join(root, pattern)))
    hits = sorted(set(hits))
    if not hits:
        return [], (f"охват {list(globs)!r} в дереве {root!r} не дал НИ ОДНОЙ "
                    f"страницы — «отказов не найдено» о такой поверхности "
                    f"сказать нельзя, сказать можно только «судить нечем»")
    return hits, None


def measure(root, *, surface=DEFAULT_SURFACE, marker=DEFAULT_MARKER,
            population=None, registry=None):
    """Отчёт: род ответа по КАЖДОЙ кандидатской форме + вилка населения."""
    report = {
        "root": os.path.abspath(root),
        "surface": list(surface),
        "surface_source": ("умолчание: оба реестра решений"
                           if tuple(surface) == DEFAULT_SURFACE
                           else "ВХОД --surface"),
        "marker": marker,
        "marker_source": ("умолчание DEFAULT_MARKER"
                          if marker == DEFAULT_MARKER else "ВХОД --marker"),
        "pages_read": 0,
        "pages_with_marker": 0,
        "stems": {},
        "answers": [],
        "tally": {k: 0 for k in KIND_ORDER},
        "blocks": {b: 0 for b in BLOCK_ORDER},
        "weak_pages": {},
        "control": {"expected": [], "found": [], "lost": []},
        "unmeasured": [],
    }

    #: ДВЕРИ СВЕРЯЮТСЯ И У ВВЕДЁННОГО ОБЪЕКТА, а не только у ввезённого.
    #: Первая редакция сверяла состав дверей ТОЛЬКО на пути ввоза, и объект,
    #: переданный сценой (или зовущим) без двери, ронял меру `AttributeError`
    #: вместо третьего исхода — отказ без причины вместо НЕ ИЗМЕРЕНО. Нашла
    #: это ОБРАТНАЯ ПОЛОВИНА пробы о двери, а не чтение кода.
    if population is None:
        population, why = population_door()
        if population is None:
            report["unmeasured"].append(why)
            return report
    elif not hasattr(population, "CANDIDATE_SHAPES"):
        report["unmeasured"].append(
            "введённый прибор населения не несёт двери 'CANDIDATE_SHAPES' — "
            "перечень форм спросить НЕЧЕМ")
        return report
    if registry is None:
        registry, why = registry_door()
        if registry is None:
            report["unmeasured"].append(why)
            return report
    else:
        missing = [d for d in ("REJECTED_FORMS", "entry_for")
                   if not hasattr(registry, d)]
        if missing:
            report["unmeasured"].append(
                f"введённый реестр отвергнутого не несёт двер(и/ей) "
                f"{missing!r} — спросить, названа ли форма, НЕЧЕМ, и «долг» "
                f"был бы измерен против пустоты")
            return report

    shapes = tuple(population.CANDIDATE_SHAPES)
    noun = re.compile(FORM_NOUN, re.IGNORECASE)
    try:
        mark = re.compile(marker, re.IGNORECASE)
    except re.error as exc:
        report["unmeasured"].append(
            f"маркер отказа {marker!r} не компилируется ({exc}) — мера не "
            f"запускается на образце, которого нет")
        return report

    pages, why = surface_pages(root, surface)
    if why:
        report["unmeasured"].append(why)
        return report

    #: Форма → (образец, стем, причина). Стем выводится ОДИН раз и ПЕЧАТАЕТСЯ.
    wired = []
    for name, pattern, description in shapes:
        stem, why = subject_stem(description)
        report["stems"][name] = stem if stem else f"НЕ ВЫВЕДЕН: {why}"
        if stem is None:
            report["unmeasured"].append(f"{name}: {why}")
            wired.append((name, None, None))
            continue
        #: ⚠️ ОБРАЗЕЦ СУДИТСЯ ПРАВИЛОМ СВОЕЙ ДВЕРИ, а не моим: читатель
        #: `CANDIDATE_SHAPES` ищет его БЕЗ УЧЁТА РЕГИСТРА, и регистрозависимая
        #: копия мерила бы ДРУГОЕ население, чем то, по которому формы и
        #: предлагаются. Нашла это сцена, где «Цикл #1247» написан с прописной.
        wired.append((name, re.compile(pattern, re.IGNORECASE),
                      re.compile(stem, re.I)))

    found = {name: {b: 0 for b in BLOCK_ORDER} for name, _p, _s in wired}
    where = {name: [] for name, _p, _s in wired}
    weak = {name: 0 for name, _p, _s in wired}

    for path in pages:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                body = fh.read()
        except Exception as exc:                            # noqa: BLE001
            report["unmeasured"].append(
                f"страница {os.path.relpath(path, root)} не прочитана "
                f"({exc}) — её отказы не измерены, и нулём это не считается")
            continue
        report["pages_read"] += 1
        if not mark.search(body):
            continue
        report["pages_with_marker"] += 1
        rel = os.path.relpath(path, root)

        for name, pattern, stem in wired:
            if pattern is None:
                continue
            #: СЛАБАЯ ОСЬ — совпадение по СТРАНИЦЕ целиком. Верхняя граница
            #: вилки, а не находка: на странице отказ и форма могут стоять в
            #: трёхстах строках друг от друга.
            if pattern.search(body) and stem.search(body):
                weak[name] += 1

        for block, shape in blocks_of(body):
            if not mark.search(block):
                continue
            #: ЧТО ОТВЕРГНУТО спрашивается только у ПРОЗЫ: у шапки, строки
            #: таблицы и цитаты род уже назван разметкой, и второй вопрос
            #: переписал бы первый.
            if shape == BLOCK_PROSE and not any(
                    mark.search(s) and noun.search(s)
                    for s in sentences(block)):
                shape = BLOCK_OTHER_SUBJECT
            report["blocks"][shape] += 1
            for name, pattern, stem in wired:
                if pattern is None:
                    continue
                if not (pattern.search(block) and stem.search(block)):
                    continue
                found[name][shape] += 1
                if shape == BLOCK_PROSE and rel not in where[name]:
                    where[name].append(rel)

    named_forms = {e.get("form") for e in registry.REJECTED_FORMS}
    report["control"]["expected"] = sorted(
        f for f in named_forms if f in found)

    for name, pattern, _stem in wired:
        prose = found[name][BLOCK_PROSE] if pattern is not None else 0
        if pattern is None:
            kind = KIND_UNMEASURED
            why = report["stems"][name]
        elif registry.entry_for(name) is not None:
            kind = KIND_NAMED
            why = (f"реестр отвергнутого форму {name!r} НАЗЫВАЕТ — покрытый "
                   f"случай; проза отказа найдена в {prose} блок(е/ах)")
            if prose:
                report["control"]["found"].append(name)
            else:
                report["control"]["lost"].append(name)
        elif prose:
            kind = KIND_DEBT
            why = (f"проза отказа от формы {name!r} найдена в {prose} "
                   f"блок(е/ах), а реестр отвергнутого её НЕ НАЗЫВАЕТ — "
                   f"запись живёт только в голове читателя прозы")
        else:
            kind = KIND_NOT_ASKED
            why = (f"реестр формы {name!r} не называет, и прозы отказа не "
                   f"найдено — это «НЕ СПРАШИВАЛИ», а НЕ «отказа нет»: мера "
                   f"видит ОДИН маркер и ОДИН род блока")
        report["tally"][kind] += 1
        report["answers"].append({
            "form": name,
            "kind": kind,
            "prose": prose,
            "other_subject": found[name][BLOCK_OTHER_SUBJECT],
            "frontmatter": found[name][BLOCK_FRONTMATTER],
            "table_row": found[name][BLOCK_TABLE_ROW],
            "citation": found[name][BLOCK_CITATION],
            "weak_pages": weak[name],
            "pages": where[name],
            "why": why,
        })
        report["weak_pages"][name] = weak[name]
    return report


def verdict(report):
    """(код, строка). Находки, НЕ ИЗМЕРЕНО и потерянный контроль не сливаются."""
    lost = report["control"]["lost"]
    if lost:
        return EXIT_UNMEASURED, (
            f"НЕ ИЗМЕРЕНО: положительный контроль ПОТЕРЯН — форм(а/ы) "
            f"{lost!r} реестром названа(ы), а мерой в прозе НЕ НАЙДЕНА(Ы). "
            f"При такой мере число долга есть ответ о поверхности, которой "
            f"она не видела")
    if report["unmeasured"] and not report["answers"]:
        return EXIT_UNMEASURED, f"НЕ ИЗМЕРЕНО: {report['unmeasured'][0]}"
    debt = [a["form"] for a in report["answers"] if a["kind"] == KIND_DEBT]
    if debt:
        return EXIT_DEBT_NAMED, (
            f"ДОЛГ РЕЕСТРА НАЗВАН: {len(debt)} форм(а/ы) отвергнут(а/ы) "
            f"прозой и реестром НЕ названы — {debt!r}")
    tail = ""
    if report["unmeasured"]:
        tail = f"; НЕ ИЗМЕРЕНО: {len(report['unmeasured'])} (вердикта не держит)"
    return EXIT_MEASURED, (
        f"ЗАМЕР: долга не найдено у {report['tally'][KIND_NOT_ASKED]} "
        f"формы(форм) «не спрашивали» при {report['tally'][KIND_NAMED]} "
        f"названных реестром — это ЗАМЕР НУЛЯ, а не «чисто по умолчанию»"
        f"{tail}")


def render(report):
    out = [
        f"охват: {report['surface_source']} — {report['surface']} · дерево "
        f"{report['root']}",
        f"маркер отказа: {report['marker']!r} ({report['marker_source']})",
        f"предметные слова ВЫВЕДЕНЫ из описаний двери: "
        f"{report['stems']}",
    ]
    if not report["answers"]:
        out.append("НЕ ИЗМЕРЕНО:")
        for why in report["unmeasured"]:
            out.append(f"  ⚠️ {why}")
        return "\n".join(out)
    out.append(
        f"страниц прочитано {report['pages_read']} · с маркером отказа "
        f"{report['pages_with_marker']}")
    out.append(
        f"блоков с маркером по РОДУ: проза {report['blocks'][BLOCK_PROSE]} · "
        f"отвергнуто НЕ ФОРМОЙ {report['blocks'][BLOCK_OTHER_SUBJECT]} · "
        f"шапка {report['blocks'][BLOCK_FRONTMATTER]} · строка таблицы "
        f"{report['blocks'][BLOCK_TABLE_ROW]} · цитата "
        f"{report['blocks'][BLOCK_CITATION]}")
    for answer in report["answers"]:
        badge = {KIND_NAMED: "⬜ НАЗВАНА РЕЕСТРОМ",
                 KIND_DEBT: "🚨 ДОЛГ",
                 KIND_NOT_ASKED: "◻️ НЕ СПРАШИВАЛИ",
                 KIND_UNMEASURED: "⚠️ НЕ ИЗМЕРЕНО"}[answer["kind"]]
        pages = answer["pages"][:SAMPLES_NAMED]
        more = len(answer["pages"]) - len(pages)
        tail = f" … и ещё {more}" if more > 0 else ""
        out.append(
            f"  {badge}  {answer['form']}: проза {answer['prose']} · не "
            f"формой {answer['other_subject']} · шапка "
            f"{answer['frontmatter']} · таблица {answer['table_row']} · "
            f"цитата {answer['citation']} · слабая ось (страниц) "
            f"{answer['weak_pages']}")
        if pages:
            out.append(f"      {pages}{tail}")
    low = sum(a["prose"] for a in report["answers"])
    high = sum(a["weak_pages"] for a in report["answers"])
    out.append(
        f"  ВИЛКА населения: {low} … {high} — слабая ось есть ВЕРХНЯЯ "
        f"граница (совпадение по СТРАНИЦЕ), а не находка")
    control = report["control"]
    out.append(
        f"  ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: реестром названо "
        f"{len(control['expected'])}, мерой в прозе найдено "
        f"{len(control['found'])}, ПОТЕРЯНО {len(control['lost'])}"
        + (f" — {control['lost']}" if control["lost"] else ""))
    for why in report["unmeasured"]:
        out.append(f"  ⚠️ НЕ ИЗМЕРЕНО: {why}")
    code, line = verdict(report)
    out.append(f"вердикт: {line} (код {code})")
    out.append("— прибор только ЧИТАЕТ: реестра не правит, форм не принимает, "
               "ничьего вердикта не меняет —")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Население долга реестра отвергнутых форм (ADR-1387)")
    parser.add_argument("--repo-root", default=os.path.dirname(HERE),
                        help="дерево замера (умолчание — дерево этого CLI)")
    parser.add_argument("--surface", default=None,
                        help="образцы поверхности через запятую; умолчание "
                             "ПЕЧАТАЕТСЯ")
    parser.add_argument("--marker", default=DEFAULT_MARKER,
                        help="образец маркера отказа; умолчание ПЕЧАТАЕТСЯ")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.surface is None:
        surface = DEFAULT_SURFACE
    else:
        surface = tuple(p.strip() for p in args.surface.split(",") if p.strip())
        if not surface:
            print("НЕ ИЗМЕРЕНО: вход --surface не назвал НИ ОДНОГО образца — "
                  "пустой охват не есть возврат к умолчанию")
            return EXIT_UNMEASURED

    report = measure(args.repo_root, surface=surface, marker=args.marker)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return verdict(report)[0]


if __name__ == "__main__":
    sys.exit(main())
