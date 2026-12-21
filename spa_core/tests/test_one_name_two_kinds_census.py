# -*- coding: utf-8 -*-
"""Батарея переписи «одно имя — два рода в ОДНОМ документе» (ADR-1327).

Каждая проба здесь — ОСЬ вопроса, а не украшение, и у каждой оси есть ОБРАТНАЯ
половина: мерка, которая отвечает одно и то же всегда, зелена на любой сцене и
о мире не говорит ничего (урок «обратная половина, НИЧЕГО не увидевшая,
половиной не является»).

**Времени здесь нет ни одного литерала, и это приём №2 правила
`.claude/rules/deployment.md`** («относительные отметки»): и отметка документа, и
якорь `--now` считаются от настоящих часов через `_freshness.ts`, причём РАЗНИЦА
между ними фиксирована сценой. Поэтому календарь на вердикт не влияет, а пометки
о замороженной дате у файла нет — она была бы претензией без предмета.

Считаются они **в момент сцены, а не на импорте** (урок ADR-348: якорь, снятый
на импорте, краснеет от ДЛИТЕЛЬНОСТИ прогона, а не от кода). Запас до порога —
пять часов против десяти, то есть прогон должен был бы длиться часы, чтобы
сдвинуть вердикт.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

import importlib.util  # noqa: E402

from spa_core.tests._freshness import ts  # noqa: E402

_CENSUS_PATH = _REPO / "scripts" / "one_name_two_kinds_census.py"


def _load_census():
    spec = importlib.util.spec_from_file_location("_onttk_census", _CENSUS_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


census = _load_census()

#: Какой якорь просит сцена. Строкой-ярлыком, а не готовой отметкой: отметка
#: СЧИТАЕТСЯ в момент сцены (ADR-348), и ярлык нужен, чтобы это было видно.
NEAR = "anchor-near"
FAR = "anchor-far"
#: Отметка документа: «снят 5 ч назад». Порог сцен — 10 ч, то есть запас пять часов.
_STAMP_AGE_H = 5.0
#: Насколько дальний якорь уходит ВПЕРЁД от «сейчас»: 430 ч при пороге 10.
_FAR_AHEAD_H = 430.0


def _anchor(which):
    """Якорь `--now` СЧИТАЕТСЯ в момент сцены, а не на импорте модуля."""
    if which is NEAR:
        return ts(hours_ago=0)
    if which is FAR:
        return ts(hours_ago=-_FAR_AHEAD_H)
    return which                      # сцена назвала якорь сама (в т. ч. мусором)


def _stamp():
    return ts(hours_ago=_STAMP_AGE_H)


def colliding():
    """Документ, у которого ОДНО имя несёт ДВА рода: шапка — словарь, строка — строка."""
    return {"generated_at": _stamp(), "door": {"name": "x"},
            "rows": [{"door": "closed"}]}


def agreeing():
    """Тот же вопрос, рода СОШЛИСЬ."""
    return {"generated_at": _stamp(), "door": "closed", "rows": [{"door": "open"}]}


def nothing_shared():
    """Имён шапки в строках нет вовсе — судить нечего."""
    return {"generated_at": _stamp(), "door": {"name": "x"}, "rows": [{"other": 1}]}


class _Scene:
    """Одноразовая сцена: свой манифест и свой каталог документов."""

    def __init__(self, tmp: Path):
        self.root = tmp
        self.data = tmp / "data"
        self.data.mkdir(parents=True, exist_ok=True)
        self.manifest = tmp / "manifest.json"
        self.entries: list = []

    def artifact(self, name, doc, slo_hours=10, producer="com.spa.probe"):
        (self.data / name).write_text(json.dumps(doc, ensure_ascii=False),
                                      encoding="utf-8")
        self.entries.append({"path": f"data/{name}", "producer": producer,
                             "slo_hours": slo_hours, "status": "active"})
        return self

    def declare_only(self, name, slo_hours=10):
        """Объявлен, а документа нет — повод для «НЕ ИЗМЕРЕНО»."""
        self.entries.append({"path": f"data/{name}", "producer": "com.spa.probe",
                             "slo_hours": slo_hours, "status": "active"})
        return self

    def write(self, artifacts=None):
        payload = {"schema_version": 1,
                   "artifacts": self.entries if artifacts is None else artifacts}
        self.manifest.write_text(json.dumps(payload, ensure_ascii=False),
                                 encoding="utf-8")
        return self

    def argv(self, anchor=NEAR, extra=()):
        out = ["--repo-root", str(_REPO), "--manifest", str(self.manifest),
               "--data-dir", str(self.data), "--json", *extra]
        if anchor is not None:
            out += ["--now", _anchor(anchor)]
        return out


class _SceneCase(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.scene = _Scene(Path(self._tmp.name))

    def _measure(self, anchor=NEAR, extra=()):
        """Прогон через настоящий `main`, с перехватом печати."""
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = census.main(self.scene.argv(anchor=anchor, extra=extra))
        text = buf.getvalue()
        try:
            report = json.loads(text)
        except ValueError:
            report = None
        return code, report, text


class TheCensusFindsTheFormItWasWrittenFor(_SceneCase):
    """ПРЯМАЯ половина: перепись обязана НАХОДИТЬ, а не молчать всегда."""

    def test_a_colliding_fresh_document_is_the_subject_and_exits_one(self):
        self.scene.artifact("a.json", colliding(), slo_hours=10).write()
        code, report, _ = self._measure(anchor=NEAR)
        self.assertEqual(code, census.EXIT_SUBJECT)
        self.assertEqual(len(report["subjects"]), 1)
        self.assertEqual(report["subjects"][0]["age"], "fresh")
        self.assertIn("door", report["subjects"][0]["collisions"])

    def test_a_document_whose_kinds_agree_is_NOT_a_subject(self):
        """Обратная половина: иначе перепись красила бы каждое общее имя."""
        self.scene.artifact("a.json", agreeing()).write()
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_CLEAN)
        self.assertEqual(report["subjects"], [])
        self.assertEqual(len(report["agree"]), 1)

    def test_nothing_to_judge_is_DISTINCT_from_agreement(self):
        """Склей их — и «имён не сравнивали» читалось бы как «рода сошлись»."""
        self.scene.artifact("a.json", nothing_shared()).write()
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_CLEAN)
        self.assertEqual(report["agree"], [])
        self.assertEqual(len(report["nothing"]), 1)


class TheAgeAxisDoesNotCollapseIntoTheSubject(_SceneCase):
    """Байты на диске и код производителя — ДВА РАЗНЫХ утверждения.

    Живой `data/slo_keepability.json` снят 29.10 и несёт форму ДО починки
    ADR-1326, а код того же производителя уже пишет `*_tally`. Перепись без
    этой оси доложила бы о ПОЧИНЕННОМ производителе как о предмете — ошибка в
    ОПАСНУЮ сторону.
    """

    def test_a_stale_document_is_named_stale_and_NOT_fresh(self):
        self.scene.artifact("a.json", colliding(), slo_hours=10).write()
        code, report, _ = self._measure(anchor=FAR)
        self.assertEqual(code, census.EXIT_SUBJECT)
        self.assertEqual(report["subjects"][0]["age"], "stale")
        self.assertGreater(report["subjects"][0]["age_hours"], 10)

    def test_the_SAME_document_is_fresh_under_a_nearer_anchor(self):
        """Положительный контроль ПРОВОДКИ якоря (ADR-897): без него ось
        возраста могла бы отвечать «устарел» всегда, и проба выше была бы
        зелена у меры, не умеющей ничего другого."""
        self.scene.artifact("a.json", colliding(), slo_hours=10).write()
        _, near, _ = self._measure(anchor=NEAR)
        _, far, _ = self._measure(anchor=FAR)
        self.assertEqual(near["subjects"][0]["age"], "fresh")
        self.assertEqual(far["subjects"][0]["age"], "stale")

    def test_a_document_without_a_stamp_is_UNAGED_not_fresh(self):
        """Третий исход оси (инв. #17): отсутствие отметки родом возраста не
        является, и «не измерено» не выдаётся за «внутри срока»."""
        self.scene.artifact("a.json", {"door": {"n": 1}, "rows": [{"door": "x"}]}
                            ).write()
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_SUBJECT)
        rec = report["subjects"][0]
        self.assertEqual(rec["age"], "unaged")
        self.assertIsNone(rec["age_hours"])
        self.assertIn("generated_at", rec["age_why"])

    def test_an_unparsable_stamp_is_UNAGED_with_a_named_cause(self):
        doc = dict(colliding(), generated_at="позавчера")
        self.scene.artifact("a.json", doc).write()
        _, report, _ = self._measure()
        self.assertEqual(report["subjects"][0]["age"], "unaged")
        self.assertIn("не разобрана", report["subjects"][0]["age_why"])

    def test_a_declared_artifact_without_an_slo_is_UNAGED_not_fresh(self):
        """Срок объявляет КОНСТИТУЦИЯ. Нет срока — сравнивать возраст не с чем,
        и подставить сюда любое число значило бы выдумать порог."""
        self.scene.artifact("a.json", colliding(), slo_hours=None).write()
        _, report, _ = self._measure()
        rec = report["subjects"][0]
        self.assertEqual(rec["age"], "unaged")
        self.assertIsNotNone(rec["age_hours"])     # возраст СЧИТАН
        self.assertIn("slo_hours", rec["age_why"])  # а сравнить его не с чем

    def test_a_boolean_slo_is_not_mistaken_for_a_number(self):
        """`True` в Python есть `int`, и наивная проверка рода пустила бы его
        как срок «1 час» — порог, которого конституция не объявляла."""
        self.scene.artifact("a.json", colliding(), slo_hours=True).write()
        _, report, _ = self._measure()
        self.assertEqual(report["subjects"][0]["age"], "unaged")


class TheUnreadableIsNamedNotCountedAsClean(_SceneCase):
    """Исходы «не измерено» различимы поимённо (инв. #17)."""

    def test_a_declared_document_that_is_absent_is_unmeasured(self):
        self.scene.artifact("a.json", agreeing()).declare_only("ghost.json").write()
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_CLEAN)
        self.assertEqual(len(report["unmeasured"]), 1)
        self.assertIn("не прочитан", report["unmeasured"][0]["why"])

    def test_a_document_that_is_not_json_is_unmeasured_with_a_cause(self):
        self.scene.artifact("a.json", agreeing()).write()
        (self.scene.data / "b.json").write_text("{не json", encoding="utf-8")
        self.scene.entries.append({"path": "data/b.json", "producer": "p",
                                   "slo_hours": 5, "status": "active"})
        self.scene.write()
        _, report, _ = self._measure()
        self.assertEqual(len(report["unmeasured"]), 1)
        self.assertIn("не разобран", report["unmeasured"][0]["why"])

    def test_a_document_whose_top_level_is_a_list_is_unmeasured(self):
        """У списка шапки нет вовсе — спрашивать у него имена значило бы
        ответить о документе, которого прибор не видел."""
        self.scene.artifact("a.json", [{"door": "x"}]).write()
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_UNMEASURED)   # судили НОЛЬ
        self.assertIn("не словарь", report["unmeasured"][0]["why"])

    def test_the_fork_is_printed_and_unmeasured_is_not_zero(self):
        """«Вилка» — это и есть отказ выдать НЕ ИЗМЕРЕННОЕ за ноль."""
        import contextlib, io
        self.scene.artifact("a.json", agreeing()).declare_only("ghost.json").write()
        buf = io.StringIO()
        argv = [a for a in self.scene.argv() if a != "--json"]
        with contextlib.redirect_stdout(buf):
            census.main(argv)
        self.assertIn("ВИЛКА населения: 0 … 1", buf.getvalue())


class TheSurfaceIsAnInputAndItsAbsenceIsUnmeasured(_SceneCase):
    """Охват — ВХОД (урок ADR-1219), и нечитаемый охват есть третий исход."""

    def test_a_missing_manifest_is_unmeasured_not_clean(self):
        code, report, _ = self._measure()          # манифест не записан вовсе
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("манифест не прочитан", report["unmeasured_surface"])

    def test_a_manifest_without_the_declared_list_is_unmeasured(self):
        self.scene.manifest.write_text(json.dumps({"schema_version": 1}),
                                       encoding="utf-8")
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("artifacts", report["unmeasured_surface"])

    def test_a_manifest_whose_entries_carry_no_path_is_unmeasured(self):
        self.scene.write(artifacts=[{"producer": "p"}])
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("путём", report["unmeasured_surface"])

    def test_a_READABLE_manifest_is_NOT_unmeasured(self):
        """Обратная половина: иначе «НЕ ИЗМЕРЕНО» печаталось бы всегда."""
        self.scene.artifact("a.json", agreeing()).write()
        code, report, _ = self._measure()
        self.assertEqual(code, census.EXIT_CLEAN)
        self.assertIsNone(report["unmeasured_surface"])
        self.assertEqual(report["declared"], 1)
        self.assertEqual(report["judged"], 1)


class TheAnchorIsAnInputAndItsAbsenceIsRefused(_SceneCase):
    """Неразбираемый якорь — ОТКАЗ с причиной, а не возврат к стенным часам."""

    def test_an_unparsable_anchor_refuses(self):
        self.scene.artifact("a.json", agreeing()).write()
        code, _, text = self._measure(anchor="позавчера")
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("не разобран", text)

    def test_an_empty_anchor_refuses_too(self):
        """Пустая строка — не «сейчас», а не названное значение."""
        self.scene.artifact("a.json", agreeing()).write()
        code, _, text = self._measure(anchor="   ")
        self.assertEqual(code, census.EXIT_UNMEASURED)
        self.assertIn("пуст", text)

    def test_the_default_is_the_wall_clock_and_it_is_PRINTED(self):
        """Умолчание не запрещено — оно ОБЪЯВЛЕНО, и читатель видит, о чьём
        моменте ему ответили."""
        import contextlib, io
        self.scene.artifact("a.json", agreeing()).write()
        buf = io.StringIO()
        argv = [a for a in self.scene.argv(anchor=None) if a != "--json"]
        with contextlib.redirect_stdout(buf):
            census.main(argv)
        self.assertIn("УМОЛЧАНИЕ: стенные часы", buf.getvalue())


class TheDoorIsTheSameObjectNotACopy(unittest.TestCase):
    """Дверь вопроса ОДНА и берётся из дерева, НАЗВАННОГО `--repo-root`."""

    def _scene_tree(self, tmp, door_source):
        tree = Path(tmp) / "tree"
        (tree / "spa_core" / "tests").mkdir(parents=True)
        (tree / "spa_core" / "__init__.py").write_text("", encoding="utf-8")
        (tree / "spa_core" / "tests" / "__init__.py").write_text("", encoding="utf-8")
        if door_source is not None:
            (tree / "spa_core" / "tests" / "_one_name_two_kinds.py").write_text(
                door_source, encoding="utf-8")
        data = Path(tmp) / "data"
        data.mkdir()
        (data / "a.json").write_text(json.dumps(agreeing()), encoding="utf-8")
        manifest = Path(tmp) / "m.json"
        manifest.write_text(json.dumps({"artifacts": [
            {"path": "data/a.json", "producer": "p", "slo_hours": 10}]}),
            encoding="utf-8")
        return tree, data, manifest

    def _run(self, tree, data, manifest):
        return subprocess.run(
            [sys.executable, str(_CENSUS_PATH), "--repo-root", str(tree),
             "--manifest", str(manifest), "--data-dir", str(data),
             "--now", _anchor(NEAR), "--json"],
            capture_output=True, text=True, timeout=300)

    def test_the_door_comes_from_the_NAMED_tree_not_the_prober_s_own(self):
        """ADR-796. Сверка `is` внутри ОДНОГО процесса была бы ТАВТОЛОГИЕЙ: оба
        имени указывали бы на один импорт, и мутация «ввозить дверь из своего
        дерева» пережила бы её. Сцена подкладывает в названное дерево ДРУГУЮ
        дверь и спрашивает прибор ОТДЕЛЬНЫМ процессом: следует ли вердикт ЕЙ."""
        with tempfile.TemporaryDirectory() as tmp:
            # ADR-1328 расширил КОНТРАКТ двери на одно имя (`DEPTH_ONE_HOP`,
            # глубина перечня стала ВХОДОМ), поэтому подложная дверь обязана
            # нести его тоже: сцена изображает дверь ЦЕЛИКОМ, а не половину.
            # Утверждение пробы не тронуто ни одним байтом, а обратная половина
            # («двери нет вовсе») ниже по-прежнему доказывает отказ.
            tree, data, manifest = self._scene_tree(tmp, (
                "DEPTH_ONE_HOP = 1\n"
                "def one_name_two_kinds(doc, max_depth=DEPTH_ONE_HOP):\n"
                "    return {'collisions': {'ДВЕРЬ-ИЗ-НАЗВАННОГО-ДЕРЕВА':"
                " {'header': 'nested', 'rows': ['verdict']}},\n"
                "            'agree': {}, 'unmeasured': {}, 'rows_seen': 1}\n"))
            out = self._run(tree, data, manifest)
        self.assertEqual(out.returncode, census.EXIT_SUBJECT, out.stderr[-400:])
        report = json.loads(out.stdout)
        self.assertIn("ДВЕРЬ-ИЗ-НАЗВАННОГО-ДЕРЕВА",
                      report["subjects"][0]["collisions"])

    def test_the_prober_REFUSES_when_the_named_tree_has_no_door(self):
        """Обратная половина: без неё проба выше была бы зелена у прибора,
        который двери в названном дереве ПРОСТО НЕ НАХОДИТ и молча берёт свою.
        «Двери нет» — третий исход с названной причиной, а не замер."""
        with tempfile.TemporaryDirectory() as tmp:
            tree, data, manifest = self._scene_tree(tmp, None)
            out = self._run(tree, data, manifest)
        self.assertEqual(out.returncode, census.EXIT_UNMEASURED, out.stdout[-300:])
        self.assertIn("дверь вопроса не ввезена", out.stderr)

    def test_the_census_has_no_copy_of_the_parsing(self):
        """Своя копия разбора у переписи означала бы, что она пускает через себя
        ровно те формы, из-за которых написана. Меряется AST, а не подстрокой:
        слово встречается в докстринге, где ОБЪЯСНЯЕТ меру."""
        tree = ast.parse(_CENSUS_PATH.read_text(encoding="utf-8"))
        owned = {"one_name_two_kinds", "kind_of", "row_lists", "scopes"}
        defined = {n.name for n in ast.walk(tree)
                   if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertEqual(defined & owned, set(),
                         f"перепись завела свою копию двери: {defined & owned}")

    def test_the_census_imports_the_door_from_the_single_module(self):
        tree = ast.parse(_CENSUS_PATH.read_text(encoding="utf-8"))
        froms = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertIn("spa_core.tests._one_name_two_kinds", froms)


class TheCensusOnlyReads(_SceneCase):
    """Прибор ничего не пишет — это ИЗМЕРЕНО, а не обещано прозой."""

    def test_no_byte_of_the_document_tree_changes(self):
        import hashlib
        self.scene.artifact("a.json", colliding()).artifact(
            "b.json", agreeing()).write()
        before = {p.name: hashlib.md5(p.read_bytes()).hexdigest()
                  for p in sorted(self.scene.data.iterdir())}
        self._measure()
        after = {p.name: hashlib.md5(p.read_bytes()).hexdigest()
                 for p in sorted(self.scene.data.iterdir())}
        self.assertEqual(before, after)
        self.assertEqual(sorted(before), ["a.json", "b.json"])


if __name__ == "__main__":
    unittest.main()
