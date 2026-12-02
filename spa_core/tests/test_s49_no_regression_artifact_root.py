"""Контроль ADR-1172: запись прогона §49 `No regression` читается в КАТАЛОГЕ ЧИСЕЛ.

Предмет — замер цикла #1323 на живом приказе владельца
`inbox-task-portfolio-cio-dynamic-capital-alloc` (§49, тринадцать критериев).

**Что было.** У пробы `no_regression_tests_pass` вход дерева был РОВНО ОДИН
(`repo_root`), и он отвечал на два разных вопроса сразу: где пересчитать
НАСЕЛЕНИЕ тестов (дерево кода) и где прочитать ЗАПИСЬ прогона (наблюдение,
живущее в `data/`). Из тринадцати проб §49 так была устроена ровно эта —
остальные двенадцать принимают `data_dir` (замер #1323).

Цена измерена: `docs/ORCHESTRATOR_PROTOCOL.md` требует снимать сводку из
одноразового worktree, в worktree `data/` пуст по построению (канон в git
заморожен, `.claude/rules/deployment.md` п. 4), и проба честно отвечала
«отчёта переписи нет … исход тестов не наблюдён» — **о worktree, а не о
системе**. ИТОГ при этом числил такой ответ классом `по существу`, то есть
долгом критерия. Ось ADR-810, написанная ровно против этого прочтения,
спрашивает «дошли ли ВСЕ ОБЪЯВЛЕННЫЕ входы» — а объявленный был один, и ось
оказалась слепа к пробе, для которой её завели.

Замер того же дня, тот же worktree, тот же `--data-dir <прод>/data`:
«отчёта переписи нет» ДО правки против «запись прогона старше предела: 970.0ч
при пределе 192ч» ПОСЛЕ. Вердикт остался `unmeasured`, но стал утверждением о
мире и назвал производителя, который молчит с 23.10.

Каждый тест ниже — положительный контроль на конкретный способ соврать
(`.claude/rules/deployment.md`, «Проверка сторожа сторожей»), и сцены
отвечают ПРОТИВОПОЛОЖНО по той оси, которую правка двигает: мутация «читать
запись в дереве кода» обязана краснеть.

Население класса («проба §49 без входа `data_dir`») держит ОДИН храповик —
`test_s49_unmeasured_is_classed.py::
test_the_live_order_has_no_probe_left_unreachable_by_data_dir`. Второй копии
правила здесь нет намеренно (ADR-220): две копии расходятся молча.

Литеральных дат и номеров процессов в файле нет: ни одна сцена до проверки
возраста не доходит, и заводить понятие свежести фикстурой значило бы
поставить бомбу на пустом месте.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

from spa_core.monitoring import card_acceptance as ca
from spa_core.monitoring import no_regression_census as census

PROBE = "no_regression_tests_pass"

#: Причина, которую может вернуть ТОЛЬКО запись, прочитанная сценой: прибор
#: переносит её дословно. Строка-метка дешевле любого «похоже на наш файл».
SCENE_REASON = "СЦЕНА-МЕТКА: эту причину мог принести только файл сцены"


def _numbers_dir(tmp_path, reason: str = SCENE_REASON) -> str:
    """Каталог ЧИСЕЛ сцены с записью прогона, которая НИЧЕГО не измерила."""
    numbers = tmp_path / "numbers"
    numbers.mkdir()
    (numbers / os.path.basename(census.REPORT_REL)).write_text(
        json.dumps({"measured": False, "reason": reason}), encoding="utf-8")
    return str(numbers)


def _code_tree(tmp_path) -> str:
    """Дерево КОДА сцены: `data/` в нём есть и он ПУСТ — как в worktree."""
    tree = tmp_path / "tree"
    (tree / "data").mkdir(parents=True)
    return str(tree)


def test_the_record_is_read_in_the_named_numbers_dir(tmp_path):
    """Названный `data_dir` ДОХОДИТ: вердикт несёт причину из файла сцены.

    Половина, которой не было: до ADR-1172 этот вызов читал `<дерево кода>/data`
    и отвечал «отчёта нет», то есть о дереве, которого сцена не называла.
    """
    verdict, why = ca.PROBES[PROBE](
        None, repo_root=_code_tree(tmp_path), data_dir=_numbers_dir(tmp_path))
    assert verdict == ca.UNMEASURED, (verdict, why)
    assert SCENE_REASON in why, why


def test_without_the_input_the_default_stays_the_code_tree(tmp_path):
    """Обратная половина: входа нет ⇒ умолчание прежнее, и путь НАЗВАН.

    Боевой путь (прод-дерево, где `data/` живой) правкой не сдвинут ни на один
    вызов — иначе «починка» меняла бы ответ там, где он был верен.
    """
    tree = _code_tree(tmp_path)
    _numbers_dir(tmp_path)          # рядом ЕСТЬ каталог чисел, и он НЕ назван
    verdict, why = ca.PROBES[PROBE](None, repo_root=tree)
    assert verdict == ca.UNMEASURED, (verdict, why)
    assert SCENE_REASON not in why, "безымянный каталог чисел прочитан — выбор угадан"
    assert os.path.join(tree, "data") in why, why


def test_both_roots_are_printed_and_the_choice_is_named(tmp_path):
    """Выбор корня ПЕЧАТАЕТСЯ: молча подставленное умолчание хуже ошибки.

    Читатель сводки обязан узнать, о чьей записи ему ответили: сборный замер
    («поверхности из worktree, артефакты из прод-дерева») описывает дерево,
    которого не существует, и без печати выбора эта строка недоказуема.
    """
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    _, named = ca.PROBES[PROBE](None, repo_root=tree, data_dir=numbers)
    _, default = ca.PROBES[PROBE](None, repo_root=tree)
    assert tree in named and numbers in named, named
    assert "НАЗВАН входом `--data-dir`" in named, named
    assert "умолчание" in default, default
    assert named != default, "два разных выбора напечатаны одинаково"


def test_an_injected_record_says_the_numbers_dir_was_not_read(tmp_path):
    """Третий вход (`report`) — третий ответ: артефакт не читался ВОВСЕ.

    «Не читался» и «прочитан и пуст» обязаны быть различимы (инв. #17): иначе
    контроль, подающий запись прямо, молча подтверждал бы дверь, которой не
    пользовался.
    """
    verdict, why = ca.PROBES[PROBE](
        None, repo_root=_code_tree(tmp_path), data_dir=_numbers_dir(tmp_path),
        report={"measured": False, "reason": "подана входом"})
    assert verdict == ca.UNMEASURED, (verdict, why)
    assert "каталог чисел не читался" in why, why
    assert SCENE_REASON not in why, why


def test_a_record_declared_outside_data_refuses_instead_of_guessing(
        tmp_path, monkeypatch):
    """Производитель объявил запись НЕ в `data/` ⇒ ОТКАЗ с причиной, не догадка.

    Лист имени берётся у производителя (`census.REPORT_REL`), и если он уедет
    в подкаталог, `basename` молча склеил бы чужой путь. Третий исход назван
    вслух; «записи нет» здесь было бы выдачей неизмеренного за ответ.
    """
    monkeypatch.setattr(census, "REPORT_REL", os.path.join("artifacts", "nr.json"))
    verdict, why = ca.PROBES[PROBE](
        None, repo_root=_code_tree(tmp_path), data_dir=_numbers_dir(tmp_path))
    assert verdict == ca.UNMEASURED, (verdict, why)
    assert "НЕ ИЗВЕСТНО" in why, why
    assert "artifacts" in why, why


def test_the_probe_declares_both_tree_inputs_to_its_reader():
    """Проводка: читатель сводки обязан УВИДЕТЬ оба входа.

    Вход, принятый пробой и не объявленный читателю, — ровно «половина
    инъекции»: сводка напечатала бы «дошло: repo_root» о вердикте, снятом по
    названному каталогу чисел.
    """
    assert ca.probe_tree_inputs(PROBE) == ("repo_root", "data_dir")


# --------------------------------------------------------------------------
# Каждая ветка «НЕ ИЗМЕРЕНО» после выбора корней обязана их НАЗВАТЬ.
#
# Без этих сцен утверждение «выбор печатается» держалось бы на одной ветке из
# шести, а мутация «убрать корни из остальных» выжила бы молча. Проверяется
# ПОВЕДЕНИЕМ, а не формой возврата: форма меняется, вопрос — нет.
# --------------------------------------------------------------------------

def _roots_named(why: str, tree: str, numbers: str) -> bool:
    return tree in why and numbers in why


def _write_record(numbers: str, payload: dict) -> None:
    """Положить запись прогона в каталог ЧИСЕЛ сцены.

    Сцены ниже НЕ подают `report=` входом намеренно: при поданной записи каталог
    чисел не читается вовсе, и тогда проба верно отвечает «каталог чисел не
    читался» — утверждение «корни названы» на такой сцене проверяло бы не ту
    дверь. Первая редакция этих пяти сцен ошибалась ровно так, и ошибку нашёл
    прогон, а не рассуждение.
    """
    path = os.path.join(numbers, os.path.basename(census.REPORT_REL))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(payload))


def test_a_record_that_measured_nothing_still_names_the_roots(tmp_path):
    """«Перепись не измерила» — ответ о ПРОЧИТАННОМ файле, и чей он, важно."""
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    verdict, why = ca.PROBES[PROBE](None, repo_root=tree, data_dir=numbers)
    assert verdict == ca.UNMEASURED
    assert _roots_named(why, tree, numbers), why


def test_an_unreadable_timestamp_still_names_the_roots(tmp_path):
    """Возраст НЕ ИЗМЕРЕН — но сказать, у какой записи его не измерили, надо."""
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    _write_record(numbers, {"measured": True, "generated_at": "позавчера"})
    verdict, why = ca.PROBES[PROBE](None, repo_root=tree, data_dir=numbers)
    assert verdict == ca.UNMEASURED
    assert "возраст записи НЕ ИЗМЕРЕН" in why, why
    assert _roots_named(why, tree, numbers), why


#: Якорь момента ОБЯЗАН стоять в самой сцене, а не в помощнике: сторож
#: претензии `injected-clock` (`test_injected_clock_claim.py`) прослеживает
#: литерал → привязку → вызов, получивший её аргументом, и за `return` из
#: помощника пройти не может ПО ПОСТРОЕНИЮ. Первая редакция этого файла
#: прятала якорь в `_scene_now()`, и сторож честно ответил «пометка не
#: подтверждается кодом» — он был прав, а претензия была пустой.
#:
#: Обе стороны сравнения закреплены входами: `now` передаётся пробе, отметка
#: записи СЧИТАЕТСЯ от него же; стенных часов сцены не касаются.


def _fresh(now, **extra) -> dict:
    base = {"measured": True,
            "generated_at": (now - timedelta(hours=1)).isoformat()}
    base.update(extra)
    return base


def test_a_stale_record_names_the_roots(tmp_path):
    """Ветка, которая срабатывает на живом приказе СЕГОДНЯ (запись от 23.10)."""
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    # FROZEN-DATE-OK: injected-clock — момент передаётся пробе входом `now`
    now = datetime(2000, 1, 1, tzinfo=timezone.utc)
    stamp = (now - timedelta(hours=ca._NO_REGRESSION_MAX_AGE_H + 1)).isoformat()
    _write_record(numbers, {"measured": True, "generated_at": stamp})
    verdict, why = ca.PROBES[PROBE](None, now=now, repo_root=tree,
                                    data_dir=numbers)
    assert verdict == ca.UNMEASURED
    assert "старше предела" in why, why
    assert _roots_named(why, tree, numbers), why


def test_an_unparsed_population_names_the_roots(tmp_path, monkeypatch):
    """Население живого дерева не разобрано — и оба корня при ответе."""
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    # FROZEN-DATE-OK: injected-clock — момент передаётся пробе входом `now`
    now = datetime(2000, 1, 1, tzinfo=timezone.utc)
    _write_record(numbers, _fresh(now))

    def _boom(_root):
        raise RuntimeError("дерево не читается")

    monkeypatch.setattr(census, "population", _boom)
    verdict, why = ca.PROBES[PROBE](None, now=now, repo_root=tree,
                                    data_dir=numbers)
    assert verdict == ca.UNMEASURED
    assert "население живого дерева не разобрано" in why, why
    assert _roots_named(why, tree, numbers), why


def test_a_file_of_unknown_belonging_names_the_roots(tmp_path, monkeypatch):
    """Файл, чья принадлежность НЕИЗВЕСТНА, — третий исход, и корни при нём."""
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    # FROZEN-DATE-OK: injected-clock — момент передаётся пробе входом `now`
    now = datetime(2000, 1, 1, tzinfo=timezone.utc)
    _write_record(numbers, _fresh(now))
    monkeypatch.setattr(census, "population",
                        lambda _root: {"unparsed": [{"file": "t.py"}],
                                       "surfaces": {}})
    verdict, why = ca.PROBES[PROBE](None, now=now, repo_root=tree,
                                    data_dir=numbers)
    assert verdict == ca.UNMEASURED
    assert "НЕИЗВЕСТНА" in why, why
    assert _roots_named(why, tree, numbers), why


def test_diverged_surfaces_name_the_roots(tmp_path, monkeypatch):
    """Отчёт о ДРУГИХ поверхностях — ответ сразу о двух разных деревьях."""
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    # FROZEN-DATE-OK: injected-clock — момент передаётся пробе входом `now`
    now = datetime(2000, 1, 1, tzinfo=timezone.utc)
    _write_record(numbers, _fresh(now, surfaces={"security": {}}))
    monkeypatch.setattr(census, "population",
                        lambda _root: {"unparsed": [],
                                       "surfaces": {"risk": {"files": ["a.py"]}}})
    verdict, why = ca.PROBES[PROBE](None, now=now, repo_root=tree,
                                    data_dir=numbers)
    assert verdict == ca.UNMEASURED
    assert "разошлись с объявленными" in why, why
    assert _roots_named(why, tree, numbers), why


def test_an_empty_surface_names_the_roots(tmp_path, monkeypatch):
    """Сторож без населения зелен по построению — и эта зелень тоже адресуется."""
    tree, numbers = _code_tree(tmp_path), _numbers_dir(tmp_path)
    # FROZEN-DATE-OK: injected-clock — момент передаётся пробе входом `now`
    now = datetime(2000, 1, 1, tzinfo=timezone.utc)
    _write_record(numbers, _fresh(now, surfaces={"risk": {"files_passed": []}}))
    monkeypatch.setattr(census, "population",
                        lambda _root: {"unparsed": [],
                                       "surfaces": {"risk": {"files": []}}})
    verdict, why = ca.PROBES[PROBE](None, now=now, repo_root=tree,
                                    data_dir=numbers)
    assert verdict == ca.UNMEASURED
    assert "ПУСТО" in why, why
    assert _roots_named(why, tree, numbers), why
