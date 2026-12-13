#!/usr/bin/env python3
"""Схлопнуть вилку ADR-1245 ЗАМЕРОМ: РАЗЛИЧАЕТ ли проба дверь доставки.

Перепись ADR-1245 (`scripts/delivery_door_probe_census.py`) отвечает на вопрос
«называет ли дверь хоть одна зарегистрированная проба» и у двери, которой не
называет НИ ОДНА, честно останавливается на ВИЛКЕ: путь ``main()`` поднимают
несколько проб, и РАЗЛИЧАЮТ ли они эту дверь — «отвечает только мутация, и
прибор её НЕ ДЕЛАЕТ». Замер 2026-12-11 на вершине ``a1a3c1e65``: дверей 13,
названо пробой 8, вилка предмета **0…5**.

Этот прибор делает ровно ту мутацию и вилку схлопывает. Он НЕ заменяет перепись
и не спорит с ней: перечень дверей и перечень поднимающих проб он берёт
ЕДИНСТВЕННОЙ дверью — ``delivery_door_probe_census.census`` — и своей копии не
имеет ни одной. Разойдись они, прибор мерил бы дверь, которой перепись не
видит, и два числа о одном классе расходились бы молча.

ОСЬ — ВХОД, и выбор ПЕЧАТАЕТСЯ (ADR-1256)
-----------------------------------------
Первая редакция прибора знала ОДНУ ось — семью ИМЁН гейтов (ADR-1245), — и
молчала об этом. Между «дверь не оказалась предметом» и «дверь прибору не
попадалась ВОВСЕ» разницы в его отчёте не было, а разница эта измерена:
перепись ADR-1251 ключует дверь КОДОМ ОТКАЗА и нашла **19** гейтов там, где
ось имени видит **13**; восемь дверей (включая ворота публикации — предмет №2
границы ADR-285 — и внешний owner-gate) в семью имён не входят по построению.
Поэтому ось объявляется входом ``--axis {name,code}``, перечень дверей и
поднимающих проб берётся ЕДИНСТВЕННОЙ дверью переписи ЭТОЙ оси, а неизвестная
ось даёт ОТКАЗ, а не молчаливый возврат к оси имени.

Файл, который мутируется, — тоже часть спецификации, а не константа: внешний
гейт ``scripts/check_owner_gate.py`` своей функции в пушере не имеет вовсе, и
пинуется-возвращается КАЖДЫЙ файл, который может быть тронут на этой оси.

ПО ОДНОМУ ИСКЛЮЧЕНИЮ НА ЗОВ (ADR-1263)
--------------------------------------
Дверь, чей отказ рождается НЕ в ней самой, а в её ЗОВАХ, прежде получала исход
``no_spec`` с НАЗВАННОЙ причиной: «отказ приходит несколькими исключениями из
нескольких зовов; одна мутация измерила бы один путь из четырёх». Причина была
верна, а следствие — вечная вилка: ``batch_push`` (коды 4, 6, 11, 12) и
``push_file`` (коды 11, 12) держали верх вилки ADR-1251 **и ни один прогон не
мог её схлопнуть**, потому что мерки у двери не было ВОВСЕ.

Мерка есть, и она поэкземплярная: дверь целиком заворачивается в обёртку,
ПРОГЛАТЫВАЮЩУЮ **ровно одно** объявленное исключение и отвечающую «чисто». Это
и есть fail-OPEN на ОДИН код отказа, а не на все: соседние коды той же двери
продолжают отказывать, и «проба заметила» становится утверждением о КОНКРЕТНОМ
коде. Дверь-уровневая мутация ответила бы «дверь измерена», стоило одной пробе
заметить ЛЮБОЕ из четырёх исключений, — а три остальных исхода не мерил бы
никто.

Из этого следуют три правила, и каждое — против своей ошибки:

* **Перечень исключений берётся ИЗ ПЕРЕПИСИ** (``gates[*]["excs"]``), а не из
  своей копии: ключ меры обязан быть свойством ПРЕДМЕТА. Перепиши его здесь — и
  прибор объявил бы дверь измеренной, перемерив лишь те пути, что сам себе
  выписал.
* **Дверь измерена ТОЛЬКО когда различены ВСЕ её исключения** (конъюнкция).
  Хоть одно не различено ⇒ дверь ПРЕДМЕТ, и это исключение НАЗВАНО. Хоть одно
  НЕ ИЗМЕРЕНО (якорь не уникален · имя исключения в модуле не связано ·
  перепись не назвала ни одного) ⇒ дверь остаётся в вилке СВЕРХУ.
* **Имя исключения ПРОВЕРЯЕТСЯ на связанность в мутируемом модуле.**
  ``except <Имя>``, которого в модуле нет, превращает отказ в ``NameError`` —
  то есть мутация ломала бы дверь СОВСЕМ ИНАЧЕ, чем обещала, а вердикт «проба
  заметила» был бы ответом о `NameError`, не о проглоченном коде. Это ТРЕТИЙ
  исход (``unresolved_exception``), а не «не различает».

ПО ОДНОМУ САЙТУ ОТКАЗА (ADR-1266) — ВТОРОЙ вопрос ADR-1263
----------------------------------------------------------
Правило выше ключует мерку ИМЕНЕМ ИСКЛЮЧЕНИЯ, и имя единицей меры не является.
Один и тот же ``DeliveryUnverified`` рождается у ``batch_push`` в ДВУХ разных
зовах — ``create_blob_from_bytes`` (сверка blob) и ``update_ref`` (сверка
ветки), — а дверь-уровневая обёртка проглатывает ОБА разом: пробе довольно
заметить ОДИН, и второй исход не мерит никто. Замер 2026-12-13 на вершине
``927e9d6a7``: у ``batch_push`` **7** сайтов на **4** объявленных исключения
(`AmbiguousDeliveryTree` 2 · `DivergenceRefused` 2 · `DeliveryUnverified` 2 ·
`DeliveryBytesDrifted` 1), у ``push_file`` — **3** на **2**. То есть мерок было
шесть там, где исходов десять.

Единица меры — САЙТ: пара «исключение × зов, в котором оно рождается».

* **Перечень сайтов МЕРИТСЯ, а не выписывается** — :func:`raise_sites` разбирает
  AST мутируемого файла. Своя копия списка означала бы ровно тот дефект, против
  которого правило ADR-1263 брало перечень исключений у переписи.
* **Проглатывание ПРИЦЕЛЬНОЕ.** Обёртка ловит исключение и сверяет ПОСЛЕДНИЙ
  кадр трассы с названным сайтом (имя функции И номер строки); не тот сайт ⇒
  ``raise`` — соседние зовы той же двери продолжают отказывать. Дверь измерена
  ТОЛЬКО когда различены ВСЕ сайты ВСЕХ её исключений (конъюнкция, как у
  ADR-1263, но на уровень ниже).
* **Номер строки сайта СПРАШИВАЕТСЯ У МУТИРОВАННОГО ТЕКСТА.** Обёртка
  вставляется ВЫШЕ по файлу и сдвигает строки ниже себя; номер, посчитанный
  арифметикой, был бы утверждением о файле, которого ещё нет. Поэтому: вставить
  с заполнителем → спросить AST мутированного текста → подставить → ПЕРЕМЕРИТЬ
  после записи. Не сошлось ⇒ ``not_applied`` (третий исход), а не «не
  различает».
* **КАНАРЕЙКА СОГЛАСИЯ ТРАССЫ И AST — до мутаций и fail-CLOSED.** Весь прицел
  стои́т на равенстве «``lineno`` последнего кадра трассы» = «``lineno`` узла
  ``ast.Raise``». Разойдись они — обёртка пере-поднимала бы КАЖДОЕ исключение,
  ни одна проба вердикта не сменила бы, и прибор объявил бы ПРЕДМЕТОМ дверь,
  которой он не сломал. Ошибка в сторону ЛОЖНОЙ НАХОДКИ дороже пустоты, поэтому
  согласие ИЗМЕРЯЕТСЯ на двух формах сразу (однострочный ``raise`` и ``raise`` с
  переносом внутри скобок), и расхождение даёт :class:`NotMeasured`.

Как мерится
-----------
1. **БАЗА ПЕРВОЙ.** Без неё «покраснела от мутации» неотличимо от «красна и
   так»: у пробы, красной на чистой вершине, мутация не меняет ничего, и
   молчание читалось бы как «не различает».
2. **КАНАРЕЙКА ПРОЗРАЧНОСТИ ДЕРЕВА — до мутаций и fail-CLOSED.** «Проба
   вердикта не сменила» есть ответ о ПРОБЕ только тогда, когда проба вообще
   читает ЭТО дерево. Проба, разрешающая путь от прод-дерева, моей мутации не
   увидит НИКОГДА — и промолчит ровно так же, как проба, честно не различающая
   дверь. Склей два исхода, и число предмета станет артефактом сцены, а не
   замером (инв. #17). Канарейка ломает CLI СИНТАКСИЧЕСКИ: любая проба, которая
   его грузит, обязана сменить вердикт; не сменила ⇒ она слепа к этому дереву, и
   её голос о дверях — НЕ ИЗМЕРЕНО, а не согласие.
3. **Мутация ломает дверь в сторону fail-OPEN** — дверь зовётся, отметка
   ``called`` ставится, а вердиктов не возвращается ни одного, то есть дверь
   всегда говорит «чисто». Именно так выглядит сломанная дверь, и именно это
   проба обязана заметить.
4. **Якорь обязан быть уникален В ЦЕЛОМ ФАЙЛЕ** (``src.count(old) == 1``).
   «НЕ ПРИМЕНЕНА» — это ТРЕТИЙ исход, а не «не различает»: дверь без
   применённой мутации остаётся в вилке СВЕРХУ, а не падает в предмет.
5. **Байты возвращаются и СВЕРЯЮТСЯ** после каждой мутации; окно объявлено НА
   ДИСКЕ ЕДИНСТВЕННОЙ дверью ``delta_mutation_run.open_window`` (ADR-772) —
   своей записи у прибора нет, иначе наследник мёртвой сессии читал бы две
   разные формы, а оба пушера спрашивают именно эту.

Исходы различимы (инв. #17): предмет ПУСТ (измеренный ноль) · предмет НАЗВАН ·
НЕ ИЗМЕРЕНО с названной причиной (канарейка не доказала прозрачность · байты не
вернулись · перепись не прочитана). Вилка печатается ВСЕГДА, даже сойдясь в
точку: «4…4» и «4» — разные утверждения о том, что мерили.

Прибор только ЧИТАЕТ репозиторий и МУТИРУЕТ НАЗВАННОЕ дерево: ни карточек
(инв. #14), ни ``data/``, ни risk-логики, ни стоп-крана он не трогает.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

EXIT_EMPTY = 0
EXIT_FINDINGS = 1
EXIT_UNMEASURED = 2

#: Дверь доставки, которую мутируем, живёт НЕ ВСЕГДА в пушере: ось КОДА ОТКАЗА
#: (ADR-1251) называет среди гейтов ВНЕШНИЙ `scripts/check_owner_gate.py`, у
#: которого своей функции в пушере нет вовсе. Поэтому файл — ЧАСТЬ
#: спецификации, а не константа прибора: `(файл, якорь, замена)`.
#: Якорь обязан быть уникален в целом файле.
#: Дверь, которой здесь НЕТ, получает исход ``no_spec`` — она остаётся в вилке
#: СВЕРХУ и предметом не объявляется: «мутации не написано» и «мутация ничего не
#: изменила» — разные утверждения.
CLI_REL = "push_to_github.py"

MUTATIONS: dict[str, tuple[str, str, str]] = {
    "enforce_delivery_board_row": (
        CLI_REL,
        '    _BOARD_ROW_GATE["called"] = True',
        '    _BOARD_ROW_GATE["called"] = True\n    return []',
    ),
    "enforce_delivery_census_names": (
        CLI_REL,
        '    _CENSUS_NAME_GATE["called"] = True',
        '    _CENSUS_NAME_GATE["called"] = True\n    return []',
    ),
    "enforce_delivery_ci_claim_identity": (
        CLI_REL,
        '    _CI_CLAIM_GATE["called"] = True',
        '    _CI_CLAIM_GATE["called"] = True\n    return []',
    ),
    "enforce_delivery_ref_provenance": (
        CLI_REL,
        '    _REF_PROVENANCE_GATE["called"] = True',
        '    _REF_PROVENANCE_GATE["called"] = True\n    return []',
    ),
    # Шестая дверь (ADR-796). Мутация ВОЗВРАЩАЕТ исходный дефект: относительный
    # путь молча разрешается от ПРОД-дерева, без разбора трёх кандидатов.
    "resolve_delivery_path": (
        CLI_REL,
        "    prod_path = Path(trees[0][1]) / local",
        "    prod_path = Path(trees[0][1]) / local\n    return prod_path",
    ),
    # ─── ось КОДА ОТКАЗА (ADR-1251/1256) ──────────────────────────────────
    # ВОРОТА ПУБЛИКАЦИИ (коды 3 и 13): читатель объявляет витрину найденной и
    # тут же возвращает «чисто», не спросив ворота ВОВСЕ. Это fail-OPEN на ОБА
    # кода сразу — и «ворота отказали», и «ворота не ответили» исчезают одной
    # правкой, потому что оба рода рождаются НИЖЕ этой строки. Витрина
    # публичных чисел — предмет №2 границы ADR-285.
    "publication_gate_verdict": (
        CLI_REL,
        '    out["shelf"] = shelf[0]\n',
        '    out["shelf"] = shelf[0]\n    return out\n',
    ),
    # ЧИТАТЕЛЬ внешнего owner-gate (коды 3 и 25) — дверь, появившаяся, когда две
    # дословные копии ветки были сведены в одну реализацию (карточка
    # `inbox-interlok-owner-gate-zhivet-dvumya-doslov`, порядок ADR-871). Мутация
    # объявляет файлы сайта найденными и тут же возвращает «чисто», не спросив
    # сторожа ВОВСЕ: fail-OPEN на ОБА кода сразу, потому что оба рода рождаются
    # НИЖЕ этой строки. Предмет — №2 границы ADR-285.
    "owner_gate_verdict": (
        CLI_REL,
        '    out["files"] = site\n',
        '    out["files"] = site\n    return out\n',
    ),
    # ВНЕШНИЙ owner-gate (код 3): гейт живёт отдельным файлом, и мутация
    # заставляет его отвечать «чисто» ЛЮБОМУ набору. Дверь вне пушера
    # канарейкой НЕ покрывается — см. границу в `render`.
    "check_owner_gate.py": (
        "scripts/check_owner_gate.py",
        '    if report["ok"]:\n',
        '    if True:  # МУТАЦИЯ: owner-gate отвечает «чисто» ЛЮБОМУ набору\n',
    ),
}

#: Дверь, чей отказ рождается НЕ в ней самой, а в её ЗОВАХ, мутируется ПО
#: ОДНОМУ ИСКЛЮЧЕНИЮ (ADR-1263): дверь целиком заворачивается в обёртку,
#: ПРОГЛАТЫВАЮЩУЮ ровно одно исключение и отвечающую «чисто». Перечень
#: исключений здесь НЕ ПЕРЕЧИСЛЕН намеренно — его называет ПЕРЕПИСЬ
#: (`gates[*]["excs"]`), и своей копии у прибора нет ни одной: перепиши его
#: здесь, и прибор мерил бы те пути, что сам себе выписал, а дверь числил
#: измеренной.
#:
#: `anchor` — ПЕРВАЯ строка `def` двери, и она обязана быть уникальна в целом
#: файле. Переименованная строка ВЫВОДИТСЯ из якоря (`"def _mut_orig_" +
#: anchor[4:]`), второй копии подписи у сцены нет: разойдись копия с кодом —
#: мутация «не применилась» молча.
#:
#: `clean` — чем дверь отвечает, проглотив исключение. Это НЕ косметика: ответ
#: обязан быть похож на успех настолько, чтобы `main()` поехал дальше, иначе
#: мерился бы не проглоченный код, а падение на `None`.
PER_EXCEPTION: dict[str, dict[str, str]] = {
    "push_file": {
        "file": CLI_REL,
        "anchor": "def push_file(pat: str, local_path: str, message: str, "
                  "repo: str, dry_run: bool = False,",
        "clean": '{"ok": True, "path": "МУТАЦИЯ", "action": "skip"}',
    },
    "batch_push": {
        "file": CLI_REL,
        "anchor": "def batch_push(pat: str, file_args: list, message: str, "
                  "repo: str, branch: str,",
        "clean": '{"ok": True, "count": 0, "commit": None, "skipped": 0, '
                 '"files": [], "skipped_files": []}',
    },
}

#: Двери, у которых мутация НАМЕРЕННО не написана, и ПРИЧИНА названа. Такая
#: дверь остаётся в вилке СВЕРХУ (`no_spec`) — с причиной, а не молча. С
#: ADR-1263 перечень ПУСТ: обе его прежние записи (`push_file`, `batch_push`)
#: заменены ЗАМЕРОМ по одному исключению на зов, а не сняты. Словарь остаётся
#: дверью для следующей двери такого рода: исход «мутации не написано» обязан
#: приходить с причиной, а не выдумываться печатью.
NO_SPEC_REASONS: dict[str, str] = {}

#: Канарейка: ломает разбор CLI, не трогая ни одной двери по смыслу.
CANARY = (
    "def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,",
    "def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,"
    "\n    КАНАРЕЙКА ПРОЗРАЧНОСТИ(",
)

_RUNNER = r'''
import inspect, json, sys
sys.path.insert(0, {tree!r})
import spa_core.monitoring.card_acceptance as ca
name = {name!r}
try:
    f = ca.PROBES[name]
except KeyError:
    print(json.dumps({{"probe": name, "state": "ABSENT",
                      "why": "в реестре PROBES имени нет"}}))
    raise SystemExit(0)

# `repo_root` передаётся ТОЛЬКО пробе, которая его ОБЪЯВИЛА. Передать kwarg,
# которого проба не принимает, значит получить `TypeError` в ОБЕИХ сценах и
# доложить «не различает» о пробе, не измерившей НИЧЕГО. Замер первой редакции
# этого прибора: так из 11 проб мерили 7, и четыре молчания выглядели как
# согласие. Проба без входа читает дерево СВОЕГО модуля — а он ввезён из
# названного дерева первой строкой `sys.path`, и это и есть нужное дерево;
# доказывает это КАНАРЕЙКА, а не рассуждение.
try:
    takes_root = "repo_root" in inspect.signature(f).parameters
except (TypeError, ValueError):
    takes_root = False
kw = {{"repo_root": {tree!r}}} if takes_root else {{}}
try:
    state, why = f(None, **kw)
except BaseException as exc:   # и pytest.skip, и pytest.fail — потомки BaseException
    print(json.dumps({{"probe": name, "state": "RAISED:" + type(exc).__name__,
                      "why": str(exc)[:400], "took_repo_root": takes_root}}))
    raise SystemExit(0)
print(json.dumps({{"probe": name, "state": str(state), "why": str(why)[:400],
                  "took_repo_root": takes_root}}))
'''


class NotMeasured(RuntimeError):
    """Прибор отказывается выдать вердикт и НАЗЫВАЕТ причину."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, str(path))
    if spec is None or spec.loader is None:
        raise NotMeasured(f"модуль {path} не загружается")
    mod = importlib.util.module_from_spec(spec)
    #: Запись в `sys.modules` нужна НА ВРЕМЯ исполнения модуля (модуль,
    #: смотрящий на `sys.modules[__name__]`, иначе упадёт) и снимается
    #: СРАЗУ после: до ADR-1256 она ПЕРЕЖИВАЛА сцену и доставалась СОСЕДУ
    #: ПО ПРОЦЕССУ — первый загруженный стаб побеждал на весь процесс
    #: (`setdefault`), и батарея, запущенная ВТОРОЙ, получала ЧУЖУЮ
    #: заглушку окна. Замер #1425: соседняя батарея краснела «окно не
    #: объявлено НИ ОДНИМ зовом» ровно от этого, и её байты не менялись
    #: (`.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ», п. 1 —
    #: подмена, пережившая сцену, есть дефект, даже когда она зелена).
    added = path.stem not in sys.modules
    sys.modules.setdefault(path.stem, mod)
    try:
        spec.loader.exec_module(mod)
    finally:
        if added:
            sys.modules.pop(path.stem, None)
    return mod


#: ОСИ, по которым перепись ключует дверь доставки. Ось — ВХОД прибора, и
#: выбор ПЕЧАТАЕТСЯ: до ADR-1256 прибор знал одну ось (семью ИМЁН, ADR-1245) и
#: молчал об этом, поэтому «дверь не в предмете» читалось как «дверь измерена»,
#: хотя дверь, в семью имён не входящая, прибору не попадалась ВОВСЕ — ни
#: предметом, ни вилкой. Замер #1423: таких дверей восемь из девятнадцати.
AXIS_NAME = "name"
AXIS_CODE = "code"
AXES: dict[str, dict] = {
    AXIS_NAME: {
        "census": "scripts/delivery_door_probe_census.py",
        "why": "семья ИМЁН гейтов (enforce_delivery_, pin_delivery_, "
               "resolve_delivery_) — перепись ADR-1245",
    },
    AXIS_CODE: {
        "census": "scripts/delivery_gate_exit_code_census.py",
        "why": "КОД ОТКАЗА `sys.exit` в `main()` — перепись ADR-1251; "
               "ключ есть свойство ПРЕДМЕТА, а не удобство имени",
    },
}


def _module_level_bindings(source: str) -> set[str]:
    """Имена, СВЯЗАННЫЕ на уровне модуля, — чтобы `except <Имя>` был разрешим.

    `except <Имя>`, которого в модуле нет, поднимает `NameError` ВМЕСТО
    проглатывания: мутация ломала бы дверь совсем иначе, чем обещала, а
    вердикт «проба заметила» был бы ответом о `NameError`. Встроенные имена
    считаются связанными — иначе мерка объявила бы `Exception` пропавшим.

    Разобрать не вышло ⇒ поднимается :class:`NotMeasured`: пустое множество
    означало бы «ни одного имени нет» и превратило бы каждое исключение в
    `unresolved`, то есть «не измерено» выдало бы себя за ответ о модуле.
    """
    import builtins
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise NotMeasured(
            f"мутируемый файл не разбирается, и связанность имени исключения "
            f"НЕ ИЗМЕРЕНА: {exc}") from exc
    names: set[str] = set(dir(builtins))
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.Try):
            # Классы, объявленные внутри `try: ... except ImportError:` —
            # обычная форма мягкого ввоза; не заметить их значило бы назвать
            # связанное имя `unresolved`.
            for sub in list(node.body) + list(node.orelse) + list(node.finalbody):
                if isinstance(sub, ast.ClassDef):
                    names.add(sub.name)
                elif isinstance(sub, (ast.Import, ast.ImportFrom)):
                    for alias in sub.names:
                        names.add(alias.asname or alias.name.split(".")[0])
    return names


def _fork_by_name_axis(census_mod, repo_root: Path) -> tuple[list[str], list[str]]:
    result = census_mod.census(
        repo_root, census_mod.DEFAULT_CLIS, census_mod.DEFAULT_REGISTRY,
        census_mod.DEFAULT_DOOR_PREFIXES, 1,
    )
    fork = list(result.get("cli_wide") or [])
    runners: list[str] = []
    per_door = result.get("per_door") or {}
    rows = per_door.values() if isinstance(per_door, dict) else per_door
    for row in rows:
        if (row.get("door") in fork) or (row.get("state") == census_mod.CLI_WIDE):
            for name in row.get("cli_runners") or []:
                if name not in runners:
                    runners.append(name)
    return fork, runners


def _fork_by_code_axis(census_mod, repo_root: Path) -> tuple[list[str], list[str]]:
    """Вилка оси КОДА ОТКАЗА — ЕДИНСТВЕННОЙ дверью переписи ADR-1251.

    Поднимающие пробы читаются из её же ответа (`cli_raisers`), а не считаются
    своей копией: разойдись копия с переписью — прибор мерил бы дверь голосами
    проб, которых перепись поднимающими не числит.
    """
    result = census_mod.census(
        repo_root, census_mod.DEFAULT_CLIS, census_mod.DEFAULT_REGISTRY,
        census_mod.DEFAULT_NON_GATE_CODES, 1,
    )
    fork = list(result.get("cli_wide") or [])
    runners = list(result.get("cli_raisers") or [])
    #: Перечень исключений двери — ИЗ ПЕРЕПИСИ, своей копии нет ни одной
    #: (ADR-1263): ключ меры обязан быть свойством ПРЕДМЕТА.
    excs: dict[str, list[str]] = {}
    for row in result.get("gates") or []:
        if not isinstance(row, dict):
            continue
        door = row.get("gate")
        if door in fork:
            excs[door] = list(row.get("excs") or [])
    _CODE_AXIS_EXCS.clear()
    _CODE_AXIS_EXCS.update(excs)
    if fork and not runners:
        raise NotMeasured(
            "перепись ADR-1251 не отдала перечень поднимающих проб "
            "(`cli_raisers`) — считать их своей копией прибор не вправе, "
            "иначе два числа об одном классе разойдутся молча")
    return fork, runners


#: Перечень исключений, прочитанный ПОСЛЕДНИМ зовом читателя оси КОДА. Ось
#: ИМЕНИ исключений не знает ВОВСЕ (она ключует дверь именем), и пустой
#: перечень у неё есть ЗАМЕР её природы, а не умолчание: дверь с
#: поэкземплярной спецификацией на оси имени получит `unmeasured` с причиной.
_CODE_AXIS_EXCS: dict[str, list[str]] = {}

_FORK_READERS = {AXIS_NAME: _fork_by_name_axis, AXIS_CODE: _fork_by_code_axis}


def doors_and_probes(tool_root: Path, repo_root: Path,
                     axis: str = AXIS_NAME) -> tuple[list[str], list[str], dict]:
    """Перечень дверей-в-вилке и поднимающих проб — ЕДИНСТВЕННОЙ дверью переписи.

    Прибор переписи берётся из дерева ЗАПУЩЕННОГО прибора (ADR-796), а МЕРИТСЯ
    названное дерево: иначе «что мы мутируем» и «о чём нам сказали» разошлись бы.

    ``axis`` — какая перепись ключует дверь. Ось неизвестна ⇒ ОТКАЗ с названной
    причиной, а не молчаливый возврат к оси имени: прибор, подставивший свою
    ось вместо спрошенной, ответил бы на СВОЙ вопрос.
    """
    if axis not in AXES:
        raise NotMeasured(
            f"ось {axis!r} не объявлена: есть {', '.join(sorted(AXES))} — "
            f"какую перепись спрашивать, НЕИЗВЕСТНО (fail-CLOSED)")
    census_rel = AXES[axis]["census"]
    census_mod = _load(tool_root / census_rel)
    _CODE_AXIS_EXCS.clear()
    fork, runners = _FORK_READERS[axis](census_mod, repo_root)
    result = {"axis": axis, "census": census_rel,
              "excs_by_door": dict(_CODE_AXIS_EXCS)}
    if not fork:
        raise NotMeasured(
            f"перепись {census_rel} (ось {axis!r}) не назвала ни одной двери в "
            f"вилке — мутировать нечего, и это НЕ «предмет пуст»: вилки, "
            f"которую схлопывать, нет")
    if not runners:
        raise NotMeasured(
            f"перепись назвала {len(fork)} двер(ь/и) в вилке и НИ ОДНОЙ "
            f"поднимающей пробы — различать дверь нечем, и молчание нуля проб "
            f"согласием не является")
    return fork, sorted(runners), result


def run_probe(name: str, tree: Path, timeout: int) -> dict:
    code = _RUNNER.format(tree=str(tree), name=name)
    try:
        out = subprocess.run([sys.executable, "-c", code], cwd=str(tree),
                             capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"probe": name, "state": "TIMEOUT", "why": f"{timeout} с"}
    for line in reversed((out.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return {"probe": name, "state": "НЕ РАЗОБРАНО",
            "why": f"вывод пробы не разобран; rc={out.returncode}; "
                   f"stderr={(out.stderr or '')[-300:]}"}


def sweep(probes: list[str], tree: Path, timeout: int, label: str,
          say=print) -> dict:
    rows = {}
    for name in probes:
        rows[name] = run_probe(name, tree, timeout)
        say(f"  [{label}] {name}: {rows[name]['state']}")
    return rows


#: Метка мутации, по которой ЧИТАТЕЛЬ (сцена батареи, глаз, grep) узнаёт, какой
#: САЙТ сейчас сломан. Дверь ОДНА — :func:`mutated_site_key`; своей копии разбора
#: у читателя нет, иначе сцена строила бы ключ, которого прибор не писал, и фаза
#: молча читалась бы базой («мутация ничего не изменила»).
SITE_MARK = "# МУТАЦИЯ ADR-1266 САЙТ "

#: Заполнитель номера строки: подставляется ПОСЛЕ вставки обёртки, когда номер
#: сайта спрошен у мутированного текста. Обязан быть уникален и стоять ВНУТРИ
#: одной строки — подстановка не имеет права менять число строк, иначе спрошенный
#: номер перестал бы быть верным в тот же миг.
SITE_LINE_PLACEHOLDER = "__MUT_SITE_LINE__"


def site_phase(door: str, exc: str, site: dict) -> str:
    """Ключ САЙТА — свойство предмета: дверь · исключение · зов · строка."""
    return f"{door}::{exc}@{site['func']}:{site['line']}"


def aim_function(door: str, site: dict) -> str:
    """Как зов САЙТА зовётся В МУТИРОВАННОМ тексте.

    Обёртка ПЕРЕИМЕНОВЫВАЕТ дверь в ``_mut_orig_<дверь>``, поэтому сайт,
    лежащий в ТЕЛЕ САМОЙ ДВЕРИ, после вставки живёт в функции с другим именем —
    и трасса назовёт именно его. Прицел по исходному имени не нашёл бы сайта
    вовсе (замер батареи: `AmbiguousDeliveryTree` заглушки рождается прямо в
    `push_file`, и первая редакция отвечала «в мутированном тексте сайта уже
    нет», то есть НЕ ИЗМЕРЕНО там, где мерить было можно). Сайт во вложенной
    функции имени не меняет — переименовывается РОВНО дверь.
    """
    return f"_mut_orig_{door}" if site["func"] == door else str(site["func"])


def site_key(exc: str, site: dict) -> str:
    """Ключ сайта внутри строки исключения (без имени двери)."""
    return f"{exc}@{site['func']}:{site['line']}"


def mutated_site_key(source: str) -> str | None:
    """Какой САЙТ сломан в этих байтах — ЕДИНСТВЕННАЯ дверь чтения метки.

    ``None`` — метки нет; это НЕ «сайт неизвестен», а «мутации сайта здесь нет».
    """
    for line in source.splitlines():
        idx = line.find(SITE_MARK)
        if idx != -1:
            return line[idx + len(SITE_MARK):].strip()
    return None


def _enclosing_functions(tree: ast.AST) -> dict:
    """Узел → имя БЛИЖАЙШЕЙ объемлющей функции (``<module>`` вне функций).

    Рекурсия, а не ``ast.walk``: обход в ширину отдаёт внешнюю функцию РАНЬШЕ
    вложенной, и ``setdefault`` приписал бы телу вложенной имя внешней — трасса
    же называет ВЛОЖЕННУЮ, и сверка «имя кадра = имя функции» разошлась бы
    молча.
    """
    owner: dict = {}

    def walk(node, cur):
        for child in ast.iter_child_nodes(node):
            name = (child.name
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                    else cur)
            owner[child] = name
            walk(child, name)

    walk(tree, "<module>")
    return owner


def raise_sites(source: str, exc: str) -> list[dict]:
    """Сайты, в которых рождается ``exc``, — ЗАМЕРОМ по AST, а не списком.

    Возвращает список ``{"func", "line", "end_line", "ordinal"}``, отсортированный
    по строке; ``ordinal`` — порядковый номер сайта ВНУТРИ своей функции (две
    формы одного отказа в одной функции иначе были бы неразличимы после сдвига
    строк).

    Разобрать не вышло ⇒ :class:`NotMeasured`: пустой список означал бы «сайтов
    нет» и превратил бы нечитаемые байты в измеренный ноль (инв. #17).
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc_parse:
        raise NotMeasured(
            f"мутируемый файл не разбирается ({exc_parse}) — сайты отказа НЕ "
            f"ИЗМЕРЕНЫ, и пустой перечень за ноль не выдаётся") from exc_parse
    owner = _enclosing_functions(tree)
    found: list[dict] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Raise) or node.exc is None:
            continue
        raised = node.exc
        name = None
        if isinstance(raised, ast.Call) and isinstance(raised.func, ast.Name):
            name = raised.func.id
        elif isinstance(raised, ast.Name):
            name = raised.id
        if name != exc:
            continue
        found.append({"func": owner.get(node, "<module>"), "line": node.lineno,
                      "end_line": node.end_lineno or node.lineno})
    found.sort(key=lambda s: s["line"])
    seen: dict = {}
    for s in found:
        k = seen.get(s["func"], 0)
        s["ordinal"] = k
        seen[s["func"]] = k + 1
    return found


def _site_line_in(source: str, exc: str, func: str, ordinal: int) -> int | None:
    """Где сайт лежит В ЭТИХ байтах. ``None`` — сайта в них нет."""
    for s in raise_sites(source, exc):
        if s["func"] == func and s["ordinal"] == ordinal:
            return int(s["line"])
    return None


#: Канарейка ПРИЦЕЛА: равен ли ``lineno`` последнего кадра трассы номеру строки
#: узла ``ast.Raise``. Две формы, потому что рискует именно вторая: у
#: многострочного ``raise`` «строка оператора» и «строка, на которой стои́т
#: вызов» — разные кандидаты, и выбор делает интерпретатор, а не я.
_AIM_CANARY_SRC = "\n".join([
    "def _aim_single():",
    '    raise ValueError("однострочный отказ")',
    "",
    "",
    "def _aim_multi():",
    "    raise ValueError(",
    '        "отказ с переносом внутри скобок")',
    "",
])


def assert_traceback_agrees_with_ast() -> dict:
    """Измерить согласие трассы и AST. Не сошлось ⇒ :class:`NotMeasured`.

    Возвращает замер (на какой строке AST, на какой — трасса) — чтобы «согласие
    ИЗМЕРЕНО» было видно в отчёте, а не подразумевалось.
    """
    import traceback as _tb

    sites = {s["func"]: s for s in raise_sites(_AIM_CANARY_SRC, "ValueError")}
    if set(sites) != {"_aim_single", "_aim_multi"}:
        raise NotMeasured(
            f"канарейка прицела разобралась не в те сайты ({sorted(sites)}) — "
            f"согласие трассы и AST НЕ ИЗМЕРЕНО")
    ns: dict = {}
    exec(compile(_AIM_CANARY_SRC, "<канарейка-прицела>", "exec"), ns)  # noqa: S102
    measured = {}
    for func, site in sites.items():
        try:
            ns[func]()
        except ValueError as exc_raised:
            frames = _tb.extract_tb(exc_raised.__traceback__)
            measured[func] = {"ast": site["line"], "traceback": frames[-1].lineno,
                              "frame_name": frames[-1].name}
        else:  # pragma: no cover - канарейка обязана поднять
            raise NotMeasured(
                f"канарейка прицела {func} не подняла исключение — прицел НЕ "
                f"ИЗМЕРЕН")
    bad = [f"{f}: AST {m['ast']} против трассы {m['traceback']}"
           for f, m in measured.items() if m["ast"] != m["traceback"]]
    bad += [f"{f}: кадр назвался {m['frame_name']!r}, а не {f!r}"
            for f, m in measured.items() if m["frame_name"] != f]
    if bad:
        raise NotMeasured(
            "трасса и AST о строке сайта НЕ СОГЛАСНЫ (" + "; ".join(bad) +
            ") — прицельное проглатывание пере-поднимало бы КАЖДОЕ исключение, "
            "и прибор назвал бы ПРЕДМЕТОМ дверь, которой не сломал")
    return measured


def per_site_mutation(door: str, exc: str, site: dict) -> tuple[str, str, str]:
    """Байты мутации «ЭТОТ САЙТ не отказывает» (ADR-1266).

    Возвращает ``(файл, якорь, замена-с-заполнителем)`` — ту же форму, что
    `MUTATIONS`, чтобы применение, пин и возврат байтов шли ОДНОЙ дорогой.
    Номер строки в замене — ЗАПОЛНИТЕЛЬ: настоящий номер известен только после
    вставки (см. :func:`apply_per_site`).

    Переименованная строка подписи ВЫВОДИТСЯ из якоря, второй копии подписи
    здесь нет: разойдись копия с кодом — мутация «не применилась» молча, и
    третий исход читался бы как «не различает».
    """
    spec = PER_EXCEPTION[door]
    anchor = spec["anchor"]
    prefix = f"def {door}("
    if not anchor.startswith(prefix):
        raise NotMeasured(
            f"якорь двери {door} не начинается с {prefix!r} — вывести "
            f"переименованную подпись нечем, и вердикт не выдаётся")
    renamed = "def _mut_orig_" + anchor[len("def "):]
    wrapper = (
        f"def {door}(*_mut_args, **_mut_kwargs):"
        f"  {SITE_MARK}{site_phase(door, exc, site)}\n"
        f"    import traceback as _mut_tb\n"
        f"    try:\n"
        f"        return _mut_orig_{door}(*_mut_args, **_mut_kwargs)\n"
        f"    except {exc} as _mut_exc:\n"
        f"        _mut_frames = _mut_tb.extract_tb(_mut_exc.__traceback__)\n"
        f"        if not _mut_frames:\n"
        f"            raise\n"
        f"        _mut_last = _mut_frames[-1]\n"
        f"        if (_mut_last.name, _mut_last.lineno) != "
        f"({aim_function(door, site)!r}, {SITE_LINE_PLACEHOLDER}):\n"
        f"            raise\n"
        f"        return {spec['clean']}\n"
        f"\n\n"
    )
    return spec["file"], anchor, wrapper + renamed


def apply_per_site(victim: Path, door: str, exc: str,
                   site: dict) -> tuple[bool, str]:
    """Применить мутацию сайта. ``(False, причина)`` — ТРЕТИЙ исход, не предмет.

    Номер строки сайта СПРАШИВАЕТСЯ у мутированного текста и ПЕРЕМЕРЯЕТСЯ после
    записи: обёртка встаёт выше по файлу и двигает строки ниже себя, а номер,
    выведенный арифметикой, был бы утверждением о файле, которого ещё нет.
    """
    rel, anchor, staged_body = per_site_mutation(door, exc, site)
    text = victim.read_text()
    if text.count(anchor) != 1:
        return False, (f"якорь двери встречается в {rel} {text.count(anchor)} "
                       f"раз(а) — это НЕ «не различает»")
    staged = text.replace(anchor, staged_body)
    if staged.count(SITE_LINE_PLACEHOLDER) != 1:
        return False, (f"заполнитель строки встречается "
                       f"{staged.count(SITE_LINE_PLACEHOLDER)} раз(а) — "
                       f"подставлять нечего, и это НЕ «не различает»")
    aim = aim_function(door, site)
    moved = _site_line_in(staged, exc, aim, site["ordinal"])
    if moved is None:
        return False, (f"в мутированном тексте сайта {aim}#"
                       f"{site['ordinal']} уже нет — прицел навести не на что")
    #: Подстановка номера идёт ВНУТРИ одной строки (заполнитель уникален и
    #: переносов не несёт), поэтому `final` отличается от `staged` ровно в
    #: пределах строки и нумерацию сдвинуть НЕ МОЖЕТ. Перемер сайта ПОСЛЕ
    #: записи был здесь и оказался ИЗБЫТОЧНЫМ ГЕЙТОМ: мутация «снять его»
    #: пережила прогон #1435 при 59 зелёных, и равенство ИЗМЕРЕНО — закрыть
    #: его сценой нечем, потому что недостижимо само различие. Избыточный гейт
    #: СНИМАЮТ, а не держат «на всякий случай»: иначе мутация любого из двух
    #: выживает, и мера перестаёт различать.
    final = staged.replace(SITE_LINE_PLACEHOLDER, str(moved))
    victim.write_text(final)
    return True, f"прицел на {aim}:{moved}"


def _measure_per_exception(door: str, excs, repo_root: Path,
                           targets: dict[str, Path], restore, probes: list[str],
                           timeout: int, say) -> dict[str, dict]:
    """Мутировать дверь ПО ОДНОМУ САЙТУ ОТКАЗА (ADR-1266).

    ``excs`` приходит ИЗ ПЕРЕПИСИ. ``None``/пустой перечень — НЕ «предмет
    пуст»: это ось, которая исключений не знает вовсе (ось ИМЕНИ) либо
    перепись, их не назвавшая, и исход у такой двери `unmeasured` с причиной.

    Строка исключения несёт ``sites`` — по строке на САЙТ. Вердикт самого
    исключения выносится ПОЗЖЕ, в :func:`measure`, конъюнкцией по сайтам:
    сравнивать мутанта можно только с БАЗОЙ и только голосами ВИДЯЩИХ проб, а
    то и другое известно после канарейки.
    """
    rows: dict[str, dict] = {}
    if not excs:
        rows["<перечень исключений>"] = {
            "state": "no_exceptions",
            "why": "перепись не назвала у этой двери ни одного исключения — "
                   "мутировать по одному нечего, и это НЕ «различает»",
        }
        say(f"\n  ❔ НЕ ИЗМЕРЕНО {door}: перепись не назвала исключений")
        return rows

    rel = PER_EXCEPTION[door]["file"]
    victim = targets[rel]
    bound = _module_level_bindings(victim.read_text())

    for exc in excs:
        restore()
        if exc not in bound:
            rows[exc] = {
                "state": "unresolved_exception",
                "why": f"имя {exc} не связано на уровне модуля {rel} — "
                       f"`except {exc}` поднял бы NameError ВМЕСТО "
                       f"проглатывания, и вердикт был бы ответом о NameError",
            }
            say(f"\n  ❔ НЕ ИЗМЕРЕНО {door}::{exc}: имя в модуле не связано")
            continue
        sites = raise_sites(victim.read_text(), exc)
        if not sites:
            rows[exc] = {
                "state": "no_raise_site",
                "why": f"в {rel} нет НИ ОДНОГО `raise {exc}` — отказ рождается "
                       f"вне этого файла, и прицелиться не во что; это НЕ «не "
                       f"различает»",
            }
            say(f"\n  ❔ НЕ ИЗМЕРЕНО {door}::{exc}: сайтов отказа в файле нет")
            continue
        site_rows: dict[str, dict] = {}
        for site in sites:
            restore()
            key = site_key(exc, site)
            ok, why = apply_per_site(victim, door, exc, site)
            if not ok:
                site_rows[key] = {"state": "not_applied", "why": why,
                                  "site": dict(site)}
                say(f"\n  ❔ НЕ ПРИМЕНЕНА {door}::{key}: {why}")
                continue
            say(f"\n=== МУТАЦИЯ {door}::{key} в {rel} ({why}, sha256 "
                f"{_sha(victim.read_bytes())[:12]}) ===")
            site_rows[key] = {
                "state": "swept", "site": dict(site),
                "rows": sweep(probes, repo_root, timeout,
                              f"{door}::{key}", say),
            }
        rows[exc] = {"state": "swept_sites", "sites": site_rows,
                     "site_count": len(sites)}
    #: Завершающего `restore()` здесь НЕТ, и это ЗАМЕР, а не недосмотр: мутация
    #: «снять его» выжила в прогоне #1432 и оказалась ЭКВИВАЛЕНТНОЙ — байты
    #: возвращает либо `restore()` в начале следующей итерации петли дверей,
    #: либо завершающий `restore()` самой `measure()`, и равенство измерено на
    #: ТРЁХ порядках вилки (дверь первой · последней · единственной). Избыточный
    #: гейт СНИМАЮТ, когда равенство ИЗМЕРЕНО, а не оставляют «на всякий случай»:
    #: иначе мутация любого из двух выживает, и мера перестаёт различать.
    return rows


def measure(repo_root: Path, tool_root: Path, *, timeout: int = 1800,
            axis: str = AXIS_NAME, say=print) -> dict:
    """Схлопнуть вилку. Поднимает :class:`NotMeasured`, а не угадывает."""
    fork, probes, census_result = doors_and_probes(tool_root, repo_root, axis)
    cli = repo_root / CLI_REL
    if not cli.is_file():
        raise NotMeasured(f"CLI доставки не прочитан: {cli}")

    #: Пинуется КАЖДЫЙ файл, который может быть мутирован на этой оси, а не
    #: один пушер: дверь вне пушера (внешний owner-gate) живёт своим файлом, и
    #: «вернули байты» обязано быть утверждением о НЁМ, а не о соседе.
    #: Отсутствующий файл спецификации — СВОЙ третий исход (`missing_file`), а
    #: не «мутации не написано» и не «не различает».
    targets: dict[str, Path] = {CLI_REL: cli}
    missing_file: dict[str, str] = {}
    for door in fork:
        spec = MUTATIONS.get(door)
        rel = spec[0] if spec else (PER_EXCEPTION.get(door) or {}).get("file")
        if not rel:
            continue
        path = repo_root / rel
        if not path.is_file():
            missing_file[door] = rel
            continue
        targets[rel] = path
    pins: dict[str, bytes] = {rel: p.read_bytes() for rel, p in targets.items()}
    pin_sha = {rel: _sha(b) for rel, b in pins.items()}

    def restore():
        for rel, path in targets.items():
            path.write_bytes(pins[rel])
            got = _sha(path.read_bytes())
            if got != pin_sha[rel]:
                raise NotMeasured(
                    f"возврат байтов {rel} НЕ СОШЁЛСЯ: {got[:12]} против "
                    f"{pin_sha[rel][:12]} — дерево {repo_root} держит байты, "
                    f"которых никто не писал")

    dm = _load(tool_root / "scripts" / "delta_mutation_run.py")

    class _Mut:
        def __init__(self, name, rel=CLI_REL):
            self.name, self.file = name, rel

    class _Spec:
        title = (f"вилка дверей доставки (ось {axis!r}): различает ли проба "
                 f"дверь")
        mutations = ([_Mut(n, MUTATIONS[n][0]) for n in sorted(MUTATIONS)]
                     + [_Mut(f"{d}::<по одному исключению>",
                             PER_EXCEPTION[d]["file"])
                        for d in sorted(PER_EXCEPTION)]
                     + [_Mut("канарейка")])

    opened = False
    try:
        # Окно принимает слепок ТЕКСТОМ (`_write_atomically` пишет str) —
        # поэтому ему отдаётся текст, а возврат байтов прибор делает СВОЕЙ
        # копией и сверяет sha256: окно есть страховка на случай смерти
        # процесса, а не основной путь возврата.
        dm.open_window(str(repo_root), _Spec(),
                       {rel: str(p) for rel, p in targets.items()},
                       {rel: pins[rel].decode("utf-8") for rel in targets},
                       label="delivery_door_mutation_probe",
                       tool="scripts/delivery_door_mutation_probe.py")
        opened = True

        # Описание оси берётся БЕЗОПАСНО: отказ по неизвестной оси обязан
        # приходить от ЕДИНСТВЕННОЙ двери (`doors_and_probes`), а не случайным
        # `KeyError` печати. Замер #1425: с такой печатью мутация «неизвестная
        # ось молча падает на ось имени» убивалась СОСЕДНИМ исходом («дверь
        # УПАЛА»), и предмет оставался неназванным — дословно урок #1423в.
        say(f"ось: {axis} ({AXES.get(axis, {}).get('why', '—')}) — "
            f"ВЫБОР НАПЕЧАТАН, не угадан")
        say(f"перепись оси: {census_result['census']}")
        for rel in sorted(targets):
            say(f"эталон {rel} sha256 {pin_sha[rel][:12]}")
        say(f"\n=== БАЗА (мутаций нет) — снимается ПЕРВОЙ ===")
        base = sweep(probes, repo_root, timeout, "база", say)

        say(f"\n=== КАНАРЕЙКА: CLI доставки НЕ РАЗБИРАЕТСЯ ===")
        src = cli.read_text()
        if src.count(CANARY[0]) != 1:
            raise NotMeasured(
                f"якорь канарейки встречается {src.count(CANARY[0])} раз(а) — "
                f"прозрачность дерева НЕ ИЗМЕРЕНА, и вердикт о дверях не выдаётся")
        cli.write_text(src.replace(*CANARY))
        try:
            ast.parse(cli.read_text())
        except SyntaxError:
            pass
        else:
            raise NotMeasured(
                "канарейка не сломала разбор CLI — она не канарейка, и "
                "прозрачность дерева ею НЕ ДОКАЗАНА")
        canary = sweep(probes, repo_root, timeout, "канарейка", say)
        restore()

        blind = [n for n in probes if canary[n]["state"] == base[n]["state"]]
        seeing = [n for n in probes if n not in blind]
        say(f"\n  читают НАЗВАННОЕ дерево: {len(seeing)} из {len(probes)}")
        for n in blind:
            say(f"  ❔ НЕ ИЗМЕРЕНО {n}: вердикт не сменился даже на "
                f"НЕРАЗБИРАЕМОМ CLI — проба читает не это дерево")
        if not seeing:
            raise NotMeasured(
                f"ни одна из {len(probes)} проб не сменила вердикт на "
                f"неразбираемом CLI — ни одна не читает дерево {repo_root}, и "
                f"молчание всех о дверях согласием не является")

        mutants, no_spec, anchor_errors = {}, [], {}
        per_exc: dict[str, dict[str, dict]] = {}
        #: ПРИЦЕЛ мерится ОДИН раз и ДО мутаций: вся сайтовая мутация (ADR-1266)
        #: стои́т на равенстве «строка последнего кадра трассы» = «строка узла
        #: `ast.Raise`». Разойдись они — обёртка пере-поднимала бы КАЖДОЕ
        #: исключение, предметом объявилась бы дверь, которой прибор не сломал,
        #: и ошибка пошла бы в сторону ЛОЖНОЙ НАХОДКИ. Спрашивается только
        #: когда сайтовая мутация вообще будет: ось имени о прицеле не знает.
        aim = None
        if any(d in PER_EXCEPTION and d not in MUTATIONS for d in fork):
            aim = assert_traceback_agrees_with_ast()
            say(f"\n  прицел ИЗМЕРЕН (трасса ↔ AST): "
                + " · ".join(f"{f}: {m['ast']}=={m['traceback']}"
                             for f, m in sorted(aim.items())))
        for door in fork:
            if door not in MUTATIONS and door in PER_EXCEPTION:
                if door in missing_file:
                    say(f"\n  ❔ НЕ ИЗМЕРЕНО {door}: файла спецификации "
                        f"{missing_file[door]} нет в дереве")
                    continue
                per_exc[door] = _measure_per_exception(
                    door, (census_result.get("excs_by_door") or {}).get(door),
                    repo_root, targets, restore, probes, timeout, say)
                continue
            if door not in MUTATIONS:
                no_spec.append(door)
                why = NO_SPEC_REASONS.get(door, "мутации не написано")
                say(f"\n  ❔ НЕ ИЗМЕРЕНО {door}: {why} — дверь остаётся в "
                    f"вилке СВЕРХУ, предметом не объявляется")
                continue
            if door in missing_file:
                say(f"\n  ❔ НЕ ИЗМЕРЕНО {door}: файла спецификации "
                    f"{missing_file[door]} нет в дереве — мутировать нечего, и "
                    f"это НЕ «не различает»")
                continue
            restore()
            rel, old, new = MUTATIONS[door]
            victim = targets[rel]
            src = victim.read_text()
            if src.count(old) != 1:
                anchor_errors[door] = src.count(old)
                say(f"\n  ❔ НЕ ПРИМЕНЕНА мутация {door}: якорь встречается в "
                    f"{rel} {src.count(old)} раз(а) — это НЕ «не различает»")
                continue
            victim.write_text(src.replace(old, new))
            say(f"\n=== МУТАЦИЯ двери {door} в {rel} (sha256 "
                f"{_sha(victim.read_bytes())[:12]}) ===")
            mutants[door] = sweep(probes, repo_root, timeout, door, say)
            restore()

        restore()
    finally:
        if opened:
            dm.close_window(str(repo_root))

    subject, distinguished = [], {}
    for door, rows in mutants.items():
        changed = [n for n in seeing if rows[n]["state"] != base[n]["state"]]
        if changed:
            distinguished[door] = changed
        else:
            subject.append(door)

    # ── поэкземплярная дверь: КОНЪЮНКЦИЯ (ADR-1263) ───────────────────────
    # Дверь измерена ТОЛЬКО когда различены ВСЕ её объявленные исключения.
    # Хоть одно не различено ⇒ дверь ПРЕДМЕТ, и это исключение НАЗВАНО: иначе
    # одна замеченная поломка из четырёх читалась бы как «дверь измерена», а
    # три остальных исхода не мерил бы никто.
    # Хоть одно НЕ ИЗМЕРЕНО (якорь · имя исключения · перепись молчит) ⇒
    # дверь остаётся в вилке СВЕРХУ: «мерки нет» и «мерка ничего не нашла» —
    # разные утверждения.
    per_exc_subject: dict[str, list[str]] = {}
    per_exc_unmeasured: dict[str, dict[str, str]] = {}
    for door, rows in (per_exc or {}).items():
        #: Вердикт поэкземплярной мутации выносится ЗДЕСЬ, а не в самой
        #: мутации: сравнивать мутанта можно только с БАЗОЙ и только голосами
        #: ВИДЯЩИХ проб, а то и другое известно после канарейки.
        for e, r in rows.items():
            if r.get("state") != "swept_sites":
                continue
            sites = r.get("sites") or {}
            for key, sr in sites.items():
                if sr.get("state") != "swept":
                    continue
                changed = [n for n in seeing
                           if sr["rows"][n]["state"] != base[n]["state"]]
                sr["by"] = changed
                sr["state"] = "distinguished" if changed else "subject"
            #: КОНЪЮНКЦИЯ ПО САЙТАМ (ADR-1266): исключение измерено только
            #: тогда, когда различён КАЖДЫЙ зов, в котором оно рождается.
            #: Хватало бы одного — и второй исход того же кода не мерил бы
            #: никто, ровно как до ADR-1263 не мерились три кода из четырёх.
            bad_sites = [k for k, sr in sites.items()
                         if sr.get("state") == "subject"]
            unm_sites = {k: str(sr.get("why", sr.get("state")))
                         for k, sr in sites.items()
                         if sr.get("state") not in ("subject", "distinguished")}
            r["subject_sites"] = bad_sites
            r["unmeasured_sites"] = unm_sites
            r["by"] = sorted({n for sr in sites.values()
                              for n in (sr.get("by") or [])})
            if bad_sites:
                r["state"] = "subject"
                r["why"] = (f"сайтов отказа {len(sites)}, не различён(ы) "
                            f"{', '.join(bad_sites)} — исход ЭТОГО зова не "
                            f"меряет никто")
            elif unm_sites:
                r["state"] = "site_unmeasured"
                r["why"] = (f"сайтов отказа {len(sites)}, НЕ ИЗМЕРЕНО "
                            f"{len(unm_sites)}: "
                            + "; ".join(f"{k} — {w}"
                                        for k, w in sorted(unm_sites.items())))
            else:
                r["state"] = "distinguished"
        bad = [e for e, r in rows.items() if r.get("state") == "subject"]
        unm = {e: r.get("why", "") for e, r in rows.items()
               if r.get("state") not in ("subject", "distinguished")}
        for e, r in rows.items():
            if r.get("state") == "distinguished":
                distinguished.setdefault(f"{door}::{e}", list(r.get("by") or []))
        if bad:
            per_exc_subject[door] = bad
            subject.append(door)
        elif unm:
            per_exc_unmeasured[door] = unm

    lo = len(subject)
    hi = (lo + len(no_spec) + len(anchor_errors) + len(missing_file)
          + len(per_exc_unmeasured))
    return {
        "repo_root": str(repo_root), "tool_root": str(tool_root),
        "axis": axis, "census": census_result["census"],
        "cli_sha256": pin_sha[CLI_REL],
        "pinned_sha256": dict(pin_sha),
        "fork_doors": fork, "probes": probes,
        "sees_named_tree": seeing, "blind_to_named_tree": blind,
        "base": base, "canary": canary, "mutants": mutants,
        "distinguished": distinguished, "subject": subject,
        "no_spec": no_spec, "no_spec_reasons":
            {d: NO_SPEC_REASONS.get(d, "мутации не написано") for d in no_spec},
        "anchor_errors": anchor_errors, "missing_file": missing_file,
        "per_exception": per_exc,
        "aim_canary": aim,
        "per_exception_subject": per_exc_subject,
        "per_exception_unmeasured": per_exc_unmeasured,
        "excs_by_door": dict(census_result.get("excs_by_door") or {}),
        "subject_low": lo, "subject_high": hi,
        # Вилка переписи ДО мутации — чтобы в отчёте было видно, что именно
        # схлопнули, а не только во что оно схлопнулось.
        "census_fork_doors": len(fork),
    }


def mutant_state(res: dict, door: str, probe: str) -> str:
    """Вердикт пробы под мутацией двери — из ТОЙ книги, где он лежит.

    Книг ДВЕ, и это не лишнее: дверь-уровневая мутация пишет в ``mutants``,
    поэкземплярная (ADR-1263) — в ``per_exception[дверь][исключение]["rows"]``,
    а в ``distinguished`` ключ у второй СОСТАВНОЙ (``дверь::исключение``).
    Печать, искавшая СОСТАВНОЙ ключ в ``mutants``, падала ``KeyError`` — и
    падала РОВНО в миг первого успеха поэкземплярной оси: пока ни одно
    исключение не было различено, ``distinguished`` составных ключей не
    содержал вовсе. Замер цикла #1433: первая различённая дверь
    (``push_file``, оба кода) уронила отчёт, то есть мера, написанная вилку
    СХЛОПЫВАТЬ, не умела напечатать схлопывание.

    Состояния нет ни в одной книге ⇒ НАЗВАННЫЙ третий исход (инв. #17), а не
    исключение и не пустая строка: читатель обязан отличить «вердикт такой» от
    «вердикта не нашли».
    """
    rows = res.get("mutants") or {}
    if door in rows:
        row = (rows.get(door) or {}).get(probe)
        if row:
            return str(row.get("state"))
    base_door, sep, rest = door.partition("::")
    if sep:
        exc = rest.split("@", 1)[0]
        per = ((res.get("per_exception") or {}).get(base_door) or {}).get(exc) or {}
        sites = per.get("sites") or {}
        #: Ключ, назвавший САЙТ, разрешается точно; ключ, назвавший только
        #: ИСКЛЮЧЕНИЕ, — агрегатом по сайтам. Отдать вердикт ПЕРВОГО сайта за
        #: ответ об исключении значило бы выдать один зов из двух за оба: ровно
        #: тот дефект, ради которого единицей меры стал сайт.
        if "@" in rest:
            row = ((sites.get(rest) or {}).get("rows") or {}).get(probe)
            if row:
                return str(row.get("state"))
        else:
            got = {k: ((sr.get("rows") or {}).get(probe) or {}).get("state")
                   for k, sr in sites.items()}
            got = {k: v for k, v in got.items() if v is not None}
            if len(got) == 1:
                return str(next(iter(got.values())))
            if got:
                return ("по САЙТАМ: "
                        + " · ".join(f"{k}={v}" for k, v in sorted(got.items())))
    return (f"НЕ ИЗМЕРЕНО: вердикта пробы {probe} под мутацией {door} нет ни в "
            f"книге дверей, ни в книге сайтов отказа")


def render(res: dict) -> str:
    axis = res.get("axis", AXIS_NAME)
    out = ["ВИЛКА ДВЕРЕЙ ДОСТАВКИ, СХЛОПНУТАЯ МУТАЦИЕЙ — различает ли проба дверь",
           f"  ОСЬ: {axis} ({AXES.get(axis, {}).get('why', '—')})  "
           f"(ВЫБОР НАПЕЧАТАН, не угадан)",
           f"  перепись оси: {res.get('census', '—')}",
           f"  дерево МЕРИТСЯ: {res['repo_root']}  (ВЫБОР НАПЕЧАТАН, не угадан)",
           f"  приборы ввезены из: {res['tool_root']}",
           f"  CLI доставки sha256 {res['cli_sha256'][:12]}",
           f"  запинованных файлов: {len(res.get('pinned_sha256') or {})} "
           f"({', '.join(sorted(res.get('pinned_sha256') or {}))})",
           f"  дверей в вилке переписи: {len(res['fork_doors'])} · "
           f"поднимающих проб: {len(res['probes'])}",
           f"  читают названное дерево: {len(res['sees_named_tree'])} "
           f"(канарейка) · слепы: {len(res['blind_to_named_tree'])}"]
    aim = res.get("aim_canary")
    if aim:
        out.append("  прицел ИЗМЕРЕН (трасса ↔ AST): "
                   + " · ".join(f"{f}: {m['ast']}=={m['traceback']}"
                                for f, m in sorted(aim.items())))
    for door, by in sorted(res["distinguished"].items()):
        out.append(f"  ✅ РАЗЛИЧАЮТ {door} ← {', '.join(by)}")
        for n in by:
            out.append(f"       {n}: база {res['base'][n]['state']} → "
                       f"мутант {mutant_state(res, door, n)}")
    for door in res["subject"]:
        bad = (res.get("per_exception_subject") or {}).get(door)
        if bad:
            excs = (res.get("excs_by_door") or {}).get(door) or []
            out.append(
                f"  🚨 ПРЕДМЕТ {door}: дверь ПРОГЛОТИЛА исключение "
                f"{', '.join(bad)} ({len(bad)} из {len(excs)} объявленных "
                f"переписью), и ни одна из {len(res['sees_named_tree'])} "
                f"видящих проб вердикта НЕ СМЕНИЛА — исход ЭТОГО кода не "
                f"меряет никто")
            continue
        out.append(f"  🚨 ПРЕДМЕТ {door}: дверь сломана в fail-OPEN, и ни одна "
                   f"из {len(res['sees_named_tree'])} видящих проб вердикта НЕ "
                   f"СМЕНИЛА — её исход не меряет никто")
    for door, rows in sorted((res.get("per_exception") or {}).items()):
        excs = (res.get("excs_by_door") or {}).get(door) or []
        n_sites = sum(len(r.get("sites") or {}) for r in rows.values())
        out.append(f"  — ПО ОДНОМУ САЙТУ ОТКАЗА {door} (исключений объявлено "
                   f"переписью {len(excs)}, сайтов ИЗМЕРЕНО {n_sites}): дверь "
                   f"измерена ТОЛЬКО при различении ВСЕХ сайтов ВСЕХ исключений")
        for exc, row in rows.items():
            sites = row.get("sites") or {}
            if row.get("state") == "distinguished":
                out.append(f"       ✅ {exc} (сайтов {len(sites)}, различены ВСЕ)"
                           f" ← {', '.join(row.get('by') or [])}")
            elif row.get("state") == "subject":
                out.append(f"       🚨 {exc}: {row.get('why', '')}")
            else:
                out.append(f"       ❔ {exc}: {row.get('why', row.get('state'))}")
            for key, sr in sorted(sites.items()):
                mark = {"distinguished": "✅", "subject": "🚨"}.get(
                    str(sr.get("state")), "❔")
                tail = (", ".join(sr.get("by") or [])
                        if sr.get("state") == "distinguished"
                        else str(sr.get("why", sr.get("state"))))
                out.append(f"          {mark} САЙТ {key} — {tail}")
    for door, rows in sorted((res.get("per_exception_unmeasured") or {}).items()):
        out.append(f"  ❔ НЕ ИЗМЕРЕНО {door}: предмета нет ни у одного "
                   f"исключения, но {len(rows)} остал(ось/ись) неизмеренным(и) "
                   f"— дверь держит ВЕРХ вилки, предметом не объявляется")
    for door in res["no_spec"]:
        why = (res.get("no_spec_reasons") or {}).get(door, "мутации не написано")
        out.append(f"  ❔ НЕ ИЗМЕРЕНО {door}: {why}")
    for door, rel in sorted((res.get("missing_file") or {}).items()):
        out.append(f"  ❔ НЕ ИЗМЕРЕНО {door}: файла спецификации {rel} нет в "
                   f"дереве — мутировать нечего")
    for door, n in sorted(res["anchor_errors"].items()):
        out.append(f"  ❔ НЕ ПРИМЕНЕНА {door}: якорь встречается {n} раз(а)")
    out.append(f"  ВИЛКА: предмет НЕ МЕНЬШЕ {res['subject_low']} и НЕ БОЛЬШЕ "
               f"{res['subject_high']}")
    if any(MUTATIONS[d][0] != CLI_REL for d in res.get("mutants") or {}):
        out.append("  граница КАНАРЕЙКИ: она ломает разбор CLI и доказывает "
                   "прозрачность ДЕРЕВА, а не КАЖДОГО файла — для двери, "
                   "живущей ВНЕ пушера, «проба читает это дерево» не влечёт "
                   "«проба читает ЭТОТ файл», и нулём это не считается")
    out.append("— прибор мутирует НАЗВАННОЕ дерево под объявленным окном "
               "(ADR-772) и возвращает байты со сверкой; карточек (инв. #14), "
               "data/, risk-логики и стоп-крана не трогает —")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True,
                    help="дерево, которое МУТИРУЕТСЯ. Обязателен: умолчание "
                         "означало бы мутацию дерева доставки")
    ap.add_argument("--tool-root", default=None,
                    help="дерево, откуда ввозятся приборы (умолчание — дерево "
                         "запущенного прибора, ADR-796); ПЕЧАТАЕТСЯ")
    ap.add_argument("--axis", choices=sorted(AXES), default=AXIS_NAME,
                    help="какая перепись ключует дверь: `name` — семья ИМЁН "
                         "(ADR-1245, умолчание, поведение прежних зовов не "
                         "меняется ни битом), `code` — КОД ОТКАЗА (ADR-1251). "
                         "ВЫБОР ПЕЧАТАЕТСЯ: ось, доставшаяся умолчанию молча, "
                         "превратила бы «дверь не в предмете» в «дверь "
                         "измерена»")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-delivery-tree", action="store_true",
                    help="осознанный обход запрета мутировать дерево прибора")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    tool_root = Path(args.tool_root).resolve() if args.tool_root else \
        Path(__file__).resolve().parent.parent

    if repo_root == tool_root and not args.allow_delivery_tree:
        print(f"НЕ ИЗМЕРЕНО: мутировать дерево запущенного прибора "
              f"({repo_root}) запрещено — долгий прогон, правящий исходники НА "
              f"МЕСТЕ, не живёт в дереве доставки "
              f"(.claude/rules/deployment.md § «БАЙТЫ, КОТОРЫЕ НЕ ЯВЛЯЮТСЯ "
              f"КОДОМ» п. 1). Осознанный обход: --allow-delivery-tree",
              file=sys.stderr)
        return EXIT_UNMEASURED
    if args.allow_delivery_tree and repo_root == tool_root:
        print("⚠️ ОБХОД ОБЪЯВЛЕН (--allow-delivery-tree): мутируется дерево "
              "запущенного прибора", file=sys.stderr)

    say = (lambda *a, **k: None) if args.json else print
    try:
        res = measure(repo_root, tool_root, timeout=args.timeout,
                      axis=args.axis, say=say)
    except NotMeasured as exc:
        payload = {"measured": False, "reason": str(exc), "axis": args.axis,
                   "repo_root": str(repo_root), "tool_root": str(tool_root)}
        print(json.dumps(payload, ensure_ascii=False, indent=1) if args.json
              else f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr if not args.json else sys.stdout)
        return EXIT_UNMEASURED

    res["measured"] = True
    print(json.dumps(res, ensure_ascii=False, indent=1) if args.json
          else "\n" + render(res))
    if res["subject_high"] > res["subject_low"]:
        return EXIT_UNMEASURED
    return EXIT_FINDINGS if res["subject"] else EXIT_EMPTY


if __name__ == "__main__":
    raise SystemExit(main())
