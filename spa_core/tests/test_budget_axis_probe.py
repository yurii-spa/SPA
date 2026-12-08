"""Приёмка ПРОБЫ `budget_axis_reaches_a_live_reader` (ADR-1212).

**Зачем у пробы своя батарея.** Заказ G1170 п. 5 и урок ADR-1211: у пробы приёмки может не
быть НИ ОДНОЙ сцены, и тогда она подтверждает проводку, которой никто не проверял. Мутация,
снимающая любое звено такой пробы, выживает молча, а карточка числится закрытой.

**Сцена — МИНИМАЛЬНОЕ дерево, а не копия репозитория.** Проба читает ровно три файла
(`scripts/bounded_countdown_probe.py`, `scripts/consume_office_reports.py`,
`spa_core/tests/unwired_scripts_baseline.json`), поэтому сцена собирает их, и каждая следующая
отличается от чистой РОВНО одной правкой текста. Копия всего дерева на каждую сцену была бы
дорогой на Linux (там нет `clonefile`) и всё равно не различала бы звенья точнее.

Живой замер (~11 с) стои́т ПОСЛЕДНИМ в самой пробе, поэтому все рваные сцены ниже возвращаются
ДО него и стоят миллисекунды. Чистая сцена здесь НЕ гоняется: она есть у шага 0-офис и у
`card_acceptance` на живом дереве, и дублировать её тут значило бы платить 11 с за уже
измеренное.
"""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from spa_core.monitoring.card_acceptance import (
    NOT_SATISFIED, PROBES, SATISFIED, UNMEASURED,
)

_REPO = Path(__file__).resolve().parents[2]
_PROBE_REL = Path("scripts") / "bounded_countdown_probe.py"
_OFFICE_REL = Path("scripts") / "consume_office_reports.py"
_BASE_REL = Path("spa_core") / "tests" / "unwired_scripts_baseline.json"
_RND_REL = Path("docs") / "DYNAMIC_LEVERAGE_GUARDIAN.md"


def _scene(**edits):
    """Минимальное дерево сцены. `edits` — правки ТЕКСТА по относительному пути."""
    root = Path(tempfile.mkdtemp(prefix="spa_budget_probe_"))
    for rel in (_PROBE_REL, _OFFICE_REL, _BASE_REL, _RND_REL):
        src = _REPO / rel
        if not src.exists():
            continue
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, root / rel)
    for rel, (old, new) in edits.items():
        path = root / rel
        text = path.read_text(encoding="utf-8")
        # Якорь обязан быть УНИКАЛЕН: правка, ушедшая в чужое место, читалась бы как
        # «звено цело» (урок G1170 п. 5 про столкновение якорей).
        assert text.count(old) == 1, f"якорь не уникален в {rel}: {text.count(old)} вхождений"
        path.write_text(text.replace(old, new), encoding="utf-8")
    return root


def _ask(root):
    return PROBES["budget_axis_reaches_a_live_reader"](None, repo_root=str(root))


class TheProbeRefusesInsteadOfGuessing(unittest.TestCase):
    """«Нечем измерить» никогда не выдаётся за «исполнено» (инв. #17)."""

    def test_an_argument_is_refused_because_the_criterion_is_named_whole(self):
        state, why = PROBES["budget_axis_reaches_a_live_reader"]("что-нибудь")
        self.assertEqual(state, UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_a_tree_without_the_prober_is_unmeasured_not_satisfied(self):
        root = Path(tempfile.mkdtemp(prefix="spa_budget_probe_empty_"))
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(state, UNMEASURED)
        # Пустое дерево: `spec` создаётся и у отсутствующего файла, поэтому отказ
        # приходит на ИСПОЛНЕНИИ модуля, и причина называется дословно.
        self.assertIn("не ввозится", why)

    def test_a_prober_without_the_budget_door_is_unmeasured(self):
        root = _scene(**{str(_PROBE_REL): ("def verdict_of_budget(",
                                           "def verdict_of_budget_RENAMED(")})
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(state, UNMEASURED)
        self.assertIn("verdict_of_budget", why)

    def test_a_prober_without_the_kind_vocabulary_is_unmeasured(self):
        root = _scene(**{str(_PROBE_REL): ("BUDGET_PLACES = (", "BUDGET_PLACES_RENAMED = (")})
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(state, UNMEASURED)
        self.assertIn("BUDGET_PLACES", why)


    def test_a_kind_vocabulary_that_is_not_a_tuple_is_unmeasured(self):
        # РАЗЛИЧАЮЩАЯ сцена звена 1, и без неё звено выглядело бы избыточным: список
        # вместо кортежа РАСПАКОВЫВАЕТСЯ и работает, прибор отвечает `satisfied`, и
        # замкнутость словаря оказывается незаявленной. Мутант M33 первого прогона
        # («не спрашивать словарь вовсе») выжил именно потому, что такой сцены не было:
        # переименование имени даёт `NameError` и то же «не измерено» по ДРУГОЙ причине.
        root = _scene(**{str(_PROBE_REL): (
            'BUDGET_VERDICTS = ("BUDGET_HONOURED", "BUDGET_BLOWN", "BUDGET_UNMEASURED")',
            'BUDGET_VERDICTS = ["BUDGET_HONOURED", "BUDGET_BLOWN", "BUDGET_UNMEASURED"]')})
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(state, UNMEASURED)
        self.assertIn("род ответа не объявлен", why)

    def test_a_missing_exit_code_door_is_unmeasured_not_a_crash(self):
        # РАЗЛИЧАЮЩАЯ сцена для перечня дверей: без него звено 4 зовёт отсутствующий
        # `exit_code_of` и поднимает `AttributeError` НАРУЖУ пробы — реестр проб падал бы
        # целиком. Мутант M34 первого прогона выжил из-за отсутствия этой сцены.
        root = _scene(**{str(_PROBE_REL): ("def exit_code_of(doc:",
                                           "def exit_code_of_RENAMED(doc:")})
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(state, UNMEASURED)
        self.assertIn("exit_code_of", why)
        self.assertIn("вторую ось мерить нечем", why)


class EachTornLinkIsNamedAndRed(unittest.TestCase):
    """У каждого звена — своя сцена, и она рвёт РОВНО его. Звено без сцены есть звено,
    чью мутацию не убивает ничто."""

    def _torn(self, rel, old, new):
        root = _scene(**{str(rel): (old, new)})
        try:
            return _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_budget_computed_after_the_canary_disappears_and_is_caught(self):
        # НЕСУЩЕЕ звено ADR-1212: ось, посчитанная после досрочного выхода, пропадает
        # ровно в том случае, ради которого написана.
        state, why = self._torn(_PROBE_REL,
                                '"series": series, "budget": budget,',
                                '"series": series,')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("пропала", why)

    def test_a_budget_that_calls_a_blowout_honoured_is_caught(self):
        state, why = self._torn(_PROBE_REL,
                                '    if wall <= limit:\n        return "honoured", None, None',
                                '    if True:\n        return "honoured", None, None')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("BUDGET_HONOURED", why)

    def test_a_report_without_the_budget_line_is_caught(self):
        state, why = self._torn(_PROBE_REL,
                                'out.append(f"БЮДЖЕТ: {bud.get',
                                'out.append(f"безымянно: {bud.get')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("не доходит до печати", why)

    def test_an_exit_code_that_is_not_fail_closed_on_the_second_axis_is_caught(self):
        state, why = self._torn(
            _PROBE_REL,
            # Якорь сужен до ОДНОГО слагаемого условия: с 08.12 (ADR-1215) у fail-CLOSED
            # четыре слагаемых, и мутация по-прежнему снимает РОВНО слагаемое БЮДЖЕТА —
            # предмет этой сцены не изменился ни на йоту.
            'doc.get("verdict") == _V_UNMEASURED or budget == _B_UNMEASURED',
            'doc.get("verdict") == _V_UNMEASURED')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("fail-CLOSED", why)

    def test_an_exit_code_that_hides_the_finding_is_caught(self):
        # Якорь переехал вместе с кодом: с 08.12 (ADR-1215) находку даёт любая из трёх осей,
        # и сцена гасит ВСЮ ветку находки — то есть прежнее утверждение целиком.
        state, why = self._torn(
            _PROBE_REL,
            "    if budget == _B_BLOWN or deadline == _D_OVERSTAYED or equiv == _E_STALE:\n"
            "        return 1",
            "    if False:\n        return 1")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("fail-CLOSED", why)

    def test_a_reader_that_does_not_import_the_door_is_caught(self):
        state, why = self._torn(
            _OFFICE_REL,
            "from scripts.bounded_countdown_probe import verdict as _bcp_verdict",
            "import scripts.bounded_countdown_probe  # ввоз без двери")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("не ввозит", why)

    def test_a_reader_that_imports_the_door_twice_is_caught(self):
        state, why = self._torn(
            _OFFICE_REL,
            "from scripts.bounded_countdown_probe import verdict as _bcp_verdict",
            "from scripts.bounded_countdown_probe import verdict as _bcp_verdict\n"
            "            from scripts.bounded_countdown_probe import verdict as _twin")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("ввозов прибора ОТСЧЁТА у читателя 2", why)

    def test_a_reader_that_calls_the_door_twice_is_caught(self):
        state, why = self._torn(
            _OFFICE_REL,
            "_bcp_code, _bcp_lines, _ = _bcp_verdict([])",
            "_bcp_code, _bcp_lines, _ = _bcp_verdict([])\n"
            "            _twice = _bcp_verdict([])")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("зовов двери вердикта ОТСЧЁТА у читателя 2", why)

    def test_a_reader_that_reads_the_door_for_nothing_is_caught(self):
        # Чтение ВХОЛОСТУЮ: замер идёт, а шаг о нём молчит.
        state, why = self._torn(
            _OFFICE_REL,
            "            for _ln in _bcp_lines:\n                print(f\"   {_ln}\")",
            "            pass")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("ВХОЛОСТУЮ", why)

    def test_a_stem_written_into_the_baseline_is_caught(self):
        root = _scene()
        try:
            path = root / _BASE_REL
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["scripts"] = sorted(set(doc.get("scripts", ())) | {"bounded_countdown_probe"})
            path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(state, NOT_SATISFIED)
        # Утверждается НАЧАЛО фразы, а не подстрока: «НЕ дописан в базу» СОДЕРЖИТ
        # «дописан в базу», и подстрочная проверка зачла бы сообщение, говорящее
        # ОБРАТНОЕ тому, что произошло. Мутант M32 первого прогона выжил ровно здесь.
        self.assertTrue(why.startswith("bounded_countdown_probe дописан в базу"), why)
        self.assertNotIn("НЕ дописан", why)


class TheCleanSceneIsReachableAtAll(unittest.TestCase):
    """Обратная половина всех сцен выше: нерваное минимальное дерево НЕ краснеет ни одним
    звеном проводки. Без неё батарея не умела бы отличить «звено порвано» от «проба всегда
    красна», и каждая сцена подтверждала бы себя даром."""

    def test_an_untorn_minimal_tree_passes_every_wiring_link(self):
        root = _scene()
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        # Живой замер отвечает о ХОЗЯИНЕ, и на этой машине он может дать `unmeasured`
        # (вторая ось не снята) — это НЕ звено проводки. Поэтому утверждается ровно то,
        # что ни одно звено проводки не порвано.
        self.assertIn(state, (SATISFIED, UNMEASURED))
        self.assertNotEqual(state, NOT_SATISFIED)
        # Перечень — ДОСЛОВНЫЕ фразы отказов звеньев. «fail-CLOSED» сюда не входит
        # намеренно: это слово стои́т и в тексте УСПЕХА, и запрет на него краснел бы на
        # верном состоянии (ровно тот класс, против которого весь проект и пишется).
        for broken in ("пропала", "не доходит до печати", "не fail-CLOSED", "не ввозит",
                       "ВХОЛОСТУЮ", "дописан в базу", "числит"):
            self.assertNotIn(broken, why)


if __name__ == "__main__":
    unittest.main()
