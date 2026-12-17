"""Сторож прибора «сверка за ОДИН ХОП» (ADR-1288).

Предмет — `scripts/role_one_hop_census.py`. Он мерит НАСЕЛЕНИЕ класса, названного
НЕ ИЗМЕРЕННЫМ в ADR-1287: закрытый перечень, чья сверка уехала за один хоп
(псевдоним либо параметр зова), получает у мерки ролей `no_comparison` и МОЛЧА
покидает поверхность класса, который тот же прибор и мерит.

У КАЖДОГО теста здесь положительный контроль: он воспроизводит либо настоящую
форму члена (`ADJUDICATED` после ADR-1287 — `sentences = ADJUDICATED if … else …`,
дальше `keys - set(sentences)`), либо дефект ПЕРВОЙ редакции этого прибора
(зов встроенного потребителя считался неразобранным хопом, и потолок вилки вышел
**1090** при 23 разобранных — число, отвечающее на вопрос «часто ли перечень
передают в `len()`»).

Ни одной двери к окружению тесты не открывают: ни часов, ни pid, ни git, ни сети,
ни подпроцессов — поэтому ни календарь, ни глубина клона, ни имя ветки хоста их
вердикта не меняют (`.claude/rules/deployment.md`, §§ про календарь, личность
процесса и git-окружение).
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
_TOOL = REPO / "scripts" / "role_one_hop_census.py"
_DOOR = REPO / "scripts" / "known_member_list_census.py"


def _load(path: pathlib.Path, label: str):
    spec = importlib.util.spec_from_file_location(label, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[label] = mod
    spec.loader.exec_module(mod)
    return mod


hop = _load(_TOOL, "role_hop_under_test")


@pytest.fixture(scope="module")
def door():
    """ЕДИНСТВЕННАЯ дверь разбора сверок — ввезённая, а не своя копия."""
    mod, why = hop.import_door()
    assert mod is not None, why
    return mod


def _scene(tmp_path: pathlib.Path, body: str, name: str = "m.py") -> pathlib.Path:
    (tmp_path / "scripts").mkdir(exist_ok=True)
    (tmp_path / "scripts" / name).write_text(body, encoding="utf-8")
    return tmp_path


def _one(door, tmp_path: pathlib.Path, body: str, const: str = "KNOWN"):
    findings, unmeasured, files = hop.measure(_scene(tmp_path, body), door,
                                              ("scripts",))
    assert not unmeasured, unmeasured
    assert files == 1, files
    got = [f for f in findings if f.name == const]
    assert len(got) == 1, [f.key for f in findings]
    return got[0]


# ───────────────── ПРЕДМЕТ: роль, восстановленная за ОДИН хоп ───────────────
def test_an_alias_hop_recovers_the_role(door, tmp_path):
    """Форма настоящего члена: `x = NAME if … else y`, сверяется `x`.

    Это дословно `ADJUDICATED` после ADR-1287, и роль обязана восстановиться
    `positive_control`: `keys - set(x)` требует перечень ВНУТРИ предмета.
    """
    f = _one(door, tmp_path,
             "KNOWN = {'a': 'x', 'b': 'y'}\n"
             "def door(keys, given=None):\n"
             "    sentences = KNOWN if given is None else given\n"
             "    return sorted(set(sentences) - keys), sorted(keys - set(sentences))\n")
    assert f.outcome == hop.ROLE_ONE_HOP, f.detail
    assert f.hop_kind == hop.ALIAS and f.hop_via == "sentences"
    assert f.hop_role == door.POSITIVE_CONTROL
    assert f.direct_role == door.NO_COMPARISON


def test_the_alias_hop_keeps_the_direction_of_the_comparison(door, tmp_path):
    """ОБРАТНАЯ половина соседа: та же форма, РОВНО одно отличие — направление.

    `computed - NAME` есть белый список, а не положительный контроль. Без этой
    половины сцена выше была бы зелена и у прибора, подставляющего
    `positive_control` всякому найденному хопу.
    """
    f = _one(door, tmp_path,
             "KNOWN = {'a': 'x', 'b': 'y'}\n"
             "def door(keys, given=None):\n"
             "    sentences = KNOWN if given is None else given\n"
             "    return sorted(keys - set(sentences))\n")
    assert f.outcome == hop.ROLE_ONE_HOP, f.detail
    assert f.hop_role == door.ALLOWLIST


def test_an_argument_hop_recovers_the_role(door, tmp_path):
    """Перечень уехал ПАРАМЕТРОМ в функцию того же модуля — сверяет она."""
    f = _one(door, tmp_path,
             "KNOWN = ('a', 'b', 'c')\n"
             "def _vocab(value, vocabulary):\n"
             "    if value not in vocabulary:\n"
             "        raise ValueError(value)\n"
             "def use(v):\n"
             "    return _vocab(v, KNOWN)\n")
    assert f.outcome == hop.ROLE_ONE_HOP, f.detail
    assert f.hop_kind == hop.ARGUMENT and f.hop_via == "vocabulary"
    assert f.hop_role == door.ALLOWLIST


def test_a_keyword_argument_hop_is_mapped_to_its_parameter(door, tmp_path):
    """Зов по ИМЕНИ параметра — тот же хоп; позиция тут ничего не решает."""
    f = _one(door, tmp_path,
             "KNOWN = ('a', 'b')\n"
             "def _vocab(value, vocabulary=()):\n"
             "    return value not in vocabulary\n"
             "def use(v):\n"
             "    return _vocab(v, vocabulary=KNOWN)\n")
    assert f.outcome == hop.ROLE_ONE_HOP, f.detail
    assert f.hop_via == "vocabulary"


# ───────────────── ОБРАТНАЯ ПОЛОВИНА: что предметом НЕ является ─────────────
def test_a_direct_comparison_is_not_the_subject(door, tmp_path):
    """Мерка ролей видит сверку сама ⇒ перечень поверхности НЕ покидал."""
    f = _one(door, tmp_path,
             "KNOWN = {'a': 'x', 'b': 'y'}\n"
             "def lost(found):\n"
             "    return sorted(set(KNOWN) - found)\n")
    assert f.outcome == hop.ROLE_DIRECT
    assert f.direct_role == door.POSITIVE_CONTROL
    assert f.hop_role == ""


def test_a_plain_constant_is_a_measured_zero(door, tmp_path):
    """Ни сверки, ни хопа ⇒ `no_hop`, и это ИЗМЕРЕННЫЙ ноль, а не находка."""
    f = _one(door, tmp_path,
             "KNOWN = ('a', 'b')\n"
             "def show():\n"
             "    return KNOWN[0]\n")
    assert f.outcome == hop.NO_HOP, f.detail
    assert "встроенн" not in f.detail


def test_a_builtin_consumer_is_not_an_unmeasured_hop(door, tmp_path):
    """Дефект ПЕРВОЙ редакции: `dict(NAME)` считался неразобранным хопом.

    Положительный контроль ровно на том замере, который форму и отверг: 713 из
    1067 «неизмеренных» были `dict`/`list`/`len`/`set`/`sorted`/`zip`/
    `frozenset`/`enumerate`/`tuple`, то есть потолок вилки отвечал на вопрос
    «часто ли перечень передают в `len()`».
    """
    f = _one(door, tmp_path,
             "KNOWN = ('a', 'b')\n"
             "def use():\n"
             "    return len(KNOWN) + len(tuple(KNOWN))\n")
    assert f.outcome == hop.NO_HOP, f.detail
    assert "встроенн" in f.detail


def test_a_foreign_callee_is_the_third_outcome(door, tmp_path):
    """ОБРАТНАЯ половина того же разделения: зов НЕ встроенного имени.

    Функции с таким именем в модуле нет ⇒ тела не видно ⇒ **НЕ ИЗМЕРЕНО** с
    названной причиной. Без этой половины проверка выше была бы зелена и на
    приборе, который объявляет встроенным ВСЁ подряд.
    """
    f = _one(door, tmp_path,
             "from helpers import judge\n"
             "KNOWN = ('a', 'b')\n"
             "def use():\n"
             "    return judge(KNOWN)\n")
    assert f.outcome == hop.HOP_UNMEASURED, f.detail
    assert "judge" in f.detail and "чуж" in f.detail


def test_a_builtin_shadowed_by_a_def_is_followed(door, tmp_path):
    """Имя, ПЕРЕКРЫТОЕ своей `def`, встроенным не считается — хоп разбирается."""
    f = _one(door, tmp_path,
             "KNOWN = ('a', 'b')\n"
             "def filter(value, vocabulary):\n"
             "    return value not in vocabulary\n"
             "def use(v):\n"
             "    return filter(v, KNOWN)\n")
    assert f.outcome == hop.ROLE_ONE_HOP, f.detail
    assert f.hop_role == door.ALLOWLIST


def test_an_attribute_call_is_the_third_outcome(door, tmp_path):
    """Зов НЕ ПО ИМЕНИ: получателя по дереву не назвать ⇒ третий исход."""
    f = _one(door, tmp_path,
             "import json\n"
             "KNOWN = ('a', 'b')\n"
             "def use(mod):\n"
             "    return mod.judge(KNOWN)\n")
    assert f.outcome == hop.HOP_UNMEASURED, f.detail
    assert "НЕ ПО ИМЕНИ" in f.detail


def test_a_container_is_not_provenance(door, tmp_path):
    """`{'k': NAME}` происхождением НЕ является — дословно урок `injected-clock`.

    Считать «правая часть СОДЕРЖИТ имя» происхождением значило бы оправдать
    ровно ту форму, против которой написана мера (авария 2026-08-04).
    """
    f = _one(door, tmp_path,
             "KNOWN = ('a', 'b')\n"
             "def _vocab(value, vocabulary):\n"
             "    return value not in vocabulary\n"
             "def use(v):\n"
             "    return _vocab(v, {'k': KNOWN})\n")
    assert f.outcome != hop.ROLE_ONE_HOP, f.detail


def test_the_alias_scope_is_the_enclosing_function(door, tmp_path):
    """Псевдоним судится в СВОЕЙ функции, а не по всему модулю.

    Иначе однобуквенный `x` у соседа отдавал бы перечню чужую сверку — то есть
    находка рождалась бы совпадением ИМЕНИ, а не дорогой значения.
    """
    f = _one(door, tmp_path,
             "KNOWN = ('a', 'b')\n"
             "def holder():\n"
             "    x = KNOWN\n"
             "    return x\n"
             "def neighbour(found):\n"
             "    x = {'q'}\n"
             "    return sorted(x - found)\n")
    assert f.outcome != hop.ROLE_ONE_HOP, f.detail


# ──────────────────────── ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ ────────────────────────────
def _entry(name="ADJUDICATED", path=hop.DOOR_REL, outcome=hop.ROLE_ONE_HOP,
           hop_role="positive_control"):
    return hop.Finding(path, name, 11, "no_comparison", outcome,
                       hop.ALIAS, "sentences", hop_role, "сцена")


def test_the_known_member_held_when_present():
    verdict, lines = control_of([_entry()])
    assert verdict == "held", lines
    assert any("ВНУТРИ предмета" in s for s in lines)


def control_of(findings):
    return hop.control_verdict(findings, {f.path for f in findings})


def test_a_lost_known_member_is_not_silence():
    """Член потерян ⇒ `lost`: число было бы ответом о невиденной поверхности."""
    verdict, lines = hop.control_verdict([], {hop.DOOR_REL})
    assert verdict == "lost", lines
    assert any("ПОТЕРЯН" in s for s in lines)


def test_a_known_member_with_the_wrong_role_is_lost():
    """«Нашёлся» и «нашёлся ТЕМ ЖЕ» — РАЗНЫЕ утверждения."""
    verdict, _ = control_of([_entry(hop_role="allowlist")])
    assert verdict == "lost"


def test_a_known_member_with_the_wrong_outcome_is_lost():
    verdict, _ = control_of([_entry(outcome=hop.NO_HOP)])
    assert verdict == "lost"


def test_the_control_is_not_applied_when_the_carrier_is_absent():
    """Третий исход контроля: носителя в охвате НЕТ.

    Одноразовая сцена вправе соседа не нести, и краснеть на ней значило бы
    краснеть на ВЕРНОМ состоянии (урок ADR-1073).
    """
    verdict, lines = hop.control_verdict([], set())
    assert verdict == "not_applied", lines
    assert any("НЕ ПРИМЕНЁН" in s for s in lines)
    assert not any("ПОТЕРЯН" in s for s in lines)


def test_the_three_control_verdicts_are_distinct():
    """held · lost · not_applied — три РАЗНЫХ ответа, а не два и синоним."""
    assert len({control_of([_entry()])[0],
                hop.control_verdict([], {hop.DOOR_REL})[0],
                hop.control_verdict([], set())[0]}) == 3


# ─────────────────────────── ОХВАТ — ВХОД, НЕ КОНСТАНТА ─────────────────────
def test_the_surface_is_an_input(door, tmp_path):
    """Названный охват читается, а не умолчание (ADR-1219)."""
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "m.py").write_text(
        "KNOWN = ('a', 'b')\n"
        "def _v(v, w):\n    return v not in w\n"
        "def use(v):\n    return _v(v, KNOWN)\n", encoding="utf-8")
    findings, unmeasured, files = hop.measure(tmp_path, door, ("other",))
    assert files == 1 and not unmeasured
    assert [f.outcome for f in findings] == [hop.ROLE_ONE_HOP]


def test_a_missing_directory_is_a_named_cause(door, tmp_path):
    _, unmeasured, files = hop.measure(tmp_path, door, ("nope",))
    assert files == 0
    assert any("каталога нет" in s for s in unmeasured), unmeasured


def test_a_root_without_python_is_a_third_outcome(door, tmp_path):
    """Корень БЕЗ `*.py` — НЕ ноль предмета (урок ADR-1219: 0 против 42 и 14)."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "readme.md").write_text("x", encoding="utf-8")
    findings, unmeasured, files = hop.measure(tmp_path, door, ("scripts",))
    assert findings == [] and files == 0
    assert any("ни одного `*.py`" in s for s in unmeasured), unmeasured


def test_an_unparseable_file_is_a_named_cause(door, tmp_path):
    _scene(tmp_path, "KNOWN = ('a', 'b'\n")
    _, unmeasured, _ = hop.measure(tmp_path, door, ("scripts",))
    assert any("SyntaxError" in s for s in unmeasured), unmeasured


# ───────────────────────── ВЕРДИКТ И КОД ВОЗВРАТА ───────────────────────────
def _render(findings, unmeasured=(), files=1, control=("held", [])):
    return hop.render(pathlib.Path("/t"), list(findings), list(unmeasured),
                      ("scripts",), files, True, control)


def test_a_named_subject_lifts_the_exit_code():
    _, code = _render([_entry()])
    assert code == 1


def test_an_empty_subject_is_a_measured_zero():
    text, code = _render([hop.Finding("a.py", "X", 2, "allowlist",
                                      hop.ROLE_DIRECT)])
    assert code == 0
    assert "предмета нет" in text


def test_a_lost_control_refuses_with_code_two():
    """Потерянный член — НЕ ИЗМЕРЕНО (код 2), а не находка и не чистота."""
    text, code = _render([_entry()], control=("lost", ["  🚨 потерян"]))
    assert code == 2
    assert "НЕ ИЗМЕРЕНО" in text


def test_the_fork_prints_both_bounds():
    text, _ = _render([_entry(),
                       hop.Finding("a.py", "Y", 2, "no_comparison",
                                   hop.HOP_UNMEASURED, detail="зов не по имени")])
    assert "ВИЛКА населения: 1 … 2" in text


def test_the_second_hop_is_declared_unmeasured():
    """Граница ОХВАТА объявлена вслух, а не выдана за замер пустоты."""
    text, _ = _render([_entry()])
    assert "ВТОРОЙ хоп" in text and "НЕ ИЗМЕРЕНО" in text


def test_the_default_surface_is_printed_not_guessed():
    text, _ = _render([_entry()])
    assert "УМОЛЧАНИЕ" in text
    named, _ = hop.render(pathlib.Path("/t"), [_entry()], [], ("scripts",), 1,
                          False, ("held", []))
    assert "НАЗВАН входом" in named


# ───────── ОБЕ ПОЛОВИНЫ ОТВЕЧАЮТ ОДНО (дословный предмет ADR-1287) ──────────
def test_the_machine_half_is_not_blinder_than_the_human_one(tmp_path, capsys):
    """Слепее всех оказалась ровно та половина, которую читает прибор.

    Поэтому `--json` обязан нести и предмет, и ОБЕ границы вилки, и вердикт
    контроля — иначе прибор-читатель получит «чисто» там, где человек видит
    находку.
    """
    scene = _scene(tmp_path,
                   "KNOWN = ('a', 'b')\n"
                   "def _v(v, w):\n    return v not in w\n"
                   "def use(v):\n    return _v(v, KNOWN)\n")
    code = hop.main(["--repo-root", str(scene), "--surface-root", "scripts",
                     "--json"])
    import json as _json
    payload = _json.loads(capsys.readouterr().out)
    assert code == 1
    assert [s["name"] for s in payload["subject"]] == ["KNOWN"]
    assert payload["population_floor"] == 1
    assert payload["population_ceiling"] == 1
    assert payload["control"] == "not_applied"
    assert payload["surface_is_default"] is False
    assert payload["second_hop"]


def test_the_human_half_names_the_same_subject(tmp_path, capsys):
    scene = _scene(tmp_path,
                   "KNOWN = ('a', 'b')\n"
                   "def _v(v, w):\n    return v not in w\n"
                   "def use(v):\n    return _v(v, KNOWN)\n")
    code = hop.main(["--repo-root", str(scene), "--surface-root", "scripts"])
    out = capsys.readouterr().out
    assert code == 1
    assert "scripts/m.py::KNOWN" in out


# ───────────── ДВЕРЬ ОДНА: своей копии обхода нет, меряется AST ─────────────
def test_the_comparison_door_is_imported_not_copied():
    """Своя копия обхода сверок = две половины судят о РАЗНЫХ наборах.

    Вопрос «та ли это дверь» разрешим только у исходника: встречается ли слово
    `comparison_sites` — нет, а вот «определяет ли прибор своё» — да.
    """
    tree = ast.parse(_TOOL.read_text(encoding="utf-8"))
    own = {n.name for n in ast.walk(tree)
           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert "comparison_sites" not in own
    assert "classify_role" not in own
    calls = {ast.unparse(n.func) for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "door.comparison_sites" in calls
    # ADR-1289: прямая роль спрашивается дверью БЕЗ хопа. Имя сменилось вместе
    # с предметом утверждения: `classify_role` соседа с 17.12 за хоп ХОДИТ, и
    # спроси её перепись — её предмет схлопнулся бы в ноль ПО ПОСТРОЕНИЮ, то
    # есть она мерила бы починку, а не класс. Проверка НЕ ослаблена: вопрос
    # «та ли это дверь» задаётся по-прежнему, и `in` на множестве ТОЧЕН —
    # `door.classify_role` ему уже не подойдёт (имя есть ПРЕФИКС переименования,
    # и подстрочная мерка зачла бы отнятое за живое).
    assert "door.classify_role_direct" in calls
    assert "door.classify_role" not in calls


def test_the_role_scale_is_the_neighbours_not_its_own(door):
    """Шкала предпочтения ролей берётся У СОСЕДА, а не повторяется здесь."""
    assert hop._vote_role(door, {door.POSITIVE_CONTROL, door.ALLOWLIST}) \
        == door.POSITIVE_CONTROL
    assert hop._vote_role(door, {door.UNRESOLVED_ROLE, door.ALLOWLIST}) \
        == door.UNRESOLVED_ROLE
    assert hop._vote_role(door, set()) is None


def test_a_missing_door_is_unmeasured_not_zero():
    """Нет двери ⇒ НЕ ИЗМЕРЕНО с причиной (код 2), а не «предмета нет»."""
    mod, why = hop.import_door("scripts/no_such_door_here.py")
    assert mod is None
    assert "отсутствует" in why


def test_a_door_without_the_parsers_is_unmeasured():
    """Дверь ЕСТЬ и ВВОЗИТСЯ, а нужных имён у неё нет — третий исход, не ноль.

    Подопытный — сам прибор: файл существует, импортируется без побочных
    действий и `comparison_sites` не определяет. «Файла нет» и «имён нет» —
    РАЗНЫЕ причины, и склеить их значило бы выдать одну за другую.
    """
    mod, why = hop.import_door("scripts/role_one_hop_census.py")
    assert mod is None
    assert "нет двери(ей)" in why and "отсутствует" not in why


# ───────────────────── ЖИВОЕ ДЕРЕВО: член класса на месте ───────────────────
def test_the_live_tree_still_carries_the_known_member(door):
    """Настоящие байты: `ADJUDICATED` обязан быть В ПРЕДМЕТЕ.

    Это НЕ выдуманная сцена: роль сменилась 16.12 вместе с ADR-1287, и если
    завтра сверка вернётся в тело читателя, член уйдёт — тогда перепись обязана
    сказать это вслух, а не напечатать на одно число меньше.
    """
    live = _load(REPO / "scripts/role_one_hop_census.py", "role_hop_live_tree")
    findings, unmeasured, files = live.measure(REPO, door, ("scripts",))
    assert files > 0, unmeasured
    subject = {f"{f.path}::{f.name}": f for f in findings
               if f.outcome == hop.ROLE_ONE_HOP}
    assert "scripts/known_member_list_census.py::ADJUDICATED" in subject, \
        f"известный член ПОТЕРЯН; предмет живого дерева: {sorted(subject)}"
    assert subject["scripts/known_member_list_census.py::ADJUDICATED"].hop_role \
        == door.POSITIVE_CONTROL


# ──────── ADR-1289: ДВЕРЬ ХОПА ОДНА, И ЕЁ ЗОВУТ ОБА ЧИТАТЕЛЯ ────────
def test_the_hop_door_is_a_named_function_both_readers_can_call(door):
    """`restore_role` — ЕДИНСТВЕННАЯ дверь, и мерка ролей зовёт именно её.

    До ADR-1289 разбор хопа жил внутри `classify_one_hop` и позвать его извне
    было нечем: мерка ролей завела бы СВОЮ копию, и две половины судили бы о
    РАЗНЫХ формах под одним словом — предмет ADR-1288 на новом месте.
    """
    assert callable(hop.restore_role)
    tree = ast.parse('KNOWN = ("a", "b")\n'
                     'def _missing(names, live):\n'
                     '    return sorted(set(names) - live)\n'
                     'def audit(live):\n'
                     '    return _missing(KNOWN, live)\n')
    got = hop.restore_role(door, tree, "KNOWN", {"KNOWN"})
    assert got.role == door.POSITIVE_CONTROL
    assert got.kind == hop.ARGUMENT and got.via == "names"


def test_the_hop_door_says_not_restored_without_inventing_a_role(door):
    """Обратная половина: хопа нет ⇒ `role is None`, а не выдуманная роль."""
    tree = ast.parse('KNOWN = ("a", "b")\ndef audit():\n    return len(KNOWN)\n')
    got = hop.restore_role(door, tree, "KNOWN", {"KNOWN"})
    assert got.role is None
    assert got.consumed and not got.unmeasured


def test_the_census_asks_the_direct_door_so_its_subject_is_not_its_own_fix():
    """Перепись обязана спрашивать ПРЯМУЮ роль, иначе мерит свою починку.

    Положительный контроль самой переписи (`ADJUDICATED` обязан быть В
    ПРЕДМЕТЕ) после ADR-1289 держится ровно на этом: спроси она хоп-мерку,
    предмет стал бы нулём, и перепись ОТКАЗАЛА бы кодом 2 на ВЕРНОМ коде.
    """
    tree = ast.parse(_TOOL.read_text(encoding="utf-8"))
    calls = {ast.unparse(n.func) for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "door.classify_role_direct" in calls


def test_the_door_import_requires_the_direct_role_measure(tmp_path):
    """Сосед БЕЗ `classify_role_direct` дверью НЕ считается (ADR-1289).

    Спроси `import_door` только прежние имена — и перепись позвала бы
    `door.classify_role_direct` у модуля, где её нет: `AttributeError` вместо
    названного «НЕ ИЗМЕРЕНО».
    """
    tool = tmp_path / "scripts" / "known_member_list_census.py"
    tool.parent.mkdir(parents=True)
    tool.write_text("MIN_ENTRIES = 2\n"
                    "NO_COMPARISON = 'no_comparison'\n"
                    "def comparison_sites(t, n, c):\n    return []\n"
                    "def classify_role(t, n, c):\n    return NO_COMPARISON\n"
                    "def _is_closed_string_collection(v):\n    return None\n",
                    encoding="utf-8")
    import importlib.util as _iu
    spec = _iu.spec_from_file_location("hop_probe_copy", _TOOL)
    copy = _iu.module_from_spec(spec)
    copy.__file__ = str(tmp_path / "scripts" / "role_one_hop_census.py")
    spec.loader.exec_module(copy)
    copy.__file__ = str(tmp_path / "scripts" / "role_one_hop_census.py")
    door, why = copy.import_door()
    assert door is None
    assert "classify_role_direct" in why
