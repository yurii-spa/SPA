# -*- coding: utf-8 -*-
"""Контроль пробы приёмки `order_successor_chain_is_whole_at_origin` (ADR-1260).

ЗАЧЕМ ЭТА БАТАРЕЯ. Проба объявлена критерием карточки
`inbox-shest-visyachih-ssylok-na-preemnika-v-ka`, и `.claude/rules/acceptance.md`
п. 3 требует у новой пробы контроля В ОБЕ СТОРОНЫ: зелёная на ЦЕЛОМ контуре и
КРАСНАЯ на КАЖДОМ порванном звене — с НАЗВАННЫМ звеном. Проба, которую никто не
ронял, — украшение: «зелено» у неё неотличимо от «мерка мертва».

ЧЕМ ЭТА ПРОБА ОТЛИЧАЕТСЯ ОТ СОСЕДКИ. `delivery_door_refuses_a_dangling_order_successor`
(ADR-1243) спрашивает ДВЕРЬ ДОСТАВКИ: отказывает ли она пушу, РАСТЯЩЕМУ обрывы.
Её мерка ДИФФЕРЕНЦИАЛЬНА намеренно, поэтому долг она не гасит НИКОГДА и о
состоянии не говорит ничего. Эта проба спрашивает СОСТОЯНИЕ: остался ли на
origin хоть один обрыв. Два разных вопроса, и зелёный ответ на первый никогда не
есть ответ на второй.

СЦЕНА — ОДНОРАЗОВЫЙ GIT-РЕПОЗИТОРИЙ, И ЭТО НЕ УДОБСТВО. Проба читает байты
тетради из ВЕРШИНЫ origin (`origin_tip_sha` → неизменяемый sha → `cat-file
blob`), а не из рабочего дерева, — и батарея обязана проверять именно этот путь.
Имя ветки задаётся `git init -b main` ЯВНО: `init.defaultBranch` есть свойство
ХОСТА (`.claude/rules/deployment.md` § «GIT-ОКРУЖЕНИЕ в тестах»), и фикстура,
промолчавшая о нём, зелена на Маке и красна на `ubuntu-latest`.

ЧИТАТЕЛИ — НАСТОЯЩИЕ. В одноразовое дерево копируются ПОДЛИННЫЕ
`scripts/order_successor_reference_census.py` и дверь заголовков ADR-1220
`scripts/order_heading_collision_census.py`: подмена читателя своей копией
проверяла бы мою догадку о его правилах, а не его.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE = "order_successor_chain_is_whole_at_origin"
NOTEBOOK = ("nimbalyst-local/tracker/"
            "inbox-task-portfolio-cio-dynamic-capital-alloc.md")

#: Заглушка пушера: отдаёт вершину, не выходя в сеть. Проба спрашивает у неё
#: РОВНО то, что спрашивает у настоящей (`origin_tip_sha`), поэтому путь
#: «вершина → неизменяемый sha → blob» батареей ПРОЙДЕН, а не обойдён.
PUSHER_OK = '''
import subprocess


def origin_tip_sha(root, branch="main"):
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None, None, "HEAD одноразовой сцены не прочитан"
    return r.stdout.strip(), "сцена батареи ADR-1260", None
'''

PUSHER_NO_TIP = '''
def origin_tip_sha(root, branch="main"):
    return None, None, "`git ls-remote origin` отказал (сцена батареи)"
'''

PUSHER_NO_DOOR = '''
def something_else():
    return None
'''

LIVE = ("### Заказ G9001 (следующему циклу)\n\n"
        "Тело живого заказа сцены.\n\n")
STUB_OK = ("### Заказ G9000 — В АРХИВЕ\n\n"
           "Тело снято в архив. Живой заказ — G9001 ниже.\n\n")
STUB_DANGLING = ("### Заказ G9000 — В АРХИВЕ\n\n"
                 "Тело снято в архив. Живой заказ — G9002 ниже.\n\n")
STUB_NO_CLAIM = ("### Заказ G9000 — В АРХИВЕ\n\n"
                 "Тело снято в архив по порядку G1059 п. 6.\n\n")
STUB_ORPHAN = ("### Заказ G9001 — В АРХИВЕ\n\n"
               "Тело снято в архив, замены нет.\n\n")


class OrderSuccessorChainProbeControl(unittest.TestCase):
    """Каждый тест — порванное звено контура, и звено НАЗВАНО в сообщении."""

    maxDiff = None

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="c1429probe_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = Path(self.tmp) / "tree"
        (self.root / "scripts").mkdir(parents=True)
        (self.root / NOTEBOOK).parent.mkdir(parents=True)
        for rel in ("scripts/order_successor_reference_census.py",
                    "scripts/order_heading_collision_census.py"):
            shutil.copy2(REPO / rel, self.root / rel)
        (self.root / "push_to_github.py").write_text(PUSHER_OK,
                                                     encoding="utf-8")

    # ── служебное ────────────────────────────────────────────────────────
    def _git(self, *args):
        r = subprocess.run(["git", "-C", str(self.root), *args],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0,
                         f"git {' '.join(args)} отказал: {r.stderr[:400]}")
        return r.stdout

    def _commit(self, *, body: str | bytes | None, also_on_disk=None):
        """Создаёт сцену: байты тетради уезжают в ВЕРШИНУ, а не только на диск.

        ``body=None`` ⇒ тетрадь в коммит НЕ попадает (сцена «байтов в вершине
        нет»), а ``also_on_disk`` кладёт её в РАБОЧЕЕ дерево — именно так
        проверяется, что отката на дерево у пробы НЕТ.
        """
        #: Имя ветки — ВХОД сцены, а не свойство хоста (см. докстринг модуля).
        self._git("init", "-b", "main")
        self._git("config", "user.email", "probe@example.invalid")
        self._git("config", "user.name", "ADR-1260 probe battery")
        path = self.root / NOTEBOOK
        if body is not None:
            if isinstance(body, bytes):
                path.write_bytes(body)
            else:
                path.write_text(body, encoding="utf-8")
            self._git("add", NOTEBOOK)
        else:
            (self.root / "README.scene").write_text("сцена без тетради\n",
                                                    encoding="utf-8")
            self._git("add", "README.scene")
        self._git("commit", "-m", "сцена батареи ADR-1260")
        if also_on_disk is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(also_on_disk, encoding="utf-8")

    def _run(self):
        return ca.PROBES[PROBE](None, repo_root=str(self.root))

    # ── 1. ЦЕЛЫЙ КОНТУР ─────────────────────────────────────────────────
    def test_a_whole_contour_is_satisfied(self):
        """Цепь цела ⇒ `satisfied`, и обе половины контроля НАЗВАНЫ в тексте.

        Вакуумно зелёная проба — не мера: если «зелено» достаётся и мёртвой
        мерке, вердикт ни о чём. Поэтому проба обязана СКАЗАТЬ, что контроль
        подтверждён, и именно это здесь проверяется.
        """
        self._commit(body=STUB_OK + STUB_NO_CLAIM.replace("G9000", "G8999")
                     + LIVE)
        state, why = self._run()
        self.assertEqual(state, ca.SATISFIED, why)
        self.assertIn("цепь ЦЕЛА", why)
        self.assertIn("контроль мерки подтверждён", why)

    # ── 2. СОСТОЯНИЕ: ОБРЫВ И СИРОТСТВО ─────────────────────────────────
    def test_b_one_dangling_pair_is_not_satisfied_and_named(self):
        """Один обрыв ⇒ `not_satisfied`, и ПАРА названа ОБОИМИ концами.

        Назвать только заглушку значило бы оставить читателя без второго
        конца: тождество обрыва есть ПАРА (урок ADR-1243).
        """
        self._commit(body=STUB_DANGLING + LIVE)
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("G9000→G9002", why)
        self.assertIn("висячих ссылок на преемника: 1", why)

    def test_b2_every_dangling_pair_is_named_not_just_the_first(self):
        """ДВА обрыва ⇒ названы ОБА. Мера, печатающая первый, скрывает долг."""
        self._commit(body=(STUB_DANGLING
                           + STUB_DANGLING.replace("G9000", "G8998")
                                          .replace("G9002", "G8997")
                           + LIVE))
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("G9000→G9002", why)
        self.assertIn("G8998→G8997", why)
        self.assertIn("висячих ссылок на преемника: 2", why)

    def test_c_orphaned_notebook_is_its_own_verdict(self):
        """Тетрадь БЕЗ живого заказа ⇒ `not_satisfied` СВОИМ родом.

        Это сам вред 10.12 (цикл #1404 уехал на origin без заказа вовсе), и в
        обрыв он не схлопывается: осиротеть тетрадь может и от заглушки, что
        преемника не называет.
        """
        self._commit(body=STUB_ORPHAN)
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("ОСИРОТЕЛА", why)

    # ── 3. ПОРВАННЫЕ ЗВЕНЬЯ КОНТУРА — каждое со СВОЕЙ причиной ──────────
    def test_d_missing_pusher_is_unmeasured(self):
        self._commit(body=STUB_OK + LIVE)
        (self.root / "push_to_github.py").unlink()
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("push_to_github.py", why)

    def test_d2_pusher_without_the_tip_door_is_unmeasured(self):
        """У пушера нет `origin_tip_sha` ⇒ НЕ ИЗМЕРЕНО, и читать ссылку по
        ИМЕНИ взамен запрещено (ADR-1112) — это сказано в причине."""
        self._commit(body=STUB_OK + LIVE)
        (self.root / "push_to_github.py").write_text(PUSHER_NO_DOOR,
                                                     encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("origin_tip_sha", why)

    def test_d3_unmeasured_tip_is_unmeasured(self):
        self._commit(body=STUB_OK + LIVE)
        (self.root / "push_to_github.py").write_text(PUSHER_NO_TIP,
                                                     encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("вершина origin НЕ ИЗМЕРЕНА", why)

    def test_e_missing_census_is_unmeasured(self):
        self._commit(body=STUB_OK + LIVE)
        (self.root / "scripts/order_successor_reference_census.py").unlink()
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("order_successor_reference_census.py", why)

    def test_e2_census_without_verdict_is_unmeasured(self):
        """Прибор ввезён, а разбора в нём нет ⇒ НЕ ИЗМЕРЕНО с НАЗВАННЫМ именем.

        «Имя есть» мерится ОТСУТСТВИЕМ атрибута, а не подстрокой: имя функции
        есть ПРЕФИКС своего переименования.
        """
        self._commit(body=STUB_OK + LIVE)
        path = self.root / "scripts/order_successor_reference_census.py"
        src = path.read_text(encoding="utf-8")
        self.assertEqual(src.count("\ndef verdict("), 1,
                         "якорь `def verdict(` не уникален — сцену НЕ ПОСТРОИТЬ")
        path.write_text(src.replace("\ndef verdict(", "\ndef verdict_GONE("),
                        encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("verdict", why)

    def test_e3_missing_heading_door_is_unmeasured(self):
        """Дверь заголовков ADR-1220 не ввезена ⇒ НЕ ИЗМЕРЕНО.

        Своей копии правила «что есть заказ» у пробы нет: разойдись копия с
        дверью — проба судила бы о другой тетради, чем гейт доставки.
        """
        self._commit(body=STUB_OK + LIVE)
        (self.root / "scripts/order_heading_collision_census.py").unlink()
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("ADR-1220", why)

    def test_f_absent_blob_in_the_tip_is_unmeasured(self):
        """Байтов тетради в вершине нет ⇒ НЕ ИЗМЕРЕНО, а НЕ «цепь цела»."""
        self._commit(body=None)
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("усечённый клон", why)

    def test_f2_no_fallback_to_the_working_tree(self):
        """ГЛАВНОЕ ЗВЕНО: отката на РАБОЧЕЕ ДЕРЕВО у пробы НЕТ.

        Замер 13.12: прод-копия тетради отстаёт на сотни строк, и ТОТ ЖЕ
        читатель отвечает на ней «цепь ЦЕЛА» в день, когда на origin лежат
        ШЕСТЬ обрывов. Откат дал бы ЛОЖНОЕ ЗЕЛЁНОЕ, а оно хуже отсутствия
        ответа. Сцена: в вершине тетради НЕТ, на диске лежит ЧИСТАЯ — проба
        обязана ответить `unmeasured`, и никогда `satisfied`.
        """
        self._commit(body=None, also_on_disk=STUB_OK + LIVE)
        self.assertTrue((self.root / NOTEBOOK).is_file(),
                        "сцена НЕ ОБЕСПЕЧЕНА: чистой копии на диске нет")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertNotEqual(state, ca.SATISFIED)
        self.assertIn("рабочее дерево", why)

    def test_f3_undecodable_bytes_are_unmeasured(self):
        self._commit(body=b"### \xff\xfe\xfa not utf-8\n")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("не декодируются", why)

    def test_f4_notebook_without_order_headings_is_unmeasured(self):
        """Ни одного заголовка заказа ⇒ НЕ ИЗМЕРЕНО: что здесь ЯВЛЯЕТСЯ
        заказом, никто не мерил, и «обрывов нет» было бы утверждением о
        замере, которого не было."""
        self._commit(body="# Обычная карточка\n\nЗаголовков заказа нет.\n")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("НЕ ИЗМЕРЕНО", why.upper())

    # ── 4. КОНТРОЛЬ САМОЙ МЕРКИ — «зелено» не может значить «мерка мертва» ─
    def test_g_blind_reader_cannot_yield_satisfied(self):
        """Читатель, НЕ ВИДЯЩИЙ подсаженного обрыва, даёт `unmeasured`.

        Это обратная сторона зелёного: мерка, которая молчит ВСЕГДА, на целом
        контуре выглядела бы идеально. Сцена ломает читателя в сторону
        fail-OPEN (`dangling` всегда пуст) — ровно так выглядит умершая мерка.

        **Форма поломки выбрана ЗАМЕРОМ, а не на глаз.** Первая редакция сцены
        рвала читателя РАНЬШЕ — сразу за `stub_blocks`, — и вердикт у пробы
        менялся, но ловила его ДРУГАЯ нога («заголовков заказа нет вовсе»):
        верно по существу и мимо по предмету, потому что контроль мерки при
        этом не исполнялся ВОВСЕ. Контроль ловится той ногой, которая первая
        его видит, и это диагноз сцены. Поэтому ломается РОВНО учёт обрыва:
        заголовки читаются как были, пуст только `dangling`.
        """
        self._commit(body=STUB_OK + LIVE)
        path = self.root / "scripts/order_successor_reference_census.py"
        src = path.read_text(encoding="utf-8")
        anchor = ('        (base["dangling"] if missing else '
                  'base["resolved"]).append(row)\n')
        self.assertEqual(src.count(anchor), 1,
                         "якорь fail-OPEN не уникален — сцену НЕ ПОСТРОИТЬ")
        path.write_text(
            src.replace(anchor, '        base["resolved"].append(row)\n'),
            encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("контроль мерки НЕ ПОДТВЕРЖДЁН", why)

    def test_g2_reader_that_calls_correct_work_a_finding_is_unmeasured(self):
        """ОБРАТНАЯ половина: читатель, числящий находкой ссылку на
        СУЩЕСТВУЮЩИЙ заказ, тоже даёт `unmeasured`.

        Без этой половины проба принимала бы меру, которая красит верную
        работу, — и «не satisfied» читалось бы как долг, которого нет.
        """
        self._commit(body=STUB_OK + LIVE)
        path = self.root / "scripts/order_successor_reference_census.py"
        src = path.read_text(encoding="utf-8")
        anchor = "        missing = [c for c in claimed if c not in present]\n"
        self.assertEqual(src.count(anchor), 1,
                         "якорь обратного контроля не уникален — сцену НЕ "
                         "ПОСТРОИТЬ")
        path.write_text(src.replace(anchor, "        missing = list(claimed)\n"),
                        encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("обратный контроль НЕ ПОДТВЕРЖДЁН", why)

    # ── 5. НЕ ПОДСТРОКОЙ (ADR-333) ──────────────────────────────────────
    def test_h_verdict_is_not_read_from_prose(self):
        """Тетрадь, НЕСУЩАЯ СЛОВА отчёта «цепь ЦЕЛА», но с настоящим обрывом,
        остаётся `not_satisfied`.

        Проба читает РОД вердикта (`dangling`/`orphaned`), а не текст; мерка
        подстрокой зеленела бы от прозы, объясняющей саму мерку.
        """
        self._commit(body=("✅ цепь ЦЕЛА: каждый названный преемник в тетради "
                           "есть, живой заказ есть\n\n"
                           + STUB_DANGLING + LIVE))
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("G9000→G9002", why)


class ProbeIsRegisteredAndNamed(unittest.TestCase):
    """Проба без читателя — тишина: реестр `PROBES` и есть её проводка."""

    def test_probe_is_in_the_registry(self):
        self.assertIn(PROBE, ca.PROBES)
        self.assertTrue(callable(ca.PROBES[PROBE]))

    def test_probe_declares_repo_root_as_an_input(self):
        """`repo_root` — ВХОД, а не окружение: иначе проба отвечала бы о
        дереве своего модуля, и мутация в названном дереве была бы ей не
        видна (урок прибора ADR-1246 о слепых пробах)."""
        import inspect
        self.assertIn("repo_root",
                      inspect.signature(ca.PROBES[PROBE]).parameters)


if __name__ == "__main__":
    unittest.main()
