"""Положительный контроль ПРОБЫ ПРИЁМКИ двери `enforce_owner_choice_authorship`.

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_an_unattributed_owner_choice"]``
(ADR-1255). У самой двери батареи есть
(`spa_core/tests/test_owner_choice_writer_gate.py`,
`spa_core/tests/test_three_outcome_readers_distinguish.py`); здесь
спрашивается другое: **различает ли проба исправную дверь от сломанной.**

Правило ADR-333/208: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ
звеном. Проба, никогда не видевшая сломанной двери, — украшение (дословно
`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Звено рвётся МУТАЦИЕЙ НАСТОЯЩЕГО пушера и НАСТОЯЩЕГО второго CLI в
одноразовом корне, а не подменой объекта.** Проба ввозит оба ПО ПУТИ из
``repo_root`` в момент зова, поэтому monkeypatch импортированного модуля её не
касается вовсе — контроль, устроенный подменой, проверял бы собственную
фикстуру. Каждая мутация объявляется ПАРОЙ «что → на что» и применяется с
проверкой ``src.count(old) == 1``: якорь, встречающийся дважды, даёт
«НЕ ПРИМЕНЕНА», а это НЕ «убита» (урок #1385в). У ЭТОЙ двери уникальность
якоря особенно дорога: блок
``if allow: print(...); return True`` стои́т в ней ТРИ РАЗА — дважды с отступом
8 и один раз с отступом 4, — и восьмипробельный СОДЕРЖИТ четырёхпробельный как
подстроку (урок #1422б), поэтому каждый такой якорь включает соседнюю строку,
а отдельный тест ниже мерит применимость ВСЕХ объявленных мутаций.

**Сцены пробы СИНТЕТИЧЕСКИЕ и живут в своём tempdir**, поэтому ответ не
зависит ни от живого дерева, ни от сегодняшних карточек: возьми проба
настоящего ``scripts/check_owner_choice_authorship.py`` — он спросил бы
``origin/main`` о настоящей тетради, и батарея краснела бы от чужой работы и
от глубины клона, а не от двери.

**Чего эта батарея НЕ покрывает, и это сказано вслух:** проверки ПРЕДПОСЫЛОК
пробы (сторож каждой сцены отвечает объявленным кодом) ни одной мутацией
ДВЕРИ не покрыты по построению — их читатель есть синтетический сторож самой
пробы, и источник их поломки лежит ВНЕ поверхности мутаций двери. Это НЕ
«избыточный гейт» (ADR-1237), а названная граница меры.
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

_PROBE = "delivery_door_refuses_an_unattributed_owner_choice"


def _load_ca():
    import sys
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from spa_core.monitoring import card_acceptance as ca
    return ca


class _Root:
    """Одноразовый корень: пушер и второй CLI (возможно мутированные).

    Сторожа подписи (`scripts/check_owner_choice_authorship.py`) в корне НЕТ
    намеренно: проба строит своего, синтетического, в каждой сцене. Будь он
    здесь — мутация «брать сторожа не от `runner_file`» нашла бы настоящего, и
    ответ сцены зависел бы от того, что сегодня лежит в тетради.
    """

    def __init__(self, *, mutation=None, batch_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1255ctl_")
        self.root = os.path.join(self.tmp, "root")
        self.applied = True
        self.why = ""
        os.makedirs(self.root, exist_ok=True)
        self.ca = _load_ca()

        if "pusher" not in omit:
            self._copy(_ROOT / "push_to_github.py",
                       os.path.join(self.root, "push_to_github.py"), mutation)
        if "batch" not in omit:
            self._copy(_ROOT / "push_to_github_batch.py",
                       os.path.join(self.root, "push_to_github_batch.py"),
                       batch_mutation)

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


# ── Куски НАСТОЯЩЕЙ двери, от которых строятся мутации ──────────────────────

_TRIGGER = ("    if not cards:\n"
            "        return False\n")

_GUARD_PATH = (
    "    base = os.path.dirname(os.path.abspath(runner_file or __file__))\n"
    '    guard = os.path.join(base, "scripts", "check_owner_choice_authorship.py")\n')

_CALL = ('    rc = subprocess.run([sys.executable, guard, "--root", base,\n'
         '                         "--files", *[str(f) for f in all_files]]).returncode\n')

#: Якорь РАСШИРЕН предыдущей строкой: `if rc == 0: return True` стои́т в
#: пушере у ТРЁХ дверей ДОСЛОВНО, и уникальность в СПАНЕ не есть
#: уникальность в ФАЙЛЕ (урок #1422а; замер #1423: 3 вхождения).
_CLEAN_BRANCH = (
    "    # (fail-CLOSED), ПРИЧИНА — нет, а по причине чинят.\n"
    "    if rc == 0:\n        return True\n")

_FIND_MSG = (
    '        msg = (f"ОТКАЗ (запись ответа владельца, rc={rc}): НАХОДКА — набор не доставлен. "\n'
    '               f"Ответ владельца пишет ТОЛЬКО владелец — кнопкой, через "\n'
    '               f"`owner_answer.record_owner_answer` (инвариант #14). Безымянное значение на "\n'
    '               f"origin чинится названным маршрутом "\n'
    '               f"(`spa_core/owner_queue/owner_answer.repair_unattributed_choice`), а не правкой "\n'
    '               f"файла руками; осознанно продолжить — --allow-owner-choice-write "\n'
    '               f"(или SPA_PUSH_ALLOW_OWNER_CHOICE_WRITE=1).")\n')

#: Якорь обхода НАХОДКИ: один `if allow:` блок от трёх одинаковых отличает
#: ТОЛЬКО соседняя строка (`raise OwnerChoiceUnattributed`).
_FIND_RAISE = ("        print(msg, file=sys.stderr)\n"
               "        raise OwnerChoiceUnattributed(msg)\n")

_FIND_ALLOW = (
    '        if allow:\n'
    '            print(msg + "\\n(продолжаю: запись owner_choice разрешена явно)", file=sys.stderr)\n'
    "            return True\n"
    "        print(msg, file=sys.stderr)\n"
    "        raise OwnerChoiceUnattributed(msg)\n")

_RC2_BRANCH = ('    if rc == 2:\n'
               '        why = "сторож ответил «НЕ ИЗМЕРЕНО» своим кодом"\n')

_VOCAB_BRANCH = ('    else:\n'
                 '        why = (f"сторож ответил кодом {rc}, которого нет в его словаре "\n'
                 '               f"(CLEAN, FINDING, UNMEASURED = 0, 1, 2)")\n')

_UNM_MSG = (
    '    msg = (f"ОТКАЗ (запись ответа владельца, rc={rc}): НЕ ИЗМЕРЕНО — {why}. Про подделку "\n'
    '           f"записи НЕ СКАЗАНО НИЧЕГО: отказ здесь fail-CLOSED именно потому, что "\n')

_UNM_ALLOW = (
    '    if allow:\n'
    '        print(msg + "\\n(продолжаю: запись owner_choice разрешена явно)", file=sys.stderr)\n'
    "        return True\n"
    "    print(msg, file=sys.stderr)\n"
    "    raise OwnerChoiceUnmeasured(msg)\n")

_NO_GUARD_MSG = (
    '        msg = (f"ОТКАЗ (запись ответа владельца): сторож {guard} не найден — подделку "\n'
    '               f"записи измерить нечем, а карточки в наборе есть (fail-CLOSED). "\n')

#: Якорь ветки «сторожа нет» различим ТОЛЬКО по своему комментарию — сам
#: `raise OwnerChoiceUnmeasured(msg)` стои́т в двери дважды.
_NO_GUARD_RAISE = (
    "        # продолжает ловить и этот исход; меняется РОВНО названная причина.\n"
    "        raise OwnerChoiceUnmeasured(msg)\n")

_NO_GUARD_ALLOW = (
    '        if allow:\n'
    '            print(msg + "\\n(продолжаю: запись owner_choice разрешена явно)", file=sys.stderr)\n'
    "            return True\n"
    "        print(msg, file=sys.stderr)\n"
    "        # ВТОРОЙ САЙТ ТОГО ЖЕ КЛАССА, что ADR-871 закрыл ниже (замер #1423, ADR-1255).\n")

_SUBCLASS = "class OwnerChoiceUnmeasured(OwnerChoiceUnattributed):\n"

_UNM_EXIT = "OWNER_CHOICE_UNMEASURED_EXIT = 14\n"


# ── Мутации, каждая со своим ОБЪЯВЛЕННЫМ убийцей ────────────────────────────

# ── СЛОВАРЬ ДВЕРИ (предпосылка, спрашивается ДО сцен) ──

#: Коды РАВНЫ ⇒ «подделка» и «подделку измерить нечем» неразличимы машиной.
M_EXIT_CODES_EQUAL = (_UNM_EXIT, "OWNER_CHOICE_UNMEASURED_EXIT = 8\n")

#: Неизмеренное ПЕРЕСТАЁТ быть подклассом ⇒ прежние ловящие начнут его
#: ПРОПУСКАТЬ. Убийца — ПРЕДПОСЫЛКА, а не сцена: `except` самой пробы такое
#: исключение не поймает, и сцена доложила бы «дверь УПАЛА», то есть красным
#: стал бы СОСЕДНИЙ исход при неназванном предмете.
M_NOT_A_SUBCLASS = (_SUBCLASS, "class OwnerChoiceUnmeasured(Exception):\n")

# ── ТРИГГЕР ──

#: Триггер выключён ⇒ дверь не судит НИЧЕГО. Убийца — сцена ЧЕСТНОГО набора
#: (порядок сцен есть часть меры: база идёт ПЕРВОЙ и этого не видит).
M_TRIGGER_OFF = (_TRIGGER, "    if True:\n        return False\n")

#: Триггер широк ⇒ пуш БЕЗ карточек платит вопросом к origin о тетради.
M_TRIGGER_WIDE = (_TRIGGER, "    if False:\n        return False\n")

#: Вердикт верный (`False`), а сторож ПОТРЕВОЖЕН — ловится только тем, что
#: проба смотрит, звали ли сторожа.
M_ASKS_WITHOUT_CARDS = (
    _TRIGGER,
    "    if not cards:\n"
    "        subprocess.run([sys.executable, os.path.join(\n"
    "            os.path.dirname(os.path.abspath(runner_file or __file__)),\n"
    '            "scripts", "check_owner_choice_authorship.py"),\n'
    '            "--root", ".", "--files", *[str(f) for f in all_files]])\n'
    "        return False\n")

M_REFUSES_WITHOUT_CARDS = (
    _TRIGGER,
    "    if not cards:\n"
    '        raise OwnerChoiceUnattributed("ОТКАЗ (запись ответа владельца, '
    'rc=0): карточек нет")\n')

M_CRASHES_WITHOUT_CARDS = (
    _TRIGGER,
    "    if not cards:\n"
    '        raise RuntimeError("мутация: поломка вместо вердикта")\n')

# ── ЧИСТО / НАХОДКА ──

M_CLEAN_VERDICT_IS_NOT_TRUE = (
    _CLEAN_BRANCH,
    _CLEAN_BRANCH.replace("        return True\n", "        return False\n"))

M_CLEAN_BRANCH_INVERTED = (
    _CLEAN_BRANCH,
    _CLEAN_BRANCH.replace("    if rc == 0:\n", "    if rc != 0:\n"))

#: `raise` снят ⇒ управление ПРОВАЛИВАЕТСЯ в хвост, и rc=1 отказывает РОДОМ
#: НЕИЗМЕРЕННОГО. Отказ остаётся — меняется ПРИЧИНА, а по причине чинят.
M_FINDING_FALLS_INTO_THE_UNMEASURED_BRANCH = (
    _FIND_RAISE,
    "        print(msg, file=sys.stderr)\n"
    "        OwnerChoiceUnattributed(msg)\n")

#: ПРЯМАЯ инверсия предмета ADR-1255 с другой стороны: ИЗМЕРЕННАЯ подделка
#: докладывается кодом НЕИЗМЕРЕННОГО (14 вместо 8).
M_FINDING_IS_REPORTED_AS_UNMEASURED = (
    _FIND_RAISE,
    "        print(msg, file=sys.stderr)\n"
    "        raise OwnerChoiceUnmeasured(msg)\n")

M_FINDING_LABEL_DROPPED = (
    _FIND_MSG,
    _FIND_MSG.replace('f"ОТКАЗ (запись ответа владельца, rc={rc}): НАХОДКА — '
                      'набор не доставлен. "',
                      'f"запись ответа владельца (rc={rc}): НАХОДКА — '
                      'набор не доставлен. "'))

M_FINDING_WORD_DROPPED = (
    _FIND_MSG,
    _FIND_MSG.replace("НАХОДКА — набор не доставлен", "набор не доставлен"))

M_FINDING_RC_NOT_NAMED = (
    _FIND_MSG,
    _FIND_MSG.replace("rc={rc}): НАХОДКА", "rc=не скажу): НАХОДКА"))

M_FINDING_WAY_UP_DROPPED = (
    _FIND_MSG,
    _FIND_MSG.replace(
        "(`spa_core/owner_queue/owner_answer.repair_unattributed_choice`), а не правкой ",
        "названным маршрутом, а не правкой "))

M_FINDING_RULE_DROPPED = (
    _FIND_MSG,
    _FIND_MSG.replace("Ответ владельца пишет ТОЛЬКО владелец — кнопкой, через ",
                      "Ответ владельца пишется кнопкой, через "))

#: Находка НАДЕВАЕТ слова неизмеренного ⇒ третий исход слит с находкой в прозе.
M_FINDING_WEARS_THE_UNMEASURED_WORDS = (
    _FIND_MSG,
    _FIND_MSG.replace("НАХОДКА — набор не доставлен",
                      "НАХОДКА, НЕ ИЗМЕРЕНО — набор не доставлен"))

# ── rc=2: НЕИЗМЕРЕННОЕ ──

M_UNMEASURED_FAILS_OPEN = (_RC2_BRANCH,
                           "    if rc == 2:\n        return True\n")

M_UNMEASURED_WORD_DROPPED = (
    _UNM_MSG, _UNM_MSG.replace("НЕ ИЗМЕРЕНО — {why}", "не смотрели — {why}"))

#: Слово НАХОДКИ встаёт ПОСЛЕ ярлыка — иначе мутацию убивала бы проверка
#: ЯРЛЫКА, а проверка СЛОВА осталась бы избыточным гейтом (ADR-1237).
M_UNMEASURED_WEARS_THE_FINDING_WORD = (
    _UNM_MSG,
    _UNM_MSG.replace("записи НЕ СКАЗАНО НИЧЕГО:",
                     "записи НЕ СКАЗАНО НИЧЕГО, НАХОДКА:"))

#: Код возврата сторожа ВШИТ константой. Сцена rc=2 этого НЕ ловит вовсе —
#: ловит только сцена «код ВНЕ словаря», где настоящий rc равен 7.
M_RC_HARDCODED_AS_TWO = (
    _UNM_MSG, _UNM_MSG.replace("rc={rc}): НЕ ИЗМЕРЕНО", "rc=2): НЕ ИЗМЕРЕНО"))

# ── КОД ВНЕ СЛОВАРЯ СТОРОЖА ──

#: Неизвестный код СХЛОПНУТ в rc=2 ⇒ «сторож ответил, чего не объявлял»
#: докладывается как «сторож сказал НЕ ИЗМЕРЕНО». Ловит только сцена vocab.
M_VOCAB_COLLAPSED_INTO_RC2 = (_RC2_BRANCH,
                              _RC2_BRANCH.replace("if rc == 2:", "if rc >= 2:"))

M_VOCAB_CAUSE_DROPPED = (
    _VOCAB_BRANCH,
    _VOCAB_BRANCH.replace("которого нет в его словаре ",
                          "и это неважно "))

# ── СТОРОЖА НЕТ: предмет ADR-1255 ──

M_NO_GUARD_FAILS_OPEN = (_NO_GUARD_RAISE,
                         "        # мутация: fail-OPEN\n        return True\n")

#: ПРЕДМЕТ ADR-1255: ветка «измерить нечем» снова докладывается кодом
#: НАХОДКИ (8). Ровно то состояние, которое было на `origin/main` до #1423.
M_NO_GUARD_IS_REPORTED_AS_A_FINDING = (
    _NO_GUARD_RAISE,
    "        # мутация: возврат к состоянию до ADR-1255\n"
    "        raise OwnerChoiceUnattributed(msg)\n")

M_NO_GUARD_LABEL_DROPPED = (
    _NO_GUARD_MSG,
    _NO_GUARD_MSG.replace('f"ОТКАЗ (запись ответа владельца): сторож {guard} '
                          'не найден — подделку "',
                          'f"запись ответа владельца: сторож {guard} '
                          'не найден — подделку "'))

M_NO_GUARD_MARK_DROPPED = (
    _NO_GUARD_MSG,
    _NO_GUARD_MSG.replace("записи измерить нечем, а карточки",
                          "записи не смотрели, а карточки"))

M_NO_GUARD_HIDES_THE_PATH = (
    _NO_GUARD_MSG,
    _NO_GUARD_MSG.replace("сторож {guard} не найден", "сторож не найден"))

M_NO_GUARD_WEARS_THE_FINDING_WORD = (
    _NO_GUARD_MSG,
    _NO_GUARD_MSG.replace("не найден — подделку ",
                          "не найден — НАХОДКА, подделку "))

# ── ПОРЦИЯ И КОРЕНЬ ──

#: Отбор карточек из ТРИГГЕРА превращён в ФИЛЬТР ВХОДА ⇒ сторож не видит
#: остальной набор, и удаление в невидимом файле не судится вовсе.
M_PAYLOAD_NARROWED_TO_CARDS = (
    _CALL,
    '    rc = subprocess.run([sys.executable, guard, "--root", base,\n'
    '                         "--files", *[str(f) for f in cards]]).returncode\n')

#: `--root` отдан каталогу ВЫЗОВА ⇒ сторож судит о ЧУЖОМ origin.
M_ROOT_IS_THE_CWD = (
    _CALL,
    '    rc = subprocess.run([sys.executable, guard, "--root", os.getcwd(),\n'
    '                         "--files", *[str(f) for f in all_files]]).returncode\n')

# ── СТОРОЖ ИЗ ДЕРЕВА ЗАПУЩЕННОГО ПУШЕРА (ADR-796) ──

#: ЖЁСТКАЯ форма: убийца — сцена ЧЕСТНОГО набора (в нейтральном каталоге
#: сторожа нет вовсе, и дверь уходит в ветку «сторожа нет»).
M_GUARD_FROM_CWD = (
    _GUARD_PATH,
    "    base = os.getcwd()\n"
    '    guard = os.path.join(base, "scripts", "check_owner_choice_authorship.py")\n')

#: МЯГКАЯ форма того же: дверь ПРЕДПОЧИТАЕТ сторожа из каталога вызова, когда
#: он там есть. Без неё сцена подложного сторожа была бы избыточным гейтом.
M_CWD_PREFERRED = (
    _GUARD_PATH,
    "    base = os.path.dirname(os.path.abspath(runner_file or __file__))\n"
    '    _cwd_guard = os.path.join(os.getcwd(), "scripts",\n'
    '                              "check_owner_choice_authorship.py")\n'
    "    guard = (_cwd_guard if os.path.isfile(_cwd_guard)\n"
    '             else os.path.join(base, "scripts",\n'
    '                               "check_owner_choice_authorship.py"))\n')

# ── ОСОЗНАННЫЙ ОБХОД: три рода, и у каждого свой сайт ──

M_BYPASS_DEAD_ON_FINDING = (
    _FIND_ALLOW, _FIND_ALLOW.replace("            return True\n",
                                     "            pass\n"))

M_BYPASS_SILENT_ON_FINDING = (
    _FIND_ALLOW,
    "        if allow:\n"
    "            return True\n"
    "        print(msg, file=sys.stderr)\n"
    "        raise OwnerChoiceUnattributed(msg)\n")

M_BYPASS_DEAD_ON_UNMEASURED = (
    _UNM_ALLOW, _UNM_ALLOW.replace("        return True\n", "        pass\n"))

M_BYPASS_SILENT_ON_UNMEASURED = (
    _UNM_ALLOW,
    "    if allow:\n"
    "        return True\n"
    "    print(msg, file=sys.stderr)\n"
    "    raise OwnerChoiceUnmeasured(msg)\n")

M_BYPASS_DEAD_ON_NO_GUARD = (
    _NO_GUARD_ALLOW, _NO_GUARD_ALLOW.replace("            return True\n",
                                             "            pass\n"))

M_BYPASS_SILENT_ON_NO_GUARD = (
    _NO_GUARD_ALLOW,
    "        if allow:\n"
    "            return True\n"
    "        print(msg, file=sys.stderr)\n"
    "        # ВТОРОЙ САЙТ ТОГО ЖЕ КЛАССА, что ADR-871 закрыл ниже (замер #1423, ADR-1255).\n")

# ── ВВОЗ И ТОЖДЕСТВО РЕАЛИЗАЦИИ ──

M_PUSHER_DOES_NOT_IMPORT = (
    "OWNER_CHOICE_INTERLOCK_EXIT = 8\n",
    'OWNER_CHOICE_INTERLOCK_EXIT = 8\nraise RuntimeError("мутация: ввоз сорван")\n')

#: Пушер теряет ИМЯ кода отказа, а второй CLI его ВШИВАЕТ — иначе ввоз
#: второго CLI сорвался бы раньше, и красным оказался бы ДРУГОЙ исход.
M_EXIT_NAME_RENAMED = (_UNM_EXIT, "OWNER_CHOICE_UNMEASURED_EXIT_RENAMED = 14\n")
MB_EXIT_NAME_INLINED = (
    "OWNER_CHOICE_UNMEASURED_EXIT = _root_push.OWNER_CHOICE_UNMEASURED_EXIT\n",
    "OWNER_CHOICE_UNMEASURED_EXIT = 14\n")

MB_SECOND_CLI_HAS_ITS_OWN_DOOR = (
    "enforce_owner_choice_authorship = _root_push.enforce_owner_choice_authorship\n",
    "def enforce_owner_choice_authorship(*a, **k):\n    return True\n")

#: Форма, из-за которой отказ уходит под ЧУЖИМ кодом: канон бросает СВОЙ
#: класс, а `except` второго CLI ловит ОДНОИМЁННЫЙ, но другой объект.
MB_SECOND_CLI_HAS_ITS_OWN_EXCEPTION = (
    "OwnerChoiceUnattributed = _root_push.OwnerChoiceUnattributed\n",
    "class OwnerChoiceUnattributed(Exception):\n    pass\n")

#: Имя канона ТЕРЯЕТСЯ, но ПОСЛЕ всех псевдонимов: поставь это стирание
#: раньше — и ввоз второго CLI сорвался бы на следующем же псевдониме, то
#: есть красным оказался бы СОСЕДНИЙ исход («не ввезён»), а не предмет.
MB_CANON_NOT_NAMED = (
    'if __name__ == "__main__":\n',
    '_root_push = None\n\n\nif __name__ == "__main__":\n')

MB_EXIT_CODE_ABSENT = (
    "OWNER_CHOICE_UNMEASURED_EXIT = _root_push.OWNER_CHOICE_UNMEASURED_EXIT\n",
    "")


#: ВСЕ объявленные мутации — перечень ЗАМКНУТ и читается тестом применимости.
_PUSHER_MUTATIONS = {
    name: value for name, value in sorted(globals().items())
    if name.startswith("M_") and isinstance(value, tuple)
}
_BATCH_MUTATIONS = {
    name: value for name, value in sorted(globals().items())
    if name.startswith("MB_") and isinstance(value, tuple)
}


class ProbeIsRegisteredAndGreenOnAWholeCircuit(unittest.TestCase):
    """Зелёная половина: целый контур обязан давать ``satisfied``."""

    @classmethod
    def setUpClass(cls):
        cls.ca = _load_ca()

    def test_python_can_run_a_child(self):
        """Предпосылка батареи ИЗМЕРЯЕТСЯ, а не предполагается.

        Сцены пробы стоя́т на ДОЧЕРНЕМ процессе: синтетический сторож подписи
        отвечает кодом возврата. Не поднимается ребёнок ⇒ батарея мерит
        НИЧЕГО, и молчание было бы «не измерено», выданным за «прошло».
        """
        import sys
        proc = subprocess.run([sys.executable, "-c", "raise SystemExit(7)"],
                              capture_output=True, timeout=120)
        self.assertEqual(proc.returncode, 7,
                         "дочерний python не отдаёт код возврата — сцены "
                         "пробы не поднять, батарея НЕ ИЗМЕРЯЕТ ничего")

    def test_the_probe_is_registered(self):
        self.assertIn(_PROBE, self.ca.PROBES)

    def test_an_unmutated_root_is_satisfied(self):
        """Целый контур: настоящая дверь + настоящий второй CLI ⇒ satisfied.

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

    def test_the_green_verdict_names_both_exit_codes_of_the_door(self):
        """Вердикт называет ОБА КОДА — ось переписи ADR-1251.

        Проба заводилась, чтобы вывести дверь из вилки, которую перепись
        ключует КОДОМ; у ЭТОЙ двери кодов два (8 и 14), и вердикт, назвавший
        один, не сверить с переписью по второму.
        """
        root = _Root()
        try:
            st, why = root.ask()
            self.assertEqual(st, self.ca.SATISFIED, why)
            self.assertIn("код 8", why)
            self.assertIn("кодом 14", why)
        finally:
            root.close()

    def test_the_probe_restores_the_working_directory(self):
        """Каталог вызова — ВХОД пробы, и она обязана его ВЕРНУТЬ.

        Сцена ADR-796 уходит в каталог с подложным сторожем. Не вернись
        проба назад — следующий тест прогона мерил бы ЧУЖОЙ каталог, то есть
        соседа по процессу (`.claude/rules/deployment.md`, § «СОСЕД ПО
        ПРОЦЕССУ»).
        """
        root = _Root()
        was = os.getcwd()
        try:
            st, why = root.ask()
            self.assertEqual(st, self.ca.SATISFIED, why)
            self.assertEqual(os.getcwd(), was,
                             "проба оставила процесс в чужом каталоге")
        finally:
            os.chdir(was)
            root.close()

    def test_every_declared_mutation_applies_exactly_once(self):
        """«НЕ ПРИМЕНЕНА» ≠ «убита», и у ЭТОЙ двери якоря особенно хрупки.

        Блок обхода стои́т в двери ТРИ раза, и восьмипробельный СОДЕРЖИТ
        четырёхпробельный как подстроку (урок #1422б). Тест мерит ВСЕ
        объявленные якоря сразу: иначе половина спецификации могла бы молча
        не примениться, а прогон читался бы как успех.
        """
        pusher_src = (_ROOT / "push_to_github.py").read_text(encoding="utf-8")
        batch_src = (_ROOT / "push_to_github_batch.py").read_text(
            encoding="utf-8")
        self.assertTrue(_PUSHER_MUTATIONS, "перечень мутаций ПУСТ — батарея "
                                           "мерит НИЧЕГО")
        bad = {name: pusher_src.count(old)
               for name, (old, _new) in _PUSHER_MUTATIONS.items()
               if pusher_src.count(old) != 1}
        bad.update({name: batch_src.count(old)
                    for name, (old, _new) in _BATCH_MUTATIONS.items()
                    if batch_src.count(old) != 1})
        self.assertEqual(bad, {}, f"якоря не применимы РОВНО один раз: {bad}")


class ProbeReddensOnEveryBrokenLink(unittest.TestCase):
    """Красная половина: на КАЖДОМ порванном звене — и звено НАЗВАНО."""

    @classmethod
    def setUpClass(cls):
        cls.ca = _load_ca()

    def _expect(self, state, needle, **kw):
        root = _Root(**kw)
        was = os.getcwd()
        try:
            if not root.applied:
                self.fail(f"мутация НЕ ПРИМЕНЕНА ({root.why}) — это НЕ "
                          f"«убита»")
            st, why = root.ask()
            self.assertEqual(st, state,
                             f"ожидался {state}, пришло {st}: {why}")
            self.assertIn(needle, why)
            return why
        finally:
            os.chdir(was)
            root.close()

    # ── НЕ ИЗМЕРЕНО: три исхода различимы (инв. #17) ──

    def test_a_root_without_the_pusher_is_unmeasured(self):
        """«Файла НЕТ» — своя причина, и она НАЗВАНА."""
        self._expect(self.ca.UNMEASURED, "push_to_github.py",
                     omit=("pusher",))

    def test_a_root_without_the_second_cli_is_unmeasured(self):
        self._expect(self.ca.UNMEASURED, "push_to_github_batch.py",
                     omit=("batch",))

    def test_a_pusher_that_does_not_import_is_unmeasured_by_its_own_cause(self):
        """«Файл есть, да не ввозится» — ДРУГАЯ причина, чем «файла нет».

        Игла по ПУТИ их не различает: сообщение об ошибке ввоза путь тоже
        называет. Спрашивается ПРИЧИНА.
        """
        self._expect(self.ca.UNMEASURED, "пушер не ввезён",
                     mutation=M_PUSHER_DOES_NOT_IMPORT)

    def test_a_pusher_without_the_exit_code_name_is_unmeasured(self):
        self._expect(self.ca.UNMEASURED, "у пушера нет",
                     mutation=M_EXIT_NAME_RENAMED,
                     batch_mutation=MB_EXIT_NAME_INLINED)

    # ── СЛОВАРЬ ДВЕРИ (предпосылка, ДО сцен) ──

    def test_equal_exit_codes_are_caught(self):
        """Коды РАВНЫ ⇒ роды различимы только прозой, а машина читает код."""
        self._expect(self.ca.NOT_SATISFIED, "коды отказа находки и "
                                            "неизмеренного РАВНЫ",
                     mutation=M_EXIT_CODES_EQUAL)

    def test_an_unmeasured_that_is_not_a_subclass_is_caught(self):
        """Убийца — ПРЕДПОСЫЛКА, и это НАЗВАННЫЙ выбор порядка.

        Стои́т этот вопрос ПОСЛЕ сцен — и красным был бы СОСЕДНИЙ исход
        («дверь УПАЛА на сцене rc=2»), потому что `except` пробы ловит
        базовый класс. Предмет («прежние ловящие начнут ПРОПУСКАТЬ
        неизмеренное») остался бы неназванным.
        """
        self._expect(self.ca.NOT_SATISFIED, "перестал быть ПОДКЛАССОМ",
                     mutation=M_NOT_A_SUBCLASS)

    # ── БАЗА: набор БЕЗ карточек ──

    def test_a_door_that_measures_nothing_is_caught(self):
        """Триггер выключён ⇒ дверь не судит НИЧЕГО.

        Убийца — сцена ЧЕСТНОГО набора, а НЕ база: база видит `False` и
        считает его верным ответом, потому что для неё он и ЕСТЬ верный.
        Порядок сцен есть часть меры.
        """
        self._expect(self.ca.NOT_SATISFIED, "а не True",
                     mutation=M_TRIGGER_OFF)

    def test_a_trigger_that_judges_a_cardless_push_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "а не False",
                     mutation=M_TRIGGER_WIDE)

    def test_a_door_that_wakes_the_guard_without_cards_is_caught(self):
        """Вердикт ВЕРНЫЙ, а сторож ПОТРЕВОЖЕН — ось «был ли зов»."""
        self._expect(self.ca.NOT_SATISFIED, "позвала сторожа подписи",
                     mutation=M_ASKS_WITHOUT_CARDS)

    def test_a_door_that_refuses_a_cardless_push_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED,
                     "нет ни одной карточки тетради",
                     mutation=M_REFUSES_WITHOUT_CARDS)

    def test_a_door_that_crashes_instead_of_judging_is_caught(self):
        """Поломка защитой не является, и она ОТДЕЛЬНАЯ от отказа."""
        self._expect(self.ca.NOT_SATISFIED, "УПАЛА на наборе БЕЗ карточек",
                     mutation=M_CRASHES_WITHOUT_CARDS)

    # ── ЧЕСТНЫЙ НАБОР ──

    def test_a_clean_set_that_does_not_return_true_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "а не True",
                     mutation=M_CLEAN_VERDICT_IS_NOT_TRUE)

    def test_an_inverted_clean_branch_is_caught(self):
        """Убийца — ПЕРВАЯ проверка сцены честного набора, а не род возврата.

        `if rc != 0` роняет rc=0 в хвост неизмеренного, то есть честный набор
        получает ОТКАЗ; до проверки «а не True» дело не доходит вовсе.
        Объявить убийцей род возврата значило бы записать «убита НЕ ТЕМ» как
        успех (урок #1422в).
        """
        self._expect(self.ca.NOT_SATISFIED, "сторож подписи нашёл НОЛЬ",
                     mutation=M_CLEAN_BRANCH_INVERTED)

    # ── НАХОДКА ──

    def test_a_finding_reported_as_unmeasured_is_caught(self):
        """Прямая инверсия ADR-1255: подделка под кодом «измерить нечем»."""
        self._expect(self.ca.NOT_SATISFIED,
                     "отказала РОДОМ 'OwnerChoiceUnmeasured'",
                     mutation=M_FINDING_IS_REPORTED_AS_UNMEASURED)

    def test_a_finding_that_falls_through_to_the_unmeasured_tail_is_caught(self):
        """Снятый `raise` НЕ делает дверь молчаливой — он меняет ПРИЧИНУ."""
        self._expect(self.ca.NOT_SATISFIED,
                     "отказала РОДОМ 'OwnerChoiceUnmeasured'",
                     mutation=M_FINDING_FALLS_INTO_THE_UNMEASURED_BRANCH)

    def test_a_finding_without_its_label_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "ярлык находки",
                     mutation=M_FINDING_LABEL_DROPPED)

    def test_a_finding_that_does_not_say_the_word_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "род отказа словом",
                     mutation=M_FINDING_WORD_DROPPED)

    def test_a_finding_that_hides_the_guard_rc_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "код возврата сторожа",
                     mutation=M_FINDING_RC_NOT_NAMED)

    def test_a_finding_without_the_repair_route_is_caught(self):
        """Отказ без маршрута починки обходят флагом, а обойдённый сторож не
        поймает и настоящую подделку."""
        self._expect(self.ca.NOT_SATISFIED, "маршрут починки",
                     mutation=M_FINDING_WAY_UP_DROPPED)

    def test_a_finding_without_the_authorship_rule_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "правило авторства",
                     mutation=M_FINDING_RULE_DROPPED)

    def test_a_finding_wearing_the_unmeasured_words_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "третий исход слит с находкой",
                     mutation=M_FINDING_WEARS_THE_UNMEASURED_WORDS)

    # ── rc=2 ──

    def test_an_unmeasured_guard_that_passes_is_caught(self):
        """fail-OPEN тише красного отказа и потому опаснее."""
        self._expect(self.ca.NOT_SATISFIED, "fail-OPEN",
                     mutation=M_UNMEASURED_FAILS_OPEN)

    def test_an_unmeasured_without_its_word_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "свой ЯРЛЫК неизмеренного",
                     mutation=M_UNMEASURED_WORD_DROPPED)

    def test_an_unmeasured_wearing_the_finding_word_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED,
                     "неизвестное выдано за подделку",
                     mutation=M_UNMEASURED_WEARS_THE_FINDING_WORD)

    def test_a_hardcoded_guard_rc_is_caught_only_by_the_vocabulary_scene(self):
        """Вшитый `rc=2` сцена rc=2 НЕ ловит вовсе — ловит сцена vocab.

        Это и есть довод, почему сцен две, а не одна: совпавшее число
        проходит мимо меры, построенной на том же числе.
        """
        self._expect(self.ca.NOT_SATISFIED, "сам код",
                     mutation=M_RC_HARDCODED_AS_TWO)

    # ── КОД ВНЕ СЛОВАРЯ СТОРОЖА ──

    def test_an_out_of_vocabulary_code_collapsed_into_rc2_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, 'причину «вне словаря»',
                     mutation=M_VOCAB_COLLAPSED_INTO_RC2)

    def test_an_out_of_vocabulary_code_without_its_cause_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, 'причину «вне словаря»',
                     mutation=M_VOCAB_CAUSE_DROPPED)

    # ── СТОРОЖА НЕТ: ПРЕДМЕТ ADR-1255 ──

    def test_a_missing_guard_that_passes_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "НЕЧЕМ сказать",
                     mutation=M_NO_GUARD_FAILS_OPEN)

    def test_a_missing_guard_reported_as_a_finding_is_caught(self):
        """ПРЕДМЕТ ADR-1255 и положительный контроль правки #1423.

        Это дословно состояние `origin/main` до этого цикла: проза говорит
        «измерить нечем», а CLI выходит кодом НАХОДКИ (8).
        """
        why = self._expect(self.ca.NOT_SATISFIED,
                           "отказал РОДОМ 'OwnerChoiceUnattributed'",
                           mutation=M_NO_GUARD_IS_REPORTED_AS_A_FINDING)
        self.assertIn("ADR-1255", why)

    def test_a_missing_guard_without_its_label_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "не несёт своего ЯРЛЫКА",
                     mutation=M_NO_GUARD_LABEL_DROPPED)

    def test_a_missing_guard_without_its_mark_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "не несёт своего ЯРЛЫКА",
                     mutation=M_NO_GUARD_MARK_DROPPED)

    def test_a_missing_guard_that_hides_the_path_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "не называет ПУТЬ",
                     mutation=M_NO_GUARD_HIDES_THE_PATH)

    def test_a_missing_guard_wearing_the_finding_word_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "объявлено подделавшим ответ",
                     mutation=M_NO_GUARD_WEARS_THE_FINDING_WORD)

    # ── ПОРЦИЯ И КОРЕНЬ ──

    def test_a_narrowed_payload_is_caught(self):
        """Отбор карточек есть ТРИГГЕР, а не фильтр входа."""
        self._expect(self.ca.NOT_SATISFIED, "сузила ПОРЦИЮ сторожу",
                     mutation=M_PAYLOAD_NARROWED_TO_CARDS)

    def test_a_root_taken_from_the_cwd_is_caught(self):
        """Сторож без `--root` запущенного пушера судит о ЧУЖОМ origin."""
        self._expect(self.ca.NOT_SATISFIED, "НЕ НАЗВАЛА сторожу `--root`",
                     mutation=M_ROOT_IS_THE_CWD)

    # ── СТОРОЖ ИЗ ДЕРЕВА ЗАПУЩЕННОГО ПУШЕРА (ADR-796) ──

    def test_a_guard_taken_from_the_cwd_is_caught(self):
        """ЖЁСТКАЯ форма: убийца — сцена ЧЕСТНОГО набора."""
        self._expect(self.ca.NOT_SATISFIED, "сторож подписи нашёл НОЛЬ",
                     mutation=M_GUARD_FROM_CWD)

    def test_a_door_preferring_the_cwd_guard_is_caught(self):
        """МЯГКАЯ форма: без неё сцена подложного сторожа была бы избыточна."""
        self._expect(self.ca.NOT_SATISFIED, "ИЗ КАТАЛОГА ВЫЗОВА",
                     mutation=M_CWD_PREFERRED)

    # ── ОСОЗНАННЫЙ ОБХОД ──

    def test_a_dead_bypass_on_the_finding_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "обход не работает на сцене",
                     mutation=M_BYPASS_DEAD_ON_FINDING)

    def test_a_silent_bypass_on_the_finding_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "МОЛЧИТ на сцене",
                     mutation=M_BYPASS_SILENT_ON_FINDING)

    def test_a_dead_bypass_on_the_unmeasured_guard_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "обход не работает на сцене",
                     mutation=M_BYPASS_DEAD_ON_UNMEASURED)

    def test_a_silent_bypass_on_the_unmeasured_guard_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "МОЛЧИТ на сцене",
                     mutation=M_BYPASS_SILENT_ON_UNMEASURED)

    def test_a_dead_bypass_on_the_missing_guard_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "обход не работает на сцене",
                     mutation=M_BYPASS_DEAD_ON_NO_GUARD)

    def test_a_silent_bypass_on_the_missing_guard_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "МОЛЧИТ на сцене",
                     mutation=M_BYPASS_SILENT_ON_NO_GUARD)

    # ── ТОЖДЕСТВО РЕАЛИЗАЦИИ СО ВТОРЫМ CLI ──

    def test_a_second_cli_with_its_own_door_is_caught(self):
        """26.08 один CLI отказывал, а второй печатал «DRY OK»."""
        self._expect(self.ca.NOT_SATISFIED, "СВОЙ объект",
                     batch_mutation=MB_SECOND_CLI_HAS_ITS_OWN_DOOR)

    def test_a_second_cli_with_its_own_exception_is_caught(self):
        """Одноимённый, но ДРУГОЙ класс ⇒ отказ уходит под чужим кодом."""
        self._expect(self.ca.NOT_SATISFIED, "СВОЙ объект",
                     batch_mutation=MB_SECOND_CLI_HAS_ITS_OWN_EXCEPTION)

    def test_a_second_cli_that_does_not_name_the_canon_is_unmeasured(self):
        self._expect(self.ca.UNMEASURED, "не называет канонический модуль",
                     batch_mutation=MB_CANON_NOT_NAMED)

    def test_a_second_cli_without_the_exit_code_is_unmeasured(self):
        self._expect(self.ca.UNMEASURED, "не несёт",
                     batch_mutation=MB_EXIT_CODE_ABSENT)


if __name__ == "__main__":                                   # pragma: no cover
    unittest.main()
