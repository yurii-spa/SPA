"""Батарея пробы `delivery_door_refuses_an_autonomous_gated_site_push` (ADR-1258).

Предмет пробы — ВНЕШНИЙ owner-gate сайта (`scripts/check_owner_gate.py`),
единственный ИЗМЕРЕННЫЙ предмет вилки ADR-1251 на оси КОДА ОТКАЗА: замер цикла
#1425 нашёл, что сломай этот сторож в fail-OPEN — и ни одна из 19 проб приёмки,
читающих дерево, вердикта не сменит. Предмет №2 границы владельца (ADR-285) —
публичные числа доходности, нейминг тиров, legal — уезжал бы в live сам.

Каждая проверка здесь — положительный контроль НАСТОЯЩЕЙ поломки, а не
украшение (`.claude/rules/deployment.md` § «Проверка сторожа сторожей»), и
порванное звено НАЗВАНО в каждой:

* сторож сломан РОВНО мутацией прибора ADR-1246 (`if report["ok"]:` → `if True:`)
  — та самая авария, которую прибор наводит, и байты ОБЕИХ дверей при этом не
  меняются ни на один, то есть проба не может пройти подстрокой (ADR-333);
* дверь, отказывающая ЛЮБОЙ правке сайта, не охраняет ничего;
* метка `safe_site_push.py` обязана снимать второй отказ, иначе заперта
  единственная законная дорога сайта в live;
* сторожа нет в дереве ⇒ дверь обязана ОТКАЗАТЬ (fail-CLOSED), и «чистая»
  обманка в каталоге ВЫЗОВА ей не закон (ADR-796);
* сторож своего дерева промолчал ⇒ дверь обязана НЕ отказать, иначе она читает
  каталог вызова.

Литеральной даты в файле нет: сцены пробы строятся из байтов дерева и своей
ссылки `origin/main`, календарь в вердикт не входит ни одним сравнением.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import spa_core.monitoring.card_acceptance as ca  # noqa: E402

NAME = "delivery_door_refuses_an_autonomous_gated_site_push"
DOORS = ("push_to_github.py", "push_to_github_batch.py")


def _probe(**kw):
    return ca.PROBES[NAME](None, **kw)


class ProbeIsRegisteredAndWired(unittest.TestCase):
    def test_the_probe_is_in_the_registry(self):
        self.assertIn(NAME, ca.PROBES,
                      "пробы нет в реестре PROBES — объявить её карточке нечем, "
                      "и очередь откажет в `probe`")

    def test_the_subject_of_the_probe_still_exists(self):
        """Переименуй сторожа или дверь выше по течению — и проба тихо начала бы
        отвечать «НЕ ИЗМЕРЕНО» вместо замера. Контракт сверяется отдельно."""
        self.assertTrue((REPO / "scripts" / "check_owner_gate.py").is_file(),
                        "внешнего сторожа нет в дереве — предмет пробы исчез")
        for d in DOORS:
            self.assertTrue((REPO / d).is_file(), f"двери доставки {d} нет в дереве")

    def test_the_breakage_form_comes_from_the_instrument_not_a_local_copy(self):
        """Форма поломки — ЕДИНСТВЕННОЙ дверью `MUTATIONS` прибора ADR-1246.
        Своя копия разошлась бы с прибором, и контроль репетировал бы НЕ ту
        аварию, которую прибор наводит."""
        import importlib.util as ilu
        tool = REPO / "scripts" / "delivery_door_mutation_probe.py"
        spec = ilu.spec_from_file_location("_ddmp_battery", tool)
        mod = ilu.module_from_spec(spec)
        sys.modules[spec.name] = mod
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.modules.pop(spec.name, None)
        row = mod.MUTATIONS.get("check_owner_gate.py")
        self.assertIsNotNone(row, "в таблице мутаций прибора нет строки "
                                  "`check_owner_gate.py` — контроль пробы остался "
                                  "бы без формы поломки")
        self.assertEqual(row[0].replace("\\", "/"), "scripts/check_owner_gate.py")
        src = (REPO / row[0]).read_text(encoding="utf-8")
        self.assertEqual(src.count(row[1]), 1,
                         "якорь мутации не уникален в файле сторожа: «не применена» "
                         "не есть «сломан» (урок #1385)")


class ProbeIsGreenOnTheWholeContour(unittest.TestCase):
    def test_green_on_the_live_tree(self):
        state, why = _probe()
        self.assertEqual(state, ca.SATISFIED, f"проба красна на целом контуре: {why}")
        for word in ("owner-gate", "ADR-796", "GATED"):
            self.assertIn(word, why, f"вердикт не называет `{word}` — читатель не "
                                     f"узнает, что именно измерено")

    def test_the_probe_does_not_touch_the_measured_tree(self):
        """Прибор только ЧИТАЕТ: сцены одноразовые, дерево не правится ни одним
        байтом. Иначе проба приёмки сама была бы тем, против чего написано
        правило о мутационном окне."""
        def snapshot():
            cp = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"],
                                capture_output=True, text=True)
            return cp.returncode, cp.stdout
        before = snapshot()
        if before[0] != 0:
            self.skipTest("дерево не git-репозиторий — «тронула ли проба дерево» "
                          "этой дверью НЕ ИЗМЕРЕНО")
        _probe()
        self.assertEqual(snapshot(), before,
                         "проба изменила измеряемое дерево — одноразовой сцены "
                         "недостаточно, и прогон стал бы писателем")


class ProbeRedOnEachBrokenLeg(unittest.TestCase):
    """Пять ног, пять порванных звеньев. Проба, никогда не видевшая настоящей
    поломки, — украшение."""

    def test_leg1_gate_broken_in_fail_open(self):
        state, why = _probe(gate_neutered=True)
        self.assertEqual(state, ca.NOT_SATISFIED,
                         f"сторож сломан в fail-OPEN, а проба этого не заметила: {why}")
        self.assertIn("fail-OPEN", why)

    def test_leg1_verdict_cannot_come_from_the_doors_text(self):
        """НЕ ПРОХОДИТ ПОДСТРОКОЙ (ADR-333), и это ЗАМЕР, а не рассуждение:
        контроль ноги 1 ломает ТОЛЬКО сторожа, байты обеих дверей при этом
        остаются теми же — а вердикт пробы меняется. Значит он выведен из
        ИСХОДА, а не из текста пушера."""
        def digest():
            h = hashlib.sha256()
            for d in DOORS:
                h.update((REPO / d).read_bytes())
            return h.hexdigest()
        before = digest()
        green, _ = _probe()
        red, _ = _probe(gate_neutered=True)
        self.assertEqual(digest(), before,
                         "байты дверей изменились между сценами — тогда смена "
                         "вердикта не доказывает, что он про ИСХОД")
        self.assertNotEqual(green, red,
                            "вердикт не изменился от поломки СТОРОЖА при тех же "
                            "байтах дверей — проба мерит текст, а не исход")

    def test_leg1_a_door_that_ignores_the_gate_verdict_is_caught(self):
        """Нога 1 обязана смотреть на КОД ДВЕРИ, а не только на вердикт сторожа.

        Первый мутационный прогон #1427 показал, что без этой сцены мутация
        «не смотреть на код двери» ПЕРЕЖИВАЕТ весь набор: контроль
        `gate_neutered` обрывается раньше, на исходе САМОГО сторожа, и до
        проверки кода двери не доходит вовсе. Здесь сторож честно отвечает
        GATED, а у КОПИИ двери в сцене снят её `sys.exit(3)`.
        """
        state, why = _probe(door_ignores_the_gate_verdict=True)
        self.assertEqual(state, ca.NOT_SATISFIED,
                         f"дверь пропустила gated-правку при GATED-вердикте сторожа, "
                         f"а проба этого не заметила: {why}")
        self.assertIn("пропустил кодом", why)
        for d in DOORS:
            self.assertIn(d, why, f"в находке не названа дверь {d} — пробу мерят "
                                  f"ОБЕ, и молчание об одной читалось бы как её "
                                  f"исправность")

    def test_leg2_a_door_that_refuses_everything_guards_nothing(self):
        state, why = _probe(safe_scene_carries_solicitation=True)
        self.assertEqual(state, ca.NOT_SATISFIED,
                         f"нога «безопасная правка уезжает» снята: {why}")
        self.assertIn("БЕЗОПАСНУЮ", why)

    def test_leg3_the_verified_mark_must_lift_the_second_refusal(self):
        state, why = _probe(verified_leg_drops_the_mark=True)
        self.assertEqual(state, ca.NOT_SATISFIED,
                         f"нога про метку safe_site_push.py снята: {why}")
        self.assertIn("SPA_SITE_PUSH_VERIFIED", why)

    def test_leg4_absence_of_the_gate_must_stay_fail_closed(self):
        state, why = _probe(absent_leg_neuters_instead_of_removing=True)
        self.assertEqual(state, ca.NOT_SATISFIED,
                         f"нога fail-CLOSED при отсутствующем стороже снята: {why}")
        self.assertIn("fail-OPEN", why)
        self.assertIn("сломан", why,
                      "сообщение обязано НАЗВАТЬ состояние дерева: контроль ломает "
                      "сторожа, а не удаляет его, и «его НЕТ» послало бы читателя "
                      "искать отсутствующий файл")

    def test_leg5_the_gate_comes_from_the_doors_tree_not_the_call_directory(self):
        state, why = _probe(cwd_decoy_flipped=True)
        self.assertEqual(state, ca.NOT_SATISFIED,
                         f"нога ADR-796 (сторож из дерева двери) снята: {why}")
        self.assertIn("ADR-796", why)


class ThirdOutcomeIsDistinguishable(unittest.TestCase):
    """Инв. #17: «не измерено» никогда не выдаётся за «чисто»."""

    def test_empty_door_population_is_unmeasured(self):
        state, why = _probe(doors=())
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("НЕ ИЗМЕРЕНО", why)

    def test_a_door_absent_from_disk_is_unmeasured(self):
        state, why = _probe(doors=("door_that_is_not_here.py",))
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("door_that_is_not_here.py", why)

    def test_a_tree_without_the_doors_is_unmeasured_not_clean(self):
        """`repo_root` — ВХОД, и дерево без дверей даёт третий исход, а не
        молчаливый возврат к своему (урок ADR-933)."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="probe_ogate_empty_") as empty:
            state, why = _probe(repo_root=empty)
            self.assertEqual(state, ca.UNMEASURED, why)
            self.assertIn("НЕ ИЗМЕРЕНО", why)


if __name__ == "__main__":
    unittest.main()
