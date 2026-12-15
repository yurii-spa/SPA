"""Тень настоящей находки СНИМАЕТСЯ НАЗВАННОЙ записью, а не исчезает (ADR-1282).

Карточка `inbox-shag-0a-teryaet-zapisi-pozdnih-sessii-o`, замер 2026-12-14
(дифференциальный прогон на ОДНОМ снимке журнала объявлений): **31** пара «сессия × путь»
не давала записи НИ В ОДНОМ из 13 вместилищ отчёта шага 0a — не краснела, не уходила в
«не измерено», а просто не появлялась нигде. Воспроизводилось на двух сессиях
(`cycle-34686` ранняя + `cycle-99867` поздняя).

Механизм найден чтением 15.12 и это пост-петлевой фильтр ТЕНИ: когда у пути есть
НАСТОЯЩАЯ находка (чьё-то СВОЁ дерево расходится), строки `foreign_only` о том же пути
вырезались срезом `findings[:] = [...]` и не попадали никуда больше. Исчезновение — НЕ род
(инв. #17): «запись разобрана и признана тенью» и «запись не разобрана» обязаны быть
различимы, а направление ошибки здесь — в сторону ТИШИНЫ, то есть тише красного теста.

**Положительные контроли воспроизводят ту самую форму** и на неисправленном `origin`
краснеют: сквозная сцена там даёт `findings=[cycle-34686]`, а `cycle-99867` не значится
НИ В ОДНОМ разделе (замер 15.12, настоящий `build_report` на чистой вершине `cf1045e46`).

**Обратные половины «зелены по обе стороны» здесь НЕВОЗМОЖНЫ, и это сказано вслух:**
двери `shadow_of_real_finding` до ADR-1282 не существовало вовсе, поэтому на базе они
падают с `AttributeError`, а не зеленеют. Различают они не «до/после», а ДВЕРЬ от её
неверной версии: без них дверь, снимающая ВСЁ подряд, прошла бы положительный контроль и
обнулила бы раздел находок целиком. Обе половины прогнаны на мутациях двери отдельно.

Все сцены герметичны: настоящие git-репозитории в ``tmp_path``, `ps` подменён, сети нет.
"""
import ast
import importlib.util
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_undelivered_work.py"

#: Дословные метки замера 14.12 — ранняя сессия с настоящей находкой и поздняя с тенью.
EARLY, LATE = "cycle-34686", "cycle-99867"
_NOW = datetime(2026, 1, 20, 12, 0, tzinfo=timezone.utc)
_LSTART_OLD = "Wed Jan 14 10:00:00 2026"


def _load():
    spec = importlib.util.spec_from_file_location("_test_step0a_shadow", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def guard():
    return _load()


def _finding(session, path, foreign, **extra):
    row = {"session": session, "ts": "2026-01-15T12:00:00Z", "path": path,
           "state": "differs", "detail": "сцена", "session_state": "мертва",
           "within_grace": False, "foreign_only": foreign, "summary": "работа",
           "also_declared_by": []}
    row.update(extra)
    return row


# ── положительные контроли: форма замера 14.12 ───────────────────────────────

def test_the_shadow_is_named_not_deleted(guard):
    """ГЛАВНЫЙ контроль: тень уходит из находок И появляется НАЗВАННОЙ записью."""
    rows = [_finding(EARLY, "docs/STATE.md", False),
            _finding(LATE, "docs/STATE.md", True)]
    kept, shadowed = guard.shadow_of_real_finding(rows)
    assert [f["session"] for f in kept] == [EARLY], "настоящая находка обязана остаться"
    assert len(shadowed) == 1, "снятая запись обязана СУЩЕСТВОВАТЬ, а не исчезнуть"
    assert shadowed[0]["session"] == LATE, "у снятой записи обязан быть АВТОР"
    assert shadowed[0]["path"] == "docs/STATE.md", "у снятой записи обязан быть ПУТЬ"


def test_no_record_can_vanish_on_any_scene(guard):
    """Сумма «осталось + снято» равна входу на КАЖДОЙ сцене — потерять запись нельзя."""
    scenes = [
        [],
        [_finding(EARLY, "a.py", False), _finding(LATE, "a.py", True)],
        [_finding(LATE, "a.py", True)],
        [_finding(EARLY, "a.py", False), _finding(LATE, "b.py", True)],
        [_finding(EARLY, "a.py", False), _finding(LATE, "a.py", False)],
        [_finding(EARLY, "a.py", False), _finding(LATE, "a.py", True),
         _finding("cycle-3", "a.py", True)],
    ]
    for rows in scenes:
        kept, shadowed = guard.shadow_of_real_finding(list(rows))
        assert len(kept) + len(shadowed) == len(rows), f"запись исчезла на сцене {rows!r}"


def test_every_shadow_of_one_path_is_named(guard):
    """Теней у одного пути может быть НЕСКОЛЬКО — названа обязана быть КАЖДАЯ.

    Замер 14.12 нашёл 31 пару у СЕМИ сессий: мерка, называющая только первую тень,
    ответила бы «одна» там, где записей семь.
    """
    rows = [_finding(EARLY, "a.py", False)] + [
        _finding(s, "a.py", True) for s in ("cycle-75299", "cycle-99867", "cycle-38804")]
    kept, shadowed = guard.shadow_of_real_finding(rows)
    assert [f["session"] for f in kept] == [EARLY]
    assert [f["session"] for f in shadowed] == ["cycle-75299", "cycle-99867", "cycle-38804"]


# ── обратные половины: зелены по обе стороны правки ──────────────────────────

def test_a_shadow_without_a_real_finding_stays_a_finding(guard):
    """Без настоящей находки запись `foreign_only` ОСТАЁТСЯ находкой (код 1 держится)."""
    kept, shadowed = guard.shadow_of_real_finding([_finding(LATE, "docs/STATE.md", True)])
    assert [f["session"] for f in kept] == [LATE]
    assert shadowed == []


def test_a_shadow_of_another_path_is_not_removed(guard):
    """Тень — свойство ПУТИ, а не признака: совпал признак, путь другой ⇒ не тень."""
    kept, shadowed = guard.shadow_of_real_finding(
        [_finding(EARLY, "docs/STATE.md", False), _finding(LATE, "scripts/other.py", True)])
    assert len(kept) == 2 and shadowed == []


def test_two_real_findings_about_one_path_both_survive(guard):
    """Настоящая находка не снимается НИКОГДА — иначе дверь съела бы предмет сторожа."""
    kept, shadowed = guard.shadow_of_real_finding(
        [_finding(EARLY, "a.py", False), _finding(LATE, "a.py", False)])
    assert len(kept) == 2 and shadowed == []


# ── проводка: раздел виден читателю и не держит код возврата ─────────────────

def test_the_report_declares_the_section_even_on_the_earliest_return(guard):
    """Раздел ОБЪЯВЛЕН до любого раннего возврата: его отсутствие читалось бы как «чисто»."""
    report = guard.build_report(
        entries=[], root="/tmp", base_ref="refs/heads/no-such-base",
        self_session="pid999999", ps=lambda pid: (1, ""),
        git=lambda root, *a: (1, "", "fatal: not a valid object name"),
        now=_NOW, memory_prober=lambda *a, **k: {"outcome": "ok"})
    assert report["exit_code"] == 2, "сцена раннего возврата не воспроизведена"
    assert guard.SHADOWED_KEY in report, (
        "на раннем возврате раздела снятых теней в отчёте НЕТ — отсутствие раздела "
        "читатель обязан понять как «не измерено», а не как «теней не было»")


def test_the_rendered_report_names_the_shadowed_session(guard):
    """ЧИТАТЕЛЬ отчёта видит снятую запись: ключ в словаре — ещё не строка в тексте.

    Найдено мутацией M12: снятый блок рендера оставлял `shadowed` в словаре и ПУСТОТУ в
    печатаемом отчёте, а проверки словаря этого не различали — читатель-человек снова не
    узнавал о записи. Дыра СЦЕН, а не кода.
    """
    report = {"base_ref": "origin/main", "base_sha": "deadbeef", "findings": [],
              "unmeasured": [], "fresh": [], "stale_copies": [], "reaped": [],
              "nowhere": [], "by_design": [], "dropped": [], "card_closed": [],
              "deleted_on_origin": [], "on_branch": [], "card_findings": [],
              "branches_with_owner_work": [], "branches_code_only": [],
              "dead_worktrees": [], "orphan_registrations": [], "unannounced": [],
              "sessions_active": 0, "sessions_checked": 1, "entries_checked": 1,
              "exit_code": 0,
              guard.SHADOWED_KEY: [{"session": LATE, "ts": "2026-01-15T12:00:00Z",
                                    "path": "docs/STATE.md", "state": "differs",
                                    "detail": "сцена", "session_state": "мертва",
                                    "within_grace": False, "summary": "работа",
                                    "also_declared_by": []}]}
    text = guard.render(report)
    assert LATE in text, (
        "печатаемый отчёт НЕ называет сессию снятой записи — ключ в словаре есть, а "
        "читатель-человек о записи по-прежнему не узнаёт")
    assert "docs/STATE.md" in text, "печатаемый отчёт не называет путь снятой записи"


def test_the_shadow_section_does_not_hold_the_exit_code(guard):
    """Код 1 раздел НЕ держит: у этих сессий в их СВОИХ деревьях недоставленного нет."""
    src = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "build_report")
    assigns = [n for n in ast.walk(fn)
               if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Subscript)
                       and isinstance(t.slice, ast.Constant)
                       and t.slice.value == "exit_code" for t in n.targets)]
    assert assigns, "присвоения кода возврата в отчёте не найдено — мерка смотрит не туда"
    names = {n.id for a in assigns for n in ast.walk(a.value) if isinstance(n, ast.Name)}
    assert "shadowed" not in names, (
        "раздел снятых теней участвует в коде возврата: сессии, которой поднимать нечего, "
        "сторож сказал бы «подними»")


def test_the_shadow_filter_lives_in_exactly_one_door(guard):
    """Срез по `foreign_only` + «путь уже назван находкой» — РОВНО в одной двери.

    Вторая копия правила разошлась бы молча (урок `reap_where`, #307): свёртка
    выключилась бы там, где её не поправили, и класс вернулся бы на новом месте.
    """
    src = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(src)
    carriers = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        body = ast.dump(fn)
        if "'foreign_only'" in body and "real_paths" in body:
            carriers.append(fn.name)
    assert carriers == ["shadow_of_real_finding"], (
        f"правило тени живёт не в одной двери, а в {carriers!r}")


# ── сквозная сцена: настоящий репозиторий, два рабочих дерева ────────────────

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None,
    reason="нужен настоящий git: сцена сверяет объявленные файлы с базовым ref "
           "(условный skipif — на машине с git сцена выполняется)",
)


def _git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["HOME"] = str(cwd)
    return subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        capture_output=True, text=True, check=True, env=env,
    )


def test_a_live_report_names_the_late_session(guard, tmp_path):
    """Сквозной положительный контроль: поздняя сессия НАЗВАНА в отчёте целиком.

    Дерево ранней сессии расходится с базой (настоящая находка), дерево поздней — нет
    (`FOREIGN_DRIFT`, тень). До ADR-1282 запись поздней сессии не появлялась НИ В ОДНОМ
    разделе — ровно форма замера 14.12.
    """
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    (repo / "scripts" / "kept.py").write_text("base content\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "branch", "base")
    second = tmp_path / "wt2"
    _git(repo, "worktree", "add", "-q", "--detach", str(second), "base")

    # своё дерево ранней сессии РАСХОДИТСЯ с базой, дерево поздней — совпадает
    (repo / "scripts" / "kept.py").write_text("недоставленная работа\n", encoding="utf-8")

    def ent(session, tree):
        return {"ts": "2026-01-15T12:00:00Z", "session": session, "summary": "работа",
                "files": [str(tree / "scripts" / "kept.py")],
                "session_pid": "4242", "session_pid_start": _LSTART_OLD}

    report = guard.build_report(
        entries=[ent(EARLY, repo), ent(LATE, second)], root=repo, base_ref="base",
        self_session="pid999999", ps=lambda pid: (1, ""), now=_NOW, grace_hours=3.0,
        memory_prober=lambda *a, **k: {"outcome": "ok"})

    everywhere = []
    for key, rows in report.items():
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict):
                    everywhere.append((key, row.get("session"),
                                       tuple(row.get("also_declared_by") or ())))
    named = {s for _k, s, _w in everywhere if s} | {
        w for _k, _s, ws in everywhere for w in ws if w}
    assert [f["session"] for f in report["findings"]] == [EARLY], (
        "сцена не воспроизведена: настоящая находка ранней сессии обязана быть РОВНО одна "
        f"(получено {[f['session'] for f in report['findings']]!r})")
    assert LATE in named, (
        f"запись поздней сессии ИСЧЕЗЛА: разделы отчёта называют "
        f"{sorted(named, key=str)!r} — "
        "это дословная форма замера 14.12")


# ── проба приёмки: она обязана ОТКАЗЫВАТЬ неверному прибору ──────────────────
#
# Это вопрос О ПРОБЕ, а не О СОСТОЯНИИ (сцены выше — о состоянии). Прибор для каждой
# сцены собирается ОДНОРАЗОВО: копия шага 0a с одной подменой в двери — так проверяется,
# что проба меряет ИСХОД, а не наличие имени.

def _probe():
    from spa_core.monitoring import card_acceptance as ca
    return ca, ca.PROBES["step_0a_names_the_shadowed_announcement"]


def _tree_with(tmp_path, old=None, new=None, name="inst"):
    """Одноразовое дерево с копией шага 0a; при (old, new) — с подменой в двери."""
    root = tmp_path / name
    (root / "scripts").mkdir(parents=True)
    src = SCRIPT.read_text(encoding="utf-8")
    if old is not None:
        assert src.count(old) == 1, f"якорь сцены неуникален: {src.count(old)}"
        src = src.replace(old, new)
    (root / "scripts" / "check_undelivered_work.py").write_text(src, encoding="utf-8")
    return root


def test_the_probe_refuses_an_instrument_without_the_door(tmp_path):
    _ca, probe = _probe()
    root = tmp_path / "bare"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "check_undelivered_work.py").write_text(
        "SHADOWED_KEY = 'shadowed'\n", encoding="utf-8")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied" and "shadow_of_real_finding" in why


def test_the_probe_refuses_an_instrument_that_deletes_the_shadow(tmp_path):
    """Дословный дефект ADR-1282: тень вырезана и не названа нигде."""
    _ca, probe = _probe()
    root = _tree_with(tmp_path, "            shadowed.append({",
                      "            _dropped_silently = ({", "mute")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied", why
    # Диагноз спрошен ИМЕННО этот, а не «любой отказ»: `in why` по слову, которое несут
    # ОБЕ причины, ТАВТОЛОГИЧЕН — на нём мутация «сумма не проверяется» ВЫЖИЛА (M19),
    # потому что отказ приходил от соседнего гейта. ПОРЯДОК проверок — часть меры: у
    # вырезанной молча записи первый честный диагноз — «запись ИСЧЕЗЛА».
    assert "ИСЧЕЗЛА" in why, why


def test_the_probe_refuses_an_instrument_that_never_removes_the_shadow(tmp_path):
    """Дверь, которая НЕ снимает тень вовсе: сумма сходится, а раздел пуст.

    Найдено мутацией M14: от «тень вырезана молча» этот исход отличается тем, что сумма
    «осталось + снято» РАВНА входу, то есть проверка исчезновения зелена — и без счёта
    снятых записей проба упала бы на `shadowed[0]` (IndexError вместо вердикта).
    """
    _ca, probe = _probe()
    root = _tree_with(tmp_path,
                      '        if f.get("foreign_only") and f.get("path") in real_paths:',
                      '        if False:', "inert")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied", why
    assert "снятых записей" in why, why


def test_the_probe_refuses_an_instrument_that_loses_the_session(tmp_path):
    _ca, probe = _probe()
    root = _tree_with(tmp_path, 'shadowed.append({"session": f.get("session")',
                      'shadowed.append({"session": None', "noauthor")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied" and "автор" in why, why


def test_the_probe_refuses_an_instrument_that_removes_every_shadow(tmp_path):
    """Дверь, снимающая ВСЁ подряд, обнулила бы раздел находок — и проба это ловит."""
    _ca, probe = _probe()
    root = _tree_with(tmp_path,
                      'if f.get("foreign_only") and f.get("path") in real_paths:',
                      'if f.get("foreign_only"):', "greedy")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied" and "всё подряд" in why, why


def test_the_probe_refuses_an_instrument_blind_to_the_path(tmp_path):
    _ca, probe = _probe()
    root = _tree_with(tmp_path, '"path": f.get("path"), "state": f.get("state"),',
                      '"path": None, "state": f.get("state"),', "nopath")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied" and "путь" in why, why


def test_the_probe_refuses_an_instrument_whose_report_hides_the_section(tmp_path):
    """Раздел, которого нет на раннем возврате, читается как «теней не было»."""
    _ca, probe = _probe()
    root = _tree_with(tmp_path, "        SHADOWED_KEY: [],\n", "", "hidden")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied" and "раннем возврате" in why, why


def test_the_probe_refuses_an_instrument_whose_early_return_is_not_reproduced(tmp_path):
    """Проба обязана ОБЕСПЕЧИТЬ свою предпосылку и сказать вслух, если не вышло.

    Найдено мутацией M21: без этого гейта вывод «раздел есть на раннем возврате» мог бы
    быть сделан о СОВСЕМ ДРУГОМ исходе — тест, не обеспечивший предпосылку, обязан падать
    громко, а не судить (правило `.claude/rules/deployment.md`, § «ЛИЧНОСТЬ ПРОЦЕССА»).
    """
    _ca, probe = _probe()
    root = _tree_with(
        tmp_path,
        '                                     f"({err.strip()[:200]!r}) — сверка с origin НЕ ВЫПОЛНЕНА"})\n'
        '        report["exit_code"] = 2',
        '                                     f"({err.strip()[:200]!r}) — сверка с origin НЕ ВЫПОЛНЕНА"})\n'
        '        report["exit_code"] = 0',
        "noearly")
    verdict, why = probe("", repo_root=str(root))
    assert verdict == "not_satisfied", why
    assert "раннего возврата не воспроизведена" in why, why


def test_the_probe_refuses_an_argument():
    _ca, probe = _probe()
    verdict, why = probe("scripts/check_undelivered_work.py")
    assert verdict == "unmeasured" and "аргумента" in why, why


def test_the_probe_is_satisfied_on_the_live_tree():
    """Обратная половина: на живом дереве проба ЗЕЛЕНА — иначе она зелена нигде."""
    _ca, probe = _probe()
    verdict, why = probe("", repo_root=str(ROOT))
    assert verdict == "satisfied", why
    assert "НЕ исчезает" in why
