# -*- coding: utf-8 -*-
"""Батарея ЧЕТВЁРТОГО РОДА у второго знаменателя шага 0a (ADR-1374).

**Предмет.** ADR-1373 завёл у сводки шага 0a род ПО ПАРАМ «дерево × путь», и
числа пошли СТРУКТУРОЙ из той же петли, что выносит вердикт. Ведра у этой
структуры было ТРИ, а родов у каждой оси — ПЯТЬ, и первый же живой зов
(#1562) это НАШЁЛ и НЕ ЗАКРЫЛ: сводка напечатала «род пары не назван 8» о
парах, чей род ИЗМЕРЕН и ЗНАЧИМ — `no_own` («своих строк нет вовсе»). У ПУТИ
этот род печатался всегда, включая ноль; у ПАРЫ ведра не имел.

Разница несущая и идёт в ОПАСНУЮ сторону. «Род не назван» читается как «мерка
не разобрала» — то есть приглашает СМОТРЕТЬ ГЛАЗАМИ ровно там, где ответ уже
есть; а «своих строк нет вовсе» — ЗАМЕР, и он говорит, что поднимать по этой
паре нечего. Склейка измеренного состояния с неразобранным есть нарушение
инв. #17 на самой сводке, которую `CLAUDE.md` велит читать первой.

**Что здесь меряется.**

* **ВОКАБУЛЯР — ИЗ ПРИБОРА, а не из головы.** Дверь оси
  (`_import_provenance`/`_import_hunk`) обязана назвать КАЖДЫЙ род своего
  прибора. Род, заведённый в приборе и не названный дверью, краснит батарею —
  иначе следующий род снова стал бы невидимым тем же способом.
* **ОБРАТНАЯ ПОЛОВИНА у каждой пробы.** Дверь, вокабуляра НЕ назвавшая, не
  обязана знать новые роды — и такая пара обязана остаться «родом не
  названным», а НЕ пропасть. Третий исход не удалён, он сохранён на своём
  месте: иначе починка была бы ослаблением (инв. #16).
* **ДВЕРЬ ОДНА.** Строка причины собирается ИЗ ТОГО ЖЕ словаря, что уходит в
  `tally_out`, и это верно для КАЖДОГО рода, а не только для двух ведущих.
  Сцена РАЗЛИЧАЮЩАЯ: у каждого рода своё число.
* **ЯРЛЫК — ПРЕДСТАВЛЕНИЕ, вокабуляр — КОНТРАКТ.** Род, которому ярлыка не
  нашлось, печатается СВОИМ ИМЕНЕМ. Проба на это есть, потому что «ярлыка нет»
  и «рода нет» — разные вещи, и первое не вправе превращаться во второе.
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
STEP0A = SCRIPTS / "check_undelivered_work.py"
PREFIX = SCRIPTS / "lib" / "undelivered_prefix.py"

#: Якорь сцены. Время — ВХОД, настоящих часов батарея не спрашивает ни разу
#: (`.claude/rules/deployment.md` § «ВРЕМЯ В ТЕСТАХ», приём №1).
ANNOUNCED = "2026-12-31T00:00:00Z"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


STEP = _load(STEP0A, "_step0a_for_pair_genus")
P = _load(PREFIX, "_prefix_for_pair_genus")

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import hunk_region_provenance_census as HC   # noqa: E402
import own_line_provenance_census as PC      # noqa: E402

MEASURED = {"base_sha": "abc123",
            "blob_history": {"state": "measured", "repo": "/repo",
                             "base_sha": "abc123"}}


def _hunk_door(verdicts, genera=None):
    """Дверь оси ОБЛАСТИ ПРАВКИ для сцены. `genera=None` ⇒ ЧЕТЫРЁХЧЛЕННАЯ дверь."""
    seq = list(verdicts)

    def verdict(tree, rel, repo, base_sha, announced_at, *, git=None,
                blame_cache=None, regions_cache=None):
        return seq.pop(0)

    door = (verdict, "untouched", "covered", "unmeasured")
    return door if genera is None else door + (tuple(genera),)


def _prov_door(verdicts, genera=None):
    """Дверь оси ПРОВЕНАНСА для сцены. `genera=None` ⇒ ЧЕТЫРЁХЧЛЕННАЯ дверь."""
    seq = list(verdicts)

    def verdict(tree, rel, repo, base_sha, *, git=None, history=None,
                hist_cache=None):
        return seq.pop(0)

    door = (verdict, "novel", "rewritten", "unmeasured")
    return door if genera is None else door + (tuple(genera),)


class TheDoorNamesEveryGenusOfItsProber(unittest.TestCase):
    """Вокабуляр двери СВЕРЯЕТСЯ С ПРИБОРОМ, а не объявляется заново."""

    def test_the_provenance_door_names_every_genus_of_its_census(self):
        genera = STEP._import_provenance()[4]
        self.assertEqual(
            set(genera),
            {PC.PROV_REWRITTEN, PC.PROV_NOVEL, PC.PROV_NO_OWN,
             PC.PROV_OUT_OF_SCOPE, PC.PROV_UNMEASURED},
            "вокабуляр двери разошёлся с прибором: род, который прибор "
            "производит, а дверь не называет, снова станет «не названным»")

    def test_the_hunk_door_names_every_genus_of_its_census(self):
        genera = STEP._import_hunk()[4]
        self.assertEqual(
            set(genera),
            {HC.HUNK_COVERED, HC.HUNK_UNTOUCHED, HC.HUNK_NONE,
             HC.HUNK_OUT_OF_SCOPE, HC.HUNK_UNMEASURED},
            "вокабуляр двери разошёлся с прибором")

    def test_the_two_leading_genera_keep_their_place_in_the_text(self):
        """ОБРАТНАЯ половина сверки: вокабуляр не ПЕРЕСТАВЛЯЕТ ведущие роды.

        Порядок есть часть вывода — у ведущих родов его читают соседние пробы и
        текст находки. Сверка МНОЖЕСТВАМИ выше к порядку слепа ПО ПОСТРОЕНИЮ,
        поэтому он утверждается отдельно.
        """
        self.assertEqual(STEP._import_provenance()[4][:2],
                         (PC.PROV_REWRITTEN, PC.PROV_NOVEL))
        self.assertEqual(STEP._import_hunk()[4][:2],
                         (HC.HUNK_COVERED, HC.HUNK_UNTOUCHED))


    def test_the_positional_fallback_keeps_the_same_leading_genus(self):
        """Дверь из ЧЕТЫРЁХ членов печатает роды В ТОМ ЖЕ ПОРЯДКЕ, что из пяти.

        Порядок членов в тексте — ЕДИНСТВЕННОЕ, что меняет перестановка
        позиционного перечня: словарь остаётся тем же, ярлык остаётся при своём
        числе, вердикт не шелохнётся (ЗАМЕР, цикл #1563: две мутации выжили у
        батареи целиком и равенство было измерено прямым прогоном обеих
        редакций). Но порядок ЧИТАЕТ ЧЕЛОВЕК, и расхождение двух форм двери
        означало бы, что один и тот же день выглядит по-разному в зависимости
        от того, объявила ли дверь вокабуляр.

        Сцена РАЗЛИЧАЮЩАЯ: числа родов РАЗНЫЕ (2 против 1). При равных числах
        перестановка неотличима ПО ПОСТРОЕНИЮ — ровно та дыра сцены, на которой
        мутации M16/M17 и выжили у соседней батареи, где счёт был 1 против 1.
        """
        door = _hunk_door([("covered", "приходил", {"regions": 1})] * 2
                          + [("untouched", "нетронутая", {"untouched": 1})])
        _kind, why = STEP.hunk_of(["/t1", "/t2", "/t3"], "a.py", ANNOUNCED,
                                  MEASURED, door=door)
        self.assertLess(why.index("во ВСЕ области у 2"),
                        why.index("НЕТРОНУТАЯ область у 1"),
                        f"позиционный перечень переставлен: {why!r}")

        door = _prov_door([("rewritten", "переписано", {"own": 1})] * 2
                          + [("novel", "новая", {"own": 1})])
        _kind, why = STEP.provenance_of(["/t1", "/t2", "/t3"], "a.py", MEASURED,
                                        door=door)
        self.assertLess(why.index("ПЕРЕПИСАНО 2"),
                        why.index("с НОВЫМИ строками 1"),
                        f"позиционный перечень переставлен: {why!r}")


class TheFourthGenusIsNamedNotUnnamed(unittest.TestCase):
    """ИЗМЕРЕННЫЙ род пары не читается как «мерка не разобрала»."""

    def test_a_no_own_pair_lands_in_its_own_bucket(self):
        door = _prov_door(
            [("rewritten", "переписано", {"own": 4}),
             ("no_own", "ЗАМЕР: своих строк нет", {}),
             ("novel", "новая строка", {"own": 2})],
            genera=(PC.PROV_REWRITTEN, PC.PROV_NOVEL, PC.PROV_NO_OWN,
                    PC.PROV_OUT_OF_SCOPE, PC.PROV_UNMEASURED))
        out = {}
        kind, why = STEP.provenance_of(["/t1", "/t2", "/t3"], "a.py", MEASURED,
                                       door=door, tally_out=out)
        self.assertEqual(kind, "novel", why)
        self.assertEqual(out["no_own"], 1, out)
        self.assertEqual(out["trees"], 3, out)
        c = P.pair_counts([{P.PROV_PAIR_KEY: out}], P.PROV_PAIR_KEY,
                          (P.PROV_REWRITTEN, P.PROV_NOVEL, P.PROV_NO_OWN,
                           P.PROV_OUT_OF_SCOPE, P.PROV_UNMEASURED))
        self.assertEqual(c["unnamed"], 0,
                         "измеренный род пары снова читается как неразобранный")
        self.assertEqual(c[P.PROV_NO_OWN], 1, c)

    def test_a_none_hunk_pair_lands_in_its_own_bucket(self):
        door = _hunk_door(
            [("covered", "приходил", {"regions": 5}),
             ("none", "ЗАМЕР: правок против вершины нет", {}),
             ("untouched", "есть нетронутая", {"untouched": 1})],
            genera=(HC.HUNK_COVERED, HC.HUNK_UNTOUCHED, HC.HUNK_NONE,
                    HC.HUNK_OUT_OF_SCOPE, HC.HUNK_UNMEASURED))
        out = {}
        kind, why = STEP.hunk_of(["/t1", "/t2", "/t3"], "a.py", ANNOUNCED,
                                 MEASURED, door=door, tally_out=out)
        self.assertEqual(kind, "untouched", why)
        self.assertEqual(out["none"], 1, out)
        c = P.pair_counts([{P.HUNK_PAIR_KEY: out}], P.HUNK_PAIR_KEY,
                          (P.HUNK_COVERED, P.HUNK_UNTOUCHED, P.HUNK_NONE,
                           P.HUNK_OUT_OF_SCOPE, P.HUNK_UNMEASURED))
        self.assertEqual(c["unnamed"], 0, c)
        self.assertEqual(c[P.HUNK_NONE], 1, c)

    def test_an_out_of_scope_pair_is_named_too(self):
        """ПЯТЫЙ род. «Вне охвата» — тоже ответ, а не отсутствие ответа."""
        door = _prov_door(
            [("out_of_scope", "путь АБСОЛЮТНЫЙ", {}),
             ("novel", "новая строка", {"own": 1})],
            genera=(PC.PROV_REWRITTEN, PC.PROV_NOVEL, PC.PROV_NO_OWN,
                    PC.PROV_OUT_OF_SCOPE, PC.PROV_UNMEASURED))
        out = {}
        STEP.provenance_of(["/t1", "/t2"], "a.py", MEASURED, door=door,
                           tally_out=out)
        self.assertEqual(out["out_of_scope"], 1, out)


class TheThirdOutcomeSurvivesTheFix(unittest.TestCase):
    """ОБРАТНАЯ половина: «род не назван» НЕ УДАЛЁН, он сохранён на месте."""

    def test_a_door_without_a_vocabulary_still_leaves_the_pair_unnamed(self):
        """Дверь из ЧЕТЫРЁХ членов новых родов не знает — и это ТРЕТИЙ исход.

        Проба обратная к `test_a_no_own_pair_lands_in_its_own_bucket`: тот же
        род, та же сцена, но дверь вокабуляра НЕ ОБЪЯВИЛА. Пара обязана
        остаться НАЗВАННОЙ неразобранной, а не пропасть: удали эту ветку — и
        род, который прибор заведёт завтра, исчезнет молча.
        """
        door = _prov_door([("rewritten", "переписано", {"own": 4}),
                           ("no_own", "ЗАМЕР: своих строк нет", {})])
        out = {}
        STEP.provenance_of(["/t1", "/t2"], "a.py", MEASURED, door=door,
                           tally_out=out)
        self.assertEqual(out["trees"], 2, out)
        self.assertNotIn("no_own", out,
                         "дверь вокабуляра не называла — ведра быть не может")
        c = P.pair_counts([{P.PROV_PAIR_KEY: out}], P.PROV_PAIR_KEY,
                          (P.PROV_REWRITTEN, P.PROV_NOVEL))
        self.assertEqual(c["unnamed"], 1,
                         "пара рода, не названного дверью, ПОТЕРЯЛАСЬ")

    def test_the_early_refusal_still_leaves_the_tally_empty(self):
        """Ранний отказ НЕ ВПРАВЕ выдать «пар ноль» за измерение (инв. #17)."""
        report = {"base_sha": "abc",
                  "blob_history": {"state": "unmeasured", "reason": "клон усечён"}}
        for name, args in (("hunk_of", (["/t1"], "a.py", ANNOUNCED, report)),
                           ("provenance_of", (["/t1"], "a.py", report))):
            with self.subTest(axis=name):
                out = {}
                kind, why = getattr(STEP, name)(*args, door=None, tally_out=out)
                self.assertIsNone(kind)
                self.assertIn("клон усечён", why)
                self.assertEqual(out, {}, "ранний отказ записал в словарь нули")


class TheTextIsBuiltFromTheTally(unittest.TestCase):
    """ДВЕРЬ ОДНА — и это верно для КАЖДОГО рода, не только для двух ведущих."""

    def test_every_genus_number_in_the_text_comes_from_the_dict(self):
        """РАЗЛИЧАЮЩАЯ сцена: у каждого рода СВОЁ число.

        Сцена с равными числами мутацию «печатай соседнее ведро» не различает
        ВОВСЕ (урок #1562, M17), поэтому числа здесь попарно разные: 3 · 2 · 1.
        """
        verdicts = ([("covered", "приходил", {"regions": 1})] * 3
                    + [("untouched", "нетронутая", {"untouched": 1})] * 2
                    + [("none", "ЗАМЕР", {})])
        door = _hunk_door(verdicts,
                          genera=(HC.HUNK_COVERED, HC.HUNK_UNTOUCHED,
                                  HC.HUNK_NONE, HC.HUNK_OUT_OF_SCOPE,
                                  HC.HUNK_UNMEASURED))
        out = {}
        trees = [f"/t{i}" for i in range(6)]
        kind, why = STEP.hunk_of(trees, "a.py", ANNOUNCED, MEASURED, door=door,
                                 tally_out=out)
        self.assertEqual(kind, "untouched", why)
        self.assertEqual({out["covered"], out["untouched"], out["none"]},
                         {3, 2, 1}, out)
        self.assertIn(f"деревьев {out['trees']}", why)
        self.assertIn(f"во ВСЕ области у {out['covered']}", why)
        self.assertIn(f"НЕТРОНУТАЯ область у {out['untouched']}", why)
        self.assertIn(f"правок против вершины нет вовсе у {out['none']}", why)

    def test_the_judge_nothing_branch_carries_the_pair_numbers(self):
        """Ветка «судить нечего» САМА зовёт себя ЗАМЕРОМ — значит несёт числа.

        Это ЕДИНСТВЕННЫЙ исход, в который попадает четвёртый род у ВСЕХ
        деревьев сразу (`no_own` / `none`), и до ADR-1374 он терял разбивку по
        парам целиком: словарь уходил в `tally_out`, а текст о нём молчал.
        Замер без своих чисел замером не выглядит, и читатель тела находки
        видел бы ровно ту тишину, против которой написано решение.
        """
        prov = _prov_door([("no_own", "ЗАМЕР: своих строк нет", {})] * 2,
                          genera=(PC.PROV_REWRITTEN, PC.PROV_NOVEL,
                                  PC.PROV_NO_OWN, PC.PROV_OUT_OF_SCOPE,
                                  PC.PROV_UNMEASURED))
        out = {}
        kind, why = STEP.provenance_of(["/t1", "/t2"], "a.py", MEASURED,
                                       door=prov, tally_out=out)
        self.assertIsNone(kind, why)
        self.assertEqual(out["no_own"], 2, out)
        self.assertIn("своих строк нет вовсе 2", why, why)
        self.assertIn("деревьев 2", why, why)

        hunk = _hunk_door([("none", "ЗАМЕР: правок нет", {})] * 3,
                          genera=(HC.HUNK_COVERED, HC.HUNK_UNTOUCHED,
                                  HC.HUNK_NONE, HC.HUNK_OUT_OF_SCOPE,
                                  HC.HUNK_UNMEASURED))
        out = {}
        kind, why = STEP.hunk_of(["/t1", "/t2", "/t3"], "a.py", ANNOUNCED,
                                 MEASURED, door=hunk, tally_out=out)
        self.assertIsNone(kind, why)
        self.assertEqual(out["none"], 3, out)
        self.assertIn("правок против вершины нет вовсе у 3", why, why)

    def test_a_genus_without_a_label_prints_its_bare_name(self):
        """ЯРЛЫК — представление; вокабуляр — контракт.

        Род, заведённый прибором завтра, ярлыка здесь не найдёт. Он обязан
        напечататься СВОИМ ИМЕНЕМ и попасть в словарь, а не исчезнуть: иначе
        таблица ярлыков стала бы вторым, молчаливым вокабуляром.
        """
        door = _prov_door([("brand_new", "род, которого вчера не было", {})],
                          genera=("brand_new",))
        out = {}
        kind, why = STEP.provenance_of(["/t1"], "a.py", MEASURED, door=door,
                                       tally_out=out)
        self.assertIsNone(kind, why)
        self.assertEqual(out, {"trees": 1, "brand_new": 1})
        self.assertIn("brand_new 1", why, why)


class TheSummaryPrintsTheFourthGenus(unittest.TestCase):
    """Сквозная проба: что видит ЧИТАТЕЛЬ приказа «поднять»."""

    @staticmethod
    def _row(key, tally):
        return {key: tally, "provenance": "no_own", "hunk": "none"}

    def test_the_provenance_summary_names_no_own_instead_of_unnamed(self):
        row = self._row(P.PROV_PAIR_KEY,
                        {"trees": 5, "rewritten": 1, "novel": 1, "no_own": 3,
                         "out_of_scope": 0, "unmeasured": 0})
        text = P.provenance_clause([row])
        self.assertIn("своих строк нет вовсе 3", text, text)
        self.assertNotIn("род пары не назван", text, text)

    def test_the_hunk_summary_names_none_instead_of_unnamed(self):
        row = self._row(P.HUNK_PAIR_KEY,
                        {"trees": 4, "covered": 1, "untouched": 1, "none": 2,
                         "out_of_scope": 0, "unmeasured": 0})
        text = P.hunk_clause([row])
        self.assertIn("правок против вершины нет вовсе 2", text, text)
        self.assertNotIn("род пары не назван", text, text)

    def test_the_summary_names_out_of_scope_pairs_too(self):
        """ПЯТЫЙ род в хвосте сводки: ненулевой — НАЗЫВАЕТСЯ, а не «не назван».

        Хвост печатается только ненулевыми членами (страж
        `test_unmeasured_is_never_zero_washed` судит ПОДСТРОКОЙ), поэтому проба
        подаёт род НЕПУСТЫМ: пустым он неотличим от не запрошенного вовсе.
        """
        for clause, key, tally, label in (
                (P.provenance_clause, P.PROV_PAIR_KEY,
                 {"trees": 3, "rewritten": 1, "novel": 1, "no_own": 0,
                  "out_of_scope": 1, "unmeasured": 0}, "вне охвата 1"),
                (P.hunk_clause, P.HUNK_PAIR_KEY,
                 {"trees": 3, "covered": 1, "untouched": 1, "none": 0,
                  "out_of_scope": 1, "unmeasured": 0}, "вне охвата 1")):
            with self.subTest(axis=key):
                text = clause([self._row(key, tally)])
                self.assertIn(label, text, text)
                self.assertNotIn("род пары не назван", text, text)

    def test_an_unnamed_pair_is_still_called_out_in_the_summary(self):
        """ОБРАТНАЯ половина сквозной пробы: третий исход ВИДЕН читателю."""
        row = self._row(P.PROV_PAIR_KEY,
                        {"trees": 5, "rewritten": 1, "novel": 1, "no_own": 0,
                         "out_of_scope": 0, "unmeasured": 0})
        text = P.provenance_clause([row])
        self.assertIn("род пары не назван 3", text, text)

    def test_a_zero_fourth_genus_is_printed_not_hidden(self):
        """Род ИЗМЕРЕН И ПУСТ ≠ рода нет (инв. #17): ноль печатается."""
        row = self._row(P.PROV_PAIR_KEY,
                        {"trees": 2, "rewritten": 2, "novel": 0, "no_own": 0,
                         "out_of_scope": 0, "unmeasured": 0})
        self.assertIn("своих строк нет вовсе 0", P.provenance_clause([row]))

    def test_the_summary_keeps_the_unmeasured_tail_out_of_a_clean_day(self):
        """Ноль третьего исхода НЕ печатается — страж судит ПОДСТРОКОЙ.

        `test_unmeasured_is_never_zero_washed` ищет «НЕ ИЗМЕРЕНО» в тексте, и
        нулевой член читался бы им как находка там, где её нет. Четвёртый род
        этот порядок НЕ ТРОГАЕТ, и проба держит, что не тронул.
        """
        row = self._row(P.HUNK_PAIR_KEY,
                        {"trees": 2, "covered": 2, "untouched": 0, "none": 0,
                         "out_of_scope": 0, "unmeasured": 0})
        text = P.hunk_clause([row])
        self.assertNotIn("НЕ ИЗМЕРЕНО 0", text, text)
        self.assertNotIn("вне охвата 0", text, text)


if __name__ == "__main__":                                  # pragma: no cover
    unittest.main()
