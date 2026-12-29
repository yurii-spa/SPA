"""
scripts/edge_observed_hurdle_switch.py — реестр #198 (OHS, Observed-Hurdle Switch).

ИСПОЛНЕНИЕ ВЕКТОРА (c) ЗАКАЗОВ #192 / #193 / #194, трижды объявленного ОТКРЫТЫМ:
«скользящий RWA-порог от реального ряда `data/rates_desk`». До этой записи порог
во ВСЕХ записях реестра — КОНСТАНТА 3,4 %/год (`RWA_DAILY` в #183…#196), и ни одна
запись не спросила, чему он равен НА САМОМ ДЕЛЕ на оси панели.

ДВА ВОПРОСА, И ОНИ РАЗНЫЕ
  §A ПРЕДПОСЫЛКА (замер, не механизм): каков НАБЛЮДАЕМЫЙ порог на оси панели и
     насколько константа 3,4 % от него отличается. Этот ответ не зависит ни от
     одного правила и остаётся верным, даже если механизм §B отрицателен.
  §B МЕХАНИЗМ (эдж-гипотеза): держать панель, ПОКА её скользящий carry превышает
     ставку, которую в тот же день можно ЗАФИКСИРОВАТЬ вместо неё; иначе — держать
     эту ставку. Порог НАБЛЮДАЕМЫЙ, а не выбранный.

МЕХАНИЗМ — ВСЕ ПОРОГИ И ГЕОМЕТРИЯ ОБЪЯВЛЕНЫ ДО ПЕРВОГО ЧИСЛА
    hurdle(t)  = МЕДИАНА implied_yield по котировкам классов stable_synth|stable_rwa
                 на день t (выбора рынка НЕТ; медиана — устойчивая середина, не
                 подбиралась). Котировок на день нет ⇒ None ⇒ состояние ЗАМОРОЖЕНО
                 (fail-CLOSED: на незнании не переключаемся) — ТРЕТИЙ исход, инв. #17.
    carry(t)   = среднее трёх скользящих средних EW-доходности панели по
                 L ∈ {10, 20, 30}, окно СТРОГО до дня t, ×365 (годовая).
                 ОКНО НЕ ВЫБИРАЕТСЯ, А УСРЕДНЯЕТСЯ — прецедент #194 (CMW), свободных
                 параметров у окна НОЛЬ.
    правило    = carry(t) >= hurdle(t) ⇒ панель EW; иначе ⇒ нога порога (ставка
                 hurdle(t)/365 за день).
    издержки   = 10 бп на единицу двустороннего оборота (дословно #193/#194);
                 переключение = оборот 1,0 в каждую сторону.

ОТСЕВ ПРИМАТУРНОЙ КОТИРОВКИ — ОСЬ, А НЕ ПОДОБРАННЫЙ ПАРАМЕТР. PT на последней неделе
жизни цены́тся к номиналу, и его implied_yield взрывается (замер: максимум по дню
165,82 % — это PT-USDe-4APR2024 за дни до погашения, а не ставка рынка). Поэтому
котировки с остатком < `min_dtm` дней исключаются, и ось печатается ЦЕЛИКОМ:
{0, 7, 14, 30}. Первичное значение — **7** дней, объявлено ДО чисел.

ПРИЁМКА, ОБЪЯВЛЕННАЯ ДО ПЕРВОГО ЧИСЛА МЕХАНИЗМА (обе половины обязательны):
    (1) OHS не хуже EW по ОБЕИМ осям (APY ≥ EW И maxDD ≤ EW) в ≥ 3 блоках из 4;
    (2) OHS обгоняет СВОЙ СТАТИЧЕСКИЙ ДВОЙНИК на ≥ +0,50 п.п. APY в ≥ 3 блоках из 4.
Двойник (урок #187/#193/#194) — постоянная смесь «панель/порог» с ТОЙ ЖЕ средней
долей порога на том же окне; он знает её заранее, фора в его пользу НАЗВАНА. Без
этого контроля любой выигрыш неотличим от ПОСТОЯННОГО РАЗБАВЛЕНИЯ (#184).

КОНФИГУРАЦИЯ, В КОТОРОЙ МЕХАНИЗМ ВЫКЛЮЧЕН, КОНФИГУРАЦИЕЙ НЕ ЯВЛЯЕТСЯ (урок #193):
доля сработавших дней печатается у КАЖДОЙ строки; `fire = 0 %` ⇒ строка тождественна
EW, и читать её как «механизм удержал хвост» запрещено.

ЗАМЕР — БЛОЧНЫЙ, А НЕ ТОЛЬКО ШОВНЫЙ (урок #194): 4 непересекающихся блока по 180 дней
решают вердикт; два шва (2025-06-30, 2026-01-01) печатаются как ДВА наблюдения рядом.

ЧЕСТНЫЕ ОГОВОРКИ — ГЛАВНАЯ ПЕРВОЙ
  (а) ⚠️ НОГА ПОРОГА НЕ БЕЗРИСКОВА. implied_yield PT — ставка, которую можно
      ЗАФИКСИРОВАТЬ, купив PT и додержав до погашения; её хвост (депег базового
      синта, марк-риск при выходе ДО погашения, тонкая книга) в этом замере НЕ
      МОДЕЛИРОВАН ВОВСЕ. Поэтому «просадка ниже» у рукава с ногой порога НЕ
      означает «риск ниже» — часть риска просто не наблюдается этой осью. Продавать
      это как безопасность ЗАПРЕЩЕНО (железный инвариант директивы).
  (б) Порог и панель НЕ НЕЗАВИСИМЫ: в самой панели есть PT-книги
      (`pendle_pt_levered`, `pendle_yt_susde`), то есть часть переключения — это
      переход в ТУ ЖЕ экспозицию, а не выход из неё.
  (в) Ёмкость не судится: `tvl_usd` у части рынков мизерный; сколько капитала
      реально принимает нога порога, этой записью НЕ ИЗМЕРЕНО.
  (г) Все числа — [bt] [L1] на advisory-панели; НЕ реализованные результаты.
  (д) Только phase="backtest" (дверь plb_load) — граница ОХВАТА, не замер пустоты forward.
  (е) IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True | RiskPolicy v1.0 не читалась и не менялась.
  (ж) spa_core/execution не импортирован; живой трек не открывался; капитал не двигался.

СВОЙ БЕГУНОК ПОРТФЕЛЯ — НАЗВАННОЕ ОТСТУПЛЕНИЕ. `edge_xsc_real_panel.run_weights`
начисляет кэшу КОНСТАНТУ `RWA_DAILY`; здесь ставка ноги по построению МЕНЯЕТСЯ ПО
ДНЯМ — ровно предмет записи, — поэтому проводка своя, а `perf` и
`calmar_or_unmeasured` берутся ЕДИНСТВЕННОЙ чужой дверью, без своей копии.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from edge_real_panel_ensemble import perf, plb_load  # noqa: E402
from edge_xsc_real_panel import (  # noqa: E402
    ENTRY_TOLL, book_census, calmar_or_unmeasured, require_straddle,
)

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

# ── объявлено до первого числа ───────────────────────────────────────────────────────────
STABLE_KINDS = ("stable_synth", "stable_rwa")
L_GRID: Tuple[int, ...] = (10, 20, 30)      # усредняется, НЕ выбирается (#194)
DTM_GRID: Tuple[int, ...] = (0, 7, 14, 30)  # ось отсева приматурной котировки
DTM_PRIMARY = 7
COST_BPS = 10.0
LEGACY_RWA_PCT = 3.4                        # константа, которой реестр мерил #183…#196
SEAMS: Tuple[str, ...] = ("2025-06-30", "2026-01-01")
BLOCK_DAYS = 180
WARMUP = 30
TWIN_EDGE_PP = 0.50
BLOCKS_REQUIRED = 3

# исходы сигнала (различимы, инв. #17)
SIG_PANEL = "panel"
SIG_HURDLE = "hurdle"
SIG_FROZEN = "frozen_no_quote"


# ── §A порог: НАБЛЮДЁННЫЙ ряд ────────────────────────────────────────────────────────────
def _days_to_maturity(date: str, maturity: Optional[str]) -> Optional[int]:
    if not maturity:
        return None
    from datetime import date as _d
    try:
        a = _d.fromisoformat(date)
        b = _d.fromisoformat(maturity)
    except ValueError:
        return None
    return (b - a).days


def hurdle_series(history_path: Path, *, min_dtm: int = DTM_PRIMARY,
                  kinds: Sequence[str] = STABLE_KINDS) -> Dict[str, float]:
    """{дата: медиана implied_yield} по стабильным PT-рынкам, ЖИВЫМ на эту дату.

    Отсев: остаток до погашения < min_dtm дней. Котировка без implied_yield НЕ
    подставляется нулём — она просто отсутствует (инв. #17).
    """
    raw = json.loads(history_path.read_text())
    markets = raw.get("markets") or {}
    per_day: Dict[str, List[float]] = {}
    for name, m in markets.items():
        if m.get("kind") not in kinds:
            continue
        maturity = m.get("maturity")
        for row in m.get("series") or []:
            y = row.get("implied_yield")
            d = row.get("date")
            if y is None or d is None:
                continue
            dtm = _days_to_maturity(str(d), maturity)
            if dtm is None or dtm < min_dtm:
                continue
            per_day.setdefault(str(d), []).append(float(y))
    return {d: statistics.median(v) for d, v in per_day.items() if v}


def hurdle_census(axis: Sequence[str], hurdle: Dict[str, float]) -> Dict[str, object]:
    """§A: чем НАБЛЮДАЕМЫЙ порог отличается от константы реестра. Три исхода различимы."""
    covered = [d for d in axis if d in hurdle]
    if not covered:
        return {"measured": False, "why": "ни одного дня оси не покрыто котировкой"}
    vals = sorted(hurdle[d] for d in covered)
    n = len(vals)
    by_year: Dict[str, List[float]] = {}
    for d in covered:
        by_year.setdefault(d[:4], []).append(hurdle[d])
    return {
        "measured": True,
        "axis_days": len(axis),
        "covered_days": n,
        "coverage_pct": 100.0 * n / len(axis),
        "min_pct": vals[0] * 100,
        "p25_pct": vals[n // 4] * 100,
        "median_pct": statistics.median(vals) * 100,
        "p75_pct": vals[3 * n // 4] * 100,
        "max_pct": vals[-1] * 100,
        "days_above_legacy": sum(1 for v in vals if v * 100 > LEGACY_RWA_PCT),
        "by_year": {y: {"n": len(v), "median_pct": statistics.median(v) * 100,
                        "min_pct": min(v) * 100, "max_pct": max(v) * 100}
                    for y, v in sorted(by_year.items())},
    }


# ── §B механизм ──────────────────────────────────────────────────────────────────────────
def ew_returns(rets: Dict[str, List[float]], books: Sequence[str]) -> List[float]:
    if not books:
        raise ValueError("пустая вселенная — EW не определён")
    n = len(books)
    return [sum(rets[b][i] for b in books) / n for i in range(len(rets[books[0]]))]


def trailing_carry(ew: Sequence[float], *, grid: Sequence[int] = L_GRID) -> List[Optional[float]]:
    """carry[i] = среднее по grid скользящих средних ew, окно СТРОГО до i, годовое.

    i, в котором хотя бы одно окно не набралось, даёт None — а не 0 (инв. #17).
    """
    out: List[Optional[float]] = []
    for i in range(len(ew)):
        if i < max(grid):
            out.append(None)
            continue
        means = [sum(ew[i - L:i]) / L for L in grid]
        out.append((sum(means) / len(means)) * 365.0)
    return out


def ohs_path(axis: Sequence[str], ew: Sequence[float], hurdle: Dict[str, float],
             ) -> Tuple[List[str], List[Optional[float]]]:
    """Состояние дня i и ставка ноги. Причинно: carry по окну ДО i, порог дня i наблюдён утром.

    Три исхода (инв. #17): панель · порог · ЗАМОРОЖЕНО (котировки нет ⇒ не переключаемся).
    """
    carry = trailing_carry(ew)
    state: List[str] = []
    rate: List[Optional[float]] = []
    prev = SIG_PANEL
    for i, day in enumerate(axis):
        h = hurdle.get(day)
        c = carry[i]
        if h is None or c is None:
            state.append(SIG_FROZEN if h is None else SIG_PANEL)
            rate.append(h)
            if h is None:
                state[-1] = prev if prev != SIG_FROZEN else SIG_PANEL
            prev = state[-1]
            continue
        s = SIG_PANEL if c >= h else SIG_HURDLE
        state.append(s)
        rate.append(h)
        prev = s
    return state, rate


def run_switch(ew: Sequence[float], state: Sequence[str], rate: Sequence[Optional[float]],
               lo: int, hi: int, *, legacy_rate: Optional[float] = None) -> Dict[str, object]:
    """Прогнать рукав на окне [lo, hi). legacy_rate задан ⇒ нога платит КОНСТАНТУ (двойник реестра)."""
    if hi - lo < 2:
        raise ValueError(f"окно {hi - lo} дн. — отказываюсь судить рукав на нём")
    series: List[float] = []
    in_hurdle = 0
    prev_w = 1.0  # доля в панели
    turnover = 0.0
    for i in range(lo, hi):
        on_panel = state[i] != SIG_HURDLE
        w = 1.0 if on_panel else 0.0
        turnover += abs(w - prev_w)
        if on_panel:
            r = ew[i]
        else:
            in_hurdle += 1
            daily = (legacy_rate if legacy_rate is not None else (rate[i] or 0.0)) / 365.0
            r = daily
        series.append(r - abs(w - prev_w) * (COST_BPS / 10_000.0))
        prev_w = w
    p = perf(series)
    maxdd = abs(p["maxdd"])
    cal, why = calmar_or_unmeasured(p["apy"], maxdd)
    return {"apy": p["apy"], "maxdd": maxdd, "calmar": cal, "calmar_why": why,
            "n_days": hi - lo, "fire_pct": 100.0 * in_hurdle / (hi - lo),
            "turnover_yr": turnover / ((hi - lo) / 365.0), "series": series}


def static_twin(ew: Sequence[float], rate: Sequence[Optional[float]], lo: int, hi: int,
                hurdle_share: float) -> Dict[str, object]:
    """Двойник: ПОСТОЯННАЯ смесь с той же средней долей порога (фора — знает её заранее)."""
    series: List[float] = []
    for i in range(lo, hi):
        h = (rate[i] or 0.0) / 365.0
        series.append((1.0 - hurdle_share) * ew[i] + hurdle_share * h)
    p = perf(series)
    maxdd = abs(p["maxdd"])
    cal, why = calmar_or_unmeasured(p["apy"], maxdd)
    return {"apy": p["apy"], "maxdd": maxdd, "calmar": cal, "calmar_why": why,
            "n_days": hi - lo, "hurdle_share": hurdle_share, "turnover_yr": 0.0}


def ew_arm(ew: Sequence[float], lo: int, hi: int) -> Dict[str, object]:
    p = perf(list(ew[lo:hi]))
    maxdd = abs(p["maxdd"])
    cal, why = calmar_or_unmeasured(p["apy"], maxdd)
    return {"apy": p["apy"], "maxdd": maxdd, "calmar": cal, "calmar_why": why,
            "n_days": hi - lo, "fire_pct": 0.0, "turnover_yr": 0.0}


def blocks(axis_len: int, *, warmup: int = WARMUP, size: int = BLOCK_DAYS
           ) -> Tuple[List[Tuple[int, int]], int]:
    """Непересекающиеся блоки после разогрева. Остаток (огрызок) НЕ блок — возвращается числом."""
    out: List[Tuple[int, int]] = []
    i = warmup
    while i + size <= axis_len:
        out.append((i, i + size))
        i += size
    return out, axis_len - i


def _fmt_cal(v: Optional[float], why: str) -> str:
    return f"{v:6.2f}" if v is not None else f"ОТКАЗАН ({why[:28]})"


def evaluate(panel_dir: Path, history: Path, *, min_dtm: int = DTM_PRIMARY,
             verbose: bool = True) -> Dict[str, object]:
    axis, rets, books = plb_load(panel_dir)
    hurdle = hurdle_series(history, min_dtm=min_dtm)
    census = hurdle_census(axis, hurdle)

    cen = book_census(axis, rets, books, len(axis))
    mature = [b for b in books if cen[b]["mature"]]
    universes = {"U_all": list(books), "U_mature": mature}

    blks, stub = blocks(len(axis))
    result: Dict[str, object] = {"axis": [axis[0], axis[-1]], "axis_days": len(axis),
                                 "books": books, "mature": mature, "min_dtm": min_dtm,
                                 "hurdle_census": census, "blocks": [], "seams": [],
                                 "stub_days": stub}
    if verbose:
        print(f"ПАНЕЛЬ: {len(books)} книг · ось {len(axis)} дн. {axis[0]}…{axis[-1]}")
        print(f"зрелых книг (maxDD ≥ пошлины {ENTRY_TOLL*100:.2f}%): {len(mature)} — {', '.join(mature) or '—'}")
        if census.get("measured"):
            print(f"\n§A ПОРОГ НАБЛЮДЁННЫЙ (min_dtm={min_dtm}): покрытие "
                  f"{census['covered_days']}/{census['axis_days']} дн. ({census['coverage_pct']:.1f}%)")
            print(f"   мин {census['min_pct']:.2f}% · p25 {census['p25_pct']:.2f}% · "
                  f"МЕДИАНА {census['median_pct']:.2f}% · p75 {census['p75_pct']:.2f}% · "
                  f"макс {census['max_pct']:.2f}%   против КОНСТАНТЫ реестра {LEGACY_RWA_PCT:.2f}%")
            print(f"   дней выше константы: {census['days_above_legacy']}/{census['covered_days']}")
            for y, s in census["by_year"].items():
                print(f"     {y}: n={s['n']:4d} медиана {s['median_pct']:6.2f}% "
                      f"(мин {s['min_pct']:5.2f}% макс {s['max_pct']:7.2f}%)")
        else:
            print(f"\n§A ПОРОГ НЕ ИЗМЕРЕН: {census.get('why')}")

    for uname, uni in universes.items():
        if len(uni) < 2:
            if verbose:
                print(f"\n{uname}: книг {len(uni)} — НЕ СУЖУ (вселенная вырождена)")
            continue
        ew = ew_returns(rets, uni)
        state, rate = ohs_path(axis, ew, hurdle)
        if verbose:
            print(f"\n=== {uname} ({len(uni)} кн.) · БЛОЧНЫЙ ЗАМЕР, {len(blks)} блока(ов) по "
                  f"{BLOCK_DAYS} дн., огрызок {stub} дн. НЕ судится ===")
            print(f"{'блок':26s} {'EW apy/dd':>18s} {'OHS apy/dd':>18s} {'двойник apy/dd':>18s} "
                  f"{'fire%':>6s} {'ΔEW':>8s} {'Δдвойн':>8s}")
        for k, (lo, hi) in enumerate(blks, 1):
            a_ew = ew_arm(ew, lo, hi)
            a_oh = run_switch(ew, state, rate, lo, hi)
            twin = static_twin(ew, rate, lo, hi, a_oh["fire_pct"] / 100.0)
            d_ew = (a_oh["apy"] - a_ew["apy"]) * 100
            d_tw = (a_oh["apy"] - twin["apy"]) * 100
            row = {"universe": uname, "block": k, "from": axis[lo], "to": axis[hi - 1],
                   "ew": {kk: a_ew[kk] for kk in ("apy", "maxdd")},
                   "ohs": {kk: a_oh[kk] for kk in ("apy", "maxdd", "fire_pct", "turnover_yr")},
                   "twin": {kk: twin[kk] for kk in ("apy", "maxdd", "hurdle_share")},
                   "d_apy_vs_ew_pp": d_ew, "d_apy_vs_twin_pp": d_tw,
                   "beats_ew_both": a_oh["apy"] >= a_ew["apy"] and a_oh["maxdd"] <= a_ew["maxdd"],
                   "beats_twin": d_tw >= TWIN_EDGE_PP}
            result["blocks"].append(row)
            if verbose:
                print(f"{k} {axis[lo]}…{axis[hi-1]} "
                      f"{a_ew['apy']*100:8.2f}%/{a_ew['maxdd']*100:6.2f}% "
                      f"{a_oh['apy']*100:8.2f}%/{a_oh['maxdd']*100:6.2f}% "
                      f"{twin['apy']*100:8.2f}%/{twin['maxdd']*100:6.2f}% "
                      f"{a_oh['fire_pct']:6.1f} {d_ew:+7.2f} {d_tw:+7.2f}")

        for seam in SEAMS:
            try:
                idx = require_straddle(axis, seam)
            except RuntimeError as exc:
                result["seams"].append({"universe": uname, "seam": seam, "measured": False,
                                        "why": str(exc)})
                continue
            tr_ew, tr_oh = ew_arm(ew, 0, idx), run_switch(ew, state, rate, 0, idx)
            te_ew, te_oh = ew_arm(ew, idx, len(axis)), run_switch(ew, state, rate, idx, len(axis))
            te_tw = static_twin(ew, rate, idx, len(axis), te_oh["fire_pct"] / 100.0)
            te_legacy = run_switch(ew, state, rate, idx, len(axis), legacy_rate=LEGACY_RWA_PCT / 100.0)
            result["seams"].append({
                "universe": uname, "seam": seam, "measured": True,
                "train": {"ew_apy": tr_ew["apy"], "ohs_apy": tr_oh["apy"],
                          "ew_dd": tr_ew["maxdd"], "ohs_dd": tr_oh["maxdd"],
                          "fire_pct": tr_oh["fire_pct"]},
                "test": {"ew_apy": te_ew["apy"], "ohs_apy": te_oh["apy"],
                         "ew_dd": te_ew["maxdd"], "ohs_dd": te_oh["maxdd"],
                         "fire_pct": te_oh["fire_pct"], "twin_apy": te_tw["apy"],
                         "legacy_const_apy": te_legacy["apy"]},
            })
            if verbose:
                print(f"  шов {seam}: TRAIN EW {tr_ew['apy']*100:6.2f}% → OHS {tr_oh['apy']*100:6.2f}% "
                      f"(fire {tr_oh['fire_pct']:.1f}%) | TEST EW {te_ew['apy']*100:6.2f}%/"
                      f"{te_ew['maxdd']*100:.2f}% → OHS {te_oh['apy']*100:6.2f}%/{te_oh['maxdd']*100:.2f}% "
                      f"(fire {te_oh['fire_pct']:.1f}%) · двойник {te_tw['apy']*100:6.2f}% · "
                      f"нога по КОНСТАНТЕ 3,4% {te_legacy['apy']*100:6.2f}%")

    ua = [r for r in result["blocks"] if r["universe"] == "U_all"]
    result["verdict"] = {
        "blocks_total": len(ua),
        "beats_ew_both": sum(1 for r in ua if r["beats_ew_both"]),
        "beats_twin": sum(1 for r in ua if r["beats_twin"]),
        "required": BLOCKS_REQUIRED,
        "passed": (sum(1 for r in ua if r["beats_ew_both"]) >= BLOCKS_REQUIRED
                   and sum(1 for r in ua if r["beats_twin"]) >= BLOCKS_REQUIRED),
    }
    if verbose:
        v = result["verdict"]
        print(f"\nПРИЁМКА (U_all, объявлена до чисел): не хуже EW по обеим осям "
              f"{v['beats_ew_both']}/{v['blocks_total']} · обгон двойника ≥{TWIN_EDGE_PP} пп "
              f"{v['beats_twin']}/{v['blocks_total']} · требуется {BLOCKS_REQUIRED} ⇒ "
              f"{'ПРОЙДЕНА' if v['passed'] else 'НЕ ПРОЙДЕНА'}")
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#198 OHS — Observed-Hurdle Switch (advisory)")
    ap.add_argument("--panel-dir", required=True, type=Path,
                    help="read-only КОПИЯ data/aggressive_lab (обязателен)")
    ap.add_argument("--history", required=True, type=Path,
                    help="read-only КОПИЯ data/rates_desk/pendle_pt_history.json")
    ap.add_argument("--min-dtm", type=int, default=DTM_PRIMARY)
    ap.add_argument("--dtm-axis", action="store_true", help="напечатать ось отсева целиком")
    ap.add_argument("--json", type=Path, default=None)
    a = ap.parse_args(argv)

    if not a.panel_dir.exists():
        print(f"НЕ ИЗМЕРЕНО: панели нет по пути {a.panel_dir}", file=sys.stderr)
        return 2
    if not a.history.exists():
        print(f"НЕ ИЗМЕРЕНО: ряда ставок нет по пути {a.history}", file=sys.stderr)
        return 2

    res = evaluate(a.panel_dir, a.history, min_dtm=a.min_dtm)

    if a.dtm_axis:
        print("\n=== ОСЬ ОТСЕВА ПРИМАТУРНОЙ КОТИРОВКИ (целиком) ===")
        axis, rets, books = plb_load(a.panel_dir)
        ew = ew_returns(rets, books)
        for d in DTM_GRID:
            h = hurdle_series(a.history, min_dtm=d)
            c = hurdle_census(axis, h)
            st, rt = ohs_path(axis, ew, h)
            blks, _ = blocks(len(axis))
            fires = [run_switch(ew, st, rt, lo, hi)["fire_pct"] for lo, hi in blks]
            print(f"  min_dtm={d:2d}: медиана порога {c['median_pct']:6.2f}% · макс "
                  f"{c['max_pct']:8.2f}% · fire по блокам "
                  f"{' '.join(f'{f:5.1f}%' for f in fires)}")

    if a.json:
        a.json.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str))
        print(f"\nJSON → {a.json}")
    return 0 if res["verdict"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
