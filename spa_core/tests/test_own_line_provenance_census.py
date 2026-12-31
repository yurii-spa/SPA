# -*- coding: utf-8 -*-
"""Батарея оси ПРОВЕНАНСА СТРОКИ (ADR-1371).

Каждая проба — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ настоящего дефекта:

* авария #1558 (найдена первым же живым прогоном этой оси): заголовок
  `cat-file --batch` объявляет размер тела в БАЙТАХ, и резка декодированной
  строки по нему на кириллице уводит разбор уже со второго блоба — прочитан был
  1 блоб из 25, а 24 объявлены непрочитанными;
* склейка «пути у вершины НЕТ» с «git отказал» — измеренное состояние ехало как
  неизмеримость (2 из 53 пар поверхности);
* fail-OPEN графового способа (опровергнут замером #1557: 39 вершин из 40 —
  предки `origin/main`), ради которого ни один род этой оси находку НЕ СНИМАЕТ;
* монотонность ошибки: непрочитанный блоб может только УКОРОТИТЬ объединение, и
  вердикт «новых строк НОЛЬ» от этого не перестаёт быть доказанным, а вердикт
  «есть новые» — перестаёт.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
PROBER = SCRIPTS / "own_line_provenance_census.py"
STEP0A = SCRIPTS / "check_undelivered_work.py"
PREFIX = SCRIPTS / "lib" / "undelivered_prefix.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


P = _load(PROBER, "_own_line_provenance_census_under_test")


def _fake_git(answers, *, record=None):
    """Дверь git, отвечающая по ОБЪЯВЛЕННОМУ сценарию.

    ``answers`` — список пар ``(предикат(args) -> bool, (rc, out, err))``.
    Ни одного зова к настоящему git проба не делает: иначе она судила бы о том,
    что сегодня лежит в дереве, а не о коде (урок § «ЛИЧНОСТЬ ПРОЦЕССА»).
    """
    def git(cwd, *args, stdin=None, binary=False):
        if record is not None:
            record.append((str(cwd), args, stdin, binary))
        for match, reply in answers:
            if match(args):
                rc, out, err = reply
                if binary and isinstance(out, str):
                    out = out.encode("utf-8")
                if not binary and isinstance(out, bytes):
                    out = out.decode("utf-8")
                return rc, out, err
        return 1, (b"" if binary else ""), "сценарий не назвал ответа"
    return git


def _batch_bytes(blobs):
    """Ответ `cat-file --batch` в том виде, в каком его печатает настоящий git."""
    chunks = []
    for sha, body in blobs:
        raw = body.encode("utf-8")
        chunks.append(f"{sha} blob {len(raw)}\n".encode("utf-8") + raw + b"\n")
    return b"".join(chunks)


class HistoricalLinesReadsBytes(unittest.TestCase):
    """АВАРИЯ #1558 целиком: размер тела объявлен в БАЙТАХ."""

    def test_a_cyrillic_body_does_not_derail_the_second_blob(self):
        # Первое тело — кириллица: байт вдвое больше символов. Резка по байтам
        # обязана дойти до ВТОРОГО блоба; резка по символам промахивается.
        blobs = [("a" * 40, "строка один\nстрока два\n"),
                 ("b" * 40, "line_from_second_blob\n")]
        git = _fake_git([(lambda a: a[:2] == ("cat-file", "--batch"),
                          (0, _batch_bytes(blobs), ""))])
        lines, unread = P.historical_lines("/repo", [b for b, _ in blobs], git=git)
        self.assertEqual(unread, 0, "ни один блоб не обязан стать непрочитанным")
        self.assertIn("line_from_second_blob", lines,
                      "второй блоб ПОТЕРЯН — размер тела прочитан не как байты")
        self.assertIn("строка один", lines)

    def test_the_door_is_asked_in_binary_mode(self):
        record = []
        blobs = [("a" * 40, "строка\n")]
        git = _fake_git([(lambda a: a[:2] == ("cat-file", "--batch"),
                          (0, _batch_bytes(blobs), ""))], record=record)
        P.historical_lines("/repo", [b for b, _ in blobs], git=git)
        self.assertTrue(any(call[3] for call in record),
                        "`cat-file --batch` обязан спрашиваться БЕЗ декодирования")

    def test_a_missing_object_is_unread_not_an_empty_body(self):
        git = _fake_git([(lambda a: a[:2] == ("cat-file", "--batch"),
                          (0, b"deadbeef missing\n", ""))])
        lines, unread = P.historical_lines("/repo", ["deadbeef"], git=git)
        self.assertEqual((lines, unread), (set(), 1))

    def test_a_refusing_door_marks_every_blob_unread(self):
        git = _fake_git([(lambda a: a[:2] == ("cat-file", "--batch"),
                          (128, b"", "fatal"))])
        lines, unread = P.historical_lines("/repo", ["x" * 40, "y" * 40], git=git)
        self.assertEqual((lines, unread), (set(), 2))

    def test_a_door_that_answers_text_is_unmeasured_not_guessed(self):
        # Инъектированная дверь отдала СТРОКУ там, где размер объявлен в байтах.
        # Выдумывать кодировку нельзя — это НЕ ИЗМЕРЕНО целиком.
        def text_door(cwd, *args, stdin=None, binary=False):
            return 0, "deadbeef blob 7\nabcdefg\n", ""
        lines, unread = P.historical_lines("/repo", ["deadbeef"], git=text_door)
        self.assertEqual((lines, unread), (set(), 1))

    def test_no_blobs_is_a_measured_zero_not_unread(self):
        calls = []
        git = _fake_git([], record=calls)
        self.assertEqual(P.historical_lines("/repo", [], git=git), (set(), 0))
        self.assertEqual(calls, [], "пустому перечню git не задаётся ни одного вопроса")


class TheReadingOrderIsReproducible(unittest.TestCase):
    """Порядок чтения ПРОИЗВОЛЕН по смыслу, но ДЕТЕРМИНИРОВАН по прогонам.

    Истории дверь `origin_blob_history` отдаёт МНОЖЕСТВО — хронологии в нём нет
    вовсе. Сортировка не делает порядок осмысленным, она делает прогон
    ВОСПРОИЗВОДИМЫМ: без неё состав первой пачки (а значит и момент ранней
    остановки, и число «непрочитано») зависел бы от расположения хешей в
    словаре. Утверждение проверяемо, и мутация, снявшая сортировку, у соседних
    сцен ВЫЖИЛА (M41 прогона #1558).
    """

    def test_the_first_batch_is_the_sorted_prefix_of_the_history(self):
        blobs = {f"{i:040x}" for i in range(P.HISTORY_BATCH + 7)}
        sent = []

        def git(cwd, *args, stdin=None, binary=False):
            if args[:2] == ("cat-file", "--batch"):
                sent.append([x for x in (stdin or "").split("\n") if x.strip()])
                return 0, _batch_bytes([(sent[-1][0], "нечего\n")]), ""
            return 1, (b"" if binary else ""), "нет ответа"
        P.historical_lines("/repo", blobs, git=git)
        self.assertTrue(sent, "ни одной пачки не отправлено")
        self.assertEqual(sent[0], sorted(blobs)[:P.HISTORY_BATCH],
                         "первая пачка обязана быть ОТСОРТИРОВАННЫМ префиксом — "
                         "иначе прогон невоспроизводим")


class ProvenanceVerdictGenera(unittest.TestCase):
    """Пять родов, и они РАЗЛИЧИМЫ (инв. #17)."""

    def setUp(self):
        self.tmp = Path(subprocess.run(
            ["mktemp", "-d"], capture_output=True, text=True,
            check=True).stdout.strip())
        self.tree = self.tmp / "tree"
        (self.tree / "scripts").mkdir(parents=True)
        self.rel = "scripts/thing.py"

    def tearDown(self):
        subprocess.run(["rm", "-rf", str(self.tmp)], check=False)

    def _write(self, text):
        (self.tree / self.rel).write_text(text, encoding="utf-8")

    def _git(self, *, exists=True, base_text="", batch=None, show_rc=0):
        answers = [
            (lambda a: a[:2] == ("cat-file", "-e"),
             (0 if exists else 128, "", "")),
            (lambda a: a[0] == "show", (show_rc, base_text, "fatal" if show_rc else "")),
        ]
        if batch is not None:
            answers.append((lambda a: a[:2] == ("cat-file", "--batch"), (0, batch, "")))
        return _fake_git(answers)

    def test_rewritten_when_every_own_line_lived_in_history(self):
        self._write("общая строка\nстарая редакция\n")
        git = self._git(base_text="общая строка\nновая редакция\n",
                        batch=_batch_bytes([("a" * 40, "старая редакция\n")]))
        kind, why, detail = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", "abc123",
            git=git, history=lambda rel: {"a" * 40})
        self.assertEqual(kind, P.PROV_REWRITTEN, why)
        self.assertEqual((detail["own"], detail["novel"]), (1, 0))
        self.assertIn("РЕГРЕССИЕЙ", why)

    def test_novel_when_a_line_never_lived_in_history(self):
        self._write("общая строка\nникогда не было такого\n")
        git = self._git(base_text="общая строка\n",
                        batch=_batch_bytes([("a" * 40, "что-то другое\n")]))
        kind, why, detail = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", "abc123",
            git=git, history=lambda rel: {"a" * 40})
        self.assertEqual(kind, P.PROV_NOVEL, why)
        self.assertEqual(detail["novel"], 1)
        self.assertIn("никогда не было такого", why)

    def test_novel_does_not_claim_the_work_is_lost(self):
        # Обратная половина рода: `novel` обязан НАЗВАТЬ свою вторую ошибку —
        # переформулированную преемником строку он зовёт новой тоже.
        self._write("общая\nсвоя\n")
        git = self._git(base_text="общая\n",
                        batch=_batch_bytes([("a" * 40, "чужая\n")]))
        _kind, why, _detail = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", "abc123",
            git=git, history=lambda rel: {"a" * 40})
        self.assertIn("ПЕРЕФОРМУЛИРОВАЛ", why,
                      "род novel обязан называть, чего он НЕ доказывает")

    def test_no_own_is_a_measured_zero(self):
        self._write("одна\nдве\n")
        git = self._git(base_text="одна\nдве\nтри\n")
        kind, why, detail = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", "abc123",
            git=git, history=lambda rel: set())
        self.assertEqual(kind, P.PROV_NO_OWN, why)
        self.assertEqual(detail["own"], 0)
        self.assertIn("ЗАМЕР", why)

    def test_an_absolute_path_is_out_of_scope_not_unmeasured(self):
        kind, why, _d = P.provenance_verdict(
            str(self.tree), "/private/tmp/elsewhere/x.py", "/repo", "abc123",
            history=lambda rel: set())
        self.assertEqual(kind, P.PROV_OUT_OF_SCOPE, why)

    def test_a_base_named_only_by_ref_is_unmeasured(self):
        kind, why, _d = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", None, history=lambda rel: set())
        self.assertEqual(kind, P.PROV_UNMEASURED, why)
        self.assertIn("ADR-362", why)

    def test_a_missing_history_door_is_unmeasured_not_an_empty_history(self):
        self._write("своя\n")
        kind, why, _d = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", "abc123", history=None)
        self.assertEqual(kind, P.PROV_UNMEASURED, why)
        self.assertIn("не ввезена", why)

    def test_an_unreadable_tree_file_is_unmeasured(self):
        kind, why, _d = P.provenance_verdict(
            str(self.tree), "scripts/absent.py", "/repo", "abc123",
            git=self._git(), history=lambda rel: set())
        self.assertEqual(kind, P.PROV_UNMEASURED, why)
        self.assertIn("файл дерева не прочитан", why)

    def test_a_clone_that_cannot_answer_history_is_unmeasured(self):
        self._write("своя\n")
        kind, why, _d = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", "abc123",
            git=self._git(base_text=""), history=lambda rel: None)
        self.assertEqual(kind, P.PROV_UNMEASURED, why)
        self.assertIn("история пути", why)

    def test_a_show_failure_on_an_existing_path_is_unmeasured(self):
        self._write("своя\n")
        kind, why, _d = P.provenance_verdict(
            str(self.tree), self.rel, "/repo", "abc123",
            git=self._git(exists=True, show_rc=128),
            history=lambda rel: set())
        self.assertEqual(kind, P.PROV_UNMEASURED, why)
        self.assertIn("путь у вершины ЕСТЬ", why)


class ExistenceIsAskedByReturnCode(unittest.TestCase):
    """Склейка «пути у вершины НЕТ» с «git отказал» — измеренное за неизмеримость."""

    def setUp(self):
        self.tmp = Path(subprocess.run(["mktemp", "-d"], capture_output=True,
                                       text=True, check=True).stdout.strip())
        (self.tmp / "scripts").mkdir(parents=True)
        (self.tmp / "scripts/new.py").write_text("совсем новый файл\n",
                                                 encoding="utf-8")

    def tearDown(self):
        subprocess.run(["rm", "-rf", str(self.tmp)], check=False)

    def test_a_path_absent_at_the_tip_is_measured_not_unmeasured(self):
        record = []
        git = _fake_git([
            (lambda a: a[:2] == ("cat-file", "-e"), (128, "", "")),
            (lambda a: a[:2] == ("cat-file", "--batch"), (0, b"", "")),
        ], record=record)
        kind, why, detail = P.provenance_verdict(
            str(self.tmp), "scripts/new.py", "/repo", "abc123",
            git=git, history=lambda rel: set())
        self.assertEqual(kind, P.PROV_NOVEL, why)
        self.assertIs(detail["at_tip"], False)
        self.assertFalse(any(a[0] == "show" for _c, a, _s, _b in record),
                         "`git show` на отсутствующем пути не зовётся вовсе")

    def test_existence_is_not_judged_by_show_output(self):
        # Положительный контроль НА МЕРУ: подмена кода возврата `cat-file -e`
        # обязана СМЕНИТЬ вердикт. Не сменила ⇒ существование судится не им.
        calls = []
        git = _fake_git([
            (lambda a: a[:2] == ("cat-file", "-e"), (0, "", "")),
            (lambda a: a[0] == "show", (0, "совсем новый файл\n", "")),
        ], record=calls)
        kind, _why, _d = P.provenance_verdict(
            str(self.tmp), "scripts/new.py", "/repo", "abc123",
            git=git, history=lambda rel: set())
        self.assertEqual(kind, P.PROV_NO_OWN,
                         "при существующем пути содержимое базы обязано читаться")


class MonotonicityOfTheError(unittest.TestCase):
    """Непрочитанный блоб может только УКОРОТИТЬ объединение — и это несущее.

    Сцены идут ЧЕРЕЗ НАСТОЯЩИЙ :func:`historical_lines`, а не через засеянный
    кэш: кэш с ранней остановкой переиспользуется по своему правилу, и сцена на
    нём мерила бы это правило вместо монотонности (замер #1558 — так первая
    редакция этой пробы и покраснела, когда ранняя остановка появилась).
    """

    def setUp(self):
        self.tmp = Path(subprocess.run(["mktemp", "-d"], capture_output=True,
                                       text=True, check=True).stdout.strip())
        (self.tmp / "scripts").mkdir(parents=True)
        self.rel = "scripts/thing.py"
        #: Блобов НАРОЧНО больше одной пачки — иначе «часть истории не прочитана»
        #: не воспроизвести ни одной сценой.
        self.blobs = {f"{i:040x}" for i in range(P.HISTORY_BATCH + 36)}

    def tearDown(self):
        subprocess.run(["rm", "-rf", str(self.tmp)], check=False)

    def _door(self, first_chunk_body):
        """git, отвечающий ПЕРВОЙ пачке и отказывающий остальным.

        Ровно так и выглядит неполное объединение в жизни: часть версий
        прочитана, часть нет.
        """
        state = {"batch": 0}

        def git(cwd, *args, stdin=None, binary=False):
            if args[:2] == ("cat-file", "-e"):
                return 0, (b"" if binary else ""), ""
            if args[0] == "show":
                return 0, "общая\n", ""
            if args[:2] == ("cat-file", "--batch"):
                state["batch"] += 1
                if state["batch"] == 1 and first_chunk_body is not None:
                    shas = [x for x in (stdin or "").split("\n") if x.strip()]
                    return 0, _batch_bytes([(shas[0], first_chunk_body)]), ""
                return 1, b"", "fatal: отказ"
            return 1, (b"" if binary else ""), "сценарий не назвал ответа"
        return git

    def _verdict(self, tree_text, first_chunk_body):
        (self.tmp / self.rel).write_text(tree_text, encoding="utf-8")
        return P.provenance_verdict(str(self.tmp), self.rel, "/repo", "abc123",
                                    git=self._door(first_chunk_body),
                                    history=lambda rel: set(self.blobs))

    def test_rewritten_survives_unread_blobs_because_the_union_can_only_grow(self):
        kind, why, detail = self._verdict("общая\nсвоя\n", "своя\n")
        self.assertEqual(kind, P.PROV_REWRITTEN, why)
        self.assertGreater(detail["unread_blobs"], 0,
                           "сцена обязана оставить часть истории непрочитанной, "
                           "иначе она мерит не монотонность")
        self.assertIn("НЕ ПРОЧИТАНО", why,
                      "неполнота объединения обязана быть НАЗВАНА даже когда "
                      "вердикт от неё не меняется")

    def test_novel_with_unread_blobs_is_unmeasured_not_a_finding(self):
        kind, why, detail = self._verdict("общая\nсвоя\n", None)
        self.assertEqual(kind, P.PROV_UNMEASURED, why)
        self.assertIn("НЕПОЛНО", why)
        self.assertEqual(detail["novel"], 1)

    def test_novel_with_a_complete_union_is_a_finding(self):
        # Обратная половина: та же сцена, но объединение ПОЛНОЕ (история пуста,
        # и это ИЗМЕРЕНО — ни одного непрочитанного блоба).
        (self.tmp / self.rel).write_text("общая\nсвоя\n", encoding="utf-8")
        kind, _why, detail = P.provenance_verdict(
            str(self.tmp), self.rel, "/repo", "abc123",
            git=self._door(None), history=lambda rel: set())
        self.assertEqual(detail["unread_blobs"], 0)
        self.assertEqual(kind, P.PROV_NOVEL)

    def test_the_spared_remainder_is_the_only_source_of_unread(self):
        """Остаток ранней остановки — ЕДИНСТВЕННОЕ «непрочитано» этой сцены.

        Соседняя сцена оставляет непрочитанной ещё и часть ПАЧКИ (дверь отдаёт
        тело одного блоба из многих), поэтому «непрочитано > 0» в ней верно и
        БЕЗ остатка: мутация, потерявшая остаток, у неё ВЫЖИВАЕТ (M37 прогона
        #1558 — «убита НЕ ТЕМ»). Здесь пачка читается ЦЕЛИКОМ, и число обязано
        совпасть с остатком ТОЧНО.
        """
        blobs = sorted(f"{i:040x}" for i in range(P.HISTORY_BATCH + 12))

        def full_chunk(cwd, *args, stdin=None, binary=False):
            if args[:2] == ("cat-file", "-e"):
                return 0, (b"" if binary else ""), ""
            if args[0] == "show":
                return 0, "общая\n", ""
            if args[:2] == ("cat-file", "--batch"):
                shas = [x for x in (stdin or "").split("\n") if x.strip()]
                bodies = [(sha, "своя\n" if i == 0 else f"иная{i}\n")
                          for i, sha in enumerate(shas)]
                return 0, _batch_bytes(bodies), ""
            return 1, (b"" if binary else ""), "нет ответа"
        (self.tmp / self.rel).write_text("общая\nсвоя\n", encoding="utf-8")
        kind, why, detail = P.provenance_verdict(
            str(self.tmp), self.rel, "/repo", "abc123", git=full_chunk,
            history=lambda rel: set(blobs))
        self.assertEqual(kind, P.PROV_REWRITTEN, why)
        self.assertEqual(detail["unread_blobs"], len(blobs) - P.HISTORY_BATCH,
                         "остаток ранней остановки обязан быть НАЗВАН ТОЧНО")

    def test_the_early_stop_actually_spares_the_rest_of_the_history(self):
        calls = []

        def counting(cwd, *args, stdin=None, binary=False):
            if args[:2] == ("cat-file", "--batch"):
                calls.append(len([x for x in (stdin or "").split("\n") if x.strip()]))
                shas = [x for x in (stdin or "").split("\n") if x.strip()]
                return 0, _batch_bytes([(shas[0], "своя\n")]), ""
            if args[:2] == ("cat-file", "-e"):
                return 0, (b"" if binary else ""), ""
            return 0, "общая\n", ""
        (self.tmp / self.rel).write_text("общая\nсвоя\n", encoding="utf-8")
        kind, why, detail = P.provenance_verdict(
            str(self.tmp), self.rel, "/repo", "abc123", git=counting,
            history=lambda rel: set(self.blobs))
        self.assertEqual(kind, P.PROV_REWRITTEN, why)
        self.assertEqual(len(calls), 1,
                         "покрытие доказано первой пачкой — остаток читать незачем")
        self.assertGreaterEqual(detail["unread_blobs"],
                                len(self.blobs) - calls[0],
                                "непрочитанный остаток обязан быть НАЗВАН целиком")


class PartialUnionNeverAnswersForAnotherTree(unittest.TestCase):
    """Огрызок истории НЕ ВПРАВЕ отвечать о чужих «своих» строках.

    Положительный контроль дефекта, который РОЖДАЕТ ускорение: ранняя остановка
    оставляет часть истории непрочитанной, и строка второго дерева, лежащая в
    остатке, читалась бы как НОВАЯ. Кэш переиспользуется, только если он ПОЛНЫЙ
    либо уже ПОКРЫВАЕТ набор этого дерева.
    """

    def setUp(self):
        self.tmp = Path(subprocess.run(["mktemp", "-d"], capture_output=True,
                                       text=True, check=True).stdout.strip())
        for name in ("t1", "t2"):
            (self.tmp / name / "scripts").mkdir(parents=True)
        self.rel = "scripts/thing.py"
        self.blobs = {f"{i:040x}" for i in range(P.HISTORY_BATCH + 10)}

    def tearDown(self):
        subprocess.run(["rm", "-rf", str(self.tmp)], check=False)

    def _git(self):
        """ПЕРВАЯ пачка каждого обхода несёт «первая», следующие — «вторая».

        Номер пачки считается ПО ЗОВУ, а не по длине списка: последняя пачка
        короче первой, и мерка «длиннее одного» звала бы первой обе (замер
        #1558 — ровно так первая редакция сцены и промахнулась).
        """
        state = {"n": 0}

        def git(cwd, *args, stdin=None, binary=False):
            if args[:2] == ("cat-file", "-e"):
                return 0, (b"" if binary else ""), ""
            if args[0] == "show":
                return 0, "общая\n", ""
            if args[:2] == ("cat-file", "--batch"):
                state["n"] += 1
                shas = [x for x in (stdin or "").split("\n") if x.strip()]
                body = "первая\n" if state["n"] == 1 else "вторая\n"
                return 0, _batch_bytes([(shas[0], body)]), ""
            return 1, (b"" if binary else ""), "нет ответа"
        return git

    def test_a_partial_union_is_re_read_for_a_second_tree(self):
        (self.tmp / "t1" / self.rel).write_text("общая\nпервая\n", encoding="utf-8")
        (self.tmp / "t2" / self.rel).write_text("общая\nвторая\n", encoding="utf-8")
        cache, git = {}, self._git()
        first = P.provenance_verdict(str(self.tmp / "t1"), self.rel, "/repo",
                                     "abc123", git=git,
                                     history=lambda rel: set(self.blobs),
                                     hist_cache=cache)
        self.assertEqual(first[0], P.PROV_REWRITTEN, first[1])
        self.assertGreater(first[2]["unread_blobs"], 0, "кэш обязан быть ЧАСТИЧНЫМ")
        second = P.provenance_verdict(str(self.tmp / "t2"), self.rel, "/repo",
                                      "abc123", git=git,
                                      history=lambda rel: set(self.blobs),
                                      hist_cache=cache)
        self.assertEqual(second[0], P.PROV_REWRITTEN,
                         "строка второго дерева лежала в НЕПРОЧИТАННОМ остатке — "
                         "огрызок объявил бы её НОВОЙ")

    def test_a_complete_union_is_reused_without_asking_git_again(self):
        (self.tmp / "t1" / self.rel).write_text("общая\nпервая\n", encoding="utf-8")
        (self.tmp / "t2" / self.rel).write_text("общая\nпервая\n", encoding="utf-8")
        asked = []

        def git(cwd, *args, stdin=None, binary=False):
            if args[:2] == ("cat-file", "-e"):
                return 0, (b"" if binary else ""), ""
            if args[0] == "show":
                return 0, "общая\n", ""
            if args[:2] == ("cat-file", "--batch"):
                asked.append(1)
                shas = [x for x in (stdin or "").split("\n") if x.strip()]
                return 0, _batch_bytes([(shas[0], "первая\n")]), ""
            return 1, (b"" if binary else ""), "нет ответа"
        cache = {}
        one = {"x" * 40}
        P.provenance_verdict(str(self.tmp / "t1"), self.rel, "/repo", "abc123",
                             git=git, history=lambda rel: set(one), hist_cache=cache)
        before = len(asked)
        P.provenance_verdict(str(self.tmp / "t2"), self.rel, "/repo", "abc123",
                             git=git, history=lambda rel: set(one), hist_cache=cache)
        self.assertEqual(len(asked), before,
                         "ПОЛНОЕ объединение отвечает о любом наборе — второй "
                         "раз git спрашивать незачем")


class OwnLinesMatchesStep0a(unittest.TestCase):
    """Предмет оси — ровно тот набор, который шаг 0a зовёт «своим»."""

    def test_own_lines_is_the_same_set_difference_as_the_direction_axis(self):
        step0a = _load(STEP0A, "_step0a_for_own_lines")
        tree = "одна\n\n  \nдве\nтри\n"
        base = "одна\nчетыре\n"
        mine = P.own_lines(tree, base)
        # Дверь шага 0a считает тот же набор внутри `difference_direction`;
        # здесь воспроизводится её правило (непустые строки, порядок не предмет).
        tree_set = {ln for ln in tree.splitlines() if ln.strip()}
        base_set = {ln for ln in base.splitlines() if ln.strip()}
        self.assertEqual(mine, tree_set - base_set)
        self.assertTrue(hasattr(step0a, "difference_direction"))
        self.assertNotIn("", mine, "пустая строка своей не считается")


class TheDoorIsSingle(unittest.TestCase):
    """Своей копии ни у разбора, ни у выбора клона нет — и это меряется AST."""

    def test_step_0a_imports_the_verdict_instead_of_copying_it(self):
        tree = ast.parse(STEP0A.read_text(encoding="utf-8"))
        imports = [n for n in ast.walk(tree)
                   if isinstance(n, ast.ImportFrom)
                   and n.module == "own_line_provenance_census"]
        self.assertEqual(len(imports), 1,
                         "дверь оси ввозится РОВНО ОДНИМ ImportFrom")
        names = {a.name for a in imports[0].names}
        self.assertIn("provenance_verdict", names)
        self.assertNotIn("provenance_verdict",
                         {n.name for n in ast.walk(tree)
                          if isinstance(n, ast.FunctionDef)},
                         "своей `def provenance_verdict` у шага 0a быть не должно")

    def test_the_prober_imports_history_instead_of_walking_it(self):
        tree = ast.parse(PROBER.read_text(encoding="utf-8"))
        defs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("origin_blob_history", defs,
                         "своего обхода истории у прибора быть не должно")
        self.assertNotIn("blob_history_source", defs)

    def test_the_prober_never_calls_git_fetch(self):
        src = PROBER.read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            args = [a.value for a in node.args
                    if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            self.assertNotIn("fetch", args,
                             "`git fetch` сдвинул бы ссылку под соседними "
                             "дверями того же прогона (ADR-1112 п. 4)")


class PrefixClauseIsHonest(unittest.TestCase):
    """Приписка к приказу: все рода нулями, третий исход — только ненулевым."""

    def setUp(self):
        self.prefix = _load(PREFIX, "_prefix_for_provenance")

    def test_prefix_provenance_values_match_the_census_door(self):
        for name in ("PROV_REWRITTEN", "PROV_NOVEL", "PROV_NO_OWN",
                     "PROV_OUT_OF_SCOPE", "PROV_UNMEASURED"):
            self.assertEqual(getattr(self.prefix, name), getattr(P, name),
                             f"копия значения {name} разошлась с дверью")

    def test_every_genus_is_printed_as_a_zero(self):
        text = self.prefix.provenance_clause([], lead="")
        for word in ("ПЕРЕПИСАНО 0", "с НОВЫМИ строками 0", "своих строк нет вовсе 0"):
            self.assertIn(word, text)

    def test_an_empty_third_outcome_prints_no_unmeasured_word(self):
        rows = [{"provenance": P.PROV_REWRITTEN}]
        self.assertNotIn("НЕ ИЗМЕРЕНО", self.prefix.provenance_clause(rows))

    def test_a_row_without_the_key_is_absent_not_unmeasured(self):
        counts = self.prefix.provenance_counts([{"path": "a"}])
        self.assertEqual(counts[self.prefix.PROV_ABSENT], 1)
        self.assertEqual(counts[self.prefix.PROV_UNMEASURED], 0)

    def test_an_unknown_value_falls_to_unmeasured_not_to_silence(self):
        counts = self.prefix.provenance_counts([{"provenance": "что-то новое"}])
        self.assertEqual(counts[self.prefix.PROV_UNMEASURED], 1)

    def test_the_prompt_names_the_axis(self):
        src = PREFIX.read_text(encoding="utf-8")
        tree = ast.parse(src)
        called = {n.func.id for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("provenance_clause", called,
                      "приписка обязана печататься в самом приказе «поднять»")


class AggregateOverTrees(unittest.TestCase):
    """Агрегат по деревьям — fail-CLOSED, как у `trees_direction`."""

    def setUp(self):
        self.step0a = _load(STEP0A, "_step0a_for_provenance_aggregate")
        self.report = {"base_sha": "abc123",
                       "blob_history": {"state": "measured", "repo": "/repo",
                                        "base_sha": "abc123"}}

    def _door(self, verdicts):
        seq = list(verdicts)

        def verdict(tree, rel, repo, base_sha, *, git=None, history=None,
                    hist_cache=None):
            return seq.pop(0)
        return (verdict, P.PROV_NOVEL, P.PROV_REWRITTEN, P.PROV_UNMEASURED)

    def test_one_tree_with_novel_lines_outranks_every_rewritten_tree(self):
        door = self._door([
            (P.PROV_REWRITTEN, "переписано", {"own": 5}),
            (P.PROV_NOVEL, "8 из 28 своих строк база НЕ ВИДЕЛА", {"novel": 8}),
        ])
        kind, why = self.step0a.provenance_of(["/t1", "/t2"], "a.py", self.report,
                                              door=door)
        self.assertEqual(kind, P.PROV_NOVEL, why)
        self.assertIn("/t2", why)

    def test_unmeasured_is_not_laundered_into_rewritten(self):
        door = self._door([
            (P.PROV_REWRITTEN, "переписано", {"own": 5}),
            (P.PROV_UNMEASURED, "ПРОВЕНАНС НЕ ИЗМЕРЕН: причина", {}),
        ])
        kind, why = self.step0a.provenance_of(["/t1", "/t2"], "a.py", self.report,
                                              door=door)
        self.assertEqual(kind, P.PROV_UNMEASURED, why)

    def test_all_rewritten_names_the_total_and_refuses_to_amnesty(self):
        door = self._door([
            (P.PROV_REWRITTEN, "переписано", {"own": 5}),
            (P.PROV_REWRITTEN, "переписано", {"own": 7}),
        ])
        kind, why = self.step0a.provenance_of(["/t1", "/t2"], "a.py", self.report,
                                              door=door)
        self.assertEqual(kind, P.PROV_REWRITTEN, why)
        self.assertIn("12", why, "суммарное число своих строк обязано быть названо")
        self.assertIn("РЕГРЕССИЕЙ", why)

    def test_every_genus_is_counted_in_the_explanation_not_just_the_winner(self):
        """Род fail-CLOSED, но ЧИСЛА обязаны быть ВСЕ четыре.

        Деревьев у одного пути десяток (замер #1558 — десять), и «novel» без
        разбивки звучит так же, как прежняя находка БЕЗ оси, хотя девять из
        десяти несут текст, который база УЖЕ видела.
        """
        door = self._door([
            (P.PROV_REWRITTEN, "переписано", {"own": 5}),
            (P.PROV_REWRITTEN, "переписано", {"own": 3}),
            (P.PROV_NOVEL, "8 из 28 своих строк база НЕ ВИДЕЛА", {"novel": 8}),
        ])
        kind, why = self.step0a.provenance_of(["/t1", "/t2", "/t3"], "a.py",
                                              self.report, door=door)
        self.assertEqual(kind, P.PROV_NOVEL, why)
        self.assertIn("деревьев 3", why)
        self.assertIn("ПЕРЕПИСАНО 2", why)
        self.assertIn("с НОВЫМИ строками 1", why)
        self.assertIn("НЕ ИЗМЕРЕНО 0", why)

    def test_an_unmeasured_clone_is_named_not_silently_skipped(self):
        report = {"base_sha": "abc", "blob_history": {"state": "unmeasured",
                                                      "reason": "клон усечён"}}
        kind, why = self.step0a.provenance_of(["/t1"], "a.py", report,
                                              door=self._door([]))
        self.assertIsNone(kind)
        self.assertIn("клон усечён", why)

    def test_no_trees_is_unmeasured_not_a_clean_pass(self):
        kind, why = self.step0a.provenance_of([], "a.py", self.report,
                                              door=self._door([]))
        self.assertIsNone(kind)
        self.assertIn("ни одного дерева", why)

    def test_trees_without_own_lines_are_a_measured_zero(self):
        door = self._door([(P.PROV_NO_OWN, "своих нет", {"own": 0})])
        kind, why = self.step0a.provenance_of(["/t1"], "a.py", self.report,
                                              door=door)
        self.assertIsNone(kind)
        self.assertIn("ЗАМЕР", why)


class CliContract(unittest.TestCase):
    """Коды возврата и печать ВЫБОРА охвата."""

    def test_an_unreadable_log_is_code_2_with_a_named_reason(self):
        rc = P.main(["--log", "/nope/absent.jsonl", "--repo-root", str(ROOT)])
        self.assertEqual(rc, 2)

    def test_the_scope_is_an_input_and_the_choice_is_printed(self):
        src = PROBER.read_text(encoding="utf-8")
        self.assertIn("--repo-root", src)
        self.assertIn("ВЫБОР ПЕЧАТАЕТСЯ", src)
        self.assertIn("УМОЛЧАНИЕ: журнал дерева прибора", src)

    def test_the_prober_declares_it_only_reads(self):
        src = PROBER.read_text(encoding="utf-8")
        self.assertIn("прибор только ЧИТАЕТ", src)


class CensusAsksStep0aForTreeAndPath(unittest.TestCase):
    """Дерево и путь — ЕДИНСТВЕННЫМИ дверями шага 0a, без своей копии разбора."""

    class _Step0a:
        def __init__(self, rel=None, tree=None, rel_why=None, tree_why=None):
            self.calls = []
            self._rel, self._tree = rel, tree
            self._rel_why, self._tree_why = rel_why, tree_why

        def resolve_rel(self, path, root, git=None):
            self.calls.append(("resolve_rel", path))
            return self._rel, self._rel_why

        def declaring_tree(self, path, root, git=None, announce_cwd=None):
            self.calls.append(("declaring_tree", path))
            return self._tree, self._tree_why

    def test_both_doors_are_asked_and_neither_is_reimplemented(self):
        step0a = self._Step0a(rel="a.py", tree="/t1")
        seen = []

        def history(rel):
            seen.append(rel)
            return set()
        report = P.census([{"files": ["/t1/a.py"], "session": "s", "ts": "t"}],
                          "/repo", "abc", history=history, step0a=step0a,
                          root="/root", git=_fake_git([]))
        self.assertIn(("resolve_rel", "/t1/a.py"), step0a.calls)
        self.assertIn(("declaring_tree", "/t1/a.py"), step0a.calls)
        self.assertEqual(report["pairs"], 1)

    def test_a_refused_door_is_out_of_scope_with_a_named_reason(self):
        step0a = self._Step0a(rel=None, tree=None,
                              rel_why="рабочее дерево удалено")
        report = P.census([{"files": ["/gone/a.py"]}], "/repo", "abc",
                          history=lambda rel: set(), step0a=step0a, root="/root",
                          git=_fake_git([]))
        self.assertEqual(report["counts"][P.PROV_OUT_OF_SCOPE], 1)
        self.assertEqual(report["out_of_scope"][0]["why"], "рабочее дерево удалено")

    def test_a_door_that_raises_is_a_named_third_outcome_not_a_crash(self):
        """Падение двери — НЕ ИЗМЕРЕНО с причиной, а не смерть прибора.

        Журнал несёт записи, где оболочка не расщепила список, и «путь» в них —
        двадцать путей, склеенных пробелами. `declaring_tree` на такой строке
        поднимает `OSError: File name too long`. Замер #1558: полная перепись
        умерла на нём после 20 минут работы (инв. #17).
        """
        class _Raising(self._Step0a.__class__ if False else object):
            def resolve_rel(self, path, root, git=None):
                return "a.py", None

            def declaring_tree(self, path, root, git=None, announce_cwd=None):
                raise OSError(63, "File name too long")
        report = P.census([{"files": ["/t1/a.py /t2/b.py"]}], "/repo", "abc",
                          history=lambda rel: set(), step0a=_Raising(),
                          root="/root", git=_fake_git([]))
        self.assertEqual(report["counts"][P.PROV_OUT_OF_SCOPE], 1)
        self.assertIn("OSError", report["out_of_scope"][0]["why"])

    def test_the_second_door_is_not_asked_when_the_first_refuses(self):
        """При отказе `resolve_rel` второй двери вопрос НЕ задаётся вовсе.

        Порядок есть часть меры: именно он и уберегает прибор от склеенной
        строки, на которой `declaring_tree` падает.
        """
        asked = []

        class _Order:
            def resolve_rel(self, path, root, git=None):
                return None, "объявленная строка не путь, а 20 путей"

            def declaring_tree(self, path, root, git=None, announce_cwd=None):
                asked.append(path)
                return "/t1", None
        report = P.census([{"files": ["/t1/a.py /t2/b.py"]}], "/repo", "abc",
                          history=lambda rel: set(), step0a=_Order(),
                          root="/root", git=_fake_git([]))
        self.assertEqual(asked, [], "второй двери вопрос задан ВОПРЕКИ отказу первой")
        self.assertEqual(report["counts"][P.PROV_OUT_OF_SCOPE], 1)
        self.assertIn("20 путей", report["out_of_scope"][0]["why"])

    def test_the_same_pair_is_judged_once(self):
        """Повтор мерится ЧИСЛОМ ВЕРДИКТОВ, а не размером множества пар.

        ⚠️ `report["pairs"]` есть `len(seen_pairs)`, то есть МНОЖЕСТВО: при
        повторном суждении оно не меняется, и утверждение о нём ТАВТОЛОГИЧНО.
        Дефект ИЗМЕРЕН мутацией M22 прогона #1558 — она ВЫЖИЛА у пробы,
        утверждавшей `pairs == 1`.
        """
        step0a = self._Step0a(rel="a.py", tree="/t1")
        report = P.census([{"files": ["/t1/a.py"]}, {"files": ["/t1/a.py"]}],
                          "/repo", "abc", history=lambda rel: set(),
                          step0a=step0a, root="/root", git=_fake_git([]))
        self.assertEqual(sum(report["counts"].values()), 1,
                         "вердикт вынесен дважды об ОДНОЙ паре")
        self.assertEqual(report["pairs"], 1)


class ReportShape(unittest.TestCase):
    """`--json` несёт те же числа, что и проза."""

    def test_json_carries_every_genus(self):
        step0a = CensusAsksStep0aForTreeAndPath._Step0a(rel=None, tree=None,
                                                        rel_why="нет дерева")
        report = P.census([{"files": ["/x/a.py"]}], "/repo", "abc",
                          history=lambda rel: set(), step0a=step0a, root="/r",
                          git=_fake_git([]))
        doc = json.loads(json.dumps(report, ensure_ascii=False))
        for key in (P.PROV_REWRITTEN, P.PROV_NOVEL, P.PROV_NO_OWN,
                    P.PROV_OUT_OF_SCOPE, P.PROV_UNMEASURED):
            self.assertIn(key, doc["counts"])


if __name__ == "__main__":
    unittest.main()
