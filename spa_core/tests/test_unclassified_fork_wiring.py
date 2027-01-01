#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея ОБРАТНОЙ половины проводки «потолок ↔ вилка» (заказ G1336 п. 1 (1)).

ПРЕДМЕТ. ADR-1383 провёл проводку В ОДНУ СТОРОНУ: читатель ВИЛКИ переписи форм
(`heading_form_census`, ADR-1377) получил дверь к ДОСТИЖИМОМУ верху соседа
(`unclassified_form_population_census`, ADR-1382). Читатель ЭТОГО соседа остался
без обратной двери: он читал «достижимо ≤ 2 597 из 11 670 неразобранных» и НЕ
УЗНАВАЛ НИ ОДНИМ способом, из какой рамки это верх и какое число её низом.
Дефект ЗЕРКАЛЕН закрытому, и закрыт ТЕМ ЖЕ порядком — ЕДИНСТВЕННОЙ дверью,
ленивым ввозом, со СВЕРКОЙ ЗНАМЕНАТЕЛЯ и без рычага.

ЧЕГО БАТАРЕЯ НЕ УТВЕРЖДАЕТ. Что потолок неверен: для ЕГО вопроса он верен, и
`test_the_ceiling_formula_is_not_touched_by_the_wiring` стережёт это с той же
силой, с какой остальные стерегут появление второго числа. И что ЦЕНА проводки
нулевая: она измерена (ADR-1384) и не нулевая — проба
`test_measure_does_not_ask_for_the_fork` стережёт РОВНО то, чтобы её платил
ТОЛЬКО CLI, а не каждый чужой читатель замера.

Положительные контроли идут В ОБЕ СТОРОНЫ у каждой несущей двери: строка о
вилке ЕСТЬ при пройденной проводке И ОТСУТСТВУЕТ без неё; сверка знаменателя
МОЛЧИТ на совпавшем населении И КРИЧИТ на разошедшемся; вердикт прибора НЕ
меняется ни в одном исходе.

# FROZEN-DATE-OK: дата ЕСТЬ предмет — приём №3 правила
`.claude/rules/deployment.md`. Литеральные даты ниже суть ВХОД сцены: строка
заголовка, у которой перепись обязана назвать род `date`, то есть НЕ дойти до
`unclassified` и попасть в НИЗ вилки. Часов НИ ОДНА дверь проводки не
спрашивает — предмет её есть ДОСЯГАЕМОСТЬ формы, а не свежесть чего-либо,
поэтому претензия `injected-clock` здесь была бы ЛОЖНОЙ: инъектировать нечего.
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
_SRC = os.path.join(_SCRIPTS, "unclassified_form_population_census.py")
_NEIGHBOUR_SRC = os.path.join(_SCRIPTS, "heading_form_census.py")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load("unclassified_form_population_census", _SRC)
SRC_TEXT = io.open(_SRC, encoding="utf-8").read()
TREE = ast.parse(SRC_TEXT)


def _fn(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"в модуле нет функции {name!r}")


#: Сцена подобрана так, чтобы НИ ОДНА пара её чисел не совпадала: низ вилки 4,
#: достижимо 3, недостижимо 2, верх вилки 9, достижимый верх 7. ⚠️ ЭТО НЕ
#: УКРАШЕНИЕ, А УРОК #1572: при НУЛЕВОМ низе выражение `низ + достижимо`
#: ТОЖДЕСТВЕННО равно `достижимо`, и мутация, убравшая слагаемое, выживает;
#: при низе, РАВНОМ достижимому, выживает `2 * достижимо`.
SCENE = {
    "a.md": """\
        # 2026-08-04
        ## 2026-08-05
        ## docs/STATE.md
        ## census_fork()
        ## Просто заголовок без цифры
        ## Ещё один без цифры
        ## инв. #17 про представление
        ## шаг 7 цикла
        ## Вариант 3 владельца
        """,
}
SCENE_LO, SCENE_HI = 4, 9
SCENE_REACH, SCENE_BLIND = 3, 2
SCENE_TOP = SCENE_LO + SCENE_REACH          # 7
SCENE_UNCLASSIFIED = SCENE_REACH + SCENE_BLIND   # 5


@contextlib.contextmanager
def _scene(pages=None):
    """Одноразовое дерево охвата; чистится всегда, в т. ч. на исключении."""
    root = tempfile.mkdtemp(prefix="c1573scene_")
    try:
        for rel, text in (pages or SCENE).items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path) or root, exist_ok=True)
            with io.open(path, "w", encoding="utf-8") as fh:
                fh.write(textwrap.dedent(text))
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


@contextlib.contextmanager
def _census(stub):
    """Подмена ПЕРЕПИСИ в `sys.modules`, возвращаемая ВСЕГДА.

    ⚠️ Прямое присваивание без возврата здесь запрещено правилом
    `.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ» (ADR-1075): подмена,
    пережившая сцену, глушит чужой положительный контроль, и вредит она НЕ
    автору. `stub is None` означает «ввоз обязан УПАСТЬ».
    """
    name = "heading_form_census"
    had = name in sys.modules
    before = sys.modules.get(name)
    if stub is None:
        sys.modules[name] = None        # ввоз поднимет ImportError
    else:
        sys.modules[name] = stub
    try:
        yield
    finally:
        if had:
            sys.modules[name] = before
        else:
            sys.modules.pop(name, None)


class _Stub:
    """Перепись с объявленными дверями и НАЗНАЧЕННЫМ ответом.

    ⚠️ ВСЕ ЧЕТЫРНАДЦАТЬ дверей `census_door()` берутся у НАСТОЯЩЕЙ переписи, и
    это НАХОДКА ПЕРВОГО ПРОГОНА, а не предосторожность: заглушка без них
    обрывала зов на чужой предпосылке («нет двери `axis_door`»), и ПЯТЬ проб
    зеленели бы или краснели НЕ НА СВОЁМ предмете. Ронять чужую предпосылку
    сценой, чей предмет — ВИЛКА, нельзя.

    `drop` роняет РОВНО одну названную дверь — так спрашивается поимённость.
    Двери подменяются ЭКЗЕМПЛЯРНЫМИ атрибутами, а не методами класса: иначе
    `delattr` на них невозможен по построению.
    """

    def __init__(self, report, fork_pair=(0, 0), drop=()):
        real = _real_census()
        for name in dir(real):
            if not name.startswith("__"):
                setattr(self, name, getattr(real, name))
        self.census_calls = []

        def _census(root, patterns, **kw):
            self.census_calls.append((root, tuple(patterns), kw))
            return report

        self.census = _census
        self.fork = lambda _report: fork_pair
        for name in drop:
            delattr(self, name)


def _real_census():
    import heading_form_census as real
    return real


def _report_of(root):
    return M.measure(root, ("**/*.md",))


class ForkIsNamedToTheCeilingsReader(unittest.TestCase):
    """НЕСУЩЕЕ: у читателя потолка появилась дверь к вилке."""

    def test_the_fork_numbers_match_the_neighbours_own_answer(self):
        """Проводка отдаёт РОВНО то, что сосед отвечает сам.

        Положительный контроль ПРОВОДКИ, а не формулы: числа сверяются с тем,
        что настоящая перепись печатает своей дверью на том же дереве.
        """
        with _scene() as root:
            report = _report_of(root)
            cf = M.census_fork(report)
            self.assertEqual(cf["unmeasured"], [])
            real = _real_census()
            own = real.fork(real.census(root, ("**/*.md",)))
            self.assertEqual((cf["fork_lo"], cf["fork_hi"]), own)
            self.assertEqual((cf["fork_lo"], cf["fork_hi"]),
                             (SCENE_LO, SCENE_HI))

    def test_the_narrowed_top_is_lo_plus_reachable(self):
        """Достижимый верх = НИЗ вилки + достижимое, и ни одна пара не равна.

        Предпосылка сцены проверяется ЗДЕСЬ же: совпади любые два числа — проба
        перестала бы различать мутации, и молчать об этом нельзя.
        """
        with _scene() as root:
            report = _report_of(root)
            reach, blind = M.ceiling(report)
            self.assertEqual((reach, blind), (SCENE_REACH, SCENE_BLIND))
            cf = M.census_fork(report)
            self.assertEqual(cf["top"], cf["fork_lo"] + reach)
            self.assertEqual(cf["top"], SCENE_TOP)
            # предпосылка различимости — НАЗВАНА, а не подразумевается
            self.assertNotEqual(cf["fork_lo"], 0)
            self.assertNotEqual(cf["fork_lo"], reach)
            self.assertNotEqual(cf["top"], cf["fork_hi"])
            self.assertNotEqual(cf["top"], reach)
            self.assertNotEqual(cf["fork_lo"] + blind, cf["top"])

    def test_the_report_prints_the_fork_and_says_the_questions_differ(self):
        """Строка о вилке ЕСТЬ, и рядом сказано, что вопросы РАЗНЫЕ."""
        with _scene() as root:
            report = _report_of(root)
            report["census_fork"] = M.census_fork(report)
            text = M.render(report)
            self.assertIn("ВИЛКА ПЕРЕПИСИ", text)
            self.assertIn(str(SCENE_HI), text)
            self.assertIn(str(SCENE_TOP), text)
            self.assertIn("ДОСЯГАЕМОСТЬ", text)
            self.assertIn("подменять друг друга", text)

    def test_the_report_is_silent_about_the_fork_without_the_wiring(self):
        """ОБРАТНАЯ ПОЛОВИНА: без проводки строки о вилке НЕТ ВОВСЕ.

        Без неё проба выше зеленела бы на тексте, который печатался всегда, —
        то есть утверждала бы о проводке, ничего о ней не измерив.
        """
        with _scene() as root:
            report = _report_of(root)
            self.assertNotIn("census_fork", report)
            text = M.render(report)
            self.assertNotIn("ВИЛКА ПЕРЕПИСИ", text)
            self.assertIn("ПОТОЛОК:", text)      # сам потолок на месте

    def test_the_cli_prints_the_fork_on_a_real_tree(self):
        """Сквозная: CLI на настоящем дереве печатает ОБА верха."""
        with _scene() as root:
            buf = io.StringIO()
            keep = sys.stdout
            sys.stdout = buf
            try:
                code = M.main(["--repo-root", root])
            finally:
                sys.stdout = keep
            out = buf.getvalue()
            self.assertEqual(code, M.EXIT_CEILING_NAMED)
            self.assertIn("ВИЛКА ПЕРЕПИСИ", out)
            self.assertIn(f"{SCENE_LO} … {SCENE_HI}", out)
            self.assertIn(f"{SCENE_LO} … {SCENE_TOP}", out)


class TheDenominatorIsCrossChecked(unittest.TestCase):
    """НЕСУЩИЙ ГЕЙТ: два прохода по дереву обязаны сойтись."""

    def test_agreement_is_silent(self):
        """Положительный контроль СО СТОРОНЫ СОГЛАСИЯ: совпало ⇒ числа есть."""
        with _scene() as root:
            report = _report_of(root)
            cf = M.census_fork(report)
            self.assertEqual(cf["census_unclassified"], report["unclassified"])
            self.assertEqual(cf["census_unclassified"], SCENE_UNCLASSIFIED)
            self.assertEqual(cf["unmeasured"], [])
            self.assertIsNotNone(cf["fork_lo"])

    def test_a_diverged_denominator_refuses_with_both_numbers(self):
        """Разошлось ⇒ НЕ ИЗМЕРЕНО, и В ПРИЧИНЕ ОБЕ стороны.

        Без обеих сторон читатель узнал бы, что мера отказала, и не узнал бы,
        НАСКОЛЬКО и в какую сторону разошлись проходы.
        """
        with _scene() as root:
            other = _report_of(root)
            stub = _Stub({"tally": {"unclassified": SCENE_UNCLASSIFIED + 11},
                          "headings": 999, "unmeasured": []},
                         fork_pair=(SCENE_LO, SCENE_HI))
            with _census(stub):
                cf = M.census_fork(other)
            self.assertIsNone(cf["fork_lo"])
            self.assertIsNone(cf["top"])
            self.assertEqual(len(cf["unmeasured"]), 1)
            why = cf["unmeasured"][0]
            self.assertIn(str(SCENE_UNCLASSIFIED + 11), why)
            self.assertIn(str(SCENE_UNCLASSIFIED), why)

    def test_a_diverged_denominator_is_printed_as_unmeasured(self):
        """Отказ ДОХОДИТ ДО ЧИТАТЕЛЯ, а не остаётся в словаре."""
        with _scene() as root:
            report = _report_of(root)
            stub = _Stub({"tally": {"unclassified": 77}, "headings": 1,
                          "unmeasured": []}, fork_pair=(1, 2))
            with _census(stub):
                report["census_fork"] = M.census_fork(report)
            text = M.render(report)
            self.assertIn("ВИЛКА ПЕРЕПИСИ НЕ ИЗМЕРЕНА", text)
            self.assertIn("про вилку, а не про потолок", text)
            self.assertNotIn("ДОСЯГАЕМОСТЬ", text)


class TheThirdOutcomeIsNamed(unittest.TestCase):
    """Исходы различимы, и причина НЕ ВЫДУМЫВАЕТСЯ (инв. #17)."""

    def test_an_unimportable_census_is_unmeasured_not_zero(self):
        with _scene() as root:
            report = _report_of(root)
            with _census(None):
                cf = M.census_fork(report)
            self.assertIsNone(cf["fork_lo"])
            self.assertTrue(cf["unmeasured"])
            self.assertIn("перепись форм не ввезена", cf["unmeasured"][0])

    def test_a_census_without_the_fork_door_is_unmeasured(self):
        """Дверь спрашивается ПОИМЁННО: нет `fork` ⇒ НЕ ИЗМЕРЕНО."""
        with _scene() as root:
            report = _report_of(root)
            stub = _Stub({}, drop=("fork",))
            with _census(stub):
                cf = M.census_fork(report)
            self.assertIsNone(cf["fork_lo"])
            self.assertIn("'fork'", cf["unmeasured"][0])

    def test_a_census_without_the_census_door_is_unmeasured(self):
        with _scene() as root:
            report = _report_of(root)
            stub = _Stub({}, drop=("census",))
            with _census(stub):
                cf = M.census_fork(report)
            self.assertIsNone(cf["fork_lo"])
            self.assertIn("'census'", cf["unmeasured"][0])

    def test_the_neighbours_own_cause_is_carried_not_invented(self):
        """Сосед сам сказал НЕ ИЗМЕРЕНО ⇒ его причина ПЕРЕНОСИТСЯ дословно."""
        mark = "ось не ответила: дверь axis_door молчит"
        with _scene() as root:
            report = _report_of(root)
            stub = _Stub({"tally": {}, "headings": 0, "unmeasured": [mark]},
                         fork_pair=(5, 5))
            with _census(stub):
                cf = M.census_fork(report)
            self.assertIsNone(cf["fork_lo"])
            self.assertIn(mark, cf["unmeasured"])

    def test_an_unfinished_ceiling_refuses_without_walking_the_tree(self):
        """Предпосылка ПЕРВЫМ ДЕЛОМ — и дерево при ней НЕ ОБХОДИТСЯ.

        Две половины одного утверждения, и вторая есть ЦЕНА: сверять
        знаменатель против несчитанного населения бессмысленно, а обход за
        бессмысленный ответ всё равно был бы оплачен.
        """
        with _scene() as root:
            report = _report_of(root)
            report["canary"] = None
            stub = _Stub({"tally": {"unclassified": report["unclassified"]},
                          "headings": 1, "unmeasured": []},
                         fork_pair=(SCENE_LO, SCENE_HI))
            with _census(stub):
                cf = M.census_fork(report)
            self.assertIsNone(cf["fork_lo"])
            self.assertIn("НЕ СОСТОЯЛСЯ", cf["unmeasured"][0])
            self.assertEqual(stub.census_calls, [],
                             "дерево обойдено ради ответа, который не выдаётся")

    def test_an_unfinished_nonnumeric_measure_also_refuses(self):
        """Вторая половина предпосылки — своя, во второй не схлопывается."""
        with _scene() as root:
            report = _report_of(root)
            report["nonnumeric"] = None
            stub = _Stub({"tally": {"unclassified": report["unclassified"]},
                          "headings": 1, "unmeasured": []},
                         fork_pair=(SCENE_LO, SCENE_HI))
            with _census(stub):
                cf = M.census_fork(report)
            self.assertIsNone(cf["fork_lo"])
            self.assertEqual(stub.census_calls, [])


class TheWiringDoesNotTouchWhatItQuotes(unittest.TestCase):
    """Проводка ДОБАВЛЯЕТ число, а не правит чужое и не правит своё."""

    def test_the_ceiling_formula_is_not_touched_by_the_wiring(self):
        """`ceiling()` отвечает РОВНО как прежде — и вилку в отчёте ИГНОРИРУЕТ.

        Зеркало урока M17 цикла #1572: `main()` кладёт ответ соседа в ТОТ ЖЕ
        отчёт, то есть физическая возможность подмены появляется РОВНО с
        проводкой. Сцена поэтому подаёт `ceiling()` отчёт, НЕСУЩИЙ `census_fork`
        с ЧУЖИМИ числами.
        """
        with _scene() as root:
            report = _report_of(root)
            clean = M.ceiling(report)
            report["census_fork"] = {"fork_lo": 10 ** 6, "fork_hi": 10 ** 6,
                                     "top": 10 ** 6, "unmeasured": []}
            self.assertEqual(M.ceiling(report), clean)
            self.assertEqual(clean, (SCENE_REACH, SCENE_BLIND))

    def test_the_verdict_is_not_changed_by_the_axis(self):
        """Вердикт прибора НЕ меняется ни в одном исходе оси."""
        with _scene() as root:
            report = _report_of(root)
            base = M.verdict(report)
            for payload in ({"fork_lo": 1, "fork_hi": 2, "top": 2,
                             "unmeasured": []},
                            {"fork_lo": None, "fork_hi": None, "top": None,
                             "unmeasured": ["перепись не ввезена"]}):
                report["census_fork"] = payload
                self.assertEqual(M.verdict(report), base)

    def test_the_wiring_has_no_copy_of_the_fork_formula(self):
        """СВОЕЙ формулы вилки у прибора нет: он ЗОВЁТ чужую дверь (AST).

        Мерка по AST, а не подстрокой: слово `fork` встречается в этом модуле и
        в прозе, и в именах ключей, а вопрос «зовёт ли он чужую дверь» разрешим
        только по дереву разбора.
        """
        node = _fn(TREE, "census_fork")
        calls = [c for c in ast.walk(node) if isinstance(c, ast.Call)]
        attrs = {c.func.attr for c in calls
                 if isinstance(c.func, ast.Attribute)}
        self.assertIn("fork", attrs, "вилка посчитана СВОЕЙ формулой")
        self.assertIn("census", attrs)
        # ни одного собственного прохода по дереву и ни одной своей суммы
        names = {c.func.id for c in calls if isinstance(c.func, ast.Name)}
        self.assertNotIn("sum", names, "сумма по формам набрана СВОЮ — это "
                                       "вторая копия формулы вилки")
        self.assertNotIn("_walk", names)
        self.assertNotIn("headings_of", names)


class TheCostIsPaidByTheCliOnly(unittest.TestCase):
    """ЦЕНА: лишний обход дерева платит CLI, а не каждый читатель замера."""

    def test_measure_does_not_ask_for_the_fork(self):
        """`measure()` вилку НЕ ЗОВЁТ (AST) — иначе пара обходила бы дерево
        ЧЕТЫРЕЖДЫ за два зова.

        Та перепись зовёт ЭТОТ замер из своего `reachable_top`; позови замер
        вилку в ответ — и каждый её прогон стоил бы двух лишних обходов, а
        рекурсия «замер → перепись → замер» стала бы возможной по построению.
        """
        node = _fn(TREE, "measure")
        names = {c.func.id for c in ast.walk(node)
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        self.assertNotIn("census_fork", names)
        self.assertNotIn("fork_door", names)
        for helper in ("ceiling", "verdict", "render"):
            inner = {c.func.id for c in ast.walk(_fn(TREE, helper))
                     if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
            self.assertNotIn("census_fork", inner,
                             f"{helper}() зовёт вилку — лишний обход дерева")

    def test_the_fork_is_asked_from_main(self):
        """…и ЗОВЁТСЯ она ровно из `main()` — иначе не звалась бы нигде."""
        names = {c.func.id for c in ast.walk(_fn(TREE, "main"))
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        self.assertIn("census_fork", names)

    def test_the_import_is_lazy(self):
        """Ввоз ЛЕНИВЫЙ: кольцо «перепись ↔ прибор» не замыкается на импорте."""
        top = {a.name for n in TREE.body if isinstance(n, ast.Import)
               for a in n.names}
        self.assertNotIn("heading_form_census", top)
        # и дверь не заводит ВТОРОГО ввоза — она зовёт уже существующую
        node = _fn(TREE, "fork_door")
        self.assertEqual([n for n in ast.walk(node)
                          if isinstance(n, (ast.Import, ast.ImportFrom))], [],
                         "у двери вилки СВОЙ ввоз переписи — это вторая "
                         "личность, читающая тот же модуль")
        names = {c.func.id for c in ast.walk(node)
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        self.assertIn("census_door", names)

    def test_the_threshold_comes_from_the_report_not_a_second_parameter(self):
        """Порог рубрики — ОДНО объявление: читается из своего же отчёта.

        Второй параметр был бы ВТОРЫМ ПРАВИЛОМ: разойдись он с порогом замера —
        перепись классифицировала бы то же дерево иначе, и рядом с этим
        потолком встала бы вилка от ДРУГОГО населения.
        """
        node = _fn(TREE, "census_fork")
        args = node.args
        got = [a.arg for a in args.args + args.kwonlyargs]
        self.assertEqual(got, ["report"])
        with _scene() as root:
            report = _report_of(root)
            report["rubric_pages"] = 4242
            stub = _Stub({"tally": {"unclassified": report["unclassified"]},
                          "headings": 9, "unmeasured": []},
                         fork_pair=(SCENE_LO, SCENE_HI))
            with _census(stub):
                M.census_fork(report)
            self.assertEqual(stub.census_calls[0][2], {"rubric_pages": 4242})


class ThereIsNoLever(unittest.TestCase):
    """Рычага «не спрашивать вилку» нет — он был бы дверью обратно в дефект."""

    def test_the_cli_has_no_switch_that_hides_the_fork(self):
        src = ast.get_source_segment(SRC_TEXT, _fn(TREE, "main")) or ""
        for banned in ("--no-fork", "--skip-fork", "--without-fork",
                       "--no-census-fork", "--fork"):
            self.assertNotIn(banned, src,
                             f"у CLI есть рычаг {banned} — дефект, ради "
                             f"которого заведена проводка, снова достижим")

    def test_the_fork_is_asked_unconditionally(self):
        """Зов не спрятан под условием: он стои́т в теле `main()` прямо."""
        node = _fn(TREE, "main")
        direct = [s for s in node.body
                  if isinstance(s, ast.Assign)
                  and isinstance(s.value, ast.Call)
                  and isinstance(s.value.func, ast.Name)
                  and s.value.func.id == "census_fork"]
        self.assertEqual(len(direct), 1,
                         "зов вилки не стои́т в теле main() безусловно")


if __name__ == "__main__":
    unittest.main()
