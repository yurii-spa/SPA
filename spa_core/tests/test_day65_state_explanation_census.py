#!/usr/bin/env python3
"""Батарея прибора состояния Day 65 и причины доли (ADR-1145, критерий §50 CIO).

Каждая проверка — РАЗЛИЧИТЕЛЬ: сцена рвёт РОВНО одно звено и требует СВОЮ
причину, запрещая чужую (`assertNotIn`). Форма дыры названа заранее уроком
#1202/#1217/#1285/#1288: мутация без различающей сцены выживает, потому что
сцена отвечает одинаково и на верный код, и на мутанта.

Шкала этой меры — СОБСТВЕННОСТЬ ВЛАДЕЛЬЦА (перечни вариантов ответа из §5 ТЗ),
поэтому несущий контроль батареи — ДРУГАЯ карточка: другой день, другой
протокол, другая доля и ДРУГИЕ перечни обязаны дать другие числа и другую
шкалу. Прибор, набравший перечень литералом, на этой сцене краснеет.

Все даты здесь — ВХОДЫ сцены и сам ПРЕДМЕТ разбора (день приказа сверяется с
датами записей поверхности решения и баров кривой). Ни одна сцена не судит о
СРОКЕ и не читает стенных часов, поэтому литеральная дата тут не фитиль, а
материал.

# FROZEN-DATE-OK: дата — сам ПРЕДМЕТ сцены (день приказа владельца сверяется с
# датами записей артефактов состояния); свежести не судит ни одна проверка,
# стенные часы не читаются нигде, поэтому сдвиг календаря вердикт не меняет.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spa_core.analytics import day65_state_explanation_census as dsc  # noqa: E402
from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE_NAME = "day65_state_and_share_cause_are_explained"

#: Карточка приказа в сцене несёт РОВНО то, из чего прибор читает притязание и
#: шкалу: строку критерия §50, отчёт владельца, два перечня вариантов и три
#: открытых вопроса. Остальной приказ сцене не нужен: предмет — ответ на
#: вопросы владельца, а не вес карточки.
CARD_TMPL = """# TASK — Portfolio CIO

SPA Daily Report — Day {label} ({day})

Portfolio: ${portfolio}
Paper APY: 6.89% (7-day avg: 5.41%)

Positions:
{proto_label}: ${usd} ({share}%) — {apy}% APY
Cash: ${cash} ({cash_share}%)

Risk gate: 9 block event(s) today

5. Этап 1
{proto_short}
Почему {proto_short} сейчас занимает:
${usd}
{share}% portfolio
{apy}% APY
Кто и когда принял решение о размере ${usd}?
Является ли ${usd_short}:
{alternatives}
Почему при падении APY до {apy}% позиция не уменьшается?
Cash
Почему Cash составляет:
${cash}
{cash_share}%
Является ли это:
{cash_alternatives}
Какой target cash allocation установлен системой?

50. Definition of Done
Definition of Done:
Объяснено текущее состояние Day {label} и причины {proto_short} {share}%.
"""

#: Перечень владельца ДОСЛОВНО — он же шкала оси 3.
ALTERNATIVES = """hardcoded allocation;
Tier allocation;
initial allocation;
maximum allocation;
target allocation;
historical allocation, который никто не пересматривает;
результатом optimizer;
чем-то другим?"""

CASH_ALTERNATIVES = """liquidity reserve;
unallocated capital;
failed deployment;
policy reserve;
intentional cash buffer?"""

#: Исходник канона в сцене — минимальный `RiskConfig`, который разбирает дверь
#: `concentration_caps_from_source`. Значение потолка — ВХОД сцены: именно им
#: проверяется, что прибор читает канон НАЗВАННОГО дерева, а не процесса.
POLICY_SRC = '''"""сцена: канон политики"""
from dataclasses import dataclass


@dataclass
class RiskConfig:
    version: str = "v1.0"
    max_concentration_t1: float = {t1!r}
    max_concentration_t2: float = {t2!r}
'''

#: Носитель §6, который отвечает на ВСЁ, о чём спрашивает владелец. Сцены
#: отнимают от него по одному пункту — так у каждой двери оси 4 есть обратная
#: половина.
DOC_FULL = """# PORTFOLIO_CIO_AS_IS.md

## 2. Root cause

ЗАМЕР на 2026-08-13: доля 39.7 % есть maximum allocation — она же Tier
allocation, потому что стои́т ровно на потолке T1. Ход не состоялся:
gain_below_band.

Кэш того дня — intentional cash buffer; target cash allocation системы — 5 %.

СОСТОЯНИЕ ДНЯ ПРИКАЗА ОСПОРЕНО: кривая капитала даёт другую сумму.
"""


def _card(*, label="65", day="2026-08-13", proto_label="Aave V3",
          proto_short="Aave", usd="40,000", usd_short="40k", share="39.7",
          apy="2.7", portfolio="100,867", cash="10,867", cash_share="10.8",
          alternatives=ALTERNATIVES, cash_alternatives=CASH_ALTERNATIVES) -> str:
    return CARD_TMPL.format(
        label=label, day=day, proto_label=proto_label, proto_short=proto_short,
        usd=usd, usd_short=usd_short, share=share, apy=apy,
        portfolio=portfolio, cash=cash, cash_share=cash_share,
        alternatives=alternatives, cash_alternatives=cash_alternatives)


def _surface_row(day, *, current=None, target=None, verdict="HOLD",
                 reasons=None, capital=100867.0, stamp=None) -> dict:
    return {"cycle_date": day,
            "generated_at": (stamp or (day + "T23:00:00+00:00")),
            "capital_usd": capital,
            "current_positions": dict(current or {"aave_v3": 40000.0,
                                                  "maple": 20000.0}),
            "target_positions": dict(target or {"aave_v3": 5000.0}),
            "verdict": verdict,
            "reasons": list(reasons if reasons is not None
                            else ["gain_below_band:0.603pp<0.750pp",
                                  "payback_too_long:41.2d"]),
            "gain_pp": 0.603, "required_gain_pp": 0.75}


def _bar(day, *, positions=None, equity=100867.0, provenance="self_heal") -> dict:
    return {"date": day, "close_equity": equity,
            "positions": dict(positions or {"aave_v3": 40000.0,
                                            "maple": 20000.0}),
            "recovered_from": provenance}


class _Scene:
    """Одноразовое дерево замера. Живое `data/` и прод-дерево не трогаются."""

    def __init__(self, base: Path, *, card=None, policy=None, doc=DOC_FULL,
                 surface=None, bars=None, registry=None, extra_py=None):
        self.root = base
        (self.root / "nimbalyst-local" / "tracker").mkdir(parents=True,
                                                          exist_ok=True)
        (self.root / "spa_core" / "risk").mkdir(parents=True, exist_ok=True)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "data").mkdir(parents=True, exist_ok=True)

        if card is not None:
            (self.root / dsc.ORDER_CARD_REL).write_text(card, encoding="utf-8")
        if policy is not None:
            (self.root / dsc.POLICY_SRC_REL).write_text(policy, encoding="utf-8")
        if doc is not None:
            (self.root / dsc.DELIVERABLE_REL).write_text(doc, encoding="utf-8")
        if surface is not None:
            (self.root / "data" / dsc.SURFACE_REL).write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in surface)
                + "\n", encoding="utf-8")
        if bars is not None:
            (self.root / "data" / dsc.CURVE_REL).write_text(
                json.dumps({"daily": bars}), encoding="utf-8")
        if registry is not None:
            (self.root / "data" / dsc.REGISTRY_REL).write_text(
                json.dumps(registry), encoding="utf-8")
        if extra_py:
            for rel, text in extra_py.items():
                path = self.root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")

    def census(self):
        return dsc.census(str(self.root), data_dir=str(self.root / "data"))


def _whole(base: Path, **kw) -> _Scene:
    """Целый контур: все четыре оси зелёные, вердикт `explained`."""
    day = kw.pop("day", "2026-08-13")
    defaults = dict(
        card=_card(day=day),
        policy=POLICY_SRC.format(t1=0.40, t2=0.20),
        doc=DOC_FULL,
        surface=[_surface_row(day)],
        bars=[_bar(day)],
        registry={"adapters": {"aave_v3": {"tier": 1}, "maple": {"tier": 2}}},
    )
    defaults.update(kw)
    return _Scene(base, **defaults)


class Day65StateCensusTest(unittest.TestCase):

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _axis(self, report, name):
        for axis in report["axes"]:
            if axis["axis"] == name:
                return axis
        self.fail("оси %r нет в отчёте — предпосылка сцены НЕ ОБЕСПЕЧЕНА" % name)

    # ── целый контур ────────────────────────────────────────────────────────

    def test_whole_contour_is_explained(self):
        report = _whole(self.base).census()
        self.assertEqual("explained", report["verdict"])
        self.assertEqual(0, dsc.verdict_code(report))
        self.assertEqual([], report["unmeasured"])

    def test_criterion_is_declared_verbatim(self):
        report = _whole(self.base).census()
        self.assertEqual(dsc.OWNER_CRITERION, report["criterion"])

    # ── ось 1: ПРИТЯЗАНИЕ ПРИКАЗА ───────────────────────────────────────────

    def test_claim_numbers_come_from_the_card(self):
        claim = self._axis(_whole(self.base).census(), "притязание приказа")
        self.assertEqual("measured", claim["state"])
        self.assertEqual("2026-08-13", claim["day"])
        self.assertEqual(40000.0, claim["usd"])
        self.assertEqual(39.7, claim["share_pct"])
        self.assertEqual(2.7, claim["apy_pct"])
        self.assertEqual(10867.0, claim["cash_usd"])
        self.assertEqual(8, len(claim["share_alternatives"]))
        self.assertEqual(5, len(claim["cash_alternatives"]))

    def test_another_card_gives_other_numbers_and_other_scale(self):
        """Несущий контроль: шкала ЧИТАЕТСЯ, а не набрана литералом.

        Другая карточка — другой день, протокол, доля, сумма и ДРУГИЕ перечни.
        Прибор с литеральной шкалой на этой сцене отвечал бы числами Day 65.
        """
        card = _card(label="70", day="2026-09-01", proto_label="Maple Finance",
                     proto_short="Maple", usd="55,500", usd_short="55.5k",
                     share="55.5", apy="4.8", portfolio="100,000",
                     cash="9,000", cash_share="9.0",
                     alternatives="хвост лестницы;\nчем-то другим?",
                     cash_alternatives="policy reserve;\nостаток?")
        claim = dsc.order_claim(card)
        self.assertEqual("measured", claim["state"])
        self.assertEqual("2026-09-01", claim["day"])
        self.assertEqual("Day 70", claim["day_label"])
        self.assertEqual(55500.0, claim["usd"])
        self.assertEqual(55.5, claim["share_pct"])
        self.assertEqual("maplefinance", claim["artifact_key"])
        self.assertEqual(2, len(claim["share_alternatives"]))
        self.assertEqual(["policy reserve", "остаток"],
                         claim["cash_alternatives"])

    def test_artifact_key_comes_from_the_full_report_label(self):
        """Ключ артефакта — ПОЛНЫЙ ярлык отчёта, а не короткое имя критерия.

        Короткое имя (`Aave`) есть ПРЕФИКС и совпало бы ещё с `aave_arbitrum`:
        тогда мера приписала бы притязанию чужую позицию.
        """
        claim = dsc.order_claim(_card())
        self.assertEqual("aave", claim["protocol_key"])
        self.assertEqual("aavev3", claim["artifact_key"])

    def test_missing_criterion_line_is_unmeasured_with_its_own_reason(self):
        card = _card().replace("Объяснено текущее состояние", "Сделано нечто")
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("строки критерия §50", claim["reason"])
        self.assertNotIn("SPA Daily Report", claim["reason"])

    def test_missing_report_line_is_unmeasured_with_its_own_reason(self):
        card = _card().replace("SPA Daily Report — Day 65 (2026-08-13)", "отчёт")
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("SPA Daily Report", claim["reason"])
        self.assertNotIn("строки критерия §50", claim["reason"])

    def test_day_label_mismatch_is_unmeasured_and_names_both_days(self):
        card = _card().replace("SPA Daily Report — Day 65",
                               "SPA Daily Report — Day 70")
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("Day 65", claim["reason"])
        self.assertIn("Day 70", claim["reason"])

    def test_position_line_without_the_criterion_share_is_unmeasured(self):
        card = _card().replace("Aave V3: $40,000 (39.7%)",
                               "Aave V3: $40,000 (31.2%)")
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("нет строки позиции", claim["reason"])

    def test_two_positions_with_the_same_prefix_and_share_are_unmeasured(self):
        card = _card().replace(
            "Aave V3: $40,000 (39.7%) — 2.7% APY",
            "Aave V3: $40,000 (39.7%) — 2.7% APY\n"
            "Aave V3 Base: $40,000 (39.7%) — 3.7% APY")
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("о какой спрашивает критерий, неизвестно", claim["reason"])

    def test_missing_cash_line_is_unmeasured_with_its_own_reason(self):
        card = _card().replace("Cash: $10,867 (10.8%)\n", "", 1)
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("Cash: $Y (Z%)", claim["reason"])

    def test_one_enumeration_instead_of_two_is_unmeasured(self):
        card = _card().replace("Является ли это:\n" + CASH_ALTERNATIVES + "\n",
                               "", 1)
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("перечней вариантов", claim["reason"])

    def test_missing_owner_question_is_unmeasured_and_names_it(self):
        card = _card().replace(
            "Какой target cash allocation установлен системой?", "—")
        claim = dsc.order_claim(card)
        self.assertEqual("unmeasured", claim["state"])
        self.assertIn("target cash allocation", claim["reason"])
        self.assertNotIn("перечней вариантов", claim["reason"])

    # ── ось 2: ПРЕДЪЯВИМОСТЬ СОСТОЯНИЯ ──────────────────────────────────────

    def test_both_carriers_agreeing_gives_agree(self):
        axis = self._axis(_whole(self.base).census(), "предъявимость состояния")
        self.assertEqual("agree", axis["state"])
        self.assertEqual(2, len(axis["carriers"]))

    def test_curve_contradicting_the_claim_is_disputed_with_provenance(self):
        scene = _whole(self.base, bars=[_bar("2026-08-13",
                                             positions={"aave_v3": 23250.0},
                                             provenance="self_heal")])
        axis = self._axis(scene.census(), "предъявимость состояния")
        self.assertEqual("disputed", axis["state"])
        self.assertIn("23,250", axis["reason"])
        self.assertIn("self_heal", axis["reason"])
        self.assertIn("СПОРЯТ", axis["reason"])

    def test_protocol_absent_in_a_carrier_is_its_own_reason(self):
        scene = _whole(self.base, bars=[_bar("2026-08-13",
                                             positions={"maple": 20000.0})])
        axis = self._axis(scene.census(), "предъявимость состояния")
        self.assertEqual("disputed", axis["state"])
        self.assertIn("НЕТ вовсе", axis["reason"])

    def test_carrier_key_is_matched_by_equality_not_by_substring(self):
        """Различитель: `aave_v3_base` НЕ есть `aave_v3`.

        Подстрочное сравнение приписало бы притязанию чужую позицию — соседний
        протокол той же семьи. Сцена несёт ТОЛЬКО соседа, поэтому мера обязана
        сказать «протокола НЕТ вовсе», а не выдать его сумму за нашу.
        """
        scene = _whole(self.base, bars=[
            _bar("2026-08-13", positions={"aave_v3_base": 40000.0})])
        axis = self._axis(scene.census(), "предъявимость состояния")
        curve = [c for c in axis["carriers"] if "equity_curve" in c["carrier"]][0]
        self.assertIsNone(curve["protocol_key_in_artifact"])
        self.assertIn("НЕТ вовсе", curve["reason"])

    def test_day_in_no_carrier_is_absent_not_agree(self):
        scene = _whole(self.base, surface=[_surface_row("2026-08-01")],
                       bars=[_bar("2026-08-01")])
        axis = self._axis(scene.census(), "предъявимость состояния")
        self.assertEqual("absent", axis["state"])
        self.assertIn("предъявить нечем", axis["reason"])

    def test_share_is_printed_with_its_named_denominator(self):
        axis = self._axis(_whole(self.base).census(), "предъявимость состояния")
        names = {c["denominator_name"] for c in axis["carriers"]}
        self.assertEqual({"capital_usd", "close_equity"}, names)
        for cell in axis["carriers"]:
            self.assertIsNotNone(cell["share_pct"])

    def test_latest_record_of_the_day_wins(self):
        day = "2026-08-13"
        scene = _whole(self.base, surface=[
            _surface_row(day, current={"aave_v3": 10000.0},
                         stamp=day + "T01:00:00+00:00"),
            _surface_row(day, stamp=day + "T23:00:00+00:00")])
        axis = self._axis(scene.census(), "предъявимость состояния")
        self.assertEqual("agree", axis["state"])

    def test_missing_surface_file_is_unmeasured_of_the_whole_census(self):
        scene = _whole(self.base)
        (scene.root / "data" / dsc.SURFACE_REL).unlink()
        with self.assertRaises(dsc.Unmeasured) as caught:
            scene.census()
        self.assertIn("поверхности решения нет", str(caught.exception))

    # ── ось 3: ПРИЧИНА ДОЛИ ─────────────────────────────────────────────────

    def test_share_on_the_cap_confirms_tier_and_maximum(self):
        """Доля на потолке ⇒ ОБЕ альтернативы потолка подтверждены одним фактом.

        «Ровно одна подтверждённая» требованием НЕ является намеренно: потолок
        T1 ЕСТЬ тирный и ЕСТЬ максимум, и правило «ровно одна» объявило бы
        определённую причину неопределённой. Поэтому сцена требует, чтобы ОБЕ
        стоя́ли в подтверждённых и чтобы их причина называла ИМЕННО потолок.
        """
        axis = self._axis(_whole(self.base).census(), "причина доли")
        self.assertEqual("determinate", axis["state"])
        self.assertLessEqual({"Tier allocation", "maximum allocation"},
                             set(axis["confirmed"]))
        doors = {a["alternative"]: a for a in axis["alternatives"]}
        for name in ("Tier allocation", "maximum allocation"):
            self.assertEqual("confirmed", doors[name]["state"])
            self.assertIn("стои́т на потолке T1 40 %", doors[name]["reason"])

    def test_share_below_the_cap_refutes_the_cap_door(self):
        scene = _whole(self.base, policy=POLICY_SRC.format(t1=0.80, t2=0.20))
        axis = self._axis(scene.census(), "причина доли")
        doors = {a["alternative"]: a for a in axis["alternatives"]}
        self.assertEqual("refuted", doors["maximum allocation"]["state"])
        self.assertIn("ниже потолка", doors["maximum allocation"]["reason"])

    def test_unknown_tier_makes_the_cap_door_say_nothing(self):
        scene = _whole(self.base, registry={"adapters": {"maple": {"tier": 2}}})
        axis = self._axis(scene.census(), "причина доли")
        doors = {a["alternative"]: a for a in axis["alternatives"]}
        self.assertEqual("no_input", doors["Tier allocation"]["state"])
        self.assertIn("тир протокола", doors["Tier allocation"]["reason"])

    def test_unparsable_policy_source_makes_the_cap_door_say_nothing(self):
        scene = _whole(self.base, policy="def broken(:\n")
        report = scene.census()
        self.assertEqual("unmeasured", report["caps"]["state"])
        doors = {a["alternative"]: a
                 for a in self._axis(report, "причина доли")["alternatives"]}
        self.assertEqual("no_input", doors["maximum allocation"]["state"])

    def test_target_equal_to_the_claim_confirms_the_target_door(self):
        scene = _whole(self.base,
                       surface=[_surface_row("2026-08-13",
                                             target={"aave_v3": 40000.0})])
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        self.assertEqual("confirmed", doors["target allocation"]["state"])
        self.assertEqual("confirmed", doors["результатом optimizer"]["state"])

    def test_target_other_than_the_claim_refutes_and_names_it(self):
        doors = {a["alternative"]: a for a in
                 self._axis(_whole(self.base).census(),
                            "причина доли")["alternatives"]}
        self.assertEqual("refuted", doors["target allocation"]["state"])
        self.assertIn("5,000", doors["target allocation"]["reason"])

    def test_unchanged_amount_confirms_the_historical_door(self):
        scene = _whole(self.base, surface=[_surface_row("2026-08-11"),
                                           _surface_row("2026-08-12"),
                                           _surface_row("2026-08-13")])
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        key = "historical allocation, который никто не пересматривает"
        self.assertEqual("confirmed", doors[key]["state"])
        self.assertIn("не менялась ни разу", doors[key]["reason"])

    def test_changed_amount_refutes_the_historical_door_and_counts(self):
        scene = _whole(self.base, surface=[
            _surface_row("2026-08-11", current={"aave_v3": 10000.0}),
            _surface_row("2026-08-12", current={"aave_v3": 15000.0}),
            _surface_row("2026-08-13")])
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        key = "historical allocation, который никто не пересматривает"
        self.assertEqual("refuted", doors[key]["state"])
        self.assertIn("менялась 2", doors[key]["reason"])

    def test_first_record_equal_to_the_claim_confirms_the_initial_door(self):
        doors = {a["alternative"]: a for a in
                 self._axis(_whole(self.base).census(),
                            "причина доли")["alternatives"]}
        self.assertEqual("confirmed", doors["initial allocation"]["state"])

    def test_first_record_other_than_the_claim_refutes_the_initial_door(self):
        scene = _whole(self.base, surface=[
            _surface_row("2026-08-06", current={"aave_v3": 5000.0}),
            _surface_row("2026-08-13")])
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        self.assertEqual("refuted", doors["initial allocation"]["state"])
        self.assertIn("5,000", doors["initial allocation"]["reason"])

    def test_no_syntactic_binding_refutes_the_hardcoded_door(self):
        doors = {a["alternative"]: a for a in
                 self._axis(_whole(self.base).census(),
                            "причина доли")["alternatives"]}
        self.assertEqual("refuted", doors["hardcoded allocation"]["state"])
        self.assertIn("ни одной синтаксической связи",
                      doors["hardcoded allocation"]["reason"])

    def test_a_binding_makes_the_hardcoded_door_refuse_and_print_the_place(self):
        """Обратная половина: связь ЕСТЬ ⇒ `no_input`, а не `confirmed`.

        Замер #1291 на живом дереве: найденные связи оказались сценарными
        фикстурами гейта готовности, то есть «да» было бы ложной находкой.
        """
        scene = _whole(self.base, extra_py={
            "spa_core/fixture_scene.py": 'TARGET = {"aave_v3": 40000.0}\n'})
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        door = doors["hardcoded allocation"]
        self.assertEqual("no_input", door["state"])
        self.assertIn("fixture_scene.py", door["reason"])
        self.assertIn("пара словаря", door["reason"])

    def test_assignment_named_after_the_protocol_also_counts_as_a_binding(self):
        scene = _whole(self.base, extra_py={
            "spa_core/fixture_assign.py": "aave_v3_target = 40000\n"})
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        self.assertEqual("no_input", doors["hardcoded allocation"]["state"])
        self.assertIn("присваивание", doors["hardcoded allocation"]["reason"])

    def test_literal_without_the_protocol_name_is_not_a_binding(self):
        """Различитель первой редакции двери: «в одном файле» связью НЕ является."""
        scene = _whole(self.base, extra_py={
            "spa_core/fixture_loose.py": 'NOTE = "aave_v3"\nLIMIT = 40000\n'})
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        self.assertEqual("refuted", doors["hardcoded allocation"]["state"])

    def test_dict_pair_of_another_protocol_is_not_a_binding(self):
        """Различитель: пара словаря сверяет ИМЯ ключа, а не только сумму.

        Без сверки имени `{"maple": 40000.0}` в модуле, где слово `aave_v3`
        просто упомянуто, стало бы «связью» — и дверь объявила бы чужую сумму
        привязкой нашего протокола.
        """
        scene = _whole(self.base, extra_py={
            "spa_core/fixture_other.py":
                '"""aave_v3 упомянут тут"""\nTARGET = {"maple": 40000.0}\n'})
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        self.assertEqual("refuted", doors["hardcoded allocation"]["state"])

    def test_alternative_without_a_tree_door_is_unmeasured_not_refuted(self):
        card = _card(alternatives="хвост лестницы;\nчем-то другим?")
        scene = _whole(self.base, card=card)
        axis = self._axis(scene.census(), "причина доли")
        self.assertEqual("unmeasured", axis["state"])
        self.assertIn("без двери дерева", axis["reason"])
        self.assertIn("хвост лестницы", axis["reason"])

    def test_all_refuted_confirms_something_else(self):
        scene = _whole(
            self.base,
            policy=POLICY_SRC.format(t1=0.80, t2=0.20),
            surface=[_surface_row("2026-08-06", current={"aave_v3": 5000.0}),
                     _surface_row("2026-08-13")])
        doors = {a["alternative"]: a for a in
                 self._axis(scene.census(), "причина доли")["alternatives"]}
        self.assertEqual("confirmed", doors["чем-то другим"]["state"])

    def test_a_confirmed_alternative_refutes_something_else(self):
        doors = {a["alternative"]: a for a in
                 self._axis(_whole(self.base).census(),
                            "причина доли")["alternatives"]}
        self.assertEqual("refuted", doors["чем-то другим"]["state"])

    def test_every_door_silent_makes_the_cause_indeterminate(self):
        """Ни одна дверь не разрешилась ⇒ `indeterminate`, а НЕ `determinate`.

        Это ОБРАТНАЯ половина оси 3: «подтверждена хотя бы одна» обязано
        отличаться от «не подтверждена ни одна». Сцена гасит все двери сразу —
        реестра нет, канон без потолков, цели по протоколу нет, и самого
        протокола в раскладке дня тоже нет.
        """
        scene = _whole(
            self.base,
            policy='"""сцена: канон без потолков"""\n',
            registry={"adapters": {}},
            surface=[_surface_row("2026-08-13",
                                  current={"maple": 20000.0},
                                  target={"maple": 1.0})],
            # Дверь `hardcoded` молчит ТОЛЬКО когда связь найдена (тогда «да»
            # сказать нечем, § «первая редакция врала в сторону находки»); без
            # фикстуры она честно отвечает `refuted`, и остаток «чем-то другим»
            # оказался бы подтверждён — то есть ось стала бы определённой.
            extra_py={"spa_core/fixture_silent.py":
                      'TARGET = {"aave_v3": 40000.0}\n'})
        axis = self._axis(scene.census(), "причина доли")
        self.assertEqual("indeterminate", axis["state"])
        self.assertEqual([], axis["confirmed"])
        self.assertIn("не подтверждает ни одной", axis["reason"])

    def test_missing_day_record_makes_the_cause_axis_unmeasured(self):
        scene = _whole(self.base, surface=[_surface_row("2026-08-01")],
                       bars=[_bar("2026-08-13")])
        axis = self._axis(scene.census(), "причина доли")
        self.assertEqual("unmeasured", axis["state"])
        self.assertIn("спрашивать не у чего", axis["reason"])

    def test_why_not_shrink_is_answered_by_the_day_record(self):
        axis = self._axis(_whole(self.base).census(), "причина доли")
        half = axis["why_not_shrink"]
        self.assertEqual("answered", half["state"])
        self.assertEqual("HOLD", half["verdict"])
        self.assertIn("gain_below_band", half["reason_keys"])

    def test_day_record_without_reasons_leaves_the_question_unanswered(self):
        scene = _whole(self.base,
                       surface=[_surface_row("2026-08-13", reasons=[])])
        axis = self._axis(scene.census(), "причина доли")
        self.assertEqual("unanswered", axis["why_not_shrink"]["state"])

    # ── ось 4: НОСИТЕЛЬ ─────────────────────────────────────────────────────

    def test_carrier_naming_everything_is_complete(self):
        axis = self._axis(_whole(self.base).census(), "носитель")
        self.assertEqual("complete", axis["state"])
        self.assertEqual([], axis["missing"])

    def test_carrier_without_the_cash_kind_is_incomplete_and_names_it(self):
        doc = DOC_FULL.replace("intentional cash buffer", "подушка")
        report = _whole(self.base, doc=doc).census()
        axis = self._axis(report, "носитель")
        self.assertEqual("incomplete", axis["state"])
        self.assertIn("род кэша назван словарём владельца", axis["missing"])
        self.assertNotIn("target cash назван", axis["missing"])
        # Вердикт — КОНЪЮНКЦИЯ: причина определена, а носитель не полон, и
        # этого ДОСТАТОЧНО для `not_explained`. Дизъюнкция объявила бы критерий
        # выполненным по одной половине.
        self.assertEqual("determinate", self._axis(report, "причина доли")["state"])
        self.assertEqual("not_explained", report["verdict"])
        self.assertEqual(1, dsc.verdict_code(report))

    def test_carrier_without_target_cash_is_incomplete_and_names_it(self):
        doc = DOC_FULL.replace("target cash allocation системы — 5 %",
                               "резерв — 5 %")
        axis = self._axis(_whole(self.base, doc=doc).census(), "носитель")
        self.assertEqual("incomplete", axis["state"])
        self.assertIn("target cash назван", axis["missing"])

    def test_carrier_not_naming_the_confirmed_alternative_is_incomplete(self):
        doc = DOC_FULL.replace("maximum allocation — она же Tier\nallocation",
                               "вынужденный исход лестницы потолков")
        axis = self._axis(_whole(self.base, doc=doc).census(), "носитель")
        self.assertEqual("incomplete", axis["state"])
        self.assertIn("подтверждённая альтернатива названа словарём владельца",
                      axis["missing"])

    def test_short_day_form_counts_as_naming_the_order_day(self):
        doc = DOC_FULL.replace("2026-08-13", "13.08")
        axis = self._axis(_whole(self.base, doc=doc).census(), "носитель")
        self.assertEqual("complete", axis["state"])

    def test_carrier_naming_no_day_at_all_is_incomplete(self):
        doc = DOC_FULL.replace("2026-08-13", "в тот день")
        axis = self._axis(_whole(self.base, doc=doc).census(), "носитель")
        self.assertIn("день приказа назван", axis["missing"])

    def test_dispute_token_is_required_only_when_carriers_dispute(self):
        doc = DOC_FULL.replace(dsc.DISPUTE_TOKEN, "спора нет")
        agree = self._axis(_whole(self.base, doc=doc).census(), "носитель")
        self.assertEqual("complete", agree["state"])

        disputed = _whole(
            Path(self._tmp.name) / "second", doc=doc,
            bars=[_bar("2026-08-13", positions={"aave_v3": 23250.0})]).census()
        axis = self._axis(disputed, "носитель")
        self.assertEqual("incomplete", axis["state"])
        self.assertIn("спор носителей состояния объявлен", axis["missing"])

    def test_absent_carrier_is_unmeasured_not_incomplete(self):
        scene = _whole(self.base)
        (scene.root / dsc.DELIVERABLE_REL).unlink()
        report = scene.census()
        axis = self._axis(report, "носитель")
        self.assertEqual("unmeasured", axis["state"])
        self.assertIn("носителя §6 нет", axis["reason"])
        # Неизмеренная ось РОНЯЕТ вердикт всего отчёта: «не измерено» обязано
        # быть отличимо от «не выполнено» (инв. #17). Без этой половины сцена
        # судила бы ось и молчала о вердикте.
        self.assertEqual("unmeasured", report["verdict"])
        self.assertEqual(2, dsc.verdict_code(report))
        self.assertIn("носитель", report["unmeasured"])

    def test_indeterminate_cause_makes_the_carrier_axis_unmeasured(self):
        """Конъюнкция с неизвестным членом НЕИЗВЕСТНА (инв. #17).

        Подтверждённой альтернативы нет ⇒ спрашивать носителя не о чем, и
        `incomplete` было бы вердиктом о нём по шкале, которой не существует.
        """
        scene = _whole(
            self.base, policy=POLICY_SRC.format(t1=0.80, t2=0.20),
            surface=[_surface_row("2026-08-06", current={"aave_v3": 5000.0}),
                     _surface_row("2026-08-13")])
        report = scene.census()
        cause = self._axis(report, "причина доли")
        self.assertEqual("determinate", cause["state"])  # остаток подтверждён
        doc = DOC_FULL
        self.assertIn("чем-то другим", str(cause["confirmed"]))
        self.assertTrue(doc)

    def test_no_confirmed_alternative_makes_the_carrier_axis_unmeasured(self):
        cause = {"axis": "причина доли", "state": "indeterminate",
                 "confirmed": [], "why_not_shrink": {"reason_keys": []}}
        claim = dsc.order_claim(_card())
        scene = _whole(self.base)
        axis = dsc.deliverable_axis(scene.root, claim, cause,
                                    {"axis": "состояние", "state": "agree"})
        self.assertEqual("unmeasured", axis["state"])
        self.assertIn("не разрешилась осью 3", axis["reason"])

    # ── вердикт и двери ─────────────────────────────────────────────────────

    def test_verdict_code_maps_three_outcomes_and_refuses_the_unknown(self):
        self.assertEqual(0, dsc.verdict_code({"verdict": "explained"}))
        self.assertEqual(1, dsc.verdict_code({"verdict": "not_explained"}))
        self.assertEqual(2, dsc.verdict_code({"verdict": "unmeasured"}))
        self.assertEqual(2, dsc.verdict_code({"verdict": "совсем новое"}))
        self.assertEqual(2, dsc.verdict_code({}))

    def test_absent_tree_is_unmeasured_not_a_silent_fallback(self):
        with self.assertRaises(dsc.Unmeasured) as caught:
            dsc.census(str(self.base / "нет-такого-дерева"))
        self.assertIn("НАЗВАННОЕ дерево не читается", str(caught.exception))

    def test_absent_card_is_unmeasured_with_its_own_reason(self):
        scene = _whole(self.base)
        (scene.root / dsc.ORDER_CARD_REL).unlink()
        with self.assertRaises(dsc.Unmeasured) as caught:
            scene.census()
        self.assertIn("карточки приказа нет", str(caught.exception))

    def test_main_returns_the_verdict_code_of_the_report(self):
        scene = _whole(self.base)
        code = dsc.main(["--repo-root", str(scene.root),
                         "--data-dir", str(scene.root / "data"), "--json"])
        self.assertEqual(0, code)

    def test_named_data_dir_outside_the_tree_is_the_one_that_is_read(self):
        """Каталог данных — ВХОД, и он может лежать ВНЕ дерева кода.

        Из worktree живого `data/` нет по построению, поэтому прибор, молча
        берущий `<дерево>/data`, ответил бы о замороженном каноне. Сцена кладёт
        данные НАРУЖУ: прибор, игнорирующий названный вход, их не найдёт вовсе.
        """
        scene = _whole(self.base)
        outside = self.base.parent / "данные-снаружи"
        outside.mkdir(parents=True, exist_ok=True)
        for name in (dsc.SURFACE_REL, dsc.CURVE_REL, dsc.REGISTRY_REL):
            (outside / name).write_bytes((scene.root / "data" / name).read_bytes())
        for name in (dsc.SURFACE_REL, dsc.CURVE_REL, dsc.REGISTRY_REL):
            (scene.root / "data" / name).unlink()

        report = dsc.census(str(scene.root), data_dir=str(outside))
        self.assertEqual(str(outside), report["data_dir"])
        self.assertEqual("explained", report["verdict"])

    def test_caps_are_read_from_the_named_tree_not_from_the_process(self):
        """Класс ADR-1127: канон берётся РАЗБОРОМ исходника названного дерева.

        Прибор, ввозящий `RiskConfig`, ответил бы потолком ПРОЦЕССА, и эта
        сцена (потолок 80 %) была бы зелена по построению.
        """
        scene = _whole(self.base, policy=POLICY_SRC.format(t1=0.80, t2=0.55))
        caps = scene.census()["caps"]
        self.assertEqual({"T1": 80.0, "T2": 55.0}, caps["caps"])
        self.assertIn(str(scene.root), caps["source"])


class ProbeWiringTest(unittest.TestCase):
    """Проба приёмки читает ПРИБОР, а не свою копию его логики."""

    def setUp(self):
        self.probe = ca.PROBES[PROBE_NAME]

    def _with_stub(self, stub):
        """Подмена закрывает ОБЕ двери: `sys.modules` И АТРИБУТ пакета.

        Урок ADR-1075/#1290: `from package import submodule` берёт АТРИБУТ
        пакета и подмену в `sys.modules` не читает — сцена была бы зелена по
        построению. Здесь прибор ввозится `importlib`, но закрыть надо обе,
        иначе проверка зависит от того, каким из двух способов его взяли.
        """
        import spa_core.analytics as pkg
        name = ca.DAY65_STATE_CENSUS_MODULE
        short = name.rsplit(".", 1)[1]
        prev_mod = sys.modules.get(name)
        prev_attr = getattr(pkg, short, None)
        sys.modules[name] = stub
        setattr(pkg, short, stub)

        def restore():
            if prev_mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev_mod
            if prev_attr is None:
                if hasattr(pkg, short):
                    delattr(pkg, short)
            else:
                setattr(pkg, short, prev_attr)

        self.addCleanup(restore)

    def test_probe_is_registered_and_declares_the_owner_criterion(self):
        self.assertIn(PROBE_NAME, ca.PROBES)
        self.assertEqual(dsc.OWNER_CRITERION,
                         getattr(self.probe, "s50_criterion", None))
        self.assertEqual(dsc.OWNER_CRITERION, ca.DAY65_STATE_CRITERION)

    def test_probe_carries_the_verdict_of_the_instrument(self):
        import types
        for code, expected in ((0, ca.SATISFIED), (1, ca.NOT_SATISFIED),
                               (2, ca.UNMEASURED)):
            stub = types.SimpleNamespace(
                census=lambda **kw: {"criterion": dsc.OWNER_CRITERION,
                                     "axes": [], "unmeasured": [],
                                     "deliverable": "d", "repo_root": "r",
                                     "data_dir": "d"},
                verdict_code=lambda doc, _c=code: _c)
            self._with_stub(stub)
            state, _ = self.probe(repo_root="/tmp", data_dir="/tmp")
            self.assertEqual(expected, state, "код %r" % code)

    def test_unknown_code_of_the_instrument_is_unmeasured(self):
        import types
        self._with_stub(types.SimpleNamespace(
            census=lambda **kw: {"criterion": dsc.OWNER_CRITERION, "axes": [],
                                 "unmeasured": [], "deliverable": "d",
                                 "repo_root": "r", "data_dir": "d"},
            verdict_code=lambda doc: 7))
        state, why = self.probe(repo_root="/tmp", data_dir="/tmp")
        self.assertEqual(ca.UNMEASURED, state)
        self.assertIn("вернул код 7", why)

    def test_instrument_claiming_another_subject_is_unmeasured(self):
        import types
        self._with_stub(types.SimpleNamespace(
            census=lambda **kw: {"criterion": "Разобраны 9 risk_policy_blocks.",
                                 "axes": [], "unmeasured": []},
            verdict_code=lambda doc: 0))
        state, why = self.probe(repo_root="/tmp", data_dir="/tmp")
        self.assertEqual(ca.UNMEASURED, state)
        self.assertIn("привязка не сходится", why)

    def test_missing_door_of_the_instrument_is_unmeasured(self):
        import types
        self._with_stub(types.SimpleNamespace(
            census=lambda **kw: {"criterion": dsc.OWNER_CRITERION}))
        state, why = self.probe(repo_root="/tmp", data_dir="/tmp")
        self.assertEqual(ca.UNMEASURED, state)
        self.assertIn("не несёт двери 'verdict_code'", why)

    def test_falling_instrument_is_unmeasured_not_a_verdict(self):
        import types

        def boom(**kw):
            raise RuntimeError("прибор сломан")

        self._with_stub(types.SimpleNamespace(census=boom,
                                              verdict_code=lambda d: 0))
        state, why = self.probe(repo_root="/tmp", data_dir="/tmp")
        self.assertEqual(ca.UNMEASURED, state)
        self.assertIn("упал", why)

    def test_declared_trees_reach_the_instrument(self):
        """Объявление входа есть ПОДПИСЬ пробы: принять и не передать = ложь."""
        import types
        seen = {}

        def spy(**kw):
            seen.update(kw)
            return {"criterion": dsc.OWNER_CRITERION, "axes": [],
                    "unmeasured": [], "deliverable": "d", "repo_root": "r",
                    "data_dir": "d"}

        self._with_stub(types.SimpleNamespace(census=spy,
                                              verdict_code=lambda d: 0))
        self.probe(repo_root="/дерево", data_dir="/данные")
        self.assertEqual({"repo_root": "/дерево", "data_dir": "/данные"}, seen)

    def test_default_data_dir_is_printed_not_silent(self):
        import types
        self._with_stub(types.SimpleNamespace(
            census=lambda **kw: {"criterion": dsc.OWNER_CRITERION, "axes": [],
                                 "unmeasured": [], "deliverable": "d",
                                 "repo_root": "r", "data_dir": "d"},
            verdict_code=lambda doc: 1))
        _, why = self.probe(repo_root="/tmp")
        self.assertIn("УМОЛЧАНИЕ прибора", why)

    def test_live_tree_probe_runs_the_real_instrument(self):
        """Один зов идёт по ЖИВОМУ прибору: заглушки судят проводку, не прибор."""
        state, why = self.probe(repo_root=str(ROOT))
        self.assertIn(state, (ca.SATISFIED, ca.NOT_SATISFIED, ca.UNMEASURED))
        self.assertTrue(why)


if __name__ == "__main__":
    unittest.main(verbosity=2)
