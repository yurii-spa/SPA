# -*- coding: utf-8 -*-
"""Приёмка прибора «дверь доставки читает вершину origin ПО СТРАНИЦЕ ЗА ЗОВ».

Каждая проба — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: сцена воспроизводит то состояние, ради
которого мера написана, И обратную половину, где мера обязана МОЛЧАТЬ. Мера,
никогда не видевшая настоящей поломки, — украшение
(`.claude/rules/deployment.md` § «Проверка сторожа сторожей»).

Два дефекта САМОЙ меры, найденных её первым живым прогоном и закреплённых
здесь, чтобы не вернулись:

* ``cat-file -e <sha>^{commit}`` спрашивает СУЩЕСТВОВАНИЕ коммита, а не
  страницу, — первая редакция зачла его чтением, и ЧЕТЫРЕ двери вышли
  «перечислением», не прочитав ни одной страницы;
* pathspec ``*.py`` у ``git archive`` — ОБРАЗЕЦ, а не страница; зачтённый
  страницей, он поставил пакетную по построению дверь провенанса в ПРЕДМЕТ.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPT = (Path(__file__).resolve().parents[2]
           / "scripts" / "origin_tip_read_census.py")
_SPEC = importlib.util.spec_from_file_location("origin_tip_read_census", _SCRIPT)
otrc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(otrc)

SHA = "a" * 40
OTHER = "b" * 40


# ─────────────────────────── наблюдение об ОДНОМ порождении ──────────────────

def test_a_named_revpath_is_a_named_page():
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "cat-file", "blob", f"{SHA}:docs/STATE.md"], None)
    assert (kind, paths) == ("named", ["docs/STATE.md"])


def test_the_batch_reader_names_its_pages_on_standard_input():
    """Пакетный читатель (ADR-1333) подаёт запросы СТАНДАРТНЫМ ВВОДОМ.

    Мерка, смотрящая только argv, назвала бы его перечислением — то есть
    СКРЫЛА БЫ починку, которую ADR-1333 и доставил.
    """
    payload = f"{SHA}:a.md\n{SHA}:b.md\n{SHA}:c.md\n".encode("utf-8")
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "cat-file", "--batch"], payload)
    assert kind == "named"
    assert paths == ["a.md", "b.md", "c.md"]


def test_the_batch_reader_is_seen_through_a_text_payload_too():
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "cat-file", "--batch"], f"{SHA}:a.md\n")
    assert (kind, paths) == ("named", ["a.md"])


def test_asking_whether_the_commit_exists_is_not_a_page_read():
    """ОБРАТНАЯ половина: `cat-file -e` про коммит страницей НЕ является."""
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "cat-file", "-e", SHA + "^{commit}"], None)
    assert (kind, paths) == ("not_page", [])


def test_a_pathspec_glob_is_not_a_named_page():
    """ОБРАТНАЯ половина: `archive <sha> -- '*.py'` — ОДИН зов на всю тень."""
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "archive", SHA, "--", "*.py"], None)
    assert (kind, paths) == ("enumeration", [])


def test_a_whole_tree_walk_is_enumeration():
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "ls-tree", "-r", "--name-only", SHA], None)
    assert (kind, paths) == ("enumeration", [])


def test_ls_tree_of_one_path_is_a_named_page():
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "ls-tree", SHA, "--", "docs/STATE.md"], None)
    assert (kind, paths) == ("named", ["docs/STATE.md"])


def test_a_directory_head_is_not_a_named_page():
    kind, paths = otrc.observe_spawn(
        ["git", "-C", "/t", "ls-tree", SHA, "--", "docs/journal/"], None)
    assert (kind, paths) == ("enumeration", [])


def test_a_foreign_binary_is_not_a_tip_read():
    assert otrc.observe_spawn(["python3", "-c", "1"], None) == ("not_page", [])


def test_a_foreign_binary_speaking_git_words_is_still_not_a_tip_read():
    """РАЗЛИЧАЮЩАЯ сцена: `python3 -c 1` подкоманды чтения не несёт, поэтому на
    ней снятие проверки `argv[0] == "git"` НЕЗАМЕТНО — мутация ВЫЖИЛА (первый
    прогон, M06). Чужой исполняемый ВПРАВЕ нести те же слова.
    """
    assert otrc.observe_spawn(
        ["python3", "cat-file", "blob", f"{SHA}:docs/STATE.md"],
        None) == ("not_page", [])


def test_a_git_subcommand_outside_the_reading_set_is_not_a_tip_read():
    assert otrc.observe_spawn(
        ["git", "-C", "/t", "ls-remote", "origin"], None) == ("not_page", [])


def test_a_foreign_subcommand_naming_a_path_is_still_not_a_tip_read():
    """РАЗЛИЧАЮЩАЯ сцена: `ls-remote` путей не называет ВООБЩЕ, поэтому на ней
    снятие отбора подкоманд НЕЗАМЕТНО — мутация ВЫЖИЛА (первый прогон, M05).

    `git log <sha> -- <путь>` называет путь так же, как `ls-tree <sha> -- <путь>`,
    и отличает их РОВНО отбор подкоманд. Без этой сцены отбор был бы избыточным
    гейтом по виду и несущим по сути.
    """
    assert otrc.observe_spawn(
        ["git", "-C", "/t", "log", "--oneline", SHA, "--", "docs/STATE.md"],
        None) == ("not_page", [])


def test_the_subcommand_is_read_past_the_c_flag_and_its_argument():
    """`-C <путь>` — ФЛАГ С АРГУМЕНТОМ: путь подкомандой не является."""
    assert otrc._git_subcommand(["git", "-C", "/t", "cat-file", "blob"]) == "cat-file"
    assert otrc._git_subcommand(["git", "--no-pager", "show"]) == "show"
    assert otrc._git_subcommand(["git"]) == "?"


@pytest.mark.parametrize("path,named", [
    ("docs/STATE.md", True),
    ("*.py", False),
    ("docs/?.md", False),
    ("docs/[ab].md", False),
    ("docs/journal/", False),
    ("   ", False),
    ("", False),
])
def test_what_counts_as_a_named_page(path, named):
    assert otrc._is_named_page(path) is named


# ───────────────────────────────── роды вердикта ─────────────────────────────

def test_more_spawns_than_pages_is_the_subject():
    assert otrc.verdict_for(72, 0, 36, "ok", "")[0] == "page_per_call"


def test_one_spawn_for_many_pages_is_batched():
    assert otrc.verdict_for(1, 1, 1253, "ok", "")[0] == "batched"


def test_exactly_one_page_is_unmeasured_not_batched():
    """Ось, схлопнувшая это в «пакетом», выдала бы НЕРАЗЛИЧИМОЕ за измеренное."""
    kind, why = otrc.verdict_for(1, 0, 1, "ok", "")
    assert kind == "unmeasured"
    assert "НЕРАЗЛИЧИМ" in why


def test_a_single_page_beside_a_whole_tree_walk_is_enumeration():
    assert otrc.verdict_for(1, 2, 1, "ok", "")[0] == "enumeration"


def test_a_whole_tree_walk_beside_many_named_pages_is_still_batched():
    """Порядок осей: страниц ≥ 2 разрешает вопрос РАНЬШЕ обхода.

    Двадцать первая дверь (ADR-1333) делает ровно это — один обход вершины
    (`ls-tree -r`) плюс ОДИН пакетный зов на 1253 страницы. Ось, спросившая про
    обход первой, назвала бы её «перечислением» и СКРЫЛА БЫ, что пакетный зов
    работает: «перечислением» и «пакетом» — разные ответы.
    """
    assert otrc.verdict_for(1, 1, 1253, "ok", "")[0] == "batched"


def test_no_spawn_at_all_is_a_measurement_of_zero():
    assert otrc.verdict_for(0, 0, 0, "ok", "") == ("no_tip_read", "")


def test_a_door_that_raised_is_unmeasured_with_its_own_reason():
    kind, why = otrc.verdict_for(5, 0, 5, "raised", "дверь подняла TypeError")
    assert kind == "unmeasured"
    assert "TypeError" in why


# ─────────────────────── вторая дверь порождения = НЕ ИЗМЕРЕНО ───────────────

def test_a_second_spawn_door_is_found_by_ast():
    src = "import subprocess\ndef f():\n    subprocess.Popen(['git'])\n"
    assert otrc.foreign_spawn_doors(src) == {"Popen"}


def test_counting_one_door_when_only_one_exists_is_clean():
    src = "import subprocess\ndef f():\n    subprocess.run(['git'])\n"
    assert otrc.foreign_spawn_doors(src) == set()


def test_check_output_counts_as_a_foreign_spawn_door():
    src = "import subprocess\ndef f():\n    subprocess.check_output(['git'])\n"
    assert otrc.foreign_spawn_doors(src) == {"check_output"}


# ──────────────────────────── охват дверей по AST ────────────────────────────

def test_doors_are_read_from_the_tree_not_typed():
    src = ("def enforce_delivery_two():\n    pass\n"
           "def enforce_delivery_one():\n    pass\n"
           "def helper():\n    pass\n")
    assert otrc.declared_doors(src) == ["enforce_delivery_one",
                                        "enforce_delivery_two"]


def test_a_nested_function_is_not_a_door():
    src = ("def helper():\n"
           "    def enforce_delivery_inner():\n        pass\n")
    assert otrc.declared_doors(src) == []


# ──────────────────────────────── нагрузка ───────────────────────────────────

def test_the_payload_cap_is_per_pattern_and_duplicates_are_dropped(tmp_path):
    (tmp_path / "d").mkdir()
    for i in range(5):
        (tmp_path / "d" / f"{i}.md").write_text("x", encoding="utf-8")
    got = otrc.collect_payload(tmp_path, ["d/*.md", "d/0.md"], 3)
    assert len(got) == 3
    assert len(set(got)) == 3


def test_a_pattern_matching_nothing_yields_nothing(tmp_path):
    assert otrc.collect_payload(tmp_path, ["nope/*.md"], 3) == []


# ───────────────────────────── сцена добора ──────────────────────────────────

def test_replicas_keep_the_directory_and_the_suffix(tmp_path):
    page = tmp_path / "nimbalyst-local" / "tracker"
    page.mkdir(parents=True)
    (page / "card.md").write_text("тело", encoding="utf-8")
    made, why = otrc.replica_scene(tmp_path, "nimbalyst-local/tracker/card.md", 3)
    assert why == ""
    assert len(made) == 3
    for path in made:
        p = Path(path)
        assert p.parent == page and p.suffix == ".md"
        assert p.read_text(encoding="utf-8") == "тело"
        assert otrc.REPLICA_MARK in p.name


def test_a_missing_seed_page_is_unmeasured_with_a_named_reason(tmp_path):
    made, why = otrc.replica_scene(tmp_path, "no/such.md", 2)
    assert made == []
    assert "НЕ ИЗМЕРЕН" in why


def test_top_up_without_a_scene_is_unmeasured_not_the_delivery_tree(tmp_path):
    rows = [{"door": "enforce_delivery_x", "kind": "unmeasured", "pages": 1,
             "examples": ["a.md"]}]
    out = otrc.top_up_by_replicas(tmp_path, "push_to_github.py", rows, None, 4)
    assert out["rows"] == []
    assert "НЕ ИЗМЕРЕН" in out["why"] and "ЗАПРЕЩЕНО" in out["why"]


def test_a_scene_equal_to_the_delivery_tree_is_refused(tmp_path):
    rows = [{"door": "enforce_delivery_x", "kind": "unmeasured", "pages": 1,
             "examples": ["a.md"]}]
    out = otrc.top_up_by_replicas(tmp_path, "push_to_github.py", rows,
                                  str(tmp_path), 4)
    assert out["rows"] == []
    assert "СОВПАЛА" in out["why"]


def test_top_up_takes_only_the_doors_that_read_exactly_one_page(tmp_path):
    rows = [{"door": "a", "kind": "page_per_call", "pages": 9, "examples": ["x"]},
            {"door": "b", "kind": "batched", "pages": 9, "examples": ["x"]},
            {"door": "c", "kind": "no_tip_read", "pages": 0, "examples": []},
            {"door": "d", "kind": "unmeasured", "pages": 0, "examples": []}]
    out = otrc.top_up_by_replicas(tmp_path, "m.py", rows, None, 4)
    assert out["candidates"] == []
    assert "добирать нечего" in out["why"]


def test_a_scene_without_the_delivery_module_is_unmeasured(tmp_path):
    scene = tmp_path / "scene"
    scene.mkdir()
    rows = [{"door": "enforce_delivery_x", "kind": "unmeasured", "pages": 1,
             "examples": ["a.md"]}]
    out = otrc.top_up_by_replicas(tmp_path / "tree", "push_to_github.py", rows,
                                  str(scene), 4)
    assert out["rows"] == []
    assert "нет модуля доставки" in out["why"]


# ─────────────────────────── коды возврата ───────────────────────────────────

def test_exit_code_names_the_three_outcomes_apart():
    assert otrc.exit_code_for({"outcome": "unmeasured", "why": "x"}) == 2
    assert otrc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "batched"}]}) == 0
    assert otrc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "unmeasured"}]}) == 2
    assert otrc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "page_per_call"}, {"kind": "unmeasured"}]}) == 1


def test_a_subject_found_only_by_the_top_up_still_yields_one():
    """Иначе прибор печатал бы находку и выходил НУЛЁМ — два ответа на один
    вопрос."""
    report = {"outcome": "measured", "rows": [{"kind": "batched"}],
              "replica_axis": {"rows": [{"kind": "page_per_call"}]}}
    assert otrc.exit_code_for(report) == 1


# ───────────── положительный контроль ЦЕЛОЙ меры на поддельном модуле ────────

_FAKE_DELIVERY = '''
import subprocess
SHA = "{sha}"
CWD = "{cwd}"


def pin_delivery_bytes(file_args, allow_drift=False, runner_file=None):
    return {{"taken": True}}


def _spawn(args):
    subprocess.run(["git", "-C", CWD] + args, capture_output=True)


def enforce_delivery_page_per_call(file_args: list, allow=False, runner_file=None,
                                   branch="main"):
    for path in file_args:
        _spawn(["cat-file", "blob", SHA + ":" + path])


def enforce_delivery_batched(file_args: list, allow=False, runner_file=None,
                             branch="main"):
    payload = "\\n".join(SHA + ":" + p for p in file_args)
    subprocess.run(["git", "-C", CWD, "cat-file", "--batch"],
                   input=payload.encode("utf-8"), capture_output=True)


def enforce_delivery_enumerating(file_args: list, allow=False, runner_file=None,
                                 branch="main"):
    _spawn(["ls-tree", "-r", "--name-only", SHA])


def enforce_delivery_silent(file_args: list, allow=False, runner_file=None,
                            branch="main"):
    return []


def enforce_delivery_raises(file_args: list, allow=False, runner_file=None,
                            branch="main"):
    raise RuntimeError("сцена отказа")
'''


def _fake_tree(tmp_path):
    root = tmp_path / "tree"
    (root / "pages").mkdir(parents=True)
    pages = []
    for i in range(4):
        p = root / "pages" / f"{i}.md"
        p.write_text("x", encoding="utf-8")
        pages.append(str(p))
    (root / "fake_delivery.py").write_text(
        _FAKE_DELIVERY.format(sha=SHA, cwd=str(root)), encoding="utf-8")
    return root, pages


def test_the_measure_tells_the_four_kinds_apart_on_a_fake_module(tmp_path):
    root, pages = _fake_tree(tmp_path)
    got = otrc.measure(root, "fake_delivery.py", pages)
    assert got["outcome"] == "measured", got.get("why")
    kinds = {r["door"]: r["kind"] for r in got["rows"]}
    assert kinds["enforce_delivery_page_per_call"] == "page_per_call"
    assert kinds["enforce_delivery_batched"] == "batched"
    assert kinds["enforce_delivery_enumerating"] == "enumeration"
    assert kinds["enforce_delivery_silent"] == "no_tip_read"
    assert kinds["enforce_delivery_raises"] == "unmeasured"
    per = next(r for r in got["rows"]
               if r["door"] == "enforce_delivery_page_per_call")
    assert per["spawns"] == len(pages) and per["pages"] == len(pages)
    batched = next(r for r in got["rows"]
                   if r["door"] == "enforce_delivery_batched")
    assert batched["spawns"] == 1 and batched["pages"] == len(pages)


def test_the_counting_door_is_put_back_after_the_measure(tmp_path):
    """Подмена, пережившая сцену, — дефект, даже когда она зелена (ADR-1075)."""
    root, pages = _fake_tree(tmp_path)
    before = subprocess.run
    otrc.measure(root, "fake_delivery.py", pages)
    assert subprocess.run is before


def test_a_module_with_a_second_spawn_door_turns_the_whole_measure_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    (root / "fake_delivery.py").write_text(
        _FAKE_DELIVERY.format(sha=SHA, cwd=str(root))
        + "\n\ndef helper():\n    subprocess.Popen(['git', 'status'])\n",
        encoding="utf-8")
    got = otrc.measure(root, "fake_delivery.py", pages)
    assert got["outcome"] == "unmeasured"
    assert "вторая дверь порождения" in got["why"]
    assert "НИЖНЕЙ ГРАНИЦЕЙ" in got["why"]


def test_an_unreadable_delivery_module_is_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    got = otrc.measure(root, "no_such_module.py", pages)
    assert got["outcome"] == "unmeasured"
    assert "не прочитан" in got["why"]


def test_a_module_without_a_single_door_is_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    (root / "empty.py").write_text("import subprocess\n", encoding="utf-8")
    got = otrc.measure(root, "empty.py", pages)
    assert got["outcome"] == "unmeasured"
    assert "охват пуст" in got["why"]


def test_a_module_that_will_not_import_is_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    (root / "broken.py").write_text(
        "import subprocess\nraise SystemError('сцена')\n"
        "def enforce_delivery_x(file_args: list):\n    pass\n", encoding="utf-8")
    got = otrc.measure(root, "broken.py", pages)
    assert got["outcome"] == "unmeasured"
    assert "не ввезён" in got["why"]


# ────────────────────────────── CLI, три исхода ──────────────────────────────

def _cli(args):
    proc = subprocess.run([sys.executable, str(_SCRIPT)] + args,
                          capture_output=True, text=True, timeout=600)
    return proc


def test_cli_refuses_with_two_when_the_payload_is_empty(tmp_path):
    proc = _cli(["--repo-root", str(tmp_path), "--payload", "nope/*.md",
                 "--replicas", "0"])
    assert proc.returncode == 2
    assert "НЕ ИЗМЕРЕНО" in proc.stdout
    assert "нагрузка пуста" in proc.stdout


def test_cli_refuses_with_two_when_the_payload_carries_one_page(tmp_path):
    (tmp_path / "a.md").write_text("x", encoding="utf-8")
    proc = _cli(["--repo-root", str(tmp_path), "--payload", "*.md",
                 "--replicas", "0"])
    assert proc.returncode == 2
    assert "НЕРАЗЛИЧИМЫ" in proc.stdout


def test_cli_prints_the_payload_choice_and_finds_the_subject(tmp_path):
    root, pages = _fake_tree(tmp_path)
    listing = tmp_path / "payload.txt"
    listing.write_text("\n".join(pages), encoding="utf-8")
    proc = _cli(["--repo-root", str(root), "--delivery-module",
                 "fake_delivery.py", "--payload-file", str(listing),
                 "--replicas", "0"])
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "ВХОД-СПИСОК" in proc.stdout
    assert "enforce_delivery_page_per_call" in proc.stdout
    assert "ВИЛКА населения" in proc.stdout


def test_cli_json_carries_the_same_verdict_as_the_text(tmp_path):
    root, pages = _fake_tree(tmp_path)
    listing = tmp_path / "payload.txt"
    listing.write_text("\n".join(pages), encoding="utf-8")
    proc = _cli(["--repo-root", str(root), "--delivery-module",
                 "fake_delivery.py", "--payload-file", str(listing),
                 "--replicas", "0", "--json"])
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["outcome"] == "measured"
    assert data["payload_whence"] == "ВХОД-СПИСОК"


# ─────────────── ось КОНТЕКСТА: ПРОВЕНАНС чтения, а не совпадение слова ──────
#
# До #1534 у этой оси НЕ БЫЛО В ЭТОЙ БАТАРЕЕ НИ ОДНОЙ пробы: все четырнадцать
# жили у СОСЕДА (`test_tree_index_cost_census.py`), то есть у ЧИТАТЕЛЯ оси, а
# не у её ПРОИЗВОДИТЕЛЯ. Это дословно предмет ADR-1313 («читателей 0 у трёх
# ключей из шести»), только с другой стороны: правка производителя краснила бы
# чужую батарею и МОЛЧАЛА бы в своей.

_DOOR = "enforce_delivery_x"


def _ctx(body: str) -> dict:
    return otrc.declared_context_params(body, _DOOR)


def test_the_four_reading_forms_are_each_a_door_to_the_environment():
    """Четыре формы чтения — четыре двери синтаксиса, и каждая НАЙДЕНА.

    Пропусти любую — и ответ станет НИЖНЕЙ ГРАНИЦЕЙ под видом замера: дверь,
    читающая окружение индексом, вышла бы «ничего не читает».
    """
    import ast as _ast
    forms = {
        'os.environ.get("SPA_X")': "SPA_X",
        'os.getenv("SPA_Y")': "SPA_Y",
        'os.environ["SPA_Z"]': "SPA_Z",
        '"SPA_W" in os.environ': "SPA_W",
        '"SPA_V" not in os.environ': "SPA_V",
    }
    for expr, name in forms.items():
        node = _ast.parse(f"def f():\n    return {expr}\n").body[0]
        got = otrc.env_read_names(node)
        assert got["names"] == [name], (expr, got)
        assert got["computed"] == [], (expr, got)


def test_a_mention_is_not_a_read_and_a_read_is_not_a_mention():
    """Обе половины на ОДНОЙ оси: упоминание ≠ чтение, чтение ≠ упоминание.

    Зелёная только в одну сторону, эта проба не утверждала бы ничего: мерка
    «пересечь строковые константы с перечнем» зелена на второй половине и
    ЛОЖНА на первой.
    """
    import ast as _ast
    mention = _ast.parse(
        'def f():\n'
        '    for name in ("SPA_AUTONOMOUS", "SPA_SITE_PUSH_VERIFIED"):\n'
        '        print(f"осознанный обход: {name}=1")\n').body[0]
    assert otrc.env_read_names(mention)["names"] == [], "упоминание зачтено чтением"

    read = _ast.parse(
        'def f():\n'
        '    return os.environ.get("SPA_AUTONOMOUS") == "1"\n').body[0]
    assert otrc.env_read_names(read)["names"] == ["SPA_AUTONOMOUS"]


def test_a_printed_list_of_overrides_is_context_free_not_declared():
    """Перечень обходов, который дверь ПЕЧАТАЕТ, контекстом её не делает.

    Прежняя мерка называла такую дверь ``declared`` — и прибор отказывался
    мерить её без ``--door-autonomous``, то есть краснел на ВЕРНОМ состоянии
    (урок ADR-1073). Обратная половина — ниже: та же дверь, но ЧИТАЮЩАЯ.
    """
    printed = _ctx('def enforce_delivery_x(all_files):\n'
                   '    for name in ("SPA_AUTONOMOUS",):\n'
                   '        print(name)\n'
                   '    return {"ok": True}\n')
    assert printed["state"] == "context_free", printed
    assert printed["env"] == [], printed

    reading = _ctx('def enforce_delivery_x(all_files, *, autonomous=None):\n'
                   '    if autonomous is None:\n'
                   '        autonomous = os.environ.get("SPA_AUTONOMOUS") == "1"\n'
                   '    return {"ok": autonomous}\n')
    assert reading["state"] == "declared", reading
    assert reading["env"] == ["SPA_AUTONOMOUS"], reading
    assert reading["params"] == ["autonomous"], reading


def test_an_ungoverned_variable_is_unmeasured_and_names_itself():
    """Переменная ВНЕ замкнутого перечня — третий исход, а не ``context_free``.

    Это и есть тринадцатый долг заказа G1301: ось судила ДВЕ ОБЪЯВЛЕННЫЕ
    переменные, и дверь, читающая третью, выходила «к контексту равнодушна» —
    молча и в ОПАСНУЮ сторону.
    """
    got = _ctx('def enforce_delivery_x(all_files):\n'
               '    return {"ok": os.environ.get("SPA_PUSH_ALLOW_BYTES_DRIFT") == "1"}\n')
    assert got["state"] == "unmeasured", got
    assert got["form"] == "ungoverned_env", got
    assert "SPA_PUSH_ALLOW_BYTES_DRIFT" in got["reason"], got["reason"]
    assert "НЕ ИЗМЕРЕНО" in got["reason"], got["reason"]
    assert got["ungoverned"] == ["SPA_PUSH_ALLOW_BYTES_DRIFT"], got


def test_the_reason_names_the_variable_that_is_read_not_the_one_mentioned():
    """Дверь ЧИТАЕТ одну переменную, а НАЗЫВАЕТ в тексте другую — что в отказе.

    Прежняя мерка отвечала ``declared`` с переменной ``SPA_AUTONOMOUS``, то
    есть называла НЕ ТУ, что меняет путь, и принимала бы ``--door-autonomous``
    как управляющий вход. Подменить предмет вопроса хуже, чем промолчать.
    """
    got = _ctx('def enforce_delivery_x(all_files):\n'
               '    print("SPA_AUTONOMOUS")\n'
               '    return {"ok": os.environ.get("SPA_PUSH_ALLOW_NOT_PYTHON") == "1"}\n')
    assert got["state"] == "unmeasured", got
    assert got["form"] == "ungoverned_env", got
    assert got["env"] == ["SPA_PUSH_ALLOW_NOT_PYTHON"], got
    assert "SPA_AUTONOMOUS" not in got["reason"], got["reason"]


def test_a_computed_variable_name_is_a_third_outcome_not_an_empty_set():
    """Имя, вычисляемое в рантайме: окружение ЧИТАЕТСЯ, а КАКОЕ — неизвестно.

    Пустое множество выдало бы «не измерено» за ЗАМЕР НУЛЯ — дословно дефект
    ``pyflakes`` (`.claude/rules/deployment.md` § про pid).
    """
    got = _ctx('def enforce_delivery_x(all_files):\n'
               '    for var in ("SPA_A", "SPA_B"):\n'
               '        if os.environ.get(var):\n'
               '            return {"ok": True}\n'
               '    return {"ok": False}\n')
    assert got["state"] == "unmeasured", got
    assert got["form"] == "computed_env_name", got
    assert "ВЫЧИСЛЯЕМОМУ" in got["reason"], got["reason"]

    #: Форм вычисляемого имени СТОЛЬКО ЖЕ, сколько форм чтения, и каждая —
    #: своя ветка разбора. Проверить одну значило бы оставить остальные
    #: молчащими: `os.environ[var]` и `var in os.environ` читают окружение
    #: ровно так же, и пустое множество у них — та же подмена.
    import ast as _ast
    for expr in ('os.environ.get(var)', 'os.getenv(var)', 'os.environ[var]',
                 'var in os.environ'):
        node = _ast.parse(f"def f(var):\n    return {expr}\n").body[0]
        seen = otrc.env_read_names(node)
        assert seen["names"] == [], (expr, seen)
        assert seen["computed"] == [expr], (expr, seen)


def test_reading_nothing_is_a_measurement_of_zero():
    """``context_free`` обязан оставаться ЗАМЕРОМ, а не вежливым молчанием."""
    got = _ctx('def enforce_delivery_x(all_files):\n    return {"ok": True}\n')
    assert got["state"] == "context_free", got
    assert got["env"] == [] and got["params"] == [], got


def test_a_door_absent_from_the_module_is_its_own_third_outcome():
    got = _ctx('def enforce_delivery_other(all_files):\n    return {}\n')
    assert got["state"] == "unmeasured", got
    assert got["form"] == "door_absent", got
    assert "НЕ ИЗМЕРЕНО" in got["reason"], got["reason"]


def test_the_axis_asks_provenance_through_its_single_door():
    """Разбор — ОДНОЙ дверью, и это меряется AST, а не чтением глазами.

    Своя копия правила чтения окружения означала бы, что ось пускает через
    себя ровно те формы, из-за которых понадобилась (урок ADR-1330 о тождестве
    двери). Мутация, вернувшая пересечение строковых констант, обязана
    КРАСНИТЬ эту пробу, а не только соседние.
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    fn = next(n for n in _ast.walk(_ast.parse(src))
              if isinstance(n, _ast.FunctionDef)
              and n.name == "declared_context_params")
    called = {_ast.unparse(n.func) for n in _ast.walk(fn)
              if isinstance(n, _ast.Call)}
    assert "env_read_names" in called, sorted(called)


def test_the_live_doors_keep_the_verdicts_the_measurement_found():
    """ЖИВОЙ охват: 19 дверей ``context_free`` + ``owner_gate_verdict``.

    Это ЗАМЕР (#1533, перемерен #1534 провенансом), и на нём держится вся
    правка: объяви ось двери, контекста не читающие, «не измеренными» — и она
    покрасила бы ВЕРНОЕ состояние у ВСЕГО охвата, то есть вышла бы ослаблением
    под видом починки.
    """
    module = Path(__file__).resolve().parents[2] / otrc.DEFAULT_DELIVERY_MODULE
    if not module.is_file():
        pytest.skip(f"живого модуля доставки {module} в дереве нет")
    src = module.read_text(encoding="utf-8")
    doors = otrc.declared_doors(src, ["enforce_", "mutation_window_verdict",
                                      "owner_gate_verdict",
                                      "publication_gate_verdict"])
    assert doors, "охват пуст — судить нечего"
    states = {}
    for door in doors:
        states.setdefault(otrc.declared_context_params(src, door)["state"],
                          []).append(door)
    assert set(states) <= {"context_free", "declared"}, states
    assert states.get("declared") == ["owner_gate_verdict"], states
    assert len(states.get("context_free", [])) == len(doors) - 1, states


def test_the_consumer_gets_the_new_refusal_with_its_reason():
    """``context_arguments`` обязан ПРОПУСТИТЬ новый отказ вместе с причиной.

    Читатель оси печатает ``ctx["reason"]`` и ставит строке ``unbuilt``; съешь
    его дверь аргументов — и находка стала бы `context_free` у потребителя,
    то есть починка существовала бы только внутри одной функции.
    """
    body = ('def enforce_delivery_x(all_files):\n'
            '    return {"ok": os.environ.get("SPA_PUSH_ALLOW_BYTES_DRIFT") == "1"}\n')
    got = otrc.context_arguments(body, _DOOR, {"autonomous": True})
    assert got["state"] == "unmeasured", got
    assert "SPA_PUSH_ALLOW_BYTES_DRIFT" in got["reason"], got["reason"]


# ────── ось КОНТЕКСТА, ГЛУБИНА ВОПРОСА: ВХОД, а не константа (ADR-1351) ──────
#
# До #1535 ось разбирала тело ОДНОЙ функции, то есть НОЛЬ хопов. Дверь,
# читающая контекст через МЕСТНОГО помощника, выходила `context_free` — молча
# и в ОПАСНУЮ сторону: её цена зависела бы от среды ЗОВУЩЕГО, а строка отчёта
# утверждала бы обратное. Это тот же дефект, что ADR-1349/1350, только
# найденный не у значения и не у перечня имён, а у ГЛУБИНЫ ВОПРОСА.

_HELPER_DOOR = (
    'def _ctx():\n'
    '    return os.environ.get("SPA_AUTONOMOUS") == "1"\n'
    '\n'
    'def enforce_delivery_x(all_files, *, autonomous=None):\n'
    '    if autonomous is None:\n'
    '        autonomous = _ctx()\n'
    '    return {"ok": autonomous}\n')


def test_a_read_behind_a_local_helper_is_not_context_free():
    """ПРЕДМЕТ: чтение за местным помощником — не равнодушие к контексту.

    На нулевом хопе ответ выходил ``context_free``, то есть «цена двери от
    среды не зависит» — про дверь, у которой она зависит ЦЕЛИКОМ. Обратная
    половина (помощник, который НИЧЕГО не читает) — следующей пробой: зелёная
    только в одну сторону, эта проба зачла бы находкой любого помощника.
    """
    got = _ctx(_HELPER_DOOR)
    assert got["state"] == "declared", got
    assert got["env"] == ["SPA_AUTONOMOUS"], got
    assert got["params"] == ["autonomous"], got
    assert "_ctx" in (got.get("reached") or []), got


def test_a_local_helper_that_reads_nothing_stays_context_free():
    """Обратная половина: помощник сам по себе контекстом дверь не делает.

    Объяви ось «есть помощник ⇒ не измерено» — и она покрасила бы ВЕРНОЕ
    состояние у ВСЕГО живого охвата: помощники есть у шестнадцати дверей из
    двадцати (урок ADR-1073, инв. #16).
    """
    got = _ctx('def _plain(path):\n'
               '    return path.read_bytes()\n'
               '\n'
               'def enforce_delivery_x(all_files):\n'
               '    return {"ok": bool(_plain(all_files[0]))}\n')
    assert got["state"] == "context_free", got
    assert got["env"] == [], got
    assert "_plain" in (got.get("reached") or []), got


def test_the_hop_limit_is_an_input_and_zero_reproduces_the_old_blindness():
    """Предел — ВХОД, и ноль воспроизводит прежнюю слепоту ДОСЛОВНО.

    Проба утверждает ОБЕ стороны сразу: вход действует (ноль возвращает
    прежний ответ) и умолчание его перекрывает. Останься предел константой —
    первая половина была бы незаписуемой.
    """
    blind = otrc.declared_context_params(_HELPER_DOOR, _DOOR, 0)
    assert blind["state"] == "context_free", blind
    assert blind["hops"] == 0, blind
    seeing = otrc.declared_context_params(_HELPER_DOOR, _DOOR)
    assert seeing["state"] == "declared", seeing
    assert seeing["hops"] == otrc.CONTEXT_MAX_HOPS, seeing


def test_the_default_depth_reaches_a_chain_longer_than_two():
    """Умолчание — ИЗМЕРЕННОЕ насыщение, и цепочка длиннее двух ему по зубам.

    Поставь умолчание в единицу — и дверь, читающая окружение через ТРЕТЬЕГО
    помощника, снова вышла бы ``context_free``. Насыщение живого охвата
    измерено на ЧЕТЫРЁХ хопах (местные ``def`` 263 с трёх, НАЗВАННАЯ ГРАНИЦА
    1100 с четырёх), и умолчание взято ПОЗДНЕЕ из двух.
    """
    chain = ('def _c():\n'
             '    return os.environ.get("SPA_AUTONOMOUS")\n'
             '\n'
             'def _b():\n'
             '    return _c()\n'
             '\n'
             'def _a():\n'
             '    return _b()\n'
             '\n'
             'def enforce_delivery_x(all_files, *, autonomous=None):\n'
             '    return {"ok": autonomous if autonomous is not None else _a()}\n')
    assert otrc.CONTEXT_MAX_HOPS >= 3, otrc.CONTEXT_MAX_HOPS
    assert otrc.declared_context_params(chain, _DOOR, 2)["state"] == "context_free"
    assert otrc.declared_context_params(chain, _DOOR)["state"] == "declared"


def test_a_method_call_is_not_a_local_door_even_when_the_name_coincides():
    """Зов МЕТОДА к модульным ``def`` отношения не имеет (урок ADR-1322).

    Совпадений имени метода с модульной функцией в дереве 40 051, и каждое
    такое «открытие» было бы ответом о СОВСЕМ ДРУГОЙ двери — уверенно ложным
    родом, а не пропуском.
    """
    got = _ctx('def helper():\n'
               '    return os.environ.get("SPA_AUTONOMOUS")\n'
               '\n'
               'def enforce_delivery_x(all_files, obj):\n'
               '    return {"ok": obj.helper()}\n')
    assert got["state"] == "context_free", got
    assert "helper" not in (got.get("reached") or []), got
    assert "obj.helper" in (got.get("blocked") or []), got


def test_the_boundary_is_named_not_swallowed():
    """Граница охвата НАЗЫВАЕТСЯ: ``context_free`` есть ответ В ПРЕДЕЛАХ хопа.

    Съешь границу — и «чтения нет в пределах охвата» стало бы читаться как
    «нет нигде», то есть НИЖНЯЯ ГРАНИЦА под видом замера. Дословно тот же
    дефект, который ось и чинит, только этажом выше.
    """
    got = _ctx('from helpers import imported_ctx\n'
               '\n'
               'def enforce_delivery_x(all_files):\n'
               '    return {"ok": imported_ctx()}\n')
    assert got["state"] == "context_free", got
    assert "imported_ctx" in (got.get("blocked") or []), got


def test_mutual_recursion_does_not_hang_the_axis():
    """Взаимный зов не открывается второй раз — иначе ось не вернулась бы.

    Положительный контроль на обход, а не на вердикт: без памяти открытых
    имён проба висла бы, и висла бы ТИХО.
    """
    got = _ctx('def _p():\n'
               '    return _q()\n'
               '\n'
               'def _q():\n'
               '    return _p() or os.environ.get("SPA_AUTONOMOUS")\n'
               '\n'
               'def enforce_delivery_x(all_files, *, autonomous=None):\n'
               '    return {"ok": autonomous if autonomous is not None else _p()}\n')
    assert got["state"] == "declared", got
    assert sorted(got["reached"]) == ["_p", "_q"], got


def test_the_carrier_of_an_ungoverned_name_is_named():
    """НОСИТЕЛЬ имени назван: починку ищут там, где чтение, а не в теле двери.

    Переменную читает помощник, и отчёт, назвавший только дверь, послал бы
    читателя в функцию, где чтения нет ни одного.
    """
    got = _ctx('def _rogue():\n'
               '    return os.environ.get("SPA_PUSH_ALLOW_BYTES_DRIFT") == "1"\n'
               '\n'
               'def enforce_delivery_x(all_files):\n'
               '    return {"ok": _rogue()}\n')
    assert got["state"] == "unmeasured", got
    assert got["form"] == "ungoverned_env", got
    assert "SPA_PUSH_ALLOW_BYTES_DRIFT" in got["reason"], got["reason"]
    assert "_rogue" in got["reason"], got["reason"]


def test_a_computed_name_behind_a_helper_is_still_the_third_outcome():
    """Вычисляемое имя за помощником — тот же ТРЕТИЙ исход, с носителем.

    Пустое множество здесь выдало бы «не измерено» за ЗАМЕР НУЛЯ (дословно
    урок ``pyflakes``), и хоп этого не меняет.
    """
    got = _ctx('def _pick(var):\n'
               '    return os.environ.get(var)\n'
               '\n'
               'def enforce_delivery_x(all_files, var):\n'
               '    return {"ok": _pick(var)}\n')
    assert got["state"] == "unmeasured", got
    assert got["form"] == "computed_env_name", got
    assert "_pick" in got["reason"], got["reason"]


def test_the_reach_is_measured_on_the_live_doors_and_is_not_a_vacuum():
    """«Роста имён нет» — ЗАМЕР только если хопы кого-то ОТКРЫЛИ.

    Открой они ноль помощников, та же строка отчёта не утверждала бы ничего
    (урок «ветка третьего исхода может быть НЕДОСТИЖИМА»). Поэтому число
    открытых помощников проверяется ОТДЕЛЬНО от вердикта.
    """
    module = Path(__file__).resolve().parents[2] / otrc.DEFAULT_DELIVERY_MODULE
    if not module.is_file():
        pytest.skip(f"живого модуля доставки {module} в дереве нет")
    src = module.read_text(encoding="utf-8")
    doors = otrc.declared_doors(src, ["enforce_", "mutation_window_verdict",
                                      "owner_gate_verdict",
                                      "publication_gate_verdict"])
    assert doors, "охват пуст — судить нечего"
    opened = {d: otrc.declared_context_params(src, d).get("reached") or []
              for d in doors}
    assert sum(len(v) for v in opened.values()) > 0, opened
    assert sum(1 for v in opened.values() if v) >= 2, opened
    #: И ни одна из открытых дверей НЕ ДОБАВИЛА имени — это и есть ЗАМЕР НУЛЯ
    #: населения формы, а не её отсутствие.
    for door in doors:
        blind = set(otrc.declared_context_params(src, door, 0).get("env") or [])
        seeing = set(otrc.declared_context_params(src, door).get("env") or [])
        assert blind == seeing, (door, blind, seeing)


def test_the_reach_is_asked_through_its_single_door():
    """Хоп спрашивается ЕДИНСТВЕННОЙ дверью ``context_reach`` — меряется AST.

    Своя копия обхода означала бы, что ось пускает через себя ровно те формы,
    из-за которых понадобилась (зов метода, рекурсия, граница).
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    fn = next(n for n in _ast.walk(_ast.parse(src))
              if isinstance(n, _ast.FunctionDef)
              and n.name == "declared_context_params")
    called = {_ast.unparse(n.func) for n in _ast.walk(fn)
              if isinstance(n, _ast.Call)}
    assert "context_reach" in called, sorted(called)


def test_the_consumer_passes_the_depth_through(tmp_path):
    """``context_arguments`` ПРОПУСКАЕТ глубину — иначе починка жила бы в одной функции.

    Читатель оси зовёт именно его; съешь проброс — и дверь, читающая контекст
    через помощника, снова вышла бы ``context_free`` у ПОТРЕБИТЕЛЯ, а находка
    осталась бы видна только в батарее производителя.
    """
    blind = otrc.context_arguments(_HELPER_DOOR, _DOOR, None, 0)
    assert blind["state"] == "context_free", blind
    seeing = otrc.context_arguments(_HELPER_DOOR, _DOOR, None)
    assert seeing["state"] == "unmeasured", seeing
    assert "НЕ НАЗВАН" in seeing["reason"] or "не назван" in seeing["reason"], \
        seeing["reason"]


def test_the_declarable_parameters_belong_to_the_door_not_the_helper():
    """Параметр, которым контекст ПЕРЕДАЮТ, есть параметр ДВЕРИ.

    Собери их и у помощников — и прибор доложил бы «вход объявлен» про дверь,
    которой передать нечего: зов идёт в дверь, а не в её внутренности.
    """
    got = _ctx('def _ctx(*, autonomous=None):\n'
               '    if autonomous is None:\n'
               '        autonomous = os.environ.get("SPA_AUTONOMOUS") == "1"\n'
               '    return autonomous\n'
               '\n'
               'def enforce_delivery_x(all_files):\n'
               '    return {"ok": _ctx()}\n')
    assert got["state"] == "declared", got
    assert got["env"] == ["SPA_AUTONOMOUS"], got
    assert got["params"] == [], got
