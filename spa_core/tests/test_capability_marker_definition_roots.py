"""Сторож перечня способности НЕ ИМЕЕТ ПРАВА искать определение в списке файлов.

Предмет — карточка `inbox-perepis-klassa-usechennogo-klona-ne-zasc` (цикл #1442,
ADR-1272). `scripts/shallow_clone_door_census.py` ищет по всему дереву один класс
дефекта: «программа спросила историю репозитория у клона, который её не знает
целиком». Починку класса ставит КАНОНИЧЕСКИЙ шов `pick_history_clone`
(`spa_core/owner_queue/origin_view.py`, ADR-1227 и вся цепь ADR-1267…1271) — и
перепись его НЕ ЗАСЧИТЫВАЛА: имени не было в `CAPABILITY_MARKERS` вовсе.

Дописать имя было НЕЛЬЗЯ: сторож самого перечня
(`test_reap_committed_paths_graph_door.TestCapabilityMarkersReachTheDoor`) требовал,
чтобы имя «доходило до единственной двери», и разбирал ПЯТЬ файлов, названных
поимённо, — `spa_core/owner_queue/origin_view.py` среди них не было. Это константа
охвата у прибора, ровно класс ADR-1219: дописанное имя покрасило бы сторожа, поэтому
починка требовала правки ОБОИХ.

**Замер цены (цикл #1442, дерево вершины `5c3664e5a`):** носителей (`subject`) **22**
до правки `scripts/memory_backup.py` каноническим швом и **22** после — число не
сдвинулось ни на один, хотя шов поставлен. После правки обоих мест: **17**,
вилка 22…142 → 17…137, и ни один ОБЪЯВЛЕННЫЙ член класса из виду не потерян.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
#: Пять путей ПРЕЖНЕГО охвата сторожа — здесь они стоя́т СРАВНИВАЕМЫМ значением
#: (словарь меры), а не списком, по которому что-то ищется.
OLD_HARD_CODED_SCOPE = (
    "spa_core/monitoring/acceptance_tree_lineage.py",
    "spa_core/monitoring/push_base_provenance.py",
    "spa_core/monitoring/acceptance_tree.py",
    "scripts/check_undelivered_work.py",
    "scripts/check_memory_in_git.py",
)
CANONICAL_SEAM = "pick_history_clone"


def _census():
    path = ROOT / "scripts" / "shallow_clone_door_census.py"
    if not path.is_file():
        pytest.fail(f"прибора нет в дереве: {path} — мерить нечем")
    spec = importlib.util.spec_from_file_location("shallow_clone_door_census_probe", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# ── перечень называет канонический шов ───────────────────────────────────────

def test_the_allow_list_names_the_canonical_seam():
    """Шов, которым чинится ВЕСЬ класс, обязан быть в перечне признаков починки."""
    census = _census()
    assert CANONICAL_SEAM in census.CAPABILITY_MARKERS, (
        f"`{CANONICAL_SEAM}` не назван в CAPABILITY_MARKERS: перепись не засчитает "
        f"ни одну починку каноническим швом — носитель останется носителем навсегда")


def test_the_single_door_is_declared_next_to_the_list_it_accepts():
    census = _census()
    assert census.SINGLE_CAPABILITY_DOOR == "history_completeness"


# ── охват есть ПЕРЕЧИСЛЕНИЕ, а не список путей ──────────────────────────────

def test_the_seam_is_found_outside_the_five_files_the_old_scope_named():
    """Положительный контроль ОХВАТА: определение живёт ШЕСТЫМ файлом.

    На прежней редакции (пять путей поимённо) этот вердикт был `unreached`, и
    именно он запрещал дописать имя в перечень.
    """
    census = _census()
    verdict = census.marker_reaches_door(CANONICAL_SEAM, ROOT)
    assert verdict["state"] == "reaches", verdict
    assert verdict["path"] not in OLD_HARD_CODED_SCOPE, (
        f"определение нашлось внутри прежнего охвата ({verdict['path']}) — сцена не "
        f"различает перечисление от списка путей и мерила бы НИЧЕГО")
    assert verdict["path"] == "spa_core/owner_queue/origin_view.py", verdict


def test_every_declared_marker_that_is_a_wrapper_reaches_the_door():
    census = _census()
    checked = {}
    for marker in census.CAPABILITY_MARKERS:
        if marker.startswith("--") or marker == census.SINGLE_CAPABILITY_DOOR:
            continue
        checked[marker] = census.marker_reaches_door(marker, ROOT)
    assert checked, "обёрток в перечне нет — сторож мерил бы НИЧЕГО"
    unmeasured = {m: v.get("reason") for m, v in checked.items()
                  if v["state"] == "unmeasured"}
    assert not unmeasured, f"НЕ ИЗМЕРЕНО (это НЕ «не доходит»): {unmeasured}"
    unreached = sorted(m for m, v in checked.items() if v["state"] != "reaches")
    assert unreached == [], unreached


# ── обратная половина: дверь не отвечает «доходит» всем подряд ───────────────

def test_a_name_that_exists_nowhere_does_not_reach(tmp_path):
    census = _census()
    (tmp_path / "a.py").write_text("def other():\n    return 1\n", encoding="utf-8")
    verdict = census.marker_reaches_door("imaginary_capability_name", tmp_path)
    assert verdict["state"] == "unreached", verdict
    assert verdict["scanned"] == 1, verdict


def test_a_definition_that_never_calls_the_door_does_not_reach(tmp_path):
    """Имя на месте, зова двери НЕТ ⇒ `unreached`. Иначе дверь мерила бы ИМЯ."""
    census = _census()
    (tmp_path / "b.py").write_text(
        f"def {CANONICAL_SEAM}(candidates):\n    return candidates[0]\n", encoding="utf-8")
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path)
    assert verdict["state"] == "unreached", verdict
    assert "b.py" in verdict["candidates"], verdict


def test_a_definition_that_calls_the_door_reaches(tmp_path):
    census = _census()
    (tmp_path / "c.py").write_text(
        f"def {CANONICAL_SEAM}(candidates):\n"
        f"    from spa_core.monitoring.acceptance_tree_lineage import history_completeness\n"
        f"    return history_completeness(candidates[0])\n", encoding="utf-8")
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path)
    assert verdict["state"] == "reaches", verdict
    assert verdict["path"] == "c.py", verdict


# ── третий исход различим (инв. #17) ─────────────────────────────────────────

def test_an_empty_enumeration_is_unmeasured_not_unreached(tmp_path):
    census = _census()
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path)
    assert verdict["state"] == "unmeasured", verdict
    assert "НОЛЬ" in verdict["reason"], verdict


def test_a_missing_root_is_unmeasured_and_the_cause_is_the_absent_root(tmp_path):
    """Третий исход спрашивается ПРИЧИНОЙ, а не ярлыком.

    Снятый гейт «корня нет» тоже даёт `unmeasured` — но ПО ДРУГОЙ дороге («перечисление
    дало НОЛЬ файлов»), и сцена, читающая один ярлык, его не различает: мутация
    ВЫЖИВАЕТ при зелёном тесте (замер #1442). «Корня нет» и «корень пуст» — РАЗНЫЕ
    утверждения (инв. #17).
    """
    census = _census()
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path / "нет-такого")
    assert verdict["state"] == "unmeasured", verdict
    assert "корня нет" in verdict["reason"], verdict


def test_a_candidate_that_does_not_parse_is_unmeasured_not_unreached(tmp_path):
    """Кандидат с именем, но без разбора, — НЕ ИЗМЕРЕНО с причиной, а не «не доходит».

    Слей эти два исхода — и «сторож ослеп» стало бы неотличимо от «имя выдумано».
    """
    census = _census()
    (tmp_path / "broken.py").write_text(
        f"def {CANONICAL_SEAM}(:\n", encoding="utf-8")
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path)
    assert verdict["state"] == "unmeasured", verdict
    assert "broken.py" in verdict["reason"], verdict
    assert "НЕ РАЗОБРАН" in verdict["reason"], verdict


# ── сторож перечня спрашивает ЭТУ дверь, а не свою копию ─────────────────────

def test_the_allow_list_guard_asks_the_single_door_and_keeps_no_copy():
    """ПРИСУТСТВИЕ зова меряется AST: подстрока нашлась бы и в докстринге."""
    path = ROOT / "spa_core" / "tests" / "test_reap_committed_paths_graph_door.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    reaches = [n for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == "_reaches_door"]
    assert len(reaches) == 1, "сторожа перечня в файле не одна копия"
    called = {sub.func.attr for sub in ast.walk(reaches[0])
              if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)}
    assert "marker_reaches_door" in called, sorted(called)
    body = ast.dump(reaches[0])
    inside = [rel for rel in OLD_HARD_CODED_SCOPE if rel in body]
    assert inside == [], (
        f"у сторожа осталась СВОЯ копия охвата — пути {inside} стоя́т в его теле; "
        f"перечень принимался бы по двум разным правилам")


# ── ИСХОД переписи: шов засчитан, снятый шов — нет ───────────────────────────

def _tree_with(tmp_path: Path, seam: bool) -> Path:
    repo = tmp_path / ("seam" if seam else "noseam")
    (repo / "scripts").mkdir(parents=True)
    (repo / "spa_core").mkdir(parents=True)
    seam_lines = (
        f"    from spa_core.owner_queue.origin_view import {CANONICAL_SEAM}\n"
        f"    repo, _ = {CANONICAL_SEAM}([root], base)\n" if seam else
        "    repo = root\n")
    (repo / "scripts" / "asker.py").write_text(
        "import subprocess\n\n\n"
        "def ask(root, base):\n"
        f"{seam_lines}"
        "    return subprocess.run(['git', '-C', str(repo), 'rev-list', '--count', base],\n"
        "                          capture_output=True, text=True)\n",
        encoding="utf-8")
    return repo


def test_the_census_counts_a_file_fixed_by_the_canonical_seam_as_guarded(tmp_path):
    census = _census()
    repo = _tree_with(tmp_path, seam=True)
    report = census.run_census(repo, surface_roots=("scripts", "spa_core"), known=())
    state = {e["path"]: e["state"] for e in report["entries"]}
    assert state["scripts/asker.py"] == "guarded", state


def test_the_census_still_calls_the_same_file_a_carrier_when_the_seam_is_removed(tmp_path):
    """Обратная половина: без шва тот же файл обязан остаться НОСИТЕЛЕМ.

    Порви её — и перепись объявляла бы починенным всякого, и число носителей
    падало бы не от починок, а от мерки.
    """
    census = _census()
    repo = _tree_with(tmp_path, seam=False)
    report = census.run_census(repo, surface_roots=("scripts", "spa_core"), known=())
    state = {e["path"]: e["state"] for e in report["entries"]}
    assert state["scripts/asker.py"] == "subject", state


def test_the_census_still_sees_every_declared_member_of_the_class():
    """Расширение перечня не смеет ослепить перепись на ОБЪЯВЛЕННЫХ членах."""
    census = _census()
    assert census.KNOWN_MEMBERS, "объявленных членов нет — сторож мерил бы НИЧЕГО"
    report = census.run_census(ROOT)
    seen = {e["path"]: e["state"] for e in report["entries"]}
    lost = [m for m in census.KNOWN_MEMBERS
            if seen.get(m) not in ("subject", "guarded", "delegated")]
    assert lost == [], f"перепись потеряла объявленных членов класса: {lost}"


# ── дверь мерит ИМЯ определения, а не «любую функцию файла» ──────────────────

def test_a_neighbour_function_calling_the_door_does_not_count_as_the_marker(tmp_path):
    """Определение с ДРУГИМ именем, зовущее дверь, швом НЕ является.

    Без этой сцены мутация «не сверять `node.name` с именем» неотличима от кода:
    в файле, где функция одна, обе редакции отвечают ОДИНАКОВО.
    """
    census = _census()
    (tmp_path / "pair.py").write_text(
        f"def {CANONICAL_SEAM}(candidates):\n"
        f"    return candidates[0]\n\n\n"
        f"def helper(repo):\n"
        f"    from spa_core.monitoring.acceptance_tree_lineage import history_completeness\n"
        f"    return history_completeness(repo)\n", encoding="utf-8")
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path)
    assert verdict["state"] == "unreached", verdict


def test_bytes_that_do_not_decode_are_unmeasured_not_unreached(tmp_path):
    """Нечитаемые байты — ТРЕТИЙ исход с названной причиной, а не «не доходит»."""
    census = _census()
    (tmp_path / "ok.py").write_text("def other():\n    return 1\n", encoding="utf-8")
    (tmp_path / "bad.py").write_bytes(b"\xff\xfe def " + CANONICAL_SEAM.encode() + b"(:\n")
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path)
    assert verdict["state"] == "unmeasured", verdict
    assert "bad.py" in verdict["reason"], verdict
    assert "НЕ ПРОЧИТАН" in verdict["reason"], verdict


def test_the_door_enumerates_nested_directories_not_just_the_root(tmp_path):
    """Перечисление РЕКУРСИВНО: шов живёт в `spa_core/owner_queue/`, не в корне."""
    census = _census()
    nest = tmp_path / "spa_core" / "owner_queue"
    nest.mkdir(parents=True)
    (tmp_path / "top.py").write_text("def other():\n    return 1\n", encoding="utf-8")
    (nest / "origin_view.py").write_text(
        f"def {CANONICAL_SEAM}(candidates):\n"
        f"    from spa_core.monitoring.acceptance_tree_lineage import history_completeness\n"
        f"    return history_completeness(candidates[0])\n", encoding="utf-8")
    verdict = census.marker_reaches_door(CANONICAL_SEAM, tmp_path)
    assert verdict["state"] == "reaches", verdict
    assert verdict["path"].endswith("origin_view.py"), verdict


# ── у САМОЙ пробы приёмки есть сцены, и обе половины ─────────────────────────

PROBE_NAME = "census_counts_the_canonical_history_seam"
#: Файлы, без которых минимальное дерево пробы не поднимется: сам прибор, шов и
#: ОБЪЯВЛЕННЫЕ члены класса (перепись обязана увидеть каждого).
_PROBE_REPO_FILES = (
    "scripts/shallow_clone_door_census.py",
    "scripts/check_undelivered_work.py",
    "scripts/check_memory_in_git.py",
    "scripts/reap_stale_worktrees.py",
    "spa_core/monitoring/acceptance_tree_lineage.py",
    "spa_core/owner_queue/origin_view.py",
)


def _probe():
    from spa_core.monitoring.card_acceptance import PROBES
    assert PROBE_NAME in PROBES, sorted(PROBES)[:5]
    return PROBES[PROBE_NAME]


def _probe_repo(tmp_path: Path, name: str, patches=None) -> Path:
    """Минимальное дерево, на котором проба приёмки меряет ИСХОД.

    Копируются ровно те файлы, которые проба читает: прибор, канонический шов и
    объявленные члены класса. Перепись их только РАЗБИРАЕТ (AST), не исполняет.

    ``patches`` — отображение «путь → правка текста». Правка ОБЯЗАНА что-то менять:
    молчаливо не найденный якорь превратил бы сцену в её же противоположность.
    """
    repo = tmp_path / name
    for rel in _PROBE_REPO_FILES:
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = (ROOT / rel).read_text(encoding="utf-8")
        fn = (patches or {}).get(rel)
        if fn is not None:
            patched = fn(text)
            assert patched != text, f"якорь правки не найден в {rel} — сцена мерила бы НИЧЕГО"
            text = patched
        dst.write_text(text, encoding="utf-8")
    return repo


def _census_patch(old: str, new: str):
    return {"scripts/shallow_clone_door_census.py": lambda t: t.replace(old, new, 1)}


def test_the_acceptance_probe_is_satisfied_on_a_tree_that_counts_the_seam(tmp_path):
    state, why = _probe()(None, repo_root=str(_probe_repo(tmp_path, "good")))
    assert state == "satisfied", why


def test_the_acceptance_probe_refuses_when_the_allow_list_drops_the_seam(tmp_path):
    """База пробы: шов снят из перечня ⇒ носитель остаётся носителем."""
    def drop(text):
        out = text.replace(f'"_clone_can_enumerate", "{CANONICAL_SEAM}")',
                           '"_clone_can_enumerate")')
        assert out != text, "якорь мутации не найден — сцена мерила бы НИЧЕГО"
        return out
    state, why = _probe()(None, repo_root=str(_probe_repo(tmp_path, "dropped", {"scripts/shallow_clone_door_census.py": drop})))
    assert state == "not_satisfied", (state, why)
    assert "guarded" in why, why


def test_the_acceptance_probe_refuses_when_everything_is_called_guarded(tmp_path):
    """Обратная половина пробы: мерка, зеленящая всех, обязана быть поймана."""
    def always(text):
        out = text.replace('            state = "guarded" if info["capability"] else "subject"',
                           '            state = "guarded"')
        assert out != text, "якорь мутации не найден — сцена мерила бы НИЧЕГО"
        return out
    state, why = _probe()(None, repo_root=str(_probe_repo(tmp_path, "always", {"scripts/shallow_clone_door_census.py": always})))
    assert state == "not_satisfied", (state, why)
    assert "subject" in why, why


def test_the_acceptance_probe_reports_unmeasured_when_the_door_is_absent(tmp_path):
    """Прибор без двери — НЕ ИЗМЕРЕНО с причиной, а не «не выполнено»."""
    def blind(text):
        out = text.replace("def marker_reaches_door(", "def _marker_reaches_door_renamed(")
        assert out != text, "якорь мутации не найден — сцена мерила бы НИЧЕГО"
        return out
    state, why = _probe()(None, repo_root=str(_probe_repo(tmp_path, "blind", {"scripts/shallow_clone_door_census.py": blind})))
    assert state == "unmeasured", (state, why)
    # ПРИЧИНА, а не ярлык: без вопроса «есть ли дверь» проба тоже отвечает `unmeasured`,
    # но текстом «сцена пробы не поднялась» (AttributeError внутри `try`), и игла по
    # ИМЕНИ двери прошла бы — имя стои́т в самом сообщении AttributeError (замер #1442).
    assert "у прибора нет двери" in why, why
    assert "marker_reaches_door" in why, why


def test_the_acceptance_probe_reports_unmeasured_when_the_instrument_is_absent(tmp_path):
    repo = _probe_repo(tmp_path, "gone")
    (repo / "scripts" / "shallow_clone_door_census.py").unlink()
    state, why = _probe()(None, repo_root=str(repo))
    assert state == "unmeasured", (state, why)
    # ПРИЧИНА, а не ярлык: без вопроса «есть ли прибор» ввоз падает сам и отвечает
    # «прибор не ввезён» — тот же ярлык ДРУГОЙ дорогой (замер #1442).
    assert "прибора нет в дереве" in why, why


def test_the_acceptance_probe_refuses_when_the_door_reaches_everything(tmp_path):
    """Дверь, отвечающая «доходит» всякому имени, обязана быть поймана пробой."""
    repo = _probe_repo(tmp_path, "reach_all", _census_patch(
        '            if door in ast.dump(node):', '            if True:'))
    state, why = _probe()(None, repo_root=str(repo))
    assert state == "not_satisfied", (state, why)
    assert "unreached" in why, why


def test_the_acceptance_probe_refuses_when_the_third_outcome_is_collapsed(tmp_path):
    """Пустое перечисление, выданное за «не доходит», — предмет пробы, а не деталь."""
    repo = _probe_repo(tmp_path, "collapsed", _census_patch(
        '    if scanned == 0:', '    if False:'))
    state, why = _probe()(None, repo_root=str(repo))
    assert state == "not_satisfied", (state, why)
    assert "unmeasured" in why, why


def test_the_acceptance_probe_refuses_when_the_third_outcome_has_no_cause(tmp_path):
    """Третий исход без ПРИЧИНЫ — не исход; сцена отличает его от исхода с причиной."""
    repo = _probe_repo(tmp_path, "mute", _census_patch(
        '                "reason": f"перечисление дерева {root} дало НОЛЬ файлов `*.py` — "\n'
        '                          f"сторож мерил бы НИЧЕГО"}',
        '                "reason": ""}'))
    state, why = _probe()(None, repo_root=str(repo))
    assert state == "not_satisfied", (state, why)
    assert "ПРИЧИН" in why, why


def test_the_acceptance_probe_refuses_when_the_seam_lives_inside_the_old_scope(tmp_path):
    """Определение внутри ПЯТИ прежних путей сцену охвата не различает — проба отказывает.

    Сцена естественная, а не выдуманная: шов перенесён в `check_memory_in_git.py` —
    один из пяти файлов, которые прежний сторож разбирал поимённо.
    """
    def strip_seam(text):
        return text.replace(f"def {CANONICAL_SEAM}(", f"def _{CANONICAL_SEAM}_moved(", 1)

    def plant_seam(text):
        return text + (
            f"\n\ndef {CANONICAL_SEAM}(candidates):\n"
            f"    from spa_core.monitoring.acceptance_tree_lineage import history_completeness\n"
            f"    return history_completeness(candidates[0])\n")

    repo = _probe_repo(tmp_path, "oldscope", {
        "spa_core/owner_queue/origin_view.py": strip_seam,
        "scripts/check_memory_in_git.py": plant_seam,
    })
    state, why = _probe()(None, repo_root=str(repo))
    assert state == "not_satisfied", (state, why)
    assert "ПРЕЖНЕГО охвата" in why, why


def test_the_acceptance_probe_reports_unmeasured_when_a_declared_member_is_lost(tmp_path):
    """Потеря ОБЪЯВЛЕННОГО члена приходит в пробу ТРЕТЬИМ исходом, а не находкой.

    Отказывает сама перепись (`run_census`), и проба несёт её причину наружу. Своей
    копии этой проверки у пробы нет: ветка была бы НЕДОСТИЖИМА.
    """
    repo = _probe_repo(tmp_path, "lost", _census_patch(
        'def _is_strict_question(lits: list[str]) -> str | None:',
        'def _is_strict_question(lits: list[str]) -> str | None:\n    return None\n'))
    state, why = _probe()(None, repo_root=str(repo))
    assert state == "unmeasured", (state, why)
    assert "потеряла" in why, why


def test_the_acceptance_probe_refuses_when_the_seam_definition_is_gone(tmp_path):
    """Шов, которого в дереве НЕТ, пробу зеленить не вправе.

    Сцена различает ровно гейт «определение доходит до двери»: все прочие ответы в
    ней верны, расходится один.
    """
    repo = _probe_repo(tmp_path, "noseamdef", {
        "spa_core/owner_queue/origin_view.py":
            lambda t: t.replace(f"def {CANONICAL_SEAM}(", f"def _{CANONICAL_SEAM}_moved(", 1),
    })
    state, why = _probe()(None, repo_root=str(repo))
    assert state == "not_satisfied", (state, why)
    assert "не доходит" in why, why
