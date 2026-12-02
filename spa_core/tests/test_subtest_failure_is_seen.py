"""Падение под `self.subTest` ВИДНО мутационному прибору (ADR-1170, цикл #1318).

Положительный контроль — настоящая авария, а не украшение. Замер цикла #1305 (ADR-1158):
в батарее `test_owner_eye_surface_census.py` мутации 03·04·05 числились ВЫЖИВШИМИ при
полностью живом контроле, потому что контроль лежал в петле `self.subTest`, а короткая
сводка pytest печатает такое падение строкой

    SUBFAILED(bad='OWNER_NUMBER_FIELDS = ()') t/test_s.py::T::test_loop - Asserti...

ADR-826 (#951) научил прибор СЛОВУ `SUBFAILED` и закрепил ЧЕТЫРЕ формы суффикса — у всех
четырёх внутри НЕТ вложенной скобки. Параметр печатается через `repr`, поэтому кортеж,
словарь и строка со скобкой дают суффикс, внутри которого есть `)`; образец закрывался на
ПЕРВОЙ такой скобке, дальше требовал пробела и не находил — имя не извлекалось ВОВСЕ.
Ошибка шла в сторону НАХОДКИ: девять циклов подряд по сигналу «выжила ⇒ дыра сцены»
чинят сцены, и невидимый мере контроль приглашает либо выдумать дыру, либо ослабить код.

Контроль ДВУСТОРОННИЙ у каждого звена: там, где правка добавляет зрение, проверяется и
обратное — мутация без контроля обязана остаться `survived`, а не покраситься убитой.
"""

# FROZEN-DATE-OK: injected-clock — якорь "2026-01-01T00:00:00+00:00" передаётся
# прибору АРГУМЕНТОМ `now=` в `self.dmr.run(...)` (единственное место в файле, где
# литеральная дата встречается вовсе). Обе стороны закреплены: сам прогон батареи
# инъектирован входом `runner=`, стенных часов файл не спрашивает ни одной дверью, и
# подпроцесса, судящего о свежести, не поднимает — то есть девятая дверь
# (.claude/rules/deployment.md § «ИНЪЕКЦИЯ ЧАСОВ … ГРАНИЦЕ ПОДПРОЦЕССА») тут закрыта
# по построению. Претензию меряет AST: spa_core/tests/_injected_clock.py.
from __future__ import annotations

import ast
import importlib.util
import io
import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL_REL = "scripts/delta_mutation_run.py"


def _instrument():
    """Ввезти прибор ИЗ ЭТОГО дерева (ADR-796: дерево называется, а не угадывается)."""
    path = os.path.join(REPO_ROOT, TOOL_REL)
    spec = importlib.util.spec_from_file_location("dmr_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["dmr_under_test"] = module       # `dataclass` требует модуль в sys.modules
    spec.loader.exec_module(module)
    return module


#: Формы суффикса, ИЗМЕРЕННЫЕ на настоящем pytest 9.0.3, а не придуманные.
#: Первые четыре — закрепление ADR-826 (#951); последние пять — предмет ADR-1170.
MEASURED_FORMS = (
    ("FAILED обычный",
     "FAILED spa_core/tests/test_a.py::T::test_x - AssertionError: boom",
     "spa_core/tests/test_a.py::T::test_x"),
    ("ERROR сбора файла", "ERROR spa_core/tests/test_a.py",
     "spa_core/tests/test_a.py"),
    ("SUBFAILED без параметров", "SUBFAILED(<subtest>) t/test_a.py::T::test_x",
     "t/test_a.py::T::test_x"),
    ("SUBFAILED один параметр", "SUBFAILED(n=1) t/test_a.py::T::test_x",
     "t/test_a.py::T::test_x"),
    ("SUBFAILED параметр с пробелом", "SUBFAILED(n=1, k='a b') t/test_a.py::T::test_x",
     "t/test_a.py::T::test_x"),
    ("SUBFAILED квадратная метка",
     "SUBFAILED[метка с пробелом] t/test_a.py::T::test_x", "t/test_a.py::T::test_x"),
    ("SUBFAILED строка СО СКОБКАМИ — авария #1305",
     "SUBFAILED(bad='OWNER_NUMBER_FIELDS = ()') t/test_a.py::T::test_loop - Asserti...",
     "t/test_a.py::T::test_loop"),
    ("SUBFAILED кортеж",
     "SUBFAILED(case=('a', 'b')) t/test_a.py::T::test_tuple - AssertionError:...",
     "t/test_a.py::T::test_tuple"),
    ("SUBFAILED словарь с кортежем", "SUBFAILED(d={'k': (1,)}) t/test_a.py::T::test_d",
     "t/test_a.py::T::test_d"),
    ("SUBFAILED квадратная со скобкой", "SUBFAILED[f(x)] t/test_a.py::T::test_sq",
     "t/test_a.py::T::test_sq"),
    ("SUBFAILED НЕПАРНАЯ скобка в кавычках", "SUBFAILED(s='(') t/test_a.py::T::test_q",
     "t/test_a.py::T::test_q"),
)

#: Строки, которые сводкой НЕ являются. Обязаны дать пусто И не попасть в
#: «неразобранные»: иначе громкий отказ сработает на каждом прогоне и его отключат.
NOT_SUMMARY_LINES = (
    "1 failed, 2 passed in 0.5s",
    "PASSED t/test_a.py::T::t",
    "FAILEDX t/x.py::t",
    "  FAILED t/x.py::t",
    "",
)

#: Суффикс не закрылся ⇒ ТРЕТИЙ ИСХОД. Пустой набор имён здесь был бы «не измерено»
#: под видом «падений нет» — ровно дефект, ради которого написан этот файл.
UNCLOSED_SUFFIX_LINES = (
    "SUBFAILED(s='(, k=1) t/test_a.py::T::test_x",
    "SUBFAILED(n=1 t/test_a.py::T::test_x",
    "SUBFAILED(n=1)",
    "SUBFAILED[n=1 t/test_a.py::T::test_x",
    # Скобки НЕ СОШЛИСЬ. Сцена добавлена ПОСЛЕ прогона №1 мутаций: мутант «принимать
    # любую закрывающую» ВЫЖИЛ, и равенство его было ОПРОВЕРГНУТО перебором (177 156
    # строк алфавита `()[]'"\ x=,`, расхождений 5556) — то есть это была дыра СЦЕНЫ, а
    # не эквивалентный мутант. Направление опасное: без отказа дверь отдаёт ИМЯ, и
    # иногда мусорное («(», «)», «]»), вместо «НЕ РАЗОБРАНО».
    "SUBFAILED(] t/test_a.py::T::test_x",
    "SUBFAILED[) t/test_a.py::T::test_x",
    "SUBFAILED(]( t/test_a.py::T::test_x",
)


class DoorReadsEveryMeasuredForm(unittest.TestCase):
    """Дверь разбора короткой сводки. Формы измерены, а не угаданы."""

    def setUp(self) -> None:
        self.dmr = _instrument()

    def test_every_measured_form_yields_its_name(self) -> None:
        for label, line, want in MEASURED_FORMS:
            names, unparsed = self.dmr.parse_summary(line)
            self.assertEqual(
                (names, unparsed), ((want,), ()),
                f"форма «{label}» не разобрана: {line!r}")

    def test_the_incident_line_of_cycle_1305_is_seen(self) -> None:
        """Положительный контроль аварии: ТА САМАЯ строка обязана дать имя."""
        line = ("SUBFAILED(bad='OWNER_NUMBER_FIELDS = ()') "
                "spa_core/tests/test_owner_eye_surface_census.py::T::test_loop - X")
        names, unparsed = self.dmr.parse_summary(line)
        self.assertEqual(unparsed, (), "строка аварии объявлена неразобранной")
        self.assertEqual(
            names,
            ("spa_core/tests/test_owner_eye_surface_census.py::T::test_loop",),
            "имя из строки аварии #1305 не извлечено — мутация с живым контролем "
            "снова прочтётся как дыра покрытия")

    def test_a_line_that_is_not_a_summary_line_is_silent(self) -> None:
        for line in NOT_SUMMARY_LINES:
            names, unparsed = self.dmr.parse_summary(line)
            self.assertEqual(
                (names, unparsed), ((), ()),
                f"строка, не являющаяся сводкой, попала в вердикт: {line!r}")

    def test_an_unclosed_suffix_is_a_third_outcome_not_an_empty_answer(self) -> None:
        for line in UNCLOSED_SUFFIX_LINES:
            names, unparsed = self.dmr.parse_summary(line)
            self.assertEqual(names, (), f"из нечитаемой строки взято имя: {line!r}")
            self.assertEqual(
                len(unparsed), 1,
                f"нечитаемая строка не объявлена НЕРАЗОБРАННОЙ: {line!r} — пустой "
                f"набор имён здесь читался бы как «падений нет»")

    def test_many_lines_at_once_keep_both_channels(self) -> None:
        """Смешанный поток: имена и отказ приходят ОБА, а не вместо друг друга."""
        stdout = "\n".join([
            "=== short test summary info ===",
            "FAILED t/a.py::T::t1 - boom",
            "SUBFAILED(case=('a', 'b')) t/b.py::T::t2 - boom",
            "SUBFAILED(n=1 t/c.py::T::t3",
            "3 failed, 1 passed in 1.0s",
        ])
        names, unparsed = self.dmr.parse_summary(stdout)
        self.assertEqual(names, ("t/a.py::T::t1", "t/b.py::T::t2"))
        self.assertEqual(len(unparsed), 1)


class TheDoorIsOne(unittest.TestCase):
    """Второй копии разбора нет: иначе вердикт и отказ разъехались бы молча."""

    def test_parse_failures_has_no_parsing_of_its_own(self) -> None:
        source = io.open(os.path.join(REPO_ROOT, TOOL_REL), encoding="utf-8").read()
        tree = ast.parse(source)
        bodies = [n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == "parse_failures"]
        self.assertEqual(len(bodies), 1, "`parse_failures` объявлен не однажды")
        called = {n.func.id for n in ast.walk(bodies[0])
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn(
            "parse_summary", called,
            "`parse_failures` разбирает сводку САМ — вторая копия разойдётся с первой")
        self.assertFalse(
            [n for n in ast.walk(bodies[0])
             if isinstance(n, ast.Attribute) and n.attr in ("findall", "finditer")],
            "в `parse_failures` остался свой разбор образцом")

    def test_both_doors_agree_on_every_measured_form(self) -> None:
        dmr = _instrument()
        for label, line, want in MEASURED_FORMS:
            self.assertEqual(dmr.parse_failures(line), (want,),
                             f"узкая дверь не согласна с широкой на «{label}»")


class ClosedOutcomeList(unittest.TestCase):
    """Исход «сводка не разобрана» ПЕРВОКЛАССЕН, а не спрятан в «выжил»."""

    def setUp(self) -> None:
        self.dmr = _instrument()

    def test_the_new_outcome_is_in_the_closed_list_and_has_a_label(self) -> None:
        self.assertIn(self.dmr.SUMMARY_UNPARSED, self.dmr.OUTCOMES)
        missing = [o for o in self.dmr.OUTCOMES if o not in self.dmr._MARK]
        self.assertEqual(missing, [], f"исход без ярлыка печати: {missing} — печать "
                                      f"уронила бы прибор ровно на нём")

    def _report(self, outcome: str):
        spec = self.dmr.Spec(title="t", tests=("t/x.py",), mutations=(
            self.dmr.Mutation(name="m", file="pkg/mod.py", old="a", new="b"),))
        report = self.dmr.Report(spec, ())
        report.results.append(self.dmr.MutationResult(spec.mutations[0], outcome))
        return report

    def test_an_unparsed_summary_never_counts_as_measured(self) -> None:
        report = self._report(self.dmr.SUMMARY_UNPARSED)
        self.assertEqual(report.applied, 0,
                         "неразобранная сводка вошла в знаменатель «применено» — "
                         "«убито N из M» соврало бы о том, что измерено")
        self.assertEqual(report.exit_code(), self.dmr.RC_PARTIALLY_UNMEASURED,
                         "неразобранная сводка не дошла до НЕНУЛЕВОГО кода (инв. #17)")

    def test_a_survivor_still_reads_as_a_survivor(self) -> None:
        """Обратная половина: правка не красит убитым и не прячет находку."""
        report = self._report(self.dmr.SURVIVED)
        self.assertEqual(report.applied, 1)
        self.assertEqual(report.exit_code(), self.dmr.RC_MEASURED_SURVIVORS)

    def test_a_kill_still_reads_as_a_clean_measurement(self) -> None:
        report = self._report(self.dmr.KILLED)
        self.assertEqual(report.exit_code(), self.dmr.RC_MEASURED_CLEAN)


class TheRunListensToTheDoor(unittest.TestCase):
    """Проводка: дверь говорит «не разобрал», и ПРОГОН обязан это услышать.

    Прогон задаётся ВХОДОМ `runner=` (так прибор написан с самого начала), поэтому
    форму, которой сегодняшний pytest не печатает, можно подать сцене честно — не
    выдумывая вывод живого pytest и не трогая его версию.
    """

    def setUp(self) -> None:
        self.dmr = _instrument()
        import tempfile
        self._tmp = tempfile.TemporaryDirectory(prefix="run_listens_")
        self.tree = self._tmp.name
        os.makedirs(os.path.join(self.tree, "pkg"))
        with io.open(os.path.join(self.tree, "pkg", "mod.py"), "w",
                     encoding="utf-8") as fh:
            fh.write("def value():\n    return 1\n")
        self.spec = self.dmr.Spec(
            title="проводка", tests=("t/test_x.py",),
            mutations=(self.dmr.Mutation(name="m", file="pkg/mod.py",
                                         old="return 1", new="return 2"),))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, outs):
        """`outs` — ответы прогона по порядку: контроль шума, затем мутанты."""
        answers = list(outs)

        def runner(_tests):
            return answers.pop(0)

        return self.dmr.run(self.spec, repo_root=self.tree, runner=runner,
                            now="2026-01-01T00:00:00+00:00", pid=os.getpid(),
                            label="scene")

    UNCLOSED = "SUBFAILED(n=1 t/test_x.py::T::test_q"

    def test_an_unparsed_line_in_the_noise_control_refuses_the_whole_run(self) -> None:
        report = self._run([(1, self.UNCLOSED)])
        self.assertIsNotNone(
            report.unmeasured_reason,
            "контроль шума с нечитаемой строкой пропущен — база имён недостоверна, а "
            "вердикт мутантов берётся по РАЗНОСТИ с ней")
        self.assertEqual(report.exit_code(), self.dmr.RC_UNMEASURED)

    def test_an_unparsed_line_under_a_mutant_is_not_a_survivor(self) -> None:
        report = self._run([(1, "FAILED t/test_x.py::T::other - boom"),
                            (1, "FAILED t/test_x.py::T::other - boom\n" + self.UNCLOSED)])
        self.assertEqual([r.outcome for r in report.results],
                         [self.dmr.SUMMARY_UNPARSED],
                         "нечитаемая строка под мутантом прочтена как вердикт о нём")
        self.assertEqual(report.exit_code(), self.dmr.RC_PARTIALLY_UNMEASURED)
        self.assertEqual(report.applied, 0)

    def test_a_clean_new_failure_under_a_mutant_still_kills_it(self) -> None:
        """Обратная половина: проводка не красит «не измерено» всё подряд."""
        report = self._run([(0, "1 passed in 0.1s"),
                            (1, "SUBFAILED(case=('a', 'b')) t/test_x.py::T::test_loop")])
        self.assertEqual([r.outcome for r in report.results], [self.dmr.KILLED])
        self.assertEqual(report.results[0].new_failures,
                         ("t/test_x.py::T::test_loop",))
        self.assertEqual(report.exit_code(), self.dmr.RC_MEASURED_CLEAN)

    def test_a_mutant_nobody_sees_still_survives(self) -> None:
        report = self._run([(0, "1 passed in 0.1s"), (0, "1 passed in 0.1s")])
        self.assertEqual([r.outcome for r in report.results], [self.dmr.SURVIVED])
        self.assertEqual(report.exit_code(), self.dmr.RC_MEASURED_SURVIVORS)


class PopulationOfHiddenControlsIsNamed(unittest.TestCase):
    """Второй вопрос карточки: сколько контролей живёт ТОЛЬКО под петлёй."""

    @classmethod
    def setUpClass(cls) -> None:
        from spa_core.tests import _subtest_controls as sc
        cls.sc = sc
        cls.doc = sc.census(REPO_ROOT)

    def test_the_fork_is_named_and_unparsed_is_a_separate_number(self) -> None:
        doc = self.doc
        self.assertGreater(doc["files_in_surface"], 0, "охват пуст — замер не о наборе")
        self.assertLessEqual(doc["fork_lower"], doc["fork_upper"],
                             "вилка перевёрнута")
        self.assertEqual(
            doc["counts"][self.sc.CONTROL] + doc["counts"][self.sc.NO_CONTROL],
            doc["sites"], "перечень исходов сайта не ЗАКРЫТ")
        self.assertIsInstance(doc["unparsed"], list,
                              "«не разобрано» обязано быть ОТДЕЛЬНЫМ числом, не нулём")

    def test_the_cheap_axis_is_not_the_subject(self) -> None:
        """Петля БЕЗ утверждения существует — значит «файл зовёт subTest» мерой не является."""
        self.assertGreater(
            self.doc["counts"][self.sc.NO_CONTROL], 0,
            "ни одной петли без утверждения не найдено: тогда дешёвая ось совпала бы с "
            "предметом, и это надо перемерить, а не принять на слово")

    def test_a_control_inside_the_loop_is_recognised_and_a_bare_loop_is_not(self) -> None:
        """Двусторонний контроль САМОЙ переписи на одноразовом дереве."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="subtest_census_") as tmp:
            os.makedirs(os.path.join(tmp, "spa_core", "tests"))
            with io.open(os.path.join(tmp, "spa_core", "tests", "test_scene.py"),
                         "w", encoding="utf-8") as fh:
                fh.write("import unittest\n\n\n"
                         "class T(unittest.TestCase):\n"
                         # аргумент — ЛИТЕРАЛ-кортеж: только у него `repr` обязан
                         # дать скобку СТАТИЧЕСКИ. Переменная цикла дала бы «не
                         # измерено», и сцена не отличалась бы по той оси, о которой
                         # утверждает проверка (урок: сцена обязана двигать ТУ ось).
                         "    def test_method_control(self):\n"
                         "        for case in ((1, 2),):\n"
                         "            with self.subTest(case=(1, 2)):\n"
                         "                self.assertEqual(len(case), 2)\n\n"
                         # ВТОРАЯ форма утверждения — голый `assert`. Без неё мутант
                         # «не опознавать `ast.Assert`» выживал (прогон №1, мутация 16):
                         # сцена знала только `self.assert*`, то есть не двигала ось.
                         "    def test_bare_assert_control(self):\n"
                         "        for n in (1,):\n"
                         "            with self.subTest(n=n):\n"
                         "                assert n == 1\n\n"
                         "    def test_without_control(self):\n"
                         "        for n in (1,):\n"
                         "            with self.subTest(n=n):\n"
                         "                print(n)\n\n"
                         # ЧУЖОЙ контекст, чьё имя СОДЕРЖИТ «subTest» подстрокой. Без
                         # него мутант «опознавать подстрокой» выживал (прогон №1,
                         # мутация 18): сцена не двигала ось «имя МЕТОДА, не подстрока».
                         "    def test_not_a_subtest_at_all(self):\n"
                         "        for n in (1,):\n"
                         "            with self.notSubTest(n=n):\n"
                         "                assert n == 1\n")
            doc = self.sc.census(tmp)
        self.assertEqual(doc["sites"], 3,
                         "сайты посчитаны не по одному `with self.subTest` — чужой "
                         "контекст с «subTest» в ИМЕНИ зачтён петлёй")
        self.assertEqual(doc["counts"][self.sc.CONTROL], 2,
                         "утверждение внутри петли не опознано в ОБОИХ формах "
                         "(`self.assert*` и голый `assert`)")
        self.assertEqual(doc["counts"][self.sc.NO_CONTROL], 1,
                         "петля без утверждения зачтена контролем — ошибка в сторону "
                         "находки, то есть в сторону работы, которой не нужно делать")
        self.assertEqual(doc["fork_lower"], 1,
                         "кортеж в параметре не признан скобкой ПО ПОСТРОЕНИЮ")


class CensusUnreadableFileIsAThirdOutcome(unittest.TestCase):
    """Файл, который не разобрался, — ОТДЕЛЬНОЕ число, а не ноль (инв. #17).

    Сцена добавлена ПОСЛЕ прогона №1 мутаций: мутант «нечитаемый файл идёт нулём»
    выживал, потому что ни одна сцена не подавала переписи нечитаемый файл — то есть
    это была дыра СЦЕНЫ, а не эквивалентный мутант.
    """

    def test_a_broken_file_is_named_and_not_counted_as_clean(self) -> None:
        import tempfile
        from spa_core.tests import _subtest_controls as sc
        with tempfile.TemporaryDirectory(prefix="census_broken_") as tmp:
            os.makedirs(os.path.join(tmp, "spa_core", "tests"))
            base = os.path.join(tmp, "spa_core", "tests")
            with io.open(os.path.join(base, "test_broken.py"), "w",
                         encoding="utf-8") as fh:
                fh.write("def t(:\n")            # не разбирается ПО ПОСТРОЕНИЮ
            with io.open(os.path.join(base, "test_fine.py"), "w",
                         encoding="utf-8") as fh:
                fh.write("import unittest\n\n\n"
                         "class T(unittest.TestCase):\n"
                         "    def test_x(self):\n"
                         "        for n in (1,):\n"
                         "            with self.subTest(n=(1, 2)):\n"
                         "                assert n == 1\n")
            doc = sc.census(tmp)
        self.assertEqual(len(doc["unparsed"]), 1,
                         "нечитаемый файл не назван — «не разобрано» ушло нулём, и "
                         "перепись выдала бы НЕ ИЗМЕРЕННОЕ за измеренное")
        self.assertEqual(doc["unparsed"][0]["file"], "spa_core/tests/test_broken.py")
        self.assertTrue(doc["unparsed"][0]["why"], "причина не названа")
        # Обратная половина: читаемый сосед при этом ИЗМЕРЕН, а не потерян вместе с ним.
        self.assertEqual(doc["counts"][sc.CONTROL], 1)


class TheProbeItselfCanTurnRed(unittest.TestCase):
    """Проба, никогда не видевшая настоящей поломки, — украшение.

    Рвём ПО ОДНОМУ звену НАСТОЯЩЕГО прибора на одноразовой копии (порядок
    `test_delta_mutation_probe.py`), и проба обязана краснеть с НАЗВАННОЙ причиной.
    Якорь проверяется на единственность ДО подмены: подмена, не нашедшая якоря,
    оставила бы прибор исправным, проба позеленела бы, и это читалось бы как
    «звено защищено».

    Обе сцены добавлены ПОСЛЕ прогона №1 мутаций: мутанты «снять проверку `killed`» и
    «снять обратную половину» выживали — у пробы не было ни одной сцены ПОЛОМКИ.
    """

    def _stand(self, tmp: str) -> str:
        import shutil
        stand = os.path.join(tmp, "stand")
        os.makedirs(os.path.join(stand, "scripts"))
        shutil.copy2(os.path.join(REPO_ROOT, TOOL_REL),
                     os.path.join(stand, TOOL_REL))
        return stand

    def _patch(self, stand: str, old: str, new: str) -> None:
        path = os.path.join(stand, TOOL_REL)
        text = io.open(path, encoding="utf-8").read()
        found = text.count(old)
        self.assertEqual(found, 1, f"звено не найдено однозначно (вхождений {found}): "
                                   f"подмена ничего не рвёт, и зелёная проба читалась "
                                   f"бы как «звено защищено»")
        io.open(path, "w", encoding="utf-8").write(text.replace(old, new))

    def _probe(self, stand: str):
        from spa_core.monitoring import card_acceptance as ca
        return ca.PROBES["mutation_verdict_sees_a_subtest_failure"](
            None, repo_root=stand)

    def test_a_blind_suffix_reader_makes_the_probe_red_with_the_named_cause(self) -> None:
        """ЗВЕНО: суффикс не проходится ⇒ контроль под `subTest` снова невидим."""
        import tempfile
        from spa_core.monitoring import card_acceptance as ca
        with tempfile.TemporaryDirectory(prefix="probe_red_blind_") as tmp:
            stand = self._stand(tmp)
            self._patch(stand,
                        "        if line[rest_at:rest_at + 1] in _SUFFIX_BRACKETS:",
                        "        if False:")
            verdict, why = self._probe(stand)
        self.assertEqual(verdict, ca.NOT_SATISFIED,
                         f"слепой читатель суффикса не покраснил пробу: {why}")
        # ПРИЧИНА сверяется фразой ТОЙ ВЕТВИ, которая здесь и обязана сработать.
        # ИЗМЕРЕНО циклом #1319: при слепом суффиксе прибор объявляет мутанта УБИТЫМ,
        # взяв за имя сам суффикс (`(bad='OWNER_NUMBER_FIELDS`), поэтому красный даёт
        # ветвь СВЕРКИ ИМЕНИ, а не ветвь `killed != 1`. Прежняя редакция требовала
        # слово `subTest` — оно приходит в причину ещё и из ХВОСТА ВЫВОДА прибора (тот
        # печатает имя мутации «контроль только под subTest»), то есть условие было
        # выполнимо через чужой дамп при ЛЮБОЙ ветви отказа. Это УЖЕСТОЧЕНИЕ (инв. #16).
        self.assertIn("НЕ ПО ИМЕНИ теста", why,
                      f"красный пришёл НЕ от сверки ИМЕНИ теста: {why}")

    def test_an_instrument_blind_to_the_summary_word_makes_the_probe_red(self) -> None:
        """ЗВЕНО: слово сводки не опознаётся ⇒ падение не считается падением ВОВСЕ.

        Сцена добавлена циклом #1319 после прогона на финальных байтах #1318: мутант
        «снять проверку `killed != 1`» ВЫЖИЛ, потому что ни одна сцена не приводила
        пробу к ответу `killed == 0`. Соседняя сцена (слепой СУФФИКС) к нему не ведёт
        по построению — там прибор мутанта УБИВАЕТ, ошибаясь лишь в ИМЕНИ, и красный
        даёт другая ветвь. Ось мутанта двигает именно ЭТА подмена: без слова
        `SUBFAILED` строка не начинается ни одним словом сводки, падений прибор не
        видит ни одного, и живой контроль читается как выживший мутант.
        """
        import tempfile
        from spa_core.monitoring import card_acceptance as ca
        with tempfile.TemporaryDirectory(prefix="probe_red_word_") as tmp:
            stand = self._stand(tmp)
            self._patch(stand,
                        r'r"^(?:FAILED|ERROR|SUBFAILED)(?=[ \t(\[])"',
                        r'r"^(?:FAILED|ERROR)(?=[ \t(\[])"')
            verdict, why = self._probe(stand)
        self.assertEqual(verdict, ca.NOT_SATISFIED,
                         f"прибор, не знающий слова сводки, не покраснил пробу: {why}")
        self.assertIn("НЕ объявлена убитой", why,
                      "красный пришёл НЕ от проверки `killed` — ось мутанта «снять "
                      f"проверку killed» остаётся несторожённой: {why}")

    def test_a_reader_that_kills_everything_makes_the_probe_red_too(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: прибор, красящий убитым ВСЁ, тоже обязан краснить пробу.

        Без этого звена «проба зелена» означало бы лишь «что-то убито», и правка,
        объявляющая убитым любого мутанта, прошла бы насквозь.
        """
        import tempfile
        from spa_core.monitoring import card_acceptance as ca
        with tempfile.TemporaryDirectory(prefix="probe_red_kill_") as tmp:
            stand = self._stand(tmp)
            self._patch(stand,
                        "            if fresh:\n"
                        "                _land(MutationResult(mut, KILLED, new_failures=fresh))",
                        "            if True:\n"
                        "                _land(MutationResult(mut, KILLED, new_failures=fresh))")
            verdict, why = self._probe(stand)
        self.assertEqual(verdict, ca.NOT_SATISFIED,
                         f"прибор, убивающий ВСЁ, не покраснил пробу: {why}")
        self.assertIn("ДОБАВИТЬ", why,
                      "причина не названа обратной половиной")


class ProbeMeasuresTheOutcomeOnTheLiveInstrument(unittest.TestCase):
    """Проба приёмки карточки. Поднимает ЖИВОЙ прибор, обе сцены, ответы разные."""

    def test_the_declared_probe_is_registered_and_satisfied(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        name = "mutation_verdict_sees_a_subtest_failure"
        self.assertIn(name, ca.PROBES, "объявленной карточкой пробы нет в реестре")
        verdict, why = ca.PROBES[name](None, repo_root=REPO_ROOT)
        self.assertEqual(verdict, ca.SATISFIED, why)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
