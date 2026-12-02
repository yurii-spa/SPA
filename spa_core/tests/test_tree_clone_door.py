#!/usr/bin/env python3
"""Батарея двери клона дерева (ADR-1171).

Каждая сцена — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ настоящей аварии, а не украшение
(`.claude/rules/deployment.md` § «Проверка сторожа сторожей»): авария — контрольный
прогон 46798083534 на `0c5890578`, `failed=110`, крупнейшая причина ×14
``CalledProcessError`` на ``['cp', '-Rc', '…/spa_core/analytics', …]``. Флага ``-c`` у GNU
``cp`` раннера НЕТ.

**Способность машины здесь — ВХОД, а не окружение.** Поэтому ветвь «клона нет» мерится и
на APFS-Маке, где она недостижима по построению: иначе ровно та ветвь, из-за которой
дверь понадобилась, осталась бы без контроля у автора. Порядок тот же, что у времени и у
номера процесса в `.claude/rules/deployment.md`.

Подмены окружения живут ТОЛЬКО внутри своей сцены (`addCleanup`): подмена, пережившая
сцену, — дефект даже когда она зелена, и вредит она СОСЕДУ по процессу
(`.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ»).
"""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:  # pragma: no cover
    sys.path.insert(0, str(REPO))

from spa_core.monitoring import cow_clone_census as CCC  # noqa: E402
from spa_core.utils.tree_clone import (  # noqa: E402
    CLONEFILE, PLAIN, TreeCloneRefused, clone_tree, describe, supports_clonefile,
)


def _tree(root: Path) -> Path:
    """Крошечное дерево с подкаталогом, файлом и символической ссылкой."""
    src = root / "src"
    (src / "deep").mkdir(parents=True)
    (src / "a.txt").write_text("alpha", encoding="utf-8")
    (src / "deep" / "b.txt").write_text("beta", encoding="utf-8")
    os.symlink("a.txt", src / "link.txt")
    return src


def _shape(root: Path) -> dict:
    """Форма дерева: относительный путь → содержимое либо цель ссылки."""
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink():
            out[rel] = ("symlink", os.readlink(p))
        elif p.is_dir():
            out[rel] = ("dir", None)
        else:
            out[rel] = ("file", p.read_text(encoding="utf-8"))
    return out


class TheDoorAnswersBothBranchesOnAnyHost(unittest.TestCase):
    """Обе ветви достижимы ВХОДОМ, и их результат ОДИНАКОВ по содержимому."""

    def setUp(self) -> None:
        self.box = Path(tempfile.mkdtemp(prefix="spa_clone_door_"))
        self.addCleanup(shutil.rmtree, self.box, True)
        self.src = _tree(self.box)

    def test_the_plain_branch_is_reachable_by_input_and_copies_everything(self):
        """ВЕТВЬ РАННЕРА. На Маке она недостижима окружением — её даёт ВХОД.

        Это и есть контроль аварии: прежняя форма (`cp -Rc` + `check=True`) здесь
        умирала, а дверь копирует и НАЗЫВАЕТ способ.
        """
        dst = self.box / "plain"
        doc = clone_tree(self.src, dst, supports=False)
        self.assertEqual(doc["method"], PLAIN, doc)
        self.assertEqual(doc["capability"], "named", doc)
        self.assertEqual(_shape(dst), _shape(self.src))

    def test_the_clonefile_branch_is_reachable_by_input_too(self):
        if not supports_clonefile():
            self.skipTest("у этой машины нет флага `cp -c` — ветвь клона недостижима "
                          "ВООБЩЕ, и это НЕ ИЗМЕРЕНО, а не «прошло»")
        dst = self.box / "cow"
        doc = clone_tree(self.src, dst, supports=True)
        self.assertEqual(doc["method"], CLONEFILE, doc)
        self.assertEqual(_shape(dst), _shape(self.src))

    def test_both_branches_produce_the_same_tree(self):
        """Два способа обязаны быть ВЗАИМОЗАМЕНИМЫ по результату.

        Иначе «дёшево» и «везде» — два разных ответа, и вердикт сторожа опять зависел бы
        от того, какой способ достался хосту.
        """
        if not supports_clonefile():
            self.skipTest("ветвь клона недостижима на этой машине — сравнивать нечего")
        a, b = self.box / "one", self.box / "two"
        clone_tree(self.src, a, supports=True)
        clone_tree(self.src, b, supports=False)
        self.assertEqual(_shape(a), _shape(b))

    def test_a_symlink_stays_a_symlink_in_both_branches(self):
        """Обращение со ссылками НЕ МЕНЯЕТСЯ дверью — это другой предмет
        (`inbox-ubityi-progon-perepisi-ostavlyaet-mutant`), и дверь его не трогает."""
        dst = self.box / "plain"
        clone_tree(self.src, dst, supports=False)
        self.assertTrue((dst / "link.txt").is_symlink())
        if supports_clonefile():
            cow = self.box / "cow"
            clone_tree(self.src, cow, supports=True)
            self.assertTrue((cow / "link.txt").is_symlink())

    def test_the_source_of_the_capability_is_printed_and_the_two_differ(self):
        """ВЫБОР ПЕЧАТАЕТСЯ, и две строки РАЗЛИЧАЮТСЯ — печать, одинаковая на оба
        способа, не сообщает читателю ничего."""
        named = clone_tree(self.src, self.box / "p1", supports=False)
        auto = clone_tree(self.src, self.box / "p2")
        self.assertEqual(auto["capability"], "measured", auto)
        self.assertIn("способность НАЗВАНА входом", describe(named))
        self.assertIn("способность спрошена у машины", describe(auto))
        self.assertNotEqual(describe(named), describe(auto))


class TheDoorRefusesLoudlyAndNeverSilently(unittest.TestCase):
    """Третий исход отличим от обоих успехов (инв. #17)."""

    def setUp(self) -> None:
        self.box = Path(tempfile.mkdtemp(prefix="spa_clone_refuse_"))
        self.addCleanup(shutil.rmtree, self.box, True)
        self.src = _tree(self.box)

    def test_a_missing_source_is_refused_with_a_named_reason(self):
        with self.assertRaises(TreeCloneRefused) as cm:
            clone_tree(self.box / "no-such-dir", self.box / "dst", supports=False)
        self.assertIn("источник не читается как каталог", cm.exception.reason)

    def test_an_existing_target_is_refused_because_the_meaning_would_differ(self):
        """`cp -Rc src dst` при СУЩЕСТВУЮЩЕМ `dst` кладёт копию ВНУТРЬ — другой смысл.

        Один контракт на два смысла и был бы тем молчаливым расхождением, против
        которого дверь написана. Цель при этом НЕ СТИРАЕТСЯ: разрушительная дверь хуже
        отказывающей.
        """
        dst = self.box / "busy"
        dst.mkdir()
        (dst / "mine.txt").write_text("не трогать", encoding="utf-8")
        with self.assertRaises(TreeCloneRefused) as cm:
            clone_tree(self.src, dst, supports=False)
        self.assertIn("цель уже существует", cm.exception.reason)
        self.assertEqual((dst / "mine.txt").read_text(encoding="utf-8"), "не трогать")

    def test_a_failing_plain_copy_is_refused_and_names_its_method(self):
        """Провал ВЫБРАННОГО способа — ОТКАЗ, а не молчаливая вторая попытка."""
        wall = self.box / "wall"
        wall.write_text("я файл, а не каталог", encoding="utf-8")
        with self.assertRaises(TreeCloneRefused) as cm:
            clone_tree(self.src, wall / "inside", supports=False)
        self.assertEqual(cm.exception.method, PLAIN)
        self.assertIn("копия не сделана", cm.exception.reason)

    def test_a_failing_clone_is_refused_and_not_downgraded_to_a_plain_copy(self):
        """НЕСУЩАЯ сцена решения: прежние две реализации отходили на `copytree` при
        ЛЮБОМ ненулевом коде, то есть переполненный диск выглядел у них как «эта ФС не
        умеет клонировать». Дверь так НЕ ДЕЛАЕТ."""
        if not supports_clonefile():
            self.skipTest("ветвь клона недостижима на этой машине")
        wall = self.box / "wall"
        wall.write_text("я файл, а не каталог", encoding="utf-8")
        with self.assertRaises(TreeCloneRefused) as cm:
            clone_tree(self.src, wall / "inside", supports=True)
        self.assertEqual(cm.exception.method, CLONEFILE, cm.exception.reason)
        self.assertFalse((wall / "inside").exists())


class TheIncidentIsReproducedWithAShimCp(unittest.TestCase):
    """АВАРИЯ ВОСПРОИЗВЕДЕНА: `cp`, не знающий `-c`, — это GNU `cp` раннера.

    Подмена `PATH` живёт только внутри сцены (`addCleanup`), иначе она вредила бы
    СОСЕДУ по процессу при любой тасовке шардов.
    """

    def setUp(self) -> None:
        self.box = Path(tempfile.mkdtemp(prefix="spa_clone_shim_"))
        self.addCleanup(shutil.rmtree, self.box, True)
        self.src = _tree(self.box)
        shim_dir = self.box / "shim"
        shim_dir.mkdir()
        shim = shim_dir / "cp"
        shim.write_text(
            "#!/bin/sh\n"
            "# GNU `cp` раннера: флага -c нет вовсе.\n"
            "for a in \"$@\"; do\n"
            "  case \"$a\" in --*) ;; -*c*) echo \"cp: invalid option -- 'c'\" >&2; exit 1 ;; esac\n"
            "done\n"
            "exec /bin/cp \"$@\"\n", encoding="utf-8")
        shim.chmod(0o755)
        saved = os.environ.get("PATH", "")
        self.addCleanup(os.environ.__setitem__, "PATH", saved)
        os.environ["PATH"] = f"{shim_dir}{os.pathsep}{saved}"

    def test_the_shim_really_refuses_the_flag(self):
        """КОНТРОЛЬ САМОЙ СЦЕНЫ: подменённый `cp` обязан отвечать иначе, чем настоящий.

        Сцена, не обеспечившая своей предпосылки, судила бы о чужом `cp` — и зелёный
        вердикт отвечал бы «что-то произошло».
        """
        rc = subprocess.run(["cp", "-c", str(self.src / "a.txt"),
                             str(self.box / "x")], capture_output=True).returncode
        self.assertNotEqual(rc, 0, "подмена не подействовала — сцена мерит чужой `cp`")
        self.assertFalse((self.box / "x").exists())

    def test_the_capability_question_answers_no_under_the_shim(self):
        self.assertFalse(supports_clonefile())

    def test_the_old_form_dies_here_and_the_door_does_not(self):
        """ДВЕ ПОЛОВИНЫ ОДНОЙ АВАРИИ, и ответы ПРОТИВОПОЛОЖНЫЕ."""
        with self.assertRaises(subprocess.CalledProcessError):
            subprocess.run(["cp", "-Rc", str(self.src), str(self.box / "old")],
                           check=True, capture_output=True)
        doc = clone_tree(self.src, self.box / "new")
        self.assertEqual(doc["method"], PLAIN, doc)
        self.assertEqual(doc["capability"], "measured", doc)
        self.assertEqual(_shape(self.box / "new"), _shape(self.src))

    def test_a_cp_that_lies_about_success_is_not_believed(self):
        """ТРЕТЬЯ форма: инструмент ответил 0 и НЕ СДЕЛАЛ ничего.

        «Код возврата ноль» и «копия есть» — разные наблюдения, и верить первому на
        слово значило бы объявить способность у `cp`, который её не имеет.
        """
        liar = Path(tempfile.mkdtemp(prefix="spa_clone_liar_"))
        self.addCleanup(shutil.rmtree, liar, True)
        shim = liar / "cp"
        shim.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        shim.chmod(0o755)
        saved = os.environ.get("PATH", "")
        self.addCleanup(os.environ.__setitem__, "PATH", saved)
        os.environ["PATH"] = f"{liar}{os.pathsep}{saved}"
        self.assertEqual(
            subprocess.run(["cp", "-c", "a", "b"], capture_output=True).returncode, 0,
            "подмена не подействовала — сцена мерит чужой `cp`")
        self.assertFalse(supports_clonefile(),
                         "нулевой код принят за способность: копии при этом НЕТ")

    def test_the_probe_crumb_does_not_outlive_the_question(self):
        """Вопрос о способности не оставляет мусора: иначе он сам менял бы дерево."""
        before = set(Path(tempfile.gettempdir()).glob("spa_clone_probe_*"))
        supports_clonefile()
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("spa_clone_probe_*")),
                         before)


class TheCensusDiscriminatesAndRefusesHonestly(unittest.TestCase):
    """Мера зовов мимо двери: ответы обязаны РАЗЛИЧАТЬСЯ по той оси, которую двигают."""

    def test_a_clone_flag_is_found_and_a_plain_flag_is_not(self):
        hit = CCC._clone_calls(ast.parse('subprocess.run(["cp", "-Rc", a, b])\n'))
        self.assertEqual(len(hit), 1, hit)
        self.assertEqual(hit[0]["flags"], ["-Rc"])
        self.assertEqual(
            CCC._clone_calls(ast.parse('subprocess.run(["cp", "-R", a, b])\n')), [])

    def test_literal_paths_are_not_required_and_this_is_the_real_shape(self):
        """НАСТОЯЩАЯ форма сайтов: флаг литерален, ПУТИ — нет.

        Первая редакция меры требовала литералов ЦЕЛИКОМ и дала бы НОЛЬ находок при
        четырёх живых зовах, то есть соврала бы в сторону ЧИСТОГО. Нашла это сцена
        поломки своей же пробы, а не чтение.
        """
        src = ('subprocess.run(["cp", "-Rc", str(REPO / "spa_core"),\n'
               '                os.path.join(root, "spa_core")], check=True)\n')
        self.assertEqual(len(CCC._clone_calls(ast.parse(src))), 1)

    def test_a_long_option_containing_c_is_not_a_clone_flag(self):
        """Клон живёт только в КОРОТКОМ кластере `cp`. Считать `--copy-contents` клоном
        значило бы выдумать находку — ошибка в сторону находки тоже ошибка."""
        self.assertFalse(CCC._is_clone_flag("--copy-contents"))
        self.assertTrue(CCC._is_clone_flag("-c"))
        self.assertTrue(CCC._is_clone_flag("-Rc"))
        self.assertFalse(CCC._is_clone_flag("-R"))
        self.assertEqual(CCC._clone_calls(
            ast.parse('subprocess.run(["cp", "--copy-contents", a, b])\n')), [])

    def test_the_same_text_inside_a_string_is_not_a_call(self):
        src = '"""пример: subprocess.run([\'cp\', \'-Rc\', a, b])"""\n'
        self.assertEqual(CCC._clone_calls(ast.parse(src)), [])

    def test_a_non_literal_flag_is_a_third_outcome_not_a_zero(self):
        src = 'subprocess.run(["cp", *flags, a, b])\n'
        self.assertEqual(CCC._clone_calls(ast.parse(src)), [])
        self.assertEqual(len(CCC._unresolved_calls(ast.parse(src))), 1)

    def test_a_mention_of_the_door_is_not_a_call_of_the_door(self):
        self.assertTrue(CCC._calls_the_door(ast.parse("clone_tree(a, b)\n")))
        self.assertTrue(CCC._calls_the_door(ast.parse("m.clone_tree(a, b)\n")))
        self.assertFalse(CCC._calls_the_door(ast.parse("x = clone_tree\n")))

    def test_a_tree_without_the_door_is_unmeasured_not_clean(self):
        box = Path(tempfile.mkdtemp(prefix="spa_clone_nodoor_"))
        self.addCleanup(shutil.rmtree, box, True)
        (box / "spa_core").mkdir()
        doc = CCC.measure(box)
        self.assertFalse(doc["measured"], doc)
        self.assertIn("НЕ ИЗМЕРЕНО", doc["reason"])
        self.assertIn("двери в дереве нет", doc["reason"])

    def test_an_empty_surface_is_unmeasured_not_clean(self):
        """«Разобрано ноль» и «чисто» — РАЗНЫЕ состояния: пустая поверхность совпала бы
        с чистой, и мера молчала бы ровно там, где слепа."""
        box = Path(tempfile.mkdtemp(prefix="spa_clone_empty_"))
        self.addCleanup(shutil.rmtree, box, True)
        (box / "spa_core" / "utils").mkdir(parents=True)
        (box / "spa_core" / "utils" / "tree_clone.py").write_text("", encoding="utf-8")
        for sub in CCC.SOURCE_DIRS:
            (box / sub).mkdir(exist_ok=True)
        # единственный .py — сама дверь, поэтому parsed == 1, а не 0: сцену надо сделать
        # пустой ИМЕННО по поверхности, и это делается охватом
        saved = CCC.SOURCE_DIRS
        self.addCleanup(setattr, CCC, "SOURCE_DIRS", saved)
        CCC.SOURCE_DIRS = ("nothing_here",)
        doc = CCC.measure(box)
        self.assertFalse(doc["measured"], doc)
        self.assertIn("разобрано НОЛЬ файлов", doc["reason"])

    def test_an_emptied_exemption_refuses_instead_of_covering_the_unknown(self):
        """Исключение ОБЯЗАНО быть заработанным. Опустевшее прикрывало бы неизвестно
        что — именно так списки исключений растут молча (инв. #16 наизнанку)."""
        box = Path(tempfile.mkdtemp(prefix="spa_clone_vacuous_"))
        self.addCleanup(shutil.rmtree, box, True)
        (box / "spa_core" / "utils").mkdir(parents=True)
        (box / "spa_core" / "utils" / "tree_clone.py").write_text(
            "def clone_tree(a, b):\n    return {}\n", encoding="utf-8")
        for rel in CCC.KNOWN_CALLERS:
            path = box / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("clone_tree(1, 2)\n", encoding="utf-8")
        for rel in CCC.SUBJECT_EXEMPT:                     # файл есть, зова в нём НЕТ
            path = box / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x = 1\n", encoding="utf-8")
        doc = CCC.measure(box)
        self.assertFalse(doc["measured"], doc)
        self.assertIn("исключение ОПУСТЕЛО", doc["reason"])

    def test_an_exemption_naming_a_missing_file_refuses_too(self):
        box = Path(tempfile.mkdtemp(prefix="spa_clone_deadexempt_"))
        self.addCleanup(shutil.rmtree, box, True)
        (box / "spa_core" / "utils").mkdir(parents=True)
        (box / "spa_core" / "utils" / "tree_clone.py").write_text(
            "def clone_tree(a, b):\n    return {}\n", encoding="utf-8")
        for rel in CCC.KNOWN_CALLERS:
            path = box / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("clone_tree(1, 2)\n", encoding="utf-8")
        doc = CCC.measure(box)
        self.assertFalse(doc["measured"], doc)
        self.assertIn("которого в дереве нет", doc["reason"])

    def test_the_exempt_call_is_counted_apart_from_the_subject(self):
        """Исключённый зов ВИДЕН отдельным числом, а не растворён в нуле."""
        doc = CCC.measure(REPO)
        self.assertTrue(doc["measured"], doc.get("reason"))
        self.assertEqual(doc["subject"], [], doc["subject"])
        self.assertTrue(doc["exempt"], "исключённых зовов НЕТ — исключение опустело")
        self.assertIn("ЗАРАБОТАННЫХ исключений", CCC.verdict_line(doc))

    def test_losing_a_known_caller_refuses_instead_of_narrowing(self):
        """Форма, ошибающаяся на известном члене, класс ПОДМЕНЯЕТ (урок ADR-1074).

        Исключение в этой сцене ОБЕСПЕЧЕНО намеренно: иначе отказ пришёл бы раньше и по
        ДРУГОЙ причине, то есть сцена судила бы не о том звене, которое рвёт.
        """
        box = Path(tempfile.mkdtemp(prefix="spa_clone_lost_"))
        self.addCleanup(shutil.rmtree, box, True)
        (box / "spa_core" / "utils").mkdir(parents=True)
        (box / "spa_core" / "utils" / "tree_clone.py").write_text(
            "def clone_tree(a, b):\n    return {}\n", encoding="utf-8")
        for rel in CCC.SUBJECT_EXEMPT:
            path = box / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('subprocess.run(["cp", "-Rc", a, b])\n', encoding="utf-8")
        doc = CCC.measure(box)
        self.assertFalse(doc["measured"], doc)
        self.assertIn("известные члены не воспроизведены", doc["reason"])

    def test_the_live_tree_is_measured_and_the_subject_is_empty(self):
        doc = CCC.measure(REPO)
        self.assertTrue(doc["measured"], doc.get("reason"))
        self.assertEqual(doc["subject"], [], doc["subject"])
        self.assertGreater(doc["parsed"], 100, doc["parsed"])
        self.assertEqual(doc["unparsed"], [], doc["unparsed"])
        for rel, verdict in doc["known_callers"].items():
            self.assertEqual(verdict, "calls_door", f"{rel}: {verdict}")

    def test_the_verdict_line_names_the_fork_and_the_coverage(self):
        line = CCC.verdict_line(CCC.measure(REPO))
        self.assertIn("вилка", line)
        self.assertIn("НЕ РАЗОБРАНО", line)
        for sub in CCC.SOURCE_DIRS:
            self.assertIn(sub, line)


class TheCliSeparatesItsThreeOutcomes(unittest.TestCase):
    """Код возврата CLI: 0 чисто · 1 находка · 2 НЕ ИЗМЕРЕНО. Слей любые два — и
    читатель перестанет различать «нечего чинить» и «нечем мерить»."""

    def test_a_clean_tree_returns_zero(self):
        self.assertEqual(CCC.main(["--repo-root", str(REPO)]), 0)

    def test_an_unmeasurable_tree_returns_two_not_zero(self):
        box = Path(tempfile.mkdtemp(prefix="spa_clone_cli2_"))
        self.addCleanup(shutil.rmtree, box, True)
        self.assertEqual(CCC.main(["--repo-root", str(box)]), 2)

    def test_a_tree_with_a_bypass_returns_one(self):
        box = Path(tempfile.mkdtemp(prefix="spa_clone_cli1_"))
        self.addCleanup(shutil.rmtree, box, True)
        (box / "spa_core" / "utils").mkdir(parents=True)
        (box / "spa_core" / "utils" / "tree_clone.py").write_text(
            "def clone_tree(a, b):\n    return {}\n", encoding="utf-8")
        for rel in list(CCC.KNOWN_CALLERS):
            path = box / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("clone_tree(1, 2)\n", encoding="utf-8")
        for rel in CCC.SUBJECT_EXEMPT:
            path = box / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('subprocess.run(["cp", "-Rc", a, b])\n', encoding="utf-8")
        (box / "scripts").mkdir(exist_ok=True)
        (box / "scripts" / "bypass.py").write_text(
            'subprocess.run(["cp", "-Rc", a, b])\n', encoding="utf-8")
        self.assertEqual(CCC.main(["--repo-root", str(box)]), 1)


class TheProbeIsRegisteredAndDiscriminates(unittest.TestCase):

    def test_the_probe_is_in_the_registry_and_satisfied_on_the_live_tree(self):
        from spa_core.monitoring import card_acceptance as ca
        self.assertIn("cow_clone_asks_one_door", ca.PROBES)
        st, why = ca.PROBES["cow_clone_asks_one_door"](None, repo_root=str(REPO))
        self.assertEqual(st, ca.SATISFIED, why)
        self.assertIn("предмет ПУСТ", why)
        self.assertIn("сцены РАЗЛИЧАЮТ", why)

    def test_the_probe_refuses_a_tree_without_the_census(self):
        from spa_core.monitoring import card_acceptance as ca
        box = Path(tempfile.mkdtemp(prefix="spa_clone_nocensus_"))
        self.addCleanup(shutil.rmtree, box, True)
        st, why = ca.PROBES["cow_clone_asks_one_door"](None, repo_root=str(box))
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("переписи класса в названном дереве нет", why)

    def test_the_probe_refuses_an_argument(self):
        from spa_core.monitoring import card_acceptance as ca
        st, why = ca.PROBES["cow_clone_asks_one_door"]("что-нибудь")
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("не принимает аргумента", why)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
