# -*- coding: utf-8 -*-
"""Батарея прибора ССЫЛКА ВПЕРЁД ИЗ АРХИВА В КАРТОЧКУ (ADR-1329).

Каждая проба — положительный контроль на ИЗМЕРЕННОЕ состояние, а не на
описание: сцены воспроизводят аварию 21.12 (`G1280` назван в архиве и не
существует нигде) и её противоположность.

# FROZEN-DATE-OK: no-clock — у этой двери нет ни одного вопроса о свежести:
# прибор судит ПРИСУТСТВИЕ заголовка, а не возраст документа. Литеральных дат
# в сценах нет; имена архивов — ПУТИ, и дата в имени здесь часть адреса, а не
# замер времени.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBER = REPO / "scripts" / "archive_forward_reference_census.py"

#: Единственная дверь ввоза самого прибора — та же, которой его зовёт человек.
_spec = importlib.util.spec_from_file_location("_afr_census", PROBER)
afr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(afr)

DOOR, DOOR_WHY = afr._successor_door(PROBER.parent)

LIVE = "### Заказ G{n} (следующему циклу)\nтело живого заказа.\n"
STUB = "### Заказ G{n} (следующему циклу) — В АРХИВЕ\nтело снято.\n"


def card(live=(), stubs=()):
    """Текст тетради: живые заказы + заглушки."""
    parts = [STUB.format(n=n) for n in stubs]
    parts += [LIVE.format(n=n) for n in live]
    return "# карточка приказа\n\n" + "\n".join(parts)


def archive(*sentences, headings=()):
    """Текст архива: заголовки + предложения-претензии."""
    body = "\n".join(STUB.format(n=n) for n in headings)
    return "# архив\n\n" + body + "\n\n" + "\n\n".join(sentences) + "\n"


def run(archives, card_text, *, door=DOOR):
    """Зовёт вердикт на наборе `[(имя, текст)]` и тексте тетради."""
    nums = afr.headings(card_text, door) if (card_text and door) else None
    return afr.verdict([(n, t, None) for n, t in archives], nums, door=door)


class TheAccidentOf21December(unittest.TestCase):
    """Авария, ради которой дверь написана, и её противоположность."""

    CLAIM = "Живой заказ — **G1280** в карточке."

    def test_the_named_order_exists_nowhere_is_a_standing_dangling_finding(self):
        v = run([("a-12-21.md", archive(self.CLAIM))], card(live=["1279"]))
        self.assertEqual(len(v["dangling"]), 1, v)
        row = v["dangling"][0]
        self.assertEqual(row["number"], "G1280")
        self.assertEqual(row["address"], "card")
        #: Несущая половина: авария НЕ совпадает с живым номером карточки, и
        #: судись она осью совпадения — прочлась бы «о ПРОШЛОМ».
        self.assertTrue(row["standing"], "висячая ссылка обязана быть СТОЯЧЕЙ")
        self.assertTrue(afr.has_findings(v))

    def test_the_same_claim_is_clean_once_the_order_lives_in_the_card(self):
        v = run([("a-12-21.md", archive(self.CLAIM))], card(live=["1280"]))
        self.assertEqual(v["dangling"], [])
        self.assertEqual(v["misaddressed"], [])
        self.assertEqual(len(v["resolved"]), 1, v)
        self.assertTrue(v["resolved"][0]["live_at_address"])
        self.assertFalse(afr.has_findings(v))

    def test_a_stub_in_the_card_counts_as_the_addressee(self):
        """Цепь «архив → заглушка → … → живой заказ» штатна по построению."""
        v = run([("a.md", archive(self.CLAIM))],
                card(live=["1281"], stubs=["1280"]))
        self.assertEqual(len(v["resolved"]), 1, v)
        self.assertFalse(v["resolved"][0]["live_at_address"])
        self.assertFalse(afr.has_findings(v))


class DanglingIsNotMisaddressed(unittest.TestCase):
    """Два состояния «по адресу нет» РАЗНЫЕ, и склейка соврала бы непусто."""

    def test_number_found_in_another_archive_is_misaddressed_not_dangling(self):
        v = run([("a1.md", archive("Живой заказ следующему циклу — **G900** выше.")),
                 ("a2.md", archive(headings=["900"]))],
                card(live=["999"]))
        self.assertEqual(v["dangling"], [], "номер существует — висячей нет")
        self.assertEqual(len(v["misaddressed"]), 1, v)
        self.assertEqual(v["misaddressed"][0]["found_at"], ["a2.md"])

    def test_misaddressed_about_the_past_is_named_debt_not_acute(self):
        v = run([("a1.md", archive("Живой заказ следующему циклу — **G900** выше.")),
                 ("a2.md", archive(headings=["900"]))],
                card(live=["999"]))
        self.assertFalse(v["misaddressed"][0]["standing"])
        #: «о ПРОШЛОМ» — это РОД находки, а не её отмена: читателя старого
        #: архива по-прежнему посылают не туда.
        self.assertTrue(afr.has_findings(v),
                        "НЕ ТОТ АДРЕС обязан считаться находкой")

    def test_misaddressed_naming_todays_live_order_is_standing(self):
        v = run([("a1.md", archive("Живой заказ следующему циклу — **G999** выше.")),
                 ("a2.md", archive(headings=["999"]))],
                card(live=["999"]))
        self.assertEqual(len(v["misaddressed"]), 1, v)
        self.assertTrue(v["misaddressed"][0]["standing"])

    def test_self_address_resolves_against_the_same_archive(self):
        v = run([("a1.md", archive("Живой заказ следующему циклу — **G900** выше.",
                                   headings=["900"]))],
                card(live=["999"]))
        self.assertEqual(len(v["resolved"]), 1, v)
        self.assertFalse(afr.has_findings(v))


class TheAddressIsPartOfTheClaim(unittest.TestCase):
    """Адрес — часть претензии, а не догадка."""

    def test_card_address_is_read_from_the_tail(self):
        got = afr.claims(archive("Живой заказ — **G7** в карточке."), DOOR)
        self.assertEqual([(c["number"], c["address"]) for c in got],
                         [("G7", "card")])

    def test_card_address_is_read_from_the_head_in_genitive(self):
        """«живой заказ КАРТОЧКИ — G1210» — адрес стои́т ДО номера."""
        got = afr.claims(archive("живой заказ карточки — G1210."), DOOR)
        self.assertEqual([(c["number"], c["address"]) for c in got],
                         [("G1210", "card")])

    def test_self_address_words(self):
        for word in ("выше", "ниже", "сюда", "здесь"):
            got = afr.claims(archive(f"Живой заказ — **G7** {word}."), DOOR)
            self.assertEqual([c["address"] for c in got], ["self"], word)

    def test_an_unnamed_address_is_unmeasured_not_clean(self):
        v = run([("a.md", archive("Живой заказ — **G7**, он несёт пункты G1…G6."))],
                card(live=["999"]))
        self.assertEqual(len(v["address_unnamed"]), 1, v)
        self.assertEqual(v["dangling"], [])
        self.assertEqual(v["misaddressed"], [])
        self.assertFalse(afr.has_findings(v),
                         "адрес не назван — это НЕ ИЗМЕРЕНО, а не находка")

    def test_prose_naming_a_number_without_a_where_claim_is_not_a_claim(self):
        """Ось обязана отличать УТВЕРЖДЕНИЕ о месте от упоминания номера.

        ⚠️ Сцена НАРОЧНО в нижнем регистре. Первая редакция писала «ЖИВОЙ», и
        мутация «выбросить тире из формы» её ПЕРЕЖИЛА: прописную форму шаблон
        не ловил ВООБЩЕ, то есть проба проверяла регистр, а не тире.
        """
        text = archive("ни один живой заказ не тронут: G1091 объявлен живым "
                       "целиком, а живой заказ есть указание следующему циклу.")
        self.assertEqual(afr.claims(text, DOOR), [],
                         "претензией считается только форма С ТИРЕ")

    def test_the_declared_form_is_read_in_upper_case_too(self):
        """«ЖИВОЙ заказ — **G1204**» встречается в архивах живьём.

        Замер 21.12: регистронезависимость нашла ШЕСТЬ претензий, которых
        первая редакция не видела вовсе — ошибка шла в сторону ТИШИНЫ.
        """
        got = afr.claims(archive("ЖИВОЙ заказ — **G1204** в карточке."), DOOR)
        self.assertEqual([(c["number"], c["address"]) for c in got],
                         [("G1204", "card")])

    def test_the_weak_axis_is_STRICTLY_wider_than_the_declared_form(self):
        """`>=` было бы ТАВТОЛОГИЕЙ: мутация «слабая ось = счёт претензий» её
        переживает. Сцена несёт прозу, которую слабая ось обязана ВИДЕТЬ, а
        объявленная форма — НЕТ."""
        text = archive("Живой заказ — **G7** в карточке.",
                       "Ни один ЖИВОЙ заказ не тронут: G1091 объявлен живым.")
        self.assertEqual(len(afr.claims(text, DOOR)), 1)
        self.assertGreater(afr.weak_claims(text, DOOR),
                           len(afr.claims(text, DOOR)))


class ACitationIsNotAClaim(unittest.TestCase):
    """Пересказ формы предметом НЕ является (урок ADR-1283)."""

    QUOTED = ("Замер своим зовом: притязание НЕСУТ 24 (форма "
              "«ЖИВОЙ заказ — **G1213** выше»), и 2 из них ВИСЯЧИЕ.")

    def test_a_form_quoted_in_guillemets_is_its_own_kind(self):
        got = afr.claims(archive(self.QUOTED), DOOR)
        self.assertEqual([c["address"] for c in got], ["cited"], got)

    def test_a_quoted_form_is_not_a_finding_even_when_the_number_is_absent(self):
        v = run([("a.md", archive(self.QUOTED))], card(live=["999"]))
        self.assertEqual(len(v["cited"]), 1, v)
        self.assertEqual(v["dangling"], [])
        self.assertEqual(v["misaddressed"], [])
        self.assertFalse(afr.has_findings(v))

    def test_a_form_fenced_in_backticks_is_a_citation_too(self):
        got = afr.claims(archive("форма `ЖИВОЙ заказ — G1213 выше` живёт в прозе."),
                         DOOR)
        self.assertEqual([c["address"] for c in got], ["cited"], got)

    def test_an_unpaired_quote_does_not_swallow_the_rest_of_the_sentence(self):
        """Нечётная кавычка БЕЗ пары цитатой не объявляется: иначе одна
        опечатка глушила бы настоящие претензии до конца предложения."""
        #: ⚠️ Кавычка и претензия обязаны стоять в ОДНОМ предложении. Первая
        #: редакция сцены ставила точку между ними, `SENTENCE_RE` резал их на
        #: два отрезка, и мутация «кавычка закрывается концом предложения»
        #: ВЫЖИЛА: разделённые отрезки она не задевала вовсе.
        text = archive("Пометка `незакрытая, и живой заказ — **G7** в карточке.")
        got = afr.claims(text, DOOR)
        self.assertEqual([c["address"] for c in got], ["card"], got)
        self.assertEqual(afr.quoted_spans("a `b c").count((2, 6)), 0,
                         "нечётная кавычка пары НЕ образует")


class ThirdOutcomeIsDistinguishable(unittest.TestCase):
    """инв. #17: «не измерено» не выдаётся ни за «чисто», ни за находку."""

    def test_no_archives_in_scope_is_unmeasured(self):
        v = afr.verdict([], (set(), set()), door=DOOR)
        self.assertTrue(v["unmeasured"], v)
        self.assertFalse(afr.has_findings(v))

    def test_a_missing_door_is_unmeasured(self):
        v = afr.verdict([("a.md", archive("Живой заказ — **G7** в карточке."),
                          None)], (set(), set()), door=None)
        self.assertTrue(v["unmeasured"], v)
        self.assertEqual(v["claims"], 0)

    def test_an_unreadable_archive_is_unmeasured_with_a_reason(self):
        v = afr.verdict([("a.md", None, "a.md не прочитан (OSError: …)")],
                        (set(), set()), door=DOOR)
        self.assertEqual(len(v["unmeasured"]), 1, v)
        self.assertIn("не прочитан", v["unmeasured"][0])

    def test_an_unmeasured_card_is_named_and_does_not_silence_archives(self):
        v = afr.verdict([("a.md", archive("Живой заказ — **G7** в карточке."),
                          None)], None, door=DOOR,
                        card_why="тетрадь не прочитана")
        self.assertIn("тетрадь не прочитана", v["unmeasured"])
        #: Тетрадь не измерена ⇒ её номеров нет, и претензия к ней честно
        #: становится находкой ТОЛЬКО если номера нет нигде; состояние
        #: названо, а не спрятано.
        self.assertEqual(v["claims"], 1)

    def test_undecodable_bytes_are_not_an_empty_string(self, ):
        p = Path(self.__class__.__name__ + ".tmp")
        p.write_bytes(b"\xff\xfe\x00bad")
        try:
            text, why = afr.read_text(p)
        finally:
            p.unlink()
        self.assertIsNone(text)
        self.assertIn("не декодируются", why)

    def test_a_missing_file_is_not_an_empty_string(self):
        text, why = afr.read_text(Path("нет-такого-файла-никогда.md"))
        self.assertIsNone(text)
        self.assertIn("не прочитан", why)


class TheDoorIsSingle(unittest.TestCase):
    """Своей копии разбора у прибора нет — тождество мерится ``is``."""

    def test_the_heading_patterns_are_the_very_objects_of_the_neighbours(self):
        self.assertIsNotNone(DOOR, DOOR_WHY)
        succ = importlib.util.module_from_spec(
            importlib.util.spec_from_file_location(
                "_succ_check", PROBER.parent / afr.SUCCESSOR_CENSUS_REL))
        succ.__loader__.exec_module(succ)
        for attr in ("ANY_ORDER_RE", "SENTENCE_RE", "LIVE_CLAIM_RE"):
            self.assertEqual(getattr(DOOR, attr).pattern,
                             getattr(succ, attr).pattern, attr)
        collision, _why = succ._order_door(PROBER.parent)
        self.assertIs(DOOR.LIVE_ORDER_RE, collision.LIVE_ORDER_RE)

    def test_a_door_without_the_parsing_is_refused_by_name(self):
        mod, why = afr._successor_door(Path("/нет/такого/каталога"))
        self.assertIsNone(mod)
        self.assertIn("НЕ ИЗМЕРЕН", why)

    def test_a_tree_with_the_successor_door_but_WITHOUT_the_live_form_is_refused(self):
        """ДЫРА СЦЕН, найденная мутацией: дерево, где ПЕРВАЯ дверь есть, а
        ВТОРОЙ (живая форма, ADR-1220) нет. Ранний отказ выше по пути
        переписывал бы эту сцену, и «молча принять половину двери» осталось бы
        неизмеренным.
        """
        import shutil
        half = Path("half-door-tree")
        half.mkdir(exist_ok=True)
        shutil.copy(PROBER.parent / afr.SUCCESSOR_CENSUS_REL,
                    half / afr.SUCCESSOR_CENSUS_REL)
        try:
            self.assertFalse(
                (half / "order_heading_collision_census.py").exists(),
                "сцена обязана быть БЕЗ двери живой формы")
            mod, why = afr._successor_door(half)
            self.assertIsNone(mod, "половина двери принята МОЛЧА")
            self.assertIn("НЕ ИЗМЕРЕН", why)
        finally:
            shutil.rmtree(half)


class TheProberOnlyReads(unittest.TestCase):
    """«только читает» — утверждение о БАЙТАХ прибора, и мерится оно AST.

    Мерка подстрокой здесь краснела бы на себе: слова `subprocess` и `data/`
    стоят в этом самом докстринге и в докстринге прибора, где ОБЪЯСНЯЮТ меру.
    """

    def _tree(self):
        import ast
        return ast.parse(PROBER.read_text(encoding="utf-8"))

    def test_the_prober_imports_no_process_and_no_git_door(self):
        import ast
        forbidden = {"subprocess", "os", "shutil"}
        got = set()
        for node in ast.walk(self._tree()):
            if isinstance(node, ast.Import):
                got |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                got.add(node.module.split(".")[0])
        self.assertEqual(got & forbidden, set(),
                         f"прибор ввозит {got & forbidden} — он перестал "
                         f"только читать")

    def test_the_prober_opens_nothing_for_writing(self):
        import ast
        writers = {"write_text", "write_bytes", "mkdir", "unlink", "rename"}
        found = [node.func.attr for node in ast.walk(self._tree())
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)
                 and node.func.attr in writers]
        self.assertEqual(found, [], f"прибор пишет: {found}")


class ExitCodes(unittest.TestCase):
    """0 — чисто · 1 — находки · 2 — находок нет И что-то НЕ ИЗМЕРЕНО."""

    def _tree(self, name, archives, card_text):
        root = Path(self.id().split(".")[-1] + "-" + name)
        (root / "docs" / "journal").mkdir(parents=True, exist_ok=True)
        (root / "nimbalyst-local" / "tracker").mkdir(parents=True,
                                                     exist_ok=True)
        for fname, text in archives:
            (root / "docs" / "journal" / fname).write_text(text,
                                                           encoding="utf-8")
        (root / "nimbalyst-local" / "tracker" /
         Path(afr.NOTEBOOK_REL).name).write_text(card_text, encoding="utf-8")
        return root

    def _run(self, root):
        return subprocess.run(
            [sys.executable, str(PROBER), "--repo-root", str(root.resolve())],
            capture_output=True, text=True)

    def test_clean_tree_exits_zero(self):
        root = self._tree("clean",
                          [("CARD-archive-a.md",
                            archive("Живой заказ — **G7** в карточке."))],
                          card(live=["7"]))
        got = self._run(root)
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)

    def test_a_finding_exits_one(self):
        root = self._tree("finding",
                          [("CARD-archive-a.md",
                            archive("Живой заказ — **G7** в карточке."))],
                          card(live=["8"]))
        got = self._run(root)
        self.assertEqual(got.returncode, 1, got.stdout + got.stderr)
        self.assertIn("ВИСЯЧАЯ ССЫЛКА", got.stdout)

    def test_unmeasured_without_findings_exits_two(self):
        root = self._tree("unmeasured",
                          [("CARD-archive-a.md",
                            archive("Живой заказ — **G7**, он несёт пункты G1."))],
                          card(live=["7"]))
        got = self._run(root)
        self.assertEqual(got.returncode, 2, got.stdout + got.stderr)

    def test_no_archive_in_scope_exits_two_and_says_why(self):
        root = self._tree("noarch", [], card(live=["7"]))
        got = self._run(root)
        self.assertEqual(got.returncode, 2, got.stdout + got.stderr)
        self.assertIn("НЕ ИЗМЕРЕНО", got.stdout)

    def test_the_scope_is_an_input_and_the_choice_is_printed(self):
        root = self._tree("scope",
                          [("CARD-archive-a.md",
                            archive("Живой заказ — **G7** в карточке."))],
                          card(live=["7"]))
        got = self._run(root)
        self.assertIn("(умолчание)", got.stdout)
        named = subprocess.run(
            [sys.executable, str(PROBER), "--repo-root", str(root.resolve()),
             "--archive-glob", "docs/journal/CARD-archive-*.md"],
            capture_output=True, text=True)
        self.assertIn("(вход)", named.stdout)
        self.assertEqual(named.returncode, 0, named.stdout + named.stderr)

    def test_a_card_without_any_order_heading_is_unmeasured(self):
        """⚠️ Утверждать «в выводе есть НЕ ИЗМЕРЕНО» ТАВТОЛОГИЧНО: ярлык стои́т
        в строке про неназванный адрес ВСЕГДА. Мутация «тетрадь без заголовков
        считается измеренной пустотой» это и пережила. Спрашивать надо ПРИЧИНУ.
        """
        root = self._tree("nocard",
                          [("CARD-archive-a.md",
                            archive("Живой заказ — **G7** в карточке."))],
                          "# карточка без единого заголовка заказа\n")
        got = self._run(root)
        self.assertIn("ни одного заголовка", got.stdout,
                      "причина «что ЯВЛЯЕТСЯ заказом» обязана быть НАЗВАНА")
        self.assertNotEqual(got.returncode, 0, got.stdout)


if __name__ == "__main__":
    unittest.main()
