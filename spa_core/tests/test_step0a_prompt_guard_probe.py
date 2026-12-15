#!/usr/bin/env python3
"""Контроль пробы `step_0a_prompt_guards_are_green_on_base` (ADR-1278) в ОБЕ стороны.

**Почему проба вообще понадобилась.** Замер цикла #1449 (чистое дерево `origin/main`
359a6dbd5, байты подопытных файлов не тронуты ни одним битом):
`test_step_0a_reaches_the_prompt.py` плюс `test_undelivered_receipt_render.py` дают
**4 failed / 36 passed** — и дают ровно то же в дереве с правками, то есть падения
ПРЕДСУЩЕСТВУЮЩИЕ. Красный тест на `main` обесценивает КАЖДЫЙ следующий
дифференциальный замер: «было красно и стало красно» перестаёт быть сигналом.

**Почему контроль устроен сценами, а не прогоном настоящего дерева.** Проба мерит ИСХОД
и берёт дерево ВХОДОМ (`arg`), поэтому каждая сцена — маленькое дерево, у которого
порвано РОВНО одно звено, и вердикт обязан назвать именно его. Прогон настоящего
репозитория отвечал бы «сегодня зелено» и не сказал бы НИ СЛОВА о том, различает ли
проба хоть что-нибудь: зелёный ответ на свой вопрос не есть ответ на нужный.

**Три звена и три способа покрасить их обманом** — у каждого здесь своя сцена:

* батареи зелены ⇒ иначе предмет карточки просто не закрыт;
* **сторож fail-CLOSED «раздела `memory_claims` нет ⇒ НЕ ИЗМЕРЕНО» на месте и ЗЕЛЁН** ⇒
  «чистый отчёт» можно было покрасить, СНЯВ этого сторожа (инв. #16, а не починка);
* **якорь длины ещё КУСАЕТ** ⇒ срез, берущий весь хвост отчёта, зеленел бы от границы,
  а не от свёртки, и следующий раздел сломал бы его молча ещё раз.
"""
from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE = "step_0a_prompt_guards_are_green_on_base"

#: Имена, которые проба обязана найти ДОСЛОВНО: это и есть сторож fail-CLOSED.
KEEPERS = ("test_a_missing_section_renders_as_not_measured",
           "test_a_missing_memory_section_does_not_blind_the_whole_step")

#: Раздел квитанций ОДНОГО дерева с ОДНИМ вердиктом — ровно две строки, обе с отступом,
#: и СЛЕДОМ строка нулевой колонки (вердикт либо заголовок следующего раздела).
_GOOD_RECEIPT = (
    "🧾 снятые деревья с квитанцией (путей 3 в 1 дерев.)\n"
    "  ▪ /private/tmp/spa_c303 — снято … · путей 3 · объявляли: cycle-сцена · архив: /arch/a\n"
    "      не расходился с базой (3): a.md, b.md, c.md\n"
    "✅ измерено полностью, всё доставлено\n"
    "\n"
    "🧠 ПАМЯТЬ НАЗЫВАЕТ МОДУЛЬ, КОТОРОГО НЕТ НА БАЗЕ\n"
    "  сцена-запись → spa_core/нет_такого.py")

#: Свёртка снята: строка на КАЖДЫЙ путь — ровно состояние до ADR-1066.
_FAT_RECEIPT = (
    "🧾 снятые деревья с квитанцией (путей 3 в 1 дерев.)\n"
    "  - cycle-сцена · a.md: дерево снято\n"
    "  - cycle-сцена · b.md: дерево снято\n"
    "  - cycle-сцена · c.md: дерево снято\n"
    "✅ измерено полностью, всё доставлено")

#: Квитанция — ПОСЛЕДНЕЕ, что есть в отчёте: сцена не воспроизводит поломку.
_LONELY_RECEIPT = (
    "🧾 снятые деревья с квитанцией (путей 3 в 1 дерев.)\n"
    "  ▪ /private/tmp/spa_c303 — снято … · путей 3\n"
    "      не расходился с базой (3): a.md, b.md, c.md")


def _tree(tmp_path: Path, *, batteries_pass=True, keepers="green",
          render_body=_GOOD_RECEIPT, drop_battery=None, guard_body=None) -> Path:
    """Сцена: дерево с теми файлами, которые проба спрашивает, и ничем сверх."""
    root = tmp_path / "scene"
    (root / "spa_core" / "tests").mkdir(parents=True)
    (root / "scripts").mkdir(parents=True)

    body = "def test_ok():\n    assert True\n" if batteries_pass else (
        "def test_ok():\n    assert True\n\n\ndef test_red():\n    assert False, 'сцена'\n")
    for rel in ("test_step_0a_reaches_the_prompt.py", "test_undelivered_receipt_render.py"):
        if rel == drop_battery:
            continue
        (root / "spa_core" / "tests" / rel).write_text(body, encoding="utf-8")

    if keepers == "absent":
        keeper_src = "def test_something_else():\n    assert True\n"
    elif keepers == "red":
        keeper_src = "".join(f"def {n}():\n    assert False, 'сторож снят'\n\n\n"
                             for n in KEEPERS)
    else:
        keeper_src = "".join(f"def {n}():\n    assert True\n\n\n" for n in KEEPERS)
    (root / "spa_core" / "tests" / "test_memory_claim_in_step0a.py").write_text(
        keeper_src, encoding="utf-8")

    src = guard_body if guard_body is not None else textwrap.dedent(
        f'''
        def render(report):
            return {render_body!r}
        ''')
    (root / "scripts" / "check_undelivered_work.py").write_text(src, encoding="utf-8")
    return root


def _verdict(root: Path):
    return ca.PROBES[PROBE](str(root))


# ── положительная половина ───────────────────────────────────────────────────

def test_the_whole_contour_is_satisfied(tmp_path):
    state, why = _verdict(_tree(tmp_path))
    assert state == ca.SATISFIED, why
    assert "зелены НЕ ценой снятия" in why, why


# ── обратная половина: каждое звено порвано ПООДИНОЧКЕ ───────────────────────

def test_a_red_battery_is_not_satisfied_and_the_pytest_tail_is_quoted(tmp_path):
    state, why = _verdict(_tree(tmp_path, batteries_pass=False))
    assert state == ca.NOT_SATISFIED, why
    assert "КРАСНЫ на базе" in why, why
    assert "test_red" in why, (
        "вердикт не цитирует хвост pytest — читатель не узнает, ЧТО именно красно", why)


def test_removing_the_fail_closed_keeper_does_not_buy_a_green(tmp_path):
    """Инв. #16 с той стороны, с которой он обычно и нарушается."""
    state, why = _verdict(_tree(tmp_path, keepers="absent"))
    assert state == ca.NOT_SATISFIED, why
    assert "НЕ СОБРАЛСЯ" in why and "инв. #16" in why, why


def test_a_red_keeper_is_not_satisfied(tmp_path):
    state, why = _verdict(_tree(tmp_path, keepers="red"))
    assert state == ca.NOT_SATISFIED, why
    assert "КРАСЕН" in why, why


def test_a_receipt_section_that_grew_back_per_path_is_not_satisfied(tmp_path):
    """Якорь длины обязан КУСАТЬ: вернись строка на путь — проба это назовёт."""
    state, why = _verdict(_tree(tmp_path, render_body=_FAT_RECEIPT))
    assert state == ca.NOT_SATISFIED, why
    assert "строк(и) на ОДНО дерево" in why, why
    assert "3 строк" in why, ("названо не ИЗМЕРЕННОЕ число строк, а слово", why)


def test_a_scene_without_a_following_section_proves_nothing(tmp_path):
    """Зелёный вердикт на сцене, не воспроизводящей поломку, — не вердикт."""
    state, why = _verdict(_tree(tmp_path, render_body=_LONELY_RECEIPT))
    assert state == ca.NOT_SATISFIED, why
    assert "не воспроизводит поломку" in why, why


# ── третий исход: СВОЙ, и он не «не выполнено» ───────────────────────────────

def test_a_missing_battery_is_unmeasured_not_a_failure(tmp_path):
    state, why = _verdict(_tree(tmp_path, drop_battery="test_undelivered_receipt_render.py"))
    assert state == ca.UNMEASURED, why
    assert "test_undelivered_receipt_render.py" in why, why
    assert "НЕ ИЗМЕРЕНО" in why, why


def test_a_guard_that_does_not_import_is_unmeasured(tmp_path):
    """Прибор не ввёзся ВООБЩЕ — причина своя, и она не «не выполнено»."""
    state, why = _verdict(_tree(tmp_path, guard_body="def render(report:\n"))
    assert state == ca.UNMEASURED, why
    assert "не поднимается" in why, why


def test_a_render_that_raises_is_unmeasured_with_its_own_cause(tmp_path):
    """Прибор ввёзся, а печать упала — ДРУГАЯ причина того же третьего исхода.

    Склей их — и «версия прибора не та» стало бы неотличимо от «печать сломана»,
    то есть две разные починки читались бы как одна (инв. #17)."""
    state, why = _verdict(_tree(
        tmp_path, guard_body="def render(report):\n    raise RuntimeError('печать сцены')\n"))
    assert state == ca.UNMEASURED, why
    assert "не печатается на сцене якоря длины" in why, why
    assert "печать сцены" in why, ("причина падения не названа", why)


def test_a_report_without_the_receipt_section_is_unmeasured(tmp_path):
    state, why = _verdict(_tree(tmp_path, render_body="✅ измерено полностью, всё доставлено"))
    assert state == ca.UNMEASURED, why
    assert "нет раздела квитанций" in why, why


# ── проба зарегистрирована под своим именем ──────────────────────────────────

def test_the_probe_is_registered(tmp_path):
    assert PROBE in ca.PROBES, (
        "проба не в реестре — объявить её у карточки будет нечем "
        "(`orchestrator_queue.py probe` сверяет имя по реестру)")


# ── почему отдельной проверки «сцена не тавтологична» здесь НЕТ ──────────────
#
# Первая редакция батареи несла её (`test_the_good_receipt_scene_really_carries_a_
# following_zero_column_line`), и мутационный прогон #1450 назвал её НЕУБИВАЕМОЙ:
# проверка не может покраснеть от мутации собственного утверждения. Прежде чем снять
# гейт, его избыточность ИЗМЕРЕНА — два прогона на деградированной сцене:
#
#   * `_GOOD_RECEIPT` без следующей строки нулевой колонки ⇒
#     `test_the_whole_contour_is_satisfied` КРАСЕН, и причина дословно «за разделом
#     квитанций в этой сцене НЕ ИДЁТ ни одной строки нулевой колонки»;
#   * `_GOOD_RECEIPT` с ТРЕТЬЕЙ строкой отступа ⇒ он же КРАСЕН с причиной «раздел
#     квитанций стои́т 3 строк(и) на ОДНО дерево».
#
# То есть тавтологичную сцену ловит сама проба — её нога «следующий раздел ЕСТЬ».
# Избыточный гейт СНИМАЮТ (урок ADR-1241), а равенство ЗАПИСЫВАЮТ, а не замазывают.
