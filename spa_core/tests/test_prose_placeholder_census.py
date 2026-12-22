# -*- coding: utf-8 -*-
"""СЕМНАДЦАТАЯ ОСЬ того же вопроса (ADR-1283) — ЗАГЛУШКА ВНУТРИ ПРОЗЫ.

Почти-авария, которую воспроизводит батарея (15.12, цикл #1454 → найдено #1455):
мёртвая сессия дописала в карточку приказа строку приёмки «… Мутации —
**<подстановка>**.» — число так и осталось подстановочной переменной. Дверь
ADR-1239 молчала ДВАЖДЫ: строка не есть токен целиком, и сам токен не совпадает
ни с одним из пяти ``PLACEHOLDER_MARKS``. Нашёл заглушку ЧЕЛОВЕК при чтении.

**Якорь берётся У ДВЕРИ** (``PROSE_INCIDENT_TOKEN`` / ``PROSE_INCIDENT_LINE``),
а не литералом батареи (ADR-333): разойдись правило с дверью — батарея зеленела
бы о своей копии. ⚠️ Токен здесь НЕ НАБРАН НИ РАЗУ намеренно: литерал в `*.py`
попадает в словарь «кто производит значение» и ОСЛЕПЛЯЕТ ось на собственном
якоре (замер #1456 — так ослепли и константа, и абзац прозы в самой двери).

Времени в тестах нет; номеров процессов нет; имя ветки одноразовой сцены
объявлено входом (``git init -b main``) — три двери хоста закрыты
(`.claude/rules/deployment.md`). Живое дерево не трогается.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна сцена не судит о
# свежести, часы не читаются ни родителем, ни ребёнком.
"""
import ast
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
PUSHER = _ROOT / "push_to_github.py"
BATCH = _ROOT / "push_to_github_batch.py"
DOOR = _ROOT / "spa_core" / "tests" / "_evidence_placeholder.py"
CENSUS = _ROOT / "scripts" / "prose_placeholder_census.py"

PAGE_REL = "docs/journal/2026-W99-scene-1283.md"
SCENE_BRANCH = "main"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pusher():
    return _load(PUSHER, "_pusher_1283")


def door():
    return _load(DOOR, "_evph_1283")


def census():
    return _load(CENSUS, "_census_1283")


_D = door()

#: Якорь берётся У ДВЕРИ, но СБОРКА МОДУЛЯ от него не зависит, и это названный
#: выбор. Первая редакция читала атрибут прямо — и на чистой базе (двери ещё
#: нет) батарея падала ОШИБКОЙ СБОРА: вердикт о 33 проверках превращался в один
#: `AttributeError`, то есть дифференциал ИСЧЕЗАЛ вместо того, чтобы покраснеть
#: поимённо (урок #465 — «тест не краснеет и не проходит, он ИСЧЕЗАЕТ»).
#: Заглушка здесь — НЕ подстановка ответа: ни одна проверка её не принимает за
#: якорь, каждая падает со СВОИМ диагнозом, а отсутствие якоря меряет отдельная
#: проверка ниже.
_NO_ANCHOR = "<ЯКОРЯ НЕТ В ДВЕРИ>"
TOKEN = getattr(_D, "PROSE_INCIDENT_TOKEN", _NO_ANCHOR)
INCIDENT = getattr(_D, "PROSE_INCIDENT_LINE", _NO_ANCHOR)

BEFORE = "# Журнал сцены\n\nобычная строка про работу цикла\n"
AFTER = BEFORE + f"\n### приёмка\n\n{INCIDENT}\n"
QUOTED = BEFORE + f"\n### цитата улики\n\n```\n{INCIDENT}\n```\n"
MOVED = f"### приёмка (переезд)\n\n{INCIDENT}\n" + BEFORE


def _vocab():
    produced, why = _D.code_produced_names(
        [_ROOT / "spa_core", _ROOT / "scripts"])
    assert produced, f"словарь кода пуст: {why}"
    return produced


class TheAxisDiscriminates(unittest.TestCase):
    """Разбор: ПРЕДМЕТ и слабая ось различаются в обе стороны."""

    def setUp(self):
        #: Словарь собирается В КАЖДОЙ сцене, а не в `setUpClass`: на чистой
        #: базе `setUpClass` упал бы ОДНОЙ ошибкой на весь класс, и тот же
        #: дифференциал снова ИСЧЕЗ БЫ вместо поимённой красноты.
        self.produced = _vocab() if hasattr(_D, "code_produced_names") else set()

    def rows(self, text):
        return _D.prose_placeholder_rows(text, self.produced)

    def test_the_door_carries_the_anchor_at_all(self):
        """Якорь обязан жить В ДВЕРИ: без него о классе нечем спрашивать."""
        for attr in ("PROSE_INCIDENT_TOKEN", "PROSE_INCIDENT_LINE",
                     "prose_placeholder_rows", "code_produced_names"):
            self.assertTrue(
                hasattr(_D, attr),
                f"у двери разбора нет {attr!r} — семнадцатую ось НЕ ИЗМЕРИТЬ")

    def test_the_incident_line_is_the_subject(self):
        subject, _weak = self.rows(INCIDENT)
        self.assertEqual([r["token"] for r in subject], [TOKEN],
                         "строка почти-аварии обязана быть ПРЕДМЕТОМ — иначе "
                         "ось слепа на единственном измеренном члене класса")

    def test_the_sixteenth_axis_stays_silent_on_the_same_line(self):
        self.assertFalse(
            _D.is_placeholder_line(INCIDENT),
            "шестнадцатая ось обязана МОЛЧАТЬ на этой строке: иначе зелёный "
            "говорил бы о НЕЙ, а не о новой оси (тавтология #1385/#1407)")

    def test_a_quoted_incident_inside_a_fence_is_not_the_subject(self):
        subject, weak = self.rows(f"```\n{INCIDENT}\n```")
        self.assertEqual(subject, [],
                         "ЦИТАТА улики предметом не является — иначе рассказ о "
                         "классе краснил бы сторожа класса, и починка стала бы "
                         "невозможной")
        self.assertEqual([w["why"] for w in weak],
                         ["в ограждённом блоке (цитата улики)"],
                         "цитата обязана попасть в слабую ось с НАЗВАННОЙ "
                         "причиной, а не исчезнуть")

    def test_a_verdict_the_code_produces_is_not_the_subject(self):
        #: Имя выбирается НЕ ПЕРВЫМ попавшимся: роды судятся по порядку, и
        #: ссылка на запись (`A10`) разрешается РАНЬШЕ словаря — первая
        #: редакция сцены взяла именно такое имя и мерила ЧУЖОЙ род.
        name = sorted(t for t in self.produced
                      if len(t) > 2 and t.isalpha())[0]
        subject, weak = self.rows(f"вердикт прогона — **{name}**")
        self.assertEqual(subject, [],
                         f"`{name}` ПРОИЗВОДИТ код системы — это вердикт, а не "
                         f"подстановка; ось спрашивает ПРОВЕНАНС, а не форму")
        self.assertEqual([w["why"] for w in weak],
                         ["токен производится кодом системы"])

    def test_a_record_reference_is_not_the_subject(self):
        subject, weak = self.rows("живой заказ — **G9999**")
        self.assertEqual(subject, [], "`G9999` есть АДРЕС записи, не значение")
        self.assertEqual([w["why"] for w in weak],
                         ["ссылка на запись, а не значение"])

    def test_a_number_in_the_value_position_is_not_the_subject(self):
        """Дыра СЦЕН, найденная при СОСТАВЛЕНИИ мутаций: ни одна сцена не
        подавала в позицию значения НАСТОЯЩИЙ ЗАМЕР, и мутация «не проверять
        форму токена» выжила бы — ось объявила бы предметом само число."""
        subject, weak = self.rows("мутаций применено — **21 / 21**")
        self.assertEqual((subject, weak), ([], []),
                         "число в позиции значения и есть тот ответ, ради "
                         "которого ось написана: предметом оно быть не может")

    def test_a_whole_line_token_belongs_to_the_sixteenth_axis_only(self):
        subject, weak = self.rows("MUTLOG_PLACEHOLDER")
        self.assertEqual((subject, weak), ([], []),
                         "строку, ВСЮ состоящую из токена, судит ШЕСТНАДЦАТАЯ "
                         "ось; судить её дважды значило бы считать одну "
                         "находку за две")

    def test_the_two_forms_cannot_intersect(self):
        """Равенство, ради которого ИЗБЫТОЧНЫЙ ГЕЙТ снят (прогон #1456, №2).

        Отдельная проверка «а не строка ли это целиком из токена» в разборе
        стояла, и мутация, снявшая её, ВЫЖИЛА на полном наборе. Выживший мутант
        есть ДВА утверждения — дыра СЦЕН либо избыточный гейт, — и различает их
        только замер. Здесь он даёт второе: формы НЕ ПЕРЕСЕКАЮТСЯ ПО
        ПОСТРОЕНИЮ, и это утверждается о САМИХ ПРАВИЛАХ, а не об одной строке.
        """
        self.assertIsNone(
            _D._WHOLE_TOKEN.match("A — **B**"),
            "если `_WHOLE_TOKEN` начнёт допускать пробел или звёздочку, формы "
            "ПЕРЕСЕКУТСЯ, и снятый гейт понадобится снова")
        for line in ("MUTLOG_PLACEHOLDER", "ABC", "A_B_C"):
            self.assertIsNone(
                _D.PROSE_VALUE.search(line),
                f"строка {line!r} целиком из токена не вправе нести значение "
                f"в акценте — иначе ось считала бы одну находку за две")

    def test_a_name_inside_a_code_span_is_not_judged(self):
        subject, _weak = self.rows(f"ось назвала — `{TOKEN}` и объяснила")
        self.assertEqual(subject, [],
                         "имя, о котором ГОВОРЯТ, этот репозиторий ставит в "
                         "обратные кавычки — предметом оно не является")

    def test_the_pattern_quoted_inside_a_code_span_is_not_a_finding(self):
        """ДЫРА СЦЕН, найденная мутацией №3 прогона #1456.

        Первая редакция подавала имя в кавычках БЕЗ акцента — и мутация
        «inline-код не вычищается» ВЫЖИЛА: `PROSE_VALUE` требует `**…**`, а
        такой строке его взять негде, то есть сцена не различала ничего.
        Предмет вычистки — правило или решение, ЦИТИРУЮЩЕЕ САМ ОБРАЗЕЦ: без
        неё рассказ о мере снова краснил бы сторожа меры.
        """
        subject, weak = self.rows(
            f"форма записана как `вердикт — **{TOKEN}**` и объяснена ниже")
        self.assertEqual((subject, weak), ([], []),
                         "цитата ОБРАЗЦА внутри inline-кода находкой не "
                         "является: иначе ни правило, ни ADR нельзя было бы "
                         "написать, не покраснев")

    def test_the_anchor_is_absent_from_the_trees_own_code_vocabulary(self):
        """Положительный контроль урока #1456: якорь не ослепляет сам себя."""
        self.assertNotIn(
            TOKEN, self.produced,
            "якорь попал в словарь `*.py` дерева — значит ось объявила СВОЙ ЖЕ "
            "единственный измеренный член «производимым системой» и ослепла "
            "ровно на нём; токен обязан быть СОБРАН из частей, а проза о классе "
            "не вправе набирать его целиком")

    def test_an_absent_code_root_is_a_named_cause_not_an_empty_vocabulary(self):
        names, why = _D.code_produced_names([_ROOT / "нет-такого-каталога"])
        self.assertEqual(names, set())
        self.assertTrue(why, "отсутствие корня обязано быть НАЗВАННОЙ причиной")


class TheCensusAnswersWithThreeOutcomes(unittest.TestCase):
    """Перепись: предмет назван · ЗАМЕР нуля · НЕ ИЗМЕРЕНО с причиной."""

    def setUp(self):
        self.c = census()
        self.dir = tempfile.mkdtemp(prefix="census1283_")
        self.tree = Path(self.dir) / "tree"
        (self.tree / "pages").mkdir(parents=True)
        (self.tree / "spa_core").mkdir(parents=True)
        shutil.copy(DOOR, self.tree / "spa_core" / "_door_tmp.py")
        os.makedirs(self.tree / "spa_core" / "tests", exist_ok=True)
        shutil.copy(DOOR, self.tree / "spa_core" / "tests"
                    / "_evidence_placeholder.py")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_census(self, **kw):
        return self.c.census(str(self.tree), kw.get("surface", ["pages"]),
                             kw.get("code", ["spa_core"]))

    def test_a_subject_is_named_and_the_code_is_one(self):
        (self.tree / "pages" / "a.md").write_text(INCIDENT, encoding="utf-8")
        out = self.run_census()
        self.assertEqual([r["token"] for r in out["subject"]], [TOKEN])
        self.assertEqual(self.c.verdict_code(out), 1)

    def test_an_empty_subject_is_a_measured_zero_not_a_default(self):
        (self.tree / "pages" / "a.md").write_text(
            "обычная страница без имён в позиции значения\n", encoding="utf-8")
        out = self.run_census()
        self.assertEqual(out["subject"], [])
        self.assertEqual(out["unmeasured"], [])
        self.assertGreater(out["scanned"], 0,
                           "ЗАМЕР нуля обязан опираться на разобранные "
                           "страницы: `scanned == 0` есть «не смотрели»")
        self.assertEqual(self.c.verdict_code(out), 0)

    def test_a_surface_root_that_is_not_a_directory_is_unmeasured(self):
        out = self.run_census(surface=["нет-такого"])
        self.assertTrue(out["unmeasured"])
        self.assertEqual(self.c.verdict_code(out), 2,
                         "«корня нет» НИКОГДА не выдаётся за «чисто»")

    def test_a_surface_root_without_pages_is_unmeasured(self):
        out = self.run_census()
        self.assertTrue(any("ни одной страницы" in w
                            for w in out["unmeasured"]),
                        f"причина не названа: {out['unmeasured']}")
        self.assertEqual(self.c.verdict_code(out), 2)

    def test_an_empty_code_vocabulary_is_unmeasured(self):
        (self.tree / "pages" / "a.md").write_text(INCIDENT, encoding="utf-8")
        out = self.run_census(code=["pages"])
        self.assertTrue(any("словарь кода" in w for w in out["unmeasured"]),
                        f"причина не названа: {out['unmeasured']}")
        self.assertEqual(self.c.verdict_code(out), 2)

    def test_a_named_subject_outweighs_an_incomplete_surface(self):
        """Находка остаётся находкой при неполном охвате — сказана НИЖНЯЯ
        граница, а не подменён вердикт."""
        (self.tree / "pages" / "a.md").write_text(INCIDENT, encoding="utf-8")
        out = self.c.census(str(self.tree), ["pages", "нет-такого"],
                            ["spa_core"])
        self.assertTrue(out["subject"] and out["unmeasured"])
        self.assertEqual(self.c.verdict_code(out), 1)

    def test_the_scope_is_an_input_and_the_choice_is_printed(self):
        src = CENSUS.read_text(encoding="utf-8")
        tree = ast.parse(src)
        flags = {a.value for node in ast.walk(tree)
                 if isinstance(node, ast.Call)
                 and getattr(node.func, "attr", "") == "add_argument"
                 for a in node.args if isinstance(a, ast.Constant)}
        self.assertIn("--surface-root", flags,
                      "охват обязан объявляться ВХОДОМ argparse, а не только "
                      "упоминаться в прозе")
        self.assertIn("--surface-root", src,
                      "охват обязан быть ВХОДОМ, а не константой (ADR-1219)")
        self.assertIn("УМОЛЧАНИЕ", src,
                      "выбор охвата обязан ПЕЧАТАТЬСЯ")


class _Scene:
    """Одноразовая сцена git: `origin/<ветка>` несёт сторону «ДО»."""

    def __init__(self, before_text):
        self.dir = tempfile.mkdtemp(prefix="scene1283_")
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

    def publish(self):
        self._git("add", "-A")
        self._git("commit", "-m", "сцена: предмет уже на origin")
        self._git("push", "origin", SCENE_BRANCH)

    def deliver(self, text):
        self.page.write_text(text, encoding="utf-8")
        return str(self.page)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TheDoorIsDifferential(unittest.TestCase):
    """Отказ только на РОСТЕ: давний предмет чужую починку не запирает."""

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, path, **kw):
        return self.p.enforce_delivery_no_prose_placeholder(
            [path], runner_file=str(PUSHER), branch=SCENE_BRANCH, **kw)

    def test_growth_is_refused_and_the_head_names_the_token(self):
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            with self.assertRaises(
                    self.p.DeliveryGrowsProsePlaceholders) as ctx:
                self._call(path)
            text = str(ctx.exception)
            #: Мутация №17 прогона #1456 ВЫЖИЛА на проверке «токен есть в
            #: ПЕРВОЙ СТРОКЕ»: первая строка этого отказа склеена из шести
            #: f-строк и несёт токен в середине — то есть мерка не различала
            #: НАЧАЛО и строку целиком. Читатель видит ЗАЧИН, поэтому
            #: утверждается именно он.
            self.assertTrue(
                text.startswith(f"`{TOKEN}`"),
                f"ЗАЧИН отказа обязан НАЗВАТЬ токен, а не упомянуть его "
                f"где-то в первой строке: {text[:90]!r}")
            self.assertIn("2026-W99-scene-1283.md", text,
                          "отказ обязан НАЗВАТЬ файл")
            line = [i for i, l in enumerate(AFTER.split("\n"), 1)
                    if l.strip() == INCIDENT][0]
            self.assertIn(f"строка {line}", text,
                          "отказ обязан НАЗВАТЬ строку — иначе чинить нечем")
        finally:
            scene.close()

    def test_an_old_subject_is_named_as_debt_without_refusal(self):
        scene = _Scene(BEFORE)
        try:
            scene.deliver(AFTER)
            scene.publish()
            path = scene.deliver(AFTER + "дописка\n")
            verdicts = self._call(path)
            self.assertEqual([v["state"] for v in verdicts], ["debt"],
                             "отказ ДАВНЕМУ предмету был бы краснотой на "
                             "ВЕРНОМ состоянии и запер бы чужую починку "
                             "(урок ADR-1073)")
        finally:
            scene.close()

    def test_a_fix_passes_and_is_named_clean(self):
        scene = _Scene(AFTER)
        try:
            path = scene.deliver(BEFORE)
            verdicts = self._call(path)
            self.assertEqual([v["state"] for v in verdicts], ["clean"],
                             "«починка» и «не судили» обязаны быть различимы")
        finally:
            scene.close()

    def test_a_quoted_incident_is_not_refused(self):
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(QUOTED)
            verdicts = self._call(path)
            self.assertEqual([v["state"] for v in verdicts], ["clean"],
                             "ЦИТАТА улики в ограждённом блоке отказа НЕ "
                             "вызывает — иначе класс нельзя было бы описать")
        finally:
            scene.close()

    def test_a_move_at_unchanged_multiplicity_is_not_growth(self):
        #: Сторона «ДО» уже на origin: `_Scene` её туда и пушит. Лишний
        #: `publish()` в первой редакции падал «нечего коммитить», и сцена
        #: УМИРАЛА вместо замера — предпосылку обеспечивает сама сцена.
        scene = _Scene(AFTER)
        try:
            path = scene.deliver(MOVED)
            verdicts = self._call(path)
            self.assertEqual([v["state"] for v in verdicts], ["debt"],
                             "мера, смотрящая на НОМЕР СТРОКИ, назвала бы "
                             "ростом обычный переезд (урок ADR-1222)")
        finally:
            scene.close()

    def test_a_second_copy_of_the_same_token_is_growth(self):
        """Обратная половина того же урока: МНОЖЕСТВО слепо ко ВТОРОЙ копии."""
        scene = _Scene(AFTER)
        try:
            path = scene.deliver(AFTER + f"\n{INCIDENT}\n")
            with self.assertRaises(self.p.DeliveryGrowsProsePlaceholders):
                self._call(path)
        finally:
            scene.close()

    def test_a_file_outside_the_declared_scope_is_not_judged(self):
        scene = _Scene(BEFORE)
        try:
            other = scene.work / "docs" / "journal" / "scene_1283.txt"
            other.write_text(AFTER, encoding="utf-8")
            verdicts = self._call(str(other))
            self.assertEqual(verdicts, [],
                             "охват объявлен `*.md`, и население за ним НЕ "
                             "ИЗМЕРЕНО, а не объявлено пустым")
        finally:
            scene.close()

    def test_the_conscious_override_names_itself_and_does_not_refuse(self):
        scene = _Scene(BEFORE)
        try:
            path = scene.deliver(AFTER)
            verdicts = self._call(path, allow=True)
            self.assertEqual([v["state"] for v in verdicts], ["grown"],
                             "обход обязан НАЗВАТЬ находку, а не спрятать её")
        finally:
            scene.close()


class TheEmptyVocabularyBranchIsMeasured(unittest.TestCase):
    """Ветка «словарь кода ПУСТ ⇒ НЕ ИЗМЕРЕНО» у гейта НЕДОСТИЖИМА из дерева,
    способного ввезти дверь, и это ИЗМЕРЕНО, а не предположено.

    Повод для замера — составление мутационной спецификации: убийцы у этой
    ветки не нашлось. «Мутация, которой негде взять убийцу» бывает дырой СЦЕН,
    а бывает ИЗБЫТОЧНЫМ ГЕЙТОМ — и различает их только замер. Здесь он даёт
    второе-с-оговоркой: дверь разбора и словарь берутся из ОДНОГО дерева
    (`runner_file`), поэтому `spa_core/tests/_evidence_placeholder.py` не может
    существовать при пустом `spa_core`. Ветка остаётся как fail-CLOSED
    страховка инв. #17: сними её — и пустой словарь объявил бы заглушкой
    КАЖДЫЙ вердикт системы, то есть ошибся бы в сторону отказа на ВЕРНОМ
    состоянии. Мутант, снимающий её, ЭКВИВАЛЕНТЕН, и это записано, а не
    замазано.
    """

    def test_a_tree_that_can_load_the_door_always_has_a_vocabulary(self):
        scene = tempfile.mkdtemp(prefix="vocab1283_")
        try:
            tree = Path(scene)
            (tree / "spa_core" / "tests").mkdir(parents=True)
            shutil.copy(DOOR, tree / "spa_core" / "tests"
                        / "_evidence_placeholder.py")
            names, why = _D.code_produced_names(
                [tree / "spa_core", tree / "scripts"])
            self.assertTrue(
                names,
                f"словарь пуст при ввозимой двери ({why}) — тогда ветка "
                f"ДОСТИЖИМА, и у неё обязана быть сцена, а не оговорка")
            self.assertTrue(
                any("scripts" in w for w in why),
                f"отсутствующий второй корень обязан быть НАЗВАН: {why}")
        finally:
            shutil.rmtree(scene, ignore_errors=True)


class TheSummaryKeepsOutcomesApart(unittest.TestCase):
    """«Гейта не звали» и «звали, страниц нет» — РАЗНЫЕ исходы (инв. #17)."""

    def test_an_unsummoned_gate_is_not_a_clean_verdict(self):
        fresh = pusher()
        self.assertIn("не зван", fresh.delivery_prose_placeholder_summary())

    def test_a_summoned_gate_with_no_pages_says_so(self):
        fresh = pusher()
        fresh.enforce_delivery_no_prose_placeholder(
            [], runner_file=str(PUSHER), branch=SCENE_BRANCH)
        self.assertIn("судить нечего",
                      fresh.delivery_prose_placeholder_summary())


class TheWiringIsOneImplementation(unittest.TestCase):
    """Дверей две, реализация ОДНА, и тождество отвечает только `is`."""

    def test_the_batch_cli_imports_the_same_object(self):
        b = _load(BATCH, "_batch_1283")
        self.assertIs(b.enforce_delivery_no_prose_placeholder,
                      b._root_push.enforce_delivery_no_prose_placeholder,
                      "сверка ИМЁН (`__qualname__`) пережила бы мутанта со "
                      "своей `def` — тождество отвечает ТОЛЬКО `is`")

    def test_the_batch_cli_does_not_define_its_own_copy(self):
        tree = ast.parse(BATCH.read_text(encoding="utf-8"))
        own = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
               and n.name == "enforce_delivery_no_prose_placeholder"]
        self.assertEqual(own, [],
                         "своя `def` в batch-CLI означала бы, что одна дверь "
                         "отказывает, а вторая молча везёт заглушку")

    def test_both_clis_call_the_gate(self):
        for path in (PUSHER, BATCH):
            src = path.read_text(encoding="utf-8")
            self.assertIn("enforce_delivery_no_prose_placeholder(", src,
                          f"{path.name} гейт не зовёт — отказ без читателя "
                          f"есть ТИШИНА")

    def test_every_name_the_batch_handler_uses_resolves(self):
        """`except <Имя>`, которого нет, превращает отказ в `NameError`."""
        b = _load(BATCH, "_batch_names_1283")
        for name in ("DeliveryGrowsProsePlaceholders", "PROSE_PLACEHOLDER_EXIT",
                     "enforce_delivery_no_prose_placeholder",
                     "delivery_prose_placeholder_summary"):
            self.assertTrue(hasattr(b, name),
                            f"batch-CLI не ввёз {name!r} — в миг отказа он "
                            f"упал бы NameError-ом вместо кода")

    def test_the_gate_reads_bytes_through_the_single_door(self):
        """Своё чтение вернуло бы предмет ADR-774 на новом месте."""
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        fn = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
              and n.name == "enforce_delivery_no_prose_placeholder"]
        self.assertEqual(len(fn), 1)
        calls = {getattr(n.func, "id", getattr(n.func, "attr", ""))
                 for n in ast.walk(fn[0]) if isinstance(n, ast.Call)}
        self.assertIn("read_delivery_bytes", calls,
                      "байты обязаны браться ЕДИНСТВЕННОЙ дверью")
        self.assertFalse({"open", "read_text", "read_bytes"} & calls,
                         f"гейт читает байты в обход двери: {calls}")

    def test_the_gate_never_reads_a_ref_by_name(self):
        """Вершина СПРАШИВАЕТСЯ У СЕРВЕРА; `git fetch` здесь запрещён."""
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        fn = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
              and n.name == "enforce_delivery_no_prose_placeholder"][0]
        calls = {getattr(n.func, "id", getattr(n.func, "attr", ""))
                 for n in ast.walk(fn) if isinstance(n, ast.Call)}
        self.assertIn("origin_tip_sha", calls,
                      "вершину обязан спрашивать СЕРВЕР (ADR-1112 п. 4)")
        self.assertFalse({"run", "check_output", "Popen"} & calls,
                         f"гейт ходит к git САМ: {calls}")

    def test_the_gate_imports_the_prober_instead_of_copying_its_scope(self):
        """Прибор — ЕДИНСТВЕННОЕ место, где объявлен охват вопроса.

        Своя копия охвата у гейта означала бы, что прибор мерит один охват, а
        дверь гейтит другой, и расхождение двух ответов об ОДНОМ классе было бы
        невидимо. Он же делает прибор ВЫЗЫВАЕМЫМ: «отказ fail-CLOSED БЕЗ
        ЧИТАТЕЛЯ есть ТИШИНА», и храповик `test_unwired_scripts_ratchet`
        спрашивает ровно это — поэтому проверка живёт здесь, а не только там.
        """
        p = pusher()
        self.assertEqual(p.PROSE_CENSUS_REL,
                         "scripts/prose_placeholder_census.py")
        prober, why = p._prose_census(str(PUSHER))
        self.assertIsNotNone(prober, f"прибор не ввезён: {why}")
        self.assertTrue(prober.DEFAULT_CODE_ROOTS,
                        "охват обязан быть объявлен в приборе")
        src = PUSHER.read_text(encoding="utf-8")
        self.assertNotIn("PROSE_PLACEHOLDER_CODE_ROOTS", src,
                         "своя копия охвата вернулась — у одного класса снова "
                         "ДВА объявления")

    def test_the_exit_code_is_its_own(self):
        p = pusher()
        taken = {v for k, v in vars(p).items()
                 if k.endswith("_EXIT") and isinstance(v, int)
                 and k != "PROSE_PLACEHOLDER_EXIT"}
        self.assertNotIn(p.PROSE_PLACEHOLDER_EXIT, taken,
                         "общий код слил бы два разных отказа в один ответ")


class _ManyPageScene:
    """Одноразовая сцена git с НЕСКОЛЬКИМИ страницами на `origin/<ветка>`.

    Односторонняя сцена `_Scene` выше несёт РОВНО ОДНУ страницу, и на ней
    пакетный зов и зов на страницу НЕРАЗЛИЧИМЫ по построению — ровно так
    прибор `scripts/origin_tip_read_census.py` и отвечает «НЕ ИЗМЕРЕНО» про
    двери, прочитавшие одну страницу. Поэтому для этого класса нужна ДРУГАЯ
    сцена, а не параметр к прежней.
    """

    def __init__(self, pages: dict):
        self.dir = tempfile.mkdtemp(prefix="scene1336_")
        self.work = Path(self.dir) / "work"
        self.remote = Path(self.dir) / "remote.git"
        subprocess.run(["git", "init", "--bare", "-b", SCENE_BRANCH,
                        str(self.remote)], check=True, capture_output=True)
        subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(self.work)],
                       check=True, capture_output=True)
        for rel, text in pages.items():
            page = self.work / rel
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(text, encoding="utf-8")
        self._git("config", "user.email", "scene@spa")
        self._git("config", "user.name", "scene")
        self._git("add", "-A")
        self._git("commit", "-m", "сцена: страницы ДО доставки")
        self._git("remote", "add", "origin", str(self.remote))
        self._git("push", "-u", "origin", SCENE_BRANCH)

    def _git(self, *args):
        return subprocess.run(["git", "-C", str(self.work), *args], check=True,
                              capture_output=True)

    def write(self, rel: str, text: str) -> str:
        page = self.work / rel
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(text, encoding="utf-8")
        return str(page)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TheTipIsReadInOneBatch(unittest.TestCase):
    """ADR-1336: вершина читается ОДНИМ зовом на весь набор, а не страницей.

    Каждая проба — положительный контроль состояния, в котором дверь была ДО
    ADR-1336: замер `scripts/origin_tip_read_census.py` на `origin/main`
    `9feaa2bf4` назвал её ЕДИНСТВЕННЫМ оставшимся предметом класса — **4
    порождения процесса на 4 страницы**, при том что пакетная дверь
    (`cards_on_origin`, ADR-1333) уже существовала и ждала читателя.
    """

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, paths, **kw):
        return self.p.enforce_delivery_no_prose_placeholder(
            list(paths), runner_file=str(PUSHER), branch=SCENE_BRANCH, **kw)

    def _spawns(self, paths, **kw):
        """Порождения процесса за ОДИН зов гейта на данном наборе.

        Считается ЕДИНСТВЕННАЯ дверь порождения — `subprocess.run` того же
        модуля; дверь `Popen` сюда НЕ добавляется, потому что `run` порождает
        процесс ЧЕРЕЗ `Popen`, и счёт у обеих дал бы РОВНО вдвое (находка
        #1517).
        """
        real = self.p.subprocess.run
        seen = []

        def counting(args, *a, **kw):
            seen.append(list(args))
            return real(args, *a, **kw)

        self.p.subprocess.run = counting
        try:
            verdicts = self._call(paths, **kw)
        finally:
            self.p.subprocess.run = real
        return seen, verdicts

    def test_the_cost_does_not_grow_with_the_number_of_pages(self):
        """Несущая проба: шесть страниц стоя́т СТОЛЬКО ЖЕ, сколько одна.

        Мерка ЭМПИРИЧЕСКАЯ и ДИФФЕРЕНЦИАЛЬНАЯ — абсолютное число порождений
        несёт ещё и соседние вопросы (корень дерева, вершина у СЕРВЕРА), и
        утверждать «ровно N» значило бы закрепить ИХ цену заодно. Предмет
        класса — цена НА СТРАНИЦУ, и она обязана быть НОЛЬ.
        """
        rels = [f"docs/journal/2026-W9{i}-scene-1336.md" for i in range(6)]
        scene = _ManyPageScene({rel: BEFORE for rel in rels})
        try:
            #: `allow=True` — потому что РОСТ здесь есть предмет СЦЕНЫ, а не
            #: находка: без него дверь отказала бы прежде, чем проба успела
            #: сосчитать порождения. Вердикты при обходе возвращаются те же.
            one = [scene.write(rels[0], AFTER)]
            few_spawns, _ = self._spawns(one, allow=True)
            many = [scene.write(rel, AFTER) for rel in rels]
            many_spawns, verdicts = self._spawns(many, allow=True)
            self.assertEqual(
                len(few_spawns), len(many_spawns),
                f"страниц 1 → порождений {len(few_spawns)}, страниц "
                f"{len(rels)} → {len(many_spawns)}: цена НА СТРАНИЦУ не ноль, "
                f"пакет выродился в страницу за зов\n"
                f"лишние: {many_spawns[len(few_spawns):]}")
            self.assertEqual(len(rels),
                             len([v for v in verdicts if v["state"] == "grown"]),
                             f"суждены не все страницы: {verdicts}")
        finally:
            scene.close()

    def test_the_gate_asks_the_tip_above_the_loop_not_inside_it(self):
        """Обратная половина: зов ВНУТРИ цикла снова стал бы страницей за зов.

        Пакетная дверь, позванная об одном пути за раз, стои́т РОВНО столько
        же, сколько страница за зов, — и выглядит при этом пакетной. Поэтому
        меряется МЕСТО зова, а не его имя (урок ADR-1335 п. 4).
        """
        src = PUSHER.read_text(encoding="utf-8")
        fn = next(n for n in ast.walk(ast.parse(src))
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "enforce_delivery_no_prose_placeholder")
        inside = set()
        for loop in [n for n in ast.walk(fn)
                     if isinstance(n, (ast.For, ast.While))]:
            for n in ast.walk(loop):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                    inside.add(n.func.id)
        allcalls = {n.func.id for n in ast.walk(fn)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("cards_on_origin", allcalls,
                      "гейт не зовёт пакетную дверь вовсе")
        self.assertNotIn("cards_on_origin", inside,
                         "пакетная дверь позвана ВНУТРИ цикла — это страница "
                         "за зов под именем пакета")
        self.assertNotIn("card_on_origin", inside,
                         "гейт вернулся к чтению страницы за зов")

    def test_a_page_absent_from_the_tip_is_still_measured_as_growth(self):
        """Исход «пути в вершине НЕТ» приходит от пакета НЕИЗМЕННЫМ.

        `cards_on_origin` отвечает про отсутствующий путь ``b""`` — сторона
        «до» ПУСТА, и это ЗАМЕР, а не сбой. Склей его с «не прочитан» — и
        заглушка, РОЖДАЮЩАЯСЯ вместе со своей страницей, ушла бы на origin
        как `unmeasured`, то есть молча.
        """
        scene = _ManyPageScene({"README.md": "сцена\n"})
        try:
            born = scene.write("docs/journal/2026-W97-scene-1336.md", AFTER)
            verdicts = self._call([born], allow=True)
            self.assertEqual(["grown"], [v["state"] for v in verdicts],
                             f"новорождённая заглушка не названа РОСТОМ: "
                             f"{verdicts}")
            self.assertEqual(0, verdicts[0]["before"],
                             "сторона «до» у нового пути обязана быть ЗАМЕРОМ "
                             "нуля, а не отсутствием замера")
        finally:
            scene.close()

    def test_a_set_with_nothing_to_judge_asks_git_nothing(self):
        """Пустой `judged` вершину не спрашивает, и дверь не падает.

        Это НЕ экономия: при наборе без предмета ВНЕ git-дерева `tip` остаётся
        `None`, а пакетная дверь печатает `sha[:9]` ДО всякой проверки — зов на
        пустом наборе уронил бы гейт `TypeError`-ом там, где судить нечего, и
        «не измерено» стало бы ошибкой сбора.
        """
        tmp = tempfile.mkdtemp(prefix="nogit1336_")
        self.addCleanup(shutil.rmtree, tmp, True)
        page = Path(tmp) / "docs" / "журнал.md"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(BEFORE, encoding="utf-8")
        seen, verdicts = self._spawns([str(page)])
        self.assertFalse([a for a in seen if "cat-file" in a],
                         f"вершину спросили, когда судить нечего: {seen}")
        self.assertEqual([], [v for v in verdicts if v["state"] == "grown"],
                         f"страница без предмета названа РОСТОМ: {verdicts}")

    def test_each_page_is_judged_against_its_own_before_side(self):
        """РАЗЛИЧАЮЩАЯ сцена: соответствие «ответ ↔ путь» держится ключом.

        Это главный риск самого пакета, и БЕЗ этой сцены мутация, схлопнувшая
        соответствие (например «взять первый ответ набора»), ВЫЖИЛА БЫ: во
        всех прочих сценах стороны «до» у страниц ОДИНАКОВЫ, и перепутать их
        незаметно (урок #1202 — мутация без различающей сцены выживает).

        Здесь страницы РАЗНЫЕ намеренно: у одной токен на origin уже лежит
        (ДАВНИЙ ПРЕДМЕТ, доставку не держит), у второй его там нет (РОСТ).
        Перепутай ответы — и отказ пришёл бы на ВЕРНОЙ странице, а настоящий
        рост уехал бы молча.
        """
        debt_rel = "docs/journal/2026-W95-scene-1336.md"
        grow_rel = "docs/journal/2026-W96-scene-1336.md"
        scene = _ManyPageScene({debt_rel: AFTER, grow_rel: BEFORE})
        try:
            paths = [scene.write(debt_rel, AFTER + "дописка\n"),
                     scene.write(grow_rel, AFTER)]
            verdicts = self._call(paths, allow=True)
            by_page = {v.get("page"): v["state"] for v in verdicts}
            self.assertEqual("debt", by_page.get(os.path.basename(debt_rel)),
                             f"давний предмет назван РОСТОМ: {verdicts}")
            self.assertEqual("grown", by_page.get(os.path.basename(grow_rel)),
                             f"настоящий рост назван давним долгом: "
                             f"{verdicts}")
        finally:
            scene.close()

    def test_the_gate_has_no_git_reading_of_its_own(self):
        """Второй копии чтения нет: ДВА правила на одно утверждение.

        Хоп прослеживается `enforce_delivery_no_prose_placeholder` →
        `cards_on_origin` → `_cat_file_batch`, и команда git ищется ТАМ. Без
        второй половины мутация «читать вершину из воздуха» выжила бы (урок
        ADR-1335 п. 5а).
        """
        src = PUSHER.read_text(encoding="utf-8")
        tree = ast.parse(src)
        by_name = {n.name: n for n in ast.walk(tree)
                   if isinstance(n, ast.FunctionDef)}
        gate = ast.get_source_segment(src, by_name[
            "enforce_delivery_no_prose_placeholder"]) or ""
        self.assertNotIn("cat-file", gate, "гейт ходит к git САМ")
        self.assertNotIn("ls-tree", gate, "гейт ходит к git САМ")
        hop = ["cards_on_origin", "_cat_file_batch"]
        for a, b in zip(hop, hop[1:]):
            calls = {getattr(n.func, "id", getattr(n.func, "attr", ""))
                     for n in ast.walk(by_name[a]) if isinstance(n, ast.Call)}
            self.assertIn(b, calls, f"хоп {a} → {b} оборван")
        last = ast.get_source_segment(src, by_name["_cat_file_batch"]) or ""
        self.assertIn("cat-file", last,
                      "на конце хопа команды git НЕТ — вершина читается из "
                      "воздуха")


if __name__ == "__main__":
    unittest.main()
