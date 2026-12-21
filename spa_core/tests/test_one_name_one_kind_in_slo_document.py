"""Один документ не вправе отвечать под ОДНИМ именем ДВУМЯ родами (ADR-1326).

Дефект, ради которого написан файл, жил в `slo_keepability` и был НАЗВАН
переписью ADR-1325 (`рода РАЗНЫЕ у ОДНОГО производителя`), но не починен:
СТРОКА несла `schedule_axis`/`cadence_axis`/`curated_vs_floor` ВЕРДИКТОМ
(строкой), а ШАПКА того же документа — ПЕРЕПИСЬЮ (словарём). Читатель не мог
узнать, что он получил, не заглянув в производителя, и `observed(..., kind=dict)`
у одного имени отвечал «не тот род» там, где значение было совершенно исправно.

**Мера здесь СЧИТАЕТСЯ ИЗ ДОКУМЕНТА, а не перечисляет три имени руками.** Список
из трёх был бы ТРЕМЯ утверждениями, и четвёртый носитель, заведённый завтра,
прошёл бы мимо него молча — ровно так `curated_vs_floor` прожил вне поверхности
переписи ADR-1325, которая ищет имена по форме `*_axis`.

Третий исход назван отдельно (инв. #17): имя, у которого ХОТЯ БЫ ОДНА сторона
отсутствует либо равна `None`, — это «НЕ ИЗМЕРЕНО», а не «рода сошлись».
Отсутствие наблюдения родом не является.

Литерала даты в этом файле НЕТ НИ ОДНОГО, поэтому и пометки о замороженной
дате у него нет: она была бы ПРЕТЕНЗИЕЙ БЕЗ ПРЕДМЕТА. Часы приходят входом
через стенд `_Stand.measure` (`now=` с якорем соседнего файла) — календарь на
вердикт не влияет. Сам токен пометки здесь НЕ НАБРАН намеренно: храповик класса
читает ТЕКСТ, и упоминание токена в прозе записало бы файл в класс, которого у
него нет.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from spa_core.monitoring import slo_keepability as sk  # noqa: E402
from spa_core.tests.test_slo_keepability import _StandCase  # noqa: E402

# Дверь ОДНА и живёт в `_one_name_two_kinds.py` — её ВВОЗИТ и перепись
# `scripts/one_name_two_kinds_census.py` (ADR-1327). Своя копия у любой из
# сторон означала бы, что перепись пускает через себя ровно те формы, из-за
# которых понадобилась; разойдись они — зелёный тест отвечал бы о мерке,
# которой никто не меряет.
from spa_core.tests._one_name_two_kinds import (  # noqa: E402
    ABSENT,
    COLLECTION,
    NESTED,
    NUMBER,
    VERDICT,
    kind_of,
    one_name_two_kinds,
    row_lists,
)


class TheDoorFindsTheCollapseItWasWrittenFor(unittest.TestCase):
    """ОБРАТНАЯ половина: мера обязана НАХОДИТЬ дефект, а не молчать всегда."""

    def test_the_pre_ADR_1326_shape_is_found(self):
        """Дословная форма до починки: шапка — перепись, строка — вердикт."""
        verdict = one_name_two_kinds({
            "cadence_axis": {"cadence_cannot_keep": 1},          # ШАПКА: перепись
            "rows": [{"cadence_axis": "cadence_cannot_keep"}],    # СТРОКА: вердикт
        })
        self.assertIn("cadence_axis", verdict["collisions"])
        self.assertEqual(verdict["collisions"]["cadence_axis"],
                         {"header": NESTED, "rows": [VERDICT]})

    def test_a_name_whose_kinds_agree_is_NOT_a_finding(self):
        """Иначе мера красила бы каждое общее имя и ею научились бы пренебрегать."""
        verdict = one_name_two_kinds({
            "artifact": "data/a.json",
            "rows": [{"artifact": "data/a.json"}],
        })
        self.assertEqual(verdict["collisions"], {})
        self.assertEqual(verdict["agree"], {"artifact": VERDICT})

    def test_an_absent_side_is_UNMEASURED_not_agreement(self):
        """`None` родом не является: выдать его за совпадение значило бы
        повторить разбираемый дефект на этаж выше (инв. #17)."""
        verdict = one_name_two_kinds({
            "span_hours": None,
            "rows": [{"span_hours": 3.0}],
        })
        self.assertEqual(verdict["collisions"], {})
        self.assertEqual(verdict["agree"], {})
        self.assertIn("span_hours", verdict["unmeasured"])

    def test_findings_are_read_too_not_only_rows(self):
        """Перечней строк ДВА. Спроси один — и шапка, спорящая со вторым,
        прошла бы молча."""
        verdict = one_name_two_kinds({
            "cadence_axis": {"x": 1},
            "findings": [{"cadence_axis": "x"}],
        })
        self.assertIn("cadence_axis", verdict["collisions"])

    def test_rows_under_a_key_NOBODY_declared_are_found(self):
        """Имена перечней СПРАШИВАЮТСЯ У ДОКУМЕНТА (ADR-1327).

        Прежняя редакция двери перечисляла `rows` и `findings` руками, и это
        было ДВА утверждения вместо вопроса: носитель, зовущий свои строки
        `protocols`, проходил мимо МОЛЧА. Цена измерена — именами находится 2
        носителя класса, вопросом к документу 7.
        """
        verdict = one_name_two_kinds({
            "control": {"floor": 5},                       # ШАПКА: перепись
            "protocols": [{"control": "cap_at_held"}],      # СТРОКА: вердикт
        })
        self.assertIn("control", verdict["collisions"])
        self.assertEqual(verdict["collisions"]["control"],
                         {"header": NESTED, "rows": [VERDICT]})


class TheRowListsAreAskedOfTheDocumentNotNamed(unittest.TestCase):
    """Обратные половины вопроса «что считается перечнем строк».

    Без них дверь, объявившая перечнем ЛЮБОЙ список, была бы зелена на той же
    сцене, что и дверь, спрашивающая документ: «нашла больше» и «нашла верно» —
    разные утверждения.
    """

    def test_a_list_without_a_single_dict_is_NOT_a_row_list(self):
        """Иначе перечнем стал бы любой список строк, и шапка сравнивалась бы
        с элементами, у которых имён нет вовсе."""
        self.assertEqual(row_lists({"markers": ["a", "b"], "n": 2}), [])

    def test_a_list_of_dicts_under_any_name_IS_a_row_list(self):
        self.assertEqual(row_lists({"records": [{"k": 1}, "junk", {"k": 2}]}),
                         [{"k": 1}, {"k": 2}])

    def test_a_nested_list_of_dicts_is_OUT_of_the_one_hop_surface(self):
        """Объявленный предел двери, а не её молчаливая слепота: перечень,
        лежащий ВНУТРИ словаря, не судится, и это сказано вслух."""
        self.assertEqual(row_lists({"inner": {"rows": [{"k": 1}]}}), [])

    def test_kind_of_names_each_kind_apart(self):
        """Рода РАЗЛИЧИМЫ поимённо — иначе коллизия «число против списка»
        читалась бы как совпадение."""
        self.assertEqual(kind_of({"a": 1}), NESTED)
        self.assertEqual(kind_of([1, 2]), COLLECTION)
        self.assertEqual(kind_of("x"), VERDICT)
        self.assertEqual(kind_of(3.0), NUMBER)
        self.assertEqual(kind_of(None), ABSENT)


class TheLiveDocumentAnswersOneKindPerName(_StandCase):
    """ПРЯМАЯ половина — на НАСТОЯЩЕМ документе прибора, а не на рукотворном."""

    def _doc(self):
        self.stand.agent("com.spa.loop", [("data/a.json", 5)])
        self.stand.runs("loop", [0, 6, 12, 18, 24])      # такт срок НЕ держит
        self.stand.agent("com.spa.ok", [("data/ok.json", 26)])
        self.stand.runs("ok", list(range(0, 30)))         # и держит
        return self.stand.measure()

    def test_no_name_carries_two_kinds(self):
        verdict = one_name_two_kinds(self._doc())
        self.assertEqual(verdict["collisions"], {},
                         f"одно имя — два рода: {verdict['collisions']}")

    def test_the_measure_actually_compared_something(self):
        """Половина, НИЧЕГО не увидевшая, половиной не является: «коллизий 0»
        при нуле сравнённых имён — это не замер, а пустой проход."""
        verdict = one_name_two_kinds(self._doc())
        self.assertGreater(verdict["rows_seen"], 0, "строк не прочитано ни одной")
        self.assertGreater(len(verdict["agree"]), 0,
                           f"ни одно имя не сравнено: {verdict}")

    def test_the_three_renamed_names_are_gone_from_the_header_as_tallies(self):
        """Имя переписи — СВОЁ, и это ИЗМЕРЕНО у документа, а не обещано прозой."""
        doc = self._doc()
        for name in ("schedule_axis_tally", "cadence_axis_tally",
                     "curated_vs_floor_tally"):
            self.assertIsInstance(doc.get(name), dict, name)
        for name in ("schedule_axis", "cadence_axis", "curated_vs_floor"):
            self.assertNotIn(name, doc, f"{name} снова носит перепись в ШАПКЕ")


class TheAbsentTallyIsNamedNotPrintedAsZero(_StandCase):
    """Третий исход у КАЖДОГО читателя переписи (инв. #17).

    `or {}` на этих трёх чтениях означал бы, что отчёт старого образца —
    у которого переписи нет ВОВСЕ — читается как «у каждого состояния ноль».
    У оси расписания это было ХУЖЕ нуля: пустая перепись печаталась ПУСТОЙ
    СТРОКОЙ после ярлыка, то есть «не измерено» выглядело как «измерено и
    сказать нечего».
    """

    def _doc(self):
        self.stand.agent("com.spa.loop", [("data/a.json", 5)])
        self.stand.runs("loop", [0, 6, 12, 18, 24])
        return self.stand.measure()

    def test_an_absent_cadence_tally_is_called_unmeasured(self):
        doc = self._doc()
        self.assertTrue(doc["tally"][sk.UNKEEPABLE], "сцена обязана дать находку")
        stale = {k: v for k, v in doc.items() if k != "cadence_axis_tally"}
        text = "\n".join(sk.report(stale))
        self.assertIn("разрез по ОСИ ТАКТА: НЕ ИЗМЕРЕНО", text)
        self.assertNotIn("из них ТАКТ не способен выдержать срок", text)

    def test_a_PRESENT_cadence_tally_still_prints_the_split(self):
        """Обратная половина: иначе «НЕ ИЗМЕРЕНО» печаталось бы ВСЕГДА, и
        проба выше была бы зелена у меры, не умеющей ничего другого."""
        text = "\n".join(sk.report(self._doc()))
        self.assertIn("из них ТАКТ не способен выдержать срок", text)
        self.assertNotIn("разрез по ОСИ ТАКТА: НЕ ИЗМЕРЕНО", text)

    def test_an_absent_schedule_tally_is_named_not_an_empty_string(self):
        doc = self._doc()
        stale = {k: v for k, v in doc.items() if k != "schedule_axis_tally"}
        line = next(l for l in sk.report(stale)
                    if "расписание против наблюдения" in l)
        self.assertIn("НЕ ИЗМЕРЕНО", line)
        self.assertFalse(line.rstrip().endswith(":"),
                         f"пустая строка после ярлыка: {line!r}")

    def test_a_PRESENT_schedule_tally_still_prints_the_states(self):
        line = next(l for l in sk.report(self._doc())
                    if "расписание против наблюдения" in l)
        self.assertNotIn("НЕ ИЗМЕРЕНО", line)
        self.assertIn(sk.SCHEDULE_EXCEEDS, line)


class TheOfficeSchemaAsksTheNameTheProducerWrites(_StandCase):
    """Схема офиса и производитель обязаны СОЙТИСЬ — иначе шаг 0-офис докладывал
    бы о расхождении там, где отчёт исправен, либо молчал бы там, где поля нет.

    Имена СОБИРАЮТСЯ ИЗ ЧАСТЕЙ: литерал старого имени в этом файле попал бы в
    словарь «кто набирает имя» и ослепил бы меру на собственном якоре.
    """

    def test_every_required_doc_field_exists_in_a_fresh_document(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_cor_probe", _REPO / "scripts" / "consume_office_reports.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        required = mod._READ_SCHEMA["slo_keepability.json"]
        self.assertIn("tally", required, "перечень схемы не прочитан")
        self.stand.agent("com.spa.loop", [("data/a.json", 5)])
        self.stand.runs("loop", [0, 6, 12, 18, 24])
        doc = self.stand.measure()
        missing = [f for f in required if "." not in f and f not in doc]
        self.assertEqual(missing, [], f"схема офиса просит поля, которых "
                                      f"производитель не пишет: {missing}")

    def test_the_old_collapsed_names_are_asked_by_nobody_as_a_document_field(self):
        """Ни один читатель дерева не спрашивает у ДОКУМЕНТА старое имя."""
        import ast
        old = {"schedule" + "_axis", "cadence" + "_axis",
               "curated" + "_vs" + "_floor"}
        offenders = []
        for path in sorted((_REPO / "spa_core" / "monitoring").rglob("*.py")) + \
                sorted((_REPO / "scripts").glob("*.py")):
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for node in ast.walk(tree):
                # observed(doc, "<имя>", kind=dict) — сильное чтение ДОКУМЕНТА
                if (isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Name)
                        and node.func.id == "observed"
                        and len(node.args) >= 2
                        and isinstance(node.args[1], ast.Constant)
                        and node.args[1].value in old
                        and any(k.arg == "kind" for k in node.keywords)):
                    offenders.append(f"{path.name}:{node.lineno} {node.args[1].value}")
        self.assertEqual(offenders, [],
                         f"старое имя спрошено у документа: {offenders}")


if __name__ == "__main__":
    unittest.main()
