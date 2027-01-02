"""Главная последовательность из 16 шагов закреплена целиком, с настоящим путём отправки.

Источник: SPA-TG-TESTS-READ-22 (TGTESTS.md). Прежний тест закреплял исход с группировкой
только на шагах, где сообщение обязано уйти: на 9 шагах из 16 он не закреплён, заявление
«плюс два новых» тестом не утверждалось; все вызовы ворот шли с send=False; проверка
потолка проходила и при пустом списке счётчиков. Здесь закрыты все четыре места.

Вторая версия (SPA-FIX31-RECONCILE, по сверке SPA-FIX31-VERIFY-24): повтор недоставленной
тревоги проверяется отдельно от штатных сообщений. Каждая попытка отправки записывается с
шагом, исходом и текстом; у каждого набора проблем свой текст. Повтором считается только
попытка на шаге, где без сбоя сообщения нет, с тем же текстом, что у несостоявшейся.
Транспорт подменён: ничего не отправляется.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from spa_core.telegram import push_policy as pp
from spa_core.tests import test_problem_episode_and_alert_safety as base

PLAIN = [0, 6, 8, 10, 11]
GROUPED = [0, 2, 6, 8, 9, 10, 11]     # шаги 5 и 15: проверка возвращается в том же эпизоде — без сообщения
EXTRA = [2, 9]                        # «плюс два новых» — теперь утверждение теста


def _run(tmp_path, monkeypatch, *, grouped: bool, fail_at=()):
    """Прогон SEQ через настоящие ворота с подменённым транспортом (send=True)."""
    sent_texts: list[str] = []
    step_now = {"n": -1}

    def fake_send(text: str) -> bool:
        ok = step_now["n"] not in fail_at
        if ok:
            sent_texts.append(text)
        return ok

    monkeypatch.setattr(pp, "_send", fake_send)
    real = pp.push_critical
    monkeypatch.setattr(pp, "push_critical", lambda *a, **k: real(*a, **{**k, "send": True}))
    mon, prev, out, calls = base._Monitor(tmp_path, monkeypatch), set(), [], []
    for n, ids in enumerate(base.SEQ):
        step_now["n"] = n
        out.append(mon.step(ids, prev, n, grouped=grouped, calls=calls))
        prev = ids
    return [n for n, s in enumerate(out) if s], sent_texts, calls


def _body(ids) -> str:
    return "PAGE " + "+".join(sorted(ids))


def _drive(tmp_path, monkeypatch, seq, *, fail_at=(), t0=base.T0, with_now=True):
    """Тот же путь, но с журналом попыток: (шаг, доставлено, текст без строки времени).

    У каждого набора проблем свой текст, поэтому видно, ЧТО именно ушло на шаге.
    Возвращает (исходы по шагам, попытки, счётчик потолка).
    """
    attempts: list[tuple[int, bool, str]] = []
    cur = {"n": -1}

    def fake_send(text: str) -> bool:
        ok = cur["n"] not in fail_at
        attempts.append((cur["n"], ok, text.rsplit("\n\n<i>", 1)[0]))
        return ok

    monkeypatch.setattr(pp, "_send", fake_send)
    mon, prev, out = base._Monitor(tmp_path, monkeypatch), set(), []
    for n, ids in enumerate(seq):
        cur["n"] = n
        kw: dict = {"now": t0 + timedelta(minutes=30 * n)} if with_now else {}
        if not ids:
            out.append(pp.push_critical("system_critical", "OK", "t", "", resolved=True,
                                        data_dir=tmp_path, send=True, **kw))
        else:
            _page, key, _silent = mon.m._grouped_page(mon.report(ids), mon.report(prev))
            if key is not None:
                kw["dedup_key"] = key
            out.append(pp.push_critical("system_critical", "CRITICAL", "t", _body(ids),
                                        data_dir=tmp_path, send=True, **kw))
        prev = ids
    return out, attempts, pp._load_state(pp._tg_dir(tmp_path))["ceiling"]


def _delivered(attempts) -> list[int]:
    return [n for n, ok, _ in attempts if ok]


def test_plain_sequence_is_pinned_on_the_real_send_path(tmp_path, monkeypatch):
    steps, texts, _ = _run(tmp_path, monkeypatch, grouped=False)
    assert steps == PLAIN and len(texts) == len(PLAIN)


def test_grouped_sequence_is_pinned_on_all_sixteen_steps(tmp_path, monkeypatch):
    steps, texts, calls = _run(tmp_path, monkeypatch, grouped=True)
    assert steps == GROUPED, steps
    assert len(texts) == len(GROUPED)                       # ни одной отправки сверх закреплённых
    assert sorted(set(steps) - set(PLAIN)) == EXTRA         # дополнительных сообщений ровно столько
    assert not set(PLAIN) - set(steps)                      # ни одно прежнее не потеряно
    assert all(silent is False for _, silent in calls)


def test_ceiling_is_spent_exactly_once_on_a_shrunk_set(tmp_path, monkeypatch):
    mon, calls, prev = base._Monitor(tmp_path, monkeypatch), [], set()
    for n, ids in enumerate([{"a", "b"}, {"a"}, {"a"}, {"a"}]):
        mon.step(ids, prev, n, grouped=True, calls=calls)
        prev = ids
    ceil = pp._load_state(pp._tg_dir(tmp_path))["ceiling"]
    assert ceil["pushed"] == 1                              # строго: не «пусто или один»


def test_journal_of_attempts_matches_the_pinned_sequence(tmp_path, monkeypatch):
    out, attempts, ceil = _drive(tmp_path, monkeypatch, base.SEQ)
    assert _delivered(attempts) == GROUPED == [n for n, s in enumerate(out) if s]
    assert len(attempts) == len(GROUPED)                    # ни одной лишней попытки
    assert [t.split("\n\n")[-1] for _, _, t in attempts if "PAGE" in t] == \
        [_body(base.SEQ[n]) for n in (0, 2, 8, 9, 11)]      # каждая тревога — со своим набором
    assert ceil["pushed"] == 5                              # восстановления потолок не тратят


def test_undelivered_alarm_is_retried_on_a_step_that_is_otherwise_silent(tmp_path, monkeypatch):
    seq = [{"a"}, {"a"}, {"a"}, {"a"}]
    out, attempts, _ = _drive(tmp_path / "ok", monkeypatch, seq)
    assert [n for n, _, _ in attempts] == [0] and out == [True, False, False, False]   # без сбоя шаг 1 молчит
    out, attempts, ceil = _drive(tmp_path / "fail", monkeypatch, seq, fail_at={0})
    assert [(n, ok) for n, ok, _ in attempts] == [(0, False), (1, True)]               # именно повтор
    assert attempts[1][2] == attempts[0][2] and _body({"a"}) in attempts[1][2]         # та же тревога
    assert out == [False, True, False, False]              # после доставки — снова тишина
    assert ceil["pushed"] == 1                             # несостоявшаяся попытка потолок не тратит


def test_retry_continues_until_delivered_and_then_stops(tmp_path, monkeypatch):
    out, attempts, ceil = _drive(tmp_path, monkeypatch, [{"a"}] * 7, fail_at={0, 1, 2})
    assert [(n, ok) for n, ok, _ in attempts] == [(0, False), (1, False), (2, False), (3, True)]
    assert len({t for _, _, t in attempts}) == 1           # все четыре попытки — одна и та же тревога
    assert out == [False, False, False, True, False, False, False]
    assert ceil["pushed"] == 1


@pytest.mark.parametrize("failed, retried, body", [
    (0, 1, {"a"}),                    # следующий шаг — тот же набор
    (2, 3, {"a"}),                    # набор успел сузиться: уходит нынешнее состояние
    (11, 12, {"b"}),
])
def test_failure_inside_the_sixteen_steps_moves_one_delivery_to_the_next_step(
        tmp_path, monkeypatch, failed, retried, body):
    assert retried not in GROUPED                           # без сбоя на этом шаге сообщения нет
    out, attempts, _ = _drive(tmp_path, monkeypatch, base.SEQ, fail_at={failed})
    expect = sorted((set(GROUPED) - {failed}) | {retried})
    assert _delivered(attempts) == expect == [n for n, s in enumerate(out) if s]
    assert [n for n, ok, _ in attempts if not ok] == [failed]
    assert [t for n, _, t in attempts if n == retried][0].endswith(_body(body))
    assert len(attempts) == len(GROUPED) + 1                # одна лишняя попытка — повтор


def test_alarm_that_failed_and_was_replaced_by_another_incident_is_not_sent_late(tmp_path, monkeypatch):
    # шаг 8 ({a}) не доставлен; на шаге 9 уже другая проблема ({c}): уходит она, старая не досылается
    _, attempts, _ = _drive(tmp_path, monkeypatch, base.SEQ, fail_at={8})
    assert _delivered(attempts) == [n for n in GROUPED if n != 8]
    assert [t for n, _, t in attempts if n == 9][0].endswith(_body({"c"}))
    assert sum(1 for _, ok, t in attempts if ok and t.endswith(_body({"a"}))) == 1      # только шаг 0


def test_retry_across_the_utc_day_boundary(tmp_path, monkeypatch):
    t0 = datetime(2026, 12, 30, 23, 45, tzinfo=timezone.utc)       # шаг 1 — уже 31.12 00:15
    out, attempts, ceil = _drive(tmp_path, monkeypatch, [{"a"}] * 4, fail_at={0}, t0=t0)
    assert [(n, ok) for n, ok, _ in attempts] == [(0, False), (1, True)]
    assert out == [False, True, False, False]
    assert ceil["date"] == "2026-12-31" and ceil["pushed"] == 1    # счёт идёт за новые сутки, один раз


def test_retry_when_the_caller_passes_no_timestamp(tmp_path, monkeypatch):
    out, attempts, ceil = _drive(tmp_path, monkeypatch, [{"a"}] * 4, fail_at={0}, with_now=False)
    assert [(n, ok) for n, ok, _ in attempts] == [(0, False), (1, True)]
    assert attempts[0][2] == attempts[1][2] and out == [False, True, False, False]
    assert ceil["pushed"] == 1
