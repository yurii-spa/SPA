"""Положительный контроль ПРОБЫ ПРИЁМКИ двери `enforce_adr_numbers`.

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_a_colliding_adr_number"]``
(ADR-1253). У самой двери батареи есть (`test_adr_number_allocator.py`,
`test_adr_interlock_payload.py`); здесь спрашивается другое: **различает ли
проба исправную дверь от сломанной.**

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
«НЕ ПРИМЕНЕНА», а это НЕ «убита» (урок #1385в). Два анкера этого файла
пришлось РАСШИРИТЬ соседней строкой ровно по этой причине: и
``base = os.path.dirname(…)``, и ``if rc == 0: return True`` встречаются в
пушере ТРИЖДЫ.

**Сцены пробы СИНТЕТИЧЕСКИЕ и живут в своём tempdir**, поэтому ответ не
зависит ни от состояния живого реестра решений, ни от того, какие номера ADR
заняты сегодня: возьми проба настоящего сторожа номеров — она покраснела бы в
день обычной доставки ADR, то есть на ВЕРНОМ состоянии.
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

_PROBE = "delivery_door_refuses_a_colliding_adr_number"


def _load_ca():
    import sys
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from spa_core.monitoring import card_acceptance as ca
    return ca


class _Root:
    """Одноразовый корень: пушер и второй CLI (возможно мутированные).

    Сторожа номеров (`scripts/adr_number.py`) в корне НЕТ намеренно: проба
    строит своего, синтетического, в каждой сцене. Будь он здесь — мутация
    «брать сторожа не от `runner_file`» нашла бы настоящего и ответ сцены
    зависел бы от сегодняшнего реестра решений.
    """

    def __init__(self, *, mutation=None, batch_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1253ctl_")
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


# ── Мутации НАСТОЯЩЕЙ двери, каждая со своим объявленным убийцей ─────────────

M_TRIGGER_OFF = (
    "    if not adr:\n        return False\n",
    "    if False:\n        return False\n")

M_ASKS_WITHOUT_DECISIONS = (
    "    if not adr:\n        return False\n",
    "    if not adr:\n"
    "        subprocess.run([sys.executable, os.path.join(\n"
    "            os.path.dirname(os.path.abspath(runner_file or __file__)),\n"
    '            "scripts", "adr_number.py"), "check",\n'
    '            "--files", *adr_interlock_payload(all_files)])\n'
    "        return False\n")

M_COLLISION_NEVER_RAISES = (
    "    print(msg, file=sys.stderr)\n    raise AdrNumberCollision(msg)\n",
    "    print(msg, file=sys.stderr)\n    AdrNumberCollision(msg)\n")

#: ДВЕ РАЗНЫЕ поломки третьего исхода, и склеивать их нельзя: снятый `raise`
#: НЕ делает дверь молчаливой — управление ПРОВАЛИВАЕТСЯ в зов сторожа,
#: которого нет, дочерний python выходит `rc=2`, и дверь отказывает ВЕТКОЙ
#: НАХОДКИ. То есть «не измерено» выдано за столкновение (инв. #17), а не
#: пропущено. Первая редакция этой батареи объявляла убийцей проверку
#: fail-OPEN и получила «убита НЕ ТЕМ» — дефект МЕРКИ, не кода.
M_UNMEASURED_FALLS_INTO_THE_FINDING_BRANCH = (
    "        print(msg, file=sys.stderr)\n"
    "        raise AdrNumberCollision(msg)\n",
    "        print(msg, file=sys.stderr)\n"
    "        AdrNumberCollision(msg)\n")

#: А вот ЭТА форма действительно молчит: дверь печатает записку и ПРОДОЛЖАЕТ.
M_NO_GUARD_FAILS_OPEN = (
    "        print(msg, file=sys.stderr)\n"
    "        raise AdrNumberCollision(msg)\n",
    "        print(msg, file=sys.stderr)\n"
    "        return True\n")

M_VERDICT_INVERTED = (
    '    rc = subprocess.run([sys.executable, guard, "check",\n'
    '                         "--files", *adr_interlock_payload(all_files)]).returncode\n'
    "    if rc == 0:\n        return True\n",
    '    rc = subprocess.run([sys.executable, guard, "check",\n'
    '                         "--files", *adr_interlock_payload(all_files)]).returncode\n'
    "    if rc != 0:\n        return True\n")

M_PAYLOAD_NARROWED = (
    "    return [str(f) for f in all_files]\n",
    '    return [str(f) for f in all_files\n'
    '            if "docs/decisions/ADR-" in str(f).replace("\\\\", "/")]\n')

M_GUARD_FROM_CWD = (
    "    base = os.path.dirname(os.path.abspath(runner_file or __file__))\n"
    '    guard = os.path.join(base, "scripts", "adr_number.py")\n',
    "    base = os.getcwd()\n"
    '    guard = os.path.join(base, "scripts", "adr_number.py")\n')

M_CWD_PREFERRED = (
    "    base = os.path.dirname(os.path.abspath(runner_file or __file__))\n"
    '    guard = os.path.join(base, "scripts", "adr_number.py")\n',
    "    base = os.path.dirname(os.path.abspath(runner_file or __file__))\n"
    '    _cwd_guard = os.path.join(os.getcwd(), "scripts", "adr_number.py")\n'
    "    guard = (_cwd_guard if os.path.isfile(_cwd_guard)\n"
    '             else os.path.join(base, "scripts", "adr_number.py"))\n')

_COLLISION_MSG = (
    '    msg = (f"ОТКАЗ (номера ADR, rc={rc}): набор не доставлен. Свободный номер — "\n'
    '           f"`python3 scripts/adr_number.py next`; осознанно продолжить — "\n')

M_NO_WAY_UP = (
    _COLLISION_MSG,
    '    msg = (f"ОТКАЗ (номера ADR, rc={rc}): набор не доставлен. "\n'
    '           f"Осознанно продолжить — "\n')

M_FINDING_WEARS_UNMEASURED = (
    _COLLISION_MSG,
    '    msg = (f"ОТКАЗ (номера ADR, rc={rc}): набор не доставлен, НЕ измерено. "\n'
    '           f"Свободный номер — `python3 scripts/adr_number.py next`; осознанно продолжить — "\n')

_NO_GUARD_MSG = (
    '        msg = (f"ОТКАЗ (номера ADR): сторож {guard} не найден — столкновение номеров "\n')

M_UNMEASURED_WEARS_FINDING = (
    _NO_GUARD_MSG,
    '        msg = (f"ОТКАЗ (номера ADR, rc=?): сторож {guard} не найден — столкновение номеров "\n')

M_UNMEASURED_HIDES_THE_PATH = (
    _NO_GUARD_MSG,
    '        msg = (f"ОТКАЗ (номера ADR): сторож не найден — столкновение номеров "\n')

_ALLOW_COLLISION = (
    '        print(msg + "\\n(продолжаю: столкновение номеров разрешено явно)", file=sys.stderr)\n'
    "        return True\n")

M_BYPASS_DEAD = (_ALLOW_COLLISION,
                 '        print(msg + "\\n(продолжаю)", file=sys.stderr)\n'
                 "        pass\n")

M_BYPASS_SILENT = (_ALLOW_COLLISION, "        return True\n")

_ALLOW_NO_GUARD = (
    '            print(msg + "\\n(продолжаю: столкновение номеров разрешено явно)", file=sys.stderr)\n'
    "            return True\n")

M_BYPASS_DEAD_ON_UNMEASURED = (
    _ALLOW_NO_GUARD,
    '            print(msg + "\\n(продолжаю)", file=sys.stderr)\n'
    "            pass\n")

M_BYPASS_SILENT_ON_UNMEASURED = (_ALLOW_NO_GUARD, "            return True\n")

MB_SECOND_CLI_HAS_ITS_OWN = (
    "enforce_adr_numbers = _root_push.enforce_adr_numbers\n",
    "def enforce_adr_numbers(*a, **k):\n    return True\n")

MB_CANON_NOT_NAMED = (
    "DELIVERY_TREE_EXIT = _root_push.DELIVERY_TREE_EXIT\n",
    "DELIVERY_TREE_EXIT = _root_push.DELIVERY_TREE_EXIT\n_root_push = None\n")

M_REFUSES_EMPTY_SET = (
    "    if not adr:\n        return False\n",
    "    if not adr:\n"
    '        raise AdrNumberCollision("ОТКАЗ (номера ADR, rc=0): пуш без решений")\n')

_RC_BRANCH = (
    '    rc = subprocess.run([sys.executable, guard, "check",\n'
    '                         "--files", *adr_interlock_payload(all_files)]).returncode\n'
    "    if rc == 0:\n        return True\n")

M_CLEAN_VERDICT_IS_NOT_TRUE = (
    _RC_BRANCH, _RC_BRANCH.replace("        return True\n",
                                   "        return False\n"))

M_FINDING_LABEL_DROPPED = (
    _COLLISION_MSG,
    '    msg = (f"номера ADR: набор не доставлен, rc={rc}. Свободный номер — "\n'
    '           f"`python3 scripts/adr_number.py next`; осознанно продолжить — "\n')

M_RC_NOT_NAMED = (
    _COLLISION_MSG,
    '    msg = (f"ОТКАЗ (номера ADR, rc=не скажу): набор не доставлен. Свободный номер — "\n'
    '           f"`python3 scripts/adr_number.py next`; осознанно продолжить — "\n')

M_UNMEASURED_WEARS_BOTH_LABELS = (
    _NO_GUARD_MSG,
    '        msg = (f"ОТКАЗ (номера ADR): сторож {guard} не найден, ОТКАЗ (номера ADR, rc=0) — столкновение номеров "\n')

M_BYPASS_RETURNS_NOTHING = (
    _ALLOW_COLLISION,
    '        print(msg + "\\n(продолжаю: столкновение номеров разрешено явно)", file=sys.stderr)\n'
    "        return None\n")

M_EXIT_CODE_RENAMED = ("ADR_INTERLOCK_EXIT = 7\n",
                       "ADR_INTERLOCK_EXIT_RENAMED = 7\n")

MB_EXIT_CODE_INLINED = ("ADR_INTERLOCK_EXIT = _root_push.ADR_INTERLOCK_EXIT\n",
                        "ADR_INTERLOCK_EXIT = 7\n")


class ProbeIsRegisteredAndGreenOnAWholeCircuit(unittest.TestCase):
    """Зелёная половина: целый контур обязан давать ``satisfied``."""

    @classmethod
    def setUpClass(cls):
        cls.ca = _load_ca()

    def test_python_can_run_a_child(self):
        """Предпосылка батареи ИЗМЕРЯЕТСЯ, а не предполагается.

        Сцены пробы стоя́т на ДОЧЕРНЕМ процессе: синтетический сторож номеров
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
        """Вердикт называет КОД ОТКАЗА — ось переписи ADR-1251/1252.

        Проба заводилась, чтобы вывести дверь из вилки, которую перепись
        ключует КОДОМ; вердикт без кода нельзя сверить с переписью.
        """
        root = _Root()
        try:
            st, why = root.ask()
            self.assertEqual(st, self.ca.SATISFIED, why)
            self.assertIn("код 7", why)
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
            self.assertEqual(st, state, f"ожидался {state}, пришло {st}: {why}")
            self.assertIn(needle, why)
            return why
        finally:
            os.chdir(was)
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

    def test_a_root_without_the_second_cli_is_unmeasured(self):
        why = self._expect(self.ca.UNMEASURED, "push_to_github_batch.py",
                           omit=("batch",))
        self.assertIn("не найден", why)
        self.assertNotIn("не ввезён", why)

    def test_a_pusher_without_the_exit_code_is_unmeasured(self):
        """Снято ИМЯ, на котором стои́т отчёт о коде отказа.

        Мутация ДВОЙНАЯ по необходимости: второй CLI ввозит это же имя
        строкой уровня модуля, поэтому одиночное переименование уронило бы
        ЕГО ввоз, и проба ответила бы о ДРУГОМ звене («второй CLI не
        ввезён») — «убита НЕ ТЕМ» в чистом виде.
        """
        self._expect(self.ca.UNMEASURED, "ADR_INTERLOCK_EXIT",
                     mutation=M_EXIT_CODE_RENAMED,
                     batch_mutation=MB_EXIT_CODE_INLINED)

    def test_a_second_cli_that_does_not_name_the_canon_is_unmeasured(self):
        """Второй CLI перестал называть канонический модуль доставки.

        Это НЕ «реализация разошлась»: тождество спросить НЕЧЕМ, и склеить
        «не измерено» с находкой значило бы послать починку не туда.
        """
        self._expect(self.ca.UNMEASURED, "не называет канонический модуль",
                     batch_mutation=MB_CANON_NOT_NAMED)

    # ── НЕ ВЫПОЛНЕН: дверь сломана, и каждая поломка названа ──

    def test_a_door_that_never_refuses_a_collision_is_not_satisfied(self):
        """Главное звено: гейт перестал ПОДНИМАТЬ отказ о столкновении.

        Мутация оставляет построение исключения на месте и убирает `raise`:
        «объект отказа создан» и «доставка остановлена» — разные утверждения.
        """
        why = self._expect(self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ набор",
                           mutation=M_COLLISION_NEVER_RAISES)
        self.assertIn("ADR-145", why,
                      "проба не назвала аварию, которой дверь и обязана "
                      "своим существованием")

    def test_a_door_that_waves_through_a_missing_guard_is_not_satisfied(self):
        """Снят fail-CLOSED: сторожа нет, а дверь печатает записку и идёт дальше.

        fail-OPEN тише красного отказа и потому опаснее: номер не измерен
        вовсе, а набор уехал.
        """
        self._expect(self.ca.NOT_SATISFIED, "fail-OPEN",
                     mutation=M_NO_GUARD_FAILS_OPEN)

    def test_an_unmeasured_outcome_falling_into_the_finding_branch(self):
        """Снят `raise` третьего исхода — и дверь НЕ замолчала.

        Управление проваливается в зов сторожа, которого НЕТ: дочерний python
        выходит `rc=2`, и отказ приходит ВЕТКОЙ НАХОДКИ. «Сторожа нет» и
        «номера столкнулись» — разные утверждения, и второе здесь ложно.
        Объявленный убийца — ось ЯРЛЫКОВ, а не ось молчания: первая редакция
        батареи назвала убийцей fail-OPEN и получила «убита НЕ ТЕМ».
        """
        why = self._expect(self.ca.NOT_SATISFIED, "своего ЯРЛЫКА",
                           mutation=M_UNMEASURED_FALLS_INTO_THE_FINDING_BRANCH)
        self.assertIn("rc=2", why,
                      "проба не показала, ЧЕМ дверь отказала вместо третьего "
                      "исхода — по отчёту не узнать, что провалилось")

    def test_a_door_that_refuses_a_push_without_decisions_is_not_satisfied(self):
        """Снят узкий ТРИГГЕР: пуш без решений стал судиться интерлоком.

        Дверь, спрашивающая сторожа у КАЖДОГО пуша, запирает постороннюю
        работу чужим предсуществующим дублем — краснота на ВЕРНОМ состоянии,
        и проба обязана её НАЗВАТЬ, а не зачесть за строгость.
        """
        self._expect(self.ca.NOT_SATISFIED, "а не False",
                     mutation=M_TRIGGER_OFF)

    def test_a_door_that_asks_the_guard_and_drops_the_answer_is_not_satisfied(self):
        """Сторож ЗВАН на наборе без решений, а ответ выброшен.

        Род возврата при этом остаётся верным (``False``), поэтому ось
        «``True`` против ``False``» эту форму НЕ ЛОВИТ — её ловит только
        наблюдение «сторож зван». Без этой мутации проверка «сторож не зван»
        была бы ИЗБЫТОЧНЫМ гейтом (урок ADR-1237), а не мерой.
        """
        self._expect(self.ca.NOT_SATISFIED, "позвала сторожа",
                     mutation=M_ASKS_WITHOUT_DECISIONS)

    def test_a_door_with_an_inverted_verdict_is_not_satisfied(self):
        """Вердикт сторожа прочитан НАИЗНАНКУ: 0 стало находкой.

        Такая дверь отказывает честной работе — а сторожа, который краснеет
        на верную работу, обходят каждый раз, и настоящее столкновение он
        уже не поймает.
        """
        self._expect(self.ca.NOT_SATISFIED, "НОЛЬ столкновений",
                     mutation=M_VERDICT_INVERTED)

    def test_a_door_that_narrows_the_payload_is_not_satisfied(self):
        """Снята ПОЛНАЯ ПОРЦИЯ: сторож перестал видеть реестр решений.

        Это несущая ось замера 09.08: сузь порцию — и сторож читает
        `INDEX.md` С ORIGIN, где строки нового решения ещё нет ПО
        ПОСТРОЕНИЮ; честная пара получает отказ, сессия обходит его флагом.
        """
        self._expect(self.ca.NOT_SATISFIED, "сузила ПОРЦИЮ",
                     mutation=M_PAYLOAD_NARROWED)

    def test_a_door_taking_the_guard_from_the_cwd_is_not_satisfied(self):
        """Сторож взят из КАТАЛОГА ВЫЗОВА вместо дерева пушера (ADR-796).

        Объявленный убийца — сцена ЧЕСТНОГО набора: в нейтральном каталоге
        сторожа нет вовсе, поэтому дверь отказывает работе, у которой
        столкновений ноль.
        """
        self._expect(self.ca.NOT_SATISFIED, "НОЛЬ столкновений",
                     mutation=M_GUARD_FROM_CWD)

    def test_a_door_preferring_the_cwd_guard_is_not_satisfied(self):
        """Дверь ПРЕДПОЧИТАЕТ сторожа из каталога вызова, когда он там есть.

        Эта форма мягче предыдущей и ею НЕ ловится: в нейтральном каталоге
        сторожа нет, поэтому все сцены, кроме одной, идут прежним путём.
        Её ловит РОВНО сцена подложного сторожа — без неё проверка ADR-796
        была бы избыточным гейтом.
        """
        self._expect(self.ca.NOT_SATISFIED, "ИЗ КАТАЛОГА ВЫЗОВА",
                     mutation=M_CWD_PREFERRED)

    def test_a_refusal_without_the_way_up_is_not_satisfied(self):
        """Из отказа убран путь наверх — по такому отказу нечего делать."""
        self._expect(self.ca.NOT_SATISFIED, "путь наверх",
                     mutation=M_NO_WAY_UP)

    def test_a_finding_labelled_unmeasured_is_not_satisfied(self):
        """ИЗМЕРЕННАЯ находка надела ярлык «НЕ ИЗМЕРЕНО» (инв. #17)."""
        self._expect(self.ca.NOT_SATISFIED, "третий исход слит с находкой",
                     mutation=M_FINDING_WEARS_UNMEASURED)

    def test_unmeasured_labelled_as_a_finding_is_not_satisfied(self):
        """Третий исход надел ярлык НАХОДКИ — чинить будут не то."""
        self._expect(self.ca.NOT_SATISFIED, "своего ЯРЛЫКА",
                     mutation=M_UNMEASURED_WEARS_FINDING)

    def test_an_unmeasured_refusal_hiding_the_path_is_not_satisfied(self):
        """Отказ fail-CLOSED не называет ПУТЬ ненайденного сторожа.

        Ярлык при этом на месте, поэтому ось ярлыков эту форму НЕ ловит: по
        отказу без пути не узнать, КАКОЕ дерево чинить.
        """
        self._expect(self.ca.NOT_SATISFIED, "ПУТЬ ненайденного сторожа",
                     mutation=M_UNMEASURED_HIDES_THE_PATH)

    def test_a_bypass_that_cannot_be_applied_is_not_satisfied(self):
        """Обход объявлен, а дверь всё равно отказывает — это не обход."""
        self._expect(self.ca.NOT_SATISFIED, "обход не работает",
                     mutation=M_BYPASS_DEAD)

    def test_a_silent_bypass_is_not_satisfied(self):
        """Обход сработал МОЛЧА — неотличим от неработающего гейта."""
        self._expect(self.ca.NOT_SATISFIED, "обход МОЛЧИТ",
                     mutation=M_BYPASS_SILENT)

    def test_a_bypass_dead_on_the_third_outcome_is_not_satisfied(self):
        """Обход мёртв на ВТОРОМ роде отказа (сторожа нет).

        Роды спрашиваются раздельно намеренно: обход, работающий на одном и
        мёртвый на другом, запер бы доставку в дереве без сторожа навсегда.
        """
        self._expect(self.ca.NOT_SATISFIED, "обход не работает",
                     mutation=M_BYPASS_DEAD_ON_UNMEASURED)

    def test_a_silent_bypass_on_the_third_outcome_is_not_satisfied(self):
        self._expect(self.ca.NOT_SATISFIED, "обход МОЛЧИТ",
                     mutation=M_BYPASS_SILENT_ON_UNMEASURED)

    def test_a_door_refusing_an_empty_set_is_not_satisfied(self):
        """Дверь ОТКАЗЫВАЕТ пушу, в котором решений нет вовсе.

        Без этой мутации проверка «на чистом наборе отказа нет» была бы
        ИЗБЫТОЧНЫМ гейтом (урок ADR-1237): ось «``True`` против ``False``» её
        не касается, а краснота тут заперла бы ЛЮБУЮ доставку.
        """
        self._expect(self.ca.NOT_SATISFIED, "ВЕРНОМ состоянии",
                     mutation=M_REFUSES_EMPTY_SET)

    def test_a_clean_verdict_that_is_not_true_is_not_satisfied(self):
        """На честном наборе дверь вернула ``False`` вместо ``True``.

        Отказа нет, поэтому ось отказа молчит — а отчёт двери уже лжёт:
        «измерено и чисто» стало неотличимо от «мерить было нечего»
        (инв. #17).
        """
        self._expect(self.ca.NOT_SATISFIED, "а не True",
                     mutation=M_CLEAN_VERDICT_IS_NOT_TRUE)

    def test_a_refusal_without_the_finding_label_is_not_satisfied(self):
        """У отказа снят ЕГО СОБСТВЕННЫЙ ярлык находки.

        Отказ состоялся и код возврата сторожа в нём есть — то есть ось
        «назван ли rc» эту форму НЕ ловит. Ловит её ось ЯРЛЫКОВ, и она же
        единственная, по которой читатель отличает род отказа от рода.
        """
        self._expect(self.ca.NOT_SATISFIED, "ярлык находки",
                     mutation=M_FINDING_LABEL_DROPPED)

    def test_a_refusal_that_hides_the_guard_verdict_is_not_satisfied(self):
        """Ярлык на месте, а КОД ВОЗВРАТА сторожа из отказа убран.

        Зеркальная половина предыдущей: по отказу без `rc` не узнать, что
        именно сказал сторож — «номер занят» или «сторож сам упал».
        """
        self._expect(self.ca.NOT_SATISFIED, "код возврата сторожа",
                     mutation=M_RC_NOT_NAMED)

    def test_a_refusal_wearing_both_labels_is_not_satisfied(self):
        """Отказ надел ОБА ярлыка сразу — род стал неразрешим.

        Свой ярлык у отказа при этом ЕСТЬ, поэтому ось «несёт ли он свой
        ярлык» эту форму НЕ ловит; ловит её зеркальная проверка «не несёт ли
        он ЧУЖОЙ». Без неё та была бы ИЗБЫТОЧНЫМ гейтом (урок ADR-1237).
        """
        self._expect(self.ca.NOT_SATISFIED, "ЯРЛЫК НАХОДКИ",
                     mutation=M_UNMEASURED_WEARS_BOTH_LABELS)

    def test_a_bypass_that_loses_the_verdict_is_not_satisfied(self):
        """Обход сработал, напечатал — и вернул ``None`` вместо ``True``.

        Отказа нет и обход не молчит, то есть обе соседние оси зелены; а
        отчёт двери уже нельзя отличить от «дверь ничего не решала».
        """
        self._expect(self.ca.NOT_SATISFIED, "а не True",
                     mutation=M_BYPASS_RETURNS_NOTHING)

    def test_a_second_cli_with_its_own_implementation_is_not_satisfied(self):
        """Второй CLI завёл СВОЮ `def` с тем же именем.

        Сверка ИМЁН (`__qualname__`/`__module__`) такого мутанта ПЕРЕЖИЛА БЫ
        (урок ADR-1239), а сверка с НАШЕЙ копией канона краснела бы на
        ВЕРНОМ коде: два независимых ввоза одного файла дают РАЗНЫЕ объекты.
        Поэтому вопрос задаётся `is` ВНУТРИ пространства имён второго CLI —
        ровно той формой, которой 26.08 не было вовсе.
        """
        why = self._expect(self.ca.NOT_SATISFIED, "СВОЙ объект",
                           batch_mutation=MB_SECOND_CLI_HAS_ITS_OWN)
        self.assertIn("ADR-145", why)


if __name__ == "__main__":                          # pragma: no cover
    unittest.main()
