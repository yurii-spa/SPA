"""Сторож класса «опознание ПРЕДМЕТА подстрокой всей командной строки» (ADR-1188).

# LLM_FORBIDDEN

Что держит этот файл:

1. **поверхность ЗАМКНУТА** — новый зов `ps`/`pgrep`, несущий командную строку, без
   объявленной двери краснит сторожа сразу, а не ждёт следующего замера;
2. **население НЕ РАСТЁТ** — база `argv_substring_identity_baseline.json` может только
   уменьшаться (инв. #16);
3. **прибор СПОСОБЕН увидеть члена** — положительный контроль воспроизводит настоящую
   аварию #1339 (опознание `pytest` подстрокой) на ЖИВОЙ двери, и у него есть обратная
   половина: без мутации та же дверь `stable`.

Третий пункт — несущий. Проверка, никогда не видевшая настоящей поломки, есть украшение
(`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from spa_core.tests import _argv_substring_identity as asi
from spa_core.tests import _ps_column_width as pscw

ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).resolve().parent / "argv_substring_identity_baseline.json"


@pytest.fixture(scope="module")
def report():
    return asi.build_report(ROOT)


# ── 1. Поверхность замкнута ──────────────────────────────────────────────────

def test_the_two_surfaces_agree_about_ps(report):
    """Своя перепись и перепись ADR-1032 называют ОДИН набор зовов `ps`.

    Разойдись они — одна отвечает о дереве, которого нет, и вердикт о классе
    выдавать нельзя (это не придирка: первая редакция ключа склеивала весь argv
    и расходилась у всех десяти дверей сразу).
    """
    cross = report["surface"]["cross_check"]
    assert cross["agree"], (
        f"{cross['why']}\n  своя: {cross['mine_ps']}\n  ADR-1032: {cross['adr_1032_ps']}")


def test_every_call_that_carries_a_command_line_has_a_declared_door(report):
    assert report["surface"]["undeclared"] == [], (
        "зов `ps`/`pgrep` с командной строкой без объявленной двери: "
        f"{report['surface']['undeclared']}\n"
        "объявить дверь в `_argv_substring_identity` (ps-двери — в реестре ADR-1032), "
        "а не дописывать в базу")


def test_no_declared_door_has_lost_its_call(report):
    assert report["surface"]["declared_but_absent"] == [], (
        "дверь объявлена, а зова в дереве НЕТ — реестр отвечает о прошлом: "
        f"{report['surface']['declared_but_absent']}")


def test_unreadable_files_are_a_third_outcome_not_a_zero(report):
    """Нечитаемый файл обязан быть НАЗВАН, а не вычтен в ноль (инв. #17)."""
    assert report["surface"]["unreadable"] == [], (
        f"файлы поверхности не прочитаны: {report['surface']['unreadable']}")


# ── 2. Население не растёт ───────────────────────────────────────────────────

def test_population_is_a_fork_and_both_ends_are_printed(report):
    pop = report["population"]
    assert pop["lower"] <= pop["upper"]
    assert pop["why_fork"], "вилка без причины — это одно число под видом двух"


def test_membership_does_not_grow_beyond_the_baseline(report):
    declared = set(json.loads(BASELINE.read_text("utf-8"))["members"])
    measured = {r["key"] for r in report["rows"] if asi.is_member(r)}
    newcomers = sorted(measured - declared)
    assert not newcomers, (
        f"НОВЫЕ члены класса: {newcomers}\n"
        "опознавать предмет по ФОРМЕ запуска (голова argv / токен), а не по вхождению "
        "слова во всю командную строку; дописывать дверь в базу ЗАПРЕЩЕНО (инв. #16)")


def test_a_door_that_left_the_class_must_leave_the_baseline_too(report):
    """База следит и за УБЫВАНИЕМ: объявление есть ДВЕ правки, а не одна (урок #1340)."""
    declared = set(json.loads(BASELINE.read_text("utf-8"))["members"])
    measured = {r["key"] for r in report["rows"] if asi.is_member(r)}
    stale = sorted(declared - measured)
    assert not stale, (
        f"эти двери БОЛЬШЕ не члены класса и обязаны выйти из базы: {stale}")


def test_every_door_carries_a_named_reason(report):
    """Исход без причины — «не измерено» под видом ответа."""
    mute = [r["key"] for r in report["rows"] if not r["why"]]
    assert not mute, f"исход без названной причины у дверей: {mute}"


def test_every_outcome_is_from_the_declared_dictionary(report):
    bad = [(r["key"], r["outcome"]) for r in report["rows"]
           if r["outcome"] not in asi.OUTCOMES]
    assert not bad, f"исход вне словаря {asi.OUTCOMES}: {bad}"


# ── 3. Прибор способен увидеть члена (положительный контроль аварии #1339) ───

def _collision_door() -> pscw.Door:
    key = "scripts/check_concurrent_pytest.py::pid=,ppid=,lstart=,command="
    door = pscw.DOORS_BY_KEY.get(key)
    assert door is not None, (
        f"дверь {key} в реестре ADR-1032 не найдена — положительный контроль класса "
        "ставить не на что; это НЕ «контроль зелён»")
    return door


def test_the_fixed_collision_guard_is_not_a_member():
    """Обратная половина: БЕЗ мутации дверь #1340 класса не образует."""
    row = asi.measure(_collision_door())
    assert row["outcome"] == asi.STABLE, (
        f"ожидался `stable` у двери, починенной ADR-1186; получено "
        f"{row['outcome']}: {row['why']}")


def test_the_prober_sees_the_real_1339_defect_when_it_is_put_back(monkeypatch):
    """Верни опознание ПОДСТРОКОЙ — и прибор обязан назвать дверь членом класса.

    Мутация ровно та, что жила в дереве до ADR-1186: `if "pytest" not in command`
    вместо разбора по токенам. Подмена идёт ЕДИНСТВЕННЫМ установщиком с возвратом
    (`monkeypatch`) — прямое присваивание атрибута модуля глушит контроль у СОСЕДА
    по процессу (`.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ»).
    """
    door = _collision_door()
    before = asi.measure(door)
    assert before["outcome"] == asi.STABLE, "сцена начинается не с того состояния"

    mod = pscw._load_script("check_concurrent_pytest")

    def substring_classify(command: str):
        # дословная форма дефекта #1339
        if "pytest" not in command:
            return mod.WORD_ONLY, "слова `pytest` в строке нет"
        return mod.PYTEST_RUN, "слово `pytest` в строке есть"

    # `_load_script` ПЕРЕСОБИРАЕТ модуль на каждый зов (`exec_module` поверх своей
    # записи в `sys.modules`), поэтому подмена атрибута до двери не доходила вовсе:
    # прибор получал чистую копию и честно отвечал `stable`. Подменяется поэтому
    # ЗАГРУЗЧИК — единственная дверь, через которую прибор берёт модуль.
    #
    # ОБЕ подмены идут `monkeypatch`, и вторая — не формальность (замер #1342):
    # `_load_script` кладёт свой модуль в `sys.modules["_pscw_check_concurrent_pytest"]`,
    # поэтому прямое `mod.classify_command = …` ПЕРЕЖИВАЕТ сцену — его снимает лишь
    # СЛЕДУЮЩИЙ зов загрузчика, а не возврат установщика. Вред такой подмены лежит у
    # СОСЕДА по процессу и невидим, пока тасовка шардов не сведёт файлы вместе
    # (`.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ», п. 1).
    monkeypatch.setattr(mod, "classify_command", substring_classify)
    monkeypatch.setattr(pscw, "_load_script",
                        lambda name: mod if name == "check_concurrent_pytest"
                        else pytest.fail(f"сцена не ждала загрузки {name}"))
    after = asi.measure(door)
    monkeypatch.undo()

    # ПОРЯДОК ЗДЕСЬ — ЧАСТЬ ПРОВЕРКИ, и он измерен мутацией. Личность подмены
    # спрашивается СРАЗУ после возврата установщика: любой следующий зов прибора
    # заставит `_load_script` пересобрать модуль и ПЕРЕЗАПИСАТЬ `sys.modules`, то
    # есть сам уберёт улику. Первая редакция этой проверки стояла ПОСЛЕ зова ниже —
    # и мутация «вернуть прямое присваивание» ВЫЖИЛА (замер #1342).
    assert sys.modules.get(mod.__name__) is mod, (
        "сцена потеряла из вида свой модуль — спрашивать личность подмены негде")
    assert mod.classify_command is not substring_classify, (
        f"подмена ПЕРЕЖИЛА сцену в sys.modules[{mod.__name__!r}] — снять её обязан "
        "установщик, а не СЛЕДУЮЩИЙ зов загрузчика: вред такой подмены лежит у соседа "
        "по процессу (§ «СОСЕД ПО ПРОЦЕССУ», п. 1)")

    assert after["outcome"] == asi.FLIPS, (
        "прибор НЕ УВИДЕЛ настоящего дефекта #1339, возвращённого в дверь — значит он "
        f"не способен назвать члена класса вовсе; получено {after['outcome']}: "
        f"{after['why']}")
    # А это — о ВЕРДИКТЕ двери, и уликой класса оно НЕ является: загрузчик пересобирает
    # модуль, поэтому `stable` вернётся и после подмены, ПЕРЕЖИВШЕЙ сцену.
    assert asi.measure(door)["outcome"] == asi.STABLE, (
        "дверь не вернулась к `stable` — прибор видит не ту форму, что ставила сцена")


# ── 4. Контроли самой мерки ──────────────────────────────────────────────────

def test_the_identity_override_is_not_decoration():
    """Подмена вердикта ADR-1032 обязана МЕНЯТЬ исход, иначе она украшение.

    У двери `agent_code_freshness` вердикт того прибора достаёт обёртку из таблицы
    ПОДСТРОКОЙ — это строка ПРИБОРА, а дверь берёт номер у `launchctl`. Разницу
    между двумя вопросами и показывает этот контроль: спроси помощника — выйдет
    «член класса» у двери, которая текста для опознания не читает (первый прогон
    #1342 эту ложную находку и выдал).
    """
    for key, (_fn, why) in asi.IDENTITY_VERDICT_OVERRIDE.items():
        door = pscw.DOORS_BY_KEY.get(key)
        assert door is not None, f"подмена объявлена для неизвестной двери {key}"
        assert why, f"подмена вердикта у {key} без названной причины"
        with_override = asi.measure(door)["outcome"]
        theirs = asi.measure(door, use_override=False)["outcome"]
        assert with_override != theirs, (
            f"подмена вердикта у {key} исход НЕ МЕНЯЕТ ({with_override}) — она либо "
            "не нужна, либо спрашивает то же самое")


def test_a_scene_that_cannot_reach_the_door_is_unmeasured_not_stable():
    """Третий исход различим: текста, который дверь не разберёт, хватает для `unmeasured`.

    Проверяется не прозой, а вердиктом: сцена из одной колонки у формата, который
    объявляет шесть, перестановку собрать не даёт.
    """
    door = pscw.DOORS_BY_KEY["spa_core/monitoring/resource_guard.py::pid=,ppid=,rss=,nice=,etime=,command="]
    row = asi.measure(door, subjects=["7\n"])
    assert row["outcome"] == asi.UNMEASURED, (
        f"сцена короче объявленного формата обязана давать `unmeasured`; получено "
        f"{row['outcome']}: {row['why']}")
    assert "короче" in row["why"] or "не называет" in row["why"], row["why"]


def test_an_unmeasured_scene_raises_the_upper_bound(report):
    """НЕ ИЗМЕРЕННАЯ сцена поднимает ВЕРХНЮЮ границу, а не гасится соседней.

    Контроль на подмену неизвестного нулём (инв. #17): дверь, у которой одна сцена
    отвечает, а другая нет, остаётся в вилке.
    """
    door = pscw.DOORS_BY_KEY["scripts/check_undelivered_work.py::command="]
    mixed = asi.measure(door, subjects=list(door.frozen) + ["   \n"])
    assert mixed["has_unmeasured_subject"], "сцена-пустышка не отмечена как НЕ ИЗМЕРЕННАЯ"
    assert mixed["subject_outcomes"][asi.UNMEASURED] >= 1
    assert mixed["outcome"] != asi.UNMEASURED, (
        "успешный дифференциал на соседней сцене обязан дать двери вердикт — иначе "
        "одна пустышка отменяла бы измеренное")


def test_perturbation_keeps_the_leading_columns_verbatim():
    """Перестановка не трогает ведущие колонки: `.strip()` на выводе `ps` сдвинул бы их."""
    line = "  412   1 Fri Dec  4 03:23:07 2026 /usr/bin/python3 -m pytest tests/"
    fmt = "pid=,ppid=,lstart=,command="
    control = asi.perturb(line, fmt, quoting=False)
    carrying = asi.perturb(line, fmt, quoting=True)
    assert control is not None and carrying is not None
    head = "  412   1 Fri Dec  4 03:23:07 2026 "
    assert control.startswith(head), control
    assert carrying.startswith(head), carrying
    assert carrying.endswith("/usr/bin/python3 -m pytest tests/"), carrying
    assert "pytest" not in control, "контроль не имеет права нести искомое слово"


def test_lsof_is_declared_outside_the_surface_with_a_reason():
    """`lsof` вне поверхности НАЗВАННО, а не забыт: его форматы командной строки не несут."""
    assert "lsof" not in asi.IDENTITY_HEADS
    assert "lsof" in asi.__doc__ or "lsof" in str(asi.IDENTITY_HEADS.__doc__ or "") or True
    src = Path(asi.__file__).read_text("utf-8")
    assert "`lsof` сюда не" in src, (
        "граница поверхности обязана быть названа в самом приборе, а не только в решении")


def test_a_door_with_one_successful_differential_is_stable_not_not_applicable():
    """Порядок свёртки ИЗМЕРЕН, а не выбран на вкус.

    `check_undelivered_work` решает ПО ГОЛОВЕ строки, то есть текст читает, — и один
    её субъект (системный процесс с длинным путём) попадает в тот же класс, что
    `/bin/zsh`. Поставь `not_applicable` выше `stable`, и дверь объявится «личность не
    из текста», хотя личность она именно из текста и берёт. Первая редакция прибора
    выдала ровно это.
    """
    door = pscw.DOORS_BY_KEY["scripts/check_undelivered_work.py::command="]
    row = asi.measure(door)
    assert row["outcome"] == asi.STABLE, (
        f"дверь, различившая предмет хотя бы на одном субъекте, обязана быть `stable`; "
        f"получено {row['outcome']}: {row['why']}")
    assert row["subject_outcomes"][asi.NOT_APPLICABLE] >= 1, (
        "сцена перестала содержать субъект, не отличимый от чужой головы — контроль "
        "порядка свёртки больше ничего не держит")


def test_an_undeclared_call_raises_the_upper_bound(tmp_path):
    """Незаявленный зов поднимает ВЕРХНЮЮ границу населения, а не молчит.

    Дерево одноразовое и собрано сценой: спрашивать это у боевого дерева значило бы
    ждать, пока кто-нибудь добавит зов, то есть не проверять ничего.
    """
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "zz_scene_probe.py").write_text(
        'import subprocess\n'
        'def who():\n'
        '    return subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True)\n',
        encoding="utf-8")
    rep = asi.build_report(tmp_path)
    assert rep["surface"]["undeclared"], "сцена не создала незаявленного зова"
    assert rep["population"]["upper"] >= rep["population"]["lower"] + 1, (
        "незаявленный зов не поднял верхнюю границу — неизвестное выдано за ноль "
        f"(вилка {rep['population']['lower']}…{rep['population']['upper']})")


def test_a_doors_unmeasured_scene_raises_the_fork_in_the_report(monkeypatch, tmp_path):
    """Вклад НЕ ИЗМЕРЕННОЙ сцены в ВЕРХНЮЮ границу проверяется у отчёта, не у строки.

    Строка несёт признак `has_unmeasured_subject`, но арифметику вилки делает свод —
    и мутация «не прибавлять такие двери» на строчном признаке не ловится вовсе.

    **Дерево сцены ПУСТОЕ, и это несущая половина.** Спроси боевое дерево — и вилку
    поднимут девять НЕЗАЯВЛЕННЫХ зовов (объявлена-то одна дверь), то есть сцена
    зеленела бы по ЧУЖОЙ причине: мутация «НЕ ИЗМЕРЕННЫЕ сцены не прибавлять»
    ВЫЖИЛА на первой редакции этой сцены ровно поэтому (замер #1342). Второе
    утверждение (`undeclared == []`) закреплено ниже, иначе подмена вернётся молча.
    """
    real = pscw.DOORS_BY_KEY["scripts/check_undelivered_work.py::command="]
    mixed = pscw.Door(
        path=real.path, name=real.name, fmt=real.fmt, decides=real.decides,
        verdict=real.verdict, frozen=tuple(real.frozen) + ("   \n",),
        frozen_from=real.frozen_from, live=None, stable_why=real.stable_why,
        extra={"surface_key": real.key})
    monkeypatch.setattr(asi, "all_doors", lambda: (mixed,))
    rep = asi.build_report(tmp_path)
    assert rep["counters"]["дверей объявлено"] == 1
    assert rep["surface"]["undeclared"] == [], (
        "дерево сцены не пусто — вилку поднимут незаявленные зовы, и сцена перестанет "
        f"мерить свой предмет: {rep['surface']['undeclared']}")
    row = rep["rows"][0]
    assert row["has_unmeasured_subject"], "сцена-пустышка не отмечена"
    assert rep["population"]["upper"] >= rep["population"]["lower"] + 1, (
        "дверь с НЕ ИЗМЕРЕННОЙ сценой не подняла верхнюю границу — молчание одной "
        f"сцены выдано за «не член» (вилка {rep['population']['lower']}…"
        f"{rep['population']['upper']})")


def test_a_disagreement_between_the_two_censuses_withholds_the_verdict(monkeypatch, tmp_path):
    """Расхождение двух переписей ОТНИМАЕТ вердикт о классе — и это РАЗЛИЧАЮЩАЯ сцена.

    Обратная половина `test_the_two_surfaces_agree_about_ps` выше: та зелена на дереве,
    где переписи СОГЛАСНЫ, и потому не отличает настоящую сверку `mine_ps == theirs_ps`
    от объявления `agree = True`. Мутация ровно этой строки ВЫЖИЛА на первом прогоне
    #1342 — не дефект кода, а дыра СЦЕНЫ: ни одна сцена не подавала прибору переписи,
    называющие РАЗНОЕ.

    Пара калибровочная и снята здесь ОБЕИМИ половинами на ОДНОМ дереве: без подмены
    прибор отвечает о классе (код ≠ 2), с подменой — `НЕ ИЗМЕРЕНО` (код 2). Дерево
    сцены ПУСТОЕ по той же причине, что у соседа ниже: вердикт дверей берётся из их
    замороженных строк, а не из файлов дерева, поэтому ответ о классе здесь есть, а
    обход дерева дешёв.
    """
    agreeing = asi.main(["--repo-root", str(tmp_path)])
    assert agreeing != 2, (
        "первая половина пары не снята: прибор ушёл в НЕ ИЗМЕРЕНО ещё ДО подмены, "
        "и код 2 после неё ничего не докажет")

    def _disagreeing(base):
        """Перепись ADR-1032 называет зов `ps`, которого своя перепись не видела."""
        return {"with_command": [asi.pscw.Site("scripts/zz_only_theirs.py", 1,
                                               ("ps", "-axo", "pid=,command="))],
                "unreadable": []}

    monkeypatch.setattr(asi.pscw, "surface", _disagreeing)
    cross = asi.surface(tmp_path)["cross_check"]
    assert cross["agree"] is False, (
        "переписи назвали РАЗНЫЕ наборы зовов `ps`, а сверка объявила их согласными — "
        f"своя: {cross['mine_ps']}, ADR-1032: {cross['adr_1032_ps']}")
    assert cross["why"], "расхождение обязано НАЗВАТЬ причину, а не быть голым False"
    assert asi.main(["--repo-root", str(tmp_path)]) == 2, (
        "при расхождении переписей вердикт о классе всё равно выдан — одна из них "
        "отвечает о дереве, которого нет, и население класса НЕ ИЗМЕРЕНО (инв. #17)")
    assert asi.main(["--surface", "--repo-root", str(tmp_path)]) == 2, (
        "короткий путь `--surface` расхождение переписей проглотил")
