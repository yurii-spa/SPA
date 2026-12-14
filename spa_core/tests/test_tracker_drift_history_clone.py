"""Ось ИСТОРИИ сторожа трекера задаётся клону, СПОСОБНОМУ ответить (цикл #1437).

**Что чинили, и цена ИЗМЕРЕНА.** Классы `check_tracker_drift` делит ровно один вопрос —
«лежит ли blob рабочего дерева в истории ref для этого пути»: `stale` («дерево строго
ОТСТАЁТ, авторитетен ref») против `diverged` («своя правка, судить нельзя, нужна ручная
сверка»), и `deleted_on_origin` против `undelivered`. Задавался он КЛОНУ, которому
принадлежит каталог карточек, а прод-клон УСЕЧЁН, и на усечённом графе
`git rev-list <ref> -- <путь>` с `git log --raw` возвращают МЕНЬШЕ версий **кодом возврата
0 и без единого предупреждения**: граница усечения беспарентна, истории за ней нет вовсе.

Замер 2026-12-14 на живом входе (прод-клон против полного зеркала, ОДИН каталог карточек,
одна вершина): версий блобов **2307** против **5524** на тех же 1803/1804 путях, и **61 из
270** вердиктов `diverged` оказались ВЫДУМАНЫ усечением — настоящий класс `stale`. После
правки: `diverged` 270 → 209, `stale` 6 → 67, сменили класс ровно 61, и ни один другой.

Ошибка шла в ОПАСНУЮ сторону — не «пропустила», а РОДИЛА находку: 61 карточка звала на
ручную сверку, будучи доказуемо отставшей копией. Читатели этого сторожа —
`orchestrator_queue.py`, `card_acceptance.py`, `owner_answer.py`, `origin_view.py`,
`tracker_status_sentinel.py` и шаг протокола, то есть очередь ВЛАДЕЛЬЦА.

**Каждый тест здесь — положительный контроль настоящей поломки**, и у находки есть
обратная половина: сцена, где клон способен, обязана дать `stale` БЕЗ подстановки зеркала,
иначе мера доказывала бы лишь «зеркало подставилось».

Литеральных дат и номеров процессов здесь нет: имя ветки — ВХОД (`git init -b`), зеркало
инъектируется дверью окружения, усечение строится настоящим `git clone --depth`.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _REPO_ROOT / "scripts"
for _p in (str(_REPO_ROOT), str(_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import check_tracker_drift as drift  # noqa: E402
from spa_core.owner_queue import origin_view  # noqa: E402

#: Имя ветки — ОБЪЯВЛЕННЫЙ вход сцены, а не умолчание хоста (`init.defaultBranch`
#: на Маке даёт `main`, на `ubuntu-latest` — `master`; § GIT-ОКРУЖЕНИЕ в
#: `.claude/rules/deployment.md`).
BRANCH = "main"


def _git(cwd, *args, check=True):
    res = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if check:
        assert res.returncode == 0, f"git {' '.join(args)} -> {res.returncode}: {res.stderr}"
    return res


def _card(title="карточка", status="new", body="тело"):
    return (f"---\ntrackerStatus:\n  type: inbox\ntitle: \"{title}\"\nstatus: {status}\n"
            f"---\n\n{body}\n")


def _commit(root: Path, msg: str) -> str:
    _git(root, "add", "-A")
    _git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", msg)
    return _git(root, "rev-parse", "HEAD").stdout.strip()


@pytest.fixture()
def origin_repo(tmp_path) -> Path:
    """Источник с ГЛУБОКОЙ историей карточки: старая версия уедет за границу усечения."""
    root = tmp_path / "origin"
    root.mkdir()
    _git(root.parent, "init", "-q", "-b", BRANCH, str(root))
    tr = root / drift.TRACKER_REL
    tr.mkdir(parents=True)
    (tr / "inbox-card.md").write_text(_card(body="СТАРОЕ тело"), encoding="utf-8")
    _commit(root, "первая версия карточки")
    for i in range(6):  # глубина, которую усечённый клон не увидит
        (root / f"filler{i}.txt").write_text(str(i), encoding="utf-8")
        _commit(root, f"наполнитель {i}")
    (tr / "inbox-card.md").write_text(_card(status="in-progress", body="НОВОЕ тело"),
                                      encoding="utf-8")
    _commit(root, "новая версия карточки")
    return root


def _clone(tmp_path, origin: Path, name: str, depth: int | None) -> Path:
    dst = tmp_path / name
    args = ["clone", "-q", "-b", BRANCH]
    if depth is not None:
        args += [f"--depth={depth}"]
    args += [f"file://{origin}", str(dst)]
    res = subprocess.run(["git", *args], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return dst


def _make_tree_copy_stale(clone: Path, origin: Path) -> None:
    """Положить в клон РОВНО ту старую версию карточки, что жива лишь в глубине истории."""
    first = _git(origin, "rev-list", "--max-parents=0", BRANCH).stdout.strip()
    old = _git(origin, "show", f"{first}:{drift.TRACKER_REL}/inbox-card.md").stdout
    (clone / drift.TRACKER_REL / "inbox-card.md").write_text(old, encoding="utf-8")


def _analyze(clone: Path, *, mirror: Path | None, monkeypatch):
    if mirror is None:
        monkeypatch.setenv(origin_view.HISTORY_MIRROR_ENV, str(clone / "__no_such_mirror__"))
    else:
        monkeypatch.setenv(origin_view.HISTORY_MIRROR_ENV, str(mirror))
    return drift.analyze(clone / drift.TRACKER_REL, drift.DEFAULT_REF)


def _only(report, card_id="inbox-card"):
    got = [f for f in report.findings if f.card_id == card_id]
    assert len(got) == 1, [(f.card_id, f.kind) for f in report.findings]
    return got[0]


# ---------------------------------------------------------------- база (контур цел)

def test_a_capable_clone_proves_stale_without_any_mirror(tmp_path, origin_repo, monkeypatch):
    """БАЗА, и она обратная половина находки: полный клон отвечает `stale` САМ.

    Без неё мера доказывала бы лишь «зеркало подставилось», а не «вопрос задан тому,
    кто может ответить»: сцена с зеркалом прошла бы и при двери, которая ВСЕГДА берёт
    зеркало, — то есть при двери, игнорирующей способность своего клона.
    """
    clone = _clone(tmp_path, origin_repo, "full", depth=None)
    _make_tree_copy_stale(clone, origin_repo)
    report = _analyze(clone, mirror=None, monkeypatch=monkeypatch)
    assert report.history_state == drift.HISTORY_MEASURED
    assert Path(report.history_repo) == clone, "СВОЙ полный клон обязан быть выбран ПЕРВЫМ"
    assert report.history_rejected == (), report.history_rejected
    assert _only(report).kind == drift.KIND_STALE


# -------------------------------------------- предмет: усечение РОЖДАЕТ ложный `diverged`

def test_a_truncated_clone_alone_cannot_prove_stale(tmp_path, origin_repo, monkeypatch):
    """Контроль САМОЙ поломки: на усечённом графе доказательства `stale` НЕТ.

    Это тот самый вход, на котором 61 карточка из 270 получала `diverged`. Тест
    фиксирует, что сцена действительно воспроизводит дефект, — иначе зелёный исход
    соседнего теста ничего не доказывал бы.
    """
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    assert _git(clone, "rev-parse", "--is-shallow-repository").stdout.strip() == "true"
    _make_tree_copy_stale(clone, origin_repo)
    ref_sha = _git(clone, "rev-parse", drift.DEFAULT_REF).stdout.strip()
    index = drift.HistoryIndex.build(clone, ref_sha, drift.TRACKER_REL)
    rel = f"{drift.TRACKER_REL}/inbox-card.md"
    tree_sha = drift.blob_sha((clone / rel).read_bytes())
    assert tree_sha not in drift.historical_blobs(clone, rel, ref_sha, index), (
        "сцена не воспроизводит дефект: усечённый клон всё ещё видит старую версию")
    # а полный источник её видит — значит разница именно в СПОСОБНОСТИ клона
    full_index = drift.HistoryIndex.build(origin_repo, BRANCH, drift.TRACKER_REL)
    assert tree_sha in drift.historical_blobs(origin_repo, rel, BRANCH, full_index)


def test_truncated_clone_with_capable_mirror_yields_stale_not_diverged(
        tmp_path, origin_repo, monkeypatch):
    """ПРЕДМЕТ: тот же вход + способное зеркало ⇒ `stale`, и выбор НАПЕЧАТАН."""
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    _make_tree_copy_stale(clone, origin_repo)
    report = _analyze(clone, mirror=origin_repo, monkeypatch=monkeypatch)
    assert report.history_state == drift.HISTORY_MEASURED
    assert Path(report.history_repo) == origin_repo
    rejected = dict(report.history_rejected)
    assert str(clone) in rejected, "усечённый клон обязан быть НАЗВАН отвергнутым"
    assert "УСЕЧ" in rejected[str(clone)].upper(), rejected[str(clone)]
    found = _only(report)
    assert found.kind == drift.KIND_STALE
    assert found.history == drift.HISTORY_MEASURED


# ----------------------------------------- третий исход: способного клона НЕТ

def test_no_capable_clone_is_a_named_third_outcome_not_a_verdict(
        tmp_path, origin_repo, monkeypatch):
    """Ни один клон не способен ⇒ `unmeasured` с ПРИЧИНОЙ, а не уверенный `diverged`.

    Прежняя проза утверждала «содержимого дерева НЕТ в истории ref» — измерение,
    которого не было. Класс остаётся консервативным (ручная сверка), но ПРЕТЕНЗИЯ
    на измерение снимается (инв. #17).
    """
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    _make_tree_copy_stale(clone, origin_repo)
    report = _analyze(clone, mirror=None, monkeypatch=monkeypatch)
    assert report.history_state == drift.HISTORY_UNMEASURED
    assert report.history_repo == "", "клон не выбран — печатать его нечем"
    assert report.history_detail, "третий исход обязан нести ПРИЧИНУ"
    found = _only(report)
    assert found.kind == drift.KIND_DIVERGED, "fail-CLOSED: зовём на ручную сверку"
    assert found.history == drift.HISTORY_UNMEASURED
    assert "НЕ ИЗМЕРЕНО" in found.detail
    assert "НЕТ в истории" not in found.detail, (
        "непроверенное утверждение об истории обязано исчезнуть из прозы находки")


def test_cli_returns_the_not_measured_code_and_still_prints_the_report(
        tmp_path, origin_repo, monkeypatch):
    """Код возврата различает третий исход, а отчёт при этом ПЕЧАТАЕТСЯ целиком.

    Подавить отчёт было бы хуже: `hidden`-находки истории не касаются вовсе и
    потерялись бы вместе с ней.
    """
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    _make_tree_copy_stale(clone, origin_repo)
    (clone / drift.TRACKER_REL / "inbox-only-in-tree.md").write_text(_card(), encoding="utf-8")
    env = dict(os.environ, SPA_ENV="ci",
               **{origin_view.HISTORY_MIRROR_ENV: str(clone / "__none__")})
    res = subprocess.run([sys.executable, str(_SCRIPTS / "check_tracker_drift.py"),
                          "--tracker-dir", str(clone / drift.TRACKER_REL), "--json"],
                         capture_output=True, text=True, env=env)
    assert res.returncode == 2, (res.returncode, res.stdout[-400:], res.stderr[-400:])
    doc = json.loads(res.stdout)
    assert doc["history_state"] == drift.HISTORY_UNMEASURED
    assert doc["history_detail"]
    assert any(f["card_id"] == "inbox-only-in-tree" for f in doc["findings"]), (
        "находки, не зависящие от истории, обязаны уцелеть при третьем исходе")


def test_capable_run_keeps_the_findings_exit_code(tmp_path, origin_repo, monkeypatch):
    """Обратная половина кода возврата: ось измерена ⇒ код снова 1, а не 2."""
    clone = _clone(tmp_path, origin_repo, "full", depth=None)
    _make_tree_copy_stale(clone, origin_repo)
    env = dict(os.environ, SPA_ENV="ci",
               **{origin_view.HISTORY_MIRROR_ENV: str(clone / "__none__")})
    res = subprocess.run([sys.executable, str(_SCRIPTS / "check_tracker_drift.py"),
                          "--tracker-dir", str(clone / drift.TRACKER_REL), "--json"],
                         capture_output=True, text=True, env=env)
    assert res.returncode == 1, (res.returncode, res.stderr[-400:])
    assert json.loads(res.stdout)["history_state"] == drift.HISTORY_MEASURED


# ----------------------------------- «полный, но о ДРУГОМ main» — тоже не ответ

def test_a_complete_mirror_without_the_ref_commit_is_refused_by_name(
        tmp_path, origin_repo, monkeypatch):
    """Полное зеркало, не знающее ЭТОГО коммита, ответило бы о ДРУГОМ `main`.

    Способность — ДВА вопроса, и второй из первого не следует. Отказ обязан назвать
    причину именно так, иначе «полный клон» читалось бы как «годный клон».
    """
    other = tmp_path / "other"
    other.mkdir()
    _git(other.parent, "init", "-q", "-b", BRANCH, str(other))
    (other / "readme.md").write_text("чужая история", encoding="utf-8")
    _commit(other, "чужой main")
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    _make_tree_copy_stale(clone, origin_repo)
    report = _analyze(clone, mirror=other, monkeypatch=monkeypatch)
    assert report.history_state == drift.HISTORY_UNMEASURED
    #: ГРАНИЦА, названная вслух: при отказе структурного перечня нет — канонская дверь
    #: отдаёт причины ТОЛЬКО сообщением, а своя копия обхода кандидатов запрещена.
    #: Машинное значение исхода несёт `history_state`; имя клона — объяснение.
    assert report.history_rejected == ()
    assert str(other) in report.history_detail, report.history_detail
    assert "НЕТ" in report.history_detail, report.history_detail
    assert str(clone) in report.history_detail, "усечённый клон тоже обязан быть НАЗВАН"


# ------------------------------------------- ось `deleted_on_origin` — та же дверь

def test_deletion_beyond_the_shallow_boundary_is_not_called_undelivered(
        tmp_path, origin_repo, monkeypatch):
    """`deleted_on_origin` против `undelivered` делит ТА ЖЕ история пути.

    Закрыть одну ось и забыть вторую — «половина починки, оставившая второй сайт».
    """
    _git(origin_repo, "rm", "-q", f"{drift.TRACKER_REL}/inbox-card.md")
    _commit(origin_repo, "карточка удалена на origin")
    for i in range(6, 10):
        (origin_repo / f"filler{i}.txt").write_text(str(i), encoding="utf-8")
        _commit(origin_repo, f"наполнитель {i}")
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    (clone / drift.TRACKER_REL).mkdir(parents=True, exist_ok=True)
    (clone / drift.TRACKER_REL / "inbox-card.md").write_text(_card(), encoding="utf-8")

    blind = _analyze(clone, mirror=None, monkeypatch=monkeypatch)
    f_blind = _only(blind)
    assert f_blind.kind == drift.KIND_UNDELIVERED
    assert f_blind.history == drift.HISTORY_UNMEASURED
    assert "НЕ ИЗМЕРЕНО" in f_blind.detail
    assert "не доставлена" not in f_blind.detail, (
        "непроверенное «на ref её не было никогда» обязано исчезнуть из прозы")

    seeing = _analyze(clone, mirror=origin_repo, monkeypatch=monkeypatch)
    f_seeing = _only(seeing)
    assert f_seeing.kind == drift.KIND_DELETED, "способный клон видит, что путь на ref ЖИЛ"
    assert f_seeing.history == drift.HISTORY_MEASURED


# ---------------------------------------------------- дверь ОДНА, своей копии нет

def test_the_capability_question_has_exactly_one_door():
    """`pick_history_repo` ЗОВЁТ канонскую дверь и своей копии вопроса не держит.

    Меряется AST, а не подстрокой: слово `--is-shallow-repository` живёт в прозе
    отказов и докстрингов этого же модуля, и мерка подстрокой краснела бы на
    ОБЪЯСНЕНИИ меры. Вопрос «есть ли свой зов» разрешим только по аргументам зовов.
    """
    #: Два исхода оси обязаны РАЗЛИЧАТЬСЯ значением. Все прочие сцены сверяют вердикт с
    #: КОНСТАНТАМИ того же модуля, то есть сами с собой: склей их в одну строку — и
    #: каждая такая сверка станет тавтологией, а третий исход сольётся с соседним молча.
    assert drift.HISTORY_MEASURED != drift.HISTORY_UNMEASURED, (
        "исходы оси истории неразличимы значением — сверка вердикта с константой модуля "
        "превратилась в тавтологию (инв. #17)")
    tree = ast.parse((_SCRIPTS / "check_tracker_drift.py").read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "pick_history_repo")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "pick_history_clone" in called, "дверь способности обязана быть ВВЕЗЕНА и ПОЗВАНА"
    imported = {a.name for n in ast.walk(fn) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert {"pick_history_clone", "_history_mirror"} <= imported, imported
    #: Своя копия вопроса — это ЛИТЕРАЛ В АРГУМЕНТЕ зова, а не слово в тексте
    #: (урок «дверь в константе невидима переписи»: argv виден только так).
    own = [a.value for call in ast.walk(tree) if isinstance(call, ast.Call)
           for a in call.args
           if isinstance(a, ast.Constant) and a.value == "--is-shallow-repository"]
    assert not own, "своя копия вопроса о способности клона запрещена — дверь ОДНА"
    #: ...и сама дверь действительно его задаёт, иначе проверка выше сторожила бы пустоту
    seam = ast.parse(
        (_REPO_ROOT / "spa_core" / "monitoring" / "acceptance_tree_lineage.py")
        .read_text(encoding="utf-8"))
    at_seam = [a.value for call in ast.walk(seam) if isinstance(call, ast.Call)
               for a in call.args
               if isinstance(a, ast.Constant) and a.value == "--is-shallow-repository"]
    assert at_seam, "шов ADR-918 перестал спрашивать способность — мера выше осталась бы без предмета"


def test_a_missing_seam_is_not_measured_rather_than_a_good_clone(tmp_path, origin_repo,
                                                                 monkeypatch):
    """Шов не ввёзся ⇒ НЕ ИЗМЕРЕНО с названной причиной, а не «клон годен».

    Урок `pyflakes`: отсутствие инструмента — самостоятельный третий исход, а не ноль.
    """
    clone = _clone(tmp_path, origin_repo, "full", depth=None)
    sha = _git(clone, "rev-parse", drift.DEFAULT_REF).stdout.strip()
    #: Ломать надо ИМЕННО ввоз, а не зов: подмена атрибута модуля оставила бы ввоз
    #: успешным, и исключение прилетело бы из вызова мимо обработчика — первая
    #: редакция сцены так и сделала, и тест покраснел сырым `ImportError`.
    monkeypatch.setitem(sys.modules, "spa_core.owner_queue.origin_view", None)
    with pytest.raises(drift.Unmeasured) as err:
        drift.pick_history_repo(clone, sha)
    assert "НЕ ИЗМЕРЕНО" in str(err.value), err.value
    assert "не ввезена" in str(err.value), err.value


def test_an_unread_tip_is_refused_by_its_own_cause(tmp_path, origin_repo):
    """Вершина не прочитана ⇒ отказ со СВОЕЙ причиной, а не «коммита нет в клоне».

    Мутационный прогон показал, зачем это отдельная проверка: снятие гейта ИСХОД не
    меняет — канонская дверь всё равно откажет, не найдя пустого коммита. Но ПРИЧИНА
    при этом врёт: «клон полный, но коммита `` в нём НЕТ» посылает читателя чинить
    зеркало, когда сломан `rev-parse` своего клона. Два РАЗНЫХ отказа обязаны быть
    различимы (инв. #17), иначе гейт избыточен и его следовало бы снять.
    """
    clone = _clone(tmp_path, origin_repo, "full", depth=None)
    with pytest.raises(drift.Unmeasured) as err:
        drift.pick_history_repo(clone, "")
    assert "вершина ref не прочитана" in str(err.value), str(err.value)
    assert "в нём НЕТ" not in str(err.value), (
        "причина подменена чужой: читателя послали бы чинить зеркало вместо `rev-parse`")


# ------------------------------------------- история спрашивается SHA, а не ИМЕНЕМ

def test_history_is_asked_of_an_immutable_sha_not_a_ref_name(tmp_path, origin_repo,
                                                             monkeypatch):
    """Выбранный клон не обязан ЗНАТЬ имя `origin/main` — спрашивается sha (ADR-1112 п. 4).

    Источник сцены — обычный репозиторий: ссылки `origin/main` у него НЕТ вовсе.
    Спроси дверь по имени — прогон упал бы «unknown revision», и зелёный исход здесь
    есть замер того, что по имени её не спрашивают.
    """
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    _make_tree_copy_stale(clone, origin_repo)
    assert _git(origin_repo, "rev-parse", "--verify", "-q", drift.DEFAULT_REF,
                check=False).returncode != 0, "сцена: у источника нет ссылки origin/main"
    report = _analyze(clone, mirror=origin_repo, monkeypatch=monkeypatch)
    assert report.history_state == drift.HISTORY_MEASURED
    assert _only(report).kind == drift.KIND_STALE


# -------------------------------------- выбор ПЕЧАТАЕТСЯ, и имя в прозе — ИМЯ

def test_the_chosen_clone_is_printed_in_the_human_report(tmp_path, origin_repo, monkeypatch):
    """Выбор печатается ЧЕЛОВЕКУ, а не только лежит полем.

    Дыра покрытия, найденная спецификацией мутаций: поля `history_repo` сторожили три
    сцены, а строку отчёта — ни одна. Мутация «перестать печатать» пережила бы их все,
    и читатель снова не узнал бы, о чьём `main` ему ответили.
    """
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    _make_tree_copy_stale(clone, origin_repo)
    report = _analyze(clone, mirror=origin_repo, monkeypatch=monkeypatch)
    text = drift.format_report(report)
    assert str(origin_repo) in text, "выбранный клон обязан быть НАПЕЧАТАН"
    assert "ВЫБОР НАПЕЧАТАН" in text
    #: Путь клона карточек печатает и ШАПКА («каталог: …»), поэтому «строка где-то есть»
    #: тут не различает ничего: мутация «не называть отвергнутых» пережила первую
    #: редакцию этой сцены. Спрашивать надо ОДНУ строку, несущую И метку, И путь.
    rejected_lines = [ln for ln in text.splitlines()
                      if "[отвергнут]" in ln and str(clone) in ln]
    assert len(rejected_lines) == 1, (
        f"отвергнутый кандидат обязан быть НАЗВАН поимённо в своей строке; "
        f"найдено {len(rejected_lines)}")
    assert "УСЕЧ" in rejected_lines[0].upper(), rejected_lines[0]

    blind = _analyze(clone, mirror=None, monkeypatch=monkeypatch)
    blind_text = drift.format_report(blind)
    assert "НЕ ИЗМЕРЕНА" in blind_text, "третий исход обязан быть виден ЧЕЛОВЕКУ"
    assert blind.history_detail.split(":")[0][:20] in blind_text


def test_the_prose_names_the_ref_while_the_graph_is_asked_by_sha(tmp_path, origin_repo,
                                                                 monkeypatch):
    """Человеку печатается ИМЯ ссылки, графу задаётся sha — и это РАЗНЫЕ значения.

    Вторая дыра той же спецификации: подмена `ref_label` на сам `ref` оставила бы все
    вердикты верными, а в прозе находки появился бы сорокзначный sha вместо
    `origin/main`. Читаемость отчёта очереди владельца — не косметика: по нему решают,
    сверять ли карточку руками.
    """
    clone = _clone(tmp_path, origin_repo, "shallow", depth=1)
    _make_tree_copy_stale(clone, origin_repo)
    report = _analyze(clone, mirror=origin_repo, monkeypatch=monkeypatch)
    found = _only(report)
    assert found.kind == drift.KIND_STALE
    assert drift.DEFAULT_REF in found.detail, found.detail
    assert report.ref_sha not in found.detail, (
        "в прозе находки стои́т sha вместо имени ссылки — читателю нужен `origin/main`")
