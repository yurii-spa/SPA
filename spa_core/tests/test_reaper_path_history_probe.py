"""Контроль САМОЙ пробы `reaper_path_history_asks_a_capable_clone` (ADR-1241).

Проба обязана быть ЗЕЛЁНОЙ на целом контуре и КРАСНОЙ на КАЖДОМ порванном звене — с
НАЗВАННЫМ звеном (`.claude/rules/acceptance.md`, п. 3). Проверка, никогда не видевшая
настоящей поломки, — украшение.

Каждое звено рвётся на ОДНОРАЗОВОЙ копии прибора (`scripts/reap_stale_worktrees.py`), и
якорь правки сверяется `src.count(old) == 1`: «не применена» ≠ «убита» (урок #1385).
Отдельно проверяется, что проба НЕ проходит ПОДСТРОКОЙ (ADR-333): дверь, печатающая все
нужные слова и отдающая неверное ЗНАЧЕНИЕ, обязана краснеть.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from spa_core.monitoring.card_acceptance import (  # noqa: E402
    NOT_SATISFIED, PROBES, SATISFIED, UNMEASURED,
)

PROBE_NAME = "reaper_path_history_asks_a_capable_clone"
DOOR_REL = "scripts/reap_stale_worktrees.py"
SRC = (ROOT / DOOR_REL).read_text(encoding="utf-8")


def _tree(tmp_path, *, src=None, keep_door=True):
    """Одноразовое дерево с ОДНИМ прибором — проба ввозит его ПО ПУТИ."""
    box = tmp_path / "tree"
    (box / "scripts").mkdir(parents=True)
    if keep_door:
        (box / DOOR_REL).write_text(src if src is not None else SRC, encoding="utf-8")
    return box


def _probe(box):
    return PROBES[PROBE_NAME](None, repo_root=str(box))


def _mutate(old, new):
    assert SRC.count(old) == 1, (
        f"якорь мутации не уникален в файле ({SRC.count(old)} вхождени(е/я/й)) — "
        f"«не применена» неотличимо от «убита»")
    return SRC.replace(old, new)


# --------------------------------------------------------------------------------------
# ЦЕЛЫЙ КОНТУР
# --------------------------------------------------------------------------------------

def test_the_probe_is_green_on_the_whole_contour(tmp_path):
    state, why = _probe(_tree(tmp_path))
    assert state == SATISFIED, f"{state}: {why}"
    assert "НАЗВАННЫЙ полный клон" in why


# --------------------------------------------------------------------------------------
# КАЖДОЕ ЗВЕНО — ПОРОЗНЬ, и звено НАЗВАНО в отказе
# --------------------------------------------------------------------------------------

def test_a_door_that_never_asks_a_full_clone_reddens(tmp_path):
    """Снять шов целиком: усечённый клон отвечает собой ⇒ `delivered` не наступает."""
    broken = _mutate(
        '                       "source": lineage(mirrors, base_sha, None, git=git,\n'
        '                                         capability=capability)}',
        '                       "source": {"state": "nope"}}  # шов снят')
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"
    assert "осталось бы навсегда" in why or "вместо 'delivered'" in why, why


def test_a_door_that_hides_the_clone_choice_reddens(tmp_path):
    """ВЫБОР клона обязан быть НАПЕЧАТАН: молча подставить чужой граф хуже ошибки."""
    broken = _mutate(
        '                 if where else f", история прочитана в своём клоне '
        '{src.get(\'repo\')}")',
        '                 if where else "")\n        named = ""  # выбор клона скрыт')
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"
    assert "ВЫБОР клона не НАПЕЧАТАН" in why, why


def test_a_cause_without_the_kind_of_the_bound_reddens(tmp_path):
    """У этой двери усечение ЗАНИЖАЕТ ответ, и сказать это обязана сама мера."""
    broken = _mutate("НИЖНЯЯ ГРАНИЦА, а не замер", "просто число")
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"
    assert "род границы своего числа не НАЗВАН" in why, why


def test_a_verdict_shifted_toward_reaping_reddens(tmp_path):
    """`delivered` обязан остаться утверждением О БАЙТАХ, а не следствием наличия клона."""
    broken = _mutate("    if sha is not None and sha in history:",
                     "    if sha is not None or True:")
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"
    assert "кнопкой «снять что угодно»" in why, why


def test_conflating_an_empty_history_with_unmeasured_reddens(tmp_path):
    """«Истории нет» и «клон не способен ответить» склеивать ЗАПРЕЩЕНО (инв. #17)."""
    broken = _mutate(
        '        return PathHistory(own, source={"state": "measured", "repo": str(root), '
        '"own": True,\n'
        '                                        "versions": len(own), "reason": None})',
        '        if not own:\n'
        '            return PathHistory((), state="unmeasured", reason="истории нет")\n'
        '        return PathHistory(own, source={"state": "measured", "repo": str(root), '
        '"own": True,\n'
        '                                        "versions": len(own), "reason": None})')
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"
    assert "неотличимо от «клон не способен ответить»" in why, why


def test_a_third_outcome_turned_into_a_verdict_reddens(tmp_path):
    """Третий исход, подменённый вердиктом, — ровно fail-OPEN предыдущей редакции."""
    broken = _mutate('    if history.state != "measured":',
                     '    if False:')
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"
    assert "вместо ТРЕТЬЕГО исхода" in why, why


# --------------------------------------------------------------------------------------
# ПОДСТРОКОЙ ПРОБА НЕ ПРОХОДИТ (ADR-333)
# --------------------------------------------------------------------------------------

def test_the_probe_does_not_pass_on_words_alone(tmp_path):
    """Дверь, печатающая все нужные слова и отдающая неверное ЗНАЧЕНИЕ, краснеет."""
    broken = _mutate(
        '        return DELIVERED, f"точное содержимое есть в истории {base_ref}{named}"',
        '        return UNIQUE, (f"точное содержимое есть в истории {base_ref}{named} — '
        'НИЖНЯЯ ГРАНИЦА, НАЗВАННЫЙ полный клон")')
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"


# --------------------------------------------------------------------------------------
# ТРЕТИЙ ИСХОД У САМОЙ ПРОБЫ
# --------------------------------------------------------------------------------------

def test_a_missing_tool_is_unmeasured_not_a_failed_criterion(tmp_path):
    state, why = _probe(_tree(tmp_path, keep_door=False))
    assert state == UNMEASURED, f"{state}: {why}"
    assert "прибора нет в дереве" in why


def test_a_tool_that_does_not_import_is_unmeasured(tmp_path):
    state, why = _probe(_tree(tmp_path, src="def (\n"))
    assert state == UNMEASURED, f"{state}: {why}"
    assert "не ввезён" in why


def test_a_tool_without_the_door_is_unmeasured(tmp_path):
    state, why = _probe(_tree(tmp_path, src="X = 1\n"))
    assert state == UNMEASURED, f"{state}: {why}"
    assert "нет двери" in why


def test_a_door_without_the_mirrors_input_is_a_failed_criterion_not_unmeasured(tmp_path):
    """«У двери НЕТ такого ВХОДА» — ЗАМЕР о двери, а не отсутствие замера.

    Ровно состояние чистого `origin/main` до ADR-1241. Отдай тут `unmeasured` — и снятие
    входа `mirrors` стало бы для карточки НЕВИДИМЫМ, хотя это регрессия предмета.
    """
    broken = _mutate(
        "def classify_path(root, base_ref, head, wt_path, rel, git=_git,\n"
        "                  capability=None, lineage=None, mirrors=LINEAGE_MIRRORS_DEFAULT):",
        "def classify_path(root, base_ref, head, wt_path, rel, git=_git,\n"
        "                  capability=None, lineage=None):")
    state, why = _probe(_tree(tmp_path, src=broken))
    assert state == NOT_SATISFIED, f"{state}: {why}"
    assert "нет входа `mirrors`" in why, why


def test_git_is_a_premise_and_its_absence_is_unmeasured(tmp_path, monkeypatch):
    """Инструмента нет — ТРЕТИЙ исход, а не ноль и не скип (дословный урок `pyflakes`).

    **НАЛИЧИЕ инструмента спрашивается ОТДЕЛЬНЫМ вопросом, и причина обязана назвать
    именно его.** Первая редакция этой сцены требовала лишь слова «НЕ ИЗМЕРЕНО» — и
    мутация «снять вопрос `which`» её ПЕРЕЖИЛА (прогон #1409, M21): без `which` сцена
    падала ниже, на `rc=127` от самого `git`, то есть третий исход был тот же, а ПРИЧИНА
    отвечала «рабочий прогон вернул 127». Это ровно подмена с другой стороны: код возврата
    рабочего прогона на вопрос «инструмент есть?» не отвечает.
    """
    monkeypatch.setenv("PATH", str(tmp_path / "empty-bin"))
    state, why = _probe(_tree(tmp_path))
    assert state == UNMEASURED, f"{state}: {why}"
    assert "не найден в PATH" in why, (
        f"причина обязана назвать ОТСУТСТВИЕ инструмента отдельным вопросом, а не "
        f"пересказывать код возврата рабочего прогона: {why!r}")


def test_the_probe_is_registered_under_its_declared_name():
    """Проба без строки в реестре приёмки для карточки НЕ СУЩЕСТВУЕТ."""
    assert PROBE_NAME in PROBES
    assert PROBES[PROBE_NAME].__name__ == f"_probe_{PROBE_NAME}"


@pytest.mark.parametrize("fn", [shutil.which("git")])
def test_the_scene_runs_real_git(fn):
    """Сцена пробы — НАСТОЯЩИЙ git, а не подменённый запускатель."""
    assert fn, "git не найден — предпосылка сцены не обеспечена, и это сказано ГРОМКО"
    assert os.access(fn, os.X_OK)
