# FROZEN-DATE-OK: no-dates — ни одной даты в файле нет: сцены строятся из байтов,
# и о свежести этот сторож не судит ни одной строкой.
"""Контроль ПРОБЫ приёмки `rebuildable_census_reaches_a_live_reader` (ADR-1211).

Проба мерит ИСХОД проводки прибора `scripts/rebuildable_declaration_census.py`
до живого читателя (шаг 0-офис). У неё ПЯТЬ звеньев, и без этой батареи ни одно
из них не было бы проверено ни одной сценой: урок цикла #1371 дословно — «у
ПРОБЫ приёмки может не быть НИ ОДНОЙ сцены», и четыре из шести выживших мутаций
того цикла жили ВНУТРИ пробы, а не в коде.

Каждая проба здесь рвёт РОВНО ОДНО звено и ждёт НАЗВАННОГО отказа. Положительный
контроль обратной стороны — сцена со ЦЕЛОЙ проводкой: она обязана дойти до
последнего звена (храповика) и ответить `unmeasured` ИМЕННО о нём, а не о
проводке. Без неё все «красные» пробы были бы зелены по построению: отказ по
первому же звену ничего о следующих не говорит.
"""

from __future__ import annotations

import pathlib
import shutil
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]

from spa_core.monitoring.card_acceptance import (  # noqa: E402
    NOT_SATISFIED, SATISFIED, UNMEASURED, PROBES,
)

PROBE = PROBES["rebuildable_census_reaches_a_live_reader"]

#: Целая проводка: ОДИН ввоз двери, ОДИН зов, дерево от `args.root`, ответ
#: доходит до печати обходом цикла.
HEALTHY_READER = '''"""Сцена читателя."""
import argparse
import pathlib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    receipt_root = "/не/то/дерево"
    from scripts.rebuildable_declaration_census import verdict as _rdc_verdict
    _rdc_root = pathlib.Path(args.root).resolve()
    _rdc_code, _rdc_lines, _ = _rdc_verdict(_rdc_root)
    for _ln in _rdc_lines:
        print(_ln)
'''


def _scene(reader: str, *, census: str | None = None) -> pathlib.Path:
    """Одноразовое дерево с прибором и НАЗВАННЫМ читателем."""
    root = pathlib.Path(tempfile.mkdtemp())
    (root / "scripts").mkdir(parents=True)
    src = REPO / "scripts" / "rebuildable_declaration_census.py"
    if census is None:
        shutil.copy2(src, root / "scripts" / "rebuildable_declaration_census.py")
    else:
        (root / "scripts" / "rebuildable_declaration_census.py").write_text(
            census, encoding="utf-8")
    (root / "scripts" / "consume_office_reports.py").write_text(reader, encoding="utf-8")
    return root


class _Scened(unittest.TestCase):
    def tearDown(self):
        for path in getattr(self, "_made", ()):
            shutil.rmtree(path, ignore_errors=True)

    def probe(self, reader: str, *, census: str | None = None):
        root = _scene(reader, census=census)
        self._made = list(getattr(self, "_made", [])) + [root]
        return PROBE(None, repo_root=str(root))


class EachBrokenLinkIsNamed(_Scened):
    def test_a_reader_that_does_not_import_the_door_is_not_satisfied(self):
        status, why = self.probe(HEALTHY_READER.replace(
            "from scripts.rebuildable_declaration_census import verdict as _rdc_verdict",
            "_rdc_verdict = lambda *a, **k: (0, ['своя копия'], {})"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("не ввозит", why)

    def test_two_imports_of_the_door_are_not_satisfied(self):
        status, why = self.probe(HEALTHY_READER.replace(
            "    _rdc_root = pathlib.Path(args.root).resolve()",
            "    from scripts.rebuildable_declaration_census import verdict as _again\n"
            "    _rdc_root = pathlib.Path(args.root).resolve()"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("ввозов прибора", why)

    def test_an_imported_but_never_called_door_is_not_satisfied(self):
        status, why = self.probe(HEALTHY_READER.replace(
            "    _rdc_code, _rdc_lines, _ = _rdc_verdict(_rdc_root)\n"
            "    for _ln in _rdc_lines:\n        print(_ln)\n",
            "    print(_rdc_root)\n"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("зовов двери вердикта", why)

    def test_a_mention_of_the_door_is_not_a_call(self):
        """ИЗМЕРЕННАЯ дыра сцены (мутация M16 первых двух прогонов ВЫЖИЛА).

        Сцена «зова нет вовсе» мутацию «считать зовом УПОМИНАНИЕ имени» не
        различает: упоминаний там тоже нет, и обе редакции отказывают ОДНИМ
        сообщением. Различает только сцена, где имя УПОМЯНУТО и НЕ позвано —
        тогда верная мерка говорит «зовов 0», а мутант проходит этот вопрос и
        докладывает о СЛЕДУЮЩЕМ звене, то есть ответ о зове подменяется ответом
        о связывании. Поэтому сверяется СООБЩЕНИЕ, а не только статус.

        Это же и есть дефект, против которого звено написано: детектор храповика
        сирот считает проводкой упоминание стема в любом не-тестовом файле, и
        подстрочная мерка зачла бы ровно то ложное усиление (урок ADR-1202).
        """
        status, why = self.probe(HEALTHY_READER.replace(
            "    _rdc_code, _rdc_lines, _ = _rdc_verdict(_rdc_root)\n"
            "    for _ln in _rdc_lines:\n        print(_ln)\n",
            "    _alias = _rdc_verdict\n    for _ln in [str(_rdc_root)]:\n        pass\n"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("зовов двери вердикта", why,
                      "УПОМИНАНИЕ имени зовом не является — иначе мерка зачла бы "
                      "голый `import` за проводку")

    def test_two_calls_of_the_door_are_not_satisfied(self):
        status, why = self.probe(HEALTHY_READER.replace(
            "    for _ln in _rdc_lines:",
            "    _again = _rdc_verdict(_rdc_root)\n    for _ln in _rdc_lines:"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("зовов двери вердикта", why)

    def test_an_answer_that_never_reaches_print_is_not_satisfied(self):
        """Зов, чей ответ выброшен, — чтение ВХОЛОСТУЮ: замер идёт, шаг молчит."""
        status, why = self.probe(HEALTHY_READER.replace(
            "    _rdc_code, _rdc_lines, _ = _rdc_verdict(_rdc_root)\n"
            "    for _ln in _rdc_lines:\n        print(_ln)\n",
            "    _rdc_code, _rdc_lines, _ = _rdc_verdict(_rdc_root)\n"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("ВХОЛОСТУЮ", why)

    def test_a_dropped_call_result_is_not_satisfied(self):
        status, why = self.probe(HEALTHY_READER.replace(
            "    _rdc_code, _rdc_lines, _ = _rdc_verdict(_rdc_root)\n"
            "    for _ln in _rdc_lines:\n        print(_ln)\n",
            "    _rdc_verdict(_rdc_root)\n"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("никуда не связан", why)

    def test_a_tree_that_is_not_the_step_tree_is_not_satisfied(self):
        """`receipt_root` — родитель `data/`; сторожа и инструменты суть КОД,
        и ответ о нём был бы ответом о ДРУГОМ носителе (класс ADR-1081/559)."""
        status, why = self.probe(HEALTHY_READER.replace(
            "    _rdc_root = pathlib.Path(args.root).resolve()",
            "    _rdc_root = pathlib.Path(receipt_root).resolve()"))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("args.root", why)

    def test_a_cli_path_that_measures_on_its_own_is_not_satisfied(self):
        """Звено «ВСЕ пути CLI спрашивают дверь» судится ЗНАЧЕНИЕМ: часовой
        подменяет `verdict`, и путь, ответивший не часовым, несёт СВОЮ копию."""
        census = (REPO / "scripts" / "rebuildable_declaration_census.py").read_text(
            encoding="utf-8")
        anchor = "    code, lines, report = verdict(root, args.names, args.limit)"
        self.assertEqual(census.count(anchor), 1, "якорь сцены не единственный")
        status, why = self.probe(HEALTHY_READER, census=census.replace(
            anchor,
            "    try:\n"
            "        report = measure(root)\n"
            "    except NotMeasured:\n"
            "        return 2\n"
            "    code, lines = report['code'], [TITLE]", 1))
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("СВОЮ копию замера", why)

    def test_a_census_without_the_verdict_door_is_unmeasured(self):
        census = (REPO / "scripts" / "rebuildable_declaration_census.py").read_text(
            encoding="utf-8")
        status, why = self.probe(HEALTHY_READER,
                                 census=census.replace("def verdict(", "def verdikt(", 1))
        self.assertEqual(status, UNMEASURED, why)
        self.assertIn("verdict", why)

    def test_a_census_missing_another_door_is_unmeasured_BY_NAME(self):
        """ИЗМЕРЕННАЯ дыра первой редакции батареи: проба спрашивает у прибора
        ЧЕТЫРЕ двери, а сцена выше различала только `verdict` — и её одной
        хватало, потому что отсутствие `verdict` ловит ещё и разбор AST дальше.
        Мутация «снять перечень дверей целиком» ту сцену ПЕРЕЖИЛА.

        Здесь пропадает `main`: с перечнем проба называет ПРОПАВШУЮ ДВЕРЬ, без
        перечня — спотыкается о часового и докладывает о НЁМ, то есть ответ о
        приборе подменяется ответом о мерке."""
        census = (REPO / "scripts" / "rebuildable_declaration_census.py").read_text(
            encoding="utf-8")
        anchor = "def main(argv=None) -> int:"
        self.assertEqual(census.count(anchor), 1, "якорь сцены не единственный")
        status, why = self.probe(HEALTHY_READER,
                                 census=census.replace(anchor,
                                                       "def mane(argv=None) -> int:", 1))
        self.assertEqual(status, UNMEASURED, why)
        self.assertIn("нет двери", why,
                      "пропавшая дверь обязана быть НАЗВАНА: «часовой не прошёл» "
                      "есть ответ о мерке, а не о приборе")
        self.assertIn("main", why)


class TheHealthyWiringReachesTheLastLink(_Scened):
    """ОБРАТНАЯ половина батареи, и без неё все пробы выше зелены ПО ПОСТРОЕНИЮ:
    отказ по первому звену о следующих не говорит ничего."""

    def test_whole_wiring_passes_every_link_and_stops_at_the_ratchet(self):
        status, why = self.probe(HEALTHY_READER)
        self.assertEqual(status, UNMEASURED, why)
        self.assertIn("храповик", why,
                      "целая проводка обязана дойти до ПОСЛЕДНЕГО звена и ответить "
                      "о нём — отказ о проводке здесь означал бы, что какое-то "
                      "звено мерки ложно краснеет на ВЕРНОЙ сцене")

    def test_the_live_tree_satisfies_the_probe(self):
        """И на ЖИВОМ дереве проба обязана быть ВЫПОЛНЕНА: сцена, зелёная только
        в песочнице, о проде не говорит ничего."""
        status, why = PROBE(None, repo_root=str(REPO))
        self.assertEqual(status, SATISFIED, why)
        self.assertIn("ПЕЧАТАЕТ", why)

    def test_the_probe_refuses_an_argument(self):
        status, why = PROBE("что-нибудь", repo_root=str(REPO))
        self.assertEqual(status, UNMEASURED, why)


if __name__ == "__main__":
    unittest.main()
