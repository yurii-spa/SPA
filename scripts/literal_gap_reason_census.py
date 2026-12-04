#!/usr/bin/env python3
"""Перепись класса «ПРИЧИНА ПРОБЕЛА НАБРАНА ЛИТЕРАЛОМ» (ADR-1185, заказ G1142 п. 5).

Предмет назван живым заказом владельца сам, и назван как НЕ НАЧАТЫЙ:

> «НОВЫЙ УРОК: литерал-ПРИЧИНА пробела устаревает МОЛЧА. Строка „истории режимов
> не пишет никто“ была ВЕРНА в день написания; заведи журнал — и триггер
> продолжал бы её утверждать. Причина пробела обязана СЧИТАТЬСЯ у того, о чём
> она говорит. **Население класса НЕ ИЗМЕРЕНО** и нулём не считается: закрыта
> ОДНА строка (`gaps["rt02"]`). Сколько ещё причин пробелов в дереве набраны
> литералом — отдельный замер, и он НЕ НАЧАТ.»

Известный член (ADR-1184, байты ДО починки — `5cfd7e94a^`):

    gaps["rt02"] = (
        "смена режима требует ДВУХ отметок; `market_regime.json` несёт одну"
        + (f" ({regime_now})" if regime_now else " и её тоже нет")
        + " — истории режимов не пишет никто"
    )

Форма члена задаёт ВСЮ меру, и две её черты важнее остальных:

1. **Член НЕ является «чистым литералом».** В выражении ЕСТЬ вычисляемая часть
   (`regime_now`), и мерка «причина набрана литералом ⇒ интерполяции нет»
   ПОТЕРЯЛА БЫ известного члена — то есть подменила бы класс, а не сузила его
   (дословный урок ADR-1074: «форма, теряющая 2 из 3 известных членов, класс не
   сужает, а ПОДМЕНЯЕТ»). Поэтому мера работает на СЕГМЕНТАХ выражения, а не на
   выражении целиком: опасен ЛИТЕРАЛЬНЫЙ СЕГМЕНТ, а наблюдение рядом с ним
   относится к ДРУГОМУ предмету.
2. **Опасен не любой литерал, а УНИВЕРСАЛЬНО-ОТРИЦАТЕЛЬНОЕ утверждение.**
   «Не пишет НИКТО», «НИ ОДИН», «НИГДЕ», «НИ РАЗУ» — это утверждения о
   ПОПУЛЯЦИИ: «ни один член мира не обладает свойством». Такое утверждение
   добывается только ПЕРЕЧИСЛЕНИЕМ популяции, а литерал не перечисляет ничего.
   В этом и состоит принцип меры, а не в списке подозрительных слов: «байты не
   прочитаны», «не разобрано», «пусто» литералами стоя́т ЗАКОННО — их установила
   та же ветка, что их печатает, и они говорят о СВОЁМ зове, а не о мире.

Исходы различимы (инв. #17) и их ЧЕТЫРЕ, а не два:

* `computed` — утверждение о популяции подпёрто перечислением в том же
  выражении (`len(...)`, свёртка, объемлющее выражение, `any/all/sorted/sum`);
* `typed_blind` — **НИЖНЯЯ граница предмета**: литеральное утверждение о
  популяции, и выражение не читает НИЧЕГО вовсе. Опровергнуть его нечем ни
  одним входом;
* `typed_foreign_read` — **верхняя часть вилки**: литеральное утверждение о
  популяции есть, выражение что-то читает, но прочитанное популяцию НЕ
  ПЕРЕЧИСЛЯЕТ. Ровно здесь лежит известный член: `regime_now` — ОДНА метка, а
  утверждение «истории не пишет никто» — о популяции писателей;
* `unmeasured` — файл не разобран. Это НЕ ноль и НЕ находка; код возврата 2.

**Чего мера НЕ делает.** Она не судит, ПРАВДИВО ли утверждение сегодня:
«никто не пишет» могло быть и верным (у члена ADR-1184 оно было верно в день
написания — и ровно поэтому дефект незаметен). Она судит ПЕРЕМЕРЯЕМОСТЬ: может
ли утверждение состариться молча. И она отвечает ВИЛКОЙ, а не числом: разрешить
«тот ли это предмет, о котором говорит прочитанное значение» механически нельзя,
и одно число выдало бы неизвестное за ноль либо за находку.

ADVISORY: прибор только ЧИТАЕТ. Ни risk-логики, ни стоп-крана, ни аллокатора,
ни живого `data/`, ни `landing/` он не трогает; ни одного подпроцесса не
поднимает; часов, pid, сети и git-окружения не спрашивает.
"""

from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

# ── исходы (замкнутый словарь; читается пробой приёмки по имени) ─────────────
GATED = "gated"
QUOTATION = "quotation"
CUT_SUBJECT = "cut_subject"
FALLTHROUGH = "fallthrough"
TYPED_UNCONDITIONAL = "typed_unconditional"
UNMEASURED = "unmeasured"
KINDS = (GATED, QUOTATION, CUT_SUBJECT, FALLTHROUGH,
         TYPED_UNCONDITIONAL, UNMEASURED)

#: Предмет класса — РОВНО один род: утверждение о популяции, которое НИ ОДНО
#: наблюдение не гейтит. Второй род (`gated`) предметом НЕ является, и это
#: названный выбор, а не упущение: см. «Чего мера НЕ делает» в докстринге.
SUBJECT_KINDS = (TYPED_UNCONDITIONAL,)

# ── ОХВАТ: каталоги поверхности, объявленные входом и ПЕЧАТАЕМЫЕ ─────────────
# Тесты в охват НЕ входят: причина пробела в тесте есть часть СЦЕНЫ, а не слово
# системы о мире. Это граница ОХВАТА, а не замер их пустоты.
DEFAULT_ROOTS = ("spa_core", "scripts")
EXCLUDED_PATH_PARTS = ("/tests/", "/test_")

# ── носители причины: ЗАМЕРЕННЫЙ набор форм, а не придуманный ───────────────
# Замер 2026-12-04 на `origin/main` f626233c8 (вхождений / файлов):
#   dict["reason"] 3306/587 · <…>["reason"]= 508/140 (вся семья подписки 665) ·
#   return UNMEASURED 1305/19 · kw reason= 892/160 ·
#   return NOT_SATISFIED 750/1 · dict["why"] 632/118 · reason= 583/231 ·
#   dict["gap"] 176/54 · dict["unmeasured_reason"] 175/39 · dict["cause"] 98/19 ·
#   kw why= 67/8 · kw cause= 25/4 · kw unmeasured_reason= 8/4 · gaps[k] 8/1.
# Итого 8025 носителей — руками такую поверхность не читают, и именно поэтому
# замер делается прибором.
REASON_KEYS = ("reason", "unmeasured_reason", "why", "cause", "gap")
REASON_NAMES = ("reason", "why", "cause", "unmeasured_reason")
GAP_DICT_NAMES = ("gaps", "input_gaps")
REFUSAL_VERDICTS = ("UNMEASURED", "NOT_SATISFIED")

# ── словарь УНИВЕРСАЛЬНО-ОТРИЦАТЕЛЬНЫХ утверждений ──────────────────────────
# Каждый маркер — утверждение о ПОПУЛЯЦИИ («ни один член мира не таков»), и
# добывается оно только перечислением. Словарь намеренно УЗКИЙ и ошибается в
# сторону «не находка»: «не прочитано», «не разобрано», «не найдено», «пусто»,
# «отсутствует» сюда НЕ входят — они говорят о СВОЁМ зове, и ветка, их
# печатающая, сама же их и установила.
UNIVERSAL_NEGATIVE_MARKERS = (
    "никто",          # «не пишет никто», «никто не зовёт»
    "ни один",
    "ни одна",
    "ни одно",
    "ни одной",
    "ни одного",
    "ни единой",
    "ни единого",
    "нигде",
    "ни разу",
    "не существует",
    "вовсе нет",
    "нет вовсе",
    "nobody",
    "no one",
    "not a single",
    "nowhere",
    "never",
)

#: Узлы, которые ГЕЙТЯТ область под собой: достичь её можно только после
#: наблюдения. `With` сюда НЕ входит — вход в блок `with` ни от какого
#: наблюдения не зависит. `IfExp` ВНУТРИ значения тоже не входит: известный
#: член ADR-1184 нёс его в самом выражении, а оператор при этом стоял БЕЗ
#: ветки, и зачесть внутреннее условие за гейт значило бы потерять члена
#: (ось сегмента отвечает на этот вопрос отдельно — см. `segments`).
GATING_NODES = ("If", "While", "For", "AsyncFor", "ExceptHandler", "Try",
                "match_case", "ListComp", "SetComp", "GeneratorExp", "DictComp")

#: Известный член класса — байты ДО починки ADR-1184. Перепись, не находящая
#: его, отвечает на СВОЙ вопрос, а не на нужный, и ОТКАЗЫВАЕТ (код 2).
KNOWN_MEMBER_SOURCE = (
    'gaps["rt02"] = (\n'
    '    "смена режима требует ДВУХ отметок; `market_regime.json` несёт одну"\n'
    '    + (f" ({regime_now})" if regime_now else " и её тоже нет")\n'
    '    + " — истории режимов не пишет никто"\n'
    ')\n'
)
KNOWN_MEMBER_KIND = TYPED_UNCONDITIONAL


# ---------------------------------------------------------------------------
# разбор выражения на СЕГМЕНТЫ
# ---------------------------------------------------------------------------
def segments(node: ast.AST) -> tuple[list[dict], list[ast.AST]]:
    """Разложить выражение-причину на ЛИТЕРАЛЬНЫЕ сегменты и ВЫЧИСЛЯЕМЫЕ части.

    Сегмент, а не выражение целиком, — несущая половина меры: известный член
    несёт и литерал, и наблюдение, и мерка «есть ли интерполяция» его теряет.

    У каждого литерального сегмента объявляется `ifexp_gated` — лежит ли он в
    ветви тернарного `IfExp` ВНУТРИ значения. Эта ось отделяет известного члена
    от похожего на него ЗАКОННОГО кода, и отделяет СТРОГО:

    * известный член (ADR-1184) нёс `IfExp`, но утверждение «истории режимов не
      пишет никто» стояло ВНЕ его ветвей — достигалось при любом `regime_now`;
    * `discovery_step.py` пишет ``"" if cands else "… ни один пул не прошёл
      пороги — измеренный ноль"``: утверждение лежит В ВЕТВИ, и ветвь выбирает
      `cands` — та самая популяция, о которой утверждение говорит.

    Зачесть `IfExp` за гейт ЦЕЛИКОМ значило бы потерять известного члена;
    не зачесть его ВОВСЕ значило бы объявить находкой законный код. Поэтому
    ось — сегментная.
    """
    tape: list[dict] = []

    def walk(n: ast.AST, in_ifexp: bool) -> None:
        if isinstance(n, ast.Constant):
            if isinstance(n.value, str):
                tape.append({"lit": True, "text": n.value, "ifexp_gated": in_ifexp})
            return
        if isinstance(n, ast.JoinedStr):
            for part in n.values:
                walk(part, in_ifexp)
            return
        if isinstance(n, ast.FormattedValue):
            tape.append({"lit": False, "node": n.value})
            return
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            walk(n.left, in_ifexp)
            walk(n.right, in_ifexp)
            return
        if isinstance(n, ast.IfExp):
            tape.append({"lit": False, "node": n.test})
            walk(n.body, True)
            walk(n.orelse, True)
            return
        if isinstance(n, ast.Call):
            func = n.func
            if isinstance(func, ast.Attribute):
                walk(func.value, in_ifexp)
            tape.append({"lit": False, "node": n})
            return
        if isinstance(n, (ast.Tuple, ast.List)):
            for elt in n.elts:
                walk(elt, in_ifexp)
            return
        tape.append({"lit": False, "node": n})

    walk(node, False)
    for index, item in enumerate(tape):
        # «что приезжает СРАЗУ ПОСЛЕ этого сегмента» — ось, без которой признак
        # обрыва подлежащего путает конец ВЫРАЖЕНИЯ с продолжением из чтения.
        item["followed_by_computed"] = (index + 1 < len(tape)
                                        and not tape[index + 1]["lit"])
    literals = [i for i in tape if i["lit"]]
    computed = [i["node"] for i in tape if not i["lit"]]
    return literals, computed


def claim_markers(text: str) -> list[str]:
    """Маркеры универсально-отрицательного утверждения в ОДНОМ сегменте."""
    low = text.lower()
    return [m for m in UNIVERSAL_NEGATIVE_MARKERS if m in low]


#: Длина хвоста, после которой сегмент считается ДОГОВОРЁННЫМ до конца. Замер
#: 04.12: у члена `push_base_provenance.py:172` сегмент — ровно «ни один из »,
#: то есть подлежащее утверждения приезжает СЛЕДУЮЩЕЙ, вычисляемой частью.
CUT_SUBJECT_TAIL_CHARS = 8


def quotes_someone(text: str, marker: str) -> bool:
    """Маркер лежит ВНУТРИ кавычек-ёлочек: это ЧУЖИЕ слова, не утверждение кода.

    Форма измерена 04.12 на `rebuildable_declaration_census.py:153` — там код
    дословно повторяет текст карточки («у ADR-1112 его нет вовсе»). Повторить
    чужое утверждение и утверждать самому — РАЗНЫЕ вещи, и мерка, их
    смешивающая, объявляет находкой цитату.
    """
    low = text.lower()
    at = low.find(marker)
    if at < 0:
        return False
    before, after = low[:at], low[at:]
    return ("«" in before and "»" in after) or before.count('"') % 2 == 1


def subject_arrives_computed(text: str, marker: str,
                             followed_by_computed: bool) -> bool:
    """Сегмент обрывается сразу после маркера, а подлежащее — вычисляемое.

    «ни один из » + `{names}`: популяция, о которой утверждение, ПРИЕЗЖАЕТ
    чтением. Признак проверяется на СТРУКТУРЕ (хвост сегмента плюс род
    СЛЕДУЮЩЕГО куска ленты), а не вхождением слова — дословный урок ADR-1184
    п. 6.

    Спрашивать «читает ли выражение ХОТЬ ЧТО-НИБУДЬ» вместо «приезжает ли
    чтение СРАЗУ ПОСЛЕ этого сегмента» нельзя: известный член ADR-1184 несёт
    маркер «никто» в САМОМ КОНЦЕ выражения и читает `regime_now` РАНЬШЕ — при
    грубой оси он получил бы род `cut_subject`, то есть мера потеряла бы
    единственного известного члена. Это не рассуждение: первая редакция
    признака была написана именно так, и контроль меры её ОТВЕРГ.
    """
    if not followed_by_computed:
        return False
    low = text.lower()
    at = low.find(marker)
    if at < 0:
        return False
    tail = low[at + len(marker):].strip(" \t:;,.—-·()")
    return len(tail) <= CUT_SUBJECT_TAIL_CHARS


def gating_chain(tree: ast.AST) -> dict[int, list[str]]:
    """Для КАЖДОГО узла — цепь гейтов над ним внутри его файла.

    Гейт есть НАБЛЮДЕНИЕ: дойти до оператора под `if`/`except`/`for` можно
    только после того, как что-то спросили у мира. Поэтому «есть ли гейт
    вообще» — это ось СТРУКТУРЫ, и мерить её можно механически, в отличие от
    вопроса «тот ли это гейт», который механически не разрешается (он назван
    ВТОРЫМ вопросом и объявлен НЕ ИЗМЕРЕННЫМ).
    """
    chains: dict[int, list[str]] = {}

    def walk(node: ast.AST, chain: list[str]) -> None:
        chains[id(node)] = chain
        label = type(node).__name__
        for field, value in ast.iter_fields(node):
            kids = value if isinstance(value, list) else [value]
            for kid in kids:
                if not isinstance(kid, ast.AST):
                    continue
                # Гейт добавляет СЕБЯ, когда спускается в охраняемую область, —
                # а не когда до него доходят сверху. Иначе условие `if` попадает
                # под собственный `if`, и носитель причины ВНУТРИ условия
                # читается как «под наблюдением», хотя он и ЕСТЬ наблюдение.
                # Первая редакция была написана наоборот, и поймала её сцена
                # `test_the_condition_of_the_if_is_not_itself_a_gate`.
                if isinstance(node, (ast.If, ast.While)):
                    nxt = chain if field == "test" else chain + [label]
                elif isinstance(node, (ast.For, ast.AsyncFor)):
                    nxt = chain + [label] if field in ("body", "orelse") else chain
                elif isinstance(node, ast.Try):
                    nxt = (chain + [label]
                           if field in ("handlers", "orelse", "finalbody") else chain)
                elif isinstance(node, ast.ExceptHandler):
                    nxt = chain + [label] if field == "body" else chain
                elif isinstance(node, ast.match_case):
                    nxt = chain + [label] if field == "body" else chain
                elif isinstance(node, (ast.ListComp, ast.SetComp,
                                       ast.GeneratorExp, ast.DictComp)):
                    nxt = chain + [label]
                else:
                    nxt = chain
                walk(kid, nxt)

    walk(tree, [])
    return chains


# ---------------------------------------------------------------------------
# носители причины в одном файле
# ---------------------------------------------------------------------------
def carriers(tree: ast.AST) -> list[tuple[str, int, ast.AST, ast.AST]]:
    """(имя носителя, строка, выражение-причина, узел для цепи гейтов).

    Четвёртый член — ОПЕРАТОР (или объемлющий узел) носителя: гейт стои́т над
    оператором, а не над выражением, и спрашивать цепь у выражения значило бы
    зачесть `IfExp` внутри значения за наблюдение (известный член ADR-1184 нёс
    его ровно так и был бы потерян).
    """
    found: list[tuple[str, int, ast.AST, ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if (isinstance(target, ast.Subscript)
                    and isinstance(target.value, ast.Name)
                    and target.value.id in GAP_DICT_NAMES):
                key = target.slice
                label = (f'{target.value.id}["{key.value}"]'
                         if isinstance(key, ast.Constant) else f"{target.value.id}[…]")
                found.append((label, node.lineno, node.value, node))
            elif (isinstance(target, ast.Subscript)
                    and isinstance(target.slice, ast.Constant)
                    and target.slice.value in REASON_KEYS):
                # `out["reason"] = …` — семья, которую первая редакция меры НЕ
                # ВИДЕЛА (замер 04.12: 665 носителей в 140 файлах). Перепись,
                # не знающая формы носителя, отвечает о поверхности, которой не
                # видела (дословный урок ADR-1174).
                found.append((f'[…]["{target.slice.value}"] =',
                              node.lineno, node.value, node))
            elif isinstance(target, ast.Name) and target.id in REASON_NAMES:
                found.append((f"{target.id} =", node.lineno, node.value, node))
        elif isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple) \
                and len(node.value.elts) == 2:
            head = node.value.elts[0]
            if isinstance(head, ast.Name) and head.id in REFUSAL_VERDICTS:
                found.append((f"return {head.id},", node.lineno,
                              node.value.elts[1], node))
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value in REASON_KEYS:
                    found.append((f'"{key.value}":',
                                  getattr(value, "lineno", node.lineno), value, node))
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg in REASON_NAMES:
                    found.append((f"{kw.arg}=",
                                  getattr(kw.value, "lineno", node.lineno),
                                  kw.value, node))
    return found


def guard_chain_fallthroughs(tree: ast.AST) -> set[int]:
    """Операторы, достижимые только ПОСЛЕ возвращающего сторожа того же тела.

    Третий НАЗВАННЫЙ род ложного срабатывания, измеренный 04.12 на живом
    дереве (8 членов). Форма — цепь `if … : return …`, а всё, что стои́т ниже,
    есть её ПРОВАЛ: каждую причину проверил СВОЙ сторож выше, и утверждение
    «ни одна из причин не наблюдена» этими сторожами и установлено.
    Синтаксически оператор не вложен ни в одну ветку, поэтому ось вложенности
    его не видит — и назвала бы находкой ровно тот код, который задаёт вопрос
    ПРАВИЛЬНО.

    **Прибор нашёл этой формой САМОГО СЕБЯ** (`literal_gap_reason_census.py`,
    строка `evidence["why"] = "… НЕ ГЕЙТИТ ни одно наблюдение"`), и это не
    совпадение: его собственное утверждение тоже установлено сторожем
    `if gates: return GATED` выше. Первая редакция оси смотрела ТОЛЬКО на
    последний оператор тела, своего же члена не видела и объявляла находкой
    верный код.

    Признак СТРУКТУРНЫЙ (есть ли возвращающий сторож ВЫШЕ в том же теле), а
    не словесный.

    **Граница оси названа:** она absolves ЛЮБОЙ оператор ниже сторожа, поэтому
    слепое утверждение в функции, у которой сторож стои́т выше по совсем
    другому поводу, мера ПРОПУСТИТ. Ошибка идёт в сторону «НЕ находка» —
    осознанно: краснота на верном коде учит отключать сторожа, а пропуск
    оставляет класс измеримым дальше. Выбор между двумя редакциями оси решил
    КОНТРОЛЬ: известного члена ADR-1184 широкая ось сохраняет (у
    `evaluate_from_state` возвращающего сторожа выше нет).
    """
    out: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = node.body
        if len(body) < 2:
            continue
        seen_guard = False
        for stmt in body:
            if seen_guard:
                out.add(id(stmt))
            if isinstance(stmt, ast.If) and any(
                    isinstance(sub, ast.Return) for sub in ast.walk(stmt)):
                seen_guard = True
    return out


def classify(expr: ast.AST, gates: list[str] | None = None,
             fallthrough: bool = False) -> tuple[str, dict]:
    """Род носителя причины + улика, по которой род перемеряется.

    `gates` — цепь гейтов над ОПЕРАТОРОМ (вход, а не свойство выражения).
    Умолчание `None` означает «гейтов нет», и это честно: вызывающий, который
    цепь не измерил, получает ответ о НЕГЕЙТИРОВАННОМ операторе.
    """
    literals, computed = segments(expr)
    claims = [(seg, claim_markers(seg["text"])) for seg in literals]
    claims = [(seg, found) for seg, found in claims if found]
    gates = list(gates or [])
    if not claims:
        return GATED, {"claim_segments": [], "markers": [], "gates": gates,
                       "why": "литерального утверждения о популяции в сегментах нет"}
    naked = [(seg, found) for seg, found in claims if not seg["ifexp_gated"]]
    evidence = {
        "claim_segments": [seg["text"].strip() for seg, _ in claims][:3],
        "markers": sorted({m for _, found in claims for m in found}),
        "gates": gates,
        "reads_anything": bool(computed),
        "claim_segments_total": len(claims),
        "claim_segments_naked": len(naked),
    }
    if gates:
        evidence["why"] = ("утверждение о популяции стои́т ПОД наблюдением: "
                           + " → ".join(gates))
        return GATED, evidence
    if not naked:
        evidence["why"] = ("утверждение о популяции лежит В ВЕТВИ тернарного "
                           "выражения: ветвь выбирает наблюдение")
        return GATED, evidence
    evidence["claim_segments"] = [seg["text"].strip() for seg, _ in naked][:3]
    evidence["markers"] = sorted({m for _, found in naked for m in found})
    # Два НАЗВАННЫХ рода ложного срабатывания, каждый измерен на живом дереве
    # 04.12 и каждый снимается СВОИМ признаком, а не общим ослаблением словаря.
    live = [(seg, [m for m in found
                   if not quotes_someone(seg["text"], m)
                   and not subject_arrives_computed(
                       seg["text"], m, seg["followed_by_computed"])])
            for seg, found in naked]
    live = [(seg, found) for seg, found in live if found]
    if not live:
        quoted = any(quotes_someone(seg["text"], m)
                     for seg, found in naked for m in found)
        evidence["why"] = ("маркер лежит внутри ЧУЖИХ слов (цитата)" if quoted else
                           "сегмент обрывается на маркере: подлежащее утверждения "
                           "приезжает вычисляемой частью")
        return (QUOTATION if quoted else CUT_SUBJECT), evidence
    evidence["claim_segments"] = [seg["text"].strip() for seg, _ in live][:3]
    evidence["markers"] = sorted({m for _, found in live for m in found})
    if fallthrough:
        evidence["why"] = ("оператор — ПРОВАЛ сквозь цепь возвращающих сторожей: "
                           "каждую причину проверил свой сторож выше")
        return FALLTHROUGH, evidence
    evidence["why"] = ("утверждение о популяции НЕ ГЕЙТИТ ни одно наблюдение: "
                       "оператор достигается всегда и сегмент лежит вне ветвей, "
                       "и состариться строка может только МОЛЧА")
    return TYPED_UNCONDITIONAL, evidence


# ---------------------------------------------------------------------------
# замер поверхности
# ---------------------------------------------------------------------------
def measure_surface(repo_root: pathlib.Path,
                    roots: tuple[str, ...] = DEFAULT_ROOTS) -> dict:
    """Перепись дерева. Дерево — ВХОД; охват — ВХОД; оба ПЕЧАТАЮТСЯ."""
    entries: list[dict] = []
    unmeasured: list[dict] = []
    files_read = 0
    missing_roots: list[str] = []
    for name in roots:
        base = repo_root / name
        if not base.is_dir():
            missing_roots.append(name)
            continue
        for path in sorted(base.rglob("*.py")):
            rel = str(path.relative_to(repo_root))
            if any(part in f"/{rel}" for part in EXCLUDED_PATH_PARTS):
                continue
            try:
                source = path.read_text(encoding="utf-8")
                tree = ast.parse(source)
            except BaseException as exc:  # noqa: BLE001 — причина обязана быть названа
                unmeasured.append({"path": rel,
                                   "reason": f"{type(exc).__name__}: {exc}"})
                continue
            files_read += 1
            chains = gating_chain(tree)
            tails = guard_chain_fallthroughs(tree)
            for label, lineno, expr, stmt in carriers(tree):
                kind, evidence = classify(expr, chains.get(id(stmt), []),
                                          id(stmt) in tails)
                if not evidence["claim_segments"]:
                    continue          # носитель без утверждения о популяции
                entries.append({"path": rel, "line": lineno, "carrier": label,
                                "kind": kind, **evidence})
    return {
        "repo_root": str(repo_root),
        "roots_declared": list(roots),
        "roots_missing": missing_roots,
        "files_read": files_read,
        "entries": entries,
        "unmeasured": unmeasured,
    }


def known_member_found() -> tuple[bool, str]:
    """Находит ли мера ИЗВЕСТНОГО члена (байты ADR-1184 ДО починки)?

    Контроль самой меры, а не дерева: перепись, потерявшая известного члена,
    отвечает на СВОЙ вопрос — и обязана ОТКАЗАТЬ, а не доложить «предмет пуст».
    """
    try:
        tree = ast.parse(KNOWN_MEMBER_SOURCE)
    except BaseException as exc:  # noqa: BLE001
        return False, f"байты известного члена не разбираются: {type(exc).__name__}: {exc}"
    chains = gating_chain(tree)
    tails = guard_chain_fallthroughs(tree)
    got = [classify(expr, chains.get(id(stmt), []), id(stmt) in tails)[0]
           for _, _, expr, stmt in carriers(tree)]
    if not got:
        return False, "носителя причины в байтах известного члена мера НЕ ВИДИТ"
    if KNOWN_MEMBER_KIND not in got:
        return False, (f"известный член получил род {got} вместо "
                       f"ожидаемого `{KNOWN_MEMBER_KIND}`")
    return True, f"известный член найден и отнесён к `{KNOWN_MEMBER_KIND}`"


def summarise(census: dict) -> dict:
    by_kind = {kind: 0 for kind in KINDS}
    for entry in census["entries"]:
        by_kind[entry["kind"]] += 1
    by_kind[UNMEASURED] = len(census["unmeasured"])
    subject = sum(by_kind[k] for k in SUBJECT_KINDS)
    return {"by_kind": by_kind, "subject": subject, "gated": by_kind[GATED]}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ or "")
    parser.add_argument("--repo-root", default=None,
                        help="дерево замера (умолчание ПЕЧАТАЕТСЯ)")
    parser.add_argument("--roots", nargs="*", default=None,
                        help=f"каталоги охвата (умолчание {' '.join(DEFAULT_ROOTS)})")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--surface", action="store_true",
                        help="печатать ВСЮ поверхность, не только предмет")
    args = parser.parse_args(argv)

    declared = args.repo_root is not None
    repo_root = pathlib.Path(args.repo_root or
                             pathlib.Path(__file__).resolve().parents[1]).resolve()
    if not repo_root.is_dir():
        print(f"НЕ ИЗМЕРЕНО: названное дерево не читается: {repo_root}", file=sys.stderr)
        return 2
    roots = tuple(args.roots) if args.roots else DEFAULT_ROOTS

    ok, control = known_member_found()
    census = measure_surface(repo_root, roots)
    stats = summarise(census)
    census["known_member_control"] = {"found": ok, "detail": control}
    census.update(stats)

    if args.json:
        print(json.dumps(census, ensure_ascii=False, indent=2))
    else:
        print(f"дерево: {repo_root} ({'НАЗВАНО входом' if declared else 'УМОЛЧАНИЕ'})")
        print(f"охват: {', '.join(roots)} — тесты ВНЕ охвата (граница охвата, "
              f"а не замер их пустоты); файлов разобрано {census['files_read']}")
        if census["roots_missing"]:
            print(f"НЕ ИЗМЕРЕНО каталогов: {census['roots_missing']}")
        print(f"контроль меры: {control}")
        by_kind = stats["by_kind"]
        print(f"носителей с утверждением о популяции: "
              f"{by_kind[GATED] + stats['subject']}  "
              f"(под наблюдением {by_kind[GATED]})")
        for entry in sorted(census["entries"],
                            key=lambda e: (e["kind"], e["path"], e["line"])):
            if entry["kind"] == GATED and not args.surface:
                continue
            mark = "✅" if entry["kind"] == GATED else "🚨"
            print(f"  {mark} [{entry['kind']}] {entry['path']}:{entry['line']} "
                  f"{entry['carrier']}")
            print(f"       маркеры {entry['markers']} · {entry['why']}")
            for seg in entry["claim_segments"]:
                print(f"       сегмент: {seg[:160]}")
        for item in census["unmeasured"]:
            print(f"  [НЕ ИЗМЕРЕНО] {item['path']}: {item['reason']}")
        print(f"ПРЕДМЕТ: {stats['subject']} — утверждений о популяции, которые "
              f"НЕ ГЕЙТИТ ни одно наблюдение")
        print(f"ВТОРОЙ ВОПРОС, ВНЕ вердикта и НЕ ИЗМЕРЕН: у {by_kind[GATED]} "
              f"носителей наблюдение ЕСТЬ, но ТОТ ли это предмет, о котором "
              f"говорит утверждение, механически не разрешается — нулём это не "
              f"считается")
        print("ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, ни стоп-кран, ни "
              "аллокатор, ни живое data/, ни landing/ им не трогаются")

    if not ok:
        return 2
    if census["unmeasured"]:
        return 2
    return 1 if stats["subject"] else 0


if __name__ == "__main__":
    sys.exit(main())
