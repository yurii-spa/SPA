#!/usr/bin/env python3
"""RCA прошлого эпизода не закрывает Problem, открытую повторно."""
from __future__ import annotations

from spa_core.monitoring import problem_store as ps

OLD, REOPEN, NEW = ("2026-10-21T00:00:00+00:00", "2026-12-22T05:34:00+00:00",
                    "2026-12-27T15:00:00+00:00")


def _p(*, rca_at=None, reopened=None):
    p = {"problem_id": "a.x", "status": ps.STATUS_OPEN, "reopened_at": reopened}
    if rca_at is not None:
        p["rca"] = {"cause": "c", "recorded_at": rca_at}
    return p


def test_no_rca_never_covers():
    assert ps._rca_covers_episode(_p()) is False
    assert ps._rca_covers_episode(_p(reopened=REOPEN)) is False


def test_never_reopened_problem_keeps_the_old_rule():
    assert ps._rca_covers_episode(_p(rca_at=OLD)) is True


def test_rca_older_than_the_reopening_does_not_cover_it():
    assert ps._rca_covers_episode(_p(rca_at=OLD, reopened=REOPEN)) is False


def test_rca_recorded_after_the_reopening_covers_it():
    assert ps._rca_covers_episode(_p(rca_at=NEW, reopened=REOPEN)) is True


def test_unreadable_rca_moment_is_fail_closed():
    assert ps._rca_covers_episode(_p(rca_at="вчера", reopened=REOPEN)) is False
    p = _p(reopened=REOPEN)
    p["rca"] = "строка вместо записи"
    assert ps._rca_covers_episode(p) is False
