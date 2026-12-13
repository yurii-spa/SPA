"""Сторож прибора ADR-1262 — переписи класса «мера читает ВЕРШИНУ origin и НЕ ДОБИРАЕТ ОБЪЕКТ».

Каждая сцена ниже — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ одной ветви меры, и у каждой есть
ОБРАТНАЯ половина: мера, зелёная только на «хорошем» входе, не отличает
исправный код от любого (урок `.claude/rules/deployment.md`,
§ «Проверка сторожа сторожей»).

FROZEN-DATE-OK: нет ни одной литеральной даты — предмет меры к календарю не
относится вовсе, и якорь ей не нужен.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PROBER = REPO / "scripts" / "origin_tip_object_door_census.py"
BASELINE = REPO / "scripts" / "origin_tip_object_door_baseline.json"


def _load():
    spec = importlib.util.spec_from_file_location("otodc_under_test", PROBER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    assert PROBER.exists(), f"прибора нет: {PROBER}"
    return _load()


# ─────────────────────── РОДЫ: по сцене на ветвь ───────────────────────

SUBJECT_SRC = '''
import subprocess
def check(root):
    r = subprocess.run(["git", "-C", root, "ls-remote", "origin",
                        "refs/heads/main"], capture_output=True, text=True)
    sha = r.stdout.split()[0]
    arc = subprocess.run(["git", "-C", root, "archive", sha], capture_output=True)
    return arc.returncode
'''

GUARDED_PROBE_SRC = SUBJECT_SRC.replace(
    '    arc = subprocess.run(["git", "-C", root, "archive", sha]',
    '    subprocess.run(["git", "-C", root, "cat-file", "-e", sha])\n'
    '    arc = subprocess.run(["git", "-C", root, "archive", sha]')

GUARDED_FETCH_SRC = SUBJECT_SRC.replace(
    '    arc = subprocess.run(["git", "-C", root, "archive", sha]',
    '    subprocess.run(["git", "-C", root, "fetch", "origin", "main",\n'
    '                    "--deepen=20"])\n'
    '    arc = subprocess.run(["git", "-C", root, "archive", sha]')

DOOR_SRC = '''
from push_to_github import origin_tip_sha
def check(root):
    sha, whence, why = origin_tip_sha(root, "main")
    return sha
'''

TIP_ONLY_SRC = '''
import subprocess
def check(root, local):
    r = subprocess.run(["git", "-C", root, "ls-remote", "origin",
                        "refs/heads/main"], capture_output=True, text=True)
    return r.stdout.split()[0] == local
'''

CANDIDATE_SRC = '''
import subprocess
def check(root, other):
    r = subprocess.run(["git", "-C", root, "ls-remote", "origin",
                        "refs/heads/main"], capture_output=True, text=True)
    tip = r.stdout.split()[0]
    body = subprocess.run(["git", "-C", root, "cat-file", "blob", other],
                          capture_output=True)
    return tip, body
'''

LOOSE_SRC = '''
import subprocess
def tip(root):
    r = subprocess.run(["git", "-C", root, "ls-remote", "origin",
                        "refs/heads/main"], capture_output=True, text=True)
    return r.stdout.split()[0]

def body(root, other):
    return subprocess.run(["git", "-C", root, "cat-file", "blob", other],
                          capture_output=True)
'''

VOCABULARY_SRC = '''
NETWORK = {"fetch", "ls-remote", "archive"}
READERS = {"cat-file": 1, "archive": 2}
def classify(sub):
    return sub in NETWORK
'''

#: Набор, ПЕРЕДАННЫЙ АРГУМЕНТОМ ЗОВА, — всё ещё УПОМИНАНИЕ: argv-позиция
#: это список/кортеж либо прямая строка, а множество словарём подкоманд и
#: остаётся. Без этой сцены расширение контейнеров на Set/Dict проходило
#: бы мутацией незамеченным (замер #1431: M15 ВЫЖИЛА ДВАЖДЫ).
#:
#: ПЕРВАЯ редакция сцены ставила набор ЗНАЧЕНИЕМ ПО УМОЛЧАНИЮ в `def` —
#: это не `ast.Call` вовсе, и мутация пережила её тоже. Сцена обязана
#: воспроизводить ИМЕННО ту форму, которую мера судит: набор в argv
#: ЗОВА. «Похожая форма» мерой не является.
SET_ARG_SRC = '''
import subprocess
def classify(sub, allowed):
    return sub in allowed

def check(sub):
    ok = classify(sub, {"ls-remote", "archive"})
    return subprocess.run(["git", "cat-file", "blob", sub], check=ok)
'''

DOCSTRING_SRC = '''
def helper():
    """Вершину спрашивают `git ls-remote`, объект читают `git archive <sha>`."""
    return None
'''

OPAQUE_SRC = '''
import subprocess
def check(root, argv):
    r = subprocess.run(["git", "-C", root, "ls-remote", *argv],
                       capture_output=True, text=True)
    sha = r.stdout.split()[0]
    return subprocess.run(["git", "archive", sha], capture_output=True)
'''

CONTAINER_FLOW_SRC = '''
import subprocess
def check(root):
    r = subprocess.run(["git", "-C", root, "ls-remote", "origin",
                        "refs/heads/main"], capture_output=True, text=True)
    seen = {"tip": r.stdout.split()[0]}
    pair = (seen, root)
    return subprocess.run(["git", "archive", pair[0]["tip"]],
                          capture_output=True)
'''

FSTRING_FLOW_SRC = '''
import subprocess
def check(root, rel):
    r = subprocess.run(["git", "-C", root, "ls-remote", "origin",
                        "refs/heads/main"], capture_output=True, text=True)
    sha = r.stdout.split()[0]
    return subprocess.run(["git", "-C", root, "cat-file", "blob",
                           f"{sha}:{rel}"], capture_output=True)
'''

#: Вершина уходит в argv чтения ОБЪЕКТА без всякой привязки — якорем
#: служит САМ зов `ls-remote`. Без этой ветви `_argv_touches` поток не
#: прослеживался бы вовсе, и находка вышла бы родом `candidate`.
INLINE_FLOW_SRC = '''
import subprocess
def check(root):
    return subprocess.run(["git", "-C", root, "archive",
                           subprocess.run(["git", "-C", root,
                                           "ls-remote", "origin",
                                           "refs/heads/main"],
                                          capture_output=True,
                                          text=True).stdout.split()[0]],
                          capture_output=True)
'''


#: Проба `cat-file -e` стои́т, но НА ЧУЖОМ значении — вершину она не охраняет
#: ничем. Это предмет, и зачесть её за защиту значило бы отбелить находку
#: чужой уликой (порядок ветвей в :func:`classify_source`).
ALIEN_PROBE_SRC = SUBJECT_SRC.replace(
    '    arc = subprocess.run(["git", "-C", root, "archive", sha]',
    '    subprocess.run(["git", "-C", root, "cat-file", "-e", "HEAD"])\n'
    '    arc = subprocess.run(["git", "-C", root, "archive", sha]')


@pytest.mark.parametrize("src,want", [
    (SUBJECT_SRC, "subject"),
    (GUARDED_PROBE_SRC, "guarded"),
    (GUARDED_FETCH_SRC, "guarded"),
    (DOOR_SRC, "door"),
    (TIP_ONLY_SRC, "tip_only"),
    (CANDIDATE_SRC, "candidate"),
    (LOOSE_SRC, "loose"),
    (VOCABULARY_SRC, "outside"),
    (DOCSTRING_SRC, "outside"),
    (SET_ARG_SRC, "outside"),
    (CONTAINER_FLOW_SRC, "subject"),
    (FSTRING_FLOW_SRC, "subject"),
    (ALIEN_PROBE_SRC, "subject"),
    (INLINE_FLOW_SRC, "subject"),
])
def test_each_kind_has_its_own_scene(mod, src, want):
    got = mod.classify_source(src, "<сцена>")
    assert got["kind"] == want, got


def test_a_vocabulary_is_a_mention_not_a_call(mod):
    """ADR-1257 дословно: литеральное УПОМИНАНИЕ подкоманды не есть её ЗОВ.

    Обратная половина рядом: тот же токен, поставленный в argv ЗОВА, предметом
    становится — иначе проверка была бы зелена на любом входе.
    """
    assert mod.classify_source(VOCABULARY_SRC)["kind"] == "outside"
    # Набор, ПЕРЕДАННЫЙ АРГУМЕНТОМ ЗОВА, тоже остаётся упоминанием. Сцена
    # живёт ЗДЕСЬ, а не только в параметризованном перечне родов: претензию
    # о «упоминание ≠ зов» делает ЭТОТ тест, и объявленным убийцей мутации
    # «читать ещё и Set/Dict» обязан быть он же (замер #1431: пока сцена
    # стояла только в перечне, мутация числилась ВЫЖИВШЕЙ — дефект был у
    # ОБЪЯВЛЕНИЯ убийцы, а не у кода).
    assert mod.classify_source(SET_ARG_SRC)["kind"] == "outside"
    assert mod.classify_source(SUBJECT_SRC)["kind"] == "subject"


def test_rev_parse_is_not_an_object_read(mod):
    """`rev-parse <sha>` отвечает тем же sha и БЕЗ объекта — он не чтение.

    Это ЗАМЕР #1431, а не вкус: с `rev-parse` в словаре прибор назвал
    предметом сверку СТРОК в `repo_status.py` и в сцене уборщика деревьев.
    """
    assert "rev-parse" not in mod.OBJECT_SUBCOMMANDS
    src = SUBJECT_SRC.replace('"archive", sha', '"rev-parse", sha')
    assert mod.classify_source(src)["kind"] == "tip_only"


def test_the_opaque_argv_is_named_not_swallowed(mod):
    got = mod.classify_source(OPAQUE_SRC)
    assert got["opaque_call_lines"], got
    assert got["kind"] == "subject", got


def test_unparsable_bytes_are_a_third_outcome(mod):
    with pytest.raises(mod.NotMeasured) as exc:
        mod.classify_source("def broken(:\n", "<битое>")
    assert "НЕ ИЗМЕРЕН" in str(exc.value)


# ─────────────────────── ПЕРЕПИСЬ ПО ДЕРЕВУ ───────────────────────

def _scene_tree(tmp_path: Path, files: dict) -> Path:
    for rel, body in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return tmp_path


def test_census_refuses_a_root_that_is_not_a_directory(mod, tmp_path):
    """И ПРИЧИНА обязана назвать КАТАЛОГ.

    Без проверки причины отказ подменялся соседним («ни одного `*.py`»), и
    снятие этой ветви переживало иглу (замер #1431: M10 ВЫЖИЛА) — дословно
    урок «третий исход, слитый с соседним, иглой по ПУТИ не ловится».
    """
    lone = tmp_path / "нет-такого"
    with pytest.raises(mod.NotMeasured) as exc:
        mod.census(lone)
    assert "не читается как каталог" in str(exc.value), str(exc.value)
    plain = tmp_path / "это-файл"
    plain.write_text("не каталог", encoding="utf-8")
    with pytest.raises(mod.NotMeasured) as exc2:
        mod.census(plain)
    assert "не читается как каталог" in str(exc2.value), str(exc2.value)


def test_census_refuses_a_tree_without_a_single_python_file(mod, tmp_path):
    (tmp_path / "readme.md").write_text("нет кода", encoding="utf-8")
    with pytest.raises(mod.NotMeasured) as exc:
        mod.census(tmp_path)
    assert "НЕ ЯВЛЯЕТСЯ" in str(exc.value) or "НИ ОДИН" in str(exc.value)


def test_census_loses_the_positive_control_and_says_so(mod, tmp_path):
    """Известный член потерян ⇒ число предмета населением класса НЕ является."""
    root = _scene_tree(tmp_path, {"a.py": SUBJECT_SRC})
    rep = mod.census(root)
    assert rep["known_lost"], rep
    assert mod.main(["--surface-root", str(root)]) == 2


def test_census_names_the_subject_and_the_fork(mod, tmp_path):
    root = _scene_tree(tmp_path, {
        "push_to_github.py": GUARDED_PROBE_SRC,
        "spa_core/monitoring/card_acceptance.py": DOOR_SRC,
        "mine.py": SUBJECT_SRC,
        "loose.py": LOOSE_SRC,
    })
    rep = mod.census(root)
    assert rep["known_lost"] == {}, rep["known_lost"]
    assert [v["path"] for v in rep["buckets"]["subject"]] == ["mine.py"]
    assert [v["path"] for v in rep["buckets"]["loose"]] == ["loose.py"]
    assert rep["fork_low"] == 1
    assert rep["fork_high"] == 2, rep
    assert mod.main(["--surface-root", str(root)]) == 1


def test_an_empty_subject_is_a_measured_zero_with_a_named_population(mod,
                                                                     tmp_path):
    root = _scene_tree(tmp_path, {
        "push_to_github.py": GUARDED_PROBE_SRC,
        "spa_core/monitoring/card_acceptance.py": DOOR_SRC,
        "loose.py": LOOSE_SRC,
        # КАНДИДАТ в сцене обязателен: без него слагаемое `candidate` в
        # верхней границе не исполнялось, и его снятие переживало прогон
        # (замер #1431: M13 ВЫЖИЛА).
        "candidate.py": CANDIDATE_SRC,
    })
    rep = mod.census(root)
    assert rep["buckets"]["subject"] == []
    assert [v["path"] for v in rep["buckets"]["candidate"]] == ["candidate.py"]
    assert rep["fork_low"] == 0 and rep["fork_high"] == 2, rep
    assert mod.main(["--surface-root", str(root)]) == 0
    text = mod.render(rep)
    assert "ВИЛКА 0…2" in text, text


def test_unreadable_bytes_are_unmeasured_not_clean(mod, tmp_path):
    """ДВЕ разные ветви «не измерено», и каждая со своей сценой.

    Первая редакция ставила только СИНТАКСИЧЕСКИ битый файл, и снятие записи
    о НЕПРОЧИТАННЫХ БАЙТАХ переживало прогон (замер #1431: M11 ВЫЖИЛА) —
    ветвь не исполнялась ни одной сценой.
    """
    root = _scene_tree(tmp_path, {
        "push_to_github.py": GUARDED_PROBE_SRC,
        "spa_core/monitoring/card_acceptance.py": DOOR_SRC,
    })
    (root / "битое.py").write_text("def broken(:\n", encoding="utf-8")
    (root / "недекодируемое.py").write_bytes(b"\xff\xfe\x00\x01 not utf-8")
    rep = mod.census(root)
    assert len(rep["unmeasured"]) == 2, rep["unmeasured"]
    whys = " ".join(u["why"] for u in rep["unmeasured"])
    assert "байты не прочитаны" in whys, whys
    assert "не разбирается интерпретатором" in whys, whys
    assert rep["fork_high"] == rep["fork_low"] + 2


def test_the_chosen_root_is_printed_never_guessed(mod, tmp_path, capsys):
    root = _scene_tree(tmp_path, {
        "push_to_github.py": GUARDED_PROBE_SRC,
        "spa_core/monitoring/card_acceptance.py": DOOR_SRC,
    })
    assert mod.main(["--surface-root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "НАЗВАН флагом" in out and str(root) in out
    assert mod.main([]) in (0, 1, 2)
    assert "УМОЛЧАНИЕ" in capsys.readouterr().out


# ─────────────────────── ЖИВОЕ ДЕРЕВО И ХРАПОВИК ───────────────────────

def test_the_prober_does_not_redden_on_itself(mod):
    """Мерка подстрокой нашла бы свой же словарь токенов и покраснела НА СЕБЕ."""
    own = mod.classify_source(PROBER.read_text(encoding="utf-8"), "сам прибор")
    assert own["kind"] == "outside", own


def test_live_subject_stays_within_the_declared_baseline(mod):
    declared = json.loads(BASELINE.read_text(encoding="utf-8"))["subject"]
    rep = mod.census(REPO)
    assert rep["known_lost"] == {}, rep["known_lost"]
    live = sorted(v["path"] for v in rep["buckets"]["subject"])
    extra = [p for p in live if p not in declared]
    assert extra == [], (
        f"ПРИШЛО в класс: {extra}. Дописывать путь в "
        f"{BASELINE.name}, чтобы погасить падение, ЗАПРЕЩЕНО (инв. #16) — "
        f"мера обязана получить пробу существования объекта либо шаг добора "
        f"(ADR-1261 п. 1).")


# ─────────────── ПРОБА РЕЕСТРА (ADR-1262, остаток ADR-1261) ───────────────
#
# Правило `.claude/rules/acceptance.md` п. 3: проба регистрируется только с
# тестом, где она ЗЕЛЕНА на целом контуре и КРАСНА на КАЖДОМ порванном звене —
# с названным звеном, — и где она НЕ проходит подстрокой (ADR-333).

PROBE = "origin_tip_object_class_population_named"


@pytest.fixture(scope="module")
def ca():
    from spa_core.monitoring import card_acceptance as _ca
    return _ca


def _probe_scene(tmp_path: Path, *, prober_src: str | None = None,
                 baseline_src: str | None = None,
                 member: bool = False) -> Path:
    """Одноразовое дерево с ПРИБОРОМ, ОБЪЯВЛЕНИЕМ и известными мерами."""
    mod = _load()
    (tmp_path / "scripts").mkdir(parents=True, exist_ok=True)
    if prober_src is not None:
        (tmp_path / "scripts" / PROBER.name).write_text(prober_src,
                                                        encoding="utf-8")
    if baseline_src is not None:
        (tmp_path / "scripts" / BASELINE.name).write_text(baseline_src,
                                                          encoding="utf-8")
    for rel, want in mod.KNOWN_KINDS.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(GUARDED_PROBE_SRC if want == "guarded" else DOOR_SRC,
                     encoding="utf-8")
    if member:
        (tmp_path / "unguarded_measure.py").write_text(SUBJECT_SRC,
                                                       encoding="utf-8")
    return tmp_path


def test_the_probe_is_registered(ca):
    assert PROBE in ca.PROBES


def test_probe_is_satisfied_on_the_whole_contour(ca):
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(REPO))
    assert verdict == ca.SATISFIED, why
    # вердикт читается по РОДУ, а не подстрокой: число предмета обязано
    # совпасть с тем, что отдаёт сам прибор, а не с текстом объяснения
    assert "вилка населения" in why
    assert _load().census(REPO)["fork_low"] == 0, why


def test_probe_without_the_prober_is_unmeasured(ca, tmp_path):
    scene = _probe_scene(tmp_path,
                         baseline_src=BASELINE.read_text(encoding="utf-8"))
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.UNMEASURED
    # Игла по ПУТИ тут бессильна: `FileNotFoundError` ввоза называет тот же
    # путь, и снятие проверки существования переживало прогон (замер #1431:
    # P06 ВЫЖИЛА). Спрашивать надо ПРИЧИНУ.
    assert "не найден" in why, why
    assert "origin_tip_object_door_census.py" in why and "НЕ ИЗМЕРЕНО" in why


def test_probe_without_the_baseline_is_unmeasured(ca, tmp_path):
    scene = _probe_scene(tmp_path,
                         prober_src=PROBER.read_text(encoding="utf-8"))
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.UNMEASURED
    assert "origin_tip_object_door_baseline.json" in why


def test_probe_with_an_unreadable_baseline_fails_closed(ca, tmp_path):
    scene = _probe_scene(tmp_path,
                         prober_src=PROBER.read_text(encoding="utf-8"),
                         baseline_src="{ это не json ")
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.UNMEASURED
    assert "объявление не прочитано" in why and "fail-CLOSED" in why


def test_probe_without_the_door_is_unmeasured(ca, tmp_path):
    src = PROBER.read_text(encoding="utf-8").replace("def census(root: Path)",
                                                     "def census_renamed(root: Path)")
    scene = _probe_scene(tmp_path, prober_src=src,
                         baseline_src=BASELINE.read_text(encoding="utf-8"))
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.UNMEASURED
    assert "'census'" in why and "НЕ ноль" in why


def test_probe_names_a_grown_subject(ca, tmp_path):
    scene = _probe_scene(tmp_path,
                         prober_src=PROBER.read_text(encoding="utf-8"),
                         baseline_src=BASELINE.read_text(encoding="utf-8"),
                         member=True)
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.NOT_SATISFIED, why
    assert "unguarded_measure.py" in why
    assert "ЗАПРЕЩЕНО" in why


def test_probe_refuses_a_prober_that_never_finds_the_subject(ca, tmp_path):
    """ПРЯМАЯ половина контроля: мерка, не различающая предмет."""
    src = PROBER.read_text(encoding="utf-8").replace(
        '        kind = "guarded" if (flow_guard or file_fetch) else "subject"',
        '        kind = "guarded"')
    assert 'kind = "guarded" if' not in src
    scene = _probe_scene(tmp_path, prober_src=src,
                         baseline_src=BASELINE.read_text(encoding="utf-8"))
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.UNMEASURED, why
    assert "ПРЯМАЯ половина контроля провалена" in why


def test_probe_refuses_a_prober_that_cries_on_correct_code(ca, tmp_path):
    """ОБРАТНАЯ половина контроля: мерка, числящая находкой верную меру."""
    # Мутация РАЗЛИЧАЮЩАЯ намеренно: она портит род ВЕРНОЙ меры (`loose` →
    # `subject`) и НЕ трогает известных членов класса, иначе отказ пришёл бы
    # РАНЬШЕ — от положительного контроля класса, и сцена проверяла бы чужое
    # звено (урок «ранний отказ ВЫШЕ переписывает сцену НИЖЕ»).
    src = PROBER.read_text(encoding="utf-8").replace(
        '        kind = "loose"', '        kind = "subject"')
    assert src.count('        kind = "loose"') == 0
    scene = _probe_scene(tmp_path, prober_src=src,
                         baseline_src=BASELINE.read_text(encoding="utf-8"))
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.UNMEASURED, why
    assert "ОБРАТНАЯ половина контроля провалена" in why


def test_probe_refuses_when_the_class_control_is_lost(ca, tmp_path):
    """Известный член класса потерян ⇒ число предмета населением НЕ является."""
    src = PROBER.read_text(encoding="utf-8").replace(
        '    "push_to_github.py": "guarded",',
        '    "push_to_github.py": "tip_only",')
    assert '"push_to_github.py": "tip_only"' in src
    scene = _probe_scene(tmp_path, prober_src=src,
                         baseline_src=BASELINE.read_text(encoding="utf-8"))
    verdict, why = ca.PROBES[PROBE](None, repo_root=str(scene))
    assert verdict == ca.UNMEASURED, why
    assert "ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ КЛАССА ПОТЕРЯН" in why
