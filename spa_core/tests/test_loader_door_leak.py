"""Контроль прибора класса «подмена, пережившая сцену» у модулей загрузчика (ADR-1198).

# LLM_FORBIDDEN

Каждая проверка — положительный либо обратный контроль настоящей аварии 04.12 (цикл
#1342): `spa_core/tests/test_argv_substring_identity_class.py` ставил
`mod.classify_command = substring_classify` прямым присваиванием, модуль был взят
загрузчиком `_ps_column_width._load_script`, и подмена жила в
`sys.modules["_pscw_…"]` после сцены. Сайт был ЗЕЛЁНЫМ: финальная проверка спрашивала
ВЕРДИКТ двери, а не `sys.modules`.

Сцены — ОДНОРАЗОВЫЕ копии той формы; живое дерево ни один тест здесь не правит.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:  # pragma: no cover — предпосылка ввоза
    sys.path.insert(0, str(_ROOT))

from spa_core.tests import _loader_door_leak as door  # noqa: E402

#: Загрузчик формы аварии #1342 — дословно: `module_from_spec` + запись в `sys.modules`.
_LOADER = '''
import importlib.util
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]


def _load_script(name):
    path = _ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_pscw_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod
'''

_ACCIDENT = _LOADER + '''

def fake_classify(text):
    return "fake"


def test_the_door_is_stable():
    mod = _load_script("target_tool")
    mod.classify = fake_classify
    assert mod.classify("x") == "fake"
'''

_CURED = _LOADER + '''

def fake_classify(text):
    return "fake"


def test_the_door_is_stable(monkeypatch):
    mod = _load_script("target_tool")
    monkeypatch.setattr(mod, "classify", fake_classify)
    assert mod.classify("x") == "fake"
'''

_ALIASED = _LOADER + '''

def fake_classify(text):
    return "fake"


def test_the_door_is_stable():
    mod = _load_script("target_tool")
    carrier = {"mod": mod}          # контейнер происхождением НЕ является
    alias = mod                     # псевдоним — то же значение
    alias.classify = fake_classify
    assert carrier["mod"].classify("x") == "fake"
'''

_OPAQUE = _LOADER + '''

def test_the_door_is_stable(tmp_path):
    mod = _load_script("target_tool")
    mod.ROOT = tmp_path             # у значения рода Path файла определения НЕТ
    assert mod.ROOT.exists()
'''

#: Подмена значения рода `tuple`, НЕ возвращённая сцене. Первая дверь (где определено)
#: у `tuple` молчит по построению — отвечать обязана вторая (ADR-1199).
_TUPLE_LEAK = _LOADER + '''

def test_the_door_is_stable():
    mod = _load_script("target_tool")
    mod.MARKERS = ()                # мера ослеплена нарочно, возврата НЕТ
    assert mod.MARKERS == ()
'''

_TUPLE_CURED = _LOADER + '''

def test_the_door_is_stable(monkeypatch):
    mod = _load_script("target_tool")
    monkeypatch.setattr(mod, "MARKERS", ())
    assert mod.MARKERS == ()
'''

#: Калибровка второй двери: значение, сравнивающееся ПО ТОЖДЕСТВУ, разойдётся с собою же
#: при двух свежих загрузках — и «разошлось» прочиталось бы как подмена.
_IDENTITY_VALUE = _LOADER + '''

def test_the_door_is_stable():
    mod = _load_script("target_tool")
    mod.NONCE = object()
    assert mod.NONCE is not None
'''

#: Модуль, разрешающий СЕБЯ через `sys.modules[__name__]`. Свежая загрузка обязана идти
#: ТОЙ ЖЕ формой, которой грузит настоящий загрузчик, иначе отказ МЕРЫ («'NoneType' object
#: has no attribute '__dict__'») выдаётся за свойство измеряемого — замер #1358 на
#: `registry_runner_write_census.PROTOCOL_SIDES`.
_SELF_REF_LEAK = _LOADER + '''

def test_the_door_is_stable():
    mod = _load_script("self_referential_tool")
    mod.MARKERS = ()
    assert mod.MARKERS == ()
'''

#: Свежая загрузка невозможна (файла больше нет) ⇒ третий исход с НАЗВАННОЙ причиной.
_TARGET_GONE = _LOADER + '''
from pathlib import Path as _P


def test_the_door_is_stable():
    mod = _load_script("target_tool")
    mod.MARKERS = ()
    _P(mod.__file__).unlink()
    assert mod.MARKERS == ()
'''

_REL = "spa_core/tests/test_scene_under_measure.py"


def _tree(tmp: Path, scene: str) -> Path:
    tree = tmp / "tree"
    (tree / "scripts").mkdir(parents=True)
    (tree / "spa_core" / "tests").mkdir(parents=True)
    (tree / "scripts" / "target_tool.py").write_text(
        'MARKERS = ("a", "b")\n'
        'NONCE = object()\n'
        'def classify(text):\n    return "real"\n', encoding="utf-8")
    (tree / "scripts" / "self_referential_tool.py").write_text(
        'import sys\n'
        'MARKERS = ("a", "b")\n'
        '_SELF = sys.modules[__name__].__dict__\n', encoding="utf-8")
    (tree / _REL).write_text(scene, encoding="utf-8")
    return tree


def _differential(tree: Path, tmp: Path, **kw) -> dict:
    work = tmp / "work"
    work.mkdir(exist_ok=True)
    return door.differential(tree, [_REL], workdir=work, timeout_s=300, **kw)


class LoaderNamesAreMeasured(unittest.TestCase):
    """Имена загрузчиков ИЗМЕРЕНЫ по дереву, а не перечислены из головы."""

    def test_a_function_with_both_markers_is_a_loader(self):
        with TemporaryDirectory() as t:
            tree = _tree(Path(t), _ACCIDENT)
            self.assertIn("_load_script", door.loader_names(tree))

    def test_a_function_with_only_one_marker_is_not_a_loader(self):
        """Признак — ОБА маркера; половина признака делает ложного загрузчика.

        Сцена несущая: `_half` СОЗДАЁТ модуль (`module_from_spec`) и в `sys.modules`
        его НЕ кладёт, то есть переживать сцену его значению нечем. Первая редакция
        сцены звала только `spec_from_file_location`, и мутация «оставить один
        маркер» ВЫЖИВАЛА — дыра СЦЕНЫ, а не кода (замер #1357).
        """
        with TemporaryDirectory() as t:
            tmp = Path(t)
            tree = _tree(tmp, _ACCIDENT)
            (tree / "spa_core" / "tests" / "test_half.py").write_text(
                "import importlib.util\n\n\ndef _half(name):\n"
                "    spec = importlib.util.spec_from_file_location(name, name)\n"
                "    return importlib.util.module_from_spec(spec)\n",
                encoding="utf-8")
            self.assertNotIn("_half", door.loader_names(tree))
            self.assertIn("_load_script", door.loader_names(tree),
                          "сцена потеряла настоящего загрузчика — она перестала "
                          "различать половину признака от целого")

    def test_the_live_tree_names_more_than_one_loader(self):
        """Список из головы потерял бы родню `_load_script` — их в дереве десятки."""
        names = door.loader_names(_ROOT)
        self.assertIn("_load_script", names)
        self.assertGreater(len(names), 1, "загрузчик в дереве не один; "
                                          "перечень из головы подменил бы замер")


class SurfaceIsAskedAboutProvenance(unittest.TestCase):
    def test_the_accident_form_is_in_the_surface_with_its_site_named(self):
        with TemporaryDirectory() as t:
            tree = _tree(Path(t), _ACCIDENT)
            rows = {r.path: r for r in door.measure_surface(tree)}
            self.assertEqual(rows[_REL].surface, door.IN_SURFACE)
            self.assertEqual(rows[_REL].attrs, ["classify"])

    def test_the_cured_form_is_not_in_the_surface(self):
        with TemporaryDirectory() as t:
            tree = _tree(Path(t), _CURED)
            rows = {r.path: r for r in door.measure_surface(tree)}
            self.assertEqual(rows[_REL].surface, door.NO_ASSIGNMENT)
            self.assertIn("атрибут", rows[_REL].reason)

    def test_an_alias_keeps_the_surface_and_a_container_does_not_create_one(self):
        with TemporaryDirectory() as t:
            tree = _tree(Path(t), _ALIASED)
            rows = {r.path: r for r in door.measure_surface(tree)}
            self.assertEqual(rows[_REL].surface, door.IN_SURFACE,
                             "псевдоним потерян — происхождение не прослежено "
                             "до неподвижной точки")
            self.assertEqual(rows[_REL].attrs, ["classify"])

    def test_an_unparsable_file_is_a_third_outcome_with_a_named_reason(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            tree = _tree(tmp, _ACCIDENT)
            (tree / "spa_core" / "tests" / "test_broken.py").write_text(
                "def oops(:\n", encoding="utf-8")
            rows = {r.path: r for r in door.measure_surface(tree)}
            bad = rows["spa_core/tests/test_broken.py"]
            self.assertEqual(bad.surface, door.SURFACE_UNMEASURED)
            self.assertTrue(bad.reason, "третий исход без НАЗВАННОЙ причины")


class SubjectIsAskedOfSysModulesNotOfTheDoorVerdict(unittest.TestCase):
    """Предмет мерится ПОСЛЕ сцены у `sys.modules` — вердикт двери об этом молчит."""

    def test_the_accident_form_is_a_member_although_its_test_passes(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _ACCIDENT), tmp)
            self.assertEqual(rep["members"], [_REL])
            self.assertEqual((rep["subject_low"], rep["subject_high"]), (1, 1))
            row = rep["results"][0]
            self.assertEqual(row["exitstatus"], 0,
                             "сцена обязана быть ЗЕЛЁНОЙ: зелёный сайт и есть предмет")
            self.assertIn("СЦЕНЫ", row["reason"])

    def test_the_cured_form_is_not_blamed(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _CURED), tmp,
                                attrs_by_path={_REL: ["classify"]})
            self.assertEqual(rep["members"], [])
            self.assertEqual(rep["unmeasured"], [])
            self.assertEqual(rep["results"][0]["verdict"], door.RESTORED)

    def test_a_value_without_a_definition_file_is_unmeasured_not_zero(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _OPAQUE), tmp)
            self.assertEqual(rep["members"], [])
            self.assertEqual(rep["unmeasured"], [_REL])
            self.assertEqual((rep["subject_low"], rep["subject_high"]), (0, 1),
                             "«не измерено» ушло в ноль — инв. #17")
            self.assertIn("Path", rep["results"][0]["reason"])

    def test_a_run_that_never_ends_is_unmeasured_with_its_reason(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = door.differential(_tree(tmp, _ACCIDENT), [_REL],
                                    workdir=tmp / "work", timeout_s=0)
            self.assertEqual(rep["members"], [])
            self.assertEqual(rep["unmeasured"], [_REL])
            self.assertIn("не кончился", rep["results"][0]["reason"])

    def test_a_plugin_that_cannot_answer_is_unmeasured_not_restored(self):
        """Плагин не отдал ответа ⇒ третий исход, а не «подмен нет»."""
        with TemporaryDirectory() as t:
            tmp = Path(t)
            tree = _tree(tmp, _ACCIDENT)
            real = door.PLUGIN_SRC
            try:
                door.PLUGIN_SRC = "raise SystemError('плагин сломан')\n"
                rep = _differential(tree, tmp)
            finally:
                door.PLUGIN_SRC = real
            self.assertEqual(rep["members"], [])
            self.assertEqual(rep["unmeasured"], [_REL])
            self.assertIn("плагин не отдал ответа", rep["results"][0]["reason"])

    def test_a_surface_file_without_a_named_attribute_is_unmeasured(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = door.differential(_tree(tmp, _CURED), [_REL],
                                    workdir=tmp / "work", timeout_s=300)
            self.assertEqual(rep["unmeasured"], [_REL])
            self.assertIn("ни одного атрибута", rep["results"][0]["reason"])


class AValueWithoutADefinitionFileIsStillAsked(unittest.TestCase):
    """Вторая дверь (ADR-1199): род значения перестаёт держать вилку.

    Замер ADR-1198 вышел вилкой `0…2` ровно потому, что у двух сайтов подменялось
    значение рода `tuple`, а первая дверь спрашивает «ГДЕ определено» и у `tuple`
    молчит по построению. Каждая проверка здесь — половина контроля в обе стороны.
    """

    def test_a_tuple_substitution_that_outlived_the_scene_is_a_member(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _TUPLE_LEAK), tmp)
            self.assertEqual(rep["members"], [_REL])
            self.assertEqual(rep["unmeasured"], [],
                             "род значения больше не есть препятствие")
            self.assertEqual((rep["subject_low"], rep["subject_high"]), (1, 1),
                             "вилка обязана сойтись в одно число")
            row = rep["results"][0]
            self.assertEqual(row["exitstatus"], 0,
                             "сцена обязана быть ЗЕЛЁНОЙ: зелёный сайт и есть предмет")
            self.assertIn("tuple", row["reason"])
            self.assertIn("РАЗОШЛОСЬ", row["reason"])

    def test_the_same_tuple_substitution_under_monkeypatch_is_not_blamed(self):
        """Обратная половина: возвращённая подмена членом быть не может."""
        with TemporaryDirectory() as t:
            tmp = Path(t)
            # `monkeypatch.setattr` прямым присваиванием не является, поэтому имя
            # атрибута НАЗЫВАЕТСЯ входом — иначе вердикт был бы о пустом вопросе.
            rep = _differential(_tree(tmp, _TUPLE_CURED), tmp,
                                attrs_by_path={_REL: ["MARKERS"]})
            self.assertEqual(rep["members"], [])
            self.assertEqual(rep["unmeasured"], [])
            self.assertEqual(rep["results"][0]["verdict"], door.RESTORED)
            self.assertEqual((rep["subject_low"], rep["subject_high"]), (0, 0))

    def test_a_value_compared_by_identity_is_unmeasured_not_a_member(self):
        """Калибровка двери: не доказав, что отвечает, она не отвечает.

        Без этой проверки `object()` стал бы ЛОЖНЫМ членом на каждом прогоне —
        ошибка в сторону НАХОДКИ, зовущая правку ВЕРНОГО кода.
        """
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _IDENTITY_VALUE), tmp)
            self.assertEqual(rep["members"], [])
            self.assertEqual(rep["unmeasured"], [_REL])
            self.assertIn("не равны между собой", rep["results"][0]["reason"])

    def test_a_module_that_resolves_itself_through_sys_modules_is_still_asked(self):
        """Свежая загрузка идёт ТОЙ ЖЕ формой, что у настоящего загрузчика.

        Без записи в `sys.modules` такой модуль падает `AttributeError: 'NoneType'
        object has no attribute '__dict__'`, и отказ МЕРЫ выдавался бы за свойство
        измеряемого: именно так замер #1358 оставил неизмеренным
        `registry_runner_write_census.PROTOCOL_SIDES`.
        """
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _SELF_REF_LEAK), tmp)
            self.assertEqual(rep["unmeasured"], [],
                             "отказ свежей загрузки — свойство МЕРЫ, не дерева")
            self.assertEqual(rep["members"], [_REL])
            self.assertEqual((rep["subject_low"], rep["subject_high"]), (1, 1))

    def test_a_target_that_cannot_be_loaded_afresh_is_unmeasured_with_its_reason(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _TARGET_GONE), tmp)
            self.assertEqual(rep["members"], [])
            self.assertEqual(rep["unmeasured"], [_REL])
            self.assertIn("свежая загрузка", rep["results"][0]["reason"])

    def test_the_first_door_still_answers_where_it_answered_before(self):
        """Усиление, а не подмена: вердикт по происхождению не тронут ни одним.

        Сцена `_ACCIDENT` подменяет ФУНКЦИЮ — у неё файл определения есть, и
        вторая дверь к ней не зовётся вовсе. Причина обязана остаться про СЦЕНУ.
        """
        with TemporaryDirectory() as t:
            tmp = Path(t)
            rep = _differential(_tree(tmp, _ACCIDENT), tmp)
            self.assertEqual(rep["members"], [_REL])
            self.assertIn("СЦЕНЫ", rep["results"][0]["reason"])
            self.assertNotIn("свежая загрузка", rep["results"][0]["reason"])


class TheProberOnlyReads(unittest.TestCase):
    def test_the_scene_bytes_are_not_touched_by_the_measure(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            tree = _tree(tmp, _ACCIDENT)
            before = {p: hashlib.md5(p.read_bytes()).hexdigest()
                      for p in sorted(tree.rglob("*.py"))}
            _differential(tree, tmp)
            after = {p: hashlib.md5(p.read_bytes()).hexdigest()
                     for p in sorted(tree.rglob("*.py"))}
            self.assertEqual(before, after, "прибор переписал дерево, которое мерил")


class TheReportNamesItsCoverageAndItsBoundary(unittest.TestCase):
    def test_the_report_prints_the_fork_the_coverage_and_the_one_hop_boundary(self):
        with TemporaryDirectory() as t:
            tmp = Path(t)
            text = door.format_report(_differential(_tree(tmp, _ACCIDENT), tmp))
        self.assertIn("НЕ МЕНЬШЕ 1 и НЕ БОЛЬШЕ 1", text)
        self.assertIn("ОХВАТ", text)
        self.assertIn("ОДИН хоп", text, "граница меры не названа вслух")
        self.assertIn("ADVISORY", text)


class TheCliNamesItsTree(unittest.TestCase):
    def test_an_unnamed_tree_is_printed_and_not_silently_substituted(self):
        proc = subprocess.run(
            [sys.executable, "-m", "spa_core.tests._loader_door_leak", "--surface"],
            cwd=str(_ROOT), capture_output=True, text=True, timeout=600)
        self.assertIn("НЕ НАЗВАНО входом", proc.stderr)

    def test_an_unreadable_named_tree_is_code_two_not_a_silent_fallback(self):
        proc = subprocess.run(
            [sys.executable, "-m", "spa_core.tests._loader_door_leak",
             "--repo-root", "/nope/c1357", "--surface"],
            cwd=str(_ROOT), capture_output=True, text=True, timeout=600)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("НЕ ИЗМЕРЕНО", proc.stderr)

    def test_the_surface_of_the_live_tree_is_parsed_whole(self):
        rows = door.measure_surface(_ROOT)
        unm = [r.path for r in rows if r.surface == door.SURFACE_UNMEASURED]
        self.assertEqual(unm, [], "поверхность живого дерева прочитана НЕ ЦЕЛИКОМ — "
                                  "вилка предмета стала бы ответом о приборе")
        self.assertTrue([r for r in rows if r.surface == door.IN_SURFACE],
                        "поверхность пуста — мерить было бы нечего, и это ответ "
                        "о ФОРМЕ меры, а не о дереве")

    def test_the_known_carrier_of_the_accident_is_inside_the_measured_surface(self):
        """Урок ADR-1074: форма, потерявшая известного носителя, класс ПОДМЕНЯЕТ.

        Авария #1342 жила в ПОМОЩНИКЕ `_ps_column_width.py`, а не в `test_*.py`;
        охват, сузившийся до `test_*.py`, потерял бы её целиком и ответил бы «чисто».
        """
        rows = {r.path: r for r in door.measure_surface(_ROOT)}
        carrier = "spa_core/tests/_ps_column_width.py"
        self.assertIn(carrier, rows, "носитель аварии #1342 выпал из ОХВАТА")
        self.assertEqual(rows[carrier].surface, door.IN_SURFACE,
                         "носитель аварии #1342 выпал из измеренной ПОВЕРХНОСТИ")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
