"""Батарея прибора ЦЕНЫ ЕДИНИЦЫ-ИМЕНИ (ADR-1381).

Предмет — не «считает ли прибор», а **различает ли он ДВА направления ошибки**
и **не выдаёт ли „не измерено" за ответ**. У каждой пробы есть ОБРАТНАЯ
половина: сцена, где тот же вопрос обязан дать ПРОТИВОПОЛОЖНЫЙ ответ.

⚠️ ИМЯ ВЕТКИ — ВХОД СЦЕНЫ (`.claude/rules/deployment.md` § GIT-ОКРУЖЕНИЕ):
одноразовый репозиторий создаётся `git init -b`, потому что `init.defaultBranch`
у хоста необъявлен — Apple Git даёт `main`, `ubuntu-latest` даёт `master`, и
фикстура, назвавшая потом чужое имя, зелена здесь и красна там.

⚠️ ВТОРОГО КЛОНА СЦЕНЫ НЕ ТРЕБУЕТСЯ: стороны приходят неизменяемыми sha из
`git log` по пути, ни одной ссылки ПО ИМЕНИ прибор не читает.
"""

import ast
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import heading_form_census as FORMS            # noqa: E402
import heading_unit_cost_census as COST        # noqa: E402

PROBER = os.path.join(SCRIPTS, "heading_unit_cost_census.py")
FORMS_SRC = os.path.join(SCRIPTS, "heading_form_census.py")


def _git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True,
                          text=True)


class _Scene:
    """Одноразовый репозиторий: страница с заголовком формы, два коммита."""

    def __init__(self, before_page, after_page, page="docs/journal/w.md"):
        self.dir = tempfile.mkdtemp(prefix="c1570scene")
        self.page = page
        full = os.path.join(self.dir, page)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        # имя ветки ОБЪЯВЛЕНО входом, а не взято у хоста
        _git(self.dir, "init", "-b", "scene")
        _git(self.dir, "config", "user.email", "scene@example.invalid")
        _git(self.dir, "config", "user.name", "scene")
        for text in (before_page, after_page):
            with open(full, "w", encoding="utf-8") as fh:
                fh.write(text)
            _git(self.dir, "add", "-A")
            _git(self.dir, "commit", "-m", "scene", "--no-gpg-sign")

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class CandidateDoorIsDeclaredOnce(unittest.TestCase):
    """Кандидатские извлекатели объявлены ОДИН раз и дверью `unit_names` НЕ
    зовутся: позови — и единица сменилась бы молча, без замера цены."""

    def test_four_named_forms_have_a_candidate(self):
        self.assertEqual(sorted(FORMS.CANDIDATE_UNIT_NAMES),
                         sorted([FORMS.FORM_CODE, FORMS.FORM_DATE,
                                 FORMS.FORM_DOC, FORMS.FORM_PATH]))

    def test_adopted_forms_are_exactly_the_branches_of_unit_names(self):
        """ОБЪЯВЛЕНИЕ сверяется с ТЕЛОМ, а не с прозой: разойдись они —
        читатель судил бы о мерке, которой нет."""
        tree = ast.parse(open(FORMS_SRC, encoding="utf-8").read())
        fn = [n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "unit_names"]
        self.assertEqual(len(fn), 1, "дверь `unit_names` обязана быть ОДНА")
        named = set()
        for node in ast.walk(fn[0]):
            if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) \
                    and node.left.id == "kind":
                for cmp_node in node.comparators:
                    if isinstance(cmp_node, ast.Name):
                        named.add(cmp_node.id)
        self.assertEqual(
            named, {"FORM_REGISTRY", "FORM_MOMENT"},
            "тело `unit_names` разошлось с `ADOPTED_UNIT_FORMS`")
        self.assertEqual(FORMS.ADOPTED_UNIT_FORMS,
                         (FORMS.FORM_REGISTRY, FORMS.FORM_MOMENT))

    def test_unit_names_does_not_reach_the_candidate_dictionary(self):
        """ОБРАТНАЯ ПОЛОВИНА объявления: принятое и кандидатское — РАЗНЫЕ
        множества, и смешать их значило бы принять форму без замера.

        ⚠️ СПРАШИВАЕТСЯ ЧТЕНИЕ СЛОВАРЯ, А НЕ ИМЯ ЗОВА, и это НЕ придирка:
        первая редакция пробы искала зовы с именем `candidate_unit_names` либо
        `_candidate_*` — и мутация, берущая извлекатель ИЗ СЛОВАРЯ
        (`fn = CANDIDATE_UNIT_NAMES.get(kind); fn(head, set())`), ПЕРЕЖИЛА её:
        зов называется `fn`. Имя зова на вопрос «дотянулась ли дверь до
        кандидатов» не отвечает, а чтение словаря — отвечает.
        """
        tree = ast.parse(open(FORMS_SRC, encoding="utf-8").read())
        fn = [n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "unit_names"][0]
        reached = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
        self.assertNotIn("CANDIDATE_UNIT_NAMES", reached,
                         "`unit_names` читает словарь КАНДИДАТОВ")
        self.assertNotIn("candidate_unit_names", reached)
        self.assertFalse({r for r in reached if r.startswith("_candidate_")},
                         "`unit_names` читает кандидатский извлекатель")

    def test_a_candidate_extractor_names_the_subject_not_the_line(self):
        head = "## 2026-08-02 · Автономный цикл #85 — находка"
        self.assertEqual(
            FORMS.candidate_unit_names(FORMS.FORM_DATE, head, set()),
            {"2026-08-02"})

    def test_each_candidate_extracts_its_own_name_not_the_line(self):
        """ДЫРА СЦЕН, найденная мутацией: «ключ в словаре есть» и «извлекатель
        именует предмет» — РАЗНЫЕ утверждения, и мутант, вернувший строку
        заголовка из `_candidate_code_names`, первую проверку ПЕРЕЖИЛ."""
        heads = {"spa_core", "scripts"}
        cases = (
            (FORMS.FORM_CODE, "## дверь `unit_names` и PLACEHOLDER_MARKS",
             {"unit_names", "PLACEHOLDER_MARKS"}),
            (FORMS.FORM_PATH, "## правило `scripts/foo.py` — В АРХИВЕ",
             {"scripts/foo.py"}),
            (FORMS.FORM_DOC, "## 04_Whitelist_Policy (v0.3)", {"04"}),
        )
        for form, head, expect in cases:
            got = FORMS.candidate_unit_names(form, head, heads)
            self.assertTrue(expect <= got, f"{form}: {got!r}")
            self.assertNotIn(head, got, f"{form} вернул СТРОКУ заголовка")

    def test_an_adopted_form_has_no_candidate_and_that_is_not_an_empty_set(self):
        """Третий исход: «формы в словаре НЕТ» и «имён не нашлось» —
        РАЗНЫЕ утверждения, и склеить их значило бы выдать «не спрашивали» за
        «пусто»."""
        self.assertIsNone(
            FORMS.candidate_unit_names(FORMS.FORM_MOMENT, "## 2026-08-19T21:42",
                                       set()))
        self.assertEqual(
            FORMS.candidate_unit_names(FORMS.FORM_DOC, "## 04_Whitelist_Policy",
                                       set()), {"04"})


class ProberBorrowsTheAxisGitDoor(unittest.TestCase):
    """Своей двери к git у прибора НЕТ: вторая личность, читающая историю,
    была бы ростом долга провенанса ссылок (ADR-362/1112)."""

    def test_no_own_subprocess_call_to_git(self):
        tree = ast.parse(open(PROBER, encoding="utf-8").read())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "attr", None)
            if name == "run" and getattr(
                    getattr(node.func, "value", None), "id", None) == "subprocess":
                self.fail("прибор завёл СВОЮ дверь к git")
        src = open(PROBER, encoding="utf-8").read()
        self.assertIn("axis._git", src)

    def test_a_census_without_a_declared_door_is_refused(self):
        """ДЫРА СЦЕН (дословно находка #1217): перечень обязательных дверей
        проверялся только на модуле, у которого ВСЕ они есть, поэтому мутация,
        вычеркнувшая дверь из перечня, ничего не меняла. Сцена подаёт прибор
        БЕЗ двери и требует ОТКАЗА с НАЗВАННЫМ именем."""
        import types
        for missing in ("CANDIDATE_UNIT_NAMES", "ADOPTED_UNIT_FORMS",
                        "candidate_unit_names", "classify", "headings_of",
                        "tree_heads", "axis_door"):
            stub = types.ModuleType("heading_form_census")
            for name in vars(FORMS):
                if not name.startswith("__"):
                    setattr(stub, name, getattr(FORMS, name))
            delattr(stub, missing)
            saved = sys.modules.get("heading_form_census")
            sys.modules["heading_form_census"] = stub
            try:
                census, why = COST.census_door()
            finally:
                if saved is not None:
                    sys.modules["heading_form_census"] = saved
                else:                                   # pragma: no cover
                    del sys.modules["heading_form_census"]
            self.assertIsNone(census, f"{missing}: прибор без двери ПРИНЯТ")
            self.assertIn(missing, why, f"{missing}: причина его не называет")

    def test_the_census_door_is_the_same_object_not_a_same_named_copy(self):
        """«Та же ли реализация» отвечает ТОЛЬКО `is`: мутант заводит свою
        `def` с тем же именем и сверку ИМЁН переживает."""
        census, why = COST.census_door()
        self.assertIsNone(why)
        self.assertIs(census, FORMS)
        self.assertIs(census.CANDIDATE_UNIT_NAMES, FORMS.CANDIDATE_UNIT_NAMES)


class ThirdOutcomesAreDistinguishable(unittest.TestCase):
    """НЕ ИЗМЕРЕНО никогда не выдаётся за ответ (инв. #17)."""

    def test_a_shallow_clone_is_not_measured_rather_than_no_pairs(self):
        calls = []

        def fake_git(root, *args):
            calls.append(args)
            if args[:2] == ("rev-parse", "--is-shallow-repository"):
                return 0, "true\n", ""
            return 0, "", ""

        rep = COST.measure("/nowhere", "/nowhere", FORMS.FORM_DATE,
                           scope_pages=1, surface=("**/*.md",),
                           git=fake_git, census=FORMS)
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_UNMEASURED)
        self.assertIn("УСЕЧЁН", line)
        self.assertEqual(rep["pairs"], 0)
        # ОБРАТНАЯ ПОЛОВИНА: усечение спрошено ДО истории — ни одного `log`
        self.assertNotIn(("log",), [c[:1] for c in calls])

    def test_a_clone_that_will_not_answer_about_itself_names_the_code(self):
        """⚠️ КОДА МАЛО — ПРИЧИНА ОБЯЗАНА БЫТЬ НАЗВАНА (инв. #17). Первая
        редакция требовала только `EXIT_UNMEASURED`, и мутация, снявшая ветку
        «git не ответил», ПЕРЕЖИЛА её: пустой ответ проваливался в соседнюю
        ветку «ответил непонятным», код совпадал, а причина подменялась —
        «git упал кодом 128» и «git сказал невнятное» суть РАЗНЫЕ причины.
        """
        def fake_git(root, *args):
            return 128, "", "fatal: not a git repository"

        rep = COST.measure("/nowhere", "/nowhere", FORMS.FORM_DATE,
                           scope_pages=1, surface=("**/*.md",),
                           git=fake_git, census=FORMS)
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_UNMEASURED)
        self.assertIn("не ответил", line)
        self.assertIn("128", line)

    def test_an_unknown_answer_about_completeness_is_not_taken_for_false(self):
        """ОБРАТНАЯ ПОЛОВИНА: `false` пропускает, а непонятное — НЕ ИЗМЕРЕНО.
        Считать «не true» за «полный» значило бы верить чужому формату."""
        for answer, expect_ok in (("false\n", True), ("dunno\n", False)):
            ok, why = COST.history_completeness(
                lambda root, *a: (0, answer, ""), "/nowhere")
            self.assertEqual(ok, expect_ok, answer)

    def test_an_adopted_form_is_not_measured_not_silently_clean(self):
        rep = COST.measure("/nowhere", "/nowhere", FORMS.FORM_MOMENT,
                           scope_pages=1, surface=("**/*.md",),
                           git=lambda r, *a: (0, "false\n", ""), census=FORMS)
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_UNMEASURED)
        self.assertIn("ПРИНЯЛА", line)

    def test_a_form_without_a_candidate_is_not_measured(self):
        rep = COST.measure("/nowhere", "/nowhere", FORMS.FORM_RUBRIC,
                           scope_pages=1, surface=("**/*.md",),
                           git=lambda r, *a: (0, "false\n", ""), census=FORMS)
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_UNMEASURED)
        self.assertIn("извлекател", line)


class TheTwoErrorDirectionsAreCountedApart(unittest.TestCase):
    """Несущая половина ADR-1381 на НАСТОЯЩЕМ репозитории: род (a) и род (b)
    обязаны дать ПРОТИВОПОЛОЖНЫЕ ответы, а не одно «шум»."""

    def setUp(self):
        self.scenes = []

    def tearDown(self):
        for s in self.scenes:
            s.close()

    def _measure(self, before, after):
        scene = _Scene(before, after)
        self.scenes.append(scene)
        return COST.measure(scene.dir, scene.dir, FORMS.FORM_DATE,
                            scope_pages=5, surface=("**/*.md",),
                            census=FORMS)

    def test_a_replaced_line_keeping_the_date_is_the_line_crying_wolf(self):
        rep = self._measure(
            "# w\n\n## 2026-08-02 · цикл оркестратора\n\nтекст\n",
            "# w\n\n## 2026-08-02 · цикл оркестратора #85\n\nтекст\n")
        self.assertEqual(rep["unmeasured"], [])
        self.assertEqual((rep["replaced"], rep["added"], rep["both"]),
                         (1, 0, 0))
        self.assertEqual(rep["pairs_discriminating"], 1)
        self.assertEqual(COST.verdict(rep)[0], COST.EXIT_MEASURED)

    def test_an_added_line_keeping_the_date_is_a_silence_the_name_would_bring(self):
        """ОБРАТНАЯ ПОЛОВИНА предыдущей: предмет НОВЫЙ при той же дате, и
        единица-ИМЯ СМОЛЧАЛА БЫ — это цена, а не выгода."""
        rep = self._measure(
            "# w\n\n## 2026-08-02 · цикл #85\n\nтекст\n",
            "# w\n\n## 2026-08-02 · цикл #85\n\nтекст\n"
            "\n## 2026-08-02 · цикл #86 — другое\n\nещё\n")
        self.assertEqual(rep["unmeasured"], [])
        self.assertEqual((rep["replaced"], rep["added"], rep["both"]),
                         (0, 1, 0))
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_COST_NAMED)
        self.assertIn("ОСЛАБЛЕНИЕ", line)

    def test_one_pair_can_carry_both_kinds_and_they_are_not_merged(self):
        """ДЫРА СЦЕН, найденная мутацией `n_add = 0`: род (c) достижим только
        когда в ОДНОЙ паре есть и замена, и добавление ПОД РАЗНЫМИ именами.
        Без такой сцены `n_add` в выборе корзины избыточен, и обнуление его
        ничего не меняло — мутант выживал при восемнадцати зелёных."""
        rep = self._measure(
            "# w\n\n## 2026-08-02 · цикл #85\n\nт\n"
            "\n## 2026-08-05 · цикл #90\n\nт\n",
            "# w\n\n## 2026-08-02 · цикл #85 уточнён\n\nт\n"
            "\n## 2026-08-05 · цикл #90\n\nт\n"
            "\n## 2026-08-05 · цикл #91 — новый\n\nт\n")
        self.assertEqual(rep["unmeasured"], [])
        self.assertEqual((rep["replaced"], rep["added"], rep["both"]),
                         (0, 0, 1))
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_COST_NAMED)
        self.assertIn("ОСЛАБЛЕНИЕ", line)

    def test_a_new_date_is_not_counted_at_all_because_the_name_grows_too(self):
        """Третья сцена, различающая меру от счёта правок: имя ТОЖЕ новое ⇒
        строка и имя согласны, и пара предметом разбора не является."""
        rep = self._measure(
            "# w\n\n## 2026-08-02 · цикл #85\n\nтекст\n",
            "# w\n\n## 2026-08-02 · цикл #85\n\nтекст\n"
            "\n## 2026-08-03 · цикл #86\n\nещё\n")
        self.assertEqual((rep["replaced"], rep["added"], rep["both"]), (0, 0, 0))
        self.assertEqual(rep["pairs_discriminating"], 0)
        self.assertGreater(rep["pairs_form_seen"], 0)


class AVacuousRunIsNotAGreenLight(unittest.TestCase):
    """Пара, не щупавшая разницы, свидетельством не является: первая редакция
    вердикта на этом и ошиблась, объявив `path` пригодной по 32 парам, из
    которых различающих было НОЛЬ."""

    def test_no_discriminating_pair_reads_vacuous_not_adoptable(self):
        rep = {"form": "path", "pairs": 32, "pairs_form_seen": 28,
               "pairs_discriminating": 0, "replaced": 0, "added": 0,
               "both": 0, "unmeasured": []}
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_MEASURED)
        self.assertIn("ВАКУУМНО", line)
        self.assertIn("оснований принять имя НЕТ", line)
        self.assertNotIn("принять МОЖНО", line)

    def test_a_discriminating_pair_without_silence_does_read_adoptable(self):
        """ОБРАТНАЯ ПОЛОВИНА: мера обязана УМЕТЬ сказать «можно» — иначе она
        отвечала бы «нет» всегда и формой не различала ничего."""
        rep = {"form": "path", "pairs": 32, "pairs_form_seen": 28,
               "pairs_discriminating": 3, "replaced": 3, "added": 0,
               "both": 0, "unmeasured": []}
        code, line = COST.verdict(rep)
        self.assertEqual(code, COST.EXIT_MEASURED)
        self.assertIn("принять МОЖНО", line)
        self.assertNotIn("ВАКУУМНО", line)

    def test_both_kinds_in_one_pair_count_as_silence_too(self):
        rep = {"form": "date", "pairs": 9, "pairs_form_seen": 9,
               "pairs_discriminating": 1, "replaced": 0, "added": 0,
               "both": 1, "unmeasured": []}
        self.assertEqual(COST.verdict(rep)[0], COST.EXIT_COST_NAMED)


if __name__ == "__main__":
    unittest.main()
