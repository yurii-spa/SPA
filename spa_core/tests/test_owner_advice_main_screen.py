#!/usr/bin/env python3
"""Сторож §36 ТЗ «Portfolio CIO»: пять выводов владельца ДОХОДЯТ до основного экрана.

Авария, которую воспроизводит этот файл (замер прибора §36 на живом состоянии
2026-12-02, ADR-1166 → ADR-1167): объявлено **9** выводов основного экрана,
производится **7**, а на самом экране стояло **2**. Пять остальных — «что система
предлагает сделать», «Потенциальная доходность», «Сколько это даст», «Сколько
стоит», «Когда окупится» — лежали в ленте решений и доходили до «Подробнее» и до
дашборда, то есть ровно форма ADR-808: объяснение доходит до СОСЕДА, но не до того,
кому адресовано. Это ДОХОДИМОСТЬ, а не форма строки, и CRITICAL §36 был про неё.

Что здесь закреплено, и ПОЧЕМУ именно так
=========================================
1. **Проводка меряется на НАСТОЯЩЕМ сборщике** — одноразовый ``data/`` и живой
   ``build_headline_message``. У сцены есть ОБРАТНАЯ половина: та же сцена БЕЗ
   блока обязана дать «не доходит». Проверка, никогда не видевшая настоящей
   поломки, — украшение (`.claude/rules/deployment.md`).
2. **Ярлык объявлен ОДИН раз, у писателя** (``owner_words.SCREEN_LABELS``), и это
   утверждение МЕРИТСЯ: подмени ярлык у двери — изменится НАПЕЧАТАННАЯ строка.
   Набрать ярлык здесь второй раз значило бы завести копию, которая разойдётся
   молча («одно значение, набранное ДВАЖДЫ, расходится молча»).
3. **Ярлык НЕ понижает порог точной оси** (инв. #16). Порядок осей несущий: сперва
   точный рендер, и только там, где его нет ВОВСЕ, — привязка к ярлыку. Сцена с
   числом ≥3 значащих цифр обязана отвечать осью ``precise`` ДАЖЕ при наличии
   ярлыка; сдвинь ворота — и вердикты, уже измеренные точной осью, стали бы
   отвечать о другом.
4. **Три исхода различимы у КАЖДОЙ меры** (инв. #17). У двери вердикта: перевод ·
   ОТКАЗ («слово есть, перевода нет») · НЕ ИЗМЕРЕНО («вердикта нет»), и различает
   их ПРИЧИНА, а не пустота. У привязки прибора: число у ярлыка найдено · ярлык
   есть, равного числа НЕТ (измеренное «не доходит») · ярлыка нет — НЕ ИЗМЕРЕНО.
   «Ярлыка нет» и «двери ярлыков нет» — тоже РАЗНЫЕ ответы с разными причинами.
5. **Внутреннее слово не теряется, а переезжает.** ``HOLD`` на основном экране
   запрещён §36 и там его нет ни одним вхождением; в «Подробнее» он остаётся — это
   ЗАМЕР того же прогона, а не обещание.

Время в этом файле — ВХОД (``now=`` у сборщика), литеральных дат нет вовсе.
"""
from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spa_core.analytics import owner_ui_census as ouc
from spa_core.telegram.reports import daily, owner_words

#: Момент замера — ВХОД сцены, а не часы машины (`.claude/rules/deployment.md`
#: § «Время в тестах»): закреплены обе стороны — и момент, и содержимое сцены.
SCENE_NOW = dt.datetime(2026, 12, 2, 6, 0, tzinfo=dt.timezone.utc)

#: Запись решения в той форме, в которой её напечатал живой писатель 2026-12-01
#: (значения скопированы из артефакта, не придуманы): именно на этих числах замер
#: ADR-1166 нашёл «на основном экране 2 из 7».
LIVE_RECORD = {
    "verdict": "HOLD",
    "target_apy_pp": 3.70961,
    "gain_pp": 0.00756,
    "cost_usd": 36.0,
    "payback_days": 1738.1,
    "book_apy_pp": 3.70205,
    "mode": "paper",
}
#: Как владелец читает КАЖДОЕ из этих чисел на экране. Это НЕ копия ярлыков (их
#: держит дверь) — это рендеры ЧИСЕЛ, и они обязаны найтись в видимом тексте.
LIVE_TOKENS = ("3,71", "0,008", "36,00", "1 738,1")

#: ИЗМЕРЕННЫЙ размер компактной формы заголовка на ЖИВОМ каталоге данных. Объявлен
#: здесь, чтобы «бюджета хватает» было УТВЕРЖДЕНИЕМ, а не следствием того, что проверки
#: относительны самому порогу (мутант «порог обратно 900» так и выжил).
#:
#: Замер #1316: 929 знаков с ПЯТЬЮ выводами §36 (порог тогда поднят 900 → 1000).
#: Замер #1324 (ADR-1173): **989** знаков с ДЕВЯТЬЮ — добавились «После хода» и
#: «Решение дня», запас при пороге 1000 упал до ОДИННАДЦАТИ знаков, и порог поднят
#: 1000 → 1100 (инв. #16, запись в журнале недели).
LIVE_COMPACT_CHARS = 989

#: НЕЗАВИСИМОЕ объявление ярлыков — КОНТРОЛЬ проводки, а не второй источник: тест
#: ниже требует, чтобы НАПЕЧАТАННАЯ строка менялась вместе с дверью, поэтому
#: разойтись с ней молча этот кортеж не может (он сверяется и напрямую).
#: Два последних ярлыка приехали с ADR-1173 (цикл #1324) ВМЕСТЕ с производителями
#: двух последних выводов §36 — ровно тем порядком, который этот кортеж и сторожит:
#: ярлык объявлен у двери, а независимое объявление правится ОСОЗНАННО, одной правкой,
#: а не подтягивается под дверь.
SCREEN_LABELS_DECLARED = (
    ("Что система предлагает сделать", "Сейчас советует"),
    ("Потенциальная доходность", "Расчётный потолок"),
    ("Сколько это даст", "Выигрыш от хода"),
    ("Сколько стоит", "Стоимость хода"),
    ("Когда окупится", "Срок окупаемости"),
    ("Изменится ли риск", "После хода"),
    ("Нужна ли моя реакция", "Решение дня"),
)


def _scene(tmp: Path, *, record: "dict | None" = None, ledger: bool = True) -> Path:
    """Одноразовый ``data/`` с лентой решений. Живое ``data/`` не трогается ничем."""
    ddir = tmp / "data"
    ddir.mkdir(parents=True, exist_ok=True)
    (ddir / "system_health.json").write_text(
        json.dumps({"overall_status": "OK", "checks": {}}), encoding="utf-8")
    if ledger:
        rec = dict(LIVE_RECORD if record is None else record)
        (ddir / "allocation_rationale_history.jsonl").write_text(
            json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
    return ddir


def _headline(ddir: Path) -> str:
    """Заголовок ЖИВЫМ сборщиком — своей сборки у теста нет."""
    return daily.build_headline_message({}, ddir)


class TheFiveOutputsReachTheMainScreen(unittest.TestCase):
    """Положительный контроль + его ОБРАТНАЯ половина."""

    def test_every_number_and_the_verdict_word_are_on_the_main_screen(self):
        with tempfile.TemporaryDirectory() as td:
            head = _headline(_scene(Path(td)))
        for token in LIVE_TOKENS:
            with self.subTest(token=token):
                self.assertIn(token, head, f"число {token!r} до основного экрана "
                                           f"владельца не доходит")
        self.assertIn("оставить как есть", head,
                      "вердикт словом владельца на основной экран не доходит")

    def test_the_same_scene_WITHOUT_the_block_is_red(self):
        """Обратная половина: снятый блок обязан УБРАТЬ эти числа с экрана.

        Без неё зелёный предыдущего теста мог бы держаться на чужой строке
        заголовка, а не на блоке совета.
        """
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            with mock.patch.object(daily, "_advice_lines", lambda *a, **k: []):
                head = _headline(ddir)
        for token in LIVE_TOKENS:
            with self.subTest(token=token):
                self.assertNotIn(token, head,
                                 f"число {token!r} на экране и БЕЗ блока совета — "
                                 f"значит сцена мерит не блок")
        self.assertNotIn("оставить как есть", head)

    def test_the_rate_is_marked_annual(self):
        """Ставка без периода — намерение, а не число (`.claude/rules/site-numbers.md`)."""
        with tempfile.TemporaryDirectory() as td:
            lines = daily._advice_lines(_scene(Path(td)))
        rate_line = next(ln for ln in lines if "3,71" in ln)
        self.assertIn("годовых", rate_line,
                      "ставка напечатана без периода — она обязана быть помечена годовой")


class TheInternalWordDoesNotLeakButIsNotLost(unittest.TestCase):
    """§36: ``HOLD`` на основном экране запрещён — и при этом не потерян."""

    def test_the_verdict_word_of_the_record_is_absent_from_the_main_screen(self):
        with tempfile.TemporaryDirectory() as td:
            head = _headline(_scene(Path(td)))
        self.assertNotIn("HOLD", head)
        hits = {c: h for c, h in ouc.detect_classes(head)["hits"].items() if h}
        self.assertEqual(hits, {}, f"блок совета принёс запрещённый класс на экран: {hits}")

    def test_the_measure_of_this_scene_is_alive(self):
        """Положительный контроль мерки: тот же детектор на том же месте НАХОДИТ
        слово. Без него зелёный выше значил бы «детектор всегда молчит»."""
        hits = {c: h for c, h in ouc.detect_classes("вердикт HOLD")["hits"].items() if h}
        self.assertTrue(hits, "детектор §36 не видит внутреннее слово — мерка мертва")


class TheVerdictDoorHasThreeOutcomes(unittest.TestCase):
    """инв. #17: перевод · ОТКАЗ · НЕ ИЗМЕРЕНО, и различает их ПРИЧИНА."""

    def test_a_known_word_is_translated(self):
        word, why = owner_words.verdict_for_owner("HOLD")
        self.assertEqual(word, "оставить как есть")
        self.assertIsNone(why)

    def test_an_unknown_word_is_refused_with_its_own_reason(self):
        word, why = owner_words.verdict_for_owner("REBALANCE_NOW")
        self.assertIsNone(word)
        self.assertIn("внутренним словом", why or "")

    def test_no_verdict_at_all_gives_a_DIFFERENT_reason(self):
        """«Слова нет» и «перевода нет» — два разных ответа. Совпади причины —
        владелец не узнал бы, молчит запись или молчит словарь."""
        _w1, why_absent = owner_words.verdict_for_owner(None)
        _w2, why_unknown = owner_words.verdict_for_owner("REBALANCE_NOW")
        self.assertIn("вердикта в записи нет", why_absent or "")
        self.assertNotEqual(why_absent, why_unknown)

    def test_an_EMPTY_verdict_is_absent_and_not_unknown(self):
        """Пустая строка — «вердикта НЕТ», а не «слова нет в словаре» (инв. #17).

        Сцену нашёл мутационный прогон #1316: мутант `if verdict is None:` (без
        проверки на пустоту) ВЫЖИЛ, потому что пустую строку не подавал никто, —
        а под ним две причины СЛИВАЛИСЬ, и владелец не узнал бы, молчит запись
        или молчит словарь.
        """
        word, why = owner_words.verdict_for_owner("")
        self.assertIsNone(word)
        self.assertIn("вердикта в записи нет", why or "")
        _w, why_unknown = owner_words.verdict_for_owner("REBALANCE_NOW")
        self.assertNotEqual(why, why_unknown)
        for blank in ("   ", "\n", "\t"):
            with self.subTest(blank=repr(blank)):
                _w2, why2 = owner_words.verdict_for_owner(blank)
                self.assertEqual(why2, why)

    def test_another_spelling_is_refused(self):
        """Словарь объявляет НАПИСАНИЕ записи; ошибаться дверь обязана в сторону
        отказа, иначе `hold` из чужого кода проехало бы переводом."""
        word, why = owner_words.verdict_for_owner("hold")
        self.assertIsNone(word)
        self.assertIsNotNone(why)

    def test_the_refusal_reaches_the_screen_as_a_NAMED_unmeasured(self):
        with tempfile.TemporaryDirectory() as td:
            rec = dict(LIVE_RECORD, verdict="REBALANCE_NOW")
            lines = daily._advice_lines(_scene(Path(td), record=rec))
        joined = "\n".join(lines)
        self.assertIn("не измерено", joined)
        self.assertNotIn("REBALANCE_NOW", joined,
                         "внутреннее слово уехало на экран через ветку отказа")


class AbsentProducersAreWordsNotZeros(unittest.TestCase):
    """инв. #17: «производителя нет» есть ОТДЕЛЬНОЕ значение, а не ноль."""

    def test_a_missing_number_is_a_word(self):
        with tempfile.TemporaryDirectory() as td:
            rec = {k: v for k, v in LIVE_RECORD.items() if k != "cost_usd"}
            lines = daily._advice_lines(_scene(Path(td), record=rec))
        cost_line = next(ln for ln in lines if "Стоимость хода" in ln)
        self.assertIn("нет производителя", cost_line)
        self.assertNotIn("0,00", cost_line, "отсутствующая стоимость напечатана нулём")

    def test_no_ledger_is_one_signal_line_not_silence(self):
        with tempfile.TemporaryDirectory() as td:
            lines = daily._advice_lines(_scene(Path(td), ledger=False))
        self.assertEqual(len(lines), 1)
        self.assertIn("не измерено", lines[0])

    def test_the_unmeasured_branch_does_not_name_the_artifact(self):
        """§36: имя артефакта — запрещённый класс; владельцу нужна ЛЕНТА РЕШЕНИЙ."""
        with tempfile.TemporaryDirectory() as td:
            lines = daily._advice_lines(_scene(Path(td), ledger=False))
        hits = {c: h for c, h in ouc.detect_classes(lines[0])["hits"].items() if h}
        self.assertEqual(hits, {}, f"ветка «не измерено» принесла класс: {hits}")
        self.assertNotIn("allocation_rationale_history", lines[0])


class TheLabelHasExactlyOneSource(unittest.TestCase):
    """Ярлык объявлен у двери; копии здесь нет, и это ИЗМЕРЕНО подменой."""

    def test_the_printed_label_follows_the_door(self):
        patched = (("Сколько стоит", "Цена хода"),)
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            with mock.patch.object(owner_words, "SCREEN_LABELS", patched):
                lines = daily._advice_lines(ddir)
        joined = "\n".join(lines)
        self.assertIn("Цена хода 36,00 $", joined,
                      "писатель печатает ярлык НЕ от двери — значит у ярлыка две копии")
        self.assertNotIn("Стоимость хода", joined)

    def test_an_output_without_a_declared_label_prints_no_nameless_number(self):
        """Ярлыка нет ⇒ числа нет: безымянное число привязать не к чему (docs/37)."""
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            with mock.patch.object(owner_words, "SCREEN_LABELS", ()):
                lines = daily._advice_lines(ddir)
        joined = "\n".join(lines)
        for token in LIVE_TOKENS:
            with self.subTest(token=token):
                self.assertNotIn(token, joined)

    def test_a_technical_label_is_refused_by_the_door_not_printed(self):
        """Дверь слов владельца стои́т и на пункте: протечь ключу протокола нечем."""
        patched = (("Сколько стоит", "Стоимость compound_v3"),)
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            with mock.patch.object(owner_words, "SCREEN_LABELS", patched):
                lines = daily._advice_lines(ddir)
        joined = "\n".join(lines)
        self.assertNotIn("compound_v3", joined)
        self.assertIn("техническими словами", joined)

    def test_the_vocabulary_matches_its_independent_declaration(self):
        self.assertEqual(tuple(owner_words.SCREEN_LABELS), SCREEN_LABELS_DECLARED,
                         "ярлыки основного экрана изменились: это решение, и оно "
                         "обязано приехать вместе с правкой ЭТОЙ строки")


class TheProberReadsTheLabelFromTheSameDoor(unittest.TestCase):
    """Прибор §36 ввозит ярлык у писателя; своей копии у него нет."""

    @staticmethod
    def _row(text: str, *, output: str = "Сколько стоит"):
        carriers = {"records": [dict(LIVE_RECORD)]}
        return ouc.measure_outputs(carriers, {}, text, None, None, None)["outputs"][output]

    def test_a_number_at_its_label_is_a_measured_YES(self):
        row = self._row("Стоимость хода 36,00 $")
        ev = row["main_reach_evidence"]
        self.assertIs(row["main_reach"], True)
        self.assertEqual(ev["how"], "anchored")
        self.assertEqual(ev["token"], "36,00")

    def test_a_label_with_no_equal_number_is_a_measured_NO(self):
        """Второй исход: ярлык есть, равного числа нет — это «не доходит», а не
        «не измерено». Слей их — и дефект экрана стал бы неотличим от слепоты."""
        row = self._row("Стоимость хода 99,00 $")
        self.assertIs(row["main_reach"], False)

    def test_without_a_label_the_answer_is_unmeasured_not_false(self):
        with mock.patch.object(ouc, "_screen_label", lambda _name: None):
            row = self._row("Стоимость хода 36,00 $")
        self.assertIsNone(row["main_reach"],
                          "без ярлыка прибор ответил ВЕРДИКТОМ — «не измерено» выдано "
                          "за «не доходит»")

    def test_a_missing_label_DOOR_is_unmeasured_with_ITS_OWN_reason(self):
        """«Ярлыка у вывода нет» и «двери ярлыков нет» — РАЗНЫЕ ответы (инв. #17)."""
        with mock.patch.object(ouc, "_screen_label", None), \
             mock.patch.object(ouc, "SCREEN_LABEL_REASON", "дверь ярлыков не ввезена: сцена"):
            label, reason = ouc.screen_label("Сколько стоит")
            row = self._row("Стоимость хода 36,00 $")
        self.assertIsNone(label)
        self.assertIn("не ввезена", reason or "")
        self.assertIn("не ввезена", row["main_reach_evidence"].get("reason") or "",
                      "причина отсутствия ДВЕРИ до улики не доезжает — читатель прочтёт "
                      "её как «ярлыка нет по построению»")

    def test_a_door_that_raises_is_unmeasured_and_the_prober_survives(self):
        def boom(_name):
            raise RuntimeError("дверь упала")
        with mock.patch.object(ouc, "_screen_label", boom):
            label, reason = ouc.screen_label("Сколько стоит")
        self.assertIsNone(label)
        self.assertIn("отказала", reason or "")

    def test_the_precise_axis_is_NOT_shifted_by_the_label(self):
        """инв. #16: ворота не сдвинуты. Число с ≥3 значащими цифрами обязано
        отвечать ТОЧНОЙ осью даже при наличии ярлыка — иначе правка переписала бы
        вердикты, уже измеренные прежней мерой."""
        row = self._row("Расчётный потолок 3,71 % годовых",
                        output="Потенциальная доходность")
        self.assertIs(row["main_reach"], True)
        self.assertEqual(row["main_reach_evidence"]["how"], "precise")

    def test_the_label_is_not_asked_of_the_details_surface(self):
        """Ярлык объявлен для ОСНОВНОГО экрана. Спрашивать им «Подробнее» (там
        подписи английские, §34) значило бы утверждать о чужой поверхности."""
        carriers = {"records": [dict(LIVE_RECORD)]}
        row = ouc.measure_outputs(carriers, {}, "Стоимость хода 36,00 $",
                                   "Стоимость хода 36,00 $", None, None)["outputs"]["Сколько стоит"]
        self.assertIsNone(row["details_reach"])
        self.assertIn("не назван", row["details_reach_evidence"].get("reason") or "")

    def test_a_label_and_its_reason_are_never_both_present(self):
        """Эквивалентность мутанта ИЗМЕРЕНА, а не выведена из чтения кода.

        Мутационный прогон #1316: мутант `if label_reason:` (без `label is None`)
        ВЫЖИЛ. Он ЭКВИВАЛЕНТЕН, и держится это на свойстве двери: `screen_label`
        возвращает либо `(ярлык, None)`, либо `(None, причина)` — оба НЕ-`None`
        недостижимы по построению. Свойство ЗАПИНОВАНО здесь: сделай его
        достижимым, и ветвь перестанет быть эквивалентной, а тест покраснеет.
        """
        for name in ouc.OWNER_OUTPUTS:
            with self.subTest(output=name):
                label, reason = ouc.screen_label(name)
                self.assertTrue(label is None or reason is None,
                                f"у {name!r} ярлык И причина оба названы: {label!r} / {reason!r}")
        with mock.patch.object(ouc, "_screen_label", None), \
             mock.patch.object(ouc, "SCREEN_LABEL_REASON", "сцена: двери нет"):
            label, reason = ouc.screen_label("Сколько стоит")
        self.assertIsNone(label)
        self.assertIsNotNone(reason)

    def test_the_prober_names_the_label_it_used(self):
        row = self._row("Стоимость хода 36,00 $")
        self.assertEqual(row["screen_label"], "Стоимость хода")


class TheHeadlineBudgetIsMeasuredNotAssumed(unittest.TestCase):
    """Блок совета обязан УМЕЩАТЬСЯ, а не выживать за счёт усечения чужих строк."""

    def test_every_form_stays_within_the_budget(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            head = _headline(ddir)
            for compact in (False, True):
                with self.subTest(compact=compact):
                    msg = daily._compose_headline({}, ddir, compact=compact)
                    self.assertLessEqual(
                        len(daily._drop_trailing_lines(msg)
                            if len(msg) > daily.HEADLINE_MAX_CHARS else msg),
                        daily.HEADLINE_MAX_CHARS)
        self.assertLessEqual(len(head), daily.HEADLINE_MAX_CHARS)

    def test_the_block_survives_the_budget_on_a_live_shaped_scene(self):
        with tempfile.TemporaryDirectory() as td:
            head = _headline(_scene(Path(td)))
        self.assertIn("Что система советует", head,
                      "блок совета снят бюджетом — владелец не увидит его НИ В ОДИН день")

    def test_the_compact_form_is_SHORTER_than_the_full_one(self):
        """Компактная форма обязана схлопывать, а не повторять полную.

        Сцену нашёл мутационный прогон #1316: мутант «компактной формы НЕТ»
        (ветка возвращает то же, что полная) ВЫЖИЛ, потому что одноразовая сцена
        весит 765 знаков и до бюджета ей далеко — то есть ни одна сцена не
        спрашивала у функции её СОБСТВЕННЫЙ контракт.
        """
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            full = daily._advice_lines(ddir, compact=False)
            tight = daily._advice_lines(ddir, compact=True)
        self.assertLess(len(tight), len(full),
                        "компактная форма не короче полной — схлопывания не происходит")
        self.assertEqual(len(tight), 2, "компактная форма обязана быть ДВУМЯ строками")
        for token in LIVE_TOKENS:
            with self.subTest(token=token):
                self.assertIn(token, "\n".join(tight),
                              "схлопывание потеряло число — это потеря, а не компактность")

    def test_the_budget_exceeds_the_MEASURED_live_compact_size(self):
        """Бюджет объявлен НЕ на глаз: он больше ИЗМЕРЕННОГО живого размера.

        Замер #1316 на живом каталоге данных: компактная форма заголовка с пятью
        выводами весит **929** знаков. При прежнем пороге 900 `_drop_trailing_lines`
        снимал бы последнюю строку трека КАЖДОЕ утро — именно это и потребовало
        поднять порог 900 → 1000, а затем 1000 → 1100 (инв. #16, журнал недели).

        Сцену нашёл тот же прогон: мутант «порог обратно 900» ВЫЖИЛ, потому что все
        проверки бюджета относительны самому порогу, а одноразовая сцена до него не
        дотягивает. Поэтому замер объявлен ЗДЕСЬ, НЕЗАВИСИМО: опусти порог — и это
        станет решением, которое обязано приехать вместе с правкой ЭТОЙ строки.
        """
        self.assertGreater(daily.HEADLINE_MAX_CHARS, LIVE_COMPACT_CHARS,
                           f"бюджет {daily.HEADLINE_MAX_CHARS} не покрывает измеренную "
                           f"живую компактную форму {LIVE_COMPACT_CHARS} — строку трека "
                           f"будет снимать каждое утро")

    def test_the_compact_form_keeps_every_label_with_its_number(self):
        """Склейка в одну строку привязку не рушит: сверяется РАВЕНСТВО у ярлыка."""
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            compact = "\n".join(daily._advice_lines(ddir, compact=True))
        carriers = {"records": [dict(LIVE_RECORD)]}
        rows = ouc.measure_outputs(carriers, {}, compact, None, None, None)["outputs"]
        for name in ("Сколько стоит", "Сколько это даст", "Потенциальная доходность",
                     "Когда окупится"):
            with self.subTest(output=name):
                self.assertIs(rows[name]["main_reach"], True)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
