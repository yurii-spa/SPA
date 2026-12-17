"""Контроль пробы `the_width_probers_control_refuses_when_vacuous` (ADR-1294).

Проба зелена на ЦЕЛОМ контуре и КРАСНА на КАЖДОМ порванном звене — с названным
звеном. Без обратной половины проба зелена по построению: именно так 17.12
соседняя проба `the_upper_bound_of_the_known_member_class_is_measured` не
заметила, что прямая сторона контроля ушла в `out_of_scope` — она форсировала
`subjects`, и ветка «члена нет в охвате» была на её пути НЕДОСТИЖИМА.

Звенья рвутся НА КОПИИ прибора в одноразовом дереве: живой `scripts/` не
трогается ни байтом. Ни одной двери к окружению: ни часов, ни pid, ни git, ни
сети, ни подпроцессов.
"""
from __future__ import annotations

import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE = "the_width_probers_control_refuses_when_vacuous"
TOOL_REL = "scripts/unread_probe_form_census.py"


def _tree(tmp_path: pathlib.Path, *, edit=None) -> pathlib.Path:
    """Одноразовое дерево с КОПИЕЙ прибора; `edit` рвёт ровно одно звено."""
    root = tmp_path / "tree"
    (root / "scripts").mkdir(parents=True)
    src = (REPO / TOOL_REL).read_text(encoding="utf-8")
    if edit is not None:
        before = src
        src = edit(src)
        assert src != before, "звено не порвано — сцена ничего не различает"
    (root / TOOL_REL).write_text(src, encoding="utf-8")
    return root


def _ask(root: pathlib.Path) -> tuple[str, str]:
    return ca.PROBES[PROBE](None, repo_root=str(root))


# ───────────────────────────── ЦЕЛЫЙ контур ──────────────────────────────────
def test_the_whole_contour_is_satisfied(tmp_path):
    status, why = _ask(_tree(tmp_path))
    assert status == ca.SATISFIED, why
    assert "ВАКУУМНА" in why, why


def test_the_live_tree_is_satisfied():
    """ЖИВОЕ дерево, а не только сцена: проба обязана отвечать и о нём."""
    status, why = _ask(REPO)
    assert status == ca.SATISFIED, why


# ─────────────────── порванные звенья: каждое НАЗВАНО ────────────────────────
def test_a_missing_prober_is_not_satisfied(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "прибора нет" in why, why


def test_a_vacuous_control_judged_clean_is_caught(tmp_path):
    """ЗВЕНО: вакуум объявлен пустым ⇒ «контроля больше нет» = «чисто»."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '        if declared[side] and not in_scope[side]:',
        '        if False and declared[side] and not in_scope[side]:', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "вакуум назван не у каждой стороны" in why, why


def test_a_vacuum_passed_through_with_code_zero_is_caught(tmp_path):
    """ЗВЕНО: сторона названа, а код возврата остался нулём."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '    return (2 if lines else 0), lines',
        '    return (2 if control["lost"] else 0), lines', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "вместо 2" in why, why


def test_a_vacuum_called_a_lost_member_is_caught(tmp_path):
    """ЗВЕНО: вакуум объявлен ОПРОВЕРЖЕНИЕМ формы — краснота на ВЕРНОМ
    состоянии: чужая починка детектора читалась бы как поломка прибора."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '            out_of_scope.append(f"{rel}: в охвате замера его нет — {reason}")\n'
        '            continue\n'
        '        in_scope[SIDE_UNREAD] += 1',
        '            lost.append(f"{rel}: в охвате замера его нет — {reason}")\n'
        '            continue\n'
        '        in_scope[SIDE_UNREAD] += 1', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "ПОТЕРЕЙ формы" in why, why


def test_one_side_covering_for_the_other_is_caught(tmp_path):
    """ЗВЕНО: вакуум мерится по СУММЕ сторон — целая вторая возмещает первую."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '        if declared[side] and not in_scope[side]:',
        '        if declared[side] and not sum(in_scope.values()):', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "ВОЗМЕЩАЕТ вакуум" in why or "вакуум назван не у каждой" in why, why


def test_glued_causes_are_caught(tmp_path):
    """ЗВЕНО: причины опровержения и вакуума СКЛЕЕНЫ в одну строку."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '        lines.append("⚠️  НЕ ИЗМЕРЕНО: контроль ВАКУУМЕН — сторона без единого "\n'
        '                     "члена в охвате:")',
        '        lines.append("⚠️  НЕ ИЗМЕРЕНО: форма ОПРОВЕРГНУТА — сторона без "\n'
        '                     "единого члена в охвате:")', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "вакуум не назван своим словом" in why, why


def test_the_reverse_gluing_is_caught(tmp_path):
    """ЗВЕНО-ЗЕРКАЛО: слово вакуума уехало в причину ОПРОВЕРЖЕНИЯ (замер #1473).

    Предыдущая сцена рвёт склейку в ОДНУ сторону (вакуум назван словом
    опровержения). Пока она стояла одна, мутация, снявшая у пробы проверку
    обратного направления, ВЫЖИВАЛА: её ловила соседняя проверка «вакуум не
    назван своим словом». Направления ДВА, и у каждого своя сцена — иначе
    «причины не склеены» утверждается наполовину.
    """
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '        lines.append("⚠️  НЕ ИЗМЕРЕНО: форма ОПРОВЕРГНУТА — потерян известный член:")',
        '        lines.append("⚠️  НЕ ИЗМЕРЕНО: форма ОПРОВЕРГНУТА — контроль ВАКУУМЕН, '
        'потерян известный член:")', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "несёт слово вакуума" in why, why


def test_a_control_refusing_a_held_control_is_caught(tmp_path):
    """ЗВЕНО: отказ ВСЕГДА. Отказ, не умеющий пропускать, мерой не является."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '    lines: List[str] = []\n'
        '    if control["lost"]:',
        '    lines: List[str] = ["⚠️  НЕ ИЗМЕРЕНО: контроль ВАКУУМЕН"]\n'
        '    if control["lost"]:', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "обязан пропускать" in why, why


def test_a_control_reddening_on_a_held_state_is_caught(tmp_path):
    """ЗВЕНО: `calibrate` объявляет вакуум ВСЕГДА, даже когда члены В ОХВАТЕ.

    Отличие от соседней сцены (`…_refusing_a_held_control_…`) — в том, ЧТО
    сломано: там отказ приходит от `control_verdict`, здесь от самого
    `calibrate` при ЦЕЛОЙ двери решения. Замер #1473: пока этой сцены не было,
    мутация, снявшая у пробы проверку БАЗЫ (`held["lost"] or held["vacuous"]`),
    ВЫЖИВАЛА — соседнюю сцену ловила следующая строка пробы, и причина
    называлась ДРУГАЯ. Утверждение здесь — именно о НАЗВАННОЙ причине: краснота
    на ВЕРНОМ состоянии обязана читаться как таковая, а не как «обязан
    пропускать».
    """
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '        if declared[side] and not in_scope[side]:',
        '        if declared[side] or in_scope[side]:', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "краснеет на ВЕРНОМ состоянии" in why, why


def test_main_with_its_own_copy_of_the_decision_is_caught(tmp_path):
    """ЗВЕНО: `main` решает САМ — своя копия печатала бы число ровно в том
    случае, ради которого контроль заведён."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        '    code, lines = control_verdict(control)',
        '    code, lines = (2 if control["lost"] else 0), control["lost"]', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "не зовёт `control_verdict`" in why, why


def test_a_silently_dropped_retired_member_is_caught(tmp_path):
    """ЗВЕНО: снятый член удалён молча — причина потеряна вместе с ним."""
    # ⚠️ `{} or {…}` МУТАЦИЕЙ НЕ ЯВЛЯЕТСЯ: пустой словарь ложен, и выражение
    # тождественно исходному (урок #1471). Сцена обязана ОПУСТОШИТЬ словарь.
    root = _tree(tmp_path, edit=lambda s: s.replace(
        'RETIRED_CONTROL: Dict[str, str] = {',
        'RETIRED_CONTROL: Dict[str, str] = {}\n_RETIRED_UNUSED = {', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "снятых членов не названо" in why or "короче утверждения" in why, why


def test_a_one_sided_control_is_caught(tmp_path):
    """ЗВЕНО: у стороны не объявлено НИ ОДНОГО члена."""
    root = _tree(tmp_path, edit=lambda s: s.replace(
        'KNOWN_UNREAD: Dict[str, Tuple[str, str]] = {',
        'KNOWN_UNREAD: Dict[str, Tuple[str, str]] = {} if True else {', 1))
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "односторонний" in why, why


# ───────────────── проба не проходит ПОДСТРОКОЙ (ADR-333) ────────────────────
def test_the_probe_does_not_pass_by_substring(tmp_path):
    """Файл, где нужные слова ЕСТЬ, а дверей нет, пробу не проходит."""
    root = tmp_path / "prose"
    (root / "scripts").mkdir(parents=True)
    # ⚠️ Проза обязана называть ВСЕ двери, которые спрашивает проба (замер
    # #1473): пока в ней не хватало хотя бы одной (`calibrate`), мутация
    # «спрашивать двери ПОДСТРОКОЙ вместо `hasattr`» ВЫЖИВАЛА — отказ всё
    # равно приходил, но по НЕДОСТАЮЩЕМУ слову, а не по отсутствию двери.
    _doors = ("calibrate", "control_verdict", "CONTROL_SIDES", "SIDE_UNREAD",
              "KNOWN_UNREAD", "KNOWN_BINDING_SEEN", "RETIRED_CONTROL",
              "SUBJECT_GENERA", "TRUE_NO_ASSERTION", "ITEM_FORM_UNREAD")
    (root / TOOL_REL).write_text(
        '"""ВАКУУМЕН ОПРОВЕРГНУТА ' + " ".join(_doors) + '"""\n',
        encoding="utf-8")
    status, why = _ask(root)
    assert status == ca.NOT_SATISFIED
    assert "нет двери" in why, why


def test_an_unparsable_prober_is_unmeasured(tmp_path):
    """НЕ ИЗМЕРЕНО с названной причиной, а не «не удовлетворено»."""
    root = tmp_path / "broken"
    (root / "scripts").mkdir(parents=True)
    (root / TOOL_REL).write_text("def (\n", encoding="utf-8")
    status, why = _ask(root)
    assert status == ca.UNMEASURED
    assert "не импортируется" in why, why


def test_the_probe_takes_no_argument():
    """Пофайловой формы у оси нет — аргумент есть НЕ ИЗМЕРЕНО, а не молчание."""
    status, why = ca.PROBES[PROBE]("что-нибудь")
    assert status == ca.UNMEASURED
    assert "не принимает аргумента" in why, why


def test_the_probe_is_registered():
    """Проба, потерявшая регистрацию, измеряет НИЧЕГО (обе двери читают PROBES)."""
    assert PROBE in ca.PROBES
