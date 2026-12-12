"""Батарея прибора `scripts/delivery_door_mutation_probe.py` (ADR-1246).

Каждая проверка — положительный контроль НАСТОЯЩЕЙ ошибки замера, а не
украшение (`.claude/rules/deployment.md` § «Проверка сторожа сторожей»).
Две из них воспроизводят дефекты ПЕРВОЙ редакции этого прибора, найденные
живыми прогонами цикла #1414:

* `repo_root` передавался КАЖДОЙ пробе, а объявляют его не все: четыре пробы из
  одиннадцати падали `TypeError` в ОБЕИХ сценах, то есть не мерили НИЧЕГО, —
  и прибор докладывал это как «не различает». Из 11 проб мерили 7;
* «проба вердикта не сменила» выдавалось за ответ о ПРОБЕ без доказательства,
  что проба вообще читает мутируемое дерево.

Сцены ГЕРМЕТИЧНЫ: и перепись, и окно, и сами пробы подменяются заглушками.
Предмет батареи — ПРОВОДКА прибора, и живой набор проб (минуты на прогон) о
проводке не отвечает. Отдельно сверяется, что КОНТРАКТ настоящих приборов,
на который проводка опирается, ещё существует: переименуй его выше по течению —
и прибор тихо отвечал бы «вилки нет» вместо отказа.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBE_PATH = REPO / "scripts" / "delivery_door_mutation_probe.py"

# Якоря заглушечного CLI повторяют ФОРМУ настоящих: мутация прибора — это
# подстановка по уникальному якорю, и сцена без якоря мерила бы не то.
STUB_CLI = textwrap.dedent('''
    """Заглушка CLI доставки: якоря ТЕХ ЖЕ форм, что у настоящего."""
    _BOARD_ROW_GATE = {"called": False}
    _CENSUS_NAME_GATE = {"called": False}
    _CI_CLAIM_GATE = {"called": False}
    _REF_PROVENANCE_GATE = {"called": False}


    def enforce_delivery_board_row(file_args, allow=False):
        _BOARD_ROW_GATE["called"] = True
        return ["вердикт"]


    def enforce_delivery_census_names(file_args, allow=False):
        _CENSUS_NAME_GATE["called"] = True
        return ["вердикт"]


    def enforce_delivery_ci_claim_identity(file_args, allow=False):
        _CI_CLAIM_GATE["called"] = True
        return ["вердикт"]


    def enforce_delivery_ref_provenance(file_args, allow=False):
        _REF_PROVENANCE_GATE["called"] = True
        return ["вердикт"]


    def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,
                              cwd=None):
        trees = [("ПРОД-дерево", "/prod"), ("своё дерево", "/mine")]
        local = file_arg
        prod_path = Path(trees[0][1]) / local
        if len(trees) == 1:
            return prod_path
        return Path(trees[1][1]) / local
''')

STUB_CENSUS = textwrap.dedent('''
    from pathlib import Path
    DEFAULT_DOOR_PREFIXES = ("enforce_delivery_", "pin_delivery_", "resolve_delivery_")
    DEFAULT_CLIS = ("push_to_github.py",)
    DEFAULT_REGISTRY = "spa_core/monitoring/card_acceptance.py"
    CLI_WIDE = "cli_wide"
    FORK = __FORK__
    RUNNERS = __RUNNERS__

    def census(repo_root, cli_names, registry_rel, prefixes, hops):
        return {
            "cli_wide": list(FORK),
            "per_door": [{"door": d, "state": CLI_WIDE,
                          "cli_runners": list(RUNNERS)} for d in FORK],
        }
''')

#: Заглушка окна пишет наблюдение НА ДИСК, а не в свои глобальные списки.
#: Прежняя редакция читалась через `sys.modules["delta_mutation_run"]`, то есть
#: через ТОЖДЕСТВО модуля, которое прибор оставлял на весь процесс — и соседняя
#: батарея получала ЧУЖУЮ заглушку (класс «СОСЕД ПО ПРОЦЕССУ»). Диск от порядка
#: файлов в прогоне не зависит, и наблюдение от этого только СИЛЬНЕЕ.
STUB_WINDOW = textwrap.dedent('''
    import json, os

    _SINK = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "window_calls.json")
    OPENED = []
    CLOSED = []


    def _flush():
        with open(_SINK, "w", encoding="utf-8") as fh:
            json.dump({"opened": OPENED, "closed": CLOSED}, fh)


    def _read():
        try:
            with open(_SINK, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {"opened": [], "closed": []}


    def open_window(repo_root, spec, targets, originals, *, label=None, tool=None):
        state = _read()
        OPENED[:] = state["opened"]
        CLOSED[:] = state["closed"]
        OPENED.append({"repo_root": repo_root, "tool": tool,
                       "title": spec.title,
                       "mutations": [m.name for m in spec.mutations],
                       "targets": dict(targets),
                       "originals_are_text": all(isinstance(v, str)
                                                 for v in originals.values())})
        _flush()
        return OPENED[-1]

    def close_window(repo_root):
        state = _read()
        OPENED[:] = state["opened"]
        CLOSED[:] = state["closed"]
        CLOSED.append(repo_root)
        _flush()
        return True
''')


def load_probe():
    spec = importlib.util.spec_from_file_location("ddmp_under_test", str(PROBE_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _canary_anchor() -> str:
    """Якорь канарейки — ИЗ прибора, своей копии у сцены нет.

    Перепечатай его здесь, и расхождение с прибором прошло бы молча: сцена
    строила бы файл, в котором якоря нет, а отказ читался бы как ответ о
    приборе.
    """
    mod = load_probe()
    sys.modules.pop("ddmp_under_test", None)
    return mod.CANARY[0]


CANARY_ANCHOR_FOR_SCENE = _canary_anchor()


class Scene:
    """Герметичная сцена: своё дерево-прибор, своё дерево-жертва, свои пробы."""

    def __init__(self, tmp: Path, *, fork, runners, verdicts, cli=STUB_CLI):
        self.tool_root = tmp / "tool"
        self.repo_root = tmp / "victim"
        (self.tool_root / "scripts").mkdir(parents=True)
        self.repo_root.mkdir(parents=True)
        (self.repo_root / "push_to_github.py").write_text(cli)
        (self.tool_root / "scripts" / "delivery_door_probe_census.py").write_text(
            STUB_CENSUS.replace("__FORK__", repr(list(fork)))
                       .replace("__RUNNERS__", repr(list(runners))))
        (self.tool_root / "scripts" / "delta_mutation_run.py").write_text(STUB_WINDOW)
        self.verdicts = verdicts          # (probe, phase) -> state
        self.calls = []
        self.mod = load_probe()
        self.mod.run_probe = self._run_probe

    def _phase(self) -> str:
        src = (self.repo_root / "push_to_github.py").read_text()
        try:
            import ast
            ast.parse(src)
        except SyntaxError:
            return "canary"
        for door, (rel, _old, new) in self.mod.MUTATIONS.items():
            if rel != self.mod.CLI_REL:
                # Дверь, живущая ВНЕ пушера: её мутация этой сцене не
                # видна по построению — сцена кладёт только пушер.
                continue
            if new in src:
                return door
        return "base"

    def _run_probe(self, name, tree, timeout):
        phase = self._phase()
        self.calls.append((name, phase))
        state = self.verdicts.get((name, phase))
        if state is None:
            state = self.verdicts.get((name, "*"), "satisfied")
            if phase == "canary":
                state = "RAISED:SyntaxError"
        return {"probe": name, "state": state, "why": f"сцена {phase}"}

    def measure(self):
        return self.mod.measure(self.repo_root, self.tool_root,
                                say=lambda *a, **k: None)


class MutationProbeWiring(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))

    # ─── предмет и его отсутствие различимы ───────────────────────────────

    def test_a_door_no_probe_distinguishes_is_the_subject(self):
        """Дверь, сломанную в fail-OPEN, никто не заметил ⇒ она ПРЕДМЕТ."""
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1", "p2"], verdicts={})
        res = sc.measure()
        self.assertEqual(res["subject"], ["enforce_delivery_board_row"])
        self.assertEqual((res["subject_low"], res["subject_high"]), (1, 1))

    def test_a_door_some_probe_reddens_on_is_not_the_subject(self):
        """Обратная половина: сменился вердикт ⇒ дверь РАЗЛИЧЕНА, не предмет."""
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1", "p2"],
                   verdicts={("p2", "enforce_delivery_board_row"): "not_satisfied"})
        res = sc.measure()
        self.assertEqual(res["subject"], [])
        self.assertEqual(res["distinguished"], {"enforce_delivery_board_row": ["p2"]})
        self.assertEqual((res["subject_low"], res["subject_high"]), (0, 0))

    # ─── БАЗА ПЕРВОЙ: красная и так проба находкой не является ────────────

    def test_a_probe_already_red_at_baseline_is_not_a_distinguisher(self):
        """Проба, красная на ЧИСТОМ дереве, мутацию не доказывает.

        Без базы «мутант not_satisfied» читалось бы как «различает», и предмет
        схлопнулся бы в ноль на пробе, которая вообще не смотрит на дверь.
        """
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1"],
                   verdicts={("p1", "base"): "not_satisfied",
                             ("p1", "enforce_delivery_board_row"): "not_satisfied",
                             ("p1", "canary"): "RAISED:SyntaxError"})
        res = sc.measure()
        self.assertEqual(res["base"]["p1"]["state"], "not_satisfied")
        self.assertEqual(res["subject"], ["enforce_delivery_board_row"])

    def test_the_baseline_sweep_runs_before_any_mutation(self):
        """Порядок сцен есть часть МЕРЫ: база снимается ПЕРВОЙ."""
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1"], verdicts={})
        sc.measure()
        phases = [p for _, p in sc.calls]
        self.assertEqual(phases[0], "base")
        self.assertLess(phases.index("canary"), phases.index("enforce_delivery_board_row"))

    # ─── КАНАРЕЙКА: слепая проба не голосует ──────────────────────────────

    def test_a_probe_blind_to_the_tree_does_not_get_a_vote(self):
        """Слепая проба «различать» не может, и её зелёный не считается.

        Сцена: `p_blind` не меняет вердикт даже на НЕРАЗБИРАЕМОМ CLI — значит
        читает другое дерево. Если бы её голос считался, дверь, различаемая
        ТОЛЬКО ею, уехала бы из предмета по ложному основанию.
        """
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p_blind", "p_sees"],
                   verdicts={("p_blind", "*"): "satisfied",
                             ("p_blind", "canary"): "satisfied",
                             ("p_blind", "enforce_delivery_board_row"): "not_satisfied"})
        res = sc.measure()
        self.assertEqual(res["blind_to_named_tree"], ["p_blind"])
        self.assertEqual(res["sees_named_tree"], ["p_sees"])
        self.assertEqual(res["subject"], ["enforce_delivery_board_row"])

    def test_all_probes_blind_refuses_instead_of_naming_a_subject(self):
        """Все слепы ⇒ НЕ ИЗМЕРЕНО, а НЕ «предмет равен числу дверей»."""
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1"], verdicts={("p1", "canary"): "satisfied"})
        with self.assertRaises(sc.mod.NotMeasured) as caught:
            sc.measure()
        self.assertIn("не читает дерево", str(caught.exception))

    def test_an_absent_canary_anchor_refuses_naming_the_ANCHOR(self):
        """Якоря канарейки в CLI нет ⇒ отказ про ЯКОРЬ, а не про разбор.

        Два отказа канарейки — РАЗНЫЕ утверждения, и подстрока «канарейк» по
        всему тексту ловит оба: мутация, снявшая проверку «разбор не сломался»,
        под такой меркой ВЫЖИВАЕТ (замер #1414, мутация M09), потому что
        ранний отказ про якорь переписывает сцену ниже. Проверять надо ПРИЧИНУ.
        """
        cli = STUB_CLI.replace(
            "def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,\n"
            "                          cwd=None):",
            "def resolve_delivery_path(file_arg):")
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1"], verdicts={}, cli=cli)
        with self.assertRaises(sc.mod.NotMeasured) as caught:
            sc.measure()
        why = str(caught.exception)
        self.assertIn("якорь канарейки", why)
        self.assertNotIn("не сломала разбор", why,
                         "отказ про ЯКОРЬ выдан за отказ про РАЗБОР — две "
                         "причины слиты, и мутация второй проверки выживает")

    def test_a_canary_that_leaves_the_cli_parseable_refuses_naming_the_PARSE(self):
        """Якорь ЕСТЬ, а подстановка разбор НЕ ломает ⇒ отказ про РАЗБОР.

        Сцена достижима: якорь стои́т внутри строкового литерала, поэтому
        подстановка попадает в строку и файл продолжает разбираться. Это и есть
        обратная половина теста выше — без неё проверка «канарейка обязана
        сломать разбор» не измеряется НИЧЕМ.
        """
        cli = ("DOC = \"\"\"\n"
               + CANARY_ANCHOR_FOR_SCENE + "\n\"\"\"\n"
               + STUB_CLI.replace(
                   "def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,\n"
                   "                          cwd=None):",
                   "def resolve_delivery_path(file_arg):"))
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1"], verdicts={}, cli=cli)
        # предпосылка сцены ИЗМЕРЯЕТСЯ: якорь ровно один и он внутри строки
        self.assertEqual(cli.count(CANARY_ANCHOR_FOR_SCENE), 1)
        with self.assertRaises(sc.mod.NotMeasured) as caught:
            sc.measure()
        why = str(caught.exception)
        self.assertIn("не сломала разбор", why)
        self.assertNotIn("якорь канарейки", why)

    # ─── третий исход не схлопывается в предмет ───────────────────────────

    def test_a_door_without_a_mutation_spec_stays_in_the_fork(self):
        """«Мутации не написано» ≠ «мутация ничего не изменила»."""
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row", "дверь_без_мутации"],
                   runners=["p1"], verdicts={})
        res = sc.measure()
        self.assertEqual(res["no_spec"], ["дверь_без_мутации"])
        self.assertNotIn("дверь_без_мутации", res["subject"])
        self.assertEqual((res["subject_low"], res["subject_high"]), (1, 2))

    def test_a_non_unique_anchor_is_not_applied_and_not_a_subject(self):
        """Якорь, встреченный дважды, даёт НЕ ПРИМЕНЕНА, а не «не различает»."""
        door = "enforce_delivery_board_row"
        dup = STUB_CLI + textwrap.dedent('''
            def another_caller_of_the_same_door():
                _BOARD_ROW_GATE["called"] = True
        ''')
        sc = Scene(self.tmp, fork=[door], runners=["p1"], verdicts={}, cli=dup)
        res = sc.measure()
        self.assertEqual(res["anchor_errors"], {door: 2})
        self.assertEqual(res["subject"], [])
        self.assertEqual((res["subject_low"], res["subject_high"]), (0, 1))

    def test_an_empty_fork_refuses_instead_of_reporting_an_empty_subject(self):
        """Вилки нет ⇒ НЕ ИЗМЕРЕНО: схлопывать нечего, и это не «чисто»."""
        sc = Scene(self.tmp, fork=[], runners=["p1"], verdicts={})
        with self.assertRaises(sc.mod.NotMeasured) as caught:
            sc.measure()
        self.assertIn("вилк", str(caught.exception).lower())

    def test_zero_runners_refuses_instead_of_naming_every_door_a_subject(self):
        """Ноль поднимающих проб ⇒ НЕ ИЗМЕРЕНО: молчание нуля не согласие."""
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"], runners=[],
                   verdicts={})
        with self.assertRaises(sc.mod.NotMeasured) as caught:
            sc.measure()
        self.assertIn("ни одной", str(caught.exception).lower())

    # ─── байты и окно ─────────────────────────────────────────────────────

    def test_the_bytes_are_restored_and_verified(self):
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1"], verdicts={})
        before = (sc.repo_root / "push_to_github.py").read_bytes()
        sc.measure()
        self.assertEqual((sc.repo_root / "push_to_github.py").read_bytes(), before)

    def test_the_window_is_opened_through_the_single_door_and_closed(self):
        """Окно объявляется ЕДИНСТВЕННОЙ дверью ADR-772, своей записи нет."""
        sc = Scene(self.tmp, fork=["enforce_delivery_board_row"],
                   runners=["p1"], verdicts={})
        sc.measure()
        # Наблюдение берётся С ДИСКА: тождество модуля заглушки на это не
        # влияет, поэтому ответ не зависит от того, какая батарея шла первой.
        import json as _json
        sink = sc.tool_root / "scripts" / "window_calls.json"
        self.assertTrue(sink.is_file(),
                        "заглушка окна не оставила наблюдения — НЕ ИЗМЕРЕНО, "
                        "а не «окно не объявлено»")
        opened = _json.loads(sink.read_text(encoding="utf-8"))["opened"]
        self.assertTrue(opened, "окно не объявлено НИ ОДНИМ зовом")
        self.assertEqual(opened[-1]["tool"],
                         "scripts/delivery_door_mutation_probe.py")
        self.assertTrue(opened[-1]["originals_are_text"],
                        "слепок окна отдан НЕ текстом — зов упал бы TypeError")

    # ─── контракт настоящих приборов (переименуй — покраснеет здесь) ──────

    def test_the_real_census_still_offers_the_contract_the_probe_relies_on(self):
        import ast as _ast
        src = (REPO / "scripts" / "delivery_door_probe_census.py").read_text()
        tree = _ast.parse(src)
        names = {n.name for n in _ast.walk(tree)
                 if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))}
        self.assertIn("census", names)
        fn = next(n for n in _ast.walk(tree)
                  if isinstance(n, _ast.FunctionDef) and n.name == "census")
        self.assertEqual([a.arg for a in fn.args.args],
                         ["repo_root", "cli_names", "registry_rel", "prefixes",
                          "hops"],
                         "подпись `census` сменилась — прибор отвечал бы "
                         "«вилки нет» вместо отказа")
        assigned = {t.id for n in _ast.walk(tree)
                    if isinstance(n, _ast.Assign) for t in n.targets
                    if isinstance(t, _ast.Name)}
        for const in ("DEFAULT_CLIS", "DEFAULT_REGISTRY", "DEFAULT_DOOR_PREFIXES",
                      "CLI_WIDE"):
            self.assertIn(const, assigned)

    def test_the_real_window_door_still_offers_open_and_close(self):
        import ast as _ast
        tree = _ast.parse((REPO / "scripts" / "delta_mutation_run.py").read_text())
        names = {n.name for n in _ast.walk(tree)
                 if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))}
        self.assertIn("open_window", names)
        self.assertIn("close_window", names)

    def test_the_probe_has_no_copy_of_the_census_logic(self):
        """Своей копии разбора дверей у прибора нет — она была бы вторым числом.

        Мерится AST: перечень дверей обязан приходить ЗОВОМ `census`, а не
        собираться на месте. Подстрокой этот вопрос не разрешим — слово
        `census` стоит и в докстринге, где меру ОБЪЯСНЯЮТ.
        """
        import ast as _ast
        tree = _ast.parse(PROBE_PATH.read_text())
        calls = {_ast.unparse(n.func) for n in _ast.walk(tree)
                 if isinstance(n, _ast.Call)}
        self.assertTrue(any(c.endswith("census") for c in calls),
                        "прибор не ЗОВЁТ перепись — значит, разбирает сам")
        self.assertNotIn("door_surface", calls,
                         "прибор разбирает двери сам — это вторая копия логики")


class RealProbeRunner(unittest.TestCase):
    """НАСТОЯЩИЙ `run_probe`, а не заглушка: предмет — передача `repo_root`.

    Дефект ПЕРВОЙ редакции прибора жил именно здесь, и батарея на заглушках его
    по построению не видит: заглушка `run_probe` подменяет ровно тот код,
    который ошибался. Поэтому сцена ниже поднимает настоящий зов на крошечном
    поддельном реестре с ДВУМЯ пробами — одна `repo_root` объявляет, другая НЕТ.
    Передай kwarg обеим, и вторая упадёт `TypeError` в ЛЮБОЙ сцене, то есть не
    измерит НИЧЕГО, а прибор доложит это как «не различает».
    """

    REGISTRY = "\n".join([
        "def _takes_root(arg, *, repo_root=None):",
        "    return 'satisfied', f'root={repo_root}'",
        "",
        "def _takes_nothing(arg):",
        "    return 'satisfied', 'без входа'",
        "",
        "PROBES = {'takes_root': _takes_root, 'takes_nothing': _takes_nothing}",
        "",
    ])

    BOOM = "\n".join([
        "def _boom(arg):",
        "    raise RuntimeError('сцена падения')",
        "",
        "PROBES = {'boom': _boom}",
        "",
    ])

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))
        pkg = self.tmp / "spa_core" / "monitoring"
        pkg.mkdir(parents=True)
        (self.tmp / "spa_core" / "__init__.py").write_text("")
        (pkg / "__init__.py").write_text("")
        self.registry = pkg / "card_acceptance.py"
        self.registry.write_text(self.REGISTRY)
        self.mod = load_probe()

    def test_repo_root_goes_only_to_the_probe_that_declared_it(self):
        taking = self.mod.run_probe("takes_root", self.tmp, 120)
        self.assertEqual(taking["state"], "satisfied",
                         f"проба С входом не измерила: {taking}")
        self.assertTrue(taking.get("took_repo_root"))
        self.assertIn(str(self.tmp), taking["why"],
                      "`repo_root` объявившей пробе НЕ передан — она мерила бы "
                      "дерево своего модуля вместо названного")

        plain = self.mod.run_probe("takes_nothing", self.tmp, 120)
        self.assertEqual(plain["state"], "satisfied",
                         f"пробе БЕЗ входа передан kwarg — она упала: {plain}")
        self.assertFalse(plain.get("took_repo_root"))

    def test_a_probe_missing_from_the_registry_is_named_absent(self):
        """«Имени нет в реестре» — свой исход, а не тихий зелёный."""
        gone = self.mod.run_probe("такой_пробы_нет", self.tmp, 120)
        self.assertEqual(gone["state"], "ABSENT")

    def test_a_probe_that_raises_is_reported_as_raised_not_as_satisfied(self):
        self.registry.write_text(self.BOOM)
        got = self.mod.run_probe("boom", self.tmp, 120)
        self.assertEqual(got["state"], "RAISED:RuntimeError")


class ExitCodes(unittest.TestCase):
    """Три исхода обязаны быть РАЗЛИЧИМЫ кодом возврата (инв. #17)."""

    def test_the_three_outcomes_have_three_different_codes(self):
        mod = load_probe()
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))
        self.assertEqual({mod.EXIT_EMPTY, mod.EXIT_FINDINGS, mod.EXIT_UNMEASURED},
                         {0, 1, 2})

    def test_mutating_the_tool_tree_refuses_without_the_declared_bypass(self):
        """Долгий прогон, правящий исходники НА МЕСТЕ, не живёт в дереве доставки."""
        mod = load_probe()
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))
        rc = mod.main(["--repo-root", str(REPO)])
        self.assertEqual(rc, mod.EXIT_UNMEASURED)


if __name__ == "__main__":
    unittest.main()
