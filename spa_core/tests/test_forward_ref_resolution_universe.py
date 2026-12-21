#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВСЕЛЕННАЯ РАЗРЕШЕНИЯ ссылки вперёд отделена от ПРЕДМЕТА (ADR-1331).

АВАРИЯ, ради которой батарея написана (замер #1514 на ``0202fbbf6``). Охват
прибора ADR-1329 служил ДВУМ вопросам сразу: чьи претензии ЧИТАЮТСЯ и ГДЕ
ВООБЩЕ лежит заголовок адресата. Пока предмет совпадал с умолчанием, вопросы не
расходились. Стоило спросить население за охватом (долг G1282 п. 6) — и архивы
уходили из ВСЕЛЕННОЙ вместе с предметом:

====================================  =====================================
охват (ОДНИ И ТЕ ЖЕ БАЙТЫ)            род претензии ``2026-W49.md:1416``→G1112
====================================  =====================================
``docs/journal/2026-W*.md``           🚨 СТОЯЧАЯ ВИСЯЧАЯ, «НЕТ НИГДЕ»
``docs/journal/*.md``                 о ПРОШЛОМ НЕ ТОТ АДРЕС (заголовок
                                      лежит в двух НАЗВАННЫХ архивах)
====================================  =====================================

**Ошибка шла в ОПАСНУЮ сторону: мера РОЖДАЛА находку, а не прятала.**
``dangling`` есть САМЫЙ тяжёлый род (форма аварии 21.12) и принудительно ставит
``standing = True``. Это дословно класс ADR-918 — «усечение не прячет дефект, а
РОЖДАЕТ его».

ОБЕ ПОЛОВИНЫ КОНТРОЛЯ НА ОДНИХ БАЙТАХ. Вакуумно зелёная проба мерой не
является, поэтому у каждой сцены есть обратная: подмена, снявшая вселенную,
обязана ВЕРНУТЬ тяжёлый род, а не просто «что-то изменить».
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
CENSUS = _ROOT / "scripts" / "archive_forward_reference_census.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def census():
    return _load(CENSUS, "_census_1331")


#: Сцена — НАСТОЯЩАЯ форма претензии и настоящая форма заголовка. Выдумывать
#: «похожий» текст значило бы мерить свою копию правила, а не дверь разбора.
CLAIM_PAGE = ("# журнал недели\n"
              "\n"
              "Ротация доставлена. Живой заказ карточки — **G777**, и п. 3 "
              "перемерен.\n")
HOLDER_PAGE = ("# архив\n"
               "\n"
               "### Заказ G777 (следующему циклу)\n"
               "\n"
               "тело заказа.\n")

#: Претензия с адресом ``self`` («выше»), а не ``card``. Сцены про СОВПАДЕНИЕ
#: предмета и держателя обязаны брать именно её: при адресе «в карточке»
#: заголовок в ТОЙ ЖЕ странице адресатом не является ПО ПОСТРОЕНИЮ, и
#: `resolved` там недостижим — на этом первая редакция двух сцен и покраснела
#: (дефект СЦЕНЫ, не кода).
SELF_CLAIM_PAGE = ("# архив\n"
                   "\n"
                   "Ротация снята. Живой заказ — **G777** выше, тело цело.\n")


def _door(mod):
    """Дверь разбора заголовков — та же, что у боевого зова."""
    door, why = mod._successor_door(CENSUS.parent)
    assert door is not None, f"дверь разбора не ввезена: {why}"
    return door


def _card(mod, door, numbers=("G1282",)):
    """Тетрадь сцены: заголовки есть, но адресата среди них НЕТ.

    Пустая тетрадь дала бы ``card_why`` и увела сцену в ``unmeasured`` — то
    есть вопрос о роде претензии не задался бы вовсе.
    """
    text = "".join(f"### Заказ {n} (следующему циклу)\nтело.\n" for n in numbers)
    return mod.headings(text, door)


class ResolutionUniverseIsSeparateFromSubject(unittest.TestCase):
    """Предмет и вселенная — РАЗНЫЕ входы, и склейка рождала тяжёлый род."""

    def test_holder_outside_the_subject_makes_it_misaddressed_not_dangling(self):
        """ГЛАВНАЯ сцена: держатель заголовка ВНЕ предмета, но ВО вселенной."""
        mod = census()
        door = _door(mod)
        v = mod.verdict(
            [("docs/journal/2026-W49.md", CLAIM_PAGE, None)],
            _card(mod, door),
            door=door,
            resolve=[("docs/journal/CARD-archive-x.md", HOLDER_PAGE, None)],
        )
        self.assertEqual(len(v["dangling"]), 0,
                         "держатель назван во вселенной — ВИСЯЧЕЙ ссылки быть "
                         f"не может: {v['dangling']}")
        self.assertEqual(len(v["misaddressed"]), 1,
                         f"ожидался РОВНО один НЕ ТОТ АДРЕС: {v}")
        row = v["misaddressed"][0]
        self.assertEqual(row["number"], "G777")
        self.assertIn("docs/journal/CARD-archive-x.md", row["found_at"],
                      "НЕ ТОТ АДРЕС обязан НАЗВАТЬ, где заголовок лежит — "
                      "иначе читателю некуда идти")

    def test_without_the_universe_the_same_bytes_manufacture_a_dangling(self):
        """ОБРАТНАЯ половина: сняли вселенную — вернулся САМЫЙ ТЯЖЁЛЫЙ род.

        Это и есть положительный контроль: без него проба зелена и на приборе,
        который вселенную игнорирует.
        """
        mod = census()
        door = _door(mod)
        v = mod.verdict(
            [("docs/journal/2026-W49.md", CLAIM_PAGE, None)],
            _card(mod, door),
            door=door,
            resolve=(),
        )
        self.assertEqual(len(v["misaddressed"]), 0,
                         f"без вселенной адрес назвать нечем: {v}")
        self.assertEqual(len(v["dangling"]), 1,
                         f"ожидалась РОВНО одна ВИСЯЧАЯ: {v}")
        self.assertTrue(v["dangling"][0]["standing"],
                        "ВИСЯЧАЯ принудительно СТОЯЧАЯ — именно эта пара "
                        "свойств и делала ошибку опасной")

    def test_the_universe_default_leaves_the_declared_call_untouched(self):
        """Умолчание ``resolve=()`` — поведение ДО БАЙТА прежнее."""
        mod = census()
        door = _door(mod)
        args = ([("docs/journal/CARD-archive-x.md",
                  HOLDER_PAGE + SELF_CLAIM_PAGE, None)], _card(mod, door))
        bare = mod.verdict(*args, door=door)
        with_empty = mod.verdict(*args, door=door, resolve=())
        self.assertEqual(bare, with_empty,
                         "пустая вселенная обязана быть НЕОТЛИЧИМА от её "
                         "отсутствия, иначе прежний зов судил бы иначе")
        self.assertEqual(len(bare["resolved"]), 1,
                         f"держатель внутри предмета — адресат ЕСТЬ: {bare}")

    def test_a_subject_page_is_not_counted_twice_into_the_index(self):
        """Страница предмета, повторённая во вселенной, соседом себе НЕ становится.

        Иначе ``resolved`` схлопывался бы в ``misaddressed`` на ровном месте —
        ошибка в ПРОТИВОПОЛОЖНУЮ сторону, и у неё своя сцена.
        """
        mod = census()
        door = _door(mod)
        page = ("docs/journal/CARD-archive-x.md",
                HOLDER_PAGE + SELF_CLAIM_PAGE, None)
        v = mod.verdict([page], _card(mod, door), door=door, resolve=[page])
        self.assertEqual(len(v["misaddressed"]), 0,
                         f"страница не может быть НЕ ТЕМ АДРЕСОМ сама себе: {v}")
        self.assertEqual(len(v["resolved"]), 1, f"адресат ЕСТЬ: {v}")
        self.assertEqual(v["resolve_pages"], 0,
                         "страница предмета во вселенную сверх предмета НЕ "
                         "идёт — иначе счёт врал бы о цене вопроса")

    def test_an_unreadable_universe_page_is_unmeasured_not_a_dangling(self):
        """Нечитаемая страница вселенной — НАЗВАННАЯ причина, а не тяжёлый род.

        Молчаливый пропуск вернул бы ровно предмет ADR-1331: мера объявила бы
        ``dangling`` из собственной слепоты (инв. #17).
        """
        mod = census()
        door = _door(mod)
        v = mod.verdict(
            [("docs/journal/2026-W49.md", CLAIM_PAGE, None)],
            _card(mod, door),
            door=door,
            resolve=[("docs/journal/CARD-archive-x.md", None,
                      "байты не декодируются")],
        )
        self.assertTrue(any("не декодируются" in u for u in v["unmeasured"]),
                        f"причина обязана быть НАЗВАНА: {v['unmeasured']}")
        self.assertEqual(v["resolve_pages"], 0,
                         "непрочитанная страница в счёт вселенной не идёт")

    def test_the_universe_pages_claims_are_not_read(self):
        """Вселенная даёт ЗАГОЛОВКИ, но НЕ претензии — иначе это второй предмет."""
        mod = census()
        door = _door(mod)
        v = mod.verdict(
            [("docs/journal/2026-W49.md", HOLDER_PAGE, None)],
            _card(mod, door),
            door=door,
            resolve=[("docs/journal/CARD-archive-x.md", CLAIM_PAGE, None)],
        )
        self.assertEqual(v["claims"], 0,
                         f"претензия вселенной прочтена как предмет: {v}")
        self.assertEqual(v["resolve_pages"], 1, f"вселенная не сосчитана: {v}")


class TheMeasuredPopulationBeyondTheDeclaredCoverage(unittest.TestCase):
    """Население за объявленным охватом ИЗМЕРЕНО и НЕ ПУСТО (G1282 п. 6)."""

    def test_the_cli_default_union_resolves_a_holder_outside_the_subject(self):
        """``main()`` со СВОИМ предметом сам держит архивы во вселенной.

        Сцена самодостаточна (свой корень, свои страницы): привязка к байтам
        настоящего репозитория сделала бы пробу зависимой от чужой починки —
        тот же класс, что фиксированная дата в фикстуре.
        """
        import io
        import json
        import contextlib
        import tempfile
        mod = census()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs" / "journal").mkdir(parents=True)
            (root / "docs" / "journal" / "2026-W49.md").write_text(
                CLAIM_PAGE, encoding="utf-8")
            (root / "docs" / "journal" / "CARD-archive-x.md").write_text(
                HOLDER_PAGE, encoding="utf-8")
            card = root / mod.NOTEBOOK_REL
            card.parent.mkdir(parents=True, exist_ok=True)
            card.write_text("### Заказ G1282 (следующему циклу)\nтело.\n",
                            encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                mod.main(["--repo-root", str(root), "--json",
                          "--archive-glob", "docs/journal/2026-W*.md"])
            v = json.loads(buf.getvalue())
        self.assertEqual(len(v["dangling"]), 0,
                         f"архив обязан остаться во вселенной: {v['dangling']}")
        self.assertEqual(len(v["misaddressed"]), 1, f"ожидался НЕ ТОТ АДРЕС: {v}")
        self.assertEqual(v["resolve_pages"], 1,
                         f"архив сверх предмета обязан быть сосчитан: {v}")

    def test_the_cli_declares_the_universe_as_an_input_and_prints_the_choice(self):
        """Выбор вселенной ПЕЧАТАЕТСЯ — молча подставить её хуже ошибки."""
        import io
        import contextlib
        mod = census()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.main(["--repo-root", str(_ROOT),
                      "--archive-glob", "docs/STATE.md"])
        out = buf.getvalue()
        #: Утверждать «слово есть ГДЕ-НИБУДЬ в выводе» ТАВТОЛОГИЧНО: оборот
        #: «вселенная разрешения» несёт и строка ЦЕНЫ вопроса, а «(вход)» —
        #: ярлык ПРЕДМЕТА. Мутация M6, снявшая выбор из строки охвата, при
        #: такой мерке ВЫЖИЛА при девяти зелёных. Спрашивается СТРОКА ОХВАТА и
        #: ЗНАЧЕНИЕ охвата, а не присутствие слова.
        head = out.splitlines()[0]
        self.assertTrue(head.startswith("охват:"), f"первая строка: {head!r}")
        self.assertIn(f"вселенная разрешения {mod.ARCHIVE_GLOB} (умолчание)",
                      head,
                      "строка охвата обязана НАЗВАТЬ вселенную ЗНАЧЕНИЕМ и "
                      f"пометить её род: {head!r}")
        self.assertIn("архивы docs/STATE.md (вход)", head,
                      f"предмет объявлен входом — это печатается: {head!r}")
        self.assertIn("вселенная разрешения сверх предмета:", out,
                      "цена вопроса печатается ВСЕГДА, в том числе нулём")


if __name__ == "__main__":
    unittest.main()
