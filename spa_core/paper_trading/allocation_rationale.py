"""SHADOW writer for the yield-improvement trigger (ADR-060, phase 0).

Runs the trigger's economics every cycle and records what it WOULD have done in
``data/allocation_rationale.json``. It never returns a target, never mutates a
position, and never influences the trade decision — arming it is a separate,
owner-gated step. The point of the shadow phase is that the owner can read a
fortnight of real verdicts before any capital depends on them.

Also discharges the ADR-055 obligation that idle capital be explained every cycle
(Y2): the ``cash`` section is a deterministic attribution — buffer / deployable-
but-idle / aggregate caps / per-protocol caps / missing live evidence — with USD
and forgone bps per component. ``UNEXPLAINED_CASH`` is reserved for room that was
fundable under every cap with live evidence and still left idle; a component whose
inputs are missing is ``UNCHECKED`` (``attribution_incomplete``), never zero.

Fail-open by construction: any error here is logged and swallowed. A reporting
layer must never be able to break the cycle that feeds the track.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from spa_core.utils.observation import observed, observed_number

from spa_core.allocator.rebalance_economics import (
    TriggerParams,
    attribute_cash,
    below_median_cap_violations,
    evaluate,
)
# Приведение к году берётся У ГЕЙТА, а не объявляется здесь второй константой:
# `payback_days` гейта есть `365 × cost_pp / gain_pp`, и долларовый прирост по
# горизонту обязан стоять на ТОМ ЖЕ знаменателе. Своя `365.0` рядом означала бы
# два ответа на один вопрос — ровно класс ADR-1140 («одно имя `apy_today` пишут
# ТРИ двери ТРЕМЯ формулами»): разойдись они, «окупаемость 1613 дней» и «прирост
# за 90 дней» перестали бы быть про один и тот же ход, и об этом никто не сказал
# бы вслух. Имя приватное у соседа намеренно — публичной двери у константы нет,
# и завести её значило бы предложить ТРЕТЬЕ место.
from spa_core.allocator.rebalance_economics import _DAYS_YEAR as GATE_DAYS_YEAR
# ADR-1194: «взведена ли книга» спрашивается у ЕДИНСТВЕННОЙ двери взвода
# (`cio_arming.ARMED_BOOKS`, решение владельца 11.09 — ADR-324/328), той же,
# которую спрашивает цикл, когда решает, слушать ли вердикт. Вторая копия
# перечня взведённых книг здесь означала бы, что подпись записи и ПОВЕДЕНИЕ
# расходятся молча — ровно тот дефект, против которого эта правка написана.
from spa_core.paper_trading import cio_arming
from spa_core.utils.atomic import atomic_save, atomic_save_text

log = logging.getLogger("spa.paper_trading.allocation_rationale")


def _is_finite(x) -> bool:
    """True только для конечного числа. ``None``, NaN, ``inf`` и строка — False.

    Отдельный предикат, а не ``is not None``: ключ с живым провенансом и NaN
    прошёл бы в запись как NaN, а `json.dump` пишет его литералом ``NaN``,
    который не читает ни один строгий парсер. Пробы `bool` тоже нет по
    построению — ``isinstance(True, int)`` истинно, а «ставка True» это не
    ставка.
    """
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    return math.isfinite(float(x))


RATIONALE_FILENAME = "allocation_rationale.json"
SHADOW_VERSION = "shadow-v1"

# ── §50 ТЗ «Portfolio CIO» (ADR-1181): рыночное условие ДНЯ рядом с решением ──
# Критерий приказа требует доказать работу CIO на НЕСКОЛЬКИХ рыночных условиях.
# Наблюдение режима живой цикл уже делает (MP-534, `cycle_runner`): он зовёт
# `MarketRegimeDetector.detect()` на ставках дня и кладёт ответ в
# `data/market_regime.json`. Этот файл ПЕРЕЗАПИСЫВАЕТСЯ каждым прогоном,
# поэтому условие дня не хранилось нигде, а запись решения о нём не знала
# ничем: замер ADR-1147 нашёл условие у 0 из 3744 строк, а единственное
# поденное поле, НАЗВАННОЕ `regime`, несло ярлыки шкалы ПОСТУРЫ
# (GREEN/YELLOW/RED), а не словаря режима — и невидимо это из-за `STABLE`,
# который лежит в ОБОИХ словарях.
#
# Чинить это обязан ПИСАТЕЛЬ наблюдения, а не мера (инв. #16): дописать
# вердикт в прибор §50 значило бы объявить критерий выполненным, ничего не
# наблюдая. Поле АДДИТИВНО и действует ВПЕРЁД — тот же приём, что у
# `apy_as_of` (ADR-312), `admissible_trim` (ADR-850) и чисел владельца §34
# (ADR-1154): ключа в строке нет ⇒ её писал писатель ДО этого ADR, и это
# ТРЕТИЙ исход, а не «условия не было».
REGIME_OBSERVATION_FILENAME = "market_regime.json"
#: Имя ключа записи — ТО ЖЕ, которым условие зовёт `CycleResult.market_regime`
#: и которым его ищет прибор §50 (`cio_market_conditions_census.CONDITION_KEYS`).
#: Второе имя для одного наблюдения и есть класс «одно имя — два объекта»
#: наизнанку (`.claude/rules/adapters.md`, цикл #274).
MARKET_CONDITION_KEY = "market_regime"
#: Момент наблюдения и причина его отсутствия — рядом с ярлыком, а не вместо
#: него: «условие не наблюдено» без причины было бы «не измерено» без причины.
MARKET_CONDITION_AS_OF_KEY = "market_regime_as_of"
MARKET_CONDITION_UNMEASURED_KEY = "market_regime_unmeasured"


def regime_vocabulary(detector=None) -> tuple[frozenset, Optional[str]]:
    """Словарь режима — ЕДИНСТВЕННОЙ дверью, атрибутами ``REGIME_*`` детектора.

    ``detector`` — ВХОД, а не окружение (тот же приём, что ``now=``/``pid_alive=``
    в `.claude/rules/deployment.md`): умолчание ввозит настоящего производителя,
    и боевой путь не меняется ни одним зовом. Без этого входа ветку «словарь
    взять неоткуда» не прошла бы ни одна сцена — а значит, её отказ без причины
    остался бы незамеченным: мутационный прогон #1332 ровно это и показал.

    Перечислить ярлыки литералом здесь значило бы завести ВТОРОЕ место для
    словаря: разойдись оно с детектором — писатель клал бы в запись ярлык,
    которого мера не знает, и «условие названо» стало бы ложным, не сказав об
    этом ни слова. Поэтому словарь ЧИТАЕТСЯ у того, кто его объявил, и тем же
    правилом (`REGIME_`), которым его читает прибор §50.

    Возвращает ``(ярлыки, причина)``. Пустой набор ВСЕГДА идёт с причиной:
    «словарь взять неоткуда» и «словарь пуст» — разные утверждения (инв. #17).
    """
    if detector is None:
        try:
            from spa_core.analysis.market_regime import MarketRegimeDetector
        except BaseException as exc:  # noqa: BLE001 — ввоз не удался это «не измерено»
            return frozenset(), (f"словарь режима не ввозится "
                                 f"(spa_core.analysis.market_regime): "
                                 f"{type(exc).__name__}: {exc}")
        detector = MarketRegimeDetector
    labels = set()
    for name in dir(detector):
        if not name.startswith("REGIME_"):
            continue
        value = getattr(detector, name, None)
        if isinstance(value, str) and value.strip():
            labels.add(value.strip())
    if not labels:
        return frozenset(), ("детектор режима не объявляет ни одного атрибута "
                             "`REGIME_*` с ярлыком — словарь взять неоткуда")
    return frozenset(labels), None


def observed_market_condition(data_dir, cycle_date: object) -> dict:
    """Рыночное условие ДНЯ записи. Три исхода различимы (инв. #17).

    * ``{"label": "<ЯРЛЫК>", "as_of": "<detected_at>"}`` — наблюдение снято В
      ТОТ ЖЕ день, что вынесено решение, и ярлык принадлежит словарю режима;
    * ``{"label": None, "reason": "<причина>"}`` — наблюдения нет · не
      читается · снято в ДРУГОЙ день · ярлык не из словаря режима. Причина
      НАЗВАНА всегда;
    * ключа в записи нет вовсе (``data_dir`` писателю не дан) — это «не
      спрашивали», а не «условия не было».

    День сверяется с ``cycle_date`` САМОЙ записи, а не со стенными часами:
    снимок перезаписывается каждым прогоном, поэтому «свежий по календарю» и
    «про ЭТОТ день решения» — РАЗНЫЕ утверждения, и мере нужно второе. Заодно
    у функции нет ни одной двери к часам — ни своей, ни за границей
    подпроцесса (`.claude/rules/deployment.md`, § девятая дверь), поэтому
    бомбой замедленного действия она стать не может.
    """
    day = str(cycle_date or "").strip()[:10]
    if not day:
        return {"label": None,
                "reason": ("у записи нет дня (`cycle_date`) — приписывать "
                           "условие нечему")}
    labels, voc_why = regime_vocabulary()
    if voc_why is not None:
        return {"label": None, "reason": voc_why}
    path = Path(data_dir) / REGIME_OBSERVATION_FILENAME
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"label": None,
                "reason": (f"наблюдение режима не прочитано "
                           f"({REGIME_OBSERVATION_FILENAME}): "
                           f"{type(exc).__name__}: {exc}")}
    try:
        doc = json.loads(text)
    except (ValueError, TypeError) as exc:
        return {"label": None,
                "reason": f"наблюдение режима не разбирается: {exc}"}
    as_of = observed(doc, "detected_at", kind=str)
    if not isinstance(as_of, str) or not as_of.strip():
        return {"label": None,
                "reason": ("у наблюдения режима нет момента (`detected_at`) — "
                           "о каком дне оно, сказать нечем")}
    as_of = as_of.strip()
    if as_of[:10] != day:
        return {"label": None,
                "reason": (f"наблюдение режима снято {as_of[:10]}, а решение "
                           f"вынесено {day} — это условие ДРУГОГО дня")}
    label = observed(doc, "regime", kind=str)
    if not isinstance(label, str) or not label.strip():
        return {"label": None,
                "reason": "наблюдение режима не называет ярлык (`regime`)"}
    label = label.strip()
    if label not in labels:
        return {"label": None,
                "reason": (f"ярлык {label!r} не принадлежит словарю режима "
                           f"{sorted(labels)} — шкала у него другая")}
    return {"label": label, "as_of": as_of}


def compose_market_condition(data_dir, cycle_date: object) -> dict:
    """Поля записи про условие дня — либо ПУСТОЙ словарь, если двери нет.

    ``data_dir is None`` ⇒ ни одного ключа: писателю не дали дверь к данным, и
    выдать это за «условие не наблюдено» значило бы склеить «не спрашивали» с
    «спросили и не нашли» (инв. #17). Пустой словарь здесь и есть ТРЕТИЙ исход.
    """
    if data_dir is None:
        return {}
    seen = observed_market_condition(data_dir, cycle_date)
    out = {MARKET_CONDITION_KEY: seen.get("label")}
    if seen.get("label") is None:
        out[MARKET_CONDITION_UNMEASURED_KEY] = seen.get("reason")
    else:
        out[MARKET_CONDITION_AS_OF_KEY] = seen.get("as_of")
    return out

# ── Y3 (ADR-060 tooling): append-only verdict history ─────────────────────────
# ``allocation_rationale.json`` is OVERWRITTEN every cycle, so before Y3 the
# shadow's track record lived nowhere (2026-08-05: only 2 verdicts were
# recoverable, from cycle logs). The arming decision needs "what did the shadow
# say vs what actually happened", which needs every day's verdict kept.
# One JSONL line per cycle_date; a re-run of the SAME date replaces that date's
# line (idempotent), lines for other dates are preserved BYTE-FOR-BYTE —
# including unparseable ones (we never destroy history we cannot read).
HISTORY_FILENAME = "allocation_rationale_history.jsonl"
HISTORY_SCHEMA = "shadow-hist-v2"
#: Предел ДНЕЙ хранения. Единица — день намеренно: критерий взвода объявлен в днях
#: (``shadow_trigger_eval.MIN_OBSERVATION_DAYS`` = 30), и мерить запас строками
#: значило бы снова слить ось прогонов с осью дней ([ADR-395]).
HISTORY_MAX_DAYS = 1000   # ~3 years of daily cycles
#: Потолок СТРОК — страховка от неограниченного роста, а не мера запаса. До
#: [ADR-395] строка равнялась дню, поэтому 1000 строк и означали 1000 дней. Теперь
#: день несёт столько строк, сколько было прогонов (наблюдённый максимум — 36 за
#: 28.08), и прежний потолок связал бы РАНЬШЕ дневного: 1000 строк при такой
#: плотности есть 28 дн., то есть МЕНЬШЕ 30-дневного окна критерия — окно
#: голодало бы молча. Число выведено из этой плотности: 8000 строк при 36
#: прогонах в день дают 222 дн., то есть больше семи таких окон.
HISTORY_MAX_LINES = 8000

# ── Book scoping (three independent paper books, one shadow writer) ───────────
# Conservative (``cycle_runner.py``) was the only caller until Balanced
# (``hy_cycle.py``) / Aggressive (``lp_cycle.py``) were wired in. Giving every
# book its own file — rather than adding a "book" field inside one shared
# file — keeps the append-only-by-cycle-date invariant intact per book (two
# books rebalancing the same calendar date must not overwrite each other's
# line) and needs no migration: Conservative's ``book_id`` normalizes to
# ``DEFAULT_BOOK_ID`` and keeps writing the EXACT original filenames, so the
# already-running book and every existing reader/test of that file are
# untouched. Only Balanced/Aggressive get a suffixed filename.
DEFAULT_BOOK_ID = "conservative"


def _normalize_book_id(book_id: Optional[str]) -> str:
    bid = str(book_id or "").strip().lower()
    return bid or DEFAULT_BOOK_ID


def history_filename(book_id: Optional[str] = None) -> str:
    """Book-scoped filename for the append-only verdict ledger.

    ``book_id`` unset / ``None`` / ``"conservative"`` → the original
    ``HISTORY_FILENAME`` (no back-compat break). Any other book id →
    ``allocation_rationale_history_<book_id>.jsonl``. Public because
    :mod:`shadow_trigger_eval` (the reader) needs the SAME routing the writer
    uses — reimplementing the suffix rule there would be a second, driftable
    copy of this one.
    """
    bid = _normalize_book_id(book_id)
    if bid == DEFAULT_BOOK_ID:
        return HISTORY_FILENAME
    return f"allocation_rationale_history_{bid}.jsonl"


def _rationale_filename(book_id: Optional[str]) -> str:
    """Book-scoped filename for the single-cycle (overwritten) rationale doc.

    Same rule as :func:`history_filename`. Kept private: unlike the ledger,
    the per-cycle snapshot has no cross-module reader today (``cio_brief``
    reads only the ledger via ``load_history``); Conservative's existing
    readers (``capital_efficiency.py``, ``house_view_gap*.py``) all hardcode
    the unscoped ``RATIONALE_FILENAME`` and are therefore unaffected either way.
    """
    bid = _normalize_book_id(book_id)
    if bid == DEFAULT_BOOK_ID:
        return RATIONALE_FILENAME
    return f"allocation_rationale_{bid}.json"


# ── §34 ТЗ «Portfolio CIO»: два пункта владельца, которых не складывал никто ──
#
# Замер #1299 (`spa_core.analytics.daily_report_census`, живой каталог данных):
# из тринадцати пунктов CIO-секции утреннего отчёта `Target allocation` и
# `Expected incremental return` числились `components_only` — слагаемые в записи
# БЫЛИ с самого начала (доллары по протоколам, капитал, разрыв ставки, стоимость
# переключения), а числа ВЛАДЕЛЬЦА (доли в %, строка «Cash», доллары по
# горизонтам 7d/30d/90d) не складывал никто.
#
# Складывает ПИСАТЕЛЬ, и это не вкус: посчитай их отчёт — и отчёт станет ТРЕТЬИМ
# местом для чисел (`.claude/rules/site-numbers.md`), а читателей у записи уже
# три (утренний отчёт, слой дашборда `cio_brief`, прибор §34), то есть три
# независимых ответа на один вопрос владельца. Здесь они складываются ОДИН раз;
# читатели только печатают.

#: Горизонты пункта «Expected incremental return» ДОСЛОВНО из примера владельца.
OWNER_RETURN_HORIZONS: Dict[str, int] = {"7d": 7, "30d": 30, "90d": 90}

#: Строка кэша в целевой раскладке владельца. Доля кэша есть ПУНКТ раскладки, а
#: не «всё остальное»: именно её отсутствие прибор §34 назвал несложенным.
OWNER_ALLOCATION_CASH_ROW = "Cash"

#: Метод приведения к году НАЗВАН в самой записи. «Годовая» без метода — это
#: намерение, а не число (`.claude/rules/site-numbers.md`).
ANNUALISATION = f"простая, {GATE_DAYS_YEAR:.0f} дней в году — тот же знаменатель, что у payback_days"


def compose_target_allocation(target_positions: Optional[Dict[str, float]],
                              capital_usd: object) -> Optional[Dict[str, float]]:
    """Доли целевой раскладки в % плюс строка «Cash» (капитал − Σ позиций).

    ``None`` — сложить НЕ ИЗ ЧЕГО (капитала нет, он не конечен или не
    положителен; либо ни одна позиция цели не несёт числа). Это ТРЕТИЙ исход, а
    не нулевые доли: ноль прочитался бы как утверждение о раскладке, которого
    запись не делала (инв. #17).

    Кэш снизу НЕ обрезается. Σ позиций больше капитала ⇒ доля кэша
    отрицательна, и это НАБЛЮДЕНИЕ о раскладке, а не ошибка печати: обрежь её
    нулём — и перебор капитала исчез бы молча.
    """
    if not _is_finite(capital_usd) or float(capital_usd) <= 0.0:
        return None
    cap = float(capital_usd)
    rows: Dict[str, float] = {}
    placed = 0.0
    for name, usd in (target_positions or {}).items():
        if not _is_finite(usd):
            continue
        placed += float(usd)
        rows[str(name)] = round(100.0 * float(usd) / cap, 3)
    if not rows:
        return None
    rows[OWNER_ALLOCATION_CASH_ROW] = round(100.0 * (cap - placed) / cap, 3)
    return rows


def compose_expected_incremental_return(gain_pp: object, capital_usd: object,
                                        cost_usd: object) -> Dict[str, object]:
    """Долларовый прирост хода по горизонтам владельца — НЕТТО и БРУТТО.

    ``брутто(H) = capital_usd × gain_pp/100 × H / GATE_DAYS_YEAR`` — ровно то
    приведение к году, на котором стои́т окупаемость гейта, поэтому
    ``cost_usd / (брутто(365)/365)`` воспроизводит ``payback_days`` запись в
    запись, и расхождение двух чисел об одном ходе невозможно по построению.

    ``нетто(H) = брутто(H) − cost_usd``: стоимость переключения платится ОДИН
    раз. Оба числа остаются в записи, потому что `Switching cost` — ОТДЕЛЬНЫЙ
    пункт владельца: спрячь стоимость внутрь одного значения — и читатель,
    увидев её же строкой рядом, вычтет её дважды.

    Возврат — ``{"net": {...}, "gross": {...}}``; ``None`` вместо словаря
    означает «сложить не из чего» (разрыва ставки или капитала нет), а не
    «прирост нулевой». Стоимости нет ⇒ НЕТТО не считается вовсе (``None``), а
    брутто считается: это разные вопросы, и подставлять нулевую стоимость
    значило бы выдать неизвестное за бесплатное.
    """
    if not _is_finite(gain_pp) or not _is_finite(capital_usd) or float(capital_usd) <= 0.0:
        return {"net": None, "gross": None}
    per_year = float(capital_usd) * float(gain_pp) / 100.0
    gross = {h: round(per_year * days / GATE_DAYS_YEAR, 2)
             for h, days in OWNER_RETURN_HORIZONS.items()}
    if not _is_finite(cost_usd):
        return {"net": None, "gross": gross}
    net = {h: round(v - float(cost_usd), 2) for h, v in gross.items()}
    return {"net": net, "gross": gross}


def compose_owner_items(dec: dict, *, target_positions: Optional[Dict[str, float]],
                        capital_usd: object) -> Dict[str, object]:
    """Оба пункта §34 плюс ОСНОВАНИЕ, по которому их можно перемерить.

    Основание (`owner_items_basis`) — не украшение: читателю записи нужно
    уметь спросить «из чего это сложено» не читая этот модуль, а ставка без
    названного метода приведения к году есть намерение, а не число. Когда
    значение ``None``, основание несёт ПРИЧИНУ — чтобы «не сложили» не читалось
    как «нечего складывать».
    """
    alloc = compose_target_allocation(target_positions, capital_usd)
    ret = compose_expected_incremental_return(dec.get("gain_pp"), capital_usd,
                                              dec.get("cost_usd"))
    basis: Dict[str, object] = {
        "annualisation": ANNUALISATION,
        "horizons": list(OWNER_RETURN_HORIZONS),
        "capital_usd": capital_usd if _is_finite(capital_usd) else None,
        "target_allocation": (
            f"доля = 100 × позиция / capital_usd; «{OWNER_ALLOCATION_CASH_ROW}» = "
            "capital_usd − Σ позиций, снизу не обрезается"
            if alloc is not None else
            "НЕ СЛОЖЕНО: нет положительного capital_usd либо ни одна позиция цели "
            "не несёт числа"),
        "expected_incremental_return_usd": (
            "нетто(H) = capital_usd × gain_pp/100 × H/" f"{GATE_DAYS_YEAR:.0f} − cost_usd"
            if ret["net"] is not None else
            "НЕ СЛОЖЕНО: нет gain_pp, нет положительного capital_usd либо нет cost_usd"),
        "expected_incremental_return_gross_usd": ret["gross"],
    }
    return {"target_allocation": alloc,
            "expected_incremental_return_usd": ret["net"],
            "owner_items_basis": basis}


def build_history_record(
    doc: dict,
    *,
    apy_pct: Dict[str, float],
    apy_sources: Dict[str, str],
    current_positions: Dict[str, float],
    target_positions: Dict[str, float],
    capital_usd: float,
    book_id: Optional[str] = None,
    apy_as_of: Optional[Dict[str, str]] = None,
    data_dir=None,
) -> dict:
    """One compact line of shadow track-record: enough to replay the verdict later.

    Keeps BOTH books (current and proposed), the day's evidenced APYs for every
    protocol either book touches, and the verdict economics — the exact inputs
    ``shadow_trigger_eval`` needs for the counterfactual. Deterministic; never
    raises on missing keys (a hole becomes ``None``, which the evaluator treats
    as UNCHECKED, not zero).

    CIO oversight phase F (Investment Decision Object,
    docs/ideas/2026-08-29-cio-oversight-layer.md): every field below already
    existed elsewhere in ``doc``/``dec`` before this phase — it only makes them
    part of the durable record instead of the overwritten-every-cycle
    ``allocation_rationale.json``. ``decision_id`` is a deterministic label
    (``adr060-shadow-<cycle_date>``), not a new identity system.
    ``policy_version``/``mode`` are the ADR-060 §3 mandate identity phase E
    already stamped on ``doc["params"]``, carried into the append-only ledger
    so a verdict from 40 cycles ago still names which version decided it.
    ``legs``/``gates`` are the move phase E's ``evaluate()`` already computed
    and scored — the closest honest reading of "рассмотренные и отклонённые
    альтернативы" the idea note calls for, since the trigger evaluates ONE
    proposed reallocation per cycle rather than a multi-candidate slate
    (`gates` records exactly which criterion accepted or rejected it).
    """
    dec = doc.get("decision_shadow") or {}
    params = doc.get("params") or {}
    cycle_date = doc.get("cycle_date")
    evidenced = {p for p, s in (apy_sources or {}).items() if s == "live"}
    # ADR-309 (ответ владельца 2026-09-10, Вариант Б): население записи — это
    # ВСЕ живые ставки дня, а не только профинансированная книга. До этого дня
    # `universe` был `current ∪ target`, и на замере 09.09 писатель держал 18
    # ставок с живым провенансом, а записывал 6 (ADR-290/295/302).
    #
    # Расширение идёт РОВНО на `priced_live` — ключи, у которых есть и живой
    # провенанс, и число, — и это НЕ вкусовщина:
    #   · union только с `evidenced` не может увеличить `apy_unevidenced` (по
    #     построению: добавленный ключ лежит в `evidenced`), поэтому население
    #     `unevidenced_leg_causes` и атрибуции блокады не двигается вовсе;
    #   · требование числа закрывает дыру, в которую ключ с живым провенансом,
    #     но без значения, попал бы НИ в один из двух словарей — ни в
    #     `apy_evidenced_pct` (там фильтр на `is not None`), ни в
    #     `apy_unevidenced` (он в `evidenced`). Для ключей КНИГИ эта дыра как
    #     была, так и осталась — правка её не трогает, чтобы не двигать
    #     население там, где владелец ничего не заказывал.
    priced_live = {p for p in evidenced if _is_finite((apy_pct or {}).get(p))}
    universe = sorted(set(current_positions or {}) | set(target_positions or {})
                      | priced_live)
    return {
        "schema": HISTORY_SCHEMA,
        "book_id": _normalize_book_id(book_id),
        "decision_id": f"adr060-shadow-{cycle_date}" if cycle_date else None,
        "cycle_date": cycle_date,
        "generated_at": doc.get("generated_at"),
        # §28 ТЗ «Portfolio CIO» (ADR-971 ось C, G961 п. 2): СРОК ГОДНОСТИ записи решения —
        # рождение + ручка владельца `decision_ttl_s` (600 с, ответ 27.10, ADR-972). Это
        # ЗАПИСЬ, не ворота: принуждение у двери исполнения на бумаге недостижимо
        # (ADR-971 ось E). Нет рождения или ручки ⇒ None — срок НЕ вычислен, а не «вечен».
        "valid_until": _valid_until(doc.get("generated_at"), params.get("decision_ttl_s")),
        "policy_version": params.get("policy_version"),
        "mode": params.get("mode"),
        # ADR-1194: до этого поля решающий вердикт (после взвода 11.09) был в
        # журнале НЕОТЛИЧИМ от советующего (до него) — ни одна из 4036 строк не
        # несла ни `stage`, ни `armed`, ни родственного поля, и «CIO решил» от
        # «CIO посоветовал» отличалось только датой и знанием читателя. Поле
        # берёт ответ у ЕДИНСТВЕННОЙ двери взвода, той же, что у цикла.
        # Наполняется ВПЕРЁД: задним числом строки не дописываются, поэтому
        # отсутствие ключа у старых строк есть «не измерено», а не «не взведена».
        "cio_armed": cio_arming.is_armed(_normalize_book_id(book_id)),
        "verdict": dec.get("decision"),
        "reasons": list(dec.get("reasons") or []),
        "legs": list(dec.get("legs") or []),
        "gates": dict(dec.get("gates") or {}),
        "capital_usd": capital_usd,
        "current_positions": {p: round(float(v), 2)
                              for p, v in (current_positions or {}).items()},
        "target_positions": {p: round(float(v), 2)
                             for p, v in (target_positions or {}).items()},
        # Evidenced-only by design: the counterfactual must never be priced on a
        # literal (the same rule the trigger itself lives under, ADR-061/063).
        "apy_evidenced_pct": {p: float(apy_pct[p]) for p in universe
                              if p in evidenced and (apy_pct or {}).get(p) is not None},
        "apy_unevidenced": sorted(p for p in universe if p not in evidenced),
        # ADR-312 (заказ CIO #549), АДДИТИВНО: КАКОЙ МОМЕНТ наблюдения несёт
        # каждая ставка. Запись фотографирует ОДИН снимок дня, а снимок
        # оркестратора перезаписывается каждым прогоном — поэтому до этого поля
        # спросить «видела ли запись то же, что видел оркестратор» было НЕ У
        # ЧЕГО: единственный носитель момента наблюдения стирался следующим
        # прогоном. Замер 10.09: 14 из 15 пар «день × адаптер» с двумя и более
        # снимками ставку внутри дня ДВИГАЛИ, на 6 парах размах превышал маржу,
        # на которой стои́т цель. Значение уже лежало в `feed_coverage["as_of"]`
        # — поле лишь делает его durable. Действует ВПЕРЁД: 36 написанных строк
        # момента не несут, и потребитель это переживает (ключа нет ⇒ None).
        "apy_as_of": {p: str(apy_as_of[p]) for p in universe
                      if isinstance(apy_as_of, dict) and p in (apy_as_of or {})
                      and apy_as_of[p] is not None},
        "book_apy_pp": dec.get("apy_now_pp"),
        "target_apy_pp": dec.get("apy_opt_pp"),
        "gain_pp": dec.get("gain_pp"),
        "required_gain_pp": dec.get("required_gain_pp"),
        "cost_usd": dec.get("cost_usd"),
        "payback_days": dec.get("payback_days"),
        "turnover_usd": dec.get("turnover_usd"),
        "turnover_frac": dec.get("turnover_frac"),
        "warnings_count": len(dec.get("warnings") or []),
        # ADR-850, АДДИТИВНО и ВПЕРЁД (тот же приём, что у `apy_as_of`/ADR-312):
        # был ли СУДИМЫЙ ход урезан до допустимого размера. Ключа нет ⇒ шаг не
        # звали (все строки до этого ADR), и это ТРЕТИЙ исход, а не «не урезан»:
        # перепись `shadow_trigger_eval.live_trim_census` считает такие строки
        # отдельным числом и ноль за ответ не выдаёт.
        "admissible_trim": doc.get("admissible_trim"),
        # §34 ТЗ «Portfolio CIO» (ADR-1154), АДДИТИВНО и ВПЕРЁД — тот же приём, что
        # у `apy_as_of`/ADR-312 и `admissible_trim`/ADR-850: ключа нет ⇒ строку писал
        # писатель ДО этого ADR, и это ТРЕТИЙ исход, а не «числа владельца никто не
        # складывает». Прибор §34 различает три состояния: поле несёт значение ·
        # поля нет, а слагаемые есть · нет ни того, ни другого.
        **compose_owner_items(dec, target_positions=target_positions,
                              capital_usd=capital_usd),
        # §50 ТЗ «Portfolio CIO» (ADR-1181), АДДИТИВНО и ВПЕРЁД — тот же приём, что у
        # `apy_as_of`/ADR-312, `admissible_trim`/ADR-850 и чисел владельца §34/ADR-1154:
        # `data_dir` не дан ⇒ НИ ОДНОГО ключа, и это «не спрашивали», а не «условия
        # не было». Ярлык — ТОЛЬКО из словаря режима и ТОЛЬКО за ЭТОТ день; иначе
        # `None` с НАЗВАННОЙ причиной рядом (инв. #17).
        **compose_market_condition(data_dir, cycle_date),
    }


def _valid_until(generated_at: object, ttl_s: object) -> Optional[str]:
    """``generated_at + decision_ttl_s`` в ISO-8601, либо ``None`` (срок не вычислен).

    Третий исход различим (инв. #17): ``None`` означает «нет рождения или нет ручки», а
    не «бессрочно» — читатель §28 (`decision_expiry_census._role_of`) знает поле по
    имени (`until`) и отличает запись без срока от записи со сроком.
    """
    ts = _parse_ts(generated_at)
    try:
        ttl = float(ttl_s)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if ts is None or not math.isfinite(ttl) or ttl < 0:
        return None
    return (ts + timedelta(seconds=ttl)).isoformat()


def run_identity(record: dict) -> Optional[str]:
    """Идентичность ПРОГОНА внутри дня — ``generated_at``, и третьего кандидата нет.

    Публичная потому, что ей обязаны пользоваться ОБА: писатель (что заменять)
    и читатель (что считать одним прогоном). Правило замены строки уже жило
    ВТОРОЙ копией у читателя (``shadow_trigger_eval.load_history``), и починка
    одного писателя до критерия взвода не доходила — [ADR-395].

    Почему именно ``generated_at``, а не ``decision_id``: замер
    ``run_identity_key_price`` (заказ #602/G16) вызвал настоящий
    :func:`build_history_record` дважды с одной ``cycle_date`` и РАЗНЫМИ
    остальными входами. ``decision_id`` остался равным — писатель чеканит его
    как ``f"adr060-shadow-{cycle_date}"``, то есть это ПЕРЕИМЕНОВАНИЕ даты и
    сталкивается ровно там же. ``generated_at`` разошёлся, и на накопленных
    41 строках несёт ключ 41 раз из 41 при 0 столкновений: миграция задним
    числом не требуется ни для одной строки.

    Возврат ``None`` — не ошибка и не пустая строка, а ТРЕТИЙ ИСХОД: прогон
    не опознаваем (инв. #17 CLAUDE.md). Что с ним делает писатель — сказано в
    :func:`append_rationale_history`.
    """
    if not isinstance(record, dict):
        return None
    value = record.get("generated_at")
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def append_rationale_history(record: dict, data_dir: Path,
                              book_id: Optional[str] = None) -> int:
    """Append *record* to the JSONL accumulator; idempotent by ``(cycle_date, generated_at)``.

    - Тот ЖЕ прогон (равны И дата, И :func:`run_identity`) ЗАМЕНЯЕТСЯ — повторная
      запись одного прогона не двоит его и не удваивает в судье.
    - ДРУГОЙ прогон того же дня ОСТАЁТСЯ. До [ADR-395] ключом была одна
      ``cycle_date``, и последний прогон дня стирал все предыдущие: замер ADR-314
      — 206 прогонов вне журнала на 17 днях, худший день 36 прогонов и одна
      строка; замер ADR-383 — единственный ACT за сорок дней стёрт повторным
      прогоном того же дня. Носитель теневой цели прогона был ОДИН, и замена его
      уничтожала, поэтому вердикты стёртых прогонов не восстановимы: правило
      действует ВПЕРЁД. Разрешение владельца — [ADR-392] решение 3, вариант A.
    - Прогон БЕЗ опознания (``run_identity`` вернула ``None``) не удаляет НИ ОДНОЙ
      соседней строки: строка дописывается, день остаётся при своих. Выбор
      несимметричен намеренно — стирание необратимо, а двойная строка видна и
      измерима. Обратная ветка («нет ключа ⇒ заменяем по дате») вернула бы ровно
      тот дефект, против которого правило написано, и вернула бы его МОЛЧА.
    - Other lines are kept verbatim, unparseable lines included: the accumulator
      may drop nothing it did not write this call.
    - Атомарно через tmp+``os.replace`` (инвариант 5); обрезка ЦЕЛЫМИ ДНЯМИ
      (:func:`_trim_whole_days`) — см. HISTORY_MAX_DAYS / HISTORY_MAX_LINES.
    - ``book_id`` routes to that book's OWN file (:func:`history_filename`) —
      Conservative's file is untouched by a Balanced/Aggressive append and
      vice versa.

    Returns the number of lines now in the file.
    """
    path = Path(data_dir) / history_filename(book_id)
    date = record.get("cycle_date")
    run_key = run_identity(record)
    kept: List[str] = []
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw)
            except ValueError:
                kept.append(raw)  # unreadable != deletable
                continue
            if isinstance(obj, dict) and date is not None \
                    and obj.get("cycle_date") == date \
                    and run_key is not None \
                    and run_identity(obj) == run_key:
                continue  # ТОТ ЖЕ прогон — заменяется этой записью
            kept.append(raw)   # другой прогон того же дня ОСТАЁТСЯ (ADR-395)
    kept.append(json.dumps(record, sort_keys=True, default=str))
    kept = _trim_whole_days(kept)
    atomic_save_text("\n".join(kept) + "\n", str(path))
    return len(kept)


def _trim_whole_days(lines: List[str]) -> List[str]:
    """Обрезать журнал ЦЕЛЫМИ ДНЯМИ — сперва по дням, потом по строкам.

    Обрезка половиной дня запрещена, и это не аккуратность, а требование к
    знаменателю: население ``hit_rate`` есть прогоны дня, и день, от которого
    уцелела часть прогонов, дал бы критерию число, зависящее от того, ГДЕ
    пришёлся потолок. Такой день неотличим от дня, в котором прогонов и было
    меньше, — то есть потолок начал бы подделывать наблюдение.

    Нераспознанные строки (не JSON, без ``cycle_date``) ко дню не относятся и
    остаются: писатель не вправе удалять то, чего не писал.
    """
    dates: List[str] = []
    seen: set = set()
    for raw in lines:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(obj, dict) or not obj.get("cycle_date"):
            continue
        d = str(obj["cycle_date"])
        if d not in seen:
            seen.add(d)
            dates.append(d)
    keep_dates = set(sorted(dates)[-HISTORY_MAX_DAYS:])

    def _fits(keep: set) -> List[str]:
        out = []
        for raw in lines:
            try:
                obj = json.loads(raw)
            except ValueError:
                out.append(raw)
                continue
            if not isinstance(obj, dict) or not obj.get("cycle_date"):
                out.append(raw)
                continue
            if str(obj["cycle_date"]) in keep:
                out.append(raw)
        return out

    trimmed = _fits(keep_dates)
    # Потолок строк — страховка. Сбрасываем СТАРЕЙШИЕ дни целиком, пока не
    # уложимся; последний день не сбрасываем никогда (иначе запись, только что
    # сделанная, исчезла бы, и вызов вернул бы 0 при успешной записи).
    ordered = sorted(keep_dates)
    while len(trimmed) > HISTORY_MAX_LINES and len(ordered) > 1:
        ordered.pop(0)
        keep_dates = set(ordered)
        trimmed = _fits(keep_dates)
    return trimmed


def _resolve_tier_caps(protocols) -> Dict[str, float]:
    """Per-protocol concentration cap from RiskConfig via the canonical tier map.

    Without these the below-median rule is INERT — it can only flag "funded above
    half its cap" if it knows the cap. Values are read from RiskConfig (T1 40 % /
    T2+T3 20 %), never hardcoded here, so this can never drift from policy.
    """
    caps: Dict[str, float] = {}
    try:
        from spa_core.risk.policy import RiskConfig
        cfg = RiskConfig()
    except Exception as exc:  # noqa: BLE001
        log.warning("ADR-060 shadow: RiskConfig unavailable (%s) — below-median rule inert", exc)
        return caps
    try:
        from spa_core.adapters.tier_map import tier_of
    except Exception as exc:  # noqa: BLE001
        log.warning("ADR-060 shadow: tier_map unavailable (%s)", exc)
        return caps
    for proto in protocols or []:
        try:
            tier = str(tier_of(proto) or "T2").upper()
        except Exception:  # noqa: BLE001 — one bad lookup never breaks the report
            tier = "T2"
        caps[proto] = float(
            cfg.max_concentration_t1 if tier == "T1" else cfg.max_concentration_t2
        )
    return caps


def _resolve_attribution_policy(protocols) -> dict:
    """Everything the cash attribution needs from RiskConfig + the canonical tier map.

    Read-only: values are RiskPolicy v1.0's own numbers, never redefined here.
    Fail-CLOSED: an unresolvable source yields ``None`` fields, which
    :func:`attribute_cash` reports as UNCHECKED — never a silent zero.
    """
    out: dict = {"tier_caps": None, "tiers": None, "t2_total_cap": None,
                 "t3_total_cap": None, "min_apy_pct": None, "min_tvl_usd": None}
    try:
        from spa_core.risk.policy import RiskConfig
        cfg = RiskConfig()
    except Exception as exc:  # noqa: BLE001
        log.warning("Y2 attribution: RiskConfig unavailable (%s) — caps UNCHECKED", exc)
        return out
    try:
        from spa_core.adapters.tier_map import tier_of
    except Exception as exc:  # noqa: BLE001
        log.warning("Y2 attribution: tier_map unavailable (%s) — tiers UNCHECKED", exc)
        return out
    tiers: Dict[str, Optional[str]] = {}
    caps: Dict[str, float] = {}
    for proto in protocols or []:
        try:
            tier = tier_of(proto)
        except Exception:  # noqa: BLE001 — one bad lookup never breaks the report
            tier = None
        tiers[proto] = str(tier).upper() if tier else None
        if tiers[proto]:
            caps[proto] = float(
                cfg.max_concentration_t1 if tiers[proto] == "T1"
                else cfg.max_concentration_t2
            )
    out.update({
        "tier_caps": caps,
        "tiers": tiers,
        "t2_total_cap": float(cfg.max_total_t2_allocation),
        "t3_total_cap": float(getattr(cfg, "max_total_t3_allocation", 0.15)),
        "min_apy_pct": float(cfg.min_apy_for_new_position),
        # MP-011 TVL floor — RiskPolicy's own number, the same one the allocator
        # filters on. Absent attribute ⇒ stays None ⇒ attribution says UNCHECKED
        # rather than inventing a literal (a third copy of the rule).
        "min_tvl_usd": (float(cfg.min_tvl_usd)
                        if getattr(cfg, "min_tvl_usd", None) is not None else None),
    })
    return out


def _parse_ts(value: object) -> Optional[datetime]:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError, AttributeError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _history_from_trades(trades: List[dict], now: datetime) -> dict:
    """Derive the anti-churn history the trigger needs from ``trades.json``.

    Returns ``days_since_last_act`` / ``last_move_legs`` / ``turnover_last_week_usd`` /
    ``turnover_today_usd``.
    Unknown values stay ``None`` — the trigger then treats that gate as unconstrained,
    which is the honest reading in SHADOW (we are measuring, not restraining).

    **Дневной оборот — исключение из этой строки, и оно намеренно** (ADR-357):
    у него ``None`` означает «не измерено», и триггер при этом ОТКАЗЫВАЕТ, а не
    считает бюджет свободным. Журнала нет ⇒ сказать, сколько ушло сегодня, нечем,
    и ноль был бы выдумкой в пользу сделки.
    """
    out: dict = {"days_since_last_act": None, "days_since_last_move": None,
                 "last_move_legs": None, "turnover_last_week_usd": 0.0,
                 "turnover_today_usd": None}
    rebalances = [t for t in (trades or []) if isinstance(t, dict)
                  and t.get("type") == "rebalance"]
    if not rebalances:
        # Журнал прочитан и пуст — сегодня движений НЕ БЫЛО. Это измеренный ноль,
        # а не отсутствие наблюдения: отличать их и есть инвариант #17.
        out["turnover_today_usd"] = 0.0
        return out

    week_ago = now - timedelta(days=7)
    day_ago = now - timedelta(days=1)
    turnover = 0.0
    turnover_today = 0.0
    for t in rebalances:
        ts = _parse_ts(t.get("ts"))
        if ts is None:
            continue
        if ts >= week_ago:
            turnover += float(t.get("delta_abs") or 0.0)
        if ts >= day_ago:
            turnover_today += float(t.get("delta_abs") or 0.0)
    out["turnover_last_week_usd"] = round(turnover, 2)
    out["turnover_today_usd"] = round(turnover_today, 2)

    last = rebalances[-1]
    ts = _parse_ts(last.get("ts"))
    if ts is not None:
        age_days = (now - ts).total_seconds() / 86400.0
        out["days_since_last_act"] = round(age_days, 4)
        out["days_since_last_move"] = round(age_days, 4)
    frm = last.get("from_allocation") or {}
    to = last.get("to_allocation") or {}
    if isinstance(frm, dict) and isinstance(to, dict):
        out["last_move_legs"] = {
            p: round(float(to.get(p, 0.0) or 0.0) - float(frm.get(p, 0.0) or 0.0), 2)
            for p in set(frm) | set(to)
        }
    return out


def _position_ages(trades: List[dict], positions: Dict[str, float],
                   now: datetime) -> Dict[str, float]:
    """Days since each held protocol was last INCREASED (its entry, for min-hold)."""
    ages: Dict[str, float] = {}
    for t in reversed([t for t in (trades or []) if isinstance(t, dict)
                       and t.get("type") == "rebalance"]):
        ts = _parse_ts(t.get("ts"))
        if ts is None:
            continue
        frm, to = t.get("from_allocation") or {}, t.get("to_allocation") or {}
        if not isinstance(frm, dict) or not isinstance(to, dict):
            continue
        for proto in positions:
            if proto in ages:
                continue
            if float(to.get(proto, 0.0) or 0.0) > float(frm.get(proto, 0.0) or 0.0):
                ages[proto] = round((now - ts).total_seconds() / 86400.0, 4)
    return ages


def write_shadow_rationale(
    *,
    data_dir: Path,
    current_positions: Dict[str, float],
    target_positions: Dict[str, float],
    apy_pct: Dict[str, float],
    apy_sources: Dict[str, str],
    tvl_sources: Optional[Dict[str, str]] = None,
    tvl_usd: Optional[Dict[str, float]] = None,
    capital_usd: float,
    cycle_date: str,
    run_ts: str,
    tier_caps: Optional[Dict[str, float]] = None,
    cash_binders: Optional[List[dict]] = None,
    min_cash_frac: float = 0.05,
    trades: Optional[List[dict]] = None,
    now: Optional[datetime] = None,
    write: bool = True,
    params: Optional[TriggerParams] = None,
    blocked_protocols: Optional[Dict[str, str]] = None,
    policy_refusals: Optional[List[dict]] = None,
    book_id: Optional[str] = None,
    apy_as_of: Optional[Dict[str, str]] = None,
    admissible_trim: Optional[dict] = None,
) -> dict:
    """Compute the shadow verdict and (optionally) persist it. Never raises.

    ``book_id`` — which of the three independent paper books this call is
    for (``"conservative"`` / ``"balanced"`` / ``"aggressive"``). Unset stays
    ``"conservative"`` for back-compat with the original single-book caller
    (``cycle_runner.py``). Routes BOTH the per-cycle overwrite doc and the
    append-only ledger to that book's own file (:func:`_rationale_filename`,
    :func:`history_filename`) so the three books' records never collide.
    """
    _bid = _normalize_book_id(book_id)
    try:
        now = now or datetime.now(timezone.utc)
        p = params or TriggerParams.for_mode()

        # Evidence comes from the allocator's own provenance, which ADR-061/063 made
        # truthful: "live" now means observed, not "a literal we dressed up".
        evidenced = {proto for proto, src in (apy_sources or {}).items() if src == "live"}

        chains: Dict[str, str] = {}
        try:
            reg = json.loads(
                (Path(data_dir) / "adapter_registry.json").read_text(encoding="utf-8"))
            for name, entry in (reg.get("adapters", {}) or {}).items():
                if isinstance(entry, dict) and entry.get("chain"):
                    chains[str(name)] = str(entry["chain"]).strip().lower()
        except Exception as exc:  # noqa: BLE001 — cost model degrades, never breaks
            log.warning("ADR-060 shadow: chain map unavailable (%s)", exc)

        # TVL provenance: a target pool that cleared the floor on a literal makes the
        # recommendation unsound.
        #
        # Source of truth is the ALLOCATOR's own ``tvl_sources`` (ADR-053 allocator
        # side): "live" only when the orchestrator record declares the TVL
        # feed-observed; registry $50M / fallback_tvl_usd literals are "static".
        # Deriving it here from the raw snapshot instead would create a second,
        # competing definition of the same thing — the drift this project keeps
        # paying for. The snapshot is used only as a fallback when the allocator
        # did not supply the map.
        # ``tvl_known`` distinguishes "we looked and it is static" from "we could
        # not look at all" — the attribution treats the latter as UNCHECKED
        # (fail-closed), never as an empty set that would silently explain cash.
        tvl_evidenced = set()
        tvl_known = False
        if tvl_sources:
            tvl_evidenced = {p_ for p_, src in tvl_sources.items() if src == "live"}
            tvl_known = True
        else:
            try:
                orch = json.loads((Path(data_dir) / "adapter_orchestrator_status.json")
                                  .read_text(encoding="utf-8"))
                for a in orch.get("adapters", []) or []:
                    # ТО ЖЕ определение, что у аллокатора (ADR-053): наблюдением
                    # считается ОБЪЯВЛЕННЫЙ живой провенанс, а не наличие числа.
                    # Раньше здесь засчитывался любой непустой `tvl_usd` — а 11
                    # адаптеров отдают захардкоженный литерал `TVL_USD`. Ветка
                    # включается только при пустой карте провенанса, поэтому дефект
                    # СПАЛ: он проснулся бы в тот день, когда данных меньше всего,
                    # то есть когда осторожность нужнее всего.
                    # Правило: «live» никогда не ставится на константу.
                    if (isinstance(a, dict) and a.get("protocol")
                            and a.get("tvl_usd") is not None
                            and a.get("tvl_source") == "live"):
                        tvl_evidenced.add(str(a["protocol"]))
                tvl_known = True
            except Exception as exc:  # noqa: BLE001
                log.warning("ADR-060 shadow: TVL provenance unavailable (%s)", exc)

        # TVL MAGNITUDE (карточка 07.08). Провенанс говорит «наблюдали», порог
        # спрашивает «сколько» — это два разных вопроса, и до 08.08 атрибуция
        # задавала только первый. Источник тот же, что у аллокатора: его
        # собственная карта фидов. Снимок читается лишь как запасной вариант и
        # только когда аллокатор карту не дал — иначе это было бы второе
        # определение (ровно тот дрейф, от которого предостерегает комментарий выше).
        tvl_magnitudes: Optional[Dict[str, float]] = None
        if tvl_usd is not None:   # пустая-но-данная карта — ответ, а не молчание
            tvl_magnitudes = {str(k): v for k, v in tvl_usd.items()}
        else:
            try:
                orch = json.loads((Path(data_dir) / "adapter_orchestrator_status.json")
                                  .read_text(encoding="utf-8"))
                tvl_magnitudes = {str(a["protocol"]): a.get("tvl_usd")
                                  for a in (orch.get("adapters") or [])
                                  if isinstance(a, dict) and a.get("protocol")}
            except Exception as exc:  # noqa: BLE001 — None ⇒ UNCHECKED, not a guess
                log.warning("ADR-055 attribution: TVL magnitudes unavailable (%s)", exc)

        hist = _history_from_trades(trades or [], now)
        ages = _position_ages(trades or [], current_positions or {}, now)

        decision = evaluate(
            current_positions=current_positions or {},
            target_positions=target_positions or {},
            apy_pct=apy_pct or {},
            evidenced=evidenced,
            chains=chains,
            capital_usd=capital_usd,
            params=p,
            days_since_last_act=hist["days_since_last_act"],
            position_age_days=ages,
            turnover_last_week_usd=hist["turnover_last_week_usd"],
            turnover_today_usd=hist["turnover_today_usd"],
            last_move_legs=hist["last_move_legs"],
            days_since_last_move=hist["days_since_last_move"],
            tvl_evidenced=tvl_evidenced or None,
        )
        # ADR-336 (решение владельца ADR-334): разовое разрешение на пробный ход. HOLD,
        # упёршийся ТОЛЬКО в ограничители частоты при прошедшей экономике, становится ACT
        # с меткой — и именно так попадает в историю, которую оценивает
        # `net_bps_if_followed`. Прочие вердикты не трогаются; причина — в документе.
        from spa_core.paper_trading.cio_trial import apply_trial_grant
        try:
            from spa_core.governance.churn_damper import decide as _damper_decide
            _damper_reason = _damper_decide(current_positions or {}, target_positions or {},
                                            trades or [], capital_usd, now=now).reason
        except Exception:  # noqa: BLE001 — не классифицирован ⇒ разрешение решает само
            _damper_reason = None
        decision, _trial_note = apply_trial_grant(decision, p, book_id=_bid, data_dir=data_dir,
                                                  damper_reason=_damper_reason)

        # ── Y2 (ADR-055): deterministic attribution of every idle dollar ──
        # The universe the attribution reasons over = everything the allocator
        # saw (its APY provenance map) + the held book + what it refused to fund.
        _universe = sorted(set(apy_sources or {})
                           | set(current_positions or {})
                           | set(blocked_protocols or {}))
        _pol = _resolve_attribution_policy(_universe)
        cash = attribute_cash(
            positions=current_positions or {},
            capital_usd=capital_usd,
            min_cash_frac=min_cash_frac,
            apy_pct=apy_pct or {},
            apy_sources=dict(apy_sources) if apy_sources is not None else None,
            tvl_live=(tvl_evidenced if tvl_known else None),
            tier_caps=_pol["tier_caps"],
            tiers=_pol["tiers"],
            t2_total_cap=_pol["t2_total_cap"],
            t3_total_cap=_pol["t3_total_cap"],
            min_apy_pct=_pol["min_apy_pct"],
            # MP-011: размер TVL и порог RiskPolicy — та же проверка, что у
            # аллокатора (spa_core/risk/tvl_floor.py). Без них пул ниже порога
            # числился «пригодным сегодня» и его комнату вменяли аллокатору.
            tvl_usd=tvl_magnitudes,
            min_tvl_usd=_pol["min_tvl_usd"],
            blocked=blocked_protocols,
            external_binders=cash_binders,
            # ADR-053/ADR-055: what the RiskPolicy gate removed from the target
            # AFTER the allocator built it. Provenance for the idle cash — the
            # reason existed in the audit trail all along, it just never reached
            # the artifact that claimed the cash had none.
            policy_refusals=policy_refusals,
        )
        # Caps resolved here when the caller did not supply them — otherwise the
        # below-median rule silently reports nothing and looks compliant.
        _caps = tier_caps or _resolve_tier_caps(list((current_positions or {}).keys()))
        # ADR-272: медиана берётся по ELIGIBLE-НАБОРУ (что МОЖНО держать вместо позиции),
        # как и говорит правило владельца, а не по книге. Eligible здесь = ставка наблюдается
        # (`evidenced`), протокол не заблокирован и его живой TVL не ниже пола RiskPolicy —
        # ровно те же три условия, которыми аллокатор решает, можно ли пул финансировать.
        # Набора нет ⇒ параметр не передаётся, и функция честно помечает строки basis=funded_book.
        _blocked = set(blocked_protocols or {})
        # Пол TVL берётся из политики. Ноль вместо ненайденного пола допустил бы
        # В НАБОР ЛЮБОЙ пул (инвариант #17): отсутствие — это бесконечный пол,
        # то есть отказ, а не разрешение (fail-CLOSED).
        _floor_raw = observed_number(_pol, "min_tvl_usd")
        _floor = float("inf") if _floor_raw is None else float(_floor_raw)
        _eligible_apy = {
            _p: float(_v) for _p, _v in (apy_pct or {}).items()
            if _p in evidenced and _p not in _blocked
            and isinstance(_v, (int, float)) and not isinstance(_v, bool)
            and float((tvl_magnitudes or {}).get(_p) or 0.0) >= _floor
        } if tvl_known else {}
        below_median = below_median_cap_violations(
            positions=current_positions or {}, apy_pct=apy_pct or {},
            tier_caps=_caps, capital_usd=capital_usd,
            evidenced=evidenced, factor=p.below_median_cap_factor,
            universe_apy_pct=_eligible_apy or None)

        # ADR-055 запрещает МАКСИТЬ концентрацию на протоколе с доходностью ниже
        # медианы. Это утверждение о ходе, который делается, а не о книге, из
        # которой уходят. Спрошенное только про `current_positions`, правило
        # структурно не видит собственного предмета: 2026-08-30 в книге не было
        # aave_v3 вовсе, проверка честно вернула [], и тот же цикл открыл в нём
        # $22 105 (22.1 % капитала) под 3.26 % при медиане 4.93 %. Аудитор
        # сообщил ECON-10 наутро, когда позиция уже стояла.
        # Потолки — по ОБЪЕДИНЕНИЮ: у протокола, которого в книге ещё нет,
        # потолка бы не нашлось, и правило сработало бы с нулевой границей,
        # то есть по неверной причине.
        # Здесь тоже advisory: ход не останавливается, цель лишь СПРОШЕНА.
        _caps_target = tier_caps or _resolve_tier_caps(
            sorted(set(current_positions or {}) | set(target_positions or {})))
        below_median_target = below_median_cap_violations(
            positions=target_positions or {}, apy_pct=apy_pct or {},
            tier_caps=_caps_target, capital_usd=capital_usd,
            evidenced=evidenced, factor=p.below_median_cap_factor,
            universe_apy_pct=_eligible_apy or None)
        _introduced = sorted(
            {r.get("protocol") for r in below_median_target}
            - {r.get("protocol") for r in below_median})
        if _introduced:
            log.warning(
                "ADR-055: ход СОЗДАЁТ концентрацию ниже медианы — %s "
                "(правило advisory, ход не остановлен)", ", ".join(_introduced))

        # ADR-1194. Взвод (ADR-324/328, решение владельца 11.09) сделал вердикт
        # НИЖЕ решающим: в книге, где CIO взведён, «двигать ли» решает он, а не
        # демпфер частоты. Подпись же осталась от состояния ДО взвода — ADR-324
        # цитирует её дословно («Документ советника подписан сам: „Verdict is
        # ADVISORY: no position was changed by it“») как то, что взвод отменил.
        # С 11.09 эта строка ЛОЖНА, и ложна в ОПАСНУЮ сторону: читатель трейла
        # (и портал владельца, где ярлык тени подписан «капитал не двигает»)
        # заключал, что ни одна позиция этим вердиктом не менялась. Инвариант
        # #17 требует обратного: «решает» и «советует» обязаны быть РАЗЛИЧИМЫ
        # ОТДЕЛЬНЫМ значением, а не читаться из прозы примечания.
        #
        # Меняется РОВНО подпись. Не меняется ничего из поведения: ни вердикт,
        # ни пороги, ни RiskPolicy, ни взвод, ни то, кого слушает цикл.
        #
        # `mode` — режим КНИГИ (paper / live), а не ступень взвода советника:
        # так его определяет ADR-986, и так его уже пишет строка журнала
        # (`params.mode`). Литерал `"SHADOW"` здесь был ТРЕТЬИМ словарём на одно
        # поле — ни режим книги, ни ступень лестницы, — и ОДНО значение
        # оказывалось набрано дважды и расходилось молча: ярлык говорил
        # `SHADOW`, его же журнал — `paper`. Берётся оно теперь оттуда же,
        # откуда берёт журнал.
        #
        # Ступень лестницы §40 здесь НЕ назначается и назначена быть не может:
        # поведение взведённой книги даёт вилку 3/4, различает их только
        # доказательство ADR-067, и объявляет ступень ВЛАДЕЛЕЦ (предмет №1
        # ADR-285). Поэтому примечание говорит, что ступень НЕ объявлена, —
        # вместо того чтобы выдумать номер.
        _armed = cio_arming.is_armed(_bid)
        doc = {
            "generated_at": run_ts,
            "cycle_date": cycle_date,
            "book_id": _bid,
            "mode": p.mode,
            # Взвод — ФАКТ реестра, а не наблюдение, которое может не состояться:
            # дверь отвечает всегда. Отсутствие ключа у СТАРЫХ записей означает
            # «не измерено» (их писал код до ADR-1194), а не «не взведена».
            "cio_armed": _armed,
            "version": SHADOW_VERSION,
            "note": (
                (
                    f"ADR-324/328: книга ВЗВЕДЕНА — вердикт РЕШАЕТ перекладку этой "
                    f"бумажной книги (режим книги {p.mode!r}). Ступень лестницы §40 "
                    f"владельцем НЕ объявлена: поведение даёт вилку 3/4, и различает "
                    f"их только доказательство ADR-067."
                )
                if _armed else
                (
                    "ADR-060 phase 0. Verdict is ADVISORY: no position was changed by it. "
                    "Arming is a separate owner-gated step."
                )
            ),
            "capital_usd": capital_usd,
            "decision_shadow": decision.to_dict(),
            "cio_trial": _trial_note,
            # ADR-850: цель, которую судит вердикт выше, могла быть УРЕЗАНА до
            # допустимого размера хода на Step 2e''. Без этой записи документ
            # честно описывал бы урезанное предложение и МОЛЧАЛ о том, что оно
            # урезано, — провенанс хода исчез бы ровно там, где он и нужен.
            # Отсутствие ключа ⇒ шаг не звали (старые записи), а не «не урезано».
            "admissible_trim": admissible_trim,
            "cash": cash,
            "below_median_cap": below_median,
            # Книга ДО хода / книга, которую ход СОЗДАЁТ / что появилось именно
            # из-за хода. Три разных вопроса — три разных поля, иначе «правило
            # молчит» неотличимо от «правило смотрело не туда» (ADR-055).
            "below_median_cap_target": below_median_target,
            "below_median_cap_introduced": _introduced,
            "history": {**hist, "position_age_days": ages},
            "params": {
                "min_gain_pp": p.min_gain_pp,
                "max_payback_days": p.max_payback_days,
                "min_hold_days": p.min_hold_days,
                "act_cooldown_days": p.act_cooldown_days,
                "max_turnover_per_move": p.max_turnover_per_move,
                "max_turnover_per_week": p.max_turnover_per_week,
                "min_leg_frac": p.min_leg_frac,
                "reversal_window_days": p.reversal_window_days,
                "reversal_escalation": p.reversal_escalation,
                "below_median_cap_factor": p.below_median_cap_factor,
                # ADR-972 (ответ владельца 27.10): две ручки v1.2 несутся в запись,
                # чтобы `valid_until` записи решения был выводим из НЕЁ САМОЙ (§28).
                # `getattr` — колонка старше v1.2 (сцены тестов) ручек не имеет ⇒ None.
                "input_freshness_tolerance_s": getattr(p, "input_freshness_tolerance_s", None),
                "decision_ttl_s": getattr(p, "decision_ttl_s", None),
                # CIO oversight phase E (Investment Policy Objective Contract):
                # names+versions the ADR-060 §3 column this cycle ran under, so
                # every recorded verdict is traceable to an accepted mandate
                # version instead of a bare, unattributed number set.
                "policy_version": p.version,
                "policy_version_date": p.version_date,
                "mode": p.mode,
            },
        }

        # ── advisor_notes (own-27 поток 1): 13 переселённых оптимизаторов ──
        # СТРОГО ADVISORY: рекомендации никогда не гейтят исполнение и не
        # двигают капитал (инвариант ADR-055). Отказ советников деградирует в
        # error-заметку — rationale и цикл продолжаются нетронутыми.
        try:
            from spa_core.analytics.allocator_advisors import run_advisors
            doc["advisor_notes"] = {
                "note": ("ADVISORY ONLY: recommendations never gate execution "
                         "and never move capital."),
                "recommendations": run_advisors(
                    {
                        "positions": dict(current_positions or {}),
                        "capital_usd": capital_usd,
                        "apy_pct": dict(apy_pct or {}),
                    },
                    Path(data_dir),
                ),
            }
        except Exception as adv_exc:  # noqa: BLE001 — советники не ломают rationale
            log.warning("advisor_notes failed (%s) — rationale continues", adv_exc)
            doc["advisor_notes"] = {"error": type(adv_exc).__name__,
                                    "recommendations": []}

        if write:
            atomic_save(doc, str(Path(data_dir) / _rationale_filename(_bid)))
            # Y3: the per-cycle file is overwritten — the accumulator is the
            # ONLY durable record of the shadow's verdicts. Its failure must not
            # cost us the rationale itself (already saved above), hence own guard.
            try:
                append_rationale_history(
                    build_history_record(
                        doc,
                        apy_pct=apy_pct or {},
                        apy_sources=apy_sources or {},
                        current_positions=current_positions or {},
                        target_positions=target_positions or {},
                        capital_usd=capital_usd,
                        book_id=_bid,
                        apy_as_of=apy_as_of,
                        # ADR-1181: дверь к наблюдению режима НАЗЫВАЕТСЯ, а не
                        # выводится писателем из своего пути. Не назови её — и
                        # запись честно промолчала бы об условии дня.
                        data_dir=Path(data_dir),
                    ),
                    Path(data_dir),
                    book_id=_bid,
                )
            except Exception as hist_exc:  # noqa: BLE001 — reporting never breaks the cycle
                log.warning("Y3 history append failed (%s) — rationale intact", hist_exc)
        # `required_gain_pp` по умолчанию 0.0, а присваивается ПОСЛЕ раннего выхода
        # «нет материальных ног». Печатать в этом случае «need 0.000» — значит
        # сообщать, что порог равен нулю, тогда как его вообще НЕ СПРАШИВАЛИ:
        # двигать нечего, гейт не участвовал. «Не спрашивали» и «спросили и
        # получили ноль» — разные исходы, и путать их нельзя (замер 30.08: строка
        # с `need 0.000` читается как отключённый порог, то есть как fail-open).
        _need = (f"{decision.required_gain_pp:.3f}" if decision.legs
                 else "не оценивался — двигать нечего")
        log.info(
            "ADR-060 SHADOW: %s | gain %.3fpp (need %s) | cost $%.2f | payback %s | cash %s",
            decision.decision, decision.gain_pp, _need,
            decision.cost_usd, decision.payback_days, cash.get("status"),
        )
        return doc
    except Exception as exc:  # noqa: BLE001 — a reporting layer never breaks the cycle
        log.warning("ADR-060 shadow rationale failed (%s) — cycle continues", exc)
        # ADR-1194: режим КНИГИ на этом пути НЕ ПРОЧИТАН — колонка до нас не
        # доехала, и подставить сюда слово значило бы выдать неизвестное за
        # ответ (инв. #17). Взвод при этом известен всегда: это чтение реестра,
        # а не наблюдение.
        return {"error": type(exc).__name__, "mode": None,
                "cio_armed": cio_arming.is_armed(_bid), "book_id": _bid}
