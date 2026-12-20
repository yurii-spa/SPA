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


class AxisRodTest(unittest.TestCase):
    """ADR-1317: РОД вердикта оси спрашивается, а не знается наизусть.

    Производитель проставляет ось ФАЙЛА полем ``file_axis``, а в отчёт ехало только
    поле ``axis`` — то же, под которым едет ось ПОЛЯ. Два рода вердикта под одним
    ярлыком: перемерить, какой из них перед тобой, читатель мог, только ЗНАЯ наизусть,
    какие из четырёх имён файловые.
    """

    def _report(self, tmp: str):
        root = _scene(tmp)
        return lsc.run(root=root, data_dir=os.path.join(root, "data"))

    def test_the_roles_of_the_axes_partition_the_declared_four(self):
        """Роли объявлены производителем и делят ровно объявленные оси."""
        with tempfile.TemporaryDirectory() as tmp:
            cov = self._report(tmp)["coverage"]
        of_file, of_field = cov["axes_of_file"], cov["axes_of_field"]
        self.assertEqual(len(of_file) + len(of_field), len(lsc.AXES),
                         "роли не делят объявленные оси: ось не может быть ни "
                         "свойством и файла, и поля, ни ничьим")
        self.assertEqual(set(of_file) | set(of_field), set(lsc.AXES))
        self.assertEqual(set(of_file) & set(of_field), set())
        self.assertTrue(of_file and of_field, f"пустая роль: {of_file} / {of_field}")

    def test_the_file_axis_vocabulary_is_the_one_enumerate_surface_assigns(self):
        """Две копии имён сверяются ПОВЕДЕНИЕМ настоящего производителя.

        Литерал у места присваивания НАМЕРЕННЫЙ (перепись одного хопа имени константы
        не разрешает, и подстановка имени унесла бы род вердикта в «НЕ РАЗОБРАНО»).
        Цена литерала — вторая копия словаря, и держит её этот контроль, а не вера.
        """
        with tempfile.TemporaryDirectory() as tmp:
            data = os.path.join(tmp, "data")
            os.makedirs(os.path.join(data, "nested"))
            Path(os.path.join(data, "nested", "a.json")).write_text("{}", encoding="utf-8")
            Path(os.path.join(data, "b.jsonl")).write_text("{}\n", encoding="utf-8")
            Path(os.path.join(data, "c.json")).write_text("{}", encoding="utf-8")
            got = {a["rel"]: a["file_axis"]
                   for a in lsc.enumerate_surface(data)["artifacts"]}
        self.assertEqual(got[os.path.join("nested", "a.json")], lsc.AXIS_NESTED)
        self.assertEqual(got["b.jsonl"], lsc.AXIS_NOT_JSON)
        self.assertIsNone(got["c.json"], "у файла, который дверь видит, оси ФАЙЛА нет")
        for axis in (lsc.AXIS_NESTED, lsc.AXIS_NOT_JSON):
            self.assertIn(axis, lsc.FILE_AXES)

    def test_the_file_verdict_travels_under_its_own_name(self):
        """Записи производителя доезжают ЦЕЛИКОМ, и у каждой строки есть своя."""
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        self.assertTrue(doc["rows"], "строк нет — судить нечего")
        records = {a["rel"]: a for a in doc["surface_artifacts"]}
        of_file = doc["coverage"]["axes_of_file"]
        for row in doc["rows"]:
            rec = records.get(row["artifact"])
            self.assertIsNotNone(rec, f"{row['artifact']}: записи производителя нет")
            self.assertIn("file_axis", rec,
                          f"{row['artifact']}: вердикт оси ФАЙЛА не объявлен под своим "
                          "именем — род печатной оси можно только угадать")
            if rec["file_axis"] is None:
                self.assertNotIn(row["axis"], of_file,
                                 f"{row['artifact']}: строка без вердикта файла носит "
                                 "ФАЙЛОВУЮ ось")
            else:
                self.assertEqual(row["axis"], rec["file_axis"],
                                 f"{row['artifact']}: под одним именем едут два разных "
                                 "ответа")

    def test_an_unread_artifact_names_not_measured_instead_of_a_dash(self):
        """Убийца мутации «прочерк вместо НЕ ИЗМЕРЕНО» (инв. #17).

        У непрочитанного артефакта ВЕРХНЕГО уровня ось файла пуста, а ось ПОЛЯ не
        мерилась вовсе. Прежняя редакция печатала прочерк, и он был неотличим от
        «файл дверь видит, слепоты файла нет».
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            Path(os.path.join(root, "data", "scene_top_torn.json")).write_text(
                "{не json", encoding="utf-8")
            doc = lsc.run(root=root, data_dir=os.path.join(root, "data"))
        rows = {r["artifact"]: r for r in doc["rows"]}
        self.assertIn("scene_top_torn.json", rows)
        records = {a["rel"]: a for a in doc["surface_artifacts"]}
        self.assertIsNone(records["scene_top_torn.json"]["file_axis"])
        self.assertEqual(rows["scene_top_torn.json"]["axis"], lsc.UNMEASURED,
                         "ось непрочитанного артефакта обязана быть ОТДЕЛЬНЫМ значением, "
                         "а не прочерком, который читается как измеренное отсутствие")
        self.assertNotIn("-", {r["axis"] for r in doc["rows"]})

    # ── дверь ЧИТАТЕЛЯ: исходы различимы, и каждый проверен в обе стороны ──────

    def test_the_rod_is_named_on_a_whole_report(self):
        """Обратная половина: на целом отчёте род НАЗВАН у каждой строки."""
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        rods: dict = {}
        for row in doc["rows"]:
            rod, axis, why = ca._surface_axis_rod(doc, row)
            self.assertIsNone(why, f"{row['artifact']}: {why}")
            self.assertEqual(axis, row["axis"])
            rods[rod] = rods.get(rod, 0) + 1
        self.assertTrue(rods.get("file"), f"род ФАЙЛА не засвидетельствован: {rods}")
        self.assertTrue(rods.get("field"), f"род ПОЛЯ не засвидетельствован: {rods}")

    def test_a_report_without_declared_roles_is_unmeasured_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        row = doc["rows"][0]
        doc["coverage"].pop("axes_of_file")
        rod, _axis, why = ca._surface_axis_rod(doc, row)
        self.assertIsNone(rod)
        self.assertIn("НЕ ОБЪЯВИЛ роли", why)

    def test_a_report_without_the_producers_records_is_unmeasured(self):
        """Дословно состояние ДО ADR-1317: вердикт есть, в отчёт он не доезжает."""
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        row = doc["rows"][0]
        doc.pop("surface_artifacts")
        rod, _axis, why = ca._surface_axis_rod(doc, row)
        self.assertIsNone(rod)
        self.assertIn("не доехал под своим именем", why)

    def test_a_record_without_the_file_verdict_is_unmeasured_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        row = doc["rows"][0]
        for rec in doc["surface_artifacts"]:
            if rec["rel"] == row["artifact"]:
                rec.pop("file_axis")
        rod, _axis, why = ca._surface_axis_rod(doc, row)
        self.assertIsNone(rod)
        self.assertIn("не объявлен под своим именем", why)

    def test_an_artifact_absent_from_the_records_is_unmeasured(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        row = dict(doc["rows"][0], artifact="артефакта, которого нет.json")
        rod, _axis, why = ca._surface_axis_rod(doc, row)
        self.assertIsNone(rod)
        self.assertIn("не известно", why)

    def test_a_field_row_wearing_a_file_axis_is_a_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        of_file = doc["coverage"]["axes_of_file"]
        row = next(r for r in doc["rows"]
                   if _record_of(doc, r["artifact"])["file_axis"] is None)
        rod, _axis, why = ca._surface_axis_rod(doc, dict(row, axis=of_file[0]))
        self.assertIsNone(rod)
        self.assertIn("СПОРИТ", why)

    def test_a_file_row_whose_printed_axis_disagrees_is_a_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        of_file = doc["coverage"]["axes_of_file"]
        row = next(r for r in doc["rows"]
                   if _record_of(doc, r["artifact"])["file_axis"] == of_file[0])
        rod, _axis, why = ca._surface_axis_rod(doc, dict(row, axis=of_file[1]))
        self.assertIsNone(rod)
        self.assertIn("СПОРИТ", why)

    def test_a_file_verdict_outside_the_declared_vocabulary_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        row = doc["rows"][0]
        _record_of(doc, row["artifact"])["file_axis"] = "ось, которой нет"
        rod, _axis, why = ca._surface_axis_rod(doc, row)
        self.assertIsNone(rod)
        self.assertIn("не из объявленного", why)

    def test_the_rod_door_never_raises_on_a_report_of_the_wrong_kind(self):
        """Отчёт не того рода — тоже отсутствие наблюдения, а не падение пробы."""
        for junk in (None, [], "строка", {"coverage": "не словарь"},
                     {"coverage": {"axes_of_file": [], "axes_of_field": []},
                      "surface_artifacts": "не список"}):
            rod, _axis, why = ca._surface_axis_rod(
                junk, {"axis": "nested", "artifact": "a.json"})
            self.assertIsNone(rod)
            self.assertIsNotNone(why)

    def test_the_printed_report_names_the_roles(self):
        """Человек тоже читатель: роли обязаны быть НАПЕЧАТАНЫ, а не только в JSON."""
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as tmp:
            doc = self._report(tmp)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            lsc._print(doc, True, True)
        printed = buf.getvalue()
        self.assertIn("свойство ФАЙЛА", printed)
        for axis in doc["coverage"]["axes_of_file"]:
            self.assertIn(axis, printed)

    def test_the_probe_calls_the_rod_door(self):
        """Проводка меряется AST: записка о двери дверью не является."""
        import ast
        import inspect

        tree = ast.parse(inspect.getsource(ca.PROBES[PROBE]))
        called = {n.func.id for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("_surface_axis_rod", called,
                      "проба не ЗОВЁТ дверь рода — вердикт `file_axis` снова никем не "
                      "читается, и перепись ADR-1315 назовёт его предметом верно")

    def test_the_reader_asks_the_verdict_by_its_own_name(self):
        """Читатель индексирует ИМЕННО `file_axis`, а не соседнее поле.

        Это и есть то, чем перепись одного хопа отличает «ключ читают» от «ключ
        объявлен и мёртв»: читатель, спросивший соседнее имя, её вердикт не меняет.
        """
        import ast
        import inspect

        tree = ast.parse(inspect.getsource(ca._surface_axis_rod))
        keys = {n.slice.value for n in ast.walk(tree)
                if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant)
                and isinstance(n.slice.value, str)}
        self.assertIn("file_axis", keys)


def _record_of(doc, rel: str):
    return next(a for a in doc["surface_artifacts"] if a["rel"] == rel)


class AxisRodTornLinkTest(unittest.TestCase):
    """Звено рода рвётся в КОПИИ настоящего прибора — проба обязана его назвать."""

    def _red(self, old: str, new: str, *, label: str):
        with tempfile.TemporaryDirectory() as tmp:
            mod = _torn(tmp, old, new, label=label)
            root = _scene(tmp)
            with _Substituted(mod):
                st, why = _probe(repo_root=root,
                                 data_dir=os.path.join(root, "data"))
        self.assertEqual(st, ca.NOT_SATISFIED, f"{label}: {st} — {why}")
        self.assertIn("РОД вердикта оси", why, f"{label}: звено не названо — {why}")
        return why

    def test_dropping_the_producers_records_from_the_report_is_caught(self):
        why = self._red('        "surface_artifacts": surface["artifacts"],', "",
                        label="no_records")
        self.assertIn("не доехал под своим именем", why)

    def test_dropping_the_declared_roles_from_the_coverage_is_caught(self):
        why = self._red('            "axes_of_file": list(FILE_AXES),', "",
                        label="no_roles")
        self.assertIn("НЕ ОБЪЯВИЛ роли", why)

    def test_an_unread_row_lying_about_its_axis_is_caught(self):
        """Настоящий вред класса: оба имени настоящие, ярлык один.

        Строка НЕПРОЧИТАННОГО артефакта несёт ось ФАЙЛА, обычная — ось ПОЛЯ. Назови
        здесь имя ПОЛЕВОЙ оси, и все четыре оси останутся непустыми: звено 1 зелено,
        а под одним ярлыком поедут два разных ответа.
        """
        why = self._red('                         "axis": art["file_axis"] or UNMEASURED,',
                        '                         "axis": "inside_list",',
                        label="unread_row_lies")
        self.assertIn("СПОРИТ", why)

    def test_a_role_vocabulary_that_swallows_the_field_axes_is_caught(self):
        """Словарь ролей, объявивший файловыми ВСЕ оси, различать перестаёт."""
        why = self._red("FILE_AXES: Tuple[str, ...] = (AXIS_NESTED, AXIS_NOT_JSON)",
                        "FILE_AXES: Tuple[str, ...] = AXES", label="roles_swallowed")
        self.assertTrue("СПОРИТ" in why or "не засвидетельствован" in why, why)


if __name__ == "__main__":
    unittest.main()
