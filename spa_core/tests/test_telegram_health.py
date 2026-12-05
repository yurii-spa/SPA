#!/usr/bin/env python3
"""Сторож Телеграма: ловит поломку, чинит одну, и НЕ чинит там, где сделал бы хуже.

Каждый тест — положительный контроль над конкретной аварией, а не над воображаемой:

* **08.08, главная:** бот трое суток исполнял код от 5 августа. Процесс жив, pid на месте,
  `self_heal` доволен (он оживляет только при pid == 0) — а кнопки мертвы.
* **08.08, вторая:** гейт перед деплоем поднял ВТОРОЙ поллер на том же токене; 409-конфликты,
  нажатия владельца теряются. Перезапуск тут добавил бы ТРЕТИЙ — сторож обязан отказаться.
* **Класс fail-OPEN:** «не смогли измерить» никогда не значит «всё хорошо».
* **Сторож как источник аварии:** крашлуп не должен превратиться в шторм перезапусков.
* **«Перезапустили» ≠ «починили»:** результат проверяется маячком, а не фактом вызова.

Ни один тест не ходит в сеть и не трогает живое состояние: измерители подменяются.
Время — вход, а не окружение: все отметки от одного якоря, литеральных дат нет.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from spa_core.monitoring import telegram_health as TH
from spa_core.tests._freshness import now_utc

NOW = now_utc()

#: Настоящие реализации, снятые ДО того, как автофикстура подменит их заглушками:
#: тесты самих измерителей обязаны проверять НАСТОЯЩИЙ разбор, а не свою же заглушку.
#:
#: **Снять ССЫЛКУ на производный вид НЕДОСТАТОЧНО (находка ADR-1189).** Здесь стояло
#: `_REAL_POLLER_PIDS = TH.poller_pids`, и до ADR-1189 этого хватало. Как только
#: `poller_pids` стал производным от `poller_census`, снятая ссылка начала разрешать
#: имя `poller_census` в МОМЕНТ ЗОВА — то есть уже ПОДМЕНЁННОЕ автофикстурой: тест
#: «настоящего разбора» мерил бы заглушку `[4242]` и был бы зелёным, ничего не измерив.
#: Снимать надо ту дверь, которая РЕШАЕТ, и зов производного вида строить от неё.
_REAL_POLLER_CENSUS = TH.poller_census
_REAL_LAUNCHD_PID = TH.launchd_pid
_REAL_PROCESS_AGE_S = TH.process_age_s


def _REAL_POLLER_PIDS(module: str = TH.BOT_MODULE):
    return _REAL_POLLER_CENSUS(module).pids


@pytest.fixture(autouse=True)
def no_real_system(monkeypatch):
    """Ни одного настоящего вызова launchctl/ps/kickstart из тестов.

    Умолчания — «всё здорово»; каждый тест ломает РОВНО одну вещь, чтобы было видно,
    какая проверка сработала.
    """
    monkeypatch.setattr(TH, "launchd_pid", lambda label=TH.LABEL: 4242)
    # Подменяется ЕДИНСТВЕННАЯ дверь — перепись. `poller_pids` из неё ПРОИЗВОДНА
    # (ADR-1189), поэтому одна подмена доходит до обоих читателей; подмени
    # производный вид — и `check()` остался бы на настоящем `ps`, то есть сцена
    # молча мерила бы живую машину («половина инъекции», `.claude/rules/deployment.md`).
    monkeypatch.setattr(TH, "poller_census",
                        lambda module=TH.BOT_MODULE: TH.PollerCensus([4242]))
    monkeypatch.setattr(TH, "process_age_s", lambda pid: 60.0)
    monkeypatch.setattr(TH, "newest_watched_mtime",
                        lambda root=None, modules=TH.WATCHED_MODULES:
                        (NOW - timedelta(hours=2)).timestamp())
    monkeypatch.setattr(TH, "kickstart",
                        lambda label=TH.LABEL: pytest.fail("kickstart вызван неожиданно"))


def _beacon(tmp_path: Path, *, age_s: float = 10, caps=("alert_actions",)) -> Path:
    p = tmp_path / "beacon.json"
    p.write_text(json.dumps({
        "schema_version": 1, "source": "telegram_bot", "pid": 4242,
        "updated_at": (NOW - timedelta(seconds=age_s)).isoformat(),
        "capabilities": list(caps),
    }), encoding="utf-8")
    return p


def _status_of(rep, check_name):
    return next(f.status for f in rep.findings if f.check == check_name)


def _detail_of(rep, check_name):
    return next(f.detail for f in rep.findings if f.check == check_name)


def rep_future(tmp_path: Path):
    """Отчёт с маячком, отметка которого ЗА допуском в будущем (разошлись часы)."""
    return TH.check(now=NOW,
                    beacon_path=_beacon(tmp_path,
                                        age_s=-(TH.BEACON_FUTURE_TOLERANCE_S + 60)))


# ── проверка ─────────────────────────────────────────────────────────────────


def test_healthy_bot_reports_ok(tmp_path):
    """Обратная сторона всех остальных тестов: здоровый бот НЕ поднимает тревогу."""
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    assert rep.status == TH.OK, [f.detail for f in rep.findings if f.status != TH.OK]


def test_stale_code_is_caught_even_though_the_process_is_alive(tmp_path, monkeypatch):
    """ГЛАВНАЯ авария 08.08: процесс жив и молод по меркам launchd, но стартовал ДО
    доставки кода. Ни один существующий сторож этого не видит — `self_heal` оживляет
    только при pid == 0, а pid здесь есть."""
    monkeypatch.setattr(TH, "process_age_s", lambda pid: 3 * 86400.0)  # живёт 3 суток
    monkeypatch.setattr(TH, "newest_watched_mtime",
                        lambda root=None, modules=TH.WATCHED_MODULES:
                        (NOW - timedelta(hours=5)).timestamp())  # код правлен 5 часов назад
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    assert _status_of(rep, "свежесть кода") == TH.CRITICAL
    assert rep.status == TH.CRITICAL


def test_a_process_started_after_the_code_is_not_stale(tmp_path, monkeypatch):
    """Контроль в обратную сторону: перезапущенный бот НЕ считается устаревшим."""
    monkeypatch.setattr(TH, "process_age_s", lambda pid: 30.0)
    monkeypatch.setattr(TH, "newest_watched_mtime",
                        lambda root=None, modules=TH.WATCHED_MODULES:
                        (NOW - timedelta(hours=9)).timestamp())
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    assert _status_of(rep, "свежесть кода") == TH.OK


def test_missing_beacon_is_critical(tmp_path):
    """Так выглядела авария 08.08 со стороны отправителя: маячка нет ⇒ кнопки не вешаются."""
    rep = TH.check(now=NOW, beacon_path=tmp_path / "нет.json")
    assert _status_of(rep, "маячок") == TH.CRITICAL


def test_stale_beacon_means_the_loop_is_wedged(tmp_path):
    """Процесс есть, а цикл не крутится: нажатия обрабатывать некому."""
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=TH.BEACON_MAX_AGE_S + 60))
    assert _status_of(rep, "маячок") == TH.CRITICAL


# ── отметка маячка из БУДУЩЕГО (ADR-216) ────────────────────────────────────
#
# Авария 31.08 16:42Z и 02.09 17:04Z, обе в журнале `/tmp/spa_telegram_health.log`:
# сторож перезапустил ЖИВОГО долгожителя, объявив «маячку -0с (норма ≤ 300) — процесс
# есть, но цикл не крутится». Цикл крутился безупречно — это он и написал маячок. `now`
# берётся в начале прогона, маячок читается ПОСЛЕ опроса launchctl и ps, и бот успевает
# вписать отметку ПОЗЖЕ нашей точки отсчёта. Замер 02.09: окно 0.030с ⇒ 0.10 % прогонов;
# при 288 прогонах в сутки это 0.29 ложных срабатываний в день, а в журнале за 6.0 сут их
# ровно 2 (0.33/сут) — механизм не предположен, а сошёлся с наблюдением.


def test_beacon_stamped_a_moment_ahead_is_fresh_not_wedged(tmp_path):
    """ГЛАВНЫЙ положительный контроль: ровно та отметка, что стоила двух перезапусков."""
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=-0.3))
    assert _status_of(rep, "маячок") == TH.OK
    # И печатать «свежий (-0с)» тоже больше нельзя — с этой строки начался вопрос владельца.
    assert "-0с" not in _detail_of(rep, "маячок")


def test_future_tolerance_covers_the_worst_measurement_window(tmp_path):
    """Не «маловероятно», а НЕВОЗМОЖНО: допуск обязан покрывать худшее окно замера.

    Окно — время от взятия `now` до чтения маячка, то есть
    ``MAX_SYSTEM_PROBES_BEFORE_BEACON`` подпроцессов по ``SUBPROC_TIMEOUT``. Допуск
    меньше него вернул бы аварию, просто пореже; этот тест покраснеет на любой такой
    «оптимизации».

    **Число проб — вход, а не литерал (ADR-1189).** Здесь стояло `2 *`, и это было
    верно до третьей пробы (вопрос ядру об исполняемом файле). Литерал сделал бы
    добавление пробы НЕВИДИМЫМ для этого теста: окно выросло бы, а проверка осталась
    бы зелёной на старом числе. Порог УСИЛЕН (45с против 30с), а не ослаблен.
    """
    worst_window_s = TH.MAX_SYSTEM_PROBES_BEFORE_BEACON * TH.SUBPROC_TIMEOUT
    assert TH.BEACON_FUTURE_TOLERANCE_S >= worst_window_s
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=-worst_window_s))
    assert _status_of(rep, "маячок") == TH.OK


def test_a_beacon_far_in_the_future_still_reddens(tmp_path):
    """Обратная сторона: допуск — не глушилка. Разошедшиеся часы обязаны быть видны."""
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path,
                                                age_s=-(TH.BEACON_FUTURE_TOLERANCE_S + 60)))
    assert _status_of(rep, "маячок") == TH.CRITICAL


def test_a_beacon_from_the_future_is_not_diagnosed_as_a_wedged_loop(tmp_path):
    """Диагноз обязан быть верным, а не просто красным: цикл КРУТИТСЯ, раз написал маячок."""
    detail = _detail_of(rep_future(tmp_path), "маячок")
    assert "цикл не крутится" not in detail
    assert "БУДУЩЕМ" in detail


def test_a_beacon_from_the_future_is_never_healed_by_a_restart(tmp_path, monkeypatch):
    """Перезапуск не двигает часы. Дёрнуть долгожителя тут — навредить, а не починить.

    `kickstart` в автофикстуре падает тестом при вызове: проверяется НЕ намерение, а то,
    что его действительно не позвали.
    """
    rep = TH.heal(rep_future(tmp_path), now=NOW, state_path=tmp_path / "state.json",
                  beacon_path=tmp_path / "b.json", wait_for_beacon=False)
    assert not any("перезапущен" in a for a in rep.actions)
    assert any("не лечится" in a or "не применён" in a for a in rep.actions)


def test_freshness_is_decided_in_one_place(tmp_path):
    """`check` и ожидание после перезапуска обязаны отвечать ОДИНАКОВО.

    Граница была написана дважды и одинаково неверно; двойник чинился бы отдельно и,
    как это у нас бывало, не чинился бы вовсе. Тест спрашивает ПОВЕДЕНИЕ обоих, а не имя
    общей функции: отметка на 30с впереди — свежая для `check`, значит и маячок «вернулся».
    """
    # `_beacon_came_back` часы НЕ принимает — спрашивает настоящие. Значит и отметку надо
    # ставить от настоящих, иначе тест померил бы, сколько прогон шёл от импорта модуля.
    real_now = datetime.now(timezone.utc)
    ahead = tmp_path / "ahead.json"
    ahead.write_text(json.dumps({
        "schema_version": 1, "source": "telegram_bot", "pid": 4242,
        "updated_at": (real_now + timedelta(seconds=30)).isoformat(),
        "capabilities": ["alert_actions"],
    }), encoding="utf-8")
    assert _status_of(TH.check(now=real_now, beacon_path=ahead), "маячок") == TH.OK
    assert TH._beacon_came_back(ahead, deadline_s=1) is True


def test_old_bot_without_the_capability_is_critical(tmp_path):
    """Бот поднялся, но со старым кодом: маячок свежий, а умения обрабатывать нажатия нет."""
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, caps=("что-то_другое",)))
    assert _status_of(rep, "маячок") == TH.CRITICAL


def test_two_pollers_are_critical(tmp_path, monkeypatch):
    """Авария гейта 08.08: два поллера на одном токене — 409, нажатия теряются."""
    monkeypatch.setattr(TH, "poller_census",
                        lambda module=TH.BOT_MODULE: TH.PollerCensus([111, 222]))
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    assert _status_of(rep, "поллеры") == TH.CRITICAL


def test_unmeasurable_system_is_unknown_not_ok(tmp_path, monkeypatch):
    """Наш родовой класс дефектов: «не смогли измерить» ≠ «всё хорошо»."""
    monkeypatch.setattr(TH, "launchd_pid", lambda label=TH.LABEL: None)
    monkeypatch.setattr(TH, "poller_census",
                        lambda module=TH.BOT_MODULE:
                        TH.PollerCensus(None, "ps не ответил"))
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    assert _status_of(rep, "launchd") == TH.UNKNOWN
    assert rep.status != TH.OK


# ── починка ──────────────────────────────────────────────────────────────────


def test_restart_fires_for_a_stale_beacon_and_is_verified(tmp_path, monkeypatch):
    """Починка применяется — и ПОДТВЕРЖДАЕТСЯ вернувшимся маячком, а не фактом вызова."""
    calls = []
    monkeypatch.setattr(TH, "kickstart", lambda label=TH.LABEL: calls.append(label) or True)
    monkeypatch.setattr(TH, "_beacon_came_back", lambda *a, **k: True)
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=99999))
    rep = TH.heal(rep, now=NOW, state_path=tmp_path / "state.json")
    assert calls == [TH.LABEL]
    assert any("перезапущен" in a for a in rep.actions)
    assert any("подтверждена" in a for a in rep.actions)


def test_restart_that_does_not_bring_the_bot_back_is_reported_as_failure(tmp_path, monkeypatch):
    """«Перезапустили» ≠ «починили». Маячок не вернулся — говорим вслух, а не молчим.

    Без этого сторож рапортовал бы об успехе ровно тогда, когда бот не поднялся.
    """
    monkeypatch.setattr(TH, "kickstart", lambda label=TH.LABEL: True)
    monkeypatch.setattr(TH, "_beacon_came_back", lambda *a, **k: False)
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=99999))
    rep = TH.heal(rep, now=NOW, state_path=tmp_path / "state.json")
    assert any("НЕ ПОДТВЕРЖДЕНА" in a for a in rep.actions)
    assert rep.status == TH.CRITICAL


def test_duplicate_pollers_block_the_restart(tmp_path, monkeypatch):
    """Ключевой отказ: при двух поллерах перезапуск добавил бы ТРЕТИЙ.

    Сторож, который «чинит» дубль перезапуском, ухудшает ровно ту поломку, что нашёл.
    """
    monkeypatch.setattr(TH, "poller_census",
                        lambda module=TH.BOT_MODULE: TH.PollerCensus([111, 222]))
    # kickstart остаётся фикстурным — его вызов провалит тест сам по себе.
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=99999))
    rep = TH.heal(rep, now=NOW, state_path=tmp_path / "state.json")
    assert any("ЗАБЛОКИРОВАН" in a for a in rep.actions)


def test_circuit_breaker_stops_a_restart_storm(tmp_path, monkeypatch):
    """Крашлуп не должен превратиться в шторм перезапусков — их лечит человек."""
    state = tmp_path / "state.json"
    state.write_text(json.dumps({
        "schema_version": 1,
        "restarts": [NOW.timestamp() - 60 * i for i in range(TH.MAX_RESTARTS_PER_WINDOW)],
    }), encoding="utf-8")
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=99999))
    rep = TH.heal(rep, now=NOW, state_path=state)
    assert any("предохранитель" in a for a in rep.actions)


def test_old_restarts_outside_the_window_do_not_count(tmp_path, monkeypatch):
    """Предохранитель — скользящее окно, а не счётчик навсегда: вчерашние не считаются."""
    monkeypatch.setattr(TH, "kickstart", lambda label=TH.LABEL: True)
    monkeypatch.setattr(TH, "_beacon_came_back", lambda *a, **k: True)
    state = tmp_path / "state.json"
    old = NOW.timestamp() - TH.RESTART_WINDOW_S - 600
    state.write_text(json.dumps({"schema_version": 1, "restarts": [old] * 10}), encoding="utf-8")
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=99999))
    rep = TH.heal(rep, now=NOW, state_path=state)
    assert any("перезапущен" in a for a in rep.actions)


def test_unknown_state_never_triggers_a_restart(tmp_path, monkeypatch):
    """Fail-CLOSED в сторону БЕЗДЕЙСТВИЯ: не измерили — не дёргаем прод."""
    monkeypatch.setattr(TH, "launchd_pid", lambda label=TH.LABEL: None)
    monkeypatch.setattr(TH, "poller_census",
                        lambda module=TH.BOT_MODULE:
                        TH.PollerCensus(None, "ps не ответил"))
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    rep = TH.heal(rep, now=NOW, state_path=tmp_path / "state.json")
    assert not any("перезапущен" in a for a in rep.actions)


def test_healthy_bot_is_never_restarted(tmp_path):
    """Здоровый бот не трогаем — иначе сторож сам роняет связь владельца."""
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    rep = TH.heal(rep, now=NOW, state_path=tmp_path / "state.json")
    assert rep.actions == []


# ── тревога ──────────────────────────────────────────────────────────────────


def test_alert_names_the_real_problem_in_russian(tmp_path):
    """Владельцу едет то, что ИЗМЕРЕНО, простыми словами — без кодов и без догадок."""
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path, age_s=99999))
    text = TH.alert_text(rep)
    assert "Телеграм-бот сломан" in text
    assert "маячок" in text
    assert "OK" not in text  # здоровые проверки в тревогу не попадают


@pytest.mark.parametrize("status", [TH.OK, TH.WARN, TH.UNKNOWN, TH.CRITICAL])
def test_every_status_has_its_own_headline(status):
    """Положительный контроль замеренного дефекта (08.08 13:15): сообщение о ВЫЗДОРОВЛЕНИИ
    ушло владельцу с телом «⚠️ не всё измерено».

    Причина — двоичный выбор заголовка «CRITICAL или всё остальное». Теперь заголовок есть
    у каждого статуса, и забыть один нельзя: параметризация покраснеет.
    """
    text = TH.alert_text(TH.Report(status=status, checked_at=""))
    assert TH._HEAD_BY_STATUS[status].split("<b>")[1] in text
    if status == TH.OK:
        assert "не всё измерено" not in text
        assert "сломан" not in text


def test_notification_goes_through_the_single_push_authority(monkeypatch):
    """Тревога уходит ЧЕРЕЗ `push_policy`, а не прямо в транспорт.

    У непрошеных сообщений Телеграма один авторитет (CI-страж
    `test_telegram_single_authority`), и он же даёт дедуп: сторож просыпается каждые
    5 минут, без дедупа одна поломка стала бы 288 сообщениями в сутки — и владелец
    отключил бы уведомления вместе с настоящими тревогами.
    """
    calls = []

    def fake_push(event_key, severity, title, body="", **kw):
        calls.append((event_key, severity, title, kw))
        return True

    monkeypatch.setattr("spa_core.telegram.push_policy.push_critical", fake_push)
    rep = TH.Report(status=TH.CRITICAL, checked_at="")
    rep.add(TH.Finding("маячок", TH.CRITICAL, "маячка нет"))
    TH.notify(rep)

    assert calls, "тревога обязана уйти через push_policy"
    key, severity, title, kw = calls[0]
    assert key == "telegram_down"
    assert severity == TH.CRITICAL
    assert kw["dedup_key"]  # отпечаток конкретной поломки обязателен


def test_recovery_is_announced_as_resolved(monkeypatch):
    """Выздоровление объявляется отдельно: `resolved=True`.

    Решает про отправку `push_policy` — только она знает предыдущее состояние и потому
    пришлёт «снова работает» ровно один раз, на переходе. Своя проверка «слать ли» здесь
    была бы вторым авторитетом, который разъедется с первым.
    """
    calls = []
    monkeypatch.setattr("spa_core.telegram.push_policy.resolve",
                        lambda *a, **kw: calls.append((a, kw)) or True)
    TH.notify(TH.Report(status=TH.OK, checked_at=""))
    assert calls, "выздоровление обязано объявляться через push_policy.resolve"
    assert calls[0][0][0] == "telegram_down"


def test_a_different_breakage_is_not_swallowed_by_dedup():
    """Отпечаток обязан РАЗЛИЧАТЬ аварии.

    Замерено в проде на `core_agent_down`: без отпечатка вчерашняя поломка оставляла класс
    в состоянии «плохо», и сегодняшняя ДРУГАЯ уходила в тишину как «всё ещё плохо».
    """
    a = TH.Report()
    a.add(TH.Finding("маячок", TH.CRITICAL, "нет"))
    b = TH.Report()
    b.add(TH.Finding("поллеры", TH.CRITICAL, "их два"))
    assert TH.incident_fingerprint(a) != TH.incident_fingerprint(b)
    assert TH.incident_fingerprint(TH.Report()) == "ok"


# ── измерители (чистые разборы) ──────────────────────────────────────────────


@pytest.mark.parametrize("text,expected", [
    ("01:02", 62.0),
    ("1:01:00", 3660.0),
    ("3-01:00:00", 3 * 86400 + 3600.0),
    ("мусор", None),
])
def test_etime_parsing(text, expected):
    """`ps -o etime` отдаёт три разных формата; ошибка разбора = ложный вердикт."""
    assert TH._parse_etime(text) == expected


class _R:
    returncode = 0

    def __init__(self, stdout: str):
        self.stdout = stdout


def _ps_scene(monkeypatch, *, command: str, comm: str, fail: str = ""):
    """Сцена ДВУХ снимков `ps`, которые дверь берёт с ADR-1189.

    Отвечать ОДНИМ текстом на оба вопроса нельзя: в колонку `comm` попала бы вся
    командная строка, исполняемого файла с таким именем нет ни в одной сцене, и
    вердикт выходил бы пустым ВСЕГДА — сцена мерила бы себя, а не дверь. Ровно на
    этом первая редакция правки прочиталась прибором как «до опознания не доходит».

    `fail` — какой из двух зовов обязан ОТКАЗАТЬ (`command` / `comm`): «систему не
    спросили» — отдельный исход, и у него свой тест.
    """
    def run(args):
        argv = tuple(args)
        which = "comm" if "pid=,comm=" in argv else "command"
        if which == fail:
            return None
        return _R(comm if which == "comm" else command)

    monkeypatch.setattr(TH, "_run", run)
    # Автофикстура подменила САМУ перепись — вернуть настоящую, иначе сцена `ps`
    # никем не читается и тест зеленеет на заглушке, ничего не измерив.
    monkeypatch.setattr(TH, "poller_census", _REAL_POLLER_CENSUS)


#: Настоящий снимок `ps -eo pid=,command=` с рабочего Мака (замер 2026-12-05):
#: фантом (оболочка, ЦИТИРУЮЩАЯ команду бота) · обёртка launchd · настоящий поллер.
_LIVE_COMMAND = (
    " 58949 /bin/zsh -c echo /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot; sleep 30\n"
    " 69802 /bin/bash /Users/x/SPA_Claude/scripts/agent_template.sh telegram_bot spa_core.telegram.bot\n"
    " 69815 /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot\n"
    " 70001 grep spa_core.telegram.bot\n"
    " 70002 /Users/x/miniconda3/bin/python3 -m pytest -k spa_core.telegram.bot\n"
)
#: Тот же момент, колонка `comm`: ядро называет ИСПОЛНЯЕМЫЙ файл каждого процесса.
#: Замер той же минуты: `58949 -> /bin/zsh`, `69802 -> /bin/bash`,
#: `69815 -> /Users/…/python3`. Текст argv на этот вопрос не влияет ни одним символом.
_LIVE_COMM = (
    " 58949 /bin/zsh\n"
    " 69802 /bin/bash\n"
    " 69815 /Users/x/miniconda3/bin/python3\n"
    " 70001 /usr/bin/grep\n"
    " 70002 /Users/x/miniconda3/bin/python3\n"
)


def test_poller_count_ignores_the_bash_wrapper(monkeypatch):
    """Обёртка launchd тоже несёт имя модуля в командной строке.

    Посчитав её, сторож вечно видел бы «два поллера» там, где он один, — и НАВСЕГДА
    блокировал бы починку, ради которой его и завели.
    """
    _ps_scene(monkeypatch, command=_LIVE_COMMAND, comm=_LIVE_COMM)
    assert _REAL_POLLER_PIDS() == [69815]


# ── ADR-1189: личность поллера — вопрос о МИРЕ, а не о тексте argv ───────────
#
# Класс назван ADR-1188 (прибор `spa_core.tests._argv_substring_identity`): «вопрос,
# заданный ТЕКСТУ, не есть вопрос о МИРЕ». У ЭТОЙ двери вред доходит до ВЛАДЕЛЬЦА —
# фантомный второй поллер даёт CRITICAL «409-конфликты, нажатия владельца теряются;
# чинить руками», то есть зовёт чинить поломку, которой нет, и сторож намеренно НЕ
# лечит её сам. Живой замер 05.12 на рабочем Маке: прежняя дверь объявила ЧЕТЫРЕ
# поллера ([58947, 58949, 58961, 69815]) там, где настоящий был ОДИН (69815) —
# три фантома были оболочками, цитировавшими команду бота в своём argv.


def test_a_shell_quoting_the_bot_command_is_not_a_poller(monkeypatch):
    """ГЛАВНЫЙ положительный контроль ADR-1189 — ровно сцена живого замера 05.12."""
    _ps_scene(monkeypatch, command=_LIVE_COMMAND, comm=_LIVE_COMM)
    census = TH.poller_census()
    assert census.pids == [69815], census
    assert 58949 not in (census.pids or []), "оболочка-цитата зачтена за поллера"


def test_the_identity_comes_from_the_kernel_not_from_argv_zero(monkeypatch):
    """Обратная половина: argv ВРЁТ, ядро говорит правду — верить обязаны ядру.

    `argv[0]` процесс вправе написать себе любой (`exec -a`), поэтому «первый токен
    командной строки» — всё ещё вопрос к ТЕКСТУ. Здесь argv выглядит безупречным
    поллером, а ядро отвечает, что исполняется `/bin/zsh`; и наоборот — argv чужой,
    а исполняется python.
    """
    command = (" 300 /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot\n"
               " 301 /bin/zsh -m spa_core.telegram.bot\n")
    comm = " 300 /bin/zsh\n 301 /Users/x/miniconda3/bin/python3\n"
    _ps_scene(monkeypatch, command=command, comm=comm)
    assert TH.poller_census().pids == [301]


def test_a_python_process_merely_quoting_the_module_is_not_a_poller(monkeypatch):
    """ВТОРОЙ фантом, который колонка `comm` не ловит: процесс РЕАЛЬНО python.

    `python3 -m pytest -k spa_core.telegram.bot` и `python3 -c "…бот…"` — настоящие
    интерпретаторы, и ядро это подтвердит. Отличает их позиция имени: модуль обязан
    быть АРГУМЕНТОМ `-m`. Прежняя дверь (`module in line and " -m " in cmd`) зачитывала
    оба за поллеров.
    """
    command = (
        " 400 /Users/x/miniconda3/bin/python3 -m pytest -k spa_core.telegram.bot\n"
        " 401 /Users/x/miniconda3/bin/python3 -c print('spa_core.telegram.bot')\n"
        " 402 /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot\n"
    )
    comm = (" 400 /Users/x/miniconda3/bin/python3\n"
            " 401 /Users/x/miniconda3/bin/python3\n"
            " 402 /Users/x/miniconda3/bin/python3\n")
    _ps_scene(monkeypatch, command=command, comm=comm)
    assert TH.poller_census().pids == [402]


def test_a_tool_whose_name_merely_starts_with_python_is_not_an_interpreter(monkeypatch):
    """Имя исполняемого файла якорится на КОНЦЕ: `python3` — да, `python3-config` — нет.

    Без якоря на конце «исполняемый файл начинается на python» снова стало бы вопросом к
    тексту, только короче: `python3-config`, `pythonx-wrapper` и любая утилита с таким
    началом имени пошли бы в набор поллеров.
    """
    command = (" 450 /usr/bin/python3-config -m spa_core.telegram.bot\n"
               " 451 /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot\n")
    comm = " 450 /usr/bin/python3-config\n 451 /Users/x/miniconda3/bin/python3\n"
    _ps_scene(monkeypatch, command=command, comm=comm)
    assert TH.poller_census().pids == [451]


def test_two_real_pollers_are_still_counted(monkeypatch):
    """Обратная сторона ВСЕЙ правки: настоящая авария 08.08 обязана остаться видимой.

    Починка, погасившая фантом вместе с настоящим вторым поллером, вернула бы ровно
    ту поломку, ради которой сторож заведён.
    """
    command = (" 500 /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot\n"
               " 501 /opt/homebrew/bin/python3.12 -u -m spa_core.telegram.bot\n")
    comm = " 500 /Users/x/miniconda3/bin/python3\n 501 /opt/homebrew/bin/python3.12\n"
    _ps_scene(monkeypatch, command=command, comm=comm)
    assert TH.poller_census().pids == [500, 501]


def test_a_candidate_missing_from_the_second_snapshot_is_unmeasured(monkeypatch):
    """ТРЕТИЙ исход (инв. #17): кандидат есть, исполняемый файл измерить нечем.

    Процесс мог кончиться между двумя снимками. Сказать «не поллер» значило бы выдать
    НЕ ИЗМЕРЕНО за измеренный ноль, сказать «поллер» — выдумать фантом обратно.
    """
    command = (" 600 /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot\n"
               " 601 /Users/x/miniconda3/bin/python3 -m spa_core.telegram.bot\n")
    comm = " 600 /Users/x/miniconda3/bin/python3\n"
    _ps_scene(monkeypatch, command=command, comm=comm)
    census = TH.poller_census()
    assert census.pids is None
    assert "601" in census.why and "не измерен" in census.why


@pytest.mark.parametrize("fail", ["command", "comm"])
def test_an_unanswered_ps_is_unmeasured_with_its_own_reason(monkeypatch, fail):
    """«Систему не спросили» — у КАЖДОГО из двух зовов свой исход и своя причина."""
    _ps_scene(monkeypatch, command=_LIVE_COMMAND, comm=_LIVE_COMM, fail=fail)
    census = TH.poller_census()
    assert census.pids is None
    assert census.why
    assert ("командных строках" in census.why) == (fail == "command")


def test_nobody_running_the_bot_is_measured_zero_not_unmeasured(monkeypatch):
    """Обратная сторона предыдущего: ноль поллеров — ИЗМЕРЕННЫЙ ноль, а не «не знаю».

    И второй снимок при нём НЕ спрашивается: опознавать нечего.
    """
    asked = []

    def run(args):
        asked.append(tuple(args))
        return _R(" 700 /bin/zsh -c echo ok\n")

    monkeypatch.setattr(TH, "_run", run)
    census = _REAL_POLLER_CENSUS()
    assert census.pids == []
    assert not any("pid=,comm=" in a for a in asked), asked


def test_the_reason_for_unmeasured_reaches_the_report(tmp_path, monkeypatch):
    """Проводка: причина «не измерено» обязана дойти до отчёта, а не потеряться в пути.

    Без этого теста перепись могла бы называть причину, а `check()` печатать «не
    смогли перечислить процессы» — то есть вся работа переписи была бы невидимой.
    """
    monkeypatch.setattr(TH, "poller_census",
                        lambda module=TH.BOT_MODULE:
                        TH.PollerCensus(None, "исполняемый файл не измерен у pid 601"))
    rep = TH.check(now=NOW, beacon_path=_beacon(tmp_path))
    assert _status_of(rep, "поллеры") == TH.UNKNOWN
    assert "601" in _detail_of(rep, "поллеры")


def test_the_declared_probe_count_matches_the_code(tmp_path, monkeypatch):
    """`MAX_SYSTEM_PROBES_BEFORE_BEACON` — ОБЪЯВЛЕНИЕ, и оно сверяется с кодом.

    На нём стои́т допуск отметки из будущего (ADR-216). Добавь четвёртую пробу и не
    подними число — допуск станет просроченным МОЛЧА, и вернётся перезапуск живого
    долгожителя по обвинению «цикл не крутится». Проверяется и ПОТОЛОК (ни один
    прогон его не превышает), и ДОСТИЖИМОСТЬ потолка (сцена с кандидатом берёт ровно
    три пробы) — иначе объявление можно было бы завысить и тест остался бы зелёным.
    """
    seen: list[int] = []

    def run(args):
        argv = tuple(args)
        seen.append(1)
        if argv[0] == "launchctl":
            return _R(f"4242\t0\t{TH.LABEL}\n")
        if "pid=,comm=" in argv:
            return _R(_LIVE_COMM)
        if "pid=,command=" in argv:
            return _R(_LIVE_COMMAND)
        return _R("01:00\n")

    def read_beacon(path=None):
        read_beacon.probes_before = len(seen)
        return json.loads(_beacon(tmp_path).read_text(encoding="utf-8"))

    monkeypatch.setattr(TH, "_run", run)
    monkeypatch.setattr(TH, "read_beacon", read_beacon)
    # Все три измерителя — НАСТОЯЩИЕ: вопрос теста именно в том, сколько раз они
    # спросят систему, и на заглушках он не измерял бы ничего.
    monkeypatch.setattr(TH, "poller_census", _REAL_POLLER_CENSUS)
    monkeypatch.setattr(TH, "launchd_pid", _REAL_LAUNCHD_PID)
    monkeypatch.setattr(TH, "process_age_s", _REAL_PROCESS_AGE_S)
    TH.check(now=NOW)
    assert read_beacon.probes_before == TH.MAX_SYSTEM_PROBES_BEFORE_BEACON, (
        f"проб до маячка {read_beacon.probes_before}, объявлено "
        f"{TH.MAX_SYSTEM_PROBES_BEFORE_BEACON}")


def test_a_self_healed_incident_is_not_shouted_as_broken():
    """Владелец жаловался на лишнюю ругань. Инцидент, который сторож УЖЕ починил и проверил,
    к моменту чтения не сломан — 🚨 на нём вводит в заблуждение и зовёт чинить починенное.

    Факты не прячутся: что ломалось и что сделано — остаётся в теле дословно.
    """
    rep = TH.Report(status=TH.CRITICAL, checked_at="")
    rep.add(TH.Finding("свежесть кода", TH.CRITICAL, "процесс старше кода"))
    rep.actions += ["перезапущен com.spa.telegram_bot", "починка подтверждена: маячок вернулся"]
    text = TH.alert_text(rep)
    assert "починил сам" in text
    assert "🚨" not in text
    assert "процесс старше кода" in text          # факт на месте
    assert "починка подтверждена" in text


def test_an_unhealed_break_is_still_shouted():
    """Контроль в обратную сторону: не починили — тревога остаётся тревогой."""
    rep = TH.Report(status=TH.CRITICAL, checked_at="")
    rep.add(TH.Finding("поллеры", TH.CRITICAL, "их два"))
    rep.actions += ["перезапуск ЗАБЛОКИРОВАН: сначала руками устранить — их два"]
    text = TH.alert_text(rep)
    assert "🚨" in text and "починил сам" not in text


def test_the_push_title_agrees_with_the_body(monkeypatch):
    """Замер 08.08 15:41: шапка кричала «🚨 сломан» НАД телом «починил сам».

    Шапку ставит `push_policy`, тело — сторож; знать про самоизлечение обязаны ОБА, иначе
    владелец видит противоречие в одном сообщении.
    """
    calls = []
    monkeypatch.setattr("spa_core.telegram.push_policy.push_critical",
                        lambda k, sev, title, body="", **kw: calls.append((title, body)) or True)
    rep = TH.Report(status=TH.CRITICAL, checked_at="")
    rep.add(TH.Finding("свежесть кода", TH.CRITICAL, "процесс старше кода"))
    rep.actions += ["перезапущен", "починка подтверждена: маячок вернулся"]
    TH.notify(rep)

    (title, body) = calls[0]
    assert "починил сам" in title
    assert "сломан" not in title.replace("было сломано", "")
    # тело не повторяет шапку
    assert "🔧 <b>" not in body


def test_body_has_no_duplicate_head_when_push_policy_supplies_one():
    """Две шапки подряд — неряшливость на глазах у владельца, а не подробность."""
    rep = TH.Report(status=TH.OK, checked_at="")
    assert "Телеграм-бот работает" not in TH.alert_text(rep, with_head=False)
    assert "Телеграм-бот работает" in TH.alert_text(rep)


def test_the_probers_scene_actually_reaches_this_door(monkeypatch):
    """Положительный контроль НАХОДКИ №1 ADR-1189: сцена прибора доходит до опознания.

    Прибор ADR-1032/1188 отдаёт двери текст `ps`. Пока дверь спрашивала ОДИН формат,
    одного текста хватало; с двумя форматами сцена обязана отвечать на ОБА вопроса об
    ОДНОМ мире. Отдай текст argv на оба — и в колонку `comm` попадёт вся командная
    строка, вердикт выйдет ПУСТЫМ на любом субъекте, и прибор честно скажет «сцена до
    опознания НЕ ДОХОДИТ», то есть население класса станет НЕ ИЗМЕРЕННЫМ вместо
    «не член». Этот тест краснеет, если `_d7_comm_column` перестанет выводить колонку.
    """
    from spa_core.tests import _ps_column_width as pscw

    # Прибор зовёт дверь через `th.poller_pids` → настоящую перепись: автофикстуру
    # здесь надо СНЯТЬ, иначе тест мерил бы заглушку `[4242]` (та же находка №3).
    monkeypatch.setattr(TH, "poller_census", _REAL_POLLER_CENSUS)
    door = next(d for d in pscw.DOORS
                if d.path == "spa_core/monitoring/telegram_health.py"
                and d.fmt == "pid=,command=")
    verdict = door.verdict(door.frozen[0])
    assert verdict, ("сцена прибора не доходит до опознания: на НАСТОЯЩЕМ субъекте "
                     f"дверь объявила {verdict!r} — мерить класс нечем")
    assert verdict == [28279], verdict
