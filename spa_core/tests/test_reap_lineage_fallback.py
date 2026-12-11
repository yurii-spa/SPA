"""Уборщик спрашивает ПОЛНЫЙ клон, когда свой усечён (ADR-1240) — и ВЫБОР ПЕЧАТАЕТСЯ.

ADR-1234 закрыл fail-OPEN: на усечённом графе `rev-list base..HEAD` рождает коммиты, которых
нет, и уборщик перестал выдавать это число за работу дерева. Отказ верен — и он же оказался
второй половиной ТУПИКА: прод-клон и КАЖДЫЙ его worktree усечены ВСЕГДА, поэтому КАЖДОЕ дерево
с ненулевым `base..HEAD` получало «НЕ ИЗМЕРЕНО» и ОСТАВАЛОСЬ. Замер #1407 своим зовом: 18 Gi
свободно из 460, `git worktree list` — 168 регистраций, деревья мёртвых сессий копятся, а гейт
допуска тяжёлых работ (ADR-551) при 17,8 GB < 20 GB в том же цикле ЗАБЛОКИРОВАЛ измерение.

Шов для этого уже существовал (ADR-918, `history_completeness` / `pick_lineage_repo`): шаг 0a
им спрашивает ПОЛНОЕ зеркало и ПЕЧАТАЕТ выбор клона. Уборщику он не был ввезён.

**Положительный контроль с ЖИВОЙ поверхности (цикл #1408, тот же зов, дерево мёртвой сессии
`/private/tmp/c1406mut`):**

=========================================  ==============================================
байты до правки (`origin/main` 434814ae9)  код **2**, `❓ НЕ ИЗМЕРЕНО`, «коммитов сверх
                                           origin/main НЕ ИЗМЕРЕНО: клон УСЕЧЁН»
байты после правки                         код **0**, `🧹 СНИМАЕТСЯ`, «измерены в НАЗВАННОМ
                                           полном клоне …/SPA_mirror: 0; свой клон давал
                                           ВЕРХНЮЮ ГРАНИЦУ 1»
=========================================  ==============================================

Условие допуска чужого клона строго УЖЕ, чем «первый полный»: нужен тот, у кого есть ИМЕННО
ЭТА база и ИМЕННО ЭТА вершина. Зеркало отстаёт — штатное состояние (ADR-152), а вершина дерева
мёртвой сессии может не существовать нигде, кроме её собственного клона.

Дат в фикстурах нет: время — ВХОД (`now`, `now_ts`). Имя ветки объявлено (`git init -b main`)
— § «GIT-ОКРУЖЕНИЕ в тестах», `.claude/rules/deployment.md`. Клоны-кандидаты тоже ВХОД
(`mirrors=`): оставь их умолчанию — и вердикт сцены зависел бы от того, что лежит в зеркале
ЭТОЙ машины.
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
def island(tmp_path):
    """Живая форма аварии: усечённый клон + дерево на коммите-ПРЕДКЕ + ПОЛНЫЙ клон рядом.

    Сцена проверяет свои предпосылки САМА и падает ГРОМКО: не обеспечившая усечение сцена
    судила бы о полном графе, то есть мерила бы не свой предмет (урок § «ЛИЧНОСТЬ ПРОЦЕССА»).
    Возвращает объект с полями ``shallow``/``wt``/``full``/``ancestor``/``base``/``log``.
    """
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
    base = _run(full, "rev-parse", "main").strip()

    _run(origin, "config", "uploadpack.allowAnySHA1InWant", "true")
    shallow = tmp_path / "shallow"
    _run(tmp_path, "clone", "-q", "--depth", "1", "--no-tags", f"file://{origin}", str(shallow))
    _run(shallow, "fetch", "-q", "--depth", "1", "origin", "+refs/tags/t1:refs/tags/t1")

    assert _run(shallow, "rev-parse", "--is-shallow-repository").strip() == "true", \
        "сцена не обеспечила усечение клона — мерить было бы нечего"
    assert _run(full, "rev-parse", "--is-shallow-repository").strip() == "false", \
        "сцена не обеспечила ПОЛНЫЙ клон — обратную половину проверять было бы нечем"
    assert _run(shallow, "rev-list", "--count", f"origin/main..{ancestor}").strip() == "1", \
        "предпосылка аварии: усечённый граф РОЖДАЕТ коммит сверх базы"
    assert _run(full, "rev-list", "--count", f"{base}..{ancestor}").strip() == "0", \
        "ИСТИНА снимается в ПОЛНОМ клоне: предок не несёт коммитов сверх базы"

    wt = tmp_path / "wt_ancestor"
    _run(shallow, "worktree", "add", "--detach", "-q", str(wt), ancestor)
    (wt / "data").mkdir(exist_ok=True)
    (wt / "data" / "session_changes.jsonl").write_text("", encoding="utf-8")
    _age(wt)

    class Scene:
        pass
    sc = Scene()
    sc.origin, sc.shallow, sc.wt, sc.full = origin, shallow, wt, full
    sc.ancestor, sc.base = ancestor, base
    sc.log = wt / "data" / "session_changes.jsonl"
    sc.tmp = tmp_path
    return sc


# --- главная починка: ответ, которого не было -----------------------------------------------

def test_a_full_clone_answers_what_the_truncated_one_could_not(island):
    """Свой клон усечён ⇒ тот же вопрос задаётся НАЗВАННОМУ полному клону, и ответ — ЗАМЕР."""
    out = R.measure_committed(str(island.wt), "origin/main", mirrors=(str(island.full),))
    assert (out["commits"], out["paths"], out["reason"]) == (0, [], None), out
    assert out["source"]["state"] == "measured", out["source"]
    assert os.path.realpath(out["source"]["answered_by"]) == os.path.realpath(str(island.full))


def test_the_own_upper_bound_is_kept_next_to_the_true_number(island):
    """Число своего усечённого клона НЕ отбрасывается молча: оно названо ВЕРХНЕЙ ГРАНИЦЕЙ."""
    out = R.measure_committed(str(island.wt), "origin/main", mirrors=(str(island.full),))
    assert out["source"]["own_upper_bound"] == 1, out["source"]
    assert out["source"]["commits"] == 0, out["source"]


def test_the_verdict_flips_to_reap_only_through_the_named_clone(island):
    """ОБЕ половины одного утверждения: без названного клона — ОТКАЗ, с ним — снятие.

    Это и есть мера починки. Проверять только вторую половину значило бы не отличить
    «шов работает» от «сцена снялась бы и так».
    """
    def verdict(mirrors):
        report = R.build_report(island.shallow, "origin/main", island.log, 24.0,
                                now=NOW, now_ts=NOW_TS, mirrors=mirrors)
        rows = [t for t in report["trees"]
                if os.path.realpath(t["path"]) == os.path.realpath(str(island.wt))]
        assert rows, [t["path"] for t in report["trees"]]
        return rows[0], R.exit_code(report)

    without, code_without = verdict(())
    assert without["verdict"] == R.UNMEASURED, without
    assert code_without == 2, code_without

    with_clone, code_with = verdict((str(island.full),))
    assert with_clone["verdict"] == R.REAP, with_clone
    assert code_with == 0, code_with


def test_the_chosen_clone_is_printed_in_the_verdict(island):
    """ВЫБОР клона ПЕЧАТАЕТСЯ: молча подставить чужой граф хуже ошибки (§ «поправка #1031»)."""
    report = R.build_report(island.shallow, "origin/main", island.log, 24.0,
                            now=NOW, now_ts=NOW_TS, mirrors=(str(island.full),))
    row = [t for t in report["trees"]
           if os.path.realpath(t["path"]) == os.path.realpath(str(island.wt))][0]
    joined = " ".join(row["reasons"])
    assert str(island.full) in joined, joined
    assert "ВЕРХНЮЮ ГРАНИЦУ 1" in joined, joined
    assert row["lineage_source"]["answered_by"], row["lineage_source"]


def test_the_choice_is_not_announced_when_no_choice_was_made(island):
    """Дерево на ВЕРШИНЕ базы: чужой клон не спрашивался, и объявлять выбор НЕЧЕГО.

    Обратная половина предыдущего: строка о выборе, напечатанная всегда, была бы рассказом
    о вопросе, которого никто не задавал.
    """
    tip = island.tmp / "wt_tip"
    _run(island.shallow, "worktree", "add", "--detach", "-q", str(tip), "origin/main")
    _age(tip)
    (tip / "data").mkdir(exist_ok=True)
    (tip / "data" / "session_changes.jsonl").write_text("", encoding="utf-8")
    out = R.measure_committed(str(tip), "origin/main", mirrors=(str(island.full),))
    assert (out["commits"], out["paths"]) == (0, []), out
    assert out["source"]["state"] == "not_asked", out["source"]
    assert "answered_by" not in out["source"], out["source"]

    # и в ВЕРДИКТЕ строки о выборе тоже НЕТ — иначе отчёт рассказывал бы о вопросе,
    # которого никто не задавал
    report = R.build_report(island.shallow, "origin/main", island.log, 24.0,
                            now=NOW, now_ts=NOW_TS, mirrors=(str(island.full),))
    rows = [t for t in report["trees"]
            if os.path.realpath(t["path"]) == os.path.realpath(str(tip))]
    assert rows, [t["path"] for t in report["trees"]]
    joined = " ".join(rows[0]["reasons"])
    assert "НАЗВАННОМ полном клоне" not in joined, joined


def test_a_zero_count_never_asks_a_foreign_clone(island):
    """И то же утверждение ЗОВАМИ, а не формой словаря."""
    tip = island.tmp / "wt_tip2"
    _run(island.shallow, "worktree", "add", "--detach", "-q", str(tip), "origin/main")
    calls = []

    def spy(cands, base_sha, head_sha, git=None, capability=None):
        calls.append((cands, base_sha, head_sha))
        return {"state": "measured", "repo": "/никогда", "rejected": []}

    R.measure_committed(str(tip), "origin/main", lineage=spy, mirrors=(str(island.full),))
    assert calls == [], calls


# --- кого чужой клон НЕ вправе заменить ------------------------------------------------------

def test_a_truncated_candidate_is_rejected_with_its_own_cause(island):
    """Кандидат-кандидат усечён ⇒ ОТВЕРГНУТ с причиной, а не принят «потому что есть»."""
    out = R.measure_committed(str(island.wt), "origin/main", mirrors=(str(island.shallow),))
    assert out["commits"] is None and out["paths"] is None, out
    assert "УСЕЧЁН" in out["reason"] or "усеч" in out["reason"], out["reason"]
    kinds = {r["state"] for r in out["source"]["rejected"]}
    assert kinds == {"shallow"}, out["source"]["rejected"]


def test_a_candidate_without_the_tree_tip_is_rejected(island):
    """Клон ПОЛНЫЙ, но вершины дерева в нём нет ⇒ про ЭТУ пару он не знает ничего.

    Это и есть та разница, из-за которой `pick_lineage_repo` («первый ПОЛНЫЙ») здесь не
    годится: его ответ был бы о ЧУЖОЙ паре коммитов.
    """
    other = island.tmp / "чужой"
    _run(island.tmp, "init", "-q", "-b", "main", str(other))
    (other / "x.txt").write_text("чужое\n", encoding="utf-8")
    _run(other, "add", "-A")
    _run(other, "commit", "-q", "-m", "чужой-корень")
    assert _run(other, "rev-parse", "--is-shallow-repository").strip() == "false"

    out = R.measure_committed(str(island.wt), "origin/main", mirrors=(str(other),))
    assert out["commits"] is None, out
    rejected = out["source"]["rejected"]
    assert [r["state"] for r in rejected] == ["commit_absent"], rejected
    assert "вершины дерева" in rejected[0]["reason"], rejected[0]["reason"]


def test_a_candidate_without_the_base_is_rejected_too(island):
    """И обратная половина: вершина дерева есть, а БАЗЫ нет — тоже отказ, со своим словом.

    Сцена снимается ЖИВЫМ git: клон сделан до того, как база уехала вперёд, поэтому предок
    в нём ЕСТЬ, а новой вершины базы НЕТ.
    """
    stale = island.tmp / "отставший"
    _run(island.tmp, "clone", "-q", str(island.origin), str(stale))
    (island.full / "f.txt").write_text("после клона\n", encoding="utf-8")
    _run(island.full, "add", "-A")
    _run(island.full, "commit", "-q", "-m", "c5")
    _run(island.full, "push", "-q", "origin", "main")
    _run(island.shallow, "fetch", "-q", "--depth", "1", "origin", "main")
    _run(island.shallow, "update-ref", "refs/remotes/origin/main",
         _run(island.shallow, "rev-parse", "FETCH_HEAD").strip())

    assert _run(stale, "cat-file", "-t", island.ancestor).strip() == "commit", \
        "предпосылка: вершина дерева отставшему клону ИЗВЕСТНА"
    out = R.measure_committed(str(island.wt), "origin/main", mirrors=(str(stale),))
    assert out["commits"] is None, out
    rejected = out["source"]["rejected"]
    assert [r["state"] for r in rejected] == ["commit_absent"], rejected
    assert "базы" in rejected[0]["reason"], rejected[0]["reason"]
    assert "вершины дерева" not in rejected[0]["reason"], rejected[0]["reason"]


def test_an_absent_candidate_is_named_absent(island):
    """«Клона нет на диске» — своя причина, а не молчаливый пропуск кандидата."""
    out = R.measure_committed(str(island.wt), "origin/main",
                              mirrors=(str(island.tmp / "нет-такого"), str(island.full)))
    assert (out["commits"], out["paths"]) == (0, []), out
    rejected = out["source"]["rejected"]
    assert [r["state"] for r in rejected] == ["absent"], rejected
    assert "нет на диске" in rejected[0]["reason"], rejected[0]["reason"]


def test_the_first_capable_candidate_wins_and_the_order_is_declared(island):
    """Порядок ОБЪЯВЛЕН: отвечает первый способный, остальные не спрашиваются вовсе."""
    asked = []

    def spy_git(cwd, *args):
        asked.append((str(cwd), args))
        return R._git(cwd, *args)

    out = R.measure_committed(str(island.wt), "origin/main", git=spy_git,
                              mirrors=(str(island.full), str(island.shallow)))
    assert out["commits"] == 0, out
    assert os.path.realpath(out["source"]["answered_by"]) == os.path.realpath(str(island.full))
    assert not any(os.path.realpath(c) == os.path.realpath(str(island.shallow))
                   for c, _ in asked), asked


# --- КАК задаётся вопрос чужому клону --------------------------------------------------------

def test_the_foreign_clone_is_never_asked_by_ref_name(island):
    """Вопрос чужому клону — по НЕИЗМЕНЯЕМЫМ sha: `origin/main` там значит ДРУГУЮ вершину."""
    asked = []

    def spy_git(cwd, *args):
        asked.append((str(cwd), args))
        return R._git(cwd, *args)

    R.measure_committed(str(island.wt), "origin/main", git=spy_git,
                        mirrors=(str(island.full),))
    foreign = [args for cwd, args in asked
               if os.path.realpath(cwd) == os.path.realpath(str(island.full))]
    assert foreign, asked
    flat = " ".join(" ".join(a) for a in foreign)
    assert "origin/main" not in flat, flat
    assert island.base in flat and island.ancestor in flat, flat


def test_no_fetch_is_issued_to_anyone(island):
    """`git fetch` ЗАПРЕЩЁН (урок ADR-1112 п. 4): он сдвинул бы ссылки соседних гейтов."""
    asked = []

    def spy_git(cwd, *args):
        asked.append(args)
        return R._git(cwd, *args)

    R.measure_committed(str(island.wt), "origin/main", git=spy_git,
                        mirrors=(str(island.full),))
    assert not any("fetch" in a for a in asked), asked


def test_containment_is_asked_by_return_code_not_by_output(island):
    """Наличие коммита — КОД ВОЗВРАТА `cat-file -e`: на успехе он МОЛЧИТ.

    Читай вывод — и «пусто ⇒ объекта нет» подменило бы «не измерено» вердиктом.
    """
    def quiet_git(cwd, *args):
        if args[:2] == ("cat-file", "-e"):
            return 0, "", ""                       # успех БЕЗ единого байта вывода
        return R._git(cwd, *args)

    out = R.lineage_source([str(island.full)], island.base, island.ancestor, git=quiet_git,
                           capability=lambda root: {"state": "complete"})
    assert out["state"] == "measured", out


def test_a_nonzero_return_code_means_absent(island):
    """И обратная половина: ненулевой код — «коммита нет», и причина это НАЗЫВАЕТ."""
    def refusing_git(cwd, *args):
        if args[:2] == ("cat-file", "-e"):
            return 1, "", ""
        return R._git(cwd, *args)

    out = R.lineage_source([str(island.full)], island.base, island.ancestor, git=refusing_git,
                           capability=lambda root: {"state": "complete"})
    assert out["state"] == "unmeasured", out
    assert out["rejected"][0]["state"] == "commit_absent", out["rejected"]


# --- отказы третьего рода вокруг чужого клона ------------------------------------------------

def test_a_named_clone_that_does_not_answer_is_unmeasured(island):
    """Клон НАЗВАН, но `rev-list` в нём не ответил ⇒ НЕ ИЗМЕРЕНО, и клон назван в причине."""
    def half_dead(cwd, *args):
        if os.path.realpath(str(cwd)) == os.path.realpath(str(island.full)) \
                and args[:1] == ("rev-list",):
            return 128, "", "fatal: bad object"
        return R._git(cwd, *args)

    out = R.measure_committed(str(island.wt), "origin/main", git=half_dead,
                              mirrors=(str(island.full),))
    assert out["commits"] is None and out["paths"] is None, out
    assert str(island.full) in out["reason"], out["reason"]
    assert out["source"]["state"] == "unmeasured", out["source"]


def test_a_named_clone_answering_a_non_number_is_unmeasured(island):
    """Не число от чужого клона — третий исход со СВОЕЙ причиной, а не ноль."""
    def chatty(cwd, *args):
        if os.path.realpath(str(cwd)) == os.path.realpath(str(island.full)) \
                and args[:2] == ("rev-list", "--count"):
            return 0, "кажется, немного", ""
        return R._git(cwd, *args)

    out = R.measure_committed(str(island.wt), "origin/main", git=chatty,
                              mirrors=(str(island.full),))
    assert out["commits"] is None, out
    assert "не число" in out["reason"], out["reason"]


def test_a_lineage_answer_of_the_wrong_kind_is_unmeasured_not_a_crash(island):
    """Дверь выбора вернула не словарь ⇒ НЕ ИЗМЕРЕНО с названной причиной, без исключения."""
    for bogus in (None, "measured", 7, {"state": "probably"}):
        out = R.measure_committed(str(island.wt), "origin/main",
                                  lineage=lambda *a, b=bogus, **k: b,
                                  mirrors=(str(island.full),))
        assert out["commits"] is None, (bogus, out)
        assert out["reason"], (bogus, out)


def test_unresolvable_shas_are_their_own_cause(island):
    """sha не разрешились в СВОЁМ клоне ⇒ отдельная причина, а не «клон не способен»."""
    def no_rev_parse(cwd, *args):
        if args[:1] == ("rev-parse",):
            return 128, "", "fatal: ambiguous argument"
        return R._git(cwd, *args)

    out = R.measure_committed(str(island.wt), "origin/main", git=no_rev_parse,
                              mirrors=(str(island.full),))
    assert out["commits"] is None, out
    assert "не разрешило в sha" in out["reason"], out["reason"]
    assert out["source"]["state"] == "unmeasured", out["source"]


# --- вердикт НЕ СДВИНУТ в сторону снятия -----------------------------------------------------

def test_a_real_own_commit_still_keeps_the_tree(island):
    """Чужой клон назвал НАСТОЯЩИЙ коммит дерева ⇒ дерево ОСТАЁТСЯ (KEEP), а не снимается.

    Шов отвечает «сколько коммитов», а не «снимать ли»: снятие по-прежнему решает пофайловый
    вердикт. Сцена снимается живым git — коммит дерева уезжает в `origin` отдельной ветвью и
    ввозится в полный клон, поэтому ОБА sha чужому клону известны.
    """
    _run(island.wt, "checkout", "-q", "-b", "своя")
    (island.wt / "scripts").mkdir(parents=True, exist_ok=True)
    (island.wt / "scripts" / "edge.py").write_text("print('работа')\n", encoding="utf-8")
    _run(island.wt, "add", "-A")
    _run(island.wt, "commit", "-q", "-m", "своя работа")
    _run(island.wt, "push", "-q", "origin", "своя:refs/heads/своя")
    _run(island.full, "fetch", "-q", "origin", "своя")
    _age(island.wt)

    out = R.measure_committed(str(island.wt), "origin/main", mirrors=(str(island.full),))
    # Числа тут ДВА и оба названы: полный клон видит РОВНО один свой коммит, а усечённый
    # добавлял к нему предка — вот цена усечения на той же паре вершин.
    assert out["commits"] == 1, out
    assert out["source"]["own_upper_bound"] == 2, out["source"]
    assert "scripts/edge.py" in (out["paths"] or []), out

    report = R.build_report(island.shallow, "origin/main", island.log, 24.0,
                            now=NOW, now_ts=NOW_TS, mirrors=(str(island.full),))
    row = [t for t in report["trees"]
           if os.path.realpath(t["path"]) == os.path.realpath(str(island.wt))][0]
    assert row["verdict"] == R.KEEP, row
    assert row["verdict"] != R.REAP


# --- ОДНА реализация -------------------------------------------------------------------------

def _function(name):
    src = (ROOT / "scripts" / "reap_stale_worktrees.py").read_text(encoding="utf-8")
    found = [n for n in ast.walk(ast.parse(src))
             if isinstance(n, ast.FunctionDef) and n.name == name]
    assert len(found) == 1, (name, [f.name for f in found])
    return found[0]


def test_the_dict_adapter_has_no_question_of_its_own():
    """Переходник-словарь зовёт ЕДИНСТВЕННУЮ реализацию и своего git не знает (AST).

    Разойдись они — у вопроса «сколько коммитов сверх базы» стало бы два ответа, и уборщик
    пускал бы через себя ровно те графы, из-за которых дверь понадобилась.
    """
    fn = _function("measure_committed")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "committed_paths" in called, called
    assert "_git" not in called and "git" not in called, called


def test_the_ref_read_stays_in_the_function_that_already_owned_it():
    """Зов `rev-list <база>..HEAD` обязан жить в функции с ПРЕЖНИМ именем — и это ЗАМЕР.

    Храповик свежести ссылок (ADR-1112) опознаёт чтение как
    ``<файл>::<функция>::<команда>:<ссылка>``, поэтому ПЕРЕНОС существующего зова в функцию
    с новым именем гейт доставки читает как РОСТ долга и отказывает кодом 20. Замер #1408
    на этой самой правке: предмет 77 → 77, а личностей ПРИШЛО 2 и УШЛО 2 — переезд
    неотличим от нового долга, и обход `--allow-ungated-ref-read` вписал бы переезд в базу
    как новый долг. Поэтому реализация осталась под именем `committed_paths`, а словарный
    ответ вынесен в переходник; сторож держит этот выбор, чтобы следующий рефакторинг не
    отдал долг соседнему классу молча.
    """
    fn = _function("committed_paths")
    ranges = [n for n in ast.walk(fn)
              if isinstance(n, ast.JoinedStr)
              and any(isinstance(v, ast.Constant) and "..HEAD" in str(v.value)
                      for v in n.values)]
    assert ranges, "в `committed_paths` не осталось зова диапазона `<база>..HEAD`"
    # и обратная половина: в переходнике его НЕТ
    other = [n for n in ast.walk(_function("measure_committed"))
             if isinstance(n, ast.JoinedStr)
             and any(isinstance(v, ast.Constant) and "..HEAD" in str(v.value)
                     for v in n.values)]
    assert other == [], other


def test_the_capability_door_is_the_same_object_for_every_candidate(monkeypatch, island):
    """Способность ЧУЖОГО клона мерится ТОЙ ЖЕ дверью, а не второй копией правила.

    «Та же ли реализация» отвечает только подменой ТОГО объекта (урок #1385: сверка имён
    мутанта со своей `def` ПЕРЕЖИЛА БЫ).
    """
    from spa_core.monitoring import push_base_provenance as P
    seen = []

    def sentinel(root):
        seen.append(str(root))
        return {"state": "shallow", "reason": "ответ ПОДМЕНЁННОЙ обёртки"}

    monkeypatch.setattr(P, "_clone_can_enumerate", sentinel)
    out = R.measure_committed(str(island.wt), "origin/main", mirrors=(str(island.full),))
    assert out["commits"] is None, out
    assert "ПОДМЕНЁННОЙ" in out["reason"], out["reason"]
    assert any(os.path.realpath(s) == os.path.realpath(str(island.full)) for s in seen), seen
