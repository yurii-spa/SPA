"""Проба §50 «Реализованы pre-trade checks» — перенос вердикта прибора §27 (ADR-1135).

Что здесь проверяется и почему именно так
=========================================
Проба `pre_trade_checks_are_implemented` не содержит СВОЕЙ мерки: она берёт вердикт у
прибора §27 (`spa_core/analytics/pre_trade_check_census.py`) и переносит его в столбец
критерия §50. Поэтому батарея спрашивает ровно две вещи:

1. **что проба сделала с ОТВЕТОМ прибора** — сцены подменяют прибор в `sys.modules`
   (модуль ПАКЕТНЫЙ, подмена доходит) и смотрят, какой вердикт вышел;
2. **что проба читает НАСТОЯЩИЙ прибор** — один тест гоняет живой прибор и требует
   совпадения вердиктов. Без него вся батарея говорила бы только о заглушках, то есть
   была бы зелена по построению (урок #1217).

К одному вердикту ведут ДВЕ и более дорог — требуем ПРИЧИНУ
===========================================================
Заказ G1106 п. 3 назвал форму заранее: «проба требует ИСХОД и не требует ПРИЧИНУ». У
`unmeasured` здесь СЕМЬ дорог (не ввозится · нет двери `run` · нет двери `verdict_code`
· прибор упал · вернул не отчёт · предмет не сошёлся · дверь вердикта упала · код вне
словаря), поэтому каждая сцена требует СВОЮ причину И ЗАПРЕЩАЕТ чужую. Сцена, которой
довольно слова `unmeasured`, зелена при любой из восьми — то есть не отличает починку
от поломки.

🪤 ГЛУШИТЕЛЬ `stdout` НА НАСТОЯЩЕМ ПРИБОРЕ ТАВТОЛОГИЧЕН — ИЗМЕРЕНО
==================================================================
Второй урок того же пункта: «сцена на НАСТОЯЩЕЙ двери может быть тавтологичной».
Замер 28.11 (цикл #1281, живой прод-`data/`): `pre_trade_check_census.run()` печатает
в `stdout` **0 символов** и в `stderr` **0 символов**. Значит сцена «глушитель
`stdout` стои́т», построенная на живом приборе, прошла бы и со снятым глушителем —
проверять его надо на двери, которая ПЕЧАТАЕТ, и именно так сделано
(:class:`StdoutIsSwallowedTest` подаёт заглушку, печатающую в оба потока).
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import types
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:  # pragma: no cover — путь сцены, не предмет
    sys.path.insert(0, REPO_ROOT)

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE_NAME = "pre_trade_checks_are_implemented"
#: Дословная строка критерия §50 из карточки приказа. Литерал здесь НЕ дубль
#: объявления: тест `CriterionTextMatchesTheOwnerCardTest` сверяет его с карточкой,
#: то есть литерал есть ПРЕТЕНЗИЯ, которую меряет сосед, а не вторая копия правды.
S50_LINE = "Реализованы pre-trade checks."


def _doc(**over) -> dict:
    """Минимальный отчёт прибора §27 в форме, которую читает проба."""
    doc = {
        "owner_section": ca.PRE_TRADE_SECTION,
        "overall": "OK",
        "counts": {"critical": 0, "warn": 0, "info": 0, "unmeasured": 0},
        "declared": {"checks_n": 9, "outcomes_n": 2},
        "parity": {"agrees": True},
        "axis_c_observers": {"checks": {f"check {i}": {"kind": "live_observation"}
                                        for i in range(9)}},
        "findings": [],
        "unmeasured": [],
    }
    doc.update(over)
    return doc


class _Stub(types.ModuleType):
    """Заглушка прибора §27. `calls` помнит, с чем проба его позвала."""

    def __init__(self, *, doc=None, code=0, run_raises=None, code_raises=None,
                 drop=(), prints=False):
        super().__init__(ca.PRE_TRADE_CENSUS_MODULE)
        self._doc = _doc() if doc is None else doc
        self._code = code
        self._run_raises = run_raises
        self._code_raises = code_raises
        self._prints = prints
        self.calls: list = []
        if "run" not in drop:
            self.run = self._run
        if "verdict_code" not in drop:
            self.verdict_code = self._verdict_code

    def _run(self, **kw):
        self.calls.append(kw)
        if self._prints:
            print("ПРИБОР ПЕЧАТАЕТ В STDOUT")
            sys.stderr.write("ПРИБОР ПЕЧАТАЕТ В STDERR\n")
        if self._run_raises is not None:
            raise self._run_raises
        return self._doc

    def _verdict_code(self, doc):
        if self._code_raises is not None:
            raise self._code_raises
        return self._code


@contextlib.contextmanager
def _installed(stub):
    """Подмена прибора в `sys.modules` — и возврат прежнего в `finally`.

    Прямое присваивание без возврата запрещено (`.claude/rules/deployment.md`,
    § «СОСЕД ПО ПРОЦЕССУ»): его вред достаётся соседнему тесту, а не автору.
    """
    name = ca.PRE_TRADE_CENSUS_MODULE
    had = name in sys.modules
    prev = sys.modules.get(name)
    sys.modules[name] = stub
    try:
        yield stub
    finally:
        if had:
            sys.modules[name] = prev
        else:
            sys.modules.pop(name, None)


def _run(stub=None, **kw):
    """Позвать пробу (через реестр — так же, как её зовёт сводка §50)."""
    if stub is None:
        return ca.run_probe(PROBE_NAME, **kw)
    with _installed(stub):
        return ca.run_probe(PROBE_NAME, **kw)


class RegistrationTest(unittest.TestCase):
    """Проба обязана быть В РЕЕСТРЕ и объявлять ровно СВОЙ критерий §50."""

    def test_probe_is_registered(self):
        self.assertIn(PROBE_NAME, ca.PROBES)

    def test_probe_declares_the_s50_criterion_byte_for_byte(self):
        self.assertEqual(ca.PROBES[PROBE_NAME].s50_criterion, S50_LINE)

    def test_the_criterion_maps_to_exactly_this_probe(self):
        # Два объявления на один критерий — столкновение, и читатель обязан его
        # увидеть списком, а не одним именем.
        self.assertEqual(ca.probes_by_s50_criterion().get(S50_LINE), [PROBE_NAME])

    def test_both_trees_are_declared_inputs(self):
        # Прибор §27 читает код по `root` и журналы по `data_dir`. Объяви проба
        # один вход — вердикт собрался бы из ДВУХ деревьев («половина инъекции»).
        self.assertEqual(ca.probe_tree_inputs(PROBE_NAME), ("repo_root", "data_dir"))


class CriterionTextMatchesTheOwnerCardTest(unittest.TestCase):
    """Строка объявления — слово ВЛАДЕЛЬЦА, а не формулировка пробы."""

    def test_line_is_present_in_the_order_card(self):
        card = os.path.join(REPO_ROOT, "nimbalyst-local", "tracker",
                            "inbox-task-portfolio-cio-dynamic-capital-alloc.md")
        if not os.path.exists(card):  # pragma: no cover
            self.fail(f"карточки приказа нет в дереве {card} — предпосылка сцены "
                      f"НЕ ОБЕСПЕЧЕНА, и судить о паритете нечем")
        with open(card, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn(S50_LINE, text,
                      "строка критерия §50 разошлась с карточкой — объявление стало "
                      "сиротой, и сводка §50 докладывает сироту находкой")


class VerdictIsTransferredTest(unittest.TestCase):
    """0 → satisfied · 1 → not_satisfied · 2 → unmeasured. Своей шкалы нет."""

    def test_code_zero_is_satisfied(self):
        verdict, detail = _run(_Stub(code=0))
        self.assertEqual(verdict, ca.SATISFIED)
        self.assertIn("девять проверок", detail)

    def test_code_one_is_not_satisfied_and_names_every_finding(self):
        doc = _doc(overall="CRITICAL",
                   counts={"critical": 1, "warn": 1, "info": 3, "unmeasured": 0},
                   findings=[
                       {"severity": "CRITICAL", "code": "check_never_observed",
                        "message": "withdraw simulation: зовущего нет"},
                       {"severity": "WARN", "code": "check_enters_as_constant",
                        "message": "fresh slippage: константа дерева"},
                       {"severity": "INFO", "code": "order_undercounted",
                        "message": "заказ назвал три"},
                   ])
        verdict, detail = _run(_Stub(doc=doc, code=1))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("check_never_observed", detail)
        self.assertIn("check_enters_as_constant", detail)
        # INFO находкой критерия не является: пустить её в пояснение значило бы
        # выдать замечание прибора за причину отказа.
        self.assertNotIn("order_undercounted", detail)

    def test_code_two_carries_the_probers_own_reason(self):
        doc = _doc(overall="UNCHECKED",
                   counts={"critical": 0, "warn": 0, "info": 0, "unmeasured": 1},
                   unmeasured=["журнал ходов не прочитан: PermissionError"])
        verdict, detail = _run(_Stub(doc=doc, code=2))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("журнал ходов не прочитан", detail)
        # ПРИЧИНА обязана быть СВОЕЙ: «отказался мерить» и «упал» — разные дороги
        # к одному вердикту, и путать их значит не отличить починку от поломки.
        self.assertIn("отказался мерить", detail)
        self.assertNotIn("упал", detail)

    def test_unknown_code_is_unmeasured_and_names_the_code(self):
        verdict, detail = _run(_Stub(code=7))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("7", detail)
        self.assertIn("не переносится", detail)


class EveryRoadToUnmeasuredNamesItselfTest(unittest.TestCase):
    """Семь дорог к `unmeasured`, и каждая обязана назвать СВОЮ причину."""

    def test_module_absent_says_it_does_not_import(self):
        # Заглушка, которой нет: подменяем на объект, чей ввоз падает.
        name = ca.PRE_TRADE_CENSUS_MODULE
        prev, had = sys.modules.get(name), name in sys.modules
        sys.modules[name] = None  # import_module(None-запись) → ImportError
        try:
            verdict, detail = ca.run_probe(PROBE_NAME)
        finally:
            if had:
                sys.modules[name] = prev
            else:
                sys.modules.pop(name, None)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не ввозится", detail)
        self.assertNotIn("не несёт двери", detail)

    def test_missing_run_door_names_run(self):
        verdict, detail = _run(_Stub(drop=("run",)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("'run'", detail)
        self.assertIn("не несёт двери", detail)
        self.assertNotIn("не ввозится", detail)

    def test_missing_verdict_door_names_verdict_code(self):
        verdict, detail = _run(_Stub(drop=("verdict_code",)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("'verdict_code'", detail)
        self.assertIn("не несёт двери", detail)

    def test_prober_crash_names_the_exception_type(self):
        verdict, detail = _run(_Stub(run_raises=KeyError("ось C")))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("упал", detail)
        self.assertIn("KeyError", detail)
        self.assertNotIn("не несёт двери", detail)

    def test_non_report_names_the_returned_type(self):
        verdict, detail = _run(_Stub(doc=["не отчёт"]))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("list", detail)
        self.assertIn("не отчёт", detail)

    def test_foreign_subject_is_unmeasured_not_a_finding(self):
        doc = _doc(owner_section="31. Foreign carrier cadence", overall="CRITICAL")
        verdict, detail = _run(_Stub(doc=doc, code=1))
        # Именно `unmeasured`: прибор, переделанный под другой раздел ТЗ, молча
        # отдал бы свой вердикт под ЭТИМ критерием владельца.
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("31. Foreign carrier cadence", detail)
        self.assertIn(ca.PRE_TRADE_SECTION, detail)
        self.assertIn("не сходится", detail)

    def test_verdict_door_crash_is_told_apart_from_prober_crash(self):
        verdict, detail = _run(_Stub(code_raises=ValueError("шкала")))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("дверь вердикта", detail)
        self.assertIn("ValueError", detail)
        self.assertNotIn("прибор §27 упал", detail)


class ProbeOnlyReadsTest(unittest.TestCase):
    """Проба — мерка, а не производитель: `write=False` в КАЖДОМ зове."""

    def test_write_is_always_false(self):
        stub = _Stub()
        _run(stub)
        self.assertEqual(len(stub.calls), 1)
        self.assertIs(stub.calls[0].get("write"), False)

    def test_no_artifact_appears_next_to_the_module(self):
        report = os.path.join(REPO_ROOT, "data", "pre_trade_check_census.json")
        before = os.path.exists(report)
        before_mtime = os.path.getmtime(report) if before else None
        _run(_Stub())
        self.assertEqual(os.path.exists(report), before)
        if before:
            self.assertEqual(os.path.getmtime(report), before_mtime)


class DeclaredTreesReachTheProberTest(unittest.TestCase):
    """Объявленное дерево обязано ДОЙТИ, а необъявленное — не подменяться."""

    def test_both_trees_are_handed_over(self):
        stub = _Stub()
        _run(stub, repo_root="/tmp/c1281-root", data_dir="/tmp/c1281-data")
        kw = stub.calls[0]
        self.assertEqual(kw.get("root"), "/tmp/c1281-root")
        self.assertEqual(kw.get("data_dir"), "/tmp/c1281-data")

    def test_absent_tree_is_not_invented(self):
        # Ни `root`, ни `data_dir` не передаются вовсе — у прибора остаются ЕГО
        # умолчания. Подставь проба что-нибудь своё, вердикт был бы о дереве,
        # которого никто не называл.
        stub = _Stub()
        _run(stub)
        self.assertNotIn("root", stub.calls[0])
        self.assertNotIn("data_dir", stub.calls[0])

    def test_only_the_named_tree_is_handed_over(self):
        stub = _Stub()
        _run(stub, data_dir="/tmp/c1281-data")
        self.assertNotIn("root", stub.calls[0])
        self.assertEqual(stub.calls[0].get("data_dir"), "/tmp/c1281-data")


class StdoutIsSwallowedTest(unittest.TestCase):
    """Глушитель проверяется на двери, которая ПЕЧАТАЕТ (замер: живая молчит)."""

    def test_prober_stdout_does_not_leak_into_the_rollup(self):
        stub = _Stub(prints=True)
        seen = io.StringIO()
        with contextlib.redirect_stdout(seen):
            verdict, _ = _run(stub)
        self.assertEqual(verdict, ca.SATISFIED)
        self.assertEqual(seen.getvalue(), "",
                         "окно прибора протекло в столбцы сводки §50")

    def test_prober_stderr_is_not_swallowed(self):
        # Выбор, а не недосмотр: прибор §27 ввозит живые модули денежного пути, и
        # заткнуть их голос значило бы спрятать настоящий отказ.
        stub = _Stub(prints=True)
        seen = io.StringIO()
        with contextlib.redirect_stderr(seen):
            _run(stub)
        self.assertIn("STDERR", seen.getvalue())


class ProbeReadsTheRealProberTest(unittest.TestCase):
    """Один тест на НАСТОЯЩЕМ приборе — иначе батарея зелена по построению."""

    def test_probe_agrees_with_the_live_prober(self):
        from spa_core.analytics import pre_trade_check_census as live
        sink = io.StringIO()
        try:
            with contextlib.redirect_stdout(sink):
                doc = live.run(write=False)
        except BaseException as exc:  # noqa: BLE001
            # Прибор не смог ответить — тогда и проба обязана сказать «не
            # измерено» и НАЗВАТЬ причину, а не выдать вердикт.
            verdict, detail = ca.run_probe(PROBE_NAME)
            self.assertEqual(verdict, ca.UNMEASURED,
                             f"живой прибор упал ({type(exc).__name__}), а проба "
                             f"вынесла вердикт {verdict!r}")
            self.assertTrue(detail.strip(), "причина не названа")
            return
        expected = {0: ca.SATISFIED, 1: ca.NOT_SATISFIED,
                    2: ca.UNMEASURED}.get(live.verdict_code(doc), ca.UNMEASURED)
        verdict, detail = ca.run_probe(PROBE_NAME)
        self.assertEqual(verdict, expected,
                         f"проба разошлась с живым прибором: его overall="
                         f"{doc.get('overall')!r}, пояснение пробы: {detail[:200]}")


class ProberVerdictDoorTest(unittest.TestCase):
    """Дверь вердикта прибора §27 — ОДНА, и `main()` читает именно её."""

    def test_scale_is_complete_and_fail_closed(self):
        from spa_core.analytics import pre_trade_check_census as live
        self.assertEqual(live.verdict_code({"overall": "OK"}), 0)
        self.assertEqual(live.verdict_code({"overall": "WARNING"}), 1)
        self.assertEqual(live.verdict_code({"overall": "CRITICAL"}), 1)
        self.assertEqual(live.verdict_code({"overall": "UNCHECKED"}), 2)

    def test_unknown_overall_is_unmeasured_not_success(self):
        from spa_core.analytics import pre_trade_check_census as live
        # Прежний `main()` на незнакомом исходе возвращал 0 (успех). Это
        # изменение поведения, и оно НАМЕРЕННОЕ: «по построению одно из четырёх»
        # мерой не является.
        self.assertEqual(live.verdict_code({"overall": "СОВСЕМ ДРУГОЕ"}), 2)
        self.assertEqual(live.verdict_code({}), 2)
        self.assertEqual(live.verdict_code(None), 2)
        self.assertEqual(live.verdict_code("не отчёт"), 2)

    def test_main_returns_what_the_door_says(self):
        from spa_core.analytics import pre_trade_check_census as live
        calls = []

        def _fake_run(**kw):
            return _doc(overall="OK")

        def _fake_code(doc):
            calls.append(doc)
            return 1

        orig_run, orig_code, orig_print = live.run, live.verdict_code, live._print
        live.run, live.verdict_code, live._print = _fake_run, _fake_code, lambda d: None
        try:
            rc = live.main(["--no-write"])
        finally:
            live.run, live.verdict_code, live._print = orig_run, orig_code, orig_print
        # Если бы `main` держал свою копию шкалы, он вернул бы 0 на overall="OK".
        self.assertEqual(rc, 1)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
