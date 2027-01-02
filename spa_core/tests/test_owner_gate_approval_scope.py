# LLM_FORBIDDEN
"""Одобрение владельца обязано что-то РАЗРЕШАТЬ.

Механизм обхода owner-gate состоит из трёх частей, и он работает только если целы все три:

1. `check_owner_gate._approved_scope` находит карточку по трейлеру `Owner-Approved:`
   (опечатка `card_type=` вместо `tracker_type=` — починена 2026-08-08);
2. `_parse_approves` читает `approves:` как СПИСОК путей (плоский frontmatter —
   починено там же);
3. **карточку с полем `approves:` кто-то создаёт.**

Третьей части не было. `safe_site_push._route_to_owner_card` поле не писал, поэтому
карточка, даже переведённая владельцем в `owner-done`, снимала НОЛЬ нарушений: scope
пустой ⇒ ветка обхода не выполняется вовсе. Владельцу при этом обещано обратное —
и в теле карточки, и в `docs/OWNER_GATE.md`.

Замер 2026-08-09 (цикл #171): владелец одобрил правку `packages.astro` в 22:00Z
(вариант 1, telegram) — исполнить одобрение штатным путём было НЕЧЕМ.

Каждый тест ниже — положительный контроль: снимаем починку, тест краснеет.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from spa_core.owner_queue import queue as ownq  # noqa: E402


def _load_safe_site_push():
    """Грузим по ПУТИ: scripts/ не пакет, обычный импорт его не видит."""
    path = _REPO_ROOT / "scripts" / "safe_site_push.py"
    spec = importlib.util.spec_from_file_location("safe_site_push_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _load_owner_gate():
    path = _REPO_ROOT / "scripts" / "check_owner_gate.py"
    spec = importlib.util.spec_from_file_location("check_owner_gate_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_FLAGGED = "landing/src/pages/packages.astro"


def _report(files=(_FLAGGED,)):
    return {
        "violations": [
            {"file": f, "line": 48, "klass": "E", "rule": "honesty.token.removed",
             "matched_text": "status_en: 'RESEARCH · refused for live (by design)'"}
            for f in files
        ]
    }


_REAL_SUBPROCESS_RUN = subprocess.run


def _is_owner_notify(cmd) -> bool:
    """Команда запуска `scripts/orchestrator_queue.py notify <карточка>`."""
    parts = [str(c) for c in cmd] if isinstance(cmd, (list, tuple)) else [str(cmd)]
    return any("orchestrator_queue" in c for c in parts)


@pytest.fixture(autouse=True)
def notify_calls(monkeypatch):
    """Ни один тест файла не запускает НАСТОЯЩИЙ процесс уведомления владельца.

    Замер 2027-01-02: `_route_to_owner_card`, создав карточку, зовёт ПОДПРОЦЕССОМ
    `scripts/orchestrator_queue.py notify <карточка>`. Сторож Telegram из conftest
    перехватывает `urlopen` только ВНУТРИ процесса pytest — на дочерний процесс он не
    действует. Этот файл запуск не перекрывал, и каждый прогон слал владельцу
    настоящее «🧑‍⚖️ Нужно твоё решение… Сайт: packages.astro…» про карточку из
    временного трекера, которой в очереди владельца нет.

    Перекрытие — autouse и на уровне модуля `subprocess`: скрипт грузится заново в
    каждом тесте (`_load_safe_site_push`), патч атрибута конкретного объекта модуля
    до загрузки поставить нельзя. Команда уведомления записывается и НЕ исполняется;
    всё прочее идёт в настоящий `subprocess.run`.
    """
    calls: list[list[str]] = []

    def guarded_run(cmd, *args, **kwargs):
        if _is_owner_notify(cmd):
            calls.append([str(c) for c in cmd])
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return _REAL_SUBPROCESS_RUN(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", guarded_run)
    return calls


@pytest.fixture()
def tracker(tmp_path, monkeypatch):
    """Изолированный трекер: настоящие карточки, но не в очереди владельца.

    Подменяем АТРИБУТ уже импортированного модуля, а не `SPA_TRACKER_DIR`.
    `TRACKER_DIR` читается из окружения на уровне модуля, то есть замерзает при
    первом импорте; путь через env потребовал бы выбрасывать модуль из кэша, а
    это ломает соседей — `test_safe_site_push.py` держит ССЫЛКУ на объект модуля
    (`from spa_core.owner_queue import queue as ownq`) и патчит его же атрибут.
    Переимпорт подсовывает другой объект, и патч соседа молча перестаёт
    действовать: свой набор зелёный, а роняет он чужой файл — и только при
    определённом порядке. Проверено в обе стороны (см. тест ниже).
    """
    d = tmp_path / "tracker"
    d.mkdir()
    monkeypatch.setattr(ownq, "TRACKER_DIR", d)
    return d


def _created_card(tracker_dir: Path) -> Path:
    cards = sorted(tracker_dir.glob("owner-decision-*.md"))
    assert cards, "safe_site_push обязан создать карточку owner-decision"
    return cards[-1]


# ── 1. поле вообще появляется ───────────────────────────────────────────────
def test_card_carries_approves_scope(tracker):
    """Без `approves:` одобрение владельца не разрешает ничего."""
    ssp = _load_safe_site_push()
    ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
    text = _created_card(tracker).read_text(encoding="utf-8")
    assert "approves:" in text, "карточка обязана нести scope одобрения"
    assert _FLAGGED in text.split("---")[1], "scope обязан быть во frontmatter, не только в теле"


# ── 2. путь repo-relative, а не абсолютный ──────────────────────────────────
def test_approves_is_repo_relative_not_absolute(tracker):
    """Абсолютный путь не совпал бы НИ С ОДНИМ нарушением — одобрение вхолостую.

    Гейт сообщает нарушения repo-relative; `--files` приходят абсолютными.
    Это ровно тот класс, где всё «работает», но не совпадает ни разу.
    """
    ssp = _load_safe_site_push()
    ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
    fm = _created_card(tracker).read_text(encoding="utf-8").split("---")[1]
    approves = [ln for ln in fm.splitlines() if ln.startswith("approves:")][0]
    assert str(_REPO_ROOT) not in approves, f"абсолютный путь в scope: {approves}"
    assert _FLAGGED in approves


# ── 3. round-trip через настоящий парсер очереди ────────────────────────────
def test_approves_round_trips_through_queue_parser(tracker):
    """Записали одним модулем — читает другой. Скобки/кавычки ломали бы совпадение."""
    ssp = _load_safe_site_push()
    ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
    gate = _load_owner_gate()
    from spa_core.owner_queue.queue import load_card  # type: ignore

    card = load_card(str(_created_card(tracker)))
    # `Card` держит прочие ключи frontmatter в `fields` — атрибута `frontmatter`
    # у него нет; чтение несуществующего поля и было третьей поломкой обхода.
    assert not hasattr(card, "frontmatter"), (
        "у Card появился `frontmatter` — сверить с _approved_scope, "
        "иначе поля снова разойдутся молча"
    )
    parsed = gate._parse_approves((card.fields or {}).get("approves"))
    assert parsed == [_FLAGGED], f"scope прочитан как {parsed!r}"


def test_scope_is_the_same_from_any_working_directory(tracker, tmp_path, monkeypatch):
    """Положительный контроль аварии CI 14.08: scope не имеет права зависеть от cwd.

    Нарушения приходят от гейта УЖЕ repo-relative. Пока относительный путь домножался
    на текущий каталог, прогон из `spa_core/` писал в карточку
    `spa_core/landing/src/pages/packages.astro` — путь, не совпадающий ни с одним
    нарушением. Одобрение владельца при этом снова разрешало бы НОЛЬ файлов, молча:
    третий рецидив одного и того же класса (2026-08-08 опечатка, разбор списка, и вот
    форма пути). У автономной сессии рабочий каталог произвольный, значит это не только
    про CI.

    Мерим ЭФФЕКТ: одна и та же правка из ДВУХ разных каталогов даёт один scope.
    """
    ssp = _load_safe_site_push()
    gate = _load_owner_gate()
    from spa_core.owner_queue.queue import load_card  # type: ignore

    elsewhere = tmp_path / "совсем-другой-каталог"
    elsewhere.mkdir()

    def _scope_from(cwd: Path, slot: str) -> list[str]:
        # СВОЙ трекер на каждый замер: `create_card` дедуплицирует по заголовку+телу,
        # и три вызова подряд вернули бы ОДНУ карточку — тест сравнивал бы её саму с
        # собой и зеленел бы при любой поломке (проверено мутацией).
        d = tmp_path / f"tracker-{slot}"
        d.mkdir()
        monkeypatch.setattr(ownq, "TRACKER_DIR", d)
        monkeypatch.chdir(cwd)
        # нарушение repo-relative — ровно в той форме, в какой его отдаёт гейт
        ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
        card = load_card(str(_created_card(d)))
        return gate._parse_approves((card.fields or {}).get("approves"))

    from_root = _scope_from(_REPO_ROOT, "root")
    from_subdir = _scope_from(_REPO_ROOT / "spa_core", "subdir")
    from_outside = _scope_from(elsewhere, "outside")

    assert from_root == [_FLAGGED]
    assert from_subdir == from_root, f"scope уехал вместе с cwd: {from_subdir!r}"
    assert from_outside == from_root, f"scope уехал вместе с cwd: {from_outside!r}"


# ── 4. сквозной путь: обход открывается ТОЛЬКО на owner-done ────────────────
def _rewrite_status(card: Path, status: str) -> None:
    text = card.read_text(encoding="utf-8")
    head, rest = text.split("---", 2)[1], text.split("---", 2)[2]
    head = "\n".join(
        (f"status: {status}" if ln.startswith("status:") else ln) for ln in head.splitlines()
    )
    card.write_text(f"---{head}\n---{rest}", encoding="utf-8")


@pytest.mark.parametrize(
    "status,expect_bypass",
    [("owner-done", True), ("needs-owner", False), ("ingested", False)],
)
def test_bypass_only_for_owner_done(tracker, status, expect_bypass):
    """Обе стороны: одобрено — нарушение снято; не одобрено — по-прежнему заперто."""
    ssp = _load_safe_site_push()
    ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
    card = _created_card(tracker)
    _rewrite_status(card, status)

    gate = _load_owner_gate()
    scope = gate._approved_scope(f"fix\n\nOwner-Approved: {card.stem}", _REPO_ROOT)
    if expect_bypass:
        assert scope is not None, "owner-done карточка обязана давать scope"
        assert scope["approves"] == [_FLAGGED]
    else:
        assert scope is None, f"статус {status!r} НЕ должен открывать обход"


def test_trailer_accepts_the_id_the_gate_itself_generates(tracker):
    """Производитель и потребитель идентификатора обязаны совпадать.

    Гейт заводит карточки `owner-decision-…`, а шаблон трейлера принимал только
    `own-…`/`Q-OWN-…`. Ни одна МАШИННАЯ карточка не могла быть предъявлена как
    одобрение — при том что именно их гейт и создаёт.
    """
    gate = _load_owner_gate()
    ssp = _load_safe_site_push()
    ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
    card = _created_card(tracker)
    assert card.stem.startswith("owner-decision-"), "изменилась схема имён — сверить шаблон"
    _rewrite_status(card, "owner-done")
    scope = gate._approved_scope(f"fix\n\nOwner-Approved: {card.stem}", _REPO_ROOT)
    assert scope is not None, f"трейлер не принял собственный id гейта: {card.stem}"
    assert scope["card"].lower() == card.stem.lower()


def test_unknown_card_id_never_bypasses(tracker):
    """Расширение шаблона не должно открывать обход выдуманной карточке."""
    gate = _load_owner_gate()
    assert gate._approved_scope("fix\n\nOwner-Approved: owner-decision-net-takoi", _REPO_ROOT) is None
    assert gate._approved_scope("fix\n\nOwner-Approved: own-99-vydumka", _REPO_ROOT) is None
    assert gate._approved_scope("fix (без трейлера вовсе)", _REPO_ROOT) is None


# ── 5. нет нарушений ⇒ нет scope (fail-CLOSED) ──────────────────────────────
def test_no_violations_means_no_card_and_no_scope(tracker):
    """Пустой перечень не превращается ни в разрешение, ни в вопрос о ничём.

    ПРЕЖНЯЯ РЕДАКЦИЯ этого теста ждала, что карточка СОЗДАСТСЯ, лишь бы в ней не
    было поля ``approves:``. Продукт с тех пор пошёл ДАЛЬШЕ и перестал создавать
    карточку вовсе: `safe_site_push._route_to_owner_card` (докстринг, строка 307)
    объявляет это прямо — «нарушений нет ⇒ scope пуст ⇒ карточка НЕ создаётся
    (fail-CLOSED)», и называет замер, ради которого так сделано: настоящая
    карточка `owner-decision-sait-pravka-…`, у которой кнопка «Одобрить» не
    разрешала ничего.

    Документированный контракт (`docs/OWNER_GATE.md:24`) требует карточку ТОЛЬКО
    при вердикте gated: «gated → создаёт карточку needs-owner + notify, НЕ пушит;
    error → fail-closed». Пустой карточки не требует ни одна строка контракта.

    Поэтому тест переписан на ИНВАРИАНТ, а не на артефакт, и утверждает теперь
    строго больше прежнего:
      1. пустого разрешения нет (как и раньше);
      2. владельца не спрашивают ни о чём (новое);
      3. путь не считается разрешённым — функция возвращает False (новое).
    Ослабления нет: ни одна проверка не снята, добавлены две.
    Контроль в обратную сторону — в `test_real_gated_scope_still_creates_the_card`.
    """
    ssp = _load_safe_site_push()
    created = ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)],
                                       {"violations": []}, "msg")
    assert created is False, "пустой охват обязан быть отказом, а не молчаливым успехом"
    cards = sorted(Path(tracker).glob("owner-decision-*.md")) + \
        sorted(Path(tracker).glob("own-*.md"))
    assert cards == [], ("владельца спросили о ничём: карточка создана при пустом "
                         f"перечне нарушений — {[c.name for c in cards]}")


def test_real_gated_scope_still_creates_the_card(tracker):
    """ОТРИЦАТЕЛЬНЫЙ КОНТРОЛЬ к предыдущему: настоящий охват путь НЕ теряет.

    Без него «карточки нет» было бы неотличимо от «карточки не создаются никогда»,
    то есть от тихо сломанного owner-gate. Здесь нарушение настоящее, и карточка
    обязана появиться, нести ``approves:`` и покрывать РОВНО заблокированный файл.
    """
    ssp = _load_safe_site_push()
    created = ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
    assert created is True, "настоящее нарушение обязано родить карточку владельцу"
    fm = _created_card(tracker).read_text(encoding="utf-8").split("---")[1]
    approves = [ln for ln in fm.splitlines() if ln.startswith("approves:")]
    assert approves, "карточка при настоящем нарушении обязана нести approves:"
    assert _FLAGGED in approves[0]


# ── 6. одобряется РОВНО заблокированное, а не весь список --files ───────────
def test_scope_covers_only_flagged_files(tracker):
    """Чистый файл в той же пачке не должен получать одобрение заодно."""
    ssp = _load_safe_site_push()
    clean = "landing/src/pages/faq.astro"
    ssp._route_to_owner_card(
        [str(_REPO_ROOT / _FLAGGED), str(_REPO_ROOT / clean)], _report(), "msg"
    )
    fm = _created_card(tracker).read_text(encoding="utf-8").split("---")[1]
    approves = [ln for ln in fm.splitlines() if ln.startswith("approves:")][0]
    assert _FLAGGED in approves
    assert clean not in approves, "одобрен файл, который гейт не блокировал"



# ── регрессия: карточка создаётся, а процесс уведомления НЕ запускается ──────────


def test_route_to_owner_card_does_not_spawn_real_notify(tracker, notify_calls):
    """Карточка создана во ВРЕМЕННОМ трекере; уведомление перехвачено ровно один раз
    и адресовано именно ей — полным путём, как требует `orchestrator_queue notify`."""
    ssp = _load_safe_site_push()
    assert ssp.subprocess.run is not _REAL_SUBPROCESS_RUN, (
        "скрипт видит настоящий subprocess.run — перекрытие не действует")
    assert ssp._route_to_owner_card([str(_REPO_ROOT / _FLAGGED)], _report(), "msg")
    card = _created_card(tracker)
    assert card.parent == tracker, "карточка создана вне временного трекера"
    assert len(notify_calls) == 1, f"ожидался один перехваченный notify: {notify_calls}"
    assert notify_calls[0][-2:] == ["notify", str(card)]


def test_no_test_in_this_file_can_reach_real_notify():
    """Сторож действует и без фикстуры `tracker`: он autouse, а не по запросу."""
    done = subprocess.run([sys.executable, "scripts/orchestrator_queue.py", "notify", "x.md"])
    assert done.returncode == 0 and done.args[-1] == "x.md"
    assert subprocess.run is not _REAL_SUBPROCESS_RUN
