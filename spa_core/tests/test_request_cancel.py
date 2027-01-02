"""A7: явная отмена запроса владельцу, чей кандидат исчез. У каждого правила — обратная сторона."""
# FROZEN-DATE-OK: даты — вход (now=, published_at=), часы не читаются.
from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from spa_core.owner_queue import request_cancel as rc
from spa_core.owner_queue.queue import _parse_frontmatter, _split_frontmatter

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2027, 1, 2, 6, 0, 0, tzinfo=timezone.utc)
SHA = "79" + "ab" * 31
DOC = {"published_at": "2026-11-03"}


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop(name, None)
    return mod


vp = _load("_vp_a7", "scripts/verify_publication.py")
ssp = _load("_ssp_a7", "scripts/safe_site_push.py")

BODY = (
    "\n## Что случилось и почему это важно\nКандидат витрины ждёт решения.\n\n"
    "## Что от тебя нужно\n1. **Одобрить**\n2. **Отклонить**\n\n"
    f"{vp.approval_line(DOC, SHA)}\n\n"
    "<!-- owner-gate-fingerprint: abc123 -->\n"
)


def _card(tmp_path: Path, status: str = "needs-owner", kind: str = "owner-decision",
          name: str = "owner-decision-vitrina.md") -> Path:
    p = tmp_path / name
    p.write_text(
        "---\ntrackerStatus:\n  type: " + kind + "\ntitle: \"Витрина\"\nstatus: " + status
        + "\nsource: orchestrator\ncreated: 2026-11-03\n---\n" + BODY, encoding="utf-8")
    return p


def _fm(p: Path) -> dict:
    fm_lines, _ = _split_frontmatter(p.read_text(encoding="utf-8"))
    return _parse_frontmatter(fm_lines)


def _cancel(p: Path, **kw):
    args = dict(reason=rc.REASON_CANDIDATE_GONE, evidence="отпечатка нет в хранилище публикации",
                cancelled_by="orchestrator", now=NOW)
    args.update(kw)
    return rc.cancel_request(p, **args)


# ── критерий 1: карточка цела, история сохранена ────────────────────────────

def test_cancel_keeps_body_and_adds_section(tmp_path):
    p = _card(tmp_path)
    before = p.read_text(encoding="utf-8")
    assert _cancel(p) is True
    after = p.read_text(encoding="utf-8")
    assert BODY in after
    assert "## Отмена" in after
    assert "отпечатка нет в хранилище публикации" in after
    assert f"sha256:{SHA}" in after.split("## Отмена")[1]
    fm = _fm(p)
    assert fm["request_state"] == "cancelled"
    assert fm["cancel_reason"] == rc.REASON_CANDIDATE_GONE
    assert fm["status"] == "needs-owner"      # статус отмена не трогает (инв. #14)
    assert fm["title"] == _parse_frontmatter(_split_frontmatter(before)[0])["title"]
    assert rc.is_cancelled(after) and not rc.is_cancelled(before)


def test_cancel_never_uses_owner_words(tmp_path):
    p = _card(tmp_path)
    _cancel(p)
    assert _fm(p)["status"] not in ("owner-done", "owner-accepted")
    assert "владелец отказал" not in p.read_text(encoding="utf-8")


def test_body_line_does_not_cancel(tmp_path):
    p = _card(tmp_path)
    p.write_text(p.read_text(encoding="utf-8") + "\nrequest_state: cancelled\n", encoding="utf-8")
    assert not rc.is_cancelled(p.read_text(encoding="utf-8"))


# ── критерий 2: отменённая карточка не одобряет ничего и никогда ────────────

def test_owner_closed_card_approves_and_cancelled_one_does_not(tmp_path):
    good = _card(tmp_path, status="owner-done", name="good.md")
    assert vp.check_approval(DOC, None, str(good), None, SHA) == []

    p = _card(tmp_path)
    _cancel(p)
    findings = vp.check_approval(DOC, None, str(p), None, SHA)
    assert len(findings) == 1 and vp.CANCELLED_MARKER in findings[0]


def test_cancelled_card_refused_even_after_manual_owner_accepted(tmp_path):
    p = _card(tmp_path)
    _cancel(p)
    text = p.read_text(encoding="utf-8").replace("status: needs-owner", "status: owner-accepted", 1)
    p.write_text(text, encoding="utf-8")
    assert vp.card_status(text) == "owner-accepted"
    findings = vp.check_approval(DOC, None, str(p), None, SHA)
    assert findings and vp.CANCELLED_MARKER in findings[0]
    assert vp.find_approval(DOC, SHA, tracker_dir=tmp_path) is None


def test_cancelled_refusal_is_a_separate_code_from_missing_approval(tmp_path):
    p = _card(tmp_path)
    _cancel(p)
    finding = vp.check_approval(DOC, None, str(p), None, SHA)[0]
    assert not any(m in finding for m in vp.APPROVAL_ONLY_MARKERS)
    open_card = _card(tmp_path, name="open.md")
    not_closed = vp.check_approval(DOC, None, str(open_card), None, SHA)[0]
    assert any(m in not_closed for m in vp.APPROVAL_ONLY_MARKERS)
    assert not vp.approval_only({"outcome": vp.FAIL, "findings": [finding]})


def test_find_approval_still_finds_an_uncancelled_owner_card(tmp_path):
    good = _card(tmp_path, status="owner-done", name="good.md")
    assert vp.find_approval(DOC, SHA, tracker_dir=tmp_path) == str(good)


# ── критерий 3: дедуп не считает отменённую карточку открытой ───────────────

class _Card:
    def __init__(self, path: Path):
        self.path = path
        self.body = path.read_text(encoding="utf-8")


def test_dedup_sees_open_card_and_skips_cancelled_one(tmp_path, monkeypatch):
    import spa_core.owner_queue.queue as q
    p = _card(tmp_path)
    monkeypatch.setattr(q, "list_cards", lambda **_k: [_Card(p)])
    assert ssp._open_card_with_fingerprint("abc123") == p
    assert ssp._open_card_with_fingerprint("другой") is None

    _cancel(p)                                # статус остаётся needs-owner
    assert ssp._open_card_with_fingerprint("abc123") is None


# ── критерий 4: повторная отмена ничего не меняет ───────────────────────────

def test_second_cancel_changes_nothing(tmp_path):
    p = _card(tmp_path)
    assert _cancel(p) is True
    first = p.read_bytes()
    assert _cancel(p, evidence="другое доказательство") is False
    assert p.read_bytes() == first
    assert p.read_text(encoding="utf-8").count("## Отмена") == 1


def test_cancel_does_not_close_the_owner_question(tmp_path):
    """Инвариант #14: вопрос владельца закрывает только его ответ. Отмена — не ответ."""
    from spa_core.owner_queue.queue import LifecycleRefused, set_status
    p = _card(tmp_path)
    _cancel(p)
    assert _fm(p)["status"] == "needs-owner"
    with pytest.raises(LifecycleRefused):
        set_status(p, "done", closed_by="orchestrator", evidence="кандидат исчез")


# ── критерий 5: отказы не трогают файл ──────────────────────────────────────

@pytest.mark.parametrize("kw", [
    {"evidence": ""},
    {"evidence": "   "},
    {"reason": "expired"},
    {"reason": "истёк срок"},
    {"cancelled_by": ""},
    {"reason": rc.REASON_OWNER_WITHDREW},                       # система слов владельца не произносит
    {"cancelled_by": rc.OWNER_ACTOR},                           # владелец не «измеряет» candidate_gone
])
def test_refusals_leave_the_card_untouched(tmp_path, kw):
    p = _card(tmp_path)
    before = p.read_bytes()
    with pytest.raises(rc.CancelRefused):
        _cancel(p, **kw)
    assert p.read_bytes() == before


def test_owner_may_withdraw_with_own_word(tmp_path):
    p = _card(tmp_path)
    assert _cancel(p, reason=rc.REASON_OWNER_WITHDREW, cancelled_by=rc.OWNER_ACTOR,
                   evidence="слово владельца 02.01.2027") is True
    assert "запрос отозван владельцем" in p.read_text(encoding="utf-8")


@pytest.mark.parametrize("status", ["owner-done", "owner-accepted", "done", "ingested"])
def test_answered_or_closed_card_is_not_cancelled(tmp_path, status):
    p = _card(tmp_path, status=status)
    before = p.read_bytes()
    with pytest.raises(rc.CancelRefused):
        _cancel(p)
    assert p.read_bytes() == before


def test_only_owner_decision_cards_are_cancelled(tmp_path):
    p = _card(tmp_path, kind="inbox", name="inbox-x.md")
    before = p.read_bytes()
    with pytest.raises(rc.CancelRefused):
        _cancel(p)
    assert p.read_bytes() == before


def test_missing_card_is_refused(tmp_path):
    with pytest.raises(rc.CancelRefused):
        _cancel(tmp_path / "нет.md")


# ── команда ─────────────────────────────────────────────────────────────────

def test_cli_without_evidence_is_refused_and_card_untouched(tmp_path, capsys):
    p = _card(tmp_path)
    before = p.read_bytes()
    assert ssp.main(["--cancel-request", str(p), "--reason", "candidate_gone"]) == 2
    assert p.read_bytes() == before
    assert "REFUSED" in capsys.readouterr().err


def test_cli_cancels_and_is_idempotent(tmp_path, capsys, monkeypatch):
    called = []
    monkeypatch.setattr(ssp, "_run_guard", lambda *a, **k: called.append("guard") or (0, {}))
    monkeypatch.setattr(ssp, "_verify_publication", lambda *a, **k: called.append("gate") or (0, {}))
    p = _card(tmp_path)
    argv = ["--cancel-request", str(p), "--reason", "candidate_gone", "--evidence", "нет в хранилище"]
    assert ssp.main(argv) == 0
    first = p.read_bytes()
    assert ssp.main(argv) == 0
    assert p.read_bytes() == first
    assert rc.is_cancelled(p.read_text(encoding="utf-8"))
    assert called == []          # критерий 6: отмена не зовёт ни гейт, ни ворота публикации
    assert "already cancelled" in capsys.readouterr().out
