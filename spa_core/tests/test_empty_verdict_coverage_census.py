"""Приёмка прибора «вердикт „класс ПУСТ“ без названного ОХВАТА» (ADR-1179).

Каждая проверка здесь — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: она рвёт одно звено контура и
требует, чтобы прибор или проба приёмки ПОКРАСНЕЛИ с НАЗВАННОЙ причиной. Мера,
никогда не видевшая настоящей поломки, — украшение
(`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

Литеральных дат в файле нет: предмет прибора — текст исходника и вывод прогона,
календарь в него не входит ни одним сравнением.
"""
from __future__ import annotations

import ast
import importlib.util
import io
import contextlib
import pathlib
import sys
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_TOOL = _REPO / "scripts" / "empty_verdict_coverage_census.py"


def _load():
    spec = importlib.util.spec_from_file_location("_evc_under_test", str(_TOOL))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ToolIsImportable(unittest.TestCase):
    """Прибор, который нельзя ВВЕЗТИ, мерить нечем."""

    def test_the_tool_exists_and_imports(self) -> None:
        self.assertTrue(_TOOL.is_file(), f"прибора нет в дереве: {_TOOL}")
        mod = _load()
        for door in ("self_check", "SCENES", "SURFACE_PACKAGES", "UNMEASURED_NATURES",
                     "measure", "surface", "declares_emptiness", "declared_coverages",
                     "_judge_output", "_print_report", "Row"):
            self.assertTrue(hasattr(mod, door), f"у прибора нет двери `{door}`")

    def test_the_tool_is_not_a_dataclass_module(self) -> None:
        """`@dataclass` ломает ввоз через spec_from_file_location — и это ИЗМЕРЕНО.

        Снятая зависимость не комментарий: верни декоратор, и ввоз падает
        `AttributeError: 'NoneType' object has no attribute '__dict__'`, то есть
        проба приёмки отвечала бы `unmeasured` на ВЕРНОМ приборе.
        """
        tree = ast.parse(_TOOL.read_text(encoding="utf-8"))
        decorated = [n.name for n in ast.walk(tree)
                     if isinstance(n, ast.ClassDef) and n.decorator_list]
        self.assertEqual([], decorated,
                         "класс прибора украшен декоратором — ввоз пробой упал бы; "
                         "мерится ПРИМЕНЕНИЕ декоратора, а не слово в тексте: "
                         "докстринг, объясняющий запрет, содержит то же слово")


class EmptinessVocabulary(unittest.TestCase):
    """Способность объявить пустоту мерится ЛИТЕРАЛОМ, а не рассказом о классе."""

    def test_a_docstring_about_the_class_is_not_a_verdict(self) -> None:
        mod = _load()
        tree = ast.parse('"""Перепись класса: предмет класса ПУСТ бывает ответом."""\n'
                         'x = 1\n')
        self.assertEqual([], mod.declares_emptiness(tree),
                         "докстринг принят за вердикт — способным стал бы каждый, "
                         "кто про класс лишь рассказывает")

    def test_a_printed_literal_is_a_verdict(self) -> None:
        mod = _load()
        tree = ast.parse('print("предмет класса ПУСТ")\n')
        self.assertEqual(1, len(mod.declares_emptiness(tree)))

    def test_the_vocabulary_is_declared_and_not_empty(self) -> None:
        mod = _load()
        self.assertTrue(mod.EMPTINESS_PATTERNS,
                        "пустой словарь вердикта обнулил бы поверхность молча")


class CoverageIsARole(unittest.TestCase):
    """Охват решает РОЛЬ (ведёт обход), а не ИМЯ константы (урок ADR-1074)."""

    def test_a_tuple_of_words_is_not_a_coverage(self) -> None:
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            tree = ast.parse('NAMES = ("hold", "act")\n'
                             'def go(root, names=NAMES):\n'
                             '    return list(root.rglob("*.py"))\n')
            self.assertEqual({}, mod.declared_coverages(tree, repo),
                             "словарь вердиктов принят за охват — в охват попала бы "
                             "половина констант дерева")

    def test_a_tuple_of_real_dirs_driving_the_walk_is_a_coverage(self) -> None:
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "alpha").mkdir()
            (repo / "beta").mkdir()
            tree = ast.parse('ROOTS = ("alpha", "beta")\n'
                             'def go(root):\n'
                             '    return [p for r in ROOTS for p in (root / r).rglob("*.py")]\n')
            self.assertEqual({"ROOTS": ["alpha", "beta"]},
                             mod.declared_coverages(tree, repo))

    def test_a_coverage_reaching_the_walk_in_one_hop_is_still_a_coverage(self) -> None:
        """Один хоп — объявленная граница; потеряй его, и живой член пропадёт.

        Форма взята с живого `scripts/git_column_door_census.py`: охват стои́т
        умолчанием параметра `measure`, а обход живёт в `_py_files`.
        """
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "alpha").mkdir()
            tree = ast.parse('ROOTS = ("alpha",)\n'
                             'def _files(root, roots):\n'
                             '    return [p for r in roots for p in (root / r).rglob("*.py")]\n'
                             'def measure(root, roots=ROOTS):\n'
                             '    return _files(root, roots)\n')
            self.assertEqual({"ROOTS": ["alpha"]}, mod.declared_coverages(tree, repo))

    def test_a_coverage_that_drives_nothing_is_not_a_coverage(self) -> None:
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "alpha").mkdir()
            tree = ast.parse('ROOTS = ("alpha",)\n'
                             'def walker(root):\n'
                             '    return list(root.rglob("*.py"))\n')
            self.assertEqual({}, mod.declared_coverages(tree, repo),
                             "константа, обхода не ведущая, зачтена охватом — "
                             "и прибор краснел бы на ВЕРНОМ коде")


class TheAxisDiscriminates(unittest.TestCase):
    """Без различающих сцен «предмет ПУСТ» было бы ответом о себе."""

    def test_every_scene_lands_in_its_declared_bucket(self) -> None:
        mod = _load()
        ok, notes = mod.self_check(60.0)
        self.assertTrue(ok, "ось не различает формы: " + " · ".join(notes))
        self.assertEqual(len(mod.SCENES), len(notes),
                         f"сцена потерялась в самоконтроле: {notes}")

    def test_every_verdict_form_has_a_scene(self) -> None:
        mod = _load()
        wanted = {mod.COVERAGE_NAMED, mod.COVERAGE_PARTIAL, mod.COVERAGE_SILENT,
                  mod.UNMEASURED}
        have = {verdict for _src, verdict in mod.SCENES.values()}
        self.assertFalse(wanted - have,
                         f"формы без сцены: {sorted(wanted - have)} — «различает» "
                         f"стало бы словом о списке сцен")

    def test_an_axis_blind_to_the_output_fails_its_own_scenes(self) -> None:
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: ось, не читающая вывод, обязана покраснеть."""
        mod = _load()
        original = mod._judge_output
        try:
            mod._judge_output = lambda text, coverage: (mod.COVERAGE_NAMED, [], [])
            ok, notes = mod.self_check(60.0)
        finally:
            mod._judge_output = original
        self.assertFalse(ok, "ось, подменённая на «всегда назван», прошла самоконтроль")
        self.assertTrue(any("silent" in n for n in notes),
                        f"красной обязана стать сцена молчания: {notes}")


class TheKillNeverTargetsItsOwnGroup(unittest.TestCase):
    """Найдено МУТАЦИЕЙ 03.12, а не чтением: `killpg` по СВОЕЙ группе убивает прибор.

    Снятие `start_new_session` оставляет ребёнка в НАШЕЙ группе, и тогда
    `os.killpg(os.getpgid(proc.pid))` сносит сам прибор вместе с батареей —
    мутационный прогон умер сигналом 9. Поэтому группа убивается только ЧУЖАЯ.
    """

    def test_the_tool_compares_the_child_group_with_its_own(self) -> None:
        src = _TOOL.read_text(encoding="utf-8")
        self.assertIn("os.getpgid(0)", src,
                      "прибор не сравнивает группу ребёнка со СВОЕЙ — "
                      "по сроку он убил бы себя")

    def test_the_run_survives_a_child_in_its_own_group(self) -> None:
        import os as _os
        import time

        mod = _load()
        original = mod.subprocess.Popen

        def same_group(*args, **kwargs):
            kwargs.pop("start_new_session", None)
            return original(*args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            script = pathlib.Path(tmp) / "slow.py"
            script.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
            mod.subprocess.Popen = same_group
            try:
                started = time.monotonic()
                text, nature = mod._run_prober(script, pathlib.Path(tmp), 3.0)
                spent = time.monotonic() - started
            finally:
                mod.subprocess.Popen = original
        # сам факт возврата и есть проверка: прежний код снёс бы этот процесс
        self.assertTrue(_os.getpid() > 0)
        self.assertIsNone(text)
        self.assertEqual("RUN_TIMED_OUT", nature)
        self.assertLess(spent, 45.0)


class TheTimeLimitBoundsTheWallClock(unittest.TestCase):
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ настоящей аварии 03.12.

    Часть приборов поднимает СВОИХ детей, и те наследуют ту же трубу.
    `subprocess.run(timeout=…)` убивает только ребёнка, а затем ждёт закрытия
    трубы, которую держит ВНУК: прогон встал на 180-секундном приборе и не
    двигался семь минут — «предел» не ограничивал ничего. Сцена воспроизводит
    ровно эту форму.
    """

    def test_a_grandchild_holding_the_pipe_does_not_outlast_the_limit(self) -> None:
        import time

        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            script = pathlib.Path(tmp) / "slow.py"
            script.write_text(
                "import subprocess, sys, time\n"
                # внук наследует stdout и держит трубу открытой заметно дольше предела
                "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                "time.sleep(60)\n",
                encoding="utf-8")
            started = time.monotonic()
            text, nature = mod._run_prober(script, pathlib.Path(tmp), 3.0)
            spent = time.monotonic() - started
        self.assertIsNone(text)
        self.assertEqual("RUN_TIMED_OUT", nature)
        self.assertLess(spent, 15.0,
                        f"предел не ограничил часы: прогон занял {spent:.1f} с при пределе 3 с — "
                        f"внук держал трубу, и ожидание шло за ним. Порог 15 с ИЗМЕРЕН: с "
                        f"убийством ГРУППЫ прогон укладывается в ~3 с, без него ждёт внука ~33 с")


class SurfaceBoundariesAreDeclared(unittest.TestCase):
    """Исключения из охвата объявлены С ПРИЧИНОЙ, а не вкусом."""

    def test_every_exclusion_carries_a_reason(self) -> None:
        mod = _load()
        for marker, reason in mod.EXCLUDED_SUBSTRINGS:
            self.assertTrue(reason.strip(),
                            f"исключение {marker} объявлено без причины")

    def test_a_scene_under_tests_is_not_counted_as_a_prober(self) -> None:
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "alpha").mkdir()
            pkg = repo / "scripts" / "tests"
            pkg.mkdir(parents=True)
            body = ('ROOTS = ("alpha",)\n'
                    'import pathlib\n'
                    'def go(root):\n'
                    '    return [p for r in ROOTS for p in (root / r).rglob("*.py")]\n'
                    'if __name__ == "__main__":\n'
                    '    print("предмет класса ПУСТ")\n')
            (pkg / "scene.py").write_text(body, encoding="utf-8")
            found = mod.surface(repo, ("scripts",))
            self.assertEqual([], found,
                             "одноразовая сцена под tests/ зачтена прибором")


class OnlyAProberIsCounted(unittest.TestCase):
    """Вопрос — о ВЫВОДЕ ПРИБОРА, значит у члена обязана быть точка входа."""

    def test_a_library_module_without_a_cli_is_out_of_surface(self) -> None:
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "alpha").mkdir()
            (repo / "scripts").mkdir()
            body = ('ROOTS = ("alpha",)\n'
                    'def go(root):\n'
                    '    print("предмет класса ПУСТ")\n'
                    '    return [p for r in ROOTS for p in (root / r).rglob("*.py")]\n')
            (repo / "scripts" / "lib.py").write_text(body, encoding="utf-8")
            self.assertEqual([], mod.surface(repo, ("scripts",)),
                             "библиотека без точки входа зачтена прибором — "
                             "запускать её было бы нечем, и вердикт стал бы о себе")


class SelfCheckGatesTheMeasurement(unittest.TestCase):
    """Непройденный самоконтроль обязан ОСТАНОВИТЬ замер, а не украсить его."""

    def test_a_failed_self_check_refuses_with_code_two(self) -> None:
        mod = _load()
        original = mod.self_check
        try:
            mod.self_check = lambda timeout_s=60.0: (False, ["silent → ОЖИДАЛОСЬ ..."])
            with tempfile.TemporaryDirectory() as tmp:
                code = mod.main(["--repo-root", tmp, "--run-tree", tmp,
                                 "--packages", "scripts"])
        finally:
            mod.self_check = original
        self.assertEqual(2, code,
                         "ось не различает формы, а замер всё равно выдан — "
                         "«предмет пуст» стало бы ответом о себе с кодом 0")


class ExitCodesAreDistinguishable(unittest.TestCase):
    """Три исхода различимы и у КОДА ВОЗВРАТА, не только в тексте (инв. #17)."""

    def test_an_unnamed_run_tree_is_unmeasured_not_clean(self) -> None:
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "alpha").mkdir()
            (repo / "scripts").mkdir()
            body = ('ROOTS = ("alpha",)\n'
                    'def go(root):\n'
                    '    return [p for r in ROOTS for p in (root / r).rglob("*.py")]\n'
                    'if __name__ == "__main__":\n'
                    '    print("предмет класса ПУСТ")\n')
            (repo / "scripts" / "p.py").write_text(body, encoding="utf-8")
            rows = mod.measure(repo, None, ("scripts",), 30.0)
        self.assertEqual(1, len(rows))
        self.assertEqual(mod.UNMEASURED, rows[0].verdict)
        self.assertEqual("RUN_TREE_NOT_NAMED", rows[0].nature,
                         "дерево прогона не названо, а ответ выдан за измеренный")

    def test_a_named_member_returns_one_and_a_clean_tree_returns_zero(self) -> None:
        mod = _load()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "alpha").mkdir()
            (repo / "scripts").mkdir()
            silent = ('ROOTS = ("alpha",)\n'
                      'import pathlib\n'
                      'def go(root):\n'
                      '    return [p for r in ROOTS for p in (root / r).rglob("*.py")]\n'
                      'print("предмет класса ПУСТ", len(go(pathlib.Path(__file__).resolve().parents[1])))\n'
                      'if __name__ == "__main__":\n'
                      '    pass\n')
            (repo / "scripts" / "p.py").write_text(silent, encoding="utf-8")
            self.assertEqual(1, mod.main(["--repo-root", str(repo), "--run-tree", str(repo),
                                          "--packages", "scripts", "--timeout-s", "60"]),
                             "молчащий о охвате прибор не дал кода находки")
            named = silent.replace('print("предмет класса ПУСТ"',
                                   'print(", ".join(ROOTS)); print("предмет класса ПУСТ"')
            (repo / "scripts" / "p.py").write_text(named, encoding="utf-8")
            self.assertEqual(0, mod.main(["--repo-root", str(repo), "--run-tree", str(repo),
                                          "--packages", "scripts", "--timeout-s", "60"]),
                             "назвавший охват прибор зачтён находкой")


class TheToolNamesItsOwnCoverage(unittest.TestCase):
    """Прибор, молчащий о СВОЁМ охвате, есть первый член своего же класса."""

    def test_the_report_prints_every_declared_package(self) -> None:
        mod = _load()
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            mod._print_report(_REPO, _REPO, mod.SURFACE_PACKAGES, 180.0,
                              [mod.Row("x.py", mod.COVERAGE_NAMED)], ["scene ✓"])
        printed = buffer.getvalue()
        for pkg in mod.SURFACE_PACKAGES:
            self.assertIn(pkg, printed, f"охват `{pkg}` в отчёте не назван")
        self.assertIn("ПРЕДМЕТ", printed, "нижняя граница не напечатана")
        self.assertIn("ВИЛКА", printed, "вилка не напечатана")


class ProbeIsWiredAndMeasuresOutcome(unittest.TestCase):
    """Проба приёмки меряет ИСХОД и отказывает СЛОВОМ ВЕРДИКТА, не подстрокой."""

    def _probe(self):
        sys.path.insert(0, str(_REPO))
        try:
            from spa_core.monitoring import card_acceptance as ca
        finally:
            if sys.path and sys.path[0] == str(_REPO):
                sys.path.pop(0)
        return ca

    def test_the_probe_is_registered(self) -> None:
        ca = self._probe()
        self.assertIn("empty_verdict_carries_its_coverage", ca.PROBES)

    def test_the_probe_is_satisfied_on_this_tree(self) -> None:
        ca = self._probe()
        verdict, detail = ca.PROBES["empty_verdict_carries_its_coverage"](
            "", repo_root=str(_REPO))
        self.assertEqual(ca.SATISFIED, verdict, detail)

    def test_a_missing_tool_is_unmeasured_not_satisfied(self) -> None:
        ca = self._probe()
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = ca.PROBES["empty_verdict_carries_its_coverage"](
                "", repo_root=tmp)
        self.assertEqual(ca.UNMEASURED, verdict, detail)
        self.assertIn("прибора переписи нет", detail)

    def test_a_missing_door_is_refused_by_the_word_of_the_verdict(self) -> None:
        """Урок G1134 п. 5: `AttributeError` СОДЕРЖИТ имя снятой двери.

        Поэтому сверяется СЛОВО вердикта («нет двери»), и отдельной строкой — что
        в ответе НЕТ следа падения. Мерка-подстрока прошла бы по НЕВЕРНОЙ причине.
        """
        ca = self._probe()
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "scripts").mkdir()
            src = _TOOL.read_text(encoding="utf-8")
            maimed = src.replace("def self_check(", "def self_check_renamed(", 1)
            self.assertNotEqual(src, maimed, "якорь мутации не найден — сцена не о том")
            (repo / "scripts" / "empty_verdict_coverage_census.py").write_text(
                maimed, encoding="utf-8")
            verdict, detail = ca.PROBES["empty_verdict_carries_its_coverage"](
                "", repo_root=str(repo))
        self.assertEqual(ca.UNMEASURED, verdict, detail)
        self.assertIn("нет двери", detail)
        self.assertNotIn("AttributeError", detail,
                         "проба прошла бы по следу падения, а не по слову вердикта")
        self.assertNotIn("Traceback", detail)

    def _maimed_probe(self, replace: tuple[str, str]) -> tuple[str, str]:
        ca = self._probe()
        src = _TOOL.read_text(encoding="utf-8")
        old, new = replace
        self.assertEqual(1, src.count(old),
                         f"якорь {old!r} не уникален — правка ушла бы не туда")
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "scripts").mkdir()
            (repo / "scripts" / "empty_verdict_coverage_census.py").write_text(
                src.replace(old, new), encoding="utf-8")
            return ca.PROBES["empty_verdict_carries_its_coverage"]("", repo_root=str(repo))

    def test_an_axis_that_does_not_discriminate_is_not_satisfied(self) -> None:
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: ось, не читающая вывод, обязана валить ПРОБУ."""
        ca = self._probe()
        verdict, detail = self._maimed_probe((
            "    if coverage and not silent:\n        return COVERAGE_NAMED, named, silent",
            "    if True:\n        return COVERAGE_NAMED, named, silent"))
        self.assertEqual(ca.NOT_SATISFIED, verdict, detail)
        self.assertIn("ОСЬ НЕ РАЗЛИЧАЕТ", detail)

    def test_a_form_without_a_scene_is_not_satisfied(self) -> None:
        """Форма без сцены ⇒ «различает» было бы словом о списке, а не замером."""
        ca = self._probe()
        verdict, detail = self._maimed_probe((
            '""", COVERAGE_PARTIAL),', '""", COVERAGE_NAMED),'))
        self.assertEqual(ca.NOT_SATISFIED, verdict, detail)
        self.assertIn("СЦЕН НЕ ХВАТАЕТ", detail)

    def test_a_tool_silent_about_its_own_coverage_is_not_satisfied(self) -> None:
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: снимаем печать охвата — проба обязана краснеть.

        Маймить надо СИНТАКСИЧЕСКИ ВЕРНО. Первая редакция этой сцены ломала
        исходник, проба отвечала `unmeasured` («прибор не ввезён»), и сцена
        проходила по НЕВЕРНОЙ ПРИЧИНЕ — мутация M18 выжила именно на ней
        (дословно урок G1134 п. 5, только на другом месте).
        """
        ca = self._probe()
        verdict, detail = self._maimed_probe((
            '    print(f"  охват этой переписи: {\', \'.join(packages)}"\n'
            '          f" (исключено намеренно: {\', \'.join(m for m, _ in EXCLUDED_SUBSTRINGS)})")',
            '    print("  охват этой переписи: не скажу")'))
        self.assertEqual(ca.NOT_SATISFIED, verdict, detail)
        self.assertIn("ПРИБОР МОЛЧИТ О СВОЁМ ОХВАТЕ", detail)


if __name__ == "__main__":
    unittest.main()
