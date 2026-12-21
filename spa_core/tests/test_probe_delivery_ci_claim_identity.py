"""Положительный контроль ПРОБЫ ПРИЁМКИ четырнадцатой двери доставки (ADR-1125).

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_an_unfalsifiable_ci_claim"]``.
У двери своя батарея уже есть (``test_delivery_ci_claim_identity.py``); здесь
спрашивается другое: **различает ли проба исправную дверь от сломанной.**

Это ровно то, чего не хватало предмету вилки ADR-1245/1246. Мутационный прибор
``scripts/delivery_door_mutation_probe.py`` ломает каждую дверь семьи в
fail-OPEN и спрашивает, сменила ли вердикт хоть одна зарегистрированная проба.
Замер цикла #1416 (свой зов, дерево НАЗВАНО): предмет РОВНО **2**, и
``enforce_delivery_ci_claim_identity`` — один из двух: «дверь сломана в
fail-OPEN, и ни одна из четырнадцати видящих проб вердикта НЕ СМЕНИЛА — её
исход не меряет никто». Проба без этой батареи вернула бы вопрос на шаг
назад — «проба есть, краснеет ли она на сломанной двери, НЕ ИЗМЕРЕНО».

Правило ADR-333/208: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ
звеном. Проба, никогда не видевшая сломанной двери, — украшение (дословно
`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Звено рвётся МУТАЦИЕЙ НАСТОЯЩЕГО пушера (и настоящего прибора разбора) в
одноразовом корне, а не подменой объекта.** Проба ввозит пушер ПО ПУТИ из
``repo_root`` в момент зова, поэтому monkeypatch импортированного модуля её не
касается вовсе — контроль, устроенный подменой, проверял бы собственную
фикстуру. Каждая мутация объявляется ПАРОЙ «что → на что» и применяется с
проверкой ``src.count(old) == 1``: якорь, встречающийся дважды, даёт «НЕ
ПРИМЕНЕНА», а это НЕ «убита» (урок #1385в). Три якоря пришлось РАСШИРИТЬ
именно по этой причине — ``if sha is None:``, ``if grown and allow:`` и
``for row in grown_undecided:`` стоят дословно так же у двери-соседа
``enforce_delivery_ref_provenance`` и в печати того же гейта.

**Сцена «ось разметки» написана ПОСЛЕ замера, а не из головы.** Пересказ в
кавычках ``«…»`` ось ``markup`` НЕ МЕРИТ: прибор отвечает на нём одинаково и
при ``markup=True``, и при ``markup=False``, то есть мутация «спросить прибор
без разметки» на такой сцене ВЫЖИЛА БЫ. Поэтому у пробы есть отдельная
страница со вставкой кода ``` `…` ```, где ответы противоположны
(``quoted_claim_of_another_record`` против ``unfalsifiable``) — мутация без
РАЗЛИЧАЮЩЕЙ сцены выживает (урок #1202).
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

_PROBE = "delivery_door_refuses_an_unfalsifiable_ci_claim"

_PROBER_REL = os.path.join("spa_core", "monitoring", "ci_claim_provenance.py")

#: ГЛАВНАЯ мутация — та самая fail-OPEN прибора ADR-1246: дверь зовётся,
#: отметка `called` ставится, вердиктов не возвращается ни одного.
_FAIL_OPEN = ('    _CI_CLAIM_GATE["called"] = True',
              '    _CI_CLAIM_GATE["called"] = True\n'
              '    return []')


class _Root:
    """Одноразовый корень: пушер и прибор разбора (возможно мутированные)."""

    def __init__(self, *, mutation=None, prober_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1249ctl_")
        self.root = os.path.join(self.tmp, "root")
        self.applied = True
        self.why = ""
        os.makedirs(os.path.join(self.root, os.path.dirname(_PROBER_REL)),
                    exist_ok=True)
        if "pusher" not in omit:
            self._copy(_ROOT / "push_to_github.py",
                       os.path.join(self.root, "push_to_github.py"), mutation)
        if "prober" not in omit:
            self._copy(_ROOT / _PROBER_REL,
                       os.path.join(self.root, _PROBER_REL), prober_mutation)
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
            self.ca._probe_delivery_door_refuses_an_unfalsifiable_ci_claim)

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
        разрешающимися — первая редакция такой пробы назвала ``Exception``
        пропавшим, и дефект был У МЕРКИ.
        """
        import ast
        import builtins
        import inspect
        src = inspect.getsource(
            self.ca._probe_delivery_door_refuses_an_unfalsifiable_ci_claim)
        tree = ast.parse("if True:\n" + "\n".join(
            "    " + line for line in src.splitlines()))
        pusher_src = (_ROOT / "push_to_github.py").read_text(encoding="utf-8")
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

    # ── НЕ ИЗМЕРЕНО: исходы различимы (инв. #17) ──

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

    def test_a_root_without_the_claim_prober_is_unmeasured(self):
        """Прибора разбора нет ⇒ предпосылку сцены НЕ ИЗМЕРИТЬ.

        И это НЕ «дверь сломана»: своей копии правил «что есть претензия» у
        пробы нет НАМЕРЕННО — разойдись она с прибором, проба считала бы
        находкой то, что гейт находкой не считает.
        """
        why = self._expect(self.ca.UNMEASURED, "ci_claim_provenance.py",
                           omit=("prober",))
        self.assertIn("не найден", why)

    def test_a_pusher_without_the_exit_code_is_unmeasured(self):
        """Снято ИМЯ, на котором стои́т отчёт о коде отказа четырнадцатой оси."""
        self._expect(self.ca.UNMEASURED, "CI_CLAIM_IDENTITY_EXIT",
                     mutation=("CI_CLAIM_IDENTITY_EXIT = 21",
                               "CI_CLAIM_IDENTITY_EXIT_RENAMED = 21"))

    def test_a_prober_without_the_records_door_is_unmeasured(self):
        """Снята дверь «текст → авторские записи»: сцену разобрать нечем."""
        self._expect(self.ca.UNMEASURED, "markdown_records",
                     prober_mutation=("def markdown_records(",
                                      "def markdown_records_renamed("))

    def test_a_scene_the_claim_door_reads_differently_is_unmeasured(self):
        """Предпосылка: безличная претензия разобрана НЕ ТАК, как объявлено.

        Без этой сцены сверка предпосылки не закрывалась бы НИЧЕМ — то есть
        была бы ИЗБЫТОЧНЫМ гейтом (урок ADR-1237), а не мерой. Сломай ось
        «прогон не назван» — и мои тексты перестают изображать рост; проба
        обязана сказать это, а не зачесть молчание двери за «дверь работает».
        """
        why = self._expect(
            self.ca.UNMEASURED, "предпосылка НЕ ОБЕСПЕЧЕНА",
            prober_mutation=('        row["kind"] = UNFALSIFIABLE',
                             '        row["kind"] = NO_CLAIM'))
        self.assertIn("'nameless'", why)

    def test_a_claim_door_that_crashes_on_the_scene_is_unmeasured(self):
        """Разбор УПАЛ ⇒ своя причина, а не «предпосылка не обеспечена».

        Найдено ПЕРВЫМ мутационным прогоном этой батареи, и дефектом был
        МОЙ НЕЕДЛ, а не код: мутация `if not got["run_ids"]:` → `if False
        and …` уводит прибор на `got["run_ids"][0]` при пустом списке, то
        есть роняет его `IndexError`-ом. Проба ОТВЕТИЛА верно («прибор не
        разобрал текст сцены»), а игла ждала текст СОСЕДНЕЙ ветки — ровно
        урок #1416а. Роли разделены: ту ветку мерит
        :meth:`test_a_scene_the_claim_door_reads_differently_is_unmeasured`,
        а эту — своя мутация.
        """
        why = self._expect(
            self.ca.UNMEASURED, "не разобрал текст сцены",
            prober_mutation=('    if not got["run_ids"]:',
                             '    if False and not got["run_ids"]:'))
        self.assertIn("IndexError", why,
                      "причина не называет САМУ поломку разбора")

    def test_a_scene_the_quotation_axis_reads_differently_is_unmeasured(self):
        """Предпосылка: третий исход оси цитаты на приборе НЕ ИЗОБРАЗИТЬ.

        Близнец предыдущего для ДРУГОЙ оси. Сломай «открыватель не
        закрылся» — и сцена ``grown_undecided`` перестаёт существовать;
        проба обязана назвать это причиной, а не судить дверь по сцене,
        которой не было.
        """
        why = self._expect(
            self.ca.UNMEASURED, "предпосылка НЕ ОБЕСПЕЧЕНА",
            prober_mutation=("        return QUOTE_UNDECIDED, (f\"у записи "
                             "есть открыватель цитаты в позиции \"",
                             "        return QUOTE_NONE, (f\"у записи "
                             "есть открыватель цитаты в позиции \""))
        self.assertIn("'undecided'", why)

    def test_a_prober_that_denies_the_finding_kind_is_unmeasured(self):
        """Претензия без прогона перестала быть НАХОДКОЙ ⇒ роста не изобразить."""
        self._expect(
            self.ca.UNMEASURED, "НАХОДКОЙ",
            prober_mutation=("FINDING_KINDS: frozenset[str] = frozenset({"
                             "UNFALSIFIABLE, COUNT_DIFFERS,",
                             "FINDING_KINDS: frozenset[str] = frozenset({"
                             "COUNT_DIFFERS,"))

    def test_a_prober_that_calls_the_undecided_axis_a_finding_is_unmeasured(self):
        """Верхний край вилки объявлен НАХОДКОЙ ⇒ третий исход не изобразить."""
        self._expect(
            self.ca.UNMEASURED, "третий исход",
            prober_mutation=("FINDING_KINDS: frozenset[str] = frozenset({"
                             "UNFALSIFIABLE, COUNT_DIFFERS,",
                             "FINDING_KINDS: frozenset[str] = frozenset({"
                             "QUOTATION_UNDECIDED, UNFALSIFIABLE, "
                             "COUNT_DIFFERS,"))

    def test_a_carrier_door_that_owns_everything_is_unmeasured(self):
        """Подкаталог носителя объявлен носителем ⇒ сцену охвата не изобразить.

        Охват прибора — ``base.glob(mask)``, то есть НЕ рекурсивно, и это
        ЗАМЕР его охвата, а не описка. Разойдись дверь с прибором — она
        судила бы файл, которого сторож не читает.
        """
        self._expect(
            self.ca.UNMEASURED, "вне охвата",
            mutation=('        if "/" in tail:\n            continue',
                      '        if False and "/" in tail:\n            continue'))

    def test_a_carrier_door_that_owns_nothing_is_unmeasured(self):
        """Ни один путь не числится носителем ⇒ сцену внутри охвата не изобразить."""
        self._expect(
            self.ca.UNMEASURED, "носителем",
            mutation=("        if not norm.startswith(folder):\n"
                      "            continue",
                      "        if True:\n            continue"))

    # ── НЕ ВЫПОЛНЕН: дверь сломана, и каждая поломка названа ──

    def test_a_door_that_returns_no_verdicts_is_not_satisfied(self):
        """ГЛАВНОЕ звено — та самая мутация fail-OPEN прибора ADR-1246.

        Дверь зовётся, отметка ``called`` ставится, а вердиктов не
        возвращается ни одного: дверь всегда говорит «чисто». Именно это
        поведение прибор ADR-1246 объявил НЕРАЗЛИЧИМЫМ четырнадцатью
        существующими пробами, и ровно его обязана поймать новая.
        """
        self._expect(self.ca.NOT_SATISFIED, "инв. #17", mutation=_FAIL_OPEN)

    def test_a_door_that_never_refuses_is_not_satisfied(self):
        """Дверь перестала ПОДНИМАТЬ отказ.

        Мутация оставляет построение исключения на месте и убирает ``raise``:
        «объект отказа создан» и «доставка остановлена» — разные утверждения.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
            mutation=("        raise DeliveryGrowsUnfalsifiableCiClaims(",
                      "        DeliveryGrowsUnfalsifiableCiClaims("))
        self.assertIn("ADR-1124", why,
                      "проба не назвала ЦЕНУ пропуска — замер «RED 140 имён» "
                      "против 84 у канонического читателя")

    def test_a_door_comparing_sets_instead_of_multisets_is_not_satisfied(self):
        """Кратность схлопнута в МНОЖЕСТВО: вторая копия уехала бы бесплатно.

        Множество второй копии не видит ПО ПОСТРОЕНИЮ, и «претензия такая
        уже была» не есть «второго члена класса нет».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "МНОЖЕСТВА",
            mutation=("        for ident in sorted((Counter(after) - "
                      "Counter(before)).elements()):",
                      "        for ident in sorted(set(after) - "
                      "set(before)):"))

    def test_a_door_whose_identity_is_a_line_number_is_not_satisfied(self):
        """Личность претензии стала НОМЕРОМ СТРОКИ.

        Тогда ростом становится сдвиг чужого абзаца, и дверь краснеет на
        доставке, которая претензий не добавляла вовсе.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ПЕРЕЕЗД",
            mutation=('    def _identity(row):\n        return " ".join('
                      '(row.get("segment") or "").split())',
                      '    def _identity(row):\n        return '
                      'f"{row.get(\'line\')}:" + " ".join('
                      '(row.get("segment") or "").split())'))

    def test_a_door_that_ignores_the_tip_side_is_not_satisfied(self):
        """Сторона «до доставки» обнулена ⇒ мерка стала АБСОЛЮТНОЙ.

        Это НЕСУЩАЯ половина ADR-1125: порог «претензий без личности быть не
        должно» запирает ЧУЖУЮ починку краснотой на ВЕРНОМ состоянии (урок
        ADR-1073).
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "НЕ ДОБАВЛЯЛА",
            # ⚠️ ADR-1335: якорь ПЕРЕНАВЕДЁН — вершина читается пакетом ВЫШЕ
            # цикла, и прежняя строка в двери больше не стои́т. Мутация та же:
            # сторона «до» обнуляется, мерка становится АБСОЛЮТНОЙ.
            mutation=("        before_text, why = before_by_rel[rel]",
                      '        before_text, why = "", None'))
        self.assertIn("ADR-1073", why)

    def test_a_door_that_reads_the_after_side_from_the_tip_is_not_satisfied(self):
        """Сторона «после доставки» взята ИЗ ВЕРШИНЫ ⇒ рост невидим НИКОГДА.

        Обратная половина предыдущей: дверь сверяет вершину сама с собой —
        знакомый класс «сверять одно и то же».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
            mutation=("        after, after_undecided, why = "
                      "_ci_claims_of_text(mod, carrier,\n"
                      "                                                     "
                      "   after_text)",
                      "        after, after_undecided, why = "
                      "_ci_claims_of_text(mod, carrier,\n"
                      "                                                     "
                      "   before_text)"))

    def test_a_door_asking_the_prober_without_markup_is_not_satisfied(self):
        """Прибор спрошен БЕЗ разметки ⇒ вставка кода перестала быть цитатой.

        Ошибка идёт в сторону НАХОДКИ: дословный пересказ строки аудита
        становится претензией автора. Сцена кавычек ``«…»`` эту мутацию НЕ
        различает — её убивает ТОЛЬКО страница со вставкой кода.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "вставки кода",
            mutation=("doc = mod.carrier_census(carrier, records=records, "
                      "markup=True, files=1)",
                      "doc = mod.carrier_census(carrier, records=records, "
                      "markup=False, files=1)"))

    def test_a_door_that_calls_an_undecided_axis_growth_is_not_satisfied(self):
        """Верхний край вилки схлопнут в род ``grown``.

        «Принадлежит претензия автору или пересказу, по этой записи НЕ
        ВИДНО» не есть «прогон не назван»: роды обязаны быть различимы.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "grown_undecided",
            mutation=('        _CI_CLAIM_VERDICTS.append({"state": '
                      '"grown_undecided", **row})',
                      '        _CI_CLAIM_VERDICTS.append({"state": '
                      '"grown", **row})'))

    def test_a_door_silent_about_the_undecided_axis_is_not_satisfied(self):
        """Верхний край вилки не докладывается ВОВСЕ ⇒ схлопнут в ноль.

        Обратная сторона предыдущей мутации: «ось молчит» становится
        неотличимо от «чисто», и разметка превращается в дорогу мимо двери.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "grown_undecided",
            mutation=('    for row in grown_undecided:\n'
                      '        _CI_CLAIM_VERDICTS.append({"state": '
                      '"grown_undecided", **row})',
                      '    for row in []:\n'
                      '        _CI_CLAIM_VERDICTS.append({"state": '
                      '"grown_undecided", **row})'))

    def test_a_door_saying_clean_without_a_single_judged_file_is_not_satisfied(self):
        """«Чисто» встало РЯДОМ с «не измерено» на одном и том же файле.

        Дверь нашла этот дефект на себе уже ПОСЛЕ своего первого
        мутационного прогона; мутация возвращает его.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "['unmeasured']",
            mutation=("    if not grown and judged:",
                      "    if not grown:"))

    def test_a_door_silent_on_an_unmeasured_tip_is_not_satisfied(self):
        """Вершину сервер не назвал, а дверь молчит вместо ``unmeasured``.

        «Вершина НЕ ИЗМЕРЕНА» есть наблюдение, и молчание сделало бы его
        неотличимым от «роста нет».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "['unmeasured']",
            # ⚠️ ADR-1335: якорь ПЕРЕНАВЕДЁН — между вопросом о вершине и
            # счётчиками встал ПАКЕТНЫЙ зов, и прежние пять строк подряд в
            # двери больше не стоя́т. Мутация та же: молчание вместо
            # `unmeasured`.
            mutation=("    if sha is None:\n"
                      "        return _unmeasured(sha_why)\n"
                      "\n"
                      "    # Вершина читается ОДНИМ зовом на ВЕСЬ набор",
                      "    if sha is None:\n"
                      "        return list(_CI_CLAIM_VERDICTS)\n"
                      "\n"
                      "    # Вершина читается ОДНИМ зовом на ВЕСЬ набор"))

    def test_a_door_whose_unmeasured_carries_no_reason_is_not_satisfied(self):
        """Род ``unmeasured`` пришёл БЕЗ причины — это молчание под видом замера."""
        self._expect(
            self.ca.NOT_SATISFIED, "БЕЗ причины",
            mutation=('        _CI_CLAIM_VERDICTS.append({"state": '
                      '"unmeasured", "reason": reason})',
                      '        _CI_CLAIM_VERDICTS.append({"state": '
                      '"unmeasured", "reason": None})'))

    def test_a_door_that_judges_paths_outside_its_scope_is_not_satisfied(self):
        """Отсев «путь носителю не принадлежит» снят: судится что угодно.

        Охват ОБЪЯВЛЕН прибором, и население за ним НЕ ИЗМЕРЕНО, а не
        объявлено пустым: дверь, судящая всё, отвечает на вопрос, которого ей
        не задавали.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ВНЕ охвата",
            mutation=("        if carrier is not None:\n"
                      "            surface.append((key, rel, carrier))",
                      "        if True:\n"
                      '            surface.append((key, rel, carrier or '
                      '"journal"))'))

    def test_a_door_whose_summary_cannot_tell_silence_from_emptiness(self):
        """«Звали, и носителей не было» слито с «гейт не зван НИ РАЗУ».

        Пустой перечень НЕ ЕСТЬ один исход, и склеить их — тот же дефект, что
        склеить «не измерено» со «сверено».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "не отличает",
            mutation=('        if _CI_CLAIM_GATE["called"]:\n'
                      '            return ("личность претензии о CI: файлов '
                      'носителей в наборе нет — "',
                      '        if False:\n'
                      '            return ("личность претензии о CI: файлов '
                      'носителей в наборе нет — "'))

    def test_a_summary_that_hides_an_old_debt_is_not_satisfied(self):
        """Итог на чужом долге перестал говорить «НЕ РАСТИТ».

        Читатель пуша видит ОДНУ строку итога; «не растит, и давнего долга
        нет» про долг в 80 личностей было бы ложью в сторону «чисто».
        """
        self._expect(
            self.ca.NOT_SATISFIED, "не говорит «НЕ",
            mutation=('        return (f"личность претензии о CI: НЕ РАСТИТ '
                      '(давних претензий без "',
                      '        return (f"личность претензии о CI: чисто '
                      '(давних претензий без "'))

    def test_a_summary_that_hides_the_undecided_axis_is_not_satisfied(self):
        """Итог перестал называть верхний край вилки.

        «НЕ ИЗМЕРЕНО (0 причин, ось цитаты молчит у 3)» и «чисто» — разные
        утверждения, и первое обязано быть видно в одной строке итога.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "верхнем крае",
            mutation=('                f"({len(unmeasured)} причин(а), ось '
                      'цитаты молчит у "',
                      '                f"({len(unmeasured)} причин(а), прочее '
                      'у "'))

    def test_a_door_refusing_without_naming_the_claim_is_not_satisfied(self):
        """Отказ пришёл, а ЧТО чинить — не сказано.

        Отказ без пути и без сегмента читается как «что-то не так» и чинится
        перебором по 429 страницам журналов.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "не назван",
            mutation=('        shown = "; ".join(f"{r[\'path\']}: '
                      '{r[\'claim\'][:180]}" for r in grown[:4])',
                      '        shown = "НЕКОТОРАЯ ПРЕТЕНЗИЯ"'))

    def test_a_door_calling_a_fresh_page_unmeasured_is_not_satisfied(self):
        """Страница, которой в вершине НЕТ, объявлена НЕ ИЗМЕРЕННОЙ.

        «Файла в вершине нет» есть ЗАМЕР нуля (``ls-tree`` вышел НУЛЁМ и
        промолчал), а «git не ответил» — другое состояние. Склей их — и
        каждая новая страница проходила бы бесплатно.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ЗАМЕР нуля",
            # ⚠️ ADR-1335: якорь ПЕРЕНАВЕДЁН на пакетную дверь — исход «пути
            # в вершине НЕТ» теперь кладётся в словарь ответа, а не
            # возвращается. Мутация та же: ЗАМЕР нуля выдан за «не измерено».
            mutation=('            out[rel] = ("", "")',
                      '            out[rel] = (None, "пути в вершине нет")'))

    def test_a_door_that_ignores_the_named_bypass_is_not_satisfied(self):
        """``--allow-unfalsifiable-ci-claim`` перестал снимать отказ.

        Обход объявлен правилом и есть честная дорога для «прогон не
        заказывался, и это сказано словами». Дверь, игнорирующая его,
        запирает работу, которую правило разрешило.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "отказ НЕ СНЯЛ",
            mutation=('    if grown and allow:\n        print("    ⚠️  '
                      '--allow-unfalsifiable-ci-claim: доставка добавляет "',
                      '    if grown and False:\n        print("    ⚠️  '
                      '--allow-unfalsifiable-ci-claim: доставка добавляет "'))

    def test_a_bypass_that_rewrites_the_verdict_kind_is_not_satisfied(self):
        """Обход переписал род находки в «чисто».

        Обход обязан НАЗЫВАТЬ находку, а не стирать её: иначе ``--allow-*``
        становится способом сделать дефект невидимым, а не осознанно
        пропущенным.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "переписывать",
            mutation=('              "остановит")\n'
                      '        return list(_CI_CLAIM_VERDICTS)',
                      '              "остановит")\n'
                      '        for _v in _CI_CLAIM_VERDICTS:\n'
                      '            _v["state"] = "clean"\n'
                      '        return list(_CI_CLAIM_VERDICTS)'))


if __name__ == "__main__":                                  # pragma: no cover
    unittest.main()
