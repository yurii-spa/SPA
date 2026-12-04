"""ADR-1181 · §50 ТЗ «Portfolio CIO»: запись решения НАЗЫВАЕТ рыночное условие дня.

Предмет батареи — ПИСАТЕЛЬ наблюдения, а не мера. Замер ADR-1147 нашёл условие у
**0 из 3744** строк журналов решений, а единственное поденное поле, НАЗВАННОЕ
`regime`, несло ярлыки шкалы ПОСТУРЫ (GREEN/YELLOW/RED) — не словаря режима.
Невидимо это из-за `STABLE`, который лежит в ОБОИХ словарях: читатель видит слово
из словаря режима и читает его как режим.

Каждая сцена здесь — положительный контроль в ОБЕ стороны: у каждого звена есть
проба, где оно порвано, и вердикт обязан отличаться. Проба, которая никогда не
видела настоящей поломки, — украшение (`.claude/rules/deployment.md`).

Часов в батарее нет ни одной двери: вердикт писателя зависит ТОЛЬКО от
`cycle_date` самой записи и от `detected_at` наблюдения, поэтому литеральные даты
здесь — ВХОДЫ СЦЕНЫ, а не замер календаря, и бомбой замедленного действия стать
не могут. Это утверждение само проверяется сценой
`test_the_writer_has_no_door_to_the_wall_clock` (разбор AST, а не доверие прозе).
"""
# LLM_FORBIDDEN
# FROZEN-DATE-OK: injected-clock — DAY/OTHER_DAY это ЯКОРЬ СЦЕНЫ, который передаётся
# проверяемым дверям АРГУМЕНТОМ (`observed_market_condition(data, DAY)`,
# `compose_market_condition(data, DAY)`, `census(data_dir=…)`), и вторая сторона
# сравнения — отметка `detected_at`, которую сцена пишет САМА из того же якоря. Часов не
# спрашивает ни одна проверяемая функция, и это ИЗМЕРЕНО сценой
# `test_the_writer_has_no_door_to_the_wall_clock` (разбор AST), а не обещано прозой.
from __future__ import annotations

import ast
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from spa_core.analysis.market_regime import MarketRegimeDetector  # noqa: E402
from spa_core.analytics import cio_market_conditions_census as census  # noqa: E402
from spa_core.paper_trading import allocation_rationale as ar  # noqa: E402

#: Якорь сцены. День — ВХОД писателя (он сверяет его с моментом наблюдения), а не
#: «сегодня»: ни одна проверяемая функция стенных часов не спрашивает.
DAY = "2026-12-03"
OTHER_DAY = "2026-12-02"


def _write_observation(data_dir: Path, *, regime, detected_at) -> None:
    """Снимок наблюдения режима — ровно в той форме, в какой его пишет цикл."""
    doc = {}
    if regime is not None:
        doc["regime"] = regime
    if detected_at is not None:
        doc["detected_at"] = detected_at
    (data_dir / ar.REGIME_OBSERVATION_FILENAME).write_text(
        json.dumps(doc), encoding="utf-8")


class MarketConditionDoorTests(unittest.TestCase):
    """Дверь наблюдения: три исхода различимы, и причина НАЗВАНА всегда."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    # ── исход 1: условие НАБЛЮДЕНО ───────────────────────────────────────────
    def test_same_day_observation_from_the_regime_vocabulary_is_recorded(self):
        _write_observation(self.data, regime="VOLATILE",
                           detected_at=f"{DAY}T07:00:17+00:00")
        seen = ar.observed_market_condition(self.data, DAY)
        self.assertEqual(seen["label"], "VOLATILE")
        self.assertEqual(seen["as_of"], f"{DAY}T07:00:17+00:00")
        self.assertIsNone(seen.get("reason"))

        fields = ar.compose_market_condition(self.data, DAY)
        self.assertEqual(fields[ar.MARKET_CONDITION_KEY], "VOLATILE")
        self.assertEqual(fields[ar.MARKET_CONDITION_AS_OF_KEY],
                         f"{DAY}T07:00:17+00:00")
        # Момент наблюдения стои́т РЯДОМ, а не вместо ярлыка, и причины при
        # наблюдённом условии быть не должно: «измерено» и «не измерено» не
        # имеют права носить одни и те же ключи.
        self.assertNotIn(ar.MARKET_CONDITION_UNMEASURED_KEY, fields)

    # ── исход 2: наблюдения НЕТ, и у каждой причины своё слово ───────────────
    def test_an_observation_of_another_day_is_refused_and_both_days_are_named(self):
        _write_observation(self.data, regime="HIGH_YIELD",
                           detected_at=f"{DAY}T07:00:17+00:00")
        seen = ar.observed_market_condition(self.data, OTHER_DAY)
        self.assertIsNone(seen["label"])
        # Причина обязана назвать ОБА дня: «условие другого дня» без дат нечем
        # перемерить, а снимок перезаписывается каждым прогоном.
        self.assertIn(DAY, seen["reason"])
        self.assertIn(OTHER_DAY, seen["reason"])

    def test_a_posture_scale_label_is_refused_with_the_vocabulary_named(self):
        # GREEN/YELLOW/RED — шкала ОСТОРОЖНОСТИ (`chief_investment._RANK`).
        # Принять её значило бы повторить ровно ту находку ADR-1147, ради
        # которой писатель и пишется.
        _write_observation(self.data, regime="GREEN",
                           detected_at=f"{DAY}T07:00:17+00:00")
        seen = ar.observed_market_condition(self.data, DAY)
        self.assertIsNone(seen["label"])
        self.assertIn("GREEN", seen["reason"])
        self.assertIn("STABLE", seen["reason"])  # словарь НАЗВАН в причине

    def test_membership_is_not_judged_by_substring(self):
        """Принадлежность ярлыка — РАВЕНСТВО, а не вхождение подстрокой.

        Сцена добыта вторым мутационным прогоном #1332: подмена проверки на
        «словарь СОДЕРЖИТ ярлык» пережила батарею, потому что ни один ярлык
        сцен не был подстрокой словарного. `YIELD` ею является (`HIGH_YIELD`),
        и под мутантом он прошёл бы за режим — тот же класс, что «сторож тира
        судит ПОДСТРОКОЙ» (ADR-1143).
        """
        _write_observation(self.data, regime="YIELD",
                           detected_at=f"{DAY}T07:00:17+00:00")
        seen = ar.observed_market_condition(self.data, DAY)
        self.assertIsNone(seen["label"])
        self.assertIn("YIELD", seen["reason"])

    def test_a_missing_observation_is_refused_with_a_named_reason(self):
        seen = ar.observed_market_condition(self.data, DAY)
        self.assertIsNone(seen["label"])
        self.assertIn(ar.REGIME_OBSERVATION_FILENAME, seen["reason"])

    def test_an_unparseable_observation_is_refused_with_a_named_reason(self):
        (self.data / ar.REGIME_OBSERVATION_FILENAME).write_text(
            "{не json", encoding="utf-8")
        seen = ar.observed_market_condition(self.data, DAY)
        self.assertIsNone(seen["label"])
        self.assertTrue(str(seen["reason"]).strip())

    def test_an_observation_without_a_moment_is_refused_not_assumed_today(self):
        # Без `detected_at` снимок не говорит, о каком он дне. Подставить «значит
        # сегодняшний» было бы угадыванием в опасную сторону: ярлык чужого дня
        # уехал бы в запись решения молча.
        _write_observation(self.data, regime="STABLE", detected_at=None)
        seen = ar.observed_market_condition(self.data, DAY)
        self.assertIsNone(seen["label"])
        self.assertIn("detected_at", seen["reason"])

    def test_an_observation_without_a_label_is_refused(self):
        _write_observation(self.data, regime=None,
                           detected_at=f"{DAY}T07:00:17+00:00")
        seen = ar.observed_market_condition(self.data, DAY)
        self.assertIsNone(seen["label"])
        self.assertIn("regime", seen["reason"])

    def test_a_record_without_a_day_cannot_be_given_a_condition(self):
        _write_observation(self.data, regime="STABLE",
                           detected_at=f"{DAY}T07:00:17+00:00")
        seen = ar.observed_market_condition(self.data, None)
        self.assertIsNone(seen["label"])
        self.assertIn("cycle_date", seen["reason"])

    # ── исход 3: НЕ СПРАШИВАЛИ ──────────────────────────────────────────────
    def test_without_the_data_door_the_record_carries_no_key_at_all(self):
        """`data_dir` не дан ⇒ НИ ОДНОГО ключа — это «не спрашивали».

        Положить сюда `None` значило бы склеить «двери к наблюдению не было» с
        «спросили и не нашли»: читатель журнала перестал бы различать строку
        писателя ДО этого ADR и строку, которой наблюдение действительно не
        досталось (инв. #17).
        """
        self.assertEqual(ar.compose_market_condition(None, DAY), {})

    def test_a_refusal_carries_its_reason_in_the_record_itself(self):
        """Отказ НЕСЁТ причину В ЗАПИСИ, а не только в возврате двери.

        Сцена добыта мутационным прогоном #1332: снятие строки, которая кладёт
        причину в поля записи, пережило первую редакцию батареи — набор ключей
        оставался различимым и БЕЗ причины, поэтому «условия нет» уехало бы в
        журнал решений без единого слова о том, почему (инв. #17).
        """
        _write_observation(self.data, regime="GREEN",
                           detected_at=f"{DAY}T07:00:17+00:00")
        fields = ar.compose_market_condition(self.data, DAY)
        self.assertIsNone(fields[ar.MARKET_CONDITION_KEY])
        reason = fields[ar.MARKET_CONDITION_UNMEASURED_KEY]
        self.assertIsInstance(reason, str)
        self.assertTrue(reason.strip())
        self.assertIn("GREEN", reason)

    def test_the_three_outcomes_do_not_share_a_shape(self):
        """Контроль САМОГО различения: три исхода дают три РАЗНЫХ набора ключей."""
        _write_observation(self.data, regime="COMPRESSED_YIELD",
                           detected_at=f"{DAY}T07:00:17+00:00")
        measured = set(ar.compose_market_condition(self.data, DAY))
        refused = set(ar.compose_market_condition(self.data, OTHER_DAY))
        not_asked = set(ar.compose_market_condition(None, DAY))
        self.assertEqual(len({frozenset(measured), frozenset(refused),
                              frozenset(not_asked)}), 3)


class RegimeVocabularyHasOneDoorTests(unittest.TestCase):
    """Словарь режима у писателя — ССЫЛКА на производителя, а не вторая копия."""

    def test_the_vocabulary_is_the_detectors_own_regime_attributes(self):
        labels, why = ar.regime_vocabulary()
        self.assertIsNone(why)
        expected = {str(getattr(MarketRegimeDetector, name))
                    for name in dir(MarketRegimeDetector)
                    if name.startswith("REGIME_")
                    and isinstance(getattr(MarketRegimeDetector, name), str)}
        self.assertEqual(set(labels), expected)
        self.assertEqual(set(labels), {"STABLE", "HIGH_YIELD",
                                       "COMPRESSED_YIELD", "VOLATILE"})

    def test_a_detector_without_regime_attributes_is_unmeasured_WITH_a_reason(self):
        """Словарь взять неоткуда ⇒ пустой набор И НАЗВАННАЯ причина.

        Сцена добыта мутационным прогоном #1332: подмена причины на `None`
        пережила первую редакцию батареи, потому что эту ветку не проходила ни
        одна сцена — у словаря не было ВХОДА, и настоящий детектор ярлыки
        объявляет всегда. «Взять неоткуда» без причины и есть «не измерено»
        без причины (инв. #17).
        """
        class _DetectorWithoutVocabulary:
            pass

        labels, why = ar.regime_vocabulary(detector=_DetectorWithoutVocabulary)
        self.assertEqual(set(labels), set())
        self.assertIsInstance(why, str)
        self.assertTrue(str(why).strip())
        self.assertIn("REGIME_", str(why))

    def test_a_vocabulary_taken_from_nowhere_refuses_every_label(self):
        """Обратная половина: без словаря писатель не принимает НИ ОДНОГО ярлыка.

        Иначе «словарь взять неоткуда» могло бы кончиться тем, что ярлык
        проходит без проверки принадлежности — отказ громкий, а вред тихий.
        """
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            _write_observation(data, regime="VOLATILE",
                               detected_at=f"{DAY}T07:00:17+00:00")
            original = ar.regime_vocabulary
            ar.regime_vocabulary = lambda detector=None: (  # noqa: E731
                frozenset(), "словарь взять неоткуда (сцена)")
            try:
                seen = ar.observed_market_condition(data, DAY)
            finally:
                ar.regime_vocabulary = original
        self.assertIsNone(seen["label"])
        self.assertIn("неоткуда", seen["reason"])

    def test_the_writer_holds_no_literal_regime_label_of_its_own(self):
        """Ни один ярлык режима не набран в писателе литералом.

        Литерал здесь и есть ВТОРОЕ место для словаря: разойдись оно с
        детектором — писатель клал бы в запись ярлык, которого мера не знает, и
        «условие названо» стало бы ложным, не сказав об этом ни слова. Класс тот
        же, что у трёх `ADAPTER_REGISTRY` (`.claude/rules/adapters.md`, #274).
        """
        source = Path(ar.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        labels = {"STABLE", "HIGH_YIELD", "COMPRESSED_YIELD", "VOLATILE"}
        found = [node.value for node in ast.walk(tree)
                 if isinstance(node, ast.Constant)
                 and isinstance(node.value, str) and node.value in labels]
        self.assertEqual(found, [], f"ярлык режима набран литералом: {found}")

    def test_the_writer_has_no_door_to_the_wall_clock(self):
        """У обеих новых дверей писателя нет зова часов — ни своего, ни чужого.

        Проверяется РАЗБОРОМ, а не обещанием: функция, спросившая «сейчас»,
        стала бы бомбой замедленного действия (`.claude/rules/deployment.md`,
        § КАЛЕНДАРЬ), и заметить это чтением нельзя — она была бы ЗЕЛЕНА до
        того дня, когда разрыв перевалит порог.
        """
        tree = ast.parse(Path(ar.__file__).read_text(encoding="utf-8"))
        watched = {"observed_market_condition", "compose_market_condition",
                   "regime_vocabulary"}
        seen_names = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef) or node.name not in watched:
                continue
            seen_names.add(node.name)
            for inner in ast.walk(node):
                if not isinstance(inner, ast.Call):
                    continue
                target = inner.func
                name = (target.attr if isinstance(target, ast.Attribute)
                        else getattr(target, "id", ""))
                self.assertNotIn(name, {"now", "utcnow", "today", "time",
                                        "monotonic", "timestamp"},
                                 f"{node.name} спрашивает часы: {name}")
        # Контроль самой мерки: имена обязаны быть НАЙДЕНЫ, иначе проба зелена
        # оттого, что не нашла ни одной функции (ADR-333).
        self.assertEqual(seen_names, watched)


class TheMeasureActuallyReadsTheFieldTests(unittest.TestCase):
    """Проводка: поле писателя читает ИМЕННО прибор §50, а не его пересказ."""

    def test_the_s50_prober_finds_the_label_the_writer_wrote(self):
        row = {"cycle_date": DAY, ar.MARKET_CONDITION_KEY: "VOLATILE"}
        self.assertEqual(census._flat_condition_label(row), "VOLATILE")

    def test_the_key_name_is_one_the_prober_looks_for(self):
        self.assertIn(ar.MARKET_CONDITION_KEY, census.CONDITION_KEYS)

    def test_a_label_under_another_name_is_NOT_found(self):
        """Обратная половина: проба выше не проходит ЛЮБЫМ именем ключа.

        Без этой сцены предыдущая была бы зелена и при имени, которого мера не
        ищет, — то есть отвечала бы на свой вопрос, а не на нужный.
        """
        row = {"cycle_date": DAY, "todays_market_weather": "VOLATILE"}
        self.assertIsNone(census._flat_condition_label(row))

    def test_a_none_label_is_not_counted_as_a_condition(self):
        """Отказ писателя мера НЕ считает условием — иначе `None` стал бы ярлыком."""
        row = {"cycle_date": DAY, ar.MARKET_CONDITION_KEY: None,
               ar.MARKET_CONDITION_UNMEASURED_KEY: "наблюдения нет"}
        self.assertIsNone(census._flat_condition_label(row))


class WholeContourTests(unittest.TestCase):
    """Сквозной контроль критерия §50 на одноразовом каталоге данных.

    Живое `data/` не трогается ни одним байтом: каталог — временный, и обе
    стороны замера снимаются на нём.
    """

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        (self.data / "investment_os").mkdir(parents=True, exist_ok=True)
        # Чужая шкала на тех же днях — ровно то состояние, которое ADR-1147
        # нашёл на живых данных: мера обязана ОТКАЗАТЬ ей и взять ярлык записи.
        (self.data / "investment_os" / "chief_investment_verdicts.jsonl"
         ).write_text("".join(
            json.dumps({"date": day, "fields": {"house_view.regime": "GREEN"}})
            + "\n" for day in (DAY, OTHER_DAY)), encoding="utf-8")

    def _write_decisions(self, labels: dict) -> None:
        lines = []
        for day, label in labels.items():
            row = {"schema": ar.HISTORY_SCHEMA, "cycle_date": day,
                   "mode": "SHADOW", "verdict": "HOLD"}
            if label is not None:
                row[ar.MARKET_CONDITION_KEY] = label
            lines.append(json.dumps(row))
        (self.data / "allocation_rationale_history.jsonl").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")

    def test_without_the_writer_the_criterion_is_not_satisfied(self):
        """Сторона «до»: условия нет в записи ⇒ критерий НЕ выполнен.

        Это и есть состояние, которое нашёл ADR-1147, воспроизведённое сценой.
        """
        self._write_decisions({DAY: None, OTHER_DAY: None})
        doc = census.census(repo_root=str(_REPO_ROOT), data_dir=str(self.data))
        self.assertNotEqual(doc["verdict"], census.SATISFIED)
        half = [h for h in doc["halves"]
                if h["axis"] == "НЕСКОЛЬКО MARKET CONDITIONS"][0]
        self.assertEqual(half["lower"], 0)
        # Ярлык чужой шкалы ОТКАЗАН, а не зачтён за условие.
        self.assertIn("GREEN", half["refused"])

    def test_with_the_writer_two_distinct_regimes_satisfy_the_criterion(self):
        """Сторона «после»: два РАЗНЫХ однозначно режимных ярлыка ⇒ выполнено."""
        self._write_decisions({DAY: "VOLATILE", OTHER_DAY: "HIGH_YIELD"})
        doc = census.census(repo_root=str(_REPO_ROOT), data_dir=str(self.data))
        self.assertEqual(doc["verdict"], census.SATISFIED)
        half = [h for h in doc["halves"]
                if h["axis"] == "НЕСКОЛЬКО MARKET CONDITIONS"][0]
        self.assertGreaterEqual(half["lower"], census.CONDITIONS_REQUIRED)

    def test_one_regime_repeated_is_not_several_conditions(self):
        """Один ярлык на оба дня условием НЕСКОЛЬКИХ рынков не является.

        Без этой сцены предыдущая зеленела бы от самого ФАКТА записи, а не от
        РАЗНОСТИ условий — то есть мерка подтверждала бы себя.
        """
        self._write_decisions({DAY: "VOLATILE", OTHER_DAY: "VOLATILE"})
        doc = census.census(repo_root=str(_REPO_ROOT), data_dir=str(self.data))
        self.assertNotEqual(doc["verdict"], census.SATISFIED)

    def test_an_ambiguous_label_alone_does_not_satisfy_the_criterion(self):
        """`STABLE` лежит в ОБОИХ словарях, и одного его мало по построению.

        Писатель не вправе сделать критерий выполненным, записав спокойный
        рынок: шкалы у обоюдного ярлыка нет, и вилка его не разрешает.
        """
        self._write_decisions({DAY: "STABLE", OTHER_DAY: "STABLE"})
        doc = census.census(repo_root=str(_REPO_ROOT), data_dir=str(self.data))
        self.assertNotEqual(doc["verdict"], census.SATISFIED)

    def test_the_reader_names_the_file_the_PRODUCER_actually_writes(self):
        """Имя снимка сверяется с ПРОИЗВОДИТЕЛЕМ, а не с собственной константой.

        Сцена добыта мутационным прогоном #1332: подмена
        `REGIME_OBSERVATION_FILENAME` пережила первую редакцию батареи ПО
        ПОСТРОЕНИЮ — сцены писали снимок ТЕМ ЖЕ именем, поэтому переименование
        двигало обе стороны сразу и мутант был неотличим (класс «величина,
        постоянная по построению, прячет мутацию»). Теперь снимок кладёт сам
        детектор своей дверью `save_to_cache`, а читатель обязан его НАЙТИ.
        """
        detector = MarketRegimeDetector(data_dir=str(self.data))
        result = detector.detect({"aave_v3": 4.2, "compound_v3": 4.8})
        detector.save_to_cache(result)
        # День берётся ИЗ САМОГО артефакта, а не у стенных часов: момент
        # производит детектор, и спрашивать «сегодня» значило бы завести вторую
        # дверь к календарю (`.claude/rules/deployment.md`, § КАЛЕНДАРЬ).
        day = str(result["detected_at"])[:10]
        seen = ar.observed_market_condition(self.data, day)
        self.assertEqual(seen["label"], result["regime"])

    def test_the_call_site_names_the_data_door_and_does_not_pass_none(self):
        """Проводка: зов сборщика строки ПЕРЕДАЁТ дверь к данным.

        Сцена добыта мутационным прогоном #1332: подмена аргумента на `None` у
        единственного боевого зова пережила первую редакцию батареи — все сцены
        звали сборщик напрямую, и «половина проводки» была невидима
        (`.claude/rules/deployment.md`: проверять надо не наличие параметра, а
        доходит ли он). Меряется AST, а не подстрокой.
        """
        tree = ast.parse(Path(ar.__file__).read_text(encoding="utf-8"))
        calls = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.name != "write_shadow_rationale":
                continue
            for inner in ast.walk(node):
                if (isinstance(inner, ast.Call)
                        and getattr(inner.func, "id", "") == "build_history_record"):
                    calls.append(inner)
        # Контроль самой мерки: зов обязан быть НАЙДЕН, иначе проба зелена
        # оттого, что ничего не нашла (ADR-333).
        self.assertEqual(len(calls), 1)
        passed = {kw.arg: kw.value for kw in calls[0].keywords}
        self.assertIn("data_dir", passed)
        value = passed["data_dir"]
        self.assertFalse(isinstance(value, ast.Constant) and value.value is None,
                         "зов называет дверь и передаёт в неё None")

    def test_build_history_record_carries_the_condition_end_to_end(self):
        """Настоящий сборщик строки, а не её пересказ в сцене."""
        _write_observation(self.data, regime="HIGH_YIELD",
                           detected_at=f"{DAY}T07:00:17+00:00")
        record = ar.build_history_record(
            {"cycle_date": DAY, "generated_at": f"{DAY}T07:00:00+00:00",
             "decision_shadow": {"decision": "HOLD"}, "params": {}},
            apy_pct={}, apy_sources={}, current_positions={},
            target_positions={}, capital_usd=100000.0, data_dir=self.data)
        self.assertEqual(record[ar.MARKET_CONDITION_KEY], "HIGH_YIELD")
        self.assertEqual(census._flat_condition_label(record), "HIGH_YIELD")

    def test_build_history_record_stays_silent_when_the_door_is_absent(self):
        """Обратная половина: прежние зовы сборщика строку НЕ меняют ни одним ключом."""
        record = ar.build_history_record(
            {"cycle_date": DAY, "generated_at": f"{DAY}T07:00:00+00:00",
             "decision_shadow": {"decision": "HOLD"}, "params": {}},
            apy_pct={}, apy_sources={}, current_positions={},
            target_positions={}, capital_usd=100000.0)
        self.assertNotIn(ar.MARKET_CONDITION_KEY, record)
        self.assertNotIn(ar.MARKET_CONDITION_AS_OF_KEY, record)
        self.assertNotIn(ar.MARKET_CONDITION_UNMEASURED_KEY, record)


if __name__ == "__main__":  # pragma: no cover
    os.environ.setdefault("SPA_ENV", "ci")
    unittest.main(verbosity=2)
