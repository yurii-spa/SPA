"""Уборщик и УСЕЧЁННЫЙ граф: «коммитов сверх базы — 267» о дереве-ПРЕДКЕ (ADR-1234).

Класс — тот же, что у ADR-1225…1233 и у § «поправка #1031» в `.claude/rules/deployment.md`:
вопрос об ИСТОРИИ задан клону, который на него отвечать НЕ СПОСОБЕН, а git об этом молчит
кодом возврата 0. Носитель здесь — `scripts/reap_stale_worktrees.py::committed_paths`, и его
читатель — уборка за собой КАЖДОГО цикла.

**Замер 2026-12-10 (цикл #1400), живые деревья, тем же зовом этой функции:**

===========================================  =========================  ================
дерево                                       усечённый прод-клон        полное зеркало
===========================================  =========================  ================
`SPA_worktrees/c1042` (`1caf7130c`)          **267** коммитов, 10187 п. **0**
`/private/tmp/c1397clean` (`800a82c30`)      **1** коммит, 11333 пути   **0**
`SPA_worktrees/c1400` (вершина базы)         0                          0
===========================================  =========================  ================

Оба дерева — обычные ПРЕДКИ `origin/main` (`rev-list --count origin/main..<sha>` в полном
зеркале = 0), своих коммитов у них нет ни одного. Уборщик же докладывал «здесь может лежать
НЕДОСТАВЛЕННАЯ работа … больше потолка 200» и дерево ОСТАВЛЯЛ: 156 регистраций `git worktree
list` и 22 Gi свободных из 460 — это и есть цена.

**Положительный контроль — НАСТОЯЩИЙ git, а не заглушка** (`shallow_island`): клон `--depth 1`,
в который отдельным `fetch --depth 1` ввезён ОСТРОВОК старого коммита. Так на диске появляется
ровно живая форма — две границы в `.git/shallow`, предок ПРИСУТСТВУЕТ, а связи с вершиной нет,
поэтому `rev-list base..HEAD` даёт 1 вместо 0. Этим же приёмом сцена доказывает и обратное:
истина снимается в ПОЛНОМ клоне той же пары вершин.

Асимметрия, на которой стои́т вся правка: `rev-list base..HEAD` обходит от HEAD, ВЫЧИТАЯ
достижимое от базы, и недостача графа может только НЕДОвычесть ⇒ ответ ≥ истины. Значит ноль
остаётся ЗАМЕРОМ даже на усечении, а любое `N > 0` есть лишь ВЕРХНЯЯ ГРАНИЦА. Поэтому дверь
зовётся ТОЛЬКО с ненулевого пути — и у этого есть свой тест в обе стороны.

Дат в фикстурах нет: время подаётся ВХОДОМ (`now`, `now_ts`), см. `.claude/rules/deployment.md`.
Имя ветки объявлено (`git init -b main`) — § «GIT-ОКРУЖЕНИЕ в тестах» там же.
"""
from __future__ import annotations

import ast
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import reap_stale_worktrees as R  # noqa: E402

NOW = datetime(2026, 8, 18, 22, 0, tzinfo=timezone.utc)   # FROZEN-DATE-OK: время — ВХОД теста
NOW_TS = NOW.timestamp()
OLD_TS = NOW_TS - 72 * 3600

_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def _run(cwd, *args):
    env = dict(os.environ)
    env.update(_ENV)
    p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env)
    assert p.returncode == 0, f"git {args} -> {p.returncode}: {p.stderr}"
    return p.stdout


def _age(path):
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            try:
                os.utime(os.path.join(dirpath, name), (OLD_TS, OLD_TS))
            except OSError:
                pass


@pytest.fixture
def shallow_island(tmp_path):
    """Клон, УСЕЧЁННЫЙ как живой прод-клон, и дерево на коммите-ПРЕДКЕ внутри него.

    Возвращает ``(shallow_root, worktree, full_clone, ancestor_sha)``. Проверяет свои
    предпосылки САМ и падает ГРОМКО: сцена, не обеспечившая усечение, судила бы о полном
    графе, то есть мерила бы не свой предмет (урок § «ЛИЧНОСТЬ ПРОЦЕССА»)."""
    origin = tmp_path / "origin.git"
    _run(tmp_path, "init", "--bare", "-b", "main", str(origin))
    full = tmp_path / "full"
    _run(tmp_path, "clone", "-q", str(origin), str(full))
    for i in (1, 2, 3, 4):
        (full / "f.txt").write_text(f"v{i}\n", encoding="utf-8")
        (full / "docs").mkdir(exist_ok=True)
        (full / "docs" / f"d{i}.md").write_text(f"doc {i}\n", encoding="utf-8")
        _run(full, "add", "-A")
        _run(full, "commit", "-q", "-m", f"c{i}")
        _run(full, "tag", f"t{i}")
    _run(full, "push", "-q", "origin", "main", "--tags")
    ancestor = _run(full, "rev-parse", "t1").strip()

    # Островок старого коммита ввозится ОТДЕЛЬНЫМ `fetch --depth 1` — так и выглядит клон,
    # который углубляли в разное время (у прод-клона 17 границ в `.git/shallow`).
    _run(origin, "config", "uploadpack.allowAnySHA1InWant", "true")
    _run(tmp_path, "clone", "-q", "--depth", "1", "--no-tags", f"file://{origin}",
         str(tmp_path / "shallow"))
    shallow = tmp_path / "shallow"
    _run(shallow, "fetch", "-q", "--depth", "1", "origin", "+refs/tags/t1:refs/tags/t1")

    assert _run(shallow, "rev-parse", "--is-shallow-repository").strip() == "true", \
        "сцена не обеспечила усечение клона — мерить было бы нечего"
    assert _run(full, "rev-list", "--count", f"main..{ancestor}").strip() == "0", \
        "ИСТИНА снимается в ПОЛНОМ клоне: предок не несёт коммитов сверх базы"

    wt = tmp_path / "wt_ancestor"
    _run(shallow, "worktree", "add", "--detach", "-q", str(wt), ancestor)
    (wt / "data").mkdir(exist_ok=True)
    (wt / "data" / "session_changes.jsonl").write_text("", encoding="utf-8")
    _age(wt)
    return shallow, wt, full, ancestor


# --- главная авария: число РОЖДЕНО недостачей графа -----------------------------------------

def test_the_truncated_graph_invents_commits_beyond_base(shallow_island):
    """Предпосылка аварии, снятая НАСТОЯЩИМ git: предок выглядит коммитом сверх базы."""
    _, wt, full, ancestor = shallow_island
    assert _run(wt, "rev-list", "--count", "origin/main..HEAD").strip() == "1"
    assert _run(full, "rev-list", "--count", f"main..{ancestor}").strip() == "0"


def test_committed_paths_refuses_to_pass_a_graph_born_number(shallow_island):
    """На усечённом клоне ненулевой ответ — НЕ ИЗМЕРЕНО, а не «работа дерева»."""
    _, wt, _, _ = shallow_island
    # `mirrors=()` — ОБЪЯВЛЕННЫЙ вход сцены (ADR-1240): после ввоза шва ADR-918 отказ верен
    # ровно тогда, когда ответить НЕ МОЖЕТ НИ ОДИН клон. Оставь вход умолчанию — и вердикт
    # зависел бы от того, что лежит в зеркале ЭТОЙ машины, то есть от необъявленного входа
    # (§ «GIT-ОКРУЖЕНИЕ в тестах»). Обратная половина — в test_reap_lineage_fallback.py.
    count, paths, why = R.committed_paths(str(wt), "origin/main", mirrors=())
    assert count is None and paths is None, (count, paths)
    assert why, "третий исход обязан НАЗВАТЬ причину (инв. #17)"


def test_the_refusal_names_truncation_the_bound_and_the_cure(shallow_island):
    """Причина обязана сказать ТРИ вещи: что клон усечён · что число — верхняя граница · чем лечить."""
    _, wt, _, _ = shallow_island
    _, _, why = R.committed_paths(str(wt), "origin/main", mirrors=())
    assert "УСЕЧЁН" in why or "усеч" in why, why
    assert "ВЕРХНЯЯ ГРАНИЦА" in why, why
    assert "fetch --unshallow" in why, why


def test_the_refusal_does_not_hide_the_number_it_distrusts(shallow_island):
    """Отвергнутое число ПЕЧАТАЕТСЯ: «не измерено» не значит «читателю не сказано ничего».

    **Мерка была дефектной и это нашла мутация №6 (она ВЫЖИЛА).** Первая редакция искала
    `"1" in why` — один символ, который в причине и так есть хоть в пути дерева, хоть в
    номере ADR; проба не различала НИЧЕГО. Ожидание берётся теперь из НЕЗАВИСИМОГО замера
    (у самого git) и привязано к МЕСТУ в причине, а не к наличию символа где угодно."""
    _, wt, _, _ = shallow_island
    count = _run(wt, "rev-list", "--count", "origin/main..HEAD").strip()
    assert count == "1", count          # предпосылка: граф РОДИЛ единицу
    _, _, why = R.committed_paths(str(wt), "origin/main", mirrors=())
    assert f"ответил {count}," in why, why


def test_silence_is_not_cleanliness(shallow_island):
    """Отказ обязан сказать вслух, что молчание уборщика НЕ означает «работа есть»."""
    _, wt, _, _ = shallow_island
    _, _, why = R.committed_paths(str(wt), "origin/main", mirrors=())
    assert "Молчание" in why, why


# --- обратная половина: ноль остаётся ЗАМЕРОМ, и дверь на нуле НЕ ЗОВЁТСЯ -------------------

def test_a_zero_survives_truncation_as_a_measurement(shallow_island):
    """Дерево на ВЕРШИНЕ базы в том же усечённом клоне: 0 — это ЗАМЕР, а не отказ.

    Обратный контроль к главной аварии: закрой дверь на нуле — и каждое дерево прод-клона
    стало бы «НЕ ИЗМЕРЕНО» ни за что."""
    shallow, _, _, _ = shallow_island
    tip = shallow.parent / "wt_tip"
    _run(shallow, "worktree", "add", "--detach", "-q", str(tip), "origin/main")
    count, paths, why = R.committed_paths(str(tip), "origin/main")
    assert (count, paths, why) == (0, [], None), (count, paths, why)


def test_the_door_is_not_asked_when_the_count_is_zero(shallow_island):
    """Дверь зовётся ТОЛЬКО с ненулевого пути — проверяется ЗОВАМИ, а не рассуждением."""
    shallow, _, _, _ = shallow_island
    tip = shallow.parent / "wt_tip2"
    _run(shallow, "worktree", "add", "--detach", "-q", str(tip), "origin/main")
    calls = []

    def spy(root):
        calls.append(root)
        return {"state": "complete"}

    R.committed_paths(str(tip), "origin/main", capability=spy)
    assert calls == [], calls


def test_the_door_is_asked_when_the_count_is_not_zero(shallow_island):
    """И обратная половина того же утверждения: на ненулевом пути дверь ЗОВЁТСЯ."""
    _, wt, _, _ = shallow_island
    calls = []

    def spy(root):
        calls.append(root)
        return {"state": "complete"}

    R.committed_paths(str(wt), "origin/main", capability=spy)
    assert len(calls) == 1, calls
    assert os.path.realpath(calls[0]) == os.path.realpath(str(wt)), calls


# --- полный клон: поведение НЕ СДВИНУТО -----------------------------------------------------

@pytest.fixture
def full_repo(tmp_path):
    """Полный клон с настоящим `origin/main` — та же сцена, что у давних тестов уборщика."""
    origin = tmp_path / "origin.git"
    _run(tmp_path, "init", "--bare", "-b", "main", str(origin))
    root = tmp_path / "work"
    _run(tmp_path, "clone", "-q", str(origin), str(root))
    (root / "docs").mkdir()
    (root / "docs" / "STATE.md").write_text("v1\n", encoding="utf-8")
    _run(root, "add", "-A")
    _run(root, "commit", "-q", "-m", "base")
    _run(root, "push", "-q", "origin", "main")
    (root / "data").mkdir()
    (root / "data" / "session_changes.jsonl").write_text("", encoding="utf-8")
    return root


def test_a_full_clone_still_measures_its_own_commits(full_repo):
    """Полный клон обязан отвечать РОВНО как раньше — иначе починка стала бы ослаблением."""
    wt = full_repo.parent / "wt_own"
    _run(full_repo, "worktree", "add", "--detach", "-q", str(wt), "HEAD")
    (wt / "scripts").mkdir(parents=True, exist_ok=True)
    (wt / "scripts" / "edge.py").write_text("print('работа')\n", encoding="utf-8")
    _run(wt, "add", "-A")
    _run(wt, "commit", "-q", "-m", "save-point")
    assert _run(wt, "rev-parse", "--is-shallow-repository").strip() == "false"

    count, paths, why = R.committed_paths(str(wt), "origin/main")
    assert (count, paths, why) == (1, ["scripts/edge.py"], None), (count, paths, why)


def test_a_full_clone_with_nothing_of_its_own_measures_zero(full_repo):
    """Третий исход отделён от второго: ИЗМЕРЕНО И РАВНО НУЛЮ (инв. #17)."""
    wt = full_repo.parent / "wt_clean"
    _run(full_repo, "worktree", "add", "--detach", "-q", str(wt), "HEAD")
    assert R.committed_paths(str(wt), "origin/main") == (0, [], None)


# --- остальные исходы третьего рода ---------------------------------------------------------

def test_an_unimported_door_is_unmeasured_with_its_own_cause(shallow_island):
    """«Дверь не ввезена» — своя причина, а не усечение и не ноль."""
    _, wt, _, _ = shallow_island
    out = R.committed_paths(str(wt), "origin/main",
                            capability=lambda root: {"state": "unmeasured",
                                                     "reason": "дверь не ввезена: нет spa_core"})
    assert out[0] is None and out[1] is None, out
    assert "дверь не ввезена" in out[2], out[2]


def test_a_kind_the_door_never_promised_is_unmeasured(shallow_island):
    """Не-словарь и незнакомый род — НЕ ИЗМЕРЕНО, а не молчаливое «complete»."""
    _, wt, _, _ = shallow_island
    for bogus in (None, "complete", {"state": "probably"}, {}):
        out = R.committed_paths(str(wt), "origin/main", capability=lambda root, b=bogus: b)
        assert out[0] is None and out[1] is None, (bogus, out)
        assert "не тот род" in out[2], (bogus, out[2])


def test_a_named_kind_without_a_cause_still_names_something(shallow_island):
    """Род есть, причины нет — отказ обязан назвать ХОТЬ ЧТО-ТО, а не упасть `KeyError`.

    Дословно находка #1399: асимметрия двух ветвей на одно утверждение и есть дефект."""
    _, wt, _, _ = shallow_island
    out = R.committed_paths(str(wt), "origin/main", mirrors=(),
                            capability=lambda root: {"state": "shallow"})
    assert out[0] is None and out[1] is None, out
    assert "shallow" in out[2], out[2]
    assert "без причины" in out[2], out[2]


def test_git_silence_is_its_own_cause_and_the_door_is_not_consulted(shallow_island):
    """`rev-list` не ответил ⇒ причина своя, и дверь не зовётся: вопрос не дошёл до графа."""
    _, wt, _, _ = shallow_island
    calls = []

    def dead_git(cwd, *args):
        return 128, "", "fatal: not a git repository"

    out = R.committed_paths(str(wt), "origin/main", git=dead_git,
                            capability=lambda root: calls.append(root) or {"state": "complete"})
    assert out[0] is None and out[1] is None, out
    assert "rev-list" in out[2], out[2]
    assert calls == [], calls


def test_a_non_numeric_answer_is_its_own_cause(shallow_island):
    """`rev-list --count` вернул не число — третий исход со СВОЕЙ причиной."""
    _, wt, _, _ = shallow_island
    out = R.committed_paths(str(wt), "origin/main",
                            git=lambda cwd, *a: (0, "не число", ""))
    assert out[0] is None and out[1] is None, out
    assert "не число" in out[2], out[2]


# --- вердикт уборщика: ОТКАЗ остался ОТКАЗОМ -----------------------------------------------

def test_the_verdict_is_unmeasured_and_never_turns_into_reap(shallow_island):
    """Вердикт НЕ СДВИНУТ в сторону снятия: был KEEP, стал UNMEASURED — оба ОТКАЗ."""
    shallow, wt, _, _ = shallow_island
    report = R.build_report(shallow, "origin/main",
                            wt / "data" / "session_changes.jsonl", 24.0,
                            now=NOW, now_ts=NOW_TS, mirrors=())
    got = [t for t in report["trees"]
           if os.path.realpath(t["path"]) == os.path.realpath(str(wt))]
    assert got, [t["path"] for t in report["trees"]]
    assert got[0]["verdict"] == R.UNMEASURED, got[0]
    assert got[0]["verdict"] != R.REAP


def test_the_report_no_longer_claims_undelivered_work_on_an_ancestor(shallow_island):
    """Прежняя ЛОЖНАЯ причина («здесь может лежать НЕДОСТАВЛЕННАЯ работа») уходит."""
    shallow, wt, _, _ = shallow_island
    report = R.build_report(shallow, "origin/main",
                            wt / "data" / "session_changes.jsonl", 24.0,
                            now=NOW, now_ts=NOW_TS, mirrors=())
    got = [t for t in report["trees"]
           if os.path.realpath(t["path"]) == os.path.realpath(str(wt))][0]
    joined = " ".join(got["reasons"])
    assert "НЕДОСТАВЛЕННАЯ работа" not in joined, joined
    assert "НЕ ИЗМЕРЕНО" in joined, joined


# --- ОДНА дверь, а не вторая её копия -------------------------------------------------------

def test_the_reaper_asks_the_very_same_door_object(monkeypatch):
    """«Та же ли реализация» отвечает только подменой ТОГО объекта, а не сверкой ИМЕНИ.

    Урок #1385: мутант, завёдший свою `def` с тем же именем, сверку `__qualname__`
    ПЕРЕЖИВАЕТ. Поэтому здесь подменяется АТРИБУТ модуля-обёртки, и если уборщик держит
    свою копию вопроса — он вернёт не подменённое значение, и тест покраснеет."""
    from spa_core.monitoring import push_base_provenance as P

    sentinel = {"state": "complete", "reason": "ответ ПОДМЕНЁННОЙ обёртки"}
    monkeypatch.setattr(P, "_clone_can_enumerate", lambda root: sentinel)
    assert R.graph_capability(ROOT) is sentinel, R.graph_capability(ROOT)


def test_graph_capability_refuses_fail_closed_when_the_door_cannot_be_imported(monkeypatch):
    """Дверь не ввезена ⇒ НЕ ИЗМЕРЕНО с названной причиной, а НЕ «complete».

    Обратная половина: `{"state": "complete"}` на провалившемся импорте был бы fail-OPEN —
    тише красного теста и опаснее его (урок `pyflakes` в § про pid)."""
    monkeypatch.setitem(sys.modules, "spa_core.monitoring.push_base_provenance", None)
    out = R.graph_capability(ROOT)
    assert out["state"] == "unmeasured", out
    assert "не ввезена" in out["reason"], out
    assert "_clone_can_enumerate" in out["reason"], out


def test_a_tree_whose_door_cannot_be_imported_is_unmeasured_not_measured(monkeypatch, shallow_island):
    """И тот же отказ обязан доехать ДО ВЕРДИКТА, а не остаться внутри обёртки."""
    _, wt, _, _ = shallow_island
    monkeypatch.setitem(sys.modules, "spa_core.monitoring.push_base_provenance", None)
    count, paths, why = R.committed_paths(str(wt), "origin/main", mirrors=())
    assert count is None and paths is None, (count, paths)
    assert "не ввезена" in why, why


def test_the_reaper_keeps_no_second_copy_of_the_question():
    """Своего `--is-shallow-repository` у уборщика нет — иначе двери стало бы две (AST)."""
    src = (ROOT / "scripts" / "reap_stale_worktrees.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    literals = [n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    offenders = [s for s in literals if "is-shallow-repository" in s and "git -C" not in s
                 and "rev-parse --is-shallow-repository" not in s]
    assert offenders == [], offenders


def test_the_reaper_imports_the_wrapper_and_not_the_raw_door():
    """Ввоз именно ОБЁРТКИ: она уже различает «не ввезена»/«не ответила»/«род не тот»."""
    src = (ROOT / "scripts" / "reap_stale_worktrees.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported = {alias.name for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) for alias in node.names}
    assert "_clone_can_enumerate" in imported, sorted(imported)


class TestCapabilityMarkersReachTheDoor:
    """Разрешённый перечень переписи мутацией НЕ судится — у него обязан быть СВОЙ сторож.

    Урок `an-allow-list-is-invisible-to-mutation`: имя, дописанное в
    `CAPABILITY_MARKERS`, объявляет носителя починенным, ничего не измерив. Поэтому каждое
    имя-обёртка обязано ДОХОДИТЬ до единственной двери `history_completeness`, и
    доказывается это разбором её исходника.
    """

    DOOR = "history_completeness"

    def _census(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import shallow_clone_door_census as C
        return C

    def test_every_wrapper_marker_reaches_the_single_door(self):
        census = self._census()
        literals = {"--is-shallow-repository"}
        checked = []
        for marker in census.CAPABILITY_MARKERS:
            if marker in literals or marker == self.DOOR:
                continue
            found = self._reaches_door(marker)
            checked.append((marker, found))
        unreached = [m for m, ok in checked if not ok]
        assert unreached == [], (
            f"имена в CAPABILITY_MARKERS, не доходящие до `{self.DOOR}`: {unreached}. "
            f"Разрешённый перечень без этого сторожа объявляет носителя починенным, "
            f"ничего не измерив")
        assert checked, "перечень обёрток пуст — сторож мерил бы НИЧЕГО"

    def _reaches_door(self, marker):
        """Доходит ли `marker` до единственной двери — вопрос задаётся ДВЕРИ переписи.

        **Своей копии разбора здесь больше НЕТ (цикл #1442).** Прежняя редакция
        перечисляла ПЯТЬ файлов поимённо, и определение, живущее ШЕСТЫМ
        (`spa_core/owner_queue/origin_view.pick_history_clone` — канонический шов
        ADR-1227 и всей цепи ADR-1267…1271), не находилось ВООБЩЕ: константа охвата
        у прибора, ровно класс ADR-1219. Цена ИЗМЕРЕНА — имя нельзя было дописать в
        `CAPABILITY_MARKERS`, не покрасив ЭТОТ сторож, поэтому перепись класса не
        засчитывала ни одну починку каноническим швом (носителей 22 до правки
        `scripts/memory_backup.py` и 22 после).

        «НЕ ИЗМЕРЕНО» (перечисление дало ноль файлов, кандидат не разобран) есть
        ТРЕТИЙ исход и громкий отказ, а не «не доходит»: подмена сделала бы
        «сторож ослеп» неотличимым от «имя выдумано».
        """
        census = self._census()
        assert hasattr(census, "marker_reaches_door"), (
            "у переписи нет двери `marker_reaches_door` — сторож перечня мерил бы "
            "СВОЕЙ копией разбора, то есть принимал бы перечень по второму правилу")
        verdict = census.marker_reaches_door(marker, ROOT, self.DOOR)
        if verdict["state"] == "unmeasured":
            pytest.fail(f"НЕ ИЗМЕРЕНО, доходит ли `{marker}` до `{self.DOOR}`: "
                        f"{verdict.get('reason')}")
        return verdict["state"] == "reaches"

    def test_the_census_now_counts_the_reaper_as_capability_asked(self):
        """Перепись обязана УВИДЕТЬ починку — иначе шов есть, а класс числит носителя."""
        census = self._census()
        src = (ROOT / "scripts" / "reap_stale_worktrees.py").read_text(encoding="utf-8")
        asked = census._capability_asked(ast.parse(src))
        assert "_clone_can_enumerate" in asked, asked

    def test_the_census_still_sees_every_known_member_of_the_class(self):
        """Расширение перечня не смеет ослепить перепись на ОБЪЯВЛЕННЫХ членах класса."""
        census = self._census()
        assert census.KNOWN_MEMBERS, "объявленных членов нет — сторож мерил бы НИЧЕГО"
        for rel in census.KNOWN_MEMBERS:
            assert (ROOT / rel).exists(), rel
