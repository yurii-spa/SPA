"""Батарея прибора `scripts/s50_measure_candidate_census.py` (ADR-1137).

Прибор отвечает на вопрос, трижды названный НЕ ИЗМЕРЕННЫМ: каково НАСЕЛЕНИЕ
класса ADR-1133 — критериев §50 приказа «Portfolio CIO», у которых «мерки нет»
ПРИ уже живой пробе предмета.

Батарея держит ровно то, на чём такой прибор ломается:

* **калибровка из дерева**, а не закрытый список известных членов: ось обязана
  воспроизвести пары, которые дерево уже знает, и потеря НЕОБЪЯВЛЕННОЙ пары —
  ОТКАЗ, а не меньшее число (урок ADR-1074);
* **пустой калибровочный набор — отказ**: «кандидатов нет» на непроверенной оси
  зелено ПО ПОСТРОЕНИЮ;
* **самоссылка исключается**: критерий живёт в теле §50, и без исключения §50
  побеждал бы всегда — сцена несёт и ОБРАТНУЮ половину (без исключения §50
  действительно выигрывает), иначе она тавтологична;
* **тело § осью не является** — положительный контроль воспроизводит измеренный
  дефект первой редакции (ось по телу дала 7 ложных кандидатов из 10);
* у каждой из ОДИННАДЦАТИ дорог к «НЕ ИЗМЕРЕНО» сцена требует СВОЮ причину и
  ЗАПРЕЩАЕТ чужую;
* один тест гоняет ЖИВОЙ прибор на этом дереве (`live_call`), потому что сцена на
  заглушках не отвечает на вопрос «а он вообще работает».

FROZEN-DATE-OK: no-dates — ни одна сцена не несёт ни даты, ни срока: прибор
читает текст карточки и реестр проб, о свежести не судит ничем.
"""

from __future__ import annotations

import importlib.util
import os
import types
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROBER_REL = os.path.join("scripts", "s50_measure_candidate_census.py")


def _load_prober():
    """Ввезти прибор ПО ПУТИ из ЭТОГО дерева.

    По имени его ввозить нельзя: `import` удался бы из `sys.modules`, то есть
    сцена мерила бы чужое дерево (ADR-1127), а предмет батареи — байты,
    лежащие рядом с ней.
    """
    path = os.path.join(REPO_ROOT, PROBER_REL)
    spec = importlib.util.spec_from_file_location("s50_measure_candidate_census_probe",
                                                  path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MOD = _load_prober()


# --- сцена: карточка приказа в миниатюре -----------------------------------
#
# Заголовки §-ов подобраны так, чтобы в сцене жили ВСЕ исходы сразу: §7 даёт
# кандидата (свободная проба), §8 — работу (проба занята), §9 — ничем не
# связанный критерий. Цепь §-ов начинается с 1 и идёт без разрывов — иначе
# дверь `section_population` её не примет.
CARD = "\n".join([
    "1. Pre-trade check",
    "тело первого раздела",
    "2. Anti-churn hysteresis",
    "тело второго раздела",
    "3. Definition of Done",
    "Не считать задачу завершенной после:",
    "code implemented",
    "Definition of Done:",
    "Реализованы pre-trade checks.",
    "Реализованы anti-churn gates.",
    "Зафиксирован root cause.",
])

CRITERIA = ["Реализованы pre-trade checks.",
            "Реализованы anti-churn gates.",
            "Зафиксирован root cause."]


def _probe(doc):
    def fn(arg=None):  # pragma: no cover — зовётся только как носитель докстринга
        return ("unmeasured", "сцена")
    fn.__doc__ = doc
    return fn


def doors(*, criteria=None, card=CARD, declared50=None, declared49=None,
          probes=None, read_population=None, section_population=None,
          registry_attrs=("PROBES", "probes_by_s50_criterion",
                          "probes_by_s49_criterion"),
          dod_attr="read_population", tz_attr="section_population"):
    """Собрать тройку дверей сцены. Каждая ось — ВХОД, не окружение."""
    names = CRITERIA if criteria is None else criteria
    d50 = {"Реализованы pre-trade checks.": ["pre_trade_probe"]} \
        if declared50 is None else declared50
    d49 = {} if declared49 is None else declared49
    pool = probes if probes is not None else {
        # объявлена мерой критерия pre-trade и называет §1 — калибровочная пара
        "pre_trade_probe": _probe("Критерий §1 приказа: pre-trade."),
        # называет §2 и НЕ объявлена мерой ничего — свободная проба (кандидат)
        "anti_churn_probe": _probe("Критерий §2 приказа: anti-churn."),
    }

    dod = types.SimpleNamespace(CARD_REL="card.md", ORIGIN_REF="origin/main")
    setattr(dod, dod_attr, read_population or (
        lambda root, ref=None, card_rel=None: {
            "criteria": list(names), "sources": ["сцена"],
            "comparison": "сцена: сравнение копий не производилось"}))
    dod.__name__ = "dod_door"

    tz = types.SimpleNamespace()
    if section_population is not None:
        setattr(tz, tz_attr, section_population)
    else:
        real = _load_prober()  # не нужен; цепь разбираем настоящей дверью ниже
        del real
        setattr(tz, tz_attr, _real_section_population)
    tz.__name__ = "tz_door"

    ca = types.SimpleNamespace()
    pairs = {"PROBES": pool,
             "probes_by_s50_criterion": lambda: dict(d50),
             "probes_by_s49_criterion": lambda: dict(d49)}
    for attr in registry_attrs:
        setattr(ca, attr, pairs[attr])
    ca.__name__ = "ca_door"
    return dod, tz, ca, card


def _real_section_population(text):
    """Разбор цепи §-ов — настоящей дверью репозитория, не копией в сцене."""
    import sys
    scripts = os.path.join(REPO_ROOT, "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import cio_tz_section_census as tz
    return tz.section_population(text)


class _Scene(unittest.TestCase):
    def run_census(self, tmpdir, **kw):
        dod, tz, ca, card = doors(**kw)
        with open(os.path.join(tmpdir, "card.md"), "w", encoding="utf-8") as fh:
            fh.write(card)
        return MOD.census(tmpdir, doors=(dod, tz, ca))

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.tmpdir = self._tmp.name
        self.addCleanup(self._tmp.cleanup)


class ThreeOutcomesAreDistinguishable(_Scene):
    """Инв. #17: кандидат · работа · НЕ ИЗМЕРЕНО — три РАЗНЫХ исхода у строки."""

    def test_candidate_work_and_unmeasured_all_appear(self):
        report = self.run_census(self.tmpdir)
        got = {row["criterion"]: row["outcome"] for row in report["rows"]}
        self.assertEqual(got, {
            "Реализованы anti-churn gates.": "candidate",
            "Зафиксирован root cause.": "unmeasured",
        }, "критерий с объявленной мерой в строки не входит, остальные два "
           "обязаны дать РАЗНЫЕ исходы")
        self.assertEqual(report["candidates"], ["Реализованы anti-churn gates."])
        self.assertEqual(report["population_fork"], report["population_fork"])
        self.assertEqual(report["population_fork"]["upper"], 1)
        self.assertEqual(report["population_fork"]["lower"], 0,
                         "ширину прибор не судит, поэтому низ вилки ноль")

    def test_work_outcome_when_every_probe_of_the_section_is_taken(self):
        # обратная половина: ту же §2-пробу забирает ДРУГОЙ критерий ⇒ работа
        report = self.run_census(
            self.tmpdir,
            declared49={"чужой критерий §49": ["anti_churn_probe"]})
        got = {row["criterion"]: row["outcome"] for row in report["rows"]}
        self.assertEqual(got["Реализованы anti-churn gates."], "work",
                         "проба, забранная другим критерием, свободной не является")
        self.assertEqual(report["candidates"], [])

    def test_candidate_names_the_free_probe_and_refuses_to_judge_width(self):
        report = self.run_census(self.tmpdir)
        row = next(r for r in report["rows"] if r["outcome"] == "candidate")
        self.assertIn("anti_churn_probe", row["free_probes"])
        self.assertIn("ШИРИНУ", row["reason"],
                      "кандидат обязан нести оговорку о ширине: «называет тот же §» "
                      "и «спрашивает то же» — разные утверждения")


class CalibrationIsTheAxisControl(_Scene):
    """Ось проверяется парами, которые ЗНАЕТ ДЕРЕВО, а не списком в приборе."""

    def test_reproduced_pair_is_counted(self):
        report = self.run_census(self.tmpdir)
        cal = report["calibration"]
        self.assertEqual((cal["pairs"], cal["reproduced"], cal["misses"]),
                         (1, 1, []))

    def test_losing_an_undeclared_pair_refuses_instead_of_reporting_a_number(self):
        # проба объявленного критерия называет §2, а по заголовкам критерий
        # pre-trade связывается с §1 ⇒ пара ПОТЕРЯНА и не объявлена
        with self.assertRaises(MOD.NotMeasured) as caught:
            self.run_census(self.tmpdir, probes={
                "pre_trade_probe": _probe("Критерий §2 приказа: чужой раздел."),
                "anti_churn_probe": _probe("Критерий §2 приказа: anti-churn."),
            })
        reason = str(caught.exception)
        self.assertIn("ПОТЕРЯЛА", reason)
        self.assertIn("ADR-1074", reason,
                      "отказ обязан назвать ПРИЧИНУ отказа, а не только факт")
        self.assertNotIn("калибровочный набор ПУСТ", reason,
                         "дорога «пара потеряна» не вправе объяснять себя причиной "
                         "дороги «набор пуст»")

    def test_empty_calibration_set_refuses_because_zero_would_be_green_by_construction(self):
        with self.assertRaises(MOD.NotMeasured) as caught:
            self.run_census(self.tmpdir, declared50={})
        reason = str(caught.exception)
        self.assertIn("калибровочный набор ПУСТ", reason)
        self.assertIn("по построению", reason)
        self.assertNotIn("ПОТЕРЯЛА", reason)

    def test_a_probe_naming_no_section_is_not_a_miss_of_the_axis(self):
        # у объявленной пробы нет § в докстринге ⇒ пары нет, но это НЕ промах оси;
        # единственная пара исчезает ⇒ набор пуст ⇒ отказ со СВОЕЙ причиной
        with self.assertRaises(MOD.NotMeasured) as caught:
            self.run_census(self.tmpdir, probes={
                "pre_trade_probe": _probe("Докстринг без § вовсе."),
                "anti_churn_probe": _probe("Критерий §2 приказа: anti-churn."),
            })
        self.assertIn("калибровочный набор ПУСТ", str(caught.exception))
        self.assertNotIn("ПОТЕРЯЛА", str(caught.exception),
                         "«проба не называет §» не есть «ось потеряла пару»")

    def test_declared_miss_is_tolerated_and_named(self):
        """Объявленный промах отказа НЕ вызывает — и он НАЗЫВАЕТСЯ."""
        name = next(iter(MOD.ALLOWED_MISSES))
        report = self.run_census(
            self.tmpdir,
            criteria=CRITERIA + [name],
            declared50={"Реализованы pre-trade checks.": ["pre_trade_probe"],
                        name: ["semantic_probe"]},
            probes={
                "pre_trade_probe": _probe("Критерий §1 приказа: pre-trade."),
                "anti_churn_probe": _probe("Критерий §2 приказа: anti-churn."),
                # называет §2, а ось связывает этот критерий ни с чем ⇒ промах,
                # и он ОБЪЯВЛЕН в ALLOWED_MISSES
                "semantic_probe": _probe("Критерий §2 приказа: смысловая связь."),
            })
        cal = report["calibration"]
        self.assertEqual(cal["misses"], [name])
        self.assertEqual(cal["pairs"] - cal["reproduced"], 1)
        self.assertIn(name, MOD.render(report),
                      "объявленный промах обязан быть НАПЕЧАТАН: необъявленный "
                      "промах и объявленный различаются только этим")

    def test_a_declaration_that_stopped_being_a_miss_is_reported_as_stale(self):
        """Обратная половина: объявленный промах перестал быть промахом."""
        name = next(iter(MOD.ALLOWED_MISSES))
        report = self.run_census(
            self.tmpdir,
            criteria=CRITERIA + [name],
            declared50={"Реализованы pre-trade checks.": ["pre_trade_probe"],
                        name: ["now_hits_probe"]},
            probes={
                "pre_trade_probe": _probe("Критерий §1 приказа: pre-trade."),
                "anti_churn_probe": _probe("Критерий §2 приказа: anti-churn."),
                "now_hits_probe": _probe("Критерий §3 приказа."),
            },
            card=CARD.replace("3. Definition of Done",
                              "3. Выполнена диагностика текущей системы Definition of Done"),
        )
        self.assertEqual(report["calibration"]["stale_declarations"], [name])
        self.assertIn("УСТАРЕЛО", MOD.render(report))


class SelfReferenceIsExcluded(_Scene):
    """Критерий лежит в теле §50 — без исключения §50 выигрывал бы всегда."""

    def test_the_section_holding_the_criterion_is_dropped(self):
        report = self.run_census(self.tmpdir)
        row = next(r for r in report["rows"]
                   if r["criterion"] == "Реализованы anti-churn gates.")
        self.assertIn(3, row["self_reference"],
                      "§3 сцены — носитель самих критериев, он обязан быть исключён")
        self.assertNotIn(3, [e["section"] for e in row["linked"]])

    def test_the_exclusion_fires_only_when_the_title_also_matches(self):
        """Обратная половина — и она же замер ИНЕРТНОСТИ исключения.

        Под осью «только ЗАГОЛОВОК» исключение самоссылки на сегодняшней
        карточке НЕ МЕНЯЕТ НИ ОДНОГО ответа: у §50 заголовок «Definition of
        Done», и общих стемов с критериями у него нет (замер: 0 случаев из 20,
        при самоссылке у 20 из 20). Сторож оставлен не «на всякий случай», а
        потому что он становится несущим в тот миг, когда совпадёт и ЗАГОЛОВОК;
        сцена ниже показывает оба состояния на одной паре, иначе «исключение
        работает» было бы зелено при любом его значении.
        """
        held = [dict(s) for s in _real_section_population(CARD)[0]]
        holder = next(s for s in held if s["section"] == 3)
        holder["title"] = "Anti-churn gates Definition of Done"

        excluded = MOD.link("Реализованы anti-churn gates.", held)
        self.assertIn(3, excluded["self_reference"])
        self.assertNotIn(3, [e["section"] for e in excluded["linked"]],
                         "§ с совпавшим заголовком, в чьём ТЕЛЕ лежит сам "
                         "критерий, обязан быть исключён")

        # та же §, из тела которой строка критерия УБРАНА, — связь появляется:
        # причиной отсутствия было исключение, а не несовпадение заголовка
        stripped = [dict(s) for s in held]
        stripped[2] = dict(holder, body=holder["body"].replace(
            "Реализованы anti-churn gates.", ""))
        again = MOD.link("Реализованы anti-churn gates.", stripped)
        self.assertEqual(again["self_reference"], [])
        self.assertIn(3, [e["section"] for e in again["linked"]])


class TheAxisIsTheTitleNotTheBody(_Scene):
    """Положительный контроль измеренного дефекта первой редакции прибора."""

    def test_body_axis_links_what_the_title_axis_does_not(self):
        sections, _ = _real_section_population(CARD)
        criterion = "Зафиксирован root cause."
        titled = MOD.link(criterion, sections)
        self.assertEqual(titled["linked"], [],
                         "по ЗАГОЛОВКАМ этот критерий не связан ни с одним §")
        # то же, но заголовок §1 назвал слова критерия ⇒ ось срабатывает:
        # связь есть свойство ЗАГОЛОВКА, а не прибора
        renamed = [dict(s) for s in sections]
        renamed[0]["title"] = "Зафиксирован root cause раздел"
        again = MOD.link(criterion, renamed)
        self.assertEqual([e["section"] for e in again["linked"]], [1])

    def test_stem_length_keeps_singular_and_plural_one_word(self):
        self.assertEqual(MOD.stems("Testing scenarios") &
                         MOD.stems("scenario tests"),
                         {"test", "scen"},
                         "стем 4 обязан склеивать scenario/scenarios и "
                         "tests/testing — на этой паре держится §37 калибровки")

    def test_stopwords_and_short_words_do_not_make_a_link(self):
        self.assertEqual(MOD.stems("Все что для его"), set())
        self.assertIn("apy", MOD.stems("Paper APY cleanup"),
                      "трёхсимвольное «apy» выбрасывать нельзя: без него §35 даёт "
                      "один общий стем вместо двух")


class EveryRefusalRoadCarriesItsOwnReason(_Scene):
    """Одиннадцать дорог к «НЕ ИЗМЕРЕНО», и каждая обязана звучать ПО-СВОЕМУ."""

    def test_population_door_raising_is_named_as_population_not_as_card(self):
        def boom(root, ref=None, card_rel=None):
            raise RuntimeError("дверь населения упала")
        with self.assertRaises(MOD.NotMeasured) as caught:
            self.run_census(self.tmpdir, read_population=boom)
        reason = str(caught.exception)
        self.assertIn("население §50 НЕ ПРОЧИТАНО", reason)
        self.assertIn("RuntimeError", reason, "тип причины обязан быть назван")
        self.assertNotIn("цепь §-ов", reason)

    def test_unreadable_card_is_named_as_the_card(self):
        dod, tz, ca, _ = doors()
        with self.assertRaises(MOD.NotMeasured) as caught:
            MOD.census(self.tmpdir, doors=(dod, tz, ca))  # файла карточки нет
        reason = str(caught.exception)
        self.assertIn("карточка приказа", reason)
        self.assertNotIn("население §50 НЕ ПРОЧИТАНО", reason)

    def test_section_chain_door_raising_is_named_as_the_chain(self):
        def boom(text):
            raise ValueError("цепь не разобрана")
        with self.assertRaises(MOD.NotMeasured) as caught:
            self.run_census(self.tmpdir, section_population=boom)
        reason = str(caught.exception)
        self.assertIn("цепь §-ов ТЗ не прочитана", reason)
        self.assertIn("ValueError", reason)
        self.assertNotIn("карточка приказа", reason)

    def test_a_door_without_its_function_refuses_and_names_that_function(self):
        for attr, missing in (("dod_attr", "read_population"),
                              ("tz_attr", "section_population")):
            with self.subTest(missing=missing):
                with self.assertRaises(MOD.NotMeasured) as caught:
                    self.run_census(self.tmpdir, **{attr: "wrong_name"})
                reason = str(caught.exception)
                self.assertIn(missing, reason)
                self.assertIn("разошёлся с писателем", reason)

    def test_a_registry_without_an_attribute_refuses_and_names_it(self):
        full = ("PROBES", "probes_by_s50_criterion", "probes_by_s49_criterion")
        for attr in full:
            with self.subTest(attr=attr):
                with self.assertRaises(MOD.NotMeasured) as caught:
                    self.run_census(self.tmpdir,
                                    registry_attrs=tuple(a for a in full
                                                         if a != attr))
                reason = str(caught.exception)
                self.assertIn(attr, reason)
                self.assertIn("реестра проб", reason)

    def test_a_prober_handed_without_the_parsing_door_is_refused_not_measured(self):
        """Дефект, который #1217 нашёл выжившей мутацией: ни одна сцена не
        подавала прибор БЕЗ двери разбора, и проверка жила вне покрытия."""
        dod, tz, ca, card = doors()
        delattr(tz, "section_population")
        with open(os.path.join(self.tmpdir, "card.md"), "w", encoding="utf-8") as fh:
            fh.write(card)
        with self.assertRaises(MOD.NotMeasured) as caught:
            MOD.census(self.tmpdir, doors=(dod, tz, ca))
        self.assertIn("section_population", str(caught.exception))

    def test_unmeasured_row_reason_is_about_the_axis_not_about_a_door(self):
        report = self.run_census(self.tmpdir)
        row = next(r for r in report["rows"] if r["outcome"] == "unmeasured")
        self.assertIn("нулём это не считается", row["reason"])
        self.assertNotIn("не ввезена", row["reason"])


class ExitCodesAreThree(_Scene):
    def test_unmeasured_gives_two_and_says_so(self):
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            rc = MOD.main(["--repo-root", os.path.join(self.tmpdir, "нет-такого")])
        self.assertEqual(rc, 2)
        self.assertIn("НЕ ИЗМЕРЕНО", buf.getvalue(),
                      "отказ обязан быть СКАЗАН, а не только закодирован")

    def test_the_code_agrees_with_the_report_it_printed(self):
        """Код возврата СВЕРЯЕТСЯ с отчётом, а не с константой.

        Зафиксируй здесь «1», и мерка перестала бы отвечать на вопрос «тот ли
        это код» в тот день, когда кандидатов не станет: ноль кандидатов тоже
        обязан давать СВОЙ код.
        """
        import io
        import contextlib
        expected = 1 if MOD.census(REPO_ROOT)["candidates"] else 0
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = MOD.main(["--repo-root", REPO_ROOT])
        self.assertEqual(rc, expected,
                         "код обязан быть 1 при названных кандидатах и 0 без них")
        self.assertIn("ИТОГ:", buf.getvalue())


class TheLiveProberAnswersOnThisTree(unittest.TestCase):
    """Один тест гоняет ЖИВОЙ прибор: сцена на заглушках не отвечает на вопрос
    «а он вообще работает на настоящей карточке и настоящем реестре проб»."""

    def test_the_declared_threshold_is_load_bearing_for_precision_too(self):
        """Калибровка держит RECALL оси; эта сцена держит её ТОЧНОСТЬ.

        Порог, проверенный только снизу, молча ослабляется до единицы: ось
        продолжает воспроизводить калибровочные пары (их становится больше),
        а кандидатов называет вчетверо больше — ровно тот дефект первой
        редакции, где «кандидатами» вышли 7 из 10. Сцена сравнивает ОБЪЯВЛЕННЫЙ
        порог с ослабленным на ОДНОМ дереве и требует, чтобы он различал.
        """
        declared = MOD.census(REPO_ROOT)["candidates"]
        loosened = MOD.census(REPO_ROOT, min_shared=1)["candidates"]
        self.assertLess(len(declared), len(loosened),
                        "ослабленная ось обязана называть кандидатов БОЛЬШЕ: иначе "
                        "объявленный порог ничего не отсеивает и точность оси "
                        "никем не держится")
        self.assertTrue(set(declared) <= set(loosened),
                        "ослабление обязано РАСШИРЯТЬ набор, а не менять его")

    def test_live_call_measures_and_keeps_the_calibration_floor(self):
        try:
            report = MOD.census(REPO_ROOT)
        except MOD.NotMeasured as exc:  # pragma: no cover
            self.fail(f"живой прибор НЕ ИЗМЕРИЛ на своём дереве: {exc}")
        cal = report["calibration"]
        self.assertGreaterEqual(cal["pairs"], 1)
        self.assertEqual(sorted(cal["misses"]), sorted(MOD.ALLOWED_MISSES),
                         "на живом дереве промахи оси обязаны совпадать с "
                         "ОБЪЯВЛЕННЫМИ: лишний промах — отказ, исчезнувший — "
                         "устаревшее объявление")
        self.assertEqual(report["criteria_total"],
                         report["criteria_with_measure"]
                         + report["criteria_without_measure"],
                         "население §50 обязано раскладываться без остатка")
        for row in report["rows"]:
            self.assertIn(row["outcome"], ("candidate", "work", "unmeasured"))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
