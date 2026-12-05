"""ADR-1194 — запись ВЗВЕДЁННОЙ книги не подписывается тенью, и взвод есть ПОЛЕ.

Авария, которую эти проверки воспроизводят
==========================================
11.09 владелец взвёл CIO во всех трёх бумажных книгах (ADR-324/328): в книге, где
советник взведён, «двигать ли» решает ЕГО вердикт, а не демпфер частоты. Подпись
записи при этом осталась от состояния ДО взвода — ADR-324 цитирует её дословно
(«Документ советника подписан сам: „Verdict is ADVISORY: no position was changed
by it“») как то, что взвод отменил.

Замер 2026-12-05 на живом `data/` (цикл #1352, прибор класса
`spa_core.analytics.release_stage_census`): **три из трёх** живых записей
(`allocation_rationale[_balanced|_aggressive].json`) несли `mode='SHADOW'` и ту же
английскую строку — прибор дал по каждой **CRITICAL
`label_contradicts_behaviour`**, и ни одна из **4036** строк журналов решений не
несла ни одного поля взвода/стадии (`stage`, `release_stage`, `cio_stage`,
`armed`, `cio_armed` — у всех пяти ноль). То есть решающий вердикт в журнале был
НЕОТЛИЧИМ от советующего, а ярлык прямо утверждал обратное тому, что запись
делает. Ровно инвариант #17: «решает» и «советует» обязаны различаться
ОТДЕЛЬНЫМ ЗНАЧЕНИЕМ, а не прозой примечания и знанием читателя.

Почему контроль идёт ЧЕРЕЗ НАСТОЯЩИЙ ПРИБОР
==========================================
Проверять подпись подстрокой у себя значило бы завести ВТОРУЮ мерку рядом с той,
которая судит класс в жизни (и которой подписан критерий §50 приказа CIO).
Поэтому ось D спрашивается у `release_stage_census.measure_labels` — у той же
двери, что ответила CRITICAL на живом дереве, — и спрашивается В ОБЕ СТОРОНЫ: на
записи писателя она обязана сказать `agrees`, а на той же записи с ВЕРНУВШЕЙСЯ
старой подписью — `contradicts`. Проверка, никогда не видевшая настоящей
поломки, — украшение (`.claude/rules/deployment.md`, § «Проверка сторожа
сторожей»).

Чего эти проверки НЕ утверждают
===============================
Ни одна не судит, ВЕРНА ли ступень лестницы §40 и какая она: поведение взведённой
книги даёт вилку 3/4, различает их только доказательство ADR-067, и объявляет
ступень ВЛАДЕЛЕЦ (предмет №1 ADR-285). Поэтому здесь проверяется, что примечание
ступень НЕ выдумывает, а не что оно её называет.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from spa_core.analytics import release_stage_census as rsc
from spa_core.paper_trading import cio_arming
from spa_core.paper_trading.allocation_rationale import (
    _rationale_filename,
    history_filename,
    write_shadow_rationale,
)

# FROZEN-DATE-OK: injected-clock — якорь сцены уезжает в писателя входом
# (`now=NOW`, `run_ts=NOW.isoformat()`), обе стороны любого сравнения о свежести
# закреплены им же; стенных часов этот файл не спрашивает ни одной дверью.
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)

BOOK = {"morpho_steakhouse": 40_000.0, "maple": 20_000.0, "compound_v3": 5_000.0}
APY = {"morpho_steakhouse": 3.4657, "maple": 5.1097, "compound_v3": 3.2984}
SRC = {k: "live" for k in APY}

#: Книга, которой во взводе НЕТ по построению: `_normalize_book_id` оставляет
#: непустой идентификатор как есть, а `ARMED_BOOKS` его не знает. Так обратная
#: половина меряется БЕЗ подмены реестра взвода — подмена модульного атрибута,
#: пережившая сцену, вредит СОСЕДУ по процессу (ADR-1075).
UNARMED_BOOK = "sandbox"


def _write(tmp_path: Path, **kw) -> dict:
    kw.setdefault("current_positions", BOOK)
    kw.setdefault("target_positions", BOOK)
    kw.setdefault("apy_pct", APY)
    kw.setdefault("apy_sources", SRC)
    kw.setdefault("tvl_usd", {k: 1_000_000_000.0 for k in APY})
    kw.setdefault("capital_usd", 100_000.0)
    kw.setdefault("cycle_date", "2026-12-05")
    kw.setdefault("run_ts", NOW.isoformat())
    kw.setdefault("now", NOW)
    return write_shadow_rationale(data_dir=tmp_path, **kw)


def test_the_three_armed_books_are_the_subject_of_this_file() -> None:
    """Предпосылка сцены: книги, о которых идёт речь, ВЗВЕДЕНЫ в реестре.

    Снимись взвод — предмет этих проверок исчезает, и они обязаны сказать это
    ВСЛУХ, а не продолжать судить о подписи книги, которая больше не решает.
    """
    assert sorted(cio_arming.ARMED_BOOKS) == ["aggressive", "balanced", "conservative"]
    assert cio_arming.is_armed(UNARMED_BOOK) is False


@pytest.mark.parametrize("book", ("conservative", "balanced", "aggressive"))
def test_armed_book_record_is_not_signed_shadow(tmp_path: Path, book: str) -> None:
    doc = _write(tmp_path, book_id=book)
    on_disk = json.loads((tmp_path / _rationale_filename(book)).read_text(encoding="utf-8"))
    assert on_disk == doc

    # Ярлык режима — режим КНИГИ (ADR-986), а не слово «тень».
    assert doc["mode"] not in rsc.SHADOW_LABELS, (
        f"запись взведённой книги {book!r} снова подписана тенью: mode={doc['mode']!r}")
    assert doc["mode"] == doc["params"]["mode"], (
        "ярлык записи и её же колонка обязаны называть ОДИН режим книги: "
        "одно значение, набранное дважды, расходится молча")

    # Утверждение «ни одна позиция этим вердиктом не менялась» для взведённой
    # книги ЛОЖНО — именно оно и было предметом ADR-1194.
    assert rsc.ADVISORY_NOTE_MARK not in doc["note"], (
        f"запись взведённой книги {book!r} снова утверждает "
        f"{rsc.ADVISORY_NOTE_MARK!r}")

    # Ступень лестницы §40 запись НЕ выдумывает (предмет №1 ADR-285).
    assert "НЕ объявлена" in doc["note"]


@pytest.mark.parametrize("book", ("conservative", "balanced", "aggressive"))
def test_armed_book_carries_the_arming_fact_as_a_field(tmp_path: Path, book: str) -> None:
    """Взвод — ПОЛЕ, и оно же есть в строке журнала: иначе «решает» и «советует»
    в журнале неразличимы (инв. #17, замер 05.12: 0 из 4036 строк)."""
    doc = _write(tmp_path, book_id=book)
    assert doc["cio_armed"] is True

    rows = [json.loads(ln) for ln in
            (tmp_path / history_filename(book)).read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert rows, "писатель не оставил ни одной строки журнала — мерить нечего"
    assert "cio_armed" in rows[-1], (
        "строка журнала не несёт поля взвода — решающий вердикт в журнале "
        "неотличим от советующего")
    assert rows[-1]["cio_armed"] is True
    # Поле обязано быть ИМЕНЕМ ИЗ СЛОВАРЯ прибора, а не своим: разойдись они, ось
    # D осталась бы `absent` при заполненном поле.
    assert "cio_armed" in rsc.STAGE_RECORD_FIELDS


def test_unarmed_book_still_says_advisory_and_says_it_truthfully(tmp_path: Path) -> None:
    """Обратная половина: НЕвзведённая книга по-прежнему подписана советом.

    Без неё правка «убрать слово ADVISORY» прошла бы как верная — и сняла бы
    подпись там, где она ПРАВДИВА.
    """
    doc = _write(tmp_path, book_id=UNARMED_BOOK)
    assert doc["cio_armed"] is False
    assert rsc.ADVISORY_NOTE_MARK in doc["note"]


def test_the_refusal_path_says_unmeasured_about_the_mode_and_still_knows_the_arming(
        tmp_path: Path, monkeypatch) -> None:
    """Путь `except` писателя: три исхода различимы (инв. #17).

    Замер 05.12: сцена «битый вход» из `test_allocation_rationale_shadow.py`
    до этой ветки НЕ ДОХОДИТ — писатель переживает её нормальным путём. Поэтому
    ветка поднимается явно: дверь счёта подменяется ПАДАЮЩЕЙ через `monkeypatch`
    (подмена, пережившая сцену, вредит соседу по процессу — ADR-1075).

    На этом пути колонка режима до писателя не доехала ⇒ режим книги `None`
    («не измерено» отдельным значением, а не слово вместо неизвестного), а
    взвод известен ВСЕГДА: это чтение реестра, а не наблюдение.
    """
    import spa_core.paper_trading.allocation_rationale as ar

    def boom(*_a, **_k):
        raise RuntimeError("дверь счёта упала")

    monkeypatch.setattr(ar, "evaluate", boom)
    doc = _write(tmp_path, book_id="conservative")
    assert doc["error"] == "RuntimeError"
    assert doc["mode"] is None
    assert doc["cio_armed"] is True

    doc_unarmed = _write(tmp_path, book_id=UNARMED_BOOK)
    assert doc_unarmed["error"] == "RuntimeError"
    assert doc_unarmed["cio_armed"] is False


def test_the_real_prober_says_agrees_on_the_writers_record_and_contradicts_on_the_old_one(
        tmp_path: Path) -> None:
    """Ось D прибора класса — в ОБЕ стороны, на одной и той же сцене."""
    books = {b: {"armed": True, "armed_adr": "ADR-324", "armed_at": "2026-09-11"}
             for b in ("conservative", "balanced", "aggressive")}
    for book in books:
        _write(tmp_path, book_id=book)

    after = rsc.measure_labels(str(tmp_path), books)
    assert {b: r["kind"] for b, r in after.items()} == {b: "agrees" for b in books}, after

    # Та же сцена с ВЕРНУВШЕЙСЯ старой подписью — прибор обязан покраснеть,
    # иначе он не умеет ловить аварию, ради которой написан.
    for book in books:
        path = tmp_path / _rationale_filename(book)
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["mode"] = "SHADOW"
        doc["note"] = ("ADR-060 phase 0. Verdict is ADVISORY: no position was "
                       "changed by it. Arming is a separate owner-gated step.")
        path.write_text(json.dumps(doc), encoding="utf-8")

    before = rsc.measure_labels(str(tmp_path), books)
    assert {b: r["kind"] for b, r in before.items()} == {b: "contradicts" for b in books}, before
