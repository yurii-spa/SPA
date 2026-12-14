#!/usr/bin/env python3
# FROZEN-DATE-OK: injected-clock — якорь NOW передаётся аргументом в MCInputs(now=, mirror_synced_at=)
# и в release_feed(inp, NOW, ...); обе стороны сравнения свежести закреплены, стенных часов сцена не
# читает ни одной веткой.
"""Пульт владельца судит «коммит в проде» историей СПОСОБНОГО клона (ADR-1268).

Предмет. `mission_control.release_feed` делит `IN_PROD_TREE` от `ON_MAIN` РОВНО одним
вопросом: «содержится ли коммит в вершине, на которую синхронизирован прод». До ADR-1268
вопрос задавался прод-клону первым, а цикл ломался на первом ответе, НЕ равном `None`:

    for root in (Path(inp.repo), Path(inp.mirror)):
        contains = _is_ancestor(root, c["full"], prod)
        if contains is not None:
            break

Прод-клон УСЕЧЁН (замер 14.12: `--is-shallow-repository` = `true`, **12** границ, от
`origin/main` достижимо **347** коммитов против **28 704** в полном зеркале), а уверенно
ЛОЖНЫЙ ответ — тоже не `None`. Поэтому второй клон не спрашивался НИКОГДА.

Цена ИЗМЕРЕНА дифференциально, на живом входе (та же вершина, те же коммиты, та же дверь,
два клона): на окне 600 коммитов `origin/main` из **305** вердиктов о синхронизируемых
путях **112 ВЫДУМАНЫ** — `False` там, где полный граф отвечает `True`, — и прод-клон не
сказал «не знаю» НИ РАЗУ. После правки: 305 сошлись, выдумано **0**. На окне 48 ч (вход
сегодняшнего прогона пульта) выдумано **0**, и это свойство ДНЯ, а не класса.

**Сцена — настоящий git, и форма её выбрана ЗАМЕРОМ, а не удобством.** Усечённый клон,
у которого объекта НЕТ ВОВСЕ, отвечает честным «не знаю» (`rc=128` ⇒ `None`), и прежний
цикл дошёл бы до зеркала — то есть мутация «снять вопрос о способности» на такой сцене
ВЫЖИЛА БЫ. Предмет класса несёт только форма живого прод-клона: `clone --depth=1`, а
затем ПРИЦЕЛЬНЫЙ `fetch --depth=1 <sha>` — объект ПРИСУТСТВУЕТ, но от вершины
НЕДОСТИЖИМ, и `merge-base --is-ancestor` отвечает кодом **1** там, где полный клон
отвечает **0**. Предпосылка мерится ТАМ, ГДЕ ДЕРЖИТСЯ (см. `scene`), и её срыв — громкий
отказ, а не скип.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from spa_core.studio_os import mission_control as mc

#: якорь сцены: передаётся ВХОДОМ в обе стороны каждого сравнения свежести
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)

_ENV = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True,
                          text=True, env=_ENV)


class Scene:
    """Усечённый клон с ПРИСУТСТВУЮЩИМ, но НЕДОСТИЖИМЫМ предком — рядом с полным."""

    def __init__(self, box: Path):
        self.box = box
        up = box / "upstream"
        (up / "spa_core").mkdir(parents=True)
        steps = [_git(box, "init", "-q", "-b", "main", str(up))]
        for i in range(8):
            (up / "spa_core" / f"f{i}.py").write_text(str(i), encoding="utf-8")
            steps += [_git(up, "add", "-A"), _git(up, "commit", "-q", "-m", f"c{i}")]
        self.deep = _git(up, "rev-parse", "HEAD~6").stdout.strip()
        self.tip = _git(up, "rev-parse", "HEAD").stdout.strip()
        steps += [_git(up, "checkout", "-q", "-b", "side", self.deep)]
        (up / "spa_core" / "side.py").write_text("side", encoding="utf-8")
        steps += [_git(up, "add", "-A"), _git(up, "commit", "-q", "-m", "боковая")]
        self.side = _git(up, "rev-parse", "HEAD").stdout.strip()
        steps += [_git(up, "checkout", "-q", "main")]
        self.cut, self.cut2, self.full = box / "cut", box / "cut2", box / "full"
        for dst in (self.cut, self.cut2):
            steps += [_git(box, "clone", "-q", "--depth=1", "-b", "main",
                           f"file://{up}", str(dst)),
                      _git(dst, "fetch", "-q", "--depth=1", "origin", self.deep)]
        steps += [_git(box, "clone", "-q", "--no-single-branch", "-b", "main",
                       f"file://{up}", str(self.full)),
                  _git(self.full, "fetch", "-q", "origin",
                       "side:refs/remotes/origin/side")]
        bad = [s for s in steps if s.returncode != 0]
        assert not bad, f"сцена не поднялась: rc={bad[0].returncode} {bad[0].stderr[:200]}"
        self.nowhere = box / "__no_such_mirror__"

    # предпосылки мерятся ТАМ, ГДЕ ДЕРЖАТСЯ: не обеспечил — падай ГРОМКО, а не скипай
    def assert_premise(self):
        assert _git(self.cut, "rev-parse", "--is-shallow-repository").stdout.strip() == "true"
        assert _git(self.full, "rev-parse", "--is-shallow-repository").stdout.strip() == "false"
        assert _git(self.cut, "cat-file", "-e", f"{self.deep}^{{commit}}").returncode == 0, \
            "объекта нет в усечённом клоне — он дал бы честное «не знаю», предмета в сцене нет"
        assert _git(self.cut, "merge-base", "--is-ancestor", self.deep, self.tip).returncode == 1, \
            "усечённый клон не ответил «не предок» кодом 1 — выдуманного вердикта в сцене нет"
        assert _git(self.full, "merge-base", "--is-ancestor", self.deep, self.tip).returncode == 0
        assert _git(self.full, "merge-base", "--is-ancestor", self.side, self.tip).returncode == 1

    def feed(self, *shas):
        rows = [{"sha": s[:9], "full": s, "at": NOW.isoformat(),
                 "subject": f"цикл #1 (ADR-999): правка {s[:7]}", "co_author": "",
                 "files": ["spa_core/x.py"]} for s in shas]
        return lambda hours=48: rows

    def run(self, repo, mirror, *shas, tip=None, cs=None):
        inp = mc.MCInputs(repo=Path(repo), mirror=Path(mirror), now=NOW,
                          measure_host=True, git_log=self.feed(*shas),
                          mirror_synced_at=NOW)
        return mc.release_feed(inp, NOW, cs if cs is not None else
                               {"result": "IN_SYNC", "origin_main": tip or self.tip})


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    if not shutil.which("git"):                      # ТРЕТИЙ исход, названный вслух
        pytest.fail("`git` не найден в PATH — сцена есть НАСТОЯЩИЙ git, подменить нечем")
    s = Scene(tmp_path_factory.mktemp("mc_hist"))
    s.assert_premise()
    return s


def _only(section):
    items = section.get("items") or []
    assert len(items) == 1, items
    return items[0]


# ── положительный контроль: ровно та авария, из-за которой правка написана ──────────────
def test_unreachable_ancestor_is_in_prod_tree_not_on_main(scene):
    """112 из 305 вердиктов на живом входе были именно этой строкой."""
    sec = scene.run(scene.cut, scene.full, scene.deep)
    assert _only(sec)["release"] == "IN_PROD_TREE"


def test_the_chosen_clone_is_printed_and_the_refused_one_is_named(scene):
    sec = scene.run(scene.cut, scene.full, scene.deep)
    assert sec["history_graph"] == scene.full.name
    note = sec["history_graph_note"]
    assert scene.cut.name in note and "shallow" in note.lower()


def test_the_truncated_clone_alone_answers_wrongly_and_confidently(scene):
    """Почему цикл «пока не None» не доходил до зеркала — замер, а не рассуждение."""
    assert mc._is_ancestor(scene.cut, scene.deep, scene.tip) is False     # уверенно ЛОЖНО
    assert mc._is_ancestor(scene.full, scene.deep, scene.tip) is True


# ── третий исход: ни одного способного клона (инв. #17) ────────────────────────────────
def test_no_capable_clone_is_a_named_third_outcome(scene):
    sec = scene.run(scene.cut, scene.cut2, scene.deep)
    assert _only(sec)["release"] == "PRODUCTION_UNKNOWN"
    assert sec["history_graph"] is None
    assert sec["history_graph_note"].strip()


def test_missing_seam_is_unmeasured_not_clean(scene, monkeypatch):
    """«Шва нет» обязано быть НЕ ИЗМЕРЕНО, а не молчаливым возвратом к усечённому клону."""
    import builtins
    real = builtins.__import__

    def boom(name, *a, **kw):
        if name == "spa_core.owner_queue.origin_view":
            raise ImportError("шва нет")
        return real(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", boom)
    graph, why = mc._history_graph(mc.MCInputs(repo=scene.cut, mirror=scene.full),
                                   scene.tip)
    assert graph is None and "not importable" in why


# ── обратная половина: дверь спрашивает СПОСОБНОСТЬ, а не «берёт зеркало» ───────────────
def test_a_full_production_clone_is_chosen_first_without_any_mirror(scene):
    sec = scene.run(scene.full, scene.nowhere, scene.deep)
    assert _only(sec)["release"] == "IN_PROD_TREE"
    assert sec["history_graph"] == scene.full.name


# ── настоящий отрицательный: дверь обязана РАЗЛИЧАТЬ ───────────────────────────────────
def test_a_side_branch_commit_stays_on_main(scene):
    sec = scene.run(scene.cut, scene.full, scene.side)
    assert _only(sec)["release"] == "ON_MAIN"


# ── форма ответа: модель пульта не несёт абсолютных путей ──────────────────────────────
def test_the_printed_choice_leaks_no_local_path(scene):
    for sec in (scene.run(scene.cut, scene.full, scene.deep),
                scene.run(scene.cut, scene.cut2, scene.deep)):
        blob = f"{sec['history_graph']} {sec['history_graph_note']}"
        for leak in ("/Users/", "/private/", str(Path.home())):
            assert leak not in blob, (leak, blob)


# ── одна дверь, а не вторая копия правила ──────────────────────────────────────────────
def test_the_capability_rule_has_no_second_copy_here():
    """«Своя ли копия двери» мерится ЗОВАМИ, а не прозой: ни один аргумент git-зова
    этого модуля не спрашивает усечённость сам."""
    import ast

    src = Path(mc.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    literals = {n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert "--is-shallow-repository" not in literals, \
        "вторая копия правила о способности графа — ей есть где разойтись с дверью"
    # и дверь действительно ТА: сверять можно только тождеством объекта
    from spa_core.owner_queue import origin_view
    graph, _ = mc._history_graph(mc.MCInputs(repo=Path(mc.REPO), mirror=Path(mc.REPO)),
                                 "0" * 40)
    assert graph is None                      # «0»*40 не коммит ⇒ третий исход, не вердикт
    assert callable(origin_view.pick_history_clone)


def test_containment_is_not_asked_when_the_host_is_not_measured(scene):
    """measure_host=False — прежний контракт не тронут ни байтом."""
    inp = mc.MCInputs(repo=scene.cut, mirror=scene.full, now=NOW, measure_host=False,
                      git_log=scene.feed(scene.deep), mirror_synced_at=NOW)
    sec = mc.release_feed(inp, NOW, {"result": "IN_SYNC", "origin_main": scene.tip})
    assert _only(sec)["release"] == "PRODUCTION_UNKNOWN"
    assert sec["history_graph"] is None


def test_files_unknown_is_not_measured_never_in_prod_tree(scene):
    """ТРЕТЬЕ состояние `synced`: лента не назвала файлов ВОВСЕ (`files=None`).

    «Возит ли это код-синк» тогда НЕ ИЗМЕРЕНО, и ярлык обязан остаться
    `PRODUCTION_UNKNOWN`. Сцена добавлена потому, что без неё мутация «спрашивать
    принадлежность независимо от `synced`» ВЫЖИВАЕТ: на `docs/`-коммите ярлык всё равно
    `NOT_APPLICABLE` (ветка `synced is False` стои́т выше), а вот на НЕИЗВЕСТНЫХ файлах
    она превращает «не измерено» в уверенное `IN_PROD_TREE` (инв. #17).
    """
    inp = mc.MCInputs(repo=scene.cut, mirror=scene.full, now=NOW, measure_host=True,
                      mirror_synced_at=NOW,
                      git_log=lambda hours=48: [{"sha": scene.deep[:9], "full": scene.deep,
                                                 "at": NOW.isoformat(), "subject": "цикл #1 x",
                                                 "co_author": "", "files": None}])
    sec = mc.release_feed(inp, NOW, {"result": "IN_SYNC", "origin_main": scene.tip})
    assert _only(sec)["release"] == "PRODUCTION_UNKNOWN"


def test_a_commit_the_chosen_clone_does_not_know_is_not_measured(scene):
    """СПОСОБНЫЙ клон может не знать ИМЕННО ЭТОГО коммита — и это третий исход.

    `merge-base --is-ancestor` отвечает кодом **128** («не валидное имя объекта»), а не 1.
    Сцена добавлена потому, что без неё мутация «`_is_ancestor` возвращает
    `r.returncode == 0`» ВЫЖИВАЕТ: на двух прежних сценах коды ровно 0 и 1, и потеря
    третьего исхода там неразличима. Здесь она превращает «не знаю» в уверенное
    `ON_MAIN` — «до прода не доехал», сказанное о коммите, о котором не спросили ничего.
    """
    unknown = "a" * 40
    assert mc._is_ancestor(scene.full, unknown, scene.tip) is None
    inp = mc.MCInputs(repo=scene.full, mirror=scene.nowhere, now=NOW, measure_host=True,
                      mirror_synced_at=NOW,
                      git_log=lambda hours=48: [{"sha": unknown[:9], "full": unknown,
                                                 "at": NOW.isoformat(), "subject": "цикл #1 x",
                                                 "co_author": "", "files": ["spa_core/x.py"]}])
    sec = mc.release_feed(inp, NOW, {"result": "IN_SYNC", "origin_main": scene.tip})
    assert _only(sec)["release"] == "PRODUCTION_UNKNOWN"


def test_a_docs_commit_is_never_asked_about_at_all(scene):
    """NOT_APPLICABLE живёт ВЫШЕ вопроса об истории: код-синк docs/ не возит."""
    inp = mc.MCInputs(repo=scene.cut, mirror=scene.full, now=NOW, measure_host=True,
                      mirror_synced_at=NOW,
                      git_log=lambda hours=48: [{"sha": scene.deep[:9], "full": scene.deep,
                                                 "at": NOW.isoformat(), "subject": "docs: x",
                                                 "co_author": "", "files": ["docs/x.md"]}])
    sec = mc.release_feed(inp, NOW, {"result": "IN_SYNC", "origin_main": scene.tip})
    assert _only(sec)["release"] == "NOT_APPLICABLE"
