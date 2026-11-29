"""paper_apy_formula_census.py — критерий §50 ТЗ «Portfolio CIO»: «Проверена формула Paper APY».

Вопрос владельца, поставленный дословно
=======================================
ТЗ «Portfolio CIO», §5, подраздел «Paper APY»::

    Paper APY
    Проверить расчет:
    Paper APY: 6.89%
    Он выглядит потенциально несовместимым с displayed allocation/APY.
    Необходимо установить точную формулу Paper APY.
    Разделить: displayed APY · weighted position APY · gross portfolio APY ·
    net portfolio APY · realized APY · paper/model APY
    Не допускать использования одного названия APY для разных экономических показателей.

Критерий §50 говорит «**ПРОВЕРЕНА** формула Paper APY», и это НЕ то же самое, что
«формула НАЗВАНА». ADR-953 (#1071) назвал её и нашёл три разные величины под одним
именем — но проверки РАСЧЁТА, о которой просит первая строка владельца, не делал
никто: число просто не перемеряли ни из его собственных входов, ни из показанной
рядом аллокации.

Почему СОСЕДНЯЯ проба объявления НЕ получает (ширина ИЗМЕРЕНА, а не предположена)
=================================================================================
`scripts/s50_measure_candidate_census.py` (ADR-1137) назвал кандидатом живую пробу
``paper_apy_quantities_defined_and_distinct`` (§35 ТЗ, ADR-981) и САМ сказал, что
ШИРИНУ совпадения не судит. Ширина спрошена здесь, у слова владельца:

* §35 просит, чтобы у каждой из пяти величин был ПРОИЗВОДИТЕЛЬ и ОПРЕДЕЛЕНИЕ
  (род · окно · метод) на поверхности владельца и чтобы величины были РАЗЛИЧИМЫ;
* §5 просит **ПРОВЕРИТЬ РАСЧЁТ** одного конкретного числа и установить его ТОЧНУЮ
  формулу.

«Рядом с числом стои́т определение» и «число следует из своих входов» — разные
утверждения: определение бывает верным при неверном числе, и наоборот. Тот же
вердикт вынес ADR-1070, разбирая ровно эту пару. Поэтому мерка ЗАВОДИТСЯ, а
объявление чужой пробы было бы ложным усилением (ADR-1070).

Что мерит прибор — четыре оси, и каждая из слов владельца
=========================================================
1. **ПРИТЯЗАНИЕ ПРИКАЗА** — «Проверить расчет: Paper APY: 6.89%». День и число
   читаются ИЗ КАРТОЧКИ приказа (дверь дня — ОДНА, ``rbbc._CLAIM_DAY_RX``), и
   сверяются с тем, что книга публикует за ТОТ ЖЕ день сегодня. Три исхода:
   сходится · РАСХОДИТСЯ (оба числа названы) · дня в треке нет (популяция
   утрачена — тот же исход, что у ADR-1139, и нулём он не считается).
2. **ДВЕРЬ ФОРМУЛЫ** — «Необходимо установить ТОЧНУЮ формулу». Сколько дверей
   пишут поле, которое владелец читает как «Paper APY», и СОВПАДАЮТ ли их
   выражения. Меряется AST: выражение разрешается по локальным связкам до
   неподвижной точки; имя, связанное ДВАЖДЫ (две ветки `if`), даёт третий исход
   «ДВЕРЬ НЕ РАЗОБРАНА», а не догадку. Передатчик (читает уже готовое число из
   отображения) исключается с НАЗВАННОЙ причиной: он не формула.
3. **ВОСПРОИЗВОДИМОСТЬ** — «Проверить расчет». Каждый бар трека перемеряется из
   его СОБСТВЕННЫХ денежных полей каноном (выражение канонической двери,
   прочитанное из исходника НАЗВАННОГО дерева — ADR-1138: канон, ввезённый по
   имени, был бы каноном ПРОЦЕССА). Бар, который не сходится с каноном, но
   сходится с ДРУГИМ объявленным вариантом, — тоже находка: «число получено
   другой формулой» и есть отсутствие точной формулы.
4. **СВЕРКА С ПОКАЗАННОЙ АЛЛОКАЦИЕЙ** — «выглядит потенциально несовместимым с
   displayed allocation/APY». Ставка собирается из позиций САМОГО бара и
   НАБЛЮДЁННЫХ ставок участников того дня (дверь ОДНА — ``rbbc._apy_on``, и
   пропуски серии не интерполируются), и разрыв с опубликованным числом обязан
   быть объяснён НАЗВАННЫМ членом — ценой кэша в знаменателе. Необъяснённый
   остаток называется.

Что прибор НЕ делает
====================
Только ЧИТАЕТ. Ни одного числа трека не правит, ни одной ставки не публикует,
RiskPolicy и стоп-кран не трогает, карточек не двигает (инв. #14). Он НЕ говорит,
КАКОЙ формула быть должна и какой писатель прав: привести трёх писателей к одной
формуле — правка денежного пути, предмет №1 ADR-285 и решение владельца.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from spa_core.analytics import risk_block_breakdown_census as rbbc

REPORT_REL = "data/paper_apy_formula_census.json"

#: Карточка приказа и имя серии ставок — ОДНИ двери с прибором §5 «Risk blocks»:
#: второй литерал того же пути был бы вторым местом для одного имени.
ORDER_CARD_REL = rbbc.ORDER_CARD_REL
APY_SERIES_REL = rbbc.APY_SERIES_REL
TRACK_REL = "equity_curve_daily.json"

#: Дословная строка критерия §50 — предмет, который проба сверяет с объявлением.
OWNER_CRITERION = "Проверена формула Paper APY."

#: Поле бара, которое владелец читает как «Paper APY». Претензия ПРОВЕРЯЕТСЯ
#: (ось «поверхность владельца»), а не объявляется: читатель назван, и если он
#: перестанет брать это поле, прибор ответит «НЕ ИЗМЕРЕНО», а не промолчит.
FIELD = "apy_today"
OWNER_SURFACE_REL = "spa_core/reporting/daily_telegram_report.py"
OWNER_SURFACE_LABEL = "Paper APY"

#: Каноническая дверь — писатель бара ЖИВОГО цикла, и её выражение ОБЪЯВЛЕНО.
#: Сверка с исходником обязательна: канон, не сверенный с кодом, через месяц
#: отвечает о формуле, которой в дереве уже нет.
CANON_DOOR_REL = "spa_core/paper_trading/equity.py"
CANON_SHAPE = ("round(daily_yield * 365.0 / prev_close * 100.0 "
               "if prev_close else 0.0, 4)")

#: Каталоги исходников, в которых ищутся писатели поля. Тесты исключены
#: намеренно: фикстура, набравшая поле руками, писателем продукта не является.
CODE_ROOTS: Tuple[str, ...] = ("spa_core",)

#: Писатель округляет поле до 4 знаков, а его входы — до 4 (доход) и 2 (капитал)
#: знаков. Половина последнего печатного знака — 0.00005; порог взят на порядок
#: шире, чтобы округление ВХОДОВ не рождало фантомных расхождений.
EPS_PP = 0.0005

#: Ставки участников публикуются до 4 знаков, позиции — до цента. Сверка с
#: аллокацией поэтому грубее внутренней: 0.01 пп — одна сотая процентного пункта.
EPS_ALLOC_PP = 0.01

#: Объявленные варианты формулы. Список ОБЪЯВЛЕН, а не выведен из кода, и это
#: сказано вслух: он отвечает на вопрос «а не получено ли число ДРУГОЙ знакомой
#: арифметикой», и «сошлось с вариантом» НЕ лучше для владельца, чем «не сошлось
#: ни с чем» — оба означают, что точной формулы у числа нет.
CANON_VARIANT = "gross/open*365"


class Unmeasured(RuntimeError):
    """Прибор не смог ИЗМЕРИТЬ. Отдельный исход, а не ноль и не успех (инв. #17)."""


def _default_repo_root() -> str:
    return str(Path(__file__).resolve().parents[2])


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _norm_expr(text: str) -> str:
    """Выражение в КАНОНИЧЕСКОЙ форме: разбор и обратная печать AST.

    Сравнивать исходные строки нельзя — пробел, скобка и перенос строки сделали
    бы два одинаковых выражения разными, и прибор докладывал бы о форматировании.
    """
    try:
        return ast.unparse(ast.parse(text.strip(), mode="eval").body)
    except SyntaxError:
        return text.strip()


# ── Ось 1: ПРИТЯЗАНИЕ ПРИКАЗА ────────────────────────────────────────────────

#: Число владельца из его же отчёта, вклеенного в карточку приказа. Дверь ДНЯ —
#: `rbbc._CLAIM_DAY_RX`, своей копии нет: день один и тот же объект.
_CLAIM_APY_RX = re.compile(r"Paper APY:\s*(?P<pct>\d+(?:\.\d+)?)\s*%")


def order_claim(card_text: str) -> dict:
    """День и ставка — из СЛОВ ВЛАДЕЛЬЦА, а не из литерала прибора.

    Контроль формы: другая карточка даёт другой день и другое число; карточка без
    этих строк даёт `unmeasured` с названной причиной, а не подставленную
    девятку.
    """
    day = rbbc._CLAIM_DAY_RX.search(card_text or "")
    pct = _CLAIM_APY_RX.search(card_text or "")
    if not day:
        return {"axis": "притязание приказа", "state": "unmeasured",
                "reason": ("в карточке приказа нет строки «SPA Daily Report — "
                           "Day N (ГГГГ-ММ-ДД)» — день приказа взять неоткуда")}
    if not pct:
        return {"axis": "притязание приказа", "state": "unmeasured",
                "reason": ("в карточке приказа нет строки «Paper APY: N%» — "
                           "число, расчёт которого велено проверить, взять "
                           "неоткуда")}
    return {"axis": "притязание приказа", "state": "claimed",
            "day": day.group("day"), "day_label": "Day " + day.group("label"),
            "claimed_pct": float(pct.group("pct"))}


def claim_axis(claim: dict, bars: List[dict]) -> dict:
    """Сверка притязания приказа с тем, что книга публикует за ТОТ ЖЕ день.

    Три исхода различимы: сходится · РАСХОДИТСЯ · дня приказа в треке НЕТ
    (популяция утрачена — и это не «расчёт верен»).
    """
    out = {"axis": "расчёт числа приказа"}
    if claim.get("state") != "claimed":
        out.update(state="unmeasured",
                   reason="притязание приказа не прочитано — проверять нечего")
        return out
    day = claim["day"]
    bar = next((b for b in bars if str(b.get("date") or "")[:10] == day), None)
    out.update(order_day=day, claimed_pct=claim["claimed_pct"])
    if bar is None:
        out.update(state="unmeasured",
                   reason=("дня приказа " + day + " в треке НЕТ: бар, чей расчёт "
                           "велено проверить, взять неоткуда — популяция "
                           "притязания утрачена, и нулём это не считается"))
        return out
    published = bar.get(FIELD)
    out["published_pct"] = published
    out["bar_provenance"] = bar.get("recovered_from") or bar.get("source")
    if not isinstance(published, (int, float)):
        out.update(state="unmeasured",
                   reason=("бар дня приказа " + day + " не несёт поля " + FIELD
                           + " — сверять притязание не с чем"))
        return out
    gap = round(float(published) - claim["claimed_pct"], 4)
    out["gap_pp"] = gap
    if abs(gap) <= EPS_PP:
        out.update(state="matches",
                   reason=("приказ назвал " + repr(claim["claimed_pct"])
                           + " %, книга публикует за " + day + " то же число"))
        return out
    out.update(state="diverges",
               reason=("приказ назвал " + str(claim["claimed_pct"]) + " % за "
                       + claim["day_label"] + " (" + day + "), а книга публикует "
                       "за тот же день " + str(published) + " % — разрыв "
                       + str(gap) + " пп; провенанс бара: "
                       + str(out["bar_provenance"]) + ". Число, которое владелец "
                       "видел, в треке больше не стои́т, и проверить ЕГО расчёт "
                       "нечем"))
    return out


# ── Ось 2: ДВЕРЬ ФОРМУЛЫ ─────────────────────────────────────────────────────

def _enclosing_assignments(func: ast.AST, before_line: int) -> Dict[str, List[ast.AST]]:
    """Локальные связки имён внутри функции ДО строки записи.

    Имя, связанное больше одного раза, НЕ разрешается: две ветки `if` дают два
    разных значения, и выбрать «последнее» значило бы ответить о ветке, которой
    исполнение могло не пойти.
    """
    binds: Dict[str, List[ast.AST]] = {}
    for node in ast.walk(func):
        if isinstance(node, ast.Assign) and getattr(node, "lineno", 0) < before_line:
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    binds.setdefault(tgt.id, []).append(node.value)
        elif isinstance(node, ast.AugAssign) and getattr(node, "lineno", 0) < before_line:
            if isinstance(node.target, ast.Name):
                # Накопление (`x += ...`) значением имени не является: узел не
                # выражение, и разрешитель объявит имя неразобранным.
                binds.setdefault(node.target.id, []).append(node)
    return binds


class _OneHop(ast.NodeTransformer):
    """ОДИН ход подстановки локальных связок. Самоссылка НЕ подставляется.

    `x = f(x)` (например `daily = daily[:-1]`) при подстановке до неподвижной
    точки разворачивается бесконечно, и первая редакция прибора напечатала
    `daily[:-1][:-1][:-1][:-1][:-1]` — ответ о РАЗРЕШИТЕЛЕ, а не о коде. Поэтому
    ход ОДИН, он объявлен ПОЯСНЕНИЕМ (вердикт на нём не стои́т), а имя, связанное
    дважды, остаётся на месте с названной причиной.
    """

    def __init__(self, binds):
        self.binds = binds
        self.ambiguous = []
        self.substituted = []

    def visit_Name(self, node):  # noqa: N802 — имя от ast
        exprs = self.binds.get(node.id)
        if not exprs:
            return node
        if len(exprs) > 1:
            if node.id not in self.ambiguous:
                self.ambiguous.append(node.id)
            return node
        value = exprs[0]
        if not isinstance(value, ast.expr):
            if node.id not in self.ambiguous:
                self.ambiguous.append(node.id)
            return node
        if any(isinstance(n, ast.Name) and n.id == node.id
               for n in ast.walk(value)):
            # Самоссылка: подставить значило бы развернуть имя в самого себя.
            if node.id not in self.ambiguous:
                self.ambiguous.append(node.id)
            return node
        self.substituted.append(node.id)
        return value


def _one_hop(expr: ast.AST, binds: Dict[str, List[ast.AST]]) -> Tuple[str, List[str], List[str]]:
    """ПОЯСНЕНИЕ к выражению двери: что скрывают её локальные имена.

    Вердикт оси стои́т на выражении, КАК ОНО НАПИСАНО, а не на разрешённом:
    разные двери называют одно и то же разными локальными именами, и сравнивать
    по тексту глубокое разрешение значило бы докладывать о нейминге. Ход один —
    достаточно, чтобы читатель увидел, гросс там или нет, и мало, чтобы прибор
    начал отвечать о себе.
    """
    hop = _OneHop(binds)
    try:
        out = hop.visit(ast.parse(ast.unparse(expr), mode="eval").body)
        text = _norm_expr(ast.unparse(out))
    except (SyntaxError, ValueError, RecursionError) as exc:
        return "НЕ РАЗОБРАНО: " + type(exc).__name__ + ": " + str(exc), [], []
    return text, hop.substituted, hop.ambiguous


def _reads_ready_number(expr_src: str) -> bool:
    """Выражение ЧИТАЕТ уже готовое число, а не считает его.

    Форма названа: обращение к отображению по ключу ``apy_today`` /
    ``apy_today_pct``. Передатчик формулой не является, и исключается он с
    напечатанной причиной, а не молча.
    """
    for key in (FIELD, FIELD + "_pct"):
        for form in ("'" + key + "'", '"' + key + '"'):
            if form in expr_src:
                return True
    return False


def _field_writes(tree: ast.AST) -> List[Tuple[int, ast.expr, ast.AST]]:
    """Все места, где поле ПИШЕТСЯ: ключ словаря и присваивание по индексу."""
    out: List[Tuple[int, ast.expr, ast.AST]] = []
    funcs = [n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]

    def enclosing(line: int) -> ast.AST:
        best: Optional[ast.AST] = None
        for f in funcs:
            if getattr(f, "lineno", 0) <= line <= getattr(f, "end_lineno", 0):
                if best is None or getattr(f, "lineno", 0) > getattr(best, "lineno", 0):
                    best = f
        return best if best is not None else tree

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value == FIELD:
                    line = getattr(value, "lineno", getattr(node, "lineno", 0))
                    out.append((line, value, enclosing(line)))
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if (isinstance(tgt, ast.Subscript)
                        and isinstance(tgt.slice, ast.Constant)
                        and tgt.slice.value == FIELD):
                    line = getattr(node, "lineno", 0)
                    out.append((line, node.value, enclosing(line)))
    return out


def formula_doors(root: Path) -> dict:
    """Кто пишет поле и СОВПАДАЮТ ли их выражения.

    Три исхода оси различимы: формула ОДНА · формул НЕСКОЛЬКО (каждая названа с
    файлом и строкой) · НЕ ИЗМЕРЕНО (ни одной двери не найдено, либо дверей
    меньше двух и есть неразобранные — «одна» тогда утверждение о том, чего
    прибор не видел).
    """
    out = {"axis": "дверь формулы", "doors": [], "transmitters": [],
           "unparsed": [], "scanned_files": 0}
    for sub in CODE_ROOTS:
        base = root / sub
        if not base.is_dir():
            out.update(state="unmeasured",
                       reason=("каталога исходников " + str(base) + " нет — "
                               "писателей поля искать негде"))
            return out
        for path in sorted(base.rglob("*.py")):
            rel = path.relative_to(root).as_posix()
            if "/tests/" in rel or rel.endswith("_test.py"):
                continue
            try:
                tree = ast.parse(_read_text(path))
            except SyntaxError as exc:
                out["unparsed"].append({"file": rel, "reason": "SyntaxError: " + str(exc)})
                continue
            out["scanned_files"] += 1
            for line, value, func in _field_writes(tree):
                binds = _enclosing_assignments(func, line)
                expr = _norm_expr(ast.unparse(value))
                hop, substituted, ambiguous = _one_hop(value, binds)
                row = {"file": rel, "line": line, "expr": expr,
                       "one_hop": hop, "substituted": substituted,
                       "unresolved_names": ambiguous}
                if _reads_ready_number(expr):
                    row["why"] = ("передатчик: выражение читает уже готовое число "
                                  "по ключу — формулой не является")
                    out["transmitters"].append(row)
                else:
                    out["doors"].append(row)

    distinct = sorted({d["expr"] for d in out["doors"]})
    out["distinct_formulas"] = distinct
    if not out["doors"]:
        out.update(state="unmeasured",
                   reason=("ни одной двери, пишущей поле " + FIELD + ", в "
                           + ", ".join(CODE_ROOTS) + " не найдено — формулу "
                           "взять неоткуда"))
        return out
    if len(distinct) > 1:
        out.update(state="many",
                   reason=("поле " + FIELD + " пишут " + str(len(out["doors"]))
                           + " дверей " + str(len(distinct)) + " РАЗНЫМИ "
                           "выражениями: "
                           + " · ".join(d["file"] + ":" + str(d["line"]) + " → "
                                        + d["expr"] for d in out["doors"])
                           + ". «Точной формулы Paper APY» в коде не установлено: "
                             "одно имя несёт разную арифметику"))
        return out
    if out["unparsed"]:
        out.update(state="unmeasured",
                   reason=("выражение одно, но " + str(len(out["unparsed"]))
                           + " файл(ов) НЕ РАЗОБРАН(Ы): "
                           + " · ".join(str(u.get("file")) + " "
                                        + str(u.get("reason"))
                                        for u in out["unparsed"])
                           + " — «формула одна» было бы утверждением о том, чего "
                             "прибор не видел"))
        return out
    out.update(state="single",
               reason=("поле " + FIELD + " пишет одна формула: " + distinct[0]))
    return out


def canon_formula(root: Path) -> dict:
    """Канон — выражение КАНОНИЧЕСКОЙ двери, прочитанное из НАЗВАННОГО дерева.

    Объявленная форма (``CANON_SHAPE``) сверяется с исходником: канон, ввезённый
    по имени, был бы каноном ПРОЦЕССА, а не дерева замера (класс ADR-1127), а
    канон, не сверенный с кодом, через месяц отвечает о формуле, которой в
    дереве уже нет (ADR-1138).
    """
    path = root / CANON_DOOR_REL
    out = {"axis": "канон формулы", "door": CANON_DOOR_REL,
           "declared": _norm_expr(CANON_SHAPE)}
    try:
        tree = ast.parse(_read_text(path))
    except (OSError, SyntaxError) as exc:
        out.update(state="unmeasured",
                   reason=("каноническая дверь " + str(path) + " не разобрана: "
                           + type(exc).__name__ + ": " + str(exc)))
        return out
    seen = []
    for line, value, _func in _field_writes(tree):
        expr = _norm_expr(ast.unparse(value))
        seen.append(expr)
        if expr == out["declared"]:
            out.update(state="measured", line=line, expr=expr,
                       reason=("канон сверен с исходником " + CANON_DOOR_REL + ":"
                               + str(line)))
            return out
    out.update(state="unmeasured", seen=seen,
               reason=("объявленная форма канона в " + CANON_DOOR_REL + " не "
                       "найдена; найдено: " + (" · ".join(seen) or "ничего")
                       + " — формула канонической двери изменилась, и судить по "
                         "объявлению значило бы мерить формулу, которой в дереве "
                         "уже нет"))
    return out


# ── Ось 3: ВОСПРОИЗВОДИМОСТЬ ИЗ СВОИХ ВХОДОВ ─────────────────────────────────

def _deployed(bar: dict) -> Optional[float]:
    pos = bar.get("positions")
    if not isinstance(pos, dict):
        return None
    vals = [float(v) for v in pos.values() if isinstance(v, (int, float))]
    return sum(vals) if vals else None


def _variants(bar: dict) -> Dict[str, Optional[float]]:
    """Объявленные варианты арифметики на входах ОДНОГО бара.

    Список объявлен и ПЕЧАТАЕТСЯ: он отвечает на вопрос «а не получено ли число
    другой знакомой арифметикой». «Сошлось с вариантом» для владельца НЕ лучше,
    чем «не сошлось ни с чем»: и то и другое означает, что точной формулы нет.
    """
    y = bar.get("daily_yield_usd")
    op = bar.get("open_equity")
    cl = bar.get("close_equity", bar.get("equity"))
    ret = bar.get("daily_return_pct")
    dep = _deployed(bar)
    out: Dict[str, Optional[float]] = {}
    if isinstance(y, (int, float)):
        if isinstance(op, (int, float)) and op:
            out["gross/open*365"] = float(y) * 365.0 / float(op) * 100.0
            out["gross/open*365.25"] = float(y) * 365.25 / float(op) * 100.0
        if isinstance(cl, (int, float)) and cl:
            out["gross/close*365"] = float(y) * 365.0 / float(cl) * 100.0
        if dep:
            out["gross/deployed*365"] = float(y) * 365.0 / dep * 100.0
    if isinstance(ret, (int, float)):
        out["daily_return_pct*365"] = float(ret) * 365.0
    return out


def reproduction_axis(bars: List[dict], canon: dict) -> dict:
    """Следует ли опубликованное число из СВОИХ входов каноном.

    Четыре исхода у КАЖДОГО бара различимы (инв. #17): сошлось с каноном ·
    сошлось с ДРУГИМ объявленным вариантом (вариант НАЗВАН) · не сошлось ни с
    одним (остаток НАЗВАН) · НЕ ИЗМЕРЕНО (входов в баре нет).
    """
    out = {"axis": "воспроизводимость", "judged": 0, "canon": 0,
           "other_variant": 0, "none": 0, "unmeasured_bars": 0,
           "by_variant": {}, "worst": []}
    if canon.get("state") != "measured":
        out.update(state="unmeasured",
                   reason=("канон формулы не прочитан: " + str(canon.get("reason"))
                           + " — перемерять нечем"))
        return out
    rows = []
    for bar in bars:
        published = bar.get(FIELD)
        if not isinstance(published, (int, float)):
            continue
        out["judged"] += 1
        cands = _variants(bar)
        if not cands:
            out["unmeasured_bars"] += 1
            rows.append({"date": bar.get("date"), "state": "unmeasured",
                         "reason": "в баре нет ни дохода, ни капитала — "
                                   "перемерять нечем"})
            continue
        hit = [name for name, value in cands.items()
               if value is not None and abs(round(value, 4) - float(published)) <= EPS_PP]
        row = {"date": bar.get("date"), "published": float(published),
               "provenance": bar.get("recovered_from") or bar.get("source"),
               "candidates": {k: round(v, 4) for k, v in cands.items() if v is not None}}
        if CANON_VARIANT in hit:
            out["canon"] += 1
            row["state"] = "canon"
        elif hit:
            out["other_variant"] += 1
            row["state"] = "other_variant"
            row["variant"] = hit[0]
            out["by_variant"][hit[0]] = out["by_variant"].get(hit[0], 0) + 1
        else:
            out["none"] += 1
            row["state"] = "none"
            ref = cands.get(CANON_VARIANT)
            row["residual_pp"] = (round(float(published) - ref, 4)
                                  if ref is not None else None)
        rows.append(row)
    out["rows"] = rows
    out["worst"] = sorted([r for r in rows if r.get("state") == "none"
                           and r.get("residual_pp") is not None],
                          key=lambda r: -abs(r["residual_pp"]))[:10]
    if not out["judged"]:
        out.update(state="unmeasured",
                   reason=("ни один бар трека не несёт поля " + FIELD
                           + " — перемерять нечего"))
        return out
    if out["unmeasured_bars"]:
        out.update(state="unmeasured",
                   reason=("у " + str(out["unmeasured_bars"]) + " бар(ов) из "
                           + str(out["judged"]) + " нет входов формулы — «все "
                             "сошлись» было бы утверждением о том, чего прибор "
                             "не видел"))
        return out
    if out["none"] or out["other_variant"]:
        out.update(state="diverges",
                   reason=("из " + str(out["judged"]) + " бар(ов) каноном ("
                           + CANON_VARIANT + ") воспроизводится "
                           + str(out["canon"]) + ", ДРУГИМ объявленным вариантом "
                           + str(out["other_variant"]) + " " + str(out["by_variant"])
                           + ", НИ ОДНИМ — " + str(out["none"])
                           + ". Расчёт числа, которое владелец читает как «"
                           + OWNER_SURFACE_LABEL + "», из его собственных входов "
                             "не сходится"))
        return out
    out.update(state="reproduces",
               reason=("все " + str(out["judged"]) + " бар(ов) воспроизводятся "
                       "каноном " + CANON_VARIANT))
    return out


# ── Ось 4: СВЕРКА С ПОКАЗАННОЙ АЛЛОКАЦИЕЙ ────────────────────────────────────

def allocation_axis(bars: List[dict], series: dict, claim: dict) -> dict:
    """«Несовместим с displayed allocation/APY» — вопрос владельца дословно.

    Ставка собирается из позиций САМОГО бара и НАБЛЮДЁННЫХ ставок участников
    того дня. Разрыв между ставкой на размещённом и ставкой на NAV обязан быть
    объяснён НАЗВАННЫМ членом — ценой кэша в знаменателе; необъяснённый остаток
    называется. Бар, у которого хотя бы у одной позиции ставки того дня не
    наблюдалось, идёт в НЕ ИЗМЕРЕНО: интерполировать соседний день значило бы
    выдать вычисленное за наблюдённое.
    """
    out = {"axis": "сверка с аллокацией", "judged": 0, "reconciles": 0,
           "diverges": 0, "uncovered": 0, "named": {}}
    rows = []
    for bar in bars:
        published = bar.get(FIELD)
        pos = bar.get("positions")
        day = str(bar.get("date") or "")[:10]
        nav = bar.get("close_equity", bar.get("equity"))
        if not isinstance(published, (int, float)) or not isinstance(pos, dict) \
                or not isinstance(nav, (int, float)) or not nav:
            continue
        held = {p: float(v) for p, v in pos.items()
                if isinstance(v, (int, float)) and float(v) > 0.0}
        if not held:
            continue
        rates = {p: rbbc._apy_on(series, p, day) for p in held}
        missing = sorted(p for p, r in rates.items() if r is None)
        row = {"date": day, "published": float(published)}
        if missing:
            out["uncovered"] += 1
            row.update(state="unmeasured", missing=missing,
                       missing_usd=round(sum(held[p] for p in missing), 2))
            rows.append(row)
            continue
        out["judged"] += 1
        deployed = sum(held.values())
        accrual = sum(held[p] * rates[p] for p in held)
        w_nav = accrual / float(nav)
        w_dep = accrual / deployed
        residual = round(float(published) - w_nav, 4)
        row.update(weighted_on_nav=round(w_nav, 4),
                   weighted_on_deployed=round(w_dep, 4),
                   cash_term_pp=round(w_dep - w_nav, 4),
                   deployed_usd=round(deployed, 2), nav_usd=float(nav),
                   residual_pp=residual)
        if abs(residual) <= EPS_ALLOC_PP:
            out["reconciles"] += 1
            row["state"] = "reconciles"
        else:
            out["diverges"] += 1
            row["state"] = "diverges"
        rows.append(row)
    out["rows"] = rows
    for label, day in (("последний бар", str((bars[-1] if bars else {}).get("date") or "")[:10]),
                       ("день приказа", str(claim.get("day") or ""))):
        if day:
            out["named"][label] = next((r for r in rows if r["date"] == day), None)
    if not out["judged"]:
        out.update(state="unmeasured",
                   reason=("ни одного бара с полным наблюдением ставок "
                           "участников: не покрыто " + str(out["uncovered"])
                           + " — сверять с аллокацией нечего"))
        return out
    if out["diverges"]:
        worst = max((r for r in rows if r.get("state") == "diverges"),
                    key=lambda r: abs(r["residual_pp"]))
        out.update(state="diverges",
                   reason=("из " + str(out["judged"]) + " судимых бар(ов) с "
                           "показанной аллокацией сходится "
                           + str(out["reconciles"]) + ", РАСХОДИТСЯ "
                           + str(out["diverges"]) + " (не покрыто наблюдением "
                           + str(out["uncovered"]) + "); худший — " + worst["date"]
                           + ": опубликовано " + str(worst["published"])
                           + " %, из аллокации на NAV "
                           + str(worst["weighted_on_nav"]) + " %, остаток "
                           + str(worst["residual_pp"]) + " пп, и ценой кэша ("
                           + str(worst["cash_term_pp"]) + " пп) он НЕ объясняется"))
        return out
    out.update(state="reconciles",
               reason=("все " + str(out["judged"]) + " судимых бар(ов) сходятся "
                       "с показанной аллокацией; цена кэша в знаменателе "
                       "названа у каждого (не покрыто наблюдением "
                       + str(out["uncovered"]) + ")"))
    return out


# ── Ось 0: ПОВЕРХНОСТЬ ВЛАДЕЛЬЦА ─────────────────────────────────────────────

def owner_surface_axis(root: Path) -> dict:
    """ЭТО ли поле владелец читает как «Paper APY».

    Претензия прибора проверяется, а не объявляется: читатель назван, и перестань
    он брать это поле — прибор отвечает «НЕ ИЗМЕРЕНО», а не меряет чужое число.
    """
    path = root / OWNER_SURFACE_REL
    out = {"axis": "поверхность владельца", "reader": OWNER_SURFACE_REL,
           "field": FIELD, "label": OWNER_SURFACE_LABEL}
    try:
        src = _read_text(path)
        tree = ast.parse(src)
    except (OSError, SyntaxError) as exc:
        out.update(state="unmeasured",
                   reason=("читатель поверхности владельца " + str(path)
                           + " не разобран: " + type(exc).__name__ + ": " + str(exc)))
        return out
    reads = [n for n in ast.walk(tree)
             if isinstance(n, ast.Constant) and n.value == FIELD]
    if not reads:
        out.update(state="unmeasured",
                   reason=("читатель " + OWNER_SURFACE_REL + " не упоминает поля "
                           + FIELD + " — утверждать, что владелец читает как «"
                           + OWNER_SURFACE_LABEL + "» именно его, нечем"))
        return out
    if OWNER_SURFACE_LABEL not in src:
        out.update(state="unmeasured",
                   reason=("в читателе " + OWNER_SURFACE_REL + " нет подписи «"
                           + OWNER_SURFACE_LABEL + "» — связь поля с именем "
                             "владельца взять неоткуда"))
        return out
    out.update(state="measured", reads=len(reads),
               reason=("поле " + FIELD + " читается в " + OWNER_SURFACE_REL
                       + " (" + str(len(reads)) + " упоминан.) и подписано там "
                         "именем владельца «" + OWNER_SURFACE_LABEL + "»"))
    return out


# ── Сводка ───────────────────────────────────────────────────────────────────

def census(repo_root: "str | None" = None, *,
           data_dir: "str | None" = None) -> dict:
    """Вердикт о критерии §50 по пяти осям. Три исхода различимы (инв. #17)."""
    root = Path(repo_root or _default_repo_root())
    if not root.is_dir():
        raise Unmeasured(
            "НАЗВАННОЕ дерево не читается: " + str(root) + " — молчаливый "
            "возврат к своему ответил бы о ДРУГОМ дереве")
    ddir = Path(data_dir) if data_dir else root / "data"

    card = root / ORDER_CARD_REL
    if not card.exists():
        raise Unmeasured(
            "карточки приказа нет в дереве замера: " + str(card) + " — "
            "притязание владельца (день и ставка) взять неоткуда")
    claim = order_claim(_read_text(card))

    track_path = ddir / TRACK_REL
    try:
        track = json.loads(_read_text(track_path))
    except FileNotFoundError:
        raise Unmeasured(
            "трека нет: " + str(track_path) + " — предмета проверки нет, и это "
            "НЕ «расчёт верен»") from None
    except (OSError, ValueError) as exc:
        raise Unmeasured("трек не прочитан: " + str(track_path) + ": "
                         + str(exc)) from None
    bars = track.get("daily") if isinstance(track, dict) else track
    if not isinstance(bars, list):
        raise Unmeasured(
            "трек не несёт списка баров (`daily`): " + str(track_path)
            + " — перемерять нечего")
    bars = [b for b in bars if isinstance(b, dict)]

    series_path = ddir / APY_SERIES_REL
    try:
        series = (json.loads(_read_text(series_path)) or {}).get("series") or {}
        series_state = "measured"
    except (OSError, ValueError) as exc:
        series, series_state = {}, "unmeasured: " + str(exc)

    canon = canon_formula(root)
    axes = [owner_surface_axis(root), claim_axis(claim, bars),
            formula_doors(root), reproduction_axis(bars, canon),
            allocation_axis(bars, series, claim)]

    unmeasured = [a["axis"] for a in axes if a["state"] == "unmeasured"]
    clean = {"measured", "matches", "single", "reproduces", "reconciles"}
    if unmeasured:
        verdict = "unmeasured"
    elif all(a["state"] in clean for a in axes):
        verdict = "verified"
    else:
        verdict = "not_verified"

    return {"repo_root": str(root), "data_dir": str(ddir),
            "criterion": OWNER_CRITERION, "field": FIELD,
            "canon_variant": CANON_VARIANT, "canon": canon,
            "apy_series": series_state, "bars": len(bars),
            "claim": claim, "verdict": verdict, "axes": axes,
            "unmeasured": unmeasured}


def verdict_code(report: dict) -> int:
    """Код вердикта ОТЧЁТА. Дверь заведена здесь, а не в ``main()``, намеренно.

    Живи шкала внутри ``main()`` — она была бы достижима только подпроцессом, и
    проба приёмки обязана была бы разбирать печатный вывод (он отвечает
    одинаково и на верный замер, и на сломанный прибор — ADR-333) либо завести
    ВТОРУЮ копию шкалы (ADR-220).

    0 — проверена · 1 — НЕ проверена · 2 — НЕ ИЗМЕРЕНО (включая незнакомый
    вердикт: молчать о нём нельзя).
    """
    verdict = (report or {}).get("verdict")
    if verdict == "verified":
        return 0
    if verdict == "not_verified":
        return 1
    return 2


_MARK = {"measured": "✅", "matches": "✅", "single": "✅",
         "reproduces": "✅", "reconciles": "✅",
         "diverges": "🚨", "many": "🚨", "unmeasured": "⚠️ "}


def render(report: dict) -> str:
    """Человеческий отчёт. Дерево, каталог данных и исходы осей ПЕЧАТАЮТСЯ."""
    lines = ["проверка расчёта Paper APY (дерево " + report["repo_root"]
             + ", данные " + report["data_dir"] + ")",
             "  критерий §50: «" + report["criterion"] + "»",
             "  поле владельца: " + report["field"] + " · канон варианта: "
             + report["canon_variant"],
             "  канон формулы: " + str(report["canon"].get("reason")),
             "  баров в треке: " + str(report["bars"]) + " · серия ставок: "
             + report["apy_series"]]
    for axis in report["axes"]:
        lines.append("  " + _MARK.get(axis["state"], "  ") + " " + axis["axis"]
                     + ": " + axis["state"])
        if axis.get("reason"):
            lines.append("       " + str(axis["reason"]))
    doors = report["axes"][2]
    for d in doors.get("doors") or ():
        lines.append("       дверь " + d["file"] + ":" + str(d["line"]) + " → "
                     + d["expr"])
        if d.get("one_hop") and d["one_hop"] != d["expr"]:
            lines.append("            один ход подстановки (ПОЯСНЕНИЕ, вердикт "
                         "не на нём): " + d["one_hop"]
                         + (" · имена, оставшиеся неразрешёнными: "
                            + ", ".join(d.get("unresolved_names") or ())
                            if d.get("unresolved_names") else ""))
    for d in doors.get("transmitters") or ():
        lines.append("       передатчик (исключён) " + d["file"] + ":"
                     + str(d["line"]) + " → " + d["expr"])
    rep = report["axes"][3]
    for row in rep.get("worst") or ():
        lines.append("       худший бар " + str(row["date"]) + ": опубликовано "
                     + str(row["published"]) + " %, канон даёт "
                     + str((row.get("candidates") or {}).get(report["canon_variant"]))
                     + " %, остаток " + str(row.get("residual_pp")) + " пп (провенанс "
                     + str(row.get("provenance")) + ")")
    for label, row in (report["axes"][4].get("named") or {}).items():
        if row:
            lines.append("       " + label + " " + str(row.get("date")) + ": "
                         + str(row.get("state")) + " — опубликовано "
                         + str(row.get("published")) + " %, из аллокации на NAV "
                         + str(row.get("weighted_on_nav")) + " %, на размещённом "
                         + str(row.get("weighted_on_deployed")) + " %, цена кэша "
                         + str(row.get("cash_term_pp")) + " пп")
    lines.append("ИТОГ: " + report["verdict"]
                 + (" · НЕ ИЗМЕРЕНО: " + ", ".join(report["unmeasured"])
                    if report["unmeasured"] else ""))
    lines.append("ADVISORY: прибор только ЧИТАЕТ — ни трек, ни risk-логика, ни "
                 "стоп-кран, ни аллокатор, ни landing/ им не трогаются; каким "
                 "формула быть ДОЛЖНА, он не говорит (money-path, предмет №1 "
                 "ADR-285)")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--repo-root", default=None,
                        help="дерево замера; умолчание ПЕЧАТАЕТСЯ")
    parser.add_argument("--data-dir", default=None,
                        help="каталог данных; из worktree живого data/ нет "
                             "по построению")
    parser.add_argument("--write", action="store_true",
                        help="записать машинный отчёт в " + REPORT_REL)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = args.repo_root
    if root is None:
        root = _default_repo_root()
        print("[дерево НЕ НАЗВАНО] умолчание: " + str(root), file=sys.stderr)

    try:
        report = census(root, data_dir=args.data_dir)
    except Unmeasured as exc:
        print("НЕ ИЗМЕРЕНО: " + str(exc), file=sys.stderr)
        return 2

    if args.write:
        out = Path(root) / REPORT_REL
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str),
                       encoding="utf-8")
        tmp.replace(out)
        print("отчёт записан → " + str(out), file=sys.stderr)

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str)
          if args.json else render(report))
    # Шкала ОДНА и живёт в `verdict_code`: своя копия здесь означала бы, что
    # печатный вывод и код возврата могут разойтись молча.
    return verdict_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
