# -*- coding: utf-8 -*-
"""Шестнадцатая дверь доставки (ADR-1239) — ЗАГЛУШКА В ПОЗИЦИИ ДОКАЗАТЕЛЬСТВА.

Авария, которую воспроизводит батарея (10.12, циклы #1404/#1405 → найдено
#1406, ADR-1238): `docs/journal/2026-W50.md` объявлял строкой «**Мутационный
прогон #1405 — полный лог**», открывал блок, и в блоке стояла ОДИНОКАЯ
строка-заглушка ``MUTLOG_PLACEHOLDER`` — сессия умерла, не дописав её. На этом
логе стояла ВСЯ приёмка ADR-1237, а дерево `c1405mut2` держало МУТАНТА.

**Байты аварии на `origin/main` НЕ ПОПАДАЛИ НИ РАЗУ, и это ЗАМЕР цикла #1407:**
ни одна из 25 вершин, трогавших журнал, строки-заглушки не несёт. Поэтому
«настоящей пары из истории», как у пробы ADR-1220, у класса не существует —
сцены собираются из настоящего ТОКЕНА аварии, объявленного в ЕДИНСТВЕННОЙ
двери разбора (`_evidence_placeholder.INCIDENT_TOKEN`), и это НАЗВАНО, а не
умолчано.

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
DOOR = _ROOT / "spa_core" / "tests" / "_evidence_placeholder.py"

#: Страница сцены — ЖУРНАЛ: именно его читает человек как доказательство.
PAGE_REL = "docs/journal/2026-W99-scene-1239.md"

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
    return _load(PUSHER, "_pusher_1239")


def door():
    return _load(DOOR, "_evph_1239")


#: Токен берётся У ДВЕРИ, а не литералом батареи (ADR-333): разойдись перечень
#: признаков с дверью — батарея зеленела бы на токене, которого дверь не судит.
TOKEN = door().INCIDENT_TOKEN

#: Проза, которая НАЗЫВАЕТ блок полным, — та самая, что стояла 10.12.
CLAIM = "**Мутационный прогон #1405 — полный лог**"

BEFORE = (
    "# Журнал — сцена ADR-1239\n\n"
    "## Цикл #1405\n\n"
    "Работа описана, улика ниже.\n\n"
    f"{CLAIM}\n\n"
    "```\n"
    "применено 17 / убито 17 / выжило 0\n"
    "```\n"
)

#: Сторона ПОСЛЕ: тот же блок, но вместо лога — ОДИНОКАЯ строка-заглушка.
AFTER = BEFORE.replace("применено 17 / убито 17 / выжило 0", TOKEN)


class TheSceneIsRealBeforeAnythingIsJudged(unittest.TestCase):
    """Предпосылка батареи ИЗМЕРЕНА, а не объявлена."""

    def setUp(self):
        self.d = door()

    def test_the_before_side_carries_no_placeholder(self):
        self.assertEqual(
            [l for l in BEFORE.split("\n") if self.d.is_placeholder_line(l)],
            [], "иначе сцена изображала бы не РОСТ")

    def test_the_after_side_carries_exactly_one(self):
        self.assertEqual(
            [l.strip() for l in AFTER.split("\n")
             if self.d.is_placeholder_line(l)], [TOKEN])

    def test_the_two_sides_have_the_same_number_of_lines(self):
        """Ось «страница выросла» на этой паре МОЛЧИТ — как счёт `5 = 5`."""
        self.assertEqual(len(BEFORE.split("\n")), len(AFTER.split("\n")))

    def test_the_prose_still_calls_the_block_complete(self):
        """Вред не в пустоте, а в том, что заглушка ОТВЕЧАЕТ."""
        self.assertIn(CLAIM, AFTER)

    def test_the_incident_bytes_were_never_on_origin(self):
        """ЗАМЕР #1407: пары из истории у класса НЕТ, и сцена её не выдумывает.

        Спрашивается ТО ДЕРЕВО, в котором идёт прогон, и усечённый клон здесь
        не ослабляет утверждение: в нём вершин МЕНЬШЕ, то есть «ни одна не
        несёт» остаётся верным. Нечитаемая история ⇒ громкий skip-отказ не
        нужен: вопрос задаётся вершине `origin/main`, и её отсутствие само
        есть НАЗВАННАЯ причина.
        """
        r = subprocess.run(
            ["git", "-C", str(_ROOT), "cat-file", "blob",
             f"origin/{SCENE_BRANCH}:docs/journal/2026-W50.md"],
            capture_output=True, timeout=60)
        if r.returncode != 0 or not r.stdout:
            self.skipTest("вершины origin/main в этом дереве нет — "
                          "утверждение об истории НЕ ИЗМЕРЕНО")
        text = r.stdout.decode("utf-8", "replace")
        d = door()
        self.assertEqual([l for l in text.split("\n")
                          if d.is_placeholder_line(l)], [],
                         "вершина origin несёт заглушку — тогда у класса ЕСТЬ "
                         "настоящая пара, и сцену надо брать из неё")


class _Scene:
    """Одноразовая сцена: remote несёт сторону «ДО», дерево — доставку."""

    def __init__(self, before_text: str):
        self.dir = Path(tempfile.mkdtemp(prefix="scene1239_"))
        self.remote = self.dir / "remote.git"
        self.work = self.dir / "work"
        subprocess.run(["git", "init", "--bare", "-b", SCENE_BRANCH,
                        str(self.remote)], check=True, capture_output=True)
        subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(self.work)],
                       check=True, capture_output=True)
        self.page = self.work / PAGE_REL
        self.page.parent.mkdir(parents=True, exist_ok=True)
        self.page.write_text(before_text, encoding="utf-8")
        self._git("config", "user.email", "scene@spa")
        self._git("config", "user.name", "scene")
        self._git("add", "-A")
        self._git("commit", "-m", "сцена: журнал ДО доставки")
        self._git("remote", "add", "origin", str(self.remote))
        self._git("push", "-u", "origin", SCENE_BRANCH)

    def _git(self, *args):
        return subprocess.run(["git", "-C", str(self.work), *args], check=True,
                              capture_output=True)

    def deliver(self, text):
        if isinstance(text, bytes):
            self.page.write_bytes(text)
        else:
            self.page.write_text(text, encoding="utf-8")
        return str(self.page)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TheDoorIsDifferential(unittest.TestCase):
    """Отказ только на РОСТЕ: давняя заглушка чужую починку не запирает."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def setUp(self):
        self.runner = str(PUSHER)

    def _call(self, path, **kw):
        return self.p.enforce_delivery_no_evidence_placeholder(
            [path], runner_file=self.runner, branch=SCENE_BRANCH, **kw)

    def test_growth_is_refused_and_names_token_file_and_line(self):
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            with self.assertRaises(
                    self.p.DeliveryGrowsEvidencePlaceholders) as ctx:
                self._call(path)
            text = str(ctx.exception)
            head = text.split("\n")[0]
            #: Токен обязан стоять в ГОЛОВЕ отказа, а не только в построчном
            #: перечне ниже: мутация, спрятавшая его в голове, ВЫЖИЛА при
            #: проверке «токен есть где-нибудь в тексте» — читатель видит
            #: первую строку, и «первый `<скрыто>`» ответом не является.
            self.assertIn(TOKEN, head,
                          "ГОЛОВА отказа обязана НАЗВАТЬ токен")
            self.assertIn(TOKEN, text, "отказ обязан НАЗВАТЬ токен")
            self.assertIn("2026-W99-scene-1239.md", text,
                          "отказ обязан НАЗВАТЬ файл")
            line = [i for i, l in enumerate(AFTER.split("\n"), 1)
                    if l.strip() == TOKEN][0]
            self.assertIn(f"строка {line}", text,
                          "отказ обязан НАЗВАТЬ строку — иначе чинить нечем")
            self.assertIn("×0 → ×1", text,
                          "отказ обязан назвать ОБЕ кратности")
            self.assertIn("--allow-evidence-placeholder", text)
        finally:
            scene.close()

    def test_a_preexisting_placeholder_is_named_and_does_not_block(self):
        """Иначе отказ пришёл бы на ВЕРНОМ состоянии (урок ADR-1073)."""
        scene = _Scene(AFTER)
        try:
            path = scene.deliver(AFTER + "\nдописанная строка.\n")
            v = self._call(path)
            self.assertEqual([r["state"] for r in v], ["debt"])
            self.assertEqual(v[0]["token"], TOKEN)
        finally:
            scene.close()

    def test_a_fix_passes_and_is_named_clean(self):
        """Починка (блок дописан настоящим логом) обязана проходить дверь."""
        scene = _Scene(AFTER)
        try:
            v = self._call(scene.deliver(BEFORE))
            self.assertEqual([r["state"] for r in v], ["clean"])
        finally:
            scene.close()

    def test_a_moved_placeholder_at_the_same_multiplicity_is_not_growth(self):
        """Мера по НОМЕРУ СТРОКИ назвала бы ростом обычный переезд текста."""
        scene = _Scene(AFTER)
        try:
            moved = "## Вставка сверху\n\nтекст.\n\n" + AFTER
            v = self._call(scene.deliver(moved))
            self.assertEqual([r["state"] for r in v], ["debt"],
                             "кратность та же — РОСТА нет")
        finally:
            scene.close()

    def test_a_second_placeholder_of_the_same_token_is_growth(self):
        """Мера МНОЖЕСТВОМ слепа к ВТОРОЙ заглушке (урок ADR-1222)."""
        scene = _Scene(AFTER)
        try:
            path = scene.deliver(AFTER + f"\n{CLAIM}\n\n```\n{TOKEN}\n```\n")
            with self.assertRaises(
                    self.p.DeliveryGrowsEvidencePlaceholders) as ctx:
                self._call(path)
            self.assertIn("×1 → ×2", str(ctx.exception))
        finally:
            scene.close()

    def test_a_brand_new_page_with_a_placeholder_is_growth(self):
        """Пути на origin НЕТ ⇒ сторона «до» ПУСТА, и это ЗАМЕР, не сбой."""
        scene = _Scene(BEFORE)
        try:
            fresh = scene.work / "docs" / "journal" / "2026-W99-fresh.md"
            fresh.write_text(AFTER, encoding="utf-8")
            with self.assertRaises(
                    self.p.DeliveryGrowsEvidencePlaceholders):
                self._call(str(fresh))
        finally:
            scene.close()

    def test_the_override_names_itself_and_does_not_block(self):
        scene = _Scene(BEFORE)
        try:
            v = self._call(scene.deliver(AFTER), allow=True)
            self.assertEqual([r["state"] for r in v], ["grown"],
                             "обход НАЗЫВАЕТ рост, а не прячет его")
        finally:
            scene.close()

    def test_a_page_without_placeholders_is_named_clean_not_silent(self):
        """«Судить нечего» и «судили, чисто» — РАЗНЫЕ исходы (инв. #17)."""
        scene = _Scene(BEFORE)
        try:
            v = self._call(scene.deliver(BEFORE + "\nещё абзац.\n"))
            self.assertEqual([r["state"] for r in v], ["clean"])
            self.assertIn("нет ни одной",
                          self.p.delivery_evidence_placeholder_summary())
        finally:
            scene.close()

    def test_a_non_md_file_is_not_the_subject(self):
        """Охват ОБЪЯВЛЕН `*.md`; население за ним НЕ ИЗМЕРЕНО, не пусто."""
        scene = _Scene(BEFORE)
        try:
            other = scene.work / "docs" / "journal" / "scene-1239.txt"
            other.write_text(AFTER, encoding="utf-8")
            self.assertEqual(self._call(str(other)), [])
            self.assertIn("судить нечего",
                          self.p.delivery_evidence_placeholder_summary())
        finally:
            scene.close()

    def test_the_prose_alone_is_not_the_subject(self):
        """Рассказ о классе краснить сторожа класса не вправе."""
        scene = _Scene(BEFORE)
        try:
            tale = BEFORE + (f"\nКласс ADR-1238: строка `{TOKEN}` в блоке "
                             f"улики есть заглушка.\n")
            v = self._call(scene.deliver(tale))
            self.assertEqual([r["state"] for r in v], ["clean"])
        finally:
            scene.close()


class UnmeasuredIsNamedAndNeverPassesAsClean(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def test_a_missing_parse_door_is_unmeasured_with_a_reason(self):
        """Дверь разбора не ввезена ⇒ `unmeasured`, и доставку это НЕ держит."""
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            v = self.p.enforce_delivery_no_evidence_placeholder(
                [path], runner_file=str(scene.work / "push_to_github.py"),
                branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["unmeasured"])
            self.assertIn("НЕ ИЗМЕРЕН", v[0]["reason"])
            self.assertIn("не ввезена", v[0]["reason"])
        finally:
            scene.close()

    def test_a_door_without_the_parse_function_is_unmeasured(self):
        scene = _Scene(BEFORE)
        try:
            fake = scene.work / "spa_core" / "tests"
            fake.mkdir(parents=True, exist_ok=True)
            (fake / "_evidence_placeholder.py").write_text(
                "MARKS = ()\n", encoding="utf-8")
            path = scene.deliver(AFTER)
            v = self.p.enforce_delivery_no_evidence_placeholder(
                [path], runner_file=str(scene.work / "push_to_github.py"),
                branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["unmeasured"])
            self.assertIn("is_placeholder_line", v[0]["reason"])
        finally:
            scene.close()

    def test_undecodable_delivered_bytes_are_unmeasured_not_clean(self):
        """`errors="replace"` дал бы разбор КАЛЕКИ и вердикт о нём."""
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER.encode("utf-8") + b"\xff\xfe\n")
            v = self.p.enforce_delivery_no_evidence_placeholder(
                [path], runner_file=str(PUSHER), branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["unmeasured"])
            self.assertIn("UTF-8", v[0]["reason"])
        finally:
            scene.close()

    def test_a_tree_without_git_is_unmeasured_not_growth(self):
        tmp = Path(tempfile.mkdtemp(prefix="nogit1239_"))
        try:
            page = tmp / "docs" / "journal" / "2026-W99-x.md"
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(AFTER, encoding="utf-8")
            v = self.p.enforce_delivery_no_evidence_placeholder(
                [str(page)], runner_file=str(PUSHER), branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["unmeasured"])
            #: ПРИЧИНА — часть исхода (инв. #17): «корня git не нашлось» и
            #: «путь вне дерева» — РАЗНЫЕ причины, и вторая послала бы
            #: читателя чинить не то.
            self.assertIn("корень рабочей копии git", v[0]["reason"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_repo_without_the_origin_ref_is_unmeasured_not_growth(self):
        tmp = Path(tempfile.mkdtemp(prefix="noref1239_"))
        try:
            subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(tmp)],
                           check=True, capture_output=True)
            page = tmp / "docs" / "journal" / "2026-W99-y.md"
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(AFTER, encoding="utf-8")
            v = self.p.enforce_delivery_no_evidence_placeholder(
                [str(page)], runner_file=str(PUSHER), branch=SCENE_BRANCH)
            self.assertEqual([r["state"] for r in v], ["unmeasured"])
            self.assertIn("ls-remote", v[0]["reason"],
                          "вершину спрашивают У СЕРВЕРА, и причина обязана "
                          "назвать именно эту дверь")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_summary_tells_apart_never_called_from_nothing_to_judge(self):
        fresh = pusher()
        self.assertIn("не зван НИ РАЗУ",
                      fresh.delivery_evidence_placeholder_summary())
        fresh.enforce_delivery_no_evidence_placeholder(
            ["/tmp/нет-такого-1239.py"], runner_file=str(PUSHER))
        self.assertIn("судить нечего",
                      fresh.delivery_evidence_placeholder_summary())


class OneImplementationTwoDoors(unittest.TestCase):

    def test_the_batch_cli_imports_the_same_object(self):
        """Вопрос «та же ли реализация» отвечает ТОЛЬКО `is` (урок #1385).

        Сверка `__qualname__` — сверка ИМЕНИ: мутант, заведший в batch-CLI
        свою `def` с тем же именем, её ПЕРЕЖИЛ бы.
        """
        b = _load(BATCH, "_batch_1239")
        #: `is` против ТОГО ЖЕ объекта канона, который ввёз сам batch-CLI.
        #: Сверять с НАШЕЙ копией пушера бессмысленно: два независимых ввоза
        #: одного файла дают два РАЗНЫХ объекта, и такая сверка краснела бы на
        #: верном коде. Сверка имён (`__name__`/`__module__`) тоже не мера:
        #: мутант со своей `def` того же имени её ПЕРЕЖИЛ бы (урок #1385).
        self.assertIs(b.enforce_delivery_no_evidence_placeholder,
                      b._root_push.enforce_delivery_no_evidence_placeholder)
        self.assertIs(b.DeliveryGrowsEvidencePlaceholders,
                      b._root_push.DeliveryGrowsEvidencePlaceholders)
        self.assertEqual(b.EVIDENCE_PLACEHOLDER_EXIT,
                         b._root_push.EVIDENCE_PLACEHOLDER_EXIT)
        src = BATCH.read_text(encoding="utf-8")
        tree = ast.parse(src)
        own = [n.name for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == "enforce_delivery_no_evidence_placeholder"]
        self.assertEqual(own, [], "у batch-CLI своей реализации быть не может")
        self.assertIn("_root_push.enforce_delivery_no_evidence_placeholder",
                      src, "batch-CLI обязан ВВЕЗТИ дверь канона")

    def test_the_exit_code_is_its_own(self):
        p = pusher()
        self.assertEqual(p.EVIDENCE_PLACEHOLDER_EXIT, 23)
        others = {name: getattr(p, name) for name in dir(p)
                  if name.endswith("_EXIT")
                  and name != "EVIDENCE_PLACEHOLDER_EXIT"
                  and isinstance(getattr(p, name), int)}
        self.assertNotIn(23, others.values(),
                         f"код 23 занят ещё кем-то: {others}")

    def test_every_name_the_new_gate_mentions_resolves(self):
        """`except <Имя>`, которого нет, даёт код 1 ВМЕСТО кода двери (#1217)."""
        builtins_ok = {"Exception", "RuntimeError", "OSError", "TypeError",
                       "ValueError", "UnicodeDecodeError"}
        for path, name in ((PUSHER, "_names_pusher_1239"),
                           (BATCH, "_names_batch_1239")):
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
                        if isinstance(sub, ast.Name) and sub.id.endswith(
                                "_EXIT"):
                            wanted.add(sub.id)
            missing = sorted(n for n in wanted
                             if n not in builtins_ok
                             and not hasattr(mod, n)
                             and not hasattr(__builtins__, n)
                             if not isinstance(__builtins__, dict)
                             or n not in __builtins__)
            self.assertEqual(missing, [],
                             f"{path.name}: имена не разрешаются: {missing}")

    def test_both_doors_wire_the_gate_into_their_main(self):
        for path in (PUSHER, BATCH):
            src = path.read_text(encoding="utf-8")
            self.assertIn("enforce_delivery_no_evidence_placeholder(", src,
                          f"{path.name}: гейт не зван")
            self.assertIn("sys.exit(EVIDENCE_PLACEHOLDER_EXIT)", src,
                          f"{path.name}: отказ не ведёт к своему коду")
            self.assertIn("DeliveryGrowsEvidencePlaceholders", src)
            self.assertIn("--allow-evidence-placeholder", src,
                          f"{path.name}: осознанного обхода нет")


class TheGateHasNoOwnCopyOfTheParse(unittest.TestCase):
    """Своя копия разбора = гейт пускает ровно то, из-за чего понадобился."""

    def test_the_tally_calls_the_imported_door_by_ast(self):
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "_placeholder_tally")
        calls = {ast.unparse(n.func) for n in ast.walk(fn)
                 if isinstance(n, ast.Call)}
        self.assertIn("mod.is_placeholder_line", calls,
                      "разбор обязан идти ЧЕРЕЗ ввезённую дверь")

    def test_the_pusher_declares_no_placeholder_pattern_of_its_own(self):
        """Мерка подстрокой краснела бы НА СЕБЕ — поэтому AST (урок #1406б)."""
        d = door()
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        literals = {n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        for mark in d.PLACEHOLDER_MARKS:
            self.assertNotIn(mark, literals,
                             f"признак заглушки {mark!r} объявлен ВТОРОЙ раз "
                             f"в пушере — у двери разбора копия")


class TheDoorReadsBytesThroughTheOneDoor(unittest.TestCase):
    """Пин байтов (ADR-774): к уезжающим байтам ОДНА дверь."""

    def test_only_read_delivery_bytes_touches_the_disk(self):
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "enforce_delivery_no_evidence_placeholder")
        raw = [ast.unparse(n.func) for n in ast.walk(fn)
               if isinstance(n, ast.Call)
               and isinstance(n.func, ast.Attribute)
               and n.func.attr in ("read_bytes", "read_text", "open")]
        self.assertEqual(raw, [], f"сырое чтение мимо двери: {raw}")
        calls = {ast.unparse(n.func) for n in ast.walk(fn)
                 if isinstance(n, ast.Call)}
        self.assertIn("read_delivery_bytes", calls)


class TheGateNeverReadsARefByName(unittest.TestCase):
    """Вершина спрашивается У СЕРВЕРА, `git fetch` запрещён (ADR-1112 п. 4)."""

    def test_the_gate_asks_the_server_for_the_tip(self):
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "enforce_delivery_no_evidence_placeholder")
        calls = {ast.unparse(n.func) for n in ast.walk(fn)
                 if isinstance(n, ast.Call)}
        self.assertIn("origin_tip_sha", calls)
        #: Мерка ПОДСТРОКОЙ здесь краснеет НА СЕБЕ: слово `origin/` стоит и в
        #: докстринге, и в тексте отказа, где оно ОБЪЯСНЯЕТ дифференциал
        #: (урок #1406б — третий случай той же формы). Поэтому спрашивается
        #: не «встречается ли слово», а «ходит ли гейт к git САМ»: ни одного
        #: своего вызова подпроцесса у него быть не может — вершину добывает
        #: ввезённая дверь, и `git fetch` запрещён именно в ней.
        own_git = [ast.unparse(n.func) for n in ast.walk(fn)
                   if isinstance(n, ast.Call)
                   and isinstance(n.func, ast.Attribute)
                   and n.func.attr in ("run", "check_output", "Popen")]
        self.assertEqual(own_git, [],
                         f"гейт ходит к git сам: {own_git} — вершину обязана "
                         f"добывать ввезённая дверь")


class TheAcceptanceProbeIsItsOwnMeasure(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import sys
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))
        from spa_core.monitoring import card_acceptance as ca
        cls.ca = ca

    def test_the_probe_is_registered(self):
        self.assertIn("delivery_door_refuses_an_evidence_placeholder",
                      self.ca.PROBES)

    def test_a_tree_without_the_pusher_is_unmeasured(self):
        tmp = tempfile.mkdtemp(prefix="probe1239nop_")
        try:
            st, why = self.ca.PROBES[
                "delivery_door_refuses_an_evidence_placeholder"](
                    None, repo_root=tmp)
            self.assertEqual(st, self.ca.UNMEASURED)
            self.assertIn("push_to_github.py", why)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_probe_takes_the_token_from_the_door_not_a_literal(self):
        src = Path(self.ca.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name ==
                  "_probe_delivery_door_refuses_an_evidence_placeholder")
        literals = {n.value for n in ast.walk(fn)
                    if isinstance(n, ast.Constant)
                    and isinstance(n.value, str)}
        self.assertNotIn(TOKEN, literals,
                         "токен аварии вписан в пробу литералом — ADR-333")
        self.assertIn("door.INCIDENT_TOKEN",
                      {ast.unparse(n) for n in ast.walk(fn)
                       if isinstance(n, ast.Attribute)})


if __name__ == "__main__":
    unittest.main()
