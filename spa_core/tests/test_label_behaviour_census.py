"""Контроль прибора ADR-1196 и пробы `label_behaviour_class_population_is_measured`.

Каждый тест — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: звено рвётся в ОДНОРАЗОВОЙ КОПИИ настоящего
прибора (а не в подражании ему), и проба обязана покраснеть С НАЗВАННЫМ ЗВЕНОМ. Обратная
половина есть у каждого звена: на целом приборе проба зелена, и ни одно звено не зеленеет
от глухой двери, которая отвергает всё подряд.

Почему копия, а не подмена функции. Проба спрашивает ИСХОД прибора. Подмени я у прибора
одну функцию в памяти — я проверил бы проводку, а не вердикт; порвать звено в КОПИИ
ИСХОДНИКА и ввезти её как модуль — единственная форма, в которой «прибор ослаблен» и
«проба это заметила» остаются разными утверждениями.

Литеральных дат в файле нет намеренно: отметки артефактов сцен выражены ВОЗРАСТОМ
(`_freshness.ts`), приём №2 из `.claude/rules/deployment.md` — у прибора нет вопроса о
свежести, поэтому инъекция часов ему не нужна, а литеральная дата была бы бомбой без
предмета.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from spa_core.analytics import label_behaviour_census as lbc
from spa_core.monitoring import card_acceptance as ca
from spa_core.tests._freshness import ts

PROBE = "label_behaviour_class_population_is_measured"
SOURCE = Path(lbc.__file__)

#: Модуль money-path сцены, который артефакт ЧИТАЕТ дверью чтения и прочитанное
#: ПОТРЕБЛЯЕТ (присваивает) — то есть вердикт доезжает до решения.
READER = """VERDICT_FILE = "scene_verdict.json"


def _read_json(base, name):
    import json
    import os
    with open(os.path.join(base, name), encoding="utf-8") as fh:
        return json.load(fh)


def decide(base):
    verdict = _read_json(base, VERDICT_FILE)
    return verdict.get("decision")
"""

#: Тот же артефакт, но money-path его только ПИШЕТ и объявляет в манифесте
#: производимого. «Называет» ≠ «читает»: считать это членом класса — завысить
#: население в сторону находки.
WRITER_ONLY = """from spa_core.utils.atomic import atomic_save

VERDICT_FILE = "scene_verdict.json"
PRODUCES = ("data/scene_verdict.json",)


def publish(base, doc):
    atomic_save(doc, base + "/" + VERDICT_FILE)
"""

#: Та же сцена, но читающая ещё и артефакт известной двери ADR-1194 — иначе на
#: герметичной сцене эта дверь была бы ВИДНА и НЕ ЧЛЕН, что для пробы годится, но
#: не показывает, что мера находит члена среди известных дверей.
READER_WITH_DOOR = READER + """

RATIONALE_FILE = "allocation_rationale.json"


def decide_from_rationale(base):
    rationale = _read_json(base, RATIONALE_FILE)
    return rationale.get("decision")
"""


def _scene(tmp: str, body: str, *, artifact: str = "scene_verdict.json",
           payload: dict | None = None, with_known_doors: bool = False) -> str:
    """Одноразовое дерево: money-path из одного модуля + каталог данных.

    ``with_known_doors`` кладёт в каталог артефакты известных дверей класса — иначе
    звено «известные двери видны» на ГЕРМЕТИЧНОЙ сцене отвечает `unmeasured` (и это
    верно: каталога с ними там нет), и проба до вердикта `satisfied` не доходит ни
    на целом приборе, ни на порванном. Сцена, в которой предмет недостижим, меряет
    не прибор, а саму себя.
    """
    root = os.path.join(tmp, "tree")
    mp = os.path.join(root, "spa_core", "paper_trading")
    os.makedirs(mp, exist_ok=True)
    with open(os.path.join(mp, "scene_decider.py"), "w", encoding="utf-8") as fh:
        fh.write(body)
    data = os.path.join(root, "data")
    os.makedirs(data, exist_ok=True)
    doc = payload if payload is not None else {
        "generated_at": ts(hours_ago=3), "mode": "SHADOW", "decision": "ACT"}
    with open(os.path.join(data, artifact), "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    if with_known_doors:
        for i, door in enumerate(lbc.KNOWN_DOORS):
            with open(os.path.join(data, door["artifact"]), "w", encoding="utf-8") as fh:
                json.dump({"generated_at": ts(hours_ago=4 + i),
                           "mode": "SHADOW" if i == 0 else "paper"}, fh)
    return root


def _torn(tmp: str, old: str, new: str, *, label: str):
    """Одноразовая КОПИЯ настоящего прибора с ОДНОЙ заменой. Якорь обязан быть
    УНИКАЛЕН: заменить «что-нибудь похожее» значило бы рвать не то звено."""
    src = SOURCE.read_text(encoding="utf-8")
    if src.count(old) != 1:
        raise AssertionError(f"якорь {label} встречается {src.count(old)} раз(а), "
                             "а не ровно один — замена ушла бы не туда")
    path = os.path.join(tmp, f"torn_{label}.py")
    Path(path).write_text(src.replace(old, new), encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"torn_lbc_{label}", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Substituted:
    """Прибор подменён в `sys.modules` НА ВРЕМЯ сцены и возвращён после.

    Возврат живёт в `__exit__`, а не «потом»: подмена, пережившая сцену, глушит
    контроль у СОСЕДА по процессу (`.claude/rules/deployment.md`, § «СОСЕД ПО
    ПРОЦЕССУ»).
    """

    PKG = "spa_core.analytics"
    LEAF = "label_behaviour_census"
    NAME = f"{PKG}.{LEAF}"

    def __init__(self, module) -> None:
        self.module = module
        self.saved_sys = None
        self.had_sys = False
        self.saved_attr = None
        self.had_attr = False

    def __enter__(self):
        import spa_core.analytics as pkg
        self.pkg = pkg
        # Подменять надо ОБА места. `from pkg import leaf` читает АТРИБУТ пакета, а
        # не `sys.modules`: первая редакция патчила только `sys.modules`, проба брала
        # НАСТОЯЩИЙ прибор, и девять «порванных звеньев» зеленели ответом о целом
        # приборе — ровно подмена предмета, против которой написан сам прибор.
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
        else:
            if hasattr(self.pkg, self.LEAF):
                delattr(self.pkg, self.LEAF)
        return None


def _probe_on(tmp: str, module) -> tuple:
    """Вердикт пробы при данном приборе и ГЕРМЕТИЧНОМ каталоге данных."""
    root = _scene(tmp, READER_WITH_DOOR, with_known_doors=True)
    with _Substituted(module):
        return ca.run_probe(PROBE, repo_root=root,
                            data_dir=os.path.join(root, "data"))


# ───────────────────────────── прибор: ось ЯРЛЫКА ─────────────────────────────

class LabelAxis(unittest.TestCase):
    def test_negation_is_not_a_claim(self):
        """`not_advisory` не есть заявление «ничего не двигал» — дефект ADR-1195."""
        for value in ("not_advisory", "non_shadow", "shadow_of_doubt"):
            kind, why = lbc.classify_label(value, "mode")
            self.assertNotEqual(kind, "claims_not_deciding", f"{value}: {why}")

    def test_real_claims_are_still_read(self):
        """Обратная половина: слова самих писателей читаются."""
        for value in ("SHADOW", "ADVISORY", "advisory", "dry_run_analytical"):
            kind, why = lbc.classify_label(value, "mode")
            self.assertEqual(kind, "claims_not_deciding", f"{value}: {why}")

    def test_execution_mode_key_speaks_about_the_channel_not_the_verdict(self):
        """`execution_mode='read_only_simulation'` — про КАНАЛ, не про силу вердикта.

        Замер 2026-12-06: так ошиблась ПЕРВАЯ редакция прибора — четыре находки из
        пяти были дефектом МЕРЫ, и все четыре в сторону НАХОДКИ.
        """
        kind, why = lbc.classify_label("read_only_simulation", "execution_mode")
        self.assertEqual(kind, "scope_only", why)

    def test_nested_key_speaks_about_its_subtree(self):
        kind, why = lbc.classify_label("shadow", "capital.mode")
        self.assertEqual(kind, "scope_only", why)

    def test_unknown_key_is_the_third_outcome(self):
        kind, why = lbc.classify_label("shadow", "whatever_mood")
        self.assertEqual(kind, "unmapped_key", why)

    def test_unknown_value_is_the_third_outcome(self):
        kind, why = lbc.classify_label("florbish", "mode")
        self.assertEqual(kind, "unmapped_label", why)


# ─────────────────────────── прибор: ось ПОВЕДЕНИЯ ────────────────────────────

class BehaviourAxis(unittest.TestCase):
    def test_a_money_path_reader_makes_a_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["members"], ["scene_verdict.json"])
        self.assertEqual(doc["population"], {"lower": 1, "upper": 1})

    def test_a_writer_only_module_is_not_a_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, WRITER_ONLY)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["members"], [])
        row = doc["rows"][0]
        self.assertEqual(row["behaviour_kind"], "declared_only", row["behaviour_reason"])

    def test_a_discarded_read_does_not_reach_a_decision(self):
        """Чтение, результат которого выброшен, до решения не доезжает ничем."""
        body = READER.replace("    verdict = _read_json(base, VERDICT_FILE)\n"
                              "    return verdict.get(\"decision\")",
                              "    _read_json(base, VERDICT_FILE)\n    return None")
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, body)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["members"], [])

    def test_the_report_carries_a_fork_and_a_named_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertIn("lower", doc["population"])
        self.assertIn("upper", doc["population"])
        for field in ("surface", "money_path", "data_dir", "repo_root"):
            self.assertTrue(doc["coverage"].get(field), field)


# ─────────────────────── прибор: известные двери класса ───────────────────────

class KnownDoors(unittest.TestCase):
    def test_blindness_to_a_present_artifact_is_a_refusal(self):
        """Артефакт ЛЕЖИТ, ярлыка прибор не нашёл ⇒ ОТКАЗ, а не «членов 0»."""
        door = lbc.KNOWN_DOORS[0]["artifact"]
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER, artifact=door,
                          payload={"generated_at": ts(hours_ago=1), "decision": "ACT"})
            with self.assertRaises(lbc.Refused) as caught:
                lbc.run(root=root, data_dir=os.path.join(root, "data"),
                        lineage_candidates=(root,))
        self.assertIn(door, str(caught.exception))

    def test_a_door_absent_from_the_data_dir_is_unmeasured_not_a_refusal(self):
        """Артефакта в каталоге НЕТ ⇒ это ответ о КАТАЛОГЕ, а не о приборе.

        Из worktree живого `data/` нет по построению, а git-канон `data/` заморожен:
        отказ здесь докладывал бы «критерий не выполнен» о замере, которому дали не
        тот каталог.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,))
        self.assertEqual(len(doc["known_doors_unmeasured"]), len(lbc.KNOWN_DOORS))
        self.assertEqual(doc["known_doors_asked"], len(lbc.KNOWN_DOORS))

    def test_not_asking_the_question_is_printed_not_implied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["known_doors_asked"], 0)
        self.assertEqual(doc["known_doors_declared"], len(lbc.KNOWN_DOORS))


# ─────────────────────────── проба: звенья и контроль ─────────────────────────

class ProbeLinks(unittest.TestCase):
    def test_the_whole_prober_satisfies_the_probe(self):
        """Обратная половина всех тестов ниже: на ЦЕЛОМ приборе проба зелена."""
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, lbc)
        self.assertEqual(verdict, ca.SATISFIED, why)

    def test_an_absent_prober_is_a_definite_no(self):
        """Прибора нет ⇒ `not_satisfied`, а НЕ `unmeasured`.

        «Население класса не мерит ничего» — определённое «нет»: предметом критерия
        является само существование меры.
        """
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, None)
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("label_behaviour_census", why)

    def test_a_substring_label_axis_is_caught(self):
        old = '''    if str(key) not in SELF_LABEL_KEYS:'''
        new = '''    if any(w in _normalise(value) for w in CLAIMS_NOT_DECIDING):
        return "claims_not_deciding", "ПОДСТРОКА (порванное звено)"
    if str(key) not in SELF_LABEL_KEYS:'''
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, _torn(tmp, old, new, label="substring"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("объявленным словарём", why)

    def test_a_deaf_label_axis_is_caught(self):
        """Глухая дверь зеленила бы первое звено — второе её ловит."""
        old = '''    if norm in CLAIMS_NOT_DECIDING:'''
        new = '''    if False and norm in CLAIMS_NOT_DECIDING:'''
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, _torn(tmp, old, new, label="deaf"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("настоящее заявление читается", why)

    def test_counting_a_mere_mention_as_a_reader_is_caught(self):
        old = '''    members = [r for r in rows if r["label_kind"] == "claims_not_deciding"
               and r["behaviour_kind"] == "verdict_reaches_a_decision"]'''
        new = '''    members = [r for r in rows if r["label_kind"] == "claims_not_deciding"
               and r["behaviour_kind"] in ("verdict_reaches_a_decision", "declared_only")]'''
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, _torn(tmp, old, new, label="mention"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("ПИСАТЕЛЯ", why)

    def test_losing_the_reader_is_caught(self):
        old = '''    if real_readers:'''
        new = '''    if False and real_readers:'''
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, _torn(tmp, old, new, label="noreader"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("ЧИТАТЕЛЯ", why)

    def test_a_scalar_instead_of_a_fork_is_caught(self):
        old = '''    doc_out["population"] = {"lower": len(members), "upper": len(members) + len(doubt)}'''
        new = '''    doc_out["population"] = len(members)'''
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, _torn(tmp, old, new, label="scalar"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("вилка", why)

    def test_an_unnamed_coverage_is_caught(self):
        old = '''            "surface": "data/*.json, дверь spa_core.analytics.release_stage_census."'''
        new = '''            "surface_renamed_away": "data/*.json, дверь spa_core.analytics.release_stage_census."'''
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _probe_on(tmp, _torn(tmp, old, new, label="coverage"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("охват НАЗВАН", why)

    def test_silently_skipping_the_known_door_question_is_caught(self):
        """«Вопрос не задан» нельзя выдавать за «двери на месте».

        Утверждение теста — о ЗВЕНЕ, а не о его формулировке: у звена две половины
        (счётчик спрошенных дверей и вердикт по каждой), и порванный прибор обязан
        попасться ЛЮБОЙ из них. Привязаться к одной фразе значило бы покраснеть от
        правки текста при целом приборе.
        """
        old = '''    doc_out["known_doors_asked"] = len(known_doors)'''
        new = '''    doc_out["known_doors_asked"] = len(KNOWN_DOORS)
    known_doors = ()'''
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER_WITH_DOOR, with_known_doors=True)
            torn = _torn(tmp, old, new, label="unasked")
            with _Substituted(torn):
                verdict, why = ca.run_probe(PROBE, repo_root=root,
                                            data_dir=os.path.join(root, "data"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("известные двери видны", why)


class ProberWritesNothing(unittest.TestCase):
    def test_the_prober_leaves_the_data_dir_untouched(self):
        """`applied=False` — утверждение, и оно ПРОВЕРЯЕТСЯ, а не декларируется."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER)
            data = Path(root) / "data"
            before = {p.name: p.read_bytes() for p in data.iterdir()}
            doc = lbc.run(root=root, data_dir=str(data), lineage_candidates=(root,),
                          known_doors=())
            after = {p.name: p.read_bytes() for p in data.iterdir()}
        self.assertEqual(before, after)
        self.assertFalse(doc["applied"])



# ──────────── дыры, найденные мутационным МЫШЛЕНИЕМ до прогона ────────────────
#
# Приём цикла #1348 п. 5: прежде чем гонять мутации, спросить «а чем я убью вот
# ЭТУ правку». Семи решениям прибора нечем было ответить — у них не было ни
# одной различающей сцены, и мутация выжила бы ответом о пустоте, а не о коде.

class DiscriminatingScenes(unittest.TestCase):
    def test_a_scope_only_label_read_by_money_path_is_not_a_member(self):
        """Снять условие ЯРЛЫКА — и членом станет каждый читаемый артефакт."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER, payload={"generated_at": ts(hours_ago=2),
                                                "mode": "paper", "decision": "ACT"})
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["members"], [])
        self.assertEqual(doc["population"], {"lower": 0, "upper": 0})

    def test_an_unmapped_label_read_by_money_path_widens_the_fork(self):
        """Верхняя граница не равна нижней: сомнение ИМЕЕТ вес."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER, payload={"generated_at": ts(hours_ago=2),
                                                "mode": "florbish", "decision": "ACT"})
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["population"], {"lower": 0, "upper": 1})
        self.assertEqual([d["artifact"] for d in doc["doubt"]], ["scene_verdict.json"])


#: Писатель за ЛОКАЛЬНЫМ именем: литерала в аргументах `atomic_save` нет.
WRITER_VIA_ALIAS = "\n".join((
    "from pathlib import Path",
    "",
    "from spa_core.utils.atomic import atomic_save",
    "",
    'VERDICT_FILE = "scene_verdict.json"',
    "",
    "",
    "def publish(base, doc):",
    "    path = Path(base) / VERDICT_FILE",
    "    atomic_save(doc, str(path))",
    "",
))
#: Писатель за ФУНКЦИЕЙ-производителем имени — форма настоящего писателя записи
#: решения (`atomic_save(doc, str(Path(data_dir) / _rationale_filename(bid)))`).
WRITER_VIA_PRODUCER = "\n".join((
    "from pathlib import Path",
    "",
    "from spa_core.utils.atomic import atomic_save",
    "",
    'VERDICT_FILE = "scene_verdict.json"',
    "",
    "",
    "def _name(bid):",
    "    if bid is None:",
    "        return VERDICT_FILE",
    '    return f"scene_verdict_{bid}.json"',
    "",
    "",
    "def publish(base, doc, bid=None):",
    "    atomic_save(doc, str(Path(base) / _name(bid)))",
    "",
))
#: Шаблон БЕЗ литеральной части — подошёл бы к любому имени на свете.
WRITER_VIA_EMPTY_TEMPLATE = "\n".join((
    "from spa_core.utils.atomic import atomic_save",
    "",
    "",
    "def publish(base, doc, a, b):",
    '    atomic_save(doc, f"{a}{b}")',
    "",
))


class WriterIsFound(unittest.TestCase):
    """Ось ПРИЧИНЫ стои́т на том, что писатель НАЙДЕН. Он прячется за хопом."""

    def _writers(self, tmp: str, body: str) -> list:
        root = _scene(tmp, body)
        surface = lbc.scan_money_path(root)
        return lbc.behaviour_of("scene_verdict.json", surface)["writers"]

    def test_found_through_a_local_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(self._writers(tmp, WRITER_VIA_ALIAS),
                            "писатель за ЛОКАЛЬНЫМ именем не найден")

    def test_found_through_a_producer_function(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(self._writers(tmp, WRITER_VIA_PRODUCER),
                            "писатель за ФУНКЦИЕЙ-производителем имени не найден")

    def test_a_template_without_a_literal_matches_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._writers(tmp, WRITER_VIA_EMPTY_TEMPLATE), [])


class CommandLine(unittest.TestCase):
    def test_a_named_member_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER_WITH_DOOR, with_known_doors=True)
            code = lbc.main(["--repo-root", root,
                             "--data-dir", os.path.join(root, "data"),
                             "--lineage-repo", root])
        self.assertEqual(code, 1)

    def test_an_empty_class_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, WRITER_ONLY, with_known_doors=True)
            code = lbc.main(["--repo-root", root,
                             "--data-dir", os.path.join(root, "data"),
                             "--lineage-repo", root])
        self.assertEqual(code, 0)

    def test_an_unparsable_anchor_refuses_instead_of_falling_back_to_the_clock(self):
        self.assertEqual(lbc.main(["--now", "не-дата"]), 2)


#: Модуль, который артефакт и ПИШЕТ, и ЧИТАЕТ обратно. Вычитать его из читателей
#: значило бы занизить население класса МОЛЧА — ошибка в сторону «чисто».
WRITER_AND_READER = "\n".join((
    "from spa_core.utils.atomic import atomic_save",
    "",
    'VERDICT_FILE = "scene_verdict.json"',
    "",
    "",
    "def _read_json(base, name):",
    "    import json",
    "    import os",
    '    with open(os.path.join(base, name), encoding="utf-8") as fh:',
    "        return json.load(fh)",
    "",
    "",
    "def publish(base, doc):",
    '    atomic_save(doc, base + "/" + VERDICT_FILE)',
    "",
    "",
    "def decide(base):",
    "    verdict = _read_json(base, VERDICT_FILE)",
    '    return verdict.get("decision")',
    "",
))
#: `open(path, "w")` дверью ЧТЕНИЯ не является — отвечает РЕЖИМ, а не имя зова.
OPENS_FOR_WRITING = "\n".join((
    "import json",
    "import os",
    "",
    'VERDICT_FILE = "scene_verdict.json"',
    "",
    "",
    "def publish(base, doc):",
    '    with open(os.path.join(base, VERDICT_FILE), "w", encoding="utf-8") as fh:',
    "        json.dump(doc, fh)",
    "    return True",
    "",
))


class ReadDoorIsAskedOfTheMode(unittest.TestCase):
    def test_a_module_that_writes_and_reads_back_is_still_a_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, WRITER_AND_READER)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["members"], ["scene_verdict.json"],
                         "вычитание писателя занижает население в сторону «чисто»")

    def test_opening_for_writing_is_not_a_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, OPENS_FOR_WRITING)
            doc = lbc.run(root=root, data_dir=os.path.join(root, "data"),
                          lineage_candidates=(root,), known_doors=())
        self.assertEqual(doc["members"], [])
        self.assertEqual(doc["rows"][0]["behaviour_kind"], "declared_only")


class ProbeRefusesToGuessAboutTheLiveDoors(unittest.TestCase):
    def test_a_data_dir_without_the_known_doors_is_unmeasured(self):
        """«Не тот каталог» обязано доехать до пробы как НЕ ИЗМЕРЕНО.

        Без этой сцены решение «НЕ ИЗМЕРЕНО о живых дверях не идёт дальше как
        измеренное» нечем убить: все прочие сцены кладут двери в каталог.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER)  # известных дверей в каталоге НЕТ
            with _Substituted(lbc):
                verdict, why = ca.run_probe(PROBE, repo_root=root,
                                            data_dir=os.path.join(root, "data"))
        self.assertEqual(verdict, ca.UNMEASURED, why)
        self.assertIn("НЕ ИЗМЕРЕН", why)


# ─────────── проба ОДНОГО артефакта: `artifact_label_matches_its_behaviour` ───
#
# Карточка-находка спрашивает о КОНКРЕТНОМ файле, и закрывать её переписью
# КЛАССА значило бы закрывать чужим вердиктом. У критерия ДВЕ честные половины
# (ярлык переподписан ЛИБО член снят по оси поведения) — проверяются обе.

PROBE1 = "artifact_label_matches_its_behaviour"


class SingleArtifactProbe(unittest.TestCase):
    def _run(self, tmp: str, body: str, *, payload: dict | None = None,
             arg: str = "scene_verdict", module=None) -> tuple:
        root = _scene(tmp, body, payload=payload, with_known_doors=True)
        with _Substituted(lbc if module is None else module):
            return ca.run_probe(f"{PROBE1}:{arg}", repo_root=root,
                                data_dir=os.path.join(root, "data"))

    def test_a_member_is_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = self._run(tmp, READER)
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("СПОРИТ", why)

    def test_a_verdict_that_reaches_nobody_satisfies_by_behaviour(self):
        """Первая честная половина: ярлык остался, а член снят ПО ПОВЕДЕНИЮ."""
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = self._run(tmp, WRITER_ONLY)
        self.assertEqual(verdict, ca.SATISFIED, why)
        self.assertIn("ПОВЕДЕНИЯ", why)

    def test_a_relabelled_record_satisfies_by_label(self):
        """Вторая честная половина: запись переподписана, ярлык больше не заявляет."""
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = self._run(tmp, READER, payload={
                "generated_at": ts(hours_ago=1), "mode": "paper", "decision": "ACT"})
        self.assertEqual(verdict, ca.SATISFIED, why)
        self.assertIn("не заявляет", why)

    def test_an_artifact_outside_the_surface_is_unmeasured(self):
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = self._run(tmp, READER, arg="net_v_etom_kataloge")
        self.assertEqual(verdict, ca.UNMEASURED, why)
        self.assertIn("о КАТАЛОГЕ", why)

    def test_without_an_argument_it_refuses_to_answer_about_the_class(self):
        """Отказ обязан НАЗВАТЬ причину, а не только совпасть родом.

        Мутация «не спрашивать аргумент» ВЫЖИЛА на первом прогоне ровно потому, что
        тест проверял только род: без аргумента проба падала внутри и `run_probe`
        превращала падение в тот же `unmeasured` — род совпал, причина исчезла.
        Совпавший род причиной не является.
        """
        verdict, why = ca.run_probe(PROBE1)
        self.assertEqual(verdict, ca.UNMEASURED, why)
        self.assertIn("нужен аргумент", why)

    def test_an_absent_prober_is_a_definite_no(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp, READER, with_known_doors=True)
            with _Substituted(None):
                verdict, why = ca.run_probe(f"{PROBE1}:scene_verdict", repo_root=root,
                                            data_dir=os.path.join(root, "data"))
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("label_behaviour_census", why)

if __name__ == "__main__":  # pragma: no cover
    unittest.main()
