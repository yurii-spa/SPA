"""Батарея идеи #201 RSP-REAL — ранговый приор формы хвоста на РЕАЛЬНОЙ панели.

Каждая сцена — положительный контроль в ОБЕ стороны: утверждение обязано быть зелёным на
целом контуре и КРАСНЫМ на названном порванном звене. Несущая претензия идеи — «веса не
зависят от реализованных рядов НИ ОДНИМ числом» — меряется ПОВЕДЕНИЕМ (два панели с
одинаковыми meta.json и РАЗНЫМИ рядами дают одни и те же веса), а не чтением кода.

Панели синтетические и одноразовые (tmp): батарея НЕ читает живой data/ ни одним путём.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import edge_risk_shape_prior_real as rsp  # noqa: E402

N_DAYS = 260  # > 200 (порог plb_load) и > 60 точек на книгу


def _write_book(root: Path, book: str, *, shape: str, headline: float,
                step: float, meta: bool = True) -> None:
    """Книга с ПОСТОЯННЫМ дневным шагом `step` — ряд полностью предсказуем."""
    d = root / book
    d.mkdir(parents=True, exist_ok=True)
    if meta:
        (d / "meta.json").write_text(json.dumps(
            {"strategy_id": book, "risk_shape": shape, "headline_apy_pct": headline,
             "is_advisory": True, "outside_riskpolicy": True}))
    eq = 100_000.0
    lines = []
    for i in range(N_DAYS):
        day = f"2024-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}"
        lines.append(json.dumps({"date": day, "as_of": day, "equity_usd": round(eq, 4),
                                 "phase": "backtest", "risk_shape": shape,
                                 "is_advisory": True, "outside_riskpolicy": True}))
        eq *= 1.0 + step
    (d / "realized_series.jsonl").write_text("\n".join(lines) + "\n")


def _panel(tmp: Path, steps: dict, *, meta_for: set | None = None) -> Path:
    """steps: {book: (shape, headline, daily_step)}."""
    root = tmp / "aggressive_lab"
    for book, (shape, head, step) in steps.items():
        _write_book(root, book, shape=shape, headline=head, step=step,
                    meta=(meta_for is None or book in meta_for))
    return root


BASE = {
    "a_points": ("incentive_decay", 14.0, 0.0002),
    "b_lp": ("il", 18.0, 0.0),
    "c_yt": ("funding_flip", 14.0, 0.0001),
    "d_spot": ("depeg", 9.0, -0.0001),
    "e_loop": ("liquidation", 15.0, 0.0003),
}


class WeightsIgnoreRealizedSeries(unittest.TestCase):
    """НЕСУЩАЯ претензия: реализованные ряды в веса не входят ни одним числом."""

    def test_identical_meta_different_series_gives_identical_weights(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            p1 = _panel(Path(t1), BASE)
            flipped = {k: (v[0], v[1], -v[2] * 3.0) for k, v in BASE.items()}
            p2 = _panel(Path(t2), flipped)
            m1, u1 = rsp.roster_meta(p1, sorted(BASE))
            m2, u2 = rsp.roster_meta(p2, sorted(BASE))
            self.assertEqual(u1, [], "сайдкары целы — список НЕ ИЗМЕРЕНО обязан быть пуст")
            self.assertEqual(u2, [])
            w1 = rsp.weights(m1, rsp.SHAPE_RANK)
            w2 = rsp.weights(m2, rsp.SHAPE_RANK)
            for b in w1:
                self.assertAlmostEqual(w1[b], w2[b], places=12,
                                       msg=f"{b}: вес сдвинулся от ПОДМЕНЫ РЯДА — "
                                           f"значит ряд всё-таки входит в вес")

    def test_changing_the_sidecar_DOES_move_the_weight(self) -> None:
        """Обратная половина: если бы вес не двигался и от СЙДКАРА, мерка была бы пустой."""
        m = {k: {"risk_shape": v[0], "headline_apy_pct": v[1]} for k, v in BASE.items()}
        base = rsp.weights(m, rsp.SHAPE_RANK)
        bumped = dict(m)
        bumped["d_spot"] = {"risk_shape": "depeg", "headline_apy_pct": 90.0}
        moved = rsp.weights(bumped, rsp.SHAPE_RANK)
        self.assertGreater(moved["d_spot"], base["d_spot"] * 1.5,
                           "headline вырос в 10 раз, а вес не сдвинулся — мерка ничего не меряет")


class ShapeCapIsEnforced(unittest.TestCase):
    def test_no_shape_exceeds_the_declared_cap(self) -> None:
        m = {k: {"risk_shape": v[0], "headline_apy_pct": v[1]} for k, v in BASE.items()}
        w = rsp.weights(m, rsp.SHAPE_RANK)
        by: dict = {}
        for k, mm in m.items():
            by[mm["risk_shape"]] = by.get(mm["risk_shape"], 0.0) + w[k]
        for shape, tot in by.items():
            self.assertLessEqual(tot, rsp.SHAPE_CAP + 1e-9, f"{shape} пробил потолок формы")
        self.assertAlmostEqual(sum(w.values()), 1.0, places=9)

    def test_without_the_cap_the_top_shape_would_breach_it(self) -> None:
        """Порванное звено: потолок 100 % ⇒ rank-1 форма обязана пробить 40 %."""
        m = {k: {"risk_shape": v[0], "headline_apy_pct": v[1]} for k, v in BASE.items()}
        keep = rsp.SHAPE_CAP
        try:
            rsp.SHAPE_CAP = 1.0
            w = rsp.weights(m, rsp.SHAPE_RANK)
        finally:
            rsp.SHAPE_CAP = keep
        self.assertGreater(w["a_points"], 0.40,
                           "без потолка rank-1 форма не превысила 40 % — сцена не различает")


class AbsentSidecarIsAThirdOutcome(unittest.TestCase):
    """Инв. #17: книга без сайдкара не получает подставленного числа."""

    def test_missing_meta_is_named_not_substituted(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            p = _panel(Path(t), BASE, meta_for={"a_points", "b_lp", "c_yt", "d_spot"})
            meta, unmeasured = rsp.roster_meta(p, sorted(BASE))
            self.assertNotIn("e_loop", meta, "книга без meta.json всё-таки попала в веса")
            self.assertTrue(any("e_loop" in u for u in unmeasured),
                            f"книга без сайдкара не НАЗВАНА в НЕ ИЗМЕРЕНО: {unmeasured}")
            self.assertEqual(len(meta), 4)

    def test_present_sidecar_without_headline_is_named_not_substituted(self) -> None:
        """ДЫРА СЦЕН, найденная мутацией M2: сайдкар ЕСТЬ, формы хватает, headline НЕТ.

        Прежние сцены сносили meta.json ЦЕЛИКОМ и отсекались раньше — на `p.exists()`, —
        поэтому ветка `head is None` не проверялась ни одной из них, и подстановка
        умолчания 10.0 ПЕРЕЖИВАЛА всю батарею. Ранний отказ ВЫШЕ переписывал сцену НИЖЕ.
        """
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "aggressive_lab"
            d = root / "headless"
            d.mkdir(parents=True)
            # форма объявлена, headline ОТСУТСТВУЕТ — единственное отличие от целого сайдкара
            (d / "meta.json").write_text(json.dumps(
                {"strategy_id": "headless", "risk_shape": "depeg", "is_advisory": True}))
            meta, unmeasured = rsp.roster_meta(root, ["headless"])
            self.assertEqual(meta, {}, "книга без headline получила ПОДСТАВЛЕННОЕ число — "
                                       "это выдуманный вес, а не третий исход")
            self.assertTrue(any("headless" in u and "headline" in u for u in unmeasured),
                            f"отсутствие headline не НАЗВАНО в НЕ ИЗМЕРЕНО: {unmeasured}")

    def test_unknown_shape_is_refused_not_ranked(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "aggressive_lab"
            _write_book(root, "weird", shape="teleportation", headline=9.0, step=0.0)
            meta, unmeasured = rsp.roster_meta(root, ["weird"])
            self.assertEqual(meta, {}, "форма вне приора получила ранг — это выдуманное число")
            self.assertTrue(any("teleportation" in u for u in unmeasured))


class MarkCensusSeesFrozenBooks(unittest.TestCase):
    """§C: книга с неподвижной маркой не может иметь просадку ПО ПОСТРОЕНИЮ."""

    def test_a_flat_book_reports_zero_moved_and_a_moving_one_does_not(self) -> None:
        rets = {"flat": [0.0] * 100, "up_only": [0.001] * 100,
                "moves": [0.01, -0.02] * 50}
        c = rsp.mark_census(rets, ["flat", "up_only", "moves"])
        self.assertEqual(c["flat"]["moved"], 0, "плоская книга объявлена подвижной")
        self.assertEqual(c["flat"]["down"], 0)
        self.assertEqual(c["up_only"]["moved"], 100, "монотонная книга объявлена неподвижной")
        self.assertEqual(c["up_only"]["down"], 0,
                         "у монотонно растущей книги найден день вниз")
        self.assertEqual(c["moves"]["down"], 50,
                         "у качающейся книги дни вниз не посчитаны — сцена не различает")

    def test_zero_down_days_means_drawdown_is_zero_by_construction(self) -> None:
        rets = {"up_only": [0.001] * 200}
        sev = rsp.observed_severity(rets, ["up_only"], 0, 200)
        self.assertEqual(sev["up_only"], 0.0)
        self.assertEqual(rsp.mark_census(rets, ["up_only"])["up_only"]["down"], 0,
                         "просадка 0 обязана сопровождаться числом дней вниз = 0")


class IndependenceCensusDistinguishesBothDirections(unittest.TestCase):
    """§A: совпадение объявленного и наблюдённого порядка обязано РАЗЛИЧАТЬСЯ."""

    def _meta(self) -> dict:
        return {k: {"risk_shape": v[0], "headline_apy_pct": v[1]} for k, v in BASE.items()}

    def test_orders_identical_when_severity_follows_the_prior(self) -> None:
        # просадка РАСТЁТ ровно по рангу: 1 -> нет просадки, 5 -> самая большая
        order = {"a_points": 0.0, "b_lp": -0.001, "c_yt": -0.002,
                 "d_spot": -0.003, "e_loop": -0.004}
        rets = {b: [v] * 60 for b, v in order.items()}
        res = rsp.independence_census(self._meta(), rets, 60)
        self.assertTrue(res["orders_identical"],
                        f"приор СОВПАЛ с наблюдением, а мерка этого не сказала: {res}")

    def test_orders_differ_when_severity_contradicts_the_prior(self) -> None:
        # обратный порядок: rank-1 падает сильнее всех
        order = {"a_points": -0.004, "b_lp": -0.003, "c_yt": -0.002,
                 "d_spot": -0.001, "e_loop": 0.0}
        rets = {b: [v] * 60 for b, v in order.items()}
        res = rsp.independence_census(self._meta(), rets, 60)
        self.assertFalse(res["orders_identical"],
                         f"приор ПРОТИВОРЕЧИТ наблюдению, а мерка назвала порядки равными: {res}")
        self.assertLess(res["rho"], 0.0, "обратный порядок обязан дать отрицательный Spearman")


class PlaceboIsActuallyReversed(unittest.TestCase):
    def test_reversed_ranks_invert_the_weight_order(self) -> None:
        m = {k: {"risk_shape": v[0], "headline_apy_pct": 10.0} for k, v in BASE.items()}
        w = rsp.weights(m, rsp.SHAPE_RANK)
        placebo = rsp.weights(m, {s: 6 - r for s, r in rsp.SHAPE_RANK.items()})
        self.assertGreater(w["a_points"], w["e_loop"],
                           "при равном headline rank-1 обязан весить больше rank-5")
        self.assertGreater(placebo["e_loop"], placebo["a_points"],
                           "плацебо не перевернуло порядок — контроль направления пуст")


class CostAndTurnoverArePaid(unittest.TestCase):
    def test_turnover_costs_reduce_the_return(self) -> None:
        rets = {"x": [0.01, -0.01] * 60, "y": [-0.01, 0.01] * 60}
        w = {"x": 0.5, "y": 0.5}
        free, t_free = rsp.run_static(rets, w, 0, 120, cost_bps=0.0)
        paid, t_paid = rsp.run_static(rets, w, 0, 120, cost_bps=rsp.COST_BPS)
        self.assertGreater(t_paid, 0.0, "оборот нулевой — сцена не создаёт дрейфа")
        self.assertAlmostEqual(t_free, t_paid, places=12)
        self.assertLess(sum(paid), sum(free),
                        "издержки объявлены, но доходность от них не упала")


if __name__ == "__main__":
    unittest.main()
