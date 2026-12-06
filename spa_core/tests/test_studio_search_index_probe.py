"""Контроль пробы приёмки `studio_search_names_every_decision` (ADR-1201).

`.claude/rules/acceptance.md` п. 3: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ звеном, — и где
она НЕ проходит подстрокой (ADR-333).

Звенья контура: прибор ввозится · несёт свои двери · не падает · отдаёт перепись ·
перепись не «НЕ ИЗМЕРЕНА» · потолка ОБЪЕКТОВ не объявлено · числа «на диске» и «в индексе»
равны · сцена всё ещё воспроизводит аварию (решений больше прежнего потолка 600).

Проба читает ПРИБОР, а не свою копию его логики: подмена модуля в `sys.modules` обязана
менять её вердикт. Поэтому ввоз в пробе идёт ИМЕНЕМ (`importlib.import_module`), и этот
файл — его положительный контроль.
"""
from __future__ import annotations

import sys
import types
import unittest

from spa_core.monitoring import card_acceptance as ca

NAME = "studio_search_names_every_decision"
MOD = ca.STUDIO_SEARCH_MODULE


def _fake(**attrs):
    m = types.ModuleType(MOD)
    for k, v in attrs.items():
        setattr(m, k, v)
    return m


def _whole(on_disk=1055, indexed=1055, dropped=0, unreadable=0, cap=None, extra=None):
    """Прибор-двойник ЦЕЛОГО контура: отдаёт перепись тем же способом, что настоящий."""
    def build_index(*, census=None):
        if census is not None:
            row = {"on_disk": on_disk, "indexed": indexed, "dropped_by_cap": dropped,
                   "unreadable": unreadable, "cap": cap}
            row.update(extra or {})
            census["decision"] = row
        return []
    import pathlib
    return _fake(build_index=build_index, DECISION_CAP=cap, CENSUSED_KINDS=("decision",),
                 REPO=pathlib.Path("/nonexistent"))


class TestProbeDiscriminates(unittest.TestCase):

    def setUp(self):
        self._real = sys.modules.get(MOD)
        self.addCleanup(self._restore)

    def _restore(self):
        if self._real is None:
            sys.modules.pop(MOD, None)
        else:
            sys.modules[MOD] = self._real

    def _verdict(self, module):
        sys.modules[MOD] = module
        return ca.PROBES[NAME](None)

    # ---- звено за звеном: каждое порвано ПООДИНОЧКЕ ------------------------------

    def test_registered_in_the_registry(self):
        self.assertIn(NAME, ca.PROBES, "проба не зарегистрирована — объявить её нечем")

    def test_whole_contour_is_satisfied(self):
        kind, why = self._verdict(_whole())
        self.assertEqual(kind, ca.SATISFIED, why)
        self.assertIn("1055", why, "вердикт обязан НАЗВАТЬ измеренные числа")

    def test_link_prober_not_importable(self):
        """Прибор не ввозится ⇒ НЕ ИЗМЕРЕНО, а не «исполнено»."""
        broken = _fake()
        del broken  # ввоз ломается отсутствием модуля и запретом его искать на диске
        sys.modules[MOD] = None       # importlib: ImportError на None-записи
        kind, why = ca.PROBES[NAME](None)
        self.assertEqual(kind, ca.UNMEASURED, why)
        self.assertIn("не ввозится", why)

    def test_link_door_missing(self):
        kind, why = self._verdict(_fake(build_index=lambda **k: [], DECISION_CAP=None))
        self.assertEqual(kind, ca.UNMEASURED, why)
        self.assertIn("CENSUSED_KINDS", why, "НАЗВАТЬ пропавшую дверь — часть замера")

    def test_link_prober_falls(self):
        def boom(*a, **k):
            raise RuntimeError("прибор упал на сцене")
        kind, why = self._verdict(_fake(build_index=boom, DECISION_CAP=None,
                                        CENSUSED_KINDS=("decision",)))
        self.assertEqual(kind, ca.UNMEASURED, why)
        self.assertIn("упал", why)

    def test_link_census_not_returned(self):
        kind, why = self._verdict(_fake(build_index=lambda **k: [], DECISION_CAP=None,
                                        CENSUSED_KINDS=("decision",)))
        self.assertEqual(kind, ca.UNMEASURED, why)
        self.assertIn("не отдана", why)

    def test_link_census_says_unmeasured(self):
        """Каталога решений нет ⇒ ответ о ДЕРЕВЕ, и он не «не исполнено»."""
        kind, why = self._verdict(_whole(extra={"unmeasured": "каталог не прочитан: /nope"}))
        self.assertEqual(kind, ca.UNMEASURED, why)
        self.assertIn("каталог не прочитан", why, "причина обязана ДОЙТИ до читателя")

    def test_link_object_cap_declared(self):
        kind, why = self._verdict(_whole(cap=600, indexed=600, dropped=455))
        self.assertEqual(kind, ca.NOT_SATISFIED, why)
        self.assertIn("600", why)
        self.assertIn("455", why, "число выброшенного обязано быть НАЗВАНО")

    def test_link_object_cap_declared_even_when_it_does_not_bite_yet(self):
        """Различающая сцена для ОСИ ПОТОЛКА, а не оси выброшенного: потолок 5000 при
        1055 решениях сегодня не теряет ни одного — и всё равно это объявленный механизм
        молчаливой потери, поэтому проба обязана покраснеть БЕЗ помощи второго гейта.
        Без этой сцены мутация «снять проверку потолка» выжила бы (урок #1356 п. 9)."""
        kind, why = self._verdict(_whole(cap=5000, indexed=1055, dropped=0))
        self.assertEqual(kind, ca.NOT_SATISFIED, why)
        self.assertIn("5000", why)

    def test_link_objects_dropped_even_when_no_cap_is_declared(self):
        """Обратная половина той же пары: потолок НЕ объявлен, а объекты всё равно
        выброшены. Проба, верящая одной константе, зачла бы такой прибор."""
        kind, why = self._verdict(_whole(cap=None, indexed=1055, dropped=7))
        self.assertEqual(kind, ca.NOT_SATISFIED, why)
        self.assertIn("7", why)

    def test_link_disk_and_index_disagree(self):
        """Потолка нет, выброшенных ноль — а числа всё равно расходятся: такой прибор
        теряет объекты ДРУГОЙ дорогой, и зачесть его нельзя."""
        kind, why = self._verdict(_whole(on_disk=1055, indexed=1000))
        self.assertEqual(kind, ca.NOT_SATISFIED, why)
        self.assertIn("1000", why)

    def test_link_scene_stopped_reproducing_the_incident(self):
        """Решений стало меньше прежнего потолка ⇒ мера аварию больше не ловит и обязана
        сказать это ВСЛУХ, а не выдать `satisfied` на сжавшемся дереве."""
        kind, why = self._verdict(_whole(on_disk=10, indexed=10))
        self.assertEqual(kind, ca.NOT_SATISFIED, why)
        self.assertIn("воспроизводить", why)

    # ---- мера не проходит ПОДСТРОКОЙ и читает ПРИБОР, а не себя -------------------

    def test_the_probe_reads_the_prober_and_not_its_own_copy(self):
        """Один и тот же зов на двух РАЗНЫХ приборах даёт ПРОТИВОПОЛОЖНЫЕ вердикты.
        Проба, носящая копию логики, ответила бы одинаково на обоих."""
        good, _ = self._verdict(_whole())
        bad, _ = self._verdict(_whole(cap=600, indexed=600, dropped=455))
        self.assertEqual((good, bad), (ca.SATISFIED, ca.NOT_SATISFIED))

    def test_the_probe_refuses_an_argument(self):
        kind, why = self._verdict(_whole())
        self.assertEqual(kind, ca.SATISFIED, why)
        kind2, why2 = ca.PROBES[NAME]("что-нибудь")
        self.assertEqual(kind2, ca.UNMEASURED, why2)


class TestProbeOnTheLiveTree(unittest.TestCase):
    """Вердикт на НАСТОЯЩЕМ приборе этого дерева — без двойников."""

    def test_live_tree_is_satisfied(self):
        kind, why = ca.PROBES[NAME](None)
        self.assertEqual(kind, ca.SATISFIED, why)

    def test_the_root_substitution_does_not_outlive_the_scene(self):
        """Корень — ВХОД пробы, и подмена обязана вернуться: подмена, пережившая сцену,
        есть дефект даже когда она зелена (`.claude/rules/deployment.md` § «СОСЕД ПО
        ПРОЦЕССУ»). Сцена подаёт дерево БЕЗ решений — вердикт `unmeasured` по причине
        дерева, — и спрашивает корень ПОСЛЕ."""
        import importlib
        import tempfile
        mod = importlib.import_module(MOD)
        was = mod.REPO
        with tempfile.TemporaryDirectory() as empty:
            kind, why = ca.PROBES[NAME](None, repo_root=empty)
        self.assertEqual(kind, ca.UNMEASURED, why)
        self.assertEqual(mod.REPO, was, "подмена корня пережила сцену")


if __name__ == "__main__":
    unittest.main()
