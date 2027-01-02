#!/usr/bin/env python3
"""Группировка тревоги по Problem: повтор молчит; эскалация, повторное открытие и ВОЗВРАТ
ушедшей проверки слышны; снижение тяжести и частичное выздоровление — не тревога."""
from __future__ import annotations

from spa_core.telegram import problem_grouping as pg


def _p(pid, *, status="OPEN", source="system_health", first="2026-12-01T00:00:00+00:00",
       reopened=None, severity="CRITICAL", occurrences=7, card="/prod/tracker/card-x.md"):
    return {"problem_id": pid, "status": status, "source": source, "first_seen": first,
            "reopened_at": reopened, "severity": severity, "occurrences": occurrences,
            "card_path": card}


def test_no_criticals_gives_no_key():
    assert pg.plan([], [_p("a")], None) == (None, pg.ACTION_KEEP)


def test_missing_or_foreign_previous_key_pushes_once():
    key, action = pg.plan(["d6.killswitch"], [_p("a")], None)
    assert action == pg.ACTION_PUSH and key.startswith("ids=d6.killswitch;problems=")
    assert pg.plan(["d6.killswitch"], [_p("a")], "старый отпечаток") == (key, pg.ACTION_PUSH)
    assert pg.plan(["d6.killswitch"], [_p("a")], key) == (key, pg.ACTION_KEEP)


def test_counter_drift_is_silent():
    key, _ = pg.plan(["c1", "c2"], [_p("a", occurrences=7)], None)
    assert pg.plan(["c2", "c1"], [_p("a", occurrences=900)], key) == (key, pg.ACTION_KEEP)


def test_new_check_new_problem_reopen_and_rising_severity_push():
    key, _ = pg.plan(["c1"], [_p("a", severity="WARNING")], None)
    assert pg.plan(["c1", "c2"], [_p("a", severity="WARNING")], key)[1] == pg.ACTION_PUSH
    assert pg.plan(["c1"], [_p("a", severity="WARNING"), _p("b")], key)[1] == pg.ACTION_PUSH
    reopened = [_p("a", severity="WARNING", reopened="2026-12-22T05:34:00+00:00")]
    assert pg.plan(["c1"], reopened, key)[1] == pg.ACTION_PUSH
    assert pg.plan(["c1"], [_p("a", severity="CRITICAL")], key)[1] == pg.ACTION_PUSH


def test_falling_severity_is_not_an_escalation():
    key, _ = pg.plan(["c1"], [_p("a", severity="CRITICAL")], None)
    assert pg.plan(["c1"], [_p("a", severity="WARNING")], key, ["c1"])[1] != pg.ACTION_PUSH
    assert pg.changes(["c1"], [_p("a", severity="WARNING")], key) == ([], [])


def test_one_run_dip_keeps_the_key_so_the_return_is_silent():
    key, _ = pg.plan(["c1", "c2"], [_p("a")], None)
    # прошлый прогон ещё видел c2 — сужение не устоялось
    assert pg.plan(["c1"], [_p("a")], key, ["c1", "c2"]) == (key, pg.ACTION_KEEP)
    assert pg.plan(["c1", "c2"], [_p("a")], key, ["c1"]) == (key, pg.ACTION_KEEP)
    # прошлый прогон не известен — тоже не забываем
    assert pg.plan(["c1"], [_p("a")], key, None) == (key, pg.ACTION_KEEP)


def test_settled_shrink_is_remembered_silently_and_a_later_return_pushes():
    key, _ = pg.plan(["c1", "c2"], [_p("a")], None)
    small, action = pg.plan(["c1"], [_p("a")], key, ["c1"])
    assert action == pg.ACTION_REKEY and small != key and "c2" not in small
    assert pg.plan(["c1"], [_p("a")], small, ["c1"]) == (small, pg.ACTION_KEEP)
    back, action = pg.plan(["c1", "c2"], [_p("a")], small, ["c1"])
    assert action == pg.ACTION_PUSH and "c2" in back
    assert pg.changes(["c1", "c2"], [_p("a")], small)[0] == ["c2"]


def test_changes_names_what_was_added_and_what_left():
    key, _ = pg.plan(["c1", "c2"], [_p("a"), _p("b")], None)
    added, gone = pg.changes(["c1", "c3"], [_p("a"), _p("n")], key)
    assert added == ["c3", "Problem n"] and gone == ["c2", "Problem b"]
    assert pg.changes(["c1"], [], None) == ([], [])


def test_separator_characters_cannot_break_the_key():
    key, _ = pg.plan(["x,y;z@w"], [_p("p,q@r;s")], None)
    ids, eps = pg.parse_key(key)
    assert ids == {"x_y_z_w"} and len(eps) == 1
    assert pg.parse_key("ids=a;problems=без-ранга") is None


def test_open_problems_filters_status_and_source_and_is_stably_ordered():
    records = {
        "k1": _p("late", first="2026-12-20T00:00:00+00:00"),
        "k2": _p("early", first="2026-10-06T00:00:00+00:00"),
        "k3": _p("closed", status="CLOSED"),
        "k4": _p("other", source="agent_health"),
        "k5": "мусор",
    }
    assert [p["problem_id"] for p in pg.open_problems(records, ("system_health",))] == ["early", "late"]
    assert pg.open_problems(None, ("system_health",)) == []


def test_group_block_names_one_line_per_problem_and_counts_the_rest():
    assert pg.group_block([]) == ""
    many = [_p(f"p{i}", first=f"2026-12-{i + 10:02d}T00:00:00+00:00") for i in range(7)]
    block = pg.group_block(many)
    assert block.count("• ") == pg.MAX_NAMED and "…и ещё 2" in block
    one = pg.group_block([_p("a", reopened="2026-12-22T05:34:00+00:00", occurrences=None, card=None)])
    assert "повторно с 2026-12-22" in one and "счёт не записан" in one and "карточки нет" in one
    assert "card-x.md" in pg.group_block([_p("a")]) and "/prod/" not in pg.group_block([_p("a")])
