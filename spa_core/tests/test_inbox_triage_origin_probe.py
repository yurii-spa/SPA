"""Проба приёмки `inbox_triage_names_what_origin_hides` (ADR-1214) — сцены СВОИ.

Каждая сцена рвёт РОВНО ОДНО звено ПРОБЫ на МИНИМАЛЬНОМ дереве (производитель + очередь)
и ждёт названный исход. Рядом стои́т обратная половина: проба, которая на любых байтах
отвечает `satisfied`, подтверждает не работу, а себя.

**Критерий пробы не её собственный.** Он написан прозой в карточке
`inbox-determinirovannyi-razbor-vhodyaschih-mer` 28.10.2026 (ADR-851), за 41 сутки до этой
работы: «на сцене подмножества разбор НАЗЫВАЕТ число невидимых и не выдаёт локальное число
за полное; на сцене полного совпадения — говорит „измерено и равно“ явно; контроль в обе
стороны». Проба делает прозу машинной; мерку, выбранную ПОСЛЕ работы, поверить нечем.

Дерево — ВХОД пробы (`repo_root=`), и именно поэтому сцены возможны: проба грузит
производителя ИЗ названного дерева, а не из установленного пакета.
"""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from spa_core.monitoring import card_acceptance as ca

PROBE_NAME = "inbox_triage_names_what_origin_hides"
_REL = Path("spa_core") / "owner_queue" / "triage.py"


def _probe(root: Path):
    return ca.PROBES[PROBE_NAME](None, repo_root=str(root))


class _Tree(unittest.TestCase):
    """Минимальное дерево: настоящий производитель + пустая очередь.

    Очередь пустая НАМЕРЕННО: живой замер пробы по такому дереву честно даёт нули либо
    `unmeasured`, и ни то, ни другое звеном не является — звенья проверяются её
    собственными сценами на одноразовом репозитории.
    """

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / _REL.parent).mkdir(parents=True)
        shutil.copy2(Path(ca.REPO_ROOT) / _REL, self.root / _REL)
        (self.root / "nimbalyst-local" / "tracker").mkdir(parents=True)
        self.addCleanup(self._tmp.cleanup)

    @property
    def src(self) -> Path:
        return self.root / _REL

    def patch(self, old: str, new: str) -> None:
        """Мутация с ЯКОРЕМ: якорь обязан быть УНИКАЛЕН, иначе правка уйдёт не туда."""
        text = self.src.read_text(encoding="utf-8")
        self.assertEqual(text.count(old), 1,
                         f"якорь не уникален ({text.count(old)}): {old!r}")
        self.src.write_text(text.replace(old, new, 1), encoding="utf-8")


class WholeTreePasses(_Tree):
    def test_untouched_producer_satisfies_the_probe(self):
        """Обратная половина всех сцен ниже: целое дерево проба ПРИНИМАЕТ."""
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.SATISFIED, detail)


class ProbeRefusesWithoutAnInstrument(_Tree):
    def test_missing_producer_is_unmeasured_not_a_failure(self):
        self.src.unlink()
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.UNMEASURED, detail)

    def test_unparsable_producer_is_unmeasured(self):
        self.src.write_text("def oops(:\n", encoding="utf-8")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.UNMEASURED, detail)

    def test_missing_door_is_unmeasured(self):
        self.patch("def origin_line(rep: Dict) -> str:", "def origin_phrase(rep) -> str:")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("origin_line", detail)

    def test_missing_outcome_word_is_unmeasured(self):
        self.patch('ORIGIN_UNMEASURED = "unmeasured"', "ORIGIN_UNMEASURED = None")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.UNMEASURED, detail)

    def test_missing_terminal_dictionary_is_unmeasured(self):
        self.patch("TERMINAL_STATUSES = frozenset({", "TERMINAL_STATUSES = ({")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("TERMINAL_STATUSES", detail)

    def test_argument_is_refused_because_the_criterion_is_whole(self):
        verdict, detail = ca.PROBES[PROBE_NAME]("что-нибудь")
        self.assertEqual(verdict, ca.UNMEASURED, detail)


class ProbeCatchesASilentAxis(_Tree):
    def test_axis_that_never_counts_the_invisible_is_not_satisfied(self):
        """Локальное число выдано за полное — ровно предмет карточки."""
        self.patch('"origin_invisible_total": len(hidden),',
                   '"origin_invisible_total": 0,')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)

    def test_axis_that_counts_but_does_not_split_the_open_ones_is_not_satisfied(self):
        self.patch('"origin_invisible_new": sum(c.status == "new" for c in hidden),',
                   '"origin_invisible_new": 0,')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)

    def test_axis_blind_to_phantoms_is_not_satisfied(self):
        """Вторая сторона ошибки — та, что зовёт делать сделанное."""
        self.patch("if c.card_id in local_new and c.status in TERMINAL_STATUSES)",
                   "if c.card_id in local_new and c.status in ())")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)

    def test_phantoms_counted_but_not_named_is_not_satisfied(self):
        # Адрес якоря сдвинут ADR-1231 (за `phantom` теперь запятая, а не скобка).
        # Мутация ТА ЖЕ: фантомы посчитаны, но не названы поимённо.
        self.patch('"origin_phantom_cards": phantom,', '"origin_phantom_cards": [],')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("поимённо", detail)

    def test_open_status_treated_as_terminal_is_caught(self):
        """Расширить словарь закрытых значило бы прятать живую работу под видом фантома."""
        self.patch('"done", "owner-done", "owner-accepted", "ingested", "cancelled", "dropped",',
                   '"done", "owner-done", "owner-accepted", "ingested", "cancelled",\n'
                   '    "dropped", "in-progress", "new",')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)


class ProbeCatchesAPhraseThatSaysNothing(_Tree):
    def test_one_phrase_for_every_case_is_not_satisfied(self):
        self.patch('    verdict = rep.get("origin_axis")',
                   '    return "ось origin ИЗМЕРЕНА и РАВНА;"\n'
                   '    verdict = rep.get("origin_axis")')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)

    def test_equality_that_is_not_said_out_loud_is_not_satisfied(self):
        self.patch('f"ось origin ИЗМЕРЕНА и РАВНА ({ref} {sha}): невидимых дереву 0, "',
                   'f"ось origin: расхождений не нашлось ({ref} {sha}); "')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)

    def test_summary_without_the_ref_number_is_not_satisfied(self):
        self.patch('            f" {origin_line(rep)}"\n', "")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)


class ProbeCatchesAFailOpenThirdOutcome(_Tree):
    def test_unmeasured_turned_into_zeros_is_not_satisfied(self):
        """fail-OPEN тише красного, поэтому опаснее: ноль сказал бы «дереву видно всё»."""
        # Адрес якоря сдвинут ADR-1231: у блока появилась строка
        # `**ORIGIN_AXES_UNMEASURED}` (поля осей рода). Мутация ТА ЖЕ — третий исход
        # подменяется нулями, — и хвост осей остаётся «не измерено», чтобы мутация
        # била РОВНО по счётным полям, которые читает проба.
        self.patch('return {"origin_axis": ORIGIN_UNMEASURED, "origin_ref": ref,\n'
                   '                "origin_ref_sha": None, "origin_unmeasured": why,\n'
                   '                "origin_cards_total": None, "origin_new_total": None,\n'
                   '                "origin_invisible_total": None, "origin_invisible_new": None,\n'
                   '                "origin_phantom_new": None, "origin_phantom_cards": None,\n'
                   '                **ORIGIN_AXES_UNMEASURED}',
                   'return {"origin_axis": ORIGIN_MEASURED, "origin_ref": ref,\n'
                   '                "origin_ref_sha": None, "origin_unmeasured": why,\n'
                   '                "origin_cards_total": 0, "origin_new_total": 0,\n'
                   '                "origin_invisible_total": 0, "origin_invisible_new": 0,\n'
                   '                "origin_phantom_new": 0, "origin_phantom_cards": [],\n'
                   '                **ORIGIN_AXES_UNMEASURED}')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)

    def test_not_asked_collapsed_into_measured_zero_is_not_satisfied(self):
        self.patch('{"origin_axis": ORIGIN_NOT_ASKED, "origin_ref": None,',
                   '{"origin_axis": ORIGIN_MEASURED, "origin_ref": None,')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)


class ProbeCatchesASecondReadThrough(_Tree):
    def test_own_plumbing_in_the_producer_is_not_satisfied(self):
        """Вторая копия read-through и есть тот класс, что сама находка (карточка, п. 2)."""
        self.patch("import re\n", "import re\nimport subprocess\n")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("subprocess", detail)

    def test_a_git_literal_in_the_producer_is_not_satisfied(self):
        self.patch('ORIGIN_REF = "origin/main"',
                   'ORIGIN_REF = "origin/main"\n_PLUMB = ["git", "ls-tree"]')
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)

    def test_losing_the_single_door_import_is_not_satisfied(self):
        self.patch("    from spa_core.owner_queue import origin_view\n",
                   "    import spa_core.owner_queue.origin_view as origin_view\n")
        verdict, detail = _probe(self.root)
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("origin_view", detail)


class ProbeIsRegisteredAndWired(unittest.TestCase):
    def test_probe_is_in_the_registry_under_its_declared_name(self):
        self.assertIn(PROBE_NAME, ca.PROBES)

    def test_the_card_declares_this_probe(self):
        """Критерий объявлен У КАРТОЧКИ, а не только в коде: иначе приёмка не найдётся."""
        card = (Path(ca.REPO_ROOT) / "nimbalyst-local" / "tracker"
                / "inbox-determinirovannyi-razbor-vhodyaschih-mer.md")
        if not card.exists():
            self.skipTest(f"карточки нет в этом дереве: {card}")
        self.assertIn(f"acceptance_probe: {PROBE_NAME}",
                      card.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
