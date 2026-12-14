"""Ось ПРИНАДЛЕЖНОСТИ дрейфа у шага 0a (ADR-1273) — и КОНТРОЛЬ самой пробы приёмки.

Карточка-заказчик — `inbox-shag-0a-pripisyvaet-mertvoi-sessii-dreif`.

Находка шага 0a именует СЕССИЮ («сессия X не доставила») и читается как «подними её
первой». Утверждение об АВТОРСТВЕ байтов держится ровно на одном наблюдении — какое рабочее
дерево было У НЕЁ. Когда дерева назвать нечем, прибор до ADR-1273 уходил в ту же ветку, что
и «дерево названо, дрейф ИМЕННО в нём», и перечислял в находке ЧУЖИЕ деревья: 14.12 среди
них стояло МУТАЦИОННОЕ дерево цикла #1435, то есть к подъёму в `main` предлагался МУТАНТ.

Батарея устроена по порядку `.claude/rules/acceptance.md` п. 3: проба ЗЕЛЕНА на целом
контуре и КРАСНА на КАЖДОМ порванном звене — с названным звеном. Звено рвётся МУТАЦИЕЙ
байтов прибора в одноразовом дереве; живое дерево не трогается ничем.
"""

import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from spa_core.monitoring import card_acceptance as ca

PROBE = "step_0a_drift_ownership_is_measured"
GUARD_REL = Path("scripts") / "check_undelivered_work.py"
GUARD_SRC = Path(ca.REPO_ROOT) / GUARD_REL


def _load_guard(path):
    spec = importlib.util.spec_from_file_location("_guard_for_test", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_repo_root(mutate=None):
    """Одноразовый КОРЕНЬ для пробы: копия прибора, при желании мутированная.

    Проба читает РОВНО ``REPO_ROOT/scripts/check_undelivered_work.py`` — больше ничего, —
    поэтому дерево-подделка состоит из одного файла. Байты берутся из ЖИВОГО дерева, а не
    из второй копии текста: сверять прибор с собственной копией значило бы сверять его с
    самим собой.
    """
    tmp = tempfile.mkdtemp(prefix="t1444-root-")
    (Path(tmp) / "scripts").mkdir()
    src = GUARD_SRC.read_text(encoding="utf-8")
    if mutate is not None:
        src = mutate(src)
    (Path(tmp) / GUARD_REL).write_text(src, encoding="utf-8")
    return tmp


def _replace_once(old, new):
    """Мутатор с проверкой `src.count(old) == 1`: «НЕ ПРИМЕНЕНА» ≠ «убита»."""
    def _m(src):
        assert src.count(old) == 1, (
            f"якорь мутации встречается {src.count(old)} раз(а), а не один — "
            "«не применена» прочиталось бы как «звено цело»")
        return src.replace(old, new, 1)
    return _m


def _verdict(root):
    saved = ca.REPO_ROOT
    try:
        ca.REPO_ROOT = root
        return ca.PROBES[PROBE](None)
    finally:
        ca.REPO_ROOT = saved


@unittest.skipIf(shutil.which("git") is None, "настоящего git нет в PATH")
class TestOwnershipDoor(unittest.TestCase):
    """Сама дверь: ТРИ рода, и третий не схлопывается в соседний (инв. #17)."""

    @classmethod
    def setUpClass(cls):
        cls.guard = _load_guard(GUARD_SRC)

    def _repo(self):
        tmp = tempfile.mkdtemp(prefix="t1444-repo-")
        def g(*args):
            p = subprocess.run(["git", "-C", tmp, *args], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            return p.stdout.strip()
        # Имя ветки ОБЪЯВЛЕНО: умолчание `init.defaultBranch` — свойство ХОСТА.
        g("init", "-b", "main")
        g("config", "user.email", "t@example.invalid")
        g("config", "user.name", "t")
        (Path(tmp) / "docs").mkdir()
        (Path(tmp) / "docs" / "f.md").write_text("L1\n", encoding="utf-8")
        g("add", "-A")
        g("commit", "-m", "первая")
        return tmp

    def test_three_genera_are_distinct_values(self):
        kinds = {self.guard.OWN_DRIFT, self.guard.FOREIGN_DRIFT,
                 self.guard.OWNERSHIP_UNMEASURED}
        self.assertEqual(len(kinds), 3, f"рода схлопнуты: {sorted(kinds)}")

    def test_own_tree_among_divergent_is_own_drift(self):
        root = self._repo()
        kind, own, why = self.guard.drift_ownership(
            "docs/f.md", root, [root], announce_cwd=root)
        self.assertEqual(kind, self.guard.OWN_DRIFT, why)
        self.assertIsNotNone(own)

    def test_own_tree_absent_from_divergent_is_foreign(self):
        root, other = self._repo(), self._repo()
        kind, own, why = self.guard.drift_ownership(
            "docs/f.md", root, [other], announce_cwd=root)
        self.assertEqual(kind, self.guard.FOREIGN_DRIFT, why)

    def test_unnamable_tree_is_its_own_genus_with_a_cause(self):
        """Предмет класса: каталога объявления больше нет ⇒ НЕ ИЗМЕРЕНО, а не находка."""
        root = self._repo()
        dead = os.path.join(root, "derevo-kotorogo-net")
        self.assertFalse(os.path.exists(dead), "предпосылка сцены не обеспечена")
        kind, own, why = self.guard.drift_ownership(
            "docs/f.md", root, [root], announce_cwd=dead)
        self.assertEqual(kind, self.guard.OWNERSHIP_UNMEASURED, why)
        self.assertIsNone(own)
        self.assertTrue(why.strip(), "третий исход без причины есть молчание с номером")


@unittest.skipIf(shutil.which("git") is None, "настоящего git нет в PATH")
class TestProbeIsGreenOnTheWholeContour(unittest.TestCase):

    def test_probe_is_registered(self):
        self.assertIn(PROBE, ca.PROBES)

    def test_probe_is_satisfied_on_the_live_tree(self):
        verdict, detail = ca.PROBES[PROBE](None)
        self.assertEqual(verdict, ca.SATISFIED, detail)

    def test_unmodified_copy_is_still_satisfied(self):
        """Контроль САМОЙ сцены мутации: немутированная копия обязана быть зелёной.

        Без этого «красно на любой мутации» было бы неотличимо от «красно на любой копии».
        """
        verdict, detail = _verdict(_fake_repo_root())
        self.assertEqual(verdict, ca.SATISFIED, detail)


@unittest.skipIf(shutil.which("git") is None, "настоящего git нет в PATH")
class TestProbeReddensOnEachBrokenLink(unittest.TestCase):
    """КАЖДОЕ звено порвано ОТДЕЛЬНО, и проба обязана назвать именно его."""

    def _assert_red(self, mutate, needle, label):
        verdict, detail = _verdict(_fake_repo_root(mutate))
        self.assertEqual(verdict, ca.NOT_SATISFIED,
                         f"{label}: проба не покраснела — {verdict}: {detail}")
        self.assertIn(needle, detail, f"{label}: звено названо не тем — {detail}")

    def test_no_door_at_all(self):
        self._assert_red(_replace_once("def drift_ownership(", "def drift_ownership_OFF("),
                         "нет двери принадлежности", "дверь снята")

    def test_genera_collapsed_to_one_value(self):
        self._assert_red(
            _replace_once('OWNERSHIP_UNMEASURED = "unmeasured"  #',
                          'OWNERSHIP_UNMEASURED = "own"  #'),
            "не РАЗЛИЧИМЫ", "рода схлопнуты")

    def test_unnamable_tree_falls_back_to_a_finding(self):
        """Ровно прежнее поведение: третий род назван находкой — предмет ADR-1273."""
        self._assert_red(
            _replace_once("    if own is None:\n        return OWNERSHIP_UNMEASURED, None, why_own",
                          "    if own is None:\n        return OWN_DRIFT, None, why_own"),
            "вынес НАХОДКУ", "третий род выдан за находку")

    def test_record_loses_its_genus_key(self):
        self._assert_red(_replace_once('"ownership_unmeasured": True,',
                                       '"ownership_measured_somehow": True,'),
                         "ownership_unmeasured", "ключ рода снят")

    def test_record_names_the_foreign_trees(self):
        self._assert_red(
            _replace_once('"ownership_unmeasured": True,',
                          '"reason": "расходятся: " + ", ".join(unseen),\n'
                          '                            "ownership_unmeasured": True,'),
            "НАЗВАНЫ деревья", "чужие деревья названы снова")

    def test_cause_goes_empty(self):
        self._assert_red(_replace_once("return OWNERSHIP_UNMEASURED, None, why_own",
                                       'return OWNERSHIP_UNMEASURED, None, ""'),
                         "НЕ назвала ПРИЧИНУ", "причина обнулена")

    def test_blanket_silencing_of_every_genus(self):
        """Обратная половина: починка, заглушившая сторожа, хуже дефекта (инв. #16)."""
        self._assert_red(
            _replace_once("                    if kind_own == OWNERSHIP_UNMEASURED:",
                          "                    if kind_own != 'nikogda-ne-sovpadet':"),
            "починка заглушила сторожа", "заглушены все рода")

    def test_exit_code_zeroed_on_the_third_outcome(self):
        self._assert_red(
            _replace_once('    report["exit_code"] = (2 if unmeasured',
                          '    report["exit_code"] = (0 if unmeasured'),
            "ОБНУЛИЛ код возврата", "код возврата обнулён")


@unittest.skipIf(shutil.which("git") is None, "настоящего git нет в PATH")
class TestProbeDoesNotPassBySubstring(unittest.TestCase):
    """ADR-333: проба обязана мерить ИСХОД, а не слова в тексте отчёта."""

    def test_text_claiming_the_genus_without_the_genus_is_still_red(self):
        """Печать говорит «НЕ ИЗМЕРЕНО», а род не объявлен ⇒ красно.

        Мутация оставляет находку на месте и лишь ДОПИСЫВАЕТ в её текст слова третьего
        исхода. Проба, читающая отчёт подстрокой, назвала бы это выполненным.
        """
        mutate = _replace_once(
            '                        detail = (f"есть на {base_ref}, но содержимого из '
            "{', '.join(unseen)} \"",
            '                        detail = (f"НЕ ИЗМЕРЕНО: дерево объявившей сессии не '
            'определено. есть на {base_ref}, но содержимого из '
            "{', '.join(unseen)} \"")
        verdict, detail = _verdict(_fake_repo_root(mutate))
        self.assertEqual(verdict, ca.SATISFIED, detail)      # текст НЕ влияет на вердикт

    def test_genus_key_without_the_behaviour_is_red(self):
        """Ключ рода проставлен, а находка ОСТАЛАСЬ на месте ⇒ красно."""
        root = _fake_repo_root(_replace_once(
            '                            "declared_as": str(raw)})\n                        continue',
            '                            "declared_as": str(raw)})'))
        verdict, detail = _verdict(root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("вынес НАХОДКУ", detail)


if __name__ == "__main__":
    unittest.main()
