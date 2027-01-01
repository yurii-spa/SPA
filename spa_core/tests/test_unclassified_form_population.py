#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея ПОТОЛКА ДОСТИЖИМОСТИ формы в «НЕ РАЗОБРАНО» (ADR-1382).

Каждая проба — утверждение О ПРЕДМЕТЕ, а не о форме кода. Предмет прибора:
верх вилки `heading_form_census` (ADR-1377) держался на ДОПУЩЕНИИ «за любым
неразобранным заголовком форма стоять МОЖЕТ», и допущение ИЗМЕРЕНО ложным для
77,8 % населения.

Положительные контроли идут В ОБЕ СТОРОНЫ у каждой несущей двери: канарейка
посылки молчит на настоящей переписи И кричит на подменённой; утечка
нечисловой формы даёт код 2 И её отсутствие даёт потолок; третий исход
`numeral_unnamed` СЧИТАЕТСЯ ОТДЕЛЬНО И не схлопывается в недостижимое.

# FROZEN-DATE-OK: дата ЕСТЬ предмет — приём №3 правила
`.claude/rules/deployment.md`. Литеральные даты ниже суть ВХОД сцены: строка
заголовка, у которой перепись обязана назвать род `date`, то есть НЕ дойти до
`unclassified`. Часов прибор не спрашивает НИ ОДНОЙ дверью — предмет его есть
ДОСТИЖИМОСТЬ формы, а не свежесть чего-либо, поэтому претензия
`injected-clock` здесь была бы ЛОЖНОЙ: инъектировать нечего.
"""

from __future__ import annotations

import ast
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
import contextlib

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SCRIPTS = os.path.join(_ROOT, "scripts")
_SRC = os.path.join(_SCRIPTS, "unclassified_form_population_census.py")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)


def _load():
    spec = importlib.util.spec_from_file_location(
        "unclassified_form_population_census", _SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()


def _tree(pages):
    """Одноразовое дерево охвата. Возвращает каталог; чистит вызывающий."""
    root = tempfile.mkdtemp(prefix="c1571scene_")
    for rel, text in pages.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(textwrap.dedent(text))
    return root


def _census_shim(**overrides):
    """Подмена ПЕРЕПИСИ, проксирующая настоящую, с названными отличиями.

    Нужна затем, что несущие проверки прибора стерегут состояния, которых у
    НАСТОЯЩЕЙ переписи быть не может: сломанную посылку и перестановку
    `classify`. Сцена обязана такое состояние ВОСПРОИЗВЕСТИ, а не ждать его в
    жизни — мутации M1/M4/M7/M9 цикла #1571 ВЫЖИЛИ ровно потому, что ни одна
    сцена туда не вела (дыра СЦЕН, а не дефект кода).
    """
    real, why = M.census_door()
    assert real is not None, why

    class Shim:
        pass
    shim = Shim()
    for name in dir(real):
        if not name.startswith("__"):
            setattr(shim, name, getattr(real, name))
    for name, value in overrides.items():
        setattr(shim, name, value)
    return shim


@contextlib.contextmanager
def _census_is(shim):
    """Прибор берёт перепись из `sys.modules` — подмена действует на measure()."""
    saved = sys.modules.get("heading_form_census")
    sys.modules["heading_form_census"] = shim
    try:
        yield
    finally:
        if saved is not None:
            sys.modules["heading_form_census"] = saved
        else:
            sys.modules.pop("heading_form_census", None)


class TheDoorsAreBorrowedNotCopied(unittest.TestCase):
    """Род, заголовки, охват и ось спрашиваются У ПЕРЕПИСИ, а не копируются.

    Разойдись копия с переписью — прибор мерил бы население СВОЕГО
    `unclassified`, а не того, чью вилку он сужает, и оба ответа выглядели бы
    одинаково правдоподобно.
    """

    def test_the_census_is_imported_and_is_the_same_object(self):
        census, why = M.census_door()
        self.assertIsNone(why, why)
        import heading_form_census
        self.assertIs(census, heading_form_census,
                      "«та же ли дверь» отвечает ТОЛЬКО `is`: сверка имён "
                      "(__name__/__qualname__) пережила бы свою копию рядом")

    def test_the_prober_defines_no_heading_grammar_of_its_own(self):
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        mine = {n.name for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef)}
        for stolen in ("headings_of", "classify", "_walk", "tree_heads",
                       "axis_door", "_is_path", "_is_code_name",
                       "_registry_names"):
            self.assertNotIn(stolen, mine,
                             f"{stolen} определён СВОЙ — это вторая грамматика")

    def test_the_only_pattern_the_prober_owns_is_the_numeral(self):
        """Собственный образец ровно ОДИН, и он про БАЙТЫ, а не про форму.

        «Цифра» от чужой грамматики не зависит; любой ВТОРОЙ свой образец
        заголовка означал бы, что прибор судит не тот `unclassified`.
        """
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        owned = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            for t in node.targets:
                if (isinstance(t, ast.Name) and t.id.isupper()
                        and isinstance(node.value, ast.Constant)
                        and isinstance(node.value.value, str)
                        and re.search(r"\\[dwsb]|\[0-9\]", node.value.value)):
                    owned.append(t.id)
        self.assertEqual(owned, ["NUMERAL"],
                         f"свои образцы кроме NUMERAL: {owned}")

    def test_every_named_door_is_asked_by_name(self):
        """Пропажа любой двери переписи есть НЕ ИЗМЕРЕНО, а не тихий ответ."""
        import heading_form_census as real

        class Lame:
            pass
        lame = Lame()
        for name in ("axis_door", "tree_heads", "_walk", "headings_of",
                     "classify", "FORM_NONE", "MOMENT_PATTERN"):
            setattr(lame, name, getattr(real, name))
        delattr(lame, "classify")
        saved = sys.modules.get("heading_form_census")
        sys.modules["heading_form_census"] = lame
        try:
            census, why = M.census_door()
        finally:
            if saved is not None:
                sys.modules["heading_form_census"] = saved
        self.assertIsNone(census)
        self.assertIn("classify", why)


class ThePremiseIsRemeasuredNotTrusted(unittest.TestCase):
    """Канарейка посылки: числовая форма ТРЕБУЕТ цифру — каждый прогон."""

    def test_the_canary_is_silent_on_the_real_census(self):
        census, why = M.census_door()
        self.assertIsNone(why, why)
        axis, awhy = census.axis_door()
        self.assertIsNone(awhy, awhy)
        canary, cwhy = M.numeral_is_required(census, axis)
        self.assertIsNone(cwhy, cwhy)
        self.assertEqual(canary["fired"], [],
                         "на настоящей переписи посылка ЦЕЛА")
        self.assertGreater(canary["shapes_probed"], 1,
                           "опросить НОЛЬ образцов и промолчать — вакуум")

    def test_a_numeric_shape_that_needs_no_numeral_breaks_the_premise(self):
        """ОБРАТНАЯ ПОЛОВИНА: образец без цифры ⇒ потолка НЕ СУЩЕСТВУЕТ.

        Это несущая проба батареи: без неё канарейка зеленела бы всегда и
        мерой не была бы.
        """
        census, _ = M.census_door()
        axis, _ = census.axis_door()

        class Shim:
            pass
        shim = Shim()
        for name in dir(census):
            if not name.startswith("__"):
                setattr(shim, name, getattr(census, name))
        shim.DATE_PATTERNS = tuple(census.DATE_PATTERNS) + (r"Рубрика",)
        canary, why = M.numeral_is_required(shim, axis)
        self.assertIsNone(why, why)
        self.assertTrue(canary["fired"], "подменённый образец обязан КРИЧАТЬ")
        self.assertIn("Рубрика", str(canary["fired"]))

    def test_a_broken_premise_refuses_to_answer_about_the_ceiling(self):
        """При сломанной посылке ответ НЕ ВЫДАЁТСЯ вовсе (урок ADR-898)."""
        report = {"canary": {"shapes_probed": 3,
                             "fired": [("DATE_PATTERNS[9]", "Рубрика")]},
                  "nonnumeric": None, "unclassified": 7,
                  "tally": dict.fromkeys(M.BEARING_ORDER, 0),
                  "by_shape": {}, "unmeasured": ["ПОСЫЛКА СЛОМАНА: …"]}
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("НЕ ИЗМЕРЕНО", line)

    def test_an_unparsable_shape_is_unmeasured_not_a_clean_canary(self):
        census, _ = M.census_door()
        axis, _ = census.axis_door()

        class Shim:
            pass
        shim = Shim()
        for name in dir(census):
            if not name.startswith("__"):
                setattr(shim, name, getattr(census, name))
        shim.DATE_PATTERNS = (r"([unbalanced",)
        canary, why = M.numeral_is_required(shim, axis)
        self.assertIsNone(canary)
        self.assertIn("НЕ ИЗМЕРЕНО", why)

    def test_a_broken_premise_stops_the_measurement_before_the_walk(self):
        """РАЗЛИЧАЮЩАЯ СЦЕНА (мутация M1 #1571 ВЫЖИЛА без неё).

        Проба выше щупала `verdict()` РУЧНЫМ отчётом, поэтому путь «канарейка
        закричала внутри `measure()`» не проходила НИ ОДНА сцена: сними
        проверку — и прибор спокойно пошёл бы считать потолок, которого нет.
        Здесь посылка ломается У НАСТОЯЩЕГО `measure()`, и обе половины
        утверждения меряются: причина НАЗВАНА И обход НЕ НАЧАТ.
        """
        root = _tree({"docs/a.md": "## Три правила\n\n## Инв. #16 — про это\n"})
        try:
            shim = _census_shim(
                DATE_PATTERNS=tuple(M.census_door()[0].DATE_PATTERNS)
                + (r"Рубрика",))
            with _census_is(shim):
                report = M.measure(root, ("**/*.md",))
            self.assertTrue(any("ПОСЫЛКА СЛОМАНА" in w
                                for w in report["unmeasured"]),
                            report["unmeasured"])
            self.assertEqual(report["pages"], 0,
                             "обход НЕ НАЧАТ: ответ о потолке не выдаётся, а "
                             "не выдаётся он ДО сцен (урок ADR-898)")
            self.assertEqual(report["unclassified"], 0)
            code, line = M.verdict(report)
            self.assertEqual(code, M.EXIT_UNMEASURED)
            self.assertIn("НЕ ИЗМЕРЕНО", line)
        finally:
            subprocess.run(["rm", "-rf", root], check=False)

    def test_the_same_scene_without_the_broken_premise_does_measure(self):
        """ОБРАТНАЯ ПОЛОВИНА той же сцены: посылка цела ⇒ замер ИДЁТ.

        Без неё проба выше зеленела бы и на приборе, который не мерит НИКОГДА.
        """
        root = _tree({"docs/a.md": "## Три правила\n\n## Инв. #16 — про это\n"})
        try:
            report = M.measure(root, ("**/*.md",))
            self.assertEqual(report["pages"], 1)
            self.assertEqual(report["unclassified"], 2)
            self.assertFalse([w for w in report["unmeasured"]
                              if "ПОСЫЛКА СЛОМАНА" in w])
        finally:
            subprocess.run(["rm", "-rf", root], check=False)

    def test_an_axis_that_fires_without_a_numeral_breaks_the_premise_too(self):
        """РАЗЛИЧАЮЩАЯ СЦЕНА (мутация M4 #1571 ВЫЖИЛА без неё).

        Ось — тоже числовая форма, но на НАСТОЯЩЕЙ оси строка без цифр даёт
        пустое множество, поэтому снятие вопроса к ней не меняло ничего, и
        мутация жила. Здесь ось отвечает ИМЕНЕМ на строку без цифр — и
        канарейка обязана закричать о НЕЙ, а не только об образцах переписи.
        """
        census, _ = M.census_door()

        class LoudAxis:
            GRAMMAR_MARKUP = getattr(
                census.axis_door()[0], "GRAMMAR_MARKUP", None)

            @staticmethod
            def names_by_grammar(_grammar, _text, where=None):
                return (frozenset({"ADR:0"}), {}, None)
        canary, why = M.numeral_is_required(census, LoudAxis)
        self.assertIsNone(why, why)
        self.assertTrue(canary["fired"], "ось без цифр обязана КРИЧАТЬ")
        self.assertIn("ось", str(canary["fired"]))


class TheNonNumericFormsAreMeasuredNotAssumed(unittest.TestCase):
    """`path`/`code_name` у населения ложны ПО ПОСТРОЕНИЮ — и это МЕРЯЕТСЯ."""

    def test_the_real_population_has_no_nonnumeric_identity(self):
        report = M.measure(_ROOT, ("docs/decisions/*.md",))
        self.assertIsNotNone(report["nonnumeric"], report["unmeasured"][:2])
        self.assertEqual(report["nonnumeric"]["path"], [])
        self.assertEqual(report["nonnumeric"]["code_name"], [])

    def test_a_leak_of_a_nonnumeric_form_refuses_the_ceiling(self):
        """ОБРАТНАЯ ПОЛОВИНА: форма БЕЗ цифры у населения ⇒ код 2.

        Если `path` за неразобранным СТОИТ, потолок по цифре не ограничивает
        верх вилки — и молчать об этом значило бы соврать в сторону «потолок
        ниже».
        """
        report = {"canary": {"shapes_probed": 12, "fired": []},
                  "nonnumeric": {"path": [("docs/a.md", 3, "`spa_core/x.py`")],
                                 "code_name": []},
                  "unclassified": 5,
                  "tally": {M.BEARING_NONE: 4, M.BEARING_CANDIDATE: 1,
                            M.BEARING_UNNAMED: 0},
                  "by_shape": {"invariant": 1}, "unmeasured": []}
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("НЕЧИСЛОВАЯ", line)
        self.assertIn("docs/a.md", line, "утечка НАЗЫВАЕТСЯ поимённо")

    def test_a_leak_in_code_name_alone_also_refuses_the_ceiling(self):
        """РАЗЛИЧАЮЩАЯ СЦЕНА (мутация M7 #1571 ВЫЖИЛА без неё).

        Сцена выше клала утечку в `path`, а `code_name` оставляла пустым —
        поэтому мутант, считавший ОДИН только `path`, проходил. Форм
        нечисловой идентичности ДВЕ, и каждая обязана иметь свою сцену.
        """
        report = {"canary": {"shapes_probed": 12, "fired": []},
                  "nonnumeric": {"path": [],
                                 "code_name": [("docs/b.md", 9, "`atomic_save`")]},
                  "unclassified": 5,
                  "tally": {M.BEARING_NONE: 4, M.BEARING_CANDIDATE: 1,
                            M.BEARING_UNNAMED: 0},
                  "by_shape": {"invariant": 1}, "unmeasured": []}
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("НЕЧИСЛОВАЯ", line)
        self.assertIn("docs/b.md", line)

    def test_a_reordered_classify_is_caught_by_the_population_probe(self):
        """РАЗЛИЧАЮЩАЯ СЦЕНА (мутация M9 #1571 ВЫЖИЛА без неё).

        У НАСТОЯЩЕЙ переписи `code_name` у населения встретиться не может —
        `classify` спрашивает его раньше. Именно поэтому проба «0 и 0» зеленела
        и у прибора, который `code_name` не щупает ВОВСЕ: она стережёт
        БУДУЩУЮ перестановку `classify`, и сцена обязана эту перестановку
        ВОСПРОИЗВЕСТИ, а не ждать её в жизни.
        """
        census, _ = M.census_door()

        def blind_classify(text, *, axis, heads, rubric_pages, pages_seen):
            return census.FORM_NONE, None
        shim = _census_shim(classify=blind_classify)
        root = _tree({"docs/a.md": "## `atomic_save` — про это\n"})
        try:
            with _census_is(shim):
                report = M.measure(root, ("**/*.md",))
            self.assertEqual(report["unclassified"], 1)
            self.assertTrue(report["nonnumeric"]["code_name"],
                            "переставленный classify обязан быть НАЗВАН "
                            "утечкой, а не промолчать")
            code, line = M.verdict(report)
            self.assertEqual(code, M.EXIT_UNMEASURED)
            self.assertIn("НЕЧИСЛОВАЯ", line)
        finally:
            subprocess.run(["rm", "-rf", root], check=False)


class TheThirdOutcomeIsNotCollapsed(unittest.TestCase):
    """«Цифра есть, формы не назвал» ≠ «формы нет» (инв. #17)."""

    def test_a_numeral_with_no_named_candidate_is_its_own_bearing(self):
        name, shape = M.bearing("Subdirectories (59)", M.CANDIDATE_SHAPES)
        self.assertEqual(name, M.BEARING_UNNAMED)
        self.assertIsNone(shape)

    def test_a_heading_with_no_numeral_is_unreachable(self):
        name, shape = M.bearing("Три правила", M.CANDIDATE_SHAPES)
        self.assertEqual(name, M.BEARING_NONE)
        self.assertIsNone(shape)

    def test_a_named_candidate_is_attributed_to_its_shape(self):
        name, shape = M.bearing("Почему это не ослабление инварианта #14",
                                M.CANDIDATE_SHAPES)
        self.assertEqual(name, M.BEARING_CANDIDATE)
        self.assertEqual(shape, "invariant")

    def test_the_ceiling_counts_the_unnamed_as_REACHABLE(self):
        """Несущая проба: НЕ ИЗМЕРЕНО идёт в ДОСТИЖИМОЕ, а не в слепое.

        Сложи `numeral_unnamed` с `no_numeral` — и прибор соврал бы в сторону
        «потолок ниже», то есть ровно в ту, ради которой его писали бы
        недобросовестно.
        """
        report = {"tally": {M.BEARING_NONE: 90, M.BEARING_CANDIDATE: 7,
                            M.BEARING_UNNAMED: 3}}
        self.assertEqual(M.ceiling(report), (10, 90))

    def test_the_three_bearings_sum_to_the_population(self):
        report = M.measure(_ROOT, ("docs/decisions/*.md",))
        self.assertEqual(sum(report["tally"].values()),
                         report["unclassified"])


class TheVerdictSeparatesItsOutcomes(unittest.TestCase):

    def test_an_empty_population_is_a_measured_zero(self):
        root = _tree({"a.md": "# 2026-08-02 день\n\n## 2026-08-03 день\n"})
        try:
            report = M.measure(root, ("**/*.md",))
            self.assertEqual(report["unclassified"], 0, report["samples"])
            code, line = M.verdict(report)
            self.assertEqual(code, M.EXIT_MEASURED)
            self.assertIn("ЗАМЕР НУЛЯ", line)
        finally:
            subprocess.run(["rm", "-rf", root], check=False)

    def test_a_population_with_no_candidate_is_vacuum_not_clean(self):
        """«Принимать нечего» ≠ «формы там нет» — своя строка и свой смысл."""
        report = {"canary": {"shapes_probed": 12, "fired": []},
                  "nonnumeric": {"path": [], "code_name": []},
                  "unclassified": 12,
                  "tally": {M.BEARING_NONE: 11, M.BEARING_CANDIDATE: 0,
                            M.BEARING_UNNAMED: 1},
                  "by_shape": {"invariant": 0}, "unmeasured": []}
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_MEASURED)
        self.assertIn("ВАКУУМНО", line)
        self.assertIn("НЕ «формы там нет»", line)

    def test_the_ceiling_verdict_names_the_largest_candidate(self):
        report = {"canary": {"shapes_probed": 12, "fired": []},
                  "nonnumeric": {"path": [], "code_name": []},
                  "unclassified": 100,
                  "tally": {M.BEARING_NONE: 78, M.BEARING_CANDIDATE: 20,
                            M.BEARING_UNNAMED: 2},
                  "by_shape": {"invariant": 17, "cycle": 3}, "unmeasured": []}
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_CEILING_NAMED)
        self.assertIn("не более 22", line)
        self.assertIn("78", line)
        self.assertIn("invariant", line)

    def test_the_live_tree_names_the_ceiling(self):
        """Живой прогон: предмет НЕПУСТ, и вердикт о нём — код 1."""
        report = M.measure(_ROOT, ("docs/decisions/*.md",))
        code, _line = M.verdict(report)
        self.assertIn(code, (M.EXIT_MEASURED, M.EXIT_CEILING_NAMED))
        self.assertGreater(report["unclassified"], 0)
        reach, blind = M.ceiling(report)
        self.assertGreater(blind, 0, "в реестре решений есть заголовки без цифр")


class TheScopeIsAnInput(unittest.TestCase):
    """Охват — ВХОД, и выбор ПЕЧАТАЕТСЯ (урок ADR-1219/1332)."""

    def test_a_surface_naming_nothing_is_a_refusal_not_a_default(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = M.main(["--repo-root", _ROOT, "--surface", " , "])
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("НЕ ИЗМЕРЕНО", err.getvalue())
        self.assertIn("не назвал", err.getvalue())

    def test_the_chosen_surface_is_printed(self):
        report = M.measure(_ROOT, ("docs/decisions/*.md",))
        self.assertIn("docs/decisions/*.md", M.render(report))
        self.assertIn(os.path.abspath(_ROOT), M.render(report))

    def test_the_surface_input_actually_narrows_the_walk(self):
        wide = M.measure(_ROOT, ("docs/decisions/*.md", "docs/journal/*.md"))
        narrow = M.measure(_ROOT, ("docs/decisions/*.md",))
        self.assertGreater(wide["pages"], narrow["pages"],
                           "вход, ничего не меняющий, входом не является")


class TheProberOnlyReads(unittest.TestCase):

    def test_the_run_writes_no_byte_into_the_tree(self):
        root = _tree({"docs/a.md": "## Три правила\n\n## Инв. #16 — про это\n"})
        try:
            before = {}
            for d, _sub, files in os.walk(root):
                for f in files:
                    p = os.path.join(d, f)
                    before[p] = (os.path.getmtime(p), open(p, "rb").read())
            M.measure(root, ("**/*.md",))
            after = {}
            for d, _sub, files in os.walk(root):
                for f in files:
                    p = os.path.join(d, f)
                    after[p] = (os.path.getmtime(p), open(p, "rb").read())
            self.assertEqual(before, after)
        finally:
            subprocess.run(["rm", "-rf", root], check=False)

    def test_the_cli_runs_and_reports(self):
        out = subprocess.run(
            [sys.executable, _SRC, "--repo-root", _ROOT,
             "--surface", "docs/decisions/*.md"],
            capture_output=True, text=True, timeout=900)
        self.assertIn(out.returncode, (M.EXIT_MEASURED, M.EXIT_CEILING_NAMED),
                      out.stderr[-700:])
        self.assertIn("ПОТОЛОК", out.stdout)
        self.assertIn("канарейка посылки", out.stdout)


class TheShapeTallyIsHonest(unittest.TestCase):

    def test_a_heading_matching_two_shapes_is_counted_once_and_flagged(self):
        root = _tree({"docs/a.md": "## Шаг 2 этапа Phase 3 — про это\n"})
        try:
            report = M.measure(root, ("**/*.md",))
            self.assertEqual(report["tally"][M.BEARING_CANDIDATE], 1)
            self.assertEqual(report["multi_shape"], 1,
                             "двойное совпадение обязано быть НАЗВАНО, иначе "
                             "сумма населений форм разошлась бы с родом молча")
            self.assertEqual(sum(report["by_shape"].values()), 1)
        finally:
            subprocess.run(["rm", "-rf", root], check=False)

    def test_each_declared_shape_carries_its_reason(self):
        for name, pat, why in M.CANDIDATE_SHAPES:
            self.assertTrue(name and pat and why,
                            f"форма {name!r} без причины — объявление без смысла")
            re.compile(pat)

    def test_a_shape_with_zero_population_is_named_as_a_measured_zero(self):
        root = _tree({"docs/a.md": "## Инв. #16 — про это\n"})
        try:
            report = M.measure(root, ("**/*.md",))
            text = M.render(report)
            self.assertIn("ЗАМЕР НУЛЯ", text,
                          "форма без населения обязана быть НАЗВАНА нулём, а "
                          "не исчезнуть из отчёта")
            self.assertEqual(report["by_shape"]["cycle"], 0)
        finally:
            subprocess.run(["rm", "-rf", root], check=False)


class TheUnreadPageIsNotAZero(unittest.TestCase):

    def test_bytes_that_do_not_decode_are_unmeasured_with_a_reason(self):
        root = tempfile.mkdtemp(prefix="c1571bad_")
        try:
            os.makedirs(os.path.join(root, "docs"))
            with open(os.path.join(root, "docs", "bad.md"), "wb") as fh:
                fh.write(b"## \xff\xfe not utf8\n")
            report = M.measure(root, ("**/*.md",))
            self.assertTrue(any("НЕ ИЗМЕРЕНО" in w
                                for w in report["unmeasured"]),
                            report["unmeasured"])
        finally:
            subprocess.run(["rm", "-rf", root], check=False)


if __name__ == "__main__":
    unittest.main()
