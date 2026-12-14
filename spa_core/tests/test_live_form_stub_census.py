# -*- coding: utf-8 -*-
"""Батарея прибора «заглушка, сохранившая ЖИВУЮ форму заголовка» (ADR-1275).

Каждый тест — положительный контроль НАСТОЯЩЕЙ поломки, а не украшение
(`.claude/rules/deployment.md`, «Проверка сторожа сторожей»):

* пять заглушек цикла #1445 — воспроизведены дословно, включая ту форму, под
  которой они прожили три цикла;
* ЖИВОЕ тело, рассказывающее о снятии, — подмена находки на её
  противоположность, которой ADR-1239 опасался у «заглушки ВНУТРИ прозы»;
* строка живой формы ВНУТРИ блока кода — вторая дверь границы тела, найденная
  перемером правила ADR-1220 на СВОЁМ предмете (замер #1446: 606 таких строк
  в 85 файлах охвата);
* форма без НАЗВАННОГО читателя — «не измерено», а не «чисто».

Времени и личности процесса эта батарея не касается вовсе: ни одной
литеральной даты, ни одного номера процесса — сцены строятся из текста.
"""
from __future__ import annotations

import importlib.util
import os
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
_CENSUS = os.path.join(_ROOT, "scripts", "live_form_stub_census.py")


def _load():
    spec = importlib.util.spec_from_file_location("live_form_stub_census",
                                                 _CENSUS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


census = _load()

#: Заглушка в ЖИВОЙ форме — дословная форма, прожившая в карточке три цикла.
STUB_SECTION = (
    "### Заказ G1227 (следующему циклу)\n"
    "\n"
    "Тело снято циклом #1441 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ, "
    "границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ. "
    "Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`.\n"
)

#: Та же заглушка ПОСЛЕ починки ADR-1274: правлена РОВНО строка заголовка.
FIXED_SECTION = STUB_SECTION.replace("(следующему циклу)", "— В АРХИВЕ")

#: Живой заказ: тело содержанием своим живость подтверждает.
LIVE_SECTION = (
    "### Заказ G1231 (следующему циклу)\n"
    "\n"
    "**1. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ.** Свод #1439 своим зовом: "
    "ВЫПОЛНЕНО 6 · НЕ ВЫПОЛНЕНО 10 · НЕ ИЗМЕРЕНО 4 из 20.\n"
)


def _forms(*names):
    forms, unmeasured = census.form_patterns(list(names) or None)
    assert not unmeasured, unmeasured
    return forms


class TestTheBodyIsAsked(unittest.TestCase):
    """Предмет: тело, ОТКРЫВАЮЩЕЕСЯ заявлением о снятии."""

    def test_a_stub_in_live_form_is_a_finding(self):
        res = census.scan_text(STUB_SECTION, _forms("live_order"))
        self.assertEqual(len(res["stub"]), 1)
        self.assertEqual(res["live"], 0)
        self.assertIn("G1227", res["stub"][0]["heading"])

    def test_the_fix_of_adr_1274_removes_the_finding(self):
        """Обратная половина: правка РОВНО строки заголовка гасит находку.

        Гасят её ДВА НЕЗАВИСИМЫХ механизма, и смешивать их нельзя:

        * у формы ``live_order`` сама её регулярка требует ``(следующему
          циклу)`` В КОНЦЕ СТРОКИ, поэтому заглушка ``— В АРХИВЕ`` этой формы
          не держит ВОВСЕ — раздел даже не УВИДЕН;
        * у формы ``any_order`` (она шире) заголовок УВИДЕН и отсеян уже
          словарём ``HEAD_RETIRED_RE``.

        Проверять надо оба: останься только первый — и любая форма, не
        кодирующая снятие в своей регулярке, судилась бы по телу и краснела
        на ВЕРНОМ состоянии.
        """
        narrow = census.scan_text(FIXED_SECTION, _forms("live_order"))
        self.assertEqual(narrow["stub"], [])
        self.assertEqual(narrow["seen"], 0,
                         "форма живого заказа НЕ ВПРАВЕ держаться на строке "
                         "«— В АРХИВЕ»")

        wide = census.scan_text(FIXED_SECTION, _forms("any_order"))
        self.assertEqual(wide["stub"], [])
        self.assertEqual(wide["seen"], 1, "широкая форма обязана УВИДЕТЬ "
                                         "раздел: «не судили» и «судили, "
                                         "чисто» различимы")
        self.assertEqual(wide["live"], 0,
                         "заголовок, САМ объявивший снятие, живым тоже не "
                         "числится — считать его живым значило бы выдумать "
                         "заказ")

    def test_a_live_order_is_not_a_finding(self):
        res = census.scan_text(LIVE_SECTION, _forms("live_order"))
        self.assertEqual(res["stub"], [])
        self.assertEqual(res["live"], 1)

    def test_prose_about_removal_is_not_a_stub(self):
        """Рассказ о классе НЕ ВПРАВЕ красить сторожа класса.

        Мерка «в теле встречается „снято“» на этом теле отвечает «заглушка» —
        и превращает находку в её противоположность. Под ней ЖИВОЙ заказ
        читался бы как снятый (замер #1446: предмет 18 против 15, три ЛОЖНЫХ).
        """
        prose = ("### Заказ G1231 (следующему циклу)\n\n"
                 "**0. ЦЕПЬ.** Пять тел снято циклом #1445, их заголовки "
                 "держали живую форму — это известная граница, а не находка. "
                 "Тело снято у каждого из них ещё в ноябре.\n")
        res = census.scan_text(prose, _forms("live_order"))
        self.assertEqual(res["stub"], [], "проза о снятии посчитана заглушкой")
        self.assertEqual(len(res["weak"]), 1,
                         "и она обязана остаться КАНДИДАТОМ слабой оси, а не "
                         "исчезнуть: иначе недобор словаря стал бы невидим")

    def test_an_empty_body_is_not_a_stub(self):
        """Пустое тело — ДРУГОЙ дефект (потеря раздела, ADR-729)."""
        res = census.scan_text("### Заказ G903 (следующему циклу)\n\n",
                               _forms("live_order"))
        self.assertEqual(res["stub"], [])
        self.assertEqual(res["live"], 1)

    def test_the_removal_must_OPEN_the_body_not_merely_appear_in_it(self):
        """Граница сильной и слабой оси проходит по НАЧАЛУ тела."""
        self.assertEqual(census.body_verdict("Тело снято циклом #1."),
                         census.STUB)
        self.assertEqual(
            census.body_verdict("> **Тело перенесено в архив** — `x.md`."),
            census.STUB, "разметка цитаты и жирности началом быть не мешает")
        self.assertEqual(
            census.body_verdict("Заказ жив. Тело снято у соседа, не у нас."),
            census.WEAK)
        self.assertEqual(census.body_verdict("Заказ жив и ничего не снято."),
                         census.LIVE)


class TestTheBodyBoundary(unittest.TestCase):
    """Граница тела ПЕРЕМЕРЕНА на своём предмете (урок ADR-1220 п. 8)."""

    def test_a_hash_without_a_space_is_not_a_heading(self):
        """Хроника тетради пишет `#1384` с начала строки — это не заголовок.

        Оборвись тело на такой строке — заявление о снятии, стоящее за ней, в
        мерку не попадёт, и заглушка прочтётся живой.
        """
        text = ("### Заказ G904 (следующему циклу)\n\n"
                "#1384 перемерил цепь.\n\n"
                "Тело снято циклом #1.\n")
        sections = census.heading_sections(text)
        self.assertEqual(len(sections), 1, "строка `#1384` принята за заголовок")
        self.assertIn("Тело снято", sections[0][2])

    def test_a_live_form_inside_a_code_fence_is_not_a_heading(self):
        """Пример живой формы в документации заказом НЕ является.

        На живом дереве цена правила НОЛЬ (замер #1446: с `--keep-fenced` те
        же числа), поэтому обратная половина обязана быть СЦЕНОЙ — иначе
        мутация, снявшая вычёркивание блоков, выжила бы.
        """
        text = ("## Как объявляется живой заказ\n\n"
                "```\n"
                "### Заказ G905 (следующему циклу)\n"
                "\n"
                "Тело снято циклом #1.\n"
                "```\n")
        res = census.scan_text(text, _forms("live_order"))
        self.assertEqual(res["seen"], 0, "пример в блоке кода принят за заказ")
        self.assertEqual(res["stub"], [])
        # И обратная половина самой этой проверки: без вычёркивания блок
        # читается как заказ, то есть правило НЕСУЩЕЕ, а не украшение.
        kept = census.scan_text(text, _forms("live_order"), skip_fenced=False)
        self.assertEqual(len(kept["stub"]), 1)

    def test_an_unclosed_fence_runs_to_the_end_of_the_file(self):
        """Незакрытый блок — не «блока нет»: иначе хвост разбирался бы как текст."""
        text = "## Пример\n\n```\n### Заказ G906 (следующему циклу)\n\nТело снято циклом #1.\n"
        self.assertEqual(census.scan_text(text, _forms("live_order"))["seen"], 0)


class TestOutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17: «судить нечего» · «судили, чисто» · «НЕ ИЗМЕРЕНО» — разное."""

    def _tree(self, files):
        import tempfile
        root = tempfile.mkdtemp(prefix="live_form_stub_")
        for rel, body in files.items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(body)
        return root

    def test_a_page_without_a_readable_form_is_nothing_to_judge(self):
        root = self._tree({"docs/a.md": "# Просто страница\n\nТекст.\n"})
        rep = census.census(root, ["docs/*.md"], _forms("live_order"))
        self.assertEqual(rep["nothing_to_judge"], 1)
        self.assertEqual(rep["subject"], [])
        self.assertEqual(census.verdict(rep)[0], 0)

    def test_a_judged_clean_page_is_not_counted_as_nothing_to_judge(self):
        root = self._tree({"docs/a.md": LIVE_SECTION})
        rep = census.census(root, ["docs/*.md"], _forms("live_order"))
        self.assertEqual(rep["nothing_to_judge"], 0)
        self.assertEqual(rep["live"], 1)

    def test_undecodable_bytes_are_unmeasured_not_clean(self):
        root = self._tree({"docs/a.md": LIVE_SECTION})
        with open(os.path.join(root, "docs", "b.md"), "wb") as fh:
            fh.write(b"### \xff\xfe not utf-8\n")
        rep = census.census(root, ["docs/*.md"], _forms("live_order"))
        self.assertTrue(any("не декодируются" in c for c in rep["unmeasured"]),
                        rep["unmeasured"])
        self.assertEqual(census.verdict(rep)[0], 2,
                         "НЕ ИЗМЕРЕНО в одиночку обязано давать код 2")

    def test_an_empty_surface_is_unmeasured_not_a_measured_zero(self):
        root = self._tree({"docs/a.md": LIVE_SECTION})
        rep = census.census(root, ["nowhere/*.md"], _forms("live_order"))
        self.assertTrue(any("НИ ОДНОГО файла" in c for c in rep["unmeasured"]),
                        rep["unmeasured"])
        self.assertEqual(census.verdict(rep)[0], 2)

    def test_findings_plus_unmeasured_state_a_lower_bound(self):
        root = self._tree({"docs/a.md": STUB_SECTION})
        with open(os.path.join(root, "docs", "b.md"), "wb") as fh:
            fh.write(b"### \xff\xfe\n")
        rep = census.census(root, ["docs/*.md"], _forms("live_order"))
        code, why = census.verdict(rep)
        self.assertEqual(code, 1)
        self.assertIn("НИЖНЯЯ граница", why,
                      "находки и НЕ ИЗМЕРЕНО не вправе сливаться")

    def test_a_form_without_a_declared_reader_is_unmeasured(self):
        """Форма без читателя — ДРУГОЙ вопрос, а не чистота."""
        saved = dict(census.FORMS["live_order"])
        try:
            census.FORMS["live_order"] = dict(saved, reader="")
            forms, unmeasured = census.form_patterns(["live_order"])
            self.assertEqual(forms, {})
            self.assertTrue(any("ЧИТАТЕЛЬ" in c for c in unmeasured),
                            unmeasured)
        finally:
            census.FORMS["live_order"] = saved

    def test_an_unknown_form_is_unmeasured(self):
        forms, unmeasured = census.form_patterns(["net-takoy-formy"])
        self.assertEqual(forms, {})
        self.assertTrue(unmeasured)


class TestTheFormsCarryTheirReader(unittest.TestCase):
    """Форма объявляется ВМЕСТЕ с читателем, и читатель ПЕЧАТАЕТСЯ."""

    def test_every_declared_form_names_a_reader(self):
        for name, spec in census.FORMS.items():
            with self.subTest(form=name):
                self.assertTrue((spec.get("reader") or "").strip(),
                                f"у формы {name} не назван читатель")
                self.assertTrue((spec.get("what") or "").strip())

    def test_the_surface_default_is_printed_not_hidden(self):
        root = os.path.join(os.sep, "nonexistent-tree-for-render")
        rep = {"root": root, "surface": list(census.DEFAULT_SURFACE),
               "forms": {n: {"re": s["re"], "reader": s["reader"],
                             "what": s["what"]}
                         for n, s in census.FORMS.items()},
               "files": 0, "live": 0, "subject": [], "weak": [],
               "nothing_to_judge": 0, "unmeasured": []}
        text = census.render(rep)
        self.assertIn("ВЫБОР НАПЕЧАТАН", text)
        for pattern in census.DEFAULT_SURFACE:
            self.assertIn(pattern, text)
        for spec in census.FORMS.values():
            self.assertIn(spec["reader"].split(" ")[0], text)

    def test_the_fork_is_printed_as_a_fork_not_a_scalar(self):
        rep = {"root": "/x", "surface": ["a/*.md"], "forms": {},
               "files": 1, "live": 0,
               "subject": [{"path": "a/x.md", "line": 1, "heading": "### h",
                            "forms": ["live_order"]}],
               "weak": [{"path": "a/x.md", "line": 9, "heading": "### w",
                         "forms": ["live_order"], "paragraphs": 3}],
               "nothing_to_judge": 0, "unmeasured": []}
        self.assertIn("ВИЛКА населения: 1 … 2", census.render(rep))


class TestTheProbeMeasuresTheOutcome(unittest.TestCase):
    """Проба приёмки мерит ИСХОД на настоящей паре байт, а не наличие кода."""

    def _probe(self, **kw):
        from spa_core.monitoring import card_acceptance as ca
        return ca.PROBES["live_form_stub_census_asks_the_body"](None, **kw)

    def test_the_probe_is_registered(self):
        from spa_core.monitoring import card_acceptance as ca
        self.assertIn("live_form_stub_census_asks_the_body", ca.PROBES)

    def test_a_tree_without_the_prober_is_unmeasured_never_satisfied(self):
        import tempfile
        root = tempfile.mkdtemp(prefix="no_prober_")
        os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "unmeasured")
        self.assertIn("не найден", why)

    # ---- сцены с ИСПОРЧЕННЫМ прибором ------------------------------------
    #
    # Проба обязана мерить ИСХОД, а не наличие файла, и доказывается это
    # только прибором, который СУЩЕСТВУЕТ и отвечает НЕВЕРНО. Сцена даёт
    # дереву ту же базу объектов (`.git` указателем на настоящий gitdir —
    # байты истории читаются, 11 444 файла рабочего дерева не копируются) и
    # СВОЙ, покалеченный `scripts/live_form_stub_census.py`.

    def _crippled_tree(self, replacements):
        import shutil
        import tempfile
        root = tempfile.mkdtemp(prefix="crippled_prober_")
        dot = os.path.join(_ROOT, ".git")
        if os.path.isfile(dot):
            shutil.copy(dot, os.path.join(root, ".git"))
        else:
            with open(os.path.join(root, ".git"), "w", encoding="utf-8") as fh:
                fh.write(f"gitdir: {os.path.abspath(dot)}\n")
        src = open(_CENSUS, encoding="utf-8").read()
        for old, new in replacements:
            self.assertEqual(src.count(old), 1,
                             f"якорь сцены не уникален: {old!r}")
            src = src.replace(old, new, 1)
        os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
        with open(os.path.join(root, "scripts", "live_form_stub_census.py"),
                  "w", encoding="utf-8") as fh:
            fh.write(src)
        return root

    def test_a_prober_blind_on_the_base_is_refused(self):
        """Мера, слепая на базе, ответила бы «0» и на починке.

        Это и есть причина, по которой сцена БАЗЫ стои́т в пробе ПЕРВОЙ.
        """
        root = self._crippled_tree([
            ("    if OPEN_REMOVED_RE.match(stripped):\n        return STUB\n",
             "    if False:\n        return STUB\n")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("слепа на базе", why)

    def test_a_prober_that_calls_everything_a_stub_is_refused(self):
        """Прибор, говорящий «заглушка» всему, пробу удовлетворять не вправе.

        Ловит его проверка СЧЁТА на базе (шесть вместо пяти), а не проверка
        починки, и это ИЗМЕРЕНО, а не предположено: две стороны пары
        различаются РОВНО пятью строками заголовков, поэтому любая порча,
        добавляющая заглушку на стороне «после», добавляет её и на стороне
        «до». Ветка ``after["stub"]`` остаётся ПЕРВИЧНЫМ утверждением пробы —
        ровно её нарушит регрессия, вернувшая заглушку в карточку, — но
        сцены, различающей ИМЕННО её, на этой паре байт нет; это названо в
        ADR-1275 и перемерено составной мутацией.
        """
        root = self._crippled_tree([
            ("    stripped = body.strip()\n", "    stripped = body.strip()\n"
                                             "    return STUB\n")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("вместо ПЯТИ", why)

    def test_a_clone_without_the_byte_pair_is_unmeasured_not_refused(self):
        """Усечённый клон — ТРЕТИЙ исход, а не «мера слепа на базе».

        Без этой сцены мутация, снявшая проверку кода возврата ``cat-file``,
        ВЫЖИВАЕТ: пустые байты дают ноль заглушек, и `unmeasured` молча
        становится `not_satisfied` — ровно слияние третьего исхода с соседним
        (замер #1446: M21 выжила, пока сцены не было).
        """
        import shutil
        import subprocess
        import tempfile
        root = tempfile.mkdtemp(prefix="empty_history_")
        subprocess.run(["git", "init", "-q", "-b", "main", root], check=True)
        os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
        shutil.copy(_CENSUS, os.path.join(root, "scripts",
                                          "live_form_stub_census.py"))
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "unmeasured")
        self.assertIn("нет в истории", why)

    def test_a_prober_that_reads_fenced_examples_is_refused(self):
        """Прибор, читающий ПРИМЕР в блоке кода как заказ, пробу не проходит.

        Проверка НЕСУЩАЯ, и это ИЗМЕРЕНО: на настоящей паре байт такая порча
        даёт те же 5 → 0 при одном живом, то есть проверка имён её НЕ ловит.
        """
        root = self._crippled_tree([
            ("    spans = fenced_spans(text) if skip_fenced else []\n",
             "    spans = []\n")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("блока кода", why)

    def test_a_prober_that_judges_a_retired_heading_is_refused(self):
        """Заголовок, САМ объявивший снятие, находкой быть не вправе.

        Та же мера: на настоящей паре байт порча даёт 5 → 0 при одном живом,
        проверка имён молчит — значит эта обратная половина несущая.
        """
        root = self._crippled_tree([
            ("        if HEAD_RETIRED_RE.search(head):\n            continue\n",
             "        if False:\n            continue\n")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("САМ объявивший снятие", why)

    def test_a_vacuous_reverse_half_is_refused(self):
        """Обратная половина, НИЧЕГО не увидевшая, половиной не является.

        Сузь широкую форму — и сцена «заголовок САМ объявил снятие» станет
        пустой: прибор промолчит не потому, что ответил верно, а потому, что
        судить было нечего. Без этой сцены мутация, снявшая проверку
        ``retired_seen["seen"]``, ВЫЖИВАЕТ (замер #1446, M25).
        """
        root = self._crippled_tree([
            ('        "re": r"^### Заказ G\\d+\\b",\n',
             '        "re": r"^### НЕТ ТАКОЙ ФОРМЫ\\b",\n')])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("не УВИДЕЛА", why)

    def test_a_prober_that_loses_the_live_order_is_refused(self):
        """Ноль заглушек при НУЛЕ живых заказов — не успех, а слепота.

        Проверка «живых РОВНО один» ДОСТИЖИМА, и это сцена её достигает:
        база по-прежнему даёт пять заглушек (их решает `OPEN_REMOVED_RE`), а
        живой заказ уезжает в слабую ось.
        """
        root = self._crippled_tree([
            ("    return WEAK if BODY_REMOVED_RE.search(stripped) else LIVE\n",
             "    return WEAK\n")])
        verdict, why = self._probe(repo_root=root)
        self.assertEqual(verdict, "not_satisfied")
        self.assertIn("живых заказов", why)


if __name__ == "__main__":
    unittest.main()
