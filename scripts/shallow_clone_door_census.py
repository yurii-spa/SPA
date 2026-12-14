#!/usr/bin/env python3
"""Перепись населения класса «вопрос об ИСТОРИИ задан клону, способность которого не спрошена».

**Предмет.** `.claude/rules/deployment.md` § «поправка #1031» (ADR-918) и ADR-1225
называют один и тот же класс с двух сторон: прод-клон `~/Documents/SPA_Claude` и
КАЖДЫЙ его worktree **УСЕЧЕНЫ** (`rev-parse --is-shallow-repository` = `true`), и на
усечённом графе `merge-base --is-ancestor` отвечает «не предок», `--contains` —
«содержит только эта ветка», а `log --raw <база> -- <путь>` — коротким списком, —
**всё это кодом возврата 0 и без единого предупреждения**. Ошибка идёт в ОПАСНУЮ
сторону: усечение не прячет дефект, а РОЖДАЕТ его (замер #1390: шаг 0a объявил
`НЕ ДОСТАВЛЕНО (5)`, и 5 из 5 находок были ЛОЖНЫ).

**Чего не было — ЗАМЕРА населения, и нулём это не считалось.** Карточка
`inbox-izmerit-naselenie-klassa-usechennyi-klon` держала вилку **2…30**: двух
носителей нашли РУКАМИ, а грубая ось («файл зовёт граф-зависимую подкоманду
литералом») дала 28 при поверхности 44 и врала в ОБЕ стороны — завышала (не каждый
`git branch` есть вопрос о достижимости) и ЗАНИЖАЛА, потому что
`scripts/check_memory_in_git.py` зовёт дверь ЧЕРЕЗ ВВОЗ и в грубую ось не попал вовсе.

**Что отвечает эта перепись.**

* Поверхность — **ВХОД** (`--surface-root`, повторяемый), и выбор ПЕЧАТАЕТСЯ. Корень
  без ни одного `*.py` — **ТРЕТИЙ исход**, а не ноль (урок ADR-1219: `landing` с нулём
  и `scripts` с нулём давали ОДИН ноль и были разными утверждениями).
* Хоп через ввоз виден **ОДИН**: файл, ввозящий дверь, которая сама спрашивает историю,
  числится носителем — ровно тот член, что терялся у грубой оси. Второй хоп НЕ ИЗМЕРЕН
  и нулём не считается (та же граница, что у сторожа претензии `injected-clock`).
* **Хоп судится ПОФУНКЦИОНАЛЬНО, и спрос способности САМОЙ дверью снимает ввозящего с
  НИЖНЕЙ границы (ADR-1242).** Прежняя редакция делала `subject` всякого, кто дверь
  только ВВОЗИТ и сам способность не спрашивает, — и тем приглашала ВТОРОЙ гейт на одно
  утверждение, то есть избыточность, которую ADR-1237 измерил и СНЯЛ. Замер #1410 на
  чистой вершине: из 26 `subject` восемь были носителями ТОЛЬКО из-за хопа, и у семи
  дверь способность спрашивает.
* Исходы различимы (инв. #17): `subject` (спрашивает, способность НЕ спрошена) ·
  `guarded` (спрашивает И спрашивает способность — носитель НАЗВАН, но закрыт) ·
  **`delegated`** (своего вопроса нет, а ввезённая дверь спрашивает способность САМА —
  на пути ИМЕННО этого имени, доказано разбором её исходника) · `weak` (зовёт
  граф-способную подкоманду без признака достижимости — кандидат ВЕРХНЕЙ границы, а не
  находка) · `no_question` · **`unparsed`** с причиной.
* Ответ — **ВИЛКА**: снизу `subject`, сверху `subject + weak + unparsed + delegated`.
  Скаляром население этого класса не является, и первая же попытка назвать его числом
  ошиблась вдесятеро. Поправка ADR-1242 двигает ТОЛЬКО нижнюю границу (замер #1410:
  **26…136 → 22…136**): чистым не объявлен ни один файл, верхняя граница не сдвинулась
  ни на одного.
* **Мерка способности двери ОБЯЗАНА быть пофункциональной, и мерка «признак есть в
  МОДУЛЕ двери» НЕ ГОДИТСЯ — это замер, а не осторожность.** Признак, стоящий в ДРУГОЙ
  функции модуля, способности на пути ввезённого имени не доказывает, и у класса есть
  ровно такой живой член: `check_undelivered_work.origin_blob_history` спрашивает её
  ТОЛЬКО когда зовущий передал измеренный `source=`, а при `source=None` ведёт себя
  «ПРЕЖНИМ поведением байт в байт». Сними шов у второго носителя ADR-1225
  (`scripts/check_memory_in_git.py`) — и модульная мерка объявила бы ОБЪЯВЛЕННОГО ЧЛЕНА
  не-носителем, то есть СПРЯТАЛА бы доказанный долг. Нашёл это не разбор, а
  положительный контроль пробы приёмки
  (`test_removing_the_seam_from_the_second_carrier_redens`), и до него поправка девять
  минут выглядела верной.
* Поэтому слабый признак НЕ СНИМАЕТ ничего и только **НАЗЫВАЕТ** слабое место находки
  (`hops_weak_door`, печатается прямо при носителе). У трёх носителей дерева
  способность действительно приезжает ЗНАЧЕНИЕМ (`capability=_history_capability`) или
  готовым фактом (`a["shallow"]`), и там находка ЗАВЫШЕНА; статика одного хопа эти два
  случая не различает, а из двух ошибок выбирается та, что не прячет долг (инв. #2).
  Население «находка завышена» НЕ ИЗМЕРЕНО и нулём не считается — названы 3 кандидата.
* **Собственный шов файла СТАРШЕ рассуждения о его хопе.** Первая редакция поправки
  ставила новые роды впереди и увела в ВЕРХНЮЮ границу три файла, которые способность
  спрашивают сами (ввоз `pick_lineage_repo` и есть её спрос): вилка выросла 136 → 139.
  Поправка, раздувающая верхнюю границу, — такая же ложь о классе, как завышенная
  нижняя.

**Контроль ПОВЕРХНОСТИ, а не только вердикта.** Известные члены класса объявлены
поимённо (`KNOWN_MEMBERS`): потерян хоть один ⇒ перепись **ОТКАЗЫВАЕТ** кодом 2.
Мерка, теряющая известного члена, сообщает не о мире, а о себе (дословно урок ADR-1074,
где форма «тест САМ перечисляет каталог» находила 1 из 3 известных членов).

**Чего перепись НЕ отвечает.** «Красен сегодня» мерой класса не является: вопрос о
коммите, который ещё не уехал за границу усечения, сегодня отвечается ВЕРНО и остаётся
бомбой (предмет ADR-1225 был зелёным до 09.12). Дифференциальный прогон (поверхность
дважды — в усечённом клоне и в полном) эта перепись НЕ заменяет: она статическая, и
её ответ — о НАЛИЧИИ вопроса без спроса способности, а не о смене вердикта. Она не
судит ОСМЫСЛЕННОСТЬ шва: файл, спросивший способность и выбросивший ответ, числится
`guarded`.

**Чего НЕ отвечает поправка ADR-1242.** Род `delegated` утверждает, что способность
спрашивает ввезённая функция, а НЕ что она спрашивает её ВЕРНО: дверь, спросившая
способность и выбросившая ответ, по-прежнему числится закрытой (та же граница, что у
`guarded`). Хоп виден ОДИН: дверь, ввезённая ЧЕРЕЗ посредника, этой мерой не
прослеживается. Код возврата по-прежнему говорит о НИЖНЕЙ границе: `subject` пуст при
непустом `delegated`/`weak` даст **0**, и читать это как «класс закрыт» нельзя —
верхняя граница печатается строкой рядом.

Коды возврата: **0** — `subject` пуст · **1** — население НАЗВАНО (есть `subject`) ·
**2** — НЕ ИЗМЕРЕНО (потерян известный член · ни одного `*.py` ни под одним корнем ·
корень не читается).

ADVISORY: прибор только ЧИТАЕТ — ни risk-логики, ни стоп-крана, ни `data/`, ни
карточек, ни `landing/` он не трогает и глубину ни одного клона не поднимает.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[1]

#: Корни поверхности по умолчанию. Это УМОЛЧАНИЕ, а не охват класса: оно ПЕЧАТАЕТСЯ,
#: и назвать другой корень можно входом (`--surface-root`).
SURFACE_ROOTS_DEFAULT = ("scripts", "spa_core")

#: Литералы, по которым вопрос ТОЧНО о достижимости/истории. Подкоманда сама по себе
#: граф-способной быть может и вопросом о достижимости не быть (`git log -1` о вершине);
#: признак нужен ИМЕННО достижимости.
STRICT_SUBCOMMANDS = frozenset({"merge-base", "rev-list", "describe"})
STRICT_FLAGS = frozenset({"--is-ancestor", "--contains", "--no-walk=unsorted"})
#: Эти флаги делают `log` вопросом об ИСТОРИИ пути, а не о вершине.
LOG_HISTORY_FLAGS = frozenset({"--raw", "--all", "--follow", "--reverse", "--format=%H"})

#: Подкоманды, чей ответ ЗАВИСИТ от графа, но сам зов признака достижимости не несёт.
#: Это верхняя граница вилки, а НЕ находка.
WEAK_SUBCOMMANDS = frozenset({"log", "branch", "for-each-ref", "tag", "merge-tree",
                              "shortlog", "rev-parse"})

#: Чем спрашивают СПОСОБНОСТЬ клона. Единственная измеряющая дверь —
#: `spa_core.monitoring.acceptance_tree_lineage.history_completeness`; остальное —
#: её законные обёртки и прямой литерал.
#:
#: Перечень РАЗРЕШЁННЫЙ, а разрешённый перечень мутацией не судится (урок
#: `an-allow-list-is-invisible-to-mutation`): дописанное сюда имя объявляет носителя
#: починенным, ничего не измерив. Поэтому у перечня есть СВОЙ сторож —
#: `spa_core/tests/test_reap_committed_paths_graph_door.py::CapabilityMarkersReachTheDoor`:
#: каждое имя-обёртка обязано ДОХОДИТЬ до единственной двери, и доказывается это разбором
#: её исходника, а не записью здесь. `_clone_can_enumerate` (ADR-1233) добавлен ADR-1234
#: и этим сторожем проверен.
#:
#: Этот же сторож на первом прогоне нашёл в перечне МЁРТВОЕ имя `is_shallow_repository`:
#: в репозитории нет НИ ОДНОГО его определения (замер #1400), то есть оно не подкреплено
#: ничем и ждало автора, который назовёт так свою функцию БЕЗ двери внутри — и будет
#: объявлен починенным. Снятие ИЗМЕРЕНО и вердикт не сдвинуло: на одном дереве с именем и
#: без него счёт совпал (`guarded` 28 · `subject` 27 · `weak` 115 · `no_question` 5798),
#: то есть ни один носитель на него не опирался. Это УСИЛЕНИЕ перечня, а не ослабление
#: проверки: путей заявить способность стало на один меньше. Прямой литерал
#: `--is-shallow-repository` остаётся — он измеряет ЗОВ, а не имя.
CAPABILITY_MARKERS = ("--is-shallow-repository", "history_completeness",
                      "pick_lineage_repo", "blob_history_source",
                      "_clone_can_enumerate", "pick_history_clone")

#: Единственная дверь способности, до которой обязано доходить КАЖДОЕ имя-обёртка
#: перечня выше. Объявлена здесь, а не в сторожe: перечень и правило его принятия
#: суть одно утверждение, и разойдись они — сторож пускал бы через себя ровно те
#: имена, из-за которых написан.
SINGLE_CAPABILITY_DOOR = "history_completeness"

#: Известные члены класса — ОБЪЯВЛЕНЫ, и потеря любого есть отказ переписи.
#: Состояние тут НЕ ЗАКРЕПЛЕНО (носитель может быть починен, и это ЖЕЛАЕМОЕ движение):
#: закреплено только то, что перепись ОБЯЗАНА его УВИДЕТЬ как носителя вопроса.
KNOWN_MEMBERS = (
    "scripts/check_undelivered_work.py",   # шаг 0a, шов поставлен ADR-1225
    "scripts/check_memory_in_git.py",      # шаг 0c, ВВОЗИТ дверь — грубая ось его теряла
    "scripts/reap_stale_worktrees.py",     # своя копия `_origin_blob_history`
    "spa_core/monitoring/acceptance_tree_lineage.py",  # сама дверь способности
)


class Unmeasured(Exception):
    """Ответа о классе НЕ ВЫДАЁТСЯ: предпосылка переписи не обеспечена."""


# ── разбор одного файла ──────────────────────────────────────────────────────

def _split_literals(node: ast.AST) -> tuple[list[str], list[str]]:
    """(argv-литералы, СЛОВАРНЫЕ литералы) этого зова — ОДИН обход, две роли.

    Контейнер разбирается НАМЕРЕННО: `subprocess.run(["git", "-C", root, "merge-base",
    …])` отдаёт подкоманду элементом списка, и «литералы только в аргументах» потеряли
    бы ровно эту форму.

    **Поправка ADR-1235 (цикл #1401), найденная на СВОЁМ предмете.** Прежняя редакция
    обходила аргументы `ast.walk`-ом целиком и отвечала на вопрос «встречается ли слово
    где-нибудь внутри аргументов», а не «передаёт ли этот зов такую подкоманду git».
    Литерал, стоящий СРАВНИВАЕМЫМ значением, — это СЛОВАРЬ самой меры, а не argv:

        next((t for t in tokens if t in ("rev-parse", "merge-base", "log")), None)
        any(a.value == "log" for a in args)

    Ни один из этих зовов git не запускает и клона не спрашивает — спрашивать у него
    способность нечего. Ошибка шла в сторону НАХОДКИ (замер 10.12: `subject` 27 против
    истинных 26, и ложным носителем оказался `scripts/python_git_ref_provenance.py` —
    ПРИБОР, которым гейт ADR-1112 судит КАЖДУЮ доставку; «починка» верного кода правила
    бы дверь доставки на выдуманной предпосылке).

    Граница УЗКАЯ намеренно: исключаются только литералы-`comparators` сравнения.
    Спуск в генераторы и лямбды НЕ запрещён — форма `[*base, "rev-list", *flags]`
    и argv, собранный пониманием списка, остаются argv (замер: 76 строгих и 453 слабых
    метки argv не изменились ни одной).

    Пропущенный литерал НЕ исчезает молча: он возвращается второй половиной пары и
    доходит до читателя отдельной строкой — «посмотрели и это не вопрос» обязано быть
    отличимо от «не посмотрели» (инв. #17).
    """
    argv: list[str] = []
    vocab: list[str] = []

    def walk(sub: ast.AST, *, compared: bool) -> None:
        if isinstance(sub, ast.Constant):
            if isinstance(sub.value, str):
                (vocab if compared else argv).append(sub.value)
            return
        inner = compared or isinstance(sub, ast.Compare)
        for child in ast.iter_child_nodes(sub):
            walk(child, compared=inner)

    for arg in list(getattr(node, "args", ())) + [kw.value for kw in
                                                  getattr(node, "keywords", ())]:
        walk(arg, compared=False)
    return argv, vocab


def _literals(node: ast.AST) -> list[str]:
    """Литералы, стоящие ЭЛЕМЕНТОМ argv этого зова (единственная дверь — выше)."""
    return _split_literals(node)[0]


def _is_strict_question(lits: list[str]) -> str | None:
    """Признак ИМЕННО достижимости в этом зове — или None."""
    for lit in lits:
        if lit in STRICT_SUBCOMMANDS:
            return lit
        if lit in STRICT_FLAGS or lit.startswith("--contains"):
            return lit
    if "log" in lits:
        for lit in lits:
            if lit in LOG_HISTORY_FLAGS or ".." in lit:
                return f"log {lit}"
    return None


def _is_weak_question(lits: list[str]) -> str | None:
    for lit in lits:
        if lit in WEAK_SUBCOMMANDS:
            return lit
    return None


def _imported_names(tree: ast.AST) -> dict[str, str]:
    """{локальное имя → модуль, откуда ввезено}. Нужен ОДИН хоп, не граф зовов."""
    out: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                out[alias.asname or alias.name] = node.module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                out[alias.asname or alias.name.split(".")[0]] = alias.name
    return out


def _capability_asked(tree: ast.AST) -> list[str]:
    """Чем этот модуль спрашивает СПОСОБНОСТЬ клона — по AST, а не по подстроке.

    **Поправка, найденная на своей же сцене (цикл #1391).** Первая редакция считала
    `[m for m in CAPABILITY_MARKERS if m in src]`, то есть подстрокой, — и сцена «шов
    СНЯТ» осталась `guarded`, потому что имя двери продолжало упоминаться в
    ДОКСТРИНГЕ. Это ровно форма, запрещённая ADR-333: мерка проходила по тексту и
    отвечала о нём, а не о предмете, причём в сторону «чисто» — то есть тише красного.

    Способность СПРОШЕНА, если имя двери стои́т ИМЕНЕМ (`Name`/`Attribute`) либо
    ВВЕЗЕНО (`ImportFrom`), либо если литерал `--is-shallow-repository` стои́т
    АРГУМЕНТОМ зова. Упоминание в строке — не спрос.
    """
    asked: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in CAPABILITY_MARKERS:
            asked.add(node.id)
        elif isinstance(node, ast.Attribute) and node.attr in CAPABILITY_MARKERS:
            asked.add(node.attr)
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in CAPABILITY_MARKERS:
                    asked.add(alias.name)
        elif isinstance(node, ast.Call):
            if "--is-shallow-repository" in _literals(node):
                asked.add("--is-shallow-repository")
    return sorted(asked)


def marker_reaches_door(marker: str, root: "Path",
                        door: str = SINGLE_CAPABILITY_DOOR) -> dict:
    """Есть ли в ДЕРЕВЕ определение `marker`, чьё тело зовёт единственную дверь `door`.

    Разрешённый перечень `CAPABILITY_MARKERS` мутацией не судится: имя, дописанное в
    него, объявляет носителя починенным, ничего не измерив. Поэтому у перечня есть
    свой сторож, и вопрос ему задаёт ЭТА дверь — одна на сторожа и на пробу
    приёмки. Своя копия у любого из них означала бы, что перечень принимается по
    двум разным правилам.

    **Охват — ПЕРЕЧИСЛЕНИЕ дерева, а не список путей (класс ADR-1219, находка цикла
    #1442).** Прежняя редакция сторожа разбирала ПЯТЬ файлов, названных поимённо
    (`acceptance_tree_lineage.py`, `push_base_provenance.py`, `acceptance_tree.py`,
    `check_undelivered_work.py`, `check_memory_in_git.py`), и шов, живущий ШЕСТЫМ
    (`spa_core/owner_queue/origin_view.pick_history_clone`, канонический шов
    ADR-1227 и всей цепи ADR-1267…1271), не находился ВООБЩЕ. Цена ИЗМЕРЕНА: имя
    нельзя было дописать в перечень, не покрасив сторожа, поэтому перепись не
    засчитывала НИ ОДНУ починку каноническим швом — носителей 22 до правки
    `scripts/memory_backup.py` и 22 после.

    Отсев по тексту (`"def <имя>"`) — ДЕШЁВЫЙ ОТБОР, а не вердикт: решает разбор AST.
    Исходы различимы (инв. #17): ``reaches`` (определение НАЙДЕНО и путь НАЗВАН) ·
    ``unreached`` (перечисление прошло, определения с зовом двери нет) ·
    ``unmeasured`` (перечисление дало НОЛЬ файлов · кандидат не прочитан · кандидат
    не разбирается) — и последнее НЕ выдаётся за «не доходит».
    """
    root = Path(root)
    if not root.is_dir():
        return {"state": "unmeasured", "marker": marker, "scanned": 0,
                "reason": f"корня нет на диске либо он не каталог: {root}"}
    needle = f"def {marker}"
    scanned = 0
    unreadable: list[str] = []
    unparsed: list[str] = []
    candidates: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            unreadable.append(f"{path}: {type(exc).__name__}: {exc}")
            continue
        scanned += 1
        if needle not in text:
            continue
        rel = str(path.relative_to(root)) if _within(path, root) else str(path)
        candidates.append(rel)
        try:
            tree = ast.parse(text)
        except SyntaxError as exc:
            unparsed.append(f"{rel}: не разбирается ({exc.msg}, строка {exc.lineno})")
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name != marker:
                continue
            if door in ast.dump(node):
                return {"state": "reaches", "marker": marker, "path": rel,
                        "scanned": scanned, "candidates": candidates}
    if scanned == 0:
        return {"state": "unmeasured", "marker": marker, "scanned": 0,
                "reason": f"перечисление дерева {root} дало НОЛЬ файлов `*.py` — "
                          f"сторож мерил бы НИЧЕГО"}
    if unparsed:
        return {"state": "unmeasured", "marker": marker, "scanned": scanned,
                "candidates": candidates,
                "reason": "кандидат(ы) с определением имени НЕ РАЗОБРАНЫ: "
                          + "; ".join(unparsed)}
    if unreadable:
        return {"state": "unmeasured", "marker": marker, "scanned": scanned,
                "candidates": candidates,
                "reason": "байты файлов дерева НЕ ПРОЧИТАНЫ: " + "; ".join(unreadable)}
    return {"state": "unreached", "marker": marker, "scanned": scanned,
            "candidates": candidates,
            "reason": (f"определения `{marker}`, чьё тело зовёт `{door}`, в дереве "
                       f"{root} нет ни одного (файлов разобрано {scanned}, "
                       f"кандидатов {len(candidates)})")}


def _asking_functions(tree: ast.AST) -> set[str]:
    """Функции модуля, чьё СОБСТВЕННОЕ тело спрашивает об истории.

    **Это не то же, что «функция живёт в модуле, где вопрос есть».** Первая редакция
    переписи числила дверью КАЖДУЮ функцию носящего модуля, и ввоз обычного запускателя
    `_git` читался как наследование вопроса — 45 носителей, среди которых
    `scripts/adr_number.py`. Мерка, у которой «модуль» подменяет «функцию», отвечает о
    соседстве, а не о предмете.

    Внутри модуля делегирование прослеживается **до неподвижной точки** (функция,
    зовущая локальную функцию-дверь, тоже дверь); хоп ЧЕРЕЗ ВВОЗ при этом ровно ОДИН,
    и за ним НЕ ИЗМЕРЕНО — нулём это не считается.
    """
    bodies: dict[str, ast.AST] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            bodies[node.name] = node

    asking: set[str] = set()
    calls: dict[str, set[str]] = {}
    for name, node in bodies.items():
        local: set[str] = set()
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Call):
                continue
            if _is_strict_question(_literals(sub)) is not None:
                asking.add(name)
            target = sub.func
            if isinstance(target, ast.Name):
                local.add(target.id)
            elif isinstance(target, ast.Attribute):
                local.add(target.attr)
        calls[name] = local

    changed = True
    while changed:
        changed = False
        for name, local in calls.items():
            if name not in asking and local & asking:
                asking.add(name)
                changed = True
    return asking


def _capability_functions(tree: ast.AST) -> set[str]:
    """Функции модуля, чьё СОБСТВЕННОЕ тело спрашивает СПОСОБНОСТЬ клона.

    Зеркало :func:`_asking_functions`, и написано оно по той же причине: «модуль, где
    признак способности встречается» и «функция, которая его спрашивает» — РАЗНЫЕ
    утверждения, а первая редакция ответа о хопе (ADR-1242, замер цикла #1410) мерила
    МОДУЛЬ. Цена подмены ИЗМЕРЕНА и она в ОПАСНУЮ сторону: модульная мерка объявляла
    дверь спрашивающей у **7** ввозящих, пофункциональная — у **4**; три разницы —
    `deployment_drift_monitor.run_deployment_drift_monitor`, его же
    `check_deployment_drift` и `shell_git_cd_repo_identity.histories_intersect`, и ни
    у одной способность на пути ввезённого имени НЕ ДОКАЗАНА. Грубая мерка объявила бы
    их чистыми, то есть СПРЯТАЛА бы долг — ровно то, против чего перепись написана, и
    у класса есть живой член ровно такой формы (`origin_blob_history` спрашивает
    способность только при переданном `source=`).

    Делегирование внутри модуля прослеживается до неподвижной точки по ЗОВАМ. Признак,
    переданный ЗНАЧЕНИЕМ (`capability=_history_capability`) либо приехавший готовым
    фактом (`histories_intersect(a, b)` читает уже измеренный `a["shallow"]`), этой
    мерой НЕ прослеживается — и такой хоп обязан стать ТРЕТЬИМ исходом, а не «нет».
    """
    bodies: dict[str, ast.AST] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            bodies[node.name] = node

    asking: set[str] = set()
    calls: dict[str, set[str]] = {}
    for name, node in bodies.items():
        local: set[str] = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name) and sub.id in CAPABILITY_MARKERS:
                asking.add(name)
            elif isinstance(sub, ast.Attribute) and sub.attr in CAPABILITY_MARKERS:
                asking.add(name)
            if not isinstance(sub, ast.Call):
                continue
            if "--is-shallow-repository" in _literals(sub):
                asking.add(name)
            target = sub.func
            if isinstance(target, ast.Name):
                local.add(target.id)
            elif isinstance(target, ast.Attribute):
                local.add(target.attr)
        calls[name] = local

    changed = True
    while changed:
        changed = False
        for name, local in calls.items():
            if name not in asking and local & asking:
                asking.add(name)
                changed = True
    return asking


def inspect_file(path: Path, rel: str) -> dict:
    """Что этот файл спрашивает и спрашивает ли способность клона.

    Нечитаемость и неразбираемость — ТРЕТИЙ исход с названной причиной, а не «вопроса
    нет»: молчание сделало бы «не измерено» неотличимым от «чисто».
    """
    try:
        src = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {"path": rel, "state": "unparsed",
                "reason": f"байты не прочитаны ({type(exc).__name__}: {exc})"}
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return {"path": rel, "state": "unparsed",
                "reason": f"не разбирается ({exc.msg}, строка {exc.lineno})"}

    strict: list[str] = []
    weak: list[str] = []
    # ИМЕНА дверей, которым передан измеренный `source=`, а не «где-то в файле есть
    # такой аргумент». Первая редакция ставила один флаг на ФАЙЛ, и зов
    # `classify(..., source=source)` объявлял закрытым хоп к СОВСЕМ ДРУГОЙ двери —
    # сцена «шов снят» оставалась зелёной. Та же подмена «файл» вместо «зов», что и
    # у хопа, только с другой стороны.
    source_to: set[str] = set()
    # Литералы, которые ПРЕЖНЯЯ редакция зачла бы вопросом, а ADR-1235 отбросил как
    # СЛОВАРЬ меры. Считаются и НАЗЫВАЮТСЯ: молча отброшенный литерал сделал бы
    # «посмотрели и это не вопрос» неотличимым от «не посмотрели» (инв. #17).
    vocabulary: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if any(kw.arg == "source" for kw in node.keywords):
            fn = node.func
            called = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", None)
            if called:
                source_to.add(called)
        lits, vocab = _split_literals(node)
        mark = _is_strict_question(lits)
        if mark is not None:
            strict.append(f"{mark}:{node.lineno}")
            continue
        mark = _is_weak_question(lits)
        if mark is not None:
            weak.append(f"{mark}:{node.lineno}")
            continue
        # Вопроса в argv нет. Был ли он в СЛОВАРЕ — отдельное наблюдение: именно оно
        # отличает «мера исправлена» от «мера ослеплена».
        dropped = (_is_strict_question(vocab) or _is_weak_question(vocab))
        if dropped is not None:
            vocabulary.append(f"{dropped}:{node.lineno}")

    capability = _capability_asked(tree)
    return {"path": rel, "state": None, "strict": strict, "weak": weak,
            "vocabulary": vocabulary,
            "capability": capability, "doors": sorted(_asking_functions(tree)),
            "capability_doors": sorted(_capability_functions(tree)),
            "imports": _imported_names(tree), "source_to": sorted(source_to)}


# ── перепись ─────────────────────────────────────────────────────────────────

def _within(path: Path, root: Path) -> bool:
    """Лежит ли путь внутри корня. Вопрос задаётся ПУТЯМ, а не исключению."""
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def collect_surface(repo_root: Path, surface_roots) -> tuple[list[tuple[Path, str]], list[dict]]:
    """Файлы поверхности и ОТЧЁТ о каждом объявленном корне.

    Корень без ни одного `*.py` объявляется отдельной строкой: «корень пуст» и
    «корня нет» — РАЗНЫЕ утверждения, и склеить их в ноль значило бы повторить
    дефект, который ADR-1219 нашёл у константного охвата.
    """
    files: list[tuple[Path, str]] = []
    roots: list[dict] = []
    for name in surface_roots:
        base = (repo_root / name) if not Path(name).is_absolute() else Path(name)
        # Вопрос «внутри ли» задаётся РАЗРЕШЁННЫМ путям, иначе он про НАПИСАНИЕ: на
        # macOS `/var` есть ссылка на `/private/var`, дерево разрешается
        # (`repo_root.resolve()`), и несимметричное разрешение объявило бы ВНЕ ДЕРЕВА
        # корень, лежащий внутри него. Разрешается при этом ПУТЬ ФАЙЛА (`q.resolve()`
        # ниже) — ОДНОЙ дверью, а не двумя. Разрешать ЕЩЁ И корень было бы ИЗБЫТОЧНЫМ
        # гейтом, и избыточность тут не теоретическая, а ИЗМЕРЕННАЯ (ADR-1237, цикл
        # #1405): пока разрешались ОБА, мутации «корень не разрешается» и «путь файла
        # не разрешается» ВЫЖИВАЛИ каждая по одиночке — вторая страховала первую, и ни
        # одна сцена не могла их различить ПО ПОСТРОЕНИЮ. Избыточный гейт СНИМАЮТ, а не
        # обставляют сценой: после снятия та же сцена со ссылкой УБИВАЕТ снятие
        # `q.resolve()` (замер: 19 passed → 10 failed).
        if not base.exists():
            roots.append({"root": str(name), "state": "absent",
                          "reason": f"корня нет на диске: {base}"})
            continue
        if not base.is_dir():
            roots.append({"root": str(name), "state": "not_a_dir",
                          "reason": f"объявленный корень не каталог: {base}"})
            continue
        found = sorted(p for p in base.rglob("*.py") if p.is_file())
        if not found:
            roots.append({"root": str(name), "state": "no_python",
                          "reason": f"под корнем {base} нет ни одного *.py — "
                                    f"это ТРЕТИЙ исход, а не ноль носителей"})
            continue
        # Адресация переписи — путь ОТНОСИТЕЛЬНО дерева: по нему сверяется объявленный
        # член, по нему же читатель узнаёт файл. Корень, лежащий ВНЕ дерева, этой
        # адресации не имеет вовсе, и прежняя редакция подставляла тут АБСОЛЮТНЫЙ путь
        # (`except ValueError: rel = str(p)`) — молча. Цена подстановки измерена
        # (ADR-1237): ни один ключ больше не совпадал с объявленным членом, и контроль
        # поверхности объявлял ПОТЕРЮ МЕРКИ у ВСЕХ ЧЕТЫРЁХ, то есть отправлял чинить
        # разборщик вместо зова. Это ТРЕТИЙ исход с НАЗВАННОЙ причиной, а не ключ.
        outside = [q for q in found if not _within(q.resolve(), repo_root)]
        if outside:
            roots.append({"root": str(name), "state": "outside_repo",
                          "files": len(found),
                          "reason": f"корень поверхности {base} лежит ВНЕ дерева "
                                    f"{repo_root}: путь относительно дерева у его "
                                    f"файлов не определён, поэтому ни объявленный член, "
                                    f"ни читатель их не адресуют. Назови ОБА входа "
                                    f"одним деревом: --repo-root {base}"})
            continue
        roots.append({"root": str(name), "state": "measured", "files": len(found)})
        for q in found:
            files.append((q, q.resolve().relative_to(repo_root).as_posix()))
    return files, roots


def run_census(repo_root: Path, surface_roots=SURFACE_ROOTS_DEFAULT,
               known=KNOWN_MEMBERS) -> dict:
    repo_root = Path(repo_root).resolve()
    files, roots = collect_surface(repo_root, surface_roots)
    # Корень ВНЕ дерева — отказ со СВОЕЙ причиной, и он стои́т ПЕРЕД контролем члена
    # НАМЕРЕННО: иначе первым заговорит контроль поверхности и скажет «перепись
    # потеряла члена» — утверждение О МЕРКЕ, которого замер не делал (ADR-1237).
    outside = [r for r in roots if r["state"] == "outside_repo"]
    if outside:
        raise Unmeasured(
            "корень поверхности лежит ВНЕ дерева, о котором спрашиваем — ответа о "
            "классе НЕ ВЫДАЁТСЯ (это НЕ потеря мерки): "
            + " · ".join(r["reason"] for r in outside))
    if not files:
        raise Unmeasured(
            "ни одного `*.py` ни под одним объявленным корнем — о классе НЕ СКАЗАНО "
            "НИЧЕГО: " + " · ".join(f"{r['root']} — {r.get('reason', r['state'])}"
                                    for r in roots))

    raw = {rel: inspect_file(p, rel) for p, rel in files}

    # ОДИН хоп: какие модули поверхности несут дверь, спрашивающую историю, и каким
    # именем её оттуда ввозят. Модуль адресуется и как `spa_core.x.y`, и как `y`
    # (скрипты кладут `scripts/` на sys.path и ввозят по короткому имени).
    doors: dict[str, set[str]] = {}
    for rel, info in raw.items():
        if info["state"] == "unparsed" or not info["doors"]:
            continue
        mod_dotted = rel[:-3].replace("/", ".")
        for key in (mod_dotted, mod_dotted.split(".")[-1]):
            doors.setdefault(key, set()).update(info["doors"])

    # ПОФУНКЦИОНАЛЬНЫЙ ответ двери о СПОСОБНОСТИ и ОТДЕЛЬНО — спрашивает ли её модуль
    # ХОТЬ ГДЕ-ТО (ADR-1242). Два вопроса, а не один, и ВЕС у них РАЗНЫЙ: первый
    # снимает ввозящего с НИЖНЕЙ границы, второй не снимает НИЧЕГО и только НАЗЫВАЕТ,
    # где у находки слабое место. Почему именно так — см. `cap_modules` ниже.
    cap_doors: dict[str, set[str]] = {}
    cap_modules: dict[str, bool] = {}
    for rel, info in raw.items():
        if info["state"] == "unparsed":
            continue
        mod_dotted = rel[:-3].replace("/", ".")
        for key in (mod_dotted, mod_dotted.split(".")[-1]):
            cap_doors.setdefault(key, set()).update(info.get("capability_doors") or ())
            cap_modules[key] = cap_modules.get(key, False) or bool(info["capability"])

    entries: list[dict] = []
    for rel, info in sorted(raw.items()):
        if info["state"] == "unparsed":
            entries.append(info)
            continue
        hops: list[str] = []
        closed: list[str] = []
        delegated: list[str] = []
        weak_door_hops: list[str] = []
        for local, module in info["imports"].items():
            names = doors.get(module)
            if not (names and local in names and rel[:-3].replace("/", ".") != module):
                continue
            # Хоп НЕЙТРАЛИЗОВАН, если ИМЕННО эта дверь получила измеренный `source=`.
            # Судить по наличию такого аргумента где-либо в файле значило бы закрывать
            # один хоп чужим швом.
            if local in info["source_to"]:
                closed.append(f"{module}.{local}")
                continue
            # Спрашивать способность на ЭТОЙ стороне, когда её спрашивает сама
            # ввезённая функция, значит ставить ВТОРОЙ гейт на одно утверждение —
            # ровно избыточность, которую ADR-1237 измерил и СНЯЛ. Поэтому такой
            # ввозящий носителем НИЖНЕЙ границы не является.
            if local in cap_doors.get(module, ()):
                delegated.append(f"{module}.{local}")
                continue
            hops.append(f"{module}.{local}")
            if cap_modules.get(module):
                # ПРИЗНАК В МОДУЛЕ ДВЕРИ ЕСТЬ, а на пути ввезённого имени НЕ ДОКАЗАН.
                # Хоп при этом остаётся ОТКРЫТЫМ, и это НЕ осторожность ради
                # осторожности, а замер: `check_undelivered_work.origin_blob_history`
                # спрашивает способность ТОЛЬКО когда зовущий передал ей измеренный
                # `source=`, а при `source=None` ведёт себя «ПРЕЖНИМ поведением байт в
                # байт» — то есть зовущий слеп. Сними у второго носителя ADR-1225
                # (`scripts/check_memory_in_git.py`) его шов, и модульный признак
                # объявил бы его не-носителем: перепись СПРЯТАЛА бы ДОКАЗАННЫЙ долг у
                # собственного объявленного члена. Нашла это не рассуждение, а
                # положительный контроль пробы приёмки
                # (`test_removing_the_seam_from_the_second_carrier_redens`).
                #
                # Поэтому слабый признак НЕ СНИМАЕТ ничего и только НАЗЫВАЕТ, где у
                # находки слабое место: у трёх носителей дерева способность
                # действительно приезжает ЗНАЧЕНИЕМ (`capability=_history_capability`)
                # или готовым фактом (`a["shallow"]`), и там находка завышена. Статика
                # одного хопа различить эти два случая не может, а из двух ошибок
                # выбирается та, что не прячет долг (инв. #2).
                weak_door_hops.append(f"{module}.{local}")
        asks = bool(info["strict"]) or bool(hops)
        # ПОРЯДОК ветвей — замер, а не вкус (цикл #1410, вторая редакция поправки).
        # Первая ставила новые роды ПЕРЕД собственным швом файла, и ТРИ файла, которые
        # сами спрашивают способность (`artifact_edition`, `duplicate_subject_census`,
        # `test_push_base_provenance` — все ввозят `pick_lineage_repo`, а это и есть
        # признак способности), уехали из `guarded` в ВЕРХНЮЮ границу: вилка выросла
        # 136 → 139. Поправка, раздувающая ВЕРХНЮЮ границу, — такая же ложь о классе,
        # как и завышенная нижняя. Собственный шов файла старше любого рассуждения о
        # его хопе.
        if asks:
            state = "guarded" if info["capability"] else "subject"
        elif closed:
            state = "guarded"
        elif delegated:
            state = "guarded" if info["capability"] else "delegated"
        elif info["capability"]:
            state = "no_question"
        else:
            state = "weak" if info["weak"] else "no_question"
        entries.append({"path": rel, "state": state, "strict": info["strict"],
                        "weak": info["weak"], "vocabulary": info["vocabulary"],
                        "hops": sorted(hops),
                        "hops_closed": sorted(closed),
                        "hops_delegated": sorted(delegated),
                        "hops_weak_door": sorted(weak_door_hops),
                        "capability": info["capability"]})

    by_state: dict[str, list[dict]] = {}
    for e in entries:
        by_state.setdefault(e["state"], []).append(e)

    # Контроль ПОВЕРХНОСТИ: известного члена перепись обязана УВИДЕТЬ носителем
    # вопроса (`subject` либо `guarded`). Потеря — ОТКАЗ, а не тихая находка.
    #
    # «Перепись ПОТЕРЯЛА члена» и «члена НЕТ в этом дереве» — РАЗНЫЕ утверждения, и
    # первая редакция склеила их в один отказ (инв. #17): одноразовое дерево законно не
    # содержит ни одного объявленного члена, и отказ там сообщал бы о дереве, а не о
    # мерке. Отказывает только НЕУВИДЕННЫЙ член, который в дереве ЕСТЬ; отсутствующий
    # НАЗЫВАЕТСЯ отдельной строкой и ответа не отменяет.
    seen = {e["path"]: e["state"] for e in entries}
    # Три утверждения о члене, и склеивать их нельзя (инв. #17):
    #   «члена НЕТ в дереве»        — одноразовое дерево законно его не содержит;
    #   «член ВНЕ объявленной поверхности» — зов СУЗИЛ охват, и это его право;
    #   «перепись ПОТЕРЯЛА члена»   — он в поверхности ЕСТЬ, а носителем не увиден.
    # Отказывает только третье. Прежняя редакция мерила отсутствие ОДНИМ вопросом —
    # «есть ли файл в дереве» — и потому второе объявляла третьим: `--surface-root
    # scripts` давал «перепись потеряла spa_core/monitoring/acceptance_tree_lineage.py»,
    # то есть обвинял разборщик в том, что его об этом файле не спрашивали (ADR-1237).
    absent = [m for m in known if not (repo_root / m).is_file()]
    surface_dirs = [(Path(r["root"]) if Path(r["root"]).is_absolute()
                     else repo_root / r["root"]).resolve()
                    for r in roots if r["state"] == "measured"]
    off_surface = [m for m in known if m not in absent
                   and not any(_within((repo_root / m).resolve(), d)
                               for d in surface_dirs)]
    # Род `delegated` (ADR-1242) — тоже «вопрос УВИДЕН»: контроль
    # утверждает, что перепись члена НЕ ПОТЕРЯЛА, а не то, каким родом он вышел.
    # Оставь его за перечнем — и починка члена, уехавшая в делегирование, читалась бы
    # как потеря мерки, то есть отказ пришёл бы на ВЕРНОЕ состояние.
    lost = [m for m in known
            if m not in absent and m not in off_surface
            and seen.get(m) not in ("subject", "guarded", "delegated")]
    if lost:
        raise Unmeasured(
            "перепись потеряла известного члена класса — ответ о классе НЕ ВЫДАЁТСЯ: "
            + " · ".join(f"{m} (вердикт {seen.get(m, 'файла нет на поверхности')!r}, "
                         f"ожидался носитель вопроса)" for m in lost))

    low = len(by_state.get("subject", ()))
    # ВЕРХНЯЯ граница от поправки ADR-1242 НЕ СДВИГАЕТСЯ ни на одного: род
    # `delegated` уходит из НИЖНЕЙ границы в ВЕРХНЮЮ, а не в тишину. Это и
    # есть проверяемое свойство поправки — чистым не объявлен НИ ОДИН файл, честной
    # стала только нижняя граница (замер #1410: 26…136 → 22…136).
    high = (low + len(by_state.get("weak", ())) + len(by_state.get("unparsed", ()))
            + len(by_state.get("delegated", ())))
    # Отброшенное СЛОВАРЁМ — ЗАМЕР, а не тишина: это цена поправки ADR-1235, и читатель
    # обязан видеть её поимённо, иначе «мера стала точнее» неотличимо от «мера ослепла».
    vocab_sites = sorted(f"{e['path']}::{mark}" for e in entries
                         for mark in e.get("vocabulary") or ())
    return {"repo_root": str(repo_root), "surface_roots": [str(r) for r in surface_roots],
            "roots": roots, "files": len(files), "entries": entries,
            "counts": {k: len(v) for k, v in sorted(by_state.items())},
            "population": {"low": low, "high": high},
            "vocabulary_dropped": vocab_sites,
            "known_members": list(known), "known_absent": absent,
            "known_off_surface": off_surface}


def render(report: dict) -> str:
    c = report["counts"]
    lines = [
        f"Перепись класса «вопрос об ИСТОРИИ без спроса способности клона» — "
        f"дерево {report['repo_root']} (ВЫБОР НАПЕЧАТАН, не угадан)",
        "  корни поверхности (ВХОД `--surface-root`): "
        + " · ".join(f"{r['root']}={r.get('files', r['state'])}" for r in report["roots"]),
        f"  файлов разобрано: {report['files']}",
    ]
    for state, label in (("subject", "🚨 НОСИТЕЛЬ без спроса способности"),
                         ("delegated", "↪️ долг не у ввозящего: ввезённая дверь "
                                       "спрашивает способность САМА"),
                         ("guarded", "✅ носитель, способность СПРОШЕНА"),
                         ("weak", "⬜ кандидат ВЕРХНЕЙ границы (граф-способная подкоманда "
                                  "без признака достижимости)"),
                         ("unparsed", "[НЕ РАЗОБРАНО]")):
        items = [e for e in report["entries"] if e["state"] == state]
        if not items:
            continue
        lines.append(f"  {label}: {len(items)}")
        if state in ("subject", "unparsed"):
            for e in items:
                why = e.get("reason") or (
                    "спрашивает " + ", ".join(e.get("strict") or e.get("hops") or ["?"]))
                # Слабое место находки НАЗЫВАЕТСЯ прямо при ней: признак способности в
                # модуле двери есть, на пути ввезённого имени не доказан. Находку это
                # не снимает (см. `cap_modules`), но говорит читателю, где смотреть.
                weak_door = e.get("hops_weak_door") or ()
                if weak_door:
                    why += (" [ПРИЗНАК В МОДУЛЕ ДВЕРИ ЕСТЬ, на пути НЕ ДОКАЗАН: "
                            + ", ".join(weak_door) + " — находка ЗАВЫШЕНА, если "
                            "способность приезжает значением либо готовым фактом]")
                lines.append(f"       {e['path']} — {why}")
        elif state == "delegated":
            for e in items:
                lines.append(f"       {e['path']} — хоп(ы): "
                             + ", ".join(e.get("hops_delegated") or ["?"]))
        elif state == "guarded":
            for e in items[:6]:
                lines.append(f"       {e['path']} — способность: "
                             f"{', '.join(e['capability']) or 'хоп закрыт source=: ' + ', '.join(e.get('hops_closed') or ['?'])}")
            if len(items) > 6:
                lines.append(f"       … и ещё {len(items) - 6}")
    pop = report["population"]
    lines.append(f"  НАСЕЛЕНИЕ — ВИЛКА {pop['low']}…{pop['high']}: снизу носители с "
                 f"признаком достижимости, сверху они же плюс {c.get('weak', 0)} "
                 f"кандидат(ов) слабой оси, {c.get('delegated', 0)} делегирующ(их) в "
                 f"дверь, которая спрашивает САМА, и {c.get('unparsed', 0)} "
                 f"НЕ РАЗОБРАНО. Скаляром население не является.")
    weak_door_subjects = [e["path"] for e in report["entries"]
                          if e["state"] == "subject" and e.get("hops_weak_door")]
    lines.append("  ⚖️ поправка ADR-1242 двигает ТОЛЬКО нижнюю границу: "
                 f"{c.get('delegated', 0)} ввозящ(их) ушли из НИЖНЕЙ границы в "
                 "ВЕРХНЮЮ, а не в тишину — чистым не объявлен НИ ОДИН файл, и верхняя "
                 "граница не сдвинулась ни на одного. Мерка ПОФУНКЦИОНАЛЬНАЯ и "
                 "fail-CLOSED: признака в МОДУЛЕ двери НЕ ДОСТАТОЧНО, иначе снятый шов "
                 "у объявленного члена `check_memory_in_git.py` объявил бы его "
                 f"не-носителем. Носителей со слабым признаком двери: "
                 f"{len(weak_door_subjects)}"
                 + (" — " + ", ".join(weak_door_subjects) if weak_door_subjects else ""))
    dropped = report.get("vocabulary_dropped") or []
    lines.append(
        f"  📖 отброшено как СЛОВАРЬ меры (литерал стои́т СРАВНИВАЕМЫМ значением, а не "
        f"элементом argv — ADR-1235): {len(dropped)}"
        + (" — " + ", ".join(dropped[:6]) + (f" … и ещё {len(dropped) - 6}"
                                             if len(dropped) > 6 else "")
           if dropped else " (ИЗМЕРЕННЫЙ ноль, а не отсутствие вопроса)"))
    off = report.get("known_off_surface") or []
    present = [m for m in report["known_members"]
               if m not in report["known_absent"] and m not in off]
    lines.append("  известные члены УВИДЕНЫ все: "
                 + (", ".join(present) or "(в объявленной поверхности нет ни одного)"))
    if report["known_absent"]:
        lines.append("  [НЕ В ЭТОМ ДЕРЕВЕ] объявленные члены, которых тут нет (НЕ потеря "
                     "мерки и НЕ проверка): " + ", ".join(report["known_absent"]))
    if off:
        lines.append("  [ВНЕ ОБЪЯВЛЕННОЙ ПОВЕРХНОСТИ] члены, о которых зов не спрашивал "
                     "(НЕ потеря мерки): " + ", ".join(off)
                     + " — ответ дан о СУЖЕННОМ охвате, и это сказано вслух")
    lines.append("— перепись статическая и видит ОДИН хоп через ввоз; «красен сегодня» "
                 "мерой класса не является; дифференциальный прогон она НЕ заменяет —")
    lines.append("ADVISORY: прибор только ЧИТАЕТ — ни risk-логики, ни стоп-крана, ни "
                 "data/, ни карточек, ни landing/; глубина клонов не поднимается")
    return "\n".join(lines)


def exit_code(report: dict) -> int:
    return 1 if report["population"]["low"] else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=str(REPO_ROOT_DEFAULT),
                    help="дерево, о котором спрашиваем (умолчание — дерево прибора, "
                         "и оно ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface-root", action="append", dest="surface_roots",
                    help="корень поверхности; повторяемый. Умолчание — "
                         + ", ".join(SURFACE_ROOTS_DEFAULT))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    roots = tuple(args.surface_roots) if args.surface_roots else SURFACE_ROOTS_DEFAULT
    try:
        report = run_census(Path(args.repo_root), roots)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json
          else render(report))
    return exit_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
