# -*- coding: utf-8 -*-
"""Пятнадцатая дверь доставки (ADR-1220) — ДВОЙНИК ЗАГОЛОВКА В ТЕТРАДИ.

Каждая сцена — РЕАЛЬНОЕ состояние, а не выдумка:

* ``da168ed48`` (цикл #1384, 08.12) добавил ВТОРОЙ ``### Заказ G1175
  (следующему циклу)`` с ДРУГИМ телом (112 и 87 строк, md5 ``23c25a7a…``
  против ``3ff18f59…``), и тем же пушем превратил заголовок ``G1174`` в
  заглушку ``— В АРХИВЕ``. Счёт заголовков от этого НЕ ДВИНУЛСЯ: ``5 = 5``;
* правило границы тела ``^#`` обрывает заказ на строке ``#1384 …`` — замер
  09.12 даёт 11 и 43 строки вместо настоящих 112 и 87, и для ОТПЕЧАТКА это
  fail-OPEN: совпавший короткий зачин превратил бы находку в повтор;
* заглушка снятого заказа (``### Заказ G1174 — В АРХИВЕ``) объявленной формы
  НЕ держит, и считать её живым заказом значило бы читать архив как двойника.

Времени в тестах нет; номеров процессов нет; имя ветки одноразовой сцены
объявлено входом (``git init -b main``) — три двери хоста закрыты
(`.claude/rules/deployment.md`). Живое дерево не трогается: байты сцен
собираются в памяти либо в одноразовом каталоге.
"""
import importlib.util
import json

import subprocess
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
CENSUS = _ROOT / "scripts" / "order_heading_collision_census.py"
CARD_REL = ("nimbalyst-local/tracker/"
            "inbox-task-portfolio-cio-dynamic-capital-alloc.md")

#: Имя ветки сцены — ВХОД, а не умолчание хоста: `init.defaultBranch` на
#: `ubuntu-latest` даёт `master`, на Маке `main`, и фикстура, назвавшая потом
#: `origin/main`, была бы зелена здесь и красна там.
SCENE_BRANCH = "main"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def census():
    return _load(CENSUS, "_census_1220")


def pusher():
    return _load(_ROOT / "push_to_github.py", "_pusher_1220")


def order(number: str, body: str) -> str:
    """Один заказ объявленной формы. Тело — как его пишет тетрадь."""
    return f"### Заказ {number} (следующему циклу)\n\n{body}\n"


#: Сцена 08.12 ДО доставки: пять заголовков, двойников НЕТ.
BEFORE = (
    "## ЖИВОЙ ЗАКАЗ\n\n"
    + order("G1068", "**0.** ноябрьская заглушка.")
    + order("G1069", "**0.** ноябрьская заглушка.")
    + order("G1174", "**1.** живое тело заказа #1379.")
    + order("G1175", "**1.** живое тело заказа #1380.")
    + order("G1176", "**1.** живое тело заказа #1381.")
)

#: Сцена 08.12 ПОСЛЕ доставки: `G1174` ушёл в заглушку, пришёл ВТОРОЙ `G1175`
#: с ДРУГИМ телом. Заголовков по-прежнему ПЯТЬ.
AFTER = (
    "## ЖИВОЙ ЗАКАЗ\n\n"
    + order("G1068", "**0.** ноябрьская заглушка.")
    + order("G1069", "**0.** ноябрьская заглушка.")
    + "### Заказ G1174 — В АРХИВЕ\n\nТело снято, md5 в заглушке.\n"
    + order("G1175", "**1.** живое тело заказа #1380.")
    + order("G1176", "**1.** живое тело заказа #1381.")
    + order("G1175", "**1.** ДРУГОЕ живое тело, его написал #1384.")
)


class TheSceneIsRealBeforeAnythingIsJudged(unittest.TestCase):
    """Предпосылка батареи ИЗМЕРЕНА, а не объявлена."""

    def test_the_heading_count_does_not_move(self):
        """Та самая ось, что отвечала `5 = 5` на живом двойнике."""
        c = census()
        self.assertEqual(len(c.order_blocks(BEFORE)), 5)
        self.assertEqual(len(c.order_blocks(AFTER)), 5)

    def test_the_heading_set_does_not_grow_either(self):
        """Сверка МНОЖЕСТВАМИ двойника схлопывает — она тоже слепа."""
        c = census()
        before = {n for n, _h, _b, _l in c.order_blocks(BEFORE)}
        after = {n for n, _h, _b, _l in c.order_blocks(AFTER)}
        self.assertFalse(after - before,
                         "множество номеров НЕ выросло — и это верно; "
                         "именно поэтому оно не мера двойника")

    def test_the_two_bodies_really_differ(self):
        """Иначе сцена изображала бы ПОВТОР, а не находку."""
        c = census()
        bodies = [b for n, _h, b, _l in c.order_blocks(AFTER) if n == "G1175"]
        self.assertEqual(len(bodies), 2)
        self.assertNotEqual(bodies[0], bodies[1])


class TheCensusAnswersTheQuestionTheCountCannot(unittest.TestCase):

    def setUp(self):
        self.c = census()

    def test_before_is_unambiguous(self):
        v = self.c.verdict(BEFORE, source="сцена ДО")
        self.assertEqual(v["ambiguous"], [])
        self.assertIsNone(v["unmeasured"])

    def test_after_is_a_finding_and_names_the_number(self):
        v = self.c.verdict(AFTER, source="сцена ПОСЛЕ")
        self.assertEqual([r["number"] for r in v["ambiguous"]], ["G1175"])
        self.assertEqual(len(v["ambiguous"][0]["occurrences"]), 2)

    def test_an_archived_stub_is_not_a_live_order(self):
        """`### Заказ G1174 — В АРХИВЕ` формы не держит: архив ≠ двойник."""
        v = self.c.verdict(AFTER)
        self.assertNotIn("G1174",
                         {r["number"] for r in v["ambiguous"]})
        self.assertEqual(v["headings"], 5,
                         "заглушка в счёт живых заказов не входит")

    def test_identical_bodies_are_a_repeat_and_NOT_a_finding(self):
        """ТРЕТИЙ род не схлопывается во второй: читателю он однозначен."""
        same = ("## ЖИВОЙ ЗАКАЗ\n\n"
                + order("G1200", "**1.** одно и то же тело.")
                + order("G1200", "**1.** одно и то же тело."))
        v = self.c.verdict(same)
        self.assertEqual(v["ambiguous"], [], "тела РАВНЫ — находки нет")
        self.assertEqual([r["number"] for r in v["duplicated"]], ["G1200"])

    def test_no_heading_in_the_declared_form_is_unmeasured(self):
        """«Двойников нет» было бы утверждением о замере, которого не было."""
        v = self.c.verdict("## Карточка без заказов\n\nтекст.\n")
        self.assertEqual(v["ambiguous"], [])
        self.assertIsNotNone(v["unmeasured"])
        self.assertIn("объявленной форме", v["unmeasured"])

    def test_unread_text_is_unmeasured_and_not_zero(self):
        v = self.c.verdict(None)
        self.assertIsNone(v["headings"], "не прочитали ≠ заголовков ноль")
        self.assertIsNotNone(v["unmeasured"])

    def test_unreadable_card_is_unmeasured_not_empty(self):
        c = self.c
        _text, why = c.read_card(Path(tempfile.gettempdir()) / "нет-такого-1220")
        self.assertIsNotNone(why)
        self.assertIn("не прочитана", why)


class TheBodyBoundaryIsHashAndSpace(unittest.TestCase):
    """Правило `^#` обрывает тело на НОМЕРЕ ЦИКЛА, и это fail-OPEN отпечатка."""

    def setUp(self):
        self.c = census()
        #: Два РАЗНЫХ заказа с ОДИНАКОВЫМ зачином до строки `#1384 …`.
        self.text = ("## ЖИВОЙ ЗАКАЗ\n\n"
                     "### Заказ G1300 (следующему циклу)\n\n"
                     "**1.** общий зачин.\n"
                     "#1384 перемерил свод своим зовом.\n"
                     "**2.** РАЗЛИЧИЕ ПЕРВОГО заказа.\n\n"
                     "### Заказ G1300 (следующему циклу)\n\n"
                     "**1.** общий зачин.\n"
                     "#1384 перемерил свод своим зовом.\n"
                     "**2.** РАЗЛИЧИЕ ВТОРОГО заказа, совсем другое.\n")

    def test_the_cycle_number_line_is_not_a_heading(self):
        bodies = [b for n, _h, b, _l in self.c.order_blocks(self.text)]
        self.assertEqual(len(bodies), 2)
        for b in bodies:
            self.assertIn("РАЗЛИЧИЕ", b,
                          "тело оборвано на `#1384 …` — различие потеряно")

    def test_the_naive_rule_would_turn_the_finding_into_a_repeat(self):
        """Положительный контроль ровно на подмену, а не на вкус правила."""
        import re
        naive = re.compile(r"^#", re.MULTILINE)
        prefixes = []
        for m in self.c.LIVE_ORDER_RE.finditer(self.text):
            nxt = naive.search(self.text, m.end() + 1)
            stop = nxt.start() if nxt else len(self.text)
            prefixes.append(self.text[m.end():stop])
        self.assertEqual(prefixes[0], prefixes[1],
                         "предпосылка контроля: под правилом `^#` тела РАВНЫ")
        v = self.c.verdict(self.text)
        self.assertEqual([r["number"] for r in v["ambiguous"]], ["G1300"],
                         "под ПРАВИЛЬНЫМ правилом это находка, а не повтор")

    def test_a_deeper_heading_still_bounds_the_body(self):
        """`####` — заголовок, и тело обязано на нём кончиться."""
        text = ("### Заказ G1301 (следующему циклу)\n\nтело.\n\n"
                "#### Контрольный прогон\n\nчужой текст.\n")
        body = self.c.order_blocks(text)[0][2]
        self.assertNotIn("чужой текст", body)


class _Scene:
    """Одноразовое дерево с origin/<ветка>. Имя ветки — ВХОД сцены."""

    def __init__(self, before_text: str):
        self.dir = Path(tempfile.mkdtemp(prefix="order1220_"))
        self.remote = self.dir / "remote.git"
        self.work = self.dir / "work"
        subprocess.run(["git", "init", "--bare", "-b", SCENE_BRANCH,
                        str(self.remote)], check=True, capture_output=True)
        subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(self.work)],
                       check=True, capture_output=True)
        self.card = self.work / CARD_REL
        self.card.parent.mkdir(parents=True, exist_ok=True)
        self.card.write_text(before_text, encoding="utf-8")
        self._git("config", "user.email", "scene@spa")
        self._git("config", "user.name", "scene")
        self._git("add", "-A")
        self._git("commit", "-m", "сцена: тетрадь ДО доставки")
        self._git("remote", "add", "origin", str(self.remote))
        self._git("push", "-u", "origin", SCENE_BRANCH)

    def _git(self, *args):
        return subprocess.run(["git", "-C", str(self.work), *args], check=True,
                              capture_output=True)

    def deliver(self, text: str):
        self.card.write_text(text, encoding="utf-8")
        return str(self.card)

    def close(self):
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)


class TheDoorIsDifferential(unittest.TestCase):
    """Отказ только на РОСТЕ: давний двойник чужую починку не запирает."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def setUp(self):
        self.runner = str(_ROOT / "push_to_github.py")

    def test_the_real_pair_is_refused(self):
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            with self.assertRaises(
                    self.p.DeliveryGrowsAmbiguousOrderHeadings) as ctx:
                self.p.enforce_delivery_order_heading_unique(
                    [path], runner_file=self.runner, branch=SCENE_BRANCH)
            text = str(ctx.exception)
            self.assertIn("G1175", text, "отказ обязан НАЗВАТЬ номер")
            self.assertIn("5 = 5", text,
                          "отказ обязан назвать, ПОЧЕМУ счёт молчал")
        finally:
            scene.close()

    def test_a_preexisting_twin_is_named_and_does_not_block(self):
        """Иначе отказ пришёл бы на ВЕРНОМ состоянии (урок ADR-1073)."""
        scene = _Scene(AFTER)
        try:
            path = scene.deliver(AFTER + "\nдописанная строка.\n")
            v = self.p.enforce_delivery_order_heading_unique(
                [path], runner_file=self.runner, branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["debt"])
            self.assertEqual(v[0]["number"], "G1175")
        finally:
            scene.close()

    def test_a_fix_passes(self):
        """Починка (новый СВОБОДНЫЙ номер) обязана проходить дверь."""
        scene = _Scene(AFTER)
        try:
            fixed = AFTER.replace(
                "### Заказ G1175 (следующему циклу)\n\n"
                "**1.** ДРУГОЕ живое тело, его написал #1384.",
                "### Заказ G1177 (следующему циклу)\n\n"
                "**1.** ДРУГОЕ живое тело, его написал #1384.")
            path = scene.deliver(fixed)
            v = self.p.enforce_delivery_order_heading_unique(
                [path], runner_file=self.runner, branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["clean"])
        finally:
            scene.close()

    def test_a_brand_new_card_with_a_twin_is_growth(self):
        """Пути на origin НЕТ ⇒ сторона «до» ПУСТА, и это ЗАМЕР, не сбой."""
        scene = _Scene(BEFORE)
        try:
            fresh = scene.work / "nimbalyst-local/tracker/inbox-new-1220.md"
            fresh.write_text(AFTER, encoding="utf-8")
            with self.assertRaises(
                    self.p.DeliveryGrowsAmbiguousOrderHeadings):
                self.p.enforce_delivery_order_heading_unique(
                    [str(fresh)], runner_file=self.runner,
                    branch=SCENE_BRANCH)
        finally:
            scene.close()

    def test_the_override_names_itself_and_does_not_block(self):
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            v = self.p.enforce_delivery_order_heading_unique(
                [path], allow=True, runner_file=self.runner,
                branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["grown"])
        finally:
            scene.close()

    def test_a_card_without_orders_is_not_the_subject(self):
        """Предмет опознаётся БАЙТАМИ, а не именем файла."""
        scene = _Scene(BEFORE)
        try:
            other = scene.work / "nimbalyst-local/tracker/own-prosto-vopros.md"
            other.write_text("## Что случилось\n\nтекст.\n", encoding="utf-8")
            v = self.p.enforce_delivery_order_heading_unique(
                [str(other)], runner_file=self.runner, branch=SCENE_BRANCH)
            self.assertEqual(v, [], "карточка без заказов судиться не должна")
            self.assertIn("судить нечего",
                          self.p.delivery_order_heading_summary())
        finally:
            scene.close()

    def test_a_non_tracker_file_is_not_the_subject(self):
        scene = _Scene(BEFORE)
        try:
            doc = scene.work / "docs" / "journal" / "2026-W50.md"
            doc.parent.mkdir(parents=True, exist_ok=True)
            doc.write_text(AFTER, encoding="utf-8")
            v = self.p.enforce_delivery_order_heading_unique(
                [str(doc)], runner_file=self.runner, branch=SCENE_BRANCH)
            self.assertEqual(v, [])
        finally:
            scene.close()

    def test_the_generated_board_is_not_the_subject(self):
        scene = _Scene(BEFORE)
        try:
            board = scene.work / "nimbalyst-local/tracker/_BOARD.md"
            board.write_text(AFTER, encoding="utf-8")
            v = self.p.enforce_delivery_order_heading_unique(
                [str(board)], runner_file=self.runner, branch=SCENE_BRANCH)
            self.assertEqual(v, [])
        finally:
            scene.close()


class UnmeasuredIsNamedAndNeverPassesAsClean(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def test_missing_prober_is_unmeasured_with_a_reason(self):
        """Прибор ввозится из дерева ЗАПУЩЕННОГО CLI; нет его ⇒ не «чисто»."""
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            empty = Path(tempfile.mkdtemp(prefix="order1220_norunner_"))
            v = self.p.enforce_delivery_order_heading_unique(
                [path], runner_file=str(empty / "push_to_github.py"),
                branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["unmeasured"])
            self.assertIn("НЕ ИЗМЕРЕНА", v[0]["reason"])
            self.assertIn("НЕ ИЗМЕРЕНО",
                          self.p.delivery_order_heading_summary())
        finally:
            scene.close()

    def test_a_prober_without_the_parse_door_is_unmeasured(self):
        """Урок #1217: ни одна сцена не подавала прибор БЕЗ двери разбора."""
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            fake = Path(tempfile.mkdtemp(prefix="order1220_nodoor_"))
            (fake / "scripts").mkdir()
            (fake / "scripts" / "order_heading_collision_census.py").write_text(
                "# прибор без двери разбора\nX = 1\n", encoding="utf-8")
            v = self.p.enforce_delivery_order_heading_unique(
                [path], runner_file=str(fake / "push_to_github.py"),
                branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["unmeasured"])
            self.assertIn("двери разбора", v[0]["reason"])
        finally:
            scene.close()

    def test_a_tree_without_git_is_unmeasured_not_growth(self):
        """Сбой git обязан дать «не измерено», а не ложный РОСТ."""
        plain = Path(tempfile.mkdtemp(prefix="order1220_nogit_"))
        card = plain / CARD_REL
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text(AFTER, encoding="utf-8")
        v = self.p.enforce_delivery_order_heading_unique(
            [str(card)], runner_file=str(_ROOT / "push_to_github.py"),
            branch=SCENE_BRANCH)
        self.assertEqual([r["state"] for r in v], ["unmeasured"])

    def test_a_repo_without_the_origin_ref_is_unmeasured_not_growth(self):
        """ДЫРА СЦЕН, найденная мутацией #1385: корень ЕСТЬ, ссылки НЕТ.

        Единственная прежняя сцена без git отсекалась РАНЬШЕ — на
        `_delivery_repo_root`, — то есть ранний отказ ВЫШЕ переписывал сцену
        НИЖЕ, и ветка «`rev-parse origin/<ветка>` не ответил» не исполнялась
        ни разу. Здесь репозиторий настоящий, а удалённого у него НЕТ:
        сторона «до доставки» обязана стать `unmeasured`, а не пустой — иначе
        сбой git читался бы как РОСТ и дверь отказала бы на ровном месте.
        """
        work = Path(tempfile.mkdtemp(prefix="order1220_noremote_"))
        subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(work)],
                       check=True, capture_output=True)
        card = work / CARD_REL
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text(AFTER, encoding="utf-8")
        for args in (["config", "user.email", "scene@spa"],
                     ["config", "user.name", "scene"],
                     ["add", "-A"], ["commit", "-m", "сцена без origin"]):
            subprocess.run(["git", "-C", str(work), *args], check=True,
                           capture_output=True)
        v = self.p.enforce_delivery_order_heading_unique(
            [str(card)], runner_file=str(_ROOT / "push_to_github.py"),
            branch=SCENE_BRANCH)
        self.assertEqual([r["state"] for r in v], ["unmeasured"],
                         "удалённого нет ⇒ НЕ ИЗМЕРЕНО, а не рост")
        self.assertTrue(v[0]["reason"], "исход без НАЗВАННОЙ причины = молчание")
        self.assertIn("origin", v[0]["reason"].lower())

    def test_the_summary_tells_apart_never_called_from_nothing_to_judge(self):
        self.p._ORDER_HEADING_VERDICTS.clear()
        self.p._ORDER_HEADING_GATE["called"] = False
        self.assertIn("не зван НИ РАЗУ",
                      self.p.delivery_order_heading_summary())
        self.p._ORDER_HEADING_GATE["called"] = True
        self.assertIn("судить нечего",
                      self.p.delivery_order_heading_summary())


class OneImplementationTwoDoors(unittest.TestCase):

    def test_the_batch_cli_imports_the_same_object(self):
        """Разойдись копии — одна дверь отказывала бы, вторая везла двойника.

        Мерится ЛИЧНОСТЬ, а не ИМЯ: мутация #1385 завела в batch-CLI свою
        `def` с тем же именем и ПЕРЕЖИЛА сверку `__qualname__` — имя у копии
        совпадает по построению. Вопрос «та же ли это реализация» отвечает
        только `is` (дословно урок «мерка по имени — половина вопроса»).
        """
        batch = _load(_ROOT / "push_to_github_batch.py", "_batch_1220")
        root = _load(_ROOT / "push_to_github.py", "_batch_1220_root")
        #: Корень ввозится ТЕМ ЖЕ путём, которым его ввозит сам batch-CLI:
        #: иначе два отдельных ввоза дали бы два разных объекта и тест не
        #: отличал бы копию от общей реализации (ложная краснота).
        self.assertIs(batch.enforce_delivery_order_heading_unique,
                      batch._root_push.enforce_delivery_order_heading_unique,
                      "batch-CLI завёл СВОЮ копию двери — одна отказывала бы, "
                      "вторая молча везла двойника")
        self.assertIs(batch.DeliveryGrowsAmbiguousOrderHeadings,
                      batch._root_push.DeliveryGrowsAmbiguousOrderHeadings)
        self.assertEqual(batch.ORDER_HEADING_AMBIGUITY_EXIT,
                         root.ORDER_HEADING_AMBIGUITY_EXIT)

    def test_the_exit_code_is_its_own(self):
        """Код, совпавший с соседним, сделал бы отказ неразличимым."""
        p = pusher()
        self.assertEqual(p.ORDER_HEADING_AMBIGUITY_EXIT, 22)
        others = {p.BYTES_DRIFT_EXIT, p.DELIVERY_TREE_EXIT,
                  p.NOT_PYTHON_EXIT, p.FAT_ADR_TITLE_EXIT,
                  p.CARDLESS_BOARD_EXIT, p.STALE_BOARD_STATUS_EXIT,
                  p.UNCENSUSED_MODULE_EXIT, p.UNGATED_REF_READ_EXIT,
                  p.CI_CLAIM_IDENTITY_EXIT}
        self.assertNotIn(p.ORDER_HEADING_AMBIGUITY_EXIT, others)

    def test_every_except_name_of_the_new_gate_resolves(self):
        """Урок #1217: `except <Имя>`, которого нет, даёт код 1 вместо кода двери."""
        import ast
        for rel in ("push_to_github.py", "push_to_github_batch.py"):
            src = (_ROOT / rel).read_text(encoding="utf-8")
            tree = ast.parse(src)
            names = {n.id for n in ast.walk(tree)
                     if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            names |= {n.name for n in ast.walk(tree)
                      if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
            import builtins
            names |= set(dir(builtins))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Try):
                    continue
                calls = {c.func.id for c in ast.walk(node)
                         if isinstance(c, ast.Call)
                         and isinstance(c.func, ast.Name)}
                if "enforce_delivery_order_heading_unique" not in calls:
                    continue
                for h in node.handlers:
                    if h.type is None:
                        continue
                    for n in ast.walk(h.type):
                        if isinstance(n, ast.Name):
                            self.assertIn(
                                n.id, names,
                                f"{rel}: `except {n.id}` — имени в модуле НЕТ, "
                                f"в миг отказа это NameError, а не код двери")


class TheCensusCliIsItsOwnReader(unittest.TestCase):
    """Коды возврата различают три исхода — иначе читателю их не отличить."""

    def _run(self, *args):
        r = subprocess.run(["python3", str(CENSUS), *args],
                           capture_output=True, text=True, timeout=120,
                           cwd=str(_ROOT))
        return r.returncode, r.stdout + r.stderr

    def test_a_clean_notebook_exits_zero(self):
        tmp = Path(tempfile.mkdtemp(prefix="order1220_cli_")) / "card.md"
        tmp.write_text(BEFORE, encoding="utf-8")
        code, out = self._run("--card", str(tmp))
        self.assertEqual(code, 0, out)
        self.assertIn("ОДНОЗНАЧЕН", out)

    def test_a_twin_exits_one_and_names_it(self):
        tmp = Path(tempfile.mkdtemp(prefix="order1220_cli_")) / "card.md"
        tmp.write_text(AFTER, encoding="utf-8")
        code, out = self._run("--card", str(tmp))
        self.assertEqual(code, 1, out)
        self.assertIn("G1175", out)

    def test_an_unreadable_card_exits_two(self):
        code, out = self._run("--card", "/нет/такого/пути/1220.md")
        self.assertEqual(code, 2, out)
        self.assertIn("НЕ ИЗМЕРЕНО", out)

    def test_the_scope_is_an_input_and_the_choice_is_printed(self):
        """Урок ADR-1219: охват константой = вопрос, который нельзя задать."""
        code, out = self._run("--card", str(CENSUS))  # не тетрадь — заказов нет
        self.assertEqual(code, 2, out)
        self.assertIn("названы входом --card", out)

    def test_json_carries_every_axis(self):
        tmp = Path(tempfile.mkdtemp(prefix="order1220_cli_")) / "card.md"
        tmp.write_text(AFTER, encoding="utf-8")
        r = subprocess.run(["python3", str(CENSUS), "--card", str(tmp),
                            "--json"], capture_output=True, text=True,
                           timeout=120, cwd=str(_ROOT))
        doc = json.loads(r.stdout)
        card = doc["cards"][0]
        for key in ("headings", "numbers", "ambiguous", "duplicated",
                    "unmeasured"):
            self.assertIn(key, card)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()


class TheDoorReadsBytesThroughTheOneDoor(unittest.TestCase):
    """ADR-774: своё чтение с диска вернуло бы предмет пина на новом месте."""

    def test_only_read_delivery_bytes_touches_the_disk(self):
        import ast
        src = (_ROOT / "push_to_github.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        target = None
        for node in ast.walk(tree):
            if (isinstance(node, ast.FunctionDef)
                    and node.name == "enforce_delivery_order_heading_unique"):
                target = node
        self.assertIsNotNone(target, "двери в пушере НЕТ")
        opened = []
        for node in ast.walk(target):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or \
                getattr(node.func, "attr", None)
            if name in ("open", "read_bytes", "read_text"):
                opened.append(name)
        self.assertEqual(opened, [],
                         f"дверь читает диск мимо `read_delivery_bytes`: "
                         f"{opened}")
        called = {getattr(n.func, "id", None) for n in ast.walk(target)
                  if isinstance(n, ast.Call)}
        self.assertIn("read_delivery_bytes", called,
                      "единственная дверь к байтам не зовётся вовсе")


class TheDoorNeverReadsARefByName(unittest.TestCase):
    """Класс ADR-1112 внутри самой меры: первая редакция покраснела на авторе.

    Живой тринадцатый гейт доложил о НОВОЙ двери: «доставка ДОБАВЛЯЕТ 2
    зов(а), читающих `origin/main` без доказанной свежести» — `rev-parse` и
    `cat-file` по ИМЕНИ ссылки. Обход узаконил бы класс внутри меры, поэтому
    вершина теперь спрашивается у СЕРВЕРА, а читается НЕИЗМЕНЯЕМЫЙ sha.
    """

    def test_card_on_origin_takes_a_sha_and_names_no_ref(self):
        """Мерится КОД, а не докстринг: в докстринге ссылка НАЗВАНА нарочно.

        Спроси «есть ли строка `origin/` в исходнике» — и тест краснел бы от
        объяснения, зачем ссылку не читают. Это ровно «мерка по подстроке»,
        от которой здесь и уходим.
        """
        import ast
        import inspect
        p = pusher()
        fn = ast.parse(inspect.getsource(p.card_on_origin)).body[0]
        body = list(fn.body)
        if (body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            body = body[1:]              # докстринг — объяснение, а не код
        code = "\n".join(ast.unparse(n) for n in body)
        for bad in ("origin/", "rev-parse", "fetch", "for-each-ref"):
            self.assertNotIn(bad, code,
                             f"дверь снова трогает `{bad}` — это ровно класс "
                             f"ADR-1112, и обход его бы узаконил")
        self.assertIn("sha", inspect.signature(p.card_on_origin).parameters,
                      "вершина обязана ПРИХОДИТЬ готовой, а не добываться тут")

    def test_the_gate_asks_the_server_for_the_tip(self):
        import ast
        import inspect
        p = pusher()
        tree = ast.parse(inspect.getsource(
            p.enforce_delivery_order_heading_unique))
        called = {getattr(n.func, "id", None) for n in ast.walk(tree)
                  if isinstance(n, ast.Call)}
        self.assertIn("origin_tip_sha", called,
                      "вершину обязан спросить СЕРВЕР (`ls-remote`)")


class TheAcceptanceProbeIsItsOwnMeasure(unittest.TestCase):
    """Проба приёмки обязана отличать «не измерено» от «удовлетворено»."""

    def setUp(self):
        import sys
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        self.name = "delivery_door_refuses_order_heading_twin"

    def test_the_probe_is_registered(self):
        self.assertIn(self.name, self.ca.PROBES)

    def test_a_tree_without_the_prober_is_unmeasured(self):
        """Нет прибора ⇒ `unmeasured` с причиной, и НИКОГДА `satisfied`."""
        empty = tempfile.mkdtemp(prefix="probe1220_empty_")
        state, why = self.ca.PROBES[self.name](None, repo_root=empty)
        self.assertEqual(state, self.ca.UNMEASURED)
        self.assertIn("не найден", why)

    def test_the_probe_names_the_number_from_the_measurement(self):
        """ADR-333: номер берётся ИЗ ЗАМЕРА, а не литералом в прозе."""
        import inspect
        src = inspect.getsource(
            self.ca._probe_delivery_door_refuses_order_heading_twin)
        self.assertIn('twins_after[0]["number"]', src,
                      "номер обязан приходить из вердикта прибора")
