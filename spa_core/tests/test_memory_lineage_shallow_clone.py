"""ADR-1228 — родословная решения в памяти компании спрашивает способность клона ПЕРВЫМ.

Четвёртый носитель класса ADR-1226/1227: вопрос об ИСТОРИИ задавался клону, способность
которого не спрошена. У :mod:`spa_core.studio_os.memory.lineage` корень — ДВЕРЬ ОКРУЖЕНИЯ
(`SPA_MEMORY_ROOT_SPA`), и на усечённом графе три вопроса родословной (`log --grep`,
`merge-base --is-ancestor`, `tag --contains`) отвечают **кодом возврата 0 и молча не тем**.

Замер 2026-12-09 (цикл #1393, дифференциально — одни и те же байты, РАЗНЫЕ корни):
полное зеркало против worktree прод-клона (9 достижимых коммитов против 28 619).
`ADR-918`: **7** коммитов и **11** тестов против **1** и **1** — ответ НЕПУСТ, то есть
похож на верный. `ADR-1220`/`ADR-1176`: доставленное решение читалось как
«no commit cites this decision — release UNKNOWN».

Каждая проба ниже — положительный контроль в ОБЕ стороны: на целом контуре она зелена,
на порванном звене красна, и звено НАЗВАНО. Сцены строят свои репозитории, живого
зеркала не трогают, литеральных дат не несут.
"""
from __future__ import annotations

import ast
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spa_core.studio_os.memory import lineage as ln

ADR = "ADR-002"
_LINEAGE_SRC = Path(ln.__file__)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
                           *args], capture_output=True, text=True)


def _seed(root: Path) -> None:
    """Корень с решением, карточкой, тестом и ДВУМЯ коммитами, называющими решение."""
    (root / "docs" / "decisions").mkdir(parents=True, exist_ok=True)
    (root / "nimbalyst-local" / "tracker").mkdir(parents=True, exist_ok=True)
    (root / "spa_core" / "tests").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "decisions" / f"{ADR}-ladder.md").write_text(
        f"# {ADR} — two-tier ladder\n\nStatus: ACCEPTED\n\n## Context\n\n"
        "решение владельца о лестнице стоп-крана\n", encoding="utf-8")
    (root / "nimbalyst-local" / "tracker" / "inbox-ladder.md").write_text(
        f"# card\n\nimplement {ADR}\n", encoding="utf-8")
    (root / "spa_core" / "tests" / "test_ladder.py").write_text("def test_x():\n    pass\n",
                                                                encoding="utf-8")
    # Ветка названа ЯВНО: `init.defaultBranch` хоста — необъявленный вход
    # (§ «GIT-ОКРУЖЕНИЕ в тестах», `.claude/rules/deployment.md`).
    _git(root, "init", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", f"{ADR}: ladder, first half")
    (root / "spa_core" / "tests" / "test_ladder.py").write_text(
        "def test_x():\n    pass\n\n\ndef test_y():\n    pass\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", f"{ADR}: ladder, second half")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")


def _shallow_clone_of(full: Path, dest: Path) -> Path:
    """Усечённый клон того же содержимого. Глубина — НЕОБЪЯВЛЕННЫЙ вход, здесь он назван."""
    subprocess.run(["git", "clone", "--depth", "1", "-b", "main", f"file://{full}", str(dest)],
                   capture_output=True, text=True, check=True)
    _git(dest, "update-ref", "refs/remotes/origin/main", "HEAD")
    return dest


class LineageAsksWhetherTheCloneCanAnswer(unittest.TestCase):
    """Предмет: три вопроса об истории и условие их осмысленности."""

    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        base = Path(self._tmp.name)
        self.full = base / "full"
        self.full.mkdir()
        _seed(self.full)
        self.shallow = _shallow_clone_of(self.full, base / "shallow")
        self._env = dict(os.environ)
        # Запись синхронизации прод-дерева — тоже дверь окружения; сцена её называет,
        # чтобы ни одна проба не читала живое состояние хоста.
        os.environ["SPA_MEMORY_SYNC_STATUS"] = str(base / "no-such-sync.json")

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        self._tmp.cleanup()

    def _lineage(self, root: Path) -> dict:
        os.environ["SPA_MEMORY_ROOT_SPA"] = str(root)
        return ln.lineage(ADR)

    # ---------------------------------------------------------------- контур цел

    def test_a_complete_clone_answers_and_the_choice_is_printed(self) -> None:
        """Положительный контроль целого контура: полный клон ОТВЕЧАЕТ, и корень НАЗВАН."""
        out = self._lineage(self.full)
        self.assertTrue(out["found"])
        self.assertEqual(out["history"]["state"], "complete")
        self.assertEqual(out["history"]["repo"], str(self.full),
                         "корень обязан быть НАПЕЧАТАН и в исходе «измерено»: молча "
                         "подставленный клон хуже ошибки (§ поправка #1031)")
        self.assertGreater(out["history"]["reachable_from_head"], 1,
                           "полный клон обязан видеть ОБА коммита сцены")
        self.assertEqual(len(out["implementation"]), 2)
        self.assertIn("spa_core/tests/test_ladder.py", out["tests"])
        self.assertTrue(out["release"]["delivered_to_origin_main"])

    # ------------------------------------------------- звено порвано: клон усечён

    def test_a_shallow_clone_is_a_third_outcome_and_not_an_answer(self) -> None:
        """Усечённый корень ⇒ НЕ ИЗМЕРЕНО с причиной, а НЕ «решение не реализовано»."""
        out = self._lineage(self.shallow)
        self.assertEqual(out["history"]["state"], "shallow")
        self.assertIsNone(out["implementation"],
                          "ноль коммитов и ОТСУТСТВИЕ наблюдения обязаны быть различимы "
                          "(инв. #17): пустой список читался бы как измеренный ноль")
        self.assertIsNone(out["tests"])
        self.assertEqual(out["release"]["state"], "unmeasured")
        self.assertNotIn("delivered_to_origin_main", out["release"],
                         "на усечённом графе о доставке НЕ СКАЗАНО ничего")

    def test_the_named_reason_says_shallow_and_names_the_root(self) -> None:
        """Причина — не слово «ошибка»: она называет и усечение, и КОРЕНЬ, о котором речь."""
        out = self._lineage(self.shallow)
        reason = out["history"]["reason"]
        self.assertIn("УСЕЧЁН", reason)
        self.assertIn(str(self.shallow), reason)
        self.assertIn(reason, out["release"]["reason"])

    def test_the_differential_is_the_subject_same_bytes_two_roots(self) -> None:
        """Дифференциал ИЗОЛИРОВАН одной переменной — корнем; байты читателя те же.

        Это и есть форма замера класса: предмет — тот, у кого от подмены корня МЕНЯЕТСЯ
        ответ. До починки менялось ЧИСЛО коммитов (7 против 1 на живом ADR-918), и смена
        была МОЛЧАЛИВОЙ; после починки меняется РОД исхода, и он НАЗВАН.
        """
        complete = self._lineage(self.full)
        shallow = self._lineage(self.shallow)
        self.assertEqual(complete["decision"]["ref"], shallow["decision"]["ref"],
                         "сцена обязана отличаться ТОЛЬКО глубиной: расхождение файлового "
                         "ответа означало бы, что мерится не тот предмет")
        self.assertNotEqual(complete["history"]["state"], shallow["history"]["state"])
        self.assertIsNotNone(complete["implementation"])
        self.assertIsNone(shallow["implementation"])

    # ------------------------------------- файловые вопросы остаются ИЗМЕРЕННЫМИ

    def test_the_file_questions_stay_measured_under_a_shallow_clone(self) -> None:
        """Усечение гасит ТОЛЬКО вопросы об истории.

        Погасить вместе с ними решение, идею, карточки и журнал значило бы ответить
        «не знаю» там, где ответ есть на диске, — отказ шире предмета есть та же
        потеря наблюдения, только с другой стороны.
        """
        out = self._lineage(self.shallow)
        self.assertTrue(out["found"])
        self.assertEqual(out["decision"]["status"], "ACCEPTED")
        self.assertEqual([t["ref"] for t in out["tasks"]],
                         ["spa:nimbalyst-local/tracker/inbox-ladder.md"])
        self.assertEqual(out["outcome"]["status"], "ACCEPTED")

    # ------------------------------------------------ звено порвано: шва нет вовсе

    def test_a_missing_capability_door_is_unmeasured_not_trust(self) -> None:
        """Шов не ввезён ⇒ НЕ ИЗМЕРЕНО с причиной, а не молчаливое доверие любому графу."""
        import builtins
        real = builtins.__import__

        def refuse(name, *a, **k):
            if name == "spa_core.monitoring.acceptance_tree_lineage":
                raise ImportError("шва нет в этой сцене")
            return real(name, *a, **k)

        builtins.__import__ = refuse
        try:
            out = self._lineage(self.full)      # клон ПОЛНЫЙ — и всё равно не измерено
        finally:
            builtins.__import__ = real
        self.assertEqual(out["history"]["state"], "unmeasured")
        self.assertIn("не ввезена", out["history"]["reason"])
        self.assertIsNone(out["implementation"],
                          "«шва нет» обязано вести себя как НЕ ИЗМЕРЕНО, а не как "
                          "«клон годен»: иначе отсутствие двери открывало бы путь")

    # ------------------------------------------------------ дверь ЕДИНСТВЕННАЯ

    def test_the_capability_door_is_the_single_seam_and_not_a_local_copy(self) -> None:
        """Своей копии проверки усечения в читателе НЕТ — меряется AST, не подстрокой.

        Разойдись копия со швом ADR-918 — родословная пускала бы через себя ровно те
        клоны, из-за которых дверь понадобилась.
        """
        tree = ast.parse(_LINEAGE_SRC.read_text(encoding="utf-8"))
        # Меряются АРГУМЕНТЫ ЗОВОВ, а не вхождения слова: подстрочная ось зеленела бы
        # от имени двери в докстринге и краснела бы от её УПОМИНАНИЯ — ровно та подмена
        # «файл/зов», которую ADR-1226 нашёл у собственной мерки.
        own_probe = [a.value for call in ast.walk(tree) if isinstance(call, ast.Call)
                     for a in call.args
                     if isinstance(a, ast.Constant) and isinstance(a.value, str)
                     and ("--is-shallow-repository" in a.value or ".git/shallow" in a.value)]
        self.assertEqual(own_probe, [],
                         f"читатель завёл СВОЮ пробу усечения: {own_probe}; "
                         "вопрос обязан идти единственной дверью history_completeness")
        imported = {a.name for n in ast.walk(tree)
                    if isinstance(n, ast.ImportFrom) and n.module
                    and n.module.endswith("acceptance_tree_lineage")
                    for a in n.names}
        self.assertIn("history_completeness", imported,
                      "дверь способности обязана быть ВВЕЗЕНА, а не повторена")


class RenderSpeaksTheThirdOutcome(unittest.TestCase):
    """Отказ без читателя — тишина: вердикт обязан дойти до ГЛАЗ, а не только до словаря."""

    def test_unmeasured_reads_differently_from_a_measured_zero(self) -> None:
        base = {"subject": ADR, "found": True,
                "decision": {"ref": "spa:x.md", "title": "t", "status": "ACCEPTED",
                             "origin": "EXPLICIT"},
                "idea": {"origin_text": None, "context_excerpt": None, "ideas": [],
                         "origin": "UNKNOWN"},
                "tasks": [], "outcome": {"journal": [], "status": "ACCEPTED"}}
        zero = dict(base, history={"state": "complete", "repo": "/full",
                                   "reachable_from_head": 42},
                    implementation=[], tests=[],
                    release={"note": "no commit cites this decision — release UNKNOWN"})
        unmeasured = dict(base, history={"state": "shallow", "repo": "/shallow",
                                         "reason": "клон /shallow УСЕЧЁН (shallow)"},
                          implementation=None, tests=None,
                          release={"state": "unmeasured", "reason": "клон /shallow УСЕЧЁН"})
        r_zero, r_unm = ln.render(zero), ln.render(unmeasured)
        self.assertIn("implementation: 0 commit(s)", r_zero)
        self.assertIn("клон ПОЛНЫЙ /full", r_zero)
        self.assertIn("implementation: НЕ ИЗМЕРЕНО", r_unm)
        self.assertIn("tests: НЕ ИЗМЕРЕНО", r_unm)
        self.assertIn("/shallow", r_unm)
        self.assertNotEqual(r_zero, r_unm)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
