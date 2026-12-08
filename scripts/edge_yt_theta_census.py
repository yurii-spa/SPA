#!/usr/bin/env python3
"""#182 YTX — YT-Theta eXistence: исполнение заказа #180 п. 2.

IS_ADVISORY = True · OUTSIDE_RISKPOLICY = True · LLM_FORBIDDEN = True
Доказательство: [bt] [L1] — реальная панель `data/aggressive_lab` (phase="backtest") ×
РЕАЛЬНЫЙ набор `data/rates_desk/pendle_pt_history.json`. Ни одного live/forward дня.
Капитал не двигается, RiskPolicy v1.0 не читается, живой цикл не запускается.

Заказ #180 п. 2 дословно: «Объяснить `pendle_yt_susde` (одиночный TRAIN APY +194 %,
oracle обоих швов, 17–25 дней вниз): это марка YT, у которой хвост — экспирация к нулю,
а не дневной шум; спросить по ПРОВЕНАНСУ марки (#174 MPX), наблюдена ли у этой книги хоть
одна экспирация в окне. Приёмка — прибор печатает даты экспираций в окне и поведение марки
в каждой, либо „экспираций в окне 0 ⇒ хвост НЕ НАБЛЮДЁН“.»

ЧЕТЫРЕ ВОПРОСА, И ОНИ РАЗНЫЕ (смешать их = получить зелёный ответ не на тот вопрос):

  §1  Сколько экспираций sUSDe-рынков PENDLE лежит в окне панели — в РЕАЛЬНОМ наборе.
  §2  Сколько из них НАБЛЮДАЕТ генератор панели. Это НЕ тот же вопрос: поле `maturity`
      может лежать в наборе и не доходить до книги. Меряется AST, а не чтением глазами.
  §3  Перепись НАЧИСЛЕНИЯ всех книг панели: какая часть дневной доходности книги взята
      из НАБЛЮДЁННОГО ряда, а какая — ОБЪЯВЛЕННАЯ КОНСТАНТА. #174 MPX спрашивал это у
      МАРКИ (mark-to-market); начисление (`_daily_yield_pct`) — другая дверь и другой
      ответ.
  §4  Контрфакт: что станет с книгой, если списать theta — ежедневную амортизацию цены
      YT, которая по построению инструмента гасит его в ноль к экспирации.

ЧЕГО ЭТО НЕ СПРАШИВАЕТ. Прибор не предлагает починку генератора и не меняет ни одной
книги: панель остаётся ровно той, на которой мерил весь реестр. Контрфакт §4 печатается
как КОНТРФАКТ — число «сколько осталось бы от +194 %», а не новая запись трека.

Двери (своих копий нет):
  панель               — `edge_pbtrw_prescreen.load_real_panel` (→ `plb_load`, fail-CLOSED)
  набор Pendle         — `spa_core.strategy_lab.rates_desk.pendle_pt_history.load(out_path=)`
  статистика книги     — `edge_tvb_real_panel.book_stats`
  шов                  — `edge_tvb_real_panel.window_bounds`
  геометрия 25/50/25   — `edge_tvb_real_panel.evaluate`
"""
from __future__ import annotations

import argparse
import ast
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

from scripts import edge_pbtrw_prescreen as pbtrw  # noqa: E402
from scripts import edge_tvb_real_panel as tvb  # noqa: E402

BOOK = "pendle_yt_susde"
UNDERLYING = "susde"
# тенор YT ОБЪЯВЛЕН ДО первого числа: три значения, не подобранные под знак
TENORS_YEARS: tuple = (0.25, 0.5, 1.0)
# премия, которой генератор надбавляет «доходность YT» над ставкой PT (feeds.py, умолчание)
GENERATOR_YT_PREMIUM_DEFAULT = 0.05
ROSTER_REL = Path("spa_core/strategy_lab/aggressive_lab/roster.py")
FEEDS_REL = Path("spa_core/strategy_lab/aggressive_lab/feeds.py")
# дверь, через которую панель получает ряд PT: её и спрашиваем про `maturity`
PT_LOADER_FUNC = "load_real_susde_history"


# ── §1 экспирации в РЕАЛЬНОМ наборе ───────────────────────────────────────────
def expiries_in_window(dataset: dict, lo: str, hi: str, underlying: str) -> dict:
    """Рынки `underlying`, чья экспирация лежит в [lo, hi]. Плюс: доходит ли до неё РЯД."""
    markets = dataset.get("markets") or {}
    rows: List[dict] = []
    skipped: List[dict] = []
    for sym, m in sorted(markets.items()):
        if not isinstance(m, dict):
            skipped.append({"market": sym, "why": "запись рынка не словарь"})
            continue
        mat = m.get("maturity")
        if not isinstance(mat, str):
            skipped.append({"market": sym, "why": "поля maturity нет ⇒ НЕ ИЗМЕРЕНО"})
            continue
        if str(m.get("underlying", "")).lower() != underlying:
            continue
        series = [p for p in (m.get("series") or [])
                  if isinstance(p, dict) and isinstance(p.get("date"), str)]
        dates = sorted(p["date"] for p in series)
        last = dates[-1] if dates else None
        gap = None
        if last:
            gap = (datetime.date.fromisoformat(mat) - datetime.date.fromisoformat(last)).days
        by_date = {p["date"]: p for p in series}
        rows.append({
            "market": sym, "maturity": mat, "kind": m.get("kind"),
            "series_n": len(series), "series_first": dates[0] if dates else None,
            "series_last": last, "days_from_last_point_to_maturity": gap,
            "in_window": bool(lo <= mat <= hi),
            "series_reaches_maturity": bool(last is not None and last >= mat),
            "implied_yield_last": (by_date[last].get("implied_yield") if last else None),
        })
    in_win = [r for r in rows if r["in_window"]]
    return {
        "underlying": underlying, "window": [lo, hi],
        "markets_of_underlying": len(rows),
        "expiries_in_window": len(in_win),
        "expiries_reaching_maturity_in_series": sum(1 for r in in_win
                                                    if r["series_reaches_maturity"]),
        "rows": rows, "skipped": skipped,
    }


# ── §2 наблюдает ли ГЕНЕРАТОР экспирацию (AST, не подстрока) ──────────────────
def _str_keys_read(node: ast.AST) -> set:
    """Все строковые ключи, которые узел ЧИТАЕТ: `d.get("k")`, `d["k"]`, `require("a","b")`."""
    keys = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            fn = n.func
            name = fn.attr if isinstance(fn, ast.Attribute) else (
                fn.id if isinstance(fn, ast.Name) else None)
            if name in {"get", "require", "pop", "getattr"}:
                for a in n.args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        keys.add(a.value)
        elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) \
                and isinstance(n.slice.value, str):
            keys.add(n.slice.value)
    return keys


def _find_func(tree: ast.AST, name: str) -> Optional[ast.AST]:
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return n
    return None


def generator_observes_maturity(feeds_src: str) -> dict:
    """Читает ли дверь, собирающая ряд PT для панели, поле `maturity`."""
    try:
        tree = ast.parse(feeds_src)
    except SyntaxError as exc:
        return {"unmeasured": f"feeds.py не разбирается: {exc}"}
    fn = _find_func(tree, PT_LOADER_FUNC)
    if fn is None:
        return {"unmeasured": f"функции {PT_LOADER_FUNC} в feeds.py нет ⇒ дверь не найдена"}
    keys = _str_keys_read(fn)
    return {
        "loader": PT_LOADER_FUNC,
        "string_keys_read": sorted(keys),
        "reads_maturity": "maturity" in keys,
        "reads_expiry": "expiry" in keys,
        # ряд PT схлопывается по ДАТЕ: ключи рынка в ряд не попадают
        "collapses_markets_by_date": "tvl_usd" in keys and "implied_yield" in keys,
    }


def book_tail_terms(roster_src: str, book_id: str) -> dict:
    """Есть ли у книги `book_id` хоть один член, гасящий инструмент к экспирации."""
    try:
        tree = ast.parse(roster_src)
    except SyntaxError as exc:
        return {"unmeasured": f"roster.py не разбирается: {exc}"}
    for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        ident = next((a.value.value for a in cls.body
                      if isinstance(a, ast.Assign) and isinstance(a.value, ast.Constant)
                      and any(isinstance(t, ast.Name) and t.id == "id" for t in a.targets)), None)
        if ident != book_id:
            continue
        names = {n.id for n in ast.walk(cls) if isinstance(n, ast.Name)} | \
                {n.attr for n in ast.walk(cls) if isinstance(n, ast.Attribute)}
        theta_like = sorted(n for n in names
                            if any(w in n.lower() for w in
                                   ("theta", "decay", "maturity", "expiry", "expir", "tenor")))
        return {"class": cls.name, "book": book_id,
                "theta_like_names": theta_like,
                "has_theta_term": bool(theta_like),
                "string_keys_read": sorted(_str_keys_read(cls))}
    return {"unmeasured": f"класса книги {book_id} в roster.py нет"}


# ── §3 перепись НАЧИСЛЕНИЯ всех книг ─────────────────────────────────────────
def accrual_census(roster_src: str) -> dict:
    """Для каждой книги: ключи НАБЛЮДЁННЫХ рядов против ОБЪЯВЛЕННЫХ констант в начислении."""
    try:
        tree = ast.parse(roster_src)
    except SyntaxError as exc:
        return {"unmeasured": f"roster.py не разбирается: {exc}"}
    out: Dict[str, dict] = {}
    for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        ident = next((a.value.value for a in cls.body
                      if isinstance(a, ast.Assign) and isinstance(a.value, ast.Constant)
                      and any(isinstance(t, ast.Name) and t.id == "id" for t in a.targets)), None)
        if not isinstance(ident, str):
            continue
        fn = _find_func(cls, "_daily_yield_pct")
        if fn is None:
            out[ident] = {"unmeasured": "метода _daily_yield_pct нет"}
            continue
        observed, declared = [], []
        for n in ast.walk(fn):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            nm = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else None)
            args = [a.value for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            if nm == "require":                    # market.require(...) — НАБЛЮДЁННЫЙ ряд
                observed.append(".".join(args))
            elif nm == "get":                      # self._cfg.get("k", <литерал>) — КОНСТАНТА
                default = next((a.value for a in n.args[1:] if isinstance(a, ast.Constant)), None)
                if args:
                    declared.append({"key": args[0], "default": default})
                else:
                    # ключ не литерал ⇒ НАЗВАТЬ его нельзя, но член объявленный ЕСТЬ.
                    # Промолчать значило бы объявить книгу «целиком наблюдённой» по
                    # неспособности прочитать ключ — fail-OPEN тише красного (инв. #17).
                    declared.append({"key": None, "default": default,
                                     "unmeasured": "ключ зова не литерал — назвать нельзя"})
        out[ident] = {
            "class": cls.name,
            "observed_series": sorted(set(observed)),
            "declared_constants": declared,
            "n_observed": len(set(observed)),
            "n_declared": len(declared),
            # ТРИ исхода, а не два (инв. #17): начисление целиком наблюдено · несёт
            # объявленную константу · НЕ ЧИТАЕТ НИЧЕГО (абстрактная база — это «не
            # измерено», и ссыпать её в корзину констант значило бы раздуть класс)
            "accrual_fully_observed": bool(observed) and not declared,
            "accrual_reads_nothing": not observed and not declared,
        }
    return out


def feed_key_definitions(feeds_src: str) -> dict:
    """ВТОРОЙ ХОП: как собран каждый ключ `defi_apy[...]`, который книги читают.

    Перепись §3 видит ОДИН хоп — зов `market.require("defi_apy", "pendle_yt_susde")` — и
    честно отвечает «начисление из наблюдённого ряда». Это верно о ДВЕРИ и ложно о МИРЕ:
    сам ключ может быть собран в фиде из ряда ПЛЮС объявленной константы. Та же граница,
    о которую спотыкается сторож претензии `injected-clock` (`.claude/rules/deployment.md`,
    девятая дверь): один хоп — это замер, а не вся поверхность. Здесь второй хоп закрыт
    для ключей `defi_apy`, и только для них.
    """
    try:
        tree = ast.parse(feeds_src)
    except SyntaxError as exc:
        return {"unmeasured": f"feeds.py не разбирается: {exc}"}
    out: Dict[str, dict] = {}
    for n in ast.walk(tree):
        key = expr = None
        if isinstance(n, ast.Assign) and len(n.targets) == 1:
            t = n.targets[0]
            if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) \
                    and t.value.id == "defi" and isinstance(t.slice, ast.Constant):
                key, expr = t.slice.value, n.value
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr == "__setitem__" and len(n.args) == 2 \
                and isinstance(n.args[0], ast.Constant):
            key, expr = n.args[0].value, n.args[1]
        if not isinstance(key, str) or expr is None:
            continue
        names = sorted({x.id for x in ast.walk(expr) if isinstance(x, ast.Name)} |
                       {x.attr for x in ast.walk(expr) if isinstance(x, ast.Attribute)})
        consts = [x.value for x in ast.walk(expr)
                  if isinstance(x, ast.Constant) and isinstance(x.value, (int, float))
                  and not isinstance(x.value, bool)]
        # РЯД отличается от СКАЛЯРА тем, что его ИНДЕКСИРУЮТ: `self._susde[date]` — ряд,
        # `self._yt_premium` — скаляр. Без этого различения `_susde` (настоящий наблюдённый
        # ряд) попадал бы в «объявленные константы» по одному виду имени, и перепись
        # преувеличивала бы класс — ответ о форме ИМЕНИ вместо ответа о природе значения.
        series_names = set()
        for x in ast.walk(expr):
            if isinstance(x, ast.Subscript):
                v = x.value
                if isinstance(v, ast.Name):
                    series_names.add(v.id)
                elif isinstance(v, ast.Attribute):
                    series_names.add(v.attr)
        declared = sorted(nm for nm in names
                          if (nm.startswith("_") or nm.isupper()) and nm not in series_names)
        prev = out.get(key, {"names": [], "declared_names": [], "literals": [],
                              "series_names": [], "sites": 0})
        out[key] = {
            "names": sorted(set(prev["names"]) | set(names)),
            "declared_names": sorted(set(prev["declared_names"]) | set(declared)),
            "literals": sorted(set(prev["literals"]) | set(consts)),
            "series_names": sorted(set(prev.get("series_names", [])) | series_names),
            "sites": prev["sites"] + 1,
        }
    for key, v in out.items():
        v["carries_declared_term"] = bool(v["declared_names"] or v["literals"])
    return out


# ── §4 контрфакт: списать theta ──────────────────────────────────────────────
def pt_series_for_panel(dataset: dict, underlying: str) -> dict:
    """{дата: implied_yield} по рынку с НАИБОЛЬШИМ TVL в этот день — ровно как у генератора.

    Правило выбора повторяет `feeds.load_real_susde_history` НАМЕРЕННО: контрфакт обязан
    списывать theta на том же ряде, на котором книга начисляла, иначе он сравнивает
    два разных мира. Это ОДНО правило в двух местах, и расхождение здесь было бы
    дефектом — поэтому §2 отдельно печатает, какие ключи дверь генератора читает.
    """
    best: Dict[str, tuple] = {}
    for sym, m in (dataset.get("markets") or {}).items():
        if not isinstance(m, dict) or str(m.get("underlying", "")).lower() != underlying:
            continue
        for p in m.get("series") or []:
            if not isinstance(p, dict):
                continue
            d, iy = p.get("date"), p.get("implied_yield")
            if not isinstance(d, str) or not isinstance(iy, (int, float)):
                continue
            tvl = float(p.get("tvl_usd") or 0.0)
            if d not in best or tvl > best[d][0]:
                best[d] = (tvl, float(iy))
    return {d: iy for d, (_, iy) in best.items()}


def theta_per_day(implied_yield: float, tenor_years: float) -> float:
    """Доля капитала, которую YT теряет за день просто от приближения экспирации.

    Цена YT = 1 − цена PT = 1 − 1/(1 + iy·T). Инструмент гаснет в НОЛЬ к экспирации,
    поэтому эта цена амортизируется за тенор: theta/день = цена_YT / (T·365).
    Отрицательная ставка ⇒ цена YT отрицательна — третий исход, а не «theta 0».
    """
    if tenor_years <= 0:
        raise ValueError("тенор обязан быть положительным")
    pt_price = 1.0 / (1.0 + implied_yield * tenor_years)
    return (1.0 - pt_price) / (tenor_years * 365.0)


def counterfactual(dates, returns, books, pt: dict, tenor: float) -> dict:
    """Ряд книги с СПИСАННОЙ theta + сколько дней theta не измерена (ставки нет)."""
    base = returns[BOOK]
    corrected, missing = [], 0
    for i, d in enumerate(dates):
        iy = pt.get(str(d))
        if iy is None:
            missing += 1
            corrected.append(base[i])          # ставки нет ⇒ theta НЕ ИЗМЕРЕНА, ряд не трогаем
            continue
        corrected.append(base[i] - theta_per_day(float(iy), tenor))
    return {"tenor_years": tenor, "days_without_rate": missing,
            "series": corrected}


def run(panel_dir: Path, pendle_path: Path, tree: Path) -> dict:
    dates, returns, books = pbtrw.load_real_panel(panel_dir)
    if BOOK not in returns:
        raise ValueError(f"книги {BOOK} на панели нет — судить нечего")
    from spa_core.strategy_lab.rates_desk import pendle_pt_history as pph
    dataset = pph.load(out_path=pendle_path)          # fail-CLOSED дверь набора
    lo, hi = str(dates[0]), str(dates[-1])

    roster_src = (tree / ROSTER_REL).read_text()
    feeds_src = (tree / FEEDS_REL).read_text()
    pt = pt_series_for_panel(dataset, UNDERLYING)

    res: dict = {
        "panel_dir": str(panel_dir), "pendle_dataset": str(pendle_path),
        "source_tree": str(tree),
        "axis": [lo, hi, len(dates)], "books": books,
        "declared": {"tenors_years": list(TENORS_YEARS), "book": BOOK,
                     "generator_yt_premium_default": GENERATOR_YT_PREMIUM_DEFAULT},
        "s1_expiries": expiries_in_window(dataset, lo, hi, UNDERLYING),
        "s2_generator": generator_observes_maturity(feeds_src),
        "s2_book_terms": book_tail_terms(roster_src, BOOK),
        "s3_accrual_census": accrual_census(roster_src),
        "s3b_feed_keys": feed_key_definitions(feeds_src),
        "pt_series_days": len(pt),
        "seams": {},
    }
    # разложение наблюдённого ряда: начисление против остатка (марки)
    acc = [((pt[str(d)] + GENERATOR_YT_PREMIUM_DEFAULT) / 365.0) if str(d) in pt else None
           for d in dates]
    paired = [(a, returns[BOOK][i]) for i, a in enumerate(acc) if a is not None]
    res["s4_decomposition"] = {
        "days_paired": len(paired),
        "mean_daily_return": (sum(r for _, r in paired) / len(paired)) if paired else None,
        "mean_daily_accrual": (sum(a for a, _ in paired) / len(paired)) if paired else None,
        "mean_daily_residual_mark": ((sum(r - a for a, r in paired) / len(paired))
                                     if paired else None),
    }
    res["s4_theta_per_day"] = {}
    _acc = res["s4_decomposition"]["mean_daily_accrual"]
    for tenor in TENORS_YEARS:
        vals = [theta_per_day(float(pt[str(d)]), tenor) for d in dates if str(d) in pt]
        mean = (sum(vals) / len(vals)) if vals else None
        res["s4_theta_per_day"][str(tenor)] = {
            "days": len(vals), "mean": mean,
            "share_of_accrual": (mean / _acc if mean is not None and _acc else None),
        }
    for split in pbtrw.REAL_SPLITS:
        (tlo, thi), (slo, shi) = tvb.window_bounds(dates, split)
        seam = {"as_is": {
            "train": tvb.book_stats(returns[BOOK], tlo, thi),
            "test": tvb.book_stats(returns[BOOK], slo, shi),
            "geometry": tvb.evaluate(dates, returns, {BOOK: 1.0}, split),
        }, "with_theta": {}}
        for tenor in TENORS_YEARS:
            cf = counterfactual(dates, returns, books, pt, tenor)
            r2 = dict(returns)
            r2[BOOK] = cf["series"]
            seam["with_theta"][str(tenor)] = {
                "days_without_rate": cf["days_without_rate"],
                "train": tvb.book_stats(cf["series"], tlo, thi),
                "test": tvb.book_stats(cf["series"], slo, shi),
                "geometry": tvb.evaluate(dates, r2, {BOOK: 1.0}, split),
                # остаётся ли книга лучшим TEST-рукавом панели после списания theta
                "still_best_test_arm": _still_best(dates, r2, books, split),
            }
        res["seams"][split] = seam
    return res


def _still_best(dates, returns, books, split: str) -> dict:
    apys = {b: tvb.evaluate(dates, returns, {b: 1.0}, split)["test"]["apy"] for b in books}
    best = max(sorted(apys), key=lambda b: apys[b])
    return {"best_arm": best, "best_apy": apys[best], "book_apy": apys[BOOK],
            "book_is_best": best == BOOK}


# ── печать ────────────────────────────────────────────────────────────────────
def print_report(r: dict) -> None:
    print("#182 YTX — YT-Theta eXistence [bt] [L1] · IS_ADVISORY · OUTSIDE_RISKPOLICY")
    print(f"панель: {r['panel_dir']} · ось {r['axis'][0]}…{r['axis'][1]} ({r['axis'][2]} дн.)")
    print(f"набор Pendle: {r['pendle_dataset']} · дерево исходников: {r['source_tree']}")
    print(f"объявлено ДО замера: {r['declared']}")

    e = r["s1_expiries"]
    print(f"\n=== §1 экспирации {e['underlying']}-рынков Pendle в окне панели ===")
    print(f"рынков этого базового актива: {e['markets_of_underlying']} · "
          f"экспираций В ОКНЕ: {e['expiries_in_window']} · "
          f"из них ряд ДОХОДИТ до экспирации: {e['expiries_reaching_maturity_in_series']}")
    if e["skipped"]:
        print(f"  НЕ ИЗМЕРЕНО по {len(e['skipped'])} рынкам: "
              f"{sorted({s['why'] for s in e['skipped']})}")
    print(f"  {'рынок':26s} {'экспирация':12s} {'ряд с':11s} {'ряд до':11s} {'дн. до эксп.':>12} "
          f"{'iy посл.':>9}  в окне")
    for row in sorted(e["rows"], key=lambda x: x["maturity"]):
        iy = row["implied_yield_last"]
        print(f"  {row['market']:26s} {row['maturity']:12s} "
              f"{str(row['series_first']):11s} {str(row['series_last']):11s} "
              f"{str(row['days_from_last_point_to_maturity']):>12} "
              f"{(f'{iy:.4f}' if isinstance(iy, (int, float)) else '—'):>9}  "
              f"{'ДА' if row['in_window'] else 'нет'}"
              f"{'  ← ряд ДОШЁЛ до экспирации' if row['series_reaches_maturity'] else ''}")

    g = r["s2_generator"]
    print("\n=== §2 наблюдает ли ГЕНЕРАТОР панели экспирацию ===")
    if g.get("unmeasured"):
        print("  НЕ ИЗМЕРЕНО:", g["unmeasured"])
    else:
        print(f"  дверь ряда PT: {g['loader']} · читает строковые ключи: {g['string_keys_read']}")
        print(f"  читает `maturity`: {'ДА' if g['reads_maturity'] else 'НЕТ'} · "
              f"читает `expiry`: {'ДА' if g['reads_expiry'] else 'НЕТ'} · "
              f"схлопывает рынки по ДАТЕ: {'ДА' if g['collapses_markets_by_date'] else 'нет'}")
    b = r["s2_book_terms"]
    if b.get("unmeasured"):
        print("  книга: НЕ ИЗМЕРЕНО:", b["unmeasured"])
    else:
        print(f"  книга {b['book']} (класс {b['class']}): имена, похожие на theta/экспирацию — "
              f"{b['theta_like_names'] or 'НИ ОДНОГО'} ⇒ член theta "
              f"{'ЕСТЬ' if b['has_theta_term'] else 'ОТСУТСТВУЕТ'}")

    c = r["s3_accrual_census"]
    print("\n=== §3 перепись НАЧИСЛЕНИЯ (_daily_yield_pct) по книгам панели ===")
    if isinstance(c, dict) and c.get("unmeasured"):
        print("  НЕ ИЗМЕРЕНО:", c["unmeasured"])
    else:
        print(f"  {'книга':20s} {'набл. рядов':>11} {'конст.':>7}  наблюдённые ряды | объявленные константы")
        for bid, v in sorted(c.items()):
            if v.get("unmeasured"):
                print(f"  {bid:20s} {'НЕ ИЗМЕРЕНО':>11} {'—':>7}  {v['unmeasured']}")
                continue
            consts = ", ".join(f"{d['key']}={d['default']}" for d in v["declared_constants"])
            print(f"  {bid:20s} {v['n_observed']:>11} {v['n_declared']:>7}  "
                  f"{v['observed_series'] or '—'} | {consts or '—'}")
        pure = sorted(k for k, v in c.items() if v.get("accrual_fully_observed"))
        nothing = sorted(k for k, v in c.items() if v.get("accrual_reads_nothing"))
        mixed = sorted(k for k, v in c.items()
                       if not v.get("unmeasured") and not v.get("accrual_fully_observed")
                       and not v.get("accrual_reads_nothing"))
        absent = sorted(k for k, v in c.items() if v.get("unmeasured"))
        print(f"  начисление ЦЕЛИКОМ из наблюдённых рядов: {len(pure)} {pure}")
        print(f"  начисление несёт ОБЪЯВЛЕННУЮ КОНСТАНТУ: {len(mixed)} {mixed}")
        print(f"  начисление НЕ ЧИТАЕТ НИЧЕГО (абстрактная база): {len(nothing)} {nothing}")
        print(f"  метода начисления НЕТ ⇒ НЕ ИЗМЕРЕНО: {len(absent)} {absent}")

    fk = r["s3b_feed_keys"]
    print("\n=== §3b ВТОРОЙ ХОП: чем объявлен сам ключ defi_apy, читаемый книгой ===")
    if isinstance(fk, dict) and fk.get("unmeasured"):
        print("  НЕ ИЗМЕРЕНО:", fk["unmeasured"])
    else:
        for key, v in sorted(fk.items()):
            print(f"  defi_apy[{key!r}]: мест сборки {v['sites']} · индексируемые РЯДЫ "
                  f"{v['series_names'] or '—'} · объявленные СКАЛЯРЫ "
                  f"{v['declared_names'] or '—'} · литералы {v['literals'] or '—'} ⇒ "
                  f"{'НЕСЁТ объявленный член' if v['carries_declared_term'] else 'только ряд'}")

    d = r["s4_decomposition"]
    print(f"\n=== §4 контрфакт: списать theta (ряд PT: {r['pt_series_days']} дн.) ===")
    if d["days_paired"]:
        print(f"  разложение наблюдённого ряда ({d['days_paired']} дн.): средний дневной возврат "
              f"{d['mean_daily_return']:.6f} = начисление {d['mean_daily_accrual']:.6f} + "
              f"остаток-марка {d['mean_daily_residual_mark']:.6f} "
              f"(доля начисления {d['mean_daily_accrual'] / d['mean_daily_return'] * 100:.1f} %)")
    else:
        print("  разложение НЕ ИЗМЕРЕНО: ни одного дня с наблюдённой ставкой PT")
    for tenor, v in r["s4_theta_per_day"].items():
        sh = v["share_of_accrual"]
        print(f"  theta/день, тенор {tenor:>4} г.: среднее {v['mean']:.6f} по {v['days']} дн. ⇒ "
              + (f"съедает {sh * 100:.1f} % начисления" if sh else "НЕ ИЗМЕРЕНО"))
    for split, s in r["seams"].items():
        a = s["as_is"]
        print(f"\n  --- шов {split} ---")
        print(f"  как есть:              TRAIN APY {a['train']['apy'] * 100:+9.2f} % · "
              f"TEST APY {a['test']['apy'] * 100:+8.2f} % · TEST maxDD "
              f"{a['test']['max_dd'] * 100:6.2f} % · дней вниз TRAIN {a['train']['down_days']}"
              f" · геометрия 25/50/25 TEST APY {a['geometry']['test']['apy']:+.2f} %")
        for tenor, v in s["with_theta"].items():
            sb = v["still_best_test_arm"]
            print(f"  theta, тенор {tenor:>4} г.:   TRAIN APY {v['train']['apy'] * 100:+9.2f} % · "
                  f"TEST APY {v['test']['apy'] * 100:+8.2f} % · TEST maxDD "
                  f"{v['test']['max_dd'] * 100:6.2f} % · дней вниз TRAIN {v['train']['down_days']}"
                  f" · лучший TEST-рукав панели: {sb['best_arm']}"
                  f"{' (ОН ЖЕ)' if sb['book_is_best'] else ''}"
                  f" · дней без ставки {v['days_without_rate']}"
                  f" · геометрия TEST APY {v['geometry']['test']['apy']:+.2f} %")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--panel-dir", default=None)
    ap.add_argument("--pendle-dataset", default=None)
    ap.add_argument("--source-tree", default=None,
                    help="дерево, у которого спрашиваются исходники генератора; не названо ⇒ "
                         "дерево прибора (ПЕЧАТАЕТСЯ)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    panel = Path(a.panel_dir) if a.panel_dir else ROOT / "data" / "aggressive_lab"
    pendle = (Path(a.pendle_dataset) if a.pendle_dataset
              else ROOT / "data" / "rates_desk" / "pendle_pt_history.json")
    tree = Path(a.source_tree) if a.source_tree else ROOT
    for label, p, named in (("панель", panel, a.panel_dir), ("набор Pendle", pendle, a.pendle_dataset),
                            ("дерево исходников", tree, a.source_tree)):
        if named is None:
            print(f"{label} не названа ⇒ умолчание {p}", file=sys.stderr)
    try:
        r = run(panel, pendle, tree)
    except Exception as exc:                      # noqa: BLE001 — причина печатается
        print(f"НЕ ИЗМЕРЕНО: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, ensure_ascii=False, default=str, indent=1))
    else:
        print_report(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
