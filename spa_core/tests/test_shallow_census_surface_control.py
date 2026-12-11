#!/usr/bin/env python3
"""Контроль ПОВЕРХНОСТИ переписи ADR-1225 обязан называть ИСТИННУЮ причину (ADR-1237).

**Авария, воспроизводимая каждой сценой этого файла.** `scripts/shallow_clone_door_census.py`
мерит население класса «вопрос об истории задан клону, способность которого не спрошена»,
и живой заказ владельца (`inbox-task-portfolio-cio-dynamic-capital-alloc`, G1193 п. 5)
предписывает КАЖДОМУ циклу перемерять класс зовом `--surface-root <своё дерево>`. Этот
предписанный зов, сделанный из прод-дерева, ОТКАЗЫВАЛ — и отказывал с ВЫДУМАННОЙ причиной:

    НЕ ИЗМЕРЕНО: перепись потеряла известного члена класса … scripts/check_undelivered_work.py
    (вердикт 'файла нет на поверхности') · … · spa_core/monitoring/acceptance_tree_lineage.py

Четыре объявленных члена лежали на поверхности целыми и невредимыми. Истинная причина —
`--surface-root` и `--repo-root` назвали РАЗНЫЕ деревья: адресация переписи есть путь
ОТНОСИТЕЛЬНО дерева, а у файлов вне дерева его нет, и прежняя редакция подставляла в ключ
АБСОЛЮТНЫЙ путь (`except ValueError: rel = str(p)`) — молча. После подстановки ни один ключ
не мог совпасть с объявленным членом ПО ПОСТРОЕНИЮ, и контроль поверхности винил разборщик
в том, о чём его не спрашивали.

Вторая сцена того же дефекта — СУЖЕНИЕ охвата: `--surface-root scripts` давало «перепись
потеряла spa_core/monitoring/acceptance_tree_lineage.py», хотя зов сам этот каталог и не
объявлял. Докстринг контроля различие «члена нет в дереве» ↔ «перепись его потеряла»
объявлял, но мерил отсутствие ОДНИМ вопросом — «есть ли файл в ДЕРЕВЕ», — и потому
законное сужение охвата числил потерей мерки.

**Инв. #17 требует причину затем, чтобы знать, где чинить** (`.claude/rules/deployment.md`,
§ «БАЙТЫ, КОТОРЫЕ НЕ ЯВЛЯЮТСЯ КОДОМ» и далее; класс ADR-1236): ложная причина отправляет
чинить НЕ ТУДА — здесь в разборщик AST вместо строки зова.

Зубы контроля при этом сохранены, и это мерится ОБРАТНОЙ половиной: член, который на
объявленной поверхности ЕСТЬ, а носителем не увиден, по-прежнему даёт ОТКАЗ.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна сцена не судит о свежести,
# литеральных дат в файле нет вовсе, часы не читаются ни родителем, ни ребёнком.
"""

import importlib.util
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBER = REPO / "scripts" / "shallow_clone_door_census.py"


def _load():
    spec = importlib.util.spec_from_file_location("_shallow_census_probe", PROBER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CENSUS = _load()

#: Файл, который перепись ОБЯЗАНА увидеть носителем: спрашивает достижимость литералом
#: argv и способность клона не спрашивает ничем.
CARRIER = (
    "import subprocess\n"
    "def ask(base):\n"
    "    return subprocess.run(['git', 'rev-list', '--count', base],\n"
    "                          capture_output=True, text=True).stdout\n"
)
#: Файл, который носителем не является: истории не спрашивает вовсе.
NOT_A_CARRIER = "VALUE = 1\n\n\ndef plain():\n    return VALUE\n"


def _tree(root: Path, files: dict) -> None:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        io.open(p, "w", encoding="utf-8").write(body)


class SurfaceOutsideTheTree(unittest.TestCase):
    """Сцена A — предписанный заказом зов: поверхность ВНЕ объявленного дерева."""

    def setUp(self):
        import tempfile
        self.box = tempfile.TemporaryDirectory()
        self.home = Path(self.box.name) / "tree"
        self.other = Path(self.box.name) / "elsewhere"
        _tree(self.home, {"scripts/member.py": CARRIER})
        _tree(self.other, {"scripts/member.py": CARRIER})
        self.addCleanup(self.box.cleanup)

    def test_it_refuses_naming_the_tree_mismatch_not_a_lost_member(self):
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(self.home, (str(self.other / "scripts"),),
                              known=("scripts/member.py",))
        why = str(caught.exception)
        self.assertIn("ВНЕ дерева", why)
        self.assertIn(str(self.home), why)
        self.assertNotIn("потеряла известного члена", why)

    def test_the_refusal_carries_executable_advice(self):
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(self.home, (str(self.other / "scripts"),),
                              known=("scripts/member.py",))
        why = str(caught.exception)
        self.assertIn("--repo-root", why)
        self.assertIn(str(self.other / "scripts"), why)

    def test_no_absolute_path_is_ever_used_as_an_address(self):
        """Молчащая половина дефекта: абсолютный путь в ключе адресации."""
        files, roots = CENSUS.collect_surface(self.home, (str(self.other / "scripts"),))
        self.assertEqual(files, [], "файлы вне дерева адресовать нечем — их не берут")
        self.assertEqual([r["state"] for r in roots], ["outside_repo"])
        self.assertIn("ВНЕ дерева", roots[0]["reason"])

    def test_the_cli_answers_unmeasured_with_code_two(self):
        rc = CENSUS.main(["--repo-root", str(self.home),
                          "--surface-root", str(self.other / "scripts")])
        self.assertEqual(rc, 2)

    def test_the_same_tree_named_twice_measures(self):
        """Обратная половина: назови ОДНО дерево — и перепись отвечает."""
        report = CENSUS.run_census(self.other, (str(self.other / "scripts"),),
                                   known=("scripts/member.py",))
        self.assertEqual(report["counts"].get("subject"), 1)
        self.assertEqual(report["known_absent"], [])
        self.assertEqual(report["known_off_surface"], [])


class OneRootOutsideAmongManyStillRefuses(unittest.TestCase):
    """РАЗЛИЧАЮЩАЯ сцена: один корень внутри, другой ВНЕ дерева.

    Без неё мутация «отказ о дереве снят целиком» ВЫЖИВАЕТ (замер #1404, M01 первого
    прогона): когда ВСЕ корни лежат вне дерева, поверхность выходит пустой и говорит
    СОСЕДНИЙ отказ — «ни одного `*.py` ни под одним объявленным корнем», — а он цитирует
    ту же причину, и сцена «все корни снаружи» разницы не видит. Разницу создаёт
    СМЕШАННЫЙ зов: поверхность НЕ пуста, соседний отказ молчит, и ответ был бы выдан о
    СУЖЕННОЙ поверхности, о которой звавший не просил.
    """

    def setUp(self):
        import tempfile
        self.box = tempfile.TemporaryDirectory()
        self.home = (Path(self.box.name) / "tree").resolve()
        self.other = (Path(self.box.name) / "elsewhere").resolve()
        _tree(self.home, {"scripts/member.py": CARRIER})
        _tree(self.other, {"scripts/stray.py": CARRIER})
        self.addCleanup(self.box.cleanup)

    def test_a_mixed_call_refuses_rather_than_answering_about_part(self):
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(self.home, ("scripts", str(self.other / "scripts")),
                              known=("scripts/member.py",))
        why = str(caught.exception)
        self.assertIn("ВНЕ дерева", why)
        self.assertNotIn("ни одного `*.py`", why)
        self.assertNotIn("потеряла известного члена", why)

    def test_the_surface_of_a_mixed_call_is_not_empty(self):
        """Предпосылка сцены ОБЕСПЕЧЕНА: внутренний корень несёт файлы."""
        files, roots = CENSUS.collect_surface(self.home, ("scripts",))
        self.assertEqual(len(files), 1)
        self.assertEqual([r["state"] for r in roots], ["measured"])


class TheInsideQuestionIsAskedOfResolvedPaths(unittest.TestCase):
    """Корень ВНУТРИ дерева, названный ЧЕРЕЗ ССЫЛКУ, деревом не теряется.

    Положительный контроль на дефект, который нашёл этот же файл: на macOS `/var` есть
    ссылка на `/private/var`, дерево разрешается (`repo_root.resolve()`), а корень
    поверхности в первой редакции шва — НЕТ. Несимметричное разрешение объявляло ВНЕ
    ДЕРЕВА корень, лежащий внутри него, то есть отказывало на ВЕРНОМ состоянии. Сцена
    строит ссылку САМА и от расположения временных каталогов хоста не зависит.
    """

    def setUp(self):
        import tempfile
        self.box = tempfile.TemporaryDirectory()
        self.home = (Path(self.box.name) / "tree").resolve()
        _tree(self.home, {"scripts/member.py": CARRIER})
        self.link = Path(self.box.name) / "link_to_scripts"
        os.symlink(self.home / "scripts", self.link)
        self.addCleanup(self.box.cleanup)

    def test_a_root_named_through_a_symlink_is_still_inside(self):
        report = CENSUS.run_census(self.home, (str(self.link),),
                                   known=("scripts/member.py",))
        self.assertEqual([r["state"] for r in report["roots"]], ["measured"])
        self.assertEqual(report["counts"].get("subject"), 1)
        self.assertEqual(report["known_off_surface"], [])

    def test_the_address_stays_relative_to_the_tree(self):
        report = CENSUS.run_census(self.home, (str(self.link),),
                                   known=("scripts/member.py",))
        paths = [e["path"] for e in report["entries"]]
        self.assertEqual(paths, ["scripts/member.py"])
        self.assertFalse(any(Path(x).is_absolute() for x in paths))


class SurfaceNarrowedByTheCall(unittest.TestCase):
    """Сцена B — охват СУЖЕН зовом, и это право зова, а не потеря мерки."""

    def setUp(self):
        import tempfile
        self.box = tempfile.TemporaryDirectory()
        self.home = Path(self.box.name) / "tree"
        _tree(self.home, {"scripts/near.py": CARRIER, "pkg/far.py": CARRIER})
        self.addCleanup(self.box.cleanup)
        self.known = ("scripts/near.py", "pkg/far.py")

    def test_a_member_outside_the_declared_surface_does_not_refuse(self):
        report = CENSUS.run_census(self.home, ("scripts",), known=self.known)
        self.assertEqual(report["known_off_surface"], ["pkg/far.py"])
        self.assertEqual(report["known_absent"], [])

    def test_the_answer_is_still_given_about_the_narrowed_surface(self):
        report = CENSUS.run_census(self.home, ("scripts",), known=self.known)
        self.assertEqual(report["counts"].get("subject"), 1)
        self.assertEqual(report["population"]["low"], 1)

    def test_the_narrowing_is_said_out_loud_to_the_reader(self):
        report = CENSUS.run_census(self.home, ("scripts",), known=self.known)
        text = CENSUS.render(report)
        self.assertIn("ВНЕ ОБЪЯВЛЕННОЙ ПОВЕРХНОСТИ", text)
        self.assertIn("pkg/far.py", text)
        self.assertNotIn("pkg/far.py", text.split("ВНЕ ОБЪЯВЛЕННОЙ")[0])

    def test_widening_the_surface_moves_the_member_back(self):
        report = CENSUS.run_census(self.home, ("scripts", "pkg"), known=self.known)
        self.assertEqual(report["known_off_surface"], [])
        self.assertEqual(report["counts"].get("subject"), 2)


class TheControlKeepsItsTeeth(unittest.TestCase):
    """Обратная половина: НАСТОЯЩАЯ потеря члена по-прежнему ОТКАЗ."""

    def setUp(self):
        import tempfile
        self.box = tempfile.TemporaryDirectory()
        self.home = Path(self.box.name) / "tree"
        self.addCleanup(self.box.cleanup)

    def test_a_member_present_in_the_surface_but_not_seen_refuses(self):
        _tree(self.home, {"scripts/member.py": NOT_A_CARRIER})
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(self.home, ("scripts",), known=("scripts/member.py",))
        self.assertIn("потеряла известного члена", str(caught.exception))

    def test_a_member_absent_from_the_tree_is_named_not_refused(self):
        _tree(self.home, {"scripts/other.py": CARRIER})
        report = CENSUS.run_census(self.home, ("scripts",),
                                   known=("scripts/member.py",))
        self.assertEqual(report["known_absent"], ["scripts/member.py"])
        self.assertEqual(report["known_off_surface"], [])

    def test_the_three_axes_are_mutually_exclusive(self):
        _tree(self.home, {"scripts/seen.py": CARRIER,
                          "scripts/blind.py": NOT_A_CARRIER,
                          "pkg/far.py": CARRIER})
        known = ("scripts/seen.py", "pkg/far.py", "scripts/gone.py")
        report = CENSUS.run_census(self.home, ("scripts",), known=known)
        self.assertEqual(report["known_absent"], ["scripts/gone.py"])
        self.assertEqual(report["known_off_surface"], ["pkg/far.py"])
        overlap = set(report["known_absent"]) & set(report["known_off_surface"])
        self.assertEqual(overlap, set())


class TheRealTreeStillAnswers(unittest.TestCase):
    """Положительный контроль на ЖИВОМ дереве: шов не спрятал настоящую потерю."""

    def test_every_declared_member_is_seen_on_the_default_surface(self):
        report = CENSUS.run_census(REPO, CENSUS.SURFACE_ROOTS_DEFAULT)
        self.assertEqual(report["known_off_surface"], [],
                         "объявленные члены лежат В объявленной поверхности — "
                         "если нет, шов прячет потерю под видом сужения")
        self.assertEqual(report["known_absent"], [])

    def test_the_population_floor_is_still_measured_not_zeroed(self):
        report = CENSUS.run_census(REPO, CENSUS.SURFACE_ROOTS_DEFAULT)
        self.assertGreater(report["population"]["low"], 0)
        self.assertGreaterEqual(report["population"]["high"],
                                report["population"]["low"])


class TheDoorAnswersByPaths(unittest.TestCase):
    def test_within_answers_by_paths_not_by_exception_type(self):
        self.assertTrue(CENSUS._within(Path("/a/b/c.py"), Path("/a")))
        self.assertFalse(CENSUS._within(Path("/x/b/c.py"), Path("/a")))
        self.assertTrue(CENSUS._within(Path("/a"), Path("/a")))


class TheOrderOfTheTwoRefusalsIsTheCauseItself(unittest.TestCase):
    """РАЗЛИЧАЮЩАЯ сцена: оба отказа взведены разом, и ПОРЯДОК и есть названная причина.

    Без неё мутация «отказ о корне стои́т ПОСЛЕ контроля члена» ВЫЖИВАЕТ (замер #1404,
    M17). Причина выживания — предпосылка, которой ни одна прежняя сцена не обеспечила:
    в смешанном зове выше объявленный член является НОСИТЕЛЕМ, поэтому контроль члена
    не взведён вовсе, и переставить два отказа местами не меняет ничего. Разницу создаёт
    зов, у которого взведены ОБА: один корень лежит ВНЕ дерева И объявленный член на
    внутреннем корне носителем НЕ увиден. Тогда порядок РЕШАЕТ, какую причину прочтёт
    читатель, — а это ровно предмет ADR-1237: «НЕ ИЗМЕРЕНО» с выдуманной причиной
    отправляет чинить разборщик AST вместо одной строки зова.
    """

    def setUp(self):
        import tempfile
        self.box = tempfile.TemporaryDirectory()
        self.home = (Path(self.box.name) / "tree").resolve()
        self.other = (Path(self.box.name) / "elsewhere").resolve()
        _tree(self.home, {"scripts/blind.py": NOT_A_CARRIER})
        _tree(self.other, {"scripts/stray.py": CARRIER})
        self.addCleanup(self.box.cleanup)

    def test_the_member_control_is_armed_in_this_scene(self):
        """Предпосылка сцены ОБЕСПЕЧЕНА, и мерится ОТДЕЛЬНО от предмета.

        Назови ОДНО дерево — и заговорит именно контроль члена. Без этой половины
        «названа причина о дереве» могло бы значить «вторая причина была не взведена».
        """
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(self.home, ("scripts",), known=("scripts/blind.py",))
        self.assertIn("потеряла известного члена", str(caught.exception))

    def test_the_tree_mismatch_is_named_and_not_the_lost_member(self):
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(self.home, ("scripts", str(self.other / "scripts")),
                              known=("scripts/blind.py",))
        why = str(caught.exception)
        self.assertIn("ВНЕ дерева", why)
        self.assertNotIn("потеряла известного члена", why)

    def test_the_root_refusal_also_outranks_the_empty_surface_refusal(self):
        """Вторая половина порядка, и БЕЗ НЕЁ M17 ВЫЖИВАЕТ (замер цикла #1406).

        Решение ADR-1237 называло предметом M17 порядок «отказ о корне ↔ контроль
        ЧЛЕНА», и сцена выше обеспечивает ровно эту пару. Но мутация записана как
        `if outside and files:`, а при НЕПУСТОМ `files` она не меняет ничего ПО
        ПОСТРОЕНИЮ: отказ о корне всё равно срабатывает первым. Прогон #1405 этого не
        показал, потому что его итог не существовал вовсе — в журнале лежала строка-
        заглушка (ADR-1238), и «четыре закрыты» было утверждением без замера. Мой
        прогон: **16 убито / 1 выжило**, и выжившая — ровно M17.

        Различает её зов, у которого объявлен ТОЛЬКО внешний корень: тогда взведены
        `outside` И `not files`, и порядок решает, какую из ДВУХ причин прочтёт
        читатель. Измерено обеими сторонами: эталон начинает причину словами «корень
        поверхности лежит ВНЕ дерева», мутант — «ни одного `*.py`».

        Ожидание привязано к МЕСТУ (началу строки), а не к вхождению слова: подстрока
        «ВНЕ дерева» есть и у мутанта — отказ о пустой поверхности перечисляет корни
        вместе с их причинами. Проба на вхождение тут не различала бы ничего.
        """
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(self.home, (str(self.other / "scripts"),),
                              known=("scripts/blind.py",))
        why = str(caught.exception)
        self.assertTrue(
            why.startswith("корень поверхности лежит ВНЕ дерева"),
            "первой обязана быть причина О ДЕРЕВЕ — иначе читатель пойдёт чинить "
            f"пустую поверхность вместо одной строки зова; сказано: {why[:120]!r}")
        self.assertFalse(
            why.startswith("ни одного"),
            "отказ о ПУСТОЙ поверхности обогнал отказ о КОРНЕ — поверхность пуста "
            "ИМЕННО потому, что корень лежит вне дерева, и назвать следствие "
            "причиной значит отправить чинить не туда")


class SurfaceDirsCountOnlyMeasuredRoots(unittest.TestCase):
    """РАЗЛИЧАЮЩАЯ сцена: НЕизмеренный корень поверхностью НЕ является.

    Без неё мутация «surface_dirs берёт и НЕизмеренные корни» ВЫЖИВАЕТ (замер #1404,
    M11): в каждой прочей сцене объявленный корень либо измерен, либо отказывает раньше,
    поэтому отсев по состоянию ничего не меняет. Разницу создаёт корень, который НЕ
    КАТАЛОГ (`--surface-root scripts/near.py`): он получает третий исход `not_a_dir` и
    поверхностью не становится. А `_within(p, p)` истинно — значит НЕизмеренный корень,
    взятый в поверхность, накрыл бы объявленного члена САМИМ СОБОЙ, ось «вне
    поверхности» погасла бы ложным покрытием, и перепись ОТКАЗАЛА бы «потеряла члена»
    о файле, про который зов и спрашивал. Та же ложная причина, с третьей стороны.
    """

    def setUp(self):
        import tempfile
        self.box = tempfile.TemporaryDirectory()
        self.home = (Path(self.box.name) / "tree").resolve()
        _tree(self.home, {"scripts/near.py": CARRIER, "pkg/far.py": CARRIER})
        self.addCleanup(self.box.cleanup)

    def test_a_root_that_is_not_a_directory_does_not_become_surface(self):
        report = CENSUS.run_census(self.home, ("pkg", "scripts/near.py"),
                                   known=("scripts/near.py",))
        states = {r["root"]: r["state"] for r in report["roots"]}
        self.assertEqual(states["scripts/near.py"], "not_a_dir")
        self.assertEqual(report["known_off_surface"], ["scripts/near.py"])

    def test_the_answer_is_still_given_about_the_measured_root_alone(self):
        report = CENSUS.run_census(self.home, ("pkg", "scripts/near.py"),
                                   known=("scripts/near.py",))
        self.assertEqual(report["known_absent"], [])
        self.assertEqual(report["counts"].get("subject"), 1)


if __name__ == "__main__":
    unittest.main()
