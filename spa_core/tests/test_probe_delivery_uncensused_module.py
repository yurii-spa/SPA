"""Положительный контроль ПРОБЫ ПРИЁМКИ двери доставки ADR-1073.

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_an_uncensused_module"]``.
Дверь свою батарею уже имеет (``test_delivery_census_names.py``); здесь
спрашивается другое: **различает ли проба исправную дверь от сломанной.**

Это ровно то, чего не хватало предмету вилки ADR-1245/1246. Мутационный прибор
``scripts/delivery_door_mutation_probe.py`` ломает каждую дверь семьи в
fail-OPEN и спрашивает, сменила ли вердикт хоть одна зарегистрированная проба.
Замер цикла #1416 (свой зов, дерево НАЗВАНО): вилка **3**, и
``enforce_delivery_census_names`` — один из трёх: «дверь сломана в fail-OPEN, и
ни одна из 12 видящих проб вердикта НЕ СМЕНИЛА — её исход не меряет никто».
Проба без этой батареи вернула бы вопрос на шаг назад — «проба есть, краснеет
ли она на сломанной двери, НЕ ИЗМЕРЕНО».

Правило ADR-333/208: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ
звеном. Проба, никогда не видевшая сломанной двери, — украшение (дословно
`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Звено рвётся МУТАЦИЕЙ НАСТОЯЩЕГО пушера (и настоящей двери разбора) в
одноразовом корне, а не подменой объекта.** Проба ввозит пушер ПО ПУТИ из
``repo_root`` в момент зова, поэтому monkeypatch импортированного модуля её не
касается вовсе — контроль, устроенный подменой, проверял бы собственную
фикстуру. Каждая мутация объявляется ПАРОЙ «что → на что» и применяется с
проверкой ``src.count(old) == 1``: якорь, встречающийся дважды, даёт «НЕ
ПРИМЕНЕНА», а это НЕ «убита» (урок #1385в). Счёт КАЖДОГО из восемнадцати
якорей измерен перед прогоном и равен **1**; батарея — **25** проверок, из них
**18 МУТАЦИЙ** настоящего пушера и настоящей двери разбора (число снято AST,
а не глазами).

**Одна мутация НЕ НАПИСАНА НАМЕРЕННО, и она ЭКВИВАЛЕНТНАЯ, а не дыра.** Ветка
«сама перепись в наборе ⇒ ``continue``» избыточна по замеру: дверь «путь →
имя» отсеивает её и так (имя файла начинается с ``_``), и это сказано вслух
комментарием в самом пушере. Снять её — поведения не изменить, то есть мутант
ВЫЖИЛ бы. Эквивалентного мутанта записывают как эквивалентного, а не
выдумывают ему сцену и не убирают из спецификации ради круглого числа
(урок #1217).
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]

_PROBE = "delivery_door_refuses_an_uncensused_module"

#: ГЛАВНАЯ мутация — та самая fail-OPEN прибора ADR-1246: дверь зовётся,
#: отметка `called` ставится, вердиктов не возвращается ни одного.
_FAIL_OPEN = ('    _CENSUS_NAME_GATE["called"] = True',
              '    _CENSUS_NAME_GATE["called"] = True\n'
              '    return []')


class _Root:
    """Одноразовый корень: пушер и дверь разбора (возможно мутированные)."""

    def __init__(self, *, mutation=None, parser_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1248ctl_")
        self.root = os.path.join(self.tmp, "root")
        self.applied = True
        self.why = ""
        os.makedirs(os.path.join(self.root, "scripts"), exist_ok=True)
        if "pusher" not in omit:
            self._copy(_ROOT / "push_to_github.py",
                       os.path.join(self.root, "push_to_github.py"), mutation)
        if "parser" not in omit:
            self._copy(_ROOT / "scripts" / "audit_untiered_analytics.py",
                       os.path.join(self.root, "scripts",
                                    "audit_untiered_analytics.py"),
                       parser_mutation)
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca

    def _copy(self, src: Path, dst: str, mutation) -> None:
        text = src.read_text(encoding="utf-8")
        if mutation is not None:
            old, new = mutation
            #: «НЕ ПРИМЕНЕНА» и «убита» — РАЗНЫЕ утверждения (урок #1385в).
            if text.count(old) != 1:
                self.applied = False
                self.why = (f"якорь мутации встречается {text.count(old)} "
                            f"раз(а) в {src.name}, а не ровно один")
            else:
                text = text.replace(old, new, 1)
        with io.open(dst, "w", encoding="utf-8") as fh:
            fh.write(text)

    def ask(self):
        return self.ca.PROBES[_PROBE](None, repo_root=self.root)

    def close(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))
        from spa_core.monitoring import card_acceptance as ca
        cls.ca = ca
        #: Предпосылка САМОЙ батареи: git в окружении есть. Нет — падать
        #: ГРОМКО, а не судить о двери по сцене, которой не было.
        try:
            subprocess.run(["git", "--version"], check=True,
                           capture_output=True, timeout=30)
        except Exception as exc:                            # noqa: BLE001
            raise unittest.SkipTest(f"git недоступен: {exc}") from exc


class ProbeIsRegisteredAndGreenOnAWholeCircuit(_Base):
    """Зелёная половина: целый контур обязан давать ``satisfied``."""

    def test_the_probe_is_registered(self):
        self.assertIn(_PROBE, self.ca.PROBES)

    def test_the_registry_entry_is_the_same_object(self):
        """«Та же ли реализация» отвечает ТОЛЬКО ``is``.

        Сверка по имени (``__qualname__``) мутанта, завёдшего свою ``def`` с
        тем же именем, ПЕРЕЖИЛА бы (урок #1385а).
        """
        self.assertIs(
            self.ca.PROBES[_PROBE],
            self.ca._probe_delivery_door_refuses_an_uncensused_module)

    def test_an_unmutated_root_is_satisfied(self):
        """Целый контур: настоящая дверь + настоящий разбор ⇒ satisfied.

        Это ОБРАТНАЯ половина всей батареи. Без неё каждый красный тест ниже
        был бы объясним «проба всегда красна», и сломанную дверь от исправной
        она бы не различала.
        """
        root = _Root()
        try:
            self.assertTrue(root.applied, root.why)
            st, why = root.ask()
            self.assertEqual(st, self.ca.SATISFIED, why)
            self.assertIn("ОТКАЗЫВАЕТ", why)
        finally:
            root.close()

    def test_the_live_tree_is_satisfied_too(self):
        """Та же проба на ЖИВОМ дереве репозитория, без копий.

        Копия без `.git` — необъявленный вход прогона: проба поднимает СВОЮ
        сцену git и от истории корня не зависит, и это утверждение
        проверяется, а не предполагается.
        """
        st, why = self.ca.PROBES[_PROBE](None, repo_root=str(_ROOT))
        self.assertEqual(st, self.ca.SATISFIED, why)

    def test_every_exception_name_the_probe_handles_resolves(self):
        """Имя в ``except``, которого у пушера нет, превращает отказ в ``NameError``.

        На чистом `origin/main` эта форма уже ловилась ОДИН раз (цикл #1218):
        дверь ловила исключение, которого не ввезла, и в миг отказа падала
        кодом 1 вместо своего. Мерка обязана считать ВСТРОЕННЫЕ имена
        разрешающимися — первая редакция той пробы назвала ``Exception``
        пропавшим, и дефект был У МЕРКИ.
        """
        import ast
        import builtins
        import inspect
        src = inspect.getsource(
            self.ca._probe_delivery_door_refuses_an_uncensused_module)
        tree = ast.parse("if True:\n" + "\n".join(
            "    " + line for line in src.splitlines()))
        pusher_path = _ROOT / "push_to_github.py"
        pusher_src = pusher_path.read_text(encoding="utf-8")
        missing = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler) or node.type is None:
                continue
            for nm in ast.walk(node.type):
                if not isinstance(nm, ast.Attribute):
                    continue
                if not (isinstance(nm.value, ast.Name)
                        and nm.value.id == "pusher"):
                    continue
                if f"class {nm.attr}(" not in pusher_src:
                    missing.append(nm.attr)
        self.assertEqual(missing, [],
                         f"проба ловит у пушера имена, которых он не "
                         f"объявляет: {missing} — отказ стал бы NameError")
        self.assertTrue(hasattr(builtins, "Exception"))


class ProbeReddensOnEveryBrokenLink(_Base):
    """Красная половина: на КАЖДОМ порванном звене — и звено НАЗВАНО."""

    def _expect(self, state, needle, **kw):
        root = _Root(**kw)
        try:
            if not root.applied:
                self.fail(f"мутация НЕ ПРИМЕНЕНА ({root.why}) — это НЕ "
                          f"«убита»")
            st, why = root.ask()
            self.assertEqual(st, state, f"ожидался {state}, пришло {st}: {why}")
            self.assertIn(needle, why)
            return why
        finally:
            root.close()

    # ── НЕ ИЗМЕРЕНО: четыре исхода различимы (инв. #17) ──

    def test_a_root_without_the_pusher_is_unmeasured(self):
        """«Файла НЕТ» и «файл есть, да не ввозится» — РАЗНЫЕ причины.

        Игла по ПУТИ двух причин не различает: сообщение ``ImportError`` путь
        тоже называет (урок #1407). Спрашивается ИМЕННО третий исход.
        """
        why = self._expect(self.ca.UNMEASURED, "push_to_github.py",
                           omit=("pusher",))
        self.assertIn("не найден", why,
                      "причина не называет ОТСУТСТВИЕ файла — «нет файла» "
                      "слито с «не ввозится»")
        self.assertNotIn("не ввезён", why)

    def test_a_root_without_the_census_parser_is_unmeasured(self):
        """Двери разбора нет ⇒ предпосылку сцены НЕ ИЗМЕРИТЬ.

        И это НЕ «дверь сломана»: своей копии правил «какой путь переписи
        принадлежит» и «какие имена текст называет» у пробы нет НАМЕРЕННО —
        разойдись она с генератором, проба считала бы названным то, что гейт
        считает отсутствующим.
        """
        why = self._expect(self.ca.UNMEASURED, "audit_untiered_analytics.py",
                           omit=("parser",))
        self.assertIn("не найден", why)

    def test_a_pusher_without_the_exit_code_is_unmeasured(self):
        """Снято ИМЯ, на котором стои́т отчёт о коде отказа девятнадцатой оси."""
        self._expect(self.ca.UNMEASURED, "UNCENSUSED_MODULE_EXIT",
                     mutation=("UNCENSUSED_MODULE_EXIT = 19",
                               "UNCENSUSED_MODULE_EXIT_RENAMED = 19"))

    def test_a_parser_without_the_path_door_is_unmeasured(self):
        """Снята дверь «путь → имя»: чем перепись зовёт файл, спросить нечем."""
        self._expect(self.ca.UNMEASURED, "census_key_for_path",
                     parser_mutation=("def census_key_for_path(",
                                      "def census_key_for_path_renamed("))

    def test_a_scene_the_path_door_reads_differently_is_unmeasured(self):
        """Предпосылка: путь сцены разобран НЕ ТАК, как объявлено.

        Без этой сцены сверка предпосылки не закрывалась бы НИЧЕМ — то есть
        была бы ИЗБЫТОЧНЫМ гейтом (урок ADR-1237), а не мерой. Сломай правило
        принадлежности — и мои модули перестают изображать «модуль пакета»;
        проба обязана сказать это, а не зачесть молчание двери за «дверь
        работает».
        """
        why = self._expect(
            self.ca.UNMEASURED, "предпосылка НЕ ОБЕСПЕЧЕНА",
            parser_mutation=(
                '    if not rel.startswith(ANALYTICS_PREFIX) or not rel.endswith(".py"):',
                '    if True or not rel.startswith(ANALYTICS_PREFIX):'))
        self.assertIn("путь → имя", why)

    # ── НЕ ВЫПОЛНЕН: дверь сломана, и каждая поломка названа ──

    def test_a_door_that_returns_no_verdicts_is_not_satisfied(self):
        """ГЛАВНОЕ звено — та самая мутация fail-OPEN прибора ADR-1246.

        Дверь зовётся, отметка ``called`` ставится, а вердиктов не
        возвращается ни одного: дверь всегда говорит «чисто». Именно это
        поведение прибор ADR-1246 объявил НЕРАЗЛИЧИМЫМ двенадцатью
        существующими пробами, и ровно его обязана поймать новая.
        """
        self._expect(self.ca.NOT_SATISFIED, "инв. #17",
                     mutation=_FAIL_OPEN)

    def test_a_door_that_never_refuses_is_not_satisfied(self):
        """Дверь перестала ПОДНИМАТЬ отказ.

        Мутация оставляет построение исключения на месте и убирает ``raise``:
        «объект отказа создан» и «доставка остановлена» — разные утверждения.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
            mutation=("        raise DeliveredModuleIsNotInTheCensus(",
                      "        DeliveredModuleIsNotInTheCensus("))
        self.assertIn("scene_c1416_absent", why,
                      "проба не назвала модуль сцены")
        self.assertIn("ADR-165", why,
                      "проба не назвала ЦЕНУ пропуска — знаменатель метрики")

    def test_a_door_that_calls_an_old_debt_new_is_not_satisfied(self):
        """``pre_existing`` схлопнут в ``absent``: отказ пришёл бы за ЧУЖОЙ долг.

        Это НЕСУЩАЯ половина ADR-1073 п. 5. Схлопни рода — и гейт запирал бы
        починку, которую сам же требует, краснотой на ВЕРНОМ состоянии.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "ДАВНЕГО",
            mutation=('            "state": "absent" if is_new else "pre_existing"})',
                      '            "state": "absent"})'))
        self.assertIn("scene_c1416_debt", why)

    def test_a_door_that_treats_every_module_as_pre_existing_is_not_satisfied(self):
        """Обратная половина того же: ВСЁ объявлено давним ⇒ отказа нет НИКОГДА.

        Мутация оставляет ось новизны на месте и делает её ответ постоянным.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
            mutation=('    probe = _git_out(["cat-file", "-t", f"{ref}:{rel}"], cwd)',
                      '    probe = "blob"  # мутация: всё давнее'))

    def test_a_door_that_calls_every_module_new_is_not_satisfied(self):
        """ВСЁ объявлено новым ⇒ отказ приходит и за давний долг."""
        self._expect(
            self.ca.NOT_SATISFIED, "ДАВНЕГО",
            mutation=("    return (probe is None), None",
                      "    return True, None  # мутация: всё новое"))

    def test_a_door_that_reads_the_census_from_origin_only_is_not_satisfied(self):
        """Перепись спрошена у origin, хотя она УЕЗЖАЕТ тем же пушем.

        Несущая половина ADR-1073 п. 2: именно так гейт отказывал бы РОВНО
        той доставке, которая класс и чинит, — и зеленел бы в случае, ради
        которого написан (все три вершины замера 23.11 перепись в дереве
        имели).
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "класс и ЧИНИТ",
            mutation=('        if key.replace(os.sep, "/").endswith(CENSUS_REL):',
                      '        if False and key.endswith(CENSUS_REL):'))
        self.assertIn("ADR-1073 п. 2", why)

    def test_a_door_that_judges_paths_outside_its_scope_is_not_satisfied(self):
        """Отсев «путь переписи не принадлежит» снят: судятся ``_*`` и ``test_*``.

        Охват ОБЪЯВЛЕН, и население за ним НЕ ИЗМЕРЕНО, а не объявлено
        пустым: дверь, судящая всё, отвечает на вопрос, которого ей не
        задавали.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "судится дверью",
            mutation=("        name = mod.census_key_for_path(rel[idx:])\n"
                      "        if name is None:\n"
                      "            continue",
                      "        name = mod.census_key_for_path(rel[idx:]) "
                      "or rel[idx:]\n"
                      "        if name is None:\n"
                      "            continue"))

    def test_a_door_whose_summary_cannot_tell_silence_from_emptiness(self):
        """«Звали, и модулей не было» слито с «гейт не зван НИ РАЗУ».

        Пустой перечень НЕ ЕСТЬ один исход, и склеить их — тот же дефект, что
        склеить «не измерено» со «сверено».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "неотличимо",
            mutation=('        if _CENSUS_NAME_GATE["called"]:\n'
                      '            return "имя в переписи: модулей аналитики '
                      'в наборе нет — судить нечего"',
                      '        if False:\n'
                      '            return "имя в переписи: модулей аналитики '
                      'в наборе нет — судить нечего"'))

    def test_a_door_refusing_without_naming_the_module_is_not_satisfied(self):
        """Отказ пришёл, а ЧТО чинить — не сказано.

        Отказ без имени читается как «что-то не так» и чинится перебором;
        дверь обязана называть модуль, а проба — требовать этого.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "не называет модуль",
            mutation=('        mods = "; ".join(v["module"] for v in offenders)',
                      '        mods = "НЕКОТОРЫЙ МОДУЛЬ"'))

    def test_a_door_that_refuses_on_an_unparsed_census_is_not_satisfied(self):
        """Перепись без объявленного набора стала ПУСТЫМ множеством У ГЕЙТА.

        Тогда «не измерено» превращается в находку по КАЖДОМУ модулю набора,
        и один непонятый файл запирает всю доставку. ``None`` против ``[]``
        решает всё.

        **Мутация живёт у ГЕЙТА, а не у двери разбора, и это замер, а не
        вкус.** Первая редакция этой проверки ломала сам
        ``census_names_from_source`` — и мутация была убита РАНЬШЕ, сверкой
        предпосылки (``unmeasured``: «сцену НЕ ИЗМЕРЕНО на ней не
        изобразить»), то есть ранний отказ ВЫШЕ переписывал сцену НИЖЕ, и
        бюджетless-сцена не меряла НИЧЕГО. Отказ пробы был ВЕРЕН: с такой
        дверью разбора «не измерено» изобразить нечем. Поэтому роли
        разделены — сверку предпосылки мерит
        :meth:`test_a_scene_the_names_door_reads_differently_is_unmeasured`,
        а саму сцену — эта мутация, подменяющая ``None`` пустым множеством
        уже ПОСЛЕ разбора.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "даёт ОТКАЗ",
            mutation=(
                "            names, names_why = "
                "mod.census_names_from_source(text)",
                "            names, names_why = ("
                "mod.census_names_from_source(text)[0] or set()), None"))
        self.assertIn("инв. #17", why)

    def test_a_scene_the_names_door_reads_differently_is_unmeasured(self):
        """Предпосылка: перепись БЕЗ набора разобрана НЕ ТАК, как объявлено.

        Близнец :meth:`test_a_scene_the_path_door_reads_differently_is_unmeasured`
        для второй двери разбора. Сломай третий исход у ``census_names_from_source``
        — и сцена «НЕ ИЗМЕРЕНО» перестаёт существовать; проба обязана сказать
        это причиной, а не судить дверь по сцене, которой не было.
        """
        why = self._expect(
            self.ca.UNMEASURED, "не изобразить",
            parser_mutation=(
                '        return None, (f"в тексте переписи нет ни одного '
                'объявленного набора "',
                '        return names, (f"в тексте переписи нет ни одного '
                'объявленного набора "'))
        self.assertIn("БЕЗ объявленного набора", why)

    def test_a_door_whose_unmeasured_carries_no_reason_is_not_satisfied(self):
        """Род ``unmeasured`` пришёл БЕЗ причины — это молчание под видом замера."""
        self._expect(
            self.ca.NOT_SATISFIED, "БЕЗ причины",
            mutation=('            _CENSUS_NAME_VERDICTS.append({"path": key, '
                      '"state": "unmeasured",\n'
                      '                                          "module": '
                      'name, "reason": names_why})',
                      '            _CENSUS_NAME_VERDICTS.append({"path": key, '
                      '"state": "unmeasured",\n'
                      '                                          "module": '
                      'name, "reason": None})'))

    def test_a_door_that_ignores_the_named_bypass_is_not_satisfied(self):
        """``--allow-uncensused-module`` перестал снимать отказ.

        Обход объявлен правилом (ADR-1073 п. 6) и есть честная дорога для
        «модуль вошёл в ТИР реестра». Дверь, игнорирующая его, запирает
        работу, которую правило разрешило.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "отказ НЕ СНЯЛ",
            mutation=('    if offenders and allow:\n        print("    ⚠️  '
                      '--allow-uncensused-module: перепись уезжающий новый '
                      'модуль "',
                      '    if offenders and False:\n        print("    ⚠️  '
                      '--allow-uncensused-module: перепись уезжающий новый '
                      'модуль "'))

    def test_a_bypass_that_rewrites_the_verdict_kind_is_not_satisfied(self):
        """Обход переписал род находки в «чисто».

        Обход обязан НАЗЫВАТЬ находку, а не стирать её: иначе
        ``--allow-*`` становится способом сделать дефект невидимым, а не
        осознанно пропущенным.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "переписывать",
            mutation=('              "не называет, это НАЗВАНО, но доставку '
                      'не остановит")\n        return list('
                      '_CENSUS_NAME_VERDICTS)',
                      '              "не называет, это НАЗВАНО, но доставку '
                      'не остановит")\n'
                      '        for _v in offenders:\n'
                      '            _v["state"] = "named"\n'
                      '        return list(_CENSUS_NAME_VERDICTS)'))

    def test_a_door_silent_without_its_parser_is_not_satisfied(self):
        """Двери разбора нет, а гейт молчит вместо ``unmeasured``.

        «Единственной двери разбора нет» есть наблюдение О ДВЕРИ, и молчание
        сделало бы его неотличимым от «перепись называет модуль».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "unmeasured",
            mutation=("    if mod is None:\n"
                      "        for key, rel, _ in candidates:",
                      "    if mod is None:\n"
                      "        return list(_CENSUS_NAME_VERDICTS)\n"
                      "        for key, rel, _ in candidates:"))


if __name__ == "__main__":                                  # pragma: no cover
    unittest.main()
