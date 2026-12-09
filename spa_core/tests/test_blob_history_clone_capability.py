"""Ось «блоб был в истории базы» спрашивалась у УСЕЧЁННОГО клона (ADR-1225, цикл #1390).

**Замер 2026-12-09, живой прогон шага 0a против `2ce0fd3be`.** Мёртвая сессия
`cycle-27210` (цикл #1387) объявила восемь путей и УМЕРЛА. Шаг 0a, исполняемый ПЕРВЫМ,
доложил `⚠️ НЕ ДОСТАВЛЕНО (5)` и предписал «поднять руками». Байты дерева
`/private/tmp/spa_c1387` ПОБАЙТОВО равны тому, что та же сессия САМА доставила коммитом
`c94679ad1` — предком базы. Подъём целым файлом стёр бы с `main` работу ТРЁХ
последующих циклов (пост-запись #1387, #1388, #1389).

**Ось у шага 0a ЕСТЬ и ВЕРНА** (ведро `stale_copies`, вердикты `deleted_on_origin` /
`nowhere`, ветка «только чужие деревья»): «блоб дерева встречался в истории базы для
этого пути» уже принято доказательством того, что работа не потеряна. **Чего НЕ было —
вопроса, СПОСОБЕН ли клон, которому её задают, на неё ответить.**

| ось                                       | прод-клон  | зеркало       |
|-------------------------------------------|------------|---------------|
| `rev-list --count <база>`                 | **3**      | 28 613        |
| вершин с путём `docs/STATE.md`            | 2          | 1 418         |
| вердикт о блобе дерева мёртвого #1387     | «НЕ БЫЛО»  | **УЖЕ ЛЕЖАЛ** |

`origin_blob_history` спрашивала `root` — репозиторий ЗАПУСКА, он же прод-клон, и он
УСЕЧЁН. На усечённом графе `git log --raw <база> -- <путь>` отвечает КОДОМ 0, коротким
списком и БЕЗ единого предупреждения, а `rc != 0` было ЕДИНСТВЕННЫМ, что эта дверь
считала за «не измерено». «Блоба в истории НЕ БЫЛО» стало неотличимо от «истории здесь
НЕТ» — § «поправка #1031» (`.claude/rules/deployment.md`, ADR-918) дословно.

**Соседи молчали, и каждый ВЕРНО:** ось НАПРАВЛЕНИЯ (ADR-1218) сравнивает дерево с
ТЕКУЩЕЙ вершиной, а не с историей, и для «доставил, а база уехала» честно отвечает
`mixed` — своё есть, база впереди (все 5 находок несли ровно `mixed`).

**Что красно на неисправленном дереве.** Положительные контроли ниже — сцена
усечённого клона (`*_shallow_root_*`), отказ при отсутствии базы в зеркале, отказ при
невывезенной двери, `None` вместо ПУСТОГО МНОЖЕСТВА и замкнутость перечня зовов.
Обратные контроли (`*_full_root_*`, прежнее поведение при `source=None`) зелены в обе
стороны — иначе правка снимала бы то, ради чего дверь и написана.

Все сцены герметичны: настоящие git-репозитории в ``tmp_path``, сети нет, живое
`~/Documents` не читается ни одной сценой (зеркало объявляется ВХОДОМ `mirrors=`).
"""
# FROZEN-DATE-OK: injected-clock — якорь `NOW` уезжает в `build_report(now=NOW)`
# аргументом, а отметки объявлений и `lstart` ВЫЧИСЛЕНЫ от него же (`NOW - timedelta`),
# поэтому закреплены ОБЕ стороны сравнения свежести и календарь на вердикт не влияет.
# Записка инъекцией не является — претензию сверяет AST (`test_injected_clock_claim.py`).
import ast
import importlib.util
import os
import shutil
import subprocess
import datetime as _dt
from datetime import timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_undelivered_work.py"

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None,
    reason="нужен настоящий git: предмет — способность КЛОНА отвечать об истории "
           "(условный skipif — на машине с git сцены выполняются)",
)


#: ЕДИНСТВЕННЫЙ якорь времени файла. Инъектируется входом `now=`, и всё, что сравнивается
#: с ним, от него же и ПРОИСХОДИТ — иначе одна сторона сравнения осталась бы на стенных
#: часах, и тест краснел бы от календаря (приём №1, `.claude/rules/deployment.md`).
NOW = _dt.datetime(2026, 1, 20, 12, 0, tzinfo=_dt.timezone.utc)
#: Объявление СТАРШЕ окна ожидания (3 ч) — иначе находка попала бы в «ещё не истекло».
DECLARED_AT = (NOW - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
#: `lstart` долгоживущего процесса: РАНЬШЕ объявления, то есть процесс мог его сделать.
PID_START = (NOW - timedelta(days=6)).strftime("%a %b %d %H:%M:%S %Y")


def _load():
    spec = importlib.util.spec_from_file_location("_t_blob_history_capability", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def guard():
    return _load()


def _git(cwd, *args, check=True):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["HOME"] = str(cwd)
    return subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        capture_output=True, text=True, check=check, env=env,
    )


# ── СЦЕНА АВАРИИ 2026-12-09, воспроизведённая по форме ───────────────────────
#
# Три коммита: `v1` (байты, которые сессия доставила) → `v2` → `v3` (вершина базы).
# Рабочее дерево держит байты `v1`. Это и есть «доставил, а база уехала».

def _incident(tmp_path):
    """(полный клон, sha вершины, байты доставленной ревизии) — форма аварии #1387."""
    full = tmp_path / "full"
    full.mkdir()
    _git(tmp_path, "init", "-q", "-b", "main", str(full))
    shas = []
    for text in ("ревизия 1 — её и доставила сессия\n",
                 "ревизия 2 — чужой цикл\n",
                 "ревизия 3 — ещё один чужой цикл\n"):
        (full / "docs").mkdir(exist_ok=True)
        (full / "docs" / "STATE.md").write_text(text, encoding="utf-8")
        _git(full, "add", "-A")
        _git(full, "commit", "-qm", text.split(" —")[0])
        shas.append(_git(full, "rev-parse", "HEAD").stdout.strip())
    return full, shas[-1], "ревизия 1 — её и доставила сессия\n"


def _shallow_of(full, tmp_path, depth=1):
    """УСЕЧЁННЫЙ клон того же репозитория: ровно то, чем является прод-клон."""
    sh = tmp_path / "shallow"
    _git(tmp_path, "clone", "-q", "--depth", str(depth), f"file://{full}", str(sh))
    assert _git(sh, "rev-parse", "--is-shallow-repository").stdout.strip() == "true"
    return sh


class TestTheCloneIsAskedWhetherItCanAnswer:
    """ПОЛОЖИТЕЛЬНЫЙ контроль: усечённый клон — ТРЕТИЙ исход, а не ответ."""

    def test_shallow_root_is_rejected_and_the_full_mirror_is_named(self, guard, tmp_path):
        full, tip, _ = _incident(tmp_path)
        sh = _shallow_of(full, tmp_path)
        tip_in_shallow = _git(sh, "rev-parse", "HEAD").stdout.strip()

        src = guard.blob_history_source(sh, tip_in_shallow, mirrors=(str(full),))

        assert src["state"] == "measured", src
        assert src["repo"] == str(full), "ответить обязан ПОЛНЫЙ клон"
        rejected = {r["repo"]: r for r in src["rejected"]}
        assert str(sh) in rejected, "усечённый клон обязан быть НАЗВАН отвергнутым"
        assert "УСЕЧЁН" in rejected[str(sh)]["reason"], rejected[str(sh)]["reason"]

    def test_full_root_answers_itself_and_rejects_nobody(self, guard, tmp_path):
        """ОБРАТНЫЙ контроль: на полном клоне ответ прежний и зеркало не зовётся."""
        full, tip, _ = _incident(tmp_path)
        src = guard.blob_history_source(full, tip, mirrors=("/нет-такого-зеркала",))
        assert src["state"] == "measured", src
        assert src["repo"] == str(full)
        assert src["rejected"] == [], "полный клон запуска отвечает САМ, и первым"

    def test_a_full_mirror_without_this_base_is_refused_not_believed(self, guard, tmp_path):
        """Зеркало ПОЛНОЕ, но базы в нём НЕТ — спрашивать его историю нельзя.

        Зеркало отстаёт — штатное состояние (ADR-152). Принять его ответ значило бы
        спросить историю у клона, которому базовый коммит неизвестен вовсе.
        """
        full, tip, _ = _incident(tmp_path)
        sh = _shallow_of(full, tmp_path)
        other = tmp_path / "other"
        other.mkdir()
        _git(tmp_path, "init", "-q", "-b", "main", str(other))
        (other / "x").write_text("чужая история\n", encoding="utf-8")
        _git(other, "add", "-A")
        _git(other, "commit", "-qm", "чужая")

        src = guard.blob_history_source(sh, tip, mirrors=(str(other),))

        assert src["state"] == "unmeasured", src
        assert src["repo"] is None
        states = {r["repo"]: r["state"] for r in src["rejected"]}
        assert states.get(str(other)) == "base_absent", src["rejected"]
        assert str(tip)[:9] in src["reason"], src["reason"]

    def test_a_missing_mirror_is_named_by_its_own_cause(self, guard, tmp_path):
        """«зеркала нет» и «зеркало отстало» — РАЗНЫЕ причины, и склеивать их нельзя."""
        full, tip, _ = _incident(tmp_path)
        sh = _shallow_of(full, tmp_path)
        src = guard.blob_history_source(sh, tip, mirrors=(str(tmp_path / "нет-такого"),))
        assert src["state"] == "unmeasured"
        states = {r["repo"]: r["state"] for r in src["rejected"]}
        assert states.get(str(tmp_path / "нет-такого")) == "absent", src["rejected"]

    def test_a_base_named_only_by_ref_name_is_refused(self, guard, tmp_path):
        """Историю по ИМЕНИ ссылки эта дверь не спрашивает (ADR-362, 13-я дверь)."""
        full, _tip, _ = _incident(tmp_path)
        src = guard.blob_history_source(full, "", mirrors=())
        assert src["state"] == "unmeasured", src
        assert "не названа sha" in src["reason"], src["reason"]

    def test_a_capability_door_that_throws_on_a_candidate_is_a_third_outcome(
            self, guard, tmp_path):
        """Дверь ОТКАЗАЛА на КАНДИДАТЕ ⇒ НЕ ИЗМЕРЕНО с причиной, а не «клон годен»."""
        full, tip, _ = _incident(tmp_path)

        def broken(_repo):
            raise OSError("клон не опрошен")

        src = guard.blob_history_source(full, tip, mirrors=(), completeness=broken)
        assert src["state"] == "unmeasured", src
        assert "способность клона не измерена" in str(src["rejected"]), src["rejected"]

    def test_a_capability_door_that_cannot_be_imported_is_a_third_outcome(
            self, guard, tmp_path, monkeypatch):
        """ВВОЗ двери провалился ⇒ НЕ ИЗМЕРЕНО, а не «спрошу репозиторий запуска».

        Сцена отдельная от соседней НАМЕРЕННО, и это ЗАМЕР, а не аккуратность:
        мутация «неввезённая дверь объявляется ГОДНОЙ» ПЕРЕЖИЛА первый прогон
        (17 из 18), потому что единственная сцена подавала `completeness=` входом
        и до ветки ВВОЗА не доходила ни разу. Ветки две — `except` вокруг импорта и
        `except` вокруг зова на кандидате, — и обе обязаны иметь свою сцену.

        Подмена снимается `monkeypatch`: атрибут модуля, присвоенный без возврата,
        вредит СОСЕДУ по процессу, а не автору (ADR-1075).
        """
        full, tip, _ = _incident(tmp_path)

        def no_door():
            raise ImportError("No module named 'spa_core'")

        monkeypatch.setattr(guard, "_import_completeness", no_door)
        src = guard.blob_history_source(full, tip, mirrors=())
        assert src["state"] == "unmeasured", src
        assert src["repo"] is None, "репозиторий запуска подставлять НЕЛЬЗЯ"
        assert "дверь способности клона не ввезена" in src["reason"], src["reason"]
        assert "spa_core" in src["reason"], src["reason"]


class TestUnmeasuredNeverLooksLikeAnEmptyHistory:
    """Сердце класса: ПУСТОЕ МНОЖЕСТВО читается как «блоба не было НИКОГДА»."""

    def test_unmeasured_source_yields_none_not_an_empty_set(self, guard, tmp_path):
        full, tip, _ = _incident(tmp_path)
        bad = {"state": "unmeasured", "repo": None, "base_sha": tip,
               "rejected": [], "reason": "клон усечён"}
        got = guard.origin_blob_history(full, "main", "docs/STATE.md", source=bad)
        assert got is None, (
            "пустое множество каждый читатель двери понимает как «такого содержимого "
            f"не было в истории НИКОГДА»; получено {got!r}")

    def test_a_measured_source_without_a_sha_also_refuses(self, guard, tmp_path):
        """Нет sha в измеренном источнике ⇒ отказ, а НЕ подстановка имени ссылки."""
        full, _tip, _ = _incident(tmp_path)
        half = {"state": "measured", "repo": str(full), "rejected": [], "reason": None}
        assert guard.origin_blob_history(full, "main", "docs/STATE.md",
                                         source=half) is None

    def test_the_named_repo_and_the_sha_are_what_git_is_actually_asked(self, guard):
        """Проводка судится ЗНАЧЕНИЯМИ: имя параметра о доставке значения не говорит."""
        seen = []

        def fake_git(repo, *args):
            seen.append((str(repo), args))
            return 0, "", ""

        src = {"state": "measured", "repo": "/назначенный/клон",
               "base_sha": "0123456789abcdef0123456789abcdef01234567",
               "rejected": [], "reason": None}
        guard.origin_blob_history("/дерево/запуска", "origin/main", "docs/STATE.md",
                                  git=fake_git, source=src)
        assert len(seen) == 1, seen
        repo, args = seen[0]
        assert repo == "/назначенный/клон", repo
        assert src["base_sha"] in args, args
        assert "origin/main" not in args, (
            "спрошено по ИМЕНИ ссылки — свежесть имени не доказана ничем (ADR-362)")


class TestTheIncidentIsAnsweredDifferentlyByTheTwoClones:
    """Дифференциал на ОДНИХ байтах: вердикт меняет ровно способность клона."""

    def test_shallow_says_never_seen_and_full_says_already_landed(self, guard, tmp_path):
        full, tip, delivered = _incident(tmp_path)
        sh = _shallow_of(full, tmp_path)
        tip_in_shallow = _git(sh, "rev-parse", "HEAD").stdout.strip()

        tree = tmp_path / "дерево-мёртвой-сессии"
        (tree / "docs").mkdir(parents=True)
        (tree / "docs" / "STATE.md").write_text(delivered, encoding="utf-8")
        blob = guard._blob_sha(tree / "docs" / "STATE.md")

        # Усечённый клон — та самая ЛОЖЬ в опасную сторону: он отвечает КОДОМ 0.
        shallow_hist = guard.origin_blob_history(sh, tip_in_shallow, "docs/STATE.md")
        assert shallow_hist is not None, "усечённый клон отвечает, и это и есть беда"
        assert blob not in shallow_hist, (
            "сцена не воспроизводит аварию: в усечённом клоне блоб обязан быть НЕ НАЙДЕН")

        # Полный клон, выбранный дверью, отвечает ВЕРНО.
        src = guard.blob_history_source(sh, tip_in_shallow, mirrors=(str(full),))
        assert src["state"] == "measured" and src["repo"] == str(full)
        full_hist = guard.origin_blob_history(sh, "main", "docs/STATE.md", source=src)
        assert full_hist is not None and blob in full_hist, (
            "байты дерева УЖЕ ЛЕЖАЛИ на базе — поднимать нечего")


#: Пустые вёдра отчёта: сцена печати судит ОДНУ строку, но `render` читает все разделы.
#: Перечень берётся у САМОГО `render` (ниже сторож сверяет его с кодом), а не выдумывается:
#: разойдись он — сцена красила бы отсутствие ключа, а не предмет.
_EMPTY_BUCKETS = {
    "unmeasured": [], "stale_copies": [], "reaped": [], "nowhere": [], "by_design": [],
    "dropped": [], "card_closed": [], "deleted_on_origin": [], "on_branch": [],
    "branches_with_owner_work": [], "branches_code_only": [], "dead_worktrees": [],
    "orphan_registrations": [], "unannounced": [], "checkouts": [], "memory_claims": {},
    "sibling_clones": [], "log": None, "exit_code": 0,
}


class TestTheChoiceIsPrinted:
    """Молча подставить чужой граф хуже ошибки: о чьём `main` ответили — в отчёте."""

    def test_measured_choice_names_the_repo_and_the_base(self, guard):
        text = guard.render({
            "base_ref": "origin/main", "base_sha": "2ce0fd3be" + "0" * 31,
            "entries_checked": 0, "sessions_active": 0, "sessions_checked": 0,
            "grace_hours": 3.0, "findings": [], "card_findings": [], "fresh": [],
            **_EMPTY_BUCKETS,
            "blob_history": {"state": "measured", "repo": "/зеркало",
                             "base_sha": "2ce0fd3be" + "0" * 31,
                             "rejected": [{"repo": "/прод", "state": "shallow",
                                           "reason": "клон УСЕЧЁН (shallow)"}],
                             "reason": None},
        })
        assert "/зеркало" in text and "ВЫБОР НАПЕЧАТАН" in text, text
        assert "/прод" in text and "УСЕЧЁН" in text, (
            "отвергнутый кандидат обязан быть назван С ПРИЧИНОЙ")

    def test_unmeasured_choice_says_so_out_loud(self, guard):
        text = guard.render({
            "base_ref": "origin/main", "base_sha": None,
            "entries_checked": 0, "sessions_active": 0, "sessions_checked": 0,
            "grace_hours": 3.0, "findings": [], "card_findings": [], "fresh": [],
            **_EMPTY_BUCKETS,
            "blob_history": {"state": "unmeasured", "repo": None, "base_sha": None,
                             "rejected": [], "reason": "ни один клон не способен"},
        })
        assert "НЕ ИЗМЕРЕНА" in text and "ни один клон не способен" in text, text


class TestTheCauseReachesTheReader:
    def test_the_named_cause_is_appended_to_the_unmeasured_verdict(self, guard):
        why = guard._history_why({"reason": "клон УСЕЧЁН"})
        assert "клон УСЕЧЁН" in why, why
        assert guard._history_why({}) == "", "причины нет ⇒ приписки нет, а не пустые скобки"
        assert guard._history_why(None) == ""

    def test_history_is_cached_per_path_so_the_mirror_is_asked_once(self, guard):
        calls = []

        def fake_git(repo, *args):
            calls.append(args)
            return 0, "", ""

        cache = {}
        src = {"state": "measured", "repo": "/клон", "base_sha": "a" * 40,
               "rejected": [], "reason": None}
        for _ in range(3):
            guard._history("/дерево", "main", "docs/STATE.md",
                           git=fake_git, hist_cache=cache, source=src)
        assert len(calls) == 1, (
            f"история толстого пути стои́т ~0,4 с на зеркале; зовов {len(calls)}")


def _history_door_importers() -> list[Path]:
    """Файлы, ВВОЗЯЩИЕ дверь истории, — ИЗМЕРЕННЫЙ список, а не перечень из головы.

    **Поправка ADR-1226 (цикл #1391).** Прежняя редакция судила РОВНО один файл —
    `SCRIPT`, то есть шаг 0a. Это была замкнутая проводка, и она укорачивалась бы
    МОЛЧА: второй носитель класса (`scripts/check_memory_in_git.py`) ввозит ту же
    дверь, и ни одного утверждения о нём у сторожа не было ПО ПОСТРОЕНИЮ. Дословно
    урок ADR-1075 п. 3: «замкнутый перечень проводки обязан сверяться с ИЗМЕРЕННЫМ
    списком ввозящих».

    Поверхность — `scripts/` и `spa_core/` дерева теста; сам ввоз меряется AST, а не
    подстрокой. Файл двери входит в список всегда: он её и определяет.
    """
    found = [SCRIPT]
    for base in (ROOT / "scripts", ROOT / "spa_core"):
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if path == SCRIPT:
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, SyntaxError):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and any(
                        a.name == "origin_blob_history" for a in node.names):
                    found.append(path)
                    break
    return found


class TestEveryCallInsideStepZeroAPassesTheSource:
    """Перечень зовов меряется AST: умолчание у КАЖДОГО ввозящего ЗАПРЕЩЕНО.

    Умолчание `source=None` у самой двери оставлено НАМЕРЕННО и названо долгом
    (`scripts/reap_stale_worktrees.py` держит СВОЮ копию и этим сторожем не судится).
    Но у того, кто дверь ВВОЗИТ, оно означало бы возврат класса молча — поэтому зовы
    судятся по ЗНАЧЕНИЮ аргумента, а не по тому, что параметр у двери существует, и
    список ввозящих ИЗМЕРЯЕТСЯ, а не объявляется.
    """

    def test_the_importer_surface_is_measured_and_not_a_single_file(self):
        """Положительный контроль САМОЙ поверхности: ввозящих больше одного.

        Замер #1391: `check_undelivered_work.py` (определяет) и
        `check_memory_in_git.py` (ввозит). Останься поверхность единичной — сторож
        отвечал бы о шаге 0a под видом ответа о классе.
        """
        importers = _history_door_importers()
        assert len(importers) >= 2, (
            f"поверхность ввозящих дверь истории свернулась до {len(importers)} "
            f"файл(ов) {[p.name for p in importers]}: замкнутый перечень проводки "
            "укоротился молча (ADR-1075 п. 3)")

    def test_no_call_of_the_history_door_relies_on_the_default(self):
        bare = {}
        for path in _history_door_importers():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", None)
                if name != "origin_blob_history":
                    continue
                if not any(kw.arg == "source" for kw in node.keywords):
                    bare.setdefault(path.name, []).append(node.lineno)
        assert bare == {}, (
            f"зовы двери истории без `source=`: {bare}. На усечённом клоне такой зов "
            "отвечает «блоба не было» кодом 0 и БЕЗ предупреждения — замер #1391 дал "
            "69 ЛОЖНЫХ находок из 278 у шага 0c ровно по этой причине")

    def test_the_door_is_asked_exactly_once_per_reader(self):
        """Второго чтения git мимо двери нет: своё разошлось бы с ней молча."""
        src = SCRIPT.read_text(encoding="utf-8")
        tree = ast.parse(src)
        raw = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", None)
            if name not in ("_git", "git"):
                continue
            args = [a for a in node.args if isinstance(a, ast.Constant)]
            if any(a.value == "log" for a in args) and any(
                    isinstance(a, ast.Constant) and a.value == "--raw" for a in node.args):
                raw.append(node.lineno)
        assert len(raw) == 1, (
            f"`git log --raw` зовётся из {len(raw)} мест(а) (строки {raw}) — у вопроса "
            "об истории пути обязана быть ОДНА дверь")


class TestTheWholeStepIsWiredToTheChosenClone:
    """Проводка судится ИСХОДОМ шага, а не наличием параметра у двери.

    Параметр у двери есть — а доезжает ли он до ветки `DIFFERS`, из его наличия не
    следует (дословно урок «мерка „есть ли зов двери внутри функции“ — ПОЛОВИНА
    вопроса», заказ G1181 п. 11).
    """

    @staticmethod
    def _entry(path, ts=None):
        return {"ts": ts or DECLARED_AT, "session": "cycle-мёртвая", "summary": "работа",
                "files": [path], "session_pid": 424242,
                "session_pid_start": PID_START}

    def test_a_full_root_sends_already_landed_bytes_to_stale_copies(self, guard, tmp_path):
        """Сцена аварии #1387 целиком: дерево держит байты ПРЕДКА базы."""
        full, tip, delivered = _incident(tmp_path)
        (full / "docs" / "STATE.md").write_text(delivered, encoding="utf-8")

        rep = guard.build_report(
            entries=[self._entry("docs/STATE.md")], root=full, base_ref="main",
            self_session="pid999999", ps=lambda pid: (1, ""),
            now=NOW, grace_hours=3.0,
            blob_history_mirrors=(),
        )

        assert rep["blob_history"]["state"] == "measured", rep["blob_history"]
        assert rep["blob_history"]["repo"] == str(full)
        assert rep["blob_history"]["base_sha"] == tip
        paths = [s["path"] for s in rep["stale_copies"]]
        assert "docs/STATE.md" in paths, (
            f"байты уже лежали на базе, а шаг доложил находку: {rep['findings']}")
        assert not [f for f in rep["findings"] if not f.get("foreign_only")], rep["findings"]

    def test_no_capable_clone_is_unmeasured_and_code_two(self, guard, tmp_path):
        """Ни один клон ответить не может ⇒ НЕ ИЗМЕРЕНО с причиной и код 2."""
        full, _tip, delivered = _incident(tmp_path)
        sh = _shallow_of(full, tmp_path)
        (sh / "docs" / "STATE.md").write_text(delivered, encoding="utf-8")

        rep = guard.build_report(
            entries=[self._entry("docs/STATE.md")], root=sh, base_ref="HEAD",
            self_session="pid999999", ps=lambda pid: (1, ""),
            now=NOW, grace_hours=3.0,
            blob_history_mirrors=(),
        )

        assert rep["blob_history"]["state"] == "unmeasured", rep["blob_history"]
        reasons = " | ".join(u["reason"] for u in rep["unmeasured"] if u.get("reason"))
        assert "история путей НЕ ИЗМЕРЕНА" in reasons, reasons
        assert "УСЕЧЁН" in reasons, reasons
        assert rep["exit_code"] == 2, (
            "«не измерено» обязано держать код 2: молча вынести вердикты «уже было на "
            f"базе» / «нигде» без истории нельзя; получен {rep['exit_code']}")
