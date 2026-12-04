#!/usr/bin/env python3
"""
scripts/edge_pbtrw_prescreen.py — идеи #177 (PBTRW) и #178 (SB3) реестра
docs/DYNAMIC_LEVERAGE_GUARDIAN.md.

ИСПОЛНЕНИЕ ЗАКАЗА #176 (дословно): «BTRW с pre-screened корзиной (только стратегии
с backtest Calmar > пороговый). При n=1 — static #3. При n=2 (добавить susde_spot) —
измерить, есть ли немонотонный максимум. Приёмка: новый прибор печатает сетку
(порог Calmar 0,5 / 1,0 / 1,5 / 2,0) × (n стратегий) — и честно называет, при каких
параметрах BTRW превосходит static #3.»

ДВЕ РАЗНЫЕ ВЕЩИ МЕРЯЮТСЯ ЗДЕСЬ, И ИХ НЕЛЬЗЯ ПУТАТЬ.

  #177 PBTRW — отбор корзины порогом Calmar, затем BTRW внутри неё.
      Отбор считается в ДВУХ режимах, и это несущая половина прибора:
        screen=full  — Calmar по ВСЕЙ оси (дословная формулировка заказа; это
                       ПОДГЛЯДЫВАНИЕ: порог знает TEST-половину) → помечено [lookahead];
        screen=train — Calmar ТОЛЬКО по дням до шва OOS (причинно) → это и есть
                       единственное число, которым позволено судить вне выборки.
      Разница между двумя режимами и есть цена подглядывания в отборе.

  #178 SB3 — вопрос о САМОМ baseline: «static #3» (один рукав susde_dn, 25 %) служит
      опорой 60 строкам реестра. Выбран ли этот рукав ПРИЧИННО — то есть взял бы его
      отбор, видящий только TRAIN, — или это подглядывающий выбор, и тогда все
      сравнения «X против static #3» систематически смещены? Контроли те же, что у
      #136: oracle (лучший на TEST) и anti-oracle (худший на TEST).

ТРЕТИЙ ИСХОД (инв. #17) ОБЪЯВЛЕН У ДВУХ ВЕЛИЧИН.
  1. Calmar рукава, у которого в окне отбора НЕ НАБЛЮДЕНО ни одного дня вниз, —
     НЕ бесконечность и не ноль, а **НЕ ИЗМЕРЕН**. Такой рукав допускается или не
     допускается ОБЪЯВЛЕННОЙ политикой (`admit` / `refuse`), и прибор печатает ОБЕ:
     выбор политики — решение, а не умолчание, и прятать его за одним числом нельзя.
  2. ПУСТАЯ корзина (порог отсёк всех) не даёт нуля и не даёт чисел кэша: клетка
     сетки честно печатает «корзина ПУСТА ⇒ НЕ ИЗМЕРЕНО».

ПЕРЕИСПОЛЬЗОВАНИЕ, А НЕ КОПИЯ. Фикстура, построение возвратов, метрики, шов и
кризисные окна ИМПОРТИРОВАНЫ из `scripts/edge_btrw_crisis_memory.py` (прибор #176).
Своей копии `_perf`/`_split`/`_build_returns` здесь нет намеренно: разойдись она —
прибор #177 сравнивал бы свои числа с числами, посчитанными иначе, и «превосходит
static #3» стало бы утверждением о двух разных линейках.

Всё advisory / paper-only / OUTSIDE_RISKPOLICY. Живой трек не открывается,
RiskPolicy v1.0 не читается и не меняется. stdlib-only, детерминированно.
LLM FORBIDDEN.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# ЕДИНСТВЕННАЯ дверь к фикстуре, возвратам, метрикам и шву — прибор #176.
from scripts import edge_btrw_crisis_memory as btrw176  # noqa: E402

STRATEGIES: List[str] = list(btrw176.STRATEGIES)
OOS_SPLIT: str = btrw176.OOS_SPLIT
RISKY_FRAC: float = btrw176.RISKY_FRAC
RATES_FRAC: float = btrw176.RATES_FRAC
RWA_FRAC: float = btrw176.RWA_FRAC
RATES_DAILY: float = btrw176.RATES_DAILY
RWA_DAILY: float = btrw176.RWA_DAILY

# Сетка порогов ЗАФИКСИРОВАНА ДО первого числа (формулировка заказа #176).
THRESHOLDS: Tuple[float, ...] = (0.5, 1.0, 1.5, 2.0)

# Политики для рукава с НЕ ИЗМЕРЕННЫМ Calmar (ни одного дня вниз в окне отбора).
UNMEASURED_POLICIES: Tuple[str, ...] = ("refuse", "admit")

BASELINE_ARM = "susde_dn"   # рукав, который реестр называет «static #3»


# ── вспомогательное: равновесная/одноручная/BTRW доходность портфеля ───────────
def portfolio_curve(
    dates: Sequence[datetime.date],
    returns: Dict[str, List[float]],
    weights_fn,
) -> List[float]:
    """Общая проводка портфеля: 25 % рисковый рукав + 50 % ставки + 25 % RWA.

    `weights_fn(i)` отдаёт словарь веса по рукавам на день i (сумма ≤ 1).
    """
    eq = [100_000.0]
    for i in range(1, len(dates)):
        w = weights_fn(i)
        risky = sum(w.get(s, 0.0) * returns[s][i] for s in returns)
        port = RISKY_FRAC * risky + RATES_FRAC * RATES_DAILY + RWA_FRAC * RWA_DAILY
        eq.append(eq[-1] * (1.0 + port))
    return eq


def single_arm_curve(
    dates: Sequence[datetime.date],
    returns: Dict[str, List[float]],
    arm: str,
) -> List[float]:
    """Портфель с ОДНИМ рисковым рукавом — геометрия «static #3»."""
    return portfolio_curve(dates, returns, lambda i: {arm: 1.0})


def arm_equity(returns: List[float]) -> List[float]:
    """Кривая самого рукава (без кармана), от 100 000; нужна ТОЛЬКО для отбора."""
    eq = [100_000.0]
    for r in returns[1:]:
        eq.append(eq[-1] * (1.0 + r))
    return eq


# ── отбор: Calmar рукава в окне, с объявленным третьим исходом ─────────────────
def screen_arms(
    dates: Sequence[datetime.date],
    returns: Dict[str, List[float]],
    upto: Optional[str] = None,
) -> Dict[str, dict]:
    """Calmar каждого рукава в окне отбора.

    `upto=None` — вся ось (ПОДГЛЯДЫВАЮЩИЙ режим заказа).
    `upto="YYYY-MM-DD"` — только дни СТРОГО до этой даты (причинный режим).

    Исходы у каждого рукава ТРИ и они различимы:
      measured=True            — Calmar посчитан (была просадка);
      measured=False, reason   — просадки в окне НЕ НАБЛЮДЕНО ⇒ Calmar НЕ ИЗМЕРЕН;
      measured=False, reason   — дней в окне меньше двух ⇒ НЕ ИЗМЕРЕН.
    """
    if upto is None:
        idx = len(dates)
    else:
        cut = datetime.date.fromisoformat(upto)
        idx = next((i for i, d in enumerate(dates) if d >= cut), len(dates))

    out: Dict[str, dict] = {}
    for arm, rets in returns.items():
        win_dates = list(dates[:idx])
        win_rets = list(rets[:idx])
        if len(win_dates) < 2:
            out[arm] = {"measured": False, "reason": "окно короче двух дней",
                        "calmar": None, "apy": None, "dd": None}
            continue
        eq = arm_equity(win_rets)
        p = btrw176._perf(eq, win_dates)
        if p["dd"] <= 0.0:
            out[arm] = {"measured": False,
                        "reason": "ни одного дня вниз в окне отбора ⇒ знаменатель НЕ НАБЛЮДЁН",
                        "calmar": None, "apy": p["apy"], "dd": p["dd"]}
            continue
        out[arm] = {"measured": True, "reason": None,
                    "calmar": p["calmar"], "apy": p["apy"], "dd": p["dd"]}
    return out


def admitted_set(
    screen: Dict[str, dict],
    threshold: float,
    unmeasured_policy: str,
) -> List[str]:
    """Корзина по порогу Calmar. Политика для НЕ ИЗМЕРЕННЫХ объявляется явно."""
    if unmeasured_policy not in UNMEASURED_POLICIES:
        raise ValueError(f"неизвестная политика: {unmeasured_policy!r}")
    out: List[str] = []
    for arm in sorted(screen):
        row = screen[arm]
        if row["measured"]:
            if row["calmar"] >= threshold:
                out.append(arm)
        elif unmeasured_policy == "admit":
            out.append(arm)
    return out


# ── BTRW внутри объявленной корзины ───────────────────────────────────────────
def btrw_curve(
    dates: Sequence[datetime.date],
    returns: Dict[str, List[float]],
    admitted: Sequence[str],
    use_memory: bool = True,
) -> Tuple[List[float], Dict[str, List[float]]]:
    """Кризисная память #176, ограниченная корзиной `admitted`.

    `use_memory=False` даёт равновесный контроль по той же корзине (EW-admitted).
    Рукав ВНЕ корзины несёт вес РОВНО 0 — он не участвует ни в доходе, ни в
    знаменателе весов.
    """
    admitted = list(admitted)
    if not admitted:
        return [], {}

    windows = btrw176._window_map()
    window_ends = {v[1]: k for k, v in windows.items()}

    scores = {s: 1.0 for s in admitted}
    weights = {s: 1.0 / len(admitted) for s in admitted}
    strat_eq = {s: 100_000.0 for s in admitted}
    crisis_start_eq: Dict[str, Dict[str, float]] = {}
    active: set = set()

    eq = [100_000.0]
    hist = {s: [weights[s]] for s in admitted}

    for i, d in enumerate(dates[1:], start=1):
        for wk, (wstart, _wend) in windows.items():
            if d == wstart and wk not in active:
                crisis_start_eq[wk] = dict(strat_eq)
                active.add(wk)

        risky = sum(weights[s] * returns[s][i] for s in admitted)
        port = RISKY_FRAC * risky + RATES_FRAC * RATES_DAILY + RWA_FRAC * RWA_DAILY
        eq.append(eq[-1] * (1.0 + port))

        for s in admitted:
            strat_eq[s] = strat_eq[s] * (1.0 + returns[s][i])

        if use_memory and d in window_ends:
            wk = window_ends[d]
            if wk in crisis_start_eq:
                for s in admitted:
                    before = crisis_start_eq[wk].get(s, strat_eq[s])
                    after = strat_eq[s]
                    frac_loss = max(0.0, (before - after) / before) if before > 0 else 0.0
                    scores[s] *= (1.0 - frac_loss)
                total = sum(scores.values())
                if total > 0:
                    for s in admitted:
                        weights[s] = scores[s] / total
                active.discard(wk)

        for s in admitted:
            hist[s].append(weights[s])

    return eq, hist


# ── метрики клетки сетки ───────────────────────────────────────────────────────
def _metrics(eq: List[float], dates: Sequence[datetime.date]) -> Optional[dict]:
    if not eq:
        return None
    full = btrw176._perf(eq, list(dates))
    (tr, trd), (te, ted) = btrw176._split(eq, list(dates), OOS_SPLIT)
    return {
        "full": full,
        "train": btrw176._perf(tr, trd),
        "test": btrw176._perf(te, ted),
    }


def grid(
    dates: Sequence[datetime.date],
    returns: Dict[str, List[float]],
    screen_mode: str,
) -> List[dict]:
    """Сетка (порог) × (политика НЕ ИЗМЕРЕННЫХ) для одного режима отбора."""
    if screen_mode not in ("full", "train"):
        raise ValueError(f"неизвестный режим отбора: {screen_mode!r}")
    screen = screen_arms(dates, returns, upto=None if screen_mode == "full" else OOS_SPLIT)

    rows: List[dict] = []
    for policy in UNMEASURED_POLICIES:
        for thr in THRESHOLDS:
            arms = admitted_set(screen, thr, policy)
            if not arms:
                rows.append({
                    "screen": screen_mode, "policy": policy, "threshold": thr,
                    "n": 0, "arms": [], "unmeasured": "корзина ПУСТА ⇒ НЕ ИЗМЕРЕНО",
                    "pbtrw": None, "ew_admitted": None,
                })
                continue
            eq_b, _ = btrw_curve(dates, returns, arms, use_memory=True)
            eq_e, _ = btrw_curve(dates, returns, arms, use_memory=False)
            rows.append({
                "screen": screen_mode, "policy": policy, "threshold": thr,
                "n": len(arms), "arms": arms, "unmeasured": None,
                "pbtrw": _metrics(eq_b, dates),
                "ew_admitted": _metrics(eq_e, dates),
            })
    return rows, screen


# ── #178 SB3: причинен ли сам baseline ────────────────────────────────────────
def baseline_audit(
    dates: Sequence[datetime.date],
    returns: Dict[str, List[float]],
) -> dict:
    """Взял бы отбор, видящий ТОЛЬКО TRAIN, тот самый рукав, что носит реестр?"""
    screen_tr = screen_arms(dates, returns, upto=OOS_SPLIT)

    per_arm: Dict[str, dict] = {}
    for arm in returns:
        m = _metrics(single_arm_curve(dates, returns, arm), dates)
        per_arm[arm] = {
            "screen_train": screen_tr[arm],
            "portfolio": m,
        }

    measured_tr = [a for a in per_arm if screen_tr[a]["measured"]]
    unmeasured_tr = [a for a in per_arm if not screen_tr[a]["measured"]]

    pick_by_train_calmar = (
        max(measured_tr, key=lambda a: screen_tr[a]["calmar"]) if measured_tr else None
    )
    pick_by_train_apy = max(
        per_arm, key=lambda a: (screen_tr[a]["apy"] if screen_tr[a]["apy"] is not None else -1e9)
    )
    oracle = max(per_arm, key=lambda a: per_arm[a]["portfolio"]["test"]["calmar"])
    anti_oracle = min(per_arm, key=lambda a: per_arm[a]["portfolio"]["test"]["calmar"])

    return {
        "per_arm": per_arm,
        "unmeasured_on_train": unmeasured_tr,
        "pick_by_train_calmar": pick_by_train_calmar,
        "pick_by_train_apy": pick_by_train_apy,
        "oracle_test": oracle,
        "anti_oracle_test": anti_oracle,
        "registry_baseline_arm": BASELINE_ARM,
        "baseline_is_causal_by_calmar": pick_by_train_calmar == BASELINE_ARM,
        "baseline_is_causal_by_apy": pick_by_train_apy == BASELINE_ARM,
    }


# ── §2 КОНТРОЛЬ ТАВТОЛОГИИ: не читает ли отбор ГЕНЕРАТОР фикстуры ─────────────
def generator_tautology() -> dict:
    """Совпадает ли порядок рукавов по TRAIN-Calmar с порядком, ОБЪЯВЛЕННЫМ в фикстуре?

    Фикстура `aggressive_lab` строит каждый рукав из ДВУХ объявленных чисел:
    постоянный дневной дрейф (`headline_apy_pct`) и заранее названные удары по
    кризисным окнам (`window_hits`). Если ранжирование по Calmar воспроизводит
    ранжирование по объявленному отношению «дрейф / сумма ударов», значит отбор
    меряет СПЕЦИФИКАЦИЮ ГЕНЕРАТОРА, а не рынок, и любой его «эдж» — тавтология.

    Третий исход объявлен: спецификации нет ⇒ `measured=False` с причиной.
    """
    from spa_core.strategy_lab.aggressive_lab import fixtures as fx
    spec = getattr(fx, "_SPEC", None)
    if not isinstance(spec, dict):
        return {"measured": False,
                "reason": "в модуле фикстуры нет объявленной спецификации — НЕ ИЗМЕРЕНО"}
    declared = {}
    for arm in STRATEGIES:
        row = spec.get(arm)
        if not isinstance(row, dict):
            return {"measured": False, "reason": f"рукав {arm} не объявлен в спецификации"}
        hits = row.get("window_hits") or {}
        total_hits = sum(float(v) for v in hits.values())
        declared[arm] = {
            "headline_apy_pct": row.get("headline_apy_pct"),
            "declared_hits_sum": total_hits,
            "declared_ratio": (float(row.get("headline_apy_pct", 0.0)) / total_hits
                               if total_hits > 0 else None),
            "risk_class": row.get("risk_class"),
        }
    return {"measured": True, "reason": None, "declared": declared}


# ── §3 ТОТ ЖЕ ВОПРОС НА РЕАЛЬНОЙ ПАНЕЛИ ───────────────────────────────────────
# Фикстура отвечает о своём генераторе (см. §2), поэтому заказ #176 исполняется ещё
# и на РЕАЛЬНОЙ панели `data/aggressive_lab` (10 книг, phase="backtest"), где
# `susde_spot` — рукав, названный заказом дословно, — СУЩЕСТВУЕТ.
# Загрузка — ЕДИНСТВЕННОЙ дверью `scripts/edge_real_panel_ensemble.plb_load`
# (fail-CLOSED по фазам и по разрывам марки); своей копии чтения здесь нет.
REAL_OOS_SPLIT = "2025-06-30"   # шов реальной панели (конвенция #132/#136)
# Второй объявленный шов — календарный «train 2024-2025 / test 2026» из директивы
# владельца; им же мерила #175 DWD. Оба печатаются, чтобы шов не был свободным
# параметром, подобранным под знак ответа.
REAL_SPLITS: Tuple[str, ...] = ("2025-06-30", "2026-01-01")


def _real_panel_mod():
    import importlib.util
    path = ROOT / "scripts" / "edge_real_panel_ensemble.py"
    spec = importlib.util.spec_from_file_location("edge_real_panel_ensemble", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"не удалось ввезти дверь панели: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("edge_real_panel_ensemble", mod)
    spec.loader.exec_module(mod)
    return mod


def load_real_panel(panel_dir: Path) -> Tuple[List[datetime.date], Dict[str, List[float]], List[str]]:
    """Панель читается из ОБЪЯВЛЕННОГО каталога; дверь — `plb_load`, не своя копия."""
    mod = _real_panel_mod()
    axis, rets, books = mod.plb_load(panel_dir)
    dates = [datetime.date.fromisoformat(d) for d in axis]
    return dates, {b: list(rets[b]) for b in books}, list(books)


def real_panel_report(panel_dir: Optional[Path] = None,
                      baseline_arm: str = BASELINE_ARM,
                      split: str = REAL_OOS_SPLIT) -> dict:
    """§3 на реальной панели. Каталог — ВХОД, и выбор ПЕЧАТАЕТСЯ вызывающим.

    Три исхода различимы (инв. #17): панель прочитана · панель НЕ ПРОЧИТАНА
    (`unmeasured` с названной причиной и названным каталогом) · каталог не назван
    и в дереве прибора панели нет (тот же `unmeasured`). Молча подставить чужое
    дерево нельзя: читатель не узнал бы, о какой панели ему ответили.
    """
    chosen = Path(panel_dir) if panel_dir is not None else (ROOT / "data" / "aggressive_lab")
    try:
        dates, returns, books = load_real_panel(chosen)
    except Exception as exc:                      # noqa: BLE001 — причина печатается
        return {"measured": False, "panel_dir": str(chosen),
                "reason": f"{type(exc).__name__}: {exc}"}

    screen_tr = screen_arms(dates, returns, upto=split)
    screen_full = screen_arms(dates, returns, upto=None)

    def _m(eq):
        if not eq:
            return None
        (tr, trd), (te, ted) = btrw176._split(eq, dates, split)
        return {"full": btrw176._perf(eq, dates),
                "train": btrw176._perf(tr, trd),
                "test": btrw176._perf(te, ted)}

    rows: List[dict] = []
    for policy in UNMEASURED_POLICIES:
        for thr in THRESHOLDS:
            arms = admitted_set(screen_tr, thr, policy)
            if not arms:
                rows.append({"policy": policy, "threshold": thr, "n": 0, "arms": [],
                             "unmeasured": "корзина ПУСТА ⇒ НЕ ИЗМЕРЕНО",
                             "pbtrw": None, "ew_admitted": None})
                continue
            eq_b, _ = btrw_curve(dates, returns, arms, use_memory=True)
            eq_e, _ = btrw_curve(dates, returns, arms, use_memory=False)
            rows.append({"policy": policy, "threshold": thr, "n": len(arms), "arms": arms,
                         "unmeasured": None, "pbtrw": _m(eq_b), "ew_admitted": _m(eq_e)})

    # сетка по МОЩНОСТИ корзины: top-k по TRAIN-Calmar (ответ на «n стратегий» заказа)
    measured = [b for b in books if screen_tr[b]["measured"]]
    ranked = sorted(measured, key=lambda b: -screen_tr[b]["calmar"])
    topk: List[dict] = []
    for k in range(1, len(ranked) + 1):
        arms = ranked[:k]
        eq_b, _ = btrw_curve(dates, returns, arms, use_memory=True)
        eq_e, _ = btrw_curve(dates, returns, arms, use_memory=False)
        topk.append({"k": k, "arms": arms, "pbtrw": _m(eq_b), "ew_admitted": _m(eq_e)})

    per_arm = {b: _m(single_arm_curve(dates, returns, b)) for b in books}
    base = per_arm.get(baseline_arm)
    pick_cal = ranked[0] if ranked else None
    pick_apy = max(books, key=lambda b: (screen_tr[b]["apy"] if screen_tr[b]["apy"] is not None
                                         else -1e9))
    oracle = max(books, key=lambda b: per_arm[b]["test"]["calmar"]
                 if per_arm[b]["test"]["calmar"] < 1e6 else -1e9)
    anti = min(books, key=lambda b: per_arm[b]["test"]["calmar"])

    return {
        "measured": True,
        "reason": None,
        "panel_dir": str(chosen),
        "oos_split": split,
        "days": len(dates),
        "date_from": dates[0].isoformat(),
        "date_to": dates[-1].isoformat(),
        "books": books,
        "screen_train": screen_tr,
        "screen_full": screen_full,
        "grid_train_causal": rows,
        "topk_train_causal": topk,
        "per_arm": per_arm,
        "baseline_arm": baseline_arm,
        "baseline": base,
        "pick_by_train_calmar": pick_cal,
        "pick_by_train_apy": pick_apy,
        "unmeasured_on_train": [b for b in books if not screen_tr[b]["measured"]],
        "oracle_test": oracle,
        "anti_oracle_test": anti,
        "baseline_is_causal_by_calmar": pick_cal == baseline_arm,
        "baseline_is_causal_by_apy": pick_apy == baseline_arm,
    }


# ── §4 ПОЧЕМУ ОТБОР ПО CALMAR ЗДЕСЬ ДЕГЕНЕРАТИВЕН: перепись мёртвого веса ─────
# Вопрос §3 («взял бы причинный отбор тот же рукав») предполагает, что знаменатель
# Calmar — НАБЛЮДЕНИЕ. Эта перепись спрашивает предпосылку прямо: сколько книг на
# TEST-половине вообще ДВИГАЮТСЯ и сколько способны произвести просадку. Книга с
# одним единственным значением возврата на всю половину — не «тихая», а ЗАМОРОЖЕННАЯ
# (род #154 FMP / #174 MPX), и её Calmar не мал, а НЕ ИЗМЕРИМ.
def dead_weight_census(panel_dir: Path, split: str = REAL_OOS_SPLIT) -> dict:
    dates, returns, books = load_real_panel(panel_dir)
    cut = datetime.date.fromisoformat(split)
    idx = next((i for i, d in enumerate(dates) if d >= cut), len(dates))
    rows: Dict[str, dict] = {}
    for b in books:
        te = returns[b][idx:]
        distinct = len({round(r, 12) for r in te})
        down = sum(1 for r in te if r < 0)
        rows[b] = {
            "test_days": len(te),
            "distinct_returns": distinct,
            "down_days": down,
            "frozen": distinct <= 1,
            "can_draw_down": down > 0,
        }
    frozen = sorted(b for b in rows if rows[b]["frozen"])
    movers = sorted(b for b in rows if not rows[b]["frozen"])
    drawable = sorted(b for b in rows if rows[b]["can_draw_down"])
    return {
        "panel_dir": str(panel_dir),
        "oos_split": split,
        "per_book": rows,
        "n_books": len(books),
        "frozen_on_test": frozen,
        "movers_on_test": movers,
        "drawdown_capable_on_test": drawable,
    }


# ── печать ────────────────────────────────────────────────────────────────────
def _f(x: Optional[float]) -> str:
    if x is None:
        return "НЕ ИЗМ."
    if abs(x) > 1e6:
        return "∞"
    return f"{x:+.2f}"


def _fc(x: Optional[float]) -> str:
    if x is None:
        return "НЕ ИЗМ."
    if abs(x) > 1e6:
        return "∞"
    return f"{x:.2f}"


def report(as_json: bool = False, panel_dir: Optional[Path] = None) -> dict:
    series = btrw176._load_fixture()
    dates, returns = btrw176._build_returns(series)

    rows_full, screen_full = grid(dates, returns, "full")
    rows_train, screen_train = grid(dates, returns, "train")
    audit = baseline_audit(dates, returns)

    taut = generator_tautology()
    panel_path = Path(panel_dir) if panel_dir is not None else (ROOT / "data" / "aggressive_lab")
    reals: Dict[str, dict] = {}
    dwcs: Dict[str, dict] = {}
    for seam in REAL_SPLITS:
        reals[seam] = real_panel_report(panel_dir, split=seam)
        try:
            dwcs[seam] = dead_weight_census(panel_path, split=seam)
        except Exception as exc:                  # noqa: BLE001 — причина печатается
            dwcs[seam] = {"measured": False, "reason": f"{type(exc).__name__}: {exc}"}
    real = reals[REAL_OOS_SPLIT]
    dwc = dwcs[REAL_OOS_SPLIT]

    st3 = _metrics(single_arm_curve(dates, returns, BASELINE_ARM), dates)
    eq_ew5, _ = btrw_curve(dates, returns, STRATEGIES, use_memory=False)
    eq_btrw5, _ = btrw_curve(dates, returns, STRATEGIES, use_memory=True)
    ew5 = _metrics(eq_ew5, dates)
    btrw5 = _metrics(eq_btrw5, dates)

    payload = {
        "instrument": "edge_pbtrw_prescreen",
        "ideas": ["#177 PBTRW", "#178 SB3"],
        "evidence_level": "[bt] [L1] fixture-only",
        "is_advisory": True,
        "outside_riskpolicy": True,
        "days": len(dates),
        "date_from": dates[0].isoformat(),
        "date_to": dates[-1].isoformat(),
        "oos_split": OOS_SPLIT,
        "thresholds": list(THRESHOLDS),
        "screen_full": screen_full,
        "screen_train": screen_train,
        "grid_full_lookahead": rows_full,
        "grid_train_causal": rows_train,
        "baseline_audit": audit,
        "baselines": {"static3": st3, "ew5": ew5, "btrw5": btrw5},
        "generator_tautology": taut,
        "real_panel": real,
        "dead_weight_census": dwc,
        "real_splits": list(REAL_SPLITS),
        "real_panel_by_seam": reals,
        "dead_weight_by_seam": dwcs,
    }

    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return payload

    print("=" * 78)
    print("Идеи #177 PBTRW / #178 SB3 — отбор корзины порогом Calmar + аудит baseline")
    print("=" * 78)
    print(f"Фикстура: {len(dates)} дней ({dates[0]} … {dates[-1]}), шов OOS {OOS_SPLIT}")
    print(f"Карман: рисковый {RISKY_FRAC:.0%} / ставки {RATES_FRAC:.0%} / RWA {RWA_FRAC:.0%}")
    print("Уровень доказательства: [bt] [L1] fixture-only — НЕ live, НЕ forward")
    print()

    for label, screen in (("ПОЛНАЯ ОСЬ [lookahead]", screen_full),
                          ("ТОЛЬКО TRAIN [причинно]", screen_train)):
        print(f"--- Отбор: Calmar рукава, окно = {label} ---")
        print(f"  {'рукав':14s} {'APY':>8} {'maxDD':>8} {'Calmar':>9}   примечание")
        for arm in sorted(screen):
            r = screen[arm]
            note = "" if r["measured"] else f"НЕ ИЗМЕРЕН: {r['reason']}"
            print(f"  {arm:14s} {_f(r['apy']):>8} {_f(r['dd']):>8} {_fc(r['calmar']):>9}   {note}")
        print()

    print("--- Опорные портфели (та же линейка) ---")
    print(f"  {'метод':22s} {'APY':>8} {'maxDD':>8} {'Calmar':>8} | "
          f"{'TEST APY':>9} {'TEST DD':>8} {'TEST Cal':>9}")
    for name, m in (("static #3 (susde_dn)", st3), ("EW-5", ew5), ("BTRW-5 (#176)", btrw5)):
        print(f"  {name:22s} {_f(m['full']['apy']):>8} {_f(m['full']['dd']):>8} "
              f"{_fc(m['full']['calmar']):>8} | {_f(m['test']['apy']):>9} "
              f"{_f(m['test']['dd']):>8} {_fc(m['test']['calmar']):>9}")
    print()

    st3_test_cal = st3["test"]["calmar"]
    for label, rows in (("ПОЛНАЯ ОСЬ [lookahead — дословная формулировка заказа #176]", rows_full),
                        ("ТОЛЬКО TRAIN [причинно — единственное, чем можно судить]", rows_train)):
        print(f"--- Сетка #177: отбор по {label} ---")
        print(f"  {'политика':9s} {'порог':>6} {'n':>3}  {'корзина':38s} "
              f"{'PBTRW TEST Cal':>14} {'EW-adm TEST Cal':>16} {'Δ к static#3':>13}")
        for r in rows:
            if r["n"] == 0:
                print(f"  {r['policy']:9s} {r['threshold']:6.1f} {0:>3}  "
                      f"{'— ' + r['unmeasured']:38s} {'НЕ ИЗМ.':>14} {'НЕ ИЗМ.':>16} {'НЕ ИЗМ.':>13}")
                continue
            pb = r["pbtrw"]["test"]["calmar"]
            ew = r["ew_admitted"]["test"]["calmar"]
            delta = pb - st3_test_cal if abs(pb) < 1e6 and abs(st3_test_cal) < 1e6 else None
            arms = ", ".join(r["arms"])
            print(f"  {r['policy']:9s} {r['threshold']:6.1f} {r['n']:>3}  {arms:38.38s} "
                  f"{_fc(pb):>14} {_fc(ew):>16} {_f(delta):>13}")
        print()

    print("--- #178 SB3: причинен ли baseline «static #3»? ---")
    a = audit
    print(f"  рукав, который носит реестр              : {a['registry_baseline_arm']}")
    print(f"  выбор отбора по TRAIN-Calmar             : {a['pick_by_train_calmar']}")
    print(f"  выбор отбора по TRAIN-APY                : {a['pick_by_train_apy']}")
    print(f"  oracle (лучший TEST Calmar, ИЗ БУДУЩЕГО) : {a['oracle_test']}")
    print(f"  anti-oracle (худший TEST Calmar)         : {a['anti_oracle_test']}")
    print(f"  НЕ ИЗМЕРЕНЫ на TRAIN                     : "
          f"{a['unmeasured_on_train'] or '—'}")
    print(f"  ⇒ baseline причинен по Calmar            : "
          f"{'ДА' if a['baseline_is_causal_by_calmar'] else 'НЕТ'}")
    print(f"  ⇒ baseline причинен по APY               : "
          f"{'ДА' if a['baseline_is_causal_by_apy'] else 'НЕТ'}")
    print()
    print(f"  {'рукав':14s} {'TRAIN Cal':>10} {'TRAIN APY':>10} | "
          f"{'TEST APY':>9} {'TEST DD':>8} {'TEST Cal':>9}")
    for arm in sorted(a["per_arm"], key=lambda x: -a["per_arm"][x]["portfolio"]["test"]["calmar"]):
        row = a["per_arm"][arm]
        s = row["screen_train"]
        t = row["portfolio"]["test"]
        print(f"  {arm:14s} {_fc(s['calmar']):>10} {_f(s['apy']):>10} | "
              f"{_f(t['apy']):>9} {_f(t['dd']):>8} {_fc(t['calmar']):>9}")
    print()

    print("--- §2 Контроль тавтологии: что ранжирует отбор на ФИКСТУРЕ ---")
    if not taut["measured"]:
        print(f"  НЕ ИЗМЕРЕНО: {taut['reason']}")
    else:
        dec = taut["declared"]
        print(f"  {'рукав':14s} {'класс':>6} {'объявл. APY':>12} {'сумма ударов':>13} "
              f"{'объявл. отн.':>13} {'TRAIN Cal':>10}")
        for arm in sorted(dec, key=lambda a: -(dec[a]["declared_ratio"] or -1e9)):
            d = dec[arm]
            print(f"  {arm:14s} {str(d['risk_class']):>6} {_f(d['headline_apy_pct']):>12} "
                  f"{_f(d['declared_hits_sum'] * 100):>13} {_fc(d['declared_ratio']):>13} "
                  f"{_fc(screen_train[arm]['calmar']):>10}")
        by_declared = sorted(dec, key=lambda a: -(dec[a]["declared_ratio"] or -1e9))
        by_calmar = [a for a in sorted(
            STRATEGIES,
            key=lambda a: -(screen_train[a]["calmar"] if screen_train[a]["measured"] else -1e9))]
        print(f"  порядок по ОБЪЯВЛЕННОМУ отношению: {by_declared}")
        print(f"  порядок по TRAIN-Calmar           : {by_calmar}")
        print(f"  ⇒ порядки {'СОВПАДАЮТ ⇒ отбор читает ГЕНЕРАТОР' if by_declared == by_calmar else 'РАСХОДЯТСЯ'}")
    print()

    print("--- §3 ТОТ ЖЕ ВОПРОС НА РЕАЛЬНОЙ ПАНЕЛИ (data/aggressive_lab) ---")
    print(f"  Каталог панели (НАЗВАН): {real['panel_dir']}")
    if not real.get("measured"):
        print(f"  НЕ ИЗМЕРЕНО: {real['reason']}")
        print("  (назови каталог ключом --panel-dir; подставлять чужое дерево молча нельзя)")
        print()
        print("--- Честные оговорки ---")
        _print_caveats()
        return payload
    print(f"  Панель: {len(real['books'])} книг, {real['days']} дней "
          f"({real['date_from']} … {real['date_to']}), шов {real['oos_split']}")
    print(f"  {'книга':18s} {'TRAIN Cal':>10} {'TRAIN APY':>10} | "
          f"{'TEST APY':>9} {'TEST DD':>8} {'TEST Cal':>9}  примечание")
    for b in sorted(real["books"],
                    key=lambda x: -(real["screen_train"][x]["calmar"]
                                    if real["screen_train"][x]["measured"] else -1e9)):
        s = real["screen_train"][b]
        t = real["per_arm"][b]["test"]
        note = "" if s["measured"] else f"TRAIN Calmar НЕ ИЗМЕРЕН: {s['reason']}"
        print(f"  {b:18s} {_fc(s['calmar']):>10} {_f(s['apy']):>10} | "
              f"{_f(t['apy']):>9} {_f(t['dd']):>8} {_fc(t['calmar']):>9}  {note}")
    print()
    rb = real["baseline"]
    print(f"  baseline реестра ({real['baseline_arm']}) на TEST: APY {_f(rb['test']['apy'])}, "
          f"DD {_f(rb['test']['dd'])}, Calmar {_fc(rb['test']['calmar'])}")
    print(f"  выбор отбора по TRAIN-Calmar : {real['pick_by_train_calmar']}")
    print(f"  выбор отбора по TRAIN-APY    : {real['pick_by_train_apy']}")
    print(f"  НЕ ИЗМЕРЕНЫ на TRAIN         : {real['unmeasured_on_train'] or '—'}")
    print(f"  oracle / anti-oracle (TEST)  : {real['oracle_test']} / {real['anti_oracle_test']}")
    print(f"  ⇒ baseline причинен по Calmar: "
          f"{'ДА' if real['baseline_is_causal_by_calmar'] else 'НЕТ'}")
    print(f"  ⇒ baseline причинен по APY   : "
          f"{'ДА' if real['baseline_is_causal_by_apy'] else 'НЕТ'}")
    print()
    rb_cal = rb["test"]["calmar"]
    print("  Сетка #177 на РЕАЛЬНОЙ панели (отбор ТОЛЬКО по TRAIN, причинно):")
    print(f"  {'политика':9s} {'порог':>6} {'n':>3}  {'корзина':44s} "
          f"{'PBTRW TEST Cal':>14} {'EW-adm TEST Cal':>16} {'Δ к baseline':>13}")
    for r in real["grid_train_causal"]:
        if r["n"] == 0:
            print(f"  {r['policy']:9s} {r['threshold']:6.1f} {0:>3}  "
                  f"{'— ' + r['unmeasured']:44s} {'НЕ ИЗМ.':>14} {'НЕ ИЗМ.':>16} {'НЕ ИЗМ.':>13}")
            continue
        pb = r["pbtrw"]["test"]["calmar"]
        ew = r["ew_admitted"]["test"]["calmar"]
        delta = pb - rb_cal if abs(pb) < 1e6 and abs(rb_cal) < 1e6 else None
        print(f"  {r['policy']:9s} {r['threshold']:6.1f} {r['n']:>3}  "
              f"{', '.join(r['arms']):44.44s} {_fc(pb):>14} {_fc(ew):>16} {_f(delta):>13}")
    print()
    print("  Мощность корзины: top-k по TRAIN-Calmar (ответ на «n стратегий» заказа #176):")
    print(f"  {'k':>3}  {'добавленная книга':20s} {'PBTRW TEST Cal':>14} "
          f"{'EW-adm TEST Cal':>16} {'PBTRW TEST APY':>14} {'PBTRW TEST DD':>13}")
    for row in real["topk_train_causal"]:
        added = row["arms"][-1]
        t = row["pbtrw"]["test"]
        print(f"  {row['k']:>3}  {added:20s} {_fc(t['calmar']):>14} "
              f"{_fc(row['ew_admitted']['test']['calmar']):>16} {_f(t['apy']):>14} "
              f"{_f(t['dd']):>13}")
    print()

    print("--- §4 Перепись мёртвого веса на TEST-половине реальной панели ---")
    if dwc.get("measured") is False:
        print(f"  НЕ ИЗМЕРЕНО: {dwc['reason']}")
    else:
        print(f"  {'книга':20s} {'разных возвратов':>17} {'дней вниз':>10}  примечание")
        for b in sorted(dwc["per_book"],
                        key=lambda x: (dwc["per_book"][x]["distinct_returns"], x)):
            r = dwc["per_book"][b]
            note = ("ЗАМОРОЖЕНА: одно значение на всю половину"
                    if r["frozen"] else
                    ("просадку произвести НЕ МОЖЕТ: ни одного дня вниз"
                     if not r["can_draw_down"] else ""))
            print(f"  {b:20s} {r['distinct_returns']:>17} {r['down_days']:>10}  {note}")
        print(f"  книг всего: {dwc['n_books']} · ЗАМОРОЖЕНЫ на TEST: "
              f"{len(dwc['frozen_on_test'])} {dwc['frozen_on_test']} · двигаются: "
              f"{len(dwc['movers_on_test'])} · способны на просадку: "
              f"{len(dwc['drawdown_capable_on_test'])} {dwc['drawdown_capable_on_test']}")
    print()

    print("--- §5 Оба объявленных шва: устойчив ли ответ к выбору шва ---")
    print(f"  {'шов':12s} {'ЗАМОРОЖ. на TEST':>17} {'способны на просадку':>21} "
          f"{'выбор TRAIN-Calmar':>20} {'baseline причинен':>18}")
    for seam in REAL_SPLITS:
        r, c = reals[seam], dwcs[seam]
        if not r.get("measured") or c.get("measured") is False:
            print(f"  {seam:12s} НЕ ИЗМЕРЕНО: {r.get('reason') or c.get('reason')}")
            continue
        print(f"  {seam:12s} {len(c['frozen_on_test']):>17} "
              f"{len(c['drawdown_capable_on_test']):>21} "
              f"{str(r['pick_by_train_calmar']):>20} "
              f"{('ДА' if r['baseline_is_causal_by_calmar'] else 'НЕТ'):>18}")
    print()
    print("  Мощность корзины (top-k по TRAIN-Calmar) на ОБОИХ швах — TEST Calmar:")
    for seam in REAL_SPLITS:
        r = reals[seam]
        if not r.get("measured"):
            print(f"    {seam}: НЕ ИЗМЕРЕНО")
            continue
        cells = "  ".join(f"k={row['k']}:{_fc(row['pbtrw']['test']['calmar'])}"
                          for row in r["topk_train_causal"])
        print(f"    {seam}: {cells}")
    print()

    print("--- Честные оговорки ---")
    _print_caveats()
    return payload


def _print_caveats() -> None:
    print("  (а) [bt] [L1] fixture-only: это НЕ live и НЕ forward трек.")
    print("  (б) Режим отбора `full` ПОДГЛЯДЫВАЕТ (порог видит TEST) — он напечатан")
    print("      только чтобы показать цену подглядывания, судить им нельзя.")
    print("  (в) Границы кризисных окон заданы заранее (STRESS_WINDOWS) — lookahead на")
    print("      ГРАНИЦЫ, но не на потери внутри них.")
    print("  (г) Пять рукавов и три кризиса: любой отбор здесь — малая выборка.")
    print("  (д) Calmar рукава без наблюдённой просадки НЕ ИЗМЕРЕН; обе политики")
    print("      допуска напечатаны, потому что выбор между ними — решение.")
    print("  (ж) Заказ #176 просил «при n=2 добавить susde_spot». В ВСЕЛЕННОЙ ФИКСТУРЫ")
    print("      такого рукава НЕТ (есть susde_dn, lrt_carry, leverage_loop, points_farm,")
    print("      variant_d, thin_new) — поэтому на фикстуре это НЕ ИЗМЕРЕНО, а не")
    print("      подменено похожим именем; дословно заказ исполнен в §3 на реальной")
    print("      панели, где susde_spot существует.")
    print("  (з) §3 читает реальную панель ТОЛЬКО на чтение, единственной дверью")
    print("      plb_load (fail-CLOSED по фазам и разрывам марки). Живой трек")
    print("      data/equity_curve_daily.json не открывался.")
    print("  (е) IS_ADVISORY · OUTSIDE_RISKPOLICY · RiskPolicy v1.0 не тронута ·")
    print("      живой трек не открывался · капитал не двигался.")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Идеи #177 PBTRW / #178 SB3")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    ap.add_argument("--panel-dir", default=None,
                    help="каталог РЕАЛЬНОЙ панели (data/aggressive_lab). Не назван ⇒ "
                         "берётся дерево прибора, и если панели там нет — §3 честно "
                         "отвечает НЕ ИЗМЕРЕНО, а не подставляет чужое дерево")
    ns = ap.parse_args(list(argv) if argv is not None else None)
    report(as_json=ns.json, panel_dir=Path(ns.panel_dir) if ns.panel_dir else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
