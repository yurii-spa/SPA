"""Приёмка ПРОБЫ `os_deadline_axis_reaches_a_live_reader` (ADR-1215).

**Зачем у пробы своя батарея.** Урок ADR-1211 и заказ G1171 п. 7: у пробы приёмки может не
быть НИ ОДНОЙ сцены, и тогда она подтверждает проводку, которой никто не проверял. Мутация,
снимающая любое звено такой пробы, выживает молча, а карточка числится закрытой.

**Сцена — МИНИМАЛЬНОЕ дерево, а не копия репозитория.** Проба читает два файла
(`scripts/bounded_countdown_probe.py` и `scripts/consume_office_reports.py`), поэтому сцена
собирает их, и каждая следующая отличается от чистой РОВНО одной правкой текста с проверкой
`count(old) == 1`: правка, ушедшая в чужое место, читалась бы как «звено цело».

Живой замер (~11 с) стои́т ПОСЛЕДНИМ в самой пробе, поэтому все рваные сцены ниже возвращаются
ДО него и стоят миллисекунды. Чистая сцена гоняется ОДИН раз — обратной половиной батареи.
"""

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
_NAME = "os_deadline_axis_reaches_a_live_reader"


def _scene(**edits):
    root = Path(tempfile.mkdtemp(prefix="spa_deadline_probe_"))
    for rel in (_PROBE_REL, _OFFICE_REL):
        src = _REPO / rel
        if not src.exists():
            continue
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, root / rel)
    for rel, (old, new) in edits.items():
        path = root / rel
        text = path.read_text(encoding="utf-8")
        assert text.count(old) == 1, f"якорь не уникален в {rel}: {text.count(old)} вхождений"
        path.write_text(text.replace(old, new), encoding="utf-8")
    return root


def _ask(root):
    return PROBES[_NAME](None, repo_root=str(root))


def _torn(rel, old, new):
    root = _scene(**{str(rel): (old, new)})
    try:
        return _ask(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)


class TheProbeRefusesInsteadOfGuessing(unittest.TestCase):
    """«Нечем измерить» никогда не выдаётся за «исполнено» (инв. #17)."""

    def test_an_argument_is_refused_because_the_criterion_is_named_whole(self):
        state, why = PROBES[_NAME]("что-нибудь")
        self.assertEqual(state, UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_a_tree_without_the_prober_is_unmeasured_not_satisfied(self):
        root = Path(tempfile.mkdtemp(prefix="spa_deadline_probe_empty_"))
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(state, UNMEASURED)
        self.assertIn("не ввозится", why)

    def test_a_prober_without_the_deadline_door_is_unmeasured(self):
        state, why = _torn(_PROBE_REL, "def verdict_of_deadline(",
                           "def verdict_of_deadline_RENAMED(")
        self.assertEqual(state, UNMEASURED)
        self.assertIn("verdict_of_deadline", why)
        self.assertIn("третью ось мерить нечем", why)

    def test_a_prober_without_the_equivalence_door_is_unmeasured(self):
        state, why = _torn(_PROBE_REL, "def verdict_of_equivalence(",
                           "def verdict_of_equivalence_RENAMED(")
        self.assertEqual(state, UNMEASURED)
        self.assertIn("verdict_of_equivalence", why)

    def test_a_prober_without_the_bare_door_is_unmeasured(self):
        state, why = _torn(_PROBE_REL, "def bare_deadline_overstays(",
                           "def bare_deadline_overstays_RENAMED(")
        self.assertEqual(state, UNMEASURED)
        self.assertIn("bare_deadline_overstays", why)

    def test_a_prober_without_the_side_vocabulary_is_unmeasured(self):
        state, why = _torn(_PROBE_REL, "DEADLINE_SIDES = (", "DEADLINE_SIDES_RENAMED = (")
        self.assertEqual(state, UNMEASURED)
        self.assertIn("DEADLINE_SIDES", why)

    def test_a_vocabulary_that_is_not_a_tuple_is_unmeasured(self):
        # РАЗЛИЧАЮЩАЯ сцена звена 1: СПИСОК вместо кортежа распаковывается и работает, и без
        # этой сцены звено выглядело бы избыточным (дословно урок мутанта M33 цикла #1373 —
        # переименование даёт `NameError` и то же «не измерено» по ДРУГОЙ причине).
        state, why = _torn(
            _PROBE_REL,
            'EQUIV_VERDICTS = ("EQUIV_HOLDS", "EQUIV_STALE", "EQUIV_UNMEASURED")',
            'EQUIV_VERDICTS = ["EQUIV_HOLDS", "EQUIV_STALE", "EQUIV_UNMEASURED"]')
        self.assertEqual(state, UNMEASURED)
        self.assertIn("род ответа не объявлен", why)


class EachTornLinkIsNamedAndRed(unittest.TestCase):
    """У каждого звена — своя сцена, и она рвёт РОВНО его."""

    def test_an_axis_reduced_to_the_budget_is_caught(self):
        # НЕСУЩЕЕ звено 2: стена соблюдена, срок пересижен. Сведи третью ось ко второй — и
        # вердикт станет «выдержан», то есть предел объявят соблюдённым, не спросив о нём.
        state, why = _torn(_PROBE_REL,
                           "    if held > limit:\n        over_x =",
                           "    if False:\n        over_x =")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("свести третью ось ко второй", why)

    def test_a_narrowed_set_of_sides_is_caught(self):
        # НЕСУЩЕЕ звено 3: сузь охват до стороны, которую смотрит бюджет, — и находка 08.12
        # (10/10 на `sleep_under_limit`) исчезнет МОЛЧА, без единого красного теста.
        state, why = _torn(_PROBE_REL,
                           'DEADLINE_SIDES = ("busy_under_limit", "busy_over_limit",\n'
                           '                  "sleep_under_limit", "sleep_over_limit")',
                           'DEADLINE_SIDES = ("busy_under_limit",)')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("вместо четырёх", why)

    def test_a_side_share_that_is_not_named_is_caught(self):
        state, why = _torn(_PROBE_REL,
                           'hit = [n for n in DEADLINE_SIDES if judged[n]["overstayed_n"]]',
                           'hit = list(DEADLINE_SIDES)')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("вместо ['sleep_under_limit']", why)

    def test_an_empty_side_read_as_clean_is_caught(self):
        state, why = _torn(
            _PROBE_REL,
            '    empty = [n for n in DEADLINE_SIDES if not judged[n]["n"]]\n'
            '    if empty:\n'
            '        return {**doc, "verdict": _D_UNMEASURED, "reason": (',
            '    empty = [n for n in DEADLINE_SIDES if not judged[n]["n"]]\n'
            '    if False:\n'
            '        return {**doc, "verdict": _D_UNMEASURED, "reason": (')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("тихий ноль", why)

    def test_the_axis_computed_after_the_canary_disappears_and_is_caught(self):
        # Звено 4: ось, посчитанная после досрочного выхода первой, пропадает ровно в том
        # случае, ради которого написана (дословный урок ADR-1212 на новой оси).
        state, why = _torn(_PROBE_REL,
                           '"deadline": deadline, "equivalence": equivalence,',
                           '"equivalence": equivalence,')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("пропал", why)

    def test_a_report_without_the_deadline_line_is_caught(self):
        state, why = _torn(_PROBE_REL,
                           'out.append(f"СРОК В ОС: {dl.get',
                           'out.append(f"безымянно: {dl.get')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("не доходит до печати", why)

    def test_a_report_without_the_equivalence_line_is_caught(self):
        state, why = _torn(
            _PROBE_REL,
            'out.append(f"ЭКВИВАЛЕНТНОСТЬ child_work_s×limit_s: {eq.get',
            'out.append(f"безымянно: {eq.get')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("не доходит до печати", why)

    def test_an_exit_code_that_is_not_fail_closed_on_the_third_axis_is_caught(self):
        state, why = _torn(
            _PROBE_REL,
            "            or deadline == _D_UNMEASURED or equiv == _E_UNMEASURED):",
            "            or equiv == _E_UNMEASURED):")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("fail-CLOSED", why)

    def test_an_exit_code_that_hides_the_deadline_finding_is_caught(self):
        state, why = _torn(
            _PROBE_REL,
            "if budget == _B_BLOWN or deadline == _D_OVERSTAYED or equiv == _E_STALE:",
            "if budget == _B_BLOWN or equiv == _E_STALE:")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("fail-CLOSED", why)

    def test_an_equivalence_that_can_never_go_stale_is_caught(self):
        # Звено 7: «эквивалентен» без живого читателя устаревает МОЛЧА (класс ADR-1185).
        state, why = _torn(_PROBE_REL,
                           "    if (child > limit) != (work > limit):",
                           "    if False:")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("устаревшая эквивалентность не названа находкой", why)

    def test_an_equivalence_that_is_always_stale_is_caught_too(self):
        # Обратная половина звена 7: мерка, краснеющая ВСЕГДА, различать не умеет, и её
        # «находка» ничего не стои́т.
        state, why = _torn(_PROBE_REL,
                           '    return {**doc, "verdict": _E_HOLDS, "reason": (',
                           '    return {**doc, "verdict": _E_STALE, "reason": (')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("ответил", why)
        self.assertIn("EQUIV_HOLDS", why)

    def test_a_reader_that_does_not_import_the_door_is_caught(self):
        state, why = _torn(
            _OFFICE_REL,
            "from scripts.bounded_countdown_probe import verdict as _bcp_verdict",
            "import scripts.bounded_countdown_probe  # ввоз без двери")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("обязан РОВНО один раз", why)

    def test_a_reader_that_calls_the_door_twice_is_caught(self):
        state, why = _torn(
            _OFFICE_REL,
            "_bcp_code, _bcp_lines, _ = _bcp_verdict([])",
            "_bcp_code, _bcp_lines, _ = _bcp_verdict([])\n"
            "            _twice = _bcp_verdict([])")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("зовов двери вердикта ОТСЧЁТА у читателя 2", why)

    def test_a_reader_that_reads_the_door_for_nothing_is_caught(self):
        state, why = _torn(
            _OFFICE_REL,
            "            for _ln in _bcp_lines:\n                print(f\"   {_ln}\")",
            "            pass")
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("ВХОЛОСТУЮ", why)


class TheLiveMeasurementIsSeparatedFromTheWiring(unittest.TestCase):
    """Ответ о ХОЗЯИНЕ и ответ о ПРОВОДКЕ — разные утверждения, и путать их нельзя.

    Сцены ниже рвут РЕАЛЬНЫЕ двери замера (`_row`), не трогая инъектируемые: рукотворные
    сцены звеньев проходят как прежде, а живой замер меняет ответ. Без них звенья «живой
    замер не измерен ⇒ unmeasured» и «живой замер устарел ⇒ not_satisfied» не убивались бы
    ни одной мутацией.
    """

    def test_a_host_whose_axis_cannot_be_measured_is_unmeasured_not_satisfied(self):
        state, why = _torn(_PROBE_REL,
                           '"timed_acquire_s": gap("t_timed_acquire", "t_timed_acquire_done")',
                           '"timed_acquire_s": None')
        self.assertEqual(state, UNMEASURED)
        self.assertIn("третью ось НЕ ИЗМЕРЕННОЙ", why)
        self.assertIn("о ХОЗЯИНЕ", why)

    def test_a_live_equivalence_that_went_stale_is_not_satisfied_not_satisfied_quietly(self):
        # Устаревшая эквивалентность — НЕ свойство хозяина: записанное решение по паре
        # больше не верно, и выдать это за `satisfied` значило бы подтвердить запись,
        # которую сам замер опроверг.
        state, why = _torn(_PROBE_REL,
                           '"child_work_s": gap("t_child_enter", "t_child_exit")',
                           '"child_work_s": 0.0')
        self.assertEqual(state, NOT_SATISFIED)
        self.assertIn("эквивалентность УСТАРЕВШЕЙ", why)


class TheCleanSceneIsReachableAtAll(unittest.TestCase):
    """Обратная половина ВСЕХ сцен выше: нерваное минимальное дерево НЕ краснеет ни одним
    звеном проводки. Без неё батарея не умела бы отличить «звено порвано» от «проба всегда
    красна», и каждая сцена подтверждала бы себя даром."""

    def test_an_untorn_minimal_tree_passes_every_wiring_link(self):
        root = _scene()
        try:
            state, why = _ask(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        # Живой замер отвечает о ХОЗЯИНЕ и его планировщике, и на этой машине он может дать
        # `unmeasured` — это НЕ звено проводки. Поэтому утверждается ровно то, что ни одно
        # звено проводки не порвано.
        self.assertIn(state, (SATISFIED, UNMEASURED))
        self.assertNotEqual(state, NOT_SATISFIED)
        # Перечень — ДОСЛОВНЫЕ фразы отказов звеньев. Слова «fail-CLOSED» среди них нет
        # намеренно: оно стои́т и в тексте успеха, и запрет на него краснел бы на верном
        # состоянии — ровно тот класс, против которого весь этот проект и пишется.
        for phrase in ("свести третью ось ко второй", "вместо четырёх", "тихий ноль",
                       "не доходит до печати", "устаревшая эквивалентность",
                       "ВХОЛОСТУЮ", "обязан РОВНО один раз"):
            self.assertNotIn(phrase, why)


if __name__ == "__main__":
    unittest.main()
