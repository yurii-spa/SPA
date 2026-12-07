"""Батарея проводки ADR-1209: перепись класса «наш хук трогает объект, который
ПОЗЖЕ заменяет чужая реализация того же хука» (ADR-1037) доходит до ЖИВОГО
читателя — шага 1г (`scripts/import_time_anchor_bombs.py`).

Прибор родился 17.11 (ADR-1037) и со дня рождения не был позван НИКЕМ: храповик
`test_unwired_scripts_ratchet` числил его сиротой, одним из четырёх остатка. Это
не мёртвый код — он отвечает на вопрос, из-за которого шард ДВАЖДЫ терял исход у
4320 тестов (прогоны 39003158532 и 43933147333); но пока ответ не читает никто,
следующее изменение класса неотличимо от уже накопленного.

**Каждый тест здесь рвёт РОВНО ОДНО звено пробы приёмки**
`hook_class_census_reaches_a_live_reader`, и у каждого есть обратная половина:
сцена без правок зелена, иначе краснота соседних сцен говорила бы о неполноте
сцены, а не о звене.

**Сцена «единственная различающая форма» не украшение.** Детектор храповика
ТЕКСТОВЫЙ (`spa_core/tests/_unwired.py::wiring_patterns`), а проба
СИНТАКСИЧЕСКАЯ: запись `from scripts . hook_arg_mutation_census import …`
проходит пробу (AST видит тот же модуль) и ОСТАЁТСЯ сиротой для детектора
(регулярка `scripts\\.hook_arg_mutation_census` на пробелы не ловится). Ровно эта
сцена и доказывает, что четвёртое звено пробы — про храповик — не избыточно.

Сцены — одноразовые деревья в `tmp_path`; дерево доставки не трогается ничем
(`.claude/rules/deployment.md` § «БАЙТЫ, КОТОРЫЕ НЕ ЯВЛЯЮТСЯ КОДОМ» п. 1).
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spa_core.monitoring import card_acceptance as ca

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROBE = "hook_class_census_reaches_a_live_reader"

#: Прибор-дублёр. `__main__` в нём НЕТ намеренно: иначе он сам стал бы точкой
#: входа и храповик числил бы его сиротой сцены, то есть сцена отвечала бы о
#: четвёртом звене там, где спрашивают первые три.
FAKE_TOOL = '''\
ANSWER = {{"verdict": "{verdict}", "members": [], "ours_total": 3,
          "hooks_seen": 7, "source_notes": [], "reasons": ["сцена"]}}


def census(root, *a, **k):
    return dict(ANSWER)


def report(result, baseline_path=None):
    return [], [], 0
'''

FAKE_TOOL_NO_REPORT = '''\
def census(root, *a, **k):
    return {"verdict": "measured", "members": [], "ours_total": 3,
            "hooks_seen": 7, "source_notes": []}
'''

#: Читатель-дублёр. `{import_line}` · `{census_arg}` · `{seg_arg}` · `{tail}` —
#: ровно те четыре места, которыми рвутся звенья пробы.
FAKE_READER = '''\
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def bombs(lag_min, root):
    return []


def hook_class_segment(root):
    {import_line}
    out, err, code = report(census({census_arg}), ROOT / "declaration.json")
    return out + err, code


def main(argv=None):
    root = ROOT
    found = bombs(1.0, root)
    lines, hook_code = hook_class_segment({seg_arg})
    {tail}
'''

_IMPORT = "from scripts.hook_arg_mutation_census import census, report"
_SPACED_IMPORT = "from scripts . hook_arg_mutation_census import census, report"
_FOLD = "return max(0 if not found else 1, hook_code)"


def _scene(root: Path, *, verdict: str = "measured", tool: str | None = None,
           reader: str | None = None, baseline: tuple = (),
           tool_is_entrypoint: bool = False) -> Path:
    """Одноразовое дерево: прибор-дублёр, читатель-дублёр, база храповика."""
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "spa_core" / "tests").mkdir(parents=True, exist_ok=True)
    body = tool if tool is not None else FAKE_TOOL.format(verdict=verdict)
    if tool_is_entrypoint:
        body += '\n\nif __name__ == "__main__":\n    raise SystemExit(0)\n'
    (root / "scripts" / "hook_arg_mutation_census.py").write_text(body, encoding="utf-8")
    (root / "scripts" / "import_time_anchor_bombs.py").write_text(
        reader if reader is not None else FAKE_READER.format(
            import_line=_IMPORT, census_arg="root", seg_arg="root", tail=_FOLD),
        encoding="utf-8")
    (root / "spa_core" / "tests" / "unwired_scripts_baseline.json").write_text(
        json.dumps({"scripts": list(baseline),
                    "revealed_by_stricter_detector": {}}), encoding="utf-8")
    return root


def _ask(root: Path) -> tuple[str, str]:
    return ca.PROBES[_PROBE](None, repo_root=str(root))


class TestLinks(unittest.TestCase):
    """Каждое звено — отдельная сцена, и у набора есть обратная половина."""

    def _scene_dir(self):
        box = TemporaryDirectory()
        self.addCleanup(box.cleanup)
        return Path(box.name) / "scene"

    # ── обратная половина: сцена БЕЗ правок зелена ───────────────────────────
    def test_an_untouched_scene_is_satisfied(self):
        state, why = _ask(_scene(self._scene_dir()))
        self.assertEqual(state, ca.SATISFIED, why)

    def test_the_probe_takes_no_argument(self):
        state, why = _ask(_scene(self._scene_dir()))
        self.assertEqual(state, ca.SATISFIED, why)
        state, why = ca.PROBES[_PROBE]("что-нибудь", repo_root=str(self._scene_dir()))
        self.assertEqual(state, ca.UNMEASURED, why)

    # ── звено 1: обе двери прибора ──────────────────────────────────────────
    def test_a_missing_door_is_unmeasured_not_a_finding(self):
        """Нечем измерить ≠ «не исполнено»: дверь печати пропала — вопрос снят."""
        root = _scene(self._scene_dir(), tool=FAKE_TOOL_NO_REPORT)
        state, why = _ask(root)
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("report", why)

    def test_a_prober_that_cannot_be_imported_is_unmeasured(self):
        root = _scene(self._scene_dir(), tool="def census(:\n")
        state, why = _ask(root)
        self.assertEqual(state, ca.UNMEASURED, why)

    # ── звено 1б: ответ ПРИБОРА о дереве, а не о проводке ───────────────────
    def test_an_unmeasured_prober_answer_is_unmeasured(self):
        """Замер объявил себя неизмеренным ⇒ это ответ о ДЕРЕВЕ, не о проводке."""
        root = _scene(self._scene_dir(), verdict="unmeasured")
        state, why = _ask(root)
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("НЕ ИЗМЕРЕНО", why)

    def test_an_unparsable_reader_is_unmeasured(self):
        root = _scene(self._scene_dir(), reader="def main(:\n")
        state, why = _ask(root)
        self.assertEqual(state, ca.UNMEASURED, why)

    # ── звено 2: зов, а не упоминание ───────────────────────────────────────
    def test_an_import_without_a_call_is_not_satisfied(self):
        """Голый ввоз гасит ТЕКСТОВЫЙ детектор и прибор не зовёт — это и есть класс."""
        reader = FAKE_READER.format(import_line=_IMPORT, census_arg="root",
                                    seg_arg="root", tail=_FOLD)
        reader = reader.replace(
            '    out, err, code = report(census(root), ROOT / "declaration.json")\n'
            "    return out + err, code\n",
            "    return [], 0\n")
        state, why = _ask(_scene(self._scene_dir(), reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("зовом не является", why)

    def test_a_name_inside_a_string_is_not_a_call(self):
        """Обратная половина мерки: подстрочная мерка зачла бы это за проводку."""
        reader = FAKE_READER.format(import_line=_IMPORT, census_arg="root",
                                    seg_arg="root", tail=_FOLD)
        reader = reader.replace(
            '    out, err, code = report(census(root), ROOT / "declaration.json")\n'
            "    return out + err, code\n",
            '    note = "report(census(root)) — это строка, а не зов"\n'
            "    return [note], 0\n")
        state, why = _ask(_scene(self._scene_dir(), reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)

    def test_two_imports_are_refused(self):
        reader = FAKE_READER.format(import_line=_IMPORT + "\n    " + _IMPORT,
                                    census_arg="root", seg_arg="root", tail=_FOLD)
        state, why = _ask(_scene(self._scene_dir(), reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("РОВНО ОДИН", why)

    # ── звено 3: дерево — ВХОД, и ТО ЖЕ, что у соседней оси ─────────────────
    def test_the_measured_tree_must_be_an_input_of_the_segment(self):
        """`census(ROOT)` мерил бы дерево ПРИБОРА, а не то, которое назвали."""
        reader = FAKE_READER.format(import_line=_IMPORT, census_arg="ROOT",
                                    seg_arg="root", tail=_FOLD)
        state, why = _ask(_scene(self._scene_dir(), reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("ВХОД", why)

    def test_the_measured_tree_must_be_the_neighbour_axis_tree(self):
        """Имя двери без ЗНАЧЕНИЯ — половина вопроса (класс ADR-1081)."""
        reader = FAKE_READER.format(import_line=_IMPORT, census_arg="root",
                                    seg_arg="ROOT", tail=_FOLD)
        state, why = _ask(_scene(self._scene_dir(), reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("ADR-1081", why)

    # ── звено 3б: вердикт сегмента доходит до вердикта шага ─────────────────
    def test_a_verdict_that_goes_nowhere_is_not_satisfied(self):
        """«Нашли и никто не действует» — ровно класс ADR-345, он же и здесь."""
        reader = FAKE_READER.format(import_line=_IMPORT, census_arg="root",
                                    seg_arg="root", tail="return 0")
        state, why = _ask(_scene(self._scene_dir(), reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("max", why)

    def test_a_result_not_split_into_lines_and_code_is_not_satisfied(self):
        reader = FAKE_READER.format(import_line=_IMPORT, census_arg="root",
                                    seg_arg="root", tail=_FOLD)
        reader = reader.replace("    lines, hook_code = hook_class_segment(root)\n",
                                "    pair = hook_class_segment(root)\n"
                                "    hook_code = pair[1]\n")
        state, why = _ask(_scene(self._scene_dir(), reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)

    # ── звено 4: храповик, и он НЕ избыточен ────────────────────────────────
    def test_the_only_form_that_fools_the_textual_detector_is_caught(self):
        """ЕДИНСТВЕННАЯ различающая сцена класса: AST видит ввоз, регулярка — нет.

        Без четвёртого звена проба была бы зелена ровно там, где прибор остаётся
        сиротой: `from scripts . hook_arg_mutation_census import …` — тот же
        модуль для AST и ни одна из пяти форм `wiring_patterns` для детектора.
        """
        reader = FAKE_READER.format(import_line=_SPACED_IMPORT, census_arg="root",
                                    seg_arg="root", tail=_FOLD)
        root = _scene(self._scene_dir(), reader=reader, tool_is_entrypoint=True)
        state, why = _ask(root)
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("сиротой", why)

    def test_a_name_written_into_the_baseline_is_refused(self):
        """Дописать имя в базу — запрещено (инв. #16), и проба это ловит."""
        root = _scene(self._scene_dir(), baseline=("hook_arg_mutation_census",))
        state, why = _ask(root)
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("инв. #16", why)


class TestLiveTree(unittest.TestCase):
    """Живое дерево — доставляемые байты, без единой правки сцены.

    Цена названа вслух: дочерний `pytest --collect-only` прибора ~11 с плюс
    ~29 с храповика неподключённых скриптов. Это не бесплатная проба, и молчать
    об этом было бы нечестно — шаг 0-офис платит её, пока карточка открыта.
    """

    def test_the_live_tree_satisfies_the_criterion(self):
        state, why = ca.PROBES[_PROBE](None, repo_root=str(_REPO_ROOT))
        self.assertEqual(state, ca.SATISFIED, why)
        self.assertIn("шаг 1г зовёт ОБЕ двери", why)

    def test_the_reader_is_the_step_that_can_name_its_tree(self):
        """Хозяин выбран по ПРЕДМЕТУ, и выбор перемеряется, а не берётся из прозы.

        Шаг 1г — единственный объявленный шаг цикла, поднимающий долгий дочерний
        прогон, и единственный, умеющий НАЗВАТЬ дерево (ADR-933/926). Повесить
        перепись на любой другой шаг значило бы родить второго члена ТОГО класса.
        """
        import importlib.util
        import sys
        name = "spa_delivery_tree_census_for_wiring"
        tool = _REPO_ROOT / "scripts" / "delivery_tree_input_census.py"
        spec = importlib.util.spec_from_file_location(name, tool)
        assert spec and spec.loader, tool
        mod = importlib.util.module_from_spec(spec)
        # Регистрация ДО исполнения: `dataclasses` разрешает аннотации через
        # `sys.modules[cls.__module__]`, и без неё прибор падает на СВОЁМ ввозе.
        sys.modules[name] = mod
        self.addCleanup(sys.modules.pop, name, None)
        spec.loader.exec_module(mod)
        measured = mod.measure(_REPO_ROOT)
        long_run = {s.step: s.verdict for s in measured.steps
                    if s.verdict != "NO_LONG_RUN"}
        self.assertEqual(
            long_run, {"scripts/import_time_anchor_bombs.py": "NAMEABLE"},
            f"состав шагов с долгим прогоном сменился: {long_run}")
        self.assertEqual([s.step for s in measured.subject], [],
                         "проводка родила нового члена класса ADR-933")


if __name__ == "__main__":
    unittest.main()


class TestSegmentBehaviour(unittest.TestCase):
    """Поведение НАСТОЯЩЕГО сегмента шага 1г, а не только его форма."""

    def test_the_real_segment_refuses_an_unreadable_tree(self):
        """Дерева нет ⇒ код 2 с НАЗВАННОЙ причиной, а не ноль.

        Молчание здесь было бы fail-OPEN: «перепись не выполнена» стало бы
        неотличимо от «членов класса нет».
        """
        import importlib.util
        import sys
        name = "spa_step_1g_for_wiring"
        tool = _REPO_ROOT / "scripts" / "import_time_anchor_bombs.py"
        spec = importlib.util.spec_from_file_location(name, tool)
        assert spec and spec.loader, tool
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        self.addCleanup(sys.modules.pop, name, None)
        spec.loader.exec_module(mod)
        lines, code = mod.hook_class_segment(Path("/нет-такого-дерева-c1370"))
        self.assertEqual(code, 2, lines)
        self.assertTrue(any("НЕ ИЗМЕРЕНО" in line for line in lines), lines)
        self.assertTrue(any("дерево под замером" in line for line in lines), lines)

    def test_a_prober_that_raises_is_the_third_outcome_too(self):
        """ВТОРАЯ дорога к «НЕ ИЗМЕРЕНО»: прибор не ввёзся или УПАЛ.

        Сцена выше идёт НОРМАЛЬНЫМ путём — замер честно отвечает `unmeasured` о
        нечитаемом дереве, и ветка `except` при этом НЕ ИСПОЛНЯЕТСЯ. Мутация
        «подменить отказ нулём» поэтому ВЫЖИВАЛА при зелёной соседней сцене: у
        ветки не было сцены вовсе (дословно урок #1202 — выживший указывает на
        дыру СЦЕНЫ, а не на код). Прибор подменяется в `sys.modules`, потому что
        читатель ввозит его ВНУТРИ функции, то есть в момент зова.
        """
        import importlib.util
        import sys
        import types
        name = "spa_step_1g_raising"
        tool = _REPO_ROOT / "scripts" / "import_time_anchor_bombs.py"
        spec = importlib.util.spec_from_file_location(name, tool)
        assert spec and spec.loader, tool
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        self.addCleanup(sys.modules.pop, name, None)
        spec.loader.exec_module(mod)

        fake = types.ModuleType("scripts.hook_arg_mutation_census")

        def _boom(*a, **k):
            raise RuntimeError("прибор упал на сцене")

        fake.census = _boom
        fake.report = _boom
        previous = sys.modules.get("scripts.hook_arg_mutation_census")
        sys.modules["scripts.hook_arg_mutation_census"] = fake

        def _restore():
            if previous is None:
                sys.modules.pop("scripts.hook_arg_mutation_census", None)
            else:
                sys.modules["scripts.hook_arg_mutation_census"] = previous
        self.addCleanup(_restore)

        lines, code = mod.hook_class_segment(_REPO_ROOT)
        self.assertEqual(code, 2, lines)
        self.assertTrue(any("перепись хуков не выполнена" in line for line in lines),
                        lines)
        self.assertTrue(any("RuntimeError" in line for line in lines), lines)


class TestSecondCall(unittest.TestCase):
    """Два зова одной двери — два места разойтись, и мерка это ловит."""

    def test_two_calls_of_the_same_door_are_refused(self):
        box = TemporaryDirectory()
        self.addCleanup(box.cleanup)
        reader = FAKE_READER.format(import_line=_IMPORT, census_arg="root",
                                    seg_arg="root", tail=_FOLD)
        reader = reader.replace(
            "    return out + err, code\n",
            "    again = census(root)\n    return out + err + [str(again)], code\n")
        state, why = _ask(_scene(Path(box.name) / "scene", reader=reader))
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("РОВНО", why)
