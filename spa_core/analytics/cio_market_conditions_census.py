#!/usr/bin/env python3
"""Доказана ли РЕАЛЬНАЯ работа Portfolio CIO на НЕСКОЛЬКИХ market conditions.

Критерий §50 приказа владельца «Portfolio CIO»
(`inbox-task-portfolio-cio-dynamic-capital-alloc`) — дословно **«Реальная работа
Portfolio CIO доказана на нескольких market conditions.»** До цикла #1293 мерки
у него не было: сводка `scripts/cio_dod_rollup.py` печатала «пробы нет / мерки
нет», то есть вердикт было взять неоткуда.

Дешёвая дорога спрошена ПЕРВОЙ и ответила «пусто» — это ЗАМЕР
------------------------------------------------------------------------------
Заказ класса ADR-1133 велит ПЕРЕД тем, как объявлять критерий §50 долгом
работы, спросить дерево, нет ли уже живой пробы его предмета. Спрошено
калиброванной осью ADR-1137 (`scripts/s50_measure_candidate_census.py`, замер
цикла #1293 на вершине 2877c7b71): критериев §50 — 20, мера объявлена у 18,
без мерки 2, **кандидатов 0**, и у ЭТОГО критерия ось не связала ни одного §
ТЗ. Класс ADR-1133 по нему ИСЧЕРПАН, мерку надо ПИСАТЬ, а не находить. Нулём
это не считается: связь могла быть смысловой (класс промаха §6 в калибровке
самой оси).

Владелец назвал ДВА условия, и союз здесь тоже несущий
------------------------------------------------------------------------------
«**РЕАЛЬНАЯ работа** … доказана **на НЕСКОЛЬКИХ market conditions**» —
конъюнкция двух РАЗНЫХ наблюдений:

* **РЕАЛЬНАЯ работа** — не бэктест и не сцена: живой paper-путь CIO вынес
  решение и ЗАПИСАЛ его. Дверь — журнал решений книг
  (`data/allocation_rationale_history*.jsonl`), род записи читается её
  собственным полем `mode`.
* **НЕСКОЛЬКО market conditions** — у ТЕХ ЖЕ дней записано рыночное условие, и
  РАЗНЫХ условий не меньше двух.

Мерить одну половину вместо двух значило бы объявить критерий выполненным от
того, что CIO вообще работал: 116 дней решений — это «работал», а не «доказан
на нескольких условиях» (ADR-1070, «мерка шире критерия» ≠ «мерка есть»).

Почему «несколько» мерится ВИЛКОЙ, а не одним числом
------------------------------------------------------------------------------
Словарей, из которых берётся ярлык, в дереве ДВА, и они ПЕРЕСЕКАЮТСЯ:

* словарь РЕЖИМА — `spa_core/analysis/market_regime.py`, атрибуты `REGIME_*`
  (`STABLE`, `HIGH_YIELD`, `COMPRESSED_YIELD`, `VOLATILE`);
* словарь ПОСТУРЫ — `spa_core/investment_os/agents/chief_investment.py`,
  шкала осторожности `_RANK` (`GREEN`, `NEUTRAL`, `STABLE`, `YELLOW`, `RED`…).

`STABLE` лежит в ОБОИХ. Поэтому ярлык, увиденный в записи, делится на три
рода, а не на два: **только режим** · **ОБОЮДНЫЙ** · только постура. Нижняя
граница числа условий — однозначные, верхняя — однозначные плюс обоюдные, и
выдать одно число вместо вилки значило бы приписать обоюдному ярлыку шкалу,
которой у него по построению нет (инв. #17).

Оба словаря читаются РАЗБОРОМ исходника названного дерева, а не ввозом: ввоз
по имени отвечает о дереве процесса, а не о дереве, о котором выносится
вердикт (класс ADR-1127).

Чего прибор НЕ мерит, и это НАЗВАНО, а не умолчано
------------------------------------------------------------------------------
* **Верно ли решение CIO** в каждом условии. «Доказана» мерится ЗАПИСЬЮ, а
  правильность хода — money-path и предмет №1 ADR-285; прибор только ЧИТАЕТ.
* **РАЗНОСТЬ поведения.** Сколько РАЗНЫХ вердиктов несут записи — вопрос
  СОСЕДНИЙ: верный `HOLD` в спокойном рынке есть реальная работа, а не её
  отсутствие. Число печатается ВТОРЫМ вопросом и в вердикт не входит ни одним
  исходом.
* **Полнота самого словаря режимов.** Прибор берёт его у производителя; прав
  ли производитель — не его вопрос.

Границы: только stdlib · LLM_FORBIDDEN · ADVISORY — прибор ЧИТАЕТ и ничего не
чинит: ни `data/`, ни карточки, ни пороги, ни аллокатор.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from pathlib import Path
from typing import Any, Iterable, Optional

#: Критерий §50 ДОСЛОВНО. Сверяется с карточкой приказа читателем пробы:
#: разойдись он — шкала переехала, и вердикт был бы ответом не о приказе.
OWNER_CRITERION = "Реальная работа Portfolio CIO доказана на нескольких market conditions."

#: Карточка приказа. Относительный путь — чтобы дерево оставалось ВХОДОМ.
ORDER_CARD_REL = (
    "nimbalyst-local/tracker/inbox-task-portfolio-cio-dynamic-capital-alloc.md"
)

#: Производитель словаря РЕЖИМА и имя его класса-носителя. Разбор, не ввоз.
REGIME_VOCAB_SOURCE = "spa_core/analysis/market_regime.py"
REGIME_ATTR_PREFIX = "REGIME_"

#: Производитель словаря ПОСТУРЫ и имя шкалы осторожности в нём.
POSTURE_VOCAB_SOURCE = "spa_core/investment_os/agents/chief_investment.py"
POSTURE_SCALE_NAME = "_RANK"

#: Журналы РЕАЛЬНЫХ решений — по одному на книгу. Перечень литеральный намеренно:
#: это ТРИ книги, объявленные владельцем в ADR-125, а не всё, что похоже на журнал.
DECISION_LOGS = (
    "allocation_rationale_history.jsonl",
    "allocation_rationale_history_balanced.jsonl",
    "allocation_rationale_history_aggressive.jsonl",
)

#: Рода записи, которые РЕАЛЬНОЙ работой НЕ являются (ADR-580 C2: бэктест никогда
#: не носит метку наблюдения). Сравнение по нижнему регистру.
NOT_REAL_MODES = frozenset({"backtest", "replay", "shadow_backtest", "simulated"})

#: Ключи, которыми запись решения МОГЛА БЫ назвать рыночное условие. Перечень —
#: ПРИТЯЗАНИЕ: ни один из них в журнале не найден, и это и есть половина находки.
CONDITION_KEYS = ("market_regime", "regime", "market_condition", "regime_label")

#: Второй носитель: единственная в дереве ПОДЕННАЯ запись с полем, названным
#: `regime`. Берётся НЕ потому, что он объявлен историей режимов (он ею не
#: объявлен), а потому, что это самое щедрое чтение критерия: отказать ему
#: молча значило бы занизить число условий своей рукой.
DAILY_LABEL_LOG = "investment_os/chief_investment_verdicts.jsonl"
DAILY_LABEL_FIELD = "house_view.regime"

#: Сколько РАЗНЫХ условий владелец называет словом «несколько». Два — наименьшее
#: число, которое это слово допускает; завышать порог значило бы судить строже
#: приказа.
CONDITIONS_REQUIRED = 2

#: Независимый ВТОРОЙ свидетель: живая поверхность решения о перекладке сама
#: объявляет, почему смену режима ей мерить нечем. Читается её ПОЛЕ, а не проза.
TRIGGER_SURFACE = "rebalance_trigger.json"

SATISFIED, NOT_SATISFIED, UNMEASURED = "satisfied", "not_satisfied", "unmeasured"


# ───────────────────────────── двери к дереву и данным ─────────────────────────

def resolve_repo_root(explicit: Optional[str] = None) -> Path:
    """Дерево, О КОТОРОМ выносится вердикт. Умолчание — дерево этого файла."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def resolve_data_dir(explicit: Optional[str] = None) -> Path:
    """Каталог живого `data/`. Из worktree его нет по построению (ADR-1103)."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("SPA_DATA_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return resolve_repo_root() / "data"


def _read_text(path: Path) -> tuple[Optional[str], Optional[str]]:
    try:
        return path.read_text(encoding="utf-8"), None
    except FileNotFoundError:
        return None, f"файла нет: {path}"
    except OSError as exc:
        return None, f"не читается ({type(exc).__name__}: {exc}): {path}"
    except UnicodeDecodeError as exc:
        return None, f"не декодируется ({exc}): {path}"


def _jsonl_rows(path: Path) -> tuple[list[dict], Optional[str], int]:
    """Строки журнала. Третий возврат — число НЕ РАЗОБРАННЫХ строк (не ноль молча)."""
    text, why = _read_text(path)
    if text is None:
        return [], why, 0
    rows: list[dict] = []
    unparsed = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            unparsed += 1
            continue
        if isinstance(row, dict):
            rows.append(row)
        else:
            unparsed += 1
    return rows, None, unparsed


# ──────────────────────────────── словари ярлыков ─────────────────────────────

def declared_regime_vocabulary(root: Path) -> dict:
    """Словарь РЕЖИМА — разбором исходника производителя, а не ввозом (ADR-1127)."""
    path = root / REGIME_VOCAB_SOURCE
    text, why = _read_text(path)
    if text is None:
        return {"state": UNMEASURED, "reason": f"словарь режима не прочитан — {why}",
                "labels": [], "source": REGIME_VOCAB_SOURCE}
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return {"state": UNMEASURED, "source": REGIME_VOCAB_SOURCE, "labels": [],
                "reason": f"словарь режима не разбирается ({exc}): {path}"}
    labels: set[str] = set()
    for node in ast.walk(tree):
        target = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target, value = node.target.id, node.value
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            target, value = node.targets[0].id, node.value
        if not target or not target.startswith(REGIME_ATTR_PREFIX):
            continue
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            labels.add(value.value)
    if not labels:
        return {"state": UNMEASURED, "source": REGIME_VOCAB_SOURCE, "labels": [],
                "reason": (f"ни одного атрибута {REGIME_ATTR_PREFIX}* со строковым "
                           f"значением в {REGIME_VOCAB_SOURCE} — словаря режима "
                           f"взять неоткуда, и считать его пустым было бы подменой")}
    return {"state": "parsed", "source": REGIME_VOCAB_SOURCE,
            "labels": sorted(labels), "reason": None}


def declared_posture_vocabulary(root: Path) -> dict:
    """Словарь ПОСТУРЫ (шкала осторожности) — тем же разбором того же рода."""
    path = root / POSTURE_VOCAB_SOURCE
    text, why = _read_text(path)
    if text is None:
        return {"state": UNMEASURED, "reason": f"словарь постуры не прочитан — {why}",
                "labels": [], "source": POSTURE_VOCAB_SOURCE}
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return {"state": UNMEASURED, "source": POSTURE_VOCAB_SOURCE, "labels": [],
                "reason": f"словарь постуры не разбирается ({exc}): {path}"}
    labels: set[str] = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == POSTURE_SCALE_NAME):
            continue
        if isinstance(node.value, ast.Dict):
            for key in node.value.keys:
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    labels.add(key.value)
    if not labels:
        return {"state": UNMEASURED, "source": POSTURE_VOCAB_SOURCE, "labels": [],
                "reason": (f"шкала {POSTURE_SCALE_NAME} в {POSTURE_VOCAB_SOURCE} не "
                           f"найдена словарём строковых ключей — родов ярлыка "
                           f"не различить, и ОБОЮДНОСТЬ посчитать нечем")}
    return {"state": "parsed", "source": POSTURE_VOCAB_SOURCE,
            "labels": sorted(labels), "reason": None}


def classify_label(label: str, regime: Iterable[str], posture: Iterable[str]) -> str:
    """Род ярлыка: `regime_only` · `ambiguous` · `posture_only` · `unknown`.

    ОБОЮДНЫЙ род существует не для красоты: `STABLE` лежит в обоих словарях, и
    ровно поэтому столкновение шкал невидимо читателю — он видит слово из
    словаря режима и читает его как режим.
    """
    in_regime, in_posture = label in set(regime), label in set(posture)
    if in_regime and in_posture:
        return "ambiguous"
    if in_regime:
        return "regime_only"
    if in_posture:
        return "posture_only"
    return "unknown"


# ─────────────────────────── половина «РЕАЛЬНАЯ работа» ───────────────────────

def _flat_condition_label(row: dict) -> Optional[str]:
    """Условие, названное САМОЙ записью решения, глубиной ≤ 2. `None` = не названо."""
    for key in CONDITION_KEYS:
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    for value in row.values():
        if not isinstance(value, dict):
            continue
        for key in CONDITION_KEYS:
            inner = value.get(key)
            if isinstance(inner, str) and inner.strip():
                return inner.strip()
    return None


def real_decision_days(data: Path) -> dict:
    """Дни, в которые живой paper-путь CIO вынес и ЗАПИСАЛ решение.

    Три исхода различимы (инв. #17): род записи НАЗВАН и реален · род записи
    назван и это НЕ реальная работа · род записи ОТСУТСТВУЕТ — последнее не
    считается ни реальным, ни нереальным и печатается отдельным числом.
    """
    out: dict = {"state": "measured", "logs": [], "days": {}, "verdicts": {},
                 "rows": 0, "unparsed": 0, "mode_absent_rows": 0,
                 "not_real_rows": 0, "condition_keys_found": [], "reason": None}
    readable = 0
    for name in DECISION_LOGS:
        rows, why, unparsed = _jsonl_rows(data / name)
        entry = {"log": name, "rows": len(rows), "unparsed": unparsed, "reason": why}
        out["logs"].append(entry)
        out["unparsed"] += unparsed
        if why is not None:
            continue
        readable += 1
        out["rows"] += len(rows)
        for row in rows:
            day = row.get("cycle_date")
            mode = row.get("mode")
            if not isinstance(day, str) or not day.strip():
                continue
            if mode is None:
                out["mode_absent_rows"] += 1
            elif str(mode).strip().lower() in NOT_REAL_MODES:
                out["not_real_rows"] += 1
                continue
            label = _flat_condition_label(row)
            if label is not None and label not in out["condition_keys_found"]:
                out["condition_keys_found"].append(label)
            prior = out["days"].get(day.strip())
            out["days"][day.strip()] = label if label is not None else prior
            verdict = row.get("verdict")
            if isinstance(verdict, str) and verdict.strip():
                out["verdicts"][verdict.strip()] = \
                    out["verdicts"].get(verdict.strip(), 0) + 1
    if not readable:
        out["state"] = UNMEASURED
        out["reason"] = ("ни один журнал решений не прочитан: "
                         + " · ".join(str(e["reason"]) for e in out["logs"]))
    elif not out["days"]:
        out["state"] = UNMEASURED
        out["reason"] = ("журналы прочитаны, но ни одна строка не несёт дня "
                         "(`cycle_date`) — дней реальной работы взять неоткуда")
    return out


# ──────────────────── половина «НЕСКОЛЬКО market conditions» ─────────────────

def _dotted(doc: Any, dotted: str) -> Any:
    """Значение по имени, которое МОЖЕТ содержать точку в самом ключе.

    Архив вердиктов (`verdict_archive.py`) кладёт вложенные скаляры ПЛОСКИМ
    ключом с точкой внутри (`"house_view.regime"`), поэтому разбивать имя по
    точке БЕЗУСЛОВНО значило бы искать вложенность, которой нет, и ответить
    «поля не несёт ни одна строка» про поле, которое есть у всех. Сначала
    спрашивается ДОСЛОВНЫЙ ключ, и только потом — вложенность.
    """
    if isinstance(doc, dict) and dotted in doc:
        return doc[dotted]
    cur = doc
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def daily_labels(data: Path) -> dict:
    """Поденные ярлыки единственного носителя, несущего поле с именем `regime`."""
    rows, why, unparsed = _jsonl_rows(data / DAILY_LABEL_LOG)
    if why is not None:
        return {"state": UNMEASURED, "log": DAILY_LABEL_LOG, "by_day": {},
                "unparsed": unparsed,
                "reason": f"поденный носитель ярлыка не прочитан — {why}"}
    by_day: dict[str, str] = {}
    missing = 0
    for row in rows:
        day = row.get("date")
        label = _dotted(row.get("fields") or {}, DAILY_LABEL_FIELD)
        if not isinstance(day, str) or not day.strip():
            continue
        if isinstance(label, str) and label.strip():
            by_day[day.strip()] = label.strip()
        else:
            missing += 1
    if not by_day:
        return {"state": UNMEASURED, "log": DAILY_LABEL_LOG, "by_day": {},
                "unparsed": unparsed, "label_absent_rows": missing,
                "reason": (f"носитель прочитан, но поля {DAILY_LABEL_FIELD!r} не "
                           f"несёт ни одна строка — ярлыка дня взять неоткуда")}
    return {"state": "measured", "log": DAILY_LABEL_LOG, "by_day": by_day,
            "unparsed": unparsed, "label_absent_rows": missing, "reason": None}


def trigger_witness(data: Path) -> dict:
    """ВТОРОЙ свидетель: что живая поверхность решения говорит о смене режима.

    Читается ПОЛЕ `unmeasured_reason` проверки RT-02, а не проза: собственная
    формулировка money-path сильнее любого пересказа.
    """
    text, why = _read_text(data / TRIGGER_SURFACE)
    if text is None:
        return {"state": UNMEASURED, "reason": f"поверхность решения не прочитана — {why}"}
    try:
        doc = json.loads(text)
    except (ValueError, TypeError) as exc:
        return {"state": UNMEASURED, "reason": f"поверхность решения не разбирается: {exc}"}
    rt02 = _dotted(doc, "checks.rt02")
    if not isinstance(rt02, dict):
        return {"state": UNMEASURED,
                "reason": (f"у {TRIGGER_SURFACE} нет проверки `checks.rt02` — "
                           f"второго свидетеля спросить нечем")}
    return {"state": "measured", "measured": rt02.get("measured"),
            "regime_changed": rt02.get("regime_changed"),
            "unmeasured_reason": rt02.get("unmeasured_reason"), "reason": None}


# ──────────────────────────────── сводный замер ───────────────────────────────

def census(repo_root_arg: Optional[str] = None, *,
           repo_root: Optional[str] = None,
           data_dir: Optional[str] = None) -> dict:
    """Отчёт о критерии §50 «Реальная работа … на нескольких market conditions».

    Вердикт — `verdict_code(doc)`, и читается он КОДОМ, а не текстом (ADR-333).
    """
    root = resolve_repo_root(repo_root or repo_root_arg)
    data = resolve_data_dir(data_dir)

    regime_voc = declared_regime_vocabulary(root)
    posture_voc = declared_posture_vocabulary(root)
    work = real_decision_days(data)
    labels = daily_labels(data)
    witness = trigger_witness(data)

    doc: dict = {
        "criterion": OWNER_CRITERION,
        "order_card": ORDER_CARD_REL,
        "repo_root": str(root),
        "repo_root_named": bool(repo_root or repo_root_arg),
        "data_dir": str(data),
        "data_dir_named": bool(data_dir),
        "conditions_required": CONDITIONS_REQUIRED,
        "vocabularies": {"regime": regime_voc, "posture": posture_voc},
        "halves": [], "second_question": {}, "unmeasured": [],
    }

    # ── половина 1: РЕАЛЬНАЯ работа ──────────────────────────────────────────
    real_days = sorted(work["days"]) if work["state"] == "measured" else []
    half_work = {
        "axis": "РЕАЛЬНАЯ РАБОТА", "state": work["state"], "days": len(real_days),
        "rows": work["rows"], "span": ([real_days[0], real_days[-1]]
                                       if real_days else None),
        "mode_absent_rows": work["mode_absent_rows"],
        "not_real_rows": work["not_real_rows"],
        "logs": work["logs"], "unparsed_rows": work["unparsed"],
        "condition_named_by_the_record": work["condition_keys_found"],
        "reason": work["reason"],
    }
    if work["state"] == "measured":
        half_work["state"] = "complete" if real_days else "absent"
        half_work["reason"] = (
            f"живой paper-путь записал решение в {len(real_days)} дн. "
            f"({real_days[0]}…{real_days[-1]}), строк {work['rows']}; род записи "
            f"отсутствует у {work['mode_absent_rows']} строк(и), бэктестных "
            f"{work['not_real_rows']}"
            if real_days else
            "ни одного дня реальной работы в журналах решений")
    doc["halves"].append(half_work)

    # ── половина 2: НЕСКОЛЬКО market conditions ──────────────────────────────
    half_cond: dict = {"axis": "НЕСКОЛЬКО MARKET CONDITIONS", "state": UNMEASURED,
                       "by_kind": {}, "lower": None, "upper": None,
                       "refused": {}, "reason": None,
                       "days_joined": 0, "days_unlabelled": 0}
    if regime_voc["state"] != "parsed":
        doc["unmeasured"].append(regime_voc["reason"])
        half_cond["reason"] = regime_voc["reason"]
    elif posture_voc["state"] != "parsed":
        doc["unmeasured"].append(posture_voc["reason"])
        half_cond["reason"] = posture_voc["reason"]
    elif work["state"] != "measured":
        half_cond["reason"] = ("дней реальной работы нет — приписывать условия "
                               "нечему")
    else:
        seen: dict[str, dict[str, int]] = {}
        joined = unlabelled = 0
        for day in real_days:
            label = work["days"].get(day) or (
                labels["by_day"].get(day) if labels["state"] == "measured" else None)
            if not label:
                unlabelled += 1
                continue
            joined += 1
            kind = classify_label(label, regime_voc["labels"], posture_voc["labels"])
            seen.setdefault(kind, {})
            seen[kind][label] = seen[kind].get(label, 0) + 1
        regime_only = set(seen.get("regime_only", {}))
        ambiguous = set(seen.get("ambiguous", {}))
        half_cond.update({
            "by_kind": seen, "days_joined": joined, "days_unlabelled": unlabelled,
            "lower": len(regime_only), "upper": len(regime_only | ambiguous),
            "refused": {**seen.get("posture_only", {}), **seen.get("unknown", {})},
            "label_source": (labels["log"] if labels["state"] == "measured"
                             else None),
        })
        if labels["state"] != "measured" and not work["condition_keys_found"]:
            doc["unmeasured"].append(labels["reason"])
        lower, upper = half_cond["lower"], half_cond["upper"]
        if lower >= CONDITIONS_REQUIRED:
            half_cond["state"] = "complete"
        elif upper < CONDITIONS_REQUIRED:
            half_cond["state"] = "absent"
        else:
            half_cond["state"] = UNMEASURED
            doc["unmeasured"].append(
                f"вилка числа условий {lower}…{upper} ПЕРЕСЕКАЕТ порог "
                f"{CONDITIONS_REQUIRED}: ответ зависит от шкалы обоюдного ярлыка, "
                f"а шкалы у него по построению нет")
        half_cond["reason"] = (
            f"РАЗНЫХ условий ВИЛКА {lower}…{upper} при требуемых "
            f"{CONDITIONS_REQUIRED}: однозначно режимных ярлыков "
            f"{sorted(regime_only) or '—'}, ОБОЮДНЫХ (лежат и в словаре постуры) "
            f"{sorted(ambiguous) or '—'}; дней с ярлыком {joined}, без ярлыка "
            f"{unlabelled}; запись решения условие не называет ни одним из ключей "
            f"{list(CONDITION_KEYS)}"
            if not work["condition_keys_found"] else
            f"РАЗНЫХ условий ВИЛКА {lower}…{upper} при требуемых "
            f"{CONDITIONS_REQUIRED}; условие названо самой записью решения")
    doc["halves"].append(half_cond)

    # ── второй вопрос: РАЗНОСТЬ поведения и слово самой поверхности ──────────
    doc["second_question"] = {
        "verdicts": work["verdicts"],
        "distinct_verdicts": len(work["verdicts"]),
        "trigger_surface": witness,
        "note": ("разность поведения и слово поверхности решения в вердикт НЕ "
                 "входят ни одним исходом: верный HOLD в спокойном рынке есть "
                 "реальная работа, а не её отсутствие"),
    }

    # Причина «не измерено» обязана быть НАЗВАНА (инв. #17). Половина может
    # стать неизмеримой из-за СОСЕДА (условия нечему приписать, когда дней
    # реальной работы нет), и тогда её причина — единственная, которая у отчёта
    # есть; потерять её значило бы выдать «не измерено» без причины.
    for half in doc["halves"]:
        if half["state"] != UNMEASURED:
            continue
        why = str(half.get("reason") or "").strip()
        if why and why not in doc["unmeasured"]:
            doc["unmeasured"].append(why)

    states = {h["state"] for h in doc["halves"]}
    if UNMEASURED in states:
        doc["verdict"] = UNMEASURED
    elif states == {"complete"}:
        doc["verdict"] = SATISFIED
    else:
        doc["verdict"] = NOT_SATISFIED
    return doc


def verdict_code(doc: dict) -> int:
    """0 — выполнено · 1 — НЕ выполнено · 2 — НЕ ИЗМЕРЕНО. Единственная дверь."""
    verdict = (doc or {}).get("verdict")
    if verdict == SATISFIED:
        return 0
    if verdict == NOT_SATISFIED:
        return 1
    return 2


def format_report(doc: dict) -> str:
    lines = [
        f"критерий §50: {doc['criterion']}",
        f"  дерево: {doc['repo_root']}"
        f"{'' if doc['repo_root_named'] else '  (УМОЛЧАНИЕ прибора)'}",
        f"  данные: {doc['data_dir']}"
        f"{'' if doc['data_dir_named'] else '  (УМОЛЧАНИЕ прибора)'}",
        f"  словарь РЕЖИМА ({doc['vocabularies']['regime']['source']}): "
        f"{doc['vocabularies']['regime']['labels'] or doc['vocabularies']['regime']['reason']}",
        f"  словарь ПОСТУРЫ ({doc['vocabularies']['posture']['source']}): "
        f"{doc['vocabularies']['posture']['labels'] or doc['vocabularies']['posture']['reason']}",
    ]
    marks = {"complete": "✅", "absent": "🚨", UNMEASURED: "⚠️ "}
    for half in doc["halves"]:
        lines.append(f"  {marks.get(half['state'], '⚠️ ')} {half['axis']}: "
                     f"{half['reason']}")
        if half.get("refused"):
            lines.append(f"       ОТКАЗАНО (ярлык чужой шкалы, условием не "
                         f"считается): {half['refused']}")
    second = doc["second_question"]
    lines.append(f"  второй вопрос (вне вердикта): вердиктов записей "
                 f"{second['verdicts']} — РАЗНЫХ {second['distinct_verdicts']}")
    witness = second["trigger_surface"]
    if witness.get("state") == "measured":
        lines.append(f"  слово поверхности решения (RT-02, вне вердикта): "
                     f"measured={witness.get('measured')} · "
                     f"{witness.get('unmeasured_reason')}")
    else:
        lines.append(f"  слово поверхности решения: НЕ ИЗМЕРЕНО — {witness.get('reason')}")
    for why in doc["unmeasured"]:
        lines.append(f"  [НЕ ИЗМЕРЕНО] {why}")
    lines.append(f"ВЕРДИКТ: {doc['verdict']} (код {verdict_code(doc)})")
    lines.append("ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, ни стоп-кран, "
                 "ни аллокатор, ни живой трек, ни карточки им не трогаются")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=("доказана ли РЕАЛЬНАЯ работа Portfolio CIO на НЕСКОЛЬКИХ "
                     "market conditions (критерий §50 приказа владельца)"))
    parser.add_argument("--repo-root", help=("дерево, О КОТОРОМ выносится вердикт "
                                             "(умолчание ПЕЧАТАЕТСЯ)"))
    parser.add_argument("--data-dir", help=("каталог живого data/ — из worktree его "
                                            "нет по построению"))
    parser.add_argument("--json", action="store_true", help="машинный отчёт")
    args = parser.parse_args(argv)
    doc = census(repo_root=args.repo_root, data_dir=args.data_dir)
    print(json.dumps(doc, ensure_ascii=False, indent=2, default=str)
          if args.json else format_report(doc))
    return verdict_code(doc)


if __name__ == "__main__":
    sys.exit(main())
