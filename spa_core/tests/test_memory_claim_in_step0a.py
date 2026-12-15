"""ADR-1208: притязание ПАМЯТИ спрашивается шагом 0a, и вердикт ДОХОДИТ ДО СЕССИИ.

**Предмет.** `scripts/memory_named_module_census.py` (ADR-1131) отвечает на вопрос
«запись файловой памяти НАЗЫВАЕТ модуль Python — есть ли он на базе?». Со дня
рождения 24.11 его не звал НИКТО: храповик `test_unwired_scripts_ratchet` честно
числил его сиротой, а класс, который он мерит, — ЛОЖНОЕ УТВЕРЖДЕНИЕ О СОСТОЯНИИ
МИРА, прочитанное каждой сессией ДО первой строки работы, — не мерил никто.

Хозяин выбран по ПРЕДМЕТУ, а не по удобству: шаг 0a задаёт РОВНО тот же вопрос об
РОВНО той же ссылке, разнятся только НОСИТЕЛИ притязания (журнал объявлений против
каталога памяти). Замер, из которого прибор написан, был про сам шаг 0a: запись
называла `spa_core/monitoring/undelivered_work_census.py` — прибор класса
осиротевшей недоставленной работы, сам пролежавший недоставленным 58 дней.

**Что здесь проверяется и почему КАЖДАЯ сцена различающая.** Батарея написана под
мутационный прогон: у каждого несущего утверждения проводки есть сцена, в которой
снятие этого утверждения МЕНЯЕТ вердикт. Без различающей сцены мутация выживает по
построению (урок #1202 и #1217, где четыре из четырёх выживших были дырами сцен, а
не дефектами кода).

| несущее утверждение | сцена, которая его различает |
|---|---|
| `repo_root` передаётся прибору | корень сцены НЕ равен дереву файла прибора |
| `ref` передаётся прибору | база сцены НЕ равна умолчанию `origin/main` |
| каталог памяти — ВХОД, умолчание ПЕЧАТАЕТСЯ | две сцены: назван / не назван |
| дверь из НАШЕГО дерева сверяется ЗНАЧЕНИЕМ | двойник прибора в чужом каталоге ВПЕРЕДИ нашего в `sys.path` |
| четыре исхода различимы | четыре сцены + незнакомый исход (fail-CLOSED) |
| отказ прибора НЕ роняет шаг 0a | прибор бросает `BaseException` |
| раздел есть даже при РАННЕМ возврате | база сцены не разрешается в коммит |
| ИЗМЕРЕННЫЙ ноль ПЕЧАТАЕТСЯ | рендер на исходе `ok` |
| вердикт НЕ держит код возврата | одна и та же сцена с `ok` и с `findings` |
| вердикт доходит до ПРОМПТА | классификатор на четырёх исходах |
| отсутствие раздела гасит вердикт О ПАМЯТИ, а не ВЕСЬ шаг 0a | отчёт без раздела, но С находками работы |

Тесты герметичны: настоящий git только там, где предмет — ранний возврат; прибор
подменяется заглушкой, записывающей свои входы; сети нет.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name, rel):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def step0a():
    return _load("_t1208_step0a", "scripts/check_undelivered_work.py")


@pytest.fixture(scope="module")
def prefix_mod():
    return _load("_t1208_prefix", "scripts/lib/undelivered_prefix.py")


class FakeProber:
    """Заглушка прибора: ЗАПИСЫВАЕТ свои входы и отдаёт объявленный исход.

    Своего `__file__` у неё нет намеренно — она подаётся параметром `prober=`,
    минуя дверь ввоза, и вопрос «из какого дерева прибор» ей не задаётся
    (у него своя сцена ниже).
    """

    OUT_EXISTS = "exists"
    OUT_ABSENT = "absent"
    OUT_UNMEASURED = "unmeasured"

    def __init__(self, report=None, raise_with=None):
        self.calls = []
        self._report = report
        self._raise = raise_with

    def build_report(self, **kwargs):
        self.calls.append(dict(kwargs))
        if self._raise is not None:
            raise self._raise
        return self._report


def _clean_report(**over):
    doc = {
        "memory_dir": "/MEM",
        "clone_depth": "полный",
        "notes_total": 7,
        "notes_naming_a_module": 3,
        "modules_named": 5,
        "placeholders_skipped": 1,
        "declared_absent": 2,
        "findings": [],
        "outcome": "exists",
        "why": None,
    }
    doc.update(over)
    return doc


# ─────────────────────────── входы НАЗВАНЫ ────────────────────────────────────

def test_the_named_tree_reaches_the_prober(step0a):
    """`repo_root` передаётся — иначе прибор ответит о дереве СВОЕГО файла.

    Различающая сцена: корень НЕ равен ни cwd, ни каталогу прибора, поэтому
    мутация «не передавать repo_root» меняет записанный вход.
    """
    fake = FakeProber(_clean_report())
    step0a.memory_claims("/declared/tree", "origin/main", prober=fake)
    assert fake.calls[0]["repo_root"] == "/declared/tree"


def test_the_named_ref_reaches_the_prober(step0a):
    """`ref` передаётся — и сцена НАМЕРЕННО не `origin/main`.

    С базой `origin/main` мутация «не передавать ref» совпала бы с умолчанием
    прибора и выжила бы по построению (класс «сверка с самим собой»).
    """
    fake = FakeProber(_clean_report())
    step0a.memory_claims("/t", "refs/heads/rescue-x", prober=fake)
    assert fake.calls[0]["ref"] == "refs/heads/rescue-x"


def test_a_named_memory_dir_reaches_the_prober_and_the_choice_is_printed(step0a):
    fake = FakeProber(_clean_report(memory_dir="/named/mem"))
    rec = step0a.memory_claims("/t", "origin/main", memory_dir="/named/mem", prober=fake)
    assert fake.calls[0]["memory_dir"] == "/named/mem"
    assert rec["memory_dir_named"] is True
    assert "названа входом" in "\n".join(step0a.render_memory_claims(rec))


def test_an_unnamed_memory_dir_is_left_to_the_prober_and_is_declared_a_default(step0a):
    """Не назван ⇒ ключ прибору НЕ передаётся (у него своё умолчание), и это ПЕЧАТАЕТСЯ.

    Обратная половина предыдущей сцены: без неё мутация «всегда передавать свой
    путь» прошла бы незамеченной, подменив умолчание прибора чужим значением.
    """
    fake = FakeProber(_clean_report())
    rec = step0a.memory_claims("/t", "origin/main", prober=fake)
    assert "memory_dir" not in fake.calls[0]
    assert rec["memory_dir_named"] is False
    assert "УМОЛЧАНИЕ прибора" in "\n".join(step0a.render_memory_claims(rec))


# ──────────────────── дверь: прибор из НАШЕГО дерева ──────────────────────────

def test_the_live_prober_is_imported_from_the_running_files_own_tree(step0a):
    """Положительный контроль двери: в чистом прогоне ввозится НАШ прибор."""
    prober, why = step0a.memory_claim_prober()
    assert why is None, why
    assert Path(prober.__file__).resolve().parent == (ROOT / "scripts").resolve()


def test_a_twin_prober_ahead_in_sys_path_is_refused_by_value(step0a, tmp_path, monkeypatch):
    """ПОБАЙТОВЫЙ ДВОЙНИК в чужом каталоге ВПЕРЕДИ нашего — отказ с ДВУМЯ путями.

    Различающая сцена для проверки `prober_tree_mismatch`: двойник отвечает
    ТО ЖЕ САМОЕ, поэтому по ответу его не отличить — красной остаётся только
    сверка каталога ЗНАЧЕНИЕМ. Это дословно класс ADR-796 («дерево, из которого
    читаются байты»), только у читателя, а не у пушера.
    """
    alien = tmp_path / "alien_scripts"
    alien.mkdir()
    shutil.copy2(ROOT / "scripts" / "memory_named_module_census.py",
                 alien / "memory_named_module_census.py")
    own = str((ROOT / "scripts").resolve())
    monkeypatch.setattr(sys, "path", [str(alien), own] + list(sys.path))
    monkeypatch.delitem(sys.modules, "memory_named_module_census", raising=False)

    prober, why = step0a.memory_claim_prober()
    assert prober is None
    assert "ЧУЖОГО дерева" in why
    assert str(alien) in why and own in why


def test_a_prober_without_a_file_attribute_is_not_measured(step0a):
    """Третья ветка двери: у объекта нет `__file__` ⇒ из какого дерева — неизвестно."""
    class NoFile:
        pass
    why = step0a.prober_tree_mismatch(NoFile(), "/own")
    assert why and "__file__" in why


def test_our_own_directory_passes_the_door(step0a):
    """Обратная половина: каталог наш ⇒ причины НЕТ (иначе дверь заперла бы всех)."""
    import types
    mod = types.ModuleType("m")
    mod.__file__ = "/own/memory_named_module_census.py"
    assert step0a.prober_tree_mismatch(mod, "/own") is None


# ────────────────────────── четыре исхода ─────────────────────────────────────

def test_a_clean_tree_is_a_measured_zero_and_it_is_printed(step0a):
    rec = step0a.memory_claims("/t", "origin/main", prober=FakeProber(_clean_report()))
    assert rec["outcome"] == step0a.MEMORY_CLAIM_OK
    assert "ИЗМЕРЕННЫЙ ноль" in "\n".join(step0a.render_memory_claims(rec))


def test_findings_are_named_note_by_note(step0a):
    rec = step0a.memory_claims("/t", "origin/main", prober=FakeProber(_clean_report(
        outcome="absent",
        findings=[{"note": "orphaned-worktree-recovery.md",
                   "absent": ["spa_core/monitoring/undelivered_work_census.py"], "named": 3}])))
    assert rec["outcome"] == step0a.MEMORY_CLAIM_FINDINGS
    text = "\n".join(step0a.render_memory_claims(rec))
    assert "orphaned-worktree-recovery.md" in text
    assert "undelivered_work_census.py" in text


def test_the_probers_unmeasured_keeps_its_named_cause(step0a):
    rec = step0a.memory_claims("/t", "origin/main", prober=FakeProber(_clean_report(
        outcome="unmeasured", why="каталог памяти не прочитан: /nope — не каталог")))
    assert rec["outcome"] == step0a.MEMORY_CLAIM_UNMEASURED
    assert "не прочитан" in rec["why"]
    assert "НЕ ИЗМЕРЕНО" in "\n".join(step0a.render_memory_claims(rec))


def test_an_unknown_outcome_is_not_measured_and_names_itself(step0a):
    """fail-CLOSED: незнакомый исход НЕ сливается ни с «чисто», ни с находкой."""
    rec = step0a.memory_claims("/t", "origin/main",
                               prober=FakeProber(_clean_report(outcome="обнулено")))
    assert rec["outcome"] == step0a.MEMORY_CLAIM_UNMEASURED
    assert "обнулено" in rec["why"]


def test_a_raising_prober_does_not_bring_down_step_0a(step0a):
    """Шаг 0a читают КАЖДЫЙ цикл до выбора задачи — advisory-прибор не вправе его уронить."""
    rec = step0a.memory_claims("/t", "origin/main",
                               prober=FakeProber(raise_with=KeyboardInterrupt("стоп")))
    assert rec["outcome"] == step0a.MEMORY_CLAIM_UNMEASURED
    assert "KeyboardInterrupt" in rec["why"]


def test_a_non_dict_answer_is_not_measured(step0a):
    rec = step0a.memory_claims("/t", "origin/main", prober=FakeProber(["не", "объект"]))
    assert rec["outcome"] == step0a.MEMORY_CLAIM_UNMEASURED
    assert "не объект" in rec["why"]


def test_a_missing_prober_is_not_measured_with_a_named_cause(step0a, monkeypatch):
    monkeypatch.setattr(step0a, "memory_claim_prober",
                        lambda: (None, "прибора в дереве нет"))
    rec = step0a.memory_claims("/t", "origin/main")
    assert rec["outcome"] == step0a.MEMORY_CLAIM_UNMEASURED
    assert rec["why"] == "прибора в дереве нет"
    assert rec["prober"] is None


# ──────────────── раздел ЕСТЬ всегда · код возврата НЕ тронут ────────────────

@pytest.mark.skipif(shutil.which("git") is None,
                    reason="предмет сцены — РАННИЙ возврат по неразрешимой базе, "
                           "а он требует настоящего git (условный skipif)")
def test_the_section_survives_an_early_return_on_an_unresolvable_base(step0a, tmp_path):
    """Ранний возврат («база не разрешается») НЕ вправе унести раздел.

    Унеси он раздел — вердикт о памяти пропадал бы на каждом таком прогоне, не
    будучи названным ни одной причиной, а классификатор прочёл бы отсутствие
    раздела как версию шага 0a. Это и есть различающая сцена для того, что раздел
    заполняется ДО всех ранних возвратов.
    """
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["HOME"] = str(tmp_path)
    subprocess.run(["git", "init", "-b", "main", str(tmp_path)],
                   capture_output=True, check=True, env=env)
    fake = FakeProber(_clean_report())
    rep = step0a.build_report(entries=[], root=tmp_path, base_ref="refs/heads/nope",
                              self_session=None, memory_prober=fake)
    assert rep["exit_code"] == 2, "сцена обязана попасть в РАННИЙ возврат"
    assert step0a.MEMORY_CLAIM_KEY in rep
    assert rep[step0a.MEMORY_CLAIM_KEY]["outcome"] == step0a.MEMORY_CLAIM_OK
    assert fake.calls, "прибор обязан быть спрошен ДО раннего возврата"


@pytest.mark.skipif(shutil.which("git") is None,
                    reason="сцена сверяет код возврата на НАСТОЯЩЕМ дереве (условный skipif)")
def test_the_memory_verdict_does_not_move_the_exit_code(step0a, tmp_path):
    """Код возврата шага 0a — вердикт о РАБОТЕ, и находка о памяти его не двигает.

    Названный выбор (ADR-1208): шкала кода здесь уже перегружена — код 2 перебивает
    код 1, и 29.11 шаг вышел двойкой, НЕСЯ 17 находок (ADR-1142). Сцена сравнивает
    ДВА прогона одного дерева, у которых различается ТОЛЬКО исход памяти.
    """
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["HOME"] = str(tmp_path)
    subprocess.run(["git", "init", "-b", "main", str(tmp_path)],
                   capture_output=True, check=True, env=env)
    kw = dict(entries=[], root=tmp_path, base_ref="refs/heads/nope", self_session=None)
    clean = step0a.build_report(memory_prober=FakeProber(_clean_report()), **kw)
    dirty = step0a.build_report(memory_prober=FakeProber(_clean_report(
        outcome="absent", findings=[{"note": "n.md", "absent": ["scripts/x1.py"]}])), **kw)
    assert dirty[step0a.MEMORY_CLAIM_KEY]["outcome"] == step0a.MEMORY_CLAIM_FINDINGS
    assert dirty["exit_code"] == clean["exit_code"]
    assert dirty[step0a.MEMORY_CLAIM_KEY]["holds_exit_code"] is False


def test_a_missing_section_renders_as_not_measured(step0a):
    """Раздела нет ⇒ «НЕ ИЗМЕРЕНО», а не пустота: пустота читалась бы как «чисто»."""
    text = "\n".join(step0a.render_memory_claims(None))
    assert "НЕ ИЗМЕРЕНО" in text
    assert "НЕ «притязаний нет»" in text


# ───────────────────── вердикт доходит до ПРОМПТА ─────────────────────────────

def _work_doc(**over):
    # `pair_accounting` объявлен ЗДЕСЬ по ТОЙ ЖЕ причине, по которой этот файл требует
    # объявленного `memory_claims`, и это НЕ ослабление (инв. #16): отсутствие раздела
    # дверь `pair_accounting_part` читает как fail-CLOSED «пары НЕ СОЧТЕНЫ», то есть
    # отчёт без него описывает версию сторожа, а не чистоту. Сторож класса живёт
    # ОТДЕЛЬНО — `test_step_0a_pair_accounting.py::ReachesThePrompt`.
    from spa_core.tests import _step_0a_sandbox
    doc = {"findings": [], "orphan_registrations": [], "unmeasured": [],
           "sibling_clones": [],
           "pair_accounting": dict(_step_0a_sandbox.CLEAN_PAIR_ACCOUNTING)}
    doc.update(over)
    return doc


def test_the_prompt_names_memory_findings(prefix_mod):
    doc = _work_doc(memory_claims={
        "outcome": "findings",
        "findings": [{"note": "orphaned-worktree-recovery.md",
                      "absent": ["spa_core/monitoring/undelivered_work_census.py"]}]})
    got = prefix_mod.prefix(0, doc)
    assert "ПАМЯТЬ НАЗЫВАЕТ МОДУЛЬ" in got
    assert "orphaned-worktree-recovery.md" in got
    assert "undelivered_work_census.py" in got
    assert prefix_mod.MEMORY_PROBER_CMD in got


def test_a_measured_zero_keeps_the_prompt_empty(prefix_mod):
    """Зелёный замер в промпт НЕ идёт — иначе находка перестаёт быть сигналом.

    Обратная половина сцены выше. Без неё мутация «печатать всегда» выжила бы, а
    префикс стал бы шумом, который учат пролистывать.
    """
    assert prefix_mod.prefix(0, _work_doc(memory_claims={"outcome": "ok",
                                                         "findings": []})) == ""


def test_the_prompt_names_an_unmeasured_memory_verdict(prefix_mod):
    got = prefix_mod.prefix(0, _work_doc(memory_claims={
        "outcome": "unmeasured", "why": "каталог памяти не прочитан: /nope"}))
    assert "вердикт о ПАМЯТИ НЕ ИЗМЕРЕН" in got
    assert "/nope" in got


def test_an_unknown_memory_outcome_is_named_as_unknown_in_the_prompt(prefix_mod):
    got = prefix_mod.prefix(0, _work_doc(memory_claims={"outcome": "обнулено"}))
    assert "НЕ ИЗМЕРЕН" in got
    assert "обнулено" in got


def test_a_missing_memory_section_does_not_blind_the_whole_step(prefix_mod):
    """Несущая половина: отсутствие раздела гасит вердикт О ПАМЯТИ, а не ВЕСЬ шаг 0a.

    Внеси `memory_claims` в :data:`FINDING_SECTIONS` — и отчёт отстающего дерева
    (прод-дерево отстаёт от origin ПО ПОСТРОЕНИЮ) объявил бы «ШАГ 0a НЕ ИЗМЕРЕН»
    целиком, спрятав НАЗВАННУЮ потерянную работу за advisory-вердиктом о записке.
    Сцена различающая: в отчёте ОДНОВРЕМЕННО нет раздела памяти и ЕСТЬ находка
    работы, и обе половины вердикта обязаны уцелеть.
    """
    doc = _work_doc(findings=[{"session": "cycle-1", "path": "scripts/lost.py",
                               "state": "absent"}])
    got = prefix_mod.prefix(1, doc)
    assert "scripts/lost.py" in got, "вердикт о работе обязан уцелеть"
    assert "НЕДОСТАВЛЕННАЯ РАБОТА" in got
    assert "вердикт о ПАМЯТИ НЕ ИЗМЕРЕН" in got
    assert "ШАГ 0a НЕ ИЗМЕРЕН" not in got, (
        "отсутствие advisory-раздела не вправе гасить ВЕСЬ шаг 0a")


def test_the_memory_section_is_not_listed_as_a_finding_section(prefix_mod):
    """Замкнутый перечень разделов находок сверяется ЗНАЧЕНИЕМ, а не прозой."""
    assert prefix_mod.MEMORY_SECTION not in prefix_mod.FINDING_SECTIONS


# ───────────────────── проводка не вправе сгнить ──────────────────────────────

def test_the_wiring_asks_the_prober_by_its_real_contract(step0a):
    """Живое дерево: у прибора ЕСТЬ те входы и те имена исходов, которыми его зовут.

    Переименуй прибор свои `OUT_*` или `build_report` — и проводка молча ушла бы
    в ветку «НЕ ИЗМЕРЕНО», то есть перестала бы мерить, не покраснев ни одной
    проверкой. Поэтому контракт сверяется ЗНАЧЕНИЕМ у настоящего модуля.
    """
    import inspect
    prober, why = step0a.memory_claim_prober()
    assert why is None, why
    params = inspect.signature(prober.build_report).parameters
    assert {"memory_dir", "repo_root", "ref"} <= set(params)
    assert (prober.OUT_EXISTS, prober.OUT_ABSENT, prober.OUT_UNMEASURED) == (
        "exists", "absent", "unmeasured")


def test_the_json_report_of_the_live_tree_carries_the_section(step0a):
    """Ключ раздела в `--json` — то, что читает классификатор промпта.

    Сцена дешёвая и БЕЗ git: проверяется, что ключ объявлен именем, которое ждёт
    классификатор, а не похожим на него.
    """
    assert step0a.MEMORY_CLAIM_KEY == "memory_claims"
    rec = step0a.memory_claims("/t", "origin/main", prober=FakeProber(_clean_report()))
    json.dumps(rec, ensure_ascii=False)   # вердикт обязан быть сериализуем
    assert set(rec) >= {"outcome", "why", "prober", "repo_root", "ref",
                        "memory_dir", "memory_dir_named", "findings",
                        "holds_exit_code"}
