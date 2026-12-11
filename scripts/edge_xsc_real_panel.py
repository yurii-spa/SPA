"""
scripts/edge_xsc_real_panel.py — реестр #184 (XSC-REAL) и #185 (BCF).

ИСПОЛНЕНИЕ ЗАКАЗА #183 §6 и ответ на его собственную оговорку (б).

════════════════════════════════════════════════════════════════════════════════════════════
ЧТО ЗАКАЗ ПРОСИЛ И ЧТО В ЕГО ПРОЗЕ ОКАЗАЛОСЬ НЕВЕРНЫМ
════════════════════════════════════════════════════════════════════════════════════════════
#183 §6 печатает команду запуска на реальной панели:

    python3 scripts/edge_xsd_cash_buffer.py  # script already supports real panel via --panel-dir

Замер 2026-12-11: у `scripts/edge_xsd_cash_buffer.py` НЕТ argparse ВОВСЕ
(`grep -nE "add_argument|argparse" scripts/edge_xsd_cash_buffer.py` → ни одной строки), а
панель он берёт единственным путём — `fixtures._build_backtest_series(_SPEC[b])` по
пятибуквенному списку BOOKS, в котором два имени (`lrt_carry`, `variant_d`) на реальной
панели НЕ СУЩЕСТВУЮТ. Флага `--panel-dir` не было никогда. Это тот класс, что memory
называет «число в прозе СВОЕГО ЖЕ заказа — не замер»: исполняющая сессия, поверившая §6,
получила бы фикстурный прогон под именем реального.

Поэтому проводка написана заново здесь, а НЕ дописана флагом к чужому прибору: у того
прибора зашит состав книг, и подмена каталога дала бы KeyError, а не панель.

════════════════════════════════════════════════════════════════════════════════════════════
ДВЕ ГИПОТЕЗЫ
════════════════════════════════════════════════════════════════════════════════════════════
#184 XSC-REAL — XSD + маршрут α вытесненного капитала в RWA-кэш, на РЕАЛЬНОЙ панели.
    score(b,t)   = среднее r_b за [t−L, t−1]              (критерий XSD, #40)
    demoted(b,t) = b в нижних k по score; возврат после M дней вне нижних k
    cash_w(t)    = α · (n_demoted / N);  выжившим — (1−α) · (n_demoted / N)
    α = 0 → чистый XSD.  α = 1 → весь вытесненный капитал в кэш.

#185 BCF — Breadth-Cash Floor: ТОТ ЖЕ маршрут, но доля кэша НЕ ПОДБИРАЕТСЯ, а НАБЛЮДАЕТСЯ.
    Оговорка (б) самого #183: «α оценивается по 3 кризисным наблюдениям; severe overfitting
    risk». BCF убирает α как свободное число:
        cash_w(t) = breadth(t) / N,   breadth(t) = #{b : score(b,t) < 0}
    Ни одного подбираемого параметра кроме L (общего с XSD). Когда все книги больны —
    портфель весь в кэше; когда ни одна — вложен целиком. Гипотеза: наблюдаемая ширина
    несёт то же, что подобранная α, и потому не может быть переподогнана.

════════════════════════════════════════════════════════════════════════════════════════════
ПОРОГИ И ГЕОМЕТРИЯ — ОБЪЯВЛЕНЫ ДО ПЕРВОГО ЧИСЛА
════════════════════════════════════════════════════════════════════════════════════════════
• Панель: `data/aggressive_lab/*/realized_series.jsonl`, ЕДИНСТВЕННОЙ дверью
  `edge_real_panel_ensemble.plb_load` (phase="backtest", возвраты из equity_usd, fail-CLOSED).
  Читается из КОПИИ каталога (--panel-dir), прод-`data/` не открывается на запись никогда.
• Швы (как у #180 TVB-REAL): 2025-06-30 и 2026-01-01. TRAIN = дни < шва, TEST = дни ≥ шва.
• Сетка XSC (как объявил #183): k ∈ {1,2,3}, M ∈ {10,20,40}, α ∈ {0, .10, .25, .50, .75, 1.0},
  L = 60.
• Оборот: 10 бп на единицу двустороннего оборота (соглашение #40).
• RWA_DAILY = 3.4 % / 365 (консервативный пол реестра).
• ПОШЛИНА ВХОДА (#129): Calmar есть риск-мера ТОЛЬКО при maxDD ≥ 96 бп. Ниже порога
  Calmar НЕ ПЕЧАТАЕТСЯ как вердикт — третий исход «НЕ риск-мера» (инв. #17).
• Два состава вселенной, потому что реальная панель несёт СОБСТВЕННЫЙ кэш:
    U_all    — все книги панели;
    U_mature — только книги с НАБЛЮДЁННОЙ в TRAIN просадкой ≥ пошлины входа.
  На U_all книга, у которой 0 дней вниз (замер #180: `points_farm`, std 2,8·10⁻⁸), уже
  работает как кэш с доходностью выше RWA, поэтому маршрут в кэш обязан быть измерен и БЕЗ неё.
• КОНТРОЛЬ, решающий вердикт — static-cash-twin: для каждой конфигурации берётся её
  РЕАЛИЗОВАННАЯ средняя доля кэша w̄ на окне и строится СТАТИЧЕСКИЙ портфель с той же
  постоянной долей кэша и равным весом книг. Если XSC/BCF не обгоняет своего двойника,
  то выигрыш дало РАЗБАВЛЕНИЕ кэшем, а не ВЫБОР МОМЕНТА — и эджа нет.
  Порог признания «выбор момента несёт информацию»: ΔAPY_TEST ≥ +0,50 п.п. против двойника
  при не худшей maxDD.

ЧЕСТНЫЕ ОГОВОРКИ
  (а) Все числа — [bt] [L1] на реальной advisory-панели; НЕ реализованные результаты.
  (б) Ось — только phase="backtest" (дверь plb_load): phase="forward" в неё не входит ПО
      ПОСТРОЕНИЮ, и это граница ОХВАТА, а не замер пустоты forward-блока.
  (в) IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True | RiskPolicy v1.0 не читалась и не менялась.
  (г) spa_core/execution не импортирован; живой трек не открывался; капитал не двигался.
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

from scripts.edge_real_panel_ensemble import perf, plb_load  # noqa: E402

# ── объявленные до первого числа константы ───────────────────────────────────────────────
RWA_DAILY = 3.4 / 100.0 / 365.0
COST_BPS = 10.0
L_WINDOW = 60
SEAMS: Tuple[str, ...] = ("2025-06-30", "2026-01-01")
K_GRID: Tuple[int, ...] = (1, 2, 3)
M_GRID: Tuple[int, ...] = (10, 20, 40)
ALPHA_GRID: Tuple[float, ...] = (0.0, 0.10, 0.25, 0.50, 0.75, 1.0)
ENTRY_TOLL = 0.0096          # 96 бп, #129 — ниже этого Calmar НЕ риск-мера
TWIN_EDGE_PP = 0.50          # п.п. APY, которые «выбор момента» обязан дать сверх двойника
MOVED_EPS = 1e-7             # «марка двигалась» (как #179/#180)


# ── третий исход у Calmar (инв. #17) ─────────────────────────────────────────────────────
def calmar_or_unmeasured(apy: float, maxdd_abs: float) -> Tuple[Optional[float], str]:
    """Calmar ТОЛЬКО когда просадка пережила пошлину входа.

    Три исхода различимы: число · НЕ риск-мера (просадка ниже пошлины) · просадки нет вовсе.
    Возврат (None, причина) — это НЕ ноль и НЕ бесконечность: подставить любое из них
    значило бы выдать неизмеренное за измеренное.
    """
    if maxdd_abs <= 1e-12:
        return None, "просадки в окне НЕ НАБЛЮДЕНО — Calmar НЕ ИЗМЕРЕН"
    if maxdd_abs < ENTRY_TOLL:
        return None, f"maxDD {maxdd_abs * 100:.3f}% < пошлины входа {ENTRY_TOLL * 100:.2f}% — НЕ риск-мера"
    return apy / maxdd_abs, "измерено"


# ── критерий XSD: скользящее среднее, строго причинное ───────────────────────────────────
def trailing_mean(r: Sequence[float], L: int) -> List[Optional[float]]:
    """score[i] = mean(r[i-L : i]) — окно СТРОГО до дня i. score[i] < L ⇒ None."""
    out: List[Optional[float]] = []
    for i in range(len(r)):
        out.append(None if i < L else sum(r[i - L:i]) / L)
    return out


def book_census(axis: Sequence[str], rets: Dict[str, List[float]], books: Sequence[str],
                upto_idx: int) -> Dict[str, dict]:
    """Зрелость каждой книги в окне [0, upto_idx): дни вниз, std, наблюдённая просадка."""
    out: Dict[str, dict] = {}
    for b in books:
        win = list(rets[b][:upto_idx])
        p = perf(win)
        moved = sum(1 for x in win if abs(x) > MOVED_EPS)
        down = sum(1 for x in win if x < -MOVED_EPS)
        out[b] = {
            "n": len(win),
            "moved": moved,
            "down_days": down,
            "distinct": len(set(win)),
            "std": statistics.pstdev(win) if len(win) > 1 else 0.0,
            "apy": p["apy"],
            "maxdd": abs(p["maxdd"]),
            "mature": abs(p["maxdd"]) >= ENTRY_TOLL,
        }
    return out


# ── общая проводка: веса → доходность портфеля (ОДНА дверь на оба режима) ────────────────
def run_weights(rets: Dict[str, List[float]], books: Sequence[str],
                weights: List[Dict[str, float]], lo: int, hi: int) -> Dict[str, object]:
    """Прогнать объявленный путь весов по окну [lo, hi).

    `weights[i]` — словарь {книга: вес} плюс ключ "_cash"; сумма ≤ 1. Возврат дня i берётся
    ПОЛНОСТЬЮ (никакого знания о дне i в весах дня i — причинность держит вызывающий).
    Оборот считается против весов ПРЕДЫДУЩЕГО дня окна, первый день — против равных весов.
    """
    if hi - lo < 2:
        raise ValueError(f"окно {hi - lo} дн. — отказываюсь судить портфель на нём")
    series: List[float] = []
    cash_track: List[float] = []
    n = len(books)
    prev = {b: 1.0 / n for b in books}
    prev["_cash"] = 0.0
    turnover = 0.0
    for i in range(lo, hi):
        w = weights[i]
        tw = sum(abs(w.get(b, 0.0) - prev.get(b, 0.0)) for b in books)
        tw += abs(w.get("_cash", 0.0) - prev.get("_cash", 0.0))
        turnover += tw
        book_r = sum(w.get(b, 0.0) * rets[b][i] for b in books)
        port_r = book_r + w.get("_cash", 0.0) * RWA_DAILY - tw * (COST_BPS / 10_000.0)
        series.append(port_r)
        cash_track.append(w.get("_cash", 0.0))
        prev = dict(w)
    p = perf(series)
    maxdd = abs(p["maxdd"])
    cal, cal_why = calmar_or_unmeasured(p["apy"], maxdd)
    return {
        "apy": p["apy"], "maxdd": maxdd, "calmar": cal, "calmar_why": cal_why,
        "vol": p["vol"], "n_days": hi - lo,
        "turnover_yr": turnover / ((hi - lo) / 365.0),
        "cash_mean": sum(cash_track) / len(cash_track),
        "cash_max": max(cash_track),
    }


# ── XSC: веса ────────────────────────────────────────────────────────────────────────────
def xsc_weights(rets: Dict[str, List[float]], books: Sequence[str],
                k: int, m_days: int, alpha: float) -> Tuple[List[Dict[str, float]], List[int]]:
    """Путь весов XSD+α и ширина демоушена по дням.

    Причинность: состояние демоушена дня i обновляется по score[i-1], то есть по возвратам
    до закрытия дня i-2 включительно; к дню i оно уже известно.
    Fail-CLOSED: рангуемых книг ≤ k ⇒ состояние ЗАМОРОЖЕНО (не демотируем наугад).
    """
    n = len(books)
    if not 1 <= k < n:
        raise ValueError(f"k={k} при {n} книгах — отказываюсь: демоушен обязан оставить выживших")
    scores = {b: trailing_mean(rets[b], L_WINDOW) for b in books}
    demoted = {b: False for b in books}
    good_run = {b: 0 for b in books}
    path: List[Dict[str, float]] = []
    breadth: List[int] = []
    n_days = len(rets[books[0]])
    for i in range(n_days):
        if i > 0:
            j = i - 1
            rankable = [b for b in books if scores[b][j] is not None]
            if len(rankable) > k:
                order = sorted(rankable, key=lambda b: (float(scores[b][j]), b))
                bottom = set(order[:k])
                for b in books:
                    in_bottom = b in bottom
                    good_run[b] = 0 if in_bottom else good_run[b] + 1
                    if demoted[b]:
                        if good_run[b] >= m_days:
                            demoted[b] = False
                    elif in_bottom:
                        demoted[b] = True
        eligible = [b for b in books if not demoted[b]]
        if not eligible:
            w = {b: 1.0 / n for b in books}
            w["_cash"] = 0.0
        else:
            displaced = (n - len(eligible)) / n
            w = {}
            for b in books:
                w[b] = 0.0 if demoted[b] else 1.0 / n + (1.0 - alpha) * displaced / len(eligible)
            w["_cash"] = alpha * displaced
        path.append(w)
        breadth.append(n - len(eligible))
    return path, breadth


# ── BCF: веса БЕЗ подбираемого параметра ─────────────────────────────────────────────────
def bcf_weights(rets: Dict[str, List[float]], books: Sequence[str]
                ) -> Tuple[List[Dict[str, float]], List[int]]:
    """cash_w(t) = breadth(t)/N, breadth = #книг с ОТРИЦАТЕЛЬНЫМ скользящим средним.

    Ни одного свободного числа кроме L (общего с XSD). Остальной капитал — равным весом
    по книгам с НЕотрицательным средним; таких нет ⇒ весь капитал в кэше (fail-CLOSED:
    это ОТКАЗ держать риск, а не ставка на отскок).
    Пока score не определён (i < L) — равные веса, кэша нет: наблюдения ширины ещё НЕТ,
    и подставлять вместо него ноль кэша значит честно сказать «сигнала нет», а не «всё хорошо».
    """
    n = len(books)
    scores = {b: trailing_mean(rets[b], L_WINDOW) for b in books}
    path: List[Dict[str, float]] = []
    breadth: List[int] = []
    n_days = len(rets[books[0]])
    for i in range(n_days):
        j = i - 1
        ready = j >= 0 and all(scores[b][j] is not None for b in books)
        if not ready:
            w = {b: 1.0 / n for b in books}
            w["_cash"] = 0.0
            path.append(w)
            breadth.append(0)
            continue
        sick = [b for b in books if float(scores[b][j]) < 0.0]
        healthy = [b for b in books if b not in sick]
        cash = len(sick) / n
        w = {b: (0.0 if b in sick else (1.0 - cash) / len(healthy)) for b in books} if healthy \
            else {b: 0.0 for b in books}
        w["_cash"] = cash if healthy else 1.0
        path.append(w)
        breadth.append(len(sick))
    return path, breadth


# ── контроль: статический двойник с той же средней долей кэша ────────────────────────────
def static_twin_weights(books: Sequence[str], cash_w: float, n_days: int) -> List[Dict[str, float]]:
    """ПОСТОЯННАЯ доля кэша cash_w, остальное равным весом. Выбора момента НЕТ по построению."""
    n = len(books)
    w = {b: (1.0 - cash_w) / n for b in books}
    w["_cash"] = cash_w
    return [dict(w) for _ in range(n_days)]


def scaled_cash_twin(path: Sequence[Dict[str, float]], books: Sequence[str],
                     cash_w: float) -> List[Dict[str, float]]:
    """ТОТ ЖЕ путь ОТБОРА, но доля кэша ПОСТОЯННА и равна cash_w.

    Это единственный контроль, изолирующий ось α (и ось ширины у BCF) от оси ОТБОРА.
    Прежняя редакция сравнивала XSC с равновесным портфелем — и тогда строка α=0,
    у которой кэша НЕТ ВОВСЕ, тоже «обгоняла двойника на +13 п.п.». То есть мера отвечала
    на вопрос «стоит ли чего-нибудь отбор XSD» (ответ #40, уже известный) вместо
    заказанного «стоит ли чего-нибудь МАРШРУТ α». Зелёный ответ на свой вопрос ответом
    на нужный не является.

    Построение: рисковые веса дня берутся из пути как ДОЛИ рискового капитала (нормируются
    на свою сумму) и умножаются на (1 − cash_w); кэш — ровно cash_w каждый день.
    День, в котором рисковых весов нет вовсе (всё в кэше), остаётся весь в кэше: выдумывать
    ему состав значило бы подменить отказ ставкой.
    """
    out: List[Dict[str, float]] = []
    for w in path:
        risky = {b: w.get(b, 0.0) for b in books}
        tot = sum(risky.values())
        if tot <= 1e-12:
            nw = {b: 0.0 for b in books}
            nw["_cash"] = 1.0
        else:
            nw = {b: risky[b] / tot * (1.0 - cash_w) for b in books}
            nw["_cash"] = cash_w
        out.append(nw)
    return out


def seam_index(axis: Sequence[str], seam: str) -> int:
    return next((i for i, d in enumerate(axis) if d >= seam), len(axis))


def require_straddle(axis: Sequence[str], seam: str, *, min_side: int = 120) -> int:
    """Шов обязан РАЗРЕЗАТЬ ось, и обе половины — быть судимыми.

    Урок памяти «пустое окно TRAIN/TEST у perf([]) = нули»: perf пустого окна отвечает
    нулями, и «TEST APY 0,00 %» читается как замер окна, которого НЕТ. Поэтому шов
    проверяется ДО любого числа и отказывает громко.
    """
    idx = seam_index(axis, seam)
    left, right = idx, len(axis) - idx
    if left < min_side or right < min_side:
        raise RuntimeError(
            f"шов {seam}: TRAIN {left} дн. · TEST {right} дн. при пороге {min_side} — "
            f"отказываюсь судить окно, которого нет"
        )
    return idx


# ── отчёт ────────────────────────────────────────────────────────────────────────────────
def _cal(v: Optional[float], why: str) -> str:
    return f"{v:.2f}" if v is not None else f"НЕ ИЗМЕРЕН ({why})"


def run(panel_dir: Path, *, verbose: bool = True,
        seams: Sequence[str] = SEAMS, min_side: int = 120) -> Dict[str, object]:
    """Прогон на панели `panel_dir`.

    `seams` — ВХОД с объявленным умолчанием (швы #180), а не вшитая константа: иначе
    сцена с другой осью не могла бы позвать эту дверь ВОВСЕ, и сквозной путь остался бы
    без единого контроля (тот же приём, что «время — вход, а не окружение»).
    Боевой вызов умолчание не передаёт и потому не меняется ни одним знаком.
    """
    axis, rets, books_all = plb_load(panel_dir)
    report: Dict[str, object] = {
        "panel_dir": str(panel_dir),
        "axis_from": axis[0], "axis_to": axis[-1], "axis_days": len(axis),
        "books_all": list(books_all),
        "entry_toll_pct": ENTRY_TOLL * 100,
        "seams": {},
        "seams_declared": list(seams),
    }
    if verbose:
        print("=" * 92)
        print("#184 XSC-REAL + #185 BCF — РЕАЛЬНАЯ панель aggressive_lab  [bt] [L1]")
        print(f"ось: {axis[0]} … {axis[-1]}  ({len(axis)} дн.)  ·  книг: {len(books_all)}")
        print(f"пошлина входа (#129): maxDD < {ENTRY_TOLL*100:.2f}% ⇒ Calmar НЕ риск-мера")
        print("=" * 92)

    for seam in seams:
        idx = require_straddle(axis, seam, min_side=min_side)
        census = book_census(axis, rets, books_all, idx)
        mature = [b for b in books_all if census[b]["mature"]]
        seam_out: Dict[str, object] = {
            "train_days": idx, "test_days": len(axis) - idx,
            "census": census, "mature": list(mature), "universes": {},
        }
        if verbose:
            print(f"\n{'='*92}\nШОВ {seam}  ·  TRAIN {idx} дн.  ·  TEST {len(axis)-idx} дн.\n{'='*92}")
            print(f"{'книга':20} {'дней вниз':>10} {'разных':>7} {'std':>11} "
                  f"{'TRAIN APY':>10} {'TRAIN maxDD':>12} {'зрелая':>7}")
            for b in books_all:
                c = census[b]
                print(f"{b:20} {c['down_days']:10} {c['distinct']:7} {c['std']:11.2e} "
                      f"{c['apy']*100:9.2f}% {c['maxdd']*100:11.3f}% {'ДА' if c['mature'] else 'нет':>7}")
            print(f"зрелых книг (TRAIN maxDD ≥ {ENTRY_TOLL*100:.2f}%): {len(mature)} — {', '.join(mature) or '—'}")

        for uname, universe in (("U_all", list(books_all)), ("U_mature", list(mature))):
            if len(universe) < 3:
                seam_out["universes"][uname] = {
                    "status": "НЕ ИЗМЕРЕНО",
                    "why": f"книг в вселенной {len(universe)} (< 3) — демоушен не оставил бы выживших",
                }
                if verbose:
                    print(f"\n[{uname}] НЕ ИЗМЕРЕНО: книг {len(universe)} < 3")
                continue
            u_out = _run_universe(rets, universe, idx, len(axis), uname, verbose=verbose)
            seam_out["universes"][uname] = u_out
        report["seams"][seam] = seam_out  # type: ignore[index]
    return report


def _run_universe(rets: Dict[str, List[float]], universe: List[str], idx: int, n_axis: int,
                  uname: str, *, verbose: bool) -> Dict[str, object]:
    out: Dict[str, object] = {"books": list(universe), "xsc": {}, "bcf": {}, "ew": {}}
    n = len(universe)
    ew_path = [{**{b: 1.0 / n for b in universe}, "_cash": 0.0} for _ in range(n_axis)]
    ew_tr = run_weights(rets, universe, ew_path, 0, idx)
    ew_te = run_weights(rets, universe, ew_path, idx, n_axis)
    out["ew"] = {"train": ew_tr, "test": ew_te}
    if verbose:
        print(f"\n[{uname}]  книг {n}: {', '.join(universe)}")
        print(f"  опорный нуль EW   TRAIN APY {ew_tr['apy']*100:7.2f}%  maxDD {ew_tr['maxdd']*100:6.3f}%"
              f"   ‖  TEST APY {ew_te['apy']*100:7.2f}%  maxDD {ew_te['maxdd']*100:6.3f}%  "
              f"Calmar {_cal(ew_te['calmar'], str(ew_te['calmar_why']))}")

    # ── XSC сетка ────────────────────────────────────────────────────────────────────────
    rows: List[dict] = []
    for k in K_GRID:
        if k >= n:
            continue
        for m_days in M_GRID:
            for alpha in ALPHA_GRID:
                path, breadth = xsc_weights(rets, universe, k, m_days, alpha)
                tr = run_weights(rets, universe, path, 0, idx)
                te = run_weights(rets, universe, path, idx, n_axis)
                # контроль ОТБОРА (равный вес + та же средняя доля кэша) — ось #40, не ось α
                twin = run_weights(rets, universe,
                                   static_twin_weights(universe, float(te["cash_mean"]), n_axis),
                                   idx, n_axis)
                # контроль ОСИ α: ТОТ ЖЕ отбор XSD(k,M), кэш ПОСТОЯНЕН и равен w̄ этой строки
                base_path, _ = xsc_weights(rets, universe, k, m_days, 0.0)
                atwin = run_weights(
                    rets, universe,
                    scaled_cash_twin(base_path, universe, float(te["cash_mean"])),
                    idx, n_axis)
                rows.append({
                    "k": k, "M": m_days, "alpha": alpha,
                    "train": tr, "test": te, "twin": twin, "atwin": atwin,
                    "systemic_frac_test": sum(1 for x in breadth[idx:] if x >= 3) / max(1, n_axis - idx),
                    "breadth_mean_test": sum(breadth[idx:]) / max(1, n_axis - idx),
                })
    out["xsc"] = rows

    # ── BCF ──────────────────────────────────────────────────────────────────────────────
    bpath, bbreadth = bcf_weights(rets, universe)
    btr = run_weights(rets, universe, bpath, 0, idx)
    bte = run_weights(rets, universe, bpath, idx, n_axis)
    btwin = run_weights(rets, universe,
                        static_twin_weights(universe, float(bte["cash_mean"]), n_axis),
                        idx, n_axis)
    # контроль ОСИ ШИРИНЫ: ТОТ ЖЕ отбор «здоровых», но доля кэша ПОСТОЯННА и равна w̄
    batwin = run_weights(rets, universe,
                         scaled_cash_twin(bpath, universe, float(bte["cash_mean"])),
                         idx, n_axis)
    out["bcf"] = {
        "train": btr, "test": bte, "twin": btwin, "atwin": batwin,
        "breadth_mean_test": sum(bbreadth[idx:]) / max(1, n_axis - idx),
        "systemic_frac_test": sum(1 for x in bbreadth[idx:] if x >= 3) / max(1, n_axis - idx),
    }

    if verbose:
        base = [r for r in rows if r["alpha"] == 0.0]
        print(f"\n  ── #184 XSC: TEST по α (лучшая (k,M) по TEST APY при каждом α) ──")
        print(f"  {'α':>5} {'k':>2} {'M':>3} {'TEST APY':>9} {'TEST maxDD':>11} {'кэш w̄':>7} "
              f"{'EW-двойн':>11} {'Δ отбор':>9} ‖ {'α-двойн APY':>8} {'α-дв maxDD':>9} "
              f"{'Δ APY':>8} {'Δ maxDD':>9}")
        print(f"  {'':>5} {'':>2} {'':>3} {'':>9} {'':>11} {'':>7} {'':>11} {'(ось #40)':>9} "
              f"‖ {'ОСЬ α — только эти два столбца о заказе #183':>8}")
        for alpha in ALPHA_GRID:
            cand = [r for r in rows if r["alpha"] == alpha]
            if not cand:
                continue
            best = max(cand, key=lambda r: r["test"]["apy"])
            d = (best["test"]["apy"] - best["twin"]["apy"]) * 100
            da = (best["test"]["apy"] - best["atwin"]["apy"]) * 100
            ddd = (best["test"]["maxdd"] - best["atwin"]["maxdd"]) * 100
            print(f"  {alpha:5.2f} {best['k']:2} {best['M']:3} {best['test']['apy']*100:8.2f}% "
                  f"{best['test']['maxdd']*100:10.3f}% "
                  f"{best['test']['cash_mean']*100:6.1f}% {best['twin']['apy']*100:11.2f}% "
                  f"{d:+9.2f} ‖ {best['atwin']['apy']*100:8.2f}% "
                  f"{best['atwin']['maxdd']*100:9.3f}% {da:+8.2f} {ddd:+9.3f}")
        if base:
            b0 = max(base, key=lambda r: r["test"]["apy"])
            print(f"  ширина демоушена на TEST: средняя {b0['breadth_mean_test']:.2f} книг, "
                  f"доля дней с ≥3 одновременно: {b0['systemic_frac_test']*100:.1f}%")
        tc = train_chosen(rows)
        print(f"  ── конфигурация, выбранная ПО TRAIN (без подглядывания в TEST) ──")
        print(f"  k={tc['k']} M={tc['M']} α={tc['alpha']:.2f}:  TRAIN APY {tc['train']['apy']*100:7.2f}% "
              f"maxDD {tc['train']['maxdd']*100:6.3f}%  ‖  TEST APY {tc['test']['apy']*100:7.2f}% "
              f"maxDD {tc['test']['maxdd']*100:6.3f}%  Calmar "
              f"{_cal(tc['test']['calmar'], str(tc['test']['calmar_why']))}")
        print(f"       деградация TRAIN→TEST: {(tc['test']['apy']-tc['train']['apy'])*100:+.2f} п.п. APY")
        print(f"\n  ── #185 BCF (БЕЗ подбираемого α) ──")
        print(f"  TRAIN APY {btr['apy']*100:7.2f}%  maxDD {btr['maxdd']*100:6.3f}%"
              f"   ‖  TEST APY {bte['apy']*100:7.2f}%  maxDD {bte['maxdd']*100:6.3f}%  "
              f"Calmar {_cal(bte['calmar'], str(bte['calmar_why']))}")
        print(f"  кэш w̄ на TEST {bte['cash_mean']*100:.1f}% (max {bte['cash_max']*100:.1f}%)")
        print(f"  контроль ОТБОРА  (EW + тот же кэш):     APY {btwin['apy']*100:7.2f}%  "
              f"maxDD {btwin['maxdd']*100:6.3f}%  ·  Δ {(bte['apy']-btwin['apy'])*100:+.2f} п.п.")
        print(f"  контроль ОСИ ШИРИНЫ (тот же отбор, кэш ПОСТОЯНЕН): APY {batwin['apy']*100:7.2f}%  "
              f"maxDD {batwin['maxdd']*100:6.3f}%  ·  Δ APY {(bte['apy']-batwin['apy'])*100:+.2f} п.п.  ·  "
              f"Δ maxDD {(bte['maxdd']-batwin['maxdd'])*100:+.3f} п.п.")
        print(f"  ширина «больных» на TEST: средняя {out['bcf']['breadth_mean_test']:.2f}, "
              f"доля дней с ≥3: {out['bcf']['systemic_frac_test']*100:.1f}%")
    return out


def train_chosen(rows: Sequence[dict]) -> dict:
    """Конфигурация, выбранная по TRAIN-Calmar (причинно), и её TEST-исход.

    Таблицы выше печатают «лучшую (k,M) по TEST APY» — это ОРАКУЛ, и годится он только
    для сравнения ОДНОЙ оси при равных (k,M). Любое утверждение «столько-то процентов
    вне выборки» обязано опираться на конфигурацию, выбранную ДО того, как TEST увиден.
    Критерий выбора — TRAIN Calmar, и у него тот же третий исход (пошлина входа #129):
    строка с НЕ ИЗМЕРЕННЫМ TRAIN-Calmar кандидатом не является, потому что знаменателя
    у неё нет. Ни одной измеримой ⇒ отбор по TRAIN APY, и это ПЕЧАТАЕТСЯ.
    """
    measurable = [r for r in rows if r["train"]["calmar"] is not None]
    if measurable:
        return max(measurable, key=lambda r: float(r["train"]["calmar"]))
    return max(rows, key=lambda r: r["train"]["apy"])


def verdict_lines(report: Dict[str, object]) -> List[str]:
    """Вердикт по ОБЪЯВЛЕННОМУ порогу: выбор момента обязан дать ≥ TWIN_EDGE_PP сверх двойника."""
    lines: List[str] = []
    for seam, so in report["seams"].items():  # type: ignore[union-attr]
        for uname, uo in so["universes"].items():
            if uo.get("status") == "НЕ ИЗМЕРЕНО":
                lines.append(f"{seam} {uname}: НЕ ИЗМЕРЕНО — {uo['why']}")
                continue
            rows = uo["xsc"]
            base = max((r for r in rows if r["alpha"] == 0.0), key=lambda r: r["test"]["apy"])
            best = max(rows, key=lambda r: r["test"]["apy"])
            # ОСЬ α (заказ #183): только строки с α > 0, только против α-двойника
            alpha_rows = [r for r in rows if r["alpha"] > 0.0]
            a_wins = [r for r in alpha_rows
                      if (r["test"]["apy"] - r["atwin"]["apy"]) * 100 >= TWIN_EDGE_PP
                      and r["test"]["maxdd"] <= r["atwin"]["maxdd"] + 1e-12]
            a_best = max(alpha_rows, key=lambda r: (r["test"]["apy"] - r["atwin"]["apy"]))
            a_best_d = (a_best["test"]["apy"] - a_best["atwin"]["apy"]) * 100
            # ОСЬ ОТБОРА (#40, уже известная) — печатается отдельно, вердикта #183 не несёт
            sel_wins = [r for r in rows
                        if (r["test"]["apy"] - r["twin"]["apy"]) * 100 >= TWIN_EDGE_PP]
            tc = train_chosen(rows)
            bcf = uo["bcf"]
            bcf_sel = (bcf["test"]["apy"] - bcf["twin"]["apy"]) * 100
            bcf_tim = (bcf["test"]["apy"] - bcf["atwin"]["apy"]) * 100
            bcf_dd = (bcf["test"]["maxdd"] - bcf["atwin"]["maxdd"]) * 100
            lines.append(
                f"{seam} {uname}:\n"
                f"      ось α (#184, предмет заказа #183): конфигураций α>0, обогнавших "
                f"α-двойника на ≥{TWIN_EDGE_PP:.2f} п.п. при не худшей maxDD: "
                f"{len(a_wins)}/{len(alpha_rows)} · лучшая Δ {a_best_d:+.2f} п.п. "
                f"(k={a_best['k']} M={a_best['M']} α={a_best['alpha']:.2f})\n"
                f"      ось ШИРИНЫ (#185 BCF): Δ APY vs α-двойника {bcf_tim:+.2f} п.п. · "
                f"Δ maxDD {bcf_dd:+.3f} п.п.\n"
                f"      ось ОТБОРА (#40, НЕ предмет этих записей): XSD(α=0) TEST APY "
                f"{base['test']['apy']*100:.2f}% против EW · строк выше EW-двойника "
                f"{len(sel_wins)}/{len(rows)} · BCF Δ {bcf_sel:+.2f} п.п.\n"
                f"      выбор ПО TRAIN (не оракул): k={tc['k']} M={tc['M']} α={tc['alpha']:.2f} ⇒ "
                f"TEST APY {tc['test']['apy']*100:.2f}% / maxDD {tc['test']['maxdd']*100:.3f}% "
                f"(EW {uo['ew']['test']['apy']*100:.2f}% / {uo['ew']['test']['maxdd']*100:.3f}%)"
            )
    return lines


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#184 XSC-REAL / #185 BCF на реальной панели")
    ap.add_argument("--panel-dir", type=Path, required=True,
                    help="каталог панели (КОПИЯ data/aggressive_lab); обязателен — "
                         "умолчание на прод-каталог было бы необъявленным входом")
    ap.add_argument("--json", type=Path, default=None, help="куда сложить полный отчёт")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(list(argv) if argv is not None else None)
    if not a.panel_dir.is_dir():
        print(f"НЕ ИЗМЕРЕНО: каталог панели {a.panel_dir} не читается", file=sys.stderr)
        return 2
    rep = run(a.panel_dir, verbose=not a.quiet)
    print("\n" + "=" * 92)
    print("ВЕРДИКТ по объявленному порогу")
    print("=" * 92)
    for ln in verdict_lines(rep):
        print("  " + ln)
    if a.json:
        a.json.write_text(json.dumps(rep, indent=2, ensure_ascii=False, default=str))
        print(f"\nполный отчёт: {a.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
