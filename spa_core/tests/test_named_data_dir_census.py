"""Контроль переписи «названный каталог данных до читателя НЕ дошёл» (ADR-1108).

Устроено как у `test_deployment_acceptance.py`: **каждый тест — порванное звено**,
и каждое звено НАЗВАНО. Проба приёмки `named_data_dir_class_measurable`
регистрируется в реестре только вместе с этим файлом
(`.claude/rules/acceptance.md`, п. 3).

Отдельный класс тестов — ПОЛОЖИТЕЛЬНЫЕ КОНТРОЛИ КАЛИБРОВКИ: пять форм, на которых
первая редакция прибора ошиблась В СТОРОНУ НАХОДКИ и объявила предметом приборы,
написанные честно. Мера, у которой ложных срабатываний больше, чем предмета, учит
дописывать в базу (урок ADR-1074), поэтому каждая такая форма закреплена сценой.

Сцены синтетические и одноразовые: живое дерево не читается, живой трекер не
трогается. Литеральных дат здесь нет — предмет прибора календаря не касается.
"""

from __future__ import annotations

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_TOOL = _REPO_ROOT / "scripts" / "named_data_dir_census.py"


def _load_tool(path: Path = _TOOL):
    spec = importlib.util.spec_from_file_location("_ndc_under_test", str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _mkdirs(root: Path, mod) -> None:
    """Создать в сцене КАЖДЫЙ каталог объявленного охвата.

    Список берётся у прибора (`SURFACE_DIRS`), а не повторяется здесь: иначе
    расширение охвата (ADR-1178: два каталога → четыре) красило бы сцены
    «каталог поверхности не прочитан», то есть по календарю охвата, а не по
    предмету проверки.
    """
    for d in mod.SURFACE_DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "spa_core" / "monitoring").mkdir(parents=True, exist_ok=True)


class AxisDistinguishes(unittest.TestCase):
    """Ось обязана различать ТРИ формы, а не отвечать «чисто» всегда."""

    def setUp(self) -> None:
        self.m = _load_tool()

    def test_a_member_is_found(self) -> None:
        r = self.m.classify_file(self.m.SCENE_MEMBER, path="<member>")
        self.assertEqual(r["verdict"], self.m.PARTIAL, r["reason"])

    def test_a_guarded_fallback_is_not_a_member(self) -> None:
        r = self.m.classify_file(self.m.SCENE_CLEAN, path="<clean>")
        self.assertEqual(r["verdict"], self.m.REACHES, r["reason"])

    def test_an_early_return_fallback_is_the_upper_bound_of_the_fork(self) -> None:
        """Ранний возврат — НЕ член и НЕ «чисто»: он верхняя граница вилки."""
        r = self.m.classify_file(self.m.SCENE_FALLBACK, path="<fallback>")
        self.assertEqual(r["verdict"], self.m.PARTIAL_WEAK, r["reason"])

    def test_the_self_check_itself_says_the_axis_discriminates(self) -> None:
        sc = self.m.self_check()
        self.assertTrue(sc["ok"], sc)
        self.assertEqual({sc["member"], sc["clean"], sc["fallback"]},
                         {self.m.PARTIAL, self.m.REACHES, self.m.PARTIAL_WEAK})

    def test_the_self_check_covers_the_entry_guard_pair_too(self) -> None:
        """Самоконтроль обязан нести ОБЕ сцены охраны места зова (ADR-1178).

        Без них `ok` оставался бы зелёным у оси, которая эту форму не различает —
        и «предмет пуст» снова стало бы ответом о себе.
        """
        sc = self.m.self_check()
        self.assertEqual(sc["entry_fallback"], self.m.REACHES, sc)
        self.assertEqual(sc["entry_member"], self.m.PARTIAL, sc)
        for key in ("entry_fallback_reason", "entry_member_reason"):
            self.assertTrue((sc.get(key) or "").strip(),
                            f"{key} пуст — причина, которой нет, печаталась бы "
                            f"словом None (урок ADR-1177)")


class EntryGuardIsAsked(unittest.TestCase):
    """Охрана МЕСТА ЗОВА спрашивается и у ВХОДА, а не только у звеньев.

    Предмет ADR-1178: функция, зовомая из блока `__main__`, засеивалась
    состоянием `plain` БЕЗУСЛОВНО, и охрана её места зова не спрашивалась ни
    разу. Живая цена — `spa_core/reporting/auto_promoter.py`: расширенный охват
    объявил его ЕДИНСТВЕННЫМ предметом класса, а названный каталог у него
    доходит (`Path(args.data_dir) if args.data_dir else _resolve_data_dir()`).
    """

    def setUp(self) -> None:
        self.m = _load_tool()

    def test_a_fallback_helper_called_guarded_from_main_is_not_a_member(self) -> None:
        r = self.m.classify_file(self.m.SCENE_ENTRY_FALLBACK, path="<entry-ok>")
        self.assertEqual(r["verdict"], self.m.REACHES, r["reason"])

    def test_the_same_helper_called_unguarded_from_main_IS_a_member(self) -> None:
        """Обратная половина: подставь охрану ВСЕМ входам — и это замолчит.

        Без этой сцены правка «считать вход всегда охранённым» прошла бы зелёной
        и потеряла бы настоящего члена класса.
        """
        r = self.m.classify_file(self.m.SCENE_ENTRY_MEMBER, path="<entry-member>")
        self.assertEqual(r["verdict"], self.m.PARTIAL, r["reason"])

    def test_the_two_entry_scenes_differ_only_in_the_call_site_guard(self) -> None:
        """Сцены обязаны отличаться РОВНО осью, которую двигает правка.

        Иначе противоположные вердикты объяснялись бы любым другим различием, и
        пара перестала бы быть контролем (урок: «сцена обязана отличаться от
        мутанта по ТОЙ оси, которую он двигает»).
        """
        a = [x.strip() for x in self.m.SCENE_ENTRY_FALLBACK.strip().splitlines()]
        b = [x.strip() for x in self.m.SCENE_ENTRY_MEMBER.strip().splitlines()]
        self.assertEqual(len(a), len(b), "сцены разной длины — различий больше одного")
        diff = [(x, y) for x, y in zip(a, b) if x != y]
        self.assertEqual(len(diff), 1, f"различий {len(diff)}, ожидалось одно: {diff}")
        self.assertIn("if args.data_dir", diff[0][0])
        self.assertNotIn("if args.data_dir", diff[0][1])

    def test_the_entry_state_is_taken_from_the_call_site(self) -> None:
        """Прямой вопрос проводке: вход, зовомый под охраной, числится запаской."""
        import ast
        src = '''
import argparse
from pathlib import Path

def fallback():
    return Path(__file__).parent / "data"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    d = Path(args.data_dir) if args.data_dir else fallback()
'''
        tree = ast.parse(src)
        reach, no_entry = self.m._cli_reach(tree, {"data_dir"}, self.m._parents(tree))
        self.assertEqual(no_entry, "")
        self.assertEqual((reach or {}).get("fallback"), {"guarded"},
                         f"состояние входа взято НЕ у места зова: {reach}")

    def test_an_unguarded_entry_stays_plain(self) -> None:
        """Обратная половина проводки: без охраны состояние остаётся `plain`."""
        import ast
        src = '''
import argparse
from pathlib import Path

def fallback():
    return Path(__file__).parent / "data"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    d = fallback()
'''
        tree = ast.parse(src)
        reach, _ = self.m._cli_reach(tree, {"data_dir"}, self.m._parents(tree))
        self.assertEqual((reach or {}).get("fallback"), {"plain"}, reach)

    def test_the_walk_stops_at_the_main_block_and_not_above_it(self) -> None:
        """`stop=<узел блока>` — не украшение: без него охрана берётся ВЫШЕ блока.

        Сцена различающая: блок `__main__` вложен в `if`, упоминающий засев.
        Сними `stop` — и подъём по родителям дойдёт до ВНЕШНЕГО условия, вход
        объявится запаской, и настоящий член класса замолчит. На живом корпусе
        (416 файлов) эта мутация расхождений не даёт НИ ОДНОГО — то есть она
        эквивалентна НА КОРПУСЕ, но не ПО ПОСТРОЕНИЮ, и держать её должна сцена,
        а не везение корпуса.
        """
        import ast
        src = '''
import argparse
from pathlib import Path

data_dir = None

def fallback():
    return Path(__file__).parent / "data"

if data_dir:
    if __name__ == "__main__":
        ap = argparse.ArgumentParser()
        ap.add_argument("--data-dir", default=None)
        fallback()
'''
        tree = ast.parse(src)
        reach, _ = self.m._cli_reach(tree, {"data_dir"}, self.m._parents(tree))
        self.assertEqual((reach or {}).get("fallback"), {"plain"},
                         f"охрана взята ВЫШЕ блока __main__: {reach}")

    def test_the_main_block_condition_is_not_itself_a_guard(self) -> None:
        """`__name__ == "__main__"` охраной засева не является.

        Иначе ЛЮБОЙ вход из блока `__main__` объявился бы запаской, и класс
        опустел бы ПО ПОСТРОЕНИЮ — это и есть ошибка в сторону «чисто».
        """
        r = self.m.classify_file(self.m.SCENE_ENTRY_MEMBER, path="<entry-member>")
        self.assertEqual(r["verdict"], self.m.PARTIAL, r["reason"])
        self.assertIn("БЕЗУСЛОВНО", r["reason"])

    def test_the_live_auto_promoter_is_not_a_member(self) -> None:
        """Живой положительный контроль: прибор, на котором класс ошибся.

        Файл читается из ДЕРЕВА ЭТОГО ТЕСТА; нет его — тест падает ГРОМКО, а не
        проходит молча: предпосылку, которую сцена не обеспечила, судить нельзя.
        """
        victim = _REPO_ROOT / "spa_core" / "reporting" / "auto_promoter.py"
        self.assertTrue(victim.is_file(),
                        f"предпосылка НЕ ОБЕСПЕЧЕНА: {victim} нет в дереве")
        r = self.m.classify_file(victim.read_text(encoding="utf-8"),
                                 path=str(victim))
        self.assertEqual(r["verdict"], self.m.REACHES, r["reason"])


class UnresolvedCauseIsNamed(unittest.TestCase):
    """«НЕ ИЗМЕРЕНО» несёт ПРИЧИНУ из словаря производителя (ADR-1178, инв. #17)."""

    def setUp(self) -> None:
        self.m = _load_tool()

    def _cause(self, src: str) -> str:
        r = self.m.classify_file(src, path="<unresolved>")
        self.assertEqual(r["verdict"], self.m.UNMEASURED, r["reason"])
        return r["reason"]

    def test_a_helper_call_root_is_named_one_hop(self) -> None:
        why = self._cause('''
import argparse
from pathlib import Path

def repo_root():
    return Path(__file__).parent

def resolve(data_dir=None):
    if data_dir:
        return Path(data_dir)
    return repo_root() / "data"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    return 0 if (resolve(args.data_dir) / "a.json").exists() else 1
''')
        self.assertIn(self.m.NATURE_ONE_HOP, why)

    def test_a_parameter_root_is_named_another_input(self) -> None:
        why = self._cause('''
import argparse
from pathlib import Path

def measure(sandbox_root):
    return (sandbox_root / "data" / "a.json").exists()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--sandbox", default=None)
    args = ap.parse_args()
    return 0 if measure(Path(args.sandbox)) else 1
''')
        self.assertIn(self.m.NATURE_OTHER_INPUT, why)

    def test_a_local_binding_root_is_named_as_such(self) -> None:
        why = self._cause('''
import argparse, tempfile
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        return 0 if (tmp / "data" / "a.json").exists() else 1
''')
        self.assertIn(self.m.NATURE_LOCAL_BINDING, why)

    def test_the_meaningful_name_is_found_past_a_constructor(self) -> None:
        """Корень `Path(tmp) / "data"` — имена ДВА, и значимое ВТОРОЕ.

        Живая форма: `spa_core/api/whitelabel_api.py` стр. 1008. Без этой сцены
        правка «брать только ПЕРВОЕ имя выражения» прошла бы зелёной (выживший
        M14 первого мутационного прогона) — и причина у живого остатка сменилась
        бы с «локальной привязки» на «ничем не разрешился» МОЛЧА, то есть
        названный долг стал бы безымянным.
        """
        why = self._cause('''
import argparse, tempfile
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as t:
        tmp = t
        return 0 if (Path(tmp) / "data" / "a.json").exists() else 1
''')
        self.assertIn(self.m.NATURE_LOCAL_BINDING, why)
        self.assertIn("`tmp`", why)

    def test_an_unknown_root_is_still_named_and_never_blank(self) -> None:
        """Четвёртая природа — «ничем не разрешился», и она тоже НАЗВАНА.

        Молчаливая пустая причина сделала бы «не измерено» неотличимым от
        «названного долга», то есть сняла бы вопрос под видом ответа.
        """
        why = self._cause('''
import argparse, os

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    return 0 if os.path.exists(os.path.join(whoever(), "data", "a.json")) else 1
''')
        self.assertIn(self.m.NATURE_NO_NAME, why)
        self.assertNotIn("None", why)

    def test_every_nature_the_builder_can_emit_is_in_the_vocabulary(self) -> None:
        """Словарь и напечатанные слова не имеют права разойтись.

        Проба приёмки ввозит `UNRESOLVED_NATURES` отсюда и своей копии не держит;
        слово, которого в словаре нет, читалось бы пробой как БЕЗЫМЯННЫЙ остаток.
        """
        for name in ("NATURE_ONE_HOP", "NATURE_OTHER_INPUT",
                     "NATURE_LOCAL_BINDING", "NATURE_NO_NAME", "NATURE_NO_ROOT"):
            self.assertIn(getattr(self.m, name), self.m.UNRESOLVED_NATURES, name)
        self.assertTrue(all(isinstance(x, str) and x.strip()
                            for x in self.m.UNRESOLVED_NATURES),
                        self.m.UNRESOLVED_NATURES)


class CoverageIsDeclaredWide(unittest.TestCase):
    """Охват объявлен ПАКЕТАМИ, и «предмет пуст» — ответ о дереве (ADR-1178)."""

    def setUp(self) -> None:
        self.m = _load_tool()

    def test_the_whole_spa_core_package_is_in_the_surface(self) -> None:
        """Замер #1329: при двух каталогах поверхность 130, при пакетах — 416.

        Класс при этом непуст НЕ был: единственный «член» узкого ответа оказался
        ложным срабатыванием. Но ответ «пуст» о ДВУХ каталогах утверждением о
        дереве не являлся.
        """
        self.assertIn("spa_core", self.m.SURFACE_DIRS)
        self.assertNotIn("spa_core/monitoring", self.m.SURFACE_DIRS,
                         "подкаталог рядом с пакетом удвоил бы записи поверхности")

    def test_tests_are_outside_the_coverage_on_purpose(self) -> None:
        """Одноразовая сцена, читающая своё дерево, предметом класса не является."""
        self.assertNotIn("tests", self.m.SURFACE_DIRS)
        self.assertNotIn("spa_core/tests", self.m.SURFACE_DIRS)

    def test_every_package_the_card_named_is_in_the_coverage(self) -> None:
        """Карточка просила ТРИ пакета поимённо — ни один не вправе выпасть.

        Без этой проверки охват можно было бы тихо сузить на один пакет, и ответ
        «предмет пуст» снова стал бы утверждением о выборе каталогов.
        """
        for pkg in ("scripts", "spa_core", "research", "studio_shell"):
            self.assertIn(pkg, self.m.SURFACE_DIRS, pkg)

    def test_the_printed_claim_matches_the_number_of_scenes(self) -> None:
        """Строка отчёта не вправе утверждать «три формы», когда их пять.

        Это тот же класс, что устаревшее число в прозе: напечатанная претензия
        обязана совпадать с замером, иначе читатель верит ей, а не прибору.
        """
        sc = self.m.self_check()
        verdicts = [k for k in sc
                    if k in ("member", "clean", "fallback",
                             "entry_fallback", "entry_member")]
        self.assertEqual(len(verdicts), 5, sc)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _mkdirs(root, self.m)
            line = self.m.format_report(self.m.surface(root)).splitlines()[0]
        self.assertIn("ПЯТЬ", line, line)
        self.assertIn("МЕСТА ЗОВА", line, line)


class SelfCheckReddensOnABlindAxis(unittest.TestCase):
    """Самоконтроль обязан СТАТЬ красным, когда ось теряет форму (ADR-1178).

    Без этого `ok` остался бы зелёным у оси, которая пару «охрана места зова» не
    различает, — и «предмет пуст» снова читалось бы как ответ о дереве. Проверка
    зовёт настоящий самоконтроль на НАСТОЯЩЕЙ ослеплённой копии прибора, а не
    рассуждает о конъюнкции.
    """

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.copy = Path(self._td.name) / "blind.py"

    def tearDown(self) -> None:
        self._td.cleanup()

    def _blind(self, old: str, new: str):
        src = _TOOL.read_text(encoding="utf-8")
        self.assertEqual(src.count(old), 1, f"якорь не уникален: {old!r}")
        self.copy.write_text(src.replace(old, new), encoding="utf-8")
        return _load_tool(self.copy)

    def test_the_pre_adr_1178_axis_fails_its_own_self_check(self) -> None:
        m = self._blind('"guarded" if guarded_site else "plain")', '"plain")')
        sc = m.self_check()
        self.assertFalse(sc["ok"], sc)
        self.assertEqual(sc["entry_fallback"], m.PARTIAL, sc)

    def test_guarding_every_entry_also_fails_the_self_check(self) -> None:
        m = self._blind('"guarded" if guarded_site else "plain")', '"guarded")')
        sc = m.self_check()
        self.assertFalse(sc["ok"], sc)
        self.assertEqual(sc["entry_member"], m.REACHES, sc)

    def test_a_blind_axis_makes_the_cli_return_two(self) -> None:
        """Код возврата — ВТОРОЕ наблюдение: ослепшая ось даёт 2, не 0."""
        m = self._blind('"guarded" if guarded_site else "plain")', '"plain")')
        self.assertEqual(m.main(["--self-check"]), 2)


class CalibrationPositiveControls(unittest.TestCase):
    """Пять форм, на которых мера ошибалась в сторону находки. Каждая НАЗВАНА."""

    def setUp(self) -> None:
        self.m = _load_tool()

    def test_the_flags_own_default_is_not_a_read(self) -> None:
        """`default=str(_REPO_ROOT / "data")` — умолчание флага, а не чтение.

        Замер: так были объявлены предметом `evaluate_shadow_trigger`,
        `pin_identity_authority_census`, `artifact_edition`.
        """
        src = '''
import argparse
from pathlib import Path
_REPO_ROOT = Path(__file__).resolve().parents[1]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(_REPO_ROOT / "data"))
    args = ap.parse_args()
    return 0 if (Path(args.data_dir) / "a.json").exists() else 1
'''
        r = self.m.classify_file(src, path="<flag-default>")
        self.assertNotIn(r["verdict"], (self.m.PARTIAL, self.m.PARTIAL_WEAK),
                         r["reason"])
        self.assertTrue(any(x["origin"] == self.m.FLAG_DEFAULT for x in r["reads"]),
                        r["reads"])

    def test_a_relative_literal_naming_an_artifact_is_not_a_read(self) -> None:
        """`{"nav": "data/portfolio_nav.json"}` — ИМЯ артефакта, не чтение.

        Замер: так были объявлены предметом `data_freshness_monitor._FILE_MAP` и
        `card_acceptance._LPC_ARTIFACT`.
        """
        src = '''
import argparse, json
from pathlib import Path

def resolve(rel, base):
    return Path(base) / rel[5:]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    json.loads(resolve("data/portfolio_nav.json", args.data_dir).read_text())
    return 0
'''
        r = self.m.classify_file(src, path="<artifact-name>")
        self.assertNotIn(r["verdict"], (self.m.PARTIAL, self.m.PARTIAL_WEAK),
                         r["reason"])
        self.assertFalse([x for x in r["reads"] if x["form"] == "relative_literal"],
                         r["reads"])

    def test_the_same_literal_opened_directly_IS_a_read(self) -> None:
        """Обратная половина: `open("data/x.json")` — именно чтение дерева запуска.

        Без этой сцены правило «литерал считается чтением только у открывателя»
        зелено и при мере, не считающей его НИКОГДА.
        """
        src = '''
import argparse

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    with open("data/portfolio_nav.json") as fh:
        return 0 if fh.read() else 1
'''
        r = self.m.classify_file(src, path="<opened-literal>")
        self.assertEqual(r["verdict"], self.m.PARTIAL, r["reason"])

    def test_a_read_off_the_cli_path_is_another_statement(self) -> None:
        """Ступень моста `run(root=…)` — ДРУГОЙ вход с ДРУГИМ параметром.

        Замер: так были объявлены предметом `judge_alone_price.run` и
        `tree_lifetime_census.run`, чьи `main` разрешают каталог честно.
        """
        src = '''
import argparse
from pathlib import Path

def run(root=None):
    base = Path(root) if root else Path(__file__).resolve().parents[2]
    return (base / "data" / "a.json").exists()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    return 0 if (Path(args.data_dir) / "a.json").exists() else 1
'''
        r = self.m.classify_file(src, path="<off-cli>")
        self.assertNotIn(r["verdict"], (self.m.PARTIAL, self.m.PARTIAL_WEAK),
                         r["reason"])
        self.assertTrue(any(x["origin"] == self.m.OFF_CLI_PATH for x in r["reads"]),
                        r["reads"])

    def test_an_interprocedural_guard_is_a_fallback(self) -> None:
        """`if args.data_dir: measure(...) else: run()` — запаска ПО ЗОВУ.

        Замер: так были объявлены предметом `adapter_repair_price`,
        `criterion_sign_price`, `move_cost_composition_price`,
        `swap_existence_price`.
        """
        src = '''
import argparse
from pathlib import Path

def measure(d):
    return (Path(d) / "a.json").exists()

def run():
    base = Path(__file__).resolve().parents[2]
    return measure(base / "data")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    return 0 if (measure(Path(args.data_dir)) if args.data_dir else run()) else 1
'''
        r = self.m.classify_file(src, path="<interprocedural>")
        self.assertEqual(r["verdict"], self.m.REACHES, r["reason"])

    def test_a_local_sandbox_root_is_not_the_module_tree(self) -> None:
        """Имя `root` ОДНОЙ функции не делает деревом модуля параметр ДРУГОЙ.

        Замер: так были объявлены предметом `decision_journal_coverage` и
        `decision_record_verdict_sensitivity`, читающие `root / "data"`
        одноразовой песочницы, которую сами же и создали.
        """
        src = '''
import argparse, tempfile
from pathlib import Path

def elsewhere():
    root = Path(__file__).resolve().parents[2]
    return root / "data"

def stage(root):
    (root / "data").mkdir(parents=True, exist_ok=True)
    return (root / "data" / "a.json").exists()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    sandbox = Path(tempfile.mkdtemp())
    return 0 if stage(sandbox / "base") and args.data_dir else 1
'''
        r = self.m.classify_file(src, path="<sandbox-root>")
        self.assertNotIn(r["verdict"], (self.m.PARTIAL, self.m.PARTIAL_WEAK),
                         r["reason"])
        self.assertFalse([x for x in r["reads"]
                          if x["origin"] == self.m.MODULE_ALWAYS], r["reads"])

    def test_a_module_level_definition_is_not_a_read(self) -> None:
        """`DEFAULT_DATA = ROOT / "data"` на уровне модуля — ОПРЕДЕЛЕНИЕ пути.

        Замер: так был объявлен предметом `edge_pt_fixed_vs_float`, у которого эта
        константа и есть умолчание флага. Использования константы судятся по месту.
        """
        src = '''
import argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "data"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    args = ap.parse_args()
    return 0 if (Path(args.data_dir) / "a.json").exists() else 1
'''
        r = self.m.classify_file(src, path="<module-definition>")
        self.assertNotIn(r["verdict"], (self.m.PARTIAL, self.m.PARTIAL_WEAK),
                         r["reason"])
        self.assertTrue(any(x["origin"] == self.m.MODULE_DEFINITION
                            for x in r["reads"]), r["reads"])

    def test_an_attribute_call_is_not_a_same_named_local_function(self) -> None:
        """`subprocess.run(...)` НЕ делает достижимой свою функцию `run`.

        Замер: именно так `tree_lifetime_census.run` оказался «на пути от CLI».
        """
        m = _load_tool()
        import ast
        tree = ast.parse('''
import subprocess
def run(root=None):
    pass
def helper():
    subprocess.run(["true"])
def main():
    helper()
''')
        reach, no_entry = m._cli_reach(tree, {"data_dir"}, m._parents(tree))
        self.assertEqual(no_entry, "")
        self.assertNotIn("run", reach or {})


class ThirdOutcomeIsNeverSilent(unittest.TestCase):
    """«НЕ ИЗМЕРЕНО» обязано быть отдельным значением с причиной (инв. #17)."""

    def setUp(self) -> None:
        self.m = _load_tool()

    def test_an_unparsable_file_is_unmeasured_with_a_reason(self) -> None:
        r = self.m.classify_file('def main(:\n', path="<broken>")
        self.assertEqual(r["verdict"], self.m.UNMEASURED)
        self.assertIn("не разобрался", r["reason"])

    def test_a_file_without_the_flag_is_outside_the_surface_and_says_so(self) -> None:
        r = self.m.classify_file('x = 1\n', path="<no-flag>")
        self.assertEqual(r["verdict"], self.m.UNMEASURED)
        self.assertIn("входом не объявлен", r["reason"])

    def test_a_missing_surface_directory_is_unmeasured_not_clean(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rep = self.m.surface(Path(td))
            self.assertEqual(sorted(rep["missing_dirs"]),
                             sorted(list(self.m.SURFACE_DIRS)))
            self.assertEqual(rep["surface_total"], 0)

    def test_an_unresolved_root_is_unmeasured_not_a_member(self) -> None:
        src = '''
import argparse, os
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    return 0 if os.path.exists(os.path.join(whoever(), "data", "a.json")) else 1
'''
        r = self.m.classify_file(src, path="<unresolved>")
        self.assertEqual(r["verdict"], self.m.UNMEASURED, r["reason"])
        self.assertIn("неразрешимы", r["reason"])


class CliOutcomesAreDistinguishable(unittest.TestCase):
    """Коды возврата прибора: 0 пусто · 1 находка · 2 НЕ ИЗМЕРЕНО (инв. #17)."""

    def setUp(self) -> None:
        self.m = _load_tool()
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        # Каталоги сцены берутся ИЗ `SURFACE_DIRS` прибора, а не набираются
        # вторым списком (ADR-1178): охват объявлен в ОДНОМ месте, и расширив
        # его, цикл иначе красил бы эти тесты «нечитаемым каталогом поверхности»
        # — то есть по календарю охвата, а не по предмету проверки.
        _mkdirs(self.root, self.m)

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_an_empty_subject_returns_zero(self) -> None:
        (self.root / "scripts" / "honest.py").write_text(
            self.m.SCENE_CLEAN, encoding="utf-8")
        self.assertEqual(self.m.main(["--repo-root", str(self.root)]), 0)

    def test_a_found_member_returns_one(self) -> None:
        (self.root / "scripts" / "member.py").write_text(
            self.m.SCENE_MEMBER, encoding="utf-8")
        self.assertEqual(self.m.main(["--repo-root", str(self.root)]), 1)

    def test_an_unreadable_named_tree_returns_two(self) -> None:
        self.assertEqual(
            self.m.main(["--repo-root", str(self.root / "no-such-tree")]), 2)

    def test_a_missing_surface_directory_returns_two(self) -> None:
        shutil.rmtree(self.root / "spa_core")
        self.assertEqual(self.m.main(["--repo-root", str(self.root)]), 2)


class ProbeContour(unittest.TestCase):
    """Проба приёмки: зелена на целом контуре, красна на КАЖДОМ порванном звене."""

    def setUp(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        self.assertIn("named_data_dir_class_measurable", ca.PROBES)
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        _mkdirs(self.root, _load_tool())
        shutil.copyfile(_TOOL, self.root / "scripts" / "named_data_dir_census.py")

    def tearDown(self) -> None:
        self._td.cleanup()

    def _clean_tool(self) -> None:
        """Прибор в дереве + один честный прибор в поверхности."""
        (self.root / "scripts" / "honest.py").write_text(
            _load_tool().SCENE_CLEAN, encoding="utf-8")

    def test_the_whole_contour_is_satisfied(self) -> None:
        self._clean_tool()
        state, why = self.ca.run_probe("named_data_dir_class_measurable", repo_root=str(self.root))
        self.assertEqual(state, self.ca.SATISFIED, why)
        self.assertIn("ИЗМЕРЕНО", why)

    def test_a_real_member_in_the_tree_makes_it_not_satisfied(self) -> None:
        """Порванное звено: в поверхности есть прибор, читающий своё дерево."""
        self._clean_tool()
        (self.root / "spa_core" / "monitoring" / "member.py").write_text(
            _load_tool().SCENE_MEMBER, encoding="utf-8")
        state, why = self.ca.run_probe("named_data_dir_class_measurable", repo_root=str(self.root))
        self.assertEqual(state, self.ca.NOT_SATISFIED, why)
        self.assertIn("member.py", why)

    def test_a_missing_tool_is_unmeasured(self) -> None:
        """Порванное звено: прибора переписи в дереве нет."""
        (self.root / "scripts" / "named_data_dir_census.py").unlink()
        state, why = self.ca.run_probe("named_data_dir_class_measurable", repo_root=str(self.root))
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("прибора переписи нет", why)

    def test_a_tool_without_the_doors_is_unmeasured(self) -> None:
        """Порванное звено: ПОДСТРОКОЙ проба не проходит (ADR-333).

        Файл называет все нужные слова в докстринге и не несёт ни одной двери.
        """
        (self.root / "scripts" / "named_data_dir_census.py").write_text(
            '"""self_check surface classify_file PARTIAL REACHES — только слова."""\n',
            encoding="utf-8")
        state, why = self.ca.run_probe("named_data_dir_class_measurable", repo_root=str(self.root))
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("двери", why)

    def test_a_blind_axis_is_unmeasured_not_clean(self) -> None:
        """Порванное звено: самоконтроль говорит «не различаю»."""
        self._clean_tool()
        tool = self.root / "scripts" / "named_data_dir_census.py"
        src = tool.read_text(encoding="utf-8").replace(
            'return {"ok": ok,', 'return {"ok": False,')
        tool.write_text(src, encoding="utf-8")
        state, why = self.ca.run_probe("named_data_dir_class_measurable", repo_root=str(self.root))
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("НЕ РАЗЛИЧАЕТ", why)

    def test_an_unreadable_surface_is_unmeasured_not_clean(self) -> None:
        """Порванное звено: каталога поверхности в дереве нет."""
        shutil.rmtree(self.root / "spa_core")
        state, why = self.ca.run_probe("named_data_dir_class_measurable", repo_root=str(self.root))
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("поверхности не прочитан", why)

    def test_the_tree_is_an_input_and_the_door_is_declared(self) -> None:
        """Каталог дерева — ВХОД пробы, иначе она отвечает о дереве МОДУЛЯ."""
        self.assertIn("repo_root",
                      self.ca.probe_tree_inputs("named_data_dir_class_measurable"))


_PROBE = "named_data_dir_axis_sees_the_entry_guard"


class EntryGuardProbeContour(unittest.TestCase):
    """Проба ADR-1178: зелена на целом контуре, красна на КАЖДОМ порванном звене.

    Звенья НАЗВАНЫ поимённо, и у двух из них вердикты ПРОТИВОПОЛОЖНЫ (ложное
    срабатывание ↔ потерянный член) — одна сцена ни одну из двух ошибок
    поодиночке не ловит.
    """

    def setUp(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        self.assertIn(_PROBE, ca.PROBES)
        self.m = _load_tool()
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        _mkdirs(self.root, self.m)
        self.tool = self.root / "scripts" / "named_data_dir_census.py"
        shutil.copyfile(_TOOL, self.tool)
        (self.root / "scripts" / "honest.py").write_text(
            self.m.SCENE_CLEAN, encoding="utf-8")

    def tearDown(self) -> None:
        self._td.cleanup()

    def _patch_tool(self, old: str, new: str) -> None:
        """Правка ОДНОЙ уникальной строки копии прибора; неуникальная — отказ.

        Якорь обязан быть уникален: уехав в чужое место, правка изобразила бы
        порванное звено, которого тест не рвал.
        """
        src = self.tool.read_text(encoding="utf-8")
        self.assertEqual(src.count(old), 1, f"якорь не уникален: {old!r}")
        self.tool.write_text(src.replace(old, new), encoding="utf-8")

    def _run(self):
        return self.ca.run_probe(_PROBE, repo_root=str(self.root))

    def test_the_whole_contour_is_satisfied(self) -> None:
        state, why = self._run()
        self.assertEqual(state, self.ca.SATISFIED, why)
        self.assertIn("РАЗЛИЧАЕТ охрану МЕСТА ЗОВА", why)

    def test_the_pre_adr_1178_axis_is_a_false_positive_and_reddens(self) -> None:
        """Звено: состояние входа снова засеивается `plain` безусловно.

        Это ДОСЛОВНО байты до ADR-1178, и вердикт обязан стать `not_satisfied`:
        ось объявляет предметом прибор, у которого названный каталог доходит.
        """
        self._patch_tool('"guarded" if guarded_site else "plain")',
                         '"plain")')
        state, why = self._run()
        self.assertEqual(state, self.ca.NOT_SATISFIED, why)
        self.assertIn("ЛОЖНОЕ СРАБАТЫВАНИЕ", why)

    def test_guarding_every_entry_loses_a_real_member_and_reddens(self) -> None:
        """Звено (обратная половина): охрана подставлена ВСЕМ входам."""
        self._patch_tool('"guarded" if guarded_site else "plain")',
                         '"guarded")')
        state, why = self._run()
        self.assertEqual(state, self.ca.NOT_SATISFIED, why)
        self.assertIn("ПОТЕРЯН ЧЛЕН", why)

    def test_a_narrow_coverage_reddens(self) -> None:
        """Звено: охват сужен назад до двух каталогов."""
        self._patch_tool(
            'SURFACE_DIRS: Tuple[str, ...] = ("scripts", "spa_core", "research", "studio_shell")',
            'SURFACE_DIRS: Tuple[str, ...] = ("scripts", "spa_core/monitoring")')
        state, why = self._run()
        self.assertEqual(state, self.ca.NOT_SATISFIED, why)
        self.assertIn("ОХВАТ УЗОК", why)

    def test_a_nameless_remainder_reddens(self) -> None:
        """Звено: причина остатка снята — «не измерено» без природы.

        В поверхность кладётся прибор с НЕРАЗРЕШИМЫМ корнем: без него звено
        порвать нечем, и тест зеленел бы, ничего не проверив.
        """
        (self.root / "scripts" / "foggy.py").write_text('''
import argparse, os

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args()
    return 0 if os.path.exists(os.path.join(whoever(), "data", "a.json")) else 1
''', encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, self.ca.SATISFIED,
                         f"предпосылка: с НАЗВАННОЙ причиной контур зелен — {why}")
        self._patch_tool(
            'detail = _unresolved_cause(root, owner, owner_scope, funcs_by_name)',
            'detail = "корень не разрешился"')
        state, why = self._run()
        self.assertEqual(state, self.ca.NOT_SATISFIED, why)
        self.assertIn("ОСТАТОК БЕЗЫМЯНЕН", why)
        self.assertIn("foggy.py", why)

    def test_an_empty_nature_vocabulary_is_unmeasured_not_clean(self) -> None:
        """Звено: словарь природ пуст — любая пометка сошла бы за названную."""
        self._patch_tool("    NATURE_ONE_HOP, NATURE_OTHER_INPUT, NATURE_LOCAL_BINDING,",
                         "    # природы сняты")
        self._patch_tool("    NATURE_NO_NAME, NATURE_NO_ROOT,\n)", ")")
        state, why = self._run()
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("ПУСТ", why)

    def test_a_missing_tool_is_unmeasured(self) -> None:
        """Звено: прибора переписи в дереве нет."""
        self.tool.unlink()
        state, why = self._run()
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("прибора переписи нет", why)

    def test_the_probe_does_not_pass_by_substring(self) -> None:
        """Звено: файл называет все слова и не несёт ни одной двери (ADR-333)."""
        self.tool.write_text(
            '"""SCENE_ENTRY_FALLBACK SCENE_ENTRY_MEMBER UNRESOLVED_NATURES '
            'SURFACE_DIRS classify_file surface REACHES PARTIAL — только слова."""\n',
            encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("двери", why)

    def test_an_unreadable_surface_is_unmeasured_not_clean(self) -> None:
        """Звено: каталога объявленного охвата в дереве нет."""
        shutil.rmtree(self.root / "research")
        state, why = self._run()
        self.assertEqual(state, self.ca.UNMEASURED, why)
        self.assertIn("поверхности не прочитан", why)

    def test_the_tree_is_an_input_and_the_door_is_declared(self) -> None:
        """Дерево — ВХОД, иначе проба отвечает о дереве МОДУЛЯ (ADR-1107)."""
        self.assertIn("repo_root", self.ca.probe_tree_inputs(_PROBE))

    def test_a_single_missing_door_is_named_by_name(self) -> None:
        """Звено: все двери на месте, кроме ОДНОЙ — словаря природ.

        Сцена «ни одной двери» этого не ловит: она падает на первой же
        проверке, какой бы та ни была, и снятие ОДНОГО имени из перечня дверей
        прошло бы мимо неё молча.
        """
        self._patch_tool("UNRESOLVED_NATURES: Tuple[str, ...] = (",
                         "_RETIRED_NATURES: Tuple[str, ...] = (")
        state, why = self._run()
        self.assertEqual(state, self.ca.UNMEASURED, why)
        # Сверяется СЛОВО ПЕРЕЧНЯ ДВЕРЕЙ, а не имя подстрокой: мутация, снявшая
        # имя из перечня, оставляла падение `AttributeError`, в тексте которого
        # это же имя ЕСТЬ, — и тест проходил по НЕВЕРНОЙ причине (выживший M20
        # первого мутационного прогона). Дефект был у МЕРКИ, не у кода.
        self.assertIn("нет двери `UNRESOLVED_NATURES`", why)
        self.assertNotIn("AttributeError", why)

    def test_the_verdict_and_the_exit_code_are_two_observations(self) -> None:
        """Проба судит ВЕРДИКТ прибора, а не его код возврата.

        На сцене без находок прибор выходит нулём, и проба обязана быть зелёной
        по ТОМУ ЖЕ дереву — иначе она отвечала бы о коде, а не о классе.
        """
        self.assertEqual(self.m.main(["--repo-root", str(self.root)]), 0)
        state, _ = self._run()
        self.assertEqual(state, self.ca.SATISFIED)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
