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


def _chain_of(links: int) -> str:
    """Производитель, чьё значение лежит за `links` зовами местных дверей.

    Длина сцены БЕРЁТСЯ ОТ `DEFAULT_MAX_HOPS`, а не набирается литералом:
    сдвинь умолчание — и сцена с зашитой длиной молча перестаёт стоять там, где
    её ставили. Так и вышло у `ADR-1323` (умолчание 3 → 4).
    """
    assert links >= 1
    body = ['def hop0():\n    return "ось ИЗМЕРЕНА"\n']
    for level in range(1, links):
        body.append(f"def hop{level}():\n    return hop{level - 1}()\n")
    body.append('def measure():\n'
                f'    return {{"thing_axis": hop{links - 1}()}}\n')
    return "\n\n".join(body)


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
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             _chain_of(census.DEFAULT_MAX_HOPS + 1)})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_HOP, row["block"])
        self.assertIn(f"--max-hops={census.DEFAULT_MAX_HOPS}", row["why"])

    def test_a_chain_exactly_as_long_as_the_default_still_resolves(self):
        """ОБРАТНАЯ половина пробы выше, и без неё та не различает НИЧЕГО.

        Цепь РОВНО в умолчание обязана РАЗРЕШИТЬСЯ: иначе «предел хопа» был бы
        зелен и на мере, которая не ходит вглубь вовсе, — а ровно такую мутацию
        («умолчание = 0») проба выше обязана убивать не одна.

        Обе половины строит ОДНА дверь :func:`_chain_of` от самого умолчания, а
        не литерал: `ADR-1323` сдвинул умолчание 3 → 4, и прежняя сцена из
        четырёх звеньев молча перестала быть «на звено длиннее предела» —
        предпосылка стала ложной, а проба осталась зелёной по форме.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"):
                             _chain_of(census.DEFAULT_MAX_HOPS)})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertIsNone(row["block"])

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
        """Встроенная дверь не объявлена НИ ОДНИМ модулем — «иди за импортом»
        тут мимо.

        ⚠️ Сцена ИСПРАВЛЕНА `ADR-1323`, а не ослаблена (инв. #16): она брала
        `next()`, и ПРЕДПОСЫЛКА «эту дверь прибор не открывает» стала ЛОЖНОЙ —
        `next` теперь разрешается реестром. Предмет пробы (встроенная дверь ≠
        чужой модуль) жив у всякой встроенной двери ВНЕ реестра, и сцена взяла
        такую: род `getattr()` по аргументам не объявлен и выдуман не будет.
        """
        assert "getattr" not in census._BUILTIN_RESOLVERS
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    axis = getattr(payload, "verdict")\n'
            '    return {"thing_axis": axis}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_BUILTIN, row["block"])
        self.assertIn("getattr()", row["why"])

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
        # ⚠️ Вторая сцена ИСПРАВЛЕНА `ADR-1323` (инв. #16): она звала
        # `next(votes, None)`, а `next` теперь РАЗРЕШАЕТСЯ, и перебираемое
        # `votes` — тоже параметр, то есть ОБЕ половины стали отвечать
        # `имя связано параметром` и проба перестала РАЗЛИЧАТЬ хоть что-то
        # (тридцать третий урок о приёмке: зелёная по обе стороны проба).
        # Взята встроенная дверь ВНЕ реестра — различение восстановлено.
        plain = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": getattr(payload, "verdict")}\n')})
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


#: Форма предмета `ADR-1323` ДОСЛОВНО: `schedule_axis`
#: (`spa_core/monitoring/slo_keepability.py:2533`). Сцена набрана из живых
#: байтов, а не придумана похожей.
_SUBJECT_SHAPE = (
    'ABSENT = "observation_absent"\n'
    'EXCEEDS = "observed_exceeds_declared"\n'
    'WITHIN = "observed_within_declared"\n\n\n'
    "def measure(votes):\n"
    "    axis = next((vote for vote in (EXCEEDS, WITHIN, ABSENT)\n"
    "                 if vote in votes), ABSENT)\n"
    '    return {"thing_axis": axis}\n'
)


class BuiltinDoorIsOpenedTest(SceneMixin, unittest.TestCase):
    """ВСТРОЕННУЮ дверь мало НАЗВАТЬ — её надо ОТКРЫТЬ (`ADR-1323`).

    `ADR-1322` отличил встроенную дверь от чужого модуля и этим убрал ложную
    причину, но род `next()` остался «не измерено» там, где он ВЫЧИСЛИМ, —
    и сам ADR-1322 объявил это своим долгом. Здесь закрыт он.

    **Обратные половины объявлены ЗАРАНЕЕ** (тридцать третий урок о приёмке —
    проба, зелёная по обе стороны, различает что-то только если она обратная
    половина, и объявить это ПОСЛЕ прогона нечем):

    * «встроенная дверь ВНЕ реестра по-прежнему только НАЗВАНА»;
    * «местная `def next()` ПОБЕЖДАЕТ реестр»;
    * «зов метода `.next()` встроенной дверью не является»;
    * «имя `next`, связанное в этой области, встроенной дверью не является»;
    * «цепь РОВНО в умолчание разрешается» (у пробы предела, выше);
    * «индекс у смешанного перечня отвечает ОПРЕДЕЛЁННО».
    """

    def test_next_over_a_comprehension_of_string_constants_is_a_verdict(self):
        """ПРЯМАЯ половина на ЖИВОЙ форме предмета: род ВЫЧИСЛЕН.

        До `ADR-1323` этот ключ был «НЕ ИЗМЕРЕНО» с причиной «дверь встроена в
        язык» — то есть мера молчала там, где ответ есть.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): _SUBJECT_SHAPE})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertIsNone(row["block"])
        # Род РАЗОБРАН ⇒ `why` несёт вердикт СТРОКИ, а не причину рода. Сама
        # причина здесь сворачивается в сводку хопа по имени («имя `axis`
        # связано значением рода verdict») — так отвечает разбор ИМЕНИ, и
        # трогать его ради прозы этой пробы значило бы править чужой ответ.
        # Что дверь зовут ИМЕННО `next()`, предъявляют пробы прямого зова ниже.
        self.assertEqual(census.KIND_VERDICT, row["kind"])

    def test_the_subject_shape_needs_exactly_the_default_number_of_hops(self):
        """ПОЧЕМУ умолчание сдвинулось 3 → 4 — замером, а не круглым числом.

        Открытая дверь удлинила самую длинную цепь дерева на ОДИН хоп: та же
        форма на `DEFAULT_MAX_HOPS - 1` упирается в предел и НАЗЫВАЕТ его.
        Сними эту пробу — и возврат умолчания к 3 прошёл бы молча.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): _SUBJECT_SHAPE})
        shallow = self.row(
            self.measure(root, max_hops=census.DEFAULT_MAX_HOPS - 1),
            "thing_axis")
        self.assertEqual(census.BLOCK_HOP, shallow["block"])
        self.assertIn(f"--max-hops={census.DEFAULT_MAX_HOPS - 1}",
                      shallow["why"])
        deep = self.row(self.measure(root, max_hops=census.DEFAULT_MAX_HOPS),
                        "thing_axis")
        self.assertEqual(census.KIND_VERDICT, deep["kind"])

    def test_a_builtin_outside_the_registry_is_still_only_named(self):
        """ОБРАТНАЯ половина: реестр разрешает НАЗВАННЫЕ имена, а не всякое
        встроенное.

        Без неё прямая проба зелена и на мере, которая объявляет вердиктом
        ЛЮБУЮ встроенную дверь, — то есть возвращает предположение, убранное
        `ADR-1322`.

        ⚠️ Сцена ИСПРАВЛЕНА `ADR-1324`, а не ослаблена (инв. #16). Здесь стоял
        литерал `["next"]`, и его ПРЕДПОСЫЛКА стала ЛОЖНОЙ ПО ПОСТРОЕНИЮ:
        четыре списка постоянного рода переехали в тот же реестр, чтобы
        природа двери спрашивалась РАНЬШЕ его. Утверждение не ослаблено, а
        ПЕРЕСТАЛО БЫТЬ ЛИТЕРАЛОМ: состав реестра обязан БЫТЬ РОВНО
        объединением объявленных исходников, поэтому имя, дописанное в реестр
        руками, краснит пробу так же, как краснил бы прежний литерал. Это
        дословно урок «литерал в сцене — та же бомба, что литеральная дата»
        (`ADR-1323` п. 4).
        """
        declared = ({"next"} | census._BOOL_CALLS | census._STR_CALLS
                    | census._COLLECTION_CALLS | census._NUMBER_CALLS)
        self.assertEqual(sorted(declared), sorted(census._BUILTIN_RESOLVERS))
        self.assertNotIn("getattr", census._BUILTIN_RESOLVERS)
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": getattr(payload, "verdict")}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_BUILTIN, row["block"])

    def test_a_local_def_named_next_wins_over_the_builtin_resolver(self):
        """ОБРАТНАЯ половина: МЕСТНОЕ объявление побеждает встроенное имя.

        Спроси мера реестр ПРЕЖДЕ природы двери — и этот модуль читался бы
        встроенной дверью, то есть ответом о двери, которой в нём нет. Сцена
        отвечает `nested`, а не `verdict`: разница видна.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def next(votes, fallback=None):\n"
            '    return {"своя": "дверь"}\n\n\n'
            "def measure(votes):\n"
            '    return {"thing_axis": next(votes, None)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_NESTED, row["kind"])
        self.assertIsNone(row["block"])

    def test_a_method_call_named_next_is_not_the_builtin_door(self):
        """ОБРАТНАЯ половина: `obj.next()` — чужая дверь у ОБЪЕКТА."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(stream):\n"
            '    return {"thing_axis": stream.next()}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_METHOD, row["block"])

    def test_a_locally_bound_name_next_is_not_the_builtin_door(self):
        """ОБРАТНАЯ половина: имя `next`, СВЯЗАННОЕ в этой области.

        Третья из трёх дверей, которые реестр перехватил бы, спроси его мера
        раньше природы: не встроенная, не метод, а местное связывание.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def picker(board, fallback=None):\n"
            '    return {"своя": "дверь"}\n\n\n'
            "def measure():\n"
            "    next = picker\n"
            '    return {"thing_axis": next(("да", "нет"), None)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        # ⚠️ Утверждение ИМЕННО о причине, а не «не встроенная»: перебираемое
        # здесь разрешимо, поэтому мутация «звать реестр не глядя на причину»
        # вернула бы `verdict`, а «не BLOCK_BUILTIN и unparsed» осталось бы
        # ВЕРНЫМ при любой из двух ошибок. Проба, зелёная у обеих, не
        # различает ничего.
        self.assertEqual(census.BLOCK_BIND_FORM, row["block"])
        self.assertEqual(census.KIND_UNPARSED, row["kind"])

    def test_the_iterable_and_the_default_must_agree_on_kind(self):
        """Рода обеих половин обязаны СОЙТИСЬ — иначе третий исход.

        Объяви род по ОДНОЙ половине — и `next(строки, 0)` читался бы
        вердиктом там, где производитель кладёт ЧИСЛО: ровно порядок
        `ADR-1318` для выбора, только у встроенной двери.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(votes):\n"
            '    return {"thing_axis": next(("да", "нет"), 0)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_MIXED, row["block"])

    def test_the_default_is_asked_as_a_value_and_not_as_an_element(self):
        """Умолчание — ЗНАЧЕНИЕ, а не элемент перебираемого.

        Спроси его дверью итерации — и `next(поток, None)` отвечал бы о роде
        ЭЛЕМЕНТОВ там, где производитель кладёт `None`. Сцена: перебираемое
        строковое, умолчание `None` — оба вердикты, и ответ НЕ третий исход.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": next(("да", "нет"), None)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertIn("умолчание того же рода", row["kind_why"])

    def test_a_single_argument_next_takes_the_kind_of_the_elements(self):
        """Один аргумент — род ЭЛЕМЕНТОВ, и про умолчание не говорится."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": next(("да", "нет"))}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertNotIn("умолчание", row["kind_why"])

    def test_a_shape_that_is_not_the_builtin_signature_is_a_third_outcome(self):
        """Подпись спрашивается ПРЕЖДЕ разбора, и состав НАЗВАН.

        `next` не берёт именованных и берёт один либо два позиционных. Разбери
        мера первый аргумент не глядя на подпись — и она ответила бы о зове,
        который встроенной дверью не является вовсе.
        """
        for call, mark in ((
                'next(("да",), None, 7)', "позиционных 3"),
                ('next(("да",), default=None)', "именованных 1")):
            with self.subTest(call=call):
                root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
                    "def measure():\n"
                    f'    return {{"thing_axis": {call}}}\n')})
                row = self.row(self.measure(root), "thing_axis")
                self.assertEqual(census.KIND_UNPARSED, row["kind"])
                self.assertEqual(census.BLOCK_FORM, row["block"])
                self.assertIn(mark, row["why"])

    def test_iteration_and_index_are_different_doors_on_a_mixed_list(self):
        """ДВЕ ДВЕРИ, а не одна, и смешанный перечень их РАЗЛИЧАЕТ.

        Индекс спрашивает «что лежит НА ЭТОМ МЕСТЕ» и у смешанного перечня
        отвечает ОПРЕДЕЛЁННО; итерация спрашивает «что отдаёт ЛЮБОЙ элемент» и
        обязана ответить «рода РАЗНЫЕ». Сведи их в одну дверь — и смешанный
        перечень прочёлся бы вердиктом по роду ПЕРВОГО элемента, то есть
        уверенно ложным родом. Обе половины стоя́т в ОДНОЙ пробе: иначе
        «ответы совпали» было бы неотличимо от «мера различает».
        """
        shared = ('def pair():\n    return ("да", 7)\n\n\n')
        iterated = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            shared + "def measure():\n"
            '    return {"thing_axis": next(pair(), None)}\n')})
        indexed = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            shared + "def measure():\n"
            '    return {"thing_axis": pair()[0]}\n')})
        # Итерация по возврату зова дверью НЕ разрешается (названный предел),
        # поэтому смешение предъявляется на ЛИТЕРАЛЬНОМ перечне, а предел —
        # отдельной пробой ниже.
        literal = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": next(("да", 7), None)}\n')})
        self.assertEqual(census.BLOCK_MIXED,
                         self.row(self.measure(literal), "thing_axis")["block"])
        # ⚠️ ВЫЖИВШАЯ МУТАЦИЯ M05, ЗАПИСАНА: сцена выше НЕ РАЗЛИЧАЛА, ГДЕ
        # замечено смешение. Возьми мера род ПЕРВОГО элемента перечня — и
        # `next(("да", 7), None)` всё равно дал бы `BLOCK_MIXED`, но уже от
        # ВНЕШНЕЙ сверки «перебираемое ↔ умолчание»: ответ совпал, причина
        # другая. Различает только сцена, где умолчание того же рода, что и
        # род, который мутант возьмёт ПО ПОРЯДКУ (`sorted(kinds)[0]` →
        # `number`), — тогда внешней сверке спасать нечего (тридцать четвёртый
        # урок: смотреть надо на ПОРЯДОК, в котором мера перебирает).
        masked = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": next(("да", 7), 0)}\n')})
        row = self.row(self.measure(masked), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_MIXED, row["block"])
        self.assertIn("элементы перечня РАЗНОГО рода", row["why"])
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(indexed), "thing_axis")["kind"])
        self.assertEqual(census.BLOCK_FORM,
                         self.row(self.measure(iterated), "thing_axis")["block"])

    def test_an_empty_literal_has_no_element_kind_and_says_so(self):
        """Пустой перечень — НАЗВАННАЯ причина, а не ноль и не вердикт.

        «Родов ноль ⇒ род один» дало бы вердикт на пустоте: третий исход тут
        обязателен (инв. #17).
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": next((), None)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertEqual(census.BLOCK_FORM, row["block"])
        self.assertIn("ПУСТ", row["why"])

    def test_a_comprehension_target_is_bound_only_inside_the_comprehension(self):
        """Область включения СВОЯ — иначе мера солжёт о том же имени ПОСЛЕ него.

        Положи цель включения в общую карту имён — и `vote`, употреблённое
        после включения, получило бы претензию «связано», тогда как там оно
        СВОБОДНО. Обе половины в одной пробе.
        """
        inside = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(votes):\n"
            '    return {"thing_axis": next((vote for vote in ("да", "нет")\n'
            "                                if vote in votes), None)}\n")})
        # ⚠️ ВЫЖИВШАЯ МУТАЦИЯ M02, ЗАПИСАНА: сцена «включение, через которое
        # дверь итерации не ходит» утечки НЕ ВИДИТ ПО ПОСТРОЕНИЮ — карту имён
        # пачкает только ЗОВ двери. Поэтому в ОДНОЙ области стоя́т ДВА ключа:
        # первый заставляет дверь пройти по включению, второй спрашивает ту же
        # цель ПОСЛЕ него, где она СВОБОДНА. Порядок ключей существен: мера
        # разбирает их по порядку, и грязь обязана лечь ДО вопроса о ней.
        leaking = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(votes):\n"
            '    first = next((vote for vote in ("да", "нет")\n'
            "                  if vote in votes), None)\n"
            '    return {"thing_axis": first, "leak_axis": vote}\n')})
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(inside), "thing_axis")["kind"])
        got = self.measure(leaking)
        self.assertEqual(census.KIND_VERDICT,
                         self.row(got, "thing_axis")["kind"])
        self.assertEqual(census.BLOCK_BINDING,
                         self.row(got, "leak_axis")["block"])

    def test_an_iterated_name_is_followed_one_hop_through_its_assignment(self):
        """Перебираемое ИМЯ разрешается — и только формой присваивания.

        Обратная половина рядом: то же имя ПАРАМЕТРОМ даёт свою причину, а не
        род. Без неё проба зелена и на мере, которая следует любой форме.
        """
        bound = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(votes):\n"
            '    board = ("да", "нет")\n'
            '    return {"thing_axis": next(board, None)}\n')})
        given = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(board):\n"
            '    return {"thing_axis": next(board, None)}\n')})
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(bound), "thing_axis")["kind"])
        row = self.row(self.measure(given), "thing_axis")
        self.assertEqual(census.BLOCK_PARAM, row["block"])
        self.assertIn("род ЭЛЕМЕНТА она не объявляет", row["why"])

    def test_an_unresolved_iterable_form_is_named_and_not_guessed(self):
        """Предел двери НАЗВАН: перебираемое зовом она не разрешает.

        Это объявленный предел `ADR-1323`, и он обязан быть ВИДЕН в причине, а
        не молчать под чужим ярлыком.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(votes):\n"
            '    return {"thing_axis": next(iter(votes), None)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_FORM, row["block"])
        self.assertIn("перебираемое не разобрано", row["why"])

    def test_the_builtin_door_obeys_the_hop_limit_and_names_it(self):
        """Открытая дверь НЕ бесконечна: предел входа она НАЗЫВАЕТ.

        Обратная половина — та же сцена на пределе, которого хватает.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": next(("да", "нет"), None)}\n')})
        shallow = self.row(self.measure(root, max_hops=0), "thing_axis")
        self.assertEqual(census.BLOCK_HOP, shallow["block"])
        self.assertIn("--max-hops=0", shallow["why"])
        self.assertIn("next()", shallow["why"])
        deep = self.row(self.measure(root, max_hops=1), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, deep["kind"])

    def test_an_unparsed_element_of_a_literal_is_not_swallowed(self):
        """Не разобранный ЭЛЕМЕНТ перечня — третий исход ВСЕГО перечня.

        Отбрось его и объяви род по остальным — и `next(("да", payload.x), d)`
        читался бы вердиктом, не разобрав половины перечня: дословный порядок
        `ADR-1318` для выбора. Обратная половина — тот же перечень БЕЗ
        неразобранного элемента (ответ `verdict`).
        """
        blind = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": next(("да", payload.verdict), None)}\n')})
        clean = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": next(("да", "нет"), None)}\n')})
        row = self.row(self.measure(blind), "thing_axis")
        self.assertEqual(census.KIND_UNPARSED, row["kind"])
        self.assertIn("элементы перечня не разобраны", row["why"])
        self.assertEqual(census.KIND_VERDICT,
                         self.row(self.measure(clean), "thing_axis")["kind"])

    def test_an_iterated_name_obeys_the_hop_limit_and_names_it(self):
        """Хоп по перебираемому ИМЕНИ тоже НЕ бесконечен — и предел НАЗВАН.

        У двери итерации два места, где считается глубина (имя и сама
        встроенная дверь), и у каждого своя сцена: сними проверку у имени — и
        проба про `next()` осталась бы зелёной, потому что идёт другим путём.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    board = ("да", "нет")\n'
            '    return {"thing_axis": next(board, None)}\n')})
        shallow = self.row(self.measure(root, max_hops=1), "thing_axis")
        self.assertEqual(census.BLOCK_HOP, shallow["block"])
        self.assertIn("перебираемое имя `board`", shallow["why"])
        deep = self.row(self.measure(root, max_hops=2), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, deep["kind"])

    def test_the_comprehension_target_obeys_the_hop_limit_and_names_it(self):
        """ТРЕТЬЕ место, где дверь итерации считает глубину, — цель включения.

        ⚠️ ВЫЖИВШАЯ МУТАЦИЯ M16, ЗАПИСАНА: на перечне ИМЁН проверка
        ИЗБЫТОЧНА — сними её, и предел поймают сами имена перечня, тем же
        ярлыком и тем же вердиктом (эквивалентность на ТОМ пути ИЗМЕРЕНА).
        Различает только перечень КОНСТАНТ: у них своего хопа нет, и без этой
        проверки мера уходит глубже объявленного предела МОЛЧА.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    axis = next((vote for vote in ("да", "нет")), None)\n'
            '    return {"thing_axis": axis}\n')})
        shallow = self.row(self.measure(root, max_hops=3), "thing_axis")
        self.assertEqual(census.BLOCK_HOP, shallow["block"])
        self.assertIn("цель включения", shallow["why"])
        deep = self.row(self.measure(root, max_hops=4), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, deep["kind"])

    # ------------------------------------------------------------------
    # ADR-1324 — ПОСТОЯННЫЙ РОД ТОЖЕ ПРИНАДЛЕЖИТ ДВЕРИ, А НЕ ИМЕНИ.
    # До 20.12 четыре списка (`_BOOL_CALLS`…`_NUMBER_CALLS`) спрашивались
    # ВЫШЕ `callee_block`, и ответ о встроенном `len()` доставался ЛЮБОМУ зову
    # с этим именем. Население формы ИЗМЕРЕНО: 1426 зовов дерева (зов МЕТОДА
    # 1424 · местная `def` 2 · связанное имя 0 — ЗАМЕР нуля) из 134 993.
    # У каждой из трёх природ двери своя сцена, и у оси есть ОБРАТНАЯ половина:
    # встроенный `len()` отвечает числом КАК И ПРЕЖДЕ.
    # ------------------------------------------------------------------

    def test_a_method_call_named_set_is_not_the_builtin_collection_door(self):
        """ПРЯМАЯ половина класса: `obj.set()` — дверь у ОБЪЕКТА.

        Прежде мера отвечала `collection` «`set()` отвечает коллекцией» —
        уверенно ложный род о двери, про которую она не знает ничего. Это тот
        же дефект, который `ADR-1322` нашёл у зова метода, только тремя
        строками раньше по коду.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(cfg):\n"
            '    return {"thing_axis": cfg.set("да")}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_METHOD, row["block"])
        self.assertEqual(census.KIND_UNPARSED, row["kind"])

    def test_a_local_def_named_set_wins_over_the_constant_kind_list(self):
        """МЕСТНОЕ объявление побеждает список постоянного рода.

        Сцена отвечает `nested`, а не `collection`: разница видна, и она не
        только «честнее» — она ТОЧНЕЕ, потому что настоящая дверь открыта.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def set(payload):\n"
            '    return {"своя": "дверь"}\n\n\n'
            "def measure(payload):\n"
            '    return {"thing_axis": set(payload)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_NESTED, row["kind"])
        self.assertIsNone(row["block"])

    def test_a_locally_bound_name_sorted_is_not_the_builtin_door(self):
        """Третья природа: имя списка, СВЯЗАННОЕ в этой области параметром.

        В дереве таких зовов СЕГОДНЯ ноль, и это ЗАМЕР нуля, а не молчание:
        сцена предъявляет ось, населения у которой может не быть.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(sorted):\n"
            '    return {"thing_axis": sorted("да")}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_PARAM, row["block"])
        self.assertEqual(census.KIND_UNPARSED, row["kind"])

    def test_the_builtin_len_still_answers_with_a_number(self):
        """ОБРАТНАЯ половина: у ВСТРОЕННОЙ двери ответ списка был ВЕРЕН.

        Без неё три пробы выше зелены и на мере, которая просто СНЯЛА четыре
        списка, — то есть на ослаблении, выданном за починку (инв. #16).
        Строгость здесь не в `number`, а в том, что причины НЕТ: ярлык означал
        бы «я не знаю», а мера знает.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(rows):\n"
            '    return {"thing_axis": len(rows)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_NUMBER, row["kind"])
        self.assertIsNone(row["block"])
        self.assertIn("len()", row["why"])

    def test_the_constant_kind_lists_are_asked_only_through_the_registry(self):
        """НЕСУЩЕЕ утверждение ADR-1324, и меряется оно AST, а не глазами.

        Четыре списка обязаны спрашиваться ТОЛЬКО как исходник реестра, то есть
        ПОСЛЕ `callee_block`. Вернись в `value_kind` хоть одна проверка
        `name in _X_CALLS` — и ответ о встроенной двери снова достался бы
        ЛЮБОМУ зову с этим именем.

        ⚠️ Сцен на ОДНУ из четырёх ветвей НЕ ХВАТАЕТ, и это ИЗМЕРЕНО: первый
        мутационный прогон #1504 вернул раннюю проверку РОВНО для
        `_NUMBER_CALLS`, а сцена зова метода берёт `.set()` из
        `_COLLECTION_CALLS` — мутация ВЫЖИЛА при 120 зелёных. Утверждение
        структурное именно поэтому: оно закрывает все четыре разом, а не
        четырьмя сценами, три из которых пришлось бы помнить.
        """
        lists = ("_BOOL_CALLS", "_STR_CALLS", "_COLLECTION_CALLS",
                 "_NUMBER_CALLS")
        tree = ast.parse(pathlib.Path(census.__file__).read_text(
            encoding="utf-8"))
        asked_at_module = {
            n.id for n in ast.walk(tree)
            if isinstance(n, ast.Name) and n.id in lists}
        # Положительный контроль: списки ВООБЩЕ упомянуты. Опустей они — проба
        # зеленела бы на мере, у которой постоянного рода нет ни одного.
        self.assertEqual(set(lists), asked_at_module,
                         "контроль выродился: список исчез из исходника")
        readers = ("value_kind", "_element_kind", "_iterated_kind")
        for fn in ast.walk(tree):
            if (not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
                    or fn.name not in readers):
                continue
            early = [ast.unparse(c) for c in ast.walk(fn)
                     if isinstance(c, ast.Compare)
                     and any(isinstance(cmp_, ast.In) for cmp_ in c.ops)
                     and any(isinstance(n, ast.Name) and n.id in lists
                             for n in ast.walk(c))]
            self.assertEqual([], early, f"`{fn.name}` спрашивает список "
                                        f"постоянного рода МИМО реестра")

    def test_the_constant_kind_resolver_names_no_cause_at_the_door_itself(self):
        """РАЗРЕШЁННЫЙ род причины НЕ НЕСЁТ, и спрошено это У САМОЙ ДВЕРИ.

        ⚠️ Через `row["block"]` то же утверждение ТАВТОЛОГИЧНО: сборка строки
        (`measure`) обнуляет `block` у ЛЮБОГО рода, кроме `unparsed`, — поэтому
        мутация «разрешатель возвращает `BLOCK_FORM`» ВЫЖИЛА в первом прогоне
        #1504 при зелёной сцене `len()`. Утверждать надо там, где значение
        НАБЛЮДАЕМО, то есть у третьего элемента ответа `value_kind`.
        """
        tree = ast.parse('D = {"thing_axis": len(rows)}\n')
        funcs = census._module_functions(tree)
        node = tree.body[0].value.values[0]
        kind, why, block = census.value_kind(node, funcs, names={})
        self.assertEqual(census.KIND_NUMBER, kind)
        self.assertIn("len()", why)
        self.assertIsNone(block, "у разрешённого рода причины быть не может: "
                                 "ярлык означал бы «я не знаю»")

    def test_the_builtin_str_answers_with_a_verdict(self):
        """ОБРАТНАЯ половина СТРОКОВОГО рода, и он ТРЕТИЙ из четырёх списков.

        Без неё род строки не предъявлен ничем: мутация «`str()` отвечает
        коллекцией» проходила бы мимо всех сцен, потому что состав реестра у
        неё тот же, а `len()` отвечает из ДРУГОГО списка. Один список — одна
        сцена, иначе мера говорит о трёх списках голосом одного.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": str(payload)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertIsNone(row["block"])

    def test_the_builtin_isinstance_answers_yes_or_no(self):
        """ОБРАТНАЯ половина рода «да/нет» — ЧЕТВЁРТЫЙ список.

        Тот же довод, что у строки: без своей сцены список `_BOOL_CALLS`
        держится на чужом утверждении.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(payload):\n"
            '    return {"thing_axis": isinstance(payload, dict)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_VERDICT, row["kind"])
        self.assertIsNone(row["block"])

    def test_the_builtin_sorted_answers_with_a_collection(self):
        """ОБРАТНАЯ половина рода КОЛЛЕКЦИИ — второй список."""
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure(rows):\n"
            '    return {"thing_axis": sorted(rows)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.KIND_COLLECTION, row["kind"])
        self.assertIsNone(row["block"])

    def test_every_constant_kind_name_is_a_builtin_of_this_language(self):
        """Исходники реестра спрашиваются У ЯЗЫКА, а не у памяти автора.

        Имя, которого в `dir(builtins)` нет, под `BLOCK_BUILTIN` не попадёт
        НИКОГДА, и его запись в списке была бы мёртвой: `callee_block` отдал бы
        такому зову `BLOCK_FOREIGN`, реестр не спросился бы вовсе, а список
        продолжал бы обещать род. Проба мерит ДОСТИЖИМОСТЬ, а не вкус.
        """
        declared = (census._BOOL_CALLS | census._STR_CALLS
                    | census._COLLECTION_CALLS | census._NUMBER_CALLS)
        self.assertTrue(declared)
        self.assertEqual(set(), declared - census._BUILTIN_NAMES)

    def test_the_constant_kind_lists_do_not_claim_two_kinds_for_one_name(self):
        """ОДНО имя — ОДИН род. Пересечение списков сделало бы ответ зависящим
        от ПОРЯДКА, в котором реестр собран, а порядок сборки смысла не несёт.
        """
        groups = [census._BOOL_CALLS, census._STR_CALLS,
                  census._COLLECTION_CALLS, census._NUMBER_CALLS]
        total = sum(len(g) for g in groups)
        self.assertEqual(total, len(set().union(*groups)))

    def test_the_comprehension_binding_form_is_a_member_of_the_vocabulary(self):
        """`BIND_COMP` — ЧЛЕН словаря форм, а не вторая правда рядом."""
        self.assertIsInstance(census.BIND_COMP, str)
        self.assertTrue(census.BIND_COMP)
        forms = [census.BIND_EXPR, census.BIND_FUNC, census.BIND_CLASS,
                 census.BIND_PARAM, census.BIND_UNPACK, census.BIND_IMPORT,
                 census.BIND_COMP]
        self.assertEqual(len(forms), len(set(forms)))

class MixedProducerScopeTest(SceneMixin, unittest.TestCase):
    """ЧЬИ производители разошлись — ОДНОГО файла или РАЗНЫХ (`ADR-1325`).

    У оси обе половины, и они ПРОТИВОПОЛОЖНЫ: один файл, кладущий два рода,
    обязан получить СВОЙ ярлык, а два файла, каждый согласованный с собой, —
    ДРУГОЙ. Склей их — и заказ снова пошлёт цикл чинить код, где чинить
    нечего (дословно авария `ADR-1318`, только на уровень выше).
    """

    #: Сцена ОДНОГО файла: вердикт строкой и словарь-перепись под тем же
    #: ключом — форма живого `slo_keepability.py` (построчная ось + шапка).
    SELF_CONTRADICTING = (
        'def rows():\n'
        '    return {"thing_axis": "ось ИЗМЕРЕНА"}\n\n\n'
        'def head(axes):\n'
        '    return {"thing_axis": {"ИЗМЕРЕНА": 1}}\n')

    def test_one_file_putting_two_kinds_is_named_as_contradicting_itself(self):
        """ПРЯМАЯ половина: отчёт, противоречащий САМ СЕБЕ, назван своим."""
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): self.SELF_CONTRADICTING})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])
        self.assertEqual(census.BLOCK_MIXED_IN_FILE, row["block"])
        self.assertEqual(census.MIXED_IN_FILE, row["mixed_scope"])
        self.assertIn(PRODUCER_REL, row["kind_why"],
                      "противоречащий себе файл НЕ НАЗВАН поимённо")

    def test_two_files_each_consistent_get_the_other_label(self):
        """ОБРАТНАЯ половина — и она ПРОТИВОПОЛОЖНА, а не «находки нет».

        Исход остаётся третьим (род ключа и правда не вычислим), но ярлык
        ДРУГОЙ: это два РАЗНЫХ отчёта, делящих имя, и у них другая починка.
        Живой пример — `run_axis`: `nested` во всех местах одного файла и
        `collection` во всех местах другого.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"):
                'def a():\n    return {"thing_axis": ["x"]}\n\n\n'
                'def b():\n    return {"thing_axis": ["y"]}\n',
            OTHER_REL.replace("/", "|"):
                'def c():\n    return {"thing_axis": {"n": 1}}\n',
        })
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_UNMEASURED, row["verdict"])
        self.assertEqual(census.BLOCK_MIXED_ACROSS_FILES, row["block"])
        self.assertEqual(census.MIXED_ACROSS_FILES, row["mixed_scope"])
        self.assertIn(OTHER_REL, row["kind_why"],
                      "второй отчёт НЕ НАЗВАН, и читателю нечего перемерить")

    def test_a_file_contradicting_itself_wins_over_a_consistent_neighbour(self):
        """СМЕШАННАЯ сцена: один файл противоречит себе, второй согласован.

        Ярлык обязан назвать СИЛЬНЕЙШЕЕ утверждение — «кто-то противоречит
        себе», потому что починка есть именно у него. Ответь «разные
        производители» — и настоящая находка утонула бы в соседе, который
        честен (тот же порядок, что у `_deepest_block`).
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): self.SELF_CONTRADICTING,
            OTHER_REL.replace("/", "|"):
                'def c():\n    return {"thing_axis": ["x"]}\n',
        })
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_MIXED_IN_FILE, row["block"])
        self.assertEqual(census.MIXED_IN_FILE, row["mixed_scope"])

    def test_a_key_without_a_disagreement_carries_no_scope_at_all(self):
        """ТРЕТЬЯ половина: у строки БЕЗ расхождения область — `None`.

        Поставь сюда любой ярлык — и «расхождения нет» стало бы неотличимо от
        «есть, но не измерено» (инв. #17).
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): producer('"ось ИЗМЕРЕНА"')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.VERDICT_SUBJECT, row["verdict"])
        self.assertIsNone(row["mixed_scope"])

    def test_both_scopes_keep_the_substring_two_live_probes_ask_for(self):
        """Подстрока `РАЗНЫЕ рода` остаётся в ОБОИХ `why` (инв. #16).

        Её спрашивают прямая и обратная половины класса `ADR-1318`
        (`assertIn`/`assertNotIn` по `row["why"]`). Убери её у одной области —
        и та проба замолчала бы, не покраснев: ослабление без единой красной
        строки.

        ⚠️ Спрашивать её у ЯРЛЫКА (`BLOCK_*`) значило бы утверждать о другом
        тексте: ярлык несёт `рода РАЗНЫЕ`, а живые пробы читают `РАЗНЫЕ рода`
        из `why` — порядок слов РАЗНЫЙ, и первая редакция этой пробы на том и
        покраснела.
        """
        one = self.scene(**{
            PRODUCER_REL.replace("/", "|"): self.SELF_CONTRADICTING})
        across = self.scene(**{
            PRODUCER_REL.replace("/", "|"):
                'def a():\n    return {"thing_axis": ["x"]}\n',
            OTHER_REL.replace("/", "|"):
                'def c():\n    return {"thing_axis": {"n": 1}}\n',
        })
        for root, scope in ((one, census.MIXED_IN_FILE),
                            (across, census.MIXED_ACROSS_FILES)):
            row = self.row(self.measure(root), "thing_axis")
            self.assertEqual(scope, row["mixed_scope"])
            self.assertIn("РАЗНЫЕ рода", row["why"],
                          f"область `{scope}` потеряла подстроку, которую "
                          f"спрашивают две живые пробы")

    def test_the_two_scope_labels_are_members_of_the_closed_vocabulary(self):
        """Оба ярлыка — ЧЛЕНЫ замкнутого словаря `BLOCKS`, а не проза рядом.

        Ярлык вне словаря не попал бы в счёт `blocked_counts` по порядку
        `BLOCKS`, и читатель отчёта увидел бы причину, которой мера не знает.
        """
        self.assertIn(census.BLOCK_MIXED_IN_FILE, census.BLOCKS)
        self.assertIn(census.BLOCK_MIXED_ACROSS_FILES, census.BLOCKS)
        self.assertEqual(len(census.BLOCKS), len(set(census.BLOCKS)))
        self.assertNotEqual(census.MIXED_IN_FILE, census.MIXED_ACROSS_FILES)

    def test_the_scope_reaches_the_tally_as_two_separate_causes(self):
        """Счёт причин обязан РАЗДЕЛИТЬ области, а не сложить их в одну.

        Сложи — и отчёт снова отвечал бы «рода РАЗНЫЕ: 3» на вопрос, ответ на
        который ДВА РАЗНЫХ числа.
        """
        root = self.scene(**{
            PRODUCER_REL.replace("/", "|"): self.SELF_CONTRADICTING,
            OTHER_REL.replace("/", "|"):
                'def c():\n    return {"other_axis": {"n": 1}}\n',
            "scripts|third_report.py":
                'def d():\n    return {"other_axis": ["x"]}\n',
        })
        tally = dict(census.blocked_counts(self.measure(root)))
        self.assertEqual(1, tally.get(census.BLOCK_MIXED_IN_FILE))
        self.assertEqual(1, tally.get(census.BLOCK_MIXED_ACROSS_FILES))

    def test_the_expression_level_label_is_untouched_by_the_producer_axis(self):
        """Ярлык ВЫРАЖЕНИЯ — ДРУГОЕ утверждение, и он не тронут.

        `next(("да", 7), None)` не вычислим САМ ПО СЕБЕ, и у этого одного
        производителя область расхождения отсутствует: подменить его ярлык
        производительским значило бы ответить о числе файлов там, где вопрос
        был о выражении.
        """
        root = self.scene(**{PRODUCER_REL.replace("/", "|"): (
            "def measure():\n"
            '    return {"thing_axis": next(("да", "нет"), 0)}\n')})
        row = self.row(self.measure(root), "thing_axis")
        self.assertEqual(census.BLOCK_MIXED, row["block"])
        self.assertIsNone(row["mixed_scope"])


if __name__ == "__main__":  # pragma: no cover - CLI
    unittest.main()
