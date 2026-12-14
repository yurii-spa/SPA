"""Гарантия шага 0 протокола: «объявил владение → доставил ли на origin?».

Дефект-класс (карточка `agent-undelivered-work-guard`, найден циклом #44): сессия
объявляет владение файлами (`scripts/log_session_change.py`), работает в изолированном
worktree, пишет в STATE/журнал отчёт **как о доставленной работе** — и умирает до пуша.
На `origin/main` кода нет, отчёт есть. За одни сутки 30.07 так осиротела работа ЧЕТЫРЁХ
сессий (#41 `pid31439`, #42 `pid38822`, #43 `pid50691`/`pid54926`), и каждый раз это
находила СЛЕДУЮЩАЯ сессия вручную, пофайлово.

`scripts/check_undelivered_work.py` — детерминированная read-only проверка (stdlib, без
сети): объявление старше окна ожидания + активность сессии не подтверждена + объявленного
файла на базовом ref нет (или он там другой) ⇒ находка. Всё, что измерить не удалось,
публикуется как «НЕ ИЗМЕРЕНО» и даёт НЕ зелёный код возврата (fail-CLOSED, инв. #2) —
молчаливое «всё доставлено» запрещено.

Отдельно пиннится честность формулировки: «процесса pid<N> нет» **не** объявляется смертью
сессии. `log_session_change.py` пишет pid ОДНОКРАТНОГО CLI-процесса (`SPA_SESSION_ID` в
проде не выставлен), поэтому отсутствие процесса не доказывает ничего — решает возраст
объявления, и именно он публикуется как основание находки.

Все тесты герметичны: настоящие git-репозитории строятся в ``tmp_path``, `ps` подменяется
фикстурой, сети нет.
"""
import importlib.util
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None,
    reason="нужен настоящий git: проверка сверяет объявленные файлы с базовым ref "
           "(условный skipif — на машине с git тесты выполняются)",
)


def _load():
    """Загрузить скрипт по явному пути (`scripts/` — не пакет)."""
    path = ROOT / "scripts" / "check_undelivered_work.py"
    spec = importlib.util.spec_from_file_location("_test_undelivered_guard", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def guard():
    return _load()


# ── git-хелперы (герметично, без глобального конфига прогоняющего) ────────────

def _git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["HOME"] = str(cwd)
    return subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        capture_output=True, text=True, check=True, env=env,
    )


@pytest.fixture()
def repo(tmp_path):
    """Репозиторий с веткой `base` (роль origin/main) и рабочим деревом поверх неё."""
    r = tmp_path / "repo"
    (r / "scripts").mkdir(parents=True)
    _git(r.parent, "init", "-q", "-b", "main", str(r))
    (r / "scripts" / "kept.py").write_text("base content\n", encoding="utf-8")
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "base")
    _git(r, "branch", "base")
    return r


# ── фиктивный ps: (rc, stdout) по pid ────────────────────────────────────────

_LSTART_OLD = "Wed Jan 14 10:00:00 2026"   # раньше объявления → активность подтверждена
_LSTART_NEW = "Fri Jan 16 23:00:00 2026"   # позже объявления → pid переиспользован

_NOW = datetime(2026, 1, 20, 12, 0, tzinfo=timezone.utc)     # объявления старше окна ожидания


def fake_ps(table):
    def _ps(pid):
        return table.get(pid, (1, ""))     # нет в таблице ⇒ процесса нет
    return _ps


def entry(session, files, ts="2026-01-15T12:00:00Z", summary="работа"):
    return {"ts": ts, "session": session, "summary": summary, "files": [str(f) for f in files]}


def report(guard, repo, entries, ps=None, self_session="pid999999", now=_NOW, grace_hours=3.0):
    return guard.build_report(
        entries=entries,
        root=repo,
        base_ref="base",
        self_session=self_session,
        ps=ps if ps is not None else fake_ps({}),
        now=now,
        grace_hours=grace_hours,
    )


def report_with_git(guard, repo, entries, git, **kw):
    """То же, но с подменённым git — нужно там, где состояние репозитория подделать нельзя
    (например «git считает дерево живым, а привязка не читается»)."""
    kw.setdefault("ps", fake_ps({}))
    return guard.build_report(entries=entries, root=repo, base_ref="base",
                              self_session="pid999999", now=_NOW, grace_hours=3.0,
                              git=git, **kw)


# ── 1. ядро: мёртвая сессия, файла на базе нет ───────────────────────────────


# ── Фикстурный ярлык `pid1` переименован в `pid101` (цикл #327, инв. #16) ──────────────
# ПРЕДМЕТ каждого теста ниже — СВЕДЕНИЕ строк отчёта (один путь, объявленный многими
# сессиями = одна строка со списком объявивших). Ярлык сессии в них — произвольная метка,
# и до #327 `pid1` был такой же меткой, как `pid2`.
#
# С #327 запасной критерий активности ОТКАЗЫВАЕТСЯ измерять `pid0`/`pid1`, и отказ верный:
# pid 1 — это launchd, `ps -p 1` отвечает утвердительно ВСЕГДА ⇒ запись под ярлыком `pid1`
# читалась бы как вечно живая сессия (ложный ACTIVE, fail-OPEN внутри fail-CLOSED-сторожа).
# Проверка не ослаблена и не отключена: чинится ФИКСТУРА, которая случайно взяла имя,
# ставшее значимым, — ровно тот же порядок, что правило доставки предписывает для
# литеральных дат («чинить фикстуру, а не гасить проверку»). Обоснование — журнал W34,
# цикл #327. Отказ по `pid0`/`pid1` закреплён СВОИМ тестом в
# `spa_core/tests/test_step0a_compound_session_id.py::…::test_pid_zero_and_one_are_refused`.

class TestAbsentOnBase:
    def test_new_file_never_delivered_is_reported(self, guard, repo):
        """Точная форма случая #42/#43: новый тест-файл существует локально, на базе его нет."""
        (repo / "scripts" / "brand_new.py").write_text("work\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "brand_new.py"])])
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["findings"][0]["path"] == "scripts/brand_new.py"
        assert rep["findings"][0]["session"] == "pid31439"
        assert rep["exit_code"] == 1

    def test_modified_file_not_delivered_is_reported_as_differs(self, guard, repo):
        """Форма случая #41: файл на базе ЕСТЬ, но правка сессии до него не доехала."""
        (repo / "scripts" / "kept.py").write_text("fixed content\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["exit_code"] == 1

    def test_delivered_file_is_not_a_finding(self, guard, repo):
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        assert rep["findings"] == []
        assert rep["unmeasured"] == []
        assert rep["exit_code"] == 0

    def test_declared_file_missing_everywhere_is_judged_nowhere_not_undelivered(self, guard, repo):
        """ИНВ. #16 — тест изменён НАМЕРЕННО (цикл #243, карточка
        `inbox-shag-0a-vechno-dokladyvaet-o-faile-kotor`). Вход не изменился ни на байт;
        изменился ожидаемый ВЕРДИКТ: объявленное авансом и не созданное имя больше не
        зачисляется в «НЕ ДОСТАВЛЕНО» (что читается как «есть потерянная работа, подними её»),
        а получает собственное суждение «поднимать нечего». Прежняя редакция утверждала ровно
        то поведение, которое карточка называет дефектом, и проверяла его слабо — по подстроке
        «локально» в тексте. Проверка УСИЛЕНА: утверждается место записи, вердикт, ненулевой
        код возврата И отсутствие записи в findings — то есть что находка не исчезла в тишину.
        Обратная сторона (файл ЛЕЖИТ в дереве ⇒ по-прежнему находка) закреплена отдельным
        положительным контролем в `TestDeclaredNameThatNeverExisted`."""
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "never_written.py"])])
        assert rep["findings"] == []
        assert [f["path"] for f in rep["nowhere"]] == ["scripts/never_written.py"]
        assert rep["nowhere"][0]["state"] == guard.NOWHERE
        assert "НИГДЕ" in rep["nowhere"][0]["detail"]
        assert rep["exit_code"] == 1                      # молчанием это не покупается

    def test_same_file_declared_by_many_sessions_is_one_finding(self, guard, repo):
        """STATE и журнал объявляет почти каждая сессия — иначе одна находка размножается
        по числу записей. Атрибуции содержимого нет, поэтому объявившие просто перечислены."""
        (repo / "scripts" / "brand_new.py").write_text("work\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid101", [repo / "scripts" / "brand_new.py"]),
                                   entry("pid2", [repo / "scripts" / "brand_new.py"]),
                                   entry("pid3", [repo / "scripts" / "brand_new.py"])])
        assert len(rep["findings"]) == 1
        assert rep["findings"][0]["session"] == "pid101"
        assert rep["findings"][0]["also_declared_by"] == ["pid2", "pid3"]

    def test_stale_local_copy_already_in_origin_history_is_not_a_finding(self, guard, repo):
        """«git push API drift»: пуш уходит прямо в origin, локальная копия навсегда остаётся
        прежней. Это НЕ потерянная работа — и содержимое доказуемо уже было на origin."""
        (repo / "scripts" / "kept.py").write_text("вторая версия\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "v2")
        _git(repo, "branch", "-f", "base", "HEAD")
        (repo / "scripts" / "kept.py").write_text("base content\n", encoding="utf-8")   # откат к v1
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        assert rep["findings"] == []
        assert [s["path"] for s in rep["stale_copies"]] == ["scripts/kept.py"]
        assert rep["exit_code"] == 0

    def test_content_absent_from_origin_history_is_a_finding(self, guard, repo):
        """Контроль к предыдущему: содержимого, которого на origin НИКОГДА не было, — находка."""
        (repo / "scripts" / "kept.py").write_text("такого на origin не было\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["stale_copies"] == []

    def test_all_declared_files_of_one_entry_are_checked(self, guard, repo):
        (repo / "a.py").write_text("x\n", encoding="utf-8")
        (repo / "b.py").write_text("y\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "a.py", repo / "b.py",
                                                      repo / "scripts" / "kept.py"])])
        assert sorted(f["path"] for f in rep["findings"]) == ["a.py", "b.py"]


# ── 2. живую сессию не трогаем (иначе шаг 0 станет шумом) ────────────────────

class TestLiveSessionsNeverReported:
    def test_self_session_is_never_reported(self, guard, repo):
        """Своя же работа в процессе — не находка (acceptance-критерий карточки)."""
        (repo / "wip.py").write_text("wip\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid4242", [repo / "wip.py"])], self_session="pid4242")
        assert rep["findings"] == []
        assert rep["unmeasured"] == []
        assert rep["exit_code"] == 0

    def test_running_session_is_never_reported(self, guard, repo):
        """Чужая ЖИВАЯ сессия (процесс стартовал ДО объявления) — не находка."""
        (repo / "wip.py").write_text("wip\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid4242", [repo / "wip.py"])],
                     ps=fake_ps({4242: (0, _LSTART_OLD + "\n")}))
        assert rep["findings"] == []
        assert rep["exit_code"] == 0

    def test_reused_pid_does_not_confirm_activity(self, guard, repo):
        """Анти-fail-OPEN: pid существует, но процесс СТАРТОВАЛ ПОЗЖЕ объявления —
        это ДРУГОЙ процесс, активность сессии им не подтверждается. Наивная проверка
        «pid есть ⇒ жива» молча пропустила бы недоставленную работу."""
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid4242", [repo / "orphan.py"])],
                     ps=fake_ps({4242: (0, _LSTART_NEW + "\n")}))
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["exit_code"] == 1


# ── 2a. личность САМОЙ проверки: молчать вправе только ДОВЕРЕННАЯ ────────────

class TestUntrustedSelfIdentity:
    """Положительный контроль аварии 14.08 (цикл #223) — но уже в ПРОДЕ, а не в тесте.

    `main()` без `SPA_SESSION_ID` называет себя `pid<os.getpid()>` — pid ОДНОКРАТНОЙ
    CLI-команды. Совпади он с чужим идентификатором — чужое объявление молча выпало бы из
    отчёта: fail-OPEN внутри сторожа, который весь построен как fail-CLOSED. Это не
    гипотеза: на Linux-раннере прогон получил pid **4242**, совпавший с фикстурой
    `pid4242`, и проверка вернула «всё измерено» вместо «не измерено». Тогда починили ТЕСТ
    (личность в `TestCli` задаётся явно), прод остался — вот он.
    """

    def _rep(self, guard, repo, entries, *, trusted, session="pid4242", ps=None, now=_NOW):
        return guard.build_report(
            entries=entries, root=repo, base_ref="base", self_session=session,
            self_session_trusted=trusted, ps=ps if ps is not None else fake_ps({}),
            now=now, grace_hours=3.0,
        )

    def test_untrusted_collision_does_not_hide_foreign_work(self, guard, repo):
        """Ядро починки: pid проверки совпал с чужим id ⇒ работа всё равно находка."""
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        rep = self._rep(guard, repo, [entry("pid4242", [repo / "orphan.py"])], trusted=False)
        assert [f["path"] for f in rep["findings"]] == ["orphan.py"]
        assert rep["exit_code"] == 1

    def test_trusted_identity_still_skips_own_record(self, guard, repo):
        """Контроль в ОБРАТНУЮ сторону: при явной личности своя запись по-прежнему молчит."""
        (repo / "wip.py").write_text("wip\n", encoding="utf-8")
        rep = self._rep(guard, repo, [entry("pid4242", [repo / "wip.py"])], trusted=True)
        assert rep["findings"] == []
        assert rep["unmeasured"] == []
        assert rep["exit_code"] == 0

    def test_collision_is_named_aloud_not_measured_silently(self, guard, repo):
        """Недоверенная личность — не молчание и не тайна: совпадение сказано словами."""
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        rep = self._rep(guard, repo, [entry("pid4242", [repo / "orphan.py"])], trusted=False)
        why = rep["findings"][0]["session_state"]
        assert "доверенной не является" in why and "pid4242" in why

    def test_untrusted_collision_obeys_grace_window_not_auto_finding(self, guard, repo):
        """Починка не должна стать шумом (п.2 карточки): свежее объявление — не находка,
        оно уходит в окно ожидания по ОБЫЧНЫМ правилам."""
        (repo / "in_flight.py").write_text("работа идёт\n", encoding="utf-8")
        rep = self._rep(guard, repo, [entry("pid4242", [repo / "in_flight.py"])], trusted=False,
                        now=datetime(2026, 1, 15, 13, 0, tzinfo=timezone.utc))   # +1ч
        assert rep["findings"] == []
        assert [f["session"] for f in rep["fresh"]] == ["pid4242"]
        assert rep["exit_code"] == 0

    def test_untrusted_collision_with_a_live_process_is_still_active(self, guard, repo):
        """Не «всё подряд в находки»: живой процесс, стартовавший ДО объявления, —
        подтверждённая активность, даже когда id совпал с личностью проверки."""
        (repo / "wip.py").write_text("wip\n", encoding="utf-8")
        rep = self._rep(guard, repo, [entry("pid4242", [repo / "wip.py"])], trusted=False,
                        ps=fake_ps({4242: (0, _LSTART_OLD + "\n")}))
        assert rep["findings"] == []
        assert rep["sessions_active"] == 1
        assert rep["exit_code"] == 0

    def test_untrusted_collision_keeps_fail_closed_on_unmeasurable(self, guard, repo):
        """`ps` не отработал ⇒ «не измерено», а не «это мы сами»."""
        rep = self._rep(guard, repo, [entry("pid4242", [repo / "scripts" / "kept.py"])],
                        trusted=False, ps=fake_ps({4242: (0, "не-дата\n")}))
        assert rep["exit_code"] == 2
        assert [u["session"] for u in rep["unmeasured"]] == ["pid4242"]

    def test_cli_without_env_identity_is_untrusted(self, guard, repo, tmp_path, monkeypatch, capsys):
        """Эффект через `main()`: БЕЗ `SPA_SESSION_ID` личность выведена из pid прогона.
        Подставляем ровно ту коллизию, что случилась на раннере, — находка обязана выжить."""
        monkeypatch.delenv("SPA_SESSION_ID", raising=False)
        monkeypatch.setattr(guard.os, "getpid", lambda: 4242)
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        log = tmp_path / "log.jsonl"
        log.write_text(json.dumps(entry("pid4242", [repo / "orphan.py"]),
                                  ensure_ascii=False) + "\n", encoding="utf-8")
        rc = guard.main(["--root", str(repo), "--base", "base", "--log", str(log)])
        assert rc == 1
        assert "orphan.py" in capsys.readouterr().out

    def test_cli_with_env_identity_is_trusted(self, guard, repo, tmp_path, monkeypatch):
        """Та же коллизия, но личность названа ЯВНО — своя запись по-прежнему пропускается."""
        monkeypatch.setenv("SPA_SESSION_ID", "pid4242")
        monkeypatch.setattr(guard.os, "getpid", lambda: 4242)
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        log = tmp_path / "log.jsonl"
        log.write_text(json.dumps(entry("pid4242", [repo / "orphan.py"]),
                                  ensure_ascii=False) + "\n", encoding="utf-8")
        assert guard.main(["--root", str(repo), "--base", "base", "--log", str(log)]) == 0


# ── 2b. окно ожидания: работа «в полёте» — не находка ────────────────────────

class TestGraceWindow:
    """Ключевая поправка к карточке: `pid` из journal'а — это pid ОДНОКРАТНОГО
    CLI-процесса `log_session_change.py`, он мёртв всегда. Без окна ожидания шаг 0
    объявлял бы недоставленной собственную работу текущей сессии."""

    def test_fresh_announcement_is_not_a_finding(self, guard, repo):
        (repo / "in_flight.py").write_text("работа идёт\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "in_flight.py"])],
                     now=datetime(2026, 1, 15, 13, 0, tzinfo=timezone.utc))   # +1ч
        assert rep["findings"] == []
        assert rep["unmeasured"] == []
        assert len(rep["fresh"]) == 1
        assert rep["fresh"][0]["age_hours"] == 1.0
        assert rep["exit_code"] == 0

    def test_stale_announcement_past_grace_is_a_finding(self, guard, repo):
        (repo / "in_flight.py").write_text("работа осиротела\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "in_flight.py"])],
                     now=datetime(2026, 1, 15, 16, 1, tzinfo=timezone.utc))   # +4ч01м
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["fresh"] == []

    def test_grace_window_is_configurable(self, guard, repo):
        (repo / "in_flight.py").write_text("работа идёт\n", encoding="utf-8")
        now = datetime(2026, 1, 15, 13, 0, tzinfo=timezone.utc)
        assert report(guard, repo, [entry("pid31439", [repo / "in_flight.py"])],
                      now=now, grace_hours=0.5)["findings"]
        assert not report(guard, repo, [entry("pid31439", [repo / "in_flight.py"])],
                          now=now, grace_hours=24)["findings"]

    def test_finding_states_the_measured_age_not_a_death_claim(self, guard, repo):
        """Основание находки — измеренный возраст, а не выдуманная «смерть сессии»."""
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "orphan.py"])])
        why = rep["findings"][0]["session_state"]
        assert "объявлено" in why and "ч назад" in why
        assert "мертв" not in why.lower()


# ── 2c. окно ждёт ЖИВУЮ сессию, а не любую свежую запись ─────────────────────

_IN_WINDOW = datetime(2026, 1, 15, 13, 18, tzinfo=timezone.utc)   # +1.3ч к объявлению


def durable_entry(session, files, pid, start=_LSTART_OLD, ts="2026-01-15T12:00:00Z",
                  summary="работа"):
    """Объявление сессии, назвавшей СВОЙ долгоживящий процесс (`SPA_SESSION_PID`)."""
    e = entry(session, files, ts=ts, summary=summary)
    e["session_pid"], e["session_pid_start"] = pid, start
    return e


class TestOrphanInsideGraceWindow:
    """Замер 14.08 (карточка `inbox-shag-0a-svezhee-obyavlenie-mertvoi-sessi`).

    Цикл #232 увидел объявление цикла #231 возрастом 1.34 ч в разделе «свежие — работа может
    идти» и прошёл бы мимо: в `/tmp`-дереве лежало готовое исполнение решения владельца
    (ADR-085, агент, 16 тестов), которого на `origin/main` не было вовсе. Инструмент ЗНАЛ —
    он тут же печатал «долгоживущий процесс сессии pid71512 завершился», — и всё равно
    относил запись к «работа может идти».

    Находкой делает только СОЧЕТАНИЕ трёх условий: свежее объявление + измеренно завершившийся
    ДОЛГОЖИВУЩИЙ процесс + путь, которого на базе нет. Каждое по отдельности — не находка,
    и на это ниже стоят обратные контроли: иначе вернётся класс «две сессии взяли одну
    карточку» (#230, шаг 0b), ради которого окно и существует.
    """

    def test_dead_durable_session_inside_window_is_a_finding(self, guard, repo):
        """Положительный контроль #231: 1.3 ч назад, процесс мёртв, файла на базе нет."""
        (repo / "scripts" / "adr085_agent.py").write_text("готовая работа\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle231", [repo / "scripts" / "adr085_agent.py"], 71512)],
                     ps=fake_ps({}), now=_IN_WINDOW)          # 71512 не в таблице ⇒ процесса нет
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["findings"][0]["path"] == "scripts/adr085_agent.py"
        assert rep["findings"][0]["within_grace"] is True
        assert rep["fresh"] == []
        assert rep["exit_code"] == 1

    def test_finding_says_the_window_has_not_expired_but_nobody_is_coming_back(self, guard, repo):
        """Формулировка обязана называть ОБА измерения — иначе читается как обычный просрочек."""
        (repo / "scripts" / "adr085_agent.py").write_text("готовая работа\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle231", [repo / "scripts" / "adr085_agent.py"], 71512)],
                     ps=fake_ps({}), now=_IN_WINDOW)
        why = rep["findings"][0]["session_state"]
        assert "долгоживущий процесс сессии pid71512 завершился" in why
        assert "окно ожидания" in why and "ждать некого" in why

    def test_render_puts_orphans_in_their_own_section(self, guard, repo):
        """Дерево названо вслух и отдельным разделом — сирота не тонет в общем списке."""
        (repo / "scripts" / "adr085_agent.py").write_text("готовая работа\n", encoding="utf-8")
        (repo / "scripts" / "old_orphan.py").write_text("давняя сирота\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle231", [repo / "scripts" / "adr085_agent.py"], 71512),
                      entry("pid31439", [repo / "scripts" / "old_orphan.py"],
                            ts="2026-01-15T00:00:00Z")],
                     ps=fake_ps({}), now=_IN_WINDOW)
        text = guard.render(rep)
        assert "ОСИРОТЕЛО, НО ОКНО НЕ ИСТЕКЛО (1)" in text
        assert "НЕ ДОСТАВЛЕНО (1)" in text                   # просроченная — своим разделом
        assert "scripts/adr085_agent.py" in text and "scripts/old_orphan.py" in text
        assert text.index("ОСИРОТЕЛО") < text.index("НЕ ДОСТАВЛЕНО")   # свежую поднять дешевле

    # ── обратные контроли: окно НЕ снимается ни на чём, кроме измеренной смерти ──

    def test_live_durable_session_inside_window_is_never_a_finding(self, guard, repo):
        """Живая сессия в том же окне — не находка (класс «две сессии на одной карточке»)."""
        (repo / "scripts" / "in_flight.py").write_text("работа идёт\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle231", [repo / "scripts" / "in_flight.py"], 71512)],
                     ps=fake_ps({71512: (0, _LSTART_OLD)}), now=_IN_WINDOW)
        assert rep["findings"] == [] and rep["unmeasured"] == []
        assert rep["sessions_active"] == 1
        assert rep["exit_code"] == 0

    def test_bare_pid_identifier_inside_window_still_waits(self, guard, repo):
        """Ключевой нюанс карточки: `pid<N>` — pid ОДНОКРАТНОЙ CLI-команды, он мёртв всегда.

        Если бы «`ps` не нашёл процесс» снимало окно, находкой стала бы работа КАЖДОЙ живой
        сессии, включая текущую, — ровно то, ради чего окно и заводили."""
        (repo / "scripts" / "in_flight.py").write_text("работа идёт\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "in_flight.py"])],
                     ps=fake_ps({}), now=_IN_WINDOW)
        assert rep["findings"] == []
        assert [f["session"] for f in rep["fresh"]] == ["pid31439"]
        assert rep["exit_code"] == 0

    def test_unmeasurable_durable_process_is_never_read_as_death(self, guard, repo):
        """«Не измерено» смертью не объявляется: `ps` не отработал ⇒ находки нет.

        Запись при этом уходит не в окно, а в «НЕ ИЗМЕРЕНО» (код 2) — это давняя fail-CLOSED
        ветка `session_state`, она срабатывает РАНЬШЕ окна и правкой не тронута. Пиннится
        главное: неизмеренная активность не открывает досрочный подъём в находки."""
        (repo / "scripts" / "in_flight.py").write_text("работа идёт\n", encoding="utf-8")
        e = durable_entry("cycle231", [repo / "scripts" / "in_flight.py"], 71512)
        assert guard.durable_process_gone(e, ps=fake_ps({71512: (2, "")})) is False
        rep = report(guard, repo, [e], ps=fake_ps({71512: (2, "")}), now=_IN_WINDOW)
        assert rep["findings"] == []
        assert len(rep["unmeasured"]) == 1
        assert "не отработал" in rep["unmeasured"][0]["reason"]
        assert rep["exit_code"] == 2

    def test_reused_pid_counts_as_gone(self, guard, repo):
        """pid занят ДРУГИМ процессом — тот же измеренный факт «объявленного процесса нет»."""
        (repo / "scripts" / "adr085_agent.py").write_text("готовая работа\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle231", [repo / "scripts" / "adr085_agent.py"], 71512)],
                     ps=fake_ps({71512: (0, _LSTART_NEW)}), now=_IN_WINDOW)
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["findings"][0]["within_grace"] is True

    def test_dead_durable_session_with_everything_delivered_is_not_a_finding(self, guard, repo):
        """Смерть сессии сама по себе — не находка: доставленное объявление остаётся тишиной."""
        rep = report(guard, repo,
                     [durable_entry("cycle231", [repo / "scripts" / "kept.py"], 71512)],
                     ps=fake_ps({}), now=_IN_WINDOW)
        assert rep["findings"] == [] and rep["unmeasured"] == []
        assert len(rep["fresh"]) == 1                          # но и в тишину не роняется
        assert "находки нет" in rep["fresh"][0]["reason"]
        assert rep["exit_code"] == 0

    def test_unmeasured_path_of_a_dead_session_fails_closed_inside_window(self, guard, repo):
        """Запись, которую мы взялись мерить, меряется до конца — включая fail-CLOSED."""
        rep = report(guard, repo,
                     [durable_entry("cycle231", [Path("/вне/репозитория/x.py")], 71512)],
                     ps=fake_ps({}), now=_IN_WINDOW)
        assert rep["findings"] == []
        assert len(rep["unmeasured"]) == 1
        assert rep["exit_code"] == 2

    def test_orphan_and_expired_findings_do_not_collapse_into_one(self, guard, repo):
        """Один и тот же файл от сироты-в-окне и от просроченной — разной срочности."""
        (repo / "scripts" / "kept.py").write_text("общая правка\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle231", [repo / "scripts" / "kept.py"], 71512),
                      entry("pid31439", [repo / "scripts" / "kept.py"],
                            ts="2026-01-15T00:00:00Z")],
                     ps=fake_ps({}), now=_IN_WINDOW)
        assert sorted(f["within_grace"] for f in rep["findings"]) == [False, True]


# ── 3. fail-CLOSED: «не смог измерить» ≠ «всё доставлено» ────────────────────

class TestFailClosed:
    def test_unparsable_process_start_is_unmeasured_not_alive(self, guard, repo):
        rep = report(guard, repo, [entry("pid4242", [repo / "x.py"])],
                     ps=fake_ps({4242: (0, "не-дата\n")}))
        assert rep["findings"] == []
        assert len(rep["unmeasured"]) == 1
        assert "не-дата" in rep["unmeasured"][0]["reason"]     # причина цитируется вербатим
        assert rep["exit_code"] == 2

    def test_ps_unavailable_is_unmeasured(self, guard, repo):
        rep = report(guard, repo, [entry("pid4242", [repo / "x.py"])],
                     ps=fake_ps({4242: (127, "")}))
        assert rep["unmeasured"] and rep["exit_code"] == 2

    def test_session_id_without_pid_is_unmeasured(self, guard, repo):
        rep = report(guard, repo, [entry("headless-runner-7", [repo / "x.py"])])
        assert rep["findings"] == []
        assert "headless-runner-7" in rep["unmeasured"][0]["reason"]
        assert rep["exit_code"] == 2

    def test_unparsable_entry_timestamp_is_unmeasured(self, guard, repo):
        """Без метки времени нельзя измерить возраст объявления ⇒ решение не принимается."""
        rep = report(guard, repo, [entry("pid4242", [repo / "x.py"], ts="не-дата")])
        assert rep["findings"] == []
        assert rep["unmeasured"] and rep["exit_code"] == 2

    def test_path_outside_repo_is_unmeasured_not_ignored(self, guard, repo, tmp_path):
        """Путь в удалённом /tmp-worktree измерить нельзя — молча пропустить нельзя тоже."""
        rep = report(guard, repo, [entry("pid31439", [tmp_path / "gone_wt" / "f.py"])])
        assert rep["findings"] == []
        assert rep["unmeasured"] and rep["exit_code"] == 2

    def test_unmeasured_wins_over_findings_in_exit_code(self, guard, repo):
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "orphan.py"]),
                                   entry("headless-runner-7", [repo / "orphan.py"])])
        assert rep["findings"] and rep["unmeasured"]
        assert rep["exit_code"] == 2

    def test_missing_base_ref_is_not_green(self, guard, repo):
        rep = guard.build_report(entries=[entry("pid31439", [repo / "scripts" / "kept.py"])],
                                 root=repo, base_ref="origin/nope",
                                 self_session="pid999999", ps=fake_ps({}))
        assert rep["findings"] == []
        assert rep["unmeasured"] and rep["exit_code"] == 2
        assert "origin/nope" in json.dumps(rep, ensure_ascii=False)

    def test_root_is_not_a_git_repo_is_not_green(self, guard, tmp_path):
        plain = tmp_path / "plain"
        plain.mkdir()
        rep = guard.build_report(entries=[entry("pid31439", [plain / "f.py"])],
                                 root=plain, base_ref="base",
                                 self_session="pid999999", ps=fake_ps({}))
        assert rep["exit_code"] == 2


# ── 4. чтение журнала объявлений ─────────────────────────────────────────────

class TestLogReading:
    def test_last_n_takes_the_newest_entries(self, guard, tmp_path):
        log = tmp_path / "log.jsonl"
        log.write_text("".join(json.dumps(entry(f"pid{i}", [], summary=f"s{i}")) + "\n"
                               for i in range(10)), encoding="utf-8")
        rows, bad = guard.read_entries(log, last=3)
        assert [r["summary"] for r in rows] == ["s7", "s8", "s9"]
        assert bad == 0

    def test_all_entries_when_last_is_none(self, guard, tmp_path):
        log = tmp_path / "log.jsonl"
        log.write_text("".join(json.dumps(entry(f"pid{i}", [])) + "\n" for i in range(10)),
                       encoding="utf-8")
        rows, _ = guard.read_entries(log, last=None)
        assert len(rows) == 10

    def test_malformed_line_is_counted_not_silently_dropped(self, guard, tmp_path):
        log = tmp_path / "log.jsonl"
        log.write_text(json.dumps(entry("pid101", [])) + "\n{битая строка\n", encoding="utf-8")
        rows, bad = guard.read_entries(log, last=None)
        assert len(rows) == 1 and bad == 1

    def test_missing_log_is_reported_as_unmeasured(self, guard, repo, tmp_path):
        rc = guard.main(["--root", str(repo), "--base", "base",
                         "--log", str(tmp_path / "nope.jsonl")])
        assert rc == 2


# ── 5. worktree того же репозитория ──────────────────────────────────────────

class TestWorktreePaths:
    def test_path_inside_linked_worktree_maps_to_repo_relative(self, guard, repo, tmp_path):
        """Протокол ОБЯЗЫВАЕТ worktree (§3.4) — объявленный worktree-путь должен проверяться,
        а не уходить в «не измерено»."""
        wt = tmp_path / "wt"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt), "base")
        (wt / "scripts" / "brand_new.py").write_text("work\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [wt / "scripts" / "brand_new.py"])])
        assert [f["path"] for f in rep["findings"]] == ["scripts/brand_new.py"]

    def test_path_in_a_foreign_repo_is_unmeasured(self, guard, repo, tmp_path):
        other = tmp_path / "other"
        other.mkdir()
        _git(tmp_path, "init", "-q", str(other))
        (other / "f.py").write_text("x\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [other / "f.py"])])
        assert rep["findings"] == []
        assert rep["unmeasured"] and rep["exit_code"] == 2

    def test_change_living_only_in_a_worktree_is_found(self, guard, repo, tmp_path):
        """Главный сценарий карточки: правка осталась в /tmp-worktree, хост-дерево её не
        видело (пуш идёт прямо в origin, локальный git дрейфует), на базе её нет.
        Сверка только с хост-деревом такую работу пропускает — проверено историческим
        прогоном на настоящем `session_changes.jsonl`."""
        wt = tmp_path / "wt"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt), "base")
        (wt / "scripts" / "kept.py").write_text("исправлено в worktree\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert str(wt) in rep["findings"][0]["detail"]

    def test_worktree_listing_failure_is_unmeasured(self, guard, repo, monkeypatch):
        """Не смогли перечислить рабочие деревья ⇒ сверка была бы неполной ⇒ не «всё ОК»."""
        real = guard._git

        def spy(cwd, *args):
            if args[:1] == ("worktree",):
                return 1, "", "boom"
            return real(cwd, *args)

        rep = guard.build_report(entries=[entry("pid31439", [repo / "scripts" / "kept.py"])],
                                 root=repo, base_ref="base", self_session="pid999999",
                                 ps=fake_ps({}), git=spy, now=_NOW)
        assert rep["findings"] == []
        assert rep["unmeasured"] and rep["exit_code"] == 2

    def test_stale_clean_checkout_is_not_a_finding(self, guard, repo, tmp_path):
        """Класс ложных срабатываний, измеренный на живых данных: заброшенный worktree стоит
        на СТАРОМ коммите и расходится с origin в сотнях файлов, которых никто не трогал.
        Работы там нет (дерево чистое) ⇒ и находки быть не должно."""
        old = _git(repo, "rev-parse", "HEAD").stdout.strip()
        (repo / "scripts" / "kept.py").write_text("продвинулись вперёд\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "base ушла вперёд")
        _git(repo, "branch", "-f", "base", "HEAD")
        _git(repo, "checkout", "-q", old)                 # хост-дерево тоже отстало, но чисто
        stale = tmp_path / "stale"
        _git(repo, "worktree", "add", "-q", "--detach", str(stale), old)
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        assert rep["findings"] == []
        assert rep["exit_code"] == 0

    def test_diff_failure_in_one_checkout_is_unmeasured(self, guard, repo, tmp_path):
        """Одно дерево не сравнилось ⇒ вывод «всё доставлено» был бы про непроверенное."""
        real = guard._git

        def spy(cwd, *args):
            if "diff" in args:
                return 128, "", "boom"
            return real(cwd, *args)

        rep = guard.build_report(entries=[entry("pid31439", [repo / "scripts" / "kept.py"])],
                                 root=repo, base_ref="base", self_session="pid999999",
                                 ps=fake_ps({}), git=spy, now=_NOW)
        assert rep["unmeasured"] and rep["exit_code"] == 2

    def test_relative_path_is_treated_as_repo_relative(self, guard, repo):
        (repo / "scripts" / "brand_new.py").write_text("work\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", ["scripts/brand_new.py"])])
        assert [f["path"] for f in rep["findings"]] == ["scripts/brand_new.py"]


# ── 6. CLI: коды возврата и вывод ────────────────────────────────────────────

class TestCli:
    @pytest.fixture(autouse=True)
    def _identity_is_not_the_runner(self, monkeypatch):
        """Личность сессии задаётся ЯВНО, иначе исход теста решает pid прогона.

        `main()` берёт `SPA_SESSION_ID` либо, за его отсутствием, `pid<os.getpid()>`, а запись
        своей сессии по построению пропускается. Фикстуры ниже объявлены от `pid4242`/`pid31439`,
        и на Linux-раннере (pid'ы малые и последовательные) прогон получил ровно **4242**: своя
        запись пропущена ⇒ «не измерено» исчезло ⇒ `rc 0` вместо `2`. Замерено, а не выведено:
        `SPA_SESSION_ID=pid4242 pytest -k TestCli` роняет ровно тот же ассерт, что и CI 14.08.

        Сам пропуск своей записи проверяется отдельно и явно
        (`TestLiveSessionsNeverReported::test_self_session_is_never_reported`, личность передаётся
        аргументом) — здесь ничего не ослаблено.
        """
        monkeypatch.setenv("SPA_SESSION_ID", "pid-этой-сессии-нет-ни-в-одной-фикстуре")

    def _log(self, tmp_path, entries):
        log = tmp_path / "log.jsonl"
        log.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries),
                       encoding="utf-8")
        return log

    def test_exit_zero_only_when_everything_measured_and_delivered(self, guard, repo, tmp_path, monkeypatch):
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        log = self._log(tmp_path, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        assert guard.main(["--root", str(repo), "--base", "base", "--log", str(log)]) == 0

    def test_exit_one_on_findings(self, guard, repo, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        log = self._log(tmp_path, [entry("pid31439", [repo / "orphan.py"])])
        assert guard.main(["--root", str(repo), "--base", "base", "--log", str(log)]) == 1
        out = capsys.readouterr().out
        assert "orphan.py" in out and "pid31439" in out

    def test_json_output_is_machine_readable(self, guard, repo, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        log = self._log(tmp_path, [entry("pid31439", [repo / "orphan.py"])])
        guard.main(["--root", str(repo), "--base", "base", "--log", str(log), "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert payload["findings"][0]["path"] == "orphan.py"
        assert payload["base_ref"] == "base"
        assert payload["exit_code"] == 1

    def test_output_never_claims_ok_when_something_unmeasured(self, guard, repo, tmp_path, monkeypatch, capsys):
        """Ровно тот класс дефектов, что чинили циклы #29–#40: «OK» о непроверенном."""
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({4242: (0, "не-дата\n")}))
        log = self._log(tmp_path, [entry("pid4242", [repo / "scripts" / "kept.py"])])
        rc = guard.main(["--root", str(repo), "--base", "base", "--log", str(log)])
        out = capsys.readouterr().out
        assert rc == 2
        assert "НЕ ИЗМЕРЕНО" in out
        assert "всё доставлено" not in out

    def test_clean_run_says_measured_and_delivered(self, guard, repo, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        log = self._log(tmp_path, [entry("pid31439", [repo / "scripts" / "kept.py"])])
        guard.main(["--root", str(repo), "--base", "base", "--log", str(log)])
        assert "всё доставлено" in capsys.readouterr().out


# ── 7. скрипт остаётся read-only и stdlib-only ───────────────────────────────

class TestInvariants:
    def test_script_writes_nothing(self, guard, repo, tmp_path, monkeypatch):
        """Шаг 0 не должен ничего менять: ни файлов, ни индекса git."""
        (repo / "orphan.py").write_text("orphan\n", encoding="utf-8")
        log = tmp_path / "log.jsonl"
        log.write_text(json.dumps(entry("pid31439", [repo / "orphan.py"])) + "\n", encoding="utf-8")
        before = {p: p.stat().st_mtime_ns for p in sorted(repo.rglob("*")) if p.is_file()}
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        guard.main(["--root", str(repo), "--base", "base", "--log", str(log)])
        after = {p: p.stat().st_mtime_ns for p in sorted(repo.rglob("*")) if p.is_file()}
        assert before == after
        assert _git(repo, "status", "--porcelain").stdout.count("orphan.py") == 1

    def test_no_network_and_no_third_party_imports(self, guard):
        """Инвариант #4 (только stdlib) + шаг 0 не ходит в сеть: `git fetch` внутри запрещён."""
        src = (ROOT / "scripts" / "check_undelivered_work.py").read_text(encoding="utf-8")
        for banned in ("import requests", "import urllib.request", "from urllib",
                       "import web3", "import numpy", "import pandas", "anthropic", "openai"):
            assert banned not in src, banned

    def test_git_fetch_is_never_invoked(self, guard, repo, tmp_path, monkeypatch):
        calls = []
        real = guard._git

        def spy(cwd, *args):
            calls.append(args)
            return real(cwd, *args)

        monkeypatch.setattr(guard, "_git", spy)
        monkeypatch.setattr(guard, "_ps_lstart", fake_ps({}))
        log = tmp_path / "log.jsonl"
        log.write_text(json.dumps(entry("pid31439", [repo / "scripts" / "kept.py"])) + "\n",
                       encoding="utf-8")
        guard.main(["--root", str(repo), "--base", "base", "--log", str(log)])
        assert calls and all(a[0] != "fetch" for a in calls)


# ── 9. мёртвая регистрация рабочего дерева ───────────────────────────────────
#
# Положительный контроль замера 06.08 (карточка `inbox-shag-0a-iz-worktree-daet-18-strok-ne-izm`):
# 16 каталогов с уцелевшими файлами и мёртвой git-привязкой давали 18 строк «НЕ ИЗМЕРЕНО» и
# код 2 на ПУСТОМ месте — сверять там нечего, а шаг 0a обязателен каждый цикл, и разбирать
# этот шум сессия обязана руками. Класс — «необратимое „не измерено“ морит очередь»:
# однажды в тех же строках окажется настоящая находка, а читать их уже перестанут.
#
# Состояние воспроизводится точно так же, как оно возникает в жизни: у линкованного worktree
# исчезает файл `.git`, служебная запись в `.git/worktrees/` остаётся ⇒ git продолжает
# перечислять дерево, помечая его `prunable`, каталог с файлами на месте, а любой git-вызов
# внутри падает с «not a git repository».

def _dead_binding_worktree(repo, path):
    """Линкованный worktree, у которого убита git-привязка (каталог и файлы остались)."""
    _git(repo, "worktree", "add", "-q", "--detach", str(path), "base")
    (path / ".git").unlink()                     # ровно то, что делает уборка /tmp
    assert path.is_dir() and (path / "scripts" / "kept.py").exists()
    return path


class TestDeadWorktreeRegistration:
    def test_dead_binding_is_not_unmeasured(self, guard, repo, tmp_path):
        """ГЛАВНОЕ: 18 строк шума и код 2 больше не берутся из ничего.

        На непочиненном коде каталог проходил в сверку по признаку «существует», оба
        `git diff` падали, и каждый падёж становился строкой «НЕ ИЗМЕРЕНО»."""
        _dead_binding_worktree(repo, tmp_path / "spa_wt_dead")
        rep = report(guard, repo, [])
        assert rep["unmeasured"] == [], rep["unmeasured"]
        assert rep["exit_code"] == 0

    def test_dead_binding_is_named_once_per_directory(self, guard, repo, tmp_path):
        """Не молчание: каталог назван — но ОДНОЙ строкой, а не по строке на git-вызов."""
        dead = _dead_binding_worktree(repo, tmp_path / "spa_wt_dead")
        rep = report(guard, repo, [])
        assert [d["path"] for d in rep["dead_worktrees"]] == [str(dead)]
        assert guard.render(rep).count(str(dead)) == 1

    def test_dead_binding_is_not_called_unsynced_with_base(self, guard, repo, tmp_path):
        """Формулировка — часть находки: «с базой НЕ сверено» звучит как несделанная работа
        сторожа, тогда как сверять там нечего (это не чекаут, а остатки файлов)."""
        dead = _dead_binding_worktree(repo, tmp_path / "spa_wt_dead")
        text = guard.render(report(guard, repo, []))
        assert "рабочее дерево с базой НЕ сверено" not in text
        assert "привязки нет" in text and str(dead) in text

    def test_dead_binding_does_not_hide_live_worktree_work(self, guard, repo, tmp_path):
        """Радиус: соседнее ЖИВОЕ дерево по-прежнему сверяется (иначе правка стала бы
        глушилкой для главного сценария шага 0a)."""
        _dead_binding_worktree(repo, tmp_path / "spa_wt_dead")
        live = tmp_path / "spa_wt_live"
        _git(repo, "worktree", "add", "-q", "--detach", str(live), "base")
        (live / "scripts" / "kept.py").write_text("работа только в worktree\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [live / "scripts" / "kept.py"])])
        assert [f["path"] for f in rep["findings"]] == ["scripts/kept.py"]
        assert rep["findings"][0]["state"] == guard.DIFFERS

    def test_cards_in_dead_binding_tree_are_still_found(self, guard, repo, tmp_path):
        """Покрытие сторожа карточек НЕ сужается: карточки ищутся по файловой системе, git
        для этого не нужен — недоставленная карточка в мёртвом каталоге обязана находиться."""
        dead = _dead_binding_worktree(repo, tmp_path / "spa_wt_dead")
        tracker = dead / guard.TRACKER_REL
        tracker.mkdir(parents=True, exist_ok=True)
        (tracker / "inbox-zabytaya.md").write_text("---\nstatus: new\n---\nтело\n",
                                                   encoding="utf-8")
        base_tracker = repo / guard.TRACKER_REL
        base_tracker.mkdir(parents=True, exist_ok=True)
        (base_tracker / "inbox-est-na-baze.md").write_text("---\nstatus: new\n---\nтело\n",
                                                           encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "карточка на базе")
        _git(repo, "branch", "-f", "base", "HEAD")

        rep = report(guard, repo, [])
        assert [c["card"] for c in rep["card_findings"]] == ["inbox-zabytaya"]

    def test_live_tree_with_unreadable_binding_stays_unmeasured(self, guard, repo, tmp_path):
        """Ослабления нет. fail-CLOSED снимается ТОЛЬКО там, где авторитетный источник — сам
        git — объявил запись `prunable`. Если git считает дерево живым, а привязка не
        читается, это не объяснено ничем и остаётся «не измерено» (код 2)."""
        ghost = tmp_path / "spa_wt_ghost"
        ghost.mkdir()
        real = guard._git

        def fake(cwd, *args):
            if args[:2] == ("worktree", "list"):                 # git о prunable МОЛЧИТ
                rc, out, err = real(cwd, *args)
                return rc, out + f"\nworktree {ghost}\ndetached\n", err
            if Path(str(cwd)) == ghost:
                return 128, "", "fatal: not a git repository"
            return real(cwd, *args)

        rep = report_with_git(guard, repo, [], git=fake)
        assert rep["dead_worktrees"] == []
        assert any(str(ghost) in (u.get("path") or "") for u in rep["unmeasured"])
        assert rep["exit_code"] == 2


class TestDeletedWorktreeIsNamedTruthfully:
    def test_deleted_worktree_is_not_called_a_foreign_repository(self, guard, repo, tmp_path):
        """Живая строка каждого цикла 07.08: объявленный путь из УДАЛЁННОГО worktree
        описывался как «путь не принадлежит этому репозиторию» — то есть как ошибка
        объявления (объявили чужой файл), тогда как это потеря СВОЕЙ работы.
        Вердикт не меняется (по-прежнему «не измерено», код 2) — меняется читаемое."""
        rep = report(guard, repo, [entry("pid31439",
                                         [tmp_path / "spa_wt_gone" / "docs" / "STATE.md"])])
        assert rep["exit_code"] == 2
        reason = rep["unmeasured"][0]["reason"]
        assert "не принадлежит этому репозиторию" not in reason
        assert "рабочее дерево удалено" in reason

    def test_path_in_a_genuinely_foreign_repo_keeps_its_own_reason(self, guard, repo, tmp_path):
        """Контроль в обратную сторону: у настоящего чужого репозитория каталоги НА МЕСТЕ,
        и прежняя формулировка обязана сохраниться — иначе новая проглотила бы старый класс."""
        other = tmp_path / "other"
        (other / "scripts").mkdir(parents=True)
        _git(tmp_path, "init", "-q", str(other))
        (other / "scripts" / "f.py").write_text("чужое\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [other / "scripts" / "f.py"])])
        assert rep["exit_code"] == 2
        assert "не принадлежит этому репозиторию" in rep["unmeasured"][0]["reason"]


class TestReapedTreeCarriesItsMeasurement:
    """Квитанция снятого дерева (`data/worktree_reap_log.jsonl`, цикл #230).

    Уборка мёртвых деревьев (`scripts/reap_stale_worktrees.py`) убирает осадок находок, но
    сама превращала бы каждый объявленный путь внутри снятого дерева в НЕОБРАТИМОЕ «измерить
    нечем» (код 2) — тот самый класс, которым уже морили очередь. Квитанция несёт измерение,
    сделанное ДО снятия. Здесь проверяется, что пропуск даётся ровно объяснённым путям и
    никому больше."""

    @staticmethod
    def _ledger(repo, rows):
        (repo / "data").mkdir(exist_ok=True)
        (repo / "data" / "worktree_reap_log.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    def test_explained_path_is_measured_not_unmeasured(self, guard, repo, tmp_path):
        wt = tmp_path / "spa_wt_c191"
        self._ledger(repo, [{"ts": "2026-08-14T16:00:00Z", "worktree": str(wt), "base": "base",
                             "archive": "/arch/spa_wt_c191-STAMP",
                             "paths": {"docs/STATE.md": "superseded"}}])
        rep = report(guard, repo, [entry("pid31439", [wt / "docs" / "STATE.md"])])
        assert rep["unmeasured"] == [], rep["unmeasured"]
        assert rep["findings"] == []
        assert len(rep["reaped"]) == 1
        assert "архив" in rep["reaped"][0]["reason"]
        assert rep["exit_code"] == 0

    def test_path_marked_undelivered_at_reap_is_never_silent(self, guard, repo, tmp_path):
        """Правило такие деревья не снимает; если снятие всё же случилось — молчать нельзя."""
        wt = tmp_path / "spa_wt_rnd49"
        self._ledger(repo, [{"ts": "2026-08-14T16:00:00Z", "worktree": str(wt), "base": "base",
                             "archive": "/arch/x",
                             "paths": {"scripts/edge_criterion_consensus.py": "unique"}}])
        rep = report(guard, repo, [entry("pid31439", [wt / "scripts" / "edge_criterion_consensus.py"])])
        assert rep["exit_code"] == 2
        assert "'unique'" in rep["unmeasured"][0]["reason"]

    def test_path_absent_from_ledger_and_from_base_stays_visible_as_a_verdict(self, guard, repo,
                                                                              tmp_path):
        """Файл, которого нет ни в квитанции, ни на базе, — НЕ тишина. Но и не «потеря».

        **Намеренная правка теста (цикл #292, инв. #16 — обоснование здесь и в журнале
        `docs/journal/2026-W34.md`).** Тест закреплял ВЕРДИКТ `absent` («не доставлено»), и
        именно этот вердикт карточка `inbox-shag-0a-u-snyatogo-dereva-kvitantsiya-uz` назвала
        неверным: квитанция снятия перечисляет каждый расходившийся с базой путь и составлена
        ДО снятия, значит путь, которого в ней нет и которого нет на базе, в дереве не
        существовал. Замер 18.08: обе записи раздела «НЕ ДОСТАВЛЕНО» (2 из 2) были этого класса.

        Ослабления нет, и проверка здесь СТАЛА СТРОЖЕ, а не мягче: к прежнему утверждению
        «код возврата 1» добавлены «находка не исчезла» и «вердикт назван». Полный разбор
        границ (churn · история базы · нечитаемое правило) — `test_undelivered_reaped_receipt.py`,
        там же обратные контроли."""
        wt = tmp_path / "spa_wt_c191"
        self._ledger(repo, [{"ts": "2026-08-14T16:00:00Z", "worktree": str(wt), "base": "base",
                             "archive": "/arch/x", "paths": {"docs/STATE.md": "delivered"}}])
        rep = report(guard, repo, [entry("pid31439", [wt / "scripts" / "brand_new.py"])])
        assert rep["exit_code"] == 1                      # видимость находки НЕ изменилась
        assert rep["findings"] == []
        assert [n["state"] for n in rep["nowhere"]] == [guard.NOWHERE]
        assert "в дереве его на момент снятия НЕ БЫЛО" in rep["nowhere"][0]["detail"]

    def test_path_absent_from_ledger_but_present_on_base_is_explained(self, guard, repo, tmp_path):
        """В квитанции только расходившиеся пути: объявленный, но не тронутый файл терять нечем."""
        wt = tmp_path / "spa_wt_c191"
        self._ledger(repo, [{"ts": "2026-08-14T16:00:00Z", "worktree": str(wt), "base": "base",
                             "archive": "/arch/x", "paths": {"docs/STATE.md": "delivered"}}])
        rep = report(guard, repo, [entry("pid31439", [wt / "scripts" / "kept.py"])])
        assert rep["exit_code"] == 0 and len(rep["reaped"]) == 1

    def test_tree_without_a_receipt_stays_unmeasured(self, guard, repo, tmp_path):
        """Контроль в обратную сторону: пропуск даёт КВИТАНЦИЯ, а не сам факт пропажи дерева."""
        self._ledger(repo, [{"ts": "2026-08-14T16:00:00Z", "worktree": str(tmp_path / "other"),
                             "base": "base", "archive": "/arch/x", "paths": {}}])
        rep = report(guard, repo, [entry("pid31439", [tmp_path / "spa_wt_gone" / "docs" / "STATE.md"])])
        assert rep["exit_code"] == 2
        assert "рабочее дерево удалено" in rep["unmeasured"][0]["reason"]

    def test_broken_ledger_is_named_not_swallowed(self, guard, repo, tmp_path):
        (repo / "data").mkdir(exist_ok=True)
        (repo / "data" / "worktree_reap_log.jsonl").write_text("{битое\n", encoding="utf-8")
        rep = report(guard, repo, [])
        assert rep["exit_code"] == 2
        assert any("снятых деревьев" in u["reason"] for u in rep["unmeasured"])

    def test_no_ledger_at_all_is_normal(self, guard, repo):
        """Уборку могли ни разу не запускать — отсутствие журнала не находка."""
        rep = report(guard, repo, [])
        assert rep["exit_code"] == 0 and rep["reaped"] == []


# ── 12. объявленное ИМЯ, которого не существовало нигде ──────────────────────
#
# Карточка `inbox-shag-0a-vechno-dokladyvaet-o-faile-kotor` (цикл #239, закрыта #243).
# Объявление владения пишется АВАНСОМ, до того как ответ известен, и у исследовательского
# слоя имя результата меняется на ходу: `pid16782` объявила `scripts/edge_risk_shape_budget.py`
# (#55 RSB), доставила `scripts/edge_cash_sleeve_frontier.py` (#55 CSF) и умерла до пуша.
# Находка про объявленное имя честна по контракту сторожа и при этом НЕ снимаема ничем, кроме
# подлога (создать пустышку с нужным именем), — то есть вечна.
#
# Замер до правки (весь журнал, 852 записи, 15.08): 42 находки ABSENT, из них 38 — этот класс,
# настоящей недоставленной работы 2. Девять десятых раздела «НЕ ДОСТАВЛЕНО» учили пролистывать
# его целиком.
#
# Границы, названные в карточке заранее и соблюдённые здесь: горизонта по времени НЕ вводится
# (возраст — не признак ложности, #233), права снять свою находку задним числом у сессии не
# появилось (#226), код возврата не смягчён.

class TestDeclaredNameThatNeverExisted:
    def test_never_created_name_is_not_called_undelivered_work(self, guard, repo):
        """Имени нет ни на базе, ни в её истории, ни в одном дереве ⇒ поднимать нечего."""
        rep = report(guard, repo, [entry("pid16782", [repo / "scripts" / "edge_rsb.py"])])
        assert rep["findings"] == []
        assert [f["path"] for f in rep["nowhere"]] == ["scripts/edge_rsb.py"]
        assert "НИГДЕ" in rep["nowhere"][0]["detail"]

    def test_lost_work_lying_in_a_worktree_is_still_a_finding(self, guard, repo, tmp_path):
        """ОБРАТНЫЙ КОНТРОЛЬ, зелёный на ОБОИХ деревьях НАМЕРЕННО — им и доказывается, что
        настоящая потеря не переехала в «поднимать нечего».

        Точная форма живого случая: `scripts/edge_criterion_consensus.py` лежит в
        `/tmp/spa_wt_rnd49`, на origin его нет. Байты существуют ⇒ поднимать ЕСТЬ что."""
        wt = tmp_path / "spa_wt_rnd49"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt), "base")
        (wt / "scripts" / "edge_criterion_consensus.py").write_text("работа\n", encoding="utf-8")
        rep = report(guard, repo,
                     [entry("pid29046", [repo / "scripts" / "edge_criterion_consensus.py"])])
        assert rep.get("nowhere", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["exit_code"] == 1

    def test_finding_names_the_tree_that_holds_the_bytes(self, guard, repo, tmp_path):
        """Побочное усиление той же правки: раз деревья всё равно опрошены, находка называет
        КОНКРЕТНОЕ дерево, где лежит работа, вместо «на базе нет; локально тоже нет»."""
        wt = tmp_path / "spa_wt_rnd49"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt), "base")
        (wt / "scripts" / "edge_criterion_consensus.py").write_text("работа\n", encoding="utf-8")
        rep = report(guard, repo,
                     [entry("pid29046", [repo / "scripts" / "edge_criterion_consensus.py"])])
        assert str(wt) in rep["findings"][0]["detail"]        # дерево НАЗВАНО, а не «где-то»
        assert "поднять" in rep["findings"][0]["detail"]

    def test_path_that_lived_on_base_and_was_deleted_is_not_nowhere(self, guard, repo):
        """Второй контроль: путь БЫЛ на базе и удалён — это не «имени не было».

        ИНВ. #16 — ожидаемый вердикт изменён НАМЕРЕННО (цикл #298, карточка
        `inbox-shag-0a-zovet-podnimat-udalennyi-na-orig`). Вход не изменился ни на байт;
        различение, ради которого тест написан («удаление ≠ имени не было»), не ослаблено —
        `nowhere` по-прежнему пуст, и это утверждается первым. Изменилось второе утверждение:
        прежняя редакция требовала, чтобы удаление жило в разделе «НЕ ДОСТАВЛЕНО» с кодом 1,
        а её обоснование («сворачивать такое в поднимать-нечего значило бы прятать удаление»)
        цикл #298 разобрал по частям — удаление НЕ прячется, у него свой раздел, своя строка
        и своё объяснение в каждом отчёте; пряталось бы оно молчанием, а не вердиктом.
        Проверка УСИЛЕНА: утверждаются раздел, вердикт и отсутствие пути в находках."""
        (repo / "scripts" / "gone.py").write_text("жил на базе\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "add gone.py")
        _git(repo, "branch", "-f", "base", "HEAD")
        _git(repo, "rm", "-q", "scripts/gone.py")
        _git(repo, "commit", "-qm", "rm gone.py")
        _git(repo, "branch", "-f", "base", "HEAD")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "gone.py"])])
        assert rep.get("nowhere", []) == []                # удаление ≠ «имени не было»
        assert rep["findings"] == []
        assert [f["path"] for f in rep["deleted_on_origin"]] == ["scripts/gone.py"]
        assert "истории" in rep["deleted_on_origin"][0]["detail"]

    def test_unreadable_history_keeps_the_finding(self, guard, repo):
        """fail-CLOSED: не смогли прочитать историю ⇒ вердикт «нигде» НЕ выносится,
        запись остаётся находкой, а причина дописывается вслух."""
        real = guard._git

        def spy(cwd, *args):
            if args[:1] == ("log",):
                return 1, "", "boom"
            return real(cwd, *args)

        rep = report_with_git(guard, repo,
                              [entry("pid31439", [repo / "scripts" / "never_written.py"])], spy)
        assert rep.get("nowhere", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert "НЕ ИЗМЕРЕНО" in rep["findings"][0]["detail"]
        assert rep["exit_code"] == 1

    def test_nowhere_alone_never_yields_a_green_exit_code(self, guard, repo):
        """Правка меняет ВЕРДИКТ и место в отчёте, а не видимость: пути к «✅ всё доставлено»
        через этот класс нет (инв. #2)."""
        rep = report(guard, repo, [entry("pid16782", [repo / "scripts" / "edge_rsb.py"])])
        assert rep["exit_code"] == 1
        text = guard.render(rep)
        assert "НЕ СУЩЕСТВУЕТ НИГДЕ" in text
        assert "ПОДНИМАТЬ НЕЧЕГО" in text
        assert "✅ измерено полностью, всё доставлено" not in text

    def test_nowhere_is_rendered_apart_from_undelivered(self, guard, repo, tmp_path):
        """Обе строки в одном отчёте — и в РАЗНЫХ разделах: смысл правки в том, что глаз
        перестаёт учиться пролистывать «НЕ ДОСТАВЛЕНО»."""
        wt = tmp_path / "wt"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt), "base")
        (wt / "scripts" / "real_loss.py").write_text("работа\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid101", [repo / "scripts" / "real_loss.py"]),
                                   entry("pid2", [repo / "scripts" / "phantom.py"])])
        text = guard.render(rep)
        assert text.index("НЕ ДОСТАВЛЕНО") < text.index("НЕ СУЩЕСТВУЕТ НИГДЕ")
        loss = text.index("scripts/real_loss.py")
        phantom = text.index("scripts/phantom.py")
        assert loss < text.index("НЕ СУЩЕСТВУЕТ НИГДЕ") < phantom

    def test_closing_announcement_names_what_was_delivered_instead(self, guard, repo):
        """Гипотеза карточки, проверенная кодом: закрывающее объявление (`card_state: done`)
        перечисляет фактически доставленное — по нему видно, что имя СМЕНИЛОСЬ, а не пропало.
        Утверждения «это переименование» сторож не делает: доказать связь имён нечем."""
        entries = [
            entry("pid53284", [repo / "spa_core" / "tests" / "test_check_card_claim.py"]),
            dict(entry("pid53284", [repo / "scripts" / "kept.py"]), card_state="done"),
        ]
        rep = report(guard, repo, entries)
        assert [f["path"] for f in rep["nowhere"]] == ["spa_core/tests/test_check_card_claim.py"]
        assert rep["nowhere"][0]["delivered_instead"] == ["scripts/kept.py"]
        assert "ДОСТАВИЛА" in guard.render(rep)

    def test_delivered_instead_is_empty_when_the_session_delivered_nothing(self, guard, repo):
        """Контроль в обратную сторону: подсказка не выдумывается там, где доставки не было."""
        rep = report(guard, repo, [entry("pid16782", [repo / "scripts" / "edge_rsb.py"])])
        assert rep["nowhere"][0]["delivered_instead"] == []
        assert "ДОСТАВИЛА" not in guard.render(rep)

    def test_glued_declaration_is_named_as_such(self, guard, repo):
        """5 из 38 живых случаев — объявление слепило несколько путей в ОДНУ строку; такого
        файла не существует по построению, и это надо сказать, а не отправлять искать."""
        rep = report(guard, repo, [entry("pid63921", ["scripts/a.py docs/B.md"])])
        assert len(rep["nowhere"]) == 1
        assert "слепило несколько путей" in rep["nowhere"][0]["detail"]

    def test_same_phantom_name_declared_twice_is_one_line(self, guard, repo):
        rep = report(guard, repo, [entry("pid101", [repo / "scripts" / "edge_rsb.py"]),
                                   entry("pid2", [repo / "scripts" / "edge_rsb.py"])])
        assert len(rep["nowhere"]) == 1
        assert rep["nowhere"][0]["also_declared_by"] == ["pid2"]

    def test_orphan_inside_grace_with_only_a_phantom_name_is_not_called_delivered(self, guard, repo):
        """Сирота в окне, у которой ВСЁ объявленное — фантом: в «свежие, находки нет» она
        уйти не должна, иначе класс вернулся бы через другую дверь."""
        e = durable_entry("cycle-243", [repo / "scripts" / "edge_rsb.py"], pid=4242,
                          ts="2026-01-20T11:00:00Z")
        rep = report(guard, repo, [e], ps=fake_ps({}))
        assert len(rep["nowhere"]) == 1 and rep["nowhere"][0]["within_grace"] is True
        assert not any("находки нет" in f["reason"] for f in rep["fresh"])


# ── 12-бис. путь УДАЛЁН на origin: удаление — тоже доставка ──────────────────
#
# Класс, измеренный циклом #298 на живом журнале (1011 записей, 37 деревьев): из 63 находок
# 5 были путями, удалёнными НА origin осознанно. Живой случай дня: корневой `__init__.py`,
# снятый циклом #297 через `github_delete` по решению карточки, — шаг 0a звал поднимать нашу
# собственную доставленную работу, причём в самом срочном разделе («ждать больше некого —
# сверить руками и поднять»), а объяснение В ТОЙ ЖЕ строке говорило «это удаление, а не
# пропажа объявленной работы». Улики печатались, вердикт из них не делался — тот же класс,
# что #243 (`nowhere`), #261 (`by_design`) и #292 (квитанция снятия).
#
# Снять такую находку нечем: она уходит только возвращением файла на origin, то есть отменой
# верного решения. Поэтому здесь — единственное место, где вердикт НЕ держит код возврата
# (обоснование у `exit_code`): дефекта нет ни в объявлении, ни в доставке.
#
# Каждый тест ниже — положительный контроль на форму реальной находки 19.08; обратные
# контроли названы в докстрингах явно.

class TestPathDeletedOnOrigin:
    def _delete_on_base(self, repo, rel="scripts/gone.py", body="жил на базе\n"):
        """Путь появляется на базе, попадает в её историю и затем удаляется."""
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(body, encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", f"add {rel}")
        _git(repo, "branch", "-f", "base", "HEAD")
        _git(repo, "rm", "-q", rel)
        _git(repo, "commit", "-qm", f"rm {rel}")
        _git(repo, "branch", "-f", "base", "HEAD")

    def test_deleted_path_is_not_called_orphaned_work(self, guard, repo):
        """Форма живого случая 19.08: объявленный путь удалён на базе ⇒ поднимать нечего."""
        self._delete_on_base(repo)
        rep = report(guard, repo, [entry("pid26632", [repo / "scripts" / "gone.py"])])
        assert rep["findings"] == []
        assert [f["path"] for f in rep["deleted_on_origin"]] == ["scripts/gone.py"]
        assert "ПОДНИМАТЬ НЕЧЕГО" in rep["deleted_on_origin"][0]["detail"]

    def test_deletion_alone_yields_a_green_exit_code(self, guard, repo):
        """Отличие от #243, и оно намеренное: у сторожа обязан быть путь обратно в зелёное.

        Иначе одно верное решение (удалить файл на origin) держит ненулевой код навсегда —
        «не измерено навсегда» в другой одежде. Недоставленное при этом НАЗВАНО в итоговой
        строке, а не растворено в «всё доставлено»."""
        self._delete_on_base(repo)
        rep = report(guard, repo, [entry("pid26632", [repo / "scripts" / "gone.py"])])
        assert rep["exit_code"] == 0
        text = guard.render(rep)
        assert "УДАЛЕНО НА base" in text
        assert "путь удалён на base" in text
        assert "✅ измерено полностью, всё доставлено" not in text

    def _tree_with(self, repo, tmp_path, body):
        wt = tmp_path / "spa_wt_live"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt), "base")
        (wt / "scripts").mkdir(parents=True, exist_ok=True)
        (wt / "scripts" / "gone.py").write_text(body, encoding="utf-8")
        return wt

    def test_unknown_bytes_under_a_deleted_name_are_still_a_finding(self, guard, repo, tmp_path):
        """ОБРАТНЫЙ КОНТРОЛЬ, главный, и ЗЕЛЁНЫЙ НА ОБОИХ ДЕРЕВЬЯХ НАМЕРЕННО — им и
        доказывается, что настоящая потеря не переехала в «поднимать нечего».

        В дереве под удалённым именем лежит содержимое, которого история ЭТОГО пути не помнит,
        — это может быть работа сессии, и она остаётся находкой с кодом 1. Утверждений о новых
        формулировках здесь нет намеренно: тест обязан держать ПОВЕДЕНИЕ и до правки, и после."""
        self._delete_on_base(repo)
        self._tree_with(repo, tmp_path, "НОВАЯ работа сессии\n")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "gone.py"])])
        assert rep.get("deleted_on_origin", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["exit_code"] == 1

    def test_finding_under_a_deleted_name_names_the_tree(self, guard, repo, tmp_path):
        """Побочное усиление той же правки, и оно ИЗМЕРИМО: до #298 `never_existed` спрашивал
        историю ПЕРВОЙ и до деревьев не доходил, поэтому под удалённым именем находка не могла
        назвать дерево ВООБЩЕ — печаталось общее «это удаление, а не пропажа», то есть строка
        отрицала собственную находку. Теперь дерево названо, а «удалением это не объясняется»
        сказано прямо."""
        self._delete_on_base(repo)
        wt = self._tree_with(repo, tmp_path, "НОВАЯ работа сессии\n")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "gone.py"])])
        detail = rep["findings"][0]["detail"]
        assert str(wt) in detail                                # дерево НАЗВАНО, а не «где-то»
        assert "поднимать может быть что" in detail
        assert "а не пропажа объявленной работы" not in detail  # строка не спорит сама с собой

    def test_bytes_already_known_to_history_are_not_a_finding(self, guard, repo, tmp_path):
        """Вторая половина той же проверки: в дереве лежит РОВНО то, что было на базе до
        удаления. Терять нечего — содержимое живёт в истории пути."""
        self._delete_on_base(repo)
        self._tree_with(repo, tmp_path, "жил на базе\n")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "gone.py"])])
        assert rep["findings"] == []
        assert [f["path"] for f in rep["deleted_on_origin"]] == ["scripts/gone.py"]

    def test_unreadable_history_keeps_the_finding(self, guard, repo):
        """fail-CLOSED (класс #226): историю не прочитали ⇒ вердикта нет, находка остаётся,
        причина сказана вслух."""
        self._delete_on_base(repo)
        real = guard._git

        def spy(cwd, *args):
            if args[:1] == ("log",):
                return 1, "", "boom"
            return real(cwd, *args)

        rep = report_with_git(guard, repo,
                              [entry("pid31439", [repo / "scripts" / "gone.py"])], spy)
        assert rep.get("deleted_on_origin", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert "НЕ ИЗМЕРЕНО" in rep["findings"][0]["detail"]
        assert rep["exit_code"] == 1

    def test_name_that_never_existed_stays_nowhere(self, guard, repo):
        """ОБРАТНЫЙ КОНТРОЛЬ: класс #243 не переехал в новый раздел. Имени не было на базе
        никогда ⇒ по-прежнему «не существует нигде» и по-прежнему код 1."""
        rep = report(guard, repo, [entry("pid16782", [repo / "scripts" / "edge_rsb.py"])])
        assert rep.get("deleted_on_origin", []) == []
        assert [f["path"] for f in rep["nowhere"]] == ["scripts/edge_rsb.py"]
        assert rep["exit_code"] == 1

    def test_deletion_is_rendered_apart_from_undelivered(self, guard, repo, tmp_path):
        """Смысл правки — глаз перестаёт учиться пролистывать «НЕ ДОСТАВЛЕНО»: настоящая
        потеря и удаление стоят в разных разделах одного отчёта."""
        self._delete_on_base(repo)
        wt = tmp_path / "wt"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt), "base")
        (wt / "scripts").mkdir(parents=True, exist_ok=True)
        (wt / "scripts" / "real_loss.py").write_text("работа\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid101", [repo / "scripts" / "real_loss.py"]),
                                   entry("pid2", [repo / "scripts" / "gone.py"])])
        text = guard.render(rep)
        assert text.index("НЕ ДОСТАВЛЕНО") < text.index("УДАЛЕНО НА base")
        assert text.index("scripts/real_loss.py") < text.index("УДАЛЕНО НА base")
        assert text.index("УДАЛЕНО НА base") < text.index("scripts/gone.py")
        assert rep["exit_code"] == 1                       # настоящая потеря держит код

    def test_same_deleted_path_declared_twice_is_one_line(self, guard, repo):
        """Тот же путь объявляют десятки сессий (сегодня — две записи об одном `__init__.py`):
        строка одна, объявившие перечисляются."""
        self._delete_on_base(repo)
        rep = report(guard, repo, [entry("pid101", [repo / "scripts" / "gone.py"]),
                                   entry("pid2", [repo / "scripts" / "gone.py"])])
        assert len(rep["deleted_on_origin"]) == 1
        assert rep["deleted_on_origin"][0]["also_declared_by"] == ["pid2"]

    def test_orphan_in_grace_with_only_a_deleted_path_is_not_called_delivered(self, guard, repo):
        """Сирота в окне, у которой ВСЁ объявленное — удалённый путь: в «свежие, находки нет»
        она уйти не должна, иначе класс вернулся бы через другую дверь (прецедент #243)."""
        self._delete_on_base(repo)
        e = durable_entry("cycle-297-pid26632", [repo / "scripts" / "gone.py"], pid=4242,
                          ts="2026-01-20T11:00:00Z")
        rep = report(guard, repo, [e], ps=fake_ps({}))
        assert len(rep["deleted_on_origin"]) == 1
        assert rep["deleted_on_origin"][0]["within_grace"] is True
        assert not any("находки нет" in f["reason"] for f in rep["fresh"])


# ── 13. чьё это расхождение: своё дерево сессии против чужих ─────────────────
#
# Класс, измеренный циклом #252 на живом журнале (872 записи, 46 рабочих деревьев): из 49
# находок 12 были ложным обвинением — сессия объявила путь из своего дерева, доставила его
# (коммит на origin проверен руками), её дерево совпадает с origin побайтно, а находка жила,
# потому что ТОТ ЖЕ путь расходится в чужих деревьях. `docs/STATE.md` расходится в 25
# деревьях, `docs/journal/<неделя>.md` — в 24, `_BOARD.md` — в 24: у трёх файлов, которые
# правит каждый цикл, источник расхождения вечен (прод-дерево не снимается по щиту #234).
#
# Каждый тест ниже — положительный контроль: воспроизводит форму реальной находки 16.08.

class TestWhoseDivergenceIsIt:
    def _two_trees(self, repo, tmp_path):
        """Своё дерево сессии (доставила) и чужое (держит недоставленное)."""
        mine = tmp_path / "spa_c250"
        theirs = tmp_path / "spa_c249"
        _git(repo, "worktree", "add", "-q", "--detach", str(mine), "base")
        _git(repo, "worktree", "add", "-q", "--detach", str(theirs), "base")
        return mine, theirs

    def test_delivered_session_is_not_accused_for_a_foreign_tree(self, guard, repo, tmp_path):
        """Форма находки cycle-250 / `docs/DYNAMIC_LEVERAGE_GUARDIAN.md` (коммит d0bf9d843):
        своё дерево чистое, расходится чужое ⇒ обвинения этой сессии быть не должно."""
        mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("чужая правка\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45250", [mine / "scripts" / "kept.py"])])
        # Контроль на неисправленном origin обязан краснеть на ПОВЕДЕНИИ, а не на отсутствии
        # ключа: там эта же запись печатается в разделе «подними руками».
        assert "НЕ ДОСТАВЛЕНО" not in guard.render(rep)
        assert [f.get("foreign_only") for f in rep["findings"]] == [True]
        assert str(theirs) in rep["findings"][0]["detail"]
        assert str(mine) in rep["findings"][0]["detail"]
        assert "НЕ ИЗМЕРЕНО" in rep["findings"][0]["detail"]

    def test_the_finding_itself_never_disappears(self, guard, repo, tmp_path):
        """ПОКРЫТИЕ НЕ СУЖЕНО (прецедент #243: меняется вердикт и раздел, не видимость).
        Байты, которых нет в истории origin, остаются названными, а код возврата — прежним."""
        mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("чужая правка\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45250", [mine / "scripts" / "kept.py"])])
        assert len(rep["findings"]) == 1 and rep["exit_code"] == 1
        text = guard.render(rep)
        assert "ЧУЖИХ ДЕРЕВЬЯХ" in text
        assert "✅ измерено полностью, всё доставлено" not in text
        assert "НЕ ДОСТАВЛЕНО" not in text          # из раздела «подними руками» — выведено

    def test_own_tree_divergence_is_still_a_plain_finding(self, guard, repo, tmp_path):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: своё дерево расходится ⇒ прежняя находка, прежний раздел.
        Настоящая потеря (11 из 49 в замере #252) правкой не задета."""
        mine, _theirs = self._two_trees(repo, tmp_path)
        (mine / "scripts" / "kept.py").write_text("моя недоставленная правка\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45244", [mine / "scripts" / "kept.py"])])
        assert [f.get("foreign_only") for f in rep["findings"]] in ([False], [None])
        assert rep["exit_code"] == 1
        text = guard.render(rep)
        assert "НЕ ДОСТАВЛЕНО" in text and "ЧУЖИХ ДЕРЕВЬЯХ" not in text

    def test_only_the_session_that_kept_the_work_is_accused(self, guard, repo, tmp_path):
        """Два объявителя одного пути — ровно живой случай `docs/STATE.md`: одна доставила,
        вторая нет. Находка обязана остаться ОДНА и принадлежать второй."""
        mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("недоставленное\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45250", [mine / "scripts" / "kept.py"]),
                                   entry("pid45249", [theirs / "scripts" / "kept.py"])])
        assert len(rep["findings"]) == 1
        assert rep["findings"][0]["session"] == "pid45249"
        assert rep["findings"][0].get("foreign_only") is not True

    def test_shadow_line_is_dropped_only_when_a_real_finding_exists(self, guard, repo, tmp_path):
        """Обратная сторона предыдущего: тень снимается ТОЛЬКО при живой находке по тому же
        пути. Мутация «снимать всегда» здесь и краснеет."""
        mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("ничьё\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45250", [mine / "scripts" / "kept.py"])])
        assert [f["path"] for f in rep["findings"]] == ["scripts/kept.py"]
        assert rep["exit_code"] == 1

    def test_relative_declaration_is_unmeasured_not_an_accusation(self, guard, repo, tmp_path):
        """ПЕРЕСМОТРЕНО ADR-1273 (прежнее имя — `..._keeps_the_strict_verdict`).

        **Обоснование правки теста (инв. #16 — не молча, а решением на протоколе).** Прежняя
        редакция утверждала: своего дерева в записи нет ⇒ «прежняя, более строгая находка».
        Строгость стояла не на том месте: находка ИМЕНУЕТ сессию («не доставила») и
        перечисляет ЧУЖИЕ деревья, то есть делает утверждение об АВТОРСТВЕ без единого
        наблюдения о нём. Замер 14.12: пять путей `cycle-34686` названы потерянной работой,
        а все они уехали коммитом `b02400e75`; среди перечисленных деревьев стояло
        МУТАЦИОННОЕ `/private/tmp/c1435mt` — к подъёму в `main` предлагался мутант.

        **Покрытие НЕ сужено, и это проверяется здесь же:** запись остаётся ВИДИМОЙ, причина
        НАЗВАНА, код возврата НЕ ОБНУЛЁН (1 → 2: «не измерено» громче, а не тише). Снято
        ровно одно — приписывание авторства и имена чужих деревьев.
        """
        _mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("чужая правка\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45250", ["scripts/kept.py"])])
        assert rep["findings"] == []
        rows = [u for u in rep["unmeasured"]
                if u.get("path") == "scripts/kept.py" and u.get("ownership_unmeasured")]
        assert len(rows) == 1, rep["unmeasured"]
        assert "относительным" in rows[0]["reason"]
        assert str(theirs) not in rows[0]["reason"]
        assert rep["exit_code"] == 2

    def test_main_tree_declaration_is_judged_by_the_main_tree(self, guard, repo, tmp_path):
        """Объявление из ГЛАВНОГО дерева — тоже названное дерево, а не «неизвестно»."""
        _mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("чужая правка\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45250", [repo / "scripts" / "kept.py"])])
        assert "ЧУЖИХ ДЕРЕВЬЯХ" in guard.render(rep)
        assert [f.get("foreign_only") for f in rep["findings"]] == [True]

    def test_stale_copy_everywhere_is_still_not_a_finding(self, guard, repo, tmp_path):
        """Обратный контроль к прежнему поведению (#230): содержимое ВСЕХ деревьев уже в
        истории origin ⇒ находки нет вовсе, и новый раздел её не воскрешает."""
        (repo / "scripts" / "kept.py").write_text("следующая версия\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "base ушла вперёд")
        _git(repo, "branch", "-f", "base", "HEAD")
        mine, _theirs = self._two_trees(repo, tmp_path)     # деревья уже на НОВОЙ базе
        (mine / "scripts" / "kept.py").write_text("base content\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45250", [mine / "scripts" / "kept.py"])])
        assert rep["findings"] == []
        assert rep["stale_copies"] and rep["exit_code"] == 0

    def test_declaring_tree_of_a_deleted_worktree_is_not_guessed(self, guard, repo, tmp_path):
        """Дерево сессии УДАЛЕНО ⇒ оно не выдумывается и НЕ подменяется соседним деревом, где
        лежит тот же путь: подстановка и была бы той самой чужой атрибуцией. Причина названа
        своим именем (различие «удалено» / «чужой репозиторий» — как в `resolve_rel`)."""
        mine, theirs = self._two_trees(repo, tmp_path)
        declared = mine / "scripts" / "kept.py"
        shutil.rmtree(mine)
        tree, why = guard.declaring_tree(str(declared), repo)
        assert tree is None
        assert not guard._same_tree(tree or "/", theirs)
        assert "больше нет" in why

    def test_declaration_through_a_symlink_still_names_the_tree(self, guard, repo, tmp_path):
        """`/tmp` на macOS — симлинк на `/private/tmp`, и объявления пишут ОБЕ формы: дерево
        обязано опознаваться через любую.

        ГРАНИЦА НАЗВАНА ЧЕСТНО: мутация «сравнивать деревья сырой строкой, без `realpath`»
        этот тест НЕ красит — `git rev-parse --show-toplevel` отдаёт канонический путь сам, а
        `list_checkouts` вдобавок вносит корень в той форме, в какой его передал вызывающий,
        так что обе формы обычно присутствуют разом. `_real` оставлен как страховка от смены
        этого поведения, и он НЕ доказан мутацией — это измерено, а не предположено."""
        mine, _theirs = self._two_trees(repo, tmp_path)
        link = tmp_path / "link_to_mine"
        link.symlink_to(mine)
        tree, why = guard.declaring_tree(str(link / "scripts" / "kept.py"), repo)
        assert why is None and guard._same_tree(tree, mine)


# ── 15. путь, который сам репозиторий не берёт (авария цикла #261) ───────────

class TestPathTheRepoRefusesToTake:
    """Шаг 0a звал «поднять» путь, доставить который НЕЛЬЗЯ по правилу самого репозитория.

    Живой замер 2026-08-16 (цикл #261, отчёт шага 0a из прод-дерева):

        [отсутствует] data/worktree_reap_log.jsonl
            на origin/main файла нет, но он ЛЕЖИТ в: /Users/…/SPA_Claude —
            это настоящая недоставленная работа, её надо поднять

    Файл пишет `reap_stale_worktrees` — обязательный по протоколу §3.4 уборщик рабочих
    деревьев, — а `data/**/*.jsonl` стоит в `.gitignore:48`. То есть находка рождается из
    НАШЕЙ ЖЕ штатной уборки, снять её нечем (кроме подлога — коммита игнорируемого файла),
    и каждый следующий цикл добавляет ещё одну такую строку навсегда. Ровно эту сверку
    сессия #230 уже делала руками, пофайлово («не доставляется by design: `.gitignore:116`»).

    Каждый тест ниже — положительный контроль на этой аварии либо обратный контроль к ней.
    """

    @staticmethod
    def _ignore_data(repo):
        """`.gitignore` в точности как в проде: `data/**/*.jsonl` (строка 48 живого файла).

        Файл КОММИТИТСЯ — как в проде, где `.gitignore` лежит в git с первого дня. Раньше
        фикстура оставляла его untracked, и это было незаметно: сторож смотрел только на
        объявленные пути, а `.gitignore` никто не объявляет. С разделом «расхождение, которого
        никто не объявлял» (#335) незакоммиченный `.gitignore` стал ВЕРНОЙ находкой — файл
        лежит в дереве, на базе его нет, репозиторий его байтов не помнит. Правится ФИКСТУРА,
        приведённая к проду; ни одно утверждение теста не тронуто (инв. #16, обоснование
        продублировано в `docs/journal/2026-W34.md`)."""
        (repo / ".gitignore").write_text("data/**/*.jsonl\n", encoding="utf-8")
        (repo / "data").mkdir(exist_ok=True)
        _git(repo, "add", ".gitignore")
        _git(repo, "commit", "-qm", ".gitignore как в проде — в git, а не в дереве")
        _git(repo, "branch", "-f", "base", "HEAD")

    def test_ignored_path_is_not_called_undelivered_work(self, guard, repo):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: точная форма аварии — «надо поднять» об игнорируемом пути."""
        self._ignore_data(repo)
        (repo / "data" / "worktree_reap_log.jsonl").write_text("{}\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle-257", [repo / "data" / "worktree_reap_log.jsonl"],
                                    pid=22392,
                                    summary="цикл #257 ЗАКРЫТ, дерево снято с квитанцией")])
        assert rep["findings"] == []
        assert rep.get("nowhere", []) == []
        assert [f["path"] for f in rep["by_design"]] == ["data/worktree_reap_log.jsonl"]
        assert rep["by_design"][0]["state"] == guard.BY_DESIGN
        assert rep["exit_code"] == 0

    def test_verdict_names_the_rule_not_just_the_verdict(self, guard, repo):
        """Правило ЦИТИРУЕТСЯ (файл:строка:шаблон): если оно неверно — менять надо правило,
        а не отчёт. Вердикт без правила был бы просто ещё одним «поверь мне»."""
        self._ignore_data(repo)
        (repo / "data" / "worktree_reap_log.jsonl").write_text("{}\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle-257",
                                    [repo / "data" / "worktree_reap_log.jsonl"], pid=22392)])
        detail = rep["by_design"][0]["detail"]
        assert ".gitignore:1:data/**/*.jsonl" in detail
        assert "не потерянная работа" in detail

    def test_it_is_printed_not_swallowed(self, guard, repo):
        """Находка не исчезает в тишину: свой раздел, свой путь, своё правило в тексте.
        И отчёт не утверждает «всё доставлено» — потому что не всё, просто поднимать нечего."""
        self._ignore_data(repo)
        (repo / "data" / "worktree_reap_log.jsonl").write_text("{}\n", encoding="utf-8")
        text = guard.render(report(guard, repo,
                                   [durable_entry("cycle-257",
                                                  [repo / "data" / "worktree_reap_log.jsonl"],
                                                  pid=22392)]))
        assert "ПО ПРАВИЛУ РЕПОЗИТОРИЯ" in text
        assert "data/worktree_reap_log.jsonl" in text
        assert ".gitignore:1:data/**/*.jsonl" in text
        assert "✅ измерено полностью, всё доставлено" not in text
        assert "потерянной работы нет" in text

    def test_ordinary_lost_work_is_still_a_finding(self, guard, repo):
        """ОБРАТНЫЙ КОНТРОЛЬ: обычный неигнорируемый путь в дереве — по-прежнему «поднять».
        Им доказывается, что правка не купила тишину вообще для всех ABSENT-путей."""
        self._ignore_data(repo)
        (repo / "scripts" / "brand_new.py").write_text("работа\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [repo / "scripts" / "brand_new.py"])])
        assert rep.get("by_design", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert "поднять" in rep["findings"][0]["detail"]
        assert rep["exit_code"] == 1

    def test_delivered_file_matching_the_pattern_is_not_excused(self, guard, repo):
        """ОБРАТНЫЙ КОНТРОЛЬ. `data/audit_trail.jsonl` в живом репо подходит под ТОТ ЖЕ шаблон
        `data/**/*.jsonl`, но однажды доставлен и потому отслеживается: его правка обязана
        остаться находкой.

        ГРАНИЦА НАЗВАНА ЧЕСТНО (измерено мутацией, а не предположено): этот тест НЕ доказывает
        чувствительность к индексу git — путь, который есть на базе, до ветки `by_design` не
        доходит вовсе, он `DIFFERS`. Мутация «спрашивать check-ignore с `--no-index`» его не
        красит. То, что прощение сужает именно ИНДЕКС, доказывает следующий тест."""
        self._ignore_data(repo)
        tracked = repo / "data" / "audit_trail.jsonl"
        tracked.write_text("на базе\n", encoding="utf-8")
        _git(repo, "add", "-f", "data/audit_trail.jsonl", ".gitignore")
        _git(repo, "commit", "-qm", "audit_trail отслеживается вопреки шаблону")
        _git(repo, "branch", "-f", "base", "HEAD")
        tracked.write_text("правка сессии\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid31439", [tracked])])
        assert rep.get("by_design", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["exit_code"] == 1

    def test_path_already_in_the_index_is_not_excused(self, guard, repo):
        """ОБРАТНЫЙ КОНТРОЛЬ, ключевой — тот, что и меряет индекс. Путь под шаблоном, на базе
        его НЕТ (значит ветка `by_design` достижима), но сессия уже внесла его в git силой
        (`add -f`, save-point-коммит). Тогда «репозиторий его не берёт» — неправда: взял, и
        недоставка настоящая. `git check-ignore` отвечает rc=1 для путей в индексе, поэтому
        вердикт не выносится; мутация `--no-index` красит ровно этот тест."""
        self._ignore_data(repo)
        forced = repo / "data" / "forced.jsonl"
        forced.write_text("внесён в индекс силой\n", encoding="utf-8")
        _git(repo, "add", "-f", "data/forced.jsonl")
        _git(repo, "commit", "-qm", "save-point вне base")     # base остаётся позади
        rep = report(guard, repo, [durable_entry("pid31439", [forced], pid=31439)])
        assert rep.get("by_design", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert "поднять" in rep["findings"][0]["detail"]
        assert rep["exit_code"] == 1

    def _lived_on_base_then_ignored(self, repo, body):
        """Путь жил на базе, удалён там, `.gitignore` дописан ПОСЛЕ, файл лежит в дереве."""
        (repo / "data").mkdir(exist_ok=True)
        (repo / "data" / "history.jsonl").write_text("жил на базе\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "add history.jsonl")
        _git(repo, "branch", "-f", "base", "HEAD")
        _git(repo, "rm", "-q", "data/history.jsonl")
        _git(repo, "commit", "-qm", "rm history.jsonl")
        _git(repo, "branch", "-f", "base", "HEAD")
        self._ignore_data(repo)                       # правило появилось ПОСЛЕ
        (repo / "data" / "history.jsonl").write_text(body, encoding="utf-8")

    def test_path_that_lived_on_base_is_not_excused_by_a_later_ignore_rule(self, guard, repo):
        """ОБРАТНЫЙ КОНТРОЛЬ: путь БЫЛ на базе и удалён там, а `.gitignore` дописан позже.
        Порядок веток защищает именно это: строкой в `.gitignore` нельзя задним числом
        стереть вердикт о файле, который на базе БЫЛ.

        ИНВ. #16 — ожидаемый раздел изменён НАМЕРЕННО (цикл #298). Вход не изменился ни на
        байт, и утверждение, ради которого тест написан, стоит ПЕРВЫМ и не ослаблено:
        `by_design` пуст, то есть поздним правилом `.gitignore` путь не оправдан. Изменилось
        второе: содержимое в дереве здесь побайтно равно тому, что лежало на базе до удаления
        (`"жил на базе\\n"`), — терять нечего, и с #298 это отдельный вердикт «удалено на
        origin». Свойство «настоящая находка не гасится поздним `.gitignore`» не потеряно,
        а вынесено в соседний тест с НОВЫМ содержимым, где терять есть что."""
        self._lived_on_base_then_ignored(repo, "жил на базе\n")
        rep = report(guard, repo, [entry("pid31439", [repo / "data" / "history.jsonl"])])
        assert rep.get("by_design", []) == []
        assert rep["findings"] == []
        assert [f["path"] for f in rep["deleted_on_origin"]] == ["data/history.jsonl"]
        assert "истории" in rep["deleted_on_origin"][0]["detail"]

    def test_new_bytes_under_a_deleted_ignored_path_are_still_a_finding(self, guard, repo):
        """Та же расстановка, но в дереве НОВОЕ содержимое: ни поздний `.gitignore`, ни
        удаление на базе не гасят находку — истории этих байтов не помнит никто (цикл #298,
        положительный контроль к правке о вердикте `deleted_on_origin`)."""
        self._lived_on_base_then_ignored(repo, "НОВАЯ работа сессии\n")
        rep = report(guard, repo, [entry("pid31439", [repo / "data" / "history.jsonl"])])
        assert rep.get("by_design", []) == []
        assert rep.get("deleted_on_origin", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert rep["exit_code"] == 1

    def test_unmeasurable_ignore_status_keeps_the_finding(self, guard, repo):
        """fail-CLOSED: `git check-ignore` не отработал ⇒ вердикт НЕ выносится, находка
        остаётся, причина дописывается вслух. Молчание при неизмеримости — это тот самый
        fail-OPEN внутри fail-CLOSED-сторожа, который чинили в #226."""
        self._ignore_data(repo)
        (repo / "data" / "worktree_reap_log.jsonl").write_text("{}\n", encoding="utf-8")
        real = guard._git

        def spy(cwd, *args):
            if args[:1] == ("check-ignore",):
                return 128, "", "fatal: boom"
            return real(cwd, *args)

        rep = report_with_git(guard, repo,
                              [entry("pid31439", [repo / "data" / "worktree_reap_log.jsonl"])],
                              spy)
        assert rep.get("by_design", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert "НЕ ИЗМЕРЕНО" in rep["findings"][0]["detail"]
        assert rep["exit_code"] == 1

    def test_same_path_from_many_cycles_is_one_line(self, guard, repo):
        """Квитанцию уборки объявляет КАЖДЫЙ цикл (в живом замере — #257 и #260 разом):
        строка одна, объявившие перечислены. Иначе раздел растёт ровно так же, как рос
        раздел находок, и глаз снова учится его пролистывать."""
        self._ignore_data(repo)
        (repo / "data" / "worktree_reap_log.jsonl").write_text("{}\n", encoding="utf-8")
        path = repo / "data" / "worktree_reap_log.jsonl"
        rep = report(guard, repo, [durable_entry("cycle-257", [path], pid=22392),
                                   durable_entry("cycle-15316", [path], pid=15316)])
        assert len(rep["by_design"]) == 1
        assert rep["by_design"][0]["also_declared_by"] == ["cycle-15316"]

    def test_orphan_inside_the_grace_window_is_excused_too(self, guard, repo):
        """В живом замере тот же путь стоял и в разделе «🕳 осиротело, окно не истекло»
        (цикл #260, объявленный процесс завершился). Правило репозитория не зависит от
        того, сколько времени прошло, — вердикт обязан быть одним и тем же."""
        self._ignore_data(repo)
        (repo / "data" / "worktree_reap_log.jsonl").write_text("{}\n", encoding="utf-8")
        rep = report(guard, repo,
                     [durable_entry("cycle-15316", [repo / "data" / "worktree_reap_log.jsonl"],
                                    pid=15316, ts="2026-01-20T11:00:00Z")],
                     ps=fake_ps({}))
        assert rep["findings"] == []
        assert [f["path"] for f in rep["by_design"]] == ["data/worktree_reap_log.jsonl"]
        assert rep["exit_code"] == 0


# ── 16. работу уже подняла ДРУГАЯ сессия (авария цикла #263) ─────────────────

class TestWorkAlreadyRaisedByAnotherSession:
    """Шаг 0a звал «поднять» работу, которую другая сессия уже подняла и доставила.

    Живой замер 2026-08-16 (цикл #263, база `origin/main` 0614d1cbb): из ПЯТИ находок
    «НЕ ДОСТАВЛЕНО» четыре — пути цикла #258:

        [отличается] nimbalyst-local/tracker/inbox-u-outcomes-jsonl-sprashivayut-vozrast-fa.md
            сессия cycle-258: долгоживущий процесс сессии pid73796 завершился
            есть на origin/main, но содержимого из /private/tmp/spa_c258 НЕТ в истории

    Работа при этом ДОСТАВЛЕНА: её поднял цикл #259 коммитом `de281d8a4` (в теле дословно
    «ПОДЪЁМ работы цикла #258»). Сторож прав по своему контракту — содержимого дерева #258
    в истории origin нет и не будет, потому что подъёмщик перемерил работу и уехала ЕГО
    версия, — и ложен по вопросу, который читает оркестратор: «есть ли потерянная работа?».

    Снять находку нечем, кроме подлога: она повторялась бы каждый цикл до конца жизни
    журнала (тот же класс, что #224 / #239 / #252). При этом прямой ответ лежал в тех же
    данных, машинно: запись #258 называет полем `card:` карточку, а карточка НА БАЗЕ стоит
    в статусе `done`.

    Каждый тест ниже — либо положительный контроль на этой аварии, либо обратный контроль
    к одному из ЧЕТЫРЁХ сужений (есть `card:` · терминальна на базе · закрыта не раньше
    объявления · путь есть на базе).
    """

    CARD = "inbox-u-outcomes-jsonl-sprashivayut-vozrast-fa"

    @classmethod
    def _card_on_base(cls, repo, status="done", name=None):
        """Карточка объявления в трекере НА БАЗЕ, в заданном статусе."""
        name = name or cls.CARD
        d = repo / "nimbalyst-local" / "tracker"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.md").write_text(
            "---\ntrackerStatus:\n  type: inbox\n"
            f"title: карточка объявления\nstatus: {status}\n---\n\nтело\n",
            encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", f"карточка {name}: {status}")
        _git(repo, "branch", "-f", "base", "HEAD")

    @staticmethod
    def _stale_copy(repo, rel="scripts/kept.py"):
        """Путь ЕСТЬ на базе, а в рабочем дереве лежит промежуточная копия (DIFFERS).

        Содержимое обязано отличаться от базы при КАЖДОМ вызове: `_card_on_base` коммитит
        дерево целиком (`git add -A`), и повторная запись того же текста дала бы `DELIVERED`
        вместо `DIFFERS` — тест молча проверял бы не то. Поймано своим падением."""
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        prev = p.read_text(encoding="utf-8") if p.exists() else ""
        p.write_text(prev + "промежуточная копия умершей сессии\n", encoding="utf-8")
        return p

    @classmethod
    def _entry(cls, files, card=CARD, ts="2026-01-15T12:00:00Z", session="cycle-258"):
        e = durable_entry(session, files, pid=73796, ts=ts,
                          summary="цикл #258: у outcomes.jsonl спрашивают ВОЗРАСТ ФАЙЛА")
        if card is not None:
            e["card"], e["card_state"] = card, "claim"
        return e

    # ── положительные контроли: точная форма аварии ──────────────────────────

    def test_path_whose_card_is_closed_on_base_is_not_called_lost_work(self, guard, repo):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: точная форма аварии — «поднять» о работе, которую подняли.

        На неисправленном стороже это находка `DIFFERS` с кодом 1."""
        self._card_on_base(repo)
        stale = self._stale_copy(repo)
        rep = report(guard, repo, [self._entry([stale])])
        assert rep["findings"] == []
        assert [f["path"] for f in rep["card_closed"]] == ["scripts/kept.py"]
        assert rep["card_closed"][0]["state"] == guard.CARD_CLOSED
        assert rep["exit_code"] == 0

    def test_verdict_names_the_card_its_status_and_that_there_is_nothing_to_raise(self, guard, repo):
        """Вердикт НАЗЫВАЕТ карточку и её статус: если карточка закрыта неверно, менять надо
        статус карточки, а не отчёт. Вердикт без основания был бы ещё одним «поверь мне»."""
        self._card_on_base(repo)
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)])])
        detail = rep["card_closed"][0]["detail"]
        assert self.CARD in detail
        assert "`done`" in detail
        assert "ПОДНИМАТЬ НЕЧЕГО" in detail
        assert rep["card_closed"][0]["card"] == self.CARD

    def test_it_is_printed_not_swallowed(self, guard, repo):
        """Находка не исчезает в тишину: свой раздел, свой путь, своя карточка в тексте.
        И отчёт НЕ утверждает «всё доставлено» — потому что не всё, просто поднимать нечего."""
        self._card_on_base(repo)
        text = guard.render(report(guard, repo, [self._entry([self._stale_copy(repo)])]))
        assert "КАРТОЧКА ОБЪЯВЛЕНИЯ ЗАКРЫТА" in text
        assert "scripts/kept.py" in text
        assert self.CARD in text
        assert "✅ измерено полностью, всё доставлено" not in text
        assert "потерянной работы нет" in text

    def test_orphan_inside_the_grace_window_is_excused_too(self, guard, repo):
        """Закрытость карточки не зависит от того, сколько прошло времени: в живом замере
        тот же класс стоял бы и в разделе «🕳 осиротело, окно не истекло»."""
        self._card_on_base(repo)
        rep = report(guard, repo,
                     [self._entry([self._stale_copy(repo)], ts="2026-01-20T11:00:00Z")],
                     ps=fake_ps({}))
        assert rep["findings"] == []
        assert [f["path"] for f in rep["card_closed"]] == ["scripts/kept.py"]
        assert rep["exit_code"] == 0

    def test_same_path_from_many_cycles_is_one_line(self, guard, repo):
        """`docs/STATE.md` и журнал объявляют десятки сессий — строка одна, объявившие
        перечислены. Иначе новый раздел растёт ровно так же, как рос раздел находок,
        и глаз снова учится его пролистывать."""
        self._card_on_base(repo)
        stale = self._stale_copy(repo)
        rep = report(guard, repo, [self._entry([stale]),
                                   self._entry([stale], session="cycle-15316")])
        assert len(rep["card_closed"]) == 1
        assert rep["card_closed"][0]["also_declared_by"] == ["cycle-15316"]

    # ── обратные контроли: по одному на каждое сужение ───────────────────────

    def test_announcement_without_a_card_is_untouched(self, guard, repo):
        """СУЖЕНИЕ 1. Запись без поля `card:` не трогается вовсе — ветка недостижима.
        Большинство R&D-объявлений карточки не называют, и молчать о них нечем."""
        self._card_on_base(repo)
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)], card=None)])
        assert rep.get("card_closed", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["exit_code"] == 1

    def test_card_in_nonterminal_status_keeps_the_finding(self, guard, repo):
        """СУЖЕНИЕ 2. Карточка на базе есть, но открыта — работа НЕ доведена, находка стоит.
        Это главный обратный контроль: без него правка гасила бы любую работу под карточкой."""
        self._card_on_base(repo, status="in-progress")
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)])])
        assert rep.get("card_closed", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["exit_code"] == 1

    def test_card_closed_only_in_a_worktree_keeps_the_finding(self, guard, repo):
        """СУЖЕНИЕ 2, вторая половина: закрытость меряется У БАЗЫ. Карточка, закрытая только
        в чьём-то рабочем дереве, ничего не доказывает — её саму ещё надо доставить, и ровно
        этим занят весь сторож. Иначе умершая сессия сама себе выписывала бы индульгенцию:
        закрыть карточку в своём `/tmp`-дереве и не доставить ни её, ни работу.

        ФОРМА ВЫБРАНА МУТАЦИЕЙ, А НЕ РАССУЖДЕНИЕМ. Первая версия клала карточку ТОЛЬКО в
        дерево — и мутация «читать статус из рабочего дерева» её не покрасила: прощение всё
        равно не выдавалось, но по другой причине (времени попадания на базу у некоммиченной
        карточки нет). То есть источник статуса тест не мерил вовсе. Здесь карточка НА БАЗЕ
        открыта, а в дереве закрыта: время у базы есть, и исход решает ровно источник."""
        self._card_on_base(repo, status="in-progress")
        (repo / "nimbalyst-local" / "tracker" / f"{self.CARD}.md").write_text(
            "---\ntrackerStatus:\n  type: inbox\nstatus: done\n---\n",  # НЕ коммитится
            encoding="utf-8")
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)])])
        assert rep.get("card_closed", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["unmeasured"] == []
        assert rep["exit_code"] == 1

    def test_card_closed_before_the_announcement_keeps_the_finding(self, guard, repo):
        """СУЖЕНИЕ 3. Протокол §6.4 обязывает дописывать в ЧУЖИЕ карточки, в том числе давно
        закрытые. Работа, объявленная ПОСЛЕ закрытия, закрытием не объясняется — наоборот,
        это кандидат в потерянную. Без этого сужения любая закрытая карточка становилась бы
        вечной индульгенцией на всё, что под ней когда-либо объявят."""
        self._card_on_base(repo)                     # закрыта «сейчас» (время коммита)
        rep = report(guard, repo,
                     [self._entry([self._stale_copy(repo)], ts="2036-01-15T12:00:00Z")],
                     now=datetime(2036, 1, 20, 12, tzinfo=timezone.utc))
        assert rep.get("card_closed", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["exit_code"] == 1

    def test_absent_path_is_not_excused_by_a_closed_card(self, guard, repo):
        """СУЖЕНИЕ 4. Файла на базе НЕТ вовсе — закрытая карточка этого не оправдывает:
        именно так выглядит работа, поднятая ЧАСТИЧНО (подъёмщик взял не все файлы и закрыл
        карточку). Мутация «применять прощение и к ABSENT» красит ровно этот тест."""
        self._card_on_base(repo)
        never = repo / "scripts" / "brand_new.py"
        never.write_text("работа, которой на базе нет\n", encoding="utf-8")
        rep = report(guard, repo, [self._entry([never])])
        assert rep.get("card_closed", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.ABSENT]
        assert "поднять" in rep["findings"][0]["detail"]
        assert rep["exit_code"] == 1

    def test_unmeasurable_card_state_keeps_the_finding(self, guard, repo):
        """fail-CLOSED: время попадания карточки на базу не измерилось ⇒ прощение НЕ выносится,
        находка остаётся, причина дописывается вслух. Молчание при неизмеримости — тот самый
        fail-OPEN внутри fail-CLOSED-сторожа, который чинили в #226."""
        self._card_on_base(repo)
        real = guard._git

        def spy(cwd, *args):
            if args[:2] == ("log", "-1"):
                return 128, "", "fatal: boom"
            return real(cwd, *args)

        rep = report_with_git(guard, repo, [self._entry([self._stale_copy(repo)])], spy)
        assert rep.get("card_closed", []) == []
        assert [f["state"] for f in rep["findings"]] == [guard.DIFFERS]
        assert rep["exit_code"] == 1

    def test_real_lost_work_next_to_it_still_holds_exit_code_1(self, guard, repo):
        """Зелени правка не покупает: рядом с прощённым путём настоящая находка держит код 1.
        Живой замер #263 устроен именно так — 5 находок стали 1, а код возврата не сдвинулся."""
        self._card_on_base(repo)
        lost = repo / "scripts" / "brand_new.py"
        lost.write_text("настоящая потерянная работа\n", encoding="utf-8")
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)]),
                                   self._entry([lost], card=None, session="cycle-15316")])
        assert rep["exit_code"] == 1
        assert [f["path"] for f in rep["findings"]] == ["scripts/brand_new.py"]
        assert [f["path"] for f in rep.get("card_closed", [])] == ["scripts/kept.py"]

    def test_every_refusal_names_its_reason_out_loud(self, guard, repo):
        """Все ЧЕТЫРЕ отказа прощать говорят ПОЧЕМУ — иначе следующий цикл снова разбирает
        руками ровно то, что инструмент уже измерил (тот же дефект, что чинит вся правка).

        Обратные контроли выше нарочно проверяют только ПОВЕДЕНИЕ и потому зелены и на
        неисправленном стороже; формулировки собраны здесь одним тестом, чтобы «зелёное»
        нигде не означало «текст совпал»."""
        # Порядок важен: `_card_on_base` коммитит дерево целиком (`git add -A`), поэтому
        # промежуточная копия создаётся ПОСЛЕ него — иначе она уедет на базу и перестанет
        # быть `DIFFERS`. Поймано собственным падением, а не рассуждением.
        self._card_on_base(repo, status="in-progress")
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)])])
        assert "не терминальный" in rep["findings"][0]["detail"]

        self._card_on_base(repo, name="own-postoronnyaya-kartochka")
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)],
                                               card="own-net-eyo-na-baze")])
        assert "на base нет" in rep["findings"][0]["detail"]

        self._card_on_base(repo)
        rep = report(guard, repo, [self._entry([self._stale_copy(repo)],
                                               ts="2036-01-15T12:00:00Z")],
                     now=datetime(2036, 1, 20, 12, tzinfo=timezone.utc))
        assert "РАНЬШЕ объявления" in rep["findings"][0]["detail"]

        self._card_on_base(repo)
        stale = self._stale_copy(repo)
        real = guard._git

        def spy(cwd, *args):
            return (128, "", "fatal: boom") if args[:2] == ("log", "-1") else real(cwd, *args)

        rep = report_with_git(guard, repo, [self._entry([stale])], spy)
        assert "НЕ ИЗМЕРЕНО" in rep["findings"][0]["detail"]


# ── 16. личность сессии лежит СОСЕДНЕЙ записью того же журнала ────────────────

class TestIdentityBorrowedFromTheJournal:
    """Замер 16.08, догфуд цикла #265 (карточка `inbox-shag-0a-ne-sprashivaet-zhurnal-o-lichnos`).

    Шаг 0a мерил КАЖДУЮ запись в одиночку: нет своей пары (`session_pid`,
    `session_pid_start`) ⇒ разбор ЯРЛЫКА (`_PID_RE`, форма `pid<N>`) ⇒ ярлык
    `cycle-264-pid80387` под неё не подходит ⇒ `UNKNOWN` ⇒ вся запись уходит в «НЕ ИЗМЕРЕНО»,
    и объявленные ею файлы не разбираются ВОВСЕ: ни квитанция снятого дерева, ни закрытая на
    базе карточка до них уже не доезжают.

    Записи без якоря пишет НАША СОБСТВЕННАЯ автоматика: `check_card_claim.py claim`
    объявляет захват из однократной CLI-команды, и якорь у неё есть только когда назван
    `SPA_SESSION_PID`. Живой замер: 3 строки «не измерено» из 20 записей — все три вида
    `[check_card_claim] захват карточки`; по всему журналу (908 записей) таких 12.

    Личность при этом БЫЛА — соседней записью ТОГО ЖЕ ярлыка, в журнале, который инструмент
    уже прочитал. Ровно этот вопрос давно задаёт шаг 0b (`durable_by_session`, карточка
    `agent-frontmatter-claim-locks-card-forever`); здесь тот же класс с другого входа —
    необратимое «не измерено» над познаваемым фактом.

    Обратные контроли ниже держат fail-CLOSED: заимствование узкое (однозначный якорь +
    процесс старше записи), и любое несработавшее сужение оставляет `UNKNOWN` как было.
    """

    _CLAIM = "[check_card_claim] захват карточки inbox-x"

    def _pair(self, repo, pid, *, label="cycle-264-pid80387", start=_LSTART_OLD,
              claim_ts="2026-01-15T12:00:00Z", anchor_ts="2026-01-15T12:00:08Z"):
        """Живая форма: запись захвата БЕЗ якоря + объявление владения С якорем, один ярлык.

        Объявленные пути намеренно ОБЫЧНЫЕ, не карточки трекера: сверка карточек — второй,
        независимый вопрос того же отчёта, и её строки заглушили бы измеряемое здесь."""
        claimed = repo / "scripts" / "c265_claimed.py"
        claimed.write_text("путь из записи захвата\n", encoding="utf-8")
        work = repo / "scripts" / "c265_work.py"
        work.write_text("работа цикла\n", encoding="utf-8")
        return [entry(label, [claimed], ts=claim_ts, summary=self._CLAIM),
                durable_entry(label, [work], pid, start=start, ts=anchor_ts)]

    # ── положительные контроли: авария 16.08 ──

    def test_claim_record_without_anchor_is_no_longer_unmeasured(self, guard, repo):
        """Ядро аварии: запись захвата уходила в «не измерено» при живом ответе рядом."""
        entries = self._pair(repo, 80373)
        rep = report(guard, repo, entries, ps=fake_ps({}))     # процесса нет ⇒ сессия мертва
        assert [u["session"] for u in rep["unmeasured"]] == []
        assert rep["sessions_checked"] == 2                    # разобраны ОБЕ записи, не одна

    def test_files_of_the_borrowed_record_are_examined_at_all(self, guard, repo):
        """Цена «не измерено» — не строка отчёта, а НЕразобранные файлы записи."""
        entries = self._pair(repo, 80373)
        rep = report(guard, repo, entries, ps=fake_ps({}))
        paths = sorted(f["path"] for f in rep["findings"])
        assert paths == ["scripts/c265_claimed.py", "scripts/c265_work.py"]

    def test_borrowed_identity_is_named_out_loud(self, guard, repo):
        """Отчёт не вправе утверждать про запись то, чего в ней не написано."""
        entries = self._pair(repo, 80373)
        rep = report(guard, repo, entries, ps=fake_ps({}))
        why = [f["session_state"] for f in rep["findings"]
               if f["path"].endswith("c265_claimed.py")][0]
        assert "личность взята из журнала по ярлыку 'cycle-264-pid80387'" in why
        assert "pid80373" in why and "в самой записи её нет" in why

    def test_live_borrowed_process_makes_the_record_active(self, guard, repo):
        """Живой якорь блокирует СИЛЬНЕЕ прежнего: раньше живой держатель был «не измерен»."""
        entries = self._pair(repo, 80373)
        rep = report(guard, repo, entries, ps=fake_ps({80373: (0, _LSTART_OLD + "\n")}))
        assert rep["sessions_active"] == 2
        assert rep["findings"] == [] and rep["unmeasured"] == []
        assert rep["exit_code"] == 0

    # ── обратные контроли: сужения, без которых это было бы fail-OPEN ──

    def test_ambiguous_label_is_not_borrowed(self, guard, repo):
        """Два разных якоря под одним ярлыком (перезапуск цикла) ⇒ угадывать нельзя.

        ПРЕДМЕТ теста не изменился: неоднозначный ярлык обязан оставить запись НЕИЗМЕРЕННОЙ.
        Изменена ФОРМУЛИРОВКА отказа, и намеренно (инв. #16, обоснование — журнал W34, цикл
        #327). Раньше отказ был побочным: разбор ярлыка знал только точную форму `pid<N>`,
        поэтому составной ярлык давал «не содержит pid» — утверждение, которое просто НЕВЕРНО
        (`cycle-264-pid80387` pid содержит). С #327 запасной критерий умеет читать pid из
        ярлыка, и отказ здесь стал ПРЯМЫМ: журнал знает под этим ярлыком несколько разных
        якорей ⇒ ярлык как носитель личности опровергнут ⇒ `ps` о постороннем pid не
        спрашиваем (живой посторонний дал бы ложный ACTIVE — fail-OPEN).

        Проверка при этом УСИЛЕНА: раньше сходилась любая причина отказа, теперь названа
        именно та, ради которой сужение существует."""
        entries = self._pair(repo, 80373)
        entries.append(durable_entry("cycle-264-pid80387", [], 99999,
                                     ts="2026-01-15T12:00:09Z"))
        rep = report(guard, repo, entries, ps=fake_ps({}))
        assert rep["unmeasured"], "неоднозначный ярлык обязан остаться НЕИЗМЕРЕННЫМ"
        assert any("НЕСКОЛЬКО РАЗНЫХ долгоживущих процессов" in u["reason"]
                   for u in rep["unmeasured"])
        assert all("личность взята из журнала" not in u["reason"]
                   for u in rep["unmeasured"]), "заимствования быть не должно"
        assert rep["sessions_active"] == 0

    def test_anchor_started_after_the_record_is_not_borrowed(self, guard, repo):
        """Процесс, родившийся ПОСЛЕ объявления, написать его не мог — иначе ложный ACTIVE.

        ПРЕДМЕТ теста — «заимствования не было», и он проверяется здесь ПРЯМО (а не по
        побочному признаку «запись осталась неизмеренной»). Изменено намеренно (инв. #16,
        обоснование — журнал W34, цикл #327): здесь ярлык журналом НЕ опровергнут (якорь под
        ним один), поэтому с #327 запись меряется запасным критерием — pid'ом, который назван
        самим ярлыком (`pid80387`, мёртв у `fake_ps`) ⇒ `not_confirmed`, а не «не измерено».
        Это НЕ ослабление: живой якорь `pid80373` по-прежнему не достаётся записи захвата
        (иначе был бы ложный ACTIVE), и именно это утверждение теперь проверяется явно."""
        entries = self._pair(repo, 80373, start=_LSTART_NEW)
        rep = report(guard, repo, entries, ps=fake_ps({80373: (0, _LSTART_NEW + "\n")}))
        claim = [f for f in rep["findings"] if f["path"].endswith("c265_claimed.py")]
        assert claim, "запись захвата обязана быть разобрана, а не пропущена"
        why = claim[0]["session_state"]
        assert "личность взята из журнала" not in why, "заимствования быть не должно"
        assert "pid80387" in why and "назван ярлыком сессии" in why
        assert "pid80373" not in why
        # Активна ровно ОДНА запись — та, у которой якорь СВОЙ. Заимствования не было:
        # иначе живой pid80373 сделал бы активной и запись захвата (ложный ACTIVE).
        assert rep["sessions_active"] == 1

    def test_label_without_any_anchor_stays_unmeasured(self, guard, repo):
        """Осадок назван, а не спрятан: ярлык `cycle-263` не несёт якоря НИГДЕ (замер 16.08)."""
        lone = repo / "scripts" / "c263_claimed.py"
        lone.write_text("захват без личности нигде\n", encoding="utf-8")
        rep = report(guard, repo, [entry("cycle-263", [lone], summary=self._CLAIM)],
                     ps=fake_ps({}))
        assert [u["session"] for u in rep["unmeasured"]] == ["cycle-263"]
        assert rep["exit_code"] == 2                           # fail-CLOSED не ослаблен

    def test_record_with_its_own_anchor_is_never_overwritten(self, guard, repo):
        """Своя личность главнее: заимствование — только там, где своей НЕТ."""
        work = repo / "scripts" / "own.py"
        work.write_text("своя работа\n", encoding="utf-8")
        own = durable_entry("cycle-1", [work], 111)
        rep = report(guard, repo, [own, durable_entry("cycle-1", [], 222)], ps=fake_ps({}))
        assert all("личность взята из журнала" not in f["session_state"]
                   for f in rep["findings"])

    # ── единицы измерения ──

    def test_durable_by_session_drops_ambiguous_labels(self, guard):
        one = {"session": "a", "session_pid": 5, "session_pid_start": "S"}
        two = {"session": "a", "session_pid": 6, "session_pid_start": "S"}
        assert guard.durable_by_session([one]) == {"a": {"session_pid": 5,
                                                         "session_pid_start": "S"}}
        assert guard.durable_by_session([one, two]) == {}
        assert guard.durable_by_session([{"session": "b"}]) == {}
        assert guard.durable_by_session([]) == {}

    def test_borrow_does_not_mutate_the_original_record(self, guard):
        """Запись журнала — общий вход отчёта; правка на месте протекла бы в чужие разделы."""
        anchors = {"a": {"session_pid": 7, "session_pid_start": _LSTART_OLD}}
        raw = {"ts": "2026-01-15T12:00:00Z", "session": "a"}
        borrowed, note = guard.borrow_durable(raw, anchors)
        assert raw == {"ts": "2026-01-15T12:00:00Z", "session": "a"}
        assert borrowed["session_pid"] == 7 and note
        assert guard.borrow_durable(raw, {}) == (raw, "")

    def test_anchor_of_requires_both_fields_and_a_real_pid(self, guard):
        assert guard.anchor_of({"session_pid": 7, "session_pid_start": "S"}) == (7, "S")
        assert guard.anchor_of({"session_pid": "7", "session_pid_start": "S"}) == (7, "S")
        assert guard.anchor_of({"session_pid": 7}) is None
        assert guard.anchor_of({"session_pid": 7, "session_pid_start": "  "}) is None
        assert guard.anchor_of({"session_pid": True, "session_pid_start": "S"}) is None
        assert guard.anchor_of({"session_pid": 1, "session_pid_start": "S"}) is None
        assert guard.anchor_of("не запись") is None


# ── 22. относительный путь в объявлении: каталог объявления называет дерево ──
#
# Авария, воспроизводимая дословно (цикл #363, 24.08). Сессия `rnd-75-rearm` объявила
# `scripts/edge_rearm_rule.py`, `spa_core/tests/test_edge_rearm_rule.py` и
# `docs/DYNAMIC_LEVERAGE_GUARDIAN.md` ОТНОСИТЕЛЬНЫМИ путями. `--files` документирован как
# «absolute paths», но ничем это не проверяется. Шаг 0a напечатал по последнему из них:
#
#   «есть на origin/main, но содержимого из … НЕТ в истории origin/main для этого файла;
#    своё дерево сессии не определено — путь объявлен относительным — рабочее дерево в
#    записи не названо»
#
# То есть разбор «чьё это расхождение» (класс #252 выше) для такой записи выключен НАВСЕГДА,
# и запись обречена висеть обвинением, даже когда своё дерево совпадает с базой байт-в-байт.
# `docs/DYNAMIC_LEVERAGE_GUARDIAN.md` — ровно тот файл, на котором класс #252 и был измерен.
#
# Чинится тем же принципом, что и всё остальное здесь: дерево называет САМА запись
# (`cwd`, пишет `log_session_change.py`), а не догадка читателя. Каждый тест ниже — контроль
# в обе стороны: без `cwd` поведение обязано остаться прежним (fail-CLOSED).

class TestRelativePathNamesItsTreeByAnnounceCwd:
    def _two_trees(self, repo, tmp_path):
        mine = tmp_path / "spa_rnd75"
        theirs = tmp_path / "spa_c249"
        _git(repo, "worktree", "add", "-q", "--detach", str(mine), "base")
        _git(repo, "worktree", "add", "-q", "--detach", str(theirs), "base")
        return mine, theirs

    def test_relative_path_without_cwd_still_refuses_to_name_a_tree(self, guard, repo,
                                                                    tmp_path):
        """ОБРАТНЫЙ КОНТРОЛЬ. Старые записи (их в журнале сотни) не начинают судиться
        догадкой: без каталога объявления вердикт и его формулировка прежние."""
        self._two_trees(repo, tmp_path)
        tree, why = guard.declaring_tree("scripts/kept.py", repo)
        assert tree is None
        assert "путь объявлен относительным — рабочее дерево в записи не названо" == why

    def test_relative_path_plus_cwd_names_the_declaring_tree(self, guard, repo, tmp_path):
        """Прямая починка: `cwd` = дерево объявившего ⇒ дерево названо, и названо ЕГО."""
        mine, theirs = self._two_trees(repo, tmp_path)
        tree, why = guard.declaring_tree("scripts/kept.py", repo, announce_cwd=str(mine))
        assert why is None
        assert guard._same_tree(tree, mine)
        assert not guard._same_tree(tree, theirs)

    def test_cwd_of_a_deleted_tree_is_not_guessed(self, guard, repo, tmp_path):
        """Каталог объявления мог быть снят вместе с деревом. Подстановки соседнего дерева
        не происходит — причина названа своим именем (тот же порядок, что у удалённого
        дерева абсолютного пути)."""
        mine, theirs = self._two_trees(repo, tmp_path)
        shutil.rmtree(mine)
        tree, why = guard.declaring_tree("scripts/kept.py", repo, announce_cwd=str(mine))
        assert tree is None
        assert not guard._same_tree(tree or "/", theirs)
        assert "каталога объявления" in why and "больше нет" in why

    def test_a_relative_cwd_is_refused_rather_than_resolved_against_the_runner(self, guard,
                                                                              repo):
        """`cwd` сам обязан быть абсолютным: относительный склеился бы с каталогом ЧИТАТЕЛЯ
        (прод-дерева), то есть с деревом, к объявлению отношения не имеющим."""
        tree, why = guard.declaring_tree("scripts/kept.py", repo, announce_cwd="../spa_c249")
        assert tree is None and "тоже не абсолютен" in why

    def test_cwd_never_overrides_an_absolute_declared_path(self, guard, repo, tmp_path):
        """Приоритет: путь абсолютен ⇒ он и называет дерево. Иначе запись, где сессия
        объявила ЧУЖОЙ абсолютный путь из своего каталога, читалась бы наоборот."""
        mine, theirs = self._two_trees(repo, tmp_path)
        tree, why = guard.declaring_tree(str(theirs / "scripts" / "kept.py"), repo,
                                         announce_cwd=str(mine))
        assert why is None and guard._same_tree(tree, theirs)

    def test_end_to_end_relative_announce_is_no_longer_a_false_accusation(self, guard, repo,
                                                                          tmp_path):
        """ФОРМА АВАРИИ ЦЕЛИКОМ, через `build_report`: своё дерево совпадает с базой,
        расходится ЧУЖОЕ, путь объявлен относительно своего дерева.

        До починки такая запись печаталась как «НЕ ДОСТАВЛЕНО … своё дерево сессии не
        определено»; после — тот же разбор, что у абсолютного пути (#252)."""
        mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("чужая правка\n", encoding="utf-8")
        # Ярлык с pid — как во всех фикстурах файла: `ps` подменён (`fake_ps({})`), так что
        # хоста он не касается, а сессия читается мёртвой. Настоящая запись 24.08 звалась
        # `rnd-75-rearm`, и её активность отдельно уходит в `unmeasured` — здесь предмет
        # другой (атрибуция дерева), поэтому она не должна забирать запись из разбора.
        rec = entry("pid45275", ["scripts/kept.py"])
        rec["cwd"] = str(mine)
        rep = report(guard, repo, [rec])
        assert [f.get("foreign_only") for f in rep["findings"]] == [True]
        assert str(theirs) in rep["findings"][0]["detail"]
        assert "НЕ ДОСТАВЛЕНО" not in guard.render(rep)

    def test_end_to_end_without_cwd_is_unmeasured(self, guard, repo, tmp_path):
        """ОБРАТНЫЙ КОНТРОЛЬ к предыдущему, ПЕРЕСМОТРЕН ADR-1273 (прежнее имя —
        `..._keeps_the_old_strict_verdict`).

        Обоснование — то же, что у `test_relative_declaration_is_unmeasured_not_an_accusation`
        выше (инв. #16). Смысл обратного контроля СОХРАНЁН и усилен: две записи отличаются
        РОВНО полем `cwd`, и теперь они дают РАЗНЫЕ РОДА — названное дерево ⇒ находка о
        чужих деревьях, неназванное ⇒ «НЕ ИЗМЕРЕНО». Прежде оба случая давали находку, и
        третий род был НЕДОСТИЖИМ по построению.
        """
        mine, theirs = self._two_trees(repo, tmp_path)
        (theirs / "scripts" / "kept.py").write_text("чужая правка\n", encoding="utf-8")
        rep = report(guard, repo, [entry("pid45275", ["scripts/kept.py"])])
        assert rep["findings"] == []
        rows = [u for u in rep["unmeasured"]
                if u.get("path") == "scripts/kept.py" and u.get("ownership_unmeasured")]
        assert len(rows) == 1, rep["unmeasured"]
        assert str(theirs) not in rows[0]["reason"]
        assert rep["exit_code"] == 2


# ── 16. объявленная строка — не путь (авария шага 0a цикла #1099) ──────────────

class TestDeclaredStringThatIsNotAPath:
    """Цикл #1094 объявил 26 путей, СКЛЕЕННЫХ в одну строку (zsh не расщепил `$FILES`), и
    тут же снял её объявлением `dropped`. Шаг 0a после этого умирал трейсбеком
    (`OSError: File name too long` из `Path.is_dir`) на КАЖДОМ прогоне — пять циклов
    (#1094…#1098) оставались без сторожа недоставленной работы, и об этом не говорил никто:
    смерть прибора читается как «шаг не запускали». Отказ ОС на одном пути — третий исход
    ЭТОГО пути с названной причиной (инв. #17), а не смерть всего замера."""

    def _glued(self, repo, n=26):
        return " ".join(str(repo / "scripts" / f"f{i}.py") for i in range(n))

    def test_glued_paths_are_named_as_a_declaration_defect(self, guard, repo):
        rel, why = guard.resolve_rel(self._glued(repo), repo)
        assert rel is None
        assert "26 путей" in why and "склеен" in why

    def test_one_overlong_component_is_an_os_refusal_not_a_crash(self, guard, repo):
        # путь длиннее PATH_MAX (1024) — `os.stat` отвечает ENAMETOOLONG, и `Path.is_dir()` его
        # НЕ глотает (в отличие от ENOENT); путь лежит ВНЕ корня (внутри корня
        # `resolve().relative_to` отвечает без stat). Без защиты исключение убивало весь прогон
        # шага 0a — ровно так умирала склеенная строка #1094 длиной 2 621 знак
        overlong = repo.parent / "elsewhere" / ("x" * 1100 + ".py")
        rel, why = guard.resolve_rel(str(overlong), repo)
        assert rel is None
        assert "не разрешается ОС" in why and "OSError" in why

    def test_a_single_absolute_path_with_a_space_in_its_name_is_still_a_path(self, guard, repo):
        # ОДИН путь с пробелом в имени — не склейка: сегментов, начинающихся с «/», ровно один
        p = repo / "scripts" / "with space.py"
        rel, why = guard.resolve_rel(str(p), repo)
        assert why is None and rel == "scripts/with space.py"

    def test_report_survives_a_glued_declaration_and_measures_the_neighbours(self, guard, repo):
        glued = self._glued(repo)
        (repo / "scripts" / "kept.py").write_text("новое содержимое\n", encoding="utf-8")
        rep = report(guard, repo, [
            entry("pid45250", [glued]),
            entry("pid45251", [repo / "scripts" / "kept.py"]),
        ])
        # склеенная строка — НЕ ИЗМЕРЕНО с причиной, соседняя запись измерена как обычно
        assert any("склеен" in str(u.get("reason", "")) for u in rep["unmeasured"]), rep["unmeasured"]
        assert any(f.get("path") == "scripts/kept.py" for f in rep["findings"]), rep["findings"]
