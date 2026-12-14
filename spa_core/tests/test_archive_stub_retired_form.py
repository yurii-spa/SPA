# -*- coding: utf-8 -*-
"""Батарея пробы приёмки «архивная заглушка НОСИТ форму снятия» (ADR-1276).

Предмет — карточка `inbox-odinnadtsat-zaglushek-zhivoi-formy-v-arh`: замер
#1446 (ADR-1275) назвал ПЯТНАДЦАТЬ разделов, чьё тело ОТКРЫВАЕТСЯ заявлением
о снятии, а строка заголовка держит ЖИВУЮ форму. Четыре были в карточке
приказа и починены тем же пушем; ОДИННАДЦАТЬ остались в двух архивных
страницах, и закрывает их цикл #1447.

Каждый тест — положительный контроль НАСТОЯЩЕЙ поломки
(`.claude/rules/deployment.md`, «Проверка сторожа сторожей»), и три из них
воспроизводят способ получить НОЛЬ находок неправдой:

* **разделы УДАЛЕНЫ** — заглушек после этого тоже ноль, и без проверки «тело
  сохранено» такая «починка» засчиталась бы (урок G1174 п. 7: снятие «от
  записи до записи» однажды унесло 14 ЧУЖИХ заголовков, и нашёл это не глаз);
* **заголовок СТЁРТ, а не переписан** — адрес раздела обязан ВЫЖИТЬ, иначе
  порядок G1059 п. 6 («спроси адрес ПЕРВЫМ») отвечает про него «вхождений
  ноль»;
* **суффикс дописан ЧУЖОМУ заголовку** — проба не проходит подстрокой
  (ADR-333): присутствие слов «В АРХИВЕ» в странице утверждением о предмете
  не является.

Сцены строятся ИЗ НАСТОЯЩИХ БАЙТ закреплённой вершины, а не из переписанных
от руки 850 строк: сторона «после» ВЫВОДИТСЯ из стороны «до» тем же правилом,
которое исполняет цикл. Времени и личности процесса батарея не касается вовсе —
ни одной литеральной даты, ни одного номера процесса.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
_CENSUS_REL = os.path.join("scripts", "live_form_stub_census.py")
_CENSUS = os.path.join(_ROOT, _CENSUS_REL)


def _probe_door():
    from spa_core.monitoring import card_acceptance as ca
    return ca


def _subject():
    """ПРЕДМЕТ берётся у САМОЙ пробы, а не переписывается рядом.

    Своя копия списка разошлась бы с мерой молча, и батарея подтверждала бы
    утверждение, которого проба не делает.
    """
    ca = _probe_door()
    return ca._C1447_PAGES, ca._C1447_SUBJECT, ca._C1447_BASE_SHA, \
        ca._C1447_RETIRED_SUFFIX


class _Scene(unittest.TestCase):
    """Общая сцена: дерево с байтами истории, прибором и страницами."""

    def _probe(self, **kw):
        ca = _probe_door()
        return ca.PROBES["archive_stubs_carry_the_retired_form"](None, **kw)

    def _base_bytes(self):
        pages, _subj, sha, _suf = _subject()
        out = {}
        for page in pages:
            r = subprocess.run(
                ["git", "-C", _ROOT, "cat-file", "blob", f"{sha}:{page}"],
                capture_output=True, timeout=60)
            if r.returncode != 0 or not r.stdout:
                self.skipTest(
                    f"байт {sha}:{page} нет в истории дерева {_ROOT} — "
                    f"ПРЕДПОСЫЛКА СЦЕНЫ НЕ ОБЕСПЕЧЕНА (усечённый клон), и "
                    f"это сказано вслух, а не выдано за вердикт")
            out[page] = r.stdout.decode("utf-8")
        return out

    def _fixed_bytes(self):
        """Сторона «после» ВЫВОДИТСЯ из стороны «до» тем же правилом."""
        _pages, subject, _sha, suffix = _subject()
        text = self._base_bytes()
        for page, heading in subject:
            lines = text[page].split("\n")
            hits = [i for i, l in enumerate(lines) if l == heading]
            self.assertEqual(len(hits), 1,
                             f"сцена: {heading!r} в {page} встречается "
                             f"{len(hits)} раз(а), а не один")
            lines[hits[0]] = heading + suffix
            text[page] = "\n".join(lines)
        return text

    def _tree(self, *, pages=None, replacements=(), git="link"):
        """Дерево-сцена: байты истории + прибор + страницы на диске.

        ``git='link'`` — указатель на НАСТОЯЩИЙ gitdir (байты истории
        читаются, 11 448 файлов рабочего дерева не копируются);
        ``git='empty'`` — пустой репозиторий: закреплённой вершины в нём нет,
        и это ТРЕТИЙ исход, а не находка.
        """
        root = tempfile.mkdtemp(prefix="c1447_scene_")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        if git == "link":
            dot = os.path.join(_ROOT, ".git")
            if os.path.isfile(dot):
                shutil.copy(dot, os.path.join(root, ".git"))
            else:
                with open(os.path.join(root, ".git"), "w",
                          encoding="utf-8") as fh:
                    fh.write(f"gitdir: {os.path.abspath(dot)}\n")
        elif git == "empty":
            subprocess.run(["git", "init", "-b", "main", root],
                           capture_output=True, timeout=60)
        if replacements is not None:
            src = open(_CENSUS, encoding="utf-8").read()
            for old, new in replacements:
                self.assertEqual(src.count(old), 1,
                                 f"якорь сцены не уникален: {old!r}")
                src = src.replace(old, new, 1)
            os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
            with open(os.path.join(root, _CENSUS_REL), "w",
                      encoding="utf-8") as fh:
                fh.write(src)
        for page, text in (pages or {}).items():
            path = os.path.join(root, page)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        return root


class TestTheWholeContour(_Scene):
    """Зелёная на ЦЕЛОМ контуре — иначе красные тесты ниже ничего не значат."""

    def test_the_probe_is_registered(self):
        self.assertIn("archive_stubs_carry_the_retired_form",
                      _probe_door().PROBES)

    def test_the_fixed_pages_satisfy_the_probe(self):
        root = self._tree(pages=self._fixed_bytes())
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "satisfied", why)
        self.assertIn("ОДИННАДЦАТЬ", why)

    def test_the_live_tree_satisfies_the_probe(self):
        """ТО ЖЕ утверждение о НАСТОЯЩЕМ дереве, а не только о сцене.

        Сцена кладёт выведенные байты; этот тест спрашивает дерево, из
        которого идёт доставка. Разойдись они — «починено у меня в пробирке»
        читалось бы как «починено».
        """
        verdict, why = self._probe(repo_root=_ROOT)
        self.assertEqual(verdict, "satisfied", why)


class TestEveryBrokenLinkIsNamed(_Scene):
    """Красная на КАЖДОМ порванном звене — и звено НАЗВАНО."""

    def test_an_unfixed_page_is_refused(self):
        root = self._tree(pages=self._base_bytes())
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("заглушек", why)
        self.assertIn("G1070", why)

    def test_deleting_the_sections_does_not_count_as_a_fix(self):
        """УДАЛЕНИЕ разделов тоже даёт ноль заглушек — и починкой не является.

        Без обратной половины «тело сохранено» проба засчитала бы ровно ту
        аварию, которой боится порядок G1059 п. 6.
        """
        _pages, subject, _sha, _suf = _subject()
        text = self._base_bytes()
        for page, heading in subject:
            lines = text[page].split("\n")
            start = lines.index(heading)
            end = start + 1
            while end < len(lines) and not lines[end].startswith("### "):
                end += 1
            text[page] = "\n".join(lines[:start] + lines[end:])
        root = self._tree(pages=text)
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        # Диагноз обязан отличаться от «стёрли ОДИН заголовок»: раздел целиком
        # уносит и ТЕЛО, и это более тяжёлый факт. Слей их — и два теста
        # утверждали бы одно (замер #1447: так и вышло, мутация сцены выжила).
        self.assertIn("разошлись", why)
        self.assertNotIn("ВЫЖИТЬ", why)

    def test_a_heading_erased_instead_of_rewritten_is_refused(self):
        """Строка заголовка СТЁРТА, тело на месте: адрес исчез."""
        _pages, subject, _sha, _suf = _subject()
        text = self._fixed_bytes()
        page, heading = subject[0]
        lines = text[page].split("\n")
        lines.remove(heading + _subject()[3])
        text[page] = "\n".join(lines)
        root = self._tree(pages=text)
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("ВЫЖИТЬ", why)

    def test_a_body_line_lost_alongside_the_heading_is_refused(self):
        """Заголовок переписан ВЕРНО, а строка тела пропала."""
        pages, subject, _sha, suffix = _subject()
        text = self._fixed_bytes()
        page = subject[0][0]
        lines = text[page].split("\n")
        at = lines.index(subject[0][1] + suffix)
        victim = next(i for i in range(at + 1, len(lines)) if lines[i].strip())
        del lines[victim]
        text[page] = "\n".join(lines)
        root = self._tree(pages=text)
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("разошлись", why)
        self.assertIn(page, why)

    def test_losing_one_copy_of_a_duplicated_line_is_refused(self):
        """Пропала ОДНА копия повторяющейся строки — множество слепо, счёт нет.

        Контроль того, что тело сверяется МУЛЬТИмножеством: сверка множествами
        такую потерю не видит ПО ПОСТРОЕНИЮ (урок ADR-1222 — у обеих
        альтернатив своя ошибка, и каждой нужна своя сцена). Замер #1447:
        повторяющихся непустых строк в странице заказов 35, в странице
        прогонов 14; предпосылку сцена проверяет и падает ГРОМКО, а не молча.
        """
        import collections
        _pages, subject, _sha, _suf = _subject()
        text = self._fixed_bytes()
        page = subject[0][0]
        lines = text[page].split("\n")
        counts = collections.Counter(l for l in lines if l.strip())
        twice = [l for l, n in counts.items() if n > 1]
        self.assertTrue(twice, f"в {page} нет ни одной повторяющейся непустой "
                               f"строки — ПРЕДПОСЫЛКА СЦЕНЫ НЕ ОБЕСПЕЧЕНА")
        lines.remove(twice[0])
        text[page] = "\n".join(lines)
        root = self._tree(pages=text)
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("разошлись", why)

    def test_the_probe_does_not_pass_by_substring(self):
        """ADR-333: слова «В АРХИВЕ» в странице предметом не являются.

        Суффикс дописан ЧУЖОМУ заголовку, одиннадцать оставлены как были.
        """
        _pages, subject, _sha, suffix = _subject()
        text = self._base_bytes()
        page = subject[0][0]
        lines = text[page].split("\n")
        other = next(i for i, l in enumerate(lines)
                     if l.startswith("### ")
                     and l not in {h for _p, h in subject})
        lines[other] = lines[other] + suffix
        text[page] = "\n".join(lines)
        root = self._tree(pages=text)
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("заглушек", why)

    def test_a_prober_blind_on_the_base_is_refused(self):
        """Мера, слепая на базе, ответила бы «0» и на починке.

        Это и есть причина, по которой сцена БАЗЫ стои́т в пробе ПЕРВОЙ.
        """
        root = self._tree(
            pages=self._fixed_bytes(),
            replacements=[
                ("    if OPEN_REMOVED_RE.match(stripped):\n        return STUB\n",
                 "    if False:\n        return STUB\n")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("слепа на базе", why)

    def test_a_prober_that_judges_a_retired_heading_is_refused(self):
        """Отказ на ВЕРНОМ состоянии — тоже дефект, и он назван ОТДЕЛЬНО.

        Синтетической сцены у этого звена НЕТ намеренно: гейт измеренно
        избыточен (прибор, судящий снятые заголовки, на настоящей базе
        называет 21 раздел вместо одиннадцати — у десяти соседей тех же двух
        страниц форма снятия УЖЕ стои́т). Поэтому звено закрыто НАПРАВЛЕНИЕМ
        расхождения базы, и тест требует, чтобы причина отличалась от
        «мера слепа»: слить их значило бы доложить о дефекте не тот диагноз.
        """
        root = self._tree(
            pages=self._fixed_bytes(),
            replacements=[("HEAD_RETIRED_RE.search", "(lambda _s: None)")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("судит ВЕРНОЕ состояние", why)
        self.assertNotIn("слепа на базе", why)

    def test_a_prober_that_reads_fenced_examples_is_refused(self):
        root = self._tree(
            pages=self._fixed_bytes(),
            replacements=[("def fenced_spans(text: str)",
                           "def fenced_spans(text: str, _off=0)"),
                          ("    spans = fenced_spans(text) if skip_fenced else []",
                           "    spans = []")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("блока кода", why)


class TestOutcomesAreDistinguishable(_Scene):
    """Инв. #17: «не измерено» никогда не выдаётся за «чисто»."""

    def test_a_tree_without_the_prober_is_unmeasured(self):
        root = self._tree(pages=self._fixed_bytes(), replacements=None)
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "unmeasured")
        self.assertIn("не найден", why)

    def test_a_crippled_prober_is_unmeasured_not_satisfied(self):
        root = self._tree(pages=self._fixed_bytes(),
                          replacements=[("def scan_text(", "def _scan_text(")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "unmeasured")
        self.assertIn("scan_text", why)

    def test_a_tree_without_the_page_is_unmeasured(self):
        root = self._tree(pages={})
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "unmeasured")
        self.assertIn("сторону «после»", why)

    def test_a_form_without_a_declared_reader_is_unmeasured(self):
        """Форма без НАЗВАННОГО читателя — другой вопрос, а не чистота."""
        root = self._tree(
            pages=self._fixed_bytes(),
            replacements=[("        spec = FORMS.get(name)\n",
                           "        spec = (dict(FORMS.get(name) or {}, "
                           "reader='') if name == 'post_record'\n"
                           "                else FORMS.get(name))\n")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "unmeasured")
        self.assertIn("не объявлены читаемыми", why)

    def test_a_truncated_clone_is_unmeasured_never_satisfied(self):
        """Закреплённой вершины в клоне нет ⇒ сторону «до» взять НЕЧЕМ."""
        root = self._tree(pages=self._fixed_bytes(), git="empty")
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "unmeasured")
        self.assertIn("сторону «до»", why)


if __name__ == "__main__":                              # pragma: no cover
    unittest.main()
