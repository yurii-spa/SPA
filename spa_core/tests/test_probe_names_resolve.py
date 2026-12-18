"""Имя, которое проба реестра приёмки ЗОВЁТ, обязано чем-то РАЗРЕШАТЬСЯ (ADR-1301).

Находка цикла #1482, принесённая ОБЯЗАТЕЛЬНЫМ шагом 0-офис, а не прогоном:
`_probe_unmeasured_gate_order_population_measured` звала `_ast.parse(...)`, а
ввоза `import ast as _ast` в своём теле НЕ ОБЪЯВЛЯЛА. Следствие — ПЕРВАЯ из пяти
сцен пробы падала `NameError`, проба возвращала `unmeasured` ВСЕГДА, и живой
замер дерева за ней не исполнялся НИ РАЗУ.

**Отказ при этом ЧЕСТЕН** (инв. #17 цел: назван род `unmeasured` И причина), и
ровно поэтому инертная проба глазами читается как исправный сторож. Цена: на
вершине `ed72937b35` батарея `test_unmeasured_gate_order_census.py` давала
**4 failed / 24 passed**, и этого красного не было ни в одном названном списке
известной красноты.

Мера НЕ ИСПОЛНЯЕТ пробу: исполнить её, чтобы узнать, падает ли она, значило бы
заплатить ценой живого замера и поверить ей на слово. Спрашивается AST:
разрешается ли имя локальной привязкой/ввозом/параметром, глобалом модуля,
встроенным или НЕЯВНЫМ глобалом интерпретатора.

⚠️ **ПЕРВАЯ редакция ЭТОЙ МЕРЫ была ЛОЖНОЙ, и ошибка записана так же, как
ошибка кода:** словарь разрешения не знал неявных глобалов, и предмет вышел
**18 вместо 1** — пятнадцать ложных имён `__file__` у пятнадцати разных проб.
Дословно урок ADR-1074: число, снятое НЕПОЛНЫМ словарём, отвечает на другой
вопрос. Контроль на это стоит ниже (`test_an_implicit_module_global_is_resolved`).

ОХВАТ — ВХОД (урок ADR-1219): умолчание `spa_core/monitoring/card_acceptance.py`,
то есть реестр проб приёмки. **Население класса за этим файлом НЕ ИЗМЕРЕНО** —
нулём это не считается.

FROZEN-DATE-OK: нет ни одной литеральной даты — предмет батареи это РАЗРЕШЕНИЕ
имени, а не срок.
"""
from __future__ import annotations

import ast
import builtins
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_SCOPE = REPO_ROOT / "spa_core" / "monitoring" / "card_acceptance.py"

#: НЕЯВНЫЕ глобалы модуля: ни одна строка файла их не объявляет, а Python
#: связывает их ВСЕГДА. Перечень ЗАКРЫТ и назван — именно его отсутствие дало
#: первой редакции меры предмет 18 вместо 1.
IMPLICIT_MODULE_GLOBALS = frozenset({
    "__file__", "__name__", "__doc__", "__package__", "__spec__",
    "__loader__", "__builtins__", "__debug__",
})


def _module_globals(tree: ast.Module) -> set[str]:
    """Имена, разрешимые НА УРОВНЕ МОДУЛЯ: встроенные, неявные и объявленные."""
    out: set[str] = set(dir(builtins)) | set(IMPLICIT_MODULE_GLOBALS)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
        elif isinstance(node, ast.Assign):
            out |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                out.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(node, (ast.If, ast.Try)):
            # ВВОЗ ПОД УСЛОВИЕМ/`try` — тоже объявление, и не считать его
            # значило бы выдумать предмет там, где имя разрешается штатно.
            for sub in ast.walk(node):
                if isinstance(sub, (ast.Import, ast.ImportFrom)):
                    for alias in sub.names:
                        out.add((alias.asname or alias.name).split(".")[0])
                elif isinstance(sub, ast.Assign):
                    out |= {t.id for t in sub.targets if isinstance(t, ast.Name)}
    return out


def _bound_inside(fn: ast.AST) -> set[str]:
    """Имена, ПРИВЯЗАННЫЕ внутри функции, включая её вложенные области."""
    out: set[str] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.arg):
            out.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                out.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                out |= {e.id for e in ast.walk(target) if isinstance(e, ast.Name)}
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
            out |= {e.id for e in ast.walk(node.target) if isinstance(e, ast.Name)}
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            out |= {e.id for e in ast.walk(node.target) if isinstance(e, ast.Name)}
        elif isinstance(node, ast.withitem) and node.optional_vars is not None:
            out |= {e.id for e in ast.walk(node.optional_vars) if isinstance(e, ast.Name)}
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            out.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            out |= set(node.names)
    return out


def unresolved_names(source: str) -> list[tuple[str, int, str]]:
    """Имена функций верхнего уровня, не разрешимые НИЧЕМ.

    Третий исход у неразобранного текста — НЕ пустой список, а `SyntaxError`
    наружу: «не прочитали» обязано быть отличимо от «чисто» (инв. #17).
    """
    tree = ast.parse(source)
    known = _module_globals(tree)
    rows: list[tuple[str, int, str]] = []
    for fn in tree.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        local = _bound_inside(fn)
        for node in ast.walk(fn):
            if (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
                    and node.id not in local and node.id not in known):
                rows.append((fn.name, node.lineno, node.id))
    return rows


#: Положительный контроль ВОСПРОИЗВОДИТ настоящую находку #1482 дословно:
#: `_ast.parse` без `import ast as _ast` в теле пробы.
_BROKEN = '''
import pathlib as _pathlib


def _probe_x(arg, *, repo_root=None):
    """Проба, зовущая разборщик, которого не ввозила."""
    tree = _ast.parse("x = 1")
    return "satisfied", str(tree)
'''

_FIXED = '''
import pathlib as _pathlib


def _probe_x(arg, *, repo_root=None):
    """Та же проба, ввоз ОБЪЯВЛЕН."""
    import ast as _ast
    tree = _ast.parse("x = 1")
    return "satisfied", str(tree)
'''


class ProbeNamesResolve(unittest.TestCase):

    def test_the_live_registry_has_no_unresolved_name(self):
        """ЖИВОЙ замер: у реестра проб приёмки предмет ПУСТ."""
        rows = unresolved_names(DEFAULT_SCOPE.read_text(encoding="utf-8"))
        self.assertEqual(rows, [], f"имена без разрешения: {rows}")

    def test_the_real_finding_is_found(self):
        """ПОЛОЖИТЕЛЬНЫЙ контроль: настоящая находка #1482 краснит меру."""
        rows = unresolved_names(_BROKEN)
        self.assertEqual([(fn, name) for fn, _ln, name in rows], [("_probe_x", "_ast")])

    def test_the_same_probe_with_the_import_is_clean(self):
        """ОБРАТНАЯ половина: тот же текст с ввозом — предмета нет.

        Без неё мера, отвечающая «найдено» ВСЕГДА, была бы зелена на обеих
        сценах, то есть не различала бы ничего.
        """
        self.assertEqual(unresolved_names(_FIXED), [])

    def test_an_implicit_module_global_is_resolved(self):
        """Контроль на ОШИБКУ ПЕРВОЙ РЕДАКЦИИ самой меры.

        `__file__` не объявляет ни одна строка файла, и словарь без неявных
        глобалов давал предмет 18 вместо 1. Эта сцена краснеет ровно на том
        дефекте МЕРКИ, который был пойман замером, а не рассуждением.
        """
        src = (
            "import pathlib\n\n\n"
            "def _probe_y(arg):\n"
            "    return 'satisfied', str(pathlib.Path(__file__).parent)\n"
        )
        self.assertEqual(unresolved_names(src), [])

    def test_a_name_bound_by_a_with_or_a_loop_is_resolved(self):
        """Привязка формой, отличной от присваивания, тоже РАЗРЕШАЕТ имя."""
        src = (
            "def _probe_z(arg):\n"
            "    with open('x') as fh:\n"
            "        for line in fh:\n"
            "            rows = [n for n in line]\n"
            "            return 'satisfied', str(rows)\n"
            "    return 'unmeasured', 'нет'\n"
        )
        self.assertEqual(unresolved_names(src), [])

    def test_the_measure_is_not_a_substring_check(self):
        """Имя В КОММЕНТАРИИ и в строке предметом НЕ является (ADR-333)."""
        src = (
            "def _probe_w(arg):\n"
            "    # тут мог бы стоять _ast.parse, но его тут нет\n"
            "    note = 'про _ast сказано словами'\n"
            "    return 'satisfied', note\n"
        )
        self.assertEqual(unresolved_names(src), [])

    def test_unparsed_source_is_a_third_outcome_not_a_clean_pass(self):
        """НЕ ПРОЧИТАНО обязано быть отличимо от «предмета нет» (инв. #17)."""
        with self.assertRaises(SyntaxError):
            unresolved_names("def broken(:\n    pass\n")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
