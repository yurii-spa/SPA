"""Батарея прибора `spa_core/monitoring/known_member_probe_census.py` (ADR-1041).

# LLM_FORBIDDEN

Заказ **G1029 п. 2** требует от ЛЮБОГО замера класса предъявить известного
члена ДО печати населения. Эта батарея устроена по тому же правилу и на двух
уровнях сразу:

* сцены ниже — положительные контроли КАЖДОГО звена формы, и каждая сцена
  воспроизводит ту причину, по которой первая редакция прибора ТЕРЯЛА
  известного члена (помощник сцены · умолчание корня у прибора · область
  видимости имени `root` · одноразовость через помощника · ось известных
  членов, названная самим прибором);
* `TheLiveTreeIsMeasuredAndKnownMembersAreShown` зовёт прибор о ЖИВОМ дереве и
  предъявляет ему известных членов по ОБЕ стороны — то есть сам прибор
  перестаёт быть членом класса, который мерит, не умолчанием, а пробой.

Литеральных дат в файле нет ни одной: о свежести прибор не судит, и дверей к
календарю у него нет по построению.
"""
from __future__ import annotations

import ast
import json
import pathlib
import sys
import tempfile
import textwrap
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from spa_core.monitoring import known_member_probe_census as km  # noqa: E402

_SUBJECT = "spa_core/monitoring/thing_census.py"
_BATTERY = "spa_core/tests/test_thing_census.py"

#: Прибор сцены: объявляет два ярлыка исхода и читает AST — ровно форма
#: поверхности `_population_verdict_surface`. Корень приходит аргументом.
_INSTRUMENT = '''
import ast
GOOD = "good"
BAD = "bad"

def measure(root):
    population = []
    return {"population": population, "declared_outside_form": []}
'''

#: Тот же прибор, но корень у него ПО УМОЛЧАНИЮ живой.
_INSTRUMENT_LIVE_DEFAULT = '''
import ast
import pathlib
GOOD = "good"
BAD = "bad"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

def scan_repo(root=None):
    root = root or REPO_ROOT
    population = []
    return {"population": population}
'''


def _scene(tmp: str, battery_body: str, *, instrument: str = _INSTRUMENT,
           subject: str = _SUBJECT, battery: str = _BATTERY) -> pathlib.Path:
    """Одноразовое дерево: прибор + его батарея. Ничего живого не трогает."""
    root = pathlib.Path(tmp)
    for rel, body in ((subject, instrument), (battery, battery_body)):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(body).lstrip("\n"), encoding="utf-8")
    return root


def _outcome(root: pathlib.Path, subject: str = _SUBJECT) -> km.Row:
    census = km.measure(root, [subject])
    return census.rows[0]


# ─────────────────────────── форма пробы, звено за звеном ────────────────────


class TheProbeFormIsMeasuredLinkByLink(unittest.TestCase):
    """Каждый тест — ОДНО звено формы, и порванное звено обязано краснеть."""

    def test_a_live_call_naming_a_member_is_a_probe(self):
        body = '''
        import pathlib
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_a_known_member_is_found():
            doc = tc.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)
            self.assertEqual(row.probes[0].item_form, km.ITEM_PATH)
            self.assertEqual(row.probes[0].item, "spa_core/monitoring/watcher.py")

    def test_a_disposable_scene_is_not_a_probe(self):
        """Сцена в одноразовом каталоге проверяет ФОРМУ автора и опровергнуть
        её не способна — именно поэтому она пробой не считается."""
        body = '''
        import tempfile
        from spa_core.monitoring import thing_census as tc

        def test_a_planted_member_is_found():
            with tempfile.TemporaryDirectory() as tmp:
                doc = tc.measure(tmp)
                assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.NO_PROBE, row)
            self.assertEqual(row.rod, km.BATTERY_WITHOUT_PROBE)

    def test_a_disposable_root_built_by_a_helper_is_still_disposable(self):
        """Одноразовость через ОДИН хоп: `tmp = _tree(...)` слова `tempfile`
        не содержит, и без вопроса о помощнике зов объявлялся живым."""
        body = '''
        import tempfile
        from spa_core.monitoring import thing_census as tc

        def _tree(files):
            box = tempfile.mkdtemp()
            return box

        def test_a_planted_member_is_found():
            tmp = _tree({"pkg/x.py": ""})
            doc = tc.measure(tmp)
            assert "pkg/neighbour.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_live_call_hidden_in_a_helper_is_still_a_probe(self):
        """Сцену и зов строит ПОМОЩНИК — так терялся известный член
        `scripts/forbidden_reach_census.py`."""
        body = '''
        import pathlib
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def _live():
            return tc.measure(_ROOT)

        def test_a_known_member_is_found():
            doc = _live()
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(_outcome(_scene(tmp, body)).outcome, km.HAS_PROBE)

    def test_a_no_argument_call_counts_only_when_the_default_is_read(self):
        """`doors.scan_repo()` без аргументов: умолчание ЧИТАЕТСЯ у прибора.

        Обе стороны в одном тесте — иначе «считается» неотличимо от
        «считается всегда», и подстановка за прибор прошла бы незаметно.
        """
        body = '''
        from spa_core.monitoring import thing_census as tc

        def test_a_known_member_is_found():
            doc = tc.scan_repo()
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body, instrument=_INSTRUMENT_LIVE_DEFAULT))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)
        body_no_default = body.replace("tc.scan_repo()", "tc.measure()")
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body_no_default))
            self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_prose_literal_is_not_the_name_of_a_member(self):
        """`assertIn("НЕ ИЗМЕРЕНО", doc["reason"])` — проба о СТАТУСЕ."""
        body = '''
        import pathlib
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_the_reason_is_named():
            doc = tc.measure(_ROOT)
            assert "НЕ ИЗМЕРЕНО" in doc["reason"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(_outcome(_scene(tmp, body)).outcome, km.NO_PROBE)

    def test_a_member_taken_from_the_answer_is_not_a_known_member(self):
        """Сверять ответ прибора с его же ответом — известный класс (ADR-913)."""
        body = '''
        import pathlib
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_the_first_row_is_in_the_population():
            doc = tc.measure(_ROOT)
            first = doc["population"][0]
            assert first in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(_outcome(_scene(tmp, body)).outcome, km.NO_PROBE)

    def test_an_axis_of_known_members_named_by_the_instrument_is_a_probe(self):
        """Сильнейшая форма: перечень известных членов у ИСТОЧНИКА, и батарея
        утверждает о нём (`assertEqual([], census.declared_outside_form)`).
        Без этой формы терялся `_population_verdict_surface`."""
        body = '''
        import pathlib
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_no_declared_member_fell_outside_the_form():
            doc = tc.measure(_ROOT)
            assert [] == doc["declared_outside_form"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)
            self.assertEqual(row.probes[0].item_form, km.ITEM_DECLARED_SLOT)

    def test_a_sibling_test_cannot_poison_the_root_of_this_one(self):
        """Имя `root` живое ЗДЕСЬ и одноразовое У СОСЕДА. Пока множества
        считались по всему файлу, сосед отравлял живого — и форма теряла
        известного члена."""
        body = '''
        import pathlib
        import tempfile
        from spa_core.monitoring import thing_census as tc

        def test_a_disposable_neighbour():
            with tempfile.TemporaryDirectory() as box:
                root = box
                tc.measure(root)

        def test_a_known_member_is_found():
            root = pathlib.Path(__file__).resolve().parents[2]
            doc = tc.measure(root)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)
            self.assertEqual(row.probes[0].test, "test_a_known_member_is_found")


# ───────────────── подготовка класса — живой зов, а не его отсутствие ────────


class APreparationOfTheClassIsALiveCallToo(unittest.TestCase):
    """Зов в `setUpClass` — ТАКОЙ ЖЕ живой зов (G1044 п. 1, ADR-1057).

    Контроль обязателен в ОБЕ стороны, и обе здесь: сцена, где зов стои́т в
    подготовке и проба находится, и ЧЕТЫРЕ сцены, где подготовка есть, а пробы
    по-прежнему нет. Без второй половины правка была бы не снятием ложного
    отрицательного ответа, а ослаблением формы.

    Почему вопрос вообще возник: прежняя форма искала живой зов ТОЛЬКО среди
    функций с префиксом `test_`, поэтому каждый несущий пробу тест был обязан
    сделать СВОЙ зов. Цена замерена ADR-1056 — три зова вместо одного, 541.4 с
    против 181.2 с при пороге `pytest-timeout` 180 с НА ТЕСТ, то есть форма
    сама производила род обморока по стенным часам.
    """

    def test_a_live_call_in_setUpClass_is_a_probe(self):
        body = '''
        import pathlib
        import unittest
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        class TheLiveTree(unittest.TestCase):

            @classmethod
            def setUpClass(cls):
                cls.doc = tc.measure(_ROOT)

            def test_a_known_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)
            self.assertEqual(row.probes[0].test, "test_a_known_member_is_found")
            self.assertEqual(row.probes[0].item_form, km.ITEM_PATH)

    def test_a_live_call_in_setUp_is_a_probe(self):
        """`setUp` — та же гарантия харнесса, только на каждый тест."""
        body = '''
        import pathlib
        import unittest
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        class TheLiveTree(unittest.TestCase):

            def setUp(self):
                self.doc = tc.measure(_ROOT)

            def test_a_known_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_a_disposable_scene_built_in_setUpClass_is_still_not_a_probe(self):
        """Одноразовость корня через подготовку не теряется: иначе правка
        объявила бы пробой сцену в tempfile-каталоге, то есть СЛОМАЛА бы
        несущее условие формы."""
        body = '''
        import pathlib
        import tempfile
        import unittest
        from spa_core.monitoring import thing_census as tc

        class TheDisposableTree(unittest.TestCase):

            @classmethod
            def setUpClass(cls):
                cls.root = pathlib.Path(tempfile.mkdtemp())
                cls.doc = tc.measure(cls.root)

            def test_a_planted_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_preparation_the_harness_does_not_guarantee_is_not_a_probe(self):
        """Перечень подготовок ЗАКРЫТ (`km.FIXTURE_METHODS`). Метод с любым
        другим именем харнесс не зовёт, и считать его подготовкой значило бы
        объявить пробой зов, который может не состояться вовсе."""
        body = '''
        import pathlib
        import unittest
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        class TheLiveTree(unittest.TestCase):

            @classmethod
            def prepare(cls):
                cls.doc = tc.measure(_ROOT)

            def test_a_known_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_local_name_of_the_preparation_is_not_visible_to_the_test(self):
        """Вывозятся ТОЛЬКО атрибуты: локальная переменная подготовки телу теста
        не видна, и привязкой она не является.

        **Две формы обращения, и РАЗЛИЧАЮЩАЯ здесь вторая.** Первая редакция
        сцены предъявляла тесту `self.doc` — и мутация «вывозить все имена, а не
        только атрибуты» её ПЕРЕЖИЛА: засев `{'doc'}` с именем `self.doc` не
        пересекается, ответ `no_probe` выходил по другой причине. Поэтому ниже
        проверяются ОБА обращения, и второе ссылается на локальное имя
        подготовки ДОСЛОВНО. Сцена не исполняется — её только разбирают, —
        поэтому `NameError`, которым такой код кончился бы в прогоне, вопроса о
        форме не меняет: предмет в том, считает ли прибор это привязкой.
        """
        shapes = {
            "атрибут": 'self.doc["population"]',
            "локальное имя подготовки": 'doc["population"]',
        }
        for shape, read in shapes.items():
            body = '''
            import pathlib
            import unittest
            from spa_core.monitoring import thing_census as tc

            _ROOT = pathlib.Path(__file__).resolve().parents[2]

            class TheLiveTree(unittest.TestCase):

                @classmethod
                def setUpClass(cls):
                    doc = tc.measure(_ROOT)

                def test_a_known_member_is_found(self):
                    self.assertIn("spa_core/monitoring/watcher.py",
                                  %s)
            ''' % read
            with self.subTest(shape=shape), tempfile.TemporaryDirectory() as tmp:
                row = _outcome(_scene(tmp, body))
                self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_sibling_class_does_not_inherit_the_preparation_of_another(self):
        """Гарантия харнесса — про тесты ТОГО ЖЕ класса. Засев, перелившийся в
        соседний класс, был бы ровно тем отравлением соседа, которое уже
        закрыто по области видимости (`scope_nodes`)."""
        body = '''
        import pathlib
        import unittest
        from spa_core.monitoring import thing_census as tc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        class TheOneWithThePreparation(unittest.TestCase):

            @classmethod
            def setUpClass(cls):
                cls.doc = tc.measure(_ROOT)

            def test_the_reason_is_named(self):
                self.assertEqual("НЕ ИЗМЕРЕНО", "НЕ ИЗМЕРЕНО")

        class TheNeighbour(unittest.TestCase):

            def test_a_known_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_disposable_bound_in_the_class_body_is_not_lost_by_the_preparation(self):
        """Одноразовость ТЕЛА КЛАССА обязана доехать до разбора подготовки.

        Сцена РАЗЛИЧАЮЩАЯ, и выбрана именно такой: у прибора здесь ЖИВОЕ
        УМОЛЧАНИЕ корня (`scan_repo(root=None)`), поэтому стоит перестать
        спрашивать об одноразовости — и зов по tempfile-каталогу объявится
        живым через умолчание. Без такой сцены мутация «не спрашивать
        одноразовость в подготовке» выживает: обычный прибор с ОБЯЗАТЕЛЬНЫМ
        аргументом корня отвечает `no_probe` и так.
        """
        body = '''
        import pathlib
        import tempfile
        import unittest
        from spa_core.monitoring import thing_census as tc

        class TheDisposableTree(unittest.TestCase):

            box = tempfile.mkdtemp()

            @classmethod
            def setUpClass(cls):
                cls.doc = tc.scan_repo(cls.box)

            def test_a_planted_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body, instrument=_INSTRUMENT_LIVE_DEFAULT))
            self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_live_root_bound_inside_the_preparation_is_still_live(self):
        """Живой корень, связанный В ТЕЛЕ подготовки, обязан быть виден.

        Сцена РАЗЛИЧАЮЩАЯ для наследования наоборот: если считать живые имена
        только по телу КЛАССА, имя `root` подготовки живым не станет, и проба
        потеряется — то есть вернётся ровно тот ложный отрицательный ответ,
        который закрывает ADR-1057, только на один уровень глубже.
        """
        body = '''
        import pathlib
        import unittest
        from spa_core.monitoring import thing_census as tc

        class TheLiveTree(unittest.TestCase):

            @classmethod
            def setUpClass(cls):
                root = pathlib.Path(__file__).resolve().parents[2]
                cls.doc = tc.measure(root)

            def test_a_known_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_a_live_root_bound_in_the_class_body_reaches_the_preparation(self):
        """Та же привязка «тело класса → атрибут», но со стороны ЖИВОГО корня.

        Контроль парный к сцене об одноразовости выше: обе стороны одной
        привязки обязаны доезжать, иначе правка чинит одну и ломает другую.
        """
        body = '''
        import pathlib
        import unittest
        from spa_core.monitoring import thing_census as tc

        class TheLiveTree(unittest.TestCase):

            root = pathlib.Path(__file__).resolve().parents[2]

            @classmethod
            def setUpClass(cls):
                cls.doc = tc.measure(cls.root)

            def test_a_known_member_is_found(self):
                self.assertIn("spa_core/monitoring/watcher.py",
                              self.doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            row = _outcome(_scene(tmp, body))
            self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_the_preparation_list_is_the_one_the_sibling_prober_reads(self):
        """ОДНО ИМЯ — ОДИН ОБЪЕКТ (урок #274): два прибора одного семейства
        закрывают дверь фикстуры с двух сторон и обязаны считать подготовкой
        ОДНО И ТО ЖЕ. Своя копия перечня у соседа означала бы два ответа под
        одним словом."""
        from spa_core.monitoring import probe_candidate_root_census as pcr
        self.assertIs(pcr.FIXTURE_METHODS, km.FIXTURE_METHODS)
        self.assertIn("setUpClass", km.FIXTURE_METHODS)
        self.assertNotIn("prepare", km.FIXTURE_METHODS)


# ─────────────────────────── двери к прибору ─────────────────────────────────


class BothDoorsToTheInstrumentAreMeasured(unittest.TestCase):

    def test_a_script_imported_by_its_bare_name_is_found(self):
        """`scripts/*.py` ввозят ГОЛЫМ именем после `sys.path.insert`; дверь,
        знавшая только точечную форму, теряла известного члена с живой
        батареей."""
        body = '''
        import pathlib
        import thing_census as census

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_a_known_member_is_found():
            doc = census.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject="scripts/thing_census.py",
                          battery="scripts/tests/test_thing_census.py")
            row = _outcome(root, subject="scripts/thing_census.py")
            self.assertEqual(row.outcome, km.HAS_PROBE, row)
            self.assertEqual(row.doors, (km.DOOR_IMPORT,))

    def test_an_instrument_named_only_by_its_path_still_has_a_battery(self):
        """CLI-прибор батарея зовёт по ПУТИ. Дверь слабее, и она НАЗВАНА."""
        body = '''
        import pathlib
        import subprocess
        import sys

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_the_tool_runs():
            tool = _ROOT / "scripts/thing_census.py"
            subprocess.run([sys.executable, str(tool)], capture_output=True)
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject="scripts/thing_census.py",
                          battery="scripts/tests/test_thing_census.py")
            row = _outcome(root, subject="scripts/thing_census.py")
            self.assertEqual(row.doors, (km.DOOR_PATH,))


# ──────────── путь-ИНСТРУМЕНТ против пути-ДАННОГО (ADR-1295) ────────────────


class APathLyingAsDatumIsNotAnInstrument(unittest.TestCase):
    """Дверь `DOOR_PATH` выдавалась по СОВПАДЕНИЮ строки, а не по позиции.

    Носитель ИЗМЕРЕН (ADR-1294): строка `subjects=["spa_core/monitoring/
    tier_data_name_leak.py"]` в ЧУЖОЙ батарее одна выдала детектору исход
    `has_probe` и вытолкнула члена из класса, который он контролировал — своя
    батарея давала ему ноль проб, чужое упоминание одну.

    У каждого звена ОБЕ половины: звено, читающее упоминание инструментом,
    ЗАНИЖАЕТ класс `no_probe` (ошибка в ОПАСНУЮ сторону — верхняя граница
    меньше истины); звено, читающее честный зов упоминанием, сломало бы верный
    путь и ЗАВЫСИЛО бы класс. Обе стороны предъявлены сценами.
    """

    def _role(self, source: str, subject: str = "scripts/thing_census.py") -> str:
        paths = (subject, pathlib.PurePath(subject).name)
        return km.battery_path_role(ast.parse(textwrap.dedent(source)), paths)[0]

    # ── половина ПЕРВАЯ: честный зов по-прежнему засчитывается ──────────────

    def test_argv_of_a_subprocess_is_a_tool(self):
        self.assertEqual(self._role(
            'import subprocess, sys\n'
            'subprocess.run([sys.executable, "scripts/thing_census.py"])\n'
        ), km.ROLE_TOOL)

    def test_a_name_holding_the_path_and_reaching_a_runner_is_a_tool(self):
        """Путь, привязанный к ИМЕНИ, и имя, дошедшее до бегуна. Контейнер
        между ними есть (`argv` — список), и он роли не меняет."""
        self.assertEqual(self._role(
            'import subprocess, sys\n'
            'TOOL = "scripts/thing_census.py"\n'
            'subprocess.run([sys.executable, TOOL], capture_output=True)\n'
        ), km.ROLE_TOOL)

    def test_the_location_argument_of_a_loader_is_a_tool(self):
        self.assertEqual(self._role(
            'import importlib.util, pathlib\n'
            'root = pathlib.Path(".")\n'
            'importlib.util.spec_from_file_location("t", root / "thing_census.py")\n'
        ), km.ROLE_TOOL)

    def test_a_battery_that_both_mentions_and_runs_the_tool_keeps_its_binding(self):
        """ОБРАТНАЯ половина звена «хоть одно вхождение — инструмент»:
        батарея, которая прибор и зовёт, и упоминает, прибор всё-таки ЗОВЁТ."""
        self.assertEqual(self._role(
            'import subprocess, sys\n'
            'def test_a():\n'
            '    assert "scripts/thing_census.py" in listing\n'
            'def test_b():\n'
            '    subprocess.run([sys.executable, "scripts/thing_census.py"])\n'
        ), km.ROLE_TOOL)

    # ── половина ВТОРАЯ: упоминание инструментом не является ────────────────

    def test_an_element_of_a_collection_passed_as_an_argument_is_a_mention(self):
        """ДОСЛОВНАЯ форма измеренного носителя (ADR-1294)."""
        self.assertEqual(self._role(
            'import upfc\n'
            'upfc.measure(".", subjects=["scripts/thing_census.py"])\n'
        ), km.ROLE_MENTION)

    def test_an_argument_of_an_assertion_is_a_mention(self):
        self.assertEqual(self._role(
            'def test_a(self):\n'
            '    self.assertIn("scripts/thing_census.py", rows)\n'
        ), km.ROLE_MENTION)

    def test_a_subscript_key_is_a_mention(self):
        self.assertEqual(self._role(
            'def test_a():\n'
            '    assert rows["scripts/thing_census.py"]["genus"] != "x"\n'
        ), km.ROLE_MENTION)

    def test_a_name_bound_to_a_container_is_a_mention(self):
        """КОНТЕЙНЕР ПРИВЯЗКОЙ НЕ ЯВЛЯЕТСЯ — то же правило, что у сторожа
        претензии `injected-clock`: имя держит СПИСОК, а не путь."""
        self.assertEqual(self._role(
            'rep = {}\n'
            'rep["rows"] = [{"rel": "scripts/thing_census.py"}]\n'
        ), km.ROLE_MENTION)

    def test_a_name_going_only_into_an_assertion_is_a_mention(self):
        self.assertEqual(self._role(
            'import os\n'
            'def test_a(self):\n'
            '    path = os.path.join(_REPO, "scripts", "thing_census.py")\n'
            '    self.assertTrue(path in listing)\n'
        ), km.ROLE_MENTION)

    # ── исход ТРЕТИЙ: позиция не разобрана, и привязку это НЕ СНИМАЕТ ───────

    def test_an_unresolved_position_is_the_third_outcome(self):
        self.assertEqual(self._role(
            'helper(something("scripts/thing_census.py"))\n'
        ), km.ROLE_UNREAD)

    def test_an_unresolved_position_keeps_the_binding(self):
        """Снять привязку по НЕРАЗОБРАННОЙ позиции значило бы выдать «не
        измерено» за «упоминание» и занизить класс в ОБРАТНУЮ сторону."""
        body = '''
        def test_a():
            helper(something("thing_census.py"))
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject="scripts/thing_census.py",
                          battery="scripts/tests/test_thing_census.py")
            roles: dict = {}
            found, unparsed = km.batteries_of(root, ["scripts/thing_census.py"],
                                              roles=roles)
            self.assertEqual(unparsed, {})
            self.assertEqual(
                found["scripts/thing_census.py"],
                {"scripts/tests/test_thing_census.py": km.DOOR_PATH})
            self.assertEqual(
                roles[("scripts/thing_census.py",
                       "scripts/tests/test_thing_census.py")][0],
                km.ROLE_UNREAD)

    # ── проводка: привязку решает роль, и роль печатается ───────────────────

    def test_a_mention_only_battery_grants_no_binding(self):
        body = '''
        import upfc

        def test_a():
            upfc.measure(".", subjects=["scripts/thing_census.py"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject="scripts/thing_census.py",
                          battery="scripts/tests/test_thing_census.py")
            roles: dict = {}
            found, unparsed = km.batteries_of(root, ["scripts/thing_census.py"],
                                              roles=roles)
            self.assertEqual(unparsed, {})
            self.assertEqual(found["scripts/thing_census.py"], {})
            role, why = roles[("scripts/thing_census.py",
                               "scripts/tests/test_thing_census.py")]
            self.assertEqual(role, km.ROLE_MENTION)
            self.assertIn("строка", why)

    def test_the_subject_of_a_mention_only_battery_falls_back_to_no_probe(self):
        """ИСХОД, а не форма: прибор, которому пробу давало ЧУЖОЕ упоминание,
        возвращается в класс."""
        body = '''
        import upfc

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_a():
            doc = upfc.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
            upfc.measure(_ROOT, subjects=["scripts/thing_census.py"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject="scripts/thing_census.py",
                          battery="scripts/tests/test_other_census.py")
            row = _outcome(root, subject="scripts/thing_census.py")
            self.assertEqual(row.outcome, km.NO_PROBE, row)
            self.assertEqual(row.rod, km.BATTERY_ABSENT, row)

    def test_the_census_names_the_role_axis_with_a_fork(self):
        """Предмет и ВИЛКА названы РАЗДЕЛЬНО: одно число вместо вилки выдало бы
        неизвестное за ноль (инв. #17)."""
        body = '''
        import upfc

        def test_a():
            upfc.measure(".", subjects=["scripts/thing_census.py"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject="scripts/thing_census.py",
                          battery="scripts/tests/test_other_census.py")
            census = km.measure(root, ["scripts/thing_census.py"])
            self.assertEqual(sorted(census.path_roles), sorted(km.PATH_ROLES))
            self.assertEqual(census.path_roles[km.ROLE_MENTION], 1)
            self.assertEqual(len(census.mention_bindings), 1)
            self.assertIn("mention_bindings", km.as_json(census))
            self.assertIn("УПОМИНАНИЕ (привязка снята) 1",
                          km.format_report(census))

    def test_the_binder_asks_the_single_role_door(self):
        """Своя копия разбора означала бы ДВА ответа на один вопрос, и батарея
        проходила бы через ту из них, чьё имя короче набрать (урок #274)."""
        tree = ast.parse((_REPO / "spa_core" / "monitoring"
                          / "known_member_probe_census.py").read_text(
                              encoding="utf-8"))
        binder = next(node for node in ast.walk(tree)
                      if isinstance(node, ast.FunctionDef)
                      and node.name == "batteries_of")
        called = {node.func.id for node in ast.walk(binder)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertIn("battery_path_role", called)

    def test_a_mention_beside_an_unresolved_position_keeps_the_binding(self):
        """РАЗЛИЧАЮЩАЯ сцена: упоминание и неразобранная позиция ВМЕСТЕ. Если
        роль батареи решать по «есть ли упоминание», а не по «ВСЕ ли упоминания»,
        привязка снялась бы по НЕИЗМЕРЕННОЙ половине."""
        self.assertEqual(self._role(
            'import upfc\n'
            'def test_a():\n'
            '    upfc.measure(".", subjects=["scripts/thing_census.py"])\n'
            'def test_b():\n'
            '    helper(something("scripts/thing_census.py"))\n'
        ), km.ROLE_UNREAD)

    def test_a_member_of_a_bare_comparison_is_a_mention(self):
        """Сравнение БЕЗ подстрочного обращения: ветка `Compare` своя, и без неё
        исход стал бы третьим там, где роль разобрана."""
        self.assertEqual(self._role(
            'def test_a():\n'
            '    assert rel == "scripts/thing_census.py"\n'
        ), km.ROLE_MENTION)

    def test_a_run_on_a_foreign_head_is_not_a_runner(self):
        """`run` — слишком частое имя, чтобы читать его бегуном вслепую: голова
        зова названа перечнем, и чужая голова инструментом не делает."""
        self.assertEqual(self._role(
            'def test_a():\n'
            '    self.harness.run("scripts/thing_census.py")\n'
        ), km.ROLE_UNREAD)

    def test_a_subscript_key_outside_an_assertion_is_a_mention(self):
        """РАЗЛИЧАЮЩАЯ сцена ветки ключа: в сцене выше ключ лежит ВНУТРИ
        `assert`, и вердикт подхватывала СЛЕДУЮЩАЯ проверка — с ДРУГОЙ
        причиной. Снаружи утверждения подхватить его нечем (урок #1473 (в))."""
        role, rows = km.battery_path_role(ast.parse(textwrap.dedent('''
            def test_a():
                x = rows["scripts/thing_census.py"]
                use(x)
        ''')), ("scripts/thing_census.py", "thing_census.py"))
        self.assertEqual(role, km.ROLE_MENTION)
        self.assertEqual(rows[0][3], "ключ подстрочного обращения")

    def test_a_name_passed_straight_to_an_assertion_is_a_mention(self):
        """РАЗЛИЧАЮЩАЯ сцена ветки «зов-утверждение» внутри `_role_of_name`: в
        сцене выше имя стои́т в `in`-сравнении, и его ловила ветка `Compare`."""
        self.assertEqual(self._role(
            'import os\n'
            'def test_a(self):\n'
            '    path = os.path.join(_REPO, "thing_census.py")\n'
            '    self.assertIn(path, listing)\n'
        ), km.ROLE_MENTION)

    def test_a_name_bound_to_a_dict_alone_is_a_mention(self):
        """РАЗЛИЧАЮЩАЯ сцена перечня контейнеров: в сцене выше словарь лежит
        ВНУТРИ списка, и урезанный до `(ast.List,)` перечень отвечал бы верно
        по соседнему контейнеру."""
        self.assertEqual(self._role(
            'rep = {"rel": "scripts/thing_census.py"}\n'
        ), km.ROLE_MENTION)

    def test_a_battery_without_the_literal_is_the_third_outcome(self):
        """Ни одного вхождения — НЕ «упоминание»: о роли отсутствующего
        литерала утверждать нечего."""
        self.assertEqual(self._role(
            'def test_a():\n'
            '    assert 1 == 1\n'
        ), km.ROLE_UNREAD)


class TheAcceptanceProbeOfTheRoleDoorHasBothHalves(unittest.TestCase):
    """Проба приёмки `the_path_door_tells_a_tool_from_a_mention` — сторож оси.

    Половина ПРЯМАЯ: на ЖИВОМ дереве, где дверь стоит, проба `satisfied`.
    Половина ОБРАТНАЯ: на дереве, где двери НЕТ, проба `not_satisfied` — и
    именно этой половины у пробы, подогнанной под ответ, не бывает.
    """

    @staticmethod
    def _probe():
        from spa_core.monitoring.card_acceptance import PROBES
        return PROBES["the_path_door_tells_a_tool_from_a_mention"]

    def test_the_probe_is_registered(self):
        from spa_core.monitoring.card_acceptance import PROBES
        self.assertIn("the_path_door_tells_a_tool_from_a_mention", PROBES)

    def test_the_live_tree_satisfies_the_probe(self):
        status, why = self._probe()(None, repo_root=str(_REPO))
        self.assertEqual(status, "satisfied", why)

    def test_a_tree_without_the_door_does_not_satisfy_the_probe(self):
        """ОБРАТНАЯ половина: детектор без двери роли обязан давать отказ с
        НАЗВАННОЙ причиной, а не «нечего мерить»."""
        source = (_REPO / "spa_core" / "monitoring"
                  / "known_member_probe_census.py").read_text(encoding="utf-8")
        stripped = source.replace("def battery_path_role(", "def _was_role_door(")
        self.assertNotEqual(stripped, source)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "spa_core" / "monitoring").mkdir(parents=True)
            (root / "spa_core" / "monitoring"
             / "known_member_probe_census.py").write_text(stripped,
                                                          encoding="utf-8")
            status, why = self._probe()(None, repo_root=str(root))
        self.assertEqual(status, "not_satisfied", why)
        self.assertIn("battery_path_role", why)

    def test_a_tree_where_a_mention_still_binds_does_not_satisfy_the_probe(self):
        """ВТОРАЯ обратная половина, и она про ПОВЕДЕНИЕ, а не про наличие
        двери: дверь на месте, но упоминание по-прежнему привязывает — проба
        обязана отказать, иначе она сторожит ИМЯ двери, а не её работу."""
        source = (_REPO / "spa_core" / "monitoring"
                  / "known_member_probe_census.py").read_text(encoding="utf-8")
        broken = source.replace("            if role == ROLE_MENTION:\n",
                                "            if False:\n")
        self.assertNotEqual(broken, source)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "spa_core" / "monitoring").mkdir(parents=True)
            (root / "spa_core" / "monitoring"
             / "known_member_probe_census.py").write_text(broken, encoding="utf-8")
            status, why = self._probe()(None, repo_root=str(root))
        self.assertEqual(status, "not_satisfied", why)
        self.assertIn("упоминанием", why)

    def test_a_tree_where_the_honest_call_lost_its_binding_does_not_satisfy(self):
        """ТРЕТЬЯ обратная половина — в ДРУГУЮ сторону: починка, снявшая
        привязку у ЧЕСТНОГО зова, тоже обязана краснить пробу."""
        source = (_REPO / "spa_core" / "monitoring"
                  / "known_member_probe_census.py").read_text(encoding="utf-8")
        broken = source.replace('    if ROLE_TOOL in roles:\n'
                                '        return ROLE_TOOL, rows\n', "")
        self.assertNotEqual(broken, source)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "spa_core" / "monitoring").mkdir(parents=True)
            (root / "spa_core" / "monitoring"
             / "known_member_probe_census.py").write_text(broken, encoding="utf-8")
            status, why = self._probe()(None, repo_root=str(root))
        self.assertEqual(status, "not_satisfied", why)

    def test_a_tree_whose_binder_keeps_its_own_copy_does_not_satisfy(self):
        """РАЗЛИЧАЮЩАЯ сцена проводки: дверь роли ЕСТЬ и работает ВЕРНО, но
        `batteries_of` зовёт СВОЮ копию. Сцена «двери нет вовсе» эту проверку
        подменяла — отказ приходил раньше, на `hasattr` (урок #1473 (в))."""
        source = (_REPO / "spa_core" / "monitoring"
                  / "known_member_probe_census.py").read_text(encoding="utf-8")
        call = "            role, _rows = battery_path_role(tree, "
        self.assertEqual(source.count(call), 1)
        aliased = source.replace(
            call, "            role, _rows = _binders_own_copy(tree, ", 1
        ).replace("def batteries_of(repo_root",
                  "_binders_own_copy = battery_path_role\n\n\n"
                  "def batteries_of(repo_root", 1)
        self.assertNotEqual(aliased, source)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "spa_core" / "monitoring").mkdir(parents=True)
            (root / "spa_core" / "monitoring"
             / "known_member_probe_census.py").write_text(aliased,
                                                           encoding="utf-8")
            status, why = self._probe()(None, repo_root=str(root))
        self.assertEqual(status, "not_satisfied", why)
        self.assertIn("не зовёт дверь роли", why)

    def test_the_probe_refuses_an_argument(self):
        status, why = self._probe()("some/file.py", repo_root=str(_REPO))
        self.assertEqual(status, "unmeasured", why)




# ───────────────────── дверь ЗАГРУЗЧИКА, звено за звеном ─────────────────────


class TheLoaderDoorIsMeasuredLinkByLink(unittest.TestCase):
    """ADR-1292: ввоз `importlib.util.spec_from_file_location`.

    Приборы `scripts/*.py` пакетом не являются, и батарея обязана ввозить их
    ПО ПУТИ. Пока дверь ввоза читала только оператор `import`, ни одно имя
    такой батареи не пятналось живым ответом, и вердикт `no_probe` о таком
    приборе был признанием «я не смотрел» под видом «пробы нет» (инв. #17):
    замер #1469 (ADR-1291) насчитал так 13 приборов класса.

    Каждый тест — ОДНО звено, и у каждого есть ОБРАТНАЯ половина: звено,
    видящее пробу там, где её нет, вернуло бы ошибку в сторону МЕНЬШЕГО
    населения — ту единственную сторону, которой этой мере ошибаться нельзя.
    """

    _SCRIPT = "scripts/thing_census.py"
    _SCRIPT_BATTERY = "scripts/tests/test_thing_census.py"

    def _row(self, body: str) -> km.Row:
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject=self._SCRIPT,
                          battery=self._SCRIPT_BATTERY)
            return _outcome(root, subject=self._SCRIPT)

    def test_a_loader_import_from_a_live_path_is_a_binding(self):
        """Прямая цепь: путь → спецификация → модуль, всё на модульном уровне."""
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _TOOL = _ROOT / "scripts" / "thing_census.py"
        _spec = importlib.util.spec_from_file_location("tc_under_test", _TOOL)
        census = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(census)

        def test_a_known_member_is_found():
            doc = census.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.HAS_PROBE, row)
        self.assertEqual(row.probes[0].item, "spa_core/monitoring/watcher.py")

    def test_a_loader_import_through_a_factory_is_a_binding(self):
        """ЖИВАЯ форма дома: `_load()` отдаёт модуль, `tc = _load()` его берёт.

        Фабрика объявлена РАНЬШЕ своего зова, поэтому засев обязан идти ДО
        НЕПОДВИЖНОЙ ТОЧКИ: за один проход имя `tc` не родилось бы.
        """
        body = '''
        import importlib.util
        import pathlib
        import sys

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _TOOL = _ROOT / "scripts" / "thing_census.py"

        def _load():
            spec = importlib.util.spec_from_file_location("tc_under_test", _TOOL)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["tc_under_test"] = mod
            spec.loader.exec_module(mod)
            return mod

        tc = _load()

        def test_a_known_member_is_found():
            doc = tc.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_a_loader_called_by_keyword_is_the_same_door(self):
        """Та же дверь, названная ИМЕНАМИ аргументов.

        Без этой сцены мутация «читать только позиционные аргументы» выжила бы:
        мутация, которой негде взять убийцу, есть ДЫРА СЦЕН, а не живучесть
        кода.
        """
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _TOOL = _ROOT / "scripts" / "thing_census.py"
        _spec = importlib.util.spec_from_file_location(
            name="tc_under_test", location=_TOOL)
        census = importlib.util.module_from_spec(spec=_spec)

        def test_a_known_member_is_found():
            doc = census.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_a_loader_import_of_a_disposable_copy_is_not_a_binding(self):
        """ОБРАТНАЯ половина: копия прибора в одноразовом каталоге — СЦЕНА.

        Сцена проверяет ту форму, которую автор держал в голове, и потому
        опровергнуть её не способна. Считать её привязкой значило бы объявить
        `has_probe` там, где живого дерева прибору не предъявляли ни разу.
        """
        body = '''
        import importlib.util
        import pathlib
        import tempfile

        def test_a_planted_member_is_found():
            with tempfile.TemporaryDirectory() as tmp:
                copy = pathlib.Path(tmp) / "scripts" / "thing_census.py"
                spec = importlib.util.spec_from_file_location("tc_copy", copy)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                doc = mod.measure(tmp)
                assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_copy_under_a_fixture_dir_called_with_a_live_root_is_not_a_probe(self):
        """РАЗЛИЧАЮЩАЯ сцена: прибор взят из КОПИИ, а зовут его о ЖИВОМ дереве.

        Соседний отсев одноразовости живёт НИЖЕ — у ЗОВА (`is_live_call`
        отказывает аргументу из `tempfile`). Эта сцена его обходит с двух
        сторон сразу: каталог назван фикстурой `tmp_path` (слова `tempfile` в
        ней нет), а корнем зова передан ЖИВОЙ `_ROOT`. Остаётся один
        отвечающий — отсев в САМОЙ двери загрузчика, и без него привязка
        пришлась бы на КОПИЮ прибора, то есть `has_probe` объявлялся бы о
        батарее, которая живого прибора не звала ни разу.

        Сцена дописана по ВЫЖИВШЕЙ мутации «живость пути не спрашивается»
        (M02): первая редакция не различала этот случай ни одной сценой, а
        сверка 18 живых субъектов дала 0 расхождений — то есть выжившая
        мутация читалась бы как эквивалентная, не будучи ею.
        """
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def test_a_planted_member_is_found(tmp_path):
            copy = tmp_path / "scripts" / "thing_census.py"
            spec = importlib.util.spec_from_file_location("tc_copy", copy)
            box = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(box)
            doc = box.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_loader_binding_without_a_live_call_is_not_a_probe(self):
        """ОБРАТНАЯ половина: привязка видна, живого зова нет НИ ОДНОГО."""
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _TOOL = _ROOT / "scripts" / "thing_census.py"
        _spec = importlib.util.spec_from_file_location("tc_under_test", _TOOL)
        census = importlib.util.module_from_spec(_spec)

        def test_the_labels_are_declared():
            assert census.GOOD != census.BAD
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_helper_returning_an_answer_is_not_a_factory(self):
        """ОБРАТНАЯ половина: `return census.measure(...)` отдаёт ОТВЕТ, не прибор.

        Замерено на живой батарее `test_known_member_list_census.py`: без
        этого различения в привязки приезжали имена ОТВЕТОВ (`gaps`, `named`,
        `why`), то есть мера ехала в сторону МЕНЬШЕГО населения.
        """
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _TOOL = _ROOT / "scripts" / "thing_census.py"
        _spec = importlib.util.spec_from_file_location("tc_under_test", _TOOL)
        _census = importlib.util.module_from_spec(_spec)

        def _answer():
            return _census.measure(_ROOT)

        def test_a_known_member_is_found():
            doc = _answer()
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject=self._SCRIPT,
                          battery=self._SCRIPT_BATTERY)
            tree = ast.parse((root / self._SCRIPT_BATTERY)
                             .read_text(encoding="utf-8"))
            mods, _ = km.battery_bindings(tree, km.subject_keys(self._SCRIPT))
        self.assertIn("_census", mods)
        self.assertNotIn("doc", mods)
        self.assertNotIn("_answer", mods)

    def test_a_loader_naming_another_instrument_is_not_this_binding(self):
        """ОБРАТНАЯ половина: загрузчик ввозит СОСЕДА, а не этот прибор."""
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _OTHER = _ROOT / "scripts" / "other_census.py"
        _spec = importlib.util.spec_from_file_location("other", _OTHER)
        other = importlib.util.module_from_spec(_spec)

        def test_a_known_member_is_found():
            doc = other.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject=self._SCRIPT,
                          battery=self._SCRIPT_BATTERY)
            tree = ast.parse((root / self._SCRIPT_BATTERY)
                             .read_text(encoding="utf-8"))
            mods, funcs = km.battery_bindings(tree, km.subject_keys(self._SCRIPT))
        self.assertEqual((mods, funcs), (set(), set()))

    def test_a_factory_taking_the_path_as_an_argument_is_a_binding(self):
        """ЖИВАЯ форма: путь назван ГОЛЫМ литералом у ЗОВА, а живым его делает
        соединение `REPO / rel` ВНУТРИ фабрики."""
        body = '''
        import importlib.util
        import pathlib

        REPO = pathlib.Path(__file__).resolve().parents[2]

        def _load(name, rel):
            path = REPO / rel
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod

        tc = _load("tc_under_test", "scripts/thing_census.py")

        def test_a_known_member_is_found():
            doc = tc.measure(REPO)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_a_factory_taking_the_path_as_a_default_is_a_binding(self):
        """ВТОРОЙ конец той же формы: внутри фабрики не соединяется ничего, а
        живым путь приходит УМОЛЧАНИЕМ параметра."""
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _TOOL = _ROOT / "scripts" / "thing_census.py"

        def _load_tool(path=_TOOL):
            spec = importlib.util.spec_from_file_location("tc", str(path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod

        tc = _load_tool()

        def test_a_known_member_is_found():
            doc = tc.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_a_factory_called_by_keyword_names_the_same_path(self):
        """Путь назван фабрике ИМЕНЕМ аргумента, а не местом.

        Без этой сцены мутация «читать у зова фабрики только позиционные
        аргументы» выжила бы: мутация, которой негде взять убийцу, есть ДЫРА
        СЦЕН.
        """
        body = '''
        import importlib.util
        import pathlib

        REPO = pathlib.Path(__file__).resolve().parents[2]

        def _load(name, rel):
            path = REPO / rel
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod

        tc = _load("tc_under_test", rel="scripts/thing_census.py")

        def test_a_known_member_is_found():
            doc = tc.measure(REPO)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.HAS_PROBE, row)

    def test_the_same_factory_loading_a_sibling_is_not_this_binding(self):
        """ОБРАТНАЯ половина: одна фабрика ввозит НЕСКОЛЬКИХ приборов.

        Связать имя фабрики с предметом «вообще» значило бы зачесть соседа за
        этот прибор — ошибка в сторону МЕНЬШЕГО населения. Вопрос задаётся
        КАЖДОМУ зову отдельно.
        """
        body = '''
        import importlib.util
        import pathlib

        REPO = pathlib.Path(__file__).resolve().parents[2]

        def _load(name, rel):
            path = REPO / rel
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod

        other = _load("other", "scripts/other_census.py")

        def test_a_known_member_is_found():
            doc = other.measure(REPO)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject=self._SCRIPT,
                          battery=self._SCRIPT_BATTERY)
            tree = ast.parse((root / self._SCRIPT_BATTERY)
                             .read_text(encoding="utf-8"))
            mods, funcs = km.battery_bindings(tree, km.subject_keys(self._SCRIPT))
        self.assertEqual((mods, funcs), (set(), set()))

    def test_a_factory_joining_a_disposable_root_is_not_a_binding(self):
        """ОБРАТНАЯ половина `joins_live`: фабрика соединяет путь с
        ОДНОРАЗОВЫМ корнем, а литерал у зова живым не является."""
        body = '''
        import importlib.util
        import pathlib
        import tempfile

        _BOX = tempfile.mkdtemp()

        def _load(name, rel):
            path = pathlib.Path(_BOX) / rel
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod

        tc = _load("tc_copy", "scripts/thing_census.py")

        def test_a_planted_member_is_found():
            doc = tc.measure(_BOX)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_a_factory_joining_a_fixture_dir_is_not_a_binding_even_live_called(self):
        """РАЗЛИЧАЮЩАЯ сцена для `joins_live`: фабрика соединяет путь с
        каталогом ФИКСТУРЫ, а зовут прибор о ЖИВОМ дереве.

        Соседняя сцена (`..._joining_a_disposable_root_...`) этот случай НЕ
        различает: там и корень соединения, и корень зова — один
        `tempfile`-каталог, поэтому отказать успевает отсев НИЖЕ, у зова. Здесь
        отвечающий один — сам `joins_live`, и без него привязка пришлась бы на
        КОПИЮ прибора под фикстурой.

        Сцена дописана по ВЫЖИВШЕЙ мутации «соединение с живым корнем
        объявляется всегда» (M13).
        """
        body = '''
        import importlib.util
        import pathlib

        _ROOT = pathlib.Path(__file__).resolve().parents[2]

        def _load(box, rel):
            path = box / rel
            spec = importlib.util.spec_from_file_location("tc_copy", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod

        def test_a_planted_member_is_found(tmp_path):
            tc = _load(tmp_path, "scripts/thing_census.py")
            doc = tc.measure(_ROOT)
            assert "spa_core/monitoring/watcher.py" in doc["population"]
        '''
        row = self._row(body)
        self.assertEqual(row.outcome, km.NO_PROBE, row)

    def test_the_factory_map_names_the_parameter_that_carries_the_path(self):
        """Параметр доходит до загрузчика и ЧЕРЕЗ локальную привязку.

        Без засева до неподвижной точки карта называла путём имя МОДУЛЯ
        (`name`), а не путь (`rel`) — замерено на живой батарее
        `test_rebuildable_declaration_census.py`.
        """
        body = '''
        import importlib.util
        import pathlib

        REPO = pathlib.Path(__file__).resolve().parents[2]

        def _load(name, rel):
            path = REPO / rel
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            return mod
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject=self._SCRIPT,
                          battery=self._SCRIPT_BATTERY)
            tree = ast.parse((root / self._SCRIPT_BATTERY)
                             .read_text(encoding="utf-8"))
            factories = km.loader_path_factories(tree, km.live_root_names(tree))
        self.assertIn("_load", factories)
        self.assertEqual(factories["_load"][0], ["rel"])
        self.assertTrue(factories["_load"][2], "соединение с живым корнем не замечено")

    def test_the_bare_self_is_never_a_binding(self):
        """`self.m = _load_tool()` отдаёт ДВА имени, и голое `self` —
        не привязка: `is_instrument_call` судит по ГОЛОВЕ точечного имени, и
        зовом прибора стал бы КАЖДЫЙ `self.assertEqual(…)`."""
        body = '''
        import importlib.util
        import pathlib
        import unittest

        _ROOT = pathlib.Path(__file__).resolve().parents[2]
        _TOOL = _ROOT / "scripts" / "thing_census.py"

        def _load_tool(path=_TOOL):
            spec = importlib.util.spec_from_file_location("tc", str(path))
            mod = importlib.util.module_from_spec(spec)
            return mod

        class T(unittest.TestCase):
            def setUp(self):
                self.m = _load_tool()

            def test_a_known_member_is_found(self):
                doc = self.m.measure(_ROOT)
                self.assertIn("spa_core/monitoring/watcher.py", doc["population"])
        '''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body, subject=self._SCRIPT,
                          battery=self._SCRIPT_BATTERY)
            tree = ast.parse((root / self._SCRIPT_BATTERY)
                             .read_text(encoding="utf-8"))
            mods, _ = km.battery_bindings(tree, km.subject_keys(self._SCRIPT))
        self.assertIn("self.m", mods)
        self.assertNotIn("self", mods)

    def test_the_path_of_the_subject_is_derived_from_its_keys(self):
        """ОДНО ИМЯ — ОДИН ОБЪЕКТ: путь выводится из ключей, не набран рядом."""
        self.assertEqual(
            km.subject_path_strs(km.subject_keys("scripts/thing_census.py")),
            frozenset({"scripts/thing_census.py", "thing_census.py"}))
        # ДОТОЧЕЧНЫЙ предмет: краткая форма приходит ТОЛЬКО от имени файла.
        # У `scripts/*` она есть и без того (ключ там уже голый), поэтому
        # проверка только на нём пропускала мутацию «не знать краткой формы» —
        # измерено выжившей мутацией M07.
        dotted = km.subject_path_strs(km.subject_keys(_SUBJECT))
        self.assertIn("spa_core/monitoring/thing_census.py", dotted)
        self.assertIn("thing_census.py", dotted)

    def test_the_live_battery_of_the_loader_class_is_now_bound(self):
        """ЖИВОЕ дерево + ИЗВЕСТНЫЙ член двери: батарея, ввозящая ЗАГРУЗЧИКОМ.

        Член назван НЕ из ответа прибора, а из карточки
        `inbox-storozh-proba-na-zhivom-dereve-ne-vidit` и вычитан руками:
        `spa_core/tests/test_known_member_list_census.py` ввозит
        `scripts/known_member_list_census.py` только загрузчиком — оператора
        `import` для него в батарее нет ни одного.
        """
        rel = "scripts/known_member_list_census.py"
        battery = "spa_core/tests/test_known_member_list_census.py"
        source = (_REPO / battery).read_text(encoding="utf-8")
        self.assertNotIn("import known_member_list_census", source)
        mods, _ = km.battery_bindings(ast.parse(source), km.subject_keys(rel))
        self.assertIn("kmlc", mods, "живая батарея известного члена не привязана")


# ─────────────────────────── три исхода различимы ────────────────────────────


class TheThreeOutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17: измерено · измерено и равно нулю · НЕ ИЗМЕРЕНО."""

    def test_an_instrument_without_any_battery_is_named_by_its_own_rod(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "spa_core/monitoring").mkdir(parents=True)
            (root / _SUBJECT).write_text(_INSTRUMENT, encoding="utf-8")
            (root / "spa_core/tests").mkdir(parents=True)
            (root / "spa_core/tests/test_other.py").write_text(
                "def test_nothing():\n    pass\n", encoding="utf-8")
            row = _outcome(root)
            self.assertEqual((row.outcome, row.rod),
                             (km.NO_PROBE, km.BATTERY_ABSENT))

    def test_an_unparsable_battery_is_unmeasured_not_absent_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, "from spa_core.monitoring import thing_census\n")
            (root / _BATTERY).write_text(
                "from spa_core.monitoring import thing_census\ndef test_x(:\n",
                encoding="utf-8")
            row = _outcome(root)
            self.assertEqual((row.outcome, row.rod),
                             (km.UNMEASURED, km.BATTERY_UNPARSED))
            self.assertIn("SyntaxError", row.reason or "")

    def test_a_missing_instrument_is_unmeasured_with_its_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, "def test_x():\n    pass\n")
            (root / _SUBJECT).unlink()
            row = _outcome(root)
            self.assertEqual((row.outcome, row.rod),
                             (km.UNMEASURED, km.SUBJECT_UNPARSED))

    def test_the_sum_of_outcomes_equals_the_population(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, "def test_x():\n    pass\n")
            census = km.measure(root, [_SUBJECT, "spa_core/monitoring/absent.py"])
            self.assertEqual(sum(census.counts[o] for o in km.OUTCOMES),
                             census.population)
            self.assertEqual(census.population, 2)

    def test_an_empty_subject_list_is_refused_not_answered_with_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, "def test_x():\n    pass\n")
            with self.assertRaises(km.Refused) as ctx:
                km.measure(root, [])
            self.assertIn("ПУСТ", str(ctx.exception))

    def test_a_tree_without_battery_dirs_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(km.Refused) as ctx:
                km.measure(pathlib.Path(tmp), [_SUBJECT])
            self.assertIn("батарей не найдено", str(ctx.exception))

    def test_a_missing_surface_tool_is_refused_not_an_empty_surface(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(km.Refused) as ctx:
                km.surface_subjects(pathlib.Path(tmp))
            self.assertIn("НЕ ПРОЧИТАНА", str(ctx.exception))

    def test_the_report_never_prints_a_zero_as_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, "def test_x():\n    pass\n")
            text = km.format_report(km.measure(root, [_SUBJECT]))
            self.assertIn("ВЕРХНЯЯ граница", text)
            self.assertIn("ADVISORY", text)


# ─────────────────────── калибровка: известные члены ────────────────────────


class TheFormIsRefutedByALostKnownMember(unittest.TestCase):
    """Положительный контроль САМОГО отказа: без него «калибровка прошла»
    неотличимо от «калибровка ничего не проверяет»."""

    @staticmethod
    def _agreeing_rows() -> dict:
        """Сцена, где форма СОГЛАСНА со всеми известными членами."""
        rows = {rel: km.Row(rel=rel, outcome=km.HAS_PROBE)
                for rel in km.KNOWN_WITH_PROBE}
        rows.update({rel: km.Row(rel=rel, outcome=km.NO_PROBE,
                                 rod=km.BATTERY_WITHOUT_PROBE)
                     for rel in km.KNOWN_WITHOUT_PROBE})
        return rows

    def test_an_agreeing_scene_loses_nobody(self):
        """Без этой стороны «ничего не потеряно» неотличимо от «не проверяется»."""
        self.assertEqual(km.calibrate(_REPO, self._agreeing_rows())["lost"], [])

    def test_calibration_names_a_known_member_the_form_lost(self):
        rows = self._agreeing_rows()
        victim = sorted(km.KNOWN_WITH_PROBE)[0]
        rows[victim] = km.Row(rel=victim, outcome=km.NO_PROBE,
                              rod=km.BATTERY_WITHOUT_PROBE)
        lost = km.calibrate(_REPO, rows)["lost"]
        self.assertEqual(len(lost), 1, lost)
        self.assertIn("не нашла ИЗВЕСТНОЙ пробы", lost[0])
        self.assertIn(victim, lost[0])

    def test_calibration_names_a_member_the_form_invented_a_probe_for(self):
        rows = self._agreeing_rows()
        victim = sorted(km.KNOWN_WITHOUT_PROBE)[0]
        rows[victim] = km.Row(rel=victim, outcome=km.HAS_PROBE)
        lost = km.calibrate(_REPO, rows)["lost"]
        self.assertEqual(len(lost), 1, lost)
        self.assertIn("объявила пробу", lost[0])

    def test_a_known_member_missing_from_the_census_is_named_too(self):
        """Третий способ потерять члена — не спросить о нём вовсе."""
        rows = self._agreeing_rows()
        victim = sorted(km.KNOWN_WITH_PROBE)[0]
        rows.pop(victim)
        lost = km.calibrate(_REPO, rows)["lost"]
        self.assertEqual(len(lost), 1, lost)
        self.assertIn("вне переписи", lost[0])

    def test_both_sides_of_the_calibration_are_non_empty(self):
        """Калибровка с пустой стороной не проверяет НИЧЕГО."""
        self.assertGreaterEqual(len(km.KNOWN_WITH_PROBE), 3)
        self.assertGreaterEqual(len(km.KNOWN_WITHOUT_PROBE), 2)
        self.assertEqual(set(km.KNOWN_WITH_PROBE) & set(km.KNOWN_WITHOUT_PROBE),
                         set())

    def test_every_calibration_address_names_a_file_of_this_tree(self):
        for rel in list(km.KNOWN_WITH_PROBE) + list(km.KNOWN_WITHOUT_PROBE):
            with self.subTest(member=rel):
                self.assertTrue((_REPO / rel).exists(),
                                f"калибровка ссылается на {rel}, которого в "
                                "дереве нет — адрес устарел молча")


class TheLiveTreeIsMeasuredAndKnownMembersAreShown(unittest.TestCase):
    """ЗАМЕР ЖИВОГО ДЕРЕВА — и ровно та проба, которую требует G1029 п. 2.

    Население литералом НЕ закрепляется (урок #1119: закрепить замер числом
    значит краснеть от своего же производителя). Закрепляется СВОЙСТВО:
    известные члены по обе стороны обязаны выйти своим исходом, а состав
    класса — не вырасти против объявления.
    """

    @classmethod
    def setUpClass(cls):
        """ЕДИНСТВЕННЫЙ живой зов на весь класс — и он остаётся ПРОБОЙ.

        Цена переписи живого дерева: 121.7 с на хосте и **541.4 с у раннера**
        при пороге `pytest-timeout` 180 с НА ТЕСТ (ADR-1056). Пока каждый тест
        делал СВОЙ зов, класс платил её трижды и отдавал ТРИ имени в красный
        набор БЕЗ вердикта. Ленивый классовый кэш множитель не снимал:
        присваивание идёт ПОСЛЕ возврата, а по сроку возврата нет.

        Дешёвая форма была ЗАПРЕЩЕНА формой пробы до ADR-1057: засев искал
        живой зов только среди функций с префиксом `test_`, и зов в
        `setUpClass` пробой не считался ВОВСЕ. Теперь метка живого ответа
        течёт из классовой подготовки в тела тестов того же класса
        (`_class_fixture_seeds`), и это закреплено контролем в ОБЕ стороны —
        `APreparationOfTheClassIsALiveCallToo`. Порог НЕ поднят (инв. #16):
        снята ПРИЧИНА множителя, а не проверка.
        """
        cls.census = km.calibrated_measure(_REPO)

    def test_the_live_census_does_not_refuse_on_this_tree(self):
        census = self.census
        self.assertGreater(census.population, 0)
        self.assertEqual(sum(census.counts[o] for o in km.OUTCOMES),
                         census.population)

    def test_every_known_member_comes_out_with_its_own_outcome(self):
        rows = {row.rel: row for row in self.census.rows}
        for rel in km.KNOWN_WITH_PROBE:
            if rel not in rows:
                continue  # вне поверхности — сказано вслух в докстроке прибора
            with self.subTest(member=rel):
                self.assertEqual(rows[rel].outcome, km.HAS_PROBE,
                                 f"известная проба {rel} не найдена — замер, не "
                                 "нашедший известного члена, мерой класса не является")
        for rel in km.KNOWN_WITHOUT_PROBE:
            if rel not in rows:
                continue
            with self.subTest(member=rel):
                self.assertEqual(rows[rel].outcome, km.NO_PROBE, rel)

    def test_the_declared_class_has_not_grown(self):
        baseline = json.loads(
            (_REPO / "spa_core/tests/known_member_probe_baseline.json")
            .read_text(encoding="utf-8"))
        declared = set(baseline["members"])
        measured = {row.rel for row in self.census.rows
                    if row.outcome == km.NO_PROBE}
        new = sorted(measured - declared)
        self.assertEqual(
            new, [],
            "прибор БЕЗ пробы «ЖИВОЕ дерево + ИЗВЕСТНЫЙ член» появился после "
            f"замера: {new}. Выход — ПРОБА в его батарее (живой зов + названный "
            "член), а НЕ строка в "
            "spa_core/tests/known_member_probe_baseline.json (инв. #16)")
        self.assertLessEqual(
            len(measured), len(declared),
            "база класса может только УМЕНЬШАТЬСЯ")

    def test_the_baseline_names_only_files_that_exist(self):
        baseline = json.loads(
            (_REPO / "spa_core/tests/known_member_probe_baseline.json")
            .read_text(encoding="utf-8"))
        missing = [rel for rel in baseline["members"] if not (_REPO / rel).exists()]
        self.assertEqual(missing, [], f"объявление ссылается на исчезнувшее: {missing}")


class TheCallDoorTellsAToolFromAMention(unittest.TestCase):
    """ВТОРОЙ САЙТ класса (ADR-1296): роль ОДНОГО ЗОВА, а не привязки батареи.

    Первая дверь (`battery_path_role`, ADR-1295) стои́т РАНЬШЕ и отсекает
    батарею целиком; внутри УЖЕ ПРИВЯЗАННОЙ батареи вопрос о роли зова не
    задавался ни разу — `is_instrument_call` объявлял зов «зовом прибора» по
    ВХОЖДЕНИЮ литерала пути в subtree ЛЮБОГО аргумента.

    У каждого звена ОБЕ половины, и ошибаются они в РАЗНЫЕ стороны: звено,
    читающее упоминание зовом, ЗАНИЖАЕТ класс `no_probe` (ошибка в ОПАСНУЮ
    сторону — верх вилки меньше истины); звено, читающее честный зов
    упоминанием, ЗАВЫСИЛО бы класс и порвало верный путь. Третья половина —
    СЕРЕДИНА: строитель пути, чья позиция не разобрана, обязан остаться
    ТРЕТЬИМ исходом и привязку НЕ СНИМАТЬ (инв. #17).
    """

    _SUBJECT_PATH = "scripts/thing_census.py"

    def _call(self, source: str, callee_tail: str) -> ast.Call:
        for node in ast.walk(ast.parse(textwrap.dedent(source))):
            if isinstance(node, ast.Call):
                func = node.func
                tail = func.attr if isinstance(func, ast.Attribute) else (
                    func.id if isinstance(func, ast.Name) else "")
                if tail == callee_tail:
                    return node
        raise AssertionError(f"сцена не собрана: зова `{callee_tail}` в ней нет")

    def _role(self, source: str, callee_tail: str, mods=(), funcs=()) -> str:
        paths = frozenset({self._SUBJECT_PATH,
                           pathlib.PurePath(self._SUBJECT_PATH).name})
        return km.instrument_call_role(
            self._call(source, callee_tail), set(mods), set(funcs), paths)[0]

    def _why(self, source: str, callee_tail: str, mods=(), funcs=()) -> str:
        paths = frozenset({self._SUBJECT_PATH,
                           pathlib.PurePath(self._SUBJECT_PATH).name})
        return km.instrument_call_role(
            self._call(source, callee_tail), set(mods), set(funcs), paths)[1]

    # ── половина ПЕРВАЯ: честный зов по-прежнему засчитывается ──────────────

    def test_argv_of_a_subprocess_is_a_tool_call(self):
        self.assertEqual(self._role(
            'import subprocess, sys\n'
            'subprocess.run([sys.executable, "scripts/thing_census.py"])\n',
            "run"), km.ROLE_TOOL)

    def test_the_location_argument_of_a_loader_is_a_tool_call(self):
        self.assertEqual(self._role(
            'import importlib.util\n'
            'importlib.util.spec_from_file_location("t", "scripts/thing_census.py")\n',
            "spec_from_file_location"), km.ROLE_TOOL)

    def test_an_imported_instrument_name_in_the_head_is_a_tool_call(self):
        """ГОЛОВА зова — отдельный вопрос, и она отвечает раньше пути."""
        self.assertEqual(self._role(
            'import tc\ntc.measure(".", subjects=["scripts/thing_census.py"])\n',
            "measure", mods={"tc"}), km.ROLE_TOOL)

    def test_an_imported_instrument_function_in_the_head_is_a_tool_call(self):
        self.assertEqual(self._role(
            'from tc import measure\n'
            'measure(".", subjects=["scripts/thing_census.py"])\n',
            "measure", funcs={"measure"}), km.ROLE_TOOL)

    def test_a_runner_reached_through_a_path_builder_is_still_a_tool_call(self):
        """Честная цепь `subprocess.run([…, os.path.join(root, rel)])`: строитель
        между бегуном и литералом роли НЕ МЕНЯЕТ."""
        self.assertEqual(self._role(
            'import os, subprocess, sys\n'
            'subprocess.run([sys.executable,\n'
            '                os.path.join(root, "scripts/thing_census.py")])\n',
            "run"), km.ROLE_TOOL)

    # ── половина ВТОРАЯ: упоминание зовом прибора не является ───────────────

    def test_an_argument_of_an_assertion_is_a_mention_not_a_call(self):
        """ДОСЛОВНО самый населённый адресат замера #1474 (`assertIn` 13)."""
        self.assertEqual(self._role(
            'self.assertIn("scripts/thing_census.py", rows)\n',
            "assertIn"), km.ROLE_MENTION)

    def test_an_argument_of_a_negative_assertion_is_a_mention_not_a_call(self):
        self.assertEqual(self._role(
            'self.assertNotIn("scripts/thing_census.py", rows)\n',
            "assertNotIn"), km.ROLE_MENTION)

    def test_a_subscript_key_is_a_mention_not_a_call(self):
        self.assertEqual(self._role(
            'self.assertEqual(rows["scripts/thing_census.py"]["rod"], "x")\n',
            "assertEqual"), km.ROLE_MENTION)

    def test_an_element_in_a_foreign_instruments_argument_is_a_mention(self):
        """Чужой прибор, которому наш путь передан ДАННЫМ: форма носителя
        ADR-1294, но этажом ниже — на уровне ЗОВА."""
        self.assertEqual(self._role(
            'other.measure(".", subjects=["scripts/thing_census.py"])\n',
            "measure"), km.ROLE_MENTION)

    def test_a_call_that_names_the_instrument_nowhere_has_its_own_reason(self):
        """«Пути тут нет» и «путь тут лежит данным» — РАЗНЫЕ наблюдения, и
        склеить их значило бы потерять ось замера (инв. #17)."""
        self.assertEqual(self._why(
            'self.assertIn("other/path.py", rows)\n', "assertIn"),
            km.CALL_NAMES_NOTHING)
        # и РОД при этой причине, а не только сама причина: мутация, вернувшая
        # тут третий исход, сохранила бы причину и пережила бы сцену.
        self.assertEqual(self._role(
            'self.assertIn("other/path.py", rows)\n', "assertIn"),
            km.ROLE_MENTION)
        self.assertNotEqual(self._why(
            'self.assertIn("scripts/thing_census.py", rows)\n', "assertIn"),
            km.CALL_NAMES_NOTHING)

    # ── половина ТРЕТЬЯ: СЕРЕДИНА остаётся третьим исходом ──────────────────

    def test_a_bare_path_builder_is_the_third_outcome_not_a_mention(self):
        """`os.path.join` 40 в замере #1474. Снять его вслепую значило бы
        порвать цепь `tool = root / rel; subprocess.run([…, tool])`."""
        self.assertEqual(self._role(
            'import os\nos.path.join(root, "scripts/thing_census.py")\n',
            "join"), km.ROLE_UNREAD)

    def test_the_third_outcome_does_not_remove_the_call(self):
        """ОБРАТНАЯ половина: третий исход зов прибором считать ПРОДОЛЖАЕТ."""
        paths = frozenset({self._SUBJECT_PATH,
                           pathlib.PurePath(self._SUBJECT_PATH).name})
        call = self._call(
            'import os\nos.path.join(root, "scripts/thing_census.py")\n', "join")
        self.assertTrue(km.is_instrument_call(call, set(), set(), paths))

    # ── ОБЁРТКА и ПРОВОДКА ──────────────────────────────────────────────────

    def test_the_wrapper_answers_exactly_by_the_role(self):
        paths = frozenset({self._SUBJECT_PATH,
                           pathlib.PurePath(self._SUBJECT_PATH).name})
        mention = self._call(
            'self.assertIn("scripts/thing_census.py", rows)\n', "assertIn")
        tool = self._call(
            'import subprocess, sys\n'
            'subprocess.run([sys.executable, "scripts/thing_census.py"])\n', "run")
        self.assertFalse(km.is_instrument_call(mention, set(), set(), paths))
        self.assertTrue(km.is_instrument_call(tool, set(), set(), paths))

    def test_the_wrapper_calls_the_single_role_door(self):
        """Своя копия разбора означала бы, что один вопрос решают ДВА разных
        ответа, и зов проходил бы через тот, чьё имя короче набрать (#274)."""
        source = pathlib.Path(km.__file__).read_text(encoding="utf-8")
        wrapper = next(node for node in ast.walk(ast.parse(source))
                       if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                       and node.name == "is_instrument_call")
        called = set()
        for node in ast.walk(wrapper):
            if isinstance(node, ast.Call):
                func = node.func
                called.add(func.attr if isinstance(func, ast.Attribute) else
                           getattr(func, "id", ""))
        self.assertIn("instrument_call_role", called)

    def test_the_occurrence_door_ignores_the_head_of_the_call(self):
        """Голова зова вхождением В АРГУМЕНТЕ не является: смешай их — и один
        вопрос («чем путь является для зова») ответил бы о другом («как зов
        назван»).

        ⚠️ Сцена здесь ОБЯЗАНА нести литерал пути ИМЕННО В ГОЛОВЕ. Первая
        редакция брала `tc.measure(".")`, где в голове литерала НЕТ ВОВСЕ, —
        мутация «искать и в голове» ничего там не меняла и ПЕРЕЖИЛА сцену
        (мутация M8 цикла #1477). Это была ДЫРА СЦЕНЫ, а не дефект кода:
        различающую сцену строят руками.
        """
        paths = frozenset({self._SUBJECT_PATH,
                           pathlib.PurePath(self._SUBJECT_PATH).name})
        # зов берётся НАПРЯМУЮ: его голова — `ast.Subscript`, и помощник
        # `_call`, опознающий зов по имени головы, такую форму не находит.
        call = next(node for node in ast.walk(ast.parse(
            'PROBERS["scripts/thing_census.py"](root)\n'))
            if isinstance(node, ast.Call))
        self.assertEqual(
            [node.value for node in ast.walk(call.func)
             if isinstance(node, ast.Constant)], [self._SUBJECT_PATH],
            "сцена не различает: литерала пути в ГОЛОВЕ зова нет")
        self.assertEqual(km.path_occurrences_in_call(call, paths), [])

    def test_a_path_in_a_keyword_argument_is_seen_too(self):
        paths = frozenset({self._SUBJECT_PATH,
                           pathlib.PurePath(self._SUBJECT_PATH).name})
        call = self._call(
            'run(cmd, tool="scripts/thing_census.py")\n', "run")
        self.assertEqual(len(km.path_occurrences_in_call(call, paths)), 1)

    def test_a_call_that_both_mentions_and_runs_keeps_the_tool_role(self):
        """Внутри ОДНОГО зова инструмент перевешивает упоминание — то же
        правило, что у привязки батареи."""
        self.assertEqual(self._role(
            'import subprocess, sys\n'
            'subprocess.run([sys.executable, "scripts/thing_census.py"],\n'
            '               cwd="scripts/thing_census.py")\n',
            "run"), km.ROLE_TOOL)


class TheInstrumentDoesNotExemptItself(unittest.TestCase):
    """Прибор живёт в населении, которое мерит (урок ADR-620)."""

    def test_the_instrument_is_itself_on_the_surface_of_its_class(self):
        tree = ast.parse((_REPO / "spa_core/monitoring/known_member_probe_census.py")
                         .read_text(encoding="utf-8"))
        labels = {node.targets[0].id for node in ast.walk(tree)
                  if isinstance(node, ast.Assign) and len(node.targets) == 1
                  and isinstance(node.targets[0], ast.Name)
                  and node.targets[0].id.isupper()
                  and isinstance(node.value, ast.Constant)
                  and isinstance(node.value.value, str)}
        self.assertGreaterEqual(len(labels), 2,
                                "прибор обязан объявлять ≥2 ярлыка исхода — иначе "
                                "поверхность собственного класса его не увидит")
        self.assertIn("ast", {alias.name for node in ast.walk(tree)
                              if isinstance(node, ast.Import)
                              for alias in node.names})

    def test_the_instrument_has_no_entry_point_of_its_own(self):
        """Точка входа без зовущего краснит `test_unwired_guard_modules_ratchet`;
        прибор зовут батарея и рука, и это решение, а не недосмотр."""
        source = (_REPO / "spa_core/monitoring/known_member_probe_census.py") \
            .read_text(encoding="utf-8")
        self.assertNotIn('if __name__ == "__main__"', source)


if __name__ == "__main__":
    unittest.main()
