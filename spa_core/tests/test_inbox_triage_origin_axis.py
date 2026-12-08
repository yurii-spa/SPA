"""Ось «а что на origin» у детерминированного разбора входящих (ADR-1214).

Каждая проверка рвёт РОВНО ОДНО звено оси, и рядом стои́т обратная половина: мерка,
краснеющая только в одну сторону, не отличает находку от своей формы.

Предмет — не величина расхождения, а ФОРМА ответа. `new N` этого отчёта читает КАЖДАЯ
сессия до первого своего действия, и N — про то дерево, которое дали шагу; прод-копия
очереди дрейфует от `origin` по построению. Замер 08.12.2026 (цикл #1375, ref
`279dd1b5f`): прод-дерево `new` 55, `origin/main` 442; из 55 показанных на ref уже закрыты
16, а 383 открытых карточки ref дереву не видны вовсе. Число мимо в ОБЕ стороны.

Сцены ставятся на НАСТОЯЩЕМ одноразовом репозитории, и имя ветки объявлено входом
(`git init -b`): без `-b` его берёт хост (`.claude/rules/deployment.md`, § GIT-ОКРУЖЕНИЕ),
и сцена, назвавшая потом `base`, была бы зелена здесь и красна на другом раннере.

# FROZEN-DATE-OK: injected-clock — все сцены зовут triage(..., now=_NOW), и возраст
# карточки считается от якоря, а не от стенных часов; `created` в карточках сцены — вход
# того же сравнения, обе стороны закреплены.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from spa_core.owner_queue import triage as T

_NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)
_REF = "base"


def _card(status: str, title: str = "карточка", kind: str = "task") -> str:
    return (f"---\ntrackerStatus:\n  type: inbox\ntitle: \"{title}\"\n"
            f"status: {status}\ncreated: 2026-12-01\nintake_kind: {kind}\n---\n\nтело\n")


def _git(cwd: str, *args: str) -> None:
    res = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                         check=False)
    if res.returncode != 0:                       # предпосылку сцены не обеспечили ⇒
        raise AssertionError(                     # падать ГРОМКО, а не судить молча
            f"git {' '.join(args[:2])} → {res.returncode}: {res.stderr.strip()[:300]}")


class _Scene(unittest.TestCase):
    """Одноразовый репозиторий с очередью: на ref три карточки, дерево правим в тестах."""

    #: Карточки на ref: две открытые, одна закрытая, и одна ЧУЖОГО трекера.
    ON_REF = {
        "inbox-visible-new": ("new", "видимая новая"),
        "inbox-hidden-new": ("new", "невидимая дереву новая"),
        "inbox-closed-on-ref": ("done", "закрытая на ref"),
        "own-chuzhoi-treker": ("needs-owner", "вопрос владельцу"),
    }

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        subprocess.run(["git", "init", "-b", _REF, self.root], capture_output=True,
                       text=True, check=True)
        _git(self.root, "config", "user.email", "t@local")
        _git(self.root, "config", "user.name", "t")
        self.tdir = Path(self.root) / "nimbalyst-local" / "tracker"
        self.tdir.mkdir(parents=True)
        for cid, (st, ti) in self.ON_REF.items():
            (self.tdir / f"{cid}.md").write_text(_card(st, ti), encoding="utf-8")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-m", "ref")
        self.addCleanup(self._tmp.cleanup)

    def axis(self, **kw):
        return T.triage(self.tdir, now=_NOW, origin_ref=kw.pop("ref", _REF), **kw)

    def make_subset(self) -> None:
        """Дерево становится ПОДМНОЖЕСТВОМ ref и вдобавок врёт статусом."""
        os.remove(self.tdir / "inbox-hidden-new.md")
        (self.tdir / "inbox-closed-on-ref.md").write_text(
            _card("new", "закрытая на ref"), encoding="utf-8")


class AxisMeasures(_Scene):
    def test_equal_tree_gives_a_MEASURED_zero_and_says_so(self):
        """Дерево = ref ⇒ исход `measured`, нули, и фраза говорит это ЯВНО.

        Обратная половина (сцена подмножества) — в тестах ниже: мерка, которая на любом
        дереве печатает «равно», ни о чём.
        """
        r = self.axis()
        self.assertEqual(r["origin_axis"], T.ORIGIN_MEASURED)
        self.assertEqual(r["origin_invisible_total"], 0)
        self.assertEqual(r["origin_phantom_new"], 0)
        line = T.origin_line(r)
        self.assertIn("ИЗМЕРЕН", line)
        self.assertIn("РАВНА", line)

    def test_only_inbox_cards_are_counted_on_ref(self):
        """Знаменатель оси — `inbox-*` ref, а не все трекеры.

        На ref лежит `own-*`; сложи множества — и доля «объявлен / не объявлен» говорила
        бы о другом населении, чем `new_total` отчёта.
        """
        r = self.axis()
        self.assertEqual(r["origin_cards_total"], 3)
        self.assertEqual(r["origin_new_total"], 2)

    def test_the_ref_is_an_input_and_is_printed(self):
        """Ref — ВХОД, и он назван в отчёте вместе с sha локальной копии."""
        r = self.axis()
        self.assertEqual(r["origin_ref"], _REF)
        self.assertRegex(r["origin_ref_sha"] or "", r"^[0-9a-f]{40}$")
        self.assertIn(_REF, T.origin_line(r))

    def test_the_sha_of_the_local_ref_copy_reaches_the_printed_phrase(self):
        """SHA обязан дойти до ФРАЗЫ, а не только до отчёта.

        `fetch` ось не зовёт, поэтому ответ дан о ТОЙ копии ref, что лежит локально.
        Без sha в строке читатель не может сказать, о какой именно копии ему ответили, —
        и прочитает «сверено со свежайшим origin». Мутация «не печатать sha» пережила
        первую редакцию батареи (мутационный прогон #1375: 15 убито из 16), потому что
        проверялось только ПОЛЕ отчёта.
        """
        r = self.axis()
        self.assertIn((r["origin_ref_sha"] or "")[:9], T.origin_line(r))
        # обратная половина: у третьего исхода sha НЕТ, и фраза его не выдумывает
        with tempfile.TemporaryDirectory() as outside:
            Path(outside, "inbox-x.md").write_text(_card("new"), encoding="utf-8")
            un = T.triage(Path(outside), now=_NOW, origin_ref=_REF)
        self.assertIsNone(un["origin_ref_sha"])
        self.assertNotIn((r["origin_ref_sha"] or "")[:9], T.origin_line(un))


class AxisNamesWhatIsInvisible(_Scene):
    def test_card_on_ref_absent_from_the_tree_is_counted(self):
        self.make_subset()
        self.assertEqual(self.axis()["origin_invisible_total"], 1)

    def test_open_subset_of_the_invisible_is_counted_separately(self):
        """«Потеряно N» без «из них открытых» не отличает закрытый вопрос от потерянного."""
        self.make_subset()
        r = self.axis()
        self.assertEqual(r["origin_invisible_new"], 1)
        # обратная половина: закрытая на ref карточка, которой нет в дереве, в ОТКРЫТЫЕ
        # не попадает — иначе число звало бы искать работу, которой нет
        os.remove(self.tdir / "inbox-closed-on-ref.md")
        r2 = self.axis()
        self.assertEqual(r2["origin_invisible_total"], 2)
        self.assertEqual(r2["origin_invisible_new"], 1)


class AxisNamesPhantoms(_Scene):
    def test_row_called_new_here_but_closed_on_ref_is_counted_and_named(self):
        """Вторая сторона ошибки: она зовёт сессию делать СДЕЛАННОЕ."""
        self.make_subset()
        r = self.axis()
        self.assertEqual(r["origin_phantom_new"], 1)
        self.assertEqual(r["origin_phantom_cards"], ["inbox-closed-on-ref"])

    def test_an_open_status_on_ref_is_not_a_phantom(self):
        """Обратная половина: `in-progress` на ref — открытая работа, а не фантом.

        Считать «всё, что не new» закрытым значило бы прятать живую работу под видом
        фантома — ошибка в сторону «чисто».
        """
        # Сцена: на ref карточка `in-progress`, в дереве она же `new`. Открытая работа
        # фантомом быть не может — иначе число звало бы бросить то, что идёт.
        (self.tdir / "inbox-visible-new.md").write_text(
            _card("in-progress", "идёт на ref"), encoding="utf-8")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-m", "idёт")
        (self.tdir / "inbox-visible-new.md").write_text(
            _card("new", "идёт на ref"), encoding="utf-8")
        r = self.axis()
        self.assertEqual(r["origin_phantom_new"], 0,
                         f"открытая работа названа фантомом: {r['origin_phantom_cards']}")
        for st in ("in-progress", "blocked", "needs-owner", "new"):
            self.assertNotIn(st, T.TERMINAL_STATUSES, f"{st} объявлен закрытым")
        for st in ("done", "owner-done", "ingested", "owner-accepted"):
            self.assertIn(st, T.TERMINAL_STATUSES, f"{st} не объявлен закрытым")


class AxisThirdOutcome(_Scene):
    def test_not_a_repository_is_unmeasured_with_a_named_cause_not_zeros(self):
        with tempfile.TemporaryDirectory() as outside:
            Path(outside, "inbox-x.md").write_text(_card("new"), encoding="utf-8")
            r = T.triage(Path(outside), now=_NOW, origin_ref=_REF)
        self.assertEqual(r["origin_axis"], T.ORIGIN_UNMEASURED)
        self.assertIsNone(r["origin_invisible_total"])
        self.assertIsNone(r["origin_phantom_new"])
        self.assertTrue(r["origin_unmeasured"])
        self.assertIn("НЕ ИЗМЕРЕНА", T.origin_line(r))

    def test_unresolvable_ref_inside_a_real_repo_is_unmeasured(self):
        """Репозиторий есть, а ref нет — сверять не с чем, и это НЕ «расхождений нет»."""
        r = self.axis(ref="refs/heads/net-takogo-ref-zzz")
        self.assertEqual(r["origin_axis"], T.ORIGIN_UNMEASURED)
        self.assertIsNone(r["origin_cards_total"])
        self.assertIn("не разрешается", r["origin_unmeasured"] or "")

    def test_missing_tracker_dir_is_unmeasured_not_an_empty_queue(self):
        r = T.triage(Path(self.root) / "net-takogo-kataloga", now=_NOW, origin_ref=_REF)
        self.assertEqual(r["origin_axis"], T.ORIGIN_UNMEASURED)
        self.assertIsNone(r["origin_new_total"])


class AxisNotAsked(_Scene):
    def test_library_default_is_NOT_ASKED_and_is_distinguishable_from_zero(self):
        quiet = T.triage(self.tdir, now=_NOW)
        self.assertEqual(quiet["origin_axis"], T.ORIGIN_NOT_ASKED)
        self.assertIsNone(quiet["origin_invisible_total"])
        self.assertNotEqual(T.origin_line(quiet), T.origin_line(self.axis()))
        self.assertIn("НЕ ЗАДАНА", T.origin_line(quiet))

    def test_old_schema_report_says_the_axis_was_never_asked(self):
        """Отчёт БЕЗ поля оси — «не спрашивали», а не нули (инв. #17)."""
        self.assertIn("НЕ СПРАШИВАЛИ", T.origin_line({"schema": "inbox-triage/2"}))

    def test_measured_verdict_without_numbers_is_called_a_contradiction(self):
        """Исход говорит «измерено», чисел нет — это СПОР отчёта с собой, не ноль."""
        line = T.origin_line({"origin_axis": T.ORIGIN_MEASURED})
        self.assertIn("СПОР", line)
        self.assertNotIn("РАВНА", line)

    def test_verdict_outside_the_vocabulary_is_named(self):
        self.assertIn("вне словаря", T.origin_line({"origin_axis": "ни_то_ни_это"}))


class SummaryCarriesBothNumbers(_Scene):
    def test_summary_line_carries_the_local_number_and_the_ref_number(self):
        self.make_subset()
        r = self.axis()
        line = T.summary_line(r)
        self.assertIn(f"new {r['new_total']}", line)
        self.assertIn(str(r["origin_new_total"]), line)
        self.assertIn(str(r["origin_invisible_total"]), line)
        self.assertIn(str(r["origin_phantom_new"]), line)

    def test_summary_line_of_an_unasked_axis_does_not_pretend_it_agreed(self):
        line = T.summary_line(T.triage(self.tdir, now=_NOW))
        self.assertIn("НЕ ЗАДАНА", line)
        self.assertNotIn("РАВНА", line)


class AxisTouchesNothing(_Scene):
    def test_the_axis_writes_nothing_into_the_tree(self):
        """Ось только ЧИТАЕТ: массовая правка очереди при конкурентных писателях запрещена."""
        self.make_subset()
        before = {p.name: p.read_bytes() for p in sorted(self.tdir.glob("*.md"))}
        head = subprocess.run(["git", "-C", self.root, "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout
        self.axis()
        after = {p.name: p.read_bytes() for p in sorted(self.tdir.glob("*.md"))}
        self.assertEqual(before, after)
        self.assertEqual(head, subprocess.run(
            ["git", "-C", self.root, "rev-parse", "HEAD"], capture_output=True,
            text=True, check=True).stdout)


class OneDoorOnly(unittest.TestCase):
    """Плумбинга у разбора нет ни одного: вторая копия read-through = тот же класс.

    Меряется AST, а не глазами: подстрока `git` живёт и в прозе докстринга, и судить по
    ней значило бы краснеть на объяснении.
    """

    def test_triage_has_no_subprocess_and_no_git_literal(self):
        import ast
        src = Path(T.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        imported = {a.name.split(".")[0] for n in ast.walk(tree)
                    if isinstance(n, ast.Import) for a in n.names}
        imported |= {(n.module or "").split(".")[0] for n in ast.walk(tree)
                     if isinstance(n, ast.ImportFrom)}
        self.assertNotIn("subprocess", imported)
        literals = {n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertNotIn("git", literals)
        self.assertNotIn("ls-tree", literals)

    def test_triage_imports_the_single_origin_door(self):
        import ast
        tree = ast.parse(Path(T.__file__).read_text(encoding="utf-8"))
        self.assertTrue(any(
            isinstance(n, ast.ImportFrom) and "owner_queue" in (n.module or "")
            and any(a.name == "origin_view" for a in n.names)
            for n in ast.walk(tree)),
            "ось обязана ввозить origin_view — иначе она отвечает НЕ ТОЙ дверью")

    def test_the_axis_never_goes_to_the_network(self):
        """`git fetch` ось не зовёт никогда: ответ дан о ТОЙ копии ref, что лежит локально."""
        import ast
        tree = ast.parse(Path(T.__file__).read_text(encoding="utf-8"))
        literals = {n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertNotIn("fetch", literals)


class SchemaIsBumped(unittest.TestCase):
    def test_schema_names_the_version_that_carries_the_axis(self):
        """Читатель обязан отличить отчёт с осью от отчёта без неё по СХЕМЕ, а не по
        наличию ключа: ключ можно потерять обрезкой, схема — утверждение производителя."""
        self.assertEqual(T.SCHEMA, "inbox-triage/3")


if __name__ == "__main__":
    unittest.main()
