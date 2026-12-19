# -*- coding: utf-8 -*-
"""ВТОРАЯ ОСЬ класса ADR-1308 — приёмка прибора ``param_axis_index_census``.

Каждая проверка ниже есть ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: она воспроизводит либо
настоящий дефект мерки, найденный замером #1491 на вершине ``8fbb9682a``
(пять редакций отвергнуты числами: 312 → 183 → 25 → 10/8 → 3 → 0), либо
обратную половину той же сцены. Контроль без обратной половины зеленел бы у
двери, которая отвечает ОДНО И ТО ЖЕ всегда.

Сцены — одноразовые деревья: живое дерево отвечает на СВОЙ вопрос и меняется
под ногами, а предмет здесь — ПОВЕДЕНИЕ двери, а не сегодняшнее население.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_PROBER = _REPO / "scripts" / "param_axis_index_census.py"


def _load():
    """Прибор берётся ИЗ ТОГО ЖЕ дерева, что и батарея (ADR-796)."""
    spec = importlib.util.spec_from_file_location("_paic_1310", _PROBER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(files: dict[str, str]) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="paic_"))
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


class _Scene(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load()

    def rows(self, files: dict[str, str], surface: str = "pkg") -> list[dict]:
        root = _tree(files)
        census = self.mod.measure(root, [root / surface], "сцена")
        return census["rows"]

    def one(self, files: dict[str, str], **where) -> dict:
        got = [r for r in self.rows(files)
               if all(r.get(k) == v for k, v in where.items())]
        self.assertEqual(len(got), 1, f"ожидалась ОДНА строка {where}: {got}")
        return got[0]


class SubjectAndItsReverseHalf(_Scene):
    """Предмет и его обратная половина — иначе дверь молчала бы всегда."""

    SUBJECT = {"pkg/reader.py": (
        'def report(census):\n'
        '    return census["axis"]\n'
        '\n'
        'def main():\n'
        '    doc = {"rows": []}\n'
        '    return report(doc)\n')}

    CLEAN = {"pkg/reader.py": (
        'def report(census):\n'
        '    return census["axis"]\n'
        '\n'
        'def main():\n'
        '    doc = {"rows": [], "axis": "x"}\n'
        '    return report(doc)\n')}

    def test_a_producer_without_the_key_is_the_subject(self):
        row = self.one(self.SUBJECT, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertTrue(row["producers"], "адрес производителя — часть находки")

    def test_a_producer_with_the_key_is_clean(self):
        """ОБРАТНАЯ половина: без неё дверь, кричащая всегда, прошла бы."""
        row = self.one(self.CLEAN, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_the_finding_names_the_file_of_the_producer_not_only_a_line(self):
        """Номер строки без файла адресом не является (урок ADR-1309).

        **Производитель живёт в ДРУГОМ файле намеренно.** Первая редакция этой
        пробы брала сцену, где читатель и производитель — ОДИН файл, и
        утверждала «`pkg/reader.py` в тексте»: эту строку несут ОБЕ причины
        (её печатает сам адрес чтения), поэтому мутация, снявшая файл
        производителя, ПЕРЕЖИЛА проверку — дефект был У ПРОБЫ, не у кода.
        """
        root = _tree({
            # У читателя НЕТ своего зова намеренно: будь он, в находке первым
            # стоял бы производитель ИЗ ТОГО ЖЕ файла, и проба снова не
            # различала бы ничего.
            "pkg/reader.py": 'def report(census):\n    return census["axis"]\n',
            "pkg/battery.py": (
                'import importlib.util, pathlib\n'
                '\n'
                'def _load():\n'
                '    path = pathlib.Path("reader.py")\n'
                '    spec = importlib.util.spec_from_file_location("r", path)\n'
                '    return importlib.util.module_from_spec(spec)\n'
                '\n'
                'def probe():\n'
                '    mod = _load()\n'
                '    doc = {"rows": []}\n'
                '    return mod.report(doc)\n')})
        census = self.mod.measure(root, [root / "pkg"], "сцена")
        line, = [ln for ln in self.mod.report(census) if "ПРЕДМЕТ  " in ln]
        self.assertIn("pkg/battery.py", line, line)


class GuardIsAnAxisOfItsOwn(_Scene):
    """Три состояния защиты, и среднее не схлопывается ни в одно крайнее."""

    def test_an_enclosing_test_naming_key_and_param_is_a_guard(self):
        row = self.one({"pkg/reader.py": (
            'def report(census):\n'
            '    if "axis" in census:\n'
            '        return census["axis"]\n'
            '    return None\n'
            '\n'
            'def main():\n'
            '    return report({"rows": []})\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_an_early_return_guard_protects_the_rest_of_the_block(self):
        """15 из 25 первых находок были ею, и все пятнадцать ЛОЖНЫ."""
        row = self.one({"pkg/reader.py": (
            'def report(census):\n'
            '    if "axis" not in census:\n'
            '        return None\n'
            '    return census["axis"]\n'
            '\n'
            'def main():\n'
            '    return report({"rows": []})\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_an_early_return_naming_only_the_param_is_the_weak_axis(self):
        """ОБРАТНАЯ половина охраны: параметр назван, КЛЮЧ — нет."""
        row = self.one({"pkg/reader.py": (
            'def report(census):\n'
            '    if not census.get("measured"):\n'
            '        return None\n'
            '    return census["axis"]\n'
            '\n'
            'def main():\n'
            '    return report({"measured": True})\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARD_WEAK)

    def test_a_short_circuit_and_guards_the_right_operand(self):
        """ТРИ из восьми находок были этой формой, и все три ЛОЖНЫ."""
        row = self.one({"pkg/reader.py": (
            'def report(census):\n'
            '    return "axis" in census and census["axis"] is not None\n'
            '\n'
            'def main():\n'
            '    return report({"rows": []})\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_catching_keyerror_is_a_guard_and_catching_valueerror_is_not(self):
        """Обе половины у одной сцены: род перехвата назван ПОИМЁННО."""
        def body(caught: str) -> str:
            # Склейка, а не `.format`: в сцене есть фигурные скобки словаря,
            # и шаблон съел бы их молча (эта проба так и упала на себе).
            return ('def report(census):\n'
                    '    try:\n'
                    '        return census["axis"]\n'
                    '    except ' + caught + ':\n'
                    '        return None\n'
                    '\n'
                    'def main():\n'
                    '    return report({"rows": []})\n')

        guarded = self.one({"pkg/reader.py": body("KeyError")}, key="axis")
        self.assertEqual(guarded["verdict"], self.mod.VERDICT_GUARDED)
        naked = self.one({"pkg/reader.py": body("ValueError")}, key="axis")
        self.assertEqual(naked["verdict"], self.mod.VERDICT_RED)


class TheReaderThatWritesTheKeyItself(_Scene):
    """Ключ, положенный САМИМ читателем выше чтения, — не находка."""

    def test_a_key_written_above_the_read_is_not_a_subject(self):
        row = self.one({"pkg/reader.py": (
            'def finish(doc):\n'
            '    doc["axis"] = "x"\n'
            '    return doc["axis"]\n'
            '\n'
            'def main():\n'
            '    return finish({"rows": []})\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SELF)

    def test_a_key_written_below_the_read_does_not_protect_it(self):
        """ОБРАТНАЯ половина: порядок меряется, а не предполагается."""
        row = self.one({"pkg/reader.py": (
            'def finish(doc):\n'
            '    out = doc["axis"]\n'
            '    doc["axis"] = "x"\n'
            '    return out\n'
            '\n'
            'def main():\n'
            '    return finish({"rows": []})\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_an_unparsed_update_makes_it_unmeasured_not_a_subject(self):
        """`update` не литералом кладёт НЕИЗВЕСТНЫЕ ключи — fail-CLOSED."""
        row = self.one({"pkg/reader.py": (
            'def finish(doc, extra):\n'
            '    doc.update(extra)\n'
            '    return doc["axis"]\n'
            '\n'
            'def main():\n'
            '    return finish({"rows": []}, {"axis": 1})\n')},
            key="axis", param="doc")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)


class TheAddressOfTheProducer(_Scene):
    """Адрес зова, а не совпадение имени, — иначе находка ВЫДУМАНА."""

    def test_a_dotted_call_does_not_resolve_against_our_own_function(self):
        """Замер: `rates_portfolio.build_report()` против СВОЕГО build_report."""
        row = self.one({"pkg/reader.py": (
            'import other\n'
            '\n'
            'def build_report():\n'
            '    return {"rows": []}\n'
            '\n'
            'def family(report):\n'
            '    return report["axis"]\n'
            '\n'
            'def main():\n'
            '    rep = other.build_report()\n'
            '    return family(rep)\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_a_bare_call_does_resolve_against_our_own_function(self):
        """ОБРАТНАЯ половина: голый зов — это СВОЙ модуль, и форма известна."""
        row = self.one({"pkg/reader.py": (
            'def build_report():\n'
            '    return {"rows": []}\n'
            '\n'
            'def family(report):\n'
            '    return report["axis"]\n'
            '\n'
            'def main():\n'
            '    rep = build_report()\n'
            '    return family(rep)\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_the_method_receiver_binds_the_first_parameter(self):
        """Сдвиг на единицу брал форму СОСЕДНЕГО параметра — 2 ложных находки."""
        row = self.one({"pkg/reader.py": (
            'class T:\n'
            '    def make(self, episode, values):\n'
            '        return episode["start"]\n'
            '\n'
            '    def run(self):\n'
            '        return self.make({"start": 1}, {"other": 2})\n')},
            key="start")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_no_call_site_is_unmeasured_not_clean(self):
        row = self.one({"pkg/reader.py": (
            'def report(census):\n'
            '    return census["axis"]\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_CALL)

    def test_a_rebound_parameter_is_unmeasured(self):
        row = self.one({"pkg/reader.py": (
            'def report(census):\n'
            '    census = dict(census)\n'
            '    return census["axis"]\n'
            '\n'
            'def main():\n'
            '    return report({"rows": []})\n')}, key="axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_REBOUND)


class TheHopIsAttributedByTheModuleHolder(_Scene):
    """Хоп — через ДЕРЖАТЕЛЯ модуля; по имени функции находка ВЫДУМАНА."""

    READER = ('def report(census):\n'
              '    return census["axis"]\n')

    def test_a_holder_bound_through_a_loader_function_is_a_producer(self):
        """Второе звено цепи: загрузчик, ЗАВЁРНУТЫЙ в функцию модуля."""
        rows = self.rows({
            "pkg/reader.py": self.READER,
            "pkg/battery.py": (
                'import importlib.util, pathlib\n'
                '\n'
                'def _load():\n'
                '    path = pathlib.Path("reader.py")\n'
                '    spec = importlib.util.spec_from_file_location("r", path)\n'
                '    mod = importlib.util.module_from_spec(spec)\n'
                '    return mod\n'
                '\n'
                'class T:\n'
                '    def setUp(self):\n'
                '        self.mod = _load()\n'
                '\n'
                '    def test_it(self):\n'
                '        doc = {"rows": []}\n'
                '        return self.mod.report(doc)\n')})
        row, = [r for r in rows if r["file"] == "pkg/reader.py"]
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual([p["file"] for p in row["producers"]],
                         ["pkg/battery.py"])

    def test_a_same_named_dotted_call_without_a_holder_is_not_a_producer(self):
        """ОБРАТНАЯ половина: 312 находок первой редакции были ровно ею."""
        rows = self.rows({
            "pkg/reader.py": self.READER,
            "pkg/other.py": (
                'import guard\n'
                '\n'
                'NAMES = ["reader.py"]\n'
                '\n'
                'def probe():\n'
                '    doc = {"rows": []}\n'
                '    return guard.report(doc)\n')})
        row, = [r for r in rows if r["file"] == "pkg/reader.py"]
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_CALL)

    def test_a_same_named_BARE_call_in_a_foreign_file_is_not_a_producer(self):
        """ВТОРАЯ форма той же обратной половины, и сцены у неё НЕ БЫЛО.

        Мутационный прогон #1491: «засчитывать голый зов и в чужом файле»
        ПЕРЕЖИЛА набор, потому что единственная обратная половина звала чужую
        функцию ТОЧКОЙ. Мутация без РАЗЛИЧАЮЩЕЙ сцены выживает (урок #1202).
        """
        rows = self.rows({
            "pkg/reader.py": self.READER,
            "pkg/other.py": (
                'NAMES = ["reader.py"]\n'
                '\n'
                'def report(census):\n'
                '    return 0\n'
                '\n'
                'def probe():\n'
                '    doc = {"rows": []}\n'
                '    return report(doc)\n')})
        row, = [r for r in rows if r["file"] == "pkg/reader.py"]
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_CALL)


class TheProberIsNotAMemberOfItsOwnClass(_Scene):
    """Читатель вердикта строки — через ``observed``, а не жёстким индексом."""

    def test_a_row_without_a_verdict_is_a_named_absence_not_a_keyerror(self):
        self.assertEqual(self.mod.verdict_of({}), self.mod.VERDICT_SHAPE)
        self.assertEqual(self.mod.verdict_of({"verdict": None}),
                         self.mod.VERDICT_SHAPE)
        self.assertEqual(self.mod.verdict_of({"verdict": "clean"}), "clean")

    def test_the_shared_parse_doors_are_imported_not_copied(self):
        """«Дверь ОДНА» меряется AST: подстрокой слово стои́т и в прозе."""
        tree = ast.parse(_PROBER.read_bytes())
        defined = {node.name for node in ast.walk(tree)
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for shared in ("_dict_keys", "py_names_mentioned", "surface_files",
                       "module_functions", "_scope_nodes", "_string_key"):
            self.assertNotIn(shared, defined,
                             f"{shared} обязана ввозиться у соседа, а не "
                             f"переписываться: разойдись они — прибор пускал "
                             f"бы через себя свою же форму")
            self.assertTrue(hasattr(self.mod, shared), shared)


class TheKnownMemberIsNeverLostSilently(_Scene):
    """Потерять известный член молча — худший исход меры (урок ADR-1309)."""

    def test_an_unmeasured_known_member_refuses_the_whole_census(self):
        census = {"files_seen": 1, "rows": [
            {"file": "f.py", "func": "g", "param": "c", "key": "k",
             "verdict": self.mod.VERDICT_SHAPE}], "unparsed": []}
        self.mod.KNOWN_MEMBERS = (
            {"file": "f.py", "func": "g", "param": "c", "key": "k",
             "adr": "сцена"},)
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2)
        self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)

    def test_a_measured_known_member_does_not_refuse(self):
        """ОБРАТНАЯ половина: отказ на ЛЮБОМ состоянии члена был бы отказом
        всегда, то есть ответом ни о чём."""
        census = {"files_seen": 1, "rows": [
            {"file": "f.py", "func": "g", "param": "c", "key": "k",
             "verdict": self.mod.VERDICT_CLEAN}], "unparsed": []}
        self.mod.KNOWN_MEMBERS = (
            {"file": "f.py", "func": "g", "param": "c", "key": "k",
             "adr": "сцена"},)
        code, _ = self.mod.verdict_code(census)
        self.assertEqual(code, 0)

    def test_a_member_whose_read_went_through_a_door_is_named_as_such(self):
        """«Починено» и «мерка ослепла» обязаны быть РАЗЛИЧИМЫ."""
        self.mod.KNOWN_MEMBERS = (
            {"file": "f.py", "func": "g", "param": "c", "key": "k",
             "adr": "сцена"},)
        state, = self.mod.known_member_state(
            {"files_seen": 1, "rows": [], "unparsed": []})
        self.assertEqual(state["state"], "снят дверью")


class TheSurfaceIsAnInput(_Scene):
    """Охват — ВХОД, а корень без ``*.py`` — ТРЕТИЙ исход (урок ADR-1219)."""

    def test_an_empty_surface_is_unmeasured_not_a_measured_zero(self):
        root = _tree({"pkg/notes.md": "нет питона"})
        census = self.mod.measure(root, [root / "pkg"], "сцена")
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2)
        self.assertEqual(why, self.mod.WHY_EMPTY_SURFACE)

    def test_a_clean_surface_is_a_measured_zero(self):
        """ОБРАТНАЯ половина: «судить нечего» ≠ «судили, чисто»."""
        root = _tree({"pkg/reader.py": 'def f(a):\n    return a\n'})
        census = self.mod.measure(root, [root / "pkg"], "сцена")
        code, _ = self.mod.verdict_code(census)
        self.assertEqual(code, 0)

    def test_the_default_surface_is_printed(self):
        root = _tree({"scripts/reader.py": 'def f(a):\n    return a\n'})
        census = self.mod.measure(root)
        self.assertIn("умолчание", census["surface_source"])


if __name__ == "__main__":  # pragma: no cover - CLI
    unittest.main()
