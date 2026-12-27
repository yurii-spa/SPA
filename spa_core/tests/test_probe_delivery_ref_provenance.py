"""Положительный контроль ПРОБЫ ПРИЁМКИ тринадцатой двери доставки (ADR-1112).

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_an_ungated_ref_read"]``.
У двери свои тесты уже есть; здесь спрашивается другое: **различает ли проба
исправную дверь от сломанной.**

Это ПОСЛЕДНЕЕ, чего не хватало предмету вилки ADR-1245/1246. Мутационный прибор
``scripts/delivery_door_mutation_probe.py`` ломает каждую дверь семьи в
fail-OPEN и спрашивает, сменила ли вердикт хоть одна зарегистрированная проба.
Замер цикла #1418 (свой зов, дерево НАЗВАНО): дверей в вилке переписи 2,
``resolve_delivery_path`` РАЗЛИЧАЕТ ``delivery_refuses_an_unnamed_tree`` (база
``satisfied`` → мутант ``not_satisfied``), а про эту дверь прибор сказал
дословно: «дверь сломана в fail-OPEN, и ни одна из 14 видящих проб вердикта НЕ
СМЕНИЛА — её исход не меряет никто». ПРЕДМЕТ 1…1. Проба без этой батареи
вернула бы вопрос на шаг назад — «проба есть, краснеет ли она на сломанной
двери, НЕ ИЗМЕРЕНО».

Правило ADR-333/208: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ
звеном. Проба, никогда не видевшая сломанной двери, — украшение (дословно
`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Звено рвётся МУТАЦИЕЙ НАСТОЯЩЕГО пушера (и настоящего прибора разбора
ADR-362) в одноразовом корне, а не подменой объекта.** Проба ввозит пушер ПО
ПУТИ из ``repo_root`` в момент зова, поэтому monkeypatch импортированного
модуля её не касается вовсе — контроль, устроенный подменой, проверял бы
собственную фикстуру. Каждая мутация объявляется ПАРОЙ «что → на что» и
применяется с проверкой ``src.count(old) == 1``: якорь, встречающийся дважды,
даёт «НЕ ПРИМЕНЕНА», а это НЕ «убита» (урок #1385в). Якорь
``sha, sha_whence, sha_why = origin_tip_sha(root, branch)`` пришлось РАСШИРИТЬ
именно по этой причине — он стои́т дословно так же у двери-соседа
``enforce_delivery_ci_claim_identity``.

**«УБИТА» и «набор красен» — РАЗНЫЕ утверждения.** Каждая мутация ниже
объявляет СВОЙ needle, и драйвер цикла гонял её ВТОРЫМ прогоном отдельным
``-k <убийца>``: мутация, покрасившая СОСЕДНИЙ тест, записана как «убита НЕ
ТЕМ», а не как успех.

**Сцены пробы СИНТЕТИЧЕСКИЕ, и у трёх мутаций ниже род исхода НЕ МЕНЯЕТСЯ —
меняется ПРИЧИНА.** `mod is None`, `base_path is None` и пропуск проверки
`cat-file -e` все ведут к ``unmeasured``: игла по РОДУ их бы не различила, и
проба получила бы три избыточных гейта вместо трёх мер. Поэтому проба
спрашивает у третьего исхода ещё и то, ЧТО ИМЕННО не измерено (урок #1407а).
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

_PROBE = "delivery_door_refuses_an_ungated_ref_read"

_PROBER_REL = os.path.join("scripts", "python_git_ref_provenance.py")

#: ГЛАВНАЯ мутация — та самая fail-OPEN прибора ADR-1246: дверь зовётся,
#: отметка `called` ставится, вердиктов не возвращается ни одного.
_FAIL_OPEN = ('    _REF_PROVENANCE_GATE["called"] = True',
              '    _REF_PROVENANCE_GATE["called"] = True\n'
              '    return []')


class _Root:
    """Одноразовый корень: пушер и прибор разбора (возможно мутированные)."""

    def __init__(self, *, mutation=None, prober_mutation=None, omit=()):
        self.tmp = tempfile.mkdtemp(prefix="probe1250ctl_")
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
            self.ca._probe_delivery_door_refuses_an_ungated_ref_read)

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
            self.ca._probe_delivery_door_refuses_an_ungated_ref_read)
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

    def test_a_root_without_the_provenance_prober_is_unmeasured(self):
        """Прибора разбора нет ⇒ предпосылку сцены НЕ ИЗМЕРИТЬ.

        И это НЕ «дверь сломана»: своей копии правил «что есть зов без
        доказанной свежести» у пробы нет НАМЕРЕННО — разойдись она с прибором,
        проба считала бы находкой то, что гейт находкой не считает.
        """
        why = self._expect(self.ca.UNMEASURED, "python_git_ref_provenance.py",
                           omit=("prober",))
        self.assertIn("не найден", why)

    def test_a_pusher_without_the_summary_door_is_unmeasured(self):
        """Снята дверь итога: «гейт не зван» от «судить нечего» не отличить."""
        self._expect(self.ca.UNMEASURED, "delivery_ref_provenance_summary",
                     mutation=("def delivery_ref_provenance_summary() -> str:",
                               "def delivery_ref_provenance_summary_renamed() "
                               "-> str:"))

    def test_a_pusher_without_the_refusal_class_is_unmeasured(self):
        """Снято имя исключения, по ТИПУ которого проба читает отказ."""
        self._expect(self.ca.UNMEASURED, "DeliveryGrowsUngatedRefReads",
                     mutation=("class DeliveryGrowsUngatedRefReads(RuntimeError):",
                               "class DeliveryGrowsUngatedRefReadsRenamed("
                               "RuntimeError):"))

    def test_a_prober_without_the_census_door_is_unmeasured(self):
        """Снята дверь «дерево → зовы»: предпосылку сцены разобрать нечем."""
        self._expect(self.ca.UNMEASURED, "census",
                     prober_mutation=("def census(root: Path) -> dict:",
                                      "def census_renamed(root: Path) -> dict:"))

    def test_a_prober_without_the_subject_door_is_unmeasured(self):
        """Снята дверь «зовы → личности предмета»."""
        self._expect(self.ca.UNMEASURED, "subject_keys",
                     prober_mutation=("def subject_keys(rows) -> list:",
                                      "def subject_keys_renamed(rows) -> list:"))

    def test_a_prober_without_the_schema_name_is_unmeasured(self):
        """Снято имя схемы базы — а проба обязана брать её У ПРИБОРА.

        Литерал схемы в пробе означал бы, что сцена «база уезжает» написана
        по МОЕЙ догадке о правилах прибора, а не по его объявлению.
        """
        self._expect(self.ca.UNMEASURED, "BASELINE_SCHEMA",
                     prober_mutation=(
                         'BASELINE_SCHEMA = "python-git-ref-provenance-baseline/2"',
                         'BASELINE_SCHEMA_RENAMED = '
                         '"python-git-ref-provenance-baseline/2"'))

    def test_a_scene_the_prober_reads_as_empty_is_unmeasured(self):
        """Предпосылка: зов сцены перестал быть ПРЕДМЕТОМ прибора.

        Без этой сцены сверка предпосылки не закрывалась бы НИЧЕМ — то есть
        была бы ИЗБЫТОЧНЫМ гейтом (урок ADR-1237), а не мерой. Сломай ось
        «кэш прочитан без доказательства свежести» — и мои исходники
        перестают изображать рост; проба обязана сказать это, а не зачесть
        молчание двери за «дверь работает».
        """
        why = self._expect(
            self.ca.UNMEASURED, "предпосылка НЕ ОБЕСПЕЧЕНА",
            prober_mutation=(
                '_SUBJECT_VERDICTS = ("asked_not_gated", "cache_only", '
                '"unmeasured")',
                '_SUBJECT_VERDICTS = ("asked_and_gated",)'))
        self.assertIn("'reads'", why)
        self.assertIn("как []", why,
                      "needle не отличает «прибор не видит зова» от «видит "
                      "его под ДРУГОЙ личностью» — у этих мутаций разные "
                      "дефекты и разные починки")

    def test_a_scene_whose_identity_carries_a_line_number_is_unmeasured(self):
        """Предпосылка: личность зова снова стала адресом строки.

        Это та самая миграция ADR-362: личность ``файл:строка`` объявляла
        РОСТОМ посторонний сдвиг на +4. Вернись она — сцена «переезд» перестаёт
        изображать переезд, и проба обязана назвать это причиной.
        """
        why = self._expect(
            self.ca.UNMEASURED, "предпосылка НЕ ОБЕСПЕЧЕНА",
            prober_mutation=(
                '    return (f"{r[\'file\']}::{r.get(\'func\') or \'<module>\'}"\n'
                '            f"::{r.get(\'sub\')}:{r.get(\'ref\')}")',
                '    return (f"{r[\'file\']}::{r.get(\'func\') or \'<module>\'}"\n'
                '            f"::{r.get(\'sub\')}:{r.get(\'ref\')}:{r[\'line\']}")'))
        self.assertIn("rev-parse:origin/main:", why,
                      "needle не показывает, что личность понесла НОМЕР "
                      "СТРОКИ — а именно это и есть дефект")

    def test_a_prober_that_crashes_on_the_scene_is_unmeasured(self):
        """Разбор УПАЛ ⇒ своя причина, а не «предпосылка не обеспечена».

        Роли разделены намеренно (урок #1416б): склей их — и одна из двух
        ветвей не мерила бы НИЧЕГО при зелёном наборе.
        """
        why = self._expect(
            self.ca.UNMEASURED, "не разобрал исходник сцены",
            prober_mutation=("    files = python_files(root)",
                             "    files = python_files(root)\n"
                             "    raise RuntimeError('сцена ADR-1250')"))
        self.assertIn("RuntimeError", why,
                      "причина не называет САМУ поломку разбора")

    # ── СЛОМАННАЯ ДВЕРЬ: проба обязана КРАСНЕТЬ ──

    def test_a_door_that_returns_nothing_is_caught(self):
        """fail-OPEN прибора ADR-1246 — главная мутация всей вилки."""
        self._expect(self.ca.NOT_SATISFIED, "а не ['clean']",
                     mutation=_FAIL_OPEN)

    def test_a_door_that_never_refuses_is_caught(self):
        """Отказ снят: рост назван и пропущен."""
        self._expect(self.ca.NOT_SATISFIED, "НЕ ОТКАЗАЛА доставке, ДОБАВЛЯЮЩЕЙ",
                     mutation=("    if grown:\n"
                               "        raise DeliveryGrowsUngatedRefReads(",
                               "    if False and grown:\n"
                               "        raise DeliveryGrowsUngatedRefReads("))

    def test_a_door_that_refuses_the_whole_debt_is_caught(self):
        """Мерка перестала быть дифференциальной: чужой долг стал отказом.

        Это НЕСУЩАЯ половина ADR-1112: порог «зовов без доказанной свежести
        быть не должно» запер бы ЧУЖУЮ починку краснотой на ВЕРНОМ состоянии.
        """
        self._expect(self.ca.NOT_SATISFIED, "ЧУЖОГО давнего долга",
                     mutation=("    grown = sorted(new_after - new_before)",
                               "    grown = sorted(new_after)"))

    def test_a_door_with_the_difference_inverted_is_caught(self):
        """Стороны сравнения поменяны местами: рост стал невидим."""
        self._expect(self.ca.NOT_SATISFIED, "НЕ ОТКАЗАЛА доставке, ДОБАВЛЯЮЩЕЙ",
                     mutation=("    grown = sorted(new_after - new_before)",
                               "    grown = sorted(new_before - new_after)"))

    def test_a_door_that_calls_an_old_debt_clean_is_caught(self):
        """«Долг не мой» схлопнут в «долга нет» — инв. #17 наизнанку."""
        self._expect(self.ca.NOT_SATISFIED, "давний долг дал роды",
                     mutation=('            "state": "debt" if debt else '
                               '"clean", "debt": len(debt),',
                               '            "state": "clean", '
                               '"debt": len(debt),'))

    def test_a_door_that_reads_the_baseline_only_from_the_tip_is_caught(self):
        """База храповика взята из ВЕРШИНЫ, хотя уезжает этим же пушем.

        Тот же довод, что у ADR-1060/1073: «база в дереве» и «база на origin
        ПОСЛЕ пуша» — РАЗНЫЕ утверждения.
        """
        self._expect(self.ca.NOT_SATISFIED, "УЕЗЖАЕТ этим же пушем",
                     mutation=('        if key.replace(os.sep, "/").endswith('
                               'PROVENANCE_BASELINE_REL):',
                               '        if False and key.replace(os.sep, "/")'
                               '.endswith(PROVENANCE_BASELINE_REL):'))

    def test_a_door_that_hides_where_the_baseline_came_from_is_caught(self):
        """Источник базы не НАЗВАН — молча подставить чужой граф хуже ошибки."""
        self._expect(self.ca.NOT_SATISFIED, "откуда взята база",
                     mutation=('            return dest, "уезжает этим пушем", '
                               'None',
                               '            return dest, "", None'))

    def test_a_door_that_reads_the_cached_ref_is_caught(self):
        """Вершина спрошена ПО ИМЕНИ, а не у сервера.

        Это собственная находка двери на себе (ADR-1112 п. 4): первая её
        редакция читала `origin/<ветка>` по имени и покраснела на себе же.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "прочитала КЭШ",
            mutation=('        r = subprocess.run(["git", "-C", str(root), '
                      '"ls-remote", "origin",\n'
                      '                            f"refs/heads/{branch}"],',
                      '        r = subprocess.run(["git", "-C", str(root), '
                      '"rev-parse",\n'
                      '                            f"refs/remotes/origin/'
                      '{branch}"],'))

    def test_a_door_that_shadows_the_local_head_is_caught(self):
        """Тень набрана из HEAD клона, а не из вершины сервера.

        Сцена различает это ровно потому, что в ней ТРИ разные вершины:
        сервер несёт зов, а кэш и локальный HEAD — нет.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "при УСТАРЕВШЕМ кэше роды",
            mutation=('        arch = subprocess.run(["git", "-C", str(root), '
                      '"archive", sha,',
                      '        arch = subprocess.run(["git", "-C", str(root), '
                      '"archive", "HEAD",'))

    def test_a_door_that_skips_the_object_presence_check_is_caught(self):
        """Наличие объекта спрошено НЕ КОДОМ ВОЗВРАТА `cat-file -e`.

        Род исхода у этой мутации НЕ МЕНЯЕТСЯ (обе ветви дают
        ``unmeasured``) — меняется ПРИЧИНА, и именно её проба и спрашивает.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "не называет отсутствие объекта",
            mutation=('    if probe.returncode != 0:\n'
                      '        return None, None, (f"сервер назвал вершину '
                      '{sha[:9]}, но этого "',
                      '    if False and probe.returncode != 0:\n'
                      '        return None, None, (f"сервер назвал вершину '
                      '{sha[:9]}, но этого "'))

    def test_a_door_that_judges_every_kind_of_file_is_caught(self):
        """Судится не только `*.py`, хотя перепись прибора читает только их."""
        self._expect(self.ca.NOT_SATISFIED, "судить там нечего",
                     mutation=('        if key.replace(os.sep, "/").endswith'
                               '(".py"):\n            delivered_py.append(key)',
                               '        if True or key.replace(os.sep, "/")'
                               '.endswith(".py"):\n'
                               '            delivered_py.append(key)'))

    def test_a_door_without_the_short_circuit_is_caught(self):
        """Короткое замыкание снято: набор без кода получает вердикт."""
        self._expect(self.ca.NOT_SATISFIED, "судить там нечего",
                     mutation=('    if not delivered_py:\n'
                               '        print(f"  '
                               '{delivery_ref_provenance_summary()}")',
                               '    if False and not delivered_py:\n'
                               '        print(f"  '
                               '{delivery_ref_provenance_summary()}")'))

    def test_a_door_that_never_marks_itself_called_is_caught(self):
        """«Гейт не зван НИ РАЗУ» и «звали, кода не было» слились в одно."""
        self._expect(self.ca.NOT_SATISFIED, "обязано отличаться",
                     mutation=('    _REF_PROVENANCE_GATE["called"] = True',
                               '    _REF_PROVENANCE_GATE["called"] = False'))

    def test_a_door_that_ignores_the_named_bypass_is_caught(self):
        """Обход, который не обходит, есть отсутствие обхода."""
        self._expect(self.ca.NOT_SATISFIED, "доставку ОСТАНОВИЛ",
                     mutation=('    if grown and allow:\n'
                               '        print("    ⚠️  --allow-ungated-ref-read',
                               '    if False and grown and allow:\n'
                               '        print("    ⚠️  --allow-ungated-ref-read'))

    def test_a_bypass_that_erases_the_verdict_kind_is_caught(self):
        """Обход НАЗЫВАЕТ рост, а не стирает его."""
        self._expect(self.ca.NOT_SATISFIED, "под обходом род стал",
                     mutation=('              "непроверенных чтений, это '
                               'НАЗВАНО, но доставку не остановит")\n'
                               '        return list(_REF_PROVENANCE_VERDICTS)',
                               '              "непроверенных чтений, это '
                               'НАЗВАНО, но доставку не остановит")\n'
                               '        return []'))

    def test_a_door_that_calls_unmeasured_clean_is_caught(self):
        """Третий исход переодет в первый — ровно предмет инв. #17."""
        self._expect(self.ca.NOT_SATISFIED, "без прибора разбора роды",
                     mutation=('        _REF_PROVENANCE_VERDICTS.append('
                               '{"state": "unmeasured",',
                               '        _REF_PROVENANCE_VERDICTS.append('
                               '{"state": "clean",'))

    def test_a_door_that_proceeds_without_its_parser_is_caught(self):
        """Прибора нет, а дверь идёт дальше: ПРИЧИНА перестаёт его называть.

        Род при этом остаётся ``unmeasured`` — поэтому игла здесь по ПРИЧИНЕ,
        а не по роду.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "не называет прибор, которого",
            mutation=('    mod, parser_why = _provenance_prober(runner_file)\n'
                      '    if mod is None:',
                      '    mod, parser_why = _provenance_prober(runner_file)\n'
                      '    if False and mod is None:'))

    def test_a_door_that_proceeds_without_a_baseline_is_caught(self):
        """Базы взять неоткуда, а дверь идёт дальше: причина уже не о базе."""
        self._expect(
            self.ca.NOT_SATISFIED, "не называет базу, которой нет",
            mutation=('        if base_path is None:\n'
                      '            return _unmeasured(base_why)',
                      '        if False and base_path is None:\n'
                      '            return _unmeasured(base_why)'))

    def test_a_door_that_proceeds_on_a_path_outside_the_tree_is_caught(self):
        """Путь вне дерева доставки обязан давать третий исход, а не поломку."""
        self._expect(self.ca.NOT_SATISFIED, "дал отказ, а не третий исход",
                     mutation=(
                         '        if rel is None:\n'
                         '            return _unmeasured(\n'
                         '                f"путь {_display_path(key)} не лежит '
                         'внутри дерева {root} — "',
                         '        if False and rel is None:\n'
                         '            return _unmeasured(\n'
                         '                f"путь {_display_path(key)} не лежит '
                         'внутри дерева {root} — "'))

    def test_a_door_with_the_branch_hardcoded_is_caught(self):
        """Ветка — ВХОД, а не литерал `main`."""
        self._expect(
            self.ca.NOT_SATISFIED, "дверь рост НЕ НАШЛА",
            mutation=('    sha, sha_whence, sha_why = origin_tip_sha(root, '
                      'branch)\n'
                      '    if sha is None:\n'
                      '        return _unmeasured(sha_why)\n\n'
                      '    work = Path(_tmp.mkdtemp(prefix="refprov1112_"))',
                      '    sha, sha_whence, sha_why = origin_tip_sha(root, '
                      '"main")\n'
                      '    if sha is None:\n'
                      '        return _unmeasured(sha_why)\n\n'
                      '    work = Path(_tmp.mkdtemp(prefix="refprov1112_"))'))

    def test_a_refusal_head_without_the_identity_is_caught(self):
        """Читатель видит ПЕРВУЮ строку отказа (урок #1407в)."""
        self._expect(self.ca.NOT_SATISFIED, "не называет личность зова",
                     mutation=('+ "; ".join(grown)', '+ ""'))

    def test_a_refusal_head_without_the_branch_is_caught(self):
        """Отказ без имени ветки не говорит, о чьей свежести речь."""
        self._expect(self.ca.NOT_SATISFIED, "не называет ветку",
                     mutation=('f"`origin/{branch}` без доказанной свежести: "',
                               'f"без доказанной свежести: "'))

    def test_a_renumbered_exit_code_is_caught(self):
        """Код отказа объявлен правилом доставки — 20, и это не вкусовщина."""
        self._expect(self.ca.NOT_SATISFIED, "код отказа тринадцатой оси",
                     mutation=("UNGATED_REF_READ_EXIT = 20",
                               "UNGATED_REF_READ_EXIT = 21"))


if __name__ == "__main__":                                  # pragma: no cover
    unittest.main()
