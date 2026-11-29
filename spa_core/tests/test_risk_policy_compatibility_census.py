#!/usr/bin/env python3
"""Контроль прибора и пробы §50 «Сохранена совместимость с существующей Risk Policy».

Каждая сцена — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: проверка, никогда не видевшая настоящей
поломки, есть украшение (`.claude/rules/deployment.md`, § «Проверка сторожа
сторожей»). Поэтому контур проверяется в ОБЕ стороны: зелёный на целом и красный
на КАЖДОМ порванном звене — с НАЗВАННЫМ звеном (`.claude/rules/acceptance.md` п. 3).

Несущая сцена — НЕ «границы не двигались»
------------------------------------------------------------------------------
§48 прямо РАЗРЕШАЕТ сдвинуть границу, если движение объявлено. Мерка, краснеющая
на любом движении, судила бы ОТСУТСТВИЕ движения, а не дисциплину — и была бы
неверна в сторону находки. Поэтому у сцены «граница сдвинулась» есть ОБРАТНАЯ
половина: то же движение С proposal'ом §48 обязано дать ЗЕЛЁНЫЙ.

Каждая сцена требует СВОЮ причину и ЗАПРЕЩАЕТ чужую
------------------------------------------------------------------------------
Урок G1106 п. 3 / G1107 п. 3: к одному вердикту (особенно к «не измерено») ведут
НЕСКОЛЬКО дорог, поэтому проверять «сработала ли проба» недостаточно — сцена
обязана назвать, ПОЧЕМУ она сработала, и отвергнуть чужую причину. Иначе сцена
про канарейку зеленела бы от упавшего git, и наоборот.

Время и ветка — ВХОДЫ, а не окружение
------------------------------------------------------------------------------
День приказа передаётся параметром `given`, а не берётся у стенных часов; даты
коммитов сцены объявлены явно. Одноразовый репозиторий создаётся
`git init -b main` — без `-b` имя ветки взял бы `init.defaultBranch` ХОСТА
(Apple Git даёт `main`, git на `ubuntu-latest` — `master`), и сцена была бы
зелёной здесь и красной в CI (`.claude/rules/deployment.md`, § «GIT-ОКРУЖЕНИЕ»).

FROZEN-DATE-OK: injected-clock — день приказа и даты коммитов сцены передаются
ВХОДАМИ (`given=`, `GIT_AUTHOR_DATE`/`GIT_COMMITTER_DATE`), стенных часов не
читает ни одна сцена этого файла.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from spa_core.analytics import risk_policy_compatibility_census as rpc  # noqa: E402
from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE_NAME = "risk_policy_compatibility_is_preserved"

#: День приказа владельца — ВХОД сцен. Коммит «тогда» датируется раньше него,
#: коммит «сегодня» — позже, поэтому вердикт сцены не зависит от календаря.
GIVEN = "2026-08-22"
THEN_DATE = "2026-08-01T10:00:00+0000"
NOW_DATE = "2026-11-01T10:00:00+0000"

#: Границы «тогда». Числа выбраны ОТДЕЛЬНО от канона репозитория намеренно: сцена,
#: чей размер вычислен от проверяемой константы, тавтологична по построению.
THEN_BOUNDARIES = {"max_concentration_t1": 0.4, "min_tvl_usd": 5000000,
                   "min_cash_pct": 0.05}

PROPOSAL_BODY = "\n".join(f"{field}: — " for field in rpc.OWNER_PROPOSAL_FIELDS)


def _policy_source(boundaries: dict, *, version: str = "v1.0",
                   changelog: str = "") -> str:
    """Исходник канона для сцены. Форма — та, которую читает AST-читатель."""
    lines = ["from dataclasses import dataclass", "", "", "@dataclass",
             f"class {rpc.CONFIG_CLASS}:",
             f"    version: str = {version!r}",
             "    version_date: str = '2026-05-20'",
             f"    changelog: str = {changelog!r}"]
    for name, value in boundaries.items():
        lines.append(f"    {name}: float = {value!r}")
    return "\n".join(lines) + "\n"


def _git(repo: Path, *args: str, env_extra=None) -> None:
    env = dict(os.environ)
    env.setdefault("GIT_CONFIG_GLOBAL", str(repo / ".gitconfig-absent"))
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(("git", "-C", str(repo)) + args, capture_output=True,
                          text=True, env=env, check=False)
    if proc.returncode != 0:
        # Тест, не обеспечивший свою предпосылку, обязан сказать это ВСЛУХ, а не
        # судить о мире (`.claude/rules/deployment.md`). Берутся ОБА потока: git
        # печатает «nothing to commit» в stdout, и сцена с пустым stderr
        # выглядела бы беспричинной.
        raise AssertionError(
            f"сцена НЕ ОБЕСПЕЧИЛА свою предпосылку: git {' '.join(args)} вышел "
            f"{proc.returncode}: {(proc.stderr + proc.stdout).strip()[:300]}")


def build_scene(root: Path, *, then: dict, now: dict, version: str = "v1.0",
                changelog: str = "", proposal_names=(),
                alternative: bool = False) -> Path:
    """Одноразовый репозиторий сцены: два коммита канона и ссылка `origin/main`.

    Репозиторий НАСТОЯЩИЙ, а не подменённый читатель: ось «границы во времени»
    спрашивает git, и сцена, подсунувшая вместо него заглушку, проверяла бы
    заглушку.
    """
    (root / "spa_core" / "risk").mkdir(parents=True, exist_ok=True)
    (root / "spa_core" / "risk" / "__init__.py").write_text("", encoding="utf-8")
    (root / "spa_core" / "__init__.py").write_text("", encoding="utf-8")
    policy = root / rpc.POLICY_REL

    _git(root, "init", "-b", "main")
    _git(root, "config", "user.email", "scene@example.invalid")
    _git(root, "config", "user.name", "scene")

    policy.write_text(_policy_source(then), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "канон «тогда»",
         env_extra={"GIT_AUTHOR_DATE": THEN_DATE, "GIT_COMMITTER_DATE": THEN_DATE})

    policy.write_text(_policy_source(now, version=version, changelog=changelog),
                      encoding="utf-8")
    if proposal_names:
        decisions = root / "docs" / "decisions"
        decisions.mkdir(parents=True, exist_ok=True)
        (decisions / "ADR-scene-proposal.md").write_text(
            "# proposal §48\n\n" + PROPOSAL_BODY + "\n"
            + "\n".join(f"граница {name}" for name in proposal_names) + "\n",
            encoding="utf-8")
    if alternative:
        (root / "spa_core" / "alt_surface.py").write_text(
            "from spa_core.risk.policy import RiskConfig\n\n"
            "MY_OWN = RiskConfig(max_concentration_t1=0.95)\n", encoding="utf-8")
    _git(root, "add", "-A")
    # `--allow-empty`: у сцен, где канон НЕ двигался (точность с другой стороны,
    # усечённый клон, канарейка), второй коммит нечем наполнить — а предпосылка
    # сцены ровно в том, что вершин ДВЕ и даты у них разные.
    _git(root, "commit", "--allow-empty", "-m", "канон «сегодня»",
         env_extra={"GIT_AUTHOR_DATE": NOW_DATE, "GIT_COMMITTER_DATE": NOW_DATE})
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return root

# --------------------------------------------------------------------------


class WholeCircuitIsGreen(unittest.TestCase):
    """Зелёный на ЦЕЛОМ контуре — на живом дереве репозитория."""

    def test_the_real_tree_is_compatible_and_every_axis_answered(self):
        report = rpc.census(str(REPO_ROOT), given=GIVEN)
        self.assertEqual("compatible", report["verdict"], report)
        self.assertEqual(0, rpc.verdict_code(report))
        self.assertEqual([], report["unmeasured"],
                         "ось, оставшаяся НЕ ИЗМЕРЕННОЙ, делает «совместимо» "
                         "конъюнкцией с неизвестным членом")
        self.assertEqual(4, len(report["axes"]), "осей объявлено четыре")

    def test_the_canary_compares_the_reader_with_the_live_canon(self):
        canary = rpc.reader_canary(str(REPO_ROOT))
        self.assertEqual("ok", canary["state"])
        self.assertGreater(canary["fields"], 10,
                           "канарейка, сверившая горстку полей, зелена дёшево")


class ABoundaryThatMovedSilently(unittest.TestCase):
    """Несущая находка §48: граница сдвинулась и об этом никто не сказал."""

    def _run(self, root, **kw):
        now = dict(THEN_BOUNDARIES, max_concentration_t1=0.9)
        build_scene(Path(root), then=THEN_BOUNDARIES, now=now, **kw)
        # Канон сцены — ТОЛЬКО границы: канарейка сверяет то, что канон о себе
        # объявляет, а версию отдельно читает своя ось.
        return rpc.census(str(root), given=GIVEN, repos=[str(root)],
                          pick=lambda _cands: (Path(root), []), canonical=now)

    def test_silent_movement_is_the_finding_and_names_the_boundary(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            report = self._run(tmp)
        self.assertEqual("incompatible", report["verdict"], report)
        self.assertEqual(1, rpc.verdict_code(report))
        axis = next(a for a in report["axes"]
                    if a["axis"] == "объявление движения")
        self.assertEqual(["max_concentration_t1"], axis["silent"])
        self.assertIn("МОЛЧА", axis["reason"])
        # СВОЯ причина обязана быть названа, ЧУЖАЯ — отвергнута: иначе сцена
        # зеленела бы от упавшей канарейки или от альтернативной политики.
        self.assertNotIn("альтернативн", axis["reason"].lower())
        self.assertEqual("ok", report["canary"]["state"],
                         "находка обязана прийти ОТ ОСИ, а не от сломанного читателя")
        self.assertEqual(["объявление движения"], report["incompatible"])

    def test_the_moved_boundary_carries_both_numbers(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            report = self._run(tmp)
        history = next(a for a in report["axes"]
                       if a["axis"] == "границы во времени")
        self.assertEqual([{"boundary": "max_concentration_t1",
                           "then": 0.4, "now": 0.9}], history["moved"],
                         "движение без обоих чисел нечем перемерить")


class TheSameMovementDeclaredIsGreen(unittest.TestCase):
    """ОБРАТНАЯ половина: §48 разрешает сдвиг, если он объявлен.

    Без этой сцены мерка судила бы ОТСУТСТВИЕ движения, а не дисциплину, и была
    бы неверна в сторону находки — тот же класс, что первая редакция оси
    ADR-1137 (тело § вместо заголовка: 7 ложных из 10).
    """

    def _declared(self, root, *, proposal: bool, changelog: bool):
        now = dict(THEN_BOUNDARIES, max_concentration_t1=0.9)
        build_scene(Path(root), then=THEN_BOUNDARIES, now=now,
                    changelog=("ADR-scene: max_concentration_t1 0.4→0.9"
                               if changelog else ""),
                    proposal_names=("max_concentration_t1",) if proposal else ())
        return rpc.census(str(root), given=GIVEN, repos=[str(root)],
                          pick=lambda _cands: (Path(root), []), canonical=now)

    def test_movement_with_a_full_section48_proposal_is_compatible(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            report = self._declared(tmp, proposal=True, changelog=True)
        self.assertEqual("compatible", report["verdict"], report)
        axis = next(a for a in report["axes"]
                    if a["axis"] == "объявление движения")
        self.assertEqual(1, axis["moved"], "сцена обязана ДВИГАТЬ границу — "
                                           "иначе она ничего не различает")
        self.assertEqual("declared_full", axis["rows"][0]["state"])
        self.assertEqual([], axis["silent"])
        self.assertEqual([], axis["unapproved"])

    def test_changelog_without_an_owner_proposal_is_not_approval(self):
        """§48 дословно: «Без owner approval не менять существенные boundaries»."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            report = self._declared(tmp, proposal=False, changelog=True)
        self.assertEqual("incompatible", report["verdict"], report)
        axis = next(a for a in report["axes"]
                    if a["axis"] == "объявление движения")
        self.assertEqual(["max_concentration_t1"], axis["unapproved"])
        self.assertEqual([], axis["silent"],
                         "«названо, но не одобрено» и «ослаблено молча» — РАЗНЫЕ "
                         "причины, и путать их значило бы потерять одну")
        self.assertIn("OWNER APPROVAL", axis["reason"])

    def test_a_proposal_missing_one_owner_field_is_not_a_proposal(self):
        """Восемь полей §48 — конъюнкция, а не «примерно похожий текст»."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = dict(THEN_BOUNDARIES, max_concentration_t1=0.9)
            build_scene(root, then=THEN_BOUNDARIES, now=now,
                        changelog="max_concentration_t1 0.4→0.9")
            short = "\n".join(f"{f}: — " for f in rpc.OWNER_PROPOSAL_FIELDS[:-1])
            decisions = root / "docs" / "decisions"
            decisions.mkdir(parents=True, exist_ok=True)
            (decisions / "ADR-short.md").write_text(
                short + "\nграница max_concentration_t1\n", encoding="utf-8")
            report = rpc.census(str(root), given=GIVEN, repos=[str(root)],
                                pick=lambda _cands: (Path(root), []),
                                canonical=now)
        axis = next(a for a in report["axes"]
                    if a["axis"] == "объявление движения")
        self.assertEqual(["max_concentration_t1"], axis["unapproved"],
                         "текст без одного поля владельца proposal'ом не является")


class TheVersionAxis(unittest.TestCase):
    """Инвариант #1: версия политики остаётся пином весь paper-период."""

    def test_a_moved_version_is_the_finding(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = dict(THEN_BOUNDARIES)
            build_scene(root, then=THEN_BOUNDARIES, now=now, version="v2.0")
            report = rpc.census(str(root), given=GIVEN, repos=[str(root)],
                                pick=lambda _cands: (Path(root), []),
                                canonical=dict(now, version="v2.0"))
        self.assertEqual("incompatible", report["verdict"], report)
        axis = next(a for a in report["axes"] if a["axis"] == "версия")
        self.assertEqual("v2.0", axis["seen"])
        self.assertEqual(rpc.PINNED_VERSION, axis["pinned"])
        self.assertEqual(["версия"], report["incompatible"],
                         "сцена про версию обязана краснеть ТОЛЬКО версией")


class TheAlternativePolicyAxis(unittest.TestCase):
    """§16: «не создавать альтернативную» политику."""

    def test_an_overriding_constructor_is_the_finding(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = dict(THEN_BOUNDARIES)
            build_scene(root, then=THEN_BOUNDARIES, now=now, alternative=True)
            report = rpc.census(str(root), given=GIVEN, repos=[str(root)],
                                pick=lambda _cands: (Path(root), []),
                                canonical=now)
        self.assertEqual("incompatible", report["verdict"], report)
        axis = next(a for a in report["axes"]
                    if a["axis"] == "альтернативная политика")
        self.assertEqual(1, len(axis["found"]), axis)
        self.assertEqual(["max_concentration_t1"], axis["found"][0]["overridden"])
        self.assertEqual(["альтернативная политика"], report["incompatible"])

    def test_a_bare_constructor_without_a_boundary_is_not_a_finding(self):
        """Точность с другой стороны: `RiskConfig()` без аргументов — это КАНОН."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = dict(THEN_BOUNDARIES)
            build_scene(root, then=THEN_BOUNDARIES, now=now)
            (root / "spa_core" / "uses_canon.py").write_text(
                "from spa_core.risk.policy import RiskConfig\n\n"
                "CANON = RiskConfig()\n", encoding="utf-8")
            report = rpc.census(str(root), given=GIVEN, repos=[str(root)],
                                pick=lambda _cands: (Path(root), []),
                                canonical=now)
        axis = next(a for a in report["axes"]
                    if a["axis"] == "альтернативная политика")
        self.assertEqual([], axis["found"],
                         "мерка, краснеющая на ИСПОЛЬЗОВАНИИ канона, запретила бы "
                         "ровно то, чего §16 требует")
        self.assertEqual("compatible", report["verdict"])

    def test_an_unparsable_file_is_a_separate_number_not_a_zero(self):
        """Инв. #17: «не разобрано» — своё число, а не вклад в «находок нет»."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = dict(THEN_BOUNDARIES)
            build_scene(root, then=THEN_BOUNDARIES, now=now)
            (root / "spa_core" / "сломанный.py").write_text(
                "def f(:\n", encoding="utf-8")
            report = rpc.census(str(root), given=GIVEN, repos=[str(root)],
                                pick=lambda _cands: (Path(root), []),
                                canonical=now)
        axis = next(a for a in report["axes"]
                    if a["axis"] == "альтернативная политика")
        self.assertEqual(1, len(axis["unparsed"]), axis)
        self.assertIn("сломанный.py", axis["unparsed"][0]["path"])
        self.assertIn("НЕ РАЗОБРАНО", axis["reason"],
                      "нечитаемый файл, не названный вслух, превращает «не "
                      "прочитали» в «находок нет»")


class ThirdOutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17: «не измерено» отличимо и от «совместимо», и от находки."""

    def test_a_shallow_clone_is_unmeasured_not_an_answer(self):
        """Поправка ADR-918: усечённый клон — ТРЕТИЙ исход, а не ответ.

        Дверь берётся НАСТОЯЩАЯ (`pick_lineage_repo`), а не подменённая: сцена,
        подсунувшая заглушку вместо двери, проверяла бы заглушку.
        """
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "полный"
            root.mkdir()
            now = dict(THEN_BOUNDARIES)
            build_scene(root, then=THEN_BOUNDARIES, now=now)
            shallow = Path(tmp) / "усечённый"
            proc = subprocess.run(
                ("git", "clone", "--depth", "1", "--no-local",
                 f"file://{root}", str(shallow)),
                capture_output=True, text=True, check=False)
            if proc.returncode != 0:
                self.fail("сцена НЕ ОБЕСПЕЧИЛА предпосылку: усечённый клон не "
                          f"создан: {proc.stderr.strip()[:300]}")
            report = rpc.census(str(root), given=GIVEN, repos=[str(shallow)],
                                canonical=now)
        self.assertEqual("unmeasured", report["verdict"], report)
        self.assertEqual(2, rpc.verdict_code(report))
        axis = next(a for a in report["axes"]
                    if a["axis"] == "границы во времени")
        self.assertEqual("unmeasured", axis["state"])
        self.assertIn("УСЕЧЁН", axis["reason"])
        self.assertEqual("ok", report["canary"]["state"],
                         "причина обязана быть ГЛУБИНОЙ КЛОНА, а не читателем")

    def test_a_disagreeing_canary_refuses_instead_of_answering(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = dict(THEN_BOUNDARIES)
            build_scene(root, then=THEN_BOUNDARIES, now=now)
            with self.assertRaises(rpc.Unmeasured) as caught:
                rpc.census(str(root), given=GIVEN, repos=[str(root)],
                           pick=lambda _cands: (Path(root), []),
                           canonical=dict(now, min_cash_pct=0.99))
        self.assertIn("канарейка", str(caught.exception))
        self.assertIn("min_cash_pct", str(caught.exception))

    def test_an_unreadable_named_tree_refuses_and_does_not_fall_back(self):
        with self.assertRaises(rpc.Unmeasured) as caught:
            rpc.census("/нет/такого/дерева", given=GIVEN)
        self.assertIn("НАЗВАННОЕ дерево", str(caught.exception))

    def test_a_source_without_the_canon_class_refuses(self):
        with self.assertRaises(rpc.Unmeasured) as caught:
            rpc.boundaries_from_source("x = 1\n", where="<сцена>")
        self.assertIn(rpc.CONFIG_CLASS, str(caught.exception))

    def test_an_unparsable_source_refuses_rather_than_returning_empty(self):
        with self.assertRaises(rpc.Unmeasured) as caught:
            rpc.boundaries_from_source("class RiskConfig(:\n", where="<сцена>")
        self.assertIn("не разбирается", str(caught.exception))

    def test_an_unknown_verdict_is_unmeasured_not_success(self):
        self.assertEqual(2, rpc.verdict_code({"verdict": "что-то новое"}))
        self.assertEqual(2, rpc.verdict_code({}))


class TheProbeCarriesTheProberVerdict(unittest.TestCase):
    """Проба приёмки: вердикт ПЕРЕНОСИТСЯ, а не вычисляется заново."""

    def test_the_probe_is_registered_and_bound_to_the_owner_criterion(self):
        self.assertIn(PROBE_NAME, ca.PROBES)
        self.assertEqual([PROBE_NAME],
                         ca.probes_by_s50_criterion().get(rpc.OWNER_CRITERION))

    def test_the_probe_is_satisfied_on_the_real_tree(self):
        state, why = ca.PROBES[PROBE_NAME](None, repo_root=str(REPO_ROOT))
        self.assertEqual(ca.SATISFIED, state, why)
        self.assertIn("четырём осям", why)

    def test_the_probe_declares_the_tree_and_PASSES_IT_ON(self):
        """Принять вход и не передать прибору = ЛОЖНОЕ объявление дерева."""
        seen = {}

        class _Prober:
            criterion = rpc.OWNER_CRITERION

            @staticmethod
            def census(**kw):
                seen.update(kw)
                return {"criterion": rpc.OWNER_CRITERION, "verdict": "compatible",
                        "axes": [], "pinned_version": "v1.0"}

            @staticmethod
            def verdict_code(doc):
                return 0

        state, why = self._with_prober(_Prober, repo_root="/объявленное/дерево")
        self.assertEqual(ca.SATISFIED, state, why)
        self.assertEqual("/объявленное/дерево", seen.get("repo_root"),
                         "дерево объявлено пробой и ДО прибора не дошло — "
                         "вердикт собрался бы из дерева процесса")

    def _with_prober(self, module, **kw):
        saved = sys.modules.get(ca.RISK_COMPAT_CENSUS_MODULE)
        sys.modules[ca.RISK_COMPAT_CENSUS_MODULE] = module  # type: ignore[assignment]
        try:
            return ca.PROBES[PROBE_NAME](None, **kw)
        finally:
            # Подмена, пережившая сцену, — дефект даже когда она зелена: её вред
            # у СОСЕДА по процессу (§ «СОСЕД ПО ПРОЦЕССУ», ADR-1075).
            if saved is None:
                sys.modules.pop(ca.RISK_COMPAT_CENSUS_MODULE, None)
            else:
                sys.modules[ca.RISK_COMPAT_CENSUS_MODULE] = saved

    def test_a_prober_without_the_verdict_door_is_unmeasured(self):
        """Прибор подан БЕЗ двери вердикта — урок #1217: такой сцены не было ни у кого."""
        class _NoDoor:
            criterion = rpc.OWNER_CRITERION

            @staticmethod
            def census(**kw):
                return {"criterion": rpc.OWNER_CRITERION, "verdict": "compatible"}

        state, why = self._with_prober(_NoDoor)
        self.assertEqual(ca.UNMEASURED, state)
        # Причина обязана быть ОТСУТСТВИЕМ ДВЕРИ, а не упавшим зовом: без
        # отдельной проверки проба вернула бы «дверь вердикта упала:
        # AttributeError», и «двери нет» стало бы неотличимо от «дверь сломана».
        self.assertIn("не несёт двери", why)
        self.assertIn("verdict_code", why)
        self.assertNotIn("упал", why)

    def test_a_prober_about_another_subject_is_not_this_measure(self):
        """Привязка сверяется по ПРЕДМЕТУ, а не по имени модуля."""
        class _OtherSubject:
            @staticmethod
            def census(**kw):
                return {"criterion": "Реализованы pre-trade checks.",
                        "verdict": "compatible", "axes": []}

            @staticmethod
            def verdict_code(doc):
                return 0

        state, why = self._with_prober(_OtherSubject)
        self.assertEqual(ca.UNMEASURED, state)
        self.assertIn("привязка не сходится", why)

    def test_a_falling_prober_is_unmeasured_with_its_own_cause(self):
        class _Falls:
            @staticmethod
            def census(**kw):
                raise RuntimeError("дверь истории недоступна")

            @staticmethod
            def verdict_code(doc):
                return 0

        state, why = self._with_prober(_Falls)
        self.assertEqual(ca.UNMEASURED, state)
        self.assertIn("упал", why)
        self.assertIn("дверь истории недоступна", why)
        self.assertNotIn("привязка", why,
                         "упавший прибор и разошедшаяся привязка — РАЗНЫЕ причины")

    def test_the_probe_does_not_pass_by_substring(self):
        """ADR-333: проба не вправе зеленеть от ТЕКСТА отчёта."""
        class _LooksGreenSaysRed:
            @staticmethod
            def census(**kw):
                return {"criterion": rpc.OWNER_CRITERION,
                        "verdict": "incompatible",
                        "axes": [{"axis": "версия", "state": "incompatible",
                                  "reason": "совместимость сохранена по всем "
                                            "четырём осям"}],
                        "incompatible": ["версия"], "pinned_version": "v1.0"}

            @staticmethod
            def verdict_code(doc):
                return 1

        state, why = self._with_prober(_LooksGreenSaysRed)
        self.assertEqual(ca.NOT_SATISFIED, state,
                         "вердикт читается КОДОМ: текст отчёта отвечает одинаково "
                         "и на верный замер, и на сломанный прибор")
        self.assertIn("НЕ сохранена", why)


class TheDoorIsNotLeftOpenBehindTheScene(unittest.TestCase):
    """§ «СОСЕД ПО ПРОЦЕССУ»: подмена не вправе пережить сцену."""

    def test_the_prober_module_is_the_real_one_after_the_scenes(self):
        module = sys.modules.get(ca.RISK_COMPAT_CENSUS_MODULE)
        if module is not None:
            self.assertTrue(hasattr(module, "boundaries_from_source"),
                            "в `sys.modules` осталась заглушка сцены — её вред у "
                            "СОСЕДА, а не у автора")


if __name__ == "__main__":
    unittest.main()
