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


def _card(status: str, title: str = "карточка", kind: str = "task", *,
          priority: str | None = None, probe: str | None = None) -> str:
    """Карточка сцены. ``kind=None`` ⇒ род НЕ ОБЪЯВЛЕН (третий исход, не род).

    Род, приоритет и проба — ВХОДЫ сцены, а не константы: на карточке, которая всегда
    объявляет род, «род НЕ ОБЪЯВЛЕН 0» неотличимо от «ось рода не считается вовсе»
    (ADR-1231).
    """
    lines = ["---", "trackerStatus:", "  type: inbox", f'title: "{title}"',
             f"status: {status}", "created: 2026-12-01"]
    if kind is not None:
        lines.append(f"intake_kind: {kind}")
    if priority is not None:
        lines.append(f"priority: {priority}")
    if probe is not None:
        lines.append(f"acceptance_probe: {probe}")
    return "\n".join(lines) + "\n---\n\nтело\n"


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


# ─────────────────────────────────────────────────────────────────────────────
# ADR-1231: ось origin считала КАРТОЧКИ и не считала РОД · приоритет · готовность
# ─────────────────────────────────────────────────────────────────────────────
#
# Замер 10.12.2026 (цикл #1396, ref `21e317b68`, дверь производителя `triage()`):
#
# | ось                 | прод-дерево (его читает КАЖДЫЙ цикл) | `origin/main` |
# |---------------------|--------------------------------------|---------------|
# | `new`               | 55                                   | **444**       |
# | род НЕ ОБЪЯВЛЕН     | **3**                                | **392**       |
# | без приоритета      | 40                                   | **342**       |
# | готовы к исполнению | **0**                                | **5**         |
#
# Недоучёт рода — в 130 раз и в сторону «почти всё разобрано». У готовности ошибка
# идёт в ДРУГУЮ сторону и опаснее: «готовы 0» читается как «брать нечего».


class _AxesScene(_Scene):
    """Дерево — ПОДМНОЖЕСТВО ref, и невидимые карточки отличаются ИМЕННО осями.

    Видимая карточка объявляет род, приоритет и пробу; невидимые — не объявляют
    ничего. Тогда древесное число по каждой оси РАВНО нулю, а число ref — нет, и
    мерка, забывшая ось, краснеет: на сцене, где обе стороны совпадают, отсутствие
    оси зачлось бы как её наличие.
    """

    ON_REF = {
        "inbox-visible-new": ("new", "видимая новая"),
        "inbox-hidden-bez-roda": ("new", "невидимая без рода"),
        "inbox-hidden-bez-roda-2": ("new", "вторая невидимая без рода"),
    }

    def setUp(self) -> None:
        super().setUp()
        # Видимая карточка объявляет ВСЁ, невидимые — НИЧЕГО.
        (self.tdir / "inbox-visible-new.md").write_text(
            _card("new", "видимая новая", kind="task", priority="high",
                  probe="apy_name_carries_one_kind"), encoding="utf-8")
        for cid in ("inbox-hidden-bez-roda", "inbox-hidden-bez-roda-2"):
            (self.tdir / f"{cid}.md").write_text(
                _card("new", cid, kind=None), encoding="utf-8")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-m", "осевая сцена")
        self.equal_tree = self.axis()          # дерево = ref: обратная половина
        os.remove(self.tdir / "inbox-hidden-bez-roda.md")
        os.remove(self.tdir / "inbox-hidden-bez-roda-2.md")

    def commit_only(self, name: str, text: str) -> None:
        """Положить на ref ОДНУ карточку и забрать её из дерева.

        `git add -A` поставил бы в индекс и удаления, сделанные `setUp`, то есть
        под-сцена меняла бы ref не только там, где хотела: дифференциал обязан
        двигать ОДНУ переменную.
        """
        path = self.tdir / name
        path.write_text(text, encoding="utf-8")
        _git(self.root, "add", "--", f"nimbalyst-local/tracker/{name}")
        _git(self.root, "commit", "-m", f"ref: {name}")
        os.remove(path)


class RefKindIsCounted(_AxesScene):
    def test_undeclared_kind_on_ref_is_counted_and_the_tree_number_is_zero(self):
        """Предмет находки: род НЕ ОБЪЯВЛЕН на ref считается, в дереве его 0."""
        r = self.axis()
        self.assertEqual(r["kind_unknown"], 0, "в дереве осталась карточка без рода — "
                                               "сцена не различает две стороны")
        self.assertEqual(r["origin_kind_unknown"], 2)
        self.assertEqual(r["origin_kind_declared"], 1)
        self.assertEqual(r["origin_new_rows"], 3)

    def test_the_equal_tree_gives_the_SAME_numbers_on_both_sides(self):
        """Обратная половина: мерка, печатающая «мимо» на любом дереве, ни о чём."""
        e = self.equal_tree
        self.assertEqual(e["origin_kind_unknown"], e["kind_unknown"])
        self.assertEqual(e["origin_no_priority"], e["no_priority"])
        self.assertEqual(e["origin_ready"], e["ready"])
        self.assertEqual(e["origin_new_rows"], e["new_total"])
        # измеренный ноль обязан быть СКАЗАН: без фразы на сцене равенства
        # «оси совпали» стало бы неотличимо от «оси не считались»
        self.assertIn("род НЕ ОБЪЯВЛЕН", T.origin_line(e))

    def test_kind_breakdown_on_ref_uses_the_declared_vocabulary(self):
        """Раскладка рода ref — по тому же словарю KINDS, а не по своему."""
        r = self.axis()
        self.assertEqual(set(r["origin_kind_counts"]), set(T.KINDS))
        self.assertEqual(r["origin_kind_counts"]["task"], 1)
        self.assertEqual(r["origin_kind_invalid"], 0)

    def test_a_kind_outside_the_vocabulary_on_ref_is_INVALID_not_undeclared(self):
        """Третий исход не схлопывается во второй: «вне словаря» ≠ «не объявлен»."""
        self.commit_only("inbox-hidden-bez-roda.md",
                         _card("new", "род вне словаря", kind="zzz-net-takogo"))
        r = self.axis()
        self.assertEqual(r["origin_kind_invalid"], 1)
        self.assertEqual(r["origin_kind_unknown"], 1)


class RefPriorityAndReadinessAreCounted(_AxesScene):
    def test_cards_without_priority_on_ref_are_counted(self):
        r = self.axis()
        self.assertEqual(r["no_priority"], 0)
        self.assertEqual(r["origin_no_priority"], 2)

    def test_readiness_on_ref_is_counted_and_errs_toward_WORK_not_quiet(self):
        """Готовность — вторая сторона ошибки: «готовы 0» читается как «брать нечего».

        На ref проба объявлена у ОДНОЙ карточки, и она в дереве ЕСТЬ; сцена ниже
        переносит пробу на НЕВИДИМУЮ, и тогда древесное «готовы 0» прячет живую
        исполнимую работу.
        """
        self.commit_only("inbox-hidden-bez-roda.md",
                         _card("new", "готовая невидимая", kind=None,
                               probe="apy_name_carries_one_kind"))
        r = self.axis()
        self.assertEqual(r["origin_ready"], 2)
        self.assertGreater(r["origin_ready"], r["ready"],
                           "готовность ref не больше древесной — сцена не различающая")

    def test_a_probe_declared_in_the_BODY_counts_on_ref_too(self):
        """Готовность объявляют ДВА способа, и ось ref обязана знать оба.

        Дверь `declared_ready` одна; знай ось только поле frontmatter — текстовая
        форма «проба: …» считалась бы необъявленной именно там, где её не видно
        дереву, и число ошибалось бы в сторону «брать нечего».
        """
        body = _card("new", "проба в теле", kind=None).replace(
            "тело", "проба: apy_name_carries_one_kind")
        self.commit_only("inbox-hidden-bez-roda.md", body)
        self.assertEqual(self.axis()["origin_ready"], 2)


class AxesPhraseReachesTheReader(_AxesScene):
    """Мера без читателя есть тишина: числа обязаны дойти до НАПЕЧАТАННОЙ строки."""

    def test_the_phrase_carries_the_ref_number_AND_the_tree_number(self):
        r = self.axis()
        line = T.origin_line(r)
        self.assertIn(str(r["origin_kind_unknown"]), line)
        self.assertIn(str(r["origin_no_priority"]), line)
        self.assertIn(str(r["origin_ready"]), line)
        self.assertIn("род НЕ ОБЪЯВЛЕН", line)
        # древесное число — рядом, иначе «392» не с чем сравнить
        self.assertIn("в дереве", line)

    def test_the_numbers_reach_the_whole_summary_line_too(self):
        """Шаг цикла печатает `summary_line`, а не `origin_line` — читатель ТАМ."""
        r = self.axis()
        whole = T.summary_line(r)
        self.assertIn(f"род НЕ ОБЪЯВЛЕН {r['origin_kind_unknown']}", whole)
        self.assertIn(f"готовы к исполнению {r['origin_ready']}", whole)

    def test_the_equal_scene_phrase_differs_from_the_subset_phrase(self):
        """Фраза одна на все случаи = она ни о чём."""
        self.assertNotEqual(T.origin_line(self.equal_tree), T.origin_line(self.axis()))


class AxesThirdOutcome(_AxesScene):
    def test_unmeasured_axis_leaves_the_axes_None_not_zero(self):
        """Ноль здесь сказал бы «на ref род объявлен у всех» — ответ ПРОТИВОПОЛОЖНЫЙ."""
        with tempfile.TemporaryDirectory() as outside:
            Path(outside, "inbox-x.md").write_text(_card("new"), encoding="utf-8")
            r = T.triage(Path(outside), now=_NOW, origin_ref=_REF)
        self.assertEqual(r["origin_axis"], T.ORIGIN_UNMEASURED)
        for field in T.ORIGIN_AXES_FIELDS:
            self.assertIsNone(r[field], f"{field} подставлен вместо «не измерено»")
        line = T.origin_line(r)
        self.assertIn("НЕ ИЗМЕРЕНА", line)
        # строка выходит РАНЬШЕ фразы осей, и это верно: причина уже названа, а
        # второе «НЕ ИЗМЕРЕНЫ» было бы шумом. Запрещено другое — напечатать ЧИСЛО.
        for word in ("род НЕ ОБЪЯВЛЕН", "без приоритета", "готовы к исполнению"):
            self.assertNotIn(word, line, f"строка третьего исхода несёт «{word}»")
        # третий исход САМОЙ фразы — её собственной дверью
        self.assertIn("НЕ ИЗМЕРЕНЫ", T.origin_axes_phrase(r))

    def test_axis_not_asked_leaves_the_axes_None_too(self):
        quiet = T.triage(self.tdir, now=_NOW)
        for field in T.ORIGIN_AXES_FIELDS:
            self.assertIsNone(quiet[field], f"{field} объявлен при НЕ ЗАДАННОЙ оси")

    def test_a_report_of_the_older_schema_gets_a_named_cause_not_zeros(self):
        """Отчёт схемы ≤3 поля не несёт вовсе — это «НЕ ИЗМЕРЕНЫ», а не нули."""
        phrase = T.origin_axes_phrase({"origin_axis": T.ORIGIN_MEASURED})
        self.assertIn("НЕ ИЗМЕРЕНЫ", phrase)
        self.assertNotIn("род НЕ ОБЪЯВЛЕН 0", phrase)

    def test_every_declared_axis_field_is_present_in_a_measured_report(self):
        """Перечень полей — объявление, и оно обязано совпасть с отчётом.

        Укоротись перечень молча — «не измерено» у одного поля разъехалось бы с
        «не измерено» у остальных, и третий исход стал бы частичным.
        """
        r = self.axis()
        for field in T.ORIGIN_AXES_FIELDS:
            self.assertIn(field, r, f"{field} объявлен в перечне, но отчёт его не несёт")


class TwoReadersOfNewAreCompared(_AxesScene):
    """Население `new` на ref спрашивают ДВЕ двери, и спор НАЗЫВАЕТСЯ, а не замазывается."""

    def test_agreeing_readers_give_a_MEASURED_zero_spat(self):
        r = self.axis()
        self.assertEqual(r["origin_new_rows"], r["origin_new_total"])
        self.assertIsNone(r["origin_row_reader_spat"])

    def test_a_disagreement_between_the_two_readers_is_named_in_the_report(self):
        """Шов подменяется СВОЕЙ сценой: инъекция входа этот переходник не исполняет.

        Четыре формы frontmatter (двойной ключ · вложенный · в кавычках · с хвостовым
        пробелом) обе двери читают ОДИНАКОВО (замер #1396) — различающей карточки
        для этого звена нет, и сцена подменяет ШОВ `cards_from_texts`, а не вход.
        Подмена закрывается контекстом с возвратом: пережившая сцену жила бы у соседа.
        """
        from unittest import mock

        from spa_core.owner_queue import origin_view

        real = origin_view.cards_from_texts

        def fewer(texts):
            # одна карточка «теряется» у второго читателя — ровно тот спор, который
            # молча выбрал бы одно из двух чисел
            return real(texts)[1:]

        with mock.patch.object(origin_view, "cards_from_texts", fewer):
            r = self.axis()
        self.assertIsNotNone(r["origin_row_reader_spat"])
        self.assertIn("РАЗНОЕ население", r["origin_row_reader_spat"])
        self.assertIn("⚠️", T.origin_line(r))
        # обратная половина: подмена снята, спора снова нет
        self.assertIsNone(self.axis()["origin_row_reader_spat"])
        self.assertIs(origin_view.cards_from_texts, real,
                      "подмена пережила сцену — вред у СОСЕДА по процессу")


class OneDoorForBothPopulations(unittest.TestCase):
    """Строку разбора и свёртку зовут ОБА населения, и копии предиката нет ни одной.

    Меряется AST: подстрока живёт и в прозе докстринга, и судить по ней значило бы
    краснеть на объяснении (та же мерка, что у `OneDoorOnly` выше).
    """

    @staticmethod
    def _calls_inside(func_name: str) -> set:
        import ast
        tree = ast.parse(Path(T.__file__).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == func_name:
                return {n.func.id for n in ast.walk(node)
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        raise AssertionError(f"у разбора нет функции {func_name!r} — мерить нечем")

    def test_both_the_tree_loop_and_the_axis_call_the_single_row_door(self):
        self.assertIn("row_for", self._calls_inside("triage"))
        self.assertIn("row_for", self._calls_inside("origin_axis"))

    def test_both_populations_are_folded_by_the_single_aggregation(self):
        self.assertIn("axes_of", self._calls_inside("triage"))
        self.assertIn("axes_of", self._calls_inside("origin_axis"))

    def test_the_readiness_predicate_lives_in_exactly_one_place(self):
        """`_PROBE_RE` зовётся ТОЛЬКО из `declared_ready`.

        Второй зов означал бы вторую копию предиката готовности, а расхождение такой
        пары неотличимо от находки о карточках.
        """
        import ast
        tree = ast.parse(Path(T.__file__).read_text(encoding="utf-8"))
        owners = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            if any(isinstance(n, ast.Name) and n.id == "_PROBE_RE"
                   for n in ast.walk(node)):
                owners.add(node.name)
        self.assertEqual(owners, {"declared_ready"},
                         f"предикат готовности зовут из {sorted(owners)}")

    def test_read_cards_delegates_to_the_single_parse_door(self):
        """У разбора карточек ref ОДНА реализация: `read_cards` → `cards_from_texts`.

        Своя копия цикла разбора у `read_cards` разошлась бы с дверью оси ровно на
        том, какой обрыв считать «не измерено», и один из двух читателей однажды
        молча потерял бы карточку.
        """
        import ast

        from spa_core.owner_queue import origin_view
        tree = ast.parse(Path(origin_view.__file__).read_text(encoding="utf-8"))
        bodies = {n.name: n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)}
        self.assertIn("cards_from_texts", bodies, "двери разбора текстов нет вовсе")
        called = {n.func.id for n in ast.walk(bodies["read_cards"])
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("cards_from_texts", called,
                      "`read_cards` не делегирует — это вторая копия разбора")
        self.assertNotIn("OriginCard", called,
                         "`read_cards` сам собирает карточку — копия разбора вернулась")

    def test_the_declared_field_list_covers_every_axis_field_the_report_adds(self):
        """Перечень полей судится ЗАМЕРОМ, а не прозой: список мутацией не виден.

        Урок G1187 п. 4 (ADR-1230): строку-перечень никто не исполняет, поэтому
        укороти её — и «не измерено» у выпавшего поля разъехалось бы с остальными
        МОЛЧА. Перечень сверяется с полями, которые отчёт РЕАЛЬНО добавил: взят
        измеренный отчёт, из его `origin_*` вычтены счётные поля ADR-1214.
        """
        counts_of_adr_1214 = {
            "origin_axis", "origin_ref", "origin_ref_sha", "origin_unmeasured",
            "origin_cards_total", "origin_new_total", "origin_invisible_total",
            "origin_invisible_new", "origin_phantom_new", "origin_phantom_cards",
        }
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-b", _REF, tmp], capture_output=True,
                           text=True, check=True)
            _git(tmp, "config", "user.email", "t@local")
            _git(tmp, "config", "user.name", "t")
            tdir = Path(tmp) / "nimbalyst-local" / "tracker"
            tdir.mkdir(parents=True)
            (tdir / "inbox-odna.md").write_text(_card("new"), encoding="utf-8")
            _git(tmp, "add", "-A")
            _git(tmp, "commit", "-m", "ref")
            rep = T.triage(tdir, now=_NOW, origin_ref=_REF)
        self.assertEqual(rep["origin_axis"], T.ORIGIN_MEASURED)
        added = {k for k in rep if k.startswith("origin_")} - counts_of_adr_1214
        self.assertEqual(set(T.ORIGIN_AXES_FIELDS), added,
                         "перечень полей осей разошёлся с отчётом: "
                         f"в перечне нет {sorted(added - set(T.ORIGIN_AXES_FIELDS))}, "
                         f"лишних {sorted(set(T.ORIGIN_AXES_FIELDS) - added)}")

    def test_the_axis_asks_for_texts_once_and_parses_them_without_a_second_git_read(self):
        """ОДИН пакет текстов на два вопроса: второе чтение — второй процесс git.

        Между двумя чтениями ref мог бы сдвинуться, и числа говорили бы о разных
        вершинах под одним sha.
        """
        calls = self._calls_inside("origin_axis")
        inside = Path(T.__file__).read_text(encoding="utf-8")
        self.assertIn("origin_view.read_texts", inside)
        self.assertIn("origin_view.cards_from_texts", inside)
        self.assertNotIn("origin_view.read_cards(", inside,
                         "ось зовёт `read_cards` — это ВТОРОЕ чтение тех же байтов")
        self.assertNotIn("subprocess", calls)


class SchemaIsBumpedForTheAxes(unittest.TestCase):
    def test_schema_names_the_version_that_carries_the_kind_axes(self):
        """Читатель обязан отличить отчёт с осями рода от отчёта без них по СХЕМЕ.

        Предыдущая редакция этой проверки называла `inbox-triage/3` — версию, у
        которой осей рода на ref не было. Номер поднят ВМЕСТЕ с полями (ADR-1231), и
        проверка по-прежнему утверждает РОВНО одно: производитель объявляет версию
        сам, а ключ можно потерять обрезкой (инв. #16 — это не ослабление, а то же
        утверждение о новой версии; запись в журнале 2026-W50).
        """
        self.assertEqual(T.SCHEMA, "inbox-triage/4")


if __name__ == "__main__":
    unittest.main()
