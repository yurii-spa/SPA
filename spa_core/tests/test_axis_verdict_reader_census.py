#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Контроли переписи `scripts/axis_verdict_reader_census.py` (ADR-1315).

Каждая проба — ОДНОРАЗОВАЯ сцена на диске, и у каждой оси обе половины:
прямая (находка видна) и обратная (на починенной сцене находки НЕТ). Проба
без обратной половины не различает ничего — она зелена и на мере, которая
отвечает «предмет» всегда.

FROZEN-DATE-OK: дат в сценах нет вовсе — предмет меры суть АДРЕСА и РОДА, а не
свежесть.
"""
from __future__ import annotations

import ast
import pathlib
import sys
import tempfile
import unittest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:  # pragma: no cover - путь к пакету
    sys.path.insert(0, str(_ROOT))
if str(_ROOT / "scripts") not in sys.path:  # pragma: no cover
    sys.path.insert(0, str(_ROOT / "scripts"))

import axis_verdict_reader_census as census  # noqa: E402

PRODUCER_REL = "scripts/thing_census.py"
TEST_REL = "spa_core/tests/test_thing_census.py"
OTHER_REL = "scripts/thing_report.py"


class SceneMixin:
    """Одноразовое дерево: `scripts/` + `spa_core/tests/` и ничего лишнего."""

    def scene(self, **files: str) -> pathlib.Path:
        root = pathlib.Path(tempfile.mkdtemp(prefix="axis_reader_"))
        self.addCleanup(self._wipe, root)
        for rel, text in files.items():
            path = root / rel.replace("|", "/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return root

    @staticmethod
    def _wipe(root: pathlib.Path) -> None:
        import shutil
        shutil.rmtree(root, ignore_errors=True)

    def measure(self, root: pathlib.Path, *parts: str,
                max_hops: int = census.DEFAULT_MAX_HOPS) -> dict:
        roots = [root / p for p in (parts or ("scripts", "spa_core"))]
        return census.measure(root, roots, "сцена", max_hops)

    def row(self, got: dict, key: str) -> dict:
        rows = {r["key"]: r for r in got["rows"]}
        assert key in rows, f"ключа `{key}` нет в поверхности: {sorted(rows)}"
        return rows[key]


def producer(value: str, *, extra: str = "") -> str:
    return (
        "def measure():\n"
        f"{extra}"
        f'    return {{"thing_axis": {value}}}\n'
    )


class KindAxisTest(SceneMixin, unittest.TestCase):
    """Ось РОДА: вердикт отличается от коллекции, словаря и числа."""

    def test_a_string_valued_key_is_a_verdict_and_a_list_valued_one_is_not(self):
        """ПРЯМАЯ и ОБРАТНАЯ половины оси рода в одной сцене.

        Урок ADR-1309 («находку даёт АДРЕС, а не имя ключа») здесь и проверяется:
        имя у обоих ключей одинаковое, а вердикт обязан разойтись.
        """
        verdict_root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                                     producer('"ось ИЗМЕРЕНА"')})
        listy_root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                                   producer('[1, 2, 3]')})
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(verdict_root), "thing_axis")["kind"])
        self.assertEqual(census.KIND_COLLECTION,
                         self.row(self.measure(listy_root), "thing_axis")["kind"])

    def test_a_dict_value_is_a_nested_axis_and_never_the_subject(self):
        """Словарь — ось-ОБЪЕКТ. Сложи его с вердиктом — и `chronicle_axis`
        (ось-объект с собственным полем `measured`) читался бы как предмет, хотя
        его читатель есть и спрашивает ВНУТРЕННЕЕ поле."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('{"measured": False}')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_NESTED, row["kind"])
        self.assertEqual(census.VERDICT_NOT_A_VERDICT, row["verdict"])

    def test_a_len_value_is_a_number_and_never_the_subject(self):
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('len(rows)', extra="    rows = []\n")})
        self.assertEqual(census.KIND_NUMBER,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_an_unresolvable_value_is_the_third_outcome_with_a_named_reason(self):
        """НЕ ИЗМЕРЕНО — самостоятельный исход (инв. #17), а не «не вердикт».

        Склей их — и прибор молча зачислил бы в «чисто» всё, чего не разобрал.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('outside.thing')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])
        self.assertTrue(row["why"].strip(), "третий исход без НАЗВАННОЙ причины")


class HeterogeneousProducersTest(SceneMixin, unittest.TestCase):
    """Производители РАЗНОГО рода не схлопываются в вердикт."""

    def test_two_producers_of_different_kinds_are_the_third_outcome(self):
        """Живой пример класса — `cause_axis` (словарь у одного, строка у
        другого). Схлопни их в «вердикт» — и мера утверждала бы о значении,
        которого у половины производителей нет.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"'),
            OTHER_REL.replace("/", "|"):
                'def build():\n    return {"thing_axis": {"measured": False}}\n',
        })
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])
        self.assertIn("РАЗНЫЕ рода", row["why"])

    def test_two_producers_of_the_same_kind_stay_that_kind(self):
        """ОБРАТНАЯ половина: однородные производители вердиктом остаются."""
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"'),
            OTHER_REL.replace("/", "|"):
                'def build():\n    return {"thing_axis": "и тут вердикт"}\n',
        })
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root), "thing_axis")["kind"])


class OneHopTest(SceneMixin, unittest.TestCase):
    """Один хоп разрешения: местное имя и зов местной двери."""

    def test_a_locally_bound_name_is_resolved_to_the_kind_it_was_bound_to(self):
        """Без этого хопа 20+ ключей живого дерева уходили в «НЕ ИЗМЕРЕНО» —
        то есть мера прятала за третьим исходом преобладающую форму класса."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('axis', extra='    axis = "ось ИЗМЕРЕНА"\n')})
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_a_name_bound_to_a_collection_is_not_a_verdict(self):
        """ОБРАТНАЯ половина того же хопа: имя не делает значение вердиктом."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('axis', extra='    axis = ["a"]\n')})
        self.assertEqual(census.KIND_COLLECTION,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_a_door_returning_a_tuple_resolves_by_the_literal_index(self):
        """Форма САМОЙ починки ADR-1313: `form_axis_verdict(...)[0]`.

        Не разреши индекс — и ПОЧИНЕННЫЙ производитель читался бы
        «НЕ ИЗМЕРЕНО», то есть мера ослепла бы на образце класса.

        ⚠️ **Сцена ПЕРЕПИСАНА циклом #1498 (ADR-1318), и предмет её не тронут.**
        Здесь стояло `(why or "ось ИЗМЕРЕНА")`, где `why` — ПАРАМЕТР, то есть
        ветвь выбора, которую мера разобрать не может; зелёной такая сцена была
        ровно потому, что `value_kind` ОТБРАСЫВАЛ неразобранную ветвь и объявлял
        род по оставшейся. Предмет пробы — разрешение ЛИТЕРАЛЬНОГО ИНДЕКСА
        кортежа, а `or` в нём был случайностью; ветви разведены в
        `if flag else`, обе стороны которого — строковые константы, и индекс
        по-прежнему единственное, что отделяет вердикт от третьего исхода.
        Настоящая живая форма (`параметр or "литерал"`) теперь имеет СВОЮ пробу
        в :class:`ChoiceBranchTest`, где она — НАЗВАННОЕ «не измерено».
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def thing_verdict(flag):\n"
            '    return ("ось ИЗМЕРЕНА" if flag else "ось НЕ ИЗМЕРЕНА"), not flag'
            "\n\n\n"
            "def measure(flag):\n"
            '    return {"thing_axis": thing_verdict(flag)[0]}\n')})
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_a_name_inside_a_door_is_the_third_outcome_at_the_named_limit(self):
        """РАЗЛИЧАЮЩАЯ сцена границы хопа: глубже ответ БЫЛ БЫ вердиктом.

        Прежняя сцена ставила за вторым хопом заведомо неразрешимое значение —
        мера отвечала «НЕ ИЗМЕРЕНО» и с границей, и без неё, поэтому мутация,
        снявшая границу, ВЫЖИВАЛА. Здесь имя за вторым хопом связано СТРОКОЙ:
        граница есть единственное, что отделяет честное «не измерено» от
        догадки о цепочке, которую мера не показала.

        ⚠️ С `ADR-1319` предел стал ВХОДОМ, и сцена обязана его НАЗВАТЬ: до
        того она молча опиралась на зашитую единицу и при любом другом пределе
        утверждала бы не о границе, а об умолчании. Это НЕ ослабление
        (инв. #16) — предпосылка переехала из константы в вход и теперь
        предъявлена ОБЕИМИ половинами: на пределе 1 род НЕ РАЗОБРАН, на
        пределе 2 ровно те же байты дают ВЕРДИКТ. Мера, игнорирующая вход,
        краснеет у одной из двух.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def door():\n"
            '    v = "ось ИЗМЕРЕНА"\n'
            "    return v\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": door()}\n')})
        at_one = self.row(self.measure(root, max_hops=1), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, at_one["kind"])
        self.assertEqual(census.BLOCK_HOP, at_one["block"])
        at_two = self.row(self.measure(root, max_hops=2), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, at_two["kind"])
        self.assertIsNone(at_two["block"])

    def test_a_second_hop_is_the_third_outcome_and_not_a_guess(self):
        """Граница хопа НАЗВАНА, а не растянута: имя за вторым хопом даёт
        НЕ ИЗМЕРЕНО. Мера, уходящая вглубь молча, отвечала бы о цепочке, которой
        не показала."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def outer(x):\n"
            "    return inner(x)\n\n\n"
            "def inner(x):\n"
            "    return nowhere.at.all\n\n\n"
            "def measure(x):\n"
            '    return {"thing_axis": outer(x)}\n')})
        self.assertEqual(census.KIND_UNPARSED,
                         self.row(self.measure(root), "thing_axis")["kind"])


class HopLimitIsAnInputTest(SceneMixin, unittest.TestCase):
    """ПРЕДЕЛ ХОПА — ВХОД, и ПРИЧИНА блокировки — ПОЛЕ (ADR-1319).

    До 20.12 предел был зашитой единицей, а «не разобрано» различалось только
    ПРОЗОЙ. Цена ИЗМЕРЕНА: заказ G1271 п. 5 утверждал «все 17 „не разобрано"
    упираются в предел хопа», а поле `block` отвечает — на пределе 1 их
    ОДИННАДЦАТЬ, и подъём предела до 2 даёт вердикт ПЯТИ, оставив шестерым
    ДРУГУЮ, более глубокую причину.
    """

    def _door_chain(self) -> pathlib.Path:
        """Цепочка, длина которой и есть предмет: measure → outer → inner → строка."""
        return self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def inner():\n"
            '    return "ось ИЗМЕРЕНА"\n\n\n'
            "def outer():\n"
            "    return inner()\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": outer()}\n')})

    def _door_chain_of_three(self) -> pathlib.Path:
        """Цепочка на ОДИН хоп ДЛИННЕЕ: measure → outer → inner → deepest → строка.

        Нужна потому, что двухзвенная цепь выше перестала РАЗЛИЧАТЬ умолчание
        после `ADR-1321`: при любом умолчании ≥ 2 она отвечает «вердикт», то
        есть откат умолчания 3 → 2 её не красит. Проба, зелёная по обе стороны
        отката, о нём не утверждает НИЧЕГО (тридцать первый урок о приёмке,
        цикл #1500) — различает только ТРЕТЬЕ звено.
        """
        return self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def deepest():\n"
            '    return "ось ИЗМЕРЕНА"\n\n\n'
            "def inner():\n"
            "    return deepest()\n\n\n"
            "def outer():\n"
            "    return inner()\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": outer()}\n')})

    def test_the_default_limit_reaches_the_third_hop(self):
        """УМОЛЧАНИЕ доходит до ТРЕТЬЕГО хопа — `ADR-1321`, и это ЗАМЕР.

        Прямая половина: трёхзвенная цепь при умолчании РАЗРЕШАЕТСЯ. Откат
        умолчания к 2 (или к 1) эту пробу КРАСИТ — она зовёт меру БЕЗ входа и
        потому читает именно умолчание, а не своё число.

        Замер, которым умолчание выбрано (дерево `597a47993`, охват-умолчание,
        6028 файлов): «НЕ ИЗМЕРЕНО» **16 · 12 · 11 · 11 · 11** на пределах
        1 · 2 · 3 · 4 · 5, ярлык «предел хопа» — 13 · 1 · **0** · 0 · 0. Живое
        число спрашивают у прибора, а не у этого докстринга.
        """
        root = self._door_chain_of_three()
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root), "thing_axis")["kind"],
                         "умолчание не дошло до третьего хопа")

    def test_at_the_previous_default_the_third_hop_is_still_blocked(self):
        """ОБРАТНАЯ половина того же: на ПРЕЖНЕМ умолчании (2) та же цепь
        упирается в предел — и ярлык причины это НАЗЫВАЕТ.

        Без неё «вердикт при умолчании» был бы свойством СЦЕНЫ (вдруг она
        разрешается вовсе без хопов), а не свойством предела: вилка, у которой
        концы СОВПАЛИ, схлопывания не различает.
        """
        row = self.row(self.measure(self._door_chain_of_three(), max_hops=2),
                       "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_HOP, row["block"])

    def test_the_default_limit_is_finite_and_says_so(self):
        """Умолчание есть ПРЕДЕЛ, а не бесконечность: цепь на ОДНО звено
        длиннее умолчания упирается в него и получает ярлык `предел хопа`.

        Мутация «умолчание = очень большое число» прошла бы обе пробы выше
        молча — глубина перестала бы быть входом, а третий исход «не измерено»
        стал бы недостижимым (урок «ветка третьего исхода может быть
        НЕДОСТИЖИМА»).
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def abyss():\n"
            '    return "ось ИЗМЕРЕНА"\n\n\n'
            "def deepest():\n"
            "    return abyss()\n\n\n"
            "def inner():\n"
            "    return deepest()\n\n\n"
            "def outer():\n"
            "    return inner()\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": outer()}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_HOP, row["block"])
        self.assertIn(f"--max-hops={census.DEFAULT_MAX_HOPS}", row["why"])

    def test_the_cli_default_and_the_constant_are_one_number(self):
        """У предела ОДНИ ворота: умолчание CLI и константа — одно число.

        Иначе на одно утверждение встают ДВА гейта и однажды расходятся —
        дословный дефект D6 из `.claude/rules/site-numbers.md` (генератор
        публиковал ставку с 2 баров, страница гасила её до 30). Проба зовёт
        `main()` БЕЗ входа и читает НАПЕЧАТАННЫЙ предел: разойдись парсер с
        константой — строка отчёта назовёт чужое число.

        ОБРАТНАЯ половина обязательна: та же дверь с ЯВНЫМ входом обязана
        назвать ЕГО, а не умолчание. Без неё мутация «звать меру с умолчанием,
        игнорируя вход» прошла бы молча — вход перестал бы быть входом.
        """
        import contextlib
        import io
        root = self._door_chain_of_three()
        scripts = str(root / "scripts")

        silent = io.StringIO()
        with contextlib.redirect_stdout(silent):
            census.main(["--repo-root", str(root), "--surface-root", scripts])
        self.assertIn(f"предел хопа: --max-hops={census.DEFAULT_MAX_HOPS}",
                      silent.getvalue())

        named = io.StringIO()
        with contextlib.redirect_stdout(named):
            census.main(["--repo-root", str(root), "--surface-root", scripts,
                         "--max-hops", "1"])
        self.assertIn("предел хопа: --max-hops=1", named.getvalue())
        self.assertNotIn(f"предел хопа: --max-hops={census.DEFAULT_MAX_HOPS}",
                         named.getvalue())

    def test_the_limit_bounds_how_deep_the_measure_goes(self):
        """Один и тот же код отвечает РАЗНОЕ при разных пределах — и это вход.

        Обратная половина обязательна: сцена, отвечающая одинаково при обоих
        пределах, не различает ничего, и мутация «игнорировать вход» выжила бы.
        """
        root = self._door_chain()
        self.assertEqual(census.KIND_UNPARSED,
                         self.row(self.measure(root, max_hops=1),
                                  "thing_axis")["kind"])
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root, max_hops=2),
                                  "thing_axis")["kind"])

    def test_the_reason_names_the_limit_it_actually_hit(self):
        """Причина НАЗЫВАЕТ предел, а не говорит «за вторым хопом» всегда.

        Проза, зашившая слово «второй», лгала бы при любом другом входе — ровно
        тот дефект, который ADR-1305 нашёл у рода остатка.
        """
        root = self._door_chain()
        why_one = self.row(self.measure(root, max_hops=1), "thing_axis")["why"]
        self.assertIn("--max-hops=1", why_one)
        self.assertNotIn("--max-hops=2", why_one)

    def test_the_limit_is_carried_into_the_census_and_printed(self):
        """Выбор ПЕЧАТАЕТСЯ: читатель обязан знать, о каком пределе ответ.

        Молча подставить предел хуже ошибки — читатель не узнает, какую
        глубину ему измерили (дословный урок § поправки #1031 про выбор клона).

        ⚠️ **Число входа здесь было `3` и ПЕРЕСТАЛО различать от `ADR-1321`:**
        умолчание стало тройкой, и мутация «печатать умолчание вместо входа»
        пережила бы пробу молча. Вход взят ЗАВЕДОМО не равным умолчанию, и
        отчёт обязан назвать ЕГО, а не умолчание — это восстановление
        различения, отнятого сдвигом, а не ослабление (инв. #16).
        """
        root = self._door_chain()
        other = census.DEFAULT_MAX_HOPS + 1
        got = self.measure(root, max_hops=other)
        self.assertEqual(other, got["max_hops"])
        self.assertTrue(any(f"--max-hops={other}" in line
                            for line in census.report(got)),
                        "предел не назван ни одной строкой отчёта")
        self.assertFalse(any(f"--max-hops={census.DEFAULT_MAX_HOPS}" in line
                             for line in census.report(got)),
                         "отчёт назвал УМОЛЧАНИЕ вместо названного входа")

    def test_a_negative_limit_is_the_third_outcome_not_a_silent_default(self):
        """Отрицательный предел — ОТКАЗ код 2, а не молчаливый возврат к
        умолчанию: «не измерено» обязано быть отличимо от «измерено».

        ⚠️ Прежняя редакция этой пробы утверждала ТОЛЬКО код 2 и была
        ТАВТОЛОГИЧНА: на сцене без известных членов код 2 даёт и потеря
        известного члена, то есть мутация «молча подставить умолчание»
        ПЕРЕЖИВАЛА её (замер #1499, мутация 7). Утверждать надо НАЗВАННУЮ
        причину — её даёт только эта ветка.
        """
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = census.main(["--repo-root", str(self._door_chain()),
                                "--max-hops", "-1"])
        self.assertEqual(2, code)
        self.assertIn("--max-hops", err.getvalue())
        self.assertIn("отрицател", err.getvalue())

    def test_the_blocking_cause_is_a_field_with_a_closed_vocabulary(self):
        """ПРИЧИНА — поле из `BLOCKS`, а не подстрока в прозе."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(flag):\n"
            '    return {"thing_axis": flag.attribute}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertIn(row["block"], census.BLOCKS)

    def test_an_unbound_name_is_told_apart_from_a_hop_limit(self):
        """ДВЕ причины РАЗЛИЧАЮТСЯ, и это вся польза поля.

        Слей их — и вопрос «что прячет предел» стал бы неотвечаем: ровно его
        цикл #1499 задавал заказу и получил неверный ответ из прозы.

        ⚠️ **Сцена ИСПРАВЛЕНА циклом #1500 (ADR-1320), и предмет её не тронут.**
        Здесь стояло `def measure(given): … given`, то есть имя, связанное
        ПАРАМЕТРОМ, — ярлык «не связано ни одним присваиванием» был ЛОЖЕН, и
        ложной была ПРЕДПОСЫЛКА сцены, а не утверждение пробы. Свободное имя
        (нигде в области не связанное) даёт тот же ярлык, и теперь это правда;
        параметр получил СВОЮ пробу
        (:meth:`test_a_parameter_is_bound_and_told_apart_from_a_free_name`).
        Это НЕ ослабление (инв. #16): различений стало БОЛЬШЕ на одно.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": nowhere}\n')})
        self.assertEqual(census.BLOCK_BINDING,
                         self.row(self.measure(root), "thing_axis")["block"])

    def test_the_deepest_block_wins_over_the_outer_door(self):
        """Причина берётся у САМОЙ ГЛУБОКОЙ двери, а не у внешнего узла.

        Внешним узлом здесь всегда является зов местной двери, и ярлык «дверь
        не в этом модуле» встал бы на ключ, который на деле упёрся в ПРЕДЕЛ
        ХОПА уровнем ниже — то есть поле отвечало бы о чужой причине.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def inner():\n"
            '    return "ось ИЗМЕРЕНА"\n\n\n'
            "def outer():\n"
            "    return inner()\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": outer()}\n')})
        row = self.row(self.measure(root, max_hops=1), "thing_axis")
        self.assertEqual(census.BLOCK_HOP, row["block"],
                         "ярлык внешней двери затёр причину глубокой")

    def test_the_tally_door_is_the_only_place_the_causes_are_counted(self):
        """Счёт по причинам спрашивают у ЕДИНСТВЕННОЙ двери `blocked_counts`.

        Своя копия счёта у читателя разошлась бы с полем, и «упирается в предел
        хопа» стало бы вторым местом правды.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): (
                "def measure():\n"
                '    return {"thing_axis": nowhere, '
                '"other_axis": nowhere.attr}\n'),
        })
        tally = dict(census.blocked_counts(self.measure(root)))
        self.assertEqual(1, tally.get(census.BLOCK_BINDING))
        self.assertEqual(1, tally.get(census.BLOCK_FORM))

    def test_a_row_without_the_field_is_named_and_not_counted_as_zero(self):
        """Пропажа поля — отдельный ярлык, а не молчание (инв. #17)."""
        census_doc = {"rows": [{"key": "thing_axis",
                                "verdict": census.VERDICT_UNMEASURED,
                                "why": "…"}]}
        self.assertEqual([("причина НЕ НАЗВАНА", 1)],
                         census.blocked_counts(census_doc))

    def test_an_index_taken_value_hits_the_limit_like_every_other_door(self):
        """Хоп у ИНДЕКСА — ТРЕТЬЯ дверь предела, и у неё своя сцена.

        Замер #1499 (мутация 3): объявленным убийцей стояла проба о том, что
        индекс РАЗРЕШАЕТСЯ, — она зелена и со снятым пределом, поэтому мутация
        ВЫЖИЛА при 52 зелёных. Различает двери только сцена, где значение
        берётся индексом ЗА пределом.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def leaf():\n"
            '    return ("ось ИЗМЕРЕНА", 1)\n\n\n'
            "def outer():\n"
            "    return leaf()[0]\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": outer()}\n')})
        at_one = self.row(self.measure(root, max_hops=1), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, at_one["kind"])
        self.assertEqual(census.BLOCK_HOP, at_one["block"])
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root, max_hops=2),
                                  "thing_axis")["kind"])

    def test_the_hop_cause_wins_over_a_sibling_cause_of_the_same_door(self):
        """РАЗЛИЧАЮЩАЯ сцена предпочтения: у двери ДВЕ слепых ветви РАЗНЫХ причин.

        Замер #1499 (мутация 5): прежняя сцена давала список причин из ОДНОГО
        элемента, и `blocks[0]` совпадал с предпочтением — мутация, снявшая
        предпочтение, ВЫЖИЛА. Здесь у двери два возврата: один упирается в
        чужой модуль, другой — в предел, и предпочтение есть ЕДИНСТВЕННОЕ, что
        решает ярлык.

        ⚠️ ДВЕ предпосылки сцены измерены, а не угаданы, и обе ломали её.
        (а) ПОРЯДОК: `_returns_of` обходит функцию `ast.walk`-ом, то есть В
        ШИРИНУ — возврат уровня тела виден РАНЬШЕ вложенного в `if`, поэтому
        непредпочитаемая причина обязана стоять ПЕРВОЙ по построению, а не по
        везению обхода. (б) РОД соседней причины: ЗОВ на самой границе хопа
        получает ярлык предела, а НЕ «дверь не в этом модуле», и это ВЕРНО —
        мера туда не ходила и о чужести двери ничего не знает. Две первые
        редакции сцены ставили соседом чужой зов, обе дали `blocks[0] ==
        BLOCK_HOP` и обе оставили мутацию ЭКВИВАЛЕНТНОЙ (замер #1499, прогоны
        2 и 3: «убита НЕ ТЕМ»). Соседом обязана быть причина, которой предел НЕ
        мешает, — форма значения.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def deeper():\n"
            '    return "ось ИЗМЕРЕНА"\n\n\n'
            "def door(flag):\n"
            "    if flag:\n"
            "        return deeper()\n"
            "    return flag.attribute\n\n\n"
            "def measure(flag):\n"
            '    return {"thing_axis": door(flag)}\n')})
        self.assertEqual(census.BLOCK_HOP,
                         self.row(self.measure(root, max_hops=1),
                                  "thing_axis")["block"])

    def test_the_tally_skips_rows_that_are_not_unmeasured(self):
        """Счёт причин спрашивают ТОЛЬКО у «не измерено».

        Замер #1499 (мутация 10): на сцене, где все ключи неизмерены, отсев по
        вердикту ничего не меняет и мутация ВЫЖИЛА. Различает его ключ с
        ИЗМЕРЕННЫМ вердиктом рядом: без отсева он попал бы в счёт с ярлыком
        «причина НЕ НАЗВАНА», то есть у прочитанного ключа завелась бы
        несуществующая причина.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): (
                "def measure():\n"
                '    return {"thing_axis": nowhere, '
                '"clear_axis": "вердикт"}\n'),
            "scripts|reader.py": 'def read(doc):\n    return doc["clear_axis"]\n',
        })
        tally = dict(census.blocked_counts(self.measure(root)))
        self.assertEqual({census.BLOCK_BINDING: 1}, tally)

    def test_a_rows_cause_comes_from_the_deepest_of_its_producers(self):
        """У ключа с НЕСКОЛЬКИМИ производителями причина берётся у глубокой двери.

        Замер #1499 (мутация 13): сцена с ОДНИМ производителем не отличает
        «первый» от «самый глубокий», и мутация ВЫЖИЛА. Здесь производителей
        два, и первый по порядку упирается в ЧУЖОЙ модуль.
        """
        root = self.scene(**{
            "scripts|aaa_first.py": (
                "def measure():\n"
                '    return {"thing_axis": foreign_thing()}\n'),
            "scripts|zzz_second.py": (
                "def deeper():\n"
                '    return "ось ИЗМЕРЕНА"\n\n\n'
                "def door():\n"
                "    return deeper()\n\n\n"
                "def measure():\n"
                '    return {"thing_axis": door()}\n'),
        })
        self.assertEqual(census.BLOCK_HOP,
                         self.row(self.measure(root, max_hops=1),
                                  "thing_axis")["block"])

    def test_the_default_limit_reaches_the_second_hop(self):
        """УМОЛЧАНИЕ предела доходит до второго хопа — и это ЗАМЕР, не константа.

        Замер #1499 (мутация 14): объявленным убийцей стояла проба, называющая
        предел ЯВНО обоими зовами, — умолчания она не читает вовсе, и откат к
        зашитой единице ВЫЖИЛ. Эта проба зовёт меру БЕЗ входа, и откат к
        единице её краснит.

        ⚠️ **Число насыщения ПЕРЕМЕРЕНО циклом #1500 и здесь БОЛЬШЕ не
        печатается.** Прежняя редакция говорила «1 → 2 меняет вердикт пяти
        ключей, 2 → 3 — ни одного»; после `ADR-1320` (формы связывания)
        замер на `e440ea18a` даёт 16 · 12 · 11 · 11, то есть насыщение
        сместилось на ТРЕТИЙ хоп. Умолчание этим циклом НЕ двинуто
        (прицепная починка ломает дифференциал) — живое число спрашивают у
        прибора, а не у докстринга.

        ⚠️ **После `ADR-1321` (умолчание 2 → 3) эта проба различает МЕНЬШЕ,
        и это сказано вслух, а не замазано (инв. #16).** Двухзвенная цепь
        зелена при ЛЮБОМ умолчании ≥ 2, поэтому здесь остался только откат к
        ЕДИНИЦЕ. Откат 3 → 2 красит
        `test_the_default_limit_reaches_the_third_hop`, а конечность предела —
        `test_the_default_limit_is_finite_and_says_so`: различений стало
        БОЛЬШЕ на две, а не меньше на одну. Проба не снята намеренно: откат к
        единице — отдельное утверждение, и терять его незачем.
        """
        root = self._door_chain()
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_the_hop_cause_is_reachable_and_its_absence_is_a_measured_zero(self):
        """Ветка «предел хопа» ДОСТИЖИМА — иначе ноль на умолчании был бы
        свойством меры, а не мира (урок «ветка третьего исхода может быть
        НЕДОСТИЖИМА»)."""
        root = self._door_chain()
        self.assertIn(census.BLOCK_HOP,
                      dict(census.blocked_counts(self.measure(root,
                                                              max_hops=1))))
        self.assertNotIn(census.BLOCK_HOP,
                         dict(census.blocked_counts(self.measure(root,
                                                                 max_hops=2))))


class BindingFormTest(SceneMixin, unittest.TestCase):
    """ФОРМЫ СВЯЗЫВАНИЯ имени — `ADR-1320`.

    До 20.12 карту имён набирали ровно `Assign` и `AnnAssign`, и имя,
    связанное любой другой формой, получало ЛОЖНУЮ причину «в этой области не
    связывается ни одним присваиванием». Замер на `e440ea18a`: ярлык несли
    ЧЕТЫРЕ ключа, и не связан не был НИ ОДИН.
    """

    def test_a_name_bound_by_a_def_is_a_callable_and_never_a_verdict(self):
        """ЖИВАЯ форма класса: реестр проб кладёт ФУНКЦИЮ.

        `{"peg_axis": probe_peg_axis}` — дословный producer
        `correlated_dependency_census.py:708`. Вердиктом это не станет ни на
        каком хопе, поэтому честный ответ — НАЗВАННЫЙ род «не вердикт», а не
        третий исход: третий исход обещал бы, что глубже ответ есть.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def probe_thing(policy):\n"
            '    return {"kind": "ok"}\n\n\n'
            "def measure():\n"
            '    return {"thing_axis": probe_thing}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_CALLABLE, row["kind"])
        self.assertEqual(census.VERDICT_NOT_A_VERDICT, row["verdict"])
        self.assertIsNone(row["block"])

    def test_a_name_bound_by_a_class_is_a_callable_too(self):
        """ОБРАТНАЯ половина того же утверждения на другой форме."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "class Thing:\n"
            "    pass\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": Thing}\n')})
        self.assertEqual(census.KIND_CALLABLE,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_a_lambda_value_is_a_callable_and_not_the_third_outcome(self):
        """Лямбда — то же утверждение, что `def`, но значением, а не именем."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": lambda x: x}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_CALLABLE, row["kind"])
        self.assertEqual(census.VERDICT_NOT_A_VERDICT, row["verdict"])

    def test_a_parameter_is_bound_and_told_apart_from_a_free_name(self):
        """ОБЕ половины: параметр СВЯЗАН, свободное имя — НЕТ.

        Это и есть предмет находки: прежде обе формы получали ОДИН ярлык, и
        «значение кладёт вызывающий» было неотличимо от «имени нет вовсе».
        Ошибка шла в сторону «не измерено», то есть тише красного теста.
        Известный член класса — `form_axis` (`ADR-1305`), чей `labels_why`
        есть ровно параметр.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(given):\n"
            '    return {"thing_axis": given, "free_axis": nowhere}\n')})
        got = self.measure(root)
        self.assertEqual(census.BLOCK_PARAM, self.row(got, "thing_axis")["block"])
        self.assertEqual(census.BLOCK_BINDING, self.row(got, "free_axis")["block"])

    def test_an_unpacked_name_is_resolved_by_its_place_in_the_tuple(self):
        """РАСПАКОВКА разрешается ПО МЕСТУ, и место решает род.

        Сложи места — и род одного элемента стал бы утверждением о другом:
        здесь нулевой элемент вердикт, первый число, и перепутать их нечем.
        Живая форма — `w_axis, w_why, w_ttl = worker(run_id)`
        (`check_card_claim.py:981`).
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def door():\n"
            '    return "ось ИЗМЕРЕНА", 7\n\n\n'
            "def measure():\n"
            "    verdict, count = door()\n"
            '    return {"thing_axis": verdict, "other_axis": count}\n')})
        got = self.measure(root)
        self.assertEqual(census.KIND_VERDICT, self.row(got, "thing_axis")["kind"])
        self.assertEqual(census.KIND_NUMBER, self.row(got, "other_axis")["kind"])

    def test_a_tuple_literal_base_resolves_by_place_as_well(self):
        """Та же дверь на перечне-литерале, без всякого зова."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    verdict, count = "ось ИЗМЕРЕНА", 7\n'
            '    return {"thing_axis": verdict, "other_axis": count}\n')})
        got = self.measure(root)
        self.assertEqual(census.KIND_VERDICT, self.row(got, "thing_axis")["kind"])
        self.assertEqual(census.KIND_NUMBER, self.row(got, "other_axis")["kind"])

    def test_the_index_door_and_the_unpack_door_are_the_same_one(self):
        """`f()[1]` и `a, b = f()` обязаны отвечать ОДНО И ТО ЖЕ.

        Своя копия разбора у распаковки разошлась бы с индексом, и один
        производитель читался бы по-разному в зависимости от того, как автор
        записал выборку, — второе место правды о том же месте в кортеже.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def door():\n"
            '    return "ось ИЗМЕРЕНА", ["a"]\n\n\n'
            "def measure():\n"
            "    _head, tail = door()\n"
            '    return {"thing_axis": tail, "other_axis": door()[1]}\n')})
        got = self.measure(root)
        self.assertEqual(self.row(got, "other_axis")["kind"],
                         self.row(got, "thing_axis")["kind"])
        self.assertEqual(census.KIND_COLLECTION,
                         self.row(got, "thing_axis")["kind"])

    def test_a_starred_unpack_target_is_always_a_collection(self):
        """Звёздная цель — список по грамматике, а не по догадке."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(rows):\n"
            "    first, *rest = rows\n"
            '    return {"thing_axis": rest}\n')})
        self.assertEqual(census.KIND_COLLECTION,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_the_unpack_element_hits_the_hop_limit_like_every_other_door(self):
        """У распаковки СВОЙ предел, и РАЗЛИЧАЕТ его только эта сцена.

        Живой член — `pairing_axis` (`acceptance_tree_capability.py:755`): на
        пределе 2 он упирается в хоп, на 3 разрешается. Но упирается он там в
        предел ЗОВА внутри двери, а не в предел САМОЙ распаковки.

        ⚠️ **Предпосылка сцены ИЗМЕРЕНА мутацией (замер #1500, мутация 12).**
        Первая редакция ставила распаковку в области САМОГО производителя и
        прятала за ней ЗОВ — такая сцена зелена и без предела у распаковки:
        ярлык предела ставит ЗОВ, стоящий на границе (дословно урок #1499 (б)).
        Различает только двойная глубина: распаковка внутри двери, а за нею —
        значение, разрешимое БЕЗ единого хопа (строковая константа). Сними
        предел у распаковки — и мера объявит ВЕРДИКТ о цепочке, которой не
        показала; оставь — третий исход с НАЗВАННЫМ пределом.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def source():\n"
            '    return "ось ИЗМЕРЕНА", 1\n\n\n'
            "def door():\n"
            "    head, _tail = source()\n"
            "    return head\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": door()}\n')})
        at_two = self.row(self.measure(root, max_hops=2), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, at_two["kind"])
        self.assertEqual(census.BLOCK_HOP, at_two["block"])
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root, max_hops=3),
                                  "thing_axis")["kind"])

    def test_an_imported_name_is_the_foreign_door_not_an_unbound_name(self):
        """Импорт — та же чужесть, что у чужого зова, и ярлык у них ОДИН."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "from elsewhere import verdict_of\n\n\n"
            "def measure():\n"
            '    return {"thing_axis": verdict_of}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_FOREIGN, row["block"])

    def test_a_loop_target_names_its_form_instead_of_claiming_it_is_unbound(self):
        """Форма, рода не объявляющая, НАЗЫВАЕТСЯ — и это не «имя не связано».

        Обе половины рядом: цель обхода получает `форма связывания не
        разобрана` с НАЗВАННОЙ формой в прозе, а свободное имя — свой ярлык.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(rows):\n"
            "    for row in rows:\n"
            "        pass\n"
            '    return {"thing_axis": row, "free_axis": nowhere}\n')})
        got = self.measure(root)
        row = self.row(got, "thing_axis")
        self.assertEqual(census.BLOCK_BIND_FORM, row["block"])
        self.assertIn(census.BIND_LOOP, row["why"])
        self.assertEqual(census.BLOCK_BINDING,
                         self.row(got, "free_axis")["block"])

    def test_an_unparsed_binding_among_several_makes_the_whole_name_unmeasured(self):
        """Неразобранное связывание — ТРЕТИЙ ИСХОД, а не слагаемое к отбросу.

        Тот же порядок, что у ветви выбора (`ADR-1318`): объяви род по
        разобранной половине — и мера ответит о выражении, половины которого
        не видела. Цена ИЗМЕРЕНА на живом дереве: `artifact_axis` и
        `pairing_axis` до `ADR-1320` читались родом, выведенным из ОДНОГО из
        ДВУХ своих связываний.

        ⚠️ **Предпосылка сцены ИЗМЕРЕНА, а не задумана.** Первая редакция
        связывала имя ДВУМЯ ОБЫЧНЫМИ присваиваниями — такую сцену видит и
        СТАРЫЙ прибор, и она была зелена на `e440ea18a`, то есть не различала
        ничего (положительный контроль назвал её единственной из тринадцати).
        Различает только связывание формой, СТАРОМУ прибору НЕВИДИМОЙ, —
        распаковкой, и это дословно форма обоих живых членов.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            "    _head, thing = foreign_door()\n"
            '    thing = "ось ИЗМЕРЕНА"\n'
            '    return {"thing_axis": thing}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_FOREIGN, row["block"])

    def test_every_named_block_stays_inside_the_closed_vocabulary(self):
        """Новые причины — ЧЛЕНЫ замкнутого словаря, а не вторая правда рядом."""
        for block in (census.BLOCK_PARAM, census.BLOCK_BIND_FORM):
            self.assertIn(block, census.BLOCKS)


class ChoiceBranchTest(SceneMixin, unittest.TestCase):
    """ВЫБОР (`a or b`, `a if c else b`) — ADR-1318.

    Не разобранная ВЕТВЬ есть третий исход ВСЕГО выбора. До 20.12 мера
    отбрасывала её (`kinds.discard(KIND_UNPARSED)`) и объявляла род по
    оставшимся ветвям — то есть отвечала о выражении, половины которого не
    видела. Каждая проба держит ОБЕ половины своей оси: без обратной она была
    бы зелена и на мере, которая отвечает «не измерено» ВСЕГДА.
    """

    def test_an_unparsed_branch_makes_the_whole_choice_the_third_outcome(self):
        """ПРЯМАЯ половина: слепая ветвь `if/else` красит ВЕСЬ выбор.

        Форма взята с живого дерева: вторая ветвь — `None`, то есть по таблице
        родов ВЕРДИКТ («названное отсутствие наблюдения»). Отбрось первую — и
        мера уверенно скажет «выбор из вердиктов» про выражение, чья первая
        половина ей неизвестна.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('outside.thing if flag else None')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])

    def test_a_choice_of_parsed_verdicts_is_still_a_verdict(self):
        """ОБРАТНАЯ половина той же оси: разобранный выбор вердиктом ОСТАЁТСЯ.

        Без неё «не разобрано» стало бы ответом на ЛЮБОЙ выбор, и мера
        перестала бы различать что бы то ни было.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): producer(
            '"ось ИЗМЕРЕНА" if flag else "ось НЕ ИЗМЕРЕНА"')})
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_an_unparsed_branch_of_an_or_is_the_third_outcome_too(self):
        """`or` — ВТОРАЯ форма того же узла, и живой член класса носит её.

        `form_axis_verdict` возвращает `(labels_why or "род ЧИТАЕТСЯ у двери")`,
        где `labels_why` — параметр: мера его не разрешает, и до ADR-1318
        отвечала об этом возврате «вердикт». Сцена `if/else` этой формы не
        покрывает: `ast.BoolOp` и `ast.IfExp` берут ветви РАЗНЫМИ полями узла.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('nowhere.at.all or "ось ИЗМЕРЕНА"')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])

    def test_a_parsed_or_of_verdicts_is_still_a_verdict(self):
        """ОБРАТНАЯ половина формы `or`: обе ветви разобраны ⇒ вердикт."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): producer(
            'axis or "по умолчанию"', extra='    axis = "ось ИЗМЕРЕНА"\n')})
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(root), "thing_axis")["kind"])

    def test_a_choice_of_homogeneous_non_verdicts_keeps_that_kind(self):
        """Однородный НЕ-вердикт остаётся собой, а не уходит в «не измерено».

        Звено «выбор из однородных значений» слепая ветвь не отменяет: словарь
        в обеих ветвях есть ось-ОБЪЕКТ, и предметом она не является.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): producer(
            '{"measured": True} if flag else {"measured": False}')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_NESTED, row["kind"])
        self.assertEqual(census.VERDICT_NOT_A_VERDICT, row["verdict"])

    def test_a_choice_of_different_parsed_kinds_keeps_its_own_reason(self):
        """РАЗНЫЕ разобранные рода — СВОЯ причина, а не «ветвь не разобрана».

        Два «не измерено» чинятся разным: слепую ветвь закрывает хоп меры,
        разнородный выбор — правка ПРОИЗВОДИТЕЛЯ. Склей причины — и адресат
        починки стал бы неизвестен.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): producer(
            '{"measured": True} if flag else "ось ИЗМЕРЕНА"')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertIn("РАЗНЫХ родов", row["why"])
        self.assertNotIn("ветвь выбора не разобрана", row["why"])

    def test_the_blind_branch_carries_the_reason_of_that_branch(self):
        """Причина НАЗВАНА, а не обобщена: третий исход без причины — ноль."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('door() if flag else None')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertIn("ветвь выбора не разобрана", row["why"])
        self.assertIn("door()", row["why"],
                      "причина слепой ветви не доехала до отчёта")

    def test_the_cause_axis_shape_is_no_longer_a_fabricated_disagreement(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ аварии 20.12 — настоящие байты `cause_axis`.

        Один производитель кладёт словарный литерал, второй —
        `rep.get(...) if isinstance(...) else None`. До ADR-1318 второй
        отвечал «выбор из вердиктов», сталкивался с `nested` первого, и мера
        ОБЪЯВЛЯЛА находку «производители кладут РАЗНЫЕ рода», которой в мире не
        было: за ней заказ G1270 п. 5 послал следующий цикл чинить код, где
        чинить нечего. Исход обязан остаться третьим, но причина — СВОЕЙ.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"):
                'def unmeasured():\n'
                '    return {"thing_axis": {"status": "unmeasured"}}\n\n\n'
                'def measured(rep):\n'
                '    return {"thing_axis": (rep.get("thing_axis")\n'
                '                           if isinstance(rep.get("thing_axis"),'
                ' dict) else None)}\n',
        })
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])
        self.assertIn("ветвь выбора не разобрана", row["why"])
        self.assertNotIn("РАЗНЫЕ рода", row["why"],
                         "мера снова ВЫДУМАЛА расхождение производителей")


class ProducerIsNotASceneTest(SceneMixin, unittest.TestCase):
    """Сцена тестов производителем НЕ является — несущая половина меры."""

    def test_a_reader_inside_a_test_scene_counts_as_a_reader(self):
        """ПРЯМАЯ половина: контроль в тесте делает ось ПРОЧИТАННОЙ.

        Посчитай сцену производителем — и её же чтения окажутся «внутри
        производителя»: ПОЧИНЕННАЯ ось снова прочлась бы предметом. Это
        fail-OPEN наоборот — находкой объявляется исправленное.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"'),
            TEST_REL.replace("/", "|"): (
                "def test_it(got):\n"
                '    assert got["thing_axis"]\n'
                '    scene = {"thing_axis": "сцена"}\n'
                "    return scene\n"),
        })
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_READ, row["verdict"])
        self.assertEqual([f"{PRODUCER_REL}:2"], row["producers"],
                         "сцена попала в производители")
        self.assertEqual([f"{TEST_REL}:3"], row["scene_producers"],
                         "сцена не названа сценой")

    def test_a_key_only_produced_by_tests_is_named_and_is_not_the_subject(self):
        """ОБРАТНАЯ половина: у ключа без боевого производителя свой род.

        Объяви его предметом — и перепись принялась бы «чинить» сцены.
        """
        root = self.scene(**{TEST_REL.replace("/", "|"):
                             'SCENE = {"thing_axis": "сцена"}\n'})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_SCENE_ONLY, row["verdict"])


class NoProducerTest(SceneMixin, unittest.TestCase):
    """У ключа без боевого производителя ДВА рода, и они различимы."""

    def test_a_key_asked_only_by_tests_is_scene_vocabulary(self):
        """Словарь СЦЕН предметом не является и в вилку не идёт.

        Собственная батарея этого прибора произносит `thing_axis` десятками
        зовов и ни разу — ключом словаря: без различения она добавляла в
        ВЕРХНИЙ край вилки два своих ключа (замер 19.12: 49 против 47). Мера,
        платящая за свой словарь, отвечает о себе, а не о дереве.
        """
        root = self.scene(**{TEST_REL.replace("/", "|"): (
            "def test_it(doc):\n"
            '    assert doc["thing_axis"]\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_SCENE_ONLY, row["verdict"])

    def test_a_key_asked_by_a_live_file_without_a_producer_is_unmeasured(self):
        """ОБРАТНАЯ половина: боевой читатель ключа, которого никто не кладёт,
        — третий исход с НАЗВАННОЙ причиной, а не «словарь сцен».

        Склей их — и «читаем то, чего никто не пишет» молча ушло бы в чисто.
        """
        root = self.scene(**{OTHER_REL.replace("/", "|"): (
            "def show(doc):\n"
            '    return doc["thing_axis"]\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])
        self.assertIn("боевой файл", row["why"])


class ReaderStrengthTest(SceneMixin, unittest.TestCase):
    """У чтения ДВЕ силы, и схлопывать их нельзя."""

    def _with_reader(self, body: str) -> dict:
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"'),
            OTHER_REL.replace("/", "|"): body,
        })
        return self.row(self.measure(root), "thing_axis")

    def test_no_reader_at_all_is_the_subject(self):
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('"ось ИЗМЕРЕНА"')})
        self.assertEqual(census.VERDICT_SUBJECT,
                         self.row(self.measure(root), "thing_axis")["verdict"])

    def test_a_subscript_read_is_strong(self):
        row = self._with_reader('def show(doc):\n    return doc["thing_axis"]\n')
        self.assertEqual(census.VERDICT_READ, row["verdict"])
        self.assertTrue(row["readers_strong"])

    def test_a_literal_key_passed_to_a_call_is_strong(self):
        """Вторая форма, которую мерил ADR-1313: `observed(doc, "ключ")`."""
        row = self._with_reader(
            'def show(doc):\n    return observed(doc, "thing_axis", kind=str)\n')
        self.assertEqual(census.VERDICT_READ, row["verdict"])

    def test_a_mention_in_a_sequence_is_weak_and_gets_its_own_verdict(self):
        """Слабое чтение — ВЕРХНИЙ край вилки, не предмет и не «чисто».

        Сложи его с предметом — и починка «усилить утверждение» читалась бы
        как ненайденная; объяви чистым — и перечисление имён сошло бы за
        контроль.
        """
        row = self._with_reader(
            'KEYS = ("thing_axis", "other")\n')
        self.assertEqual(census.VERDICT_MENTIONED, row["verdict"])
        self.assertEqual([], row["readers_strong"])
        self.assertTrue(row["readers_weak"])

    def test_a_read_inside_the_producer_itself_is_not_a_reader(self):
        """Несущая половина класса: своя дверь читателем НЕ является.

        Ровно эта форма и была предметом ADR-1313 — `dynamic_import_battery_census.py`
        завёл дверь `_form_axis_of` В СЕБЕ, и ось всё равно оставалась без
        контроля: спросить её можно было только прогоном по живому дереву, то
        есть по той стороне, где она не слепа никогда. Зачти своё чтение — и
        предмет стал бы пуст ровно у того производителя, ради которого мера
        написана.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def _axis_of(doc):\n"
            '    return doc["thing_axis"]\n\n\n'
            "def measure():\n"
            '    return {"thing_axis": "ось ИЗМЕРЕНА"}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_SUBJECT, row["verdict"])
        self.assertEqual([], row["readers_strong"],
                         "чтение внутри производителя зачтено читателем")

    def test_an_assignment_in_a_foreign_file_does_not_make_it_a_reader(self):
        """РАЗЛИЧАЮЩАЯ сцена: ключу присваивает ЧУЖОЙ файл, не производитель.

        Прежняя сцена этой оси ставила присваивание в тот же файл, который
        ключ и производит, — а чтения производителя отсеиваются другой веткой,
        поэтому мутация «присваивание есть чтение» ВЫЖИВАЛА при зелёном наборе.
        Мутация без различающей сцены выживает, и выжившую записывают, а не
        замазывают.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"'),
            OTHER_REL.replace("/", "|"): (
                "def fill(doc):\n"
                '    doc["thing_axis"] = "переписали"\n'),
        })
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_SUBJECT, row["verdict"])
        self.assertEqual([], row["readers_strong"],
                         "присваивание в чужом файле зачтено чтением")

    def test_a_test_that_only_writes_the_key_asserts_nothing_about_it(self):
        """РАЗЛИЧАЮЩАЯ сцена отсева присваиваний: пишет ТЕСТ, а не боевой файл.

        Прежние две сцены этой оси мутацию не убивали, и это ЗАМЕР, а не
        недосмотр: присваивание индексу само делает файл ПРОИЗВОДИТЕЛЕМ, а
        чтения производителя отсеивает другая ветка — то есть у боевого файла
        отсев избыточен. Он НЕ избыточен ровно у ТЕСТА: тест производителем не
        считается, и его запись, зачтённая чтением, объявила бы ось
        прочитанной, хотя о ЗНАЧЕНИИ она не утверждает ничего.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"'),
            TEST_REL.replace("/", "|"): (
                "def test_it(doc):\n"
                '    doc["thing_axis"] = "подложили"\n'),
        })
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_SUBJECT, row["verdict"])
        self.assertEqual([], row["readers_strong"],
                         "запись в тесте зачтена чтением")

    def test_an_assignment_to_the_key_is_production_not_reading(self):
        """`doc["ключ"] = …` есть ПРОИЗВОДСТВО. Зачти его чтением — и любой
        производитель оказался бы сам себе читателем, то есть предмет стал бы
        пуст ПО ПОСТРОЕНИЮ."""
        root = self.scene(**{OTHER_REL.replace("/", "|"): (
            "def fill(doc):\n"
            '    doc["thing_axis"] = "ось ИЗМЕРЕНА"\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_SUBJECT, row["verdict"])
        self.assertEqual([], row["readers_strong"])


class SurfaceIsAnInputTest(SceneMixin, unittest.TestCase):
    """Охват — ВХОД (урок ADR-1219), и умолчание ПЕЧАТАЕТСЯ."""

    def test_the_named_root_bounds_what_the_measure_can_see(self):
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"'),
            OTHER_REL.replace("/", "|"): 'def s(d):\n    return d["thing_axis"]\n',
        })
        both = self.measure(root, "scripts")
        self.assertEqual(census.VERDICT_READ,
                         self.row(both, "thing_axis")["verdict"])
        narrow = census.measure(root, [root / "spa_core"], "сцена")
        self.assertEqual([], narrow["rows"], "охват не ограничил поверхность")

    def test_the_default_surface_is_printed_and_not_hidden(self):
        got = census.main(["--repo-root", str(self.scene()), "--json"])
        self.assertEqual(2, got, "пустая поверхность обязана быть НЕ ИЗМЕРЕНО")

    def test_an_empty_surface_is_not_a_measured_zero(self):
        """Третий исход у самого прибора: каталога нет ⇒ код 2, не 0.

        Иначе «прибор не нашёл ни файла» было бы неотличимо от «предмета нет».
        """
        empty = census.measure(pathlib.Path("/nonexistent-root"),
                               [pathlib.Path("/nonexistent-root/scripts")],
                               "сцена")
        code, why = census.verdict_code(empty)
        self.assertEqual(2, code)
        self.assertIn("ни одного файла", why)


class KnownMemberTest(SceneMixin, unittest.TestCase):
    """Известный член — калибровка. Потерян ⇒ ОТКАЗ, а не меньшее число."""

    def test_losing_a_known_member_refuses_with_code_two(self):
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             producer('"ось ИЗМЕРЕНА"')})
        code, why = census.verdict_code(self.measure(root))
        self.assertEqual(2, code)
        self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)

    def test_a_known_member_in_the_surface_does_not_refuse_by_its_verdict(self):
        """ОБРАТНАЯ половина: ПОЧИНЕННЫЙ известный член отказа не даёт.

        Потребуй у него вердикта «предмет» — и мера краснела бы на ВЕРНОМ
        состоянии дерева; потребуй «чисто» — и она отказывалась бы на том
        дереве, ради которого написана.
        """
        files = {PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"')}
        for key in census.KNOWN_MEMBERS:
            files[f"scripts|{key}_producer.py"] = (
                f'def measure():\n    return {{"{key}": "вердикт"}}\n')
            files[f"spa_core|tests|test_{key}.py"] = (
                f'def test_it(doc):\n    assert doc["{key}"]\n')
        got = self.measure(self.scene(**files))
        states = {m["key"]: m["state"] for m in census.known_member_state(got)}
        self.assertEqual({"в поверхности"}, set(states.values()), states)
        code, _ = census.verdict_code(got)
        self.assertEqual(1, code, "предмет сцены назван ⇒ код 1")


class VerdictCodeTest(SceneMixin, unittest.TestCase):
    """Три исхода кода возврата различимы (инв. #17)."""

    def _with_known(self, **extra: str) -> dict:
        files = dict(extra)
        for key in census.KNOWN_MEMBERS:
            files[f"scripts|{key}_producer.py"] = (
                f'def measure():\n    return {{"{key}": "вердикт"}}\n')
            files[f"spa_core|tests|test_{key}.py"] = (
                f'def test_it(doc):\n    assert doc["{key}"]\n')
        return self.measure(self.scene(**files))

    def test_zero_is_a_measured_zero(self):
        code, why = census.verdict_code(self._with_known())
        self.assertEqual(0, code)
        self.assertIn("ЗАМЕР нуля", why)

    def test_one_names_the_subject(self):
        code, why = census.verdict_code(self._with_known(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"')}))
        self.assertEqual(1, code)
        self.assertIn("предмет", why)

    def test_one_is_also_given_when_only_the_upper_edge_is_non_zero(self):
        """Предмета нет, а вилка не сошлась — это НЕ ноль.

        Верни здесь 0 — и «мы не разобрали двадцать ключей» стало бы
        неотличимо от «класс пуст».
        """
        code, why = census.verdict_code(self._with_known(**{
            PRODUCER_REL.replace("/", "|"): producer('outside.thing')}))
        self.assertEqual(1, code)
        self.assertIn("ВЕРХНИЙ край", why)


class ProberHygieneTest(unittest.TestCase):
    """Прибор не ослепляет себя и ничего не чинит."""

    def setUp(self) -> None:
        self.source = pathlib.Path(str(census.__file__)).read_text(encoding="utf-8")
        self.tree = ast.parse(self.source)

    def test_the_prober_does_not_speak_its_own_anchors(self):
        """Литерал известного члена В КОДЕ прибора ослепил бы меру на нём.

        Замер: с литералами `scripts/axis_verdict_reader_census.py:151` вышел
        вторым производителем `form_axis` рядом с настоящим, а при наборе
        кортежем стал бы его СЛАБЫМ читателем — ось замолчала бы о своём же
        якоре. Контроль меряется AST: подстрочная мерка краснела бы на прозе.
        """
        spoken = [n.value for n in ast.walk(self.tree)
                  if isinstance(n, ast.Constant) and isinstance(n.value, str)
                  and n.value in census.KNOWN_MEMBERS]
        self.assertEqual([], spoken,
                         f"прибор произносит свои якоря литералами: {spoken}")

    def test_the_prober_writes_nothing(self):
        """Перепись только ЧИТАЕТ: ни одной записи на диск (инв. #14 и data/)."""
        writes = [n for n in ast.walk(self.tree)
                  if isinstance(n, ast.Call)
                  and isinstance(n.func, ast.Attribute)
                  and n.func.attr in {"write_text", "write_bytes", "mkdir",
                                      "unlink", "rmtree", "atomic_save"}]
        self.assertEqual([], [ast.unparse(n) for n in writes])

    def test_the_surface_rejects_code_fragments_that_merely_end_in_axis(self):
        """Поверхность — ИМЕНА ключей, а не строки, кончающиеся на `_axis`.

        Первая редакция меры их не отсеивала: 45 «НЕ РАЗОБРАНО» из 62, среди
        них `spa_core.monitoring.list_day_axis` и кусок кода
        `rec["worker_axis"] = w_axis`. Прибор отвечал о СВОЁМ словаре.
        """
        self.assertTrue(census.interesting_key("thing_axis"))
        self.assertTrue(census.interesting_key("thing_axis_measured"))
        for junk in ("_axis", "_axis_measured", "_cross_axis",
                     "spa_core.monitoring.list_day_axis",
                     '        rec["worker_axis"] = w_axis', "counts.day_axis",
                     "axis", "thing_axes"):
            self.assertFalse(census.interesting_key(junk), junk)


class CalleeDoorNatureTest(SceneMixin, unittest.TestCase):
    """ПРИРОДА невзятой двери зова ИЗМЕРЯЕТСЯ, а не предполагается — ADR-1322.

    До 20.12 ярлык «дверь не в этом модуле» доставался ЛЮБОМУ зову, чьего
    имени нет среди модульных `def`. Замер на `873031107` разложил носившую
    его группу из ЧЕТЫРЁХ ключей живого дерева: ВЕРЕН ярлык был у ОДНОГО
    (`day_axis`, настоящий импорт), а `cause_axis` (`row.get(...)`),
    `schedule_axis` (`next(...)`) и `worker_axis` (`worker` — параметр) носили
    ЛОЖНУЮ причину. Ошибка шла в ОПАСНУЮ сторону: она звала следующий цикл
    чинить «один хоп через помощника», которого у трёх из четырёх нет вовсе.

    У каждой оси здесь ОБЕ половины: прямая (причина НАЗВАНА своя) и обратная
    (на сцене, где дверь и правда местная или и правда чужая, ответ ПРЕЖНИЙ).
    """

    def test_a_method_call_is_its_own_cause_and_not_a_foreign_module(self):
        """`obj.name()` к модульным `def` отношения не имеет — ярлык СВОЙ."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": payload.get("verdict")}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_METHOD, row["block"])
        self.assertIn(".get()", row["why"])

    def test_a_method_is_never_resolved_against_a_like_named_local_door(self):
        """САМАЯ ОПАСНАЯ половина: совпадение имён давало УВЕРЕННО ЛОЖНЫЙ род.

        Сцена подаёт модуль, у которого ЕСТЬ своя `def get()`, возвращающая
        строку, и производителя, зовущего `payload.get(...)` — СОВСЕМ ДРУГУЮ
        дверь. Прежняя мера брала имя `get` у атрибута, находила его среди
        модульных функций и отвечала «вердикт»: не «не измерено», а ОТВЕТ, и
        ответ ложный. Замер 20.12: таких совпадений в дереве **40 051**.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            'def get():\n'
            '    return "вердикт местной двери"\n\n\n'
            "def measure(payload):\n"
            '    return {"thing_axis": payload.get("verdict")}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_METHOD, row["block"])
        self.assertNotEqual(census.KIND_VERDICT, row["kind"])

    def test_a_plain_call_to_that_same_local_door_is_still_resolved(self):
        """ОБРАТНАЯ половина: местную дверь зовут ИМЕНЕМ — и она открывается.

        Без неё проба выше зелена и на мере, которая не разрешает НИЧЕГО.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            'def get():\n'
            '    return "вердикт местной двери"\n\n\n'
            "def measure():\n"
            '    return {"thing_axis": get()}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertIsNone(row["block"])

    def test_a_builtin_door_is_told_apart_from_a_foreign_module(self):
        """`next()` не объявлен НИ ОДНИМ модулем — «иди за импортом» тут мимо."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(votes):\n"
            "    axis = next(iter(votes), None)\n"
            '    return {"thing_axis": axis}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_BUILTIN, row["block"])
        self.assertIn("next()", row["why"])

    def test_a_local_door_shadowing_a_builtin_name_is_still_local(self):
        """ОБРАТНАЯ половина: имя встроенной двери, занятое СВОИМ `def`.

        Ярлык «встроена в язык» обязан проигрывать местному объявлению —
        иначе мера отвечала бы о двери, которой в этом модуле нет.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def next(votes):\n"
            '    return "вердикт своей двери"\n\n\n'
            "def measure(votes):\n"
            '    return {"thing_axis": next(votes)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertIsNone(row["block"])

    def test_a_callee_bound_by_a_parameter_names_the_parameter(self):
        """Дверь, которую кладёт ВЫЗЫВАЮЩИЙ, — причина `имя связано параметром`.

        `ADR-1320` завёл эту причину ради имени-ЗНАЧЕНИЯ и не донёс её до
        имени-ДВЕРИ: карта имён была набрана и у зова не спрашивалась вовсе.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(worker=None):\n"
            '    return {"thing_axis": worker()}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_PARAM, row["block"])
        self.assertIn(census.BIND_PARAM, row["why"])

    def test_a_callee_bound_by_nothing_at_all_is_still_the_foreign_door(self):
        """ОБРАТНАЯ половина: имя, НЕ связанное ничем, — чужая дверь как была.

        Потребуй у меры «всякая неместная дверь имеет свою причину» — и ярлык
        `дверь не в этом модуле` стал бы недостижимым, то есть мы обменяли бы
        одну ложную причину на другую.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": verdict_of_elsewhere()}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_FOREIGN, row["block"])

    def test_an_imported_callee_keeps_the_foreign_cause_it_earned(self):
        """Настоящий импорт — ярлык ВЕРЕН и остаётся: это живой `day_axis`."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "from spa_core.monitoring.elsewhere import day_axis_of_list\n\n\n"
            "def measure(items):\n"
            '    return {"thing_axis": day_axis_of_list(items)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_FOREIGN, row["block"])
        self.assertIn(census.BIND_IMPORT, row["why"])

    def test_the_door_nature_is_asked_before_the_hop_limit(self):
        """Предел объясняет ТОЛЬКО ту дверь, которую прибор МОГ БЫ открыть.

        Зову метода не поможет никакая глубина, и ярлык «предел хопа» звал бы
        поднять предел — покупку, не купленную ничем. Обратная половина рядом:
        МЕСТНАЯ дверь на том же нулевом пределе ярлык предела получает.
        """
        method = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": payload.get("verdict")}\n')})
        local = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            'def door():\n    return "вердикт"\n\n\n'
            "def measure():\n"
            '    return {"thing_axis": door()}\n')})
        self.assertEqual(
            census.BLOCK_METHOD,
            self.row(self.measure(method, max_hops=0), "thing_axis")["block"])
        self.assertEqual(
            census.BLOCK_HOP,
            self.row(self.measure(local, max_hops=0), "thing_axis")["block"])

    def test_the_unpack_form_gets_the_same_cause_as_the_direct_call(self):
        """`a, b = worker()` и `worker()` — ОДНА дверь, значит одна причина.

        Предмет `ADR-1322` на живом дереве (`worker_axis`) заблокирован именно
        РАСПАКОВКОЙ, а у неё была СВОЯ копия ответа про чужой модуль: разойдись
        две формы — и один производитель читался бы по-разному в зависимости от
        того, как автор записал выборку.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(worker=None):\n"
            "    w_axis, _why = worker(1)\n"
            '    return {"thing_axis": w_axis}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_PARAM, row["block"])

    def test_a_method_call_in_an_index_base_is_a_method_not_a_shapeless_form(self):
        """Зов метода в базе выборки — СВОЯ природа, а не общий «форма».

        Прежде он падал в ответ «база индекса не является зовом местной двери»,
        которым та же ветвь отвечает и про имя, и про вложенную выборку.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": payload.split(",")[0]}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_METHOD, row["block"])

    def test_the_builtin_vocabulary_is_asked_of_the_language(self):
        """Словарь встроенных имён спрашивается у языка, а не набирается.

        Набранный список отвечал бы «кто сегодня пришёл в голову автору», и
        всякое забытое в нём имя получало бы ЛОЖНУЮ причину про чужой модуль.
        Контроль различает: имена, которых в ИСХОДНИКЕ прибора нет ни разу,
        словарь всё равно знает.
        """
        import builtins as _b
        self.assertEqual(frozenset(dir(_b)), census._BUILTIN_NAMES)
        source = pathlib.Path(census.__file__).read_text(encoding="utf-8")
        unspelled = [n for n in ("vars", "divmod", "issubclass")
                     if n not in source]
        self.assertTrue(unspelled, "контроль выродился: имена попали в исходник")
        for name in unspelled:
            self.assertIn(name, census._BUILTIN_NAMES)

    def test_the_callee_door_is_the_only_place_that_judges_a_callee(self):
        """Дверь ОДНА, и это меряется AST, а не глазами.

        Своя копия у второго читателя зова и была предметом: `_element_kind`
        отвечала про чужой модуль сама, не спросив карту имён.
        """
        tree = ast.parse(pathlib.Path(census.__file__).read_text(
            encoding="utf-8"))
        door = [n for n in tree.body
                if isinstance(n, ast.FunctionDef) and n.name == "callee_block"]
        self.assertEqual(1, len(door), "дверь обязана быть ровно одна")
        callers = {
            fn.name for fn in ast.walk(tree)
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                    and c.func.id == "callee_block" for c in ast.walk(fn))}
        self.assertEqual({"_element_kind", "value_kind"}, callers)
        # Ни один читатель зова не достаёт модульную функцию в обход двери.
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef) or fn.name not in callers:
                continue
            bypass = [ast.unparse(c) for c in ast.walk(fn)
                      if isinstance(c, ast.Call)
                      and isinstance(c.func, ast.Attribute)
                      and c.func.attr == "get"
                      and isinstance(c.func.value, ast.Name)
                      and c.func.value.id == "funcs"]
            self.assertEqual([], bypass, f"{fn.name} судит зов в обход двери")

    def test_two_binding_forms_at_once_claim_neither_of_their_causes(self):
        """Имя, связанное ДВУМЯ формами, причины ОДНОЙ из них не получает.

        Тот же порядок, что у `BLOCK_MIXED` у родов: выбери любую — и мера
        ответит о форме, которой половины связываний не видела. Это ЖИВАЯ форма:
        `worker_axis` на дереве связан и параметром, и присваиванием.
        """
        live = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(worker=None):\n"
            "    worker = worker or fallback\n"
            '    return {"thing_axis": worker()}\n')})
        row = self.row(self.measure(live), "thing_axis")
        self.assertEqual(census.BLOCK_BIND_FORM, row["block"])
        self.assertIn(census.BIND_PARAM, row["why"])
        self.assertIn(census.BIND_EXPR, row["why"])
        # ⚠️ Сцена выше РАЗЛИЧАЕТ не всё: у неё первой формой по алфавиту идёт
        # `выражение присваивания`, причины в словаре НЕ имеющее, — то есть
        # «возьми причину первой формы» дало бы ТОТ ЖЕ ответ, и мутация этого
        # порядка ВЫЖИЛА (замер #1502, M06). Различает только пара, чья ПЕРВАЯ
        # форма причину имеет: `импорт` (и) стои́т до `параметр` (п).
        picky = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(door=None):\n"
            "    from elsewhere import door\n"
            '    return {"thing_axis": door()}\n')})
        mixed = self.row(self.measure(picky), "thing_axis")
        self.assertEqual(census.BLOCK_BIND_FORM, mixed["block"])
        self.assertIn(census.BIND_IMPORT, mixed["why"])
        self.assertIn(census.BIND_PARAM, mixed["why"])

    def test_a_parameter_shadowing_a_builtin_is_the_parameter(self):
        """Местное связывание ПОБЕЖДАЕТ встроенное имя — иначе мера ответит о
        двери, которой в этой области нет.

        Обратная половина проверки «встроенная дверь» стои́т рядом: тот же
        `next` БЕЗ параметра остаётся встроенным.
        """
        shadowed = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(next=None):\n"
            '    return {"thing_axis": next()}\n')})
        plain = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(votes):\n"
            '    return {"thing_axis": next(votes, None)}\n')})
        self.assertEqual(
            census.BLOCK_PARAM,
            self.row(self.measure(shadowed), "thing_axis")["block"])
        self.assertEqual(
            census.BLOCK_BUILTIN,
            self.row(self.measure(plain), "thing_axis")["block"])

    def test_both_new_causes_are_members_of_the_closed_vocabulary(self):
        """Новые причины — ЧЛЕНЫ замкнутого словаря, а не вторая правда рядом."""
        for block in (census.BLOCK_METHOD, census.BLOCK_BUILTIN):
            self.assertIn(block, census.BLOCKS)
        self.assertEqual(len(census.BLOCKS), len(set(census.BLOCKS)))

if __name__ == "__main__":  # pragma: no cover - CLI
    unittest.main()
