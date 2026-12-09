"""Перепись класса «вопрос об ИСТОРИИ без спроса способности клона» (ADR-1226, цикл #1391).

**Предмет.** ADR-918 и ADR-1225 закрыли по одной двери класса каждый, а НАСЕЛЕНИЕ его
оставалось неизмеренным, и нулём это не считалось. Карточка
`inbox-izmerit-naselenie-klassa-usechennyi-klon` держала вилку **2…30**: двух носителей
нашли РУКАМИ, а грубая ось («файл зовёт граф-зависимую подкоманду литералом») дала 28 при
поверхности 44 и врала в ОБЕ стороны — завышала и ЗАНИЖАЛА, потому что
`scripts/check_memory_in_git.py` зовёт дверь ЧЕРЕЗ ВВОЗ и в неё не попал вовсе.

**Что здесь закреплено.** Положительные контроли — сцены, воспроизводящие обе ошибки
грубой оси (ввоз обычного запускателя `_git` НЕ есть наследование вопроса · ввоз двери,
чьё ТЕЛО спрашивает историю, — есть) и три отказа переписи (потерян известный член · ни
одного `*.py` · корень не читается). Обратные контроли — `guarded` при спрошенной
способности и `weak` вместо находки у граф-способной подкоманды без признака
достижимости: без них перепись краснела бы на ВЕРНОМ состоянии и учила бы себя отключать.

**Ось меряется AST, а не подстрокой** (ADR-333): файл, УПОМИНАЮЩИЙ `merge-base` в
докстринге или в константе, носителем не является — отдельная сцена ниже.

Все сцены герметичны: одноразовые деревья в ``tmp_path``, ни git, ни сеть, ни живое
`~/Documents` не читаются ни одной из них (дерево и корни поверхности — ВХОДЫ прибора).
"""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "shallow_clone_door_census.py"


@pytest.fixture(scope="module")
def cen():
    spec = importlib.util.spec_from_file_location("shallow_clone_door_census", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(tmp_path, files: dict) -> Path:
    """Одноразовое дерево: {относительный путь: текст}."""
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return tmp_path


DOOR = '''
def _git(repo, *args):
    return 0, "", ""

def origin_blob_history(root, base_ref, rel):
    """Своё ТЕЛО спрашивает историю."""
    return _git(root, "log", "--format=%H", "--raw", base_ref, "--", rel)
'''


class TestTheHopIsPerFunctionNotPerModule:
    """Ввоз обычного запускателя — НЕ наследование вопроса. Это первая ошибка грубой оси."""

    def test_importing_a_plain_git_runner_is_not_a_carrier(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/door.py": DOOR,
            "scripts/plain.py": "from door import _git\n\n"
                                "def hello(root):\n    return _git(root, 'status')\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        states = {e["path"]: e["state"] for e in rep["entries"]}
        assert states["scripts/plain.py"] != "subject", (
            "ввоз `_git` объявлен наследованием вопроса об истории — ровно та подмена "
            "«модуль» вместо «функция», из-за которой первая редакция дала 45 носителей "
            "вместо 30 и среди них scripts/adr_number.py")

    def test_importing_the_asking_door_is_a_carrier(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/door.py": DOOR,
            "scripts/reader.py": "from door import origin_blob_history\n\n"
                                 "def go(root):\n"
                                 "    return origin_blob_history(root, 'origin/main', 'x')\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        states = {e["path"]: e["state"] for e in rep["entries"]}
        assert states["scripts/reader.py"] == "subject", (
            "носитель ЧЕРЕЗ ВВОЗ не найден — ровно тот член, что грубая ось теряла: "
            "scripts/check_memory_in_git.py в неё не попал вовсе")

    def test_delegation_inside_the_module_reaches_a_fixed_point(self, cen, tmp_path):
        """Функция, зовущая локальную дверь, — тоже дверь, и её ввоз тоже наследуется."""
        tree = _tree(tmp_path, {
            "scripts/door.py": DOOR + "\n\ndef wrapper(root):\n"
                                      "    return origin_blob_history(root, 'main', 'x')\n",
            "scripts/reader.py": "from door import wrapper\n\n"
                                 "def go(root):\n    return wrapper(root)\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        states = {e["path"]: e["state"] for e in rep["entries"]}
        assert states["scripts/reader.py"] == "subject", (
            "делегирование внутри модуля не прослежено до неподвижной точки: обёртка "
            "двери дверью не признана, и её ввоз остался невидим")


class TestCapabilityAskedIsTheOppositeOfTheClass:
    """Обратные контроли: спросивший способность носитель — НЕ находка."""

    #: Как спрос способности выглядит НА САМОМ ДЕЛЕ. Константа с тем же текстом спросом
    #: не является (см. `TestTheAxisIsNotASubstring`), поэтому каждая сцена здесь —
    #: настоящий зов или ввоз.
    ASKS = {
        "--is-shallow-repository": "def go(root, git):\n"
                                   "    git(root, 'rev-parse', '--is-shallow-repository')\n"
                                   "    git(root, 'merge-base', '--is-ancestor', 'a', 'b')\n",
        "history_completeness": "from spa_core.monitoring.acceptance_tree_lineage import "
                                "history_completeness\n\n"
                                "def go(root, git):\n"
                                "    history_completeness(root)\n"
                                "    git(root, 'merge-base', '--is-ancestor', 'a', 'b')\n",
        "pick_lineage_repo": "from spa_core.monitoring.acceptance_tree_lineage import "
                             "pick_lineage_repo\n\n"
                             "def go(cands, git):\n"
                             "    repo, _ = pick_lineage_repo(cands)\n"
                             "    git(repo, 'merge-base', '--is-ancestor', 'a', 'b')\n",
        "blob_history_source": "from check_undelivered_work import blob_history_source\n\n"
                               "def go(root, sha, git):\n"
                               "    src = blob_history_source(root, sha)\n"
                               "    git(src['repo'], 'rev-list', '--count', sha)\n",
    }

    @pytest.mark.parametrize("marker", sorted(ASKS))
    def test_a_carrier_that_asks_capability_is_guarded(self, cen, tmp_path, marker):
        tree = _tree(tmp_path, {"scripts/m.py": self.ASKS[marker]})
        rep = cen.run_census(tree, ("scripts",), known=())
        assert rep["entries"][0]["state"] == "guarded", (
            f"носитель, спрашивающий способность через {marker}, объявлен находкой — "
            "перепись краснеет на ВЕРНОМ состоянии")
        assert rep["population"]["low"] == 0
        assert marker in rep["entries"][0]["capability"], (
            f"спрос через {marker} не НАЗВАН в отчёте — читатель не узнает, чем "
            f"способность спрошена")

    def test_handing_a_measured_source_to_the_door_is_guarded(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/door.py": DOOR,
            "scripts/reader.py": "from door import origin_blob_history\n\n"
                                 "def go(root, src):\n"
                                 "    return origin_blob_history(root, 'main', 'x', source=src)\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        states = {e["path"]: e["state"] for e in rep["entries"]}
        assert states["scripts/reader.py"] == "guarded", (
            "передача измеренного `source=` двери — это и есть шов ADR-1225; объявить "
            "его носителем без спроса значило бы требовать второй рычаг на то же "
            "утверждение")


class TestTheWeakAxisIsTheUpperBoundNotAFinding:
    """Граф-способная подкоманда без признака достижимости — кандидат, а не предмет."""

    def test_a_bare_log_is_weak_not_subject(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/m.py": "def go(root, git):\n    return git(root, 'log', '-1')\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        assert rep["entries"][0]["state"] == "weak"
        assert rep["population"] == {"low": 0, "high": 1}, (
            "вилка не открыта на слабую ось: грубая ось завышала население, и смешать "
            "её кандидатов с находками значит повторить ту же ошибку")

    def test_the_subcommand_inside_a_list_is_seen(self, cen, tmp_path):
        """`subprocess.run(["git", …])` отдаёт подкоманду ЭЛЕМЕНТОМ СПИСКА.

        Живые носители пишут зов и так, и так: `_git(repo, "merge-base", …)` и
        `subprocess.run(["git", "-C", str(repo), "merge-base", …])`. Мерка, читающая
        только прямые аргументы, вторую форму теряет ЦЕЛИКОМ.
        """
        tree = _tree(tmp_path, {
            "scripts/m.py": "import subprocess\n\n"
                            "def go(repo):\n"
                            "    return subprocess.run(['git', '-C', str(repo), "
                            "'merge-base', '--is-ancestor', 'a', 'b'])\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        assert rep["entries"][0]["state"] == "subject", (
            "подкоманда внутри списка не увидена — форма `subprocess.run([...])` "
            "выпала из поверхности целиком")

    def test_a_reachability_marker_turns_the_same_call_into_a_subject(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/m.py": "def go(root, git):\n"
                            "    return git(root, 'log', '--raw', 'origin/main', '--', 'x')\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        assert rep["entries"][0]["state"] == "subject"
        assert rep["population"] == {"low": 1, "high": 1}


class TestTheAxisIsNotASubstring:
    """ADR-333: проба, проходящая подстрокой, мерит текст, а не предмет."""

    def test_a_docstring_mentioning_the_capability_door_is_not_asking_it(self, cen, tmp_path):
        """Найдено на своей же сцене: ось СПОСОБНОСТИ тоже проходила подстрокой.

        Сцена «шов снят» оставалась `guarded`, потому что имя двери продолжало
        упоминаться в ДОКСТРИНГЕ — ошибка в сторону «чисто», то есть тише красного.
        """
        tree = _tree(tmp_path, {
            "scripts/m.py": '"""Этот модуль НЕ зовёт blob_history_source и '
                            'history_completeness — только упоминает."""\n\n'
                            "def go(root, git):\n"
                            "    return git(root, 'merge-base', '--is-ancestor', 'a', 'b')\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        assert rep["entries"][0]["state"] == "subject", (
            "упоминание двери способности в докстринге зачтено за спрос — мерка "
            "проходит подстрокой и ошибается в сторону «чисто»")

    def test_importing_the_capability_door_does_count_as_asking(self, cen, tmp_path):
        """Обратная половина: ВВОЗ двери — настоящий спрос, и он обязан считаться."""
        tree = _tree(tmp_path, {
            "scripts/m.py": "from spa_core.monitoring.acceptance_tree_lineage import "
                            "history_completeness\n\n"
                            "def go(root, git):\n"
                            "    if history_completeness(root)['state'] != 'complete':\n"
                            "        return None\n"
                            "    return git(root, 'merge-base', '--is-ancestor', 'a', 'b')\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        assert rep["entries"][0]["state"] == "guarded"

    def test_a_docstring_mentioning_merge_base_is_not_a_carrier(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/m.py": '"""Этот модуль НЕ зовёт merge-base --is-ancestor и '
                            'rev-list."""\n\nNOTE = "merge-base"\n\n'
                            "def go():\n    return 1\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        assert rep["entries"][0]["state"] == "no_question", (
            "упоминание подкоманды в докстринге или константе прочитано как зов — "
            "перепись мерит текст, а не предмет")


class TestLosingAKnownMemberIsARefusal:
    """Мерка, теряющая известного члена, сообщает не о мире, а о себе (урок ADR-1074)."""

    def test_a_lost_known_member_refuses_instead_of_answering(self, cen, tmp_path):
        tree = _tree(tmp_path, {"scripts/m.py": "def go():\n    return 1\n"})
        with pytest.raises(cen.Unmeasured) as exc:
            cen.run_census(tree, ("scripts",), known=("scripts/m.py",))
        assert "потеряла известного члена" in str(exc.value)
        assert "scripts/m.py" in str(exc.value), "потерянный член не НАЗВАН"

    def test_a_member_absent_from_the_tree_is_not_a_lost_member(self, cen, tmp_path):
        """«Мерка потеряла члена» и «члена нет в дереве» — РАЗНЫЕ утверждения (инв. #17).

        Склеив их, первая редакция отказывала на КАЖДОМ одноразовом дереве: отказ
        сообщал бы о дереве, а не о мерке, и контроль мерки стал бы неотличим от
        «прибор не запускается вне репозитория».
        """
        tree = _tree(tmp_path, {"scripts/m.py": "def go():\n    return 1\n"})
        rep = cen.run_census(tree, ("scripts",), known=("scripts/нет-файла.py",))
        assert rep["known_absent"] == ["scripts/нет-файла.py"]
        assert rep["population"] == {"low": 0, "high": 0}

    def test_an_absent_member_is_not_silently_counted_as_seen(self, cen, tmp_path):
        tree = _tree(tmp_path, {"scripts/m.py": "def go():\n    return 1\n"})
        rep = cen.run_census(tree, ("scripts",), known=("scripts/нет-файла.py",))
        out = cen.render(rep)
        assert "НЕ В ЭТОМ ДЕРЕВЕ" in out, (
            "отсутствующий член не НАЗВАН — читатель прочтёт «известные члены увидены "
            "все» о члене, которого прибор не видел вовсе")

    def test_a_seen_known_member_does_not_refuse(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/m.py": "def go(root, git):\n"
                            "    return git(root, 'merge-base', '--is-ancestor', 'a', 'b')\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=("scripts/m.py",))
        assert rep["counts"]["subject"] == 1

    def test_the_live_tree_reproduces_every_declared_known_member(self, cen):
        """Контроль на ЖИВОМ дереве: объявленные члены класса перепись видит все."""
        rep = cen.run_census(ROOT, cen.SURFACE_ROOTS_DEFAULT)
        seen = {e["path"]: e["state"] for e in rep["entries"]}
        for member in cen.KNOWN_MEMBERS:
            assert seen.get(member) in ("subject", "guarded"), (
                f"{member} объявлен известным членом класса, а перепись дала "
                f"{seen.get(member)!r}")


class TestSurfaceIsAnInputAndItsEmptinessIsNamed:
    """ADR-1219: корень БЕЗ `*.py` — ТРЕТИЙ исход, а не ноль носителей."""

    def test_a_root_without_python_is_named_not_counted_as_clean(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/m.py": "def go(root, git):\n    return git(root, 'rev-list', 'HEAD')\n",
            "landing/index.astro": "<html/>",
        })
        rep = cen.run_census(tree, ("scripts", "landing"), known=())
        states = {r["root"]: r["state"] for r in rep["roots"]}
        assert states["landing"] == "no_python"
        assert any("ТРЕТИЙ исход" in (r.get("reason") or "") for r in rep["roots"])

    def test_an_absent_root_and_an_empty_root_are_different_statements(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/m.py": "def go():\n    return 1\n",
            "landing/x.txt": "",
        })
        rep = cen.run_census(tree, ("scripts", "landing", "нет-такого"), known=())
        states = {r["root"]: r["state"] for r in rep["roots"]}
        assert states["landing"] == "no_python"
        assert states["нет-такого"] == "absent"

    def test_no_python_anywhere_is_unmeasured_not_a_clean_zero(self, cen, tmp_path):
        tree = _tree(tmp_path, {"landing/x.txt": ""})
        with pytest.raises(cen.Unmeasured) as exc:
            cen.run_census(tree, ("landing",), known=())
        assert "НЕ СКАЗАНО" in str(exc.value)

    def test_declared_surface_roots_reach_the_report(self, cen, tmp_path):
        tree = _tree(tmp_path, {"a/m.py": "def go():\n    return 1\n"})
        rep = cen.run_census(tree, ("a",), known=())
        assert rep["surface_roots"] == ["a"], "объявленный корень до отчёта не дошёл"


class TestUnparsedIsAThirdOutcome:
    def test_broken_python_is_named_with_a_cause_and_widens_the_fork(self, cen, tmp_path):
        tree = _tree(tmp_path, {
            "scripts/ok.py": "def go():\n    return 1\n",
            "scripts/bad.py": "def go(:\n",
        })
        rep = cen.run_census(tree, ("scripts",), known=())
        bad = [e for e in rep["entries"] if e["path"] == "scripts/bad.py"][0]
        assert bad["state"] == "unparsed" and "не разбирается" in bad["reason"]
        assert rep["population"]["high"] == 1, (
            "НЕ РАЗОБРАННЫЙ файл не поднял верхнюю границу — «не измерено» слилось "
            "с «чисто»")


class TestExitCodesAreDistinguishable:
    def test_empty_subject_is_zero_and_a_named_population_is_one(self, cen, tmp_path):
        clean = _tree(tmp_path / "clean", {"scripts/m.py": "def go():\n    return 1\n"})
        dirty = _tree(tmp_path / "dirty", {
            "scripts/m.py": "def go(root, git):\n"
                            "    return git(root, 'rev-list', '--count', 'HEAD')\n"})
        assert cen.exit_code(cen.run_census(clean, ("scripts",), known=())) == 0
        assert cen.exit_code(cen.run_census(dirty, ("scripts",), known=())) == 1

    def test_cli_returns_two_when_nothing_was_measured(self, cen, tmp_path):
        _tree(tmp_path, {"landing/x.txt": ""})
        assert cen.main(["--repo-root", str(tmp_path), "--surface-root", "landing"]) == 2

    def test_cli_renders_and_names_the_tree(self, cen, tmp_path, capsys):
        tree = _tree(tmp_path, {
            "scripts/m.py": "def go(root, git):\n"
                            "    return git(root, 'merge-base', 'a', 'b')\n"})
        assert cen.main(["--repo-root", str(tree), "--surface-root", "scripts"]) == 1
        out = capsys.readouterr().out
        assert str(tree) in out and "ВЫБОР НАПЕЧАТАН" in out
        assert "ВИЛКА" in out, "население названо скаляром — а оно вилка"
