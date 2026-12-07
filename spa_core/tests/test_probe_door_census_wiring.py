"""Проводка переписи ДВЕРЕЙ К ДЕРЕВУ: у прибора есть ЗОВ, и зов НАЗЫВАЕТ деревья.

Заказ **G1162 п. 6** приказа владельца «Portfolio CIO», решение — ADR-1205.
Карточка — `inbox-vosem-priborov-zamera-osiroteli-hrapovik`, проба
`door_census_reaches_a_live_reader`.

## Почему проверок несколько, а не одна

Проводка рвётся в ЧЕТЫРЁХ местах, и каждое молчит по-своему:

| Звено | Как молчит, если порвано |
|---|---|
| зов у шага 0-офис | прибор не зовут вовсе: ответа нет ни у кого, и храповик снова числит его сиротой |
| ВСЕ ТРИ дерева в зове | перепись отвечает «дерево МОДУЛЯ» у 138 проб из 208 и о названном дереве не говорит НИЧЕГО — проводка читает ВХОЛОСТУЮ |
| ввоз двери ПЕЧАТИ у прибора | своя копия формата у читателя разошлась бы с прибором молча |
| храповик больше не числит сиротой | имя дописали в базу (инв. #16) — ложное усиление вместо проводки |

Каждое звено рвётся ПООДИНОЧКЕ, на ОДНОРАЗОВОЙ сцене, и вердикт настоящей пробы
читается целиком: сцена подменяет НАХОДКУ, а не пробу.

**Обратная половина у каждой проверки обязательна.** Мерка «имя встречается в
исходнике читателя» пережила бы снятие зова: детектор храповика считает проводкой
упоминание стема модуля в любом не-тестовом файле, то есть гасится голым `import`
(дословно урок ADR-1202). Поэтому зов ищется разбором AST по ФОРМЕ, и у этого есть
свой тест.

Живое `data/` не читается ни одной проверкой: деревья сцены — пустые каталоги, и
перепись их только НАЗЫВАЕТ. Литеральных дат нет вовсе.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import ast
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from spa_core.monitoring import card_acceptance as ca

REPO = Path(__file__).resolve().parents[2]
OFFICE_REL = "scripts/consume_office_reports.py"
CENSUS_REL = "scripts/probe_numbers_door_census.py"
BASELINE_REL = "spa_core/tests/unwired_scripts_baseline.json"
STEM = "probe_numbers_door_census"
PROBE = "door_census_reaches_a_live_reader"
MODULE = "scripts.probe_numbers_door_census"


def _scene(tmp: str, *, office: str | None = None,
           baseline: dict | None = None, with_census: bool = True) -> str:
    """Одноразовое дерево: ровно то, что спрашивает проба, и ничего больше.

    Сцена МИНИМАЛЬНА намеренно. Полная копия дерева стоила бы секунд на каждое
    звено, а предмет у неё тот же: стог детектора храповика — файлы каталогов
    `launchd`·`scripts`·`spa_core`·`.github`, и для вопроса «зовёт ли кто-нибудь
    этот стем» хватает исходника читателя. Деревья (`data/`,
    `nimbalyst-local/tracker/`) создаются ПУСТЫМИ: перепись их называет, а не
    читает, и названный путь обязан резолвиться — иначе ось честно ответит
    `unmeasured`, то есть сцена мерила бы собственную неполноту.
    """
    root = os.path.join(tmp, "scene")
    for rel in ("scripts", "spa_core/tests", "data", "nimbalyst-local/tracker"):
        os.makedirs(os.path.join(root, rel), exist_ok=True)
    if with_census:
        shutil.copyfile(REPO / CENSUS_REL, os.path.join(root, CENSUS_REL))
    text = (REPO / OFFICE_REL).read_text(encoding="utf-8") if office is None else office
    Path(root, OFFICE_REL).write_text(text, encoding="utf-8")
    doc = baseline if baseline is not None else json.loads(
        (REPO / BASELINE_REL).read_text(encoding="utf-8"))
    Path(root, BASELINE_REL).write_text(json.dumps(doc, ensure_ascii=False),
                                        encoding="utf-8")
    return root


def _run(root: str) -> tuple[str, str]:
    """Настоящая проба на сцене. `sys.path` возвращается: прибор сцены
    вставляет своё дерево первым, и утечка сделала бы вердикт СОСЕДА зависимым
    от порядка тестов (урок § «СОСЕД ПО ПРОЦЕССУ» правила доставки)."""
    saved = list(sys.path)
    try:
        return ca.PROBES[PROBE](None, repo_root=root)
    finally:
        sys.path[:] = saved


def _office_text() -> str:
    return (REPO / OFFICE_REL).read_text(encoding="utf-8")


class TheWholeContourIsSatisfied(unittest.TestCase):

    def test_the_live_tree_satisfies_the_criterion(self):
        verdict, detail = _run(str(REPO))
        self.assertEqual(verdict, ca.SATISFIED, detail)
        self.assertIn("ВСЕ ТРИ дерева", detail)

    def test_the_number_labelled_without_trees_was_measured_without_trees(self):
        """У ЧИСЛА обязана быть верна ПОДПИСЬ.

        Проба печатает «без имён деревьев та же перепись отвечала `module_tree`
        у N». Мутация «мерить это N зовом С названным деревом» первую редакцию
        батареи ПЕРЕЖИЛА: число менялось, подпись оставалась, и ни одна
        проверка не спрашивала, тем ли зовом оно снято. Число с ложной подписью
        — ровно тот дефект, против которого написано правило о провенансе.
        """
        saved = list(sys.path)
        sys.path.insert(0, str(REPO))
        try:
            from scripts.probe_numbers_door_census import census
            bare = census()
        finally:
            sys.path[:] = saved
        verdict, detail = _run(str(REPO))
        self.assertEqual(verdict, ca.SATISFIED, detail)
        want = bare["by_state"].get("module_tree", 0)
        self.assertIn(f"`module_tree` у {want}", detail)

    def test_a_faithful_scene_also_satisfies_it(self):
        """Сцена без правок обязана быть ЗЕЛЁНОЙ — иначе красное у соседних
        сцен говорило бы о неполноте сцены, а не о порванном звене."""
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp))
            self.assertEqual(verdict, ca.SATISFIED, detail)

    def test_the_probe_is_registered(self):
        self.assertIn(PROBE, ca.PROBES)


class EachLinkBrokenAloneIsNamed(unittest.TestCase):

    def test_removing_the_call_is_not_satisfied(self):
        """Звено 1: зова нет — прибор снова никому не отвечает."""
        text = _office_text().replace("_doors_report(_doors_census(",
                                      "_doors_report(_NO_CALL_HERE(")
        self.assertNotIn("_doors_report(_doors_census(", text)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("зовов двери замера", detail)

    def test_an_unnamed_tree_in_the_call_is_not_satisfied(self):
        """Звено 2: зов есть, деревьев не назвали — чтение ВХОЛОСТУЮ."""
        text = _office_text().replace(
            "                    data_dir=_cards_ddir, repo_root=receipt_root,\n"
            "                    tracker_dir=_tracker)):",
            "                    data_dir=_cards_ddir)):")
        self.assertNotIn("tracker_dir=_tracker)):", text)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("не назвал деревья", detail)
        self.assertIn("repo_root", detail)
        self.assertIn("tracker_dir", detail)

    def test_losing_the_print_door_import_is_not_satisfied(self):
        """Звено 3: дверь ПЕЧАТИ у прибора не ввезена — формат разойдётся."""
        text = _office_text().replace("                report as _doors_report,\n", "")
        self.assertNotIn("report as _doors_report,", text)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("обе двери", detail)

    def test_a_second_import_of_the_prober_is_not_satisfied(self):
        """Два ввоза — два места разойтись молча."""
        text = _office_text().replace(
            "def main(",
            f"from {MODULE} import census, report  # второй ввоз\n\n\ndef main(", 1)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("РОВНО ОДИН", detail)

    def test_writing_the_name_into_the_ratchet_baseline_is_not_satisfied(self):
        """Звено 4: инв. #16 — база гасит сторожа, а не чинит предмет."""
        doc = json.loads((REPO / BASELINE_REL).read_text(encoding="utf-8"))
        doc["scripts"] = sorted(set(doc.get("scripts", ())) | {STEM})
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, baseline=doc))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("инв. #16", detail)

    def test_a_missing_prober_is_unmeasured_not_a_finding(self):
        """Прибора нет ⇒ НЕ ИЗМЕРЕНО, а не «проводки нет»: третий исход (инв. #17)."""
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, with_census=False))
        self.assertEqual(verdict, ca.UNMEASURED, detail)

    def test_a_prober_without_the_print_door_is_unmeasured(self):
        """У прибора нет двери `report` ⇒ НЕ ИЗМЕРЕНО: проводку мерить нечем.
        Это НЕ то же, что «ввоз двери снят у читателя» (звено 3 выше): там
        прибор цел и виноват читатель, здесь мерить нечем вовсе."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            src = Path(root, CENSUS_REL).read_text(encoding="utf-8")
            Path(root, CENSUS_REL).write_text(
                src.replace("def report(", "def _report_renamed("), encoding="utf-8")
            verdict, detail = _run(root)
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("report", detail)

    def test_a_different_tree_than_the_peer_section_is_not_satisfied(self):
        """Имена дверей без их ЗНАЧЕНИЙ — половина вопроса.

        Зов, назвавший `repo_root=` трекером, мерку по ИМЕНАМ проходит и
        отвечает о другом дереве. Паритет с соседним разделом ADR-208 —
        единственное, что это ловит (класс ADR-1081).
        """
        text = _office_text().replace("data_dir=_cards_ddir, repo_root=receipt_root,",
                                      "data_dir=_tracker, repo_root=receipt_root,")
        self.assertIn("data_dir=_tracker", text)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("ADR-1081", detail)

    def test_a_prober_answering_unmeasured_is_unmeasured(self):
        """Замер объявил себя НЕ ИЗМЕРЕННЫМ ⇒ это ответ о ДЕРЕВЕ, не о проводке."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _scene(tmp)
            src = Path(root, CENSUS_REL).read_text(encoding="utf-8")
            anchor = '    return {"state": "measured", "scanned": len(rows), "rows": rows,'
            self.assertEqual(src.count(anchor), 1)
            Path(root, CENSUS_REL).write_text(
                src.replace(anchor, '    return {"state": "unmeasured", "reason": '
                                    '"сцена", "scanned": len(rows), "rows": rows,'),
                encoding="utf-8")
            verdict, detail = _run(root)
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("сцена", detail)

    def test_a_textually_invisible_import_is_still_caught_as_an_orphan(self):
        """Звено «храповик больше не числит сиротой» НЕ сводится к звену ввоза,
        и сцена это РАЗЛИЧАЕТ.

        Детектор храповика текстовый (`scripts\\.<stem>` регуляркой), а проба
        синтаксическая (`ast.ImportFrom.module`). `from scripts . <stem> import`
        — законный Python, у которого `module` ТОТ ЖЕ, а подстроки НЕТ: ввоз и
        зов пробу убеждают, а храповик по-прежнему зовёт прибор сиротой. Без
        этой сцены мутация «снять проверку `stem in orphans`» ВЫЖИВАЛА бы, то
        есть проба зеленела бы на проводке, которой храповик не видит.
        """
        text = _office_text().replace(
            f"from {MODULE} import (", "from scripts . probe_numbers_door_census import (")
        self.assertNotIn(f"from {MODULE} import (", text)
        self.assertIn("scripts . probe_numbers_door_census", text)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("сиротой", detail)

    def test_an_argument_is_refused(self):
        verdict, detail = ca.PROBES[PROBE]("что-нибудь")
        self.assertEqual(verdict, ca.UNMEASURED, detail)


class AMentionIsNotCreditedAsACall(unittest.TestCase):
    """ОБРАТНАЯ СТОРОНА мерки: проверка по подстроке пережила бы снятие зова."""

    def test_the_name_inside_a_string_is_not_a_call(self):
        fake = ast.parse("def main():\n    print('_doors_census(data_dir=1)')\n")
        calls = [c for c in ast.walk(fake)
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                 and c.func.id == "_doors_census"]
        self.assertEqual(calls, [])

    def test_a_bare_import_alone_would_still_be_not_satisfied(self):
        """Голый ввоз без зова — ровно то ложное усиление, которым гасится
        детектор храповика; проба обязана его ОТВЕРГНУТЬ."""
        text = _office_text().replace("_doors_report(_doors_census(",
                                      "_doors_report(_mention_only(")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, _ = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED)


class NamingTheTreesChangesTheAnswer(unittest.TestCase):
    """Проводка НЕ декоративна, и это ЗАМЕР, а не рассуждение.

    Если бы ответ переписи не зависел от названных деревьев, зов без имён был
    бы равноценен — и звено 2 выше оказалось бы украшением.
    """

    def test_the_two_calls_differ(self):
        sys.path.insert(0, str(REPO))
        try:
            from scripts.probe_numbers_door_census import census
        finally:
            sys.path.pop(0)
        bare = census()
        named = census(data_dir=str(REPO / "data"), repo_root=str(REPO),
                       tracker_dir=str(REPO / "nimbalyst-local" / "tracker"))
        self.assertEqual(bare["state"], "measured")
        self.assertEqual(named["state"], "measured")
        self.assertNotEqual(bare["by_state"], named["by_state"])
        self.assertGreater(bare["by_state"].get("module_tree", 0), 0,
                           "без имён деревьев перепись обязана отвечать «дерево "
                           "МОДУЛЯ» — иначе звено 2 ничего не стои́т")
        self.assertGreater(named["by_state"].get("named", 0), 0,
                           "с именами деревьев хотя бы одна проба обязана получить "
                           "дерево дверью `data_dir`")
        self.assertEqual(named["by_state"].get("module_tree", 0), 0)


class TheSegmentIsClocked(unittest.TestCase):
    """Новая перепись шага 0-офис обязана быть обёрнута часами: иначе её цена
    не названа, а сторож `census_block_census` числит её `unclocked`."""

    def test_office_names_the_segment_and_clocks_it(self):
        sys.path.insert(0, str(REPO))
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "_office_for_door_census_test", REPO / OFFICE_REL)
            assert spec and spec.loader
            office = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(office)
        finally:
            sys.path.pop(0)
        got = office.census_block_census(str(REPO / OFFICE_REL))
        self.assertIsNotNone(got, "исходник шага не разобран — это третий исход")
        self.assertEqual(got["unclocked"], [],
                         "перепись без часов: её цена не названа")

    def test_the_segment_call_lives_under_a_timed_with(self):
        tree = ast.parse(_office_text())
        parents = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[id(child)] = node
        call = [c for c in ast.walk(tree)
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                and c.func.id == "_doors_census"]
        self.assertEqual(len(call), 1)
        node = call[0]
        timed = False
        while id(node) in parents:
            node = parents[id(node)]
            if isinstance(node, ast.With) and any(
                    isinstance(i.context_expr, ast.Call)
                    and isinstance(i.context_expr.func, ast.Attribute)
                    and i.context_expr.func.attr == "timed"
                    for i in node.items):
                timed = True
                break
        self.assertTrue(timed, "зов переписи не под `with _SEG.timed(...)`")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
