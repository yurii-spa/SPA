#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ось ПРОДОЛЖЕНИЯ пути преемником (ADR-1370) — батарея с контролем в ОБЕ стороны.

Каждая проба — положительный контроль настоящей аварии либо её обратная половина:
сцена, на которой проверяемое утверждение ОБЯЗАНО быть ложным. Проба, у которой
обратной половины нет, доказывает только то, что код запускается.

Сцены строятся НАСТОЯЩИМ git (`git init -b <имя>`: имя ветки — ВХОД сцены, а не
умолчание хоста, § «GIT-ОКРУЖЕНИЕ» `.claude/rules/deployment.md`), и момент
объявления передаётся ВХОДОМ — ни одна проба не спрашивает стенные часы
(§ «Время в тестах», приём №1).

# FROZEN-DATE-OK: injected-clock — дата коммита задаётся сцене переменными
# GIT_COMMITTER_DATE/GIT_AUTHOR_DATE, а момент объявления передаётся аргументом
# `announced_at`; обе стороны сравнения закреплены, стенных часов не спрашивает
# ни одна проба этого файла.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CENSUS = ROOT / "scripts" / "successor_continuation_census.py"
STEP0A = ROOT / "scripts" / "check_undelivered_work.py"
PREFIX = ROOT / "scripts" / "lib" / "undelivered_prefix.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
    spec.loader.exec_module(mod)                         # type: ignore[union-attr]
    return mod


scc = _load(CENSUS, "_scc_under_test")
prefix = _load(PREFIX, "_prefix_under_test")


#: Ветка сцены НАЗЫВАЕТСЯ входом: `git init` без `-b` отдаёт её умолчанию хоста
#: (`main` на Маке, `master` на `ubuntu-latest`), и проба зеленела бы здесь и
#: краснела там по причине, не имеющей к предмету никакого отношения.
SCENE_BRANCH = "scene-main"


def _run(cwd, *args, when=None):
    env = dict(os.environ)
    env.setdefault("GIT_AUTHOR_NAME", "scene")
    env.setdefault("GIT_AUTHOR_EMAIL", "scene@example.invalid")
    env.setdefault("GIT_COMMITTER_NAME", "scene")
    env.setdefault("GIT_COMMITTER_EMAIL", "scene@example.invalid")
    if when:
        env["GIT_AUTHOR_DATE"] = when
        env["GIT_COMMITTER_DATE"] = when
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True,
                          text=True, env=env)
    if proc.returncode != 0:
        raise AssertionError(f"сцена не построена: git {args} rc={proc.returncode} "
                             f"{proc.stderr.strip()[:200]}")
    return proc.stdout.strip()


class _Scene:
    """Одноразовый репозиторий: коммиты с НАЗВАННЫМИ датами."""

    def __init__(self, stack):
        self.dir = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        _run(self.dir, "init", "-b", SCENE_BRANCH)

    def commit(self, rel, text, when):
        path = self.dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        _run(self.dir, "add", "--", rel, when=when)
        _run(self.dir, "commit", "-m", f"touch {rel}", when=when)
        return _run(self.dir, "rev-parse", "HEAD", when=when)


class ContinuationVerdictTests(unittest.TestCase):
    """Пять родов различимы, и у каждого есть обратная половина."""

    def setUp(self):
        import contextlib
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.scene = _Scene(self.stack)

    def test_a_path_touched_after_the_announcement_is_continued(self):
        """ПРЯМАЯ половина аварии #1557: преемник тронул путь ПОСЛЕ объявления."""
        self.scene.commit("a.py", "first\n", "2026-12-30T08:00:00+00:00")
        tip = self.scene.commit("a.py", "second\n", "2026-12-30T12:00:00+00:00")
        kind, why = scc.continuation_verdict(
            self.scene.dir, tip, "a.py", "2026-12-30T09:00:00Z")
        self.assertEqual(kind, scc.CONT_CONTINUED, why)
        self.assertIn("ПРОДОЛЖЕН", why)

    def test_a_path_not_touched_after_the_announcement_is_abandoned(self):
        """ОБРАТНАЯ половина: за путём после объявления не пришёл НИКТО.

        Без неё проба выше доказывала бы лишь, что функция возвращает строку:
        ось обязана РАЗЛИЧАТЬ, а не отвечать «продолжен» всегда.
        """
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        kind, why = scc.continuation_verdict(
            self.scene.dir, tip, "a.py", "2026-12-30T12:00:00Z")
        self.assertEqual(kind, scc.CONT_ABANDONED, why)
        self.assertIn("БРОШЕН", why)

    def test_an_equal_timestamp_is_abandoned_not_continued(self):
        """Граница СТРОГАЯ: коммит секунда-в-секунду преемником НЕ является.

        Ошибаться эта ось обязана в сторону НАХОДКИ: равенство, отданное
        «продолжен», смягчило бы находку о доставке той же самой сессии.
        """
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        kind, _ = scc.continuation_verdict(
            self.scene.dir, tip, "a.py", "2026-12-30T08:00:00Z")
        self.assertEqual(kind, scc.CONT_ABANDONED)

    def test_a_path_absent_from_base_history_is_a_measured_zero(self):
        """`never` — ЗАМЕР, а не «не измерено»: находку он УСИЛИВАЕТ.

        Пустой вывод `git log` при коде 0 означает «базе путь неизвестен». Прочти
        его как неизмеримость — и самый сильный род находки исчез бы в третий исход.
        """
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        kind, why = scc.continuation_verdict(
            self.scene.dir, tip, "never-existed.py", "2026-12-30T12:00:00Z")
        self.assertEqual(kind, scc.CONT_NEVER, why)
        self.assertIn("ЗАМЕР", why)
        self.assertNotEqual(kind, scc.CONT_UNMEASURED)

    def test_an_absolute_path_is_out_of_scope_not_a_verdict(self):
        """Абсолютный путь называет ДЕРЕВО — историю базы о нём не спрашивают."""
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        kind, why = scc.continuation_verdict(
            self.scene.dir, tip, "/private/tmp/x/a.py", "2026-12-30T12:00:00Z")
        self.assertEqual(kind, scc.CONT_OUT_OF_SCOPE, why)

    def test_an_unparsable_announcement_moment_is_unmeasured(self):
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        kind, why = scc.continuation_verdict(self.scene.dir, tip, "a.py", "не дата")
        self.assertEqual(kind, scc.CONT_UNMEASURED, why)
        self.assertIn("НЕ ИЗМЕРЕНО", why)

    def test_a_base_named_only_by_ref_name_is_refused(self):
        """Ссылка по ИМЕНИ не читается НИКОГДА (ADR-362, 13-я дверь доставки)."""
        self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        kind, why = scc.continuation_verdict(
            self.scene.dir, None, "a.py", "2026-12-30T12:00:00Z")
        self.assertEqual(kind, scc.CONT_UNMEASURED, why)
        self.assertIn("ИМЕНИ", why)

    def test_a_git_failure_is_unmeasured_and_not_never(self):
        """«git не ответил» и «пути в истории нет» — РАЗНЫЕ ответы (инв. #17)."""
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")

        def broken(cwd, *args):
            return 128, "", "fatal: сцена велела отказать"

        kind, why = scc.continuation_verdict(
            self.scene.dir, tip, "a.py", "2026-12-30T12:00:00Z", git=broken)
        self.assertEqual(kind, scc.CONT_UNMEASURED, why)
        self.assertIn("НЕ ИЗМЕРЕНА", why)
        self.assertNotEqual(kind, scc.CONT_NEVER)

    def test_a_commit_without_a_date_is_unmeasured(self):
        """Коммит назван, даты нет — третий исход, а не «брошен» по умолчанию."""
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")

        def dateless(cwd, *args):
            return 0, "deadbeef\t\n", ""

        kind, why = scc.continuation_verdict(
            self.scene.dir, tip, "a.py", "2026-12-30T12:00:00Z", git=dateless)
        self.assertEqual(kind, scc.CONT_UNMEASURED, why)


class LastBaseTouchTests(unittest.TestCase):
    """Измеренный ноль и неизмеримость различимы у САМОЙ двери, а не у вызывающего."""

    def setUp(self):
        import contextlib
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.scene = _Scene(self.stack)

    def test_measured_zero_carries_no_reason(self):
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        sha, when, why = scc.last_base_touch(self.scene.dir, tip, "nope.py")
        self.assertIsNone(sha)
        self.assertIsNone(when)
        self.assertIsNone(why, "ЗАМЕР НУЛЯ обязан идти БЕЗ причины — иначе он "
                               "неотличим от «не измерено»")

    def test_a_failure_carries_a_named_reason(self):
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        sha, when, why = scc.last_base_touch(
            self.scene.dir, tip, "a.py", git=lambda c, *a: (3, "", "boom"))
        self.assertIsNone(sha)
        self.assertIsNone(when)
        self.assertTrue(why and "НЕ ИЗМЕРЕНА" in why, why)


class CacheTests(unittest.TestCase):
    """Кэш хранит ОТВЕТ git, а не готовый род — иначе он отвечает о чужом моменте."""

    def setUp(self):
        import contextlib
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.scene = _Scene(self.stack)

    def test_one_path_two_moments_get_two_different_rods(self):
        self.scene.commit("a.py", "first\n", "2026-12-30T08:00:00+00:00")
        tip = self.scene.commit("a.py", "second\n", "2026-12-30T12:00:00+00:00")
        cache = {}
        early, _ = scc.continuation_verdict(self.scene.dir, tip, "a.py",
                                            "2026-12-30T09:00:00Z", cache=cache)
        late, _ = scc.continuation_verdict(self.scene.dir, tip, "a.py",
                                           "2026-12-30T18:00:00Z", cache=cache)
        self.assertEqual(early, scc.CONT_CONTINUED)
        self.assertEqual(late, scc.CONT_ABANDONED,
                         "кэш рода ответил бы о ЧУЖОМ моменте — предмет замера #1557")

    def test_the_cache_actually_spares_the_second_call(self):
        """Обратная половина: кэш обязан РАБОТАТЬ, а не только не врать."""
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        calls = []

        def counting(cwd, *args):
            calls.append(args)
            return scc._git(cwd, *args)

        cache = {}
        for _ in range(3):
            scc.continuation_verdict(self.scene.dir, tip, "a.py",
                                     "2026-12-30T12:00:00Z", git=counting,
                                     cache=cache)
        self.assertEqual(len(calls), 1, f"git позван {len(calls)} раз(а) вместо одного")


class OriginTipTests(unittest.TestCase):
    """Вершина спрашивается У СЕРВЕРА, и её неответ — третий исход."""

    def test_a_named_tip_is_returned(self):
        calls = []

        def fake(cwd, *args):
            calls.append(args)
            return 0, "abc123\trefs/heads/main\n", ""

        sha, why = scc.origin_tip_sha("/nowhere", "main", git=fake)
        self.assertEqual(sha, "abc123")
        self.assertIsNone(why)
        self.assertEqual(calls[0][0], "ls-remote",
                         "вершину обязан называть СЕРВЕР, а не локальная ссылка")

    def test_a_server_failure_is_unmeasured(self):
        """Причина обязана НАЗВАТЬ отказ сервера, а не «ветки он не назвал».

        Мутация «снять ветку `rc != 0`» выжила на первой редакции этой пробы: без
        неё зов проваливался в разбор ПУСТОГО вывода и отвечал «сервер не назвал
        refs/heads/main» — род тот же, а причина НЕ ТА. Инв. #17 требует НАЗВАННОЙ
        причины, значит убийца обязан требовать её тоже, а не любое «не измерено».
        """
        sha, why = scc.origin_tip_sha("/nowhere", "main",
                                      git=lambda c, *a: (128, "", "no network"))
        self.assertIsNone(sha)
        self.assertIn("НЕ ИЗМЕРЕНА", why or "")
        self.assertIn("rc=128", why or "", f"отказ сервера не назван: {why!r}")
        self.assertNotIn("не назвал", why or "",
                         "сбой сети доложен как «сервер не назвал ветку»")

    def test_a_server_that_names_no_branch_is_unmeasured(self):
        sha, why = scc.origin_tip_sha("/nowhere", "main",
                                      git=lambda c, *a: (0, "", ""))
        self.assertIsNone(sha)
        self.assertIn("не назвал", why or "")


class GitDoorAstTests(unittest.TestCase):
    """`git fetch` ЗАПРЕЩЁН, и это меряется AST, а не обещанием в прозе."""

    def test_the_census_never_calls_git_fetch(self):
        tree = ast.parse(CENSUS.read_text(encoding="utf-8"))
        offenders = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            literals = [a.value for a in node.args
                        if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            if "fetch" in literals:
                offenders.append(getattr(node, "lineno", "?"))
        self.assertEqual(offenders, [], f"`git fetch` в строках {offenders}: он "
                                        f"сдвинул бы refs/remotes/origin/* под "
                                        f"соседними дверями того же прогона")

    def test_the_census_has_exactly_one_subprocess_door(self):
        tree = ast.parse(CENSUS.read_text(encoding="utf-8"))
        sites = [getattr(n, "lineno", "?") for n in ast.walk(tree)
                 if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "run"
                 and isinstance(n.func.value, ast.Name)
                 and n.func.value.id == "subprocess"]
        self.assertEqual(len(sites), 1,
                         f"дверей к процессу {len(sites)} (строки {sites}) — "
                         f"инъекция обязана закрывать ВСЕ, иначе это «половина "
                         f"инъекции» (§ «ЛИЧНОСТЬ ПРОЦЕССА»)")


class CensusTests(unittest.TestCase):
    """Перепись считает ВСЕ рода и перечисляет то, чего ось не смягчает."""

    def setUp(self):
        import contextlib
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.scene = _Scene(self.stack)

    def test_counts_name_every_rod_including_zero(self):
        self.scene.commit("a.py", "first\n", "2026-12-30T08:00:00+00:00")
        tip = self.scene.commit("a.py", "second\n", "2026-12-30T12:00:00+00:00")
        entries = [
            {"session": "s1", "ts": "2026-12-30T09:00:00Z", "files": ["a.py"]},
            {"session": "s2", "ts": "2026-12-30T18:00:00Z", "files": ["a.py"]},
            {"session": "s3", "ts": "2026-12-30T09:00:00Z", "files": ["gone.py"]},
            {"session": "s4", "ts": "2026-12-30T09:00:00Z", "files": ["/abs/x.py"]},
        ]
        rep = scc.census(entries, self.scene.dir, tip)
        self.assertEqual(rep["counts"][scc.CONT_CONTINUED], 1)
        self.assertEqual(rep["counts"][scc.CONT_ABANDONED], 1)
        self.assertEqual(rep["counts"][scc.CONT_NEVER], 1)
        self.assertEqual(rep["counts"][scc.CONT_OUT_OF_SCOPE], 1)
        self.assertEqual(rep["counts"][scc.CONT_UNMEASURED], 0,
                         "пустой род обязан печататься НУЛЁМ, а не исчезать")
        self.assertEqual({r["path"] for r in rep["unsoftened"]}, {"a.py", "gone.py"})

    def test_an_empty_rod_is_a_key_and_not_merely_a_zero_on_first_hit(self):
        """Обратная половина M15: род, которого в наборе НЕТ, обязан быть КЛЮЧОМ.

        `counts.get(kind, 0) + 1` вернёт верное число и без объявленного ключа —
        пока род в наборе ЕСТЬ. Теряется ровно то, ради чего ключи объявлены:
        «рода нет» против «род измерен и пуст» (инв. #17). Поэтому сцена подаёт
        набор БЕЗ абсолютных путей и требует ключ всё равно.
        """
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        rep = scc.census([{"session": "s", "ts": "2026-12-30T09:00:00Z",
                           "files": ["a.py"]}], self.scene.dir, tip)
        self.assertIn(scc.CONT_OUT_OF_SCOPE, rep["counts"],
                      "пустой род ИСЧЕЗ из счёта — «рода нет» стало неотличимо от "
                      "«род измерен и пуст»")
        self.assertEqual(rep["counts"][scc.CONT_OUT_OF_SCOPE], 0)
        for rod in (scc.CONT_CONTINUED, scc.CONT_ABANDONED, scc.CONT_NEVER,
                    scc.CONT_UNMEASURED):
            self.assertIn(rod, rep["counts"], rod)

    def test_a_declaration_with_a_non_list_files_field_is_skipped_not_crashed(self):
        tip = self.scene.commit("a.py", "only\n", "2026-12-30T08:00:00+00:00")
        rep = scc.census([{"session": "s", "ts": "2026-12-30T09:00:00Z",
                           "files": "a.py"}], self.scene.dir, tip)
        self.assertEqual(sum(rep["counts"].values()), 0)


class ReadDeclarationsTests(unittest.TestCase):
    def test_an_unreadable_log_is_unmeasured_with_a_named_reason(self):
        rows, bad, why = scc.read_declarations("/nowhere/does/not/exist.jsonl")
        self.assertEqual(rows, [])
        self.assertTrue(why and "НЕ ПРОЧИТАН" in why, why)

    def test_broken_lines_are_counted_and_not_judged(self):
        import contextlib
        with contextlib.ExitStack() as stack:
            d = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            log = d / "l.jsonl"
            log.write_text('{"a":1}\nне json\n[1,2]\n\n', encoding="utf-8")
            rows, bad, why = scc.read_declarations(log)
        self.assertIsNone(why)
        self.assertEqual(len(rows), 1)
        self.assertEqual(bad, 2, "список вместо объекта — тоже битая строка")


class PrefixMirrorTests(unittest.TestCase):
    """Копия ЗНАЧЕНИЙ в классификаторе промпта обязана совпадать с дверью."""

    def test_prefix_continuation_values_match_the_census_door(self):
        for name in ("CONT_CONTINUED", "CONT_ABANDONED", "CONT_NEVER",
                     "CONT_OUT_OF_SCOPE", "CONT_UNMEASURED"):
            self.assertEqual(getattr(prefix, name), getattr(scc, name),
                             f"{name} разошлось: у классификатора промпта своей "
                             f"правды нет, и расхождение обязано КРАСНЕТЬ")

    def test_absent_is_a_sixth_outcome_and_not_one_of_the_five(self):
        five = {prefix.CONT_CONTINUED, prefix.CONT_ABANDONED, prefix.CONT_NEVER,
                prefix.CONT_OUT_OF_SCOPE, prefix.CONT_UNMEASURED}
        self.assertNotIn(prefix.CONT_ABSENT, five,
                         "«оси нет в отчёте» и «ось ответила „не измерено“» "
                         "чинятся по-разному — склеить их нельзя (инв. #17)")


class PrefixCountsTests(unittest.TestCase):
    def test_all_six_keys_are_present_even_on_an_empty_set(self):
        counts = prefix.continuation_counts([])
        self.assertEqual(set(counts), {prefix.CONT_CONTINUED, prefix.CONT_ABANDONED,
                                       prefix.CONT_NEVER, prefix.CONT_OUT_OF_SCOPE,
                                       prefix.CONT_UNMEASURED, prefix.CONT_ABSENT})
        self.assertEqual(sum(counts.values()), 0)

    def test_a_row_without_the_key_is_absent_not_unmeasured(self):
        counts = prefix.continuation_counts([{"path": "a.py"}])
        self.assertEqual(counts[prefix.CONT_ABSENT], 1)
        self.assertEqual(counts[prefix.CONT_UNMEASURED], 0)

    def test_a_row_with_none_is_unmeasured_not_absent(self):
        counts = prefix.continuation_counts([{"path": "a.py", "continuation": None}])
        self.assertEqual(counts[prefix.CONT_UNMEASURED], 1)
        self.assertEqual(counts[prefix.CONT_ABSENT], 0)

    def test_an_unknown_rod_falls_to_unmeasured_and_is_not_lost(self):
        counts = prefix.continuation_counts([{"continuation": "род-из-будущего"}])
        self.assertEqual(counts[prefix.CONT_UNMEASURED], 1)
        self.assertEqual(sum(counts.values()), 1, "неизвестный род не имеет права "
                                                  "ИСЧЕЗНУТЬ из счёта")

    def test_the_clause_prints_zeros(self):
        text = prefix.continuation_clause([])
        self.assertIn("ПРОДОЛЖИЛ путь 0", text)
        self.assertIn("не пришёл 0", text)
        self.assertIn("базе путь неизвестен вовсе 0", text)

    def test_the_clause_names_the_unmeasured_tail_when_it_is_not_empty(self):
        text = prefix.continuation_clause([{"path": "a"}])
        self.assertIn("оси нет в отчёте 1", text)
        self.assertIn("нулём это не считается", text)

    def test_a_zero_member_of_the_tail_is_not_printed_at_all(self):
        """Хвост почленный: нулевой член читался бы как находка третьего исхода.

        Соседний страж `test_unmeasured_is_never_zero_washed` утверждает ПОДСТРОКОЙ
        «при пустом третьем исходе слов „НЕ ИЗМЕРЕНО“ в промпте быть не должно».
        Предикатов в тексте промпта теперь ДВА, мера стража — одна подстрока на
        весь текст, и правится поэтому ВЫВОД, а не страж (инв. #16).
        """
        text = prefix.continuation_clause([{"path": "a"}])
        self.assertNotIn("НЕ ИЗМЕРЕНО", text)
        self.assertNotIn("вне охвата", text)

    def test_a_nonzero_unmeasured_member_is_named(self):
        """Обратная половина: ненулевой член обязан быть НАЗВАН, а не скрыт."""
        text = prefix.continuation_clause([{"continuation": None}])
        self.assertIn("НЕ ИЗМЕРЕНО 1", text)
        self.assertNotIn("оси нет в отчёте", text)

    def test_the_clause_lead_is_an_input(self):
        self.assertTrue(prefix.continuation_clause([], lead="").startswith("преемник"))
        self.assertTrue(prefix.continuation_clause([], lead=" · ").startswith(" · "))


class PromptLineTests(unittest.TestCase):
    """Приписка доходит до ПРОМПТА — единственного места, которое сессия читает."""

    def _doc(self, rows):
        doc = {"base_ref": "origin/main", "base_sha": "a" * 40,
               "findings": rows, "orphan_registrations": [], "unannounced": [],
               "unmeasured": [], "stale_copies": [], "reaped": [], "nowhere": [],
               "by_design": [], "card_closed": [], "deleted": [], "on_branch": [],
               "dropped": [], "fresh": [], "memory_claims": {}}
        return doc

    def test_the_raise_order_carries_the_continuation_tally(self):
        rows = [{"path": "a.py", "session": "s", "state": "DIFFERS",
                 "within_grace": False, "foreign_only": False,
                 "continuation": prefix.CONT_CONTINUED},
                {"path": "b.py", "session": "s", "state": "DIFFERS",
                 "within_grace": False, "foreign_only": False,
                 "continuation": prefix.CONT_ABANDONED}]
        text = prefix.prefix(1, self._doc(rows))
        self.assertIn("ПОДНЯТЬ 2 путь(ей)", text)
        self.assertIn("ПРОДОЛЖИЛ путь 1", text)
        self.assertIn("не пришёл 1", text)

    def test_the_tally_counts_only_the_raise_genera(self):
        """Обратная половина: род БЕЗ подъёма в приписку не входит.

        Иначе «преемник продолжил» считалось бы по строкам, про которые приказа
        поднимать и не выдавалось, — то есть приписка объясняла бы не тот приказ.
        """
        rows = [{"path": "a.py", "session": "s", "state": "DIFFERS",
                 "within_grace": False, "foreign_only": False,
                 "continuation": prefix.CONT_ABANDONED},
                {"path": "b.py", "session": "s", "state": "DIFFERS",
                 "within_grace": False, "foreign_only": True,
                 "continuation": prefix.CONT_CONTINUED}]
        text = prefix.prefix(1, self._doc(rows))
        self.assertIn("ПОДНЯТЬ 1 путь(ей)", text)
        self.assertIn("ПРОДОЛЖИЛ путь 0", text)
        self.assertIn("не пришёл 1", text)


class Step0aWiringTests(unittest.TestCase):
    """Ось ввезена в шаг 0a, клон у неё ЧУЖОЙ, а раздел она НЕ переключает."""

    def setUp(self):
        self.step0a = _load(STEP0A, "_step0a_under_test")

    def test_the_axis_asks_the_already_measured_clone_and_never_picks_its_own(self):
        """Клон берётся из `report["blob_history"]`, своего выбора у оси НЕТ.

        Разойдись они — две двери одного прогона отвечали бы о РАЗНЫХ графах
        (§ «поправка #1031» `.claude/rules/deployment.md`).
        """
        asked = {}

        def door_verdict(repo, base_sha, rel, when, git=None, cache=None):
            asked["repo"] = repo
            asked["base_sha"] = base_sha
            return scc.CONT_CONTINUED, "сцена"

        report = {"base_sha": "b" * 40,
                  "blob_history": {"state": "measured", "repo": "/named/clone"}}
        kind, why = self.step0a.continuation_of(
            "a.py", "2026-12-30T09:00:00Z", report,
            door=(door_verdict, scc.CONT_UNMEASURED))
        self.assertEqual(kind, scc.CONT_CONTINUED, why)
        self.assertEqual(asked["repo"], "/named/clone")
        self.assertEqual(asked["base_sha"], "b" * 40)

    def test_an_unmeasured_clone_makes_the_axis_unmeasured_not_silent(self):
        report = {"base_sha": "b" * 40,
                  "blob_history": {"state": "unmeasured", "repo": None,
                                   "reason": "клон усечён"}}
        kind, why = self.step0a.continuation_of("a.py", "2026-12-30T09:00:00Z", report)
        self.assertIsNone(kind)
        self.assertIn("НЕ ИЗМЕРЕНО", why or "")
        self.assertIn("клон усечён", why or "")

    def test_a_missing_door_is_a_third_outcome_and_not_a_crash(self):
        report = {"base_sha": "b" * 40,
                  "blob_history": {"state": "measured", "repo": "/named/clone"}}

        def boom():
            raise ImportError("двери нет")

        saved = self.step0a._import_continuation
        self.step0a._import_continuation = boom
        self.addCleanup(setattr, self.step0a, "_import_continuation", saved)
        kind, why = self.step0a.continuation_of("a.py", "2026-12-30T09:00:00Z", report)
        self.assertIsNone(kind)
        self.assertIn("НЕ ИЗМЕРЕНО", why or "")

    def test_the_axis_does_not_move_a_continued_finding_out_of_the_raise_genus(self):
        """Несущая обратная половина: ось НЕ СНИМАЕТ находку.

        «Преемник тронул путь» не равно «преемник привёз ИМЕННО эту работу» — он
        мог править соседнюю функцию того же файла. Снять находку здесь значило бы
        спрятать потерянную работу за зелёным вердиктом, то есть завести fail-OPEN
        ровно там, где у шага 0a его не было.
        """
        row = {"path": "a.py", "session": "s", "state": "DIFFERS",
               "within_grace": False, "foreign_only": False,
               "continuation": prefix.CONT_CONTINUED}
        self.assertIn(prefix.genus_of(row), prefix.RAISE_GENERA)

    def test_the_genus_door_refuses_a_version_without_the_new_names(self):
        """Версия двери без оси — ГРОМКИЙ отказ, а не своя копия (ADR-1277).

        Меряется ПЕРЕЧЕНЬ ТРЕБУЕМЫХ имён в AST, а не `hasattr` у поднятого модуля:
        на живом дереве имена есть всегда, поэтому `hasattr` зелен и при СНЯТОМ
        требовании — мутация «убрать имена из перечня» на первой редакции этой
        пробы ВЫЖИЛА. Вопрос пробы: «требует ли дверь», а не «есть ли у неё».
        """
        tree = ast.parse(STEP0A.read_text(encoding="utf-8"))
        required = set()
        for node in ast.walk(tree):
            if not (isinstance(node, ast.FunctionDef) and node.name == "genus_door"):
                continue
            for sub in ast.walk(node):
                if isinstance(sub, ast.Tuple):
                    required |= {e.value for e in sub.elts
                                 if isinstance(e, ast.Constant)
                                 and isinstance(e.value, str)}
        for name in ("continuation_clause", "continuation_counts"):
            self.assertIn(name, required,
                          f"дверь рода НЕ ТРЕБУЕТ `{name}` — версия без оси "
                          f"поднимется молча, и сводка раздела умрёт тихо")
        mod = self.step0a.genus_door()
        for name in sorted(required):
            self.assertTrue(hasattr(mod, name), f"дверь не несёт требуемого {name}")

    def test_step0a_imports_the_census_door_and_keeps_no_copy_of_the_rule(self):
        """Своей копии правила «тронула ли база путь после объявления» нет.

        Меряется AST: искать слова подстрокой здесь нельзя — они стоя́т и в прозе,
        которая меру ОБЪЯСНЯЕТ.
        """
        tree = ast.parse(STEP0A.read_text(encoding="utf-8"))
        imports = [n for n in ast.walk(tree)
                   if isinstance(n, ast.ImportFrom)
                   and n.module == "successor_continuation_census"]
        self.assertEqual(len(imports), 1,
                         "дверь оси обязана ввозиться РОВНО одним местом")
        names = {a.name for a in imports[0].names}
        self.assertIn("continuation_verdict", names)


if __name__ == "__main__":
    unittest.main()
