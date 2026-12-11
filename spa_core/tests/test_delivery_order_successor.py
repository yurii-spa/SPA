# -*- coding: utf-8 -*-
"""Семнадцатая дверь доставки (ADR-1243) — ЦЕПЬ ПРЕЕМНИКОВ ТЕТРАДИ.

Авария, которую воспроизводит батарея (10.12, цикл #1404 → найдено #1406,
записано в заказ G1194 п. 3): мёртвая сессия сняла тело заказа в архив и НЕ
НАПИСАЛА замену. Заглушка ``G1193`` объявляла «Живой заказ — G1194 ниже»,
``grep "^### Заказ G1194"`` давал **0**, и карточка приказа уехала на
``origin`` БЕЗ ЕДИНОГО живого заказа. Прибор ADR-1220 вышел тогда кодом **0**
и был ПРАВ — он судит КРАТНОСТЬ и ТЕЛО, а не СУЩЕСТВОВАНИЕ адресата ссылки;
`guard_card_section_loss` молчал тоже верно: раздел не исчез, у него сменился
АДРЕС.

Сцены — настоящие формулировки живой тетради (замер 11.12 на ``origin/main``
``f9ea21f3e``: шесть висячих ссылок, 45 целых, 43 заглушки без притязания), а
не выдуманные.

Времени в тестах нет; номеров процессов нет; имя ветки одноразовой сцены
объявлено входом (``git init -b main``) — три двери хоста закрыты
(`.claude/rules/deployment.md`). Живое дерево не трогается: сцены живут в
одноразовом каталоге.
"""
import ast
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
PUSHER = _ROOT / "push_to_github.py"
BATCH = _ROOT / "push_to_github_batch.py"
CENSUS = _ROOT / "scripts" / "order_successor_reference_census.py"

#: Карточка сцены — ТЕТРАДЬ: именно её читает следующий цикл.
CARD_REL = "nimbalyst-local/tracker/inbox-scene-1243.md"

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


def pusher():
    return _load(PUSHER, "_pusher_1243")


LIVE_1194 = "### Заказ G1194 (следующему циклу)\n\n1. Мерить приборами.\n"

#: Сторона «ДО»: заглушка называет G1194, и G1194 ЕСТЬ живым заказом.
BEFORE = (
    "---\nstatus: in-progress\n---\n\n"
    "# TASK — Portfolio CIO (сцена ADR-1243)\n\n"
    "### Заказ G1193 — В АРХИВЕ\n\n"
    "Тело снято ПОБАЙТОВО в архив. Живой заказ — G1194 ниже.\n\n"
    + LIVE_1194
)

#: Сторона «ПОСЛЕ» — дословно то, что уехало 10.12: тело G1194 в архиве,
#: замены НЕТ. Обе беды сразу: ссылка висит И тетрадь осиротела.
AFTER = (
    "---\nstatus: in-progress\n---\n\n"
    "# TASK — Portfolio CIO (сцена ADR-1243)\n\n"
    "### Заказ G1193 — В АРХИВЕ\n\n"
    "Тело снято ПОБАЙТОВО в архив. Живой заказ — G1194 ниже.\n"
)

#: Починка: преемник написан.
FIXED = BEFORE

#: Сцена ТОЛЬКО с обрывом: живой заказ ЕСТЬ, а заглушка врёт. Нужна затем,
#: чтобы отказ приходил по ПЕРВОЙ оси и ось сиротства не подменяла собой
#: убийцу (урок #1411: «убита НЕ ТЕМ» есть дефект мерки, а не кода).
DANGLING_ONLY = (
    "---\nstatus: in-progress\n---\n\n"
    "# TASK — Portfolio CIO (сцена ADR-1243)\n\n"
    "### Заказ G1193 — В АРХИВЕ\n\n"
    "Тело снято ПОБАЙТОВО в архив. Живой заказ — G1194 ниже.\n\n"
    "### Заказ G1195 (следующему циклу)\n\n1. Мерить приборами.\n"
)

#: Штатная работа цикла: G1194 ушёл в заглушку, написан G1195.
NEXT_CYCLE = (
    "---\nstatus: in-progress\n---\n\n"
    "# TASK — Portfolio CIO (сцена ADR-1243)\n\n"
    "### Заказ G1193 — В АРХИВЕ\n\n"
    "Тело снято ПОБАЙТОВО в архив. Живой заказ — G1194 ниже.\n\n"
    "### Заказ G1194 — В АРХИВЕ\n\n"
    "Тело снято ПОБАЙТОВО в архив. Живой заказ — G1195 ниже.\n\n"
    "### Заказ G1195 (следующему циклу)\n\n1. Мерить приборами.\n"
)


class TheSceneIsRealBeforeAnythingIsJudged(unittest.TestCase):
    """Предпосылка батареи ИЗМЕРЕНА прибором, а не объявлена прозой."""

    def setUp(self):
        self.m = _load(CENSUS, "_census_for_scene_1243")
        self.door, why = self.m._order_door(CENSUS.parent)
        self.assertIsNotNone(self.door, why)

    def _v(self, text):
        return self.m.verdict(text, source="<сцена>", door=self.door)

    def test_the_before_side_is_whole(self):
        v = self._v(BEFORE)
        self.assertEqual(v["dangling"], [])
        self.assertFalse(v["orphaned"])

    def test_the_after_side_carries_both_harms(self):
        v = self._v(AFTER)
        self.assertEqual([(r["number"], r["missing"]) for r in v["dangling"]],
                         [("G1193", ["G1194"])])
        self.assertTrue(v["orphaned"])

    def test_the_normal_next_cycle_is_not_a_finding(self):
        """Иначе дверь краснела бы на ВЕРНОЙ работе каждого цикла."""
        v = self._v(NEXT_CYCLE)
        self.assertEqual(v["dangling"], [])
        self.assertFalse(v["orphaned"])


class _Scene:
    """Одноразовая сцена: remote несёт сторону «ДО», дерево — доставку."""

    def __init__(self, before_text, rel: str = CARD_REL):
        self.dir = Path(tempfile.mkdtemp(prefix="scene1243_"))
        self.remote = self.dir / "remote.git"
        self.work = self.dir / "work"
        subprocess.run(["git", "init", "--bare", "-b", SCENE_BRANCH,
                        str(self.remote)], check=True, capture_output=True)
        subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(self.work)],
                       check=True, capture_output=True)
        self.card = self.work / rel
        self.card.parent.mkdir(parents=True, exist_ok=True)
        if before_text is not None:
            self.card.write_text(before_text, encoding="utf-8")
        else:
            #: Сцена «карточка НОВАЯ»: на origin её НЕТ, но коммит нужен.
            (self.work / "README.md").write_text("сцена\n", encoding="utf-8")
        self._git("config", "user.email", "scene@spa")
        self._git("config", "user.name", "scene")
        self._git("add", "-A")
        self._git("commit", "-m", "сцена: тетрадь ДО доставки")
        self._git("remote", "add", "origin", str(self.remote))
        self._git("push", "-u", "origin", SCENE_BRANCH)

    def _git(self, *args):
        return subprocess.run(["git", "-C", str(self.work), *args], check=True,
                              capture_output=True)

    def deliver(self, text):
        self.card.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            self.card.write_bytes(text)
        else:
            self.card.write_text(text, encoding="utf-8")
        return str(self.card)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TheDoorIsDifferential(unittest.TestCase):
    """Отказ только на РОСТЕ: шесть давних обрывов чужую починку не запирают."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, path, **kw):
        return self.p.enforce_delivery_order_successor_exists(
            [path], runner_file=str(PUSHER), branch=SCENE_BRANCH, **kw)

    def test_growth_is_refused_and_names_stub_successor_and_line(self):
        """Имя обязано стоять В ГОЛОВЕ отказа, и сцена НЕ осиротевшая.

        Два дефекта МОЕЙ ЖЕ пробы, найденные мутациями (замер #1411):
        (а) `assertIn("G1193", msg)` по ВСЕМУ тексту — тавтология: отказ сам
        РАССКАЗЫВАЕТ про аварию 10.12 и называет в прозе и G1193, и G1194,
        поэтому подстрока находилась всегда; (б) сцена `AFTER` осиротевшая,
        и отказ приходил по ВТОРОЙ оси — мутация «всё объявить давним долгом»
        (M15) пережила бы пробу, убитая СОСЕДНЕЙ осью.
        """
        scene = _Scene(BEFORE)
        try:
            with self.assertRaises(
                    self.p.DeliveryGrowsDanglingSuccessors) as cm:
                self._call(scene.deliver(DANGLING_ONLY))
            head = str(cm.exception).split("\n")[0]
            self.assertIn("G1193", head, f"голова отказа: {head}")
            self.assertIn("G1194", head, f"голова отказа: {head}")
            self.assertIn("--allow-dangling-successor", str(cm.exception))
        finally:
            scene.close()

    def test_a_preexisting_dangling_claim_is_named_and_does_not_block(self):
        scene = _Scene(AFTER)
        try:
            verdicts = self._call(scene.deliver(
                AFTER + "\nДописана строка, обрыв НЕ мой.\n"))
            states = {v["state"] for v in verdicts}
            self.assertIn("debt", states)
            self.assertNotIn("grown", states)
            self.assertIn("не этой доставки",
                          self.p.delivery_order_successor_summary())
        finally:
            scene.close()

    def test_a_fix_passes_and_is_named_clean(self):
        scene = _Scene(AFTER)
        try:
            verdicts = self._call(scene.deliver(FIXED))
            self.assertEqual([v["state"] for v in verdicts], ["clean"])
            self.assertIn("цела",
                          self.p.delivery_order_successor_summary())
        finally:
            scene.close()

    def test_the_normal_next_cycle_passes(self):
        scene = _Scene(BEFORE)
        try:
            self.assertEqual(
                [v["state"] for v in self._call(scene.deliver(NEXT_CYCLE))],
                ["clean"])
        finally:
            scene.close()

    def test_a_brand_new_card_with_a_dangling_claim_is_growth(self):
        """Сторона «до» ПУСТА — это ЗАМЕР, а не «не измерено» (ADR-1220 п. 6)."""
        scene = _Scene(None)
        try:
            with self.assertRaises(self.p.DeliveryGrowsDanglingSuccessors):
                self._call(scene.deliver(AFTER))
        finally:
            scene.close()

    def test_the_same_stub_lying_about_a_DIFFERENT_successor_is_growth(self):
        """Тождество несёт личность ОБОИХ концов, а не только заглушки.

        Без этой сцены мутация «считать тождеством ОДИН номер заглушки»
        выжила бы: «G1193 перестала врать про G1194, зато соврала про G1200»
        читалось бы как давний долг, то есть доставка пронесла бы НОВЫЙ
        оборванный указатель под видом чужого.
        """
        scene = _Scene(AFTER)
        try:
            other = AFTER.replace("Живой заказ — G1194 ниже.",
                                  "Живой заказ — G1200 ниже.")
            self.assertNotEqual(other, AFTER, "сцена не изменила преемника")
            with self.assertRaises(
                    self.p.DeliveryGrowsDanglingSuccessors) as cm:
                self._call(scene.deliver(other))
            self.assertIn("G1200", str(cm.exception))
        finally:
            scene.close()

    def test_a_moved_claim_at_the_same_pair_is_not_growth(self):
        """Тождество — ПАРА, а не НОМЕР СТРОКИ: тетрадь переезжает всегда."""
        scene = _Scene(AFTER)
        try:
            moved = ("---\nstatus: in-progress\n---\n\n"
                     "# TASK (сцена ADR-1243)\n\n"
                     "## Новый большой раздел\n\nМного новых строк.\n\n"
                     "ещё строка\n\nещё строка\n\n" + AFTER.split("\n\n", 2)[2])
            verdicts = self._call(scene.deliver(moved))
            self.assertNotIn("grown", {v["state"] for v in verdicts})
        finally:
            scene.close()


class TheOrphanAxisIsRefusedOnlyWhenGrown(unittest.TestCase):
    """Вторая ось двери, и она есть сам вред 10.12."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, path, **kw):
        return self.p.enforce_delivery_order_successor_exists(
            [path], runner_file=str(PUSHER), branch=SCENE_BRANCH, **kw)

    def test_orphaning_the_notebook_is_refused_even_without_a_claim(self):
        """Заглушка никого не называет — обрыва НЕТ, а живого заказа нет тоже."""
        orphan = ("---\nstatus: in-progress\n---\n\n"
                  "# TASK (сцена ADR-1243)\n\n"
                  "### Заказ G1194 — В АРХИВЕ\n\n"
                  "Перенесён ПОБАЙТОВО в архив.\n")
        scene = _Scene(BEFORE)
        try:
            with self.assertRaises(
                    self.p.DeliveryGrowsDanglingSuccessors) as cm:
                self._call(scene.deliver(orphan))
            self.assertIn("БЕЗ ЕДИНОГО живого заказа", str(cm.exception))
        finally:
            scene.close()

    def test_a_notebook_already_orphaned_on_origin_does_not_block(self):
        orphan = ("# TASK (сцена ADR-1243)\n\n"
                  "### Заказ G1194 — В АРХИВЕ\n\nПеренесён ПОБАЙТОВО.\n")
        scene = _Scene(orphan)
        try:
            verdicts = self._call(scene.deliver(orphan + "\nстрока.\n"))
            self.assertIn("debt_orphaned", {v["state"] for v in verdicts})
            self.assertNotIn("orphaned", {v["state"] for v in verdicts})
        finally:
            scene.close()


class TheSubjectIsChosenByBytesNotByName(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, path, **kw):
        return self.p.enforce_delivery_order_successor_exists(
            [path], runner_file=str(PUSHER), branch=SCENE_BRANCH, **kw)

    def test_a_tracker_card_without_orders_is_not_the_subject(self):
        """«Заказов не несёт» — СВОЙ исход, а не «цепь цела»."""
        plain = "# Обычная карточка\n\nникаких заказов.\n"
        scene = _Scene(plain, rel="nimbalyst-local/tracker/inbox-plain.md")
        try:
            verdicts = self._call(scene.deliver(plain + "\nправка.\n"))
            self.assertEqual([v["state"] for v in verdicts], ["no_orders"])
            self.assertIn("судить нечего",
                          self.p.delivery_order_successor_summary())
        finally:
            scene.close()

    def test_a_file_outside_the_tracker_is_not_the_subject(self):
        scene = _Scene(BEFORE, rel="docs/journal/2026-W99-scene-1243.md")
        try:
            verdicts = self._call(scene.deliver(AFTER))
            self.assertEqual(verdicts, [])
            self.assertIn("карточек трекера в наборе нет",
                          self.p.delivery_order_successor_summary())
        finally:
            scene.close()

    def test_the_generated_board_is_not_the_subject(self):
        scene = _Scene(BEFORE, rel="nimbalyst-local/tracker/_BOARD.md")
        try:
            self.assertEqual(self._call(scene.deliver(AFTER)), [])
        finally:
            scene.close()


class AbsentObservationIsItsOwnOutcome(unittest.TestCase):
    """Инв. #17: «не измерено» доставку НЕ держит и «чисто» не значит."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, path, runner, **kw):
        return self.p.enforce_delivery_order_successor_exists(
            [path], runner_file=runner, branch=SCENE_BRANCH, **kw)

    def test_a_missing_census_is_unmeasured_with_a_reason(self):
        tmp = Path(tempfile.mkdtemp(prefix="succgate1243_"))
        scene = _Scene(BEFORE)
        try:
            shutil.copy2(PUSHER, tmp / PUSHER.name)      # прибора НЕ копируем
            verdicts = self._call(scene.deliver(AFTER), str(tmp / PUSHER.name))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("НЕ ИЗМЕРЕНА", verdicts[0]["reason"])
        finally:
            scene.close()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_census_without_the_parse_names_is_unmeasured(self):
        tmp = Path(tempfile.mkdtemp(prefix="succgate1243b_"))
        scene = _Scene(BEFORE)
        try:
            shutil.copy2(PUSHER, tmp / PUSHER.name)
            (tmp / "scripts").mkdir()
            (tmp / "scripts" / CENSUS.name).write_text("# пусто\n",
                                                       encoding="utf-8")
            verdicts = self._call(scene.deliver(AFTER), str(tmp / PUSHER.name))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("verdict", verdicts[0]["reason"])
        finally:
            scene.close()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_undecodable_delivered_bytes_are_unmeasured_not_clean(self):
        scene = _Scene(BEFORE)
        try:
            verdicts = self._call(
                scene.deliver("### Заказ G1193 — В АРХИВЕ\n".encode("utf-8")
                              + b"\xff\xfe\x00"), str(PUSHER))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("не декодируются", verdicts[0]["reason"])
        finally:
            scene.close()

    def test_a_tree_without_git_is_unmeasured_not_growth(self):
        tmp = Path(tempfile.mkdtemp(prefix="succgate1243c_"))
        try:
            card = tmp / CARD_REL
            card.parent.mkdir(parents=True, exist_ok=True)
            card.write_text(AFTER, encoding="utf-8")
            verdicts = self._call(str(card), str(PUSHER))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_repo_without_the_origin_ref_is_unmeasured_not_growth(self):
        tmp = Path(tempfile.mkdtemp(prefix="succgate1243d_"))
        try:
            work = tmp / "work"
            subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(work)],
                           check=True, capture_output=True)
            card = work / CARD_REL
            card.parent.mkdir(parents=True, exist_ok=True)
            card.write_text(AFTER, encoding="utf-8")
            subprocess.run(["git", "-C", str(work), "add", "-A"], check=True,
                           capture_output=True)
            verdicts = self._call(str(card), str(PUSHER))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("НЕ ИЗМЕРЕНО",
                          self.p.delivery_order_successor_summary())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_summary_tells_apart_never_called_from_nothing_to_judge(self):
        self.p._SUCCESSOR_VERDICTS.clear()
        self.p._SUCCESSOR_GATE["called"] = False
        self.assertIn("не зван НИ РАЗУ",
                      self.p.delivery_order_successor_summary())
        self.p._SUCCESSOR_GATE["called"] = True
        self.assertIn("в наборе нет",
                      self.p.delivery_order_successor_summary())


class TheOverrideIsNamedAndDoesNotBlock(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def test_the_override_names_itself(self):
        scene = _Scene(BEFORE)
        try:
            verdicts = self.p.enforce_delivery_order_successor_exists(
                [scene.deliver(AFTER)], allow=True, runner_file=str(PUSHER),
                branch=SCENE_BRANCH)
            self.assertIn("grown", {v["state"] for v in verdicts})
        finally:
            scene.close()


class OneImplementationTwoDoors(unittest.TestCase):

    def test_the_batch_cli_imports_the_same_object(self):
        """Вопрос «та же ли реализация» отвечает ТОЛЬКО `is` (урок #1385)."""
        b = _load(BATCH, "_batch_1243")
        #: `is` против ТОГО ЖЕ объекта канона, который ввёз сам batch-CLI:
        #: два независимых ввоза одного файла дают РАЗНЫЕ объекты, и сверка с
        #: нашей копией краснела бы на ВЕРНОМ коде. Сверка ИМЁН тоже не мера —
        #: мутант со своей `def` того же имени её пережил бы.
        self.assertIs(b.enforce_delivery_order_successor_exists,
                      b._root_push.enforce_delivery_order_successor_exists)
        self.assertIs(b.DeliveryGrowsDanglingSuccessors,
                      b._root_push.DeliveryGrowsDanglingSuccessors)
        self.assertEqual(b.DANGLING_SUCCESSOR_EXIT,
                         b._root_push.DANGLING_SUCCESSOR_EXIT)
        src = BATCH.read_text(encoding="utf-8")
        own = [n.name for n in ast.walk(ast.parse(src))
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == "enforce_delivery_order_successor_exists"]
        self.assertEqual(own, [], "у batch-CLI своей реализации быть не может")
        self.assertIn("_root_push.enforce_delivery_order_successor_exists",
                      src, "batch-CLI обязан ВВЕЗТИ дверь канона")

    def test_the_exit_code_is_its_own(self):
        p = pusher()
        self.assertEqual(p.DANGLING_SUCCESSOR_EXIT, 24)
        others = {name: getattr(p, name) for name in dir(p)
                  if name.endswith("_EXIT")
                  and name != "DANGLING_SUCCESSOR_EXIT"
                  and isinstance(getattr(p, name), int)}
        self.assertNotIn(24, others.values(),
                         f"код 24 занят ещё кем-то: {others}")

    def test_every_name_the_new_gate_mentions_resolves(self):
        """`except <Имя>`, которого нет, даёт код 1 ВМЕСТО кода двери (#1217)."""
        for path, name in ((PUSHER, "_names_pusher_1243"),
                           (BATCH, "_names_batch_1243")):
            mod = _load(path, name)
            tree = ast.parse(path.read_text(encoding="utf-8"))
            wanted = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler) and node.type:
                    for sub in ast.walk(node.type):
                        if isinstance(sub, ast.Name):
                            wanted.add(sub.id)
                if isinstance(node, ast.Call):
                    for sub in ast.walk(node):
                        if isinstance(sub, ast.Name) and \
                                sub.id.endswith("_EXIT"):
                            wanted.add(sub.id)
            #: Встроенные имена РАЗРЕШАЮТСЯ — считать их пропавшими значило бы
            #: завести дефект У МЕРКИ (урок #1217).
            missing = sorted(n for n in wanted
                             if not hasattr(mod, n)
                             and not hasattr(__builtins__, n)
                             if not isinstance(__builtins__, dict)
                             or n not in __builtins__)
            self.assertEqual(missing, [],
                             f"{path.name}: имена не разрешаются: {missing}")

    def test_both_doors_wire_the_gate_into_their_main(self):
        for path in (PUSHER, BATCH):
            src = path.read_text(encoding="utf-8")
            self.assertIn("enforce_delivery_order_successor_exists(", src,
                          f"{path.name}: гейт не зван")
            self.assertIn("sys.exit(DANGLING_SUCCESSOR_EXIT)", src,
                          f"{path.name}: отказ не ведёт к своему коду")
            self.assertIn("DeliveryGrowsDanglingSuccessors", src)
            self.assertIn("--allow-dangling-successor", src,
                          f"{path.name}: осознанного обхода нет")


class TheGateHasNoOwnCopyOfTheParseAndDoesNotTouchGit(unittest.TestCase):
    """Своя копия разбора = гейт пускает ровно то, из-за чего понадобился."""

    def test_the_verdict_goes_through_the_imported_door_by_ast(self):
        fn = next(n for n in ast.walk(ast.parse(
            PUSHER.read_text(encoding="utf-8")))
            if isinstance(n, ast.FunctionDef)
            and n.name == "_successor_verdict")
        calls = {ast.unparse(n.func) for n in ast.walk(fn)
                 if isinstance(n, ast.Call)}
        self.assertIn("mod.verdict", calls,
                      "разбор обязан идти ЧЕРЕЗ ввезённую дверь")
        self.assertIn("mod._order_door", calls,
                      "дверь заголовков прибор добывает САМ, гейт её не "
                      "выдумывает")

    def test_the_pusher_declares_no_order_heading_pattern_of_its_own(self):
        """Мерка подстрокой краснела бы НА СЕБЕ — поэтому AST (урок #1406б)."""
        mod = _load(CENSUS, "_census_literals_1243")
        literals = {n.value for n in ast.walk(ast.parse(
            PUSHER.read_text(encoding="utf-8")))
            if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertNotIn(mod.ANY_ORDER_RE.pattern, literals,
                         "форма заголовка заказа объявлена ВТОРОЙ раз в "
                         "пушере — у прибора разбора копия")
        self.assertNotIn(mod.SENTENCE_RE.pattern, literals,
                         "граница предложения объявлена ВТОРОЙ раз в пушере")

    def test_the_gate_asks_the_server_and_never_walks_git_itself(self):
        """`git fetch` сдвинул бы ссылку, на которую опираются соседние гейты."""
        fn = next(n for n in ast.walk(ast.parse(
            PUSHER.read_text(encoding="utf-8")))
            if isinstance(n, ast.FunctionDef)
            and n.name == "enforce_delivery_order_successor_exists")
        calls = {ast.unparse(n.func) for n in ast.walk(fn)
                 if isinstance(n, ast.Call)}
        self.assertIn("origin_tip_sha", calls,
                      "вершина обязана спрашиваться У СЕРВЕРА")
        self.assertIn("card_on_origin", calls,
                      "сторона «до» читается НЕИЗМЕНЯЕМЫМ sha")
        self.assertIn("read_delivery_bytes", calls,
                      "байты берутся ЕДИНСТВЕННОЙ дверью (ADR-774)")
        for forbidden in ("subprocess.run", "_git_bytes"):
            self.assertNotIn(forbidden, calls,
                             f"гейт ходит к git САМ ({forbidden}) — вопрос "
                             f"«ходит ли он сам» разрешим, и ответ обязан "
                             f"быть «нет»")


if __name__ == "__main__":
    unittest.main()
