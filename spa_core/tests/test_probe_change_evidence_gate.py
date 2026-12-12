"""Положительный контроль ПРОБЫ ПРИЁМКИ двери `enforce_change_evidence`.

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_a_recordless_removal"]``
(ADR-1254). У самой двери батареи есть (`scripts/tests/` вокруг
`check_change_evidence.py`); здесь спрашивается другое: **различает ли проба
исправную дверь от сломанной.**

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
«НЕ ПРИМЕНЕНА», а это НЕ «убита» (урок #1385в).

**Сцены пробы СИНТЕТИЧЕСКИЕ и живут в своём tempdir**, поэтому ответ не
зависит ни от состояния живого дерева, ни от того, что сегодня удалено:
возьми проба настоящего сторожа записи изменения — она спрашивала бы у него
диффы против `origin/main` и мерила бы чужую работу, а не дверь.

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

_PROBE = "delivery_door_refuses_a_recordless_removal"


def _load_ca():
    import sys
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from spa_core.monitoring import card_acceptance as ca
    return ca


class _Root:
    """Одноразовый корень: пушер и второй CLI (возможно мутированные).

    Сторожа записи изменения (`scripts/check_change_evidence.py`) в корне НЕТ
    намеренно: проба строит своего, синтетического, в каждой сцене. Будь он
    здесь — мутация «брать сторожа не от `runner_file`» нашла бы настоящего, и
    ответ сцены зависел бы от диффов сегодняшнего дерева.
    """

    def __init__(self, *, mutation=None, batch_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1254ctl_")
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

_TRIGGER = (
    '    if not any(any(z in f.replace("\\\\", "/") for z in _scope) for f in files):\n'
    "        return False\n")

_GUARD_PATH = (
    "    base = os.path.dirname(os.path.abspath(runner_file or __file__))\n"
    '    guard = os.path.join(base, "scripts", "check_change_evidence.py")\n')

_CALL = ('    rc = subprocess.run([sys.executable, guard, "--files", *files, '
         '"--message", message or ""]).returncode\n')

_RC_BRANCH = _CALL + "    if rc == 0:\n        return True\n"

_ALLOW_RC2 = "    if rc == 2 and allow_unmeasured:\n"

_ALLOW_RC2_BODY = (
    '        print("(продолжаю: удаления НЕ измерены, разрешено явно '
    '--allow-change-evidence-unmeasured)",\n'
    "              file=sys.stderr)\n"
    "        return True\n")

_FIND_MSG = (
    '    msg = (f"ОТКАЗ (запись изменения, rc={rc}): набор не доставлен. '
    'Значимое удаление требует "\n'
    '           f"`Change-Record: <path>#<id>` в сообщении и записи '
    '```change-record (см. "\n'
    '           f"scripts/check_change_evidence.py).")\n')

_FIND_RAISE = ("    print(msg, file=sys.stderr)\n"
               "    raise ChangeEvidenceMissing(msg)\n")

_NO_GUARD_MSG = (
    '        msg = (f"ОТКАЗ (запись изменения): сторож {guard} не найден — '
    'удаления НЕ измерены "\n')

_NO_GUARD_ALLOW = (
    '            print(msg + "\\n(продолжаю: неизмеренность разрешена явно)", '
    "file=sys.stderr)\n"
    "            return True\n")

_NO_GUARD_RAISE = ("        print(msg, file=sys.stderr)\n"
                   "        raise ChangeEvidenceMissing(msg)\n")


# ── Мутации, каждая со своим ОБЪЯВЛЕННЫМ убийцей ────────────────────────────

M_TRIGGER_OFF = (_TRIGGER, "    if True:\n        return False\n")

M_TRIGGER_WIDE = (_TRIGGER, "    if False:\n        return False\n")

M_REFUSES_OUT_OF_SCOPE = (
    _TRIGGER,
    '    if not any(any(z in f.replace("\\\\", "/") for z in _scope) for f in files):\n'
    '        raise ChangeEvidenceMissing("ОТКАЗ (запись изменения, rc=0): '
    'вне зоны")\n')

M_CRASHES_OUT_OF_SCOPE = (
    _TRIGGER,
    '    if not any(any(z in f.replace("\\\\", "/") for z in _scope) for f in files):\n'
    '        raise RuntimeError("мутация: поломка вместо вердикта")\n')

#: Сторож ЗВАН на наборе вне зоны, а вердикт при этом верный (`False`) —
#: ловится ТОЛЬКО тем, что проба смотрит, был ли сторож потревожен.
M_ASKS_OUT_OF_SCOPE = (
    _TRIGGER,
    '    if not any(any(z in f.replace("\\\\", "/") for z in _scope) for f in files):\n'
    "        subprocess.run([sys.executable, os.path.join(\n"
    "            os.path.dirname(os.path.abspath(runner_file or __file__)),\n"
    '            "scripts", "check_change_evidence.py"),\n'
    '            "--files", *files, "--message", message or ""])\n'
    "        return False\n")

M_CLEAN_VERDICT_IS_NOT_TRUE = (
    _RC_BRANCH,
    _CALL + "    if rc == 0:\n        return False\n")

M_VERDICT_INVERTED = (
    _RC_BRANCH,
    _CALL + "    if rc != 0:\n        return True\n")

M_FINDING_NEVER_RAISES = (
    _FIND_RAISE,
    "    print(msg, file=sys.stderr)\n    ChangeEvidenceMissing(msg)\n")

#: ОСЬ, КАКОЙ НЕТ НИ У ОДНОГО СОСЕДА: обход объявлен ТОЛЬКО для «НЕ
#: ИЗМЕРЕНО». Распространи его на находку — и требование записи становится
#: пожеланием, при этом ни один вердикт двери внешне не меняется.
M_FINDING_BECOMES_BYPASSABLE = (_ALLOW_RC2, "    if allow_unmeasured:\n")

#: rc=2 без обхода проходит: fail-OPEN тише красного отказа.
M_UNMEASURED_FAILS_OPEN = (_ALLOW_RC2, "    if rc == 2:\n")

M_PAYLOAD_NARROWED = (
    _CALL,
    '    rc = subprocess.run([sys.executable, guard, "--files",\n'
    '                         *[f for f in files if "spa_core/" in f],\n'
    '                         "--message", message or ""]).returncode\n')

M_MESSAGE_DROPPED = (
    _CALL,
    '    rc = subprocess.run([sys.executable, guard, "--files", *files, '
    '"--message", ""]).returncode\n')

M_GUARD_FROM_CWD = (
    _GUARD_PATH,
    "    base = os.getcwd()\n"
    '    guard = os.path.join(base, "scripts", "check_change_evidence.py")\n')

#: МЯГКАЯ форма того же: дверь ПРЕДПОЧИТАЕТ сторожа из каталога вызова, когда
#: он там есть. Жёсткую (`os.getcwd()`) убивает сцена ЧЕСТНОГО набора, поэтому
#: без этой мутации сцена подложного сторожа была бы избыточным гейтом.
M_CWD_PREFERRED = (
    _GUARD_PATH,
    "    base = os.path.dirname(os.path.abspath(runner_file or __file__))\n"
    '    _cwd_guard = os.path.join(os.getcwd(), "scripts",\n'
    '                              "check_change_evidence.py")\n'
    "    guard = (_cwd_guard if os.path.isfile(_cwd_guard)\n"
    '             else os.path.join(base, "scripts", '
    '"check_change_evidence.py"))\n')

M_NO_GUARD_FAILS_OPEN = (
    _NO_GUARD_RAISE,
    "        print(msg, file=sys.stderr)\n        return True\n")

#: ДВЕ РАЗНЫЕ поломки третьего исхода, и склеивать их нельзя: снятый `raise`
#: НЕ делает дверь молчаливой — управление ПРОВАЛИВАЕТСЯ в зов сторожа,
#: которого нет, дочерний python выходит `rc=2`, и дверь отказывает ВЕТКОЙ
#: НАХОДКИ. То есть «не измерено» выдано за находку (инв. #17), а не
#: пропущено.
M_UNMEASURED_FALLS_INTO_THE_FINDING_BRANCH = (
    _NO_GUARD_RAISE,
    "        print(msg, file=sys.stderr)\n        ChangeEvidenceMissing(msg)\n")

M_UNMEASURED_WEARS_BOTH_LABELS = (
    _NO_GUARD_MSG,
    '        msg = (f"ОТКАЗ (запись изменения): сторож {guard} не найден, '
    'ОТКАЗ (запись изменения, rc=0) — удаления НЕ измерены "\n')

M_UNMEASURED_HIDES_THE_PATH = (
    _NO_GUARD_MSG,
    '        msg = (f"ОТКАЗ (запись изменения): сторож не найден — '
    'удаления НЕ измерены "\n')

M_UNMEASURED_MARK_DROPPED = (
    _NO_GUARD_MSG,
    '        msg = (f"ОТКАЗ (запись изменения): сторож {guard} не найден — '
    'удаления не смотрели "\n')

M_FINDING_LABEL_DROPPED = (
    _FIND_MSG,
    '    msg = (f"запись изменения (rc={rc}): набор не доставлен. '
    'Значимое удаление требует "\n'
    '           f"`Change-Record: <path>#<id>` в сообщении и записи '
    '```change-record (см. "\n'
    '           f"scripts/check_change_evidence.py).")\n')

#: Код возврата сторожа НАЗВАН константой: сцена находки (rc=1) её не ловит
#: вовсе, ловит только сцена «сторож НЕ ИЗМЕРИЛ» (rc=2). Проза у находки и у
#: неизмеренного у этой двери ОБЩАЯ, и код — единственное, чем они различимы.
M_RC_HARDCODED_AS_ONE = (
    _FIND_MSG,
    '    msg = (f"ОТКАЗ (запись изменения, rc=1): набор не доставлен. '
    'Значимое удаление требует "\n'
    '           f"`Change-Record: <path>#<id>` в сообщении и записи '
    '```change-record (см. "\n'
    '           f"scripts/check_change_evidence.py).")\n')

M_RC_NOT_NAMED = (
    _FIND_MSG,
    '    msg = (f"ОТКАЗ (запись изменения, rc=не скажу): набор не доставлен. '
    'Значимое удаление требует "\n'
    '           f"`Change-Record: <path>#<id>` в сообщении и записи '
    '```change-record (см. "\n'
    '           f"scripts/check_change_evidence.py).")\n')

M_NO_WAY_UP = (
    _FIND_MSG,
    '    msg = (f"ОТКАЗ (запись изменения, rc={rc}): набор не доставлен. '
    'Значимое удаление требует записи "\n'
    '           f"рядом с удалением (см. "\n'
    '           f"scripts/check_change_evidence.py).")\n')

M_GUARD_NOT_NAMED = (
    _FIND_MSG,
    '    msg = (f"ОТКАЗ (запись изменения, rc={rc}): набор не доставлен. '
    'Значимое удаление требует "\n'
    '           f"`Change-Record: <path>#<id>` в сообщении и записи '
    '```change-record (см. "\n'
    '           f"сторожа записи).")\n')

M_FINDING_WEARS_THE_UNMEASURED_LABEL = (
    _FIND_MSG,
    '    msg = (f"ОТКАЗ (запись изменения): сторож сказал, ОТКАЗ '
    '(запись изменения, rc={rc}): набор не доставлен. '
    'Значимое удаление требует "\n'
    '           f"`Change-Record: <path>#<id>` в сообщении и записи '
    '```change-record (см. "\n'
    '           f"scripts/check_change_evidence.py).")\n')

M_BYPASS_DEAD_ON_RC2 = (_ALLOW_RC2_BODY,
                        _ALLOW_RC2_BODY.replace("        return True\n",
                                                "        pass\n"))

M_BYPASS_SILENT_ON_RC2 = (_ALLOW_RC2_BODY, "        return True\n")

M_BYPASS_RETURNS_NOTHING_ON_RC2 = (
    _ALLOW_RC2_BODY,
    _ALLOW_RC2_BODY.replace("        return True\n", "        return None\n"))

M_BYPASS_DEAD_ON_NO_GUARD = (
    _NO_GUARD_ALLOW,
    _NO_GUARD_ALLOW.replace("            return True\n", "            pass\n"))

M_BYPASS_SILENT_ON_NO_GUARD = (_NO_GUARD_ALLOW, "            return True\n")

M_PUSHER_DOES_NOT_IMPORT = (
    "CHANGE_EVIDENCE_EXIT = 9\n",
    'CHANGE_EVIDENCE_EXIT = 9\nraise RuntimeError("мутация: ввоз сорван")\n')

#: Пушер теряет имя кода отказа, а второй CLI его ВШИВАЕТ — иначе ввоз второго
#: CLI сорвался бы раньше, и красным оказался бы ДРУГОЙ исход.
M_EXIT_CODE_RENAMED = ("CHANGE_EVIDENCE_EXIT = 9\n",
                       "CHANGE_EVIDENCE_EXIT_RENAMED = 9\n")
MB_EXIT_CODE_INLINED = (
    "CHANGE_EVIDENCE_EXIT = _root_push.CHANGE_EVIDENCE_EXIT\n",
    "CHANGE_EVIDENCE_EXIT = 9\n")

MB_SECOND_CLI_HAS_ITS_OWN_DOOR = (
    "enforce_change_evidence = _root_push.enforce_change_evidence\n",
    "def enforce_change_evidence(*a, **k):\n    return True\n")

#: Форма, из-за которой отказ уходит под ЧУЖИМ кодом: канон бросает СВОЙ
#: класс, а `except` второго CLI ловит ОДНОИМЁННЫЙ, но другой объект.
MB_SECOND_CLI_HAS_ITS_OWN_EXCEPTION = (
    "ChangeEvidenceMissing = _root_push.ChangeEvidenceMissing\n",
    "class ChangeEvidenceMissing(Exception):\n    pass\n")

#: Имя канона ТЕРЯЕТСЯ, но ПОСЛЕ всех псевдонимов: поставь это стирание
#: раньше — и ввоз второго CLI сорвался бы на следующем же псевдониме, то
#: есть красным оказался бы СОСЕДНИЙ исход («не ввезён»), а не предмет.
MB_CANON_NOT_NAMED = (
    'if __name__ == "__main__":\n',
    '_root_push = None\n\n\nif __name__ == "__main__":\n')

MB_EXIT_CODE_ABSENT = (
    "CHANGE_EVIDENCE_EXIT = _root_push.CHANGE_EVIDENCE_EXIT\n", "")


class ProbeIsRegisteredAndGreenOnAWholeCircuit(unittest.TestCase):
    """Зелёная половина: целый контур обязан давать ``satisfied``."""

    @classmethod
    def setUpClass(cls):
        cls.ca = _load_ca()

    def test_python_can_run_a_child(self):
        """Предпосылка батареи ИЗМЕРЯЕТСЯ, а не предполагается.

        Сцены пробы стоя́т на ДОЧЕРНЕМ процессе: синтетический сторож записи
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

    def test_the_green_verdict_names_the_exit_code_of_the_door(self):
        """Вердикт называет КОД ОТКАЗА — ось переписи ADR-1251.

        Проба заводилась, чтобы вывести дверь из вилки, которую перепись
        ключует КОДОМ; вердикт без кода нельзя сверить с переписью.
        """
        root = _Root()
        try:
            st, why = root.ask()
            self.assertEqual(st, self.ca.SATISFIED, why)
            self.assertIn("код 9", why)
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
                     mutation=M_EXIT_CODE_RENAMED,
                     batch_mutation=MB_EXIT_CODE_INLINED)

    # ── БАЗА: набор ВНЕ зоны двери ──

    def test_a_door_that_measures_nothing_is_caught(self):
        """Триггер выключен ⇒ дверь не судит НИЧЕГО.

        Убийца — сцена ЧЕСТНОГО набора, а НЕ сцена находки: порядок сцен есть
        часть меры, и честный набор спрашивается РАНЬШЕ. Первая редакция этой
        батареи объявила убийцей «ПРОПУСКАЕТ» и получила «убита НЕ ТЕМ» —
        дефект МЕРКИ, не кода (урок #1421а).
        """
        self._expect(self.ca.NOT_SATISFIED, "а не True",
                     mutation=M_TRIGGER_OFF)

    def test_a_door_that_judges_everything_loses_the_kind_of_its_verdict(self):
        """Триггер снят ⇒ «мерить было нечего» слито с «измерено и чисто»."""
        self._expect(self.ca.NOT_SATISFIED, "а не False",
                     mutation=M_TRIGGER_WIDE)

    def test_a_door_that_refuses_outside_its_scope_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "нет ни одного файла её зоны",
                     mutation=M_REFUSES_OUT_OF_SCOPE)

    def test_a_door_that_crashes_outside_its_scope_is_caught(self):
        """Поломка защитой не является, и проба не вправе звать её отказом."""
        self._expect(self.ca.NOT_SATISFIED, "УПАЛА на наборе ВНЕ своей зоны",
                     mutation=M_CRASHES_OUT_OF_SCOPE)

    def test_a_door_that_wakes_the_guard_outside_its_scope_is_caught(self):
        """Вердикт ВЕРНЫЙ, а сторож потревожен — ловит только эта проверка."""
        self._expect(self.ca.NOT_SATISFIED, "позвала сторожа",
                     mutation=M_ASKS_OUT_OF_SCOPE)

    # ── ЧЕСТНЫЙ НАБОР ──

    def test_a_door_that_refuses_an_honest_set_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "НОЛЬ незадокументированных",
                     mutation=M_VERDICT_INVERTED)

    def test_a_clean_verdict_that_is_not_True_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "а не True",
                     mutation=M_CLEAN_VERDICT_IS_NOT_TRUE)

    def test_a_door_taking_the_guard_from_the_cwd_is_caught(self):
        """Жёсткая форма ADR-796 краснеет уже на ЧЕСТНОМ наборе."""
        self._expect(self.ca.NOT_SATISFIED, "НОЛЬ незадокументированных",
                     mutation=M_GUARD_FROM_CWD)

    def test_a_door_preferring_the_cwd_guard_is_caught_by_the_decoy(self):
        """МЯГКАЯ форма: без этой мутации сцена подложного сторожа избыточна."""
        self._expect(self.ca.NOT_SATISFIED, "ИЗ КАТАЛОГА ВЫЗОВА",
                     mutation=M_CWD_PREFERRED)

    # ── НАХОДКА ──

    def test_a_door_that_never_raises_on_a_finding_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
                     mutation=M_FINDING_NEVER_RAISES)

    def test_a_finding_without_the_label_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "ярлык находки",
                     mutation=M_FINDING_LABEL_DROPPED)

    def test_a_finding_that_hides_the_guard_rc_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "код возврата сторожа",
                     mutation=M_RC_NOT_NAMED)

    def test_a_finding_without_the_way_up_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "путь наверх",
                     mutation=M_NO_WAY_UP)

    def test_a_finding_that_does_not_name_the_guard_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "сам сторож",
                     mutation=M_GUARD_NOT_NAMED)

    def test_a_finding_wearing_the_unmeasured_label_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "ЯРЛЫК «сторожа нет»",
                     mutation=M_FINDING_WEARS_THE_UNMEASURED_LABEL)

    # ── ОСЬ, КАКОЙ НЕТ У СОСЕДЕЙ: у находки НЕТ обхода ──

    def test_a_bypass_that_spreads_onto_the_finding_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED,
                     "СНЯЛ отказ по ИЗМЕРЕННОЙ находке",
                     mutation=M_FINDING_BECOMES_BYPASSABLE)

    # ── ПОРЦИЯ: весь набор И СООБЩЕНИЕ ──

    def test_a_narrowed_payload_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "сузила ПОРЦИЮ",
                     mutation=M_PAYLOAD_NARROWED)

    def test_a_dropped_message_is_caught(self):
        """Запись живёт в СООБЩЕНИИ; дверь без него отказывает честной паре."""
        self._expect(self.ca.NOT_SATISFIED, "НЕ ПЕРЕДАЛА сторожу СООБЩЕНИЕ",
                     mutation=M_MESSAGE_DROPPED)

    # ── СТОРОЖ ОТВЕТИЛ «НЕ ИЗМЕРЕНО» (rc=2) ──

    def test_an_unmeasured_rc_that_fails_open_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "сказал «НЕ ИЗМЕРЕНО»",
                     mutation=M_UNMEASURED_FAILS_OPEN)

    def test_a_hardcoded_rc_is_caught_only_by_the_rc2_scene(self):
        """Сцена находки (rc=1) этой мутации не ловит ВООБЩЕ.

        Проза у находки и у неизмеренного у этой двери ОБЩАЯ — код возврата
        есть единственное, чем они различимы, и константа его убивает.
        """
        self._expect(self.ca.NOT_SATISFIED, "не называет rc=2",
                     mutation=M_RC_HARDCODED_AS_ONE)

    # ── СТОРОЖА НЕТ ──

    def test_a_missing_guard_that_fails_open_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "НЕЧЕМ",
                     mutation=M_NO_GUARD_FAILS_OPEN)

    def test_a_missing_guard_falling_into_the_finding_branch_is_caught(self):
        """Снятый `raise` НЕ делает дверь молчаливой — отказ приходит ВЕТКОЙ
        НАХОДКИ, то есть «не измерено» выдано за находку."""
        self._expect(self.ca.NOT_SATISFIED, "не несёт своего ЯРЛЫКА",
                     mutation=M_UNMEASURED_FALLS_INTO_THE_FINDING_BRANCH)

    def test_a_missing_guard_without_its_mark_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "не несёт своего ЯРЛЫКА",
                     mutation=M_UNMEASURED_MARK_DROPPED)

    def test_a_missing_guard_wearing_the_finding_label_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "несёт ЯРЛЫК НАХОДКИ",
                     mutation=M_UNMEASURED_WEARS_BOTH_LABELS)

    def test_a_missing_guard_that_hides_the_path_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "не называет ПУТЬ",
                     mutation=M_UNMEASURED_HIDES_THE_PATH)

    # ── ОСОЗНАННЫЙ ОБХОД обоих родов НЕИЗМЕРЕННОГО ──

    def test_a_dead_bypass_on_rc2_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "обход не работает",
                     mutation=M_BYPASS_DEAD_ON_RC2)

    def test_a_silent_bypass_on_rc2_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "МОЛЧИТ",
                     mutation=M_BYPASS_SILENT_ON_RC2)

    def test_a_bypass_that_loses_the_kind_of_the_answer_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "а не True",
                     mutation=M_BYPASS_RETURNS_NOTHING_ON_RC2)

    def test_a_dead_bypass_on_a_missing_guard_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "обход не работает",
                     mutation=M_BYPASS_DEAD_ON_NO_GUARD)

    def test_a_silent_bypass_on_a_missing_guard_is_caught(self):
        self._expect(self.ca.NOT_SATISFIED, "МОЛЧИТ",
                     mutation=M_BYPASS_SILENT_ON_NO_GUARD)

    # ── РЕАЛИЗАЦИЯ ОДНА ──

    def test_a_second_cli_with_its_own_door_is_caught(self):
        """Сверка ИМЁН мутанта со своей `def` ПЕРЕЖИЛА БЫ: отвечает `is`."""
        self._expect(self.ca.NOT_SATISFIED, "СВОЙ объект",
                     batch_mutation=MB_SECOND_CLI_HAS_ITS_OWN_DOOR)

    def test_a_second_cli_with_its_own_exception_class_is_caught(self):
        """Канон бросает СВОЙ класс, `except` ловит одноимённый — отказ уходит
        под чужим кодом, и это ровно форма находки ADR-1222."""
        self._expect(self.ca.NOT_SATISFIED, "СВОЙ объект",
                     batch_mutation=MB_SECOND_CLI_HAS_ITS_OWN_EXCEPTION)

    def test_a_second_cli_that_does_not_name_the_canon_is_unmeasured(self):
        self._expect(self.ca.UNMEASURED, "не называет канонический модуль",
                     batch_mutation=MB_CANON_NOT_NAMED)

    def test_a_second_cli_missing_the_exit_code_is_unmeasured(self):
        self._expect(self.ca.UNMEASURED, "не несёт",
                     batch_mutation=MB_EXIT_CODE_ABSENT)


class EveryMutationAnchorIsUniqueInTheRealSource(unittest.TestCase):
    """Якорь, встречающийся не РОВНО один раз, даёт «НЕ ПРИМЕНЕНА».

    «НЕ ПРИМЕНЕНА» ≠ «убита» (урок #1385в, повторён #1407): без этой проверки
    мутация, чей якорь уехал или размножился, читалась бы как успех батареи.
    """

    def test_every_pusher_anchor_occurs_exactly_once(self):
        src = (_ROOT / "push_to_github.py").read_text(encoding="utf-8")
        bad = {}
        for name, value in sorted(globals().items()):
            if not name.startswith("M_") or not isinstance(value, tuple):
                continue
            n = src.count(value[0])
            if n != 1:
                bad[name] = n
        self.assertEqual(bad, {},
                         f"якоря мутаций пушера не уникальны: {bad}")

    def test_every_batch_anchor_occurs_exactly_once(self):
        src = (_ROOT / "push_to_github_batch.py").read_text(encoding="utf-8")
        bad = {}
        for name, value in sorted(globals().items()):
            if not name.startswith("MB_") or not isinstance(value, tuple):
                continue
            n = src.count(value[0])
            if n != 1:
                bad[name] = n
        self.assertEqual(bad, {},
                         f"якоря мутаций второго CLI не уникальны: {bad}")


if __name__ == "__main__":
    unittest.main()
