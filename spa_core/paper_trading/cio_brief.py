"""CIO Brief — human-readable WHERE/HOW MUCH/WHY/WHY NOW per book (ADR-060 phase 0).

SPA CIO oversight, phase C (docs/ideas/2026-08-29-cio-oversight-layer.md). Reads the
append-only verdict history phase F already writes (``allocation_rationale_history.jsonl``,
via :func:`spa_core.paper_trading.shadow_trigger_eval.load_history`) and turns the LATEST
record into short RU prose. Computes nothing new: every number/flag used here already
exists in the ledger (phase E's ``policy_version``/``mode``, phase F's ``legs``/``gates``).

Book scoping: ``write_shadow_rationale`` now runs from all three cycles
(``cycle_runner.py`` / ``hy_cycle.py`` / ``lp_cycle.py``), each into its OWN
append-only ledger (:func:`spa_core.paper_trading.allocation_rationale.history_filename`).
This module reads each book's ledger separately via ``load_history(data_dir, book_id=...)``
and briefs it from ITS OWN latest record. A book whose ledger genuinely does not exist
yet (or is empty) still reports that plainly (:func:`no_record_brief`) rather than
inventing one — that fallback used to be unconditional for Balanced/Aggressive because
neither cycle called the writer at all; now it fires only on a genuinely empty ledger.

Pure display layer: never mutates a position, never gates a trade. Read-only, fail-open —
a bug here must degrade to a safe dict, never raise into the caller (matches
``spa_core.alerts.daily_report``'s contract).

LLM forbidden. Pure stdlib. Deterministic template strings only.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional

from spa_core.paper_trading.shadow_trigger_eval import load_history
from spa_core.utils.observation import observed_number

log = logging.getLogger("spa.paper_trading.cio_brief")

#: Compact RU label per gate key (spa_core.allocator.rebalance_economics.evaluate()'s
#: Decision.gates). Order matters for the WHY sentence — most decisive first.
GATE_LABELS: Dict[str, str] = {
    "gain_above_band": "выгода выше порога",
    "payback_within_horizon": "окупаемость в срок",
    "cooldown_ok": "не в кулдауне",
    "min_hold_ok": "мин. срок удержания пройден",
    "move_turnover_ok": "оборот хода в бюджете",
    "move_amount_ok": "сумма хода под потолком",
    "week_turnover_ok": "недельный оборот в бюджете",
    "day_turnover_ok": "дневной оборот в бюджете",
    "target_fully_evidenced": "цель полностью доказана",
}

_NO_RECORD_REASON = "no_decision_record_for_book"


def no_record_brief(label: str) -> dict:
    """Explicit "not wired for this book" state — Balanced/Aggressive today.

    A fixed function rather than calling :func:`brief_from_history` with an empty
    list: the reason must read as "this book has no producer at all", not
    "coincidentally no history yet" — those are different facts for a reader to act on.
    """
    return {"available": False, "reason": _NO_RECORD_REASON, "label": label}


def _top_positions(positions: Optional[Dict[str, float]], n: int = 3) -> List[dict]:
    items = sorted(((p, float(v or 0.0)) for p, v in (positions or {}).items()),
                    key=lambda kv: -kv[1])
    return [{"protocol": p, "usd": round(v, 2)} for p, v in items[:n] if v > 0]


def _where_text(rec: dict) -> str:
    top = _top_positions(rec.get("current_positions"))
    legs = rec.get("legs") or []
    held = ", ".join(f"{p['protocol']} (${p['usd']:,.0f})" for p in top) or "капитал не развёрнут"
    if not legs:
        return f"Держит: {held}."
    moves = ", ".join(
        f"{'+' if leg.get('direction') == 'increase' else '−'}{leg.get('protocol')} "
        f"(${abs(float(leg.get('delta_usd') or 0.0)):,.0f})" for leg in legs)
    return f"Держит: {held}. Предложенный ход: {moves}."


def _how_much_text(rec: dict) -> str:
    legs = rec.get("legs") or []
    turnover = rec.get("turnover_usd")
    cost = rec.get("cost_usd")
    if not legs or turnover is None:
        return "Ход этим циклом не размерялся — материальных ног нет."
    return f"Оборот ${float(turnover):,.0f} ({float(rec.get('turnover_frac') or 0.0):.1%} капитала), стоимость ${float(cost or 0.0):,.2f}."


def _why_text(rec: dict) -> dict:
    """Returns {"text": str, "gates_evidenced": bool} — never invents a gate verdict
    for a pre-phase-F (``shadow-hist-v1``) record that carries no ``gates``."""
    reasons = list(rec.get("reasons") or [])
    gates = rec.get("gates")
    reasons_text = "; ".join(reasons) if reasons else "без явных причин (в пределах полос)"
    if not isinstance(gates, dict) or not gates:
        return {"text": reasons_text, "gates_evidenced": False}
    failed = [GATE_LABELS.get(str(k), str(k)) for k, ok in gates.items() if not ok]
    gate_text = ("все критерии пройдены" if not failed
                 else "не пройдено: " + ", ".join(failed))
    return {"text": f"{reasons_text}. Критерии: {gate_text}.", "gates_evidenced": True}


def _unchanged_run(records: List[dict]) -> Optional[List[dict]]:
    """Серия записей подряд с ТЕМ ЖЕ вердиктом и теми же причинами.

    ``None`` — серии нет: сравнивать не с чем (одна запись) либо вердикт/критерий
    только что изменился, и тогда «сколько дней без изменений» — вопрос не о
    этой истории. Отдельная функция потому, что по одной и той же серии
    отвечают ДВА разных читателя (проза и число), и два обхода разошлись бы.
    """
    if len(records) < 2:
        return None
    latest, prev = records[-1], records[-2]
    if latest.get("verdict") != prev.get("verdict"):
        return None
    lg, pg = latest.get("gates"), prev.get("gates")
    if isinstance(lg, dict) and isinstance(pg, dict) and lg and pg:
        if any(k in pg and lg[k] != pg[k] for k in lg):
            return None
    run = [latest]
    baseline_reasons = latest.get("reasons")
    for rec in reversed(records[:-1]):
        if rec.get("verdict") == latest.get("verdict") \
                and rec.get("reasons") == baseline_reasons:
            run.append(rec)
        else:
            break
    return run


def _unchanged_days(records: List[dict]) -> Optional[int]:
    """Сколько РАЗНЫХ дней длится неизменность. ``None`` = НЕ ИЗМЕРЕНО (ADR-765).

    Уезжает ПОЛЕМ ``unchanged_days`` рядом с прозой: сверять серию подстрокой в
    тексте — не зачёт (ADR-333), а «не измерено» в прозе неотличимо от нуля.

    **Считаются ДНИ, а не записи.** Лента рукава пишется ≈16 раз за цикл, и
    прежняя мера, считавшая записи под словом «день», сообщала владельцу
    «323-й день подряд» на ленте возрастом 45 дней — число больше её
    собственного возраста в семь раз (замер 16.10: настоящая серия 14 дн.;
    у `aggressive` 346 против 15; у `conservative` 5 против 1). Мерить по дням
    требует и сама находка цикла #877 («знаменатель по этим лентам надо брать
    ПО ДНЯМ»). Запись без ``cycle_date`` даёт ТРЕТИЙ исход — ``None``, а не
    число записей.
    """
    run = _unchanged_run(records)
    if run is None:
        return None
    dates = [rec.get("cycle_date") for rec in run]
    if any(not isinstance(d, str) or not d for d in dates):
        return None
    return len(set(dates))


def _why_now_text(records: List[dict]) -> str:
    """Diffs the latest record against the previous one. Grounded only in what the
    ledger already has — no new state, no fabricated "unchanged".

    Проза о серии говорит ровно то, что измерил :func:`_unchanged_days`: если
    число дней не измерено, текст НАЗЫВАЕТ это, а не подставляет число записей.
    """
    if len(records) < 2:
        return "первый записанный цикл, сравнивать не с чем."
    latest, prev = records[-1], records[-2]
    lv, pv = latest.get("verdict"), prev.get("verdict")
    if lv != pv:
        return f"вердикт изменился: {pv} → {lv}."
    lg, pg = latest.get("gates"), prev.get("gates")
    if isinstance(lg, dict) and isinstance(pg, dict) and lg and pg:
        flipped = [GATE_LABELS.get(str(k), str(k)) for k in lg
                   if k in pg and lg[k] != pg[k]]
        if flipped:
            return "изменился критерий: " + ", ".join(flipped) + "."
    run = _unchanged_run(records) or [latest]
    days = _unchanged_days(records)
    if days is None:
        return ("рутинно — без изменений {} записей подряд; в ДНЯХ не измерено: "
                "у записи серии нет даты цикла.".format(len(run)))
    if days <= 1:
        return ("рутинно — без заметных изменений (всё в пределах одного дня, "
                "записей {}).".format(len(run)))
    return f"рутинно — {days}-й день подряд без изменений."


#: Три ЧИСЛА критерия §49 `Owner visibility` приказа владельца «Portfolio CIO»
#: и ключ журнала, которым каждое записано. Порядок — как в словах владельца:
#: «current/optimal APY, Yield Gap». Четвёртый предмет критерия (recommendation)
#: в перечень не входит: он уже уезжал полем ``verdict``.
#:
#: Почему перечень существует отдельной таблицей, а не тремя строками внутри
#: выдачи: замер #709 (ADR-488) показал, что журнал нёс все четыре предмета
#: своими полями, а слой отображения оставлял ОДИН и роняли три — то есть
#: материал лежал в одном поле от читателя. Таблица делает пропажу поля
#: измеримой снаружи (`spa_core.monitoring.owner_visibility_census` сверяет
#: ЗНАЧЕНИЕ, а не подстроку), а не вопросом внимательности следующего автора.
OWNER_NUMBER_FIELDS: tuple[tuple[str, str], ...] = (
    ("current_apy_pp", "book_apy_pp"),
    ("optimal_apy_pp", "target_apy_pp"),
    ("yield_gap_pp", "gain_pp"),
)

#: Род всех трёх чисел, объявленный В САМОЙ выдаче. Ставка без периода это
#: намерение, а не число (`.claude/rules/site-numbers.md`): читатель выдачи не
#: обязан догадываться, что `pp` здесь — процентные пункты ГОДОВОЙ ставки.
OWNER_NUMBER_UNIT = "процентные пункты годовой ставки (pp, annual)"

#: РОД двух из трёх чисел, объявленный В САМОЙ выдаче, той же формой, что и единица
#: выше (ADR-1155). ``optimal_apy_pp`` печатается из ``target_apy_pp`` записи, а цель —
#: лучший ДОПУСТИМЫЙ кандидат ОГРАНИЧЕННОГО перебора: ``trim_optimum`` сам зовёт свой
#: ответ «НИЖНЯЯ ГРАНИЦА, а не оптимум» (ADR-859). Значит ``yield_gap_pp`` = оптимум −
#: книга тоже НИЖНЯЯ граница разрыва, и читатель, понявший его как «вот сколько теряет
#: аллокация», прочтёт больше, чем сказано. Слой отображения ничего не пересчитывает —
#: он лишь ПЕРЕСТАЁТ молчать о роде того, что печатает (`docs/37`: у каждой claim есть
#: уровень эвиденса). Числа этой строкой не меняются ни одним знаком.
OWNER_OPTIMUM_BOUND = (
    "«optimal_apy_pp» — НИЖНЯЯ ГРАНИЦА оптимума, а не оптимум: перебираются подмножества "
    "ног предложения, раскладка внутри фиксирована спредом (ADR-859). Поэтому "
    "«yield_gap_pp» читается как «теряем НЕ МЕНЬШЕ столького», а не «теряем ровно столько»."
)


def _owner_numbers(rec: dict) -> dict:
    """Три числа §49 — ИЗ ЗАПИСИ, ничего не пересчитывая заново.

    Слой отображения по своему контракту не считает («Computes nothing new»),
    поэтому здесь только чтение журнала. Отсутствие наблюдения представлено
    ОТДЕЛЬНЫМ значением (``None``) и названо списком ``numbers_missing``
    (инвариант #17): запись схемы ``shadow-hist-v1`` этих полей не несёт вовсе,
    и «поля нет» обязано быть отличимо от «ставка равна нулю» — у книг без
    материальных ног ``gain_pp`` РАВЕН нулю по-настоящему, и подставить туда
    ``None`` значило бы соврать в обратную сторону.
    """
    out: dict = {"numbers_unit": OWNER_NUMBER_UNIT, "optimum_bound": OWNER_OPTIMUM_BOUND}
    missing: List[str] = []
    for out_key, journal_key in OWNER_NUMBER_FIELDS:
        value = observed_number(rec, journal_key)
        out[out_key] = value
        if value is None:
            missing.append(journal_key)
    out["numbers_evidenced"] = not missing
    out["numbers_missing"] = missing
    return out


#: Причина «взвешивать было нечего» — ровно те имена, которыми её называет
#: перепись (:mod:`spa_core.monitoring.vacuous_advice_census`). Одно имя на один
#: предмет: две копии разошлись бы, и сверка значения стала бы сверкой опечаток.
WEIGHED_REASON_SELF = "target_is_the_held_book"
WEIGHED_REASON_DRIFT = "differences_below_material_leg"
WEIGHED_REASON_POSITIONS_UNMEASURED = "positions_not_recorded"
WEIGHED_REASON_GATES_UNMEASURED = "gates_not_recorded"

#: Человеческая расшифровка причины — она и уезжает владельцу в прозе `why`.
_WEIGHED_REASON_TEXT: Dict[str, str] = {
    WEIGHED_REASON_SELF: ("Альтернатива НЕ взвешивалась: предложенная цель "
                          "совпадает с держимой книгой — сравнивать было не с чем"),
    WEIGHED_REASON_DRIFT: ("Альтернатива не взвешивалась: цель отличается от "
                           "книги меньше, чем на материальную ногу"),
    WEIGHED_REASON_POSITIONS_UNMEASURED: (
        "Взвешивалась ли альтернатива — НЕ ИЗМЕРЕНО: запись не несёт книгу "
        "и/или цель"),
    WEIGHED_REASON_GATES_UNMEASURED: (
        "Взвешивалась ли альтернатива — НЕ ИЗМЕРЕНО: запись не несёт вердикт "
        "критериев"),
}


def _weighed(rec: dict) -> dict:
    """Взвесил ли советник АЛЬТЕРНАТИВУ — три исхода, не два (ADR-765, инв. #17).

    ``True`` — ноги были, советник сравнивал книгу с другой книгой.
    ``False`` — сравнивать было нечего, и причина НАЗВАНА.
    ``None`` — взвешивал ли, НЕ ИЗМЕРЕНО (запись без ``gates``: схема
    ``shadow-hist-v1`` их не несёт вовсе).

    Зачем отдельное поле, если ``gates["has_legs"]`` уже в записи: замер 16.10
    (заказ G764 п. 2) показал, что на лентах Balanced/Aggressive 706 записей из
    725 сравнивают книгу С САМОЙ СОБОЙ побайтно — цель приходит от ``hy_cycle``/
    ``lp_cycle`` как УЖЕ РЕШЁННАЯ книга дня (ADR-531), а на повторном прогоне
    дня решения нет и целью становится держимое. Выдача при этом печатала
    ``verdict: HOLD``, ``optimal_apy_pp == current_apy_pp``, ``yield_gap_pp: 0.0``
    при ``numbers_evidenced: true`` — то есть «взвешивать было нечего» читалось
    как «взвесили, разрыв нулевой». Это ровно те два исхода, которые инвариант
    #17 требует различать.

    Числа при этом НЕ гасятся: ``gain_pp`` у такой записи равен нулю
    по-настоящему, и подстановка ``None`` соврала бы в обратную сторону (тот же
    довод уже записан в :func:`_owner_numbers`). Отличимость даёт отдельное
    значение, а не стёртое.
    """
    gates = rec.get("gates")
    if not isinstance(gates, dict) or not gates or "has_legs" not in gates:
        return {"weighed": None, "not_weighed_reason": WEIGHED_REASON_GATES_UNMEASURED}
    if gates.get("has_legs"):
        return {"weighed": True, "not_weighed_reason": None}
    cur, tgt = rec.get("current_positions"), rec.get("target_positions")
    if not isinstance(cur, dict) or not isinstance(tgt, dict):
        return {"weighed": False,
                "not_weighed_reason": WEIGHED_REASON_POSITIONS_UNMEASURED}
    return {"weighed": False,
            "not_weighed_reason": (WEIGHED_REASON_SELF if cur == tgt
                                   else WEIGHED_REASON_DRIFT)}


def brief_from_history(records: List[dict]) -> dict:
    """Pure — no I/O. ``records`` must already be date-sorted (as returned by
    :func:`load_history`). Empty history → explicit fail-closed state."""
    if not records:
        return {"available": False, "reason": _NO_RECORD_REASON}
    latest = records[-1]
    why = _why_text(latest)
    weighed = _weighed(latest)
    reason_text = _WEIGHED_REASON_TEXT.get(str(weighed["not_weighed_reason"] or ""))
    return {
        "available": True,
        **_owner_numbers(latest),
        "decision_id": latest.get("decision_id"),
        "cycle_date": latest.get("cycle_date"),
        "policy_version": latest.get("policy_version"),
        "mode": latest.get("mode"),
        "verdict": latest.get("verdict"),
        **weighed,
        "where": _where_text(latest),
        "how_much": _how_much_text(latest),
        "why": (why["text"] if reason_text is None
                else f"{why['text']} {reason_text}."),
        "gates_evidenced": why["gates_evidenced"],
        "why_now": _why_now_text(records),
        "unchanged_days": _unchanged_days(records),
    }


#: (output key, book_id passed to write_shadow_rationale/load_history,
#: display label for the no-record fallback). ``book_id=None`` for
#: Conservative resolves to the default/original filename inside
#: ``load_history`` — same as before book scoping existed.
#: ``label=None`` for Conservative means "never use the fixed
#: no_record_brief shape" (see ``_book_brief``). Order matches the
#: returned dict's key order.
_BOOKS = (
    ("conservative", None, None),
    ("balanced", "balanced", "Balanced"),
    ("aggressive", "aggressive", "Aggressive"),
)


def _book_brief(data_dir: Path, book_id: Optional[str], label: Optional[str]) -> dict:
    """One book's brief: its own ledger, briefed from its own latest record.

    ``label`` is ``None`` for Conservative — it never used the fixed
    ``no_record_brief`` shape (its empty-history case predates book scoping
    and existing readers depend on that exact shape,
    ``brief_from_history([])`` — no ``"label"`` key). Balanced/Aggressive fall
    back to :func:`no_record_brief` ONLY when their ledger is genuinely empty
    (file missing or has zero parsed lines) — not unconditionally, now that
    both cycles actually call the writer.
    """
    records, _ = load_history(data_dir, book_id=book_id)
    if not records and label is not None:
        return no_record_brief(label)
    return brief_from_history(records)


def build_books_brief(data_dir: Path) -> dict:
    """The one public entrypoint: {conservative, balanced, aggressive} → brief dict.

    Never raises — a brief-generation bug must not break the caller (matches
    ``spa_core.alerts.daily_report``'s fail-open-for-reporting contract). Each
    book is briefed independently and a failure/empty-ledger in one book must
    not blank out the other two, so each is wrapped in its own try/except
    rather than one try around all three.
    """
    out: dict = {}
    for key, book_id, label in _BOOKS:
        try:
            out[key] = _book_brief(data_dir, book_id, label)
        except Exception as exc:  # noqa: BLE001 — reporting layer never breaks the caller
            log.warning("cio_brief: %s brief failed (%s) — degraded response", key, exc)
            out[key] = (no_record_brief(label) if label is not None
                       else {"available": False, "reason": "brief_generation_failed"})
    return out
