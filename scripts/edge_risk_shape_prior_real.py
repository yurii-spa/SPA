#!/usr/bin/env python3
"""scripts/edge_risk_shape_prior_real.py — Idea #201 RSP-REAL.

ИСПОЛНЕНИЕ ЗАКАЗА #199: «Перемерить RSP на РЕАЛЬНОЙ панели 10 книг, где ранги формы назначены
независимо от рядов (и сравнить с #196 SHR и со статическим двойником)».

ЧТО ИМЕННО ЧИНИТ ЭТОТ ЗАМЕР. Вердикт #199 нёс оговорку (б) — ЦИКЛИЧНОСТЬ: порядок рангов формы
совпадал с порядком `shape_shock` в окнах КОД-ГЕНЕРИРУЕМОЙ фикстуры, а фикстуру строил тот же
автор, что и приоритет. «Ex-ante» там было верно по процедуре и неверно по независимости
источника. Здесь и ранг, и headline-доходность берутся из `data/aggressive_lab/<книга>/meta.json` —
сайдкаров РОСТЕРА, написанных до прогона харнесса и НЕ ЗАВИСЯЩИХ от `realized_series.jsonl`,
который харнесс наполнял из живых фидов. Реализованные ряды в веса не входят НИ ОДНИМ числом.

§A — ПРЕДПОСЫЛКА, верная независимо от вердикта §B: совпадает ли объявленный порядок рангов с
НАБЛЮДЁННЫМ порядком тяжести хвоста на этой панели. Если НЕ совпадает — приор действительно
ex-ante, и выигрыш (если он есть) не может быть цикличностью. Если совпадает — это надо сказать
вслух, а не спрятать: тогда дефект (б) #199 воспроизведён на новых данных.

§B — МЕХАНИЗМ: бьёт ли ранговый приор равный вес.

МЕРКА БЛОЧНАЯ (урок #194 — «это было две точки, а не свойство»): 4 непересекающихся блока по
180 дн. после разогрева; огрызок НЕ судится. Печатаются ОБА порога (урок #198 §A и его заказ п.1):
константа реестра 3,4 % — АДРЕС сравнения для #183…#196, её молча менять нельзя, — и НАБЛЮДАЕМЫЙ
порог из реального ряда `data/rates_desk/pendle_pt_history.json`.

ДАННЫЕ: РЕАЛЬНАЯ панель `data/aggressive_lab/*/realized_series.jsonl` (read-only КОПИЯ), блок
phase="backtest" — **[bt] [L1]**, НЕ реализованные результаты.

Advisory, stdlib-only, детерминировано. Не импортирует spa_core.execution / RiskPolicy / живой трек.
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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from edge_real_panel_ensemble import perf, plb_load  # noqa: E402
from edge_observed_hurdle_switch import blocks, hurdle_series  # noqa: E402

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

# ── объявлено ДО первого числа ────────────────────────────────────────────────────────────────────
# Ранговый приор тяжести МЕХАНИЗМА хвоста. Порядок взят ДОСЛОВНО из #199 и НЕ перенастраивается.
SHAPE_RANK = {"incentive_decay": 1, "il": 2, "funding_flip": 3, "depeg": 4, "liquidation": 5}
SHAPE_CAP = 0.40           # потолок на ФОРМУ (не на книгу) — как в #199
COST_BPS = 10.0            # 10 бп на единицу двустороннего оборота (как #198)
LEGACY_RWA_PCT = 3.4       # КОНСТАНТА-АДРЕС реестра для #183…#196 — не менять (заказ #198 п.1)
BLOCK_DAYS = 180
WARMUP = 30
BLOCKS_REQUIRED = 3        # из 4
IWL_LOOKBACK = 60          # окно «памяти о том, кто падал» (#195/#196), СТРОГО причинное
INVVOL_LOOKBACK = 30

PANEL_DIR = ROOT / "data" / "aggressive_lab"
HISTORY = ROOT / "data" / "rates_desk" / "pendle_pt_history.json"


# ── чтение РОСТЕРНЫХ сайдкаров: единственный источник весов ───────────────────────────────────────
def roster_meta(panel_dir: Path, books: Sequence[str]) -> Tuple[Dict[str, dict], List[str]]:
    """{книга: {risk_shape, headline_apy_pct}} из meta.json. Третий исход различим (инв. #17).

    Книга без сайдкара, без формы или без headline НЕ получает подставленного числа — она
    возвращается в списке `unmeasured` и не взвешивается вовсе.
    """
    meta: Dict[str, dict] = {}
    unmeasured: List[str] = []
    for b in books:
        p = panel_dir / b / "meta.json"
        if not p.exists():
            unmeasured.append(f"{b}: нет meta.json")
            continue
        try:
            raw = json.loads(p.read_text())
        except (ValueError, OSError) as exc:
            unmeasured.append(f"{b}: meta.json не прочитан ({type(exc).__name__})")
            continue
        shape, head = raw.get("risk_shape"), raw.get("headline_apy_pct")
        if shape not in SHAPE_RANK:
            unmeasured.append(f"{b}: форма {shape!r} вне объявленного приора")
            continue
        if head is None:
            unmeasured.append(f"{b}: headline_apy_pct отсутствует")
            continue
        meta[b] = {"risk_shape": str(shape), "headline_apy_pct": float(head)}
    return meta, unmeasured


def weights(meta: Dict[str, dict], rank: Dict[str, int]) -> Dict[str, float]:
    """w ∝ headline / rank², затем итеративный потолок НА ФОРМУ (избыток — pro rata). Как #199."""
    raw = {k: m["headline_apy_pct"] / rank[m["risk_shape"]] ** 2 for k, m in meta.items()}
    tot = sum(raw.values())
    if tot <= 0:
        raise ValueError("суммарный приор не положителен — отказываюсь звать это весами")
    w = {k: v / tot for k, v in raw.items()}
    for _ in range(80):
        by: Dict[str, float] = {}
        for k, m in meta.items():
            by[m["risk_shape"]] = by.get(m["risk_shape"], 0.0) + w[k]
        over = {s: t for s, t in by.items() if t > SHAPE_CAP + 1e-12}
        if not over:
            break
        free = [k for k, m in meta.items() if m["risk_shape"] not in over]
        if not free:
            break
        excess = 0.0
        for s, t in over.items():
            f = SHAPE_CAP / t
            for k, m in meta.items():
                if m["risk_shape"] == s:
                    excess += w[k] * (1 - f)
                    w[k] *= f
        free_tot = sum(w[k] for k in free)
        if free_tot <= 0:
            break
        for k in free:
            w[k] += excess * (w[k] / free_tot)
    return w


# ── §A: независим ли приор от НАБЛЮДЁННОЙ тяжести хвоста ──────────────────────────────────────────
def observed_severity(rets: Dict[str, List[float]], books: Sequence[str],
                      lo: int, hi: int) -> Dict[str, float]:
    """Наблюдённая тяжесть = максимальная просадка книги на срезе (в долях, положительная)."""
    out: Dict[str, float] = {}
    for b in books:
        eq, peak, mdd = 1.0, 1.0, 0.0
        for r in rets[b][lo:hi]:
            eq *= 1.0 + r
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        out[b] = abs(mdd)
    return out


def mark_census(rets: Dict[str, List[float]], books: Sequence[str],
                *, eps: float = 1e-7) -> Dict[str, Dict[str, object]]:
    """Сколько дней марка КАЖДОЙ книги вообще двигалась (ось #154 FMP / #174 MPX).

    Книга с неподвижной маркой не может иметь просадку ПО ПОСТРОЕНИЮ, а не по наблюдению:
    её риск этой осью НЕ НАБЛЮДАЕТСЯ. Без этого числа «просадка ниже» читалось бы как
    «риск ниже» — ровно подмена, запрещённая инвариантом честности.
    """
    out: Dict[str, Dict[str, object]] = {}
    for b in books:
        r = rets[b]
        moved = sum(1 for x in r if abs(x) > eps)
        down = sum(1 for x in r if x < -eps)
        out[b] = {"moved": moved, "down": down, "n": len(r),
                  "moved_pct": moved / len(r) * 100.0 if r else None,
                  "worst_day_pct": min(r) * 100.0 if r else None}
    return out


def _spearman(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    n = len(a)
    if n < 3:
        return None

    def ranks(v: Sequence[float]) -> List[float]:
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((ra[i] - ma) * (rb[i] - mb) for i in range(n))
    va = sum((x - ma) ** 2 for x in ra)
    vb = sum((x - mb) ** 2 for x in rb)
    if va <= 0 or vb <= 0:
        return None
    return cov / (va * vb) ** 0.5


def independence_census(meta: Dict[str, dict], rets: Dict[str, List[float]],
                        axis_len: int) -> Dict[str, object]:
    """§A: совпадает ли ОБЪЯВЛЕННЫЙ ранг с НАБЛЮДЁННОЙ просадкой. Это про ДЕФЕКТ (б) #199."""
    bks = sorted(meta)
    sev = observed_severity(rets, bks, 0, axis_len)
    declared = [float(SHAPE_RANK[meta[b]["risk_shape"]]) for b in bks]
    rho = _spearman(declared, [sev[b] for b in bks])
    # по ФОРМАМ: средняя наблюдённая просадка книг каждой формы
    by_shape: Dict[str, List[float]] = {}
    for b in bks:
        by_shape.setdefault(meta[b]["risk_shape"], []).append(sev[b])
    shape_mean = {s: statistics.mean(v) for s, v in by_shape.items()}
    obs_order = [s for s, _ in sorted(shape_mean.items(), key=lambda kv: kv[1])]
    dec_order = [s for s in sorted(shape_mean, key=lambda s: SHAPE_RANK[s])]
    return {"books": bks, "severity": sev, "rho": rho, "shape_mean": shape_mean,
            "observed_order": obs_order, "declared_order": dec_order,
            "orders_identical": obs_order == dec_order}


# ── сравниваемые правила ──────────────────────────────────────────────────────────────────────────
def iwl_weights(rets: Dict[str, List[float]], books: Sequence[str], end: int,
                *, lookback: int = IWL_LOOKBACK, floor: float = 1e-4) -> Dict[str, float]:
    """#195/#196 «память о том, кто падал»: w ∝ 1 / худшая прожитая потеря. СТРОГО причинно."""
    lo = max(0, end - lookback)
    if end - lo < 5:
        return {b: 1.0 / len(books) for b in books}
    raw = {b: 1.0 / max(-min(list(rets[b][lo:end]) + [0.0]), floor) for b in books}
    tot = sum(raw.values())
    return {b: raw[b] / tot for b in books}


def invvol_weights(rets: Dict[str, List[float]], books: Sequence[str], end: int,
                   *, lookback: int = INVVOL_LOOKBACK, floor: float = 1e-5) -> Dict[str, float]:
    lo = max(0, end - lookback)
    if end - lo < 5:
        return {b: 1.0 / len(books) for b in books}
    raw = {}
    for b in books:
        win = rets[b][lo:end]
        raw[b] = 1.0 / max(statistics.pstdev(win) if len(win) > 1 else 0.0, floor)
    tot = sum(raw.values())
    return {b: raw[b] / tot for b in books}


def run_static(rets: Dict[str, List[float]], w: Dict[str, float], lo: int, hi: int,
               *, cost_bps: float = COST_BPS) -> Tuple[List[float], float]:
    """Ежедневный ребаланс к СТАТИЧНЫМ целям. Оборот от дрейфа внутри дня — платится."""
    out: List[float] = []
    turn = 0.0
    bks = sorted(w)
    for i in range(lo, hi):
        port = sum(w[b] * rets[b][i] for b in bks)
        # дрейф: доля книги после дня, до возврата к цели
        if 1.0 + port > 0:
            drift = {b: w[b] * (1.0 + rets[b][i]) / (1.0 + port) for b in bks}
            t = sum(abs(drift[b] - w[b]) for b in bks)
        else:
            t = 0.0
        turn += t
        out.append(port - t * cost_bps / 10_000.0)
    return out, turn


def run_dynamic(rets: Dict[str, List[float]], books: Sequence[str], lo: int, hi: int,
                kind: str, *, cost_bps: float = COST_BPS) -> Tuple[List[float], float]:
    out: List[float] = []
    turn = 0.0
    prev: Optional[Dict[str, float]] = None
    for i in range(lo, hi):
        w = iwl_weights(rets, books, i) if kind == "iwl" else invvol_weights(rets, books, i)
        t = sum(abs(w[b] - prev[b]) for b in books) if prev else 0.0
        turn += t
        out.append(sum(w[b] * rets[b][i] for b in books) - t * cost_bps / 10_000.0)
        prev = w
    return out, turn


def arm_metrics(r: Sequence[float], turn: float, n: int) -> Dict[str, object]:
    p = perf(list(r))
    dd = abs(p["maxdd"]) * 100.0
    apy = p["apy"] * 100.0
    return {"apy": apy, "dd": dd, "calmar": (apy / dd) if dd > 1e-12 else None,
            "turnover_yr": turn * 365.0 / n if n else None}


def evaluate(panel_dir: Path, history: Path) -> Dict[str, object]:
    axis, rets, books = plb_load(panel_dir)
    meta, unmeasured = roster_meta(panel_dir, books)
    if len(meta) < 3:
        raise RuntimeError(f"ростерных сайдкаров {len(meta)} — судить нечего: {unmeasured}")
    bks = sorted(meta)

    # наблюдаемый порог (#198 §A) — печатается РЯДОМ с константой, не вместо неё
    hur: Dict[str, float] = {}
    hurdle_note = ""
    try:
        hur = hurdle_series(history)
    except (OSError, ValueError) as exc:
        hurdle_note = f"НЕ ИЗМЕРЕНО: ряд ставок не прочитан ({type(exc).__name__})"
    on_axis = [hur[d] * 100.0 for d in axis if d in hur]
    observed = {
        "coverage": f"{len(on_axis)}/{len(axis)}",
        "median": statistics.median(on_axis) if on_axis else None,
        "note": hurdle_note or ("" if on_axis else "НЕ ИЗМЕРЕНО: ни одной котировки на оси панели"),
    }

    placebo_rank = {s: 6 - r for s, r in SHAPE_RANK.items()}
    swap_rank = dict(SHAPE_RANK, depeg=5, liquidation=4)
    static_arms = {
        "EW": {b: 1.0 / len(bks) for b in bks},
        "RSP": weights(meta, SHAPE_RANK),
        "RSP_swap(dep<->liq)": weights(meta, swap_rank),
        "PLACEBO(reversed)": weights(meta, placebo_rank),
    }

    blk, tail = blocks(len(axis), warmup=WARMUP, size=BLOCK_DAYS)
    rows: List[Dict[str, object]] = []
    for bi, (lo, hi) in enumerate(blk, 1):
        res: Dict[str, Dict[str, object]] = {}
        for name, w in static_arms.items():
            r, t = run_static(rets, w, lo, hi)
            res[name] = arm_metrics(r, t, hi - lo)
        for kind, label in (("iwl", "IWL(#195/#196 память)"), ("invvol", "INV-VOL")):
            r, t = run_dynamic(rets, bks, lo, hi, kind)
            res[label] = arm_metrics(r, t, hi - lo)
        rows.append({"block": bi, "from": axis[lo], "to": axis[hi - 1], "res": res})

    # приёмка, объявленная ДО чисел
    not_worse = sum(1 for r in rows
                    if r["res"]["RSP"]["apy"] >= r["res"]["EW"]["apy"]
                    and r["res"]["RSP"]["dd"] <= r["res"]["EW"]["dd"])
    beats_placebo = sum(1 for r in rows
                        if r["res"]["RSP"]["dd"] < r["res"]["PLACEBO(reversed)"]["dd"]
                        and r["res"]["RSP"]["apy"] > r["res"]["PLACEBO(reversed)"]["apy"])
    placebo_not_worse = sum(1 for r in rows
                            if r["res"]["PLACEBO(reversed)"]["apy"] >= r["res"]["EW"]["apy"]
                            and r["res"]["PLACEBO(reversed)"]["dd"] <= r["res"]["EW"]["dd"])
    full: Dict[str, Dict[str, object]] = {}
    for name, w in static_arms.items():
        r, t = run_static(rets, w, WARMUP, len(axis))
        full[name] = arm_metrics(r, t, len(axis) - WARMUP)
    for kind, label in (("iwl", "IWL(#195/#196 память)"), ("invvol", "INV-VOL")):
        r, t = run_dynamic(rets, bks, WARMUP, len(axis), kind)
        full[label] = arm_metrics(r, t, len(axis) - WARMUP)

    return {
        "axis": (axis[0], axis[-1], len(axis)),
        "books": bks, "unmeasured": unmeasured, "meta": meta,
        "weights": static_arms, "blocks": rows, "tail_days": tail, "full": full,
        "independence": independence_census(meta, rets, len(axis)),
        "observed_hurdle": observed, "legacy_hurdle": LEGACY_RWA_PCT,
        "marks": mark_census(rets, bks), "placebo_not_worse_than_ew": placebo_not_worse,
        "accept": {"not_worse_than_ew": not_worse, "beats_placebo": beats_placebo,
                   "required": BLOCKS_REQUIRED, "of": len(rows),
                   "passed": not_worse >= BLOCKS_REQUIRED and beats_placebo >= BLOCKS_REQUIRED},
    }


def _cal(v: Optional[float]) -> str:
    return f"{v:5.2f}" if v is not None else "ОТКАЗАН(DD=0)"


def report(a: Dict[str, object]) -> List[str]:
    out: List[str] = []
    lo, hi, n = a["axis"]
    out.append(f"#201 RSP-REAL [bt] [L1] · ось {lo}…{hi} ({n} дн.) · книг {len(a['books'])}")
    if a["unmeasured"]:
        out.append("НЕ ИЗМЕРЕНО (веса не назначены): " + "; ".join(a["unmeasured"]))
    ind = a["independence"]
    out.append("")
    out.append("§A НЕЗАВИСИМОСТЬ ПРИОРА ОТ НАБЛЮДЁННОЙ ТЯЖЕСТИ (дефект (б) #199)")
    out.append(f"  объявленный порядок форм : {' < '.join(ind['declared_order'])}")
    out.append(f"  НАБЛЮДЁННЫЙ порядок форм : {' < '.join(ind['observed_order'])}")
    rho = ind["rho"]
    out.append(f"  Spearman(ранг, просадка) = {rho if rho is None else round(rho, 3)}"
               f"  · порядки совпадают: {'ДА' if ind['orders_identical'] else 'НЕТ'}")
    for b in ind["books"]:
        m = a["meta"][b]
        out.append(f"    {b:20s} ранг {SHAPE_RANK[m['risk_shape']]} ({m['risk_shape']:16s})"
                   f" headline {m['headline_apy_pct']:5.1f}%  наблюдённая maxDD "
                   f"{ind['severity'][b] * 100:6.2f}%")
    oh = a["observed_hurdle"]
    out.append("")
    out.append(f"  порог-КОНСТАНТА реестра (адрес #183…#196): {a['legacy_hurdle']:.2f} %")
    if oh["median"] is None:
        out.append(f"  порог НАБЛЮДАЕМЫЙ: {oh['note']}")
    else:
        out.append(f"  порог НАБЛЮДАЕМЫЙ (медиана, #198 §A): {oh['median']:.2f} %"
                   f" · покрытие {oh['coverage']}")
    out.append("")
    out.append("§B МЕХАНИЗМ — БЛОЧНО (4 непересекающихся по 180 дн.; огрызок "
               f"{a['tail_days']} дн. НЕ судится)")
    for r in a["blocks"]:
        out.append(f"  блок {r['block']} · {r['from']}…{r['to']}")
        for name, v in r["res"].items():
            out.append(f"     {name:24s} APY {v['apy']:7.2f} %  maxDD {v['dd']:6.2f} %  "
                       f"Calmar {_cal(v['calmar'])}  оборот/год {v['turnover_yr']:6.1f}")
    out.append("")
    out.append("ПОЛНЫЙ ОТРЕЗОК (in-sample, справочно — вердикт НЕ на нём)")
    for name, v in a["full"].items():
        out.append(f"     {name:24s} APY {v['apy']:7.2f} %  maxDD {v['dd']:6.2f} %  "
                   f"Calmar {_cal(v['calmar'])}  оборот/год {v['turnover_yr']:6.1f}")
    out.append("")
    out.append("ВЕСА (статичные, из meta.json; реализованные ряды НЕ участвуют)")
    for name, w in a["weights"].items():
        out.append(f"     {name:24s} " + " ".join(f"{k}:{v:.3f}" for k, v in sorted(w.items())))
    out.append("")
    out.append("§C ЧТО ИМЕННО НЕСЁТ НИЗКУЮ ПРОСАДКУ — ПОДВИЖНОСТЬ МАРКИ (#154 FMP / #174 MPX)")
    out.append("   книга                 двигалась   вниз   доля дв.   худший день   вес RSP")
    rsp_w = a["weights"]["RSP"]
    for b in sorted(a["marks"]):
        m = a["marks"][b]
        out.append(f"     {b:20s} {m['moved']:9d} {m['down']:6d} {m['moved_pct']:8.1f}% "
                   f"{m['worst_day_pct']:12.2f}% {rsp_w[b] * 100:8.1f}%")
    frozen = [b for b, m in a["marks"].items() if m["down"] == 0]
    w_frozen = sum(rsp_w[b] for b in frozen)
    out.append(f"   книг БЕЗ ЕДИНОГО дня вниз: {len(frozen)} ({', '.join(sorted(frozen))})"
               f" · их суммарный вес в RSP: {w_frozen * 100:.1f} %")
    ac = a["accept"]
    out.append("")
    out.append(f"ПРИЁМКА (объявлена до чисел): не хуже EW по ОБЕИМ осям "
               f"{ac['not_worse_than_ew']}/{ac['of']} · лучше ПЛАЦЕБО по обеим "
               f"{ac['beats_placebo']}/{ac['of']} · требуется {ac['required']}/{ac['of']} "
               f"⇒ {'ПРОЙДЕНА' if ac['passed'] else 'НЕ ПРОЙДЕНА'}")
    out.append(f"КОНТРОЛЬ НАПРАВЛЕНИЯ: ПЛАЦЕБО (обратные ранги) не хуже EW по обеим осям "
               f"{a['placebo_not_worse_than_ew']}/{ac['of']} против {ac['not_worse_than_ew']}/"
               f"{ac['of']} у RSP — приор ИНФОРМАТИВЕН только если это число МЕНЬШЕ")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Idea #201 RSP-REAL — ранговый приор формы на РЕАЛЬНОЙ панели")
    ap.add_argument("--panel-dir", type=Path, default=PANEL_DIR)
    ap.add_argument("--history", type=Path, default=HISTORY)
    a = ap.parse_args(argv)
    if not a.panel_dir.exists():
        print(f"НЕ ИЗМЕРЕНО: панели нет по пути {a.panel_dir}", file=sys.stderr)
        return 2
    try:
        res = evaluate(a.panel_dir, a.history)
    except (RuntimeError, ValueError) as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    print("\n".join(report(res)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
