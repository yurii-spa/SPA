"""Адресат §49 у критериев, чью МЕРУ выключили вместе со службой (цикл #1341).

КАЖДЫЙ тест — положительный контроль измеренной дыры **2026-12-04**. Сводка §49
приказа владельца «Portfolio CIO» давала `ВЫПОЛНЕНО 1 · НЕ ВЫПОЛНЕНО 8 ·
НЕ ИЗМЕРЕНО 4`, и у ВСЕХ 13 строк адресат был `NONE`, то есть «адресат НЕ НАЗВАН
ни одной карточкой». Между тем у четырёх `НЕ ИЗМЕРЕНО` причина РОВНО одна и она
не агентская: объявленный производитель их артефактов —
`com.spa.decision_loop` — вне флота с 29.10, а загрузка службы есть действие
ВЛАДЕЛЬЦА (`.claude/rules/deployment.md` п. 6, предмет №3 границы ADR-285).
Карточка владельца об этом стои́т открытой с 25.11 и говорила это ПРОЗОЙ —
а `s49_verdict_addressee` прозу не читает НАМЕРЕННО (подстрочный поиск был бы
догадкой, ADR-333). Значит связи не было ни в одном поле, и её отсутствие было
неотличимо от «адресата нет».

Цена этой неразличимости измерена на живом примере в тот же день: карточка
`inbox-artefakt-no-regression-nikto-ne-perepisyv` открывается словами
«Автоматического зова нет, и это главное, чего карточка требует» — и зов ЕСТЬ с
ADR-790 (`findings_bridge.NO_REGRESSION_PRODUCER`). Цикл #1341 потратил часть
такта на поиск работы, которой нет, потому что рычаг владельца читался как долг
агента.

Сцена доставленного состояния — настоящий крошечный git-репозиторий (ветка
объявлена ВХОДОМ, `git init -b`: без этого вердикт зависел бы от
`init.defaultBranch` ХОСТА — `.claude/rules/deployment.md`, § GIT-ОКРУЖЕНИЕ).
Живость флота у всех тестов ниже — ВХОД (`loaded=`), а не свойство машины
прогона: спроси её у настоящего `launchctl`, и вердикт зависел бы от того, что
владелец сделал минуту назад (§ ЛИЧНОСТЬ ПРОЦЕССА того же правила).

Литеральных дат в файле нет вовсе — от календаря модуль не зависит ни веткой.

## Чего эти тесты НЕ утверждают (назвать слепоту — часть замера)

* **Что привязка ПРАВДИВА по смыслу.** Прибор читает поле, а не текст карточки;
  здесь проверяется, что объявленное population-но корректно, доставлено и
  опирается на выключенную службу — но не то, что владелец согласен.
* **Что объявленный набор ПОЛОН.** Потолок «не вся популяция» (ниже) ловит
  превращение привязки в индульгенцию, но точного равенства «объявлено ==
  неизмеримо из-за рубильника» он не меряет: вердикты `НЕ ИЗМЕРЕНО` снимаются
  по живому `data/`, которого у теста нет по построению. Это ПОТОЛОК, и он
  назван потолком.

## ВЫЖИВШАЯ МУТАЦИЯ — записана, а не замазана (замер цикла #1341)

Прогон 13 мутаций: убито 10 (восемь этим файлом, две — собственной батареей
прибора `test_s49_verdict_addressee.py`, и это ИЗМЕРЕНО, а не предположено),
ДВА мутанта ЭКВИВАЛЕНТНЫ по построению (одно правило дописывало КОММЕНТАРИЙ,
второе правило `ё`→`е` в строке, которую ни одно утверждение не читает — оба
дефекты спецификации, заменены настоящими правками, и замены убиты), и **одна
мутация ВЫЖИЛА**:

    карточка объявляет вместо четырёх критериев один чужой — `Owner visibility`

`test_each_declared_criterion_leans_on_the_switch_service` обязан был покраснеть
и НЕ покраснел. Причина измерена и она не в проводке: **население §49 по оси
производителя ОДНОРОДНО** — у всех 13 критериев объявленный артефакт меры
производит ОДНА И ТА ЖЕ служба `com.spa.decision_loop` (замер ADR-1122,
подтверждён здесь). Значит «опирается на выключенную службу» сегодня верно про
ЛЮБОЙ критерий §49 и различить критерии этой осью НЕЛЬЗЯ — проверка держит
предпосылку объявления, но не его адресность.

Различает сегодня только ПОТОЛОК («не вся популяция») и запрет двойного
адресата. Точная ось — «вердикт критерия недоступен ИМЕННО из-за протухшего
артефакта» — требует живого `data/`, то есть замера, а не статики, и
выдумывать её сцену здесь значило бы доказывать чужое правило. Ось заведена
карточкой, а не дописана молча.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from spa_core.monitoring import s49_surface_freshness as fleet_meter
from spa_core.monitoring import s49_verdict_addressee as mod
from spa_core.owner_queue import origin_view

_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import cio_acceptance_rollup as rollup  # noqa: E402

#: Имя ветки одноразовой очереди — ВХОД сцены, не умолчание хоста.
REF = "queue-main"

#: Карточка-рубильник: единственное действие по ней — загрузка службы во флот.
SWITCH_CARD = "own-vklyuchit-agenta-mosta-on-pochinen-i-vyklyuchen"

#: Служба, чьё отсутствие во флоте и есть причина четырёх `НЕ ИЗМЕРЕНО`.
SWITCH_LABEL = "com.spa.decision_loop"

#: Карточка, у которой адресат §49 уже был объявлен ДО этого цикла. Нужна как
#: отрицательный контроль двойного адресата: один критерий — одна карточка.
PRIOR_CARD = "own-optimum-proigryvaet-resheniyu-nichego-ne-d"


def _git(cwd, *args):
    res = subprocess.run(["git", "-C", str(cwd), *args],
                         capture_output=True, text=True)
    assert res.returncode == 0, f"git {' '.join(args)} -> {res.stderr}"
    return res.stdout


def _tracker_dir() -> Path:
    return Path(_REPO) / origin_view.TRACKER_REL


def _card_text(card_id: str) -> str:
    return (_tracker_dir() / f"{card_id}.md").read_text(encoding="utf-8")


def _declared(card_id: str) -> list[str]:
    """Что карточка объявила — ЕДИНСТВЕННОЙ дверью прибора, не своим разбором.

    Дверь именно `mod.parse_declaration`, а не `queue._parse_frontmatter`: у
    прибора разбор карточки идёт через `load_card_text`, и первая редакция этого
    файла, позвавшая `_parse_frontmatter` напрямую, получила ПУСТО на карточке,
    которую прибор читает прекрасно. То есть второй разбор разошёлся с первым
    сразу же — ровно тот класс, против которого написан сам прибор.
    """
    decl, problem = mod.parse_declaration(_card_text(card_id), card_id)
    assert problem is None, f"объявление {card_id} не разобрано: {problem}"
    return list(decl.criteria) if decl is not None else []


@pytest.fixture(scope="module")
def population() -> list[str]:
    """Население §49 — у ЕДИНСТВЕННОГО его измерителя (сводки), не литералом."""
    names = sorted(rollup.probes_by_s49_criterion())
    assert names, "население §49 пусто — замер ниже был бы о пустоте"
    return names


# ─── Карточка-рубильник объявляет себя адресатом ЧЕСТНО ──────────────────────

class TestTheSwitchCardDeclaresHonestly:
    """Объявление есть, оно разбираемо, внутри населения и не всеобъемлюще."""

    def test_the_card_declares_at_least_one_criterion(self):
        assert _declared(SWITCH_CARD), (
            f"{SWITCH_CARD} не объявляет {mod.FIELD} — значит четыре "
            "`НЕ ИЗМЕРЕНО` снова читаются как долг агента, а рубильник у "
            "владельца молчит в прозе")

    def test_every_declared_name_is_inside_the_population(self, population):
        outside = sorted(set(_declared(SWITCH_CARD)) - set(population))
        assert not outside, (
            f"объявлены имена ВНЕ населения §49: {outside} — прибор числит их "
            "сиротами (`orphan_declarations`), и адресат у настоящего критерия "
            "при этом остаётся НЕ НАЗВАН")

    def test_the_declaration_is_not_the_whole_population(self, population):
        """ПОТОЛОК против индульгенции: рубильник не извиняет всё.

        Карточка сама это и говорит: «Восемь „НЕ ВЫПОЛНЕНО“ при этом
        настоящие: их вердикты сняты живыми приборами мимо протухших файлов,
        и чинить их — наша работа, не твоя». Объяви она все 13 — и каждый
        настоящий долг агента получил бы адресата-владельца, то есть
        отмазку.
        """
        declared = set(_declared(SWITCH_CARD))
        assert declared < set(population), (
            "карточка-рубильник объявила ВСЁ население §49 — рычаг владельца "
            "стал бы адресатом и у тех критериев, чьи вердикты сняты живыми "
            "приборами мимо артефактов")

    def test_no_criterion_has_two_addressee_cards(self):
        """Один критерий — одна карточка; иначе «кто вправе» снова неизвестно."""
        both = sorted(set(_declared(SWITCH_CARD)) & set(_declared(PRIOR_CARD)))
        assert not both, (
            f"критерии {both} объявлены ДВУМЯ карточками — читатель сводки "
            "получит двух адресатов там, где нужен один")


# ─── Опора объявления ИЗМЕРЕНА, а не предположена ────────────────────────────

class TestThePremiseIsMeasuredNotAssumed:
    """Каждый объявленный критерий опирается на службу, о которой карточка."""

    def _axis(self, population, *, loaded):
        return rollup.producer_axis(population, repo_root=_REPO,
                                    loaded=loaded, fleet_asked=True)

    def test_each_declared_criterion_leans_on_the_switch_service(self, population):
        axis = self._axis(population, loaded=set())  # флот БЕЗ этой службы
        for name in _declared(SWITCH_CARD):
            row = axis["rows"][name]
            assert row["producer"] == SWITCH_LABEL, (
                f"{name}: мерой объявлен артефакт производителя "
                f"{row['producer']!r}, а карточка просит включить "
                f"{SWITCH_LABEL!r} — объявление адресата опирается не на ту "
                "службу")
            assert row["state"] == fleet_meter.NOT_LOADED, (
                f"{name}: состояние {row['state']!r}, а не NOT_LOADED — "
                "предпосылка объявления не воспроизведена сценой")

    def test_with_the_service_loaded_the_premise_is_gone(self, population):
        """Обратная половина: включи службу — и причина объявления исчезает.

        Без этой половины первый тест был бы тавтологией: он зеленел бы и у
        оси, которая всегда отвечает NOT_LOADED.
        """
        axis = self._axis(population, loaded={SWITCH_LABEL})
        for name in _declared(SWITCH_CARD):
            assert axis["rows"][name]["state"] != fleet_meter.NOT_LOADED, (
                f"{name}: ось говорит NOT_LOADED даже когда служба ВО ФЛОТЕ — "
                "значит она отвечает не о флоте, и первый тест ничего не мерил")

    def test_an_unanswered_fleet_is_not_read_as_absence(self, population):
        """Третий исход (инв. #17): «спросили, ответа нет» ≠ «службы нет».

        Форма входа взята У ОСИ, а не придумана: `fleet_asked=True` при
        `loaded=None` и означает «дверь спрошена и молчит». Подставить пустое
        множество значило бы объявить выключенными ВСЕХ производителей разом —
        и тогда объявление адресата опиралось бы на подстановку.
        """
        axis = rollup.producer_axis(population, repo_root=_REPO,
                                    loaded=None, fleet_asked=True)
        assert axis["fleet_measured"] is False
        for name in _declared(SWITCH_CARD):
            assert axis["rows"][name]["state"] == fleet_meter.FLEET_UNMEASURED, (
                f"{name}: молчащая дверь живости выдана за отсутствие службы")


# ─── Форма объявления НЕСУЩАЯ, а не косметическая ────────────────────────────

class TestTheFlatFormIsLoadBearing:
    """Блочную форму канонический разбор теряет МОЛЧА — поэтому форма проверена."""

    def test_the_real_declaration_is_flat_and_survives_the_parser(self):
        assert _declared(SWITCH_CARD), "плоское объявление не разобрано"
        assert not mod.BLOCK_FORM_RE.search(_card_text(SWITCH_CARD)), (
            f"{mod.FIELD} записан БЛОЧНОЙ формой — канонический разбор "
            "frontmatter отбрасывает её без единого слова")

    def test_the_same_names_in_block_form_are_dropped(self, tmp_path):
        """Положительный контроль самой потери: та же карточка, другая форма."""
        names = _declared(SWITCH_CARD)
        flat = f"{mod.FIELD}: {', '.join(names)}"
        block = "\n".join([f"{mod.FIELD}:"] + [f"  - {n}" for n in names])
        text = _card_text(SWITCH_CARD)
        assert flat in text, "форма объявления изменилась — контроль ниже не о ней"
        decl, problem = mod.parse_declaration(text.replace(flat, block), SWITCH_CARD)
        assert decl is None, (
            "блочная форма РАЗОБРАЛАСЬ — значит потери нет, и проверка формы "
            "выше охраняет несуществующий класс")
        assert problem and "БЛОЧНОЙ" in problem, (
            "потеря произошла МОЛЧА: прибор обязан назвать причину, иначе "
            "«объявления нет» неотличимо от «объявление потеряно разбором»")


# ─── «Объявлено» ≠ «доставлено»: вердикт берётся с ref ───────────────────────

class TestDeliveredNotJustWritten:
    """Пока объявление не на ref, владельцу адресат НЕ НАЗВАН."""

    @pytest.fixture()
    def scene(self, tmp_path):
        root = tmp_path / "repo"
        tracker = root / origin_view.TRACKER_REL
        tracker.mkdir(parents=True)
        _git(root.parent, "init", "-q", "-b", REF, str(root))
        _git(root, "config", "user.email", "t@example.com")
        _git(root, "config", "user.name", "test")

        class Scene:
            root_dir, tracker_dir = root, tracker

            def put(self, card_id, text):
                (tracker / f"{card_id}.md").write_text(text, encoding="utf-8")

            def commit(self):
                _git(root, "add", "-A")
                _git(root, "commit", "-q", "-m", "scene")

            def measure(self, names):
                return mod.measure(names, tracker_dir=tracker, ref=REF)

        sc = Scene()
        # Предпосылка сцены ДОКАЗЫВАЕТСЯ: очередь непуста, иначе прибор честно
        # откажет «очередь не прочитана», и вердикты ниже были бы про отказ.
        sc.put("own-scene-anchor", "---\ntrackerStatus:\n  type: owner-decision\n"
               'title: "якорь"\nstatus: needs-owner\n---\n\nтело\n')
        sc.commit()
        return sc

    def test_the_declaration_on_ref_is_an_open_owner_question(self, scene):
        names = _declared(SWITCH_CARD)
        scene.put(SWITCH_CARD, _card_text(SWITCH_CARD))
        scene.commit()
        report = scene.measure(names)
        for row in report["rows"]:
            assert row["kind"] == mod.OWNER_OPEN, (
                f"{row['criterion']}: {row['kind']} вместо OWNER_OPEN — "
                "доставленное объявление открытой карточки владельца адресата "
                "не назвало")
        assert report["counts"].get(mod.NONE, 0) == 0

    def test_the_same_declaration_only_in_the_tree_is_not_delivered(self, scene):
        """Это ровно состояние ДО пуша — и оно обязано отличаться от OWNER_OPEN."""
        names = _declared(SWITCH_CARD)
        scene.put(SWITCH_CARD, _card_text(SWITCH_CARD))  # в дерево, БЕЗ commit
        report = scene.measure(names)
        for row in report["rows"]:
            assert row["kind"] == mod.TREE_ONLY, (
                f"{row['criterion']}: {row['kind']} вместо TREE_ONLY — "
                "недоставленный черновик выдан владельцу за названного адресата")
