#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея оси СУБЪЕКТА ПРАВКИ (ADR-1375).

Каждая проба — положительный контроль измеренного состояния: ось отвечает
ИМЕНАМИ, а не адресом, и шесть её исходов РАЗЛИЧИМЫ (инв. #17). Дверь к git
инъектируется ЦЕЛИКОМ: ни одна проба к настоящему серверу не ходит.

FROZEN-DATE-OK: нет ни одной литеральной даты — ось о свежести не спрашивает
вовсе (момент объявления ей не нужен, см. шапку прибора).
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
MODULE_PATH = SCRIPTS / "edit_subject_provenance_census.py"


def _load():
    """Прибор ввозится ИЗ ДЕРЕВА ЭТОГО ТЕСТА, а не из того, что нашлось первым."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(
        "edit_subject_provenance_census", MODULE_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


M = _load()


class FakeGit:
    """Дверь к git, у которой ответ ОБЪЯВЛЕН сценой, а не добыт у машины.

    ``blobs`` — что лежит у вершины: ``{путь: текст}``. Путь, которого в словаре
    нет, у вершины ОТСУТСТВУЕТ, и `cat-file -e` отвечает об этом КОДОМ.
    """

    def __init__(self, blobs=None, show_rc=0, catfile_rc=None):
        self.blobs = dict(blobs or {})
        self.show_rc = show_rc
        self.catfile_rc = catfile_rc
        self.calls = []

    def __call__(self, cwd, *args):
        self.calls.append(tuple(args))
        if args[0] == "cat-file":
            rel = args[2].split(":", 1)[1]
            if self.catfile_rc is not None:
                return self.catfile_rc, "", "объявлено сценой"
            return (0, "", "") if rel in self.blobs else (1, "", "нет такого пути")
        if args[0] == "show":
            rel = args[1].split(":", 1)[1]
            if self.show_rc != 0:
                return self.show_rc, "", "объявлено сценой"
            return 0, self.blobs.get(rel, ""), ""
        raise AssertionError(f"ось позвала git неожиданной дверью: {args}")


def _tree(tmp, rel, text):
    path = Path(tmp) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return str(tmp)


@contextlib.contextmanager
def _patched(mod, name, value):
    """Подмена атрибута модуля с ВОЗВРАТОМ — единственный установщик.

    Прямое присваивание без возврата переживает сцену и вредит СОСЕДУ по
    процессу, а не автору (`.claude/rules/deployment.md` § «СОСЕД ПО
    ПРОЦЕССУ»): тасовка шардов однажды свела такие файлы вместе, и
    положительный контроль чужой двери замолчал.
    """
    was = getattr(mod, name)
    setattr(mod, name, value)
    try:
        yield
    finally:
        setattr(mod, name, was)


class DeclaredNames(unittest.TestCase):
    """Грамматика имени — ОБЪЯВЛЕНИЕ, а не догадка."""

    def test_qualified_names_of_defs_classes_and_module_constants(self):
        names, why = M.declared_names(
            "X = 1\n"
            "Y: int = 2\n"
            "def foo(a):\n"
            "    local = 3\n"
            "    return local\n"
            "class K:\n"
            "    C = 4\n"
            "    def m(self):\n"
            "        inner = 5\n"
            "    async def am(self):\n"
            "        pass\n")
        self.assertIsNone(why)
        self.assertEqual(names, frozenset({"X", "Y", "foo", "K", "K.C",
                                           "K.m", "K.am"}))

    def test_locals_are_not_declarations(self):
        """Локальная переменная объявлением НЕ является — иначе ось звала бы
        «чужим субъектом» любую переименованную временную."""
        names, _ = M.declared_names("def f():\n    tmp = 1\n    return tmp\n")
        self.assertEqual(names, frozenset({"f"}))

    def test_names_under_if_and_try_are_declarations(self):
        names, _ = M.declared_names(
            "import typing\n"
            "if typing.TYPE_CHECKING:\n"
            "    def gated():\n"
            "        pass\n"
            "try:\n"
            "    def tried():\n"
            "        pass\n"
            "except ImportError:\n"
            "    FALLBACK = None\n")
        self.assertIn("gated", names)
        self.assertIn("tried", names)
        self.assertIn("FALLBACK", names)

    def test_unparsable_source_is_a_named_reason_not_an_empty_measurement(self):
        names, why = M.declared_names("def broken(:\n", where="дерева")
        self.assertEqual(names, frozenset())
        self.assertIsNotNone(why)
        self.assertIn("НЕ РАЗОБРАНЫ", why)
        self.assertIn("дерева", why)

    def test_parsing_is_ast_not_execution(self):
        """Разбор НЕ исполняет байты: модуль, который при импорте упал бы,
        разбирается без единого побочного действия."""
        names, why = M.declared_names("raise SystemExit(7)\nZ = 1\n")
        self.assertIsNone(why)
        self.assertEqual(names, frozenset({"Z"}))


class SubjectVerdictOutcomes(unittest.TestCase):
    """Шесть исходов, и они РАЗЛИЧИМЫ."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp(prefix="c1564subj")

    def test_absolute_path_is_out_of_scope(self):
        kind, why, _ = M.subject_verdict("/tree", "/abs/x.py", "/repo", "abc",
                                         git=FakeGit())
        self.assertEqual(kind, M.SUBJ_OUT_OF_SCOPE)
        self.assertIn("АБСОЛЮТНЫЙ", why)

    def test_a_language_without_a_grammar_is_a_named_boundary_not_unmeasured(self):
        """«Я не спрашивал» и «я спросил и не смог» — РАЗНЫЕ исходы.

        Пример переехал с `docs/STATE.md` на `*.yaml` ОСОЗНАННО (ADR-1376):
        утверждений столько же и они те же, но `*.md` с этого решения СУДИТСЯ,
        и прежний пример утверждал бы обратное новому поведению. Обратная
        половина — :meth:`test_markup_is_judged_not_a_coverage_boundary`.
        """
        git = FakeGit({"x.yaml": "a: 1\n"})
        kind, why, _ = M.subject_verdict(self.tmp, "x.yaml", "/repo",
                                         "abc", git=git)
        self.assertEqual(kind, M.SUBJ_NO_GRAMMAR)
        self.assertNotEqual(kind, M.SUBJ_UNMEASURED)
        self.assertIn("ГРАНИЦА ОХВАТА", why)
        self.assertEqual(git.calls, [],
                         "у пути вне грамматики имён git не спрашивают вовсе")

    def test_missing_base_sha_is_unmeasured(self):
        kind, why, _ = M.subject_verdict(self.tmp, "a.py", "/repo", "",
                                         git=FakeGit())
        self.assertEqual(kind, M.SUBJ_UNMEASURED)
        self.assertIn("не названа sha", why)

    def test_unreadable_tree_file_is_unmeasured(self):
        kind, why, _ = M.subject_verdict(self.tmp, "gone.py", "/repo", "abc",
                                         git=FakeGit())
        self.assertEqual(kind, M.SUBJ_UNMEASURED)
        self.assertIn("файл дерева не прочитан", why)

    def test_tree_without_any_name_is_a_measurement_not_a_refusal(self):
        tree = _tree(self.tmp, "plain.py", "print(1)\n")
        kind, why, detail = M.subject_verdict(tree, "plain.py", "/repo", "abc",
                                              git=FakeGit())
        self.assertEqual(kind, M.SUBJ_NO_NAMES)
        self.assertIn("ЗАМЕР", why)
        self.assertEqual(detail["mine"], 0)

    def test_path_absent_at_tip_names_every_name_as_foreign(self):
        tree = _tree(self.tmp, "new.py", "def a():\n    pass\ndef b():\n    pass\n")
        git = FakeGit({})          # вершина этого пути не знает вовсе
        kind, why, detail = M.subject_verdict(tree, "new.py", "/repo", "abcdef123",
                                              git=git)
        self.assertEqual(kind, M.SUBJ_OTHER)
        self.assertFalse(detail["at_tip"])
        self.assertEqual(detail["absent"], 2)
        self.assertIn("ЦЕЛИКОМ", why)

    def test_absence_at_tip_is_asked_by_exit_code_not_by_output(self):
        """`cat-file -e` на успехе МОЛЧИТ: «пусто ⇒ пути нет» было бы подменой
        измеренного состояния вердиктом (урок ADR-1112 п. 4)."""
        tree = _tree(self.tmp, "x.py", "def a():\n    pass\n")
        git = FakeGit({"x.py": "def a():\n    pass\n"}, catfile_rc=1)
        kind, _, detail = M.subject_verdict(tree, "x.py", "/repo", "abc", git=git)
        self.assertEqual(kind, M.SUBJ_OTHER)
        self.assertFalse(detail["at_tip"])
        self.assertNotIn(("show", "abc:x.py"), git.calls)

    def test_git_show_refusal_is_unmeasured_not_a_finding(self):
        tree = _tree(self.tmp, "y.py", "def a():\n    pass\n")
        git = FakeGit({"y.py": "def a():\n    pass\n"}, show_rc=128)
        kind, why, _ = M.subject_verdict(tree, "y.py", "/repo", "abc", git=git)
        self.assertEqual(kind, M.SUBJ_UNMEASURED)
        self.assertIn("rc=128", why)

    def test_unparsable_tip_is_unmeasured_and_says_which_side(self):
        tree = _tree(self.tmp, "z.py", "def a():\n    pass\n")
        git = FakeGit({"z.py": "def broken(:\n"})
        kind, why, _ = M.subject_verdict(tree, "z.py", "/repo", "abc", git=git)
        self.assertEqual(kind, M.SUBJ_UNMEASURED)
        self.assertIn("вершины", why)

    def test_tip_knowing_every_name_is_same_subject_and_does_not_lift(self):
        tree = _tree(self.tmp, "s.py", "def a():\n    return 2\n")
        git = FakeGit({"s.py": "def a():\n    return 1\nX = 0\n"})
        kind, why, detail = M.subject_verdict(tree, "s.py", "/repo", "abcdef123",
                                              git=git)
        self.assertEqual(kind, M.SUBJ_SAME)
        self.assertEqual(detail["absent"], 0)
        self.assertIn("ось не решает", why,
                      "слабый род обязан СКАЗАТЬ, что находку не снимает")

    def test_one_name_absent_at_tip_is_named_in_the_reason(self):
        tree = _tree(self.tmp, "m.py",
                     "def kept():\n    pass\ndef added_by_me():\n    pass\n")
        git = FakeGit({"m.py": "def kept():\n    pass\n"})
        kind, why, detail = M.subject_verdict(tree, "m.py", "/repo", "abcdef123",
                                              git=git)
        self.assertEqual(kind, M.SUBJ_OTHER)
        self.assertEqual(detail["absent"], 1)
        self.assertIn("added_by_me", why)
        self.assertNotIn("kept", detail["absent_sample"])

    def test_foreign_names_are_capped_and_the_rest_counted(self):
        mine = "".join(f"def f{i}():\n    pass\n" for i in range(M.NAMES_NAMED + 3))
        tree = _tree(self.tmp, "many.py", mine)
        kind, why, detail = M.subject_verdict(tree, "many.py", "/repo", "abc",
                                              git=FakeGit({"many.py": "X = 1\n"}))
        self.assertEqual(kind, M.SUBJ_OTHER)
        self.assertEqual(len(detail["absent_sample"]), M.NAMES_NAMED)
        self.assertIn("и ещё 3", why)


class WhyTheAxisExists(unittest.TestCase):
    """Положительные контроли ПРЕДМЕТА: ось отвечает об ИМЕНИ, а не о строке."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp(prefix="c1564why")

    def test_reformulated_signature_is_the_same_subject(self):
        """Замер #1558: ось СТРОКИ зовёт переформулированную подпись НОВОЙ.
        Ось ИМЕНИ обязана сказать «субъект тот же» — иначе она не отличается
        от соседки ни одним ответом."""
        tree = _tree(self.tmp, "r.py",
                     "def door(poisoned: bool = False, limit=None) -> tuple:\n"
                     "    return ()\n")
        git = FakeGit({"r.py": "def door(poisoned: bool = False) -> tuple:\n"
                               "    return ()\n"})
        kind, _, _ = M.subject_verdict(tree, "r.py", "/repo", "abc", git=git)
        self.assertEqual(kind, M.SUBJ_SAME)

    def test_a_rename_is_a_foreign_subject_even_at_the_same_address(self):
        """Обратная половина: та же СТРОКА-адрес, другое ИМЯ — находка."""
        tree = _tree(self.tmp, "r2.py", "def door_v2():\n    return ()\n")
        git = FakeGit({"r2.py": "def door():\n    return ()\n"})
        kind, why, _ = M.subject_verdict(tree, "r2.py", "/repo", "abc", git=git)
        self.assertEqual(kind, M.SUBJ_OTHER)
        self.assertIn("door_v2", why)

    def test_pure_reordering_keeps_the_subject(self):
        """Класс ADR-1222 (слепота к ПОРЯДКУ) оси имени не вредит: перестановка
        функций субъекта не меняет, и ось честно зовёт его тем же."""
        tree = _tree(self.tmp, "o.py",
                     "def b():\n    pass\ndef a():\n    pass\n")
        git = FakeGit({"o.py": "def a():\n    pass\ndef b():\n    pass\n"})
        kind, _, _ = M.subject_verdict(tree, "o.py", "/repo", "abc", git=git)
        self.assertEqual(kind, M.SUBJ_SAME)


class TipCache(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp(prefix="c1564cache")

    def test_tip_is_asked_once_per_path_not_once_per_tree(self):
        t1 = _tree(self.tmp, "one/c.py", "def a():\n    pass\n")
        t2 = _tree(Path(self.tmp) / "two", "c.py", "def a():\n    pass\n")
        git = FakeGit({"c.py": "def a():\n    pass\n"})
        cache: dict = {}
        M.subject_verdict(str(Path(t1) / "one"), "c.py", "/repo", "abc",
                          git=git, tip_cache=cache)
        before = len(git.calls)
        M.subject_verdict(t2, "c.py", "/repo", "abc", git=git, tip_cache=cache)
        self.assertEqual(len(git.calls), before,
                         "имена вершины не зависят от дерева — второй вопрос "
                         "серверу был бы платой без ответа")

    def test_cache_key_carries_the_sha_so_a_new_tip_is_re_asked(self):
        t = _tree(self.tmp, "k.py", "def a():\n    pass\n")
        git = FakeGit({"k.py": "def a():\n    pass\n"})
        cache: dict = {}
        M.subject_verdict(t, "k.py", "/repo", "sha1", git=git, tip_cache=cache)
        n = len(git.calls)
        M.subject_verdict(t, "k.py", "/repo", "sha2", git=git, tip_cache=cache)
        self.assertGreater(len(git.calls), n)


class Census(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp(prefix="c1564cen")

    class _Step0a:
        """Двери шага 0a, объявленные сценой."""

        def __init__(self, refuse=()):
            self.refuse = set(refuse)

        def resolve_rel(self, text, root):
            if text in self.refuse:
                return None, "сцена: путь не разобран"
            if "::" not in text:
                return None, "сцена: строка не несёт пары"
            return text.split("::", 1)[1], None

        def declaring_tree(self, text, root):
            return text.split("::", 1)[0], None

    def test_pairs_are_deduplicated_and_findings_collected(self):
        tree = _tree(self.tmp, "c.py", "def mine():\n    pass\n")
        git = FakeGit({"c.py": "X = 1\n"})
        entries = [{"files": [f"{tree}::c.py"], "ts": "t", "session": "s"},
                   {"files": [f"{tree}::c.py"], "ts": "t2", "session": "s2"}]
        rep = M.census(entries, "/repo", "abcdef123", step0a=self._Step0a(),
                       root=self.tmp, git=git)
        self.assertEqual(rep["pairs_total"], 1)
        self.assertEqual(rep["tally"][M.SUBJ_OTHER], 1)
        self.assertEqual(len(rep["findings"]), 1)

    def test_a_refused_door_is_out_of_scope_with_a_named_reason(self):
        rep = M.census([{"files": ["bad"]}], "/repo", "abc",
                       step0a=self._Step0a(refuse={"bad"}), root=self.tmp,
                       git=FakeGit())
        self.assertEqual(rep["tally"][M.SUBJ_OUT_OF_SCOPE], 1)
        self.assertTrue(rep["pairs"][0]["why"])

    def test_a_raising_door_does_not_kill_the_census(self):
        class Boom(self._Step0a):
            def resolve_rel(self, text, root):
                raise OSError("File name too long")

        rep = M.census([{"files": ["x" * 300]}], "/repo", "abc",
                       step0a=Boom(), root=self.tmp, git=FakeGit())
        self.assertEqual(rep["tally"][M.SUBJ_OUT_OF_SCOPE], 1)
        self.assertIn("OSError", rep["pairs"][0]["why"])

    def test_out_of_scope_counts_strings_and_stays_out_of_the_denominator(self):
        """Знаменатель — ПАРЫ, а «вне охвата» — СТРОКИ: у неразобранной строки
        пары нет вовсе, и сложить их значило бы выдать сумму, противоречащую
        знаменателю (замер #1564: 129 против 102)."""
        rep = M.census([{"files": ["bad1", "bad2", "bad3"]}], "/repo", "abc",
                       step0a=self._Step0a(refuse={"bad1", "bad2", "bad3"}),
                       root=self.tmp, git=FakeGit())
        self.assertEqual(rep["tally"][M.SUBJ_OUT_OF_SCOPE], 3)
        self.assertEqual(rep["pairs_total"], 0)
        text = "\n".join(M._render(rep, "сцена"))
        self.assertIn("вне охвата СТРОК объявления: 3", text)
        self.assertIn("о которых СПРОШЕНО: 0", text)

    def test_non_list_files_field_is_skipped_without_crashing(self):
        rep = M.census([{"files": "not-a-list"}], "/repo", "abc",
                       step0a=self._Step0a(), root=self.tmp, git=FakeGit())
        self.assertEqual(rep["pairs_total"], 0)


class ModuleDiscipline(unittest.TestCase):
    """Правила, которые меряются AST самого прибора, а не прозой."""

    def setUp(self):
        self.tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))

    def test_the_module_never_calls_git_fetch(self):
        """`git fetch` сдвинул бы refs/remotes под соседними дверями того же
        прогона (урок ADR-1112 п. 4)."""
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotEqual(node.value, "fetch")

    def test_the_module_never_executes_the_bytes_it_judges(self):
        banned = {"exec", "eval", "compile", "import_module", "exec_module"}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = getattr(fn, "id", None) or getattr(fn, "attr", None)
                self.assertNotIn(name, banned)

    def test_the_declared_vocabulary_has_exactly_one_unmeasured_genus(self):
        genera = {M.SUBJ_OTHER, M.SUBJ_SAME, M.SUBJ_NO_NAMES, M.SUBJ_NO_GRAMMAR,
                  M.SUBJ_OUT_OF_SCOPE, M.SUBJ_UNMEASURED}
        self.assertEqual(len(genera), 6)
        self.assertEqual(M.SUBJECT_FINDING_KINDS, (M.SUBJ_OTHER,))

    def test_step_0a_imports_this_very_door(self):
        """У шага 0a своей копии правила нет: разойдись они — две меры одного
        прогона отвечали бы разное об одном дереве."""
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        import check_undelivered_work as step0a
        # ⚠️ Сверять надо с ввозом ПО ИМЕНИ, а не с нашей копией `M`: два
        # независимых ввоза одного файла дают РАЗНЫЕ объекты, и `is` против
        # копии краснел бы на ВЕРНОМ коде. Вопрос «та же ли реализация»
        # отвечает ТОЛЬКО `is` — сверка `__qualname__` пережила бы мутанта,
        # завёвшего свою `def` с тем же именем (урок ADR-1239 п. 1).
        import edit_subject_provenance_census as canon
        door = step0a._import_subject()
        self.assertIs(door[0], canon.subject_verdict)
        self.assertEqual(door[1], canon.SUBJ_OTHER)
        self.assertEqual(door[4], (canon.SUBJ_SAME, canon.SUBJ_OTHER,
                                   canon.SUBJ_NO_NAMES, canon.SUBJ_NO_GRAMMAR,
                                   canon.SUBJ_OUT_OF_SCOPE,
                                   canon.SUBJ_UNMEASURED))


class Cli(unittest.TestCase):
    """Три исхода `main` РАЗЛИЧИМЫ кодом возврата, и охват ПЕЧАТАЕТСЯ."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="c1564cli"))

    def _run(self, argv, step0a=None, tip=("abcdef123", None)):
        """(код, stdout, stderr). Потоки РАЗДЕЛЕНЫ намеренно: выбор охвата едет
        в stderr, чтобы `--json` оставался разбираемым, — и проба обязана
        смотреть туда же, куда смотрит читатель."""
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        real_step, real_tip = M._import_step_0a, M._import_tip_door
        if step0a is not None:
            M._import_step_0a = lambda: step0a
        M._import_tip_door = lambda: (lambda root, branch: tip)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = M.main(argv)
        finally:
            M._import_step_0a, M._import_tip_door = real_step, real_tip
        return rc, out.getvalue(), err.getvalue()

    class _Step0a:
        def __init__(self, repo, state="measured"):
            self.repo, self.state = repo, state

        def blob_history_source(self, root, base_sha):
            if self.state != "measured":
                return {"state": "unmeasured", "reason": "сцена: клон усечён"}
            return {"state": "measured", "repo": self.repo}

        def resolve_rel(self, text, root):
            return (text.split("::", 1)[1], None) if "::" in text else (None, "нет пары")

        def declaring_tree(self, text, root):
            return text.split("::", 1)[0], None

    def _log(self, rows):
        import json
        path = self.tmp / "log.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        return str(path)

    def test_unreadable_log_is_code_2(self):
        rc, out, err = self._run(["--log", str(self.tmp / "nope.jsonl")],
                            step0a=self._Step0a("/repo"))
        self.assertEqual(rc, 2)
        self.assertIn("НЕ ПРОЧИТАН", out)

    def test_truncated_clone_is_code_2_with_its_own_reason(self):
        rc, out, err = self._run(["--log", self._log([])],
                            step0a=self._Step0a("/repo", state="unmeasured"))
        self.assertEqual(rc, 2)
        self.assertIn("усечён", out)

    def test_tip_not_obtained_is_code_2(self):
        rc, out, err = self._run(["--log", self._log([])],
                            step0a=self._Step0a("/repo"),
                            tip=(None, "сервер не ответил"))
        self.assertEqual(rc, 2)
        self.assertIn("сервер не ответил", out)

    def test_no_pairs_at_all_is_code_2_not_a_clean_zero(self):
        rc, out, err = self._run(["--log", self._log([{"files": []}])],
                            step0a=self._Step0a("/repo"))
        self.assertEqual(rc, 2)
        self.assertIn("НИ ОДНОЙ пары", out)

    def test_default_coverage_is_printed_even_on_the_earliest_refusal(self):
        rc, out, err = self._run(["--repo-root", str(self.tmp)],
                                 step0a=self._Step0a("/repo"))
        self.assertEqual(rc, 2)
        self.assertIn("УМОЛЧАНИЕ", err)
        self.assertIn("НЕ ПРОЧИТАН", out)

    def test_json_stays_parseable_because_the_choice_rides_in_stderr(self):
        import json
        tree = _tree(self.tmp, "p.py", "def a():\n    pass\n")
        real = M._git
        M._git = FakeGit({"p.py": "def a():\n    pass\n"})
        try:
            rc, out, err = self._run(["--json", "--log",
                                      self._log([{"files": [f"{tree}::p.py"]}])],
                                     step0a=self._Step0a("/repo"))
        finally:
            M._git = real
        self.assertEqual(rc, 0)
        self.assertIn("охват", err)
        self.assertEqual(json.loads(out)["coverage_choice"],
                         err.strip().removeprefix("охват: "))

    def test_a_clean_measurement_is_code_0(self):
        tree = _tree(self.tmp, "ok.py", "def a():\n    pass\n")
        real = M._git
        M._git = FakeGit({"ok.py": "def a():\n    pass\n"})
        try:
            rc, out, err = self._run(["--log", self._log([{"files": [f"{tree}::ok.py"]}])],
                                step0a=self._Step0a("/repo"))
        finally:
            M._git = real
        self.assertEqual(rc, 0)
        self.assertIn("ЗАМЕР НУЛЯ", out)

    def test_a_foreign_subject_is_code_1(self):
        tree = _tree(self.tmp, "f.py", "def only_mine():\n    pass\n")
        real = M._git
        M._git = FakeGit({"f.py": "X = 1\n"})
        try:
            rc, out, err = self._run(["--log", self._log([{"files": [f"{tree}::f.py"]}])],
                                step0a=self._Step0a("/repo"))
        finally:
            M._git = real
        self.assertEqual(rc, 1)
        self.assertIn("only_mine", out)

    def test_json_mode_prints_the_report(self):
        import json
        tree = _tree(self.tmp, "j.py", "def a():\n    pass\n")
        real = M._git
        M._git = FakeGit({"j.py": "def a():\n    pass\n"})
        try:
            rc, out, err = self._run(["--json", "--log",
                                 self._log([{"files": [f"{tree}::j.py"]}])],
                                step0a=self._Step0a("/repo"))
        finally:
            M._git = real
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["tally"][M.SUBJ_SAME], 1)


class PrefixClauseIsHonest(unittest.TestCase):
    """Приписка к приказу: все рода нулями, третий исход — только ненулевым."""

    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "_prefix_for_subject", SCRIPTS / "lib" / "undelivered_prefix.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.prefix = mod

    def test_prefix_subject_values_match_the_census_door(self):
        """Копия ЗНАЧЕНИЙ в классификаторе промпта — названный выбор (он не
        ввозит ни одного модуля), и держит её ровно этот контроль."""
        for name in ("SUBJ_SAME", "SUBJ_OTHER", "SUBJ_NO_NAMES",
                     "SUBJ_NO_GRAMMAR", "SUBJ_OUT_OF_SCOPE", "SUBJ_UNMEASURED"):
            self.assertEqual(getattr(self.prefix, name), getattr(M, name),
                             f"копия значения {name} разошлась с дверью")

    def test_every_genus_is_printed_as_a_zero(self):
        """Мутация M34 первого прогона ВЫЖИЛА: те же слова печатает и раздел ПО
        ПАРАМ, поэтому «есть где-нибудь в тексте» разделов не различает.
        Смотреть надо В ГОЛОВУ — туда, где читатель видит числа ПО ПУТЯМ."""
        text = self.prefix.subject_clause([], lead="")
        head = text.split("по ПАРАМ")[0]
        for word in ("ЧУЖОЙ СУБЪЕКТ 0", "субъект на базе ЕСТЬ 0",
                     "имён не объявляет вовсе 0"):
            self.assertIn(word, head)

    def test_an_empty_third_outcome_prints_no_unmeasured_word(self):
        rows = [{"subject": M.SUBJ_SAME}]
        self.assertNotIn("НЕ ИЗМЕРЕНО", self.prefix.subject_clause(rows))

    def test_the_coverage_boundary_is_named_separately_from_unmeasured(self):
        rows = [{"subject": M.SUBJ_NO_GRAMMAR}]
        text = self.prefix.subject_clause(rows)
        self.assertIn("ГРАНИЦА ОХВАТА", text)
        self.assertNotIn("НЕ ИЗМЕРЕНО", text)

    def test_a_row_without_the_key_is_absent_not_unmeasured(self):
        counts = self.prefix.subject_counts([{"path": "a"}])
        self.assertEqual(counts[self.prefix.SUBJ_ABSENT], 1)
        self.assertEqual(counts[self.prefix.SUBJ_UNMEASURED], 0)

    def test_an_unknown_value_falls_to_unmeasured_not_to_silence(self):
        counts = self.prefix.subject_counts([{"subject": "что-то новое"}])
        self.assertEqual(counts[self.prefix.SUBJ_UNMEASURED], 1)

    def test_the_prompt_names_the_axis(self):
        tree = ast.parse((SCRIPTS / "lib" / "undelivered_prefix.py")
                         .read_text(encoding="utf-8"))
        called = {n.func.id for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("subject_clause", called,
                      "ось, не названная в промпте, читателю приказа не видна")


class AggregateOverTrees(unittest.TestCase):
    """Агрегат по деревьям ЗЕРКАЛЕН соседкам: находка перебивает мягкий род."""

    def setUp(self):
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        import check_undelivered_work as step0a
        self.step0a = step0a
        self.report = {"blob_history": {"state": "measured", "repo": "/repo"},
                       "base_sha": "abcdef123"}

    def _door(self, verdicts):
        """Дверь оси, чьи ответы ОБЪЯВЛЕНЫ сценой (по дереву, по порядку)."""
        seq = list(verdicts)

        def verdict(tree, rel, repo, base_sha, *, git=None, tip_cache=None):
            return seq.pop(0)

        return (verdict, M.SUBJ_OTHER, M.SUBJ_SAME, M.SUBJ_UNMEASURED,
                (M.SUBJ_SAME, M.SUBJ_OTHER, M.SUBJ_NO_NAMES, M.SUBJ_NO_GRAMMAR,
                 M.SUBJ_OUT_OF_SCOPE, M.SUBJ_UNMEASURED))

    def test_one_foreign_subject_outranks_every_soft_genus(self):
        kind, why = self.step0a.subject_of(
            ["t1", "t2"], "a.py", self.report,
            door=self._door([(M.SUBJ_SAME, "своё", {"mine": 3}),
                             (M.SUBJ_OTHER, "чужое имя zzz", {"absent": 1})]))
        self.assertEqual(kind, M.SUBJ_OTHER)
        self.assertIn("zzz", why)

    def test_unmeasured_outranks_same_but_not_other(self):
        kind, _ = self.step0a.subject_of(
            ["t1", "t2"], "a.py", self.report,
            door=self._door([(M.SUBJ_SAME, "своё", {"mine": 1}),
                             (M.SUBJ_UNMEASURED, "git отказал", {})]))
        self.assertEqual(kind, M.SUBJ_UNMEASURED)

    def test_all_same_says_out_loud_that_it_does_not_lift(self):
        kind, why = self.step0a.subject_of(
            ["t1"], "a.py", self.report,
            door=self._door([(M.SUBJ_SAME, "своё", {"mine": 4})]))
        self.assertEqual(kind, M.SUBJ_SAME)
        self.assertIn("ось не решает", why)

    def test_coverage_boundary_is_returned_as_its_own_measured_genus(self):
        """НАХОДКА ЖИВОГО ПРОГОНА #1564: отдай здесь `None` — и по ПАРАМ сводка
        скажет «не Python 33», а по ПУТЯМ те же находки напечатаются как
        «НЕ ИЗМЕРЕНО 4». ИЗМЕРЕННАЯ ГРАНИЦА ОХВАТА не есть неизмеримость."""
        kind, why = self.step0a.subject_of(
            ["t1", "t2"], "a.md", self.report,
            door=self._door([(M.SUBJ_NO_GRAMMAR, "не python", {}),
                             (M.SUBJ_NO_GRAMMAR, "не python", {})]))
        self.assertEqual(kind, M.SUBJ_NO_GRAMMAR)
        self.assertIsNotNone(kind)
        self.assertIn("ГРАНИЦА ОХВАТА", why)
        self.assertIn("язык без грамматики имён (граница охвата) 2", why,
                      "замер без своих чисел замером не выглядит (урок ADR-1374)")

    def test_a_tree_without_names_is_its_own_genus_not_the_boundary(self):
        """Обратная половина: ЗАМЕР «имён нет» и ГРАНИЦА ОХВАТА — РАЗНЫЕ
        состояния, и склеить их значило бы потерять одно из двух."""
        kind, why = self.step0a.subject_of(
            ["t1"], "a.py", self.report,
            door=self._door([(M.SUBJ_NO_NAMES, "имён нет", {"mine": 0})]))
        self.assertEqual(kind, M.SUBJ_NO_NAMES)
        self.assertIn("ЗАМЕР", why)
        self.assertNotIn("ГРАНИЦА ОХВАТА", why)

    def test_only_out_of_scope_left_is_unmeasured_with_its_numbers(self):
        kind, why = self.step0a.subject_of(
            ["t1"], "a.py", self.report,
            door=self._door([(M.SUBJ_OUT_OF_SCOPE, "строка не разобрана", {})]))
        self.assertIsNone(kind)
        self.assertIn("НЕ ИЗМЕРЕН", why)
        self.assertIn("вне охвата 1", why)

    def test_a_door_with_a_shorter_vocabulary_does_not_guess_the_order(self):
        """Имена рода остатка берутся ИЗ ВОКАБУЛЯРА ДВЕРИ позиционно; дверь
        иной длины остатка не именует вовсе — третий исход, а не догадка."""
        door = (lambda *a, **k: (M.SUBJ_NO_GRAMMAR, "не python", {}),
                M.SUBJ_OTHER, M.SUBJ_SAME, M.SUBJ_UNMEASURED,
                (M.SUBJ_SAME, M.SUBJ_OTHER, M.SUBJ_UNMEASURED))
        kind, why = self.step0a.subject_of(["t1"], "a.md", self.report,
                                           door=door)
        self.assertIsNone(kind)
        self.assertIn("вокабуляр", why)
        self.assertIn("из 3 родов", why)

    def test_a_truncated_clone_is_unmeasured_not_a_clean_pass(self):
        kind, why = self.step0a.subject_of(
            ["t1"], "a.py",
            {"blob_history": {"state": "unmeasured", "reason": "клон усечён"}},
            door=self._door([]))
        self.assertIsNone(kind)
        self.assertIn("клон усечён", why)

    def test_no_trees_is_unmeasured_and_names_that_very_cause(self):
        """Мутация M28 первого прогона ВЫЖИЛА: род у «деревьев нет» и у «остался
        один out_of_scope» ОДИН И ТОТ ЖЕ (`None`), и различает их ТОЛЬКО
        названная причина. Утверждать надо её."""
        kind, why = self.step0a.subject_of([], "a.py", self.report,
                                           door=self._door([]))
        self.assertIsNone(kind)
        self.assertIn("ни одного дерева не названо", why)

    def test_the_pair_denominator_comes_from_the_single_door(self):
        """Второй знаменатель считает ТА ЖЕ дверь `_pair_tally`, что у соседок:
        своей копии счёта у оси нет, иначе у наблюдения стало бы две правды."""
        out = {}
        self.step0a.subject_of(
            ["t1", "t2", "t3"], "a.py", self.report,
            door=self._door([(M.SUBJ_SAME, "s", {"mine": 1}),
                             (M.SUBJ_OTHER, "o", {"absent": 1}),
                             (M.SUBJ_NO_GRAMMAR, "n", {})]),
            tally_out=out)
        self.assertEqual(out["trees"], 3)
        self.assertEqual(out[M.SUBJ_OTHER], 1)
        self.assertEqual(out[M.SUBJ_NO_GRAMMAR], 1)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()


#: Тетрадь приказа в том виде, в каком её несёт ВЕРШИНА: заказ снят в архив,
#: следом живой. Сцена ОДНА на обе половины контроля ротации — разойдись они,
#: «ротация тиха» и «новый заказ найден» отвечали бы о РАЗНЫХ страницах.
_CARD_AT_TIP = (
    "# Карточка приказа\n"
    "## СОСТОЯНИЕ ПРИКАЗА (цикл #1209, 2026-11-19)\n"
    "### Заказ G1326 — В АРХИВЕ\n"
    "Тело снято #1563. **Живой заказ — G1327 ниже.**\n"
    "### Заказ G1327 (следующему циклу)\n"
    "Тело заказа, которое правит КАЖДЫЙ цикл.\n"
)


class MarkupNameGrammar(unittest.TestCase):
    """Грамматика имён для РАЗМЕТКИ (ADR-1376): единица — НОМЕР, не СТРОКА."""

    def test_registry_numbers_are_named_from_headings(self):
        names, unnamed, why = M.declared_markup_names(
            "## Цикл #1550 (2026-12-30, `cycle-58376`, ADR-1363) — заголовок\n"
            "### Заказ G1328 (следующему циклу)\n")
        self.assertIsNone(why)
        self.assertEqual(names, frozenset({
            "Цикл:#1550", "Сессия:cycle-58376", "ADR:1363", "Заказ:G1328"}))
        self.assertEqual(unnamed, 0)

    def test_a_registry_prefix_keeps_equal_numbers_apart(self):
        """`ADR-1325` и `Заказ G1325` — РАЗНЫЕ предметы под одним числом."""
        names, _, _ = M.declared_markup_names("## ADR-1325 и заказ G1325\n")
        self.assertEqual(names, frozenset({"ADR:1325", "Заказ:G1325"}))

    def test_prose_mentions_are_references_not_declarations(self):
        """Тело раздела внутрь НЕ раскрывается — как у питоньей грамматики.

        Иначе «чужим субъектом» звалась бы страница, всего лишь сославшаяся на
        чужой номер.
        """
        names, unnamed, _ = M.declared_markup_names(
            "## Заголовок без номера\n"
            "В теле упомянуты и ADR-999, и заказ G999, и цикл #999.\n")
        self.assertEqual(names, frozenset())
        self.assertEqual(unnamed, 1)

    def test_headings_inside_a_fence_are_bytes_of_evidence_not_sections(self):
        names, unnamed, _ = M.declared_markup_names(
            "## Раздел\n```\n### Заказ G777 (из лога)\n```\n")
        self.assertEqual(names, frozenset())
        self.assertEqual(unnamed, 1, "раздел снаружи забора посчитан, из лога — нет")

    def test_unnamed_headings_are_a_measured_boundary_not_a_silent_drop(self):
        """ИЗМЕРЕННАЯ ГРАНИЦА грамматики — своё число (инв. #17, ADR-1374)."""
        names, unnamed, why = M.declared_markup_names(
            "# SPA — STATE\n## 🎯 Текущий фокус\n## 📋 Активные задачи\n")
        self.assertIsNone(why)
        self.assertEqual(names, frozenset())
        self.assertEqual(unnamed, 3)

    def test_a_short_hash_number_is_not_a_cycle_number(self):
        """Ширина номера цикла — часть грамматики, а не украшение.

        `#7` в заголовке есть номер ПУНКТА, а не цикла; принять его значило бы
        объявлять чужой субъект на каждой странице, где перечислены пункты.
        Граница измерена по живому дереву: номера циклов там четырёхзначные.
        """
        names, unnamed, _ = M.declared_markup_names("## Пункт #7 и цикл #1565\n")
        self.assertEqual(names, frozenset({"Цикл:#1565"}))
        self.assertEqual(unnamed, 0)

    def test_bytes_that_are_not_a_string_are_unmeasured_with_a_reason(self):
        names, unnamed, why = M.declared_markup_names(b"## x\n", where="дерева")
        self.assertEqual(names, frozenset())
        self.assertEqual(unnamed, 0)
        self.assertIn("ИМЕНА НЕ РАЗОБРАНЫ", why)


class TheForeignRegistryFormIsWired(unittest.TestCase):
    """НОМЕР ЧУЖОГО РЕЕСТРА — ПЯТАЯ строка `MARKUP_REGISTRIES` (ADR-1379).

    Форму ИЗМЕРИЛА перепись форм заголовка (ADR-1378) и назвала её безопасной
    к проводке НЕ ВАКУУМНО: на живой ротации карточки приказа форма имена
    ВИДИТ и на смене одного лишь статуса МОЛЧИТ. Батарея ниже — те же
    утверждения, перенаведённые на НОВЫЙ дом образца: ни одно не потеряно, и
    все пять приставок взяты из ЗАМЕРА охвата, а не придуманы.

    Проводка ДОБАВЛЯЕТ имена и не переписывает ни одного прежнего: собственные
    номера оси (`ADR-1376`) подходят под обобщённую форму дословно и дают ТО ЖЕ
    имя, а имена — МНОЖЕСТВО, поэтому совпадение схлопывается.
    """

    def _names(self, heading):
        names, _unnamed, why = M.declared_markup_names(f"## {heading}\n")
        self.assertIsNone(why, why)
        return names

    def test_a_foreign_registry_number_becomes_a_name(self):
        """Пять приставок ИЗ ЗАМЕРА охвата: антипаттерны, книга намерений
        владельца, решения сайта, известные дефекты, RFC."""
        for head, name in (
                ("❌ AP-001: Встраивать PAT в файлы", "AP:001"),
                ("INT-04 · Broad indicator research", "INT:04"),
                ("Spread over the floor (ADR-YL-008)", "ADR-YL:008"),
                ("KI-004: Duplicate modules в spa_core/analytics/", "KI:004"),
                ("RFC-054 — Implementation Plan", "RFC:054")):
            self.assertIn(name, self._names(head), head)

    def test_a_heading_named_by_the_new_row_is_not_counted_as_unnamed(self):
        """ИЗМЕРЕННАЯ ГРАНИЦА грамматики обязана УМЕНЬШИТЬСЯ на проведённое
        население, а не остаться прежней: заголовок, которому новая строка
        таблицы имя ДАЛА, в «имени не опознано» попадать больше не вправе
        (инв. #17, урок ADR-1374 — склей их, и граница охвата выдалась бы за
        замер)."""
        names, unnamed, why = M.declared_markup_names(
            "## AP-001: Встраивать PAT в файлы\n## Просто заголовок\n")
        self.assertIsNone(why)
        self.assertEqual(names, frozenset({"AP:001"}))
        self.assertEqual(unnamed, 1, "названный заголовок посчитан неназванным")

    def test_the_prefix_is_part_of_the_name_because_numbers_collide(self):
        """`AUDIT-002` и `MON-002` — РАЗНЫЕ предметы под одним числом. Склей
        их — и субъект читался бы известным вершине там, где вершина знает
        ДРУГОЕ (дословно правило остальных четырёх строк таблицы)."""
        self.assertEqual(self._names("AUDIT-002 закрыт, MON-002 открыт"),
                         frozenset({"AUDIT:002", "MON:002"}))
        self.assertEqual(self._names("INT-12 · RM-TRUTH-01"),
                         frozenset({"INT:12", "RM-TRUTH:01"}))

    def test_a_heading_declaring_two_numbers_yields_two_names(self):
        """Единица — НОМЕР, а не СТРОКА: строка схлопнула бы два предмета в
        один, и второй пропал бы молча (замер на живой книге намерений)."""
        self.assertEqual(
            self._names("INT-16 · STUDIO-AUTONOMY-01 — владелец управляет"),
            frozenset({"INT:16", "STUDIO-AUTONOMY:01"}))

    def test_an_invariant_reference_is_not_a_name(self):
        """ОТВЕРГНУТЫЙ ЗАМЕРОМ кандидат, и отвергнут он ЧИСЛОМ, а не чутьём:
        внутри `unclassified` 287 заголовков несут решётку и две цифры, и
        номером реестра не является НИ ОДИН — это `инв. #14/#16/#17`, ссылка
        на РОЛЬ правила. Выучи ось такой форме — и каждая страница,
        сославшаяся на инвариант, объявила бы себя одним субъектом с каждой
        другой (дефект, против которого написан ADR-1376)."""
        for head in ("Три исхода различимы (инв. #17)",
                     "НАМЕРЕННОЕ изменение проверок (инв. #16)",
                     "Почему это не ослабление инварианта #14"):
            self.assertEqual(self._names(head), frozenset(), head)

    def test_a_single_digit_tail_is_not_a_name(self):
        """ДВЕ цифры — ГРАНИЦА ФОРМЫ, а не круглое число: одна впустила бы
        подписи шкал и диапазоны, у которых номера реестра нет вовсе."""
        self.assertEqual(self._names("инварианты B-5 и B-6"), frozenset())
        self.assertEqual(self._names("уровни L0–L6"), frozenset())
        self.assertEqual(self._names("AP-001"), frozenset({"AP:001"}))

    def test_a_lowercase_prefix_is_not_a_name(self):
        """ПРИСТАВКА ЗАГЛАВНАЯ — тоже ГРАНИЦА ФОРМЫ, и она ИЗМЕРЕНА: строчный
        вариант образца добавил бы на охвате 26 заголовков, и номером реестра
        там не является почти ничто — это ИМЕНА ФАЙЛОВ карточек и английские
        слова с числом. Примеры взяты из ЗАМЕРА дерева."""
        for head in ("Day-30 Review — SPA go-live track",
                     "§9 Exit-liquidity validation (Oct-2025 stress)",
                     "ARB: приёмка поставки backlog-01, 27 октября 2026",
                     "`own-34-kill-switch-active-13h-unnoticed` → вариант 1"):
            self.assertEqual(self._names(head), frozenset(), head)

    def test_the_axis_own_number_collapses_into_exactly_one_name(self):
        """НЕСУЩАЯ половина безопасности проводки: `ADR-1376` подходит под
        обобщённую форму ДОСЛОВНО, и обе строки таблицы дают ОДНО И ТО ЖЕ имя.
        Разойдись они приставкой — у каждого решения стало бы ДВА субъекта, и
        `same_subject` сломался бы на ровном месте."""
        self.assertEqual(self._names("ADR-1376 — грамматика имён"),
                         frozenset({"ADR:1376"}))
        self.assertEqual(self._names("Заказ G1325 — В АРХИВЕ"),
                         frozenset({"Заказ:G1325"}))

    def test_prose_mentions_of_a_foreign_number_are_references(self):
        """Тело раздела внутрь НЕ раскрывается — как у остальных четырёх
        реестров: упоминание есть ССЫЛКА, а не объявление."""
        names, unnamed, why = M.declared_markup_names(
            "## Заголовок без номера\nВ теле упомянут AP-001 и INT-04.\n")
        self.assertIsNone(why)
        self.assertEqual(names, frozenset())
        self.assertEqual(unnamed, 1)

    def test_a_status_only_rotation_keeps_every_foreign_name(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, на котором стои́т вся форма: у раздела
        сменился СТАТУС, номер тот же. Единица-строка дала бы «новое имя»
        каждый день (ложная находка), единица-номер молчит."""
        before = self._names("INT-04 · Broad indicator research")
        after = self._names("INT-04 · Broad indicator research (закрыт)")
        self.assertEqual(before, after)
        self.assertEqual(after - before, frozenset())

    def test_a_new_foreign_number_is_a_new_name(self):
        """ОБРАТНАЯ половина: без неё проба выше зеленела бы на мере, которая
        молчит ВСЕГДА. Имя НАЗЫВАЕТСЯ."""
        before = self._names("INT-04 · Broad indicator research")
        after, _u, _w = M.declared_markup_names(
            "## INT-04 · Broad indicator research\n"
            "## INT-05 · Forward-paper time\n")
        self.assertEqual(after - before, frozenset({"INT:05"}))

    def test_the_wired_form_reaches_the_subject_verdict(self):
        """Сквозная половина: имя формы доходит до ВЕРДИКТА оси, а не только
        до грамматики. Без неё проводка могла бы зеленеть на грамматике и не
        менять ни одного ответа шага 0a."""
        import tempfile
        tmp = tempfile.mkdtemp(prefix="subj-foreign-")
        tree = _tree(tmp, "docs/x.md", "## AP-001: новый антипаттерн\n")
        git = FakeGit({"docs/x.md": "## Заголовок без номера\n"})
        kind, why, _detail = M.subject_verdict(tree, "docs/x.md", "/repo",
                                               "abc", git=git)
        self.assertEqual(kind, M.SUBJ_OTHER)
        self.assertIn("AP:001", why)

    def test_a_labelled_row_whose_pattern_has_two_groups_is_unmeasured(self):
        """ФОРМА ВОЗВРАТА `re.findall` ЗАВИСИТ ОТ ЧИСЛА ГРУПП, и несогласие
        ярлыка с образцом обязано быть ТРЕТЬИМ ИСХОДОМ: иначе имя вышло бы
        вида `Реестр:('AP', '001')` — молча и похоже на имя."""
        broken = M.MARKUP_REGISTRIES + (("Ярлык", r"\b(X)-(\d{2,})\b", ""),)
        with _patched(M, "MARKUP_REGISTRIES", broken):
            names, unnamed, why = M.declared_markup_names("## X-01\n")
        self.assertEqual(names, frozenset())
        self.assertEqual(unnamed, 0)
        self.assertIn("ИМЕНА НЕ РАЗОБРАНЫ", why)
        self.assertIn("ЯРЛЫК", why)

    def test_a_heading_prefix_row_whose_pattern_has_one_group_is_unmeasured(self):
        """Обратная половина той же двери: строка объявила приставку ИЗ
        ЗАГОЛОВКА, а образец отдаёт строку — пары нет, и угадывать перепись не
        станет."""
        broken = M.MARKUP_REGISTRIES + ((M.PREFIX_FROM_HEADING,
                                         r"\bY-(\d{2,})\b", ""),)
        with _patched(M, "MARKUP_REGISTRIES", broken):
            names, unnamed, why = M.declared_markup_names("## Y-01\n")
        self.assertEqual(names, frozenset())
        self.assertIn("ИЗ ЗАГОЛОВКА", why)

    def test_the_pattern_has_exactly_one_name_and_one_reader(self):
        """Образец живёт в ОДНОМ месте и читается ОДНОЙ дверью: второе ИМЯ
        того же образца — «одно имя — один объект» наизнанку (дефект
        `ADAPTER_REGISTRY`), и читатель кода не смог бы сказать, КАКОЕ из двух
        судит ось.

        ⚠️ Меряется AST, а не подстрока: мутация, заведшая ПСЕВДОНИМ
        (`_FOREIGN2 = FOREIGN_REGISTRY_PATTERN`), подстроку с пробелом и
        равенством ПЕРЕЖИЛА БЫ — это была настоящая дыра покрытия у
        предшественника пробы, а не эквивалентный мутант."""
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        bound, table = [], None
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        if tgt.id == "FOREIGN_REGISTRY_PATTERN":
                            bound.append(tgt.id)
                        elif tgt.id == "MARKUP_REGISTRIES":
                            table = node.value
        self.assertEqual(bound, ["FOREIGN_REGISTRY_PATTERN"],
                         f"у образца формы не одно ОБЪЯВЛЕНИЕ, а {bound}")
        self.assertIsNotNone(table, "таблицы реестров в оси нет вовсе")
        inside = {id(n) for n in ast.walk(table) if isinstance(n, ast.Name)
                  and n.id == "FOREIGN_REGISTRY_PATTERN"}
        everywhere = {id(n) for n in ast.walk(tree)
                      if isinstance(n, ast.Name)
                      and n.id == "FOREIGN_REGISTRY_PATTERN"
                      and isinstance(n.ctx, ast.Load)}
        self.assertEqual(len(inside), 1,
                         "таблица читает образец не один раз")
        self.assertEqual(everywhere - inside, set(),
                         "образец читается МИМО таблицы реестров — второй "
                         "читатель есть второе правило, и читатель кода не "
                         "скажет, какое из двух судит ось")

    def test_the_form_census_keeps_no_second_copy(self):
        """Два объявления одного правила суть ДВА правила: мутация, сменившая
        одно, сделала бы перепись форм внутренне противоречивой и ВЫЖИЛА бы у
        объявленного убийцы (урок ADR-1330 п. 4). Поэтому у переписи своей
        копии нет НИ ОДНОЙ, и образец она спрашивает у оси ПОИМЁННО."""
        src = (SCRIPTS / "heading_form_census.py").read_text(encoding="utf-8")
        census = ast.parse(src)
        own = [t.id for n in ast.walk(census)
               if isinstance(n, ast.Assign)
               for t in n.targets
               if isinstance(t, ast.Name)
               and t.id == "FOREIGN_REGISTRY_PATTERN"]
        self.assertEqual(own, [], "у переписи форм ВТОРАЯ копия образца")
        asked = [c for n in ast.walk(census) if isinstance(n, ast.Tuple)
                 for c in n.elts
                 if isinstance(c, ast.Constant)
                 and c.value == "FOREIGN_REGISTRY_PATTERN"]
        self.assertTrue(asked, "перепись не спрашивает образец у оси ПОИМЁННО "
                               "— потеряй ось форму, и 304 заголовка молча "
                               "вернулись бы в `unclassified`")


class GrammarDoor(unittest.TestCase):
    """Выбор грамматики — ОДНА дверь на обе стороны сравнения."""

    def test_the_door_names_both_declared_grammars(self):
        self.assertEqual(M.grammar_for("a/b.py"), M.GRAMMAR_PYTHON)
        self.assertEqual(M.grammar_for("docs/STATE.md"), M.GRAMMAR_MARKUP)

    def test_an_undeclared_language_gets_no_grammar_not_a_guess(self):
        self.assertIsNone(M.grammar_for("x.yaml"))

    def test_an_unknown_grammar_name_is_unmeasured_not_silence(self):
        """Ветка «род БЕЗ ГРАММАТИКИ не вынесли раньше» обязана быть громкой."""
        names, extra, why = M.names_by_grammar("клингонский", "текст",
                                               where="дерева")
        self.assertEqual(names, frozenset())
        self.assertEqual(extra, {})
        self.assertIn("ИМЕНА НЕ РАЗОБРАНЫ", why)


class MarkupSubjectVerdict(unittest.TestCase):
    """Ось СУДИТ разметку, и ротация её НЕ будит (положительный контроль)."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp(prefix="subj-md-")

    def test_markup_is_judged_not_a_coverage_boundary(self):
        """Обратная половина к пробе о языке без грамматики: `*.md` СУДИТСЯ."""
        tree = _tree(self.tmp, "docs/STATE.md", "## ADR-1376 — строка\n")
        git = FakeGit({"docs/STATE.md": "## ADR-1376 — строка\n"})
        kind, why, detail = M.subject_verdict(tree, "docs/STATE.md", "/repo",
                                              "abc", git=git)
        self.assertNotEqual(kind, M.SUBJ_NO_GRAMMAR)
        self.assertEqual(kind, M.SUBJ_SAME)
        self.assertEqual(detail["grammar"], M.GRAMMAR_MARKUP)
        self.assertTrue(git.calls, "о разметке вершину теперь СПРАШИВАЮТ")

    def test_a_plain_status_rotation_gives_same_subject(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, которого требует заказ G1328 п. 1.

        Дерево отличается от вершины ТОЛЬКО статусом заголовка. Грамматика
        СТРОКИ объявила бы тут ЧУЖОЙ СУБЪЕКТ на каждой штатной ротации — мера,
        ошибающаяся находкой всегда, учит себя игнорировать.
        """
        rotated = _CARD_AT_TIP.replace("### Заказ G1327 (следующему циклу)",
                                       "### Заказ G1327 — В АРХИВЕ")
        self.assertNotEqual(rotated, _CARD_AT_TIP, "сцена обязана РАЗЛИЧАТЬ")
        tree = _tree(self.tmp, "card.md", rotated)
        kind, why, detail = M.subject_verdict(
            tree, "card.md", "/repo", "abc",
            git=FakeGit({"card.md": _CARD_AT_TIP}))
        self.assertEqual(kind, M.SUBJ_SAME, why)
        self.assertEqual(detail["absent"], 0)

    def test_a_genuinely_new_order_number_is_other_subject(self):
        """Обратная половина: ось не нема — настоящий новый номер она НАЗЫВАЕТ."""
        grown = _CARD_AT_TIP + "### Заказ G1328 (следующему циклу)\nтело\n"
        tree = _tree(self.tmp, "card.md", grown)
        kind, why, detail = M.subject_verdict(
            tree, "card.md", "/repo", "abc",
            git=FakeGit({"card.md": _CARD_AT_TIP}))
        self.assertEqual(kind, M.SUBJ_OTHER, why)
        self.assertEqual(detail["absent_sample"], ["Заказ:G1328"])
        self.assertIn("Заказ:G1328", why)

    def test_a_page_whose_headings_carry_no_number_is_a_named_zero(self):
        """ЗАМЕР нуля, и ЦЕНА ГРАММАТИКИ едет рядом СВОИМ числом."""
        tree = _tree(self.tmp, "docs/STATE.md",
                     "# SPA — STATE\n## 🎯 Фокус\n## 📋 Задачи\n")
        kind, why, detail = M.subject_verdict(tree, "docs/STATE.md", "/repo",
                                              "abc", git=FakeGit())
        self.assertEqual(kind, M.SUBJ_NO_NAMES)
        self.assertEqual(detail["unnamed_headings"], 3)
        self.assertIn("ИЗМЕРЕННАЯ ГРАНИЦА", why)
        self.assertIn("3", why)

    def test_both_sides_are_asked_by_the_same_grammar(self):
        """Спроси стороны разными правилами — и «вершина не знает» значило бы
        лишь то, что имена добывали по-разному."""
        tree = _tree(self.tmp, "card.md", "### Заказ G1 (следующему циклу)\n")
        kind, _, detail = M.subject_verdict(
            tree, "card.md", "/repo", "abc",
            git=FakeGit({"card.md": "### Заказ G1 — В АРХИВЕ\n"}))
        self.assertEqual(kind, M.SUBJ_SAME)
        self.assertEqual(detail["grammar"], M.GRAMMAR_MARKUP)
        self.assertEqual(detail["theirs"], 1)
