"""ПОТОК ПАРАМЕТРА у двери роли — ADR-1300, цикл #1481.

Остаток верха вилки ADR-1299 назвал эту форму первым кандидатом и сказал прямо:
«настоящий ВТОРОЙ ХОП (путь, уехавший в бегуна через ОБЩЕГО помощника ПО
АРГУМЕНТУ) закроет только мера потока ПАРАМЕТРА, её НЕТ, и население этой формы
НЕ ИЗМЕРЕНО». Замер #1481 на живом дереве: из 26 позиций рода «аргумент чужого
зова» у **14** адресат ОПРЕДЕЛЁН в дереве батареи (8 методов объемлющего класса
+ 6 функций модуля), у 12 — нет (цепь атрибутов 9, короткое имя вне модуля 3).

Каждая сцена здесь РАЗЛИЧАЮЩАЯ: у неё есть обратная половина, отвечающая иначе.
Мутация без различающей сцены ВЫЖИВАЕТ (урок #1202/#1217/#1385/#1407), а сцена,
у которой обе половины дают один ответ, не мерит ничего (урок ADR-1294).

Литеральных дат здесь нет ни одной — предмет батареи это РОЛЬ узла, а не срок,
и пометка об освобождении от храповика замороженных дат поэтому НЕ ставится:
она была бы претензией о том, чего в файле не происходит.
"""
from __future__ import annotations

import ast
import pathlib
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_REPO = pathlib.Path(__file__).resolve().parents[2]
_PATH = "scripts/foo.py"


def _roles(src: str, path: str = _PATH) -> list[tuple[str, str]]:
    """РОЛЬ каждого вхождения литерала, спрошенная ЕДИНСТВЕННОЙ дверью.

    Горизонтом НАЗВАНО дерево сцены — тот же вход, что даёт боевой читатель
    (ADR-1297). Без него хоп инертен ПО ПОСТРОЕНИЮ, и это предъявлено отдельной
    сценой ниже, а не предположено.
    """
    tree = ast.parse(src)
    par = kmp._role_parents(tree)
    return [kmp.path_literal_role(tree, par, node) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and node.value == path]


class TheParameterFlowResolvesTheHelper(unittest.TestCase):
    """Путь, уехавший аргументом помощника ТОГО ЖЕ дерева, разобран."""

    def test_a_module_function_whose_parameter_reaches_a_runner_is_a_tool(self):
        got = _roles('''
import subprocess, sys
def _load(rel):
    subprocess.run([sys.executable, rel])
def test():
    _load("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_TOOL], [role for role, _why in got])
        self.assertIn("параметр rel помощника _load", got[0][1])

    def test_a_module_function_whose_parameter_only_claims_is_a_mention(self):
        """ОБРАТНАЯ половина предыдущей: тот же помощник, другой ИСХОД.

        Без неё мутация «всегда отвечать ИНСТРУМЕНТОМ» пережила бы батарею.
        """
        got = _roles('''
def _load(rel):
    assert rel in ROWS
def test():
    _load("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_MENTION], [role for role, _why in got])

    def test_a_parameter_that_goes_nowhere_stays_a_third_outcome(self):
        """Третья половина: параметр РАЗОБРАН и никуда не пришёл."""
        got = _roles('''
def _load(rel):
    pass
def test():
    _load("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_NOWHERE, got[0][1])

    def test_the_foreign_call_prefix_of_the_third_outcome_is_kept(self):
        """Текст рода СОХРАНЁН ПРЕФИКСОМ: по нему считают отчёты класса.

        Подмени его — и ряд «аргумент чужого зова», которым предмет и мерился,
        обнулился бы у СВОЕГО ЖЕ прибора, а это читалось бы как починка.
        """
        got = _roles('''
def test():
    kmlc._declaration_of("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertTrue(
            got[0][1].startswith("аргумент чужого зова kmlc._declaration_of"),
            got[0][1])


class TheReceiverSlotIsAsked(unittest.TestCase):
    """`self` съедает первый параметр — но НЕ у `@staticmethod`."""

    def test_a_plain_method_shifts_the_slot_by_the_receiver(self):
        got = _roles('''
import subprocess, sys
class T:
    def _h(self, path):
        subprocess.run([sys.executable, path])
    def test(self):
        self._h("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_TOOL], [role for role, _why in got])
        self.assertIn("параметр path", got[0][1])

    def test_a_staticmethod_does_not_shift_the_slot(self):
        """ОБРАТНАЯ половина: смещение у статического метода ЛОЖНО.

        Замер #1481: из восьми позиций формы `self.<имя>` шесть зовут именно
        `@staticmethod`, то есть ошибка на единицу отправила бы путь в СОСЕДНИЙ
        параметр — ответ о слоте, которого зов не называл.
        """
        got = _roles('''
import subprocess, sys
class T:
    @staticmethod
    def _h(path, name):
        subprocess.run([sys.executable, path])
    def test(self):
        self._h("scripts/foo.py", "x")
''')
        self.assertEqual([kmp.ROLE_TOOL], [role for role, _why in got])
        self.assertIn("параметр path", got[0][1])

    def test_the_staticmethod_scene_would_name_the_wrong_slot_if_shifted(self):
        """Положительный контроль СМЕЩЕНИЯ: тот же статический метод, у
        которого к бегуну идёт ВТОРОЙ параметр, обязан остаться НЕразобранным.

        Сцена различает «слот посчитан верно» и «слот сдвинут»: при сдвиге она
        отвечала бы ИНСТРУМЕНТОМ, при верном счёте — третьим исходом.
        """
        got = _roles('''
import subprocess, sys
class T:
    @staticmethod
    def _h(path, name):
        subprocess.run([sys.executable, name])
    def test(self):
        self._h("scripts/foo.py", "x")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])


class TheCalleeMustLiveInTheParsedTree(unittest.TestCase):
    """Помощник ВНЕ дерева разбора — третий исход с НАЗВАННОЙ причиной."""

    def test_an_attribute_chain_is_not_a_callee_of_this_tree(self):
        got = _roles('''
class T:
    def test(self):
        self.scene.path("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_NO_DEF, got[0][1])

    def test_a_method_of_a_foreign_class_is_not_taken_by_name(self):
        """СОВПАДЕНИЕ ПО ИМЕНИ мерой не является — дословно урок ADR-1074.

        Первая редакция ЗАМЕРА этого цикла признавала методом батареи любой
        хвост, совпавший с именем метода ЛЮБОГО класса файла, и население вышло
        17 вместо 14. Здесь метод `path` ЕСТЬ в файле — но в ЧУЖОМ классе, и
        приёмник зова не `self`, а `self.scene`.
        """
        got = _roles('''
import subprocess, sys
class Scene:
    def path(self, rel):
        subprocess.run([sys.executable, rel])
class T:
    def test(self):
        self.scene.path("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_NO_DEF, got[0][1])

    def test_a_longer_chain_is_not_taken_even_when_self_has_that_very_method(self):
        """РАЗЛИЧАЮЩАЯ сцена к предыдущей: хвост совпадает с методом СВОЕГО же
        класса, а приёмник всё равно чужой (`self.scene`, не `self`).

        Без неё мутация «адресат берётся по ХВОСТУ, а не у `self`» ВЫЖИВАЕТ:
        в прежних сценах метод с таким именем жил в ЧУЖОМ классе, и объемлющий
        класс всё равно его не находил — то есть сцена не различала НИЧЕГО
        (ровно вакуумная сцена ADR-1294, пойманная мутационным прогоном #1481).
        """
        got = _roles('''
import subprocess, sys
class T:
    def path(self, rel):
        subprocess.run([sys.executable, rel])
    def test(self):
        self.scene.path("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_NO_DEF, got[0][1])

    def test_a_method_of_the_enclosing_class_is_taken(self):
        """ОБРАТНАЯ половина: тот же метод, но приёмник РОВНО `self`."""
        got = _roles('''
import subprocess, sys
class Scene:
    def path(self, rel):
        subprocess.run([sys.executable, rel])
class T:
    def path(self, rel):
        subprocess.run([sys.executable, rel])
    def test(self):
        self.path("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_TOOL], [role for role, _why in got])

    def test_a_base_class_of_the_same_tree_is_taken(self):
        got = _roles('''
import subprocess, sys
class Mixin:
    def _run_it(self, rel):
        subprocess.run([sys.executable, rel])
class T(Mixin):
    def test(self):
        self._run_it("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_TOOL], [role for role, _why in got])


class TheSlotMustBeNamed(unittest.TestCase):
    """Слот, который зов не называет, — третий исход, а не догадка."""

    def test_a_keyword_argument_lands_in_its_named_parameter(self):
        got = _roles('''
import subprocess, sys
def _load(*, rel):
    subprocess.run([sys.executable, rel])
def test():
    _load(rel="scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_TOOL], [role for role, _why in got])
        self.assertIn("параметр rel", got[0][1])

    def test_a_keyword_the_callee_does_not_declare_is_unmeasured(self):
        got = _roles('''
def _load(**kw):
    pass
def test():
    _load(rel="scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_NO_SLOT, got[0][1])

    def test_a_star_before_the_position_makes_the_index_unknown(self):
        got = _roles('''
def _load(a, b):
    pass
def test():
    _load(*rest, "scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_NO_SLOT, got[0][1])

    def test_an_index_past_the_declared_slots_is_unmeasured(self):
        got = _roles('''
def _load(a):
    pass
def test():
    _load(a, "scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_NO_SLOT, got[0][1])


class TheHopBudgetIsOneAndItsExhaustionIsNamed(unittest.TestCase):
    """Второй хоп НЕ открыт, и его исчерпание — СВОЯ причина."""

    def test_the_second_hop_is_refused_with_its_own_cause(self):
        got = _roles('''
def _inner(rel):
    _deeper(rel)
def _deeper(rel):
    import subprocess, sys
    subprocess.run([sys.executable, rel])
def test():
    _inner("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])
        self.assertIn(kmp.PARAM_HOP_EXHAUSTED, got[0][1])

    def test_the_param_limit_is_not_the_name_chain_limit(self):
        """ДВА предела — ДВЕ причины. Склей их, и починка поднимала бы не тот.

        Обратная половина: цепь ИМЁН, оборванная своим пределом, несёт
        `NAME_CHAIN_EXHAUSTED`, и эти две причины обязаны РАЗЛИЧАТЬСЯ.
        """
        self.assertNotEqual(kmp.PARAM_HOP_EXHAUSTED, kmp.NAME_CHAIN_EXHAUSTED)
        got = _roles('''
def _inner(rel):
    _deeper(rel)
def _deeper(rel):
    import subprocess, sys
    subprocess.run([sys.executable, rel])
def test():
    _inner("scripts/foo.py")
''')
        self.assertNotIn(kmp.NAME_CHAIN_EXHAUSTED, got[0][1])

    def test_the_budget_is_inherited_by_the_name_chain_not_renewed(self):
        """Наследник цепи имён НЕ получает свежий бюджет хопов.

        Обнови бюджет — и `помощник → наследник → помощник` уходило бы вглубь
        без предела, а «исчерпано» не печаталось бы никогда. Сцена РАЗЛИЧАЮЩАЯ:
        при наследовании ответ третий, при обновлении — ИНСТРУМЕНТ.
        """
        got = _roles('''
import os, subprocess, sys
def _a(x):
    y = x
    _b(y)
def _b(z):
    subprocess.run([sys.executable, z])
def test():
    p = os.path.join("scripts/foo.py")
    _a(p)
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])

    def test_a_self_recursive_helper_terminates(self):
        """Помощник, зовущий сам себя, не уводит трал в бесконечность."""
        got = _roles('''
def _load(rel):
    _load(rel)
def test():
    _load("scripts/foo.py")
''')
        self.assertEqual([kmp.ROLE_UNREAD], [role for role, _why in got])


class TheSecondSiteIsClosedToo(unittest.TestCase):
    """ИМЯ, которому путь привязан, уехало аргументом помощника."""

    def test_a_bound_name_passed_to_a_helper_reaches_the_runner(self):
        got = _roles('''
import os, subprocess, sys
def _load(rel):
    subprocess.run([sys.executable, rel])
def test():
    p = os.path.join("scripts/foo.py")
    _load(p)
''')
        self.assertEqual([kmp.ROLE_TOOL], [role for role, _why in got])

    def test_a_bound_name_passed_to_a_claiming_helper_is_a_mention(self):
        """ОБРАТНАЯ половина второго сайта: тот же путь, другой ИСХОД."""
        got = _roles('''
import os
def _load(rel):
    assert rel in ROWS
def test():
    p = os.path.join("scripts/foo.py")
    _load(p)
''')
        self.assertEqual([kmp.ROLE_MENTION], [role for role, _why in got])

    def test_both_sites_ask_the_same_door_object(self):
        """ОДНА реализация на оба сайта, и это отвечает только `is`.

        Сверка имён (`__qualname__`) мутанта со своей `def` ПЕРЕЖИЛА БЫ, а
        сверка с НАШЕЙ копией канона краснела бы на ВЕРНОМ коде (урок ADR-1239
        п. 1). Поэтому спрашивается AST: сколько РАЗНЫХ определений двери есть
        в модуле, и зовут ли её ОБА читателя по имени.
        """
        src = (_REPO / "spa_core/monitoring/known_member_probe_census.py"
               ).read_text(encoding="utf-8")
        tree = ast.parse(src)
        defs = [node for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == "_role_param_hop"]
        self.assertEqual(1, len(defs), "двери потока параметра должно быть ОДНА")
        callers = set()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) \
                        and sub.func.id == "_role_param_hop":
                    callers.add(node.name)
        self.assertEqual({"path_literal_role", "_role_of_name"}, callers,
                         "оба сайта обязаны звать ОДНУ дверь")


class TheHopIsInertWithoutANamedHorizon(unittest.TestCase):
    """Без входа `scope` поток параметра слеп — и это СВОЙСТВО (ADR-1297)."""

    def _call_and_paths(self, src: str):
        tree = ast.parse(src)
        call = next(node for node in ast.walk(tree)
                    if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "_load")
        return tree, call, frozenset({_PATH})

    _SRC = '''
import subprocess, sys
def _load(rel):
    subprocess.run([sys.executable, rel])
def test():
    _load("scripts/foo.py")
'''

    def test_without_a_named_horizon_the_callee_body_is_invisible(self):
        tree, call, paths = self._call_and_paths(self._SRC)
        role, why = kmp.instrument_call_role(call, set(), set(), paths)
        self.assertEqual(kmp.ROLE_UNREAD, role)
        self.assertIn(kmp.PARAM_HOP_NO_DEF, why)

    def test_with_a_named_horizon_the_same_call_resolves(self):
        """ОБРАТНАЯ половина: тот же зов, тот же код, РАЗНЫЙ вход."""
        tree, call, paths = self._call_and_paths(self._SRC)
        role, why = kmp.instrument_call_role(call, set(), set(), paths,
                                             scope=tree)
        self.assertEqual(kmp.ROLE_TOOL, role)
        self.assertIn("параметр rel помощника _load", why)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
