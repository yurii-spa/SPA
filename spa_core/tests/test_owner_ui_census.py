"""Батарея §36 ТЗ «Portfolio CIO» — ``spa_core/analytics/owner_ui_census.py``.

Каждый запрещённый класс и каждый вывод владельца проверяется в обе стороны: сцена, где
основной экран ЧИСТ и вывод ДОХОДИТ (читатель сцены печатает значения словами владельца), и
сцена, где класс присутствует / производителя нет / вывод не доходит — с названным звеном.
Литеральных дат нет: отметки носителей строятся от одного якоря ``_NOW`` (время — вход, не
часы). Сборщик отчёта — ВХОД ``reader=``, рендеримые ключи дашборда — ВХОД ``page_keys=``;
живые зовутся ровно в тех тестах, чей предмет — они сами.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import textwrap
from typing import Any
from unittest import mock

from spa_core.analytics import owner_ui_census as OU
from spa_core.analytics.transaction_economics import UNMEASURED
from spa_core.monitoring import card_acceptance as CA

PROBE = "owner_main_screen_is_owner_first"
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
    35. Paper APY cleanup
    что-то
    36. Owner UI
    Следовать owner-first принципу.
    Owner не должен видеть:
    optimizer internals
    JSON
    policy hashes
    technical IDs
    implementation paths
    internal states
    на основном экране.
    Основной вывод:
    Текущая доходность

    Потенциальная доходность

    Есть ли проблема

    Что система предлагает сделать

    <!-- источник: inbox-x.md строки 1-2 -->

    Сколько это даст

    Сколько стоит

    Когда окупится

    Изменится ли риск

    Нужна ли моя реакция
    Technical details скрыть в:
    Подробнее


    ⸻


    37. Testing scenarios
    """

# ───────────────────────────── сцена каталога данных ─────────────────────────

_LEGS = [{"delta_usd": 9545.0, "direction": "increase", "protocol": "aave_v3"},
         {"delta_usd": -9545.0, "direction": "decrease", "protocol": "compound_v3"}]
_REASONS = ["gain_below_band:0.104pp<0.500pp", "payback_too_long:196.2d"]


def _record(i: int, **over) -> dict:
    r = {"schema": "shadow-hist-v2", "cycle_date": _D[i % len(_D)], "generated_at": _iso(1.0 + i),
         "decision_id": f"adr060-shadow-{_D[i % len(_D)]}", "book_id": "conservative",
         "verdict": "HOLD", "book_apy_pp": 3.905455, "target_apy_pp": 4.008985, "gain_pp": 0.10353,
         "capital_usd": 100000.0, "cost_usd": 55.65, "payback_days": 196.2,
         "turnover_usd": 15000.0, "turnover_frac": 0.15, "legs": list(_LEGS), "reasons": list(_REASONS),
         "current_positions": {"aave_v3": 5000.0, "compound_v3": 40000.0},
         "target_positions": {"aave_v3": 14545.0, "compound_v3": 30455.0},
         "gates": {"has_legs": True, "target_fully_evidenced": True}, "apy_unevidenced": [],
         "admissible_trim": {"policy": {"approved": True}}, "policy_version": "v1.2", "mode": "paper"}
    r.update(over)
    return r


def _records(n=3, **over) -> list:
    return [_record(i, **over) for i in range(n)]


def _track() -> dict:
    return {"daily": [{"date": _D[i], "open_equity": 100000.0 + i, "close_equity": 100500.0 + i,
                       "equity": 100500.0 + i, "positions": {"aave_v3": 5000.0, "compound_v3": 40000.0},
                       "apy_today": 4.0} for i in range(3)]}


def _health(status="WARNING") -> dict:
    return {"overall_status": status, "generated_at": _iso(1.0), "domains": {}}


def _scene_dir(tmp, *, records: Any = "default", track: Any = "default", health: Any = "default") -> str:
    root = tmp / "root"
    data = root / "data"
    data.mkdir(parents=True, exist_ok=True)       # сцена перестраивается в том же tmp_path
    for rel in (OU.RECORD_REL, OU.TRACK_REL, OU.SYSTEM_HEALTH_REL):
        (data / rel).unlink(missing_ok=True)
    if records == "default":
        records = _records()
    if records is not None:
        (data / OU.RECORD_REL).write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    tr = _track() if track == "default" else track
    if tr is not None:
        (data / OU.TRACK_REL).write_text(json.dumps(tr), encoding="utf-8")
    h = _health() if health == "default" else health
    if h is not None:
        (data / OU.SYSTEM_HEALTH_REL).write_text(json.dumps(h), encoding="utf-8")
    return str(root)


# ───────────────────────────── читатели сцены ────────────────────────────────

#: Основной экран, на котором ВСЕ девять выводов стоят словами владельца и ни одного
#: запрещённого класса нет. Значения — из `_record(0)`; `apy_today_pct` — из `data`.
_CLEAN_MAIN = ("🟠 Система: есть предупреждения · аварий нет\n"
               "APY сегодня 3,83 % · возможная доходность 4,01 %\n"
               "Система предлагает оставить как есть: разрыв 0,104 пп, переложить стоило бы $55,65 "
               "и окупилось бы за 196 дней; риск не меняется; реакция не нужна.\n"
               "📄 Подробности — следующим сообщением.")
_CLEAN_DETAILS = "📊 отчёт за день\nПозиции: Compound V3 $40,000\n"
#: С ADR-1173 у двух ПОСЛЕДНИХ выводов §36 есть производитель, и носитель у них — ключ
#: ``data`` сборщика отчёта. Сцена объявляет их значения ЗДЕСЬ, потому что текст
#: ``_CLEAN_MAIN`` эти фразы уже печатал («риск не меняется; реакция не нужна») — то
#: есть сцена и прежде изображала ПОЛНЫЙ экран, а производителя у двух выводов в мире
#: не было. Фразы берутся у производителя, а не набираются здесь: разойдись написание —
#: сцена объявила бы дошедшим то, чего словарь владельца не знает.
_CLEAN_DATA = {"apy_today_pct": 3.8286, "equity_usd": 102017.0,
               "owner_risk_shift_phrase": "риск не меняется",
               "owner_reaction_phrase": "реакция не нужна"}

#: Тот же сборщик, но БЕЗ двух производителей §36 — сцена «производителя не позвали».
#: Нужна отдельным объявлением, потому что в мире этого состояния больше нет: механика
#: `absent` обязана остаться проверенной, а опираться на живой дефект она не может.
_DATA_NO_PRODUCERS = {k: v for k, v in _CLEAN_DATA.items()
                      if k not in ("owner_risk_shift_phrase", "owner_reaction_phrase")}


def _spec_with_phrases(output: str, phrases: tuple) -> dict:
    """``OUTPUT_SPEC`` с ДРУГИМ словарём фраз у одного вывода — для контроля сужения."""
    spec = {name: dict(row) for name, row in OU.OUTPUT_SPEC.items()}
    spec[output]["phrases"] = phrases
    return spec

#: Живой заголовок 11.11 в сокращении — на нём три запрещённых отрезка и два вывода.
_LIVE_MAIN = ("🟠 Система: есть предупреждения — предупреждения: данные\n"
              "⚠️ Нарушение: доходность 3.19 % ниже медианы eligible-набора 4.62 % (ECON-10, compound_v3)\n"
              "🧑‍⚖️ Ждут тебя: карточек 12\n"
              "APY сегодня 3,83 % · среднее за 7 дн. 4,00 %\n"
              "📄 Подробности — следующим сообщением.")
_LIVE_DETAILS = ("📊 отчёт\n⚡ Цикл: ok\n🏛 Офис: постура YELLOW\n"
                 "• ⚠️ Agent WARNING (not stopped): com.spa.orchestrator ×2\n")

_PAGE_KEYS = ["available", "current_apy_pp", "cycle_date", "numbers_evidenced", "numbers_missing",
              "optimal_apy_pp", "verdict", "why", "why_now", "yield_gap_pp"]


def _reader_with(main: str, details: str = _CLEAN_DETAILS, data: dict | None = None):
    def read(data_dir: str, now: dt.datetime):
        return main, details, dict(_CLEAN_DATA if data is None else data), None
    return read


def _reader_failing(data_dir: str, now: dt.datetime):
    return None, None, None, "сборщик сцены отказал"


def _run(root: str, tmp, *, reader=None, card=_GOOD_CARD, now=_NOW, write=False, page_keys=_PAGE_KEYS) -> dict:
    return OU.run(root=root, card_path=_card(tmp, card), write=write, now=now,
                  reader=reader if reader is not None else _reader_with(_CLEAN_MAIN), page_keys=page_keys)


def _rows(doc: dict) -> dict:
    return doc["outputs"]["outputs"]


def _codes(doc: dict) -> set:
    return {f["code"] for f in doc["findings"]}


# ───────────────────────────── паритет с карточкой ────────────────────────────

def test_parity_agrees_on_the_owner_section(tmp_path):
    p = OU.parity(_card(tmp_path, _GOOD_CARD))
    assert p["agrees"] is True, p["mismatches"]
    parsed = p["parsed"]
    assert parsed["forbidden"] == list(OU.FORBIDDEN_CLASSES) and len(parsed["forbidden"]) == OU.FORBIDDEN_CLASSES_DECLARED
    assert parsed["outputs"] == list(OU.OWNER_OUTPUTS) and len(parsed["outputs"]) == OU.OWNER_OUTPUTS_DECLARED
    assert parsed["hide_in"] == [OU.OWNER_HIDE_WORD]
    assert p["order_undercount"] is None and p["order_tail_read"] is True


def test_html_comment_inside_the_outputs_list_is_not_an_output(tmp_path):
    parsed = OU.owner_section_from_card(_card(tmp_path, _GOOD_CARD))
    assert not [o for o in parsed["outputs"] if o.startswith("<!--")]
    assert len(parsed["outputs"]) == 9


def test_forbidden_list_difference_is_a_mismatch(tmp_path):
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("policy hashes\n", "")))
    assert p["agrees"] is False and any("запрещённые классы" in m for m in p["mismatches"])


def test_outputs_list_difference_is_a_mismatch(tmp_path):
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("Когда окупится\n", "")))
    assert p["agrees"] is False and any("выводы основного экрана" in m for m in p["mismatches"])


def test_hide_word_principle_and_tail_are_checked(tmp_path):
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("Подробнее\n", "Детали\n")))
    assert any("Подробнее" in m for m in p["mismatches"])
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("Следовать owner-first принципу.\n", "")))
    assert any("owner-first" in m for m in p["mismatches"])
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("на основном экране.\n", "везде.\n")))
    assert any("на основном экране" in m for m in p["mismatches"])


def test_missing_lead_lines_are_mismatches(tmp_path):
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("Owner не должен видеть:", "Owner не видит:")))
    assert any("Owner не должен видеть" in m for m in p["mismatches"])
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("Основной вывод:", "Главный вывод:")))
    assert any("Основной вывод" in m for m in p["mismatches"])


def test_missing_second_boundary_is_unmeasured_not_a_count(tmp_path):
    p = OU.parity(_card(tmp_path, _GOOD_CARD.replace("37. Testing scenarios", "37. Другое")))
    assert p["agrees"] is None and "вторая граница" in p["parsed"]["reason"]


def test_unreadable_card_is_unmeasured(tmp_path):
    p = OU.parity(str(tmp_path / "нет.md"))
    assert p["agrees"] is None and "не прочитана" in p["parsed"]["reason"]


# ───────────────────────────── детекторы запрещённых классов ─────────────────

def test_clean_owner_text_has_no_forbidden_class():
    d = OU.detect_classes(_CLEAN_MAIN)
    assert d["measured"] is True and d["total"] == 0, d["hits"]


def test_each_forbidden_class_is_detected_and_named():
    samples = {
        "implementation paths": "см. spa_core/paper_trading/cio_brief.py и data/x.json",
        "JSON": 'ответ: {"verdict": "HOLD", "gain": 0.1}',
        "policy hashes": "отпечаток d458d912af; policy_version v1.2",
        "optimizer internals": "причина gain_below_band:0.104pp<0.500pp, поле target_apy_pp, tuner",
        "technical IDs": "ECON-10 у compound_v3; агент com.spa.orchestrator; cycle-94199; "
                         "7da72d09-56ca-4ec5-a45f-59114353e487; adr060-shadow-2026-11-11",
        "internal states": "вердикт HOLD, стоп-кран SOFT_DERISK, статус CRITICAL",
    }
    for cls, text in samples.items():
        d = OU.detect_classes(text)
        assert d["hits"][cls], (cls, d["hits"])


def test_one_span_falls_into_exactly_one_class():
    # код причины — внутренности оптимизатора; тот же snake_case не должен ВТОРОЙ раз стать технич. ID
    d = OU.detect_classes("gain_below_band:0.104pp<0.500pp")
    assert d["hits"]["optimizer internals"] == ["gain_below_band:0.104pp<0.500pp"]
    assert d["hits"]["technical IDs"] == [] and d["total"] == 1
    # путь к файлу — путь, а не идентификатор и не хэш
    d = OU.detect_classes("файл data/allocation_rationale_history.jsonl")
    assert d["hits"]["implementation paths"] and not d["hits"]["technical IDs"]


def test_owner_decision_words_are_not_internal_states():
    d = OU.detect_classes("Decision: KEEP · альтернатива REBALANCE")
    assert d["total"] == 0, d["hits"]


def test_numbers_dates_and_money_are_not_hashes_or_ids():
    d = OU.detect_classes("$102,017 · +1,88 % · 2026-11-11 · 141 дн. · 07:10 · 3.19 %")
    assert d["total"] == 0, d["hits"]
    # длинное ЧИСЛО (8 цифр без буквы) — не хэш: отпечаток обязан нести хотя бы одну букву a…f
    d = OU.detect_classes("отметка 20261111 · сумма 10000000 · d458d912")
    assert d["hits"]["policy hashes"] == ["d458d912"], d["hits"]


def test_russian_prose_with_underscore_is_named_so_it_can_be_disputed():
    # детектор ошибается в сторону находки и ПЕЧАТАЕТ отрезок — спорить можно глазами
    d = OU.detect_classes("статус site_freshness")
    assert d["hits"]["technical IDs"] == ["site_freshness"]


def test_empty_screen_is_unmeasured_not_clean():
    d = OU.detect_classes(None)
    assert d["measured"] is False and d["total"] is None


def test_live_headline_shape_yields_three_spans_in_two_classes():
    d = OU.detect_classes(_LIVE_MAIN)
    assert d["hits"]["optimizer internals"] == ["eligible"]
    assert d["hits"]["technical IDs"] == ["ECON-10", "compound_v3"]
    assert d["total"] == 3 and d["classes_present"] == ["optimizer internals", "technical IDs"]


# ───────────────────────────── поверхности ───────────────────────────────────

def test_clean_scene_is_free_of_forbidden_classes_on_the_main_screen(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    main = doc["surfaces"]["surfaces"][OU.SURFACE_MAIN]
    assert main["total"] == 0
    assert "main_screen_free_of_forbidden_classes" in _codes(doc)
    assert not [c for c in _codes(doc) if c.startswith("forbidden_on_main_screen")]


def test_live_shaped_headline_is_critical_per_class_on_the_main_screen(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(_LIVE_MAIN, _LIVE_DETAILS))
    codes = _codes(doc)
    assert "forbidden_on_main_screen:optimizer internals" in codes
    assert "forbidden_on_main_screen:technical IDs" in codes
    assert "forbidden_on_main_screen:internal states" not in codes
    sev = {f["code"]: f["severity"] for f in doc["findings"]}
    assert sev["forbidden_on_main_screen:technical IDs"] == "CRITICAL"
    assert doc["overall"] == "CRITICAL"


def test_details_message_may_carry_technical_classes_as_info(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(_CLEAN_MAIN, _LIVE_DETAILS))
    fnd = {f["code"]: f for f in doc["findings"]}
    assert fnd["technical_details_in_details_message"]["severity"] == "INFO"
    assert "internal states" in fnd["technical_details_in_details_message"]["message"]
    assert not [c for c in fnd if c.startswith("forbidden_on_main_screen")]


def test_details_separation_is_measured_from_the_headline(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    assert doc["surfaces"]["details_separated"] is True
    no_footer = _CLEAN_MAIN.replace("📄 Подробности — следующим сообщением.", "")
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(no_footer))
    assert doc["surfaces"]["details_separated"] is False
    assert "details_not_announced" in _codes(doc)


def test_dashboard_judges_only_rendered_keys_and_names_hidden_ones(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    dash = doc["surfaces"]["surfaces"][OU.SURFACE_DASHBOARD]
    # `why` рендерится и несёт коды причин; `verdict` — HOLD
    assert dash["hits"]["optimizer internals"] == sorted(_REASONS)
    assert dash["hits"]["internal states"] == ["HOLD"]
    sev = {f["code"]: f["severity"] for f in doc["findings"]}
    assert sev["forbidden_on_dashboard:optimizer internals"] == "WARN"
    hidden = doc["surfaces"]["dashboard_carried_not_rendered"]
    assert "decision_id" in hidden and "policy_version" in hidden and "mode" in hidden
    assert "dashboard_carries_but_hides" in _codes(doc)


def test_dashboard_with_only_clean_keys_rendered_is_clean(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, page_keys=["current_apy_pp", "optimal_apy_pp", "yield_gap_pp"])
    assert doc["surfaces"]["surfaces"][OU.SURFACE_DASHBOARD]["total"] == 0
    assert "dashboard_free_of_forbidden_classes" in _codes(doc)


def test_dashboard_rendered_keys_are_read_from_the_page(tmp_path):
    root = tmp_path / "root"
    page = root / OU.DASHBOARD_PAGE_REL
    page.parent.mkdir(parents=True)
    page.write_text("const x = br.verdict + br.why; if (br.available) {} br.yield_gap_pp", encoding="utf-8")
    keys, why = OU.dashboard_rendered_keys(str(root))
    assert why is None and keys == ["available", "verdict", "why", "yield_gap_pp"]
    page.write_text("ничего про brief", encoding="utf-8")
    keys, why = OU.dashboard_rendered_keys(str(root))
    assert keys is None and "НЕ ИЗМЕРЕНО" in why
    keys, why = OU.dashboard_rendered_keys(str(tmp_path / "нет"))
    assert keys is None and "не прочитана" in why


def test_unreadable_page_makes_dashboard_unmeasured_not_clean(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, page_keys=None)
    assert doc["surfaces"]["surfaces"][OU.SURFACE_DASHBOARD]["measured"] is False
    assert any("рендеримые ключи дашборда" in u for u in doc["unmeasured"])
    assert "dashboard_free_of_forbidden_classes" not in _codes(doc)


# ───────────────────────────── выводы владельца ──────────────────────────────

def test_clean_scene_puts_all_nine_produced_outputs_on_the_main_screen(tmp_path):
    """С ADR-1173 производитель есть у ВСЕХ ДЕВЯТИ выводов §36, и чистая сцена обязана
    донести все девять. Прежняя редакция ждала семи и двух `absent` — она закрепляла
    положение дел, а не требование владельца."""
    doc = _run(_scene_dir(tmp_path), tmp_path)
    o = doc["outputs"]
    assert o["declared"] == 9 and o["produced"] == 9 and o["reach_main"] == 9, o
    rows = _rows(doc)
    for name in OU.OWNER_OUTPUTS:
        assert rows[name]["kind"] == "produced" and rows[name]["main_reach"] is True, (name, rows[name])
    # и обратная половина: тот же экран, но сборщик не позвал производителей ⇒ семь и два
    doc = _run(_scene_dir(tmp_path), tmp_path,
               reader=_reader_with(_CLEAN_MAIN, data=_DATA_NO_PRODUCERS))
    o = doc["outputs"]
    assert o["produced"] == 7 and o["reach_main"] == 7, o
    for name in ("Изменится ли риск", "Нужна ли моя реакция"):
        assert _rows(doc)[name]["kind"] == "absent"


def test_live_shaped_headline_reaches_two_outputs(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(_LIVE_MAIN, _LIVE_DETAILS))
    assert doc["outputs"]["reach_main_names"] == ["Текущая доходность", "Есть ли проблема"]
    rows = _rows(doc)
    assert rows["Сколько стоит"]["main_reach"] is False
    assert "output_not_on_main_screen:Сколько стоит" in _codes(doc)
    assert "outputs_declared_vs_on_main_screen" in _codes(doc)


def test_internal_verdict_word_on_the_screen_is_not_the_owner_answer(tmp_path):
    main = _CLEAN_MAIN.replace(
        "Система предлагает оставить как есть: разрыв 0,104 пп, переложить стоило бы $55,65 "
        "и окупилось бы за 196 дней",
        "Вердикт: HOLD: разрыв 0,104 пп, цена хода $55,65, окупаемость 196 дней")
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(main))
    rows = _rows(doc)
    assert rows["Что система предлагает сделать"]["main_reach"] is False
    assert "forbidden_on_main_screen:internal states" in _codes(doc)


def test_problem_answer_is_a_phrase_from_the_owner_vocabulary(tmp_path):
    main = _CLEAN_MAIN.replace("🟠 Система: есть предупреждения · аварий нет", "статус WARNING")
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(main))
    assert _rows(doc)["Есть ли проблема"]["main_reach"] is False


def test_number_reach_needs_three_significant_digits(tmp_path):
    # «4,0» вместо «4,01» — рендера с тремя значащими цифрами нет: НЕ ИЗМЕРЕНО, не «доходит»
    main = _CLEAN_MAIN.replace("возможная доходность 4,01 %", "возможная доходность 4,0 %")
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(main))
    assert _rows(doc)["Потенциальная доходность"]["main_reach"] is False
    recs = _records(target_apy_pp=0.43)
    doc = _run(_scene_dir(tmp_path, records=recs), tmp_path, reader=_reader_with(main.replace("4,0 %", "0,43 %")))
    assert _rows(doc)["Потенциальная доходность"]["main_reach"] is None
    assert any("Потенциальная доходность" in u for u in doc["unmeasured"])


def test_output_reaching_details_or_dashboard_is_named_in_the_finding(tmp_path):
    main = _CLEAN_MAIN.replace("переложить стоило бы $55,65", "переложить стоило бы немного")
    details = _CLEAN_DETAILS + "стоимость $55,65\n"
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(main, details))
    f = {x["code"]: x for x in doc["findings"]}["output_not_on_main_screen:Сколько стоит"]
    assert "доходит до «Подробнее»" in f["message"]
    main2 = _CLEAN_MAIN.replace("возможная доходность 4,01 %", "")
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(main2))
    f = {x["code"]: x for x in doc["findings"]}["output_not_on_main_screen:Потенциальная доходность"]
    assert "дашборда" in f["message"] and "ADR-808" in f["message"]


def test_field_absent_from_every_record_is_absent_with_the_ledger_named(tmp_path):
    recs = [{k: v for k, v in r.items() if k != "payback_days"} for r in _records()]
    doc = _run(_scene_dir(tmp_path, records=recs), tmp_path)
    r = _rows(doc)["Когда окупится"]
    assert r["kind"] == "absent" and "payback_days" in r["reason"]
    assert "output_absent:Когда окупится" in _codes(doc)


def test_third_outcome_is_read_from_the_ledger(tmp_path):
    recs = _records()
    recs[0]["payback_days"] = None
    doc = _run(_scene_dir(tmp_path, records=recs), tmp_path)
    r = _rows(doc)["Когда окупится"]
    assert r["kind"] == "produced" and r["third_outcome"].startswith("наблюдён")
    doc = _run(_scene_dir(tmp_path), tmp_path)
    assert _rows(doc)["Когда окупится"]["third_outcome"].startswith("не наблюдён")


def test_current_yield_comes_from_the_report_data_not_the_record(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_with(_CLEAN_MAIN, data={"equity_usd": 1.0}))
    r = _rows(doc)["Текущая доходность"]
    assert r["kind"] == "absent" and "apy_today_pct" in r["carrier"]


def test_problem_output_comes_from_system_health(tmp_path):
    doc = _run(_scene_dir(tmp_path, health=None), tmp_path)
    r = _rows(doc)["Есть ли проблема"]
    assert r["kind"] == UNMEASURED and OU.SYSTEM_HEALTH_REL in r["reason"]
    doc = _run(_scene_dir(tmp_path, health={"generated_at": _iso(1.0)}), tmp_path)
    assert _rows(doc)["Есть ли проблема"]["kind"] == "absent"


def test_queue_counter_alone_does_not_make_the_reaction_output_reach(tmp_path):
    """Счётчик ОЧЕРЕДИ («Ждут тебя: карточек 12») на вопрос владельца НЕ отвечает.

    Прежняя редакция этой сцены закрепляла ПОЛОЖЕНИЕ ДЕЛ до ADR-1173 («производителя
    нет, а фраза очереди есть») и опиралась на словарь из пяти фраз, в котором «Ждут
    тебя» стоя́ло. Теперь производитель ЕСТЬ, и сцена закрепляет утверждение СИЛЬНЕЕ:
    экран, на котором стои́т ТОЛЬКО счётчик очереди, этот вывод НЕ доносит.

    Это и есть положительный контроль сужения словаря (инв. #16): с прежними пятью
    фразами `phrase_on_main_screen` был бы `True` от чужой строки, и мерка объявила бы
    дошедшим вывод, которого на экране нет.
    """
    doc = _run(_scene_dir(tmp_path), tmp_path,
               reader=_reader_with(_LIVE_MAIN, _LIVE_DETAILS, data=_DATA_NO_PRODUCERS))
    r = _rows(doc)["Нужна ли моя реакция"]
    assert r["kind"] == "absent", r
    assert r["phrase_on_main_screen"] is False, r        # «Ждут тебя» словарём НЕ принято
    assert r["main_reach"] is None, r
    f = {x["code"]: x for x in doc["findings"]}["output_absent:Нужна ли моя реакция"]
    assert "производитель не позван" in f["message"], f
    # и обратная половина: ТОТ ЖЕ экран с прежним широким словарём дал бы `True` —
    # то есть сужение несущее, а не косметика
    with mock.patch.object(OU, "OUTPUT_SPEC", _spec_with_phrases(
            "Нужна ли моя реакция", ("Ждут тебя",) + OU.REACTION_PHRASES)):
        wide = _run(_scene_dir(tmp_path), tmp_path,
                    reader=_reader_with(_LIVE_MAIN, _LIVE_DETAILS, data=_DATA_NO_PRODUCERS))
    assert _rows(wide)["Нужна ли моя реакция"]["phrase_on_main_screen"] is True


def test_qualifiers_are_warns_not_criticals(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    sev = {f["code"]: f["severity"] for f in doc["findings"]}
    assert sev["output_qualifier:Потенциальная доходность"] == "WARN"
    assert sev["output_qualifier:Что система предлагает сделать"] == "WARN"
    # а вывод БЕЗ производителя — CRITICAL: владелец заказал его словами §36, и его нечем
    # напечатать. С ADR-1173 производитель есть у всех девяти, поэтому это состояние
    # подаётся СЦЕНОЙ (сборщик без двух ключей), а не берётся из живого дефекта.
    doc = _run(_scene_dir(tmp_path), tmp_path,
               reader=_reader_with(_CLEAN_MAIN, data=_DATA_NO_PRODUCERS))
    sev = {f["code"]: f["severity"] for f in doc["findings"]}
    assert sev["output_absent:Изменится ли риск"] == "CRITICAL"
    assert sev["output_absent:Нужна ли моя реакция"] == "CRITICAL"


def test_dashboard_reach_is_false_when_the_page_hides_the_key(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    rows = _rows(doc)
    assert rows["Сколько стоит"]["dashboard_reach"] is False          # how_much не рендерится
    assert rows["Потенциальная доходность"]["dashboard_reach"] is True
    assert rows["Когда окупится"]["dashboard_reach"] is None            # ключа у слоя нет


# ───────────────────────────── третий исход прибора ──────────────────────────

def test_report_not_built_is_unmeasured_not_a_dirty_screen(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_failing)
    assert doc["surfaces"]["surfaces"][OU.SURFACE_MAIN]["measured"] is False
    assert not [c for c in _codes(doc) if c.startswith("forbidden_on_main_screen")]
    assert "main_screen_free_of_forbidden_classes" not in _codes(doc)
    assert any("не собран" in u for u in doc["unmeasured"])
    assert doc["outputs"]["main_screen_built"] is False
    assert "outputs_declared_vs_on_main_screen" not in _codes(doc)


def test_empty_ledger_makes_record_outputs_unmeasured(tmp_path):
    doc = _run(_scene_dir(tmp_path, records=None), tmp_path)
    rows = _rows(doc)
    assert rows["Сколько стоит"]["kind"] == UNMEASURED
    assert rows["Текущая доходность"]["kind"] == "produced"     # сборщик отчёта — другой носитель
    assert doc["carriers_read"]["records"] is False


def test_card_mismatch_is_a_warn_not_a_block(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path, card=_GOOD_CARD.replace("JSON\n", ""))
    assert "card_parity_mismatch" in _codes(doc)
    assert doc["outputs"]["declared"] == 9


def test_overall_and_exit_codes(tmp_path):
    # чистый экран и ВСЕ ДЕВЯТЬ выводов на месте ⇒ ни одного CRITICAL (ADR-1173);
    # остаются WARN-оговорки, и прибор обязан отвечать WARNING, а не OK
    doc = _run(_scene_dir(tmp_path), tmp_path)
    assert doc["overall"] == "WARNING", doc["counts"]
    assert doc["counts"]["critical"] == 0, [f["code"] for f in doc["findings"]]
    # а сцена без двух производителей — по-прежнему CRITICAL
    doc = _run(_scene_dir(tmp_path), tmp_path,
               reader=_reader_with(_CLEAN_MAIN, data=_DATA_NO_PRODUCERS))
    assert doc["overall"] == "CRITICAL"
    doc = _run(_scene_dir(tmp_path), tmp_path, reader=_reader_failing, page_keys=None)
    assert doc["overall"] in ("CRITICAL", "WARNING", "UNCHECKED")


def test_main_exit_codes(tmp_path, capsys):
    root = _scene_dir(tmp_path)
    card = _card(tmp_path, _GOOD_CARD)
    rc = OU.main(["--root", root, "--card", card, "--no-write", "--now", _NOW.isoformat()])
    assert rc == 1
    out = capsys.readouterr().out
    assert "§36" in out and "основной экран собран" in out
    assert OU.main(["--root", root, "--card", card, "--no-write", "--now", "вчера"]) == 2


def test_write_puts_the_artifact_at_report_rel(tmp_path):
    root = _scene_dir(tmp_path)
    OU.run(root=root, card_path=_card(tmp_path, _GOOD_CARD), write=True, now=_NOW,
           reader=_reader_with(_CLEAN_MAIN), page_keys=_PAGE_KEYS)
    doc = json.loads((tmp_path / "root" / OU.REPORT_REL).read_text(encoding="utf-8"))
    assert doc["schema"] == "owner_ui_census/v1" and doc["applied"] is False


def test_declared_block_names_surfaces_and_order(tmp_path):
    doc = _run(_scene_dir(tmp_path), tmp_path)
    d = doc["declared"]
    assert d["forbidden_declared"] == 6 and d["outputs_declared"] == 9 and d["hide_in"] == "Подробнее"
    assert d["surfaces"] == [OU.SURFACE_MAIN, OU.SURFACE_DETAILS, OU.SURFACE_DASHBOARD]
    assert d["order_g969_named"]["tail_read"] is True


# ───────────────────────────── живые читатели (предмет — они сами) ───────────

def test_live_report_reader_builds_the_digest_without_writing(tmp_path):
    root = _scene_dir(tmp_path)
    data = os.path.join(root, "data")
    before = sorted(os.listdir(data))
    headline, details, d, why = OU.drc.live_report_reader(data, _NOW)
    assert why is None, why
    assert isinstance(headline, str) and isinstance(details, str) and isinstance(d, dict)
    assert OU.HEADLINE_FOOTER_WORDS in headline
    assert sorted(os.listdir(data)) == before


def test_live_dashboard_page_is_read_from_the_repo():
    keys, why = OU.dashboard_rendered_keys(OU.REPO_ROOT)
    assert why is None, why
    assert "why" in keys and "verdict" in keys


# ───────────────────────────── проба приёмки ─────────────────────────────────

def _probe_scene(tmp, monkeypatch, reader, **scene) -> str:
    """Сцена пробы: каталог данных + карточка по каноническому пути от корня (родителя
    `data_dir`); живой сборщик отчёта подменён читателем сцены через ЕДИНСТВЕННУЮ дверь."""
    root = _scene_dir(tmp, **scene)
    card = os.path.join(root, OU.CARD_REL)
    os.makedirs(os.path.dirname(card), exist_ok=True)
    with open(card, "w", encoding="utf-8") as fh:
        fh.write(textwrap.dedent(_GOOD_CARD))
    monkeypatch.setattr(OU, "live_report_reader", reader)
    return os.path.join(root, "data")


def test_probe_is_registered_with_data_dir_as_input():
    assert PROBE in CA.PROBES
    assert "data_dir" in CA.probe_tree_inputs(PROBE)


def test_probe_rejects_an_argument():
    status, why = CA.PROBES[PROBE]("x")
    assert status == CA.UNMEASURED and "аргумента" in why


def test_probe_is_not_satisfied_on_a_live_shaped_screen(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_LIVE_MAIN, _LIVE_DETAILS))
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.NOT_SATISFIED, why
    assert "запрещённых отрезков 3" in why and "на основном экране 2" in why
    assert "compound_v3" in why and "Сколько стоит" in why


def test_probe_is_not_satisfied_while_a_producer_is_missing(tmp_path, monkeypatch):
    """Производителя не позвали ⇒ проба КРАСНА и называет вывод по имени.

    Состояние подаётся СЦЕНОЙ (сборщик без двух ключей), а не живым дефектом: с
    ADR-1173 производители есть, и опора на их отсутствие тихо сняла бы контроль."""
    data = _probe_scene(tmp_path, monkeypatch,
                        _reader_with(_CLEAN_MAIN, data=_DATA_NO_PRODUCERS))
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.NOT_SATISFIED and "Изменится ли риск" in why and "запрещённых отрезков 0" in why


def test_probe_is_satisfied_on_the_clean_scene_with_every_producer_called(tmp_path, monkeypatch):
    """Обратная половина предыдущей сцены: ПОЛНЫЙ сборщик ⇒ проба зелена без подмены
    спека. Без неё «красна при недостающем производителе» было бы утверждением об
    ОДНОЙ стороне (урок: зелёный вердикт обязан быть достижим тем же контуром)."""
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN))
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.SATISFIED, why
    assert "Изменится ли риск" in why and "Нужна ли моя реакция" in why


def test_probe_is_satisfied_only_when_screen_is_clean_and_every_output_reaches(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN))
    spec = dict(OU.OUTPUT_SPEC)
    spec["Изменится ли риск"] = {"field": "verdict", "value_kind": "phrase", "phrases": ("риск не меняется",),
                                 "brief_key": None, "number_kind": "x"}
    spec["Нужна ли моя реакция"] = {"field": "verdict", "value_kind": "phrase", "phrases": ("реакция не нужна",),
                                    "brief_key": None, "number_kind": "x"}
    monkeypatch.setattr(OU, "OUTPUT_SPEC", spec)
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.SATISFIED, why
    # тот же экран с ОДНИМ запрещённым отрезком — уже не исполнено
    monkeypatch.setattr(OU, "live_report_reader", _reader_with(_CLEAN_MAIN + "\n(ECON-10)"))
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.NOT_SATISFIED and "ECON-10" in why


def test_probe_is_unmeasured_without_a_report(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_failing)
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.UNMEASURED and "не собран" in why


def test_probe_is_unmeasured_without_the_ledger(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN), records=None)
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.UNMEASURED and OU.RECORD_REL in why


def test_probe_unmeasured_reach_is_unmeasured_not_a_verdict(tmp_path, monkeypatch):
    main = _CLEAN_MAIN.replace("возможная доходность 4,01 %", "возможная доходность 0,43 %")
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(main), records=_records(target_apy_pp=0.43))
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.UNMEASURED and "Потенциальная доходность" in why


def test_probe_does_not_pass_by_substring(tmp_path, monkeypatch):
    # экран, где все слова владельца перечислены ИМЕНАМИ, но значения не напечатаны
    names_only = " · ".join(OU.OWNER_OUTPUTS) + "\n" + OU.HEADLINE_FOOTER_WORDS
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(names_only))
    status, why = CA.run_probe(PROBE, data_dir=data)
    assert status == CA.NOT_SATISFIED


# ────────── улика двери доходимости §36 (ADR-1165, класс ADR-1161, заказ G1124 п. 1) ──────────

#: Прежняя мера §36, объявленная НЕЗАВИСИМО от правки — тонкая обёртка `drc.value_reaches`
#: в той самой форме, в которой она стояла в `_reach`/`_brief_reach` до ADR-1165. Объявлять
#: её здесь, а не звать новый код, — НЕСУЩАЯ часть контроля: сверять правку с самой собой
#: бессмысленно, а «вердикт не сдвинут» есть утверждение, которое надо ИЗМЕРИТЬ.
def _former_reach(spec: dict, value: object, text: str | None):
    if text is None:
        return None
    if spec.get("phrases") and spec.get("value_kind", "phrase") == "phrase":
        low = text.lower()
        return any(p.lower() in low for p in spec["phrases"])
    return OU.drc.value_reaches(value, spec["value_kind"], text)


def _former_brief_reach(spec: dict, value: object, brief: dict | None, rendered: list | None):
    key = spec.get("brief_key")
    if key is None or brief is None or not brief.get("available") or rendered is None:
        return None
    if key not in rendered:
        return False
    got = brief.get(key)
    if spec.get("value_kind") == "phrase":
        return bool(str(got or "").strip())
    if spec.get("value_kind") in ("rate", "money", "days"):
        if isinstance(got, (int, float)) and not isinstance(got, bool):
            return got == value if spec.get("field") else True
        present = value is not None and value != [] and value != {} and value != ""
        return OU.drc.value_reaches(value, spec["value_kind"], str(got or "")) if present else None
    return None


#: Форма улики ОДНА у всех исходов: читатель не обязан знать, какой ветвью получен вердикт.
_EVIDENCE_KEYS = frozenset(("reach", "axis", "how", "token", "reason", "locality",
                            "locality_reason", "token_fit", "reported_locality",
                            "reported_token_fit"))
_AXES = frozenset((OU.REACH_AXIS_DOOR, OU.REACH_AXIS_PHRASE, OU.REACH_AXIS_LAYER,
                   OU.REACH_AXIS_EQUALITY, OU.REACH_AXIS_NONEMPTY, OU.REACH_AXIS_UNMEASURED))

#: Спек БЕЗ объявленного рода значения — ПОЛОЖИТЕЛЬНЫЙ контроль исхода «мера подняла
#: исключение». До ADR-1173 его давали два вывода §36 без производителя; теперь он
#: подаётся сценой, а не берётся из живого дефекта.
_SPEC_WITHOUT_VALUE_KIND: dict = {"data_key": "нет такого ключа"}

_AVAIL_BRIEF = {"available": True, "yield_gap_pp": 0.104, "how_much": "55,65",
                "optimal_apy_pp": 4.01, "current_apy_pp": 3.83, "where": "оставить как есть",
                "why": "", "why_now": "разрыв мал"}


def _outcome(fn, *args):
    """Исход зова как ЗНАЧЕНИЕ либо как ПОДНЯТОЕ исключение — чтобы сверять поведение
    целиком. Спек БЕЗ объявленного рода значения заставляет меру поднять `KeyError`, и
    сузить сцену до «удобных» спеков значило бы не измерить эту половину поведения.

    ⚠️ До ADR-1173 эту половину давали сами два вывода §36 (`Изменится ли риск`,
    `Нужна ли моя реакция`): рода значения они не объявляли, потому что производителя у
    них не было вовсе. Теперь род объявлен у ВСЕХ девяти, и половина «мера подняла
    исключение» в живом спеке больше не встречается — поэтому она подаётся СЦЕНОЙ
    (`_SPEC_WITHOUT_VALUE_KIND`). Опереться на живой дефект, которого больше нет, значило
    бы тихо снять контроль."""
    try:
        return ("ok", fn(*args))
    except Exception as exc:                 # noqa: BLE001 — предмет сверки, а не ошибка
        return ("raised", type(exc).__name__, str(exc))


def test_owner_ui_evidence_does_not_move_the_verdict():
    """Вердикт основного экрана и «Подробнее» — ТОТ ЖЕ, по значению И по ТИПУ, включая
    исход «мера подняла исключение»."""
    texts = [None, _CLEAN_MAIN, _LIVE_MAIN, _CLEAN_DETAILS, "", "APY сегодня 3,83 %"]
    rec = _record(0)
    compared = raised = 0
    specs = dict(OU.OUTPUT_SPEC)
    specs["СЦЕНА: рода значения нет"] = _SPEC_WITHOUT_VALUE_KIND
    for name, spec in specs.items():
        value = rec.get(spec["field"]) if "field" in spec else None
        for text in texts:
            want = _outcome(_former_reach, spec, value, text)
            got = _outcome(OU._reach, spec, value, text)
            if want[0] == "raised":
                assert got == want, (name, text, got, want)
                raised += 1
            else:
                assert got[0] == "ok", (name, text, got, want)
                assert got[1]["reach"] == want[1] and type(got[1]["reach"]) is type(want[1]), \
                    (name, text, got, want)
            compared += 1
    assert compared == (len(OU.OUTPUT_SPEC) + 1) * len(texts) == 10 * 6
    # сцена ИЗМЕРИЛА обе половины поведения, а не только удобную
    assert raised > 0 and raised < compared, (raised, compared)


def test_owner_ui_dashboard_evidence_does_not_move_the_verdict():
    """Вердикт дашборда — ТОТ ЖЕ, по значению И по ТИПУ, во всех девяти сочетаниях сцены."""
    rec = _record(0)
    briefs = [None, {"available": False, "reason": "сцена закрыла слой"}, dict(_AVAIL_BRIEF)]
    rendereds = [None, [], list(_PAGE_KEYS)]
    compared = 0
    for name, spec in OU.OUTPUT_SPEC.items():
        value = rec.get(spec["field"]) if "field" in spec else None
        for brief in briefs:
            for rendered in rendereds:
                got = OU._brief_reach(spec, value, brief, rendered)
                want = _former_brief_reach(spec, value, brief, rendered)
                assert got["reach"] == want and type(got["reach"]) is type(want), \
                    (name, brief, rendered, got, want)
                compared += 1
    assert compared == len(OU.OUTPUT_SPEC) * 9 == 81


def test_evidence_keys_are_transferred_verbatim_from_the_door(monkeypatch):
    """РАЗЛИЧАЮЩАЯ сцена: дверь отвечает ДРУГИМИ значениями, и каждый ключ улики обязан
    доехать ДОСЛОВНО.

    Без такой сцены мутация «значение ВЫДУМАНО / ВЫБРОШЕНО» неотличима: у §36 ярлык не
    назван ПО ПОСТРОЕНИЮ, поэтому у живой двери `locality`, `reported_locality` и
    `token_fit` постоянны, и подставленная константа совпала бы с измеренной
    (урок G1124 п. 2). Предпосылка сцены ИЗМЕРЕНА, а не объявлена.
    """
    spec = OU.OUTPUT_SPEC["Сколько стоит"]
    value, text = 55.65, _CLEAN_MAIN
    live = OU.drc.reach_evidence(value, spec["value_kind"], text, None)
    planted = {"reach": True, "how": "ПОДСТАВЛЕНО-how", "token": "ПОДСТАВЛЕНО-token",
               "reason": "ПОДСТАВЛЕНО-reason", "locality": "ПОДСТАВЛЕНО-locality",
               "locality_reason": "ПОДСТАВЛЕНО-locality_reason",
               "token_fit": "ПОДСТАВЛЕНО-token_fit",
               "reported_locality": "ПОДСТАВЛЕНО-reported_locality",
               "reported_token_fit": "ПОДСТАВЛЕНО-reported_token_fit"}
    for k, v in planted.items():
        if k == "reach":
            continue                      # вердикт сцена НЕ двигает — предмет здесь улика
        assert live.get(k) != v, (k, live.get(k))
    monkeypatch.setattr(OU.drc, "reach_evidence", lambda *a, **kw: dict(planted))
    got = OU._reach(spec, value, text)
    assert got["axis"] == OU.REACH_AXIS_DOOR and got["reach"] is True
    for k in ("how", "token", "reason", "locality", "locality_reason", "token_fit",
              "reported_locality", "reported_token_fit"):
        assert got[k] == planted[k], (k, got[k], planted[k])


def test_dashboard_evidence_keys_are_transferred_verbatim_from_the_door(monkeypatch):
    """Та же различающая сцена у второй половины меры — дашборда."""
    spec = OU.OUTPUT_SPEC["Сколько стоит"]
    brief, rendered = dict(_AVAIL_BRIEF), ["how_much"]
    live = OU._brief_reach(spec, 55.65, brief, rendered)
    assert live["axis"] == OU.REACH_AXIS_DOOR, live     # предпосылка: сцена доходит до ДВЕРИ
    planted = {"reach": False, "how": "ПОДСТАВЛЕНО-how", "token": "ПОДСТАВЛЕНО-token",
               "reason": "ПОДСТАВЛЕНО-reason", "locality": "ПОДСТАВЛЕНО-locality",
               "locality_reason": "ПОДСТАВЛЕНО-locality_reason",
               "token_fit": "ПОДСТАВЛЕНО-token_fit",
               "reported_locality": "ПОДСТАВЛЕНО-reported_locality",
               "reported_token_fit": "ПОДСТАВЛЕНО-reported_token_fit"}
    for k, v in planted.items():
        if k == "reach":
            continue
        assert live.get(k) != v, (k, live.get(k))
    monkeypatch.setattr(OU.drc, "reach_evidence", lambda *a, **kw: dict(planted))
    got = OU._brief_reach(spec, 55.65, brief, rendered)
    assert got["axis"] == OU.REACH_AXIS_DOOR and got["reach"] is False
    for k in ("how", "token", "locality", "locality_reason", "token_fit",
              "reported_locality", "reported_token_fit"):
        assert got[k] == planted[k], (k, got[k], planted[k])
    # причина обёрнута КЛЮЧОМ слоя — обе половины обязаны быть видны
    assert planted["reason"] in got["reason"] and "how_much" in got["reason"], got["reason"]


def test_every_output_carries_named_reach_evidence_on_all_three_surfaces(tmp_path):
    """Безымянного `None` нет ни в одном исходе (инв. #17): у КАЖДОГО вывода и КАЖДОЙ из
    трёх поверхностей улика той же формы, с осью из объявленного словаря и НАЗВАННОЙ
    причиной, а вердикт в улике совпадает с вердиктом строки."""
    doc = _run(_scene_dir(tmp_path), tmp_path)
    rows = _rows(doc)
    assert len(rows) == OU.OWNER_OUTPUTS_DECLARED
    axes_seen = set()
    for name, r in rows.items():
        for key in ("main_reach_evidence", "details_reach_evidence", "dashboard_reach_evidence"):
            ev = r[key]
            assert frozenset(ev) == _EVIDENCE_KEYS, (name, key, sorted(ev))
            assert ev["axis"] in _AXES, (name, key, ev["axis"])
            assert isinstance(ev["reason"], str) and ev["reason"].strip(), (name, key, ev)
            assert isinstance(ev["locality"], str) and isinstance(ev["reported_locality"], str), (name, key, ev)
            assert isinstance(ev["locality_reason"], str) and ev["locality_reason"].strip(), (name, key, ev)
            assert ev["reach"] == r[key[: -len("_evidence")]], (name, key, ev["reach"])
            axes_seen.add(ev["axis"])
    # сцена не вырождена: осей в ней больше одной
    assert len(axes_seen) >= 3, axes_seen


def test_precise_axis_evidence_names_the_printed_token(tmp_path):
    """Улика точной оси ДОЕЗЖАЕТ до читателя находки: ось, токен, локальность, причина."""
    doc = _run(_scene_dir(tmp_path), tmp_path)
    r = _rows(doc)["Сколько стоит"]
    assert r["main_reach"] is True
    ev = r["main_reach_evidence"]
    assert ev["axis"] == OU.REACH_AXIS_DOOR and ev["how"] == "precise"
    assert ev["token"] and ev["token"] in _CLEAN_MAIN, ev
    assert ev["reported_locality"] == OU.drc.EVIDENCE_UNMEASURED
    msg = next(f["message"] for f in doc["findings"]
               if f["code"] == "output_on_main_screen:Сколько стоит")
    # токен обязан стоять В САМОМ СЕАЛЕ, а не только внутри причины: причина несёт его
    # сама, поэтому «токен в сообщении» снятие токена из сеала НЕ ловит (замер #1313, M26)
    assert f"улика {ev['token']!r}" in msg, msg
    assert f"ось «{OU.REACH_AXIS_DOOR}»/«precise»" in msg, msg
    assert f"локальность {ev['reported_locality']}" in msg, msg
    assert f"посадка {ev['reported_token_fit']}" in msg, msg
    assert ev["reason"] in msg, msg


def test_unmeasured_reach_prints_the_measured_reason_not_a_disjunction(tmp_path):
    """Прежде строка «НЕ ИЗМЕРЕНО» печатала ДИЗЪЮНКЦИЮ («экран не собран ЛИБО рендера с
    достаточной точностью нет») — имя обещало замер, значение было ПРОЗОЙ (класс ADR-1155).
    Дверь знает, ЧТО именно случилось, и теперь её причина печатается дословно."""
    main = _CLEAN_MAIN.replace("возможная доходность 4,01 %", "возможная доходность 0,43 %")
    root = _scene_dir(tmp_path, records=_records(target_apy_pp=0.43))
    doc = _run(root, tmp_path, reader=_reader_with(main))
    r = _rows(doc)["Потенциальная доходность"]
    assert r["main_reach"] is None
    ev = r["main_reach_evidence"]
    assert ev["axis"] == OU.REACH_AXIS_DOOR and ev["how"] == "anchored" and ev["reach"] is None
    assert OU.NO_LABEL_REASON in ev["locality_reason"], ev["locality_reason"]
    line = next(u for u in doc["unmeasured"] if "Потенциальная доходность" in u)
    assert "либо" not in line, line
    assert ev["reason"] in line and f"ось «{OU.REACH_AXIS_DOOR}»" in line, line


def test_phrase_axis_says_the_number_door_was_not_asked():
    """Ось ФРАЗ двери числа не спрашивает — и это НАЗВАНО, а не подано пустым токеном."""
    spec = OU.OUTPUT_SPEC["Есть ли проблема"]
    ev = OU._reach(spec, "WARNING", _CLEAN_MAIN)
    assert ev["reach"] is True and ev["axis"] == OU.REACH_AXIS_PHRASE
    assert ev["how"] is None and ev["token"] is None and ev["token_fit"] is None
    assert "дверь доходимости ЧИСЛА не спрашивалась" in ev["reason"]
    assert str(len(spec["phrases"])) in ev["reason"]
    assert ev["locality"] == ev["reported_locality"] == OU.drc.EVIDENCE_UNMEASURED


def test_surface_not_built_is_named_not_confused_with_a_silent_screen():
    """`text is None` — САМОСТОЯТЕЛЬНЫЙ исход с названной причиной, а не «не доходит»."""
    ev = OU._reach(OU.OUTPUT_SPEC["Сколько стоит"], 55.65, None)
    assert ev["reach"] is None and ev["axis"] == OU.REACH_AXIS_UNMEASURED
    assert "не собран" in ev["reason"] and ev["how"] is None


def test_dashboard_reach_axes_are_distinguishable():
    """ПЯТЬ исходов меры дашборда названы РАЗДЕЛЬНО: прежде все пять отдавали
    `None`/`False`/`True` без признака, КАКОЙ случился."""
    num = OU.OUTPUT_SPEC["Сколько это даст"]            # brief_key yield_gap_pp, род rate
    phrase = OU.OUTPUT_SPEC["Что система предлагает сделать"]   # brief_key where, род phrase
    money = OU.OUTPUT_SPEC["Сколько стоит"]             # brief_key how_much, род money
    payback = OU.OUTPUT_SPEC["Когда окупится"]          # brief_key НЕ объявлен
    avail = dict(_AVAIL_BRIEF)
    empty_phrase = dict(avail, where="   ")
    wrong_number = dict(avail, yield_gap_pp=0.999)
    # Вердикт у каждой сцены НАЗВАН вместе с осью: ось без вердикта оставила бы мутацию
    # «ось перестала спрашивать то, чем названа» неотличимой (замер #1313, M18/M19).
    cases = [
        (OU.REACH_AXIS_UNMEASURED, None, payback, 196, avail, ["payback_days"], "brief_key не объявлен"),
        (OU.REACH_AXIS_UNMEASURED, None, num, 0.104, None, ["yield_gap_pp"], "не прочитан"),
        (OU.REACH_AXIS_UNMEASURED, None, num, 0.104,
         {"available": False, "reason": "сцена закрыла слой"}, ["yield_gap_pp"], "сцена закрыла слой"),
        (OU.REACH_AXIS_UNMEASURED, None, num, 0.104, avail, None, "НЕ ИЗМЕРЕН"),
        (OU.REACH_AXIS_LAYER, False, num, 0.104, avail, ["verdict"], "ADR-488"),
        (OU.REACH_AXIS_NONEMPTY, True, phrase, "HOLD", avail, ["where"], "НЕПУСТОТЫ"),
        (OU.REACH_AXIS_NONEMPTY, False, phrase, "HOLD", empty_phrase, ["where"], "НЕПУСТОТЫ"),
        (OU.REACH_AXIS_EQUALITY, True, num, 0.104, avail, ["yield_gap_pp"], "РАВЕНСТВА"),
        (OU.REACH_AXIS_EQUALITY, False, num, 0.104, wrong_number, ["yield_gap_pp"], "РАВЕНСТВА"),
        (OU.REACH_AXIS_DOOR, True, money, 55.65, avail, ["how_much"], "how_much"),
    ]
    seen = set()
    for axis, reach, spec, value, brief, rendered, mark in cases:
        ev = OU._brief_reach(spec, value, brief, rendered)
        assert ev["axis"] == axis, (axis, spec.get("brief_key"), ev)
        assert ev["reach"] is reach, (axis, mark, ev["reach"], reach)
        assert mark in ev["reason"], (axis, mark, ev["reason"])
        seen.add(axis)
    assert seen == _AXES - {OU.REACH_AXIS_PHRASE}, seen


def test_dashboard_value_absent_from_the_carrier_is_unmeasured_not_a_verdict():
    """Ключ рендерится и числа не несёт, а у носителя значения нет — сверять НЕЧЕГО, и это
    третий исход с названной причиной, а не «не доходит»."""
    spec = OU.OUTPUT_SPEC["Сколько стоит"]
    ev = OU._brief_reach(spec, None, {"available": True, "how_much": ""}, ["how_much"])
    assert ev["reach"] is None and ev["axis"] == OU.REACH_AXIS_UNMEASURED
    assert "у носителя значения нет" in ev["reason"], ev["reason"]


# ─────────── проба приёмки улики §36 — контроль на КАЖДОМ порванном звене ───────────

EV_PROBE = "owner_ui_reach_evidence_is_named"


def _corrupt(monkeypatch, mutate):
    """Подменяет ЕДИНСТВЕННУЮ дверь прибора §36 с возвратом: настоящий `run` зовётся, его
    выдача портится названным способом. Так рвётся РОВНО одно звено на сцену."""
    real = OU.run

    def wrapped(*a, **kw):
        doc = real(*a, **kw)
        mutate(((doc.get("outputs") or {}).get("outputs") or {}), doc)
        return doc

    monkeypatch.setattr(OU, "run", wrapped)


def test_evidence_probe_is_registered_with_data_dir_as_input():
    assert EV_PROBE in CA.PROBES
    assert "data_dir" in CA.probe_tree_inputs(EV_PROBE)


def test_evidence_probe_refuses_an_argument():
    status, why = CA.PROBES[EV_PROBE]("x")
    assert status == CA.UNMEASURED and "аргумента" in why


def test_evidence_probe_is_satisfied_on_the_whole_circuit(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN))
    status, why = CA.run_probe(EV_PROBE, data_dir=data)
    assert status == CA.SATISFIED, why
    # 9 выводов × 3 поверхности, и КАЖДАЯ названа своей осью в самой выдаче пробы
    assert "у всех 27 вердиктов доходимости" in why, why
    assert f"{OU.REACH_AXIS_DOOR}/precise" in why and f"{OU.REACH_AXIS_PHRASE}/" in why, why
    for name in OU.OWNER_OUTPUTS:
        assert f"{name}/экран" in why, (name, why)


def test_evidence_probe_is_unmeasured_without_the_ledger(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN), records=None)
    status, why = CA.run_probe(EV_PROBE, data_dir=data)
    assert status == CA.UNMEASURED and OU.RECORD_REL in why


def test_evidence_probe_is_unmeasured_when_a_door_is_missing(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN))
    monkeypatch.delattr(OU, "REACH_AXIS_LAYER")
    status, why = CA.run_probe(EV_PROBE, data_dir=data)
    assert status == CA.UNMEASURED, (status, why)
    # имя двери попадает и в текст `AttributeError`, поэтому «имя в сообщении» снятие
    # самой проверки НЕ ловит (замер #1313, M35): требуем СВОЮ формулировку пробы
    assert "не несёт двери `REACH_AXIS_LAYER`" in why, why


def test_evidence_probe_is_unmeasured_without_a_single_output_row(tmp_path, monkeypatch):
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN))
    _corrupt(monkeypatch, lambda rows, doc: doc["outputs"].__setitem__("outputs", {}))
    status, why = CA.run_probe(EV_PROBE, data_dir=data)
    assert status == CA.UNMEASURED and "ни одной строки вывода" in why


def test_evidence_probe_is_unmeasured_when_rows_exist_but_carry_no_verdict(tmp_path, monkeypatch):
    """«Строк вывода нет» и «строки есть, вердиктов НЕТ» — РАЗНЫЕ исходы, и у второго
    своей сцены не было вовсе (замер #1313, M33): снятие проверки `if not verdicts`
    проходило молча."""
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN))

    def every_row_unmeasured(rows, doc):
        for r in rows.values():
            r["kind"] = UNMEASURED
            r["reason"] = "сцена погасила род вывода"

    _corrupt(monkeypatch, every_row_unmeasured)
    status, why = CA.run_probe(EV_PROBE, data_dir=data)
    assert status == CA.UNMEASURED, (status, why)
    assert "ни по одному выводу §36 вердикта доходимости нет" in why, why
    assert "сцена погасила род вывода" in why, why


def test_evidence_probe_reddens_on_every_broken_link(tmp_path, monkeypatch):
    """Каждое звено рвётся ПО ОТДЕЛЬНОСТИ, и у каждого своя НАЗВАННАЯ причина отказа —
    иначе проба отвечала бы «не исполнено» на что угодно и мерой не была бы."""
    def drop_evidence(rows, doc):
        for r in rows.values():
            r.pop("main_reach_evidence", None)

    def bad_axis(rows, doc):
        next(iter(rows.values()))["main_reach_evidence"]["axis"] = "ВЫДУМАННАЯ-ОСЬ"

    def empty_reason(rows, doc):
        next(iter(rows.values()))["details_reach_evidence"]["reason"] = "   "

    def bad_locality(rows, doc):
        next(iter(rows.values()))["dashboard_reach_evidence"]["locality"] = "ВЫДУМАННАЯ"

    def bad_reported_locality(rows, doc):
        # ОТДЕЛЬНОЕ звено: доложенная локальность — вторая половина той же проверки, и
        # без своей сцены половина проверки снимается молча (замер #1313, M31)
        next(iter(rows.values()))["main_reach_evidence"]["reported_locality"] = "ВЫДУМАННАЯ"

    def empty_locality_reason(rows, doc):
        next(iter(rows.values()))["main_reach_evidence"]["locality_reason"] = ""

    def другой_вердикт(rows, doc):
        r = next(iter(rows.values()))
        ev = r["main_reach_evidence"]
        ev["reach"] = not ev["reach"] if isinstance(ev["reach"], bool) else True

    links = [
        (drop_evidence, "улика ВЫБРОШЕНА"),
        (bad_axis, "ось вердикта не из словаря"),
        (empty_reason, "названа БЕЗ причины"),
        (bad_locality, "локальность улики не из словаря"),
        (bad_reported_locality, "доложенная 'ВЫДУМАННАЯ'"),
        (empty_locality_reason, "названа без причины"),
        (другой_вердикт, "улика отвечает о ДРУГОМ вердикте"),
    ]
    for mutate, mark in links:
        mp = monkeypatch.__class__()
        try:
            data = _probe_scene(tmp_path, mp, _reader_with(_CLEAN_MAIN))
            _corrupt(mp, mutate)
            status, why = CA.run_probe(EV_PROBE, data_dir=data)
            assert status == CA.NOT_SATISFIED, (mark, status, why)
            assert mark in why, (mark, why)
        finally:
            mp.undo()
    # и тот же контур БЕЗ порванного звена — исполнен (контроль в обе стороны)
    data = _probe_scene(tmp_path, monkeypatch, _reader_with(_CLEAN_MAIN))
    status, why = CA.run_probe(EV_PROBE, data_dir=data)
    assert status == CA.SATISFIED, why


def test_moved_phrase_keeps_the_real_evidence_and_names_the_move(tmp_path):
    """Фраза есть, производителя НЕТ: вердикт переезжает в `phrase_on_main_screen`, и
    улика обязана переехать ВМЕСТЕ с ним — настоящая, а не заглушка.

    Без этой сцены мутация «улика переноса подменена заглушкой» выживает (замер #1313,
    M25): поля на месте, формы те же, различает только СОДЕРЖАНИЕ улики — ось ФРАЗ и
    число фраз словаря.

    ⚠️ Состояние «фраза есть, производителя нет» подаётся СЦЕНОЙ (сборщик без ключа
    производителя при экране, который фразу печатает): с ADR-1173 производитель есть, и
    в живом мире этого состояния больше нет. Механика переноса от этого не исчезает —
    исчезает её бесплатный источник.
    """
    doc = _run(_scene_dir(tmp_path), tmp_path,
               reader=_reader_with(_CLEAN_MAIN, data=_DATA_NO_PRODUCERS))
    r = _rows(doc)["Нужна ли моя реакция"]
    assert r["kind"] == "absent" and r["phrase_on_main_screen"] is True
    moved = r["phrase_on_main_screen_evidence"]
    assert moved["axis"] == OU.REACH_AXIS_PHRASE, moved
    assert moved["reach"] is True and str(len(OU.REACTION_PHRASES)) in moved["reason"], moved
    assert "дверь доходимости ЧИСЛА не спрашивалась" in moved["reason"], moved
    # а у ДВУХ погашенных поверхностей улика НАЗЫВАЕТ перенос, и вердикт в ней тот же
    for key in ("main_reach_evidence", "details_reach_evidence"):
        ev = r[key]
        assert ev["axis"] == OU.REACH_AXIS_UNMEASURED and ev["reach"] is None, (key, ev)
        assert "перенесён в phrase_on_main_screen" in ev["reason"], (key, ev)
