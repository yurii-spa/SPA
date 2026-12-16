#!/usr/bin/env python3
"""Сторож переписи ОСЛЕПЛЕНИЯ СЛОВАРЯ семнадцатой оси (ADR-1286).

Каждая сцена воспроизводит ровно ту разницу, ради которой прибор написан:
словарь живой двери отвечает «встречается ли имя в байтах `*.py`», а вопрос оси
— «ПРОИЗВОДИТ ли система это значение». Отвод по УПОМИНАНИЮ (комментарий или
докстринг) и есть ослепление.

⚠️ **Якоря сцен СОБРАНЫ ИЗ ЧАСТЕЙ, и это не стиль, а требование предмета**
(ADR-1283 п. 9, замер #1456): токен, набранный литералом в ЛЮБОМ `*.py` дерева,
попадает в словарь и объявляет СЕБЯ производимым — проба ослепла бы ровно на
том члене, который проверяет. Ни один якорь ниже в исходниках целиком не
встречается.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна сцена не судит о
# свежести, часы не читаются ни родителем, ни ребёнком, литеральных дат в
# сравнениях нет.
"""

import ast
import importlib.util
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
PROBER = _ROOT / "scripts" / "prose_vocabulary_blindness_census.py"
DOOR = _ROOT / "spa_core" / "tests" / "_evidence_placeholder.py"


def _load(path, name):
    """Ввоз по пути; отсутствие модуля — НАЗВАННАЯ причина, а не исчезновение."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:        # pragma: no cover — защита
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def prober():
    return _load(PROBER, "ppvb_prober") if PROBER.exists() else None


#: Якоря сцен. Каждое имя собрано, и ни одно не живёт в исходниках целиком.
TOK_DOCSTRING = "ZQDOC" + "MENTION"          # упомянут ТОЛЬКО в докстринге
TOK_COMMENT = "ZQCOMMENT" + "MENTION"        # упомянут ТОЛЬКО в комментарии
TOK_IDENT = "ZQIDENT" + "PRODUCED"           # связан как ИМЯ
TOK_VALUE = "ZQVALUE" + "PRODUCED"           # произведён СТРОКОВЫМ ЗНАЧЕНИЕМ


class TheProberExistsAtAll(unittest.TestCase):
    """Без прибора о классе нечем спрашивать — и это говорится вслух."""

    def test_the_prober_is_in_the_tree(self):
        self.assertTrue(PROBER.exists(),
                        f"прибора {PROBER} нет — население класса ADR-1283 п. 9 "
                        f"снова НЕ ИЗМЕРЕНО, и нулём это не считается")

    def test_the_prober_carries_every_door_it_needs(self):
        p = prober()
        self.assertIsNotNone(p, "прибор не ввозится")
        for attr in ("census", "verdict_code", "code_provenance",
                     "produced_names_of_source", "mentioned_names_of_source",
                     "load_door", "WEAK_WHY_VOCABULARY"):
            self.assertTrue(hasattr(p, attr),
                            f"у прибора нет {attr!r} — ослепление НЕ ИЗМЕРИТЬ")


class ProductionAndMentionAreToldApart(unittest.TestCase):
    """Сердце меры: ЛИТЕРАЛ есть производство, КОММЕНТАРИЙ — нет."""

    def setUp(self):
        self.p = prober()
        if self.p is None:                      # pragma: no cover
            self.skipTest("прибора нет — отдельная проверка об этом краснеет")

    def test_a_bound_name_is_production(self):
        src = f"{TOK_IDENT} = 1\n"
        names, why = self.p.produced_names_of_source(src)
        self.assertIsNone(why)
        self.assertIn(TOK_IDENT, names,
                      "имя, которое код СВЯЗЫВАЕТ, система производит")

    def test_a_string_value_outside_a_docstring_is_production(self):
        #: Несущая половина различения: вердикт система производит именно
        #: строковым литералом. Сочти литерал упоминанием — и прибор назвал бы
        #: ослеплением КАЖДЫЙ вердикт системы, то есть ошибся бы в сторону
        #: находки на ВЕРНОМ состоянии.
        src = f'def f():\n    return "{TOK_VALUE}"\n'
        names, why = self.p.produced_names_of_source(src)
        self.assertIsNone(why)
        self.assertIn(TOK_VALUE, names,
                      "строковое ЗНАЧЕНИЕ вне докстринга есть производство")

    def test_a_name_only_in_a_docstring_is_not_production(self):
        src = f'"""Модуль про {TOK_DOCSTRING} и ничего больше."""\n'
        names, why = self.p.produced_names_of_source(src)
        self.assertIsNone(why)
        self.assertNotIn(TOK_DOCSTRING, names,
                         "докстринг есть проза О КОДЕ: он не производит ничего")

    def test_a_name_only_in_a_comment_is_not_production(self):
        src = f"# абзац про {TOK_COMMENT}\nx = 1\n"
        names, why = self.p.produced_names_of_source(src)
        self.assertIsNone(why)
        self.assertNotIn(TOK_COMMENT, names,
                         "комментарий в AST не попадает вовсе — и это верно")

    def test_the_mention_door_names_both_carriers(self):
        """АДРЕС упоминания обязан покрывать и докстринг, и КОММЕНТАРИЙ.

        Положительный контроль первой редакции прибора: она спрашивала только
        докстринги, и у кандидата, упомянутого ТОЛЬКО в комментарии, адрес
        выходил ПУСТЫМ — «упомянут в: —» читается как «нигде», то есть как
        ДРУГОЙ род находки.
        """
        src = (f'"""Про {TOK_DOCSTRING}."""\n'
               f"# и про {TOK_COMMENT}\nx = 1\n")
        said, why = self.p.mentioned_names_of_source(src)
        self.assertIsNone(why)
        self.assertIn(TOK_DOCSTRING, said)
        self.assertIn(TOK_COMMENT, said,
                      "комментарий обязан давать АДРЕС: иначе кандидат, "
                      "упомянутый только в нём, остаётся без места")

    def test_unparsable_bytes_are_a_named_cause_not_an_empty_set(self):
        names, why = self.p.produced_names_of_source("def f(:\n")
        self.assertEqual(names, set())
        self.assertTrue(why, "неразбираемые байты обязаны НАЗВАТЬ причину — "
                             "молчаливая пустота выдала бы «не измерено» за "
                             "«ничего не производит»")


class TheCensusAnswersOnARealTree(unittest.TestCase):
    """Сцены на НАСТОЯЩЕМ дереве: предмет · ЗАМЕР нуля · НЕ ИЗМЕРЕНО."""

    def setUp(self):
        self.p = prober()
        if self.p is None:                      # pragma: no cover
            self.skipTest("прибора нет — отдельная проверка об этом краснеет")
        self.dir = tempfile.mkdtemp(prefix="blind1286_")
        self.tree = Path(self.dir) / "tree"
        (self.tree / "pages").mkdir(parents=True)
        (self.tree / "spa_core" / "tests").mkdir(parents=True)
        (self.tree / "scripts").mkdir(parents=True)
        shutil.copy(DOOR, self.tree / "spa_core" / "tests"
                    / "_evidence_placeholder.py")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def page(self, token, name="a.md"):
        """Страница, несущая ИМЯ в позиции значения."""
        (self.tree / "pages" / name).write_text(
            f"# сцена\n\nвердикт прогона — **{token}**\n", encoding="utf-8")

    def code(self, body, name="scene.py"):
        (self.tree / "scripts" / name).write_text(body, encoding="utf-8")

    def run_census(self, surface=("pages",), code=("spa_core", "scripts")):
        return self.p.census(str(self.tree), list(surface), list(code))

    def test_a_mention_only_token_is_the_subject(self):
        self.page(TOK_COMMENT)
        self.code(f"# рассказ про {TOK_COMMENT}\nx = 1\n")
        out = self.run_census()
        self.assertEqual(self.p.verdict_code(out), 1, out["unmeasured"])
        self.assertEqual([r["token"] for r in out["subject"]], [TOK_COMMENT])
        self.assertTrue(out["subject"][0]["mentioned_in"],
                        "у кандидата обязан быть АДРЕС упоминания")

    def test_a_produced_token_is_not_the_subject(self):
        """Обратная половина: отвод ВЕРЕН, и прибор обязан молчать."""
        self.page(TOK_VALUE)
        self.code(f'def f():\n    return "{TOK_VALUE}"\n')
        out = self.run_census()
        self.assertEqual(out["subject"], [],
                         "значение, которое код ПРОИЗВОДИТ, ослеплением не "
                         "является — иначе мера краснела бы на верном отводе")
        self.assertEqual(self.p.verdict_code(out), 0, out["unmeasured"])
        self.assertGreater(out["weak_vocabulary_rows"], 0,
                           "ЗАМЕР нуля обязан стоять на НЕПУСТОМ населении "
                           "отводов: ноль при нуле отводов — не измерение")

    def test_a_docstring_only_token_is_the_subject(self):
        self.page(TOK_DOCSTRING)
        self.code(f'"""Про {TOK_DOCSTRING}."""\n')
        out = self.run_census()
        self.assertEqual([r["token"] for r in out["subject"]], [TOK_DOCSTRING])

    def test_a_token_absent_from_the_code_is_not_judged_here(self):
        """Имя, которого в коде НЕТ ВОВСЕ, — предмет самой оси, не переписи.

        Отвода «производится кодом» у него не возникает, значит и ослеплять
        нечего. Сложи эти два рода — и одна находка считалась бы дважды.
        """
        self.page("ZQABSENT" + "EVERYWHERE")
        self.code("x = 1\n")
        out = self.run_census()
        self.assertEqual(out["subject"], [])
        self.assertEqual(out["weak_vocabulary_rows"], 0)
        self.assertEqual(self.p.verdict_code(out), 2,
                         "отводов нет ни одного ⇒ мерить ослепление не на чем, "
                         "и это НЕ ИЗМЕРЕНО, а не «чисто»")

    def test_a_weak_row_of_another_genus_is_not_judged_here(self):
        """Отводы ДРУГИХ родов перепись не трогает — иначе роды сложатся.

        Ссылка на запись (`G1232`) отводится дверью своей причиной, и у неё
        вопрос «производит ли код это значение» не задаётся вовсе. Сочти её
        отводом словаря — и адрес заказа стал бы «ослеплением», то есть мера
        отвечала бы о населении, которого у неё нет.
        """
        (self.tree / "pages" / "ref.md").write_text(
            "# сцена\n\nзаказ — **G1232**\n", encoding="utf-8")
        self.code("x = 1\n")
        out = self.run_census()
        self.assertEqual(out["subject"], [],
                         "ссылка на запись ослеплением словаря не является")
        self.assertEqual(out["weak_vocabulary_rows"], 0,
                         "и в населении отводов СЛОВАРЯ её быть не должно")

    def test_a_second_page_with_the_same_token_is_counted_twice(self):
        """Кратность значима: ослепление живёт У СТРОКИ, а не у токена."""
        self.page(TOK_COMMENT, "a.md")
        self.page(TOK_COMMENT, "b.md")
        self.code(f"# про {TOK_COMMENT}\nx = 1\n")
        out = self.run_census()
        self.assertEqual(len(out["subject"]), 2,
                         "две страницы — две строки: множество схлопнуло бы "
                         "вторую (урок ADR-1222)")

    def test_an_unparsable_code_file_is_a_named_cause(self):
        self.page(TOK_COMMENT)
        self.code(f"# про {TOK_COMMENT}\nx = 1\n")
        self.code("def f(:\n", name="broken.py")
        out = self.run_census()
        self.assertTrue(
            any("broken.py" in w for w in out["unmeasured"]),
            f"неразбираемый `*.py` обязан быть НАЗВАН: {out['unmeasured']}")

    def test_an_absent_code_root_is_a_named_cause(self):
        self.page(TOK_COMMENT)
        self.code(f"# про {TOK_COMMENT}\nx = 1\n")
        out = self.run_census(code=("spa_core", "scripts", "нет-такого"))
        self.assertTrue(any("нет-такого" in w for w in out["unmeasured"]))

    def test_a_surface_root_that_is_not_a_directory_is_unmeasured(self):
        """И ПРИЧИНА обязана назвать ИМЕННО корень, а не что-то ещё.

        Положительный контроль мутации #14 первого прогона: сняв этот отвод,
        она ВЫЖИЛА — вердикт оставался 2, потому что причину дописывала ДРУГАЯ
        ветка («отводов нет ни одного»). Проба, спрашивавшая только код и
        непустоту списка, двух причин не различала — ровно «assert по слову,
        которое несут ОБЕ причины, ТАВТОЛОГИЧЕН».
        """
        out = self.run_census(surface=("нет-такого-каталога",))
        self.assertEqual(self.p.verdict_code(out), 2)
        self.assertTrue(
            any("нет-такого-каталога" in w and "не каталог" in w
                for w in out["unmeasured"]),
            f"причина обязана НАЗВАТЬ корень поверхности: {out['unmeasured']}")

    def test_an_empty_vocabulary_without_a_cause_is_still_unmeasured(self):
        """Словарь ПУСТ, а причин у двери НЕТ — и это тоже НЕ ИЗМЕРЕНО.

        Положительный контроль мутации #08 первого прогона: она сняла эту
        ветку и ВЫЖИЛА, потому что единственная сцена подавала ПУСТОЙ каталог —
        там причину дописывал сам `code_produced_names` («ни одного файла по
        образцу»), и ветка не исполнялась ни разу. Достижима она иначе: корень
        ЕСТЬ, `*.py` в нём ЕСТЬ, а ЗАГЛАВНЫХ имён в них НЕТ ни одного.
        """
        lonely = Path(self.dir) / "lonely"
        (lonely / "pkg").mkdir(parents=True)
        (lonely / "pkg" / "m.py").write_text("x = 1\n", encoding="utf-8")
        (lonely / "pages").mkdir()
        (lonely / "pages" / "a.md").write_text(
            f"вердикт — **{TOK_COMMENT}**\n", encoding="utf-8")
        shutil.copytree(self.tree / "spa_core", lonely / "spa_core")
        door = _load(DOOR, "evph_empty_vocab")
        names, why = door.code_produced_names([lonely / "pkg"])
        self.assertEqual(names, set(), "предпосылка сцены: словарь ПУСТ")
        self.assertEqual(why, [], "и причин у двери НЕТ — иначе ветка снова "
                                  "не исполнится, и сцена ничего не различит")
        out = self.p.census(str(lonely), ["pages"], ["pkg"])
        self.assertEqual(self.p.verdict_code(out), 2)
        self.assertTrue(
            any("словарь ЖИВОЙ двери пуст" in w for w in out["unmeasured"]),
            f"пустой словарь обязан быть НАЗВАН своей причиной: "
            f"{out['unmeasured']}")

    def test_a_tree_without_the_door_is_unmeasured_not_clean(self):
        os.remove(self.tree / "spa_core" / "tests" / "_evidence_placeholder.py")
        self.page(TOK_COMMENT)
        out = self.run_census()
        self.assertEqual(self.p.verdict_code(out), 2)
        self.assertTrue(any("дверь" in w for w in out["unmeasured"]),
                        f"отсутствие двери обязано быть причиной: {out['unmeasured']}")

    def test_an_empty_door_vocabulary_is_unmeasured_not_a_clean_zero(self):
        """Пустой словарь ЖИВОЙ двери — именно НЕ ИЗМЕРЕНО.

        На нём отводов не возникает ни одного, и «ослеплений ноль» было бы
        ответом о population, которой прибор не видел.
        """
        shutil.rmtree(self.tree / "scripts")
        door_copy = self.tree / "spa_core" / "tests" / "_evidence_placeholder.py"
        empty = Path(self.dir) / "empty_roots"
        empty.mkdir()
        self.page(TOK_COMMENT)
        out = self.p.census(str(self.tree), ["pages"], [str(empty.name)])
        self.assertTrue(door_copy.exists())
        self.assertEqual(self.p.verdict_code(out), 2)
        self.assertTrue(out["unmeasured"])

    def test_a_named_subject_outweighs_an_incomplete_scope(self):
        """Названный кандидат остаётся кандидатом и при неполном охвате."""
        self.page(TOK_COMMENT)
        self.code(f"# про {TOK_COMMENT}\nx = 1\n")
        out = self.run_census(code=("spa_core", "scripts", "нет-такого"))
        self.assertTrue(out["unmeasured"])
        self.assertEqual(self.p.verdict_code(out), 1,
                         "нижняя граница сказана: находка не тонет в «не измерено»")

    def _snapshot(self):
        """Байты дерева БЕЗ кэша байт-кода — и исключение НАЗВАНО.

        `__pycache__` пишет ИНТЕРПРЕТАТОР при ввозе двери, а не прибор; считать
        его правкой значило бы краснеть на верном поведении. Исключение
        НАРОЧНО узкое: любой другой файл, появившийся или изменившийся, —
        находка.
        """
        return {p: p.read_bytes() for p in sorted(self.tree.rglob("*"))
                if p.is_file() and "__pycache__" not in p.parts}

    def test_the_prober_writes_nothing(self):
        """ADVISORY по делу: дерево после прогона обязано быть байт в байт."""
        self.page(TOK_COMMENT)
        self.code(f"# про {TOK_COMMENT}\nx = 1\n")
        before = self._snapshot()
        self.run_census()
        after = self._snapshot()
        self.assertEqual(before, after, "прибор только ЧИТАЕТ")
        self.assertTrue(before, "сцена обязана нести хоть один файл — иначе "
                                "равенство пустот ничего не утверждает")


class TheProberUsesTheSingleDoor(unittest.TestCase):
    """Своей копии правила у прибора нет: разойдись она — мера не та."""

    def setUp(self):
        self.p = prober()
        if self.p is None:                      # pragma: no cover
            self.skipTest("прибора нет — отдельная проверка об этом краснеет")
        self.src = PROBER.read_text(encoding="utf-8")

    def test_the_weak_reason_matches_the_live_door(self):
        """Род отвода берётся У ДВЕРИ, а не выдумывается прибором.

        Переименуй дверь причину — и перепись обязана ЗАМОЛЧАТЬ («отводов нет
        ни одного» ⇒ код 2), а не отвечать нулём ослеплений. Эта проверка
        мерит, что строка сегодня ТА ЖЕ.
        """
        door = _load(DOOR, "evph_for_reason")
        rows = door.prose_placeholder_rows(
            "вердикт — **" + TOK_IDENT + "**", {TOK_IDENT})[1]
        self.assertEqual([r["why"] for r in rows],
                         [self.p.WEAK_WHY_VOCABULARY],
                         "род отвода у двери и у переписи РАЗОШЁЛСЯ — перепись "
                         "мерит население, которого у двери нет")

    def test_the_prober_does_not_copy_the_axis(self):
        """Ни `PROSE_VALUE`, ни `_WHOLE_TOKEN` прибор не переопределяет."""
        tree = ast.parse(self.src)
        assigned = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        assigned.add(t.id)
        for forbidden in ("PROSE_VALUE", "_WHOLE_TOKEN", "PLACEHOLDER_MARKS",
                          "_RECORD_REF", "_CODESPAN"):
            self.assertNotIn(
                forbidden, assigned,
                f"прибор завёл СВОЮ копию {forbidden} — разойдись она с дверью, "
                f"перепись отвечала бы не о той оси, которая гейтит пуш")

    def test_the_prober_calls_the_doors_own_vocabulary(self):
        """Словарь живой двери ЗОВЁТСЯ, а не пересобирается структурно.

        Мера сравнивает ДВА словаря, и подмена одного из них вторым делает её
        сверкой множества с самим собой — зелёной всегда (урок #1441).
        """
        tree = ast.parse(self.src)
        called = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                called.add(node.func.attr)
        self.assertIn("code_produced_names", called,
                      "перепись обязана спросить ЖИВОЙ словарь двери — иначе "
                      "она сверяет структурный словарь сам с собой")

    def test_the_two_vocabularies_are_not_the_same_object(self):
        """Положительный контроль того же: словари обязаны РАСХОДИТЬСЯ.

        Если структурный словарь совпал бы с грепом по байтам, предмет был бы
        пуст ПО ПОСТРОЕНИЮ, и зелёный «ослеплений нет» ничего бы не значил.
        """
        scene = tempfile.mkdtemp(prefix="vocab1286_")
        try:
            tree = Path(scene)
            (tree / "spa_core").mkdir(parents=True)
            (tree / "spa_core" / "m.py").write_text(
                f"# про {TOK_COMMENT}\n{TOK_IDENT} = 1\n", encoding="utf-8")
            door = _load(DOOR, "evph_for_split")
            byte_names, _ = door.code_produced_names([tree / "spa_core"])
            produced, mentioned, why = self.p.code_provenance(
                [tree / "spa_core"])
            self.assertEqual(why, [], f"сцена обязана меряться: {why}")
            self.assertIn(TOK_COMMENT, byte_names,
                          "греп по байтам видит комментарий — в этом предмет")
            self.assertNotIn(TOK_COMMENT, produced,
                             "структура комментария НЕ видит — в этом мера")
            self.assertIn(TOK_COMMENT, mentioned,
                          "и АДРЕС упоминания обязан быть назван")
        finally:
            shutil.rmtree(scene, ignore_errors=True)


class TheAnchorsDoNotBlindTheAxis(unittest.TestCase):
    """Положительный контроль урока #1456 — теперь для ЭТОГО файла."""

    def test_no_anchor_of_this_battery_is_typed_whole_in_any_py(self):
        """Якоря сцен собраны из частей — иначе проба ослепила бы саму ось.

        Вопрос задаётся ДЕРЕВУ, а не этому файлу: литерал в любом `*.py`
        попадает в словарь и отводит собственный якорь в слабую ось.
        """
        door = _load(DOOR, "evph_for_anchor")
        names, why = door.code_produced_names(
            [_ROOT / "spa_core", _ROOT / "scripts"])
        self.assertTrue(names, f"словарь дерева пуст: {why}")
        for tok in (TOK_DOCSTRING, TOK_COMMENT, TOK_IDENT, TOK_VALUE):
            self.assertNotIn(
                tok, names,
                f"якорь {tok} набран в `*.py` дерева целиком — сцена, которая "
                f"его проверяет, стала слепа ровно на нём (ADR-1283 п. 9)")

    def test_the_prober_prose_names_no_candidate_token(self):
        """И проза самого прибора не вправе набирать кандидата литералом."""
        src = PROBER.read_text(encoding="utf-8")
        #: Имена кандидатов замера #1461 собраны здесь из частей по той же
        #: причине, по какой их нет в прозе прибора.
        for tok in ("IMPLE" + "MENTED", "PROJE" + "CTS",
                    "DEFE" + "RS", "CHANGES_" + "REQUIRED"):
            self.assertNotIn(
                tok, src,
                f"прибор набрал кандидата {tok} литералом — он попал в словарь "
                f"`*.py` и перестал быть виден собственной мере")


class TheScopeIsAnInput(unittest.TestCase):
    """Охват — ВХОД, и выбор ПЕЧАТАЕТСЯ (урок ADR-1219)."""

    def setUp(self):
        self.p = prober()
        if self.p is None:                      # pragma: no cover
            self.skipTest("прибора нет — отдельная проверка об этом краснеет")

    def test_both_scopes_are_flags(self):
        src = PROBER.read_text(encoding="utf-8")
        for flag in ("--surface-root", "--code-root", "--repo-root"):
            self.assertIn(flag, src, f"{flag} обязан быть ВХОДОМ, а не константой")

    def test_the_default_is_printed_as_a_default(self):
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.p.main(["--repo-root", tempfile.mkdtemp(prefix="scope1286_")])
        text = buf.getvalue()
        self.assertIn("УМОЛЧАНИЕ", text,
                      "умолчание охвата обязано ПЕЧАТАТЬСЯ: молча подставленный "
                      "корень делает ответ ответом о неизвестно чём")

    def test_a_named_scope_says_it_was_named(self):
        import contextlib
        scene = tempfile.mkdtemp(prefix="scope1286n_")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.p.main(["--repo-root", scene, "--surface-root", "pages"])
        self.assertIn("НАЗВАН входом", buf.getvalue())


if __name__ == "__main__":                       # pragma: no cover
    unittest.main()
