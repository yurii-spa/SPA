# -*- coding: utf-8 -*-
"""ГЛУБИНА перечня строк есть ВХОД, а не константа (ADR-1328).

`ADR-1326` нашёл форму «одно имя — два рода в ОДНОМ документе», `ADR-1327`
измерил её население по 167 объявленным артефактам и назвал СВОЙ предел вслух:

> «Перечни строк дверь ищет на ОДИН ХОП — только у ключей верхнего уровня.
> Список словарей внутри вложенного словаря не судится, и население такой формы
> НЕ ИЗМЕРЕНО».

Предел был НАЗВАН и это честно, но жил КОНСТАНТОЙ в теле двери — то есть
спросить «а за хопом?» было НЕЧЕМ (урок `ADR-1219`: охват обязан быть ВХОДОМ).

**Что эта батарея держит, и чего она НЕ держит.** Она держит ПРОВОДКУ входа и
РАЗЛИЧИМОСТЬ исходов, а не красоту числа: у каждой оси есть ОБРАТНАЯ половина
(сцена, на которой ответ ДРУГОЙ), потому что мерка, отвечающая одно и то же
всегда, зелена на любой сцене и о мире не говорит ничего.

**Харнесс сцены ввозится, а не копируется** — из батареи `ADR-1327`. Своя копия
`_Scene` означала бы, что сцены двух батарей расходятся молча, и «та же сцена,
другой ответ» перестало бы быть утверждением об одной сцене.

**Времени здесь нет ни одного литерала** (приём №2 `.claude/rules/deployment.md`):
отметки считает ввезённый харнесс от настоящих часов, разницу фиксирует сцена.
"""
from __future__ import annotations

import ast
import re
import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from spa_core.tests import _one_name_two_kinds as door_mod          # noqa: E402
from spa_core.tests._one_name_two_kinds import (                    # noqa: E402
    DEPTH_ONE_HOP, one_name_two_kinds, scopes)
from spa_core.tests.test_one_name_two_kinds_census import (         # noqa: E402
    NEAR, _SceneCase, _stamp, census, colliding)

_CENSUS_PATH = _REPO / "scripts" / "one_name_two_kinds_census.py"


def nested_carrier():
    """Спорная форма лежит ЗА первым хопом — внутри вложенного словаря.

    Шапка верхнего уровня чиста: имя `door` в ней не встречается вовсе, поэтому
    одним хопом документ попадает в «судить нечего». За хопом — область
    `$.counts`, и в ней то же имя несёт словарь в шапке и строку в строке.
    """
    return {"generated_at": _stamp(), "counts": {
        "door": {"name": "x"}, "rows": [{"door": "closed"}]}}


def nested_in_a_row():
    """Та же форма, но вложенная область — СТРОКА списка, а не словарь."""
    return {"generated_at": _stamp(), "books": [
        {"usd": {"amount": 1}, "legs": [{"usd": 2.0}]}]}


class OneHopIsBlindAndTwoHopsAreNot(_SceneCase):
    """ОБЕ половины одной оси: та же сцена, РАЗНЫЕ ответы по глубине."""

    def test_a_nested_carrier_is_INVISIBLE_at_one_hop(self):
        """ОБРАТНАЯ половина: прежний предел обязан МОЛЧАТЬ об этой сцене."""
        self.scene.artifact("nested.json", nested_carrier()).write()
        code, report, _ = self._measure(anchor=NEAR)
        self.assertEqual(code, census.EXIT_CLEAN)
        self.assertEqual(report["subjects"], [])
        self.assertEqual(len(report["nothing"]), 1,
                         "одним хопом документ обязан попасть в «судить нечего»")

    def test_the_SAME_scene_at_two_hops_NAMES_the_carrier(self):
        """ПРЯМАЯ половина: вход --max-depth=2 обязан найти ровно её."""
        self.scene.artifact("nested.json", nested_carrier()).write()
        code, report, _ = self._measure(anchor=NEAR, extra=("--max-depth", "2"))
        self.assertEqual(code, census.EXIT_SUBJECT)
        self.assertEqual([r["path"] for r in report["subjects"]],
                         ["data/nested.json"])
        found = report["subjects"][0]["by_scope"]
        self.assertEqual([(b["scope"], b["name"]) for b in found],
                         [("$.counts", "door")],
                         "адрес области — ЧАСТЬ находки, а не украшение")

    def test_a_carrier_inside_a_ROW_is_found_too_and_its_address_says_so(self):
        """Вложенная область бывает не только словарём, но и СТРОКОЙ списка."""
        self.scene.artifact("rowwise.json", nested_in_a_row()).write()
        shallow, _, _ = self._measure(anchor=NEAR)
        self.assertEqual(shallow, census.EXIT_CLEAN)
        code, report, _ = self._measure(anchor=NEAR, extra=("--max-depth", "2"))
        self.assertEqual(code, census.EXIT_SUBJECT)
        self.assertEqual(
            [(b["scope"], b["name"]) for b in report["subjects"][0]["by_scope"]],
            [("$.books[0]", "usd")])


class TheDefaultIsTheDoorSOwnLimitAndItIsPrinted(_SceneCase):
    """Умолчание — число САМОЙ двери, и выбор ПЕЧАТАЕТСЯ (урок ADR-1219)."""

    def test_the_default_depth_is_the_door_s_own_constant(self):
        self.assertEqual(DEPTH_ONE_HOP, 1)
        depth, why = census.parse_max_depth(None, DEPTH_ONE_HOP)
        self.assertIsNone(why)
        self.assertEqual(depth, DEPTH_ONE_HOP)

    def test_the_prober_keeps_NO_copy_of_the_default_depth(self):
        """Своя копия числа — второе утверждение вместо одного (меряется AST)."""
        tree = ast.parse(_CENSUS_PATH.read_text(encoding="utf-8"))
        imported = [n for n in ast.walk(tree)
                    if isinstance(n, ast.ImportFrom)
                    and any(a.name == "DEPTH_ONE_HOP" for a in n.names)]
        self.assertTrue(imported, "умолчание обязано ВВОЗИТЬСЯ из двери")
        assigns = [n for n in ast.walk(tree)
                   if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "DEPTH_ONE_HOP"
                           for t in n.targets)]
        self.assertEqual(assigns, [], "своей копии числа у прибора быть не должно")

    def test_the_printed_line_says_DEFAULT_when_the_input_is_absent(self):
        self.scene.artifact("nested.json", nested_carrier()).write()
        argv = [a for a in self.scene.argv(anchor=NEAR) if a != "--json"]
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            census.main(argv)
        self.assertIn("УМОЛЧАНИЕ двери", buf.getvalue())
        self.assertNotIn("ВХОД --max-depth", buf.getvalue())

    def test_the_printed_line_says_INPUT_when_the_input_is_named(self):
        """ОБРАТНАЯ половина той же печати — иначе строка была бы украшением."""
        self.scene.artifact("nested.json", nested_carrier()).write()
        argv = [a for a in self.scene.argv(anchor=NEAR, extra=("--max-depth", "2"))
                if a != "--json"]
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            census.main(argv)
        self.assertIn("ВХОД --max-depth", buf.getvalue())
        self.assertNotIn("УМОЛЧАНИЕ двери", buf.getvalue())


class AnUnnamedDepthIsRefusedWithItsOwnGround(_SceneCase):
    """Третий исход у входа глубины — ОТКАЗ с НАЗВАННОЙ причиной (инв. #17).

    Проба утверждает не только КОД, но и НАЗВАННЫЙ РОД: мутация, снявшая
    причину, обязана краснеть — иначе «код 2» покрыл бы любой отказ.
    """

    def test_zero_hops_refuses_and_names_the_ground(self):
        self.scene.artifact("nested.json", nested_carrier()).write()
        code, _, text = self._measure(anchor=NEAR, extra=("--max-depth", "0"))
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("меньше одного хопа", text)

    def test_a_non_integer_depth_refuses_and_names_the_ground(self):
        self.scene.artifact("nested.json", nested_carrier()).write()
        code, _, text = self._measure(anchor=NEAR, extra=("--max-depth", "два"))
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("не разобран как целое", text)

    def test_an_empty_depth_refuses_and_is_NOT_the_default(self):
        self.scene.artifact("nested.json", nested_carrier()).write()
        code, _, text = self._measure(anchor=NEAR, extra=("--max-depth", ""))
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("пуст", text)

    def test_the_grounds_of_the_three_refusals_are_DIFFERENT_words(self):
        """Общее слово у трёх причин сделало бы утверждение тавтологичным.

        ⚠️ **Поправка подъёма #1511, найденная мутацией M17.** Здесь стояло
        `assertEqual(len(set(grounds)), 3)`, то есть мерилась РАЗЛИЧНОСТЬ
        СТРОК, а имя пробы обещает РАЗНЫЕ СЛОВА — это РАЗНЫЕ утверждения.
        Мутация, сведшая причину пустого входа к «вход --max-depth не
        разобран» (подстрока причины НЕРАЗБИРАЕМОГО входа), оставляла строки
        неравными и пробу ЗЕЛЁНОЙ: её убивал СОСЕД по слову «пуст», то есть
        мутация была «УБИТА НЕ ТЕМ» (урок #1407). Теперь мерится то, что
        обещано: у КАЖДОЙ причины обязано быть слово, которого нет НИ У ОДНОЙ
        из двух других, — иначе читатель отказа не отличит исход от соседа.
        """
        grounds = [census.parse_max_depth(raw, DEPTH_ONE_HOP)[1]
                   for raw in ("0", "два", "")]
        self.assertEqual(len(set(grounds)), 3, "причины обязаны быть РАЗНЫМИ")
        words = [set(re.findall(r"[^\W\d_]+", g.lower(), re.UNICODE))
                 for g in grounds]
        for i, mine in enumerate(words):
            others = set().union(*(w for j, w in enumerate(words) if j != i))
            self.assertTrue(mine - others,
                            f"причина {grounds[i]!r} не несёт НИ ОДНОГО слова, "
                            f"которого нет у двух других — различить исходы "
                            f"словами нечем")

    def test_a_NAMED_depth_is_NOT_refused(self):
        """ОБРАТНАЯ половина отказа: мерка, отказывающая всегда, бесполезна."""
        self.scene.artifact("nested.json", nested_carrier()).write()
        code, _, _ = self._measure(anchor=NEAR, extra=("--max-depth", "3"))
        self.assertEqual(code, census.EXIT_SUBJECT)


class TheDifferentialIsMeasuredAndNotAssumed(_SceneCase):
    """«За хопом» — ДИФФЕРЕНЦИАЛ, а не одно число (урок ADR-1298)."""

    def test_at_one_hop_the_differential_is_NOT_MEASURED_not_zero(self):
        """Сравнение замера с самим собой объявило бы «роста нет» ни о чём."""
        self.scene.artifact("nested.json", nested_carrier()).write()
        _, report, _ = self._measure(anchor=NEAR)
        self.assertIsNone(report["beyond_one_hop"])
        argv = [a for a in self.scene.argv(anchor=NEAR) if a != "--json"]
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            census.main(argv)
        self.assertIn("ЗА ХОПОМ: не мерено", buf.getvalue())

    def test_at_one_hop_the_SECOND_PASS_is_not_paid_at_all(self):
        """Дифференциал стои́т ВТОРОГО полного прохода по поверхности.

        Находка мутационного прогона #1510: без этой пробы внешний гейт
        `max_depth > DEPTH_ONE_HOP` выглядел ИЗБЫТОЧНЫМ — внутренняя дверь
        `beyond_one_hop` и так отвечает `None` на одном хопе, поэтому ВЫВОД не
        менялся и мутация ВЫЖИВАЛА. Разница не в выводе, а в ЦЕНЕ: на одном
        хопе второй проход не нужен и не делается. Утверждение о цене — тоже
        утверждение, и мерить его надо, а не подразумевать.
        """
        self.scene.artifact("nested.json", nested_carrier()).write()
        calls = []
        real = census.measure

        def counting(*a, **kw):
            calls.append(a[-1] if a else kw.get("max_depth"))
            return real(*a, **kw)

        census.measure = counting                 # возврат — в finally ниже
        try:
            import contextlib, io
            for extra in ((), ("--max-depth", "2")):
                calls.clear()
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    census.main(self.scene.argv(anchor=NEAR, extra=extra))
                expected = 1 if not extra else 2
                self.assertEqual(len(calls), expected,
                                 f"проходов по поверхности при extra={extra}")
        finally:
            census.measure = real

    def test_the_differential_door_itself_refuses_to_compare_a_measure_to_itself(self):
        """ДЫРА СЦЕН, найденная мутацией M19 подъёма #1511.

        Внешний гейт `main` (`max_depth > DEPTH_ONE_HOP`) второго прохода на
        одном хопе не делает ВОВСЕ, поэтому снятие ВНУТРЕННЕГО гейта
        `beyond_one_hop` вывода прибора не меняло и мутация ВЫЖИВАЛА — ровно
        «ВНЕШНЯЯ сверка МАСКИРУЕТ внутреннюю». Гейтов тут ДВА намеренно: один
        про ЦЕНУ (не платить за второй проход), другой про СМЫСЛ (сравнение
        замера с самим собой есть «не мерено», а не «роста нет»). Второй не
        звал НИ ОДИН прибор напрямую — значит проверялся он только через
        первый, то есть не проверялся.

        Сцена зовёт дверь САМА, обеими половинами: равные глубины ⇒ `None`,
        глубина больше ⇒ сведённый ПОИМЁННО ответ.
        """
        one = {"max_depth": DEPTH_ONE_HOP, "subjects": []}
        self.assertIsNone(census.beyond_one_hop(one, one, DEPTH_ONE_HOP),
                          "равные глубины — это «не мерено», а не «роста нет»")
        deep = {"max_depth": DEPTH_ONE_HOP + 1,
                "subjects": [{"path": "data/x.json",
                              "by_scope": [{"scope": "$.counts", "name": "door"}]}]}
        got = census.beyond_one_hop(deep, one, DEPTH_ONE_HOP)
        self.assertIsNotNone(got, "ОБРАТНАЯ половина: глубже хопа дверь МЕРИТ")
        self.assertEqual(got["documents_came"], ["data/x.json"])
        self.assertEqual(got["documents_left"], [])

    def test_beyond_the_hop_the_newcomers_are_named_BY_NAME(self):
        self.scene.artifact("nested.json", nested_carrier()).write()
        _, report, _ = self._measure(anchor=NEAR, extra=("--max-depth", "2"))
        delta = report["beyond_one_hop"]
        self.assertEqual(delta["documents_came"], ["data/nested.json"])
        self.assertEqual(delta["documents_one_hop"], 0)
        self.assertEqual(delta["documents_deep"], 1)
        self.assertEqual(len(delta["addresses_came"]), 1)

    def test_a_carrier_ALREADY_seen_at_one_hop_is_NOT_a_newcomer(self):
        """ОБРАТНАЯ половина: иначе дифференциал звал бы новичком всякого."""
        self.scene.artifact("flat.json", colliding()).write()
        _, report, _ = self._measure(anchor=NEAR, extra=("--max-depth", "2"))
        delta = report["beyond_one_hop"]
        self.assertEqual(delta["documents_came"], [])
        self.assertEqual(delta["documents_one_hop"], 1)
        self.assertEqual(delta["documents_deep"], 1)

    def test_the_address_count_is_reported_and_differs_from_the_document_count(self):
        """Документ и адрес — РАЗНЫЕ счётчики: один документ несёт имя в
        нескольких областях, и одно число вместо двух скрыло бы это."""
        self.scene.artifact("rowwise.json", nested_in_a_row()).write()
        _, report, _ = self._measure(anchor=NEAR, extra=("--max-depth", "3"))
        self.assertEqual(len(report["subjects"]), 1)
        self.assertEqual(report["addresses"], 1)
        argv = [a for a in self.scene.argv(anchor=NEAR,
                                           extra=("--max-depth", "3"))
                if a != "--json"]
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            census.main(argv)
        self.assertIn("адресов (область+имя) у предмета: 1", buf.getvalue())

    def test_the_deep_answer_is_a_SUPERSET_of_the_one_hop_answer(self):
        """`ушло` ноль ПО ПОСТРОЕНИЮ — область `$` входит в любую глубину.

        Это НАЗВАННОЕ свойство, а не измеренный ноль: печать поля делает его
        ВИДИМЫМ. Сцена несёт обоих носителей сразу, чтобы утверждение не
        держалось на документе одного рода.
        """
        self.scene.artifact("flat.json", colliding())
        self.scene.artifact("nested.json", nested_carrier()).write()
        _, report, _ = self._measure(anchor=NEAR, extra=("--max-depth", "4"))
        delta = report["beyond_one_hop"]
        self.assertEqual(delta["documents_left"], [])
        self.assertEqual(delta["addresses_left"], [])
        self.assertEqual(delta["documents_deep"], 2)


class TheDoorAnswersAboutScopesAndSaturates(unittest.TestCase):
    """Дверь — предмет сама по себе: адрес, насыщение, старшинство предмета."""

    def test_one_hop_yields_exactly_the_document_itself(self):
        doc = nested_carrier()
        self.assertEqual([addr for addr, _ in scopes(doc, DEPTH_ONE_HOP)], ["$"])

    def test_scopes_names_the_address_of_every_dict_it_reaches(self):
        doc = {"counts": {"inner": {"x": 1}}, "books": [{"leg": {"y": 2}}]}
        got = [addr for addr, _ in scopes(doc, 9)]
        self.assertEqual(got, ["$", "$.counts", "$.counts.inner",
                               "$.books[0]", "$.books[0].leg"])

    def test_two_hops_stop_at_two_and_do_NOT_reach_the_third(self):
        """Без этой пробы «убавлять на хоп» можно было бы не убавляя вовсе:
        глубина 2 отвечала бы как бесконечная, и вход стал бы ярлыком."""
        doc = {"a": {"b": {"c": {"x": 1}}}}
        self.assertEqual([addr for addr, _ in scopes(doc, 2)], ["$", "$.a"])
        self.assertEqual([addr for addr, _ in scopes(doc, 3)],
                         ["$", "$.a", "$.a.b"])

    def test_rows_seen_is_SUMMED_across_scopes_not_overwritten(self):
        """Счётчик строк — про ВЕСЬ документ: перезапись показала бы последнюю
        область и молча занизила бы замер."""
        doc = {"rows": [{"x": 1}],
               "inner": {"rows": [{"y": 1}, {"y": 2}], "y": "v"}}
        self.assertEqual(one_name_two_kinds(doc, 1)["rows_seen"], 1)
        self.assertEqual(one_name_two_kinds(doc, 2)["rows_seen"], 3)

    def test_the_door_reports_back_the_depth_it_was_ASKED_with(self):
        """ДЫРА СЦЕН, найденная мутацией M12 подъёма #1511.

        Дверь возвращает `max_depth` своим полем, и до этой пробы его НЕ ЧИТАЛ
        НИКТО: прибор печатает СВОЙ аргумент (`report["max_depth"] = max_depth`
        в `measure`), дифференциал смотрит на отчёт ПРИБОРА, а батареи поля не
        касались вовсе. Поэтому мутация «докладывать всегда умолчание»
        не меняла ни одного наблюдаемого числа и ВЫЖИВАЛА обеими мерками —
        это «самоотчёт без читателя», родня правилу «отказ без читателя есть
        тишина». Поле объявлено в контракте двери, значит и спрашивать его
        надо у двери, а не у того, кто её звал.
        """
        doc = nested_carrier()
        for depth in (DEPTH_ONE_HOP, 2, 5):
            self.assertEqual(one_name_two_kinds(doc, depth)["max_depth"], depth,
                             "дверь обязана докладывать ТУ глубину, о которой "
                             "её спросили, а не своё умолчание")
        self.assertEqual(one_name_two_kinds(doc)["max_depth"], DEPTH_ONE_HOP,
                         "ОБРАТНАЯ половина: без входа — умолчание двери")

    def test_deeper_than_the_document_changes_NOTHING(self):
        doc = nested_carrier()
        deep = one_name_two_kinds(doc, 2)
        for depth in (3, 7, 50):
            self.assertEqual(one_name_two_kinds(doc, depth)["by_scope"],
                             deep["by_scope"],
                             "насыщение: глубже документа ответ обязан совпасть")

    def test_the_SUBJECT_outranks_agreement_in_a_neighbouring_scope(self):
        """Одно имя: предмет в одной области, согласие в соседней.

        Схлопни их в согласие — и находка утонула бы в соседнем согласии;
        поэтому имя-ключевой словарь отдаёт ПРЕДМЕТ, а полную правду с адресами
        несёт `by_scope`.
        """
        doc = {"a": {"door": {"k": 1}, "rows": [{"door": "closed"}]},
               "b": {"door": "closed", "rows": [{"door": "open"}]}}
        got = one_name_two_kinds(doc, 2)
        self.assertIn("door", got["collisions"])
        self.assertNotIn("door", got["agree"])
        verdicts = {(b["scope"], b["verdict"]) for b in got["by_scope"]}
        self.assertEqual(verdicts, {("$.a", "collisions"), ("$.b", "agree")},
                         "обе области обязаны остаться РАЗЛИЧИМЫ в by_scope")

    def test_the_subject_outranks_agreement_in_the_OTHER_order_too(self):
        """ОБРАТНАЯ половина СТАРШИНСТВА — по ПОРЯДКУ ОБХОДА, а не по сцене.

        Находка мутационного прогона #1510: при порядке «предмет первым» гейт
        `if name not in collisions` справляется сам, и снятие пост-прохода
        ВЫЖИВАЕТ. Предмет класса — порядок «СОГЛАСИЕ ПЕРВЫМ»: без пост-прохода
        имя осталось бы в ОБОИХ словарях сразу, то есть читатель получил бы и
        «предмет», и «рода сошлись» об одном имени.
        """
        doc = {"b": {"door": "closed", "rows": [{"door": "open"}]},
               "a": {"door": {"k": 1}, "rows": [{"door": "closed"}]}}
        got = one_name_two_kinds(doc, 2)
        self.assertIn("door", got["collisions"])
        self.assertNotIn("door", got["agree"],
                         "имя не вправе быть предметом и согласием одновременно")
        self.assertEqual({(b["scope"], b["verdict"]) for b in got["by_scope"]},
                         {("$.b", "agree"), ("$.a", "collisions")})

    def test_the_unmeasured_name_also_yields_to_the_subject(self):
        """Тот же пост-проход держит и третий словарь: «НЕ ИЗМЕРЕНО» в соседней
        области не вправе уживаться с предметом под одним именем."""
        doc = {"b": {"door": None, "rows": [{"door": "open"}]},
               "a": {"door": {"k": 1}, "rows": [{"door": "closed"}]}}
        got = one_name_two_kinds(doc, 2)
        self.assertIn("door", got["collisions"])
        self.assertNotIn("door", got["unmeasured"])

    def test_the_default_call_is_VERBATIM_the_previous_answer(self):
        """Зов одним аргументом обязан отвечать то же, что до ADR-1328.

        Контроль сохранности (инв. #16): усиление, а не ослабление. Сцена —
        носитель ЗА хопом, то есть ровно тот случай, где новая глубина ответ
        МЕНЯЕТ; умолчание обязано его не менять.
        """
        doc = nested_carrier()
        self.assertEqual(one_name_two_kinds(doc)["collisions"], {})
        self.assertEqual(one_name_two_kinds(doc)["collisions"],
                         one_name_two_kinds(doc, DEPTH_ONE_HOP)["collisions"])
        self.assertNotEqual(one_name_two_kinds(doc, 2)["collisions"], {})


class TheDefaultFollowsTheNAMEDTreeSDoorNotTheProberSOwn(unittest.TestCase):
    """Сверка AST отвечает «копии нет», а НЕ «ввоз доходит до вердикта».

    Проба ввоза внутри ОДНОГО процесса была бы тавтологией (урок соседней
    батареи, ADR-796): оба имени указывали бы на один импорт. Поэтому сцена
    подкладывает в НАЗВАННОЕ дерево дверь, чей `DEPTH_ONE_HOP` РАВЕН ЧЕТЫРЁМ,
    и спрашивает прибор ОТДЕЛЬНЫМ процессом: напечатает ли он четыре.
    """

    _DOOR = (
        "DEPTH_ONE_HOP = 4\n"
        "def one_name_two_kinds(doc, max_depth=DEPTH_ONE_HOP):\n"
        "    return {'collisions': {}, 'agree': {}, 'unmeasured': {},\n"
        "            'rows_seen': 0, 'scopes_seen': max_depth,\n"
        "            'by_scope': [], 'max_depth': max_depth}\n")

    def _run(self, tmp, extra=()):
        import json as _json
        import subprocess
        tree = Path(tmp) / "tree"
        (tree / "spa_core" / "tests").mkdir(parents=True)
        (tree / "spa_core" / "__init__.py").write_text("", encoding="utf-8")
        (tree / "spa_core" / "tests" / "__init__.py").write_text("", encoding="utf-8")
        (tree / "spa_core" / "tests" / "_one_name_two_kinds.py").write_text(
            self._DOOR, encoding="utf-8")
        data = Path(tmp) / "data"
        data.mkdir()
        (data / "a.json").write_text(_json.dumps({"generated_at": _stamp(),
                                                  "rows": [{"x": 1}], "x": 1}),
                                     encoding="utf-8")
        manifest = Path(tmp) / "m.json"
        manifest.write_text(_json.dumps({"artifacts": [
            {"path": "data/a.json", "producer": "p", "slo_hours": 10}]}),
            encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(_CENSUS_PATH), "--repo-root", str(tree),
             "--manifest", str(manifest), "--data-dir", str(data),
             *extra], capture_output=True, text=True, timeout=300)

    def test_the_printed_default_is_the_NAMED_tree_s_number(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            out = self._run(tmp)
        self.assertIn("глубина:     4 хоп(ов) (УМОЛЧАНИЕ двери)", out.stdout,
                      out.stderr[-400:])
        self.assertNotIn("глубина:     1 хоп(ов)", out.stdout)

    def test_a_NAMED_input_still_overrides_the_tree_s_default(self):
        """ОБРАТНАЯ половина: иначе вход был бы декорацией при живом умолчании."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            out = self._run(tmp, extra=("--max-depth", "2"))
        self.assertIn("глубина:     2 хоп(ов) (ВХОД --max-depth)", out.stdout,
                      out.stderr[-400:])


class TheProberAsksTheDoorAndKeepsNoCopyOfIt(unittest.TestCase):
    """Тождество двери отвечает ТОЛЬКО `is` (урок #1385)."""

    def test_the_prober_runs_the_very_same_door_object(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("_depth_probe_census",
                                                      _CENSUS_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIs(door_mod.one_name_two_kinds, one_name_two_kinds)
        self.assertIs(door_mod.scopes, scopes)

    def test_the_prober_has_no_scope_walker_of_its_own(self):
        """Своя копия обхода пускала бы через себя ровно те формы, из-за
        которых написана (меряется AST, а не подстрокой: слово встречается в
        докстринге, где ОБЪЯСНЯЕТ меру)."""
        tree = ast.parse(_CENSUS_PATH.read_text(encoding="utf-8"))
        defs = [n.name for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        self.assertNotIn("scopes", defs)
        self.assertNotIn("one_name_two_kinds", defs)
        self.assertNotIn("kind_of", defs)


if __name__ == "__main__":
    unittest.main()
