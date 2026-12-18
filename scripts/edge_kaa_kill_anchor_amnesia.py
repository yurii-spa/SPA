#!/usr/bin/env python3
"""scripts/edge_kaa_kill_anchor_amnesia.py — реестр #191 KAA (Kill-Anchor Amnesia).

ПЕРЕМЕР ЗАКАЗА #189. Запись #189 (MQD) решила, что дефект #154 §2.2 («якорь `_entry_eth`
не переживает перезапуск службы») имеет НИЗКУЮ материальность, и приняла вариант B
(аннотация вместо починки). Её число снято на СИНТЕТИЧЕСКОЙ серии при ПРЕДПОЛОЖЕННОМ
интервале перезапуска «раз в 30 дней». Интервал не измерялся НИ РАЗУ.

Этот прибор задаёт четыре РАЗНЫХ вопроса и никогда не сводит их в один:

  §1 КАК ЧАСТО forward-книга перезапускается?  — ответ из РЕАЛЬНЫХ артефактов, замером,
     а не предположением. Дифференциально: у книги, чей якорь СОХРАНЯЕТСЯ, марка в
     forward-блоке объявляется; у книги, чей якорь ПЕРЕЗАПИСЫВАЕТСЯ охраной «первая
     точка ряда», — не объявляется НИ РАЗУ, хотя тот же крюк в backtest-блоке (один
     процесс, перезапуска нет) объявляет её сотни раз.

  §2 ПЕРЕЖИВАЕТ ли марка перезапуск — для КАЖДОЙ книги ростера. Ответ получен ПРОГОНОМ
     настоящих дверей сохранения (`harness._book_state` / `harness._restore_mtm`), а не
     чтением исходника: сцена из двух дней, во второй день — свежий объект с
     восстановленным состоянием.

  §3 СКОЛЬКО СТОИТ подавленная марка на РЕАЛЬНОЙ истории — контрфактический прогон
     forward-окна: опубликованный кэрри (он в артефакте) + РЕАЛЬНЫЙ дневной ход ETH
     (он во внешнем ряде). Хвост печатается РЯДОМ с доходностью (инв. #8).

  §4 БЫЛО ЛИ ЧЕМУ срабатывать у ослеплённых стоп-кранов — счёт дней, когда стоп-кран
     сработал бы при ЧЕСТНОМ якоре, против счёта при якоре, обнуляемом каждый тик.
     Отрицательный ответ здесь — тоже ответ, и он печатается наравне с положительным.

ТРИ ИСХОДА РАЗЛИЧИМЫ ВЕЗДЕ (инв. #17): измерено · измерено и равно нулю · НЕ ИЗМЕРЕНО
с названной причиной. Коды возврата: 0 — предмета нет · 1 — предмет назван · 2 — НЕ ИЗМЕРЕНО.

IS_ADVISORY=True · OUTSIDE_RISKPOLICY=True · stdlib-only · LLM FORBIDDEN.
Капитал не двигается, `data/` только ЧИТАЕТСЯ, RiskPolicy не импортируется.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

# Дерево, из которого прибор ввозит `spa_core`: СВОЁ, а не прод-дерево (та же дверь, что
# § «ДЕРЕВО, ИЗ КОТОРОГО ЧИТАЮТСЯ БАЙТЫ» в .claude/rules/deployment.md).
_MODULE_ROOT = Path(__file__).resolve().parents[1]

# ── роды вердикта: НЕ взаимозаменяемы ────────────────────────────────────────────────────
SURVIVES = "МАРКА ПЕРЕЖИВАЕТ перезапуск"
LOST = "МАРКА ПОТЕРЯНА перезапуском"
NO_HOOK = "крюка марки у книги НЕТ"
EVERY_TICK = "ПЕРЕЗАПУСК КАЖДЫЙ ТИК"
NOT_EVERY_TICK = "перезапуск НЕ каждый тик"

DAYS_PER_YEAR = 365.0


class Unmeasured(Exception):
    """Прибор не смог ответить. Никогда не подменяется нулём и не выдаётся за «чисто»."""


def _import_root() -> None:
    if str(_MODULE_ROOT) not in sys.path:
        sys.path.insert(0, str(_MODULE_ROOT))
    scripts_dir = str(_MODULE_ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)


# ── ЕДИНСТВЕННЫЕ двери (своих копий нет) ─────────────────────────────────────────────────

def doors() -> dict:
    """Канонические двери, которыми прибор задаёт свои вопросы.

    Своей копии ни у одной из них нет НАМЕРЕННО: разойдись копия с оригиналом — прибор
    отвечал бы о собственном коде, а не о дереве. Тождество проверяется `is`, а не именем
    (урок приёмки #1385)."""
    _import_root()
    try:
        from spa_core.strategy_lab.aggressive_lab import harness as H
        from spa_core.strategy_lab.aggressive_lab import roster as R
        from spa_core.strategy_lab.base import MarketSnapshot
        import edge_frozen_mark_provenance as FMP
    except Exception as exc:  # noqa: BLE001
        raise Unmeasured(f"двери не ввезены: {type(exc).__name__}: {exc}") from exc
    return {
        "book_state": H._book_state,          # что именно переживает перезапуск
        "restore_mtm": H._restore_mtm,        # как состояние возвращается в свежий объект
        "build_roster": R.build_roster,       # ростер как он есть в дереве
        "base_mark_hook": R._AggressiveBase._mark_to_market_pct,  # «крюка нет» = ЭТОТ объект
        "snapshot": MarketSnapshot,
        "read_forward_rows": FMP.read_forward_rows,   # #154: чтение forward-блока
        "classify_series": FMP.classify_series,       # #154: класс объявленной марки
        "code_causes": FMP.code_causes,               # #154: перепись якорей
    }


# ── §2 переживает ли марка перезапуск — ПРОГОНОМ настоящих дверей ────────────────────────

def restart_survival_census(day_a: dict, day_b: dict, *, config: Optional[dict] = None,
                            books: Optional[List[str]] = None,
                            roster_factory=None) -> dict:
    """Для каждой книги ростера: объявляет ли её крюк марку на ВТОРОЙ день, если между
    днями прошёл перезапуск службы (свежий объект + восстановленное состояние).

    `day_a` / `day_b` — поля `MarketSnapshot` (dict), сцена из двух дней. Ответ снимается
    ДВАЖДЫ: без перезапуска (контроль) и с перезапуском. Расхождение этих двух ответов и
    есть предмет.

    `roster_factory` — ТЕСТОВЫЙ ШОВ (умолчание — каноническая дверь `roster.build_roster`).
    Он нужен ради положительного контроля: прибор, никогда не видевший книги с дефектной
    охраной якоря, о своей способности её найти не говорит ничего, а после починки дерева
    такой книги в ростере нет НИ ОДНОЙ."""
    d = doors()
    snap_cls = d["snapshot"]

    def _snap(fields: dict):
        return snap_cls(**fields)

    make = roster_factory or (lambda: d["build_roster"](config or {}, notional_usd=100_000.0))

    def _fresh():
        try:
            return make()
        except Exception as exc:  # noqa: BLE001
            raise Unmeasured(f"ростер не собран: {type(exc).__name__}: {exc}") from exc

    def _mark(strat, snap) -> Tuple[Optional[float], Optional[str], str]:
        """(значение марки, объявленный источник, причина-если-НЕ-ИЗМЕРЕНО)."""
        strat._mtm_source = None
        try:
            v = strat._mark_to_market_pct(snap)
        except Exception as exc:  # noqa: BLE001 — InvalidDataError = ГАП, а не ноль
            return None, None, f"{type(exc).__name__}: {exc}"
        return float(v), getattr(strat, "_mtm_source", None), ""

    ids = list(books) if books else sorted(_fresh().keys())
    per: Dict[str, dict] = {}

    for sid in ids:
        roster_live = _fresh()
        strat = roster_live.get(sid)
        if strat is None:
            per[sid] = {"verdict": f"НЕ ИЗМЕРЕНО: книги {sid} нет в ростере"}
            continue
        # «крюк марки есть» = метод класса НЕ тот же объект, что у базы (`is`, не имя)
        has_hook = type(strat)._mark_to_market_pct is not d["base_mark_hook"]
        # день A — общий для обеих ветвей
        a_val, a_src, a_why = _mark(strat, _snap(day_a))
        # ветвь 1: БЕЗ перезапуска
        b_val, b_src, b_why = _mark(strat, _snap(day_b))
        # ветвь 2: С перезапуском — настоящие двери сохранения/восстановления
        roster_restart = _fresh()
        s2 = roster_restart.get(sid)
        a2_val, a2_src, a2_why = _mark(s2, _snap(day_a))
        try:
            state = d["book_state"](s2)
        except Exception as exc:  # noqa: BLE001
            per[sid] = {"verdict": f"НЕ ИЗМЕРЕНО: состояние не снято: {type(exc).__name__}: {exc}"}
            continue
        roster_after = _fresh()
        s3 = roster_after.get(sid)
        try:
            d["restore_mtm"](s3, state)
        except Exception as exc:  # noqa: BLE001
            per[sid] = {"verdict": f"НЕ ИЗМЕРЕНО: состояние не восстановлено: {type(exc).__name__}: {exc}"}
            continue
        r_val, r_src, r_why = _mark(s3, _snap(day_b))

        if a_why or b_why or a2_why or r_why:
            per[sid] = {"verdict": "НЕ ИЗМЕРЕНО: гап в сцене — "
                                   + (a_why or b_why or a2_why or r_why),
                        "persisted_keys": sorted(state.keys())}
            continue

        if not has_hook:
            verdict = NO_HOOK
        elif r_src == b_src and _close(r_val, b_val):
            verdict = SURVIVES
        else:
            verdict = LOST
        per[sid] = {
            "verdict": verdict,
            "mark_no_restart": b_val,
            "source_no_restart": b_src,
            "mark_after_restart": r_val,
            "source_after_restart": r_src,
            "persisted_keys": sorted(state.keys()),
        }

    lost = [b for b, c in per.items() if c.get("verdict") == LOST]
    return {"books": per, "n_books": len(ids), "lost_books": sorted(lost),
            "n_lost": len(lost),
            "evidence_level": "L1 — прогон настоящих дверей сохранения на сцене из двух дней"}


def _close(x: Optional[float], y: Optional[float], tol: float = 1e-12) -> bool:
    if x is None or y is None:
        return x is y
    return abs(x - y) <= tol


# ── §1 как часто перезапускается forward-книга — ЗАМЕР, а не предположение ───────────────

def restart_cadence(data_dir: Path, *, lost_book: str = "eth_directional") -> dict:
    """Вердикт о ЧАСТОТЕ перезапуска forward-трека, снятый с РЕАЛЬНЫХ артефактов.

    Довод — дифференциальный, из ТРЁХ наблюдений сразу, и ни одно по отдельности на
    вопрос не отвечает:
      (1) у книги `lost_book` крюк марки в BACKTEST-блоке (один процесс, перезапуска нет)
          объявляет источник СОТНИ раз ⇒ крюк работает;
      (2) в FORWARD-блоке та же книга не объявляет его НИ РАЗУ ⇒ охрана «первая точка
          ряда» срабатывает КАЖДЫЙ день ⇒ объект каждый день СВЕЖИЙ;
      (3) у СОСЕДНЕЙ книги, чей якорь входит в сохраняемый набор, forward-марка
          объявляется ⇒ «в forward-блоке марок нет вообще» — не объяснение.
    """
    d = doors()
    rows, reason = d["read_forward_rows"](Path(data_dir), lost_book)
    if rows is None:
        raise Unmeasured(f"forward-блок {lost_book} не прочитан: {reason}")
    if not rows:
        raise Unmeasured(f"forward-строк у {lost_book} нет: {reason}")

    all_rows = _read_all_rows(Path(data_dir), lost_book)
    bt = [r for r in all_rows if r.get("phase") == "backtest"]
    bt_declared = sum(1 for r in bt if r.get("mtm_source") is not None)
    fwd_declared = sum(1 for r in rows if r.get("mtm_source") is not None)

    neighbours: Dict[str, int] = {}
    try:
        roster_ids = sorted(d["build_roster"]({}, notional_usd=100_000.0).keys())
    except Exception as exc:  # noqa: BLE001
        raise Unmeasured(f"ростер не собран: {type(exc).__name__}: {exc}") from exc
    for sid in roster_ids:
        if sid == lost_book:
            continue
        nrows, _why = d["read_forward_rows"](Path(data_dir), sid)
        if nrows:
            neighbours[sid] = sum(1 for r in nrows if r.get("mtm_source") is not None)
    neighbours_with_mark = sorted(b for b, n in neighbours.items() if n > 0)

    if bt_declared <= 0:
        raise Unmeasured(
            f"крюк марки {lost_book} не объявлял источник и в backtest-блоке "
            f"({bt_declared} из {len(bt)}) — вопрос о перезапуске НЕ РАЗРЕШИМ этим рядом")
    if not neighbours_with_mark:
        raise Unmeasured(
            "ни одна соседняя книга не объявляет forward-марку — «перезапуск» и «в блоке "
            "марок нет вовсе» этим рядом НЕРАЗЛИЧИМЫ")

    verdict = EVERY_TICK if fwd_declared == 0 else NOT_EVERY_TICK
    return {
        "book": lost_book,
        "verdict": verdict,
        "forward_rows": len(rows),
        "forward_declared": fwd_declared,
        "backtest_rows": len(bt),
        "backtest_declared": bt_declared,
        "neighbours_with_forward_mark": neighbours_with_mark,
        "neighbour_declared_counts": {b: neighbours[b] for b in neighbours_with_mark},
        "first_forward_date": rows[0].get("date"),
        "last_forward_date": rows[-1].get("date"),
        "evidence_level": "L1 — замер forward/backtest артефактов панели",
    }


def _read_all_rows(data_dir: Path, book: str) -> List[dict]:
    p = Path(data_dir) / book / "realized_series.jsonl"
    if not p.is_file():
        raise Unmeasured(f"ряда нет: {p}")
    out: List[dict] = []
    try:
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                doc = json.loads(line)
                if isinstance(doc, dict):
                    out.append(doc)
    except (OSError, ValueError) as exc:
        raise Unmeasured(f"ряд {p} нечитаем: {type(exc).__name__}: {exc}") from exc
    return out


# ── §3 сколько стоит подавленная марка — контрфакт на РЕАЛЬНОМ ряде ──────────────────────

def _max_drawdown(path: List[float]) -> float:
    peak = None
    mdd = 0.0
    for v in path:
        peak = v if peak is None else max(peak, v)
        if peak:
            mdd = min(mdd, v / peak - 1.0)
    return mdd


def suppressed_tail(rows: List[dict], eth_series: Dict[str, float]) -> dict:
    """Контрфакт: опубликованная кривая против кривой с ЧЕСТНОЙ маркой на том же окне.

    Кэрри берётся ИЗ ОПУБЛИКОВАННОГО ряда (на подавленной марке дневное отношение
    equity и ЕСТЬ кэрри — марка равна нулю во всех строках, это проверяется и при
    нарушении даёт НЕ ИЗМЕРЕНО). Марка берётся из РЕАЛЬНОГО ряда цены ETH. Своей цены
    прибор не выдумывает ни одной: дня нет в ряде ⇒ `unmeasured`."""
    if not rows:
        raise Unmeasured("forward-строк нет — контрфакт не считается")
    nonzero = [r for r in rows if (r.get("mtm_today_pct") or 0.0) != 0.0]
    if nonzero:
        raise Unmeasured(
            f"марка подавлена НЕ во всех строках ({len(nonzero)} ненулевых) — дневное "
            "отношение equity кэрри НЕ РАВНО, контрфакт на этом ряде неверен")
    dates = [str(r.get("date")) for r in rows]
    missing = [dt for dt in dates if dt not in eth_series]
    if missing:
        raise Unmeasured(
            f"цены ETH нет на {len(missing)} из {len(dates)} дней окна "
            f"(первый — {missing[0]}); выдуманная цена запрещена")
    raw_eq = [r.get("equity_usd") for r in rows]
    if any(not isinstance(v, (int, float)) for v in raw_eq):
        raise Unmeasured("в опубликованном ряде есть строка без числового equity_usd — "
                         "это НЕ ноль и не ноль-контрфакт")
    eq = [float(v) for v in raw_eq]
    if any(v <= 0 for v in eq):
        raise Unmeasured("в опубликованном ряде есть неположительный equity")

    carry = [eq[i] / eq[i - 1] - 1.0 for i in range(1, len(eq))]
    marks = [eth_series[dates[i]] / eth_series[dates[i - 1]] - 1.0 for i in range(1, len(dates))]

    honest = [eq[0]]
    for c, m in zip(carry, marks):
        honest.append(honest[-1] * (1.0 + c + m))

    days = len(eq) - 1
    def _apy(path: List[float]) -> float:
        total = path[-1] / path[0]
        if total <= 0 or days <= 0:
            return float("nan")
        return (total ** (DAYS_PER_YEAR / days) - 1.0) * 100.0

    return {
        "days": days,
        "first_date": dates[0], "last_date": dates[-1],
        "published_total_pct": (eq[-1] / eq[0] - 1.0) * 100.0,
        "published_apy_pct": _apy(eq),
        "published_max_dd_pct": _max_drawdown(eq) * 100.0,
        "published_final_usd": eq[-1],
        "honest_total_pct": (honest[-1] / honest[0] - 1.0) * 100.0,
        "honest_apy_pct": _apy(honest),
        "honest_max_dd_pct": _max_drawdown(honest) * 100.0,
        "honest_final_usd": honest[-1],
        "suppressed_total_pp": (eq[-1] / eq[0] - honest[-1] / honest[0]) * 100.0,
        "suppressed_usd": eq[-1] - honest[-1],
        "eth_first": eth_series[dates[0]], "eth_last": eth_series[dates[-1]],
        "eth_total_pct": (eth_series[dates[-1]] / eth_series[dates[0]] - 1.0) * 100.0,
        "eth_path_max_dd_pct": _max_drawdown([eth_series[dt] for dt in dates]) * 100.0,
        "evidence_level": "L1 — опубликованный кэрри панели + РЕАЛЬНЫЙ дневной ряд цены ETH; "
                          "НЕ реализованный P&L",
    }


# ── §4 было ли ЧЕМУ срабатывать у ослеплённого стоп-крана ────────────────────────────────

RATIO_KILL = "ratio"   # lrt_neutral: (entry − now)/entry > thr  (депег)
LP_KILL = "lp"         # lp_eth_stable: sqrt(now/entry) − 1 < thr  (просадка стоимости LP)


def blinded_kill_census(series: Dict[str, float], *, kind: str, thr_pct: float,
                        start: Optional[str] = None, end: Optional[str] = None) -> dict:
    """Сколько дней стоп-кран сработал бы при ЧЕСТНОМ якоре — и сколько при якоре,
    обнуляемом КАЖДЫЙ тик (амнезия сравнивает сегодня с вчера).

    Ноль в любой из колонок — ЗАМЕР нуля, а не «не измерено»: ряд прочитан, дни
    пересчитаны, порог назван."""
    if kind not in (RATIO_KILL, LP_KILL):
        raise Unmeasured(f"род стоп-крана {kind!r} не объявлен")
    ks = sorted(k for k in series
                if (start is None or k >= start) and (end is None or k <= end))
    if len(ks) < 2:
        raise Unmeasured(f"в ряде {len(ks)} точек окна — меньше двух, вопрос не разрешим")

    entry = series[ks[0]]
    if not entry:
        raise Unmeasured("якорь входа равен нулю — отклонение не считается")

    def _dev(now: float, anchor: float) -> float:
        if kind == RATIO_KILL:
            return (anchor - now) / anchor * 100.0          # положительное = депег вниз
        return ((now / anchor) ** 0.5 - 1.0) * 100.0        # отрицательное = просадка LP

    fired_true: List[dict] = []
    fired_amnesia: List[dict] = []
    worst_true = 0.0
    worst_amnesia = 0.0
    prev: Optional[float] = None
    for k in ks:
        v = series[k]
        dt = _dev(v, entry)
        da = _dev(v, prev) if prev else None
        if kind == RATIO_KILL:
            worst_true = max(worst_true, dt)
            if dt > thr_pct:
                fired_true.append({"date": k, "deviation_pct": round(dt, 4)})
            if da is not None:
                worst_amnesia = max(worst_amnesia, da)
                if da > thr_pct:
                    fired_amnesia.append({"date": k, "deviation_pct": round(da, 4)})
        else:
            worst_true = min(worst_true, dt)
            if dt < thr_pct:
                fired_true.append({"date": k, "deviation_pct": round(dt, 4)})
            if da is not None:
                worst_amnesia = min(worst_amnesia, da)
                if da < thr_pct:
                    fired_amnesia.append({"date": k, "deviation_pct": round(da, 4)})
        prev = v

    return {
        "kind": kind, "threshold_pct": thr_pct,
        "n_days": len(ks), "first_date": ks[0], "last_date": ks[-1],
        "entry_anchor": entry,
        "worst_from_true_entry_pct": round(worst_true, 4),
        "worst_single_day_pct": round(worst_amnesia, 4),
        "n_fired_true_anchor": len(fired_true),
        "n_fired_amnesia": len(fired_amnesia),
        "first_fired_true_anchor": fired_true[0] if fired_true else None,
        "first_fired_amnesia": fired_amnesia[0] if fired_amnesia else None,
        "margin_to_threshold_pp": round(abs(thr_pct) - abs(worst_true), 4),
        "evidence_level": "L1 — РЕАЛЬНЫЙ ряд курса/цены; НЕ реализованный P&L",
    }


# ── серии: читаются ЕДИНСТВЕННОЙ дверью кэша/фида, выдуманных цен нет ────────────────────

DEFAULT_SERIES_CACHE = Path("/tmp/kaa_feed_cache.json")


def load_series(cache: Path = DEFAULT_SERIES_CACHE, *, refresh: bool = False,
                start: str = "2024-01-01", end: str = "2026-12-31") -> dict:
    """{'price': {sym: {date: usd}}, 'ratio': {sym: {date: ratio}}} — из кэша либо с
    keyless-фида DeFiLlama (той же дверью `PriceFeed`, которой пользуется сама панель).

    Кэш — удобство повторного запуска, а НЕ источник данных: испорченный кэш
    перечитывается с фида, а недоступный фид — это `unmeasured`, не ноль и не скип."""
    if not refresh and Path(cache).exists():
        try:
            doc = json.loads(Path(cache).read_text(encoding="utf-8"))
            if isinstance(doc, dict) and doc.get("price") and doc.get("ratio"):
                return doc
        except (OSError, ValueError):
            pass
    try:
        # ввоз дерева — ЧАСТЬ вопроса к фиду: сорвись он, ответ обязан быть `unmeasured`,
        # а не сырым исключением мимо третьего исхода (инв. #17)
        _import_root()
        from spa_core.strategy_lab.data.price_feed import PriceFeed
        pf = PriceFeed()
        doc = {"price": pf.history(start_date=start, end_date=end) or {},
               "ratio": pf.history_ratios(start_date=start, end_date=end) or {}}
    except Exception as exc:  # noqa: BLE001
        raise Unmeasured(f"ряд цен не получен: {type(exc).__name__}: {exc}") from exc
    if not (doc["price"].get("eth")):
        raise Unmeasured("фид вернул пустой ряд ETH")
    try:
        Path(cache).write_text(json.dumps(doc), encoding="utf-8")
    except OSError:
        pass
    return doc


# ── CLI ──────────────────────────────────────────────────────────────────────────────────

def _fmt(v, nd=2) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        if math.isnan(v):
            return "НЕ ИЗМЕРЕНО"
        return f"{v:.{nd}f}"
    return str(v)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#191 KAA — Kill-Anchor Amnesia (перемер заказа #189)")
    ap.add_argument("--repo-root", default=str(_MODULE_ROOT),
                    help="дерево, ГДЕ искать data/ (код берётся из дерева прибора)")
    ap.add_argument("--book", default="eth_directional")
    ap.add_argument("--refresh-series", action="store_true")
    ap.add_argument("--series-cache", default=str(DEFAULT_SERIES_CACHE),
                    help="файл кэша рядов; НЕ источник данных — испорченный перечитывается с фида")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    data_dir = root / "data" / "aggressive_lab"
    print(f"[#191 KAA] дерево данных: {data_dir}  (код: {_MODULE_ROOT})")
    out: Dict[str, object] = {"repo_root": str(root), "data_dir": str(data_dir)}
    unmeasured: List[str] = []
    subject: List[str] = []

    # §1 частота перезапуска
    try:
        cad = restart_cadence(data_dir, lost_book=args.book)
        out["cadence"] = cad
        print(f"\n§1 ЧАСТОТА ПЕРЕЗАПУСКА — {cad['verdict']}")
        print(f"    {args.book}: forward объявлено {cad['forward_declared']}/{cad['forward_rows']}"
              f" · backtest объявлено {cad['backtest_declared']}/{cad['backtest_rows']}")
        print(f"    соседи с forward-маркой: {', '.join(cad['neighbours_with_forward_mark']) or '—'}")
        if cad["verdict"] == EVERY_TICK:
            subject.append("перезапуск КАЖДЫЙ тик (заказ #189 предположил «раз в 30 дней»)")
    except Unmeasured as exc:
        out["cadence"] = {"verdict": f"НЕ ИЗМЕРЕНО: {exc}"}
        unmeasured.append(f"§1 {exc}")
        print(f"\n§1 ЧАСТОТА ПЕРЕЗАПУСКА — НЕ ИЗМЕРЕНО: {exc}")

    # §2 переживает ли марка перезапуск (сцена из двух дней на РЕАЛЬНЫХ дверях)
    try:
        series = load_series(Path(args.series_cache), refresh=args.refresh_series)
        eth = series["price"].get("eth") or {}
        ratio = series["ratio"] or {}
        d1, d2 = sorted(eth)[-2], sorted(eth)[-1]
        day_a = {"date": d1, "eth_price_usd": eth[d1], "funding_rate_8h": 0.0001,
                 "lrt_eth_ratio": {k: v.get(d1) for k, v in ratio.items() if v.get(d1)},
                 "restaking_apy": {"eeth": 0.03, "steth": 0.03, "weeth": 0.03},
                 "defi_apy": {"susde": 0.08, "pendle_pt_susde": 0.09, "pendle_yt_susde": 0.2,
                              "points": 0.1, "aave_v3_wsteth": 0.02, "lp_eth_stable": 0.18}}
        day_b = dict(day_a, date=d2, eth_price_usd=eth[d2],
                     lrt_eth_ratio={k: v.get(d2) for k, v in ratio.items() if v.get(d2)})
        surv = restart_survival_census(day_a, day_b)
        out["restart_survival"] = surv
        print(f"\n§2 ПЕРЕЖИВАЕТ ЛИ МАРКА ПЕРЕЗАПУСК — потеряно {surv['n_lost']} из {surv['n_books']}")
        for sid, c in surv["books"].items():
            print(f"    {sid:20s} {c['verdict']}")
        if surv["n_lost"]:
            subject.append(f"марку теряют перезапуском: {', '.join(surv['lost_books'])}")
    except Unmeasured as exc:
        out["restart_survival"] = {"verdict": f"НЕ ИЗМЕРЕНО: {exc}"}
        unmeasured.append(f"§2 {exc}")
        print(f"\n§2 ПЕРЕЖИВАЕТ ЛИ МАРКА ПЕРЕЗАПУСК — НЕ ИЗМЕРЕНО: {exc}")

    # §2b якоря, которые читает СТОП-КРАН — ЕДИНСТВЕННОЙ дверью #154, своей копии нет
    try:
        cz = doors()["code_causes"](None)
        blind = {sid: c for sid, c in cz["books"].items()
                 if c.get("anchors_not_persisted_read_by_kill")
                 or c.get("anchors_not_persisted_read_by_mark")}
        out["kill_anchor_census"] = {"blinded": blind,
                                     "persisted_anchor_keys": cz.get("persisted_anchor_keys")}
        print(f"\n§2b ЯКОРЯ, ЧИТАЕМЫЕ СТОП-КРАНОМ/МАРКОЙ — ослеплённых книг {len(blind)}")
        print(f"    сохраняемые якоря: {', '.join(cz.get('persisted_anchor_keys') or []) or '—'}")
        for sid, c in blind.items():
            print(f"    {sid:20s} kill={c['anchors_not_persisted_read_by_kill']}"
                  f" mark={c['anchors_not_persisted_read_by_mark']}")
        if blind:
            subject.append(f"ослеплённых стоп-кранов/марок: {', '.join(sorted(blind))}")
    except Unmeasured as exc:
        out["kill_anchor_census"] = {"verdict": f"НЕ ИЗМЕРЕНО: {exc}"}
        unmeasured.append(f"§2b {exc}")
        print(f"\n§2b ЯКОРЯ СТОП-КРАНА — НЕ ИЗМЕРЕНО: {exc}")

    # §3 цена подавленной марки на РЕАЛЬНОМ ряде
    try:
        d = doors()
        rows, why = d["read_forward_rows"](data_dir, args.book)
        if rows is None:
            raise Unmeasured(f"forward-блок не прочитан: {why}")
        series = load_series(Path(args.series_cache), refresh=args.refresh_series)
        tail = suppressed_tail(rows, series["price"].get("eth") or {})
        out["suppressed_tail"] = tail
        print(f"\n§3 ЦЕНА ПОДАВЛЕННОЙ МАРКИ — окно {tail['first_date']} … {tail['last_date']}"
              f" ({tail['days']} дней)")
        print(f"    опубликовано: {_fmt(tail['published_total_pct'])}% за окно · APY "
              f"{_fmt(tail['published_apy_pct'])}% · MaxDD {_fmt(tail['published_max_dd_pct'])}%")
        print(f"    с ЧЕСТНОЙ маркой: {_fmt(tail['honest_total_pct'])}% · APY "
              f"{_fmt(tail['honest_apy_pct'])}% · MaxDD {_fmt(tail['honest_max_dd_pct'])}%")
        print(f"    подавлено: {_fmt(tail['suppressed_total_pp'])} пп "
              f"(${_fmt(tail['suppressed_usd'])}) · ETH за окно {_fmt(tail['eth_total_pct'])}%"
              f" · путь ETH MaxDD {_fmt(tail['eth_path_max_dd_pct'])}%")
        if abs(tail["suppressed_total_pp"]) > 1.0:
            subject.append(f"подавлено {_fmt(tail['suppressed_total_pp'])} пп доходности книги")
    except Unmeasured as exc:
        out["suppressed_tail"] = {"verdict": f"НЕ ИЗМЕРЕНО: {exc}"}
        unmeasured.append(f"§3 {exc}")
        print(f"\n§3 ЦЕНА ПОДАВЛЕННОЙ МАРКИ — НЕ ИЗМЕРЕНО: {exc}")

    # §4 было ли чему срабатывать у ослеплённых стоп-кранов
    try:
        series = load_series(Path(args.series_cache), refresh=args.refresh_series)
        eeth = (series["ratio"] or {}).get("eeth") or {}
        eth = series["price"].get("eth") or {}
        kills = {
            "lrt_neutral/depeg_kill_pct=5": blinded_kill_census(eeth, kind=RATIO_KILL, thr_pct=5.0),
            "lp_eth_stable/lp_drawdown_kill_pct=-25": blinded_kill_census(
                eth, kind=LP_KILL, thr_pct=-25.0),
        }
        out["blinded_kills"] = kills
        print("\n§4 ОСЛЕПЛЁННЫЕ СТОП-КРАНЫ — сработал бы при ЧЕСТНОМ якоре / при амнезии")
        for name, c in kills.items():
            print(f"    {name}: {c['n_fired_true_anchor']} / {c['n_fired_amnesia']} дней"
                  f" · худшее от входа {_fmt(c['worst_from_true_entry_pct'], 3)}%"
                  f" · худшее за день {_fmt(c['worst_single_day_pct'], 3)}%"
                  f" · запас до порога {_fmt(c['margin_to_threshold_pp'], 3)} пп"
                  f" · окно {c['first_date']} … {c['last_date']} ({c['n_days']} дн.)")
            if c["n_fired_true_anchor"] > c["n_fired_amnesia"]:
                subject.append(f"{name}: честный якорь сработал бы "
                               f"{c['n_fired_true_anchor']} раз, амнезия — {c['n_fired_amnesia']}")
    except Unmeasured as exc:
        out["blinded_kills"] = {"verdict": f"НЕ ИЗМЕРЕНО: {exc}"}
        unmeasured.append(f"§4 {exc}")
        print(f"\n§4 ОСЛЕПЛЁННЫЕ СТОП-КРАНЫ — НЕ ИЗМЕРЕНО: {exc}")

    print("\n" + "─" * 88)
    if unmeasured:
        print("ИТОГ: НЕ ИЗМЕРЕНО — " + " | ".join(unmeasured))
        code = 2
    elif subject:
        print("ИТОГ: ПРЕДМЕТ НАЗВАН — " + " | ".join(subject))
        code = 1
    else:
        print("ИТОГ: предмета нет (ЗАМЕР нуля, не предположение)")
        code = 0
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
