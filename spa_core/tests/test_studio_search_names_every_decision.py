"""Сторож ADR-1201: глобальный поиск Studio OS не вправе МОЛЧА терять объект-решение.

Авария, по которой написан файл (замер 2026-12-06, цикл #1360, чистый `origin/main`):
`spa_core/studio_os/search.py::build_index` набирал решения срезом
`sorted(dec.glob("ADR-*.md"))[:600]`. Файлов решений на диске **1055**, в индекс входило
**600**, выбрасывалось **455 (43,1 %)** — без счётчика, без причины и без третьего исхода
(инв. #17). Порядок ЛЕКСИКОГРАФИЧЕСКИЙ, поэтому `ADR-494` («canonical repository and
deployment policy») стоя́л на позиции **634** и был невидим поиску вовсе. Читатель —
`studio_shell/build_studio_core.py` → `studio_shell/search_index.json`, то есть окно
«ПАМЯТЬ / ПОИСК» командного центра: 43 % решений компании в нём не существовало.

Класс тот же, что у `pyflakes` в `.claude/rules/deployment.md`: отсутствие наблюдения,
выданное за ответ. Поиск не говорил «я видел часть» — он отвечал как полный.

Положительный контроль у каждой проверки идёт В ОБЕ СТОРОНЫ: мало потребовать «всё на
месте» (такая проверка зелена и у кода, который урезает молча, если урезать нечего), надо
ещё потребовать, чтобы КУСАЮЩИЙ потолок НАЗЫВАЛ себя числом. Поэтому потолок оставлен
ВЫРАЗИМЫМ (`search.DECISION_CAP`) и проверяется обеими половинами.
"""
from __future__ import annotations

import unittest

from spa_core.studio_os import search


def _tree(root, names):
    """Одноразовое дерево решений: `docs/decisions/<name>.md` с заголовком H1."""
    dec = root / "docs" / "decisions"
    dec.mkdir(parents=True, exist_ok=True)
    for n in names:
        (dec / f"{n}.md").write_text(f"# {n} title\n\nbody of {n}\n", encoding="utf-8")
    return dec


class TestEveryDecisionIsNamed(unittest.TestCase):

    def setUp(self):
        import tempfile
        from pathlib import Path
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._real_repo = search.REPO
        self._real_cap = search.DECISION_CAP
        self.addCleanup(self._tmp.cleanup)
        # ЕДИНСТВЕННЫЙ установщик с возвратом: подмена не вправе пережить сцену
        # (.claude/rules/deployment.md § «СОСЕД ПО ПРОЦЕССУ»).
        self.addCleanup(setattr, search, "REPO", self._real_repo)
        self.addCleanup(setattr, search, "DECISION_CAP", self._real_cap)

    def test_the_index_names_every_decision_on_disk(self):
        names = [f"ADR-{n:03d}-scene" for n in (1, 2, 3, 4, 5)]
        _tree(self.root, names)
        search.REPO = self.root
        census: dict = {}
        idx = search.build_index(census=census)
        ids = {it["id"] for it in idx if it["type"] == "decision"}
        self.assertEqual(ids, {"ADR-001", "ADR-002", "ADR-003", "ADR-004", "ADR-005"})
        self.assertEqual(census["decision"]["on_disk"], 5)
        self.assertEqual(census["decision"]["indexed"], 5)
        self.assertEqual(census["decision"]["dropped_by_cap"], 0)

    def test_a_cap_that_bites_is_NAMED_by_a_number_and_not_silence(self):
        """Обратная половина запрета. Это и есть воспроизведение аварии: при `cap=2`
        три решения из пяти в индекс не попадают — и перепись ОБЯЗАНА сказать ровно
        «выброшено 3», а не промолчать. На байтах прежней редакции (срез в выражении,
        переписи нет вовсе) сцена падает на `KeyError`/`TypeError`."""
        names = [f"ADR-{n:03d}-scene" for n in (1, 2, 3, 4, 5)]
        _tree(self.root, names)
        search.REPO = self.root
        search.DECISION_CAP = 2
        census: dict = {}
        idx = search.build_index(census=census)
        self.assertEqual(len([it for it in idx if it["type"] == "decision"]), 2)
        self.assertEqual(census["decision"]["dropped_by_cap"], 3,
                         "кусающий потолок обязан быть НАЗВАН числом, иначе это тишина")
        self.assertEqual(census["decision"]["cap"], 2, "потолок обязан быть напечатан")

    def test_an_unreadable_decision_is_a_named_outcome_not_an_empty_text(self):
        """Нечитаемый файл и пустой файл — РАЗНЫЕ наблюдения (инв. #17). Непрочитанность
        делается КАТАЛОГОМ с именем решения, а не правкой прав: ответ `chmod` зависит от
        того, кем запущен прогон (под root файл прочитался бы), и сцена судила бы о
        привилегиях хоста — тот же класс, что литеральный pid."""
        dec = _tree(self.root, ["ADR-001-scene"])
        (dec / "ADR-002-unreadable.md").mkdir()
        search.REPO = self.root
        census: dict = {}
        idx = search.build_index(census=census)
        ids = {it["id"] for it in idx if it["type"] == "decision"}
        self.assertEqual(ids, {"ADR-001", "ADR-002"}, "объект обязан остаться назван по имени")
        self.assertEqual(census["decision"]["unreadable"], 1,
                         "НЕ ПРОЧИТАНО обязано быть отдельным числом, а не пустым текстом")
        self.assertEqual(census["decision"]["on_disk"], 2)

    def test_a_missing_decisions_directory_is_unmeasured_and_not_a_zero(self):
        """«Решений ноль» и «каталог решений не прочитан» — разные утверждения о мире."""
        search.REPO = self.root           # дерева docs/decisions в нём нет вовсе
        census: dict = {}
        search.build_index(census=census)
        row = census["decision"]
        self.assertIsNone(row["on_disk"], "число на диске НЕ ИЗМЕРЕНО, нулём это не считается")
        self.assertIn("unmeasured", row)
        self.assertTrue(str(row["unmeasured"]).strip(), "у НЕ ИЗМЕРЕНО обязана быть ПРИЧИНА")


class TestTheLiveTreeDeclaresNoObjectCap(unittest.TestCase):
    """Храповик. Возврат среза `[:600]` (или любого потолка объектов) краснит ЭТОТ тест."""

    def test_decisions_carry_no_object_cap_and_the_census_says_so(self):
        self.assertIsNone(search.DECISION_CAP,
                          "потолок ЧИСЛА решений в индексе объявлен — это молчаливая потеря "
                          "объектов памяти компании (ADR-1201)")
        census: dict = {}
        search.build_index(census=census)
        row = census["decision"]
        self.assertNotIn("unmeasured", row, f"перепись решений не измерена: {row}")
        self.assertEqual(row["dropped_by_cap"], 0, f"из индекса выброшены решения: {row}")
        self.assertEqual(row["on_disk"], row["indexed"],
                         f"на диске и в индексе разное число решений: {row}")
        self.assertGreater(row["on_disk"], 600,
                           "сцена перестала воспроизводить аварию: решений на диске стало "
                           "меньше прежнего потолка 600, и ослабление среза этим тестом "
                           "больше не ловится")


if __name__ == "__main__":
    unittest.main()
