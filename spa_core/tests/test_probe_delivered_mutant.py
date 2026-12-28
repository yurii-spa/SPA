"""Положительный контроль ПРОБЫ ПРИЁМКИ двери `enforce_no_delivered_mutant`.

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_a_delivered_mutant"]``
(ADR-1252). У двери свои батареи есть (``test_delta_mutation_window.py``,
``test_delivery_*``); здесь спрашивается другое: **различает ли проба
исправную дверь от сломанной.**

Правило ADR-333/208: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ
звеном. Проба, никогда не видевшая сломанной двери, — украшение (дословно
`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Звено рвётся МУТАЦИЕЙ НАСТОЯЩЕГО пушера и НАСТОЯЩЕГО прибора окна в
одноразовом корне, а не подменой объекта.** Проба ввозит оба ПО ПУТИ из
``repo_root`` в момент зова, поэтому monkeypatch импортированного модуля её не
касается вовсе — контроль, устроенный подменой, проверял бы собственную
фикстуру. Каждая мутация объявляется ПАРОЙ «что → на что» и применяется с
проверкой ``src.count(old) == 1``: якорь, встречающийся дважды, даёт
«НЕ ПРИМЕНЕНА», а это НЕ «убита» (урок #1385в).

**Сцены пробы СИНТЕТИЧЕСКИЕ и живут в своём tempdir**, поэтому ответ не
зависит ни от состояния живых деревьев, ни от того, открыто ли сегодня окно у
какого-нибудь прогона: возьми батарея живое дерево — она ослепла бы ровно в
день уборки за собой.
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

_PROBE = "delivery_door_refuses_a_delivered_mutant"


class _Root:
    """Одноразовый корень: пушер и прибор окна (возможно мутированные)."""

    def __init__(self, *, mutation=None, prober_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1252ctl_")
        self.root = os.path.join(self.tmp, "root")
        self.applied = True
        self.why = ""
        scripts = os.path.join(self.root, "scripts")
        os.makedirs(scripts, exist_ok=True)

        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca

        if "pusher" not in omit:
            self._copy(_ROOT / "push_to_github.py",
                       os.path.join(self.root, "push_to_github.py"), mutation)
        if "prober" not in omit:
            self._copy(_ROOT / "scripts" / "delta_mutation_run.py",
                       os.path.join(scripts, "delta_mutation_run.py"),
                       prober_mutation)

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


def _load_ca():
    import sys
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from spa_core.monitoring import card_acceptance as ca
    return ca


class ProbeIsRegisteredAndGreenOnAWholeCircuit(unittest.TestCase):
    """Зелёная половина: целый контур обязан давать ``satisfied``."""

    @classmethod
    def setUpClass(cls):
        cls.ca = _load_ca()

    def test_git_is_available(self):
        """Предпосылка батареи ИЗМЕРЯЕТСЯ, а не предполагается.

        Сцены пробы — деревья git. Нет `git` ⇒ батарея мерит НИЧЕГО, и
        молчание здесь было бы «не измерено», выданным за «прошло».
        """
        proc = subprocess.run(["git", "--version"], capture_output=True,
                              timeout=60)
        self.assertEqual(proc.returncode, 0,
                         "`git` недоступен — сцены пробы не поднять, "
                         "батарея НЕ ИЗМЕРЯЕТ ничего")

    def test_the_probe_is_registered(self):
        self.assertIn(_PROBE, self.ca.PROBES)

    def test_an_unmutated_root_is_satisfied(self):
        """Целый контур: настоящая дверь + настоящий прибор ⇒ satisfied.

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

    def test_the_green_verdict_names_the_exit_code_of_the_door(self):
        """Вердикт называет КОД ОТКАЗА — ось переписи ADR-1251.

        Проба заводилась, чтобы вывести дверь из вилки, которую перепись
        ключует кодом; вердикт без кода нельзя сверить с переписью.
        """
        root = _Root()
        try:
            st, why = root.ask()
            self.assertEqual(st, self.ca.SATISFIED, why)
            self.assertIn("код 10", why)
        finally:
            root.close()


class ProbeReddensOnEveryBrokenLink(unittest.TestCase):
    """Красная половина: на КАЖДОМ порванном звене — и звено НАЗВАНО."""

    @classmethod
    def setUpClass(cls):
        cls.ca = _load_ca()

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

    # ── НЕ ИЗМЕРЕНО: три исхода различимы (инв. #17) ──

    def test_a_root_without_the_pusher_is_unmeasured(self):
        """«Файла НЕТ» и «файл есть, да не ввозится» — РАЗНЫЕ причины.

        Игла по ПУТИ двух причин не различает: сообщение `ImportError` путь
        тоже называет. Спрашивается ИМЕННО третий исход.
        """
        why = self._expect(self.ca.UNMEASURED, "push_to_github.py",
                           omit=("pusher",))
        self.assertIn("не найден", why,
                      "причина не называет ОТСУТСТВИЕ файла — «нет файла» "
                      "слито с «не ввозится»")
        self.assertNotIn("не ввезён", why)

    def test_a_root_without_the_window_prober_is_unmeasured(self):
        why = self._expect(self.ca.UNMEASURED, "delta_mutation_run.py",
                           omit=("prober",))
        self.assertIn("не найден", why)
        self.assertNotIn("не ввезён", why)

    def test_a_pusher_without_the_exit_code_is_unmeasured(self):
        """Снято ИМЯ, на котором стои́т отчёт о коде отказа."""
        self._expect(self.ca.UNMEASURED, "MUTATION_WINDOW_EXIT",
                     mutation=("MUTATION_WINDOW_EXIT = 10",
                               "MUTATION_WINDOW_EXIT_RENAMED = 10"))

    def test_a_prober_without_its_window_reader_is_unmeasured(self):
        """Снят ЕДИНСТВЕННЫЙ читатель окна — предпосылку не сверить."""
        self._expect(self.ca.UNMEASURED, "window_state",
                     prober_mutation=("def window_state(repo_root: str, *, files=None) -> dict:",
                                      "def window_state_renamed(repo_root: str, *, files=None) -> dict:"))

    def test_a_scene_that_cannot_represent_a_mutant_is_unmeasured(self):
        """Предпосылка сцены: писатель окна перестал класть слепок.

        Без этой сцены мутация «не сверять род и код у читателя» не
        закрывалась бы НИЧЕМ — то есть предпосылка была бы ИЗБЫТОЧНЫМ гейтом
        (урок ADR-1237), а не мерой. Ослепи слепок — и сцена мутанта
        перестаёт изображать мутанта (читатель отвечает «НЕ ИЗМЕРЕНО»);
        проба обязана сказать это, а не зачесть ответ двери за работу.
        """
        why = self._expect(
            self.ca.UNMEASURED, "НЕ ОБЕСПЕЧЕНА",
            prober_mutation=('            "sha256": _digest(real),',
                             '            "sha256": None,'))
        self.assertIn("мутант В НАБОРЕ", why)

    def test_a_reader_blind_to_the_race_is_unmeasured(self):
        """Читатель перестал видеть ГОНКУ (окно открыто, байты целы).

        Это НЕ «дверь сломана»: дверь целиком стои́т на ответе читателя,
        поэтому слепой читатель делает исход двери НЕИЗМЕРИМЫМ, а не
        неверным. Склей эти два вердикта — и починку понесли бы не туда.
        """
        why = self._expect(
            self.ca.UNMEASURED, "НЕ ОБЕСПЕЧЕНА",
            prober_mutation=(
                "                rc=(RC_WINDOW_FINDING if (asked is not None and touching)\n"
                "                    else RC_WINDOW_CLEAN))",
                "                rc=RC_WINDOW_CLEAN)"))
        self.assertIn("гонка В НАБОРЕ", why)

    # ── НЕ ВЫПОЛНЕН: дверь сломана, и каждая поломка названа ──

    def test_a_door_that_never_refuses_is_not_satisfied(self):
        """Главное звено: гейт перестал ПОДНИМАТЬ отказ.

        Мутация оставляет построение исключения на месте и убирает `raise`:
        «объект отказа создан» и «доставка остановлена» — разные утверждения.
        """
        why = self._expect(self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
                           mutation=("    raise DeliveredMutant(msg)",
                                     "    DeliveredMutant(msg)"))
        self.assertIn("#887", why, "проба не назвала аварию, которой дверь и "
                                   "обязана своим существованием")

    def test_a_door_that_refuses_a_clean_tree_is_not_satisfied(self):
        """Снят первый род: «чисто» стало «не измерено».

        Дверь, отказывающая дереву БЕЗ окна, заперла бы любую доставку — это
        краснота на ВЕРНОМ состоянии, и проба обязана её НАЗВАТЬ, а не
        зачесть за строгость.
        """
        self._expect(self.ca.NOT_SATISFIED, "ВЕРНОМ состоянии",
                     mutation=("        if proc.returncode == 0:\n"
                               "            continue",
                               "        if False:\n"
                               "            continue"))

    def test_a_door_that_does_not_name_the_delivery_set_is_not_satisfied(self):
        """Снят набор доставки: чужой мутант стал запирать соседний файл.

        Читатель окна отвечает «чисто» по НАЗВАННОМУ набору намеренно:
        сторож, отказывающий за мутанта в файле, который никуда не едет,
        научит обходить себя. Мутация убирает `--files` из вопроса.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "научит обходить себя",
            mutation=('             "--json", "--files", *files],',
                      '             "--json"],'))

    def test_a_door_that_waves_through_an_open_window_is_not_satisfied(self):
        """Снята ГОНКА: окно открыто, байты целы, и дверь пропускает.

        Эта сцена нужна, чтобы проверка гонки НЕ БЫЛА ИЗБЫТОЧНЫМ ГЕЙТОМ
        (урок ADR-1237). Сам гейт решает ТОЛЬКО по коду возврата читателя,
        поэтому «мутант в наборе» и «гонка в наборе» прошли бы одним путём —
        различает их мутация, знающая РОД: открытое окно с целыми байтами
        объявляется чистым, а мутант по-прежнему отказывается.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "байты пока целы",
            mutation=('        if proc.returncode == 0:\n'
                      '            continue',
                      '        if proc.returncode == 0 or doc.get("state") == "open_pristine":\n'
                      '            continue'))

    def test_a_door_that_refuses_an_untouched_open_window_is_not_satisfied(
            self):
        """Обратная половина гонки: файл ВНЕ окна заперт вместе с окном.

        И она тоже не избыточна: мутация пропускает мутанта вне набора (как и
        положено) и при этом запирает соседа у ОТКРЫТОГО окна — то есть
        отказывает доставке, которую читатель окна назвал чистой.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ВНЕ открытого окна",
            mutation=('        if proc.returncode == 0:\n'
                      '            continue',
                      '        if proc.returncode == 0 and doc.get("state") != "open_pristine":\n'
                      '            continue'))

    def test_a_refusal_that_hides_the_path_upward_is_not_satisfied(self):
        """Отказ есть, а чинить по нему нечем: снят путь наверх."""
        self._expect(
            self.ca.NOT_SATISFIED, "не узнать, что чинить",
            mutation=('        "Путь наверх: python3 scripts/delta_mutation_run.py --window-restore "\n'
                      '        "--repo-root <дерево>",',
                      '        "Чинить своими силами.",'))

    def test_a_door_that_calls_unmeasured_a_finding_is_not_satisfied(self):
        """Третий исход СЛИТ с находкой: отказ по неизмеренному молчит о нём.

        Инв. #17 требует различать «держит мутанта» и «сказать нечем»: по
        первому чинят байты, по второму — запись окна.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "НЕ ИЗМЕРЕНО",
            mutation=('        lines.append(f"ОТКАЗ (окно мутационного прибора) НЕ ИЗМЕРЕНО: {u}")',
                      '        lines.append(f"ОТКАЗ (окно мутационного прибора): {u}")'))

    def test_a_door_silent_on_an_unreadable_record_is_not_satisfied(self):
        """Снят третий исход: запись окна не читается, а дверь молчит.

        fail-OPEN тише красного отказа и потому опаснее: про дерево нечем
        сказать, держит ли оно мутанта, и молчание выдаёт это за «чисто».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "fail-OPEN",
            mutation=('            out["unmeasured"].append(\n'
                      '                f"{top}: читатель окна вернул {proc.returncode} — {detail}")',
                      '            pass'))

    def test_a_refusal_that_hides_the_treeless_cause_is_not_satisfied(self):
        """Отказ о пути вне git есть, а причины в нём нет.

        Без этой сцены проверка причины была бы ИЗБЫТОЧНЫМ ГЕЙТОМ: отказ и
        его причина — разные утверждения, и чинить по безымянному отказу
        нечего.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "не называет своей",
            mutation=('            out["unmeasured"].append(f"дерево файла не определяется: {f}")',
                      '            out["unmeasured"].append(f"повод не назван: {f}")'))

    def test_a_door_that_stamps_unmeasured_on_a_finding_is_not_satisfied(self):
        """Обратная половина ярлыков: ИЗМЕРЕННАЯ находка названа «НЕ ИЗМЕРЕНО».

        Без этой сцены проверка ярлыка у находки была бы ИЗБЫТОЧНЫМ ГЕЙТОМ
        (мутация M06 прогона #1420 выжила ровно потому, что сцены не было).
        Ошибка идёт в сторону бездействия: по «сказать нечем» чинят запись
        окна, а чинить надо БАЙТЫ.

        Мутация ДОБАВЛЯЕТ ярлык «НЕ ИЗМЕРЕНО» рядом, а не ВМЕСТО: замени
        ярлык — и мутацию убьёт проверка СОСТАВА отказа, то есть ответ придёт
        о другом звене («убита НЕ ТЕМ»).
        """
        self._expect(
            self.ca.NOT_SATISFIED, "несёт ЯРЛЫК",
            mutation=(
                'ОТКАЗ (окно мутационного прибора): дерево {f[\'tree\']} — ',
                'ОТКАЗ (окно мутационного прибора) НЕ ИЗМЕРЕНО: сказать нечем\\n'
                'ОТКАЗ (окно мутационного прибора): дерево {f[\'tree\']} — '))

    def test_a_door_that_stamps_a_finding_on_unmeasured_is_not_satisfied(self):
        """И третья сторона: НЕИЗМЕРЕННОЕ названо находкой ПОЛНЫМ ярлыком.

        Сцена `test_a_door_that_calls_unmeasured_a_finding` снимает у гейта
        слова «НЕ ИЗМЕРЕНО»; эта — ОСТАВЛЯЕТ их и ДОБАВЛЯЕТ рядом ЯРЛЫК
        НАХОДКИ целиком (`…: дерево …`), то есть докладывает одно и то же
        ДВАЖДЫ и вторым родом. Ставить ярлык ВМЕСТО не годится: такую мутацию
        убивает ПЕРВАЯ проверка, и ответ приходит о другом звене («убита НЕ
        ТЕМ»). Без этой сцены проверка второго ярлыка не закрывалась бы ничем
        (мутация M12 прогона #1420).
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ЯРЛЫК НАХОДКИ",
            mutation=(
                'ОТКАЗ (окно мутационного прибора) НЕ ИЗМЕРЕНО: {u}',
                'ОТКАЗ (окно мутационного прибора) НЕ ИЗМЕРЕНО: {u}\\n'
                'ОТКАЗ (окно мутационного прибора): дерево {u}'))

    def test_a_door_blind_to_a_treeless_path_is_not_satisfied(self):
        """Путь вне git молча зачтён за «чисто»."""
        why = self._expect(
            self.ca.NOT_SATISFIED, "НЕ ОПРЕДЕЛЯЕТСЯ",
            mutation=('            out["unmeasured"].append(f"дерево файла не определяется: {f}")\n'
                      '            continue',
                      '            continue'))
        self.assertIn("выданное за «чисто»", why)

    def test_a_door_that_trusts_the_delivery_tree_reader_is_not_satisfied(self):
        """Читатель взят ИЗ ДЕРЕВА ДОСТАВКИ — ось ADR-796.

        Мутация ставит деревья файлов ПЕРЕД деревом запущенного CLI, и
        подложный читатель объявляет мутанта чистым. Без этой сцены
        «единственная дверь» была бы прозой докстринга.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "ADR-796",
            mutation=("    candidates = [os.path.dirname(os.path.abspath(runner_file or __file__)),\n"
                      "                  os.path.dirname(MODULE_FILE)] + sorted(by_tree)",
                      "    candidates = sorted(by_tree) + [\n"
                      "        os.path.dirname(os.path.abspath(runner_file or __file__)),\n"
                      "        os.path.dirname(MODULE_FILE)]"))
        self.assertIn("подложный", why)

    def test_a_door_that_misreports_its_reader_is_not_satisfied(self):
        """Отказ ВЕРЕН, а провенанс двери назван ложно.

        Сцена с ПОДЛОЖНЫМ читателем мерит ИСХОД (дверь всё равно отказывает);
        эта мерит ОТЧЁТ: дверь продолжает спрашивать копию рядом с запущенным
        CLI, но ДОКЛАДЫВАЕТ читателя из дерева доставки. По такому отчёту
        вердикт нельзя перемерить — «о чьём дереве мне ответили» становится
        неизвестно (ADR-796), и молча.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ДОКЛАДЫВАЕТ читателя окна",
            mutation=('    out["reader"] = guard',
                      '    out["reader"] = candidates[-1]'))

    def test_a_silent_bypass_is_not_satisfied(self):
        """Осознанный обход перестал ПЕЧАТАТЬСЯ.

        Молчащий обход от неработающего гейта неотличим: уедет мутант, и в
        логе не будет ни строки о том, что дверь спрашивали.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "МОЛЧИТ",
            mutation=('        print(msg + "\\n(продолжаю: доставка из дерева под окном разрешена явно)",\n'
                      '              file=sys.stderr)\n'
                      '        return verdict',
                      '        return verdict'))

    def test_a_bypass_that_still_refuses_is_not_satisfied(self):
        """Обход объявлен, а снять отказ им нельзя."""
        self._expect(
            self.ca.NOT_SATISFIED, "allow=True",
            mutation=('    if allow:\n'
                      '        print(msg + "\\n(продолжаю: доставка из дерева под окном разрешена явно)",',
                      '    if False:\n'
                      '        print(msg + "\\n(продолжаю: доставка из дерева под окном разрешена явно)",'))

    def test_a_bypass_that_drops_the_measurement_is_not_satisfied(self):
        """Обход снял отказ ВМЕСТЕ с замером — мутант уехал бы молча."""
        self._expect(
            self.ca.NOT_SATISFIED, "вместе с ЗАМЕРОМ",
            mutation=("    verdict = mutation_window_verdict(all_files, runner_file=runner_file)\n"
                      "    if not verdict[\"findings\"] and not verdict[\"unmeasured\"]:\n"
                      "        return verdict",
                      "    verdict = mutation_window_verdict(all_files, runner_file=runner_file)\n"
                      "    if allow:\n"
                      "        return {\"findings\": [], \"unmeasured\": [], \"trees\": {},\n"
                      "                \"reader\": verdict[\"reader\"]}\n"
                      "    if not verdict[\"findings\"] and not verdict[\"unmeasured\"]:\n"
                      "        return verdict"))


class ProbeDoesNotPassBySubstring(unittest.TestCase):
    """ADR-333: проба не проходит упоминанием имени двери в прозе."""

    @classmethod
    def setUpClass(cls):
        cls.ca = _load_ca()

    def test_a_pusher_that_only_mentions_the_door_in_prose_is_unmeasured(self):
        """Имя двери в комментарии — не дверь.

        Мутация переименовывает САМУ функцию, оставляя её имя в прозе файла
        (а оно там встречается). Проба обязана ответить «НЕ ИЗМЕРЕНО», а не
        найти имя подстрокой.

        ⚠️ **ЯКОРЬ ПЕРЕСТАВЛЕН #1531 (инв. #16, обе половины).** Он держал
        ДОСЛОВНУЮ копию сигнатуры живого пушера, и ADR-1347 добавил двери
        ОБЪЯВЛЕННЫЙ род первого параметра (`all_files: list`) — якорь перестал
        находиться, проба честно ответила «встречается 0 раз(а), а не ровно
        один» и покраснела. Красна ВЕРНО и НЕ о предмете: мутант не применился
        вовсе. Предмет пробы («имя в прозе дверью не является») не тронут; взята
        НОВАЯ сигнатура, а проверка «ровно одно вхождение» сохранена — именно
        она это и поймала. Дословная копия чужой сигнатуры в якоре — тот же
        класс, что литеральная дата в фикстуре: взрывается от правки, к предмету
        отношения не имеющей.
        """
        root = _Root(mutation=("def enforce_no_delivered_mutant(all_files: list, allow: bool = False,",
                               "def enforce_no_delivered_mutant_renamed(all_files: list, allow: bool = False,"))
        try:
            self.assertTrue(root.applied, root.why)
            st, why = root.ask()
            self.assertEqual(st, self.ca.UNMEASURED, why)
            self.assertIn("enforce_no_delivered_mutant", why)
            self.assertIn("НЕ ИЗМЕРИТЬ", why)
        finally:
            root.close()

    def test_the_probe_names_the_door_by_value_not_by_string(self):
        """Проба ЗОВЁТ дверь значением — это и есть ось переписи ADR-1251.

        Перепись считает дверь «названной», только если проба обращается к
        ней `Attribute`/`Name`/строкой-АРГУМЕНТОМ зова; упоминание в
        докстринге не в счёт. Тест закрепляет форму, на которой стои́т
        вердикт переписи: подмени зов на `getattr` по собранному имени — и
        перепись перестанет видеть покрытие, а батарея об этом промолчала бы.
        """
        import ast
        src = (Path(self.ca.__file__)).read_text(encoding="utf-8")
        tree = ast.parse(src)
        fn = next((n for n in ast.walk(tree)
                   if isinstance(n, ast.FunctionDef)
                   and n.name == "_probe_" + _PROBE), None)
        self.assertIsNotNone(fn, "функции пробы нет в реестре-модуле")
        named = any(
            isinstance(n, ast.Attribute) and n.attr == "enforce_no_delivered_mutant"
            for n in ast.walk(fn))
        self.assertTrue(named,
                        "проба не обращается к `enforce_no_delivered_mutant` "
                        "атрибутом — перепись ADR-1251 не зачтёт покрытие")


if __name__ == "__main__":                                 # pragma: no cover
    unittest.main()
