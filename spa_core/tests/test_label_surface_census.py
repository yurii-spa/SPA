"""Контроль прибора ADR-1197 и пробы `label_surface_blindspot_population_is_measured`.

Каждый тест — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: звено рвётся в ОДНОРАЗОВОЙ КОПИИ настоящего
прибора (а не в подражании ему), и проба обязана покраснеть С НАЗВАННЫМ ЗВЕНОМ.
Обратная половина есть у каждого звена: на целом приборе проба зелена, и ни одно
звено не зеленеет от глухой двери, которая отвергает всё подряд.

Почему копия, а не подмена функции — дословно та же причина, что у контроля ADR-1196:
проба спрашивает ИСХОД прибора, и подмена одной функции в памяти проверяла бы
ПРОВОДКУ, а не вердикт.

Литеральных дат в файле нет намеренно: у прибора нет ни одного вопроса о свежести,
поэтому инъекция часов ему не нужна, а литеральная дата была бы бомбой без предмета
(`.claude/rules/deployment.md`, § КАЛЕНДАРЬ).
"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

from spa_core.analytics import label_surface_census as lsc
from spa_core.analytics import release_stage_census as rsc
from spa_core.monitoring import card_acceptance as ca

PROBE = "label_surface_blindspot_population_is_measured"
SOURCE = Path(lsc.__file__)
NESTED_VERDICT = os.path.join("nested", "scene_verdict.json")
TORN_ARTIFACT = os.path.join("nested", "scene_torn.json")


def _probe(**kw):
    return ca.PROBES[PROBE](None, **kw)


def _scene(tmp: str, *, body: str | None = None, broken: bool = False) -> str:
    """Сцена строится ДВЕРЬЮ САМОЙ ПРОБЫ, а не её повторением здесь.

    Своя копия сцены разошлась бы с пробой молча — и тогда тест отвечал бы о дереве,
    которого проба не видела (класс трёх `ADAPTER_REGISTRY`).
    """
    return ca._label_surface_scene(
        tmp, body if body is not None else ca._SURFACE_SCENE_READER, broken=broken)


def _torn(tmp: str, old: str, new: str, *, label: str):
    """Одноразовая КОПИЯ настоящего прибора с ОДНОЙ заменой.

    Якорь обязан быть УНИКАЛЕН: заменить «что-нибудь похожее» значило бы рвать не то
    звено, и мутация «не применена» читалась бы как «убита».
    """
    src = SOURCE.read_text(encoding="utf-8")
    if src.count(old) != 1:
        raise AssertionError(f"якорь {label} встречается {src.count(old)} раз(а), "
                             "а не ровно один — замена ушла бы не туда")
    path = os.path.join(tmp, f"torn_{label}.py")
    Path(path).write_text(src.replace(old, new), encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"torn_lsc_{label}", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Substituted:
    """Прибор подменён в `sys.modules` И в АТРИБУТЕ пакета — на время сцены.

    Подменять надо ОБА места: `from pkg import leaf` читает атрибут пакета, а не
    `sys.modules`. И возврат живёт в `__exit__`, а не «потом»: подмена, пережившая
    сцену, глушит контроль у СОСЕДА по процессу (`.claude/rules/deployment.md`,
    § «СОСЕД ПО ПРОЦЕССУ»).
    """

    PKG = "spa_core.analytics"
    LEAF = "label_surface_census"
    NAME = f"{PKG}.{LEAF}"

    def __init__(self, module) -> None:
        self.module = module

    def __enter__(self):
        import spa_core.analytics as pkg
        self.pkg = pkg
        self.had_sys = self.NAME in sys.modules
        self.saved_sys = sys.modules.get(self.NAME)
        self.had_attr = hasattr(pkg, self.LEAF)
        self.saved_attr = getattr(pkg, self.LEAF, None)
        if self.module is None:
            sys.modules[self.NAME] = None  # type: ignore[assignment]
            if self.had_attr:
                delattr(pkg, self.LEAF)
        else:
            sys.modules[self.NAME] = self.module
            setattr(pkg, self.LEAF, self.module)
        return self.module

    def __exit__(self, *exc) -> None:
        if self.had_sys:
            sys.modules[self.NAME] = self.saved_sys  # type: ignore[assignment]
        else:
            sys.modules.pop(self.NAME, None)
        if self.had_attr:
            setattr(self.pkg, self.LEAF, self.saved_attr)
        elif hasattr(self.pkg, self.LEAF):
            delattr(self.pkg, self.LEAF)
        return None


class LiveProberTest(unittest.TestCase):
    """Обратная половина: ЦЕЛЫЙ прибор отвечает, и отвечает про предмет."""

    def test_the_whole_prober_satisfies_the_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            st, why = _probe(repo_root=root, data_dir=os.path.join(root, "data"))
        self.assertEqual(st, ca.SATISFIED, why)
        self.assertIn("ВИЛКА", why)

    def test_the_surface_is_wider_than_the_canonical_door(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            doc = lsc.run(root=root, data_dir=os.path.join(root, "data"))
        self.assertGreater(doc["coverage"]["artifacts_enumerated"],
                           doc["coverage"]["canonical_artifacts_scanned"])
        for axis in lsc.AXES:
            self.assertTrue(doc["by_axis"].get(axis),
                            f"ось {axis} молчит на нарочно построенной сцене: "
                            f"{doc['by_axis']}")

    def test_a_top_level_artifact_stays_the_subject_of_the_canonical_door(self):
        """Предмет есть РАЗНОСТЬ. Иначе один класс считался бы дважды."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            doc = lsc.run(root=root, data_dir=os.path.join(root, "data"))
        self.assertNotIn("scene_top.json", {r["artifact"] for r in doc["rows"]})
        self.assertIn(NESTED_VERDICT, {r["artifact"] for r in doc["rows"]})

    def test_a_written_only_artifact_is_not_a_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body=ca._SURFACE_SCENE_WRITER_ONLY)
            doc = lsc.run(root=root, data_dir=os.path.join(root, "data"))
        self.assertEqual([r["artifact"] for r in doc["members"]], [])

    def test_an_unread_artifact_is_named_and_lifts_the_upper_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean_root = _scene(tmp)
            clean = lsc.run(root=clean_root,
                            data_dir=os.path.join(clean_root, "data"))
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, broken=True)
            torn = lsc.run(root=root, data_dir=os.path.join(root, "data"))
        self.assertIn(TORN_ARTIFACT, torn["unasked"])
        self.assertGreater(torn["subject_high"], clean["subject_high"])

    def test_a_missing_data_dir_refuses_instead_of_answering_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            with self.assertRaises(lsc.Refused):
                lsc.run(root=root, data_dir=os.path.join(tmp, "no-such-dir"))

    def test_an_unparsable_now_refuses_instead_of_falling_back_to_the_clock(self):
        _, why = lsc.parse_now("не дата")
        self.assertIsNotNone(why)
        self.assertEqual(lsc.main(["--now", "не дата"]), 2)


class IdentityOrderTest(unittest.TestCase):
    """Порядок звеньев: «нечем измерить» стои́т ПОСЛЕ того, что измерить ЕСТЬ чем."""

    ART = {"rel": "a/ledger.jsonl", "basename": "ledger.jsonl", "nested": True,
           "suffix": ".jsonl", "file_axis": "not_json", "path": "/dev/null"}
    MANY = {"ledger.jsonl": ["a/ledger.jsonl", "b/ledger.jsonl"]}

    def test_an_unnamed_basename_is_measured_even_when_ambiguous(self):
        """`not_named` — ответ О BASENAME, верный сразу обо ВСЕХ носителях."""
        saved = lsc.lbc.behaviour_of
        try:
            lsc.lbc.behaviour_of = lambda _b, _m: {
                "kind": "not_named", "reason": "на money-path имени нет вовсе",
                "readers": [], "writers": []}
            out = lsc.attributed_behaviour(self.ART, {}, set(), self.MANY)
        finally:
            lsc.lbc.behaviour_of = saved
        self.assertEqual(out["kind"], "not_named")

    def test_a_declared_only_basename_is_measured_even_when_ambiguous(self):
        saved = lsc.lbc.behaviour_of
        try:
            lsc.lbc.behaviour_of = lambda _b, _m: {
                "kind": "declared_only", "reason": "двери ЧТЕНИЯ при имени нет",
                "readers": [], "writers": []}
            out = lsc.attributed_behaviour(self.ART, {}, set(), self.MANY)
        finally:
            lsc.lbc.behaviour_of = saved
        self.assertEqual(out["kind"], "declared_only")

    def test_a_read_basename_with_bare_evidence_is_unmeasured_when_ambiguous(self):
        saved = lsc.lbc.behaviour_of
        try:
            lsc.lbc.behaviour_of = lambda _b, _m: {
                "kind": "verdict_reaches_a_decision", "reason": "читают",
                "readers": [{"module": "m.py", "door": "_read_json",
                             "evidence": "литерал 'ledger.jsonl'"}],
                "writers": []}
            out = lsc.attributed_behaviour(self.ART, {}, set(), self.MANY)
        finally:
            lsc.lbc.behaviour_of = saved
        self.assertEqual(out["kind"], lsc.UNMEASURED)
        self.assertIn("тождество неоднозначно", out["reason"])

    def test_a_reader_naming_the_path_resolves_the_ambiguity_by_measurement(self):
        saved = lsc.lbc.behaviour_of
        try:
            lsc.lbc.behaviour_of = lambda _b, _m: {
                "kind": "verdict_reaches_a_decision", "reason": "читают",
                "readers": [{"module": "m.py", "door": "_read_json",
                             "evidence": "литерал 'data/a/ledger.jsonl'"}],
                "writers": []}
            out = lsc.attributed_behaviour(self.ART, {}, set(), self.MANY)
        finally:
            lsc.lbc.behaviour_of = saved
        self.assertEqual(out["kind"], "verdict_reaches_a_decision")

    def test_a_reader_naming_another_path_does_not_attribute_the_namesake(self):
        saved = lsc.lbc.behaviour_of
        try:
            lsc.lbc.behaviour_of = lambda _b, _m: {
                "kind": "verdict_reaches_a_decision", "reason": "читают",
                "readers": [{"module": "m.py", "door": "_read_json",
                             "evidence": "литерал 'data/b/ledger.jsonl'"}],
                "writers": []}
            out = lsc.attributed_behaviour(self.ART, {}, set(), self.MANY)
        finally:
            lsc.lbc.behaviour_of = saved
        self.assertEqual(out["kind"], "not_named")
        self.assertIn("однофамильца", out["reason"])


class TornLinkTest(unittest.TestCase):
    """Каждое звено рвётся в КОПИИ настоящего прибора, и проба обязана это назвать."""

    def _red(self, old: str, new: str, *, label: str, expect: str):
        with tempfile.TemporaryDirectory() as tmp:
            mod = _torn(tmp, old, new, label=label)
            root = _scene(tmp)
            with _Substituted(mod):
                st, why = _probe(repo_root=root,
                                 data_dir=os.path.join(root, "data"))
        self.assertEqual(st, ca.NOT_SATISFIED, f"{label}: {st} — {why}")
        self.assertIn(expect, why, f"{label}: звено не названо — {why}")
        return why

    def test_a_non_recursive_enumeration_is_caught(self):
        self._red('for path in sorted(d.rglob("*")):',
                  'for path in sorted(d.glob("*")):',
                  label="not_recursive", expect="оси слепоты")

    def test_dropping_the_non_json_forms_is_caught(self):
        self._red('NOT_JSON_SUFFIXES: Tuple[str, ...] = (".jsonl",)',
                  'NOT_JSON_SUFFIXES: Tuple[str, ...] = ()',
                  label="no_jsonl", expect="оси слепоты")

    def test_not_descending_into_lists_is_caught(self):
        self._red("""    elif isinstance(node, list):
        for val in node:""",
                  """    elif isinstance(node, list):
        for val in []:""",
                  label="no_lists", expect="оси слепоты")

    def test_cutting_the_walk_at_the_canonical_depth_is_caught(self):
        self._red("WALK_DEPTH = 12", "WALK_DEPTH = 2",
                  label="shallow_walk", expect="оси слепоты")

    def test_counting_the_canonical_surface_too_is_caught(self):
        """Предмет есть РАЗНОСТЬ, и держит её сверка с ПОЛЯМИ канона.

        Якорь здесь — именно она, а не ось `visible_to_the_canonical_door`: ту
        проверку замер объявил ЭКВИВАЛЕНТНОЙ (см.
        `test_the_axis_guard_is_measured_equivalent_to_the_field_guard`), и
        требовать от пробы реакции на снятие избыточной защиты значило бы просить
        её покраснеть на состоянии, которое ничего не меняет.
        """
        self._red('            if (art["rel"], f["key"]) in canon["fields"]:\n'
                  "                continue",
                  '            if (art["rel"], f["key"]) in set():\n'
                  "                continue",
                  label="not_a_difference", expect="РАЗНОСТЬ")

    def test_dropping_the_unasked_from_the_fork_is_caught(self):
        self._red('"subject_high": len(members) + len(doubt) + len(unasked),',
                  '"subject_high": len(members) + len(doubt),',
                  label="scalar_fork", expect="ЧИСЛОМ")

    def test_forgetting_to_name_the_unasked_is_caught(self):
        self._red("    unasked = sorted(", "    unasked = [] and sorted(",
                  label="unasked_named", expect="НЕ СПРОШЕННОЕ")

    def test_losing_the_known_door_verdict_is_caught(self):
        self._red('"known_door": {"artifact": canon_door_artifact, '
                  '"verdict": door_verdict},',
                  '"known_door": {},',
                  label="no_known_door", expect="известной двери")

    def test_a_behaviour_blind_to_readers_is_caught(self):
        """Обратная сторона: прибор, не различающий читателя, тоже краснеет."""
        self._red("    behaviour = lbc.behaviour_of(art[\"basename\"], money)\n"
                  '    if behaviour["kind"] != "verdict_reaches_a_decision":',
                  "    behaviour = {\"kind\": \"not_named\", \"reason\": \"слепота\",\n"
                  "                 \"readers\": [], \"writers\": []}\n"
                  '    if behaviour["kind"] != "verdict_reaches_a_decision":',
                  label="blind_behaviour", expect="РАЗЛИЧАЕТ")

    def test_a_silent_walk_ceiling_is_caught(self):
        """«Полей глубже нет» и «глубже не смотрели» обязаны быть различимы."""
        self._red("    if depth > WALK_DEPTH:\n        return out, True",
                  "    if depth > WALK_DEPTH:\n        return out, False",
                  label="silent_ceiling", expect="НЕ СПРОШЕННОЕ")

    def test_dissolving_the_canon_divergence_into_an_axis_is_caught(self):
        """Улика о КАНОНЕ — отдельный исход, а не пятая ось слепоты."""
        self._red('                axis = "canon_missed_its_own"',
                  '                axis = "nested"',
                  label="canon_divergence", expect="расхождение с каноном")

    def test_an_oversized_artifact_dropped_from_the_fork_is_caught(self):
        self._red('| set(surface["too_big"]) | set(truncated_walk)',
                  "| set() | set(truncated_walk)",
                  label="too_big_dropped", expect="НЕ СПРОШЕННОЕ")

    def test_a_prober_with_its_own_label_vocabulary_is_caught(self):
        """Ярлык судится ОБЪЯВЛЕННЫМ словарём, а не подстановкой «заявление»."""
        self._red('            kind, ev = lbc.classify_label(f["value"], '
                  'f["key"].split(".")[-1])',
                  '            kind, ev = ("claims_not_deciding", "своя копия")',
                  label="own_vocabulary", expect="ОБЪЯВЛЕННЫМ словарём")

    def test_a_prober_that_calls_every_artifact_read_is_caught(self):
        """Обратная половина у ПРОБЫ: писателя нельзя звать читателем."""
        self._red('    behaviour = lbc.behaviour_of(art["basename"], money)\n'
                  '    if behaviour["kind"] != "verdict_reaches_a_decision":',
                  '    behaviour = {"kind": "verdict_reaches_a_decision",\n'
                  '                 "reason": "всех зовём читателями", "readers": [],\n'
                  '                 "writers": []}\n'
                  '    if behaviour["kind"] != "verdict_reaches_a_decision":',
                  label="everything_read", expect="РАЗЛИЧАЕТ")

    def test_a_fork_that_rises_without_naming_the_file_is_caught(self):
        """Вилка выросла, а имени в перечне нет — число без улики."""
        self._red('        "doubt": doubt, "unasked": unasked,',
                  '        "doubt": doubt, "unasked": [],',
                  label="fork_without_names", expect="НЕ СПРОШЕННОЕ")

    def test_a_prober_that_stops_naming_the_canonical_count_is_caught(self):
        """Сверка ШИРИНЫ держится на ЧИСЛЕ канона, и без него сверять нечем.

        Проверка «поверхность шире канона» логически следует из «все четыре оси
        непусты» (ось непуста ⇒ файл перечислен ⇒ канон его не видел), и ОДНИМ
        этим она была бы избыточной. Отличает её ровно то, что она спрашивает ЧИСЛО
        КАНОНА: прибор, переставший его печатать, сравнивать не даёт — и «шире» тогда
        не ответ, а умолчание.
        """
        self._red('            "canonical_artifacts_scanned": canon.get("scanned"),',
                  '            "canonical_artifacts_scanned": None,',
                  label="no_canon_count", expect="ШИРЕ канона")

    def test_an_absent_prober_is_a_definite_no_not_an_unknown(self):
        with _Substituted(None):
            st, why = _probe()
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("в дереве НЕТ", why)

    def test_a_prober_without_a_door_is_unmeasured_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            mod = _torn(tmp, "def attributed_behaviour(",
                        "def attributed_behaviour_RENAMED(",
                        label="no_door")
            with _Substituted(mod):
                st, why = _probe()
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("attributed_behaviour", why)


class CanonicalDoorsAreImportedNotCopiedTest(unittest.TestCase):
    """Словари и двери ВВОЗЯТСЯ. Вторая копия разошлась бы молча."""

    def test_the_key_vocabulary_is_the_canonical_one(self):
        self.assertIs(lsc.rsc.DECLARATION_KEY_RE, rsc.DECLARATION_KEY_RE)

    def test_the_prober_holds_no_key_regex_of_its_own(self):
        src = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("re.compile(r\"(^|_)(stage", src,
                         "прибор завёл СВОЙ словарь ключей объявления — разойдись он "
                         "с каноном, перепись называла бы полем то, чего канон полем "
                         "не считает")

    def test_the_canonical_walk_depth_is_read_not_retyped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            doc = lsc.run(root=root, data_dir=os.path.join(root, "data"))
        self.assertEqual(doc["coverage"]["canonical_walk_depth"], rsc.SCAN_DEPTH)
        self.assertGreater(doc["coverage"]["walk_depth"], rsc.SCAN_DEPTH)


if __name__ == "__main__":
    unittest.main()
