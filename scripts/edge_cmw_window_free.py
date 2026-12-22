"""
scripts/edge_cmw_window_free.py — реестр #194 (CMW: Correlation-Mix, Window-free).

СЛЕДУЕТ ИЗ ЗАМЕРА #193, а не из общей идеи. #193 (CCF-REAL) закрыт ОТРИЦАТЕЛЬНО, и
причина отказа у него ИМЕННА: правило выбора (L, ρ) на TRAIN структурно НЕ СПОСОБНО
выбрать срабатывающую область. На растущем TRAIN-окне снижение экспозиции стоит
4,5…15,4 п.п. APY, поэтому «максимум TRAIN APY» уводит ρ к 0,6–0,8, где сигнал не
срабатывает НИ РАЗУ (доля активных дней TEST 0,00…0,81 %). При этом ρ = 0 на TEST
срезает просадку у ВСЕХ трёх L, на ОБОИХ швах и во ВСЕХ вселенных.

ГИПОТЕЗА. Свободный параметр и есть дефект. Убрать оба:
    ρ ≡ 0        — порог не подбирается: «нулевая корреляция» — каноническая точка,
                   а не настроенная (режем книгу, чья средняя парная корреляция с
                   остальными ПОЛОЖИТЕЛЬНА).
    L            — не ВЫБИРАЕТСЯ, а УСРЕДНЯЕТСЯ: путь весов = среднее арифметическое
                   трёх путей ρ=0 при L ∈ {10, 20, 30}. Свободных параметров НОЛЬ.

⚠️ ЧЕСТНОСТЬ О ПРОИСХОЖДЕНИИ ρ = 0 (называется ПЕРВОЙ, до чисел). Точка ρ = 0 опознана
ВЗГЛЯДОМ НА СЕТКУ #193, посчитанную по всей оси. Это ЗНАНИЕ ОБ ОСИ, и назвать такой
прогон out-of-sample было бы ложью. Именно поэтому замер здесь БЛОЧНЫЙ, а не «шовный»:
у правила без свободных параметров подгонять нечего, и единственное, что отличает
ПРАВИЛО от УДАЧНОЙ ТОЧКИ, — согласованность по НЕПЕРЕСЕКАЮЩИМСЯ блокам оси.
Утверждать «эдж найден» по этому прогону нельзя ни при каком исходе; он способен
только ОТВЕРГНУТЬ правило либо оставить его кандидатом для настоящего holdout.

ПОРОГИ И ГЕОМЕТРИЯ — ОБЪЯВЛЕНЫ ДО ПЕРВОГО ЧИСЛА
• Панель: read-only КОПИЯ `data/aggressive_lab`, ЕДИНСТВЕННОЙ дверью `plb_load`.
• Пути весов, статический двойник и равный вес берутся ЕДИНСТВЕННЫМИ дверями #193
  (`edge_ccf_real_panel.ccf_weights / static_twin / equal_path`) — своей копии механизма
  здесь НЕТ: разойдись она, #194 мерил бы не то, что закрыл #193.
• Издержки: оборот 10 бп на единицу двустороннего оборота, кэш под RWA_DAILY — дверь
  `edge_xsc_real_panel.run_weights`.
• Разогрев: первые `max(L) = 30` дней оси в блоки НЕ ВХОДЯТ (до них путь равновесный по
  построению, и судить правило на них значило бы судить равный вес).
• Блоки: подряд идущие НЕПЕРЕСЕКАЮЩИЕСЯ окна по 180 дней от конца разогрева. Хвост
  короче 180 дней НЕ судится и НАЗЫВАЕТСЯ (огрызок — не блок).
• Вселенные: U_all (все книги) и U_mature (maxDD за ВЕСЬ разогрев+блоки ≥ пошлины входа
  96 бп). Зрелость меряется ПО ОСИ ЦЕЛИКОМ, а не по блоку: блок в 180 дней слишком
  короток, чтобы судить зрелость, и порог, посчитанный в нём, зависел бы от исхода.
• Контроли (оба, на КАЖДОМ блоке): равный вес EW · СТАТИЧЕСКИЙ ДВОЙНИК — постоянные веса,
  равные реализованным средним весам CMW НА ЭТОМ ЖЕ блоке (фора двойнику названа: он
  знает средние веса блока заранее).
• ПРИЁМКА, объявленная до чисел — правило признаётся кандидатом, только если:
    (а) maxDD не хуже EW во ВСЕХ судимых блоках;
    (б) ΔAPY к EW ≥ 0 не менее чем в 3 блоках из 4;
    (в) ΔAPY к СВОЕМУ двойнику ≥ +0,50 п.п. не менее чем в 3 блоках из 4.
  Не выполнено любое ⇒ ОТРИЦАТЕЛЬНО. Выполнены все ⇒ КАНДИДАТ (не «эдж»: см. ⚠️ выше).

ЧЕСТНЫЕ ОГОВОРКИ
  (а) Все числа — [bt] [L1] на advisory-панели; НЕ реализованные результаты.
  (б) Только phase="backtest" (дверь plb_load) — граница ОХВАТА, не замер пустоты forward.
  (в) Блок в 180 дней содержит 1–2 эпизода, поэтому «4 блока» — это 4 наблюдения, а не 720.
  (г) IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True | RiskPolicy v1.0 не читалась и не менялась.
  (д) spa_core/execution не импортирован; живой трек не открывался; капитал не двигался.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from edge_ccf_real_panel import ccf_weights, equal_path, static_twin  # noqa: E402
from edge_real_panel_ensemble import plb_load, perf  # noqa: E402
from edge_xsc_real_panel import ENTRY_TOLL, run_weights  # noqa: E402

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

RHO_FIXED = 0.0              # порог НЕ подбирается (см. ⚠️ о происхождении)
L_MIX: Tuple[int, ...] = (10, 20, 30)
BLOCK_DAYS = 180
EDGE_PP = 0.50
MIN_OK_BLOCKS = 3            # из 4 — объявлено до чисел


def mix_weights(rets: Dict[str, List[float]], books: Sequence[str],
                *, rho: float = RHO_FIXED, windows: Sequence[int] = L_MIX,
                ) -> Tuple[List[Dict[str, float]], Dict[int, List[str]]]:
    """Путь весов CMW: среднее арифметическое путей ρ=rho по каждому L из `windows`.

    Выбора окна НЕТ. Исходы сигнала каждого L сохраняются отдельно — смесь не вправе
    прятать, что одно из окон молчало: «усреднили три голоса» и «усреднили один голос и
    два равновесных» дают разные веса и разный смысл (инв. #17).
    """
    if not windows:
        raise ValueError("пустой набор окон — смесь НЕ ОПРЕДЕЛЕНА")
    paths: List[List[Dict[str, float]]] = []
    states: Dict[int, List[str]] = {}
    for L in windows:
        p, s = ccf_weights(rets, books, L, rho)
        paths.append(p)
        states[L] = s
    keys = list(books) + ["_cash"]
    days = len(paths[0])
    mixed = [{k: sum(p[i].get(k, 0.0) for p in paths) / len(paths) for k in keys}
             for i in range(days)]
    return mixed, states


def blocks_of(days: int, *, warmup: int, size: int) -> Tuple[List[Tuple[int, int]], int]:
    """(список непересекающихся блоков [lo, hi), длина НЕСУДИМОГО хвоста)."""
    out: List[Tuple[int, int]] = []
    lo = warmup
    while lo + size <= days:
        out.append((lo, lo + size))
        lo += size
    return out, days - lo


def judge_block(cmw: Dict[str, object], ew: Dict[str, object], twin: Dict[str, object],
                ) -> Dict[str, object]:
    d_ew = (cmw["apy"] - ew["apy"]) * 100.0
    d_twin = (cmw["apy"] - twin["apy"]) * 100.0
    return {"d_apy_vs_ew_pp": d_ew, "d_apy_vs_twin_pp": d_twin,
            "dd_ok": cmw["maxdd"] <= ew["maxdd"] + 1e-12,
            "apy_ok": d_ew >= 0.0,
            "timing_ok": d_twin >= EDGE_PP}


def verdict_of(blocks: Sequence[Dict[str, object]]) -> str:
    if len(blocks) < MIN_OK_BLOCKS + 1:
        return "UNMEASURED"
    if not all(b["dd_ok"] for b in blocks):
        return "NEGATIVE"
    if sum(1 for b in blocks if b["apy_ok"]) < MIN_OK_BLOCKS:
        return "NEGATIVE"
    if sum(1 for b in blocks if b["timing_ok"]) < MIN_OK_BLOCKS:
        return "NEGATIVE"
    return "CANDIDATE"


def run(panel_dir: Path, *, verbose: bool = True, block_days: int = BLOCK_DAYS,
        ) -> Dict[str, object]:
    axis, rets, books_all = plb_load(panel_dir)
    days = len(axis)
    warmup = max(L_MIX)
    say = print if verbose else (lambda *a, **k: None)
    blks, tail = blocks_of(days, warmup=warmup, size=block_days)
    report: Dict[str, object] = {
        "panel_dir": str(panel_dir), "axis_from": axis[0], "axis_to": axis[-1],
        "axis_days": days, "warmup_days": warmup, "block_days": block_days,
        "blocks_judged": len(blks), "tail_unjudged_days": tail,
        "rho_fixed": RHO_FIXED, "windows": list(L_MIX), "universes": {},
    }
    say(f"ось {axis[0]} … {axis[-1]} · {days} дн. · разогрев {warmup} · "
        f"блоков по {block_days} дн.: {len(blks)} · несудимый хвост {tail} дн.")
    if len(blks) < MIN_OK_BLOCKS + 1:
        say(f"НЕ ИЗМЕРЕНО: блоков {len(blks)} < {MIN_OK_BLOCKS + 1} — приёмка «3 из 4» не определена")

    full = perf([sum(rets[b][i] for b in books_all) / len(books_all) for i in range(days)])
    universes = {
        "U_all": list(books_all),
        "U_mature": [b for b in books_all
                     if abs(perf(list(rets[b]))["maxdd"]) >= ENTRY_TOLL],
    }
    report["ew_full_axis"] = {"apy": full["apy"], "maxdd": abs(full["maxdd"])}

    for uname, uni in universes.items():
        if len(uni) < 2:
            report["universes"][uname] = {"unmeasured": True, "why": f"книг {len(uni)} < 2"}
            say(f"\n[{uname}] книг {len(uni)} — НЕ ИЗМЕРЕНО")
            continue
        path, states = mix_weights(rets, uni)
        say(f"\n═══ {uname} ({len(uni)}): {', '.join(uni)}")
        for L in L_MIX:
            act = states[L][warmup:days]
            say(f"  окно L={L:2d}: сигнал активен в {act.count('active') / len(act) * 100:5.1f}% "
                f"судимых дней")
        rows: List[Dict[str, object]] = []
        for k, (lo, hi) in enumerate(blks, start=1):
            r_cmw = run_weights(rets, uni, path, lo, hi)
            r_ew = run_weights(rets, uni, equal_path(uni, days), lo, hi)
            r_twin = run_weights(rets, uni, static_twin(path, uni, lo, hi, days), lo, hi)
            row = judge_block(r_cmw, r_ew, r_twin)
            row.update({"block": k, "from": axis[lo], "to": axis[hi - 1],
                        "cmw": r_cmw, "ew": r_ew, "twin": r_twin})
            rows.append(row)
            say(f"\n  блок {k} ({axis[lo]} … {axis[hi - 1]}, {hi - lo} дн.)")
            for nm, r in (("EW", r_ew), ("CMW", r_cmw), ("twin", r_twin)):
                cal = r["calmar"]
                say(f"    {nm:5s} APY {r['apy'] * 100:8.2f}% · maxDD {r['maxdd'] * 100:6.2f}% · "
                    f"Calmar {f'{cal:.2f}' if cal is not None else 'НЕ ИЗМЕРЕН'} · "
                    f"кэш̄ {r['cash_mean'] * 100:5.1f}% · оборот/г {r['turnover_yr']:.2f}")
            say(f"    ΔAPY к EW {row['d_apy_vs_ew_pp']:+.2f} пп · к двойнику "
                f"{row['d_apy_vs_twin_pp']:+.2f} пп · хвост не хуже EW {row['dd_ok']}")
        v = verdict_of(rows)
        report["universes"][uname] = {
            "books": list(uni), "blocks": rows, "verdict": v,
            "dd_ok_count": sum(1 for b in rows if b["dd_ok"]),
            "apy_ok_count": sum(1 for b in rows if b["apy_ok"]),
            "timing_ok_count": sum(1 for b in rows if b["timing_ok"]),
        }
        say(f"\n  ИТОГ {uname}: хвост не хуже EW в {sum(1 for b in rows if b['dd_ok'])}/{len(rows)} · "
            f"ΔAPY ≥ 0 в {sum(1 for b in rows if b['apy_ok'])}/{len(rows)} · "
            f"обгон двойника в {sum(1 for b in rows if b['timing_ok'])}/{len(rows)} ⇒ {v}")

    measured = [u for u in report["universes"].values() if not u.get("unmeasured")]
    if not measured:
        report["verdict"] = "UNMEASURED"
    elif all(u["verdict"] == "CANDIDATE" for u in measured):
        report["verdict"] = "CANDIDATE"
    elif any(u["verdict"] == "UNMEASURED" for u in measured):
        report["verdict"] = "PARTIAL_UNMEASURED"
    else:
        report["verdict"] = "NEGATIVE"
    say(f"\nВЕРДИКТ: {report['verdict']}")
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#194 CMW — корреляционная смесь окон без свободных параметров")
    ap.add_argument("--panel-dir", required=True, type=Path)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--block-days", type=int, default=BLOCK_DAYS)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(list(argv) if argv is not None else None)
    if not a.panel_dir.exists():
        print(f"НЕ ИЗМЕРЕНО: панели {a.panel_dir} нет", file=sys.stderr)
        return 2
    try:
        rep = run(a.panel_dir, verbose=not a.quiet, block_days=a.block_days)
    except (RuntimeError, ValueError) as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    if a.json:
        a.json.write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return 0 if rep["verdict"] in ("CANDIDATE", "NEGATIVE") else 2


if __name__ == "__main__":
    raise SystemExit(main())
