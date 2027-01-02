#!/usr/bin/env python3
# LLM_FORBIDDEN
"""safe_site_push — the ONLY sanctioned path for the autonomous orchestrator to push
site (landing/) changes to live earn-defi.com.

Owner-approved 2026-07-15 (ADR-OWN-2026-07-autoship): full autonomous auto-ship of SAFE
site changes; OWNER-GATED classes (yield numbers / tier naming / SPA expansion / legal /
solicitation / honesty-token removal) route to a needs-owner card and never auto-ship.

Flow:
  0. If the shelf of site numbers is among the targets, run the PUBLICATION gate first
     (scripts/verify_publication.py, ADR-630). That gate declares THREE outcomes and this
     reader now keeps all three apart (ADR-869, inv. #17): PASS (0) → carry on · FAIL (1,
     named findings) → needs-owner card + exit 2 · NOT MEASURED (2, an input or the gate
     itself did not answer) → fail CLOSED, do NOT ask the owner (nothing to approve),
     exit 1. Until 2026-10-30 the last two shared exit 2 and both opened an owner card,
     so "the gate refused" and "the gate never answered" were one answer, and the owner
     was asked to sign off on a shelf nobody had checked.
  1. Run the owner-gate guard (scripts/check_owner_gate.py --diff-mode files) on the
     landing/ targets.
  2. CLEAN (exit 0) → set SPA_SITE_PUSH_VERIFIED=1 and delegate to push_to_github_batch.py
     (one commit). The raw push tools honour that marker and allow the push.
  3. GATED (exit 2 AND this run's report names the gated files) → do NOT push. Open a
     `needs-owner` card summarising the blocked change + violations, notify the owner,
     exit 2. The orchestrator continues other work.
  4. Guard ERROR (exit 1, or exit 2 whose report names NO gated file) → fail CLOSED: do NOT
     push, do NOT ask the owner (there is nothing to approve), exit 1.

Why the verdict is read from a per-invocation report and not from the exit code alone
(measured on the card `owner-decision-sait-pravka-…`, forwarded by the owner on 16.09):
the card's title said «правка» instead of a file name and its `approves:` was EMPTY — so
the owner's «Одобрить» would have authorised nothing. `approves` is built from the
report's violations; the report used to be the SHARED `data/owner_gate_check.json`, written
by every guard run in the tree (site-custodian deploy, push interlock, sibling session),
and exit code 2 is ALSO what argparse returns on a usage error. Either door yields
"code 2 + a report with no violations" = a question to the owner about nothing.

Why a wrapper AND a hard interlock in the push tools: an LLM can forget to call this
wrapper. The deterministic interlock in push_to_github*.py (active only when
SPA_AUTONOMOUS=1) refuses any autonomous landing/ push that did not go through here.

Pure stdlib. Attended sessions may also use this wrapper; it just adds the guard +
card-routing around a normal push.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

_GUARD = _REPO_ROOT / "scripts" / "check_owner_gate.py"
_BATCH = _REPO_ROOT / "push_to_github_batch.py"


def _run_guard(site_files: list[str], message: str) -> tuple[int, dict]:
    """Run the guard on the given files; return (exit_code, report_dict).

    The report is read from a file that ONLY this invocation names (`--report-path` into a
    fresh temp dir), never from the shared `data/owner_gate_check.json`. The shared file is
    still written (`--report`) as the human-visible "last verdict", but it is exactly that —
    last, by whoever wrote it. `{}` comes back when the guard did not write our file (an
    older guard without the flag exits 1 on it; a crash writes nothing): the caller treats
    "no report" as "no verdict", fail-CLOSED.
    """
    import shutil
    import tempfile

    own_dir = tempfile.mkdtemp(prefix="owner_gate_verdict_")
    own_report = Path(own_dir) / "owner_gate_check.json"
    cmd = [
        sys.executable, str(_GUARD),
        "--diff-mode", "files", "--files", *site_files,
        "--commit-message", message or "", "--report",
        "--report-path", str(own_report),
    ]
    report: dict = {}
    try:
        rc = subprocess.run(cmd, cwd=str(_REPO_ROOT)).returncode
        try:
            loaded = json.loads(own_report.read_text(encoding="utf-8"))
            report = loaded if isinstance(loaded, dict) else {}
        except Exception:  # noqa: BLE001 — absent/unreadable ⇒ no verdict, decided by caller
            report = {}
    finally:
        shutil.rmtree(own_dir, ignore_errors=True)
    return rc, report


def _gated_files(report: dict) -> list[str]:
    """Repo-relative files the report's violations name — the ONLY legitimate `approves:` scope.

    Empty ⇒ there is nothing an owner could approve, whatever the exit code said.
    """
    violations = report.get("violations") if isinstance(report, dict) else None
    if not isinstance(violations, list):
        return []
    return sorted({_rel(str(v.get("file"))) for v in violations
                   if isinstance(v, dict) and v.get("file")})


def _violations_fingerprint(violations: list) -> str:
    """Стабильный отпечаток НАБОРА нарушений: файл + правило, отсортировано.

    Порядок и текст совпадения намеренно не участвуют: линтер может выдать те же нарушения
    в другом порядке, а `matched_text` меняется от правки к правке внутри той же области —
    и то, и другое породило бы «новый инцидент» там, где решение владельцу нужно одно.
    """
    import hashlib

    parts = sorted(f"{v.get('file')}|{v.get('rule')}" for v in violations)
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:12]


def _open_card_with_fingerprint(fingerprint: str):
    """Открытая (`needs-owner`) карточка с тем же отпечатком, если она есть.

    Никогда не бросает: сбой поиска не имеет права ПОДАВИТЬ карточку — в сомнении карточка
    создаётся (лучше лишняя, чем потерянное решение владельца).
    """
    try:
        from spa_core.owner_queue.queue import list_cards  # type: ignore

        for card in list_cards(tracker_type="owner-decision", status="needs-owner"):
            if f"owner-gate-fingerprint: {fingerprint}" in (card.body or ""):
                # A7: отменённый запрос открытым не считается, даже если переход статуса
                # оборвался и карточка ещё стоит в `needs-owner`: новый кандидат обязан
                # получить СВОЮ карточку, а не молчание из-за чужой отменённой.
                if _request_cancelled(card.path):
                    continue
                return card.path
    except Exception:  # noqa: BLE001
        return None
    return None


def _request_cancelled(card_path) -> bool:
    """Запрос этой карточки отменён (A7)? Сбой чтения ⇒ «не отменён»: прежнее поведение дедупа."""
    try:
        from spa_core.owner_queue.request_cancel import is_cancelled  # type: ignore

        return bool(is_cancelled(Path(card_path).read_text(encoding="utf-8", errors="replace")))
    except Exception:  # noqa: BLE001
        return False


def _cancel_request_main(argv: list) -> int:
    """`--cancel-request <карточка> --reason <код> --evidence <что измерено>` (A7).

    Отдельная ветка ДО обычного разбора аргументов: отмена ничего не публикует, не зовёт
    owner-гейт и никому не пишет. Коды: 0 — отменён или уже был отменён; 2 — отказ.
    """
    import datetime as _dt

    ap = argparse.ArgumentParser(description="Cancel an owner request whose candidate is gone (A7).")
    ap.add_argument("--cancel-request", required=True, metavar="CARD")
    ap.add_argument("--reason", required=True)
    ap.add_argument("--evidence", default="")
    ap.add_argument("--by", default="orchestrator")
    args = ap.parse_args(argv)
    try:
        from spa_core.owner_queue.request_cancel import CancelRefused, cancel_request  # type: ignore
    except Exception as exc:  # noqa: BLE001
        print(f"safe_site_push: cancel NOT done — {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    try:
        done = cancel_request(args.cancel_request, reason=args.reason, evidence=args.evidence,
                              cancelled_by=args.by, now=_dt.datetime.now(_dt.timezone.utc))
    except CancelRefused as exc:
        print(f"safe_site_push: cancel REFUSED — {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 — отказ статуса и прочее: назвать, а не проглотить
        print(f"safe_site_push: cancel NOT done — {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print("safe_site_push: request cancelled" if done
          else "safe_site_push: request was already cancelled — nothing changed")
    return 0


# ── Персистентный дедуп УВЕДОМЛЕНИЙ (спам владельцу, замер 21.08.2026) ─────────
#
# `_open_card_with_fingerprint` смотрит в трекер ЗАПУСКАЮЩЕГО дерева
# (`queue.TRACKER_DIR` = `<repo>/nimbalyst-local/tracker`). Автономный оркестратор
# бежит КАЖДЫЙ цикл в свежем worktree, где карточки прошлого цикла нет, а сама
# карточка на `origin` не возится (автосинк не тянет `nimbalyst-local/tracker/`,
# урок #193/#270). Поэтому worktree-проверка НИКОГДА не находит прежнюю карточку —
# и тот же owner-gated вопрос заводился и УВЕДОМЛЯЛСЯ владельцу каждый цикл. Окно
# анти-шторма в 30 минут (`telegram_client.DUPLICATE_WINDOW_S`) не спасает: циклы
# разнесены дальше, и каждый проходит окно как «новое» сообщение.
#
# Лечится тем, что «мы уже спросили владельца про ЭТОТ набор нарушений» пишется в
# ЖИВОЙ data-каталог (`live_data_dir`), а не в дерево запуска — и переживает смену
# worktree. Отпечаток набора нарушений стабилен между циклами, поэтому он и есть
# ключ. НЕ подавление: owner-gate по-прежнему НЕ пускает правку в live; тише
# становится только повтор ОДНОГО И ТОГО ЖЕ вопроса. Пропущенный вопрос всё равно
# виден: непрерывный сторож `owner_decision_pending` держит открытые вопросы
# владельца в отчёте (ежечасно, шаг 0-офис), а долгий откат ниже страхует от
# потерянного первого сообщения.
_NOTIFY_LEDGER_NAME = "owner_gate_notify_ledger.json"

#: Как долго один и тот же owner-gated вопрос НЕ переспрашивается у владельца. Не
#: «никогда»: первое сообщение могло не дойти (сеть), и раз в сутки напомнить —
#: это не спам. Переопределяется env для тестов.
_RENOTIFY_COOLDOWN_H = float(os.environ.get("SPA_OWNER_GATE_RENOTIFY_H", "24") or 24)


def _ledger_disabled() -> bool:
    """Под pytest реестр выключен, если тест явно не попросил обратного.

    Тот же приём, что у `telegram_client._record_history`: живой реестр лежит в
    `live_data_dir`, и без этого прогон тестов либо читал бы чужое состояние, либо
    писал бы файл в рабочее дерево. Тест, которому реестр НУЖЕН, ставит
    `SPA_OWNER_GATE_LEDGER_TEST=1` и указывает путь через `SPA_OWNER_GATE_LEDGER`.
    """
    return bool(os.environ.get("PYTEST_CURRENT_TEST")) and not os.environ.get(
        "SPA_OWNER_GATE_LEDGER_TEST"
    )


def _ledger_path() -> Path:
    override = os.environ.get("SPA_OWNER_GATE_LEDGER")
    if override:
        return Path(override)
    from spa_core.utils.live_paths import live_data_dir

    return live_data_dir(_REPO_ROOT) / _NOTIFY_LEDGER_NAME


def _recently_notified(fingerprint: str, *, now=None):
    """(skip, last_iso): уведомляли ли уже про ЭТОТ набор нарушений в окне отката.

    Fail-OPEN намеренно и ровно в эту сторону: нечитаемый/битый реестр НЕ имеет
    права ПОДАВИТЬ вопрос владельцу — в сомнении уведомляем (лучше лишний повтор,
    чем потерянное решение). Подавляет только ЯВНАЯ свежая запись.
    """
    if _ledger_disabled():
        return False, None
    import datetime as _dt

    now = now or _dt.datetime.now(_dt.timezone.utc)
    try:
        doc = json.loads(_ledger_path().read_text(encoding="utf-8"))
        rec = (doc.get("fingerprints") or {}).get(fingerprint)
    except Exception:  # noqa: BLE001 — нет/битый реестр ⇒ считаем «не уведомляли»
        return False, None
    if not isinstance(rec, dict):
        return False, None
    ts = rec.get("notified_at")
    try:
        last = _dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if last.tzinfo is None:
            last = last.replace(tzinfo=_dt.timezone.utc)
    except Exception:  # noqa: BLE001 — неразборчивая отметка ⇒ уведомляем
        return False, None
    age_h = (now - last).total_seconds() / 3600.0
    return (0 <= age_h < _RENOTIFY_COOLDOWN_H), ts


def _record_notified(fingerprint: str, *, now=None) -> None:
    """Запомнить, что владельца про ЭТОТ набор нарушений уже уведомили. Не бросает.

    Записи старше двойного окла отката подрезаются — реестр не растёт бесконечно.
    """
    if _ledger_disabled():
        return
    import datetime as _dt

    now = now or _dt.datetime.now(_dt.timezone.utc)
    path = _ledger_path()
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            doc = {}
    except Exception:  # noqa: BLE001
        doc = {}
    fps = doc.get("fingerprints")
    if not isinstance(fps, dict):
        fps = {}
    fps[fingerprint] = {"notified_at": now.isoformat()}
    # Подрезка: держим только записи в пределах 2× окна отката.
    cutoff = now - _dt.timedelta(hours=_RENOTIFY_COOLDOWN_H * 2)
    kept = {}
    for fp, rec in fps.items():
        if not isinstance(rec, dict):
            continue
        try:
            t = _dt.datetime.fromisoformat(str(rec.get("notified_at")).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=_dt.timezone.utc)
        except Exception:  # noqa: BLE001 — неразборчивую отметку не держим
            continue
        if t >= cutoff:
            kept[fp] = rec
    out = {"schema_version": 1, "source": "safe_site_push",
           "updated_at": now.isoformat(), "fingerprints": kept}
    try:
        from spa_core.utils.atomic import atomic_save

        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_save(out, str(path))
    except Exception as exc:  # noqa: BLE001 — учёт не важнее доставки
        print(f"safe_site_push: notify-ledger write failed ({exc})", file=sys.stderr)


def _rel(path: str) -> str:
    """Repo-relative POSIX path. The gate reports violations by repo-relative path
    (`landing/src/pages/x.astro`), while `--files` may arrive absolute; an `approves:`
    scope written in absolute form would never match a single violation and the
    owner's approval would silently authorise NOTHING (fail-OPEN by form).

    Относительный путь разрешается ОТ КОРНЯ РЕПО, а не от cwd. Замер 14.08 (CI гоняет
    тесты как `cd spa_core && pytest tests/`): вход `landing/src/pages/packages.astro`
    уже repo-relative, `os.path.abspath` домножал его на текущий каталог, и в карточку
    уезжал scope `spa_core/landing/…` — не совпадающий НИ С ОДНИМ нарушением. То есть
    ровно тот отказ, от которого эта функция и написана, только с другой стороны:
    одобрение владельца снова разрешало бы НОЛЬ файлов, и снова молча. Рабочий каталог
    у автономной сессии произвольный (worktree, каталог агента), так что в проде это
    не гипотетика."""
    try:
        raw = os.fspath(path)
        absolute = raw if os.path.isabs(raw) else os.path.join(str(_REPO_ROOT), raw)
        return os.path.relpath(os.path.normpath(absolute), str(_REPO_ROOT)).replace("\\", "/")
    except Exception:  # noqa: BLE001 — вне дерева: отдаём как есть, совпадения не будет
        return str(path).replace("\\", "/")


def _card_title(blocked: list[str]) -> str:
    """Заголовок карточки, РАЗЛИЧАЮЩИЙ два разных вопроса владельцу.

    Раньше заголовок был одной константой на все случаи. Цена этого замерена 09.08
    (карточка `inbox-statusy-kartochek-vladeltsa-perepisalis`): три карточки owner-gate
    с ДОСЛОВНО одинаковым заголовком, и живой вопрос владельцу закрылся сам, пока ответ
    по такому же заголовку лежал в соседней. Неотличимые заголовки — это условие ошибки:
    и человек в очереди, и любой сопоставитель обязаны видеть, о какой правке речь.

    Различает файл, а не время: два вопроса про ОДНУ правку обязаны остаться одним
    вопросом (дедуп `create_card` по заголовку+телу), иначе владелец снова получит
    поток одинаковых уведомлений.
    """
    head = Path(blocked[0]).name if blocked else "правка"
    more = f" и ещё {len(blocked) - 1}" if len(blocked) > 1 else ""
    return (f"Сайт: {head}{more} — автономная правка задела owner-gated область, "
            f"нужно решение")



# ── ЦЕНА ОТКАЗА: рекомендация обязана знать, чего стои́т совет ────────────────
#
# «Отклонить (рекомендую)» стояло в этом генераторе КОНСТАНТОЙ — один и тот же
# совет печатался и там, где отказ не стои́т ничего, и там, где он ЗАМОРАЖИВАЕТ
# публичные числа. Цена этого ИЗМЕРЕНА 2026-11-06 (цикл #1045): живая страница
# `/track-record/` несла `as of 2026-10-21` (383 ч) и 120 дней трека; витрина,
# собранная прибором 29.10, ждала ответа СЕДЬМОЙ день; сторож
# `com.spa.site_freshness` выходил кодом 1 каждые шесть часов и причину называл
# ВЕРНО — `SHELF_NOT_DELIVERED`. Владелец при этом читал в карточке, что при
# отказе «owner-gated поверхность остаётся неизменной»: описание, в котором цены
# нет ВОВСЕ, причём в обе стороны — ни «отказ бесплатен», ни «отказ стои́т вот
# столько» из него не следует.
#
# Это НЕ про то, какое решение верно: публичные числа — предмет №2 границы
# ADR-285 и остаются за владельцем целиком. Это про то, что КАРТОЧКА обязана
# нести измеренную цену варианта, а рекомендация без измеренной цены есть
# угадывание и печататься не имеет права.
#
# Операнд берётся у НЕЗАВИСИМОГО сторожа (`data/site_freshness_report.json`,
# ADR-YL-011), а не считается здесь заново: сторож этот вопрос уже меряет, и
# вторая копия замера разошлась бы с первой — ровно класс «одно имя — один
# объект». Порог свежести отчёта тоже не выбирается здесь: он берётся из ДОМА,
# где конституция его объявила (`architecture/manifest.json`, 13 ч у
# `com.spa.site_freshness`), единственной дверью
# `rebalance_cost_evidence.declared_slo_hours`. Свой литерал рядом был бы вторым
# домом порога — тот самый класс «два срока», который шаг 0-офис печатает
# находкой каждый цикл.

#: Витрина чисел сайта — адрес, по которому «отказ» перестаёт быть бесплатным
#: (ADR-357 п. 5, ADR-630: ОДИН адрес чтения, такт публикации НЕДЕЛЬНЫЙ).
_SHELF_REL = "landing/src/data/site_numbers.json"

#: Отчёт независимого сторожа публикации — операнд цены.
_FRESHNESS_REL = "data/site_freshness_report.json"


def _price_of_refusing(approves: list, *, root=None,
                       now=None) -> tuple:
    """Цена ОТКАЗА для этой карточки: ``(исход, строки, рекомендация)``.

    **Рекомендация ``"approve"`` не возвращается НИКОГДА, и это жёстче прежнего
    поведения.** Первая редакция этой двери (цикл #1045) советовала «Одобрить»
    там, где отказ стои́т дорого, — и была поймана СОБСТВЕННЫМ сторожем
    `test_safe_site_push_card_options.py::test_the_safe_option_is_the_recommended_one`,
    написанным по инв. #8: карточка едет владельцу КНОПКАМИ, и совет «одобрить»
    значит, что owner-gated числа уезжают в публичный доступ ОДНИМ ТАПОМ с
    телефона — ровно то, ради чего гейт существует. Сторож был прав, редакция
    неверна; исправлено не ослаблением сторожа, а сужением контракта:
    ``recommend ∈ {"refuse", None}``.

    Исходов у ЦЕНЫ ровно три (инв. #17), и склеиться им нельзя:

    * ``"measured"`` — цена измерена и НЕ нулевая. Рекомендации **нет**:
      советовать «одобрить» запрещает инв. #8, а советовать «отклонить» значило
      бы советовать ту самую заморозку, которую цена и называет. Владелец
      получает ЧИСЛО и решает сам — предмет №2.
    * ``"measured_zero"`` — цена измерена и равна нулю ⇒ ``"refuse"``: теперь у
      безопасного совета есть ОПЕРАНД, а не привычка.
    * ``"unmeasured"`` — цены нет, и причина НАЗВАНА. Рекомендация зависит от
      ПРИЧИНЫ, и это не уловка: витрины в правке нет ⇒ отказ есть безопасное
      умолчание по инв. #8 и накапливающейся цены у такой правки не бывает ⇒
      ``"refuse"``. Витрина в правке ЕСТЬ, а операнд не прочитан ⇒ это ровно тот
      случай, который БЫВАЕТ дорогим, и советовать тут нечего ⇒ ``None``.

    Инв. #15 требует «варианты + рекомендация и почему». Там, где рекомендации
    нет, «почему» и есть названная причина её отсутствия — это честнее
    выдуманного совета и честнее молчания.
    """
    root = Path(root) if root is not None else _REPO_ROOT
    shelf_gated = any(_rel(f) == _SHELF_REL for f in approves)

    def _unmeasured(reason: str) -> tuple:
        """Витрина В ПРАВКЕ ЕСТЬ, а операнда нет — советовать нечего."""
        return ("unmeasured",
                ["- Цена отказа: **НЕ ИЗМЕРЕНО** — " + reason + ". Рекомендации "
                 "нет намеренно: это ровно тот случай, который БЫВАЕТ дорогим, "
                 "а совет без измеренной цены есть угадывание."],
                None)

    if not shelf_gated:
        # Безопасное умолчание, и у него есть ПРИЧИНА, а не привычка: разовая
        # правка страницы ничего не замораживает, поэтому накапливающейся цены
        # у отказа здесь не бывает, а инв. #8 держит owner-gated поверхность.
        return ("unmeasured",
                [f"- Цена отказа: **НЕ ИЗМЕРЕНО** — витрины чисел "
                 f"(`{_SHELF_REL}`) в этой правке нет, а накапливающуюся цену "
                 f"отказа эта дверь меряет только у неё.",
                 "- Рекомендация: **Отклонить** — не от замера, а по инварианту "
                 "#8: owner-gated поверхность не уезжает в live одним тапом. "
                 "Разовая правка страницы ничего не замораживает, поэтому "
                 "отказ здесь и есть безопасное умолчание."],
                "refuse")

    report_path = root / _FRESHNESS_REL
    try:
        doc = json.loads(report_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return _unmeasured("отчёта сторожа `" + _FRESHNESS_REL + "` нет в дереве")
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return _unmeasured("отчёт сторожа `" + _FRESHNESS_REL
                           + "` не прочитан: " + str(exc))

    try:
        from spa_core.utils.observation import observed, observed_number  # type: ignore
    except Exception as exc:  # noqa: BLE001
        return _unmeasured("честный читатель наблюдения не ввезён: " + str(exc))

    # Срок годности отчёта — из ДОМА объявления, а не литералом здесь.
    try:
        from spa_core.monitoring.rebalance_cost_evidence import (  # type: ignore
            declared_slo_hours)

        def _read(path: str):
            return json.loads(Path(path).read_text(encoding="utf-8"))

        slo_h, slo_prov = declared_slo_hours(str(root), _read, _FRESHNESS_REL)
    except Exception as exc:  # noqa: BLE001
        return _unmeasured("читатель объявленного срока не ответил: " + str(exc))
    if slo_h is None:
        return _unmeasured(
            "срок годности отчёта сторожа не объявлен либо оспорен ("
            + str(slo_prov) + ") — судить его свежесть нечем")

    stamp = observed(doc, "ts", kind=str)
    if stamp is None:
        return _unmeasured("у отчёта сторожа нет отметки `ts`")
    try:
        taken = _dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return _unmeasured("отметка отчёта сторожа не разбирается: " + repr(stamp))
    if taken.tzinfo is None:
        taken = taken.replace(tzinfo=_dt.timezone.utc)
    moment = now if isinstance(now, _dt.datetime) else _dt.datetime.now(_dt.timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=_dt.timezone.utc)
    age_h = (moment - taken).total_seconds() / 3600.0
    if age_h > slo_h:
        return _unmeasured(
            "отчёт сторожа снят %.1f ч назад при объявленных %g ч (%s) — это "
            "замер ДРУГОГО дня" % (age_h, slo_h, slo_prov))

    site_as_of = observed(doc, "site_as_of", kind=str)
    site_age_h = observed_number(doc, "site_as_of_age_h")
    overdue = observed_number(doc, "shelf_overdue_days")
    undelivered = observed(doc, "shelf_built_not_delivered", kind=bool)
    cadence_leg = observed(doc, "shelf_cadence_leg", kind=str)
    missing = [name for name, value in (
        ("site_as_of", site_as_of), ("site_as_of_age_h", site_age_h),
        ("shelf_overdue_days", overdue),
        ("shelf_built_not_delivered", undelivered),
    ) if value is None]
    if missing:
        return _unmeasured(
            "в отчёте сторожа нет наблюдения по " + ", ".join(missing))
    if cadence_leg != "measured":
        return _unmeasured(
            "сам сторож объявил такт витрины неизмеренным "
            "(`shelf_cadence_leg=" + repr(cadence_leg) + "`)")

    if not undelivered and overdue <= 0:
        return ("measured_zero",
                ["- Цена отказа: **ноль, и это измерено** — живая страница уже "
                 "несёт опубликованную витрину (`as of " + str(site_as_of)
                 + "`), и собранная витрина ничего нового не ждёт "
                 "(`shelf_overdue_days=%g`). Отказ посетителю не стои́т ничего."
                 % overdue,
                 "- Рекомендация: **Отклонить** — цена отказа измерена и равна "
                 "нулю."],
                "refuse")

    return ("measured",
            ["- Цена отказа **ИЗМЕРЕНА и НЕ нулевая**: посетитель продолжит "
             "читать витрину `as of %s` — это %.0f ч (%.1f дн) назад; собранная "
             "витрина просрочена сверх недельного такта на %g дн."
             % (site_as_of, site_age_h, site_age_h / 24.0, overdue),
             "- Это НЕ «поверхность остаётся неизменной»: относительно трека "
             "страница не стои́т на месте, а ОТСТАЁТ, и сторож "
             "`com.spa.site_freshness` будет выходить ненулевым кодом каждые "
             "шесть часов, пока ответа нет (`SHELF_NOT_DELIVERED`).",
             "- **Я не рекомендую здесь ни один вариант, и это решение, а не "
             "пропуск.** Советовать «одобрить» агенту запрещено инвариантом #8: "
             "карточка едет кнопками, и один тап отправил бы публичные числа в "
             "live. Советовать «отклонить» значило бы подсказывать ту самую "
             "заморозку на %.1f дн, которую цена выше и называет. Числа "
             "названы — решение твоё (предмет №2)." % (site_age_h / 24.0,),
             "- Предмет решения — именно перечисленные выше значения гейта: "
             "посмотри их, они и есть то, что остановлено."],
            None)


def _card_lines(site_files: list, violations: list, approves: list,
                message: str, extra_lines: "list | None" = None,
                *, root=None, now=None) -> list:
    """ТЕЛО карточки владельцу — чистой функцией, без трекера и без сети.

    Вынесено из `_route_to_owner_card` 2026-11-06 (цикл #1045, ADR-931) по
    замеру СВОЕГО ЖЕ контроля: проба, мерившая только дверь цены, пережила
    мутацию, возвращавшую `Отклонить (рекомендую)` в печатаемую строку
    варианта, — дверь отвечала верно, а владелец читал бы прежнюю константу.
    Предмет приёмки есть ТЕКСТ, который владелец читает, поэтому текст обязан
    быть доступен замеру отдельно от создания карточки и уведомления.
    """
    # ЦЕНА СЧИТАЕТСЯ ПЕРВОЙ: от неё зависит, несёт ли строка варианта пометку
    # «(рекомендую)». До 2026-11-06 пометка стояла КОНСТАНТОЙ — одинаково там,
    # где отказ бесплатен, и там, где он замораживает публичные числа на недели.
    # Теперь она ПРОИЗВОДНАЯ: пометка в строке нужна разбору (`parse_options`
    # ставит владельцу звезду у рекомендованной кнопки), поэтому совет обязан
    # жить ИМЕННО там, а не только в прозе ниже.
    price_outcome, price_lines, recommend = _price_of_refusing(
        approves, root=root, now=now)
    refuse_option = (
        "2. **Отклонить (рекомендую)** — оркестратор не трогает эту область; "
        "почему это безопасное умолчание, сказано ниже отдельной строкой."
        if recommend == "refuse" else
        "2. **Отклонить** — оркестратор не трогает эту область; что именно это "
        "стои́т, сказано ниже отдельной строкой.")
    lines = [
        "## Что случилось и почему это важно",
        "Автономный оркестратор хотел изменить публичный сайт, но правка задевает "
        "owner-gated область (числа доходности / нейминг тиров / legal / solicitation). "
        "Такое не уезжает в live само — только с твоего одобрения (инвариант #8).",
        "",
        "## Что от тебя нужно",
        # Варианты — ПРОНУМЕРОВАННЫМ списком, а не прозой: карточка едет владельцу в
        # Телеграм кнопками (ADR-075), а разбор читает именно нумерованный перечень.
        # Проза «одобрить или отклонить» давала сообщение без единой кнопки — владелец
        # видел «открой её в трекере», чего из телефона не сделать (замер 08.08).
        "Посмотри изменение и выбери:",
        "",
        "1. **Одобрить** — правка уезжает в live как есть.",
        refuse_option,
        "3. **Отложить** — оставить карточку открытой и вернуться к ней позже.",
        "",
        "Что именно меняется:",
        f"- Файлы: {', '.join(_rel(f) for f in site_files)}",
        f"- Коммит-сообщение оркестратора: {message}",
        "- Что зафлагано owner-gate линтером:",
    ]
    for v in violations[:20]:
        lines.append(f"  - [{v.get('klass')}] {v.get('file')} · {v.get('rule')} · "
                     f"{v.get('matched_text', '')[:120]}")
    if extra_lines:
        lines += [""] + list(extra_lines)
    # ЦЕНА ОТКАЗА — рядом с вариантами, а не в конце: вариант без своей цены есть
    # вопрос, на который нельзя ответить осознанно.
    lines += [""] + list(price_lines)
    lines += [
        "",
        "## Как понять, что готово",
        "Ты нажал кнопку в Телеграме (или написал в карточке «одобряю» / «отклоняю»); "
        "при одобрении оркестратор запушит с трейлером `Owner-Approved: <id-карточки>`.",
        "",
        "## Что будет после",
    ]
    if price_outcome == "measured":
        lines.append(
            "Одобришь → изменение уезжает в live /dashboard и на сайт, и сторож "
            "`com.spa.site_freshness` перестаёт выходить ненулевым кодом. Отклонишь → "
            "оркестратор не трогает эту область, и посетитель продолжает читать "
            "прежнюю витрину — цена этого названа выше числом, а не словом «ничего».")
    elif price_outcome == "measured_zero":
        lines.append(
            "Одобришь → изменение уезжает в live /dashboard и на сайт. Отклонишь → "
            "оркестратор не трогает эту область; посетитель при этом не теряет ничего "
            "(измерено выше).")
    else:
        lines.append(
            "Одобришь → изменение уезжает в live /dashboard и на сайт. Отклонишь → "
            "оркестратор не трогает эту область. Чего это стои́т посетителю — НЕ "
            "ИЗМЕРЕНО, причина названа выше.")
    return lines


def _route_to_owner_card(site_files: list[str], report: dict, message: str,
                         extra_lines: "list[str] | None" = None) -> bool:
    """Create a needs-owner card for the blocked change and notify (best-effort).

    Карточка несёт `approves:` — ТОЧНЫЙ перечень файлов, которые гейт заблокировал.
    Без него одобрение владельца не значит ничего: `check_owner_gate._approved_scope`
    снимает нарушения только по scope из этого поля, и карточка без него, даже будучи
    `owner-done`, не разрешает НИ ОДНОГО файла. Две половины механизма (опечатка в
    имени параметра и разбор списка) починены 2026-08-08 по решению владельца
    (вариант А, `owner-decision-zapasnoi-klyuch-k-zaschite-saita-ne-rabo`) — но
    генератор карточек поле не писал, и обход всё равно оставался мёртвым.
    Scope берётся из САМИХ нарушений: одобряется ровно то, что владельцу показали,
    и ничего сверх. Нарушений нет ⇒ scope пуст ⇒ карточка НЕ создаётся (fail-CLOSED в
    сторону владельца: вопрос «одобри ноль файлов» — это не вопрос, а шум, и его
    «Одобрить» ничего не разрешает; замер — карточка `owner-decision-sait-pravka-…`,
    заголовок «Сайт: правка — …» вместо имени файла). Возвращает True, если вопрос
    владельцу существует (создан сейчас или уже открыт), False — если создавать нечего.
    """
    # Scope одобрения = ровно те файлы, по которым гейт выдал нарушения (repo-relative).
    # Не список `--files`: там могут быть и чистые файлы, одобрять их незачем.
    approves = _gated_files(report)
    if not approves:
        print("safe_site_push: the guard's report names NO gated file — nothing an owner "
              "could approve; NOT creating an owner card (it would ask about nothing). "
              "NOT pushing.", file=sys.stderr)
        return False
    violations = [v for v in report.get("violations", []) if isinstance(v, dict)]
    lines = _card_lines(site_files, violations, approves, message, extra_lines)
    body = "\n".join(lines)

    # ИДЕМПОТЕНТНОСТЬ. Оркестратор повторяет попытку пуша регулярно, и КАЖДЫЙ упор в
    # owner-gate заводил НОВУЮ карточку и слал НОВОЕ уведомление: замер 08.08 — три
    # одинаковых карточки за 40 минут и поток одинаковых сообщений владельцу.
    #
    # Отпечаток — набор нарушений (файл + правило). Тот же набор ⇒ карточка уже открыта,
    # молчим. ДРУГОЙ набор ⇒ это новое решение, заводим и говорим. Дедуп, а не подавление:
    # ни одна проверка не ослаблена, owner-gate по-прежнему НЕ пускает правку в live.
    fingerprint = _violations_fingerprint(violations)
    existing = _open_card_with_fingerprint(fingerprint)
    if existing is not None:
        print(f"safe_site_push: owner card already open for the same violations "
              f"({existing.name}) — not creating a duplicate, not notifying",
              file=sys.stderr)
        return True
    # Персистентный дедуп ПОВЕРХ worktree-проверки выше: она видит только карточки
    # ЗАПУСКАЮЩЕГО дерева, а автономный оркестратор каждый цикл — в новом worktree,
    # где прежней карточки нет (спам владельцу, замер 21.08). Реестр в живом
    # data-каталоге переживает смену дерева и молчит про уже заданный вопрос.
    recently, last_at = _recently_notified(fingerprint)
    if recently:
        print(f"safe_site_push: owner already notified about these violations at "
              f"{last_at} (< {_RENOTIFY_COOLDOWN_H:g}h ago) — not re-notifying "
              f"(fingerprint {fingerprint})", file=sys.stderr)
        return True
    lines.append("")
    lines.append(f"<!-- owner-gate-fingerprint: {fingerprint} -->")
    body = "\n".join(lines)

    try:
        from spa_core.owner_queue.queue import create_card  # type: ignore

        # create_card returns the full Path to the new card (queue.py). Pass the FULL
        # path to notify — a bare basename would not resolve against TRACKER_DIR and
        # load_card would FileNotFoundError, silently dropping the owner notification.
        card_path = create_card(
            tracker_type="owner-decision",
            title=_card_title(approves),
            body=body,
            source="orchestrator",
            # Запятая, а НЕ YAML-список: frontmatter-парсер очереди плоский и
            # `[a, b]` вернул бы строку со скобками, которая не совпадёт ни с одним
            # путём. `_parse_approves` штатно принимает форму через запятую.
            # `approves` здесь непуст ПО ПОСТРОЕНИЮ (отказ выше).
            extra_fields={"approves": ", ".join(approves)},
        )
        print(f"safe_site_push: routed to owner card {card_path}", file=sys.stderr)
        try:
            subprocess.run(
                [sys.executable, str(_REPO_ROOT / "scripts" / "orchestrator_queue.py"),
                 "notify", str(card_path)],
                cwd=str(_REPO_ROOT), timeout=30,
            )
            # Отметить ТОЛЬКО после отправки: упавший create_card до этой точки не
            # доходит, и откат не начнётся с вопроса, которого владелец не видел.
            _record_notified(fingerprint)
        except Exception:
            pass
    except Exception as exc:
        print(f"safe_site_push: FAILED to create owner card ({exc}); NOT pushing.",
              file=sys.stderr)
        return False
    return True


_SHELF_REL = "landing/src/data/site_numbers.json"
_VERIFY = _REPO_ROOT / "scripts" / "verify_publication.py"
#: Исход ворот «НЕ ИЗМЕРЕНО» (`verify_publication.NOT_MEASURED`). Ворота зовутся
#: ПОДПРОЦЕССОМ, поэтому их словарь здесь — литерал; что он не разошёлся с самими
#: воротами, сверяет `spa_core/tests/test_publication_gate_exit_vocabulary.py`
#: (литерал без сторожа и был бы той самой тихой подменой — ADR-869).
_GATE_NOT_MEASURED = 2


def _find_publication_approval(shelf: Path) -> "str | None":
    """An owner-closed card that names THIS shelf (path + published_at + sha256), or None — the ONE
    lookup in `verify_publication.find_approval` (also used by both pushers and the publisher)."""
    try:
        import hashlib
        import importlib.util as _u
        spec = _u.spec_from_file_location("_vp_ssp", _VERIFY)
        vp = _u.module_from_spec(spec)
        spec.loader.exec_module(vp)
        doc = json.loads(shelf.read_text(encoding="utf-8"))
        return vp.find_approval(doc, hashlib.sha256(shelf.read_bytes()).hexdigest())
    except Exception:  # noqa: BLE001 — no approval found is the fail-closed answer
        return None


def _verify_publication(shelf: Path) -> tuple[int, dict]:
    """ADR-630: the shelf may reach origin only through the publication gate. Pages are not scanned here
    (their ratchet lives in the test suite); the SHELF is judged. Returns (outcome, result)."""
    approval = _find_publication_approval(shelf)
    cmd = [sys.executable, str(_VERIFY), "--shelf", str(shelf), "--pages", "", "--json"]
    if approval:
        cmd += ["--approval", approval]
    try:
        cp = subprocess.run(cmd, cwd=str(_REPO_ROOT), capture_output=True, text=True, timeout=180)
        res = json.loads(cp.stdout)
        return int(res.get("outcome", _GATE_NOT_MEASURED)), res
    except Exception as exc:  # noqa: BLE001 — a gate that did not answer is NOT a pass
        return _GATE_NOT_MEASURED, {"outcome": _GATE_NOT_MEASURED,
                                    "reason": f"verify_publication did not answer ({type(exc).__name__})",
                                    "findings": []}


def _publication_card_lines(shelf: Path, res: dict) -> list[str]:
    import hashlib
    try:
        doc = json.loads(shelf.read_text(encoding="utf-8"))
        line = (f"publication-approves: {_SHELF_REL} {doc.get('published_at')} "
                f"sha256:{hashlib.sha256(shelf.read_bytes()).hexdigest()}")
    except Exception:  # noqa: BLE001
        line = None
    out = ["Ворота публикации (ADR-630) не пропустили витрину чисел сайта:"]
    if res.get("reason"):
        out.append(f"- НЕ ИЗМЕРЕНО: {res['reason']}")
    out += [f"- {f}" for f in (res.get("findings") or [])[:20]]
    if line:
        out += ["", "Одобрение относится ровно к этой витрине (строка ниже — её отпечаток; другую "
                "витрину оно не пропустит):", "", line]
    return out


def main(argv: list[str] | None = None) -> int:
    _argv = list(sys.argv[1:] if argv is None else argv)
    if any(a == "--cancel-request" or a.startswith("--cancel-request=") for a in _argv):
        return _cancel_request_main(_argv)
    ap = argparse.ArgumentParser(description="Guarded site push (owner-gate + card routing).")
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--message", "-m", required=True)
    ap.add_argument("--repo")
    ap.add_argument("--branch", default="main")
    # Проброс осознанной перезаписи в batch-пушер. Owner-гейт проверяется РАНЬШЕ и этим
    # флагом не отменяется — он влияет только на страж расхождения с remote, то есть на
    # вопрос «не сотрём ли чужую правку», а не на вопрос «можно ли это публиковать».
    # Нужен ЦЕЛИКОМ ГЕНЕРИРУЕМЫМ артефактам (`track_snapshot.json`): их прошлое содержимое
    # на remote — не чужая правка, а предыдущее поколение того же генератора, и страж,
    # написанный для файлов, которые правят руками, иначе запирает доставку навсегда.
    ap.add_argument("--allow-overwrite", action="store_true",
                    help="ОСОЗНАННО перезаписать remote-версию (для целиком генерируемых артефактов)")
    args = ap.parse_args(argv)

    files = [str(Path(f)) for f in args.files]
    site_files = [f for f in files if "landing/" in f.replace("\\", "/")]

    shelf_files = [f for f in site_files if f.replace("\\", "/").endswith(_SHELF_REL)]
    if shelf_files:
        shelf = Path(shelf_files[0])
        shelf = shelf if shelf.is_absolute() else (_REPO_ROOT / shelf)
        outcome, res = _verify_publication(shelf)
        if outcome == _GATE_NOT_MEASURED:
            # ADR-869, инв. #17. Ворота различают ТРИ исхода (`verify_publication`: 0 PASS ·
            # 1 FAIL · 2 NOT MEASURED), и до этой правки читатель различал ДВА: оба ненулевых
            # исхода возвращали код 2 и оба звали владельца. Это ровно тот дефект, который
            # НИЖЕ, в соседней ветке того же `main()`, уже найден и закрыт для owner-гейта:
            # «одобрять нечего ⇒ владельца не спрашиваем». Ворота, которые НЕ ОТВЕТИЛИ, не
            # назвали ни одного нарушения — одобрять нечего и здесь, а подпись владельца под
            # неизмеренной витриной была бы одобрением того, чего никто не проверял.
            # Отказ остаётся fail-CLOSED (пуша нет); код 1 = ошибка инструмента, НЕ вердикт.
            print(f"safe_site_push: publication gate NOT MEASURED for {_SHELF_REL} — "
                  f"{res.get('reason') or 'no reason given'}. Failing CLOSED: NOT pushing, NOT "
                  f"asking the owner (nothing to approve).", file=sys.stderr)
            return 1
        if outcome != 0:
            print(f"safe_site_push: publication gate FAIL for {_SHELF_REL} — NOT pushing.",
                  file=sys.stderr)
            findings = list(res.get("findings") or []) or [str(res.get("reason") or "not measured")]
            report = {"violations": [{"file": _SHELF_REL, "klass": "P", "rule": "publication.gate",
                                      "matched_text": f} for f in findings[:20]]}
            _route_to_owner_card(site_files, report, args.message,
                                 extra_lines=_publication_card_lines(shelf, res))
            return 2

    if site_files:
        rc, report = _run_guard(site_files, args.message)
        if rc == 2 and not _gated_files(report):
            # Код 2 без отчёта, называющего файлы, — НЕ вердикт GATED: это usage-error
            # старого гейта, крах до записи или чужой отчёт. Одобрять нечего ⇒ владельца
            # не спрашиваем; пуш не делаем (fail-CLOSED); код 1 = ошибка инструмента.
            print("safe_site_push: guard exited 2 but this run's report names NO gated "
                  "file — not a GATED verdict (usage error / unreadable report). Failing "
                  "CLOSED: NOT pushing, NOT asking the owner (nothing to approve).",
                  file=sys.stderr)
            return 1
        if rc == 2:
            print("safe_site_push: GATED — owner-gated change, NOT pushing.", file=sys.stderr)
            _route_to_owner_card(site_files, report, args.message)
            return 2
        if rc != 0:
            print(f"safe_site_push: guard error (rc={rc}) — failing CLOSED, NOT pushing.",
                  file=sys.stderr)
            return 1

    # Clean (or no site files) → delegate to the batch push with the verified marker set.
    env = {**os.environ, "SPA_SITE_PUSH_VERIFIED": "1"}
    cmd = [sys.executable, str(_BATCH), "--files", *files, "--message", args.message]
    if args.repo:
        cmd += ["--repo", args.repo]
    cmd += ["--branch", args.branch]
    if args.allow_overwrite:
        cmd += ["--allow-overwrite"]
    rc = subprocess.run(cmd, cwd=str(_REPO_ROOT), env=env).returncode

    # ── ресит ДОСТАВКИ (ADR-066 B3) ─────────────────────────────────────────
    #
    # Сторож соответствия умеет спрашивать «продукт кто-то прочитал?», но для сайта
    # нужен другой вопрос — «продукт ДОШЁЛ до публики?». Разница не теоретическая:
    # 2026-08-06 снимок трека имел возраст 23ч при SLO 26ч, то есть выглядел
    # свежим по всем проверкам — и при этом НЕ БЫЛ доставлен, а сайт месяцами
    # показывал вчерашние числа. Проверка свежести измеряет момент СБОРКИ.
    #
    # Ресит пишется ТОЛЬКО при успешном пуше (rc == 0): иначе он превратится в
    # «доставлено» после неудачи, и сторож начнёт врать в самую опасную сторону —
    # успокаивать. Ошибка записи ресита не отменяет уже состоявшуюся доставку.
    if rc == 0:
        try:
            from spa_core.monitoring.consumption_receipts import write_receipt
            for f in files:
                rel = os.path.relpath(os.path.abspath(f), str(_REPO_ROOT))
                if rel.startswith("landing/"):
                    write_receipt(rel, "site_delivery", root=str(_REPO_ROOT))
        except Exception as exc:  # noqa: BLE001 — учёт не важнее доставки
            print(f"  (ресит доставки не записан: {exc})")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
