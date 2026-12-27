# -*- coding: utf-8 -*-
"""СЕМНАДЦАТАЯ ОСЬ ПЛАТИЛА ЗА ВОПРОС, КОТОРОГО НЕ ЗАДАВАЛА (ADR-1341).

Замер, который батарея воспроизводит (цикл #1525, нагрузка формы ЦИКЛА — журнал
недели, ``docs/STATE.md``, реестр решений, карточка приказа): строк слабой оси
**98**, а вопросов К СЛОВАРЮ среди них **НОЛЬ**. Каждая отсеялась РАНЬШЕ —
ограждённым блоком (цитата улики) либо формой ссылки на запись. Словарь «кто
производит значение» при этом собирался ВСЕГДА: **24 641** имя, **5650**
открытий файлов ВНЕ набора, ~2,0 с на КАЖДОМ зове гейта. Прибор класса
(``scripts/tree_index_cost_census.py``, ADR-1338) называл эту дверь предметом
рода ``tree_index`` — цена, которой набор НЕ ОБЪЯСНЯЕТ.

Это ровно форма ADR-1340 («дверь платит за файлы, которых её вопрос не
касается»), и закрывается она тем же приёмом: цена платится ТОГДА, КОГДА её
покупают. Словарь становится ЛЕНИВЫМ, и у него ТРИ различимых исхода (инв. #17):
НЕ СПРОШЕН (ЗАМЕР того, что вопросов не было) · собран и непуст · собран и ПУСТ
(причина НАЗВАНА). Ноль вместо «не спрошен» читался бы как «система не
производит ни одного имени», то есть ось объявила бы заглушкой КАЖДЫЙ вердикт.

⚠️ **Токен почти-аварии здесь НЕ НАБРАН НИ РАЗУ намеренно** (дословно оговорка
двери): литерал в ``*.py`` попадает в словарь и ОСЛЕПЛЯЕТ ось на собственном
якоре. Якорь берётся У ДВЕРИ, как и в соседней батарее.

Времени в тестах нет; номеров процессов нет; имя ветки одноразовой сцены
объявлено входом (``git init -b main``) — три двери хоста закрыты
(`.claude/rules/deployment.md`). Живое дерево не трогается.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна сцена не судит о
# свежести, часы не читаются ни родителем, ни ребёнком.
"""
import ast
import builtins
import importlib.util
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
PUSHER = _ROOT / "push_to_github.py"
DOOR = _ROOT / "spa_core" / "tests" / "_evidence_placeholder.py"
CENSUS = _ROOT / "scripts" / "prose_placeholder_census.py"

PAGE_REL = "docs/journal/2026-W99-scene-1341.md"
SCENE_BRANCH = "main"

#: Имя, которое система ТОЧНО производит: оно объявлено в самой двери разбора.
#: Берётся не наугад — ниже стои́т проверка, что дверь его действительно несёт.
KNOWN_PRODUCED = "PROSE_VALUE"

#: Имя, которого система НЕ производит — и оно СОБРАНО ИЗ ДВУХ ЧАСТЕЙ, как
#: якорь самой двери.
#:
#: ⚠️ ЗАМЕР, А НЕ ОСТОРОЖНОСТЬ: в первом мутационном прогоне #1525 мутация
#: «членство отвечает `True` ВСЕГДА» ВЫЖИЛА у объявленного убийцы. Причина — мой
#: же отрицательный зонд был набран литералом ПРЯМО В ЭТОМ ФАЙЛЕ, а файл лежит
#: под `spa_core/tests`, то есть внутри корней словаря: зонд объявил СЕБЯ
#: производимым, все пробы вышли положительными, и «True всегда» согласилось со
#: словарём на КАЖДОЙ. Проба, у которой нет НИ ОДНОГО отрицательного члена, не
#: различает ничего. Склейка оставляет в исходниках две половины по отдельности,
#: и `_CODE_NAME` их не сшивает; что зонда в словаре НЕТ — отдельная проба.
ABSENT_FROM_CODE = "ZZZABSENT" + "TOKEN1341"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pusher():
    return _load(PUSHER, "_pusher_1341")


def door():
    return _load(DOOR, "_evph_1341")


def census():
    return _load(CENSUS, "_census_1341")


_D = door()

#: Якорь берётся У ДВЕРИ, но СБОРКА МОДУЛЯ от него не зависит (урок #465: тест,
#: падающий ОШИБКОЙ СБОРА, не краснеет и не проходит — он ИСЧЕЗАЕТ).
_NO_ANCHOR = "<ЯКОРЯ НЕТ В ДВЕРИ>"
INCIDENT = getattr(_D, "PROSE_INCIDENT_LINE", _NO_ANCHOR)
TOKEN = getattr(_D, "PROSE_INCIDENT_TOKEN", _NO_ANCHOR)

#: Страница БЕЗ единого вопроса к словарю: обычная проза цикла. Именно эту форму
#: доставляет КАЖДЫЙ цикл, и именно на ней дверь платила 5650 чтений.
NO_QUESTION = (
    "# Журнал сцены\n\n"
    "обычная строка про работу цикла\n\n"
    "ссылка на запись — **G1232**, и это адрес, а не значение\n\n"
    "```\n"
    f"{INCIDENT}\n"
    "```\n"
)

#: Страница, у которой вопрос к словарю ЕСТЬ: ЗАГЛАВНОЕ имя в позиции значения,
#: вне ограждённого блока и не в форме ссылки на запись. Ответ словаря —
#: «производится кодом», то есть вердикт ЧИСТ, но цена ЗАПЛАЧЕНА осознанно.
WITH_QUESTION = (
    "# Журнал сцены\n\n"
    f"дверь разбора объявляет меру — **{KNOWN_PRODUCED}**\n"
)

#: Рост предмета: строка почти-аварии 15.12, где вместо числа стои́т имя.
GROWN = "# Журнал сцены\n\n" + f"### приёмка\n\n{INCIDENT}\n"


class _Counter:
    """Считает ОТКРЫТИЯ файлов у настоящей двери к ОС.

    ``io.open`` и ``builtins.open`` — ОДИН И ТОТ ЖЕ объект, достижимый ДВУМЯ
    именами (замер ADR-1338), а ``Path.open`` зовёт именно ``io.open``.
    Поэтому подменяются ОБА имени ОДНОЙ обёрткой, зовущей ПОДЛИННИК, — тогда
    настоящее открытие считается РОВНО ОДИН РАЗ. Подменить одно значило бы
    считать половину.
    """

    def __init__(self, *suffixes):
        self.suffixes = suffixes or (".py",)
        self.paths = []

    def __enter__(self):
        self._orig = builtins.open
        counter = self

        def _counting(file, *a, **kw):
            try:
                name = os.fspath(file)
            except TypeError:
                name = ""
            if isinstance(name, bytes):
                name = name.decode("utf-8", "replace")
            if name.endswith(counter.suffixes):
                counter.paths.append(name)
            return counter._orig(file, *a, **kw)

        builtins.open = _counting
        io.open = _counting
        return self

    def __exit__(self, *exc):
        builtins.open = self._orig
        io.open = self._orig
        return False

    @property
    def count(self):
        return len(self.paths)


class _Scene:
    """Одноразовая сцена git: `origin/<ветка>` несёт сторону «ДО»."""

    def __init__(self, before_text):
        self.dir = tempfile.mkdtemp(prefix="scene1341_")
        self.work = Path(self.dir) / "work"
        self.remote = Path(self.dir) / "remote.git"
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
        self._git("commit", "-m", "сцена: страница ДО доставки")
        self._git("remote", "add", "origin", str(self.remote))
        self._git("push", "-u", "origin", SCENE_BRANCH)

    def _git(self, *args):
        return subprocess.run(["git", "-C", str(self.work), *args], check=True,
                              capture_output=True)

    def deliver(self, text):
        self.page.write_text(text, encoding="utf-8")
        return str(self.page)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class ThePremiseOfTheBatteryIsMeasured(unittest.TestCase):
    """Предпосылки сцен ИЗМЕРЕНЫ, а не объявлены."""

    def test_the_anchor_is_present_in_the_door(self):
        self.assertNotEqual(INCIDENT, _NO_ANCHOR,
                            "якоря нет в двери — батарея мерила бы свою копию")
        self.assertNotEqual(TOKEN, _NO_ANCHOR)

    def test_the_known_produced_name_really_is_produced(self):
        """`KNOWN_PRODUCED` не угадан: он объявлен В ДВЕРИ и найден словарём."""
        names, why = _D.code_produced_names([DOOR.parent])
        self.assertIn(KNOWN_PRODUCED, names,
                      f"сцена «вопрос ЕСТЬ» опирается на имя, которого код не "
                      f"производит: {why[:2]}")

    def test_the_absent_probe_really_is_absent_from_the_whole_vocabulary(self):
        """Отрицательный зонд ИЗМЕРЕН отсутствующим, а не объявлен таким.

        Спрашивается ПОЛНЫЙ словарь дерева (оба объявленных прибором корня), а
        не корень одной сцены: литерал в ЛЮБОМ `*.py` сделал бы зонд
        производимым, и проба тождества перестала бы различать «True всегда».
        """
        roots = [_ROOT / r for r in census().DEFAULT_CODE_ROOTS]
        names, why = _D.code_produced_names(roots)
        self.assertTrue(names, f"словарь пуст — предпосылка не обеспечена: {why[:2]}")
        self.assertNotIn(ABSENT_FROM_CODE, names,
                         "зонд набран литералом где-то в дереве — он объявил "
                         "СЕБЯ производимым (урок ADR-1283 п. 9)")

    def test_the_no_question_page_asks_the_vocabulary_zero_times(self):
        """Сцена «вопроса нет» ИЗМЕРЕНА, а не предположена."""
        vocab = _D.LazyCodeVocabulary([DOOR.parent])
        _D.prose_placeholder_rows(NO_QUESTION, vocab)
        self.assertEqual(vocab.asked, 0,
                         "сцена не изображала бы отсутствие вопроса")

    def test_the_with_question_page_asks_the_vocabulary(self):
        """Обратная половина: на этой странице вопрос ЕСТЬ."""
        vocab = _D.LazyCodeVocabulary([DOOR.parent])
        _D.prose_placeholder_rows(WITH_QUESTION, vocab)
        self.assertGreater(vocab.asked, 0)


class TheLazyVocabularyAnswersExactlyLikeTheEagerOne(unittest.TestCase):
    """Тождество ответов — несущая половина: иначе это не оптимизация."""

    def setUp(self):
        self.roots = [_ROOT / "spa_core" / "tests", _ROOT / "scripts"]

    def test_membership_matches_the_eager_set_on_every_probe(self):
        eager, _why = _D.code_produced_names(self.roots)
        lazy = _D.LazyCodeVocabulary(self.roots)
        #: Отрицательный член ОБЯЗАТЕЛЕН и его отсутствие ИЗМЕРЕНО здесь же:
        #: без него «членство отвечает True ВСЕГДА» согласуется со словарём на
        #: каждой пробе — ровно так эта мутация и выжила в первом прогоне.
        self.assertNotIn(ABSENT_FROM_CODE, eager,
                         "отрицательного члена нет — проба не различает НИЧЕГО")
        probes = sorted(eager)[:40] + [
            ABSENT_FROM_CODE, KNOWN_PRODUCED, "G1232"]
        for probe in probes:
            self.assertEqual(probe in lazy, probe in eager,
                             f"ленивый словарь разошёлся с жадным на {probe!r}")

    def test_the_whole_page_verdict_is_identical_both_ways(self):
        """Сравниваются ВЕРДИКТЫ СТРАНИЦЫ, а не только членство."""
        eager, _why = _D.code_produced_names(self.roots)
        lazy = _D.LazyCodeVocabulary(self.roots)
        for page in (NO_QUESTION, WITH_QUESTION, GROWN):
            a = _D.prose_placeholder_rows(page, eager)
            b = _D.prose_placeholder_rows(page, lazy)
            self.assertEqual(a, b, "вердикт страницы зависит от того, КАК "
                                   "спрошен словарь — это не оптимизация")


class TheVocabularyIsNotBuiltUntilAsked(unittest.TestCase):
    """ЗАМЕР в обе стороны: не спросили — не читали; спросили — прочли."""

    def setUp(self):
        self.roots = [_ROOT / "spa_core" / "tests"]

    def test_building_nothing_reads_nothing(self):
        with _Counter() as c:
            vocab = _D.LazyCodeVocabulary(self.roots)
            _D.prose_placeholder_rows(NO_QUESTION, vocab)
        self.assertFalse(vocab.materialised)
        self.assertEqual(c.count, 0,
                         f"дерево прочитано {c.count} раз(а) без единого "
                         f"вопроса: {c.paths[:3]}")

    def test_one_question_does_read_the_tree(self):
        """Обратная половина: без неё «ноль чтений» достигался бы немотой."""
        with _Counter() as c:
            vocab = _D.LazyCodeVocabulary(self.roots)
            self.assertIn(KNOWN_PRODUCED, vocab)
        self.assertTrue(vocab.materialised)
        self.assertGreater(c.count, 0)

    def test_the_tree_is_read_once_however_many_questions(self):
        vocab = _D.LazyCodeVocabulary(self.roots)
        self.assertIn(KNOWN_PRODUCED, vocab)
        with _Counter() as c:
            for _ in range(50):
                self.assertIn(KNOWN_PRODUCED, vocab)
        self.assertEqual(c.count, 0, "словарь пересобирается на каждом вопросе")
        self.assertEqual(vocab.asked, 51)


class TheThreeOutcomesAreDistinguishable(unittest.TestCase):
    """НЕ СПРОШЕН · собран и непуст · собран и ПУСТ (инв. #17)."""

    def test_an_unasked_vocabulary_has_no_size_and_says_so_loudly(self):
        vocab = _D.LazyCodeVocabulary([DOOR.parent])
        with self.assertRaises(_D.VocabularyNotAsked):
            len(vocab)

    def test_an_unasked_vocabulary_is_not_an_empty_one(self):
        vocab = _D.LazyCodeVocabulary([DOOR.parent])
        self.assertIsNone(vocab.empty_reason(),
                          "«не спрошен» выдан за «пуст» — это подстановка "
                          "НЕ ИЗМЕРЕНО вердиктом")
        self.assertFalse(vocab.materialised)

    def test_a_built_and_full_vocabulary_names_no_reason(self):
        vocab = _D.LazyCodeVocabulary([DOOR.parent])
        self.assertIn(KNOWN_PRODUCED, vocab)
        self.assertIsNone(vocab.empty_reason())
        self.assertGreater(len(vocab), 0)

    def test_a_built_and_empty_vocabulary_names_its_reason(self):
        vocab = _D.LazyCodeVocabulary([_ROOT / "no_such_code_root_1341"])
        self.assertNotIn(KNOWN_PRODUCED, vocab)
        why = vocab.empty_reason()
        self.assertIsNotNone(why)
        self.assertIn("ПУСТ", why)
        self.assertIn("no_such_code_root_1341", why)


class TheGateDoesNotPayForAQuestionItNeverAsks(unittest.TestCase):
    """Предмет ADR-1341 у НАСТОЯЩЕГО гейта, мерено в ОБЕ стороны."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, path, **kw):
        return self.p.enforce_delivery_no_prose_placeholder(
            [path], runner_file=str(PUSHER), branch=SCENE_BRANCH, **kw)

    def _code_py_reads(self, paths):
        """Чтения `*.py` ВНУТРИ объявленных прибором корней кода."""
        roots = [str(_ROOT / r) + os.sep for r in census().DEFAULT_CODE_ROOTS]
        return [p for p in paths if any(p.startswith(r) for r in roots)]

    def test_a_page_without_questions_reads_no_code_at_all(self):
        scene = _Scene(NO_QUESTION)
        try:
            path = scene.deliver(NO_QUESTION + "дописка\n")
            with _Counter() as c:
                verdicts = self._call(path)
            reads = self._code_py_reads(c.paths)
            self.assertEqual([v["state"] for v in verdicts], ["clean"])
            self.assertEqual(
                len(reads), 0,
                f"гейт прочёл {len(reads)} файл(ов) кода, не задав словарю ни "
                f"одного вопроса: {reads[:3]}")
        finally:
            scene.close()

    def test_a_page_with_a_question_does_read_the_code(self):
        """Обратная половина той же пары — иначе ноль выше ничего не значит."""
        scene = _Scene(NO_QUESTION)
        try:
            path = scene.deliver(WITH_QUESTION)
            with _Counter() as c:
                verdicts = self._call(path)
            reads = self._code_py_reads(c.paths)
            self.assertEqual([v["state"] for v in verdicts], ["clean"],
                             "имя, которое код ПРОИЗВОДИТ, предметом не "
                             "является — это слабая ось")
            self.assertGreater(
                len(reads), 0,
                "вопрос задан, а дерево не прочитано — тогда ответ взят "
                "ниоткуда")
        finally:
            scene.close()


class TheGateStillRefusesGrowth(unittest.TestCase):
    """Поведение двери не изменилось ни в одном исходе."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, path, **kw):
        return self.p.enforce_delivery_no_prose_placeholder(
            [path], runner_file=str(PUSHER), branch=SCENE_BRANCH, **kw)

    def test_growth_is_still_refused(self):
        scene = _Scene(NO_QUESTION)
        try:
            path = scene.deliver(GROWN)
            with self.assertRaises(
                    self.p.DeliveryGrowsProsePlaceholders) as ctx:
                self._call(path)
            self.assertTrue(str(ctx.exception).startswith(f"`{TOKEN}`"))
        finally:
            scene.close()

    def test_the_refusal_names_the_vocabulary_state_not_a_bare_zero(self):
        scene = _Scene(NO_QUESTION)
        try:
            path = scene.deliver(GROWN)
            with self.assertRaises(
                    self.p.DeliveryGrowsProsePlaceholders) as ctx:
                self._call(path)
            text = str(ctx.exception)
            self.assertIn("собран, имён", text,
                          "отказ обязан НАЗВАТЬ состояние словаря: читатель "
                          "иначе не узнает, чем мерено")
        finally:
            scene.close()


class AnEmptyVocabularyIsUnmeasuredAndNotRefusal(unittest.TestCase):
    """Пустой словарь не превращает КАЖДОГО кандидата в предмет.

    Охват объявляет ПРИБОР (ADR-1219), поэтому сцена подменяет именно его —
    объявлением корней, которых в дереве нет. Копия пушера сцене не нужна:
    ``runner_file`` гейт использует ТОЛЬКО как адрес дерева, из которого
    ввозятся дверь разбора и прибор охвата.
    """

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _runner_tree(self, census_body: str, door_src: bytes):
        d = Path(tempfile.mkdtemp(prefix="runner1341_"))
        (d / "spa_core" / "tests").mkdir(parents=True)
        (d / "scripts").mkdir(parents=True)
        (d / "spa_core" / "tests" / "_evidence_placeholder.py").write_bytes(
            door_src)
        (d / "scripts" / "prose_placeholder_census.py").write_text(
            census_body, encoding="utf-8")
        return d

    def test_an_empty_vocabulary_with_a_question_is_unmeasured(self):
        tree = self._runner_tree(
            'DEFAULT_CODE_ROOTS = ("no_such_code_root_1341",)\n',
            DOOR.read_bytes())
        scene = _Scene(NO_QUESTION)
        try:
            path = scene.deliver(WITH_QUESTION)
            verdicts = self.p.enforce_delivery_no_prose_placeholder(
                [path], runner_file=str(tree / "push_to_github.py"),
                branch=SCENE_BRANCH)
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"],
                             "на пустом словаре КАЖДОЕ имя стало бы предметом "
                             "— это отказ на ВЕРНОМ состоянии (ADR-1073)")
            self.assertIn("ПУСТ", verdicts[0]["reason"])
        finally:
            scene.close()
            shutil.rmtree(tree, ignore_errors=True)

    def test_an_empty_vocabulary_without_a_question_is_clean_not_unmeasured(
            self):
        """Ленивость делает ответ ТОЧНЕЕ, а не слабее, и это НАЗВАНО.

        Предмет требует, чтобы токен прошёл вопрос о членстве; вопросов нет ⇒
        предмета нет ПО ПОСТРОЕНИЮ, какой бы словарь ни был. Жадная редакция
        отвечала здесь «НЕ ИЗМЕРЕНО» — вердикт о словаре вместо вердикта о
        странице.
        """
        tree = self._runner_tree(
            'DEFAULT_CODE_ROOTS = ("no_such_code_root_1341",)\n',
            DOOR.read_bytes())
        scene = _Scene(NO_QUESTION)
        try:
            path = scene.deliver(NO_QUESTION + "дописка\n")
            verdicts = self.p.enforce_delivery_no_prose_placeholder(
                [path], runner_file=str(tree / "push_to_github.py"),
                branch=SCENE_BRANCH)
            self.assertEqual([v["state"] for v in verdicts], ["clean"])
        finally:
            scene.close()
            shutil.rmtree(tree, ignore_errors=True)

    def test_a_door_without_the_lazy_vocabulary_is_named_not_crashed(self):
        """«Годен ли прибор» спрашивается ОДИН раз и НАЗЫВАЕТ недостающее."""
        src = DOOR.read_text(encoding="utf-8")
        marker = "class LazyCodeVocabulary"
        self.assertIn(marker, src, "класс переименован — сцена мерила бы миф")
        crippled = src[:src.index(marker)].encode("utf-8")
        tree = self._runner_tree(
            'DEFAULT_CODE_ROOTS = ("spa_core", "scripts")\n', crippled)
        scene = _Scene(NO_QUESTION)
        try:
            path = scene.deliver(WITH_QUESTION)
            verdicts = self.p.enforce_delivery_no_prose_placeholder(
                [path], runner_file=str(tree / "push_to_github.py"),
                branch=SCENE_BRANCH)
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("LazyCodeVocabulary", verdicts[0]["reason"],
                          "отказ обязан НАЗВАТЬ недостающую дверь: «оси нет» и "
                          "«ленивого словаря нет» — разные починки")
        finally:
            scene.close()
            shutil.rmtree(tree, ignore_errors=True)


class TheGateHasNoSecondCopyOfTheRule(unittest.TestCase):
    """Правило сборки живёт у двери; у гейта его нет ни одной строки."""

    def setUp(self):
        self.tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        self.fn = [n for n in ast.walk(self.tree)
                   if isinstance(n, ast.FunctionDef)
                   and n.name == "enforce_delivery_no_prose_placeholder"][0]

    def _calls(self, node):
        out = []
        for n in ast.walk(node):
            if isinstance(n, ast.Call):
                f = n.func
                out.append(f.attr if isinstance(f, ast.Attribute)
                           else getattr(f, "id", ""))
        return out

    def test_the_gate_does_not_build_the_vocabulary_eagerly(self):
        self.assertNotIn(
            "code_produced_names", self._calls(self.fn),
            "жадная сборка вернулась: дверь снова платит за вопрос, которого "
            "не задавала")

    def test_the_gate_asks_the_door_for_the_lazy_vocabulary(self):
        self.assertIn("LazyCodeVocabulary", self._calls(self.fn))

    def test_the_emptiness_rule_is_asked_of_the_door(self):
        self.assertIn("empty_reason", self._calls(self.fn),
                      "правило «пустой словарь есть НЕ ИЗМЕРЕНО» обязано "
                      "жить у двери: вторая копия разошлась бы молча")

    def test_the_choice_is_printed(self):
        src = PUSHER.read_text(encoding="utf-8")
        self.assertIn("словарь кода:", src,
                      "состояние словаря обязано ПЕЧАТАТЬСЯ: «вопросов не "
                      "было» и «спросили, имя нашлось» одинаково дают «чисто», "
                      "а цена у них разная на три порядка")


class TheStateLineDistinguishesTheOutcomes(unittest.TestCase):
    """У печатаемой строки ТРИ разных ответа, а не один на все случаи."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def test_unasked_is_not_printed_as_zero(self):
        vocab = _D.LazyCodeVocabulary([DOOR.parent])
        line = self.p._prose_vocab_state(vocab)
        self.assertIn("НЕ СПРОШЕН", line)
        self.assertNotIn("имён 0", line)

    def test_built_names_the_size_and_the_number_of_questions(self):
        vocab = _D.LazyCodeVocabulary([DOOR.parent])
        self.assertIn(KNOWN_PRODUCED, vocab)
        line = self.p._prose_vocab_state(vocab)
        self.assertIn("собран, имён", line)
        self.assertIn("вопросов о членстве 1", line)

    def test_empty_is_named_empty(self):
        vocab = _D.LazyCodeVocabulary([_ROOT / "no_such_code_root_1341"])
        self.assertNotIn(KNOWN_PRODUCED, vocab)
        self.assertTrue(self.p._prose_vocab_state(vocab).startswith("ПУСТ — "))


if __name__ == "__main__":
    unittest.main()
