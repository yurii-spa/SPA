"""РАССТОЯНИЕ МЕЖДУ ВЕРШИНАМИ спрошено у графа, СПОСОБНОГО ответить (ADR-1230).

Положительный контроль у каждой проверки — настоящая авария, а не украшение
(`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Авария, воспроизведённая здесь, ИЗМЕРЕНА на живом прод-клоне 2026-12-10**
(цикл #1395, ОДИН вопрос об ОДНОЙ паре вершин `aeaab8bdc` ↔ `7272a7890`):

| клон | `rev-list --left-right --count` |
|---|---|
| `~/Documents/SPA_Claude` (**УСЕЧЁН**) | **443 вперёд, 13 назад** |
| `~/Documents/SPA_mirror` (полный) | **4 вперёд, 3705 назад** |

Монитор докладывал «на 443 коммита ВПЕРЕДИ origin и всего на 13 позади» о
дереве, которое на **3705** коммитов ПОЗАДИ, — кодом возврата 0 и без единого
предупреждения. Читатель этого числа — вопрос №1 из четырёх в
`.claude/rules/deployment.md` («это тот код, который мы приняли?»).

Сцены описывают и git, и СПОСОБНОСТЬ ГРАФА инъекцией: вердикт не имеет права
зависеть от глубины клонов той машины, где идёт прогон (§ «GIT-ОКРУЖЕНИЕ в
тестах»). Литеральных дат здесь нет вовсе — предмет не о свежести.
"""
from __future__ import annotations

from pathlib import Path

import pytest

import spa_core.monitoring.deployment_drift_monitor as ddm
from spa_core.monitoring.deployment_drift_monitor import (
    UNCHECKED,
    WARNING,
    check_deployment_drift,
    format_report_text,
)

HEAD_SHA = "a" * 40
REMOTE_SHA = "b" * 40

#: Числа аварии: что отвечал усечённый граф и что отвечает полный.
SHALLOW_COUNTS = "443\t13"
TRUE_COUNTS = "4\t3705"


def _git(*, counts_by_repo=None, absent_in=(), rev_list_fails_in=(),
         rev_list_says=None, log=None):
    """Фальшивый git, отвечающий ПО КЛОНУ — именно это и есть предмет.

    ``counts_by_repo`` — что `rev-list --left-right --count` отвечает в каждом
    клоне; ``absent_in`` — клоны, в которых объявленных вершин НЕТ (отвечает
    КОДОМ ВОЗВРАТА, как настоящий `cat-file -e`, который на успехе МОЛЧИТ).
    """
    counts_by_repo = counts_by_repo or {}

    def run(args, cwd, stdin=None):
        key = " ".join(args)
        if log is not None:
            log.append((str(cwd), key))
        if args[:2] == ["rev-parse", "HEAD"]:
            return True, HEAD_SHA
        if args[:3] == ["rev-parse", "--abbrev-ref", "HEAD"]:
            return True, "main"
        if args[0] == "rev-parse":
            return True, REMOTE_SHA
        if args[0] == "fetch":
            return True, ""
        if args[:2] == ["cat-file", "-e"]:
            # Настоящий `cat-file -e` на успехе МОЛЧИТ: пустой вывод при коде 0
            # означает «объект ЕСТЬ». Склей их — и «не измерено» стало бы
            # вердиктом (урок ADR-1112 п. 4).
            return (str(cwd) not in {str(x) for x in absent_in}), ""
        if args[0] == "rev-list":
            if str(cwd) in {str(x) for x in rev_list_fails_in}:
                return False, "fatal: bad revision"
            if rev_list_says is not None:
                return True, rev_list_says
            return True, counts_by_repo.get(str(cwd), "0\t0")
        if args[0] == "ls-tree":
            return True, "100644 blob same\tREADME.md"
        if args[0] == "hash-object":
            return True, "\n".join("same" for x in (stdin or "").splitlines() if x)
        return True, ""
    return run


def _capability(*, shallow=(), unmeasured=()):
    """Способность клона — ОБЪЯВЛЕНА сценой, а не спрошена у хоста."""
    shallow = {str(x) for x in shallow}
    unmeasured = {str(x) for x in unmeasured}

    def cap(repo):
        if str(repo) in shallow:
            return {"state": "shallow", "repo": str(repo),
                    "reachable_from_head": 443,
                    "reason": "клон {} УСЕЧЁН (shallow)".format(repo)}
        if str(repo) in unmeasured:
            return {"state": "unmeasured", "repo": str(repo),
                    "reason": "git не ответил, усечён ли клон {}".format(repo)}
        return {"state": "complete", "repo": str(repo), "reachable_from_head": 28621}
    return cap


def _tree(root: Path) -> Path:
    """Сцена обязана быть НАСТОЯЩИМ деревом: сторож проверяет существование файла
    ДО хеширования, иначе сцена молча ушла бы в ветку «файла нет»."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text("x", encoding="utf-8")
    return root


def _check(root: Path, mirror: Path, **kw):
    kw.setdefault("clone_order", [root, mirror])
    return check_deployment_drift(repo_root=root, fetch=False, **kw)


# ── 1. Авария: усечённый прод-клон молча отвечает не о том ──────────────────
def test_a_shallow_production_clone_does_not_get_to_answer(tmp_path: Path) -> None:
    """Числа берутся у ПОЛНОГО графа, а усечённый ОТВЕРГНУТ С ПРИЧИНОЙ.

    Это дословно авария 10.12: прод-клон отвечал `443 / 13`, зеркало на той же
    паре вершин — `4 / 3705`. Контроль ловит ИМЕННО подмену графа: если дверь
    снова спросит прод-клон, сюда придут 443 и 13.
    """
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    root.parent.mkdir(parents=True, exist_ok=True)
    rep = _check(
        root, mirror,
        git_runner=_git(counts_by_repo={str(root): SHALLOW_COUNTS,
                                        str(mirror): TRUE_COUNTS}),
        distance_capability=_capability(shallow=[root]),
    )
    assert (rep.commits_ahead, rep.commits_behind) == (4, 3705)
    assert rep.distance_repo == str(mirror)
    assert rep.distance_unmeasured_reason is None
    # Отвергнутый назван ПОИМЁННО и с причиной: молча подставить второй клон
    # хуже ошибки — читатель не узнал бы, о чьём графе ему ответили.
    assert [r["repo"] for r in rep.distance_rejected] == [str(root)]
    assert "УСЕЧЁН" in rep.distance_rejected[0]["reason"]


def test_a_complete_production_clone_is_asked_first_and_nobody_else(tmp_path: Path) -> None:
    """Боевой путь полного клона не меняется: зеркало не спрашивается вовсе."""
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    seen: list = []
    rep = _check(
        root, mirror,
        git_runner=_git(counts_by_repo={str(root): "4\t3705"}, log=seen),
        distance_capability=_capability(),
    )
    assert rep.distance_repo == str(root)
    assert rep.distance_rejected == []
    assert not [c for c, _ in seen if c == str(mirror)]


# ── 2. Три исхода «не измерено» РАЗЛИЧИМЫ и несут СВОЮ причину (инв. #17) ───
def test_no_capable_clone_is_unmeasured_not_zero(tmp_path: Path) -> None:
    """Все графы негодны ⇒ расстояния НЕТ как значения, и причина НАЗВАНА.

    Ноль здесь был бы худшим из возможных ответов: «дерево совпадает с origin».
    """
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    rep = _check(
        root, mirror,
        git_runner=_git(counts_by_repo={str(root): SHALLOW_COUNTS}),
        distance_capability=_capability(shallow=[root], unmeasured=[mirror]),
    )
    assert rep.commits_ahead is None and rep.commits_behind is None
    assert rep.distance_repo is None
    assert "ни один объявленный клон не способен" in rep.distance_unmeasured_reason
    assert {r["repo"] for r in rep.distance_rejected} == {str(root), str(mirror)}


def test_a_complete_clone_missing_the_tip_is_its_own_reason(tmp_path: Path) -> None:
    """«Клон полон, но ЭТОЙ вершины в нём НЕТ» ≠ «клон усечён».

    Прод-дерево уезжает локальным коммитом, которого на origin нет: полное
    зеркало такой вершины не держит. Склей эти два исхода — и починка одного
    читалась бы как нерешённая.
    """
    root, mirror, third = _tree(tmp_path / "prod"), tmp_path / "mirror", tmp_path / "third"
    rep = check_deployment_drift(
        repo_root=root, fetch=False, clone_order=[root, mirror, third],
        git_runner=_git(counts_by_repo={str(third): TRUE_COUNTS}, absent_in=[mirror]),
        distance_capability=_capability(shallow=[root]),
    )
    assert (rep.commits_ahead, rep.commits_behind) == (4, 3705)
    assert rep.distance_repo == str(third)
    by_repo = {r["repo"]: r for r in rep.distance_rejected}
    assert "УСЕЧЁН" in by_repo[str(root)]["reason"]
    assert by_repo[str(mirror)]["state"] == "unmeasured"
    assert "ПОЛОН, но вершин" in by_repo[str(mirror)]["reason"]
    assert "aaaaaaaaaaaa" in by_repo[str(mirror)]["reason"]


def test_named_graph_that_will_not_answer_is_unmeasured_with_its_own_reason(
        tmp_path: Path) -> None:
    """Граф НАЗВАН и полон, а `rev-list` не ответил — третий исход, не ноль."""
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    rep = _check(
        root, mirror,
        git_runner=_git(rev_list_fails_in=[root]),
        distance_capability=_capability(),
    )
    assert rep.commits_ahead is None and rep.commits_behind is None
    assert rep.distance_repo == str(root)
    assert "НАЗВАН и полон" in rep.distance_unmeasured_reason
    assert "bad revision" in rep.distance_unmeasured_reason


def test_unparseable_counts_are_unmeasured_with_a_reason(tmp_path: Path) -> None:
    """Неразбираемый ответ — названная причина, а не молчаливый `None`.

    До ADR-1230 `except ValueError: pass` оставлял оба числа `None` БЕЗ причины:
    «не разобрали» было неотличимо от «не спрашивали» (инв. #17).
    """
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    rep = _check(
        root, mirror,
        git_runner=_git(rev_list_says="не-число\tтоже-не-число"),
        distance_capability=_capability(),
    )
    assert rep.commits_ahead is None and rep.commits_behind is None
    assert "неразбираемым" in rep.distance_unmeasured_reason


def test_one_number_instead_of_two_is_unmeasured(tmp_path: Path) -> None:
    """Одно число вместо пары — тоже НЕ ИЗМЕРЕНО, а не «ahead без behind»."""
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    rep = _check(root, mirror, git_runner=_git(rev_list_says="17"),
                 distance_capability=_capability())
    assert rep.commits_ahead is None and rep.commits_behind is None
    assert rep.distance_unmeasured_reason


# ── 3. Усечение отнимает ОДНО утверждение, а не весь отчёт (инв. #16) ───────
def test_a_shallow_clone_does_not_turn_the_whole_report_unchecked(tmp_path: Path) -> None:
    """Сверка СОДЕРЖИМОГО держится на двух вершинах и на усечённом клоне ИСПРАВНА.

    Перевести отчёт в `UNCHECKED` из-за усечения значило бы отключить
    работающего сторожа под видом починки: вопрос «это тот код, который мы
    приняли?» усечение НЕ ЗАДЕВАЕТ.
    """
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    (root / "spa_core").mkdir()
    (root / "spa_core" / "x.py").write_text("x", encoding="utf-8")

    def run(args, cwd, stdin=None):
        if args[0] == "ls-tree":
            return True, "100644 blob delivered\tspa_core/x.py"
        if args[0] == "hash-object":
            return True, "\n".join("ondisk" for x in (stdin or "").splitlines() if x)
        return _git()(args, cwd, stdin)

    rep = _check(root, mirror, git_runner=run,
                 distance_capability=_capability(shallow=[root, mirror]))
    assert rep.status == WARNING, rep.reasons
    assert rep.status != UNCHECKED
    assert rep.unchecked_reason is None
    assert rep.commits_behind is None            # отнято РОВНО расстояние
    assert any("spa_core/x.py" in r for r in rep.reasons)


# ── 4. Вопрос задаётся ВЕРШИНАМИ, а не именем ссылки ───────────────────────
def test_the_other_graph_is_asked_by_sha_never_by_ref_name(tmp_path: Path) -> None:
    """`origin/main` в зеркале есть ДРУГАЯ вершина — вопрос молча сменился бы.

    Урок ADR-1112 п. 4: имя ссылки в чужом клоне означает чужую вершину.
    """
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    seen: list = []
    _check(root, mirror,
           git_runner=_git(counts_by_repo={str(mirror): TRUE_COUNTS}, log=seen),
           distance_capability=_capability(shallow=[root]))
    asked = [k for c, k in seen if c == str(mirror) and k.startswith("rev-list")]
    assert asked, seen
    assert all("origin/main" not in k for k in asked), asked
    assert all(HEAD_SHA in k and REMOTE_SHA in k for k in asked), asked


def test_no_fetch_is_ever_issued_to_the_borrowed_graph(tmp_path: Path) -> None:
    """`git fetch` в чужом клоне ЗАПРЕЩЁН: он сдвинул бы ссылки соседям.

    Соседние читатели того же прогона (интерлок номеров ADR, строка доски,
    страж перезаписи) опираются на `refs/remotes/origin/*`. Гейт, меняющий
    ответ соседям, хуже гейта, молчащего о себе (ADR-1112 п. 4).
    """
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    seen: list = []
    check_deployment_drift(
        repo_root=root, fetch=True, clone_order=[root, mirror],
        git_runner=_git(counts_by_repo={str(mirror): TRUE_COUNTS}, log=seen),
        distance_capability=_capability(shallow=[root]))
    assert not [k for c, k in seen if c == str(mirror) and k.startswith("fetch")], seen


def test_an_empty_cat_file_answer_means_the_tip_is_present(tmp_path: Path) -> None:
    """Существование вершины спрашивается КОДОМ ВОЗВРАТА, а не выводом.

    `cat-file -e` на успехе МОЛЧИТ. Прочти дверь «пусто ⇒ объекта нет» — и
    годный граф был бы отвергнут, а расстояние объявлено НЕ ИЗМЕРЕННЫМ.
    """
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    rep = _check(root, mirror,
                 git_runner=_git(counts_by_repo={str(mirror): TRUE_COUNTS}),
                 distance_capability=_capability(shallow=[root]))
    assert rep.distance_repo == str(mirror)
    assert (rep.commits_ahead, rep.commits_behind) == (4, 3705)


# ── 5. Выбор графа ПЕЧАТАЕТСЯ читателю ─────────────────────────────────────
def test_the_summary_names_the_graph_that_answered(tmp_path: Path) -> None:
    """Число без имени графа — ровно то, что ввело в заблуждение 10.12."""
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    rep = _check(root, mirror,
                 git_runner=_git(counts_by_repo={str(mirror): TRUE_COUNTS}),
                 distance_capability=_capability(shallow=[root]))
    text = format_report_text(rep.to_dict())
    assert "3705" in text and "граф: {}".format(mirror) in text
    assert "граф отвергнут" in text and "УСЕЧЁН" in text


def test_the_summary_says_unmeasured_rather_than_dropping_the_line(tmp_path: Path) -> None:
    """Молчащая строка читалась бы как «расстояния нет», то есть как ноль."""
    root, mirror = _tree(tmp_path / "prod"), tmp_path / "mirror"
    rep = _check(root, mirror, git_runner=_git(),
                 distance_capability=_capability(shallow=[root, mirror]))
    text = format_report_text(rep.to_dict())
    assert "НЕ ИЗМЕРЕНО" in text
    assert "ни один объявленный клон не способен" in text


# ── 6. Шов ОДИН, своей копии нет ───────────────────────────────────────────
def test_the_capability_door_is_the_shared_seam_not_a_private_copy() -> None:
    """Способность клона судит `acceptance_tree_lineage.history_completeness`.

    Своя копия означала бы, что дверь пускает через себя ровно те клоны, из-за
    которых понадобилась.
    """
    import inspect

    from spa_core.monitoring import acceptance_tree_lineage as atl

    src = inspect.getsource(ddm._history_capability)
    assert "acceptance_tree_lineage import history_completeness" in src
    assert callable(atl.history_completeness)


def test_a_missing_seam_is_unmeasured_not_a_usable_clone(monkeypatch) -> None:
    """Шов НЕ ВВЕЗЁН — это НЕ ИЗМЕРЕНО с причиной, а не «граф годен».

    Установщик ОДИН и с возвратом: подмена, пережившая сцену, вредит СОСЕДУ по
    процессу (§ «СОСЕД ПО ПРОЦЕССУ», ADR-1075).
    """
    import builtins

    real_import = builtins.__import__

    def boom(name, *a, **kw):
        if name == "spa_core.monitoring.acceptance_tree_lineage":
            raise ImportError("шва нет")
        return real_import(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", boom)
    verdict = ddm._history_capability(Path("/any"))
    assert verdict["state"] == "unmeasured"
    assert "не ввезена" in verdict["reason"]


# ── 7. Контроль САМОЙ переписи класса: носитель назван ──────────────────────
def test_the_class_census_sees_this_module_as_guarded(tmp_path: Path) -> None:
    """Перепись класса обязана числить модуль СПРОСИВШИМ способность.

    До ADR-1230 `scripts/shallow_clone_door_census.py` печатал его в
    «НОСИТЕЛЬ без спроса способности» строкой `rev-list:284`. Проверка смотрит
    на сам модуль, а не на число переписи: число — замер, а не константа.
    """
    import inspect

    src = inspect.getsource(ddm)
    assert "history_completeness" in src
    assert "_commit_distance" in src
    # Прямого `rev-list --left-right` мимо двери в модуле больше нет.
    body = inspect.getsource(ddm.check_deployment_drift)
    assert "--left-right" not in body, body


# ── 8. Умолчание порядка клонов — тоже утверждение, и оно проверяется ───────
def test_the_default_clone_order_is_production_then_the_mirror(tmp_path: Path) -> None:
    """Умолчание — настоящая дверь: боевой путь зовёт её БЕЗ `clone_order`.

    Сократи умолчание до одного прод-клона — и усечённый граф снова стал бы
    единственным, кого спрашивают, а вердикт «НЕ ИЗМЕРЕНО» выглядел бы как
    добросовестный отказ. Поэтому порядок проверяется отдельно от сцен,
    которые его объявляют.
    """
    root = _tree(tmp_path / "prod")
    rep = check_deployment_drift(
        repo_root=root, fetch=False,
        git_runner=_git(counts_by_repo={str(root): SHALLOW_COUNTS,
                                        str(ddm.MIRROR_ROOT): TRUE_COUNTS}),
        distance_capability=_capability(shallow=[root]),
    )
    assert rep.distance_repo == str(ddm.MIRROR_ROOT)
    assert (rep.commits_ahead, rep.commits_behind) == (4, 3705)
    assert ddm.MIRROR_ROOT.name == "SPA_mirror"


def test_the_default_capability_is_the_real_seam(tmp_path: Path) -> None:
    """Без `distance_capability` спрашивается `_history_capability`, не «годен».

    Умолчание `None`, молча означающее «любой граф годен», было бы ровно тем
    дефектом, который закрывает ADR-1230.
    """
    root = _tree(tmp_path / "prod")
    asked: list = []

    def spy(repo):
        asked.append(str(repo))
        return {"state": "shallow", "repo": str(repo),
                "reason": "сцена объявила {} усечённым".format(repo)}

    monkeyed = ddm._history_capability
    try:
        ddm._history_capability = spy
        rep = check_deployment_drift(repo_root=root, fetch=False,
                                     clone_order=[root], git_runner=_git())
    finally:
        # Установщик с ВОЗВРАТОМ: подмена, пережившая сцену, вредит соседу.
        ddm._history_capability = monkeyed
    assert asked == [str(root)]
    assert rep.commits_behind is None
    assert "сцена объявила" in rep.distance_unmeasured_reason


# ── 9. Вердикт шва НЕ ПЕРЕВОДИТСЯ в «годен» — дыра сцены, найденная мутацией ─
@pytest.mark.parametrize("seam_state", ["shallow", "unmeasured"])
def test_the_seam_verdict_is_never_upgraded_to_usable(monkeypatch, seam_state) -> None:
    """Что сказал шов, то и доложено: «усечён» и «не измерено» НЕ становятся «полон».

    **Дыра найдена мутацией** (цикл #1395, мутация 13 ПЕРЕЖИЛА первый прогон):
    все прочие сцены описывают способность ИНЪЕКЦИЕЙ `distance_capability`, и
    ветка перевода вердикта шва не исполнялась ни одной. Подмени её на
    «complete» — и вся починка ADR-1230 стала бы пустой при зелёном наборе: это
    ровно fail-OPEN, тише красного теста и потому опаснее.

    Установщик ОДИН и с возвратом (`monkeypatch`): § «СОСЕД ПО ПРОЦЕССУ».
    """
    from spa_core.monitoring import acceptance_tree_lineage as atl

    monkeypatch.setattr(atl, "history_completeness",
                        lambda repo: {"state": seam_state,
                                      "reason": "шов сказал: {}".format(seam_state),
                                      "reachable_from_head": 443})
    verdict = ddm._history_capability(Path("/any/clone"))
    assert verdict["state"] == seam_state
    assert verdict["state"] != "complete"
    # Причина шва ДОНЕСЕНА, а не заменена своей: иначе читатель узнал бы род
    # отказа и не узнал бы его причину (класс ADR-1221).
    assert "шов сказал: {}".format(seam_state) in verdict["reason"]
    assert "глубиной клона" in verdict["reason"]


def test_a_complete_seam_verdict_carries_the_reach(monkeypatch) -> None:
    """Обратная половина: «полон» проходит и несёт достижимость.

    Без неё проверка выше была бы выполнима ответом «всегда не полон», то есть
    дверь отказывала бы ВСЕГДА и класс выглядел бы закрытым.
    """
    from spa_core.monitoring import acceptance_tree_lineage as atl

    monkeypatch.setattr(atl, "history_completeness",
                        lambda repo: {"state": "complete", "reachable_from_head": 28621})
    verdict = ddm._history_capability(Path("/any/clone"))
    assert verdict["state"] == "complete"
    assert verdict["reachable_from_head"] == 28621
    assert "reason" not in verdict


def test_a_seam_that_raises_is_unmeasured_not_usable(monkeypatch) -> None:
    """Шов ввезён, но УПАЛ — тоже НЕ ИЗМЕРЕНО, и причина своя."""
    from spa_core.monitoring import acceptance_tree_lineage as atl

    def boom(repo):
        raise RuntimeError("граф не прочитан")

    monkeypatch.setattr(atl, "history_completeness", boom)
    verdict = ddm._history_capability(Path("/any/clone"))
    assert verdict["state"] == "unmeasured"
    assert "не ответила" in verdict["reason"] and "граф не прочитан" in verdict["reason"]
