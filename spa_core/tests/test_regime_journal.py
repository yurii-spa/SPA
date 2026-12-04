"""Журнал наблюдений режима рынка (ADR-1184) — контроль в ОБЕ стороны.

Каждая проба ниже воспроизводит НАСТОЯЩЕЕ состояние, а не форму кода:

* до ADR-1184 снимок `market_regime.json` перезаписывался каждым прогоном, и
  «режим сменился» было утверждением о ДВУХ отметках, которых не существовало:
  триггер RT-02 стоял `measured=false` с причиной «истории режимов не пишет
  никто». Замер #1337: 29.11 снимок несёл `STABLE`, 04.12 — `VOLATILE`; режим
  СМЕНИЛСЯ, и наблюдения смены не осталось ни одного;
* поэтому у КАЖДОГО звена здесь есть обратная половина: порви звено — и проба
  краснеет, НАЗЫВАЯ порванное. Проба, зелёная на целом контуре и зелёная же на
  порванном, не мера, а украшение (`.claude/rules/acceptance.md` п. 3).

Часов у батареи нет ни одной двери: `record_observation` принимает `now=`
входом, и ни одна проба не судит о сроке — значит бомбой замедленного действия
батарея стать не может (`.claude/rules/deployment.md`, § КАЛЕНДАРЬ). Литеральные
даты ниже — ОТМЕТКИ наблюдений, то есть сам предмет сравнения, а не окно
свежести.

# FROZEN-DATE-OK: observation-marks — литеральные даты здесь суть САМ ПРЕДМЕТ
# (приём №3 `.claude/rules/deployment.md`): это `as_of` отметок журнала, и
# сравниваются они ДРУГ С ДРУГОМ — равенство (идемпотентность), порядок (две
# последние отметки), срез `[:10]` для печати. Со «сейчас» не сравнивается ни
# одна: у `regime_journal` нет ни одной двери к часам, кроме объявленного входа
# `now=` (он даёт только поле `recorded_at` и ни на один вердикт не влияет), и
# ни одна проба этого файла не судит о СРОКЕ. Поэтому сдвиг календаря не меняет
# здесь ни одного вердикта, а относительные отметки (`ts(hours_ago=N)`),
# наоборот, привязали бы предмет сравнения к календарю без всякой нужды.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spa_core.monitoring import card_acceptance as ca
from spa_core.paper_trading import regime_journal as rj

PROBE_NAME = "regime_observation_history_is_recorded"


def _snapshot(data_dir: Path, regime: str, detected_at: str) -> None:
    """Снимок цикла — ровно в той форме, в которой его пишет `cycle_runner`."""
    (data_dir / rj.REGIME_OBSERVATION_FILENAME).write_text(
        json.dumps({"regime": regime, "t1_avg_apy": 3.7,
                    "detected_at": detected_at}), encoding="utf-8")


def _journal_doc(data_dir: Path) -> dict:
    return json.loads((data_dir / rj.REGIME_JOURNAL_FILENAME)
                      .read_text(encoding="utf-8"))


class _Scene(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)


# ---------------------------------------------------------------------------
# Писатель: три исхода различимы (инв. #17)
# ---------------------------------------------------------------------------
class TestWriterRecordsForward(_Scene):
    def test_a_fresh_observation_is_recorded(self):
        _snapshot(self.data, "VOLATILE", "2026-12-04T07:00:28+00:00")
        out = rj.record_observation(self.data, now=lambda: "2026-12-04T08:00:00+00:00")
        self.assertEqual(out["state"], "recorded")
        self.assertEqual(out["marks_total"], 1)
        rows = _journal_doc(self.data)[rj.MARKS_KEY]
        self.assertEqual(rows[0][rj.MARK_LABEL_KEY], "VOLATILE")
        self.assertEqual(rows[0][rj.MARK_AS_OF_KEY], "2026-12-04T07:00:28+00:00")
        # `recorded_at` берётся у ВХОДА, а не у стенных часов: иначе у отметки
        # появилась бы дверь к календарю, которой у неё быть не должно.
        self.assertEqual(rows[0][rj.MARK_RECORDED_AT_KEY],
                         "2026-12-04T08:00:00+00:00")

    def test_the_same_observation_twice_does_not_become_two_marks(self):
        """Обратная половина: без этого повторный прогон СФАБРИКОВАЛ бы смену.

        Снимок перезаписывается каждым прогоном; идемпотентность спрашивается у
        `as_of` НАБЛЮДЕНИЯ, а не у часов записи. Запиши ту же отметку второй
        раз — и читатель увидит две отметки там, где наблюдение было одно.
        """
        _snapshot(self.data, "VOLATILE", "2026-12-04T07:00:28+00:00")
        self.assertEqual(rj.record_observation(self.data)["state"], "recorded")
        again = rj.record_observation(self.data)
        self.assertEqual(again["state"], "duplicate")
        self.assertIn("уже записано", again["reason"])
        self.assertEqual(len(_journal_doc(self.data)[rj.MARKS_KEY]), 1)
        # и смена режима остаётся НЕРАЗРЕШИМОЙ — одна отметка это не две
        self.assertIsNone(rj.journal_marks(self.data)["transition"])

    def test_a_second_distinct_observation_is_appended(self):
        _snapshot(self.data, "VOLATILE", "2026-12-04T07:00:28+00:00")
        rj.record_observation(self.data)
        _snapshot(self.data, "STABLE", "2026-12-05T07:00:11+00:00")
        out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "recorded")
        self.assertEqual(out["marks_total"], 2)

    def test_the_same_label_twice_is_TWO_marks_when_the_moments_differ(self):
        """Дыра покрытия, найденная мутацией «идемпотентность по ЯРЛЫКУ».

        Два спокойных дня подряд — ДВА наблюдения, а не одно: именно так
        становится измеримым и ответ «режим НЕ менялся». Спроси
        идемпотентность у ярлыка — и второй день исчез бы, а «не менялся»
        стало бы неразрешимым.
        """
        _snapshot(self.data, "STABLE", "2026-12-04T07:00:28+00:00")
        self.assertEqual(rj.record_observation(self.data)["state"], "recorded")
        _snapshot(self.data, "STABLE", "2026-12-05T07:00:11+00:00")
        out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "recorded")
        self.assertEqual(out["marks_total"], 2)
        tr = rj.journal_marks(self.data)["transition"]
        self.assertIsNotNone(tr)
        self.assertFalse(tr["changed"])

    def test_an_explicit_observation_input_is_not_reread_from_disk(self):
        """`cycle_runner` передаёт наблюдение ВХОДОМ — перечитывать нельзя.

        Второй вопрос о том же событии дал бы ответ о файле, который к этому
        моменту мог переписать уже другой прогон.
        """
        _snapshot(self.data, "STABLE", "2026-12-05T07:00:11+00:00")
        out = rj.record_observation(self.data, observation={
            "regime": "HIGH_YIELD", "as_of": "2026-12-04T07:00:28+00:00"})
        self.assertEqual(out["state"], "recorded")
        self.assertEqual(out[rj.MARK_LABEL_KEY], "HIGH_YIELD")


class TestWriterRefusesWhatWouldMixScales(_Scene):
    def test_a_posture_label_is_refused_and_not_recorded(self):
        """`GREEN` — шкала ПОСТУРЫ, а не словарь режима (ADR-1147).

        Именно на этом смешении §50 считал условия: `STABLE` лежит в ОБОИХ
        словарях, поэтому читатель видел слово из словаря режима и читал его
        как режим. Записать чужой ярлык значило бы завести это внутрь журнала.
        """
        _snapshot(self.data, "GREEN", "2026-12-04T07:00:28+00:00")
        out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn("не принадлежит словарю режима", out["reason"])
        self.assertFalse((self.data / rj.REGIME_JOURNAL_FILENAME).exists())

    def test_a_posture_label_passed_as_input_is_refused_too(self):
        """Дыра покрытия, найденная мутацией: ЖИВОЙ путь передаёт вход.

        `cycle_runner` зовёт писателя с `observation=`, поэтому проверка
        словаря на этой дороге — не дубль, а ЕДИНСТВЕННАЯ защита живого пути.
        """
        out = rj.record_observation(self.data, observation={
            "regime": "YELLOW", "as_of": "2026-12-04T07:00:28+00:00"})
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn("не принадлежит словарю режима", out["reason"])
        self.assertFalse((self.data / rj.REGIME_JOURNAL_FILENAME).exists())

    def test_a_vocabulary_without_labels_is_unmeasured_not_empty(self):
        """Словарь взять неоткуда ⇒ `unmeasured` с причиной, а не «ярлык чужой».

        Дверь словаря подменяется ВОЗВРАЩАЮЩИМ установщиком: подмена атрибута
        модуля без возврата глушила бы контроль у СОСЕДА по процессу
        (`.claude/rules/deployment.md`, § СОСЕД ПО ПРОЦЕССУ).
        """
        _snapshot(self.data, "VOLATILE", "2026-12-04T07:00:28+00:00")
        with mock.patch.object(rj, "regime_vocabulary",
                               lambda *a, **k: (frozenset(), "словарь взять неоткуда")):
            out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn("словарь взять неоткуда", out["reason"])

    def test_a_missing_snapshot_is_named_not_silent(self):
        out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn(rj.REGIME_OBSERVATION_FILENAME, out["reason"])

    def test_a_snapshot_without_a_moment_cannot_be_dated(self):
        (self.data / rj.REGIME_OBSERVATION_FILENAME).write_text(
            json.dumps({"regime": "STABLE"}), encoding="utf-8")
        out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn("detected_at", out["reason"])

    def test_an_observation_input_without_a_label_is_refused(self):
        out = rj.record_observation(self.data, observation={
            "as_of": "2026-12-04T07:00:28+00:00"})
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn(rj.MARK_LABEL_KEY, out["reason"])

    def test_an_observation_input_without_a_moment_is_refused(self):
        out = rj.record_observation(self.data, observation={"regime": "STABLE"})
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn(rj.MARK_AS_OF_KEY, out["reason"])


class TestACorruptJournalIsUnmeasuredNotEmpty(_Scene):
    def test_the_writer_refuses_and_does_not_overwrite_history(self):
        """Fail-OPEN тише красного и потому опаснее.

        `atomic_append_ring` глотает `JSONDecodeError` и молча начинает список
        заново — потеря истории выглядела бы как её отсутствие. Здесь битый
        журнал есть ТРЕТИЙ исход, и байты на диске не трогаются.
        """
        broken = "{не json"
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(broken, encoding="utf-8")
        _snapshot(self.data, "VOLATILE", "2026-12-04T07:00:28+00:00")
        out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "unmeasured")
        self.assertIn("не разбирается", out["reason"])
        self.assertEqual((self.data / rj.REGIME_JOURNAL_FILENAME)
                         .read_text(encoding="utf-8"), broken)

    def test_the_reader_says_unmeasured_and_not_zero_marks(self):
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text("[]", encoding="utf-8")
        marks = rj.journal_marks(self.data)
        self.assertIsNotNone(marks["unmeasured_reason"])
        self.assertIsNone(marks["transition"])
        # ВАЖНО: «не измерено» не выдаётся за «отметок нет» — у нуля отметок
        # есть СВОЙ исход (`shortfall_reason`), и он здесь не произносится.
        self.assertIsNone(marks["shortfall_reason"])


class TestTheRingSaysWhatItDropped(_Scene):
    def test_dropping_the_oldest_marks_is_reported_not_silent(self):
        rows = [{"regime": "STABLE", "as_of": f"2020-01-{d:02d}T00:00:00+00:00"}
                for d in range(1, 6)]
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(
            json.dumps({rj.MARKS_KEY: rows}), encoding="utf-8")
        _snapshot(self.data, "VOLATILE", "2026-12-04T07:00:28+00:00")
        with mock.patch.object(rj, "MARKS_CAP", 3):
            out = rj.record_observation(self.data)
        self.assertEqual(out["state"], "recorded")
        self.assertEqual(out["dropped_oldest"], 3)
        self.assertEqual(len(_journal_doc(self.data)[rj.MARKS_KEY]), 3)


# ---------------------------------------------------------------------------
# Читатель: смена режима РАЗРЕШИМА только на двух отметках
# ---------------------------------------------------------------------------
class TestReaderResolvesTheTransition(_Scene):
    def _marks(self, *pairs: tuple[str, str]) -> None:
        rows = [{"regime": r, "as_of": a} for r, a in pairs]
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(
            json.dumps({rj.MARKS_KEY: rows}), encoding="utf-8")

    def test_no_journal_at_all_is_a_named_shortfall(self):
        marks = rj.journal_marks(self.data)
        self.assertEqual(marks["marks_total"], 0)
        self.assertIsNone(marks["transition"])
        self.assertIn("ДВУХ отметок", marks["shortfall_reason"])

    def test_one_mark_is_still_not_two(self):
        self._marks(("VOLATILE", "2026-12-04T07:00:28+00:00"))
        self.assertIsNone(rj.journal_marks(self.data)["transition"])

    def test_two_identical_labels_mean_the_regime_did_not_change(self):
        self._marks(("VOLATILE", "2026-12-04T07:00:28+00:00"),
                    ("VOLATILE", "2026-12-05T07:00:11+00:00"))
        tr = rj.journal_marks(self.data)["transition"]
        self.assertIsNotNone(tr)
        self.assertFalse(tr["changed"])

    def test_two_different_labels_mean_the_regime_changed(self):
        self._marks(("STABLE", "2026-11-29T07:00:02+00:00"),
                    ("VOLATILE", "2026-12-04T07:00:28+00:00"))
        tr = rj.journal_marks(self.data)["transition"]
        self.assertTrue(tr["changed"])
        self.assertEqual((tr["from"], tr["to"]), ("STABLE", "VOLATILE"))

    def test_the_transition_is_the_LAST_two_marks_not_the_first_and_the_last(self):
        """«Сменился ли режим» — вопрос о ДВУХ ПОСЛЕДНИХ наблюдениях.

        Возьми первую и последнюю — и журнал, в котором режим вернулся обратно,
        доложит «смены нет», хотя последняя смена была вчера.
        """
        self._marks(("STABLE", "2026-11-29T07:00:02+00:00"),
                    ("VOLATILE", "2026-12-03T07:00:19+00:00"),
                    ("STABLE", "2026-12-04T07:00:28+00:00"))
        tr = rj.journal_marks(self.data)["transition"]
        self.assertEqual((tr["from"], tr["to"]), ("VOLATILE", "STABLE"))
        self.assertTrue(tr["changed"])

    def test_unparsed_rows_are_counted_and_not_zero(self):
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(json.dumps({
            rj.MARKS_KEY: [
                {"regime": "STABLE", "as_of": "2026-12-04T07:00:28+00:00"},
                {"regime": "", "as_of": "2026-12-05T07:00:11+00:00"},
                "строка не документ",
            ]}), encoding="utf-8")
        marks = rj.journal_marks(self.data)
        self.assertEqual(marks["marks_total"], 1)
        self.assertEqual(marks["rows_unparsed"], 2)
        self.assertIn("неразобранных строк 2", marks["shortfall_reason"])


class TestEveryReasonBranchCarriesTheMarker(_Scene):
    """Маркер — ЕДИНСТВЕННАЯ дверь, которой проба узнаёт «причина считана».

    Пропусти его в одной ветке — и проба объявила бы читателя сломанным ровно
    в том состоянии, о котором он честно докладывает.
    """

    def test_all_three_branches_name_the_journal(self):
        reasons = [rj.rt02_regime_reason(self.data)]              # отметок 0
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(json.dumps({
            rj.MARKS_KEY: [{"regime": "STABLE", "as_of": "2026-11-29T07:00:02+00:00"},
                           {"regime": "VOLATILE", "as_of": "2026-12-04T07:00:28+00:00"}]}),
            encoding="utf-8")
        reasons.append(rj.rt02_regime_reason(self.data))           # смена ЕСТЬ
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text("{битый", encoding="utf-8")
        reasons.append(rj.rt02_regime_reason(self.data))           # НЕ ИЗМЕРЕНО
        for reason in reasons:
            # ПОЛОЖЕНИЕ, а не вхождение: мутант, снявший префикс в ветке «НЕ
            # ИЗМЕРЕНО», ВЫЖИЛ при `assertIn` — вложенная причина сама несёт
            # эти слова, и признак срабатывал на тексте соседней строки.
            self.assertTrue(reason.startswith(rj.RT02_REASON_MARKER), reason)
        self.assertIn("СМЕНИЛСЯ", reasons[1])
        self.assertIn("НЕ ИЗМЕРЕН", reasons[2])


# ---------------------------------------------------------------------------
# Проводка: писателя зовёт цикл, причину читает RT-02, продукт объявлен
# ---------------------------------------------------------------------------
class TestWiring(_Scene):
    def test_the_product_is_declared_in_both_homes(self):
        """Третий дом факта «что производит агент» сверяется сам (ADR-158).

        Объявить в коде и забыть в манифесте значило бы оставить артефакт без
        SLO — протухни он навсегда, об этом не сказал бы никто.
        """
        from spa_core.paper_trading.cycle_runner import PRODUCES
        self.assertIn("data/market_regime_journal.json", PRODUCES)
        manifest = json.loads(
            (Path(__file__).resolve().parents[2] / "architecture" / "manifest.json")
            .read_text(encoding="utf-8"))
        daily = [a for a in manifest["agents"]
                 if a.get("label") == "com.spa.daily_cycle"]
        self.assertEqual(len(daily), 1)
        declared = {p["artifact"] for p in daily[0]["produces"]}
        self.assertIn("data/market_regime_journal.json", declared)

    def test_rt02_reason_is_computed_from_the_journal_not_a_literal(self):
        """Обратная половина замороженной претензии.

        До ADR-1184 причина RT-02 была литералом «истории режимов не пишет
        никто». Литерал не перемеряется: заведи журнал — и триггер продолжал бы
        утверждать, что писателя нет.
        """
        from spa_core.paper_trading.rebalance_trigger import evaluate_from_state
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(json.dumps({
            rj.MARKS_KEY: [{"regime": "STABLE", "as_of": "2026-11-29T07:00:02+00:00"},
                           {"regime": "VOLATILE", "as_of": "2026-12-04T07:00:28+00:00"}]}),
            encoding="utf-8")
        rt02 = evaluate_from_state(str(self.data))["checks"]["rt02"]
        self.assertIn(rj.RT02_REASON_MARKER, rt02["unmeasured_reason"])
        self.assertIn("STABLE", rt02["unmeasured_reason"])
        self.assertIn("VOLATILE", rt02["unmeasured_reason"])

    def test_the_trigger_is_deliberately_not_armed(self):
        """Вход у RT-02 появился — ВЗВОД остаётся решением владельца.

        §22 ТЗ «persistence и anti-churn gates» на замер 04.12 отвечает
        `НЕ ВЫПОЛНЕНО`: тормоза у перекладки нет, и включать новый
        срабатывающий триггер без тормоза — предмет №1 ADR-285. Эта проба
        краснеет, если взвод случится МОЛЧА, без решения.
        """
        from spa_core.paper_trading.rebalance_trigger import evaluate_from_state
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(json.dumps({
            rj.MARKS_KEY: [{"regime": "STABLE", "as_of": "2026-11-29T07:00:02+00:00"},
                           {"regime": "VOLATILE", "as_of": "2026-12-04T07:00:28+00:00"}]}),
            encoding="utf-8")
        verdict = evaluate_from_state(str(self.data))
        rt02 = verdict["checks"]["rt02"]
        self.assertFalse(rt02["measured"])
        self.assertFalse(rt02["triggered"])
        self.assertIn("RT-02", verdict["unmeasured"])

    def test_an_unimportable_reader_is_its_own_third_outcome(self):
        """«Журнала нет» и «читателя не ввезли» — РАЗНЫЕ утверждения (инв. #17).

        Подставь первое вторым — и триггер доложил бы о МИРЕ то, что случилось
        с кодом.
        """
        import builtins
        from spa_core.paper_trading.rebalance_trigger import evaluate_from_state
        real = builtins.__import__

        def _no_journal(name, *a, **k):
            if name == "spa_core.paper_trading.regime_journal":
                raise ImportError("нет такого модуля")
            return real(name, *a, **k)

        with mock.patch.object(builtins, "__import__", _no_journal):
            rt02 = evaluate_from_state(str(self.data))["checks"]["rt02"]
        self.assertIn("НЕ ВВЕЗЁН", rt02["unmeasured_reason"])
        self.assertFalse(rt02["measured"])

    def test_the_cycle_calls_the_writer_with_the_observation_it_just_made(self):
        """Проводка меряется ВЫЗОВОМ, а не наличием имени в файле."""
        import ast
        src = (Path(__file__).resolve().parents[1] / "paper_trading"
               / "cycle_runner.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        imported = [n for n in ast.walk(tree)
                    if isinstance(n, ast.ImportFrom)
                    and n.module == "spa_core.paper_trading.regime_journal"
                    and any(a.name == "record_observation" for a in n.names)]
        self.assertTrue(imported, "цикл не ввозит писателя журнала режимов")
        alias = [a.asname or a.name for n in imported for a in n.names
                 if a.name == "record_observation"][0]
        calls = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id == alias]
        self.assertTrue(calls, "писатель ввезён и ни разу не позван")
        kwargs = {k.arg for c in calls for k in c.keywords}
        self.assertIn("observation", kwargs,
                      "наблюдение не передано входом — писатель перечитал бы диск")


# ---------------------------------------------------------------------------
# Проба приёмки: зелена на целом контуре, красна на КАЖДОМ порванном звене
# ---------------------------------------------------------------------------
class TestAcceptanceProbe(_Scene):
    def _whole_circuit(self) -> None:
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(json.dumps({
            rj.MARKS_KEY: [{"regime": "STABLE", "as_of": "2026-11-29T07:00:02+00:00"},
                           {"regime": "VOLATILE", "as_of": "2026-12-04T07:00:28+00:00"}]}),
            encoding="utf-8")
        (self.data / "rebalance_trigger.json").write_text(json.dumps({
            "checks": {"rt02": {"measured": False,
                                "unmeasured_reason": rj.rt02_regime_reason(self.data)}}}),
            encoding="utf-8")

    def _probe(self):
        return ca.PROBES[PROBE_NAME](None, data_dir=str(self.data))

    def test_the_probe_is_registered(self):
        self.assertIn(PROBE_NAME, ca.PROBES)

    def test_green_on_the_whole_circuit(self):
        self._whole_circuit()
        state, why = self._probe()
        self.assertEqual(state, ca.SATISFIED, why)
        self.assertIn("STABLE", why)

    def test_the_marker_comes_from_the_module_not_from_a_copy_in_the_probe(self):
        """Вторая копия фразы разошлась бы с первой и зеленела бы на сломанном.

        Здесь маркер модуля ПОДМЕНЁН: проба обязана спросить его у модуля и
        принять новую причину. Набери она фразу у себя — покраснела бы.
        """
        with mock.patch.object(rj, "RT02_REASON_MARKER", "ОТМЕТКИ РЕЖИМА"):
            self._whole_circuit()
            state, why = self._probe()
        self.assertEqual(state, ca.SATISFIED, why)

    def test_red_when_the_journal_has_one_mark(self):
        self._whole_circuit()
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(json.dumps({
            rj.MARKS_KEY: [{"regime": "STABLE", "as_of": "2026-11-29T07:00:02+00:00"}]}),
            encoding="utf-8")
        state, why = self._probe()
        self.assertEqual(state, ca.NOT_SATISFIED)
        self.assertIn("журнал", why)

    def test_red_when_the_reader_keeps_the_frozen_claim(self):
        self._whole_circuit()
        (self.data / "rebalance_trigger.json").write_text(json.dumps({
            "checks": {"rt02": {"measured": False, "unmeasured_reason":
                                "смена режима требует ДВУХ отметок; "
                                "`market_regime.json` несёт одну (VOLATILE) — "
                                "истории режимов не пишет никто"}}}),
            encoding="utf-8")
        state, why = self._probe()
        self.assertEqual(state, ca.NOT_SATISFIED)
        self.assertIn("читатель", why)

    def test_unmeasured_when_the_trigger_artefact_is_absent(self):
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text(json.dumps({
            rj.MARKS_KEY: [{"regime": "STABLE", "as_of": "2026-11-29T07:00:02+00:00"},
                           {"regime": "VOLATILE", "as_of": "2026-12-04T07:00:28+00:00"}]}),
            encoding="utf-8")
        state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("rebalance_trigger.json", why)

    def test_unmeasured_when_the_journal_is_corrupt(self):
        self._whole_circuit()
        (self.data / rj.REGIME_JOURNAL_FILENAME).write_text("{битый", encoding="utf-8")
        state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("НЕ ИЗМЕРЕН", why)

    def test_unmeasured_when_the_module_loses_its_door(self):
        """Прибор без двери — «не измерено», а не «критерий не выполнен»."""
        self._whole_circuit()
        broken = mock.Mock(spec=[])
        with mock.patch.object(ca, "_regime_journal_module", lambda: broken):
            state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("не несёт двери", why)

    def test_unmeasured_when_the_module_does_not_import(self):
        def _boom():
            raise ImportError("нет такого модуля")
        self._whole_circuit()
        with mock.patch.object(ca, "_regime_journal_module", _boom):
            state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("не ввозится", why)

    def test_the_probe_does_not_pass_by_a_substring_of_its_own(self):
        """ADR-333: зелёный ответ обязан стоять на ВЕРДИКТЕ, не на тексте.

        Причина читателя, в которой маркера нет, зелёной пробу не делает даже
        когда содержит все нужные слова по отдельности.
        """
        self._whole_circuit()
        (self.data / "rebalance_trigger.json").write_text(json.dumps({
            "checks": {"rt02": {"measured": False, "unmeasured_reason":
                                "отметок 2, последние две STABLE → VOLATILE"}}}),
            encoding="utf-8")
        state, _ = self._probe()
        self.assertEqual(state, ca.NOT_SATISFIED)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
