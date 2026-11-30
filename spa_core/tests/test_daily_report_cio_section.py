"""CIO-секция утреннего отчёта (§34 приказа владельца «Portfolio CIO», ADR-1153).

Замер #1299 на живом каталоге данных (`spa_core.analytics.daily_report_census`):
из тринадцати пунктов секции производилось **8**, до владельца доходило **0**,
самой секции в отчёте не было вовсе — числа лежали в ленте решений и доходили до
дашборда, то есть дословная форма ADR-808 («доходит до дашборда, но не до
отчёта»). После правки доходит **5**, секция в отчёте есть.

Каждая проверка здесь — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ настоящего дефекта, найденного в
этом же цикле, а не украшение:

* `test_owner_section_title_is_one_substring` — первая редакция печатала
  `🧠 <b>Portfolio CIO</b>`: человек читает заголовок, а читатель БАЙТОВ его не
  видит, и прибор §34 честно отвечал «секции в отчёте нет» при полностью
  напечатанной секции. Тег внутри заголовка снова = красный тест;
* `test_item_without_a_producer_is_named_not_zeroed` — инв. #17: «никто не
  считает» обязано быть ОТДЕЛЬНЫМ значением, а не нулём и не пропуском строки;
* `test_section_does_not_compute_the_owner_numbers_nobody_sums` — отчёт, который
  посчитал бы доли в % или «Cash», стал бы ТРЕТЬИМ местом для чисел
  (`.claude/rules/site-numbers.md`);
* `test_produced_values_reach_by_the_census_own_door` — доходимость меряется
  ЧУЖОЙ дверью (`daily_report_census.value_reaches`), а не подстрокой своего
  выбора: своя мерка подтвердила бы свой же рендер по построению;
* `test_unreadable_ledger_is_a_signal_not_silence` и
  `test_the_digest_still_carries_the_parts_the_owner_told_us_to_keep` — отказ и
  сохранность существующих частей (владелец велел их СОХРАНИТЬ).

Время в фикстурах — относительное (`_freshness.ts`), литеральных дат нет:
секция о свежести не судит, но литеральная дата в фикстуре есть бомба
замедленного действия (`.claude/rules/deployment.md`).
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spa_core.analytics import daily_report_census as drc
from spa_core.telegram.reports import daily as rd
from spa_core.tests._freshness import ts


def _record(**over: object) -> dict:
    """Запись ленты решений — ТОЛЬКО поля, которые секция читает."""
    rec: dict = {
        "book_id": "conservative",
        "generated_at": ts(hours_ago=1),
        "book_apy_pp": 3.82467,
        "target_apy_pp": 3.832815,
        "gain_pp": 1.234567,
        "required_gain_pp": 0.5,
        "capital_usd": 100000.0,
        # Имена протоколов ЦЕЛИ и ПЛЕЧА намеренно РАЗНЫЕ: совпади они — дверь
        # `legs` нашла бы имя в строке «Target allocation», и мутация «печатать
        # плечо без имени протокола» выжила бы, ничего не сломав. Выжившая
        # мутация почти всегда есть дефект СЦЕНЫ (урок циклов #1202/#1217).
        "target_positions": {"maple": 15000.0, "yearn_v3": 25000.0},
        "verdict": "HOLD",
        "legs": [{"protocol": "aave_v3", "delta_usd": 15000.0, "direction": "increase"},
                 {"protocol": "compound_v3", "delta_usd": -15000.0, "direction": "decrease"}],
        "cost_usd": 361.25,
        "payback_days": 1613.26,
        "reasons": ["gain_below_band", "payback_too_long"],
    }
    rec.update(over)
    return rec


class _Scene:
    """Одноразовый каталог данных с лентой решений. Живое `data/` не трогается."""

    def __init__(self, *lines: object) -> None:
        self._tmp = TemporaryDirectory()
        self.ddir = Path(self._tmp.name)
        if lines:
            self.ddir.joinpath(rd._CIO_RECORD_FILENAME).write_text(
                "\n".join(json.dumps(ln, ensure_ascii=False) for ln in lines) + "\n",
                encoding="utf-8")

    def __enter__(self) -> "_Scene":
        return self

    def __exit__(self, *exc: object) -> None:
        self._tmp.cleanup()


class DailyReportCioSection(unittest.TestCase):

    def test_owner_section_title_is_one_substring(self) -> None:
        """Заголовок владельца — ОДНА подстрока, не разрезанная тегом."""
        with _Scene(_record()) as sc:
            text = rd._build_cio_section(sc.ddir)
        self.assertIn(drc.OWNER_SECTION_TITLE, text,
                      "заголовок §34 разрезан тегом: человек его читает, "
                      "читатель байтов — нет, и прибор ответит «секции нет»")

    def test_every_owner_item_has_a_line(self) -> None:
        """Все ТРИНАДЦАТЬ ярлыков владельца напечатаны — включая беспроизводительные."""
        with _Scene(_record()) as sc:
            text = rd._build_cio_section(sc.ddir)
        missing = [item for item in drc.OWNER_ITEMS if item not in text]
        self.assertEqual([], missing, f"пункты владельца пропущены: {missing}")

    def test_item_without_a_producer_is_named_not_zeroed(self) -> None:
        """Инв. #17: «никто не считает» — отдельное значение, не ноль.

        Контроль в обе стороны: у ОДНОЙ и той же сцены поле то есть, то нет, и
        ответ обязан РАЗЛИЧАТЬСЯ. Без обратной половины проверка зеленела бы и
        на коде, который печатает `нет производителя` всегда.
        """
        with _Scene(_record(payback_days=None)) as sc:
            without = rd._build_cio_section(sc.ddir)
        with _Scene(_record()) as sc:
            withval = rd._build_cio_section(sc.ddir)
        line = [ln for ln in without.splitlines() if ln.startswith("• Break-even")]
        self.assertEqual(1, len(line))
        self.assertIn(rd._CIO_NO_PRODUCER, line[0])
        self.assertNotIn("0,00", line[0], "отсутствие наблюдения напечатано НУЛЁМ")
        self.assertIn("1 613,26", withval, "значение из ленты не напечатано вовсе")

    def test_section_does_not_compute_the_owner_numbers_nobody_sums(self) -> None:
        """Отчёт не складывает то, чего не складывает носитель.

        Доля `aave_v3` была бы 15 % от капитала 100 000, а «Cash» — 60 000.
        Появись здесь любое из этих чисел — отчёт стал бы ТРЕТЬИМ местом для
        чисел, а его рендер перестал бы быть проекцией ленты.
        """
        with _Scene(_record()) as sc:
            text = rd._build_cio_section(sc.ddir)
        for computed in ("15 %", "15%", "60 000", "60000"):
            self.assertNotIn(computed, text,
                             f"секция ВЫЧИСЛИЛА {computed!r} — это третье место для чисел")
        self.assertIn(rd._CIO_NO_PRODUCER, [ln for ln in text.splitlines()
                                            if ln.startswith("• Target allocation")][0])

    def test_produced_values_reach_by_the_census_own_door(self) -> None:
        """Доходимость судится ЧУЖОЙ дверью, а не подстрокой своего выбора."""
        rec = _record()
        with _Scene(rec) as sc:
            text = rd._build_cio_section(sc.ddir)
        for key, kind in (("book_apy_pp", "rate"), ("target_apy_pp", "rate"),
                          ("gain_pp", "rate"), ("cost_usd", "money"),
                          ("payback_days", "days"), ("verdict", "word"),
                          ("legs", "legs")):
            with self.subTest(key=key):
                self.assertIs(True, drc.value_reaches(rec[key], kind, text),
                              f"значение {key} до читателя НЕ доходит")

    def test_absent_values_do_not_reach_by_the_same_door(self) -> None:
        """Обратная половина: чего в ленте НЕТ, та же дверь находить НЕ должна.

        Без неё проверка выше зеленела бы и на секции, печатающей все числа
        мира: «дверь что-то нашла» и «дверь нашла ИМЕННО это» — разные ответы.
        """
        with _Scene(_record()) as sc:
            text = rd._build_cio_section(sc.ddir)
        self.assertIs(False, drc.value_reaches(987.654, "money", text))
        self.assertIs(False, drc.value_reaches("REBALANCE", "word", text),
                      "словарь примера напечатан, хотя лента его не произносит")

    def test_the_section_renders_the_LAST_record_not_the_first(self) -> None:
        """Лента — ЖУРНАЛ: решение дня лежит в ПОСЛЕДНЕЙ строке.

        Сцена различающая намеренно: с одной записью мутация «брать первую»
        выжила бы, ничего не изменив, — выжившая мутация почти всегда есть
        дефект СЦЕНЫ, а не кода.
        """
        old, new = _record(payback_days=11.1111), _record(payback_days=2222.22)
        with _Scene(old, new) as sc:
            text = rd._build_cio_section(sc.ddir)
        self.assertIn("2 222,22", text, "напечатана НЕ последняя запись ленты")
        self.assertNotIn("11,11", text)

    def test_yield_gap_is_printed_next_to_the_threshold_that_explains_it(self) -> None:
        """Разрыв без порога — число без смысла.

        «0,008 пп» читается как «почти ноль» только рядом с порогом, который
        этот разрыв не прошёл; §-смысл приказа — «ПОНЯТНЫЙ Yield Gap», а не
        напечатанный. Порог берётся из той же записи (`required_gain_pp`), а не
        считается здесь.
        """
        rec = _record(gain_pp=1.234567, required_gain_pp=0.555)
        with _Scene(rec) as sc:
            line = [ln for ln in rd._build_cio_section(sc.ddir).splitlines()
                    if ln.startswith("• Yield gap")]
        self.assertEqual(1, len(line))
        self.assertIs(True, drc.value_reaches(rec["required_gain_pp"], "rate", line[0]),
                      "порог владельца рядом с разрывом не напечатан")

    def test_unreadable_ledger_is_a_signal_not_silence(self) -> None:
        """Ленты нет ⇒ строка-сигнал, а не пустота и не исключение."""
        with _Scene() as sc:
            text = rd._build_cio_section(sc.ddir)
        self.assertIn(drc.OWNER_SECTION_TITLE, text)
        self.assertIn("сигнал", text)
        with _Scene("не json вовсе") as sc:
            self.assertIn("сигнал", rd._build_cio_section(sc.ddir))

    def test_the_digest_still_carries_the_parts_the_owner_told_us_to_keep(self) -> None:
        """Владелец велел СОХРАНИТЬ существующие части: секция их не вытесняет."""
        with _Scene(_record()) as sc:
            before = rd.build_digest_message(data_dir=sc.ddir, drain=False)[0]
        self.assertIn(drc.OWNER_SECTION_TITLE, before)
        self.assertIn("SPA", before, "базовая сводка исчезла из подробностей")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
