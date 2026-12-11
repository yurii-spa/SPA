# -*- coding: utf-8 -*-
"""Прибор ADR-1243 — ЦЕПЬ ПРЕЕМНИКОВ В ТЕТРАДИ.

Авария, которую воспроизводит батарея (10.12, цикл #1404 → найдено #1406,
записано в заказ G1194 п. 3): мёртвая сессия сняла тело заказа в архив и НЕ
НАПИСАЛА замену. Заглушка ``G1193`` объявляла «Живой заказ — G1194 ниже», а
``### Заказ G1194`` в карточке не существовало — ``grep`` давал **0**, и
карточка приказа осталась БЕЗ ЕДИНОГО живого заказа. Прибор ADR-1220 вышел
тогда кодом **0** и был ПРАВ: он судит КРАТНОСТЬ и ТЕЛО, а не СУЩЕСТВОВАНИЕ
адресата ссылки.

Сцены собраны из НАСТОЯЩИХ формулировок живой тетради (замер 11.12 на
``origin/main`` ``f9ea21f3e``), а не выдуманы: «Живой заказ — **G1199**
ниже», «Живые пункты несёт заказ **G1187**», «Живые пункты перенесены в заказ
**G1124**», «**Коллизия G1060 НЕ ТРОНУТА.** Живые пункты перенесены в
`### Заказ G1149`».

Времени в тестах нет; номеров процессов нет; git-окружения нет вовсе — прибор
читает ТЕКСТ. Живое дерево не трогается: сцены живут в строках и в одноразовом
каталоге.
"""
import ast
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
CENSUS = _ROOT / "scripts" / "order_successor_reference_census.py"
NEIGHBOUR = _ROOT / "scripts" / "order_heading_collision_census.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def census():
    return _load(CENSUS, "_successors_1243")


def _door(mod):
    door, why = mod._order_door(CENSUS.parent)
    assert door is not None, why
    return door


def _v(mod, text):
    return mod.verdict(text, source="<сцена>", door=_door(mod))


LIVE = "### Заказ G1199 (следующему циклу)\n\nЖивой заказ пишется здесь.\n"

#: Сторона «ДО» аварии 10.12: заглушка G1193 называет G1194, и G1194 ЕСТЬ.
BEFORE_1404 = (
    "# Карточка приказа\n\n"
    "### Заказ G1193 — В АРХИВЕ\n\n"
    "Тело снято ПОБАЙТОВО в архив. Живой заказ — G1194 ниже.\n\n"
    "### Заказ G1194 (следующему циклу)\n\n"
    "1. Мерить приборами.\n"
)

#: Сторона «ПОСЛЕ»: тело G1194 уехало в архив, замены НЕ НАПИСАНО.
AFTER_1404 = (
    "# Карточка приказа\n\n"
    "### Заказ G1193 — В АРХИВЕ\n\n"
    "Тело снято ПОБАЙТОВО в архив. Живой заказ — G1194 ниже.\n"
)


class TheSceneIsRealBeforeAnythingIsJudged(unittest.TestCase):
    """Предпосылка батареи ИЗМЕРЕНА, а не объявлена."""

    def setUp(self):
        self.m = census()

    def test_the_before_side_has_the_successor(self):
        self.assertEqual(_v(self.m, BEFORE_1404)["dangling"], [],
                         "иначе сцена изображала бы не ОБРЫВ")

    def test_the_before_side_has_a_live_order(self):
        self.assertFalse(_v(self.m, BEFORE_1404)["orphaned"])

    def test_the_after_side_loses_it(self):
        v = _v(self.m, AFTER_1404)
        self.assertEqual([(r["number"], r["missing"]) for r in v["dangling"]],
                         [("G1193", ["G1194"])])

    def test_the_heading_count_is_mute_on_this_pair(self):
        """Ось СЧЁТА заголовков обрыв не видит — у неё ДРУГОЙ вопрос."""
        before, after = _v(self.m, BEFORE_1404), _v(self.m, AFTER_1404)
        self.assertEqual(before["headings"], 2)
        self.assertEqual(after["headings"], 1)
        #: Счёт УПАЛ — но он падает и от честного архивирования, поэтому
        #: отличить им обрыв от нормы нельзя: ниже сцена, где он НЕ меняется.
        shrunk = AFTER_1404 + "\n### Заказ G1194 (следующему циклу)\n\nесть.\n"
        self.assertEqual(_v(self.m, shrunk)["headings"], 2)
        self.assertEqual(_v(self.m, shrunk)["dangling"], [])

    def test_the_neighbour_door_is_the_one_that_parses_headings(self):
        """`LIVE_ORDER_RE` берётся У СОСЕДА, своей копии в приборе нет."""
        tree = ast.parse(CENSUS.read_text(encoding="utf-8"))
        literals = {n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertNotIn(r"^### Заказ (G\d+) \(следующему циклу\)[ \t]*$",
                         literals,
                         "форма живого заказа объявлена ВТОРОЙ раз — у соседа "
                         "ADR-1220 копия")
        #: И разбор обязан ИДТИ через ввезённую дверь, а не просто «не
        #: объявлять своего». Сверка объектов на тождество здесь мерой не
        #: является: `assertIs(door.LIVE_ORDER_RE, door.LIVE_ORDER_RE)` —
        #: тавтология, которую пережила бы любая мутация. Поэтому AST.
        fn = next(n for n in ast.walk(ast.parse(
            CENSUS.read_text(encoding="utf-8")))
            if isinstance(n, ast.FunctionDef) and n.name == "stub_blocks")
        used = {ast.unparse(n) for n in ast.walk(fn)
                if isinstance(n, ast.Attribute)}
        self.assertIn("door.LIVE_ORDER_RE", used,
                      "живую форму обязан судить СОСЕД")
        self.assertIn("door._NEXT_HEADING_RE", used,
                      "границу тела обязан резать СОСЕД (РЕШЁТКИ И ПРОБЕЛ)")
        self.assertIn("LIVE_ORDER_RE",
                      dir(_load(NEIGHBOUR, "_nb_1243_probe")),
                      "дверь соседа обязана существовать под этим именем")


class TheSubjectIsAMissingHeadingNotANonLiveOne(unittest.TestCase):
    """Цепь «заглушка → заглушка → живой заказ» ШТАТНА и находкой не является."""

    def setUp(self):
        self.m = census()

    def test_a_successor_that_is_itself_a_stub_resolves(self):
        text = ("### Заказ G1197 — В АРХИВЕ\n\nЖивой заказ — **G1198** ниже.\n\n"
                "### Заказ G1198 — В АРХИВЕ\n\nЖивой заказ — **G1199** ниже.\n\n"
                + LIVE)
        v = _v(self.m, text)
        self.assertEqual(v["dangling"], [],
                         "адресат в форме ЗАГЛУШКИ прослеживается дальше — "
                         "требуй живой формы, и находкой стала бы ВЕРНАЯ "
                         "работа цикла")
        self.assertEqual(len(v["resolved"]), 2)

    def test_a_successor_with_no_heading_at_all_is_the_finding(self):
        text = ("### Заказ G1197 — В АРХИВЕ\n\nЖивой заказ — **G1198** ниже.\n\n"
                + LIVE)
        self.assertEqual([r["missing"] for r in _v(self.m, text)["dangling"]],
                         [["G1198"]])


class ClaimParsingErrsTowardsSilenceNotTowardsAFalseFinding(unittest.TestCase):
    """Непустой неверный ответ опаснее пустого — поэтому эти контроли."""

    def setUp(self):
        self.m = census()

    def test_asterisks_after_a_period_do_not_glue_two_sentences(self):
        """Настоящая форма G1148: первая её редакция дала ЛОЖНУЮ находку.

        «**Коллизия G1060 НЕ ТРОНУТА.** Живые пункты перенесены в `### Заказ
        G1149`» — `G1060` есть заметка о КОЛЛИЗИИ, а не преемник, и зачесть
        её значило бы объявить обрыв там, где ссылки нет.
        """
        text = ("### Заказ G1148 — В АРХИВЕ\n\n"
                "**Коллизия G1060 НЕ ТРОНУТА.** Живые пункты перенесены в "
                "`### Заказ G1149`.\n\n"
                "### Заказ G1149 — В АРХИВЕ\n\nЖивой заказ — G1199 ниже.\n\n"
                + LIVE)
        v = _v(self.m, text)
        self.assertEqual(v["dangling"], [],
                         "G1060 попал в притязание — склейка по `**` вернулась")
        self.assertEqual(
            self.m.claimed_successors(
                "**Коллизия G1060 НЕ ТРОНУТА.** Живые пункты перенесены в "
                "`### Заказ G1149`.", "G1148"), ["G1149"])

    def test_a_self_reference_is_not_a_claim(self):
        """«Последний живой пункт G1062» — речь о СЕБЕ (настоящая форма)."""
        self.assertEqual(
            self.m.claimed_successors("Последний живой пункт G1062 снят.",
                                      "G1062"), [])

    def test_a_number_without_the_live_anchor_is_not_a_claim(self):
        """«Снял цикл #1327 порядком G1059 п. 6» — это ПОРЯДОК, не преемник."""
        self.assertEqual(
            self.m.claimed_successors(
                "Снял цикл #1327 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ.",
                "G1130"), [])

    def test_a_stub_naming_nobody_is_a_named_kind_not_a_finding(self):
        text = ("### Заказ G1164 — В АРХИВЕ\n\n"
                "Перенесён ПОБАЙТОВО в архив.\n\n" + LIVE)
        v = _v(self.m, text)
        self.assertEqual(v["dangling"], [])
        self.assertEqual([r["number"] for r in v["no_claim"]], ["G1164"])
        self.assertFalse(self.m.has_findings(v))

    def test_a_partially_resolved_claim_names_only_the_missing_one(self):
        """Настоящая форма G1118: «несут заказы G1120 и G1119», есть один."""
        text = ("### Заказ G1118 — В АРХИВЕ\n\n"
                "Живые пункты несут заказы **G1120** и **G1119**.\n\n"
                "### Заказ G1119 — В АРХИВЕ\n\nЖивой заказ — G1199.\n\n" + LIVE)
        v = _v(self.m, text)
        self.assertEqual([(r["number"], r["claimed"], r["missing"])
                          for r in v["dangling"]],
                         [("G1118", ["G1120", "G1119"], ["G1120"])])

    def test_a_cycle_number_at_line_start_does_not_cut_the_body(self):
        """Дефект соседа, взятый ДОСЛОВНО, оборвал бы тело на `#1384`.

        Заголовок есть РЕШЁТКИ И ПРОБЕЛ; правило `^#` увело бы притязание за
        границу тела, и обрыв молча стал бы родом «преемник не назван».
        """
        text = ("### Заказ G1182 — В АРХИВЕ\n\n"
                "#1384 снял тело ПОБАЙТОВО.\n\n"
                "Живой заказ — **G1183** ниже.\n\n" + LIVE)
        v = _v(self.m, text)
        self.assertEqual([r["missing"] for r in v["dangling"]], [["G1183"]],
                         "тело оборвалось на номере цикла — притязание "
                         "потеряно, и обрыв стал тишиной")


class TheOrphanAxisIsItsOwn(unittest.TestCase):
    """Сиротство не схлопывается в обрыв: это ДВЕ разные беды одного дня."""

    def setUp(self):
        self.m = census()

    def test_a_notebook_with_stubs_and_no_live_order_is_orphaned(self):
        v = _v(self.m, AFTER_1404)
        self.assertTrue(v["orphaned"])
        self.assertTrue(self.m.has_findings(v))

    def test_orphaned_is_possible_without_any_dangling_claim(self):
        """Сцена изображает ТОЛЬКО сиротство — и она ОБЯЗАНА быть находкой.

        Без последней строки мутация «`has_findings` забыла про сиротство»
        ВЫЖИВАЛА: единственная сцена, где `has_findings` спрашивали, несла
        ОБЕ беды сразу, и ответ «находка» давал обрыв (замер #1411, M7).
        """
        text = ("### Заказ G1164 — В АРХИВЕ\n\nПеренесён ПОБАЙТОВО.\n")
        v = _v(self.m, text)
        self.assertEqual(v["dangling"], [], "сцена изображает ТОЛЬКО сиротство")
        self.assertTrue(v["orphaned"])
        self.assertTrue(self.m.has_findings(v),
                        "сиротство без обрыва перестало быть находкой")

    def test_a_live_order_present_clears_the_orphan_axis(self):
        self.assertFalse(_v(self.m, BEFORE_1404 + LIVE)["orphaned"])


class AbsentObservationIsItsOwnThirdOutcome(unittest.TestCase):
    """Инв. #17: «не измерено» ни нулём, ни находкой не является."""

    def setUp(self):
        self.m = census()

    def test_unreadable_text_is_unmeasured_not_clean(self):
        v = self.m.verdict(None, source="<нет>", door=_door(self.m))
        self.assertIn("не прочитан", v["unmeasured"])
        self.assertEqual(v["headings"], None)
        self.assertFalse(self.m.has_findings(v))

    def test_a_text_without_any_order_heading_is_unmeasured(self):
        v = _v(self.m, "# Обычная карточка\n\nникаких заказов.\n")
        self.assertEqual(v["headings"], 0)
        self.assertIn("НЕ ИЗМЕРЕНО", v["unmeasured"])
        self.assertFalse(v["orphaned"],
                         "«заказов нет вовсе» и «тетрадь осиротела» — РАЗНЫЕ "
                         "состояния, и склеить их нельзя")

    def test_a_missing_neighbour_door_is_unmeasured_with_a_reason(self):
        tmp = Path(tempfile.mkdtemp(prefix="succ1243_"))
        try:
            shutil.copy2(CENSUS, tmp / CENSUS.name)      # соседа НЕ копируем
            lone = _load(tmp / CENSUS.name, "_lone_1243")
            door, why = lone._order_door(tmp)
            self.assertIsNone(door)
            self.assertIn("НЕ ИЗМЕРЕНА", why)
            v = lone.verdict(BEFORE_1404, source="<сцена>", door=None)
            self.assertIn("НЕ ИЗМЕРЕНА", v["unmeasured"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_neighbour_without_the_parse_names_is_unmeasured(self):
        tmp = Path(tempfile.mkdtemp(prefix="succ1243b_"))
        try:
            shutil.copy2(CENSUS, tmp / CENSUS.name)
            (tmp / NEIGHBOUR.name).write_text("# пусто\n", encoding="utf-8")
            lone = _load(tmp / CENSUS.name, "_lone2_1243")
            door, why = lone._order_door(tmp)
            self.assertIsNone(door)
            self.assertIn("LIVE_ORDER_RE", why)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_neighbour_without_the_body_boundary_is_unmeasured(self):
        """Обе двери соседа ОБЯЗАТЕЛЬНЫ, и спрашиваются они ПОРОЗНЬ.

        Сцена подаёт соседа, у которого `LIVE_ORDER_RE` ЕСТЬ, а границы тела
        НЕТ: без этой сцены мутация «спрашивать только первую дверь» выжила бы
        — проверка существовала бы и предмета не видела.
        """
        tmp = Path(tempfile.mkdtemp(prefix="succ1243e_"))
        try:
            shutil.copy2(CENSUS, tmp / CENSUS.name)
            (tmp / NEIGHBOUR.name).write_text(
                "import re\nLIVE_ORDER_RE = re.compile('x')\n",
                encoding="utf-8")
            lone = _load(tmp / CENSUS.name, "_lone3_1243")
            door, why = lone._order_door(tmp)
            self.assertIsNone(door)
            self.assertIn("_NEXT_HEADING_RE", why)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_undecodable_bytes_are_unmeasured_not_empty(self):
        tmp = Path(tempfile.mkdtemp(prefix="succ1243c_"))
        try:
            card = tmp / "card.md"
            card.write_bytes(b"### \xff\xfe\x00 not utf-8")
            text, why = self.m.read_card(card)
            self.assertIsNone(text)
            self.assertIn("не декодируются", why)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TheExitCodeAnswersTheRightQuestion(unittest.TestCase):
    """Находка старше «не измерено»: читатель `$?` не вправе её потерять."""

    def setUp(self):
        self.m = census()
        self.tmp = Path(tempfile.mkdtemp(prefix="succ1243d_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _card(self, name, text):
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_clean_is_zero(self):
        self.assertEqual(
            self.m.main(["--card", self._card("a.md", BEFORE_1404)]), 0)

    def test_a_finding_is_one(self):
        self.assertEqual(
            self.m.main(["--card", self._card("b.md", AFTER_1404)]), 1)

    def test_unmeasured_alone_is_two(self):
        self.assertEqual(self.m.main(["--card", str(self.tmp / "нет.md")]), 2)

    def test_a_finding_beside_unmeasured_is_still_one(self):
        """Иначе шесть измеренных обрывов исчезли бы за кодом «не измерено»."""
        self.assertEqual(
            self.m.main(["--card", self._card("c.md", AFTER_1404),
                         "--card", str(self.tmp / "нет.md")]), 1)

    def test_the_json_mode_answers_the_same(self):
        self.assertEqual(
            self.m.main(["--json", "--card",
                         self._card("d.md", AFTER_1404)]), 1)


class TheDefaultScopeReachesTheRealNotebook(unittest.TestCase):
    """Охват — ВХОД, но УМОЛЧАНИЕ обязано доставать живую тетрадь.

    Числа живой тетради здесь НЕ закрепляются: замер есть замер, и тест,
    зафиксировавший «обрывов шесть», краснел бы от ПОЧИНКИ. Закрепляется
    ИЗМЕРИМОСТЬ: тетрадь найдена, заголовки разобраны, «не измерено» нет.
    """

    def test_the_notebook_is_measurable_in_this_tree(self):
        m = census()
        card = _ROOT / m.NOTEBOOK_REL
        if not card.exists():
            self.skipTest(f"тетради нет в этом дереве: {card} — утверждение "
                          f"НЕ ИЗМЕРЕНО")
        text, why = m.read_card(card)
        self.assertIsNone(why, why)
        v = m.verdict(text, source=str(card), door=_door(m))
        self.assertIsNone(v["unmeasured"])
        self.assertGreater(v["headings"], 0)
        self.assertEqual(v["headings"],
                         v["live"] + len(v["dangling"]) + len(v["resolved"])
                         + len(v["no_claim"]),
                         "роды обязаны покрывать ВСЕ заголовки без остатка")


if __name__ == "__main__":
    unittest.main()
