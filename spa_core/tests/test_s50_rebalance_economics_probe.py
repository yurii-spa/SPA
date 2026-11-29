"""Проба §50 «Реализован rebalance economics layer» (ADR-1143).

Что здесь проверяется и почему именно так
=========================================
Проба `rebalance_economics_layer_is_implemented` не содержит СВОЕЙ мерки: она
складывает вердикты ДВУХ живых приборов — §13
(`spa_core/analytics/transaction_economics.py`) и §14
(`spa_core/analytics/round_trip_economics.py`) — и переносит сумму в столбец
критерия §50. Поэтому батарея спрашивает ровно четыре вещи:

1. **что проба сделала с ОТВЕТАМИ приборов** — сцены подменяют приборы в
   `sys.modules` (модули ПАКЕТНЫЕ, подмена доходит) и смотрят, какой вердикт вышел;
2. **что складывает она КОНЪЮНКЦИЮ, а не что попало** — сцена, где одна половина
   `UNMEASURED`, а другая `FINDINGS`, обязана дать `unmeasured`: конъюнкция, у
   которой член неизвестен, НЕИЗВЕСТНА, и «не измерено» никогда не выдаётся за
   находку (инв. #17);
3. **что проба читает НАСТОЯЩИЕ приборы** — :class:`ProbeReadsTheRealProbersTest`
   гоняет живые приборы и требует совпадения с их собственной дверью вердикта. Без
   этого вся батарея говорила бы только о заглушках, то есть была бы зелена по
   построению (урок #1217);
4. **что ПОЛОВИН ровно две** — одна половина была бы меркой УЖЕ критерия, то есть
   ложным усилением (ADR-1070).

К `unmeasured` ведут СЕМЬ дорог — требуем ПРИЧИНУ, а не исход
=============================================================
Дороги: прибор не ввозится · нет двери `measure` · прибор упал · вернул не отчёт ·
предмет не сошёлся · вердикт вне словаря · прибор сам сказал `UNMEASURED`. Сцена,
которой довольно слова `unmeasured`, зелена при любой из семи — то есть не отличает
починку от поломки. Поэтому каждая сцена требует СВОЮ причину И ЗАПРЕЩАЕТ чужую.

🪤 ОЖИДАЕМОЕ — ЛИТЕРАЛОМ, равенство литерала и константы — ОТДЕЛЬНО
===================================================================
Заказ G1110 п. 4: сцена, чей ожидаемый результат ВЫЧИСЛЕН из предмета проверки,
тавтологична (`assertIn(ca.X, out)` проходит всегда, если мутант обнулит `ca.X`).
Поэтому §-ы, имена модулей и строка критерия стоят здесь ЛИТЕРАЛАМИ, а их
совпадение с объявлением пробы меряет ОТДЕЛЬНЫЙ тест
(:class:`DeclarationMatchesTheLiteralsTest`).

🪤 ГЛУШИТЕЛЬ `stdout` ПРОВЕРЯЕТСЯ НА ДВЕРИ, КОТОРАЯ ПЕЧАТАЕТ
============================================================
Сцена «глушитель стои́т», построенная на молчащем приборе, прошла бы и со снятым
глушителем. :class:`StdoutIsSwallowedTest` подаёт заглушку, печатающую в ОБА
потока, и ПРЕЖДЕ проверяет, что заглушка действительно печатает.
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

PROBE_NAME = "rebalance_economics_layer_is_implemented"

#: Дословная строка критерия §50 из карточки приказа. Литерал здесь НЕ дубль
#: объявления: :class:`CriterionTextMatchesTheOwnerCardTest` сверяет его с
#: карточкой, то есть литерал есть ПРЕТЕНЗИЯ, которую меряет сосед.
S50_LINE = "Реализован rebalance economics layer."

#: Имена приборов и их §-ы — ЛИТЕРАЛАМИ (см. ловушку выше).
TXN_MODULE = "spa_core.analytics.transaction_economics"
RT_MODULE = "spa_core.analytics.round_trip_economics"
TXN_SECTION = "§13"
RT_SECTION = "§14"


def _doc(section_prefix: str, verdict: str = "OK", **over) -> dict:
    """Минимальный отчёт прибора в форме, которую читает проба.

    По умолчанию — ЧИСТЫЙ отчёт: вердикт `OK`, находок нет. Все «плохие» сцены
    получаются сдвигом ОДНОГО поля, и поэтому каждая отвечает за свой бит.
    """
    doc = {
        "status": "OK",
        "engine": "scene",
        "is_advisory": True,
        "question": f"{section_prefix}: «сцена батареи, предмет объявлен прибором»",
        "declared": {"terms_declared": 3},
        "counts": {"terms_declared": 3, "terms_charged_total": 3},
        "verdict": verdict,
        "findings": [],
        "unmeasured": [],
    }
    doc.update(over)
    return doc


class _Stub(types.ModuleType):
    """Заглушка прибора. `calls` помнит, с чем проба его позвала."""

    def __init__(self, name: str, *, doc=None, measure_raises=None, drop=(),
                 prints=False):
        super().__init__(name)
        self._doc = doc
        self._measure_raises = measure_raises
        self._prints = prints
        self.calls: list = []
        if "measure" not in drop:
            self.measure = self._measure

    def _measure(self, data_dir, now=None):
        self.calls.append(data_dir)
        if self._prints:
            print("ПРИБОР ПЕЧАТАЕТ В STDOUT")
            sys.stderr.write("ПРИБОР ПЕЧАТАЕТ В STDERR\n")
        if self._measure_raises is not None:
            raise self._measure_raises
        return self._doc


#: Отравленная запись `sys.modules`: ввоз имени, у которого там стои́т `None`,
#: обязан кончиться `ImportError` — так закрывается дорога «прибор не ввозится»
#: БЕЗ правки предмета (`ECONOMICS_PROBERS` трогать нельзя: подменив объявление,
#: сцена мерила бы себя).
POISON = object()


@contextlib.contextmanager
def _installed(**stubs):
    """Подмена приборов в `sys.modules` — и возврат прежних в `finally`.

    Прямое присваивание без возврата запрещено (`.claude/rules/deployment.md`,
    § «СОСЕД ПО ПРОЦЕССУ»): его вред достаётся соседнему тесту, а не автору.
    """
    saved = {}
    for name, stub in stubs.items():
        saved[name] = (name in sys.modules, sys.modules.get(name))
        if stub is None:
            sys.modules.pop(name, None)
        elif stub is POISON:
            sys.modules[name] = None
        else:
            sys.modules[name] = stub
    try:
        yield stubs
    finally:
        for name, (had, prev) in saved.items():
            if had:
                sys.modules[name] = prev
            else:
                sys.modules.pop(name, None)


def _pair(txn_doc=None, rt_doc=None, **over):
    """Пара заглушек «§13 + §14» под их настоящими именами."""
    return {
        TXN_MODULE: _Stub(TXN_MODULE,
                          doc=_doc(TXN_SECTION) if txn_doc is None else txn_doc,
                          **over.pop("txn", {})),
        RT_MODULE: _Stub(RT_MODULE,
                         doc=_doc(RT_SECTION) if rt_doc is None else rt_doc,
                         **over.pop("rt", {})),
    }


def _run(stubs=None, **kw):
    """Позвать пробу ЧЕРЕЗ РЕЕСТР — так же, как её зовёт сводка §50."""
    kw.setdefault("data_dir", "/tmp/c1289-scene-data")
    if stubs is None:
        return ca.run_probe(PROBE_NAME, **kw)
    with _installed(**stubs):
        return ca.run_probe(PROBE_NAME, **kw)


class RegistrationTest(unittest.TestCase):
    """Проба обязана быть В РЕЕСТРЕ и объявлять ровно СВОЙ критерий §50."""

    def test_probe_is_registered(self):
        self.assertIn(PROBE_NAME, ca.PROBES)

    def test_probe_declares_the_s50_criterion_byte_for_byte(self):
        self.assertEqual(ca.PROBES[PROBE_NAME].s50_criterion, S50_LINE)

    def test_the_criterion_maps_to_exactly_this_probe(self):
        # Два объявления на один критерий — столкновение, и читатель обязан увидеть
        # его СПИСКОМ, а не одним именем.
        self.assertEqual(ca.probes_by_s50_criterion().get(S50_LINE), [PROBE_NAME])

    def test_only_the_data_tree_is_a_declared_input(self):
        # Объявление дерева у пробы есть её ПОДПИСЬ. `repo_root` НЕ объявлен
        # намеренно: дерево КОДА приборы берут ввозом (класс ADR-1127), и обещать
        # зависимость, которой они не исполняют, значило бы подписаться под ложью.
        self.assertEqual(ca.probe_tree_inputs(PROBE_NAME), ("data_dir",))


class DeclarationMatchesTheLiteralsTest(unittest.TestCase):
    """Литералы батареи и объявление пробы — ДВА утверждения, и они обязаны сойтись."""

    def test_exactly_two_halves_are_declared(self):
        # Одна половина была бы меркой УЖЕ критерия (ADR-1070); третий прибор поверх
        # двух живых — второй копией правила (ADR-220).
        self.assertEqual(len(ca.ECONOMICS_PROBERS), 2)

    def test_declared_modules_match_the_literals(self):
        self.assertEqual([str(s["module"]) for s in ca.ECONOMICS_PROBERS],
                         [TXN_MODULE, RT_MODULE])

    def test_declared_sections_match_the_literals(self):
        self.assertEqual([str(s["section"]) for s in ca.ECONOMICS_PROBERS],
                         [TXN_SECTION, RT_SECTION])

    def test_each_half_declares_the_prefix_of_its_own_section(self):
        for spec in ca.ECONOMICS_PROBERS:
            self.assertEqual(str(spec["question_prefix"]),
                             str(spec["section"]) + ":")

    def test_verdict_dictionary_has_exactly_three_states(self):
        # Три состояния, и ни одним больше: «сошлось · находка · не измерено».
        self.assertEqual(ca.ECONOMICS_VERDICT_CODES,
                         {"OK": 0, "FINDINGS": 1, "UNMEASURED": 2})


class CriterionTextMatchesTheOwnerCardTest(unittest.TestCase):
    """Строка объявления — слово ВЛАДЕЛЬЦА, а не формулировка пробы."""

    def test_line_is_present_in_the_order_card(self):
        card = os.path.join(REPO_ROOT, "nimbalyst-local", "tracker",
                            "inbox-task-portfolio-cio-dynamic-capital-alloc.md")
        if not os.path.exists(card):  # pragma: no cover — дерево без карточки
            self.fail(f"карточки приказа нет по пути {card} — претензию сверить нечем")
        body = open(card, encoding="utf-8").read()
        self.assertIn(S50_LINE, body)


class VerdictTransferTest(unittest.TestCase):
    """Вердикт — ПЕРЕНОС двери приборов, и перенос обязан быть конъюнкцией."""

    def test_both_ok_is_satisfied(self):
        verdict, detail = _run(_pair())
        self.assertEqual(verdict, ca.SATISFIED)
        self.assertIn("сошлась у ОБЕИХ половин", detail)

    def test_findings_of_the_first_half_name_that_half(self):
        txn = _doc(TXN_SECTION, verdict="FINDINGS",
                   findings=["СЦЕНА: swap fee сказать нечем"])
        verdict, detail = _run(_pair(txn_doc=txn))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("СЦЕНА: swap fee сказать нечем", detail)
        self.assertIn("Transaction economics", detail)
        # Вторая половина чиста — её словами вердикт не подписывается.
        self.assertNotIn("Учитывать round trip", detail)

    def test_findings_of_the_second_half_name_that_half(self):
        rt = _doc(RT_SECTION, verdict="FINDINGS",
                  findings=["СЦЕНА: eventual B exit выразить нечем"])
        verdict, detail = _run(_pair(rt_doc=rt))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("СЦЕНА: eventual B exit выразить нечем", detail)
        self.assertIn("Учитывать round trip", detail)
        self.assertNotIn("Transaction economics»:", detail)

    def test_findings_of_both_halves_are_named_together(self):
        txn = _doc(TXN_SECTION, verdict="FINDINGS", findings=["СЦЕНА-13"])
        rt = _doc(RT_SECTION, verdict="FINDINGS", findings=["СЦЕНА-14"])
        verdict, detail = _run(_pair(txn_doc=txn, rt_doc=rt))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("СЦЕНА-13", detail)
        self.assertIn("СЦЕНА-14", detail)

    def test_a_finding_without_a_named_kind_is_still_a_finding_and_says_so(self):
        txn = _doc(TXN_SECTION, verdict="FINDINGS", findings=[])
        verdict, detail = _run(_pair(txn_doc=txn))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("не назвав её породу", detail)

    def test_unmeasured_beats_findings(self):
        # Несущая сцена: «не измерено» НИКОГДА не выдаётся за находку (инв. #17), и
        # конъюнкция с неизвестным членом НЕИЗВЕСТНА.
        txn = _doc(TXN_SECTION, verdict="FINDINGS", findings=["СЦЕНА-13"])
        rt = _doc(RT_SECTION, verdict="UNMEASURED",
                  unmeasured=["СЦЕНА: дверь цены не ввезена"])
        verdict, detail = _run(_pair(txn_doc=txn, rt_doc=rt))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("СЦЕНА: дверь цены не ввезена", detail)
        self.assertIn("конъюнкция, у которой член неизвестен, НЕИЗВЕСТНА", detail)

    def test_unmeasured_names_which_half_went_blind(self):
        rt = _doc(RT_SECTION, verdict="UNMEASURED", unmeasured=["СЦЕНА-причина"])
        verdict, detail = _run(_pair(rt_doc=rt))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("§14", detail)

    def test_unmeasured_without_a_reason_is_said_aloud(self):
        # Прибор может объявить «не измерено» и не назвать причину — молчать об этом
        # нельзя: иначе «причины нет» слилось бы с «причина не прочитана».
        rt = _doc(RT_SECTION, verdict="UNMEASURED", unmeasured=[],
                  reason="СЦЕНА-reason")
        verdict, detail = _run(_pair(rt_doc=rt))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("причины не назвав", detail)
        self.assertIn("СЦЕНА-reason", detail)


class CollidingDeclarationReachesTheTailTest(unittest.TestCase):
    """ХВОСТ пробы достижим, и достижим он СТОЛКНОВЕНИЕМ объявления.

    Дыру нашёл мутант (`M04`: хвост `unmeasured` → `satisfied` ВЫЖИЛ): ни одна
    сцена до него в хвост не заходила, то есть fail-OPEN последней строки был
    невидим. Заходит сюда одно состояние — ДВА объявления с ОДНИМ §: тогда
    `codes` короче населения приборов, «все нули» истинно, а сказать «сошлось»
    нельзя, потому что опрошены не обе половины.

    Объявление здесь подменяется НАМЕРЕННО и с возвратом: предмет сцены — именно
    поведение пробы на столкновении, а НЕ содержимое настоящего объявления (его
    меряет :class:`DeclarationMatchesTheLiteralsTest`, и первым делом эта сцена
    требует, чтобы настоящее объявление НЕ сталкивалось).
    """

    def test_the_real_declaration_does_not_collide(self):
        sections = [str(s["section"]) for s in ca.ECONOMICS_PROBERS]
        self.assertEqual(len(set(sections)), len(sections))

    def test_a_collision_is_said_aloud_and_is_not_success(self):
        collided = tuple(dict(s, section=TXN_SECTION,
                              question_prefix=TXN_SECTION + ":")
                         for s in ca.ECONOMICS_PROBERS)
        self.assertEqual(len({str(s["section"]) for s in collided}), 1)
        prev = ca.ECONOMICS_PROBERS
        ca.ECONOMICS_PROBERS = collided
        try:
            stubs = {TXN_MODULE: _Stub(TXN_MODULE, doc=_doc(TXN_SECTION)),
                     RT_MODULE: _Stub(RT_MODULE, doc=_doc(TXN_SECTION))}
            verdict, detail = _run(stubs)
        finally:
            ca.ECONOMICS_PROBERS = prev
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не сложились", detail)


class StubsDoNotOutliveTheSceneTest(unittest.TestCase):
    """Подмена приборов НЕ переживает сцену — иначе вред достаётся СОСЕДУ.

    Дыру нашёл мутант (`M22`: снятие возврата в `finally` ВЫЖИЛО). Он выжил
    потому, что утёкшая заглушка делала соседний класс
    :class:`ProbeReadsTheRealProbersTest` ТАВТОЛОГИЧНЫМ: тот сверял вердикт пробы
    с вердиктом «живых» приборов, а живыми были те же заглушки, и обе стороны
    сходились по построению (дословно урок #1217 и § «СОСЕД ПО ПРОЦЕССУ»
    `.claude/rules/deployment.md`).
    """

    def test_the_real_modules_are_back_after_a_scene(self):
        _run(_pair())
        import importlib
        for module in (TXN_MODULE, RT_MODULE):
            mod = importlib.import_module(module)
            self.assertFalse(isinstance(mod, _Stub),
                             f"заглушка {module} ПЕРЕЖИЛА сцену")
            self.assertTrue(str(getattr(mod, "__file__", "") or "")
                            .endswith(module.rsplit(".", 1)[-1] + ".py"),
                            f"{module} после сцены не настоящий модуль: "
                            f"__file__={getattr(mod, '__file__', None)!r}")

    def test_a_scene_that_removed_a_name_puts_it_back(self):
        import importlib
        before = {m: sys.modules.get(m) for m in (TXN_MODULE, RT_MODULE)}
        with _installed(**{TXN_MODULE: None, RT_MODULE: POISON}):
            pass
        self.assertEqual({m: sys.modules.get(m) for m in (TXN_MODULE, RT_MODULE)},
                         before)
        self.assertTrue(callable(getattr(importlib.import_module(TXN_MODULE),
                                         "measure", None)))


class RefusalRoadsTest(unittest.TestCase):
    """Семь дорог к `unmeasured`: каждая требует СВОЮ причину и ЗАПРЕЩАЕТ чужую."""

    def test_prober_that_does_not_import(self):
        stubs = _pair()
        stubs[RT_MODULE] = POISON  # `None` в `sys.modules` ⇒ `ImportError`
        verdict, detail = _run(stubs)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не ввозится", detail)
        self.assertNotIn("не несёт двери", detail)

    def test_prober_without_the_measure_door(self):
        stubs = _pair(rt={"drop": ("measure",)})
        verdict, detail = _run(stubs)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не несёт двери 'measure'", detail)
        self.assertNotIn("упал", detail)

    def test_prober_that_raises(self):
        stubs = _pair(rt={"measure_raises": RuntimeError("СЦЕНА-падение")})
        verdict, detail = _run(stubs)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("упал: RuntimeError: СЦЕНА-падение", detail)
        self.assertNotIn("а не отчёт", detail)

    def test_prober_that_returns_something_other_than_a_report(self):
        stubs = _pair(rt_doc=["не отчёт"])
        verdict, detail = _run(stubs)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("а не отчёт", detail)
        self.assertNotIn("объявляет предметом", detail)

    def test_prober_whose_subject_does_not_bind(self):
        # Урок §22/§27/§15 (и ADR-1136): без сверки предмета «мерка есть» держалось
        # бы на ИМЕНИ модуля, а имя предмета не называет.
        rt = _doc(RT_SECTION, question="§41: «совсем другой предмет»")
        verdict, detail = _run(_pair(rt_doc=rt))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("привязка не сходится", detail)
        self.assertIn("§41", detail)

    def test_the_subject_of_the_first_half_is_bound_too(self):
        # Обратная половина той же сцены: сверка обязана стоять у ОБОИХ приборов, а
        # не у второго по счёту.
        txn = _doc(TXN_SECTION, question="§14: «предмет соседа»")
        verdict, detail = _run(_pair(txn_doc=txn))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("привязка не сходится", detail)

    def test_verdict_token_outside_the_dictionary(self):
        rt = _doc(RT_SECTION, verdict="ПОЧТИ_ХОРОШО")
        verdict, detail = _run(_pair(rt_doc=rt))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("'ПОЧТИ_ХОРОШО'", detail)
        self.assertIn("переносить нечего", detail)

    def test_missing_verdict_field_is_not_success(self):
        rt = _doc(RT_SECTION)
        rt.pop("verdict")
        verdict, detail = _run(_pair(rt_doc=rt))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("переносить нечего", detail)


class NamedDataTreeReachesBothProbersTest(unittest.TestCase):
    """Инъекция обязана доходить до ПРОВОДКИ, и «половина инъекции» — та же бомба."""

    def test_the_named_data_dir_reaches_both_halves(self):
        stubs = _pair()
        with _installed(**stubs):
            ca.run_probe(PROBE_NAME, data_dir="/tmp/c1289-named-tree")
        for name in (TXN_MODULE, RT_MODULE):
            self.assertEqual([str(p) for p in stubs[name].calls],
                             ["/tmp/c1289-named-tree"],
                             f"прибор {name} не получил НАЗВАННОГО каталога данных")

    def test_the_chosen_data_dir_is_printed(self):
        _, detail = _run(_pair(), data_dir="/tmp/c1289-printed-tree")
        self.assertIn("/tmp/c1289-printed-tree", detail)

    def test_the_default_data_dir_is_printed_too(self):
        # Умолчание ПЕЧАТАЕТСЯ: молча подставить своё дерево хуже ошибки — читатель
        # не узнает, о чьих данных ему ответили.
        stubs = _pair()
        with _installed(**stubs):
            _, detail = ca.run_probe(PROBE_NAME)
        self.assertIn("данные data", detail)


class StdoutIsSwallowedTest(unittest.TestCase):
    """Печать прибора не ломает окно сводки §50, а `stderr` НЕ глохнет."""

    def test_the_stub_really_prints(self):
        # Сперва убедиться, что сцена способна показать разницу: глушитель,
        # проверенный на молчащей двери, прошёл бы и будучи снятым.
        stub = _Stub(TXN_MODULE, doc=_doc(TXN_SECTION), prints=True)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            stub.measure("/tmp/c1289-print-check")
        self.assertIn("ПРИБОР ПЕЧАТАЕТ В STDOUT", out.getvalue())
        self.assertIn("ПРИБОР ПЕЧАТАЕТ В STDERR", err.getvalue())

    def test_stdout_is_swallowed_and_stderr_is_not(self):
        stubs = _pair(txn={"prints": True})
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            verdict, _ = _run(stubs)
        self.assertEqual(verdict, ca.SATISFIED)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ПРИБОР ПЕЧАТАЕТ В STDERR", err.getvalue())


class ProbeReadsTheRealProbersTest(unittest.TestCase):
    """Без этого класса батарея говорила бы только о заглушках (урок #1217)."""

    def _live(self, module: str):
        import importlib
        return importlib.import_module(module)

    def test_both_live_probers_import_and_carry_the_measure_door(self):
        for module in (TXN_MODULE, RT_MODULE):
            mod = self._live(module)
            # ПОДЛИННОСТЬ спрашивается ПЕРВОЙ: заглушка `types.ModuleType` без
            # `__file__` согласилась бы со всем, что ниже, и класс стал бы
            # тавтологией (урок #1217, мутант M22).
            self.assertTrue(str(getattr(mod, "__file__", "") or "")
                            .endswith(module.rsplit(".", 1)[-1] + ".py"),
                            f"{module} — НЕ настоящий модуль: "
                            f"__file__={getattr(mod, '__file__', None)!r}")
            self.assertTrue(callable(getattr(mod, "measure", None)),
                            f"у живого прибора {module} нет двери 'measure'")

    def test_each_live_prober_declares_the_section_the_probe_binds_to(self):
        import pathlib
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for module, prefix in ((TXN_MODULE, "§13:"), (RT_MODULE, "§14:")):
                mod = self._live(module)
                self.assertTrue(str(getattr(mod, "__file__", "") or ""),
                                f"{module} — НЕ настоящий модуль")
                sink = io.StringIO()
                with contextlib.redirect_stdout(sink):
                    doc = mod.measure(pathlib.Path(tmp))
                self.assertTrue(str(doc.get("question") or "").startswith(prefix),
                                f"живой прибор {module} объявил предметом "
                                f"{str(doc.get('question'))[:60]!r}")

    def test_live_verdict_of_the_probe_equals_the_conjunction_of_live_probers(self):
        import pathlib
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tokens = []
            for module in (TXN_MODULE, RT_MODULE):
                self.assertTrue(
                    str(getattr(self._live(module), "__file__", "") or ""),
                    f"{module} — НЕ настоящий модуль: сверка вердиктов стала бы "
                    f"сверкой заглушки с самой собой")
                sink = io.StringIO()
                with contextlib.redirect_stdout(sink):
                    doc = self._live(module).measure(pathlib.Path(tmp))
                tokens.append(str(doc.get("verdict") or ""))
            expected = (ca.UNMEASURED if "UNMEASURED" in tokens
                        else ca.NOT_SATISFIED if "FINDINGS" in tokens
                        else ca.SATISFIED if tokens == ["OK", "OK"]
                        else ca.UNMEASURED)
            verdict, _ = ca.run_probe(PROBE_NAME, data_dir=tmp)
        self.assertEqual(verdict, expected)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
