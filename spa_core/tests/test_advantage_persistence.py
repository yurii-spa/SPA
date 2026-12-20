# FROZEN-DATE-OK: injected-clock — у меры часов НЕТ ВОВСЕ: она судит о датах ЛЕНТЫ,
# которые сцена задаёт сама и целиком. Литеральные даты здесь — ВХОД предмета
# (население эпизодов), а не отметка свежести, поэтому календарь хоста на вердикт
# не влияет ни одним байтом, и инъектировать нечего. Контроль этой претензии —
# `test_the_measure_has_no_clock_door` ниже: он меряет её ПРОГОНОМ, а не запиской.
"""§34 приказа владельца «Portfolio CIO»: длительность преимущества (ADR-1176).

ТРИ предмета в одном файле, и они РАЗНЫЕ:

1. **Мера** (`spa_core.analytics.advantage_persistence`) — считает ли она эпизоды
   так, как объявлено, и отличимы ли три её исхода. Эту половину построила мёртвая
   сессия #1322; здесь она перенесена байт в байт по смыслу и перемерена.
2. **Дверь носителя** (`expected_persistence_of_the_day`) — ADVISORY-форма, которую
   задали ADR-1174/1175: пункт §34, которого запись решения не несёт полем,
   производит модуль, и дверь у него ОДНА на двух потребителей. Вариант #1322 правил
   писателя ДЕНЕЖНОЙ записи (предмет №1 ADR-285) — и это ровно причина, по которой
   он не уехал; форма здесь другая, а мера та же.
3. **Проба приёмки** (`cio_report_item_has_producer_and_reaches:Expected_persistence`)
   — контроль В ОБЕ СТОРОНЫ по правилу `.claude/rules/acceptance.md` п. 3: зелена на
   ЦЕЛОМ контуре и красна на КАЖДОМ порванном звене, с НАЗВАННЫМ звеном. Своей пробы
   этот пункт НЕ заводит: она написана ADR-1174 с ярлыком ВХОДОМ, и близнец был бы
   вторым объявлением одного вопроса.

Сцены — одноразовые каталоги; живое `data/` не читается ни одной из них.
"""
from __future__ import annotations

import ast
import json
import os
import tempfile
import unittest
from datetime import date
from unittest import mock
from pathlib import Path

from spa_core.analytics import advantage_persistence as ap
from spa_core.analytics import daily_report_census as drc
from spa_core.monitoring.card_acceptance import (
    NOT_SATISFIED,
    PROBES,
    SATISFIED,
    UNMEASURED,
)

#: Проба — ОБЩАЯ для производных пунктов §34 (ADR-1174), ярлык едет ей АРГУМЕНТОМ.
PROBE = "cio_report_item_has_producer_and_reaches"
#: Ярлык владельца с пробелом → `_` (так объявлено у самой пробы).
LABEL = "Expected_persistence"
#: Ярлык пункта, как он стои́т в примере владельца и в спецификации прибора.
ITEM = "Expected persistence"




def _row(day: str, gain: float, band: float = 0.5,
         pair: tuple[str, ...] = ("aave_v3", "compound_v3")) -> dict:
    """Строка ленты в той форме, в которой её пишет живой писатель."""
    return {"cycle_date": day, "gain_pp": gain, "required_gain_pp": band,
            "legs": [{"direction": "increase", "protocol": pair[0], "delta_usd": 15000.0},
                     {"direction": "decrease", "protocol": pair[1], "delta_usd": -15000.0}]}


def _days(*flags: bool, start: str = "2026-08-06", band: float = 0.5,
          pair: tuple[str, ...] = ("aave_v3", "compound_v3")) -> list[dict]:
    """Подряд идущие календарные дни: True — преимущество выше полосы, False — ниже."""
    first = date.fromisoformat(start)
    out = []
    for i, up in enumerate(flags):
        day = date.fromordinal(first.toordinal() + i).isoformat()
        out.append(_row(day, band + 0.1 if up else band - 0.1, band, pair))
    return out


class MeasureCountsEpisodesAsDeclared(unittest.TestCase):
    """Мера считает то, что объявила, — и ни одного дня сверху."""

    def test_median_is_taken_over_uncensored_episodes_only(self):
        # Эпизоды: [2] у края (ЛЕВАЯ цензура — в медиану не идёт), затем [1], [3], [2].
        # Нецензурированных РОВНО три: ниже порога `MIN_EPISODES` медианы нет вовсе, и
        # проверять её ЗНАЧЕНИЕ было бы не на чем (первая редакция сцены на этом и
        # покраснела — верно).
        rows = _days(True, True, False, True, False, True, True, True, False,
                     True, True, False)
        v = ap.measure(rows)
        same = v["axes"]["same_legs"]
        self.assertEqual(same["episodes"], 4, same)
        self.assertEqual(same["left_censored"], 1, same)
        self.assertEqual(same["uncensored"], 3, same)
        self.assertEqual(sorted(same["lengths"]), [1, 2, 3], same)
        # ЗНАЧЕНИЕ, а не только население: без этой строки мутант «медиана →
        # максимум» выживал — сцена проверяла, ЧТО сложено, и не проверяла, КАК.
        self.assertEqual(same["days"], 2.0, f"медиана [1, 2, 3] равна 2,0: {same}")
        self.assertEqual(same["max_days"], 3.0, same)
        self.assertEqual(v["population"]["days_with_advantage"], 8, v["population"])

    def test_edge_episode_is_censored_not_counted_short(self):
        """Эпизод у ПРАВОГО края тоже цензурирован: он мог продолжиться завтра."""
        rows = _days(False, True, False, True, False, True, True)
        v = ap.measure(rows)
        same = v["axes"]["same_legs"]
        self.assertEqual(same["right_censored"], 1, same)
        self.assertNotIn(2, same["lengths"],
                         "длина эпизода у края НЕ является истинной — в медиану он не идёт")

    def test_a_calendar_gap_bounds_the_episode_and_is_named(self):
        """Пропущенный день ОБРЫВАЕТ эпизод: один он был или два — лентой не решается."""
        rows = _days(False, True, True, True, False)
        dropped = [r for r in rows if r["cycle_date"] != "2026-08-08"]   # дыра внутри эпизода
        v = ap.measure(dropped)
        same = v["axes"]["same_legs"]
        self.assertGreaterEqual(same["gap_bounded"], 1, same)
        self.assertEqual(v["population"]["calendar_gaps"], 1, v["population"])
        self.assertEqual(same["days"], None,
                         "обе половины оборванного эпизода цензурированы — медианы нет")
        self.assertIn("нецензурированных эпизодов", str(same["reason"]))

    def test_same_legs_is_the_lower_end_and_a_leg_change_starts_a_new_episode(self):
        """Смена хода — НОВЫЙ эпизод по нижней оси и ПРОДОЛЖЕНИЕ по верхней."""
        a = ("aave_v3", "compound_v3")
        b = ("maple", "sdai")
        rows = (_days(False, True, True, pair=a)
                + _days(True, True, False, start="2026-08-09", pair=b))
        v = ap.measure(rows)
        lo = v["axes"]["same_legs"]["lengths"]
        hi = v["axes"]["any_advantage"]["lengths"]
        self.assertEqual(sorted(lo), [2, 2], f"нижняя ось делит эпизод сменой хода: {lo}")
        self.assertEqual(sorted(hi), [4], f"верхняя ось его не делит: {hi}")
        self.assertEqual(v["days"], v["axes"][ap.PUBLISHED_AXIS]["days"],
                         "публикуется НИЖНИЙ конец вилки")

    def test_the_published_end_is_never_the_longer_one(self):
        """Вилка меряется там, где ОБА конца набрали порог эпизодов.

        Сцена нарочно длинная: при коротком населении один конец честно отвечает
        «НЕ ИЗМЕРЕНО», и вилки нет ВОВСЕ — это верный ответ меры, но о порядке
        концов он ничего не говорит, и проверять порядок на нём нельзя.
        """
        a = ("aave_v3", "compound_v3")
        b = ("maple", "sdai")
        rows: list[dict] = []
        day = 6
        for i in range(6):   # шесть пар соседних дней, ход меняется ВНУТРИ каждой
            rows += _days(True, pair=a, start=f"2026-08-{day:02d}")
            rows += _days(True, pair=b, start=f"2026-08-{day + 1:02d}")
            rows += _days(False, start=f"2026-08-{day + 2:02d}")
            day += 3
        rows = _days(False) + rows + _days(False, start=f"2026-08-{day:02d}")
        v = ap.measure(rows)
        self.assertIsNotNone(v["fork"], f"оба конца обязаны быть измерены: {v['axes']}")
        self.assertLessEqual(v["fork"][0], v["fork"][1],
                             f"публикуемый конец НЕ ВПРАВЕ быть длиннее: {v['fork']}")
        self.assertEqual(v["days"], v["fork"][0])

    def test_band_is_read_from_the_row_not_hardcoded(self):
        """Полоса берётся ИЗ СТРОКИ: тот же разрыв выше одной полосы и ниже другой."""
        same_gain = 0.30
        wide = [_row(d, same_gain, band=0.50) for d in
                ("2026-08-06", "2026-08-07", "2026-08-08", "2026-08-09", "2026-08-10")]
        narrow = [_row(d, same_gain, band=0.10) for d in
                  ("2026-08-06", "2026-08-07", "2026-08-08", "2026-08-09", "2026-08-10")]
        self.assertEqual(ap.measure(wide)["population"]["days_with_advantage"], 0)
        self.assertEqual(ap.measure(narrow)["population"]["days_with_advantage"], 5)

    def test_the_band_is_inclusive_exactly_as_the_gate_is(self):
        """Разрыв, РАВНЫЙ полосе, — преимущество ЕСТЬ: тот же `>=`, что у гейта.

        Без этой сцены мутант «`>=` → `>`» выживал: строитель дней никогда не ставил
        разрыв РОВНО на полосу. Граница несущая — это дословно условие
        `gain_above_band` аллокатора.
        """
        exact = [_row(d, 0.5, band=0.5) for d in
                 ("2026-08-06", "2026-08-07", "2026-08-08", "2026-08-09", "2026-08-10")]
        self.assertEqual(ap.measure(exact)["population"]["days_with_advantage"], 5,
                         "равенство полосе — преимущество ЕСТЬ (граница инклюзивна)")
        below = [_row(d, 0.4999, band=0.5) for d in
                 ("2026-08-06", "2026-08-07", "2026-08-08", "2026-08-09", "2026-08-10")]
        self.assertEqual(ap.measure(below)["population"]["days_with_advantage"], 0)

    def test_the_day_is_taken_by_its_last_record_not_the_first(self):
        """Внутри дня цикл пишет не раз, и итог дня — ПОСЛЕДНИЙ его вердикт.

        Без этой сцены мутант «брать ПЕРВУЮ запись дня» выживал: у всех прежних сцен
        на день приходилась РОВНО ОДНА строка, и первая совпадала с последней.
        """
        rows = _days(False, False, False)
        rows.insert(1, _row("2026-08-07", 0.9))        # ранний прогон дня: преимущество ЕСТЬ
        v = ap.measure(rows)
        self.assertEqual(v["population"]["ledger_days"], 3, v["population"])
        self.assertEqual(v["population"]["days_with_advantage"], 0,
                         "последний вердикт дня говорит «ниже полосы» — он и есть итог")

    def test_leg_order_in_the_record_is_not_part_of_the_move_identity(self):
        """Порядок ног — свойство ПИСАТЕЛЯ, не хода: иначе один ход читался бы как два.

        Без этой сцены мутант «не сортировать пару ног» выживал, а вред его идёт в
        ОПАСНУЮ сторону: эпизоды дробились бы, и нижний конец вилки занижался молча.
        """
        straight = _days(False, True, True, True, False)
        flipped = [dict(r) for r in straight]
        flipped[2] = dict(flipped[2], legs=list(reversed(flipped[2]["legs"])))
        self.assertEqual(ap.measure(straight)["axes"]["same_legs"]["lengths"],
                         ap.measure(flipped)["axes"]["same_legs"]["lengths"],
                         "перестановка ног в записи РАЗДРОБИЛА эпизод — это дефект")

    def test_a_hole_in_the_record_is_not_a_day_without_advantage(self):
        """Строка без обязательного поля ОТБРАСЫВАЕТСЯ с причиной, а не удлиняет эпизод."""
        rows = _days(False, True, True, True, False)
        rows[2] = {"cycle_date": rows[2]["cycle_date"], "gain_pp": None,
                   "required_gain_pp": 0.5, "legs": []}
        v = ap.measure(rows)
        self.assertEqual(v["rows_skipped"], 1, v)
        self.assertTrue(any("gain_pp" in r for r in v["skipped_reasons"]), v["skipped_reasons"])
        self.assertEqual(v["population"]["calendar_gaps"], 1,
                         "отброшенная строка оставляет РАЗРЫВ, а не непрерывный эпизод")

    def test_too_few_episodes_is_unmeasured_never_zero_days(self):
        v = ap.measure(_days(False, True, False))
        self.assertIsNone(v["days"])
        self.assertIn("< 3", str(v["unmeasured"]))
        self.assertNotEqual(v["days"], 0.0, "ноль дней означал бы «не держится», чего не мерили")

    def test_empty_and_unreadable_ledgers_are_unmeasured_with_a_reason(self):
        for rows, what in (([], "пустая лента"),
                           ([{"cycle_date": "нет-такой-даты", "gain_pp": 1.0,
                              "required_gain_pp": 0.5}], "дата не разбирается"),
                           (["не словарь"], "строка не словарь")):
            v = ap.measure(rows)
            self.assertIsNone(v["days"], what)
            self.assertTrue(v["unmeasured"], f"{what}: причина обязана быть названа")

    def test_advantage_absent_today_is_said_out_loud(self):
        """Иначе владелец прочитал бы срок жизни того, чего сегодня нет."""
        rows = _days(False, True, False, True, True, False, True, False)
        v = ap.measure(rows)
        self.assertFalse(v["advantage_today"])
        self.assertIn("когда оно появляется", ap.basis(v)["advantage_today_note"])

    def test_the_measure_has_no_clock_door(self):
        """Контроль претензии `FROZEN-DATE-OK: injected-clock` — ПРОГОНОМ, а не запиской.

        У меры нет входа `now` и нет обращения к часам: вердикт об одной и той же
        ленте обязан быть ПОБАЙТОВО одним и тем же при любом календаре хоста.
        Проверяется двумя способами сразу: вердикт сверяется сам с собой под
        подменённым `TZ`, и в исходном тексте модуля не должно быть ни одной двери
        к стенным часам.
        """
        rows = _days(False, True, True, False, True, False, True, True, True, False)
        first = json.dumps(ap.measure(rows), sort_keys=True, default=str)
        saved = os.environ.get("TZ")
        try:
            os.environ["TZ"] = "Pacific/Kiritimati"   # +14, другой календарный день
            again = json.dumps(ap.measure(rows), sort_keys=True, default=str)
        finally:
            if saved is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = saved
        self.assertEqual(first, again, "вердикт зависит от календаря хоста — это бомба")
        src = Path(ap.__file__).read_text(encoding="utf-8")
        for door in ("datetime.now", "date.today", "time.time", "utcnow"):
            self.assertNotIn(door, src, f"у меры появилась дверь к стенным часам: {door}")



def _full_ledger(start: str = "2026-08-06") -> list:
    """Лента, на которой мера ОТВЕЧАЕТ: эпизодов хватает на медиану.

    Последняя строка дополнена полями, которые печатает живой писатель CIO-секции, —
    иначе сцена мерила бы не доходимость пункта, а умение отчёта собраться вообще.
    """
    rows = _days(False, True, True, False, True, False, True, True, True, False,
                 start=start)
    last = dict(rows[-1])
    last.update({"verdict": "HOLD", "reasons": ["gain_below_band"], "cost_usd": 36.0,
                 "payback_days": 111.68, "capital_usd": 100000.0,
                 "book_id": "conservative", "generated_at": "2026-12-02T07:00:16+00:00",
                 "book_apy_pp": 3.93592, "target_apy_pp": 4.05358,
                 "target_allocation": {"aave_v3": 15.0, "Cash": 85.0},
                 "target_positions": {"aave_v3": 15000.0},
                 "expected_incremental_return_usd": {"7d": -33.74}})
    return rows[:-1] + [last]


def _forked_ledger() -> list:
    """Лента, у которой концы вилки СТРОГО различны (нижний 1, верхний 2).

    Нужна там, где предмет — ВЫБОР конца: на сцене с равными концами мутация
    «печатать верхний» неотличима от верного кода по построению, и именно так M22
    выжил в первом прогоне. Предпосылка (строгое различие) ПРОВЕРЯЕТСЯ в тесте, а
    не предполагается: сойдись концы — тест обязан сказать это вслух, а не молча
    зазеленеть.
    """
    a = ("aave_v3", "compound_v3")
    b = ("maple", "sdai")
    rows: list = []
    day = 6
    for _ in range(6):   # ход меняется ВНУТРИ каждой пары дней
        rows += _days(True, pair=a, start=f"2026-08-{day:02d}")
        rows += _days(True, pair=b, start=f"2026-08-{day + 1:02d}")
        rows += _days(False, start=f"2026-08-{day + 2:02d}")
        day += 3
    rows = _days(False) + rows + _days(False, start=f"2026-08-{day:02d}")
    last = dict(rows[-1])
    last.update({"verdict": "HOLD", "reasons": ["gain_below_band"], "cost_usd": 36.0,
                 "payback_days": 111.68, "capital_usd": 100000.0, "book_id": "conservative",
                 "generated_at": "2026-12-02T07:00:16+00:00"})
    return rows[:-1] + [last]


class DoorIsTheOnlyCarrierAndKeepsItsThirdOutcome(unittest.TestCase):
    """Дверь носителя: ADVISORY-форма ADR-1174/1175, три исхода различимы."""

    def test_the_door_answers_exactly_what_the_measure_answers(self):
        """Своей копии правила у двери НЕТ: число обязано быть РАВНО мере."""
        rows = _full_ledger()
        doc = ap.expected_persistence_of_the_day(rows[-1], rows)
        self.assertEqual(doc["kind"], ap.DOOR_MEASURED, doc)
        self.assertEqual(doc[ap.DOOR_VALUE_KEY], ap.measure(rows)["days"])
        self.assertEqual(doc["number_kind"], ap.NUMBER_KIND)
        self.assertEqual(doc["basis"]["owner_ingredient"], ap.OWNER_INGREDIENT)

    def test_no_ledger_is_a_named_third_outcome_never_zero_days(self):
        doc = ap.expected_persistence_of_the_day({"cycle_date": "2026-08-06"}, None)
        self.assertEqual(doc["kind"], "unmeasured")
        self.assertIsNone(doc[ap.DOOR_VALUE_KEY],
                          "ноль дней был бы утверждением, которого мера не делала")
        self.assertIn("не передали", doc["reason"])

    def test_an_empty_ledger_is_unmeasured_and_says_so(self):
        doc = ap.expected_persistence_of_the_day(None, [])
        self.assertEqual(doc["kind"], "unmeasured")
        self.assertIsNone(doc[ap.DOOR_VALUE_KEY])
        self.assertIn("пуста", doc["reason"])

    def test_a_short_ledger_carries_the_reason_of_the_measure_not_of_the_door(self):
        rows = _days(True, True)
        doc = ap.expected_persistence_of_the_day(rows[-1], rows)
        self.assertEqual(doc["kind"], "unmeasured")
        self.assertEqual(doc["reason"], ap.measure(rows)["unmeasured"],
                         "дверь пересказала причину вместо того, чтобы отдать причину меры")

    def test_two_readers_disagreeing_about_today_is_a_refusal_not_a_quiet_fix(self):
        """Несущая половина: разойдись потребители в «сегодня» — печатали бы РАЗНОЕ.

        Один и тот же ярлык у владельца и в приборе обязан означать один день. Дверь
        не выбирает, кто прав, и не правит вход молча: она ОТКАЗЫВАЕТ с названной
        причиной (класс «одно значение, набранное дважды», ADR-774).
        """
        rows = _full_ledger()
        doc = ap.expected_persistence_of_the_day(rows[0], rows)
        self.assertEqual(doc["kind"], "unmeasured")
        self.assertIsNone(doc[ap.DOOR_VALUE_KEY])
        self.assertIn("не совпала", doc["reason"])

    def test_the_door_speaks_the_word_the_census_waits_for(self):
        """Контракт сверяется ПРОГОНОМ: разойдись слова — пункт молча стал бы «не измерен»."""
        self.assertEqual(ap.DOOR_MEASURED, drc.DERIVED_MEASURED)

    def test_the_census_reads_the_value_by_the_key_the_door_declares(self):
        self.assertEqual(drc.ITEM_SPEC[ITEM][drc.DERIVED_VALUE_KEY], ap.DOOR_VALUE_KEY)

    def test_the_number_kind_is_the_canonical_modelled_not_an_observation(self):
        """Род числа сверяется с КАНОНИЧЕСКИМ словарём, а не сам с собой.

        Первая редакция этого файла проверяла `doc["number_kind"] == ap.NUMBER_KIND`
        и `ap.NUMBER_KIND in line` — обе строки ТАВТОЛОГИЧНЫ: перепиши константу на
        `"measurement"`, и обе остались бы зелёными. Мутация M05 это и показала,
        ВЫЖИВ. Утверждение ADR-1176 именно такое: число ВЫВЕДЕНО, а не наблюдено, —
        и проверяется оно против словаря родов (`scripts/build_site_numbers.py`,
        ADR-580 §C2), который объявлен НЕ здесь.
        """
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_bsn_kinds", Path(ap.__file__).resolve().parents[2]
            / "scripts" / "build_site_numbers.py")
        assert spec and spec.loader
        bsn = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bsn)
        self.assertIn(ap.NUMBER_KIND, bsn.KINDS,
                      f"род не из канонического словаря {bsn.KINDS}")
        self.assertEqual(ap.NUMBER_KIND, bsn.MODELLED)
        self.assertNotEqual(ap.NUMBER_KIND, bsn.MEASUREMENT,
                            "медиана эпизодов есть вывод о популяции, а не наблюдение дня")

    def test_the_measure_never_touches_the_money_path_writer(self):
        """Поле в запись решения НЕ дописывается (предмет №1 ADR-285).

        Это и есть разница между этой доставкой и вариантом мёртвой сессии #1322:
        тот правил писателя денежной записи и поэтому уехать не мог. Сторож смотрит
        БАЙТЫ модуля: ввоз писателя здесь означал бы возвращение той формы.
        """
        src = Path(ap.__file__).read_text(encoding="utf-8")
        self.assertNotIn("import allocation_rationale", src)
        self.assertNotIn("from spa_core.paper_trading", src)
        self.assertFalse(hasattr(ap, "PERSISTENCE_FIELD"),
                         "ярлык поля записи — признак прежней формы носителя")


class CensusGivesTheProducerTheWholeLedger(unittest.TestCase):
    """Проводка прибора §34: лента едет производителю ВХОДОМ, скаляр читается ключом."""

    def test_the_spec_declares_the_ledger_as_an_input(self):
        spec = drc.ITEM_SPEC[ITEM]
        self.assertEqual(spec["derived"],
                         ("spa_core.analytics.advantage_persistence",
                          "expected_persistence_of_the_day"))
        self.assertTrue(spec[drc.DERIVED_HISTORY])

    def test_the_item_is_produced_and_reaches_on_a_full_ledger(self):
        rows = _full_ledger()
        text = (f"{drc.OWNER_SECTION_TITLE}\n• Expected persistence: "
                f"{_writer_line(rows)}\n")
        r = drc.derived_item(drc.ITEM_SPEC[ITEM], rows[-1], text, ITEM, history=rows)
        self.assertEqual(r["kind"], "produced", r)
        self.assertIs(r["report_reach"], True, r)
        self.assertEqual(r["carrier"], "spa_core.analytics.advantage_persistence: "
                                       "expected_persistence_of_the_day")

    def test_a_prober_that_forgets_the_ledger_is_unmeasured_not_zero(self):
        """Дефект ПРОВОДКИ обязан быть отличим от ответа о мире (инв. #17)."""
        rows = _full_ledger()
        r = drc.derived_item(drc.ITEM_SPEC[ITEM], rows[-1], None, ITEM, history=None)
        self.assertEqual(r["kind"], drc.UNMEASURED)
        self.assertIn("дефект проводки", r["reason"])

    def test_a_boolean_is_not_a_number_of_days(self):
        """`True` прошло бы арифметику и напечаталось бы как «1 день»."""
        spec = dict(drc.ITEM_SPEC[ITEM])
        spec["derived"] = (__name__, "_door_returning_true")
        spec[drc.DERIVED_HISTORY] = False
        r = drc.derived_item(spec, {}, None, ITEM)
        self.assertEqual(r["kind"], drc.UNMEASURED)
        self.assertIn("числа «days» не отдал", r["reason"])

    def test_a_measured_answer_without_the_scalar_is_unmeasured(self):
        spec = dict(drc.ITEM_SPEC[ITEM])
        spec["derived"] = (__name__, "_door_returning_no_value")
        spec[drc.DERIVED_HISTORY] = False
        r = drc.derived_item(spec, {}, None, ITEM)
        self.assertEqual(r["kind"], drc.UNMEASURED)
        self.assertIn("числа «days» не отдал", r["reason"])

    def test_the_items_declared_kind_is_the_series_kind_not_an_expectation(self):
        """Род, объявленный ПРИБОРОМ, тоже сверяется не сам с собой.

        Мутация M19 (`number_kind` → `NUMBER_EXPECTATION`) ВЫЖИЛА в первом прогоне:
        ни одна проверка не говорила, КАКОЙ род у пункта объявлен, — а это утверждение
        о провенансе, которое читает владелец (ADR-580 §C2). «Ожидание T0 из
        evidenced-ставок дня» и «выведено из НАБЛЮДЁННОЙ ленты дней» — разные
        утверждения, и первое о этом пункте ЛОЖНО.
        """
        kind = drc.ITEM_SPEC[ITEM]["number_kind"]
        self.assertEqual(kind, drc.NUMBER_DERIVED_SERIES)
        self.assertNotEqual(kind, drc.NUMBER_EXPECTATION)
        self.assertNotEqual(kind, drc.NUMBER_DERIVED,
                            "«из долей ОДНОЙ записи» и «из ряда дней» — разный провенанс")
        self.assertIn(ap.NUMBER_KIND, kind,
                      "род производителя обязан быть НАЗВАН в роде, который печатает прибор")

    def test_the_scalar_shape_does_not_steal_the_pairs_shape(self):
        """Третья форма не ломает первые две: «Risk» по-прежнему читается парами."""
        self.assertNotIn(drc.DERIVED_VALUE_KEY, drc.ITEM_SPEC["Risk"])
        self.assertNotIn(drc.DERIVED_VALUE_KEY, drc.ITEM_SPEC["Confidence"])


def _door_returning_true(record):
    return {"kind": drc.DERIVED_MEASURED, "days": True}


def _door_returning_no_value(record):
    return {"kind": drc.DERIVED_MEASURED, "pairs": {"a": 1}}


def _writer_line(rows: list) -> str:
    from spa_core.telegram.reports import daily as DAILY
    return DAILY._cio_persistence(rows[-1], rows)


class ReportWriterPrintsTheProducerAndNothingOfItsOwn(unittest.TestCase):
    """Писатель отчёта: ПЕЧАТАЕТ число производителя, своего не считает."""

    def test_the_printed_number_is_the_producers_number(self):
        rows = _full_ledger()
        line = _writer_line(rows)
        days = ap.expected_persistence_of_the_day(rows[-1], rows)[ap.DOOR_VALUE_KEY]
        self.assertIn(f"{days:,.2f}".replace(",", " ").replace(".", ","), line)
        self.assertIn(ap.NUMBER_KIND, line, "род числа обязан быть виден владельцу")

    def test_the_printed_value_is_the_lower_end_not_the_upper(self):
        """Предмет — ВЫБОР конца, и сцена обязана концы РАЗЛИЧАТЬ.

        Мутация M22 («печатать верхний конец») ВЫЖИЛА в первом прогоне, потому что на
        прежней сцене концы вилки СОВПАДАЛИ — различить верный код от мутанта было
        нечем по построению. Направление ошибки здесь несущее: завысив устойчивость,
        мера склоняла бы к сделке.
        """
        rows = _forked_ledger()
        doc = ap.expected_persistence_of_the_day(rows[-1], rows)
        lo, hi = doc["basis"]["fork_days"]
        self.assertIsNotNone(hi)
        self.assertLess(lo, hi, "ПРЕДПОСЫЛКА сцены не обеспечена: концы вилки равны, "
                                "и выбор конца этой сценой не мерится вовсе")
        line = _writer_line(rows)
        lo_ru = f"{lo:,.2f}".replace(",", " ").replace(".", ",")
        hi_ru = f"{hi:,.2f}".replace(",", " ").replace(".", ",")
        self.assertTrue(line.startswith(lo_ru), f"напечатан не НИЖНИЙ конец: {line}")
        self.assertIn(hi_ru, line, "верхний конец обязан быть ВИДЕН рядом, а не скрыт")

    def test_the_upper_end_of_the_fork_is_printed_next_to_it(self):
        """Без опоры строку можно прочитать как «преимущество живёт столько»."""
        rows = _full_ledger()
        line = _writer_line(rows)
        self.assertIn("верхний конец вилки", line)
        self.assertIn("НЕЦЕНЗУРИРОВАННЫХ", line)

    def test_no_advantage_today_is_said_out_loud(self):
        """Иначе владелец прочитал бы срок жизни того, чего сегодня нет."""
        rows = _full_ledger()
        self.assertFalse(rows[-1]["gain_pp"] >= rows[-1]["required_gain_pp"])
        self.assertIn("преимущества сегодня НЕТ", _writer_line(rows))

    def test_an_unmeasured_answer_prints_the_reason_not_the_no_producer_phrase(self):
        """«Нечем посчитать» и «никто не считает» — РАЗНЫЕ ответы владельцу."""
        from spa_core.telegram.reports import daily as DAILY
        rows = _days(True, True)
        line = DAILY._cio_persistence(rows[-1], rows)
        self.assertIn("НЕ ИЗМЕРЕНА", line)
        # Причина берётся у ПРОИЗВОДИТЕЛЯ, а не сверяется с литералом: литерал здесь
        # закреплял бы МОЮ догадку о том, какое звено порвётся на этой ленте, — и
        # первая редакция теста ошиблась ровно так (ждала «мало дней», а мера честно
        # ответила «мало нецензурированных эпизодов»). Предмет — что отчёт печатает
        # ЕЁ слова, а не свои.
        self.assertIn(ap.expected_persistence_of_the_day(rows[-1], rows)["reason"], line)
        self.assertNotIn(DAILY._CIO_NO_PRODUCER, line)

    def test_no_ledger_at_all_is_its_own_answer(self):
        from spa_core.telegram.reports import daily as DAILY
        self.assertIn("ленты решений нет", DAILY._cio_persistence(None, None))
        self.assertIn("ленты решений нет", DAILY._cio_persistence({"a": 1}, []))

    def test_the_writer_invents_no_number_of_its_own(self):
        """Своего счёта у отчёта нет ни одного: иначе у числа второе место."""
        from spa_core.telegram.reports import daily as DAILY
        src = Path(DAILY.__file__).read_text(encoding="utf-8")
        body = src.split("def _cio_persistence(")[1].split("\ndef ")[0]
        for forbidden in ("median", "statistics", "episodes(", "daily_states("):
            self.assertNotIn(forbidden, body,
                             f"писатель считает сам: {forbidden} — у числа второе место")

    def test_the_section_reads_the_ledger_through_one_door(self):
        """Два чтения одного файла дали бы двум пунктам РАЗНОЕ «сегодня»."""
        from spa_core.telegram.reports import daily as DAILY
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            rows = _full_ledger()
            (d / DAILY._CIO_RECORD_FILENAME).write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                encoding="utf-8")
            self.assertEqual(DAILY._cio_last_record(d), DAILY._cio_records(d)[-1])
            self.assertEqual(len(DAILY._cio_records(d)), len(rows))
        src = Path(DAILY.__file__).read_text(encoding="utf-8")
        self.assertEqual(src.count("_CIO_RECORD_FILENAME).read_text"), 1,
                         "у ленты внутри отчёта появилась вторая дверь чтения")


class _Scene:
    """Одноразовый каталог данных: контур ЗАМКНУТ настоящими приборами.

    Ни ленты, ни отчёта своей копии здесь нет — проба зовёт живой прибор §34, тот
    собирает отчёт живым сборщиком. Живое `data/` не читается ни одной сценой.
    """

    def __init__(self, tmp: str, rows: "list | None" = None):
        self.dir = Path(tmp) / "data"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.rows = _full_ledger() if rows is None else rows
        self.write(self.rows)

    def write(self, rows: list) -> None:
        (self.dir / "allocation_rationale_history.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
            encoding="utf-8")

    def probe(self):
        return PROBES[PROBE](LABEL, data_dir=str(self.dir))


class ProbeIsGreenOnTheWholeContourAndRedOnEachBrokenLink(unittest.TestCase):
    """Контроль пробы В ОБЕ СТОРОНЫ (`.claude/rules/acceptance.md` п. 3).

    Проба, которая только зелена, отвечает «что-то произошло». Поэтому каждое звено
    рвётся ОТДЕЛЬНО, и названо, ЧЕМ именно отличается ответ.
    """

    def test_whole_contour_is_satisfied_and_prints_its_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _Scene(tmp).probe()
            self.assertEqual(verdict, SATISFIED, why)
            self.assertIn("advantage_persistence", why, "производитель обязан быть НАЗВАН")
            self.assertIn("anchored", why, "способ получения улики обязан быть напечатан")

    def test_broken_link_ledger_too_short_is_unmeasured_not_a_refusal(self):
        """«Нечем мерить» и «пункт не исполнен» — РАЗНЫЕ ответы (инв. #17)."""
        with tempfile.TemporaryDirectory() as tmp:
            verdict, why = _Scene(tmp, rows=_days(True, True)).probe()
            self.assertEqual(verdict, UNMEASURED, why)
            self.assertIn("эпизод", why)

    def test_broken_link_producer_not_importable(self):
        """Производителя не ввезли ⇒ НЕ ИЗМЕРЕНО, а не «производителя нет»."""
        spec = dict(drc.ITEM_SPEC[ITEM])
        spec["derived"] = ("spa_core.analytics.no_such_producer_1176", "door")
        r = drc.derived_item(spec, {}, None, ITEM, history=_full_ledger())
        self.assertEqual(r["kind"], drc.UNMEASURED)
        self.assertIn("не ввезён", r["reason"])

    def test_broken_link_report_prints_a_different_number(self):
        """Доходимость судится РЕНДЕРОМ значения: чужое число улики не даёт."""
        rows = _full_ledger()
        text = f"{drc.OWNER_SECTION_TITLE}\n• Expected persistence: 999,00 дн\n"
        r = drc.derived_item(drc.ITEM_SPEC[ITEM], rows[-1], text, ITEM, history=rows)
        self.assertEqual(r["kind"], "produced")
        self.assertIsNot(r["report_reach"], True, r)

    def test_broken_link_the_label_alone_does_not_reach(self):
        """Ярлык без числа — не улика: иначе «дошло» означало бы «слово напечатано»."""
        rows = _full_ledger()
        text = f"{drc.OWNER_SECTION_TITLE}\n• Expected persistence: —\n"
        r = drc.derived_item(drc.ITEM_SPEC[ITEM], rows[-1], text, ITEM, history=rows)
        self.assertIsNot(r["report_reach"], True, r)

    def test_the_probe_is_narrower_than_the_s50_criterion_and_says_so(self):
        """Мерка ОДНОГО пункта критерием свода не является: §50 — конъюнкция по 13."""
        self.assertFalse(hasattr(PROBES[PROBE], "s50_criterion"))
        self.assertEqual(len(drc.OWNER_ITEMS), drc.OWNER_ITEMS_DECLARED)


class TheReportAsksWhichAxisItPublishesInsteadOfKnowingIt(unittest.TestCase):
    """Класс ADR-1313 у §34: вердикт оси объявлен — спрашивает ли его ЧИТАТЕЛЬ.

    Производитель объявляет ось публикации полем ``published_axis`` и в вердикте,
    и в основании. Писатель отчёта доставал опору ЖЁСТКИМ ИНДЕКСОМ
    ``basis["same_legs"]``, то есть ЗНАЛ ответ вместо того, чтобы его спросить.
    Пока обе стороны совпадают, строка верна — и ровно поэтому дефект зелен: он
    виден только на сцене, где производитель публикует ДРУГУЮ ось, а такой сцены
    не было ни одной.

    Сцены различают мир СТРОГО: на `_forked_ledger` опоры осей РАЗНЫЕ
    (нецензурированных 11 из 12 против 5 из 6), и предпосылка это ПРОВЕРЯЕТ, а не
    предполагает — сойдись числа, тест обязан сказать это вслух (урок M22).
    """

    def _line_and_rows(self, axis: str):
        """Строка пункта на ленте вилки при ОБЪЯВЛЕННОЙ производителем оси ``axis``.

        Ось подменяется ЕДИНСТВЕННЫМ установщиком с возвратом (`patch.object`):
        прямое присваивание атрибуту модуля пережило бы сцену и заглушило бы
        соседа по процессу (§ «СОСЕД ПО ПРОЦЕССУ», `.claude/rules/deployment.md`).
        """
        rows = _forked_ledger()
        with mock.patch.object(ap, "PUBLISHED_AXIS", axis):
            doc = ap.expected_persistence_of_the_day(rows[-1], rows)
            basis = doc["basis"]
            self.assertEqual(basis["published_axis"], axis)
            lo_row, hi_row = basis["same_legs"], basis["any_advantage"]
            self.assertNotEqual(
                (lo_row["uncensored"], lo_row["episodes"]),
                (hi_row["uncensored"], hi_row["episodes"]),
                "ПРЕДПОСЫЛКА сцены не обеспечена: опоры осей СОВПАЛИ, и выбор оси "
                "этой сценой не мерится вовсе")
            return _writer_line(rows), basis

    def test_the_basis_rows_stand_under_their_own_axis_names(self):
        """Опора лежит под именем СВОЕЙ оси, а не под ярлыком «публикуемая».

        Прежняя редакция `basis()` клала `axes[PUBLISHED_AXIS]` под ключ `same_legs`,
        и у читателя, спросившего ОБЪЯВЛЕННУЮ ось, выходила опора СОСЕДНЕЙ: словарь
        расходился со своим же полем `published_axis` молча. Сегодня обе стороны
        совпадают по совпадению — эта сцена и есть то единственное место, где
        совпадение перестаёт быть защитой.
        """
        rows = _forked_ledger()
        with mock.patch.object(ap, "PUBLISHED_AXIS", "any_advantage"):
            verdict = ap.measure(rows)
            got = ap.basis(verdict)
        for axis in ap.AXES:
            self.assertIn(axis, got, f"опоры оси «{axis}» в основании НЕТ ВОВСЕ")
            self.assertEqual(got[axis]["uncensored"], verdict["axes"][axis]["uncensored"],
                             f"опора оси «{axis}» подменена опорой соседней")
        self.assertNotEqual(got["same_legs"]["uncensored"],
                            got["any_advantage"]["uncensored"],
                            "ПРЕДПОСЫЛКА сцены не обеспечена: опоры осей совпали")

    def _number_and_support_share_one_axis(self, line: str, row: dict) -> None:
        """ЧИСЛО и ОПОРА обязаны быть с ОДНОЙ оси — это и есть предмет владельца.

        Разойдись они (число одной оси, счёт эпизодов другой), строка осталась бы
        внешне исправной: оба числа настоящие, ярлык один, и перемерить нечем.
        """
        shown = f"{row['days']:,.2f}".replace(",", " ").replace(".", ",")
        self.assertTrue(line.startswith(shown),
                        f"напечатано число НЕ той оси, чья опора рядом: {line}")

    def test_the_support_belongs_to_the_axis_the_producer_declares(self):
        """Производитель публикует ВЕРХНЮЮ ось — опора обязана переехать вместе с ней."""
        line, basis = self._line_and_rows("any_advantage")
        mine, other = basis["any_advantage"], basis["same_legs"]
        self.assertIn(f"{mine['uncensored']} из {mine['episodes']}", line, line)
        self.assertIn("any_advantage", line, "ось обязана быть НАЗВАНА владельцу")
        self._number_and_support_share_one_axis(line, mine)
        self.assertNotIn(f"{other['uncensored']} из {other['episodes']}", line,
                         "напечатана опора СОСЕДНЕЙ оси — жёсткий индекс жив")

    def test_the_default_axis_is_the_reverse_half_of_the_same_claim(self):
        """Обратная половина: ось по умолчанию — НИЖНЯЯ, и опора у неё СВОЯ.

        Без этой половины мутация «всегда печатать верхнюю ось» выжила бы:
        утверждение «опора следует за объявлением» требует ОБОИХ направлений.
        """
        line, basis = self._line_and_rows("same_legs")
        mine, other = basis["same_legs"], basis["any_advantage"]
        self.assertIn(f"{mine['uncensored']} из {mine['episodes']}", line, line)
        self.assertIn("same_legs", line)
        self._number_and_support_share_one_axis(line, mine)
        self.assertNotIn(f"{other['uncensored']} из {other['episodes']}", line, line)

    def test_an_axis_named_without_its_row_is_a_named_reason(self):
        """Опора соседней оси опорой ЭТОЙ не является — подставить её нельзя."""
        from spa_core.telegram.reports import daily as DAILY
        axis, row, why = DAILY._cio_published_axis_row(
            {"published_axis": "same_legs", "any_advantage": {"uncensored": 5}})
        self.assertEqual(axis, "same_legs")
        self.assertEqual(row, {})
        self.assertIn("опоры под этим именем", str(why))
        # Опора НЕ ТОГО РОДА — тоже отсутствие опоры, а не опора: сними `kind=dict`,
        # и строка поехала бы владельцу с `.get` по строке, то есть исключением.
        axis, row, why = DAILY._cio_published_axis_row(
            {"published_axis": "same_legs", "same_legs": "одиннадцать из двенадцати"})
        self.assertEqual(axis, "same_legs")
        self.assertEqual(row, {})
        self.assertIn("опоры под этим именем", str(why))

    def test_an_undeclared_axis_is_its_own_reason_not_the_old_index(self):
        """«Поля нет» и «опоры нет» — РАЗНЫЕ ответы, и слова у них разные."""
        from spa_core.telegram.reports import daily as DAILY
        axis, row, why = DAILY._cio_published_axis_row(
            {"same_legs": {"uncensored": 11, "episodes": 12}})
        self.assertIsNone(axis, "оси не объявляли — выдумывать её нечем")
        self.assertEqual(row, {})
        self.assertIn("НЕ ОБЪЯВЛЕНА", str(why))
        self.assertNotIn("опоры под этим именем", str(why),
                         "две причины обязаны РАЗЛИЧАТЬСЯ: иначе assert по общему "
                         "слову тавтологичен и мутацию ветки не убивает")

    def test_a_basis_of_another_kind_is_unmeasured_never_a_crash(self):
        """Отчёт не вправе падать от чужой формы основания.

        Число или пробел в поле оси — НЕ ось: мусор в поле не есть замер (инв. #17,
        дословный контракт `observed`). Сними `kind=str` — и «ось «5»» поехала бы
        владельцу как объявленная, поэтому сцена требует именно ``axis is None``, а
        не просто пустую опору.
        """
        from spa_core.telegram.reports import daily as DAILY
        for bad in (None, "основание", 7, {}, {"published_axis": 5},
                    {"published_axis": "   "}, {"published_axis": True}):
            axis, row, why = DAILY._cio_published_axis_row(bad)
            self.assertIsNone(axis, f"ось выдумана из {bad!r}")
            self.assertEqual(row, {}, bad)
            self.assertIn("НЕ ОБЪЯВЛЕНА", str(why), bad)

    def test_the_line_names_the_missing_axis_instead_of_the_old_support(self):
        """Основание без оси ⇒ опора НЕ ИЗМЕРЕНА, а не «как раньше»."""
        from spa_core.telegram.reports import daily as DAILY
        rows = _forked_ledger()
        real = ap.expected_persistence_of_the_day(rows[-1], rows)
        mute = dict(real)
        mute["basis"] = {k: v for k, v in real["basis"].items() if k != "published_axis"}
        with mock.patch.object(ap, "expected_persistence_of_the_day",
                               lambda rec, hist: mute):
            line = DAILY._cio_persistence(rows[-1], rows)
        self.assertIn("опора НЕ ИЗМЕРЕНА", line, line)
        support = real["basis"]["same_legs"]
        self.assertNotIn(f"{support['uncensored']} из {support['episodes']}", line,
                         "опора напечатана при НЕ ОБЪЯВЛЕННОЙ оси — это и есть "
                         "жёсткий индекс под другим именем")

    def test_the_reader_indexes_no_axis_by_a_literal(self):
        """Мерка — AST, не подстрока: имена осей стоя́т в ПРОЗЕ того же файла.

        Положительный контроль: верни ``basis.get("same_legs")`` — тест краснеет.
        """
        from spa_core.telegram.reports import daily as DAILY
        tree = ast.parse(Path(DAILY.__file__).read_text(encoding="utf-8"))
        guarded = {"_cio_persistence", "_cio_published_axis_row"}
        found: list[str] = []
        for node in ast.walk(tree):
            if not (isinstance(node, ast.FunctionDef) and node.name in guarded):
                continue
            for inner in ast.walk(node):
                literals: list[str] = []
                if isinstance(inner, ast.Subscript) and isinstance(inner.slice, ast.Constant):
                    literals.append(inner.slice.value)
                elif (isinstance(inner, ast.Call)
                        and isinstance(inner.func, ast.Attribute)
                        and inner.func.attr == "get"):
                    literals += [a.value for a in inner.args
                                 if isinstance(a, ast.Constant)]
                found += [f"{node.name}:{lit}" for lit in literals
                          if isinstance(lit, str) and lit in ap.AXES]
        self.assertEqual(found, [], f"ось достают ЖЁСТКИМ ИНДЕКСОМ: {found}")

    def test_the_axis_is_asked_through_the_canonical_observed(self):
        """Обратная сторона: ключ обязан быть СПРОШЕН, а не просто не зашит.

        Без этой половины «ось не спрашивают вовсе» прошло бы предыдущий тест
        зелёным — предмет ADR-1313 ровно в этом и состоял.
        """
        from spa_core.telegram.reports import daily as DAILY
        tree = ast.parse(Path(DAILY.__file__).read_text(encoding="utf-8"))
        asked = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                 and n.func.id == "observed"
                 and any(isinstance(a, ast.Constant) and a.value == "published_axis"
                         for a in n.args)]
        self.assertTrue(asked, "ось публикации не спрашивается канонической `observed` "
                               "ни одним зовом — вердикт объявлен и не прочитан")



if __name__ == "__main__":  # pragma: no cover
    unittest.main()
