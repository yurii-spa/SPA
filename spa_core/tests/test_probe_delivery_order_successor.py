"""Положительный контроль ПРОБЫ ПРИЁМКИ семнадцатой двери доставки (ADR-1243).

Предмет батареи — не дверь, а **проба**
``card_acceptance.PROBES["delivery_door_refuses_a_dangling_order_successor"]``.
Дверь свою батарею уже имеет (``test_delivery_order_successor.py``); здесь
спрашивается другое: **различает ли проба исправную дверь от сломанной.**

Правило ADR-333/208: новая проба регистрируется только с тестом, где она
ЗЕЛЕНА на целом контуре и КРАСНА на каждом порванном звене — с НАЗВАННЫМ
звеном. Проба, никогда не видевшая сломанной двери, — украшение (дословно
`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

**Звено рвётся МУТАЦИЕЙ НАСТОЯЩЕГО пушера в одноразовом корне, а не
подменой объекта.** Проба ввозит пушер ПО ПУТИ из ``repo_root`` в момент
зова, поэтому monkeypatch импортированного модуля её не касается вовсе —
контроль, устроенный подменой, проверял бы собственную фикстуру. Каждая
мутация объявляется ПАРОЙ «что → на что» и применяется с проверкой
``src.count(old) == 1``: якорь, встречающийся дважды, даёт «НЕ ПРИМЕНЕНА», а
это НЕ «убита» (урок #1385в).

**Тетрадь одноразового корня СИНТЕТИЧЕСКАЯ, и это НАЗВАННЫЙ выбор.** Возьми
батарея настоящую — она мерила бы состояние живого долга (замер 11.12 — шесть
висячих ссылок) и покраснела бы в день его погашения, то есть на ВЕРНОМ
состоянии. Синтетическая тетрадь несёт РОВНО одну висячую пару и один живой
заказ, поэтому дифференциальный путь двери пройден, а ответ не зависит от
того, что лежит сегодня на `origin`.
"""

from __future__ import annotations

import ast
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]

#: Тетрадь корня — СИНТЕТИЧЕСКАЯ (см. докстринг модуля): один живой заказ и
#: РОВНО одна висячая пара, чтобы дифференциальный путь двери был пройден.
_NOTEBOOK = (
    "# Сцена батареи пробы ADR-1243\n\n"
    "### Заказ G8000 — В АРХИВЕ\n\n"
    "Тело снято в архив. Живой заказ — G8002 ниже.\n\n"
    "### Заказ G8001 (следующему циклу)\n\n"
    "Тело живого заказа.\n"
)

_PROBE = "delivery_door_refuses_a_dangling_order_successor"
_PROBE_FN = "_probe_" + _PROBE


def _git(root: str, *args: str) -> None:
    subprocess.run(["git", "-C", root, *args], check=True,
                   capture_output=True, timeout=120)


class _Root:
    """Одноразовый корень: пушер (возможно мутированный) + приборы + git."""

    def __init__(self, *, mutation=None, census_mutation=None,
                 omit=(), notebook: bool = True):
        self.tmp = tempfile.mkdtemp(prefix="probe1243ctl_")
        self.root = os.path.join(self.tmp, "root")
        self.applied = True
        scripts = os.path.join(self.root, "scripts")
        os.makedirs(scripts, exist_ok=True)

        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        rel = self._notebook_rel()
        os.makedirs(os.path.join(self.root, os.path.dirname(rel)),
                    exist_ok=True)

        if "pusher" not in omit:
            self._copy(_ROOT / "push_to_github.py",
                       os.path.join(self.root, "push_to_github.py"), mutation)
        if "census" not in omit:
            self._copy(
                _ROOT / "scripts" / "order_successor_reference_census.py",
                os.path.join(scripts,
                             "order_successor_reference_census.py"),
                census_mutation)
        self._copy(_ROOT / "scripts" / "order_heading_collision_census.py",
                   os.path.join(scripts,
                                "order_heading_collision_census.py"), None)

        remote = os.path.join(self.tmp, "remote.git")
        subprocess.run(["git", "init", "--bare", "-b", "main", remote],
                       check=True, capture_output=True, timeout=60)
        subprocess.run(["git", "init", "-b", "main", self.root], check=True,
                       capture_output=True, timeout=60)
        if notebook:
            with io.open(os.path.join(self.root, rel), "w",
                         encoding="utf-8") as fh:
                fh.write(_NOTEBOOK)
        else:
            #: Корень БЕЗ тетради в вершине — третий исход двери, а не отказ.
            with io.open(os.path.join(self.root, "README.md"), "w",
                         encoding="utf-8") as fh:
                fh.write("корень без тетради\n")
        _git(self.root, "config", "user.email", "ctl@spa")
        _git(self.root, "config", "user.name", "ctl")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-m", "корень контроля")
        _git(self.root, "remote", "add", "origin", remote)
        _git(self.root, "push", "-u", "origin", "main")

    def _notebook_rel(self) -> str:
        import importlib.util as ilu
        path = _ROOT / "scripts" / "order_successor_reference_census.py"
        spec = ilu.spec_from_file_location("_ctl_census_rel", path)
        mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.NOTEBOOK_REL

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


class ProbeIsRegisteredAndGreenOnAWholeCircuit(unittest.TestCase):
    """Зелёная половина: целый контур обязан давать ``satisfied``."""

    @classmethod
    def setUpClass(cls):
        import sys
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))
        from spa_core.monitoring import card_acceptance as ca
        cls.ca = ca

    def test_the_probe_is_registered(self):
        self.assertIn(_PROBE, self.ca.PROBES)

    def test_an_unmutated_root_is_satisfied(self):
        """Целый контур: настоящая дверь + настоящие приборы ⇒ satisfied.

        Это ОБРАТНАЯ половина всей батареи. Без неё каждый красный тест ниже
        был бы объясним «проба всегда красна», и сломанную дверь от исправной
        она бы не различала.
        """
        root = _Root()
        try:
            self.assertTrue(root.applied)
            st, why = root.ask()
            self.assertEqual(st, self.ca.SATISFIED, why)
            self.assertIn("ОТКАЗЫВАЕТ", why)
        finally:
            root.close()


class ProbeRedddensOnEveryBrokenLink(unittest.TestCase):
    """Красная половина: на КАЖДОМ порванном звене — и звено НАЗВАНО."""

    @classmethod
    def setUpClass(cls):
        import sys
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))
        from spa_core.monitoring import card_acceptance as ca
        cls.ca = ca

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

        Первая редакция контроля спрашивала только путь — и мутация «снять
        проверку существования» ПЕРЕЖИЛА её: сообщение `ImportError` тоже
        называет путь, поэтому игла по пути не различала двух причин, которые
        инв. #17 требует различать. Спрашивается ИМЕННО третий исход.
        """
        why = self._expect(self.ca.UNMEASURED, "push_to_github.py",
                           omit=("pusher",))
        self.assertIn("не найден", why,
                      "причина не называет ОТСУТСТВИЕ файла — «нет файла» "
                      "слито с «не ввозится»")
        self.assertNotIn("не ввезён", why)

    def test_a_root_without_the_census_is_unmeasured(self):
        why = self._expect(self.ca.UNMEASURED,
                           "order_successor_reference_census.py",
                           omit=("census",))
        self.assertIn("не найден", why)

    def test_a_pusher_without_the_exit_code_is_unmeasured(self):
        """Снято ИМЯ, на котором стоит отчёт о коде отказа."""
        self._expect(self.ca.UNMEASURED, "DANGLING_SUCCESSOR_EXIT",
                     mutation=("DANGLING_SUCCESSOR_EXIT = 24",
                               "DANGLING_SUCCESSOR_EXIT_RENAMED = 24"))

    def test_a_census_without_its_parsing_door_is_unmeasured(self):
        self._expect(self.ca.UNMEASURED, "has_findings",
                     census_mutation=("def has_findings(",
                                      "def has_findings_renamed("))

    def test_a_scene_that_does_not_represent_growth_is_unmeasured(self):
        """Предпосылка сцены: прибор перестал ВИДЕТЬ притязание на преемника.

        Без этой сцены мутация «не сверять, что пар стало на одну больше» не
        закрывалась бы НИЧЕМ — то есть предпосылка была бы ИЗБЫТОЧНЫМ гейтом
        (урок ADR-1237), а не мерой. Ослепи дверь притязаний — и сцена РОСТА
        перестаёт изображать рост; проба обязана сказать это, а не зачесть
        молчание двери за «дверь работает».
        """
        why = self._expect(
            self.ca.UNMEASURED, "НЕ ОБЕСПЕЧЕНА",
            census_mutation=("    claimed = []\n", "    return []\n"
                             "    claimed = []\n"))
        self.assertIn("РОСТА", why)

    def test_a_root_whose_tip_has_no_notebook_is_unmeasured(self):
        """Усечённый клон / тетради в вершине нет — НЕ «цепь цела»."""
        why = self._expect(self.ca.UNMEASURED, "усечённый клон",
                           notebook=False)
        self.assertIn("отказ двери НЕ ИЗМЕРЕН", why)

    # ── НЕ ВЫПОЛНЕН: дверь сломана, и каждая поломка названа ──

    def test_a_door_that_never_refuses_is_not_satisfied(self):
        """Главное звено: гейт перестал ПОДНИМАТЬ отказ.

        Мутация оставляет построение исключения на месте и убирает `raise`:
        «объект отказа создан» и «доставка остановлена» — разные утверждения.
        """
        why = self._expect(
            self.ca.NOT_SATISFIED, "ПРОПУСКАЕТ",
            mutation=("        raise DeliveryGrowsDanglingSuccessors(",
                      "        DeliveryGrowsDanglingSuccessors("))
        self.assertIn("G9100", why, "проба не назвала заглушку сцены")

    def test_a_door_that_refuses_the_pre_existing_debt_is_not_satisfied(self):
        """Снят ДИФФЕРЕНЦИАЛ: давний обрыв стал «ростом».

        Это ровно краснота на ВЕРНОМ состоянии — она заперла бы чужую починку
        (урок ADR-1073), и проба обязана её НАЗВАТЬ, а не зачесть за строгость.
        """
        self._expect(self.ca.NOT_SATISFIED, "ВЕРНОМ состоянии",
                     mutation=("            if (stub, miss) in was:",
                               "            if False:"))

    def test_a_refusal_whose_head_names_nothing_is_not_satisfied(self):
        """Отказ есть, а ГОЛОВА его не называет ни заглушки, ни файла."""
        self._expect(self.ca.NOT_SATISFIED, "ГОЛОВЕ отказа",
                     mutation=('            f"{what}\\n"',
                               '            f"обрыв цепи\\n"'))

    def test_a_refusal_that_names_the_stub_only_in_its_tail_is_not_satisfied(
            self):
        """Голова отказа обобщена, а имена уехали в ХВОСТ.

        Это сцена, без которой НЕ ЗАКРЫВАЛАСЬ БЫ тавтология: проба, читающая
        подстроку по ВСЕМУ тексту отказа, нашла бы `G9100` в хвосте и объявила
        дверь исправной, хотя читатель видит ПЕРВУЮ строку и чинить по ней
        ничего не может (урок #1411б). Мутация «голова → хвост» и честная
        проба расходятся ровно здесь.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ГОЛОВЕ отказа",
            mutation=('            f"{what}\\n"\n'
                      '            f"Мерено дифференциально: уезжающие байты '
                      'против копии того же "',
                      '            f"обрыв цепи\\n"\n'
                      '            f"{what}\\n"\n'
                      '            f"Мерено дифференциально: уезжающие байты '
                      'против копии того же "'))

    def test_a_door_that_collapses_the_two_axes_is_not_satisfied(self):
        """Сиротство перестало быть СВОЕЙ осью в голове отказа.

        Вторая ось не схлопывается в первую: осиротеть тетрадь может и от
        заглушки, которая преемника не называет вовсе.
        """
        self._expect(self.ca.NOT_SATISFIED, "сиротство",
                     mutation=('        if first["state"] == "orphaned":',
                               '        if False:'))

    def test_a_door_that_judges_outside_its_scope_is_not_satisfied(self):
        """Снят охват: дверь судит путь, карточкой трекера не являющийся.

        **Якорь растянут до строки, РАЗЛИЧАЮЩЕЙ двери, и это не украшение.**
        Короткий якорь `if not any(f"/{p}" in rel …` стои́т ДОСЛОВНО так же у
        дверей-соседей (ADR-1060/1220/1239) — замер: **3** вхождения, и
        мутация вышла «НЕ ПРИМЕНЕНА», что НЕ есть «убита» (урок #1407б).
        Различает двери комментарий про производный индекс ЦЕПИ ЗАКАЗОВ.
        """
        self._expect(
            self.ca.NOT_SATISFIED, "ВНЕ охвата",
            mutation=('        if not any(f"/{p}" in rel or rel.startswith(p)\n'
                      '                   for p in TRACKER_PREFIXES):\n'
                      '            continue\n'
                      '        if not rel.endswith(".md"):\n'
                      '            continue\n'
                      '        if os.path.basename(rel) in '
                      'GENERATED_TRACKER_DOCS:\n'
                      '            continue                      '
                      '# производный индекс цепи заказов не несёт\n',
                      '        if not rel.endswith(".md"):\n'
                      '            continue\n'
                      '        if os.path.basename(rel) in '
                      'GENERATED_TRACKER_DOCS:\n'
                      '            continue                      '
                      '# производный индекс цепи заказов не несёт\n'))

    def test_a_door_that_calls_a_cardless_tracker_clean_is_not_satisfied(self):
        """«Заказов не несёт» схлопнуто в «цепь цела» — подмена замера."""
        self._expect(
            self.ca.NOT_SATISFIED, "no_orders",
            mutation=('            no_orders.append({"state": "no_orders", '
                      '"card": name})',
                      '            judged.append(name)'))

    def test_a_door_that_blows_up_is_not_satisfied_not_unmeasured(self):
        """Поломка защитой не является — и это НЕ «не измерено»."""
        why = self._expect(
            self.ca.NOT_SATISFIED, "УПАЛА",
            mutation=("    _SUCCESSOR_VERDICTS.clear()",
                      "    raise ZeroDivisionError('поломка сцены')\n"
                      "    _SUCCESSOR_VERDICTS.clear()"))
        #: Поломку проба обязана назвать ПОЛОМКОЙ, а не «слишком строгой
        #: дверью»: иначе упавший гейт читался бы как краснота на верном
        #: состоянии (инв. #17). Контроль нашёл эту склейку в самой пробе.
        self.assertNotIn("ВЕРНОМ состоянии", why)
        self.assertIn("ZeroDivisionError", why)


class ProbeDoesNotCarryTheAnswerAsALiteral(unittest.TestCase):
    """ADR-333: проба не проходит подстрокой и не несёт ответ литералом."""

    @classmethod
    def setUpClass(cls):
        import sys
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))
        from spa_core.monitoring import card_acceptance as ca
        cls.src = Path(ca.__file__).read_text(encoding="utf-8")
        cls.fn = next(n for n in ast.walk(ast.parse(cls.src))
                      if isinstance(n, ast.FunctionDef)
                      and n.name == _PROBE_FN)

    def test_the_scene_numbers_are_measured_not_literal_debt(self):
        """Номера живого долга в пробу НЕ вписаны.

        Впиши их — и проба отвечала бы о состоянии тетради на 11.12, а не о
        двери; в день погашения долга она покраснела бы на ВЕРНОМ состоянии.
        """
        literals = {n.value for n in ast.walk(self.fn)
                    if isinstance(n, ast.Constant)
                    and isinstance(n.value, str)}
        for number in ("G1143", "G1144", "G1122", "G1124", "G1118", "G1120",
                       "G1115", "G1116", "G1113", "G1114", "G1111", "G1112",
                       "G1193", "G1194"):
            self.assertNotIn(number, literals,
                             f"номер живого долга {number} вписан в пробу "
                             f"литералом — ADR-333")

    def test_the_scene_numbers_come_from_the_single_parsing_door(self):
        """Свободный номер берётся ЗАМЕРОМ текста дверью прибора."""
        calls = {ast.unparse(n.func) for n in ast.walk(self.fn)
                 if isinstance(n, ast.Call)}
        self.assertIn("census.stub_blocks", calls,
                      "перечень занятых номеров добыт не дверью прибора")
        self.assertIn("census.verdict", calls,
                      "предпосылка сцены сверена не дверью прибора")

    def test_the_probe_asks_the_server_for_the_tip_not_a_named_ref(self):
        """Вершина спрашивается У СЕРВЕРА (ADR-1112 п. 4), не ссылкой по имени.

        Мерка ПОДСТРОКОЙ здесь краснела бы НА СЕБЕ: слово `origin` стои́т и в
        докстринге. Поэтому спрашивается зов, а не вхождение слова.
        """
        calls = {ast.unparse(n.func) for n in ast.walk(self.fn)
                 if isinstance(n, ast.Call)}
        self.assertIn("pusher.origin_tip_sha", calls)
        argv = [ast.unparse(n) for n in ast.walk(self.fn)
                if isinstance(n, ast.Constant) and n.value == "rev-parse"]
        self.assertEqual(argv, [], "проба читает ссылку ПО ИМЕНИ")

    def test_the_probe_reads_the_head_of_the_refusal_not_the_whole_text(self):
        """Подстрока по ВСЕМУ тексту отказа — тавтология (урок #1411б).

        Отказ сам РАССКАЗЫВАЕТ про аварию 10.12 и называет в прозе номера
        `G1193`/`G1194`; проверка «номер встречается где-нибудь» прошла бы на
        двери, которая о МОЕЙ сцене не сказала ничего.
        """
        src = ast.unparse(self.fn)
        self.assertIn('refused.split', src,
                      "проба не режет отказ на голову и хвост")
        self.assertIn("in head", src,
                      "проба не спрашивает ГОЛОВУ отказа")


if __name__ == "__main__":
    unittest.main()
