"""Страж перезаписи сначала спрашивает, СПОСОБЕН ли клон ответить (ADR-1232).

Класс — тот же, что ADR-918 / ADR-1225: **вопрос об ИСТОРИИ, заданный клону, у
которого истории нет.** Носитель здесь — `push_to_github.base_version`, и его
читателем является КАЖДАЯ доставка КАЖДОГО цикла.

ЧТО БЫЛО. `base_version` спрашивал
`merge-base --is-ancestor HEAD refs/remotes/origin/<ветка>` и ОТРИЦАТЕЛЬНЫЙ
ответ принимал за ответ. На усечённом графе «не предок» НЕОТЛИЧИМО от «предок,
которого здесь нет», и git молчит — код возврата тот же.

ЗАМЕР, ради которого написана батарея (цикл #1397, живой прод-клон против
полного зеркала): прод-клон `~/Documents/SPA_Claude` УСЕЧЁН, от его
`refs/remotes/origin/main` достижим РОВНО ОДИН коммит. Дерево на ПРЕДЫДУЩЕЙ
вершине (настоящий предок сегодняшней) дало в усечённом клоне «не предок», а в
полном зеркале — «предок». Ответ был НЕВЕРЕН, а причина при нём ВЫДУМАНА:
«копия не основана на ветке доставки» — про worktree, сделанный ровно от этой
ветки.

Ошибка шла в ДВЕ стороны: у КОДА `DIVERGENCE_UNMEASURED` это нота, пуш идёт и
страж МОЛЧА слепнет; у ОБЩЕЙ ПАМЯТИ это отказ с ложной причиной, и совет при
нём неисполним — копия уже от ветки доставки, поэтому единственным рычагом
оставался `--allow-overwrite`, то есть СНЯТИЕ стража.

ГРАНИЦА, которую эти тесты стерегут В ОБЕ СТОРОНЫ, и она несущая.
Положительный ответ (`rc == 0`) верен и на усечённом графе — наличие пути
ДОКАЗЫВАЕТ предка. Спроси способность на обоих ответах, и каждый пуш общей
памяти из любого усечённого worktree стал бы отказом: «починка» запретила бы
доставку (краснота на ВЕРНОМ состоянии, урок ADR-1073). Поэтому здесь столько
же контролей «способность НЕ спрошена и база ИЗМЕРЕНА», сколько контролей
«род назван».

ВЕРДИКТ НЕ МЕНЯЕТСЯ НИ У ОДНОГО ИСХОДА — все роды остаются `unmeasured`, и это
проверяется отдельно: правка меняет РОД и ПРИЧИНУ, а не поведение стража.

Сцены идут на НАСТОЯЩЕМ git и настоящем `base_version_detail`; усечение графа
делается настоящим `git fetch --depth=1`, а не подменой. Имя ветки — ВХОД
сцены (`git init -b`), потому что `init.defaultBranch` у хоста не объявлен
(`.claude/rules/deployment.md`, § «GIT-ОКРУЖЕНИЕ в тестах»). Литеральных дат
нет по построению: понятия свежести в предмете нет вовсе.

Запуск: python3 -m pytest spa_core/tests/test_delivery_base_clone_capability.py -v
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BRANCH = "main"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ptg():
    return _load("ptg_base_clone_capability", "push_to_github.py")


def _git(cwd, *args):
    r = subprocess.run(["git", "-C", str(cwd), *args],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"git {args} упал: {r.stderr or r.stdout}"
    return r.stdout.strip()


def _origin_with_history(tmp_path, commits: int = 5) -> Path:
    """Репозиторий-источник с ИЗВЕСТНОЙ историей. Имя ветки — вход сцены."""
    repo = tmp_path / "origin_repo"
    repo.mkdir()
    _git(repo, "init", "-b", BRANCH, "-q")
    _git(repo, "config", "user.email", "scene@example.invalid")
    _git(repo, "config", "user.name", "scene")
    for i in range(commits):
        (repo / "f.txt").write_text("\n".join(f"line{j}" for j in range(i + 1)),
                                    encoding="utf-8")
        _git(repo, "add", "f.txt")
        _git(repo, "commit", "-qm", f"c{i}")
    return repo


def _clone(tmp_path, origin: Path, name: str) -> Path:
    work = tmp_path / name
    _git(tmp_path, "clone", "-q", str(origin), name)
    _git(work, "config", "user.email", "scene@example.invalid")
    _git(work, "config", "user.name", "scene")
    return work


# ──────────────────────────────────────────────────────────────────────────────
# Сцена класса: граф усечён, а HEAD — НАСТОЯЩИЙ предок ветки доставки
# ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def truncated(tmp_path):
    """Клон, у которого HEAD — предок `origin/main`, а граф это сказать не может.

    Сцена ДИФФЕРЕНЦИАЛЬНАЯ по построению: до усечения `--is-ancestor` отвечает
    «предок», после — «не предок», при НЕИЗМЕННЫХ коммитах. Истина снимается у
    репозитория-источника, то есть у ПОЛНОГО графа, а не у подменённого git.
    """
    origin = _origin_with_history(tmp_path)
    ancestor = _git(origin, "rev-parse", f"{BRANCH}~2")
    work = _clone(tmp_path, origin, "work")
    _git(work, "checkout", "-q", "--detach", ancestor)

    before = subprocess.run(
        ["git", "-C", str(work), "merge-base", "--is-ancestor", "HEAD",
         f"refs/remotes/origin/{BRANCH}"], capture_output=True, timeout=60)
    assert before.returncode == 0, (
        "предпосылка сцены НЕ ОБЕСПЕЧЕНА: до усечения HEAD обязан быть предком")

    subprocess.run(["git", "-C", str(work), "fetch", "-q", "--depth=1",
                    "origin", BRANCH], capture_output=True, timeout=120)
    assert _git(work, "rev-parse", "--is-shallow-repository") == "true", (
        "предпосылка сцены НЕ ОБЕСПЕЧЕНА: клон обязан стать усечённым")
    after = subprocess.run(
        ["git", "-C", str(work), "merge-base", "--is-ancestor", "HEAD",
         f"refs/remotes/origin/{BRANCH}"], capture_output=True, timeout=60)
    assert after.returncode != 0, (
        "предпосылка сцены НЕ ОБЕСПЕЧЕНА: усечённый граф обязан ответить «не предок»")
    truth = subprocess.run(
        ["git", "-C", str(origin), "merge-base", "--is-ancestor", ancestor, BRANCH],
        capture_output=True, timeout=60)
    assert truth.returncode == 0, (
        "предпосылка сцены НЕ ОБЕСПЕЧЕНА: в ПОЛНОМ графе HEAD обязан быть предком")
    return work


def test_truncated_graph_is_named_a_truncated_graph(ptg, truncated):
    """Род — `shallow_clone`, а не «копия не с той ветки»."""
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "unmeasured"
    assert doc["kind"] == ptg.BASE_UNMEASURED_SHALLOW, doc


def test_truncated_graph_does_not_claim_the_copy_is_off_branch(ptg, truncated):
    """ЛОЖНАЯ причина не произносится: копия сделана ровно от ветки доставки."""
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert "не основана на ветке доставки" not in doc["reason"], doc["reason"]
    assert "УСЕЧ" in doc["reason"].upper(), doc["reason"]


def test_truncated_graph_names_the_repair_that_works(ptg, truncated):
    """Совет — углубить граф; `--allow-overwrite` назван НЕ починкой."""
    reason = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)["reason"]
    assert "unshallow" in reason or "deepen" in reason, reason
    assert "СНИМАЕТ стража" in reason, reason


# ──────────────────────────────────────────────────────────────────────────────
# Обратная половина: ПОЛНЫЙ клон, и отрицательный ответ ЕСТЬ ответ
# ──────────────────────────────────────────────────────────────────────────────

def test_complete_clone_off_branch_keeps_the_old_true_answer(ptg, tmp_path):
    """Копия честно не с ветки доставки ⇒ род `off_branch`, текст прежний."""
    origin = _origin_with_history(tmp_path)
    work = _clone(tmp_path, origin, "work")
    _git(work, "checkout", "-q", "-b", "side")
    (work / "f.txt").write_text("своё", encoding="utf-8")
    _git(work, "add", "f.txt")
    _git(work, "commit", "-qm", "своё поверх")
    assert _git(work, "rev-parse", "--is-shallow-repository") == "false"

    doc = ptg.base_version_detail(work / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "unmeasured"
    assert doc["kind"] == ptg.BASE_UNMEASURED_OFF_BRANCH, doc
    assert "не основана на ветке доставки" in doc["reason"], doc["reason"]


# ──────────────────────────────────────────────────────────────────────────────
# НЕСУЩАЯ граница: положительный ответ верен и на усечённом графе
# ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def truncated_at_tip(tmp_path):
    """Усечённый клон, стоящий НА вершине ветки доставки — штатное дерево цикла."""
    origin = _origin_with_history(tmp_path)
    work = _clone(tmp_path, origin, "work")
    subprocess.run(["git", "-C", str(work), "fetch", "-q", "--depth=1",
                    "origin", BRANCH], capture_output=True, timeout=120)
    _git(work, "checkout", "-q", "--detach", f"refs/remotes/origin/{BRANCH}")
    assert _git(work, "rev-parse", "--is-shallow-repository") == "true", (
        "предпосылка сцены НЕ ОБЕСПЕЧЕНА: клон обязан быть усечённым")
    return work


def test_positive_answer_on_a_truncated_graph_still_measures_the_base(
        ptg, truncated_at_tip):
    """Штатное дерево цикла усечено — и база обязана остаться ИЗМЕРЕННОЙ.

    Это контроль ПРОТИВ «починки», которая спрашивает способность на обоих
    ответах: она превратила бы каждый пуш общей памяти из любого усечённого
    worktree в отказ.
    """
    doc = ptg.base_version_detail(truncated_at_tip / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "measured", doc
    assert doc["kind"] is None, doc
    assert doc["blob"], doc


def test_the_capability_door_is_not_asked_on_a_positive_answer(
        ptg, truncated_at_tip, monkeypatch):
    """И способность при положительном ответе НЕ СПРАШИВАЕТСЯ вовсе.

    Мерится ЗНАЧЕНИЕМ (дверь, позванная в этой сцене, роняет сцену), а не
    чтением кода: «зов есть внутри функции» — половина вопроса.
    """
    called = []

    def _boom(parent):
        called.append(str(parent))
        raise AssertionError("способность спрошена при положительном ответе")

    monkeypatch.setattr(ptg, "ancestry_answerable", _boom)
    doc = ptg.base_version_detail(truncated_at_tip / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "measured", doc
    assert called == [], called


# ──────────────────────────────────────────────────────────────────────────────
# Остальные роды — РАЗЛИЧИМЫ (инв. #17), а не слиты в одну строку
# ──────────────────────────────────────────────────────────────────────────────

def test_unresolvable_ref_is_its_own_kind(ptg, tmp_path):
    """«Ссылка не разрешается» ≠ «HEAD не предок», и различает их КОД зова.

    Второго чтения `origin/<ветка>` здесь нет по построению: оно нарастило бы
    долг ADR-1112 и собственный гейт пушера отказал бы кодом 20 (замер #1397).
    Коды сняты у настоящего git: 0 · 1 · 128.
    """
    origin = _origin_with_history(tmp_path)
    work = _clone(tmp_path, origin, "work")
    _git(work, "update-ref", "-d", f"refs/remotes/origin/{BRANCH}")
    doc = ptg.base_version_detail(work / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "unmeasured"
    assert doc["kind"] == ptg.BASE_UNMEASURED_REF_UNRESOLVED, doc
    assert "код 128" in doc["reason"], doc["reason"]


def test_the_pusher_adds_no_new_named_read_of_the_delivery_ref(ptg):
    """Чтений `refs/remotes/origin/<ветка>` по имени в этой двери РОВНО одно.

    Положительный контроль на долг ADR-1112: добавь сюда `rev-parse --verify
    <ref>` — и гейт свежести ссылки откажет доставке кодом 20.
    """
    import inspect
    # Спрашиваем ТУ функцию, в теле которой зов и живёт: имя функции входит в
    # личность чтения, которую мерит храповик ADR-1112, поэтому реализация
    # осталась в `base_version`, а `base_version_detail` — переходник.
    src = inspect.getsource(ptg.base_version)
    assert src.count("refs/remotes/origin/") == 1, src
    assert "refs/remotes/origin/" not in inspect.getsource(ptg.base_version_detail)


def test_not_a_git_copy_is_its_own_kind(ptg, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "f.txt").write_text("без git", encoding="utf-8")
    doc = ptg.base_version_detail(plain / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "unmeasured"
    assert doc["kind"] == ptg.BASE_UNMEASURED_NO_GIT, doc


def test_absent_directory_is_its_own_kind(ptg, tmp_path):
    doc = ptg.base_version_detail(tmp_path / "нет" / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "unmeasured"
    assert doc["kind"] == ptg.BASE_UNMEASURED_NO_TREE, doc


def test_absent_path_in_base_is_not_an_unmeasured_base(ptg, tmp_path):
    """Новый файл — `absent_in_base`, и рода причины у него НЕТ."""
    origin = _origin_with_history(tmp_path)
    work = _clone(tmp_path, origin, "work")
    (work / "новый.txt").write_text("новый", encoding="utf-8")
    doc = ptg.base_version_detail(work / "новый.txt", "новый.txt", BRANCH)
    assert doc["state"] == "absent_in_base", doc
    assert doc["kind"] is None, doc


# ──────────────────────────────────────────────────────────────────────────────
# Прибор способности сам может не ответить — это ТРЕТИЙ исход, не «полный»
# ──────────────────────────────────────────────────────────────────────────────

def test_capability_prober_that_cannot_answer_is_not_read_as_complete(
        ptg, truncated, monkeypatch):
    """Прибор молчит ⇒ род `capability_unmeasured`, а не ложная причина."""
    monkeypatch.setattr(ptg, "ancestry_answerable",
                        lambda parent: {"state": "unmeasured",
                                        "reason": "прибор не ввозится: сцена"})
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert doc["kind"] == ptg.BASE_UNMEASURED_CAPABILITY, doc
    assert "не основана на ветке доставки" not in doc["reason"], doc["reason"]


def test_capability_prober_returning_nonsense_is_unmeasured(ptg, tmp_path):
    """Непонятный ответ прибора — `unmeasured`, а не «полный» по умолчанию."""
    assert ptg.ancestry_answerable(tmp_path / "нет такого каталога")["state"] \
        == "unmeasured"


def test_capability_door_is_the_adr918_one_not_a_private_copy(ptg):
    """Дверь ОДНА: своя копия разошлась бы с прибором класса."""
    from spa_core.monitoring import acceptance_tree_lineage as atl
    src = Path(ROOT / "push_to_github.py").read_text(encoding="utf-8")
    assert "from spa_core.monitoring.acceptance_tree_lineage import " \
           "history_completeness" in src, "ввоза канонической двери в пушере нет"
    assert hasattr(atl, "history_completeness")


# ──────────────────────────────────────────────────────────────────────────────
# Переходник и читатель вердикта
# ──────────────────────────────────────────────────────────────────────────────

def test_base_version_stays_a_three_tuple_over_one_implementation(ptg, truncated):
    """Арность прежняя, и это ТА ЖЕ реализация, а не вторая копия разбора."""
    detail = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    state, blob, reason = ptg.base_version(truncated / "f.txt", "f.txt", BRANCH)
    assert (state, blob, reason) == (detail["state"], detail["blob"],
                                     detail["reason"])


def test_divergence_verdict_carries_the_kind_as_a_value(ptg, truncated):
    """Род доезжает до читателя ЗНАЧЕНИЕМ, а не разбором строки причины."""
    verdict = ptg.divergence_verdict(truncated / "f.txt", "f.txt",
                                     "0" * 40, BRANCH)
    assert verdict["state"] == ptg.DIVERGENCE_UNMEASURED, verdict
    assert verdict["base_kind"] == ptg.BASE_UNMEASURED_SHALLOW, verdict


def test_the_verdict_itself_did_not_move(ptg, truncated, tmp_path):
    """Поведение стража прежнее: ВСЕ роды дают `DIVERGENCE_UNMEASURED`.

    Правка меняет РОД и ПРИЧИНУ. Если бы она двигала вердикт, она меняла бы
    денежный путь доставки — а это другое решение и другой разговор.
    """
    plain = tmp_path / "plain2"
    plain.mkdir()
    (plain / "f.txt").write_text("без git", encoding="utf-8")
    for abs_path in (truncated / "f.txt", plain / "f.txt"):
        verdict = ptg.divergence_verdict(abs_path, "f.txt", "0" * 40, BRANCH)
        assert verdict["state"] == ptg.DIVERGENCE_UNMEASURED, (abs_path, verdict)


# ──────────────────────────────────────────────────────────────────────────────
# Отказ общей памяти: совет обязан быть ИСПОЛНИМЫМ
# ──────────────────────────────────────────────────────────────────────────────

#: Содержимое, которое «лежит на remote» в сцене отказа. РАВНО нашей копии
#: намеренно: иначе первым заговорил бы страж потери записей, и сцена
#: опозналась бы не по своей причине («ранний отказ ВЫШЕ переписывает сцену
#: НИЖЕ»). Фид ИНЪЕКТИРОВАН, живой сети здесь нет (`.claude/rules/adapters.md`).
SCENE_REMOTE = "моя запись\n"


def _refusal_text(ptg, work: Path, repo_path: str, monkeypatch) -> str:
    monkeypatch.setattr(ptg, "get_file_content",
                        lambda *a, **k: SCENE_REMOTE.encode("utf-8"))
    with pytest.raises(ptg.DivergenceRefused) as exc:
        ptg.guard_overwrite("token-сцены", "owner/repo", BRANCH, repo_path,
                            work / Path(repo_path).name,
                            SCENE_REMOTE.encode("utf-8"), "0" * 40)
    text = str(exc.value)
    assert isinstance(exc.value, ptg.UnmeasuredBaseRefused), (
        f"сцена опознана НЕ ПО ПРИЧИНЕ: отказал другой страж — {text}")
    return text


def test_shared_memory_refusal_on_a_truncated_clone_points_at_the_graph(
        ptg, truncated, monkeypatch):
    """Углубить граф — да; «пересобрать копию от ветки» — уже сделано."""
    (truncated / "STATE.md").write_text(SCENE_REMOTE, encoding="utf-8")
    text = _refusal_text(ptg, truncated, "docs/STATE.md", monkeypatch)
    assert "unshallow" in text or "deepen" in text, text
    assert "СНИМАЕТ стража" in text, text
    # Ветку совета отличает именно ОТСУТСТВИЕ прежнего рецепта: строка ПРИЧИНЫ
    # у рода `shallow_clone` сама несёт «unshallow», поэтому проверка выше
    # зелена и при перепутанных ветках (замер #1397 — мутация 10 убивалась
    # соседями, а ожидаемый убийца молчал).
    assert "worktree от" not in text, text


def test_shared_memory_refusal_on_a_complete_clone_keeps_the_old_advice(
        ptg, tmp_path, monkeypatch):
    """У честного `off_branch` совет прежний — его правка была бы регрессией."""
    origin = _origin_with_history(tmp_path)
    work = _clone(tmp_path, origin, "work")
    _git(work, "checkout", "-q", "-b", "side")
    (work / "f.txt").write_text("своё", encoding="utf-8")
    _git(work, "add", "f.txt")
    _git(work, "commit", "-qm", "своё поверх")
    (work / "STATE.md").write_text(SCENE_REMOTE, encoding="utf-8")
    text = _refusal_text(ptg, work, "docs/STATE.md", monkeypatch)
    assert "worktree от" in text, text
    assert "unshallow" not in text, text


# ──────────────────────────────────────────────────────────────────────────────
# Контроли, РАЗЛИЧАЮЩИЕ через ДАВНЮЮ дверь
# ──────────────────────────────────────────────────────────────────────────────
# Большинство проверок выше на дереве без починки падают от ОТСУТСТВИЯ ИМЕНИ
# (`base_version_detail` там нет), а это слабое различение: так покраснела бы и
# мерка, ничего не измеряющая. Эти две спрашивают ДАВНИЕ, уже существовавшие
# двери (`divergence_verdict`, `base_version`) и краснеют на ПОВЕДЕНИИ.

def test_old_door_stops_claiming_a_false_cause_on_a_truncated_clone(
        ptg, truncated):
    """`divergence_verdict` — дверь ДАВНЯЯ, и ложной причины в ней больше нет."""
    reason = ptg.divergence_verdict(truncated / "f.txt", "f.txt",
                                    "0" * 40, BRANCH)["reason"]
    assert "не основана на ветке доставки" not in reason, reason


def test_old_three_tuple_door_stops_claiming_a_false_cause(ptg, truncated):
    """То же у `base_version`: читатели, не знающие о роде, тоже не обманываются."""
    _, _, reason = ptg.base_version(truncated / "f.txt", "f.txt", BRANCH)
    assert "не основана на ветке доставки" not in reason, reason
    assert "УСЕЧ" in reason.upper(), reason


# ──────────────────────────────────────────────────────────────────────────────
# Дверь способности ЖИВАЯ, а не упомянутая
# ──────────────────────────────────────────────────────────────────────────────

def test_capability_answer_comes_from_the_adr918_door_by_value(
        ptg, truncated, monkeypatch):
    """Подмена КАНОНИЧЕСКОЙ двери меняет ответ ⇒ ввоз живой, не декоративный.

    Мерка ЗНАЧЕНИЕМ, а не вхождением слова в исходник: «имя упомянуто» и
    «ответ приходит оттуда» — разные утверждения.
    """
    from spa_core.monitoring import acceptance_tree_lineage as atl
    # Сцена подаёт «полный» на ЗАВЕДОМО усечённом клоне: ответ двери обязан
    # прийти от подмены, а не от настоящего git. Значение выбрано ПРОТИВОПОЛОЖНЫМ
    # настоящему — мерка, ждущая того же, что навязала бы константа, ничего не
    # различает (замер #1397: мутация «ответ двери подменён константой
    # `complete`» убивалась соседями, а эта проверка её не видела).
    monkeypatch.setattr(atl, "history_completeness",
                        lambda repo: {"state": "complete",
                                      "reachable_from_head": 1})
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert doc["kind"] == ptg.BASE_UNMEASURED_OFF_BRANCH, doc
    # И обратная половина той же двери: подмена на «усечён» в ПОЛНОМ клоне.
    monkeypatch.setattr(atl, "history_completeness",
                        lambda repo: {"state": "shallow", "reason": "сцена"})
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert doc["kind"] == ptg.BASE_UNMEASURED_SHALLOW, doc


def test_unknown_capability_state_is_unmeasured_not_complete(
        ptg, truncated, monkeypatch):
    """Прибор ответил словом вне словаря ⇒ `unmeasured`, а не «полный»."""
    from spa_core.monitoring import acceptance_tree_lineage as atl
    monkeypatch.setattr(atl, "history_completeness",
                        lambda repo: {"state": "как-то так"})
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert doc["kind"] == ptg.BASE_UNMEASURED_CAPABILITY, doc


def test_capability_prober_that_raises_is_unmeasured_not_complete(
        ptg, truncated, monkeypatch):
    """Упавший прибор — тоже третий исход, а не молчаливое «полный»."""
    from spa_core.monitoring import acceptance_tree_lineage as atl

    def _boom(repo):
        raise RuntimeError("сцена: прибор упал")

    monkeypatch.setattr(atl, "history_completeness", _boom)
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert doc["kind"] == ptg.BASE_UNMEASURED_CAPABILITY, doc
    assert "упал" in doc["reason"], doc["reason"]


# ──────────────────────────────────────────────────────────────────────────────
# Совет при НЕИЗМЕРЕННОЙ способности — тот же, что при усечении
# ──────────────────────────────────────────────────────────────────────────────

def test_refusal_advice_covers_capability_unmeasured_too(
        ptg, truncated, monkeypatch):
    """Оба рода «граф не ответил» ведут к УГЛУБЛЕНИЮ, а не к снятию стража.

    Без этой сцены мутация «оставить в перечне только `shallow_clone`»
    пережила бы прогон: перечень родов мутации невидим сам по себе.
    """
    from spa_core.monitoring import acceptance_tree_lineage as atl
    monkeypatch.setattr(atl, "history_completeness",
                        lambda repo: {"state": "unmeasured",
                                      "reason": "сцена: способность не измерена"})
    (truncated / "STATE.md").write_text(SCENE_REMOTE, encoding="utf-8")
    text = _refusal_text(ptg, truncated, "docs/STATE.md", monkeypatch)
    assert "unshallow" in text or "deepen" in text, text
    assert "СНИМАЕТ стража" in text, text


def test_capability_prober_answering_with_a_non_dict_is_unmeasured(
        ptg, truncated, monkeypatch):
    """Прибор ответил НЕ СЛОВАРЁМ ⇒ `unmeasured`, и дверь не падает.

    Сцена дописана ПОСЛЕ мутационного прогона #1397: мутация «сверка ответа
    прибора со словарём снята» ПЕРЕЖИЛА первый прогон, и это была дыра СЦЕНЫ,
    а не эквивалентность — замером показано, что без сверки не-словарь уезжает
    дальше и `cap.get` роняет дверь доставки вместо отказа. Выжившую мутацию
    записывают и закрывают СЦЕНОЙ, а не убирают из спецификации.
    """
    from spa_core.monitoring import acceptance_tree_lineage as atl
    monkeypatch.setattr(atl, "history_completeness", lambda repo: "complete")
    assert ptg.ancestry_answerable(truncated)["state"] == "unmeasured"
    doc = ptg.base_version_detail(truncated / "f.txt", "f.txt", BRANCH)
    assert doc["state"] == "unmeasured", doc
    assert doc["kind"] == ptg.BASE_UNMEASURED_CAPABILITY, doc
