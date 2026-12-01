#!/usr/bin/env python3
"""#174 MPX + #175 DWD — провенанс МАРКИ бэктест-блока 10-книжной панели и цена деления на 10.

Исполняет заказ записи #173 реестра `docs/DYNAMIC_LEVERAGE_GUARDIAN.md` дословно:

  «перепись того, ЧТО у LRT-книг генератора считается маркой: если β ≈ 0 у `lrt_neutral` /
   `levered_restaking` есть свойство генератора (марка не выражена в ETH), то все выводы реестра
   о „нейтральности“ LRT-книг на этой панели — про генератор, а не про рынок. Приёмка: для каждой
   книги напечатан источник её марки в `run._real_history_feeds` (цена / ставка / константа) и
   доля дней, где марка меняется; книги с маркой-константой названы поимённо.»

* **#174 MPX (Mark-Provenance eXtraction)** — две НЕЗАВИСИМЫЕ меры одного вопроса:

  1. **НАБЛЮДЁННАЯ перепись** по байтам панели (`data/aggressive_lab/*/realized_series.jsonl`,
     блок `phase="backtest"`): объявленный `mtm_source`, число различных значений марки, доля
     переходов день-к-дню, на которых марка МЕНЯЕТСЯ, и длина самого долгого постоянного отрезка.
     Четыре исхода различимы (инв. #17): ``no_hook`` (источник марки null во ВСЕ дни — крюка нет) ·
     ``constant`` (марка объявлена, но меняется реже порога) · ``path`` (меняется чаще порога) ·
     ``unmeasured`` (ряда нет / не разбирается / короче минимума — причина названа).

  2. **АТРИБУЦИЯ ФИДА — ДИФФЕРЕНЦИАЛЬНАЯ, а не вычитанная из кода.** Прибор собирает
     `AggressiveFeeds` из РЕАЛЬНЫХ наборов на диске, гоняет настоящий `harness.run_backtest` в
     ОДНОРАЗОВОМ каталоге, затем повторяет прогон, убрав ОДИН фид, и смотрит, что стало с маркой
     книги.  Исходов три и они различимы: ``no_effect`` · ``value_changed`` (марка осталась, числа
     другие) · ``mark_lost`` (книга перестала объявлять марку вовсе — fail-CLOSED).  Читать код и
     утверждать «книга марит по курсу» прибором НЕ является: это заявление, а не замер.

  Класс источника (``price`` / ``rate`` / ``price+rate`` / ``constant``) выводится из атрибуции по
  ОБЪЯВЛЕННЫМ семьям фидов (:data:`PRICE_FEEDS` / :data:`RATE_FEEDS`), а не по имени книги.

  Верность реконструкции СВЕРЯЕТСЯ с панелью поимённо (доля дней, где марка совпадает побитово) и
  ПЕЧАТАЕТСЯ: атрибуция есть утверждение о ПРОВОДКЕ генератора, и у книг, чья реконструкция
  совпала с панелью, оно переносится на те самые байты, которыми считал реестр, а у остальных —
  нет, и это сказано вслух.

* **#175 DWD (Dead-Weight Dilution)** — прямое следствие §1, и у него своя единица: сколько книг
  панели вообще ПРОИЗВОДИЛИ число В ОКНЕ.  Три населения различимы: ``mark_path`` (марка ходит —
  книга СПОСОБНА произвести просадку) · ``accrual_only`` (крюка марки нет, доходность идёт
  начислением — просадку произвести НЕ МОЖЕТ по построению) · ``frozen`` (ни марки, ни
  доходности).  Равновесный портфель по ДЕСЯТИ книгам делит на 10 и там, где движутся пять:
  прибор печатает обе статистики рядом и отношение между ними.

Только ЧТЕНИЕ живого `data/`.  Прогон бэктеста пишет ТОЛЬКО в одноразовый каталог, и прибор
ОТКАЗЫВАЕТ, если этот каталог лежит внутри дерева данных (код 2).
IS_ADVISORY · OUTSIDE_RISKPOLICY · stdlib-only · RiskPolicy v1.0 не тронута · живой трек не открыт.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import shutil
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import edge_real_panel_ensemble as rpe  # noqa: E402

IS_ADVISORY: bool = True
OUTSIDE_RISKPOLICY: bool = True

#: Доля переходов день-к-дню, ниже которой марка объявляется КОНСТАНТОЙ.  Порог объявлен здесь,
#: его break-even печатается прибором, и вывод от него в широкой полосе не зависит.
CONST_MAX_CHANGE_FRAC = 0.05
#: Минимум дней в блоке, иначе перепись этой книги — `unmeasured`, а не ноль.
MIN_BLOCK_DAYS = 60
#: Шов TRAIN/TEST — КАЛЕНДАРНЫЙ, объявленный директивой («train 2024-2025 / test 2026»),
#: а не подобранный по результату.
SEAM = "2026-01-01"

#: Семьи фидов `run._real_history_feeds`.  Классификация источника идёт ПО СЕМЬЕ, а не по книге.
PRICE_FEEDS: Tuple[str, ...] = ("eth_price_series", "lrt_ratio_series")
RATE_FEEDS: Tuple[str, ...] = ("funding_series", "pt_susde_series", "susde_apy_series",
                               "restaking_series")
ALL_FEEDS: Tuple[str, ...] = PRICE_FEEDS + RATE_FEEDS


class Unmeasured(RuntimeError):
    """Третий исход: замер не состоялся, и причина названа."""


# ── §1 наблюдённая перепись марки ───────────────────────────────────────────────────────────

def backtest_rows(path: Path) -> List[dict]:
    """Строки блока `phase="backtest"` одного файла книги.  Нет файла / не разбирается / блок
    короче :data:`MIN_BLOCK_DAYS` — ОТКАЗ с названной причиной (инв. #17), не пустой список."""
    if not path.exists():
        raise Unmeasured(f"ряда нет: {path}")
    rows: List[dict] = []
    for ln, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception as exc:  # noqa: BLE001
            raise Unmeasured(f"{path.name}:{ln} не разбирается: {exc}") from exc
        if row.get("phase") == "backtest":
            rows.append(row)
    if len(rows) < MIN_BLOCK_DAYS:
        raise Unmeasured(f"{path.name}: блок backtest {len(rows)} дней < {MIN_BLOCK_DAYS}")
    rows.sort(key=lambda r: str(r.get("date")))
    return rows


def mark_census(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Перепись марки по строкам одной книги.

    `declared` / `null` разделяют «марка ОБЪЯВЛЕНА» и «марки в этот день НЕ БЫЛО» — то самое
    различие, которое #154 FMP нашёл в `mtm_source` и без которого ноль неотличим от пропуска.
    `changes` считается по ПЕРЕХОДАМ (их n−1), а не по дням: доля «меняется» есть свойство пар.
    """
    vals = [r.get("mtm_today_pct") for r in rows]
    srcs = [r.get("mtm_source") for r in rows]
    n = len(vals)
    transitions = max(n - 1, 0)
    changes = sum(1 for i in range(1, n) if vals[i] != vals[i - 1])
    run = best = 1 if n else 0
    for i in range(1, n):
        if vals[i] == vals[i - 1]:
            run += 1
            best = max(best, run)
        else:
            run = 1
    return {
        "n": n,
        "declared": sum(1 for s in srcs if s),
        "null": sum(1 for s in srcs if not s),
        "distinct": len(set(vals)),
        "transitions": transitions,
        "changes": changes,
        "change_frac": (changes / transitions) if transitions else None,
        "longest_const_run": best,
        "first": rows[0].get("date") if rows else None,
        "last": rows[-1].get("date") if rows else None,
    }


def classify_mark(census: Mapping[str, Any], *,
                  const_max: float = CONST_MAX_CHANGE_FRAC) -> str:
    """`no_hook` · `constant` · `path`.

    `no_hook` проверяется ПЕРВЫМ и по `declared`, а не по доле: книга чистого начисления
    (`points_farm`) не объявляет источника ни в один день, и назвать её «константой» значило бы
    приписать ей марку, которой у неё нет вовсе (#154 §2.1 — это НЕ дефект).
    """
    if census.get("declared", 0) == 0:
        return "no_hook"
    frac = census.get("change_frac")
    if frac is None:
        raise Unmeasured("переходов нет — доля изменения марки не определена")
    return "constant" if frac < const_max else "path"


def constant_threshold_band(fracs: Mapping[str, Optional[float]], *,
                            const_max: float = CONST_MAX_CHANGE_FRAC) -> Tuple[Optional[float],
                                                                               Optional[float]]:
    """Полоса порогов, на которой РАЗБИЕНИЕ книг не меняется: (наибольшая доля ниже порога,
    наименьшая доля выше).  Это break-even порога, и он ПЕЧАТАЕТСЯ — вывод, держащийся на
    выборе порога, выводом не является."""
    below = [f for f in fracs.values() if f is not None and f < const_max]
    above = [f for f in fracs.values() if f is not None and f >= const_max]
    return (max(below) if below else None, min(above) if above else None)


# ── §2 атрибуция фида дифференциальным прогоном ─────────────────────────────────────────────

def real_feed_fields(rates_dir: Path, *, loader: Optional[Callable[[], Tuple[dict, dict]]] = None,
                     ratio_symbols: Sequence[str] = ("eeth", "weeth", "ezeth", "steth", "reth"),
                     ) -> Dict[str, Any]:
    """Шесть полей `AggressiveFeeds` из РЕАЛЬНЫХ наборов на диске.

    `lrt_ratio_series` здесь есть ЧАСТНОЕ дневных цен `prices_deep.json` — и это НЕ тот курс,
    которым считала панель (живой `PriceFeed.history_ratios` парит по отметке времени и берёт
    причинную медиану, ADR-139).  Для АТРИБУЦИИ это безразлично: вопрос «зависит ли марка книги
    от этого фида» решает ПРИСУТСТВИЕ фида, а не его значения.  Для ЧИСЕЛ — не безразлично, и
    поэтому верность реконструкции меряется отдельно (:func:`fidelity`) и печатается.
    """
    if loader is None:
        from spa_core.strategy_lab.aggressive_lab import feeds as af
        loader = af.load_real_susde_history
    pt, susde = loader()
    prices = _series_doc(rates_dir / "prices_deep.json")
    funding_raw = _series_doc(rates_dir / "funding_deep.json")
    rest_raw = _series_doc(rates_dir / "restaking_deep.json")
    eth = _floats(prices.get("eth") or {})
    if not eth:
        raise Unmeasured("prices_deep.json: ряда цен ETH нет")
    funding = _floats(funding_raw)
    rest = {sym: _floats(inner) for sym, inner in rest_raw.items() if isinstance(inner, dict)}
    ratio: Dict[str, Dict[str, float]] = {}
    for sym in ratio_symbols:
        inner = _floats(prices.get(sym) or {})
        paired = {d: v / eth[d] for d, v in inner.items() if d in eth and eth[d]}
        if paired:
            ratio[sym] = paired
    return {
        "pt_susde_series": dict(pt), "susde_apy_series": dict(susde),
        "funding_series": funding, "restaking_series": rest,
        "eth_price_series": eth, "lrt_ratio_series": ratio,
    }


def _series_doc(path: Path) -> dict:
    if not path.exists():
        raise Unmeasured(f"набора нет: {path}")
    try:
        doc = json.loads(path.read_text())
    except Exception as exc:  # noqa: BLE001
        raise Unmeasured(f"{path.name} не разбирается: {exc}") from exc
    series = doc.get("series")
    if not isinstance(series, dict) or not series:
        raise Unmeasured(f"{path.name}: раздела `series` нет или он пуст")
    return series


def _floats(src: Mapping[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for k, v in src.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[str(k)] = float(v)
    return out


def feed_axis(fields: Mapping[str, Any]) -> Tuple[str, str]:
    """Ось, на которой НАБЛЮДАЕТСЯ КАЖДЫЙ фид: [max(первых), min(последних)].

    Брать объединение нельзя: книга, чей фид в начале оси отсутствует, fail-CLOSE'ится на первом
    же дне и дальше мертва — тогда снятие ЛЮБОГО фида ничего не меняет, и атрибуция ответила бы
    «ни от чего не зависит» про книгу, которую просто не запустили.  Эта дверь найдена замером:
    на оси-объединении `susde_dn` и `lp_eth_stable` умирали 2024-03-05 и давали пустую атрибуцию.
    """
    lo: List[str] = []
    hi: List[str] = []
    for name, val in fields.items():
        dates = _dates_of(val)
        if not dates:
            raise Unmeasured(f"фид {name} пуст — ось полного наблюдения не определена")
        lo.append(min(dates))
        hi.append(max(dates))
    start, end = max(lo), min(hi)
    if start >= end:
        raise Unmeasured(f"фиды не пересекаются: {start} >= {end}")
    return start, end


def _dates_of(val: Any) -> List[str]:
    if not isinstance(val, dict) or not val:
        return []
    probe = next(iter(val.values()))
    if isinstance(probe, dict):
        out: set = set()
        for inner in val.values():
            if isinstance(inner, dict):
                out |= set(inner)
        return sorted(out)
    return sorted(val)


def default_runner(fields: Mapping[str, Any], start: str, end: str, work: Path,
                   ) -> Dict[str, List[Tuple[str, Optional[float], Optional[str]]]]:
    """Один настоящий прогон `harness.run_backtest` в ОДНОРАЗОВОМ каталоге `work`.

    `work` обязан лежать ВНЕ дерева данных — иначе прогон перепишет блок backtest живой панели,
    то есть ровно те байты, которыми считает весь реестр.  Проверка стои́т ДО прогона и
    ОТКАЗЫВАЕТ (инв. #17: «не измерено» с причиной, а не тихая запись).
    """
    from spa_core.strategy_lab.aggressive_lab.feeds import AggressiveFeeds
    from spa_core.strategy_lab.aggressive_lab.harness import run_backtest
    guard_disposable(work)
    work.mkdir(parents=True, exist_ok=True)
    run_backtest(AggressiveFeeds(**dict(fields)), start, end, state_dir=work)
    out: Dict[str, List[Tuple[str, Optional[float], Optional[str]]]] = {}
    for sub in sorted(work.glob("*/realized_series.jsonl")):
        rows = [json.loads(ln) for ln in sub.read_text().splitlines() if ln.strip()]
        out[sub.parent.name] = [(r["date"], r.get("mtm_today_pct"), r.get("mtm_source"))
                                for r in rows if r.get("phase") == "backtest"]
    if not out:
        raise Unmeasured(f"прогон не произвёл ни одного ряда в {work}")
    return out


def guard_disposable(work: Path) -> None:
    """ОТКАЗ, если каталог прогона лежит внутри дерева данных проекта."""
    resolved = Path(work).resolve()
    live = (Path(__file__).resolve().parent.parent / "data").resolve()
    if resolved == live or live in resolved.parents:
        raise Unmeasured(
            f"каталог прогона {resolved} лежит внутри живого data/ ({live}) — "
            "прогон перезаписал бы блок backtest панели; одноразовый каталог обязателен"
        )


def ablation_attribution(fields: Mapping[str, Any], start: str, end: str, *,
                         runner: Callable[..., Dict[str, List[Tuple[str, Optional[float],
                                                                    Optional[str]]]]],
                         work_root: Path,
                         feeds: Sequence[str] = ALL_FEEDS,
                         ) -> Dict[str, Any]:
    """Базовый прогон + по одному прогону на снятый фид.  Возвращает атрибуцию и базовую перепись.

    Исходы на пару (книга, фид) различимы: `no_effect` · `value_changed` · `mark_lost` ·
    `unmeasured` (длина ряда разошлась — сравнивать нечего, и это НЕ «нет эффекта»).
    """
    base = runner(fields, start, end, work_root / "base")
    books = sorted(base)
    attribution: Dict[str, Dict[str, str]] = {b: {} for b in books}
    for feed in feeds:
        if feed not in fields:
            for b in books:
                attribution[b][feed] = "unmeasured"
            continue
        dropped = {k: (None if k == feed else v) for k, v in fields.items()}
        got = runner(dropped, start, end, work_root / feed)
        for b in books:
            attribution[b][feed] = _verdict(base.get(b) or [], got.get(b) or [])
    census = {b: mark_census([{"mtm_today_pct": v, "mtm_source": s, "date": d}
                              for d, v, s in base[b]]) for b in books}
    return {"books": books, "attribution": attribution, "base_census": census,
            "axis": [start, end], "base": base}


def _verdict(base: Sequence[Tuple[str, Optional[float], Optional[str]]],
             got: Sequence[Tuple[str, Optional[float], Optional[str]]]) -> str:
    if not base or len(base) != len(got):
        return "unmeasured"
    base_declared = sum(1 for _, _, s in base if s)
    got_declared = sum(1 for _, _, s in got if s)
    if base_declared > 0 and got_declared == 0:
        return "mark_lost"
    if any(abs((got[i][1] or 0.0) - (base[i][1] or 0.0)) > 1e-12 for i in range(len(base))):
        return "value_changed"
    return "no_effect"


def source_class(deps: Mapping[str, str]) -> str:
    """`price` / `rate` / `price+rate` / `constant` / `unmeasured` — по ОБЪЯВЛЕННЫМ семьям фидов.

    Класс читает ТОЛЬКО исходы, означающие зависимость (`mark_lost` / `value_changed`); `no_effect`
    в него не входит.  И «зависимости не нашлось» классом `constant` объявляется ЛИШЬ тогда, когда
    КАЖДЫЙ фид был ИЗМЕРЕН: иначе `unmeasured` стало бы доказательством независимости — ровно
    подмена «не измерено» ответом, против которой написан инв. #17.
    """
    live = {f for f, v in deps.items() if v in ("mark_lost", "value_changed")}
    price = bool(live & set(PRICE_FEEDS))
    rate = bool(live & set(RATE_FEEDS))
    if price and rate:
        return "price+rate"
    if price:
        return "price"
    if rate:
        return "rate"
    if any(v == "unmeasured" for v in deps.values()):
        return "unmeasured"
    return "constant"


def fidelity(recon: Sequence[Tuple[str, Optional[float], Optional[str]]],
             committed: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Доля ОБЩИХ дней, на которых марка реконструкции совпадает с панелью побитово.

    Общих дней нет ⇒ `unmeasured` с причиной: ноль здесь означал бы «совпадений нет», а это
    другое утверждение (инв. #17).
    """
    rm = {d: v for d, v, _ in recon}
    cm = {str(r.get("date")): r.get("mtm_today_pct") for r in committed}
    shared = sorted(set(rm) & set(cm))
    if not shared:
        return {"shared": 0, "identical": None, "frac": None,
                "reason": "общих дней у реконструкции и панели нет"}
    same = sum(1 for d in shared if abs((rm[d] or 0.0) - (cm[d] or 0.0)) <= 1e-12)
    return {"shared": len(shared), "identical": same, "frac": same / len(shared), "reason": None}


# ── §3 (#175) население, которое ПРОИЗВОДИТ число в окне ─────────────────────────────────────

def window_index(axis: Sequence[str], seam: str = SEAM) -> Dict[str, List[int]]:
    """TRAIN / TEST / FULL индексы.  Окно, лежащее целиком с одной стороны шва, — ОТКАЗ:
    `perf([])` вернул бы нули, и ПУСТОЕ окно стало бы неотличимо от окна с нулевой доходностью
    (та же дверь, что `require_straddle` в #169)."""
    train = [i for i, d in enumerate(axis) if d < seam]
    test = [i for i, d in enumerate(axis) if d >= seam]
    if not train or not test:
        raise Unmeasured(f"ось не лежит по обе стороны шва {seam}: TRAIN {len(train)} / "
                         f"TEST {len(test)}")
    return {"TRAIN": train, "TEST": test, "FULL": list(range(len(axis)))}


POPULATION_CLASSES: Tuple[str, ...] = ("mark_path", "mark_sparse", "accrual_only", "frozen")


def producing_population(axis: Sequence[str], marks: Mapping[str, Mapping[str, Optional[float]]],
                         rets: Mapping[str, Sequence[float]], idx: Sequence[int], *,
                         const_max: float = CONST_MAX_CHANGE_FRAC,
                         declared: Optional[Mapping[str, int]] = None) -> Dict[str, Any]:
    """ЧЕТЫРЕ населения окна, различимые (инв. #17): `mark_path` · `mark_sparse` ·
    `accrual_only` · `frozen`.

    * `mark_path`    — марка ходит чаще порога: книга СПОСОБНА произвести просадку;
    * `mark_sparse`  — крюк марки есть и марка менялась, но реже порога.  Это НЕ «начисление»:
      одиннадцати ходов хватило `levered_restaking`, чтобы напечатать −19,6 % просадки на TRAIN,
      и назвать её книгой без риска значило бы выбросить наблюдённую просадку;
    * `accrual_only` — крюка марки НЕТ ни в один день (`declared == 0`): просадку произвести не
      может ПО ПОСТРОЕНИЮ, доходность идёт начислением (#154 §2.1 — это не дефект);
    * `frozen`       — в этом окне не двинулись ни марка, ни доходность: книга не произвела
      НИ ОДНОГО наблюдения, и её ноль в равновесном портфеле есть деление, а не замер.

    `declared` (число дней с объявленным `mtm_source` в этом окне) отделяет `accrual_only` от
    `mark_sparse`: без него книга без крюка и книга с одним ходом марки неразличимы.
    """
    out: Dict[str, List[str]] = {c: [] for c in POPULATION_CLASSES}
    detail: Dict[str, Dict[str, Any]] = {}
    for b in sorted(marks):
        days = [axis[i] for i in idx]
        vals = [marks[b].get(d) for d in days]
        tr = max(len(vals) - 1, 0)
        ch = sum(1 for i in range(1, len(vals)) if vals[i] != vals[i - 1])
        mark_frac = (ch / tr) if tr else None
        moves = sum(1 for i in idx if rets[b][i] != 0.0)
        ret_frac = moves / len(idx) if idx else None
        has_hook = bool((declared or {}).get(b, 1))
        if mark_frac is not None and mark_frac >= const_max:
            cls = "mark_path"
        elif not ret_frac and not ch:
            cls = "frozen"
        elif has_hook and ch:
            cls = "mark_sparse"
        else:
            cls = "accrual_only"
        out[cls].append(b)
        detail[b] = {"mark_frac": mark_frac, "ret_frac": ret_frac, "changes": ch,
                     "declared": (declared or {}).get(b), "class": cls}
    return {"population": out, "detail": detail}


def ew(rets: Mapping[str, Sequence[float]], books: Sequence[str], idx: Sequence[int]) -> List[float]:
    if not books:
        raise Unmeasured("равновесный портфель из нуля книг не определён")
    return [sum(rets[b][i] for b in books) / len(books) for i in idx]


def dilution(rets: Mapping[str, Sequence[float]], all_books: Sequence[str],
             observed: Sequence[str], idx: Sequence[int]) -> Dict[str, Any]:
    """Статистика EW по ВСЕМ книгам против EW по книгам, которые в этом окне движутся, и
    отношение просадок.  Отношение не определено при нулевой просадке — тогда `None` с
    причиной, а не единица."""
    wide = rpe.perf(ew(rets, list(all_books), idx))
    narrow = rpe.perf(ew(rets, list(observed), idx))
    ratio = None
    if wide["maxdd"] < 0:
        ratio = narrow["maxdd"] / wide["maxdd"]
    return {"all": wide, "observed": narrow, "n_all": len(all_books),
            "n_observed": len(observed), "dd_ratio": ratio, "n_days": len(idx)}


# ── печать ──────────────────────────────────────────────────────────────────────────────────

def _pf(x: Optional[float], digits: int = 1) -> str:
    return "н/д" if x is None else f"{100.0 * x:.{digits}f}%"


def section_provenance(panel_dir: Path, rates_dir: Path, *, work_root: Path,
                       runner: Callable[..., Any] = default_runner) -> Dict[str, Any]:
    committed: Dict[str, List[dict]] = {}
    skipped: Dict[str, str] = {}
    for sub in sorted(panel_dir.glob("*/realized_series.jsonl")):
        try:
            committed[sub.parent.name] = backtest_rows(sub)
        except Unmeasured as exc:
            skipped[sub.parent.name] = str(exc)
    if not committed:
        raise Unmeasured(f"ни одной читаемой книги в {panel_dir}")
    census = {b: mark_census(rows) for b, rows in committed.items()}
    verdict = {}
    for b, c in census.items():
        try:
            verdict[b] = classify_mark(c)
        except Unmeasured as exc:
            verdict[b] = f"unmeasured: {exc}"
    fields = real_feed_fields(rates_dir)
    start, end = feed_axis(fields)
    abl = ablation_attribution(fields, start, end, runner=runner, work_root=work_root)
    classes = {b: source_class(abl["attribution"][b]) for b in abl["books"]}
    fid = {b: fidelity(abl["base"].get(b) or [], committed.get(b) or [])
           for b in abl["books"] if b in committed}
    band = constant_threshold_band({b: c["change_frac"] for b, c in census.items()})
    return {"census": census, "verdict": verdict, "skipped": skipped, "attribution": abl,
            "classes": classes, "fidelity": fid, "threshold_band": band}


def print_provenance(res: Mapping[str, Any]) -> None:
    print("## #174 MPX — провенанс марки бэктест-блока панели\n")
    print("§1 НАБЛЮДЁННАЯ ПЕРЕПИСЬ (байты панели, блок phase=backtest)\n")
    print(f"{'книга':20s} {'дней':>5s} {'объявл':>7s} {'null':>5s} {'разл':>5s} "
          f"{'меняется':>9s} {'макс.плато':>10s}  вердикт")
    for b in sorted(res["census"]):
        c = res["census"][b]
        print(f"{b:20s} {c['n']:5d} {c['declared']:7d} {c['null']:5d} {c['distinct']:5d} "
              f"{_pf(c['change_frac']):>9s} {c['longest_const_run']:10d}  {res['verdict'][b]}")
    for b, why in sorted(res.get("skipped", {}).items()):
        print(f"{b:20s} НЕ ИЗМЕРЕНО: {why}")
    lo, hi = res["threshold_band"]
    print(f"\nbreak-even порога «константа» (сейчас {CONST_MAX_CHANGE_FRAC:.0%}): разбиение то же "
          f"для любого порога в ({_pf(lo)} ; {_pf(hi)})")
    abl = res["attribution"]
    print(f"\n§2 АТРИБУЦИЯ ФИДА — ДИФФЕРЕНЦИАЛЬНЫЙ ПРОГОН, ось полного наблюдения "
          f"{abl['axis'][0]} … {abl['axis'][1]}\n")
    head = "".join(f"{f.replace('_series', '')[:10]:>12s}" for f in ALL_FEEDS)
    print(f"{'книга':20s}{head}   класс  верность рек.")
    for b in abl["books"]:
        row = "".join(f"{abl['attribution'][b][f]:>12s}" for f in ALL_FEEDS)
        f = res["fidelity"].get(b) or {}
        fv = _pf(f.get("frac")) if f.get("frac") is not None else (f.get("reason") or "н/д")
        print(f"{b:20s}{row}   {res['classes'][b]:<10s} {fv}")
    const = [b for b, v in res["verdict"].items() if v in ("constant", "no_hook")]
    print(f"\nкниги с маркой-КОНСТАНТОЙ (поимённо, приёмка заказа #173): "
          f"{', '.join(sorted(const)) if const else 'нет'}")


def section_deadweight(panel_dir: Path, *, seam: str = SEAM) -> Dict[str, Any]:
    axis, rets, books = rpe.plb_load(panel_dir)
    marks: Dict[str, Dict[str, Optional[float]]] = {}
    declared: Dict[str, Dict[str, Optional[str]]] = {}
    for b in books:
        rows = backtest_rows(panel_dir / b / "realized_series.jsonl")
        marks[b] = {str(r.get("date")): r.get("mtm_today_pct") for r in rows}
        declared[b] = {str(r.get("date")): r.get("mtm_source") for r in rows}
    win = window_index(axis, seam)
    out: Dict[str, Any] = {"axis": [axis[0], axis[-1]], "n": len(axis), "books": books,
                           "seam": seam, "windows": {}}
    for name, idx in win.items():
        days = {axis[i] for i in idx}
        decl = {b: sum(1 for d, s in declared[b].items() if d in days and s) for b in books}
        pop = producing_population(axis, marks, rets, idx, declared=decl)
        p = pop["population"]
        # ПЕРВИЧНЫЙ срез — «книга произвела в этом окне ХОТЬ ОДНО наблюдение»: он однозначен,
        # потому что `frozen` есть ровно ноль каждый день окна.  ВТОРИЧНЫЙ — население, способное
        # произвести просадку.  Два среза отвечают на два разных вопроса и не подменяют друг друга.
        not_frozen = sorted(set(books) - set(p["frozen"]))
        out["windows"][name] = {
            "n_days": len(idx), "population": p, "detail": pop["detail"],
            "not_frozen": dilution(rets, books, not_frozen, idx) if not_frozen else None,
            "mark_path": dilution(rets, books, p["mark_path"], idx) if p["mark_path"] else None,
        }
    return out


def print_deadweight(res: Mapping[str, Any]) -> None:
    print("\n## #175 DWD — цена деления на десять, когда движутся не десять\n")
    print(f"ось {res['axis'][0]} … {res['axis'][1]} ({res['n']} дней), шов {res['seam']}\n")
    for name in ("TRAIN", "TEST", "FULL"):
        w = res["windows"][name]
        pop = w["population"]
        print(f"{name} ({w['n_days']} дней): " + " · ".join(
            f"{c} {len(pop[c])}" for c in POPULATION_CLASSES))
        for c in POPULATION_CLASSES:
            if pop[c] and c != "mark_path":
                print(f"    {c:12s} поимённо: {', '.join(pop[c])}")
        for cut, label in (("not_frozen", "произвели хоть одно наблюдение"),
                           ("mark_path", "способны произвести просадку")):
            d = w[cut]
            if not d:
                print(f"    [{label}] НЕ ИЗМЕРЕНО: население пусто")
                continue
            a, o = d["all"], d["observed"]
            print(f"    EW по {d['n_all']:2d}: APY {a['apy'] * 100:7.2f} %  "
                  f"maxDD {a['maxdd'] * 100:7.2f} %  Calmar {a['calmar']:6.2f}   против "
                  f"EW по {d['n_observed']:2d} ({label}): APY {o['apy'] * 100:7.2f} %  "
                  f"maxDD {o['maxdd'] * 100:7.2f} %  Calmar {o['calmar']:6.2f}")
            r = d["dd_ratio"]
            print("        просадка занижена широким знаменателем в "
                  + (f"{r:.2f} раза" if r is not None else "НЕ ИЗМЕРЕНО (просадка EW-10 = 0)"))
        print()


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ or "")
    ap.add_argument("--section", choices=("provenance", "deadweight", "all"), default="all")
    ap.add_argument("--panel-dir", default=None, help="каталог панели (умолчание — живой data/)")
    ap.add_argument("--rates-dir", default=None, help="каталог реальных наборов rates_desk")
    ap.add_argument("--work-dir", default=None,
                    help="ОДНОРАЗОВЫЙ каталог прогонов (умолчание — tempfile, удаляется)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(list(argv) if argv is not None else None)

    root = Path(__file__).resolve().parent.parent
    panel = Path(args.panel_dir) if args.panel_dir else root / "data" / "aggressive_lab"
    rates = Path(args.rates_dir) if args.rates_dir else root / "data" / "rates_desk"
    tmp = None
    work = Path(args.work_dir) if args.work_dir else None
    if work is None:
        tmp = tempfile.mkdtemp(prefix="mpx174_")
        work = Path(tmp)
    out: Dict[str, Any] = {}
    try:
        if args.section in ("provenance", "all"):
            out["provenance"] = section_provenance(panel, rates, work_root=work)
        if args.section in ("deadweight", "all"):
            out["deadweight"] = section_deadweight(panel)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    if args.json:
        print(json.dumps(out, indent=2, default=str, ensure_ascii=False))
        return 0
    if "provenance" in out:
        print_provenance(out["provenance"])
    if "deadweight" in out:
        print_deadweight(out["deadweight"])
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
