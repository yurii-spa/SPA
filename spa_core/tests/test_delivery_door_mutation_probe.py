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

#: Двери оси КОДА ОТКАЗА (ADR-1251/1263): отказ рождается в их ЗОВАХ, поэтому
#: мутация идёт ПО ОДНОМУ исключению. Первые строки `def` повторяют якоря
#: прибора ПОБАЙТОВО — якорь берётся ИЗ прибора самой сценой (см.
#: `_per_exception_anchor`), чтобы расхождение не прошло молча.
STUB_CLI_PER_EXC = STUB_CLI + textwrap.dedent('''

    class AmbiguousDeliveryTree(Exception):
        pass


    class DeliveryBytesDrifted(Exception):
        pass


    def push_file(pat: str, local_path: str, message: str, repo: str, dry_run: bool = False,
                  branch: str = "main"):
        raise AmbiguousDeliveryTree("дверь отказала")


    def batch_push(pat: str, file_args: list, message: str, repo: str, branch: str,
                   dry_run: bool = False):
        raise DeliveryBytesDrifted("дверь отказала")
''')

STUB_CENSUS_CODE = textwrap.dedent('''
    from pathlib import Path
    DEFAULT_CLIS = ("push_to_github.py",)
    DEFAULT_REGISTRY = "spa_core/monitoring/card_acceptance.py"
    DEFAULT_NON_GATE_CODES = (0, 1, 2)
    CLI_WIDE = "cli_wide"
    FORK = __FORK__
    RUNNERS = __RUNNERS__
    EXCS = __EXCS__

    def census(repo_root, cli_names, registry_rel, non_gate_codes, hops):
        return {
            "cli_wide": list(FORK),
            "cli_raisers": list(RUNNERS),
            "gates": [{"gate": d, "excs": list(EXCS.get(d, [])),
                       "verdict": CLI_WIDE} for d in FORK],
        }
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

    def __init__(self, tmp: Path, *, fork, runners, verdicts, cli=STUB_CLI,
                 axis="name", excs=None):
        self.tool_root = tmp / "tool"
        self.repo_root = tmp / "victim"
        (self.tool_root / "scripts").mkdir(parents=True)
        self.repo_root.mkdir(parents=True)
        (self.repo_root / "push_to_github.py").write_text(cli)
        (self.tool_root / "scripts" / "delivery_door_probe_census.py").write_text(
            STUB_CENSUS.replace("__FORK__", repr(list(fork)))
                       .replace("__RUNNERS__", repr(list(runners))))
        # Перепись оси КОДА кладётся ВСЕГДА: сцена оси имени её не спрашивает,
        # а сцена оси кода без неё отвечала бы о ненайденном файле.
        (self.tool_root / "scripts" / "delivery_gate_exit_code_census.py").write_text(
            STUB_CENSUS_CODE.replace("__FORK__", repr(list(fork)))
                            .replace("__RUNNERS__", repr(list(runners)))
                            .replace("__EXCS__", repr(dict(excs or {}))))
        (self.tool_root / "scripts" / "delta_mutation_run.py").write_text(STUB_WINDOW)
        self.verdicts = verdicts          # (probe, phase) -> state
        self.axis = axis
        self.excs = dict(excs or {})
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
        # Поэкземплярная мутация (ADR-1263): байты берутся У ПРИБОРА, своей
        # копии обёртки у сцены нет — разойдись копия, сцена молча не узнавала
        # бы фазу и считала её базой, то есть мутация «ничего не изменила».
        for door in self.mod.PER_EXCEPTION:
            for exc in self.excs.get(door) or []:
                try:
                    _rel, _anchor, mutated = self.mod.per_exception_mutation(
                        door, exc)
                except self.mod.NotMeasured:
                    continue
                if mutated in src:
                    return f"{door}::{exc}"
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
        return self.mod.measure(self.repo_root, self.tool_root, axis=self.axis,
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


class PerExceptionAxis(unittest.TestCase):
    """ПО ОДНОМУ ИСКЛЮЧЕНИЮ НА ЗОВ (ADR-1263).

    Предмет — дверь, чей отказ рождается в её ЗОВАХ (`batch_push` коды
    4/6/11/12, `push_file` коды 11/12). До ADR-1263 такая дверь получала
    `no_spec` с названной причиной и держала ВЕРХ вилки ADR-1251 вечно: мерки у
    неё не было ВОВСЕ. Каждая проверка ниже — положительный контроль одной
    ошибки такой мерки.
    """

    DOOR = "push_file"
    E1 = "AmbiguousDeliveryTree"
    E2 = "DeliveryBytesDrifted"

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))

    def _scene(self, *, verdicts, excs=None, cli=None):
        return Scene(self.tmp, fork=[self.DOOR], runners=["p1", "p2"],
                     verdicts=verdicts, cli=cli or STUB_CLI_PER_EXC,
                     axis="code", excs=excs if excs is not None
                     else {self.DOOR: [self.E1, self.E2]})

    # ─── конъюнкция: дверь измерена ТОЛЬКО когда различены ВСЕ ────────────

    def test_every_declared_exception_distinguished_clears_the_door(self):
        """Обратная половина: различены ВСЕ ⇒ дверь из вилки уходит."""
        sc = self._scene(verdicts={
            ("p1", f"{self.DOOR}::{self.E1}"): "not_satisfied",
            ("p2", f"{self.DOOR}::{self.E2}"): "not_satisfied"})
        res = sc.measure()
        self.assertEqual(res["subject"], [])
        self.assertEqual(res["per_exception_subject"], {})
        self.assertEqual((res["subject_low"], res["subject_high"]), (0, 0))
        self.assertEqual(
            {e: r["state"] for e, r in res["per_exception"][self.DOOR].items()},
            {self.E1: "distinguished", self.E2: "distinguished"})

    def test_the_report_prints_a_distinguished_per_exception_door(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ на аварию цикла #1433.

        `measure()` различение считал ВЕРНО, а `render()` падал `KeyError` —
        и падал РОВНО в миг первого успеха поэкземплярной оси: ключ в
        `distinguished` у неё СОСТАВНОЙ (`дверь::исключение`), а печать искала
        его в книге ДВЕРЕЙ. Пока ни одно исключение различено не было,
        составных ключей не возникало вовсе, поэтому мера, написанная вилку
        СХЛОПЫВАТЬ, не умела напечатать схлопывание — и ни один тест этого не
        видел, потому что ни один не звал `render()` на различённой двери.
        """
        sc = self._scene(verdicts={
            ("p1", f"{self.DOOR}::{self.E1}"): "not_satisfied",
            ("p2", f"{self.DOOR}::{self.E2}"): "not_satisfied"})
        res = sc.measure()
        text = sc.mod.render(res)                     # не имеет права падать
        self.assertIn(f"РАЗЛИЧАЮТ {self.DOOR}::{self.E1}", text)
        self.assertIn(f"РАЗЛИЧАЮТ {self.DOOR}::{self.E2}", text)
        # Вердикт мутанта НАПЕЧАТАН, а не подменён прочерком: без него строка
        # «различают» не перемеряется.
        self.assertIn("база satisfied → мутант not_satisfied", text)

    def test_a_verdict_absent_from_both_books_is_named_not_raised(self):
        """Третий исход печати НАЗВАН (инв. #17), а не `KeyError`.

        Состояния нет ни в книге дверей, ни в книге исключений — читатель
        обязан отличить «вердикт такой» от «вердикта не нашли», и пустая
        строка слилась бы с первым.
        """
        sc = self._scene(verdicts={})
        res = sc.measure()
        why = sc.mod.mutant_state(res, f"{self.DOOR}::{self.E1}", "НЕТ-ТАКОЙ-ПРОБЫ")
        self.assertIn("НЕ ИЗМЕРЕНО", why)
        self.assertIn("НЕТ-ТАКОЙ-ПРОБЫ", why)

    def test_one_distinguished_exception_does_not_measure_the_whole_door(self):
        """ПРЕДМЕТ ADR-1263 целиком: одна замеченная поломка из двух — НЕ «дверь измерена».

        Дверь-уровневая мутация (одна на дверь) здесь ответила бы «различена»:
        проба `p1` вердикт сменила. А исход ВТОРОГО кода не меряет никто, и
        именно он назван.
        """
        sc = self._scene(verdicts={
            ("p1", f"{self.DOOR}::{self.E1}"): "not_satisfied"})
        res = sc.measure()
        self.assertEqual(res["subject"], [self.DOOR])
        self.assertEqual(res["per_exception_subject"], {self.DOOR: [self.E2]})
        self.assertEqual((res["subject_low"], res["subject_high"]), (1, 1))
        self.assertEqual(res["per_exception"][self.DOOR][self.E1]["state"],
                         "distinguished")
        self.assertIn(f"{self.DOOR}::{self.E1}", res["distinguished"])

    def test_no_exception_distinguished_names_every_one_of_them(self):
        sc = self._scene(verdicts={})
        res = sc.measure()
        self.assertEqual(res["subject"], [self.DOOR])
        self.assertEqual(res["per_exception_subject"],
                         {self.DOOR: [self.E1, self.E2]})

    # ─── третий исход не схлопывается ни в предмет, ни в «различено» ──────

    def test_a_census_naming_zero_exceptions_is_unmeasured_not_a_subject(self):
        """Перепись исключений не назвала ⇒ НЕ ИЗМЕРЕНО, верх вилки держится.

        Схлопни это в предмет — и прибор объявлял бы находку там, где мерить
        было нечем; схлопни в «различено» — и дверь уходила бы из вилки молча.
        """
        sc = self._scene(verdicts={}, excs={self.DOOR: []})
        res = sc.measure()
        self.assertEqual(res["subject"], [])
        self.assertIn(self.DOOR, res["per_exception_unmeasured"])
        self.assertEqual((res["subject_low"], res["subject_high"]), (0, 1))
        self.assertEqual(
            res["per_exception"][self.DOOR]["<перечень исключений>"]["state"],
            "no_exceptions")

    def test_an_exception_name_not_bound_in_the_module_is_unmeasured(self):
        """`except <Имя>`, которого в модуле нет, даёт NameError, а не проглатывание.

        Замер (`.claude/rules/deployment.md`, урок цикла #1218): обработчик,
        ловящий невведённое имя, превращает отказ в `NameError` — то есть
        мутация ломала бы дверь СОВСЕМ ИНАЧЕ, чем обещала. Поэтому это ТРЕТИЙ
        исход, а не «не различает».
        """
        sc = self._scene(verdicts={}, excs={self.DOOR: ["ТакогоИмениНет"]})
        res = sc.measure()
        row = res["per_exception"][self.DOOR]["ТакогоИмениНет"]
        self.assertEqual(row["state"], "unresolved_exception")
        self.assertIn("NameError", row["why"])
        self.assertEqual(res["subject"], [])
        self.assertEqual((res["subject_low"], res["subject_high"]), (0, 1))

    def test_a_non_unique_door_anchor_is_not_applied_and_not_a_subject(self):
        """Якорь двери встречен дважды ⇒ НЕ ПРИМЕНЕНА, а не «не различает»."""
        anchor = load_probe().PER_EXCEPTION[self.DOOR]["anchor"]
        sys.modules.pop("ddmp_under_test", None)
        cli = STUB_CLI_PER_EXC + "\n# " + anchor + "\n"
        sc = self._scene(verdicts={}, cli=cli)
        self.assertEqual(cli.count(anchor), 2)
        res = sc.measure()
        states = {e: r["state"]
                  for e, r in res["per_exception"][self.DOOR].items()}
        self.assertEqual(set(states.values()), {"not_applied"})
        self.assertEqual(res["subject"], [])
        self.assertEqual((res["subject_low"], res["subject_high"]), (0, 1))

    def test_a_blind_probe_does_not_vote_on_a_per_exception_mutation(self):
        """Слепая проба различителем не становится и ЗДЕСЬ.

        Канарейка меряет прозрачность дерева ОДИН раз на прогон, а голоса
        считаются у КАЖДОЙ мутации. Считай голоса всех проб — и дверь уходила
        бы из вилки по вердикту пробы, которая мутируемое дерево не читает.
        """
        sc = Scene(self.tmp, fork=[self.DOOR], runners=["p_blind", "p_sees"],
                   verdicts={("p_blind", "*"): "satisfied",
                             ("p_blind", "canary"): "satisfied",
                             ("p_blind", f"{self.DOOR}::{self.E1}"): "not_satisfied",
                             ("p_blind", f"{self.DOOR}::{self.E2}"): "not_satisfied"},
                   cli=STUB_CLI_PER_EXC, axis="code",
                   excs={self.DOOR: [self.E1, self.E2]})
        res = sc.measure()
        self.assertEqual(res["blind_to_named_tree"], ["p_blind"])
        self.assertEqual(res["subject"], [self.DOOR])
        self.assertEqual(res["per_exception_subject"],
                         {self.DOOR: [self.E1, self.E2]})

    # ─── ключ меры есть свойство ПРЕДМЕТА, а не копия прибора ────────────

    def test_the_exception_list_is_honoured_as_the_census_names_it(self):
        """Перечень исключений приходит ИЗ ПЕРЕПИСИ — и прибор мерит ИМЕННО его.

        Сцена называет ОДНО исключение вместо двух; прибор обязан смерить одно
        и не выдумать второе из своей копии.
        """
        sc = self._scene(verdicts={}, excs={self.DOOR: [self.E2]})
        res = sc.measure()
        self.assertEqual(list(res["per_exception"][self.DOOR]), [self.E2])
        self.assertEqual(res["per_exception_subject"], {self.DOOR: [self.E2]})

    def test_the_spec_carries_no_copy_of_the_exception_names(self):
        """Своей копии перечня исключений в спецификации нет ни одной.

        Мерится AST литерала `PER_EXCEPTION`: впиши имена исключений здесь — и
        прибор объявил бы дверь измеренной, перемерив лишь те пути, что сам
        себе выписал (ключ меры обязан быть свойством ПРЕДМЕТА).
        """
        import ast as _ast
        tree = _ast.parse(PROBE_PATH.read_text())
        node = next(n for n in tree.body
                    if isinstance(n, (_ast.Assign, _ast.AnnAssign))
                    and "PER_EXCEPTION" in _ast.unparse(
                        n.targets[0] if isinstance(n, _ast.Assign) else n.target))
        literal = _ast.unparse(node.value)
        for forbidden in ("AmbiguousDeliveryTree", "DivergenceRefused",
                          "DeliveryUnverified", "DeliveryBytesDrifted"):
            self.assertNotIn(forbidden, literal,
                             "перечень исключений перепечатан в спецификацию — "
                             "это вторая копия ключа меры")

    def test_builtin_names_count_as_bound(self):
        """Встроенное имя связано. Первая редакция такой мерки у соседа назвала
        `Exception` и `RuntimeError` пропавшими — дефект был У МЕРКИ."""
        mod = load_probe()
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))
        bound = mod._module_level_bindings("X = 1\n")
        for name in ("Exception", "RuntimeError", "KeyError"):
            self.assertIn(name, bound)
        self.assertIn("X", bound)
        self.assertNotIn("ТакогоИмениНет", bound)

    def test_unparseable_bytes_refuse_instead_of_calling_every_name_unbound(self):
        """Файл не разобрался ⇒ ОТКАЗ, а не «ни одно имя не связано».

        Пустое множество превратило бы каждое исключение в `unresolved`, то
        есть «не измерено» выдало бы себя за ответ о модуле.
        """
        mod = load_probe()
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))
        with self.assertRaises(mod.NotMeasured) as caught:
            mod._module_level_bindings("def (:\n")
        self.assertIn("НЕ ИЗМЕРЕНА", str(caught.exception))

    # ─── мутация ДЕЛАЕТ то, что обещает ──────────────────────────────────

    def test_the_wrapper_swallows_only_the_named_exception(self):
        """Байты мутации ИСПОЛНЯЮТСЯ: проглатывается РОВНО названное исключение.

        Без этого «по одному исключению» было бы обещанием в докстринге:
        обёртка, ловящая `Exception`, прошла бы все сцены на заглушках и
        измеряла бы ВСЕ коды одной мутацией.
        """
        mod = load_probe()
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))
        rel, anchor, mutated = mod.per_exception_mutation(self.DOOR, self.E1)
        self.assertEqual(rel, mod.CLI_REL)
        src = STUB_CLI_PER_EXC
        self.assertEqual(src.count(anchor), 1)
        ns: dict = {"Path": Path}
        exec(compile(src.replace(anchor, mutated), "<мутант>", "exec"), ns)
        # проглоченное исключение ⇒ дверь отвечает «чисто»
        got = ns["push_file"]("pat", "f", "m", "repo")
        self.assertEqual(got.get("ok"), True)
        # СОСЕДНЕЕ исключение той же двери ⇒ дверь продолжает отказывать
        _rel2, anchor2, mutated2 = mod.per_exception_mutation(self.DOOR, self.E2)
        ns2: dict = {"Path": Path}
        exec(compile(src.replace(anchor2, mutated2), "<мутант2>", "exec"), ns2)
        with self.assertRaises(ns2["AmbiguousDeliveryTree"]):
            ns2["push_file"]("pat", "f", "m", "repo")

    def test_the_bytes_are_restored_after_a_per_exception_sweep(self):
        sc = self._scene(verdicts={})
        before = (sc.repo_root / "push_to_github.py").read_bytes()
        sc.measure()
        self.assertEqual((sc.repo_root / "push_to_github.py").read_bytes(),
                         before)

    # ─── контракт переписи оси КОДА (переименуй — покраснеет здесь) ───────

    def test_the_real_code_census_still_offers_the_excs_contract(self):
        """Перечень исключений читается ключом `excs` строки `gates`.

        Переименуй его выше по течению — и прибор молча мерил бы дверь с
        пустым перечнем, то есть докладывал бы «НЕ ИЗМЕРЕНО» о верной
        проводке.
        """
        import ast as _ast
        src_census = (REPO / "scripts" /
                      "delivery_gate_exit_code_census.py").read_text()
        tree = _ast.parse(src_census)
        keys = {c.value for n in _ast.walk(tree)
                if isinstance(n, _ast.Dict)
                for c in n.keys
                if isinstance(c, _ast.Constant) and isinstance(c.value, str)}
        self.assertIn("excs", keys)
        self.assertIn("gates", keys)
        fn = next(n for n in _ast.walk(tree)
                  if isinstance(n, _ast.FunctionDef) and n.name == "census")
        args = [a.arg for a in fn.args.args]
        # Прибор зовёт перепись ПЯТЬЮ позиционными: контракт — именно эти пять
        # в этом порядке. Параметры СВЕРХ них допустимы, но обязаны иметь
        # умолчание, иначе зов прибора упал бы `TypeError`, а он читался бы
        # как «перепись не отдала вилку».
        self.assertEqual(args[:5], ["repo_root", "cli_names", "registry_rel",
                                    "non_gate_codes", "hops"])
        self.assertGreaterEqual(len(fn.args.defaults), len(args) - 5,
                                "у параметра сверх пяти нет умолчания — зов "
                                "прибора упал бы TypeError")

    def test_the_doors_of_the_spec_are_still_functions_of_the_real_cli(self):
        """Дверь спецификации обязана СУЩЕСТВОВАТЬ в настоящем пушере.

        Переименуй `batch_push` — и прибор отвечал бы «якорь не уникален: 0
        раз», то есть НЕ ИЗМЕРЕНО вместо замера.
        """
        import ast as _ast
        mod = load_probe()
        self.addCleanup(lambda: sys.modules.pop("ddmp_under_test", None))
        real = (REPO / mod.CLI_REL).read_text()
        tree = _ast.parse(real)
        funcs = {n.name for n in tree.body if isinstance(n, _ast.FunctionDef)}
        for door, spec in mod.PER_EXCEPTION.items():
            self.assertIn(door, funcs, f"двери {door} в пушере нет")
            self.assertEqual(real.count(spec["anchor"]), 1,
                             f"якорь двери {door} не уникален в пушере")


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
