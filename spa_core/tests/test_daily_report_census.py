"""Батарея §34 ТЗ «Portfolio CIO» — ``spa_core/analytics/daily_report_census.py``.

Каждый пункт CIO-секции проверяется в обе стороны: сцена, где производитель ЕСТЬ и значение
ДОХОДИТ до отчёта (читатель сцены печатает значения), и сцена, где его нет / он неполон /
не доходит — с названным звеном. Литеральных дат нет: отметки носителей строятся от одного
якоря ``_NOW``, свежесть судится относительно него же (время — вход, не часы). Сборщик
отчёта — ВХОД ``reader=``: живой зовётся ровно в тех тестах, чей предмет — он сам.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import textwrap
from typing import Any

from spa_core.analytics import daily_report_census as DR
from spa_core.analytics.transaction_economics import UNMEASURED
from spa_core.monitoring import card_acceptance as CA

PROBE = "daily_report_carries_every_cio_item"
_NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
_D = [(_NOW.date() - dt.timedelta(days=i)).isoformat() for i in range(6)][::-1]


def _iso(hours_ago: float) -> str:
    return (_NOW - dt.timedelta(hours=hours_ago)).isoformat()


def _card(tmp, body: str) -> str:
    p = tmp / "card.md"
    p.write_text(textwrap.dedent(body), encoding="utf-8")
    return str(p)


_GOOD_CARD = """\
    ---
    title: x
    ---
    33. Portfolio KPIs
    что-то
    34. Daily Report
    Обновить SPA Daily Report.
    Сохранить существующие полезные части, но добавить CIO section.
    Пример:
    🧠 Portfolio CIO

    <!-- источник: inbox-x.md строки 1-2 -->

    Current expected net APY: 4.1%
    Optimal policy-compliant APY: 5.3%
    Yield gap: 1.2 pp

    Target allocation:
    Aave: 22%
    Pendle: 24%
    Maple: 20%
    Morpho: 19%
    Cash: 15%

    Decision: REBALANCE

    Recommended:
    Move $12,000
    Aave → Morpho

    Expected incremental return:
    7d: +$X
    30d: +$X
    90d: +$X

    Switching cost: $X
    Break-even: X days
    Expected persistence: X days

    Risk:
    before X
    after X

    Confidence: HIGH
    Если ничего делать не надо:
    Decision: KEEP

    Reason:
    No available rebalance currently exceeds required net economic threshold.


    ⸻


    35. Paper APY cleanup
    """

# ───────────────────────────── сцена каталога данных ─────────────────────────

_LEGS = [{"delta_usd": 35000.0, "direction": "increase", "protocol": "aave_v3"},
         {"delta_usd": -35000.0, "direction": "decrease", "protocol": "compound_v3"}]
_REASONS = ["gain_below_band:0.429pp<0.500pp", "payback_too_long:91.8d"]


def _record(i: int, **over) -> dict:
    r = {"schema": "shadow-hist-v2", "cycle_date": _D[i % len(_D)], "generated_at": _iso(1.0 + i),
         "decision_id": f"adr060-shadow-{_D[i % len(_D)]}", "book_id": "conservative",
         "verdict": "HOLD", "book_apy_pp": 4.011925, "target_apy_pp": 4.440525, "gain_pp": 0.4286,
         "capital_usd": 100000.0, "cost_usd": 107.8, "payback_days": 91.8,
         "turnover_usd": 55000.0, "turnover_frac": 0.55, "legs": list(_LEGS), "reasons": list(_REASONS),
         "current_positions": {"aave_v3": 5000.0, "compound_v3": 40000.0},
         "target_positions": {"aave_v3": 40000.0, "compound_v3": 5000.0},
         "gates": {"has_legs": True, "target_fully_evidenced": True}, "apy_unevidenced": [],
         "admissible_trim": {"policy": {"approved": True}}}
    r.update(over)
    return r


def _records(n=3, **over) -> list:
    return [_record(i, **over) for i in range(n)]


def _track() -> dict:
    return {"daily": [{"date": _D[i], "open_equity": 100000.0 + i, "close_equity": 100500.0 + i,
                       "equity": 100500.0 + i, "positions": {"aave_v3": 5000.0, "compound_v3": 40000.0},
                       "apy_today": 4.0} for i in range(3)]}


def _manifest(slo: dict) -> dict:
    return {"artifacts": [{"path": path, "slo_hours": h} for path, h in slo.items()]}


_DEFAULT_SLO = {f"data/{DR.RECORD_REL}": 26.0, f"data/{DR.ALERT_STATE_REL}": 26.0}


def _scene_dir(tmp, *, records: Any = "default", track: Any = "default", guard: Any = "default",
               manifest: Any = "default") -> str:
    root = tmp / "root"
    data = root / "data"
    data.mkdir(parents=True)
    (root / "architecture").mkdir()
    if records == "default":
        records = _records()
    if records is not None:
        (data / DR.RECORD_REL).write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    tr = _track() if track == "default" else track
    if tr is not None:
        (data / DR.TRACK_REL).write_text(json.dumps(tr), encoding="utf-8")
    g = {"date": _D[-1], "sent_at": _iso(2.0)} if guard == "default" else guard
    if g is not None:
        (data / DR.DIGEST_GUARD_REL).write_text(json.dumps(g), encoding="utf-8")
    man = _manifest(_DEFAULT_SLO) if manifest == "default" else manifest
    if man is not None:
        (root / DR.MANIFEST_REL).write_text(json.dumps(man), encoding="utf-8")
    return str(root)


# ───────────────────────────── читатели сцены ────────────────────────────────

def _render_all(rec: dict) -> str:
    """Текст, в котором КАЖДОЕ значение записи напечатано так, как мог бы напечатать отчёт."""
    legs = " ".join(f"{lg['protocol']} ${abs(lg['delta_usd']):,.0f}" for lg in rec["legs"])
    # Слово пункта «Confidence» (ADR-1175) берётся У ТОЙ ЖЕ ДВЕРИ, что у живого
    # писателя, а не печатается литералом: литерал прошёл бы сцену и в том случае,
    # когда производитель начал бы отвечать другое — то есть проверял бы себя.
    from spa_core.analytics import owner_confidence as _OC
    word = _OC.confidence_of_the_day(rec).get("word")
    return (f"{DR.OWNER_SECTION_TITLE}\nCurrent: {rec['book_apy_pp']:.2f} %\nOptimal: {rec['target_apy_pp']:.3f}\n"
            f"Gap: {rec['gain_pp']:.3f} pp\nDecision: {rec['verdict']}\nMove: {legs}\n"
            f"Cost: ${rec['cost_usd']:,.2f}\nBreak-even: {rec['payback_days']:.1f} days\n"
            f"Confidence: {word}\n"
            f"Reason: {'; '.join(rec['reasons'])}\n")


def _reader_with(text: str, data: dict | None = None):
    def read(data_dir: str, now: dt.datetime):
        return "ЗАГОЛОВОК\n" + text, "ПОДРОБНОСТИ", data or {}, None
    return read


def _reader_failing(data_dir: str, now: dt.datetime):
    return None, None, None, "сборщик сцены отказал"


_PLAIN_TEXT = "📊 отчёт за день\n$102,007 · APY 3,93 %\n"
_FULL_DATA = {"equity_usd": 102006.67, "apy_today_pct": 3.8904, "apy_7day_avg_pct": 4.1234,
              "positions": {"aave_v3": {"usd": 5000.0}, "compound_v3": {"usd": 40000.0}}}
_FULL_TEXT = "$102,007 · APY 3,89 % · 7 дн. 4,12 % · aave $5,000 · compound $40,000\n"


def _run(root: str, tmp, *, reader=None, card=_GOOD_CARD, now=_NOW, write=False) -> dict:
    return DR.run(root=root, card_path=_card(tmp, card), write=write, now=now,
                  reader=reader if reader is not None else _reader_with(_PLAIN_TEXT))


# ───────────────────────────── паритет с карточкой ────────────────────────────

def test_parity_agrees_on_the_owner_section(tmp_path):
    p = DR.parity(_card(tmp_path, _GOOD_CARD))
    assert p["agrees"] is True, p["mismatches"]
    parsed = p["parsed"]
    assert parsed["items"] == list(DR.OWNER_ITEMS) and len(parsed["items"]) == DR.OWNER_ITEMS_DECLARED
    assert parsed["horizons"] == list(DR.OWNER_HORIZONS)
    assert parsed["decision_words"] == list(DR.OWNER_DECISION_WORDS)
    assert "Cash" in parsed["allocation_rows"] and "Aave" in parsed["allocation_rows"]
    assert p["order_undercount"] is None and p["order_tail_read"] is True


def test_children_of_a_block_are_not_items(tmp_path):
    parsed = DR.owner_section_from_card(_card(tmp_path, _GOOD_CARD))
    assert "Aave" not in parsed["items"] and "Move $12" not in parsed["items"]
    assert "7d" not in parsed["items"]


def test_html_comment_is_not_an_item_nor_a_child(tmp_path):
    card = _GOOD_CARD.replace("<!-- источник: inbox-x.md строки 1-2 -->", "<!-- Fake item: 1 -->")
    card = card.replace("Cash: 15%\n", "Cash: 15%\n<!-- источник: строка 7 -->\n")
    parsed = DR.owner_section_from_card(_card(tmp_path, card))
    assert "Fake item" not in parsed["items"]
    assert not [r for r in parsed["allocation_rows"] if r.startswith("<!--")]
    assert parsed["allocation_rows"][-1] == "Cash"


def test_missing_example_word_is_a_mismatch(tmp_path):
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("Пример:", "Образец:")))
    assert p["agrees"] is False and any("Пример:" in m for m in p["mismatches"])


def test_item_list_difference_is_a_mismatch(tmp_path):
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("Confidence: HIGH\n", "")))
    assert p["agrees"] is False and any("пункты примера" in m for m in p["mismatches"])


def test_horizon_and_vocabulary_and_cash_differences_are_mismatches(tmp_path):
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("90d: +$X\n", "")))
    assert any("горизонты" in m for m in p["mismatches"])
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("Decision: KEEP", "Decision: HOLD")))
    assert any("словарь Decision" in m for m in p["mismatches"])
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("Cash: 15%\n", "")))
    assert any("Cash" in m for m in p["mismatches"])


def test_keep_words_title_and_keep_branch_are_checked(tmp_path):
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("Сохранить существующие полезные части", "Переписать всё")))
    assert any("Сохранить" in m for m in p["mismatches"])
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("🧠 Portfolio CIO\n", "")))
    assert any("заголовка секции" in m for m in p["mismatches"])
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("Если ничего делать не надо:\n", "")))
    assert any("ветки" in m for m in p["mismatches"])


def test_missing_second_boundary_is_unmeasured_not_a_count(tmp_path):
    p = DR.parity(_card(tmp_path, _GOOD_CARD.replace("35. Paper APY cleanup", "35. Другое")))
    assert p["agrees"] is None and "вторая граница" in p["parsed"]["reason"]


def test_unreadable_card_is_unmeasured(tmp_path):
    p = DR.parity(str(tmp_path / "нет.md"))
    assert p["agrees"] is None and "не прочитана" in p["parsed"]["reason"]


# ───────────────────────────── рендеры и доходимость ─────────────────────────

def test_renderings_require_three_significant_digits():
    assert DR.value_reaches(0.43, "rate", "gap 0.43 pp") is None       # две значащие — не измерено
    assert DR.value_reaches(0.4286, "rate", "gap 0.429 pp") is True
    assert DR.value_reaches(4.011925, "rate", "APY 4,01 %") is True     # RU-запись
    assert DR.value_reaches(4.011925, "rate", "APY 4.01%") is True
    assert DR.value_reaches(4.011925, "rate", "APY 4,0 %") is False


def test_money_renderings_cover_thousands_separators():
    assert DR.value_reaches(55000.0, "money", "Move $55,000") is True
    assert DR.value_reaches(55000.0, "money", "перенос 55 000 $") is True
    assert DR.value_reaches(55000.0, "money", "перенос 55 тыс.") is False


def test_word_allocation_legs_and_reasons_reach():
    assert DR.value_reaches("HOLD", "word", "Decision: HOLD") is True
    assert DR.value_reaches("HOLD", "word", "Decision: KEEP") is False
    assert DR.value_reaches({"a": 40000.0, "b": 5000.0}, "allocation", "a $40,000 b $5,000") is True
    assert DR.value_reaches({"a": 40000.0, "b": 5000.0}, "allocation", "a $40,000") is False
    assert DR.value_reaches({}, "allocation", "x") is None
    assert DR.value_reaches(_LEGS, "legs", "aave_v3 $35,000 compound_v3 $35,000") is True
    assert DR.value_reaches(_LEGS, "legs", "aave_v3 $35,000") is False
    assert DR.value_reaches(_REASONS, "reasons", "; ".join(_REASONS)) is True
    assert DR.value_reaches(_REASONS, "reasons", _REASONS[0]) is False
    assert DR.value_reaches([], "reasons", "x") is None


# ──────────────── ось читателя: ВИДИМЫЙ текст, а не разметка (ADR-1157) ───────
#
# Каждая проверка ниже — положительный контроль НАСТОЯЩЕГО дефекта цикла #1303: мера
# искала значение в СЫРОМ HTML дайджеста и объявляла ИЗМЕРЕННОЕ «не доходит до отчёта»
# у пункта §34 `Reason`, который владелец читает каждое утро. Писатель обязан
# экранировать `<` (иначе `parse_mode=HTML` не разберёт сообщение), Telegram печатает
# его обратно, а подстрочный поиск по разметке значения не находил.

_ESCAPED_REASONS = ["gain_below_band:0.429pp<0.500pp", "payback_too_long:91.8d"]


def test_owner_visible_text_strips_tags_before_unescaping_entities():
    """Порядок двух действий — несущая часть двери, а не стиль.

    Разверни сущности ПЕРВЫМИ — и значение, которое владелец видит ДОСЛОВНО как
    ``<b>`` (писатель прислал ``&lt;b&gt;``), стало бы тегом и было бы снято как
    разметка: мера потеряла бы ровно то значение, о котором спрашивает.
    """
    assert DR.owner_visible_text("<b>5</b>") == "5"
    assert DR.owner_visible_text("&lt;b&gt;") == "<b>"          # обратный порядок дал бы ""
    assert DR.owner_visible_text('<a href="x">t</a>') == "t"
    assert DR.owner_visible_text("a&lt;b") == "a<b"


def test_angle_brackets_inside_a_value_are_not_mistaken_for_markup():
    """Широкий шаблон ``<[^>]+>`` вырезал бы кусок ВИДИМОГО текста.

    Живая лента даёт ровно такую пару: ``cooldown_active:1.0d<3d`` рядом с
    ``day_turnover_over_budget:25.0%>15%``. Это тот же класс, что и предмет ADR-1157,
    только с другой стороны — поэтому перечень тегов НАЗВАН, а не угадан.
    """
    plain = "cooldown_active:1.0d<3d · day_turnover_over_budget:25.0%>15%"
    assert DR.owner_visible_text(plain) == plain
    assert DR.owner_visible_text("<notatag>x</notatag>") == "<notatag>x</notatag>"


def test_owner_visible_text_keeps_absent_distinct_from_empty():
    """Инв. #17: «отчёт не собран» не есть «пустой отчёт»."""
    assert DR.owner_visible_text(None) is None
    assert DR.owner_visible_text("") == ""


def test_double_escaped_value_stays_a_measured_refusal():
    """Дверь разворачивает сущность ОДИН раз: искажение писателя остаётся отказом.

    Иначе починка меры заодно погасила бы находку о двойном экранировании — то есть
    ослабила бы сторожа под видом уточнения.
    """
    value = "gain_below_band:0.429pp<0.500pp"
    mangled = "Reason: " + value.replace("<", "&amp;lt;")
    assert DR.value_reaches([value], "reasons", DR.owner_visible_text(mangled)) is False


def test_run_measures_reach_on_what_the_owner_sees_not_on_the_markup(tmp_path):
    """Проводка: нормализация стои́т на ГРАНИЦЕ, где разметка читателя входит в меру.

    Контроль в обе стороны на ОДНОЙ сцене: один и тот же набор значений, поданный
    экранированным (как это делает живой писатель) и НЕ поданный вовсе.
    """
    rec = _record(0, reasons=list(_ESCAPED_REASONS))
    root = _scene_dir(tmp_path, records=_records(5) + [rec])
    visible = _render_all(rec)
    markup = ("<b>" + DR.OWNER_SECTION_TITLE + "</b>\n"
              + visible.replace("<", "&lt;").replace(">", "&gt;"))

    doc = DR.run(root=root, card_path=_card(tmp_path, _GOOD_CARD), write=False, now=_NOW,
                 reader=_reader_with(markup))
    assert doc["items"]["items"]["Reason"]["report_reach"] is True
    assert doc["items"]["section_title_in_report"] is True, (
        "заголовок, разрезанный тегом, владелец читает — и мера обязана его видеть")
    # Длины остаются про РАЗМЕТКУ: её предел телеграмный, вопрос другой.
    assert doc["report"]["headline_chars"] == len("ЗАГОЛОВОК\n" + markup)

    # Обратная половина: значения в отчёте НЕТ ⇒ сторож по-прежнему краснеет.
    gone = DR.run(root=root, card_path=_card(tmp_path, _GOOD_CARD), write=False, now=_NOW,
                  reader=_reader_with("<b>" + DR.OWNER_SECTION_TITLE + "</b>\nнет ни одного значения"))
    assert gone["items"]["items"]["Reason"]["report_reach"] is False
    assert gone["items"]["reach_report"] == 0


# ───────────────────────────── пункты: производитель ─────────────────────────

def _items(root: str, text: str | None, brief=None) -> dict:
    carriers = DR.load_carriers(os.path.join(root, "data"), root)
    return DR.measure_items(carriers, text, brief)


def test_nine_produced_two_components_only_none_absent_and_two_unmeasured(tmp_path):
    """НАМЕРЕННАЯ правка ожидания ВТОРОЙ раз (ADR-1175, инв. #16 — запись в журнале).

    ADR-1175 дал ПРОИЗВОДИТЕЛЯ пункту «Confidence», и на ЭТОЙ сцене он отвечает
    словом ``MEDIUM``: три повода чисты, два НЕ ИЗМЕРЕНЫ (у записи сцены нет
    ``admissible_trim.cost.kind`` и ``warnings_count``) и названы в причине.
    Сцена НЕ ДОПОЛНЕНА нарочно — именно такая запись и показывает, что слово
    собирается из ЧАСТИЧНОЙ опоры и говорит это вслух.

    Имя теста переписано вместе с числом: «two_absent» при одном ``absent`` было
    бы ложью в самом имени. Ожидание сдвинуто ровно на один пункт
    («Confidence»: ``absent`` → ``produced``), а не ослаблено: `absent` после
    доставки производителя стало бы ЛОЖНЫМ ожиданием.

    Ниже — обоснование прежней правки того же теста (ADR-1174), оно в силе.

    До 03.12 «Risk» был `absent`: меры риска «до/после» не было нигде, и это ожидание
    было ВЕРНЫМ. ADR-1174 дал пункту ПРОИЗВОДИТЕЛЯ (ADVISORY-модуль, считающий пары из
    долей записи), и на ЭТОЙ сцене он честно отвечает «не измерено»: у записи сцены нет
    перечня доказанных ставок (`apy_evidenced_pct`), без которого «ноль недоказанных
    ног» был бы выдумкой в сторону спокойствия (ADR-1173).

    Сцена НЕ ДОПОЛНЕНА нарочно. Ожидание сдвинуто ровно на один род («absent» →
    «unmeasured»), а не ослаблено: «производителя нет» и «производитель есть, а на
    этой записи считать нечем» — разные состояния мира (инв. #17), и прежнее
    ожидание после доставки производителя стало бы ЛОЖНЫМ. Путь `produced` того же
    пункта мерит `test_cio_report_item_producer_probe.py` на ПОЛНОЙ записи.
    """
    it = _items(_scene_dir(tmp_path), _PLAIN_TEXT)
    assert it["declared"] == 13 and it["produced"] == 9
    # ⚠️ НАМЕРЕННАЯ ПРАВКА ОЖИДАНИЯ ТРЕТИЙ раз (ADR-1176, инв. #16 — запись в
    # `docs/journal/2026-W49.md`). ADR-1176 дал производителя ПОСЛЕДНЕМУ пункту §34
    # («Expected persistence»), и на ЭТОЙ сцене лента короче двух дней — поэтому
    # производитель честно отвечает «не измерено». Сдвиг — РОВНО один пункт из
    # `absent` в `unmeasured`, и имя теста переписано вместе с числом: «one_absent»
    # при нуле было бы ложью в самом имени (урок #1325).
    # Сцена НЕ ДОПОЛНЕНА нарочно: «производителя нет» и «производитель есть, а на
    # этой ленте считать нечем» — разные состояния мира (инв. #17), и вторая форма
    # обязана быть видна отдельным родом. Путь `produced` того же пункта мерит
    # `test_advantage_persistence.py` на ПОЛНОЙ ленте.
    assert it["tally"] == {"produced": 9, "components_only": 2, "absent": 0, UNMEASURED: 2}
    rows = it["items"]
    assert rows["Target allocation"]["kind"] == "components_only"
    assert rows["Expected incremental return"]["kind"] == "components_only"
    assert rows["Expected persistence"]["kind"] == UNMEASURED
    assert "дней ленты" in (rows["Expected persistence"]["reason"] or ""), \
        "причина обязана быть ПРОИЗВОДИТЕЛЯ, а не пересказом прибора"
    # «Confidence» произведён словом из ЧАСТИЧНОЙ опоры, и опора НАЗВАНА: слово
    # без неё читалось бы как ответ о проверенной уверенности целиком.
    assert rows["Confidence"]["kind"] == "produced" and rows["Confidence"]["value"] == "MEDIUM"
    assert "НЕ ИЗМЕРЕНЫ поводы" in rows["Confidence"]["reason"]
    assert rows["Risk"]["kind"] == UNMEASURED
    assert "apy_evidenced_pct" in rows["Risk"]["reason"]
    assert rows["Switching cost"]["carrier"] == f"{DR.RECORD_REL}: cost_usd"
    assert rows["Reason"]["value"] == _REASONS


def test_third_outcome_is_read_from_the_ledger_not_assumed(tmp_path):
    recs = _records(3) + [_record(3, payback_days=None)]
    rows = _items(_scene_dir(tmp_path, records=recs), _PLAIN_TEXT)["items"]
    assert rows["Break-even"]["third_outcome"].startswith("наблюдён")
    assert rows["Break-even"]["ledger"]["null_rows"] == 1
    assert rows["Switching cost"]["third_outcome"].startswith("не наблюдён")
    old = {k: v for k, v in _record(0).items() if k != "cost_usd"}
    rows = _items(_scene_dir(tmp_path / "b", records=_records(2) + [old]), _PLAIN_TEXT)["items"]
    assert rows["Switching cost"]["third_outcome"].startswith("только отсутствием")


def test_field_without_any_value_in_the_ledger_is_absent(tmp_path):
    rows = _items(_scene_dir(tmp_path, records=_records(3, payback_days=None)), _PLAIN_TEXT)["items"]
    assert rows["Break-even"]["kind"] == "absent" and "ни в одной из 3" in rows["Break-even"]["reason"]


def test_decision_vocabulary_is_compared_with_the_owner_words(tmp_path):
    rows = _items(_scene_dir(tmp_path), _PLAIN_TEXT)["items"]
    assert rows["Decision"]["vocabulary"] == {"owner": ["REBALANCE", "KEEP"], "ledger": ["HOLD"], "agrees": False}
    rows = _items(_scene_dir(tmp_path / "b", records=_records(2, verdict="KEEP")), _PLAIN_TEXT)["items"]
    assert rows["Decision"]["vocabulary"]["agrees"] is True


def test_empty_ledger_makes_every_item_unmeasured(tmp_path):
    it = _items(_scene_dir(tmp_path, records=None), _PLAIN_TEXT)
    assert it["tally"][UNMEASURED] == 13 and it["produced"] == 0
    assert all("не прочитана" in r["reason"] for r in it["items"].values())


# ───────────────────────────── пункты: читатель-владелец ─────────────────────

def test_values_printed_by_the_reader_reach_the_report(tmp_path):
    rec = _record(0)
    it = _items(_scene_dir(tmp_path), _render_all(rec))
    assert it["reach_report"] == 9 and it["section_title_in_report"] is True
    assert all(it["items"][n]["report_reach"] is True
               for n, r in it["items"].items() if r["kind"] == "produced")


def test_values_not_printed_do_not_reach_and_section_is_absent(tmp_path):
    it = _items(_scene_dir(tmp_path), _PLAIN_TEXT)
    assert it["reach_report"] == 0 and it["section_title_in_report"] is False
    assert all(r["report_reach"] is False for r in it["items"].values() if r["kind"] == "produced")
    assert it["items"]["Target allocation"]["report_reach"] is None   # нечему доходить


def test_no_report_text_means_reach_is_unmeasured_not_false(tmp_path):
    it = _items(_scene_dir(tmp_path), None)
    assert it["report_built"] is False and it["section_title_in_report"] is None
    assert all(r["report_reach"] is None for r in it["items"].values())


def test_dashboard_brief_reach_is_measured_with_the_real_cio_brief(tmp_path):
    root = _scene_dir(tmp_path)
    carriers = DR.load_carriers(os.path.join(root, "data"), root)
    brief, why = DR.brief_for(carriers["records"])
    assert why is None and brief["available"] is True
    rows = DR.measure_items(carriers, _PLAIN_TEXT, brief)["items"]
    for name in ("Current expected net APY", "Optimal policy-compliant APY", "Yield gap", "Decision", "Reason",
                 "Recommended"):
        assert rows[name]["brief_reach"] is True, name
    for name in ("Switching cost", "Break-even", "Target allocation"):
        assert rows[name]["brief_reach"] is None, name          # слой дашборда их не несёт
    assert DR.measure_items(carriers, _PLAIN_TEXT, brief)["reach_dashboard"] == 6
    assert DR.measure_items(carriers, _PLAIN_TEXT, None)["reach_dashboard"] == 0


def test_brief_reach_for_legs_requires_names_and_amounts():
    spec = DR.ITEM_SPEC["Recommended"]
    assert DR._brief_reach(spec, _LEGS, {"available": True, "where": "+aave_v3 ($35,000), −compound_v3 ($35,000)"}) is True
    assert DR._brief_reach(spec, _LEGS, {"available": True, "where": "+aave_v3, −compound_v3"}) is False
    assert DR._brief_reach(spec, _LEGS, {"available": False}) is None
    assert DR._brief_reach(DR.ITEM_SPEC["Yield gap"], 0.4286, {"available": True, "yield_gap_pp": 0.4286}) is True
    assert DR._brief_reach(DR.ITEM_SPEC["Yield gap"], 0.4286, {"available": True, "yield_gap_pp": None}) is False


def test_live_reader_is_the_default_and_builds_the_real_digest_without_writing(tmp_path):
    root = _scene_dir(tmp_path)
    data = os.path.join(root, "data")
    before = sorted(os.listdir(data))
    guard_before = (tmp_path / "root" / "data" / DR.DIGEST_GUARD_REL).read_text(encoding="utf-8")
    doc = DR.run(root=root, card_path=_card(tmp_path, _GOOD_CARD), write=False, now=_NOW)
    assert doc["report"]["built"] is True and doc["report"]["details_chars"]
    # ⚠️ ИЗМЕНЕНО циклом #1299 (ADR-1153) С ОБОСНОВАНИЕМ, инв. #16 (а).
    # Здесь стояло `section_title_in_report is False and reach_report == 0` —
    # ЧИСЛО СТАТУС-КВО, а не предмет этого теста. Предмет назван его именем:
    # «читатель по умолчанию ЖИВОЙ и собирает настоящий дайджест, ничего не
    # записывая». Доходимость пунктов §34 обязана РАСТИ — её роста и требует
    # приказ владельца, — поэтому закреплённый ноль краснел бы от самой работы,
    # которую приказ заказывает, и учил бы её не делать.
    # Что проверяется вместо: заголовок владельца печатает ЖИВОЙ сборщик, и
    # заглушка его не печатает, — то есть его присутствие ЕСТЬ доказательство
    # живого читателя, а не снимок состояния мира. Это УСИЛЕНИЕ предмета.
    assert doc["items"]["section_title_in_report"] is True
    assert doc["items"]["reach_report"] >= 1
    assert sorted(os.listdir(data)) == before
    assert (tmp_path / "root" / "data" / DR.DIGEST_GUARD_REL).read_text(encoding="utf-8") == guard_before


def test_failing_reader_is_unmeasured_not_a_finding(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_failing)
    assert doc["report"]["built"] is False
    assert any("отчёт владельцу не собран" in u for u in doc["unmeasured"])
    assert not [f for f in doc["findings"] if f["code"].startswith("item_not_in_report")]
    assert not [f for f in doc["findings"] if f["code"] == "cio_section_absent_from_daily_report"]


# ───────────────────────────── существующие части ────────────────────────────

def test_preserved_parts_present_when_values_reach():
    pr = DR.measure_preserved(_FULL_DATA, _FULL_TEXT)
    assert pr["all_reach"] is True and all(p["kind"] == "produced" for p in pr["parts"].values())


def test_preserved_part_missing_is_named(tmp_path):
    data = dict(_FULL_DATA)
    data.pop("apy_7day_avg_pct")
    pr = DR.measure_preserved(data, _FULL_TEXT)
    assert pr["parts"]["apy_7day_avg_pct"]["kind"] == "absent" and pr["all_reach"] is False
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(_FULL_TEXT, data))
    f = next(f for f in doc["findings"] if f["code"] == "preserved_parts_missing")
    assert f["severity"] == "WARN" and "apy_7day_avg_pct" in f["message"]


def test_preserved_parts_without_report_are_unmeasured():
    pr = DR.measure_preserved(None, None)
    assert all(p["kind"] == UNMEASURED for p in pr["parts"].values())


# ── улика вердикта доходимости существующей части (ADR-1163, заказ G1122 п. 1) ──

#: Сцены существующих частей. Вердикт в первых двух ОДИН И ТОТ ЖЕ (`True`), а улика разная:
#: токен печатается тот, который реально стои́т в тексте. Третья — измеренное «не доходит»,
#: четвёртая — «НЕ ИЗМЕРЕНО» (рендера с ≥3 значащими цифрами у 36,00 $ нет ВОВСЕ).
_PRESERVED_SCENES: dict[str, tuple[dict, str]] = {
    "короткий токен": (_FULL_DATA, _FULL_TEXT),
    "полный токен": (_FULL_DATA,
                     "$102\u2009006,67 · APY 3,890 % · 7 дн. 4,123 % · aave $5,000 · compound $40,000\n"),
    "не доходит": (_FULL_DATA, "📊 отчёт без единого числа трека\n"),
    "не измерено": ({**_FULL_DATA, "equity_usd": 36.0}, _FULL_TEXT),
}


def _former_preserved_reach(key: str, kind: str, data: dict, report_text: str):
    """ПРЕЖНЯЯ мера §34 «существующие части», объявленная НЕЗАВИСИМО от правки — дословная
    копия редакции ДО неё: тонкая обёртка ``value_reaches`` БЕЗ ярлыка плюс извлечение
    сумм раскладки по ключу ``usd``.

    Объявлена здесь нарочно, а не ввезена из кода: «вердикт не сдвинулся» обязано быть
    КОНТРОЛЕМ, а не рассуждением (G1122 п. 6). Ввези ту же дверь, которой считает правка
    (``reach_evidence``), — и контроль сверял бы одно и то же с самим собой.
    """
    value = data.get(key)
    if value is None or value == {} or value == []:
        return None
    if kind == "allocation" and isinstance(value, dict):
        amounts = {k: (v.get("usd") if isinstance(v, dict) else v) for k, v in value.items()}
        return DR.value_reaches(amounts, "allocation", report_text)
    return DR.value_reaches(value, kind, report_text)


def test_preserved_evidence_does_not_move_the_verdict():
    """КОНТРОЛЬ неизменности: ``reach`` у КАЖДОЙ существующей части в ЧЕТЫРЁХ сценах равен
    независимо объявленной прежней мере. Печать улики меняет ВЫДАЧУ и не имеет права
    сдвинуть вердикт ни в одном случае (инв. #16)."""
    compared = 0
    for scene, (data, text) in _PRESERVED_SCENES.items():
        pr = DR.measure_preserved(data, text)
        for key, kind in DR.PRESERVED_PARTS:
            want = _former_preserved_reach(key, kind, data, text)
            got = pr["parts"][key].get("reach")
            assert got == want and type(got) is type(want), (scene, key, got, want)
            compared += 1
    assert compared == len(_PRESERVED_SCENES) * len(DR.PRESERVED_PARTS) >= 16, compared


def test_preserved_evidence_names_the_token_and_the_axis_at_the_same_verdict():
    """РАЗЛИЧАЮЩАЯ сцена: вердикт у ``equity_usd`` в обеих сценах ``True``, а напечатанный
    токен РАЗНЫЙ — тот, который реально стои́т в тексте. Без этой пары мутация «печатать
    токен из первого рендера перечня» выжила бы: у короткого текста она совпала бы
    случайно."""
    short = DR.measure_preserved(*_PRESERVED_SCENES["короткий токен"])["parts"]
    full = DR.measure_preserved(*_PRESERVED_SCENES["полный токен"])["parts"]
    assert short["equity_usd"]["reach"] is True and full["equity_usd"]["reach"] is True
    assert short["equity_usd"]["reach_token"] == "102,007"
    assert full["equity_usd"]["reach_token"] == "102\u2009006,67"
    assert short["equity_usd"]["reach_token"] != full["equity_usd"]["reach_token"]
    # ВТОРАЯ различающая ось того же вердикта — КАКАЯ ось его вынесла: у раскладки род
    # составной (`composite`, токена нет вовсе), у суммы — точный рендер.
    assert short["positions"]["reach"] is True and short["positions"]["reach_how"] == "composite"
    assert short["equity_usd"]["reach_how"] == "precise"
    assert short["positions"]["reach_token"] is None


def test_preserved_part_that_does_not_reach_says_why():
    """«Не доходит» ПЕРЕСТАЁТ быть голым ``False``: улика называет, сколько рендеров
    значения искали и с какой точностью. До ADR-1163 мера печатала ровно
    ``{"kind": "produced", "reach": False}``, и находка называла КЛЮЧ, не умея сказать
    ПОЧЕМУ."""
    part = DR.measure_preserved(*_PRESERVED_SCENES["не доходит"])["parts"]["equity_usd"]
    assert part["kind"] == "produced" and part["reach"] is False
    assert part["reach_how"] == "precise" and part["reach_token"] is None
    assert "рендеров значения" in part["reach_reason"]
    assert str(DR.MIN_SIGNIFICANT_DIGITS) in part["reach_reason"]


def test_preserved_unmeasured_reach_is_not_the_same_as_not_reaching():
    """ТРЕТИЙ исход различим (инв. #17): у 36,00 $ рендера с ≥3 значащими цифрами нет
    ВОВСЕ, привязать его к ярлыку нечем (ярлыка у существующей части нет), и вердикт —
    ``None`` с НАЗВАННОЙ причиной, а не ``False``."""
    part = DR.measure_preserved(*_PRESERVED_SCENES["не измерено"])["parts"]["equity_usd"]
    assert part["kind"] == "produced" and part["reach"] is None
    assert part["reach_how"] == "anchored"
    assert "ярлык" in part["reach_reason"] and "нечем" in part["reach_reason"]


def test_preserved_label_is_never_invented():
    """Ярлык у существующей части НЕ выдуман (``docs/37``): его нет, и это СКАЗАНО, а
    локальность улики честно остаётся ``unmeasured`` — ни ``own``, ни ``foreign`` она
    принять не может ни в одной сцене, потому что отнести улику не к чему."""
    seen = 0
    for scene, (data, text) in _PRESERVED_SCENES.items():
        for key, _kind in DR.PRESERVED_PARTS:
            part = DR.measure_preserved(data, text)["parts"][key]
            if part["kind"] != "produced":
                continue
            assert part["at_label"] is None, (scene, key)
            assert "выдумывать ярлык запрещено" in part["at_label_reason"], (scene, key)
            assert part["reach_locality"] == DR.EVIDENCE_UNMEASURED, (scene, key)
            assert part["reach_locality"] not in (DR.EVIDENCE_OWN, DR.EVIDENCE_FOREIGN)
            assert part["reach_locality_reason"], (scene, key)
            seen += 1
    assert seen >= 16, seen


def test_preserved_absent_part_names_the_key_the_builder_did_not_give():
    """У части, которой сборщик НЕ дал значения, причина НАЗВАНА ключом: без неё находка
    о неснятых частях печатала бы «equity_usd: None» — то есть сообщала бы о СВОЁМ
    молчании, а не о состоянии отчёта."""
    data = {k: v for k, v in _FULL_DATA.items() if k != "equity_usd"}
    part = DR.measure_preserved(data, _FULL_TEXT)["parts"]["equity_usd"]
    assert part["kind"] == "absent" and part["reach"] is None
    assert "equity_usd" in part["reason"]


def test_preserved_finding_carries_the_reason_not_only_the_key(tmp_path):
    """Находка о неснятых частях НАЗЫВАЕТ причину каждой: ключа в сообщении было
    недостаточно — читатель не мог отличить «не доходит» от «рендера нет вовсе»."""
    doc = _run(_scene_dir(tmp_path), tmp_path,
               reader=_reader_with(_PRESERVED_SCENES["не доходит"][1], _FULL_DATA))
    f = next(f for f in doc["findings"] if f["code"] == "preserved_parts_missing")
    assert f["severity"] == "WARN"
    assert "equity_usd" in f["message"] and "рендеров значения" in f["message"]


def test_preserved_locality_reason_comes_from_the_door_not_from_a_substitute():
    """РАЗЛИЧАЮЩАЯ тройка: причина локальности ДОЕЗЖАЕТ от двери, а подстановка меры
    стои́т РОВНО там, где дверь локальности не несёт вовсе.

    Зачем отдельной сценой (замер цикла #1311, прогон №1): мутация «улика вычислена и
    ВЫБРОШЕНА — ``locality, locality_reason = None, None``» ВЫЖИЛА. Вердикт она не
    двигает, и ``locality`` остаётся ``unmeasured`` во ВСЕХ сценах — потому что ярлыка у
    существующей части нет и ``own``/``foreign`` недостижимы по построению. Отличается
    РОВНО одно: ПРИЧИНА. Дверь называет измеренную («ярлык пункта не назван», «слагаемых
    N…»), а подстановка — свою («вердикт вынесла ось how=…»). Сцена, проверявшая лишь
    «причина непуста», пропускала подмену измеренной причины выдуманной — то есть
    РОВНО возврат в класс ADR-1161 под зелёным набором.
    """
    short_data, short_text = _PRESERVED_SCENES["короткий токен"]
    short = DR.measure_preserved(short_data, short_text)["parts"]
    unm = DR.measure_preserved(*_PRESERVED_SCENES["не измерено"])["parts"]
    # Дверь ОТВЕТИЛА ⇒ её причина доезжает ДОСЛОВНО (утверждение о ПЕРЕНОСЕ, а не о
    # правоте причины: поэтому сверяется и с дверью, и с названной подстрокой).
    at_door = DR.evidence_sites(short_data["equity_usd"], "money", None, short_text)
    assert short["equity_usd"]["reach_locality_reason"] == at_door["reason"]
    assert "ярлык пункта не назван" in short["equity_usd"]["reach_locality_reason"]
    assert "how=" not in short["equity_usd"]["reach_locality_reason"]
    # Составная ось несёт СВОЮ причину, а не причину точной.
    assert "слагаемых" in short["positions"]["reach_locality_reason"]
    # Дверь локальности НЕ НЕСЁТ (вердикт вынесла привязка) ⇒ подстановка НАЗЫВАЕТ ось,
    # которой вердикт получен, и это третий, отличимый исход (инв. #17).
    assert unm["equity_usd"]["reach_how"] == "anchored"
    assert "how=anchored" in unm["equity_usd"]["reach_locality_reason"]
    assert len({short["equity_usd"]["reach_locality_reason"],
                short["positions"]["reach_locality_reason"],
                unm["equity_usd"]["reach_locality_reason"]}) == 3


def test_preserved_kind_comes_from_the_declaration_not_from_a_constant(monkeypatch):
    """РАЗЛИЧАЮЩАЯ сцена на РОД значения: он берётся из объявления ``PRESERVED_PARTS``,
    а не зашит в мере.

    Сцена синтетическая НАМЕРЕННО, и это ЗАМЕР, а не удобство: у трёх сегодняшних
    не-раскладочных частей рода ``money`` и ``rate`` неразличимы ПО ПОСТРОЕНИЮ —
    ``renderings`` принимает их одной проверкой ``value_kind in ("rate", "days",
    "money")``, поэтому подмена ``money`` → ``rate`` на живых частях не меняет ни одного
    байта выдачи (замер цикла #1311: мутация «все части судятся как ставка» на прогоне №1
    ВЫЖИЛА, и её родом оказалась дыра СЦЕНЫ, а не дефект кода). Различает роды только
    такой, который ``renderings`` обрабатывает ДРУГОЙ ветвью, — ``word``: у него рендер
    есть у строки и НЕТ у числовых родов. Без этой сцены «род зашит константой» прошло бы
    молча на любой части, которую владелец объявит словом.

    Подмена перечня живёт ТОЛЬКО внутри сцены (``monkeypatch`` возвращает её сам) —
    ``.claude/rules/deployment.md`` § «СОСЕД ПО ПРОЦЕССУ».
    """
    word = "blocked_by_policy"
    monkeypatch.setattr(DR, "PRESERVED_PARTS", DR.PRESERVED_PARTS + (("cycle_status", "word"),))
    data = {**_FULL_DATA, "cycle_status": word}
    part = DR.measure_preserved(data, _FULL_TEXT + f"Cycle: last status {word}\n")["parts"]["cycle_status"]
    assert part["kind"] == "produced"
    assert part["reach"] is True, part
    assert part["reach_how"] == "precise" and part["reach_token"] == word
    # Обратная половина той же оси: тот же род у текста БЕЗ слова даёт измеренное
    # «не доходит», а не «не измерено» — то есть род действительно доехал до двери.
    away = DR.measure_preserved(data, _FULL_TEXT)["parts"]["cycle_status"]
    assert away["reach"] is False and away["reach_how"] == "precise"


def test_report_without_any_track_number_is_unmeasured_not_missing_parts(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(_PLAIN_TEXT, {}))
    assert "preserved_parts_missing" not in {f["code"] for f in doc["findings"]}
    assert any("без единого числа трека" in u for u in doc["unmeasured"])


# ───────────────────────────── свежесть ──────────────────────────────────────

def test_record_freshness_is_judged_against_the_manifest_slo(tmp_path):
    doc = _run(_scene_dir(tmp_path, records=_records(1, generated_at=_iso(40.0))), tmp_path)
    f = next(f for f in doc["findings"] if f["code"] == "stale:record")
    assert f["severity"] == "WARN" and "26.0" in f["message"]
    doc = _run(_scene_dir(tmp_path / "b"), tmp_path / "b")
    assert not [f for f in doc["findings"] if f["code"].startswith("stale:")]


def test_missing_slo_is_unmeasured_not_fresh(tmp_path):
    root = _scene_dir(tmp_path, manifest=_manifest({f"data/{DR.RECORD_REL}": 26.0}))
    doc = _run(root, tmp_path)
    assert any("отправка утреннего отчёта" in u and "не объявлен" in u for u in doc["unmeasured"])
    assert not [f for f in doc["findings"] if f["code"] == "stale:digest_sent"]


# ───────────────────────────── находки ───────────────────────────────────────

def test_section_absent_and_items_not_in_report_are_critical_and_name_the_dashboard(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    codes = {f["code"]: f for f in doc["findings"]}
    assert codes["cio_section_absent_from_daily_report"]["severity"] == "CRITICAL"
    assert "до дашборда (/api/live/books/brief, ADR-488) — 6" in codes["cio_section_absent_from_daily_report"]["message"]
    f = codes["item_not_in_report:Yield gap"]
    assert f["severity"] == "CRITICAL" and "форма ADR-808" in f["message"]
    assert "форма ADR-808" not in codes["item_not_in_report:Switching cost"]["message"]
    assert codes["item_components_only:Target allocation"]["severity"] == "CRITICAL"
    # ⚠️ ИЗМЕНЕНО циклом #1327 (ADR-1176) С ОБОСНОВАНИЕМ, инв. #16 (а) — запись в
    # `docs/journal/2026-W49.md`. Здесь стояло `codes["item_absent:Expected
    # persistence"]`, то есть ИМЯ СТАТУС-КВО: пункт был последним §34 без
    # производителя, и находка о нём была ВЕРНОЙ. ADR-1176 дал производителя, и на
    # этой короткой ленте он отвечает «не измерено» — находки `item_absent` больше
    # нет НИ ОДНОЙ, а «не измерено» прибор по построению кладёт в свой список, а не
    # в CRITICAL (инв. #17: третий исход не есть находка). Ожидание переведено на то
    # состояние, которое в мире ЕСТЬ, и причина обязана быть названа — иначе
    # «не измерено» стало бы молчанием.
    unm = " | ".join(doc["unmeasured"])
    assert "пункт «Expected persistence»" in unm, unm
    assert "дней ленты" in unm, "третий исход без НАЗВАННОЙ причины есть молчание"
    assert not [c for c in codes if c.startswith("item_absent:")], \
        "пункт §34 без производителя снова появился — это регрессия приказа владельца"
    s = codes["cio_items_declared_vs_reaching"]
    assert "производится 9" in s["message"] and "доходит 0" in s["message"]
    # Той же правкой #1327 из этой строки УБРАН клауз про «Expected persistence»: сводка
    # «не доходят» ПО ПОСТРОЕНИЮ не перечисляет род `unmeasured` (строка 1293: третий
    # исход не есть находка), поэтому ждать пункт здесь значило бы требовать от прибора
    # смешать «не измерено» с «не доходит» — ровно то, что инв. #17 запрещает. Состояние
    # пункта проверено ВЫШЕ, по списку `doc["unmeasured"]`, где ему и место.
    assert "«Target allocation»→components_only" in s["message"]
    assert "«Expected persistence»" not in s["message"], \
        "род «не измерено» попал в перечень «не доходят» — два исхода слиты (инв. #17)"
    assert "«Yield gap»→produced" in s["message"]


def test_items_that_reach_are_info_and_the_summary_names_only_the_rest(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(_render_all(_record(0))))
    codes = {f["code"]: f for f in doc["findings"]}
    assert codes["item_reaches_report:Yield gap"]["severity"] == "INFO"
    assert "cio_section_absent_from_daily_report" not in codes
    s = codes["cio_items_declared_vs_reaching"]
    assert "доходит 9" in s["message"] and "«Yield gap»" not in s["message"]
    # НАМЕРЕННАЯ правка ожидания (ADR-1174, инв. #16 — запись в журнале недели).
    # Прежде здесь стояло «Risk»→absent, и сводка его НАЗЫВАЛА. С 03.12 у пункта есть
    # производитель, а на этой сцене он отвечает «не измерено» — и сводка таких пунктов
    # НЕ НАЗЫВАЕТ намеренно (Kleene: неизвестный член в перечень измеренных отказов не
    # идёт). Ожидание сдвинуто в ту же сторону: имени в сводке нет, а причина обязана
    # лежать в третьем исходе. Ослабления нет — проверок стало ДВЕ вместо одной.
    assert "«Risk»" not in s["message"]
    assert any("«Risk»" in u and "apy_evidenced_pct" in u for u in doc["unmeasured"]), \
        doc["unmeasured"]


def test_qualifier_and_vocabulary_are_warn(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    codes = {f["code"]: f["severity"] for f in doc["findings"]}
    assert codes["item_qualifier:Current expected net APY"] == "WARN"
    assert codes["item_qualifier:Optimal policy-compliant APY"] == "WARN"
    assert codes["decision_vocabulary_differs:Decision"] == "WARN"
    doc = _run(_scene_dir(tmp_path / "b", records=_records(2, verdict="KEEP")), tmp_path / "b")
    assert "decision_vocabulary_differs:Decision" not in {f["code"] for f in doc["findings"]}


def test_low_precision_value_is_unmeasured_reach_not_a_finding(tmp_path):
    doc = _run(_scene_dir(tmp_path, records=_records(2, gain_pp=0.43)), tmp_path)
    assert any("доходимость пункта «Yield gap»" in u for u in doc["unmeasured"])
    assert "item_not_in_report:Yield gap" not in {f["code"] for f in doc["findings"]}


def test_unmeasured_items_are_not_findings(tmp_path):
    doc = _run(_scene_dir(tmp_path, records=None), tmp_path)
    assert not [f for f in doc["findings"] if f["code"].startswith("item_")]
    assert any("пункт «Yield gap»" in u for u in doc["unmeasured"])
    assert doc["counts"]["critical"] == 0


# ───────────────────────────── run / main ────────────────────────────────────

def test_run_writes_the_artifact_atomically_and_reports_the_live_shape(tmp_path):
    root = _scene_dir(tmp_path)
    doc = _run(root, tmp_path, write=True)
    assert doc["overall"] == "CRITICAL" and doc["applied"] is False
    assert doc["items"]["declared"] == 13 and doc["items"]["produced"] == 9 and doc["items"]["reach_report"] == 0
    assert doc["carriers_read"]["records"] is True and doc["carriers_read"]["digest_guard"] is True
    saved = json.loads((tmp_path / "root" / DR.REPORT_REL).read_text(encoding="utf-8"))
    assert saved["schema"] == "daily_report_census/v1" and saved["generated_at"] == _NOW.isoformat()


def test_run_no_write_leaves_no_artifact(tmp_path):
    _run(_scene_dir(tmp_path), tmp_path, write=False)
    assert not (tmp_path / "root" / DR.REPORT_REL).exists()


def test_main_returns_one_on_critical_with_the_live_reader(tmp_path, capsys):
    rc = DR.main(["--root", _scene_dir(tmp_path), "--card", _card(tmp_path, _GOOD_CARD), "--no-write",
                  "--now", _NOW.isoformat()])
    out = capsys.readouterr().out
    assert rc == 1 and "производится 9" in out and "паритет с карточкой: СОВПАЛ" in out
    for name in DR.OWNER_ITEMS:
        assert f"«{name}»:" in out


def test_main_returns_two_when_nothing_can_be_measured(tmp_path, capsys):
    root = tmp_path / "root"
    (root / "data").mkdir(parents=True)
    rc = DR.main(["--root", str(root), "--card", _card(tmp_path, _GOOD_CARD), "--no-write",
                  "--now", _NOW.isoformat()])
    assert rc == 2 and "[НЕ ИЗМЕРЕНО]" in capsys.readouterr().out


def test_main_refuses_an_unparseable_now(tmp_path, capsys):
    rc = DR.main(["--root", _scene_dir(tmp_path), "--no-write", "--now", "вчера"])
    assert rc == 2 and "НЕ ИЗМЕРЕНО" in capsys.readouterr().out


# ───────────────────────────── проба приёмки ─────────────────────────────────

def test_probe_is_registered_with_data_dir_as_input():
    assert PROBE in CA.PROBES
    assert "data_dir" in CA.probe_tree_inputs(PROBE)


def test_probe_on_the_scene_is_not_satisfied_and_names_the_items(tmp_path):
    root = _scene_dir(tmp_path)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == CA.NOT_SATISFIED
    # ⚠️ ИЗМЕНЕНО циклом #1299 (ADR-1153) С ОБОСНОВАНИЕМ, инв. #16 (а).
    # `"доходит 0"` было ЧИСЛОМ СТАТУС-КВО; предмет теста назван его именем —
    # проба НЕ УДОВЛЕТВОРЕНА и НАЗЫВАЕТ пункты. Сама форма «доходит N»
    # проверяется, число — нет: оно обязано расти по приказу владельца.
    assert "производится 9" in why and "доходит " in why
    # Какие ИМЕННО пункты не исполнены — свойство СЦЕНЫ, не этого теста: литерал
    # «Yield gap» здесь краснел от того, что в сцене разрыв стал доходить.
    # Ожидание выводится из ПРИБОРА, и тавтологию сторожит непустота перечня:
    # сцена без ни одного НЕИСПОЛНЕННОГО пункта проверку бы обнулила.
    # ⚠️ ИЗМЕНЕНО циклом #1327 (ADR-1176) С ОБОСНОВАНИЕМ, инв. #16 (а) — запись в
    # `docs/journal/2026-W49.md`. Перечень брался по РОДУ `absent`, и это было верно,
    # пока хоть один пункт §34 оставался без производителя. ADR-1176 дал последнего,
    # `absent` стал пуст, и дописать сцене пункт-сироту ради непустого списка значило
    # бы держать статус-кво, которого больше нет.
    # ПРЕДМЕТ строки — «проба НАЗЫВАЕТ то, что не исполнено», и от рода `absent` он
    # не зависел никогда. Перечень берётся по «не produced»: он ШИРЕ прежнего (ловит
    # `unmeasured` и `components_only` тоже), поэтому требование к пробе СТРОЖЕ, а не
    # слабее — она обязана назвать КАЖДЫЙ неисполненный пункт, какого бы рода он ни был.
    doc = DR.run(root=root, card_path=_card(tmp_path, _GOOD_CARD), write=False, now=_NOW)
    not_produced = [n for n, r in doc["items"]["items"].items() if r["kind"] != "produced"]
    assert not_produced, ("сцена не несёт ни одного неисполненного пункта — "
                          "проверка тавтологична")
    for name in not_produced:
        assert name in why, f"проба не НАЗЫВАЕТ неисполненный пункт: {name}"


def test_probe_satisfied_only_when_every_item_is_produced_and_reaches(tmp_path, monkeypatch):
    root = _scene_dir(tmp_path)
    real = DR.measure_items

    def all_reach(carriers, text, brief):
        doc = real(carriers, text, brief)
        for r in doc["items"].values():
            r["kind"] = "produced"
            r["report_reach"] = True
        doc["produced"] = doc["reach_report"] = len(doc["items"])
        doc["reach_report_names"] = list(doc["items"])
        return doc

    monkeypatch.setattr(DR, "measure_items", all_reach)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == CA.SATISFIED, why


def test_probe_measured_failure_outranks_an_unmeasured_item(tmp_path, monkeypatch):
    """Положительный контроль дефекта #1297: конъюнкция с ИЗМЕРЕННЫМ ложным членом ЛОЖНА.

    Сцена отключает ОБЕ половины оси читателя у одного пункта, и каждая — своей
    причиной: `gain_pp=0.43` недоступен ТОЧНОЙ половине (рендера с ≥3 значащими цифрами
    у этого числа нет ни при одном числе знаков), а ярлык «Yield gap» убран из текста
    отчёта, поэтому ПРИВЯЗКЕ (ADR-1159) привязывать нечем. Остальные двенадцать пунктов
    измерены, и среди них есть ложные — 3 `absent`, 2 `components_only`. Прежняя
    редакция пробы ставила ворота «доходимость не измерена» ПЕРЕД проверкой измеренных
    отказов и отдавала здесь `unmeasured`, то есть прятала НЕ ВЫПОЛНЕННЫЙ критерий
    приказа владельца за «нечем судить» (живой замер #1297: §34 числился в «НЕ ИЗМЕРЕНО
    3» сводки §50 при трёх отсутствующих производителях).

    Заменяет прежний `test_probe_unmeasured_reach_is_unmeasured_not_a_verdict`: его
    притязание верно только для ОБРАТНОГО случая (все известные члены истинны, один
    неизвестен), и этот случай проверяет следующий тест. Замена намеренная и объяснена
    здесь и в `docs/journal/2026-W49.md` (инв. #16).

    ⚠️ Снятие ярлыка добавлено циклом #1306 и притязание теста НЕ ослабляет: до ADR-1159
    одной недостаточной точности хватало, чтобы пункт остался НЕ ИЗМЕРЕННЫМ, — после
    того, как у оси появилась вторая половина, живой писатель печатает «• Yield gap:
    0,430 пп» и доходимость СТАЛА измеримой, то есть сцена потеряла своего неизвестного
    члена и проверяла бы уже не то. Отключены обе половины, и причина каждой названа
    (инв. #16, запись в `docs/journal/2026-W49.md`).
    """
    root = _scene_dir(tmp_path, records=_records(2, gain_pp=0.43))
    real = DR.live_report_reader

    def without_the_label(data_dir: str, now: dt.datetime):
        head, details, data, why = real(data_dir, now)
        hide = lambda s: None if s is None else s.replace("Yield gap", "Разрыв ставки")
        return hide(head), hide(details), data, why

    monkeypatch.setattr(DR, "live_report_reader", without_the_label)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == CA.NOT_SATISFIED, why
    assert "Expected persistence" in why, why       # измеренный ложный член НАЗВАН
    assert "Yield gap" in why and "НЕ ИЗМЕРЕНА" in why, why   # неизвестный член не потерян


def test_probe_measured_failure_outranks_an_unmeasured_kind(tmp_path, monkeypatch):
    """Положительный контроль ADR-1152: ВТОРОЙ сайт того же класса в ЭТОЙ же пробе.

    ADR-1151 переставил ворота `unreached` (доходимость), но ворота `unmeasured` (РОД
    пункта) остались ПЕРЕД измеренным отказом — половина починки, оставившая второй сайт.
    Нашла его перепись `scripts/unmeasured_gate_order_census.py` вместе с тремя соседями.

    Сцена: у одного пункта род НЕ ИЗМЕРЕН, у другого отказ ИЗМЕРЕН (`absent`), остальные
    производятся и доходят ⇒ `not_satisfied`, и неизмеренный РОД назван РЯДОМ.
    """
    root = _scene_dir(tmp_path)
    real = DR.measure_items

    def mixed(carriers, text, brief):
        doc = real(carriers, text, brief)
        names = sorted(doc["items"])
        for r in doc["items"].values():
            r["kind"] = "produced"
            r["report_reach"] = True
        doc["items"][names[0]]["kind"] = CA.UNMEASURED
        doc["items"][names[0]]["reason"] = "род не измерен по построению сцены"
        doc["items"][names[1]]["kind"] = "absent"
        return doc

    monkeypatch.setattr(DR, "measure_items", mixed)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == CA.NOT_SATISFIED, why
    assert "absent" in why, why                           # измеренный ложный член НАЗВАН
    assert "род пункта НЕ ИЗМЕРЕН" in why, why            # неизвестный член не потерян


def test_probe_unmeasured_kind_is_unmeasured_when_every_other_item_holds(tmp_path, monkeypatch):
    """Обратная половина пары для оси РОДА: один род неизвестен, остальное истинно."""
    root = _scene_dir(tmp_path)
    real = DR.measure_items

    def all_hold_but_one_kind(carriers, text, brief):
        doc = real(carriers, text, brief)
        for r in doc["items"].values():
            r["kind"] = "produced"
            r["report_reach"] = True
        first = sorted(doc["items"])[0]
        doc["items"][first]["kind"] = CA.UNMEASURED
        doc["items"][first]["reason"] = "род не измерен по построению сцены"
        return doc

    monkeypatch.setattr(DR, "measure_items", all_hold_but_one_kind)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == UNMEASURED, why
    assert "род пункта не измерен" in why and "ИЗМЕРЕННОГО отказа нет" in why, why


def test_probe_unmeasured_reach_is_unmeasured_when_every_other_item_holds(tmp_path, monkeypatch):
    """Обратная половина пары: все ИЗМЕРЕННЫЕ члены истинны, один неизвестен ⇒ НЕ ИЗМЕРЕНО.

    Неизвестный член не даёт сказать «исполнено» — ровно тот случай, для которого прежнее
    притязание было верно, и он остаётся закреплённым.
    """
    root = _scene_dir(tmp_path)
    real = DR.measure_items

    def all_reach_but_one(carriers, text, brief):
        doc = real(carriers, text, brief)
        for r in doc["items"].values():
            r["kind"] = "produced"
            r["report_reach"] = True
        doc["items"]["Yield gap"]["report_reach"] = None
        return doc

    monkeypatch.setattr(DR, "measure_items", all_reach_but_one)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == UNMEASURED, why
    assert "Yield gap" in why and "ИЗМЕРЕННОГО отказа нет" in why, why


def test_probe_without_records_or_report_is_unmeasured(tmp_path, monkeypatch):
    root = _scene_dir(tmp_path, records=None)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == UNMEASURED and "не прочитана" in why
    monkeypatch.setattr(DR, "live_report_reader", _reader_failing)
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(_scene_dir(tmp_path / "b"), "data"))
    assert verdict == UNMEASURED and "не собран" in why


def test_probe_refuses_an_argument():
    verdict, why = CA.run_probe(f"{PROBE}:foo")
    assert verdict == UNMEASURED and "аргумент" in why


def test_probe_is_not_a_substring_check(tmp_path):
    """Файл с нужными словами, но без структуры ленты — не производитель."""
    root = _scene_dir(tmp_path, records=None)
    (tmp_path / "root" / "data" / DR.RECORD_REL).write_text(
        "book_apy_pp target_apy_pp gain_pp verdict HOLD 🧠 Portfolio CIO\n", encoding="utf-8")
    verdict, why = CA.run_probe(PROBE, data_dir=os.path.join(root, "data"))
    assert verdict == UNMEASURED
