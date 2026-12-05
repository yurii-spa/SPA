"""Контроль пробы приёмки `argv_substring_identity_class_is_closed` (ADR-1188/ADR-333).

# LLM_FORBIDDEN

Проба регистрируется в `card_acceptance.PROBES` только с контролем в ОБЕ стороны:
зелёная на целом контуре, красная на КАЖДОМ порванном звене — с названным звеном, —
и НЕ проходящая подстрокой (`.claude/rules/acceptance.md`, п. 3).

Целый контур здесь СОБИРАЕТСЯ сценой, а не ждётся от боевого дерева: сегодня в нём
четыре члена класса, и «зелёная половина» появилась бы только после починки четырёх
дверей. Сцена подменяет ПРИБОР (одноразовое дерево со своим
`spa_core/tests/_argv_substring_identity.py`), потому что предмет пробы — её
собственный контур «спросить прибор из НАЗВАННОГО дерева и различить три исхода», а
не правдивость самого прибора: её держит `test_argv_substring_identity_class.py`.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from spa_core.monitoring import card_acceptance as ca

PROBE_NAME = "argv_substring_identity_class_is_closed"
ROOT = Path(__file__).resolve().parents[2]

CLEAN = {
    "rows": [{"key": "a::command=", "outcome": "stable", "why": "по голове строки"}],
    "counters": {"ЧЛЕНОВ КЛАССА": 0, "НЕ ЧЛЕН (с причиной)": 1, "НЕ ПРИМЕНИМО": 0,
                 "НЕ ИЗМЕРЕНО": 0, "дверей объявлено": 1},
    "surface": {"undeclared": [], "declared_but_absent": [], "unreadable": [],
                "cross_check": {"agree": True}},
    "population": {"lower": 0, "upper": 0, "why_fork": "вилка сомкнута"},
}


def _tree(tmp_path: Path, *, body: str) -> Path:
    """Одноразовое дерево с подменённым ПРИБОРОМ по объявленному пути."""
    pkg = tmp_path / "spa_core" / "tests"
    pkg.mkdir(parents=True)
    (tmp_path / "spa_core" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "_argv_substring_identity.py").write_text(body, encoding="utf-8")
    return tmp_path


def _stub(report: dict | None, *, code: int = 0, raw: str | None = None) -> str:
    payload = raw if raw is not None else json.dumps(report, ensure_ascii=False)
    return ("import sys\n"
            f"sys.stdout.write({payload!r})\n"
            f"raise SystemExit({code})\n")


def _ask(root: Path) -> tuple[str, str]:
    return ca.PROBES[PROBE_NAME](None, repo_root=str(root))


def test_the_probe_is_registered_under_its_declared_name():
    assert PROBE_NAME in ca.PROBES, (
        "проба не в реестре — объявить её у карточки очередь не даст, и критерий "
        "останется прозой")


# ── целый контур ─────────────────────────────────────────────────────────────

def test_a_closed_class_is_satisfied(tmp_path):
    verdict, why = _ask(_tree(tmp_path, body=_stub(CLEAN)))
    assert verdict == ca.SATISFIED, why
    assert "членов 0" in why and "НЕ ИЗМЕРЕНО 0" in why, why


# ── порванные звенья: каждое НАЗВАНО ────────────────────────────────────────

def test_a_member_makes_it_not_satisfied_and_is_named(tmp_path):
    rep = json.loads(json.dumps(CLEAN))
    rep["rows"] = [{"key": "дверь/со/подстрокой.py::command=", "outcome": "flips",
                    "why": "цитата опознана как предмет"}]
    rep["counters"].update({"ЧЛЕНОВ КЛАССА": 1, "НЕ ЧЛЕН (с причиной)": 0})
    rep["population"] = {"lower": 1, "upper": 1, "why_fork": "сомкнута"}
    verdict, why = _ask(_tree(tmp_path, body=_stub(rep)))
    assert verdict == ca.NOT_SATISFIED, why
    assert "дверь/со/подстрокой.py::command=" in why, (
        "член класса обязан быть назван ПОИМЁННО — иначе починить его нечем")


def test_an_undeclared_call_makes_it_not_satisfied(tmp_path):
    rep = json.loads(json.dumps(CLEAN))
    rep["surface"]["undeclared"] = ["scripts/new_door.py::command="]
    verdict, why = _ask(_tree(tmp_path, body=_stub(rep)))
    assert verdict == ca.NOT_SATISFIED, why
    assert "scripts/new_door.py::command=" in why, why


def test_an_unmeasured_door_is_unmeasured_not_satisfied(tmp_path):
    """НЕ ИЗМЕРЕНО не выдаётся ни за «чисто», ни за «не выполнено» (инв. #17)."""
    rep = json.loads(json.dumps(CLEAN))
    rep["counters"]["НЕ ИЗМЕРЕНО"] = 1
    rep["population"] = {"lower": 0, "upper": 1, "why_fork": "вилка"}
    verdict, why = _ask(_tree(tmp_path, body=_stub(rep)))
    assert verdict == ca.UNMEASURED, why
    assert "0…1" in why or "вилка" in why, why


def test_exit_code_two_is_unmeasured(tmp_path):
    verdict, why = _ask(_tree(tmp_path, body=_stub(CLEAN, code=2)))
    assert verdict == ca.UNMEASURED, why
    assert "кодом 2" in why, why


def test_unparsable_output_is_unmeasured(tmp_path):
    verdict, why = _ask(_tree(tmp_path, body=_stub(None, raw="не-JSON")))
    assert verdict == ca.UNMEASURED, why
    assert "не разобран" in why, why


def test_a_report_without_the_declared_fields_is_unmeasured(tmp_path):
    verdict, why = _ask(_tree(tmp_path, body=_stub({"что-то": "иное"})))
    assert verdict == ca.UNMEASURED, why
    assert "объявленных полей" in why, why


def test_a_missing_prober_is_unmeasured(tmp_path):
    verdict, why = _ask(tmp_path)
    assert verdict == ca.UNMEASURED, why
    assert "нет в дереве" in why, why


def test_the_probe_takes_no_argument():
    verdict, why = ca.PROBES[PROBE_NAME]("spa_core/x.py", repo_root=str(ROOT))
    assert verdict == ca.UNMEASURED, why


# ── проба НЕ проходит подстрокой ────────────────────────────────────────────

def test_the_probe_does_not_pass_on_prose_that_merely_says_the_words(tmp_path):
    """Вывод, лишь НАЗЫВАЮЩИЙ слова зелёного вердикта, пробу не удовлетворяет.

    Это та же форма, что предмет самого класса: совпадение по тексту вместо
    наблюдения. Проба обязана спросить ПОЛЯ отчёта, а не поискать в выводе фразу.
    """
    prose = ("членов 0, НЕ ИЗМЕРЕНО 0, поверхность замкнута, вилка населения 0…0 — "
             "класс закрыт")
    verdict, why = _ask(_tree(tmp_path, body=_stub(None, raw=prose)))
    assert verdict == ca.UNMEASURED, why
    assert "не разобран" in why, why


# ── живая половина: о НАСТОЯЩЕМ дереве проба отвечает честно ────────────────

def test_on_the_live_tree_the_probe_names_the_measured_members():
    """На боевом дереве критерий НЕ ВЫПОЛНЕН, и это верно: население класса 4.

    Сцена не ждёт конкретного числа — число двигают починки, и прибитый к нему
    тест краснел бы от УСПЕХА. Ждётся форма ответа: `not_satisfied` с поимённым
    перечнем, пока в базе храповика есть хоть одна дверь.
    """
    base = json.loads((Path(__file__).resolve().parent /
                       "argv_substring_identity_baseline.json").read_text("utf-8"))
    verdict, why = _ask(ROOT)
    if not base["members"]:
        assert verdict == ca.SATISFIED, why
        return
    assert verdict == ca.NOT_SATISFIED, why
    for key in base["members"]:
        assert key in why, f"член базы {key} в ответе пробы не назван: {why}"


def test_the_live_answer_is_not_a_silent_unmeasured():
    """Проба обязана ОТВЕЧАТЬ о боевом дереве, а не уходить в «не измерено».

    Обратная половина предыдущей сцены: `unmeasured` там прошёл бы мимо глаз —
    карточка выглядела бы «ещё не готова», хотя измерение состоялось.
    """
    verdict, why = _ask(ROOT)
    assert verdict in (ca.SATISFIED, ca.NOT_SATISFIED), (
        f"на боевом дереве проба ушла в `unmeasured`: {why}")
