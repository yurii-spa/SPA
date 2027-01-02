"""Явная отмена запроса владельцу, чей кандидат исчез (A7).

Замер: карточка ``owner-decision-sait-site-numbers-json-avtonomnaya-pravk-2``
с 03.11.2026 просила одобрить кандидата витрины, которого нет ни в хранилище
публикации, ни на origin. Одобрение, данное по ней сегодня, относилось бы к
числам, которых нет.

Правила (спецификация A7):

* **Отмена — отдельное явное действие.** Не побочный эффект сборки нового
  кандидата и не срабатывание по сроку.
* **Без доказательства отмены нет.** Пустое ``evidence`` — отказ.
* **История сохраняется.** Файл не удаляется, тело не переписывается: в шапку
  дописываются поля отмены, в конец тела — раздел «Отмена».
* **Отмена не есть отказ владельца.** Причину ``owner_withdrew`` вправе назвать
  только владелец; система говорит «кандидат исчез» или «кандидат заменён».
* **Согласие не переносится.** Отменённая карточка не одобряет ничего при любом
  её статусе — это проверяет ``verify_publication.check_approval``.
* **Отмена ничего не публикует, не снимает с публикации и никому не пишет.**

**Статус карточки отмена НЕ меняет.** Спецификация предлагала ``needs-owner → done``,
но защита жизненного цикла (инвариант #14, ADR-551, ``queue.check_lifecycle``) закрывает
вопрос владельца только по его записанному ответу — и это правильно: отмена системой
не есть ответ владельца. Поэтому отменённый запрос остаётся в ``needs-owner`` с
пометкой в шапке, пока владелец не ответит сам либо пока отдельным решением (ADR) не
будет названа ретракция для этого случая. Всё, что отмена обязана обеспечить, держится
на пометке, а не на статусе: карточка ничего не одобряет, дедуп не считает её открытой.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Optional

__all__ = [
    "REASON_CANDIDATE_GONE",
    "REASON_CANDIDATE_REPLACED",
    "REASON_OWNER_WITHDREW",
    "CANCEL_REASONS",
    "OWNER_ACTOR",
    "CANCELLED_STATE",
    "CancelRefused",
    "is_cancelled",
    "cancel_request",
]

REASON_CANDIDATE_GONE = "candidate_gone"
REASON_CANDIDATE_REPLACED = "candidate_replaced"
REASON_OWNER_WITHDREW = "owner_withdrew"
#: Закрытый список. «Истёк срок» сам по себе причиной не является.
CANCEL_REASONS = (REASON_CANDIDATE_GONE, REASON_CANDIDATE_REPLACED, REASON_OWNER_WITHDREW)

OWNER_ACTOR = "owner"
CANCELLED_STATE = "cancelled"

_REASON_WORDS = {
    REASON_CANDIDATE_GONE: "отменено системой: кандидата с этим отпечатком нет в хранилище публикации",
    REASON_CANDIDATE_REPLACED: "отменено системой: собран другой кандидат",
    REASON_OWNER_WITHDREW: "запрос отозван владельцем",
}

_FINGERPRINT_RE = re.compile(r"sha256:[0-9a-f]{64}")
_SECTION_TITLE = "## Отмена"


class CancelRefused(ValueError):
    """Отмена отклонена: названа причина, файл не тронут."""


def _frontmatter(text: str) -> dict:
    from spa_core.owner_queue.queue import _parse_frontmatter, _split_frontmatter
    fm_lines, _ = _split_frontmatter(text)
    return _parse_frontmatter(fm_lines) if fm_lines else {}


def is_cancelled(text: str) -> bool:
    """Запрос отменён? Читается ТОЛЬКО шапка: строка в теле ничего не отменяет."""
    try:
        state = _frontmatter(text).get("request_state")
    except Exception:  # noqa: BLE001 — нечитаемая шапка не объявляет отмену
        return False
    return str(state).strip().strip('"').strip("'") == CANCELLED_STATE


def _one_line(value: str) -> str:
    return " ".join(str(value).split())


def _quoted(value: str) -> str:
    return '"' + _one_line(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _frontmatter_end(lines: list) -> Optional[int]:
    seen = 0
    for i, ln in enumerate(lines):
        if ln.strip() == "---":
            seen += 1
            if seen == 2:
                return i
    return None


def _fingerprint_of(text: str) -> str:
    """Отпечаток отменяемого кандидата из строки одобрения карточки, если она есть."""
    for line in text.splitlines():
        if line.strip().startswith("publication-approves:"):
            m = _FINGERPRINT_RE.search(line)
            if m:
                return m.group(0)
    return "не назван в карточке"


def cancel_request(card_path, *, reason: str, evidence: str, cancelled_by: str,
                   now: datetime) -> bool:
    """Отменить запрос карточки. ``True`` — отменён сейчас, ``False`` — уже был отменён.

    Отказ (``CancelRefused``) не меняет файл. Время — вход (``now``).
    """
    if reason not in CANCEL_REASONS:
        raise CancelRefused(
            f"причина {reason!r} не из закрытого списка {CANCEL_REASONS}; "
            "истёкший срок сам по себе причиной не является")
    if not evidence or not str(evidence).strip():
        raise CancelRefused("отмена без доказательства отклонена: назовите, что измерено")
    actor = _one_line(cancelled_by or "")
    if not actor:
        raise CancelRefused("не названо, кто отменяет")
    if reason == REASON_OWNER_WITHDREW and actor != OWNER_ACTOR:
        raise CancelRefused(
            "причину owner_withdrew вправе назвать только владелец: "
            "система слов владельца не произносит")
    if actor == OWNER_ACTOR and reason != REASON_OWNER_WITHDREW:
        raise CancelRefused(
            "владелец отменяет словом owner_withdrew; причины candidate_* — измерения системы")

    p = Path(card_path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise CancelRefused(f"карточка не прочитана: {p} ({type(exc).__name__})") from exc
    fm = _frontmatter(text)
    if not fm:
        raise CancelRefused(f"{p.name}: нет шапки — отменять нечего")
    tracker = fm.get("trackerStatus")
    tracker_type = tracker.get("type") if isinstance(tracker, dict) else fm.get("type")
    if str(tracker_type).strip() != "owner-decision":
        raise CancelRefused(f"{p.name}: отменяется только запрос владельцу (owner-decision)")

    from spa_core.utils.atomic import atomic_save_text

    status = str(fm.get("status") or "").strip()
    if is_cancelled(text):
        return False  # повторная отмена ничего не меняет
    if status != "needs-owner":
        raise CancelRefused(
            f"{p.name}: статус {status or 'не назван'!r} — отменяется только открытый "
            "запрос (needs-owner); ответ владельца отменой не переписывается")

    fingerprint = _fingerprint_of(text)
    stamp = now.isoformat()
    lines = text.splitlines(keepends=True)
    end = _frontmatter_end(lines)
    if end is None:
        raise CancelRefused(f"{p.name}: границы шапки не найдены")
    fields = [
        f"request_state: {CANCELLED_STATE}\n",
        f"cancelled_at: {_quoted(stamp)}\n",
        f"cancelled_by: {_quoted(actor)}\n",
        f"cancel_reason: {reason}\n",
        f"cancelled_fingerprint: {_quoted(fingerprint)}\n",
    ]
    body_tail = "".join(lines[end:])
    if not body_tail.endswith("\n"):
        body_tail += "\n"
    section = (
        f"\n{_SECTION_TITLE}\n"
        f"- Кто: {actor}\n"
        f"- Когда: {stamp}\n"
        f"- Причина: {reason} — {_REASON_WORDS[reason]}\n"
        f"- Отпечаток отменённого кандидата: {fingerprint}\n"
        f"- Доказательство: {_one_line(evidence)}\n"
        "- Эта карточка больше ничего не одобряет. Новый кандидат — новая карточка "
        "со своим вопросом.\n"
    )
    atomic_save_text("".join(lines[:end]) + "".join(fields) + body_tail + section, str(p))
    return True
