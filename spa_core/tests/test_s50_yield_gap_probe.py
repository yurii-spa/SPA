"""Проба §50 «Новый CIO показывает понятный Yield Gap» (ADR-1144).

Что здесь проверяется и почему именно так
=========================================
Проба `cio_yield_gap_is_shown_and_intelligible` не содержит СВОЕЙ мерки: она
сужает до ОДНОГО числа владельца вердикты ДВУХ живых приборов — §49
(`spa_core/monitoring/owner_visibility_census.py`, доставка предмета до
владельца) и §33 (`spa_core/analytics/portfolio_kpi_census.py`, род выделенного
KPI) — и складывает их КОНЪЮНКЦИЕЙ. Поэтому батарея спрашивает пять вещей:

1. **что проба сделала с ОТВЕТАМИ приборов** — сцены подменяют приборы в
   `sys.modules` (модули ПАКЕТНЫЕ, подмена доходит) и смотрят, какой вердикт вышел;
2. **что складывает она КОНЪЮНКЦИЮ, а не что попало** — сцена, где одна половина
   НЕ ИЗМЕРЕНА, а другая несёт находку, обязана дать `unmeasured`: конъюнкция, у
   которой член неизвестен, НЕИЗВЕСТНА, и «не измерено» никогда не выдаётся за
   находку (инв. #17);
3. **что ПОЛОВИН ровно две и ни одна не решает одна** — обе односторонние сцены
   («доехало, но врёт» и «верно, но не видно») обязаны дать `not_satisfied`:
   одна половина была бы меркой УЖЕ критерия, то есть ложным усилением (ADR-1070);
4. **что объявление дерева есть ПОДПИСЬ** — `probe_tree_inputs` печатает
   ПРИНЯТОЕ, а не использованное, поэтому отдельная сцена ловит ОБА прибора на
   том, какое дерево и какой момент до них ДОШЛИ; принять вход и не передать его
   прибору есть ЛОЖНОЕ объявление;
5. **что проба читает НАСТОЯЩИЕ приборы** — :class:`ProbeReadsTheRealProbersTest`
   гоняет живые приборы и требует совпадения с их собственными дверями. Без этого
   вся батарея говорила бы только о заглушках, то есть была бы зелена по
   построению (урок #1217). **Докуда доходит эта сцена — ИЗМЕРЕНО и сказано
   вслух:** в worktree и на CI `data/` есть замороженный канон без журнала
   решений, поэтому живьём достижима ТОЛЬКО ветка «НЕ ИЗМЕРЕНО»; ветку находки
   живьём закрывает прогон против прод-каталога (ADR-1144). Чтобы сцена не стала
   тавтологией, она требует ДОСЛОВНУЮ причину настоящего прибора в выводе пробы —
   заглушка такую выдумать не может.

К `unmeasured` ведут ШЕСТНАДЦАТЬ дорог — требуем ПРИЧИНУ, а не исход
====================================================================
Дороги: прибор §49 не ввезён · привязка §49 не сошлась · §49 упал · §49 вернул не
отчёт · §49 сам не измерен · ни одной книги · ось поверхностей не измерена · строки
предмета нет в книге · доставка предмета `unmeasured` · прибор §33 не ввезён ·
выделение §33 не сошлось · §33 упал · §33 вернул не отчёт · строки KPI нет · род
KPI `unmeasured` · словарь годных родов пуст. Сцена, которой довольно слова
`unmeasured`, зелена при любой из шестнадцати — то есть не отличает починку от
поломки. Поэтому каждая сцена требует СВОЮ причину И ЗАПРЕЩАЕТ чужую.

🪤 ОЖИДАЕМОЕ — ЛИТЕРАЛОМ, равенство литерала и объявления — ОТДЕЛЬНО
====================================================================
Сцена, чей ожидаемый результат ВЫЧИСЛЕН из предмета проверки, тавтологична
(`assertIn(ca.X, out)` проходит всегда, если мутант обнулит `ca.X`). Поэтому
строка критерия, ключ предмета и слова владельца стоят здесь ЛИТЕРАЛАМИ, а их
совпадение с объявлением пробы и с карточкой приказа меряют ОТДЕЛЬНЫЕ тесты
(:class:`DeclarationMatchesTheLiteralsTest`, :class:`CriterionTextMatchesTheOwnerCardTest`).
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

PROBE_NAME = "cio_yield_gap_is_shown_and_intelligible"

#: Дословная строка критерия §50 из карточки приказа. Литерал здесь НЕ дубль
#: объявления: :class:`CriterionTextMatchesTheOwnerCardTest` сверяет его с
#: карточкой, то есть литерал есть ПРЕТЕНЗИЯ, которую меряет сосед.
S50_LINE = "Новый CIO показывает понятный Yield Gap."

#: Имена приборов, их §-ы, ключ предмета и слова владельца — ЛИТЕРАЛАМИ.
OVC_MODULE = "spa_core.monitoring.owner_visibility_census"
PKC_MODULE = "spa_core.analytics.portfolio_kpi_census"
ECC_MODULE = "spa_core.analytics.error_class_census"
SUBJECT_KEY = "yield_gap"
OWNER_WORDS = "Yield Gap"
CARD_REL = "nimbalyst-local/tracker/inbox-task-portfolio-cio-dynamic-capital-alloc.md"

TREE = "/tmp/ygap-code-tree"
DATA = "/tmp/ygap-data-dir"


def _ovc_stub(*, books=None, measured=True, reason=None, surface_measured=True,
              surface_reason=None, not_read=(), subjects=None, raises=None,
              returns=None, prints=False, recorder=None):
    """Заглушка прибора §49. Поля словаря — ровно те, что читает проба."""
    mod = types.ModuleType(OVC_MODULE)
    mod.DELIVERY_FIELD = "field"
    mod.DELIVERY_PROSE = "prose_only"
    mod.DELIVERY_ABSENT = "absent"
    mod.DELIVERY_UNMEASURED = "unmeasured"
    mod.SUBJECTS = subjects if subjects is not None else (
        ("current_apy", "book_apy_pp", "current APY", "number"),
        (SUBJECT_KEY, "gain_pp", OWNER_WORDS, "number"),
    )

    def run_census(data_dir, now=None, repo_root=None):
        if recorder is not None:
            recorder.append({"prober": "ovc", "data_dir": str(data_dir),
                             "repo_root": str(repo_root), "now": now})
        if prints:
            print("печать прибора §49 в stdout")
            print("печать прибора §49 в stderr", file=sys.stderr)
        if raises is not None:
            raise raises
        if returns is not None:
            return returns
        return {
            "measured": measured, "reason": reason,
            "books": books if books is not None else {
                "conservative": {"subjects": [
                    {"subject": SUBJECT_KEY, "delivery": "field",
                     "delivered_as": "yield_gap_pp", "recorded": True},
                ]},
            },
            "surface_fields": {"measured": surface_measured,
                               "reason": surface_reason,
                               "not_read": list(not_read)},
        }

    mod.run_census = run_census
    return mod


def _pkc_stub(*, kind="produced", reason="род чист", emphasis=OWNER_WORDS,
              produced_kinds=("produced",), row_present=True, raises=None,
              returns=None, prints=False, recorder=None):
    """Заглушка прибора §33. Поля словаря — ровно те, что читает проба."""
    mod = types.ModuleType(PKC_MODULE)
    mod.OWNER_EMPHASIS = emphasis
    mod.PRODUCED_KINDS = tuple(produced_kinds)
    mod.OWNER_KPIS_DECLARED = 12

    def load_carriers(base, root):
        if recorder is not None:
            recorder.append({"prober": "pkc", "data_dir": str(base),
                             "repo_root": str(root)})
        return {"replay": {}}

    def measure_kpis(carriers, slo, now):
        if recorder is not None:
            recorder.append({"prober": "pkc_now", "now": now})
        if prints:
            print("печать прибора §33 в stdout")
            print("печать прибора §33 в stderr", file=sys.stderr)
        if raises is not None:
            raise raises
        if returns is not None:
            return returns
        rows = {emphasis: {"kind": kind, "reason": reason}} if row_present else {}
        return {"kpis": rows, "emphasis_kind": kind}

    mod.load_carriers = load_carriers
    mod.measure_kpis = measure_kpis
    return mod


def _ecc_stub():
    mod = types.ModuleType(ECC_MODULE)
    mod.load_slo = lambda root: {}
    return mod


class _Scene:
    """Подменить приборы на время сцены и вернуть как было — ДВУМЯ дверями.

    🪤 ПОДМЕНА ТОЛЬКО В `sys.modules` ЗЕЛЕНА ПО ПОСТРОЕНИЮ, И ЭТО ИЗМЕРЕНО
    ====================================================================
    Проба ввозит приборы как `from spa_core.monitoring import
    owner_visibility_census`, а такой ввоз берёт **АТРИБУТ ПАКЕТА**, если тот
    уже выставлен, и запись в `sys.modules` при этом НЕ ЧИТАЕТСЯ вовсе. Пока
    батарея идёт ОДНА, настоящий подмодуль не импортирован никем, атрибута нет,
    и ввоз падает на машинерию импорта — то есть на заглушку. Стои́т рядом в ТОМ
    ЖЕ процессе сосед, который приборы уже ввёз (`test_card_acceptance.py`
    гоняет КАЖДУЮ пробу реестра живьём), — и атрибут выставлен, заглушка
    обойдена, сцены судят ЖИВОЙ прибор.

    Замер цикла #1290: батарея ОДНА — **35 passed**; она же рядом с
    `test_card_acceptance.py` в одном процессе — **27 failed**. Код пробы при
    этом не менялся ни на байт. Это тот же класс, что § «СОСЕД ПО ПРОЦЕССУ»
    в `.claude/rules/deployment.md` (ADR-1075), но через дверь ИМПОРТА, а не
    через утёкший атрибут модуля.

    Поэтому сцена закрывает ОБЕ двери — запись в `sys.modules` И атрибут
    пакета — и возвращает обе; закрыть одну значило бы «половину инъекции».
    """

    def __init__(self, ovc=None, pkc=None, ecc=None, drop=()):
        self.mods = {}
        if ovc is not None:
            self.mods[OVC_MODULE] = ovc
        if pkc is not None:
            self.mods[PKC_MODULE] = pkc
        self.mods[ECC_MODULE] = ecc if ecc is not None else _ecc_stub()
        self.drop = tuple(drop)
        self.saved = {}
        self.saved_attrs = {}

    @staticmethod
    def _parent_and_leaf(name):
        pkg, _, leaf = name.rpartition(".")
        return sys.modules.get(pkg), leaf

    def __enter__(self):
        for name in list(self.mods) + list(self.drop):
            self.saved[name] = sys.modules.get(name, KeyError)
            parent, leaf = self._parent_and_leaf(name)
            if parent is not None:
                self.saved_attrs[name] = getattr(parent, leaf, KeyError)
        for name, mod in self.mods.items():
            sys.modules[name] = mod
            parent, leaf = self._parent_and_leaf(name)
            if parent is not None:
                setattr(parent, leaf, mod)
        for name in self.drop:
            sys.modules[name] = None  # ввоз такого имени поднимает ImportError
            parent, leaf = self._parent_and_leaf(name)
            if parent is not None and hasattr(parent, leaf):
                delattr(parent, leaf)
        return self

    def __exit__(self, *exc):
        for name, old in self.saved.items():
            if old is KeyError:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old
        for name, old in self.saved_attrs.items():
            parent, leaf = self._parent_and_leaf(name)
            if parent is None:
                continue
            if old is KeyError:
                if hasattr(parent, leaf):
                    delattr(parent, leaf)
            else:
                setattr(parent, leaf, old)
        return False


def _run(scene_kwargs=None, **run_kwargs):
    kwargs = {"repo_root": TREE, "data_dir": DATA}
    kwargs.update(run_kwargs)
    with _Scene(**(scene_kwargs or {})):
        return ca.run_probe(PROBE_NAME, **kwargs)


class DeclarationMatchesTheLiteralsTest(unittest.TestCase):
    """Литералы батареи сверены с ОБЪЯВЛЕНИЕМ пробы, а не предположены."""

    def test_probe_is_registered(self):
        self.assertIn(PROBE_NAME, ca.PROBES)

    def test_probe_declares_both_trees_as_inputs(self):
        self.assertEqual(("repo_root", "data_dir"),
                         ca.probe_tree_inputs(PROBE_NAME))

    def test_probe_declares_itself_the_measure_of_the_s50_line(self):
        self.assertEqual([PROBE_NAME],
                         ca.probes_by_s50_criterion().get(S50_LINE))

    def test_subject_literals_match_the_probe_module(self):
        self.assertEqual(SUBJECT_KEY, ca.YIELD_GAP_SUBJECT_KEY)
        self.assertEqual(OWNER_WORDS, ca.YIELD_GAP_OWNER_WORDS)


class CriterionTextMatchesTheOwnerCardTest(unittest.TestCase):
    """Строка критерия взята из КАРТОЧКИ приказа, а не придумана батареей."""

    def test_the_line_is_in_the_owner_card(self):
        path = os.path.join(REPO_ROOT, CARD_REL)
        if not os.path.exists(path):  # pragma: no cover
            self.fail(f"карточки приказа нет в дереве: {path} — претензию сверить "
                      f"нечем, и это НЕ «сверено»")
        with open(path, encoding="utf-8") as fh:
            body = fh.read()
        self.assertIn(S50_LINE, body)


class ConjunctionTest(unittest.TestCase):
    """Сложение половин — конъюнкция, и обе стороны закреплены."""

    def test_both_halves_clean_is_satisfied(self):
        verdict, why = _run({"ovc": _ovc_stub(), "pkc": _pkc_stub()})
        self.assertEqual(ca.SATISFIED, verdict)
        self.assertIn("обе половины чисты", why)

    def test_shown_but_unintelligible_is_a_finding(self):
        verdict, why = _run({"ovc": _ovc_stub(),
                             "pkc": _pkc_stub(kind="lower_bound_of_declared",
                                              reason="уменьшаемое — нижняя граница")})
        self.assertEqual(ca.NOT_SATISFIED, verdict)
        self.assertIn("ПОНЯТНЫЙ", why)
        self.assertIn("lower_bound_of_declared", why)
        self.assertIn("уменьшаемое — нижняя граница", why)
        self.assertNotIn("ПОКАЗЫВАЕТ", why)

    def test_intelligible_but_not_shown_is_a_finding(self):
        books = {"balanced": {"subjects": [
            {"subject": SUBJECT_KEY, "delivery": "prose_only",
             "delivered_as": None, "recorded": True}]}}
        verdict, why = _run({"ovc": _ovc_stub(books=books), "pkc": _pkc_stub()})
        self.assertEqual(ca.NOT_SATISFIED, verdict)
        self.assertIn("ПОКАЗЫВАЕТ", why)
        self.assertIn("prose_only", why)
        self.assertNotIn("ПОНЯТНЫЙ", why)

    def test_delivered_field_nobody_reads_is_a_finding(self):
        verdict, why = _run({"ovc": _ovc_stub(not_read=("yield_gap_pp",)),
                             "pkc": _pkc_stub()})
        self.assertEqual(ca.NOT_SATISFIED, verdict)
        self.assertIn("ни одна поверхность", why)
        self.assertIn("yield_gap_pp", why)

    def test_unmeasured_member_beats_a_finding(self):
        """НЕ ИЗМЕРЕНО у одной половины НИКОГДА не выдаётся за находку другой."""
        verdict, why = _run({
            "ovc": _ovc_stub(measured=False, reason="журнал не прочитан"),
            "pkc": _pkc_stub(kind="absent", reason="числа нет вовсе")})
        self.assertEqual(ca.UNMEASURED, verdict)
        self.assertIn("журнал не прочитан", why)
        self.assertNotIn("absent", why)

    def test_unmeasured_kind_beats_a_finding_in_the_other_half(self):
        books = {"balanced": {"subjects": [
            {"subject": SUBJECT_KEY, "delivery": "absent",
             "delivered_as": None, "recorded": True}]}}
        verdict, why = _run({"ovc": _ovc_stub(books=books),
                             "pkc": _pkc_stub(kind=ca.UNMEASURED,
                                              reason="носитель не прочитан")})
        self.assertEqual(ca.UNMEASURED, verdict)
        self.assertIn("носитель не прочитан", why)


class EachUnmeasuredRoadNamesItsOwnCauseTest(unittest.TestCase):
    """Шестнадцать дорог к `unmeasured`, и каждая обязана назвать СВОЮ причину."""

    def _assert_road(self, scene, needle, forbidden=()):
        verdict, why = _run(scene)
        self.assertEqual(ca.UNMEASURED, verdict, why)
        self.assertIn(needle, why)
        for other in forbidden:
            self.assertNotIn(other, why)

    def test_ovc_not_importable(self):
        self._assert_road({"pkc": _pkc_stub(), "drop": (OVC_MODULE,)},
                          "прибор §49 не ввезён",
                          forbidden=("прибор §33 не ввезён",))

    def test_ovc_binding_does_not_hold(self):
        self._assert_road({"ovc": _ovc_stub(subjects=(
            ("current_apy", "book_apy_pp", "current APY", "number"),)),
            "pkc": _pkc_stub()}, "привязка не сходится")

    def test_ovc_binding_words_differ(self):
        self._assert_road({"ovc": _ovc_stub(subjects=(
            (SUBJECT_KEY, "gain_pp", "разрыв доходности", "number"),)),
            "pkc": _pkc_stub()}, "под словами владельца")

    def test_ovc_raises(self):
        self._assert_road({"ovc": _ovc_stub(raises=RuntimeError("дверь закрыта")),
                           "pkc": _pkc_stub()}, "прибор §49 упал")

    def test_ovc_returns_not_a_report(self):
        self._assert_road({"ovc": _ovc_stub(returns=["не отчёт"]),
                           "pkc": _pkc_stub()}, "вернул list, а не отчёт")

    def test_ovc_says_unmeasured(self):
        self._assert_road({"ovc": _ovc_stub(measured=False, reason="выдача не собрана"),
                           "pkc": _pkc_stub()}, "выдача не собрана")

    def test_no_books_at_all(self):
        self._assert_road({"ovc": _ovc_stub(books={}), "pkc": _pkc_stub()},
                          "не назвала ни одной книги")

    def test_surface_axis_not_measured(self):
        self._assert_road({"ovc": _ovc_stub(surface_measured=False,
                                            surface_reason="поверхностей нет в дереве"),
                           "pkc": _pkc_stub()}, "поверхностей нет в дереве")

    def test_subject_row_absent_from_a_book(self):
        books = {"balanced": {"subjects": [
            {"subject": "current_apy", "delivery": "field",
             "delivered_as": "current_apy_pp"}]}}
        self._assert_road({"ovc": _ovc_stub(books=books), "pkc": _pkc_stub()},
                          "строки предмета")

    def test_delivery_is_unmeasured(self):
        books = {"balanced": {"subjects": [
            {"subject": SUBJECT_KEY, "delivery": "unmeasured",
             "delivered_as": None, "reason": "книга не прочитана"}]}}
        self._assert_road({"ovc": _ovc_stub(books=books), "pkc": _pkc_stub()},
                          "книга не прочитана")

    def test_pkc_not_importable(self):
        self._assert_road({"ovc": _ovc_stub(), "drop": (PKC_MODULE,)},
                          "прибор §33 не ввезён",
                          forbidden=("прибор §49 не ввезён",))

    def test_pkc_emphasis_does_not_hold(self):
        self._assert_road({"ovc": _ovc_stub(),
                           "pkc": _pkc_stub(emphasis="Net Portfolio APY")},
                          "выделяет не")

    def test_pkc_raises(self):
        self._assert_road({"ovc": _ovc_stub(),
                           "pkc": _pkc_stub(raises=ValueError("носитель битый"))},
                          "прибор §33 упал")

    def test_pkc_returns_not_a_report(self):
        self._assert_road({"ovc": _ovc_stub(), "pkc": _pkc_stub(returns=7)},
                          "вернул int, а не отчёт")

    def test_pkc_row_absent(self):
        self._assert_road({"ovc": _ovc_stub(), "pkc": _pkc_stub(row_present=False)},
                          "строки KPI")

    def test_pkc_kind_unmeasured(self):
        self._assert_road({"ovc": _ovc_stub(),
                           "pkc": _pkc_stub(kind=ca.UNMEASURED,
                                            reason="род не измерен прибором")},
                          "род не измерен прибором")

    def test_produced_kinds_empty(self):
        self._assert_road({"ovc": _ovc_stub(), "pkc": _pkc_stub(produced_kinds=())},
                          "не объявил ни одного годного рода")


class ArgumentIsRefusedTest(unittest.TestCase):
    """Критерий назван ЦЕЛИКОМ, поэтому аргумент — отказ, а не сужение.

    Дыру нашла мутация M26 первого прогона приёмки (ADR-1144): аргумент не
    подавала НИ ОДНА сцена, поэтому снятие проверки «набор упавших имён не
    изменился». Проба, молча принявшая аргумент, судила бы о предмете, которого
    владелец в этом критерии не выделял.
    """

    def test_an_argument_is_refused_even_when_both_halves_are_clean(self):
        with _Scene(ovc=_ovc_stub(), pkc=_pkc_stub()):
            verdict, why = ca.run_probe(
                f"{PROBE_NAME}:conservative", repo_root=TREE, data_dir=DATA)
        self.assertEqual(ca.UNMEASURED, verdict, why)
        self.assertIn("не принимает аргумента", why)
        self.assertIn("conservative", why)
        self.assertNotIn("обе половины чисты", why)


class SubstringDoesNotPassTest(unittest.TestCase):
    """Проба не проходит ПОДСТРОКОЙ (ADR-333): род читается полем, не прозой."""

    def test_prose_mentioning_the_good_kind_does_not_pass(self):
        verdict, why = _run({"ovc": _ovc_stub(),
                             "pkc": _pkc_stub(
                                 kind="components_not_composed",
                                 reason="слагаемые есть, число никто не produced")})
        self.assertEqual(ca.NOT_SATISFIED, verdict)
        self.assertIn("components_not_composed", why)

    def test_prose_mentioning_field_delivery_does_not_pass(self):
        books = {"balanced": {"subjects": [
            {"subject": SUBJECT_KEY, "delivery": "absent",
             "delivered_as": None,
             "reason": "в прозе выдачи слово field встречается"}]}}
        verdict, why = _run({"ovc": _ovc_stub(books=books), "pkc": _pkc_stub()})
        self.assertEqual(ca.NOT_SATISFIED, verdict)
        self.assertIn("absent", why)


class DeclaredTreeReachesBothProbersTest(unittest.TestCase):
    """Объявление дерева есть ПОДПИСЬ: принятое обязано ДОЙТИ до обоих приборов."""

    def test_both_trees_and_one_moment_reach_both_probers(self):
        seen: list = []
        from datetime import datetime, timezone
        anchor = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        # `now` читатель `run_probe` НЕ пробрасывает (он знает только три дерева),
        # поэтому якорь подаётся ПРЯМО в пробу — иначе сцена закрепляла бы одну
        # сторону сравнения и спрашивала у стенных часов вторую (ADR-897).
        with _Scene(ovc=_ovc_stub(recorder=seen), pkc=_pkc_stub(recorder=seen)):
            verdict, _ = ca.PROBES[PROBE_NAME](None, now=anchor,
                                               repo_root=TREE, data_dir=DATA)
        self.assertEqual(ca.SATISFIED, verdict)
        ovc_call = [row for row in seen if row.get("prober") == "ovc"]
        pkc_call = [row for row in seen if row.get("prober") == "pkc"]
        pkc_now = [row for row in seen if row.get("prober") == "pkc_now"]
        self.assertEqual(1, len(ovc_call), seen)
        self.assertEqual(1, len(pkc_call), seen)
        self.assertEqual(1, len(pkc_now), seen)
        self.assertEqual(DATA, ovc_call[0]["data_dir"])
        self.assertEqual(TREE, ovc_call[0]["repo_root"])
        self.assertEqual(DATA, pkc_call[0]["data_dir"])
        self.assertEqual(TREE, pkc_call[0]["repo_root"])
        self.assertIs(anchor, ovc_call[0]["now"])
        self.assertIs(anchor, pkc_now[0]["now"])

    def test_no_declared_tree_falls_back_and_says_so(self):
        """Без объявления проба читает СВОЁ дерево и ПЕЧАТАЕТ выбор."""
        seen: list = []
        with _Scene(ovc=_ovc_stub(recorder=seen), pkc=_pkc_stub(recorder=seen)):
            verdict, why = ca.run_probe(PROBE_NAME)
        self.assertEqual(ca.SATISFIED, verdict)
        self.assertIn("дерево кода", why)
        self.assertIn("данные", why)
        self.assertEqual(os.path.join(ca.REPO_ROOT, "data"),
                         [r for r in seen if r.get("prober") == "ovc"][0]["data_dir"])


class SceneSurvivesANeighbourThatAlreadyImportedTheProbersTest(unittest.TestCase):
    """Сцена обязана работать и тогда, когда НАСТОЯЩИЕ приборы уже ввезены.

    Положительный контроль класса «сосед по процессу» через дверь ИМПОРТА
    (замер #1290, см. докстринг :class:`_Scene`): батарея одна давала 35 passed,
    а рядом с `test_card_acceptance.py` — 27 failed, потому что `from package
    import submodule` берёт АТРИБУТ пакета и подмену в `sys.modules` не читает.

    Этот тест ВОСПРОИЗВОДИТ соседа сам: он ввозит настоящие приборы (а значит
    выставляет атрибуты пакетов) и только ПОСЛЕ этого входит в сцену. Снимут
    вторую дверь у :class:`_Scene` — он покраснеет на ЛЮБОМ хосте и в любом
    порядке файлов, а не там, где не повезло с соседом.
    """

    def test_the_stub_still_wins_after_the_real_probers_are_imported(self):
        import importlib
        real_ovc = importlib.import_module(OVC_MODULE)
        real_pkc = importlib.import_module(PKC_MODULE)
        # Предпосылка сцены: атрибуты пакетов ВЫСТАВЛЕНЫ — иначе контроль
        # тавтологичен (он проверял бы то же, что и прогон в одиночку).
        import spa_core.monitoring as monitoring_pkg
        import spa_core.analytics as analytics_pkg
        self.assertIs(real_ovc, getattr(monitoring_pkg, "owner_visibility_census"))
        self.assertIs(real_pkc, getattr(analytics_pkg, "portfolio_kpi_census"))

        verdict, why = _run({"ovc": _ovc_stub(),
                             "pkc": _pkc_stub(kind="lower_bound_of_declared",
                                              reason="метка ТОЛЬКО заглушки")})
        self.assertEqual(ca.NOT_SATISFIED, verdict, why)
        self.assertIn("метка ТОЛЬКО заглушки", why)

        # И вернула сцена обе двери, а не одну.
        self.assertIs(real_ovc, sys.modules[OVC_MODULE])
        self.assertIs(real_pkc, sys.modules[PKC_MODULE])
        self.assertIs(real_ovc, getattr(monitoring_pkg, "owner_visibility_census"))
        self.assertIs(real_pkc, getattr(analytics_pkg, "portfolio_kpi_census"))


class StdoutIsSwallowedTest(unittest.TestCase):
    """Печать приборов не разъезжает окно сводки, и заглушка ДЕЙСТВИТЕЛЬНО печатает."""

    def test_the_stub_really_prints(self):
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        mod = _ovc_stub(prints=True)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            mod.run_census(DATA)
        self.assertTrue(out.getvalue(), "заглушка не печатает — сцена тавтологична")
        self.assertTrue(err.getvalue(), "заглушка не печатает в stderr")


class ProbeReadsTheRealProbersTest(unittest.TestCase):
    """Проба читает НАСТОЯЩИЕ приборы, а не только заглушки батареи."""

    def test_live_verdict_agrees_with_the_real_doors(self):
        from pathlib import Path
        data_dir = os.path.join(REPO_ROOT, "data")
        try:
            from spa_core.analytics import error_class_census as ecc
            from spa_core.analytics import portfolio_kpi_census as pkc
            from spa_core.monitoring import owner_visibility_census as ovc
        except BaseException as exc:  # pragma: no cover
            self.fail(f"живые приборы не ввезены: {exc} — сцена НЕ ИЗМЕРЕНА")
        from datetime import datetime, timezone
        anchor = datetime.now(timezone.utc)
        shown = ovc.run_census(Path(data_dir), now=anchor, repo_root=Path(REPO_ROOT))
        carriers = pkc.load_carriers(data_dir, REPO_ROOT)
        kpis = pkc.measure_kpis(carriers, ecc.load_slo(REPO_ROOT), anchor)
        verdict, why = ca.run_probe(PROBE_NAME, repo_root=REPO_ROOT,
                                    data_dir=data_dir)
        self.assertIn(verdict, (ca.SATISFIED, ca.NOT_SATISFIED, ca.UNMEASURED), why)
        if not shown.get("measured"):
            # ⚠️ В worktree и на CI `data/` — ЗАМОРОЖЕННЫЙ канон, журнала решений
            # там нет, поэтому живая сцена доходит ТОЛЬКО до этой ветки, и это
            # сказано вслух: ветку находки живьём закрывает прогон против
            # прод-каталога (ADR-1144, замер доставляющей сессии), а не эта
            # сцена. Чтобы сцена не была тавтологией, требуем ДОСЛОВНУЮ причину
            # настоящего прибора в выводе пробы: заглушка её выдумать не может.
            self.assertEqual(ca.UNMEASURED, verdict, why)
            self.assertIn(str(shown.get("reason")), why)
            return
        row = (kpis.get("kpis") or {}).get(pkc.OWNER_EMPHASIS) or {}
        kind = str(row.get("kind") or "")
        if kind and kind != ca.UNMEASURED and kind not in tuple(pkc.PRODUCED_KINDS):
            # Род числа у живого прибора вне годных ⇒ вердикт обязан быть находкой
            # либо НЕ ИЗМЕРЕНО по первой половине — но НИКОГДА `satisfied`.
            self.assertNotEqual(ca.SATISFIED, verdict, why)
            if (shown.get("surface_fields") or {}).get("measured"):
                self.assertEqual(ca.NOT_SATISFIED, verdict, why)
                self.assertIn(kind, why)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
