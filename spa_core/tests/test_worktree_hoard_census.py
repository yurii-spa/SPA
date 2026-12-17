"""Сторож ADR-1290 — «кто лежит на диске рядом с деревьями, и какая дверь его видит».

Каждая сцена — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ настоящего состояния, снятого 2026-12-17 на живом
Маке: реестр git называл 96 деревьев, на диске в шести корнях лежало 2113 каталогов, и
**38** из них (10,5 ГБ) не видела НИ ОДНА дверь уборки ADR-551 — ни реестр, ни allow-list.

Сцены строятся настоящим git: имя ветки задаётся `git init -b`, потому что
`init.defaultBranch` есть необъявленный вход ХОСТА (`.claude/rules/deployment.md`
§ «GIT-ОКРУЖЕНИЕ в тестах»). Литеральных дат и номеров процессов здесь нет вовсе.
"""
from __future__ import annotations

import ast
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CENSUS_PATH = REPO / "scripts" / "worktree_hoard_census.py"
REAPER_PATH = REPO / "scripts" / "reap_stale_worktrees.py"

#: Имя ветки сцены — ВХОД, а не умолчание хоста. Одно правило — одна копия.
SCENE_BRANCH = "main"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)                 # type: ignore[union-attr]
    return mod


H = _load("_c1468_hoard", CENSUS_PATH)


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)


def _clone(root: Path, name: str) -> Path:
    repo = root / name
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", SCENE_BRANCH)
    _git(repo, "config", "user.email", "scene@example.invalid")
    _git(repo, "config", "user.name", "scene")
    (repo / "README.md").write_text("scene\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "scene base")
    return repo


class HoardCensusScenes(unittest.TestCase):
    """Род КАЖДОГО каталога, и обратная половина у каждого рода."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="spa_hoard_scene_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = _clone(self.tmp, "clone")
        self.hoard = self.tmp / "hoard"
        self.hoard.mkdir()

    def _measure(self, **kw):
        return H.measure(repo_root=self.repo, roots=[str(self.hoard)], sizes=False, **kw)

    def _kinds(self, report):
        return {Path(r["path"]).name: r["kind"] for r in report["subject"]}

    # ── РОД 1: реестр НАЗЫВАЕТ ⇒ предметом НЕ является ───────────────────────
    def test_a_registered_worktree_is_not_the_subject(self):
        wt = self.hoard / "live"
        _git(self.repo, "worktree", "add", "--detach", str(wt))
        rep = self._measure()
        self.assertEqual(rep["counts"][H.KIND_REGISTERED], 1,
                         "зарегистрированное дерево обязано быть названо родом `registered`")
        self.assertEqual(rep["subject"], [],
                         "дерево, которое судит уборщик, предметом быть не может ни при каком "
                         "содержимом его `.git`")
        self.assertEqual(H.exit_code(rep), H.EXIT_ZERO_MEASURED)

    # ── РОД 2: регистрации НЕТ ВОВСЕ ⇒ ПРЕДМЕТ ──────────────────────────────
    def test_a_directory_whose_registration_is_gone_is_the_subject(self):
        wt = self.hoard / "gone"
        _git(self.repo, "worktree", "add", "--detach", str(wt))
        shutil.rmtree(self.repo / ".git" / "worktrees" / "gone")
        rep = self._measure()
        self.assertEqual(self._kinds(rep), {"gone": H.KIND_REGISTRATION_GONE})
        self.assertEqual(H.exit_code(rep), H.EXIT_SUBJECT)
        self.assertIn("которого НЕТ", rep["subject"][0]["why"],
                      "причина обязана НАЗЫВАТЬ, чего именно нет — иначе читатель не поймёт род")

    # ── РОД 3: КОПИЯ — самый тихий род ──────────────────────────────────────
    def test_a_copy_of_a_worktree_is_the_subject_the_registry_never_knew(self):
        wt = self.hoard / "orig"
        _git(self.repo, "worktree", "add", "--detach", str(wt))
        shutil.copytree(wt, self.hoard / "orig_copy", symlinks=True)
        rep = self._measure()
        self.assertEqual(self._kinds(rep), {"orig_copy": H.KIND_REGISTRATION_ELSEWHERE},
                         "копия дерева уносит ЧУЖОЙ `.git`-файл, и реестр остаётся один-к-одному")
        self.assertEqual(rep["counts"][H.KIND_REGISTERED], 1,
                         "оригинал по-прежнему НАЗВАН реестром — копия не отнимает у него род")
        self.assertEqual(H.exit_code(rep), H.EXIT_SUBJECT)

    # ── РОД 4: дерево ЧУЖОГО клона ⇒ назван, но НЕ предмет ──────────────────
    def test_a_worktree_of_another_clone_is_named_but_is_not_my_subject(self):
        other = _clone(self.tmp, "other_clone")
        _git(other, "worktree", "add", "--detach", str(self.hoard / "theirs"))
        rep = self._measure()
        self.assertEqual(rep["counts"][H.KIND_OTHER_CLONE], 1)
        self.assertEqual(rep["subject"], [],
                         "чужую регистрацию нельзя выдавать за свой предмет: о ней обязан "
                         "спрашивать уборщик ТОГО клона")
        self.assertGreater(rep["fork_high"], rep["fork_low"],
                           "названный долг обязан поднимать ВЕРХНЮЮ границу вилки")

    # ── РОДА 5-6: слабая ось ────────────────────────────────────────────────
    def test_a_plain_directory_and_a_separate_clone_are_the_weak_axis_not_the_subject(self):
        (self.hoard / "just_a_dir").mkdir()
        _clone(self.hoard, "own_repo")
        rep = self._measure()
        self.assertEqual(rep["counts"][H.KIND_NOT_A_REPO], 1)
        self.assertEqual(rep["counts"][H.KIND_SEPARATE_CLONE], 1)
        self.assertEqual(rep["subject"], [],
                         "объяви предметом каталог без `.git` — и предметом стал бы весь "
                         "/private/tmp, то есть краснота на ВЕРНОМ состоянии (урок ADR-1073)")
        self.assertEqual(H.exit_code(rep), H.EXIT_ZERO_MEASURED)

    # ── РОД 7: allow-list ADR-551 НАЗВАЛ ⇒ не предмет ───────────────────────
    def test_an_allowlisted_directory_is_shielded_and_without_the_shield_is_the_subject(self):
        """Обратная половина обязана быть У КАЖДОЙ сцены, иначе щит ничего не держит.

        ⚠️ ПЕРВАЯ редакция сцены клала в склад пустой каталог `gbc_run_scene` и утверждала,
        что он не предмет. Это НЕ различало ничего: без щита allow-list-а такой каталог
        всё равно остался бы родом `not_a_repo`, а он в предмет не входит. Мутация «щит
        снят» ВЫЖИЛА — и дефектом кода не была, дефектом была СЦЕНА (урок #1202/#1217).
        Теперь каталог несёт `.git`, который БЕЗ щита даёт `registration_gone`, то есть
        предмет: щит и его отсутствие дают ПРОТИВОПОЛОЖНЫЕ ответы на одних байтах.
        """
        d = self.hoard / "gbc_run_scene"
        d.mkdir()
        (d / ".git").write_text(f"gitdir: {self.hoard / 'нет-такой-регистрации'}\n",
                                encoding="utf-8")
        # Префикс берётся ИЗ ПОЛИТИКИ, а не из теста: нет его там — сцена перестала
        # проверять то, что обещает, и обязана сказать это вслух.
        cover, never = H.policy_door(REPO)
        prefixes = {pref for _r, prefs in cover for pref in prefs}
        self.assertIn("gbc_run_", prefixes,
                      "сцена опирается на объявленный политикой ADR-551 префикс `gbc_run_`")

        # Корни покрытия приходят из двери УЖЕ разрешёнными (`policy_door` зовёт
        # `os.path.realpath`), и сцена обязана подать их так же: на macOS
        # `/var/folders/…` и `/private/var/folders/…` — ОДИН каталог под двумя именами.
        shielded = H.classify_dir(str(d), registered=frozenset(),
                                  cover=[(os.path.realpath(str(self.hoard)), ("gbc_run_",))],
                                  never=never)
        self.assertEqual(shielded["kind"], H.KIND_DISPOSABLE,
                         "корень + префикс из allow-list ⇒ каталог убирает `resource_guard`")
        self.assertNotIn(shielded["kind"], H.SUBJECT_KINDS)

        bare = H.classify_dir(str(d), registered=frozenset(), cover=[], never=never)
        self.assertEqual(bare["kind"], H.KIND_REGISTRATION_GONE,
                         "ОБРАТНАЯ половина: без щита те же байты суть ПРЕДМЕТ — иначе сцена "
                         "зелена при любом поведении щита")
        self.assertIn(bare["kind"], H.SUBJECT_KINDS)

    def test_the_policy_tree_defaults_to_the_running_script_tree_not_the_judged_clone(self):
        """Умолчание двери политики — СВОЁ дерево, а не судимый клон (ADR-1290).

        Сцена зовёт `measure` БЕЗ `policy_root` намеренно: именно этим путём ходит живой
        прогон, и именно он отказывал «политика не прочитана» у чужого клона.
        """
        (self.hoard / "just_a_dir").mkdir()
        rep = H.measure(repo_root=self.repo, roots=[str(self.hoard)], sizes=False)
        self.assertEqual(rep["policy_root"], str(REPO),
                         "политика обязана читаться из дерева ЗАПУЩЕННОГО скрипта")
        self.assertEqual(rep["counts"][H.KIND_NOT_A_REPO], 1,
                         "замер состоялся: одноразовый клон политики не несёт, и прежняя "
                         "редакция падала здесь NotMeasured")
        # Умолчание у вопроса РОВНО ОДНО: у двери своего нет и быть не должно — вторая
        # копия жила бы МЁРТВОЙ, и мутация по ней не меняла бы ничего.
        with self.assertRaises(TypeError):
            H.policy_door()                                   # type: ignore[call-arg]


class ThirdOutcome(unittest.TestCase):
    """«Не измерено» — ОТДЕЛЬНОЕ значение, и оно СИЛЬНЕЕ найденного предмета."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="spa_hoard_third_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = _clone(self.tmp, "clone")
        self.hoard = self.tmp / "hoard"
        self.hoard.mkdir()

    def test_a_dotgit_file_in_an_unknown_form_is_unmeasured_not_a_verdict(self):
        d = self.hoard / "weird"
        d.mkdir()
        (d / ".git").write_text("не-та-форма\n", encoding="utf-8")
        rep = H.measure(repo_root=self.repo, roots=[str(self.hoard)], sizes=False)
        self.assertEqual(rep["counts"][H.KIND_UNMEASURED], 1)
        self.assertEqual(rep["subject"], [], "непонятая форма — НЕ находка о складе")
        self.assertEqual(H.exit_code(rep), H.EXIT_UNMEASURED)

    def test_unmeasured_outranks_a_named_subject(self):
        wt = self.hoard / "gone"
        _git(self.repo, "worktree", "add", "--detach", str(wt))
        shutil.rmtree(self.repo / ".git" / "worktrees" / "gone")
        bad = self.hoard / "weird"
        bad.mkdir()
        (bad / ".git").write_text("не-та-форма\n", encoding="utf-8")
        rep = H.measure(repo_root=self.repo, roots=[str(self.hoard)], sizes=False)
        self.assertTrue(rep["subject"], "предпосылка сцены: предмет НАЙДЕН")
        self.assertEqual(H.exit_code(rep), H.EXIT_UNMEASURED,
                         "одна непрочитанная строка не имеет права спрятаться за найденным "
                         "предметом — иначе «не измерено» становится неотличимо от «измерено»")

    def test_an_unreadable_root_is_named_not_silently_empty(self):
        rep = H.measure(repo_root=self.repo, roots=[str(self.tmp / "нет-такого")], sizes=False)
        self.assertEqual(len(rep["unreadable_roots"]), 1)
        self.assertIn("не перечислен", rep["unreadable_roots"][0]["why"])
        self.assertEqual(H.exit_code(rep), H.EXIT_UNMEASURED)

    def test_an_unreadable_size_is_none_and_never_zero(self):
        self.assertIsNone(H._du_kb(str(self.tmp / "нет-такого")),
                          "объём, который не прочитан, обязан быть ОТДЕЛЬНЫМ значением: "
                          "ноль тихо занизил бы сумму склада")
        calls = {}

        def fake(cmd, **kw):
            calls["cmd"] = cmd
            raise OSError("прибор размера недоступен")
        self.assertIsNone(H._du_kb(str(self.tmp), run=fake))
        self.assertEqual(calls["cmd"][:2], ["du", "-sk"])

    def test_an_unreadable_registry_is_a_loud_refusal_with_a_reason(self):
        with self.assertRaises(H.NotMeasured) as ctx:
            H.measure(repo_root=self.tmp / "не-репозиторий", roots=[str(self.hoard)], sizes=False)
        self.assertIn("реестр git не прочитан", str(ctx.exception))


class OneDoorPerQuestion(unittest.TestCase):
    """Своей копии ни у реестра, ни у allow-list-а здесь нет — и это меряется AST."""

    def setUp(self):
        self.tree = ast.parse(CENSUS_PATH.read_text(encoding="utf-8"))

    def test_the_registry_is_asked_through_the_reaper_not_a_private_copy(self):
        """Тождество спрашивается ПРОИСХОЖДЕНИЕМ двери, а не сверкой объектов.

        Первая редакция сверяла `__code__` двух независимых ввозов ОДНОГО файла — и
        получала «не то же» ВСЕГДА: каждый `exec_module` строит свои объекты кода. Это та
        же ловушка, что «`__qualname__` вместо `is`», только с другой стороны: один
        вопрос отвечает «нет» на верном коде, другой «да» на мутанте.
        """
        mod = H.registry_door()
        self.assertEqual(os.path.realpath(mod.__file__), os.path.realpath(str(REAPER_PATH)),
                         "дверь реестра обязана происходить ИЗ уборщика — своя копия разбора "
                         "`git worktree list` называла бы невидимым то, что уборщик видит")
        self.assertTrue(callable(mod.list_registrations))
        # Двери НЕТ ВОВСЕ ⇒ отказ с причиной.
        with self.assertRaises(H.NotMeasured):
            H.registry_door(Path(tempfile.mkdtemp(prefix="spa_hoard_nodoor_")))
        # Дверь ЕСТЬ, но БЕЗ нужного имени ⇒ тоже отказ. Отдельная сцена нужна потому, что
        # мутация «сверку версии двери снять» ПЕРЕЖИЛА первую: её ловит внешний `except` у
        # несуществующего файла, а ветка `hasattr` не исполнялась ни разу (дыра сцен,
        # урок #1202/#1217).
        stub_dir = Path(tempfile.mkdtemp(prefix="spa_hoard_stubdoor_"))
        (stub_dir / "reap_stale_worktrees.py").write_text(
            "# дверь той же версии, но без `list_registrations`\nVERSION = 1\n",
            encoding="utf-8")
        with self.assertRaises(H.NotMeasured) as ctx:
            H.registry_door(stub_dir)
        self.assertIn("list_registrations", str(ctx.exception),
                      "отказ обязан НАЗВАТЬ пропавшее имя — иначе читатель не узнает, чего "
                      "именно не хватает у версии двери")

    def test_the_census_never_runs_git_worktree_list_itself(self):
        literals = [n.value for n in ast.walk(self.tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        self.assertNotIn("worktree", [l for l in literals if l in ("worktree", "--porcelain")],
                         "свой зов `git worktree list` означал бы, что прибор называет "
                         "невидимым ровно то, что уборщик видит")

    def test_the_allowlist_is_read_from_the_policy_not_copied_as_literals(self):
        literals = {n.value for n in ast.walk(self.tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        cover, _never = H.policy_door(REPO)
        declared = {p for _r, pref in cover for p in pref}
        self.assertTrue(declared, "предпосылка: политика ADR-551 объявляет хоть один префикс")
        self.assertFalse(declared & literals,
                         "префикс, переписанный литералом, означал бы, что прибор судит по "
                         "вчерашнему allow-list-у, а уборка идёт по сегодняшнему")

    def test_the_default_roots_are_measured_from_the_registry_not_a_hardcoded_list(self):
        regs = [{"path": "/x/main", "main": True},
                {"path": "/a/t1", "main": False},
                {"path": "/a/t2", "main": False},
                {"path": "/b/t3", "main": False}]
        self.assertEqual(H.default_roots(regs), ["/a", "/b"],
                         "корни ИЗМЕРЯЮТСЯ родителями линкованных деревьев; родитель ГЛАВНОГО "
                         "дерева складом не является")


class ReaperIsTheReader(unittest.TestCase):
    """Вердикт без читателя есть тишина — читателем назначен сам уборщик."""

    def setUp(self):
        self.R = _load("_c1468_reaper", REAPER_PATH)

    def test_the_key_is_attached_with_a_census_when_the_door_answers(self):
        rep = {"root": str(REPO)}
        self.R.attach_hoard(rep, door=lambda _d: _Door({"subject": [], "counts": {}}))
        self.assertEqual(rep[self.R.HOARD_KEY]["state"], "measured")
        self.assertIn("census", rep[self.R.HOARD_KEY])

    def test_a_missing_door_is_unmeasured_with_a_reason_and_does_not_stop_the_reaper(self):
        rep = {"root": str(REPO), "trees": [], "unmeasured_reasons": []}
        def broken(_d):
            raise RuntimeError("двери склада нет")
        self.R.attach_hoard(rep, door=broken)
        self.assertEqual(rep[self.R.HOARD_KEY]["state"], self.R.UNMEASURED)
        self.assertIn("двери склада нет", rep[self.R.HOARD_KEY]["reason"])
        self.assertEqual(self.R.exit_code(rep), 0,
                         "отказ ДВЕРИ СКЛАДА не имеет права останавливать ежедневную уборку: "
                         "он не измерил бы ничего, а уборку бы снял (названный выбор ADR-1290)")

    def test_the_report_says_the_hoard_was_not_asked_when_the_key_is_absent(self):
        text = self.R.render({"root": "/x", "base": "origin/main", "grace_hours": 24.0,
                              "trees": [], "unmeasured_reasons": []})
        self.assertIn("СКЛАД НЕ СПРОШЕН", text,
                      "снятый зов `attach_hoard` обязан быть ВИДЕН: молчание сделало бы "
                      "«не спрашивали» неотличимым от «склада нет»")

    def test_the_report_names_the_reason_when_the_door_refused(self):
        text = self.R.render({"root": "/x", "base": "origin/main", "grace_hours": 24.0,
                              "trees": [], "unmeasured_reasons": [],
                              self.R.HOARD_KEY: {"state": self.R.UNMEASURED,
                                                 "reason": "дверь не поднялась"}})
        self.assertIn("СКЛАД НЕ ИЗМЕРЕН", text)
        self.assertIn("дверь не поднялась", text)

    def test_the_verdict_travels_out_of_the_reaper_as_json_not_only_as_text(self):
        """Читатель вердикта — ЖУРНАЛ ежедневного агента, а он читает JSON.

        ⚠️ ПЕРВАЯ редакция этой пробы спрашивала, ЕСТЬ ЛИ СЛОВО `hoard` среди строковых
        литералов функции, — и мутация «ветку переноса отключить» её ПЕРЕЖИЛА: отключённая
        ветка слово не уносит, литерал остаётся на месте, и проба зелена при неработающей
        проводке. Вопрос «уезжает ли ключ» отвечает только ПОВЕДЕНИЕ, поэтому дверь зовётся
        с подставленным `subprocess.run` и ответ читается из ВОЗВРАЩЁННОГО словаря.
        """
        import json as _json
        import subprocess as _sp
        from unittest import mock
        sys.path.insert(0, str(REPO))
        try:
            from spa_core.monitoring import resource_guard as rg
            from spa_core.monitoring import resource_cleanup as rc
        finally:
            if sys.path and sys.path[0] == str(REPO):
                sys.path.pop(0)

        payload = {"trees": [{"verdict": "keep"}], "base_read": True,
                   "unmeasured_reasons": [],
                   "hoard": {"state": "measured", "reason": None,
                             "census": {"subject": [{"path": "/x"}], "subject_kb": 7,
                                        "counts": {"registration_gone": 1}}}}
        fake = _sp.CompletedProcess(args=[], returncode=1, stdout=_json.dumps(payload), stderr="")
        with mock.patch.object(rg.subprocess, "run", return_value=fake):
            out = rg.reap_worktrees(apply=False)
        self.assertIn("hoard", out,
                      "`reap_worktrees` обязан ВЫНЕСТИ ключ наружу: блок, напечатанный только "
                      "в текст, до журнала агента не доедет НИКОГДА")
        self.assertEqual(out["hoard"]["subject"], 1)
        self.assertEqual(out["hoard"]["subject_kb"], 7)

        # ОБРАТНАЯ половина: вердикта нет ⇒ ключа нет (а не ключ с нулём).
        bare = dict(payload)
        bare.pop("hoard")
        fake2 = _sp.CompletedProcess(args=[], returncode=1, stdout=_json.dumps(bare), stderr="")
        with mock.patch.object(rg.subprocess, "run", return_value=fake2):
            out2 = rg.reap_worktrees(apply=False)
        self.assertNotIn("hoard", out2,
                         "«склад не спрашивали» и «склад измерен и пуст» обязаны быть различимы "
                         "(инв. #17) — ключ с нулём склеил бы их")

        # ВЫБОРКА агента: ключ обязан ПЕРЕЖИТЬ её, и это тоже ПОВЕДЕНИЕ, а не слово в файле.
        with mock.patch.object(rc.rg, "reap_worktrees", return_value=dict(out)), \
             mock.patch.object(rc.rg, "cleanup_candidates", return_value=[]), \
             mock.patch.object(rc.rg, "apply_cleanup", return_value=[]), \
             mock.patch.object(rc, "orphan_findings", return_value=0, create=True):
            res = rc.run(data_dir=Path(tempfile.mkdtemp(prefix="spa_hoard_rc_")),
                         policy={}, orphans=False)
        self.assertIn("hoard", res["worktrees"],
                      "выборка ключей в `resource_cleanup` обязана ПРОПУСТИТЬ `hoard`: отрежь "
                      "его здесь — и прибор снова станет прибором без читателя")


class _Door:
    """Подставная дверь склада: отвечает заранее названным замером."""

    SUBJECT_KINDS = H.SUBJECT_KINDS

    def __init__(self, census):
        self._census = census

    def measure(self, **_kw):
        return self._census

    def render(self, census):
        return f"склад: предмет {len(census.get('subject') or [])}"


if __name__ == "__main__":
    unittest.main()
