"""ADR-1156: доезжает ли слово носителя до ГЛАЗ владельца — ЗАМЕР, а не «ну наверное».

Предмет
=======
ADR-1155 научил носителя (`cio_brief`) объявлять род своих чисел — «optimal_apy_pp» и
«yield_gap_pp» суть НИЖНЯЯ ГРАНИЦА, а не оптимум, — и измерил, что слово доезжает до
ВЫДАЧИ (`carrier_bound_disclosure` → `said`). Своей границей та дверь назвала дословно
следующий вопрос: «доезжает ли слово носителя до ГЛАЗ владельца». Его не задавал никто.

Замер 30.11 (прибор ниже, живой каталог данных, ДО всякой правки): **0 из 2**.

* утренний отчёт владельцу объявления носителя НЕ БРАЛ вовсе, а у строки «Optimal
  policy-compliant APY» стояла ВТОРАЯ КОПИЯ объявления, набранная в отчёте руками;
  строка «Yield gap» — тот самый KPI, который владелец выделил словами «Особенно
  важен», — молчала о роде числа ВОВСЕ;
* страница владельца `/admin/portfolio-summary` ключ выдачи `optimum_bound` не читала
  ни разу.

Вторая копия и есть самое дорогое состояние класса: поверхность ВЫГЛЯДИТ объясняющей,
поэтому второй раз туда никто не посмотрит, — а число, которое читается как «вот сколько
теряет аллокация», говорит «теряем НЕ МЕНЬШЕ столького».

Что здесь закреплено
====================
* три исхода у КАЖДОЙ поверхности, и третий отличим от «молчит» (инв. #17);
* у каждого исхода есть ОБРАТНАЯ половина: соседняя сцена той же дверью отвечает иначе;
* **вторая копия объявления — МОЛЧАНИЕ, а не «сказано»**: поверхность со своей прозой о
  нижней границе, не берущая объявления носителя, получает `silent/unwired`. Это
  несущая проверка: ответь дверь «доходит», и она оправдала бы ровно то состояние,
  ради которого написана;
* у поверхности-ШАБЛОНА спрашивается КЛЮЧ выдачи, а не значение: значение приезжает в
  рантайме, и мерка по значению ответила бы «не доходит» ВСЕГДА — в том числе у
  исправной страницы. Закреплено сценой, где шаблон несёт ключ и НЕ несёт значения;
* «у носителя слова НЕТ» — отдельная причина НЕ ИЗМЕРЕНО (`carrier_has_no_word`), а не
  вина поверхности: доезжать нечему;
* дверь берёт готовый текст ЧУЖОЙ дверью (`daily_report_census.live_report_reader`), а
  доходимость спрашивает ЧУЖИМ `value_reaches` — своей копии ни у той, ни у другой нет;
* ПРОВОДКА живого дерева: настоящий отчёт БЕРЁТ объявление носителя по имени, а
  настоящая страница ЧИТАЕТ ключ выдачи. Разойдись это — вернулась бы вторая копия;
* род числа от доходимости НЕ повышается: нижняя граница, названная нижней границей,
  оптимумом не становится (`PRODUCED_KINDS` не растёт).

Время и дерево
==============
Литеральных дат нет. Дерево поверхностей — ВХОД (`root`), перечень поверхностей — ВХОД
(`surfaces_declared`), читатель готового текста — ВХОД (`report_reader`), момент — ВХОД
(`now`). Поэтому сцены герметичны и не зависят ни от того, из какого дерева запущен
pytest (класс ADR-1127), ни от календаря, ни от соседа по процессу: ни один модульный
атрибут сцены не подменяют (`.claude/rules/deployment.md`, § «СОСЕД ПО ПРОЦЕССУ»).
"""
from __future__ import annotations

import datetime as dt
import os
import tempfile
import unittest

from spa_core.analytics import portfolio_kpi_census as PK
from spa_core.analytics.transaction_economics import UNMEASURED
from spa_core.tests._freshness import ts

# FROZEN-DATE-OK: injected-clock — NOW уезжает АРГУМЕНТОМ в проверяемый код и нигде не
# сверяется со стенными часами: `PK.carrier_word_reaches_owner(..., NOW, ...)` (три сцены) и
# `PK.run(..., now=NOW)`. Подпроцессов, судящих о свежести, файл не поднимает ни одного
# (девятая дверь `.claude/rules/deployment.md` не применима — замер цикла #1303: 0 зовов
# subprocess/Popen), читатель готового текста во всех сценах ИНЪЕКТИРОВАН.
#: Момент — ВХОД сцены, а не стенные часы. Значения не касается ни одна проверка ниже:
#: он лишь уезжает в читателя готового текста, который во всех сценах ИНЪЕКТИРОВАН.
NOW = dt.datetime(2026, 11, 30, 12, 0, tzinfo=dt.timezone.utc)

#: Слово носителя в сценах — КОРОТКОЕ и своё: сцена не обязана повторять живую константу,
#: иначе её правка красила бы батарею по причине, не имеющей к предмету отношения.
WORD = "НИЖНЯЯ ГРАНИЦА оптимума, а не оптимум"

_SAID = {"outcome": PK.BOUND_SAID, "word": WORD, "cause": None}
_CARRIER_SILENT = {"outcome": PK.BOUND_SILENT, "word": None, "cause": "constant_absent",
                   "reason": "носитель не объявляет константу вовсе"}
_CARRIER_UNMEASURED = {"outcome": UNMEASURED, "word": None, "cause": None,
                       "reason": "носитель не прочитан"}

# ─────────────────────────── материал поверхностей ───────────────────────────
#: Поверхность БЕРЁТ объявление носителя по имени — ввозом.
_TAKES_BY_IMPORT = (
    "from spa_core.paper_trading.cio_brief import OWNER_OPTIMUM_BOUND\n"
    "\n\ndef section():\n    return f'• {OWNER_OPTIMUM_BOUND}'\n")

#: Берёт по имени, но через атрибут модуля — та же проводка, другая форма.
_TAKES_BY_ATTRIBUTE = (
    "from spa_core.paper_trading import cio_brief\n"
    "\n\ndef section():\n    return f'• {cio_brief.OWNER_OPTIMUM_BOUND}'\n")

#: 🚨 ВТОРАЯ КОПИЯ: своя проза о нижней границе, объявления носителя НЕ берёт.
_SECOND_COPY = (
    "\ndef section():\n"
    "    return '• Optimal APY — НИЖНЯЯ граница оптимума (поиск перебирает подмножества)'\n")

#: Молчит и ничего своего не говорит.
_SAYS_NOTHING = "\ndef section():\n    return '• Optimal APY: 3,8 пп'\n"

#: Не разбирается интерпретатором — «берёт или не берёт» НЕ ИЗМЕРЕНО.
_UNPARSABLE = "def section(:\n    return 1\n"

#: Шаблон-потребитель, читающий КЛЮЧ выдачи и НЕ несущий значения.
_TEMPLATE_READS_KEY = "<div>{esc(br.optimum_bound)}</div>"
#: Шаблон, ключа не читающий.
_TEMPLATE_NO_KEY = "<div>{esc(br.yield_gap_pp)}</div>"

#: 🚨 Шаблон, НАЗЫВАЮЩИЙ ключ только ПРОЗОЙ. Найдено на самом себе (#1302): пояснение,
#: добавленное на страницу владельца, называет ключ словами, и мерка по подстроке зачла
#: бы комментарий за чтение — ошибка в сторону «доходит», то есть в сторону молчания.
_TEMPLATE_KEY_ONLY_IN_COMMENT = (
    "/* род ставок объявляет носитель → ключ выдачи optimum_bound */\n"
    "<div>{esc(br.yield_gap_pp)}</div>\n")
_TEMPLATE_KEY_ONLY_IN_LINE_COMMENT = (
    "  // печатаем optimum_bound когда-нибудь\n<div>{esc(br.yield_gap_pp)}</div>\n")
_TEMPLATE_KEY_ONLY_IN_HTML_COMMENT = (
    "<!-- optimum_bound сюда -->\n<div>{esc(br.yield_gap_pp)}</div>\n")


def _tree(**files: str) -> str:
    """Одноразовое дерево поверхностей. Дерево — ВХОД двери, а не каталог процесса."""
    root = tempfile.mkdtemp(prefix="spa-eye-")
    for rel, text in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


def _surface(key: str, kind: str, rel: str) -> dict:
    return {"key": key, "kind": kind, "rel": rel, "title": f"поверхность {key}"}


_EYE_PY = _surface("eye", PK.EYE_RENDERED_TEXT, "surf/eye.py")
_EYE_TPL = _surface("page", PK.EYE_KEY_CONSUMER, "surf/page.astro")


def _reader(text: str | None, why: str | None = None):
    """Читатель готового текста — ВХОД. Возврат той же формы, что у чужой двери."""
    def read(_data_dir, _now):
        return (text, "", {}, why)
    return read


def _one(disc: dict, root: str, surface: dict, reader=None) -> dict:
    out = PK.carrier_word_reaches_owner(disc, root, os.path.join(root, "data"), NOW,
                                        report_reader=reader, surfaces_declared=(surface,))
    return out["surfaces"][surface["key"]], out


class TheDoorAnswersInThreeKinds(unittest.TestCase):
    """Три исхода, и у каждого — соседняя сцена с ДРУГИМ ответом."""

    def test_the_word_in_the_finished_text_reaches_and_the_address_is_printed(self):
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT})
        rec, out = _one(_SAID, root, _EYE_PY, _reader(f"шапка\n• {WORD}\nхвост"))
        self.assertEqual(rec["outcome"], PK.REACH_REACHES)
        self.assertIsNone(rec["cause"])
        self.assertIn("surf/eye.py", rec["where"])
        self.assertEqual((out["reaches"], out["silent"], out["unmeasured"]), (1, 0, 0))

    def test_a_surface_that_does_not_take_the_declaration_is_silent_and_unwired(self):
        root = _tree(**{"surf/eye.py": _SAYS_NOTHING})
        rec, _ = _one(_SAID, root, _EYE_PY, _reader("шапка\n• Optimal APY: 3,8 пп"))
        self.assertEqual((rec["outcome"], rec["cause"]), (PK.REACH_SILENT, "unwired"))
        self.assertIs(rec["takes_carrier_name"], False)
        self.assertIn(PK.CARRIER_BOUND_CONST, rec["reason"])

    def test_a_wired_surface_whose_text_lacks_the_value_has_its_own_cause(self):
        """Берёт объявление, а значение до текста не доезжает — ОТДЕЛЬНАЯ причина:
        «проводки нет» и «проводка есть, текста нет» чинятся по-разному."""
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT})
        rec, _ = _one(_SAID, root, _EYE_PY, _reader("шапка без слова"))
        self.assertEqual((rec["outcome"], rec["cause"]), (PK.REACH_SILENT, "wired_but_absent"))
        self.assertIs(rec["takes_carrier_name"], True)

    def test_an_unread_surface_is_unmeasured_not_silent(self):
        root = _tree()                                    # файла поверхности нет вовсе
        rec, out = _one(_SAID, root, _EYE_PY, _reader(f"• {WORD}"))
        self.assertEqual((rec["outcome"], rec["cause"]), (UNMEASURED, "surface_not_read"))
        self.assertEqual((out["reaches"], out["silent"], out["unmeasured"]), (0, 0, 1))

    def test_a_report_that_did_not_build_is_unmeasured_with_the_foreign_reason(self):
        """«Отчёт не собрался» ≠ «слово не доходит»: причина чужая и ПЕЧАТАЕТСЯ."""
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT})
        rec, _ = _one(_SAID, root, _EYE_PY, _reader(None, "сборщик отчёта упал: KeyError"))
        self.assertEqual((rec["outcome"], rec["cause"]), (UNMEASURED, "report_not_built"))
        self.assertIn("KeyError", rec["reason"])

    def test_an_unparsable_surface_without_the_word_is_unmeasured_not_unwired(self):
        """Слова в тексте нет, а разобрать поверхность нечем ⇒ «берёт или нет» НЕ ИЗМЕРЕНО.
        Назови это `unwired` — и дверь обвинила бы поверхность, которой не читала."""
        root = _tree(**{"surf/eye.py": _UNPARSABLE})
        rec, _ = _one(_SAID, root, _EYE_PY, _reader("шапка без слова"))
        self.assertEqual((rec["outcome"], rec["cause"]), (UNMEASURED, "surface_not_parsed"))
        self.assertIsNone(rec["takes_carrier_name"])

    def test_attribute_form_of_taking_the_declaration_counts_as_wiring(self):
        root = _tree(**{"surf/eye.py": _TAKES_BY_ATTRIBUTE})
        rec, _ = _one(_SAID, root, _EYE_PY, _reader("шапка без слова"))
        self.assertEqual(rec["cause"], "wired_but_absent")


class TheSecondCopyIsSilenceNotSpeech(unittest.TestCase):
    """Несущая проверка класса: копия ВЫГЛЯДИТ объяснением и объяснением не является."""

    def test_a_surface_with_its_own_prose_about_the_bound_is_still_silent(self):
        root = _tree(**{"surf/eye.py": _SECOND_COPY})
        text = "• Optimal APY — НИЖНЯЯ граница оптимума (поиск перебирает подмножества)"
        rec, out = _one(_SAID, root, _EYE_PY, _reader(text))
        self.assertEqual((rec["outcome"], rec["cause"]), (PK.REACH_SILENT, "unwired"))
        self.assertEqual(out["reaches"], 0)

    def test_the_same_scene_reaches_once_the_surface_takes_the_carrier_word(self):
        """Обратная половина: та же сцена, та же дверь — ответ ДРУГОЙ."""
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT})
        rec, _ = _one(_SAID, root, _EYE_PY, _reader(f"• {WORD}"))
        self.assertEqual(rec["outcome"], PK.REACH_REACHES)


class ATemplateIsAskedForTheKeyNotTheValue(unittest.TestCase):
    """Значение приезжает в шаблон в рантайме — мерка по значению врала бы ВСЕГДА."""

    def test_a_template_carrying_the_key_and_not_the_value_reaches(self):
        root = _tree(**{"surf/page.astro": _TEMPLATE_READS_KEY})
        self.assertNotIn(WORD, _TEMPLATE_READS_KEY)       # значения в шаблоне НЕТ
        rec, _ = _one(_SAID, root, _EYE_TPL)
        self.assertEqual(rec["outcome"], PK.REACH_REACHES)
        self.assertIn(PK.CARRIER_BOUND_OUT_KEY, rec["where"])

    def test_a_template_without_the_key_is_silent_with_its_own_cause(self):
        root = _tree(**{"surf/page.astro": _TEMPLATE_NO_KEY})
        rec, _ = _one(_SAID, root, _EYE_TPL)
        self.assertEqual((rec["outcome"], rec["cause"]), (PK.REACH_SILENT, "key_unread"))
        self.assertIn(PK.CARRIER_BOUND_OUT_KEY, rec["reason"])

    def test_a_key_named_only_in_prose_is_not_a_read(self):
        """Несущая проверка: комментарий НАЗЫВАЕТ ключ и чтением не является.

        Нашла это не вычитка, а мутация на моей же правке: страница несла слово
        `optimum_bound` ТРИ раза, и одно из трёх — в пояснении, которое я же и добавил.
        Мерка по подстроке объявила бы страницу исправной и при снятом чтении.
        """
        for text in (_TEMPLATE_KEY_ONLY_IN_COMMENT,
                     _TEMPLATE_KEY_ONLY_IN_LINE_COMMENT,
                     _TEMPLATE_KEY_ONLY_IN_HTML_COMMENT):
            with self.subTest(text=text.splitlines()[0]):
                self.assertIn(PK.CARRIER_BOUND_OUT_KEY, text)      # проза ключ НАЗЫВАЕТ
                root = _tree(**{"surf/page.astro": text})
                rec, _ = _one(_SAID, root, _EYE_TPL)
                self.assertEqual((rec["outcome"], rec["cause"]),
                                 (PK.REACH_SILENT, "key_unread"))

    def test_the_same_template_reaches_once_the_code_reads_the_key(self):
        """Обратная половина: к той же прозе добавлено ЧТЕНИЕ — ответ меняется."""
        text = _TEMPLATE_KEY_ONLY_IN_COMMENT + _TEMPLATE_READS_KEY
        root = _tree(**{"surf/page.astro": text})
        rec, _ = _one(_SAID, root, _EYE_TPL)
        self.assertEqual(rec["outcome"], PK.REACH_REACHES)

    def test_the_real_owner_page_reads_the_key_in_code_not_only_in_prose(self):
        """Живая страница: ключ обязан стоять в КОДЕ. Она же и несёт его в пояснении."""
        rel = next(s["rel"] for s in PK.OWNER_EYE_SURFACES if s["kind"] == PK.EYE_KEY_CONSUMER)
        with open(os.path.join(PK.REPO_ROOT, rel), encoding="utf-8") as fh:
            text = fh.read()
        self.assertGreater(text.count(PK.CARRIER_BOUND_OUT_KEY), 1,
                           "страница несёт ключ и в прозе — предпосылка сцены не обеспечена")
        self.assertIn(PK.CARRIER_BOUND_OUT_KEY, PK._template_code_only(text))

    def test_a_template_surface_never_consults_the_report_reader(self):
        """Шаблон не спрашивает готовый текст: позови дверь читателя — и вердикт о
        странице зависел бы от того, собрался ли ЧУЖОЙ отчёт."""
        calls: list = []

        def exploding(_d, _n):
            calls.append(1)
            raise AssertionError("шаблон не вправе спрашивать готовый текст")

        root = _tree(**{"surf/page.astro": _TEMPLATE_READS_KEY})
        rec, _ = _one(_SAID, root, _EYE_TPL, exploding)
        self.assertEqual(rec["outcome"], PK.REACH_REACHES)
        self.assertEqual(calls, [])


class WhenTheCarrierHasNoWord(unittest.TestCase):
    """Доезжать нечему — это НЕ ИЗМЕРЕНО с ОТДЕЛЬНОЙ причиной, а не вина поверхности."""

    def test_a_silent_carrier_makes_every_surface_unmeasured_with_a_named_cause(self):
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT, "surf/page.astro": _TEMPLATE_READS_KEY})
        out = PK.carrier_word_reaches_owner(_CARRIER_SILENT, root, os.path.join(root, "data"),
                                            NOW, report_reader=_reader(f"• {WORD}"),
                                            surfaces_declared=(_EYE_PY, _EYE_TPL))
        self.assertEqual((out["reaches"], out["silent"], out["unmeasured"]), (0, 0, 2))
        for rec in out["surfaces"].values():
            self.assertEqual((rec["outcome"], rec["cause"]), (UNMEASURED, "carrier_has_no_word"))
        self.assertIsNone(out["word"])
        self.assertEqual(out["carrier_outcome"], PK.BOUND_SILENT)

    def test_an_unmeasured_carrier_is_not_reported_as_a_silent_one(self):
        """Носитель НЕ ПРОЧИТАН и носитель МОЛЧИТ — разные состояния, и хвост их различает."""
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT})
        rec, out = _one(_CARRIER_UNMEASURED, root, _EYE_PY, _reader(f"• {WORD}"))
        self.assertEqual(rec["cause"], "carrier_has_no_word")
        self.assertEqual(out["carrier_outcome"], UNMEASURED)

    def test_a_blank_word_is_not_a_word(self):
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT})
        rec, _ = _one({"outcome": PK.BOUND_SAID, "word": "   "}, root, _EYE_PY,
                      _reader("• текст"))
        self.assertEqual((rec["outcome"], rec["cause"]), (UNMEASURED, "carrier_has_no_word"))


class TheTallyAndTheDeclaredListAgree(unittest.TestCase):

    def test_three_outcomes_sum_to_the_declared_number_of_surfaces(self):
        root = _tree(**{"surf/eye.py": _SAYS_NOTHING, "surf/page.astro": _TEMPLATE_READS_KEY})
        out = PK.carrier_word_reaches_owner(_SAID, root, os.path.join(root, "data"), NOW,
                                            report_reader=_reader("без слова"),
                                            surfaces_declared=(_EYE_PY, _EYE_TPL))
        self.assertEqual(out["surfaces_declared"], 2)
        self.assertEqual(out["reaches"] + out["silent"] + out["unmeasured"],
                         out["surfaces_declared"])
        self.assertEqual((out["reaches"], out["silent"]), (1, 1))

    def test_the_declared_surfaces_are_the_default_and_are_two(self):
        """Умолчание есть ОБЪЯВЛЕННЫЙ перечень: боевой зов входа не передаёт."""
        self.assertEqual(len(PK.OWNER_EYE_SURFACES), 2)
        kinds = {s["kind"] for s in PK.OWNER_EYE_SURFACES}
        self.assertEqual(kinds, {PK.EYE_RENDERED_TEXT, PK.EYE_KEY_CONSUMER})
        for s in PK.OWNER_EYE_SURFACES:
            self.assertEqual(set(s), {"key", "kind", "rel", "title"})


class TheLiveWiringHoldsInTheNamedTree(unittest.TestCase):
    """Проводка живого дерева: разойдись она — вернулась бы вторая копия."""

    def setUp(self) -> None:
        self.root = PK.REPO_ROOT

    def test_the_real_morning_report_takes_the_carrier_declaration_by_name(self):
        rel = next(s["rel"] for s in PK.OWNER_EYE_SURFACES if s["kind"] == PK.EYE_RENDERED_TEXT)
        with open(os.path.join(self.root, rel), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIs(PK._surface_takes_carrier_name(text, PK.CARRIER_BOUND_CONST), True,
                      f"{rel} перестал брать объявление носителя — вторая копия вернулась")

    def test_the_real_owner_page_reads_the_declared_output_key(self):
        rel = next(s["rel"] for s in PK.OWNER_EYE_SURFACES if s["kind"] == PK.EYE_KEY_CONSUMER)
        with open(os.path.join(self.root, rel), encoding="utf-8") as fh:
            self.assertIn(PK.CARRIER_BOUND_OUT_KEY, fh.read(),
                          f"{rel} перестал читать ключ выдачи — слову нечем приехать")

    def test_the_foreign_doors_this_measure_leans_on_still_exist(self):
        """Прибор чужой двери НЕ копирует. Исчезни она — это НЕ ИЗМЕРЕНО, а не «чисто»."""
        from spa_core.analytics import daily_report_census as drc
        self.assertTrue(callable(getattr(drc, "live_report_reader", None)))
        self.assertTrue(callable(getattr(drc, "value_reaches", None)))
        self.assertIs(drc.value_reaches(WORD, "word", f"• {WORD}"), True)
        self.assertIs(drc.value_reaches(WORD, "word", "• без слова"), False)


class TheMeasureIsWiredIntoTheReport(unittest.TestCase):
    """Дыра покрытия, закрытая ДО мутаций: сцена подаёт прибор ЦЕЛИКОМ (`run`).

    Урок #1202/#1217 повторялся шесть циклов подряд: выжившая мутация чаще всего
    указывает не на код, а на то, что прибор НИ ОДНОЙ сценой не подан целиком, и
    снятие проводки проходит незамеченным.
    """

    #: Носитель В ОДНОРАЗОВОМ ДЕРЕВЕ, говорящий слово объявленной формой. Без него
    #: дерево отвечает «слова нет» — и находки о поверхностях быть НЕ ДОЛЖНО. Первая
    #: редакция этой сцены носителя не сажала и покраснела: дефект был у СЦЕНЫ, не у кода.
    CARRIER = (f'OWNER_OPTIMUM_BOUND = "{WORD}"\n\n\n'
               'def _owner_numbers(rec: dict) -> dict:\n'
               '    return {"optimum_bound": OWNER_OPTIMUM_BOUND}\n')

    def _run_on(self, surface_text: str, carrier: str | None = None) -> dict:
        files = {PK.OWNER_EYE_SURFACES[0]["rel"]: surface_text,
                 PK.OWNER_EYE_SURFACES[1]["rel"]: _TEMPLATE_READS_KEY}
        if carrier is not None:
            files[PK.CARRIER_MODULE_REL] = carrier
        root = _tree(**files)
        return PK.run(root=root, data_dir=os.path.join(root, "data"), write=False, now=NOW)

    def test_a_silent_surface_becomes_a_named_finding_of_the_census(self):
        doc = self._run_on(_SECOND_COPY, carrier=self.CARRIER)
        codes = [f["code"] for f in doc["findings"]]
        self.assertIn("bound_word_does_not_reach_owner_eyes", codes)
        msg = next(f["message"] for f in doc["findings"]
                   if f["code"] == "bound_word_does_not_reach_owner_eyes")
        self.assertIn("morning_report", msg)

    def test_the_measure_rides_in_the_document_and_declares_its_surfaces(self):
        doc = self._run_on(_SECOND_COPY, carrier=self.CARRIER)
        self.assertIn("bound_word_reach", doc)
        self.assertEqual(doc["declared"]["bound_reach_outcomes"],
                         [PK.REACH_REACHES, PK.REACH_SILENT, UNMEASURED])
        self.assertEqual(len(doc["declared"]["owner_eye_surfaces"]),
                         len(PK.OWNER_EYE_SURFACES))

    def test_an_unmeasured_surface_is_named_in_the_unmeasured_list(self):
        """Носителя в одноразовом дереве нет ⇒ слова нет ⇒ ОБЕ поверхности «не измерено»,
        и каждая обязана быть НАЗВАНА, а не молча исчезнуть из вердикта (инв. #17)."""
        doc = self._run_on(_SECOND_COPY)
        named = [u for u in doc["unmeasured"] if "доходимость слова носителя" in u]
        self.assertEqual(len(named), len(PK.OWNER_EYE_SURFACES))
        self.assertTrue(all("носителя" in u for u in named))
        # Обратная половина: слова НЕТ ⇒ находки о поверхностях быть не должно ни одной.
        # Иначе дверь обвиняла бы поверхность в молчании о том, чего ей не давали.
        self.assertNotIn("bound_word_does_not_reach_owner_eyes",
                         [f["code"] for f in doc["findings"]])


class TheRealReportCarriesTheCarrierWord(unittest.TestCase):
    """Положительный контроль самой правки — через НАСТОЯЩИЙ рендер секции отчёта."""

    #: Запись ленты в минимальной форме: предмет — НЕ числа, а строка о роде рядом с ними.
    #: Отметка ОТНОСИТЕЛЬНАЯ (`_freshness.ts`), а не литеральная дата: секция о свежести не
    #: судит, но `generated_at` есть понятие свежести, и литерал рядом с ним — бомба
    #: замедленного действия (`.claude/rules/deployment.md`, приём №2). Литерал
    #: `2026-11-30T08:00:00+00:00` краснил `test_frozen_date_ratchet` на чистом
    #: `origin/main` с момента доставки ADR-1156 (замер цикла #1303); база храповика
    #: только убывает, дописывать в неё файл ЗАПРЕЩЕНО — чинится фикстура.
    REC = ('{"book_id": "conservative", "generated_at": "' + ts(hours_ago=1.0) + '", '
           '"book_apy_pp": 3.825, "target_apy_pp": 3.833, "gain_pp": 0.008, '
           '"required_gain_pp": 0.5, "verdict": "HOLD"}\n')

    def _section(self) -> str:
        from pathlib import Path
        from spa_core.telegram.reports import daily as D
        root = _tree(**{f"data/{D._CIO_RECORD_FILENAME}": self.REC})
        return D._build_cio_section(Path(os.path.join(root, "data")))

    def test_the_word_of_the_carrier_appears_in_the_rendered_section(self):
        from spa_core.analytics import daily_report_census as drc
        from spa_core.paper_trading.cio_brief import OWNER_OPTIMUM_BOUND
        section = self._section()
        self.assertIs(drc.value_reaches(OWNER_OPTIMUM_BOUND, "word", section), True,
                      "секция отчёта перестала печатать слово носителя о нижней границе")

    def test_the_section_does_not_carry_a_second_copy_of_the_declaration(self):
        """Копия и слово носителя одновременно — это ДВА объявления одного и того же.
        Держится на том, что слово носителя В СЕКЦИИ РОВНО ОДНО."""
        from spa_core.paper_trading.cio_brief import OWNER_OPTIMUM_BOUND
        self.assertEqual(self._section().count(OWNER_OPTIMUM_BOUND), 1)

    def test_the_numbers_themselves_did_not_move_a_single_digit(self):
        """Правка — о РОДЕ числа, не о числе: оба числа печатаются ровно как прежде."""
        section = self._section()
        self.assertIn("3,833 пп", section)
        self.assertIn("0,008 пп", section)


class ReachDoesNotPromoteTheNumberKind(unittest.TestCase):
    """Ложного усиления нет: граница, названная границей, оптимумом не становится."""

    def test_produced_kinds_do_not_include_the_lower_bound(self):
        self.assertNotIn("lower_bound_of_declared", PK.PRODUCED_KINDS)
        self.assertEqual(PK.PRODUCED_KINDS, ("produced",))

    def test_the_door_writes_nothing(self):
        """Дверь только ЧИТАЕТ: ни одного файла в дереве поверхностей не появляется."""
        root = _tree(**{"surf/eye.py": _TAKES_BY_IMPORT})
        before = sorted(os.listdir(os.path.join(root, "surf")))
        _one(_SAID, root, _EYE_PY, _reader(f"• {WORD}"))
        self.assertEqual(sorted(os.listdir(os.path.join(root, "surf"))), before)
        self.assertFalse(os.path.exists(os.path.join(root, "data")))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
