#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея ПРОВОДКИ «вилка ↔ достижимый потолок» (заказ G1335 п. 1 (1)).

ПРЕДМЕТ. Перепись форм заголовка (`heading_form_census`, ADR-1377…1380) печатает
ВИЛКУ населения, верх которой есть ВЕРХНЯЯ ГРАНИЦА формы. Соседний прибор
(`unclassified_form_population_census`, ADR-1382) мерит ДОСТИЖИМЫЙ верх и на
замере #1571 назвал 5 310 против 14 381. **У читателя вилки не было к этому
числу НИ ОДНОЙ двери:** прочёл «14 381» — и о 5 310 не узнал. Проводка ставит
оба числа РЯДОМ, каждое со СВОИМ вопросом, и НЕ ПРАВИТ чужую формулу.

ЧЕГО БАТАРЕЯ НЕ УТВЕРЖДАЕТ. Что верх вилки неверен: для ЕГО вопроса он верен, и
проба `test_the_fork_formula_is_not_touched_by_the_wiring` стережёт это с той же
силой, с какой остальные стерегут появление второго числа.

Положительные контроли идут В ОБЕ СТОРОНЫ у каждой несущей двери: строка о
достижимом верхе ЕСТЬ при пройденной проводке И ОТСУТСТВУЕТ без неё; сверка
знаменателя молчит на совпавшем населении И кричит на разошедшемся; вердикт
переписи НЕ меняется ни в одном из четырёх исходов.

# FROZEN-DATE-OK: дата ЕСТЬ предмет — приём №3 правила
`.claude/rules/deployment.md`. Литеральные даты ниже суть ВХОД сцены: строка
заголовка, у которой перепись обязана назвать род `date`, то есть НЕ дойти до
`unclassified`. Часов НИ ОДНА дверь проводки не спрашивает — предмет её есть
ДОСЯГАЕМОСТЬ формы, а не свежесть чего-либо, поэтому претензия `injected-clock`
здесь была бы ЛОЖНОЙ: инъектировать нечего.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import os
import shutil
import sys
import tempfile
import textwrap
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SCRIPTS = os.path.join(_ROOT, "scripts")
_SRC = os.path.join(_SCRIPTS, "heading_form_census.py")
_NEIGHBOUR_SRC = os.path.join(_SCRIPTS, "unclassified_form_population_census.py")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load("heading_form_census", _SRC)
SRC_TEXT = io.open(_SRC, encoding="utf-8").read()
TREE = ast.parse(SRC_TEXT)
#: Разбор СОБСТВЕННОГО исходника — для сторожа сторожа (см. низ файла).
TREE_TESTS = ast.parse(io.open(os.path.abspath(__file__),
                               encoding="utf-8").read())


def _fn(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"в модуле нет функции {name!r}")


@contextlib.contextmanager
def _scene(pages):
    """Одноразовое дерево охвата; чистится всегда, в т. ч. на исключении."""
    root = tempfile.mkdtemp(prefix="c1572scene_")
    try:
        for rel, text in pages.items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path) or root, exist_ok=True)
            with io.open(path, "w", encoding="utf-8") as fh:
                fh.write(textwrap.dedent(text))
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


@contextlib.contextmanager
def _neighbour(stub):
    """Подмена СОСЕДА в `sys.modules`, возвращаемая всегда.

    ⚠️ Прямое присваивание без возврата здесь запрещено правилом
    `.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ» (ADR-1075): подмена,
    пережившая сцену, глушит чужой положительный контроль, и вредит она НЕ
    автору. `stub is None` означает «ввоз обязан УПАСТЬ».
    """
    name = "unclassified_form_population_census"
    had = name in sys.modules
    before = sys.modules.get(name)
    sys.modules[name] = stub
    try:
        yield
    finally:
        if had:
            sys.modules[name] = before
        else:
            sys.modules.pop(name, None)


class _Stub:
    """Сосед с объявленными дверями и НАЗНАЧЕННЫМ ответом."""

    def __init__(self, report, ceiling_pair=(0, 0)):
        self._report = report
        self._pair = ceiling_pair
        self.measure_calls = []

    def measure(self, root, patterns, **kw):
        self.measure_calls.append((root, tuple(patterns), kw))
        return self._report

    def ceiling(self, report):
        assert report is self._report, "сосед обязан судить СВОЙ отчёт"
        return self._pair


#: Дерево-сцена: один заголовок с ЦИФРОЙ (кандидат формы `clause`), один без
#: неё — оба обязаны дойти до `unclassified`, — и один, у которого перепись
#: назовёт СУБЪЕКТНУЮ форму (`date`), чтобы НИЗ ВИЛКИ был НЕ НУЛЬ.
#:
#: ⚠️ НЕНУЛЕВОЙ НИЗ — НЕСУЩЕЕ СВОЙСТВО СЦЕНЫ, А НЕ УКРАШЕНИЕ. Первая редакция
#: сцены давала ``lo = 0``, и при нулевом низе ``lo + reachable`` совпадает с
#: ``reachable`` ТОЖДЕСТВЕННО: мутация «верх забыл низ вилки» (M9) под такой
#: сценой ВЫЖИЛА, а мутация «запретная правка подменила верх вилки» (M17) —
#: вместе с ней, потому что при ``lo = 0`` вердикт уходит в ветку «ЗАМЕР НУЛЯ»,
#: где ``hi`` не печатается вовсе. Обе — ДЫРЫ СЦЕНЫ, не дефекты кода.
SCENE_PAGES = {
    "alpha.md": """\
        # Заголовок без единой цифры здесь
        текст

        ## Второй заголовок тоже без цифр
        текст
        """,
    "beta.md": """\
        # Разбор п. 7 этого правила
        текст
        """,
    "gamma.md": """\
        # Замер 2026-08-04 — авария доставки
        текст
        """,
}


class TheWiringPutsBothNumbersSideBySide(unittest.TestCase):
    """НЕСУЩЕЕ: читатель вилки ВИДИТ достижимый верх, и видит, что вопросы разные."""

    def setUp(self):
        self.patterns = list(M.DEFAULT_SURFACE)

    def _report(self, root):
        return M.census(root, self.patterns)

    def test_the_scene_really_produces_unclassified_headings(self):
        """ПРЕДПОСЫЛКА СЦЕНЫ — ИЗМЕРЕНА, а не предположена.

        Сцена, у которой `unclassified` пуст, зеленит ЛЮБУЮ проводку: верх
        вилки совпал бы с низом, и подмена потолка ничего бы не меняла. Урок
        мутаций #1571 — «проверка есть, а пути к ней не ведёт ни одна сцена».
        """
        with _scene(SCENE_PAGES) as root:
            report = self._report(root)
            self.assertGreater(report["tally"][M.FORM_NONE], 0,
                               "сцена не родила ни одного НЕ РАЗОБРАНО — "
                               "различать ей нечего")
            lo, hi = M.fork(report)
            self.assertGreater(hi, lo, "верх вилки равен низу — сцена слепа")
            self.assertGreater(lo, 0,
                               "НИЗ ВИЛКИ НУЛЕВОЙ: при lo = 0 «lo + reachable» "
                               "тождественно равно «reachable», и сцена не "
                               "различает, чьё это число (дыра, нашедшая себя "
                               "мутациями M9/M17 первого прогона)")

    def test_the_reachable_top_is_lo_plus_the_neighbours_reachable(self):
        with _scene(SCENE_PAGES) as root:
            report = self._report(root)
            lo, hi = M.fork(report)
            unclassified = report["tally"][M.FORM_NONE]
            stub = _Stub({"unclassified": unclassified, "unmeasured": []},
                         ceiling_pair=(3, unclassified - 3))
            with _neighbour(stub):
                reach = M.reachable_top(report, root, self.patterns)
            self.assertEqual(reach["unmeasured"], [])
            self.assertEqual(reach["reachable"], 3)
            self.assertEqual(reach["unreachable"], unclassified - 3)
            self.assertEqual(reach["top"], lo + 3)
            self.assertEqual((reach["fork_lo"], reach["fork_hi"]), (lo, hi))

    def test_the_neighbour_is_asked_about_the_same_tree_and_surface(self):
        """Сосед, спрошенный о ДРУГОМ дереве, ответил бы о чужом населении."""
        with _scene(SCENE_PAGES) as root:
            report = self._report(root)
            stub = _Stub({"unclassified": report["tally"][M.FORM_NONE],
                          "unmeasured": []}, ceiling_pair=(1, 0))
            with _neighbour(stub):
                M.reachable_top(report, root, self.patterns, rubric_pages=5)
            self.assertEqual(len(stub.measure_calls), 1)
            asked_root, asked_surface, asked_kw = stub.measure_calls[0]
            self.assertEqual(asked_root, root)
            self.assertEqual(list(asked_surface), self.patterns)
            self.assertEqual(asked_kw.get("rubric_pages"), 5,
                             "порог рубрики обязан доехать до соседа: иначе он "
                             "мерил бы НЕ ТО население")

    def test_the_report_prints_the_reachable_top_and_says_the_questions_differ(self):
        with _scene(SCENE_PAGES) as root:
            report = self._report(root)
            lo, _hi = M.fork(report)
            unclassified = report["tally"][M.FORM_NONE]
            stub = _Stub({"unclassified": unclassified, "unmeasured": []},
                         ceiling_pair=(2, unclassified - 2))
            with _neighbour(stub):
                reach = M.reachable_top(report, root, self.patterns)
            text = M.render(report, None, reach)
            self.assertIn("ДОСТИЖИМЫЙ верх", text)
            self.assertIn(str(lo + 2), text)
            self.assertIn("РАЗНЫЕ вопросы", text,
                          "читатель обязан узнать, что числа не подменяют друг "
                          "друга — иначе рядом стоят два числа без объяснения")

    def test_without_the_wiring_the_line_is_absent(self):
        """ОБРАТНАЯ ПОЛОВИНА: проба выше что-то ИЗМЕРЯЕТ, а не всегда зелена."""
        with _scene(SCENE_PAGES) as root:
            report = self._report(root)
            text = M.render(report, None, None)
            self.assertNotIn("ДОСТИЖИМЫЙ верх", text)
            self.assertIn("ВИЛКА населения", text,
                          "вилка обязана печататься и БЕЗ проводки")


class TheThreeOtherOutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17: измерено · НЕ ИЗМЕРЕНО с ПРИЧИНОЙ · и причины РАЗНЫЕ."""

    def setUp(self):
        self.patterns = list(M.DEFAULT_SURFACE)

    def _report_and_root(self, stack):
        root = stack.enter_context(_scene(SCENE_PAGES))
        return M.census(root, self.patterns), root

    def test_a_neighbour_that_cannot_be_imported_is_unmeasured_not_zero(self):
        """`sys.modules[имя] = None` заставляет САМ ввоз упасть ImportError.

        Сцена «объект без атрибутов» этого НЕ воспроизводит: ввоз у неё
        УДАЁТСЯ, и отвечает потом проверка дверей — то есть сцена щупала бы
        соседнюю пробу, а не эту (найдено первым прогоном батареи).
        """
        with contextlib.ExitStack() as stack:
            report, root = self._report_and_root(stack)
            with _neighbour(None):
                reach = M.reachable_top(report, root, self.patterns)
        self.assertIsNone(reach["top"])
        self.assertIsNone(reach["reachable"])
        self.assertIsNone(reach["unclassified_seen"])
        self.assertTrue(reach["unmeasured"])
        joined = " ".join(reach["unmeasured"])
        self.assertIn("не ввезён", joined,
                      "причина обязана назвать, что упал ИМЕННО ввоз")
        self.assertIn("ADR-1382", joined,
                      "читатель обязан узнать, ЧЬЮ дверь не нашли")
        self.assertNotIn("measure", joined,
                         "это ДРУГОЙ исход, чем «дверь отсутствует», и "
                         "путать их значит слить две причины в одну")

    def test_a_neighbour_without_the_measure_door_is_unmeasured(self):
        class _HalfDoor:
            def ceiling(self, report):              # pragma: no cover - форма
                return (0, 0)
        with contextlib.ExitStack() as stack:
            report, root = self._report_and_root(stack)
            with _neighbour(_HalfDoor()):
                reach = M.reachable_top(report, root, self.patterns)
        self.assertIsNone(reach["top"])
        self.assertIn("measure", " ".join(reach["unmeasured"]))

    def test_the_neighbours_own_unmeasured_is_carried_not_reinvented(self):
        """Сосед уже назвал СВОЮ причину; своей поверх неё выдумывать нельзя."""
        mine = "ПОСЫЛКА СЛОМАНА: образец сработал на строке БЕЗ ЦИФР"
        with contextlib.ExitStack() as stack:
            report, root = self._report_and_root(stack)
            stub = _Stub({"unclassified": 0, "unmeasured": [mine]},
                         ceiling_pair=(99, 99))
            with _neighbour(stub):
                reach = M.reachable_top(report, root, self.patterns)
        self.assertIsNone(reach["top"],
                          "потолок от прибора со сломанной посылкой печатать "
                          "НЕЛЬЗЯ — это и есть ответ, которого он не дал")
        self.assertIn(mine, reach["unmeasured"])

    def test_a_disagreeing_denominator_is_unmeasured_and_names_both_numbers(self):
        """НЕСУЩИЙ ГЕЙТ: потолок от ЧУЖОГО знаменателя верхом ЭТОЙ вилки не является.

        Сосед ходит по дереву СВОИМ проходом. Совпадение двух проходов есть
        УТВЕРЖДЕНИЕ, а не данность: разойдись они — рядом с этой вилкой был бы
        напечатан потолок, посчитанный от другого населения. Это ровно «два
        объявления одного тождества суть два правила».
        """
        with contextlib.ExitStack() as stack:
            report, root = self._report_and_root(stack)
            mine = report["tally"][M.FORM_NONE]
            stub = _Stub({"unclassified": mine + 7, "unmeasured": []},
                         ceiling_pair=(4, 3))
            with _neighbour(stub):
                reach = M.reachable_top(report, root, self.patterns)
        self.assertIsNone(reach["top"])
        joined = " ".join(reach["unmeasured"])
        self.assertIn(str(mine + 7), joined)
        self.assertIn(str(mine), joined)
        self.assertEqual(reach["unclassified_seen"], mine + 7)

    def test_an_agreeing_denominator_does_not_fire_the_gate(self):
        """ОБРАТНАЯ ПОЛОВИНА: гейт выше РАЗЛИЧАЕТ, а не кричит всегда."""
        with contextlib.ExitStack() as stack:
            report, root = self._report_and_root(stack)
            mine = report["tally"][M.FORM_NONE]
            stub = _Stub({"unclassified": mine, "unmeasured": []},
                         ceiling_pair=(4, mine - 4))
            with _neighbour(stub):
                reach = M.reachable_top(report, root, self.patterns)
        self.assertEqual(reach["unmeasured"], [])
        self.assertIsNotNone(reach["top"])

    def test_the_unmeasured_cause_reaches_the_reader_of_the_report(self):
        with contextlib.ExitStack() as stack:
            report, root = self._report_and_root(stack)
            mine = report["tally"][M.FORM_NONE]
            stub = _Stub({"unclassified": mine + 1, "unmeasured": []},
                         ceiling_pair=(0, 0))
            with _neighbour(stub):
                reach = M.reachable_top(report, root, self.patterns)
            text = M.render(report, None, reach)
        self.assertIn("ДОСТИЖИМЫЙ верх НЕ ИЗМЕРЕН", text)
        self.assertIn("ВИЛКА населения", text,
                      "вилка остаётся ВЕРНЫМ ответом на СВОЙ вопрос и при "
                      "неизмеренной достижимости")


class TheCensusKeepsItsOwnAnswerIntact(unittest.TestCase):
    """Заказ G1335: вилку НЕ ПРАВИТЬ НИ БАЙТОМ, вердикт НЕ МЕНЯТЬ."""

    def test_the_fork_formula_is_not_touched_by_the_wiring(self):
        with _scene(SCENE_PAGES) as root:
            report = M.census(root, list(M.DEFAULT_SURFACE))
            lo, hi = M.fork(report)
            expected_lo = sum(report["tally"].get(n, 0) for n in M.SUBJECT_FORMS)
            self.assertEqual(lo, expected_lo)
            self.assertEqual(hi, expected_lo + report["tally"][M.FORM_NONE],
                             "верх вилки обязан остаться «низ + НЕ РАЗОБРАНО»: "
                             "подмени его достижимым — и вторая мера встала бы "
                             "под ПЕРВЫМ именем (урок ADR-1326)")

    def test_the_fork_ignores_a_reachable_top_carried_in_the_report(self):
        """ЗАПРЕТНАЯ ПРАВКА, у которой СВОЯ сцена.

        `main()` кладёт ответ соседа в тот же отчёт (`report["reachable_top"]`),
        и с этого мига у :func:`fork` появляется физическая возможность читать
        его и отдавать ДОСТИЖИМЫЙ верх под именем верха вилки — то самое «две
        меры под одним именем», которое заказ G1335 запретил прямо. Проба
        `test_the_fork_formula_is_not_touched_by_the_wiring` этого не ловит по
        построению: её отчёт ключа `reachable_top` НЕ НЕСЁТ, и подменённая
        формула молча возвращается к исходной (мутация M17 первого прогона).
        """
        with _scene(SCENE_PAGES) as root:
            report = M.census(root, list(M.DEFAULT_SURFACE))
            expected = M.fork(report)
            report["reachable_top"] = {"top": 1, "reachable": 1,
                                       "unreachable": 0, "unmeasured": []}
            self.assertEqual(M.fork(report), expected,
                             "вилка прочла достижимый верх из отчёта — это и "
                             "есть подмена чужого ответа своим")

    def test_the_verdict_does_not_depend_on_the_ceiling(self):
        with _scene(SCENE_PAGES) as root:
            report = M.census(root, list(M.DEFAULT_SURFACE))
            before = M.verdict(report)
            report["reachable_top"] = {"top": 1, "reachable": 1,
                                       "unreachable": 0, "unmeasured": []}
            self.assertEqual(M.verdict(report), before,
                             "достижимый верх есть ОТДЕЛЬНОЕ наблюдение, как и "
                             "rotation_control: вердикта переписи он не трогает")

    def test_census_itself_does_not_pay_for_the_neighbours_walk(self):
        """Цена платится ОДИН раз, и платит её CLI, а не каждый читатель.

        Зови перепись `reachable_top` внутри `census()` — и каждая чужая проба,
        каждый чужой прибор, ввёзший её дверь, обходил бы дерево ДВАЖДЫ.
        """
        body = _fn(TREE, "census")
        called = {node.func.id for node in ast.walk(body)
                  if isinstance(node, ast.Call)
                  and isinstance(node.func, ast.Name)}
        self.assertNotIn("reachable_top", called)
        self.assertNotIn("ceiling_door", called)


class TheCeilingHasNoSecondImplementationHere(unittest.TestCase):
    """Своей формулы потолка у переписи нет НИ ОДНОЙ — меряется AST."""

    def test_there_is_exactly_one_import_of_the_neighbour_and_it_is_in_the_door(self):
        imports = [node for node in ast.walk(TREE)
                   if isinstance(node, ast.Import)
                   and any(a.name == "unclassified_form_population_census"
                           for a in node.names)]
        self.assertEqual(len(imports), 1,
                         "два ввоза соседа суть две двери, и читатель кода не "
                         "скажет, КОТОРАЯ отвечала")
        door = _fn(TREE, "ceiling_door")
        self.assertIn(imports[0], list(ast.walk(door)),
                      "ввоз соседа обязан жить ВНУТРИ единственной двери")

    def test_the_import_is_lazy_so_the_two_probers_do_not_deadlock(self):
        """Верхнеуровневый ввоз замкнул бы кольцо: сосед ввозит ЭТУ перепись."""
        top_level = [node for node in TREE.body if isinstance(node, ast.Import)]
        names = {a.name for node in top_level for a in node.names}
        self.assertNotIn("unclassified_form_population_census", names)
        neighbour_src = io.open(_NEIGHBOUR_SRC, encoding="utf-8").read()
        self.assertIn("import heading_form_census", neighbour_src,
                      "предпосылка кольца ИЗМЕРЕНА, а не предположена: сосед "
                      "действительно ввозит эту перепись")

    def test_the_reachable_number_comes_from_the_neighbours_own_door(self):
        door = _fn(TREE, "reachable_top")
        attrs = {node.func.attr for node in ast.walk(door)
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)}
        self.assertIn("ceiling", attrs, "потолок обязан приходить зовом "
                                        "`mod.ceiling`, а не считаться здесь")
        self.assertIn("measure", attrs)

    def test_the_wiring_declares_no_bearing_kinds_of_its_own(self):
        """Скопированные роды носителя — вторая мера под одним именем."""
        door_src = ast.get_source_segment(SRC_TEXT, _fn(TREE, "reachable_top"))
        for borrowed in ("no_numeral", "numeral_unnamed", "candidate",
                        "NUMERAL", "CANDIDATE_SHAPES"):
            self.assertNotIn(borrowed, door_src,
                             f"{borrowed!r} есть словарь СОСЕДА — копия здесь "
                             f"разошлась бы с ним молча")

    def test_the_door_resolves_to_the_file_next_door_not_to_a_copy(self):
        """Тождество реализации — ФАЙЛ, а не объект.

        ⚠️ `is` здесь неприменим ПО ПОСТРОЕНИЮ: батарея ввозит соседа своим
        `spec`, и два независимых ввоза ОДНОГО файла дают РАЗНЫЕ объекты (урок
        ADR-1239). Поэтому сверяется путь, а «второй копии нет» — отдельной
        пробой по AST выше.
        """
        mod, why = M.ceiling_door()
        self.assertIsNone(why, why)
        self.assertEqual(os.path.realpath(mod.__file__),
                         os.path.realpath(_NEIGHBOUR_SRC))


class ThereIsNoLeverBackIntoTheDefect(unittest.TestCase):
    """Флага «не спрашивать потолок» нет намеренно."""

    def test_the_cli_has_no_switch_that_hides_the_reachable_top(self):
        main = _fn(TREE, "main")
        declared = set()
        for node in ast.walk(main):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "add_argument"):
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        declared.add(arg.value)
        for forbidden in ("--no-ceiling", "--ceiling", "--skip-ceiling",
                          "--no-reachable"):
            self.assertNotIn(forbidden, declared,
                             "рычаг, гасящий второе число, есть дверь обратно "
                             "в закрываемый дефект: отсутствие соседа и так "
                             "даёт третий исход")

    def test_main_asks_the_ceiling_unconditionally(self):
        main = _fn(TREE, "main")
        calls = [node for node in ast.walk(main)
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name)
                 and node.func.id == "reachable_top"]
        self.assertEqual(len(calls), 1)
        for node in ast.walk(main):
            if isinstance(node, ast.If) and calls[0] in list(ast.walk(node)):
                self.fail("зов потолка спрятан под условием — читатель вилки "
                          "снова может его не увидеть")


class ThePreconditionProbeItselfAsksStrictly(unittest.TestCase):
    """Сторож сторожа: ослабь предпосылку — и все сцены станут бессодержательны.

    Мутация M23 первого прогона меняла в пробе предпосылки `assertGreater` на
    `assertGreaterEqual`, то есть обезоруживала её. Убить такую мутацию пробой,
    которую она же обезоруживает, НЕЛЬЗЯ ПО ПОСТРОЕНИЮ — нужен вопрос СО
    СТОРОНЫ, и он задаётся AST, а не чтением глазами.
    """

    def test_the_scene_precondition_uses_strict_comparisons(self):
        probe = _fn(TREE_TESTS, "test_the_scene_really_produces_unclassified_headings")
        used = {node.func.attr for node in ast.walk(probe)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)}
        self.assertIn("assertGreater", used)
        self.assertNotIn("assertGreaterEqual", used,
                         "«≥ 0» верно всегда: предпосылка, спрошенная нестрого, "
                         "зеленит любую сцену, включая пустую")


if __name__ == "__main__":
    unittest.main()
