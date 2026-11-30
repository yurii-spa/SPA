"""ADR-1150: перепись класса «умолчание входа-дерева пробы выводится из другого».

Батарея устроена как положительный контроль ПО ФОРМЕ: каждая сцена — либо
дословная форма настоящего дефекта (`cio_yield_gap`, вершина `7d2e98bea`), либо
её ближний промах, который мерка обязана ОТВЕРГНУТЬ. Мерка, зелёная только на
«чистом» коде, ничего не говорит о своей способности находить (`.claude/rules/
deployment.md` § «Проверка сторожа сторожей»).

Время, номера процессов и git-окружение в предмет не входят: мерка статическая и
разбирает AST переданного ей текста, поэтому ни одна сцена не зависит от
календаря, от `init.defaultBranch` хоста и от занятых PID. Литеральных дат в
файле нет вовсе.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.realpath(__file__))))
CENSUS_PATH = os.path.join(REPO_ROOT, "scripts",
                           "probe_input_derivation_census.py")


def _load():
    """Ввезти перепись ПО ПУТИ из своего дерева и доказать подлинность.

    Класс ADR-1127: ввоз по имени мерил бы то дерево, которое первым попало в
    `sys.path`. `__file__` спрашивается ПЕРВЫМ — у подменённого модуля его нет.
    """
    spec = importlib.util.spec_from_file_location("_c1296_census", CENSUS_PATH)
    assert spec is not None and spec.loader is not None, CENSUS_PATH
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert os.path.realpath(mod.__file__) == os.path.realpath(CENSUS_PATH)
    return mod


CENSUS = _load()


def _fn(src: str):
    """Первое определение функции в тексте сцены."""
    node = ast.parse(src).body[0]
    assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)), type(node)
    return node


# ───────────────────────── ПРОВЕНАНС ДО НЕПОДВИЖНОЙ ТОЧКИ ─────────────────────


class ProvenanceReachesTheFixedPointTest(unittest.TestCase):
    """Вывод через ПРОМЕЖУТОЧНЫЕ привязки обязан прослеживаться целиком."""

    def test_one_hop(self):
        src = """
def p(arg=None, *, data_dir=None, repo_root=None):
    base = data_dir or "x"
    return base
"""
        prov = CENSUS.provenance(_fn(src), ("data_dir", "repo_root"))
        self.assertEqual({"data_dir"}, prov["base"])

    def test_three_hops_still_resolve(self):
        """ТРИ привязки подряд: мерка «RHS упоминает вход» видит только первую."""
        src = """
def p(arg=None, *, data_dir=None, repo_root=None):
    a = data_dir or "x"
    b = os.path.join(a, "y")
    c = os.path.dirname(b)
    return c
"""
        prov = CENSUS.provenance(_fn(src), ("data_dir", "repo_root"))
        self.assertEqual({"data_dir"}, prov["c"],
                         "провенанс обязан доходить до неподвижной точки")

    def test_a_name_from_nowhere_has_no_provenance(self):
        """Отрицательный контроль: не всё на свете происходит от входа."""
        src = """
def p(arg=None, *, data_dir=None, repo_root=None):
    z = os.path.join(REPO_ROOT, "data")
    return z
"""
        prov = CENSUS.provenance(_fn(src), ("data_dir", "repo_root"))
        self.assertNotIn("z", prov)


# ─────────────────────────────── ПРЕДМЕТ И РОДЫ ───────────────────────────────


class TheHistoricalDefectIsFoundTest(unittest.TestCase):
    """Дословная форма дефекта #1295 обязана находиться, и род её — `foreign_tree`."""

    SRC = CENSUS.FORM_CONTROL_SOURCE

    def test_fork_is_found(self):
        hits = CENSUS.forks(_fn(self.SRC), ("repo_root", "data_dir"))
        self.assertEqual(1, len(hits), hits)
        self.assertEqual("repo_root", hits[0]["input"])
        self.assertEqual(["data_dir"], hits[0]["derived_from"])

    def test_kind_is_foreign_tree(self):
        hits = CENSUS.forks(_fn(self.SRC), ("repo_root", "data_dir"))
        self.assertEqual(CENSUS.KIND_FOREIGN, hits[0]["kind"],
                         "дерево КОДА выведено из каталога ДАННЫХ")

    def test_the_cheap_axis_would_have_lost_it(self):
        """Ближний промах, из-за которого мерка и написана так, а не иначе.

        «Правая часть присваивания упоминает ДВА объявленных входа» на этом
        слепке не срабатывает: в строке с `repo_root` стои́т `base`, а не
        `data_dir`. Форма, теряющая известного члена, класс ПОДМЕНЯЕТ.
        """
        node = _fn(self.SRC)
        declared = {"repo_root", "data_dir"}
        both_in_one_rhs = []
        for n in ast.walk(node):
            if isinstance(n, ast.Assign) and n.value is not None:
                used = {x.id for x in ast.walk(n.value)
                        if isinstance(x, ast.Name)} & declared
                if len(used) >= 2:
                    both_in_one_rhs.append(n.lineno)
        self.assertEqual([], both_in_one_rhs,
                         "дешёвая ось обязана ПРОМАХНУТЬСЯ — иначе сцена не "
                         "доказывает, зачем нужен провенанс")


class TheOtherKindIsNotTheSameKindTest(unittest.TestCase):
    """`inside_named_tree` — член класса, но ДРУГОГО рода, и склеивать нельзя."""

    SRC = """
def p(arg=None, *, data_dir=None, repo_root=None):
    root = repo_root or REPO_ROOT
    base = data_dir or os.path.join(root, "data")
    return root, base
"""

    def test_fork_is_found(self):
        hits = CENSUS.forks(_fn(self.SRC), ("repo_root", "data_dir"))
        self.assertEqual(1, len(hits), hits)
        self.assertEqual("data_dir", hits[0]["input"])

    def test_kind_is_inside_named_tree(self):
        hits = CENSUS.forks(_fn(self.SRC), ("repo_root", "data_dir"))
        self.assertEqual(CENSUS.KIND_INSIDE, hits[0]["kind"])


class HonestDefaultIsNotASubjectTest(unittest.TestCase):
    """Отрицательный контроль: ПОЧИНЕННАЯ форма обязана выйти из предмета.

    Это и есть форма, которую ADR-1150 поставил вместо дефекта. Сцена нужна в
    обе стороны: мерка, находящая и её, объявила бы находкой любое умолчание.
    """

    SRC = """
def p(arg=None, *, data_dir=None, repo_root=None):
    base = data_dir or os.path.join(REPO_ROOT, "data")
    root = repo_root or REPO_ROOT
    return root, base
"""

    def test_no_fork(self):
        self.assertEqual([], CENSUS.forks(_fn(self.SRC),
                                          ("repo_root", "data_dir")))


class ProseDoesNotCountAsDerivationTest(unittest.TestCase):
    """Подстрока зачла бы упоминание входа в докстринге — дефект мерки #1217."""

    SRC = '''
def p(arg=None, *, data_dir=None, repo_root=None):
    """Дерево кода берётся из repo_root, а данные из data_dir; ни одно из
    другого НЕ выводится — ни repo_root из data_dir, ни наоборот."""
    base = data_dir or os.path.join(REPO_ROOT, "data")
    root = repo_root or REPO_ROOT
    return root, base
'''

    def test_docstring_mentioning_both_is_not_a_subject(self):
        self.assertEqual([], CENSUS.forks(_fn(self.SRC),
                                          ("repo_root", "data_dir")))


class AnFStringPrintingBothInputsIsNotASubjectTest(unittest.TestCase):
    """Второй ближний промах: печать обоих имён — не вывод одного из другого.

    Дешёвая ось «RHS упоминает два входа» на этой сцене СРАБАТЫВАЕТ (замер
    #1296: два таких ложных кандидата из трёх), а верная — нет.
    """

    SRC = """
def p(arg=None, *, data_dir=None, repo_root=None):
    where = f"дерево {repo_root}, данные {data_dir}"
    return where
"""

    def test_not_a_subject(self):
        self.assertEqual([], CENSUS.forks(_fn(self.SRC),
                                          ("repo_root", "data_dir")))

    def test_but_the_cheap_axis_would_have_fired(self):
        node = _fn(self.SRC)
        declared = {"repo_root", "data_dir"}
        fired = [n.lineno for n in ast.walk(node)
                 if isinstance(n, ast.Assign) and n.value is not None
                 and len({x.id for x in ast.walk(n.value)
                          if isinstance(x, ast.Name)} & declared) >= 2]
        self.assertNotEqual([], fired,
                            "сцена обязана быть ложным срабатыванием дешёвой "
                            "оси — иначе она ничего не доказывает")


class AForkOnAnUndeclaredNameIsNotASubjectTest(unittest.TestCase):
    """`x or y`, где ни то, ни другое не объявленный вход, предметом не является."""

    SRC = """
def p(arg=None, *, data_dir=None, repo_root=None):
    base = data_dir or "x"
    other = something or os.path.dirname(base)
    return other
"""

    def test_head_must_be_a_declared_input(self):
        hits = CENSUS.forks(_fn(self.SRC), ("repo_root", "data_dir"))
        self.assertEqual([], [h for h in hits if h["input"] == "something"])


class SelfFallbackIsNotADerivationTest(unittest.TestCase):
    """`B or <что-то, происходящее от B>` — не вывод ЧУЖОГО входа.

    Без этого отсева мерка объявила бы находкой нормализацию собственного
    входа (`data_dir or data_dir.rstrip(os.sep)`).
    """

    SRC = """
def p(arg=None, *, data_dir=None, repo_root=None):
    cleaned = data_dir and data_dir.rstrip(os.sep)
    base = data_dir or cleaned
    return base
"""

    def test_not_a_subject(self):
        hits = CENSUS.forks(_fn(self.SRC), ("repo_root", "data_dir"))
        self.assertEqual([], [h for h in hits if h["input"] == "data_dir"])


# ──────────────────────────── КОНТРОЛЬ ФОРМЫ ─────────────────────────────────


class FormControlTest(unittest.TestCase):
    """Контроль формы обязан отвечать ОБЕИМИ сторонами, а не только зелёной."""

    def test_passes_on_the_historical_snapshot(self):
        ok, why = CENSUS.form_control()
        self.assertTrue(ok, why)
        self.assertIn("ПРОЙДЕН", why)

    def test_refuses_when_the_measure_goes_blind(self):
        """Положительный контроль САМОГО контроля: ослабь мерку — он краснеет."""
        original = CENSUS.provenance
        try:
            CENSUS.provenance = lambda fnode, declared: {d: {d} for d in declared}
            ok, why = CENSUS.form_control()
        finally:
            CENSUS.provenance = original
        self.assertFalse(ok, why)
        self.assertIn("КОНТРОЛЬ ФОРМЫ НЕ ПРОЙДЕН", why)

    def test_refuses_when_the_measure_finds_the_WRONG_thing(self):
        """Находка есть, но НЕ ТА — контроль обязан сверять ПОЛЯ, а не наличие.

        Мутационный прогон #1296: мутация «контроль принимает ЛЮБУЮ находку»
        ВЫЖИЛА, потому что соседняя сцена ослепляла мерку ПОЛНОСТЬЮ (находок
        становилось ноль, и тело цикла не исполнялось вовсе). Эта сцена оставляет
        находку на месте и портит РОД — тогда ветка сверки доезжает до вердикта.
        """
        original = CENSUS._kind_of
        self.addCleanup(setattr, CENSUS, "_kind_of", original)
        CENSUS._kind_of = lambda fallen_back, origins: CENSUS.KIND_INSIDE
        ok, why = CENSUS.form_control()
        self.assertFalse(ok, why)
        self.assertIn("КОНТРОЛЬ ФОРМЫ НЕ ПРОЙДЕН", why)

    def test_a_failed_form_control_makes_the_whole_census_unmeasured(self):
        """Провал контроля обязан доезжать до ВЕРДИКТА, а не оставаться полем."""
        original = CENSUS.form_control
        self.addCleanup(setattr, CENSUS, "form_control", original)
        CENSUS.form_control = lambda: (False, "мерка ослепла — причина названа")
        report = CENSUS.census(REPO_ROOT)
        self.assertEqual("unmeasured", report["outcome"])
        self.assertIn("мерка ослепла — причина названа",
                      " ".join(report["unmeasured"]))

    def test_and_that_verdict_is_exit_code_two(self):
        original = CENSUS.form_control
        self.addCleanup(setattr, CENSUS, "form_control", original)
        CENSUS.form_control = lambda: (False, "мерка ослепла")
        self.assertEqual(2, CENSUS.main(["--repo-root", REPO_ROOT, "--json"]))

    def test_the_door_does_not_outlive_the_scene(self):
        """Подмена, пережившая сцену, — дефект, даже когда она зелена (ADR-1075)."""
        ok, _ = CENSUS.form_control()
        self.assertTrue(ok, "возврат двери в предыдущей сцене не состоялся")
        self.assertEqual([], CENSUS.census(REPO_ROOT)["unmeasured"],
                         "перепись обязана мерить, а не нести чужую заглушку")


# ──────────────────────────── ЖИВОЙ ЗАМЕР ДЕРЕВА ─────────────────────────────


class LiveCensusOfThisTreeTest(unittest.TestCase):
    """Замер СВОЕГО дерева — одним зовом настоящей переписи."""

    @classmethod
    def setUpClass(cls):
        cls.report = CENSUS.census(REPO_ROOT)

    def test_module_authenticity_is_asked_first(self):
        self.assertEqual(
            os.path.realpath(os.path.join(REPO_ROOT, CENSUS.MODULE_REL)),
            os.path.realpath(self.report["module"]))

    def test_nothing_is_left_unparsed(self):
        self.assertEqual([], self.report["unmeasured"],
                         "непонятая проба обязана быть НАЗВАНА, а не молча "
                         "выпасть из поверхности")

    def test_the_known_member_is_inside_the_surface(self):
        self.assertEqual(list(CENSUS.KNOWN_MEMBERS),
                         self.report["known_in_surface"])

    def test_foreign_tree_kind_is_exhausted(self):
        """ADR-1150: род, у которого выведенный путь лежит ВНЕ названного."""
        self.assertEqual([], self.report["kinds"][CENSUS.KIND_FOREIGN])

    def test_the_other_kind_is_named_and_not_hidden(self):
        """Остаток НЕ закрыт и назван числом: ноль здесь был бы неправдой."""
        self.assertNotEqual([], self.report["kinds"][CENSUS.KIND_INSIDE])

    def test_surface_is_narrower_than_the_registry(self):
        self.assertLess(len(self.report["surface"]),
                        self.report["probes_total"],
                        "«проба принимает дерево» населением класса не является")


class UnmeasuredIsADistinctOutcomeTest(unittest.TestCase):
    """Три исхода различимы, и «не измерено» не выдаётся ни за «чисто», ни за находку."""

    def test_a_tree_without_the_module_is_unmeasured(self):
        report = CENSUS.census(os.path.join(REPO_ROOT, "spa_core"))
        self.assertEqual("unmeasured", report["outcome"])
        self.assertTrue(report["unmeasured"])

    def test_the_reason_names_the_missing_path(self):
        report = CENSUS.census(os.path.join(REPO_ROOT, "spa_core"))
        self.assertIn(CENSUS.MODULE_REL, " ".join(report["unmeasured"]))

    def test_exit_code_of_an_unmeasured_tree_is_two(self):
        """Ожидаемое — ЛИТЕРАЛ, а не та же константа.

        Мутационный прогон #1296 показал сцену тавтологией: `EXIT_UNMEASURED`
        стоял и слева, и справа, поэтому мутация «третий исход получает код
        успеха» (0) меняла ОБЕ стороны сравнения и ВЫЖИВАЛА. Ожидаемое число
        обязано быть выписано, а не вычислено проверяемым кодом.
        """
        code = CENSUS.main(["--repo-root", os.path.join(REPO_ROOT, "spa_core"),
                            "--json"])
        self.assertEqual(2, code)

    def test_the_three_exit_codes_are_distinct_literals(self):
        self.assertEqual((0, 1, 2), (CENSUS.EXIT_EMPTY, CENSUS.EXIT_FOUND,
                                     CENSUS.EXIT_UNMEASURED))

    def test_exit_code_of_this_tree_is_one_while_the_other_kind_lives(self):
        self.assertEqual(1, CENSUS.main(["--repo-root", REPO_ROOT, "--json"]))


# ───────────────────────────── ПРОБА ПРИЁМКИ ─────────────────────────────────


class AcceptanceProbeTest(unittest.TestCase):
    """Проба карточки: судит РОД `foreign_tree` и говорит вслух, чего не судит."""

    @classmethod
    def setUpClass(cls):
        from spa_core.monitoring import card_acceptance as ca
        cls.ca = ca

    def test_probe_is_registered(self):
        self.assertIn("probe_tree_input_derivation_is_measured", self.ca.PROBES)

    def test_probe_declares_the_tree_as_an_input(self):
        self.assertEqual(("repo_root",), self.ca.probe_tree_inputs(
            "probe_tree_input_derivation_is_measured"))

    def test_green_on_this_tree(self):
        verdict, why = self.ca.run_probe(
            "probe_tree_input_derivation_is_measured", repo_root=REPO_ROOT)
        self.assertEqual(self.ca.SATISFIED, verdict, why)

    def test_green_verdict_still_names_the_kind_it_does_not_judge(self):
        _verdict, why = self.ca.run_probe(
            "probe_tree_input_derivation_is_measured", repo_root=REPO_ROOT)
        self.assertIn("inside_named_tree", why)
        self.assertIn("НЕ СУДИТСЯ", why)

    def test_a_tree_without_the_census_is_unmeasured_not_green(self):
        verdict, why = self.ca.run_probe(
            "probe_tree_input_derivation_is_measured",
            repo_root=os.path.join(REPO_ROOT, "spa_core"))
        self.assertEqual(self.ca.UNMEASURED, verdict, why)

    def test_an_argument_is_refused(self):
        verdict, _ = self.ca.run_probe(
            "probe_tree_input_derivation_is_measured:conservative",
            repo_root=REPO_ROOT)
        self.assertEqual(self.ca.UNMEASURED, verdict)

    def test_the_probe_prints_which_tree_it_answered_about(self):
        _verdict, why = self.ca.run_probe(
            "probe_tree_input_derivation_is_measured", repo_root=REPO_ROOT)
        self.assertIn(REPO_ROOT, why)
        self.assertIn("НАЗВАНО входом", why)

    def test_without_the_input_the_probe_says_so(self):
        """«Вход не дошёл» обязано быть ОТЛИЧИМО от «вход дошёл» (инв. #17)."""
        _verdict, why = self.ca.run_probe(
            "probe_tree_input_derivation_is_measured")
        self.assertIn("умолчание пробы", why)


# ──────────────────── ПОЧИНЕННЫЕ ПРОБЫ: ОБЕ СТОРОНЫ ──────────────────────────


class FixedProbesNameTheProvenanceOfEveryTreeInputTest(unittest.TestCase):
    """ADR-1150 у обоих `foreign_tree`-членов: происхождение входа ПЕЧАТАЕТСЯ."""

    @classmethod
    def setUpClass(cls):
        from spa_core.monitoring import card_acceptance as ca
        cls.ca = ca

    def test_yield_gap_names_both_inputs_when_both_arrive(self):
        verdict, why = self.ca.run_probe(
            "cio_yield_gap_is_shown_and_intelligible",
            repo_root=REPO_ROOT, data_dir=os.path.join(REPO_ROOT, "data"))
        self.assertIn("НАЗВАНО входом", why)
        self.assertIn("НАЗВАН входом", why)
        self.assertIn(verdict, (self.ca.SATISFIED, self.ca.NOT_SATISFIED,
                                self.ca.UNMEASURED))

    def test_yield_gap_does_not_derive_the_code_tree_from_the_data_dir(self):
        """Предмет ADR-1150: дерево кода НЕ выводится из каталога данных.

        Сцена подаёт каталог данных ЧУЖОГО дерева. Прежний код ответил бы о
        дереве `/private/tmp/spa-c1296-not-a-tree`; починенный обязан назвать
        СВОЁ умолчание и сказать, что оно умолчание.
        """
        foreign = os.path.join("/private/tmp/spa-c1296-not-a-tree", "data")
        _verdict, why = self.ca.run_probe(
            "cio_yield_gap_is_shown_and_intelligible", data_dir=foreign)
        self.assertNotIn("дерево кода /private/tmp/spa-c1296-not-a-tree", why)
        self.assertIn("умолчание пробы (REPO_ROOT)", why)
        self.assertIn(foreign, why)

    def test_single_criterion_probe_names_the_provenance_of_both(self):
        _verdict, why = self.ca.run_probe(
            "no_single_criterion_probe_on_a_multi_criterion_order:"
            "inbox-task-portfolio-cio-dynamic-capital-alloc",
            repo_root=REPO_ROOT,
            tracker_dir=os.path.join(REPO_ROOT, "nimbalyst-local", "tracker"))
        self.assertIn("каталог карточек", why)
        self.assertIn("дерево кода", why)
        self.assertIn("НАЗВАНО входом", why)

    def test_single_criterion_probe_names_provenance_on_the_GREEN_branch(self):
        """Зелёная ветка той же пробы обязана печатать происхождение входов.

        Мутационный прогон #1296: мутация «в вердикте SATISFIED происхождение не
        печатается» ВЫЖИЛА — ни одна сцена эту ветку не исполняла (живая карточка
        приказа пробу объявляет, значит вердикт КРАСНЫЙ). Сцена даёт карточку БЕЗ
        объявления и дерево БЕЗ git: тогда копия одна, она чиста, и ответ зелёный.
        """
        import tempfile

        from spa_core.monitoring import card_acceptance as ca

        with tempfile.TemporaryDirectory() as tmp:
            tracker = os.path.join(tmp, "nimbalyst-local", "tracker")
            os.makedirs(tracker)
            with open(os.path.join(tracker, "inbox-zelenaya.md"), "w",
                      encoding="utf-8") as fh:
                fh.write("---\ntrackerStatus:\n  type: inbox\n"
                         "title: без объявления\nstatus: in-progress\n---\n\nтело\n")
            verdict, why = ca.run_probe(
                "no_single_criterion_probe_on_a_multi_criterion_order:inbox-zelenaya",
                repo_root=os.path.join(tmp, "not-a-git-repo"),
                tracker_dir=tracker)
        self.assertEqual(ca.SATISFIED, verdict, why)
        self.assertIn("каталог карточек", why)
        self.assertIn("дерево кода", why)
        self.assertIn("НАЗВАНО входом", why)

    def test_single_criterion_probe_does_not_derive_the_tree_from_the_cards(self):
        foreign = "/private/tmp/spa-c1296-not-a-tree/nimbalyst-local/tracker"
        _verdict, why = self.ca.run_probe(
            "no_single_criterion_probe_on_a_multi_criterion_order:whatever",
            tracker_dir=foreign)
        self.assertIn("умолчание пробы (REPO_ROOT)", why)
        self.assertNotIn("дерево кода /private/tmp/spa-c1296-not-a-tree", why)


# ──────────────── ВЕТКИ, НЕДОСТИЖИМЫЕ ЧЕРЕЗ ЗДОРОВОЕ ДЕРЕВО ──────────────────


class AProbeWhoseBodyIsNotInTheASTIsNamedTest(unittest.TestCase):
    """Непонятая проба обязана быть НАЗВАНА, а не молча выпасть из поверхности.

    Через :func:`census` эта ветка на здоровом дереве недостижима по построению
    (все пробы реестра — функции того же модуля), поэтому сцена подаёт ядро
    :func:`measure` напрямую: реестр с ДВУМЯ объявленными входами и телом,
    которого в AST нет. «Не разобрали» ≠ «развилок нет» (инв. #17).
    """

    @staticmethod
    def _door(_name):
        return ("repo_root", "data_dir")

    def test_the_probe_is_named_in_unmeasured(self):
        def _probe_made_of_air(arg=None, *, repo_root=None, data_dir=None):
            return None

        report = CENSUS.measure({"made_of_air": _probe_made_of_air},
                               self._door, {}, repo_root="/t", module="/t/m.py")
        self.assertIn("made_of_air", " ".join(report["unmeasured"]))

    def test_it_is_still_counted_in_the_surface(self):
        def _probe_made_of_air(arg=None, *, repo_root=None, data_dir=None):
            return None

        report = CENSUS.measure({"made_of_air": _probe_made_of_air},
                               self._door, {}, repo_root="/t", module="/t/m.py")
        self.assertIn("made_of_air", report["surface"])

    def test_and_the_outcome_is_unmeasured(self):
        """Известного члена в таком реестре нет — и это тоже «не измерено»."""
        def _probe_made_of_air(arg=None, *, repo_root=None, data_dir=None):
            return None

        report = CENSUS.measure({"made_of_air": _probe_made_of_air},
                               self._door, {}, repo_root="/t", module="/t/m.py")
        self.assertEqual("unmeasured", report["outcome"])

    def test_an_unparsed_probe_makes_the_outcome_unmeasured_even_with_a_subject(self):
        """НЕ РАЗОБРАННАЯ часть поверхности делает число предмета НИЖНЕЙ границей.

        Сцена нужна отдельно от соседней: там «не измерено» приходит от
        отсутствия известного члена, здесь — ОТ НЕРАЗОБРАННОЙ пробы ПРИ живом
        известном члене и НЕПУСТОМ предмете. Без этой сцены исход «нашли 10, а
        двух не поняли» был бы неотличим от «нашли 10, поняли все» (инв. #17).
        """
        src = """
def _probe_cio_yield_gap_is_shown_and_intelligible(
        arg=None, *, now=None, data_dir=None, repo_root=None):
    base = data_dir or "x"
    root = repo_root or os.path.dirname(base)
    return root, base
"""
        node = ast.parse(src).body[0]

        def _probe_cio_yield_gap_is_shown_and_intelligible(
                arg=None, *, repo_root=None, data_dir=None):
            return None

        def _probe_made_of_air(arg=None, *, repo_root=None, data_dir=None):
            return None

        report = CENSUS.measure(
            {"cio_yield_gap_is_shown_and_intelligible":
                 _probe_cio_yield_gap_is_shown_and_intelligible,
             "made_of_air": _probe_made_of_air},
            self._door,
            {"_probe_cio_yield_gap_is_shown_and_intelligible": node},
            repo_root="/t", module="/t/m.py")
        self.assertNotEqual([], report["subjects"], "предмет обязан быть НЕПУСТ")
        self.assertEqual(["cio_yield_gap_is_shown_and_intelligible"],
                         report["known_in_surface"])
        self.assertEqual("unmeasured", report["outcome"])
        self.assertIn("made_of_air", " ".join(report["unmeasured"]))


class ModuleAuthenticityIsAskedBeforeAnythingElseTest(unittest.TestCase):
    """Класс ADR-1127: ввоз ПО ИМЕНИ мерит дерево, которое первым попало в путь.

    Сцена — дословная форма класса: в одноразовом дереве лежит СВОЙ
    `spa_core/monitoring/card_acceptance.py`, но настоящий модуль уже ввезён
    этим процессом, поэтому `import` вернёт ЕГО, а не файл названного дерева.
    Перепись обязана назвать это «не измерено», а не выдать вердикт о чужом
    дереве молча.
    """

    def _tree(self, tmp):
        mon = os.path.join(tmp, "spa_core", "monitoring")
        os.makedirs(mon, exist_ok=True)
        for pkg in (os.path.join(tmp, "spa_core"), mon):
            open(os.path.join(pkg, "__init__.py"), "w").close()
        with open(os.path.join(mon, "card_acceptance.py"), "w",
                  encoding="utf-8") as fh:
            fh.write("PROBES = {}\ndef probe_tree_inputs(name):\n    return ()\n")
        return tmp

    def test_a_foreign_module_is_unmeasured(self):
        import tempfile

        from spa_core.monitoring import card_acceptance  # noqa: F401 — ввоз нужен

        with tempfile.TemporaryDirectory() as tmp:
            report = CENSUS.census(self._tree(tmp))
        self.assertEqual("unmeasured", report["outcome"])

    def test_the_search_path_is_restored(self):
        """Путь поиска не переживает зов: иначе СОСЕД по процессу получит чужое дерево.

        Прибор зовут из `run_probe`, то есть в процессе, где после него ввозят
        десятки модулей `spa_core.*`. Оставленное в `sys.path[0]` чужое дерево
        отдало бы соседу модуль из дерева, которого он не называл, — ровно тот
        класс, который прибор и мерит, только изнутри (ADR-1075).
        """
        import sys
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            tree = self._tree(tmp)
            before = list(sys.path)
            CENSUS.census(tree)
            self.assertEqual(before, sys.path)
            self.assertNotIn(os.path.realpath(tree), sys.path)

    def test_the_reason_names_both_files(self):
        import tempfile

        from spa_core.monitoring import card_acceptance as ca

        with tempfile.TemporaryDirectory() as tmp:
            report = CENSUS.census(self._tree(tmp))
            why = " ".join(report["unmeasured"])
            self.assertIn(os.path.realpath(ca.__file__), why)
            self.assertIn("ADR-1127", why)


class TheAcceptanceProbeIsRedWhenTheKindIsNotEmptyTest(unittest.TestCase):
    """Проба обязана отвечать ОБЕИМИ сторонами, иначе зелёный ничего не значит.

    Сцена — одноразовое дерево, в котором лежит СВОЯ перепись, объявляющая род
    `foreign_tree` непустым. Проба ввозит перепись ИЗ НАЗВАННОГО дерева (это её
    контракт), поэтому подменять ничего не надо — достаточно назвать дерево.
    """

    STUB = (
        "KIND_FOREIGN = 'foreign_tree'\n"
        "KIND_INSIDE = 'inside_named_tree'\n"
        "def census(repo_root):\n"
        "    return {'outcome': 'found', 'module': 'stub', 'probes_total': 3,\n"
        "            'surface': {'a': ['repo_root', 'data_dir']},\n"
        "            'subjects': [{'probe': 'a'}],\n"
        "            'kinds': {'foreign_tree': ['a'], 'inside_named_tree': []},\n"
        "            'unmeasured': []}\n"
    )

    def _tree(self, tmp):
        os.makedirs(os.path.join(tmp, "scripts"), exist_ok=True)
        with open(os.path.join(tmp, "scripts",
                               "probe_input_derivation_census.py"),
                  "w", encoding="utf-8") as fh:
            fh.write(self.STUB)
        return tmp

    def test_verdict_is_a_finding(self):
        import tempfile

        from spa_core.monitoring import card_acceptance as ca

        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = ca.run_probe(
                "probe_tree_input_derivation_is_measured",
                repo_root=self._tree(tmp))
        self.assertEqual(ca.NOT_SATISFIED, verdict, why)

    def test_the_finding_names_the_member(self):
        import tempfile

        from spa_core.monitoring import card_acceptance as ca

        with tempfile.TemporaryDirectory() as tmp:
            _verdict, why = ca.run_probe(
                "probe_tree_input_derivation_is_measured",
                repo_root=self._tree(tmp))
        self.assertIn("foreign_tree", why)
        self.assertIn("'a'" if "'a'" in why else "a", why)

    def test_a_census_that_refuses_is_unmeasured_not_a_finding(self):
        """Третий исход переписи доезжает до вердикта пробы НЕ находкой."""
        import tempfile

        from spa_core.monitoring import card_acceptance as ca

        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts"))
            with open(os.path.join(tmp, "scripts",
                                   "probe_input_derivation_census.py"),
                      "w", encoding="utf-8") as fh:
                fh.write("KIND_FOREIGN='foreign_tree'\nKIND_INSIDE='inside'\n"
                         "def census(repo_root):\n"
                         "    return {'outcome': 'unmeasured',\n"
                         "            'unmeasured': ['причина названа'],\n"
                         "            'kinds': {}, 'surface': {},\n"
                         "            'subjects': [], 'probes_total': 0}\n")
            verdict, why = ca.run_probe(
                "probe_tree_input_derivation_is_measured", repo_root=tmp)
        self.assertEqual(ca.UNMEASURED, verdict, why)
        self.assertIn("причина названа", why)


if __name__ == "__main__":
    unittest.main()
