# LLM_FORBIDDEN
"""`ahead`/`behind` read-model'а репозитория — у КАКОГО графа спрошены (цикл #1440, ADR-1270).

`repo_status.status()` отвечает CANONICAL / CANDIDATE / PRODUCTION, «чтобы у постоянной ОС
никогда не было неоднозначного владения кодом», и делит состояние кандидата РОВНО двумя
зовами `rev-list --count origin/main..HEAD` и `HEAD..origin/main`. Оба задавались ``REPO`` —
клону, из которого запущен модуль, а на боевом Маке это ПРОД-клон, и он УСЕЧЁН.

Замер 2026-12-14 дифференциальный, на живом входе — **37** HEAD'ов настоящих рабочих
деревьев прод-клона, одна каноническая вершина, та же дверь, два клона: совпали вердикты у
**10**, ВЫДУМАНЫ у **27**, и у **15** выдуман сам ЯРЛЫК — истина `BEHIND` (`ahead=0`, дерево
есть чистый ПРЕДОК, продвигать нечего), ответ усечённого клона `DIVERGED` с ненулевым
`ahead`. Худшее: `ahead` **23 272** против истины **0**; `behind` упирается в потолок
усечения **50** против истины до **20 886**. Честное «не знаю» — **0** раз из 37.

Вторая половина той же строки: `elif behind and not ahead` читал ``ahead=None`` («не
измерено») как измеренный НОЛЬ и печатал `BEHIND` вердиктом — отдельный тест ниже.

Сцена — НАСТОЯЩИЙ git той же формы, что у живого прод-клона: `clone --depth=1`, затем
ПРИЦЕЛЬНЫЙ `fetch --depth=1 <предок>` и `checkout --detach` на него. Форма выбрана ЗАМЕРОМ,
а не удобством: клон, сделанный ОДНИМ `--depth=1`, объекта предка не имеет вовсе, выдумки в
нём нет, и на такой сцене мутация «снять вопрос о способности» ВЫЖИЛА БЫ (урок #1438/#1439).
Предпосылка поэтому мерится ТАМ, ГДЕ ДЕРЖИТСЯ: усечённый клон обязан выдумать `ahead>0` у
чистого предка, а полный — ответить `0`; не так ⇒ тест падает ГРОМКО.

Время сюда не входит ни одной стороной: вердикт о принадлежности коммита от календаря не
зависит, литеральных дат в файле нет.
"""
from __future__ import annotations

import ast
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from spa_core.studio_os import repo_status as rs

_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def _g(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                          env={**os.environ, **_ENV})


def _out(cwd: Path, *args: str) -> str:
    r = _g(cwd, *args)
    assert r.returncode == 0, f"git {args} → {r.returncode}: {r.stderr.strip()[:200]}"
    return r.stdout.strip()


@pytest.fixture()
def scene(tmp_path: Path):
    """upstream (8 коммитов + боковая ветка) → усечённые `cut`/`cut2`, полные `full`/… ."""
    if not shutil.which("git"):
        pytest.fail("`git` не найден в PATH — сцена есть НАСТОЯЩИЙ git, подменить его нечем")
    up = tmp_path / "upstream"
    (up / "spa_core").mkdir(parents=True)
    assert _g(tmp_path, "init", "-q", "-b", "main", str(up)).returncode == 0
    for i in range(8):
        (up / "spa_core" / f"f{i}.py").write_text(str(i), encoding="utf-8")
        assert _g(up, "add", "-A").returncode == 0
        assert _g(up, "commit", "-q", "-m", f"c{i}").returncode == 0
    deep = _out(up, "rev-parse", "HEAD~6")           # чистый ПРЕДОК вершины
    tip = _out(up, "rev-parse", "HEAD")
    behind_truth = int(_out(up, "rev-list", "--count", f"{deep}..{tip}"))
    assert _g(up, "checkout", "-q", "-b", "side", deep).returncode == 0
    (up / "spa_core" / "side.py").write_text("side", encoding="utf-8")
    assert _g(up, "add", "-A").returncode == 0
    assert _g(up, "commit", "-q", "-m", "side").returncode == 0
    side = _out(up, "rev-parse", "HEAD")             # СВОЙ коммит вне канона
    assert _g(up, "checkout", "-q", "main").returncode == 0

    cut, cut2 = tmp_path / "cut", tmp_path / "cut2"
    full, fullside, atcan = tmp_path / "full", tmp_path / "fullside", tmp_path / "atcan"
    for dst in (cut, cut2):
        assert _g(tmp_path, "clone", "-q", "--depth=1", "-b", "main",
                  f"file://{up}", str(dst)).returncode == 0
        assert _g(dst, "fetch", "-q", "--depth=1", "origin", deep).returncode == 0
        assert _g(dst, "checkout", "-q", "--detach", deep).returncode == 0
    for dst in (full, fullside, atcan):
        assert _g(tmp_path, "clone", "-q", "--no-single-branch", "-b", "main",
                  f"file://{up}", str(dst)).returncode == 0
        assert _g(dst, "fetch", "-q", "origin", "side:refs/remotes/origin/side").returncode == 0
    assert _g(full, "checkout", "-q", "--detach", deep).returncode == 0
    assert _g(fullside, "checkout", "-q", "--detach", side).returncode == 0
    assert _g(atcan, "checkout", "-q", "--detach", tip).returncode == 0

    # ПОЛНЫЙ клон, знающий ПРЕДКА и НЕ знающий КАНОНА — вторая половина вопроса двери
    half = tmp_path / "half"
    assert _g(tmp_path, "init", "-q", "-b", "trunk", str(half)).returncode == 0
    assert _g(half, "remote", "add", "origin", f"file://{up}").returncode == 0
    assert _g(half, "fetch", "-q", "origin", "side:refs/heads/side").returncode == 0
    assert _g(half, "checkout", "-q", "--detach", "side").returncode == 0

    # ПРЕДПОСЫЛКИ сцены — там, где держатся
    assert _out(cut, "rev-parse", "--is-shallow-repository") == "true"
    assert _out(full, "rev-parse", "--is-shallow-repository") == "false"
    fabricated = _out(cut, "rev-list", "--count", f"{tip}..{deep}")
    assert fabricated not in ("", "0"), (
        "усечённый клон не выдумал ahead у чистого предка — предмет в сцене не воспроизведён; "
        "клон, сделанный ОДНИМ --depth=1, объекта предка не имеет вовсе")
    assert _out(full, "rev-list", "--count", f"{tip}..{deep}") == "0"
    assert _g(half, "cat-file", "-e", f"{deep}^{{commit}}").returncode == 0
    assert _g(half, "cat-file", "-e", f"{tip}^{{commit}}").returncode != 0

    nodir = tmp_path / "__no_such_clone__"
    return {"up": up, "deep": deep, "tip": tip, "side": side, "behind": behind_truth,
            "cut": cut, "cut2": cut2, "full": full, "fullside": fullside, "atcan": atcan,
            "half": half, "nodir": nodir}


def _cand(scene_d, repo, mirror):
    return rs.status(repo=repo, mirror_repo=mirror, prod=scene_d["nodir"])["candidate"]


def test_a_truncated_candidate_no_longer_fabricates_diverged(scene):
    """Предмет: истина BEHIND 0/N, усечённый клон отвечал DIVERGED с ненулевым ahead."""
    c = _cand(scene, scene["cut"], scene["full"])
    assert (c["state_vs_canonical"], c["ahead"], c["behind"]) == ("BEHIND", 0, scene["behind"])
    assert c["history_graph_asked"] == scene["full"].name, "ВЫБОР клона обязан быть НАПЕЧАТАН"
    assert scene["cut"].name in (c["history_graph_note"] or ""), "отвергнутый обязан быть НАЗВАН"


def test_a_capable_candidate_is_chosen_first_without_any_mirror(scene):
    """Обратная половина: полный КАНДИДАТ отвечает сам, второго клона не берётся вовсе."""
    c = _cand(scene, scene["full"], scene["nodir"])
    assert (c["state_vs_canonical"], c["ahead"], c["behind"]) == ("BEHIND", 0, scene["behind"])
    assert c["history_graph_asked"] == scene["full"].name


def test_without_a_capable_clone_the_answer_is_not_measured_not_a_number(scene):
    c = _cand(scene, scene["cut"], scene["cut2"])
    assert c["state_vs_canonical"] == "UNKNOWN"
    assert c["ahead"] is None and c["behind"] is None, "выдуманные числа вместо третьего исхода"
    assert (c["state_reason"] or "").strip(), "третий исход без ПРИЧИНЫ исходом не является"
    assert c["history_graph_asked"] is None, "назван граф, которого не спрашивали"


def test_a_clone_that_knows_the_candidate_but_not_the_canonical_is_refused(scene):
    """Концов у вопроса ДВА: полный клон без КАНОНА ответил бы о ДРУГОМ main."""
    c = _cand(scene, scene["cut"], scene["half"])
    assert c["state_vs_canonical"] == "UNKNOWN", "клон без канона принят за способный"
    # «UNKNOWN» сюда ведут ДВЕ дороги, и слить их значит НЕ ИЗМЕРИТЬ предмет (урок ADR-1237):
    # дверь ОТКАЗАЛА обоим клонам (ни один не НАЗВАН) — против «клон выбран, а счёт в нём
    # потом не сошёлся». Замер: без вопроса о ВТОРОМ конце мутация выживала при зелёном
    # наборе, потому что проверка читала только ярлык и ИМЯ в причине.
    assert c["history_graph_asked"] is None, (
        f"клон {c['history_graph_asked']!r} ВЫБРАН, хотя канона он не знает: третий исход "
        f"пришёл от несошедшегося счёта, а не от отказа двери")
    assert scene["half"].name in (c["state_reason"] or ""), c["state_reason"]


def test_a_real_divergence_is_still_diverged(scene):
    """Настоящий отрицательный: дверь обязана РАЗЛИЧАТЬ, а не отвечать BEHIND всегда."""
    c = _cand(scene, scene["fullside"], scene["nodir"])
    assert c["state_vs_canonical"] == "DIVERGED"
    assert (c["ahead"] or 0) > 0 and (c["behind"] or 0) > 0


def test_identity_is_a_measured_zero_without_asking_any_graph(scene):
    """Равенство sha ЕСТЬ доказательство нуля — графа для него не нужно."""
    c = _cand(scene, scene["atcan"], scene["nodir"])
    assert (c["state_vs_canonical"], c["ahead"], c["behind"]) == ("IN_SYNC", 0, 0)
    assert c["history_graph_asked"] is None


def test_a_refused_count_on_a_capable_clone_is_not_measured_not_behind(scene, monkeypatch):
    """Вторая половина дефекта: ``ahead=None`` читался как измеренный НОЛЬ ⇒ `BEHIND`."""
    real = rs._count

    def only_behind(range_expr, cwd=None):
        if range_expr.startswith(scene["tip"]):      # это и есть вопрос про ahead
            return None
        return real(range_expr, cwd=cwd)

    monkeypatch.setattr(rs, "_count", only_behind)
    c = _cand(scene, scene["cut"], scene["full"])
    assert c["state_vs_canonical"] == "UNKNOWN", (
        "отказ зова на СПОСОБНОМ клоне прочитан как измеренный ноль и напечатан вердиктом")
    assert "ahead" in (c["state_reason"] or ""), c["state_reason"]


def test_the_unmeasured_state_reaches_the_reader_of_deployment_required(scene):
    """«Нужен ли деплой» стои́т на cand_state ⇒ НЕ ИЗМЕРЕННЫЙ cand_state обязан быть виден."""
    d = rs.status(repo=scene["cut"], mirror_repo=scene["cut2"], prod=scene["atcan"])
    assert d["candidate"]["state_vs_canonical"] == "UNKNOWN"
    assert (d["deployment_required_unmeasured"] or "").strip(), (
        "False здесь означало бы «спросили и деплой не нужен» — это другое утверждение")


def test_without_the_capability_door_the_answer_is_not_measured(scene, monkeypatch):
    """«Шва нет в дереве» — ТРЕТИЙ исход с причиной, а не молчаливое доверие любому графу."""
    from spa_core.owner_queue import origin_view as ov
    monkeypatch.delattr(ov, "pick_history_clone")
    c = _cand(scene, scene["cut"], scene["full"])
    assert c["state_vs_canonical"] == "UNKNOWN", "без двери прибор поверил усечённому графу"
    assert c["ahead"] is None and c["behind"] is None
    assert (c["state_reason"] or "").strip()
    assert c["history_graph_asked"] is None


def test_the_capability_question_goes_through_the_single_door():
    """Дверь ВВЕЗЕНА и ПОЗВАНА, своей копии правила о способности графа в приборе НЕТ."""
    tree = ast.parse(Path(rs.__file__).read_text(encoding="utf-8"))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                for a in n.names}
    assert "pick_history_clone" in imported, imported
    called = {n.func.id for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "pick_history_clone" in called, "дверь ввезена, но не позвана — это не проводка"
    # Мерка ПОДСТРОКОЙ краснеет НА СЕБЕ: слово стои́т в рассказе о замере внутри докстринга
    # (урок ADR-1239). Спрашивается АРГУМЕНТ ЗОВА — то есть настоящий элемент argv.
    argv_literals = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for a in [*node.args, *(k.value for k in node.keywords)]:
                for sub in ast.walk(a):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        argv_literals.add(sub.value)
    assert "--is-shallow-repository" not in argv_literals, (
        "своя копия правила о способности графа: разойдись она со швом — прибор пускал бы "
        "через себя ровно те клоны, из-за которых дверь понадобилась")


def test_the_acceptance_probe_is_registered_and_satisfied():
    from spa_core.monitoring.card_acceptance import PROBES
    name = "repo_status_ahead_behind_asks_a_capable_clone"
    assert name in PROBES, sorted(PROBES)[:5]
    state, why = PROBES[name](None, repo_root=str(Path(rs.__file__).resolve().parents[2]))
    assert state == "satisfied", f"{state}: {why}"
