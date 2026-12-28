# -*- coding: utf-8 -*-
"""ВТОРАЯ ПОЛОВИНА ДВАДЦАТЬ ПЕРВОГО ДОЛГА — население РУЧКИ БЕЗ ВВОЗА.

ADR-1354 научило ось контекста роду «ручка модуля взята, модуль НЕ ВВЕЗЁН» и
дважды назвало свой предел: охват оси есть ОБЪЯВЛЕННЫЙ модуль доставки, и
**население за охватом НЕ ИЗМЕРЕНО**; три соседние формы (``exec_module``,
``importlib.reload``, ``eval``) НЕ судятся намеренно, и **их население тоже
НЕ ИЗМЕРЕНО**. Батарея держит перепись, которая эти числа снимает.

**Дверь разбора предмета — ЕДИНСТВЕННАЯ и ЧУЖАЯ** (``handle_forms``
производителя, ADR-796), и тождество её мерится **ПРОИСХОЖДЕНИЕМ КОДА**
(``co_filename``), а не ``is``: два независимых ввоза ОДНОГО файла дают РАЗНЫЕ
объекты, поэтому ``is`` краснел бы на ВЕРНОМ коде (первая редакция этой батареи
так и покраснела). Сверка ИМЁН (``__qualname__``) тоже не годится — мутант со
своей ``def`` того же имени её пережил бы. Вторая половина спрашивает обратное:
подменил производителя в дереве — обязана смениться ДВЕРЬ.

**У каждой пробы есть ПОСЫЛКА.** Проба вида «это НЕ находка» без различающей
половины утверждает НИЧЕГО: она зелена и там, где двери нет вовсе (урок
«проба, ЗЕЛЁНАЯ на старых байтах, — ВАКУУМНЫЙ контроль»). Поэтому каждая
такая сцена несёт рядом половину, на которой перепись обязана ЗАГОВОРИТЬ.

Времени в тестах нет; номеров процессов нет; git не зовётся ни разу — три
двери хоста закрыты (`.claude/rules/deployment.md`). Живое дерево не
трогается: каждая сцена — свой одноразовый каталог.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна сцена не судит о
# свежести, часы не читаются ни родителем, ни ребёнком.
"""
import ast
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
CENSUS = _ROOT / "scripts" / "module_handle_form_census.py"
PRODUCER = _ROOT / "scripts" / "origin_tip_read_census.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def census():
    return _load(CENSUS, "_mhfc_1355")


class Scene:
    """Одноразовое дерево: настоящий производитель + названные файлы."""

    def __init__(self, files: dict, with_producer: bool = True):
        self.root = Path(tempfile.mkdtemp(prefix="mhfc1355_"))
        if with_producer:
            (self.root / "scripts").mkdir(parents=True, exist_ok=True)
            shutil.copy2(PRODUCER, self.root / "scripts"
                         / "origin_tip_read_census.py")
        for rel, src in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(src, encoding="utf-8")

    def run(self):
        return census().census(self.root, ["**/*.py"], "push_to_github.py")

    def borders_in(self, rel: str) -> dict:
        """Границы ОДНОГО файла сцены.

        Итог переписи складывает весь охват, а в охват входит и сам
        производитель, скопированный в сцену: он несёт идиому ADR-796 и, значит,
        СВОЙ ``exec_module``. Утверждать о нём как о своём зове значило бы
        мерить чужие байты под видом сцены.
        """
        tally = {k: 0 for k in self.run()["border_tally"]}
        for row in self.run()["borders"]:
            if row["file"] == rel:
                tally[row["form"]] += 1
        return tally

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


class TheDoorIsTheProducersOwn(unittest.TestCase):
    """Разбор предмета — ЕДИНСТВЕННОЙ дверью, ввезённой из дерева CLI."""

    def test_the_subject_door_comes_from_the_named_trees_producer_file(self):
        """Тождество мерится ПРОИСХОЖДЕНИЕМ кода, а не ``is``.

        ⚠️ ``is`` между ДВУМЯ ввозами одного файла тождества НЕ мерит: каждый
        ввоз даёт СВОЙ объект кода, и проба краснела бы на ВЕРНОМ коде. Вопрос
        же стои́т иначе — «чьи байты исполняет дверь», — и отвечает на него
        ``co_filename``.
        """
        root = Path(tempfile.mkdtemp(prefix="mhfc1355id_"))
        try:
            (root / "scripts").mkdir(parents=True)
            shutil.copy2(PRODUCER, root / "scripts" / "origin_tip_read_census.py")
            door, why = census().load_producer_door(root)
            self.assertEqual(why, "", "посылка: дверь обязана ввозиться")
            self.assertEqual(
                Path(door.__code__.co_filename).resolve(),
                (root / "scripts" / "origin_tip_read_census.py").resolve(),
                "дверь обязана прийти из производителя НАЗВАННОГО дерева")
            self.assertNotEqual(Path(door.__code__.co_filename).resolve(),
                                CENSUS.resolve(),
                                "своей копии разбора у переписи нет")
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_door_is_read_from_the_tree_and_not_bundled(self):
        """Различающая половина: подменил производителя — сменилась ДВЕРЬ."""
        root = Path(tempfile.mkdtemp(prefix="mhfc1355sw_"))
        try:
            (root / "scripts").mkdir(parents=True)
            (root / "scripts" / "origin_tip_read_census.py").write_text(
                "def handle_forms(bodies, module_body, root):\n"
                "    return ([], [{'loader': 'подменённый', 'why': 'метка'}])\n",
                encoding="utf-8")
            report = census().census(root, ["**/*.py"], "push_to_github.py")
            whys = {r["why"] for r in report["subject"]}
            self.assertIn("метка", whys,
                          "перепись обязана звать дверь ИЗ ДЕРЕВА, а не свою")
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_census_has_no_second_copy_of_the_handle_form_parse(self):
        """Своей мерки `sys.modules`/фабрики/`exec` у переписи нет ни одной."""
        src = CENSUS.read_text(encoding="utf-8")
        tree = ast.parse(src)
        strings = {n.value for n in ast.walk(tree)
                   if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertNotIn("module_from_spec", strings,
                         "фабрику загрузчика судит ТОЛЬКО дверь производителя")
        self.assertNotIn("load_module", strings)
        self.assertNotIn("create_module", strings)

    def test_absent_producer_is_a_third_outcome_not_an_empty_subject(self):
        scene = Scene({"a.py": "import os\n"}, with_producer=False)
        try:
            report = scene.run()
            self.assertEqual(report["outcome"], "unmeasured")
            self.assertIn("origin_tip_read_census", report["why"])
            self.assertEqual(census().exit_code_for(report), 2)
        finally:
            scene.close()

    def test_producer_without_the_door_is_unmeasured_too(self):
        scene = Scene({"a.py": "import os\n"})
        try:
            (scene.root / "scripts" / "origin_tip_read_census.py").write_text(
                "X = 1\n", encoding="utf-8")
            report = scene.run()
            self.assertEqual(report["outcome"], "unmeasured")
            self.assertIn("handle_forms", report["why"])
            self.assertEqual(census().exit_code_for(report), 2)
        finally:
            scene.close()


class BodiesDoNotOverlap(unittest.TestCase):
    """Тела подаются НЕПЕРЕСЕКАЮЩИМИСЯ — иначе население завышено."""

    def test_nested_def_is_not_returned_beside_its_outer(self):
        tree = ast.parse("def outer():\n    def inner():\n        pass\n")
        names = [b.name for b in census().outer_bodies(tree)]
        self.assertEqual(names, ["outer"],
                         "вложенная приходит ВМЕСТЕ с внешней, не отдельно")

    def test_method_is_not_returned_beside_its_class(self):
        tree = ast.parse("class C:\n    def m(self):\n        pass\n")
        names = [b.name for b in census().outer_bodies(tree)]
        self.assertEqual(names, ["C"])

    def test_one_nested_handle_is_counted_once_not_twice(self):
        """Различающая половина: тот же зов во ВНЕШНЕМ теле тоже ОДИН."""
        nested = ("def outer():\n"
                  "    def inner():\n"
                  "        return sys.modules['zzz_absent_pkg']\n"
                  "    return inner\n")
        flat = "def outer():\n    return sys.modules['zzz_absent_pkg']\n"
        for src, label in ((nested, "вложенный"), (flat, "плоский")):
            scene = Scene({"a.py": src})
            try:
                rows = [r for r in scene.run()["subject"]
                        if r["file"] == "a.py"]
                self.assertEqual(len(rows), 1, f"{label}: ровно один раз")
            finally:
                scene.close()

    def test_module_level_statement_is_still_covered(self):
        """Посылка: модульная область не теряется от отсева тел."""
        scene = Scene({"a.py": "import sys\nM = sys.modules['zzz_absent_pkg']\n"})
        try:
            rows = [r for r in scene.run()["subject"] if r["file"] == "a.py"]
            self.assertEqual(len(rows), 1)
            self.assertIn("<модуль>", rows[0]["why"])
        finally:
            scene.close()

    def test_a_handle_inside_a_function_body_is_seen_at_all(self):
        """Тела ДЕЙСТВИТЕЛЬНО подаются двери, а не только модульный уровень.

        Дыру нашёл мутационный прогон #1540 (M27, «убита НЕ ТЕМ»): все прежние
        сцены предмета держали ручку НА МОДУЛЬНОМ УРОВНЕ, который дверь
        добирает сама из ``module_body``, поэтому опустошить ``bodies`` можно
        было, не покраснев ни у одной объявленной пробы.
        """
        scene = Scene({"a.py": ("import sys\n"
                                "def only_here():\n"
                                "    return sys.modules['zzz_absent_pkg']\n")})
        try:
            rows = [r for r in scene.run()["subject"] if r["file"] == "a.py"]
            self.assertEqual(len(rows), 1, "ручка в ТЕЛЕ функции обязана быть видна")
            self.assertIn("only_here", rows[0]["why"],
                          "и область обязана называться своим именем")
        finally:
            scene.close()

    def test_a_module_level_border_is_seen_through_the_module_scope(self):
        """Своя модульная область нужна СОБСТВЕННЫМ осям, не только предмету.

        Дыру нашёл тот же прогон (M07, «убита НЕ ТЕМ»): предмет судит дверь
        ПРОИЗВОДИТЕЛЯ со своей модульной областью, поэтому снятие НАШЕЙ не
        меняло в предмете ничего — а границы и псевдоним на ней стоя́т.
        """
        scene = Scene({"a.py": "import importlib\nimportlib.reload(importlib)\n"})
        try:
            self.assertEqual(scene.borders_in("a.py")["importlib.reload"], 1,
                             "граница на модульном уровне обязана быть видна")
        finally:
            scene.close()


class SubjectBeyondTheAxisScope(unittest.TestCase):
    """Долг = предмет ЗА охватом оси, и охват сверяется ПУТЁМ."""

    def test_a_handle_outside_the_delivery_module_is_counted_beyond(self):
        scene = Scene({"spa_core/x.py": "import sys\n"
                                        "H = sys.modules['zzz_absent_pkg']\n"})
        try:
            report = scene.run()
            self.assertEqual(len(report["subject"]), 1)
            self.assertEqual(report["subject_inside_axis_scope"], 0,
                             "файл НЕ есть модуль охвата ⇒ это долг")
        finally:
            scene.close()

    def test_a_handle_inside_the_delivery_module_is_not_counted_beyond(self):
        scene = Scene({"push_to_github.py": "import sys\n"
                                           "H = sys.modules['zzz_absent_pkg']\n"})
        try:
            report = scene.run()
            self.assertEqual(len(report["subject"]), 1, "посылка: предмет есть")
            self.assertEqual(report["subject_inside_axis_scope"], 1,
                             "он внутри охвата оси, долгом не является")
        finally:
            scene.close()

    def test_scope_match_is_the_path_not_the_basename(self):
        """Различающая половина: тёзка в каталоге долгом ОСТАЁТСЯ."""
        src = "import sys\nH = sys.modules['zzz_absent_pkg']\n"
        scene = Scene({"tools/push_to_github.py": src})
        try:
            report = scene.run()
            self.assertEqual(len(report["subject"]), 1, "посылка: предмет есть")
            self.assertEqual(report["subject_inside_axis_scope"], 0,
                             "тёзка в каталоге — НЕ модуль охвата")
        finally:
            scene.close()


class ThreeNamedBordersEachItsOwnNumber(unittest.TestCase):
    """Три границы ADR-1354 — НЕ находки, но и НЕ ноль."""

    def test_each_border_is_counted_under_its_own_key(self):
        scene = Scene({"a.py": ("import importlib\n"
                                "def f(spec, mod, src, ns):\n"
                                "    spec.loader.exec_module(mod)\n"
                                "    importlib.reload(mod)\n"
                                "    return eval(src, ns)\n")})
        try:
            tally = scene.borders_in("a.py")
            self.assertEqual(tally["exec_module"], 1)
            self.assertEqual(tally["importlib.reload"], 1)
            self.assertEqual(tally["eval"], 1)
        finally:
            scene.close()

    def test_borders_do_not_move_the_subject(self):
        """Посылка в паре: судимая форма рядом ЗАГОВОРИЛА бы."""
        border = ("def f(spec, mod):\n    spec.loader.exec_module(mod)\n")
        judged = ("import sys\n"
                  "def f():\n    return sys.modules['zzz_absent_pkg']\n")
        scene = Scene({"a.py": border})
        try:
            report = scene.run()
            self.assertEqual(report["subject"], [], "граница предметом не стала")
            self.assertEqual(scene.borders_in("a.py")["exec_module"], 1)
        finally:
            scene.close()
        scene = Scene({"a.py": judged})
        try:
            self.assertEqual(len(scene.run()["subject"]), 1,
                             "различающая половина: судимая форма — предмет")
        finally:
            scene.close()

    def test_a_foreign_reload_method_is_not_the_importlib_border(self):
        scene = Scene({"a.py": ("import importlib\n"
                                "def f(cache, mod):\n"
                                "    cache.reload()\n"
                                "    importlib.reload(mod)\n")})
        try:
            self.assertEqual(scene.borders_in("a.py")["importlib.reload"], 1,
                             "чужой метод `reload` границей не является")
        finally:
            scene.close()

    def test_reload_imported_by_name_is_the_border(self):
        scene = Scene({"a.py": ("from importlib import reload as r\n"
                                "def f(mod):\n    r(mod)\n")})
        try:
            self.assertEqual(scene.borders_in("a.py")["importlib.reload"], 1)
        finally:
            scene.close()

    def test_an_eval_method_on_an_object_is_not_the_eval_border(self):
        scene = Scene({"a.py": ("def f(engine, src, ns):\n"
                                "    engine.eval(src)\n"
                                "    return eval(src, ns)\n")})
        try:
            self.assertEqual(scene.borders_in("a.py")["eval"], 1,
                             "`x.eval()` чужой метод, границей не является")
        finally:
            scene.close()

    def test_the_three_borders_are_declared_in_exactly_one_place(self):
        """Два объявления одного перечня суть ДВА ПРАВИЛА.

        Первая редакция набирала три границы и в разборе, и в своде отчёта:
        убери границу из разбора — свод честно печатал бы о ней «0», то есть
        немоту под видом ЗАМЕРА НУЛЯ. Нашёл мутационный прогон #1540 (M13).
        """
        mod = census()
        self.assertEqual(list(mod.BORDER_FORMS),
                         [mod.BORDER_EXEC_MODULE, mod.BORDER_RELOAD,
                          mod.BORDER_EVAL])
        scene = Scene({"a.py": "def f(spec, mod):\n    spec.loader.exec_module(mod)\n"})
        try:
            report = scene.run()
            self.assertEqual(sorted(report["border_tally"]),
                             sorted(mod.BORDER_FORMS),
                             "свод отчёта обязан брать перечень ИЗ объявления")
            self.assertEqual(sorted({r["form"] for r in report["borders"]}
                                    | set(mod.BORDER_FORMS)),
                             sorted(mod.BORDER_FORMS),
                             "и разбор не вправе родить форму ВНЕ объявления")
        finally:
            scene.close()

    def test_a_measured_zero_border_is_reported_as_zero_not_as_absence(self):
        scene = Scene({"a.py": "def f(spec, mod):\n    spec.loader.exec_module(mod)\n"})
        try:
            tally = scene.borders_in("a.py")
            self.assertEqual(tally["eval"], 0)
            self.assertIn("eval", scene.run()["border_tally"],
                          "ЗАМЕР нуля печатается, а не молчит")
            self.assertEqual(tally["exec_module"], 1, "посылка: мерка жива")
        finally:
            scene.close()


class TheAliasFormTheAxisCannotSee(unittest.TestCase):
    """`sys.modules` НЕ каноническим написанием — свой род."""

    def test_module_alias_spelling_is_an_alias_finding(self):
        scene = Scene({"a.py": ("import sys as _s\n"
                                "def f():\n    return _s.modules['x']\n")})
        try:
            report = scene.run()
            self.assertEqual(len(report["aliases"]), 1)
            self.assertEqual(report["aliases"][0]["spelled"], "_s.modules")
        finally:
            scene.close()

    def test_dict_binding_spelling_is_an_alias_finding(self):
        scene = Scene({"a.py": ("import sys\n_m = sys.modules\n"
                                "def f():\n    return _m['x']\n")})
        try:
            self.assertEqual(len(scene.run()["aliases"]), 1)
        finally:
            scene.close()

    def test_from_sys_import_modules_is_an_alias_finding(self):
        scene = Scene({"a.py": ("from sys import modules\n"
                                "def f():\n    return modules['x']\n")})
        try:
            self.assertEqual(len(scene.run()["aliases"]), 1)
        finally:
            scene.close()

    def test_alias_get_is_an_alias_finding(self):
        scene = Scene({"a.py": ("import sys as _s\n"
                                "def f():\n    return _s.modules.get('x')\n")})
        try:
            self.assertEqual(len(scene.run()["aliases"]), 1)
        finally:
            scene.close()

    def test_the_canonical_spelling_is_the_subject_and_not_an_alias(self):
        """Обе половины сразу: канон — предмет оси, псевдоним — наш род."""
        scene = Scene({"a.py": ("import sys\n"
                                "def f():\n"
                                "    return sys.modules['zzz_absent_pkg']\n")})
        try:
            report = scene.run()
            self.assertEqual(len(report["subject"]), 1, "канон судит ОСЬ")
            self.assertEqual(report["aliases"], [],
                             "канон псевдонимом не является")
        finally:
            scene.close()

    def test_an_unrelated_dict_subscript_is_not_an_alias(self):
        scene = Scene({"a.py": ("import sys as _s\n"
                                "CACHE = {}\n"
                                "def f():\n"
                                "    CACHE['x']\n"
                                "    return _s.modules['y']\n")})
        try:
            rows = scene.run()["aliases"]
            self.assertEqual(len(rows), 1, "чужой словарь псевдонимом не стал")
            self.assertEqual(rows[0]["spelled"], "_s.modules")
        finally:
            scene.close()

    def test_a_tree_without_any_alias_binding_reports_zero(self):
        scene = Scene({"a.py": "CACHE = {}\ndef f():\n    return CACHE['x']\n"})
        try:
            self.assertEqual(scene.run()["aliases"], [])
        finally:
            scene.close()


class OutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17: замер нуля · предмет · НЕ ИЗМЕРЕНО — три разных исхода."""

    def test_empty_surface_is_unmeasured_with_a_named_reason(self):
        scene = Scene({"a.py": "import os\n"})
        try:
            report = census().census(scene.root, ["nope/*.py"],
                                     "push_to_github.py")
            self.assertEqual(report["outcome"], "unmeasured")
            self.assertIn("nope/*.py", report["why"])
            self.assertEqual(census().exit_code_for(report), 2)
        finally:
            scene.close()

    def test_a_clean_tree_is_a_measured_zero_with_a_population(self):
        scene = Scene({"a.py": "import os\nX = os.sep\n"})
        try:
            report = scene.run()
            self.assertEqual(report["outcome"], "measured")
            self.assertEqual(report["subject"], [])
            self.assertEqual(report["aliases"], [])
            self.assertGreater(report["measured"], 0,
                               "ноль без населения замером не является")
            self.assertEqual(census().exit_code_for(report), 0)
        finally:
            scene.close()

    def test_an_unreadable_file_is_its_own_number_and_not_a_clean_pass(self):
        scene = Scene({"a.py": "def broken(:\n"})
        try:
            report = scene.run()
            self.assertEqual(len(report["unreadable"]), 1)
            self.assertEqual(report["subject"], [])
            self.assertEqual(census().exit_code_for(report), 1,
                             "«не прочитано» чистым проходом не является")
        finally:
            scene.close()

    def test_a_subject_sets_the_subject_exit_code(self):
        scene = Scene({"a.py": "import sys\nH = sys.modules['zzz_absent_pkg']\n"})
        try:
            self.assertEqual(census().exit_code_for(scene.run()), 1)
        finally:
            scene.close()

    def test_an_alias_alone_sets_the_subject_exit_code(self):
        scene = Scene({"a.py": "import sys as _s\nH = _s.modules['x']\n"})
        try:
            report = scene.run()
            self.assertEqual(report["subject"], [], "посылка: предмета нет")
            self.assertEqual(census().exit_code_for(report), 1,
                             "один псевдоним — уже не чистый проход")
        finally:
            scene.close()

    def test_the_two_rods_of_the_subject_stay_apart(self):
        """ЗАМЕР (байтов нет) и НЕ ИЗМЕРЕНО (ключ вычисляем) не схлопнуты."""
        scene = Scene({"a.py": ("import sys\n"
                                "def f(k):\n"
                                "    sys.modules['zzz_absent_pkg']\n"
                                "    return sys.modules[k]\n")})
        try:
            kinds = sorted(r["kind"] for r in scene.run()["subject"])
            self.assertEqual(kinds, ["замер", "не измерено"])
        finally:
            scene.close()


class SurfaceIsAnInput(unittest.TestCase):
    """Охват — ВХОД (урок ADR-1219), умолчание ПЕЧАТАЕТСЯ."""

    def test_default_globs_are_declared_and_narrowing_them_changes_the_answer(self):
        mod = census()
        self.assertEqual(list(mod.DEFAULT_SURFACE_GLOBS), ["**/*.py"])
        scene = Scene({"spa_core/x.py": "import sys\nH = sys.modules['zzz_a']\n"})
        try:
            wide = mod.census(scene.root, ["**/*.py"], "push_to_github.py")
            self.assertEqual(len(wide["subject"]), 1, "посылка: предмет виден")
            narrow = mod.census(scene.root, ["scripts/*.py"],
                                "push_to_github.py")
            self.assertEqual(narrow["subject"], [],
                             "сузили охват — ответ ДРУГОЙ, значит это ВХОД")
        finally:
            scene.close()

    def test_the_cli_prints_which_surface_it_used(self):
        scene = Scene({"a.py": "import os\n"})
        try:
            import contextlib
            import io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                census().main(["--repo-root", str(scene.root)])
            out = buf.getvalue()
            self.assertIn("умолчание", out)
            self.assertIn("**/*.py", out)
        finally:
            scene.close()

    def test_pycache_is_skipped_by_a_declared_rule(self):
        mod = census()
        self.assertIn("__pycache__", mod.SKIP_PARTS)
        scene = Scene({"spa_core/__pycache__/x.py":
                       "import sys\nH = sys.modules['zzz_a']\n",
                       "spa_core/y.py":
                       "import sys\nH = sys.modules['zzz_a']\n"})
        try:
            report = scene.run()
            files = {r["file"] for r in report["subject"]}
            self.assertEqual(files, {"spa_core/y.py"},
                             "мусор обхода в население не входит")
        finally:
            scene.close()


class TheProberOnlyReads(unittest.TestCase):
    """Перепись ничего не пишет и никого не зовёт."""

    def test_the_census_leaves_the_tree_byte_identical(self):
        scene = Scene({"a.py": "import sys\nH = sys.modules['zzz_absent_pkg']\n"})
        try:
            before = {p.relative_to(scene.root).as_posix(): p.read_bytes()
                      for p in scene.root.rglob("*") if p.is_file()}
            scene.run()
            after = {p.relative_to(scene.root).as_posix(): p.read_bytes()
                     for p in scene.root.rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts}
            self.assertEqual(before, after)
        finally:
            scene.close()

    def test_the_census_never_calls_subprocess_or_git(self):
        tree = ast.parse(CENSUS.read_text(encoding="utf-8"))
        called = {ast.unparse(n.func) for n in ast.walk(tree)
                  if isinstance(n, ast.Call)}
        self.assertFalse({c for c in called if "subprocess" in c or "Popen" in c},
                         "перепись к подпроцессу не ходит ни разу")
        self.assertNotIn("subprocess", {
            a.name for n in ast.walk(tree) if isinstance(n, ast.Import)
            for a in n.names})


if __name__ == "__main__":
    unittest.main()
