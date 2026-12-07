"""Батарея проводки рычага общей двери ЧТЕНИЯ (ADR-1202).

# LLM_FORBIDDEN

Предмет — не прибор `shared_read_door_leverage` (у него своя батарея,
`test_shared_read_door_leverage.py`, 25 сцен), а его ПРОВОДКА: сторож
архитектуры ЗОВЁТ его замер, несёт рычаг названным полем отчёта, а шаг 0-офис
это ПЕЧАТАЕТ. До ADR-1202 прибор был сиротой храповика
`test_unwired_guard_modules_ratchet`: его находка (`calls_the_door: 0` при 28
связях «импортирует, но не зовёт») не доходила ни до одного читателя.

**Почему проводка проверяется ИСХОДОМ, а не наличием импорта.** Детектор
храповика считает проводкой упоминание стема модуля в любом не-тестовом файле,
поэтому погасить его можно голым `import` — и это было бы ровно ложное
усиление: прибор остался бы непозванным, а сторож замолчал бы. Мерку назвала
карточка `inbox-dve-siroty-hrapovika-storozhei-shared-re` (цикл #1191, 18.11),
а не эта сессия: «проба обязана мерить ИСХОД (число зовущих дверь), а не
наличие импорта».

У каждой отвечающей сцены есть ОБРАТНАЯ половина: прибор, который всё называет
измеренным, и прибор, который не называет ничего, одинаково бесполезны, а
различить их можно только парой сцен с ПРОТИВОПОЛОЖНЫМИ ответами.

Время здесь не предмет: ни одна сцена не судит о свежести.
"""
# LLM_FORBIDDEN
# FROZEN-DATE-OK: injected-clock — у единственного литерала (`_NOW`) ЗАКРЕПЛЕНЫ
# ОБЕ стороны, и это приём №1 из `.claude/rules/deployment.md`, а не записка
# рядом со стенными часами. `_NOW` ПЕРЕДАЁТСЯ входом: позиционным аргументом
# `now` в `ac.run_checks(...)` и именованным `now=_NOW` в `_summarize_json`
# читателя; других отметок времени в сценах нет ВОВСЕ, поэтому сравнивать
# литерал не с чем — ни одна проверка здесь не спрашивает «сколько прошло».
# Подпроцесса, судящего о свежести, файл не поднимает ни одного (девятая дверь
# семейства, ADR-897), поэтому инъекция не кончается на его границе.
# Первая редакция файла литерала не имела и НЕ ПРОШЛА `test_frozen_date_ratchet`
# иначе: `run_checks` требует `now` обязательным аргументом. Пометка поставлена
# ПОСЛЕ замера батареей, а в базу храповика НЕ ДОПИСАНО ни одного имени (инв. #16).
from __future__ import annotations

import ast
import datetime as dt
import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

from spa_core.monitoring import architecture_conformance as ac  # noqa: E402
from spa_core.monitoring import shared_read_door_leverage as lev  # noqa: E402


def _office():
    """Читатель шага 0-офис — ввозится ПО ПУТИ: он живёт в `scripts/`, а не в пакете."""
    path = _ROOT / "scripts" / "consume_office_reports.py"
    spec = importlib.util.spec_from_file_location("_office_for_lever_probe", path)
    if spec is None or spec.loader is None:
        pytest.fail(f"НЕ ИЗМЕРЕНО: читателя шага 0-офис не ввезти из {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── 1. ЗАМЕР: дверь отвечает числом, а не признаком ──────────────────────────

def test_the_lever_door_answers_with_a_NUMBER_on_the_live_tree():
    """ИСХОД, а не структура: дверь возвращает ярлык из словаря И ЧИСЛО зовов.

    «Рычаг пуст» и «у 28 связей рычага нет» — разные утверждения, и читателю
    нужно ВТОРОЕ. Признак вместо числа превратил бы замер в лозунг.
    """
    got = ac.shared_read_door_lever(str(_ROOT))
    assert got["status"] in ac.LEVER_STATES, got
    assert got["status"] != "unmeasured", got          # на своём дереве измеримо
    # `type(... ) is int`, а НЕ `isinstance`: в Python `bool` — подкласс `int`, и
    # `isinstance(False, int)` отвечает `True`. Мутация «заменить число
    # ПРИЗНАКОМ» (`bool(counts.get(...))`) первую редакцию этой сцены ПЕРЕЖИЛА —
    # то есть мерка принимала ровно то, что обязана была ловить. Дефект был у
    # СЦЕНЫ, а не у кода, и записан он замером, а не рассуждением.
    for key in ("calls_the_door", "imports_but_calls_no_read_door", "helpers"):
        assert type(got[key]) is int, (key, type(got[key]).__name__, got)
    assert got["helpers"] > 0, got


def test_the_vocabulary_of_outcomes_is_the_PROBERS_own_not_a_second_copy():
    """Два определения словаря разошлись бы, и `unmeasured` у одного стало бы
    `пусто` у другого. Сверяется с ПРИБОРОМ, а не с литералом рядом."""
    assert set(ac.LEVER_STATES) == set(lev.EXIT_CODES), (
        ac.LEVER_STATES, sorted(lev.EXIT_CODES))


# ── 2. три исхода РАЗЛИЧИМЫ, и каждый НАЗВАН (инв. #17) ──────────────────────

#: Маркер каждого исхода. Проверяется ИМЕННО маркер, а не различность строк:
#: «различимость строк — ещё не НАЗВАННЫЙ исход» (мутация «снять ветку
#: unmeasured» выживает при зелёном `len(set(lines)) == 4`).
_MARKERS = {
    "not_asked": "НЕ СПРАШИВАЛИ",
    "unmeasured": "НЕ ИЗМЕРЕНО",
    "lever_empty": "ПУСТ",
    "lever_found": "НАЙДЕН",
}

_FOUND = {"status": "lever_found", "calls_the_door": 4,
          "imports_but_calls_no_read_door": 2, "helpers": 6,
          "best_door": {"rel": "h.py", "doors": ["d:1 open"], "callers_n": 3}}
_EMPTY = {"status": "lever_empty", "calls_the_door": 0,
          "imports_but_calls_no_read_door": 28, "helpers": 6, "best_door": None}
_UNMEASURED = {"status": "unmeasured", "reason": "прибор не ввезён: ImportError()"}


@pytest.mark.parametrize("marker,lever", [
    (_MARKERS["not_asked"], None),
    (_MARKERS["unmeasured"], _UNMEASURED),
    (_MARKERS["lever_empty"], _EMPTY),
    (_MARKERS["lever_found"], _FOUND),
])
def test_each_outcome_is_NAMED_by_its_own_marker(marker, lever):
    line = ac.format_shared_read_lever(lever)
    assert marker in line, (marker, line)
    others = [m for m in _MARKERS.values() if m != marker
              and not (marker == _MARKERS["unmeasured"] and m == "НЕ СПРАШИВАЛИ")
              and not (marker == _MARKERS["not_asked"] and m == "НЕ ИЗМЕРЕНО")]
    assert not [m for m in others if m in line], (marker, line)


def test_not_asked_and_unmeasured_are_DIFFERENT_answers():
    """Четвёртый исход — не декорация. «Дверь не спрашивали ВОВСЕ» и
    «спросили, замер не состоялся» — разные утверждения, и склеить их значило
    бы объявить измеренным то, чего никто не мерил."""
    assert ac.format_shared_read_lever(None) != \
        ac.format_shared_read_lever(_UNMEASURED)
    assert "не передан" in ac.format_shared_read_lever(None)


def test_the_empty_lever_line_carries_BOTH_numbers_and_names_whose_subject_it_is():
    """Числа ищутся ВМЕСТЕ С ИХ СЛОВАМИ, а не голой подстрокой.

    Первая редакция спрашивала `"0" in line`, и мутация «печатать пустой рычаг
    БЕЗ числа зовов» её ПЕРЕЖИЛА: ноль в строке нашёлся — внутри `G1013`.
    Голая цифра утверждением о числе не является; дефект был у СЦЕНЫ.
    """
    line = ac.format_shared_read_lever(_EMPTY)
    assert "ЗОВУТ 0 " in line, line
    assert "при 28 связ" in line, line
    assert "помощников 6" in line, line
    assert "G1013" in line, line          # чья это работа — сказано в строке


def test_the_reason_of_unmeasured_reaches_the_line():
    """Голое «НЕ ИЗМЕРЕНО» без причины — тот же немой исход (урок #236)."""
    assert "ImportError" in ac.format_shared_read_lever(_UNMEASURED)


# ── 3. порванные звенья: каждое ПООДИНОЧКЕ, с названным звеном ───────────────

def test_broken_link_prober_absent__is_unmeasured_not_zero(monkeypatch):
    """Звено 1: прибор не ввозится. Ноль здесь был бы ЛОЖЬЮ в опасную сторону —
    «рычага нет» неотличимо от «мерить было нечем»."""
    import builtins
    real = builtins.__import__

    def _no_prober(name, globals=None, locals=None, fromlist=(), level=0):
        # `from spa_core.monitoring import shared_read_door_leverage` зовёт
        # `__import__` с `name="spa_core.monitoring"`, а имя прибора приходит в
        # `fromlist`. Сцена, спросившая только `name`, НЕ ОБЕСПЕЧИЛА бы свою
        # предпосылку и судила бы о работающем ввозе — предпосылка проверяется
        # ниже отдельным `assert`, а не принимается на веру.
        if "shared_read_door_leverage" in (name, *(fromlist or ())):
            raise ImportError("сцена: прибор убран")
        return real(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _no_prober)
    with pytest.raises(ImportError):
        from spa_core.monitoring import shared_read_door_leverage  # noqa: F401
    got = ac.shared_read_door_lever(str(_ROOT))
    assert got["status"] == "unmeasured", got
    assert "не ввезён" in (got["reason"] or ""), got


def test_broken_link_prober_raises__is_unmeasured_with_a_named_reason(monkeypatch):
    """Звено 2: замер падает. Исключение не имеет права убить сторожа
    архитектуры — у него своя работа, а рычаг тут гость."""
    def _boom(root, **kw):
        raise RuntimeError("сцена: замер упал")

    monkeypatch.setattr(lev, "measure", _boom)
    got = ac.shared_read_door_lever(str(_ROOT))
    assert got["status"] == "unmeasured", got
    assert "замер не состоялся" in (got["reason"] or ""), got
    assert "сцена: замер упал" in (got["reason"] or ""), got


def test_broken_link_label_outside_the_vocabulary__is_unmeasured(monkeypatch):
    """Звено 3: прибор вернул ярлык, которого в словаре исходов нет. Пропустить
    его значило бы напечатать «НАЙДЕН» про ответ, которого никто не объявлял."""
    monkeypatch.setattr(lev, "verdict", lambda doc: "lever_maybe")
    got = ac.shared_read_door_lever(str(_ROOT))
    assert got["status"] == "unmeasured", got
    assert "вне словаря" in (got["reason"] or ""), got


def test_broken_link_counts_absent__is_unmeasured_not_a_measured_zero(monkeypatch):
    """Звено 5 (цикл #1364): документ БЕЗ объявленного словаря `counts`.

    Прежняя форма `doc.get("counts") or {}` склеивала этот исход с «счёт равен
    нулю» ПО ПОСТРОЕНИЮ: оба печатали `calls_the_door: None`, то есть провал
    контракта выходил наружу неотличимым от замера. Член класса `or_falsy`
    храповика `test_absent_observation_ratchet` (координата
    `architecture_conformance.py:642`).

    Звено ДОСТИЖИМО, а не выдумано сценой: `measure(root, doc=...)` принимает
    чужой документ входом, и `verdict` на документе без `counts` отвечает
    `lever_empty` — то есть ВЕРДИКТ У ПРИБОРА ЕСТЬ, и дверь обязана отказать
    САМА.
    """
    doc = {"schema": "shared-read-door-leverage/1", "root": str(_ROOT),
           "producers_measurable": 3, "helpers": [], "best": None}
    monkeypatch.setattr(lev, "measure", lambda root, **kw: doc)
    assert lev.verdict(doc) in ac.LEVER_STATES, (
        "предпосылка сцены: прибор на таком документе вердикт ВЫНОСИТ, "
        "поэтому отказать обязана дверь, а не он")
    got = ac.shared_read_door_lever(str(_ROOT))
    assert got["status"] == "unmeasured", got
    assert "counts" in (got["reason"] or ""), got


def test_counts_of_the_WRONG_KIND_is_absence_not_a_crash(monkeypatch):
    """Мусор в поле замером не является (`observed(..., kind=dict)`).

    Без рода значения дверь приняла бы список за словарь и упала бы на
    `counts.get` ВНУТРИ сторожа архитектуры — то есть исключение гостя убило бы
    хозяина (ровно то, чего не допускает звено 2 выше).
    """
    doc = {"schema": "shared-read-door-leverage/1", "root": str(_ROOT),
           "producers_measurable": 3, "helpers": [], "best": None,
           "counts": []}
    monkeypatch.setattr(lev, "measure", lambda root, **kw: doc)
    got = ac.shared_read_door_lever(str(_ROOT))
    assert got["status"] == "unmeasured", got
    assert "counts" in (got["reason"] or ""), got


def test_a_counts_of_zero_is_a_MEASURED_zero_not_unmeasured(monkeypatch):
    """Обратная половина звена 5, без которой починка была бы разменом.

    «Счёт измерен и равен нулю» обязано ОСТАТЬСЯ ответом о мире: отказ здесь
    был бы той же болезнью наизнанку — краснотой на ВЕРНОМ состоянии.
    """
    doc = {"schema": "shared-read-door-leverage/1", "root": str(_ROOT),
           "producers_measurable": 3, "helpers": [], "best": None,
           "counts": {lev.C_CALLS: 0, lev.C_IMPORTS_ONLY: 0,
                      lev.C_UNMEASURED: 0, "helpers": 0}}
    monkeypatch.setattr(lev, "measure", lambda root, **kw: doc)
    got = ac.shared_read_door_lever(str(_ROOT))
    assert got["status"] == "lever_empty", got
    assert got["calls_the_door"] == 0, got
    assert got["reason"] is None, got


def test_broken_link_tree_absent__is_unmeasured(tmp_path):
    """Звено 4: дерева нет. Прибор поднимает `Unmeasured`, и дверь обязана
    назвать это третьим исходом, а не нулём."""
    got = ac.shared_read_door_lever(str(tmp_path / "нет-такого-дерева"))
    assert got["status"] == "unmeasured", got
    assert got["reason"], got


def test_the_door_is_CALLED_not_merely_imported():
    """Обратная половина к храповику: голый `import` его гасит ЛОЖНО.

    Меряется AST: у сторожа архитектуры обязан быть ВЫЗОВ, чья цель —
    `measure` прибора. Упоминание имени в прозе или в строке зовом не является
    (дословно ловушка самого прибора: строка, равная имени двери, — данные).
    """
    src = (_ROOT / "spa_core" / "monitoring"
           / "architecture_conformance.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    alias = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and \
                node.module.endswith("monitoring"):
            for a in node.names:
                if a.name == "shared_read_door_leverage":
                    alias = a.asname or a.name
    assert alias, "сторож архитектуры не ввозит прибор рычага вовсе"
    calls = [n for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name)
             and n.func.value.id == alias
             and n.func.attr in ("measure", "verdict")]
    assert len(calls) >= 2, (
        f"зовов прибора {len(calls)}: нужен и замер (`measure`), и вердикт "
        "(`verdict`) — импорт без зова есть ровно то ложное усиление, против "
        "которого написана карточка inbox-dve-siroty-hrapovika-storozhei-shared-re")


def test_the_LIVE_wiring_passes_the_MEASURED_lever_not_a_placeholder():
    """ДЫРА ПОКРЫТИЯ, найденная мутацией: `main()` может перестать передавать замер.

    Мутация «`shared_read_lever=shared_read_door_lever()` → `=None`» ПЕРЕЖИЛА
    первую редакцию батареи: дверь замера на месте, прибор зовётся ВНУТРИ неё,
    стем модуля в файле есть ⇒ и AST-сцена, и храповик сирот зелены. А живой
    агент при этом писал бы `None`, читатель печатал бы «НЕ СПРАШИВАЛИ», и
    проводка была бы мертва МОЛЧА.

    Поэтому спрашивается именно ПРОВОДКА: у зова `run_checks` в `main()`
    именованный аргумент `shared_read_lever` обязан быть ВЫЗОВОМ двери замера, а
    не `None` и не литералом.
    """
    src = (_ROOT / "spa_core" / "monitoring"
           / "architecture_conformance.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    main_fn = [n for n in ast.walk(tree)
               if isinstance(n, ast.FunctionDef) and n.name == "main"]
    assert main_fn, "у сторожа архитектуры нет `main` — проводку мерить нечем"
    wired = []
    for node in ast.walk(main_fn[0]):
        if not isinstance(node, ast.Call):
            continue
        for kw in node.keywords:
            if kw.arg != "shared_read_lever":
                continue
            wired.append(kw.value)
    assert len(wired) == 1, (
        f"именованных аргументов `shared_read_lever` в `main` — {len(wired)}: "
        "ровно один обязателен, иначе непонятно, какой из них доедет")
    value = wired[0]
    assert isinstance(value, ast.Call), (
        "проводка передаёт не ВЫЗОВ двери замера, а "
        f"{type(value).__name__} — живой агент писал бы в отчёт «НЕ СПРАШИВАЛИ»")
    name = (value.func.id if isinstance(value.func, ast.Name)
            else getattr(value.func, "attr", None))
    assert name == "shared_read_door_lever", (
        f"проводка зовёт {name!r}, а не дверь замера `shared_read_door_lever`")


# ── 4. поле доезжает до ОТЧЁТА и НЕ двигает вердикт ─────────────────────────

_NOW = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)   # не предмет: срок не судится


def _bare_report(lever, **kw):
    return ac.run_checks({"agents": [], "artifacts": []}, set(), lambda rel: None,
                         {}, _NOW, shared_read_lever=lever,
                         absence_of=lambda path, *, now: {"verdict": "unknown"}, **kw)


#: Сцена, у которой вердикт доходит до `OK`, — и это НЕ украшение.
#:
#: `_bare_report` без этих входов даёт `overall = "UNCHECKED"` (`B5_manifest`:
#: дрейф манифеста не измерен), и ветка вердикта, решающая о рычаге, в такой
#: сцене НЕ ДОСТИГАЕТСЯ ВОВСЕ. Мутация «пустой рычаг двигает вердикт в WARN»
#: поэтому ПЕРЕЖИЛА две редакции батареи: сцена сравнивала `UNCHECKED` с
#: `UNCHECKED` и была слепа по построению. Мутация без РАЗЛИЧАЮЩЕЙ сцены
#: выживает — и выжившую записывают, а не замазывают.
_VERDICT_REACHES_OK = {"drift_measured": True, "drift_problems": []}


def test_the_field_reaches_the_report():
    rep = _bare_report(_EMPTY)
    assert rep["shared_read_lever"] == _EMPTY, rep.get("shared_read_lever")


def test_a_report_nobody_asked_carries_None_not_a_fabricated_zero():
    """Библиотечный зов без входа — ТРЕТИЙ исход, и он отличается от нуля."""
    assert _bare_report(None)["shared_read_lever"] is None


def test_the_field_does_not_move_the_verdict():
    """Несущая половина: рычаг пуст СЕГОДНЯ, это давнее названное состояние, и
    находка на нём была бы краснотой на ВЕРНОМ состоянии — она заперла бы
    чужую починку (урок ADR-1073). Вердикт обязан быть ПОБАЙТОВО прежним."""
    without, with_lever = _bare_report(None), _bare_report(_EMPTY)
    for key in ("overall", "exit_code", "counts", "findings", "unchecked", "aged"):
        assert without[key] == with_lever[key], key
    found = _bare_report(_FOUND)
    assert found["overall"] == without["overall"], found["overall"]

    # РАЗЛИЧАЮЩАЯ половина: сцена, где вердикт доходит до `OK`. Без неё ветка,
    # решающая о рычаге, не достигается, и сравнение `UNCHECKED` с `UNCHECKED`
    # зелено при ЛЮБОМ поведении рычага.
    clean = _bare_report(None, **_VERDICT_REACHES_OK)
    assert clean["overall"] == "OK", (clean["overall"], clean["unchecked"])
    for lever in (_EMPTY, _FOUND, _UNMEASURED):
        got = _bare_report(lever, **_VERDICT_REACHES_OK)
        assert got["overall"] == "OK", (lever.get("status"), got["overall"])
        assert got["exit_code"] == clean["exit_code"], lever.get("status")
        assert got["counts"] == clean["counts"], lever.get("status")


def test_the_producer_PRINTS_the_lever():
    """Блок в JSON, который не печатается, — тот же немой исход этажом выше."""
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ac._print_report(_bare_report(_EMPTY), {"source": "сцена"})
    out = buf.getvalue()
    assert _MARKERS["lever_empty"] in out, out
    assert "[РЫЧАГ ЧТЕНИЯ]" in out, out


def test_the_producer_prints_the_third_outcome_too():
    """Обратная половина: «не спрашивали» тоже ЗВУЧИТ, иначе молчащий третий
    исход неотличим от чистого."""
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ac._print_report(_bare_report(None), {"source": "сцена"})
    assert _MARKERS["not_asked"] in buf.getvalue(), buf.getvalue()


# ── 5. читатель шага 0-офис ─────────────────────────────────────────────────

def _summary(lever_doc, present=True):
    office = _office()
    data = {"overall": "OK", "counts": {"critical": 0, "warn": 0, "aged": 0,
                                        "unchecked": 0},
            "findings": [], "generated_at": _NOW.isoformat()}
    if present:
        data["shared_read_lever"] = lever_doc
    return office, data, office._summarize_json(
        "/нет/такого/architecture_conformance.json", data, now=_NOW)


def test_the_office_reader_PRINTS_the_lever():
    _, _, lines = _summary(_EMPTY)
    joined = "\n".join(lines)
    assert _MARKERS["lever_empty"] in joined, joined
    assert "28" in joined, joined


def test_the_office_reader_prints_the_unmeasured_outcome():
    """Обратная половина к предыдущей сцене."""
    _, _, lines = _summary(_UNMEASURED)
    assert _MARKERS["unmeasured"] in "\n".join(lines), lines


def test_the_office_reader_uses_the_SAME_print_door_as_the_producer():
    """Дверь ОДНА: вывод читателя обязан СОВПАСТЬ со строкой производителя.

    Сверяется ИСХОДОМ (равенство строк), а не отсутствием подстроки: своя копия
    формата у читателя разошлась бы с производителем молча, и «НЕ ИЗМЕРЕНО» у
    одного стало бы «пусто» у другого.
    """
    for doc in (_EMPTY, _FOUND, _UNMEASURED, None):
        _, _, lines = _summary(doc)
        want = ac.format_shared_read_lever(doc)
        assert any(l.strip() == want for l in lines), (doc, want, lines)


def test_the_office_reader_declares_the_field_in_its_schema():
    """ИСХОД, не структура: производитель, ПЕРЕСТАВШИЙ писать поле, обязан быть
    НАЗВАН читателем, а не прочитан как чистый. Сцена убирает поле и требует,
    чтобы сверка схемы о нём заговорила."""
    office, data, _ = _summary(_EMPTY, present=False)
    said = office._schema_drift("architecture_conformance.json", data,
                                root=str(_ROOT))
    assert any("shared_read_lever" in s for s in said), said


def test_the_office_reader_NAMES_an_unimportable_print_door(monkeypatch):
    """ДЫРА ПОКРЫТИЯ, найденная мутацией: третий исход у ЧИТАТЕЛЯ был без сцены.

    Мутация «снять строку „дверь печати не ввезена“ и поставить `pass`»
    ПЕРЕЖИЛА первую редакцию батареи — ни одна сцена не подавала читателю
    сломанный ввоз. Это ровно тот немой третий исход, против которого написан
    инв. #17: «не измерено» стало бы неотличимо от «нечего называть».
    """
    office = _office()
    import builtins
    real = builtins.__import__

    def _no_door(name, globals=None, locals=None, fromlist=(), level=0):
        if "format_shared_read_lever" in (fromlist or ()):
            raise ImportError("сцена: дверь печати убрана")
        return real(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _no_door)
    data = {"overall": "OK", "counts": {"critical": 0, "warn": 0, "aged": 0,
                                        "unchecked": 0},
            "findings": [], "shared_read_lever": _EMPTY}
    lines = office._summarize_json(
        "/нет/такого/architecture_conformance.json", data, now=_NOW)
    joined = "\n".join(lines)
    assert "дверь печати не ввезена" in joined, joined
    assert _MARKERS["unmeasured"] in joined, joined


def test_a_report_that_CARRIES_the_field_produces_no_schema_gap():
    """Обратная половина: сверка, которая жалуется ВСЕГДА, не мера."""
    office, data, _ = _summary(_EMPTY)
    said = office._schema_drift("architecture_conformance.json", data,
                                root=str(_ROOT))
    assert not [s for s in said if "shared_read_lever" in s], said


# ── 6. контроль САМОЙ ПРОБЫ приёмки (acceptance.md п. 3) ────────────────────
#
# ДЫРА ПОКРЫТИЯ, найденная мутациями: у пробы не было НИ ОДНОЙ сцены. Две
# мутации («проба зачитывает наличие импорта вместо исхода» и «проба зелена при
# дописанном в KNOWN_UNWIRED имени») ПЕРЕЖИЛИ первую редакцию батареи — то есть
# мерку приёмки не мерил никто, и «проба зелена» означало ровно то, что проба
# ничего не спрашивает. Порядок `.claude/rules/acceptance.md` п. 3 требует
# обратного: проба зелена на ЦЕЛОМ контуре и красна на КАЖДОМ порванном звене,
# с названным звеном.

def _probe():
    from spa_core.monitoring import card_acceptance as ca
    name = "shared_read_lever_reaches_a_live_reader"
    assert name in ca.PROBES, f"проба {name!r} не зарегистрирована в реестре"
    return ca, ca._probe_shared_read_lever_reaches_a_live_reader


def _stub_office(tmp_path: pathlib.Path, schema: str, body: str) -> pathlib.Path:
    """ОДНОРАЗОВОЕ дерево с подставным читателем — живое не трогается ни байтом."""
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    (tree / "scripts" / "consume_office_reports.py").write_text(
        f'_READ_SCHEMA = {{"architecture_conformance.json": {schema}}}\n'
        f"def _summarize_json(path, data, **kw):\n    {body}\n",
        encoding="utf-8")
    return tree


def test_the_probe_is_satisfied_on_the_whole_contour():
    ca, probe = _probe()
    verdict, why = probe(None, repo_root=str(_ROOT))
    assert verdict == ca.SATISFIED, (verdict, why)
    assert "ПРОЗВУЧАЛА" in why, why


def test_the_probe_refuses_an_argument():
    ca, probe = _probe()
    verdict, _ = probe("что-нибудь")
    assert verdict == ca.UNMEASURED


def test_the_probe_is_UNMEASURED_when_the_tree_cannot_answer(tmp_path):
    """Нечем измерить ≠ «исполнено»: дерева нет ⇒ `unmeasured`, не отказ."""
    ca, probe = _probe()
    verdict, why = probe(None, repo_root=str(tmp_path / "нет-дерева"))
    assert verdict == ca.UNMEASURED, (verdict, why)


def test_broken_link_probe__reader_does_not_declare_the_field(monkeypatch, tmp_path):
    """Порванное звено пробы: поле снято из схемы чтения шага 0-офис.

    Сцена подкладывает ЧУЖОЕ дерево, у которого читатель поля не объявляет —
    это и есть состояние чистого `origin/main`, на котором проба обязана
    отказать. Дерево одноразовое, живое не трогается.
    """
    ca, probe = _probe()
    tree = _stub_office(tmp_path, '("overall",)', "return []")
    # Дверь замера подменена НАМЕРЕННО: у одноразового дерева своего `spa_core`
    # нет, и без подмены проба отказала бы по ДРУГОЙ причине — «дерево не
    # отвечает», то есть сцена судила бы не о том звене, которое рвёт.
    monkeypatch.setattr(ac, "shared_read_door_lever", lambda root=None: _EMPTY)
    verdict, why = probe(None, repo_root=str(tree))
    assert verdict == ca.NOT_SATISFIED, (verdict, why)
    assert "не объявлено в схеме чтения" in why, why


def test_broken_link_probe__line_does_not_sound_at_the_reader(monkeypatch, tmp_path):
    """Порванное звено пробы: поле объявлено, а строка у читателя НЕ ЗВУЧИТ.

    Это обратная половина к предыдущей сцене и ровно та мутация, что пережила
    первую редакцию: объявить поле в схеме дешевле, чем его напечатать.
    """
    ca, probe = _probe()
    tree = _stub_office(tmp_path, '("overall", "shared_read_lever")',
                        'return ["   [РЫЧАГ ЧТЕНИЯ] см. отчёт"]')
    monkeypatch.setattr(ac, "shared_read_door_lever", lambda root=None: _EMPTY)
    verdict, why = probe(None, repo_root=str(tree))
    assert verdict == ca.NOT_SATISFIED, (verdict, why)
    assert "не прозвучала у читателя" in why, why


def test_broken_link_probe__name_appended_to_the_baseline_is_refused(monkeypatch):
    """Порванное звено пробы: имя ДОПИСАНО в `KNOWN_UNWIRED` (инв. #16).

    Самый опасный путь к зелени — не починить проводку, а объявить сироту
    известной. Проба обязана отказать ИМЕННО на нём, иначе она зачитывает
    молчание сторожа за исполнение.
    """
    ca, probe = _probe()
    from spa_core.tests import test_unwired_guard_modules_ratchet as ratchet
    orphan = "spa_core/monitoring/shared_read_door_leverage.py"
    monkeypatch.setattr(ratchet, "KNOWN_UNWIRED",
                        ratchet.KNOWN_UNWIRED | {orphan})
    verdict, why = probe(None, repo_root=str(_ROOT))
    assert verdict == ca.NOT_SATISFIED, (verdict, why)
    assert "KNOWN_UNWIRED" in why and "инв. #16" in why, why


def test_broken_link_probe__ratchet_still_names_the_orphan(monkeypatch):
    """Порванное звено пробы: храповик всё ещё числит прибор сиротой."""
    ca, probe = _probe()
    from spa_core.tests import test_unwired_guard_modules_ratchet as ratchet
    orphan = "spa_core/monitoring/shared_read_door_leverage.py"
    monkeypatch.setattr(ratchet, "_census", lambda: {orphan})
    verdict, why = probe(None, repo_root=str(_ROOT))
    assert verdict == ca.NOT_SATISFIED, (verdict, why)
    assert "числит" in why, why


def test_broken_link_probe__a_boolean_is_not_a_NUMBER(monkeypatch):
    """Порванное звено пробы: дверь вернула ПРИЗНАК вместо числа.

    Та же ловушка, что у сцены замера: `bool` — подкласс `int`, и `isinstance`
    принял бы `False` за число. Проба обязана спрашивать РОД значения.
    """
    ca, probe = _probe()
    real = ac.shared_read_door_lever

    def _bool_instead(root=None):
        out = dict(real(root))
        out["calls_the_door"] = bool(out["calls_the_door"])
        return out

    monkeypatch.setattr(ac, "shared_read_door_lever", _bool_instead)
    verdict, why = probe(None, repo_root=str(_ROOT))
    assert verdict == ca.NOT_SATISFIED, (verdict, why)
    assert "не ЧИСЛО" in why, why


# ── 7. положительный контроль САМОЙ аварии ──────────────────────────────────

def test_the_orphan_is_no_longer_named_by_the_unwired_ratchet():
    """Авария воспроизводится: до ADR-1202 храповик называл прибор сиротой.

    Это критерий самой карточки («зелёный БЕЗ дописывания имён в
    `KNOWN_UNWIRED`»), и он проверяется ЧУЖИМ сторожем, а не своим — мерку
    выбирал не этот цикл.
    """
    from spa_core.tests import test_unwired_guard_modules_ratchet as ratchet
    orphan = "spa_core/monitoring/shared_read_door_leverage.py"
    assert orphan not in ratchet.KNOWN_UNWIRED, (
        "имя дописано в KNOWN_UNWIRED — это запрещено (инв. #16)")
    assert orphan not in ratchet._census(), (
        "храповик всё ещё числит прибор сиротой: проводка не состоялась")
