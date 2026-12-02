"""Батарея переписи класса «мера спрашивает дверь доходимости и ВЫБРАСЫВАЕТ улику».

Предмет — заказ G1120 приказа владельца «Portfolio CIO», пп. 5 и 6: оба остатка класса
ADR-1160 были названы словами «НЕ ИЗМЕРЕНО, и нулём это не считается». Прибор —
``scripts/reach_door_evidence_census.py``.

Каждая сцена СИНТЕТИЧНА и потому воспроизводима на любой машине в любой день: прибор
читает ИСХОДНИКИ, ничего не исполняет, и живой каталог трека ему не нужен ВОВСЕ. Живой
замер стои́т ОТДЕЛЬНЫМ утверждением и назван своим деревом.

Контроль в обе стороны у КАЖДОГО звена: мало проверить, что прибор называет находку —
надо проверить, что на обратной сцене он её НЕ называет, и что два ответа РАЗЛИЧАЮТСЯ.
Совпади они — ось не мерит ничего (``.claude/rules/acceptance.md`` п. 3).

Три сцены воспроизводят НАСТОЯЩИЕ дефекты МОИХ ЖЕ первых редакций, и записаны они
замером, а не вычиткой:

* **тело условного выражения — не его ПРОВЕРКА**: 1-я редакция объявила выброшенной
  выдачу, стоявшую телом ``IfExp``, и ошиблась на единственном члене, который улику
  ЧИТАЕТ (контроль поверхности этого не видит ПО ПОСТРОЕНИЮ);
* **реестр проб объявлен АННОТИРОВАННЫМ присваиванием**: 3-я редакция читала только
  ``Assign`` и отвечала «сцен 0» при восемнадцати сценах — предмет раздулся 6 → 15, то
  есть мерка врала в сторону НАХОДКИ в два с половиной раза;
* **имя двери есть, получатель не разрешается** — это ТРЕТИЙ ИСХОД с причиной, а не
  молчаливый пропуск: пропусти его — и «не измерено» слилось бы с «чисто».
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "spa_reach_door_census", REPO / "scripts" / "reach_door_evidence_census.py")
RDC = importlib.util.module_from_spec(_SPEC)          # type: ignore[arg-type]
_SPEC.loader.exec_module(RDC)                          # type: ignore[union-attr]

DOOR_REL = RDC.DOOR_MODULE_REL

#: Писатель-сцена: дверь, СОХРАНЯЮЩАЯ улику, и тонкая обёртка, её теряющая.
WRITER_LOSSY = '''
def reach_evidence(value, value_kind, text, label=None):
    return {"reach": True, "token": "1 613,26", "locality": "own"}


def value_reaches(value, value_kind, text, label=None):
    return reach_evidence(value, value_kind, text, label)["reach"]


def anchored_reach(value, label, text):
    return {"reach": True}


def evidence_sites(value, value_kind, label, text):
    return {"locality": "own", "sites": []}
'''

#: Тот же писатель, но обёртка отдаёт выдачу ЦЕЛИКОМ — класс обязан опустеть.
WRITER_LOSSLESS = WRITER_LOSSY.replace(
    'return reach_evidence(value, value_kind, text, label)["reach"]',
    'return reach_evidence(value, value_kind, text, label)')

#: Писатель, у которого у `reach_evidence` ярлык стои́т ВТОРЫМ аргументом.
WRITER_LABEL_SECOND = WRITER_LOSSY.replace(
    "def reach_evidence(value, value_kind, text, label=None):",
    "def reach_evidence(value, label, text, value_kind=None):")

HEAD = "from spa_core.analytics import daily_report_census as drc\n"


def _shapes(writer: str = WRITER_LOSSY):
    return RDC.door_shapes(writer)


def _sites(body: str, rel: str = "spa_core/analytics/scene_census.py",
           writer: str = WRITER_LOSSY):
    rows, internal = RDC.sites_in_source(rel, HEAD + body, _shapes(writer))
    return rows, internal


def _one(body: str, **kw):
    rows, _ = _sites(body, **kw)
    assert len(rows) == 1, f"ожидался РОВНО один зов двери, найдено {len(rows)}: {rows}"
    return rows[0]


class DoorShapeIsAskedOfTheWriter(unittest.TestCase):
    """Форма двери — свойство ИСХОДНИКА писателя, а не знание автора переписи."""

    def test_the_thin_wrapper_is_named_lossy_and_the_door_is_not(self):
        shapes = _shapes()
        self.assertTrue(shapes["value_reaches"]["lossy"])
        self.assertEqual(shapes["value_reaches"]["lossy_keys"], ["reach"])
        self.assertFalse(shapes["reach_evidence"]["lossy"])

    def test_a_wrapper_that_returns_the_whole_verdict_is_not_lossy(self):
        """Обратная сцена: перепиши писатель обёртку — и перепись САМА это скажет."""
        self.assertFalse(_shapes(WRITER_LOSSLESS)["value_reaches"]["lossy"])

    def test_the_two_writers_get_different_answers(self):
        self.assertNotEqual(_shapes()["value_reaches"]["lossy"],
                            _shapes(WRITER_LOSSLESS)["value_reaches"]["lossy"])

    def test_the_class_empties_when_the_writer_stops_losing_evidence(self):
        """Несущее: предмет есть свойство ПИСАТЕЛЯ, а не перечня в голове автора."""
        body = "def m(v, t):\n    return drc.value_reaches(v, 'rate', t)\n"
        lossy = _one(body)
        lossless = _one(body, writer=WRITER_LOSSLESS)
        self.assertEqual(lossy["evidence"], RDC.EVIDENCE_DROPPED)
        self.assertNotEqual(lossless["evidence"], RDC.EVIDENCE_DROPPED)


class LabelPositionIsAskedOfTheSignature(unittest.TestCase):
    """Место ярлыка у дверей РАЗНОЕ, и брать его списком нельзя."""

    def test_label_positions_differ_across_doors(self):
        shapes = _shapes()
        self.assertEqual(shapes["reach_evidence"]["label_pos"], 3)
        self.assertEqual(shapes["anchored_reach"]["label_pos"], 1)
        self.assertEqual(shapes["evidence_sites"]["label_pos"], 2)

    def test_the_same_call_is_labelled_or_not_depending_on_the_signature(self):
        body = "ev = drc.reach_evidence(v, 'Break-even', t)\nx = ev['token']\n"
        self.assertEqual(_one(body)["label"], RDC.LABEL_ABSENT)
        self.assertEqual(_one(body, writer=WRITER_LABEL_SECOND)["label"],
                         RDC.LABEL_PASSED)

    def test_keyword_label_is_named_whatever_the_position(self):
        body = "ev = drc.reach_evidence(v, 'rate', t, label=n)\nx = ev['token']\n"
        self.assertEqual(_one(body)["label"], RDC.LABEL_PASSED)

    def test_star_star_arguments_are_unmeasured_not_absent(self):
        body = "ev = drc.reach_evidence(v, 'rate', t, **kw)\nx = ev['token']\n"
        row = _one(body)
        self.assertEqual(row["label"], RDC.LABEL_UNMEASURED)
        self.assertTrue(row["label_reason"])


class TheConditionalBodyIsNotItsTest(unittest.TestCase):
    """Положительный контроль дефекта 1-й редакции прибора (замер, не вычитка)."""

    BODY_IN_BODY = ("ev = (drc.reach_evidence(v, 'rate', t, label=n)\n"
                    "      if present else {'reach': None})\n"
                    "r['how'] = ev.get('how')\n")
    BODY_IN_TEST = "if drc.reach_evidence(v, 'rate', t, label=n):\n    pass\n"

    def test_a_call_in_the_body_of_a_conditional_keeps_its_evidence(self):
        row = _one(self.BODY_IN_BODY)
        self.assertEqual(row["evidence"], RDC.EVIDENCE_READ)
        self.assertIn("how", row["evidence_keys"])

    def test_a_call_in_the_test_of_a_conditional_drops_it(self):
        row = _one(self.BODY_IN_TEST)
        self.assertEqual(row["evidence"], RDC.EVIDENCE_DROPPED)
        self.assertIn("истинность", row["evidence_reason"])

    def test_body_and_test_get_different_answers(self):
        self.assertNotEqual(_one(self.BODY_IN_BODY)["evidence"],
                            _one(self.BODY_IN_TEST)["evidence"])


class BooleanOperandsPropagateValueAsymmetrically(unittest.TestCase):
    """``and`` пробрасывает значение только последним операндом, ``or`` — любым."""

    #: Сцена РАЗЛИЧАЮЩАЯ: привязку читают КЛЮЧОМ улики. Прежняя редакция читала имя
    #: целиком (`x = ev`), и тогда «выброшено» выходило по ДРУГОЙ причине — ни один ключ
    #: не читается, — поэтому мутация «все операнды boolop пробрасывают значение» на ней
    #: ВЫЖИВАЛА, ничего не измерив (мутационный прогон #1308, мутация 06). Записано
    #: замером: мутация без различающей сцены выживает, и выжившую чинят СЦЕНОЙ.
    NON_FINAL_AND = ("ev = drc.reach_evidence(v, 'rate', t, label=n) and other\n"
                     "x = ev['token']\n")

    def test_non_final_and_operand_is_truthiness_only(self):
        self.assertEqual(_one(self.NON_FINAL_AND)["evidence"], RDC.EVIDENCE_DROPPED)

    def test_a_non_final_and_operand_stays_dropped_even_when_keys_are_read(self):
        """Несущее: значение НЕ пробрасывается, сколько бы ключей ни читали выше."""
        row = _one(self.NON_FINAL_AND)
        self.assertEqual(row["evidence_keys"], [])
        self.assertIn("истинность", row["evidence_reason"])

    def test_final_and_operand_propagates_and_can_be_read(self):
        body = ("ev = other and drc.reach_evidence(v, 'rate', t, label=n)\n"
                "x = ev['token']\n")
        self.assertEqual(_one(body)["evidence"], RDC.EVIDENCE_READ)

    def test_the_two_positions_in_and_get_different_answers(self):
        """Обе сцены читают ключ улики — различает их РОВНО позиция в `and`."""
        last = ("ev = other and drc.reach_evidence(v, 'rate', t, label=n)\n"
                "x = ev['token']\n")
        self.assertNotEqual(_one(self.NON_FINAL_AND)["evidence"],
                            _one(last)["evidence"])

    def test_an_or_operand_propagates_in_any_position(self):
        body = ("ev = drc.reach_evidence(v, 'rate', t, label=n) or fallback\n"
                "x = ev['token']\n")
        self.assertEqual(_one(body)["evidence"], RDC.EVIDENCE_READ)


class ReadingOnlyReachIsDropping(unittest.TestCase):
    """``['reach']`` — это и есть выбрасывание улики, а любой другой ключ — чтение."""

    def test_reach_key_on_the_spot_is_dropped(self):
        body = "r = drc.reach_evidence(v, 'rate', t, label=n)['reach']\n"
        self.assertEqual(_one(body)["evidence"], RDC.EVIDENCE_DROPPED)

    def test_an_evidence_key_on_the_spot_is_read(self):
        body = "r = drc.reach_evidence(v, 'rate', t, label=n)['token']\n"
        row = _one(body)
        self.assertEqual(row["evidence"], RDC.EVIDENCE_READ)
        self.assertEqual(row["evidence_keys"], ["token"])

    def test_the_two_keys_get_different_answers(self):
        a = "r = drc.reach_evidence(v, 'rate', t, label=n)['reach']\n"
        b = "r = drc.reach_evidence(v, 'rate', t, label=n)['token']\n"
        self.assertNotEqual(_one(a)["evidence"], _one(b)["evidence"])

    def test_get_reach_is_dropped_and_get_token_is_read(self):
        a = "r = drc.reach_evidence(v, 'rate', t, label=n).get('reach')\n"
        b = "r = drc.reach_evidence(v, 'rate', t, label=n).get('token')\n"
        self.assertEqual(_one(a)["evidence"], RDC.EVIDENCE_DROPPED)
        self.assertEqual(_one(b)["evidence"], RDC.EVIDENCE_READ)

    def test_a_binding_nobody_reads_beyond_reach_is_dropped(self):
        body = ("ev = drc.reach_evidence(v, 'rate', t, label=n)\n"
                "r['report_reach'] = ev['reach']\n")
        self.assertEqual(_one(body)["evidence"], RDC.EVIDENCE_DROPPED)

    def test_the_same_binding_read_for_evidence_is_not_dropped(self):
        body = ("ev = drc.reach_evidence(v, 'rate', t, label=n)\n"
                "r['report_reach'] = ev['reach']\n"
                "r['token'] = ev.get('token')\n")
        self.assertEqual(_one(body)["evidence"], RDC.EVIDENCE_READ)


class SceneGenusComesFromTheRegistry(unittest.TestCase):
    """Сцена пробы мерой не является — и узнаётся по РЕЕСТРУ, а не по форме имени."""

    CALL = ("def _probe_x(a):\n"
            "    return drc.value_reaches(v, 'rate', t)\n")
    REGISTRY_ANN = 'PROBES: dict[str, object] = {\n    "x": _probe_x,\n}\n'
    REGISTRY_PLAIN = 'PROBES = {\n    "x": _probe_x,\n}\n'

    def test_an_unregistered_probe_shaped_name_is_still_a_measure(self):
        row = _one(self.CALL)
        self.assertEqual(row["evidence"], RDC.EVIDENCE_DROPPED)

    def test_a_registered_probe_is_a_scene(self):
        row = _one(self.CALL + self.REGISTRY_ANN)
        self.assertEqual(row["evidence"], RDC.EVIDENCE_SCENE)
        self.assertIn("PROBES", row["evidence_reason"])

    def test_registered_and_unregistered_get_different_answers(self):
        self.assertNotEqual(_one(self.CALL)["evidence"],
                            _one(self.CALL + self.REGISTRY_ANN)["evidence"])

    def test_the_registry_is_read_in_both_declaration_forms(self):
        """Положительный контроль дефекта 3-й редакции: реестр объявлен `AnnAssign`."""
        for form in (self.REGISTRY_ANN, self.REGISTRY_PLAIN):
            with self.subTest(form=form.splitlines()[0]):
                self.assertEqual(_one(self.CALL + form)["evidence"],
                                 RDC.EVIDENCE_SCENE)

    def test_the_scene_reason_names_the_genus_it_would_otherwise_be(self):
        row = _one(self.CALL + self.REGISTRY_ANN)
        self.assertIn(RDC.EVIDENCE_DROPPED, row["evidence_reason"])


class AnUnresolvedReceiverIsTheThirdOutcome(unittest.TestCase):
    """Имя двери есть, получатель не разрешается ⇒ НЕ ИЗМЕРЕНО с причиной (инв. #17)."""

    def test_a_foreign_receiver_is_unmeasured_not_skipped(self):
        rows, _ = RDC.sites_in_source("spa_core/analytics/s.py",
                                      "x = stranger.value_reaches(v, 'rate', t)\n",
                                      _shapes())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["evidence"], RDC.EVIDENCE_UNMEASURED)
        self.assertTrue(rows[0]["evidence_reason"])

    def test_a_name_imported_by_path_is_resolved_through_value_provenance(self):
        body = ('path = root / "spa_core" / "analytics" / "daily_report_census.py"\n'
                "spec = ilu.spec_from_file_location('x', path)\n"
                "mod = ilu.module_from_spec(spec)\n"
                "r = mod.reach_evidence(v, 'rate', t, label=n)['token']\n")
        rows, _ = RDC.sites_in_source("spa_core/monitoring/p.py", body, _shapes())
        self.assertEqual([r["evidence"] for r in rows], [RDC.EVIDENCE_READ])

    def test_a_path_naming_another_module_is_not_resolved(self):
        """Обратная сцена: дорога значения не помечает что попало."""
        body = ('path = root / "spa_core" / "analytics" / "owner_ui_census.py"\n'
                "spec = ilu.spec_from_file_location('x', path)\n"
                "mod = ilu.module_from_spec(spec)\n"
                "r = mod.reach_evidence(v, 'rate', t, label=n)['token']\n")
        rows, _ = RDC.sites_in_source("spa_core/monitoring/p.py", body, _shapes())
        self.assertEqual([r["evidence"] for r in rows], [RDC.EVIDENCE_UNMEASURED])

    def test_the_two_paths_get_different_answers(self):
        own = ('path = root / "daily_report_census.py"\n'
               "mod = ilu.module_from_spec(ilu.spec_from_file_location('x', path))\n"
               "r = mod.reach_evidence(v, 'rate', t, label=n)['token']\n")
        other = own.replace("daily_report_census.py", "owner_ui_census.py")
        a, _ = RDC.sites_in_source("spa_core/monitoring/p.py", own, _shapes())
        b, _ = RDC.sites_in_source("spa_core/monitoring/p.py", other, _shapes())
        self.assertNotEqual(a[0]["evidence"], b[0]["evidence"])


class TheDoorsOwnBodyIsNotACallSite(unittest.TestCase):
    """Внутренние зовы двери — её ТЕЛО, а не мера, её спросившая; и они ПЕРЕСЧИТАНЫ."""

    def test_internal_calls_are_excluded_and_counted(self):
        rows, internal = RDC.sites_in_source(DOOR_REL, WRITER_LOSSY, _shapes())
        self.assertEqual(rows, [])
        self.assertGreaterEqual(internal, 1)

    def test_a_call_outside_a_door_in_the_same_module_is_a_site(self):
        src = WRITER_LOSSY + "\n\ndef measure_preserved(v, t):\n    return value_reaches(v, 'rate', t)\n"
        rows, _ = RDC.sites_in_source(DOOR_REL, src, _shapes())
        self.assertEqual([r["door"] for r in rows], ["value_reaches"])
        self.assertEqual(rows[0]["evidence"], RDC.EVIDENCE_DROPPED)


class TheCensusRefusesRatherThanGuesses(unittest.TestCase):
    """НЕ ИЗМЕРЕНО и ОТКАЗ — отдельные исходы, и ни один не выдаётся за «класс пуст»."""

    def _tree(self, **files) -> str:
        root = tempfile.mkdtemp(prefix="spa_rdc_scene_")
        self.addCleanup(__import__("shutil").rmtree, root, True)
        for rel, text in files.items():
            full = os.path.join(root, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as fh:
                fh.write(text)
        return root

    def test_a_tree_without_the_writer_is_unmeasured_with_a_reason(self):
        doc = RDC.measure(self._tree(**{"spa_core/analytics/x.py": "pass\n"}))
        self.assertFalse(doc["measured"])
        self.assertIn("модуля-писателя", doc["reason"])

    def test_a_writer_missing_a_declared_door_refuses(self):
        trimmed = WRITER_LOSSY.replace("def evidence_sites(value, value_kind, label, text):",
                                       "def not_a_door(value, value_kind, label, text):")
        doc = RDC.measure(self._tree(**{DOOR_REL: trimmed}))
        self.assertFalse(doc["measured"])
        self.assertIn("evidence_sites", doc["reason"])

    def test_an_unparseable_file_is_counted_not_zero(self):
        doc = RDC.measure(self._tree(**{DOOR_REL: WRITER_LOSSY,
                                        "spa_core/analytics/broken.py": "def (:\n"}))
        # Поверхность без известных членов ⇒ ОТКАЗ; но причина обязана быть НАЗВАНА,
        # и «не разобрано» внутри вилки не прячется — это проверяет сцена ниже.
        self.assertFalse(doc["measured"])

    def test_losing_a_known_member_refuses_instead_of_answering(self):
        doc = RDC.measure(self._tree(**{DOOR_REL: WRITER_LOSSY}))
        self.assertFalse(doc["measured"])
        self.assertIn("ОТКАЗ", doc["reason"])
        self.assertIn("известные члены", doc["reason"])

    def test_a_known_member_with_the_wrong_genus_refuses(self):
        """Контроль ВЕРДИКТА, а не поверхности: он и поймал дефект 1-й редакции."""
        saved = RDC.KNOWN_SITES
        self.addCleanup(setattr, RDC, "KNOWN_SITES", saved)
        RDC.KNOWN_SITES = tuple(
            (f, d, s, ("read" if e == "dropped" else "dropped")) for f, d, s, e in saved)
        doc = RDC.measure(str(REPO))
        self.assertFalse(doc["measured"])
        self.assertIn("род известного члена не воспроизведён", doc["reason"])


class TheProberNeverExecutesWhatItMeasures(unittest.TestCase):
    """Исполнить уезжающие байты, чтобы узнать, что они про себя говорят, — поверить им."""

    def test_a_module_that_would_die_on_import_is_still_measured(self):
        body = ("raise SystemExit('этот модуль нельзя импортировать')\n"
                "r = drc.reach_evidence(v, 'rate', t, label=n)['token']\n")
        row = _one(body)
        self.assertEqual(row["evidence"], RDC.EVIDENCE_READ)


class LiveMeasurementOnThisTree(unittest.TestCase):
    """Живой замер: ОДНО утверждение, своим деревом названное."""

    @classmethod
    def setUpClass(cls):
        cls.doc = RDC.measure(str(REPO))

    def test_the_tree_is_measured_and_nothing_is_unparsed(self):
        self.assertTrue(self.doc.get("measured"), self.doc.get("reason"))
        self.assertEqual(self.doc["unparsed"], [])

    def test_the_fork_does_not_hide_unmeasured_inside_itself(self):
        self.assertEqual(self.doc["upper_bound"],
                         self.doc["lower_bound"] + self.doc["evidence_unmeasured"])

    def test_every_member_drops_evidence_and_asks_no_label(self):
        members = [r for r in self.doc["rows"] if r["evidence"] == RDC.EVIDENCE_DROPPED]
        self.assertEqual(len(members), self.doc["lower_bound"])
        for r in members:
            with self.subTest(site=f"{r['file']}:{r['line']}"):
                self.assertEqual(r["label"], RDC.LABEL_ABSENT)

    def test_an_empty_subject_is_a_measured_statement_not_a_shape_of_the_measure(self):
        """Класс ЗАКРЫТ циклом #1313 (ADR-1165), и предмет ПУСТ.

        Прежде здесь стояло `assertTrue(members, "предмет пуст — класс нечем держать")`.
        На закрытом классе это краснело бы НА ВЕРНОМ состоянии, а гасить такой тест
        запрещено (инв. #16) — поэтому утверждение ЗАМЕНЕНО, а не снято: пустота
        предмета подтверждается ДВУМЯ замерами, а не формой мерки — поверхность непуста
        И у КАЖДОГО известного члена род воспроизведён. Зелёным от «перепись смотрит не
        туда» этот тест стать не может.
        """
        members = [r for r in self.doc["rows"] if r["evidence"] == RDC.EVIDENCE_DROPPED]
        self.assertEqual(members, [], f"предмет НЕ пуст: {members}")
        self.assertGreater(self.doc["surface"], 0, "поверхность пуста — «предмет пуст» ни о чём")
        self.assertGreater(self.doc["evidence_read"], 0, "улику не читает ни один зов")
        # род КАЖДОГО известного члена воспроизведён — иначе `measure` вернул бы ОТКАЗ
        self.assertTrue(self.doc.get("measured"), self.doc.get("reason"))
        self.assertEqual(len(self.doc["known_sites_inside"]), len(RDC.KNOWN_SITES))
        self.assertTrue(all(s.endswith("=read") for s in self.doc["known_sites_inside"]),
                        self.doc["known_sites_inside"])

    def test_the_owner_facing_surface_named_by_the_order_is_inside_the_surface(self):
        """Заказ G1120 п. 6 назвал `owner_ui_census` — перепись обязана его ВИДЕТЬ.

        Прежде требовалось членство в ПРЕДМЕТЕ; после починки #1313 его зовы читают
        улику, и требование переехало на ПОВЕРХНОСТЬ — иначе «перепись смотрит не туда»
        стало бы неотличимо от «класс закрыт» (урок ADR-1074).
        """
        rel = "spa_core/analytics/owner_ui_census.py"
        files = {r["file"].replace("\\", "/") for r in self.doc["rows"]}
        self.assertIn(rel, files)
        kinds = {r["evidence"] for r in self.doc["rows"]
                 if r["file"].replace("\\", "/") == rel}
        self.assertEqual(kinds, {RDC.EVIDENCE_READ}, kinds)

    def test_the_threshold_of_the_second_surface_is_an_alias_not_a_copy(self):
        """Проза заказа мерой не является: «несёт СВОЙ порог» ОПРОВЕРГНУТО замером."""
        pkg = REPO / "spa_core" / "analytics"
        literals = [p.name for p in sorted(pkg.glob("*.py"))
                    if any(line.strip().startswith("MIN_SIGNIFICANT_DIGITS =")
                           and line.strip().split("=", 1)[1].strip().isdigit()
                           for line in p.read_text(encoding="utf-8").splitlines())]
        self.assertEqual(literals, ["daily_report_census.py"])


if __name__ == "__main__":
    unittest.main()


class TheAcceptanceProbeBreaksOnEachLinkAlone(unittest.TestCase):
    """Приёмка класса: проба `owner_reach_door_evidence_population_named`.

    Контроль в обе стороны. Сцена — ОТДЕЛЬНОЕ дерево (clonefile, APFS): прибор ввозится
    по пути из НАЗВАННОГО дерева (ADR-1127), поэтому порвать его в своём дереве значило
    бы править байты доставки. Каждое звено рвётся ПООДИНОЧКЕ и КАЖДЫЙ якорь проверяется
    на УНИКАЛЬНОСТЬ: якорь, встретившийся дважды, правит не то, что обещает, и мутация
    читается «выжила», ничего не измерив.
    """

    CENSUS_REL = os.path.join("scripts", "reach_door_evidence_census.py")

    @classmethod
    def setUpClass(cls):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "spa_ca_for_reach_door_probe", REPO / "spa_core" / "monitoring" / "card_acceptance.py")
        cls.ca = ilu.module_from_spec(spec)            # type: ignore[arg-type]
        import sys
        sys.modules["spa_ca_for_reach_door_probe"] = cls.ca
        spec.loader.exec_module(cls.ca)                # type: ignore[union-attr]
        cls.probes = cls.ca.PROBES

    def probe(self, *a, **kw):
        """Зов через реестр: функция, положенная атрибутом класса, стала бы
        методом и получила бы `self` первым аргументом."""
        return self.probes["owner_reach_door_evidence_population_named"](*a, **kw)

    def _scene_tree(self) -> str:
        import shutil
        from spa_core.utils.tree_clone import clone_tree
        root = tempfile.mkdtemp(prefix="spa_rdc_probe_")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "spa_core"), exist_ok=True)
        os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
        # ADR-1171: дверь, а не `cp -Rc` напрямую — флага `-c` у GNU `cp` раннера НЕТ,
        # и прежний `check=True` убивал сцену ДО её предмета (14 падений прогона
        # 46798083534). Красный сторож не сторожит ничего.
        clone_tree(REPO / "spa_core" / "analytics",
                   os.path.join(root, "spa_core", "analytics"))
        shutil.copy2(REPO / self.CENSUS_REL, os.path.join(root, self.CENSUS_REL))
        return root

    def _break(self, root: str, old: str, new: str) -> None:
        path = os.path.join(root, self.CENSUS_REL)
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        self.assertEqual(src.count(old), 1,
                         f"якорь мутации не УНИКАЛЕН ({src.count(old)} вхождений): {old!r}")
        src = src.replace(old, new)
        compile(src, path, "exec")       # мутант обязан компилироваться, иначе мерим не то
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(src)

    def test_an_empty_surface_cannot_coexist_with_a_measured_verdict(self):
        """ЗАМЕР достижимости, а не рассуждение: при `surface == 0` ПОТЕРЯНЫ все известные
        члены, и перепись ОТКАЗЫВАЕТ (`measured=False`) — значит ветка пробы
        «ПОВЕРХНОСТЬ ПУСТА» сегодня НЕДОСТИЖИМА, и мутация «снять её» ЭКВИВАЛЕНТНА.

        Пин нужен ровно затем, чтобы равенство не осталось заявлением: опустей
        `KNOWN_SITES` или сменись порядок отказов в `measure` — этот тест покраснеет, и
        эквивалентность придётся перемерить.
        """
        import shutil
        import tempfile
        root = tempfile.mkdtemp(prefix="spa_rdc_surf0_")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "spa_core", "analytics"), exist_ok=True)
        os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
        shutil.copy2(REPO / RDC.DOOR_MODULE_REL,
                     os.path.join(root, RDC.DOOR_MODULE_REL))
        self.assertTrue(RDC.KNOWN_SITES, "перечень известных членов ПУСТ — замер не о том")
        doc = RDC.measure(root)
        self.assertFalse(doc.get("measured"), doc)
        self.assertIn("потеряла известные члены", doc.get("reason") or "")
        self.assertIsNone(doc.get("surface"))

    def test_a_surface_without_the_named_measure_cannot_be_measured_either(self):
        """ТОТ ЖЕ источник защиты у второй недостижимой ветки пробы
        (`named_by_order not in on_surface`): убери названную заказом меру — и известные
        члены ПОТЕРЯНЫ, перепись ОТКАЗЫВАЕТ. Мутация «снять эту ветку» ЭКВИВАЛЕНТНА, и
        равенство ИЗМЕРЕНО здесь, а не заявлено в отчёте."""
        import shutil
        import tempfile

        from spa_core.utils.tree_clone import clone_tree
        rel = "spa_core/analytics/owner_ui_census.py"
        self.assertIn(rel, {f.replace("\\", "/") for f, _d, _s, _e in RDC.KNOWN_SITES})
        root = tempfile.mkdtemp(prefix="spa_rdc_nonamed_")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
        clone_tree(REPO / "spa_core", os.path.join(root, "spa_core"))   # ADR-1171
        os.remove(os.path.join(root, rel))
        doc = RDC.measure(root)
        self.assertFalse(doc.get("measured"), doc)
        self.assertIn("потеряла известные члены", doc.get("reason") or "")
        self.assertIn(rel, doc.get("reason") or "")

    def test_the_probe_is_satisfied_on_an_untouched_tree(self):
        """Класс ЗАКРЫТ (#1313), поэтому выдача говорит «предмет ПУСТ» — и это ЗАМЕР:
        рядом обязаны стоять непустая поверхность, вилка и контроль известных членов.
        Прежде тест искал слово «ПРЕДМЕТ» (ветка непустого предмета); утверждение
        ЗАМЕНЕНО, а не снято — проверяется БОЛЬШЕ, чем одно слово."""
        st, why = self.probe(None, repo_root=self._scene_tree())
        self.assertEqual(st, self.ca.SATISFIED, why)
        self.assertIn("предмет ПУСТ", why)
        self.assertIn("вилка 0 … 0", why)
        self.assertIn(f"{len(RDC.KNOWN_SITES)} из {len(RDC.KNOWN_SITES)}", why)
        self.assertIn("spa_core/analytics/owner_ui_census.py", why)

    def test_a_non_empty_subject_is_reported_as_such_and_not_as_an_empty_one(self):
        """РАЗЛИЧАЮЩАЯ сцена: предмет НЕПУСТ, и проба обязана сказать «ПРЕДМЕТ N» с
        именем меры, а не «предмет ПУСТ».

        Сцены с непустым предметом не было ВОВСЕ (замер #1313, M39): мутация «считать
        предмет пустым ВСЕГДА» на закрытом классе неотличима от истины, потому что
        сегодня он и так пуст. Регрессия класса после такой мутации докладывалась бы
        словами «предмет ПУСТ» — ложью в сообщении при верном вердикте.
        """
        root = self._scene_tree()
        planted = os.path.join(root, "spa_core", "analytics", "scene_regressed.py")
        with open(planted, "w", encoding="utf-8") as fh:
            fh.write("from spa_core.analytics import daily_report_census as drc\n\n\n"
                     "def measure(v, t):\n"
                     "    return drc.value_reaches(v, 'rate', t)\n")
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.SATISFIED, why)
        self.assertIn("ПРЕДМЕТ 1", why)
        self.assertIn("scene_regressed.py", why)
        self.assertNotIn("предмет ПУСТ", why)
        # и та же сцена БЕЗ подсаженной меры — предмет пуст, и это ДРУГОЙ ответ
        os.remove(planted)
        st2, why2 = self.probe(None, repo_root=root)
        self.assertEqual(st2, self.ca.SATISFIED, why2)
        self.assertIn("предмет ПУСТ", why2)
        self.assertNotEqual(why, why2)

    def test_losing_the_scene_genus_breaks_the_probe(self):
        root = self._scene_tree()
        self._break(root, "    out: set = set()\n    for node in ast.walk(tree):\n"
                          "        # Реестр объявлен",
                          "    return set()\n    out: set = set()\n"
                          "    for node in ast.walk(tree):\n        # Реестр объявлен")
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.NOT_SATISFIED, why)
        self.assertIn("реестр", why.lower())

    def test_treating_a_conditional_body_as_its_test_breaks_the_probe(self):
        root = self._scene_tree()
        self._break(root, '        if node is parent.test:\n'
                          '            return TRUTHINESS, "ПРОВЕРКОЙ условного выражения"\n'
                          '        return VALUE, None',
                    '        return TRUTHINESS, "ПРОВЕРКОЙ условного выражения"')
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.NOT_SATISFIED, why)
        self.assertIn("условного выражения", why)

    def test_losing_the_lossy_door_detection_breaks_the_probe(self):
        root = self._scene_tree()
        self._break(root, '            "lossy": bool(lossy_keys),', '            "lossy": False,')
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.NOT_SATISFIED, why)

    def test_skipping_an_unresolved_receiver_breaks_the_probe(self):
        root = self._scene_tree()
        self._break(root, "        if unresolved is not None:\n            scope =",
                    "        if unresolved is not None:\n            continue\n            scope =")
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.NOT_SATISFIED, why)
        self.assertIn("получателем", why)

    def test_dropping_the_known_member_verdict_control_breaks_the_probe(self):
        root = self._scene_tree()
        self._break(root, '    if wrong:\n        return {"measured": False,',
                    '    if False:\n        return {"measured": False,')
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.NOT_SATISFIED, why)
        self.assertIn("контроль", why.lower())

    def test_a_tree_without_the_prober_is_unmeasured_not_a_finding(self):
        root = self._scene_tree()
        os.remove(os.path.join(root, self.CENSUS_REL))
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.UNMEASURED, why)

    def test_a_prober_without_a_declared_door_is_unmeasured(self):
        root = self._scene_tree()
        self._break(root, "def registered_probes(tree: ast.Module) -> set:",
                    "def registered_probes_RENAMED(tree: ast.Module) -> set:")
        st, why = self.probe(None, repo_root=root)
        self.assertEqual(st, self.ca.UNMEASURED, why)
        self.assertIn("registered_probes", why)

    #: Тот же зов двери, положенный под ДВА имени. Поверхность «без тестов» — НАЗВАННОЕ
    #: решение (тест, зовущий дверь, есть СЦЕНА, а не мера), и у названного решения
    #: обязан быть контроль: мутация «тесты втянуты в поверхность» выжила в первом
    #: прогоне, потому что ни одно утверждение этого не держало (прогон #1308, мут. 16).
    SITE_BODY = ("from spa_core.analytics import daily_report_census as drc\n\n\n"
                 "def m(v, t):\n    return drc.value_reaches(v, 'rate', t)\n")

    def _with_extra(self, rel: str):
        root = self._scene_tree()
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(self.SITE_BODY)
        doc = RDC.measure(root)
        self.assertTrue(doc.get("measured"), doc.get("reason"))
        return doc

    def test_a_non_test_module_joins_the_surface(self):
        base = RDC.measure(self._scene_tree())
        got = self._with_extra("spa_core/analytics/zz_site.py")
        self.assertEqual(got["surface"], base["surface"] + 1)
        self.assertEqual(got["lower_bound"], base["lower_bound"] + 1)

    def test_a_test_file_stays_OUT_of_the_surface(self):
        """Обратная сцена: БАЙТ-В-БАЙТ тот же зов под именем `test_*.py`."""
        base = RDC.measure(self._scene_tree())
        got = self._with_extra("spa_core/analytics/test_zz_site.py")
        self.assertEqual(got["surface"], base["surface"])
        self.assertEqual(got["lower_bound"], base["lower_bound"])

    def test_the_two_names_get_different_surfaces(self):
        a = self._with_extra("spa_core/analytics/zz_site.py")["surface"]
        b = self._with_extra("spa_core/analytics/test_zz_site.py")["surface"]
        self.assertNotEqual(a, b)

    def test_a_file_inside_a_tests_directory_stays_out_too(self):
        """Вторая дверь отсева — ИМЯ КАТАЛОГА, и она отдельная от имени файла."""
        base = RDC.measure(self._scene_tree())
        got = self._with_extra("spa_core/analytics/tests/zz_site.py")
        self.assertEqual(got["surface"], base["surface"])

    def test_the_fork_widens_when_something_is_actually_unmeasured(self):
        """Вилка обязана РАСТИ от неизмеренного, иначе третий исход в ней прячется.

        На чистом дереве `НЕ ИЗМЕРЕНО` равно нулю, и равенство краёв вилки верно
        ТАВТОЛОГИЧЕСКИ: мутация «верхний край = нижнему» на нём выжила бы, ничего не
        измерив. Сцена ставит в дерево зов двери с неразрешимым получателем.
        """
        root = self._scene_tree()
        with open(os.path.join(root, "spa_core", "analytics", "zz_stranger.py"),
                  "w", encoding="utf-8") as fh:
            fh.write("def m(v, t):\n    return stranger.value_reaches(v, 'rate', t)\n")
        doc = RDC.measure(root)
        self.assertTrue(doc.get("measured"), doc.get("reason"))
        self.assertEqual(doc["evidence_unmeasured"], 1)
        self.assertEqual(doc["upper_bound"], doc["lower_bound"] + 1)
        self.assertGreater(doc["upper_bound"], doc["lower_bound"])

    def test_the_probe_takes_no_argument(self):
        st, why = self.probe("something", repo_root=str(REPO))
        self.assertEqual(st, self.ca.UNMEASURED, why)
