#!/usr/bin/env python3
"""ТРЕТЬЯ ДВЕРЬ ВВОЗА — батарея ввозит прибор ДИНАМИЧЕСКИ, точечной строкой (ADR-1303).

Положительный контроль у класса ЖИВОЙ: пара
`spa_core/monitoring/rule_second_copy_census.py × …/test_literal_neighbour_row_control.py`
снята ADR-1302 ЧУЖОЙ слепотой — батарея прибор исполняет, а дверь ввоза о форме
`__import__("<точечное имя>", fromlist=…)` не задавала ни одного вопроса.

У КАЖДОЙ сцены здесь есть ОБРАТНАЯ половина, и она отдельная: сцена, у которой
обратной половины нет, не отличает «дверь ответила верно» от «дверь отвечает так
всегда» (урок #1470 — обратная половина нужна КАЖДОЙ сцене, а не набору).
"""

from __future__ import annotations

import ast
import pathlib
import tempfile
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_SUBJECT = "spa_core/monitoring/thing_census.py"
_KEYS = frozenset({"spa_core.monitoring.thing_census"})


def _sites(source: str) -> list[kmp.DynImport]:
    return kmp.dynamic_import_sites(ast.parse(source))


def _outcomes(source: str) -> list[str]:
    return [s.outcome for s in _sites(source)]


class DynamicImportSitesTest(unittest.TestCase):
    """ЧЕТЫРЕ исхода двери, и каждый отличим от трёх остальных (инв. #17)."""

    def test_fromlist_makes_the_name_the_module(self):
        got = _sites('m = __import__("spa_core.monitoring.thing_census", fromlist=["x"])')
        self.assertEqual([kmp.DYN_BINDS], [s.outcome for s in got])
        self.assertEqual("spa_core.monitoring.thing_census", got[0].dotted)

    def test_without_fromlist_the_name_is_the_top_package(self):
        """ОБРАТНАЯ половина предыдущей: `fromlist` есть ПРЕДМЕТ вопроса.

        `__import__("a.b.c")` отдаёт `a`, а не `a.b.c`. Слей эти два исхода — и
        в модульные имена попало бы имя ВЕРХНЕГО пакета, то есть зовом прибора
        стал бы каждый зов по нему.
        """
        got = _sites('m = __import__("spa_core.monitoring.thing_census")')
        self.assertEqual([kmp.DYN_EXECUTES], [s.outcome for s in got])
        self.assertIn("ВЕРХНИЙ пакет", got[0].why)

    def test_positional_fromlist_counts_as_fromlist(self):
        """`fromlist` у `__import__` идёт ЧЕТВЁРТЫМ позиционным — не только `kw`."""
        self.assertEqual(
            [kmp.DYN_BINDS],
            _outcomes('m = __import__("spa_core.monitoring.thing_census",'
                      ' None, None, ["x"])'))

    def test_a_single_segment_name_needs_no_fromlist(self):
        """ОБРАТНАЯ половина: у одного звена верхний пакет И ЕСТЬ сам модуль."""
        self.assertEqual([kmp.DYN_BINDS], _outcomes('m = __import__("thing_census")'))

    def test_import_module_binds_the_module_itself(self):
        self.assertEqual(
            [kmp.DYN_BINDS],
            _outcomes('import importlib\n'
                      'm = importlib.import_module("spa_core.monitoring.thing_census")'))

    def test_find_spec_asks_existence_and_does_not_execute(self):
        """ОБРАТНАЯ половина ввоза: спецификация — вопрос, а не исполнение."""
        got = _sites('import importlib.util\n'
                     'm = importlib.util.find_spec("spa_core.monitoring.thing_census")')
        self.assertEqual([kmp.DYN_PROBE_ONLY], [s.outcome for s in got])
        self.assertIn("не исполнен", got[0].why)

    def test_a_name_that_is_not_a_literal_is_the_third_outcome(self):
        got = _sites('import importlib\n'
                     'def f(name):\n'
                     '    return importlib.import_module(name)')
        self.assertEqual([kmp.DYN_UNMEASURED], [s.outcome for s in got])
        self.assertIsNone(got[0].dotted)
        self.assertIn("НЕ ЛИТЕРАЛ", got[0].why)

    def test_an_f_string_name_is_the_third_outcome_too(self):
        """Замер 18.12: ровно эта форма даёт 52 зова в 37 файлах набора."""
        self.assertEqual(
            [kmp.DYN_UNMEASURED],
            _outcomes('import importlib\n'
                      'for n in ("a", "b"):\n'
                      '    importlib.import_module(f"spa_core.adapters.{n}")'))

    def test_a_call_with_no_arguments_is_not_a_site(self):
        """ОБРАТНАЯ половина третьего исхода: нечего и спрашивать.

        `__import__()` без аргументов исходом не является вовсе — объяви его
        `unmeasured`, и «не измерено» набралось бы из синтаксиса, а не из формы.
        """
        self.assertEqual([], _outcomes('__import__()'))

    def test_an_unrelated_call_is_not_a_site(self):
        self.assertEqual([], _outcomes('open("spa_core/monitoring/thing_census.py")'))


class DynamicImportBindingsTest(unittest.TestCase):
    """Имя, под которым батарея ДЕРЖИТ динамически ввезённый прибор."""

    def test_the_assigned_name_is_bound(self):
        tree = ast.parse('census = __import__("spa_core.monitoring.thing_census",'
                         ' fromlist=["x"])')
        self.assertEqual({"census"}, kmp.dynamic_import_bindings(tree, _KEYS))

    def test_a_foreign_module_is_not_bound(self):
        """ОБРАТНАЯ половина: совпадение формы — не совпадение ПРИБОРА."""
        tree = ast.parse('tmp = __import__("tempfile")')
        self.assertEqual(set(), kmp.dynamic_import_bindings(tree, _KEYS))

    def test_the_top_package_name_is_not_a_module_binding(self):
        """`DYN_EXECUTES` в модульные имена НЕ идёт — имя денотирует чужое."""
        tree = ast.parse('census = __import__("spa_core.monitoring.thing_census")')
        self.assertEqual(set(), kmp.dynamic_import_bindings(tree, _KEYS))

    def test_bare_self_is_not_a_binding(self):
        """Запиши `self` — и зовом прибора стал бы каждый `self.assertEqual`."""
        tree = ast.parse('class T:\n'
                         '    def t(self):\n'
                         '        self.census = __import__('
                         '"spa_core.monitoring.thing_census", fromlist=["x"])')
        self.assertEqual({"self.census"}, kmp.dynamic_import_bindings(tree, _KEYS))

    def test_battery_bindings_folds_the_third_door_in(self):
        tree = ast.parse('census = __import__("spa_core.monitoring.thing_census",'
                         ' fromlist=["x"])')
        mods, funcs = kmp.battery_bindings(tree, _KEYS)
        self.assertIn("census", mods)
        self.assertEqual(set(), funcs)

    def test_battery_bindings_without_the_form_stays_empty(self):
        """ОБРАТНАЯ половина: дверь не выдаёт имён там, где формы нет."""
        mods, funcs = kmp.battery_bindings(ast.parse('census = 1'), _KEYS)
        self.assertEqual((set(), set()), (mods, funcs))


class BatteriesOfUsesTheSameDoorTest(unittest.TestCase):
    """Привязка пары в `batteries_of` — ТА ЖЕ дверь, и своей копии у неё нет."""

    def _scene(self, battery_source: str):
        tmp = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        (tmp / "spa_core" / "monitoring").mkdir(parents=True)
        (tmp / "spa_core" / "tests").mkdir(parents=True)
        (tmp / "spa_core" / "monitoring" / "thing_census.py").write_text(
            "X = 1\n", encoding="utf-8")
        (tmp / "spa_core" / "tests" / "test_thing.py").write_text(
            battery_source, encoding="utf-8")
        return tmp

    def test_a_dynamically_importing_battery_is_bound(self):
        tmp = self._scene('census = __import__("spa_core.monitoring.thing_census",'
                          ' fromlist=["x"])\n')
        found, _ = kmp.batteries_of(tmp, [_SUBJECT])
        self.assertEqual({"spa_core/tests/test_thing.py": kmp.DOOR_IMPORT},
                         found[_SUBJECT])

    def test_a_find_spec_battery_is_not_bound(self):
        """ОБРАТНАЯ половина: прибор не исполнен ⇒ привязки нет."""
        tmp = self._scene('import importlib.util\n'
                          'spec = importlib.util.find_spec('
                          '"spa_core.monitoring.thing_census")\n')
        found, _ = kmp.batteries_of(tmp, [_SUBJECT])
        self.assertEqual({}, found[_SUBJECT])

    def test_the_top_package_form_still_binds_the_pair(self):
        """Исполнение и ИМЯ — разные утверждения: пара привязана, имя чужое."""
        tmp = self._scene('census = __import__("spa_core.monitoring.thing_census")\n')
        found, _ = kmp.batteries_of(tmp, [_SUBJECT])
        self.assertEqual({"spa_core/tests/test_thing.py": kmp.DOOR_IMPORT},
                         found[_SUBJECT])

    def test_the_third_outcome_reaches_the_receiver(self):
        """НЕ ИЗМЕРЕНО обязано быть ВИДНО: молчание выдало бы его за «ввоза нет»."""
        tmp = self._scene('import importlib\n'
                          'def f(name):\n'
                          '    return importlib.import_module(name)\n')
        seen: list = []
        found, _ = kmp.batteries_of(tmp, [_SUBJECT], dyn_unmeasured=seen)
        self.assertEqual({}, found[_SUBJECT])
        self.assertEqual(1, len(seen), seen)
        self.assertEqual("spa_core/tests/test_thing.py", seen[0][0])

    def test_without_a_receiver_the_third_outcome_changes_no_verdict(self):
        """ОБРАТНАЯ половина: приёмник НЕОБЯЗАТЕЛЕН, арность возврата не тронута."""
        tmp = self._scene('import importlib\n'
                          'def f(name):\n'
                          '    return importlib.import_module(name)\n')
        found, unparsed = kmp.batteries_of(tmp, [_SUBJECT])
        self.assertEqual(({_SUBJECT: {}}, {}), (found, unparsed))

    def test_both_readers_call_the_one_door_and_neither_carries_a_copy(self):
        """Проводка меряется AST: два ответа на один вопрос — дефект #274.

        Разойдись копии, привязку давал бы читатель, чьё имя короче набрать.
        """
        src = pathlib.Path(kmp.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        callers: dict[str, set[str]] = {}
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            called = {node.func.id for node in ast.walk(fn)
                      if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
            callers[fn.name] = called
        self.assertIn("dynamic_import_sites", callers.get("dynamic_import_bindings", set()))
        self.assertIn("dynamic_import_bindings", callers.get("battery_bindings", set()))
        self.assertIn("dynamic_import_sites", callers.get("batteries_of", set()))
        # Дверь определена РОВНО ОДИН раз: вторая `def` того же имени и есть копия.
        defs = [fn.name for fn in ast.walk(tree)
                if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))]
        self.assertEqual(1, defs.count("dynamic_import_sites"))


class LiveKnownMemberTest(unittest.TestCase):
    """ИЗВЕСТНЫЙ ЧЛЕН в ЖИВОМ дереве, названный НЕ из ответа прибора (ADR-1040).

    Сцена в одноразовом каталоге проверяет ту форму, которую автор держал в
    голове, и потому не способна опровергнуть саму форму. Член назван карточкой
    `inbox-izmerit-naselenie-formy-batareya-vvozit`, а не выводом переписи.
    """

    PROBER = "spa_core/monitoring/rule_second_copy_census.py"
    BATTERY = "spa_core/tests/test_literal_neighbour_row_control.py"

    def setUp(self):
        self.repo = pathlib.Path(__file__).resolve().parents[2]
        for rel in (self.PROBER, self.BATTERY):
            if not (self.repo / rel).exists():
                self.skipTest(f"известного члена нет в дереве: {rel}")

    def test_the_live_known_member_is_bound(self):
        found, _ = kmp.batteries_of(self.repo, [self.PROBER], [self.BATTERY])
        self.assertEqual(kmp.DOOR_IMPORT, found[self.PROBER].get(self.BATTERY),
                         "известный член класса обязан быть привязан ТРЕТЬЕЙ дверью")

    def test_the_known_member_is_invisible_to_the_two_older_doors(self):
        """ОБРАТНАЯ половина: без третьей двери пара НЕ НАХОДИТСЯ.

        Это и есть цена слепоты — именно её ADR-1302 сделал видимой, сняв
        случайную маскировку третьим исходом по позиции.
        """
        tree = ast.parse((self.repo / self.BATTERY).read_text(encoding="utf-8"))
        keys = kmp.subject_keys(self.PROBER)
        statics = {alias.name for node in ast.walk(tree)
                   if isinstance(node, ast.Import) for alias in node.names}
        statics |= {node.module or "" for node in ast.walk(tree)
                    if isinstance(node, ast.ImportFrom)}
        self.assertFalse(statics & keys, "оператора `import` у этой пары нет")
        self.assertEqual(set(), kmp.loader_bindings(tree, keys),
                         "загрузчика по пути у этой пары нет")
        self.assertTrue(kmp.dynamic_import_bindings(tree, keys),
                        "а ТРЕТЬЯ дверь её находит")


class AcceptanceProbeTest(unittest.TestCase):
    """Проба реестра приёмки: зелена на ЦЕЛОМ контуре, красна на КАЖДОМ рваном звене.

    Требование `.claude/rules/acceptance.md` п. 3. Звено называется явно, и
    подстрокой проба не проходит (ADR-333): сцены рвут ПОВЕДЕНИЕ двери, а не
    упоминание её имени в тексте.
    """

    NAME = "the_dynamic_import_door_is_read_by_the_detector"

    def setUp(self):
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        self.repo = pathlib.Path(__file__).resolve().parents[2]
        self.probe = ca.PROBES[self.NAME]

    def _scene(self, mutate=None) -> pathlib.Path:
        """Копия ЖИВОГО дерева по ссылкам: детектор и две живые батареи."""
        tmp = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        touched = False
        for rel in ("spa_core/monitoring/known_member_probe_census.py",
                    "spa_core/tests/test_literal_neighbour_row_control.py",
                    "spa_core/tests/test_trim_optimum.py"):
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            src = (self.repo / rel).read_text(encoding="utf-8")
            out = mutate(rel, src) if mutate else src
            touched = touched or out != src
            dst.write_text(out, encoding="utf-8")
        # «НЕ ПРИМЕНЕНА» и «убита» — РАЗНЫЕ утверждения, и до ADR-1304 они были
        # неотличимы: `str.replace` по стухшему якорю молчит, сцена получает
        # ЦЕЛУЮ дверь, и контроль зеленеет на неразорванном звене. Ровно это
        # и случилось, когда ADR-1304 вложил ветку третьего исхода в `else:`
        # и отступ якоря съехал на четыре пробела.
        if mutate is not None:
            self.assertTrue(touched,
                            "мутация не изменила НИ ОДНОГО файла сцены — якорь "
                            "стух, и звено осталось ЦЕЛЫМ: это НЕ «убита»")
        return tmp

    def test_the_probe_is_green_on_the_whole_contour(self):
        outcome, why = self.probe(None, repo_root=str(self._scene()))
        self.assertEqual(self.ca.SATISFIED, outcome, why)

    def test_a_missing_door_breaks_it_by_name(self):
        """РВАНОЕ ЗВЕНО: двери `dynamic_import_sites` в детекторе нет."""
        def mutate(rel, src):
            if rel.endswith("known_member_probe_census.py"):
                return src.replace("def dynamic_import_sites(", "def _was_the_door(", 1)
            return src
        outcome, why = self.probe(None, repo_root=str(self._scene(mutate)))
        self.assertEqual(self.ca.NOT_SATISFIED, outcome, why)
        self.assertIn("dynamic_import_sites", why)

    def test_a_door_blind_to_fromlist_breaks_it(self):
        """РВАНОЕ ЗВЕНО: `fromlist` перестал быть предметом вопроса."""
        def mutate(rel, src):
            if rel.endswith("known_member_probe_census.py"):
                return src.replace(
                    'if tail == "import_module" or has_fromlist or "." not in dotted:',
                    "if True:", 1)
            return src
        outcome, why = self.probe(None, repo_root=str(self._scene(mutate)))
        self.assertEqual(self.ca.NOT_SATISFIED, outcome, why)
        self.assertIn("ВЕРХНИЙ пакет", why)

    def test_a_door_that_counts_find_spec_as_an_import_breaks_it(self):
        """РВАНОЕ ЗВЕНО: спецификация зачтена за исполнение."""
        def mutate(rel, src):
            if rel.endswith("known_member_probe_census.py"):
                return src.replace('if tail == "find_spec":',
                                   "if False:", 1)
            return src
        outcome, why = self.probe(None, repo_root=str(self._scene(mutate)))
        self.assertEqual(self.ca.NOT_SATISFIED, outcome, why)
        self.assertIn("find_spec", why)

    def test_a_door_that_swallows_the_third_outcome_breaks_it(self):
        """РВАНОЕ ЗВЕНО: не-литеральное имя молча стало «ввоза нет»."""
        def mutate(rel, src):
            if rel.endswith("known_member_probe_census.py"):
                return src.replace(
                    "                out.append(DynImport(\n"
                    "                    None, DYN_UNMEASURED, node.lineno,",
                    "                continue\n"
                    "                out.append(DynImport(\n"
                    "                    None, DYN_UNMEASURED, node.lineno,", 1)
            return src
        outcome, why = self.probe(None, repo_root=str(self._scene(mutate)))
        self.assertEqual(self.ca.NOT_SATISFIED, outcome, why)
        self.assertIn("третьим исходом", why)

    def test_a_missing_live_battery_is_unmeasured_not_a_verdict(self):
        """РВАНОЕ ЗВЕНО: известного члена нет в дереве ⇒ НЕ ИЗМЕРЕНО, не отказ."""
        tmp = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        rel = "spa_core/monitoring/known_member_probe_census.py"
        (tmp / rel).parent.mkdir(parents=True)
        (tmp / rel).write_text((self.repo / rel).read_text(encoding="utf-8"),
                               encoding="utf-8")
        outcome, why = self.probe(None, repo_root=str(tmp))
        self.assertEqual(self.ca.UNMEASURED, outcome, why)
        self.assertIn("известного члена", why)

    def test_the_probe_takes_no_argument(self):
        """ОБРАТНАЯ половина входа: аргумент — НЕ ИЗМЕРЕНО с причиной."""
        outcome, why = self.probe("spa_core/x.py", repo_root=str(self.repo))
        self.assertEqual(self.ca.UNMEASURED, outcome, why)

    def test_the_probe_does_not_pass_by_substring(self):
        """ADR-333: имя двери В ТЕКСТЕ пробу не удовлетворяет.

        Детектор, где от двери осталось только УПОМИНАНИЕ в комментарии, обязан
        остаться красным — иначе проба мерила бы слово, а не исход.
        """
        def mutate(rel, src):
            if rel.endswith("known_member_probe_census.py"):
                return src.replace(
                    "def dynamic_import_sites(",
                    "# dynamic_import_sites DYN_BINDS DYN_EXECUTES DYN_PROBE_ONLY\n"
                    "def _renamed_away(", 1)
            return src
        outcome, why = self.probe(None, repo_root=str(self._scene(mutate)))
        self.assertEqual(self.ca.NOT_SATISFIED, outcome, why)


if __name__ == "__main__":
    unittest.main()
