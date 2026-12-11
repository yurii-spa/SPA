"""Батарея переписи «у какой двери доставки НЕТ пробы в `PROBES`» (ADR-1245).

У КАЖДОЙ проверки здесь есть положительный контроль, и каждый воспроизводит
НАСТОЯЩУЮ ошибку — свою либо чужую, названную в правилах:

  * докстринг, называющий дверь, зачтённый за покрытие — «подстрока по ВСЕМУ
    тексту отказа есть тавтология»;
  * реестр `PROBES: dict[...] = {...}`, невидимый читателю `ast.Assign` —
    «реестр, объявленный `NAME: type = {...}`, читателю `ast.Assign` НЕ ВИДЕН»
    («сцен 0» при 18 сценах);
  * ЛОЖНАЯ НАХОДКА первой редакции этого же прибора: `resolve_delivery_path`
    объявлена предметом, хотя её меряет проба, поднимающая `mod.main()` через
    драйвер-СТРОКУ, — мерка отвечала «называет ли проба дверь» вместо
    «меряется ли исход двери»;
  * «не измерено», выданное за ноль: `main()` нет / реестра нет ⇒ вердикта о
    классе НЕТ (инв. #17), а не «чисто».

Сцены СИНТЕТИЧЕСКИЕ не из лени: построй их на живом составе дверей — и
батарея ослепнет РОВНО в тот день, когда класс погасят, потому что
«сцену не изобразить» станет неотличимо от «прибор сломался». Род, который
надо мерить всегда, нельзя ставить на состояние, которое мы собираемся менять
(приём ADR-1244 §3а). Два замера НА ЖИВОМ дереве всё же есть — оба про
ПОЛОЖИТЕЛЬНЫЙ контроль найденного дефекта, и оба сформулированы в устойчивую
сторону.
"""

from __future__ import annotations

import importlib.util
import sys
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "scripts" / "delivery_door_probe_census.py"


def _load():
    """Прибор грузится ПО ПУТИ и ставится в `sys.modules` под своим именем.

    Ввоз по имени отдал бы копию, попавшую в `sys.modules` первой, то есть
    прибор ДРУГОГО дерева — ровно дефект карточки «проба приёмки мерит
    СОСЕДНЮЮ дверь».
    """
    spec = importlib.util.spec_from_file_location("_c1413_door_probe_census", TOOL)
    assert spec and spec.loader, f"прибор не грузится по пути: {TOOL}"
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_c1413_door_probe_census"] = mod
    spec.loader.exec_module(mod)
    return mod


CENSUS = _load()


def _scene(tmp: Path, *, cli: str, registry: str,
           cli_name: str = "push_to_github.py") -> Path:
    """Одноразовое дерево: один CLI доставки + один модуль-реестр."""
    (tmp / cli_name).write_text(textwrap.dedent(cli), encoding="utf-8")
    reg = tmp / "spa_core" / "monitoring"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / "card_acceptance.py").write_text(textwrap.dedent(registry), encoding="utf-8")
    return tmp


def _run(tmp: Path, *, clis=("push_to_github.py",), hops: int = 1,
         prefixes=("enforce_delivery_", "pin_delivery_", "resolve_delivery_")):
    result = CENSUS.census(tmp, list(clis), CENSUS.DEFAULT_REGISTRY, prefixes, hops)
    return result, CENSUS.verdict_exit_code(result)


def _state(result, door: str) -> str:
    for entry in result["per_door"]:
        if entry["door"] == door:
            return entry["state"]
    raise AssertionError(
        f"двери {door} нет в поверхности вовсе: {[e['door'] for e in result['per_door']]}")


BASE_CLI = """
    def enforce_delivery_alpha(files):
        raise SystemExit(7)

    def enforce_delivery_beta(files):
        raise SystemExit(8)

    def main():
        enforce_delivery_alpha([])
        enforce_delivery_beta([])
"""


class DocstringIsNotCoverage(unittest.TestCase):
    """Докстринг, называющий дверь, покрытием НЕ является — и это обе стороны."""

    def test_a_docstring_naming_the_door_is_not_coverage(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='''
                def _probe_alpha(arg):
                    """Проба мерит enforce_delivery_alpha и больше ничего."""
                    return "satisfied", "ничего не звали"

                PROBES = {"alpha": _probe_alpha}
            ''')
            result, _ = _run(tmp)
        self.assertNotEqual(
            CENSUS.NAMED, _state(result, "enforce_delivery_alpha"),
            "докстринг, УПОМИНАЮЩИЙ дверь, зачтён покрытием — мерка стала "
            "тавтологией: так же называет двери и сам прибор, десяток раз в прозе")

    def test_the_same_name_in_a_real_call_is_coverage(self):
        """ОБРАТНАЯ половина: без неё проверка выше прошла бы и у прибора,
        который не видит покрытия НИКОГДА."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='''
                def _probe_alpha(arg):
                    import importlib.util as ilu
                    mod = _load_cli()
                    mod.enforce_delivery_alpha([])
                    return "satisfied", "дверь позвана"

                def _load_cli():
                    return None

                PROBES = {"alpha": _probe_alpha}
            ''')
            result, _ = _run(tmp)
        self.assertEqual(CENSUS.NAMED, _state(result, "enforce_delivery_alpha"))

    def test_a_string_literal_counts_only_as_a_call_argument(self):
        """`getattr(mod, "дверь")` — измеренная форма; `x = "дверь"` — проза."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='''
                def _probe_alpha(arg):
                    label = "enforce_delivery_alpha"
                    return "satisfied", label

                def _probe_beta(arg):
                    door = getattr(object(), "enforce_delivery_beta", None)
                    return "satisfied", str(door)

                PROBES = {"alpha": _probe_alpha, "beta": _probe_beta}
            ''')
            result, _ = _run(tmp)
        self.assertNotEqual(CENSUS.NAMED, _state(result, "enforce_delivery_alpha"),
                            "свободная строка-присваивание зачтена покрытием")
        self.assertEqual(CENSUS.NAMED, _state(result, "enforce_delivery_beta"),
                         "`getattr(obj, \"дверь\")` НЕ зачтён — измеренная форма "
                         "потеряна, и покрытие недооценено")


class RegistryFormIsRead(unittest.TestCase):
    """`PROBES` объявлен `AnnAssign` — читатель `ast.Assign` увидел бы НОЛЬ."""

    # Одна и та же проба, и РОВНО одна строка разницы — форма объявления
    # реестра. Склеивать блоки с РАЗНЫМИ отступами нельзя: `textwrap.dedent`
    # берёт ОБЩИЙ префикс, и сцена перестаёт разбираться (поймано на себе —
    # две проверки покраснели дефектом СЦЕНЫ, а не прибора).
    ANNOTATED = """
        def _probe_alpha(arg):
            mod = None
            mod.enforce_delivery_alpha([])
            return "satisfied", ""

        PROBES: dict[str, object] = {"alpha": _probe_alpha}
    """
    PLAIN = """
        def _probe_alpha(arg):
            mod = None
            mod.enforce_delivery_alpha([])
            return "satisfied", ""

        PROBES = {"alpha": _probe_alpha}
    """

    def test_annotated_assignment_registry_is_read(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.ANNOTATED)
            result, _ = _run(tmp)
        self.assertEqual(1, result["registered_probes"],
                         "реестр формы `PROBES: dict[...] = {...}` не прочитан — "
                         "прибор объявил бы предметом ВСЕ двери")
        self.assertEqual(CENSUS.NAMED, _state(result, "enforce_delivery_alpha"))

    def test_plain_assignment_registry_is_read_too(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.PLAIN)
            result, _ = _run(tmp)
        self.assertEqual(1, result["registered_probes"])

    def test_a_missing_registry_is_unmeasured_not_a_finding(self):
        """Реестра нет ⇒ вердикта о классе НЕТ. Объявить предметом все двери
        было бы громкой находкой о том, чего прибор не видел."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='''
                def _probe_alpha(arg):
                    return "satisfied", ""
            ''')
            result, code = _run(tmp)
        self.assertEqual(CENSUS.EXIT_UNMEASURED, code)
        self.assertEqual(CENSUS.UNMEASURED, result["registry_state"])
        self.assertEqual([], result["subject"], "предмет выдуман при непрочитанном реестре")
        self.assertIn("PROBES", result["registry_reason"] or "")

    def test_a_registry_that_is_not_a_dict_is_unmeasured(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='''
                def _probe_alpha(arg):
                    return "satisfied", ""

                PROBES = dict(alpha=_probe_alpha)
            ''')
            result, code = _run(tmp)
        self.assertEqual(CENSUS.EXIT_UNMEASURED, code)
        self.assertEqual([], result["subject"])


class TransitiveReachInsideTheCli(unittest.TestCase):
    """Проба назвала дверь ⇒ мерит и те, что та ЗОВЁТ (случай ADR-1200)."""

    CLI = """
        def enforce_delivery_far(files):
            raise SystemExit(9)

        def enforce_delivery_near(files):
            enforce_delivery_far(files)

        def main():
            enforce_delivery_near([])
    """

    def test_a_door_called_by_a_named_door_is_reached_and_the_path_is_printed(self):
        with _tmp() as tmp:
            _scene(tmp, cli=self.CLI, registry='''
                def _probe_near(arg):
                    mod = None
                    mod.enforce_delivery_near([])
                    return "satisfied", ""

                PROBES = {"near": _probe_near}
            ''')
            result, _ = _run(tmp)
        self.assertEqual(CENSUS.NAMED, _state(result, "enforce_delivery_far"))
        far = next(e for e in result["per_door"] if e["door"] == "enforce_delivery_far")
        chains = [r["cli_path"] for r in far["by"]]
        self.assertIn(["enforce_delivery_near", "enforce_delivery_far"], chains,
                      "путь не напечатан — «покрыта» без пути нельзя перемерить")

    # Та же сцена, РОВНО одна разница: `near` больше не зовёт `far`, а `main()`
    # по-прежнему зовёт обе — значит `far` остаётся В ПОВЕРХНОСТИ, и вопрос
    # ровно про достижимость ПРОБОЙ. Убери `far` из `main()` — и он выпал бы из
    # поверхности вовсе, то есть сцена мерила бы ДРУГОЕ звено.
    CLI_WITHOUT_THE_EDGE = """
        def enforce_delivery_far(files):
            raise SystemExit(9)

        def enforce_delivery_near(files):
            pass

        def main():
            enforce_delivery_near([])
            enforce_delivery_far([])
    """

    PROBE_NAMING_NEAR = """
        def _probe_near(arg):
            mod = None
            mod.enforce_delivery_near([])
            return "satisfied", ""

        PROBES = {"near": _probe_near}
    """

    def test_without_the_call_the_far_door_is_not_reached(self):
        """ОБРАТНАЯ половина: достижимость взялась из ГРАФА, а не подарена всем."""
        with _tmp() as tmp:
            _scene(tmp, cli=self.CLI_WITHOUT_THE_EDGE,
                   registry=self.PROBE_NAMING_NEAR)
            result, _ = _run(tmp)
        self.assertEqual(CENSUS.NAMED, _state(result, "enforce_delivery_near"))
        self.assertEqual(CENSUS.UNPROBED, _state(result, "enforce_delivery_far"),
                         "дальняя дверь зачтена покрытием без РЕБРА графа — "
                         "транзитивность подарена всем, а не измерена")


class CliWideIsAThirdRod(unittest.TestCase):
    """ЛОЖНАЯ НАХОДКА первой редакции прибора — положительный контроль.

    Проба поднимает `mod.main()` драйвером-СТРОКОЙ и двери не называет.
    Объявить её предметом (как сделала первая редакция с
    `resolve_delivery_path`) — выдумать находку; объявить покрытием — выдать
    «не измерено» за ноль. Род ТРЕТИЙ.
    """

    DRIVER_PROBE = '''
        def _probe_whole_cli(arg):
            driver = (
                "import importlib.util, sys\\n"
                "spec = importlib.util.spec_from_file_location('p', sys.argv[1])\\n"
                "mod = importlib.util.module_from_spec(spec)\\n"
                "spec.loader.exec_module(mod)\\n"
                "mod.main()\\n")
            pusher = "push_to_github.py"
            return "satisfied", driver + pusher

        PROBES = {"whole": _probe_whole_cli}
    '''

    def test_a_probe_running_the_whole_cli_gives_the_third_rod(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.DRIVER_PROBE)
            result, code = _run(tmp)
        self.assertEqual(CENSUS.CLI_WIDE, _state(result, "enforce_delivery_alpha"))
        self.assertEqual([], result["subject"],
                         "дверь, которую проба поднимает путём CLI, объявлена "
                         "ПРЕДМЕТОМ — это ровно ложная находка первой редакции")
        self.assertEqual(["enforce_delivery_alpha", "enforce_delivery_beta"],
                         sorted(result["cli_wide"]))
        self.assertEqual(CENSUS.EXIT_UNMEASURED, code,
                         "вилка непуста, а код говорит «чисто» — неизвестное "
                         "выдано за ноль")

    def test_without_the_cli_name_the_door_is_the_subject(self):
        """ОБРАТНАЯ половина: третий род взялся из признака, а не выдан всем.

        Без неё проверка выше прошла бы и у прибора, у которого ПРЕДМЕТ пуст
        всегда, — а именно пустой предмет и есть то, чем прибор отчитывается.
        """
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI,
                   registry=self.DRIVER_PROBE.replace('"push_to_github.py"', '"nothing"'))
            result, code = _run(tmp)
        self.assertEqual(CENSUS.UNPROBED, _state(result, "enforce_delivery_alpha"))
        self.assertEqual(CENSUS.EXIT_FINDINGS, code)
        self.assertEqual([], result["cli_wide"])

    def test_a_docstring_mentioning_the_cli_is_not_a_cli_run(self):
        """Проба, лишь ОПИСЫВАЮЩАЯ в докстринге, что поднимает пушер, пути CLI
        не поднимает — и ПРОЗА не имеет права гасить находку.

        Сцена поймана мутацией: исключение докстрингов несущее ИМЕННО здесь.
        У наименования двери (`_named_targets`) строка-литерал обязана быть
        АРГУМЕНТОМ ЗОВА, и докстринг отсеивается этим требованием сам; у
        детектора третьего рода такого требования НЕТ по построению — он
        нарочно грубый, — поэтому единственное, что стои́т между прозой и
        ложным «НЕ ИЗМЕРЕНО», это отсев докстринга.
        """
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry="""
                def _probe_talks(arg):
                    \"\"\"Проба однажды поднимет push_to_github.py целиком.\"\"\"
                    return "satisfied", ""

                PROBES = {"talks": _probe_talks}
            """)
            result, code = _run(tmp)
        self.assertEqual(CENSUS.UNPROBED, _state(result, "enforce_delivery_alpha"),
                         "докстринг, УПОМИНАЮЩИЙ пушер, зачтён за исполнение "
                         "пути CLI — проза погасила находку")
        self.assertEqual([], result["cli_wide"])
        self.assertEqual(CENSUS.EXIT_FINDINGS, code)

    def test_the_fork_is_printed_as_a_fork(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.DRIVER_PROBE)
            result, _ = _run(tmp)
        text = CENSUS.render(result)
        self.assertIn("ВИЛКА", text)
        self.assertIn("НЕ БОЛЬШЕ 2", text,
                      "вилка не названа числом — «0…N» и есть весь ответ")


class UnregisteredProbeIsNotCoverage(unittest.TestCase):
    """Функция пробы есть, в реестре её нет ⇒ шаг 0-офис её не читает."""

    REG = '''
        def _probe_alpha(arg):
            mod = None
            mod.enforce_delivery_alpha([])
            return "satisfied", ""

        def _probe_registered(arg):
            return "satisfied", ""

        PROBES = {"registered": _probe_registered}
    '''

    def test_an_unregistered_probe_does_not_cover_its_door(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.REG)
            result, code = _run(tmp)
        self.assertEqual(CENSUS.UNPROBED, _state(result, "enforce_delivery_alpha"),
                         "незарегистрированная проба зачтена покрытием — "
                         "«написана» слилось с «читается»")
        self.assertEqual(CENSUS.EXIT_FINDINGS, code)

    def test_the_axis_names_the_unregistered_reach(self):
        """Молчание о ней было бы потерей находки: починка стои́т одну строку
        реестра, но узнать о ней надо."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.REG)
            result, _ = _run(tmp)
        rows = {(r["door"], r["function"]) for r in result["unregistered_reach"]}
        self.assertIn(("enforce_delivery_alpha", "_probe_alpha"), rows)
        self.assertIn("в реестре её НЕТ", CENSUS.render(result))

    def test_registering_the_same_function_turns_it_into_coverage(self):
        """ОБРАТНАЯ половина — различает РЕЕСТР, а не имя функции."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.REG.replace(
                'PROBES = {"registered": _probe_registered}',
                'PROBES = {"registered": _probe_registered, "alpha": _probe_alpha}'))
            result, _ = _run(tmp)
        self.assertEqual(CENSUS.NAMED, _state(result, "enforce_delivery_alpha"))
        self.assertEqual([], result["unregistered_reach"])


class SurfaceIsMeasuredNotAssumed(unittest.TestCase):

    def test_a_family_name_unreachable_from_main_is_not_a_finding(self):
        """Измеренный пустой набор зовущих — не находка (порядок
        `push_door_census`: «дверь без запускающего — не находка»)."""
        cli = """
            def enforce_delivery_orphan(files):
                raise SystemExit(5)

            def main():
                pass
        """
        with _tmp() as tmp:
            _scene(tmp, cli=cli, registry='PROBES = {}')
            result, code = _run(tmp)
        self.assertEqual([], result["subject"])
        self.assertEqual([{"door": "enforce_delivery_orphan",
                           "cli": "push_to_github.py"}],
                         result["surface"]["declared_no_caller"])
        self.assertEqual(CENSUS.EXIT_UNMEASURED, code,
                         "ни одной двери от main() ⇒ вердикта о классе нет")

    def test_a_cli_without_main_is_unmeasured_with_a_named_reason(self):
        cli = """
            def enforce_delivery_alpha(files):
                raise SystemExit(5)
        """
        with _tmp() as tmp:
            _scene(tmp, cli=cli, registry='PROBES = {}')
            result, code = _run(tmp)
        self.assertEqual(CENSUS.EXIT_UNMEASURED, code)
        reasons = " ".join(i["reason"] for i in result["unmeasured"])
        self.assertIn("main()", reasons)
        self.assertEqual([], result["subject"], "предмет выдуман без пути доставки")

    def test_an_absent_cli_is_unmeasured_not_empty(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='PROBES = {}')
            result, code = _run(tmp, clis=("not_here.py",))
        self.assertEqual(CENSUS.EXIT_UNMEASURED, code)
        self.assertIn("нет в дереве",
                      " ".join(i["reason"] for i in result["unmeasured"]))

    def test_unparsable_cli_is_unmeasured_with_the_line(self):
        with _tmp() as tmp:
            _scene(tmp, cli="def main(:\n    pass\n", registry='PROBES = {}')
            result, code = _run(tmp)
        self.assertEqual(CENSUS.EXIT_UNMEASURED, code)
        self.assertIn("не разбирается",
                      " ".join(i["reason"] for i in result["unmeasured"]))

    def test_reexport_is_named_separately_from_absence(self):
        """Батч ввозит двери присваиванием: «семьи 0» ≠ «дверей нет»
        (ловушка «ПЕРЕ-ЭКСПОРТ ≠ ВЫЗОВ», `push_door_census`)."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='PROBES = {}')
            (tmp / "batch.py").write_text(textwrap.dedent("""
                import importlib.util
                _root = None
                enforce_delivery_alpha = _root.enforce_delivery_alpha

                def main():
                    enforce_delivery_alpha([])
            """), encoding="utf-8")
            result, _ = _run(tmp, clis=("push_to_github.py", "batch.py"))
        batch = next(c for c in result["surface"]["per_cli"] if c["cli"] == "batch.py")
        self.assertEqual(["enforce_delivery_alpha"], batch["reexported"])
        self.assertEqual(0, batch["family"])
        self.assertIn("ПЕРЕ-ЭКСПОРТОМ", CENSUS.render(result))


class HopBoundaryIsNamed(unittest.TestCase):
    """Делегирование прячет покрытие; граница ОБЪЯВЛЕНА входом `--hops`."""

    REG = '''
        def _probe_delegating(arg):
            return _helper()

        def _helper():
            mod = None
            mod.enforce_delivery_alpha([])
            return "satisfied", ""

        PROBES = {"delegating": _probe_delegating}
    '''

    def test_one_hop_through_a_helper_is_seen(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.REG)
            result, _ = _run(tmp, hops=1)
        self.assertEqual(CENSUS.NAMED, _state(result, "enforce_delivery_alpha"))
        alpha = next(e for e in result["per_door"]
                     if e["door"] == "enforce_delivery_alpha")
        self.assertIn(["_probe_delegating", "_helper"],
                      [r["hop_path"] for r in alpha["by"]],
                      "звено помощника не напечатано")

    def test_zero_hops_loses_it_and_the_boundary_is_printed(self):
        """Та же сцена при `--hops 0` покрытия НЕ видит — и прибор говорит об
        этом вслух, а не молчит."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=self.REG)
            result, _ = _run(tmp, hops=0)
        self.assertNotEqual(CENSUS.NAMED, _state(result, "enforce_delivery_alpha"))
        self.assertIn("граница ОХВАТА", CENSUS.render(result))


class ExitCodesAreDistinguishable(unittest.TestCase):
    """Три исхода — три РАЗНЫХ кода, и ноль требует ОБОИХ условий (инв. #17)."""

    def test_zero_requires_empty_subject_and_nothing_unmeasured(self):
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry='''
                def _probe_both(arg):
                    mod = None
                    mod.enforce_delivery_alpha([])
                    mod.enforce_delivery_beta([])
                    return "satisfied", ""

                PROBES = {"both": _probe_both}
            ''')
            result, code = _run(tmp)
        self.assertEqual(CENSUS.EXIT_EMPTY, code)
        self.assertEqual([], result["subject"])
        self.assertEqual([], result["cli_wide"])
        self.assertIn("ИЗМЕРЕННЫЙ ноль", CENSUS.render(result))

    def test_the_three_rods_partition_the_surface(self):
        """Сумма родов обязана равняться числу дверей: дверь, выпавшая из всех
        трёх, исчезла бы молча — это читается как «всё в порядке»."""
        with _tmp() as tmp:
            _scene(tmp, cli=BASE_CLI, registry=CliWideIsAThirdRod.DRIVER_PROBE)
            result, _ = _run(tmp)
        rods = [e["state"] for e in result["per_door"]]
        self.assertEqual(len(result["per_door"]), len(rods))
        self.assertEqual(set(rods) - {CENSUS.NAMED, CENSUS.CLI_WIDE, CENSUS.UNPROBED},
                         set())


class TheLiveTreeKeepsTheFoundDefectClosed(unittest.TestCase):
    """Два замера на ЖИВОМ дереве, оба — положительный контроль дефекта.

    Сформулированы в УСТОЙЧИВУЮ сторону: они не закрепляют сегодняшнее ЧИСЛО
    (его менять — работа следующих циклов), а запрещают вернуться РОДУ ошибки.
    """

    def setUp(self):
        self.result = CENSUS.census(
            ROOT, list(CENSUS.DEFAULT_CLIS), CENSUS.DEFAULT_REGISTRY,
            CENSUS.DEFAULT_DOOR_PREFIXES, 1)
        if self.result["registry_state"] == CENSUS.UNMEASURED:
            self.fail(f"живое дерево НЕ ИЗМЕРЕНО: {self.result['registry_reason']}")

    def test_the_door_called_by_a_named_door_is_not_the_subject(self):
        """`enforce_delivery_parses_under_declared_python` не называет НИ ОДНА
        проба; её зовёт `enforce_delivery_compiles` (ADR-1200, «зовётся ИЗ
        седьмой двери»). Прибор без графа зовов объявил бы её предметом."""
        self.assertEqual(
            CENSUS.NAMED,
            _state(self.result, "enforce_delivery_parses_under_declared_python"))

    def test_the_door_measured_through_a_whole_cli_run_is_not_the_subject(self):
        """`resolve_delivery_path` — дословно ложная находка первой редакции:
        её меряет `delivery_refuses_an_unnamed_tree`, поднимая `mod.main()`."""
        self.assertNotEqual(CENSUS.UNPROBED, _state(self.result, "resolve_delivery_path"))


# ─────────────────────────── утиль сцены ──────────────────────────────────────

import contextlib
import tempfile


@contextlib.contextmanager
def _tmp():
    with tempfile.TemporaryDirectory(prefix="c1413_door_probe_") as td:
        yield Path(td)


if __name__ == "__main__":
    unittest.main()
