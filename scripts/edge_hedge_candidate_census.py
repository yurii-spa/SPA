#!/usr/bin/env python3
"""#172 HCC + #173 PBE — перепись «кого вообще стоит хеджировать» и медленные эпизоды поимённо.

Исполняет ДВА заказа реестра `docs/DYNAMIC_LEVERAGE_GUARDIAN.md` одним прибором:

* **#172 HCC (Hedge Candidate Census)** — заказ #170/#171: правило §6 #170 («бета-хедж окупается,
  только если остаточный carry хеджируемой книги ≥ доходности следующего лучшего применения её
  доли») применяется к КАЖДОЙ книге панели, а не к одной.  Для каждой книги печатается β к ETH
  (оценка только на TRAIN) с t-статистикой и R², хеджированная доходность книги
  (книга − β·ETH + β·funding − пошлина входа) и доходность альтернативы (EW остальных книг).
  Исходов четыре и они различимы (инв. #17):

    - ``no_beta``       — β неотличима от нуля (|t| < T_MIN): у хеджа НЕТ предмета, номинал ≈ 0;
    - ``immaterial``    — β значима, но ETH объясняет < R2_MIN дисперсии книги: хедж почти ничего
                          не снимает, и сравнение «хеджированная книга против альтернативы» здесь
                          меряет ОТБОР КНИГИ, а не хедж — приписать его хеджу было бы подменой;
    - ``hedge_pays``    — β значима И хеджированная книга ≥ альтернативы на TRAIN и на TEST;
    - ``excise_better`` — β значима, но хоть в одном окне альтернатива доходнее;
    - ``unmeasured``    — β не определена (мало пар / нулевая дисперсия), причина названа.

* **#173 PBE (Per-Book Episodes)** — заказ #169: «та же мера на книгах ПОИМЁННО — у книг эпизоды
  свои и их больше, чем у портфеля».  Прибор считает независимые медленные эпизоды КАЖДОЙ книги и
  гоняет семейное плацебо #169 только там, где эпизодов ≥ MIN_EPISODES; остальные книги — честное
  «не измерено» с причиной, а не ноль.  Множественность по книгам объявлена: при k проверенных
  книгах семейный порог по книгам — перцентиль ≥ 1 − 0.05/k (Бонферрони).

Только чтение.  IS_ADVISORY · OUTSIDE_RISKPOLICY · stdlib-only · на диск не пишет ничего.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import edge_exogenous_lead_hedge as xlh  # noqa: E402
import edge_real_panel_ensemble as rpe  # noqa: E402

IS_ADVISORY: bool = True
OUTSIDE_RISKPOLICY: bool = True

T_MIN = 2.0                 # |t| ниже — β неотличима от нуля, хеджировать нечего
R2_MIN = 0.10               # доля дисперсии книги, которую хедж обязан снимать, чтобы быть предметом
FAMILY_ALPHA = 0.05

Unmeasured = xlh.Unmeasured


# ── #172 ────────────────────────────────────────────────────────────────────────────────────

def beta_stats(x: Sequence[float], y: Sequence[float]) -> Dict[str, float]:
    """β, её t-статистика и R² (OLS).  Мало пар / нулевая дисперсия x — ОТКАЗ (xlh.ols_beta).

    Нулевая остаточная дисперсия при β ≠ 0 даёт t = ±inf (связь точная), при β = 0 — t = 0:
    оба значения ИЗМЕРЕНЫ, ни одно не подставлено.
    """
    beta = xlh.ols_beta(x, y)
    n = len(x)
    mx, my = statistics.mean(x), statistics.mean(y)
    alpha = my - beta * mx
    resid = [b - (alpha + beta * a) for a, b in zip(x, y)]
    sse = sum(r * r for r in resid)
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sse <= 0.0:
        t = 0.0 if beta == 0.0 else math.copysign(math.inf, beta)
    else:
        se = math.sqrt(sse / (n - 2) / sxx)
        t = beta / se
    r2 = 1.0 - sse / syy if syy > 0 else 0.0
    return {"beta": beta, "t": t, "r2": r2, "n": float(n)}


def hedged_book(book: Sequence[float], eth_r: Sequence[float], fund: Sequence[Optional[float]],
                *, beta: float, entry_toll: float = xlh.TOLL) -> Dict[str, Any]:
    """Книга с короткой ETH-ногой номиналом β: r − β·r_eth + β·f; пошлина входа |β|·toll один раз.

    Конвенция знака funding та же, что в #170 (f > 0 ⇒ длинные платят): при β > 0 короткая
    нога ПОЛУЧАЕТ f, при β < 0 нога длинная и ПЛАТИТ.  День без наблюдения funding даёт нулевой
    вклад и считается отдельно — «не измерено» не сливается с «funding был нулём».
    """
    out: List[float] = []
    unmeasured = 0
    carry = 0.0
    for i, (r, e) in enumerate(zip(book, eth_r)):
        f = fund[i]
        c = 0.0
        if f is None:
            unmeasured += 1
        else:
            c = beta * f
        carry += c
        v = r - beta * e + c
        if i == 0:
            v -= abs(beta) * entry_toll
        out.append(v)
    return {"returns": out, "funding_sum": carry, "funding_unmeasured_days": unmeasured}


def classify(stats: Optional[Mapping[str, float]], hedged_apy: Mapping[str, float],
             alt_apy: Mapping[str, float], *, t_min: float = T_MIN, r2_min: float = R2_MIN) -> str:
    if stats is None:
        return "unmeasured"
    if not abs(stats["t"]) >= t_min:
        return "no_beta"
    if stats["r2"] < r2_min:
        return "immaterial"
    if all(hedged_apy[w] >= alt_apy[w] for w in ("TRAIN", "TEST")):
        return "hedge_pays"
    return "excise_better"


def census(axis: Sequence[str], rets: Mapping[str, Sequence[float]], books: Sequence[str],
           series: Mapping[str, Mapping[str, float]]) -> dict:
    eth = series["eth"]
    have = xlh.paired_axis(axis, dict(eth))
    if len(have) < xlh.MIN_PAIRED_DAYS:
        raise Unmeasured(f"пересечение оси панели с рядом цен {len(have)} < {xlh.MIN_PAIRED_DAYS}")
    if len(books) < 2:
        raise Unmeasured("книг меньше двух — альтернативы у доли нет")
    dates = [axis[i] for i in have]
    eth_r = [eth[dates[k]] / eth[dates[k - 1]] - 1.0 for k in range(1, len(dates))]
    idxs = [have[k] for k in range(1, len(dates))]
    ds = dates[1:]
    fund_all = xlh.align(dict(series.get("funding", {})), axis)
    fund = [fund_all[i] for i in idxs]
    tr = [k for k, d in enumerate(ds) if d <= xlh.SPLIT]
    te = [k for k, d in enumerate(ds) if d > xlh.SPLIT]
    xlh.require_straddle("#172 HCC", tr, te)
    windows = {"TRAIN": tr, "TEST": te, "FULL": list(range(len(ds)))}

    rows = []
    for b in books:
        br = [rets[b][i] for i in idxs]
        rest = [o for o in books if o != b]
        alt = [statistics.mean(rets[o][i] for o in rest) for i in idxs]
        try:
            st: Optional[Dict[str, float]] = beta_stats([eth_r[k] for k in tr], [br[k] for k in tr])
            reason = None
        except Unmeasured as exc:
            st, reason = None, str(exc)
        beta = st["beta"] if st else 0.0
        hb = hedged_book(br, eth_r, fund, beta=beta)
        hr = hb["returns"]
        perf = {w: {"book": rpe.perf([br[k] for k in sel]),
                    "hedged": rpe.perf([hr[k] for k in sel]),
                    "alt": rpe.perf([alt[k] for k in sel])} for w, sel in windows.items()}
        verdict = classify(st, {w: perf[w]["hedged"]["apy"] for w in perf},
                           {w: perf[w]["alt"]["apy"] for w in perf})
        rows.append({"book": b, "stats": st, "unmeasured_reason": reason, "perf": perf,
                     "funding_apy": hb["funding_sum"] / len(ds) * 365.0,
                     "funding_unmeasured_days": hb["funding_unmeasured_days"],
                     "verdict": verdict,
                     "gap_test": perf["TEST"]["hedged"]["apy"] - perf["TEST"]["alt"]["apy"]})
    counts: Dict[str, int] = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    return {"rows": rows, "counts": counts, "paired_days": len(ds), "axis": (ds[0], ds[-1]),
            "train_days": len(tr), "test_days": len(te)}


# ── #173 ────────────────────────────────────────────────────────────────────────────────────

def per_book_episodes(axis: Sequence[str], rets: Mapping[str, Sequence[float]],
                      books: Sequence[str]) -> Dict[str, dict]:
    out = {}
    for b in books:
        eps = xlh.slow_episodes(rets[b], axis)
        out[b] = {"episodes": eps, "n": len(eps),
                  "train": sum(1 for e in eps if e["start"] <= xlh.SPLIT),
                  "test": sum(1 for e in eps if e["start"] > xlh.SPLIT),
                  "qualifies": len(eps) >= xlh.MIN_EPISODES}
    return out


def bonferroni_percentile(k: int, alpha: float = FAMILY_ALPHA) -> Optional[float]:
    """Перцентиль семейного плацебо, нужный ОДНОЙ книге при k проверенных; k=0 ⇒ None."""
    return None if k <= 0 else 1.0 - alpha / k


def per_book_lead(axis: Sequence[str], rets: Mapping[str, Sequence[float]], books: Sequence[str],
                  series: Mapping[str, Mapping[str, float]], *, run_lead=None) -> dict:
    run_lead = run_lead or xlh.section_lead
    eps = per_book_episodes(axis, rets, books)
    tested = [b for b in books if eps[b]["qualifies"]]
    need = bonferroni_percentile(len(tested))
    results: Dict[str, dict] = {}
    for b in books:
        if not eps[b]["qualifies"]:
            results[b] = {"status": "unmeasured",
                          "reason": f"медленных эпизодов {eps[b]['n']} < {xlh.MIN_EPISODES}"}
            continue
        try:
            r = run_lead(axis, dict(rets), [b], dict(series))
        except Unmeasured as exc:
            results[b] = {"status": "unmeasured", "reason": str(exc)}
            continue
        per_h = {h: {"real_max_dev": v["real_max_dev"], "p95": v["placebo"]["p95"],
                     "percentile": v["real_percentile"], "best": v["best_feature"],
                     "best_auc": v["best_auc_full"],
                     "past_p95": v["real_max_dev"] > v["placebo"]["p95"],
                     "past_family": need is not None and v["real_percentile"] >= need}
                 for h, v in r["per_h"].items()}
        results[b] = {"status": "measured", "per_h": per_h,
                      "leads": [l["lead_days"] for l in r["leads"]]}
    return {"episodes": eps, "tested": tested, "need_percentile": need, "results": results,
            "total_episodes": sum(e["n"] for e in eps.values())}


# ── печать ──────────────────────────────────────────────────────────────────────────────────

def _pc(v: Optional[float]) -> str:
    return "—" if v is None else f"{v * 100:+.2f} %"


def print_census(c: dict) -> None:
    print(f"\n#172 HCC — перепись хедж-кандидатов: ось пар {c['axis'][0]} … {c['axis'][1]} "
          f"({c['paired_days']} д; TRAIN {c['train_days']} / TEST {c['test_days']})")
    print(f"  {'книга':<19}{'β':>8}{'t':>9}{'R²':>7}  {'хедж TR':>9}{'альт TR':>9}"
          f"{'хедж TE':>9}{'альт TE':>9}{'DD хедж TE':>11}{'fund/год':>9}  вердикт")
    for r in sorted(c["rows"], key=lambda r: -abs(r["stats"]["t"]) if r["stats"] else 0):
        s = r["stats"]
        p = r["perf"]
        bt = f"{s['beta']:+.4f}" if s else "—"
        tt = (f"{s['t']:+.1f}" if math.isfinite(s["t"]) else "±inf") if s else "—"
        r2 = f"{s['r2']:.3f}" if s else "—"
        print(f"  {r['book']:<19}{bt:>8}{tt:>9}{r2:>7}  {_pc(p['TRAIN']['hedged']['apy']):>9}"
              f"{_pc(p['TRAIN']['alt']['apy']):>9}{_pc(p['TEST']['hedged']['apy']):>9}"
              f"{_pc(p['TEST']['alt']['apy']):>9}{_pc(p['TEST']['hedged']['maxdd']):>11}"
              f"{_pc(r['funding_apy']):>9}  {r['verdict']}"
              + (f" ({r['unmeasured_reason']})" if r["unmeasured_reason"] else ""))
    print(f"  итог: {c['counts']}")


def print_pbe(p: dict) -> None:
    print(f"\n#173 PBE — медленные эпизоды поимённо (≥{xlh.SLOW_DAYS} д под водой глубже "
          f"{abs(xlh.SLOW_DEPTH) * 100:.0f} %): всего {p['total_episodes']}")
    for b, e in p["episodes"].items():
        spans = ", ".join(f"{x['start']}…{x['end']}" for x in e["episodes"])
        print(f"  {b:<19} {e['n']} (TRAIN {e['train']} / TEST {e['test']})  {spans}")
    need = p["need_percentile"]
    print(f"  проверено книг: {len(p['tested'])} → порог по книгам (Бонферрони) "
          f"{'—' if need is None else f'{need * 100:.1f} %'}")
    for b in p["tested"]:
        r = p["results"][b]
        if r["status"] != "measured":
            print(f"  {b}: НЕ ИЗМЕРЕНО — {r['reason']}")
            continue
        for h, v in sorted(r["per_h"].items()):
            print(f"  {b:<19} H={h:>3}  max|AUC−0.5| {v['real_max_dev']:.3f} · p95 {v['p95']:.3f}"
                  f" · перцентиль {v['percentile'] * 100:.1f} % · лучший {v['best']} "
                  f"(AUC {v['best_auc']:.3f}) · за p95: {'ДА' if v['past_p95'] else 'нет'} · "
                  f"за семейным: {'ДА' if v['past_family'] else 'нет'}")
        print(f"  {b:<19} опережение по эпизодам (дней): {r['leads']}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#172 HCC + #173 PBE")
    ap.add_argument("--section", choices=("census", "perbook", "all"), default="all")
    ap.add_argument("--panel-dir", default=None)
    ap.add_argument("--rates-dir", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    panel_dir = Path(args.panel_dir) if args.panel_dir else rpe.PANEL_DIR
    rates_dir = Path(args.rates_dir) if args.rates_dir else xlh.RATES_DIR
    print(f"[прибор] панель: {panel_dir}", file=sys.stderr)
    print(f"[прибор] экзогенные ряды: {rates_dir}", file=sys.stderr)
    try:
        axis, rets, books = rpe.plb_load(panel_dir)
        series = xlh.load_series(rates_dir)
        out: Dict[str, dict] = {}
        if args.section in ("census", "all"):
            out["census"] = census(axis, rets, books, series)
        if args.section in ("perbook", "all"):
            out["perbook"] = per_book_lead(axis, rets, books, series)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(out, indent=2, sort_keys=True, default=str))
        return 0
    print(f"Панель: {len(books)} книг, ось {axis[0]} … {axis[-1]} ({len(axis)} д); "
          f"шов {xlh.SPLIT}; пошлина {xlh.TOLL * 10000:.0f} bp")
    if "census" in out:
        print_census(out["census"])
    if "perbook" in out:
        print_pbe(out["perbook"])
    print("\nIS_ADVISORY=True · OUTSIDE_RISKPOLICY=True · на диск не записано ничего · "
          "RiskPolicy v1.0 и живой трек не тронуты")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
