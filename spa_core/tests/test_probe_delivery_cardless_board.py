"""Положительный контроль ПРОБЫ ПРИЁМКИ двери доставки ADR-1060/1062.

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_a_cardless_board"]``.
Дверь свою батарею уже имеет (``test_delivery_board_row.py`` и соседи); здесь
спрашивается другое: **различает ли проба исправную дверь от сломанной.**

Это ровно то, чего не хватало вилке ADR-1245: `enforce_delivery_board_row`
стои́т на пути одиннадцати зарегистрированных проб, поднимающих ``main()``
пушера, — но РАЗЛИЧАЕТ ли её хоть одна, было НЕ ИЗМЕРЕНО, и мутационный
прибор ADR-1246 ответил «нет»: дверь попала в предмет из четырёх. Проба без
этой батареи вернула бы вилку на шаг назад — «проба есть, краснеет ли она на
сломанной двери, НЕ ИЗМЕРЕНО».

Правило ADR-333/208: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ
звеном. Проба, никогда не видевшая сломанной двери, — украшение (дословно
`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Звено рвётся МУТАЦИЕЙ НАСТОЯЩЕГО пушера в одноразовом корне, а не подменой
объекта.** Проба ввозит пушер ПО ПУТИ из ``repo_root`` в момент зова, поэтому
monkeypatch импортированного модуля её не касается вовсе — контроль,
устроенный подменой, проверял бы собственную фикстуру. Каждая мутация
объявляется ПАРОЙ «что → на что» и применяется с проверкой
``src.count(old) == 1``: якорь, встречающийся дважды, даёт «НЕ ПРИМЕНЕНА», а
это НЕ «убита» (урок #1385в).

**Четыре якоря РАСТЯНУТЫ до строки, различающей двери, и это не украшение.**
Короткие формы (`if offenders and allow:` · `if not rows:` ·
`if os.path.basename(rel) in GENERATED_TRACKER_DOCS:` · `f"{names}.\\n"`)
стоя́т ДОСЛОВНО так же у дверей-соседей (ADR-886/889/1073/1239) — замер:
**5 · 2 · 3 · 2** вхождения, и короткая мутация вышла бы «НЕ ПРИМЕНЕНА»
(урок #1407б). Различает двери соседняя строка — та, что называет
`--allow-cardless-board` и доску.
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

_PROBE = "delivery_door_refuses_a_cardless_board"

#: Мутация двери: (якорь, замена). Каждая объявлена ВМЕСТЕ со своим убийцей —
#: тестом ниже, и ни один тест не делит мутацию с другим.
_FAIL_OPEN = ('    _BOARD_ROW_GATE["called"] = True',
              '    _BOARD_ROW_GATE["called"] = True\n    return []')


class _Root:
    """Одноразовый корень: пушер и дверь разбора (возможно мутированные)."""

    def __init__(self, *, mutation=None, parser_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1247ctl_")
        self.root = os.path.join(self.tmp, "root")
        self.applied = True
        self.why = ""
        os.makedirs(os.path.join(self.root, "scripts"), exist_ok=True)
        if "pusher" not in omit:
            self._copy(_ROOT / "push_to_github.py",
                       os.path.join(self.root, "push_to_github.py"), mutation)
        if "parser" not in omit:
            self._copy(_ROOT / "scripts" / "build_tracker_board.py",
                       os.path.join(self.root, "scripts",
                                    "build_tracker_board.py"),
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
        сцену git и от истории корня не зависит, и это утверждение проверяется,
        а не предполагается.
        """
        st, why = self.ca.PROBES[_PROBE](None, repo_root=str(_ROOT))
        self.assertEqual(st, self.ca.SATISFIED, why)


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

    # ── НЕ ИЗМЕРЕНО: три исхода различимы (инв. #17) ──

    def test_a_root_without_the_pusher_is_unmeasured(self):
        """«Файла НЕТ» и «файл есть, да не ввозится» — РАЗНЫЕ причины.

        Игла по ПУТИ двух причин не различает: сообщение `ImportError` путь
        тоже называет (урок #1407). Спрашивается ИМЕННО третий исход.
        """
        why = self._expect(self.ca.UNMEASURED, "push_to_github.py",
                           omit=("pusher",))
        self.assertIn("не найден", why,
                      "причина не называет ОТСУТСТВИЕ файла — «нет файла» "
                      "слито с «не ввозится»")
        self.assertNotIn("не ввезён", why)

    def test_a_root_without_the_board_parser_is_unmeasured(self):
        """Двери разбора нет ⇒ предпосылку сцены НЕ ИЗМЕРИТЬ.

        И это НЕ «дверь сломана»: своей копии правила «что доска утверждает о
        статусе» у пробы нет НАМЕРЕННО — разойдись она с генератором, проба
        считала бы согласием то, что гейт считает расхождением.
        """
        why = self._expect(self.ca.UNMEASURED, "build_tracker_board.py",
                           omit=("parser",))
        self.assertIn("не найден", why)

    def test_a_pusher_without_the_exit_code_is_unmeasured(self):
        """Снято ИМЯ, на котором стои́т отчёт о коде отказа оси 1."""
        self._expect(self.ca.UNMEASURED, "CARDLESS_BOARD_EXIT",
                     mutation=("CARDLESS_BOARD_EXIT = 17",
                               "CARDLESS_BOARD_EXIT_RENAMED = 17"))

    def test_a_parser_without_the_card_status_door_is_unmeasured(self):
        """Снята дверь оси 2: чем карточка объявляет статус, спросить нечем."""
        self._expect(self.ca.UNMEASURED, "card_status",
                     parser_mutation=("def card_status(",
                                      "def card_status_renamed("))

    def test_a_scene_the_parsing_door_reads_differently_is_unmeasured(self):
        """Предпосылка: доска сцены разобрана НЕ ТАК, как объявлено.

        Без этой сцены мутация «не сверять форму сцены» не закрывалась бы
        НИЧЕМ — то есть сверка была бы ИЗБЫТОЧНЫМ гейтом (урок ADR-1237), а
        не мерой. Сломай разбор строки — и моя доска перестаёт изображать
        «строка есть»; проба обязана сказать это, а не зачесть молчание двери
        за «дверь работает».
        """
        why = self._expect(
            self.ca.UNMEASURED, "предпосылка НЕ ОБЕСПЕЧЕНА",
            parser_mutation=("_BOARD_ROW = re.compile",
                             "_BOARD_ROW = re.compile(r'^НЕТ$') or re.compile"))
        self.assertIn("разобрана дверью", why)

    # ── НЕ ВЫПОЛНЕН: дверь сломана, и каждая поломка названа ──

    def test_a_door_that_returns_no_verdicts_is_not_satisfied(self):
        """ГЛАВНОЕ звено — та самая мутация fail-OPEN прибора ADR-1246.

        Дверь зовётся, отметка ``called`` ставится, а вердиктов не
        возвращается ни одного: дверь всегда говорит «чисто». Именно это
        поведение прибор ADR-1246 объявил НЕРАЗЛИЧИМЫМ одиннадцатью
        существующими пробами, и ровно его обязана поймать новая.
        """
        self._expect(self.ca.NOT_SATISFIED, "инв. #17",
                     mutation=_FAIL_OPEN)

    def test_a_door_that_never_refuses_axis_one_is_not_satisfied(self):
        """Ось 1 перестала ПОДНИМАТЬ отказ.

        Мутация оставляет построение исключения на месте и убирает `raise`:
        «объект отказа создан» и «доставка остановлена» — разные утверждения.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
            mutation=("        raise DeliveredCardHasNoBoardRow(",
                      "        DeliveredCardHasNoBoardRow("))
        self.assertIn("inbox-scene-1247-absent.md", why,
                      "проба не назвала карточку сцены")

    def test_a_door_that_never_refuses_axis_two_is_not_satisfied(self):
        """Ось 2 (ADR-1062) перестала поднимать СВОЙ отказ.

        «Индекс её называет» и «называет ВЕРНО» — разные утверждения, и
        зелёная ось 1 про второе не говорит ничего.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ДРУГОЙ статус",
            mutation=("        raise DeliveredCardBoardStatusDiffers(",
                      "        DeliveredCardBoardStatusDiffers("))

    def test_a_door_that_asks_the_board_on_origin_is_not_satisfied(self):
        """НЕСУЩАЯ половина ADR-1060 п. 2: доска спрошена НЕ ТАМ.

        Мутация выключает ветку «доска УЕЗЖАЕТ этим пушем», и дверь начинает
        судить по доске, лежащей на origin. Такая дверь отказывает РОВНО той
        доставке, которая класс и чинит, — то есть краснеет на починке.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "ПОСЛЕ доставки",
            mutation=('        if key.replace(os.sep, "/").endswith(BOARD_REL):',
                      '        if False:'))
        self.assertIn("ОТКАЗЫВАЕТ", why)

    def test_a_door_that_collapses_the_two_axes_is_not_satisfied(self):
        """Ось 1 объявлена родом оси 2: «строки нет» стало «статус другой».

        Сложи их — и ответ ADR-1060 перестал бы быть различимым: «строки нет
        вовсе» есть утверждение сильнее, и чинить по нему будут не то.

        **Первая редакция этой мутации подменяла РОД вердикта**
        (``"state": "absent"`` → ``"status_differs"``) и дверь при этом ПАДАЛА
        `KeyError: 'card_says'` — то есть была «убита `error`-ом», а это НЕ
        УБИТА: падение защитой не является, и проба его честно назвала
        поломкой, а не схлопыванием осей. Мутация переписана так, чтобы дверь
        работала и отвечала НЕ ТОЙ осью: ось 1 поднимает исключение оси 2.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "различимы",
            mutation=("        raise DeliveredCardHasNoBoardRow(",
                      "        raise DeliveredCardBoardStatusDiffers("))

    def test_a_door_that_refuses_an_unparsed_board_is_not_satisfied(self):
        """Снят третий исход: доска без строк стала «строки нет».

        Один непонятый файл запер бы ВЕСЬ набор, а «неизвестно, какая строка
        является строкой карточки» не есть «строки нет» (инв. #17).

        **Якорь РАСТЯНУТ** до комментария: короткая форма `if not rows:`
        стои́т так же у двери реестра ADR-889 (замер: 2 вхождения).
        """
        self._expect(
            self.ca.NOT_SATISFIED, "НИ ОДНОЙ",
            mutation=('        if not rows:\n            # Ни одной строки в '
                      'объявленной форме ⇒ неизвестно, какая строка',
                      '        if False:\n            # Ни одной строки в '
                      'объявленной форме ⇒ неизвестно, какая строка'))

    def test_a_door_that_judges_a_card_without_a_status_is_not_satisfied(self):
        """Карточка БЕЗ поля ``status:`` зачтена за расхождение.

        «Поля нет» и «статус совпал» суть разные состояния карточки: доске
        нечего подтверждать, и отказ здесь судил бы замер, которого не было.
        """
        self._expect(self.ca.NOT_SATISFIED, "поля `status:` нет",
                     mutation=("        if said_by_card is None:",
                               "        if False:"))

    def test_a_door_whose_named_bypass_does_not_work_is_not_satisfied(self):
        """Снят НАЗВАННЫЙ обход оси 1 — отказ стал непреодолимым.

        **Якорь РАСТЯНУТ** до строки с именем флага: короткая форма
        `if offenders and allow:` стои́т так же у четырёх дверей-соседей
        (замер: 5 вхождений), и короткая мутация вышла бы «НЕ ПРИМЕНЕНА».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "--allow-cardless-board",
            mutation=('    if offenders and allow:\n        print("    ⚠️  '
                      '--allow-cardless-board: доска уезжающую карточку не "',
                      '    if offenders and False:\n        print("    ⚠️  '
                      '--allow-cardless-board: доска уезжающую карточку не "'))

    def test_a_door_whose_axis_two_bypass_does_not_work_is_not_satisfied(self):
        """Снят названный обход оси 2."""
        self._expect(
            self.ca.NOT_SATISFIED, "--allow-stale-board-status",
            mutation=("    if stale and allow_stale_status:",
                      "    if stale and False:"))

    def test_a_door_that_judges_the_board_itself_is_not_satisfied(self):
        """Снят охват: дверь судит САМУ доску как карточку.

        Доска строки о себе не несёт по построению, поэтому дверь без этого
        отсева отказывала бы КАЖДОЙ доставке доски — краснота на верном
        состоянии.

        **Якорь РАСТЯНУТ** до комментария: короткая форма стои́т так же у
        дверей ADR-1220 и ADR-1243 (замер: 3 вхождения).

        **Эта мутация и ЗАСТАВИЛА переставить сцены в самой пробе.** Пока
        охват спрашивался ПОСЛЕДНИМ, мутанта убивала ЧУЖАЯ сцена («уезжающая
        доска со строкой»): доска, ставшая карточкой, строки о себе не несёт,
        поэтому дверь отказывала ВЕРНО, но вердикт пробы называл не то звено —
        класс «убита НЕ ТЕМ» (урок #1411). Охват спрашивается сразу за базой.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ВНЕ охвата",
            mutation=('        if os.path.basename(rel) in '
                      'GENERATED_TRACKER_DOCS:\n            continue          '
                      '            # сама доска строки о себе не несёт',
                      '        if True is False:\n            continue        '
                      '              # сама доска строки о себе не несёт'))

    def test_a_refusal_whose_head_names_no_card_is_not_satisfied(self):
        """Отказ есть, а ГОЛОВА его карточку не называет.

        Это сцена, без которой НЕ ЗАКРЫВАЛАСЬ БЫ тавтология: проба, читающая
        подстроку по ВСЕМУ тексту отказа, нашла бы имя карточки в хвосте
        (хвост РАССКАЗЫВАЕТ про замер 47/400 и печатает команду починки) и
        объявила дверь исправной, хотя читатель видит ПЕРВУЮ строку и чинить
        по ней ничего не может (урок #1411б).

        **Якорь РАСТЯНУТ**: короткая форма `f"{names}.\\n"` стои́т так же у
        двери реестра ADR-889 (замер: 2 вхождения).
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ГОЛОВЕ отказа",
            mutation=('            f"{names}.\\n"\n            f"Доска взята '
                      'оттуда, где она окажется после доставки: "',
                      '            f"карточки.\\n"\n            f"Доска взята '
                      'оттуда, где она окажется после доставки: "'))


if __name__ == "__main__":                                  # pragma: no cover
    unittest.main()
