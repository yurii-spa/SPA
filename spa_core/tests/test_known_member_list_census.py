"""Сторож прибора полноты закрытого перечня известных членов (ADR-1114).

Предмет — `scripts/known_member_list_census.py`. Он отвечает на ДВА вопроса:
«какие закрытые перечни стоя́т положительным контролем и НЕ спрашивают, полны ли
они» (население) и «полон ли перечень, объявивший источник» (вердикт).

У КАЖДОГО теста здесь есть положительный контроль: каждый воспроизводит либо
настоящую находку ADR-1113 (перечень отстал на одного члена, а строка «все 3 из
3 внутри» оставалась правдой), либо дефект ПЕРВОЙ редакции прибора (признак
«объявил источник» читался у МОДУЛЯ, и сосед по файлу зачитывался как
спрашивающий о своей полноте).

Ни одной двери к окружению тесты не открывают: ни часов, ни pid, ни git, ни
сети, ни подпроцессов — поэтому ни календарь, ни глубина клона, ни имя ветки
хоста их вердикта не меняют (`.claude/rules/deployment.md`, §§ про календарь,
личность процесса и git-окружение).
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
_TOOL = REPO / "scripts" / "known_member_list_census.py"


def _load():
    spec = importlib.util.spec_from_file_location("kmlc_under_test", _TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["kmlc_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


kmlc = _load()


def _scene(tmp_path: pathlib.Path, body: str, name: str = "m.py") -> pathlib.Path:
    (tmp_path / "scripts").mkdir(exist_ok=True)
    (tmp_path / "scripts" / name).write_text(body, encoding="utf-8")
    return tmp_path


def _role(tmp_path: pathlib.Path, body: str, const: str = "KNOWN") -> str:
    entries, unparsed = kmlc.measure_surface(_scene(tmp_path, body), ("scripts",))
    assert not unparsed, unparsed
    got = [e for e in entries if e.name == const]
    assert len(got) == 1, [f"{e.path}::{e.name}" for e in entries]
    return got[0].role


# ─────────────────────── РОЛЬ: направление сверки, не имя ───────────────────
def test_members_required_inside_the_subject_is_a_positive_control(tmp_path):
    """`NAME - computed` — перечень обязан быть ВНУТРИ предмета. Это наш класс."""
    assert _role(tmp_path,
                 "KNOWN = {'a': 'ADR-001', 'b': 'ADR-002'}\n"
                 "def lost(found):\n"
                 "    return {k: v for k, v in KNOWN.items() if k not in found}\n"
                 ) == kmlc.POSITIVE_CONTROL


def test_set_difference_in_the_same_direction_is_a_positive_control(tmp_path):
    assert _role(tmp_path,
                 "KNOWN = {'a', 'b'}\n"
                 "def lost(found):\n"
                 "    return KNOWN - set(found)\n"
                 ) == kmlc.POSITIVE_CONTROL


def test_the_opposite_direction_is_an_allowlist_not_our_class(tmp_path):
    """`computed - NAME` — предмет обязан быть внутри перечня: белый список.

    Мерка, не различающая направления, объявила бы членами класса все храповики
    и белые списки дерева — ровно та подмена, против которой написан п. 1 метода
    карточки (дословный урок ADR-1074 и ADR-1096 про мерку по ИМЕНИ).
    """
    assert _role(tmp_path,
                 "KNOWN = {'a', 'b'}\n"
                 "def extra(found):\n"
                 "    return set(found) - KNOWN\n"
                 ) == kmlc.ALLOWLIST


def test_membership_test_over_computed_items_is_an_allowlist(tmp_path):
    assert _role(tmp_path,
                 "KNOWN = {'a': 1, 'b': 2}\n"
                 "def extra(found):\n"
                 "    return [x for x in found if x not in KNOWN]\n"
                 ) == kmlc.ALLOWLIST


def test_a_constant_nobody_compares_is_not_in_the_class(tmp_path):
    assert _role(tmp_path,
                 "KNOWN = {'a': 1, 'b': 2}\n"
                 "def show():\n"
                 "    return sorted(KNOWN)\n"
                 ) == kmlc.NO_COMPARISON


def test_comparison_against_another_literal_is_the_third_outcome(tmp_path):
    """Сверка с ДРУГИМ закрытым литералом роли не называет — это вилка.

    Ноль на неразобранной роли и был бы тем дефектом, против которого написан
    инвариант #17: «не измерено» стало бы неотличимо от «не член».
    """
    assert _role(tmp_path,
                 "KNOWN = {'a', 'b'}\n"
                 "OTHER = {'a', 'c'}\n"
                 "def lost():\n"
                 "    return KNOWN - OTHER\n"
                 ) == kmlc.UNRESOLVED_ROLE


def test_an_inline_literal_operand_is_also_the_third_outcome(tmp_path):
    """РАЗЛИЧАЮЩАЯ сцена: второй операнд — литерал ПРЯМО В ВЫРАЖЕНИИ, не имя.

    Мутация «литерал объявлен ВЫЧИСЛЕННЫМ» ВЫЖИЛА на первом прогоне не из-за
    кода: все сцены подавали второй операнд ИМЕНЕМ, а у `_computed` имя ловит
    ВТОРАЯ ветка (имя из того же модуля — не вычисленное), и снятие первой
    вердикта не меняло. Выжившую мутацию записывают, а не замазывают: сцена
    различителя добавлена, и без неё мера перестаёт отличать «сверка с другим
    литералом» от «сверка с вычисленным предметом».
    """
    assert _role(tmp_path,
                 "KNOWN = {'a', 'b'}\n"
                 "def lost():\n"
                 "    return KNOWN - {'a', 'c'}\n"
                 ) == kmlc.UNRESOLVED_ROLE


def test_one_entry_is_not_a_closed_list(tmp_path):
    entries, _ = kmlc.measure_surface(
        _scene(tmp_path, "KNOWN = {'a': 'ADR-001'}\n"
                         "def lost(found):\n"
                         "    return {k for k in KNOWN if k not in found}\n"),
        ("scripts",))
    assert [e.name for e in entries] == []


# ───────────── объявление источника — свойство ПЕРЕЧНЯ, не МОДУЛЯ ───────────
_TWO_LISTS = (
    "KNOWN = {'a': 'ADR-001', 'b': 'ADR-002'}\n"
    "OTHER = {'c': 'ADR-003', 'd': 'ADR-004'}\n"
    "KNOWN_MEMBERS_SOURCE = {'describes': 'KNOWN', "
    "'generator': {'all': ('x',)}, 'members': {'ADR-001': 'why'}}\n"
    "def lost(found):\n"
    "    a = {k: v for k, v in KNOWN.items() if k not in found}\n"
    "    b = {k: v for k, v in OTHER.items() if k not in found}\n"
    "    return a, b\n"
)


def test_the_declaration_credits_only_the_list_it_describes(tmp_path):
    """Дефект ПЕРВОЙ редакции прибора, найденный его же первым прогоном.

    Признак читался у ФАЙЛА, и сосед по модулю (`SANDBOX_MARKERS` переписи
    производных артефактов) оказался «спрашивающим о своей полноте», которым он
    не является. Ошибка шла в сторону «чисто» — то есть уменьшала население
    класса молча.
    """
    entries, unparsed = kmlc.measure_surface(_scene(tmp_path, _TWO_LISTS), ("scripts",))
    assert not unparsed, unparsed
    assert {e.name for e in entries if e.declares} == {"KNOWN"}
    assert {e.name for e in entries if not e.declares} == {"OTHER"}


def test_a_declaration_without_describes_credits_nobody(tmp_path):
    body = _TWO_LISTS.replace("'describes': 'KNOWN', ", "")
    entries, _ = kmlc.measure_surface(_scene(tmp_path, body), ("scripts",))
    assert {e.name for e in entries if e.declares} == set()


def test_the_adr_axis_separates_the_narrow_class_from_the_broad_form(tmp_path):
    """Класс карточки УЖЕ формы: член рождается ADR-ом (п. 2 метода).

    Перечень обязательных полей без единого ADR внешнего источника полноты не
    имеет ВОВСЕ — реестр решений о нём ответить не может, и числить его членом
    значило бы выдать форму за класс.
    """
    entries, _ = kmlc.measure_surface(
        _scene(tmp_path,
               "WITH_ADR = {'a': 'ADR-001', 'b': 'ADR-002'}\n"
               "NO_ADR = {'c': 'first', 'd': 'second'}\n"
               "def lost(found):\n"
               "    a = {k for k in WITH_ADR if k not in found}\n"
               "    b = {k for k in NO_ADR if k not in found}\n"
               "    return a, b\n"), ("scripts",))
    backed = {e.name: e.adr_backed for e in entries}
    assert backed == {"WITH_ADR": True, "NO_ADR": False}


# ───────────────────────── ВЕРДИКТ: полон / отстал / не измерено ────────────
def _live_declaration() -> tuple[dict, dict[str, str]]:
    rows, unreadable = kmlc.read_registry(REPO)
    assert not unreadable, unreadable
    decl, named, why = kmlc._declaration_of(REPO, "scripts/derived_artifact_census.py")
    assert decl is not None, why
    assert named, "перечень не называет ни одного ADR"
    return decl, rows


def test_the_live_declaration_is_complete_today():
    decl, rows = _live_declaration()
    verdict, detail = kmlc.verdict_for_declaration(
        decl, rows, set(decl["members"]))
    assert verdict == kmlc.COMPLETE, detail


def test_dropping_a_known_member_is_reported_as_lagging_by_name():
    """Положительный контроль, воспроизводящий НАСТОЯЩУЮ находку ADR-1113.

    На вершине `fbb0fa45a` реестр уже нёс строку ADR-1112, а `KNOWN_MEMBERS`
    нёс ТРИ члена — и перепись печатала «все 3 известных члена ВНУТРИ предмета».
    Прибор, не говорящий про такое состояние «ОТСТАЛ, ADR-1112», ОПРОВЕРГНУТ:
    он не находит отставания, которое там БЫЛО.
    """
    decl, rows = _live_declaration()
    short = dict(decl)
    short["members"] = {k: v for k, v in decl["members"].items() if k != "ADR-1112"}
    verdict, detail = kmlc.verdict_for_declaration(
        short, rows, set(short["members"]))
    assert verdict == kmlc.LAGGING, detail
    assert "ADR-1112" in detail


def test_an_unreadable_registry_is_the_third_outcome():
    """И ПРИЧИНА обязана быть о РЕЕСТРЕ, а не о генераторе.

    Мутация «пустой реестр читается как основание для вердикта» ВЫЖИЛА на первом
    прогоне: вердикт `НЕ ИЗМЕРЕНО` оставался тем же, его выдавала СЛЕДУЮЩАЯ
    проверка, и подменялась только ПРИЧИНА — «генератор слеп» вместо «реестр не
    прочитан». Вердикт без верной причины инвариант #17 не выполняет: лечить
    стали бы генератор, а сломан реестр.
    """
    decl, _ = _live_declaration()
    verdict, detail = kmlc.verdict_for_declaration(decl, {}, set(decl["members"]))
    assert verdict == kmlc.UNMEASURED
    assert "реестр" in detail, detail
    assert "генератор" not in detail, detail


def test_a_named_unreadable_registry_file_is_the_third_outcome():
    decl, rows = _live_declaration()
    verdict, detail = kmlc.verdict_for_declaration(
        decl, rows, set(decl["members"]), unreadable=("INDEX.md: нет файла",))
    assert verdict == kmlc.UNMEASURED
    assert "INDEX.md" in detail


def test_a_generator_producing_nothing_is_the_third_outcome():
    decl, rows = _live_declaration()
    blind = dict(decl)
    blind["generator"] = {"all": ("zavedomo-nesushchestvuyushchee-slovo",)}
    verdict, detail = kmlc.verdict_for_declaration(blind, rows, set(decl["members"]))
    assert verdict == kmlc.UNMEASURED
    # Обратная половина различения причин: реестр ПРОЧИТАН, слеп генератор.
    assert "генератор" in detail, detail


def test_a_generator_that_misses_a_declared_member_refutes_the_measure():
    """Генератор обязан производить КАЖДОГО объявленного члена.

    Иначе «приговорены все кандидаты» было бы правдой о пустом пересечении, то
    есть мерка отвечала бы о классе, которого не видела.
    """
    decl, rows = _live_declaration()
    narrow = dict(decl)
    # Генератор НЕ пустой: он производит часть кандидатов (у заголовков со
    # словами «не спрашива») и теряет объявленного члена ADR-1073 — то есть
    # ответил бы «полон» о классе, которого не видел.
    narrow["generator"] = {"all": ("доставк",), "any": ("не спрашива",)}
    verdict, detail = kmlc.verdict_for_declaration(narrow, rows, set(decl["members"]))
    assert verdict == kmlc.UNMEASURED
    assert "опровергнута" in detail


def test_a_declaration_that_drifted_from_its_own_list_is_the_third_outcome():
    """Объявление, отставшее от своего перечня, ответом о перечне не является."""
    decl, rows = _live_declaration()
    verdict, detail = kmlc.verdict_for_declaration(
        decl, rows, set(decl["members"]) | {"ADR-001"})
    assert verdict == kmlc.UNMEASURED
    assert "расходится" in detail


def test_a_verdict_without_a_reason_is_the_third_outcome():
    decl, rows = _live_declaration()
    silent = dict(decl)
    silent["non_members"] = dict(decl["non_members"])
    silent["non_members"][next(iter(silent["non_members"]))] = "  "
    verdict, detail = kmlc.verdict_for_declaration(silent, rows, set(decl["members"]))
    assert verdict == kmlc.UNMEASURED
    assert "без причины" in detail


# ───────────────── реестр живёт в ДВУХ файлах, и это несущее ────────────────
def test_the_registry_is_read_from_both_declared_files():
    """ADR-889 лежит в АРХИВНОЙ части реестра (ADR-1046, номера ≤ 900).

    Прочитать только `INDEX.md` значило бы потерять известного члена молча — то
    есть недосчитать класс, ничего об этом не сказав.
    """
    both, unreadable = kmlc.read_registry(REPO)
    assert not unreadable, unreadable
    only_index, _ = kmlc.read_registry(REPO, ("docs/decisions/INDEX.md",))
    assert "ADR-889" in both
    assert "ADR-889" not in only_index
    assert len(both) > len(only_index)


def test_a_missing_registry_file_is_named_not_silently_zero(tmp_path):
    rows, unreadable = kmlc.read_registry(tmp_path)
    assert rows == {}
    assert len(unreadable) == len(kmlc.REGISTRY_PATHS)
    assert all(u.strip() for u in unreadable)


# ─────────────────────────── коды возврата CLI ──────────────────────────────
def test_a_tree_without_a_subject_exits_zero(tmp_path, capsys):
    _scene(tmp_path, "KNOWN = {'a', 'b'}\n"
                     "def extra(found):\n"
                     "    return set(found) - KNOWN\n")
    entries, unparsed = kmlc.measure_surface(tmp_path, ("scripts",))
    _, code = kmlc.render_surface(tmp_path, entries, unparsed)
    assert code == 0


def test_a_tree_with_a_subject_exits_one(tmp_path):
    _scene(tmp_path, "KNOWN = {'a': 'ADR-001', 'b': 'ADR-002'}\n"
                     "def lost(found):\n"
                     "    return {k for k in KNOWN if k not in found}\n")
    entries, unparsed = kmlc.measure_surface(tmp_path, ("scripts",))
    text, code = kmlc.render_surface(tmp_path, entries, unparsed)
    assert code == 1
    assert "KNOWN" in text


def test_a_missing_named_tree_exits_two(capsys):
    assert kmlc.main(["--repo-root", "/nonexistent/spa/tree", "--surface"]) == 2


def test_the_default_tree_is_printed_not_guessed(capsys):
    kmlc.main(["--surface"])
    assert "дерево НЕ НАЗВАНО" in capsys.readouterr().out


def test_a_tree_with_no_declaration_cannot_produce_a_verdict(tmp_path):
    _scene(tmp_path, "KNOWN = {'a': 'ADR-001', 'b': 'ADR-002'}\n"
                     "def lost(found):\n"
                     "    return {k for k in KNOWN if k not in found}\n")
    entries, _ = kmlc.measure_surface(tmp_path, ("scripts",))
    text, code = kmlc.render_verdicts(tmp_path, entries)
    assert code == 2
    assert kmlc.UNMEASURED in text or "НЕ ИЗМЕРЕНО" in text


def test_an_unparsable_file_is_named_not_counted_as_clean(tmp_path):
    _scene(tmp_path, "KNOWN = {'a': 'ADR-001',\n")
    entries, unparsed = kmlc.measure_surface(tmp_path, ("scripts",))
    assert entries == []
    assert len(unparsed) == 1 and unparsed[0].strip()


# ───────────────── живое дерево: перечень СПРАШИВАЕТ о полноте ──────────────
def test_the_live_known_member_list_declares_its_completeness_source():
    entries, unparsed = kmlc.measure_surface(REPO)
    assert not unparsed, unparsed[:3]
    asking = {(e.path, e.name) for e in entries if e.declares}
    assert ("scripts/derived_artifact_census.py", "KNOWN_MEMBERS") in asking


def test_the_live_subject_is_a_fork_and_every_member_is_named():
    """Население — ЧИСЛО с вилкой, а не проза, и вилка названа поимённо."""
    entries, unparsed = kmlc.measure_surface(REPO)
    text, _ = kmlc.render_surface(REPO, entries, unparsed)
    assert "ВИЛКА населения предмета" in text
    unres = [e for e in entries if e.role == kmlc.UNRESOLVED_ROLE]
    for e in unres:
        assert f"{e.path}::{e.name}" in text


# ──────────────────────────── проба приёмки карточки ────────────────────────
def test_the_card_probe_is_registered_and_satisfied():
    from spa_core.monitoring import card_acceptance as ca
    name = "known_member_list_completeness_is_asked"
    assert name in ca.PROBES
    status, detail = ca.PROBES[name](None)
    assert status == ca.SATISFIED, detail


def test_the_card_probe_refuses_an_argument():
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca.PROBES["known_member_list_completeness_is_asked"]("x.md")
    assert status == ca.UNMEASURED
    assert detail.strip()


def test_the_card_probe_fails_when_the_instrument_is_absent(tmp_path):
    """Контроль пробы: порвано звено «прибор есть» ⇒ критерий НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca._probe_known_member_list_completeness_is_asked(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED
    assert "known_member_list_census.py" in detail


def _probe_scene(tmp_path: pathlib.Path, patch: tuple[str, str] | None = None,
                 census: str | None = None) -> str:
    """Одноразовое дерево для пробы: реестр и перепись НАСТОЯЩИЕ, прибор — под правкой."""
    (tmp_path / "scripts").mkdir(exist_ok=True)
    (tmp_path / "docs" / "decisions").mkdir(parents=True, exist_ok=True)
    for rel in kmlc.REGISTRY_PATHS:
        (tmp_path / rel).write_text((REPO / rel).read_text(encoding="utf-8"),
                                    encoding="utf-8")
    tool = _TOOL.read_text(encoding="utf-8")
    if patch is not None:
        old_s, new_s = patch
        assert tool.count(old_s) == 1, "якорь правки не уникален"
        tool = tool.replace(old_s, new_s)
    (tmp_path / "scripts" / "known_member_list_census.py").write_text(
        tool, encoding="utf-8")
    body = census if census is not None else (
        REPO / "scripts" / "derived_artifact_census.py").read_text(encoding="utf-8")
    (tmp_path / "scripts" / "derived_artifact_census.py").write_text(
        body, encoding="utf-8")
    return str(tmp_path)


def test_the_card_probe_refuses_an_instrument_blind_to_direction(tmp_path):
    """Контроль пробы: прибор, не различающий НАПРАВЛЕНИЕ сверки ⇒ НЕ ВЫПОЛНЕН.

    Мутация «проба: контроль обратного направления снят» ВЫЖИЛА на первом
    прогоне: на ИСПРАВНОМ приборе условие не срабатывает никогда, а сломанным
    прибором пробу не кормил ни один тест. Дыра МОЕГО покрытия, не кода.
    """
    from spa_core.monitoring import card_acceptance as ca
    # Якорь переставлен циклом #1261 вместе с рефакторингом `classify_role`:
    # обход сверок вынесен в ЕДИНСТВЕННУЮ дверь `comparison_sites`, и прежней
    # строки `if positive:` в приборе больше нет. Мутация та же ПО ДЕЙСТВИЮ —
    # вердикт перестаёт зависеть от НАПРАВЛЕНИЯ сверки и становится
    # `positive_control` при любой сверке, то есть белый список зачитывается
    # нашим классом. Проверка НЕ ослаблена: контроль по-прежнему кормит пробу
    # прибором, слепым к направлению, и требует НЕ ВЫПОЛНЕН.
    root = _probe_scene(tmp_path, patch=(
        "        if role in votes:",
        "        if votes:"))
    status, detail = ca._probe_known_member_list_completeness_is_asked(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "белый список" in detail or "направлени" in detail, detail


def test_the_card_probe_refuses_an_instrument_that_never_says_lagging(tmp_path):
    """Контроль пробы: прибор, не умеющий сказать ОТСТАЛ ⇒ НЕ ВЫПОЛНЕН.

    Та же дыра покрытия с другой стороны (мутация «проба: контроль ОТСТАВАНИЯ
    снят» выжила): на исправном приборе условие не срабатывает, и пробу надо
    кормить прибором, который отставание потерял.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _probe_scene(tmp_path, patch=(
        "    unjudged = [c for c in candidates if c not in members "
        "and c not in non_members]",
        "    unjudged = []"))
    status, detail = ca._probe_known_member_list_completeness_is_asked(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "ADR-1112" in detail, detail


def test_the_card_probe_fails_when_the_declaration_is_gone(tmp_path):
    """Контроль пробы: перепись БЕЗ объявления источника ⇒ НЕ ВЫПОЛНЕН.

    Это ровно состояние дерева ДО этого цикла, и проба обязана его отвергать —
    иначе критерий зелен ПО ПОСТРОЕНИЮ, как и сам перечень до ADR-1113.
    """
    from spa_core.monitoring import card_acceptance as ca
    (tmp_path / "scripts").mkdir()
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    for rel in kmlc.REGISTRY_PATHS:
        (tmp_path / rel).write_text((REPO / rel).read_text(encoding="utf-8"),
                                    encoding="utf-8")
    (tmp_path / "scripts" / "known_member_list_census.py").write_text(
        _TOOL.read_text(encoding="utf-8"), encoding="utf-8")
    census = (REPO / "scripts" / "derived_artifact_census.py").read_text(
        encoding="utf-8")
    head, _, _ = census.partition("KNOWN_MEMBERS_SOURCE = {")
    (tmp_path / "scripts" / "derived_artifact_census.py").write_text(
        head, encoding="utf-8")
    status, detail = ca._probe_known_member_list_completeness_is_asked(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED
    assert "НЕ СПРАШИВАЕТСЯ" in detail or "не объявила" in detail


# ═════════════════════════════════════════════════════════════════════════════
# ТРЕТЬЯ ПОЛОВИНА (`--sources`, ADR-1115): есть ли у перечня ФОРМЫ внешний
# источник полноты ВООБЩЕ. Заказ G1089 п. 2 запретил выдумывать мерку до того,
# как задан этот вопрос, и замер его подтвердил: признак «операнд приходит
# извне» НЕОБХОДИМ, но НЕ ДОСТАТОЧЕН — из 10 кандидатов ручной приговор
# подтвердил ДВА.
#
# Положительный контроль у каждого теста ниже — либо НАСТОЯЩИЙ сайт дерева
# (четыре замеренных руками, п. 4 метода карточки: прибор, не воспроизводящий
# ручной замер, ОПРОВЕРГНУТ), либо дефект ПЕРВОЙ редакции этой половины:
#   · порог MIN_ENTRIES не был общим с `measure_surface`, и 3 перечня из 157
#     выпали в «НЕ ИЗМЕРЕНО» — нашёл это собственный счётчик 154 ≠ 157;
#   · ведро звалось «источник ЕСТЬ» и зачло `sys.modules` источником полноты —
#     ошибка в сторону НАХОДКИ.
# ═════════════════════════════════════════════════════════════════════════════
def _sources(tmp_path: pathlib.Path, body: str):
    """Сцена → (вердикты провенанса, причины НЕ ИЗМЕРЕНО)."""
    root = _scene(tmp_path, body)
    entries, _ = kmlc.measure_surface(root)
    return kmlc.measure_sources(root, entries)


def test_an_operand_read_from_a_file_is_a_candidate_not_a_verdict(tmp_path):
    """Дверь наружу в привязке операнда ⇒ кандидат `external_read`."""
    v, unm = _sources(tmp_path, '''
import json, pathlib
REQUIRED = ("a", "b")
def check(p):
    stored = json.loads(pathlib.Path(p).read_text())
    return [k for k in REQUIRED if k not in stored]
''')
    assert unm == []
    assert [(x.name, x.provenance) for x in v] == [("REQUIRED", kmlc.EXTERNAL_READ)]
    assert kmlc.EXTERNAL_READ in kmlc.OPERAND_FROM_OUTSIDE


def test_a_door_inside_the_operand_itself_outranks_any_binding(tmp_path):
    """`NAME - set(json.load(f))`: дверь в САМОМ операнде сильнее имён."""
    v, _ = _sources(tmp_path, '''
import json
REQUIRED = ("a", "b")
def check(f):
    return REQUIRED - set(json.load(f))
''')
    assert [x.provenance for x in v] == [kmlc.EXTERNAL_READ]


def test_an_imported_operand_is_a_candidate(tmp_path):
    v, _ = _sources(tmp_path, '''
import other
REQUIRED = ("a", "b")
def check():
    return REQUIRED - other.LIVE
''')
    assert [x.provenance for x in v] == [kmlc.IMPORTED]


def test_a_parameter_operand_names_the_callers_contract_not_this_module(tmp_path):
    """Настоящая форма `architect_contract.validate_output(doc)`."""
    v, _ = _sources(tmp_path, '''
REQUIRED = ("a", "b")
def validate(doc):
    for s in REQUIRED:
        if s not in doc:
            raise ValueError(s)
''')
    assert [x.provenance for x in v] == [kmlc.PARAMETER]
    assert "КОНТРАКТ зовущего" in v[0].detail


def test_a_module_local_operand_is_not_an_external_source(tmp_path):
    """Настоящая форма `registry.validate_registry` — сверка со своим модулем."""
    v, _ = _sources(tmp_path, '''
META = {"x": {"module": 1}}
REQUIRED = {"module", "class"}
def check():
    out = []
    for k, meta in META.items():
        out.append(REQUIRED - set(meta.keys()))
    return out
''')
    assert [x.provenance for x in v] == [kmlc.MODULE_LOCAL]
    assert kmlc.MODULE_LOCAL not in kmlc.OPERAND_FROM_OUTSIDE


def test_a_string_operand_means_completeness_is_not_a_defined_question(tmp_path):
    """Настоящая форма `agent_quarantine.check_protected` — поиск ПОДСТРОКИ.

    У строки нет элементов: объявить такой перечень «неполным» значило бы родить
    находку, которой в мире нет. Поэтому ведро существует отдельно и НЕ является
    находкой (код возврата это проверяет ниже).
    """
    v, _ = _sources(tmp_path, '''
WORDS = ("kill", "risk")
def check(label, entry):
    hay = f"{label} {entry.get('role','')}".lower()
    for w in WORDS:
        if w in hay:
            raise ValueError(w)
''')
    assert [x.provenance for x in v] == [kmlc.HAYSTACK]
    assert kmlc.HAYSTACK in kmlc.NO_QUESTION
    assert kmlc.HAYSTACK not in kmlc.OPERAND_FROM_OUTSIDE


def test_two_different_bindings_are_the_third_outcome_not_a_chosen_side(tmp_path):
    """Разные привязки ⇒ `several`: выбрать сторону значило бы угадать.

    Выбрать «внешний» пригласило бы мерку туда, где её, возможно, не определить;
    выбрать «нет источника» — списать настоящий пробел. Ни одна ошибка не честнее.
    """
    v, _ = _sources(tmp_path, '''
import json, other
REQUIRED = ("a", "b")
def one(p):
    stored = json.loads(p.read_text())
    return [k for k in REQUIRED if k not in stored]
def two():
    return REQUIRED - other.LIVE
''')
    assert [x.provenance for x in v] == [kmlc.SEVERAL]
    assert v[0].sites == 2
    assert kmlc.EXTERNAL_READ in v[0].detail and kmlc.IMPORTED in v[0].detail


def test_an_unbound_operand_is_unresolved_not_silently_local(tmp_path):
    v, _ = _sources(tmp_path, '''
REQUIRED = ("a", "b")
def check():
    return REQUIRED - mystery
''')
    assert [x.provenance for x in v] == [kmlc.PROV_UNRESOLVED]


def test_every_form_member_gets_exactly_one_bucket(tmp_path):
    """Вёдра ИСЧЕРПЫВАЮТ форму: сумма по вёдрам равна числу перечней формы.

    Дефект первой редакции был ровно здесь: порог MIN_ENTRIES не совпадал с
    `measure_surface`, и трое выпадали в «НЕ ИЗМЕРЕНО» — счётчик показал 154
    против 157, и это нашла не вычитка, а сама строка итога.
    """
    root = _scene(tmp_path, '''
import json
AB = ("a", "b")
def check(p):
    stored = json.loads(p.read_text())
    return [k for k in AB if k not in stored]
''')
    entries, _ = kmlc.measure_surface(root)
    form = [e for e in entries
            if e.role == kmlc.POSITIVE_CONTROL and not e.declares]
    verdicts, unmeasured = kmlc.measure_sources(root, entries)
    assert len(verdicts) + len(unmeasured) == len(form) == 1
    assert sum(1 for v in verdicts if v.provenance in kmlc.PROVENANCES) == len(verdicts)


def test_a_short_literal_operand_is_judged_by_both_halves_alike(tmp_path):
    """Порог MIN_ENTRIES ОБЩИЙ у половин — положительный контроль на тот дефект.

    РАЗЛИЧАЮЩАЯ сцена, и первая редакция теста ею НЕ БЫЛА: мутация «порог у
    половин снова РАЗНЫЙ» на ней ВЫЖИЛА (замер #1261, M06). Сцена с операндом
    `json.loads(...)` вердикта не меняет — корень операнда не является закрытым
    литералом, поэтому шире `closed` или уже, роль воспроизводится одинаково.
    Различает только операнд, который САМ есть короткий закрытый литерал: при
    общем пороге `SHORT` (1 элемент) в `closed` НЕ входит ⇒ операнд считается
    ВЫЧИСЛЕННЫМ ⇒ роль `positive_control` воспроизводится; при разошедшемся
    пороге `SHORT` попадает в `closed`, операнд перестаёт быть вычисленным, и
    вторая половина докладывает НЕ ИЗМЕРЕНО о перечне, который первая числит
    предметом.
    """
    root = _scene(tmp_path, 'SHORT = ("q",)\nPAIR = ("a", "b")\n'
                            'def check():\n    return PAIR - SHORT\n')
    entries, _ = kmlc.measure_surface(root)
    form = [e for e in entries
            if e.role == kmlc.POSITIVE_CONTROL and not e.declares]
    assert [e.name for e in form] == ["PAIR"], [e.name for e in form]
    verdicts, unmeasured = kmlc.measure_sources(root, entries)
    assert unmeasured == [], unmeasured
    assert [(v.name, v.provenance) for v in verdicts] == [("PAIR", kmlc.MODULE_LOCAL)]


def test_the_role_and_the_provenance_read_the_same_comparisons(tmp_path):
    """ОДНА дверь к сверкам: роль `positive_control` ⟺ есть второй операнд.

    Своя копия обхода у второй половины означала бы, что половины судят о РАЗНЫХ
    наборах сверок, а счётчики при этом складываются — расхождение было бы молчаливым.
    """
    import ast as _ast
    body = '''
import json, other
A = ("a", "b")
B = ("c", "d")
C = ("e", "f")
def f(p, doc):
    stored = json.loads(p.read_text())
    x = [k for k in A if k not in stored]
    y = B - other.LIVE
    z = "e" in C
    return x, y, z
'''
    tree = _ast.parse(body)
    closed = {"A", "B", "C"}
    for name in sorted(closed):
        sites = kmlc.comparison_sites(tree, name, closed)
        role = kmlc.classify_role(tree, name, closed)
        positive = [op for vote, op in sites
                    if vote == kmlc.POSITIVE_CONTROL and op is not None]
        assert (role == kmlc.POSITIVE_CONTROL) == bool(positive), (name, role)


def test_the_four_hand_measured_sites_are_reproduced(tmp_path):
    """НАСТОЯЩАЯ история, а не выдуманная сцена (п. 4 метода карточки).

    Четыре сайта дерева прочитаны руками ДО написания классификатора, и прибор
    обязан воспроизвести все четыре. Не воспроизводит — ОПРОВЕРГНУТ: он отвечает
    не о том мире, в котором живёт.
    """
    hand = {
        "scripts/cartographer/brief.py::REQUIRED_DIFF_KEYS": kmlc.EXTERNAL_READ,
        "scripts/agent_quarantine.py::PROTECTED_WORDS": kmlc.HAYSTACK,
        "scripts/cartographer/architect_contract.py::REQUIRED_SECTIONS": kmlc.PARAMETER,
        "spa_core/adapters/registry.py::_REQUIRED_KEYS": kmlc.MODULE_LOCAL,
    }
    missing = [rel.split("::")[0] for rel in hand
               if not (REPO / rel.split("::")[0]).is_file()]
    if missing:
        pytest.fail("НЕ ИЗМЕРЕНО: сайтов ручного замера нет в дереве: "
                    f"{missing} — это предпосылка теста, а не вердикт о приборе")
    entries, _ = kmlc.measure_surface(REPO)
    got = {f"{v.path}::{v.name}": v.provenance
           for v in kmlc.measure_sources(REPO, entries)[0]}
    for key, want in hand.items():
        assert got.get(key) == want, (key, want, got.get(key))


def test_a_candidate_without_a_sentence_is_a_finding(monkeypatch, tmp_path):
    """Выросший кандидат БЕЗ приговора — находка, а не молчание.

    Это тот же механизм, который ADR-1113 нашёл сломанным у соседа: закрытый
    перечень, не спрашивающий о своей полноте, зелен ПО ПОСТРОЕНИЮ.
    """
    v = [kmlc.SourceVerdict("scripts/m.py", "NEW", 3, kmlc.EXTERNAL_READ, "д", 1)]
    monkeypatch.setattr(kmlc, "ADJUDICATED", {})
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 1
    assert "КАНДИДАТ БЕЗ ПРИГОВОРА" in text and "scripts/m.py::NEW" in text


def test_a_sentence_without_a_candidate_is_named_as_stale(monkeypatch, tmp_path):
    monkeypatch.setattr(kmlc, "ADJUDICATED",
                        {"scripts/gone.py::OLD": (kmlc.REJECTED, "причина")})
    text, code = kmlc.render_sources(tmp_path, [], [])
    assert code == 1
    assert "ПРИГОВОР УСТАРЕЛ" in text and "scripts/gone.py::OLD" in text


def test_a_rejected_candidate_is_not_a_finding(monkeypatch, tmp_path):
    """ОТКЛОНЁННЫЙ кандидат мерки НЕ требует — иначе прибор рождал бы находки.

    Обратная половина обязательна: подтверждённый источник, которого никто не
    спрашивает, находкой БЫТЬ ОБЯЗАН, иначе половина молчит всегда.
    """
    v = [kmlc.SourceVerdict("scripts/m.py", "X", 3, kmlc.EXTERNAL_READ, "д", 1)]
    monkeypatch.setattr(kmlc, "ADJUDICATED",
                        {"scripts/m.py::X": (kmlc.REJECTED, "стог, не контракт")})
    # Предмет этой сцены — ведро ПРИГОВОРОВ. Ось мерки (ADR-1116) объявляется пустой,
    # иначе боевые строки `MEASURES` на выдуманном дереве читались бы устаревшими и
    # красили сцену по чужой причине. Своя сцена у оси мерки ниже.
    monkeypatch.setattr(kmlc, "MEASURES", {})
    _, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 0

    monkeypatch.setattr(kmlc, "ADJUDICATED",
                        {"scripts/m.py::X": (kmlc.CONFIRMED, "писатель объявил контракт")})
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 1
    assert kmlc.CONFIRMED in text


def test_a_string_bucket_alone_exits_zero(monkeypatch, tmp_path):
    """Ведро «ВОПРОСА НЕТ» одно по себе кодом 1 не становится."""
    v = [kmlc.SourceVerdict("scripts/m.py", "W", 3, kmlc.HAYSTACK, "строка", 1)]
    monkeypatch.setattr(kmlc, "ADJUDICATED", {})
    monkeypatch.setattr(kmlc, "MEASURES", {})  # предмет сцены — ведро строк
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 0
    assert "ВОПРОСА О ПОЛНОТЕ НЕТ" in text


def _confirmed_scene(monkeypatch, measures):
    """Одна подтверждённая сверка и объявленная ось мерки — минимальная сцена ADR-1116."""
    v = [kmlc.SourceVerdict("scripts/m.py", "LIST", 3, kmlc.EXTERNAL_READ, "д", 1)]
    monkeypatch.setattr(kmlc, "ADJUDICATED",
                        {"scripts/m.py::LIST": (kmlc.CONFIRMED, "писатель объявил контракт")})
    monkeypatch.setattr(kmlc, "MEASURES", measures)
    return v


def test_a_confirmed_source_without_a_declared_measure_is_a_finding(monkeypatch, tmp_path):
    """Источник ЕСТЬ, а спросили его или нет — не сказано. Это находка, не молчание."""
    v = _confirmed_scene(monkeypatch, {})
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 1
    assert "ПОДТВЕРЖДЁННЫЙ БЕЗ ОБЪЯВЛЕНИЯ МЕРКИ" in text


def test_a_measure_declared_absent_is_the_named_debt(monkeypatch, tmp_path):
    v = _confirmed_scene(monkeypatch, {"scripts/m.py::LIST": (kmlc.MEASURE_ABSENT, "долг")})
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 1
    assert kmlc.MEASURE_ABSENT in text


def test_a_measure_that_names_the_list_exits_zero(monkeypatch, tmp_path):
    v = _confirmed_scene(monkeypatch, {"scripts/m.py::LIST": ("t.py", "причина")})
    (tmp_path / "t.py").write_text("from m import LIST\nassert LIST\n", encoding="utf-8")
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 0, text
    assert "мерка НАЗВАНА и найдена 1" in text


def test_an_address_that_only_mentions_the_list_in_prose_is_not_a_measure(monkeypatch,
                                                                          tmp_path):
    """Анти-подстрочный контроль: упоминание в докстринге зовом НЕ является.

    Ровно тот дефект, который цикл #1217 нашёл у собственной пробы — имя двери
    искалось подстрокой и находилось в тексте о ней, а не в коде.
    """
    v = _confirmed_scene(monkeypatch, {"scripts/m.py::LIST": ("t.py", "причина")})
    (tmp_path / "t.py").write_text('"""Про LIST тут написано, а зова нет."""\nx = 1\n',
                                   encoding="utf-8")
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 1
    assert "мерки не содержит" in text


def test_a_measure_address_that_cannot_be_parsed_is_not_a_pass(monkeypatch, tmp_path):
    v = _confirmed_scene(monkeypatch, {"scripts/m.py::LIST": ("missing.py", "причина")})
    text, code = kmlc.render_sources(tmp_path, v, [])
    assert code == 1
    assert "адрес не разобран" in text


def test_a_measure_declared_for_a_vanished_candidate_is_stale(monkeypatch, tmp_path):
    monkeypatch.setattr(kmlc, "ADJUDICATED", {})
    monkeypatch.setattr(kmlc, "MEASURES", {"scripts/gone.py::OLD": ("t.py", "причина")})
    text, code = kmlc.render_sources(tmp_path, [], [])
    assert code == 1
    assert "ОБЪЯВЛЕНИЕ МЕРКИ УСТАРЕЛО" in text


def test_an_unreadable_scene_is_the_third_outcome_not_zero(tmp_path):
    """Нечитаемый файл при пустом замере — НЕ ИЗМЕРЕНО (код 2), не «чисто»."""
    text, code = kmlc.render_sources(tmp_path, [], ["scripts/x.py: SyntaxError"])
    assert code == 2
    assert "НЕ ИЗМЕРЕНО" in text


def test_the_two_halves_agree_on_the_live_tree():
    """Вёдра ИСЧЕРПЫВАЮТ форму на ЖИВОМ дереве, и НЕ ИЗМЕРЕНО там пусто.

    Это тот самый счётчик, который нашёл дефект первой редакции: половины
    разошлись порогом `MIN_ENTRIES`, и строка итога показала **154 против 157**.
    Нужен он и как контроль ПОВЕРХНОСТИ: расширь `measure_sources` на белые
    списки — и они, не давая ни одного операнда роли `positive_control`, уедут
    в НЕ ИЗМЕРЕНО, то есть прибор начнёт докладывать «судить было нечем» о
    перечнях, которых его вопрос не касается вовсе (мутация M15 замера #1261
    ВЫЖИЛА ровно на отсутствии этой проверки — дыра МОЕГО покрытия, не кода).
    """
    entries, surface_unparsed = kmlc.measure_surface(REPO)
    form = [e for e in entries
            if e.role == kmlc.POSITIVE_CONTROL and not e.declares]
    verdicts, unmeasured = kmlc.measure_sources(REPO, entries)
    assert unmeasured == [], unmeasured
    assert len(verdicts) == len(form), (len(verdicts), len(form))
    assert all(v.provenance in kmlc.PROVENANCES for v in verdicts)
    # поверхность третьей половины — РОВНО форма, ни шире, ни уже
    assert {f"{v.path}::{v.name}" for v in verdicts} == \
        {f"{e.path}::{e.name}" for e in form}


def test_the_live_tree_has_every_candidate_sentenced():
    """На живом дереве приговорён КАЖДЫЙ кандидат, и приговоры не устарели."""
    entries, _ = kmlc.measure_surface(REPO)
    verdicts, _ = kmlc.measure_sources(REPO, entries)
    keys = {f"{v.path}::{v.name}" for v in verdicts
            if v.provenance in kmlc.OPERAND_FROM_OUTSIDE}
    assert keys - set(kmlc.ADJUDICATED) == set(), "кандидат без приговора"
    assert set(kmlc.ADJUDICATED) - keys == set(), "приговор без кандидата"
    assert all(kmlc.ADJUDICATED[k][1].strip() for k in kmlc.ADJUDICATED), \
        "приговор без причины приговором не является"


def test_the_sources_half_does_not_drag_the_other_two(tmp_path, capsys):
    """`--sources` отвечает на СВОЙ вопрос и печатает выбор дерева."""
    _scene(tmp_path, 'A = ("a", "b")\n')
    code = kmlc.main(["--sources", "--repo-root", str(tmp_path)])
    out = capsys.readouterr().out
    assert "ВНЕШНИЙ ИСТОЧНИК ПОЛНОТЫ" in out
    assert "ВЕРДИКТ по объявившим источник" not in out
    assert str(tmp_path) in out
    assert code in (0, 1, 2)


# ───── двери СВОЕГО семейства: кандидат НЕ из заголовка реестра (ADR-1280) ──
#
# Положительный контроль всей группы — НАСТОЯЩАЯ находка 15.12 (цикл #1452) на
# вершине `7697c2e07`: правило доставки называло 10 дверей семейства, генератор
# по слову заголовка производил 7, и про ADR-796 / ADR-897 / ADR-1220 вопрос о
# членстве не задавался ВООБЩЕ — а вердикт при этом был `ПОЛОН`.
_FAMILY_RULE = (
    "## ПЕРВАЯ ДВЕРЬ — раздел\n\n"
    "Первая стоит у доставки, и до `ADR-7001` её не охранял никто: текст.\n\n"
    "## ВТОРАЯ ДВЕРЬ — раздел\n\n"
    "Вторая стоит там же и до ADR-7002 не охранялась ничем: текст.\n")
#: Заголовок БЕЗ единого слова объявленного генератора — дословная форма
#: `ADR-1220` («Двойник заголовка в тетради…» не несёт ни «доставк», ни «двер»).
_BLIND_ROWS = {"ADR-7001": "Двойник заголовка в тетради: живой заказ был НЕОДНОЗНАЧЕН",
               "ADR-7002": "вторая дверь семейства"}


def _family_scene(tmp_path: pathlib.Path, text: str | None = _FAMILY_RULE
                  ) -> pathlib.Path:
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    if text is not None:
        rule.write_text(text, encoding="utf-8")
    return tmp_path


def test_a_family_door_is_found_by_the_rule_not_by_the_registry_title(tmp_path):
    """Ось читает ПРАВИЛО. Заголовок без слов генератора её не прячет."""
    root = _family_scene(tmp_path)
    assert not kmlc.generated_candidates(
        _BLIND_ROWS, {"all": ("доставк",), "any": ("двер",)}), \
        "предпосылка сцены: генератор по слову НЕ производит этих строк"
    sentenced, unjudged, why = kmlc.family_door_gap(
        root, _BLIND_ROWS, {"members": {"ADR-7002": "почему"}})
    assert not why, why
    assert unjudged == ["ADR-7001"], unjudged
    assert sentenced == ["ADR-7002"], sentenced


def test_a_fully_sentenced_family_leaves_no_remainder_and_sees_the_doors(tmp_path):
    """Обратная половина — и она ОБЯЗАНА что-то увидеть (иначе зелена даром)."""
    root = _family_scene(tmp_path)
    sentenced, unjudged, why = kmlc.family_door_gap(
        root, _BLIND_ROWS,
        {"members": {"ADR-7002": "почему"}, "non_members": {"ADR-7001": "почему"}})
    assert not why, why
    assert unjudged == []
    assert len(sentenced) == 2, sentenced


def test_a_missing_family_rule_is_the_third_outcome(tmp_path):
    doors, why = kmlc.family_doors(_family_scene(tmp_path, None))
    assert doors == []
    assert kmlc.FAMILY_RULE_PATH in why and why.strip()


def test_a_rule_without_a_door_sentence_is_fail_closed(tmp_path):
    """«Ни одной двери» не выдаётся за «ось чиста»."""
    root = _family_scene(tmp_path, "## РАЗДЕЛ\n\nпроза без самоназыва двери.\n")
    doors, why = kmlc.family_doors(root)
    assert doors == []
    assert "объявленной форме" in why
    _s, _u, gap_why = kmlc.family_door_gap(root, _BLIND_ROWS, {"members": {}})
    assert gap_why == why


def test_a_door_absent_from_the_registry_is_named_not_silently_sentenced(tmp_path):
    root = _family_scene(tmp_path)
    _s, _u, why = kmlc.family_door_gap(
        root, {"ADR-7002": "вторая"},
        {"members": {"ADR-7002": "x"}, "non_members": {"ADR-7001": "x"}})
    assert "ADR-7001" in why and "реестр" in why


def test_an_unreadable_registry_blinds_the_family_axis_too(tmp_path):
    """Причина ИМЕННО про пустой реестр, а не про дверь без строки.

    Слово «реестр» несут ОБЕ причины, и проверка по нему ТАВТОЛОГИЧНА: при
    снятом условии `not rows` ось уходит в ветку «двери нет в реестре» и
    assert по подстроке остаётся зелёным (замер мутации M4).
    """
    _s, _u, why = kmlc.family_door_gap(_family_scene(tmp_path), {}, {"members": {}})
    assert "ни одной строки" in why, why


def test_the_live_family_doors_are_all_adjudicated():
    """Живое дерево: вопрос ЗАДАН о каждой двери, и дверей не ноль."""
    rows, unreadable = kmlc.read_registry(REPO)
    assert not unreadable, unreadable
    decl, _named, why = kmlc._declaration_of(
        REPO, "scripts/derived_artifact_census.py")
    assert decl is not None, why
    sentenced, unjudged, gap_why = kmlc.family_door_gap(REPO, rows, decl)
    assert not gap_why, gap_why
    assert unjudged == [], unjudged
    assert len(sentenced) >= 10, sentenced


def test_the_three_doors_of_the_finding_are_sentenced_with_a_reason():
    """Положительный контроль находки 15.12: именно эти три не спрашивались."""
    decl, _named, why = kmlc._declaration_of(
        REPO, "scripts/derived_artifact_census.py")
    assert decl is not None, why
    judged = dict(decl.get("members") or {}) | dict(decl.get("non_members") or {})
    for num in ("ADR-796", "ADR-897", "ADR-1220"):
        assert num in judged, num
        assert judged[num].strip(), num


def test_the_verdict_text_answers_about_the_generator_not_the_registry():
    """`ПОЛОН` не вправе утверждать больше, чем мерил: ответ о ГЕНЕРАТОРЕ."""
    rows, _ = kmlc.read_registry(REPO)
    decl, _named, _why = kmlc._declaration_of(
        REPO, "scripts/derived_artifact_census.py")
    verdict, detail = kmlc.verdict_for_declaration(decl, rows, set(decl["members"]))
    assert verdict == kmlc.COMPLETE, detail
    assert "ОБЪЯВЛЕННОГО ГЕНЕРАТОРА" in detail, detail


def test_the_rendered_verdict_names_the_family_axis_in_both_directions(tmp_path):
    """Находка оси обязана ДОЕХАТЬ до читателя и до кода возврата."""
    rows, _ = kmlc.read_registry(REPO)
    assert rows
    text, code = kmlc.render_verdicts(REPO, kmlc.measure_surface(REPO)[0])
    assert "двери семейства приговорены все" in text
    assert code == 0, text[-400:]


def test_the_card_probe_of_the_family_axis_is_registered_and_satisfied():
    from spa_core.monitoring import card_acceptance as ca
    assert "family_doors_are_adjudicated" in ca.PROBES
    status, detail = ca.PROBES["family_doors_are_adjudicated"](None)
    assert status == ca.SATISFIED, detail


def test_the_card_probe_of_the_family_axis_refuses_an_argument():
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca.PROBES["family_doors_are_adjudicated"]("x.md")
    assert status == ca.UNMEASURED
    assert detail.strip()


def test_the_card_probe_refuses_an_instrument_without_the_family_axis(tmp_path):
    """Контроль пробы: прибор БЕЗ оси ⇒ критерий НЕ ВЫПОЛНЕН по имени двери."""
    from spa_core.monitoring import card_acceptance as ca
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "known_member_list_census.py").write_text(
        "FAMILY_RULE_PATH = '.claude/rules/deployment.md'\n", encoding="utf-8")
    status, detail = ca._probe_family_doors_are_adjudicated(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED
    assert "family_doors" in detail


def _verdict_scene(tmp_path: pathlib.Path, non_members: dict[str, str]
                   ) -> pathlib.Path:
    """Одноразовое дерево: реестр, правило семейства и полное объявление.

    `KNOWN` называет ДВЕ двери и обе объявлены членами, поэтому вердикт
    генератора ПОЛОН; третью (`ADR-7003`) правило называет дверью, а генератор
    не производит — её заголовок слова генератора не несёт. Это дословная
    форма находки 15.12.
    """
    (tmp_path / "scripts").mkdir(exist_ok=True)
    members = {"ADR-7001": "почему", "ADR-7002": "почему"}
    (tmp_path / "scripts" / "m.py").write_text(
        "KNOWN = " + repr(members) + "\n"
        + kmlc.DECLARATION_NAME + " = {'describes': 'KNOWN', "
        "'generator': {'any': ('семейств',)}, 'members': " + repr(members)
        + ", 'non_members': " + repr(non_members) + "}\n"
        "def lost(found):\n"
        "    return {k: v for k, v in KNOWN.items() if k not in found}\n",
        encoding="utf-8")
    reg = tmp_path / "docs" / "decisions"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / "INDEX.md").write_text(
        "| ADR-7001 | первая дверь семейства |\n"
        "| ADR-7002 | вторая дверь семейства |\n"
        "| ADR-7003 | Двойник заголовка в тетради |\n", encoding="utf-8")
    (reg / "INDEX-ARCHIVE.md").write_text("", encoding="utf-8")
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_text(_FAMILY_RULE
                    + "\n## ТРЕТЬЯ ДВЕРЬ — раздел\n\n"
                      "Третья стоит там же и до ADR-7003 её не охранял никто: текст.\n",
                    encoding="utf-8")
    return tmp_path


def test_the_rendered_verdict_turns_a_family_gap_into_exit_one(tmp_path):
    """Находка оси ДОЕЗЖАЕТ до читателя и до кода возврата (ADR-526)."""
    root = _verdict_scene(tmp_path, {})
    entries, unparsed = kmlc.measure_surface(root, ("scripts",))
    assert not unparsed, unparsed
    text, code = kmlc.render_verdicts(root, entries)
    assert code == 1, text
    assert "ADR-7003" in text, text
    assert kmlc.COMPLETE in text, "вердикт генератора обязан остаться ПОЛОН: " + text


def test_the_same_scene_with_a_full_sentence_exits_zero(tmp_path):
    """Обратная половина ТОЙ ЖЕ сцены — иначе код 1 мог быть чем угодно."""
    root = _verdict_scene(tmp_path, {"ADR-7003": "почему"})
    entries, unparsed = kmlc.measure_surface(root, ("scripts",))
    assert not unparsed, unparsed
    text, code = kmlc.render_verdicts(root, entries)
    assert code == 0, text
    assert "двери семейства приговорены все 3" in text, text


def test_the_card_probe_names_the_doors_nobody_asked_about(tmp_path):
    """Положительный контроль пробы — НАСТОЯЩЕЕ состояние `7697c2e07`.

    Объявление без приговоров трём дверям (байты того дня) ⇒ критерий НЕ
    ВЫПОЛНЕН, и три имени названы. Сцена строится копией ЖИВОГО прибора:
    предмет здесь — объявление, а не прибор.
    """
    from spa_core.monitoring import card_acceptance as ca
    import re as _re
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "known_member_list_census.py").write_text(
        _TOOL.read_text(encoding="utf-8"), encoding="utf-8")
    census = (REPO / "scripts" / "derived_artifact_census.py").read_text(
        encoding="utf-8")
    for num in ("ADR-796", "ADR-897", "ADR-1220"):
        census = _re.sub(r'\n        "' + num + r'": "(?:[^"]*"\n *")*[^"]*",',
                         "", census, count=1)
    (tmp_path / "scripts" / "derived_artifact_census.py").write_text(
        census, encoding="utf-8")
    for rel in ("docs/decisions/INDEX.md", "docs/decisions/INDEX-ARCHIVE.md",
                kmlc.FAMILY_RULE_PATH):
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text((REPO / rel).read_text(encoding="utf-8"), encoding="utf-8")
    status, detail = ca._probe_family_doors_are_adjudicated(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED, detail
    for num in ("ADR-796", "ADR-897", "ADR-1220"):
        assert num in detail, detail


def _family_probe_scene(tmp_path: pathlib.Path,
                        patch: tuple[str, str] | None = None) -> str:
    """Дерево для пробы оси семейства: реестр, перепись и ПРАВИЛО — настоящие."""
    root = _probe_scene(tmp_path, patch=patch)
    dst = pathlib.Path(root) / kmlc.FAMILY_RULE_PATH
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text((REPO / kmlc.FAMILY_RULE_PATH).read_text(encoding="utf-8"),
                   encoding="utf-8")
    return root


def test_the_family_probe_refuses_an_instrument_blind_to_a_missing_rule(tmp_path):
    """Контроль пробы: прибор, молчащий об отсутствии правила ⇒ НЕ ВЫПОЛНЕН.

    На ИСПРАВНОМ приборе эта ветка не срабатывает никогда, поэтому без такой
    сцены мутация «проба: контроль отсутствующего правила снят» ВЫЖИЛА БЫ —
    дыра покрытия, а не дефект кода (дословно урок #1261).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        '        return [], f"{rel}: {type(exc).__name__}: {exc}"',
        '        return [], ""'))
    status, detail = ca._probe_family_doors_are_adjudicated(None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "причин" in detail, detail


def test_the_family_probe_refuses_an_instrument_that_reads_a_mute_rule_as_clean(
        tmp_path):
    """Контроль пробы: «ни одной двери» выданное за «чисто» ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        "    if not doors:\n        return [], (f\"{rel}: ни одного самоназыва двери "
        "в объявленной форме \"",
        "    if False:\n        return [], (f\"{rel}: ни одного самоназыва двери "
        "в объявленной форме \""))
    status, detail = ca._probe_family_doors_are_adjudicated(None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "самоназыв" in detail or "ось чиста" in detail, detail


def test_the_family_probe_refuses_an_instrument_blind_to_the_registry_row(tmp_path):
    """Контроль пробы: дверь без строки реестра, молча зачтённая ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=("    if absent:", "    if False:"))
    status, detail = ca._probe_family_doors_are_adjudicated(None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "реестр" in detail, detail


def test_the_family_probe_refuses_an_instrument_that_reads_the_title(tmp_path):
    """Контроль пробы: ось, вернувшаяся к заголовку реестра ⇒ НЕ ВЫПОЛНЕН.

    Это и есть предмет ADR-1280: мерка по слову заголовка не видит `ADR-1220`.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        "    unjudged = [d for d in known if d not in judged]",
        "    unjudged = [d for d in known if d not in judged "
        "and 'доставк' in str(rows.get(d, '')).lower()]"))
    status, detail = ca._probe_family_doors_are_adjudicated(None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "ЗАГОЛОВОК" in detail or "заголовок" in detail, detail


def test_the_family_probe_refuses_an_instrument_that_sees_only_one_door(tmp_path):
    """Контроль пробы: ось, видящая ЧАСТЬ дверей ⇒ НЕ ВЫПОЛНЕН.

    Сцена РАЗЛИЧАЮЩАЯ: прибор отдаёт только ПЕРВУЮ приговорённую дверь, то
    есть сцену «приговорена одна из двух» проходит, а «обе приговорены» —
    нет. Без неё гейт обратной половины мутацией не убивается (мутация без
    различающей сцены ВЫЖИВАЕТ).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        "    sentenced = [d for d in known if d in judged]",
        "    sentenced = [d for d in known if d in judged][:1]"))
    status, detail = ca._probe_family_doors_are_adjudicated(None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "половина" in detail, detail


# ───── РАЗДЕЛ-ДВЕРЬ: о ком формула вообще задала вопрос (ADR-1281) ──────────
#
# Положительный контроль всей группы — НАСТОЯЩАЯ находка 15.12 (цикл #1453) на
# чистой вершине `cfc7b38f6`: правило доставки вело **16** разделов-дверей,
# формула самоназыва называла **10**, и о ШЕСТИ вопрос о членстве не задавался
# ВООБЩЕ — а соседняя ось (ADR-1280) при этом отвечала «двери семейства
# приговорены все 10», и это было ВЕРНО. Ответ о ФОРМУЛЕ подан как ответ о
# ПРАВИЛЕ: дословно дефект ADR-1113/1280 уровнем выше.
_SEC_ONE = "## ПЕРВАЯ СТЕНА — шестая дверь того же семейства"
_SEC_TWO = "## ВТОРАЯ СТЕНА — седьмая дверь того же семейства"
_SEC_PLAIN = "## ПРОСТО РАЗДЕЛ, НЕ ДВЕРЬ"
_SEC_ONE_BODY = "\n\nПервая стоит у доставки, и до `ADR-7001` её не охранял никто.\n\n"
#: Пересказ предшественниц — ровно так написано тело КАЖДОЙ настоящей двери
#: («Девять разделов выше: КАЛЕНДАРЬ · …»). Разделом-дверью он не делает.
_SEC_PLAIN_BODY = ("\n\nПять разделов выше, и пятая дверь того же семейства стоит "
                   "у доставки: пересказ, а не самоназыв.\n\n")


def _sections_scene(tmp_path: pathlib.Path, second_body: str) -> pathlib.Path:
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_text(_SEC_ONE + _SEC_ONE_BODY + _SEC_TWO + second_body
                    + _SEC_PLAIN + _SEC_PLAIN_BODY, encoding="utf-8")
    return tmp_path


def test_a_door_section_without_a_self_report_is_named_by_its_heading(tmp_path):
    """Находка 15.12: раздел-дверь, о котором формула не спросила ВООБЩЕ."""
    root = _sections_scene(tmp_path, "\n\nВторая стои́т там же, и это проза.\n\n")
    accounted, unaccounted, why = kmlc.family_door_sections(root)
    assert not why, why
    assert unaccounted == [_SEC_TWO], unaccounted
    assert [num for _h, num, _k in accounted] == ["ADR-7001"], accounted


def test_a_declared_absence_of_a_decision_without_a_reason_is_not_a_report(tmp_path):
    """«Решения нет» БЕЗ причины неотличимо от забытой формулы ⇒ не отчёт."""
    root = _sections_scene(tmp_path, "\n\nРешения у этой двери нет.\n\n")
    _acc, unaccounted, why = kmlc.family_door_sections(root)
    assert not why, why
    assert unaccounted == [_SEC_TWO], unaccounted


def test_a_declared_absence_with_a_reason_is_a_distinguishable_report(tmp_path):
    """Обратная половина — и она ОБЯЗАНА увидеть ОБА рода отчёта."""
    root = _sections_scene(
        tmp_path, "\n\nРешения у этой двери нет: раздел старше практики ADR.\n\n")
    accounted, unaccounted, why = kmlc.family_door_sections(root)
    assert not why, why
    assert unaccounted == []
    assert len(accounted) == 2, accounted
    kinds = {kind.split(":")[0].strip() for _h, _n, kind in accounted}
    assert kinds == {"формула", "решения нет"}, kinds


def test_a_recital_in_the_body_is_not_a_door_section(tmp_path):
    """Ось читает ЗАГОЛОВОК. По телу она считала бы ПЕРЕСКАЗ предшественниц.

    Замер 15.12: ось по телу даёт 14 разделов, и у одиннадцатой двери находит
    ещё и «девятая дверь» — номер у такой оси неоднозначен по построению.
    """
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_text(_SEC_PLAIN + _SEC_PLAIN_BODY, encoding="utf-8")
    accounted, unaccounted, why = kmlc.family_door_sections(tmp_path)
    assert accounted == [] and unaccounted == []
    assert "объявленной форме" in why, why


def test_a_missing_rule_is_the_third_outcome_for_the_section_axis(tmp_path):
    accounted, unaccounted, why = kmlc.family_door_sections(tmp_path)
    assert accounted == [] and unaccounted == []
    assert kmlc.FAMILY_RULE_PATH in why and why.strip()


def test_the_live_rule_has_every_door_section_accounted():
    """Живое дерево: остаток ПУСТ, а разделов не меньше шестнадцати."""
    accounted, unaccounted, why = kmlc.family_door_sections(REPO)
    assert not why, why
    assert unaccounted == [], unaccounted
    assert len(accounted) >= 16, len(accounted)


def test_the_six_doors_of_the_finding_now_report_their_decision():
    """Положительный контроль находки 15.12: именно эти шесть молчали."""
    accounted, _un, why = kmlc.family_door_sections(REPO)
    assert not why, why
    by_head = {head: (num, kind) for head, num, kind in accounted}
    for fragment, expected in (("Время в тестах", ""),
                               ("ЛИЧНОСТЬ ПРОЦЕССА", ""),
                               ("GIT-ОКРУЖЕНИЕ", "ADR-479"),
                               ("ОКНО МУТАЦИОННОГО ПРИБОРА", "ADR-772"),
                               ("ОКНО ДОСТАВКИ", "ADR-774"),
                               ("СОСЕД ПО ПРОЦЕССУ", "ADR-1075")):
        hits = [h for h in by_head if fragment in h]
        assert len(hits) == 1, (fragment, hits)
        num, kind = by_head[hits[0]]
        assert num == expected, (fragment, num, expected)
        if not expected:
            assert kind.startswith("решения нет:"), (fragment, kind)
            assert kind.split(":", 1)[1].strip(), (fragment, kind)


def test_the_rendered_verdict_turns_a_section_gap_into_exit_one(tmp_path):
    """Находка оси обязана ДОЕХАТЬ до читателя и до кода возврата (ADR-526)."""
    root = _verdict_scene(tmp_path, {"ADR-7003": "почему"})
    _sections_scene(root, "\n\nВторая стои́т там же, и это проза.\n\n")
    entries, _ = kmlc.measure_surface(root, ("scripts",))
    text, code = kmlc.render_verdicts(root, entries)
    assert "БЕЗ ОТЧЁТА" in text, text
    assert _SEC_TWO in text, text
    assert code == 1, (code, text)


def test_the_same_section_scene_with_a_full_report_exits_zero(tmp_path):
    """Обратная половина у вердикта: полный отчёт — код 0 и счёт родов."""
    root = _verdict_scene(tmp_path, {"ADR-7003": "почему"})
    _sections_scene(root, "\n\nРешения у этой двери нет: раздел старше ADR.\n\n")
    entries, _ = kmlc.measure_surface(root, ("scripts",))
    text, code = kmlc.render_verdicts(root, entries)
    assert "разделы-двери отчитались все 2" in text, text
    assert "«решения нет» с причиной 1" in text, text
    assert code == 0, (code, text)


def test_the_section_card_probe_is_registered_and_satisfied():
    from spa_core.monitoring import card_acceptance as ca
    assert "family_door_sections_are_accounted" in ca.PROBES
    status, detail = ca.PROBES["family_door_sections_are_accounted"](None)
    assert status == ca.SATISFIED, detail
    assert "разделов-дверей" in detail, detail


def test_the_section_card_probe_refuses_an_argument():
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca.PROBES["family_door_sections_are_accounted"]("x.md")
    assert status == ca.UNMEASURED, detail
    assert "аргумент" in detail, detail


def test_the_section_probe_refuses_an_instrument_without_the_section_door(tmp_path):
    """Контроль пробы: прибора БЕЗ двери разбора разделов ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        "def family_door_sections(", "def family_door_sections_renamed("))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "family_door_sections" in detail, detail


def test_the_section_probe_refuses_an_instrument_that_never_names_a_gap(tmp_path):
    """Контроль пробы: ось, молчащая о неотчитавшемся разделе ⇒ НЕ ВЫПОЛНЕН.

    Это и есть предмет ADR-1281: прибор, считающий ФОРМУЛУ, остаток не
    называет вовсе, и его вердикт зелен по построению.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        "        unaccounted.append(head)",
        "        accounted.append((head, '', 'молча зачтён'))"))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "поимённо" in detail, detail


def test_the_section_probe_refuses_an_instrument_that_takes_a_bare_absence(tmp_path):
    """Контроль пробы: «решения нет» БЕЗ причины, зачтённое отчётом ⇒ отказ."""
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        'r"решения у этой двери нет\\s*:\\s*(\\S[^\\n]*)"',
        'r"решения у этой двери нет()"'))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "без причины" in detail, detail


def test_the_section_probe_refuses_an_instrument_blind_to_a_missing_rule(tmp_path):
    """Контроль пробы: молчание об отсутствующем правиле ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        '        return "", f"{rel}: {type(exc).__name__}: {exc}"',
        '        return "", ""'))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "причин" in detail, detail


def test_the_section_probe_refuses_an_instrument_reading_a_body_recital(tmp_path):
    """Контроль пробы: ось по ТЕЛУ зачтёт пересказ за дверь ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        "                or _SECTION_ORDINAL_RE.search(_leading_quote(body))):",
        "                or _SECTION_ORDINAL_RE.search(body)):"))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "ПЕРЕСКАЗ" in detail or "пересказ" in detail, detail


def test_an_undecodable_rule_is_the_third_outcome_for_the_section_axis(tmp_path):
    """Нечитаемые байты правила — причина, а не «ноль разделов»."""
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_bytes(b"## \xff\xfe " + "шестая дверь того же семейства\n".encode("utf-8"))
    accounted, unaccounted, why = kmlc.family_door_sections(tmp_path)
    assert accounted == [] and unaccounted == []
    assert "не декодируется" in why, why


def test_the_rendered_verdict_turns_a_blind_section_axis_into_exit_two(tmp_path):
    """Третий исход оси разделов ДОЕЗЖАЕТ до читателя и до кода возврата."""
    root = _verdict_scene(tmp_path, {"ADR-7003": "почему"})
    (root / kmlc.FAMILY_RULE_PATH).write_bytes(
        b"## \xff\xfe " + "шестая дверь того же семейства\n".encode("utf-8"))
    entries, _ = kmlc.measure_surface(root, ("scripts",))
    text, code = kmlc.render_verdicts(root, entries)
    assert "разделы-двери" in text and "не декодируется" in text, text
    assert code == 2, (code, text)


def test_the_section_probe_refuses_an_instrument_that_sees_only_one_section(tmp_path):
    """Контроль пробы: ось, видящая ЧАСТЬ разделов ⇒ НЕ ВЫПОЛНЕН.

    Сцена РАЗЛИЧАЮЩАЯ: прибор роняет разделы только когда их больше двух, то
    есть сцены пробы проходит, а живое правило (16) — нет. Без неё мутация
    «гейт живого счёта снят» ВЫЖИЛА БЫ (мутация без различающей сцены не
    убивается).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        "    if not accounted and not unaccounted:",
        "    if len(accounted) > 2:\n        accounted = accounted[:2]\n"
        "    if not accounted and not unaccounted:"))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "ДВАДЦАТИ" in detail, detail


def test_the_section_probe_refuses_an_instrument_that_blurs_the_two_kinds(tmp_path):
    """Контроль пробы: роды отчёта, слитые в один ⇒ НЕ ВЫПОЛНЕН.

    «Номер назван формулой» и «решения нет с причиной» — РАЗНЫЕ утверждения;
    слей их, и читатель не отличит дверь с решением от двери без него.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        '            accounted.append((head, "", "решения нет: "',
        '            accounted.append((head, "", "формула" or "решения нет: "'))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "роды отчёта" in detail, detail


def test_a_rule_naming_a_door_outside_any_numbered_section_blinds_only_this_axis(
        tmp_path):
    """РАЗЛИЧАЮЩАЯ сцена третьего исхода: соседняя ось при этом ВИДИТ дверь.

    Без неё мутация «третий исход оси разделов не красит код возврата» ВЫЖИЛА
    БЫ: на нечитаемом правиле слепнет и соседняя ось (ADR-1280), и код 2
    приходит ОТ НЕЁ — то есть сцена мерила бы чужой гейт (замер мутации M9).
    """
    root = _verdict_scene(tmp_path, {"ADR-7003": "почему"})
    (root / kmlc.FAMILY_RULE_PATH).write_text(
        "## РАЗДЕЛ БЕЗ ЧИСЛИТЕЛЬНОГО\n\n"
        "Текст, и до `ADR-7001` её не охранял никто.\n", encoding="utf-8")
    rows, _ = kmlc.read_registry(root)
    doors, why_doors = kmlc.family_doors(root)
    assert doors == ["ADR-7001"] and not why_doors, (doors, why_doors)
    entries, _ = kmlc.measure_surface(root, ("scripts",))
    text, code = kmlc.render_verdicts(root, entries)
    assert "двери семейства приговорены все" in text, text
    assert "разделы-двери" in text and "ось слепа" in text, text
    assert code == 2, (code, text)


def test_the_section_probe_refuses_an_instrument_that_drops_one_kind(tmp_path):
    """Контроль пробы: обратная половина, потерявшая ОДИН род ⇒ НЕ ВЫПОЛНЕН.

    Сцена РАЗЛИЧАЮЩАЯ: прибор роняет род «решения нет», поэтому сцена с ОДНОЙ
    формулой проходит, а обратная половина даёт ОДИН раздел вместо двух. Без
    неё мутация «обратная половина не считает разделы» ВЫЖИЛА БЫ — отказ
    приходил от ДРУГОГО гейта (замер мутации M15).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path, patch=(
        '            accounted.append((head, "", "решения нет: "\n'
        '                              + no_decision.group(1).strip()))\n'
        "            continue",
        "            continue"))
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "половина" in detail, detail


def test_the_section_probe_refuses_an_instrument_green_on_a_live_remainder(tmp_path):
    """Контроль пробы: остаток в ЖИВОМ правиле обязан держать вердикт.

    Сцена кладёт в копию настоящего правила ещё один раздел-дверь БЕЗ отчёта.
    Без неё мутация «живой остаток не гейтится» ВЫЖИЛА БЫ: на исправленном
    правиле остаток ПУСТ, и снятый гейт ничего не меняет (замер мутации M20).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _family_probe_scene(tmp_path)
    rule = pathlib.Path(root) / kmlc.FAMILY_RULE_PATH
    rule.write_text(rule.read_text(encoding="utf-8")
                    + "\n## НОВАЯ СТЕНА — семнадцатая дверь того же семейства\n\n"
                      "Проза без самоназыва и без объявления.\n",
                    encoding="utf-8")
    status, detail = ca._probe_family_door_sections_are_accounted(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "НОВАЯ СТЕНА" in detail, detail


def test_an_ordinal_in_the_leading_quote_declares_a_door_section(tmp_path):
    """Второе объявленное место — блок-цитата СРАЗУ ПОД заголовком.

    Заголовки правила при этом НЕ ТРОНУТЫ ни байтом: страж перезаписи
    переименование заголовка от снятия раздела отличить не может и отказал
    ВЕРНО (замер 15.12: пуш с четырьмя переименованными заголовками — код 4).
    """
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_text(
        "## ЗАГОЛОВОК БЕЗ ЧИСЛИТЕЛЬНОГО\n\n"
        "> **ПЕРВАЯ дверь того же семейства.**\n\n"
        "Текст, и до `ADR-7001` её не охранял никто.\n", encoding="utf-8")
    accounted, unaccounted, why = kmlc.family_door_sections(tmp_path)
    assert not why, why
    assert unaccounted == []
    assert [num for _h, num, _k in accounted] == ["ADR-7001"], accounted


def test_an_ordinal_below_the_leading_quote_does_not_declare_a_door(tmp_path):
    """Проза объявлением НЕ является, даже стоя сразу за цитатой.

    Иначе ось вернулась бы к чтению ВСЕГО тела — то есть к счёту ПЕРЕСКАЗА
    предшественниц, ради которого она и отделена от прозы.
    """
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    # Проза ВПРИТЫК к цитате, без пустой строки: пустая строка оборвала бы
    # сбор и у СЛОМАННОГО прибора тоже, то есть сцена не различала бы ничего
    # (замер мутации M22 — «убита НЕ ТЕМ»).
    rule.write_text(
        "## ЗАГОЛОВОК БЕЗ ЧИСЛИТЕЛЬНОГО\n\n"
        "> **Замечание, числительного не несущее.**\n"
        "Пять разделов выше, и пятая дверь того же семейства стои́т у доставки.\n",
        encoding="utf-8")
    accounted, unaccounted, why = kmlc.family_door_sections(tmp_path)
    assert accounted == [] and unaccounted == []
    assert "объявленной форме" in why, why


# ─── ЧЕТВЁРТАЯ ось: дверь живёт в КОДЕ, а не в правиле (ADR-1285) ───────────
# Находка 15.12 на вершине `2a94ff3fe`: три оси выше берут ЗНАМЕНАТЕЛЬ у
# ПРАВИЛА, и у всех трёх один предел — дверь доставки живёт в КОДЕ, а правило
# может не знать о ней ВОВСЕ. Гейтов, достижимых от `main()`, — 14, правилом НЕ
# НАЗВАНЫ 3, и ещё у одной раздел ЕСТЬ, а объявления НЕТ, при зелёном
# «разделы-двери отчитались все 16» у соседней оси. Счёт разделов на этот
# вопрос не отвечает по построению: «разделов 16» и «дверей 14» суть
# утверждения о РАЗНЫХ населениях, и оба были ВЕРНЫ.
_DOORS_CLI = "push_to_github.py"
#: Игрушечный CLI: дверь опознаётся ДОСТИЖИМОСТЬЮ от `main()`, поэтому обе
#: обязаны быть позваны — иначе перечислитель числит их «без запускающего».
_DOORS_CLI_BODY = (
    "def enforce_delivery_alpha(files):\n    return []\n\n"
    "def enforce_delivery_beta(files):\n    return []\n\n"
    "def main():\n    enforce_delivery_alpha([])\n    enforce_delivery_beta([])\n")
_DOORS_HEAD_A = "## ПЕРВАЯ СТЕНА — шестая дверь того же семейства"
_DOORS_HEAD_B = "## ВТОРАЯ СТЕНА — седьмая дверь того же семейства"
_DOORS_BODY_A = ("\n\nПервая стоит у доставки: `enforce_delivery_alpha`, и до "
                 "`ADR-7001` её не охранял никто.\n\n")
_DOORS_BODY_B = ("\n\nВторая там же: `enforce_delivery_beta`, и до `ADR-7002` "
                 "её не охранял никто.\n\n")


def _doors_scene(tmp_path: pathlib.Path, rule_text: str | None,
                 *, with_cli: bool = True) -> pathlib.Path:
    if with_cli:
        (tmp_path / _DOORS_CLI).write_text(_DOORS_CLI_BODY, encoding="utf-8")
    if rule_text is not None:
        rule = tmp_path / kmlc.FAMILY_RULE_PATH
        rule.parent.mkdir(parents=True, exist_ok=True)
        rule.write_text(rule_text, encoding="utf-8")
    return tmp_path


def _doors(root: pathlib.Path):
    return kmlc.doors_without_a_section(root, clis=(_DOORS_CLI,))


def test_a_code_door_without_any_rule_section_is_named_by_name(tmp_path):
    """Положительный контроль находки 15.12, род первый: раздела НЕТ ВОВСЕ."""
    root = _doors_scene(tmp_path, _DOORS_HEAD_A + _DOORS_BODY_A)
    named, gaps, why, no_subject = _doors(root)
    assert not why and not no_subject, (why, no_subject)
    assert [(d, k) for d, k, _w in gaps] == [("enforce_delivery_beta",
                                              kmlc.NO_SECTION)], gaps
    assert [d for d, _h in named] == ["enforce_delivery_alpha"], named


def test_a_section_that_names_the_door_but_never_declares_itself_is_the_second_genus(
        tmp_path):
    """Род ВТОРОЙ — дословная форма находки про `no_prose_placeholder`.

    Раздел её называет, а объявления (порядковое числительное) не несёт, и обе
    прежние оси о ней молчат: формула её не видит, а счёт разделов отвечает
    «отчитались все» о ДРУГОМ населении. Склей два рода — и починка одного
    («дописать объявление») читалась бы как починка другого («написать раздел»).
    """
    root = _doors_scene(
        tmp_path,
        _DOORS_HEAD_A + _DOORS_BODY_A + "## ПРОСТО РАЗДЕЛ, НЕ ДВЕРЬ"
        + "\n\nЗдесь живёт `enforce_delivery_beta`, и это проза.\n\n")
    _named, gaps, why, no_subject = _doors(root)
    assert not why and not no_subject, (why, no_subject)
    assert [(d, k) for d, k, _w in gaps] == [("enforce_delivery_beta",
                                              kmlc.SECTION_UNDECLARED)], gaps


def test_two_genera_of_the_door_finding_are_never_the_same_string():
    """Роды обязаны быть РАЗЛИЧИМЫ: чинятся они разным действием."""
    assert kmlc.NO_SECTION != kmlc.SECTION_UNDECLARED
    assert kmlc.NO_SECTION.strip() and kmlc.SECTION_UNDECLARED.strip()


def test_every_code_door_named_by_a_declared_section_leaves_no_remainder(tmp_path):
    """Обратная половина — и она ОБЯЗАНА увидеть ОБЕ двери."""
    root = _doors_scene(tmp_path,
                        _DOORS_HEAD_A + _DOORS_BODY_A + _DOORS_HEAD_B + _DOORS_BODY_B)
    named, gaps, why, no_subject = _doors(root)
    assert not why and not no_subject, (why, no_subject)
    assert gaps == [], gaps
    assert sorted(d for d, _h in named) == ["enforce_delivery_alpha",
                                            "enforce_delivery_beta"], named


def test_a_tree_without_a_delivery_cli_has_no_subject_not_an_unmeasured_axis(tmp_path):
    """ЧЕТВЁРТЫЙ исход отделён от третьего: предмета нет — это ИЗМЕРЕННЫЙ ноль.

    Схлопни его в «НЕ ИЗМЕРЕНО» — и любая одноразовая сцена СОСЕДНЕЙ оси стала
    бы получать код 2 от чужого вопроса (так и случилось на первом прогоне).
    """
    root = _doors_scene(tmp_path, _DOORS_HEAD_A + _DOORS_BODY_A, with_cli=False)
    named, gaps, why, no_subject = _doors(root)
    assert named == [] and gaps == []
    assert not why, why
    assert no_subject.strip() and _DOORS_CLI in no_subject


def test_a_tree_with_a_cli_but_no_rule_is_the_third_outcome(tmp_path):
    """Правила нет при живом CLI ⇒ НЕ ИЗМЕРЕНО, и причина — О ЧТЕНИИ.

    Причина обязана утверждать о том, что мера МЕРИЛА: «ни одного раздела в
    объявленной форме» на отсутствующем файле — ЧУЖАЯ причина, и именно её
    отдавал ВТОРОЙ читатель байтов, пока их было два (замер #1459).
    """
    root = _doors_scene(tmp_path, None)
    named, gaps, why, no_subject = _doors(root)
    assert named == [] and gaps == []
    assert kmlc.FAMILY_RULE_PATH in why, why
    assert "FileNotFoundError" in why, why
    assert "раздела-двери" not in why, why
    assert not no_subject, no_subject


def test_a_cli_whose_doors_are_unreachable_from_main_blinds_the_axis(tmp_path):
    """Поверхность ПУСТА при живом CLI ⇒ fail-CLOSED, а не зелёный ноль.

    «Ноль дверей» читалось бы как «ось чиста» — ровно тот зелёный, против
    которого ось написана.
    """
    (tmp_path / _DOORS_CLI).write_text("def main():\n    return 0\n",
                                       encoding="utf-8")
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_text(_DOORS_HEAD_A + _DOORS_BODY_A, encoding="utf-8")
    named, gaps, why, no_subject = _doors(tmp_path)
    assert named == [] and gaps == []
    assert "НИ ОДНОГО гейта" in why, why
    assert not no_subject, no_subject


def test_an_undecodable_rule_is_the_third_outcome_for_the_door_axis(tmp_path):
    (tmp_path / _DOORS_CLI).write_text(_DOORS_CLI_BODY, encoding="utf-8")
    rule = tmp_path / kmlc.FAMILY_RULE_PATH
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_bytes(b"\xff\xfe\x00 not utf-8")
    named, gaps, why, no_subject = _doors(tmp_path)
    assert named == [] and gaps == []
    assert "не декодируется" in why, why
    assert "раздела-двери" not in why, why
    assert not no_subject, no_subject


def test_the_door_axis_imports_the_enumerator_and_keeps_no_copy():
    """Перечислитель ЕДИНСТВЕННЫЙ и ВВЕЗЁННЫЙ — своей копии у оси нет.

    Разойдись копия с прибором ADR-1245 — ось пускала бы через себя ровно те
    двери, из-за которых написана (тот же порядок, что у ADR-1060 с
    `board_status_map` и ADR-1073 с `census_names_from_source`).
    """
    mod, why = kmlc._import_door_prober()
    assert not why, why
    assert mod is not None
    assert hasattr(mod, "door_surface")
    source = _TOOL.read_text(encoding="utf-8")
    assert "def door_surface" not in source


def test_a_missing_enumerator_is_the_third_outcome_not_a_clean_axis(monkeypatch,
                                                                   tmp_path):
    """Прибора-перечислителя нет ⇒ НЕ ИЗМЕРЕНО с причиной (инв. #17)."""
    mod, why = kmlc._import_door_prober("scripts/нет-такого-прибора.py")
    assert mod is None
    assert why.strip() and "нет-такого-прибора" in why


def test_the_live_tree_names_every_code_door_by_a_declared_section():
    """Живое дерево: находок НЕТ, дверей не меньше четырнадцати (замер 15.12)."""
    named, gaps, why, no_subject = kmlc.doors_without_a_section(REPO)
    assert not why, why
    assert not no_subject, no_subject
    assert gaps == [], gaps
    assert len(named) >= 14, len(named)


def test_the_four_doors_of_the_finding_now_have_a_declared_section():
    """Положительный контроль находки: именно об этих четырёх не спрашивали."""
    named, gaps, why, _ns = kmlc.doors_without_a_section(REPO)
    assert not why and gaps == [], (why, gaps)
    by_door = dict(named)
    for door in ("enforce_delivery_toolchain",
                 "enforce_delivery_ci_claim_identity",
                 "enforce_delivery_order_successor_exists",
                 "enforce_delivery_no_prose_placeholder"):
        assert door in by_door, (door, sorted(by_door))
        assert by_door[door].startswith("## "), (door, by_door[door])


def test_the_rendered_verdict_turns_a_door_gap_into_exit_one(tmp_path):
    """Находка оси обязана ДОЕХАТЬ до читателя и до кода возврата (ADR-526)."""
    root = _verdict_scene(tmp_path, {"ADR-7003": "почему"})
    _sections_scene(root, "\n\nРешения у этой двери нет: раздел старше ADR.\n\n")
    rule = pathlib.Path(root) / kmlc.FAMILY_RULE_PATH
    rule.write_text(rule.read_text(encoding="utf-8") + _DOORS_HEAD_B
                    + "\n\nВторая там же, и до `ADR-7002` её не охранял никто.\n\n",
                    encoding="utf-8")
    (pathlib.Path(root) / _DOORS_CLI).write_text(_DOORS_CLI_BODY, encoding="utf-8")
    entries, _ = kmlc.measure_surface(pathlib.Path(root), ("scripts",))
    text, code = kmlc.render_verdicts(pathlib.Path(root), entries)
    assert "enforce_delivery_alpha" in text, text
    assert kmlc.NO_SECTION in text, text
    assert code == 1, (code, text)


def test_a_tree_without_a_delivery_cli_does_not_drag_the_verdict(tmp_path):
    """«Судить нечего» кода возврата НЕ держит — иначе чужой вопрос красил бы сцену."""
    root = _verdict_scene(tmp_path, {"ADR-7003": "почему"})
    _sections_scene(root, "\n\nРешения у этой двери нет: раздел старше ADR.\n\n")
    entries, _ = kmlc.measure_surface(pathlib.Path(root), ("scripts",))
    text, code = kmlc.render_verdicts(pathlib.Path(root), entries)
    assert "судить нечего" in text, text
    assert code == 0, (code, text)


#: ТОЧНЫЕ байты возврата «судить нечего» — якорь мутации ниже.
_NO_SUBJECT_RETURN = (
    '        return [], [], "", (f"ни одного CLI доставки в дереве замера "\n'
    '                            f"({\', \'.join(names)}) — у вопроса нет ПРЕДМЕТА, "\n'
    '                            "и это ИЗМЕРЕННЫЙ ноль поверхности, а не "\n'
    '                            "несработавшая мера")'
)


def _doors_probe_scene(tmp_path: pathlib.Path,
                       patch: tuple[str, str] | None = None) -> str:
    """Дерево для пробы оси дверей: правило, перечислитель и ОБА CLI — настоящие.

    Перечислитель ввозится из дерева ЗАПУЩЕННОГО прибора (ADR-796), поэтому в
    сцену он обязан попасть вместе с ним, а CLI доставки — иначе живая половина
    пробы получит «судить нечего» вместо вердикта.
    """
    root = _family_probe_scene(tmp_path, patch=patch)
    dst = pathlib.Path(root)
    for rel in ("scripts/delivery_door_probe_census.py",
                "push_to_github.py", "push_to_github_batch.py"):
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        (dst / rel).write_text((REPO / rel).read_text(encoding="utf-8"),
                               encoding="utf-8")
    return root


def test_the_door_card_probe_is_registered_and_satisfied():
    from spa_core.monitoring import card_acceptance as ca
    assert "delivery_doors_have_a_rule_section" in ca.PROBES
    status, detail = ca.PROBES["delivery_doors_have_a_rule_section"](None)
    assert status == ca.SATISFIED, detail
    assert "14" in detail, detail


def test_the_door_card_probe_refuses_an_argument():
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca.PROBES["delivery_doors_have_a_rule_section"]("x.md")
    assert status == ca.UNMEASURED
    assert detail.strip()


def test_the_door_probe_refuses_an_instrument_without_the_axis(tmp_path):
    """Контроль пробы: звено «ось проведена» порвано ⇒ критерий НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path, patch=(
        "def doors_without_a_section(", "def doors_without_a_section_renamed("))
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "doors_without_a_section" in detail, detail


def test_the_door_probe_refuses_an_instrument_that_never_names_a_gap(tmp_path):
    """Прибор, молчащий о двери БЕЗ раздела, пробу пройти не должен.

    На ИСПРАВНОМ приборе эта ветка не срабатывает никогда, поэтому без такой
    сцены мутация «проба: положительный контроль снят» ВЫЖИЛА БЫ — дыра
    покрытия, а не дефект кода (дословно урок #1261 и #1458).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path, patch=(
        """            findings.append((door, NO_SECTION,
                             "ни один раздел правила не называет её по имени"))
            continue""",
        "            continue"))
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "enforce_delivery_beta" in detail or "поимённо" in detail, detail


def test_the_door_probe_refuses_an_instrument_that_collapses_the_two_genera(tmp_path):
    """Прибор, выдающий ВТОРОЙ род за первый, пробу пройти не должен."""
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path, patch=(
        """            findings.append((door, SECTION_UNDECLARED,
                             "называет её " + "; ".join(naming)))""",
        """            findings.append((door, NO_SECTION,
                             "называет её " + "; ".join(naming)))"""))
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert kmlc.SECTION_UNDECLARED in detail, detail


def test_the_door_probe_refuses_an_instrument_that_calls_an_empty_tree_unmeasured(
        tmp_path):
    """Прибор, схлопнувший «судить нечего» в «НЕ ИЗМЕРЕНО», пробу не проходит.

    Мутация ОБЯЗАНА сохранять арность: урони она один слот — проба получила бы
    `ValueError` вместо отказа, то есть «убито НЕ ТЕМ» при верном коде
    (дословно урок #1458 про дефект САМОЙ мутации)."""
    from spa_core.monitoring import card_acceptance as ca
    collapsed = '        return [], [], "нет CLI доставки — мера не сработала", ""'
    root = _doors_probe_scene(tmp_path, patch=(_NO_SUBJECT_RETURN, collapsed))
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "четвёртый исход схлопнут" in detail, detail


def test_the_door_probe_refuses_an_instrument_blind_to_a_missing_rule(tmp_path):
    """Прибор, молчащий об отсутствии правила при живом CLI ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path, patch=(
        '        return [], [], read_why, ""',
        '        return [], [], "", ""'))
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "не измерено" in detail.lower(), detail


def test_a_longer_identifier_does_not_credit_a_shorter_door(tmp_path):
    """Имя двери ищется ПО ГРАНИЦЕ СЛОВА, а не подстрокой.

    Раздел, называющий `enforce_delivery_betamax`, о двери
    `enforce_delivery_beta` не говорит НИЧЕГО — зачти его подстрокой, и ось
    объявила бы названной дверь, о которой правило молчит.
    """
    root = _doors_scene(
        tmp_path,
        _DOORS_HEAD_A + _DOORS_BODY_A + _DOORS_HEAD_B
        + "\n\nВторая там же: `enforce_delivery_betamax`, и до `ADR-7002` "
          "её не охранял никто.\n\n")
    _named, gaps, why, no_subject = _doors(root)
    assert not why and not no_subject, (why, no_subject)
    assert [(d, k) for d, k, _w in gaps] == [("enforce_delivery_beta",
                                              kmlc.NO_SECTION)], gaps


def test_a_rule_without_a_single_declared_door_section_blinds_the_door_axis(tmp_path):
    """Ось РАЗБОРА разделов ослепла ⇒ ось дверей НЕ ИЗМЕРЕНА, а не «чисто»."""
    root = _doors_scene(tmp_path, "## ПРОСТО РАЗДЕЛ, НЕ ДВЕРЬ"
                        + "\n\nЗдесь живёт `enforce_delivery_alpha`.\n\n")
    named, gaps, why, no_subject = _doors(root)
    assert named == [] and gaps == []
    assert "объявленной форме" in why, why
    assert not no_subject, no_subject


def test_the_door_probe_names_the_door_whose_section_was_removed(tmp_path):
    """Живая половина пробы обязана НАЗВАТЬ дверь, у которой раздел сняли.

    Это дословная форма находки 15.12 — и без такой сцены мутация «живая
    проверка находок снята» ВЫЖИЛА БЫ: на исправном дереве находок НОЛЬ, то
    есть ветка не исполняется ни разу (урок #1458 про сцену, ничего не
    различающую).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path)
    rule = pathlib.Path(root) / kmlc.FAMILY_RULE_PATH
    text = rule.read_text(encoding="utf-8")
    head = "## ПРЕЕМНИК, НА КОТОРОГО ССЫЛАЕТСЯ ЗАГЛУШКА"
    start = text.index(head)
    end = text.index("\n## ", start + 1)
    rule.write_text(text[:start] + text[end + 1:], encoding="utf-8")
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "enforce_delivery_order_successor_exists" in detail, detail
    assert kmlc.NO_SECTION in detail, detail


def test_the_door_probe_refuses_a_tree_whose_surface_shrank(tmp_path):
    """Храповик живого дерева: дверей не меньше четырнадцати.

    Сцена — ИГРУШЕЧНЫЙ CLI под каноническим именем: находок ноль, а дверь
    всего одна. Без этой сцены мутация «храповик снят» ВЫЖИЛА БЫ.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path)
    (pathlib.Path(root) / "push_to_github.py").write_text(
        "def enforce_delivery_alpha(files):\n    return []\n\n"
        "def main():\n    enforce_delivery_alpha([])\n", encoding="utf-8")
    (pathlib.Path(root) / "push_to_github_batch.py").write_text(
        "def main():\n    return 0\n", encoding="utf-8")
    rule = pathlib.Path(root) / kmlc.FAMILY_RULE_PATH
    rule.write_text(_DOORS_HEAD_A + _DOORS_BODY_A, encoding="utf-8")
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "ЧЕТЫРНАДЦАТИ" in detail, detail


def test_an_enumerator_without_its_door_is_the_third_outcome(tmp_path):
    """Перечислитель БЕЗ двери `door_surface` ⇒ НЕ ИЗМЕРЕНО с причиной.

    Прибор ввозится из дерева ЗАПУЩЕННОГО файла (ADR-796), поэтому сцена
    загружает КОПИЮ прибора из одноразового дерева — иначе вопрос «а если
    перечислитель переименовали» задать нечем.
    """
    (tmp_path / "scripts").mkdir(exist_ok=True)
    (tmp_path / "scripts" / "known_member_list_census.py").write_text(
        _TOOL.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "scripts" / "delivery_door_probe_census.py").write_text(
        (REPO / "scripts" / "delivery_door_probe_census.py")
        .read_text(encoding="utf-8")
        .replace("def door_surface(", "def door_surface_renamed("),
        encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        "kmlc_scene_enumerator", tmp_path / "scripts" / "known_member_list_census.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["kmlc_scene_enumerator"] = mod
    spec.loader.exec_module(mod)
    prober, why = mod._import_door_prober()
    assert prober is None
    assert "door_surface" in why, why


def test_both_section_readers_slice_the_rule_through_one_door():
    """Нарезка разделов — ОДНА дверь: своей копии у оси дверей нет.

    Разойдись копии — ось пускала бы через себя ровно те разделы, из-за
    которых написана (тот же порядок, что у ADR-1060 с `board_status_map`).
    """
    source = _TOOL.read_text(encoding="utf-8")
    assert source.count('re.finditer(r"^##+ .*$"') == 1, source.count(
        'r"^##+ .*$"')
    heads = [h for h, _b in kmlc._rule_sections(
        (REPO / kmlc.FAMILY_RULE_PATH).read_text(encoding="utf-8"))]
    accounted, _un, why = kmlc.family_door_sections(REPO)
    assert not why, why
    assert set(h for h, _n, _k in accounted) <= set(heads)


def test_the_door_probe_refuses_a_live_tree_without_a_delivery_cli(tmp_path):
    """У живой половины «судить нечего» — ОТКАЗ, а не молчаливый зачёт.

    Без этой сцены мутация «проба живое „судить нечего" зачла» ВЫЖИВАЕТ: на
    исправном дереве CLI есть, и ветка не исполняется ни разу.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path)
    for rel in ("push_to_github.py", "push_to_github_batch.py"):
        (pathlib.Path(root) / rel).unlink()
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "ни одного CLI доставки" in detail, detail


def test_the_door_probe_refuses_an_instrument_that_credits_only_one_door(tmp_path):
    """Обратная половина обязана требовать ОБЕ двери, а не «хотя бы одну».

    Прибор, оставляющий в списке названных ПОСЛЕДНЮЮ дверь, проходит и
    положительный контроль (там названа ровно одна), и оба рода находки — его
    ловит ТОЛЬКО проверка «увидено 2».
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _doors_probe_scene(tmp_path, patch=(
        "        named.append((door, next(h for h in naming "
        "if h in declared_heads)))",
        "        named[:] = [(door, next(h for h in naming "
        "if h in declared_heads))]"))
    status, detail = ca._probe_delivery_doors_have_a_rule_section(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "половиной не является" in detail, detail


# ───── ОДНА дверь приговора кандидатам поверхности (ADR-1287) ───────────────
#
# Положительный контроль всей группы — НАСТОЯЩИЙ замер 16.12 (цикл #1462) на
# вершине `d192c9f61`: вопрос «приговорён ли КАЖДЫЙ кандидат» задавали ТРИ
# читателя СВОИМИ копиями, и ответы РАСХОДИЛИСЬ. Человеческий рендер знал два
# рода из трёх, машинная половина `--json --sources` не несла ключа ни про
# устаревший приговор, ни про приговор без причины ВОВСЕ (то есть прибор-
# читатель получал «чисто» там, где человек видел находку), а сторож краснел на
# обоих. Слепее всех оказалась ровно та половина, которую читает прибор.


class _V:
    """Запись кандидата сцены — ровно те поля, которые читает дверь."""

    def __init__(self, path: str, name: str, provenance: str) -> None:
        self.path, self.name, self.provenance = path, name, provenance


_OUTSIDE = sorted(kmlc.OPERAND_FROM_OUTSIDE)[0]
_A, _B = _V("scripts/a.py", "ALPHA", _OUTSIDE), _V("scripts/b.py", "BETA", _OUTSIDE)
_KEY_A, _KEY_B = "scripts/a.py::ALPHA", "scripts/b.py::BETA"
_WHOLE = {_KEY_A: (kmlc.CONFIRMED, "причина названа"),
          _KEY_B: (kmlc.REJECTED, "причина названа")}


def test_the_whole_contour_of_sentencing_is_green():
    """Целый контур: оба приговорены с причиной ⇒ НИ ОДНОЙ находки."""
    s = kmlc.surface_sentencing([_A, _B], dict(_WHOLE))
    assert s.measured and not s.findings and not s.no_subject
    assert s.candidates == [_KEY_A, _KEY_B]
    assert s.confirmed == [_KEY_A] and s.rejected == [_KEY_B]


def test_a_candidate_without_a_sentence_is_named_by_name():
    """Порвано звено «приговор вынесен» — дословная находка 15.12."""
    s = kmlc.surface_sentencing([_A, _B], {_KEY_A: _WHOLE[_KEY_A]})
    assert s.findings == [(kmlc.UNSENTENCED, _KEY_B)]
    assert s.unsentenced == [_KEY_B] and not s.stale and not s.without_reason


def test_a_stale_sentence_gets_its_own_genus():
    """Устаревший приговор НЕ схлопывается в «без приговора»: чинится снятием строки."""
    s = kmlc.surface_sentencing([_A], dict(_WHOLE))
    assert s.findings == [(kmlc.SENTENCE_STALE, _KEY_B)]
    assert s.stale == [_KEY_B] and not s.unsentenced


def test_a_sentence_without_a_reason_gets_its_own_genus():
    """Приговор без причины приговором НЕ ЯВЛЯЕТСЯ, и чинится он ТРЕТЬИМ действием.

    Это тот род, о котором молчали ОБА читателя прибора: ни человеческий
    рендер, ни машинная половина его не называли.
    """
    s = kmlc.surface_sentencing(
        [_A, _B], {_KEY_A: _WHOLE[_KEY_A], _KEY_B: (kmlc.REJECTED, "   ")})
    assert s.findings == [(kmlc.SENTENCE_WITHOUT_REASON, _KEY_B)]
    assert not s.unsentenced and not s.stale


def test_a_stale_sentence_without_a_reason_is_counted_by_both_genera():
    """Устаревшая строка БЕЗ причины — два рода сразу, а не один.

    Спроси причину только у живых кандидатов — и такая строка прошла бы молча
    мимо обоих родов: род «устарел» её назовёт, род «без причины» промолчит.
    """
    s = kmlc.surface_sentencing([_A], {_KEY_A: _WHOLE[_KEY_A],
                                       _KEY_B: (kmlc.REJECTED, "")})
    assert set(s.findings) == {(kmlc.SENTENCE_STALE, _KEY_B),
                               (kmlc.SENTENCE_WITHOUT_REASON, _KEY_B)}


def test_all_three_genera_arrive_separately_on_one_scene():
    """Три порванных звена разом — ТРИ рода, а не одна куча."""
    c = _V("scripts/c.py", "GAMMA", _OUTSIDE)
    s = kmlc.surface_sentencing(
        [_A, _B, c], {_KEY_A: (kmlc.CONFIRMED, "причина"),
                      _KEY_B: (kmlc.REJECTED, " "),
                      "scripts/gone.py::GONE": (kmlc.REJECTED, "причина")})
    assert {genus for genus, _ in s.findings} == set(kmlc.SENTENCING_GENERA)
    assert s.unsentenced == ["scripts/c.py::GAMMA"]
    assert s.stale == ["scripts/gone.py::GONE"]
    assert s.without_reason == [_KEY_B]


@pytest.mark.parametrize("sentences, why_part", [
    (["не словарь"], "не словарь"),
    ({_KEY_A: "не пара"}, "не пара"),
    ({_KEY_A: ("НЕИЗВЕСТНЫЙ ВЕРДИКТ", "причина")}, "не из объявленных"),
    ({_KEY_A: (kmlc.CONFIRMED,)}, "не пара"),
])
def test_an_unreadable_sentence_is_the_third_outcome(sentences, why_part):
    """Нечитаемый приговор — НЕ ИЗМЕРЕНО с НАЗВАННОЙ причиной, а не «чисто» (инв. #17)."""
    s = kmlc.surface_sentencing([_A], sentences)
    assert not s.measured, s.unmeasured
    assert any(why_part in why for why in s.unmeasured), s.unmeasured


def test_no_candidates_is_the_fourth_outcome_not_the_third():
    """«Судить нечего» отделено от «не измерено»: кандидатов нет ВООБЩЕ."""
    s = kmlc.surface_sentencing([], {})
    assert s.measured and s.no_subject and not s.findings


def test_a_candidate_whose_operand_is_not_outside_is_not_judged():
    """Кандидатом является ТОЛЬКО операнд ИЗВНЕ модуля: у строки полноты нет (G1089 п. 2)."""
    inside = _V("scripts/d.py", "DELTA", kmlc.MODULE_LOCAL)
    s = kmlc.surface_sentencing([inside], {})
    assert s.measured and s.no_subject and not s.findings


def test_the_sentences_are_an_input_not_a_module_attribute():
    """Приговоры — ВХОД двери, и умолчание есть живой перечень прибора.

    Инъекция нужна затем, чтобы положительный контроль не ставился подменой
    модульного атрибута: такая подмена пережила бы сцену и отравила соседа по
    процессу (ADR-1075, двенадцатая дверь).
    """
    default = kmlc.surface_sentencing([_A, _B])
    explicit = kmlc.surface_sentencing([_A, _B], kmlc.ADJUDICATED)
    assert default.unsentenced == explicit.unsentenced == [_KEY_A, _KEY_B]
    assert kmlc.ADJUDICATED, "умолчание — живой перечень, а не пустота"


def test_both_readers_ask_the_one_door_and_keep_no_copy():
    """Расхождение трёх читателей чинится ОДНОЙ дверью, и это меряется AST.

    Мерка подстрокой здесь не годится: слово `ADJUDICATED` стои́т и в прозе
    прибора, и в печати строк находки. Спрашивается СТРУКТУРА — сверка
    множеств, чей операнд есть сам перечень.
    """
    import ast
    tree = ast.parse(_TOOL.read_text(encoding="utf-8"))
    parents = {id(ch): p for p in ast.walk(tree) for ch in ast.iter_child_nodes(p)}

    def enclosing(node):
        cur = parents.get(id(node))
        while cur is not None:
            if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return cur.name
            cur = parents.get(id(cur))
        return "<модуль>"

    offenders = []
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
            for side in (node.left, node.right):
                if "ADJUDICATED" in _names_in(side):
                    offenders.append((enclosing(node), ast.dump(side)[:60]))
    assert offenders == [], (
        "сверка множеств против самого перечня живёт ВНЕ единственной двери: "
        f"{offenders!r} — это и есть вторая копия вопроса")

    callers = {enclosing(node) for node in ast.walk(tree)
               if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Name)
               and node.func.id == "surface_sentencing"}
    assert {"render_sources", "main"} <= callers, (
        f"дверь зовут не оба читателя, а {sorted(callers)}: половина, не позвавшая "
        "её, снова ответит на СВОЙ вопрос")


def _names_in(node) -> set[str]:
    import ast
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def test_the_machine_half_carries_every_genus(tmp_path, capsys):
    """`--json --sources` несёт ВСЕ ТРИ рода, а не один.

    Дефект, ради которого написан тест: ключей `stale` и `without_reason` в
    машинном ответе не было ВОВСЕ, поэтому читающий его прибор получал «чисто».
    """
    import json
    _scene(tmp_path, 'A = ("a", "b")\n')
    code = kmlc.main(["--sources", "--json", "--repo-root", str(tmp_path)])
    payload = json.loads(capsys.readouterr().out)["sources"]
    for key in ("unsentenced", "stale", "without_reason",
                "sentencing_unmeasured", "sentencing_no_subject"):
        assert key in payload, f"машинная половина молчит о `{key}`"
    assert code in (0, 1, 2)


def test_the_human_half_names_the_third_genus(tmp_path):
    """Человеческий рендер НАЗЫВАЕТ приговор БЕЗ ПРИЧИНЫ, и код возврата это держит.

    Это тот самый род, о котором рендер МОЛЧАЛ на вершине `d192c9f61`: замер
    показал «называет УСТАРЕЛ: True · называет БЕЗ ПРИЧИНЫ: False».
    """
    # ⚠️ Сцена СОБРАНА ТАК, чтобы код возврата был ЧУВСТВИТЕЛЕН к третьему роду.
    # Первая редакция давала код 1 на ЛЮБОЙ сцене: соседняя ось (`render_measures`)
    # поднимает его и за «подтверждённый без объявления мерки», и за «объявление
    # мерки устарело». Мутация «код не держит третий род» на ней ВЫЖИВАЛА —
    # дефект МОЕЙ сцены, а не кода (прогон #1462, №14). Поэтому кандидаты сцены —
    # РОВНО те, у кого мерка объявлена, дерево НАСТОЯЩЕЕ (адреса мерок обязаны
    # разрешиться), и целый контур на ней ОБЯЗАН дать 0.
    keys = list(kmlc.MEASURES)
    verdicts = [kmlc.SourceVerdict(k.split("::")[0], k.split("::")[1], 2,
                                   _OUTSIDE, "сцена", 1) for k in keys]
    verdicts.append(kmlc.SourceVerdict(_A.path, _A.name, 2, _OUTSIDE, "сцена", 1))
    sentences = {k: (kmlc.CONFIRMED, "причина") for k in keys}

    whole = kmlc.surface_sentencing(
        verdicts, dict(sentences, **{_KEY_A: (kmlc.REJECTED, "причина")}))
    clean, clean_code = kmlc.render_sources(REPO, verdicts, [], whole)
    assert not whole.findings and kmlc.SENTENCE_WITHOUT_REASON not in clean
    assert clean_code == 0, (
        "целый контур на этой сцене обязан дать 0 — иначе проверка кода ниже "
        f"нечувствительна: {clean[-800:]}")

    hurt = kmlc.surface_sentencing(
        verdicts, dict(sentences, **{_KEY_A: (kmlc.REJECTED, "  ")}))
    text, code = kmlc.render_sources(REPO, verdicts, [], hurt)
    assert kmlc.SENTENCE_WITHOUT_REASON in text, text[-1500:]
    assert _KEY_A in text and code == 1


def test_the_human_half_names_an_unreadable_sentence_as_the_third_outcome(tmp_path):
    """НЕ ИЗМЕРЕНО у приговора поднимает код 2, а не печатается тише нуля."""
    verdicts = [kmlc.SourceVerdict(_A.path, _A.name, 2, _OUTSIDE, "сцена", 1)]
    blind = kmlc.surface_sentencing(verdicts, ["не словарь"])
    text, code = kmlc.render_sources(tmp_path, verdicts, [], blind)
    assert "НЕ ИЗМЕРЕНО" in text and code == 2


def test_the_live_tree_sentencing_has_no_finding():
    """Живое дерево: находок НЕТ ни по одному роду — ЗАМЕР нуля, не молчание.

    Обратная половина обязана что-то увидеть: кандидатов НЕ МЕНЬШЕ одного,
    иначе зелёный вердикт зелен ПО ПОСТРОЕНИЮ.
    """
    entries, _ = kmlc.measure_surface(REPO)
    verdicts, _why = kmlc.measure_sources(REPO, entries)
    s = kmlc.surface_sentencing(verdicts)
    assert s.measured, s.unmeasured
    assert s.candidates, "ни одного кандидата поверхности — ось слепа по построению"
    assert not s.findings, s.findings


def test_the_sentencing_probe_is_registered_and_satisfied():
    from spa_core.monitoring import card_acceptance as ca
    name = "every_surface_candidate_is_sentenced"
    assert name in ca.PROBES
    status, detail = ca.PROBES[name](None)
    assert status == ca.SATISFIED, detail


def test_the_sentencing_probe_refuses_an_argument():
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca.PROBES["every_surface_candidate_is_sentenced"]("x.md")
    assert status == ca.UNMEASURED
    assert detail.strip()


def test_the_sentencing_probe_fails_without_the_instrument(tmp_path):
    """Контроль пробы: порвано звено «прибор есть» ⇒ критерий НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca._probe_every_surface_candidate_is_sentenced(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED
    assert "known_member_list_census.py" in detail


def test_the_cost_of_the_one_door_is_named_not_hidden():
    """ЦЕНА единственной двери ИЗМЕРЕНА и ПРИКОЛОЧЕНА, а не замечена позже.

    **Предмет утверждения переставлен ADR-1289, и это НЕ ослабление.** Переезд
    сверки в `surface_sentencing` (ADR-1287) сменил роль вхождения
    `ADJUDICATED` с `positive_control` на `no_comparison`: операндом стал
    ПАРАМЕТР, а мерка ролей видела только сверку РЯДОМ С ИМЕНЕМ. Тест пинал
    ровно эту цену, чтобы следующий читатель не прочёл смену как случайную
    потерю члена класса. 17.12 цена ЗАПЛАЧЕНА: `classify_role` ходит за один
    хоп (ADR-1289), роль вернулась, и прежний литерал `no_comparison` стал бы
    утверждением о мире, которого больше нет, — красным на ВЕРНОМ коде.

    Сила теста та же: он по-прежнему краснеет на ЛЮБОЙ молчаливой смене роли
    этого имени, и по-прежнему требует, чтобы имя не исчезало с поверхности
    вовсе. Обоснование смены — инв. #16 (а) тело правки, (б) журнал W51.
    """
    entries, _ = kmlc.measure_surface(REPO)
    mine = {e.name: e.role for e in entries
            if e.path == "scripts/known_member_list_census.py"}
    assert "ADJUDICATED" in mine, (
        "перечень приговоров исчез с поверхности прибора ВОВСЕ — это уже не "
        "цена двери, а потеря имени")
    assert mine["ADJUDICATED"] == kmlc.POSITIVE_CONTROL, (
        f"роль `ADJUDICATED` = {mine['ADJUDICATED']!r}: цена двери изменилась, и "
        "строка прибора о ней устарела в тот же миг — перемерь и перепиши её. "
        "Вернулось `no_comparison` ⇒ хоп перестал разбираться, и класс ADR-1288 "
        "молча вернулся")


def test_unmeasured_is_not_no_subject():
    """«Не измерено» НЕ выдаётся за «судить нечего»: это РАЗНЫЕ исходы (инв. #17).

    Схлопни их — и нечитаемый приговор читался бы как «кандидатов нет», то есть
    незнание стало бы чистым замером.
    """
    s = kmlc.surface_sentencing([_A], ["не словарь"])
    assert not s.measured and not s.no_subject


def test_the_probe_refuses_an_instrument_that_collapses_the_stale_genus(tmp_path):
    """Контроль пробы: прибор, потерявший род «приговор устарел» ⇒ НЕ ВЫПОЛНЕН.

    На ИСПРАВНОМ приборе эта ветка пробы не срабатывает никогда, поэтому без
    такого контроля мутация «сцена устаревшего приговора снята» выжила бы —
    дыра МОЕГО покрытия, а не кода (дословный урок соседних контролей выше).
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _probe_scene(tmp_path, patch=(
        "                      sorted(set(sentences) - keys),",
        "                      [],"))
    status, detail = ca._probe_every_surface_candidate_is_sentenced(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert kmlc.SENTENCE_STALE in detail, detail


def test_the_probe_refuses_an_instrument_blind_to_a_missing_reason(tmp_path):
    """Контроль пробы: прибор, не видящий приговора БЕЗ ПРИЧИНЫ ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _probe_scene(tmp_path, patch=(
        "        if not isinstance(why, str) or not why.strip():\n"
        "            without_reason.append(key)\n"
        "        if verdict == CONFIRMED:",
        "        if verdict == CONFIRMED:"))
    status, detail = ca._probe_every_surface_candidate_is_sentenced(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert kmlc.SENTENCE_WITHOUT_REASON in detail, detail


def test_the_probe_refuses_an_instrument_that_calls_the_unreadable_measured(tmp_path):
    """Контроль пробы: прибор, объявляющий нечитаемый приговор измеренным ⇒ НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    root = _probe_scene(tmp_path, patch=(
        "        return not self.unmeasured",
        "        return True"))
    status, detail = ca._probe_every_surface_candidate_is_sentenced(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert "не измерено" in detail.lower(), detail


def test_a_verdict_record_without_a_field_is_the_third_outcome():
    """Запись кандидата БЕЗ поля — НЕ ИЗМЕРЕНО с причиной, а не тихий пропуск.

    Дыра МОЕГО покрытия, найденная мутационным прогоном #1462: мутация «запись
    кандидата без поля проглочена молча» ВЫЖИЛА — ни одна сцена не кормила
    дверь записью, у которой нет `provenance`. Проглоти такую запись — и
    кандидат исчезнет из знаменателя, а вердикт останется «чисто».
    """
    class _Broken:
        path, name = "scripts/x.py", "XI"

    s = kmlc.surface_sentencing([_A, _Broken()], dict(_WHOLE))
    assert not s.measured, "запись без поля проглочена молча"
    assert any("без поля" in why for why in s.unmeasured), s.unmeasured
    assert s.candidates == [_KEY_A], s.candidates


#: Сцена с НАСТОЯЩИМ кандидатом поверхности: операнд полноты читается ИЗВНЕ
#: модуля, поэтому `measure_sources` даёт `external_read`, а не `parameter`.
_OUTSIDE_SCENE = (
    "import json\n"
    "import pathlib\n\n"
    "KNOWN = {'a': 'ADR-001', 'b': 'ADR-002'}\n\n"
    "def lost():\n"
    "    found = json.loads(pathlib.Path('x.json').read_text())\n"
    "    return {k: v for k, v in KNOWN.items() if k not in found}\n")


def test_the_probe_is_unmeasured_when_the_tree_has_no_candidate(tmp_path):
    """Контроль пробы: дерево БЕЗ кандидатов ⇒ НЕ ИЗМЕРЕНО, а не «выполнено».

    Дыра МОЕГО покрытия (мутация «обратная половина может ничего не увидеть»
    ВЫЖИЛА в прогоне #1462): на живом дереве ветка не срабатывает никогда, и
    кормить пробу надо деревом, в котором кандидатов НЕТ. Зелёный вердикт там
    был бы зелен ПО ПОСТРОЕНИЮ.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _probe_scene(tmp_path)
    status, detail = ca._probe_every_surface_candidate_is_sentenced(
        None, repo_root=root)
    assert status == ca.UNMEASURED, detail
    assert "кандидата" in detail, detail


def test_the_probe_refuses_a_tree_with_an_unsentenced_candidate(tmp_path):
    """Контроль пробы: кандидат БЕЗ приговора В ДЕРЕВЕ ⇒ критерий НЕ ВЫПОЛНЕН.

    Та же дыра с другой стороны (мутация «проба зелена при находках живого
    дерева»): сцена даёт НАСТОЯЩЕГО кандидата (`external_read`) и ПУСТОЙ
    перечень приговоров, то есть воспроизводит находку 15.12 в миниатюре.
    """
    from spa_core.monitoring import card_acceptance as ca
    root = _probe_scene(tmp_path, patch=(
        "ADJUDICATED: dict[str, tuple[str, str]] = {",
        "ADJUDICATED: dict[str, tuple[str, str]] = {} or {"))
    (pathlib.Path(root) / "scripts" / "m.py").write_text(
        _OUTSIDE_SCENE, encoding="utf-8")
    status, detail = ca._probe_every_surface_candidate_is_sentenced(
        None, repo_root=root)
    assert status == ca.NOT_SATISFIED, detail
    assert kmlc.UNSENTENCED in detail and "scripts/m.py::KNOWN" in detail, detail



import ast as _ast  # noqa: E402 — блок ADR-1289 ниже

# ─────────── ADR-1289: МЕРКА РОЛЕЙ ХОДИТ ЗА ОДИН ХОП ───────────
# Класс измерен ADR-1288 (предмет 23 поимённо, вилка 23 … 535), и только после
# замера сторожа учат ходить дальше. Каждая сцена ниже несёт ОБЕ половины:
# прямая дверь обязана остаться СЛЕПОЙ к хопу, иначе «мерка пошла за хопом» и
# «мерка всегда так считала» были бы неразличимы.
_ALIAS_SCENE = '''
KNOWN = ("a", "b")
def audit(live):
    names = KNOWN
    return sorted(set(names) - live)
'''

_ARGUMENT_SCENE = '''
KNOWN = ("a", "b")
def _missing(names, live):
    return sorted(set(names) - live)
def audit(live):
    return _missing(KNOWN, live)
'''

_ALLOWLIST_SCENE = '''
KNOWN = ("a", "b")
def _ok(item, names):
    return item in names
def audit(item):
    return _ok(item, KNOWN)
'''


@pytest.mark.parametrize("scene,expected", [
    (_ALIAS_SCENE, "POSITIVE_CONTROL"),
    (_ARGUMENT_SCENE, "POSITIVE_CONTROL"),
    (_ALLOWLIST_SCENE, "ALLOWLIST"),
])
def test_the_role_measure_walks_one_hop(scene, expected):
    """Роль, уехавшая за ОДИН хоп, мерке ВИДНА — и это та же шкала ролей."""
    tree = _ast.parse(scene)
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}) \
        == getattr(kmlc, expected)


@pytest.mark.parametrize("scene", [_ALIAS_SCENE, _ARGUMENT_SCENE,
                                   _ALLOWLIST_SCENE])
def test_the_direct_door_stays_blind_to_the_hop(scene):
    """ОБРАТНАЯ половина КАЖДОЙ сцены: прямая дверь хопа НЕ видит.

    Она нужна переписи населения формы (`scripts/role_one_hop_census.py`):
    спроси та `classify_role`, её предмет схлопнулся бы в ноль ПО ПОСТРОЕНИЮ —
    она мерила бы починку, а не класс.
    """
    tree = _ast.parse(scene)
    assert kmlc.classify_role_direct(tree, "KNOWN", {"KNOWN"}) \
        == kmlc.NO_COMPARISON
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}, follow_hop=False) \
        == kmlc.NO_COMPARISON


def test_a_list_with_no_hop_at_all_stays_no_comparison():
    """ИЗМЕРЕННЫЙ ноль: хопа нет вовсе ⇒ роль прежняя, а не выдуманная."""
    tree = _ast.parse('KNOWN = ("a", "b")\ndef audit():\n    return len(KNOWN)\n')
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}) == kmlc.NO_COMPARISON


def test_the_absent_hop_door_is_named_and_the_role_is_not_invented(monkeypatch):
    """ТРЕТИЙ исход (инв. #17): двери нет ⇒ НЕ ИЗМЕРЕНО с названной причиной.

    Роль при этом остаётся ПРЯМОЙ — выдумать её было бы хуже, чем не измерить,
    а молчание сделало бы «не измерено» неотличимым от «измерено и равно нулю».
    """
    monkeypatch.setattr(kmlc, "hop_door",
                        lambda *a, **k: (None, "сцена без соседа"))
    tree = _ast.parse(_ARGUMENT_SCENE)
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}) == kmlc.NO_COMPARISON
    line = kmlc._hop_door_line()
    assert "НЕ ИЗМЕРЕНЫ" in line and "сцена без соседа" in line


def test_the_present_hop_door_is_named_too(monkeypatch):
    """Обратная половина: дверь ЕСТЬ ⇒ сказано, что роли за хоп ВИДНЫ."""
    monkeypatch.setattr(kmlc, "hop_door", lambda *a, **k: (object(), ""))
    line = kmlc._hop_door_line()
    assert "ВВЕЗЕНА" in line and "НЕ ИЗМЕРЕНЫ" not in line


def test_the_real_history_adjudicated_regains_its_role():
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ — настоящая история, а не выдуманная сцена.

    16.12 ADR-1287 свёл трёх читателей в единственную дверь `surface_sentencing`,
    операнд сверки стал ПАРАМЕТРОМ, и роль `ADJUDICATED` молча сменилась
    `positive_control` → `no_comparison`. Это ЕДИНСТВЕННЫЙ измеренный член
    класса; не вернулась роль — починка не состоялась.
    """
    tree = _ast.parse(_TOOL.read_text(encoding="utf-8"))
    closed = {"ADJUDICATED"}
    assert kmlc.classify_role_direct(tree, "ADJUDICATED", closed) \
        == kmlc.NO_COMPARISON
    assert kmlc.classify_role(tree, "ADJUDICATED", closed) \
        == kmlc.POSITIVE_CONTROL


def test_the_hop_door_is_imported_not_copied():
    """ДВЕРЬ ОДНА: своей копии разбора хопа у мерки нет, меряется AST.

    Разойдись копии — мерка ходила бы за ОДНОЙ формой, а перепись мерила
    население ДРУГОЙ, то есть вернулся бы предмет ADR-1288 на новом месте.
    """
    tree = _ast.parse(_TOOL.read_text(encoding="utf-8"))
    own = {n.name for n in _ast.walk(tree)
           if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))}
    assert "restore_role" not in own
    assert "_alias_hops" not in own
    assert "_argument_hops" not in own
    calls = {_ast.unparse(n.func) for n in _ast.walk(tree)
             if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Attribute)}
    assert "door.restore_role" in calls


def test_the_view_handed_to_the_hop_door_cannot_recurse():
    """Двери хопа отдаётся вид, чья `classify_role` хопа НЕ делает.

    Отдай ей мерку, ходящую за хопом, — вышла бы бесконечная рекурсия, и
    отличить её от «роль не восстановлена» было бы нечем.
    """
    view = kmlc._direct_view()
    assert view.classify_role is kmlc.classify_role_direct
    assert view.comparison_sites is kmlc.comparison_sites
    assert view.NO_COMPARISON == kmlc.NO_COMPARISON


def test_the_third_half_judges_a_provenance_found_one_hop_away():
    """Третья половина судит провенанс ОПЕРАНДА, найденного за хопом.

    Без этого она докладывала бы «сверка роли не воспроизведена» о перечне,
    чью роль ПЕРВАЯ половина только что измерила, — то есть «не измерено» у
    ИЗМЕРЕННОГО (замер 17.12: ровно 6 таких имён на живом дереве).
    """
    tree = _ast.parse(_ARGUMENT_SCENE)
    got = kmlc._hop_operands(tree, "KNOWN", {"KNOWN"})
    assert len(got) == 1
    parents, imported = kmlc._parents(tree), kmlc._imported_names(tree)
    bucket, detail = kmlc.operand_provenance(got[0], tree, parents, imported)
    assert bucket == kmlc.PARAMETER, (bucket, detail)


def test_the_third_half_invents_no_operand_without_the_hop_door(monkeypatch):
    """Обратная половина: двери нет ⇒ операндов НОЛЬ, а не выдуманный узел."""
    monkeypatch.setattr(kmlc, "hop_door", lambda *a, **k: (None, "нет соседа"))
    tree = _ast.parse(_ARGUMENT_SCENE)
    assert kmlc._hop_operands(tree, "KNOWN", {"KNOWN"}) == []


def test_the_third_half_invents_no_operand_for_a_non_positive_role():
    """И второй обратной половиной: роль не `positive_control` ⇒ операндов нет.

    Белый список операнда положительного контроля не даёт ВОВСЕ, и вернуть
    оттуда узел значило бы судить провенанс у другого класса.
    """
    tree = _ast.parse(_ALLOWLIST_SCENE)
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}) == kmlc.ALLOWLIST
    assert kmlc._hop_operands(tree, "KNOWN", {"KNOWN"}) == []


def test_the_hop_door_without_the_restore_function_is_not_measured(tmp_path,
                                                                   monkeypatch):
    """Сосед ЕСТЬ, а двери `restore_role` у него НЕТ ⇒ НЕ ИЗМЕРЕНО с причиной.

    Спроси прибор только «файл на месте?» — и он позвал бы `restore_role` у
    модуля, где её нет, то есть упал бы `AttributeError` вместо названного
    третьего исхода (инв. #17).
    """
    fake = tmp_path / "scripts" / "role_one_hop_census.py"
    fake.parent.mkdir(parents=True)
    fake.write_text("X = 1\n", encoding="utf-8")
    monkeypatch.setattr(kmlc, "_HOP_DOOR", None)
    monkeypatch.setattr(kmlc, "__file__", str(tmp_path / "scripts" / "k.py"))
    door, why = kmlc.hop_door()
    assert door is None
    assert "restore_role" in why


def test_the_alias_hop_also_carries_its_operands():
    """Операнды несёт КАЖДАЯ ветвь хопа, а не только `argument`.

    Половина починки, оставившая второй сайт, — знакомая форма: ветвь
    псевдонима молча возвращала бы роль БЕЗ узлов, и третья половина доложила
    бы «не измерено» у измеренного ровно на ней.
    """
    tree = _ast.parse(_ALIAS_SCENE)
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}) == kmlc.POSITIVE_CONTROL
    got = kmlc._hop_operands(tree, "KNOWN", {"KNOWN"})
    assert len(got) == 1


# ─────────── ПРОБА ПРИЁМКИ ADR-1289: зарегистрирована и мерит ИСХОД ──────────
def test_the_walks_one_hop_probe_is_registered_and_satisfied():
    from spa_core.monitoring import card_acceptance as ca
    name = "the_role_measure_walks_one_hop"
    assert name in ca.PROBES
    status, detail = ca.PROBES[name](None)
    assert status == ca.SATISFIED, detail
    assert "positive_control" in detail


def test_the_walks_one_hop_probe_refuses_an_argument():
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca.PROBES["the_role_measure_walks_one_hop"]("x.md")
    assert status == ca.UNMEASURED
    assert detail.strip()


def test_the_walks_one_hop_probe_fails_on_a_tree_without_the_measure(tmp_path):
    """Контроль: порвано звено «мерка есть» ⇒ критерий НЕ ВЫПОЛНЕН."""
    from spa_core.monitoring import card_acceptance as ca
    status, detail = ca._probe_the_role_measure_walks_one_hop(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED
    assert "known_member_list_census.py" in detail


def test_the_walks_one_hop_probe_fails_on_a_measure_without_the_direct_door(
        tmp_path):
    """Контроль: мерка БЕЗ прямой двери ⇒ НЕ ВЫПОЛНЕН с НАЗВАННЫМ звеном.

    Это дословно состояние чистой вершины `9ef45e38f` — проба обязана отличать
    «ось не проведена» от «мерки нет вовсе», иначе два разных мира сошлись бы в
    одном вердикте.
    """
    from spa_core.monitoring import card_acceptance as ca
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "known_member_list_census.py").write_text(
        "def classify_role(t, n, c):\n    return 'no_comparison'\n",
        encoding="utf-8")
    status, detail = ca._probe_the_role_measure_walks_one_hop(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED
    assert "classify_role_direct" in detail


_MIXED_VOTE_SCENE = '''
KNOWN = ("a", "b")
def audit(live):
    names = KNOWN
    return (set(names) - {"a"}, set(names) - live)
'''


def test_the_third_half_takes_only_the_positive_control_operand():
    """Фильтр по ГОЛОСУ значим там, где у ОДНОЙ ветви хопа голоса РАЗНЫЕ.

    Сцена РАЗЛИЧАЮЩАЯ, и это ИЗМЕРЕНО: `set(names) - {"a"}` даёт
    `unresolved_role` с операндом-узлом, `set(names) - live` — `positive_control`;
    роль перечня при этом `positive_control` (шкала предпочитает его первым).
    Возьми третья половина ОБА узла — провенанс выносился бы по неразобранной
    привязке заодно с разобранной и схлопнулся бы в «разные привязки», то есть
    ВЕРНЫЙ ответ подменился бы третьим исходом.

    Первая редакция этой проверки сцену НЕ РАЗЛИЧАЛА (белый список даёт операнд
    `None`, и фильтр по голосу был от него неотличим) — мутация фильтра ВЫЖИЛА,
    и это была дыра СЦЕНЫ, а не эквивалентность.
    """
    tree = _ast.parse(_MIXED_VOTE_SCENE)
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}) == kmlc.POSITIVE_CONTROL
    got = kmlc._hop_operands(tree, "KNOWN", {"KNOWN"})
    assert len(got) == 1, [_ast.unparse(o) for o in got]
    assert _ast.unparse(got[0]) == "live"


def test_the_third_half_is_empty_when_the_only_hop_vote_is_unresolved():
    """Обратная половина той же сцены: голос ОДИН и он НЕ РАЗОБРАН ⇒ операндов 0.

    Без неё проверка выше зелена и у половины, которая берёт просто ПЕРВЫЙ узел.
    """
    tree = _ast.parse('KNOWN = ("a", "b")\ndef audit():\n'
                      '    names = KNOWN\n    return set(names) - {"a"}\n')
    assert kmlc.classify_role(tree, "KNOWN", {"KNOWN"}) == kmlc.UNRESOLVED_ROLE
    assert kmlc._hop_operands(tree, "KNOWN", {"KNOWN"}) == []


def test_the_walks_one_hop_probe_fails_when_the_direct_door_is_not_blind(
        tmp_path):
    """Контроль: ОБЕ двери ходят за хоп ⇒ НЕ ВЫПОЛНЕН, и звено НАЗВАНО.

    Это та половина, без которой проба зелена у мерки, «видевшей» хоп всегда:
    сцены «хоп виден» прошли бы, а различить починку от её отсутствия было бы
    нечем — и перепись населения формы схлопнулась бы в ноль ПО ПОСТРОЕНИЮ.
    Сцена ВЫБРАНА ЗАМЕРОМ: прежний контроль («мерка без прямой двери») до этой
    проверки не доходит ВОВСЕ — у него раньше срабатывает звено «двери нет», и
    мутация, снявшая сравнение с прямой дверью, ВЫЖИЛА бы.
    """
    from spa_core.monitoring import card_acceptance as ca
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "known_member_list_census.py").write_text(
        "import ast, pathlib\n"
        "POSITIVE_CONTROL='positive_control'; ALLOWLIST='allowlist'\n"
        "NO_COMPARISON='no_comparison'; UNRESOLVED_ROLE='unresolved_role'\n"
        "PARAMETER='parameter'\n"
        "def _roles(tree, name):\n"
        "    src = ast.unparse(tree)\n"
        "    return ALLOWLIST if ' in names' in src else POSITIVE_CONTROL\n"
        "def classify_role(tree, name, closed, follow_hop=True):\n"
        "    return _roles(tree, name)\n"
        "def classify_role_direct(tree, name, closed):\n"
        "    return _roles(tree, name)\n"          # ← НЕ СЛЕПА: та же мерка
        "def hop_door(rel=None):\n    return object(), ''\n"
        "def _hop_operands(tree, name, closed):\n    return []\n"
        "def measure_surface(root):\n    return [], []\n"
        "def operand_provenance(op, tree, parents, imported):\n"
        "    return PARAMETER, ''\n",
        encoding="utf-8")
    status, detail = ca._probe_the_role_measure_walks_one_hop(
        None, repo_root=str(tmp_path))
    assert status == ca.NOT_SATISFIED, detail
    assert "ПРЯМАЯ дверь" in detail
