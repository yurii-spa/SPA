"""Батарея переписи класса «мера, слепая к КРАТНОСТИ там, где кратность значима» (ADR-1221).

Прибор — `scripts/multiset_blind_comparison_census.py`, объявленный остаток ADR-1220
(карточка `inbox-izmerit-naselenie-klassa-mnozhestvo-vmes`).

Каждый род спрашивается ЗНАЧЕНИЕМ на ПОСАЖЕННОЙ сцене, а не подстрокой (ADR-333): сцена,
где нужные слова лежат в комментарии мимо предмета, рода не получает. Три проверки
воспроизводят НАСТОЯЩИЕ дефекты формы, найденные циклом #1386 у первых редакций прибора, —
каждая краснеет на той редакции и зелена на этой.
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import sys
import tempfile

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
CENSUS = REPO_ROOT / "scripts" / "multiset_blind_comparison_census.py"


def _load():
    spec = importlib.util.spec_from_file_location("mbc_under_test", CENSUS)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mbc_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mbc():
    assert CENSUS.is_file(), f"переписи нет: {CENSUS}"
    return _load()


def _scene(mod, body: str, *, name: str = "measure.py", root: str = "scripts"):
    """Одна сцена: один файл под названным корнем. Возвращает строки поверхности."""
    with tempfile.TemporaryDirectory(prefix="mbc_scene_") as d:
        tree = pathlib.Path(d)
        (tree / root).mkdir(parents=True)
        (tree / root / name).write_text(body, encoding="utf-8")
        doc = mod.verdict(tree, (root,))
        return doc


def _only(doc, mod):
    rows = doc["comparisons"]
    assert len(rows) == 1, f"поверхность {len(rows)} вместо одной сверки: {rows}"
    return rows[0]


# ─────────────────────────── рода: по сцене на каждый ─────────────────────────

def test_unique_by_construction_is_named_when_elements_cannot_repeat(mbc):
    """Ключи словаря и слепки повторяться не могут — сверка множествами тут ВЕРНА."""
    doc = _scene(mbc, '''
def compare(left, right):
    return set(left.keys()) == set(right.keys())
''')
    assert _only(doc, mbc)["kind"] == mbc.UNIQUE_BY_CONSTRUCTION


def test_a_directory_listing_stays_in_the_upper_bound_and_that_is_deliberate(mbc):
    """Граница НАЗВАНА: обход каталога отдаёт уникальные ПУТИ, но ИМЕНА файлов из разных
    каталогов повторяются. Поэтому `FILE` не схлопывается в «уникально по построению», а
    остаётся в ВЕРХНЕЙ границе — ошибаться в сторону «ещё не исключено» безопасно, в
    сторону «чисто» нет.
    """
    doc = _scene(mbc, '''
import pathlib
def compare(root, other):
    mine = [q.name for q in pathlib.Path(root).rglob("*.py")]
    theirs = [q.name for q in pathlib.Path(other).rglob("*.py")]
    return set(mine) == set(theirs)
''')
    row = _only(doc, mbc)
    assert row["kind"] != mbc.UNIQUE_BY_CONSTRUCTION, row
    assert row["kind"] in (mbc.CANDIDATE, mbc.SUBJECT, mbc.UNMEASURED), row
    assert doc["population"]["fork"][1] == 1


def test_multiplicity_honoured_by_a_word_at_the_site(mbc):
    doc = _scene(mbc, '''
def compare(a, b):
    """Сверка идёт мультимножеством, а не множеством."""
    left = set(a.splitlines())
    right = set(b.splitlines())
    return left == right
''')
    row = _only(doc, mbc)
    assert row["kind"] == mbc.MULTIPLICITY_HONOURED
    assert "мультимножеств" in row["why"]


def test_multiplicity_honoured_by_popping_occurrences(mbc):
    doc = _scene(mbc, '''
def compare(a, b):
    left = set(a.splitlines())
    right = set(b.splitlines())
    rest = list(a.splitlines())
    for item in b.splitlines():
        if item in rest:
            rest.pop(rest.index(item))
    return left == right and not rest
''')
    assert _only(doc, mbc)["kind"] == mbc.MULTIPLICITY_HONOURED


def test_multiplicity_honoured_by_the_counter_door_without_any_word(mbc):
    """Дверь мультимножества говорит сама — слова здесь не нужны и их НЕТ в сцене."""
    doc = _scene(mbc, '''
import collections
def compare(a, b):
    return collections.Counter(a.splitlines()) == collections.Counter(b.splitlines())
''')
    row = _only(doc, mbc)
    assert row["kind"] == mbc.MULTIPLICITY_HONOURED
    assert row["doors"] == "counter|counter"
    assert "РЕАЛИЗАЦИЕЙ" in row["why"]


def test_positional_comparison_next_to_length_equality_is_honoured(mbc):
    doc = _scene(mbc, '''
def compare(a, b):
    left = a.splitlines()
    right = b.splitlines()
    return len(left) == len(right) and all(x == y for x, y in zip(left, right))
''')
    assert _only(doc, mbc)["kind"] == mbc.MULTIPLICITY_HONOURED


def test_a_comparison_inside_a_test_file_is_a_disposable_scene(mbc):
    doc = _scene(mbc, '''
def test_x(a, b):
    assert set(a.splitlines()) == set(b.splitlines()), "записи пропали"
''', name="test_something.py", root="spa_core/tests")
    assert _only(doc, mbc)["kind"] == mbc.DISPOSABLE_SCENE


def test_subject_is_a_measure_that_asks_membership_and_answers_with_a_count(mbc):
    """Нижняя граница: сайт САМ называет вопрос вопросом о членстве, а мерит счётом."""
    doc = _scene(mbc, '''
def check(text, declared):
    seen = text.splitlines()
    want = declared.splitlines()
    # перечень обязан быть целым: запись исчезла из вердикта — дефект
    return len(seen) == len(want)
''')
    row = _only(doc, mbc)
    assert row["kind"] == mbc.SUBJECT, row
    assert doc["population"]["subject"] == 1
    assert doc["code"] == mbc.EXIT_FOUND


def test_the_same_comparison_asking_magnitude_is_only_a_candidate(mbc):
    """Контроль ОБРАТНОЙ стороны: та же сверка без вопроса о членстве предметом НЕ является.

    Это и есть защита перечня `IDENTITY_WORDS` от подгонки под ответ: слово, добавленное
    ради одной живой находки, покрасило бы ЭТУ сцену, а не тихо подросло бы в числе.
    """
    doc = _scene(mbc, '''
def check(text, declared):
    seen = text.splitlines()
    want = declared.splitlines()
    # какая сторона длиннее — вопрос о ВЕЛИЧИНЕ, членство здесь ни при чём
    return len(seen) == len(want)
''')
    row = _only(doc, mbc)
    assert row["kind"] == mbc.CANDIDATE, row
    assert doc["population"]["subject"] == 0
    assert doc["population"]["fork"] == [0, 1]
    assert doc["code"] == mbc.EXIT_EMPTY


def test_unresolved_origin_is_the_third_outcome_not_a_clean_pass(mbc):
    doc = _scene(mbc, '''
def compare(left, right):
    return set(left) == set(right)
''')
    row = _only(doc, mbc)
    assert row["kind"] == mbc.UNMEASURED
    assert doc["population"]["fork"] == [0, 1], "неразобранное ОБЯЗАНО быть в верхней границе"


def test_mixed_origin_is_unmeasured_and_never_quietly_unique(mbc):
    """Смесь «уникально по построению» и «из текста» не схлопывается в «уникально»."""
    doc = _scene(mbc, '''
def compare(blob, root):
    paths = blob.splitlines()
    other = root.splitlines()
    return set(paths) == set(other)
''')
    row = _only(doc, mbc)
    assert row["kind"] == mbc.UNMEASURED
    assert "СМЕШАНО" in row["why"]


def test_the_rod_dictionary_is_closed_and_every_row_carries_a_reason(mbc):
    doc = mbc.verdict(REPO_ROOT)
    assert set(doc["counts"]) == set(mbc.KINDS)
    for row in doc["comparisons"]:
        assert row["kind"] in mbc.KINDS, row
        assert row["why"], row


# ─────────── положительные контроли на НАСТОЯЩИЕ дефекты формы #1386 ──────────

def test_arithmetic_on_two_lengths_is_not_a_set_comparison(mbc):
    """Дефект 1: `len(a) - len(b)` — АРИФМЕТИКА. Так пришли 3 ложных кандидата из 16."""
    doc = _scene(mbc, '''
def measure(line):
    stripped = line.lstrip()
    return len(line) - len(stripped)
''')
    assert doc["comparisons"] == [], doc["comparisons"]


def test_union_and_intersection_compute_a_value_and_are_not_verdicts(mbc):
    """Дефект 1б: объединение и пересечение ВЫЧИСЛЯЮТ, а не судят о потере."""
    doc = _scene(mbc, '''
def measure(a, b):
    common = set(a.splitlines()) & set(b.splitlines())
    both = set(a.splitlines()) | set(b.splitlines())
    return common, both
''')
    assert doc["comparisons"] == [], doc["comparisons"]


def test_a_helper_living_under_tests_is_a_measure_not_a_scene(mbc):
    """Дефект 2: род сцены опознаётся ИМЕНЕМ файла, а не каталогом.

    Под `tests/` живут ПОМОЩНИКИ (`_injected_clock.py`), и это производные МЕРЫ.
    """
    doc = _scene(mbc, '''
def check(text, declared):
    seen = text.splitlines()
    want = declared.splitlines()
    # запись не должна пропасть из перечня
    return len(seen) == len(want)
''', name="_helper_door.py", root="spa_core/tests")
    assert _only(doc, mbc)["kind"] == mbc.SUBJECT


def test_the_door_is_traced_through_bindings_not_only_inside_the_comparison(mbc):
    """Дефект 3, самый тяжёлый: форма `a = set(x); b = set(y); a == b` терялась ЦЕЛИКОМ.

    Поверхность тогда отвечала «сверок, написанных ОДНОЙ строкой, столько» — то есть
    подменяла класс формой записи (урок ADR-1074).
    """
    doc = _scene(mbc, '''
def compare(a, b):
    left = set(a.splitlines())
    right = set(b.splitlines())
    return left == right
''')
    row = _only(doc, mbc)
    assert row["doors"] == "set|set"
    assert row["left_origin"] == mbc.ORIGIN_TEXT and row["right_origin"] == mbc.ORIGIN_TEXT


def test_a_set_difference_over_bound_names_is_in_the_surface_too(mbc):
    """Дефект 3б: та же починка у РАЗНОСТИ множеств, иначе она «половина, оставившая второй сайт».

    Форма `a = set(x)` · `b = set(y)` · `a - b` отвечает «ЧЕГО не хватает» — это вердикт,
    и дверь у неё обязана прослеживаться по привязкам ровно как у сравнения.
    """
    doc = _scene(mbc, '''
def missing(a, b):
    mine = set(a.splitlines())
    theirs = set(b.splitlines())
    return mine - theirs
''')
    row = _only(doc, mbc)
    assert row["doors"] == "set|set"
    assert row["left_origin"] == mbc.ORIGIN_TEXT and row["right_origin"] == mbc.ORIGIN_TEXT


def test_arithmetic_over_bound_lengths_stays_out_even_through_bindings(mbc):
    """Обратная сторона: прослеживание привязок НЕ втягивает арифметику в поверхность."""
    doc = _scene(mbc, '''
def measure(line):
    whole = len(line)
    body = len(line.lstrip())
    return whole - body
''')
    assert doc["comparisons"] == [], doc["comparisons"]


# ─────────────────────────── охват — ВХОД, и исходы различимы ─────────────────

def test_the_surface_root_is_an_input_and_the_choice_is_reported(mbc):
    with tempfile.TemporaryDirectory(prefix="mbc_roots_") as d:
        tree = pathlib.Path(d)
        (tree / "scripts").mkdir()
        (tree / "other").mkdir()
        (tree / "scripts" / "m.py").write_text(
            "def f(a, b):\n    return set(a.splitlines()) == set(b.splitlines())\n",
            encoding="utf-8")
        (tree / "other" / "m.py").write_text(
            "def g(a, b):\n    return set(a.splitlines()) == set(b.splitlines())\n",
            encoding="utf-8")
        named = mbc.verdict(tree, ("other",))
        assert named["surface_roots"] == ["other"]
        assert len(named["comparisons"]) == 1
        both = mbc.verdict(tree, ("scripts", "other"))
        assert len(both["comparisons"]) == 2, "охват шире ⇒ поверхность шире"


def test_a_root_without_any_python_is_the_third_outcome(mbc):
    with tempfile.TemporaryDirectory(prefix="mbc_empty_") as d:
        tree = pathlib.Path(d)
        (tree / "landing").mkdir()
        (tree / "landing" / "page.astro").write_text("<p/>", encoding="utf-8")
        doc = mbc.verdict(tree, ("landing",))
        assert doc["status"] == mbc.UNMEASURED
        assert doc["code"] == mbc.EXIT_UNMEASURED
        assert "ни одного *.py" in doc["reason"]


def test_an_absent_root_refuses_and_does_not_answer_zero(mbc):
    with tempfile.TemporaryDirectory(prefix="mbc_absent_") as d:
        doc = mbc.verdict(d, ("nope",))
        assert doc["status"] == mbc.UNMEASURED
        assert doc["code"] == mbc.EXIT_UNMEASURED
        assert "nope" in doc["reason"]


def test_an_empty_surface_refuses_because_no_question_was_asked(mbc):
    with tempfile.TemporaryDirectory(prefix="mbc_none_") as d:
        doc = mbc.verdict(d, ())
        assert doc["code"] == mbc.EXIT_UNMEASURED
        assert "охват ПУСТ" in doc["reason"]


def test_an_unparseable_file_is_named_and_is_not_a_zero(mbc):
    with tempfile.TemporaryDirectory(prefix="mbc_bad_") as d:
        tree = pathlib.Path(d)
        (tree / "scripts").mkdir()
        (tree / "scripts" / "broken.py").write_text("def (:\n", encoding="utf-8")
        (tree / "scripts" / "ok.py").write_text(
            "def f(a, b):\n    return set(a.splitlines()) == set(b.splitlines())\n",
            encoding="utf-8")
        doc = mbc.verdict(tree, ("scripts",))
        assert [b["file"] for b in doc["files_unread"]] == [os.path.join("scripts", "broken.py")]
        assert doc["files_unread"][0]["reason"]


def test_the_cli_returns_the_verdict_code(mbc):
    with tempfile.TemporaryDirectory(prefix="mbc_cli_") as d:
        tree = pathlib.Path(d)
        (tree / "scripts").mkdir()
        (tree / "scripts" / "m.py").write_text(
            "def check(text, declared):\n"
            "    seen = text.splitlines()\n"
            "    want = declared.splitlines()\n"
            "    # запись исчезла из перечня — дефект\n"
            "    return len(seen) == len(want)\n", encoding="utf-8")
        assert mbc.main(["--repo-root", str(tree), "--surface-root", "scripts"]) == mbc.EXIT_FOUND
        (tree / "scripts" / "m.py").write_text(
            "import collections\n"
            "def check(text, declared):\n"
            "    return collections.Counter(text.splitlines()) == "
            "collections.Counter(declared.splitlines())\n", encoding="utf-8")
        assert mbc.main(["--repo-root", str(tree), "--surface-root", "scripts"]) == mbc.EXIT_EMPTY


def test_the_prober_never_writes_anything_into_the_tree_it_measures(mbc):
    with tempfile.TemporaryDirectory(prefix="mbc_ro_") as d:
        tree = pathlib.Path(d)
        (tree / "scripts").mkdir()
        f = tree / "scripts" / "m.py"
        f.write_text("def g(a, b):\n    return set(a.splitlines()) == set(b.splitlines())\n",
                     encoding="utf-8")
        before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in tree.rglob("*") if p.is_file()}
        mbc.verdict(tree, ("scripts",))
        after = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in tree.rglob("*") if p.is_file()}
        assert before == after, "прибор обязан только ЧИТАТЬ"


def test_the_verdict_names_what_it_does_not_report(mbc):
    """Названная граница есть ЧАСТЬ замера: прибор без неё читался бы как исчерпывающий."""
    doc = mbc.verdict(REPO_ROOT)
    assert doc["not_reported"], "вердикт обязан называть, чего он НЕ докладывает"
    joined = " ".join(doc["not_reported"]).lower()
    assert "дифференциальную" in joined, "дифференциальная половина метода не названа"
    assert "classify_missing_entries" in " ".join(doc["not_reported"]), \
        "граница ФОРМЫ (попарное сопоставление) не названа"


def test_the_subject_count_and_the_fork_agree_with_the_rows(mbc):
    """Число не пересчитывается заново: оно ЕСТЬ длина перечня, и это проверяется."""
    doc = mbc.verdict(REPO_ROOT)
    assert doc["population"]["subject"] == len(doc["by_kind"][mbc.SUBJECT])
    upper = doc["population"]["subject"] + sum(
        len(doc["by_kind"][k]) for k in mbc.UPPER_ONLY)
    assert doc["population"]["fork"] == [doc["population"]["subject"], upper]
