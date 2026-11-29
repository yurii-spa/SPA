"""Проба §50 «Реализован deterministic portfolio optimization capability» (ADR-1141).

Что здесь проверяется и почему именно так
=========================================
Проба `deterministic_portfolio_optimization_is_implemented` не содержит СВОЕЙ мерки:
она берёт вердикт у прибора §15 (`spa_core/analytics/objective_penalties.py`) и
переносит его в столбец критерия §50. Поэтому батарея спрашивает ровно три вещи:

1. **что проба сделала с ОТВЕТОМ прибора** — сцены подменяют прибор в `sys.modules`
   (модуль ПАКЕТНЫЙ, подмена доходит) и смотрят, какой вердикт вышел;
2. **что проба читает НАСТОЯЩИЙ прибор** — тесты
   :class:`ProbeReadsTheRealProberTest` гоняют живой прибор и требуют совпадения
   вердиктов. Без них вся батарея говорила бы только о заглушках, то есть была бы
   зелена по построению (урок #1217);
3. **что дверь вердикта у прибора ОДНА** — :class:`ProberVerdictDoorTest` ловит
   вторую копию шкалы внутри `main()`.

К одному вердикту ведут ДЕВЯТЬ дорог — требуем ПРИЧИНУ
======================================================
Заказ G1107 п. 3 назвал форму заранее: «проба требует ИСХОД и не требует ПРИЧИНУ».
У `unmeasured` здесь ДЕВЯТЬ дорог (не ввозится · нет двери `measure` · нет двери
`verdict_code` · прибор упал · вернул не отчёт · предмет не сошёлся · прибор заявил,
что прочитал живое `data/` · дверь вердикта упала · код вне словаря), поэтому каждая
сцена требует СВОЮ причину И ЗАПРЕЩАЕТ чужую. Сцена, которой довольно слова
`unmeasured`, зелена при любой из девяти — то есть не отличает починку от поломки.

🪤 ГЛУШИТЕЛЬ `stdout` НА НАСТОЯЩЕМ ПРИБОРЕ ТАВТОЛОГИЧЕН — ИЗМЕРЕНО
==================================================================
Второй урок того же пункта: «сцена на НАСТОЯЩЕЙ двери может быть тавтологичной».
Замер 28.11 (цикл #1282, живое дерево): `objective_penalties.measure()` печатает в
`stdout` **0 символов** и в `stderr` **0 символов**. Значит сцена «глушитель `stdout`
стои́т», построенная на живом приборе, прошла бы и со снятым глушителем — проверять
его надо на двери, которая ПЕЧАТАЕТ, и именно так сделано
(:class:`StdoutIsSwallowedTest` подаёт заглушку, печатающую в ОБА потока, и ПРЕЖДЕ
проверяет, что заглушка действительно печатает).

🪤 ДЕРЕВО СТОРОЖА — ВХОД, И ЭТО ПРОВЕРЕНО НА ЖИВОМ ПРИБОРЕ, А НЕ НА ЗАГЛУШКЕ
=============================================================================
Ось 3 §15 («LLM не источник финансовой математики») спрашивает сторожа инв. #3 по
ПУТИ, и до ADR-1141 этот путь был константой `__file__`. Сцена
:meth:`ProbeReadsTheRealProberTest.test_named_tree_reaches_the_guard_of_the_live_prober`
даёт живому прибору дерево, в котором сторожа НЕТ, и требует `unmeasured` с названной
причиной: заглушкой такое не измеришь — заглушка согласится с любым путём.
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import types
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:  # pragma: no cover — путь сцены, не предмет
    sys.path.insert(0, REPO_ROOT)

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE_NAME = "deterministic_portfolio_optimization_is_implemented"
#: Дословная строка критерия §50 из карточки приказа. Литерал здесь НЕ дубль
#: объявления: тест :class:`CriterionTextMatchesTheOwnerCardTest` сверяет его с
#: карточкой, то есть литерал есть ПРЕТЕНЗИЯ, которую меряет сосед, а не вторая
#: копия правды.
S50_LINE = "Реализован deterministic portfolio optimization capability."

#: Сколько штрафов перечисляет §15. Число живёт у прибора (`PENALTIES`), здесь оно
#: ПРЕТЕНЗИЯ, которую сверяет :meth:`ProberVerdictDoorTest.test_declared_count_is_six`.
PENALTIES_N = 6


def _term(penalty: str, kind: str = "charged_named", **over) -> dict:
    row = {"penalty": penalty, "owner_words": penalty.replace("_", " "),
           "charge_kind": kind, "evidence": f"сцена {penalty}"}
    row.update(over)
    return row


def _doc(**over) -> dict:
    """Минимальный отчёт прибора §15 в форме, которую читает проба.

    По умолчанию — ЧИСТЫЙ отчёт: шесть родов `charged_named`, находок нет,
    `unmeasured` нет. Все «плохие» сцены получаются сдвигом ОДНОГО поля, и
    поэтому каждая отвечает за свой бит.
    """
    doc = {
        "section": ca.OBJECTIVE_SECTION,
        "status": "OK",
        "engine": "objective_penalties_census",
        "is_advisory": True,
        "data_dir_read": False,
        "data_dir_given": None,
        "charge_kinds": ["charged_named", "charged_merged", "not_charged",
                         "no_input_door"],
        "penalties_declared": PENALTIES_N,
        "terms": [_term(f"penalty_{i}") for i in range(PENALTIES_N)],
        "counts": {"charged_named": PENALTIES_N},
        "cap_boundary": {"risk_inside_the_cap_is_free": False, "delta_pp": -1.5},
        "cap_violation": {},
        "invariant_guard": {"guard_asks_about": ["spa_core/tuner"],
                            "repo_root": "/tmp/c1282-declared-root",
                            "blind_to": []},
        "findings": [],
        "unmeasured": [],
    }
    doc.update(over)
    return doc


class _Stub(types.ModuleType):
    """Заглушка прибора §15. `calls` помнит, с чем проба его позвала."""

    UNMEASURED = "unmeasured"

    def __init__(self, *, doc=None, code=0, measure_raises=None, code_raises=None,
                 drop=(), prints=False):
        super().__init__(ca.OBJECTIVE_PENALTIES_MODULE)
        self._doc = _doc() if doc is None else doc
        self._code = code
        self._measure_raises = measure_raises
        self._code_raises = code_raises
        self._prints = prints
        self.calls: list = []
        if "measure" not in drop:
            self.measure = self._measure
        if "verdict_code" not in drop:
            self.verdict_code = self._verdict_code

    def _measure(self, **kw):
        self.calls.append(kw)
        if self._prints:
            print("ПРИБОР ПЕЧАТАЕТ В STDOUT")
            sys.stderr.write("ПРИБОР ПЕЧАТАЕТ В STDERR\n")
        if self._measure_raises is not None:
            raise self._measure_raises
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
    name = ca.OBJECTIVE_PENALTIES_MODULE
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

    def test_only_the_repo_tree_is_a_declared_input(self):
        # Объявление дерева у пробы есть её ПОДПИСЬ. Прибор §15 живое `data/` не
        # читает, поэтому принять `data_dir` значило бы ПООБЕЩАТЬ зависимость от
        # дерева данных, которой нет.
        self.assertEqual(ca.probe_tree_inputs(PROBE_NAME), ("repo_root",))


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
        self.assertIn("СВОИМ слагаемым", detail)

    def test_code_zero_is_satisfied_even_when_the_report_carries_findings(self):
        # Несущий контроль «второй копии шкалы НЕТ»: отчёт противоречит коду, и
        # проба обязана пойти за КОДОМ. Выведи она вердикт из `findings` сама —
        # шкал стало бы две, и расходились бы они молча (ADR-220).
        doc = _doc(findings=["прибор назвал находку"])
        verdict, _ = _run(_Stub(doc=doc, code=0))
        self.assertEqual(verdict, ca.SATISFIED)

    def test_code_one_is_not_satisfied_and_names_every_kind(self):
        doc = _doc(
            terms=[_term("concentration_penalty", "charged_named"),
                   _term("risk_penalty", "not_charged"),
                   _term("liquidity_penalty", "not_charged"),
                   _term("transaction_cost", "no_input_door"),
                   _term("turnover_penalty", "no_input_door"),
                   _term("uncertainty_penalty", "no_input_door")],
            findings=["СВОЁ слагаемое есть у 1 из 6"])
        verdict, detail = _run(_Stub(doc=doc, code=1))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("СВОЁ слагаемое есть у 1 из 6", detail)
        self.assertIn("risk_penalty", detail)
        self.assertIn("transaction_cost", detail)
        # Род назван СВОИМИ словами: «игнорируется» и «сказать нечем» чинятся
        # РАЗНЫМ, и слить их в одну фразу значило бы потерять адрес починки.
        self.assertIn("ИГНОРИРУЕТСЯ", detail)
        self.assertIn("сказать НЕЧЕМ", detail)

    def test_code_one_names_a_foreign_charge_and_a_blind_guard(self):
        doc = _doc(
            terms=[_term("risk_penalty", "charged_merged")] +
                  [_term(f"penalty_{i}") for i in range(PENALTIES_N - 1)],
            cap_boundary={"risk_inside_the_cap_is_free": True, "delta_pp": 0.0},
            invariant_guard={"guard_asks_about": ["spa_core/risk"],
                             "repo_root": "/tmp/x", "blind_to": ["spa_core/tuner"]},
            findings=["риск внутри потолка бесплатен"])
        verdict, detail = _run(_Stub(doc=doc, code=1))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("заряжено ЧУЖИМ числом", detail)
        self.assertIn("бесплатен", detail)
        self.assertIn("СЛЕП", detail)
        self.assertIn("spa_core/tuner", detail)

    def test_code_two_carries_the_probers_own_reason(self):
        doc = _doc(status="SKIPPED",
                   unmeasured=["словарь родов §13 не ввезён: ImportError"])
        verdict, detail = _run(_Stub(doc=doc, code=2))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("словарь родов §13 не ввезён", detail)
        # ПРИЧИНА обязана быть СВОЕЙ: «отказался мерить» и «упал» — разные дороги
        # к одному вердикту, и путать их значит не отличить починку от поломки.
        self.assertIn("отказался мерить", detail)
        self.assertNotIn("упал", detail)
        self.assertNotIn("не несёт двери", detail)

    def test_code_two_names_an_incomplete_parse_as_its_own_cause(self):
        # Отдельная дорога к тому же коду: родов меньше, чем штрафов §15. Своя
        # причина обязательна — иначе «прибор отказался» и «разбор неполон»
        # читались бы одинаково.
        doc = _doc(terms=[_term("concentration_penalty")], unmeasured=[])
        verdict, detail = _run(_Stub(doc=doc, code=2))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("разбор НЕПОЛОН", detail)
        self.assertIn("строк родов 1", detail)
        self.assertNotIn("упал", detail)

    def test_unknown_code_is_unmeasured_and_names_the_code(self):
        verdict, detail = _run(_Stub(code=7))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("7", detail)
        self.assertIn("не переносится", detail)


class EveryRoadToUnmeasuredNamesItselfTest(unittest.TestCase):
    """Девять дорог к `unmeasured`, и каждая обязана назвать СВОЮ причину."""

    def test_module_absent_says_it_does_not_import(self):
        name = ca.OBJECTIVE_PENALTIES_MODULE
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

    def test_missing_measure_door_names_measure(self):
        verdict, detail = _run(_Stub(drop=("measure",)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("'measure'", detail)
        self.assertIn("не несёт двери", detail)
        self.assertNotIn("не ввозится", detail)

    def test_missing_verdict_door_names_verdict_code(self):
        verdict, detail = _run(_Stub(drop=("verdict_code",)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("'verdict_code'", detail)
        self.assertIn("не несёт двери", detail)

    def test_prober_crash_names_the_exception_type(self):
        verdict, detail = _run(_Stub(measure_raises=KeyError("ось 3")))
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
        doc = _doc(section="§13 Transaction economics", findings=["находка"])
        verdict, detail = _run(_Stub(doc=doc, code=1))
        # Именно `unmeasured`: прибор, переделанный под другой раздел ТЗ, молча
        # отдал бы свой вердикт под ЭТИМ критерием владельца.
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("§13 Transaction economics", detail)
        self.assertIn(ca.OBJECTIVE_SECTION, detail)
        self.assertIn("не сходится", detail)

    def test_prober_claiming_it_read_live_data_is_refused(self):
        # Дерева данных проба не называла. Прибор, заявивший что прочитал живое
        # `data/`, собрал бы вердикт из дерева, которого никто не объявлял.
        doc = _doc(data_dir_read=True, data_dir_given="/Users/.../data")
        verdict, detail = _run(_Stub(doc=doc, code=0))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("ПРОЧИТАЛ", detail)
        self.assertNotIn("не сходится", detail)

    def test_verdict_door_crash_is_told_apart_from_prober_crash(self):
        verdict, detail = _run(_Stub(code_raises=ValueError("шкала")))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("дверь вердикта", detail)
        self.assertIn("ValueError", detail)
        self.assertNotIn("прибор §15 упал", detail)


class ProbeOnlyReadsTest(unittest.TestCase):
    """Проба — мерка, а не производитель: ни один артефакт не рождается."""

    def test_prober_is_called_exactly_once(self):
        stub = _Stub()
        _run(stub)
        self.assertEqual(len(stub.calls), 1)

    def test_no_artifact_appears_for_the_section(self):
        report = os.path.join(REPO_ROOT, "data", "objective_penalties.json")
        before = os.path.exists(report)
        before_mtime = os.path.getmtime(report) if before else None
        _run(_Stub())
        self.assertEqual(os.path.exists(report), before)
        if before:
            self.assertEqual(os.path.getmtime(report), before_mtime)


class DeclaredTreeReachesTheProberTest(unittest.TestCase):
    """Объявленное дерево обязано ДОЙТИ, а необъявленное — не подменяться."""

    def test_named_tree_is_handed_over(self):
        stub = _Stub()
        _run(stub, repo_root="/tmp/c1282-root")
        self.assertEqual(stub.calls[0].get("repo_root"), "/tmp/c1282-root")

    def test_absent_tree_is_not_invented(self):
        # `repo_root` не передаётся вовсе — у прибора остаётся ЕГО умолчание.
        # Подставь проба что-нибудь своё, вердикт был бы о дереве, которого
        # никто не называл.
        stub = _Stub()
        _run(stub)
        self.assertNotIn("repo_root", stub.calls[0])

    def test_data_dir_is_never_handed_over(self):
        # Вход не объявлен подписью, поэтому `run_probe` его и не отдаёт. Сцена
        # ловит обратное: проба, подобравшая чужое дерево мимо объявления.
        stub = _Stub()
        _run(stub, repo_root="/tmp/c1282-root", data_dir="/tmp/c1282-data")
        self.assertNotIn("data_dir", stub.calls[0])


class StdoutIsSwallowedTest(unittest.TestCase):
    """Глушитель проверяется на двери, которая ПЕЧАТАЕТ (замер: живая молчит)."""

    def test_the_stub_really_prints_or_the_scene_is_tautological(self):
        # Положительный контроль САМОЙ сцены. Живой прибор молчит в оба потока
        # (замер 28.11: 0 и 0), поэтому без этой проверки соседние сцены были бы
        # зелены и со снятым глушителем.
        stub = _Stub(prints=True)
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            stub.measure()
        self.assertIn("STDOUT", so.getvalue())
        self.assertIn("STDERR", se.getvalue())

    def test_the_live_prober_is_silent_so_the_stub_is_necessary(self):
        from spa_core.analytics import objective_penalties as live
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            try:
                live.measure()
            except BaseException as exc:  # noqa: BLE001
                self.fail(f"живой прибор упал ({type(exc).__name__}: {exc}) — "
                          f"предпосылка замера НЕ ОБЕСПЕЧЕНА")
        self.assertEqual(so.getvalue(), "",
                         "живой прибор ЗАГОВОРИЛ в stdout — замер, на котором "
                         "построены сцены глушителя, устарел: перемерить")

    def test_prober_stdout_does_not_leak_into_the_rollup(self):
        stub = _Stub(prints=True)
        seen = io.StringIO()
        with contextlib.redirect_stdout(seen):
            verdict, _ = _run(stub)
        self.assertEqual(verdict, ca.SATISFIED)
        self.assertEqual(seen.getvalue(), "",
                         "окно прибора протекло в столбцы сводки §50")

    def test_prober_stderr_is_not_swallowed(self):
        # Выбор, а не недосмотр: прибор §15 ввозит живые модули тюнера и
        # политики, и заткнуть их голос значило бы спрятать настоящий отказ.
        stub = _Stub(prints=True)
        seen = io.StringIO()
        with contextlib.redirect_stderr(seen):
            _run(stub)
        self.assertIn("STDERR", seen.getvalue())


class ProbeReadsTheRealProberTest(unittest.TestCase):
    """Тесты на НАСТОЯЩЕМ приборе — иначе батарея зелена по построению."""

    def test_probe_agrees_with_the_live_prober(self):
        from spa_core.analytics import objective_penalties as live
        sink = io.StringIO()
        try:
            with contextlib.redirect_stdout(sink):
                doc = live.measure()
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
                         f"проба разошлась с живым прибором: его status="
                         f"{doc.get('status')!r}, находок "
                         f"{len(doc.get('findings') or [])}, пояснение пробы: "
                         f"{detail[:200]}")

    def test_named_tree_reaches_the_guard_of_the_live_prober(self):
        # Дифференциал на ЖИВОМ приборе: в названном дереве сторожа инв. #3 НЕТ,
        # значит ось 3 обязана стать «не измерено», а вердикт — `unmeasured` с
        # причиной. Заглушкой это не меряется: она согласится с любым путём.
        with tempfile.TemporaryDirectory(prefix="c1282-no-guard-") as empty:
            verdict, detail = ca.run_probe(PROBE_NAME, repo_root=empty)
        self.assertEqual(verdict, ca.UNMEASURED,
                         f"дерево НЕ ДОШЛО до сторожа: вердикт {verdict!r} — "
                         f"{detail[:200]}")
        self.assertIn("сторожа нет по пути", detail)
        self.assertIn(empty, detail)

    def test_the_real_tree_is_not_the_empty_one(self):
        # Обратная половина того же дифференциала. Без неё сцена выше была бы
        # зелена и у пробы, которая ВСЕГДА отвечает `unmeasured`.
        verdict, detail = ca.run_probe(PROBE_NAME, repo_root=REPO_ROOT)
        self.assertNotEqual(verdict, ca.UNMEASURED,
                            f"на своём дереве проба тоже молчит: {detail[:200]}")
        self.assertIn("сторож инв. #3 спрошен", detail)


class ProberVerdictDoorTest(unittest.TestCase):
    """Дверь вердикта прибора §15 — ОДНА, и `main()` читает именно её."""

    def test_declared_count_is_six(self):
        from spa_core.analytics import objective_penalties as live
        self.assertEqual(len(live.PENALTIES), PENALTIES_N)

    def test_section_is_declared_and_matches_the_probe(self):
        from spa_core.analytics import objective_penalties as live
        self.assertEqual(live.SECTION_HEAD, ca.OBJECTIVE_SECTION)

    def test_section_is_in_the_report_on_every_road(self):
        from spa_core.analytics import objective_penalties as live
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            doc = live.measure()
        self.assertEqual(doc.get("section"), live.SECTION_HEAD)
        # И на дороге отказа — предмет замера не зависит от того, удался он.
        with tempfile.TemporaryDirectory(prefix="c1282-section-") as empty:
            with contextlib.redirect_stdout(sink):
                refused = live.measure(repo_root=empty)
        self.assertEqual(refused.get("section"), live.SECTION_HEAD)
        self.assertTrue(refused.get("unmeasured"),
                        "сцена не воспроизвела дорогу отказа — сверять нечего")

    def test_clean_report_is_zero(self):
        from spa_core.analytics import objective_penalties as live
        self.assertEqual(live.verdict_code(_doc()), 0)

    def test_findings_are_one(self):
        from spa_core.analytics import objective_penalties as live
        self.assertEqual(live.verdict_code(_doc(findings=["есть находка"])), 1)

    def test_unmeasured_wins_over_a_finding(self):
        from spa_core.analytics import objective_penalties as live
        # Конъюнкция, у которой член неизвестен, НЕИЗВЕСТНА: порядок веток
        # fail-CLOSED, и находка рядом с «не измерено» его не перебивает.
        self.assertEqual(
            live.verdict_code(_doc(findings=["есть"], unmeasured=["и не измерено"])), 2)

    def test_non_ok_status_is_unmeasured_not_success(self):
        from spa_core.analytics import objective_penalties as live
        self.assertEqual(live.verdict_code(_doc(status="SKIPPED", unmeasured=[])), 2)
        # Незнакомый статус — тоже 2: «по построению одно из двух» мерой не
        # является (дословный урок ADR-1135).
        self.assertEqual(live.verdict_code(_doc(status="СОВСЕМ ДРУГОЕ")), 2)

    def test_incomplete_parse_is_unmeasured(self):
        from spa_core.analytics import objective_penalties as live
        self.assertEqual(live.verdict_code(_doc(terms=[_term("one")])), 2)
        self.assertEqual(live.verdict_code(_doc(terms="не список")), 2)
        self.assertEqual(
            live.verdict_code(_doc(terms=[_term(f"p{i}") for i in range(7)])), 2)

    def test_garbage_is_unmeasured(self):
        from spa_core.analytics import objective_penalties as live
        self.assertEqual(live.verdict_code({}), 2)
        self.assertEqual(live.verdict_code(None), 2)
        self.assertEqual(live.verdict_code("не отчёт"), 2)

    def test_name_outside_the_scale_is_unmeasured(self):
        from spa_core.analytics import objective_penalties as live
        # Шкала — ДАННЫЕ, и у них есть читатель: имя, которого в словаре нет,
        # даёт 2, а не успех. Сцена ловит обратное — расхождение имени со
        # шкалой, молча прочитанное как ноль.
        orig = live.verdict_name
        live.verdict_name = lambda doc: "НЕИЗВЕСТНОЕ ИМЯ"
        try:
            self.assertEqual(live.verdict_code(_doc()), 2)
        finally:
            live.verdict_name = orig

    def test_main_returns_what_the_door_says(self):
        from spa_core.analytics import objective_penalties as live
        calls = []

        def _fake_measure(*a, **kw):
            return _doc()

        def _fake_code(doc):
            calls.append(doc)
            return 1

        orig_measure, orig_code = live.measure, live.verdict_code
        live.measure, live.verdict_code = _fake_measure, _fake_code
        sink = io.StringIO()
        try:
            with contextlib.redirect_stdout(sink):
                rc = live.main([])
        finally:
            live.measure, live.verdict_code = orig_measure, orig_code
        # Если бы `main` держал свою копию шкалы, он вернул бы 0 на чистом
        # отчёте со `status == "OK"` — ровно так он и делал до ADR-1141.
        self.assertEqual(rc, 1)
        self.assertEqual(len(calls), 1)

    def test_json_mode_reads_the_same_door(self):
        from spa_core.analytics import objective_penalties as live
        calls = []
        orig_measure, orig_code = live.measure, live.verdict_code
        live.measure = lambda *a, **kw: _doc()
        live.verdict_code = lambda doc: (calls.append(doc) or 2)
        sink = io.StringIO()
        try:
            with contextlib.redirect_stdout(sink):
                rc = live.main(["--json"])
        finally:
            live.measure, live.verdict_code = orig_measure, orig_code
        self.assertEqual(rc, 2)
        self.assertEqual(len(calls), 1)

    def test_live_main_follows_the_door_and_not_the_parse_status(self):
        """НАЗВАННОЕ изменение поведения (инв. #17), проверенное на ЖИВОМ приборе.

        Прежний `main` возвращал `0 if status == "OK" else 2`, то есть выходил
        УСПЕХОМ при любом числе названных находок. Здесь сверяется ровно то, что
        стало правдой: код возврата РАВЕН вердикту двери. Скипа при «находок нет»
        тут нет намеренно — «не измерено» было бы неотличимо от «прошло» (урок
        #465), а равенство с дверью проверяемо в ЛЮБОМ состоянии прибора.
        """
        from spa_core.analytics import objective_penalties as live
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            doc = live.measure()
        with contextlib.redirect_stdout(sink):
            rc = live.main([])
        self.assertEqual(rc, live.verdict_code(doc),
                         f"код возврата разошёлся с дверью: находок "
                         f"{len(doc.get('findings') or [])}, не измерено "
                         f"{len(doc.get('unmeasured') or [])}, статус "
                         f"{doc.get('status')!r}")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
