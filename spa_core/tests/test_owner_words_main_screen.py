#!/usr/bin/env python3
"""Сторож §36 ТЗ «Portfolio CIO»: ОСНОВНОЙ экран владельца говорит ЕГО словами.

Авария, которую воспроизводит этот файл (замер прибора §36 на живом состоянии
2026-12-02, ADR-1166): в первом сообщении утреннего дайджеста стояли ТРИ
запрещённых владельцем отрезка, и все три пришли из одной строки надзора
аллокации — ``eligible`` (словарь оптимизатора), ``ECON-10`` (код правила),
``compound_v3`` (ключ протокола). Техническая личность находки при этом УЖЕ
лежала во втором сообщении («Подробнее»), то есть на основном экране она ничего
не добавляла — только протекала.

Что здесь закреплено, и ПОЧЕМУ именно так
=========================================
1. **Отношение двух списков — с ДВУХ сторон.** Дверь-производитель
   (:mod:`spa_core.telegram.reports.owner_words`) держит БЕЛЫЙ список слов
   владельца, прибор §36 (:mod:`spa_core.analytics.owner_ui_census`) — ЧЁРНЫЙ
   список форм. Это НЕ две копии одного значения: у них разный смысл и разное
   направление ошибки. Но отношение между ними есть утверждение, и оно меряется:
   ни одно слово владельца не смеет быть запрещённым классом, и ни один
   переводимый термин не смеет НЕ быть им (иначе перевод переписывает прозу без
   причины). Разойдись списки — краснеет ЭТОТ файл, а не владелец.
2. **Проводка меряется на НАСТОЯЩЕМ сборщике** — одноразовый ``data/``, в нём
   синтетическая находка надзора, и заголовок собирает живой
   ``build_headline_message``. У сцены есть ОБРАТНАЯ половина: та же сцена с
   ОБОЙДЁННОЙ дверью обязана дать запрещённый класс. Проверка, никогда не
   видевшая настоящей поломки, — украшение (`.claude/rules/deployment.md`).
3. **«Ничего не потеряно» — ЗАМЕР, а не обещание:** код правила и ключ протокола
   на том же прогоне обязаны найтись во ВТОРОМ сообщении.
4. **Три исхода двери различимы** (инв. #17): слова владельца · ОТКАЗ с
   НАЗВАННЫМ остатком · НЕ ИЗМЕРЕНО (строки нет). «Отказ» и «не измерено»
   нельзя различить по пустоте текста — различает остаток.

Время в этом файле — ВХОД (`now=` у сборщика), литеральных дат нет вовсе.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spa_core.analytics import owner_ui_census as ouc
from spa_core.telegram.reports import daily, owner_words

#: Проза находки ``ECON-10`` в той форме, в которой её напечатал живой
#: ``allocation_auditor`` 2026-12-02 (скопирована из артефакта, не придумана).
LIVE_DETAIL = ("доходность 2.95 % ниже медианы eligible-набора 4.37 % (9 пул(ов)), "
               "а доля 40.0% больше половины тир-потолка (20.0%)")
LIVE_RULE_ID = "ECON-10"
LIVE_SUBJECT = "compound_v3"
#: НЕЗАВИСИМОЕ объявление словаря слов владельца — КОНТРОЛЬ, а не копия.
#: Мутационный прогон №1 (ADR-1166) показал, зачем он нужен: мутанты «словарь
#: ПУСТ» и «тир-ярлыки убраны» ВЫЖИЛИ, потому что ни одна сцена не прогоняла
#: через дверь слово, которое владелец употребляет САМ, а список, прочитанный
#: из самого модуля, по построению краснеть не может — он меняется вместе с ним.
OWNER_LATIN_DECLARED = ("APY", "USD", "USDC", "NAV", "TVL", "SPA", "DeFi",
                        "T1", "T2", "T3", "L1", "L2",
                        # `paper` добавлен ADR-1167 НАМЕРЕННО (инв. #16, запись в
                        # журнале недели): владелец употребляет его САМ, и в своём
                        # же дайджесте — «💰 Бумажный трек (paper, капитал
                        # виртуальный)». Это токен ЧЕСТНОСТИ (инв. #8), и без него
                        # дверь отказывала бы ровно строке, объявляющей
                        # виртуальность капитала. Проверка «не запрещённый класс»
                        # его накрывает так же, как остальные.
                        "paper")

#: НЕЗАВИСИМОЕ объявление словаря ВЕРДИКТОВ (ADR-1167) — тот же контроль, что у
#: слов владельца, и по той же причине: список, прочитанный из самого модуля,
#: краснеть по построению не может. Источник каждого перевода обязан быть
#: ЗАПРЕЩЁННЫМ классом прибора §36 — иначе перевод переписывает прозу без причины.
VERDICT_WORDS_DECLARED = (("HOLD", "оставить как есть"), ("ACT", "переложить"))
#: Момент замера — ВХОД сцены, а не часы машины (`.claude/rules/deployment.md`
#: § «Время в тестах»): закреплены обе стороны — и момент, и содержимое сцены.
SCENE_NOW = dt.datetime(2026, 12, 2, 6, 0, tzinfo=dt.timezone.utc)


def _forbidden(text):
    """Запрещённые классы §36 в тексте — ОДНОЙ дверью прибора, своей копии нет."""
    r = ouc.detect_classes(text)
    return {cls: hits for cls, hits in r["hits"].items() if hits}


class OwnerLatinIsNotAForbiddenClass(unittest.TestCase):
    """Белый список производителя не может содержать того, что прибор запрещает."""

    def test_every_owner_word_is_clean_for_the_measure(self):
        for word in owner_words.OWNER_LATIN:
            with self.subTest(word=word):
                hits = _forbidden(f"доля {word} 1,0 % от книги")
                self.assertEqual(hits, {}, f"слово владельца {word!r} прибор §36 "
                                           f"считает запрещённым классом: {hits}")

    def test_the_vocabulary_matches_its_independent_declaration(self):
        self.assertEqual(tuple(owner_words.OWNER_LATIN), OWNER_LATIN_DECLARED,
                         "словарь слов владельца изменился: это решение, и оно "
                         "обязано приехать вместе с правкой ЭТОЙ строки")

    def test_every_declared_owner_word_passes_the_door(self):
        """Прогон через дверь, а не только сверка списка: иначе мутант «словарь
        пуст» снова выжил бы (замер №1 ADR-1166)."""
        for word in OWNER_LATIN_DECLARED:
            with self.subTest(word=word):
                shown, rest, why = owner_words.for_owner_screen(
                    f"пол {word} 5,0 % не пройден")
                self.assertEqual(rest, [], f"слово владельца {word!r} дверь "
                                           f"отказала: {why}")
                self.assertIsNotNone(shown)

    def test_another_spelling_of_an_owner_word_is_refused(self):
        """Словарь объявляет НАПИСАНИЕ: «apy» вместо «APY» — отказ, а не пропуск.

        Дверь обязана ошибаться в сторону отказа; регистронезависимая сверка
        открыла бы и `nav`/`spa` внутри чужих кодов.
        """
        shown, rest, _why = owner_words.for_owner_screen("ставка apy 5,0 %")
        self.assertIsNone(shown)
        self.assertEqual(rest, ["apy"])

    def test_the_measure_door_is_live_in_this_scene(self):
        """Положительный контроль мерки: тот же зов НА ТОМ ЖЕ месте находит класс.

        Без него зелёный предыдущего теста означал бы «детектор всегда молчит».
        """
        hits = _forbidden(f"доля {LIVE_SUBJECT} 1,0 % от книги")
        self.assertTrue(hits, "детектор прибора §36 не нашёл класс у ключа протокола — "
                              "мерка этого файла мертва, зелёный ничего не значит")


class EveryTranslatedTermIsForbidden(unittest.TestCase):
    """Переводить разрешено только то, что владелец видеть запретил."""

    def test_each_translation_source_is_a_forbidden_class(self):
        for src, dst in owner_words.TRANSLATIONS:
            with self.subTest(term=src):
                self.assertTrue(
                    _forbidden(f"медиана {src} 4,0 %"),
                    f"термин {src!r} переводится в {dst!r}, но запрещённым классом "
                    f"прибора §36 не является — перевод без причины")

    def test_the_longest_form_wins_and_leaves_no_dangling_tail(self):
        """Порядок переводов — НЕСУЩАЯ часть, и мутант это показал.

        Прогон №1 (ADR-1166): мутант «короткая форма раньше длинной» ВЫЖИЛ —
        латиницы он не оставляет, поэтому дверь его пропускает, а владелец
        читает «медианы разрешённых пулов-набора». Сцена требует ТЕКСТ, а не
        только отсутствие остатка.
        """
        shown, rest, _why = owner_words.for_owner_screen(
            "доходность 2.95 % ниже медианы eligible-набора 4.37 %")
        self.assertEqual(rest, [])
        self.assertIn("ниже медианы разрешённых пулов 4.37 %", shown or "")
        self.assertNotIn("-набора", shown or "")

    def test_the_translation_is_case_insensitive(self):
        """`Eligible` с большой буквы — тот же запрещённый класс (детектор прибора
        ищет его IGNORECASE), значит и перевод обязан быть регистронезависимым."""
        self.assertTrue(_forbidden("медиана Eligible-набора 4,0 %"))
        shown, rest, _why = owner_words.for_owner_screen("медиана Eligible 4,0 %")
        self.assertEqual(rest, [])
        self.assertIn("разрешённых пулов", shown or "")

    def test_each_verdict_source_is_a_forbidden_class(self):
        """§36 запретил внутренние состояния — переводим РОВНО их (ADR-1167)."""
        for src, dst in owner_words.VERDICT_WORDS:
            with self.subTest(verdict=src):
                self.assertTrue(
                    _forbidden(f"вердикт {src} принят"),
                    f"вердикт {src!r} переводится в {dst!r}, но запрещённым классом "
                    f"прибора §36 не является — перевод без причины")

    def test_no_verdict_translation_brings_a_new_forbidden_class(self):
        for src, dst in owner_words.VERDICT_WORDS:
            with self.subTest(verdict=src):
                hits = _forbidden(f"система советует {dst}")
                self.assertEqual(hits, {}, f"перевод {dst!r} сам несёт запрещённый "
                                           f"класс: {hits}")

    def test_the_verdict_vocabulary_matches_its_independent_declaration(self):
        self.assertEqual(tuple(owner_words.VERDICT_WORDS), VERDICT_WORDS_DECLARED,
                         "словарь вердиктов изменился: это решение, и оно обязано "
                         "приехать вместе с правкой ЭТОЙ строки")

    def test_no_translation_target_brings_a_new_forbidden_class(self):
        for src, dst in owner_words.TRANSLATIONS:
            with self.subTest(term=src):
                hits = _forbidden(f"медиана {dst} 4,0 %")
                self.assertEqual(hits, {}, f"перевод {dst!r} сам несёт запрещённый "
                                           f"класс: {hits}")


class TheDoorHasThreeOutcomes(unittest.TestCase):
    """инв. #17: слова владельца · ОТКАЗ с названным остатком · НЕ ИЗМЕРЕНО."""

    def test_owner_words_pass_with_no_leftover_and_no_reason(self):
        shown, rest, why = owner_words.for_owner_screen(LIVE_DETAIL)
        self.assertIsNotNone(shown)
        self.assertEqual(rest, [])
        self.assertIsNone(why)

    def test_an_unknown_latin_word_is_a_named_refusal(self):
        shown, rest, why = owner_words.for_owner_screen(
            "цепочка не объявлена у ethereum, потолок посчитать нечем")
        self.assertIsNone(shown)
        self.assertEqual(rest, ["ethereum"], "остаток обязан быть НАЗВАН, а не сосчитан")
        self.assertIn("ethereum", why or "")

    def test_absent_text_is_unmeasured_not_a_refusal(self):
        for empty in (None, "", "   "):
            with self.subTest(value=empty):
                shown, rest, why = owner_words.for_owner_screen(empty)
                self.assertIsNone(shown)
                self.assertEqual(rest, [], "«строки нет» — это НЕ ИЗМЕРЕНО, "
                                           "а не отказ с остатком")
                self.assertTrue(why)


class TheDoorChangesWordsAndNotNumbers(unittest.TestCase):
    """Третьего места для чисел дверь не заводит: цифры входа доезжают дословно."""

    def test_every_digit_run_of_the_input_survives(self):
        shown, _rest, _why = owner_words.for_owner_screen(LIVE_DETAIL)
        self.assertIsNotNone(shown)
        for number in re.findall(r"\d+(?:\.\d+)?", LIVE_DETAIL):
            with self.subTest(number=number):
                self.assertIn(number, shown or "")

    def test_the_live_prose_becomes_owner_clean(self):
        shown, _rest, _why = owner_words.for_owner_screen(LIVE_DETAIL)
        self.assertEqual(_forbidden(shown), {})

    def test_a_protocol_key_in_prose_becomes_its_owner_name(self):
        shown, rest, _why = owner_words.for_owner_screen(
            f"доля {LIVE_SUBJECT} 40,0 % против потолка 40 %",
            names={LIVE_SUBJECT: "Compound V3"})
        self.assertEqual(rest, [])
        self.assertIn("Compound V3", shown or "")
        self.assertNotIn(LIVE_SUBJECT, shown or "")


def _scene(tmp: Path, *, verdict="VIOLATION", rule_id=LIVE_RULE_ID,
           subject=LIVE_SUBJECT, detail=LIVE_DETAIL, unchecked=()):
    """Одноразовый ``data/`` с находкой надзора; живое ``data/`` не трогается."""
    ddir = tmp / "data"
    ddir.mkdir(parents=True, exist_ok=True)
    findings = [{"verdict": verdict, "rule_id": rule_id, "subject": subject,
                 "detail": detail}]
    findings += [{"verdict": "UNCHECKED", "rule_id": "CAP-13/14", "subject": s,
                  "detail": "посчитать нечем"} for s in unchecked]
    (ddir / "allocation_audit_daily.json").write_text(
        json.dumps({"findings": findings}, ensure_ascii=False), encoding="utf-8")
    (ddir / "adapter_status.json").write_text(json.dumps(
        {"adapters": {LIVE_SUBJECT: {"display_name": "Compound V3"}}},
        ensure_ascii=False), encoding="utf-8")
    return ddir


class TheWiringIsMeasuredOnTheRealBuilder(unittest.TestCase):
    """Дверь стоит в НАСТОЯЩЕМ сборщике заголовка, и у сцены есть обратная половина."""

    def test_the_headline_carries_no_forbidden_class(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            head = daily.build_headline_message({}, ddir)
        self.assertIn("Нарушение", head, "находка обязана остаться на экране — "
                                         "дверь гасит слова, а не факт")
        self.assertEqual(_forbidden(head), {})

    def test_the_same_scene_WITH_the_door_bypassed_is_red(self):
        """Обратная половина: без двери та же сцена даёт запрещённый класс.

        Это и есть доказательство, что предыдущий тест смотрит на нужное место.
        """
        class _Bypass:
            @staticmethod
            def for_owner_screen(text, *, names=None):
                return (None if text is None else
                        f"{text} ({LIVE_RULE_ID}, {LIVE_SUBJECT})"), [], None

            @staticmethod
            def owner_safe_subset(values, *, names=None):
                return [str(v) for v in values], []

        # ЕДИНСТВЕННЫЙ установщик с возвратом: подмена не переживает сцену
        # (`.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ»).
        with mock.patch.object(daily, "owner_words", _Bypass):
            with tempfile.TemporaryDirectory() as td:
                ddir = _scene(Path(td))
                head = daily.build_headline_message({}, ddir)
        self.assertTrue(_forbidden(head),
                        "сцена не воспроизводит аварию — зелёный соседнего теста пуст")

    def test_the_technical_identity_is_in_the_details_message(self):
        """«Ничего не потеряно» — ЗАМЕР: код и ключ обязаны быть во ВТОРОМ сообщении."""
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            head, details, _data = daily.build_digest_messages(
                None, data_dir=str(ddir), now=SCENE_NOW, drain=False)
        self.assertNotIn(LIVE_RULE_ID, head)
        self.assertNotIn(LIVE_SUBJECT, head)
        self.assertIsNotNone(details)
        self.assertIn(LIVE_RULE_ID, details or "")
        self.assertIn(LIVE_SUBJECT, details or "")

    def test_prose_that_stays_technical_is_named_and_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td), detail="цепочка не объявлена у ethereum")
            head = daily.build_headline_message({}, ddir)
        self.assertEqual(_forbidden(head), {})
        self.assertIn("Нарушение", head, "отказ двери гасит ПРОЗУ, а не находку: "
                                         "владелец обязан узнать, что нарушение есть")
        self.assertIn("подробност", head.lower())

    def test_an_owner_word_in_the_prose_reaches_the_headline(self):
        """Слово владельца внутри прозы находки обязано ДОЕХАТЬ до экрана."""
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td), detail="пол TVL 5,0 млн не пройден, доля T2 50,0 %")
            head = daily.build_headline_message({}, ddir)
        self.assertEqual(_forbidden(head), {})
        self.assertIn("пол TVL 5,0 млн не пройден", head)
        self.assertIn("T2", head)

    def test_the_screen_reads_the_live_protocol_names(self):
        """Карта имён — ВХОД этой строки, а не украшение.

        Прогон №1 (ADR-1166): мутант `names = {}` ВЫЖИЛ — ни одна сцена не
        подавала прозу, в которой стои́т ключ протокола, поэтому «карту не
        прочитали» было неотличимо от «карта не понадобилась».
        """
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td),
                          detail=f"доля {LIVE_SUBJECT} 40,0 % против потолка 40 %")
            head = daily.build_headline_message({}, ddir)
        self.assertEqual(_forbidden(head), {})
        self.assertIn("доля Compound V3 40,0 %", head)
        self.assertNotIn(LIVE_SUBJECT, head)

    def test_a_finding_without_prose_is_a_THIRD_outcome_on_the_screen(self):
        """ОТКАЗ и НЕ ИЗМЕРЕНО различимы и на экране, а не только у двери.

        Было бы проще напечатать обоим «названо техническими словами» — и это
        соврало бы владельцу о причине (инв. #17).
        """
        with tempfile.TemporaryDirectory() as td:
            lines = daily._oversight_lines(_scene(Path(td), detail=""))
            refused = daily._oversight_lines(
                _scene(Path(td), detail="цепочка не объявлена у ethereum"))
        self.assertTrue(any("словами оно не" in s for s in lines))
        self.assertFalse(any("названо техническими" in s for s in lines))
        self.assertTrue(any("названо техническими" in s for s in refused))

    def test_an_internal_subject_is_counted_and_a_russian_one_is_shown(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td), unchecked=("цепочки", "d5_code_integrity"))
            head = daily.build_headline_message({}, ddir)
        self.assertEqual(_forbidden(head), {})
        self.assertIn("цепочки", head)
        self.assertNotIn("d5_code_integrity", head)
        self.assertIn("и ещё 1", head, "скрытый предмет обязан быть СОСЧИТАН, "
                                       "а не умолчан")


class UnmeasuredBranchesDoNotLeakArtifactNames(unittest.TestCase):
    """Второй сайт того же класса, найденный МОИМ ЖЕ тестом, а не прозой заказа.

    На живом состоянии эти ветки молчат (артефакты есть), поэтому замер прибора
    показывал 0 — но стои́т артефакту пропасть, и на основной экран владельца
    уезжало имя файла (`system_health.json`), snake_case-идентификатор
    (`equity_curve`, `allocation_auditor`) или вообще произвольный текст
    исключения. «Красен сегодня» мерой класса не является.

    Третий исход при этом НЕ отменён (инв. #17): «не измерено» по-прежнему
    печатается — уходит из него только техническое ИМЯ.
    """

    def test_no_system_health_document_is_owner_clean_and_still_unmeasured(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = Path(td) / "data"
            ddir.mkdir(parents=True)
            line = daily._system_line(ddir)
        self.assertEqual(_forbidden(line), {})
        self.assertIn("не измерено", line)

    def test_no_audit_document_is_owner_clean_and_still_unmeasured(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = Path(td) / "data"
            ddir.mkdir(parents=True)
            lines = daily._oversight_lines(ddir)
        self.assertEqual(_forbidden("\n".join(lines)), {})
        self.assertTrue(any("не измерено" in s for s in lines))

    def test_one_bar_of_track_is_owner_clean_and_still_unmeasured(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = Path(td) / "data"
            ddir.mkdir(parents=True)
            lines = daily._changed_lines(ddir)
        self.assertEqual(_forbidden("\n".join(lines)), {})
        self.assertTrue(any("не измерено" in s for s in lines))

    def test_a_crashing_build_reports_the_fact_and_not_the_technical_text(self):
        """Текст исключения не ограничен ничем, поэтому идёт через ТУ ЖЕ дверь."""
        leak = "cannot read spa_core/analytics/x.py: policy_version HOLD"

        def _boom(*_a, **_kw):
            raise RuntimeError(leak)

        with mock.patch.object(daily, "_compose_headline", _boom):
            with tempfile.TemporaryDirectory() as td:
                ddir = Path(td) / "data"
                ddir.mkdir(parents=True)
                head = daily.build_headline_message({}, ddir)
        self.assertEqual(_forbidden(head), {})
        self.assertIn("не собрался", head)
        self.assertNotIn("policy_version", head)
        # Прогон №1 (ADR-1166): мутант «при отказе двери tail пустеет» ВЫЖИЛ —
        # сцена требовала только ФАКТ. Факт без АДРЕСА причины оставляет владельца
        # с «(заголовок не собрался: )» и никуда не ведёт.
        self.assertIn("журнале агента", head)

    def test_the_crash_scene_WITHOUT_the_door_is_red(self):
        """Обратная половина предыдущего: текст исключения ДЕЙСТВИТЕЛЬНО грязен."""
        self.assertTrue(_forbidden(
            "cannot read spa_core/analytics/x.py: policy_version HOLD"))


class EquivalentMutantsArePinnedNotExplained(unittest.TestCase):
    """ДВА мутанта прогона №1 оказались ЭКВИВАЛЕНТНЫМИ, и это ИЗМЕРЕНО перебором
    (8505 сличений, 189 карт имён × 45 текстов, расхождений 0), а не выведено из
    чтения кода. Держится равенство на ДВУХ свойствах — и эти свойства ПИНУЮТСЯ
    здесь: изменись любое, равенство придётся перемерить, а не донаследовать.

    * ``sorted(..., reverse=True)`` в ``_apply_names`` не несущий, ПОТОМУ ЧТО
      граница ``(?![\\w])`` не пускает короткий ключ внутрь длинного;
    * проверка ``human == key`` не несущая, ПОТОМУ ЧТО такая подстановка
      текстуально пуста, значит ``text != before`` ложно и разрешений нет.

    Ветви оставлены в коде намеренно: променять защиту на круглое число прогона
    значило бы снять её ради отчёта (урок ADR-1165).
    """

    def test_a_key_never_matches_inside_a_longer_identifier(self):
        for short, long in (("aave_v3", "aave_v3_core"), ("yearn", "yearn_v3"),
                            ("maple", "maple_finance")):
            with self.subTest(pair=(short, long)):
                shown, _rest, _why = owner_words.for_owner_screen(
                    f"пул {long} в книге", names={short: "Aave V3"})
                self.assertIsNone(shown, f"{short!r} подставился внутрь {long!r} — "
                                         f"граница слова сломана, равенство мутантов "
                                         f"надо ПЕРЕМЕРИТЬ")

    def test_a_display_name_equal_to_its_key_grants_nothing(self):
        shown, rest, _why = owner_words.for_owner_screen(
            "доля maple 20,0 %", names={"maple": "maple"})
        self.assertIsNone(shown, "имя, равное ключу, не является словом владельца")
        self.assertEqual(rest, ["maple"])


class GrantedProtocolNamesAreOwnerClean(unittest.TestCase):
    """Разрешение «имя протокола» не может протащить запрещённый класс."""

    def test_a_display_name_with_an_underscore_is_refused(self):
        shown, rest, _why = owner_words.for_owner_screen(
            f"доля {LIVE_SUBJECT} 40,0 %", names={LIVE_SUBJECT: "yearn_v3_vault"})
        self.assertIsNone(shown, "имя-идентификатор обязано ОТКАЗАТЬ, а не пройти")
        self.assertTrue(rest)

    def test_a_name_that_was_NOT_substituted_grants_nothing(self):
        """Разрешение даёт ПОДСТАНОВКА, а не наличие имени в карте.

        Мутант «granted заполняется без подстановки» выжил на прогонах №1 И №2:
        первая редакция сцены брала в прозе `ethereum` со строчной буквы, а
        сверка словаря ТОЧНАЯ, поэтому отказ случался по регистру и мутанта не
        различал — дефект был у СЦЕНЫ, и нашёл его второй прогон. Написание
        совпадает дословно: без гейта слово «Ethereum» из чужого имени открыло
        бы «Ethereum» в прозе, и утечка читалась бы как слово владельца.
        """
        shown, rest, _why = owner_words.for_owner_screen(
            "цепочка не объявлена у Ethereum",
            names={LIVE_SUBJECT: "Ethereum Mainnet"})
        self.assertIsNone(shown, "имя из карты не подставлялось — разрешать нечего")
        self.assertEqual(rest, ["Ethereum"])

    def test_granted_tokens_are_clean_for_the_measure(self):
        for human in ("Compound V3", "Morpho Steakhouse USDC", "Aave V3"):
            with self.subTest(name=human):
                shown, rest, _why = owner_words.for_owner_screen(
                    f"доля {LIVE_SUBJECT} 40,0 %", names={LIVE_SUBJECT: human})
                self.assertEqual(rest, [])
                self.assertEqual(_forbidden(shown), {})


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
