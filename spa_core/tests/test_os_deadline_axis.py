"""Приёмка ТРЕТЬЕЙ оси прибора ADR-1017 — «СРОК В ОС» — и перемера эквивалентности
второй названной пары (ADR-1215).

Предмет
───────────────────────────────────────────────────────────────────────────────
Замер ADR-1213 (цикл #1374) назвал у прибора `scripts/bounded_countdown_probe.py` ДВЕ пары
класса «мерка с одним предикатом там, где их два»: `timed_acquire_s × limit_s` и
`child_work_s × limit_s`. Обе печатались рядом со словом «предел» и не входили ни в один
вердикт. Прибор при этом говорил вслух, что ОСМЫСЛЕННОСТЬ сравнения он не судит, — решение
по каждой паре принимает читатель.

Решения приняты ЗАМЕРОМ 08.12, и они РАЗНЫЕ:

* `timed_acquire_s` — ЧЛЕН класса. Сторона `sleep_under_limit` даёт срок в ОС
  0.028841 … 0.089676 с при пределе 0.01 с, то есть пересиживание 10/10 в 2.9…9.0×, и ось
  БЮДЖЕТА этой стороны не смотрит ВООБЩЕ (она судит только `busy_under_limit`). Пара получила
  третью ось тем же порядком, что ADR-1212;
* `child_work_s` — ЭКВИВАЛЕНТНА. Числа нет ВОВСЕ ровно там, где предикат дал бы находку
  (20 строк из 40: ограниченный зов возвращается по сроку, ребёнок его переживает, отметка
  выхода не снята), а где есть — совпадает с объявлением сцены. Эквивалентность ИЗМЕРЕНА и
  ПЕРЕМЕРЯЕТСЯ каждый прогон: запись «эквивалентен» без живого читателя устаревает МОЛЧА
  (класс ADR-1185).

Правило батареи
───────────────────────────────────────────────────────────────────────────────
Все сцены здесь РУКОТВОРНЫЕ: ни одного живого потока, ни одной живой отметки времени. Исход
живой сцены зависит от того, как хозяину повезло с планировщиком, и тест, требующий от него
конкретного числа, был бы бомбой того же рода, что литеральный pid
(`.claude/rules/deployment.md` § «ЛИЧНОСТЬ ПРОЦЕССА»). Утверждения о ХОЗЯИНЕ живут в ADR, а
не здесь.
"""

import importlib.util
import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "bounded_countdown_probe_deadline", _REPO / "scripts" / "bounded_countdown_probe.py")
probe = importlib.util.module_from_spec(_SPEC)
sys.modules["bounded_countdown_probe_deadline"] = probe
_SPEC.loader.exec_module(probe)


def _row(*, limit_s=0.01, held=0.001, work_s=0.3, child=None, free=False):
    """Одна рукотворная строка наблюдения. Часов у неё нет — значит и удачи с GIL тоже."""
    return {"kind": "sleep", "work_s": work_s, "limit_s": limit_s,
            "timed_acquire_s": held, "child_work_s": child, "free_at_ask": free,
            "outcome": "timeout", "shim": True}


def _prim(*, limit_s=0.01, seconds=0.05, n=2):
    return [{"kind": "sleep", "work_s": 0.3, "limit_s": limit_s, "got": False,
             "seconds": seconds, "place": "honoured", "over_x": None} for _ in range(n)]


def _sides(**per_side):
    """Четыре стороны оси. По умолчанию все соблюдают срок — фон, против которого каждая
    сцена меняет РОВНО одну сторону."""
    out = {}
    for name in probe.DEADLINE_SIDES:
        rows = per_side.get(name)
        out[name] = rows if rows is not None else [_row(), _row()]
    return out


class OneRowIsJudgedByTheDurationNotTheOutcome(unittest.TestCase):
    """`classify_deadline_row` — чистая функция, и у неё ЧЕТЫРЕ различимых исхода (инв. #17)."""

    def test_a_call_inside_its_deadline_is_honoured(self):
        state, why = probe.classify_deadline_row(_row(limit_s=0.01, held=0.004))
        self.assertEqual(state, "honoured")
        self.assertIsNone(why)

    def test_exactly_at_the_deadline_is_honoured_the_boundary_is_conservative(self):
        # Та же граница, что у оси бюджета: сравнение строгое, ровно-в-предел соблюдено.
        state, _ = probe.classify_deadline_row(_row(limit_s=0.01, held=0.01))
        self.assertEqual(state, "honoured")

    def test_a_call_past_its_deadline_is_overstayed_and_the_reason_carries_both_numbers(self):
        state, why = probe.classify_deadline_row(_row(limit_s=0.01, held=0.089676))
        self.assertEqual(state, "overstayed")
        self.assertIn("0.089676", why)
        self.assertIn("0.01", why)
        self.assertIn("9.0×", why)

    def test_a_free_lock_at_the_ask_is_not_asked_never_honoured(self):
        # Несущая половина: замок свободен ⇒ срок в ОС не попадал ни на мгновение, и
        # выдержать было НЕЧЕГО. Подставь здесь `honoured` — и прибор объявил бы выдержку
        # без наблюдения.
        state, why = probe.classify_deadline_row(_row(limit_s=0.01, held=0.0, free=True))
        self.assertEqual(state, "not_asked")
        self.assertIn("НЕ ЗАПРАШИВАЛСЯ", why)

    def test_a_free_lock_is_not_asked_even_when_the_duration_would_be_an_overstay(self):
        # Обратная половина предыдущей: гейт стои́т ДО сравнения, а не после.
        state, _ = probe.classify_deadline_row(_row(limit_s=0.01, held=0.5, free=True))
        self.assertEqual(state, "not_asked")

    def test_a_missing_stamp_after_an_observed_ask_is_unmeasured_not_honoured(self):
        # Зов БЫЛ (свобода замка наблюдена), а длины его нет — честное «не измерено».
        state, why = probe.classify_deadline_row(_row(held=None, free=False))
        self.assertEqual(state, "unmeasured")
        self.assertIn("timed_acquire_s", why)

    def test_no_stamp_and_no_observation_at_all_is_not_asked_not_unmeasured(self):
        # Замер 08.12 поймал такую строку 1 из 40: `Condition.wait` не входился вовсе, флаг
        # прочитан уже установленным. Это ИЗМЕРЕННОЕ отсутствие вопроса, а не слепота, и
        # объявить его «не измерено» значило бы запирать всю ось редкой гонкой планировщика.
        state, why = probe.classify_deadline_row(_row(held=None, free=None))
        self.assertEqual(state, "not_asked")
        self.assertIn("НЕ ЗАПРАШИВАЛСЯ", why)
        self.assertIn("не было вовсе", why)

    def test_the_two_forms_of_not_asked_are_named_apart(self):
        # Обе формы дают одно состояние и РАЗНЫЕ причины: вердикт и причина сверяются
        # раздельно (урок #1373, мутанты M10/M32/M33/M34 — подмена причины при верном вердикте).
        _, free_why = probe.classify_deadline_row(_row(held=0.0, free=True))
        _, never_why = probe.classify_deadline_row(_row(held=None, free=None))
        self.assertIn("замок был свободен", free_why)
        self.assertNotIn("замок был свободен", never_why)
        self.assertNotEqual(free_why, never_why)

    def test_a_missing_limit_is_unmeasured_not_honoured(self):
        state, why = probe.classify_deadline_row(_row(limit_s=None))
        self.assertEqual(state, "unmeasured")
        self.assertIn("limit_s", why)

    def test_every_state_the_function_can_return_is_declared(self):
        seen = {probe.classify_deadline_row(r)[0] for r in (
            _row(held=0.004), _row(held=0.5), _row(free=True), _row(held=None))}
        self.assertEqual(seen, {"honoured", "overstayed", "not_asked", "unmeasured"})
        self.assertTrue(seen <= set(probe.DEADLINE_STATES))


class TheBareSceneAnswersTheSameQuestionWithoutTheShim(unittest.TestCase):
    """Второе наблюдение берётся у ГОЛОЙ сцены, и берётся ДЛИНА, а не её ярлык исхода."""

    def test_a_bare_row_over_its_deadline_counts_even_when_labelled_honoured(self):
        # Ровно замер 08.12: `place` голой сцены говорит `honoured` (вернулось «не взял»), а
        # по ДЛИНЕ срок пересижен. Читать ярлык как ответ о сроке значило бы повторить ту же
        # подмену, против которой написана ось.
        got = probe.bare_deadline_overstays(_prim(limit_s=0.01, seconds=0.0894, n=10))
        self.assertEqual((got["total_n"], got["over_n"]), (10, 10))
        self.assertEqual(got["worst_over_x"], 8.9)

    def test_a_bare_row_inside_its_deadline_does_not_count(self):
        got = probe.bare_deadline_overstays(_prim(limit_s=0.01, seconds=0.004, n=3))
        self.assertEqual((got["total_n"], got["over_n"], got["worst_over_x"]), (3, 0, None))

    def test_a_bare_row_without_numbers_is_not_counted_as_honoured(self):
        rows = _prim(n=1)
        rows[0]["seconds"] = None
        got = probe.bare_deadline_overstays(rows)
        self.assertEqual((got["total_n"], got["over_n"]), (0, 0))

    def test_the_first_predicate_of_the_bare_scene_is_untouched(self):
        # `_primitive_place` судит ИСХОД и ничего больше: ADR-1215 не тронул его ни байтом,
        # и эта проверка — положительный контроль того обещания.
        self.assertEqual(probe._primitive_place(False, 9.9, 0.01), "honoured")
        self.assertEqual(probe._primitive_place(True, 9.9, 0.01), "overstay")
        self.assertEqual(probe._primitive_place(True, 0.001, 0.01), "instant")


class TheAxisAsksEverySideNotOnlyTheOneTheBudgetWatches(unittest.TestCase):
    """НЕСУЩЕЕ утверждение ADR-1215: находка живёт не там, где смотрит ось бюджета."""

    def test_an_overstay_on_the_sleep_side_alone_is_a_finding(self):
        d = probe.verdict_of_deadline(
            _sides(sleep_under_limit=[_row(limit_s=0.01, held=0.0897),
                                      _row(limit_s=0.01, held=0.0288)]),
            {"sleep": _prim(seconds=0.05)})
        self.assertEqual(d["verdict"], "DEADLINE_OVERSTAYED")
        self.assertEqual(d["overstayed_sides"], ["sleep_under_limit"])
        self.assertEqual((d["overstayed_n"], d["total_n"]), (2, 8))
        self.assertIn("sleep_under_limit=2/2", d["reason"])

    def test_a_side_dropped_from_the_declared_four_is_unmeasured_not_clean(self):
        # Сузь охват оси до стороны бюджета — и находка 08.12 исчезла бы молча. Сцена
        # утверждает, что пустая сторона есть «не измерено», а не «соблюдено».
        sides = _sides()
        sides["sleep_under_limit"] = []
        d = probe.verdict_of_deadline(sides, {"sleep": _prim()})
        self.assertEqual(d["verdict"], "DEADLINE_UNMEASURED")
        self.assertIn("sleep_under_limit", d["reason"])

    def test_all_four_declared_sides_are_asked(self):
        self.assertEqual(set(probe.DEADLINE_SIDES),
                         {"busy_under_limit", "busy_over_limit",
                          "sleep_under_limit", "sleep_over_limit"})
        d = probe.verdict_of_deadline(_sides(), {"sleep": _prim(seconds=0.004)})
        self.assertEqual(sorted(d["sides"]), sorted(probe.DEADLINE_SIDES))
        self.assertEqual(d["total_n"], 8)

    def test_a_clean_run_is_honoured_and_names_the_not_asked_rows_separately(self):
        d = probe.verdict_of_deadline(
            _sides(busy_under_limit=[_row(free=True), _row(free=True)]),
            {"sleep": _prim(seconds=0.004)})
        self.assertEqual(d["verdict"], "DEADLINE_HONOURED")
        self.assertEqual(d["not_asked_n"], 2)
        self.assertIn("не запрашивался 2", d["reason"])

    def test_one_row_without_stamps_poisons_the_whole_axis(self):
        d = probe.verdict_of_deadline(
            _sides(busy_over_limit=[_row(), _row(held=None)]),
            {"sleep": _prim(seconds=0.004)})
        self.assertEqual(d["verdict"], "DEADLINE_UNMEASURED")
        self.assertIn("без отметок 1 из 8", d["reason"])

    def test_the_worst_overstay_is_named(self):
        d = probe.verdict_of_deadline(
            _sides(sleep_under_limit=[_row(limit_s=0.01, held=0.02),
                                      _row(limit_s=0.01, held=0.09)]),
            {"sleep": _prim(seconds=0.05)})
        self.assertEqual(d["worst_over_x"], 9.0)
        self.assertIn("9.0×", d["reason"])


class TheCrossCheckIsOneSidedAndSaysSo(unittest.TestCase):
    """Подозрение ОДНО: пересиживание есть цена ШИМА. Гейтится ровно оно."""

    def test_a_shim_overstay_with_a_silent_bare_scene_is_unmeasured(self):
        d = probe.verdict_of_deadline(
            _sides(sleep_under_limit=[_row(limit_s=0.01, held=0.09)]),
            {"sleep": _prim(limit_s=0.01, seconds=0.004, n=5)})
        self.assertEqual(d["verdict"], "DEADLINE_UNMEASURED")
        self.assertIn("СПОРЯТ", d["reason"])

    def test_a_shim_overstay_without_any_bare_row_is_unmeasured(self):
        # Мерка, сверяющая себя с собой, подтверждение отдаёт даром (класс ADR-913).
        d = probe.verdict_of_deadline(
            _sides(sleep_under_limit=[_row(limit_s=0.01, held=0.09)]), {})
        self.assertEqual(d["verdict"], "DEADLINE_UNMEASURED")
        self.assertIn("ГОЛОЙ сцены нет ни одной строки", d["reason"])

    def test_a_bare_overstay_with_a_honoured_shim_is_still_honoured(self):
        # Обратное подозрением НЕ является: цена отметок не может СОКРАТИТЬ срок ОС.
        # Гейтни и это — и прибор требовал бы от хозяина воспроизвести находку дважды.
        d = probe.verdict_of_deadline(_sides(), {"sleep": _prim(limit_s=0.01, seconds=0.09)})
        self.assertEqual(d["verdict"], "DEADLINE_HONOURED")

    def test_both_observations_agreeing_gives_the_finding_and_prints_the_bare_share(self):
        d = probe.verdict_of_deadline(
            _sides(sleep_under_limit=[_row(limit_s=0.01, held=0.09)]),
            {"busy": _prim(limit_s=0.001, seconds=0.043, n=10),
             "sleep": _prim(limit_s=0.01, seconds=0.089, n=10)})
        self.assertEqual(d["verdict"], "DEADLINE_OVERSTAYED")
        self.assertEqual(d["bare"]["over_n"], 20)
        self.assertIn("голая сцена пересидела 20/20", d["reason"])


class TheEquivalenceOfTheSecondPairIsMeasuredNotArgued(unittest.TestCase):
    """`child_work_s × limit_s`: эквивалентность перемеряется, и устаревание есть НАХОДКА."""

    def test_an_absent_number_is_its_own_outcome(self):
        state, why = probe.classify_equiv_row(_row(work_s=0.3, limit_s=0.01, child=None))
        self.assertEqual(state, "absent")
        self.assertIn("не вычислим", why)

    def test_an_observation_agreeing_with_the_scene_declaration_is_equivalent(self):
        # Объявление: работа 0.3 с НИЖЕ предела 2.0 с. Наблюдение говорит то же.
        state, why = probe.classify_equiv_row(_row(work_s=0.3, limit_s=2.0, child=0.44))
        self.assertEqual(state, "agrees")
        self.assertIsNone(why)

    def test_an_observation_agreeing_on_the_over_side_is_equivalent_too(self):
        state, _ = probe.classify_equiv_row(_row(work_s=0.3, limit_s=0.01, child=0.44))
        self.assertEqual(state, "agrees")

    def test_an_observation_diverging_from_the_declaration_is_the_stale_half(self):
        # Вот здесь пара перестаёт быть пересказом сцены: объявление говорит «выше предела»,
        # наблюдение — «ниже». Сравнение несёт свой бит, и запись «эквивалентен» устарела.
        state, why = probe.classify_equiv_row(_row(work_s=0.05, limit_s=0.001, child=0.0005))
        self.assertEqual(state, "diverges")
        self.assertIn("УСТАРЕЛА", why)

    def test_a_missing_declaration_is_unmeasured(self):
        state, why = probe.classify_equiv_row(_row(work_s=None, child=0.1))
        self.assertEqual(state, "unmeasured")
        self.assertIn("work_s", why)

    def test_every_state_the_function_can_return_is_declared(self):
        seen = {probe.classify_equiv_row(r)[0] for r in (
            _row(child=None), _row(work_s=0.3, limit_s=2.0, child=0.4),
            _row(work_s=0.05, limit_s=0.001, child=0.0005), _row(work_s=None, child=0.1))}
        self.assertEqual(seen, {"absent", "agrees", "diverges", "unmeasured"})
        self.assertTrue(seen <= set(probe.EQUIV_STATES))

    def test_the_verdict_holds_when_the_number_is_absent_where_it_would_bite(self):
        d = probe.verdict_of_equivalence(_sides(
            busy_under_limit=[_row(work_s=0.05, limit_s=0.001, child=None)],
            sleep_under_limit=[_row(work_s=0.3, limit_s=0.01, child=None)],
            busy_over_limit=[_row(work_s=0.05, limit_s=2.0, child=0.05)],
            sleep_over_limit=[_row(work_s=0.3, limit_s=2.0, child=0.44)]))
        self.assertEqual(d["verdict"], "EQUIV_HOLDS")
        self.assertEqual((d["absent_n"], d["agrees_n"], d["diverges_n"]), (2, 2, 0))
        self.assertIn("своего бита у сравнения нет", d["reason"])

    def test_one_diverging_row_turns_the_verdict_into_a_finding(self):
        d = probe.verdict_of_equivalence(_sides(
            busy_under_limit=[_row(work_s=0.05, limit_s=0.001, child=0.0005)]))
        self.assertEqual(d["verdict"], "EQUIV_STALE")
        self.assertIn("УСТАРЕЛА", d["reason"])

    def test_an_empty_side_is_unmeasured_not_equivalent(self):
        sides = _sides()
        sides["busy_over_limit"] = []
        d = probe.verdict_of_equivalence(sides)
        self.assertEqual(d["verdict"], "EQUIV_UNMEASURED")
        self.assertIn("busy_over_limit", d["reason"])

    def test_both_halves_of_the_declaration_are_present_in_the_default_scene(self):
        # Без обеих половин мерка умела бы только одно значение, то есть была бы украшением.
        d = probe.verdict_of_equivalence(_sides(
            busy_under_limit=[_row(work_s=0.05, limit_s=0.001, child=None)],
            busy_over_limit=[_row(work_s=0.05, limit_s=2.0, child=0.05)]))
        declared = {d["sides"][n]["declared_over"] for n in probe.DEADLINE_SIDES}
        self.assertEqual(declared, {True, False})


class TheDictionariesAreDeclaredAtOnePlace(unittest.TestCase):
    """Род ответа живёт У ПРОИЗВОДИТЕЛЯ: род, сверенный сам с собой, есть тавтология
    (урок ADR-1174)."""

    def test_the_verdict_dictionaries_are_tuples_and_unpack_as_the_module_expects(self):
        self.assertEqual(probe.DEADLINE_VERDICTS,
                         ("DEADLINE_HONOURED", "DEADLINE_OVERSTAYED", "DEADLINE_UNMEASURED"))
        self.assertEqual(probe.EQUIV_VERDICTS,
                         ("EQUIV_HOLDS", "EQUIV_STALE", "EQUIV_UNMEASURED"))

    def test_every_verdict_the_axis_can_return_is_in_its_dictionary(self):
        seen = {
            probe.verdict_of_deadline(_sides(), {"sleep": _prim(seconds=0.004)})["verdict"],
            probe.verdict_of_deadline(
                _sides(sleep_under_limit=[_row(held=0.09)]),
                {"sleep": _prim(seconds=0.05)})["verdict"],
            probe.verdict_of_deadline({}, {})["verdict"],
        }
        self.assertEqual(seen, set(probe.DEADLINE_VERDICTS))


if __name__ == "__main__":
    unittest.main()
