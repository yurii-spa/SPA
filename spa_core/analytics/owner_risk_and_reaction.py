#!/usr/bin/env python3
"""owner_risk_and_reaction.py — ДВА производителя выводов §36 приказа «Portfolio CIO».

Зачем модуль существует
=======================
ТЗ «Portfolio CIO», §36 «Owner UI», перечисляет девять выводов основного экрана.
Семь из них с 02.12 производятся и доходят до владельца (ADR-1166/1167). **Двух не
было ВОВСЕ — и не потому, что их забыли напечатать, а потому, что их НИКТО НЕ
СЧИТАЛ** (замер прибора §36, 2026-12-02, два CRITICAL
``output_absent:Изменится ли риск`` и ``output_absent:Нужна ли моя реакция``;
карточка ``inbox-dva-vyvoda-osnovnogo-ekrana-ne-schitaet``):

* **«Изменится ли риск»** — меры риска «до/после» предлагаемого хода не было
  нигде. Ближайшее, что лежало в записи решения, — ``admissible_trim.policy.
  approved`` (да/нет RiskPolicy по урезанному предложению); это ответ на ДРУГОЙ
  вопрос («можно ли вообще»), а не на вопрос владельца («станет ли рискованнее»).
* **«Нужна ли моя реакция»** — признака «тут нужен владелец» у записи решения не
  было. На экране стоя́л счётчик очереди карточек («Ждут тебя: карточек N»), то
  есть ответ про ОЧЕРЕДЬ, а не про РЕШЕНИЕ ДНЯ.

Чего модуль НЕ делает
=====================
Он **ADVISORY и только ЧИТАЕТ**: ни одной позиции не двигает, ни одного порога
RiskPolicy не называет своим, в ``data/`` не пишет, записи решения не правит
(её пишет денежный путь — предмет №1 ADR-285). Он не является второй RiskPolicy:
слово «риск» здесь означает РОВНО перечисленные ниже оси и ничего сверх них,
и то, чего он не видит, названо вслух (:data:`NOT_MEASURED_AXES`) — а не
подразумевается нулём (инв. #17).

Числа он тоже не выдумывает: **все оси считаются из долей, которые запись
решения уже несёт** (``current_positions`` — «до», ``target_positions`` — «после»,
``capital_usd`` — знаменатель). Своего источника чисел у модуля нет, третьего
места для чисел он не создаёт (``.claude/rules/site-numbers.md``).

Почему оси именно эти
=====================
Взяты те и только те, которые ИЗМЕРИМЫ из записи решения обеими сторонами
(«до» и «после»). Каждая ось объявляет, в какую сторону она означает РОСТ риска,
потому что у подушки кэша знак обратный: больше кэша — риска МЕНЬШЕ, и сложить
её с концентрацией без объявленного знака значило бы сложить разнородное.

Вердикт монотонен и ошибается в сторону ОКЛИКА: ухудшилась хотя бы одна ось ⇒
«риск выше», даже если другие улучшились. Обратное правило («в среднем лучше»)
потребовало бы весов осей, а весов владелец не называл — выдумать их значило бы
выдать предпочтение автора за меру.

Три исхода у каждой двери (инв. #17)
====================================
``{"kind": "measured", …}`` — посчитано · ``{"kind": "measured", "verdict":
"same"}`` — посчитано и РАВНО нулю (риск не меняется; это ОТВЕТ, а не молчание) ·
``{"kind": "unmeasured", "reason": "…"}`` — посчитать нечем, и причина НАЗВАНА.

Правило «нужна ли реакция» — АГЕНТА, и это сказано вслух
========================================================
Владелец своего правила не называл; карточка прямо предлагает: «Если захочешь
задать СВОЁ правило для „нужна ли моя реакция“ — скажи, и агент возьмёт его
вместо своего». Поэтому правило объявлено ОДНИМ замкнутым перечнем
:data:`REACTION_TRIGGERS` — чтобы его можно было прочитать, оспорить и заменить
одной правкой, а не искать по коду. Каждый сработавший повод НАЗЫВАЕТСЯ.

stdlib only, never raises.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple, TypeGuard

__all__ = [
    "RISK_AXES", "NOT_MEASURED_AXES", "REACTION_TRIGGERS",
    "RISK_PHRASES", "REACTION_PHRASES", "AXIS_RENDER",
    "shares", "risk_shift", "reaction_needed", "risk_before_after",
]

# ───────────────────────────── объявления ────────────────────────────────────

#: Ось риска → (слово владельца, РОСТ оси означает рост риска?). Перечень ЗАМКНУТ:
#: добавление оси есть утверждение «эту сторону риска запись решения показывает
#: обеими половинами», и сторож требует для неё сцену в обе стороны.
RISK_AXES: Tuple[Tuple[str, str, bool], ...] = (
    ("concentration_pp", "доля одного протокола", True),
    ("cash_buffer_pp", "подушка кэша", False),
    ("spread_hhi", "разброс по протоколам", True),
    ("unevidenced_legs", "ставки без доказательства", True),
)

#: Стороны риска, которых запись решения НЕ показывает, — названы ПОИМЁННО.
#: Нулём их отсутствие не считается: вердикт этого модуля есть ответ об осях
#: :data:`RISK_AXES`, а не о риске целиком, и читатель обязан это видеть.
NOT_MEASURED_AXES: Tuple[str, ...] = (
    "ярлык тира протокола (T1/T2/T3) — в записи решения его нет",
    "размер пула и пол TVL — в записи решения их нет",
    "ликвидность выхода и стоимость будущего выхода — §13/§14, не производятся",
    "корреляция протоколов между собой — не производится никем",
)

#: Поводы окликнуть владельца. Перечень ЗАМКНУТ и это ПРАВИЛО АГЕНТА (см. докстринг
#: модуля): ключ записи → слово владельца → значение, при котором повод срабатывает.
#: ``None`` в третьем поле означает «срабатывает на ЛЮБОМ значении, кроме
#: объявленного безопасного», и такие поводы разобраны поимённо в
#: :func:`reaction_needed` — молчаливой ветки у них нет.
REACTION_TRIGGERS: Tuple[Tuple[str, str], ...] = (
    ("policy_refused", "политика отказала предложению"),
    ("trimmed_by_gate", "предложение урезано гейтом"),
    ("warnings", "у записи есть предупреждения"),
    ("verdict_is_a_move", "советник предлагает переложить"),
    ("target_not_fully_evidenced", "не все ставки цели доказаны"),
    ("risk_goes_up", "риск после хода выше"),
)

#: Фразы владельца, которыми основной экран отвечает «изменится ли риск».
#: Словарь ЗАМКНУТ и НАРОЧНО узок: ни одна из фраз не встречается на экране ни в
#: одной другой строке, поэтому доходимость этого вывода различима. Фраза вроде
#: «без изменений» сюда НЕ ГОДИТСЯ — она уже стои́т на экране у позиций
#: («позиции без изменений»), и мерка доходимости зеленела бы от ЧУЖОЙ строки.
RISK_PHRASES: Tuple[str, ...] = ("риск ниже", "риск выше", "риск не меняется")

#: Фразы владельца для «нужна ли моя реакция». «Ждут тебя» сюда НЕ ВХОДИТ
#: намеренно: это счётчик ОЧЕРЕДИ карточек, и сам прибор §36 называет его
#: «ответом на другой вопрос». Держать его в словаре этого вывода значило бы
#: объявить вывод дошедшим от строки, которая на него не отвечает.
REACTION_PHRASES: Tuple[str, ...] = ("реакция не нужна", "нужна твоя реакция")

#: Вердикт :func:`risk_shift` → фраза владельца. Третьего исхода тут нет: он
#: выражен ``kind == "unmeasured"``, а не словом-заглушкой.
_RISK_WORD: Dict[str, str] = {"down": "риск ниже", "up": "риск выше", "same": "риск не меняется"}

_MEASURED = "measured"
_UNMEASURED = "unmeasured"


# ───────────────────────────── доли ──────────────────────────────────────────

def _positive_number(value: object) -> Optional[float]:
    """Число > 0 либо ``None``. ``bool`` числом не считается (он ярлык, не величина)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    out = float(value)
    return out if out > 0.0 else None


def shares(positions: object, capital: object) -> Tuple[Optional[Dict[str, float]], Optional[str]]:
    """Доли позиций в процентах капитала, либо НАЗВАННАЯ причина, почему их нет.

    Пустая раскладка (``{}``) — это ОТВЕТ («всё в кэше»), а не отсутствие замера,
    поэтому она возвращает пустой словарь, а не причину. Отличает её от «нет
    ключа» вызывающий, и для этого же ``None``/не-словарь даёт причину.
    """
    cap = _positive_number(capital)
    if cap is None:
        return None, "капитала записи нет либо он не положителен — делить не на что"
    if not isinstance(positions, dict):
        return None, "раскладки позиций в записи нет либо она не словарь"
    out: Dict[str, float] = {}
    for key, value in positions.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        out[str(key)] = float(value) * 100.0 / cap
    return out, None


def _axis_values(sh: Dict[str, float], unevidenced: int) -> Dict[str, float]:
    """Значения ВСЕХ объявленных осей по одной раскладке."""
    weights = list(sh.values())
    deployed = sum(weights)
    return {
        "concentration_pp": max(weights) if weights else 0.0,
        "cash_buffer_pp": 100.0 - deployed,
        "spread_hhi": sum(w * w for w in weights),
        "unevidenced_legs": float(unevidenced),
    }


def _unevidenced_count(positions: object, evidenced: object) -> Optional[int]:
    """Сколько ног раскладки не несут доказанной ставки, либо ``None``.

    ``None`` возвращается, когда перечня доказанных ставок в записи НЕТ ВОВСЕ:
    тогда «ноль недоказанных» было бы выдумкой в сторону спокойствия.
    """
    if not isinstance(evidenced, dict) or not isinstance(positions, dict):
        return None
    return sum(1 for key in positions if key not in evidenced)


# ───────────────────────────── «изменится ли риск» ───────────────────────────

def risk_shift(record: object) -> Dict[str, Any]:
    """Мера риска «до/после» предлагаемого хода — ADVISORY, капитал не двигает.

    «До» — ``current_positions``, «после» — ``target_positions``, знаменатель —
    ``capital_usd``; все три уже лежат в записи решения, и ни одно число здесь
    не рождается. Вердикт: ``"up"`` (ухудшилась хотя бы одна ось) · ``"down"``
    (ни одна не ухудшилась, хотя бы одна улучшилась) · ``"same"`` (ни одна не
    двинулась — это ОТВЕТ, а не молчание).
    """
    if not isinstance(record, dict):
        return {"kind": _UNMEASURED, "verdict": None, "phrase": None, "axes": {},
                "worse": [], "better": [], "not_measured": list(NOT_MEASURED_AXES),
                "reason": "записи решения нет — сравнивать нечего"}
    capital = record.get("capital_usd")
    before, why_before = shares(record.get("current_positions"), capital)
    after, why_after = shares(record.get("target_positions"), capital)
    if before is None or after is None:
        return {"kind": _UNMEASURED, "verdict": None, "phrase": None, "axes": {},
                "worse": [], "better": [], "not_measured": list(NOT_MEASURED_AXES),
                "reason": ("половина сравнения не прочитана: «до» — "
                           f"{why_before or 'прочитано'}; «после» — {why_after or 'прочитано'}")}
    evidenced = record.get("apy_evidenced_pct")
    un_before = _unevidenced_count(record.get("current_positions"), evidenced)
    un_after = _unevidenced_count(record.get("target_positions"), evidenced)
    if un_before is None or un_after is None:
        return {"kind": _UNMEASURED, "verdict": None, "phrase": None, "axes": {},
                "worse": [], "better": [], "not_measured": list(NOT_MEASURED_AXES),
                "reason": ("перечня доказанных ставок (apy_evidenced_pct) в записи нет — "
                           "«ноль недоказанных ног» было бы выдумкой в сторону спокойствия")}
    vals_before = _axis_values(before, un_before)
    vals_after = _axis_values(after, un_after)

    axes: Dict[str, Dict[str, Any]] = {}
    worse: List[str] = []
    better: List[str] = []
    for key, owner_word, up_is_risk in RISK_AXES:
        lo, hi = vals_before[key], vals_after[key]
        delta = hi - lo
        # Знак оси объявлен в RISK_AXES, а не угадан здесь: у подушки кэша рост
        # означает ПАДЕНИЕ риска, и сложить её с концентрацией без знака нельзя.
        risk_delta = delta if up_is_risk else -delta
        axes[key] = {"owner_word": owner_word, "before": lo, "after": hi, "delta": delta,
                     "up_is_risk": up_is_risk,
                     "worse": risk_delta > 0.0 if risk_delta != 0.0 else False}
        if risk_delta > 0.0:
            worse.append(owner_word)
        elif risk_delta < 0.0:
            better.append(owner_word)

    verdict = "up" if worse else ("down" if better else "same")
    reason = (f"ухудшилось: {', '.join(worse)}" if worse else
              f"улучшилось: {', '.join(better)}" if better else
              "ни одна объявленная ось не двинулась")
    return {"kind": _MEASURED, "verdict": verdict, "phrase": _RISK_WORD[verdict],
            "axes": axes, "worse": worse, "better": better,
            "not_measured": list(NOT_MEASURED_AXES),
            "reason": (f"{reason}; осей объявлено {len(RISK_AXES)}, сторон риска "
                       f"ВНЕ замера {len(NOT_MEASURED_AXES)} и они названы поимённо")}


# ───────────────────────────── «нужна ли моя реакция» ────────────────────────

def _gate_false(record: Dict[str, Any], name: str) -> Optional[bool]:
    """Гейт записи ИМЕННО ``False``, либо ``None`` — гейта нет (инв. #17)."""
    gates = record.get("gates")
    if not isinstance(gates, dict) or name not in gates:
        return None
    return gates.get(name) is False


def reaction_needed(record: object, *, risk: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Признак «тут нужен владелец» — из ВЕРДИКТА и ГЕЙТОВ записи решения.

    ``risk`` — результат :func:`risk_shift` (вход, не пересчитывается здесь: одно
    значение, посчитанное дважды, расходится молча). Не подан ⇒ повод
    ``risk_goes_up`` остаётся НЕ ИЗМЕРЕННЫМ и называется, а не читается как «нет».
    """
    base = {"kind": _UNMEASURED, "needed": None, "phrase": None, "triggers": [],
            "unmeasured_triggers": [], "reason": ""}
    if not isinstance(record, dict):
        return dict(base, reason="записи решения нет — спрашивать нечего")

    fired: List[str] = []
    unknown: List[str] = []
    words = dict(REACTION_TRIGGERS)

    policy = record.get("admissible_trim")
    policy = policy.get("policy") if isinstance(policy, dict) else None
    if isinstance(policy, dict) and "approved" in policy:
        if policy.get("approved") is False:
            fired.append("policy_refused")
    else:
        unknown.append("policy_refused")
    if isinstance(policy, dict) and "trimmed_by_gate" in policy:
        if policy.get("trimmed_by_gate") is True:
            fired.append("trimmed_by_gate")
    else:
        unknown.append("trimmed_by_gate")

    warnings = record.get("warnings_count")
    if isinstance(warnings, bool) or not isinstance(warnings, (int, float)):
        unknown.append("warnings")
    elif warnings > 0:
        fired.append("warnings")

    verdict = record.get("verdict")
    if verdict is None or not str(verdict).strip():
        unknown.append("verdict_is_a_move")
    elif str(verdict).strip() != "HOLD":
        # «Не HOLD» и есть «предлагается ход»: словарь вердиктов объявлен у двери
        # слов владельца, и перечислять его здесь второй раз значило бы завести
        # второй источник одного перечня.
        fired.append("verdict_is_a_move")

    evidenced_gate = _gate_false(record, "target_fully_evidenced")
    if evidenced_gate is None:
        unknown.append("target_not_fully_evidenced")
    elif evidenced_gate:
        fired.append("target_not_fully_evidenced")

    if not isinstance(risk, dict) or risk.get("kind") != _MEASURED:
        unknown.append("risk_goes_up")
    elif risk.get("verdict") == "up":
        fired.append("risk_goes_up")

    # ВСЕ поводы неизмеримы ⇒ ответа нет. Хотя бы один измерен ⇒ ответ ЕСТЬ, а
    # неизмеренные поводы НАЗЫВАЮТСЯ рядом: «оклик не нужен» при неизвестном поводе
    # был бы молчанием в опасную сторону, поэтому неизвестное печатается всегда.
    if len(unknown) == len(REACTION_TRIGGERS):
        return dict(base, unmeasured_triggers=unknown,
                    reason=("ни один из объявленных поводов не измерим: "
                            + ", ".join(words[k] for k in unknown)))
    needed = bool(fired)
    tail = ("; НЕ ИЗМЕРЕНЫ поводы: " + ", ".join(words[k] for k in unknown)) if unknown else ""
    return {"kind": _MEASURED, "needed": needed,
            "phrase": "нужна твоя реакция" if needed else "реакция не нужна",
            "triggers": fired, "unmeasured_triggers": unknown,
            "reason": (("сработало: " + ", ".join(words[k] for k in fired)) if fired
                       else "ни один объявленный повод не сработал") + tail}


def owner_outputs(record: object) -> Dict[str, Any]:
    """ОБА вывода §36 одним зовом — ровно та форма, в которой их берёт сборщик
    отчёта: мера риска считается ОДИН раз и подаётся второй двери входом."""
    risk = risk_shift(record)
    return {"risk": risk, "reaction": reaction_needed(record, risk=risk)}


# ───────────────────────────── §34: «Risk (before · after)» ──────────────────

#: Ось → (знаков после запятой, единица), которыми ось ПЕЧАТАЕТСЯ владельцу.
#: Объявление живёт ЗДЕСЬ, у производителя, а не у писателя отчёта: разойдись
#: две записи — и мера доходимости сверяла бы равенство с числом, напечатанным
#: в другой точности, то есть отвечала бы «не доходит» про верную строку.
#: Перечень ЗАМКНУТ по :data:`RISK_AXES`; ось без записи — НЕ ИЗМЕРЕНО с
#: названной причиной, а не напечатанный по умолчанию ноль знаков (инв. #17).
AXIS_RENDER: Dict[str, Tuple[int, str]] = {
    "concentration_pp": (3, " %"),
    "cash_buffer_pp": (3, " %"),
    "spread_hhi": (1, ""),
    "unevidenced_legs": (0, " шт"),
}


def _is_number(value: object) -> TypeGuard[float]:
    """Число, которое можно НАПЕЧАТАТЬ. ``bool`` числом не считается (он ярлык)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def risk_before_after(record: object) -> Dict[str, Any]:
    """§34 ТЗ «Portfolio CIO», пункт ``Risk (before · after)`` — ЕДИНСТВЕННАЯ дверь.

    Зачем отдельная дверь, когда есть :func:`risk_shift`. §36 спрашивает у меры
    СЛОВО («риск выше»), а §34 — ДВА ЧИСЛА у каждой стороны («до · после»).
    Это разные выдачи одной меры, и собери их писатель отчёта сам — у чисел
    появилось бы второе место (``.claude/rules/site-numbers.md``), а прибор §34
    сверял бы доходимость с ВТОРЫМ написанием. Поэтому пары собираются здесь
    один раз, и отсюда их берут ОБА читателя: писатель CIO-секции отчёта и
    прибор §34 (``daily_report_census.ITEM_SPEC['Risk']['derived']``).

    Ни одного числа дверь не рождает: все восемь берутся у :func:`risk_shift`,
    который считает их из долей записи решения. Своего источника нет.

    Три исхода (инв. #17):

    * ``kind == "measured"`` — ``pairs`` несёт по два числа на каждую
      объявленную ось, ``rows`` — те же числа вместе с точностью печати;
    * ``kind == "unmeasured"`` — причина НАЗВАНА (мера не посчиталась, либо у
      объявленной оси нет записи в :data:`AXIS_RENDER` — «напечатать нечем» не
      есть «риск не измерен», и обе причины печатаются раздельно);
    * «посчитано и РАВНО нулю» выражено числами (``before == after``) и
      вердиктом ``same``, а не отсутствием ответа.

    Never raises.
    """
    doc = risk_shift(record)
    base = {"pairs": {}, "rows": [], "verdict": doc.get("verdict"),
            "phrase": doc.get("phrase"), "not_measured": list(NOT_MEASURED_AXES)}
    if doc.get("kind") != _MEASURED:
        return {**base, "kind": _UNMEASURED, "reason": doc.get("reason")}
    undeclared = [key for key, _, _ in RISK_AXES if key not in AXIS_RENDER]
    if undeclared:
        return {**base, "kind": _UNMEASURED,
                "reason": (f"мера посчитана, а печатать нечем: у объявленных осей "
                           f"{undeclared} нет записи в AXIS_RENDER — точность печати "
                           f"выдумывать запрещено")}
    pairs: Dict[str, float] = {}
    rows: List[Dict[str, Any]] = []
    for key, owner_word, _ in RISK_AXES:
        axis = (doc.get("axes") or {}).get(key) or {}
        decimals, unit = AXIS_RENDER[key]
        before, after = axis.get("before"), axis.get("after")
        # Половина пары, которой нет, НЕ кладётся в `pairs` под видом числа: «до» без
        # «после» — это не «ноль», а неполное сравнение, и читатель доходимости начал
        # бы сверять равенство с выдумкой (инв. #17).
        if not _is_number(before) or not _is_number(after):
            return {**base, "kind": _UNMEASURED,
                    "reason": (f"вердикт меры есть, а у оси «{owner_word}» половина пары "
                               f"не число: до={before!r}, после={after!r} — сравнивать нечем")}
        rows.append({"key": key, "owner_word": owner_word, "before": float(before),
                     "after": float(after), "decimals": decimals, "unit": unit,
                     "worse": axis.get("worse")})
        pairs[f"{owner_word} · до"] = float(before)
        pairs[f"{owner_word} · после"] = float(after)
    return {**base, "kind": _MEASURED, "pairs": pairs, "rows": rows,
            "reason": doc.get("reason")}


def _print(doc: Dict[str, Any]) -> None:
    risk, reaction = doc["risk"], doc["reaction"]
    print(f"«Изменится ли риск»: {risk['kind']} — {risk.get('phrase') or 'НЕ ИЗМЕРЕНО'}; "
          f"{risk['reason']}")
    for key, owner_word, _ in RISK_AXES:
        row = (risk.get("axes") or {}).get(key)
        if row is None:
            continue
        print(f"   {owner_word}: до {row['before']:.4f} → после {row['after']:.4f} "
              f"(сдвиг {row['delta']:+.4f}, хуже: {row['worse']})")
    for name in risk.get("not_measured") or ():
        print(f"   [ВНЕ ЗАМЕРА] {name}")
    print(f"«Нужна ли моя реакция»: {reaction['kind']} — "
          f"{reaction.get('phrase') or 'НЕ ИЗМЕРЕНО'}; {reaction['reason']}")
    print("ADVISORY: только ЧИТАЕТ — записи решения, порогов RiskPolicy, позиций и data/ "
          "не трогает; правило оклика — АГЕНТА, владелец вправе заменить его своим")


def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse
    import json
    import os

    ap = argparse.ArgumentParser(
        description="§36 ТЗ «Portfolio CIO»: мера риска «до/после» хода и признак "
                    "«нужна реакция владельца» по ПОСЛЕДНЕЙ записи решения")
    ap.add_argument("--data-dir", default=None,
                    help="каталог живого состояния (из worktree его НЕТ по построению — "
                         "передавать прод-дерево)")
    ns = ap.parse_args(list(argv) if argv is not None else None)
    base = ns.data_dir or os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
    path = os.path.join(base, "allocation_rationale_history.jsonl")
    print(f"каталог данных: {base} (ВЫБОР НАПЕЧАТАН, не угадан)")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            rows = [line for line in fh if line.strip()]
    except OSError as exc:
        print(f"НЕ ИЗМЕРЕНО: лента решений не прочитана: {exc}")
        return 2
    if not rows:
        print("НЕ ИЗМЕРЕНО: лента решений пуста — последней записи нет")
        return 2
    try:
        record = json.loads(rows[-1])
    except ValueError as exc:
        print(f"НЕ ИЗМЕРЕНО: последняя запись ленты не разобрана: {exc}")
        return 2
    doc = owner_outputs(record)
    _print(doc)
    if doc["risk"]["kind"] != _MEASURED or doc["reaction"]["kind"] != _MEASURED:
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
