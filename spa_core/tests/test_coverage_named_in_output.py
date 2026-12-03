"""Пять приборов ADR-1179 печатают свой ОХВАТ — спрошено у ВЫВОДА (ADR-1180).

ПРЕДМЕТ
───────────────────────────────────────────────────────────────────────────────
Прибор, способный напечатать «класс ПУСТ» / «предмет пуст», обязан в ТОМ ЖЕ
выводе назвать ОХВАТ, из которого ноль получен: иначе «0» есть ответ об ОХВАТЕ,
а не о мире, и читатель этого не узнаёт (ADR-1178/ADR-1179, заказ G1135 п. 6).

ЗАМЕР 03.12 (цикл #1330, прибор `scripts/empty_verdict_coverage_census.py`)
назвал ПЯТЬ членов поимённо, и ни один не был починен:
`declared_exclusion_remeasure_census` · `git_column_door_census` ·
`sandbox_data_dir_callers` · `no_regression_census` · `subject_population_census`.

ПОЧЕМУ ЗДЕСЬ НАБЛЮДЕНИЕ, А НЕ РАЗБОР
───────────────────────────────────────────────────────────────────────────────
«Печатается ли охват» есть свойство ВЫВОДА. Ровно на этом ошибся бы разбор
исходника: у `git_column_door_census` имя `DEFAULT_SUBTREES` ДОХОДИЛО до
`print` — но до того, который берётся ТОЛЬКО в ветке раннего отказа «под корнем
нет ни одного объявленного подкаталога». На штатном прогоне ветка не берётся, и
охват не печатался ни разу: разбор сказал бы «назван», наблюдение — «молчит», и
право наблюдение. Поэтому сцена ЗАПУСКАЕТ `main()` прибора в одноразовом дереве
и судит СОБРАННЫЙ текст (stdout + stderr: охват печатают и туда, и туда).

ОСЬ — ДВЕРЬ ПРОИЗВОДИТЕЛЯ, СВОЕЙ КОПИИ НЕТ
───────────────────────────────────────────────────────────────────────────────
Признак «охват назван» ввозится из самого прибора класса
(`_declares_together`): ось, набранная здесь второй раз, разошлась бы с мерой, и
проверка пускала бы через себя ровно те формы, из-за которых класс и завели
(урок ADR-1174: род, сверенный сам с собой, есть тавтология). Прибора нет в
дереве ⇒ **НЕ ИЗМЕРЕНО громко** (`pytest.fail`), а не скип: «не измерено»,
неотличимое от «прошло», и есть тот дефект, против которого инв. #17.

ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ — В ОБЕ СТОРОНЫ
───────────────────────────────────────────────────────────────────────────────
Для каждого прибора сцена проверяет ДВА утверждения:
  1. в его выводе набор корней стои́т КАК ПЕРЕЧЕНЬ ⇒ ось говорит «назван»;
  2. из того же текста строка охвата ВЫРЕЗАНА (это и есть состояние ДО
     починки) ⇒ ось говорит «молчит».
Без второй половины проверка зеленела бы и на оси, которая отвечает «назван»
всегда (дословно урок #1202: мутация без РАЗЛИЧАЮЩЕЙ сцены выживает).
"""
from __future__ import annotations

import contextlib
import importlib
import importlib.util
import io
import os
import pathlib
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
AXIS_TOOL = REPO / "scripts" / "empty_verdict_coverage_census.py"


def _axis():
    """Дверь признака «охват назван» — ИЗ прибора класса, не своя копия."""
    if not AXIS_TOOL.is_file():
        raise unittest.SkipTest  # недостижимо: ниже стои́т громкий отказ
    spec = importlib.util.spec_from_file_location("_evc_axis_for_output", str(AXIS_TOOL))
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_main(module_path: str, attr: str, argv: list[str]) -> str:
    """Запустить CLI прибора и вернуть собранный вывод (stdout + stderr)."""
    if module_path.endswith(".py"):
        name = "_probe_cli_" + pathlib.Path(module_path).stem
        spec = importlib.util.spec_from_file_location(name, str(REPO / module_path))
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    else:
        mod = importlib.import_module(module_path)
    fn = getattr(mod, attr)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            fn(argv)
        except SystemExit:
            pass
    return out.getvalue() + err.getvalue()


def _roots(module_path: str, attr: str):
    if module_path.endswith(".py"):
        name = "_probe_roots_" + pathlib.Path(module_path).stem
        spec = importlib.util.spec_from_file_location(name, str(REPO / module_path))
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    else:
        mod = importlib.import_module(module_path)
    return list(getattr(mod, attr))


#: (прибор, имя набора охвата, модуль CLI, имя функции CLI, аргументы)
#: Аргументы намеренно дают ОДНОРАЗОВОЕ дерево: вопрос не о находках, а о том,
#: называет ли прибор охват. Запись артефактов выключена, где у CLI есть флаг.
SUBJECTS = (
    ("scripts/declared_exclusion_remeasure_census.py", "GUARD_GLOBS",
     "scripts/declared_exclusion_remeasure_census.py", "main", ["--repo-root", "{tree}"]),
    ("scripts/git_column_door_census.py", "DEFAULT_SUBTREES",
     "scripts/git_column_door_census.py", "main", ["--root", "{tree}"]),
    ("scripts/sandbox_data_dir_callers.py", "PY_DIRS",
     "scripts/sandbox_data_dir_callers.py", "main", ["--repo-root", "{tree}"]),
    ("spa_core/monitoring/no_regression_census.py", "TEST_ROOTS",
     "spa_core.monitoring.no_regression_census", "_main",
     ["--repo-root", "{tree}", "--no-write"]),
    ("spa_core/monitoring/subject_population_census.py", "_CHECK_DIRS",
     "spa_core.monitoring.subject_population_census", "main",
     ["--root", "{tree}", "--no-write"]),
)


class CoverageIsNamedInTheOutput(unittest.TestCase):
    """Охват обязан стоять в ВЫВОДЕ каждого из пяти — и исчезать без строки."""

    @classmethod
    def setUpClass(cls) -> None:
        if not AXIS_TOOL.is_file():
            raise AssertionError(
                "НЕ ИЗМЕРЕНО: прибора класса нет в дереве "
                f"({AXIS_TOOL}) — ось признака «охват назван» брать негде, "
                "а своя копия была бы тавтологией (ADR-1174)")
        cls.axis = _axis()
        if cls.axis is None or not hasattr(cls.axis, "_declares_together"):
            raise AssertionError(
                "НЕ ИЗМЕРЕНО: у прибора класса нет двери `_declares_together` — "
                "мерить нечем")

    def test_each_named_prober_prints_its_coverage(self) -> None:
        for path, roots_name, mod_path, attr, argv in SUBJECTS:
            with self.subTest(prober=path):
                roots = _roots(path, roots_name)
                self.assertTrue(roots, f"{path}: набор {roots_name} ПУСТ — "
                                       "объявлять нечего, замер о нём невозможен")
                with tempfile.TemporaryDirectory(prefix="spa_cov_out_") as tmp:
                    args = [a.replace("{tree}", tmp) for a in argv]
                    text = _run_main(mod_path, attr, args)
                self.assertTrue(text.strip(),
                                f"{path}: прибор не напечатал ни одного байта — "
                                "судить о выводе нечего (НЕ ИЗМЕРЕНО, не «чисто»)")
                self.assertTrue(
                    self.axis._declares_together(text, roots),
                    f"{path}: охват {roots_name}={roots} в выводе НЕ НАЗВАН как "
                    f"перечень. Вывод:\n{text[:1500]}")

    def test_the_axis_says_silent_once_the_coverage_line_is_cut(self) -> None:
        """Обратная половина: без строки охвата ось обязана сказать «молчит».

        Это состояние ДО починки, и без этой сцены зелёный ответ первой
        проверки был бы совместим с осью, которая всегда говорит «назван».
        """
        for path, roots_name, mod_path, attr, argv in SUBJECTS:
            with self.subTest(prober=path):
                roots = _roots(path, roots_name)
                with tempfile.TemporaryDirectory(prefix="spa_cov_out_") as tmp:
                    args = [a.replace("{tree}", tmp) for a in argv]
                    text = _run_main(mod_path, attr, args)
                kept = [ln for ln in text.splitlines()
                        if not self.axis._declares_together(ln, roots)]
                self.assertFalse(
                    self.axis._declares_together("\n".join(kept), roots),
                    f"{path}: ось назвала охват НАЗВАННЫМ в тексте, из которого "
                    "перечень вырезан — признак отвечает о себе, а не о выводе")


class ThePrintedCoverageIsTheOneMEASUREDWith(unittest.TestCase):
    """Печатается то, ЧЕМ МЕРИЛИ, а не умолчание модуля (ADR-1180).

    У `git_column_door_census` есть вход `--subtree`, то есть охват бывает НЕ
    умолчанием. Напечатать в такой ситуации `DEFAULT_SUBTREES` значило бы
    назвать читателю охват, которым НЕ мерили, — та же подмена на шаг тоньше, и
    сцена обязана отличаться от такого мутанта по ТОЙ оси, которую он двигает
    (урок G1135 п. 7). Поэтому здесь охват СУЖЕН входом, и проверяется ДВА
    утверждения: названо `spa_core` · перечня умолчания в строке НЕТ.
    """

    PATH = "scripts/git_column_door_census.py"

    def test_a_narrowed_coverage_is_printed_narrowed(self) -> None:
        import subprocess

        roots = _roots(self.PATH, "DEFAULT_SUBTREES")
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        env["SPA_ENV"] = "ci"
        with tempfile.TemporaryDirectory(prefix="spa_cov_narrow_") as tmp:
            (pathlib.Path(tmp) / "spa_core").mkdir()
            proc = subprocess.run(
                [sys.executable, str(REPO / self.PATH), "--root", tmp,
                 "--subtree", "spa_core"],
                cwd=str(REPO), env=env, capture_output=True, timeout=600)
        text = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        lines = [ln for ln in text.splitlines() if "охват" in ln]
        self.assertTrue(lines, f"строки охвата в выводе нет вовсе:\n{text[:800]}")
        joined = "\n".join(lines)
        self.assertIn("spa_core", joined,
                      f"сужённый охват не назван: {joined!r}")
        self.assertNotIn(
            ", ".join(roots), joined,
            "напечатан перечень УМОЛЧАНИЯ, а мерили СУЖЕННЫМ охватом — "
            f"читателю назван охват, которым не мерили: {joined!r}")


class EveryAxisOfThePartialProberIsNamed(unittest.TestCase):
    """Шестая мера: ЧАСТИЧНЫЙ ответ — тоже не ответ (ADR-1180).

    Замер ADR-1179 застал `rule_second_copy_census` на `COVERAGE_PARTIAL`: из
    ШЕСТИ объявленных наборов в выводе стоял ОДИН. Наборов несколько, и каждый —
    охват СВОЕЙ оси, поэтому судится КАЖДЫЙ отдельно (та же мерка, что у прибора
    класса: слить их в объединение значило бы напечатать охват, которого нет ни
    у одной оси).

    **Текст берётся у `report()`, а не у подпроцесса, и это названный выбор:**
    докстринг самой функции объявляет её «единственным местом, где перепись
    превращается в текст», а полный прогон этой переписи на живом дереве идёт
    минуты (замер #1331: прибор класса не уложился в 180 с ни разу). Сцена
    спрашивает ВЫВОД — просто у того, кто его собирает.
    """

    SETS = ("GUARD_DIRS", "EXECUTOR_DIRS", "ADR_DIRS", "OPEN_COUNTER_DIRS",
            "_EXECUTOR_SKIP", "OPEN_COUNTER_SKIP")

    @classmethod
    def setUpClass(cls) -> None:
        if not AXIS_TOOL.is_file():
            raise AssertionError(f"НЕ ИЗМЕРЕНО: прибора класса нет: {AXIS_TOOL}")
        cls.axis = _axis()
        from spa_core.monitoring import rule_second_copy_census as rsc
        cls.rsc = rsc

    #: ОБЕ ветки вывода: измеренная и «НЕ ИЗМЕРЕНО». Вторая выходит из функции
    #: РАНЬШЕ первой, и ветка, которой не берут, не печатает ничего (урок
    #: ADR-1179 про `git_column_door_census` — ровно эта форма).
    DOCS = ({"status": "OK"}, {"status": "UNMEASURED", "reason": "сцена"})

    def _text(self, doc: dict) -> str:
        return "\n".join(self.rsc.report(doc))

    def test_each_declared_set_is_named_on_both_branches(self) -> None:
        for doc in self.DOCS:
            text = self._text(doc)
            for name in self.SETS:
                with self.subTest(branch=doc["status"], coverage=name):
                    roots = [r.rstrip("/") for r in getattr(self.rsc, name)]
                    self.assertTrue(roots, f"{name} ПУСТ — объявлять нечего")
                    self.assertTrue(
                        self.axis._declares_together(text, roots),
                        f"{name}={roots} в выводе ветки {doc['status']} НЕ НАЗВАН. "
                        f"Вывод:\n{text[:900]}")

    def test_the_axis_says_silent_once_the_coverage_line_is_cut(self) -> None:
        """Обратная половина — без строки охвата ось обязана молчать о наборах."""
        text = self._text({"status": "UNMEASURED", "reason": "сцена"})
        kept = [ln for ln in text.splitlines() if not ln.startswith("[ОХВАТ]")]
        silent = [n for n in self.SETS
                  if not self.axis._declares_together(
                      "\n".join(kept), [r.rstrip("/") for r in getattr(self.rsc, n)])]
        self.assertEqual(
            len(silent), len(self.SETS),
            "без строки охвата ось всё равно назвала часть наборов названными — "
            f"признак отвечает о себе: молчат {silent}")


class LaunchedByPathTheyStillNameTheCoverage(unittest.TestCase):
    """Запуск ПО ПУТИ — отдельный вопрос, и он поймал ДВА состояния (ADR-1180).

    Прибор класса зовёт чужую перепись РОВНО так: `python3 <путь>` в названном
    дереве прогона. Два члена иначе не находятся:

    * `subject_population_census` умирал `ModuleNotFoundError: No module named
      'spa_core'` на ЛЕНИВОМ импорте внутри `run()` — то есть не печатал НИ
      ОДНОГО байта, и «охват молчит» было верным ответом о выводе, которого не
      было вовсе. Сторож ADR-347 это не ловит ПО ПОСТРОЕНИЮ: он исполняет
      пролог до первого импорта пакета НА ВЕРХНЕМ УРОВНЕ, а тут импорт в теле
      функции;
    * `unknown_class_in_the_artifact` печатал охват на измеренной ветке и
      МОЛЧАЛ на ветке «НЕ ИЗМЕРЕНО» — а по какой он пойдёт, решает наличие
      ЧУЖОГО артефакта в дереве. Замер 03.12 застал у одного прибора ОБА
      ответа: ✅ в дереве, где артефакт лежал, 🔴 в дереве, где его не было.

    Поэтому сцена запускает ПОДПРОЦЕССОМ (а не `main()` в своём процессе: тот
    получает `sys.path` текущего прогона и на вопрос о запуске по пути отвечает
    мимо) и требует охват в выводе. Запись артефактов выключена флагом.
    """

    BY_PATH = (
        ("spa_core/monitoring/subject_population_census.py", "_CHECK_DIRS",
         ["--no-write"]),
        ("spa_core/monitoring/unknown_class_in_the_artifact.py", "SEARCH_GLOBS",
         ["--no-write"]),
        # НАСТОЯЩЕЕ дерево, а не одноразовое, и это РАЗЛИЧАЮЩАЯ сцена: на пустом
        # дереве причина отказа САМА перечисляет корни («каталог(и)
        # предписанного прогона не найдены: tests, spa_core/tests, …»), то есть
        # охват доезжает до читателя ВТОРЫМ носителем, и мутация строки охвата
        # там ВЫЖИВАЕТ (измерено, мутант M8 первого прохода #1331). На реальном
        # дереве причина — «записи прогона нет вовсе», корней она не называет,
        # и носитель остаётся ОДИН.
        ("spa_core/monitoring/no_regression_census.py", "TEST_ROOTS",
         ["--repo-root", "{repo}", "--no-write"]),
    )

    @classmethod
    def setUpClass(cls) -> None:
        if not AXIS_TOOL.is_file():
            raise AssertionError(f"НЕ ИЗМЕРЕНО: прибора класса нет: {AXIS_TOOL}")
        cls.axis = _axis()

    def test_the_output_names_the_coverage_when_launched_by_path(self) -> None:
        import subprocess

        for rel, roots_name, argv in self.BY_PATH:
            with self.subTest(prober=rel):
                roots = [r.rstrip("/") for r in _roots(rel, roots_name)]
                env = dict(os.environ)
                env.pop("PYTHONPATH", None)  # у обёрток его нет (урок ADR-347)
                env["SPA_ENV"] = "ci"
                proc = subprocess.run(
                    [sys.executable, str(REPO / rel),
                     *[a.replace("{repo}", str(REPO)) for a in argv]],
                    cwd=str(REPO), env=env, capture_output=True, timeout=900)
                text = (proc.stdout + proc.stderr).decode("utf-8", "replace")
                self.assertTrue(
                    text.strip(),
                    f"{rel}: запущенный ПО ПУТИ прибор не напечатал ни одного "
                    "байта — ни охвата, ни вердикта читатель не видит")
                self.assertNotIn(
                    "ModuleNotFoundError", text,
                    f"{rel}: запуск ПО ПУТИ не поднимает пакет репозитория — "
                    "`sys.path[0]` это каталог файла, и `cd` в корень на него "
                    f"не влияет. Вывод:\n{text[:800]}")
                self.assertTrue(
                    self.axis._declares_together(text, roots),
                    f"{rel}: охват {roots_name}={roots} при запуске ПО ПУТИ "
                    f"НЕ НАЗВАН. Вывод:\n{text[:1200]}")


class TheMeasuredBranchNamesItTooNotOnlyTheRefusal(unittest.TestCase):
    """Ветка ОТЧЁТА — отдельная сцена, и её отсутствие ИЗМЕРЕНО мутацией.

    Сцены выше дают `sandbox_data_dir_callers` ОДНОРАЗОВОЕ дерево, и он уходит в
    ветку «НЕ ИЗМЕРЕНО» (каталогов поверхности там нет). Мутационный прогон
    #1331 это и показал: мутация «снять охват из `render()`» ВЫЖИЛА — ни одна
    сцена не вела прибор по ветке ОТЧЁТА. Выжившую мутацию записывают и
    закрывают СЦЕНОЙ, а не правкой спецификации (урок #1202/#1217).

    Цена названа: прибор на настоящем дереве идёт ~50 с, он только ЧИТАЕТ
    (ни артефактов, ни `data/`), поэтому сцена работает в дереве прогона как
    есть.
    """

    PATH = "scripts/sandbox_data_dir_callers.py"

    @classmethod
    def setUpClass(cls) -> None:
        if not AXIS_TOOL.is_file():
            raise AssertionError(f"НЕ ИЗМЕРЕНО: прибора класса нет: {AXIS_TOOL}")
        cls.axis = _axis()

    def test_the_report_branch_names_the_coverage(self) -> None:
        import subprocess

        roots = _roots(self.PATH, "PY_DIRS")
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        env["SPA_ENV"] = "ci"
        proc = subprocess.run(
            [sys.executable, str(REPO / self.PATH), "--repo-root", str(REPO)],
            cwd=str(REPO), env=env, capture_output=True, timeout=900)
        text = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        self.assertNotIn("НЕ ИЗМЕРЕНО", text.splitlines()[0] if text.splitlines() else "",
                         "сцена ушла в ветку отказа — она проверяет ДРУГУЮ ветку, "
                         f"и мутация в `render()` выжила бы:\n{text[:600]}")
        self.assertTrue(
            self.axis._declares_together(text, roots),
            f"охват PY_DIRS={roots} на ветке ОТЧЁТА НЕ НАЗВАН:\n{text[:1200]}")


class InnerRefusalReachesTheReaderWithAReason(unittest.TestCase):
    """Отказ переписи ADR-998 доезжает до читателя ПРИЧИНОЙ, а не трассировкой.

    Найдено сценой выше (цикл #1331): `sandbox_data_dir_callers` ввозит перепись
    ADR-998 `spec_from_file_location`, поэтому её `NotMeasured` — ДРУГОЙ объект
    того же имени, и `except NotMeasured` не ловил его НИКОГДА. Отказ был
    ГРОМКИМ (трассировка, ненулевой код), то есть fail-OPEN не было, — но третий
    исход инв. #17 с НАЗВАННОЙ причиной не доезжал ни разу.

    Контроль в ОБЕ стороны: знакомый отказ ⇒ код 2 и причина в выводе ·
    НЕЗНАКОМОЕ исключение ⇒ летит дальше (глушить поломку запрещено).
    """

    PATH = "scripts/sandbox_data_dir_callers.py"

    def _module(self):
        name = "_probe_inner_refusal_callers"
        spec = importlib.util.spec_from_file_location(name, str(REPO / self.PATH))
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_a_refusal_of_the_inner_census_is_named_not_traced(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spa_cov_inner_") as tmp:
            text = _run_main(self.PATH, "main", ["--repo-root", tmp])
        self.assertIn("НЕ ИЗМЕРЕНО", text,
                      "отказ переписи ADR-998 не доехал до читателя названной "
                      f"причиной. Вывод:\n{text[:800]}")
        self.assertNotIn("Traceback", text,
                         "читатель получил ТРАССИРОВКУ вместо третьего исхода "
                         "инв. #17 с названной причиной")

    def test_an_unknown_failure_is_not_swallowed(self) -> None:
        """Обратная половина: чужое исключение обязано лететь дальше."""
        mod = self._module()

        class Boom(RuntimeError):
            pass

        class FakeInner:
            NotMeasured = mod.NotMeasured

            @staticmethod
            def measure(_repo):
                raise Boom("незнакомая поломка")

        original = mod.load_census_module
        mod.load_census_module = lambda: FakeInner  # noqa: E731
        try:
            with self.assertRaises(Boom):
                mod.measure(REPO)
        finally:
            mod.load_census_module = original


class AMissingAxisDoorRefusesLOUDLY(unittest.TestCase):
    """Претензия «прибора нет ⇒ ГРОМКИЙ отказ, не скип» ПРОВЕРЯЕТСЯ (ADR-1180).

    Мутант M13 первого прохода #1331 («снять проверку двери `_declares_together`»)
    ВЫЖИЛ: в здоровом дереве ветка не берётся, и утверждение о ней было словом.
    Сцена подменяет загрузчик оси заглушкой БЕЗ двери и требует
    `AssertionError` — не `SkipTest`: «не измерено», неотличимое от «прошло», и
    есть предмет инв. #17 (урок #465). `pytest.skip` поднимает потомка
    `BaseException`, поэтому тип исхода проверяется ЯВНО.
    """

    def test_a_stub_without_the_door_is_an_assertion_not_a_skip(self) -> None:
        module = sys.modules[__name__]
        original = module._axis
        module._axis = lambda: object()  # ось без двери `_declares_together`
        try:
            with self.assertRaises(AssertionError) as caught:
                CoverageIsNamedInTheOutput.setUpClass()
            self.assertIn("НЕ ИЗМЕРЕНО", str(caught.exception))
        except unittest.SkipTest:  # pragma: no cover — ровно то, что запрещено
            self.fail("отсутствие двери оси дало СКИП — «не измерено» стало "
                      "неотличимо от «прошло» (инв. #17)")
        finally:
            module._axis = original


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
