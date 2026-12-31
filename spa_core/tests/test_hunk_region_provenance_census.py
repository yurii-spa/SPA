# -*- coding: utf-8 -*-
"""Батарея оси ОБЛАСТИ ПРАВКИ (ADR-1372).

Каждая проба — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ настоящего дефекта либо настоящей
ИЗМЕРЕННОЙ ошибки соседней оси:

* **ПЕРЕСТАНОВКА** — измеренная ошибка оси строк (ADR-1371): работа, состоящая
  из переноса уже существовавших строк, уходит у неё в «базе каждая строка
  знакома», то есть находка СМЯГЧАЕТСЯ там, где работы на базе нет вовсе. Обе
  оси зовутся на ОДНОЙ сцене, и вердикты обязаны РАЗОЙТИСЬ;
* **ПЕРЕФОРМУЛИРОВКА ПРЕЕМНИКОМ** — вторая измеренная ошибка оси строк
  (подтверждена вручную #1558: `poisoned: bool = False) -> tuple:` против
  `poisoned: bool = False, limit=None,`), и здесь вердикты обязаны разойтись в
  ДРУГУЮ сторону;
* формат `git blame --porcelain` печатает метаданные коммита ОДИН РАЗ НА
  КОММИТ: парсер, читающий время рядом с каждой группой, оставил бы все группы
  кроме первой НЕ ДАТИРОВАННЫМИ, то есть выдал бы «не измерено» там, где
  измерено;
* якорь ЧИСТОЙ ВСТАВКИ: у вставки своей строки в базе нет вовсе, и пустой
  диапазон отвечал бы `untouched` на ЛЮБУЮ вставку — в том числе в участок,
  который преемник переписал только что;
* склейка «пути у вершины НЕТ» с «git отказал» (дословно авария ADR-1371): два
  состояния, которые инв. #17 требует различать;
* `git blame` с кодом 0 и ПУСТЫМ выводом: выдать это за «преемник не приходил»
  значило бы подменить третий исход вердиктом.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
PROBER = SCRIPTS / "hunk_region_provenance_census.py"
LINE_PROBER = SCRIPTS / "own_line_provenance_census.py"
STEP0A = SCRIPTS / "check_undelivered_work.py"
PREFIX = SCRIPTS / "lib" / "undelivered_prefix.py"

#: Якорь сцен. Время — ВХОД (`clock`), и ни одна проба не спрашивает его у
#: настоящих часов: иначе батарея краснела бы от сдвига календаря, а не от кода
#: (`.claude/rules/deployment.md` § «ВРЕМЯ В ТЕСТАХ», приём №1).
ANNOUNCED = "2026-12-30T12:00:00Z"
ANNOUNCED_EPOCH = 1798671600          # то же мгновение в секундах эпохи
BEFORE = ANNOUNCED_EPOCH - 3600
AFTER = ANNOUNCED_EPOCH + 3600


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load(PROBER, "_hunk_region_provenance_census_under_test")


def _clock(value):
    """Дверь разбора момента — ВХОД сцены, а не настоящие часы.

    Возвращает объект, у которого есть `.timestamp()`, ровно как у
    `datetime` настоящей двери. Неразбираемое значение даёт ``None`` —
    тот же контракт, что у `successor_continuation_census._parse_iso`.
    """
    if value == ANNOUNCED:
        class _Stamp:
            @staticmethod
            def timestamp():
                return float(ANNOUNCED_EPOCH)
        return _Stamp()
    return None


def _porcelain(rows):
    """Вывод `git blame --porcelain` в том виде, в каком его печатает git.

    ``rows`` — перечень ``(номер строки, sha, время эпохи, текст)``.
    **Метаданные коммита печатаются ОДИН РАЗ НА КОММИТ** — это не упрощение
    сцены, а сам формат: вторая группа того же коммита несёт только заголовок.
    Проба, построенная иначе, не воспроизводила бы предмет.
    """
    out, seen = [], set()
    for num, sha, when, text in rows:
        out.append(f"{sha} {num} {num} 1")
        if sha not in seen:
            seen.add(sha)
            out.append(f"author tester")
            out.append(f"author-time {when}")
            out.append(f"author-tz +0000")
            out.append(f"committer tester")
            out.append(f"committer-time {when}")
            out.append(f"committer-tz +0000")
            out.append(f"summary коммит {sha[:7]}")
            out.append(f"filename a.py")
        out.append(f"\t{text}")
    return "\n".join(out) + "\n"


def _git_for(base_text, *, blame=None, exists=True, show_rc=0, blame_rc=0,
             record=None):
    """Дверь git по ОБЪЯВЛЕННОМУ сценарию. Настоящий git не зовётся ни разу."""
    def git(cwd, *args):
        if record is not None:
            record.append(args)
        if args[:2] == ("cat-file", "-e"):
            return (0 if exists else 1), "", ""
        if args[0] == "show":
            if show_rc:
                return show_rc, "", "git отказал"
            return 0, base_text, ""
        if args[:2] == ("blame", "--porcelain"):
            if blame_rc:
                return blame_rc, "", "git отказал"
            return 0, (blame or ""), ""
        return 1, "", "сценарий не назвал ответа"
    return git


def _tree_with(tmp, rel, text):
    path = Path(tmp) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return str(tmp)


class BlamePorcelainIsParsedAsTheFormatIs(unittest.TestCase):
    """Метаданные коммита печатаются ОДИН РАЗ НА КОММИТ."""

    def test_the_second_group_of_one_commit_is_still_dated(self):
        # Строки 1 и 3 — один коммит, строка 2 — другой. Парсер, читающий
        # время рядом с группой, оставил бы строку 3 без времени.
        blame = _porcelain([(1, "a" * 40, BEFORE, "один"),
                            (2, "b" * 40, AFTER, "два"),
                            (3, "a" * 40, BEFORE, "три")])
        times, why = H.blame_times("/repo", "sha", "a.py",
                                   git=_git_for("", blame=blame))
        self.assertIsNone(why, why)
        self.assertEqual(len(times), 3)
        self.assertEqual(times[3], ("a" * 40, BEFORE),
                         "вторая группа того же коммита обязана быть ДАТИРОВАНА")

    def test_an_empty_answer_at_rc_zero_is_unmeasured_not_a_verdict(self):
        times, why = H.blame_times("/repo", "sha", "a.py",
                                   git=_git_for("", blame=""))
        self.assertIsNone(times)
        self.assertIn("НЕ ИЗМЕРЕНЫ", why)
        self.assertIn("не приходил", why,
                      "причина обязана назвать, ЧЕМ пустой ответ не является")

    def test_a_refusing_git_is_unmeasured_with_the_command_named(self):
        times, why = H.blame_times("/repo", "sha123456789", "a.py",
                                   git=_git_for("", blame_rc=128))
        self.assertIsNone(times)
        self.assertIn("sha123456", why)
        self.assertIn("a.py", why)


class EditRegionsAnchorOnTheBase(unittest.TestCase):
    """Якорь области — строки ВЕРШИНЫ, и у вставки он СОСЕДНИЙ."""

    def test_a_replacement_names_the_tip_line_range(self):
        base = "a\nb\nc\nd\n"
        tree = "a\nXX\nc\nd\n"
        self.assertEqual(H.edit_regions(base, tree), [(2, 2, "replace")])

    def test_a_pure_insert_is_anchored_by_neighbouring_base_lines(self):
        base = "a\nb\nc\n"
        tree = "a\nb\nNEW\nc\n"
        regions = H.edit_regions(base, tree)
        self.assertEqual(len(regions), 1)
        first, last, kind = regions[0]
        self.assertEqual(kind, "insert")
        self.assertLessEqual(first, 2)
        self.assertGreaterEqual(last, 3)
        self.assertGreater(last, first - 1,
                           "пустой якорь отвечал бы `untouched` на ЛЮБУЮ вставку")

    def test_blank_lines_are_not_discarded_so_anchors_do_not_shift(self):
        """Ось СТРОКИ пустые отбрасывает, ось ОБЛАСТИ — не вправе.

        Множеству пустая строка не нужна, а у области она полноправный АДРЕС:
        выбрось её — и все якоря ниже по файлу уедут вверх, то есть ось стала бы
        отвечать о ЧУЖОМ участке.
        """
        base = "a\n\n\n\nb\n"
        tree = "a\n\n\n\nXX\n"
        self.assertEqual(H.edit_regions(base, tree), [(5, 5, "replace")],
                         "якорь обязан указывать на НАСТОЯЩУЮ строку вершины")

    def test_a_delete_region_is_named_as_delete_not_as_replace(self):
        base = "a\nb\nc\n"
        tree = "a\nc\n"
        self.assertEqual(H.edit_regions(base, tree), [(2, 2, "delete")])

    def test_an_empty_tip_leaves_the_anchor_named_and_not_silent(self):
        regions = H.edit_regions("", "новая строка\n")
        self.assertEqual(regions, [(0, 0, "insert")],
                         "у вершины без строк якоря нет — он обязан быть НАЗВАН")


class RegionTouchedHasThreeOutcomes(unittest.TestCase):
    """Приходил · не приходил · НЕ ДАТИРОВАНО — три разных ответа (инв. #17)."""

    def test_an_undated_region_is_none_not_false(self):
        verdict, why = H.region_touched((1, 2, "replace"), {}, ANNOUNCED_EPOCH)
        self.assertIsNone(verdict, "пустая карта не есть «преемник не приходил»")
        self.assertIn("НЕ ДАТИРОВАНЫ", why)

    def test_a_commit_equal_to_the_announcement_is_not_a_successor(self):
        """Граница СТРОГАЯ, и равенство отдаётся находке (как у ADR-1370).

        Коммит, чья секунда совпала с объявлением, преемником не является — он
        и есть доставка той же сессии либо её сосед, а ошибаться ось обязана в
        сторону НАХОДКИ, а не тишины.
        """
        blame = {1: ("a" * 40, ANNOUNCED_EPOCH)}
        verdict, why = H.region_touched((1, 1, "replace"), blame,
                                        ANNOUNCED_EPOCH)
        self.assertIs(verdict, False, why)

    def test_one_younger_line_in_the_range_is_enough(self):
        blame = {1: ("a" * 40, BEFORE), 2: ("b" * 40, AFTER)}
        verdict, why = H.region_touched((1, 2, "replace"), blame,
                                        ANNOUNCED_EPOCH)
        self.assertIs(verdict, True)
        self.assertIn("2", why, "НОМЕР строки обязан быть назван")

    def test_a_line_without_a_time_does_not_count_as_dated(self):
        blame = {1: ("a" * 40, None)}
        verdict, why = H.region_touched((1, 1, "replace"), blame,
                                        ANNOUNCED_EPOCH)
        self.assertIsNone(verdict, why)


class VerdictDistinguishesFiveOutcomes(unittest.TestCase):
    """Пять исходов двери, и «не знаю» среди них РОВНО ОДИН."""

    def test_an_absolute_path_is_out_of_scope(self):
        kind, why, _d = H.hunk_verdict("/t", "/abs/path.py", "/repo", "sha",
                                       ANNOUNCED, clock=_clock)
        self.assertEqual(kind, H.HUNK_OUT_OF_SCOPE)
        self.assertIn("АБСОЛЮТНЫЙ", why)

    def test_a_base_named_by_ref_name_is_refused(self):
        kind, why, _d = H.hunk_verdict("/t", "a.py", "/repo", None, ANNOUNCED,
                                       clock=_clock)
        self.assertEqual(kind, H.HUNK_UNMEASURED)
        self.assertIn("ADR-362", why)

    def test_an_unparsed_announcement_is_unmeasured_not_a_clean_pass(self):
        kind, why, _d = H.hunk_verdict("/t", "a.py", "/repo", "sha",
                                       "вчера вечером", clock=_clock)
        self.assertEqual(kind, H.HUNK_UNMEASURED)
        self.assertIn("вчера вечером", why)

    def test_a_path_absent_at_the_tip_is_a_measurement_not_a_refusal(self):
        """Дословно авария ADR-1371: ЗАМЕР не вправе ехать как неизмеримость."""
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "любой текст\n")
            kind, why, detail = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for("", exists=False), clock=_clock)
        self.assertEqual(kind, H.HUNK_UNTOUCHED, why)
        self.assertIn("ЗАМЕР", why)
        self.assertFalse(detail["at_tip"])

    def test_a_refusing_show_at_an_existing_path_is_unmeasured(self):
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "текст\n")
            kind, why, _d = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for("", exists=True, show_rc=2), clock=_clock)
        self.assertEqual(kind, H.HUNK_UNMEASURED, why)
        self.assertIn("путь у вершины ЕСТЬ", why)

    def test_a_tree_equal_to_the_tip_is_a_measured_none(self):
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nb\n")
            kind, why, detail = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for("a\nb\n"), clock=_clock)
        self.assertEqual(kind, H.HUNK_NONE, why)
        self.assertIn("ЗАМЕР", why)
        self.assertEqual(detail["regions"], 0)

    def test_an_untouched_region_is_named_with_its_line_range(self):
        base = "a\nb\nc\n"
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nXX\nc\n")
            blame = _porcelain([(1, "a" * 40, BEFORE, "a"),
                                (2, "a" * 40, BEFORE, "b"),
                                (3, "a" * 40, BEFORE, "c")])
            kind, why, detail = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for(base, blame=blame), clock=_clock)
        self.assertEqual(kind, H.HUNK_UNTOUCHED, why)
        self.assertIn("replace 2–2", why)
        self.assertEqual(detail["untouched"], 1)

    def test_a_covered_region_says_the_raise_would_roll_work_back(self):
        base = "a\nb\nc\n"
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nXX\nc\n")
            blame = _porcelain([(1, "a" * 40, BEFORE, "a"),
                                (2, "b" * 40, AFTER, "b"),
                                (3, "a" * 40, BEFORE, "c")])
            kind, why, detail = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for(base, blame=blame), clock=_clock)
        self.assertEqual(kind, H.HUNK_COVERED, why)
        self.assertIn("ОТКАТИЛ", why)
        self.assertIn("АДРЕСА", why, "ось обязана сказать, чего она НЕ доказывает")
        self.assertEqual(detail["covered"], 1)

    def test_an_undated_region_blocks_the_covered_claim(self):
        """«Преемник приходил во все» при недатированной области НЕ ДОКАЗАНО."""
        base = "a\nb\nc\nd\ne\n"
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nXX\nc\nd\nYY\n")
            # Датирована только первая область; про пятую строку blame молчит.
            blame = _porcelain([(1, "a" * 40, BEFORE, "a"),
                                (2, "b" * 40, AFTER, "b"),
                                (3, "a" * 40, BEFORE, "c")])
            kind, why, detail = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for(base, blame=blame), clock=_clock)
        self.assertEqual(kind, H.HUNK_UNMEASURED, why)
        self.assertIn("НЕ ДОКАЗАНО", why)
        self.assertEqual(detail["undated"], 1)

    def test_the_untouched_kinds_are_counted_separately(self):
        """ИЗЪЯТИЕ есть подпись ОТСТАВШЕЙ копии, а не потерянной работы.

        Замер 31.12 на живой паре: у `/private/tmp/c1552d` по
        `scripts/tree_index_cost_census.py` нетронутых областей 17 из 51, и из
        них ВСТАВКА 0 · ЗАМЕНА 5 · ИЗЪЯТИЕ 12 — то есть дерево ЛИШЕНО строк
        базы, а своего текста, которого базе взять неоткуда, у него нет ни
        одной области. Без разбивки по родам эти два состояния читались бы
        одинаково.
        """
        base = "a\nb\nc\nd\n"
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nc\n")
            blame = _porcelain([(n, "a" * 40, BEFORE, ch)
                                for n, ch in enumerate("abcd", start=1)])
            kind, why, detail = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for(base, blame=blame), clock=_clock)
        self.assertEqual(kind, H.HUNK_UNTOUCHED, why)
        self.assertEqual(detail["untouched_by_kind"]["delete"], 2)
        self.assertEqual(detail["untouched_by_kind"]["insert"], 0)
        self.assertIn("ИЗЪЯТИЕ 2", why)
        self.assertIn("behind", why,
                      "ось обязана назвать ЧУЖУЮ дверь этого вопроса, а не "
                      "выносить свой вердикт об отставшей копии")

    def test_blame_is_asked_once_per_path_not_once_per_tree(self):
        """Цена: `blame` не зависит ни от дерева, ни от момента объявления."""
        base = "a\nb\nc\n"
        calls = []
        blame = _porcelain([(1, "a" * 40, BEFORE, "a"),
                            (2, "a" * 40, BEFORE, "b"),
                            (3, "a" * 40, BEFORE, "c")])
        git = _git_for(base, blame=blame, record=calls)
        cache = {}
        with _tmp() as tmp:
            t1 = _tree_with(tmp, "a.py", "a\nXX\nc\n")
            H.hunk_verdict(t1, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                           git=git, blame_cache=cache, clock=_clock)
        with _tmp() as tmp2:
            t2 = _tree_with(tmp2, "a.py", "a\nYY\nc\n")
            H.hunk_verdict(t2, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                           git=git, blame_cache=cache, clock=_clock)
        blames = [a for a in calls if a[:2] == ("blame", "--porcelain")]
        self.assertEqual(len(blames), 1,
                         f"blame обязан зваться ОДИН раз на путь, зван {len(blames)}")


class ThePairCacheSpeedsTheAxisWithoutAnsweringForAForeignMoment(unittest.TestCase):
    """Кэш ОБЛАСТЕЙ — парой, кэш РОДА — НИКОГДА.

    Один и тот же путь объявляют десятки сессий (замер 31.12 на живом прогоне:
    127 пар «сессия × путь» при шести путях находок), и без кэша пары шаг 0a
    пересчитывал бы `git show` плюс разбор областей на КАЖДОЕ объявление. Но
    РОД зависит ещё и от МОМЕНТА объявления, и подстановка его из чужой записи
    была бы ответом о ЧУЖОМ моменте — дословно дисциплина кэша ADR-1370.
    """

    def _scene(self, record):
        base = "a\nb\nc\n"
        blame = _porcelain([(1, "a" * 40, BEFORE, "a"),
                            (2, "b" * 40, AFTER, "b"),
                            (3, "a" * 40, BEFORE, "c")])
        return _git_for(base, blame=blame, record=record)

    def test_the_same_pair_is_not_re_read_from_git_twice(self):
        calls = []
        git = self._scene(calls)
        cache, regions = {}, {}
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nXX\nc\n")
            for _ in range(2):
                H.hunk_verdict(tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                               git=git, blame_cache=cache, regions_cache=regions,
                               clock=_clock)
        shows = [a for a in calls if a[0] == "show"]
        self.assertEqual(len(shows), 1,
                         f"`git show` обязан зваться раз на ПАРУ, зван {len(shows)}")

    def test_the_cache_does_not_answer_for_another_announcement_moment(self):
        """Та же пара, РАЗНЫЕ моменты — рода обязаны РАЗОЙТИСЬ.

        Это и есть положительный контроль того, что кэширован ЗАМЕР областей, а
        не вердикт: подмени здесь кэш рода — и второй момент получил бы ответ,
        измеренный про первый.
        """
        calls = []
        git = self._scene(calls)
        cache, regions = {}, {}
        early = "2026-12-29T12:00:00Z"      # коммит преемника ПОЗЖЕ этого мига

        def clock(value):
            if value == early:
                class _S:
                    @staticmethod
                    def timestamp():
                        return float(ANNOUNCED_EPOCH - 48 * 3600)
                return _S()
            return _clock(value)

        late = "2026-12-31T23:00:00Z"       # коммит преемника РАНЬШЕ этого мига

        def clock2(value):
            if value == late:
                class _S:
                    @staticmethod
                    def timestamp():
                        return float(ANNOUNCED_EPOCH + 48 * 3600)
                return _S()
            return clock(value)

        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nXX\nc\n")
            first, why1, _d1 = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", early, git=git,
                blame_cache=cache, regions_cache=regions, clock=clock2)
            second, why2, _d2 = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", late, git=git,
                blame_cache=cache, regions_cache=regions, clock=clock2)
        self.assertEqual(first, H.HUNK_COVERED, why1)
        self.assertEqual(second, H.HUNK_UNTOUCHED, why2)

    def test_the_cache_key_carries_the_tree_and_not_only_the_path(self):
        """Один путь объявляют ДЕСЯТКИ деревьев, и своё у каждого СВОЁ.

        Ключ без дерева отвечал бы о ЧУЖОМ дереве — ровно тот класс, против
        которого написана вся семья осей шага 0a. Сцена различающая: два дерева
        правят РАЗНЫЕ строки одной вершины, и рода обязаны РАЗОЙТИСЬ.
        """
        calls = []
        git = self._scene(calls)
        cache, regions = {}, {}
        with _tmp() as t1dir, _tmp() as t2dir:
            t1 = _tree_with(t1dir, "a.py", "a\nXX\nc\n")   # правит строку 2 (преемник)
            t2 = _tree_with(t2dir, "a.py", "a\nb\nYY\n")   # правит строку 3 (нетронута)
            first, why1, _d1 = H.hunk_verdict(
                t1, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED, git=git,
                blame_cache=cache, regions_cache=regions, clock=_clock)
            second, why2, _d2 = H.hunk_verdict(
                t2, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED, git=git,
                blame_cache=cache, regions_cache=regions, clock=_clock)
        self.assertEqual(first, H.HUNK_COVERED, why1)
        self.assertEqual(second, H.HUNK_UNTOUCHED, why2)

    def test_a_terminal_answer_is_cached_as_itself_not_as_an_empty_region_list(self):
        """«Областей правки нет» — ЗАМЕР, и из кэша он обязан выйти собой.

        Запиши в кэш пустой перечень областей — и второй зов пары прочитал бы
        его как «судить есть что, областей ноль», то есть ЗАМЕР превратился бы
        в молчание.
        """
        regions = {}
        with _tmp() as tmp:
            tree = _tree_with(tmp, "a.py", "a\nb\n")
            git = _git_for("a\nb\n")
            first, _w1, _d1 = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED, git=git,
                regions_cache=regions, clock=_clock)
            second, _w2, _d2 = H.hunk_verdict(
                tree, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED, git=git,
                regions_cache=regions, clock=_clock)
        self.assertEqual(first, H.HUNK_NONE)
        self.assertEqual(second, H.HUNK_NONE,
                         "терминальный ЗАМЕР обязан выйти из кэша собой")


class TheAxisClosesBothMeasuredErrorsOfTheLineAxis(unittest.TestCase):
    """ДИФФЕРЕНЦИАЛ на одной сцене: две оси обязаны РАЗОЙТИСЬ.

    Это и есть доказательство, что единица СМЕНИЛАСЬ, а не переименовалась.
    Совпади вердикты на обеих сценах — новая ось была бы псевдонимом старой.
    """

    def setUp(self):
        self.line = _load(LINE_PROBER, "_line_axis_for_hunk_differential")

    def test_a_pure_permutation_softens_the_line_axis_and_not_this_one(self):
        # Дерево несёт РОВНО ТЕ ЖЕ строки, что база, в ДРУГОМ порядке: это
        # работа (перенос функции), которой на базе нет, а множеству строк её
        # не видно ВОВСЕ.
        base = "def a():\n    return 1\n\ndef b():\n    return 2\n"
        tree = "def b():\n    return 2\n\ndef a():\n    return 1\n"
        self.assertEqual(self.line.own_lines(tree, base), set(),
                         "ось СТРОКИ обязана не увидеть здесь ничего своего — "
                         "именно это её измеренная ошибка")
        with _tmp() as tmp:
            t = _tree_with(tmp, "a.py", tree)
            blame = _porcelain([(n, "a" * 40, BEFORE, ln)
                                for n, ln in enumerate(base.splitlines(), 1)])
            kind, why, _d = H.hunk_verdict(
                t, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for(base, blame=blame), clock=_clock)
        self.assertEqual(kind, H.HUNK_UNTOUCHED, why)

    def test_a_successor_reformulation_hardens_the_line_axis_and_not_this_one(self):
        # Строка дерева ПЕРЕФОРМУЛИРОВАНА преемником: такой СТРОКИ база не
        # видела ни разу (ось строк зовёт её новой), но участок преемник
        # переписал ПОСЛЕ объявления.
        base = "def f(poisoned: bool = False, limit=None,\n        ):\n    pass\n"
        tree = "def f(poisoned: bool = False) -> tuple:\n        ):\n    pass\n"
        self.assertTrue(self.line.own_lines(tree, base),
                        "ось СТРОКИ обязана назвать эту строку своей")
        with _tmp() as tmp:
            t = _tree_with(tmp, "a.py", tree)
            blame = _porcelain([(1, "b" * 40, AFTER, base.splitlines()[0]),
                                (2, "a" * 40, BEFORE, base.splitlines()[1]),
                                (3, "a" * 40, BEFORE, base.splitlines()[2])])
            kind, why, _d = H.hunk_verdict(
                t, "a.py", "/repo", "shaaaaaaaa", ANNOUNCED,
                git=_git_for(base, blame=blame), clock=_clock)
        self.assertEqual(kind, H.HUNK_COVERED, why)


class OneDoorPerRule(unittest.TestCase):
    """Своей копии чужого правила у прибора нет ни одной строки."""

    def test_the_prober_imports_the_announcement_clock_instead_of_copying_it(self):
        tree = ast.parse(PROBER.read_text(encoding="utf-8"))
        defs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("_parse_iso", defs,
                        "разбор момента объявления принадлежит ADR-1370; своя "
                        "копия разошлась бы с ним молча")
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    imported.add(f"{node.module}.{alias.name}")
        self.assertIn("successor_continuation_census._parse_iso", imported)

    def test_the_prober_imports_history_source_instead_of_choosing_a_clone(self):
        tree = ast.parse(PROBER.read_text(encoding="utf-8"))
        defs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("blob_history_source", defs)

    def test_step_0a_imports_the_verdict_instead_of_copying_it(self):
        src = STEP0A.read_text(encoding="utf-8")
        tree = ast.parse(src)
        self.assertNotIn("hunk_verdict",
                         {n.name for n in ast.walk(tree)
                          if isinstance(n, ast.FunctionDef)},
                         "своей `def hunk_verdict` у шага 0a быть не должно")
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    imported.add(f"{node.module}.{alias.name}")
        self.assertIn("hunk_region_provenance_census.hunk_verdict", imported)

    def test_the_prober_never_calls_git_fetch(self):
        tree = ast.parse(PROBER.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            args = [a.value for a in node.args
                    if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            self.assertNotIn("fetch", args,
                             "`git fetch` сдвинул бы ссылку под соседними "
                             "дверями того же прогона (ADR-1112 п. 4)")

    def test_the_prober_reads_the_blame_porcelain_not_the_human_format(self):
        """Человечий формат зависит от настроек даты КЛОНА, машинный — нет."""
        tree = ast.parse(PROBER.read_text(encoding="utf-8"))
        found = False
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            args = [a.value for a in node.args
                    if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            if "blame" in args:
                self.assertIn("--porcelain", args)
                found = True
        self.assertTrue(found, "зов `blame` обязан быть в приборе")


class AggregateOverTrees(unittest.TestCase):
    """Агрегат по деревьям — fail-CLOSED, как у `provenance_of`."""

    def setUp(self):
        self.step0a = _load(STEP0A, "_step0a_for_hunk_aggregate")
        self.report = {"base_sha": "abc123",
                       "blob_history": {"state": "measured", "repo": "/repo",
                                        "base_sha": "abc123"}}

    def _door(self, verdicts):
        seq = list(verdicts)

        def verdict(tree, rel, repo, base_sha, announced_at, *, git=None,
                    blame_cache=None, regions_cache=None):
            return seq.pop(0)
        return (verdict, H.HUNK_UNTOUCHED, H.HUNK_COVERED, H.HUNK_UNMEASURED)

    def test_one_untouched_region_outranks_every_covered_tree(self):
        door = self._door([
            (H.HUNK_COVERED, "преемник приходил", {"regions": 5}),
            (H.HUNK_UNTOUCHED, "3 из 9 областей НЕ ТРОГАЛ", {"untouched": 3}),
        ])
        kind, why = self.step0a.hunk_of(["/t1", "/t2"], "a.py", ANNOUNCED,
                                        self.report, door=door)
        self.assertEqual(kind, H.HUNK_UNTOUCHED, why)
        self.assertIn("/t2", why)

    def test_unmeasured_is_not_laundered_into_covered(self):
        door = self._door([
            (H.HUNK_COVERED, "преемник приходил", {"regions": 5}),
            (H.HUNK_UNMEASURED, "ОБЛАСТИ НЕ ИЗМЕРЕНЫ: причина", {}),
        ])
        kind, why = self.step0a.hunk_of(["/t1", "/t2"], "a.py", ANNOUNCED,
                                        self.report, door=door)
        self.assertEqual(kind, H.HUNK_UNMEASURED, why)

    def test_every_genus_is_counted_in_the_explanation_not_just_the_winner(self):
        door = self._door([
            (H.HUNK_COVERED, "приходил", {"regions": 5}),
            (H.HUNK_COVERED, "приходил", {"regions": 3}),
            (H.HUNK_UNTOUCHED, "есть нетронутая", {"untouched": 1}),
        ])
        kind, why = self.step0a.hunk_of(["/t1", "/t2", "/t3"], "a.py", ANNOUNCED,
                                        self.report, door=door)
        self.assertEqual(kind, H.HUNK_UNTOUCHED, why)
        self.assertIn("деревьев 3", why)
        self.assertIn("во ВСЕ области у 2", why)
        self.assertIn("НЕТРОНУТАЯ область у 1", why)
        self.assertIn("НЕ ИЗМЕРЕНО 0", why)

    def test_all_covered_names_the_total_regions_and_refuses_to_amnesty(self):
        door = self._door([
            (H.HUNK_COVERED, "приходил", {"regions": 5}),
            (H.HUNK_COVERED, "приходил", {"regions": 7}),
        ])
        kind, why = self.step0a.hunk_of(["/t1", "/t2"], "a.py", ANNOUNCED,
                                        self.report, door=door)
        self.assertEqual(kind, H.HUNK_COVERED, why)
        self.assertIn("12", why, "суммарное число областей обязано быть названо")
        self.assertIn("АДРЕСА", why)

    def test_an_unmeasured_clone_is_named_not_silently_skipped(self):
        report = {"base_sha": "abc", "blob_history": {"state": "unmeasured",
                                                      "reason": "клон усечён"}}
        kind, why = self.step0a.hunk_of(["/t1"], "a.py", ANNOUNCED, report,
                                        door=self._door([]))
        self.assertIsNone(kind)
        self.assertIn("клон усечён", why)

    def test_no_trees_is_unmeasured_not_a_clean_pass(self):
        kind, why = self.step0a.hunk_of([], "a.py", ANNOUNCED, self.report,
                                        door=self._door([]))
        self.assertIsNone(kind)
        self.assertIn("НЕ ИЗМЕРЕНЫ", why)


class PrefixClauseIsHonest(unittest.TestCase):
    """Приписка к приказу: все рода нулями, третий исход — только ненулевым."""

    def setUp(self):
        self.prefix = _load(PREFIX, "_prefix_for_hunk")

    def test_prefix_hunk_values_match_the_census_door(self):
        for name in ("HUNK_COVERED", "HUNK_UNTOUCHED", "HUNK_NONE",
                     "HUNK_OUT_OF_SCOPE", "HUNK_UNMEASURED"):
            self.assertEqual(getattr(self.prefix, name), getattr(H, name),
                             f"копия значения {name} разошлась с дверью")

    def test_every_genus_is_printed_as_a_zero(self):
        text = self.prefix.hunk_clause([], lead="")
        for word in ("во ВСЕ 0", "НЕТРОНУТАЯ область 0",
                     "правок против вершины нет вовсе 0"):
            self.assertIn(word, text)

    def test_an_empty_third_outcome_prints_no_unmeasured_word(self):
        rows = [{"hunk": H.HUNK_COVERED}]
        self.assertNotIn("НЕ ИЗМЕРЕНО", self.prefix.hunk_clause(rows))

    def test_a_row_without_the_key_is_absent_not_unmeasured(self):
        counts = self.prefix.hunk_counts([{"path": "a"}])
        self.assertEqual(counts[self.prefix.HUNK_ABSENT], 1)
        self.assertEqual(counts[self.prefix.HUNK_UNMEASURED], 0)

    def test_an_unknown_value_falls_to_unmeasured_not_to_silence(self):
        counts = self.prefix.hunk_counts([{"hunk": "что-то новое"}])
        self.assertEqual(counts[self.prefix.HUNK_UNMEASURED], 1)

    def test_the_prompt_names_the_axis(self):
        tree = ast.parse(PREFIX.read_text(encoding="utf-8"))
        called = {n.func.id for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("hunk_clause", called,
                      "приписка обязана печататься в самом приказе «поднять»")

    def test_the_report_sections_name_the_axis_too(self):
        """Сводка раздела и сводка промпта — ОДНОЙ дверью (урок ADR-1277)."""
        src = STEP0A.read_text(encoding="utf-8")
        self.assertIn("hunk_clause", src,
                      "разделы подъёма обязаны печатать ту же сводку")
        self.assertIn('"hunk_clause", "hunk_counts"', src,
                      "версия двери обязана проверяться по ИМЕНИ оси, иначе "
                      "старая дверь молча печатала бы отчёт без оси")


class _tmp:
    """Одноразовый каталог-дерево. Своего `data/` проба не трогает ни байтом."""

    def __enter__(self):
        import tempfile
        self._dir = tempfile.TemporaryDirectory()
        return self._dir.name

    def __exit__(self, *exc):
        self._dir.cleanup()
        return False


if __name__ == "__main__":
    unittest.main()
