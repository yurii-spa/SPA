#!/usr/bin/env python3
"""Батарея прибора проверки расчёта Paper APY (ADR-1140, критерий §50 CIO).

Каждая проверка — РАЗЛИЧИТЕЛЬ: сцена рвёт РОВНО одно звено, требует СВОЮ причину
и ЗАПРЕЩАЕТ чужую (`assertNotIn`). Форма дыры названа заранее уроками
#1202/#1217/#1285: мутация без различающей сцены выживает, потому что сцена
отвечает одинаково и на верный код, и на мутанта.

ОДНА проверка гоняет ЖИВОЙ прибор на настоящем дереве и требует, чтобы вердикт
пробы совпал с кодом прибора: без неё вся батарея говорила бы только о
заглушках, то есть была бы зелена по построению (урок #1217).

Все даты здесь — ВХОДЫ сцены и сам ПРЕДМЕТ сверки (день приказа сверяется с
датами баров трека и серии ставок). Ни одна проверка не судит о СРОКЕ и не
читает стенных часов, поэтому литеральная дата тут не фитиль, а материал.

# FROZEN-DATE-OK: дата — сам ПРЕДМЕТ сцены (день приказа владельца сверяется с
# датами баров трека); свежести не судит ни одна проверка, стенные часы не
# читаются нигде, поэтому сдвиг календаря вердикт не меняет.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spa_core.analytics import paper_apy_formula_census as pafc  # noqa: E402
from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE = "paper_apy_formula_is_verified"

#: День и ставка приказа. В сцене они ВХОДЫ: другая карточка даёт другой день и
#: другое число, и контроль на это есть ниже.
ORDER_DAY = "2026-08-13"
ORDER_PCT = 6.89

CARD_TEXT = (
    "## Задание\n\n"
    "SPA Daily Report — Day 65 ({day})\n\n"
    "Portfolio: $100,000\n"
    "Paper APY: {pct}% (7-day avg: 5.41%)\n"
    "Risk gate: 9 block event(s) today\n"
)

#: Каноническая дверь сцены — ДОСЛОВНО объявленная форма канона. Если объявление
#: и сцена разойдутся, сцена покраснеет первой, и это верно: канон один.
CANON_DOOR_SRC = (
    "def write_bar(daily_yield, prev_close):\n"
    "    return {\n"
    "        \"apy_today\": round(\n"
    "            (daily_yield * 365.0 / prev_close * 100.0) if prev_close else 0.0, 4),\n"
    "    }\n"
)

SURFACE_SRC = (
    "def render(bar):\n"
    "    # Paper APY\n"
    "    return bar[\"apy_today\"]\n"
)


#: Согласованный контур сцены: канон (`доход * 365 / открытие * 100`) даёт ровно
#: ставку приказа, и та же ставка собирается из показанной аллокации. Числа
#: подобраны ОДИН раз и переиспользуются: сцена, чей контур не сходится, краснела
#: бы по своей вине и ничего не говорила о коде.
CONTOUR_OPEN = 100000.0
CONTOUR_YIELD = 18.8767
CONTOUR_CLOSE = 100018.88
CONTOUR_RATE = 6.8913


def _bar(day, *, published, yield_usd=CONTOUR_YIELD, open_equity=CONTOUR_OPEN,
         close_equity=CONTOUR_CLOSE, positions=None, extra=None):
    bar = {"date": day, "open_equity": open_equity, "close_equity": close_equity,
           "equity": close_equity, "daily_yield_usd": yield_usd,
           "daily_return_pct": round((close_equity / open_equity - 1.0) * 100.0, 6),
           "apy_today": published, "positions": dict(positions or {}),
           "source": "cycle"}
    if extra:
        bar.update(extra)
    return bar


class _Scene:
    """Одноразовое дерево замера. Живое `data/` не трогается ни одной сценой."""

    def __init__(self, tmp):
        self.root = Path(tmp)
        (self.root / "nimbalyst-local" / "tracker").mkdir(parents=True)
        (self.root / "spa_core" / "paper_trading").mkdir(parents=True)
        (self.root / "spa_core" / "reporting").mkdir(parents=True)
        (self.root / "data").mkdir(parents=True)
        self.card(CARD_TEXT.format(day=ORDER_DAY, pct=ORDER_PCT))
        self.canon(CANON_DOOR_SRC)
        self.surface(SURFACE_SRC)
        self.track([_bar(ORDER_DAY, published=ORDER_PCT,
                         positions={"aave_v3": CONTOUR_OPEN})])
        self.series({"aave_v3": [[ORDER_DAY, CONTOUR_RATE]]})

    def card(self, text):
        (self.root / pafc.ORDER_CARD_REL).write_text(text, encoding="utf-8")

    def canon(self, src):
        (self.root / pafc.CANON_DOOR_REL).write_text(src, encoding="utf-8")

    def surface(self, src):
        (self.root / pafc.OWNER_SURFACE_REL).write_text(src, encoding="utf-8")

    def extra_py(self, rel, src):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(src, encoding="utf-8")

    def track(self, bars):
        (self.root / "data" / pafc.TRACK_REL).write_text(
            json.dumps({"daily": bars}, ensure_ascii=False), encoding="utf-8")

    def series(self, series):
        (self.root / "data" / pafc.APY_SERIES_REL).write_text(
            json.dumps({"series": series}, ensure_ascii=False), encoding="utf-8")

    def run(self):
        return pafc.census(str(self.root), data_dir=str(self.root / "data"))


class SceneTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.s = _Scene(self._tmp.name)

    def _axis(self, doc, name):
        for axis in doc["axes"]:
            if axis["axis"] == name:
                return axis
        self.fail("оси " + name + " в отчёте нет: " + str([a["axis"] for a in doc["axes"]]))

    # ── целый контур ────────────────────────────────────────────────────────
    def test_whole_contour_is_verified(self):
        """Целый контур: все пять осей чисты, вердикт `verified`, код 0."""
        doc = self.s.run()
        self.assertEqual(doc["verdict"], "verified", doc["axes"])
        self.assertEqual(pafc.verdict_code(doc), 0)
        self.assertEqual(doc["criterion"], pafc.OWNER_CRITERION)

    # ── ось 1: притязание приказа ───────────────────────────────────────────
    def test_card_without_the_day_line_names_the_day_form_only(self):
        self.s.card("Paper APY: 6.89% и ни строки отчёта\n")
        doc = self.s.run()
        axis = self._axis(doc, "расчёт числа приказа")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("SPA Daily Report", str(doc["claim"]["reason"]))
        self.assertNotIn("Paper APY: N%", str(doc["claim"]["reason"]))
        self.assertEqual(pafc.verdict_code(doc), 2)

    def test_card_without_the_apy_line_names_the_apy_form_only(self):
        self.s.card("SPA Daily Report — Day 65 (" + ORDER_DAY + ")\nи ни одной ставки\n")
        doc = self.s.run()
        self.assertEqual(doc["claim"]["state"], "unmeasured")
        self.assertIn("Paper APY: N%", str(doc["claim"]["reason"]))
        self.assertNotIn("SPA Daily Report", str(doc["claim"]["reason"]))

    def test_another_card_gives_another_day_and_another_number(self):
        """Контроль литерала: день и ставка — ВХОДЫ, а не константы прибора."""
        self.s.card(CARD_TEXT.format(day="2026-09-01", pct=12.5))
        claim = pafc.order_claim((self.s.root / pafc.ORDER_CARD_REL).read_text(encoding="utf-8"))
        self.assertEqual(claim["day"], "2026-09-01")
        self.assertEqual(claim["claimed_pct"], 12.5)

    def test_order_day_absent_from_track_is_unmeasured_not_a_match(self):
        self.s.track([_bar("2026-09-09", published=ORDER_PCT,
                           positions={"aave_v3": CONTOUR_OPEN})])
        doc = self.s.run()
        axis = self._axis(doc, "расчёт числа приказа")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("в треке НЕТ", axis["reason"])
        self.assertNotIn("разрыв", axis["reason"])
        self.assertEqual(pafc.verdict_code(doc), 2)

    def test_published_number_differing_from_the_claim_names_both(self):
        self.s.track([_bar(ORDER_DAY, published=5.4725, yield_usd=15.14,
                           open_equity=100848.31, close_equity=100863.45,
                           positions={"aave_v3": 100000.0},
                           extra={"recovered_from": "self_heal"})])
        self.s.series({"aave_v3": [[ORDER_DAY, 5.4725]]})
        doc = self.s.run()
        axis = self._axis(doc, "расчёт числа приказа")
        self.assertEqual(axis["state"], "diverges")
        self.assertIn("6.89", axis["reason"])
        self.assertIn("5.4725", axis["reason"])
        self.assertIn("self_heal", axis["reason"])
        self.assertEqual(doc["verdict"], "not_verified")
        self.assertEqual(pafc.verdict_code(doc), 1)

    def test_bar_of_the_order_day_without_the_field_is_unmeasured(self):
        bar = _bar(ORDER_DAY, published=ORDER_PCT, positions={"aave_v3": CONTOUR_OPEN})
        bar.pop(pafc.FIELD)
        self.s.track([bar])
        doc = self.s.run()
        axis = self._axis(doc, "расчёт числа приказа")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("не несёт поля", axis["reason"])
        self.assertNotIn("в треке НЕТ", axis["reason"])

    # ── ось 2: дверь формулы ────────────────────────────────────────────────
    def test_second_writer_with_another_expression_is_a_finding(self):
        self.s.extra_py("spa_core/paper_trading/other_writer.py",
                        "def heal(apy_pct):\n"
                        "    return {\"apy_today\": round(float(apy_pct), 4)}\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "many")
        self.assertEqual(len(axis["distinct_formulas"]), 2)
        self.assertIn("other_writer.py", axis["reason"])
        self.assertIn(pafc.CANON_DOOR_REL, axis["reason"])
        self.assertEqual(pafc.verdict_code(doc), 1)

    def test_second_writer_with_the_same_expression_is_not_a_finding(self):
        """Различитель: находка — РАЗНЫЕ выражения, а не второй файл."""
        self.s.extra_py("spa_core/paper_trading/twin_writer.py", CANON_DOOR_SRC)
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "single", axis.get("reason"))
        self.assertEqual(len(axis["doors"]), 2)

    def test_transmitter_is_excluded_with_a_named_reason(self):
        self.s.extra_py("spa_core/paper_trading/copier.py",
                        "def copy(bar):\n"
                        "    return {\"apy_today\": bar.get(\"apy_today\")}\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "single", axis.get("reason"))
        self.assertEqual(len(axis["transmitters"]), 1)
        self.assertIn("передатчик", axis["transmitters"][0]["why"])

    def test_subscript_assignment_counts_as_a_writer(self):
        self.s.extra_py("spa_core/paper_trading/subscript_writer.py",
                        "def put(out, y, cap):\n"
                        "    out[\"apy_today\"] = y / cap * 100.0\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "many")
        self.assertIn("subscript_writer.py", axis["reason"])

    def test_no_writer_at_all_is_unmeasured(self):
        self.s.canon("def write_bar(daily_yield, prev_close):\n    return {}\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("ни одной двери", axis["reason"])
        self.assertNotIn("РАЗНЫМИ", axis["reason"])

    def test_unparseable_source_file_is_unmeasured_not_clean(self):
        self.s.extra_py("spa_core/paper_trading/broken.py", "def f(:\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("broken.py", axis["reason"])
        self.assertIn("SyntaxError", axis["reason"])
        self.assertNotIn("ни одной двери", axis["reason"])

    def test_test_files_are_not_writers(self):
        """Фикстура, набравшая поле руками, писателем продукта не является."""
        self.s.extra_py("spa_core/tests/test_fixture_writer.py",
                        "BAR = {\"apy_today\": 99.0}\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "single", axis.get("reason"))

    def test_one_hop_annotation_does_not_decide_the_verdict(self):
        """Пояснение печатается, но вердикт стои́т на выражении КАК НАПИСАНО."""
        self.s.canon(
            "def write_bar(daily_yield, prev_close):\n"
            "    rate = (daily_yield * 365.0 / prev_close * 100.0) if prev_close else 0.0\n"
            "    return {\"apy_today\": round(rate, 4)}\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "single", axis.get("reason"))
        self.assertEqual(axis["doors"][0]["expr"], "round(rate, 4)")
        self.assertIn("365.0", axis["doors"][0]["one_hop"])
        # Канон при этом НЕ сверяется — он объявлен в написанной форме.
        self.assertEqual(doc["canon"]["state"], "unmeasured")

    def test_self_referential_binding_is_not_expanded_forever(self):
        """`x = f(x)` оставляется на месте: разворот был бы ответом О ПРИБОРЕ."""
        self.s.canon(
            "def write_bar(daily_yield, prev_close, daily):\n"
            "    daily = daily[:-1]\n"
            "    return {\"apy_today\": round(daily_yield * 365.0 / prev_close * 100.0\n"
            "                                 if prev_close else 0.0, 4)}\n")
        doc = self.s.run()
        axis = self._axis(doc, "дверь формулы")
        self.assertEqual(axis["state"], "single", axis.get("reason"))
        self.assertNotIn("[:-1][:-1]", axis["doors"][0]["one_hop"])

    # ── канон формулы ───────────────────────────────────────────────────────
    def test_canon_changed_in_the_tree_is_unmeasured_and_stops_reproduction(self):
        self.s.canon("def write_bar(daily_yield, prev_close):\n"
                     "    return {\"apy_today\": round(daily_yield * 100.0, 4)}\n")
        doc = self.s.run()
        self.assertEqual(doc["canon"]["state"], "unmeasured")
        self.assertIn("не найдена", doc["canon"]["reason"])
        axis = self._axis(doc, "воспроизводимость")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("канон формулы не прочитан", axis["reason"])
        self.assertEqual(pafc.verdict_code(doc), 2)

    def test_canon_door_missing_from_the_tree_is_unmeasured(self):
        (self.s.root / pafc.CANON_DOOR_REL).unlink()
        doc = self.s.run()
        self.assertEqual(doc["canon"]["state"], "unmeasured")
        self.assertIn("не разобрана", doc["canon"]["reason"])
        self.assertNotIn("не найдена", doc["canon"]["reason"])

    # ── ось 3: воспроизводимость ────────────────────────────────────────────
    def test_bar_reproducing_by_another_variant_is_named(self):
        # Число получено делением на ЗАКРЫТИЕ, а не на открытие, и базы РАЗВЕДЕНЫ
        # заведомо шире порога: сцена, где варианты различаются на доли порога,
        # сошлась бы с обоими и не различала бы ничего.
        published = round(CONTOUR_YIELD * 365.0 / 110000.0 * 100.0, 4)
        self.s.track([_bar(ORDER_DAY, published=published, close_equity=110000.0,
                           positions={"aave_v3": CONTOUR_OPEN})])
        self.s.series({"aave_v3": [[ORDER_DAY, published]]})
        doc = self.s.run()
        axis = self._axis(doc, "воспроизводимость")
        self.assertEqual(axis["state"], "diverges")
        self.assertEqual(axis["other_variant"], 1)
        self.assertEqual(axis["none"], 0)
        self.assertIn("gross/close*365", str(axis["by_variant"]))

    def test_bar_reproducing_by_nothing_names_the_residual(self):
        self.s.track([_bar(ORDER_DAY, published=10.115, yield_usd=0.0,
                           close_equity=CONTOUR_OPEN,
                           positions={"aave_v3": CONTOUR_OPEN})])
        self.s.series({"aave_v3": [[ORDER_DAY, 10.115]]})
        doc = self.s.run()
        axis = self._axis(doc, "воспроизводимость")
        self.assertEqual(axis["state"], "diverges")
        self.assertEqual(axis["none"], 1)
        self.assertEqual(axis["worst"][0]["residual_pp"], 10.115)

    def test_bar_without_formula_inputs_is_unmeasured_not_a_miss(self):
        bar = _bar(ORDER_DAY, published=ORDER_PCT, positions={"aave_v3": CONTOUR_OPEN})
        bar.pop("daily_yield_usd")
        bar.pop("daily_return_pct")
        self.s.track([bar])
        doc = self.s.run()
        axis = self._axis(doc, "воспроизводимость")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertEqual(axis["unmeasured_bars"], 1)
        self.assertIn("нет входов формулы", axis["reason"])
        self.assertNotIn("НИ ОДНИМ", axis["reason"])

    def test_track_without_the_field_anywhere_is_unmeasured(self):
        bar = _bar(ORDER_DAY, published=ORDER_PCT, positions={"aave_v3": CONTOUR_OPEN})
        bar.pop(pafc.FIELD)
        self.s.track([bar])
        doc = self.s.run()
        axis = self._axis(doc, "воспроизводимость")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("ни один бар", axis["reason"])

    # ── ось 4: сверка с показанной аллокацией ───────────────────────────────
    def test_missing_rate_leaves_the_bar_unjudged_and_says_so(self):
        self.s.series({})
        doc = self.s.run()
        axis = self._axis(doc, "сверка с аллокацией")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertEqual(axis["uncovered"], 1)
        self.assertEqual(axis["judged"], 0)
        self.assertIn("не покрыто", axis["reason"])
        self.assertEqual(axis["rows"][0]["missing"], ["aave_v3"])

    def test_rate_of_a_neighbouring_day_is_not_borrowed(self):
        """Пропуск серии НЕ интерполируется: сосед — вычисленное, не наблюдённое."""
        self.s.series({"aave_v3": [["2026-08-12", CONTOUR_RATE],
                                   ["2026-08-14", CONTOUR_RATE]]})
        doc = self.s.run()
        axis = self._axis(doc, "сверка с аллокацией")
        self.assertEqual(axis["judged"], 0)
        self.assertEqual(axis["uncovered"], 1)

    def test_published_not_following_from_the_allocation_names_the_cash_term(self):
        self.s.track([_bar(ORDER_DAY, published=6.89, positions={"aave_v3": 80000.0},
                           open_equity=100000.0, close_equity=100010.0)])
        self.s.series({"aave_v3": [[ORDER_DAY, 3.65]]})
        doc = self.s.run()
        axis = self._axis(doc, "сверка с аллокацией")
        self.assertEqual(axis["state"], "diverges")
        self.assertEqual(axis["diverges"], 1)
        self.assertIn("ценой кэша", axis["reason"])
        row = axis["named"]["день приказа"]
        self.assertGreater(row["cash_term_pp"], 0.0)
        self.assertAlmostEqual(row["weighted_on_deployed"], 3.65, places=3)

    def test_cash_in_the_denominator_is_the_named_gap(self):
        """Цена кэша НАЗВАНА и равна разнице двух баз — это и есть ответ §5."""
        self.s.track([_bar(ORDER_DAY, published=2.92, positions={"aave_v3": 80000.0},
                           open_equity=100000.0, close_equity=100000.0)])
        self.s.series({"aave_v3": [[ORDER_DAY, 3.65]]})
        doc = self.s.run()
        axis = self._axis(doc, "сверка с аллокацией")
        self.assertEqual(axis["state"], "reconciles", axis.get("reason"))
        row = axis["named"]["день приказа"]
        self.assertAlmostEqual(row["weighted_on_nav"], 2.92, places=3)
        self.assertAlmostEqual(row["weighted_on_deployed"], 3.65, places=3)
        self.assertAlmostEqual(row["cash_term_pp"], 0.73, places=3)

    # ── ось 0: поверхность владельца ────────────────────────────────────────
    def test_reader_not_mentioning_the_field_is_unmeasured(self):
        self.s.surface("def render(bar):\n    # Paper APY\n    return bar[\"equity\"]\n")
        doc = self.s.run()
        axis = self._axis(doc, "поверхность владельца")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("не упоминает поля", axis["reason"])
        self.assertNotIn("нет подписи", axis["reason"])

    def test_reader_without_the_owner_label_is_unmeasured(self):
        self.s.surface("def render(bar):\n    return bar[\"apy_today\"]\n")
        doc = self.s.run()
        axis = self._axis(doc, "поверхность владельца")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("нет подписи", axis["reason"])
        self.assertNotIn("не упоминает поля", axis["reason"])

    def test_reader_missing_from_the_tree_is_unmeasured(self):
        (self.s.root / pafc.OWNER_SURFACE_REL).unlink()
        doc = self.s.run()
        axis = self._axis(doc, "поверхность владельца")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("не разобран", axis["reason"])

    # ── отказы прибора ──────────────────────────────────────────────────────
    def test_named_tree_that_does_not_exist_refuses(self):
        with self.assertRaises(pafc.Unmeasured) as ctx:
            pafc.census("/private/tmp/нет-такого-дерева-1287")
        self.assertIn("НАЗВАННОЕ дерево", str(ctx.exception))

    def test_card_missing_refuses_with_its_own_reason(self):
        (self.s.root / pafc.ORDER_CARD_REL).unlink()
        with self.assertRaises(pafc.Unmeasured) as ctx:
            self.s.run()
        self.assertIn("карточки приказа нет", str(ctx.exception))
        self.assertNotIn("трека нет", str(ctx.exception))

    def test_track_missing_refuses_with_its_own_reason(self):
        (self.s.root / "data" / pafc.TRACK_REL).unlink()
        with self.assertRaises(pafc.Unmeasured) as ctx:
            self.s.run()
        self.assertIn("трека нет", str(ctx.exception))
        self.assertIn("НЕ «расчёт верен»", str(ctx.exception))

    def test_track_without_a_bar_list_refuses_with_its_own_reason(self):
        (self.s.root / "data" / pafc.TRACK_REL).write_text(
            json.dumps({"summary": {}}), encoding="utf-8")
        with self.assertRaises(pafc.Unmeasured) as ctx:
            self.s.run()
        self.assertIn("не несёт списка баров", str(ctx.exception))

    def test_unreadable_series_is_an_unmeasured_string_not_a_crash(self):
        (self.s.root / "data" / pafc.APY_SERIES_REL).write_text("{не json", encoding="utf-8")
        doc = self.s.run()
        self.assertTrue(doc["apy_series"].startswith("unmeasured"), doc["apy_series"])
        self.assertEqual(self._axis(doc, "сверка с аллокацией")["state"], "unmeasured")

    def test_verdict_code_maps_three_outcomes_and_refuses_the_unknown(self):
        self.assertEqual(pafc.verdict_code({"verdict": "verified"}), 0)
        self.assertEqual(pafc.verdict_code({"verdict": "not_verified"}), 1)
        self.assertEqual(pafc.verdict_code({"verdict": "unmeasured"}), 2)
        self.assertEqual(pafc.verdict_code({"verdict": "что-то новое"}), 2)
        self.assertEqual(pafc.verdict_code({}), 2)

    def test_render_prints_the_tree_and_the_data_dir(self):
        doc = self.s.run()
        text = pafc.render(doc)
        self.assertIn(str(self.s.root), text)
        self.assertIn(pafc.OWNER_CRITERION, text)


class ProbeTests(unittest.TestCase):
    """Проба читает ПРИБОР, а не свою копию его логики."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.s = _Scene(self._tmp.name)

    def test_probe_is_registered_and_declares_its_criterion(self):
        self.assertIn(PROBE, ca.PROBES)
        self.assertEqual(
            ca.probes_by_s50_criterion().get(ca.PAPER_APY_FORMULA_CRITERION),
            [PROBE])

    def test_probe_declares_both_tree_inputs(self):
        self.assertEqual(ca.probe_tree_inputs(PROBE), ("repo_root", "data_dir"))

    def test_probe_refuses_an_argument(self):
        state, why = ca.PROBES[PROBE]("что-нибудь")
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_declared_tree_reaches_the_prober(self):
        """Принять вход и не передать было бы ЛОЖНЫМ объявлением дерева."""
        (self.s.root / pafc.ORDER_CARD_REL).unlink()
        state, why = ca.run_probe(PROBE, repo_root=str(self.s.root),
                                  data_dir=str(self.s.root / "data"))
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn(str(self.s.root), why)

    def test_probe_carries_the_verdict_of_the_whole_contour(self):
        state, why = ca.run_probe(PROBE, repo_root=str(self.s.root),
                                  data_dir=str(self.s.root / "data"))
        self.assertEqual(state, ca.SATISFIED, why)
        self.assertIn("по всем пяти осям", why)

    def test_probe_carries_a_finding_of_the_prober(self):
        self.s.extra_py("spa_core/paper_trading/other_writer.py",
                        "def heal(apy_pct):\n"
                        "    return {\"apy_today\": round(float(apy_pct), 4)}\n")
        state, why = ca.run_probe(PROBE, repo_root=str(self.s.root),
                                  data_dir=str(self.s.root / "data"))
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("other_writer.py", why)

    def _with_stub(self, stub):
        sys.modules[ca.PAPER_APY_FORMULA_MODULE] = stub
        self.addCleanup(lambda: sys.modules.pop(ca.PAPER_APY_FORMULA_MODULE, None))
        self.addCleanup(
            lambda: sys.modules.__setitem__(ca.PAPER_APY_FORMULA_MODULE, pafc))

    def test_probe_reads_the_prober_code_not_its_own_copy(self):
        """Подмена ПАКЕТНОГО модуля доходит до пробы — значит она его и читает."""
        class _Stub:
            @staticmethod
            def census(**kw):
                return {"criterion": ca.PAPER_APY_FORMULA_CRITERION, "axes": [],
                        "field": "x", "bars": 0, "data_dir": "/stub"}

            @staticmethod
            def verdict_code(doc):
                return 0
        self._with_stub(_Stub)
        state, why = ca.run_probe(PROBE, repo_root="/stub", data_dir="/stub")
        self.assertEqual(state, ca.SATISFIED, why)
        self.assertIn("/stub", why)

    def test_probe_refuses_a_prober_that_measures_another_subject(self):
        class _Stub:
            @staticmethod
            def census(**kw):
                return {"criterion": "Разобраны 9 risk_policy_blocks.", "axes": []}

            @staticmethod
            def verdict_code(doc):
                return 0
        self._with_stub(_Stub)
        state, why = ca.run_probe(PROBE)
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("привязка не сходится", why)

    def test_probe_refuses_a_prober_without_the_verdict_door(self):
        """У `unmeasured` здесь ДВЕ дороги, и сцена требует ПРАВИЛЬНУЮ.

        Сними проверку дверей — и проба дойдёт до `census.verdict_code(doc)`,
        получит `AttributeError`, чьё сообщение НЕСЁТ ИМЯ ДВЕРИ САМО. Сцена,
        довольная подстрокой `verdict_code`, зелена при снятой проверке: ровно
        это и показала выжившая мутация первого прогона. Поэтому проверяется
        причина ОТКАЗА и ЗАПРЕЩАЕТСЯ причина ПАДЕНИЯ.
        """
        class _Stub:
            @staticmethod
            def census(**kw):
                return {"criterion": ca.PAPER_APY_FORMULA_CRITERION, "axes": []}
        self._with_stub(_Stub)
        state, why = ca.run_probe(PROBE)
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("не несёт двери", why)
        self.assertIn("вердикта взять неоткуда", why)
        self.assertNotIn("упала", why)
        self.assertNotIn("AttributeError", why)

    def test_probe_refuses_a_prober_without_the_census_door(self):
        """Обратная половина той же пары: пропала ПЕРВАЯ дверь, не вторая."""
        class _Stub:
            @staticmethod
            def verdict_code(doc):
                return 0
        self._with_stub(_Stub)
        state, why = ca.run_probe(PROBE)
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("не несёт двери", why)
        self.assertIn("census", why)
        self.assertNotIn("упал", why)

    def test_probe_refuses_an_unknown_verdict_code(self):
        class _Stub:
            @staticmethod
            def census(**kw):
                return {"criterion": ca.PAPER_APY_FORMULA_CRITERION, "axes": [],
                        "field": "x", "bars": 0, "data_dir": "/stub"}

            @staticmethod
            def verdict_code(doc):
                return 77
        self._with_stub(_Stub)
        state, why = ca.run_probe(PROBE)
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("77", why)

    def test_probe_refuses_a_prober_that_returns_not_a_report(self):
        class _Stub:
            @staticmethod
            def census(**kw):
                return ["не отчёт"]

            @staticmethod
            def verdict_code(doc):
                return 0
        self._with_stub(_Stub)
        state, why = ca.run_probe(PROBE)
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("а не отчёт", why)

    def test_probe_refuses_a_prober_that_falls(self):
        class _Stub:
            @staticmethod
            def census(**kw):
                raise RuntimeError("прибор упал")

            @staticmethod
            def verdict_code(doc):
                return 0
        self._with_stub(_Stub)
        state, why = ca.run_probe(PROBE)
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("прибор упал", why)


class LiveProberTest(unittest.TestCase):
    """ОДИН прогон на НАСТОЯЩЕМ приборе и настоящем дереве.

    Без него вся батарея говорила бы только о заглушках и была бы зелена по
    построению (урок #1217). Вердикт здесь НЕ закрепляется — он зависит от того,
    что лежит в дереве; закрепляется СОВПАДЕНИЕ вердикта пробы с кодом прибора.
    """

    def test_live_prober_and_probe_agree(self):
        doc = pafc.census(str(ROOT), data_dir=str(ROOT / "data"))
        self.assertEqual(doc["criterion"], pafc.OWNER_CRITERION)
        code = pafc.verdict_code(doc)
        self.assertIn(code, (0, 1, 2))
        state, why = ca.run_probe(PROBE, repo_root=str(ROOT),
                                  data_dir=str(ROOT / "data"))
        expected = {0: ca.SATISFIED, 1: ca.NOT_SATISFIED, 2: ca.UNMEASURED}[code]
        self.assertEqual(state, expected, why)

    def test_live_tree_declares_the_owner_surface_and_the_canon(self):
        """Претензии прибора о ЖИВОМ дереве: поле владельца и канон формулы."""
        doc = pafc.census(str(ROOT), data_dir=str(ROOT / "data"))
        axes = {a["axis"]: a for a in doc["axes"]}
        self.assertEqual(axes["поверхность владельца"]["state"], "measured",
                         axes["поверхность владельца"].get("reason"))
        self.assertEqual(doc["canon"]["state"], "measured",
                         doc["canon"].get("reason"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
