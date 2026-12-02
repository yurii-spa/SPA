"""Перепись контролей, спрятанных в петлях ``self.subTest`` (ADR-1170, цикл #1318).

ЗАЧЕМ. Мутационный прибор (``scripts/delta_mutation_run.py``) судит мутанта СЛИЧЕНИЕМ
НАБОРА УПАВШИХ ИМЁН короткой сводки pytest. Падение под ``self.subTest`` приходит
строкой ``SUBFAILED(<repr параметров>)``, и до цикла #1318 суффикс разбирался образцом,
который закрывался на ПЕРВОЙ внутренней скобке: параметр-кортеж, параметр-словарь и
строка со скобкой делали падение НЕВИДИМЫМ, то есть живой контроль читался как ДЫРА
ПОКРЫТИЯ. Починка — у ПРИБОРА (счёт глубины, ``_suffix_end``), а эта перепись отвечает
на ВТОРОЙ вопрос карточки ``inbox-padenie-vnutri-subtest-nevidimo-priboru``: **сколько
контролей в наборе живёт только под петлёй**, то есть какова цена слепоты, если она
вернётся.

ЧТО ЭТО НЕ ГОВОРИТ (назвать слепоту — часть замера).

* **Дешёвая ось «файл зовёт subTest» врёт в сторону находки**, и это измерено: у
  ``subTest`` есть законные применения, где внутри петли нет ни одного утверждения
  (разметка подотчётов, группировка). Предмет — САЙТ (одно ``with``), у которого внутри
  тела есть утверждение, а не файл.
* **«Отрендерится ли скобка» статикой не решается.** Параметр печатается через ``repr``
  уже ЗНАЧЕНИЯ, а значение может прийти из переменной цикла. Поэтому ответ — ВИЛКА:
  нижняя граница — сайты, чей аргумент статически обязан дать скобку (кортеж, словарь,
  список, строка со скобкой); верхняя — все сайты с контролем, потому что у остальных
  значение НЕ ИЗМЕРЕНО и нулём это не считается (инв. #17).
* **Один хоп.** Утверждение, спрятанное внутри вызванного из петли помощника, числится
  вне предмета — та же граница, что у сторожа претензии ``injected-clock``.
* Файл, который не разобрался, — ТРЕТИЙ ИСХОД с названной причиной, а не ноль.
"""

from __future__ import annotations

import ast
import glob
import os
from typing import Any, Dict, List, Tuple

#: Охват. Те же каталоги, что гоняет CI (`CLAUDE.md`, «Все тесты»); `glob`, не `rglob`,
#: — это ЗАМЕР охвата, а не выбор прибора.
SURFACE_GLOBS: Tuple[str, ...] = (
    "spa_core/tests/test_*.py",
    "tests/test_*.py",
    "scripts/tests/test_*.py",
    "studio_shell/test_*.py",
)

#: Исходы сайта. Перечень ЗАКРЫТ: сумма обязана равняться населению.
CONTROL = "control"                 #: внутри тела `with` есть утверждение
NO_CONTROL = "no_control"           #: петля есть, утверждения внутри нет
SITE_OUTCOMES = (CONTROL, NO_CONTROL)


def _is_subtest_call(node: ast.AST) -> bool:
    """`self.subTest(...)` — и только он. Имя метода берётся атрибутом, не подстрокой."""
    return (isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "subTest")


def _asserts_inside(body: List[ast.stmt]) -> bool:
    """Есть ли В ТЕЛЕ утверждение, которое порвётся при мутации.

    Три формы: `assert`, `self.assert*`/`self.fail`, `pytest.raises`-контекст. Вложенные
    `with`/`for`/`if` обходятся; ВЫЗОВ помощника утверждением НЕ считается (один хоп).
    """
    for stmt in body:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Assert):
                return True
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and (node.func.attr.startswith("assert")
                         or node.func.attr in ("fail", "raises"))):
                return True
    return False


def _argument_must_render_a_bracket(call: ast.Call) -> bool:
    """Обязан ли `repr` аргумента дать скобку — СТАТИЧЕСКИ, без догадок.

    `True` только у литералов, чей `repr` скобку несёт ПО ПОСТРОЕНИЮ (кортеж, список,
    словарь, множество) либо у строки со скобкой внутри. Переменная цикла даёт `False`
    — это «не измерено», а не «скобки не будет»; поэтому число с этим признаком есть
    НИЖНЯЯ граница, и так оно и названо в отчёте.
    """
    for value in [*call.args, *(kw.value for kw in call.keywords)]:
        if isinstance(value, (ast.Tuple, ast.List, ast.Dict, ast.Set)):
            return True
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            if "(" in value.value or ")" in value.value:
                return True
    return False


def census(root: str) -> Dict[str, Any]:
    """Перепись по дереву `root`. Три исхода различимы; «не разобрано» — своё число."""
    files: List[str] = []
    for pattern in SURFACE_GLOBS:
        files.extend(sorted(glob.glob(os.path.join(root, pattern))))

    sites: List[Dict[str, Any]] = []
    unparsed: List[Dict[str, str]] = []
    for path in files:
        rel = os.path.relpath(path, root)
        try:
            tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
        except (OSError, SyntaxError, ValueError) as exc:
            unparsed.append({"file": rel, "why": f"{type(exc).__name__}: {exc}"})
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.With, ast.AsyncWith)):
                continue
            calls = [item.context_expr for item in node.items
                     if _is_subtest_call(item.context_expr)]
            if not calls:
                continue
            sites.append({
                "file": rel,
                "line": node.lineno,
                "outcome": CONTROL if _asserts_inside(node.body) else NO_CONTROL,
                "bracket_by_construction": any(
                    _argument_must_render_a_bracket(c) for c in calls),
            })

    controls = [s for s in sites if s["outcome"] == CONTROL]
    lower = [s for s in controls if s["bracket_by_construction"]]
    return {
        "root": root,
        "files_in_surface": len(files),
        "files_with_subtest": len({s["file"] for s in sites}),
        "sites": len(sites),
        "counts": {o: len([s for s in sites if s["outcome"] == o])
                   for o in SITE_OUTCOMES},
        # Вилка: ниже — сайты, чей `repr` обязан дать скобку; выше — ВСЕ сайты с
        # контролем, потому что у остальных значение параметра НЕ ИЗМЕРЕНО.
        "fork_lower": len(lower),
        "fork_upper": len(controls),
        "unparsed": unparsed,
        "site_list": sites,
    }


def render(doc: Dict[str, Any]) -> str:
    counts = doc["counts"]
    head = (f"Контроли под `self.subTest` (дерево {doc['root']}): "
            f"файлов в охвате {doc['files_in_surface']}, зовут subTest "
            f"{doc['files_with_subtest']}, сайтов {doc['sites']}\n"
            f"  КОНТРОЛЬ внутри петли: {counts[CONTROL]} · петля без утверждения: "
            f"{counts[NO_CONTROL]}\n"
            f"  цена слепоты — ВИЛКА {doc['fork_lower']}…{doc['fork_upper']}: ниже — "
            f"сайты, чей repr обязан дать скобку ПО ПОСТРОЕНИЮ; выше — все сайты с "
            f"контролем (значение параметра у остальных НЕ ИЗМЕРЕНО, инв. #17)\n"
            f"  НЕ РАЗОБРАНО файлов: {len(doc['unparsed'])}")
    for bad in doc["unparsed"][:5]:
        head += f"\n    ⊘ {bad['file']}: {bad['why']}"
    return head


if __name__ == "__main__":  # pragma: no cover — ручной зов замера
    import sys
    where = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    print(render(census(where)))
