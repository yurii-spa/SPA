"""Проба §50 «Все scenario tests проходят» — объявление мерки у ЖИВОЙ пробы §37 (ADR-1136).

Что здесь проверяется и почему именно так
=========================================
ТРЕТИЙ член класса ADR-1133 («прибор предмета ЖИВ, мерки у критерия НЕТ») — и самый
дешёвый из трёх: у §22 (ADR-1133) и §27 (ADR-1135) пробу пришлось написать, а проба §37
`owner_scenes_pass_and_discriminate` живёт с 11.11 ВМЕСТЕ со своей батареей
(`spa_core/tests/test_testing_scenario_census.py`). Не хватало РОВНО одной строки
объявления, поэтому сводка §50 (`scripts/cio_dod_rollup.py`) честно печатала «машинной
пробы, объявившей себя мерой этого критерия, в реестре НЕТ».

Поэтому батарея НЕ перемеряет сцены владельца — это предмет батареи прибора. Она
спрашивает ровно три вещи:

1. **объявление** — та ли строка критерия, одна ли проба на неё, та ли строка в карточке
   ВЛАДЕЛЬЦА (а не формулировка пробы);
2. **что проба сделала с ОТВЕТОМ прибора** — сцены подменяют прибор в `sys.modules`
   (модуль ПАКЕТНЫЙ, и проба ввозит его ИМЕНЕМ, поэтому подмена доходит) и смотрят,
   какой вердикт вышел;
3. **что проба читает НАСТОЯЩИЙ прибор** — один тест гоняет живой прибор и требует
   совпадения вердиктов. Без него вся батарея говорила бы только о заглушках, то есть
   была бы зелена по построению (урок #1217).

К одному вердикту ведут ДЕВЯТЬ дорог — требуем ПРИЧИНУ, а не слово `unmeasured`
==============================================================================
Форма названа заказом G1106 п. 3 заранее: «проба требует ИСХОД и не требует ПРИЧИНУ».
У `unmeasured` здесь девять дорог (аргумент подан · прибор не ввозится · нет двери
`run` · нет двери `CARD_REL` · нет двери `OWNER_SCENES_DECLARED` · прибор упал ·
вернул не отчёт · предмет не сошёлся · паритет не измерен · контроль сломан · число
сцен не то · сцена или сверка тестов не измерены), поэтому каждая сцена требует СВОЮ
причину И ЗАПРЕЩАЕТ чужую. Сцена, которой довольно слова `unmeasured`, зелена при любой
из них — то есть не отличает починку от поломки.

🪤 Ввоз ФОРМОЙ `from … import …` сделал бы подмену невидимой
=============================================================
До ADR-1136 проба ввозила прибор формой `from spa_core.analytics import
testing_scenario_census`, а она читает АТРИБУТ пакета, выставленный при первом ввозе.
Подмена `sys.modules["spa_core.analytics.testing_scenario_census"]` до такой пробы НЕ
доходит, и сцена «прибора нет ⇒ отказ» была бы зелена по построению (урок ADR-1127).
:class:`ProbeReadsTheProberNotItsOwnCopyTest` меряет именно это: заглушка обязана быть
ПОЗВАНА.
"""
from __future__ import annotations

import os
import sys
import types
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:  # pragma: no cover — путь сцены, не предмет
    sys.path.insert(0, REPO_ROOT)

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE_NAME = "owner_scenes_pass_and_discriminate"

#: Дословная строка критерия §50 из карточки приказа. Литерал здесь НЕ дубль
#: объявления: :class:`CriterionTextMatchesTheOwnerCardTest` сверяет его с КАРТОЧКОЙ,
#: то есть литерал есть ПРЕТЕНЗИЯ, которую меряет сосед, а не вторая копия правды.
S50_LINE = "Все scenario tests проходят."

#: Критерий §49, у которого СВОЯ проба. Нужен, чтобы «scenario tests» нельзя было
#: прочитать как «весь набор репозитория»: отделённость меряется, а не заявляется.
S49_NEIGHBOUR = "No regression"

CARD_REL = os.path.join("nimbalyst-local", "tracker",
                        "inbox-task-portfolio-cio-dynamic-capital-alloc.md")


def _scene(n: int, *, scene_kind="as_expected", tear_kind="discriminates",
           door="present", tests="present", reason=None) -> dict:
    """Строка сцены в той форме, которую читает проба."""
    return {
        "n": n,
        "title": f"сцена {n}",
        "scene_kind": scene_kind,
        "tear_kind": tear_kind,
        "reason": reason,
        "door": {"kind": door},
        "tests": {"kind": tests, "refs": [f"spa_core/tests/t.py::scene_{n}"]},
    }


def _doc(*, scenes=None, **over) -> dict:
    """Минимальный отчёт прибора §37 в форме, которую читает проба."""
    rows = scenes if scenes is not None else {
        str(i): _scene(i) for i in range(1, 16)
    }
    doc = {
        "owner_section": ca.SCENARIO_SECTION,
        "parity": {"parsed": {"measured": True, "reason": ""}},
        "control": {"ok": True, "reason": ""},
        "scenes": rows,
        "tally": {"door": {"present": 15}, "scene": {"as_expected": 15},
                  "tear": {"discriminates": 15}, "tests": {"present": 15}},
    }
    doc.update(over)
    return doc


class _Stub(types.ModuleType):
    """Заглушка прибора §37. `calls` помнит, с чем проба его позвала."""

    def __init__(self, *, doc=None, run_raises=None, drop=(), declared=15):
        super().__init__(ca.SCENARIO_CENSUS_MODULE)
        self._doc = _doc() if doc is None else doc
        self._run_raises = run_raises
        self.calls: list = []
        if "run" not in drop:
            self.run = self._run
        if "CARD_REL" not in drop:
            self.CARD_REL = CARD_REL
        if "OWNER_SCENES_DECLARED" not in drop:
            self.OWNER_SCENES_DECLARED = declared

    def _run(self, **kw):
        self.calls.append(kw)
        if self._run_raises is not None:
            raise self._run_raises
        return self._doc


class _InstalledStub:
    """Подмена прибора в `sys.modules` — и возврат прежнего в `finally`.

    Прямое присваивание без возврата запрещено (`.claude/rules/deployment.md`,
    § «СОСЕД ПО ПРОЦЕССУ»): его вред достаётся соседнему тесту, а не автору.
    """

    def __init__(self, stub):
        self.stub = stub
        self.name = ca.SCENARIO_CENSUS_MODULE

    def __enter__(self):
        self.had = self.name in sys.modules
        self.prev = sys.modules.get(self.name)
        sys.modules[self.name] = self.stub
        return self.stub

    def __exit__(self, *exc):
        if self.had:
            sys.modules[self.name] = self.prev
        else:
            sys.modules.pop(self.name, None)
        return False


def _run(stub=None, **kw):
    """Позвать пробу ЧЕРЕЗ РЕЕСТР — так же, как её зовёт сводка §50."""
    if stub is None:
        return ca.run_probe(PROBE_NAME, **kw)
    with _InstalledStub(stub):
        return ca.run_probe(PROBE_NAME, **kw)


class RegistrationTest(unittest.TestCase):
    """Проба обязана быть В РЕЕСТРЕ и объявлять ровно СВОЙ критерий §50."""

    def test_probe_is_registered(self):
        self.assertIn(PROBE_NAME, ca.PROBES)

    def test_probe_declares_the_s50_criterion_byte_for_byte(self):
        self.assertEqual(ca.PROBES[PROBE_NAME].s50_criterion, S50_LINE)

    def test_the_criterion_maps_to_exactly_this_probe(self):
        # Два объявления на один критерий — столкновение, и сводка обязана увидеть
        # его списком, а не одним именем.
        self.assertEqual(ca.probes_by_s50_criterion().get(S50_LINE), [PROBE_NAME])

    def test_the_probe_keeps_its_tz_section_declaration(self):
        # Одна проба — мера и §37 ТЗ, и этого критерия §50: §50 есть СВОДКА ТЗ, а
        # не второй перечень требований. Снятие §37 ради §50 развело бы две копии
        # одного правила (ADR-220).
        doc = ca.PROBES[PROBE_NAME].__doc__ or ""
        self.assertIn("§37", doc)

    def test_only_the_repo_tree_is_a_declared_input(self):
        # Прибор §37 строит сцены из ЛИТЕРАЛОВ владельца на живых дверях и живой
        # `data/` не читает. Объяви проба `data_dir` — читатель сводки решил бы,
        # что вердикт зависит от каталога состояния, а он от него не зависит.
        self.assertEqual(ca.probe_tree_inputs(PROBE_NAME), ("repo_root",))


class CriterionTextMatchesTheOwnerCardTest(unittest.TestCase):
    """Строка объявления — слово ВЛАДЕЛЬЦА, а не формулировка пробы."""

    def _card_text(self) -> str:
        card = os.path.join(REPO_ROOT, CARD_REL)
        if not os.path.exists(card):  # pragma: no cover
            self.fail(f"карточки приказа нет в дереве {card} — предпосылка сцены "
                      f"НЕ ОБЕСПЕЧЕНА, и судить о паритете нечем")
        with open(card, encoding="utf-8") as fh:
            return fh.read()

    def test_line_is_present_in_the_order_card(self):
        self.assertIn(S50_LINE, self._card_text(),
                      "строка критерия §50 разошлась с карточкой — объявление стало "
                      "сиротой, и сводка §50 докладывает сироту находкой")

    def test_the_neighbour_s49_criterion_is_a_different_line(self):
        # «Все scenario tests проходят» (§50) и «Existing risk/security/architecture
        # tests проходят» (§49 `No regression`) — РАЗНЫЕ требования владельца, и у
        # второго своя проба. Совпади они, объявление было бы ложным усилением.
        self.assertNotEqual(S50_LINE, S49_NEIGHBOUR)
        by49 = ca.probes_by_s49_criterion()
        self.assertIn(S49_NEIGHBOUR, by49)
        self.assertNotIn(PROBE_NAME, by49.get(S49_NEIGHBOUR, []))


class VerdictIsTransferredTest(unittest.TestCase):
    """Вердикт — исход прибора, перенесённый в столбец критерия."""

    def test_all_fifteen_clean_is_satisfied(self):
        verdict, detail = _run(_Stub())
        self.assertEqual(verdict, ca.SATISFIED)
        self.assertIn("15", detail)

    def test_contrary_scene_is_not_satisfied_and_is_named(self):
        rows = {str(i): _scene(i) for i in range(1, 16)}
        rows["2"] = _scene(2, scene_kind="contrary")
        verdict, detail = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("Test 2", detail)
        self.assertIn("contrary", detail)
        # Чужие сцены в отказ не попадают: иначе читатель не узнает, которая.
        self.assertNotIn("Test 3", detail)

    def test_indiscriminate_tear_is_not_satisfied(self):
        # Сцена, зелёная при любом значении, мерой не является
        # (`.claude/rules/acceptance.md` п. 3) — «тест проходит» без различимости
        # есть утверждение ни о чём.
        rows = {str(i): _scene(i) for i in range(1, 16)}
        rows["7"] = _scene(7, tear_kind="indiscriminate")
        verdict, detail = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("Test 7", detail)
        self.assertIn("indiscriminate", detail)

    def test_absent_door_is_not_satisfied(self):
        rows = {str(i): _scene(i) for i in range(1, 16)}
        rows["5"] = _scene(5, door="absent")
        verdict, detail = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("двери нет", detail)

    def test_partial_door_alone_does_not_fail_the_criterion(self):
        # Недостающие входы двери — предмет ИСПОЛНИТЕЛЕЙ, а не сцены. Вали
        # критерий на `partial`, и он отвечал бы о чужом долге.
        rows = {str(i): _scene(i, door="partial") for i in range(1, 16)}
        verdict, _ = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.SATISFIED)

    def test_missing_scene_test_is_not_satisfied(self):
        rows = {str(i): _scene(i) for i in range(1, 16)}
        rows["9"] = _scene(9, tests="absent")
        verdict, detail = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("тест absent", detail)


class EveryRoadToUnmeasuredNamesItselfTest(unittest.TestCase):
    """Дорог к `unmeasured` много, и каждая обязана назвать СВОЮ причину."""

    def test_argument_is_refused_with_its_own_reason(self):
        # Обратная половина сцены: на ТОЙ ЖЕ заглушке без аргумента вердикт
        # выносится. Без неё «отказ» был бы зелен и у сломанной заглушки.
        self.assertEqual(_run(_Stub())[0], ca.SATISFIED)
        with _InstalledStub(_Stub()):
            verdict, detail = ca.run_probe(f"{PROBE_NAME}:test_1")
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", detail)
        self.assertNotIn("не ввозится", detail)

    def test_module_absent_says_it_does_not_import(self):
        name = ca.SCENARIO_CENSUS_MODULE
        prev, had = sys.modules.get(name), name in sys.modules
        sys.modules[name] = None  # import_module по None-записи → ImportError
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

    def test_missing_card_rel_door_names_card_rel(self):
        verdict, detail = _run(_Stub(drop=("CARD_REL",)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("'CARD_REL'", detail)
        self.assertIn("не несёт двери", detail)

    def test_missing_declared_count_door_names_it(self):
        verdict, detail = _run(_Stub(drop=("OWNER_SCENES_DECLARED",)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("'OWNER_SCENES_DECLARED'", detail)
        self.assertIn("не несёт двери", detail)

    def test_prober_crash_names_the_prober_not_the_probe(self):
        verdict, detail = _run(_Stub(run_raises=KeyError("сцена 4")))
        self.assertEqual(verdict, ca.UNMEASURED)
        # ИМЕННО «прибор §37 упал», а не «проба упала»: сними ловушку внутри
        # пробы — и `run_probe` поймает то же исключение своим общим неводом,
        # вердикт останется `unmeasured`, а читатель решит, что сломана МЕРКА, а
        # не прибор. Проверка на слово «упал» мутацию бы пропустила.
        self.assertIn("прибор §37 упал", detail)
        self.assertIn("KeyError", detail)
        self.assertNotIn("проба упала", detail)
        self.assertNotIn("не несёт двери", detail)

    def test_non_report_names_the_returned_type(self):
        verdict, detail = _run(_Stub(doc=["не отчёт"]))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("list", detail)
        self.assertIn("не отчёт", detail)

    def test_foreign_subject_is_unmeasured_not_a_finding(self):
        # НЕСУЩАЯ сцена объявления: без сверки предмета «мерка есть» держалось бы
        # на ИМЕНИ модуля, и прибор, переделанный под другой раздел ТЗ, молча
        # отдал бы свой вердикт под ЭТИМ критерием владельца.
        rows = {str(i): _scene(i) for i in range(1, 16)}
        rows["1"] = _scene(1, scene_kind="contrary")
        doc = _doc(scenes=rows, owner_section="38. Historical replay")
        verdict, detail = _run(_Stub(doc=doc))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("38. Historical replay", detail)
        self.assertIn(ca.SCENARIO_SECTION, detail)
        self.assertIn("не сходится", detail)
        # И НЕ находка: чужой предмет не есть неисполненный критерий.
        self.assertNotIn("не исполнены", detail)

    def test_parity_not_measured_says_so(self):
        doc = _doc(parity={"parsed": {"measured": False,
                                      "reason": "заголовок §37 в карточке не найден"}})
        verdict, detail = _run(_Stub(doc=doc))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("паритет", detail)
        self.assertIn("заголовок §37 в карточке не найден", detail)
        self.assertNotIn("контрольная сцена", detail)

    def test_broken_control_scene_says_so(self):
        doc = _doc(control={"ok": False, "reason": "базовая книга не одобрена гейтом"})
        verdict, detail = _run(_Stub(doc=doc))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("контрольная сцена", detail)
        self.assertIn("базовая книга не одобрена гейтом", detail)
        self.assertNotIn("паритет", detail)

    def test_wrong_scene_count_says_so(self):
        rows = {str(i): _scene(i) for i in range(1, 15)}  # 14, а объявлено 15
        verdict, detail = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("14", detail)
        self.assertIn("15", detail)
        self.assertNotIn("контрольная сцена", detail)

    def test_unmeasured_scene_says_so(self):
        rows = {str(i): _scene(i) for i in range(1, 16)}
        rows["11"] = _scene(11, scene_kind=ca.UNMEASURED,
                            reason="дверь ёмкости не ввезена")
        verdict, detail = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не измерены", detail)
        # ПРИЧИНА, а не только номер сцены: до ADR-1136 проба собирала причины и
        # печатала `sorted()` по КЛЮЧАМ, выбрасывая их — читатель сводки §50 видел
        # «не измерены: ['11']» и не мог отличить одну дорогу от другой.
        self.assertIn("Test 11", detail)
        self.assertIn("дверь ёмкости не ввезена", detail)
        # Именно НЕ находка: неизмеренная сцена и неисполненная — разные состояния.
        self.assertNotIn("не исполнены", detail)

    def test_unmeasured_test_cross_check_carries_its_refs(self):
        # Вторая дорога к той же строке: сцена измерена, а СВЕРКА ТЕСТОВ нет.
        # Причина у неё другая (ссылки), и подменять её причиной сцены нельзя.
        rows = {str(i): _scene(i) for i in range(1, 16)}
        rows["4"] = _scene(4, tests=ca.UNMEASURED)
        verdict, detail = _run(_Stub(doc=_doc(scenes=rows)))
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("Test 4", detail)
        self.assertIn("scene_4", detail)
        self.assertNotIn("дверь ёмкости", detail)


class ProbeReadsTheProberNotItsOwnCopyTest(unittest.TestCase):
    """Подмена прибора обязана ДОХОДИТЬ — иначе все сцены выше тавтологичны."""

    def test_the_stub_is_actually_called(self):
        stub = _Stub()
        _run(stub)
        self.assertEqual(len(stub.calls), 1,
                         "заглушка не позвана: проба читает не прибор из "
                         "`sys.modules`, и сцены батареи ничего не меряют")

    def test_write_is_always_false(self):
        # Проба — мерка, а не производитель: прогон прибора по умолчанию пишет
        # артефакт, и проба, пишущая при каждом замере сводки, была бы писателем.
        stub = _Stub()
        _run(stub)
        self.assertIs(stub.calls[0].get("write"), False)

    def test_named_tree_reaches_the_prober(self):
        stub = _Stub()
        _run(stub, repo_root="/tmp/c1283-root")
        kw = stub.calls[0]
        self.assertEqual(kw.get("root"), "/tmp/c1283-root")
        # Путь карточки берётся ОТ ТОГО ЖЕ дерева: разойдись они, один вердикт
        # собрался бы из двух деревьев («половина инъекции»).
        self.assertEqual(kw.get("card_path"),
                         os.path.join("/tmp/c1283-root", CARD_REL))

    def test_undeclared_tree_is_not_invented(self):
        stub = _Stub()
        _run(stub, data_dir="/tmp/c1283-data")
        self.assertNotIn("data_dir", stub.calls[0])


class ProbeReadsTheRealProberTest(unittest.TestCase):
    """Один тест на НАСТОЯЩЕМ приборе — иначе батарея зелена по построению."""

    def test_probe_agrees_with_the_live_prober(self):
        from spa_core.analytics import testing_scenario_census as live
        try:
            doc = live.run(root=REPO_ROOT,
                           card_path=os.path.join(REPO_ROOT, live.CARD_REL),
                           write=False)
        except BaseException as exc:  # noqa: BLE001
            # Прибор не смог ответить — тогда и проба обязана сказать «не
            # измерено» и НАЗВАТЬ причину, а не вынести вердикт.
            verdict, detail = ca.run_probe(PROBE_NAME, repo_root=REPO_ROOT)
            self.assertEqual(verdict, ca.UNMEASURED,
                             f"живой прибор упал ({type(exc).__name__}), а проба "
                             f"вынесла вердикт {verdict!r}")
            self.assertTrue(detail.strip(), "причина не названа")
            return
        self.assertEqual(doc.get("owner_section"), ca.SCENARIO_SECTION,
                         "прибор объявляет другой предмет, чем ждёт проба — "
                         "объявление §50 держалось бы на имени модуля")
        tally = doc.get("tally") or {}
        clean = (tally.get("scene", {}).get("as_expected") == live.OWNER_SCENES_DECLARED
                 and tally.get("tear", {}).get("discriminates") == live.OWNER_SCENES_DECLARED
                 and tally.get("door", {}).get("absent") == 0
                 and tally.get("tests", {}).get("present") == live.OWNER_SCENES_DECLARED)
        verdict, detail = ca.run_probe(PROBE_NAME, repo_root=REPO_ROOT)
        self.assertIn(verdict, (ca.SATISFIED, ca.NOT_SATISFIED, ca.UNMEASURED))
        if verdict != ca.UNMEASURED:
            self.assertEqual(verdict, ca.SATISFIED if clean else ca.NOT_SATISFIED,
                             f"проба разошлась с живым прибором: tally={tally}, "
                             f"пояснение пробы: {detail[:300]}")

    def test_the_tear_axis_is_not_what_produces_todays_verdict(self):
        """Ось «различает» на замере 28.11 даёт 15/15 — она НЕ шире критерия.

        Если бы отказ производила именно она, объявление §50 было бы ложным
        усилением (ADR-1070): критерий владельца говорит «проходят». Замер
        обязан оставаться замером, поэтому расхождение здесь — находка, а не
        молчание.

        Прибор не ответил ⇒ падать ГРОМКО, а не скипать: скип делает «не
        измерено» неотличимым от «прошло» (`.claude/rules/deployment.md`,
        § «ЛИЧНОСТЬ ПРОЦЕССА»), и в дифференциальном замере такой тест не
        краснеет и не проходит — он ИСЧЕЗАЕТ (урок #465).
        """
        from spa_core.analytics import testing_scenario_census as live
        try:
            doc = live.run(root=REPO_ROOT,
                           card_path=os.path.join(REPO_ROOT, live.CARD_REL),
                           write=False)
        except BaseException as exc:  # noqa: BLE001
            self.fail(f"предпосылка сцены НЕ ОБЕСПЕЧЕНА: живой прибор §37 не "
                      f"ответил ({type(exc).__name__}: {exc}) — об оси различимости "
                      f"сказать нечего, и молчать об этом нельзя")
        tear = (doc.get("tally") or {}).get("tear") or {}
        self.assertEqual(tear.get("indiscriminate"), 0,
                         f"ось различимости стала производить вердикт ({tear}) — "
                         f"объявление §50 надо перечитать против слова владельца")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
