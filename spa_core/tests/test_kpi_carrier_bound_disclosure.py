"""ADR-1155: «носитель об этом не говорит» ПЕРЕСТАЁТ быть литералом и становится ЗАМЕРОМ.

Предмет
=======
`spa_core/analytics/portfolio_kpi_census.py` печатал у двух KPI §33 («Optimal
Policy-Compliant APY», «Yield Gap») причину, оканчивающуюся словами «носитель об этом не
говорит», и у первого из них ещё и поле носителя `lower_bound_declared_in_carrier=False`.
Оба были НАБРАНЫ РУКАМИ: у носителя (`cio_brief`, печатник чисел под именами владельца)
этого не спрашивал никто. Начни носитель говорить — перепись сказала бы «не говорит» с
кодом 0, и ни один сторож бы не возразил.

Что здесь закреплено
====================
* дверь `carrier_bound_disclosure` отвечает ТРЕМЯ исходами, и третий («не измерено»)
  отличим от «молчит» — инв. #17;
* у каждого исхода есть ОБРАТНАЯ половина: та же дверь на соседней сцене отвечает иначе;
* «объявлено, но в выдачу не попадает» — отдельная причина МОЛЧАНИЯ, а не «сказано»:
  объявление без читателя словом носителя не является;
* вторая КОПИЯ строки у печатника словом не считается — значением обязано быть ИМЯ
  константы (иначе сверка слова носителя стала бы сверкой опечаток);
* `measure_optimal_apy` / `measure_yield_gap` своего литерала о молчании носителя НЕ
  несут вовсе (AST), то есть ответ может прийти только из двери;
* ПАРИТЕТ с ЖИВЫМ носителем: форма, которую спрашивает перепись, и форма, которой носитель
  говорит, — одна; разойдись они, перепись спрашивала бы то, чего носитель не обещал;
* род числа НЕ повышается от того, что носитель заговорил: нижняя граница, названная
  нижней границей, оптимумом не становится (ложное усиление — `PRODUCED_KINDS` не растёт).

Время и дерево
==============
Литеральных дат нет; дерево носителя — ВХОД двери (`carrier_module_text` в носителях),
поэтому сцены герметичны и не зависят от того, из какого дерева запущен pytest
(класс ADR-1127: ввоз по имени мерил бы дерево процесса, а не названное).
"""
from __future__ import annotations

import ast
import os
import shutil
import tempfile
import unittest

from spa_core.analytics import portfolio_kpi_census as PK
from spa_core.analytics.transaction_economics import UNMEASURED

# ─────────────────────────── материал сцен ───────────────────────────────────
#: Печатник в форме, которой носитель объявляет единицу: константа → словарь выдачи.
_SAID = '''
OWNER_OPTIMUM_BOUND = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"numbers_unit": "pp", "optimum_bound": OWNER_OPTIMUM_BOUND}
    return out
'''

#: Та же форма, но ключ кладётся присваиванием в элемент — тоже выдача.
_SAID_SUBSCRIPT = '''
OWNER_OPTIMUM_BOUND = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"numbers_unit": "pp"}
    out["optimum_bound"] = OWNER_OPTIMUM_BOUND
    return out
'''

#: Константы нет вовсе — носитель рода своего числа не называет.
_SILENT = '''
def _owner_numbers(rec: dict) -> dict:
    out: dict = {"numbers_unit": "pp"}
    return out
'''

#: Объявлено и НЕ доезжает до выдачи — объявление без читателя.
_DECLARED_NOT_EMITTED = '''
OWNER_OPTIMUM_BOUND = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"numbers_unit": "pp"}
    return out
'''

#: Объявлено пустой строкой — сказано ничего.
_EMPTY = '''
OWNER_OPTIMUM_BOUND = "   "


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"optimum_bound": OWNER_OPTIMUM_BOUND}
    return out
'''

#: Печатника нет — форма носителя изменилась, спрашивать нечем.
_NO_EMITTER = '''
OWNER_OPTIMUM_BOUND = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"
'''

#: Значение собирается в рантайме — прочитать СЛОВО носителя нечем.
_CONST_NOT_LITERAL = '''
PREFIX = "нижняя"
OWNER_OPTIMUM_BOUND = PREFIX + " граница"


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"optimum_bound": OWNER_OPTIMUM_BOUND}
    return out
'''

#: Константа доезжает до выдачи, но под ДРУГИМ ключом — читатель, спрашивающий
#: объявленный ключ, слова не получит.
_WRONG_KEY = '''
OWNER_OPTIMUM_BOUND = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"numbers_unit": OWNER_OPTIMUM_BOUND}
    return out
'''

#: Объявление с аннотацией типа — та же форма объявления, другой узел AST.
_SAID_ANNOTATED = '''
OWNER_OPTIMUM_BOUND: str = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"optimum_bound": OWNER_OPTIMUM_BOUND}
    return out
'''

#: Объявление спрятано ВНУТРИ функции: модульной константы у носителя нет.
_CONST_INSIDE_A_FUNCTION = '''
def _owner_numbers(rec: dict) -> dict:
    OWNER_OPTIMUM_BOUND = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"
    out: dict = {"optimum_bound": OWNER_OPTIMUM_BOUND}
    return out
'''

#: ВТОРАЯ КОПИЯ строки у печатника: константа в выдачу не попадает.
_SECOND_COPY = '''
OWNER_OPTIMUM_BOUND = "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"


def _owner_numbers(rec: dict) -> dict:
    out: dict = {"optimum_bound": "optimal_apy_pp — НИЖНЯЯ ГРАНИЦА оптимума"}
    return out
'''


def _carriers(text, reason=None):
    """Носители в минимальной форме: предмет двери — ТЕКСТ модуля носителя и причина."""
    return {"carrier_module_text": text, "carrier_module_reason": reason}


class TheDoorAnswersInThreeKinds(unittest.TestCase):
    """Три исхода, и у каждого — соседняя сцена с ДРУГИМ ответом."""

    def test_a_carrier_that_declares_and_emits_is_said_with_a_named_address(self):
        d = PK.carrier_bound_disclosure(_carriers(_SAID))
        self.assertEqual(d["outcome"], PK.BOUND_SAID)
        self.assertIsNone(d["cause"])
        self.assertIn("_owner_numbers", d["where"])
        self.assertIn("optimum_bound", d["where"])
        self.assertIn("НИЖНЯЯ ГРАНИЦА", d["word"])

    def test_the_subscript_form_of_emitting_counts_as_the_carrier_speaking(self):
        self.assertEqual(PK.carrier_bound_disclosure(_carriers(_SAID_SUBSCRIPT))["outcome"],
                         PK.BOUND_SAID)

    def test_a_carrier_without_the_constant_is_silent_and_the_cause_is_named(self):
        d = PK.carrier_bound_disclosure(_carriers(_SILENT))
        self.assertEqual(d["outcome"], PK.BOUND_SILENT)
        self.assertEqual(d["cause"], "constant_absent")
        self.assertIn(PK.CARRIER_BOUND_CONST, d["reason"])

    def test_declared_but_not_emitted_is_silence_with_its_own_cause(self):
        """Объявление без читателя — не «сказано»: это половина правила, а не придирка."""
        d = PK.carrier_bound_disclosure(_carriers(_DECLARED_NOT_EMITTED))
        self.assertEqual(d["outcome"], PK.BOUND_SILENT)
        self.assertEqual(d["cause"], "declared_but_not_emitted")
        # слово ПРОЧИТАНО (его видно), но до выдачи не доезжает — и это сказано раздельно
        self.assertIn("НИЖНЯЯ ГРАНИЦА", d["word"])
        self.assertIsNone(d["where"])

    def test_an_empty_declaration_is_silence_not_speech(self):
        d = PK.carrier_bound_disclosure(_carriers(_EMPTY))
        self.assertEqual((d["outcome"], d["cause"]), (PK.BOUND_SILENT, "value_empty"))

    def test_the_word_under_another_key_does_not_reach_the_declared_reader(self):
        """Ключ — часть формы: читатель спрашивает ОБЪЯВЛЕННЫЙ ключ и под чужим не ищет."""
        d = PK.carrier_bound_disclosure(_carriers(_WRONG_KEY))
        self.assertEqual((d["outcome"], d["cause"]),
                         (PK.BOUND_SILENT, "declared_but_not_emitted"))

    def test_an_annotated_declaration_is_read_the_same_way(self):
        self.assertEqual(PK.carrier_bound_disclosure(_carriers(_SAID_ANNOTATED))["outcome"],
                         PK.BOUND_SAID)

    def test_a_constant_hidden_inside_a_function_is_not_a_module_declaration(self):
        """Предмет — МОДУЛЬНАЯ константа: локальная переменная носителем не объявлена,
        её не может ввезти ни один читатель."""
        d = PK.carrier_bound_disclosure(_carriers(_CONST_INSIDE_A_FUNCTION))
        self.assertEqual((d["outcome"], d["cause"]), (PK.BOUND_SILENT, "constant_absent"))

    def test_a_second_copy_of_the_string_is_not_the_declaration_reaching_the_output(self):
        d = PK.carrier_bound_disclosure(_carriers(_SECOND_COPY))
        self.assertEqual((d["outcome"], d["cause"]),
                         (PK.BOUND_SILENT, "declared_but_not_emitted"))

    def test_an_unreadable_carrier_is_unmeasured_and_not_silence(self):
        d = PK.carrier_bound_disclosure(_carriers(None, reason="FileNotFoundError: нет файла"))
        self.assertEqual(d["outcome"], UNMEASURED)
        self.assertIn("НЕ ИЗМЕРЕНО", d["reason"])
        self.assertIn("FileNotFoundError", d["reason"])

    def test_a_carrier_that_does_not_parse_is_unmeasured(self):
        d = PK.carrier_bound_disclosure(_carriers("def _owner_numbers(:\n"))
        self.assertEqual(d["outcome"], UNMEASURED)
        self.assertIn("не разбирается", d["reason"])

    def test_a_missing_emitter_is_unmeasured_because_the_form_changed(self):
        d = PK.carrier_bound_disclosure(_carriers(_NO_EMITTER))
        self.assertEqual(d["outcome"], UNMEASURED)
        self.assertIn(PK.CARRIER_BOUND_EMITTER, d["reason"])
        self.assertIn("перемерить", d["reason"])

    def test_a_runtime_built_value_is_unmeasured_not_silence(self):
        """«Есть, но прочитать нечем» ≠ «нет»: выдать второе за первое значило бы
        назвать молчанием то, чего мы не читали."""
        d = PK.carrier_bound_disclosure(_carriers(_CONST_NOT_LITERAL))
        self.assertEqual(d["outcome"], UNMEASURED)
        self.assertIn("не строковый литерал", d["reason"])


class TheKpiReasonComesFromTheDoorAndNotFromAnyLiteral(unittest.TestCase):

    @staticmethod
    def _kpi(text, measurer):
        c = {"carrier_module_text": text, "carrier_module_reason": None,
             "optimum_search_text": f'"""{PK.OPTIMUM_LOWER_BOUND_WORDS}, а не оптимум."""',
             "records": [{"target_apy_pp": 5.0, "book_apy_pp": 4.0, "gain_pp": 1.0}],
             "books": {"conservative": [{"target_apy_pp": 5.0, "book_apy_pp": 4.0,
                                         "gain_pp": 1.0}]},
             "books_reason": {}}
        return measurer(c)

    def test_the_tail_tells_said_from_silent_from_unmeasured(self):
        said = self._kpi(_SAID, PK.measure_yield_gap)["reason"]
        silent = self._kpi(_SILENT, PK.measure_yield_gap)["reason"]
        unmeas = self._kpi(None, PK.measure_yield_gap)["reason"]
        self.assertIn("носитель об этом ГОВОРИТ", said)
        self.assertNotIn("не говорит", said)
        self.assertIn("носитель об этом не говорит", silent)
        self.assertIn("НЕ ИЗМЕРЕНО", unmeas)
        self.assertEqual(len({said, silent, unmeas}), 3)

    def test_the_carrier_field_is_true_false_or_none_and_none_means_unmeasured(self):
        def field(text):
            cs = self._kpi(text, PK.measure_optimal_apy)["carriers"]
            return next(c["lower_bound_declared_in_carrier"] for c in cs
                        if "lower_bound_declared_in_carrier" in c)
        self.assertIs(field(_SAID), True)
        self.assertIs(field(_SILENT), False)
        self.assertIsNone(field(None))

    def test_both_kpis_publish_the_measured_block(self):
        for measurer in (PK.measure_optimal_apy, PK.measure_yield_gap):
            with self.subTest(measurer=measurer.__name__):
                self.assertEqual(self._kpi(_SAID, measurer)["bound_disclosure"]["outcome"],
                                 PK.BOUND_SAID)

    def test_neither_measurer_carries_its_own_literal_about_the_carriers_silence(self):
        """Ответ может прийти ТОЛЬКО из двери: у обоих измерителей своей строки нет.

        Предмет — утверждение о НОСИТЕЛЕ, поэтому мерка ищет слово «носител», а не
        «говорит»: первая редакция этой проверки искала второе и покраснела на
        «…а ГОВОРИТ „теряет НЕ МЕНЬШЕ“» — утверждении о ЧИСЛЕ, которое здесь как раз
        и должно стоять. Дефект был у МЕРКИ, а не у кода.
        """
        tree = ast.parse(open(PK.__file__, encoding="utf-8").read())
        for name in ("measure_optimal_apy", "measure_yield_gap"):
            fn = next(n for n in ast.walk(tree)
                      if isinstance(n, ast.FunctionDef) and n.name == name)
            texts = [n.value for n in ast.walk(fn)
                     if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            with self.subTest(measurer=name):
                self.assertFalse([t for t in texts if "носител" in t.lower()],
                                 f"{name} несёт свой литерал о слове носителя")


class TheCarrierIsActuallyReadFromTheNamedTree(unittest.TestCase):
    """Проводка: носители ЧИТАЮТ носителя, и читают его из НАЗВАННОГО дерева.

    Дыра покрытия, найденная мутацией 1/20 первого прогона: сцены подавали
    `carrier_module_text` готовым, поэтому снятие чтения в `load_carriers` не меняло
    ни одного вердикта — дверь молча отвечала бы «не измерено» всегда. Выжившую
    мутацию записывают и ЗАКРЫВАЮТ сценой, а не замазывают.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="c1301-carrier-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _root(self, with_carrier: bool) -> str:
        root = os.path.join(self.tmp, "with" if with_carrier else "without")
        os.makedirs(os.path.join(root, "data"), exist_ok=True)
        if with_carrier:
            dst = os.path.join(root, PK.CARRIER_MODULE_REL)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "w", encoding="utf-8") as fh:
                fh.write(_SAID)
        return root

    def test_load_carriers_reads_the_carrier_module_of_the_named_tree(self):
        c = PK.load_carriers(os.path.join(self._root(True), "data"), self._root(True))
        self.assertIsNotNone(c["carrier_module_text"])
        self.assertIn(PK.CARRIER_BOUND_CONST, c["carrier_module_text"])
        self.assertIsNone(c["carrier_module_reason"])
        self.assertEqual(PK.carrier_bound_disclosure(c)["outcome"], PK.BOUND_SAID)

    def test_a_tree_without_the_carrier_gives_unmeasured_with_a_named_cause(self):
        """Обратная половина той же проводки: дерево БЕЗ носителя — «не измерено»."""
        root = self._root(False)
        c = PK.load_carriers(os.path.join(root, "data"), root)
        self.assertIsNone(c["carrier_module_text"])
        self.assertTrue(c["carrier_module_reason"])
        d = PK.carrier_bound_disclosure(c)
        self.assertEqual(d["outcome"], UNMEASURED)
        self.assertIn(c["carrier_module_reason"], d["reason"])


class TheFormIsTheSameAtBothEnds(unittest.TestCase):
    """Паритет с ЖИВЫМ носителем и отсутствие ложного усиления."""

    def test_the_live_carrier_speaks_in_the_form_the_census_asks_about(self):
        from spa_core.paper_trading import cio_brief
        self.assertTrue(cio_brief.__file__.endswith(PK.CARRIER_MODULE_REL.split("/")[-1]))
        word = getattr(cio_brief, PK.CARRIER_BOUND_CONST, None)
        self.assertIsInstance(word, str)
        self.assertTrue(word.strip())
        out = cio_brief._owner_numbers({"target_apy_pp": 5.0, "book_apy_pp": 4.0, "gain_pp": 1.0})
        self.assertEqual(out[PK.CARRIER_BOUND_OUT_KEY], word,
                         "слово носителя обязано доезжать до его ВЫДАЧИ, а не только "
                         "лежать константой")

    def test_the_live_carrier_text_answers_said_and_the_same_text_without_the_constant_answers_silent(self):
        """Положительный контроль на НАСТОЯЩИХ байтах носителя, в обе стороны."""
        from spa_core.paper_trading import cio_brief
        live = open(cio_brief.__file__, encoding="utf-8").read()
        self.assertEqual(PK.carrier_bound_disclosure(_carriers(live))["outcome"], PK.BOUND_SAID)
        stripped = live.replace(f"{PK.CARRIER_BOUND_CONST} = (", "_RETIRED_BOUND = (", 1)
        d = PK.carrier_bound_disclosure(_carriers(stripped))
        self.assertEqual((d["outcome"], d["cause"]), (PK.BOUND_SILENT, "constant_absent"),
                         "сцена не смогла убрать константу — предпосылка НЕ ОБЕСПЕЧЕНА")

    def test_a_speaking_carrier_does_not_promote_the_kind(self):
        """Нижняя граница, НАЗВАННАЯ нижней границей, оптимумом не становится."""
        self.assertEqual(PK.PRODUCED_KINDS, ("produced",))
        self.assertNotIn("lower_bound_of_declared", PK.PRODUCED_KINDS)
        r = TheKpiReasonComesFromTheDoorAndNotFromAnyLiteral._kpi(_SAID, PK.measure_yield_gap)
        self.assertEqual(r["kind"], "lower_bound_of_declared")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
