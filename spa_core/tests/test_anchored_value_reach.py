"""Ось читателя §34: ПРИВЯЗКА числа к ярлыку пункта (ADR-1159, цикл #1306).

Предмет. Точная половина оси (``renderings``) ищет ПОДСТРОКУ по всему тексту отчёта и
поэтому обязана требовать ≥``MIN_SIGNIFICANT_DIGITS`` значащих цифр: «36» или «0»
совпали бы с чем угодно, и совпадение не было бы уликой. У двух пунктов приказа
владельца рендера с такой точностью нет ВОВСЕ — ``Switching cost`` = 36,00 $ (две цифры)
и ``Yield gap`` = 0,008 пп (одна), — и мера отвечала «НЕ ИЗМЕРЕНО» о числах, которые
владелец читает каждое утро («• Switching cost: 36,00 $»). Это свойство ДВЕРИ, а не
производителя, и порог понижать запрещено (инв. #16).

Вторая половина снимает случайность БЕЗ второго порога: ярлык пункта НАЗЫВАЕТ, кому
принадлежит стоящее рядом число, а сверяется РАВЕНСТВО значения носителя и напечатанного
токена на той точности, с которой токен напечатан. Равенство — утверждение, а не
совпадение.

Порядок проверок здесь — контроль В ОБЕ СТОРОНЫ у каждого звена, и каждое звено живёт
ОТДЕЛЬНЫМ тестом, а не ``subTest``-петлёй: падение внутри ``subTest`` выходит строкой
``SUBFAILED(...)`` с параметром в имени, и прибор мутаций, сличающий НАБОР упавших имён,
такого контроля НЕ ВИДИТ (находка цикла #1305, заказ G1118 п. 3).

# FROZEN-DATE-OK: нет ни одной литеральной даты — сцены говорят о ТЕКСТЕ и ЧИСЛАХ,
# времени в предмете нет вовсе.
"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from spa_core.analytics import daily_report_census as drc

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_CENSUS_REL = pathlib.Path("spa_core") / "analytics" / "daily_report_census.py"

#: Строка CIO-секции ровно той формы, которую печатает писатель отчёта владельцу.
SEEN = "🧠 Portfolio CIO\n• Switching cost: 36,00 $\n• Yield gap: 0,008 пп при пороге 0,500 пп"


class TheAnchoredAxisMeasuresWhatTheOwnerReadsNextToTheLabel(unittest.TestCase):
    """Дверь ``anchored_reach``: три исхода, равенство вместо вхождения, границы токена."""

    def test_a_two_digit_amount_reaches_the_owner_through_the_label(self):
        """36,00 $ — две значащие цифры, точной оси он недоступен, владелец его ВИДИТ."""
        ev = drc.reach_evidence(36.0, "money", SEEN, "Switching cost")
        self.assertIs(ev["reach"], True, ev)
        self.assertEqual(ev["how"], "anchored")
        self.assertEqual(ev["token"], "36,00")
        self.assertEqual(ev["decimals"], 2)

    def test_the_same_text_without_a_label_stays_unmeasured(self):
        """Обратная половина: без ярлыка привязать нечем, и это НЕ «не доходит».

        Совпади этот ответ с предыдущим — привязка была бы не несущей, а правка
        «мера находит больше» оказалась бы ложным усилением."""
        self.assertIsNone(drc.value_reaches(36.0, "money", SEEN))

    def test_a_one_digit_rate_reaches_the_owner_through_the_label(self):
        ev = drc.reach_evidence(0.008145, "rate", SEEN, "Yield gap")
        self.assertIs(ev["reach"], True, ev)
        self.assertEqual(ev["token"], "0,008")
        self.assertEqual(ev["decimals"], 3)

    def test_a_substring_is_not_an_equality(self):
        """«136,00» СОДЕРЖИТ «36,00» — и ответ обязан быть `False`.

        Это и есть разница между вхождением подстроки и равенством числа; будь вторая
        ось подстрочной, порог значимости пришлось бы вводить ей тоже."""
        ev = drc.reach_evidence(36.0, "money", "• Switching cost: 136,00 $", "Switching cost")
        self.assertIs(ev["reach"], False, ev)
        self.assertIn("не равно", ev["reason"])

    def test_the_label_present_without_an_equal_number_is_a_measured_refusal(self):
        ev = drc.reach_evidence(36.0, "money", "• Switching cost: 48,00 $", "Switching cost")
        self.assertIs(ev["reach"], False, ev)
        self.assertEqual(ev["label_lines"], 1)

    def test_the_label_absent_is_unmeasured_with_a_named_cause(self):
        """Третий исход (инв. #17): «привязать нечем» отличимо и от «нет», и от «да»."""
        ev = drc.reach_evidence(36.0, "money", "• Что-то ещё: 36,00 $", "Switching cost")
        self.assertIsNone(ev["reach"])
        self.assertEqual(ev["label_lines"], 0)
        self.assertIn("привязать нечем", ev["reason"])

    def test_an_unbuilt_report_stays_distinct_from_an_empty_one(self):
        self.assertIsNone(drc.value_reaches(36.0, "money", None, "Switching cost"))
        self.assertEqual(drc.reach_evidence(36.0, "money", None)["reason"], "отчёт не собран")
        empty = drc.reach_evidence(36.0, "money", "", "Switching cost")
        self.assertIsNone(empty["reach"])
        self.assertIn("привязать нечем", empty["reason"])

    def test_a_non_numeric_value_says_so_instead_of_guessing(self):
        """Слово и перечень привязкой не судятся — и дверь говорит это вслух.

        Именно поэтому привязка НЕ МОЖЕТ заменить точную ось: у `Decision` (HOLD) и
        `Reason` (перечень) привязывать нечего, и обе половины нужны обе."""
        ev = drc.anchored_reach("HOLD", "Decision", "• Decision: HOLD")
        self.assertIsNone(ev["reach"])
        self.assertIn("не число", ev["reason"])

    def test_the_token_does_not_start_behind_a_word_character(self):
        """Ловушка `aave_v3`: жадный токен проглотил бы настоящее число пункта.

        Без запрета на начало за словесным символом разбор открыл бы токен на «3» из
        `aave_v3` и съел «3 15 000,00», то есть ответил бы «не доходит» о числе, которое
        напечатано. Ошибка ушла бы в сторону НАХОДКИ."""
        line = "• Target allocation: aave_v3 15 000,00 $ · compound_v3 25 000,00 $"
        ev = drc.anchored_reach(15000.0, "Target allocation", line)
        self.assertIs(ev["reach"], True, ev)
        self.assertEqual(ev["token"], "15 000,00")
        self.assertIs(drc.anchored_reach(25000.0, "Target allocation", line)["reach"], True)
        self.assertIs(drc.anchored_reach(31500000.0, "Target allocation", line)["reach"], False)

    def test_both_printing_conventions_are_read_and_neither_is_guessed(self):
        """RU «0,008» и EN «0.008» — одно число; читается равенством, а не догадкой."""
        self.assertIs(drc.anchored_reach(0.008145, "Yield gap", "• Yield gap: 0.008 pp")["reach"], True)
        self.assertIs(drc.anchored_reach(0.008145, "Yield gap", "• Yield gap: 0,008 пп")["reach"], True)
        self.assertIs(drc.anchored_reach(15000.0, "X", "• X: 15,000.00 $")["reach"], True)
        self.assertIs(drc.anchored_reach(15000.0, "X", "• X: 15 000,00 $")["reach"], True)
        # УЗКИЙ пробел — ровно та форма, которую печатает RU-ветка `renderings`
        self.assertIs(drc.anchored_reach(15000.0, "X", "• X: 15 000,00 $")["reach"], True)
        self.assertIs(drc.anchored_reach(15000.0, "X", "• X: 15 000,00 $")["reach"], True)

    def test_the_sign_is_not_judged_and_this_is_said_out_loud(self):
        """Направление хода несут слово и стрелка, а не знак числа — сверяется модуль."""
        self.assertIs(drc.anchored_reach(-36.0, "Switching cost",
                                         "• Switching cost: 36,00 $")["reach"], True)

    def test_equality_is_judged_at_the_printed_precision_not_literally(self):
        """«0,009» у ярлыка равно 0.0094 на напечатанной точности и НЕ равно 0.008145."""
        self.assertIs(drc.anchored_reach(0.0094, "Yield gap", "• Yield gap: 0,009 пп")["reach"], True)
        self.assertIs(drc.anchored_reach(0.008145, "Yield gap", "• Yield gap: 0,009 пп")["reach"], False)

    def test_an_unparsed_token_is_not_read_as_zero(self):
        """Неразобранный токен даёт ПУСТОЙ список чтений, а не «ноль» (инв. #17).

        Нашла это СВОЯ ЖЕ батарея: первая редакция разбора читала «1.2.3» как 123 —
        дробных разделителей два, но под RU-конвенцией точка считалась разделителем
        тысяч, и неразобранный токен превращался в ответ. Группы обязаны быть
        правильными (1…3, далее ровно 3), иначе чтения нет."""
        self.assertEqual(drc._token_readings("1.2.3"), [])
        self.assertEqual(drc._token_readings("1,2,3"), [])
        self.assertEqual(drc._token_readings(""), [])

    def test_only_the_reading_whose_groups_are_well_formed_survives(self):
        """«36,00» — не EN-форма тысяч (группа из двух цифр), и чтение 3600 ВЫДУМАНО."""
        self.assertEqual(drc._token_readings("36,00"), [(36.0, 2)])
        self.assertEqual(drc._token_readings("15,000.00"), [(15000.0, 2)])
        self.assertEqual(drc._token_readings("1.000,00"), [(1000.0, 2)])
        self.assertEqual(drc._token_readings("1 613,26"), [(1613.26, 2)])
        # первая группа длиннее трёх цифр ⇒ разделителем тысяч запятая быть не может,
        # и чтение «1234567» ВЫДУМАНО бы: остаётся ровно одно, дробное
        self.assertEqual(drc._token_readings("1234,567"), [(1234.567, 3)])

    def test_the_threshold_of_the_precise_axis_is_not_lowered(self):
        """Порог значимости — защита точной оси, и правка его НЕ ТРОГАЕТ (инв. #16)."""
        self.assertEqual(drc.MIN_SIGNIFICANT_DIGITS, 3)
        self.assertEqual(drc.renderings(36.0, "money"), [])
        self.assertEqual(drc.renderings(0.008145, "rate"), [])
        self.assertIn("1613.26", drc.renderings(1613.26, "money"))

    def test_the_precise_axis_answers_first_and_its_refusal_stands(self):
        """Порядок осей — несущая часть, а не стиль.

        Европейская форма «1.000,00» не содержит ни одного точного рендера 1000,00 $
        («1000» · «1,000» · «1 000»), поэтому точная ось выносит ИЗМЕРЕННОЕ «не
        доходит». Привязка то же число ПРОЧТЁТ и найдёт равным — и переписывать вердикт
        не вправе: иначе правка сдвинула бы уже измеренные ворота, а не добавила ответ
        там, где его не было. Обе половины сцены названы, чтобы она не была
        тавтологичной."""
        order = "• Switching cost: 1.000,00 $"
        self.assertIs(drc.anchored_reach(1000.0, "Switching cost", order)["reach"], True)
        ev = drc.reach_evidence(1000.0, "money", order, "Switching cost")
        self.assertIs(ev["reach"], False, ev)
        self.assertEqual(ev["how"], "precise")

    def test_a_found_precise_rendering_keeps_its_verdict_and_its_name(self):
        ev = drc.reach_evidence(1613.26, "money", "• Break-even: 1 613,26 дн", "Break-even")
        self.assertIs(ev["reach"], True, ev)
        self.assertEqual(ev["how"], "precise")

    def test_the_wrapper_has_no_second_parser_of_its_own(self):
        """`value_reaches` — тонкая обёртка: два объявления одной меры разошлись бы."""
        for args in ((36.0, "money", SEEN, "Switching cost"),
                     (36.0, "money", SEEN, None),
                     (0.008145, "rate", SEEN, "Yield gap"),
                     (1613.26, "money", SEEN, "Break-even")):
            self.assertIs(drc.value_reaches(*args), drc.reach_evidence(*args)["reach"])

    def test_a_composite_kind_passes_the_label_down_to_every_part(self):
        text = "• Target allocation: aave_v3 36,00 $ · compound_v3 48,00 $"
        ev = drc.reach_evidence({"aave_v3": 36.0, "compound_v3": 48.0}, "allocation",
                                text, "Target allocation")
        self.assertIs(ev["reach"], True, ev)
        self.assertEqual(ev["how"], "composite")
        half = drc.reach_evidence({"aave_v3": 36.0, "compound_v3": 49.0}, "allocation",
                                  text, "Target allocation")
        self.assertIs(half["reach"], False, half)


class TheItemLabelIsThreadedFromTheSpecIntoTheReaderAxis(unittest.TestCase):
    """Проводка: ярлыком привязки служит ИМЯ ПУНКТА, а не что попало.

    Сцены герметичны — своя лента решений и свой текст отчёта, живого ``data/`` не
    касается ни одна. Скипов нет ни одного: «не измерено» не должно быть неотличимо от
    «прошло» (урок #465).
    """

    @staticmethod
    def _items(report_text: str, **fields):
        rec = {"generated_at": "2026-12-01T00:00:00+00:00", "cost_usd": 36.0,
               "gain_pp": 0.008145, "verdict": "HOLD"}
        rec.update(fields)
        return drc.measure_items({"records": [rec]}, report_text, None)["items"]

    def test_the_item_name_printed_by_the_writer_is_the_anchor(self):
        rows = self._items(SEEN)
        self.assertIs(rows["Switching cost"]["report_reach"], True, rows["Switching cost"])
        self.assertEqual(rows["Switching cost"]["reach_how"], "anchored")
        self.assertIs(rows["Yield gap"]["report_reach"], True, rows["Yield gap"])

    def test_renaming_the_label_in_the_report_makes_it_unmeasured_again(self):
        """Обратная половина проводки: не передай меру ярлык — и ответа не будет.

        Будь ярлык в проводке потерян (``label=None``) или подставлен константой, этот
        и предыдущий тест ответили бы ОДИНАКОВО, и проводка не измерялась бы вовсе."""
        rows = self._items("🧠 Portfolio CIO\n• Стоимость перекладки: 36,00 $")
        self.assertIsNone(rows["Switching cost"]["report_reach"])
        self.assertIn("привязать нечем", rows["Switching cost"]["reach_reason"])

    def test_numbers_swapped_between_two_labels_do_not_reach_either_item(self):
        """Привязка связывает ЯРЛЫК с ЕГО числом: перепутанные числа не доходят оба."""
        rows = self._items("🧠 Portfolio CIO\n• Switching cost: 0,008 пп\n• Yield gap: 36,00 $")
        self.assertIs(rows["Switching cost"]["report_reach"], False, rows["Switching cost"])
        self.assertIs(rows["Yield gap"]["report_reach"], False, rows["Yield gap"])

    def test_the_cause_of_unmeasured_is_named_by_the_door_not_retold(self):
        """Прежняя строка склеивала «отчёт не собран» и «рендера нет» союзом «либо»."""
        rows = drc.measure_items({"records": [{"cost_usd": 36.0}]}, None, None)["items"]
        self.assertIsNone(rows["Switching cost"]["report_reach"])
        self.assertEqual(rows["Switching cost"]["reach_reason"], "отчёт не собран")

    def test_an_item_without_a_value_is_not_called_unreachable(self):
        rows = drc.measure_items({"records": [{"generated_at": "x"}]}, SEEN, None)["items"]
        self.assertIsNone(rows["Switching cost"]["report_reach"])
        self.assertIn("значения не несёт", rows["Switching cost"]["reach_reason"])

    def test_the_tally_counts_the_anchored_items_as_reaching(self):
        measured = drc.measure_items(
            {"records": [{"generated_at": "x", "cost_usd": 36.0, "gain_pp": 0.008145}]},
            SEEN, None)
        self.assertEqual(sorted(measured["reach_report_names"]), ["Switching cost", "Yield gap"])
        self.assertEqual(measured["reach_report"], 2)


class TheLowPrecisionReachProbeIsGreenOnTheContourAndRedOnEveryBrokenLink(unittest.TestCase):
    """Приёмка ``owner_report_low_precision_value_reaches_the_owner``.

    Мерка УЖЕ ширины критерия намеренно: §50-проба ``daily_report_carries_every_cio_item``
    судит все тринадцать пунктов и остаётся ``not_satisfied`` из-за пяти, не производимых
    ПО СУЩЕСТВУ. Объявить её этой карточке прицепом было бы ложным усилением
    (`.claude/rules/acceptance.md` п. 3, заказ G1118 п. 8).

    Каждое звено рвётся ПООДИНОЧКЕ, и имя порванного звена названо: проба, зелёная при
    любом порванном звене, не мерит ничего.
    """

    @staticmethod
    def _probe():
        from spa_core.monitoring import card_acceptance as ca
        return ca, ca.PROBES["owner_report_low_precision_value_reaches_the_owner"]

    def test_the_probe_is_registered_and_takes_no_argument(self):
        ca, probe = self._probe()
        st, why = probe("some-file.md", repo_root=str(_ROOT))
        self.assertEqual(st, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_every_hermetic_scene_passes_on_the_unmutated_door(self):
        """Зелёный контур герметичной половины: ни одно звено сцены не порвано.

        Дерево одноразовое, живого ``data/`` в нём нет ПО ПОСТРОЕНИЮ, поэтому исход
        обязан быть ИМЕННО ``unmeasured`` — и это доказывает, что до живого шага дошли.
        Порвись любое звено, проба ответила бы ``not_satisfied`` РАНЬШЕ (так и мерят
        проверки ниже). Скип здесь был бы не выходом: «не измерено» стало бы неотличимо
        от «прошло» (урок #465)."""
        ca, probe = self._probe()
        d = self._tree((_ROOT / _CENSUS_REL).read_text(encoding="utf-8"), "drc_anchor_contour_")
        st, why = probe(None, repo_root=str(d), data_dir=str(d / "data"))
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertNotIn("не несущая", why)
        self.assertNotIn("ПОНИЖЕН", why)
        self.assertNotIn("ВХОЖДЕНИЕ", why)

    def test_satisfied_on_the_live_report_of_the_named_data_dir(self):
        """Живая половина: оба малозначных пункта доходят, и получено это ПРИВЯЗКОЙ.

        Каталог живого трека — ВХОД, и из worktree его нет по построению; поэтому
        отсутствие каталога обязано дать ``unmeasured`` с НАЗВАННОЙ причиной, а не
        «не доходит». Утверждение о живом состоянии делает цикл, а не этот тест."""
        ca, probe = self._probe()
        with tempfile.TemporaryDirectory(prefix="drc_anchor_nodata_") as d:
            st, why = probe(None, repo_root=str(_ROOT), data_dir=d)
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn(d, why)

    def test_a_tree_without_the_instrument_is_unmeasured_not_satisfied(self):
        ca, probe = self._probe()
        with tempfile.TemporaryDirectory(prefix="drc_anchor_notree_") as d:
            st, why = probe(None, repo_root=d)
        self.assertEqual(st, ca.UNMEASURED)
        self.assertIn("daily_report_census.py", why)

    def test_unmeasured_when_the_named_tree_has_no_anchor_door(self):
        """Прибор ввозится ИЗ НАЗВАННОГО дерева (класс ADR-1127): нет двери — не измерено."""
        ca, probe = self._probe()
        src = (_ROOT / _CENSUS_REL).read_text(encoding="utf-8")
        d = self._tree(src.replace("def anchored_reach(", "def _anchored_reach_renamed("),
                       "drc_anchor_nodoor_")
        st, why = probe(None, repo_root=str(d), data_dir=str(d / "data"))
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("anchored_reach", why)

    @staticmethod
    def _tree(source: str, prefix: str) -> pathlib.Path:
        d = pathlib.Path(tempfile.mkdtemp(prefix=prefix))
        (d / _CENSUS_REL).parent.mkdir(parents=True, exist_ok=True)
        (d / _CENSUS_REL).write_text(source, encoding="utf-8")
        return d

    def _with_broken_door(self, old: str, new: str):
        """Сцена: прибор §34 скопирован в одноразовое дерево с ОДНИМ порванным звеном."""
        ca, probe = self._probe()
        src = (_ROOT / _CENSUS_REL).read_text(encoding="utf-8")
        self.assertEqual(src.count(old), 1,
                         f"якорь мутации не уникален ({src.count(old)}) — сцена мерит не то")
        d = self._tree(src.replace(old, new), "drc_anchor_broken_")
        return ca, probe(None, repo_root=str(d), data_dir=str(d / "data"))

    def test_red_when_the_anchored_axis_is_removed(self):
        """Настоящая находка #1306: мера молчит о числе, которое владелец читает."""
        ca, (st, why) = self._with_broken_door(
            "    return anchored_reach(value, label, text)",
            '    return {"reach": None, "how": "unmeasured", "reason": "привязки нет"}')
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ доходит", why)

    def test_red_when_the_anchor_stops_being_an_anchor(self):
        """Ярлык перестал гейтить строки — убивает это сцена ELSEWHERE, не сцена без ярлыка.

        Ожидание «ответы обеих сторон совпали» здесь было бы ВЫДУМАННЫМ, и это ИЗМЕРЕНО:
        сцена без ярлыка отказывает РАНЬШЕ, на проверке `if not label`, поэтому мутации
        не видит вовсе. Звено рвёт сцена, где ярлыка в тексте НЕТ, а число есть, — и
        названо оно именно так."""
        ca, (st, why) = self._with_broken_door(
            "    lines = [ln for ln in text.splitlines() if label in ln]",
            "    lines = list(text.splitlines())")
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ярлыка в тексте нет", why)
        self.assertNotIn("не несущая", why)

    def test_red_when_an_unnamed_label_stops_being_a_refusal(self):
        """Снят отказ «ярлык не назван» ⇒ пустой ярлык совпадает с ЛЮБОЙ строкой.

        Это и есть то звено, которое сцена без ярлыка охраняет: без отказа мера
        отвечает о всём тексте, то есть привязка перестаёт быть привязкой молча."""
        ca, (st, why) = self._with_broken_door(
            '    if not label:\n        return {"reach": None, "how": "anchored",\n'
            '                "reason": "ярлык пункта не назван — привязать нечем"}',
            '    label = label or ""')
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("не несущая", why)

    def test_red_when_equality_degrades_into_a_substring(self):
        ca, (st, why) = self._with_broken_door(
            'if f"{parsed:.{decimals}f}" == f"{target:.{decimals}f}":',
            'if f"{target:.{decimals}f}".rstrip("0").rstrip(".") in m.group(0):')
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ВХОЖДЕНИЕ", why)

    def test_red_when_an_absent_label_is_called_a_refusal(self):
        ca, (st, why) = self._with_broken_door(
            '        return {"reach": None, "how": "anchored", "label_lines": 0,',
            '        return {"reach": False, "how": "anchored", "label_lines": 0,')
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("инв. #17", why)

    def test_red_when_the_significance_threshold_is_lowered(self):
        """Ложное усиление: «мера находит больше» за счёт снятой защиты точной оси."""
        ca, (st, why) = self._with_broken_door("MIN_SIGNIFICANT_DIGITS = 3",
                                               "MIN_SIGNIFICANT_DIGITS = 1")
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ПОНИЖЕН", why)

    def test_red_when_the_anchored_axis_is_asked_first(self):
        """Порядок осей: привязка, спрошенная первой, переписывает измеренные вердикты."""
        ca, (st, why) = self._with_broken_door(
            "    forms = renderings(value, value_kind)\n    if forms:",
            "    forms = renderings(value, value_kind)\n    if False:")
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ПЕРЕПИСАЛА", why)

    def test_reaching_without_the_anchor_is_not_a_satisfied_criterion(self):
        """Дыру нашёл ПРИБОР МУТАЦИЙ, а не вычитка, и записана она как дыра СЦЕНЫ.

        Мутант «проба перестала требовать, что вердикт получен ПРИВЯЗКОЙ» ВЫЖИЛ первым
        прогоном: ворота `by_anchor` достижимы только при НАСТОЯЩЕМ каталоге трека,
        которого из worktree нет по построению, и ни одна герметичная сцена до них не
        доходила. Вердикт вынесен отдельной дверью, и теперь каждые его ворота
        спрашиваются синтетической выдачей.

        Оба пункта доходят ТОЧНОЙ осью ⇒ критерий карточки этим замером НЕ ЗАТРОНУТ, и
        ответ обязан быть отказом, а не «да»: иначе проба зеленела бы на состоянии, где
        её предмет не измерен вовсе.
        """
        ca, _ = self._probe()
        st, why = ca._low_precision_live_verdict(
            self._doc(precise=True), "/двор/data", named=True, threshold=3)
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("НИ ОДИН не привязкой", why)

    def test_reaching_by_the_anchor_is_a_satisfied_criterion(self):
        """Обратная половина той же пары: та же выдача, но вердикт получен привязкой."""
        ca, _ = self._probe()
        st, why = ca._low_precision_live_verdict(
            self._doc(), "/двор/data", named=True, threshold=3)
        self.assertEqual(st, ca.SATISFIED, why)
        self.assertIn("привязкой", why)
        self.assertIn("НАЗВАН входом", why)

    def test_an_unmeasured_item_is_unmeasured_and_the_door_names_the_cause(self):
        ca, _ = self._probe()
        doc = self._doc()
        doc["items"]["items"]["Yield gap"].update(
            {"report_reach": None, "reach_how": "anchored",
             "reach_reason": "ярлыка «Yield gap» в видимом тексте отчёта НЕТ"})
        st, why = ca._low_precision_live_verdict(doc, "/двор/data", named=True, threshold=3)
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("ярлыка «Yield gap»", why)

    def test_a_measured_refusal_outranks_nothing_and_stays_a_refusal(self):
        ca, _ = self._probe()
        doc = self._doc()
        doc["items"]["items"]["Switching cost"]["report_reach"] = False
        st, why = ca._low_precision_live_verdict(doc, "/двор/data", named=True, threshold=3)
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ доходят", why)

    def test_an_item_absent_from_the_output_is_unmeasured_not_a_refusal(self):
        ca, _ = self._probe()
        doc = self._doc()
        del doc["items"]["items"]["Switching cost"]
        st, why = ca._low_precision_live_verdict(doc, "/двор/data", named=True, threshold=3)
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("нет пункта", why)

    def test_the_default_data_dir_is_printed_as_a_default(self):
        """Выбор каталога ПЕЧАТАЕТСЯ: молча подставить умолчание хуже ошибки."""
        ca, _ = self._probe()
        st, why = ca._low_precision_live_verdict(
            self._doc(), "/двор/data", named=False, threshold=3)
        self.assertEqual(st, ca.SATISFIED, why)
        self.assertIn("УМОЛЧАНИЕ", why)

    @staticmethod
    def _doc(*, precise: bool = False) -> dict:
        how = "precise" if precise else "anchored"
        return {"items": {"reach_report": 8, "items": {
            "Switching cost": {"report_reach": True, "reach_how": how, "kind": "produced"},
            "Yield gap": {"report_reach": True, "reach_how": how, "kind": "produced"}}}}

    def test_the_probe_does_not_write_the_section_artifact(self):
        """Измеритель не становится писателем: артефакт §34 пишет его агент."""
        ca, probe = self._probe()
        src = (_ROOT / _CENSUS_REL).read_text(encoding="utf-8")
        self.assertIn("mod.run(str(root), where, write=False)",
                      (_ROOT / "spa_core" / "monitoring" / "card_acceptance.py")
                      .read_text(encoding="utf-8"))
        self.assertIn("write: bool = True", src)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
