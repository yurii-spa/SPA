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

import ast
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


# ---------------------------------------------------------------------------
# ОСЬ ВВОЗА (ADR-1352, ШЕСТНАДЦАТЫЙ долг G1303)
#
# `context_reach` раскрывает хоп ПО ИМЕНИ внутри ОДНОГО модуля, поэтому
# помощник, ВВЕЗЁННЫЙ импортом, за собой не открывался: он попадал в `blocked`
# и там НАЗЫВАЛСЯ — то есть предел был объявлен вслух и НИКОГДА не перемерен.
# Цена предела у этого охвата не теоретическая: каждая дверь доставки ввозит
# прибор-помощника `spec_from_file_location` ПРЯМО В ТЕЛЕ (ADR-796), и прочитай
# такой помощник `os.environ`, путь двери зависел бы от среды ЦЕЛИКОМ, а ось
# отвечала бы `context_free`.
#
# Пробы ОСИ живут У ЕЁ ПРОИЗВОДИТЕЛЯ (заказ G1303 п. 20), то есть здесь;
# у читателя судится ровно ПРОВОДКА входа.

_LOADER = (
    'HELPER_REL = "scripts/helper_x.py"\n'
    '\n'
    '\n'
    'def _load_helper(runner_file=None):\n'
    '    import importlib.util as _ilu\n'
    '    base = Path(os.path.abspath(runner_file or __file__)).parent\n'
    '    path = base / HELPER_REL\n'
    '    spec = _ilu.spec_from_file_location("_helper_for_gate", path)\n'
    '    mod = _ilu.module_from_spec(spec)\n'
    '    spec.loader.exec_module(mod)\n'
    '    return mod, None\n'
    '\n'
    '\n'
    'def enforce_delivery_x(all_files):\n'
    '    mod, why = _load_helper()\n'
    '    if mod is None:\n'
    '        return {"state": "unmeasured", "why": why}\n'
    '    return {"ok": bool(mod.verdict(all_files))}\n')


def _imp(tmp_path, helper_src, module_src=_LOADER, rel="scripts/helper_x.py",
         **kw):
    """Сцена: дерево с модулем доставки и ВВЕЗЁННЫМ помощником."""
    target = tmp_path / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(helper_src, encoding="utf-8")
    return otrc.declared_context_params(module_src, _DOOR, root=tmp_path, **kw)


_READING_HELPER = ('import os\n'
                   '\n'
                   '\n'
                   'def verdict(files):\n'
                   '    return os.environ.get("SPA_AUTONOMOUS") == "1"\n')

_QUIET_HELPER = ('import os\n'
                 '\n'
                 '\n'
                 'def verdict(files):\n'
                 '    return bool(files)\n')


def test_a_read_behind_an_imported_helper_is_not_context_free(tmp_path):
    """ПРЕДМЕТ: чтение за ВВЕЗЁННЫМ помощником — не равнодушие к контексту.

    На предыдущем пределе (хоп только по МЕСТНЫМ ``def``) ответ выходил
    ``context_free``, то есть «цена двери от среды не зависит» — про дверь, у
    которой она зависит ЦЕЛИКОМ. Обратная половина (помощник, который НИЧЕГО
    не читает) — следующей пробой: зелёная только в одну сторону, эта проба
    зачла бы находкой любой ввоз.
    """
    got = _imp(tmp_path, _READING_HELPER)
    assert got["state"] == "declared", got
    assert got["env"] == ["SPA_AUTONOMOUS"], got
    #: НОСИТЕЛЬ несёт АДРЕС ПОМОЩНИКА, а не имя местной функции: иначе
    #: починку искали бы в модуле доставки, где чтения нет ни одного.
    assert got["carriers"]["SPA_AUTONOMOUS"] == "scripts/helper_x.py::verdict", \
        got["carriers"]
    assert got["import_axis"]["asked"] is True, got["import_axis"]


def test_an_imported_helper_that_reads_nothing_stays_context_free(tmp_path):
    """Обратная половина: ВВОЗ сам по себе контекстом дверь не делает.

    Объяви ось «есть ввоз ⇒ не измерено» — и она покрасила бы ВЕРНОЕ
    состояние у ВСЕГО живого охвата: ввоз есть у одиннадцати дверей доставки
    из двадцати (урок ADR-1073, инв. #16).
    """
    got = _imp(tmp_path, _QUIET_HELPER)
    assert got["state"] == "context_free", got
    assert got["env"] == [], got
    #: И при этом помощник РАСКРЫТ — иначе «чтений нет» не утверждало бы
    #: ничего (урок «ветка третьего исхода может быть НЕДОСТИЖИМА»).
    assert got["import_axis"]["carriers"], got["import_axis"]
    assert got["import_axis"]["carriers"][0]["rel"] == "scripts/helper_x.py", \
        got["import_axis"]


def test_the_import_hop_limit_is_an_input_and_zero_reproduces_the_old_blindness(
        tmp_path):
    """Предел ВВОЗА — ВХОД, и ноль воспроизводит прежнюю слепоту ДОСЛОВНО.

    Проба утверждает ОБЕ стороны сразу: вход действует (ноль возвращает
    прежний ответ) и умолчание его перекрывает. Останься предел константой —
    первая половина была бы незаписуемой.
    """
    blind = _imp(tmp_path, _READING_HELPER, import_hops=0)
    assert blind["state"] == "context_free", blind
    assert blind["import_axis"]["asked"] is False, blind["import_axis"]
    assert "НЕ ИЗМЕРЕНО" in blind["import_axis"]["why"], blind["import_axis"]
    seeing = _imp(tmp_path, _READING_HELPER)
    assert seeing["state"] == "declared", seeing
    assert seeing["import_axis"]["hops"] == otrc.IMPORT_MAX_HOPS, seeing


def test_an_unnamed_root_is_a_third_outcome_not_an_empty_set():
    """КОРЕНЬ не назван ⇒ ``asked=False`` с причиной, а не «чтений нет».

    Байты ввезённого помощника лежат на диске. Ответь ось пустым множеством —
    и молчание стало бы неотличимо от замера нуля ровно там, где предмет и
    живёт (инв. #17).
    """
    got = otrc.declared_context_params(_LOADER, _DOOR)
    assert got["state"] == "context_free", got
    axis = got["import_axis"]
    assert axis["asked"] is False, axis
    assert axis["carriers"] == [], axis
    assert "корень" in axis["why"].lower(), axis["why"]
    assert "НЕ ИЗМЕРЕНО" in axis["why"], axis["why"]


def test_a_helper_that_is_not_on_disk_is_named_not_swallowed(tmp_path):
    """Помощника нет на диске ⇒ ``unresolved`` с причиной, а не тишина.

    Проглоти ось такой ввоз — и «чтений нет» означало бы «файла нет», то есть
    третий исход выдал бы себя за первый.
    """
    got = otrc.declared_context_params(_LOADER, _DOOR, root=tmp_path)
    axis = got["import_axis"]
    assert axis["asked"] is True, axis
    assert axis["carriers"] == [], axis
    assert len(axis["unresolved"]) == 1, axis
    assert axis["unresolved"][0]["loader"] == "_load_helper", axis
    assert "НЕ ИЗМЕРЕНО" in axis["unresolved"][0]["why"], axis


def test_an_address_the_parser_cannot_assemble_is_named(tmp_path):
    """Адрес ввоза собран НЕ ИЗ КОНСТАНТ ⇒ ``unresolved``, а не путь-половинка.

    Собери ось путь наполовину — и она прочитала бы ЧУЖОЙ файл, доложив о нём
    как о помощнике этой двери.
    """
    dynamic = _LOADER.replace("    path = base / HELPER_REL\n",
                              "    path = base / pick_name(all_files)\n", 1)
    got = otrc.declared_context_params(dynamic, _DOOR, root=tmp_path)
    axis = got["import_axis"]
    assert axis["carriers"] == [], axis
    assert len(axis["unresolved"]) == 1, axis
    assert "pick_name" in axis["unresolved"][0]["why"], axis


def test_the_weak_axis_is_an_upper_bound_and_does_not_move_the_verdict(tmp_path):
    """Слабая ось ВЕРХНЯЯ и вердиктом НЕ движет — иначе краснело бы верное.

    ``main()`` прибора читает окружение законно и дверью НЕ ЗОВЁТСЯ. Пусти
    слабую ось в вердикт — и ось потребовала бы ``--door-autonomous`` у двери,
    чей путь от среды не зависит (урок ADR-1073).
    """
    helper = ('import os\n'
              '\n'
              '\n'
              'def verdict(files):\n'
              '    return bool(files)\n'
              '\n'
              '\n'
              'def main(argv=None):\n'
              '    return os.environ.get("SPA_AUTONOMOUS") == "1"\n')
    got = _imp(tmp_path, helper)
    assert got["state"] == "context_free", got
    carrier = got["import_axis"]["carriers"][0]
    assert carrier["subject"] == {}, carrier
    assert carrier["weak"] == {"SPA_AUTONOMOUS": "scripts/helper_x.py"}, carrier
    assert carrier["called"] == ["verdict"], carrier


def test_a_read_behind_the_helpers_own_helper_is_still_found(tmp_path):
    """Внутри помощника чтение собирается ЕГО ЖЕ местным хопом.

    Иначе ``verdict``, вынесший чтение в свой ``_ctx``, дал бы ТОТ ЖЕ
    молчаливый ноль, который ADR-1351 снял у двери, — только на хоп дальше.
    """
    helper = ('import os\n'
              '\n'
              '\n'
              'def _ctx():\n'
              '    return os.environ.get("SPA_AUTONOMOUS") == "1"\n'
              '\n'
              '\n'
              'def verdict(files):\n'
              '    return _ctx() and bool(files)\n')
    got = _imp(tmp_path, helper)
    assert got["state"] == "declared", got
    assert got["carriers"]["SPA_AUTONOMOUS"] == "scripts/helper_x.py::_ctx", \
        got["carriers"]


def test_the_address_is_resolved_through_module_level_constants(tmp_path):
    """Адрес собран из МОДУЛЬНОЙ константы — и это несущая половина.

    Живые двери почти никогда не набирают путь литералом целиком
    (``base / BOARD_STATUS_CENSUS_REL``). Не разреши ось константу — и
    одиннадцать живых ввозов остались бы НЕ ИЗМЕРЕННЫМИ при названном адресе.
    """
    assert "HELPER_REL" in _LOADER, "сцена утратила модульную константу"
    got = _imp(tmp_path, _READING_HELPER)
    assert got["import_axis"]["carriers"][0]["rel"] == "scripts/helper_x.py", \
        got["import_axis"]
    #: Обратная половина: литеральный путь тоже собирается.
    literal = _LOADER.replace("    path = base / HELPER_REL\n",
                              '    path = base / "scripts" / "helper_x.py"\n', 1)
    got2 = otrc.declared_context_params(literal, _DOOR, root=tmp_path)
    assert got2["import_axis"]["carriers"][0]["rel"] == "scripts/helper_x.py", \
        got2["import_axis"]


def test_the_import_axis_is_asked_through_its_single_door():
    """Ввоз спрашивается ЕДИНСТВЕННОЙ дверью ``import_reach`` — меряется AST.

    Своя копия разбора означала бы, что ось пускает через себя ровно те формы,
    из-за которых понадобилась (модульная константа, локальная привязка,
    отсутствующий файл).
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    fn = next(n for n in _ast.walk(_ast.parse(src))
              if isinstance(n, _ast.FunctionDef)
              and n.name == "declared_context_params")
    called = {_ast.unparse(n.func) for n in _ast.walk(fn)
              if isinstance(n, _ast.Call)}
    assert "import_reach" in called, sorted(called)


def test_the_tally_is_one_door_and_the_consumer_does_not_recount():
    """Сводку оси считает ОДНА дверь ``import_axis_tally``.

    Считай её читатель сам — мест, производящих это число, стало бы два, и
    разойдись они, «помощников 0» у одного читалось бы замером нуля.
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    fn = next(n for n in _ast.walk(_ast.parse(src))
              if isinstance(n, _ast.FunctionDef)
              and n.name == "context_arguments")
    called = {_ast.unparse(n.func) for n in _ast.walk(fn)
              if isinstance(n, _ast.Call)}
    assert "import_axis_tally" in called, sorted(called)


def test_the_consumer_passes_the_root_and_the_import_depth_through(tmp_path):
    """``context_arguments`` ПРОПУСКАЕТ корень и глубину ввоза.

    Съешь проброс — и дверь, читающая контекст через ВВЕЗЁННОГО помощника,
    снова вышла бы ``context_free`` у ПОТРЕБИТЕЛЯ, а находка осталась бы видна
    только в батарее производителя (урок ADR-1351).
    """
    target = tmp_path / "scripts" / "helper_x.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_READING_HELPER, encoding="utf-8")
    blind = otrc.context_arguments(_LOADER, _DOOR, None, None, tmp_path, 0)
    assert blind["state"] == "context_free", blind
    seeing = otrc.context_arguments(_LOADER, _DOOR, None, None, tmp_path)
    assert seeing["state"] == "unmeasured", seeing
    assert "SPA_AUTONOMOUS" in seeing["reason"], seeing["reason"]
    #: И сводка едет читателю НА КАЖДОМ исходе, а не остаётся у производителя:
    #: не поехала бы — читатель напечатал бы «ось НЕ СПРОШЕНА, причина не
    #: названа», то есть СВОЮ немоту под именем оси. Исход, на котором сводки
    #: нет, и есть та дыра (найдена этой пробой на первом же прогоне).
    assert blind["imports"]["asked"] is False, blind["imports"]
    assert seeing["imports"]["helpers"] == 1, seeing["imports"]
    #: Третий исход СОСЕДА (контекст назван, а дверь параметра не объявляет)
    #: сводку несёт тоже.
    named = otrc.context_arguments(_LOADER, _DOOR, {"autonomous": True}, None,
                                   tmp_path)
    assert named["state"] == "unmeasured", named
    assert named["imports"]["helpers"] == 1, named["imports"]


def test_the_import_axis_on_the_live_doors_is_a_measured_zero_not_a_vacuum():
    """Живой охват: предмет НОЛЬ, и это ЗАМЕР — помощники РАСКРЫТЫ.

    Раскрой ось ноль помощников, та же строка отчёта не утверждала бы ничего.
    Поэтому число раскрытых помощников проверяется ОТДЕЛЬНО от вердикта, а
    обе оси — ОТДЕЛЬНО друг от друга.
    """
    root = Path(__file__).resolve().parents[2]
    module = root / otrc.DEFAULT_DELIVERY_MODULE
    if not module.is_file():
        pytest.skip(f"живого модуля доставки {module} в дереве нет")
    src = module.read_text(encoding="utf-8")
    doors = otrc.declared_doors(src, ["enforce_", "mutation_window_verdict",
                                      "owner_gate_verdict",
                                      "publication_gate_verdict"])
    assert doors, "охват пуст — судить нечего"
    tallies = {d: otrc.import_axis_tally(
        otrc.declared_context_params(src, d, root=root)["import_axis"])
        for d in doors}
    opened = sum(t["helpers"] for t in tallies.values())
    assert opened > 0, tallies
    assert sum(1 for t in tallies.values() if t["helpers"]) >= 2, tallies
    #: ПРЕДМЕТ равен нулю, и ЭТО измерение: ни один раскрытый помощник не
    #: добавил двери ни одного имени.
    assert sum(t["subject"] for t in tallies.values()) == 0, tallies
    for door in doors:
        blind = set(otrc.declared_context_params(
            src, door, root=root, import_hops=0).get("env") or [])
        seeing = set(otrc.declared_context_params(
            src, door, root=root).get("env") or [])
        assert blind == seeing, (door, blind, seeing)


def test_a_partly_resolvable_address_is_not_assembled_halfway(tmp_path):
    """Адрес, собравшийся НАПОЛОВИНУ, — тоже ``unresolved``, а не путь.

    ⚠️ **Сцена дописана по ВЫЖИВШЕЙ мутации** (#1536, M04): прежняя проба
    давала адрес из ОДНОГО неразрешимого сегмента, и мутация «пропустить
    сегмент вместо отказа» на ней ВЫЖИВАЛА — пропустив единственный сегмент,
    она приходила к пустому списку и отказывала по другой причине, то есть
    сцена не РАЗЛИЧАЛА две реализации (урок «мутация без различающей сцены
    выживает»).

    Различает их адрес, у которого ГОЛОВА собирается, а ХВОСТ нет: пропусти
    ось хвост — и она прочитала бы `scripts/`, то есть ЧУЖОЙ путь, и назвала
    бы его помощником этой двери. Причина обязана остаться «разбором не
    собран» и назвать нераспознанное выражение.
    """
    (tmp_path / "scripts").mkdir(parents=True, exist_ok=True)
    partial = _LOADER.replace(
        "    path = base / HELPER_REL\n",
        '    path = base / "scripts" / pick_name(all_files)\n', 1)
    got = otrc.declared_context_params(partial, _DOOR, root=tmp_path)
    axis = got["import_axis"]
    assert axis["carriers"] == [], axis
    assert len(axis["unresolved"]) == 1, axis
    why = axis["unresolved"][0]["why"]
    assert "разбором не собран" in why, why
    assert "pick_name" in why, why
    #: И именно ЭТО отличает отказ разбора от отказа чтения: прочитай ось
    #: `scripts/`, причина сменилась бы на «не прочитан».
    assert "не прочитан" not in why, why


# ───────────────────── ФОРМА ВВОЗА — ось, которой не было (ADR-1353) ─────────

_STDLIB_IMPORTER = _LOADER.replace(
    'def enforce_delivery_x(all_files):\n'
    '    mod, why = _load_helper()\n',
    'def enforce_delivery_x(all_files):\n'
    '    import fnmatch\n'
    '    from collections import Counter\n'
    '    mod, why = _load_helper()\n', 1)

_TREE_IMPORTER = _LOADER.replace(
    'def enforce_delivery_x(all_files):\n'
    '    mod, why = _load_helper()\n',
    'def enforce_delivery_x(all_files):\n'
    '    import scripts.helper_x\n'
    '    mod, why = _load_helper()\n', 1)


def test_an_unopened_import_form_is_named_not_swallowed(tmp_path):
    """Форма ввоза, которую ось НЕ раскрывает, НАЗЫВАЕТСЯ.

    До ADR-1353 ось следовала РОВНО одной форме
    (:data:`otrc.OPENED_IMPORT_FORM`), а ``import X`` / ``from X import f`` в
    теле двери не судились ВОВСЕ. Дверь, ввёзшая помощника любой из них,
    получала ``context_free`` — «путь двери от среды не зависит» — не потому,
    что измерено, а потому, что ось этой формы НЕ ВИДЕЛА.

    Сцена: дверь ввозит ТОЛЬКО stdlib. Ось обязана их НАЗВАТЬ — и обязана
    НЕ объявить долгом: байтов в дереве у них нет, читать нечего, и «не
    раскрыт» про них есть ЗАМЕР.
    """
    got = _imp(tmp_path, _QUIET_HELPER, module_src=_STDLIB_IMPORTER)
    axis = got["import_axis"]
    assert axis["asked"] is True, axis
    names = {(u["form"], u["name"]) for u in axis["unopened"]}
    assert ("import", "fnmatch") in names, names
    assert ("from..import", "collections") in names, names
    assert ("from..import", "collections.Counter") in names, names
    #: Обратная половина: ни одно stdlib-имя НЕ ушло в долг.
    assert axis["unresolved"] == [], axis["unresolved"]


def test_an_import_resolving_into_the_tree_is_unmeasured_not_a_named_kind(tmp_path):
    """Имя, РАЗРЕШАЮЩЕЕСЯ в файл дерева, — НЕ ИЗМЕРЕНО, а не названный род.

    Обратная половина пробы выше, и схлопывать их нельзя: байты помощника,
    лежащего В ДЕРЕВЕ, могли бы читать окружение, и ответить за них «чтений
    нет» значило бы выдать немоту за ЗАМЕР НУЛЯ. Причина обязана назвать
    РАЗРЕШЁННЫЙ путь — иначе починить отказ было бы не по чему.
    """
    got = _imp(tmp_path, _READING_HELPER, module_src=_TREE_IMPORTER)
    axis = got["import_axis"]
    assert axis["asked"] is True, axis
    whys = [u["why"] for u in axis["unresolved"]]
    assert len(whys) == 1, axis["unresolved"]
    assert "scripts/helper_x.py" in whys[0], whys
    assert "НЕ ИЗМЕРЕНО" in whys[0], whys
    #: Путь назван ОТНОСИТЕЛЬНО дерева замера. Абсолютный говорил бы о
    #: машине, на которой запущен прибор, — а вопрос задан о ДЕРЕВЕ.
    assert str(tmp_path) not in whys[0], whys
    #: И имя НЕ числится одновременно названным родом: родов два, и один
    #: ввоз принадлежит РОВНО одному из них.
    assert ("import", "scripts.helper_x") not in {
        (u["form"], u["name"]) for u in axis["unopened"]}, axis["unopened"]


def test_the_form_axis_asks_the_measured_tree_not_the_probers_sys_path(tmp_path):
    """Разрешение имени спрашивает ДЕРЕВО ЗАМЕРА, а не ``sys.path`` прибора.

    Эта сцена и есть различающая: ``os`` импортируем на ЛЮБОЙ машине, а в
    дереве замера его нет — значит ``unopened`` (ЗАМЕР). Положи рядом файл
    ``os.py`` В ДЕРЕВО, и тот же самый ввоз обязан стать ``unresolved``:
    ответ поменялся от ДЕРЕВА, а не от машины.

    Спроси мера ``importlib.util.find_spec`` или ``sys.modules`` — оба ответа
    были бы ОДИНАКОВЫ в обеих половинах, то есть о машине прибора, а не о
    дереве, о котором задан вопрос (дефект «усечённый клон», поправка #1031).
    """
    importer = _LOADER.replace(
        'def enforce_delivery_x(all_files):\n',
        'def enforce_delivery_x(all_files):\n    import os\n', 1)
    before = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    assert ("import", "os") in {(u["form"], u["name"])
                                for u in before["unopened"]}, before
    assert before["unresolved"] == [], before

    (tmp_path / "os.py").write_text("x = 1\n", encoding="utf-8")
    after = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    assert ("import", "os") not in {(u["form"], u["name"])
                                    for u in after["unopened"]}, after
    assert any("os.py" in u["why"] for u in after["unresolved"]), after


def test_a_computed_import_name_is_a_third_outcome(tmp_path):
    """Имя ввоза, ВЫЧИСЛЯЕМОЕ в рантайме, — третий исход, не пустота.

    ``import_module(var)`` ввозит по-настоящему, но ЧТО именно — разбором не
    узнать. Вернуть здесь «ничего не ввезено» значило бы выдать «не измерено»
    за ЗАМЕР НУЛЯ (инв. #17), дословно порядок :func:`otrc.env_read_names`.
    """
    importer = _LOADER.replace(
        'def enforce_delivery_x(all_files):\n',
        'def enforce_delivery_x(all_files):\n'
        '    import importlib\n'
        '    importlib.import_module(all_files[0])\n', 1)
    axis = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    computed = [u["why"] for u in axis["unresolved"] if "ВЫЧИСЛЯЕТСЯ" in u["why"]]
    assert len(computed) == 1, axis["unresolved"]
    assert "all_files[0]" in computed[0], computed
    #: Обратная половина: НАЗВАННОЕ константой имя вычисляемым НЕ становится.
    named = _imp(tmp_path, _QUIET_HELPER, module_src=_LOADER.replace(
        'def enforce_delivery_x(all_files):\n',
        'def enforce_delivery_x(all_files):\n'
        '    import importlib\n'
        '    importlib.import_module("fnmatch")\n', 1))["import_axis"]
    assert not [u for u in named["unresolved"] if "ВЫЧИСЛЯЕТСЯ" in u["why"]], named
    assert ("importlib.import_module", "fnmatch") in {
        (u["form"], u["name"]) for u in named["unopened"]}, named


def test_a_relative_import_is_unmeasured_with_its_own_reason(tmp_path):
    """Относительный ввоз без пакетного контекста — НЕ ИЗМЕРЕНО с ПРИЧИНОЙ.

    ``from . import x`` разрешить разбором нечем: какой пакет окажется
    родителем, знает только импортёр в рантайме. Молча отправить такой ввоз
    в ``unopened`` значило бы назвать ЗАМЕРОМ то, что не измерялось.
    """
    importer = _LOADER.replace(
        'def enforce_delivery_x(all_files):\n',
        'def enforce_delivery_x(all_files):\n    from . import neighbour\n', 1)
    axis = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    rel = [u["why"] for u in axis["unresolved"] if "относительный" in u["why"]]
    assert len(rel) == 1, axis["unresolved"]
    assert "уровня 1" in rel[0], rel
    assert "neighbour" not in {u["name"] for u in axis["unopened"]}, axis


def test_the_tally_counts_names_not_lines(tmp_path):
    """Сводка считает ПАРУ ``(форма, имя)``, а не строки ввоза.

    Один и тот же ``import fnmatch`` стои́т и в двери, и в её местном
    помощнике. Считай сводка СТРОКИ — она доложила бы о числе МЕСТ под видом
    числа ИМЁН, и «ввозов стало вдвое больше» читалось бы как рост класса.
    """
    importer = _STDLIB_IMPORTER.replace(
        'def _load_helper(runner_file=None):\n',
        'def _load_helper(runner_file=None):\n    import fnmatch\n', 1)
    axis = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    tally = otrc.import_axis_tally(axis)
    lines = [u for u in axis["unopened"] if u["name"] == "fnmatch"]
    assert len(lines) == 2, lines                 # ДВА места
    assert tally["unopened"] == len({(u["form"], u["name"])
                                     for u in axis["unopened"]}), tally
    assert len({u["where"] for u in lines}) == 2, lines   # и места РАЗНЫЕ


def test_an_unasked_axis_reports_no_named_kinds_either(tmp_path):
    """Корень НЕ НАЗВАН ⇒ названных родов тоже НЕТ, а не «их ноль».

    Ветка ``asked=False`` обязана остаться ВАКУУМОМ целиком: доложи она
    ``unopened`` числом, читатель получил бы замер формы при неизмеренном
    дереве — «не измерено» под видом ответа.
    """
    axis = otrc.declared_context_params(
        _STDLIB_IMPORTER, _DOOR, root=None)["import_axis"]
    assert axis["asked"] is False, axis
    assert axis["unopened"] == [], axis
    assert otrc.import_axis_tally(axis)["unopened"] == 0, axis


def test_the_form_axis_does_not_pay_on_the_traversal_axis():
    """Дверь разрешения имени НЕ перечисляет каталогов — меряется AST.

    Прибор докладывает о ЦЕНЕ ОБХОДА дерева. Спроси он «есть ли такой
    модуль» через ``glob``/``iterdir``/``walk`` — он двигал бы РОВНО то
    число, которое меряет (память «дверь, судящая ось, НЕ ВПРАВЕ на ней
    платить»). Разрешено только ``exists``.
    """
    src = _SCRIPT.read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef)
              and n.name == "_module_rel_in_tree")
    called = {c.func.attr for c in ast.walk(fn)
              if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)}
    assert "exists" in called, called
    for forbidden in ("glob", "rglob", "iterdir", "walk", "listdir", "scandir"):
        assert forbidden not in called, (forbidden, called)


def test_the_live_delivery_surface_is_actually_asked_about_forms():
    """На ЖИВОМ охвате ось формы действительно СПРОШЕНА, а не молчит.

    Проба утверждает ПРОВОДКУ, а не состояние: «долга нет» состоянием
    меняется, и закрепи я его числом — сторож покраснел бы на ВЕРНОЙ
    починке (урок ADR-1073). Утверждается, что дверь живой охват ВИДИТ:
    названных имён больше нуля, и сводка считает их ТОЙ ЖЕ дверью.
    """
    root = Path(__file__).resolve().parents[2]
    module = root / otrc.DEFAULT_DELIVERY_MODULE
    if not module.is_file():
        pytest.skip(f"живого модуля доставки {module} в дереве нет")
    src = module.read_text(encoding="utf-8")
    doors = otrc.declared_doors(src, ["enforce_"])
    assert doors, "охват пуст — судить нечего"
    seen = 0
    for door in doors:
        axis = otrc.declared_context_params(src, door, root=root)["import_axis"]
        assert axis["asked"] is True, (door, axis["why"])
        tally = otrc.import_axis_tally(axis)
        #: ИМЕНА обязаны ехать вместе с числом: без них объединить сводки
        #: нескольких дверей нечем, и читатель вернулся бы к сумме.
        assert len(tally["unopened_names"]) == tally["unopened"], tally
        seen += tally["unopened"]
    assert seen > 0, "ось формы на живом охвате не увидела НИ ОДНОГО ввоза"


def test_a_package_is_resolved_by_its_init_not_only_by_a_module_file(tmp_path):
    """Имя РАЗРЕШАЕТСЯ и пакетом (``__init__.py``), не только файлом модуля.

    Различающая сцена: ``spa_core`` в дереве есть ПАКЕТОМ, файла
    ``spa_core.py`` нет ни одного. Спрашивай дверь только ``<имя>.py`` — и
    ввоз целого пакета дерева числился бы «имени в дереве НЕТ», то есть
    ЗАМЕРОМ там, где лежат читаемые байты.
    """
    pkg = tmp_path / "spa_core"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    assert not (tmp_path / "spa_core.py").exists()
    importer = _LOADER.replace(
        'def enforce_delivery_x(all_files):\n',
        'def enforce_delivery_x(all_files):\n    import spa_core\n', 1)
    axis = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    assert any("spa_core/__init__.py" in u["why"]
               for u in axis["unresolved"]), axis
    assert ("import", "spa_core") not in {(u["form"], u["name"])
                                         for u in axis["unopened"]}, axis


def test_one_name_imported_twice_in_one_scope_is_one_named_kind(tmp_path):
    """Один и тот же ввоз ДВАЖДЫ в ОДНОМ теле — один названный род.

    Отличается от пробы «сводка считает имена, а не строки»: та про ДВА
    РАЗНЫХ места, эта — про ОДНО. Без отсева повтора перечень родов нёс бы
    два одинаковых объявления, и читатель отчёта увидел бы рост класса там,
    где автор просто написал строку дважды.
    """
    importer = _LOADER.replace(
        'def enforce_delivery_x(all_files):\n',
        'def enforce_delivery_x(all_files):\n'
        '    import fnmatch\n'
        '    import fnmatch\n', 1)
    axis = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    same = [u for u in axis["unopened"]
            if u["name"] == "fnmatch" and u["where"] == _DOOR]
    assert len(same) == 1, same


def test_a_star_import_names_the_module_and_not_a_star(tmp_path):
    """``from X import *`` называет МОДУЛЬ, а не имя ``X.*``.

    ``*`` именем модуля не является, и разрешать его в путь нечем. Пропусти
    дверь эту оговорку — в перечне родов появилось бы имя, которого не
    существует, и счёт РАЗНЫХ имён вырос бы на ровном месте.
    """
    importer = "from fnmatch import *\n" + _LOADER
    axis = _imp(tmp_path, _QUIET_HELPER, module_src=importer)["import_axis"]
    names = {u["name"] for u in axis["unopened"]}
    assert "fnmatch" in names, names
    assert "fnmatch.*" not in names, names


def test_the_union_counts_names_across_doors_not_doors_times_names():
    """По НЕСКОЛЬКИМ дверям считаются РАЗНЫЕ имена, а не сумма сводок.

    ⚠️ **Проба написана по дефекту СОБСТВЕННОЙ проводки ADR-1353**, найденному
    до доставки: модульный ввоз принадлежит МОДУЛЮ, а не двери, поэтому те же
    имена видит КАЖДАЯ дверь набора. Сумма сводок давала на живом охвате
    **240** при РАЗНЫХ именах **23** — число ДВЕРЕЙ под видом числа ИМЁН,
    дословно тот же дефект, что отсев строк внутри одной двери, этажом выше.

    Различающая сцена: две двери с ОДИНАКОВЫМ именем и одна со своим. Сумма
    дала бы 3, объединение обязано дать 2.
    """
    tallies = [
        {"asked": True, "unopened_names": ["import::fnmatch"]},
        {"asked": True, "unopened_names": ["import::fnmatch"]},
        {"asked": True, "unopened_names": ["import::io"]},
    ]
    got = otrc.import_axis_union(tallies)
    assert got["unopened"] == 2, got
    assert got["asked"] == 3, got
    assert sum(len(t["unopened_names"]) for t in tallies) == 3, "сцена не различает"


def test_the_union_does_not_count_an_unasked_door_as_a_measured_zero():
    """Дверь, у которой ось НЕ СПРОШЕНА, в объединение не входит.

    Обратная половина: ноль СПРОШЕННЫХ дверей обязан быть виден отдельно,
    иначе `unopened=0` читался бы ЗАМЕРОМ нуля при вакууме (инв. #17) — ровно
    урок «ветка третьего исхода может быть НЕДОСТИЖИМА».
    """
    got = otrc.import_axis_union([{"asked": False, "unopened_names": ["import::x"]},
                                  {"asked": False}])
    assert got["unopened"] == 0, got
    assert got["asked"] == 0, got
    assert got["doors"] == 2, got


# ─────────── ручка модуля, взятая БЕЗ ВВОЗА (ADR-1354, 21-й долг G1305) ──────
#
# `import_forms` судит СЛОВАРЬ ВВОЗА. Ручку модуля можно взять, не ввозя его
# ни одной формой того словаря, и такой род до ADR-1354 не судился ВОВСЕ:
# дверь получала `context_free` не потому, что измерено, а потому, что ось
# этой формы НЕ ВИДЕЛА. Каждая проба ниже красна на `origin/main`.

def _handles(tmp_path, module_src, helper_src=None):
    """Сцена: дерево доставки + ось ввоза, ответ — ОСЬ ЦЕЛИКОМ."""
    return _imp(tmp_path, helper_src or _QUIET_HELPER,
                module_src=module_src)["import_axis"]


def _with_body(extra: str) -> str:
    """Тот же модуль доставки, но с ``extra`` в ТЕЛЕ двери."""
    return _LOADER.replace(
        'def enforce_delivery_x(all_files):\n',
        'def enforce_delivery_x(all_files):\n' + extra, 1)


def test_the_opened_forms_second_half_is_not_a_finding(tmp_path):
    """``module_from_spec(spec)`` раскрываемой формы находкой НЕ является.

    Это несущая половина ADR-1354 и ЕДИНСТВЕННАЯ причина, по которой мерка
    пары идёт СВЯЗЫВАНИЕМ, а не счётом: ``spec_from_file_location`` и
    ``module_from_spec`` суть ОДНА форма, записанная двумя строками (идиома
    ADR-796, которую двери доставки пересекают по построению). Сам ``_LOADER``
    сцены её и несёт.
    """
    axis = _handles(tmp_path, _LOADER)
    assert not [u for u in axis["unresolved"] if "фабрикой загрузчика" in u["why"]], \
        axis["unresolved"]
    #: ПОСЫЛКА пробы: молчание сказано ДВЕРЬЮ, которая умеет говорить. Без
    #: этой половины проба зелена и там, где двери нет вовсе, — то есть
    #: утверждает НИЧЕГО (урок «проба, зелёная на старых байтах, —
    #: ВАКУУМНЫЙ контроль»).
    loud = _handles(tmp_path, _with_body(
        '    import importlib.util as _u\n'
        '    _u.module_from_spec(_u.find_spec("json"))\n'))
    assert [u for u in loud["unresolved"] if "фабрикой загрузчика" in u["why"]], \
        loud["unresolved"]


def test_a_loader_factory_whose_spec_is_foreign_is_a_third_outcome(tmp_path):
    """Обратная половина: ``spec`` пришёл НЕ от раскрываемой формы ⇒ находка.

    ``find_spec`` возвращает настоящий ``spec`` настоящего модуля, и ручка из
    него собирается по-настоящему — но ЧЕЙ это модуль, разбором не узнать.
    Пустое множество здесь выдало бы «не измерено» за ЗАМЕР НУЛЯ (инв. #17).
    """
    axis = _handles(tmp_path, _with_body(
        '    import importlib.util as _u\n'
        '    other = _u.find_spec("json")\n'
        '    _u.module_from_spec(other)\n'))
    hits = [u for u in axis["unresolved"] if "фабрикой загрузчика" in u["why"]]
    assert len(hits) == 1, axis["unresolved"]
    assert "module_from_spec" in hits[0]["why"], hits


def test_the_pairing_is_bound_inside_its_own_scope(tmp_path):
    """Пара мерится В СВОЕЙ ОБЛАСТИ, а не по всему модулю.

    Обратная половина предыдущей: имя ``spec`` связано раскрываемой формой в
    ЧУЖОМ теле. Мерка по всему модулю зачла бы чужую пару за свою и
    промолчала бы — то есть вернула бы молчание под видом замера ровно там,
    где форма настоящая.
    """
    axis = _handles(tmp_path, _with_body(
        '    import importlib.util as _u\n'
        '    _u.module_from_spec(spec)\n'))
    assert [u for u in axis["unresolved"] if "фабрикой загрузчика" in u["why"]], \
        axis["unresolved"]


def test_a_handle_read_from_sys_modules_is_named_not_swallowed(tmp_path):
    """``sys.modules["x"]`` — ручка БЕЗ ввоза, и ось обязана её НАЗВАТЬ."""
    axis = _handles(tmp_path, _with_body('    sys.modules["fnmatch"].fnmatch\n'))
    assert ("sys.modules", "fnmatch") in {
        (u["form"], u["name"]) for u in axis["unopened"]}, axis["unopened"]


def test_the_handle_axis_asks_the_measured_tree_not_the_probers_sys_path(tmp_path):
    """Род ручки решает ДЕРЕВО ЗАМЕРА — та же дверь, что у форм ввоза.

    Различающая половина: ``fnmatch`` загружаем на ЛЮБОЙ машине, а в дереве
    замера его нет ⇒ ``unopened`` (ЗАМЕР). Положи ``fnmatch.py`` В ДЕРЕВО — и
    тот же самый зов обязан стать ``unresolved`` (НЕ ИЗМЕРЕНО): ответ
    поменялся от ДЕРЕВА, а не от машины.
    """
    src = _with_body('    sys.modules["fnmatch"].fnmatch\n')
    before = _handles(tmp_path, src)
    assert ("sys.modules", "fnmatch") in {
        (u["form"], u["name"]) for u in before["unopened"]}, before

    (tmp_path / "fnmatch.py").write_text("x = 1\n", encoding="utf-8")
    after = _handles(tmp_path, src)
    assert ("sys.modules", "fnmatch") not in {
        (u["form"], u["name"]) for u in after["unopened"]}, after
    assert any("fnmatch.py" in u["why"] for u in after["unresolved"]), after


def test_sys_modules_get_is_the_same_form_in_another_shape(tmp_path):
    """``sys.modules.get("x")`` — та же форма, другая запись зова.

    Спроси мера только подписку — и ровно эта запись выходила бы
    ``context_free`` молча.
    """
    axis = _handles(tmp_path, _with_body('    sys.modules.get("fnmatch")\n'))
    assert ("sys.modules.get", "fnmatch") in {
        (u["form"], u["name"]) for u in axis["unopened"]}, axis["unopened"]


def test_a_computed_sys_modules_key_is_a_third_outcome(tmp_path):
    """Ключ ВЫЧИСЛЯЕТСЯ ⇒ третий исход, а не пустое множество.

    ``sys.modules[name]`` берёт ручку по-настоящему, но ЧЬЮ — разбором не
    узнать. Тот же порядок, что у вычисляемого имени ввоза.
    """
    axis = _handles(tmp_path, _with_body('    sys.modules[all_files[0]]\n'))
    assert any("ВЫЧИСЛЯЕМОМУ ключу" in u["why"]
               for u in axis["unresolved"]), axis["unresolved"]
    assert axis["unopened"] == [u for u in axis["unopened"]
                                if u["form"] != "sys.modules"], axis


def test_exec_into_a_namespace_is_a_third_outcome(tmp_path):
    """``exec`` исполняет байты в пространство имён — НЕ ИЗМЕРЕНО с причиной."""
    axis = _handles(tmp_path, _with_body('    exec("x = 1", {})\n'))
    assert any("исполняет байты в пространство имён" in u["why"]
               for u in axis["unresolved"]), axis["unresolved"]


def test_the_three_neighbouring_forms_are_named_limits_not_findings(tmp_path):
    """``exec_module`` · ``reload`` · ``eval`` этой дверью НЕ судятся.

    И это ОБЪЯВЛЕННАЯ граница, а не недосмотр: ``exec_module`` наполняет уже
    взятую ручку (счёт его зовов удвоил бы ту же форму), ``reload``
    переисполняет байты уже судимой ручки, ``eval`` вычисляет ВЫРАЖЕНИЕ и
    пространства имён помощника не наполняет. Судить их значило бы красить
    ВЕРНОЕ состояние (урок ADR-1073).
    """
    axis = _handles(tmp_path, _with_body(
        '    import importlib\n'
        '    importlib.reload(sys)\n'
        '    eval("1 + 1")\n'))
    assert not [u for u in axis["unresolved"]
                if "пространство имён" in u["why"]
                or "фабрикой загрузчика" in u["why"]], axis["unresolved"]
    #: ПОСЫЛКА: граница ОБЪЯВЛЕНА дверью, которая соседнюю форму НАЗЫВАЕТ.
    #: Та же сцена плюс `exec` обязана дать находку — иначе «три формы не
    #: судятся» зелено и там, где не судится НИ ОДНА.
    loud = _handles(tmp_path, _with_body(
        '    import importlib\n'
        '    importlib.reload(sys)\n'
        '    eval("1 + 1")\n'
        '    exec("x = 1", {})\n'))
    assert [u for u in loud["unresolved"]
            if "пространство имён" in u["why"]], loud["unresolved"]


def test_a_module_level_pair_is_seen_inside_its_assignment(tmp_path):
    """Модульная пара лежит ВНУТРИ присваивания, и ось обязана её видеть.

    ``push_to_github_batch.py`` берёт корневой пушер ровно так: ``_spec =
    …spec_from_file_location(…)`` и ``_root_push = …module_from_spec(_spec)``
    — ОБА оператора модульного уровня. Перечисляй мера только верхние
    операторы, узел-зов остался бы внутри ``Assign`` невидимым, и ось
    промолчала бы о паре вовсе; а зачти она зов находкой — доложила бы о
    настоящей идиоме ADR-796.
    """
    paired = ('import importlib.util as _ilu\n'
              '_spec = _ilu.spec_from_file_location("x", "y")\n'
              '_root = _ilu.module_from_spec(_spec)\n'
              + _LOADER)
    axis = _handles(tmp_path, paired)
    assert not [u for u in axis["unresolved"] if "фабрикой загрузчика" in u["why"]], \
        axis["unresolved"]

    #: Обратная половина ТОЙ ЖЕ сцены: чужой ``spec`` на том же этаже обязан
    #: быть НАЗВАН. Она же и есть посылка — без неё молчание выше зелено и в
    #: дереве, где модульную область никто не перечисляет.
    foreign = ('import importlib.util as _ilu\n'
               '_other = _ilu.find_spec("json")\n'
               '_root = _ilu.module_from_spec(_other)\n'
               + _LOADER)
    loud = _handles(tmp_path, foreign)
    assert [u for u in loud["unresolved"]
            if "фабрикой загрузчика" in u["why"]
            and u["loader"] == "<модуль>"], loud["unresolved"]


def test_the_module_scope_excludes_bodies_outside_the_doors_reach(tmp_path):
    """Тело функции, которой дверь НЕ зовёт, в модульную область НЕ входит.

    Иначе охват расширился бы МОЛЧА: ось отвечала бы о функциях, которых эта
    дверь не достигает, и находка приписывалась бы не той двери.
    """
    src = (_LOADER
           + '\n\ndef _never_called_by_the_door():\n'
             '    import importlib.util as _u\n'
             '    return _u.module_from_spec(_u.find_spec("json"))\n')
    axis = _handles(tmp_path, src)
    assert not [u for u in axis["unresolved"]
                if "фабрикой загрузчика" in u["why"]], axis["unresolved"]

    #: ПОСЫЛКА: ТЕ ЖЕ БАЙТЫ внутри досягаемости двери обязаны быть НАЗВАНЫ.
    #: Без неё проба зелена и там, где ось не судит фабрику вовсе, то есть
    #: «охват не расширен» не утверждало бы ничего.
    reached = _with_body('    import importlib.util as _u\n'
                         '    _u.module_from_spec(_u.find_spec("json"))\n')
    loud = _handles(tmp_path, reached)
    assert [u for u in loud["unresolved"]
            if "фабрикой загрузчика" in u["why"]], loud["unresolved"]


def test_one_door_decides_the_kind_for_both_vocabularies(tmp_path):
    """Род имени решает ОДНА дверь — и для ввоза, и для ручки без ввоза.

    Разойдись они, одно и то же имя получало бы РАЗНЫЙ род в зависимости от
    того, какой формой его взяли: читатель видел бы «ЗАМЕР» и «НЕ ИЗМЕРЕНО»
    об ОДНИХ И ТЕХ ЖЕ байтах. Сцена берёт одно имя ДВУМЯ формами и требует,
    чтобы род у обеих совпал — сначала ЗАМЕР, потом (с файлом в дереве) НЕ
    ИЗМЕРЕНО.
    """
    src = _with_body('    import fnmatch\n'
                     '    sys.modules["fnmatch"].fnmatch\n')
    before = _handles(tmp_path, src)
    forms = {u["form"] for u in before["unopened"] if u["name"] == "fnmatch"}
    assert forms == {"import", "sys.modules"}, before["unopened"]

    (tmp_path / "fnmatch.py").write_text("x = 1\n", encoding="utf-8")
    after = _handles(tmp_path, src)
    assert "fnmatch" not in {u["name"] for u in after["unopened"]}, after
    assert len([u for u in after["unresolved"]
                if "fnmatch.py" in u["why"]]) == 2, after["unresolved"]


def test_the_handle_axis_answers_zero_on_the_live_delivery_module():
    """ЗАМЕР НУЛЯ на ЖИВЫХ байтах, и он НЕ вакуумный.

    Вакуумом ответ был бы, не окажись в модуле ни одной раскрываемой формы:
    тогда «находок нет» не утверждало бы ничего. Поэтому число пар есть ЧАСТЬ
    ответа — сцена требует, чтобы ``spec_from_file_location`` в живом модуле
    БЫЛ, и ровно столько же раз, сколько ``module_from_spec`` (замер #1539:
    11 = 11). Сними мерку пары — и тот же модуль дал бы 12 ЛОЖНЫХ находок.
    """
    root = Path(__file__).resolve().parents[2]
    tree = ast.parse((root / "push_to_github.py").read_text(encoding="utf-8"))
    calls = [c for c in ast.walk(tree)
             if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)]
    opened = [c for c in calls if c.func.attr == otrc.OPENED_IMPORT_FORM]
    factory = [c for c in calls if c.func.attr == "module_from_spec"]
    assert len(opened) > 0, "сцена вакуумна: раскрываемой формы в модуле нет"
    assert len(opened) == len(factory), (len(opened), len(factory))

    #: ПОСЫЛКА: дверь, чьё молчание читается ниже, СУЩЕСТВУЕТ и РАЗЛИЧАЕТ.
    #: Чужой ``spec`` того же синтаксиса обязан быть назван — иначе «на живых
    #: байтах ноль» зелено и в дереве, где формы не судит никто.
    probe = ast.parse('import importlib.util as _u\n'
                      'def enforce_delivery_probe(all_files):\n'
                      '    return _u.module_from_spec(_u.find_spec("json"))\n')
    control = otrc.import_reach(probe, "enforce_delivery_probe", root)
    assert [u for u in control["unresolved"]
            if "фабрикой загрузчика" in u["why"]], control

    doors = sorted({n.name for n in ast.walk(tree)
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and n.name.startswith(otrc.DOOR_PREFIX)})
    assert doors, "сцена вакуумна: дверей охвата нет"
    for door in doors:
        axis = otrc.import_reach(tree, door, root)
        assert axis["asked"], axis
        assert not [u for u in axis["unresolved"]
                    if "фабрикой загрузчика" in u["why"]], (door, axis["unresolved"])


def test_the_same_handle_named_twice_counts_once(tmp_path):
    """Одна и та же ручка, названная ДВАЖДЫ, — ОДНА строка, а не две.

    Счёт строк докладывал бы о числе МЕСТ под видом числа ИМЁН — тот же отсев,
    которым живёт :func:`otrc.import_axis_tally`, только на входе. Обратная
    половина (она же посылка): ДВЕ РАЗНЫЕ ручки обязаны дать ДВЕ строки,
    иначе «одна» зелено и у меры, которая не видит ни одной.
    """
    twice = _handles(tmp_path, _with_body(
        '    sys.modules["fnmatch"].fnmatch\n'
        '    sys.modules["fnmatch"].filter\n'))
    assert len([u for u in twice["unopened"]
                if u["form"] == "sys.modules"]) == 1, twice["unopened"]

    two = _handles(tmp_path, _with_body(
        '    sys.modules["fnmatch"].fnmatch\n'
        '    sys.modules["shlex"].split\n'))
    assert len([u for u in two["unopened"]
                if u["form"] == "sys.modules"]) == 2, two["unopened"]


# ---------------------------------------------------------------------------
# РОД ЗАПИСИ ГРАНИЦЫ (ADR-1356, СЕМНАДЦАТЫЙ долг G1307)
#
# Граница `blocked` печаталась ОДНОЙ строкой над несколькими РАЗНЫМИ
# состояниями: «АДРЕС назван, его догонит следующий хоп» было неотличимо от
# «АДРЕСА нет — искать нечего никаким написанием». Ошибка шла в ОПАСНУЮ
# сторону: `blocked` выглядел списком адресов, которые однажды догонят.
#
# Пробы ОСИ живут У ЕЁ ПРОИЗВОДИТЕЛЯ (заказ G1307 п. 20), то есть здесь.
# ---------------------------------------------------------------------------

def _kind(code: str):
    """Род зовомого в выражении ``code`` при ПУСТОМ окружении имён."""
    import ast as _ast
    call = _ast.parse(code).body[0].value
    return otrc.border_kind(call.func, set(), set(), set())


def test_the_kind_vocabulary_is_declared_once():
    """Перечень родов ОБЪЯВЛЕН ОДИН раз и СОБИРАЕТСЯ из частей.

    Набери его дважды — в разборе и в своде — и мутация, убравшая род из
    разбора, оставит его в своде нулём: немота под видом ЗАМЕРА НУЛЯ (дословно
    находка M13 мутационного прогона ADR-1355).
    """
    assert otrc.BORDER_KINDS == ((otrc.BORDER_LOCAL,)
                                 + otrc.BORDER_ADDRESS_FORMS
                                 + otrc.BORDER_NONADDRESS_FORMS)
    assert len(set(otrc.BORDER_KINDS)) == len(otrc.BORDER_KINDS), \
        otrc.BORDER_KINDS
    assert not (set(otrc.BORDER_ADDRESS_FORMS)
                & set(otrc.BORDER_NONADDRESS_FORMS)), \
        "род объявлен И адресным, И безадресным — вердикт зависел бы от порядка"


def test_an_address_kind_returns_an_address_and_a_nonaddress_returns_none():
    """АДРЕС несёт адрес, НЕ-АДРЕС несёт ``None`` — и это разные исходы.

    Вернуть у безадресного рода распечатку выражения значило бы отдать
    читателю строку, которая ВЫГЛЯДИТ адресом и адресом не является.
    """
    for code in ("len(x)", "obj.meth(x)", "nowhere(x)"):
        kind, address = _kind(code)
        assert kind in otrc.BORDER_ADDRESS_FORMS, (code, kind)
        assert address, (code, kind, address)
    for code in ("','.join(x)", "T['k'](x)", "getattr(o, n)(x)",
                 "(lambda y: y)(x)", "T['k'].get(x)", "f(x).meth(y)"):
        kind, address = _kind(code)
        assert kind in otrc.BORDER_NONADDRESS_FORMS, (code, kind)
        assert address is None, (code, kind, address)


def test_a_method_of_a_table_element_is_not_a_table_of_functions():
    """``T['k'].get()`` — МЕТОД элемента, ``T['k']()`` — таблица функций.

    Разведка #1541 грепом по ``ast.unparse`` слила их в один род: оба написания
    несут ``[``. Род читается у УЗЛА.
    """
    assert _kind("T['k'].get(x)")[0] == "nonaddress_subscript_method"
    assert _kind("T['k'](x)")[0] == "nonaddress_table"


def test_a_local_class_is_an_address_and_not_the_unresolved_remainder():
    """Местный ``class`` — свой род, а не «имя, не разрешённое ничем».

    На живой поверхности доставки замер #1541 нашёл так ВСЕ 60 мест остатка
    (16 разных имён, все до одного — классы отказа того же модуля).
    """
    import ast as _ast
    call = _ast.parse("Boom('x')").body[0].value
    assert otrc.border_kind(call.func, set(), {"Boom"}, set()) == (
        "address_local_class", "Boom")
    assert otrc.border_kind(call.func, set(), set(), set()) == (
        "address_unresolved", "Boom")


def test_a_local_class_is_not_reported_as_an_opened_local_def():
    """Класс НЕ ``local``: ось его тело не открывает, и врать об этом нельзя.

    Слей ``local_classes`` с ``local_funcs`` — и ось объявила бы ОТКРЫТЫМ
    тело, которого она не открывает, то есть ошибка пошла бы в сторону
    «границы нет».
    """
    import ast as _ast
    call = _ast.parse("Boom('x')").body[0].value
    kind, _ = otrc.border_kind(call.func, {"other"}, {"Boom"}, set())
    assert kind != otrc.BORDER_LOCAL, kind


def test_the_imported_alias_binds_the_alias_and_not_the_original():
    """``import sys as s`` связывает ``s``; ``sys`` в модуле — НЕ адрес.

    Числить исходное имя ввезённым значило бы объявить адресом имя, которого
    в модуле нет вовсе.
    """
    import ast as _ast
    got = otrc.imported_names(_ast.parse("import sys as s\nimport json\n"))
    assert "s" in got and "json" in got, got
    assert "sys" not in got, got


def test_the_reach_reports_the_kind_of_every_border_entry():
    """``context_reach`` несёт ``blocked_kinds`` рядом с ``blocked``.

    Обратная половина — ниже: ``blocked`` НЕ сужен ни на одну запись, иначе
    существующие читатели потеряли бы то, что читают (инв. #16).
    """
    import ast as _ast
    src = ('def _h(x):\n    return ",".join(x)\n'
           'def enforce_delivery_x(all_files):\n    return _h(all_files)\n')
    got = otrc.context_reach(_ast.parse(src), "enforce_delivery_x", 4)
    kinds = [r["kind"] for r in got["blocked_kinds"]]
    assert kinds == ["nonaddress_literal_method"], got["blocked_kinds"]
    assert got["blocked_kinds"][0]["carrier"] == "_h", got["blocked_kinds"]
    #: ``ast.unparse`` нормализует кавычки к одинарным — сверка с теми, что
    #: набраны в сцене, была бы догадкой о ПЕЧАТИ, а не замером о границе.
    assert got["blocked"] == ["','.join"], got["blocked"]


def test_a_local_call_is_not_a_border_entry_at_all():
    """Зов местного ``def`` в ``blocked_kinds`` не попадает — он ОТКРЫТ."""
    import ast as _ast
    src = ('def _h(x):\n    return x\n'
           'def enforce_delivery_x(all_files):\n    return _h(all_files)\n')
    got = otrc.context_reach(_ast.parse(src), "enforce_delivery_x", 4)
    assert got["blocked_kinds"] == [], got["blocked_kinds"]
    assert got["funcs"] == ["_h"], got


def test_a_nested_def_border_site_is_counted_exactly_once():
    """Место границы вложенного ``def`` считается РОВНО раз.

    Замер #1541 на живой поверхности доставки: без тождества УЗЛА выходит 2142
    места, с ним — 2135, и разница РОВНО 7 повторных посещений.
    """
    import ast as _ast
    src = ('def enforce_delivery_x(all_files):\n'
           '    def _inner(x):\n'
           '        return ",".join(x)\n'
           '    return _inner(all_files)\n')
    got = otrc.context_reach(_ast.parse(src), "enforce_delivery_x", 4)
    lit = [r for r in got["blocked_kinds"]
           if r["kind"] == "nonaddress_literal_method"]
    assert len(lit) == 1, got["blocked_kinds"]


def test_a_missing_door_reports_the_kind_key_too():
    """Двери нет ⇒ ключ рода ЕСТЬ и пуст, а не отсутствует.

    Отсутствующий ключ заставил бы читателя писать `.get(...)` и получать
    `None`, то есть «не измерено» выглядело бы как «границы нет».
    """
    import ast as _ast
    got = otrc.context_reach(_ast.parse("x = 1\n"), "enforce_delivery_x", 4)
    assert got["blocked_kinds"] == [], got
    assert "blocked_kinds" in got, got


def test_the_context_axis_carries_the_kind_to_its_consumer():
    """Проброс до ПОТРЕБИТЕЛЯ: `declared_context_params` несёт род границы.

    Съешь проброс — и находка осталась бы видна только в батарее
    производителя, а читатель оси получал бы прежнюю одну строку.
    """
    got = otrc.declared_context_params(
        'def _h(x):\n    return ",".join(x)\n'
        'def enforce_delivery_x(all_files):\n    return _h(all_files)\n',
        "enforce_delivery_x")
    assert "blocked_kinds" in got, sorted(got)
    assert [r["kind"] for r in got["blocked_kinds"]] == [
        "nonaddress_literal_method"], got["blocked_kinds"]


def test_a_builtin_is_its_own_kind_and_not_the_unresolved_remainder():
    """``len`` — ``address_builtin``, а не «не разрешено ничем».

    Схлопни их — и «имя языка, открывать нечего» стало бы неотличимо от
    «имени, которого нет нигде»; оба остались бы адресными родами, и проба на
    членство в наборе такую подмену ПЕРЕЖИЛА БЫ.
    """
    import ast as _ast
    call = _ast.parse("len(x)").body[0].value
    assert otrc.border_kind(call.func, set(), set(), set()) == (
        "address_builtin", "len")
    #: Посылка: встроенные имена спрашиваются У ИНТЕРПРЕТАТОРА, а не набраны.
    assert "len" in otrc._BUILTIN_NAMES and len(otrc._BUILTIN_NAMES) > 50


def test_a_lambda_callee_is_its_own_kind():
    """Лямбда — свой род: тело её НАЗВАНО прямо здесь, а не добывается адресом.

    Сложи её с «иным выражением» — и починка «раскрыть лямбду на месте»
    перестала бы отличаться от «тут вообще неизвестно что».
    """
    import ast as _ast
    call = _ast.parse("(lambda y: y)(x)").body[0].value
    assert otrc.border_kind(call.func, set(), set(), set())[0] == (
        "nonaddress_lambda")


def test_a_dotted_import_binds_only_its_first_segment():
    """``import a.b`` связывает ``a``: зовут в модуле именно его.

    Верни ``a.b`` — и зов ``a.b.f()`` разрешался бы не тем именем, а зов
    ``a(...)`` остался бы «не разрешён ничем» при живом ввозе.
    """
    import ast as _ast
    got = otrc.imported_names(_ast.parse("import importlib.util\n"))
    assert got == {"importlib"}, got
