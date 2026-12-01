"""Батарея ADR-1160 — локальность улики точной оси §34 и её население.

Предмет: заказ G1119 п. 4 приказа «Portfolio CIO» назвал класс «вердикт верен, улика
ЧУЖАЯ» и честно сказал, что население его НЕ ИЗМЕРЕНО. Здесь закреплены ОБА чтения —
локальность вхождений и локальность ПЕЧАТАЕМОЙ улики, — и у каждых ворот есть обратная
половина.

Почему сцены синтетические. Ворота «улика только в ЧУЖОЙ строке» на живом отчёте
достижимы лишь при настоящем каталоге трека, которого из worktree нет ПО ПОСТРОЕНИЮ, —
ровно дыра покрытия из урока G1119 п. 5. Поэтому и текст отчёта, и его сборщик здесь
ВХОДЫ: авария воспроизводится синтетической выдачей, а не ожиданием живого окружения.

Литеральных дат в файле нет намеренно: момент сборки — вход, который синтетический
читатель не сверяет ни с чем, поэтому закреплять его нечем и не нужно.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

from spa_core.analytics import daily_report_census as drc

REPO = Path(__file__).resolve().parents[2]


def _load_prober():
    path = REPO / "scripts" / "reach_evidence_locality_census.py"
    spec = importlib.util.spec_from_file_location("reach_evidence_locality_census", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Авария #1306 ДОСЛОВНО: у своего ярлыка число есть, а печаталась чужая улика ──
INCIDENT = ("• Switching cost: 36,00 $\n"
            "• Break-even: 1 613,26 дн\n"
            "• Reason: gain_below_band:0.008pp<0.500pp · payback_too_long:1613.3d")
#: Та же авария БЕЗ своей строки — улика остаётся ровно одна, и она ЧУЖАЯ.
INCIDENT_FOREIGN_ONLY = ("• Decision: HOLD\n"
                         "• Reason: payback_too_long:1613.3d")


def _old_verdict(value, value_kind, text) -> bool:
    """Вердикт точной оси ДО правки — независимое объявление той же меры.

    Нужен как мерка: правка ADR-1160 меняет ВЫБОР печатаемой улики, и утверждение
    «вердикт не изменился ни в одном случае» обязано проверяться, а не заявляться.
    """
    return any(f in text for f in drc.renderings(value, value_kind))


class EvidenceSitesGates(unittest.TestCase):
    """Каждые ворота `evidence_sites` — и обратная половина к ним."""

    def test_report_not_built_is_unmeasured(self):
        got = drc.evidence_sites(1613.26, "days", "Break-even", None)
        self.assertEqual(got["locality"], drc.EVIDENCE_UNMEASURED)
        self.assertIn("не собран", got["reason"])

    def test_no_precise_render_is_unmeasured_not_absent(self):
        """36,00 несёт две значащие цифры — точная ось вердикта не выносила вовсе."""
        got = drc.evidence_sites(36.0, "money", "Switching cost", INCIDENT)
        self.assertEqual(got["locality"], drc.EVIDENCE_UNMEASURED)
        self.assertIn("НЕ точная ось", got["reason"])

    def test_unnamed_label_is_unmeasured(self):
        got = drc.evidence_sites(1613.26, "days", None, INCIDENT)
        self.assertEqual(got["locality"], drc.EVIDENCE_UNMEASURED)
        self.assertIn("ярлык пункта не назван", got["reason"])

    def test_label_absent_from_text_is_unmeasured(self):
        got = drc.evidence_sites(1613.26, "days", "Break-even", INCIDENT_FOREIGN_ONLY)
        self.assertEqual(got["locality"], drc.EVIDENCE_UNMEASURED)
        self.assertIn("НЕТ", got["reason"])

    def test_render_nowhere_in_text_is_unmeasured(self):
        """Ярлык есть, рендеров нет — вердикта «доходит» точная ось не выносила."""
        got = drc.evidence_sites(1613.26, "days", "Break-even", "• Break-even: нет данных")
        self.assertEqual(got["locality"], drc.EVIDENCE_UNMEASURED)
        self.assertIn("не найден", got["reason"])

    def test_evidence_at_own_label_is_own(self):
        got = drc.evidence_sites(1613.26, "days", "Break-even", INCIDENT)
        self.assertEqual(got["locality"], drc.EVIDENCE_OWN)
        self.assertIn("1 613,26", got["reason"])

    def test_evidence_only_in_a_foreign_line_is_foreign(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ класса: ярлык в тексте есть, числа у него нет."""
        text = INCIDENT_FOREIGN_ONLY + "\n• Break-even: нет данных"
        got = drc.evidence_sites(1613.26, "days", "Break-even", text)
        self.assertEqual(got["locality"], drc.EVIDENCE_FOREIGN)
        self.assertIn("улика ЧУЖАЯ", got["reason"])

    def test_own_evidence_that_is_a_prefix_is_named_partial(self):
        """Напечатано ТОЧНЕЕ, чем любой рендер меры: «1613.26» стои́т внутри
        «1613.2612», то есть улика в своей строке и при этом ПРЕФИКС чужого числа.
        Вердикт при этом верен — на напечатанной точности число то же."""
        got = drc.evidence_sites(1613.26, "days", "Break-even",
                                 "• Break-even: 1613.2612 дн")
        self.assertEqual(got["locality"], drc.EVIDENCE_OWN)
        self.assertEqual(got["token_fit"], "partial")
        self.assertIn("ПРЕФИКС", got["reason"])

    def test_token_fit_is_read_off_the_OWN_occurrences_not_the_foreign_ones(self):
        """РАЗЛИЧАЮЩАЯ сцена: своя улика ПРЕФИКС, чужая — ЦЕЛЬНАЯ.

        Мутация «carry = sites» (посадка считается по ВСЕМ вхождениям) выживала, пока
        своя и чужая посадка совпадали: `token_fit` берётся как `any(...)`, поэтому
        «своя whole + чужая partial» даёт один и тот же ответ в обе стороны. Различает
        только ОБРАТНОЕ сочетание — и оно же есть настоящий вопрос: посадка обязана
        отвечать о той улике, которой вынесен вердикт, а не о первой найденной.
        """
        text = ("• Current expected net APY: 3,825 пп\n"
                "• Reason: spread 3,82")
        ev = drc.evidence_sites(3.82, "rate", "Current expected net APY", text)
        self.assertEqual(ev["locality"], drc.EVIDENCE_OWN, ev)
        self.assertEqual(ev["token_fit"], "partial",
                         "посадка прочитана по ЧУЖОМУ вхождению: там «3,82» — цельный "
                         "токен, а у своего ярлыка это префикс «3,825»")

    def test_own_whole_token_evidence_is_named_whole(self):
        got = drc.evidence_sites(1613.26, "days", "Break-even", INCIDENT)
        self.assertEqual(got["token_fit"], "whole")

    def test_word_value_has_no_token_fit_axis(self):
        """К словесному значению посадка в числовой токен не применима — и это None,
        а не «partial»: выдуманный ответ хуже честного «вопрос не о том»."""
        got = drc.evidence_sites("HOLD", "word", "Decision", "• Decision: HOLD")
        self.assertEqual(got["locality"], drc.EVIDENCE_OWN)
        self.assertIsNone(got["token_fit"])

    def test_sites_are_enumerated_not_summarised(self):
        got = drc.evidence_sites(1613.26, "days", "Break-even", INCIDENT)
        self.assertTrue(got["sites"])
        self.assertTrue(all({"line", "render", "at_label", "token", "whole_token"} <= set(s)
                            for s in got["sites"]))


class ReportedEvidenceIsTheOwnersOwn(unittest.TestCase):
    """Печатаемая улика выбирается у СВОЕГО ярлыка — и вердикт от этого не зависит."""

    def test_the_incident_now_prints_the_number_the_owner_reads(self):
        ev = drc.reach_evidence(1613.26, "days", INCIDENT, "Break-even")
        self.assertIs(ev["reach"], True)
        self.assertEqual(ev["token"], "1 613,26")
        self.assertEqual(ev["reported_locality"], drc.EVIDENCE_OWN)
        self.assertEqual(ev["reported_token_fit"], "whole")

    def test_without_an_own_line_the_reported_evidence_stays_foreign(self):
        """Обратная половина: своей улики нет — мера ОБЯЗАНА сказать «чужая», а не
        подставить ближайшую и объявить её своей."""
        text = INCIDENT_FOREIGN_ONLY + "\n• Break-even: нет данных"
        ev = drc.reach_evidence(1613.26, "days", text, "Break-even")
        self.assertIs(ev["reach"], True)
        self.assertEqual(ev["reported_locality"], drc.EVIDENCE_FOREIGN)

    def test_verdict_is_unchanged_on_every_scene(self):
        scenes = [
            (1613.26, "days", INCIDENT, "Break-even"),
            (1613.26, "days", INCIDENT_FOREIGN_ONLY, "Break-even"),
            (1613.26, "days", "• Break-even: нет данных", "Break-even"),
            (3.82467, "rate", "• Current expected net APY: 3,825 пп", "Current expected net APY"),
            (36.0, "money", INCIDENT, "Switching cost"),
            ("HOLD", "word", "• Decision: HOLD", "Decision"),
            ("HOLD", "word", "• Decision: KEEP", "Decision"),
        ]
        for value, kind, text, label in scenes:
            with self.subTest(value=value, label=label):
                ev = drc.reach_evidence(value, kind, text, label)
                if ev["how"] != "precise":
                    continue                      # вердикт выносила другая ось
                self.assertIs(ev["reach"], _old_verdict(value, kind, text))

    def test_reason_names_the_very_token_that_is_printed(self):
        """Причина и напечатанный токен обязаны совпадать: разойдись они — читателя
        снова отсылают не туда, только на шаг короче."""
        ev = drc.reach_evidence(1613.26, "days", INCIDENT, "Break-even")
        self.assertIn(ev["token"], ev["locality_reason"])

    def test_value_reaches_still_agrees_with_the_single_door(self):
        for args in ((1613.26, "days", INCIDENT, "Break-even"),
                     (1613.26, "days", INCIDENT_FOREIGN_ONLY, "Break-even"),
                     (36.0, "money", INCIDENT, "Switching cost")):
            with self.subTest(args=args):
                self.assertIs(drc.value_reaches(*args), drc.reach_evidence(*args)["reach"])


class CompositeLocalityErrsTowardTheFinding(unittest.TestCase):
    def test_one_foreign_part_makes_the_composite_foreign(self):
        text = ("• Target allocation: aave_v3 1 234,00 $\n"
                "• Reason: cost 5 678,00 $")
        ev = drc.reach_evidence({"aave_v3": 1234.0, "compound_v3": 5678.0}, "allocation",
                               text, "Target allocation")
        self.assertEqual(ev["locality"], drc.EVIDENCE_FOREIGN)

    def test_all_own_parts_make_the_composite_own(self):
        text = "• Target allocation: aave_v3 1 234,00 $ · compound_v3 5 678,00 $"
        ev = drc.reach_evidence({"aave_v3": 1234.0, "compound_v3": 5678.0}, "allocation",
                               text, "Target allocation")
        self.assertEqual(ev["locality"], drc.EVIDENCE_OWN)

    def test_legs_verdict_is_unchanged_by_keeping_the_parts(self):
        """Прежде слагаемые ног вычислялись в коротком замыкании и пропадали. Вердикт
        обязан остаться тем же в ОБЕ стороны — и когда протокол в тексте есть, и когда
        его нет."""
        legs = [{"protocol": "aave_v3", "delta_usd": -1234.0},
                {"protocol": "compound_v3", "delta_usd": 5678.0}]
        full = "• Recommended: aave_v3 1 234,00 $ → compound_v3 5 678,00 $"
        self.assertIs(drc.reach_evidence(legs, "legs", full, "Recommended")["reach"], True)
        half = "• Recommended: aave_v3 1 234,00 $ → 5 678,00 $"
        self.assertIs(drc.reach_evidence(legs, "legs", half, "Recommended")["reach"], False)

    def test_legs_locality_is_derived_from_the_real_parts(self):
        """РАЗЛИЧАЮЩАЯ сцена к предыдущей: «вердикт не изменился» выполняется и когда
        слагаемых НЕТ ВОВСЕ.

        Мутация «parts = []» (слагаемые снова теряются в коротком замыкании) ВЫЖИВАЛА:
        вердикт она не трогает ПО ПОСТРОЕНИЮ — он считается отдельным перечнем `hits`, —
        а проверять было нечего, потому что ни одна сцена не спрашивала локальность ног.
        Поэтому здесь судится РОД улики и НАЗВАННОЕ ЧИСЛО слагаемых: при потерянных
        слагаемых род схлопывается в `unmeasured`, а в причине стои́т «слагаемых 0».
        """
        legs = [{"protocol": "aave_v3", "delta_usd": -1234.0},
                {"protocol": "compound_v3", "delta_usd": 5678.0}]
        full = "• Recommended: aave_v3 1 234,00 $ → compound_v3 5 678,00 $"
        ev = drc.reach_evidence(legs, "legs", full, "Recommended")
        self.assertEqual(ev["locality"], drc.EVIDENCE_OWN, ev)
        self.assertIn("слагаемых 2", ev["locality_reason"],
                      "число слагаемых НЕ НАЗВАНО либо назван ноль — локальность ног "
                      "посчитана по пустому перечню, то есть ни по чему")

    def test_a_foreign_leg_makes_the_legs_locality_foreign(self):
        """Обратная половина той же сцены: улика ноги в ЧУЖОЙ строке красит составное."""
        legs = [{"protocol": "aave_v3", "delta_usd": 1234.0}]
        foreign = ("• Recommended: aave_v3 переложить\n"
                   "• Reason: leg_size_cap:1234.00usd")
        ev = drc.reach_evidence(legs, "legs", foreign, "Recommended")
        self.assertEqual(ev["locality"], drc.EVIDENCE_FOREIGN, ev)
        self.assertIn("слагаемых 1", ev["locality_reason"])


class ProberAnswersAboutThePopulation(unittest.TestCase):
    """Прибор переписи: своей копии разбора у него нет, а ворота достижимы синтетикой."""

    @staticmethod
    def _data_dir(tmp: str, record: dict) -> str:
        d = Path(tmp) / "data"
        d.mkdir(parents=True, exist_ok=True)
        (d / drc.RECORD_REL).write_text(json.dumps(record, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
        return str(d)

    @staticmethod
    def _reader(text: str):
        return lambda data_dir, now: (text, None, {}, None)

    def test_prober_imports_the_writers_door_and_has_no_copy(self):
        mod = _load_prober()
        src = (REPO / "scripts" / "reach_evidence_locality_census.py").read_text(encoding="utf-8")
        self.assertIn("daily_report_census", src)
        for owned in ("_NUMBER_TOKEN_RE =", "def renderings(", "def evidence_sites("):
            self.assertNotIn(owned, src, f"прибор завёл свою копию двери: {owned}")
        self.assertTrue(hasattr(mod, "measure"))

    def test_foreign_evidence_is_found_without_any_live_tree(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: класс находится на синтетической выдаче."""
        mod = _load_prober()
        with tempfile.TemporaryDirectory() as tmp:
            data = self._data_dir(tmp, {"payback_days": 1613.26, "verdict": "HOLD"})
            text = "• Break-even: нет данных\n• Reason: payback_too_long:1613.3d"
            doc = mod.measure(data, dt.datetime.now(dt.timezone.utc), self._reader(text))
        self.assertTrue(doc["measured"])
        self.assertIn("Break-even", doc["foreign"])
        self.assertEqual(doc["lower_bound"], 1)

    def test_surface_counts_only_items_that_got_a_reach_verdict(self):
        """РАЗЛИЧАЮЩАЯ сцена к мутации «поверхность раздута».

        Перепись отвечает о классе «вердикт ВЕРЕН, улика чужая», поэтому пункт, которому
        вердикта «доходит» никто не выносил, в поверхность входить не вправе: иначе его
        неизмеримая локальность раздувает ВЕРХНЮЮ границу вилки, то есть неизвестное
        начинает выглядеть находкой. Сцена подаёт запись с ДВУМЯ полями, из которых
        второе в тексте отчёта не напечатано ни одним рендером.
        """
        mod = _load_prober()
        with tempfile.TemporaryDirectory() as tmp:
            data = self._data_dir(tmp, {"payback_days": 1613.26, "cost_usd": 4321.0,
                                        "verdict": "HOLD"})
            text = "• Break-even: 1 613,26 дн\n• Decision: HOLD"
            doc = mod.measure(data, dt.datetime.now(dt.timezone.utc), self._reader(text))
        self.assertTrue(doc["measured"])
        self.assertEqual(doc["surface"], 2,
                         f"в поверхность вошли пункты без вердикта «доходит»: {doc['rows']}")
        self.assertEqual(doc["upper_bound"], 0,
                         "верхняя граница вилки раздута пунктами, о которых вопрос "
                         "локальности не задавался вовсе")

    def test_own_evidence_is_not_counted_as_foreign(self):
        """Обратная половина того же: своя улика — НЕ находка."""
        mod = _load_prober()
        with tempfile.TemporaryDirectory() as tmp:
            data = self._data_dir(tmp, {"payback_days": 1613.26, "verdict": "HOLD"})
            doc = mod.measure(data, dt.datetime.now(dt.timezone.utc), self._reader(INCIDENT))
        self.assertEqual(doc["foreign"], [])
        self.assertIn("Break-even", doc["own"])

    def test_report_not_built_is_unmeasured_not_empty(self):
        mod = _load_prober()
        with tempfile.TemporaryDirectory() as tmp:
            data = self._data_dir(tmp, {"payback_days": 1613.26})
            doc = mod.measure(data, dt.datetime.now(dt.timezone.utc),
                              lambda d, n: (None, None, None, "сборщик не импортирован"))
        self.assertFalse(doc["measured"])
        self.assertIn("не собран", doc["reason"])

    def test_a_falling_reader_is_unmeasured_not_a_finding(self):
        mod = _load_prober()

        def boom(data_dir, now):
            raise RuntimeError("дверь закрыта")

        with tempfile.TemporaryDirectory() as tmp:
            data = self._data_dir(tmp, {"payback_days": 1613.26})
            doc = mod.measure(data, dt.datetime.now(dt.timezone.utc), boom)
        self.assertFalse(doc["measured"])
        self.assertIn("RuntimeError", doc["reason"])

    def test_unmeasured_is_not_hidden_inside_the_fork(self):
        """Вилка обязана называть верхнюю границу: НЕ ИЗМЕРЕНО нулём не считается."""
        mod = _load_prober()
        with tempfile.TemporaryDirectory() as tmp:
            data = self._data_dir(tmp, {"payback_days": 1613.26, "cost_usd": 36.0})
            doc = mod.measure(data, dt.datetime.now(dt.timezone.utc), self._reader(INCIDENT))
        self.assertGreaterEqual(doc["upper_bound"], doc["lower_bound"])
        self.assertEqual(doc["upper_bound"], doc["lower_bound"] + len(doc["unmeasured"]))

    def test_now_is_an_input_and_a_broken_one_refuses(self):
        mod = _load_prober()
        self.assertIsNone(mod.parse_now(None))
        got = mod.parse_now("2026-01-02T03:04:05Z")
        self.assertEqual(got.tzinfo, dt.timezone.utc)   # FROZEN-DATE-OK: разбор — предмет
        for bad in ("", "   ", "позавчера"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    mod.parse_now(bad)

    def test_exit_codes_tell_the_three_outcomes_apart(self):
        mod = _load_prober()
        with tempfile.TemporaryDirectory() as tmp:
            data = self._data_dir(tmp, {"payback_days": 1613.26})
            self.assertEqual(mod.main(["--data-dir", os.path.join(tmp, "нет-такого")]),
                             mod.UNMEASURED_RC)
            self.assertEqual(mod.main(["--data-dir", data, "--now", "вчера"]),
                             mod.UNMEASURED_RC)
            saved = mod.measure
            try:
                mod.measure = lambda *a, **k: {"measured": False, "reason": "нечем"}
                self.assertEqual(mod.main(["--data-dir", data]), mod.UNMEASURED_RC)
                mod.measure = lambda *a, **k: {
                    "measured": True, "data_dir": data, "measured_at": "—", "surface": 1,
                    "rows": [], "own": ["x"], "foreign": [], "unmeasured": [],
                    "partial_token_fit": [], "reported_foreign": [],
                    "reported_unmeasured": [], "reported_partial": [],
                    "lower_bound": 0, "upper_bound": 0,
                    "reported_lower_bound": 0, "reported_upper_bound": 0}
                self.assertEqual(mod.main(["--data-dir", data]), mod.OK)
                mod.measure = lambda *a, **k: {
                    "measured": True, "data_dir": data, "measured_at": "—", "surface": 1,
                    "rows": [], "own": [], "foreign": ["Break-even"], "unmeasured": [],
                    "partial_token_fit": [], "reported_foreign": ["Break-even"],
                    "reported_unmeasured": [], "reported_partial": [],
                    "lower_bound": 1, "upper_bound": 1,
                    "reported_lower_bound": 1, "reported_upper_bound": 1}
                self.assertEqual(mod.main(["--data-dir", data]), mod.FINDINGS)
            finally:
                mod.measure = saved


class ProbeIsRegisteredAndDiscriminates(unittest.TestCase):
    """Проба приёмки `owner_report_evidence_locality_population_named`.

    Она же — ПРОВОДКА переписи: храповик сирот (`test_unwired_scripts_ratchet`) краснел
    именем `reach_evidence_locality_census`, и ввоз прибора пробой есть его вызывающий.
    Поэтому проверяется не только вердикт, но и сам ввоз: пропади он — скрипт снова
    остался бы без читателя внутри цикла, а храповик покраснел бы ПОСЛЕ доставки.

    Каждое звено рвётся ПООДИНОЧКЕ, и мерка — СМЕНА вердикта, а не его текст: `satisfied`
    на целом контуре против `not_satisfied`/`unmeasured` с НАЗВАННЫМ звеном на порванном.
    """

    @staticmethod
    def _probes():
        from spa_core.monitoring import card_acceptance as ca
        return ca

    def _ask(self, root=None, data_dir=None, arg=None):
        ca = self._probes()
        return ca.PROBES["owner_report_evidence_locality_population_named"](
            arg, repo_root=str(root or REPO), data_dir=data_dir)

    @staticmethod
    def _tree_with(tmp: str, census_src: str | None = None,
                   measure_src: str | None = None) -> Path:
        """Одноразовое дерево из ДВУХ файлов, которые проба ввозит ПО ПУТИ.

        Ввоз по пути (класс ADR-1127) — единственное, что делает такую сцену возможной:
        ввоз по имени отдал бы пробе модуль из `sys.modules`, то есть ЧУЖОЕ дерево, и
        порванное звено осталось бы незамеченным.
        """
        root = Path(tmp) / "tree"
        (root / "spa_core" / "analytics").mkdir(parents=True, exist_ok=True)
        (root / "scripts").mkdir(parents=True, exist_ok=True)
        src = REPO / "spa_core" / "analytics" / "daily_report_census.py"
        dst = root / "spa_core" / "analytics" / "daily_report_census.py"
        dst.write_text(measure_src if measure_src is not None
                       else src.read_text(encoding="utf-8"), encoding="utf-8")
        if census_src != "":
            cen = REPO / "scripts" / "reach_evidence_locality_census.py"
            (root / "scripts" / "reach_evidence_locality_census.py").write_text(
                census_src if census_src is not None else cen.read_text(encoding="utf-8"),
                encoding="utf-8")
        return root

    def test_the_probe_is_in_the_registry(self):
        self.assertIn("owner_report_evidence_locality_population_named",
                      self._probes().PROBES)

    def test_whole_contour_on_the_live_report_is_satisfied(self):
        ca = self._probes()
        status, why = self._ask(data_dir=os.path.join(str(REPO), "data"))
        # Каталог worktree живого трека не несёт — тогда честный исход `unmeasured`
        # с НАЗВАННОЙ причиной, и это НЕ провал контура (инв. #17).
        self.assertIn(status, (ca.SATISFIED, ca.UNMEASURED), why)
        if status == ca.SATISFIED:
            self.assertIn("ось «б»", why)
            self.assertIn("вилка", why, "вилка оси «а» не НАЗВАНА — неизвестное выдано за ноль")

    def test_an_argument_is_refused_not_ignored(self):
        ca = self._probes()
        status, why = self._ask(arg="какой-нибудь/файл.md")
        self.assertEqual(status, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_a_tree_without_the_prober_is_unmeasured_not_green(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ проводки: нет переписи — нет и зелёного вердикта."""
        ca = self._probes()
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with(tmp, census_src="")
            status, why = self._ask(root=root)
        self.assertEqual(status, ca.UNMEASURED)
        self.assertIn("перепись класса", why)

    def test_a_measure_without_the_locality_door_is_unmeasured(self):
        ca = self._probes()
        src = (REPO / "spa_core" / "analytics" / "daily_report_census.py").read_text(
            encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with(tmp, measure_src=src.replace("def evidence_sites(",
                                                                "def _gone_evidence_sites("))
            status, why = self._ask(root=root)
        self.assertEqual(status, ca.UNMEASURED)
        self.assertIn("evidence_sites", why)

    def test_reverting_the_printing_fix_turns_the_probe_red(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ предмета ADR-1160 — авария воспроизведена в дереве.

        Снимается РОВНО выбор улики у своего ярлыка (три строки правки), всё остальное
        остаётся на месте: вердикт доходимости при этом не меняется ни у одного пункта,
        а печатаемая улика у `Break-even` снова становится ЧУЖОЙ. Проба обязана это
        назвать — иначе она зелена на той самой аварии, ради которой написана.
        """
        ca = self._probes()
        src = (REPO / "spa_core" / "analytics" / "daily_report_census.py").read_text(
            encoding="utf-8")
        anchor = "        if own_renders:\n            hit = max((f for f in forms if f in own_renders), key=len)\n"
        self.assertEqual(src.count(anchor), 1, "якорь правки печати не УНИКАЛЕН — сцена мерила бы не то")
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with(tmp, measure_src=src.replace(anchor, "        if False:\n            pass\n", 1))
            status, why = self._ask(root=root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("ось «б»", why)

    def test_a_blind_locality_door_turns_the_probe_red(self):
        """Обратная половина: ось, отвечающая «своя» ВСЕГДА, зелёной быть не вправе."""
        ca = self._probes()
        src = (REPO / "spa_core" / "analytics" / "daily_report_census.py").read_text(
            encoding="utf-8")
        anchor = '    own = [s for s in sites if s["at_label"]]\n'
        self.assertEqual(src.count(anchor), 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with(tmp, measure_src=src.replace(anchor, "    own = list(sites)\n", 1))
            status, why = self._ask(root=root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("ОДИН ответ", why)

    @staticmethod
    def _harvest(**over):
        """Добыча замера — ВХОД двери вердикта, а не живой каталог трека.

        Ровно это и делает ворота достижимыми: на настоящем отчёте ветки «чужая улика» и
        «поверхность пуста» из worktree недостижимы ПО ПОСТРОЕНИЮ, и прибор мутаций их не
        видел бы (урок G1119 п. 5, повторённый на МОЕЙ же пробе: три мутации выжили
        именно здесь).
        """
        doc = {"measured": True, "surface": 1, "own": ["Break-even"], "foreign": [],
               "unmeasured": [], "lower_bound": 0, "upper_bound": 0,
               "reported_foreign": [], "reported_unmeasured": [],
               "reported_lower_bound": 0, "reported_upper_bound": 0}
        doc.update(over)
        return doc

    def test_live_door_is_satisfied_only_when_no_printed_evidence_is_foreign(self):
        ca = self._probes()
        st, why = ca._evidence_locality_live_verdict(self._harvest(), "/d", named=True)
        self.assertEqual(st, ca.SATISFIED, why)
        self.assertIn("НАЗВАН входом", why, "выбор каталога НЕ НАПЕЧАТАН")
        self.assertIn("вилка", why, "вилка оси «а» НЕ НАЗВАНА — неизвестное выдано за ноль")

    def test_live_door_names_a_foreign_printed_evidence(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ ветки, которой авария #1306 и была."""
        ca = self._probes()
        st, why = ca._evidence_locality_live_verdict(
            self._harvest(own=[], reported_foreign=["Break-even"],
                          reported_lower_bound=1, reported_upper_bound=1),
            "/d", named=True)
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ПЕЧАТАЕТ чужую улику", why)
        self.assertIn("Break-even", why)

    def test_live_door_names_a_foreign_axis_a_separately(self):
        """Ось «а» — ДРУГОЕ утверждение, и у неё своя ветка со своей причиной."""
        ca = self._probes()
        st, why = ca._evidence_locality_live_verdict(
            self._harvest(own=[], foreign=["Break-even"], lower_bound=1, upper_bound=1),
            "/d", named=True)
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("нет НИ ОДНОГО рендера", why)

    def test_live_door_tells_an_empty_surface_from_a_clean_run(self):
        """«Поверхность пуста» — НЕ ИЗМЕРЕНО, а не ноль находок (инв. #17)."""
        ca = self._probes()
        st, why = ca._evidence_locality_live_verdict(self._harvest(surface=0, own=[]),
                                                     "/d", named=False)
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("поверхность ПУСТА", why)
        self.assertIn("УМОЛЧАНИЕ", why, "выбор каталога НЕ НАПЕЧАТАН")

    def test_live_door_tells_an_unmeasured_run_from_a_clean_one(self):
        ca = self._probes()
        st, why = ca._evidence_locality_live_verdict(
            {"measured": False, "reason": "отчёт не собран"}, "/d", named=True)
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("отчёт не собран", why)

    def test_only_the_unbuilt_half_of_the_synthetic_question_is_broken(self):
        """ИЗОЛИРУЮЩАЯ сцена к первой половине синтетического вопроса.

        Проба задаёт переписи ДВА синтетических вопроса — «класс находится без живого
        дерева» и «несобранный отчёт есть НЕ ИЗМЕРЕНО», — и в сцене «у переписи снят
        вход-сборщик» ОБА отвечают разом. Мутации, снимающие по одной половине, от этого
        ВЫЖИВАЛИ: вердикт пробы не менялся, потому что срабатывала соседняя половина.
        Здесь ломается РОВНО одна: перепись перестаёт объявлять несобранный отчёт
        неизмеренным, а класс по-прежнему называет — значит покраснеть обязана именно
        первая половина. Без изолирующей сцены пара проверок неотличима от одной.
        """
        ca = self._probes()
        cen = (REPO / "scripts" / "reach_evidence_locality_census.py").read_text(encoding="utf-8")
        anchor = '        return {"measured": False, "reason": f"отчёт не собран: {why}"}\n'
        self.assertEqual(cen.count(anchor), 1, "якорь сцены НЕ УНИКАЛЕН")
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with(tmp, census_src=cen.replace(anchor, "        why = None\n", 1))
            status, why = self._ask(root=root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ ИЗМЕРЕНО с причиной", why)
        self.assertNotIn("дырой покрытия", why,
                         "сломана ВТОРАЯ половина тоже — сцена не изолирует ни одну")

    def test_only_the_class_reachability_half_is_broken(self):
        """ИЗОЛИРУЮЩАЯ сцена ко ВТОРОЙ половине того же вопроса.

        Обратное к предыдущей: несобранный отчёт перепись по-прежнему объявляет
        неизмеренным, а населения не называет НИ ОДНОГО — значит ворота класса синтетикой
        не достигаются, и покраснеть обязана ровно вторая половина.
        """
        ca = self._probes()
        cen = (REPO / "scripts" / "reach_evidence_locality_census.py").read_text(encoding="utf-8")
        anchor = "    rows: List[Dict[str, Any]] = []\n"
        self.assertEqual(cen.count(anchor), 1, "якорь сцены НЕ УНИКАЛЕН")
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with(tmp, census_src=cen.replace(
                anchor, "    rows: List[Dict[str, Any]] = []\n    measured = {'items': {}}\n", 1))
            status, why = self._ask(root=root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("дырой покрытия", why)
        self.assertNotIn("НЕ ИЗМЕРЕНО с причиной", why,
                         "сломана ПЕРВАЯ половина тоже — сцена не изолирует ни одну")

    def test_a_prober_that_cannot_take_a_reader_is_named(self):
        """Ворота класса обязаны быть достижимы СИНТЕТИКОЙ, а не живым каталогом."""
        ca = self._probes()
        cen = (REPO / "scripts" / "reach_evidence_locality_census.py").read_text(encoding="utf-8")
        anchor = "    read = reader or (lambda d, n: drc.live_report_reader(d, n))\n"
        self.assertEqual(anchor in cen, True, "вход-сборщик у переписи исчез — сцена мерила бы не то")
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with(tmp, census_src=cen.replace(
                anchor, "    read = (lambda d, n: drc.live_report_reader(d, n))\n", 1))
            status, why = self._ask(root=root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        # Звено названо ЛЮБОЙ из двух своих половин: без входа-сборщика перепись уходит
        # к живому читателю, и спотыкается она на той сцене, которая спрашивается первой.
        # Требовать дословно одну значило бы закреплять ПОРЯДОК сцен вместо находки.
        self.assertTrue(any(x in why for x in ("дырой покрытия", "НЕ ИЗМЕРЕНО с причиной")), why)


if __name__ == "__main__":
    unittest.main()
