"""label_behaviour_census.py — население класса «ярлык артефакта спорит с тем, что
артефакт ДЕЛАЕТ» (ADR-1196).

Зачем прибор
============
Две двери класса закрыты решениями: **ADR-1194** (запись ВЗВЕДЁННОЙ книги перестаёт
подписываться тенью — взвод стал ПОЛЕМ) и **ADR-1195** (портал владельца берёт режим
ИЗ ОБЪЯВЛЕНИЯ, а не угадывает подстрокой). **Население класса при этом НЕ ИЗМЕРЕНО, и
нулём это не считается** — ось C `release_stage_census` печатает ДВЕНАДЦАТЬ словарей,
которыми артефакты отвечают на вопрос «в каком мы режиме», а ось D того же прибора
спрашивает ярлык против поведения РОВНО у трёх записей книг. Что подписано не тем, что
делает, за пределами этих трёх — не спрашивал никто.

Карточка-заказ — `inbox-izmerit-naselenie-klassa-yarlyk-artefakt`.

Три оси замера
==============
* **A — ЯРЛЫК.** Что артефакт о себе ЗАЯВЛЯЕТ. Судится **ОБЪЯВЛЕННЫМ СЛОВАРЁМ**
  (:data:`CLAIMS_NOT_DECIDING` / :data:`CLAIMS_DECIDING` / :data:`CLAIMS_SCOPE_ONLY`)
  точным совпадением по нормализованному значению, и промах словаря — **ТРЕТИЙ ИСХОД**
  (`unmapped_label`), а не «согласен». Это дословный урок ADR-1195: там ветка
  `if word in text` читала `mode='not_live'` как REAL, потому что отвечала на вопрос
  «есть ли знакомое слово» вместо «что объявил источник». Здесь подстроки нет ни одной.

  Отдельно и намеренно: `paper` в словарь «ничего не двигал» НЕ входит. Он отвечает на
  вопрос о КАПИТАЛЕ (бумажный против реального), а не о силе вердикта: бумажная книга
  ВЗВЕДЕНА (ADR-324/328), и её вердикт РЕШАЕТ перекладку. Положить `paper` рядом с
  `SHADOW` значило бы объявить членом класса каждую честную запись бумажного трека.

* **B — ПОВЕДЕНИЕ.** Что артефактом ДЕЛАЮТ на money-path. У оси ТРИ исхода, и различие
  между первыми двумя — несущее (дословная просьба карточки-находки #1354: «читает файл»
  ≠ «вердикт решает ход»):

  - `verdict_reaches_a_decision` — money-path ЧИТАЕТ артефакт объявленной дверью чтения
    (:data:`READ_DOORS`), и прочитанное ПОТРЕБЛЯЕТСЯ (присвоено, возвращено, передано
    аргументом), то есть доезжает до решения;
  - `declared_only` — имя в модуле ЕСТЬ, но ни одной двери чтения при нём нет: так
    выглядит манифест производимого (`cycle_runner.PRODUCES`) и так выглядит ПИСАТЕЛЬ.
    Считать это «читает» — завысить население в сторону находки;
  - `not_named` — на money-path имени нет вовсе.

  Дверь ПИСЬМА (:data:`WRITE_DOORS`) спрашивается отдельно: модуль, который артефакт
  ПИШЕТ, его читателем не является.

* **C — ПРИЧИНА.** Ярлык ставит ЖИВОЙ код или артефакт просто НЕ ПЕРЕСОБРАН? Отметка
  артефакта (`generated_at`) против последнего коммита его писателя в ПОЛНОМ клоне:
  `artifact_newer_than_writer` (ярлык ставит живой код — починка нужна В КОДЕ) ·
  `writer_newer_than_artifact` (писателя уже починили, артефакт догонит сам ближайшим
  прогоном цикла) · `unmeasured`. Клон ВЫБИРАЕТСЯ по объявленному порядку и **выбор
  ПЕЧАТАЕТСЯ**: прод-клон УСЕЧЁН (`.claude/rules/deployment.md`, поправка #1031), и
  молча подставить зеркало хуже ошибки.

Что такое ЧЛЕН класса
=====================
Ярлык заявляет «я ничего не двигал» (ось A `claims_not_deciding`) И поведение говорит
«вердикт доезжает до решения» (ось B `verdict_reaches_a_decision`). Ответ отдаётся
**ВИЛКОЙ**: нижняя граница — подтверждённые члены; верхняя добавляет тех, о кого мера
споткнулась (`unmapped_label` при читающем money-path · ось B `unmeasured` при ярлыке
«не двигал» · нечитаемый артефакт поверхности). Одно число вместо вилки выдало бы
неизвестное за ноль.

Известные двери обязаны быть ВИДНЫ
==================================
:data:`KNOWN_DOORS` перечисляет артефакты, на которых класс УЖЕ пойман решением.
Прибор обязан КАЖДЫЙ из них УВИДЕТЬ на своей поверхности и напечатать по нему свой
вердикт; не увидел хоть одного ⇒ **ОТКАЗ** (код 2), потому что при такой форме его
число есть ответ о поверхности, которой он не видел.

**Поправка к прозе карточки-заказа, и она ИЗМЕРЕНА.** Карточка просит, чтобы известные
двери лежали «внутри ПРЕДМЕТА». Так нельзя: предмет — величина НЕМОНОТОННАЯ, и починка
двери ВЫВОДИТ её из предмета. Замер 2026-12-06: `allocation_rationale_balanced.json`
(артефакт, на котором ADR-1195 поймал портал) несёт сегодня `mode='paper'` и честную
записку «книга ВЗВЕДЕНА — вердикт РЕШАЕТ перекладку», то есть членом класса больше НЕ
является. Порог «известная дверь внутри предмета» краснел бы на ВЕРНОМ состоянии и
запирал бы починку — ровно класс «пол на немонотонной величине». Поэтому условие отказа
— ВИДИМОСТЬ на поверхности, а предмет печатается как замер.

Чего прибор НЕ делает
=====================
Только ЧИТАЕТ: ни одного байта в `data/`, в `landing/`, в RiskPolicy, в стоп-кран, в
аллокатор, в карточки. Ярлыки НЕ правит и правильный ярлык НЕ назначает — переподписать
запись, которую читает money-path, есть предмет №1 границы ADR-285 (решение владельца).
`spa_core/execution/` НЕ ИМПОРТИРУЕТ (инв. #6): его исходники читаются как ТЕКСТ.

Чего эта мера НЕ закрывает (названо, нулём не считается)
========================================================
* Ось B отвечает «прочитанное ПОТРЕБЛЯЕТСЯ», а не «вердикт ИЗМЕНИЛ ход»: последнее
  требует исполнения, а не разбора. Член класса — артефакт, чей ярлык обещает читателю
  трейла то, чего мера опровергнуть не может.
* Разрешение констант идёт на ОДИН хоп (имя → литерал в том же модуле либо во ввезённом
  из просмотренного набора). Имя, собранное за двумя хопами или вычисленное во время
  работы, числится вне поверхности — та же граница, что у сторожа претензии
  `injected-clock`.
* Поверхность — `data/*.json` (глубина обхода и предел размера у двери оси C). Артефакты
  вне `data/`, не-JSON и вложенные глубже этой двери НЕ спрашиваются, и это граница
  ОХВАТА, а не замер их пустоты.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from spa_core.analytics import release_stage_census as rsc
from spa_core.analytics.transaction_economics import UNMEASURED
from spa_core.utils.observation import observed

REPO_ROOT = rsc.REPO_ROOT
REPORT_REL = "data/label_behaviour_census.json"

# ─────────────────────────── ось A: ОБЪЯВЛЕННЫЙ словарь ───────────────────────
#: «Я ничего не двигал» — заявление о СИЛЕ вердикта.
CLAIMS_NOT_DECIDING: Tuple[str, ...] = (
    "shadow", "shadow_only", "advisory", "advisory_only", "advisory-only",
    "read_only", "readonly", "read_only_simulation", "diagnosis_only",
    "dry_run", "dry_run_analytical", "recommendations_only", "simulation",
    "observe_only", "inert",
)
#: «Мой вердикт решает» — обратная половина словаря; она тоже объявлена, иначе «не
#: нашли в первом списке» было бы неотличимо от «нашли во втором».
CLAIMS_DECIDING: Tuple[str, ...] = (
    "live", "real", "real_money", "armed", "binding", "auto",
    "auto_within_bands", "deciding", "enforced",
)
#: Отвечает НЕ на тот вопрос: про капитал, про сеть, про состояние — но не про силу
#: вердикта. Отдельный род нужен, чтобы такое значение не попало ни в члены, ни в
#: третий исход: оно ИЗМЕРЕНО и к классу не относится.
CLAIMS_SCOPE_ONLY: Tuple[str, ...] = (
    "paper", "paper_trading", "paper_safe", "virtual", "usdc", "mainnet",
    "ok", "files", "tight", "canary", "narrowed_by_census", "default", "none",
    "full", "degraded", "strict", "normal",
)
LABEL_KINDS: Tuple[str, ...] = ("claims_not_deciding", "claims_deciding",
                                "scope_only", "unmapped_label", "unmapped_key")

#: Ключи, которые говорят о САМОЙ записи: «чем является ЭТОТ документ».
SELF_LABEL_KEYS: Tuple[str, ...] = ("mode", "posture", "stage", "release_stage",
                                    "cio_stage", "record_mode", "verdict_mode")
#: Ключи верхнего уровня, которые говорят о СОСЕДНЕМ предмете, а не о силе вердикта
#: записи. Объявлены из МАТЕРИАЛА поверхности, а не из головы (замер 2026-12-06:
#: `execution_mode` несут 5 полей одним значением `read_only_simulation`, и оно
#: отвечает на вопрос «двигаются ли РЕАЛЬНЫЕ деньги в системе», а не «решил ли
#: что-нибудь вердикт ЭТОЙ записи»). Спутать это значило бы объявить членом класса
#: каждый честный артефакт бумажного трека — ровно та же ошибка, что положить
#: `paper` в словарь «ничего не двигал».
NEIGHBOUR_SUBJECT_KEYS: Dict[str, str] = {
    "execution_mode": "канал ИСПОЛНЕНИЯ системы (бумага против реальных денег), "
                      "а не сила вердикта этой записи",
    "diff_mode": "способ сравнения, а не сила вердикта",
}

#: Записка писателя, которой он заявляет то же самое прозой. Берётся У ПИСАТЕЛЯ через
#: ось D соседнего прибора — вторая копия строки разошлась бы молча.
ADVISORY_NOTE_MARK = rsc.ADVISORY_NOTE_MARK
NOTE_KEYS: Tuple[str, ...] = ("note", "notes", "disclaimer", "advisory_note")

# ─────────────────────────── ось B: money-path и двери ────────────────────────
#: Поверхность поведения. `spa_core/execution` читается как ТЕКСТ и НЕ импортируется.
MONEY_PATH_RELS: Tuple[str, ...] = (
    "spa_core/paper_trading", "spa_core/risk", "spa_core/governance",
    "spa_core/allocator", "spa_core/execution",
)
#: Двери ЧТЕНИЯ — по ИМЕНИ зова (`func`), а не по подстроке в строке модуля.
READ_DOORS: Tuple[str, ...] = (
    "_read_json", "read_json", "load_json", "_load_json", "safe_read_json",
    "load", "loads", "open", "read_text", "read_bytes", "_read", "read",
)
#: `open` сама по себе не отвечает, читают или пишут: отвечает её РЕЖИМ. Эти буквы
#: в режиме означают запись, и зов с ними дверью чтения НЕ является.
WRITE_MODE_LETTERS: Tuple[str, ...] = ("w", "a", "x", "+")
#: Двери ПИСЬМА. Модуль, который артефакт ПИШЕТ, его читателем не является.
WRITE_DOORS: Tuple[str, ...] = (
    "atomic_save", "atomic_write", "dump", "write_text", "write_bytes",
    "_write_json", "write_json", "save",
)
BEHAVIOUR_KINDS: Tuple[str, ...] = ("verdict_reaches_a_decision", "declared_only",
                                    "not_named", UNMEASURED)

# ─────────────────────────── ось C: причина ───────────────────────────────────
CAUSE_KINDS: Tuple[str, ...] = ("artifact_newer_than_writer",
                                "writer_newer_than_artifact", UNMEASURED)
#: Порядок ОБЪЯВЛЕН, выбор ПЕЧАТАЕТСЯ (поправка #1031: прод-клон усечён).
LINEAGE_CANDIDATES: Tuple[str, ...] = (
    "/Users/yuriikulieshov/Documents/SPA_mirror", REPO_ROOT,
)

# ─────────────────────────── известные двери класса ───────────────────────────
#: Артефакты, на которых класс УЖЕ пойман РЕШЕНИЕМ. Прибор обязан КАЖДЫЙ увидеть.
KNOWN_DOORS: Tuple[Dict[str, str], ...] = (
    {"adr": "ADR-1194", "artifact": "allocation_rationale.json",
     "what": "запись ВЗВЕДЁННОЙ книги подписывалась тенью: вердикт РЕШАЕТ перекладку, "
             "а mode='SHADOW' и записка «no position was changed by it»"},
    {"adr": "ADR-1195", "artifact": "allocation_rationale_balanced.json",
     "what": "портал владельца выводил режим ЭТОЙ записи подстрокой: mode='not_live' "
             "давало владельцу REAL $100,000 при real_capital_proven=True"},
)


class Refused(Exception):
    """Прибор отказывается отвечать: его число было бы ответом о чужой поверхности."""


# ══════════════════════════ ось A ═════════════════════════════════════════════

def _normalise(value: Any) -> str:
    return str(value).strip().strip("'\"").lower().replace("-", "_").replace(" ", "_")


def classify_label(value: Any, key: str = "mode") -> Tuple[str, str]:
    """Род ярлыка: СНАЧАЛА роль КЛЮЧА, потом ОБЪЯВЛЕННЫЙ словарь значения.

    Возвращает ``(род, улика)``. Подстрок нет ни одной: и ключ, и значение судятся
    точным совпадением по объявленному перечню.

    **Порядок звеньев несущий, и он стоил замера.** Первая редакция спрашивала ТОЛЬКО
    значение — и объявила членами класса `current_positions.json`, `equity_curve_daily.json`,
    `adapter_orchestrator_status.json`, `paper_trading_status.json`, потому что все четыре
    несут `execution_mode='read_only_simulation'`. Ярлык там ЧЕСТЕН: он говорит «реальные
    деньги не двигаются», а не «вердикт этой записи ничего не решил». Четыре находки из
    пяти были дефектом МЕРЫ, и ошибалась она в сторону НАХОДКИ — то есть звала правку
    ВЕРНОГО кода.

    Три роли ключа: о САМОЙ записи · о СОСЕДНЕМ предмете · НЕ ИЗМЕРЕНО (ключа нет ни в
    одном перечне — третий исход, а не «согласен»). Ключ с ТОЧКОЙ описывает своё
    вложенное поддерево (`capital.mode` — режим капитала, `policy.mode` — режим
    политики), а не артефакт целиком: о силе вердикта записи говорит только ключ
    ВЕРХНЕГО уровня.
    """
    if "." in str(key):
        prefix = str(key).rsplit(".", 1)[0]
        return "scope_only", (f"ключ {key!r} описывает поддерево {prefix!r}, а не "
                              "артефакт целиком — о силе вердикта он не говорит")
    if str(key) in NEIGHBOUR_SUBJECT_KEYS:
        return "scope_only", (f"ключ {key!r} отвечает о другом: "
                              f"{NEIGHBOUR_SUBJECT_KEYS[str(key)]}")
    if str(key) not in SELF_LABEL_KEYS:
        return "unmapped_key", (f"ключа {key!r} нет ни в одном объявленном перечне — "
                                "НЕ ИЗМЕРЕНО, о чём вообще это заявление")
    norm = _normalise(value)
    if norm in CLAIMS_NOT_DECIDING:
        return "claims_not_deciding", f"объявлено {norm!r} — заявление «ничего не двигал»"
    if norm in CLAIMS_DECIDING:
        return "claims_deciding", f"объявлено {norm!r} — заявление «вердикт решает»"
    if norm in CLAIMS_SCOPE_ONLY:
        return "scope_only", (f"объявлено {norm!r} — отвечает не о силе вердикта "
                              "(капитал/сеть/состояние)")
    return "unmapped_label", (f"значения {norm!r} нет ни в одном объявленном словаре — "
                              "НЕ ИЗМЕРЕНО, чем себя называет артефакт")


def note_claims_not_deciding(doc: Any) -> Optional[str]:
    """Заявил ли писатель «ничего не двигал» ПРОЗОЙ записки. ``None`` — записки нет."""
    for key in NOTE_KEYS:
        note = observed(doc, key, kind=str)
        if note is None:
            continue
        if ADVISORY_NOTE_MARK in note:
            return f"записка {key!r} несёт «{ADVISORY_NOTE_MARK}»"
    return None


# ══════════════════════════ ось B ═════════════════════════════════════════════

def _module_constants(tree: ast.AST) -> Dict[str, str]:
    """``NAME = "литерал"`` модуля — один хоп разрешения имени (урок #1351: дверь,
    спрятанная в КОНСТАНТУ, невидима переписи, которая смотрит только на литералы)."""
    out: Dict[str, str] = {}
    for node in getattr(tree, "body", []):
        target = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, ast.AnnAssign):
            target = node.target
        if not isinstance(target, ast.Name):
            continue
        value = getattr(node, "value", None)
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            out[target.id] = value.value
    return out


def _template_of(node: ast.AST) -> Optional[str]:
    """Шаблон имени как РЕГУЛЯРКА, если узел собирает строку из литералов и дыр.

    Вопрос, который этим задаётся, — «МОГ ли ЭТОТ шаблон произвести ЭТО имя», то есть
    вопрос о ПРОИЗВОДСТВЕ, а не о присутствии слова. Вернёт ``None``, если литеральной
    части нет вовсе: шаблон без литералов подошёл бы к любому имени.
    """
    import re as _re
    parts: List[str] = []
    literal_chars = 0
    if isinstance(node, ast.JoinedStr):
        for piece in node.values:
            if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
                parts.append(_re.escape(piece.value))
                literal_chars += len(piece.value)
            else:
                parts.append(".+")
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        for side in (node.left, node.right):
            if isinstance(side, ast.Constant) and isinstance(side.value, str):
                parts.append(_re.escape(side.value))
                literal_chars += len(side.value)
            else:
                parts.append(".+")
    else:
        return None
    return "".join(parts) if literal_chars else None


def _name_producers(tree: ast.AST, consts: Dict[str, str]) -> Dict[str, Tuple[List[str], List[str]]]:
    """Функции модуля, ВОЗВРАЩАЮЩИЕ имя файла: ``имя функции → (литералы, шаблоны)``.

    Третья форма того же урока. Писатель записи решения зовёт::

        atomic_save(doc, str(Path(data_dir) / _rationale_filename(_bid)))

    — имя производит ФУНКЦИЯ, и ни литерала, ни константы в аргументах нет. Спросить
    тут надо то же, что спрашивает ADR-1127/1174: **дверь ПРОИЗВОДИТЕЛЯ**, а не копию
    его правила. Возвраты и есть его дверь: `return RATIONALE_FILENAME` отдаёт литерал,
    `return f"allocation_rationale_{bid}.json"` — шаблон.

    Хоп РОВНО один: производитель, который сам зовёт другого производителя, остаётся
    вне поверхности, и это НАЗВАНО в шапке модуля, а не подменено нулём.
    """
    out: Dict[str, Tuple[List[str], List[str]]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        lits: List[str] = []
        tpls: List[str] = []
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Return) or sub.value is None:
                continue
            value = sub.value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                lits.append(value.value)
            elif isinstance(value, ast.Name) and value.id in consts:
                lits.append(consts[value.id])
            else:
                tpl = _template_of(value)
                if tpl:
                    tpls.append(tpl)
        if lits or tpls:
            out[node.name] = (lits, tpls)
    return out


def _names_in(node: ast.AST, consts: Dict[str, str],
              producers: Optional[Dict[str, Tuple[List[str], List[str]]]] = None
              ) -> Tuple[List[str], List[str]]:
    """``(литералы, шаблоны)`` под узлом: строки прямо, константы и возвраты
    функций-производителей имени — одним хопом."""
    literals: List[str] = []
    templates: List[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            literals.append(sub.value)
        elif isinstance(sub, ast.Name) and sub.id in consts:
            literals.append(consts[sub.id])
        elif isinstance(sub, ast.Attribute) and sub.attr in consts:
            literals.append(consts[sub.attr])
        if producers and isinstance(sub, ast.Call):
            made = producers.get(_func_name(sub))
            if made:
                literals.extend(made[0])
                templates.extend(made[1])
        tpl = _template_of(sub)
        if tpl:
            templates.append(tpl)
    return literals, templates


def _mentions(basename: str, literals: Iterable[str], templates: Iterable[str]) -> Optional[str]:
    """Называет ли набор имён ЭТОТ артефакт. Улика или ``None``."""
    import re as _re
    for lit in literals:
        tail = lit.rsplit("/", 1)[-1]
        if lit == basename or tail == basename:
            return f"литерал {lit!r}"
    for tpl in templates:
        if _re.fullmatch(tpl, basename):
            return f"шаблон /{tpl}/ ПРОИЗВОДИТ это имя"
    return None


def _func_name(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _consumed_calls(tree: ast.AST) -> set:
    """Зовы, чей РЕЗУЛЬТАТ потребляется (не оператор-выражение сам по себе).

    Чтение, результат которого выброшен, до решения не доезжает ничем.
    """
    discarded = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            discarded.add(id(node.value))
    return discarded


def _local_aliases(scope: ast.AST, consts: Dict[str, str],
                   producers: Optional[Dict[str, Tuple[List[str], List[str]]]] = None
                   ) -> Dict[str, str]:
    """``local = <выражение с литералом>`` внутри ОДНОЙ области — второй хоп имени.

    Нужен не для красоты. Писатель записи решения собирает путь так::

        path = Path(data_dir) / RATIONALE_FILENAME
        atomic_save(doc, str(path))

    — и в аргументах самого `atomic_save` литерала НЕТ ни одного. Первая редакция
    прибора поэтому не нашла писателя НИ У ОДНОГО артефакта, и ось ПРИЧИНЫ честно
    отвечала `unmeasured` у всех 33. Это та же форма, что урок #1351 («дверь,
    спрятанная в КОНСТАНТУ, невидима переписи»), только константа здесь ЛОКАЛЬНАЯ.

    Хоп РОВНО один и область РОВНО своя: карта собирается на каждую функцию отдельно,
    а не на модуль целиком. Общая карта модуля склеила бы одноимённые локальные
    переменные РАЗНЫХ функций и ошибалась бы в сторону НАХОДКИ.
    """
    out: Dict[str, str] = {}
    for node in ast.walk(scope):
        target = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            target = node.target
        if not isinstance(target, ast.Name):
            continue
        value = getattr(node, "value", None)
        if value is None:
            continue
        lits, _tpls = _names_in(value, consts, producers)
        for lit in lits:
            if lit.endswith(".json") or lit.endswith(".jsonl"):
                out[target.id] = lit
                break
    return out


def _opens_for_writing(func_name: str, call: ast.Call) -> bool:
    """`open(path, "w")` дверью ЧТЕНИЯ не является, и спрашивается это у РЕЖИМА.

    Нужно затем, чтобы вычитание модулей-ПИСАТЕЛЕЙ из читателей стало ненужным.
    Прежняя редакция вычитала писателя целиком — и это ошибалось в сторону
    «ЧИСТО»: модуль, который артефакт и пишет, и читает обратно, выпадал из
    читателей МОЛЧА, то есть население класса занижалось. Мутация «писатель
    зачитывается читателем» ВЫЖИЛА на первом прогоне именно потому, что
    различающей сцены у этого решения не было ни одной — а когда сцену написали,
    выяснилось, что решение было неверным. Выжившую мутацию записывают и
    РАЗБИРАЮТ, а не замазывают.
    """
    if func_name != "open":
        return False
    mode: Optional[str] = None
    if len(call.args) >= 2 and isinstance(call.args[1], ast.Constant):
        value = call.args[1].value
        mode = value if isinstance(value, str) else None
    for kw in call.keywords:
        if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
            value = kw.value.value
            mode = value if isinstance(value, str) else None
    if mode is None:
        return False
    return any(letter in mode for letter in WRITE_MODE_LETTERS)


def _calls_in_scope(scope: ast.AST, consts: Dict[str, str], discarded: set,
                    reads: List, writes: List,
                    producers: Optional[Dict[str, Tuple[List[str], List[str]]]] = None
                    ) -> None:
    """Зовы ЭТОЙ области с её собственной картой локальных имён."""
    aliases = dict(consts)
    aliases.update(_local_aliases(scope, consts, producers))
    body = getattr(scope, "body", [])
    inner = [n for n in ast.walk(scope)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n is not scope]
    inner_ids = {id(n) for n in inner}

    def _owned(node: ast.AST) -> bool:
        """Зов принадлежит ЭТОЙ области, а не вложенной функции."""
        for fn in inner:
            for sub in ast.walk(fn):
                if sub is node:
                    return False
        return True

    for node in ast.walk(scope):
        if not isinstance(node, ast.Call):
            continue
        if inner_ids and not _owned(node):
            continue
        name = _func_name(node)
        args_nodes: List[Any] = list(node.args) + [kw.value for kw in node.keywords]
        if not args_nodes:
            continue
        lits: List[str] = []
        tpls: List[str] = []
        for a in args_nodes:
            l, t = _names_in(a, aliases, producers)
            lits.extend(l)
            tpls.extend(t)
        if name in WRITE_DOORS:
            writes.append((lits, tpls))
        if (name in READ_DOORS and id(node) not in discarded
                and not _opens_for_writing(name, node)):
            reads.append((lits, tpls, name))
    for fn in inner:
        _calls_in_scope(fn, consts, discarded, reads, writes, producers)


def scan_money_path(root: str) -> Dict[str, Any]:
    """Поверхность поведения: что КАЖДЫЙ модуль money-path делает с КАЖДЫМ именем.

    Разбор по AST, не исполнением: исполнять money-path, чтобы узнать, что он читает,
    прибор не вправе (инв. #6 и просто здравый смысл).
    """
    base = Path(root)
    modules: Dict[str, Dict[str, Any]] = {}
    unparsed: List[Dict[str, str]] = []
    dirs_absent: List[str] = []
    for rel in MONEY_PATH_RELS:
        d = base / rel
        if not d.is_dir():
            dirs_absent.append(rel)
            continue
        for path in sorted(d.rglob("*.py")):
            mrel = str(path.relative_to(base))
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, ValueError) as exc:
                unparsed.append({"module": mrel, "reason": f"{type(exc).__name__}: {exc}"})
                continue
            consts = _module_constants(tree)
            discarded = _consumed_calls(tree)
            reads: List[Tuple[List[str], List[str], str]] = []
            writes: List[Tuple[List[str], List[str]]] = []
            producers = _name_producers(tree, consts)
            everything: Tuple[List[str], List[str]] = _names_in(tree, consts, producers)
            _calls_in_scope(tree, consts, discarded, reads, writes, producers)
            modules[mrel] = {"reads": reads, "writes": writes, "all": everything}
    return {"modules": modules, "unparsed": unparsed, "dirs_absent": dirs_absent,
            "root": str(base)}


def behaviour_of(basename: str, surface: Dict[str, Any]) -> Dict[str, Any]:
    """Что money-path делает с артефактом ``basename``. Три исхода + улики."""
    if surface["unparsed"] and not surface["modules"]:
        return {"kind": UNMEASURED, "reason": "ни один модуль money-path не разобран",
                "readers": [], "writers": [], "mentions": []}
    readers: List[Dict[str, str]] = []
    writers: List[Dict[str, str]] = []
    mentions: List[Dict[str, str]] = []
    for mrel, info in surface["modules"].items():
        lits, tpls = info["all"]
        seen = _mentions(basename, lits, tpls)
        if not seen:
            continue
        mentions.append({"module": mrel, "evidence": seen})
        for lits_w, tpls_w in info["writes"]:
            ev = _mentions(basename, lits_w, tpls_w)
            if ev:
                writers.append({"module": mrel, "evidence": ev})
                break
        for lits_r, tpls_r, door in info["reads"]:
            ev = _mentions(basename, lits_r, tpls_r)
            if ev:
                readers.append({"module": mrel, "door": door, "evidence": ev})
                break
    # Вычитания модулей-писателей здесь НЕТ намеренно (см. `_opens_for_writing`):
    # «я этот файл пишу» не означает «я его не читаю», а вычитание ошибалось бы в
    # сторону ЧИСТО. Писателя от читателя отделяет наличие двери ЧТЕНИЯ, и только оно.
    real_readers = list(readers)
    if real_readers:
        return {"kind": "verdict_reaches_a_decision", "readers": real_readers,
                "writers": writers, "mentions": mentions,
                "reason": "; ".join(f"{r['module']} ← {r['door']}({r['evidence']})"
                                    for r in real_readers)}
    if mentions:
        why = ("имя на money-path есть, но ни одной двери ЧТЕНИЯ при нём нет"
               if not writers else
               "имя на money-path есть только у ПИСАТЕЛЯ и/или в манифесте производимого")
        return {"kind": "declared_only", "readers": [], "writers": writers,
                "mentions": mentions, "reason": why}
    return {"kind": "not_named", "readers": [], "writers": writers, "mentions": [],
            "reason": "на money-path имени нет вовсе"}


# ══════════════════════════ ось C ═════════════════════════════════════════════

def _git_last_commit(repo: Path, rel: str) -> Tuple[Optional[str], Optional[str]]:
    try:
        out = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%cI", "--", rel],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"git не ответил: {type(exc).__name__}: {exc}"
    if out.returncode != 0:
        return None, f"git код {out.returncode}: {out.stderr.strip()[:120]}"
    stamp = out.stdout.strip()
    return (stamp or None), (None if stamp else f"истории пути {rel} в клоне нет")


def _parse_stamp(raw: Optional[str]) -> Optional[dt.datetime]:
    if not raw:
        return None
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        moment = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=dt.timezone.utc)


def cause_of(doc: Any, behaviour: Dict[str, Any], lineage: Dict[str, Any]) -> Dict[str, Any]:
    """Ярлык ставит ЖИВОЙ код или артефакт просто не пересобран."""
    if lineage.get("repo") is None:
        return {"kind": UNMEASURED, "reason": lineage.get("reason", "клон не выбран")}
    artifact_at = _parse_stamp(observed(doc, "generated_at", kind=str))
    if artifact_at is None:
        return {"kind": UNMEASURED, "reason": "у артефакта нет разбираемого generated_at"}
    candidates = [w["module"] for w in behaviour.get("writers", [])]
    if not candidates:
        return {"kind": UNMEASURED,
                "reason": "писатель на money-path не найден — сравнивать отметку не с чем"}
    repo = Path(lineage["repo"])
    newest: Optional[dt.datetime] = None
    newest_mod: Optional[str] = None
    reasons: List[str] = []
    for mrel in candidates:
        stamp, why = _git_last_commit(repo, mrel)
        if why:
            reasons.append(f"{mrel}: {why}")
            continue
        moment = _parse_stamp(stamp)
        if moment is None:
            reasons.append(f"{mrel}: отметка {stamp!r} не разобрана")
            continue
        if newest is None or moment > newest:
            newest, newest_mod = moment, mrel
    if newest is None:
        return {"kind": UNMEASURED,
                "reason": "ни у одного писателя отметки не снято: " + "; ".join(reasons)}
    kind = ("artifact_newer_than_writer" if artifact_at > newest
            else "writer_newer_than_artifact")
    detail = (f"артефакт {artifact_at.isoformat()} против писателя {newest_mod} "
              f"{newest.isoformat()}")
    if kind == "artifact_newer_than_writer":
        detail += " — ярлык ставит ЖИВОЙ код, починка нужна В КОДЕ"
    else:
        detail += " — писателя уже починили, артефакт догонит прогоном цикла"
    return {"kind": kind, "reason": detail, "writer": newest_mod,
            "artifact_at": artifact_at.isoformat(), "writer_at": newest.isoformat()}


def pick_lineage(candidates: Sequence[str]) -> Dict[str, Any]:
    """ПОЛНЫЙ клон по объявленному порядку; выбор и отвергнутые ПЕЧАТАЮТСЯ."""
    from spa_core.monitoring import acceptance_tree_lineage as atl
    try:
        repo, rejected = atl.pick_lineage_repo(list(candidates))
    except Exception as exc:  # noqa: BLE001 — «нечем ответить» ≠ «ответ нулевой»
        return {"repo": None, "rejected": [], "reason": f"{type(exc).__name__}: {exc}"}
    return {"repo": str(repo), "rejected": rejected,
            "reason": f"выбран ПОЛНЫЙ клон {repo}"}


# ══════════════════════════ свод ══════════════════════════════════════════════

def run(root: str = REPO_ROOT, data_dir: Optional[str] = None,
        lineage_candidates: Sequence[str] = LINEAGE_CANDIDATES,
        now: Optional[dt.datetime] = None,
        known_doors: Sequence[Dict[str, str]] = KNOWN_DOORS) -> Dict[str, Any]:
    """Замер населения класса. Отказ прибора поднимает :class:`Refused`.

    ``known_doors`` — перечень известных дверей, ВИДИМОСТЬ которых обязательна. Вход
    существует ровно для ОДНОГО случая: одноразовая сцена, в которой артефактов
    проекта нет ПО ПОСТРОЕНИЮ, и требовать их там значило бы требовать невозможного
    (первая редакция так и отказала на сцене читателя). **Сколько дверей спрошено,
    ПЕЧАТАЕТСЯ** (`known_doors_asked`): «вопрос не задан» и «вопрос задан и ответ
    есть» обязаны быть различимы у читателя отчёта (инв. #17). Ослабить проверку с
    КОМАНДНОЙ СТРОКИ нельзя — флага у неё нет намеренно, CLI всегда идёт умолчанием.
    """
    data = data_dir or str(Path(root) / "data")
    scan = rsc.declaration_fields(data)
    doc_out: Dict[str, Any] = {
        "generated_at": (now or dt.datetime.now(dt.timezone.utc)).isoformat(),
        "adr": "ADR-1196", "applied": False,
        "coverage": {
            "surface": "data/*.json, дверь spa_core.analytics.release_stage_census."
                       "declaration_fields (та же, что ось C §40)",
            "money_path": list(MONEY_PATH_RELS),
            "data_dir": data, "repo_root": root,
            "label_hop": "константа модуля — ОДИН хоп; второй хоп НЕ ИЗМЕРЕН",
        },
        "label_kinds": list(LABEL_KINDS), "behaviour_kinds": list(BEHAVIOUR_KINDS),
        "cause_kinds": list(CAUSE_KINDS),
    }
    if scan["kind"] == UNMEASURED:
        raise Refused(f"поверхность не снята: {scan['reason']}")

    surface = scan_money_path(root)
    doc_out["coverage"]["money_path_modules"] = len(surface["modules"])
    doc_out["coverage"]["money_path_unparsed"] = surface["unparsed"]
    doc_out["coverage"]["money_path_dirs_absent"] = surface["dirs_absent"]
    doc_out["coverage"]["artifacts_scanned"] = scan["files"]
    doc_out["coverage"]["artifacts_unread"] = scan["files_unread"]
    doc_out["coverage"]["artifacts_too_big"] = scan["files_too_big"]
    lineage = pick_lineage(lineage_candidates)
    doc_out["lineage"] = lineage

    # Один артефакт может нести НЕСКОЛЬКО полей режима: род берётся по ХУДШЕМУ
    # (заявление «не двигал» сильнее прочих), а все поля печатаются.
    by_file: Dict[str, List[Dict[str, Any]]] = {}
    for field in scan["fields"]:
        by_file.setdefault(field["file"], []).append(field)

    rows: List[Dict[str, Any]] = []
    for fname in sorted(by_file):
        fields = by_file[fname]
        labels = []
        for f in fields:
            kind, why = classify_label(f["value"], f["key"])
            labels.append({"key": f["key"], "value": f["value"], "kind": kind,
                           "evidence": why})
        doc, why = rsc._read_json(Path(data) / fname)
        note_mark = None if doc is None else note_claims_not_deciding(doc)
        order = {"claims_not_deciding": 0, "unmapped_label": 1, "unmapped_key": 2,
                 "claims_deciding": 3, "scope_only": 4}
        worst = min(labels, key=lambda l: order[l["kind"]])
        label_kind = worst["kind"]
        label_ev = worst["evidence"]
        if note_mark and label_kind != "claims_not_deciding":
            label_kind, label_ev = "claims_not_deciding", note_mark + " (ПРОЗОЙ записки)"
        behaviour = behaviour_of(fname, surface)
        cause = ({"kind": UNMEASURED, "reason": f"артефакт не прочитан: {why}"}
                 if doc is None else cause_of(doc, behaviour, lineage))
        rows.append({"artifact": fname, "label_kind": label_kind,
                     "label_evidence": label_ev, "labels": labels,
                     "note_mark": note_mark,
                     "behaviour_kind": behaviour["kind"],
                     "behaviour_reason": behaviour["reason"],
                     "readers": behaviour["readers"], "writers": behaviour["writers"],
                     "cause_kind": cause["kind"], "cause_reason": cause["reason"]})

    members = [r for r in rows if r["label_kind"] == "claims_not_deciding"
               and r["behaviour_kind"] == "verdict_reaches_a_decision"]
    doubt = [r for r in rows
             if (r["label_kind"] in ("unmapped_label", "unmapped_key")
                 and r["behaviour_kind"] == "verdict_reaches_a_decision")
             or (r["label_kind"] == "claims_not_deciding"
                 and r["behaviour_kind"] == UNMEASURED)]
    doc_out["rows"] = rows
    doc_out["counts"] = {
        "artifacts_with_a_label": len(rows),
        "by_label": {k: sum(1 for r in rows if r["label_kind"] == k) for k in LABEL_KINDS},
        "by_behaviour": {k: sum(1 for r in rows if r["behaviour_kind"] == k)
                         for k in BEHAVIOUR_KINDS},
        "by_cause": {k: sum(1 for r in rows if r["cause_kind"] == k) for k in CAUSE_KINDS},
    }
    doc_out["members"] = [r["artifact"] for r in members]
    doc_out["doubt"] = [{"artifact": r["artifact"], "why": r["behaviour_reason"]
                         if r["behaviour_kind"] == UNMEASURED else r["label_evidence"]}
                        for r in doubt]
    doc_out["population"] = {"lower": len(members), "upper": len(members) + len(doubt)}

    # ── известные двери обязаны быть ВИДНЫ прибору ────────────────────────────
    seen_names = {r["artifact"] for r in rows}
    known: List[Dict[str, Any]] = []
    blind: List[str] = []
    doc_out["known_doors_asked"] = len(known_doors)
    doc_out["known_doors_declared"] = len(KNOWN_DOORS)
    absent_here: List[str] = []
    for door in known_doors:
        name = door["artifact"]
        row = next((r for r in rows if r["artifact"] == name), None)
        if row is None:
            # ДВА РАЗНЫХ состояния, и путать их нельзя (инв. #17). Артефакт ЛЕЖИТ в
            # каталоге, а ярлыка у него прибор не нашёл — это СЛЕПОТА прибора, и она
            # обязана быть отказом. Артефакта в каталоге НЕТ ВОВСЕ — это ответ о
            # КАТАЛОГЕ, а не о приборе: из worktree живого `data/` нет по построению,
            # и git-канон `data/` ЗАМОРОЖЕН. Первая редакция объявляла отказ в обоих
            # случаях, то есть докладывала «критерий не выполнен» о замере, которому
            # просто дали не тот каталог.
            if (Path(data) / name).exists():
                blind.append(f"{door['adr']} / {name}: артефакт в каталоге ЛЕЖИТ, а "
                             f"ярлыка прибор у него не нашёл — слепота поверхности "
                             f"(видно {len(seen_names)} артефактов с ярлыком)")
            else:
                absent_here.append(
                    f"{door['adr']} / {name}: артефакта нет в {data} — вопрос о "
                    "видимости двери НЕ ИЗМЕРЕН (живого `data/` из worktree нет по "
                    "построению, а git-канон `data/` заморожен)")
            continue
        known.append({"adr": door["adr"], "artifact": name, "what": door["what"],
                      "is_member": row["artifact"] in doc_out["members"],
                      "label_kind": row["label_kind"],
                      "behaviour_kind": row["behaviour_kind"],
                      "cause_kind": row["cause_kind"],
                      "verdict": (f"ЧЛЕН: {row['label_evidence']}; {row['behaviour_reason']}"
                                  if row["artifact"] in doc_out["members"]
                                  else f"НЕ ЧЛЕН: ярлык {row['label_kind']}, "
                                       f"поведение {row['behaviour_kind']} — "
                                       f"{row['behaviour_reason']}")})
    doc_out["known_doors"] = known
    doc_out["known_doors_unmeasured"] = absent_here
    if blind:
        raise Refused("известная дверь класса прибору НЕ ВИДНА, и тогда его число есть "
                      "ответ о поверхности, которой он не видел: " + " · ".join(blind))
    return doc_out


# ══════════════════════════ печать и CLI ══════════════════════════════════════

def _print(doc: Dict[str, Any]) -> None:
    cov = doc["coverage"]
    pop = doc["population"]
    print(f"Население класса «ярлык артефакта спорит с тем, что артефакт ДЕЛАЕТ» "
          f"(ADR-1196, замер {doc['generated_at']}):")
    print(f"  ОХВАТ: {cov['artifacts_scanned']} артефакт(ов) {cov['data_dir']} · "
          f"с ярлыком режима {doc['counts']['artifacts_with_a_label']} · "
          f"money-path {cov['money_path_modules']} модул(ь/я/ей) в "
          f"{len(cov['money_path'])} каталог(е/ах) дерева {cov['repo_root']}")
    print(f"  клон родословной: {doc['lineage']['reason']}"
          + (f" (отвергнуты: {len(doc['lineage']['rejected'])})"
             if doc["lineage"].get("rejected") else ""))
    print(f"  ПРЕДМЕТ (вилка): НЕ МЕНЬШЕ {pop['lower']} и НЕ БОЛЬШЕ {pop['upper']} — "
          "одно число выдало бы неизвестное за ноль")
    print(f"  ярлыки: {doc['counts']['by_label']}")
    print(f"  поведение: {doc['counts']['by_behaviour']}")
    print(f"  причина: {doc['counts']['by_cause']}")
    for row in doc["rows"]:
        if row["artifact"] in doc["members"]:
            print(f"  🚨 ЧЛЕН  {row['artifact']}: {row['label_evidence']}")
            print(f"           поведение: {row['behaviour_reason']}")
            print(f"           причина: {row['cause_kind']} — {row['cause_reason']}")
    for d in doc["doubt"]:
        print(f"  ❓ ВИЛКА  {d['artifact']}: {d['why']}")
    for why in doc.get("known_doors_unmeasured") or []:
        print(f"  [НЕ ИЗМЕРЕНО] {why}")
    asked = doc.get("known_doors_asked")
    declared = doc.get("known_doors_declared")
    if asked != declared:
        print(f"  [НЕ ИЗМЕРЕНО] вопрос о видимости известных дверей задан про {asked} "
              f"из {declared} — это НЕ «двери на месте»")
    for k in doc["known_doors"]:
        print(f"  🔎 известная дверь {k['adr']} / {k['artifact']}: {k['verdict']}")
    unread = doc["coverage"]["artifacts_unread"]
    unparsed = doc["coverage"]["money_path_unparsed"]
    if unread:
        print(f"  [НЕ ИЗМЕРЕНО] артефактов не прочитано: {len(unread)} — {unread[:5]}")
    if unparsed:
        print(f"  [НЕ ИЗМЕРЕНО] модулей money-path не разобрано: {len(unparsed)}")
    print("  ADVISORY: прибор только ЧИТАЕТ — ни ярлыка, ни data/, ни RiskPolicy, ни "
          "стоп-крана, ни карточек он не трогает; переподписать запись money-path — "
          "предмет №1 границы ADR-285")


def parse_now(raw: Optional[str]) -> Tuple[Optional[dt.datetime], Optional[str]]:
    if raw is None:
        return None, None
    moment = _parse_stamp(raw)
    if moment is None:
        return None, f"--now {raw!r} не разобран как ISO-8601"
    return moment, None


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=REPO_ROOT,
                    help="дерево КОДА, у которого спрашивается money-path")
    ap.add_argument("--data-dir", default=None,
                    help="каталог артефактов (из worktree живого data/ нет по построению)")
    ap.add_argument("--lineage-repo", action="append", default=None,
                    help="клон для оси ПРИЧИНЫ; порядок объявлен, выбор печатается")
    ap.add_argument("--now", default=None, help="якорь момента (ISO-8601)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(list(argv) if argv is not None else None)
    now, why = parse_now(args.now)
    if why:
        print(f"НЕ ИЗМЕРЕНО: {why}")
        return 2
    try:
        doc = run(root=args.repo_root, data_dir=args.data_dir,
                  lineage_candidates=tuple(args.lineage_repo or LINEAGE_CANDIDATES),
                  now=now)
    except Refused as exc:
        print(f"ОТКАЗ (НЕ ИЗМЕРЕНО): {exc}")
        return 2
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    else:
        _print(doc)
    return 1 if (doc["population"]["lower"] or doc["population"]["upper"]) else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
