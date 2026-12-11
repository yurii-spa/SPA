"""Контроль пробы `shallow_clone_door_population_is_measured` (ADR-1226, цикл #1391).

`.claude/rules/acceptance.md` п. 3: новая проба регистрируется только с тестом, где она
**зелена на целом контуре** и **красна на КАЖДОМ порванном звене — с названным звеном**,
и где она **НЕ проходит подстрокой** (ADR-333).

Контур пробы — ДВА предмета, и порвать можно каждый:

* **прибор** `scripts/shallow_clone_door_census.py` — ось класса (хоп через ввоз
  по ФУНКЦИИ, а не по модулю · признак достижимости · спрос способности · вилка ·
  отказ при потере известного члена);
* **шов** `scripts/check_memory_in_git.py` — второй подтверждённый носитель ADR-1225,
  который обязан перестать быть `subject`.

Каждая сцена — ОДНОРАЗОВОЕ дерево (`cp -Rc` не используется: нужен только нужный
подграф, а не репозиторий целиком), и проба зовётся с `repo_root=` этим деревом. Живое
`~/Documents` ни одной сценой не правится.
"""
import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROBE = "shallow_clone_door_population_is_measured"

#: Что обязано лежать в одноразовом дереве, чтобы проба дошла до вердикта.
NEEDED = (
    "scripts/shallow_clone_door_census.py",
    "scripts/check_memory_in_git.py",
    "scripts/check_undelivered_work.py",
    "scripts/reap_stale_worktrees.py",
    "spa_core/monitoring/acceptance_tree_lineage.py",
)


@pytest.fixture(scope="module")
def probes():
    spec = importlib.util.spec_from_file_location(
        "_ca_probe", ROOT / "spa_core" / "monitoring" / "card_acceptance.py")
    mod = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
    spec.loader.exec_module(mod)                  # type: ignore[union-attr]
    return mod


@pytest.fixture
def tree(tmp_path):
    """Одноразовое дерево с РОВНО теми файлами, которые проба спрашивает."""
    for rel in NEEDED:
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)
    return tmp_path


def _patch(tree: Path, rel: str, old: str, new: str) -> None:
    """Правка с ОБЯЗАТЕЛЬНОЙ сверкой якоря: «применено» ≠ «вышло».

    `src.count(old) == 1` — правило не только для мутаций (урок #1390): правка, чей
    якорь встречается не единожды, уезжает не туда, и сцена молча перестаёт быть сценой.
    """
    path = tree / rel
    src = path.read_text(encoding="utf-8")
    assert src.count(old) == 1, (
        f"якорь в {rel} встречается {src.count(old)} раз(а) — сцена не обеспечена")
    path.write_text(src.replace(old, new), encoding="utf-8")


class TestTheWholeContourIsGreen:
    def test_the_live_tree_satisfies_the_probe(self, probes):
        state, why = probes.PROBES[PROBE](None)
        assert state == probes.SATISFIED, why
        assert "ВИЛКА" in why, "население названо скаляром — а карточка просит замера"

    def test_the_disposable_tree_satisfies_it_too(self, probes, tree):
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.SATISFIED, why


class TestEveryBrokenLinkRedensWithItsLinkNamed:
    def test_a_missing_prober_is_unmeasured_not_a_pass(self, probes, tree):
        (tree / "scripts" / "shallow_clone_door_census.py").unlink()
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.UNMEASURED, why
        assert "прибора нет" in why, why

    def test_an_unimportable_prober_is_unmeasured(self, probes, tree):
        (tree / "scripts" / "shallow_clone_door_census.py").write_text(
            "def broken(:\n", encoding="utf-8")
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.UNMEASURED, why
        assert "не ввезён" in why, why

    def test_the_hop_widened_back_to_the_module_redens(self, probes, tree):
        """Звено: хоп меряется по ФУНКЦИИ. Верни его к МОДУЛЮ — и `_git` станет носителем."""
        _patch(tree, "scripts/shallow_clone_door_census.py",
               'if info["state"] == "unparsed" or not info["doors"]:',
               'if info["state"] == "unparsed" or not info["strict"]:')
        _patch(tree, "scripts/shallow_clone_door_census.py",
               '"capability": capability, "doors": sorted(_asking_functions(tree)),',
               '"capability": capability, "doors": sorted('
               '{n.name for n in ast.walk(tree) '
               'if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}),')
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.NOT_SATISFIED, why
        assert "запускателя" in why, why

    def test_ignoring_capability_redens(self, probes, tree):
        """Звено: спрошенная способность. Выброси её — и прибор обвинит лечение."""
        _patch(tree, "scripts/shallow_clone_door_census.py",
               "    capability = _capability_asked(tree)",
               "    capability = []")
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.NOT_SATISFIED, why
        assert "guarded" in why or "лечение" in why, why

    def test_collapsing_the_weak_axis_into_findings_redens(self, probes, tree):
        """Звено: слабая ось — верхняя граница, а не находка.

        ЯКОРЬ ОБНОВЛЁН циклом #1410 (ADR-1242) и только он: ветвь вердикта перестала
        быть вложенной в `if not asks:` и потеряла четыре пробела отступа. Звено, тело
        подмены и ожидание сцены — те же байт в байт; зубы проверяются тем, что сцена
        по-прежнему требует NOT_SATISFIED. Правка теста НАЗВАНА (инв. #16) и записана
        в журнал недели.
        """
        _patch(tree, "scripts/shallow_clone_door_census.py",
               '            state = "weak" if info["weak"] else "no_question"',
               '            state = "subject" if info["weak"] else "no_question"')
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.NOT_SATISFIED, why
        assert "слабую ось" in why or "вилка" in why, why

    def test_an_unparsed_file_folded_into_clean_redens(self, probes, tree):
        """Звено: НЕ РАЗОБРАНО поднимает верхнюю границу (инв. #17).

        ЯКОРЬ ОБНОВЛЁН циклом #1410 (ADR-1242): выражение верхней границы стало
        многострочным — в состав вошёл род `delegated`. Подмена целит в ТО ЖЕ слагаемое
        (`unparsed`) и обнуляет ровно его; звено и ожидание сцены не тронуты. Правка
        теста НАЗВАНА (инв. #16) и записана в журнал недели.
        """
        _patch(tree, "scripts/shallow_clone_door_census.py",
               '+ len(by_state.get("unparsed", ()))\n',
               '+ 0 * len(by_state.get("unparsed", ()))\n')
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.NOT_SATISFIED, why
        assert "не измерено" in why.lower() or "чисто" in why, why

    def test_losing_the_known_member_control_redens(self, probes, tree):
        """Звено: потеря известного члена ОТКАЗЫВАЕТ, а не отвечает тихо."""
        _patch(tree, "scripts/shallow_clone_door_census.py",
               "    if lost:\n        raise Unmeasured(",
               "    if False:\n        raise Unmeasured(")
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.NOT_SATISFIED, why
        assert "ОТКАЗА" in why, why

    def test_merging_absent_with_lost_redens(self, probes, tree):
        """Звено: «члена нет в дереве» ≠ «мерка потеряла члена» (инв. #17)."""
        _patch(tree, "scripts/shallow_clone_door_census.py",
               "    absent = [m for m in known if not (repo_root / m).is_file()]",
               "    absent = []")
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.NOT_SATISFIED, why
        assert "ПОТЕРЯ мерки" in why or "НАЗВАН" in why, why

    def test_removing_the_seam_from_the_second_carrier_redens(self, probes, tree):
        """Звено: шов у второго носителя ADR-1225. Сними — и он снова `subject`."""
        # Шов — ТРИ места, и снять надо все три: ввоз · выбор клона в `build_report` ·
        # передача `source=` в дверь. Сними одно — и прибор всё ещё видит спрос
        # способности по остальным, то есть сцена перестаёт быть сценой (первая
        # редакция этого теста сняла два из трёх и честно осталась зелёной).
        _patch(tree, "scripts/check_memory_in_git.py",
               "    blob_history_source,\n", "")
        _patch(tree, "scripts/check_memory_in_git.py",
               "    source = blob_history_source(root, base_sha, git=git) if base_sha else None",
               "    source = None")
        _patch(tree, "scripts/check_memory_in_git.py",
               "        return origin_blob_history(root, base_ref, rel, git=git, source=source)",
               "        return origin_blob_history(root, base_ref, rel, git=git)")
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state == probes.NOT_SATISFIED, why
        assert "check_memory_in_git.py" in why and "subject" in why, why


class TestTheProbeDoesNotPassBySubstring:
    """ADR-333: проба, проходящая подстрокой, мерит текст, а не предмет."""

    def test_naming_the_prober_without_a_prober_does_not_satisfy(self, probes, tree):
        (tree / "scripts" / "shallow_clone_door_census.py").write_text(
            '"""Перепись класса «вопрос об ИСТОРИИ без спроса способности клона».\n\n'
            'ВИЛКА 0…0, известные члены увидены все, subject пуст, guarded, weak,\n'
            'unparsed, Unmeasured, population, known_absent.\n"""\n',
            encoding="utf-8")
        state, why = probes.PROBES[PROBE](None, repo_root=str(tree))
        assert state != probes.SATISFIED, (
            "проба зачла ДОКСТРИНГ, в котором названы все её слова, за работающий "
            "прибор — она мерит текст, а не исход")
