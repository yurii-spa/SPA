"""Приёмка переписи `scripts/unmeasured_gate_order_census.py` (ADR-1152).

Предмет переписи — класс «проба отдаёт НЕ ИЗМЕРЕНО при уже известном ЛОЖНОМ члене
конъюнкции», найденный циклом #1297 (ADR-1151) на пробе §34 приказа владельца «Portfolio
CIO». Здесь закрепляется САМА МЕРА: её граница с верными воротами, её анкеры-слепки и её
три исхода.

Почему анкер — СЛЕПОК КОДА, а не состояние дерева: память #1150 (ADR-1150). Контроль,
анкерованный на члене, которого ЧИНИШЬ, краснеет НАВСЕГДА — после починки всех четырёх
членов перепись обязана говорить «предмет ПУСТ», и она же обязана по-прежнему узнавать
дефект в слепке. Поэтому сцены здесь синтетические, а живой замер спрашивается отдельно.

Часов, pid, сети, git-окружения и подпроцессов эти тесты не трогают — ни одной двери из
`.claude/rules/deployment.md` §§ про календарь, личность процесса и git-окружение.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
CENSUS_PATH = REPO_ROOT / "scripts" / "unmeasured_gate_order_census.py"
PROBE = "unmeasured_gate_order_population_measured"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from spa_core.monitoring import card_acceptance as CA  # noqa: E402


def _load():
    spec = importlib.util.spec_from_file_location("spa_ugo_census_test", CENSUS_PATH)
    mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
    sys.modules["spa_ugo_census_test"] = mod
    spec.loader.exec_module(mod)                          # type: ignore[union-attr]
    return mod


UGO = _load()


def _fn(source: str):
    """Разобрать слепок и вернуть узел его ЕДИНСТВЕННОЙ функции."""
    tree = ast.parse(source)
    return next(n for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))


# ── сцены класса: предмет и его границы ──────────────────────────────────────

SUBJECT = """
def p(arg):
    unknown = {n: r for n, r in rows.items() if r.get('kind') == UNMEASURED}
    if unknown:
        return UNMEASURED, 'род не измерен'
    bad = {n: r for n, r in rows.items() if r.get('kind') != 'ok'}
    if bad:
        return NOT_SATISFIED, 'не исполнено'
    return SATISFIED, 'всё на месте'
"""

REORDERED = """
def p(arg):
    unknown = {n: r for n, r in rows.items() if r.get('kind') == UNMEASURED}
    bad = {n: r for n, r in rows.items() if r.get('kind') != 'ok'}
    if bad:
        return NOT_SATISFIED, 'не исполнено'
    if unknown:
        return UNMEASURED, 'род не измерен'
    return SATISFIED, 'всё на месте'
"""

PREMISE = """
def p(arg, *, data_dir=None):
    if not carriers_read:
        return UNMEASURED, 'носитель не прочитан'
    bad = {n: r for n, r in rows.items() if r.get('kind') != 'ok'}
    if bad:
        return NOT_SATISFIED, 'не исполнено'
    return SATISFIED, 'всё на месте'
"""

NO_FILTER = """
def p(arg):
    everyone = {n: r for n, r in rows.items()}
    if everyone:
        return UNMEASURED, 'измерять нечего вовсе'
    bad = {n: r for n, r in rows.items() if r.get('kind') != 'ok'}
    if bad:
        return NOT_SATISFIED, 'не исполнено'
    return SATISFIED, 'всё на месте'
"""

OTHER_POPULATION = """
def p(arg):
    unknown = {n: r for n, r in others.items() if r.get('kind') == UNMEASURED}
    if unknown:
        return UNMEASURED, 'род не измерен'
    bad = {n: r for n, r in rows.items() if r.get('kind') != 'ok'}
    if bad:
        return NOT_SATISFIED, 'не исполнено'
    return SATISFIED, 'всё на месте'
"""

COMPOUND_GATE = """
def p(arg):
    unknown = {n: r for n, r in rows.items() if r.get('kind') == UNMEASURED}
    if unknown and strict:
        return UNMEASURED, 'род не измерен'
    bad = {n: r for n, r in rows.items() if r.get('kind') != 'ok'}
    if bad:
        return NOT_SATISFIED, 'не исполнено'
    return SATISFIED, 'всё на месте'
"""


def test_subject_scene_is_the_subject():
    """Ворота над ПОДМНОЖЕСТВОМ населения перед отказом над ТЕМ ЖЕ населением — предмет."""
    got = UGO.classify(_fn(SUBJECT))
    assert got["verdict"] == "subject", got
    assert got["unmeasured_gate"] == "unknown" and got["refusal_gate"] == "bad", got
    assert got["population"] == ["rows"], got
    assert got["line"] < got["refusal_line"], got


def test_reordered_scene_is_not_the_subject():
    """Отказ судится первым ⇒ не предмет. Иначе мера звала бы предметом порядок слов."""
    assert UGO.classify(_fn(REORDERED))["verdict"] == "premise"


def test_premise_gate_reading_an_input_is_not_the_subject():
    """Ворота «носитель не прочитан» верны ВСЕГДА: операнд — вход, а не население."""
    assert UGO.classify(_fn(PREMISE))["verdict"] == "premise"


def test_comprehension_without_a_filter_is_not_the_subject():
    """Комприхеншен без `if` выбирает население ЦЕЛИКОМ — «измерять нечего вовсе»."""
    assert UGO.classify(_fn(NO_FILTER))["verdict"] == "premise"


def test_two_different_populations_are_not_the_subject():
    """Нет ОБЩЕГО населения ⇒ ворота друг о друге ничего не утверждают."""
    assert UGO.classify(_fn(OTHER_POPULATION))["verdict"] == "premise"


def test_compound_gate_condition_is_not_judged():
    """`if unknown and strict:` есть ДРУГОЕ утверждение — мера о нём не судит.

    Отрицательный контроль честности границы: мера, назвавшая предметом и такие ворота,
    отвечала бы о том, чего не разбирала.
    """
    assert UGO.classify(_fn(COMPOUND_GATE))["verdict"] == "premise"


# ── двери меры ──────────────────────────────────────────────────────────────

def test_population_name_peels_a_method_call_without_arguments():
    """Положительный контроль НАСТОЯЩЕГО дефекта первой редакции прибора (#1298).

    `rows.items()` есть `Call(func=Attribute(value=Name('rows')))` — у такого вызова НЕТ
    аргументов. Первая редакция снимала только `args[0]` и население `rows` не видела
    ВОВСЕ: мера отвечала «общего населения нет» у всех четырёх настоящих членов класса, то
    есть давала ноль там, где предмет был.
    """
    expr = ast.parse("rows.items()", mode="eval").body
    assert UGO._population_name(expr) == "rows"
    assert UGO._population_name(ast.parse("sorted(rows)", mode="eval").body) == "rows"
    assert UGO._population_name(ast.parse("doc['rows'].items()", mode="eval").body) == "doc"
    assert UGO._population_name(ast.parse("f(1)(2)", mode="eval").body) is None


def test_filtered_bindings_require_a_filter():
    binds = UGO.filtered_comprehension_bindings(_fn(NO_FILTER))
    assert "everyone" not in binds, binds
    assert binds.get("bad") == frozenset({"rows"}), binds


def test_verdict_gates_are_ordered_by_line():
    gates = UGO.verdict_gates(_fn(SUBJECT))
    assert [g[2] for g in gates] == [UGO.UNMEASURED, UGO.NOT_SATISFIED], gates
    assert gates == sorted(gates), gates


# ── анкеры: слепки кода, а не состояние дерева ──────────────────────────────

def test_every_anchor_is_classified_as_declared():
    lines, broken = UGO._anchor_verdicts()
    assert not broken, broken
    assert len(lines) == len(UGO.ANCHORS) >= 3, lines


def test_the_positive_anchor_is_the_pre_fix_cio_probe():
    """Анкер держит ИЗВЕСТНОГО члена класса, и держит его СЛЕПКОМ (память #1150)."""
    source, expect = UGO.ANCHORS["cio_item_probe_before_ADR_1151"]
    assert expect is True
    assert UGO.classify(_fn(source))["verdict"] == "subject"


def test_a_broken_anchor_makes_the_census_unmeasured_not_empty(monkeypatch, capsys):
    """Анкер классифицирован неверно ⇒ НЕ ИЗМЕРЕНО (код 2) с НАЗВАННОЙ причиной.

    Память #1131: контроль ПОВЕРХНОСТИ не отвечает за ВЕРДИКТ. При сломанной мере число
    предмета было бы ответом о поверхности, которой она не видела, и ноль читался бы как
    «класс закрыт».

    **Причина сверяется, а не только код.** Выживший мутант цикла #1298 снимал ворота
    анкера из `report`, и код оставался 2 — но уже от соседней ветки «реестр проб пуст»,
    то есть НЕ ИЗМЕРЕНО объявлялось с ЧУЖОЙ причиной. Инв. #17 требует названной причины,
    поэтому мерить один код возврата недостаточно: мерка, не читающая причину, оставляет
    мутанта живым.
    """
    monkeypatch.setitem(UGO.ANCHORS, "deliberately_wrong", (PREMISE, True))
    doc = UGO.census()
    assert doc["anchor_broken"], doc
    assert doc["subject"] == [] and doc["surface"] == 0, doc
    assert UGO.report(doc) == 2
    out = capsys.readouterr().out
    assert "слепок-анкер классифицирован неверно" in out, out
    assert "deliberately_wrong" in out, out
    assert "реестр проб пуст" not in out, out


# ── живой замер и исходы ────────────────────────────────────────────────────

def test_live_census_parses_the_whole_registry_and_the_subject_is_empty():
    doc = UGO.census()
    assert not doc["anchor_broken"], doc["anchor_broken"]
    assert doc["surface"] == len(CA.PROBES), (doc["surface"], len(CA.PROBES))
    assert doc["unmeasured"] == [], doc["unmeasured"]
    assert doc["subject"] == [], [r["probe"] for r in doc["subject"]]


def test_report_returns_zero_on_an_empty_subject_and_one_on_a_finding(capsys):
    doc = UGO.census()
    assert UGO.report(doc) == 0
    assert "предмет ПУСТ" in capsys.readouterr().out
    doc["subject"] = [{"probe": "x", "line": 2, "unmeasured_gate": "u",
                       "refusal_gate": "m", "refusal_line": 5, "population": ["rows"]}]
    assert UGO.report(doc) == 1
    out = capsys.readouterr().out
    assert "ПРЕДМЕТ x" in out and "ВИЛКА 1 … 1" in out


def test_report_names_the_fork_when_something_is_unparsed(capsys):
    """НЕ РАЗОБРАННЫЕ нулём не считаются (инв. #17) — население печатается ВИЛКОЙ."""
    doc = UGO.census()
    doc["unmeasured"] = ["probe_x: тела не нашлось в исходнике реестра"]
    assert UGO.report(doc) == 0
    out = capsys.readouterr().out
    assert "ВИЛКА 0 … 1" in out and "НЕ РАЗОБРАНО 1" in out


def test_main_json_returns_zero_today_and_two_on_a_broken_anchor(capsys, monkeypatch):
    assert UGO.main(["--json"]) == 0
    assert '"subject": []' in capsys.readouterr().out
    monkeypatch.setitem(UGO.ANCHORS, "deliberately_wrong", (PREMISE, True))
    assert UGO.main(["--json"]) == 2


# ── проба приёмки карточки ──────────────────────────────────────────────────

def test_probe_is_registered_with_repo_root_as_input():
    assert PROBE in CA.PROBES
    assert "repo_root" in CA.probe_tree_inputs(PROBE)


def test_probe_is_satisfied_on_the_live_tree():
    verdict, why = CA.run_probe(PROBE, repo_root=str(REPO_ROOT))
    assert verdict == CA.SATISFIED, why
    assert "ПУСТ" in why and "анкеры-слепки" in why, why


def test_probe_refuses_an_argument():
    verdict, why = CA.run_probe(f"{PROBE}:foo")
    assert verdict == CA.UNMEASURED
    assert "аргумент" in why


def test_probe_without_the_census_is_not_satisfied(tmp_path):
    """Прибора нет ⇒ население НЕ ИЗМЕРЕНО, и это ОТКАЗ критерия, а не молчание."""
    (tmp_path / "scripts").mkdir()
    verdict, why = CA.run_probe(PROBE, repo_root=str(tmp_path))
    assert verdict == CA.NOT_SATISFIED, why
    assert "переписи населения нет" in why, why


def test_probe_is_unmeasured_when_a_door_is_missing(tmp_path):
    """Прибор есть, двери `classify` нет ⇒ спрашивать вердикт значением нечем."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "unmeasured_gate_order_census.py").write_text(
        "ANCHORS = {}\ncensus = None\n", encoding="utf-8")
    verdict, why = CA.run_probe(PROBE, repo_root=str(tmp_path))
    assert verdict == CA.UNMEASURED, why
    assert "нет двери" in why, why


def test_probe_is_not_satisfied_when_the_measure_is_wrong(tmp_path):
    """Мера, зовущая предметом ЛЮБУЮ пробу, критерия не выполняет.

    Сцена — прибор, у которого все двери на месте, а `classify` отвечает `subject` всегда:
    он покрасил бы 174 пробы из 178 и ответил бы на вопрос «есть ли в теле слово
    UNMEASURED», а не на нужный. Проба обязана поймать это ЗНАЧЕНИЕМ на сцене
    `refusal_first`, не дойдя до живого замера.
    """
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "unmeasured_gate_order_census.py").write_text(
        "ANCHORS = {}\n"
        "def classify(fn):\n"
        "    return {'verdict': 'subject', 'line': 1, 'unmeasured_gate': 'u',\n"
        "            'refusal_gate': 'm', 'refusal_line': 2, 'population': ['rows']}\n"
        "def census():\n"
        "    return {'anchor_broken': [], 'surface': 1, 'unmeasured': [], 'subject': [],\n"
        "            'premise': [], 'module': None}\n"
        "def filtered_comprehension_bindings(fn):\n"
        "    return {}\n"
        "def verdict_gates(fn):\n"
        "    return []\n", encoding="utf-8")
    verdict, why = CA.run_probe(PROBE, repo_root=str(tmp_path))
    assert verdict == CA.NOT_SATISFIED, why
    assert "refusal_first" in why, why


def test_probe_is_not_a_substring_check(tmp_path):
    """Прибор, у которого нужные слова лежат в КОММЕНТАРИИ, критерия не выполняет."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "unmeasured_gate_order_census.py").write_text(
        "# subject · предмет · ВИЛКА · анкеры-слепки · население класса ИЗМЕРЕНО\n"
        "ANCHORS = {}\n"
        "def classify(fn):\n"
        "    return {'verdict': 'premise'}\n"
        "def census():\n"
        "    return {'anchor_broken': [], 'surface': 1, 'unmeasured': [], 'subject': [],\n"
        "            'premise': [], 'module': None}\n"
        "def filtered_comprehension_bindings(fn):\n"
        "    return {}\n"
        "def verdict_gates(fn):\n"
        "    return []\n", encoding="utf-8")
    verdict, why = CA.run_probe(PROBE, repo_root=str(tmp_path))
    assert verdict == CA.NOT_SATISFIED, why
    assert "subject_gate_before_refusal" in why, why


def test_probe_is_unmeasured_when_the_census_raises(tmp_path):
    """Третий исход различим: прибор упал ⇒ НЕ ИЗМЕРЕНО с причиной, а не «предмет пуст»."""
    (tmp_path / "scripts").mkdir()
    # Сцена одалживает НАСТОЯЩУЮ меру переписи (её `classify` проходит все пять сцен пробы)
    # и ломает только живой замер — так проверяется ровно третий исход, а не мера.
    (tmp_path / "scripts" / "unmeasured_gate_order_census.py").write_text(
        f"import importlib.util, sys\n"
        f"_s = importlib.util.spec_from_file_location('_ugo_real', {str(CENSUS_PATH)!r})\n"
        f"_m = importlib.util.module_from_spec(_s)\n"
        f"sys.modules['_ugo_real'] = _m\n"
        f"_s.loader.exec_module(_m)\n"
        f"classify = _m.classify\n"
        f"filtered_comprehension_bindings = _m.filtered_comprehension_bindings\n"
        f"verdict_gates = _m.verdict_gates\n"
        f"ANCHORS = _m.ANCHORS\n"
        f"def census():\n"
        f"    raise RuntimeError('прибор сломан по построению сцены')\n",
        encoding="utf-8")
    verdict, why = CA.run_probe(PROBE, repo_root=str(tmp_path))
    assert verdict == CA.UNMEASURED, why
    assert "не отработала" in why and "прибор сломан" in why, why


# ── положительный контроль на САМ дефект, который перепись ищет ──────────────

@pytest.mark.parametrize("probe_name", [
    "counterfactual_tracks_every_declared_horizon",
    "every_declared_error_class_has_a_measurer",
    "every_declared_portfolio_kpi_has_a_producer",
    "daily_report_carries_every_cio_item",
])
def test_the_four_fixed_probes_judge_the_measured_refusal_first(probe_name):
    """Четыре починенных ADR-1152 пробы: ворота неполноты стои́т ПОСЛЕ измеренного отказа.

    Анкер — СЛЕПОК ИСХОДНИКА каждой пробы, разобранный мерой переписи, а не живой вердикт
    на живом `data/`: иначе контроль зависел бы от состояния трека (память #1150) и от
    дерева чисел, которого у этого теста нет.
    """
    fn_obj = CA.PROBES[probe_name]
    tree = ast.parse(pathlib.Path(CA.__file__).read_text(encoding="utf-8"))
    node = next(n for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                and n.name == fn_obj.__name__)
    got = UGO.classify(node)
    assert got["verdict"] == "premise", got
