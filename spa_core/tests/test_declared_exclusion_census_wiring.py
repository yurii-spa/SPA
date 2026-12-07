"""Проводка переписи «исключение объявлено СЛОВОМ, а не замером»: у прибора есть
ЗОВ, зов называет дерево ШАГА, ответ ПЕЧАТАЕТСЯ, а вердикт считает ОДНА дверь.

Заказ **G1168 п. 6** приказа владельца «Portfolio CIO», решение — ADR-1210.
Карточка — `inbox-sirota-hrapovika-perepis-prichina-obyavl`, проба
`declared_exclusion_census_reaches_a_live_reader`.

## Почему проверок несколько, а не одна

Проводка рвётся в ПЯТИ местах, и каждое молчит по-своему:

| Звено | Как молчит, если порвано |
|---|---|
| ввоз ОБЕИХ дверей у шага 0-офис | своя копия замера или печати разошлась бы с прибором молча |
| зов двери замера | прибор не зовут вовсе: ответа нет ни у кого, и храповик снова числит его сиротой |
| ЗНАЧЕНИЕ дерева в зове | дерево, не происходящее от `args.root`, отвечает о ДРУГОМ носителе (класс ADR-1081/559) |
| зов двери ПЕЧАТИ | замер сделан, ответа не напечатал никто — чтение ВХОЛОСТУЮ |
| храповик больше не числит сиротой | имя дописали в базу (инв. #16) — ложное усиление вместо проводки |

Плюс шестое, у САМОГО прибора: правило кода жило в ДВУХ копиях (`render` и
json-ветка `main`), и расходятся такие копии МОЛЧА.

## Сцена различает ЗВЕНО от своей неполноты, и это ЗАМЕР, а не аккуратность

Одноразовая сцена двухфайловая: полный замер стои́т ~48 с, а на неполном дереве
прибор ЧЕСТНО отвечает «контроль известных членов не сошёлся» ⇒ `unmeasured`.
Поэтому проба спрашивает ВСЮ проводку (звенья 1–5) ДО замера дерева, и сцена
даёт **три различимых исхода**:

* сцена БЕЗ правок ⇒ `unmeasured` (замер дошёл до конца проводки и ответил о
  ДЕРЕВЕ сцены);
* сцена с ПОРВАННЫМ звеном ⇒ `not_satisfied` с названным звеном;
* живое дерево ⇒ `satisfied`.

Два последних отличаются от первого, то есть красное про звено НЕЛЬЗЯ спутать с
неполнотой сцены — ровно та дыра, которую выжившие мутации нашли у #1202 и
#1217 (сцена, не РАЗЛИЧАЮЩАЯ половин, пропускает мутацию молча).

Живое `data/` не читается ни одной проверкой. Литеральных дат нет вовсе.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import ast
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from spa_core.monitoring import card_acceptance as ca

REPO = Path(__file__).resolve().parents[2]
OFFICE_REL = "scripts/consume_office_reports.py"
CENSUS_REL = "scripts/declared_exclusion_remeasure_census.py"
BASELINE_REL = "spa_core/tests/unwired_scripts_baseline.json"
STEM = "declared_exclusion_remeasure_census"
PROBE = "declared_exclusion_census_reaches_a_live_reader"
MODULE = "scripts.declared_exclusion_remeasure_census"

#: Якорь зова у читателя. Форма сверяется ЕДИНСТВЕННЫМ вхождением (`count == 1`):
#: мутация, ушедшая в чужое место, читалась бы как «выжила» (урок #1370 п. 12).
CALL_ANCHOR = "_dex_lines = _dex_report(*_dex_census(_dex_root), _dex_root)"
TREE_ANCHOR = "_dex_root = pathlib.Path(args.root).resolve()"
IMPORT_ANCHOR = "                report as _dex_report,\n"


def _office_text() -> str:
    return (REPO / OFFICE_REL).read_text(encoding="utf-8")


def _census_text() -> str:
    return (REPO / CENSUS_REL).read_text(encoding="utf-8")


def _scene(tmp: str, *, office: str | None = None, census: str | None = None,
           baseline: dict | None = None, with_census: bool = True) -> str:
    """Одноразовое дерево: ровно то, что спрашивает проба, и ничего больше.

    Каталоги создаются ПУСТЫМИ намеренно: предмет сцены — исходники читателя и
    прибора, а не содержимое дерева. Полная копия стоила бы ~48 с на каждое
    звено и отвечала бы на тот же вопрос.
    """
    root = os.path.join(tmp, "scene")
    for rel in ("scripts", "spa_core/tests", "data", "nimbalyst-local/tracker"):
        os.makedirs(os.path.join(root, rel), exist_ok=True)
    if with_census:
        Path(root, CENSUS_REL).write_text(
            _census_text() if census is None else census, encoding="utf-8")
    Path(root, OFFICE_REL).write_text(
        _office_text() if office is None else office, encoding="utf-8")
    doc = baseline if baseline is not None else json.loads(
        (REPO / BASELINE_REL).read_text(encoding="utf-8"))
    Path(root, BASELINE_REL).write_text(json.dumps(doc, ensure_ascii=False),
                                        encoding="utf-8")
    return root


def _run(root: str) -> tuple[str, str]:
    """Настоящая проба на сцене. `sys.path` возвращается: прибор сцены может
    вставить своё дерево первым, и утечка сделала бы вердикт СОСЕДА зависимым
    от порядка тестов (§ «СОСЕД ПО ПРОЦЕССУ» правила доставки)."""
    saved = list(sys.path)
    try:
        return ca.PROBES[PROBE](None, repo_root=root)
    finally:
        sys.path[:] = saved


class TheWholeContourIsSatisfied(unittest.TestCase):

    def test_the_probe_is_registered(self):
        self.assertIn(PROBE, ca.PROBES)

    def test_the_live_tree_satisfies_the_criterion(self):
        verdict, detail = _run(str(REPO))
        self.assertEqual(verdict, ca.SATISFIED, detail)
        self.assertIn("args.root", detail)
        self.assertIn("ЕДИНСТВЕННАЯ дверь `verdict`", detail)

    def test_the_satisfied_numbers_come_from_a_REAL_measurement(self):
        """Числа в ответе пробы обязаны быть снятыми, а не выдуманными.

        Мутация «не возвращать подменённые двери часового» ПЕРЕЖИЛА первую
        редакцию батареи: та сверяла, что у отдельно загруженного экземпляра
        модуля двери целы, — утверждение о ДРУГОМ объекте. А настоящий вред
        мутации иной: последний, настоящий замер пошёл бы через ФАЛЬШИВУЮ
        дверь часового, и проба объявила бы `satisfied` с нулями.

        Поэтому мерка — ПО ЗНАЧЕНИЮ: носителей в поверхности живого дерева не
        может быть нулём, и порог здесь `> 0`, а не литерал 51 (тот дрейфует
        от каждой новой базы и красил бы тест на ВЕРНОМ состоянии).
        """
        import re
        verdict, detail = _run(str(REPO))
        self.assertEqual(verdict, ca.SATISFIED, detail)
        found = re.search(r"носителей в поверхности (\d+)", detail)
        self.assertIsNotNone(found, detail)
        assert found is not None
        self.assertGreater(int(found.group(1)), 0, detail)

    def test_an_untouched_scene_is_unmeasured_not_red(self):
        """Сцена БЕЗ правок обязана дать ИМЕННО `unmeasured`.

        Это несущая половина всей батареи: если бы сцена без правок давала
        `not_satisfied`, красное у соседних сцен говорило бы о неполноте
        сцены, а не о порванном звене, и любая мутация звена выжила бы
        незамеченной.
        """
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp))
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("ответ о дереве", detail)

    def test_the_probe_refuses_an_argument(self):
        """Критерий назван ЦЕЛИКОМ: аргумента у пробы нет, и выдуманный
        аргумент обязан дать третий исход, а не молча проигнорироваться."""
        verdict, detail = ca.PROBES[PROBE]("что-то", repo_root=str(REPO))
        self.assertEqual(verdict, ca.UNMEASURED, detail)


class EachLinkBrokenAloneIsNamed(unittest.TestCase):

    def test_removing_the_measure_call_is_not_satisfied(self):
        """Звено 2: зова замера нет — прибор снова никому не отвечает."""
        text = _office_text()
        self.assertEqual(text.count(CALL_ANCHOR), 1)
        text = text.replace(CALL_ANCHOR,
                            "_dex_lines = _dex_report(*_NO_CALL(_dex_root), _dex_root)")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("зовов двери замера", detail)

    def test_removing_the_print_call_is_not_satisfied(self):
        """Звено 4: замер сделан, печатать ответ некому — чтение ВХОЛОСТУЮ.

        Отличается от звена 2 намеренно: там нет ЗАМЕРА, здесь нет ОТВЕТА, и
        чинятся они разным. Мерка, считавшая только зовы замера, эту половину
        пропустила бы.
        """
        text = _office_text()
        self.assertEqual(text.count(CALL_ANCHOR), 1)
        text = text.replace(CALL_ANCHOR,
                            "_dex_lines = [str(_dex_census(_dex_root))]")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("ВХОЛОСТУЮ", detail)

    def test_losing_the_print_door_import_is_not_satisfied(self):
        """Звено 1: дверь ПЕЧАТИ не ввезена — формат разойдётся молча."""
        text = _office_text()
        self.assertEqual(text.count(IMPORT_ANCHOR), 1)
        text = text.replace(IMPORT_ANCHOR, "")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("обе двери", detail)

    def test_a_second_import_of_the_prober_is_not_satisfied(self):
        """Два ввоза — два места разойтись молча."""
        text = _office_text().replace(
            "def main(",
            f"from {MODULE} import census, report  # второй ввоз\n\n\ndef main(", 1)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("РОВНО ОДИН", detail)

    def test_a_tree_not_descended_from_the_step_root_is_not_satisfied(self):
        """Звено 3: имя дерева НАЗВАНО, а ЗНАЧЕНИЕ его — чужое.

        `census(root)` принимает дерево ОБЯЗАТЕЛЬНЫМ аргументом, поэтому «имя
        названо» зелено ПО ПОСТРОЕНИЮ и мерой не является. Единственное, что
        различает носителей, — ЗНАЧЕНИЕ: `receipt_root` есть родитель `data/`,
        и базы со сторожами в нём могут быть не те, которыми исполнен шаг.
        """
        text = _office_text()
        self.assertEqual(text.count(TREE_ANCHOR), 1)
        text = text.replace(TREE_ANCHOR,
                            "_dex_root = pathlib.Path(receipt_root).resolve()")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("args.root", detail)

    def test_a_literal_tree_is_not_satisfied(self):
        """То же звено с другой стороны: литерал дерева не происходит ни от чего."""
        text = _office_text()
        self.assertEqual(text.count(TREE_ANCHOR), 1)
        text = text.replace(TREE_ANCHOR, '_dex_root = pathlib.Path("/tmp").resolve()')
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("args.root", detail)

    def test_writing_the_name_into_the_ratchet_baseline_is_not_satisfied(self):
        """Звено 5: инв. #16 — база гасит сторожа, а не чинит предмет."""
        doc = json.loads((REPO / BASELINE_REL).read_text(encoding="utf-8"))
        doc["scripts"] = sorted(set(doc.get("scripts", ())) | {STEM})
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, baseline=doc))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("инв. #16", detail)


class TheProberOwnVerdictDoorIsSingle(unittest.TestCase):

    def test_render_without_the_verdict_door_is_not_satisfied(self):
        """Шестое звено: `render` снова несёт СВОЮ копию правила кода.

        Именно эта форма и была на `origin/main`: правило `1 if (subject or
        unmeasured) else 0` стояло в `render()` И в json-ветке `main()`, и у
        второй копии не было ни одного читателя, кроме `--json`.
        """
        text = _census_text()
        anchor = "    code, _reason = verdict(verdicts, unmeasured, roads)"
        self.assertEqual(text.count(anchor), 1)
        text = text.replace(anchor,
                            "    code = 1 if (subject or unmeasured) else 0")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, census=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("СВОЮ копию правила", detail)

    def test_the_json_path_without_the_verdict_door_is_not_satisfied(self):
        """Та же форма у ВТОРОГО пути: json-ветка обязана спрашивать ту же дверь."""
        text = _census_text()
        anchor = "        code, reason = verdict(verdicts, unmeasured, roads)"
        self.assertEqual(text.count(anchor), 1)
        text = text.replace(
            anchor,
            '        code, reason = (1 if (unmeasured) else 0), "своя копия"')
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, census=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("СВОЮ копию правила", detail)

    def test_the_early_branch_of_render_is_also_judged(self):
        """В `render` путей кода ДВА, и мутация РАННЕГО обязана краснеть.

        Ранняя ветка («контроль известных членов не сошёлся») до ADR-1210 несла
        литерал `2`. Сцена, проверяющая только ЗДОРОВЫЙ вход, эту мутацию
        пережила бы: ветка не исполнялась бы НИ РАЗУ — дословно урок G1168 п. 4.
        """
        text = _census_text()
        anchor = ("        return \"\\n\".join(lines), "
                  "verdict(verdicts, unmeasured, roads)[0]")
        self.assertEqual(text.count(anchor), 1)
        text = text.replace(anchor, '        return "\\n".join(lines), 2')
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, census=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("СВОЮ копию правила", detail)

    def test_two_print_calls_are_not_satisfied(self):
        """Два зова ПЕЧАТИ — два места разойтись печатью об одном замере."""
        text = _office_text()
        self.assertEqual(text.count(CALL_ANCHOR), 1)
        text = text.replace(
            CALL_ANCHOR,
            CALL_ANCHOR + "\n            _dex_report([], [], {}, _dex_root)")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office=text))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("зовов двери ПЕЧАТИ", detail)

    def test_two_verdict_doors_are_unmeasured(self):
        """Двух дверей вердикта быть не может: мерить нечем ⇒ третий исход."""
        text = _census_text() + "\n\ndef verdict(a, b, c):\n    return 0, 'вторая'\n"
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, census=text))
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("РОВНО ОДНО", detail)

    def test_the_three_doors_agree_on_one_tree(self):
        """ТРИ читателя одного замера обязаны дать ОДНО число.

        Проверка по ЗНАЧЕНИЮ, а не по форме: у первой редакции ADR-1210 проба
        печатала вилку `0…10`, а отчёт того же прибора — `0…11`, потому что
        сумму считали в двух местах. Сцена здесь не нужна — спрашивается
        арифметика двери на выдуманных вердиктах, живое дерево не читается.
        """
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_dex_for_arith", str(REPO / CENSUS_REL))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        # (а) арифметика двери — против чисел, посчитанных РУКАМИ: предмет 1,
        #     сверху прибавляются сирота, «ответ о другом наборе» и одно
        #     неразобранное; `remeasured` в вилку не входит ни одним краем.
        made = [mod.Verdict("a", "json", "subject", 1, "-"),
                mod.Verdict("b", "json", "nameless_no_reader", 1, "-"),
                mod.Verdict("c", "json", "value_read_elsewhere", 1, "-"),
                mod.Verdict("d", "json", "remeasured", 1, "-")]
        self.assertEqual(mod.subject_fork(made, ["не разобрано"]), (1, 4))

        # (б) ПЕЧАТЬ обязана нести ответ ТОЙ ЖЕ двери. Вход здоровый: с
        #     выдуманными вердиктами контроль известных членов честно не
        #     сходится, отчёт уходит в ветку «НЕ ИЗМЕРЕНО» и строки вилки не
        #     печатает вовсе — сцена мерила бы собственную неполноту.
        healthy = [mod.Verdict(k, "json", b, 1, "-")
                   for k, b in mod.KNOWN_MEMBERS.items()] + made
        roads = dict(mod.KNOWN_VALUE_ROAD)
        low, high = mod.subject_fork(healthy, ["не разобрано"])
        lines = mod.report(healthy, ["не разобрано"], roads, REPO)
        self.assertTrue(any(f"{low} … {high}" in ln for ln in lines),
                        "\n".join(lines))


class TheVerdictDoorKeepsThreeOutcomesApart(unittest.TestCase):
    """Правило кода — у двери, и у него ТРИ исхода, не два (инв. #17).

    Проверяется ПРЯМО на двери, без дерева и без сцены: это чистая функция, и
    её контроль обязан быть короче любой проводки.
    """

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_dex_for_verdict", str(REPO / CENSUS_REL))
        assert spec and spec.loader
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)
        cls.healthy = [cls.mod.Verdict(k, "json", b, 1, "-")
                       for k, b in cls.mod.KNOWN_MEMBERS.items()]
        cls.roads = dict(cls.mod.KNOWN_VALUE_ROAD)

    def test_a_clean_tree_is_a_measured_zero(self):
        code, reason = self.mod.verdict(self.healthy, [], self.roads)
        self.assertEqual(code, 0, reason)
        self.assertIn("ИЗМЕРЕННЫЙ ноль", reason)

    def test_subject_alone_is_a_finding(self):
        rows = self.healthy + [self.mod.Verdict("x", "json", "subject", 1, "-")]
        code, reason = self.mod.verdict(rows, [], self.roads)
        self.assertEqual(code, 1, reason)

    def test_unparsed_alone_is_also_a_finding(self):
        """Второе слагаемое кода 1 — своё, и его снятие обязано краснеть.

        Без этой проверки мутация «считать только предмет» выжила бы: сегодня
        предмет ПУСТ, и код 1 держится РОВНО на неразобранном.
        """
        code, reason = self.mod.verdict(self.healthy, ["не разобрано"], self.roads)
        self.assertEqual(code, 1, reason)
        self.assertIn("НЕ РАЗОБРАНО 1", reason)

    def test_a_broken_control_outranks_both(self):
        """Сломанный контроль известных членов — код 2, и он ПЕРВЫЙ.

        «Предмет 0» при сломанной мерке был бы ответом о МЕРКЕ, а не о мире
        (урок ADR-1074), поэтому ветка стои́т до обоих слагаемых.
        """
        code, reason = self.mod.verdict([], ["не разобрано"], {})
        self.assertEqual(code, 2, reason)
        self.assertIn("ИЗВЕСТНЫХ ЧЛЕНОВ", reason)

    def test_the_report_names_the_tree_it_answered_about(self):
        """«ВЫБОР ПЕЧАТАЕТСЯ» — утверждение, и у него обязан быть контроль.

        Мутация «не печатать дерево» ПЕРЕЖИЛА первую редакцию батареи: ни одна
        проверка не читала строк самого отчёта, а проба судит свой ТЕКСТ, не
        его. Молча подставленный корень хуже ошибки — читатель не узнаёт, о
        чьих базах ему ответили (§ поправка #1031 правила доставки).
        """
        lines = self.mod.report(self.healthy, [], self.roads, REPO)
        named = [ln for ln in lines if str(REPO) in ln]
        self.assertEqual(len(named), 1, "\n".join(lines))
        self.assertIn("ВЫБОР НАПЕЧАТАН", named[0])

    def test_the_report_prints_no_numbers_when_the_control_is_broken(self):
        """Печать обязана МОЛЧАТЬ о числах при коде 2.

        Иначе «предмет 0» уехало бы к читателю рядом с признанием, что мерка
        сломана, — и читатель взял бы первое.
        """
        lines = self.mod.report([], ["не разобрано"], {}, REPO)
        joined = "\n".join(lines)
        self.assertIn("НЕ ИЗМЕРЕНО", joined)
        self.assertNotIn("носителей в поверхности", joined)
        self.assertNotIn("ВИЛКА населения предмета", joined)

    def test_the_real_doors_survive_a_probe_run(self):
        """Подмена часового не вправе пережить сцену (§ «СОСЕД ПО ПРОЦЕССУ»).

        Проба подменяет `census` и `verdict`, чтобы спросить делегирование. Если
        возврат когда-нибудь потеряется, вердикт СОСЕДА станет зависеть от
        порядка тестов — и молча.
        """
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_dex_after_probe", str(REPO / CENSUS_REL))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        before = (mod.census, mod.verdict)
        with tempfile.TemporaryDirectory() as tmp:
            _run(_scene(tmp))
        self.assertEqual((mod.census, mod.verdict), before)
        _, reason = mod.verdict(self.healthy, [], self.roads)
        self.assertIn("ИЗМЕРЕННЫЙ ноль", reason)


class TheProberIsPresentOrItIsUnmeasured(unittest.TestCase):

    def test_a_missing_prober_is_unmeasured_not_a_finding(self):
        """Прибора нет ⇒ НЕ ИЗМЕРЕНО, а не «проводки нет» (инв. #17)."""
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, with_census=False))
        self.assertEqual(verdict, ca.UNMEASURED, detail)

    def test_a_prober_without_the_print_door_is_unmeasured(self):
        """У прибора нет двери `report` ⇒ мерить проводку нечем.

        Это НЕ то же, что «ввоз двери снят у читателя»: там прибор цел и
        виноват читатель, здесь мерить нечем вовсе.
        """
        text = _census_text().replace("def report(", "def _report_renamed(", 1)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, census=text))
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("нет двери 'report'", detail)

    def test_a_prober_without_the_fork_door_is_unmeasured(self):
        """Та же мерка у двери ВИЛКИ: без неё число пришлось бы считать пробе."""
        text = _census_text().replace("def subject_fork(", "def _fork_renamed(", 1)
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, census=text))
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        # Названо обязано быть ИМЕННО требование двери. Мутация «снять
        # `subject_fork` из перечня дверей» пережила первую редакцию: без двери
        # падал `render` внутри часового, и `NameError` приносил то же слово
        # `subject_fork` в сообщение — тот же вердикт, ДРУГАЯ причина, и мерка
        # по подстроке имени их не различала.
        self.assertIn("нет двери 'subject_fork'", detail)

    def test_an_unparseable_prober_is_unmeasured(self):
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, census="def (\n"))
        self.assertEqual(verdict, ca.UNMEASURED, detail)

    def test_an_unparseable_reader_is_unmeasured(self):
        with tempfile.TemporaryDirectory() as tmp:
            verdict, detail = _run(_scene(tmp, office="def (\n"))
        self.assertEqual(verdict, ca.UNMEASURED, detail)


class ThePriceOfTheSegmentIsVisible(unittest.TestCase):
    """Цена сегмента обязана быть ВИДНА: шаг печатает её строкой.

    Проводка, добавленная без часов, попадает в `unclocked` и остаётся
    неизмеренной — ровно тот класс, против которого написан сам счётчик цены
    (ADR-926). Мерка — паритет с исходником (AST), а не литерал рядом.
    """

    def test_the_new_segment_is_wrapped_in_the_clock(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_office_for_clock", str(REPO / OFFICE_REL))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        blocks = mod.census_block_census(str(REPO / OFFICE_REL))
        self.assertIsNotNone(blocks, "исходник шага не разобран — третий исход")
        assert blocks is not None
        self.assertEqual(blocks["unclocked"], [],
                         "перепись без часов: её цена не попадёт в строку цены")

    def test_the_segment_label_names_the_decision(self):
        """Ярлык сегмента обязан назвать ADR прибора: строка цены — адрес, по
        которому следующая сессия найдёт, за что заплатила такт."""
        tree = ast.parse(_office_text())
        labels = [n.args[0].value for n in ast.walk(tree)
                  if isinstance(n, ast.Call)
                  and isinstance(n.func, ast.Attribute) and n.func.attr == "timed"
                  and n.args and isinstance(n.args[0], ast.Constant)
                  and isinstance(n.args[0].value, str)]
        mine = [ln for ln in labels if "ADR-1120" in ln]
        self.assertEqual(len(mine), 1, labels)


if __name__ == "__main__":
    unittest.main()
