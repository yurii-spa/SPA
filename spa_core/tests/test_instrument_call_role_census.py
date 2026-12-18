"""Батарея прибора `scripts/instrument_call_role_census.py` (ADR-1296).

# LLM_FORBIDDEN

Прибор называет население ВТОРОГО САЙТА класса «путь-данное читается как
путь-инструмент»: роль ОДНОГО ЗОВА внутри уже привязанной батареи. Первая дверь
класса (ADR-1295) судит ПРИВЯЗКУ батареи и стои́т РАНЬШЕ.

Каждая сцена ниже — положительный контроль одного звена, и у звеньев, где
ошибиться можно в ОБЕ стороны, предъявлены ОБЕ половины: зов подпроцессом по
пути по-прежнему засчитывается, утверждение о пути — нет, а строитель пути
остаётся ТРЕТЬИМ исходом и привязку НЕ СНИМАЕТ.

Литеральных дат в файле нет ни одной: о свежести прибор не судит, и дверей к
календарю у него нет по построению.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

_TOOL_REL = "scripts/instrument_call_role_census.py"
_DOOR_REL = "spa_core/monitoring/known_member_probe_census.py"
_TOOL = _REPO / _TOOL_REL

#: Прибор сцены — ровно та форма, которую ищет перепись поверхности: печатает
#: вердикт о НАСЕЛЕНИИ класса и объявляет два ярлыка исхода.
_SUBJECT_REL = "scripts/thing_census.py"
_SUBJECT_SRC = (
    '"""Перепись класса сцены."""\n'
    'FOUND = "found"\n'
    'MISSING = "missing"\n\n\n'
    'def measure(root, subjects=()):\n'
    '    return {"population": 0}\n'
)


def _load_tool():
    spec = importlib.util.spec_from_file_location("spa_icrc_under_test", _TOOL)
    mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
    sys.modules["spa_icrc_under_test"] = mod
    spec.loader.exec_module(mod)                         # type: ignore[union-attr]
    return mod


def _scene(tmp: str, battery_source: str,
           *, with_door: bool = True) -> pathlib.Path:
    """Одноразовое дерево: прибор сцены, одна батарея и НАСТОЯЩАЯ дверь роли.

    Дверь копируется из живого дерева, а не переписывается: прибор обязан
    мерить ТУ дверь, которую чинили, и своя копия разбора в сцене означала бы,
    что батарея подтверждает саму себя.
    """
    root = pathlib.Path(tmp)
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / _SUBJECT_REL).write_text(_SUBJECT_SRC, encoding="utf-8")
    (root / "spa_core" / "tests").mkdir(parents=True, exist_ok=True)
    (root / "spa_core" / "tests" / "test_thing_census.py").write_text(
        battery_source, encoding="utf-8")
    if with_door:
        (root / "spa_core" / "monitoring").mkdir(parents=True, exist_ok=True)
        shutil.copy2(_REPO / _DOOR_REL, root / _DOOR_REL)
    return root


#: Батарея, УЖЕ ПРИВЯЗАННАЯ честным зовом и ВДОБАВОК упоминающая путь.
#:
#: Привязка здесь не украшение, а ЗАМЕР границы между двумя дверями: батарею,
#: чья единственная ссылка на прибор есть упоминание, ПЕРВАЯ дверь (ADR-1295)
#: отвязывает РАНЬШЕ, и второго сайта у неё не возникает вовсе. Второй сайт
#: живёт ровно внутри УЖЕ ПРИВЯЗАННОЙ батареи — ради этого случая ADR-1296 и
#: написан. Сцена без привязки мерила бы ПЕРВУЮ дверь под видом второй.
_MENTION_BATTERY = (
    'import subprocess, sys, unittest\n\n\n'
    'class Scene(unittest.TestCase):\n'
    '    def test_it_runs(self):\n'
    '        subprocess.run([sys.executable, "scripts/thing_census.py"])\n\n'
    '    def test_the_listing_names_it(self):\n'
    '        rows = {}\n'
    '        self.assertIn("scripts/thing_census.py", rows)\n'
)
#: Батарея, дающая ОБА конца вилки сразу: упоминание (предмет) И строитель
#: пути (третий исход, верх вилки). Нужна там, где мера различает КОНЦЫ вилки,
#: а не только её наличие.
_FORKED_BATTERY = (
    'import os, subprocess, sys, unittest\n\n\n'
    'class Scene(unittest.TestCase):\n'
    '    def test_it_runs(self):\n'
    '        subprocess.run([sys.executable, "scripts/thing_census.py"])\n\n'
    '    def test_the_listing_names_it(self):\n'
    '        rows = {}\n'
    '        self.assertIn("scripts/thing_census.py", rows)\n\n'
    '    def test_it_builds_a_path(self):\n'
    '        os.path.join("x", "scripts/thing_census.py")\n'
)
_TOOL_BATTERY = (
    'import subprocess, sys\n\n\n'
    'def test_it_runs():\n'
    '    subprocess.run([sys.executable, "scripts/thing_census.py"])\n'
)


class TheProberNamesThePopulationOfTheSecondSite(unittest.TestCase):
    """Предмет и ВИЛКА, а не одно число."""

    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_a_mention_only_call_is_the_subject(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _MENTION_BATTERY)
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
        self.assertEqual(got["subject_count"], 1, got["rows"])
        self.assertEqual(got["roles"][self.tool.load_door(_REPO).ROLE_MENTION], 1)

    def test_an_honest_runner_call_is_not_the_subject(self):
        """ОБРАТНАЯ половина: честный зов предметом не становится."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _TOOL_BATTERY)
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
        self.assertEqual(got["subject_count"], 0, got["rows"])

    def test_a_path_builder_holds_the_top_of_the_fork_not_the_subject(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp,
                          'import os\n\n\n'
                          'def test_builds():\n'
                          '    os.path.join("x", "scripts/thing_census.py")\n')
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
        self.assertEqual(got["subject_count"], 0, got["rows"])
        self.assertGreater(got["fork_top"], got["subject_count"])

    def test_the_fork_is_never_collapsed_into_one_number(self):
        """⚠️ Сцена ОБЯЗАНА нести и упоминание, и неразобранную позицию сразу.

        Первая редакция брала `_MENTION_BATTERY`, где `role_unread` = 0, —
        мутация `fork_top = mention` там НИЧЕГО не меняла и ПЕРЕЖИЛА сцену
        (мутация M15 цикла #1477). Это была ДЫРА СЦЕНЫ, а не дефект кода:
        вилка, у которой концы совпали, не различает схлопнутую вилку.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _FORKED_BATTERY)
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
            names = got["role_names"]
        self.assertGreater(got["roles"][names["mention"]], 0, got["rows"])
        self.assertGreater(got["roles"][names["unread"]], 0, got["rows"])
        self.assertEqual(got["fork_top"],
                         got["roles"][names["mention"]]
                         + got["roles"][names["unread"]], got["rows"])
        self.assertGreater(got["fork_top"], got["subject_count"], got["rows"])
        text = self.tool.format_report(got)
        self.assertIn("ВИЛКА населения", text)
        self.assertIn(f"{got['subject_count']} … {got['fork_top']}", text)

    def test_the_head_of_the_call_is_not_counted_as_this_site(self):
        """Зов, который прибор называет ГОЛОВОЙ, к этому сайту не относится:
        True даёт имя, а не ветка пути."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp,
                          'from scripts import thing_census\n\n\n'
                          'def test_calls():\n'
                          '    thing_census.measure("scripts/thing_census.py")\n')
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
        self.assertEqual(got["calls"], 0, got["rows"])


class TheFirstDoorAlreadyCoversTheMentionOnlyBattery(unittest.TestCase):
    """ЗАМЕР границы: где кончается ПЕРВАЯ дверь и начинается вторая.

    Батарею, чья ЕДИНСТВЕННАЯ ссылка на прибор есть упоминание, `batteries_of`
    (ADR-1295) отвязывает РАНЬШЕ — второй сайт у неё не возникает ни одним
    зовом. Это не дыра прибора, а измеренное разделение труда, и сцена держит
    его явно: редакция, померившая ПЕРВУЮ дверь под видом второй, отвечала бы
    на чужой вопрос и объявила бы класс закрытым дважды.
    """

    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_a_mention_only_battery_never_reaches_the_second_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp,
                          'import unittest\n\n\n'
                          'class Scene(unittest.TestCase):\n'
                          '    def test_the_listing_names_it(self):\n'
                          '        rows = {}\n'
                          '        self.assertIn("scripts/thing_census.py", rows)\n')
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
        self.assertEqual(got["bound_pairs"], 0, got["rows"])
        self.assertEqual(got["calls"], 0, got["rows"])

    def test_the_same_mention_inside_a_bound_battery_is_the_subject(self):
        """ОБРАТНАЯ половина той же границы: ТОТ ЖЕ зов-упоминание, но батарея
        привязана честным зовом — и предмет появляется."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _MENTION_BATTERY)
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
        self.assertGreater(got["bound_pairs"], 0, got["rows"])
        self.assertGreater(got["subject_count"], 0, got["rows"])


class TheThirdOutcomeIsNeverPrintedAsClean(unittest.TestCase):
    """НЕ ИЗМЕРЕНО — самостоятельный исход с НАЗВАННОЙ причиной (инв. #17)."""

    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_a_tree_without_the_role_door_is_unmeasured(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _MENTION_BATTERY, with_door=False)
            with self.assertRaises(self.tool.Unmeasured) as caught:
                self.tool.measure(root, subjects=[_SUBJECT_REL])
        self.assertIn("двери разбора нет", str(caught.exception))

    def test_an_empty_subject_list_is_refused_not_answered_with_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _MENTION_BATTERY)
            with self.assertRaises(self.tool.Unmeasured) as caught:
                self.tool.measure(root, subjects=[])
        self.assertIn("ПУСТ", str(caught.exception))

    def test_an_unparsable_battery_is_named_not_silently_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp,
                          'from scripts import thing_census\n'
                          'def test_x(:\n')
            try:
                got = self.tool.measure(root, subjects=[_SUBJECT_REL])
            except self.tool.Unmeasured as exc:
                self.assertIn("НЕ ПРОЧИТАН", str(exc).upper())
                return
            text = self.tool.format_report(got)
            self.assertIn("НЕ ИЗМЕРЕНО", text)

    def test_a_measured_zero_says_it_is_a_measurement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, 'def test_nothing():\n    pass\n')
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
            text = self.tool.format_report(got)
        self.assertEqual(got["calls"], 0)
        self.assertIn("ЗАМЕР нуля", text)

    def test_a_missing_named_tree_exits_with_the_third_code(self):
        self.assertEqual(
            self.tool.main(["--repo-root", "/nonexistent/tree/of/cycle/1477"]), 2)


class TheProberAsksTheNamedTreeNotItsOwn(unittest.TestCase):
    """ADR-796: дверь ввозится ИЗ НАЗВАННОГО дерева, а выбор ПЕЧАТАЕТСЯ."""

    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_the_door_comes_from_the_named_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _MENTION_BATTERY)
            door = self.tool.load_door(root)
        self.assertEqual(pathlib.Path(door.__file__).resolve(),
                         (root / _DOOR_REL).resolve())

    def test_the_default_tree_choice_is_printed(self):
        proc = subprocess.run(
            [sys.executable, str(_TOOL), "--repo-root", "/nonexistent/c1477"],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("НАЗВАНО входом", proc.stdout)

    def test_the_exit_codes_are_the_three_declared_ones(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _MENTION_BATTERY)
            subject = self.tool.main(["--repo-root", str(root),
                                      "--subjects", _SUBJECT_REL])
            clean_root = _scene(tempfile.mkdtemp(dir=tmp),
                                'def test_nothing():\n    pass\n')
            clean = self.tool.main(["--repo-root", str(clean_root),
                                    "--subjects", _SUBJECT_REL])
        self.assertEqual((subject, clean), (1, 0))

    def test_the_json_shape_carries_both_ends_of_the_fork(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, _MENTION_BATTERY)
            got = self.tool.measure(root, subjects=[_SUBJECT_REL])
        doc = json.loads(json.dumps(got, ensure_ascii=False))
        for key in ("subject_count", "fork_top", "roles", "rows", "addressees",
                    "unparsed_batteries", "bound_pairs"):
            self.assertIn(key, doc)


if __name__ == "__main__":
    unittest.main()
