"""Уборщик: история ПУТИ спрашивается у клона, СПОСОБНОГО ответить (ADR-1241).

**Вторая дверь усечения в `scripts/reap_stale_worktrees.py`.** ADR-1240 закрыл первую —
«сколько у дерева своих коммитов». Эта спрашивала историю ПУТИ в СВОЁМ клоне
(`classify_path` → `_origin_blob_history` → `git log --raw <база> -- <путь>`) и вопроса
«а способен ли этот клон ответить» не задавала НИ ОДНОГО: на усечённом графе `git log`
отвечает кодом 0 и без единого предупреждения.

Замер 2026-12-11 (цикл #1409, ЖИВЫЕ клоны, один и тот же путь
`scripts/reap_stale_worktrees.py`, одна и та же ссылка `origin/main`):

======================================  ==========================
клон                                    версий пути в истории
======================================  ==========================
``~/Documents/SPA_Claude`` (усечён)      **2**
``~/Documents/SPA_mirror`` (полный)      **10**
======================================  ==========================

Восемь из десяти исторических блобов усечённому клону не видны ⇒ содержимое, которое В
ИСТОРИИ ЕСТЬ, получало вердикт `unique` («содержимого нет в истории базы») и дерево
ОСТАВАЛОСЬ. Ошибка идёт в безопасную сторону, но это ВТОРОЙ вклад в тот же тупик: диск
17 Gi из 460, гейт допуска тяжёлых работ ADR-551 отказывает при < 20 GB, и у цикла #1407
он так ЗАБРАЛ измерение.

Каждая проверка здесь — положительный контроль на НАСТОЯЩЕМ git: усечённый клон делается
`git clone --depth=1`, полный — он же без флага, и ни одна сцена не подменяет сам вопрос
«усечён ли клон» (дверь ADR-918 отвечает о настоящем графе). Имя ветки — ВХОД сцены
(`git init -b main`, § «GIT-ОКРУЖЕНИЕ» в `.claude/rules/deployment.md`); дат в фикстурах
нет ни одной.
"""
from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import reap_stale_worktrees as R  # noqa: E402

DOOR_SRC = (ROOT / "scripts" / "reap_stale_worktrees.py").read_text(encoding="utf-8")


def _run(cwd, *args):
    env = dict(os.environ)
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
    p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env)
    assert p.returncode == 0, f"git {args} -> {p.returncode}: {p.stderr}"
    return p.stdout


REL = "scripts/thing.py"
#: Содержимое ПЕРВОЙ версии пути: она есть в истории базы и НЕ видна усечённому клону.
#: Ровно та авария, из-за которой дверь понадобилась.
BURIED = "v1 — эта версия лежит глубоко в истории базы\n"


@pytest.fixture
def clones(tmp_path):
    """(усечённый клон, ПОЛНЫЙ клон, список версий пути) на НАСТОЯЩЕМ git.

    В истории базы у пути ЧЕТЫРЕ версии. Усечённый клон (`--depth=1`) видит одну —
    последнюю; остальные три для него не существуют, и `git log` об этом молчит.
    """
    upstream = tmp_path / "upstream"
    upstream.mkdir()
    _run(tmp_path, "init", "-b", "main", str(upstream))
    (upstream / "scripts").mkdir()
    bodies = [BURIED, "v2\n", "v3\n", "v4 — вершина\n"]
    for body in bodies:
        (upstream / REL).write_text(body, encoding="utf-8")
        _run(upstream, "add", REL)
        _run(upstream, "commit", "-m", f"touch {REL}")

    shallow = tmp_path / "shallow"
    _run(tmp_path, "clone", "--depth=1", "-b", "main", f"file://{upstream}", str(shallow))
    full = tmp_path / "full"
    _run(tmp_path, "clone", "-b", "main", f"file://{upstream}", str(full))
    return shallow, full, bodies


def _blob(repo, body):
    """blob-хеш содержимого — тем же способом, которым его считает сам уборщик."""
    tmp = Path(repo) / ".probe_blob"
    tmp.write_text(body, encoding="utf-8")
    try:
        return R._blob_sha(tmp)
    finally:
        tmp.unlink()


# --------------------------------------------------------------------------------------
# 1. САМА АВАРИЯ, в обе стороны
# --------------------------------------------------------------------------------------

def test_the_shallow_clone_hides_versions_that_the_full_clone_names(clones):
    """Положительный контроль двери: 1 версия против 4 на ОДНОМ пути и ОДНОЙ ссылке."""
    shallow, full, bodies = clones
    assert R.graph_capability(str(shallow))["state"] == "shallow"
    assert R.graph_capability(str(full))["state"] == "complete"

    buried = _blob(shallow, BURIED)
    blind = R._origin_blob_history(str(shallow), "origin/main", REL, want=buried,
                                   mirrors=())
    assert blind.state == "unmeasured", (
        "усечённый клон без названного полного обязан ответить ТРЕТЬИМ исходом: "
        f"получено {blind.state!r}, версий {len(blind)}")

    seen = R._origin_blob_history(str(shallow), "origin/main", REL,
                                  want=buried, mirrors=(str(full),))
    assert seen.state == "measured"
    assert len(seen) == len(bodies), (
        f"история прочитана не полностью: {len(seen)} из {len(bodies)} версий")
    assert seen.source["answered_by"] == str(full)
    assert seen.source["own_lower_bound"] == 1, (
        "своё число обязано остаться рядом НИЖНЕЙ границей: "
        f"{seen.source.get('own_lower_bound')!r}")


def test_buried_content_is_delivered_only_because_the_full_clone_was_named(clones):
    """Тот же путь, тот же blob: с названным клоном — `delivered`, без него — НЕ `unique`.

    Дифференциал в ОБЕ стороны. Без шва вердикт был `unique` («содержимого нет в истории»)
    — утверждение о БАЙТАХ, сделанное клоном, который этих байтов не видел.
    """
    shallow, full, _ = clones
    (shallow / REL).write_text(BURIED, encoding="utf-8")
    head = _run(shallow, "rev-parse", "HEAD").strip()

    state, why = R.classify_path(str(shallow), "origin/main", head, str(shallow), REL,
                                 mirrors=(str(full),))
    assert state == R.DELIVERED, f"{state!r}: {why}"
    assert str(full) in why, f"ВЫБОР клона не напечатан: {why}"

    blind_state, blind_why = R.classify_path(str(shallow), "origin/main", head,
                                             str(shallow), REL, mirrors=())
    assert blind_state is None, (
        f"без названного полного клона вердикт обязан быть НЕ ИЗМЕРЕН, а не {blind_state!r}: "
        f"{blind_why}")
    assert blind_state != R.UNIQUE
    assert "НИЖНЯЯ ГРАНИЦА" in blind_why, (
        f"причина обязана назвать род границы своего числа: {blind_why}")


def test_a_verdict_is_not_shifted_toward_reaping(clones):
    """`delivered` остаётся утверждением О БАЙТАХ: чужого содержимого шов не оправдывает."""
    shallow, full, _ = clones
    (shallow / REL).write_text("этого содержимого нет ни в одной версии базы\n",
                               encoding="utf-8")
    head = _run(shallow, "rev-parse", "HEAD").strip()
    state, why = R.classify_path(str(shallow), "origin/main", head, str(shallow), REL,
                                 mirrors=(str(full),))
    assert state == R.UNIQUE, f"{state!r}: {why}"
    assert str(full) in why, f"ГДЕ искали — часть отрицательного вердикта: {why}"


# --------------------------------------------------------------------------------------
# 2. ТРИ ИСХОДА РАЗЛИЧИМЫ (инв. #17)
# --------------------------------------------------------------------------------------

def test_an_empty_measured_history_is_not_the_same_as_unmeasured(clones):
    """«Версий у пути нет» — ЗАМЕР, и склеить его с «клон не ответил» запрещено."""
    _shallow, full, _ = clones
    empty = R._origin_blob_history(str(full), "origin/main", "scripts/never_existed.py",
                                   want="0" * 40, mirrors=())
    assert empty.state == "measured", empty.reason
    assert len(empty) == 0
    assert empty.reason is None


def test_unmeasured_always_names_its_cause(clones):
    """Третий исход без причины неотличим от отговорки."""
    shallow, _full, _ = clones
    for kw, what in (
            ({"mirrors": ()}, "полного клона не назвали"),
            ({"mirrors": (), "capability": lambda _r: {"state": "весёлый"}},
             "дверь вернула не тот род"),
            ({"mirrors": (), "capability": lambda _r: {"state": "shallow",
                                                       "reason": "усечён"},
              "lineage": lambda *_a, **_k: "не словарь"}, "дверь выбора вернула не словарь"),
    ):
        got = R._origin_blob_history(str(shallow), "origin/main", REL,
                                     want="0" * 40, **kw)
        assert got.state == "unmeasured", f"{what}: {got.state!r}"
        assert str(got.reason or "").strip(), f"{what}: причина не названа"
        assert isinstance(got.source, dict) and got.source, f"{what}: источник не назван"


def test_a_wrong_kind_from_the_capability_door_does_not_reach_for_a_mirror(clones):
    """Род ответа не опознан ⇒ чужой клон НЕ спрашивается: это не основание."""
    shallow, full, _ = clones
    asked = []
    got = R._origin_blob_history(
        str(shallow), "origin/main", REL, want="0" * 40,
        capability=lambda _r: ["не тот род"],
        lineage=lambda *a, **k: asked.append(a) or {"state": "measured", "repo": str(full)},
        mirrors=(str(full),))
    assert got.state == "unmeasured"
    assert asked == [], "дверь выбора клона была позвана на неопознанном роде ответа"
    assert got.source.get("state") == "not_asked"


def test_own_git_log_failure_is_measured_not_silent(tmp_path):
    """`git log` не отработал ⇒ `unmeasured` с причиной, а не пустая история."""
    bare = tmp_path / "nogit"
    bare.mkdir()
    got = R._origin_blob_history(str(bare), "origin/main", REL, want="0" * 40)
    assert got.state == "unmeasured"
    assert "git log" in (got.reason or "")
    assert got.source.get("state") == "not_asked"


def test_a_named_clone_that_cannot_answer_is_named_in_the_cause(clones):
    """Клон НАЗВАН, но на `git log` не ответил — это его собственная причина."""
    shallow, full, _ = clones
    broken = str(tmp := Path(full).parent / "broken")
    tmp.mkdir()
    got = R._origin_blob_history(
        str(shallow), "origin/main", REL, want="0" * 40,
        lineage=lambda *_a, **_k: {"state": "measured", "repo": broken, "rejected": []},
        mirrors=(broken,))
    assert got.state == "unmeasured"
    assert broken in (got.reason or "")
    assert got.source.get("state") == "unmeasured"


def test_an_unresolvable_base_is_measured_as_such(clones):
    """База не разрешилась в sha ⇒ спрашивать чужой клон НЕЧЕМ, и это сказано."""
    shallow, full, _ = clones
    got = R._origin_blob_history(str(shallow), "origin/nosuchbranch", REL,
                                 want="0" * 40, mirrors=(str(full),))
    assert got.state == "unmeasured"
    assert str(got.reason or "").strip()


# --------------------------------------------------------------------------------------
# 3. ЦЕНА ВОПРОСА: ошибка однонаправленна, и на этом стои́т экономия
# --------------------------------------------------------------------------------------

def test_a_blob_found_in_the_own_clone_does_not_cost_a_foreign_question(clones):
    """Усечение способно СКРЫТЬ версию, но не ВЫДУМАТЬ ⇒ чужой клон не спрашивается."""
    shallow, full, bodies = clones
    asked = []
    got = R._origin_blob_history(
        str(shallow), "origin/main", REL, want=_blob(shallow, bodies[-1]),
        lineage=lambda *a, **k: asked.append(a) or {"state": "measured", "repo": str(full)},
        mirrors=(str(full),))
    assert got.state == "measured"
    assert asked == [], "чужой клон спрошен там, где ответ уже был"
    assert got.source.get("state") == "not_asked"
    assert "СКРЫТЬ" in (got.source.get("reason") or "")


def test_nothing_to_look_for_does_not_cost_a_foreign_question(clones):
    """`want is None` ⇒ членство ложно при любой истории, вердикт от неё не зависит."""
    shallow, full, _ = clones
    asked = []
    got = R._origin_blob_history(
        str(shallow), "origin/main", REL, want=None,
        lineage=lambda *a, **k: asked.append(a) or {"state": "measured", "repo": str(full)},
        mirrors=(str(full),))
    assert got.state == "measured"
    assert asked == []
    assert got.source.get("state") == "not_asked"
    assert str(got.source.get("reason") or "").strip()


def test_a_complete_own_clone_answers_itself(clones):
    """Полный свой клон — замер, и ВЫБОР печатается тоже (`own`)."""
    _shallow, full, bodies = clones
    asked = []
    got = R._origin_blob_history(
        str(full), "origin/main", REL, want="0" * 40,
        lineage=lambda *a, **k: asked.append(a) or {"state": "measured", "repo": "x"},
        mirrors=("x",))
    assert got.state == "measured"
    assert len(got) == len(bodies)
    assert asked == []
    assert got.source.get("own") is True
    assert got.source.get("repo") == str(full)
    assert "answered_by" not in got.source


# --------------------------------------------------------------------------------------
# 4. ДВЕРЬ ВЫБОРА КЛОНА — вопрос БЕЗ вершины дерева законен, пустая строка НЕТ
# --------------------------------------------------------------------------------------

def test_lineage_source_accepts_a_question_without_a_tree_tip(clones):
    """История пути спрашивается от ОДНОЙ базы: вершины в этом вопросе нет ни одним концом."""
    _shallow, full, _ = clones
    base = _run(full, "rev-parse", "HEAD").strip()
    asked = []

    def spy(cwd, *args):
        asked.append((str(cwd), args))
        return R._git(cwd, *args)

    out = R.lineage_source((str(full),), base, None, git=spy)
    assert out["state"] == "measured", out
    assert out["repo"] == str(full)
    tips = [a for _c, a in asked if a[:2] == ("cat-file", "-e")]
    assert len(tips) == 1, f"про вершину, которой в вопросе нет, спрошено лишнее: {tips}"


def test_lineage_source_still_refuses_an_unresolved_tip(clones):
    """Пустая строка ≠ `None`: вершина ПОДРАЗУМЕВАЛАСЬ и не разрешилась ⇒ отказ."""
    _shallow, full, _ = clones
    base = _run(full, "rev-parse", "HEAD").strip()
    out = R.lineage_source((str(full),), base, "", git=R._git)
    assert out["state"] == "unmeasured"
    assert "вершина" in (out["reason"] or "").lower()


def test_lineage_source_still_refuses_a_missing_base(clones):
    _shallow, full, _ = clones
    out = R.lineage_source((str(full),), "", None, git=R._git)
    assert out["state"] == "unmeasured"
    assert "база" in (out["reason"] or "").lower()


# --------------------------------------------------------------------------------------
# 5. ПРОВОДКА — меряется AST, а не чтением глазами
# --------------------------------------------------------------------------------------

def _fn(name):
    tree = ast.parse(DOOR_SRC)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    raise AssertionError(f"функции {name} в двери нет")


def test_the_door_never_fetches(clones):
    """`git fetch` сдвинул бы ссылки, на которые в том же прогоне опираются соседи."""
    verbs = {a.value for n in ast.walk(_fn("_origin_blob_history"))
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "git"
             for a in n.args[1:2] if isinstance(a, ast.Constant)}
    assert "fetch" not in verbs, f"дверь зовёт `git fetch`: глаголы {sorted(verbs)}"
    assert verbs <= {"log", "rev-parse"}, f"лишние глаголы у двери: {sorted(verbs)}"


def test_both_reads_go_through_the_one_parse_door():
    """Своей копии разбора `--raw` у чужого клона нет: разойдись она — дверь пускала бы
    через себя ровно те версии, из-за которых понадобилась."""
    body = _fn("_origin_blob_history")
    calls = [n for n in ast.walk(body) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name) and n.func.id == "_raw_blobs"]
    assert len(calls) == 2, f"разбор идёт не ЕДИНСТВЕННОЙ дверью: зовов {len(calls)}"
    assert not [n for n in ast.walk(body)
                if isinstance(n, ast.Attribute) and n.attr == "startswith"], (
        "в двери остался свой разбор вывода `--raw`")


def test_capability_is_asked_through_the_single_door():
    """Своего `rev-parse --is-shallow-repository` у двери нет (порядок ADR-1232 п. 3)."""
    body = _fn("_origin_blob_history")
    for node in ast.walk(body):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert "is-shallow" not in node.value, (
                "дверь спрашивает усечение САМА — это вторая копия вопроса")
    names = {n.func.id for n in ast.walk(body)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "capability" in names, "дверь способности клона не зовётся вовсе"


def test_the_path_verdict_threads_the_declared_mirrors():
    """`inspect` обязан довезти объявленные клоны до пофайлового вердикта."""
    for node in ast.walk(_fn("inspect")):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "classify_path"):
            assert "mirrors" in {kw.arg for kw in node.keywords}, (
                "classify_path зовётся без `mirrors` — объявленный полный клон до двери "
                "не доезжает, и шов существует вхолостую")
            return
    raise AssertionError("`inspect` не зовёт classify_path")


# --------------------------------------------------------------------------------------
# 6. ПАМЯТЬ ПРОГОНА — цена, которую ADR-1225 назвал НЕ ИЗМЕРЕННОЙ
# --------------------------------------------------------------------------------------

def test_the_run_memo_does_not_change_the_answer(clones):
    """Память ВПРАВЕ убрать повторный вопрос и НЕ ВПРАВЕ изменить ответ."""
    shallow, full, bodies = clones
    buried = _blob(shallow, BURIED)
    cold = R._origin_blob_history(str(shallow), "origin/main", REL, want=buried,
                                  mirrors=(str(full),), memo={})
    warm_memo: dict = {}
    first = R._origin_blob_history(str(shallow), "origin/main", REL, want=buried,
                                   mirrors=(str(full),), memo=warm_memo)
    second = R._origin_blob_history(str(shallow), "origin/main", REL, want=buried,
                                    mirrors=(str(full),), memo=warm_memo)
    assert cold == first == second == set(cold), "память изменила ОТВЕТ"
    assert first.state == second.state == "measured"
    assert second.source["answered_by"] == str(full)


def test_the_second_identical_question_costs_no_git_call(clones):
    """Повтор вопроса о ТОМ ЖЕ пути у ТОГО ЖЕ клона не стоит ни одного зова git."""
    shallow, full, _ = clones
    buried = _blob(shallow, BURIED)
    calls = []

    def spy(cwd, *args):
        calls.append((str(cwd), args[0]))
        return R._git(cwd, *args)

    memo: dict = {}
    R._origin_blob_history(str(shallow), "origin/main", REL, want=buried, git=spy,
                           mirrors=(str(full),), memo=memo)
    first = len(calls)
    R._origin_blob_history(str(shallow), "origin/main", REL, want=buried, git=spy,
                           mirrors=(str(full),), memo=memo)
    # Свой клон спрашивается ВСЕГДА (его ответ — половина объединения и он дёшев на
    # усечённом графе); экономится ровно чужой вопрос и вопрос «кто отвечает».
    assert len(calls) - first == 1, (
        f"повтор стоил {len(calls) - first} зов(ов) git вместо одного (своего): "
        f"{calls[first:]}")


def test_a_different_set_of_declared_clones_is_a_different_question(clones):
    """Ключ без `mirrors` склеил бы «полный клон НЕ назван» с «назван»."""
    shallow, full, _ = clones
    buried = _blob(shallow, BURIED)
    memo: dict = {}
    blind = R._origin_blob_history(str(shallow), "origin/main", REL, want=buried,
                                   mirrors=(), memo=memo)
    named = R._origin_blob_history(str(shallow), "origin/main", REL, want=buried,
                                   mirrors=(str(full),), memo=memo)
    assert blind.state == "unmeasured" and named.state == "measured", (
        f"память склеила два РАЗНЫХ вопроса: {blind.state!r} / {named.state!r}")


def test_the_carrier_keeps_set_equality():
    """Зовущий спрашивает это множеством (`sha in history`) — форма не менялась."""
    h = R.PathHistory({"a", "b"}, source={"repo": "x"})
    assert h == {"a", "b"} and "a" in h and len(h) == 2
    assert h.state == "measured" and h.reason is None
