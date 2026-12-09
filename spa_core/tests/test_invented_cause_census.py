"""Контроль прибора ADR-1221 — «проба печатает ПРИЧИНУ, которой не мерила».

Каждая проверка здесь — РАЗЛИЧАЮЩАЯ сцена: она воспроизводит либо настоящую находку
цикла #1387, либо настоящий дефект МЕРКИ, найденный по ходу. Сцены одноразовые, живое
дерево не трогается; охват передаётся ВХОДОМ, поэтому ни одна сцена не зависит от того,
что сегодня лежит в `card_acceptance.py`.

Положительные контроли (без них мера — украшение):

* ветка, выбранная по доходимости и печатающая причину ЛИТЕРАЛОМ, обязана находиться;
* ветка, читающая причину у двери, обязана НЕ находиться (иначе прибор красит всё);
* ярлык пункта владельца `"Reason"` полем причины НЕ является — это дефект первой
  редакции мерки, из-за которого третий член класса числился КОНТРОЛЕМ;
* условие ВЕРХНЕГО уровня тела пробы обязано попадать в стек — первая редакция обхода
  спрашивала `isinstance` у ДЕТЕЙ узла и объявила «класс пуст» о 2022 ветках;
* сравнение по ИМЕНИ (`reach = row.get("report_reach")`, затем `if reach is False`)
  обязано опознаваться — иначе теряется известный контроль;
* корень охвата БЕЗ проб — ТРЕТИЙ исход, а не ноль находок;
* ослепление на калибровочной пробе — код 2, а не число.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

import invented_cause_census as icc  # noqa: E402


def _scene(body: str, *, name: str = "probe_scene.py") -> str:
    """Одноразовое дерево с ОДНИМ файлом поверхности."""
    root = tempfile.mkdtemp(prefix="icc_scene_")
    with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
        fh.write(textwrap.dedent(body))
    return root


#: Ветка-ЧЛЕН: решение по `report_reach is None`, причина — литерал плюс ЗНАЧЕНИЯ.
INVENTING = '''
    UNMEASURED = "unmeasured"
    NOT_SATISFIED = "not_satisfied"
    MIN_DIGITS = 3

    def _probe_invents(arg, *, data_dir=None):
        rows = _door(data_dir)
        unreached = {n: r.get("value") for n, r in rows.items()
                     if r.get("report_reach") is None}
        if unreached:
            return UNMEASURED, f"нет рендера с >={MIN_DIGITS} значащими цифрами: {unreached}"
        return NOT_SATISFIED, "что-то ещё"
'''

#: Ветка-КОНТРОЛЬ: то же решение, причина взята У ДВЕРИ.
DELEGATING = '''
    UNMEASURED = "unmeasured"
    NOT_SATISFIED = "not_satisfied"

    def _probe_delegates(arg, *, data_dir=None):
        rows = _door(data_dir)
        unreached = {n: r.get("reach_reason") for n, r in rows.items()
                     if r.get("report_reach") is None}
        if unreached:
            return UNMEASURED, f"причина у двери: {unreached}"
        return NOT_SATISFIED, "что-то ещё"
'''


class InventedCauseCensusTest(unittest.TestCase):

    # ───────────────────────── предмет находится ──────────────────────────

    def test_a_literal_cause_on_a_reach_gated_branch_is_found(self):
        """Настоящая находка #1387 в минимальной форме."""
        root = _scene(INVENTING)
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["outcome"], icc.CAUSE_NOT_READ, doc["reason"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 1, doc["counts"])
        self.assertEqual(doc["counts"][icc.CAUSE_FROM_THE_DOOR], 0, doc["counts"])
        self.assertEqual(icc.exit_code(doc), 1)

    def test_a_cause_taken_from_the_door_is_not_found(self):
        """Обратная половина: прибор, красящий ВСЁ, бесполезен."""
        root = _scene(DELEGATING)
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 0, doc["findings"])
        self.assertEqual(doc["counts"][icc.CAUSE_FROM_THE_DOOR], 1, doc["counts"])
        self.assertEqual(doc["outcome"], icc.CAUSE_FROM_THE_DOOR)
        self.assertEqual(icc.exit_code(doc), 0)

    def test_the_two_scenes_differ_only_in_where_the_cause_comes_from(self):
        """Обе сцены — ОДНА мера, ПРОТИВОПОЛОЖНЫЕ ответы. Без этой пары число находок
        не отличимо ни от «всё красим», ни от «ничего не видим»."""
        a = icc.verdict(_scene(INVENTING), ["probe_scene.py"])
        b = icc.verdict(_scene(DELEGATING), ["probe_scene.py"])
        self.assertNotEqual(a["outcome"], b["outcome"])
        self.assertEqual(a["branches"], b["branches"])

    # ─────────────────── дефекты МЕРКИ, найденные по ходу ──────────────────

    def test_an_owner_item_label_is_not_a_cause_field(self):
        """Дефект первой редакции: `re.IGNORECASE` принимал ярлык пункта `"Reason"`
        за поле причины, и третий член класса числился КОНТРОЛЕМ — ошибка в сторону
        «чисто»."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _probe_label_is_not_a_cause(arg, *, data_dir=None):
                item = (_door(data_dir) or {}).get("Reason")
                reach = item.get("report_reach")
                if reach is None:
                    return UNMEASURED, f"рендера нет: {item.get('kind')}"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 1, doc["rows"])
        self.assertEqual(doc["counts"][icc.CAUSE_FROM_THE_DOOR], 0, doc["controls"])

    def test_a_top_level_condition_reaches_the_stack(self):
        """Дефект первой редакции обхода: `isinstance` спрашивался у ДЕТЕЙ узла, и
        условие ВЕРХНЕГО уровня тела пробы в стек не попадало НИ РАЗУ — все 2429 веток
        вышли «решается не доходимостью», то есть мера отвечала «класс пуст» о
        поверхности, которой не видела."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _probe_top_level_if(arg, *, data_dir=None):
                flag = _door(data_dir).get("report_reach") is None
                if flag:
                    return UNMEASURED, "литеральная причина без двери"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 1, doc["rows"])

    def test_a_comparison_by_name_is_recognised(self):
        """Дефект первой редакции `_reach_gated`: левая часть сравнения читалась только
        литеральными ключами, поэтому `reach = row.get("report_reach")` + `if reach is
        False` числилось «решается не доходимостью» — и терялся ИЗВЕСТНЫЙ контроль."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _probe_compare_by_name(arg, *, data_dir=None):
                row = _door(data_dir)
                reach = row.get("report_reach")
                if reach is False:
                    return UNMEASURED, "литеральная причина без двери"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 1, doc["rows"])

    def test_the_cause_two_hops_away_is_resolved(self):
        """У §34 печатаемый перечень отстоит от сравнения с `None` на ДВА хопа
        (`unknown` ← `unreached` ← сравнение). Предел в один хоп скрыл бы ветку."""
        root = _scene('''
            NOT_SATISFIED = "not_satisfied"

            def _probe_two_hops(arg, *, data_dir=None):
                rows = _door(data_dir)
                unreached = {n: r.get("value") for n, r in rows.items()
                             if r.get("report_reach") is None}
                unknown = f"; доходимость НЕ ИЗМЕРЕНА у {sorted(unreached)}" if unreached else ""
                if unreached:
                    return NOT_SATISFIED, f"не исполнено{unknown}"
                return NOT_SATISFIED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"], bind_depth=6)
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 1, doc["rows"])
        shallow = icc.verdict(root, ["probe_scene.py"], bind_depth=0)
        self.assertEqual(shallow["counts"][icc.CAUSE_NOT_READ], 0,
                         "предел глубины обязан МЕНЯТЬ ответ — иначе он не вход, а украшение")

    # ──────── сцены, которых не хватило первому мутационному прогону ───────
    # Все четыре выживших мутации первого прогона оказались дырами СЦЕН, и это
    # ИЗМЕРЕНО дифференциально (прогон прибора по живой поверхности с мутацией и без):
    # `orelse`, «оператор» и «сравниваемое» дали 0 расхождений — живая поверхность их
    # форм просто не содержит, — а `local-imports` разошёлся на 386 строках, то есть
    # убийца был выбран неверно. Эквивалентностью это не является: мутацию видно, как
    # только сцена её форму предъявит, и предъявление дешевле ослабления предиката.

    def test_a_verdict_inside_else_keeps_its_condition(self):
        """Ветка `else` решается ТЕМ ЖЕ условием, и терять его нельзя: иначе проба,
        отдающая вердикт в `else`, выпадает из населения молча."""
        root = _scene('''
            UNMEASURED = "unmeasured"
            NOT_SATISFIED = "not_satisfied"

            def _probe_else_branch(arg, *, data_dir=None):
                row = _door(data_dir)
                if row.get("report_reach") is True:
                    return NOT_SATISFIED, "доходит"
                else:
                    return UNMEASURED, "литеральная причина без двери"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        # ОБЕ ветки решаются ОДНИМ условием, поэтому населения здесь ДВА, а не одно:
        # полярность для вопроса «зависит ли решение от доходимости» не важна. Снятие
        # условия у `orelse` оставляет одну.
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 2, doc["rows"])

    def test_a_door_brought_in_by_a_local_import_is_not_unmeasured(self):
        """Пробы ввозят свои приборы ЛОКАЛЬНО — ровно затем, чтобы «прибор не ввезён»
        был отдельным исходом. Считай мера такое имя неразрешённым — и 386 веток живой
        поверхности ушли бы в НЕ ИЗМЕРЕНО (замер дифференциала: 3 → 389), то есть мера
        замолчала бы о населении из-за формы, которая в проекте штатная."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _probe_import_from(arg, *, data_dir=None):
                from json import loads as _loads
                if _loads("{}").get("report_reach") is None:
                    return UNMEASURED, "литеральная причина без двери"
                return UNMEASURED, "прочее"

            def _probe_plain_import(arg, *, data_dir=None):
                import json as _j
                if _j.loads("{}").get("report_reach") is None:
                    return UNMEASURED, "литеральная причина без двери"
                return UNMEASURED, "прочее"

            def _probe_import_from_without_reach(arg, *, data_dir=None):
                from json import loads as _lf
                if _lf("{}").get("kind") == "absent":
                    return UNMEASURED, "про род, не про доходимость"
                return UNMEASURED, "прочее"

            def _probe_plain_import_without_reach(arg, *, data_dir=None):
                import json as _jj
                if _jj.loads("{}").get("kind") == "absent":
                    return UNMEASURED, "про род, не про доходимость"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        # ДВЕ формы ввоза, и обе штатные: пробы проекта пишут `from … import … as drc`
        # (`ast.ImportFrom`), а соседние модули — `import … as …` (`ast.Import`).
        # Первая редакция сцены знала ТОЛЬКО вторую, и мутация по ветке `ImportFrom`
        # её ПЕРЕЖИЛА: сцена, предъявляющая одну форму из двух, молчит о половине двери.
        #
        # И ВТОРОЙ урок той же мутации: при НАЙДЕННОЙ улике доходимости неразрешённое
        # имя исход НЕ МЕНЯЕТ — ворота `evidence is None` стоят раньше. Поэтому по
        # каждой форме ввоза здесь ДВЕ пробы: одна с уликой (ловит предмет), другая
        # БЕЗ неё (ловит третий исход). Расхождение на живой поверхности было ровно
        # таким: 386 веток шли `not_reach_gated` → `unmeasured`.
        self.assertEqual(doc["counts"][icc.UNMEASURED], 0, doc["rows"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 2, doc["rows"])
        self.assertEqual(doc["counts"][icc.NOT_REACH_GATED], 6, doc["rows"])

    def test_equality_against_none_is_reach_gated_too(self):
        """`== None` решает о доходимости ровно так же, как `is None`, и мерка, знавшая
        только тождество, ошибалась бы в сторону «чисто»."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _probe_eq_none(arg, *, data_dir=None):
                row = _door(data_dir)
                if row.get("report_reach") == None:   # noqa: E711 — предмет сцены
                    return UNMEASURED, "литеральная причина без двери"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 1, doc["rows"])

    def test_an_ordering_comparison_is_not_a_decision_about_reach(self):
        """Шире набора `is/is not/==/!=` брать нельзя: `>` по полю доходимости решения
        О НЕЙ не принимает, и счёт раздуло бы любой веткой, которая поле упоминает.
        Сцена нарочно противоестественна — её предмет не стиль кода, а ГРАНИЦА
        предиката: сними оператор из мерки, и эта ветка станет находкой."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _door(data_dir):
                return {}

            def _probe_ordering(arg, *, data_dir=None):
                row = _door(data_dir)
                if row.get("report_reach") > None:
                    return UNMEASURED, "литеральная причина без двери"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 0, doc["rows"])
        self.assertEqual(doc["counts"][icc.NOT_REACH_GATED], 2, doc["rows"])

    def test_identity_against_a_foreign_constant_is_not_reach_gated(self):
        """Сравниваемое обязано быть `None`/`True`/`False`: `is <своя строка>` есть
        вопрос о РОДЕ значения, а не о том, измерена ли доходимость."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _door(data_dir):
                return {}

            def _probe_sentinel(arg, *, data_dir=None):
                row = _door(data_dir)
                if row.get("report_reach") is "сторож":   # noqa: F632 — предмет сцены
                    return UNMEASURED, "литеральная причина без двери"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.CAUSE_NOT_READ], 0, doc["rows"])
        self.assertEqual(doc["counts"][icc.NOT_REACH_GATED], 2, doc["rows"])

    # ──────────────────────── третьи исходы (инв. #17) ─────────────────────

    def test_a_surface_without_probes_is_a_third_outcome(self):
        """Урок ADR-1219: корень без предмета и корень с предметом не имеют права
        давать ОДИН и тот же ноль."""
        root = _scene('''
            def helper():
                return 1
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["outcome"], icc.UNMEASURED, doc["reason"])
        self.assertEqual(icc.exit_code(doc), 2)
        self.assertIn("_probe_", doc["reason"])

    def test_a_missing_surface_is_named_not_silently_clean(self):
        root = _scene(INVENTING)
        doc = icc.verdict(root, ["нет-такого-пути.py"])
        self.assertEqual(doc["outcome"], icc.UNMEASURED, doc["reason"])
        self.assertEqual(icc.exit_code(doc), 2)
        self.assertTrue(doc["files_unmeasured"], doc)

    def test_an_unresolvable_name_blocks_not_in_population(self):
        """«Не входит в население» — утверждение, и при неразрешённом имени его сказать
        НЕЧЕМ: это `unmeasured` с НАЗВАННОЙ причиной, а не «чисто».

        Сцена различающая: имя `опора` не привязано НИ ОДНОЙ формой — ни присваиванием,
        ни параметром, ни импортом, ни модульным уровнем, — поэтому выражения за ним у
        меры нет, и «не входит в население» о такой ветке есть ответ, которого она не
        измеряла. Потеряй мера этот третий исход — ветка молча стала бы
        `not_reach_gated`, то есть «чисто»."""
        root = _scene('''
            UNMEASURED = "unmeasured"

            def _probe_opaque(arg, *, data_dir=None):
                if опора is None:
                    return UNMEASURED, "причина"
                return UNMEASURED, "прочее"
        ''')
        doc = icc.verdict(root, ["probe_scene.py"])
        self.assertEqual(doc["counts"][icc.UNMEASURED], 1, doc["rows"])
        self.assertEqual(doc["counts"][icc.NOT_REACH_GATED], 1, doc["rows"])
        row = next(r for r in doc["rows"] if r["outcome"] == icc.UNMEASURED)
        self.assertIn("опора", row["unresolved_names"], row)
        self.assertTrue(row["reason"], "третий исход обязан НАЗВАТЬ причину")

    # ───────────────────────────── калибровка ─────────────────────────────

    def test_blindness_on_a_calibration_probe_is_exit_two(self):
        """Ослепшая мера обязана ОТКАЗАТЬ, а не отдать число: её счёт был бы ответом о
        поверхности, которой она не видела."""
        root = _scene('''
            def _probe_nothing(arg, *, data_dir=None):
                return "unmeasured", "ничего не решается доходимостью"
        ''')
        saved = icc.KNOWN_IN_POPULATION
        try:
            icc.KNOWN_IN_POPULATION = (("probe_scene.py", "_probe_nothing"),)
            doc = icc.verdict(root, ["probe_scene.py"])
        finally:
            icc.KNOWN_IN_POPULATION = saved
        self.assertEqual(doc["outcome"], icc.UNMEASURED, doc["reason"])
        self.assertEqual(icc.exit_code(doc), 2)
        self.assertTrue(doc["calibration_blind"], doc)

    def test_the_calibration_survives_the_fix(self):
        """Калибровка объявлена через НАСЕЛЕНИЕ, а не через НАХОДКИ, и это несущее
        различие: первая редакция требовала у названных проб быть НАХОДКАМИ, и прибор
        выдал код 2 на СВОЕЙ ЖЕ починке (урок ADR-1219 (цикл #1384) о строке «НЕ ДОКЛАДЫВАЕТ»)."""
        root = _scene(DELEGATING)
        saved = icc.KNOWN_IN_POPULATION
        try:
            icc.KNOWN_IN_POPULATION = (("probe_scene.py", "_probe_delegates"),)
            doc = icc.verdict(root, ["probe_scene.py"])
        finally:
            icc.KNOWN_IN_POPULATION = saved
        self.assertEqual(doc["calibration_blind"], [], doc["reason"])
        self.assertNotEqual(doc["outcome"], icc.UNMEASURED, doc["reason"])

    # ─────────────────────── живое дерево: предмет ПУСТ ────────────────────

    def test_the_live_surface_has_no_subject_left(self):
        """ИЗМЕРЕННЫЙ ноль предмета на живом дереве. Единственная оставшаяся находка
        объявлена ВЕРХНЕЙ границей: у двери `portfolio_kpi_census.bound_word_reach`
        поля причины нет ВОВСЕ, и печатающая оттуда `carrier_outcome` проба отдаёт
        лучшее измеренное."""
        doc = icc.verdict(REPO_ROOT, list(icc.DEFAULT_SURFACES))
        self.assertEqual(doc["calibration_blind"], [], doc["reason"])
        names = sorted({r["probe"] for r in doc["findings"]})
        self.assertEqual(names, ["_probe_kpi_word_reach_evidence_is_named"],
                         f"предмет вырос либо мера ослепла: {doc['counts']} · {names}")
        self.assertGreaterEqual(doc["counts"][icc.CAUSE_FROM_THE_DOOR], 8, doc["counts"])

    def test_the_cli_prints_the_declared_surface_and_the_depth(self):
        """Выбор охвата и предел глубины ПЕЧАТАЮТСЯ: молча подставленный вход хуже
        ошибки — читатель не узнает, о чём ему ответили."""
        out = subprocess.run(
            [sys.executable, os.path.join(REPO_ROOT, "scripts", "invented_cause_census.py"),
             "--repo-root", REPO_ROOT],
            capture_output=True, text=True, timeout=600)
        self.assertIn("охват ОБЪЯВЛЕН входом", out.stdout, out.stderr[-2000:])
        self.assertIn("предел глубины привязок", out.stdout)
        self.assertIn("КАЛИБРОВКА", out.stdout)
        self.assertIn(1, (out.returncode,), f"код {out.returncode}: {out.stdout[-600:]}")


class FixedProbesTakeTheCauseFromTheDoorTest(unittest.TestCase):
    """Починка трёх проб — меряется ИСХОДОМ на НАСТОЯЩЕЙ двери, а не подстрокой в коде.

    Сцена подменяет ОДНУ дверь (`daily_report_census.run` / `owner_ui_census.run`) так,
    чтобы доходимость была НЕ ИЗМЕРЕНА с НАЗВАННОЙ причиной, и спрашивает: доехала ли
    эта причина до вердикта пробы.
    """

    def _row(self, **over):
        row = {"kind": "produced", "value": None, "report_reach": None,
               "reach_reason": "УЛИКА-ДВЕРИ-34", "number_kind": "expectation",
               "carrier": "поле записи"}
        row.update(over)
        return row

    def test_daily_report_probe_carries_the_doors_reason(self):
        from spa_core.analytics import daily_report_census as drc
        from spa_core.monitoring import card_acceptance as ca
        labels = list(drc.OWNER_ITEMS)
        rows = {n: self._row(report_reach=True, value=1234.5) for n in labels}
        rows[labels[-1]] = self._row()
        doc = {"carriers_read": {"records": True},
               "items": {"report_built": True, "items": rows, "produced": len(labels),
                         "reach_report": len(labels) - 1, "section_title_in_report": True,
                         "reach_report_names": labels[:-1]}}
        saved = drc.run
        try:
            drc.run = lambda **kw: doc
            verdict, why = ca.PROBES["daily_report_carries_every_cio_item"](
                None, data_dir=os.path.join(REPO_ROOT, "data"))
        finally:
            drc.run = saved
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("УЛИКА-ДВЕРИ-34", why,
                      "причина обязана приехать ОТ ДВЕРИ, а не быть напечатана литералом")
        self.assertNotIn("значащими цифрами", why,
                         "литеральная причина снята: три разных мира одной фразой НЕ "
                         "описываются (ADR-1221)")

    def test_owner_main_screen_probe_carries_the_doors_reason(self):
        from spa_core.analytics import owner_ui_census as ouc
        from spa_core.monitoring import card_acceptance as ca
        names = list(ouc.OWNER_OUTPUTS)
        def row(reach, reason):
            return {"kind": "produced", "value": None, "main_reach": reach,
                    "main_reach_evidence": {"reason": reason}}
        rows = {n: row(True, "доехало") for n in names}
        rows[names[-1]] = row(None, "УЛИКА-ДВЕРИ-36")
        doc = {"carriers_read": {"records": True},
               "surfaces": {"surfaces": {ouc.SURFACE_MAIN: {"measured": True, "total": 0,
                                                            "hits": {}, "classes_present": []}}},
               "outputs": {"main_screen_built": True, "outputs": rows,
                           "produced": len(names), "reach_main": len(names) - 1,
                           "reach_main_names": names[:-1]}}
        saved = ouc.run
        try:
            ouc.run = lambda **kw: doc
            verdict, why = ca.PROBES["owner_main_screen_is_owner_first"](
                None, data_dir=os.path.join(REPO_ROOT, "data"))
        finally:
            ouc.run = saved
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("УЛИКА-ДВЕРИ-36", why)
        self.assertNotIn("значащими цифрами", why)

    def test_the_reason_item_probe_carries_the_doors_reason(self):
        """Инъекция у ЭТОЙ пробы идёт ФАЙЛОМ, а не атрибутом модуля, и это измерено:
        проба ввозит дверь `spa_core/analytics/daily_report_census.py` из НАЗВАННОГО
        дерева через `spec_from_file_location`, то есть получает СВОЙ экземпляр модуля.
        Подмена `drc.run` у импортированной копии до него не доходит — сцена первой
        редакции так и молчала, а я прочитал её молчание как дефект кода. Поэтому
        одноразовое дерево несёт ЗАГЛУШКУ двери, которая переэкспортирует настоящие
        байты и подменяет РОВНО `run`."""
        from spa_core.monitoring import card_acceptance as ca
        root = tempfile.mkdtemp(prefix="icc_reason_tree_")
        pkg = os.path.join(root, "spa_core", "analytics")
        os.makedirs(pkg)
        for init in (os.path.join(root, "spa_core", "__init__.py"),
                     os.path.join(pkg, "__init__.py")):
            open(init, "w", encoding="utf-8").close()
        real = os.path.join(REPO_ROOT, "spa_core", "analytics", "daily_report_census.py")
        with open(os.path.join(pkg, "daily_report_census.py"), "w", encoding="utf-8") as fh:
            fh.write(textwrap.dedent(f'''
                import importlib.util as _ilu
                _spec = _ilu.spec_from_file_location("_icc_real_drc", {real!r})
                _real = _ilu.module_from_spec(_spec)
                _spec.loader.exec_module(_real)
                for _n in dir(_real):
                    if not _n.startswith("__"):
                        globals()[_n] = getattr(_real, _n)

                _DOC = {{"carriers_read": {{"records": True}},
                         "items": {{"report_built": True, "reach_report": 12,
                                    "items": {{"Reason": {{"kind": "produced",
                                                           "value": None,
                                                           "report_reach": None,
                                                           "reach_reason": "УЛИКА-ДВЕРИ-REASON"}}}}}}}}

                def run(*a, **kw):
                    return _DOC
            '''))
        verdict, why = ca.PROBES["owner_report_reason_reaches_the_owner"](
            None, repo_root=root, data_dir=os.path.join(REPO_ROOT, "data"))
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("УЛИКА-ДВЕРИ-REASON", why)
        self.assertNotIn("рендера нет", why,
                         "«рендера нет» было литеральной причиной: значения в записи "
                         "может не быть ВОВСЕ, и это ДРУГОЙ мир")

    def test_the_not_satisfied_branch_also_carries_the_doors_reason(self):
        """ВТОРОЙ сайт той же правки — фрагмент `unknown` внутри ветки `NOT_SATISFIED`.
        Починить один сайт и оставить второй — знакомая форма «половина починки»
        (урок ADR-1074): критерий ложен ИЗМЕРЕННО, но причина неизмеренной доходимости
        печатается РЯДОМ, и она обязана быть причиной ДВЕРИ."""
        from spa_core.analytics import daily_report_census as drc
        from spa_core.monitoring import card_acceptance as ca
        labels = list(drc.OWNER_ITEMS)
        rows = {n: self._row(report_reach=True, value=1234.5) for n in labels}
        rows[labels[0]] = self._row(kind="absent", report_reach=False, value=7.0)
        rows[labels[-1]] = self._row(reach_reason="УЛИКА-ДВЕРИ-ФРАГМЕНТ")
        doc = {"carriers_read": {"records": True},
               "items": {"report_built": True, "items": rows, "produced": len(labels) - 1,
                         "reach_report": len(labels) - 2, "section_title_in_report": True,
                         "reach_report_names": []}}
        saved = drc.run
        try:
            drc.run = lambda **kw: doc
            verdict, why = ca.PROBES["daily_report_carries_every_cio_item"](
                None, data_dir=os.path.join(REPO_ROOT, "data"))
        finally:
            drc.run = saved
        self.assertEqual(verdict, "not_satisfied", why)
        self.assertIn("УЛИКА-ДВЕРИ-ФРАГМЕНТ", why,
                      "второй сайт правки: причина у двери обязана доехать и в ложной "
                      "конъюнкции")
        self.assertNotIn("значащими цифрами", why)

    def test_an_absent_value_and_a_short_render_are_distinguishable(self):
        """Несущее различие ADR-1221: «значения НЕ СУЩЕСТВУЕТ» и «рендера нужной
        точности нет» — РАЗНЫЕ миры, и теперь у них РАЗНЫЕ причины в вердикте. Прежняя
        редакция печатала ОДНУ фразу на оба, и починить по ней было нечего."""
        from spa_core.analytics import daily_report_census as drc
        from spa_core.monitoring import card_acceptance as ca
        labels = list(drc.OWNER_ITEMS)

        def ask(reason: str) -> str:
            rows = {n: self._row(report_reach=True, value=1234.5) for n in labels}
            rows[labels[-1]] = self._row(reach_reason=reason)
            doc = {"carriers_read": {"records": True},
                   "items": {"report_built": True, "items": rows, "produced": len(labels),
                             "reach_report": len(labels) - 1,
                             "section_title_in_report": True, "reach_report_names": []}}
            saved = drc.run
            try:
                drc.run = lambda **kw: doc
                return ca.PROBES["daily_report_carries_every_cio_item"](
                    None, data_dir=os.path.join(REPO_ROOT, "data"))[1]
            finally:
                drc.run = saved

        absent = ask("последняя запись ленты значения не несёт")
        short = ask("рендера с ≥3 значащими цифрами нет — вердикт выносила НЕ точная ось")
        self.assertNotEqual(absent, short,
                            "два разных мира обязаны давать РАЗНЫЕ причины у вердикта")
        self.assertIn("значения не несёт", absent)
        self.assertIn("точная ось", short)


class AcceptanceProbeIsGreenWholeAndRedPerBrokenLinkTest(unittest.TestCase):
    """Контроль пробы `cause_of_unmeasured_reach_comes_from_the_door` в обе стороны.

    Правило `.claude/rules/acceptance.md` п. 3: проба регистрируется только с тестом,
    где она зелёная на ЦЕЛОМ контуре и красная на КАЖДОМ порванном звене — с названным
    звеном, — и где она НЕ проходит ПОДСТРОКОЙ (ADR-333).

    Сцены подменяют прибор ФАЙЛОМ в одноразовом дереве: проба ввозит его из НАЗВАННОГО
    дерева через `spec_from_file_location`, поэтому файл и есть единственная честная
    дверь инъекции (измерено этим же циклом на соседней пробе §34).
    """

    PROBE = "cause_of_unmeasured_reach_comes_from_the_door"

    def _tree(self, prober_src: str | None) -> str:
        root = tempfile.mkdtemp(prefix="icc_probe_tree_")
        os.makedirs(os.path.join(root, "scripts"))
        if prober_src is not None:
            with open(os.path.join(root, "scripts", "invented_cause_census.py"),
                      "w", encoding="utf-8") as fh:
                fh.write(textwrap.dedent(prober_src))
        return root

    def _stub(self, *, doc: str, doors: str = "") -> str:
        return f'''
            CAUSE_NOT_READ = "cause_not_read_from_the_door"
            CAUSE_FROM_THE_DOOR = "cause_from_the_door"
            NOT_REACH_GATED = "not_reach_gated"
            UNMEASURED = "unmeasured"
            DEFAULT_SURFACES = ("some/surface.py",)
            KNOWN_IN_POPULATION = (("some/surface.py", "_probe_x"),)

            def exit_code(doc):
                return 2 if doc.get("outcome") == UNMEASURED else (1 if doc.get("findings") else 0)

            def verdict(repo_root, surfaces, **kw):
                return {doc}
            {doors}
        '''

    def _ask(self, root: str):
        from spa_core.monitoring import card_acceptance as ca
        return ca.PROBES[self.PROBE](None, repo_root=root)

    _CLEAN = ('{"outcome": "cause_from_the_door", "probes_seen": 7, "branches": 100,'
              ' "counts": {"cause_from_the_door": 9, "cause_not_read_from_the_door": 0,'
              ' "not_reach_gated": 91, "unmeasured": 0},'
              ' "findings": [], "controls": [{"probe": "_probe_x", "line": 1}],'
              ' "calibration_in_scope": [["some/surface.py", "_probe_x"]],'
              ' "calibration_blind": [], "surfaces_declared": ["some/surface.py"],'
              ' "reason": "ok"}')

    def test_the_whole_contour_is_green(self):
        verdict, why = self._ask(self._tree(self._stub(doc=self._CLEAN)))
        self.assertEqual(verdict, "satisfied", why)

    def test_the_live_tree_is_green(self):
        """Та же проба на НАСТОЯЩЕМ приборе и настоящем дереве — иначе зелень сцен
        говорила бы только о сценах."""
        verdict, why = self._ask(REPO_ROOT)
        self.assertEqual(verdict, "satisfied", why)
        self.assertIn("предмет ПУСТ", why)

    # ───────────────────── каждое порванное звено — красное ────────────────

    def test_broken_link_an_argument_is_refused(self):
        """Критерий назван ЦЕЛИКОМ: пофайловой формы у класса нет, и проба, молча
        принявшая аргумент, отвечала бы не о том предмете, о котором её спросили."""
        verdict, why = __import__(
            "spa_core.monitoring.card_acceptance", fromlist=["PROBES"]
        ).PROBES[self.PROBE]("какой-то-файл.py", repo_root=REPO_ROOT)
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("не принимает аргумента", why)

    def test_broken_link_prober_absent(self):
        verdict, why = self._ask(self._tree(None))
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("invented_cause_census.py", why)

    def test_broken_link_prober_lacks_the_verdict_door(self):
        src = self._stub(doc=self._CLEAN).replace("def verdict(", "def NOT_verdict(")
        verdict, why = self._ask(self._tree(src))
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("`verdict`", why)

    def test_broken_link_prober_does_not_import(self):
        verdict, why = self._ask(self._tree("def broken(:\n    pass\n"))
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("не импортируется", why)

    def test_broken_link_subject_is_not_empty(self):
        doc = self._CLEAN.replace('"findings": []',
                                  '"findings": [{"probe": "_probe_somebody_invents", "line": 7}]')
        verdict, why = self._ask(self._tree(self._stub(doc=doc)))
        self.assertEqual(verdict, "not_satisfied", why)
        self.assertIn("_probe_somebody_invents", why)

    def test_broken_link_measure_is_blind_on_calibration(self):
        doc = self._CLEAN.replace('"calibration_blind": []',
                                  '"calibration_blind": [["some/surface.py", "_probe_x"]]')
        verdict, why = self._ask(self._tree(self._stub(doc=doc)))
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("ОСЛЕПЛА", why)

    def test_broken_link_no_control_in_the_other_direction(self):
        doc = self._CLEAN.replace('"controls": [{"probe": "_probe_x", "line": 1}]',
                                  '"controls": []')
        verdict, why = self._ask(self._tree(self._stub(doc=doc)))
        self.assertEqual(verdict, "not_satisfied", why)
        self.assertIn("КОНТРОЛЯ", why)

    def test_broken_link_surface_has_no_probes(self):
        doc = self._CLEAN.replace('"probes_seen": 7', '"probes_seen": 0')
        verdict, why = self._ask(self._tree(self._stub(doc=doc)))
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("ни одной пробы", why)

    def test_broken_link_verdict_raises(self):
        src = self._stub(doc=self._CLEAN).replace(
            f"                return {self._CLEAN}", "                raise RuntimeError('дверь упала')")
        verdict, why = self._ask(self._tree(src))
        self.assertEqual(verdict, "unmeasured", why)
        self.assertIn("замер класса не снят", why)

    # ──────────────────────── не проходит ПОДСТРОКОЙ ───────────────────────

    def test_the_probe_does_not_pass_by_substring(self):
        """Прибор, в котором нужные слова лежат в КОММЕНТАРИИ и докстринге, а вердикт
        говорит обратное, зелени не даёт (ADR-333)."""
        doc = self._CLEAN.replace('"findings": []',
                                  '"findings": [{"probe": "_probe_pretender", "line": 1}]')
        src = self._stub(doc=doc) + '''
            # предмет ПУСТ · причину у мерящей двери читают все ветки · ослепления нет
            _PROSE = """предмет ПУСТ, причина У ДВЕРИ, калибровка цела, находок 0"""
        '''
        verdict, why = self._ask(self._tree(src))
        self.assertEqual(verdict, "not_satisfied", why)
        self.assertIn("_probe_pretender", why)

    def test_the_allowed_upper_bound_is_closed(self):
        """Перечень верхней границы ЗАМКНУТ: вторая ветка рядом красит пробу, а не
        дописывается в перечень (инв. #16)."""
        doc = self._CLEAN.replace(
            '"findings": []',
            '"findings": [{"probe": "_probe_kpi_word_reach_evidence_is_named", "line": 1},'
            ' {"probe": "_probe_newcomer", "line": 2}]')
        verdict, why = self._ask(self._tree(self._stub(doc=doc)))
        self.assertEqual(verdict, "not_satisfied", why)
        self.assertIn("_probe_newcomer", why)
        self.assertNotIn("_probe_kpi_word_reach_evidence_is_named", why.split("объявленная")[0],
                         "объявленная граница не должна называться НАХОДКОЙ")


if __name__ == "__main__":
    unittest.main()
