# -*- coding: utf-8 -*-
"""Приёмка прибора населения ТОЧЕК ПРИНЯТИЯ ФОРМЫ (ADR-1388).

Каждая проба — либо ОДНОРАЗОВАЯ СЦЕНА (дерево в `tempfile`), либо замер на
НАСТОЯЩЕМ дереве, и у несущих осей есть обратная половина: сцена, где та же
ось отвечает ПРОТИВОПОЛОЖНОЕ. Проба, у которой обратной половины нет, меряет
присутствие кода, а не его поведение.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import shutil
import sys
import tempfile
import textwrap
import unittest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_TESTS))
_SCRIPTS = os.path.join(_ROOT, "scripts")
_SRC = os.path.join(_SCRIPTS, "form_adoption_point_census.py")


def _load(name, path):
    if _SCRIPTS not in sys.path:
        sys.path.insert(0, _SCRIPTS)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = _load("form_adoption_point_census_under_test", _SRC)


def _tree(files):
    """Одноразовое дерево: {относительный путь: текст}."""
    root = tempfile.mkdtemp(prefix="spa_adoption_scene_")
    for rel, text in files.items():
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(textwrap.dedent(text))
    return root


#: Сцена рода `form_kind`: член объявления РАЗРЕШАЕТСЯ в род, названный дверью.
_KIND_SCENE = '''
    FORM_REGISTRY = "registry"
    FORM_MOMENT = "moment"
    ADOPTED = (FORM_REGISTRY, FORM_MOMENT)


    def classify(head, heads):
        if head in heads:
            return ADOPTED
        return ()
'''

#: Сцена рода `pattern`: член несёт ОБРАЗЕЦ, а читатель зовёт регексп-дверь.
_PATTERN_SCENE = '''
    import re

    TABLE = (("Заказ", r"\\bЗаказ\\s+G(\\d+)\\b", "G"),)


    def names(head):
        out = set()
        for label, rx, pre in TABLE:
            for hit in re.findall(rx, head):
                out.add(label + pre + hit)
        return out
'''


class FormKindRod(unittest.TestCase):
    """Род `form_kind` — и обратная половина: без двери он НЕ возникает."""

    def test_a_member_resolving_to_a_declared_kind_is_an_adoption_point(self):
        root = _tree({"scripts/axis.py": _KIND_SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        names = {(p["name"], p["form"]) for p in rep["points"]}
        self.assertIn(("ADOPTED", M.FORM_BY_KIND), names,
                      "член, разрешающийся в РОД формы, точкой принятия не стал")

    def test_a_member_that_is_no_declared_kind_is_not_a_form(self):
        """ОБРАТНАЯ ПОЛОВИНА: тот же кортеж, но слова ЧУЖИЕ."""
        scene = _KIND_SCENE.replace('"registry"', '"kettle"')
        scene = scene.replace('"moment"', '"teapot"')
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["points"], [],
                         "чужие слова объявлены формой — дверь родов не спрошена")
        self.assertGreater(rep["by_rod"][M.ROD_NOT_A_FORM], 0,
                           "род `not_a_form` не назван ни разу")

    def test_the_kinds_door_is_imported_and_not_copied(self):
        """Перечня родов у прибора своего НЕТ НИ ОДНОГО."""
        kinds, why = M.form_kinds_door()
        self.assertIsNone(why)
        import heading_form_census as canon
        self.assertEqual(kinds, frozenset(canon.FORM_ORDER))
        src = open(_SRC, encoding="utf-8").read()
        for kind in canon.FORM_ORDER:
            if kind in ("path", "unmeasured", "date"):
                continue      # служебные слова самого прибора, не перечень
            self.assertNotIn(f'"{kind}"', src,
                             f"род {kind!r} набран литералом — это ВТОРОЙ "
                             f"перечень, расходящийся с дверью молча")


class PatternRod(unittest.TestCase):
    """Род `pattern` — и обратная половина: без регексп-двери он слабая ось."""

    def test_a_pattern_applied_by_a_regex_door_is_an_adoption_point(self):
        root = _tree({"scripts/axis.py": _PATTERN_SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        names = {(p["name"], p["form"]) for p in rep["points"]}
        self.assertIn(("TABLE", M.FORM_BY_PATTERN), names)

    def test_a_pattern_never_applied_stays_on_the_weak_axis(self):
        """ОБРАТНАЯ ПОЛОВИНА: образец есть, регексп-двери НЕТ ⇒ ВЕРХНЯЯ граница.

        Замер, ради которого ось и введена: без этого требования предмет рос с
        10 до 17, и семь лишних были таблицами порогов.
        """
        scene = _PATTERN_SCENE.replace("for hit in re.findall(rx, head):",
                                       "for hit in (label,):")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual([p["name"] for p in rep["points"]], [])
        self.assertIn("TABLE", [w["name"] for w in rep["weak"]])
        low, high = M.fork(rep)
        self.assertEqual(low, 0)
        self.assertGreater(high, low, "слабая ось не подняла ВЕРХ вилки")

    def test_a_label_without_a_metacharacter_is_not_a_pattern(self):
        self.assertFalse(M.is_pattern("Заказ"))
        self.assertTrue(M.is_pattern(r"\bЗаказ\s+G(\d+)\b"))
        self.assertFalse(M.is_pattern("(неза"),
                         "строку, которую re.compile НЕ принимает, прибор "
                         "объявил образцом")


class HeadingAxis(unittest.TestCase):
    """Читатель-ось: без заголовка объявление есть ВЕРХНЯЯ граница, не предмет."""

    def test_a_declaration_whose_reader_never_sees_a_heading_is_weak(self):
        scene = _KIND_SCENE.replace("def classify(head, heads):",
                                    "def classify(row, rows):")
        scene = scene.replace("if head in heads:", "if row in rows:")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["points"], [])
        self.assertIn("ADOPTED", [w["name"] for w in rep["weak"]])

    def test_a_declaration_with_no_reader_at_all_is_weak(self):
        root = _tree({"scripts/axis.py": 'FORM = "registry"\nADOPTED = (FORM,)\n'})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["points"], [])
        self.assertIn("ADOPTED", [w["name"] for w in rep["weak"]])

    def test_the_word_heads_is_load_bearing_on_the_real_tree(self):
        """ЗАМЕР, а не вкус: снятие `heads` ТЕРЯЕТ известную точку.

        Проба стои́т здесь, чтобы следующий цикл не «почистил» словарь по
        вкусу: у `ADOPTED_UNIT_FORMS` единственный читатель зовёт голову
        `heads`, и без этого слова положительный контроль ОТКАЗЫВАЕТ.
        """
        words = tuple(w for w in M.DEFAULT_HEADING_WORDS if w != "heads")
        rep = M.measure(_ROOT, heading_words=words)
        self.assertTrue(rep["control"]["lost"],
                        "снятие `heads` известную точку НЕ потеряло — замер "
                        "шапки устарел, и словарь надо перемерить, а не "
                        "сокращать")
        self.assertEqual(M.verdict(rep)[0], M.EXIT_UNMEASURED)

    def test_the_full_vocabulary_keeps_every_known_point(self):
        """ОБРАТНАЯ ПОЛОВИНА того же замера."""
        rep = M.measure(_ROOT)
        self.assertEqual(rep["control"]["lost"], [])
        self.assertEqual(len(rep["control"]["found"]),
                         len(M.KNOWN_ADOPTION_POINTS))


class GateQuestion(unittest.TestCase):
    """Вопрос «спрашивает ли гейт» — ПОИМЁННО и ПО ФУНКЦИИ, не по файлу."""

    #: Два объявления в ОДНОМ файле; гейт спрашивает РОВНО про одно.
    _SCENE = '''
        FORM_REGISTRY = "registry"
        FORM_MOMENT = "moment"
        GUARDED = (FORM_REGISTRY,)
        LOOSE = (FORM_MOMENT,)


        def classify(head, heads):
            return (GUARDED, LOOSE, head, heads)


        def guard(registry):
            return registry.entry_for(GUARDED[0])
    '''

    def test_only_the_declaration_the_gate_names_is_asked(self):
        root = _tree({"scripts/axis.py": self._SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        rods = {p["name"]: p["rod"] for p in rep["points"]}
        self.assertEqual(rods.get("GUARDED"), M.ROD_GATED)
        self.assertEqual(rods.get("LOOSE"), M.ROD_UNGATED,
                         "мерка по ФАЙЛУ объявила спрошенным соседа — тогда "
                         "гейт молчал бы о предмете, ради которого написан")

    def test_a_file_that_never_calls_a_door_has_nothing_gated(self):
        """ОБРАТНАЯ ПОЛОВИНА: та же сцена без зова двери."""
        scene = self._SCENE.replace("return registry.entry_for(GUARDED[0])",
                                    "return registry.lookup(GUARDED[0])")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual({p["rod"] for p in rep["points"]}, {M.ROD_UNGATED})

    def test_door_names_are_derived_and_ambiguous_ones_are_refused(self):
        """Имён дверей прибор не перечисляет: он их ВЫВОДИТ.

        Неоднозначное имя дверью НЕ становится — ошибка идёт в сторону
        НАХОДКИ, а не молчания (fail-CLOSED).
        """
        doors, ambiguous, why = M.gate_doors({"verdict": {"a.py", "b.py"},
                                              "measure": {"c.py"}})
        self.assertIsNone(why)
        self.assertIn("entry_for", doors)
        self.assertNotIn("verdict", doors)
        self.assertNotIn("measure", doors)
        self.assertEqual(ambiguous.get("verdict"), 2)

    def test_with_no_other_definers_every_public_name_becomes_a_door(self):
        """ОБРАТНАЯ ПОЛОВИНА: пустая поверхность ⇒ отсева нет."""
        doors, ambiguous, why = M.gate_doors({})
        self.assertIsNone(why)
        self.assertEqual(ambiguous, {})
        self.assertIn("verdict", doors)

    def test_the_real_tree_has_the_gate_only_where_it_was_wired(self):
        """⚠️ НАМЕРЕННАЯ ПРАВКА ПРОБЫ (ADR-1390, журнал 2026-W53, инв. #16).

        До #1579 вторая половина требовала, чтобы `MARKUP_REGISTRIES` числился
        БЕЗ ГЕЙТА. Требование было ВЕРНО в день написания и стало ЛОЖНЫМ ровно
        от той работы, которую заказ и назвал: ADR-1390 провёл туда гейт
        (`markup_adoption_gate`), и проба замораживала ВЧЕРАШНЕЕ СОСТОЯНИЕ как
        предмет. Это тот же класс, что «мера, чья предпосылка уехала у соседа»
        (ADR-1389), только предпосылкой здесь было само состояние дерева.

        **РАЗЛИЧАЮЩАЯ СИЛА ПРОБЫ НЕ ОСЛАБЛЕНА:** половин по-прежнему ДВЕ, и
        каждая утверждает СВОЙ род на живом дереве — гейт достаёт до обеих
        проведённых точек, и остаются точки, до которых он НЕ достаёт. Имя
        ещё-не-спрошенной точки берётся НЕ литералом: проба требует, чтобы
        ненулевое население рода `ungated` ОСТАВАЛОСЬ, и тогда она краснеет,
        когда перепись перестанет различать роды, а не когда очередную точку
        честно проведут.
        """
        rep = M.measure(_ROOT)
        asked = {p["name"] for p in rep["points"] if p["rod"] == M.ROD_GATED}
        self.assertIn("ADOPTED_UNIT_FORMS", asked,
                      "гейт ADR-1386 до своей же точки не достаёт")
        self.assertIn("MARKUP_REGISTRIES", asked,
                      "гейт ADR-1390 до своей же точки не достаёт — а он туда "
                      "проведён, и дифференциал заявлен 3 → 4")
        loose = {p["name"] for p in rep["points"] if p["rod"] == M.ROD_UNGATED}
        self.assertTrue(loose,
                        "ни одной точки БЕЗ ГЕЙТА — тогда проба перестала "
                        "различать роды, а не класс закрылся: ADR-1390 назвал "
                        "шесть остающихся поимённо плюс 23 в `spa_core/**`")
        self.assertEqual(asked & loose, set(),
                         "один и тот же акт принятия числится и спрошенным, и "
                         "нет — роды обязаны быть взаимоисключающими")


class PositiveControl(unittest.TestCase):
    """Потеря известного члена — ОТКАЗ кодом 2, а не «предмета стало меньше»."""

    def test_a_known_point_absent_from_the_tree_refuses(self):
        """Сцена без известных файлов — ОТКАЗ кодом 2, род `absent`.

        ⚠️ НАМЕРЕННАЯ ПРАВКА ПРОБЫ (ADR-1389, журнал 2026-W53, инв. #16). До
        #1578 проба звалась `test_losing_a_known_point_refuses` и требовала
        рода `lost`. Требование было НЕТОЧНЫМ: в этой сцене известных файлов
        НЕТ В ДЕРЕВЕ вовсе, а «мера их потеряла» утверждает другое — что охват
        их накрыл и байты разобраны. Код возврата НЕ ОСЛАБЛЕН (как был 2, так
        и остался), уточнена НАЗВАННАЯ ПРИЧИНА; настоящий род `lost` меряет
        проба-соседка ниже, и у неё своя сцена.
        """
        root = _tree({"scripts/axis.py": _KIND_SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(len(rep["control"][M.CONTROL_ABSENT]),
                         len(M.KNOWN_ADOPTION_POINTS))
        self.assertEqual(rep["control"][M.CONTROL_LOST], [])
        code, line = M.verdict(rep)
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("НЕТ В ДЕРЕВЕ", line)

    def test_a_known_point_the_surface_covers_but_the_measure_drops_is_lost(self):
        """НАСТОЯЩИЙ род `lost`: файл НА МЕСТЕ, разобран, объявления НЕТ.

        Это и есть дефект МЕРЫ, ради которого контроль написан: охват путь
        накрыл, байты прочитаны и разобраны, а известного объявления мера не
        назвала. Отличать это от «файла нет» обязательно — чинится оно разным.
        """
        # Объявление в файле ЕСТЬ и точкой принятия ЯВЛЯЕТСЯ — но зовётся
        # ДРУГИМ ИМЕНЕМ. Сцена нарочно такая: контроль обязан спрашивать ИМЯ,
        # а не «нашлась ли в этом файле хоть одна точка». Положи сюда
        # безразличный `OTHER = (1, 2)` — и мутация «не сверять имя» выжила бы.
        root = _tree({k["path"]: _KIND_SCENE.replace("ADOPTED", "OTHER_FORMS")
                      for k in M.KNOWN_ADOPTION_POINTS})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root, surface=tuple(
            k["path"] for k in M.KNOWN_ADOPTION_POINTS))
        self.assertTrue(rep["points"], "сцена не дала НИ ОДНОЙ точки — тогда "
                                       "она не различает «имя не сверяют»")
        self.assertEqual(len(rep["control"][M.CONTROL_LOST]),
                         len(M.KNOWN_ADOPTION_POINTS))
        self.assertEqual(rep["control"][M.CONTROL_ABSENT], [])
        code, line = M.verdict(rep)
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("ПОТЕРЯЛА", line)

    def test_a_finding_is_not_reported_as_a_refusal(self):
        """ОБРАТНАЯ ПОЛОВИНА: контроль цел ⇒ код про НАХОДКУ, а не про отказ."""
        rep = M.measure(_ROOT)
        code, line = M.verdict(rep)
        self.assertEqual(code, M.EXIT_UNGATED_NAMED)
        self.assertIn("БЕЗ ГЕЙТА", line)

    def test_the_registry_names_both_known_acts(self):
        """Реестр известных точек несёт ОБА акта, и имена их ТОЧНЫЕ.

        Потеряй он один — положительный контроль перестал бы его искать, и
        мера молча ослепла бы на известном члене (урок ADR-1074).
        """
        self.assertEqual(
            {(k["path"], k["name"]) for k in M.KNOWN_ADOPTION_POINTS},
            {("scripts/heading_form_census.py", "ADOPTED_UNIT_FORMS"),
             ("scripts/edit_subject_provenance_census.py",
              "MARKUP_REGISTRIES")})

    def test_every_known_point_is_named_with_a_reason(self):
        for known in M.KNOWN_ADOPTION_POINTS:
            self.assertTrue((known.get("why") or "").strip(),
                            f"известная точка {known} названа без ПРИЧИНЫ")


class SurfaceBoundControl(unittest.TestCase):
    """КОНТРОЛЬ СУДИТСЯ ПРОТИВ НАЗВАННОГО ОХВАТА (ADR-1389).

    До #1578 он перебирал все известные точки независимо от охвата, и ЛЮБОЙ
    охват, кроме умолчания, давал код 2: мера отвечала на вопрос «а включил ли
    ты `scripts/`», а не на нужный. Заказ G1341 п. 2 был этим НЕИСПОЛНИМ.
    """

    #: Охват, заведомо НЕ накрывающий ни одной известной точки, и дешёвый.
    OTHER_SURFACE = ("studio_shell/**/*.py",)

    def test_a_known_point_outside_the_named_surface_is_not_a_loss(self):
        rep = M.measure(_ROOT, surface=self.OTHER_SURFACE)
        self.assertEqual(len(rep["control"][M.CONTROL_OUT_OF_SCOPE]),
                         len(M.KNOWN_ADOPTION_POINTS))
        self.assertEqual(rep["control"][M.CONTROL_LOST], [])
        self.assertEqual(rep["control"][M.CONTROL_ABSENT], [])
        self.assertNotEqual(M.verdict(rep)[0], M.EXIT_UNMEASURED)

    def test_the_default_surface_still_confirms_both_known_points(self):
        """ОБРАТНАЯ ПОЛОВИНА: охват накрывает ⇒ род `found`, а не `out_of_scope`."""
        rep = M.measure(_ROOT)
        self.assertEqual(len(rep["control"][M.CONTROL_FOUND]),
                         len(M.KNOWN_ADOPTION_POINTS))
        self.assertEqual(rep["control"][M.CONTROL_OUT_OF_SCOPE], [])

    def test_an_expanded_surface_is_measured_and_not_refused(self):
        """ПРЕДМЕТ ADR-1389: расширенный охват ОТВЕЧАЕТ, а не отказывает."""
        code, line = M.verdict(M.measure(_ROOT, surface=self.OTHER_SURFACE))
        self.assertIn(code, (M.EXIT_MEASURED, M.EXIT_UNGATED_NAMED))
        self.assertNotIn("ПОТЕРЯЛА", line)

    def test_the_mute_control_is_named_in_the_verdict_line_itself(self):
        rep = M.measure(_ROOT, surface=self.OTHER_SURFACE)
        self.assertTrue(rep["control"]["mute"])
        self.assertIn("КОНТРОЛЬ НЕМ", M.verdict(rep)[1])

    def test_the_report_has_a_mute_line_of_its_own_beside_the_numbers(self):
        """ОТЧЁТ предупреждает РЯДОМ С ЧИСЛАМИ, а не только хвостом вердикта.

        ⚠️ ДЫРА СЦЕНЫ, найденная мутацией M17 прогона #1578. Проверка
        «в тексте отчёта есть „КОНТРОЛЬ НЕМ“» мутацию ПЕРЕЖИЛА: отчёт
        ПЕЧАТАЕТ строку вердикта последней, а немота едет в ней же — то есть
        проверка подтверждалась ЧУЖОЙ строкой. Читатель же видит числа и
        предупреждение рядом с ними, а не только подпись внизу; это дословно
        урок ADR-1239 («проверка „токен есть где-нибудь в тексте“ не различает
        ПОЗИЦИЮ»). Меряется собственная строка отчёта, НЕ являющаяся вердиктом.
        """
        text = M.render(M.measure(_ROOT, surface=self.OTHER_SURFACE))
        own = [ln for ln in text.splitlines()
               if "КОНТРОЛЬ НЕМ" in ln and not ln.startswith("вердикт:")]
        self.assertTrue(own, "у отчёта нет СВОЕЙ строки о немоте — немота "
                             "доезжает только подписью вердикта")

    def test_a_live_control_leaves_the_report_without_a_mute_line(self):
        """ОБРАТНАЯ ПОЛОВИНА: контроль цел ⇒ своей строки о немоте НЕТ."""
        text = M.render(M.measure(_ROOT))
        own = [ln for ln in text.splitlines()
               if "КОНТРОЛЬ НЕМ" in ln and not ln.startswith("вердикт:")]
        self.assertEqual(own, [], "отчёт кричит о немоте при целом контроле")

    def test_a_live_control_says_so_in_the_verdict_line_too(self):
        """ОБРАТНАЯ ПОЛОВИНА немоты: подтверждённый контроль НАЗВАН, и не «НЕМ»."""
        rep = M.measure(_ROOT)
        self.assertFalse(rep["control"]["mute"])
        line = M.verdict(rep)[1]
        self.assertIn("контроль: подтверждено", line)
        self.assertNotIn("КОНТРОЛЬ НЕМ", line)

    def test_unread_bytes_of_a_known_point_are_not_called_lost(self):
        """Байты известной точки НЕ РАЗОБРАНЫ — свой род и СВОЯ причина."""
        known = M.KNOWN_ADOPTION_POINTS[0]["path"]
        # Остальные известные пути КЛАДУТСЯ В ДЕРЕВО, но в охват не входят:
        # иначе они станут `absent`, а он в вердикте СТАРШЕ `unread` — и
        # проба мерила бы чужой род вместо своего.
        scene = {k["path"]: "OTHER = (1, 2)\n" for k in M.KNOWN_ADOPTION_POINTS}
        scene[known] = "FORMS = (\n"
        root = _tree(scene)
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root, surface=(known,))
        self.assertEqual(rep["control"][M.CONTROL_UNREAD],
                         [f"{known}::{M.KNOWN_ADOPTION_POINTS[0]['name']}"])
        self.assertEqual(rep["control"][M.CONTROL_LOST], [])
        code, line = M.verdict(rep)
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("НЕ ПРОЧИТАНЫ", line)

    def test_the_same_path_with_readable_bytes_is_found_not_unread(self):
        """ОБРАТНАЯ ПОЛОВИНА: те же путь и охват, но байты разбираются."""
        known = M.KNOWN_ADOPTION_POINTS[0]
        scene = {k["path"]: "OTHER = (1, 2)\n"
                 for k in M.KNOWN_ADOPTION_POINTS}
        scene[known["path"]] = f'''
            FORM_REGISTRY = "registry"
            FORM_MOMENT = "moment"
            {known["name"]} = (FORM_REGISTRY, FORM_MOMENT)


            def classify(head, heads):
                return {known["name"]} if head in heads else ()
        '''
        root = _tree(scene)
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root, surface=(known["path"],))
        self.assertEqual(rep["control"][M.CONTROL_FOUND],
                         [f"{known['path']}::{known['name']}"])
        self.assertEqual(rep["control"][M.CONTROL_UNREAD], [])

    def test_every_known_point_lands_in_exactly_one_rod(self):
        for surface in (M.DEFAULT_SURFACE, self.OTHER_SURFACE):
            rep = M.measure(_ROOT, surface=surface)
            control = rep["control"]
            landed = [lbl for rod in M.CONTROL_RODS for lbl in control[rod]]
            self.assertEqual(sorted(landed), sorted(control["expected"]),
                             f"охват {surface}: роды не разбивают известные "
                             f"точки ровно на один каждая")

    def test_the_coverage_question_has_no_pattern_parser_of_its_own(self):
        """Свой разбор образца разошёлся бы с поверхностью — ЗАМЕР, не вкус.

        ⚠️ Первая редакция этой пробы утверждала «`fnmatch` не знает про `**`»
        и ПОКРАСНЕЛА: у `fnmatch` `*` переходит через разделитель пути, поэтому
        `spa_core/**/*.py` он сопоставляет как раз УСПЕШНО. Настоящее
        расхождение — ОБРАТНОЕ и идёт в ОПАСНУЮ сторону: `fnmatch` слишком
        ЩЕДР. Путь `scripts/tests/…` он объявляет накрытым образцом
        `scripts/*.py`, а `glob` (перечень самого замера) его НЕ перечисляет —
        значит своя копия разбора назвала бы путь накрытым, мера его не
        назвала бы, и контроль выдал бы ЛОЖНЫЙ род `lost`, то есть отказ на
        ВЕРНОМ состоянии. Замер выписан здесь, чтобы его перемеряли, а не
        перепечатывали.
        """
        import fnmatch
        deep = "scripts/tests/test_adr_number.py"
        self.assertTrue(fnmatch.fnmatch(deep, "scripts/*.py"),
                        "fnmatch перестал быть щедрым — замер перемерить")
        self.assertNotIn(deep, set(M.surface_files(_ROOT, ("scripts/*.py",))),
                         "поверхность замера вдруг накрыла подкаталог")
        # ⚠️ МЕРЯЕТСЯ AST, А НЕ ПОДСТРОКОЙ: мерка подстрокой краснеет НА СЕБЕ —
        # слово `fnmatch` стои́т в шапке прибора, где ОБЪЯСНЯЕТ этот самый
        # замер (дословно урок ADR-1239 п. 5). Вопрос «ввезён ли разборщик и
        # зовут ли его» разрешим, вопрос «встречается ли слово» — нет.
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        imported = {
            alias.name.split(".")[0]
            for node in ast.walk(tree) if isinstance(node, ast.Import)
            for alias in node.names
        } | {
            (node.module or "").split(".")[0]
            for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
        }
        self.assertNotIn("fnmatch", imported,
                         "в прибор ввезён свой разбор образца")
        called = {
            node.func.value.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        }
        self.assertNotIn("fnmatch", called,
                         "прибор зовёт свой разбор образца")

    def test_the_coverage_question_reads_the_measures_own_path_list(self):
        """Дверь рода спрашивает ПЕРЕЧЕНЬ замера, а не диск напрямую."""
        rod = M.control_rod("a/b.py", paths={"a/b.py"}, parsed=set(),
                            emitted=set(), root="/nonexistent")
        self.assertEqual(rod, M.CONTROL_UNREAD)
        self.assertEqual(
            M.control_rod("a/b.py", paths=set(), parsed=set(), emitted=set(),
                          root="/nonexistent"),
            M.CONTROL_ABSENT)

    def test_the_control_rods_are_five_and_named(self):
        self.assertEqual(len(M.CONTROL_RODS), 5)
        self.assertEqual(len(set(M.CONTROL_RODS)), 5)

    def test_the_report_names_a_non_empty_rod_by_its_members(self):
        """Род, в котором кто-то есть, назван ПОИМЁННО, а не одним числом.

        Число без имён не перемерить: читатель узна́ет, что вне охвата двое, и
        не узна́ет, КТО. Обратная половина — ниже: пустой род имён не печатает.
        """
        text = M.render(M.measure(_ROOT, surface=self.OTHER_SURFACE))
        self.assertIn(M.CONTROL_OUT_OF_SCOPE, text)
        for known in M.KNOWN_ADOPTION_POINTS:
            self.assertIn(known["name"], text,
                          "род непуст, а члены его не названы поимённо")

    def test_the_report_keeps_an_empty_rod_nameless(self):
        """ОБРАТНАЯ ПОЛОВИНА: пустой род печатается числом, без имён."""
        text = M.render(M.measure(_ROOT))
        self.assertIn(f"{M.CONTROL_OUT_OF_SCOPE} 0", text)
        self.assertNotIn(f"— {M.CONTROL_OUT_OF_SCOPE} [", text)

    def test_the_prober_writes_nothing_to_answer_the_coverage_question(self):
        """Вопрос об охвате НЕ ИМЕЕТ ПРАВА писать ни одного байта."""
        src = open(_SRC, encoding="utf-8").read()
        for forbidden in ("mkdtemp", "TemporaryDirectory", "makedirs"):
            self.assertNotIn(forbidden, src,
                             f"прибор только ЧИТАЕТ, а в нём {forbidden}")


class ThirdOutcome(unittest.TestCase):
    """НЕ ИЗМЕРЕНО — с названной причиной, и нулём оно не считается."""

    def test_unparsable_bytes_are_named_not_counted_as_clean(self):
        root = _tree({"scripts/axis.py": _KIND_SCENE,
                      "scripts/broken.py": "FORMS = (\n"})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["by_rod"][M.ROD_UNMEASURED], 1)
        self.assertTrue(any("НЕ РАЗОБРАНЫ" in w for w in rep["unmeasured"]))
        self.assertIn("broken.py", " ".join(rep["unmeasured"]))

    def test_an_empty_surface_input_is_refused_not_defaulted(self):
        self.assertEqual(M.main(["--surface", " , "]), M.EXIT_UNMEASURED)

    def test_an_empty_vocabulary_input_is_refused_not_defaulted(self):
        self.assertEqual(M.main(["--heading-words", " , "]),
                         M.EXIT_UNMEASURED)

    def test_the_surface_choice_is_printed_either_way(self):
        rep = M.measure(_ROOT, surface=("scripts/heading_form_census.py",),
                        surface_source="ВХОД --surface")
        self.assertIn("ВХОД", rep["surface_source"])
        self.assertIn("умолчание", M.measure(
            _ROOT, surface=("scripts/heading_form_census.py",)
        )["surface_source"])

    def test_a_dead_kinds_door_is_a_third_outcome_not_a_crash(self):
        saved = M.form_kinds_door
        M.form_kinds_door = lambda: (None, "дверь родов не ввезена (сцена)")
        try:
            rep = M.measure(_ROOT)
        finally:
            M.form_kinds_door = saved
        self.assertEqual(rep["points"], [])
        self.assertEqual(M.verdict(rep)[0], M.EXIT_UNMEASURED)
        self.assertIn("сцена", " ".join(rep["unmeasured"]))


class Shape(unittest.TestCase):
    """Свойства самого прибора."""

    def test_the_prober_is_not_its_own_subject(self):
        """ПРИБОР НЕ ВПРАВЕ НАБИРАТЬ СЛОВО СЛОВАРЯ ИДЕНТИФИКАТОРОМ.

        Замер #1577: локальная переменная `heading` делала `measure` самого
        прибора читателем-осью, и два его собственных объявления попадали в
        предмет. Это артефакт МЕРЫ, найденный чтением найденного.
        """
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        hits = sorted({
            f"{n.id}:{n.lineno}" for n in ast.walk(tree)
            if isinstance(n, ast.Name) and n.id in M.DEFAULT_HEADING_WORDS})
        args = sorted({
            f"{n.arg}:{n.lineno}" for n in ast.walk(tree)
            if isinstance(n, ast.arg) and n.arg in M.DEFAULT_HEADING_WORDS})
        self.assertEqual(hits + args, [],
                         "слово словаря набрано ИДЕНТИФИКАТОРОМ в самом "
                         "приборе — мера ослепла бы на себе")

    def test_the_prober_is_absent_from_its_own_subject_on_the_real_tree(self):
        rep = M.measure(_ROOT)
        self.assertNotIn("form_adoption_point_census.py",
                         {p["path"] for p in rep["points"]})

    def test_the_prober_only_reads(self):
        src = open(_SRC, encoding="utf-8").read()
        for forbidden in ("atomic_save", "os.remove", "shutil.rmtree",
                          "subprocess"):
            self.assertNotIn(forbidden, src,
                             f"прибор только ЧИТАЕТ, а в нём {forbidden}")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "open":
                mode = [a for a in node.args[1:2]]
                self.assertTrue(
                    mode and isinstance(mode[0], ast.Constant)
                    and mode[0].value == "r",
                    "open() без режима 'r' — прибор обязан только читать")

    def test_a_lowercase_declaration_is_no_candidate(self):
        """Акт принятия объявляется ЗАГЛАВНЫМ именем: локальная таблица в
        нижнем регистре кандидатом не является, иначе предмет вобрал бы
        каждый словарь дерева."""
        scene = _KIND_SCENE.replace("ADOPTED = (", "adopted = (")
        scene = scene.replace("return ADOPTED", "return adopted")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["candidates"], 0)
        self.assertEqual(rep["points"], [])
        self.assertTrue(M._is_set_name("ADOPTED"))
        self.assertFalse(M._is_set_name("adopted"))

    def test_a_non_collection_declaration_is_no_candidate(self):
        """Акт принятия объявляется НАБОРОМ: строка, число или вызов
        кандидатом не являются, иначе предмет вобрал бы каждую константу."""
        root = _tree({"scripts/axis.py":
                      'FORMS = "registry"\n\n\ndef classify(head):\n'
                      '    return FORMS, head\n'})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["candidates"], 0)
        self.assertEqual(rep["points"], [])

    def test_the_collection_door_is_single(self):
        """ДВЕРЬ НАБОРА ОДНА, и это измерено мутацией M24.

        Пока тот же `isinstance` стоял ДВАЖДЫ (у рода формы и у счётчика
        кандидатов), мутация любого из двух ВЫЖИВАЛА: соседний рычаг держал
        ответ. Два объявления одного утверждения суть ДВА правила.
        """
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        hits = []
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "isinstance"):
                continue
            named = {a.attr for a in ast.walk(node)
                     if isinstance(a, ast.Attribute)}
            if {"Tuple", "List", "Set", "Dict"} & named:
                hits.append(node.lineno)
        self.assertEqual(len(hits), 1,
                         f"дверей набора {len(hits)} (строки {hits}) — при двух "
                         f"рычагах на одно утверждение мутация любого выживает")

    def test_the_rods_are_five_and_named(self):
        self.assertEqual(len(M.ROD_ORDER), 5)
        self.assertEqual(len(set(M.ROD_ORDER)), 5)
        self.assertNotEqual(M.FORM_BY_KIND, M.FORM_BY_PATTERN)

    def test_the_fork_low_end_is_the_subject_and_the_high_end_adds_weak(self):
        rep = {"by_rod": {M.ROD_GATED: 2, M.ROD_UNGATED: 3, M.ROD_WEAK: 7,
                          M.ROD_NOT_A_FORM: 0, M.ROD_UNMEASURED: 0}}
        self.assertEqual(M.fork(rep), (5, 12))

    def test_the_render_names_the_fork_and_the_control(self):
        text = M.render(M.measure(_ROOT))
        self.assertIn("ВИЛКА населения", text)
        self.assertIn("ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ", text)
        self.assertIn("охват", text)
        self.assertRegex(text, r"цена: \d")

    def test_the_cli_returns_the_verdict_code(self):
        self.assertEqual(
            M.main(["--repo-root", _ROOT, "--json"]), M.EXIT_UNGATED_NAMED)


if __name__ == "__main__":
    unittest.main()
