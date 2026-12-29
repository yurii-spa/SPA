# -*- coding: utf-8 -*-
"""СЕМНАДЦАТЫЙ ДОЛГ — РОД записи ГРАНИЦЫ оси контекста (ADR-1356).

Ось контекста честно печатает ``blocked`` — всё, чего она открыть не может. Но
печатала она это ОДНОЙ строкой над несколькими РАЗНЫМИ состояниями, и читатель
не мог отличить «граница НАЗВАЛА АДРЕС, его догонит следующий хоп» от «граница
АДРЕСА НЕ НАЗВАЛА — искать нечего никаким написанием». Ошибка шла в ОПАСНУЮ
сторону: ``blocked`` выглядел списком адресов.

**Дверь разбора рода — ЕДИНСТВЕННАЯ и ЧУЖАЯ** (``border_kind`` производителя,
ADR-796), и тождество её мерится **ПРОИСХОЖДЕНИЕМ КОДА** (``co_filename``), а
не ``is``: два независимых ввоза ОДНОГО файла дают РАЗНЫЕ объекты, поэтому
``is`` краснел бы на ВЕРНОМ коде. Сверка ИМЁН (``__qualname__``) не годится
тоже — мутант со своей ``def`` того же имени её пережил бы.

**У каждой пробы есть ПОСЫЛКА.** Проба «это НЕ предмет» без различающей
половины не утверждает ничего: она зелена и там, где двери нет вовсе (урок
«проба, ЗЕЛЁНАЯ на старых байтах, — ВАКУУМНЫЙ контроль»). Поэтому рядом с
каждой такой сценой стои́т половина, на которой перепись обязана ЗАГОВОРИТЬ.

**Род спрашивается у УЗЛА, а не у распечатки.** Разведка #1541 грепом по
``ast.unparse`` назвала ``_DELIVERY_PIN['digests'].get`` «таблицей функций» —
на деле это МЕТОД элемента таблицы, совсем другой род. Греп мерой не является.

Времени в тестах нет; номеров процессов нет; git не зовётся ни разу — три
двери хоста закрыты (`.claude/rules/deployment.md`). Живое дерево не
трогается: каждая сцена — свой одноразовый каталог.

# FROZEN-DATE-OK: класс дат тут не возникает — ни одна сцена не судит о
# свежести, часы не читаются ни родителем, ни ребёнком.
"""
import ast
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
CENSUS = _ROOT / "scripts" / "axis_border_kind_census.py"
PRODUCER = _ROOT / "scripts" / "origin_tip_read_census.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def census():
    return _load(CENSUS, "_abkc_1356")


def producer():
    return _load(PRODUCER, "_abkc_producer_1356")


#: Охват сцены НАЗЫВАЕТСЯ входом, а не берётся умолчанием: умолчание указывает
#: на модули доставки, которых в одноразовом дереве нет, и сцена отвечала бы
#: `unmeasured` о чём угодно.
SURFACE = ("mod.py",)


class Scene:
    """Одноразовое дерево: настоящий производитель + названные файлы."""

    def __init__(self, files: dict, with_producer: bool = True):
        self.root = Path(tempfile.mkdtemp(prefix="abkc1356_"))
        if with_producer:
            (self.root / "scripts").mkdir(parents=True, exist_ok=True)
            shutil.copy2(PRODUCER,
                         self.root / "scripts" / "origin_tip_read_census.py")
        for rel, src in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(src, encoding="utf-8")

    def run(self, hops=None, surface=SURFACE, prefixes=None):
        return census().census(self.root, surface, hops, prefixes)

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def door(body: str, name: str = "enforce_delivery_thing") -> str:
    return f"def {name}(all_files: list):\n{body}\n"


class BorderKindDoorIsTheProducers(unittest.TestCase):
    """Разбор рода идёт ЧУЖОЙ дверью, и это меряется, а не объявляется."""

    def test_the_census_keeps_no_copy_of_the_kind_rules(self):
        """У переписи НЕТ своего перечня родов — иначе разошлись бы два правила.

        Посылка пробы: перечень у производителя ЕСТЬ и непуст — иначе «в
        переписи его нет» было бы зелено и на пустом месте.
        """
        self.assertTrue(len(producer().BORDER_KINDS) >= 2,
                        "у производителя нет перечня родов — проба ВАКУУМНА")
        src = CENSUS.read_text(encoding="utf-8")
        tree = ast.parse(src)
        assigned = {t.id for n in ast.walk(tree)
                    if isinstance(n, ast.Assign)
                    for t in n.targets if isinstance(t, ast.Name)}
        self.assertNotIn("BORDER_KINDS", assigned,
                         "перепись завела СВОЙ перечень родов: два объявления "
                         "одного правила суть ДВА правила")
        self.assertNotIn("BORDER_NONADDRESS_FORMS", assigned, src[:0])

    def test_the_kind_door_comes_from_the_named_tree(self):
        """Подменил производителя В ДЕРЕВЕ — обязана смениться ДВЕРЬ.

        Тождество мерится ``co_filename``: два ввоза одного файла дают РАЗНЫЕ
        объекты, поэтому ``is`` краснел бы на ВЕРНОМ коде.
        """
        scene = Scene({"mod.py": door("    return 1")})
        try:
            got = census().load_producer(scene.root)[0]
            self.assertIsNotNone(got, "производитель сцены не ввёзся")
            self.assertEqual(
                Path(got.border_kind.__code__.co_filename).resolve(),
                (scene.root / "scripts" /
                 "origin_tip_read_census.py").resolve(),
                "дверь рода взята НЕ из названного дерева")
        finally:
            scene.close()

    def test_a_tree_without_the_producer_is_unmeasured_not_zero(self):
        """Производителя нет ⇒ НЕ ИЗМЕРЕНО с причиной, а не «предмета нет»."""
        scene = Scene({"mod.py": door("    return 1")}, with_producer=False)
        try:
            got = scene.run()
            self.assertEqual(got["verdict"], "unmeasured", got)
            self.assertIn("НЕ ИЗМЕРЕНО", got["why"])
        finally:
            scene.close()

    def test_a_producer_without_the_kind_door_is_unmeasured(self):
        """Производитель есть, двери рода НЕТ ⇒ НЕ ИЗМЕРЕНО, а не ноль.

        Это та дыра покрытия, которую мутационный прогон #1202 нашёл у соседа:
        ни одна сцена не подавала прибор БЕЗ двери разбора.
        """
        scene = Scene({"mod.py": door("    return 1")})
        try:
            path = scene.root / "scripts" / "origin_tip_read_census.py"
            src = path.read_text(encoding="utf-8")
            path.write_text(src.replace("def border_kind(", "def _gone("), 
                            encoding="utf-8")
            got = scene.run()
            self.assertEqual(got["verdict"], "unmeasured", got)
            self.assertIn("border_kind", got["why"])
        finally:
            scene.close()


class AddressAndNonAddressAreDifferentOutcomes(unittest.TestCase):
    """Несущая половина: АДРЕС и НЕ-АДРЕС — РАЗНЫЕ исходы, не один список."""

    def test_a_call_whose_callee_is_an_expression_names_no_address(self):
        """Метод литерала адреса НЕ называет — и это ПРЕДМЕТ.

        Обратная половина той же пары — ниже: зов ввезённого имени адрес
        называет, и предметом НЕ является. Без неё проба была бы зелена даже
        если перепись зовёт предметом ВСЁ подряд.
        """
        scene = Scene({"mod.py": door("    return ', '.join(all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["verdict"], "subject", got)
            self.assertEqual(got["nonaddress"], 1, got["tally"])
            self.assertEqual(got["tally"]["nonaddress_literal_method"], 1)
            self.assertEqual(got["subject"][0]["address"], None,
                             "у НЕ-АДРЕСА напечатан адрес — ровно та строка, "
                             "которая ВЫГЛЯДИТ адресом и им не является")
        finally:
            scene.close()

    def test_a_call_of_an_imported_name_names_an_address(self):
        """Обратная половина: ввезённое имя — АДРЕС, предметом НЕ является."""
        scene = Scene({"mod.py": "import json\n"
                                 + door("    return json(all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["verdict"], "measured_zero", got)
            self.assertEqual(got["nonaddress"], 0, got["tally"])
            self.assertEqual(got["tally"]["address_imported"], 1, got["tally"])
        finally:
            scene.close()

    def test_a_table_as_callee_names_no_address(self):
        """Таблица функций — НЕ-АДРЕС (форма, названная заказом дословно)."""
        scene = Scene({"mod.py": door("    return TABLE['k'](all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["nonaddress_table"], 1, got["tally"])
            self.assertEqual(got["verdict"], "subject", got)
        finally:
            scene.close()

    def test_getattr_as_callee_names_no_address(self):
        """``getattr(obj, name)()`` — НЕ-АДРЕС (вторая форма заказа)."""
        scene = Scene({"mod.py": door("    return getattr(o, n)(all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["nonaddress_call_result"], 1,
                             got["tally"])
        finally:
            scene.close()

    def test_a_method_of_a_table_element_is_not_a_table_of_functions(self):
        """``T['k'].get()`` — метод ЭЛЕМЕНТА, а не таблица функций.

        Это дефект, которым ошиблась разведка грепом: оба написания несут
        ``[``, и мерка по тексту слила бы два РАЗНЫХ рода в один.
        """
        scene = Scene({"mod.py": door("    return T['k'].get(all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["nonaddress_subscript_method"], 1,
                             got["tally"])
            self.assertEqual(got["tally"]["nonaddress_table"], 0,
                             "метод элемента зачтён таблицей функций — ровно "
                             "ошибка грепа по распечатке")
        finally:
            scene.close()


class ALocalClassIsAnAddressNotAnUnresolvedName(unittest.TestCase):
    """Род, найденный ЗАМЕРОМ: местный класс числился границей как ЧУЖОЙ."""

    def test_a_call_of_a_module_class_is_named_a_local_class(self):
        """Зов модульного ``class`` — АДРЕС рода ``address_local_class``.

        До ADR-1356 он выходил ``address_unresolved`` — «голое имя, не
        разрешённое ничем», — хотя имя разрешается в том же модуле. На живой
        поверхности доставки это были ВСЕ 60 мест остатка.
        """
        scene = Scene({"mod.py": "class Boom(RuntimeError):\n    pass\n"
                                 + door("    raise Boom('x')")})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["address_local_class"], 1,
                             got["tally"])
            self.assertEqual(got["tally"]["address_unresolved"], 0,
                             got["tally"])
        finally:
            scene.close()

    def test_a_name_resolved_by_nothing_is_still_its_own_kind(self):
        """Обратная половина: имя, не разрешённое НИЧЕМ, остаётся остатком.

        Схлопни оба рода в один — и «класс того же модуля» стало бы
        неотличимо от «имени, которого нет нигде».
        """
        scene = Scene({"mod.py": door("    return nowhere(all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["address_unresolved"], 1,
                             got["tally"])
            self.assertEqual(got["tally"]["address_local_class"], 0,
                             got["tally"])
        finally:
            scene.close()

    def test_a_local_class_is_not_counted_as_an_opened_local_def(self):
        """Класс НЕ ``local``: ось его тело не открывает, и врать об этом нельзя.

        Слей ``local_classes`` с ``local_funcs`` — и ось объявила бы ОТКРЫТЫМ
        тело, которого она не открывает, то есть ошибка пошла бы в сторону
        «границы нет».
        """
        scene = Scene({"mod.py": "class Boom(RuntimeError):\n    pass\n"
                                 + door("    raise Boom('x')")})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["local"], 0, got["tally"])
            self.assertEqual(got["address"], 1, got)
        finally:
            scene.close()


class LocalCallsAreNotBorderAtAll(unittest.TestCase):
    """Зов местного ``def`` границей не является — ось его ОТКРЫВАЕТ."""

    def test_a_local_helper_is_opened_and_not_counted_as_border(self):
        scene = Scene({"mod.py": "def _helper(x):\n    return x\n"
                                 + door("    return _helper(all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["address"], 0, got["tally"])
            self.assertEqual(got["nonaddress"], 0, got["tally"])
            self.assertEqual(got["verdict"], "measured_zero", got)
        finally:
            scene.close()

    def test_the_border_of_an_opened_helper_is_counted(self):
        """Обратная половина: граница ВНУТРИ открытого помощника — считается.

        Без неё предыдущая проба была бы зелена и у переписи, которая не
        смотрит в помощников вовсе.
        """
        scene = Scene({"mod.py": "def _helper(x):\n    return ','.join(x)\n"
                                 + door("    return _helper(all_files)")})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["nonaddress_literal_method"], 1,
                             got["tally"])
            self.assertEqual(got["subject"][0]["carrier"], "_helper",
                             "носитель границы назван НЕ ТОТ — починку искали "
                             "бы в двери, где её нет")
        finally:
            scene.close()


class EachBorderSiteIsCountedExactlyOnce(unittest.TestCase):
    """Место зова считается РОВНО раз — иначе население растёт без байтов."""

    def test_a_nested_def_does_not_double_count_its_border(self):
        """Вложенный ``def`` приходит дважды, а место границы — одно.

        Замер #1541 на живой поверхности: без тождества УЗЛА выходит 2142
        места, с ним — 2135; разница РОВНО 7 повторных посещений.
        """
        src = ("def enforce_delivery_thing(all_files: list):\n"
               "    def _inner(x):\n"
               "        return ','.join(x)\n"
               "    return _inner(all_files)\n")
        scene = Scene({"mod.py": src})
        try:
            got = scene.run()
            self.assertEqual(got["tally"]["nonaddress_literal_method"], 1,
                             "место границы вложенного `def` посчитано дважды")
        finally:
            scene.close()


class SurfaceAndDepthAreInputs(unittest.TestCase):
    """Охват и предел хопа — ВХОДЫ, и выбор ПЕЧАТАЕТСЯ (урок ADR-1219)."""

    def test_the_default_surface_is_declared_and_printable(self):
        self.assertTrue(census().DEFAULT_SURFACE,
                        "умолчание охвата пусто — печатать нечего")

    def test_a_named_surface_with_no_readable_path_is_unmeasured(self):
        """Ни один путь охвата не прочитан ⇒ НЕ ИЗМЕРЕНО, а не ЗАМЕР нуля.

        Пустой ответ о пустой поверхности неотличим от пустого ответа о полной.
        """
        scene = Scene({"mod.py": door("    return 1")})
        try:
            got = scene.run(surface=("нет-такого.py",))
            self.assertEqual(got["verdict"], "unmeasured", got)
            self.assertIn("НЕ ИЗМЕРЕНО", got["why"])
        finally:
            scene.close()

    def test_unparseable_bytes_are_unmeasured_and_named(self):
        """Байты не разбираются ⇒ файл НАЗВАН в «не измерено», а не пропущен."""
        scene = Scene({"mod.py": "def enforce_delivery_x(all_files: list)\n"})
        try:
            got = scene.run()
            self.assertEqual(got["verdict"], "unmeasured", got)
            self.assertTrue(any("mod.py" == r["file"]
                                for r in got["unmeasured"]), got)
        finally:
            scene.close()

    def test_the_hop_limit_changes_what_the_border_sees(self):
        """Предел хопа — ВХОД: на нуле хопов помощник не открывается вовсе.

        Это та же половина, что держит ADR-1351: умолчание обязано быть
        ИЗМЕРЕННЫМ насыщением, а не константой из головы.
        """
        src = ("def _h(x):\n    return ','.join(x)\n"
               + door("    return _h(all_files)"))
        scene = Scene({"mod.py": src})
        try:
            deep = scene.run(hops=2)
            shallow = scene.run(hops=0)
            self.assertEqual(deep["tally"]["nonaddress_literal_method"], 1,
                             deep["tally"])
            self.assertEqual(shallow["tally"]["nonaddress_literal_method"], 0,
                             shallow["tally"])
        finally:
            scene.close()

    def test_a_file_with_no_doors_is_judged_not_skipped(self):
        """Дверей нет — это ЗАМЕР («судили, дверей нет»), а не «не прочитан»."""
        scene = Scene({"mod.py": "def helper(x):\n    return x\n"})
        try:
            got = scene.run()
            self.assertEqual(got["verdict"], "measured_zero", got)
            self.assertIn("mod.py", got["per_file"], got)
            self.assertEqual(got["per_file"]["mod.py"]["doors"], 0, got)
        finally:
            scene.close()


class TheVerdictSeparatesZeroFromSubject(unittest.TestCase):
    """Три исхода РАЗЛИЧИМЫ (инв. #17), и коды возврата их несут."""

    def test_measured_zero_and_subject_carry_different_exit_codes(self):
        clean = Scene({"mod.py": "import json\n"
                                 + door("    return json(all_files)")})
        dirty = Scene({"mod.py": door("    return ','.join(all_files)")})
        try:
            mod = census()
            self.assertEqual(
                mod.main(["--repo-root", str(clean.root), "--surface",
                          "mod.py", "--json"]), mod.MEASURED_EXIT)
            self.assertEqual(
                mod.main(["--repo-root", str(dirty.root), "--surface",
                          "mod.py", "--json"]), mod.SUBJECT_EXIT)
        finally:
            clean.close()
            dirty.close()

    def test_unmeasured_carries_its_own_exit_code(self):
        scene = Scene({"mod.py": door("    return 1")}, with_producer=False)
        try:
            mod = census()
            self.assertEqual(
                mod.main(["--repo-root", str(scene.root), "--surface",
                          "mod.py"]), mod.UNMEASURED_EXIT)
        finally:
            scene.close()


if __name__ == "__main__":
    unittest.main()


class TheSubjectHoldsOnlyNonAddressEntries(unittest.TestCase):
    """Предмет — РОВНО безадресные записи, и это отдельная проба.

    Собери в предмет всё подряд — и число в вердикте осталось бы верным, а
    перечень под ним звал бы чинить места, у которых адрес назван. Проба на
    вердикт такую подмену ПЕРЕЖИЛА БЫ.
    """

    def test_address_entries_never_enter_the_subject_list(self):
        src = ("import json\n"
               "class Boom(RuntimeError):\n    pass\n"
               + door("    if json(all_files):\n"
                      "        raise Boom(','.join(all_files))\n"
                      "    return len(all_files)"))
        scene = Scene({"mod.py": src})
        try:
            got = scene.run()
            prod = producer()
            self.assertEqual(got["nonaddress"], 1, got["tally"])
            self.assertTrue(got["address"] >= 3, got["tally"])
            kinds = {rec["kind"] for rec in got["subject"]}
            self.assertEqual(kinds, {"nonaddress_literal_method"}, kinds)
            self.assertFalse(kinds & set(prod.BORDER_ADDRESS_FORMS), kinds)
        finally:
            scene.close()


class TheExitCodeIsDerivedFromTheOneVerdict(unittest.TestCase):
    """Код возврата выводится ИЗ ВЕРДИКТА, а не считается заново.

    Нашёл это мутационный прогон #1541 (M21): пока правило «безадресных нет ⇒
    предмета нет» стояло ДВАЖДЫ — в вердикте и в коде, — мутация, заклинившая
    ВЕРДИКТ, оставляла код ВЕРНЫМ, и отчёт с кодом расходились МОЛЧА.
    """

    def test_every_verdict_has_exactly_one_exit_code(self):
        mod = census()
        self.assertEqual(set(mod.EXIT_BY_VERDICT), {"measured_zero", "subject",
                                                    "unmeasured"})
        self.assertEqual(sorted(mod.EXIT_BY_VERDICT.values()),
                         [mod.MEASURED_EXIT, mod.SUBJECT_EXIT,
                          mod.UNMEASURED_EXIT])

    def test_the_code_follows_the_verdict_and_not_the_tally(self):
        """Заклинь ВЕРДИКТ — обязан сменится и КОД.

        Посылка: на тех же байтах незаклиненный вердикт даёт ДРУГОЙ код, иначе
        проба была бы зелена и у кода, выведенного мимо вердикта.
        """
        scene = Scene({"mod.py": door("    return ','.join(all_files)")})
        try:
            mod = census()
            argv = ["--repo-root", str(scene.root), "--surface", "mod.py",
                    "--json"]
            self.assertEqual(mod.main(argv), mod.SUBJECT_EXIT)
            real = mod.census
            mod.census = lambda *a, **k: {**real(*a, **k),
                                          "verdict": "measured_zero"}
            try:
                self.assertEqual(mod.main(argv), mod.MEASURED_EXIT,
                                 "код не последовал за заклиненным вердиктом — "
                                 "правило объявлено ДВАЖДЫ")
            finally:
                mod.census = real
        finally:
            scene.close()
