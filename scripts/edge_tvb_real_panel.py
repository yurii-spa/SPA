#!/usr/bin/env python3
"""#180 TVB-REAL — TVB (#179) на РЕАЛЬНОЙ панели и выбор опоры тремя знаменателями.

IS_ADVISORY = True · OUTSIDE_RISKPOLICY = True · LLM_FORBIDDEN = True
Доказательство: [bt] [L1] — реальная панель `data/aggressive_lab` (phase="backtest"),
ни одного live/forward дня. Капитал не двигается, RiskPolicy v1.0 не читается.

Исполняет два заказа реестра `docs/DYNAMIC_LEVERAGE_GUARDIAN.md`:

* **#179 п. 1** — прогнать TVB (`вес ∝ active_fraction × max(IR, 0)`) на реальной
  панели, где `active_fraction` якобы различается между книгами; приёмка заказа:
  «прибор печатает active_fraction каждой книги до вычисления IR, и суммарный вес
  книг с af < 0.05 равен нулю».
* **#178 п. 1** — спросить, какой рукав возьмёт ПРИЧИННЫЙ отбор (только TRAIN), когда
  книга с ненаблюдённой просадкой не может получить бесконечный счёт; приёмка:
  «прибор печатает выбор отбора при трёх разных знаменателях и называет, меняется
  ли опора».

Пороги объявлены ДО первого числа и в ходе работы не менялись:
  K_DOWN = 20 дней вниз в окне отбора · DD_FLOOR = 96 bp (пошлина входа, #129) ·
  CAP = 40 % на книгу · EPS = 1e-7 (порог «марка двигалась», как у #179).

Двери: панель — `edge_pbtrw_prescreen.load_real_panel` (→ `plb_load`, fail-CLOSED);
геометрия «static #3» (25 % рисковый рукав · 50 % ставки · 25 % RWA) —
`edge_pbtrw_prescreen.portfolio_curve`; метрики и шов — `edge_btrw_crisis_memory`.
Своих копий чтения, геометрии и метрик здесь нет.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True
LLM_FORBIDDEN = True

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import edge_btrw_crisis_memory as btrw176  # noqa: E402
from scripts import edge_pbtrw_prescreen as pbtrw  # noqa: E402

K_DOWN = 20
DD_FLOOR = 0.0096
CAP = 0.40
EPS = 1e-7
AF_ZERO = 0.05            # порог приёмки заказа #179
BASELINE_ARM = pbtrw.BASELINE_ARM
SPLITS = pbtrw.REAL_SPLITS
DENOMINATORS = ("calmar_refuse", "calmar_admit", "ir", "gated_calmar")


# ── статистика книги в окне [lo, hi) индексов дневных возвратов ────────────────
def book_stats(rets: Sequence[float], lo: int, hi: int) -> dict:
    """Что книга показала в окне. Calmar = None, если просадка НЕ НАБЛЮДЕНА (инв. #17)."""
    win = list(rets[lo:hi])
    n = len(win)
    if n < 2:
        raise ValueError(f"окно из {n} дней — судить нечего")
    eq, peak, mdd = 1.0, 1.0, 0.0
    for r in win:
        eq *= 1.0 + r
        peak = max(peak, eq)
        mdd = max(mdd, (peak - eq) / peak)
    apy = eq ** (365.0 / n) - 1.0
    mean = sum(win) / n
    var = sum((r - mean) ** 2 for r in win) / (n - 1)
    std = math.sqrt(var)
    return {
        "n": n,
        "af": sum(1 for r in win if abs(r) > EPS) / n,
        "distinct": len({round(r, 12) for r in win}),
        "down_days": sum(1 for r in win if r < -EPS),
        "std": std,
        # IR при нулевой дисперсии НЕ число — третий исход, а не 1e-9 в знаменателе
        "ir": (mean / std) if std > 0 else None,
        "apy": apy,
        "max_dd": mdd,
        "calmar": (apy / mdd) if mdd > 0 else None,
    }


def window_bounds(dates: Sequence[datetime.date], split: str) -> tuple:
    """TRAIN = возвраты [1, idx), TEST = [idx, len). Шов обязан лежать ВНУТРИ оси."""
    s = datetime.date.fromisoformat(split)
    idx = next((i for i, d in enumerate(dates) if d >= s), None)
    if idx is None or idx < 3 or idx > len(dates) - 3:
        raise ValueError(f"шов {split} не лежит внутри оси {dates[0]}…{dates[-1]}")
    return (1, idx), (idx, len(dates))


# ── #179 TVB дословно (формула записи #179; IR при std=0 — как там, 1e-9) ─────
def tvb_179_weights(stats: Dict[str, dict]) -> Dict[str, float]:
    scores = {}
    for b, s in stats.items():
        ir = s["ir"] if s["ir"] is not None else ((s["apy"] > 0) and 1e12 or 0.0)
        scores[b] = s["af"] * max(ir, 0.0)
    tot = sum(scores.values())
    if tot <= 0:
        return {b: 0.0 for b in stats}
    return {b: v / tot for b, v in scores.items()}


# ── зрелость окна отбора: книга обязана ПОКАЗАТЬ хвост, чтобы её судить ─────────
def mature(s: dict, k_down: int = K_DOWN, dd_floor: float = DD_FLOOR) -> bool:
    """Книга ЗРЕЛА, если её хвост НАБЛЮДЁН: K дней вниз И просадка выше пошлины входа.

    Пороги — ВХОД с умолчаниями #180 (K_DOWN=20, DD_FLOOR=96 bp), а не модульные константы:
    #181 MTG меряет чувствительность вывода к ним и зовёт ЭТУ дверь с сеткой значений.
    Своей копии предиката у #181 нет — иначе две мерки зрелости разошлись бы при первой
    же правке одной из них. Умолчания оставлены ровно теми, что объявлены в #180, поэтому
    вывод #180 воспроизводится байт-в-байт (сверка md5 в приёмке #181).
    """
    return s["down_days"] >= k_down and s["max_dd"] >= dd_floor


def select_arm(stats: Dict[str, dict], denom: str,
               k_down: int = K_DOWN, dd_floor: float = DD_FLOOR) -> tuple:
    """Причинный выбор ОДНОГО рукава по TRAIN. → (рукав | None, причина)."""
    if denom == "calmar_refuse":
        # политика `refuse` #177/#178: ненаблюдённая просадка ⇒ книга не судится
        key = {b: s["calmar"] for b, s in stats.items() if s["calmar"] is not None}
    elif denom == "calmar_admit":
        # политика `admit` #177: ненаблюдённая просадка = бесконечный счёт
        key = {b: (math.inf if s["calmar"] is None and s["apy"] > 0
                   else (s["calmar"] if s["calmar"] is not None else -math.inf))
               for b, s in stats.items()}
    elif denom == "ir":
        key = {b: s["ir"] for b, s in stats.items() if s["ir"] is not None}
    elif denom == "gated_calmar":
        key = {b: s["calmar"] for b, s in stats.items() if mature(s, k_down, dd_floor)}
    else:
        raise ValueError(f"знаменатель {denom!r} не объявлен")
    if not key:
        return None, "ни одна книга не прошла условие знаменателя"
    best = max(sorted(key), key=lambda b: key[b])
    return best, f"{denom}={key[best]:.4g}"


def capped(raw: Dict[str, float], cap: float) -> Dict[str, float]:
    """Нормировать и срезать сверху `cap` с перераспределением; невозможно ⇒ остаток кэшем."""
    w = {b: v for b, v in raw.items() if v > 0}
    if not w:
        return {}
    tot = sum(w.values())
    w = {b: v / tot for b, v in w.items()}
    for _ in range(len(w) + 1):
        over = {b for b, v in w.items() if v > cap + 1e-12}
        if not over:
            break
        free = 1.0 - cap * len(over)
        rest = {b: v for b, v in w.items() if b not in over}
        rs = sum(rest.values())
        w = {b: cap for b in over}
        if rs > 0 and free > 0:
            w.update({b: v / rs * free for b, v in rest.items()})
    return {b: min(v, cap) for b, v in w.items()}   # n·cap < 1 ⇒ недобор остаётся кэшем


def gated_ir_weights(stats: Dict[str, dict], k_down: int = K_DOWN,
                     dd_floor: float = DD_FLOOR, cap: float = CAP) -> Dict[str, float]:
    """TVB-G: вес ∝ max(IR,0) ТОЛЬКО среди зрелых книг, потолок CAP. Пусто ⇒ {}."""
    return capped({b: max(s["ir"] or 0.0, 0.0)
                   for b, s in stats.items() if mature(s, k_down, dd_floor)}, cap)


# ── оценка в геометрии static #3 ──────────────────────────────────────────────
def evaluate(dates, returns, weights: Dict[str, float], split: str) -> dict:
    eq = pbtrw.portfolio_curve(dates, returns, lambda i: weights)
    (tr, trd), (te, ted) = btrw176._split(eq, dates, split)
    out = {"train": btrw176._perf(tr, trd), "test": btrw176._perf(te, ted)}
    # пошлина входа — пол измеримости просадки (#129); 25 % кармана её не отменяет
    out["test_dd_measurable"] = out["test"]["dd"] >= DD_FLOOR * 100.0
    return out


def run(panel_dir: Path) -> dict:
    dates, returns, books = pbtrw.load_real_panel(panel_dir)
    res: dict = {"panel_dir": str(panel_dir), "books": books,
                 "axis": [str(dates[0]), str(dates[-1]), len(dates)],
                 "gates": {"K_DOWN": K_DOWN, "DD_FLOOR": DD_FLOOR, "CAP": CAP, "EPS": EPS},
                 "seams": {}}
    for split in SPLITS:
        (tlo, thi), (slo, shi) = window_bounds(dates, split)
        tr = {b: book_stats(returns[b], tlo, thi) for b in books}
        te = {b: book_stats(returns[b], slo, shi) for b in books}
        w179 = tvb_179_weights(tr)
        wg = gated_ir_weights(tr)
        mature_books = sorted(b for b in books if mature(tr[b]))
        ew_mature = {b: 1.0 / len(mature_books) for b in mature_books} if mature_books else {}
        sel = {d: select_arm(tr, d) for d in DENOMINATORS}
        seam = {
            "train": tr, "test": te,
            "tvb179": {"weights": w179,
                       "weight_af_lt_005": sum(w for b, w in w179.items() if tr[b]["af"] < AF_ZERO),
                       "eval": evaluate(dates, returns, w179, split)},
            "tvb_gated": {"weights": wg, "cash_share": round(1.0 - sum(wg.values()), 6),
                          "eval": evaluate(dates, returns, wg, split) if wg else None},
            "ew_mature": {"books": mature_books,
                          "eval": evaluate(dates, returns, ew_mature, split) if ew_mature else None},
            "static3": evaluate(dates, returns, {BASELINE_ARM: 1.0}, split),
            "selection": {d: {"arm": a, "why": why,
                              "is_anchor": a == BASELINE_ARM,
                              "eval": evaluate(dates, returns, {a: 1.0}, split) if a else None}
                          for d, (a, why) in sel.items()},
            "single_arms": {b: evaluate(dates, returns, {b: 1.0}, split) for b in books},
        }
        res["seams"][split] = seam
    return res


# ── печать ────────────────────────────────────────────────────────────────────
def _f(x, nd=2, pct=False):
    if x is None:
        return "НЕ ИЗМЕРИМ"
    if isinstance(x, float) and math.isinf(x):
        return "∞"
    return f"{x * 100:.{nd}f} %" if pct else f"{x:.{nd}f}"


def _ev(e) -> str:
    if e is None:
        return "— (пусто ⇒ кэш)"
    t = e["test"]
    flag = "" if e["test_dd_measurable"] else "  ⚠ просадка < пошлины ⇒ Calmar НЕ риск-мера"
    return (f"TEST APY {t['apy']:+.2f} % · maxDD {t['dd']:.2f} % · Calmar {_f(t['calmar'])}"
            f" | TRAIN APY {e['train']['apy']:+.2f} %{flag}")


def print_report(r: dict) -> None:
    print("#180 TVB-REAL [bt] [L1] · IS_ADVISORY · OUTSIDE_RISKPOLICY")
    print(f"панель: {r['panel_dir']} · ось {r['axis'][0]}…{r['axis'][1]} ({r['axis'][2]} дн.)")
    print(f"пороги (объявлены ДО замера): {r['gates']}")
    for split, s in r["seams"].items():
        print(f"\n=== шов {split} ===")
        print("§1 TRAIN-статистика ДО вычисления IR (af · разных возвратов · дней вниз · std · IR · maxDD):")
        for b in sorted(s["train"], key=lambda b: -s["train"][b]["af"]):
            t = s["train"][b]
            print(f"  {b:18s} af={t['af']:.3f} distinct={t['distinct']:4d} down={t['down_days']:4d} "
                  f"std={t['std']:.2e} IR={_f(t['ir'], 4)} maxDD={_f(t['max_dd'], 3, True)} "
                  f"{'ЗРЕЛАЯ' if mature(t) else ''}")
        w = s["tvb179"]["weights"]
        print("§2 TVB #179 дословно — веса:",
              ", ".join(f"{b} {v * 100:.2f} %" for b, v in sorted(w.items(), key=lambda x: -x[1]) if v > 1e-4))
        print(f"   приёмка #179: вес книг с af<0.05 = {s['tvb179']['weight_af_lt_005']:.6f}")
        print("   ", _ev(s["tvb179"]["eval"]))
        print("§3 выбор опоры тремя знаменателями (только TRAIN):")
        for d, v in s["selection"].items():
            print(f"   {d:13s} → {v['arm']} ({v['why']}) {'= опора' if v['is_anchor'] else '≠ опора'}")
            print("                ", _ev(v["eval"]))
        print("§4 сравнение в геометрии static #3 (25/50/25):")
        print("   static #3       ", _ev(s["static3"]))
        print(f"   TVB-G (кэш {s['tvb_gated']['cash_share'] * 100:.1f} %):",
              ", ".join(f"{b} {v * 100:.1f} %" for b, v in s["tvb_gated"]["weights"].items()))
        print("                   ", _ev(s["tvb_gated"]["eval"]))
        print(f"   EW-зрелые {s['ew_mature']['books']}")
        print("                   ", _ev(s["ew_mature"]["eval"]))
        print("   одиночные рукава (контроль oracle/anti-oracle):")
        for b, e in sorted(s["single_arms"].items(), key=lambda x: -x[1]["test"]["apy"]):
            print(f"     {b:18s}", _ev(e))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--panel-dir", default=None,
                    help="каталог реальной панели; не назван ⇒ data/aggressive_lab дерева прибора (печатается)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    panel = Path(a.panel_dir) if a.panel_dir else ROOT / "data" / "aggressive_lab"
    try:
        r = run(panel)
    except Exception as exc:                      # noqa: BLE001 — причина печатается
        print(f"НЕ ИЗМЕРЕНО: панель {panel}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, ensure_ascii=False, default=str, indent=1))
    else:
        print_report(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
