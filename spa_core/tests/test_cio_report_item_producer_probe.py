"""Батарея ADR-1174: ПРОИЗВОДНЫЙ носитель пункта §34 и проба на ОДИН пункт.

Предмет — два шва, появившихся 03.12:

* ``daily_report_census.derived_item`` — форма носителя, у которой производитель есть
  ADVISORY-МОДУЛЬ, а не поле записи решения (поле писать нельзя: запись пишет денежный
  путь, предмет №1 ADR-285);
* проба ``cio_report_item_has_producer_and_reaches:<ярлык>`` — мера РОВНО ширины
  карточки про ОДИН пункт, а не конъюнкция по тринадцати.

Контроль в обе стороны у КАЖДОГО звена контура, и звено НАЗВАНО (`.claude/rules/acceptance.md`
п. 3). Контур пункта «Risk»: производитель ввозится → отвечает ``measured`` → отдаёт пары →
``ITEM_SPEC`` называет его носителем → писатель CIO-секции ПЕЧАТАЕТ пары → ось читателя
находит РЕНДЕР значения. Порвано любое звено — проба обязана перестать быть ``satisfied``, и
причина обязана назвать именно его.

Отдельная сцена — ПОДСТРОЧНЫЙ контроль: отчёт, печатающий ЯРЛЫК пункта без чисел, проходить
НЕ ДОЛЖЕН. Без неё «мера зеленеет от слова» (урок ADR-1173 о словаре фраз) вернулся бы в
новом месте.

Литеральных дат в файле НЕТ ни одной: ``_NOW`` снимается один раз и подаётся прибору
входом (``DR.run(now=…)``), отметки носителей сцены считаются от него же. Пометки
``FROZEN-DATE-OK`` здесь нет НАМЕРЕННО: освобождать нечего, а поставить её значило бы
заявить претензию о том, чего в файле не существует — ровно то, что ловит сторож
претензии ``test_injected_clock_claim.py`` (он и покраснел на первой редакции этого
докстринга, и был ПРАВ).
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import textwrap
import types

import pytest

from spa_core.analytics import daily_report_census as DR
from spa_core.analytics import owner_risk_and_reaction as ORR
from spa_core.analytics.transaction_economics import UNMEASURED
from spa_core.monitoring import card_acceptance as CA
from spa_core.telegram.reports import daily as DAILY

PROBE = "cio_report_item_has_producer_and_reaches"
ITEM = "Risk"

_NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
_D = [(_NOW.date() - dt.timedelta(days=i)).isoformat() for i in range(6)][::-1]


def _iso(hours_ago: float) -> str:
    return (_NOW - dt.timedelta(hours=hours_ago)).isoformat()


# ───────────────────────────── сцена записи решения ──────────────────────────

def _record(**over) -> dict:
    """Запись, у которой ОБЕ половины сравнения на месте: доли «до», доли «после»,
    знаменатель и перечень доказанных ставок. Последний несущий: без него производитель
    честно отвечает «ноль недоказанных ног было бы выдумкой» (ADR-1173)."""
    rec = {"schema": "shadow-hist-v2", "cycle_date": _D[-1], "generated_at": _iso(1.0),
           "decision_id": f"adr060-shadow-{_D[-1]}", "book_id": "conservative",
           "verdict": "HOLD", "book_apy_pp": 4.011925, "target_apy_pp": 4.440525,
           "gain_pp": 0.4286, "capital_usd": 100000.0, "cost_usd": 107.8,
           "payback_days": 91.8,
           "current_positions": {"aave_v3": 5000.0, "compound_v3": 40000.0},
           "target_positions": {"aave_v3": 40000.0, "compound_v3": 5000.0},
           "apy_evidenced_pct": {"aave_v3": 4.1, "compound_v3": 3.9},
           "legs": [{"delta_usd": 35000.0, "protocol": "aave_v3", "direction": "increase"}],
           "reasons": ["gain_below_band:0.429pp<0.500pp"],
           "gates": {"has_legs": True, "target_fully_evidenced": True},
           "apy_unevidenced": [], "admissible_trim": {"policy": {"approved": True}}}
    rec.update(over)
    return rec


_CARD = """\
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

    Current expected net APY: 4.1%
    Optimal policy-compliant APY: 5.3%
    Yield gap: 1.2 pp

    Target allocation:
    Aave: 22%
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


def _scene(tmp, *, records=None) -> tuple[str, str]:
    """Каталог данных сцены + путь карточки. Живое ``data/`` не трогается ничем."""
    root = tmp / "root"
    data = root / "data"
    data.mkdir(parents=True)
    (root / "architecture").mkdir()
    rows = [_record()] if records is None else records
    (data / DR.RECORD_REL).write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (root / DR.MANIFEST_REL).write_text(json.dumps(
        {"artifacts": [{"path": f"data/{DR.RECORD_REL}", "slo_hours": 26.0}]}), encoding="utf-8")
    card = tmp / "card.md"
    card.write_text(textwrap.dedent(_CARD), encoding="utf-8")
    return str(root), str(card)


def _risk_text(rec: dict) -> str:
    """Текст отчёта, печатающий пункт «Risk» РОВНО так, как его печатает живой писатель."""
    return (f"{DR.OWNER_SECTION_TITLE}\n"
            f"• Risk (до · после): {DAILY._cio_risk_sides(rec)}\n")


def _reader(text: str):
    def read(data_dir: str, now: dt.datetime):
        return "ЗАГОЛОВОК\n" + text, "ПОДРОБНОСТИ", {}, None
    return read


def _row(tmp, *, text=None, records=None, probe=False):
    root, card = _scene(tmp, records=records)
    rec = (records or [_record()])[-1]
    doc = DR.run(root=root, card_path=card, write=False, now=_NOW,
                 reader=_reader(_risk_text(rec) if text is None else text))
    return doc, root


def _verdict(tmp, *, text=None, records=None) -> tuple[str, str]:
    root, card = _scene(tmp, records=records)
    rec = (records or [_record()])[-1]
    # Проба зовёт прибор САМА и своего читателя не принимает — значит сцена обязана
    # подать ей дерево данных, а текст отчёта соберёт живой сборщик на этом дереве.
    # Поэтому здесь проверяется ровно то, что уедет: писатель, прибор и проба вместе.
    return CA.run_probe(f"{PROBE}:{ITEM}", data_dir=str(tmp / "root" / "data"))


# ───────────────────────────── зелёный контур ────────────────────────────────

def test_the_whole_contour_is_green_and_names_the_producer(tmp_path):
    doc, _ = _row(tmp_path)
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == "produced", row
    assert row["report_reach"] is True, row
    assert row["carrier"] == "spa_core.analytics.owner_risk_and_reaction: risk_before_after"
    # Пары — ПО ДВЕ на каждую объявленную ось, и ни одной лишней.
    assert len(row["value"]) == 2 * len(ORR.RISK_AXES)
    # ⚠️ ИЗМЕНЕНО циклом #1326 (ADR-1175) С ОБОСНОВАНИЕМ, инв. #16 (а) — запись в
    # `docs/journal/2026-W49.md`. Здесь стояло `== 2`, то есть ЧИСЛО СТАТУС-КВО:
    # ADR-1175 дал производителя «Confidence», и ожидание стало ЛОЖНЫМ. Предмет
    # проверки числом не был — он в том, что ушёл РОВНО этот пункт, а критерий свода
    # (конъюнкция по 13) при этом НЕ объявлен выполненным. Ожидание теперь выводится
    # из прибора, и тавтологию сторожит `assert absent`: сцена без ни одного пункта
    # без производителя обнулила бы смысл проверки.
    absent = [n for n, r in doc["items"]["items"].items() if r["kind"] == "absent"]
    assert ITEM not in absent, absent
    # ⚠️ ИЗМЕНЕНО циклом #1327 (ADR-1176) С ОБОСНОВАНИЕМ, инв. #16 (а) — запись в
    # `docs/journal/2026-W49.md`. Здесь стоял `assert absent`, и он был ВЕРЕН, пока
    # хоть у одного пункта §34 производителя не было. ADR-1176 дал ПОСЛЕДНЕГО — и
    # список стал пуст не от ослабления сцены, а от исполнения приказа владельца;
    # дописать сцене искусственный пункт-сироту ради непустого списка значило бы
    # держать статус-кво, которого в мире больше нет.
    # ПРЕДМЕТ строки — АНТИТАВТОЛОГИЯ: прибор обязан уметь ответить о пункте что-то
    # КРОМЕ «produced», иначе «produced» у «Risk» не доказывает ничего. От РОДА
    # `absent` этот вопрос не зависел никогда, поэтому мерка переведена на «не
    # produced» — она ШИРЕ прежней (ловит и `unmeasured`, и `components_only`), а не
    # слабее. Различителем на этой сцене служит «Expected persistence»: лента в один
    # день короче двух, и его производитель честно отвечает «не измерено».
    not_produced = [n for n, r in doc["items"]["items"].items() if r["kind"] != "produced"]
    assert ITEM not in not_produced, not_produced
    assert not_produced, ("сцена не несёт ни одного пункта, о котором прибор ответил бы "
                          "НЕ «produced» — проверка тавтологична")
    assert doc["items"]["tally"]["absent"] == len(absent)


def test_the_probe_is_satisfied_on_the_live_writer(tmp_path):
    verdict, why = _verdict(tmp_path)
    assert verdict == CA.SATISFIED, why
    assert "risk_before_after" in why and ITEM in why


def test_the_number_kind_is_derived_not_an_observation_of_the_ledger(tmp_path):
    """Род числа назван ОТДЕЛЬНЫМ значением: «лежит в записи» и «посчитано ИЗ записи» —
    разные утверждения о провенансе (ADR-580 §C2). Склей их — и вывод модуля читался бы
    как наблюдение писателя ленты."""
    doc, _ = _row(tmp_path)
    assert doc["items"]["items"][ITEM]["number_kind"] == DR.NUMBER_DERIVED
    assert DR.NUMBER_DERIVED != DR.NUMBER_EXPECTATION
    assert doc["items"]["items"]["Break-even"]["number_kind"] == DR.NUMBER_EXPECTATION


def test_an_unmeasured_item_kind_is_unmeasured_for_the_probe_not_a_finding(tmp_path):
    """Род пункта НЕ ИЗМЕРЕН ⇒ проба отдаёт `unmeasured`, а НЕ находку.

    Дыру нашла мутация (M26 первого прогона ВЫЖИЛ): ни одна сцена не звала ПРОБУ на
    пункте с неизмеренным родом — у прибора такие сцены были, у пробы ни одной. Разница
    существенна: «производителя нет» есть находка о МИРЕ, а «считать нечем на этой
    записи» — отсутствие замера (инв. #17), и выдать второе за первое значило бы
    приписать приказу владельца невыполненный критерий там, где он НЕ ИЗМЕРЕН.
    """
    rec = _record()
    rec.pop("apy_evidenced_pct")
    _scene(tmp_path, records=[rec])
    verdict, why = CA.run_probe(f"{PROBE}:{ITEM}",
                                data_dir=str(tmp_path / "root" / "data"))
    assert verdict == UNMEASURED, why
    assert "род пункта" in why and "apy_evidenced_pct" in why
    assert "производителя нет" not in why


def test_the_probe_refuses_when_the_writer_stops_printing_the_pairs(tmp_path, monkeypatch):
    """Производитель есть, а писатель молчит ⇒ `not_satisfied`, то есть ИЗМЕРЕННЫЙ отказ.

    Сцена порвала РОВНО звено писателя: производитель, объявление носителя и прибор на
    месте. Без неё ветка «не доходит» самой пробы оставалась бы непроверенной — зелёный
    на полном контуре её не задевает ни разу.
    """
    monkeypatch.setattr(DAILY, "_cio_risk_sides", lambda rec: "есть")
    _scene(tmp_path)
    verdict, why = CA.run_probe(f"{PROBE}:{ITEM}",
                                data_dir=str(tmp_path / "root" / "data"))
    assert verdict == CA.NOT_SATISFIED, why
    assert "не доходит" in why and "risk_before_after" in why


# ───────── порванное звено: ПРОИЗВОДИТЕЛЬ (каждое состояние названо) ─────────

def _spec_with(monkeypatch, module_name: str, attr: str) -> None:
    spec = dict(DR.ITEM_SPEC[ITEM])
    spec["derived"] = (module_name, attr)
    monkeypatch.setitem(DR.ITEM_SPEC, ITEM, spec)


def test_producer_not_importable_is_unmeasured_not_absent(tmp_path, monkeypatch):
    _spec_with(monkeypatch, "spa_core.analytics.no_such_producer_1174", "risk_before_after")
    doc, _ = _row(tmp_path)
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == UNMEASURED, row
    assert "не ввезён" in row["reason"]


def test_producer_not_callable_is_unmeasured_and_names_the_contract(tmp_path, monkeypatch):
    mod = types.ModuleType("spa_core_tests_fake_producer_1174")
    mod.risk_before_after = "не зовомое"  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, mod.__name__, mod)
    _spec_with(monkeypatch, mod.__name__, "risk_before_after")
    doc, _ = _row(tmp_path)
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == UNMEASURED and "нет зовомого" in row["reason"], row


def test_producer_raising_is_unmeasured_not_produced(tmp_path, monkeypatch):
    mod = types.ModuleType("spa_core_tests_raising_producer_1174")

    def boom(record):
        raise RuntimeError("сцена уронила производителя")

    mod.risk_before_after = boom  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, mod.__name__, mod)
    _spec_with(monkeypatch, mod.__name__, "risk_before_after")
    doc, _ = _row(tmp_path)
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == UNMEASURED and "отказал" in row["reason"], row
    assert "сцена уронила производителя" in row["reason"]


def test_producer_returning_not_a_dict_is_unmeasured(tmp_path, monkeypatch):
    mod = types.ModuleType("spa_core_tests_listy_producer_1174")
    mod.risk_before_after = lambda record: [1, 2]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, mod.__name__, mod)
    _spec_with(monkeypatch, mod.__name__, "risk_before_after")
    doc, _ = _row(tmp_path)
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == UNMEASURED and "а не словарь" in row["reason"], row


def test_producer_saying_unmeasured_carries_its_own_reason(tmp_path):
    """Половина сравнения не прочитана ⇒ НЕ ИЗМЕРЕНО, и причина — САМОГО производителя.

    Это не `absent`: «никто не считает» и «считать нечем на ЭТОЙ записи» — разные
    состояния мира (инв. #17), и склей их — доставка производителя читалась бы как
    регрессия.
    """
    doc, _ = _row(tmp_path, records=[_record(capital_usd=0.0)])
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == UNMEASURED, row
    assert "половина сравнения не прочитана" in row["reason"], row


def test_producer_without_the_evidenced_rates_list_is_unmeasured(tmp_path):
    rec = _record()
    rec.pop("apy_evidenced_pct")
    doc, _ = _row(tmp_path, records=[rec])
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == UNMEASURED and "apy_evidenced_pct" in row["reason"], row


def test_producer_measured_without_pairs_is_unmeasured(tmp_path, monkeypatch):
    mod = types.ModuleType("spa_core_tests_pairless_producer_1174")
    mod.risk_before_after = lambda record: {  # type: ignore[attr-defined]
        "kind": "measured", "pairs": {}, "reason": "сцена пар не отдала"}
    monkeypatch.setitem(sys.modules, mod.__name__, mod)
    _spec_with(monkeypatch, mod.__name__, "risk_before_after")
    doc, _ = _row(tmp_path)
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == UNMEASURED and "пар не отдал" in row["reason"], row


# ───────── порванное звено: ОБЪЯВЛЕНИЕ носителя и ПИСАТЕЛЬ отчёта ───────────

def test_spec_without_the_derived_producer_falls_back_to_absent(tmp_path, monkeypatch):
    """Сняли объявление носителя ⇒ пункт снова `absent`, и проба перестаёт быть зелёной.

    Сцена ОТЛИЧАЕТСЯ от мутанта по той оси, которую он двигает: порвано РОВНО
    объявление, а производитель и писатель на месте.
    """
    spec = {k: v for k, v in DR.ITEM_SPEC[ITEM].items() if k != "derived"}
    spec["nearest"] = "сцена сняла объявление носителя"
    monkeypatch.setitem(DR.ITEM_SPEC, ITEM, spec)
    doc, _ = _row(tmp_path)
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == "absent" and row["carrier"] is None, row


def test_report_not_printing_the_pairs_is_a_measured_refusal(tmp_path):
    """Отчёт БЕЗ строки пункта ⇒ `report_reach is False`, то есть ИЗМЕРЕННЫЙ отказ."""
    doc, _ = _row(tmp_path, text=f"{DR.OWNER_SECTION_TITLE}\n• Risk (до · после): —\n")
    row = doc["items"]["items"][ITEM]
    assert row["kind"] == "produced", row
    assert row["report_reach"] is False, row


def test_the_label_alone_does_not_reach(tmp_path):
    """ПОДСТРОЧНЫЙ контроль: ярлык без чисел доходимостью НЕ является.

    Урок ADR-1173 («словарь мерки с чужим вопросом есть fail-OPEN») в новом месте:
    напечатай писатель только слово «Risk» — и мера обязана сказать «не доходит».
    """
    doc, _ = _row(tmp_path, text=f"{DR.OWNER_SECTION_TITLE}\n• Risk (до · после): есть\n")
    assert doc["items"]["items"][ITEM]["report_reach"] is False


def test_pairs_printed_by_a_foreign_writer_still_reach(tmp_path):
    """Зелёный РАЗЛИЧАЕТ: те же числа, напечатанные иначе, доходят — мера судит
    ЗНАЧЕНИЕ, а не формат писателя (иначе она охраняла бы шаблон, а не правду).

    Чужой формат взят EN с ОДНИМ знаком («40.0»), а не с тремя («40.000»): второй
    ДВУСМЫСЛЕН по построению двери (RU «сорок» против EN «сорок тысяч»), и мера
    читает его как сорок тысяч — верно читает. Сцена, построенная на двусмысленном
    токене, мерила бы не формат писателя, а конвенцию разбора.

    Разделитель — «·», а НЕ пробел, и это свойство двери, измеренное этой сценой:
    обычный пробел объявлен разделителем ТЫСЯЧ (``_GROUP_SPACES``), поэтому числа
    через один пробел склеиваются в ОДИН токен («40.0 55.0 …»), и привязка честно
    отвечает «равного числа у ярлыка нет». Живой писатель разделяет пары «→» и «·»
    и потому проходит; сцена обязана разделять так же, иначе она мерила бы склейку.
    """
    rec = _record()
    pairs = ORR.risk_before_after(rec)["pairs"]
    body = " · ".join(f"{v:.1f}" for v in pairs.values())
    doc, _ = _row(tmp_path, text=f"{DR.OWNER_SECTION_TITLE}\n• Risk (до · после): {body}\n")
    assert doc["items"]["items"][ITEM]["report_reach"] is True


# ───────────────────────────── аргумент пробы ────────────────────────────────

def test_the_probe_refuses_without_an_item_label(tmp_path):
    verdict, why = CA.run_probe(PROBE, data_dir=str(tmp_path))
    assert verdict == UNMEASURED and "ярлык" in why and "обязателен" in why


def test_an_unknown_label_is_unmeasured_and_prints_the_owner_list(tmp_path):
    verdict, why = CA.run_probe(f"{PROBE}:Nonsense", data_dir=str(tmp_path))
    assert verdict == UNMEASURED and "не из перечня" in why
    assert "Expected persistence" in why, "перечень владельца печатается целиком"


def test_the_underscore_stands_for_the_space_of_the_owner_label(tmp_path):
    """«Expected_persistence» есть ярлык «Expected persistence»: пробел `_ARG_RE` не
    принимает, и перевод объявлен ОДНОЙ строкой — иначе проба отвечала бы «такого
    пункта нет» о пункте, который есть."""
    root, _ = _scene(tmp_path)
    verdict, why = CA.run_probe(f"{PROBE}:Expected_persistence",
                                data_dir=str(tmp_path / "root" / "data"))
    # ⚠️ ИЗМЕНЕНО циклом #1327 (ADR-1176) С ОБОСНОВАНИЕМ, инв. #16 (а) — запись в
    # `docs/journal/2026-W49.md`. Здесь стояло `NOT_SATISFIED` + «производителя нет»,
    # то есть ИМЯ СТАТУС-КВО: ADR-1176 дал этому пункту производителя, и обе половины
    # стали ЛОЖНЫМИ. Предмет теста вердиктом не был НИКОГДА — он в том, что `_`
    # прочитан как ПРОБЕЛ и проба НАШЛА пункт владельца.
    # Поэтому мерка переведена на то, что предметом и является: ответ обязан называть
    # ярлык С ПРОБЕЛОМ и НЕ быть отказом «ярлык не из перечня». Проверять здесь
    # `unmeasured` было бы ХУЖЕ прежнего: ровно этим словом отвечает и ветка
    # неизвестного ярлыка (`test_an_unknown_label_is_unmeasured_and_prints_the_owner_list`),
    # то есть тест перестал бы различать «нашла пункт» и «не нашла».
    assert "«Expected persistence»" in why, why
    assert "не из перечня" not in why, ("пробел прочитан не как пробел — проба отвечает "
                                        f"«такого пункта нет» о пункте, который есть: {why}")


def test_the_probe_declares_the_data_dir_as_an_input():
    assert CA.probe_tree_inputs(PROBE) == ("data_dir",)


def test_the_probe_has_no_s50_declaration():
    """Мерка УЖЕ ширины критерия свода объявления НЕ получает: «уже критерия» и «мерки
    нет» — разные ответы, и выдать первое за второе было бы ложным усилением."""
    fn = CA.PROBES[PROBE]
    assert not hasattr(fn, "s50_criterion")


# ───────────────────────────── производитель: своё объявление ────────────────

def test_every_declared_axis_has_a_render_declaration():
    """Перечень точности ЗАМКНУТ по осям: ось без записи печатать нечем."""
    assert {k for k, _, _ in ORR.RISK_AXES} == set(ORR.AXIS_RENDER)


def test_an_axis_without_a_render_declaration_is_unmeasured_not_zero(monkeypatch):
    """Ось объявлена, а точность печати нет ⇒ НЕ ИЗМЕРЕНО с названной осью.
    Напечатать её «по умолчанию нулём знаков» значило бы выдумать точность."""
    monkeypatch.setitem(ORR.AXIS_RENDER, "cash_buffer_pp", None)
    monkeypatch.delitem(ORR.AXIS_RENDER, "cash_buffer_pp")
    doc = ORR.risk_before_after(_record())
    assert doc["kind"] == "unmeasured" and "AXIS_RENDER" in doc["reason"]
    assert "cash_buffer_pp" in doc["reason"]


def test_half_a_pair_is_never_printed_as_a_number(monkeypatch):
    """Половина пары, которой нет, в `pairs` НЕ попадает: «до» без «после» — не ноль."""
    real = ORR.risk_shift

    def half(record):
        doc = real(record)
        doc["axes"]["concentration_pp"]["after"] = None
        return doc

    monkeypatch.setattr(ORR, "risk_shift", half)
    out = ORR.risk_before_after(_record())
    assert out["kind"] == "unmeasured" and "половина пары" in out["reason"]
    assert out["pairs"] == {}


# ───────────────────────────── писатель отчёта ───────────────────────────────

def test_the_writer_prints_every_pair_at_the_declared_precision():
    """Точность берётся из ОБЪЯВЛЕНИЯ `AXIS_RENDER`, а НЕ из выдачи производителя.

    Первая редакция сцены читала `row['decimals']` у самого производителя и потому
    сверяла его С САМИМ СОБОЙ: мутация «точность заменена нулём» ВЫЖИЛА — сцена
    форматировала ожидание тем же нулём и находила его в строке. Дефект был У СЦЕНЫ, и
    записан он здесь, а не замазан: ожидание обязано приходить из НЕЗАВИСИМОГО
    объявления, иначе проверка — тавтология.
    """
    rec = _record()
    doc = ORR.risk_before_after(rec)
    assert len(doc["rows"]) == len(ORR.RISK_AXES)
    for row in doc["rows"]:
        decimals, unit = ORR.AXIS_RENDER[row["key"]]
        assert row["decimals"] == decimals and row["unit"] == unit, row
    line = DAILY._cio_risk_sides(rec)
    for row in doc["rows"]:
        decimals, _unit = ORR.AXIS_RENDER[row["key"]]
        for side in ("before", "after"):
            printed = f"{row[side]:,.{decimals}f}".replace(",", " ").replace(".", ",")
            assert printed in line, (side, row, line)
        assert row["owner_word"] in line


def test_the_writer_says_the_reason_not_the_no_producer_phrase():
    """Производитель ответил «не измерено» ⇒ печатается ЕГО причина.
    `нет производителя` здесь было бы ложью: производитель есть."""
    line = DAILY._cio_risk_sides(_record(capital_usd=0.0))
    assert line.startswith("НЕ ИЗМЕРЕН:") and "половина сравнения" in line
    assert DAILY._CIO_NO_PRODUCER not in line


def test_the_writer_names_the_sides_outside_the_measurement():
    """Число сторон риска ВНЕ замера печатается рядом с вердиктом: без него строку
    можно прочитать как ответ о риске ЦЕЛИКОМ (ADR-1173)."""
    line = DAILY._cio_risk_sides(_record())
    assert f"ВНЕ замера {len(ORR.NOT_MEASURED_AXES)}" in line


def test_the_writer_does_not_invent_numbers_without_a_ledger():
    assert DAILY._cio_risk_sides(None).startswith(DAILY._CIO_NO_PRODUCER)


# ───────────────────────────── поля улики у обеих ветвей ─────────────────────

#: Поля улики, которые строка пункта обязана нести у ЛЮБОГО носителя. Перечень живёт в
#: БАТАРЕЕ, а не в приборе, и это решение: в приборе он был бы таблицей-перекладкой, а
#: перепись класса ADR-1160 судит ключи, взятые НА МЕСТЕ ЗОВА, и за хоп через таблицу не
#: проходит ПО ПОСТРОЕНИЮ — она объявила бы зов «улику выбросил» (замер #1325, настоящее
#: падение на моей первой редакции). Здесь перечень — ожидание ТЕСТА, и приборa он не
#: касается.
EVIDENCE_FIELDS = ("report_reach", "reach_how", "reach_locality",
                   "reach_reported_locality", "reach_reported_token_fit",
                   "reach_token_fit", "reach_locality_reason", "reach_reason",
                   "reach_token")


def test_both_carriers_report_the_same_evidence_fields(tmp_path):
    """У производного носителя строка несёт ТЕ ЖЕ поля улики, что у поля записи.

    Разойдись они — находка о пункте печаталась бы без улики, и читатель решил бы, что
    улики нет, а не что её не переложили.
    """
    doc, _ = _row(tmp_path)
    rows = doc["items"]["items"]
    for name in EVIDENCE_FIELDS:
        assert name in rows[ITEM], name
        assert name in rows["Switching cost"], name
    assert len(set(EVIDENCE_FIELDS)) == len(EVIDENCE_FIELDS)
