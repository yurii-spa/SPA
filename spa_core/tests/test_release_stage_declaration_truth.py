"""Батарея оси C′ §40 — «ступень ОБЪЯВЛЕНА» ≠ «объявлена ТА ступень» (ADR-1224).

Ось C `release_stage_census` спрашивает «несёт ли хоть один `data/*.json` ступень
СЛОВАРЁМ владельца» и о ПРАВДЕ объявления не говорит ничего. Одного этого достаточно,
чтобы критерий §50 `release_stage_is_declared_and_matches_behaviour` стал зелёным от
ЛИТЕРАЛА `"stage": "Stage 0"` — при трёх взведённых книгах, чей вердикт РЕШАЕТ
перекладку с 11.09 (ADR-324/328). Это дословно класс ADR-1194 (запись 85 дней подписана
тенью) и ADR-1195 (портал угадывал режим подстрокой), вернувшийся через САМУ приёмку.

Сцены строятся в ``tmp_path``; живой ``data/`` не читается. Часы — ТОЛЬКО вход ``now=``.
Положительный контроль у каждой находки ДВУСТОРОННИЙ: на одном и том же стенде
объявление «Stage 0» даёт `contradicts`, а «Stage 3» — `agrees`, и вердикт пробы
меняется вместе с ним. Мера, зелёная на обеих сторонах, не меряет ничего.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import textwrap
from pathlib import Path

import pytest

from spa_core.analytics import release_stage_census as R
from spa_core.analytics.transaction_economics import UNMEASURED
from spa_core.monitoring import card_acceptance as CA

PROBE = "release_stage_is_declared_and_matches_behaviour"
NOW = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.timezone.utc)   # FROZEN-DATE-OK: injected-clock — якорь передаётся входом now= в R.run(); стенные часы прибор не спрашивает
ARMED_SHAPE = "3/4"


# ───────────────────────────── синтетические входы оси ────────────────────────

def _books(*shapes: str, blind: int = 0) -> dict:
    """Книги с НАЗВАННОЙ формой поведения; `blind` книг — `unmeasured`."""
    out: dict = {}
    for i, sh in enumerate(shapes):
        kind = next(k for k, v in R.BEHAVIOUR_STAGE.items() if v == sh)
        out[f"book{i}"] = {"behaviour": kind, "stage_shape": sh, "armed": sh == ARMED_SHAPE}
    for j in range(blind):
        out[f"blind{j}"] = {"behaviour": UNMEASURED, "stage_shape": None,
                            "reason": "журнала нет"}
    return out


def _declaration(*values, kind: str = "declared") -> dict:
    declaring = [{"file": f"a{i}.json", "key": "stage", "value": v, "owner_vocabulary": True}
                 for i, v in enumerate(values)]
    return {"kind": ("declared" if declaring else "not_declared") if kind == "declared" else kind,
            "declaring": declaring, "files": 7, "fields": len(declaring),
            "vocabularies": [str(v) for v in values], "reason": "каталога нет"}


def _proof(kind: str) -> dict:
    return {"kind": kind, "ready_to_arm": kind == "given",
            "reason": "артефакта нет" if kind == UNMEASURED else None}


def _truth(declaration: dict, books: dict, proof: dict) -> dict:
    return R.measure_declaration_truth(declaration, books, proof)


# ───────────────────────────── дверь номера ступени ───────────────────────────

@pytest.mark.parametrize("raw,n", [("Stage 0", 0), ("stage_1", 1), ("STAGE-2", 2),
                                   ("stage3", 3), ("Stage 4", 4),
                                   ("Diagnosis only", 0), ("shadow cio", 1),
                                   ("Policy-bounded autonomous rebalancing", 4)])
def test_stage_number_reads_every_form_of_the_owner_vocabulary(raw, n):
    assert R.stage_number(raw) == n


@pytest.mark.parametrize("raw", ["paper", "SHADOW", "Stage 5", "stage", "", "ADVISORY", "3"])
def test_stage_number_refuses_what_is_not_the_owner_vocabulary(raw):
    assert R.stage_number(raw) is None


def test_the_number_door_and_the_vocabulary_door_are_the_SAME_door():
    """Ось C зовёт объявлением то, что прошло `_is_owner_vocabulary`; ось C′ обязана
    назвать этому номер. Разойдись две двери — ось C объявляла бы ступень, которой
    ось C′ не может дать номер, и правда объявления тихо становилась бы `unmeasured`.
    """
    probe_values = [f"Stage {n}" for n in range(R.OWNER_STAGES_DECLARED)]
    probe_values += [f"stage_{n}" for n in range(R.OWNER_STAGES_DECLARED)]
    probe_values += [str(s["name"]) for s in R.OWNER_STAGES]
    probe_values += [str(s["name"]).upper() for s in R.OWNER_STAGES]
    for v in probe_values:
        assert R._is_owner_vocabulary(v) is True, v
        assert R.stage_number(v) is not None, v
    for v in ["paper", "SHADOW", "advisory", "Stage 9", "canary"]:
        assert R._is_owner_vocabulary(v) is False, v
        assert R.stage_number(v) is None, v


def test_every_behaviour_shape_the_instrument_can_emit_has_allowed_stages():
    shapes = {v for v in R.BEHAVIOUR_STAGE.values() if v is not None}
    assert shapes == set(R.SHAPE_STAGES) == set(R.SHAPE_ORDER)
    assert R.TOP_STAGE == R.OWNER_STAGES[-1]["n"] == 4


# ───────────────────────────── ступени, допускаемые поведением ────────────────

def test_the_system_stands_on_the_HIGHEST_rung_any_book_shows():
    """Одна книга перекладывается сама ⇒ система не на «ничего не меняем», даже если
    две другие молчат. Минимум или среднее были бы ложью в ОПАСНУЮ сторону."""
    got = R.stages_allowed_by_behaviour(_books("0", "1", ARMED_SHAPE), _proof("not_given"))
    assert got["shape"] == ARMED_SHAPE and got["allowed"] == [3] and got["lower_bound"] == 3


def test_the_proof_gate_removes_the_top_rung_and_says_why():
    got = R.stages_allowed_by_behaviour(_books(ARMED_SHAPE), _proof("not_given"))
    assert got["allowed"] == [3] and "не достигнута" in got["narrowed_by_proof"]
    given = R.stages_allowed_by_behaviour(_books(ARMED_SHAPE), _proof("given"))
    assert given["allowed"] == [3, 4] and given["narrowed_by_proof"] is None


def test_an_unmeasured_proof_leaves_both_rungs_and_is_not_exact():
    got = R.stages_allowed_by_behaviour(_books(ARMED_SHAPE), _proof(UNMEASURED))
    assert got["allowed"] == [3, 4] and got["exact"] is False
    assert "НЕ ИЗМЕРЕНО" in got["narrowed_by_proof"]


def test_a_blind_book_lowers_precision_but_not_the_ceiling():
    got = R.stages_allowed_by_behaviour(_books("1", blind=1), _proof("not_given"))
    assert got["lower_bound"] == 1 and got["ceiling"] == 3 and got["exact"] is False
    assert got["blind_books"] == ["blind0"]


def test_without_a_single_measured_book_there_is_no_behaviour_stage():
    got = R.stages_allowed_by_behaviour(_books(blind=3), _proof("not_given"))
    assert got["allowed"] is None and got["lower_bound"] is None
    assert "ни одна книга не измерена" in got["reason"]


# ───────────────────────────── сверка: находки ────────────────────────────────

def test_a_declaration_BELOW_the_behaviour_is_the_dangerous_lie_and_is_named():
    got = _truth(_declaration("Stage 0"), _books(ARMED_SHAPE, ARMED_SHAPE), _proof("not_given"))
    assert got["kind"] == "contradicts" and got["direction"] == "understates"
    assert "ОПАСНУЮ" in got["detail"] and "a0.json:stage" in got["detail"]


def test_the_SAME_stand_with_the_true_stage_agrees():
    got = _truth(_declaration("Stage 3"), _books(ARMED_SHAPE, ARMED_SHAPE), _proof("not_given"))
    assert got["kind"] == "agrees" and got["declared"] == 3
    assert got["behaviour"]["allowed"] == [3]


def test_a_declaration_ABOVE_the_ladder_is_also_a_lie():
    got = _truth(_declaration("Stage 4"), _books(ARMED_SHAPE), _proof("not_given"))
    assert got["kind"] == "contradicts" and got["direction"] == "overstates"
    assert "не поднимается" in got["detail"]


def test_the_top_rung_agrees_once_the_proof_is_given():
    got = _truth(_declaration("Stage 4"), _books(ARMED_SHAPE), _proof("given"))
    assert got["kind"] == "agrees"


def test_artifacts_declaring_DIFFERENT_stages_are_a_contradiction_by_themselves():
    got = _truth(_declaration("Stage 1", "Stage 3"), _books(ARMED_SHAPE), _proof("given"))
    assert got["kind"] == "contradicts" and got["direction"] == "declarations_disagree"
    assert "неразрешимо" in got["detail"]


def test_the_same_stage_declared_twice_is_not_a_contradiction():
    got = _truth(_declaration("Stage 3", "stage_3"), _books(ARMED_SHAPE), _proof("not_given"))
    assert got["kind"] == "agrees" and list(got["declared_numbers"]) == [3]


# ───────────────────────────── сверка: три исхода (инв. #17) ───────────────────

def test_nothing_declared_is_its_OWN_outcome_not_unmeasured():
    """Ответ «сверять нечего» принадлежит оси C и уже назван её находкой. Выдай его за
    «не измерено» — и проба вернула бы `unmeasured` вместо `not_satisfied`, то есть
    НАЗВАННАЯ находка спряталась бы за словом для неизвестного."""
    got = _truth(_declaration(), _books(ARMED_SHAPE), _proof("not_given"))
    assert got["kind"] == "nothing_declared" != UNMEASURED
    assert "release_stage_not_declared" in got["reason"]


def test_a_declaration_not_below_the_bound_with_a_blind_book_is_UNMEASURED():
    got = _truth(_declaration("Stage 3"), _books("1", blind=1), _proof("not_given"))
    assert got["kind"] == UNMEASURED and "слепых книг" in got["reason"]


def test_but_the_DANGEROUS_direction_is_still_judged_with_a_blind_book():
    """«Не измерено» не имеет права съесть находку: нижняя граница, снятая с измеренных
    книг, остаётся границей, и объявление ниже неё ложно независимо от слепых."""
    got = _truth(_declaration("Stage 0"), _books(ARMED_SHAPE, blind=2), _proof("not_given"))
    assert got["kind"] == "contradicts" and got["direction"] == "understates"


def test_an_unmeasured_proof_makes_agreement_unmeasured_not_agreed():
    got = _truth(_declaration("Stage 3"), _books(ARMED_SHAPE), _proof(UNMEASURED))
    assert got["kind"] == UNMEASURED and "доказательство" in got["reason"]


def test_an_unmeasured_declaration_is_unmeasured_truth():
    got = _truth(_declaration(kind=UNMEASURED), _books(ARMED_SHAPE), _proof("given"))
    assert got["kind"] == UNMEASURED and "объявление не измерено" in got["reason"]


def test_declarations_none_of_which_parses_into_a_number_are_unmeasured():
    decl = {"kind": "declared", "files": 3, "fields": 1, "vocabularies": ["canary"],
            "declaring": [{"file": "x.json", "key": "mode", "value": "canary",
                           "owner_vocabulary": True}]}
    got = _truth(decl, _books(ARMED_SHAPE), _proof("given"))
    assert got["kind"] == UNMEASURED and "не разобрано в номер" in got["reason"]


def test_every_kind_the_axis_can_emit_is_declared_in_its_dictionary():
    seen = {
        _truth(_declaration(), _books(ARMED_SHAPE), _proof("not_given"))["kind"],
        _truth(_declaration("Stage 0"), _books(ARMED_SHAPE), _proof("not_given"))["kind"],
        _truth(_declaration("Stage 3"), _books(ARMED_SHAPE), _proof("not_given"))["kind"],
        _truth(_declaration("Stage 3"), _books(ARMED_SHAPE), _proof(UNMEASURED))["kind"],
    }
    assert seen == set(R.DECLARATION_TRUTH_KINDS), seen


# ───────────────────────────── стенд и проводка до пробы ──────────────────────

def _day(i: int) -> str:
    return (NOW.date() - dt.timedelta(days=40) + dt.timedelta(days=i)).isoformat()


def _card_text() -> str:
    out = ["---", "title: x", "---", "39. Observation period", "x", "", "⸻", "",
           R.SECTION_HEAD, R.OWNER_LEAD]
    for s in R.OWNER_STAGES:
        out += [f"Stage {s['n']}", str(s["name"]), *s["lines"], "", "", "⸻", ""]
    out += [R.NEXT_SECTION_HEAD, "Если будет разрешен auto-execution, предусмотреть:"]
    return "\n".join(out) + "\n"


def _stand(tmp: Path, *, declare: str | None, proof: bool = True) -> Path:
    """Живоподобный стенд: три ВЗВЕДЁННЫЕ книги, ярлык `ARMED`, поле взвода в журнале,
    пределы §41 и общий канал подтверждения — то есть все оси, кроме объявления, годны.
    `declare=None` — не объявлять; строка — объявить её ступенью."""
    ddir = tmp / "data"
    ddir.mkdir(parents=True, exist_ok=True)
    for book in R.BOOKS:
        rows = [{"cycle_date": _day(i), "generated_at": f"{_day(i)}T06:00:00+00:00",
                 "verdict": "HOLD", "mode": "paper", "book_id": book, "armed": True}
                for i in range(12)]
        with open(ddir / R.history_filename(book), "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        (ddir / R.rationale_filename(book)).write_text(
            json.dumps({"generated_at": f"{_day(10)}T06:00:00+00:00", "book_id": book,
                        "mode": "ARMED", "note": "armed"}), encoding="utf-8")
    if proof:
        (ddir / R.EVAL_FILE).write_text(json.dumps(
            {"ready_to_arm": False, "status": "NOT_READY", "observation_days": 98,
             "criteria": [{"criterion": "observation_days", "status": "PASS"}],
             "arming_blockade": {"verdict": "UNREACHABLE_UNTIL_CHANGED"}}), encoding="utf-8")
    (ddir / R.LIMITS_FILE).write_text(json.dumps(
        {"generated_at": "x", "limits_total": 12,
         "tally": {"BINDING": 12, "LITERAL": 0, "DECLARED_INERT": 0, "ABSENT": 0,
                   "UNCHECKED": 0}}), encoding="utf-8")
    (ddir / R.READINESS_FILE).write_text(json.dumps(
        {"posture": "PAPER_SAFE", "ready_for_live": False, "audited_at": "x",
         "checks": {"execution_mode_not_live": {"ok": True, "live_mode": False},
                    "custody_connected": {"ok": True, "custody_connected": False}}}),
        encoding="utf-8")
    tg = tmp / R.TELEGRAM_REL
    tg.mkdir(parents=True, exist_ok=True)
    (tg / "bot.py").write_text('X = "act:approve_move:"\n', encoding="utf-8")
    (tmp / R.CARD_REL).parent.mkdir(parents=True, exist_ok=True)
    (tmp / R.CARD_REL).write_text(_card_text(), encoding="utf-8")
    if declare is not None:
        (ddir / "cio_stage.json").write_text(
            json.dumps({"stage": declare, "generated_at": "x"}), encoding="utf-8")
    return ddir


def _run(tmp: Path, ddir: Path):
    return R.run(root=str(tmp), data_dir=str(ddir),
                 card_path=os.path.join(str(tmp), R.CARD_REL), write=False, now=NOW)


def test_run_turns_a_LITERAL_declaration_into_a_critical_finding(tmp_path):
    doc = _run(tmp_path, _stand(tmp_path, declare="Stage 0"))
    assert doc["declaration"]["kind"] == "declared"
    assert doc["declaration_truth"]["kind"] == "contradicts"
    codes = [f["code"] for f in doc["findings"]]
    assert "declared_stage_contradicts_behaviour" in codes
    assert doc["overall"] == "CRITICAL"


def test_run_on_the_SAME_stand_with_the_true_stage_is_ok(tmp_path):
    doc = _run(tmp_path, _stand(tmp_path, declare="Stage 3"))
    assert doc["declaration_truth"]["kind"] == "agrees"
    assert "declared_stage_contradicts_behaviour" not in [f["code"] for f in doc["findings"]]
    assert doc["overall"] == "OK", doc["findings"]


def test_the_probe_refuses_a_literal_declaration_and_names_the_axis(tmp_path):
    ddir = _stand(tmp_path, declare="Stage 0")
    status, why = CA.run_probe(PROBE, repo_root=str(tmp_path), data_dir=str(ddir))
    assert status == CA.NOT_SATISFIED, why
    assert "ТА ЛИ ступень объявлена" in why and "understates" in why


def test_the_probe_is_satisfied_on_the_same_stand_with_the_true_stage(tmp_path):
    ddir = _stand(tmp_path, declare="Stage 3")
    status, why = CA.run_probe(PROBE, repo_root=str(tmp_path), data_dir=str(ddir))
    assert status == CA.SATISFIED, why
    assert "объявлена ТА ступень" in why and "agrees" in why


def test_the_probe_is_unmeasured_when_the_truth_of_the_declaration_is_unmeasured(tmp_path):
    ddir = _stand(tmp_path, declare="Stage 3", proof=False)
    status, why = CA.run_probe(PROBE, repo_root=str(tmp_path), data_dir=str(ddir))
    assert status == CA.UNMEASURED, why
    assert "ТА ЛИ ступень объявлена" in why


def test_the_probe_verdict_does_not_change_while_nothing_is_declared(tmp_path):
    """Дверь закрывает РОСТ и не краснит ВЕРНОЕ состояние: пока ступень не объявлена,
    находка остаётся одна — та же, что была до ADR-1224."""
    ddir = _stand(tmp_path, declare=None)
    doc = _run(tmp_path, ddir)
    assert doc["declaration_truth"]["kind"] == "nothing_declared"
    status, why = CA.run_probe(PROBE, repo_root=str(tmp_path), data_dir=str(ddir))
    assert status == CA.NOT_SATISFIED
    assert "объявление стадии" in why and "ТА ЛИ ступень" not in why


def test_the_printed_report_names_the_axis(tmp_path, capsys):
    doc = _run(tmp_path, _stand(tmp_path, declare="Stage 0"))
    R._print(doc)
    out = capsys.readouterr().out
    assert "ТА ЛИ ступень объявлена: contradicts" in out and "understates" in out


def test_the_axis_dictionary_reaches_the_report(tmp_path):
    doc = _run(tmp_path, _stand(tmp_path, declare="Stage 3"))
    d = doc["declared"]
    assert d["declaration_truth_kinds"] == list(R.DECLARATION_TRUTH_KINDS)
    assert doc["declaration_truth"]["kind"] in d["declaration_truth_kinds"]
    assert d["shape_order"] == list(R.SHAPE_ORDER) and d["top_stage"] == R.TOP_STAGE


def test_the_instrument_still_only_reads(tmp_path):
    ddir = _stand(tmp_path, declare="Stage 0")
    before = sorted(p.name for p in ddir.iterdir())
    doc = _run(tmp_path, ddir)
    assert doc["applied"] is False
    assert sorted(p.name for p in ddir.iterdir()) == before
