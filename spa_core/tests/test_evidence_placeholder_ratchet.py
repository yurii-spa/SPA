#!/usr/bin/env python3
"""Храповик класса «ЗАГЛУШКА в позиции доказательства» (ADR-1238).

Каждая сцена воспроизводит настоящую аварию 2026-12-10. Цикл #1405 написал в
`docs/journal/2026-W50.md` строку «**Мутационный прогон #1405 — полный лог**», открыл под ней
блок и умер, не дописав его: в блоке осталась ОДИНОКАЯ строка-заглушка. На этом логе стояла
ВСЯ приёмка ADR-1237 («объявлено 17 мутаций»), и байты уехали бы на `origin/main` с прозой
«полный лог» о числе, которого никто не измерял. Нашёл и перемерил цикл #1406 шагом 0a.

**Ни один сосед этого не сказал, и каждый — ВЕРНО:** слепок байтов (ADR-774) сверил заглушку
с заглушкой · гейт разбора (ADR-886/1200) молчит верно, `*.md` не объявлял себя Python ·
колонка реестра (ADR-889), строка доски (ADR-1060), перепись (ADR-1073), свежесть ссылки
(ADR-1112) и двойник заголовка (ADR-1220) спрашивают другие проекции · `check_change_evidence`
судит НАЛИЧИЕ записи об изменении, а не то, что́ внутри блока.

**Замер населения (2026-12-11, цикл #1406, своим зовом):** поверхность `docs/journal` +
`docs/decisions`, 1137 файлов, форма «одинокая строка» — находок **1**, и ровно та авария.
После починки — **0**, поэтому база храповика стоит на нуле. База может только уменьшаться, и
дописывать в неё, чтобы погасить падение, ЗАПРЕЩЕНО (инв. #16).

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна сцена не судит о свежести, часы не
# читаются ни родителем, ни ребёнком, литеральных дат в сравнениях нет.
"""

import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DOOR = Path(__file__).resolve().parent / "_evidence_placeholder.py"


def _load():
    spec = importlib.util.spec_from_file_location("_evidence_placeholder_door", DOOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


D = _load()

#: Объявленная поверхность храповика. Это ЗАМЕР охвата, а не выбор двери: за её пределами
#: население класса НЕ ИЗМЕРЕНО и нулём это не считается.
SURFACE = (REPO / "docs" / "journal", REPO / "docs" / "decisions")

#: База храповика: находок на объявленной поверхности. Может только УМЕНЬШАТЬСЯ.
BASELINE = 0


def _incident_shape(root: Path) -> Path:
    """Дословная форма аварии 10.12: проза называет блок полным, в блоке — заглушка."""
    p = root / "2026-W50.md"
    p.write_text(
        "## Цикл #1405\n\n"
        "**Мутационный прогон #1405 — полный лог** (дерево `c1405mut2`, драйвер вне его):\n\n"
        "```\n"
        f"{D.INCIDENT_TOKEN}\n"
        "```\n\n"
        "**Шаги цикла.** 0a код 1 · 1д код 1 «НОВЫХ НЕТ».\n"
    )
    return p


class TheLiveSurfaceCarriesNoPlaceholder(unittest.TestCase):
    """Храповик: на объявленной поверхности заглушек в позиции доказательства НЕТ."""

    def test_the_declared_surface_is_at_or_below_the_baseline(self):
        findings, scanned, unmeasured = D.scan(SURFACE)
        self.assertEqual(
            unmeasured, [],
            "ответа о классе НЕТ: поверхность не измерена — " + " · ".join(unmeasured))
        self.assertGreater(scanned, 0, "«ноль файлов» никогда не выдаётся за «чисто»")
        self.assertLessEqual(
            len(findings), BASELINE,
            "ЗАГЛУШКА в позиции доказательства — проза объявит блок логом, а числа в нём нет:\n"
            + "\n".join(f"  {f}:{i}: {s}" for f, i, s in findings)
            + "\nЧинить ЗАМЕРОМ (дописать настоящий лог), а не дописыванием файла в базу (инв. #16).")

    def test_the_baseline_may_only_shrink(self):
        findings, _, unmeasured = D.scan(SURFACE)
        self.assertEqual(unmeasured, [])
        self.assertGreaterEqual(
            BASELINE, len(findings),
            "база храповика ниже замера — её подняли, а это запрещено (инв. #16)")


class ThePositiveControlReplaysTheRealFailure(unittest.TestCase):
    """Проверка, никогда не видевшая настоящей поломки, — украшение."""

    def test_the_incident_shape_is_found(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "journal"
            root.mkdir()
            path = _incident_shape(root)
            findings, scanned, unmeasured = D.scan([root])
            self.assertEqual(unmeasured, [])
            self.assertEqual(scanned, 1)
            self.assertEqual(len(findings), 1, "авария 10.12 обязана находиться")
            self.assertEqual(findings[0][0], str(path))
            self.assertEqual(findings[0][2], D.INCIDENT_TOKEN)
            #: НОМЕР СТРОКИ — часть адреса находки, а не украшение: без него читатель
            #: не знает, ГДЕ чинить, и мутация «адрес теряет строку» выжила бы.
            expected = path.read_text().split("\n").index(D.INCIDENT_TOKEN) + 1
            self.assertEqual(findings[0][1], expected)

    def test_two_placeholders_in_one_file_are_both_reported(self):
        """Мутация «остановиться на первой находке в файле» различима только ДВУМЯ.

        Дыра найдена при ПРОЕКТИРОВАНИИ мутаций: все прочие сцены кладут ровно одну
        заглушку на файл, и `break` после первой выжил бы по построению.
        """
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "journal"
            root.mkdir()
            (root / "a.md").write_text(
                "# лог\n\n```\nMUTLOG_PLACEHOLDER\n```\n\n```\nTODO_FILL\n```\n")
            (root / "b.md").write_text("```\nXXX_FILL\n```\n")
            findings, scanned, unmeasured = D.scan([root])
            self.assertEqual(unmeasured, [])
            self.assertEqual(scanned, 2)
            self.assertEqual(
                sorted((Path(f).name, s) for f, _, s in findings),
                [("a.md", "MUTLOG_PLACEHOLDER"), ("a.md", "TODO_FILL"),
                 ("b.md", "XXX_FILL")],
                "находки обязаны перечисляться ВСЕ — и в файле, и по файлам")

    def test_the_same_file_with_a_real_log_is_clean(self):
        """Обратная половина: починка ЗАМЕРОМ гасит находку, и это ИЗМЕРЕННЫЙ ноль."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "journal"
            root.mkdir()
            path = _incident_shape(root)
            path.write_text(path.read_text().replace(
                D.INCIDENT_TOKEN,
                "[M01 отказ снят целиком] УБИТА :: 2 failed, 21 passed in 89.93s\n"
                "ИТОГ: объявлено 17 · применено 17 · убито 17 · выжило 0"))
            findings, scanned, unmeasured = D.scan([root])
            self.assertEqual((findings, scanned, unmeasured), ([], 1, []))


class ProseIsNotJudged(unittest.TestCase):
    """Рассказ о классе не имеет права краснить сторожа этого класса."""

    def test_an_inline_mention_is_not_a_finding(self):
        self.assertFalse(D.is_placeholder_line(
            f"в блоке стоял токен `{D.INCIDENT_TOKEN}` вместо лога"))
        self.assertFalse(D.is_placeholder_line(
            f"**Находка:** {D.INCIDENT_TOKEN} — заглушка в позиции доказательства."))

    def test_this_guard_and_its_adr_do_not_redden_the_surface(self):
        """Сцена-предохранитель: мои же байты лежат на объявленной поверхности."""
        findings, _, unmeasured = D.scan(SURFACE)
        self.assertEqual(unmeasured, [])
        self.assertEqual(
            [f for f in findings if "ADR-1238" in f[0]], [],
            "ADR, рассказывающий о заглушке, сам стал находкой — форма мерки слишком широка")

    def test_a_lone_token_without_a_placeholder_mark_is_not_a_finding(self):
        self.assertFalse(D.is_placeholder_line("CRITICAL"))
        self.assertFalse(D.is_placeholder_line("BRANCH_OPEN"))
        self.assertFalse(D.is_placeholder_line("SHELF_NOT_DELIVERED"))


class TheMarkListHasItsOwnControl(unittest.TestCase):
    """Разрешённый СПИСОК мутацией не судится — у него обязан быть свой сторож."""

    def test_the_incident_token_is_recognised_by_the_declared_marks(self):
        self.assertTrue(any(m in D.INCIDENT_TOKEN for m in D.PLACEHOLDER_MARKS),
                        "перечень признаков не опознаёт токен настоящей аварии")

    def test_an_emptied_mark_list_stops_recognising_the_incident(self):
        """Сужение перечня ВИДНО: пустой перечень перестаёт видеть аварию."""
        saved = D.PLACEHOLDER_MARKS
        try:
            D.PLACEHOLDER_MARKS = ()
            self.assertFalse(D.is_placeholder_line(D.INCIDENT_TOKEN))
        finally:
            D.PLACEHOLDER_MARKS = saved
        self.assertTrue(D.is_placeholder_line(D.INCIDENT_TOKEN),
                        "возврат подмены не состоялся — соседу по процессу досталась бы она")


class TheThirdOutcomeIsNamedAndNeverClean(unittest.TestCase):
    """Инв. #17: «не измерено» обязано быть отличимо от «измерено и равно нулю»."""

    def test_a_root_that_is_not_a_directory_is_unmeasured_with_a_cause(self):
        with tempfile.TemporaryDirectory() as td:
            not_a_dir = Path(td) / "file.md"
            not_a_dir.write_text("# не каталог\n")
            findings, scanned, unmeasured = D.scan([not_a_dir])
            self.assertEqual(findings, [])
            self.assertEqual(scanned, 0)
            self.assertEqual(len(unmeasured), 1)
            self.assertIn("не каталог", unmeasured[0])
            self.assertIn(str(not_a_dir), unmeasured[0])

    def test_an_empty_surface_is_unmeasured_not_clean(self):
        findings, scanned, unmeasured = D.scan([])
        self.assertEqual((findings, scanned), ([], 0))
        self.assertTrue(unmeasured, "пустая поверхность выданная за «чисто» и есть дефект")
        self.assertIn("корней не подано", unmeasured[0])

    def test_a_root_without_matching_files_is_unmeasured_not_clean(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "journal"
            root.mkdir()
            (root / "note.txt").write_text(D.INCIDENT_TOKEN + "\n")
            findings, scanned, unmeasured = D.scan([root])
            self.assertEqual((findings, scanned), ([], 0))
            self.assertEqual(len(unmeasured), 1)
            self.assertIn("ни одного файла по образцу", unmeasured[0])

    def test_unreadable_bytes_are_unmeasured_and_the_readable_ones_still_answer(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "journal"
            root.mkdir()
            good = _incident_shape(root)
            bad = root / "zz_broken.md"
            bad.write_bytes(b"\xff\xfe\x00\x00 \xc3\x28 not utf-8")
            findings, scanned, unmeasured = D.scan([root])
            self.assertEqual(len(unmeasured), 1, "нечитаемые байты обязаны быть НАЗВАНЫ")
            self.assertIn(str(bad), unmeasured[0])
            self.assertIn("байты не прочитаны", unmeasured[0])
            self.assertEqual(scanned, 1, "читаемый файл всё равно измерен")
            self.assertEqual([f[0] for f in findings], [str(good)])


class TheDoorIsTheOnlyOne(unittest.TestCase):
    """Одно имя — один объект: у сторожа нет своей копии разбора."""

    def test_the_guard_imports_the_door_and_keeps_no_copy(self):
        """Мерить ЗОВЫ по AST, а не вхождение слова.

        Первая редакция этой сцены спрашивала `"re.compile" not in src` — и нашла
        СОБСТВЕННЫЙ текст утверждения, то есть покраснела на себе. Подстрока отвечает на
        вопрос «встречается ли слово в файле», а нужен был «зовёт ли сторож свой разбор».
        """
        tree = ast.parse(Path(__file__).read_text())
        own_compiles = [
            n for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "compile"
            and isinstance(n.func.value, ast.Name) and n.func.value.id == "re"
        ]
        self.assertEqual(
            own_compiles, [],
            "у сторожа появилась СВОЯ копия разбора — разойдись она с дверью, сторож "
            "пускал бы через себя ровно те строки, из-за которых написан")
        self.assertTrue(
            [n for n in ast.walk(tree) if isinstance(n, ast.Attribute)
             and n.attr == "is_placeholder_line"],
            "сторож не зовёт дверь вовсе — тогда он судит не тем, чем судит прибор")

    def test_the_door_declares_its_surface_limit_out_loud(self):
        doc = D.__doc__ or ""
        self.assertIn("НЕ ИЗМЕРЕНО", doc,
                      "граница охвата обязана быть сказана вслух, а не подразумеваться")


if __name__ == "__main__":
    unittest.main()
