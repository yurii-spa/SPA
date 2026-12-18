#!/usr/bin/env python3
"""ОДИН ХОП у точечного имени динамического ввоза (ADR-1304).

Третий исход ADR-1303 объявляет честное «НЕ ИЗМЕРЕНО», когда имя зова не
литерал. Замер #1485 разобрал его население: из **52** зовов **10** держат имя
в МОДУЛЬНОЙ КОНСТАНТЕ, то есть литерал лежит в ОДНОМ ХОПЕ. Пар за ними три, и
у ОДНОЙ дверь сегодня НЕ НАЗВАНА НИ ОДНА:
`spa_core/monitoring/subject_population_census.py × …/test_recall_road_probe.py`
— батарея достаёт прибор ТОЛЬКО зовом `import_module(_MODNAME)`, статического
ввоза у неё нет ни одного, и для меры класса такой пары не существует вовсе.

У КАЖДОЙ сцены здесь есть ОБРАТНАЯ половина, и она отдельная: сцена без неё не
отличает «дверь ответила верно» от «дверь отвечает так всегда» (урок #1470).
Обратная половина спрашивает ТОГО ЧИТАТЕЛЯ, у которого предмет ЕСТЬ, — иначе
она зелена по построению (урок #1484, найденный мутацией СВОЕЙ ЖЕ пробы).
"""

from __future__ import annotations

import ast
import pathlib
import tempfile
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_DOTTED = "spa_core.monitoring.thing_census"
_KEYS = frozenset({_DOTTED})
_NL = chr(10)


def _sites(source: str) -> list[kmp.DynImport]:
    return kmp.dynamic_import_sites(ast.parse(source))


class ModuleLiteralNamesTest(unittest.TestCase):
    """Дверь хопа: модульное имя → строковый литерал."""

    def test_a_module_constant_resolves(self):
        got = kmp.module_literal_names(ast.parse(f'_M = "{_DOTTED}"' + _NL))
        self.assertEqual({"_M": _DOTTED}, got)

    def test_a_non_string_constant_does_not_resolve(self):
        """ОБРАТНАЯ: число модулем не является, и хоп его не выдумывает."""
        self.assertEqual({}, kmp.module_literal_names(ast.parse("_M = 42" + _NL)))

    def test_a_constant_bound_inside_a_function_is_not_module_level(self):
        """ОБРАТНАЯ: дверь спрашивает УРОВЕНЬ МОДУЛЯ, а не весь файл."""
        src = "def f():" + _NL + f'    _M = "{_DOTTED}"' + _NL
        self.assertEqual({}, kmp.module_literal_names(ast.parse(src)))

    def test_a_name_rebound_to_two_different_literals_is_ambiguous(self):
        src = f'_M = "{_DOTTED}"' + _NL + '_M = "spa_core.monitoring.other"' + _NL
        self.assertEqual({}, kmp.module_literal_names(ast.parse(src)),
                         "переприсвоенное РАЗНЫМИ литералами имя однозначным не "
                         "является — взять первое значило бы ответить о зове, "
                         "которого мера не видела")

    def test_the_same_literal_twice_stays_unambiguous(self):
        """ОБРАТНАЯ: повтор РАВНОГО литерала двусмысленности не создаёт.

        Схлопни эту пару с предыдущей — и починка «сделать значения равными»
        читалась бы как нерешённая (урок ADR-1220 п. 5 о РОДАХ).
        """
        src = f'_M = "{_DOTTED}"' + _NL + f'_M = "{_DOTTED}"' + _NL
        self.assertEqual({"_M": _DOTTED}, kmp.module_literal_names(ast.parse(src)))


class NestedScopeShadowTest(unittest.TestCase):
    """Трал ШИРЕ предмета ВЫДУМЫВАЕТ находку (урок ADR-1299)."""

    def test_a_parameter_shadowing_the_constant_blocks_the_hop(self):
        src = ("import importlib" + _NL
               + f'name = "{_DOTTED}"' + _NL
               + "def f(name):" + _NL
               + "    return importlib.import_module(name)" + _NL)
        got = _sites(src)
        self.assertEqual([kmp.DYN_UNMEASURED], [s.outcome for s in got],
                         "имя внутри функции говорит о ПАРАМЕТРЕ: разреши его по "
                         "модулю — и мера приписала бы батарее прибор, которого "
                         "та не ввозит")
        self.assertEqual(kmp.VIA_UNRESOLVED, got[0].via)
        self.assertIn("ВНУТРИ функции", got[0].why)

    def test_without_the_shadow_the_very_same_call_resolves(self):
        """ОБРАТНАЯ половина ТОЙ ЖЕ сцены: затенение снято — хоп разрешён.

        Без неё сцена выше не отличает «затенение замечено» от «хоп не работает
        никогда»: оба ответа выглядят как `DYN_UNMEASURED`.
        """
        src = ("import importlib" + _NL
               + f'name = "{_DOTTED}"' + _NL
               + "m = importlib.import_module(name)" + _NL)
        got = _sites(src)
        self.assertEqual([kmp.DYN_BINDS], [s.outcome for s in got])
        self.assertEqual(_DOTTED, got[0].dotted)
        self.assertEqual(kmp.VIA_HOP, got[0].via)

    def test_the_shadow_door_names_what_it_found(self):
        src = ("def f(taken):" + _NL + "    return taken" + _NL)
        self.assertIn("taken", kmp.names_bound_in_nested_scopes(ast.parse(src)))

    def test_the_shadow_door_does_not_claim_module_level_names(self):
        """ОБРАТНАЯ: модульное имя вложенной областью НЕ связано."""
        self.assertNotIn("free", kmp.names_bound_in_nested_scopes(
            ast.parse('free = "x"' + _NL)))


class HopDoesNotAnswerNeighbouringQuestionsTest(unittest.TestCase):
    """Хоп добывает ИМЯ; `fromlist` и `find_spec` — ОТДЕЛЬНЫЕ вопросы."""

    def test_hop_without_fromlist_still_denotes_the_top_package(self):
        src = f'_M = "{_DOTTED}"' + _NL + "m = __import__(_M)" + _NL
        got = _sites(src)
        self.assertEqual([kmp.DYN_EXECUTES], [s.outcome for s in got],
                         "реши хоп заодно и вопрос `fromlist` — и `__import__` по "
                         "имени снова читался бы привязкой ВЕРХНЕГО пакета")
        self.assertEqual(kmp.VIA_HOP, got[0].via)

    def test_hop_with_fromlist_binds_the_module(self):
        """ОБРАТНАЯ половина: `fromlist` есть ПРЕДМЕТ, и после хопа тоже."""
        src = f'_M = "{_DOTTED}"' + _NL + 'm = __import__(_M, None, None, ["x"])' + _NL
        self.assertEqual([kmp.DYN_BINDS], [s.outcome for s in _sites(src)])

    def test_hop_through_find_spec_is_not_an_import(self):
        src = ("import importlib.util" + _NL + f'_M = "{_DOTTED}"' + _NL
               + "spec = importlib.util.find_spec(_M)" + _NL)
        got = _sites(src)
        self.assertEqual([kmp.DYN_PROBE_ONLY], [s.outcome for s in got],
                         "`find_spec` спрашивает СУЩЕСТВОВАНИЕ: засчитай его — и "
                         "батарее достался бы прибор, которого она не запускала")

    def test_hop_through_import_module_is_an_import(self):
        """ОБРАТНАЯ половина: тот же хоп, но ввозящим зовом."""
        src = ("import importlib" + _NL + f'_M = "{_DOTTED}"' + _NL
               + "m = importlib.import_module(_M)" + _NL)
        self.assertEqual([kmp.DYN_BINDS], [s.outcome for s in _sites(src)])


class ProvenanceOfTheNameTest(unittest.TestCase):
    """Родов добычи имени ТРИ, и они различимы (инв. #17)."""

    def test_a_literal_in_the_call_is_not_marked_as_a_hop(self):
        got = _sites(f'm = __import__("{_DOTTED}", fromlist=["x"])' + _NL)
        self.assertEqual(kmp.VIA_LITERAL, got[0].via)

    def test_a_hop_is_not_marked_as_a_literal(self):
        """ОБРАТНАЯ: иначе «починен род хопа» читалось бы как находка о литерале."""
        src = ("import importlib" + _NL + f'_M = "{_DOTTED}"' + _NL
               + "m = importlib.import_module(_M)" + _NL)
        self.assertEqual(kmp.VIA_HOP, _sites(src)[0].via)

    def test_an_unresolved_name_is_neither(self):
        src = ("import importlib" + _NL + "def f(x):" + _NL
               + "    return importlib.import_module(x)" + _NL)
        self.assertEqual(kmp.VIA_UNRESOLVED, _sites(src)[0].via)

    def test_the_three_provenances_are_three_distinct_values(self):
        """ОБРАТНАЯ: склей любые два — и один из родов станет невыразим."""
        self.assertEqual(3, len({kmp.VIA_LITERAL, kmp.VIA_HOP, kmp.VIA_UNRESOLVED}))

    def test_the_unresolved_outcome_still_names_the_form(self):
        for src, needle in (
            ('m = __import__(f"{_P}.thing_census")' + _NL, "JoinedStr"),
            ('m = __import__("a" + b)' + _NL, "BinOp"),
            ("m = __import__(meta['module'])" + _NL, "Subscript"),
            ("m = __import__(ca.NAME)" + _NL, "Attribute"),
        ):
            got = _sites(src)
            self.assertEqual([kmp.DYN_UNMEASURED], [s.outcome for s in got], src)
            self.assertIn("НЕ ЛИТЕРАЛ", got[0].why, src)
            self.assertIn(needle, got[0].why, src)

    def test_a_resolved_hop_carries_no_unmeasured_reason(self):
        """ОБРАТНАЯ: разрешённый хоп причиной «не измерено» не объясняется."""
        src = ("import importlib" + _NL + f'_M = "{_DOTTED}"' + _NL
               + "m = importlib.import_module(_M)" + _NL)
        self.assertNotIn("НЕ ЛИТЕРАЛ", _sites(src)[0].why)


class HopReachesBothReadersTest(unittest.TestCase):
    """Дверь ОДНА, и её зовут ОБА читателя — иначе ответов на вопрос ДВА (#274)."""

    def test_the_hop_yields_a_module_binding(self):
        src = ("import importlib" + _NL + f'_M = "{_DOTTED}"' + _NL
               + "census = importlib.import_module(_M)" + _NL)
        mods = kmp.dynamic_import_bindings(ast.parse(src), _KEYS)
        self.assertIn("census", mods,
                      "`mod = import_module(_MODNAME)` держит прибор под именем "
                      "`mod` ровно так же, как держал бы его литерал")

    def test_an_unresolved_name_yields_no_binding(self):
        """ОБРАТНАЯ: имя, которого не добыть, привязки не даёт."""
        src = ("import importlib" + _NL + "def f(x):" + _NL
               + "    census = importlib.import_module(x)" + _NL)
        self.assertEqual(set(), kmp.dynamic_import_bindings(ast.parse(src), _KEYS))

    def test_the_wiring_is_measured_by_ast(self):
        """Проводка — AST, а не подстрока: упоминание в докстринге зовом не является."""
        tree = ast.parse(kmp.__file__ and __import__("pathlib").Path(
            kmp.__file__).read_text(encoding="utf-8"))
        callers: dict[str, set[str]] = {}
        defs: list[str] = []
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            defs.append(fn.name)
            callers[fn.name] = {n.func.id for n in ast.walk(fn)
                                if isinstance(n, ast.Call)
                                and isinstance(n.func, ast.Name)}
        asked = callers.get("dynamic_import_sites", set())
        self.assertIn("module_literal_names", asked)
        self.assertIn("names_bound_in_nested_scopes", asked)
        self.assertIn("_hop_dotted", asked)
        for door in ("module_literal_names", "names_bound_in_nested_scopes",
                     "_hop_dotted"):
            self.assertEqual(1, defs.count(door),
                             f"вторая `def {door}` и есть ВТОРОЙ ответ на один вопрос")


class AcceptanceProbeSceneTest(unittest.TestCase):
    """Проба реестра: зелена на ЦЕЛОМ контуре, красна на КАЖДОМ рваном звене.

    Требование `.claude/rules/acceptance.md` п. 3. Обе сцены здесь ЗАКРЫВАЮТ
    выживших первого мутационного прогона #1485 — и дефектом КОДА не был ни
    один из них: это были ДЫРЫ СЦЕН (урок #1202/#1217/#1385/#1407, шестнадцатый
    раз подряд). Сцена, которой нет, не отличает «гейт нужен» от «гейт
    избыточен».
    """

    MEMBER = "spa_core/tests/test_recall_road_probe.py"
    SUBJECT_KEY = "spa_core.monitoring.subject_population_census"
    DETECTOR = "spa_core/monitoring/known_member_probe_census.py"

    def setUp(self):
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        self.repo = pathlib.Path(__file__).resolve().parents[2]
        self.probe = ca.PROBES["the_module_literal_hop_is_read_by_the_detector"]

    def _scene(self, *, detector_mutate=None, member_source=None) -> pathlib.Path:
        """Копия ЖИВОГО контура: детектор и ЖИВОЙ член хопа."""
        tmp = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        touched = False
        for rel in (self.DETECTOR, self.MEMBER):
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            src = (self.repo / rel).read_text(encoding="utf-8")
            out = src
            if rel == self.DETECTOR and detector_mutate is not None:
                out = detector_mutate(src)
            if rel == self.MEMBER and member_source is not None:
                out = member_source
            touched = touched or out != src
            dst.write_text(out, encoding="utf-8")
        if detector_mutate is not None or member_source is not None:
            self.assertTrue(touched, "сцена ничего не изменила — якорь стух, и "
                                     "звено осталось ЦЕЛЫМ: это НЕ «убита»")
        return tmp

    def test_the_probe_is_green_on_the_whole_contour(self):
        outcome, why = self.probe(None, repo_root=str(self._scene()))
        self.assertEqual(self.ca.SATISFIED, outcome, why)

    def test_a_detector_without_the_hop_door_is_refused_BY_NAME(self):
        """РВАНОЕ ЗВЕНО: двери `module_literal_names` в детекторе нет.

        Без этой сцены ранний перечень `hasattr` неотличим от избыточного
        гейта: при ЦЕЛОЙ двери он не меняет ничего, и мутация, снявшая его,
        ВЫЖИВАЛА (M11 первого прогона #1485). Его работа — превратить
        отсутствие двери в НАЗВАННЫЙ отказ вместо падения `AttributeError`,
        и спросить это можно только сценой БЕЗ двери.
        """
        outcome, why = self.probe(None, repo_root=str(self._scene(
            detector_mutate=lambda src: src.replace(
                "def module_literal_names(", "def _was_the_hop_door(", 1))))
        self.assertEqual(self.ca.NOT_SATISFIED, outcome, why)
        self.assertIn("module_literal_names", why,
                      "отказ обязан НАЗВАТЬ пропавшую дверь: «не удовлетворено» "
                      "без имени чинить нечем")

    def test_a_member_reached_only_by_find_spec_does_not_count(self):
        """РВАНОЕ ЗВЕНО: прибор НАЗВАН, но батарея его НЕ ЗАПУСКАЛА.

        `find_spec(_MODNAME)` даёт точечное имя прибора и НЕ исполняет его.
        Спроси проба только `s.dotted in keys` — такой член зачёлся бы, и
        батарее достался бы прибор, которого она не запускала; мутация,
        снявшая фильтр по исходу и роду, ВЫЖИВАЛА на ЖИВОМ члене, потому что
        тот разрешается хопом честно (M12 первого прогона #1485).
        """
        source = ("import importlib.util" + _NL
                  + f'_MODNAME = "{self.SUBJECT_KEY}"' + _NL
                  + "spec = importlib.util.find_spec(_MODNAME)" + _NL)
        outcome, why = self.probe(None, repo_root=str(
            self._scene(member_source=source)))
        self.assertEqual(self.ca.NOT_SATISFIED, outcome, why)
        self.assertIn("ТОЛЬКО через модульную константу", why)

    def test_a_member_reached_by_import_module_does_count(self):
        """ОБРАТНАЯ половина ТОЙ ЖЕ сцены: тот же хоп, но ВВОЗЯЩИМ зовом.

        Без неё сцена выше не отличает «`find_spec` отвергнут» от «проба
        отвергает любой синтетический член».
        """
        source = ("import importlib" + _NL
                  + f'_MODNAME = "{self.SUBJECT_KEY}"' + _NL
                  + "mod = importlib.import_module(_MODNAME)" + _NL)
        outcome, why = self.probe(None, repo_root=str(
            self._scene(member_source=source)))
        self.assertEqual(self.ca.SATISFIED, outcome, why)

    def test_a_missing_member_is_unmeasured_not_a_verdict(self):
        """РВАНОЕ ЗВЕНО: известного члена нет в дереве ⇒ НЕ ИЗМЕРЕНО, не отказ."""
        tmp = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        (tmp / self.DETECTOR).parent.mkdir(parents=True)
        (tmp / self.DETECTOR).write_text(
            (self.repo / self.DETECTOR).read_text(encoding="utf-8"),
            encoding="utf-8")
        outcome, why = self.probe(None, repo_root=str(tmp))
        self.assertEqual(self.ca.UNMEASURED, outcome, why)
        self.assertIn("известного члена", why)

    def test_the_probe_takes_no_argument(self):
        """ОБРАТНАЯ половина входа: аргумент — НЕ ИЗМЕРЕНО с причиной."""
        outcome, why = self.probe("spa_core/x.py", repo_root=str(self.repo))
        self.assertEqual(self.ca.UNMEASURED, outcome, why)


if __name__ == "__main__":
    unittest.main()
