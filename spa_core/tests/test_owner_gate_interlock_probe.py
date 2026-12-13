"""Батарея пробы `owner_gate_interlock_is_one_implementation`.

Предмет — ИНТЕРЛОК внешнего owner-gate сайта, который до этой правки жил ДВУМЯ
ДОСЛОВНЫМИ КОПИЯМИ: `push_to_github.py::main` и `push_to_github_batch.py::main`
каждая сама собирала путь к `scripts/check_owner_gate.py`, сама звала его
подпроцессом и сама отказывала кодом 3. Соседние ворота публикации стояли там же
двумя копиями и были сведены в ОДИН читатель решением ADR-871 — ровно потому,
что две копии однажды разводят: 26.08 вторая дверь пропустила то, что первая
отклоняла, и через неё уехал второй `ADR-145`. Предмет у обеих дверей ОБЩИЙ —
№2 границы владельца (ADR-285): публичные числа доходности, нейминг тиров, legal.

Каждая проверка здесь — положительный контроль НАСТОЯЩЕЙ поломки, а не
украшение (`.claude/rules/deployment.md` § «Проверка сторожа сторожей»), и
порванное звено НАЗВАНО в каждой:

* у второго CLI СВОЯ дословная копия ветки — то самое состояние, что было до
  сведения, и правка единственной реализации до него НЕ ДОХОДИТ;
* якорь мутации размножен ⇒ «НЕ ПРИМЕНЕНА» — ТРЕТИЙ исход, а не «не различает»;
* население дверей пусто ⇒ `unmeasured`, а не тихое «совпало»;
* байты `origin/main` (где единственного читателя нет вовсе) ⇒ `not_satisfied`:
  проба КРАСНА до правки и ЗЕЛЕНА после, то есть различает предмет.

Проба мерит ИСХОД настоящих запусков дверей, а не их текст: подстрокой она не
проходит по построению (ADR-333). Литеральной даты в файле нет — сцены строятся
из байтов дерева, календарь в вердикт не входит ни одним сравнением.
"""

from __future__ import annotations

import hashlib
import importlib.util as ilu
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import spa_core.monitoring.card_acceptance as ca  # noqa: E402

NAME = "owner_gate_interlock_is_one_implementation"
CANON = "push_to_github.py"
BATCH = "push_to_github_batch.py"
DOORS = (CANON, BATCH)


def _probe(**kw):
    return ca.PROBES[NAME](None, **kw)


def _load(path: Path, name: str):
    spec = ilu.spec_from_file_location(name, path)
    mod = ilu.module_from_spec(spec)
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop(spec.name, None)
    return mod


class ProbeIsRegisteredAndWired(unittest.TestCase):
    def test_the_probe_is_in_the_registry(self):
        self.assertIn(NAME, ca.PROBES,
                      "пробы нет в реестре PROBES — объявить её карточке нечем, "
                      "и очередь откажет в `probe`")

    def test_the_subject_of_the_probe_still_exists(self):
        for d in DOORS:
            self.assertTrue((REPO / d).is_file(), f"двери доставки {d} нет в дереве")
        self.assertTrue((REPO / "scripts" / "check_owner_gate.py").is_file(),
                        "внешнего сторожа нет в дереве — база сцены не поднимется")

    def test_the_breakage_form_comes_from_the_instrument_not_a_local_copy(self):
        """Форма поломки — ЕДИНСТВЕННОЙ дверью `MUTATIONS` прибора ADR-1246.

        Своя копия разошлась бы с прибором, и контроль репетировал бы НЕ ту
        аварию, которую наводит прибор, схлопывающий вилку покрытия.
        """
        mod = _load(REPO / "scripts" / "delivery_door_mutation_probe.py",
                    "_ddmp_interlock_battery")
        row = mod.MUTATIONS.get("owner_gate_verdict")
        self.assertIsNotNone(row, "в таблице мутаций прибора нет строки "
                                  "`owner_gate_verdict` — вилку покрытия нового "
                                  "читателя нечем схлопнуть")
        rel, anchor, replacement = row
        self.assertEqual(CANON, rel.replace(chr(92), "/"),
                         "прибор мутирует не каноническую дверь")
        src = (REPO / CANON).read_text(encoding="utf-8")
        self.assertEqual(1, src.count(anchor),
                         "якорь мутации не уникален в файле — «НЕ ПРИМЕНЕНА» "
                         "читалось бы как «не различает» (урок #1385)")
        self.assertNotEqual(anchor, replacement, "мутация ничего не меняет")


class TheInterlockHasExactlyOneImplementation(unittest.TestCase):
    """Структурная половина — ПОСЛЕ исходной, и отвечает она только `is`."""

    def test_the_second_cli_imports_the_reader_and_identity_answers_is(self):
        batch = _load(REPO / BATCH, "_batch_interlock_battery")
        canon = getattr(batch, "_root_push", None)
        self.assertIsNotNone(canon, "второй CLI не называет канонический модуль")
        for attr in ("owner_gate_verdict", "OWNER_GATE_REFUSED",
                     "OWNER_GATE_UNMEASURED", "OWNER_GATE_UNMEASURED_EXIT"):
            self.assertIs(getattr(batch, attr), getattr(canon, attr),
                          f"{attr} у второго CLI — СВОЙ объект: сверка ИМЁН "
                          f"пережила бы мутанта со своей `def`")

    def test_the_second_cli_has_no_call_of_the_guard_measured_by_ast(self):
        import ast
        tree = ast.parse((REPO / BATCH).read_text(encoding="utf-8"))
        hits = [n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
                and "check_owner_gate" in n.value]
        self.assertEqual([], hits,
                         "второй CLI называет сторожа своей строковой константой — "
                         "значит собирает путь и зовёт его сам")

    def test_the_refusal_code_of_the_gate_stays_a_single_literal(self):
        """Отказ owner-gate остаётся ОДНИМ литералом `sys.exit(3)` у каждой двери.

        Это не косметика: контроль `door_ignores_the_gate_verdict` соседней пробы
        воспроизводит «дверь не смотрит на вердикт» мутацией ровно этой строки и
        требует её УНИКАЛЬНОСТИ («не применено» не есть «дверь молчит»).
        """
        for d in DOORS:
            self.assertEqual(1, (REPO / d).read_text(encoding="utf-8")
                             .count("sys.exit(3)"), f"у {d} отказ owner-gate не "
                             f"один литерал — контроль соседней пробы перестал бы "
                             f"применяться")

    def test_the_third_outcome_has_its_own_code(self):
        canon = _load(REPO / CANON, "_canon_interlock_battery")
        self.assertEqual(3, canon.PUBLICATION_GATE_EXIT)
        self.assertNotIn(canon.OWNER_GATE_UNMEASURED_EXIT, (0, 1, 2, 3),
                         "«сторож НЕ ОТВЕТИЛ» делит код с «сторож ОТКАЗАЛ» — ровно "
                         "дефект ADR-869/871: отказ называл бы причиной ту, которой "
                         "дверь не говорила")


class TheReaderDistinguishesFourOutcomes(unittest.TestCase):
    """Прямые пробы ЧИТАТЕЛЯ: четыре исхода и ни одной склейки (инв. #17).

    Словарь кодов берётся у САМОГО сторожа («Exit: 0 clean · 2 owner-gated
    violation(s) · 1 tool/IO error»), поэтому сцена подменяет сторожа заглушкой с
    НАЗВАННЫМ кодом: вопрос здесь — что делает ЧИТАТЕЛЬ с каждым ответом, а не
    что отвечает сам сторож (это мерят пробы выше, настоящими запусками дверей).

    Контекст передаётся ВХОДОМ (`autonomous`, `verified`), а не через окружение
    процесса: сцена, судящая о своём окружении, мерила бы себя
    (`.claude/rules/deployment.md`, приём №1 «время — вход, а не окружение»).
    """

    @classmethod
    def setUpClass(cls):
        cls.canon = _load(REPO / CANON, "_canon_reader_battery")

    def _tree(self, rc: int | None):
        """Дерево-сцена с заглушкой сторожа, отвечающей НАЗВАННЫМ кодом.

        ``rc is None`` — сторожа в дереве НЕТ вовсе.
        """
        import tempfile
        tmp = tempfile.mkdtemp(prefix="ogate_reader_")
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        runner = Path(tmp) / "push_to_github.py"
        runner.write_text("# сцена: только адрес дерева\n", encoding="utf-8")
        if rc is not None:
            (Path(tmp) / "scripts").mkdir()
            (Path(tmp) / "scripts" / "check_owner_gate.py").write_text(
                f"import sys\nsys.exit({rc})\n", encoding="utf-8")
        return str(runner)

    def _ask(self, rc, **kw):
        kw.setdefault("autonomous", True)
        kw.setdefault("verified", False)
        return self.canon.owner_gate_verdict(
            ["landing/src/pages/x.astro"], "msg", runner_file=self._tree(rc), **kw)

    def test_an_attended_context_never_asks_the_guard(self):
        """Интерлок охраняет АВТО-ШИП. Спроси он руку владельца — каждая
        интерактивная правка сайта требовала бы карточки на себя же."""
        out = self._ask(2, autonomous=False)
        self.assertEqual(self.canon.OWNER_GATE_CLEAN, out["kind"])
        self.assertIsNone(out["rc"], "сторожа звали в НЕ автономном контексте")

    def test_the_safe_site_push_mark_lifts_the_second_refusal(self):
        out = self._ask(2, verified=True)
        self.assertEqual(self.canon.OWNER_GATE_CLEAN, out["kind"])
        self.assertIsNone(out["rc"], "сторожа звали повторно после safe_site_push")

    def test_a_set_without_site_files_is_not_asked_at_all(self):
        out = self.canon.owner_gate_verdict(
            ["docs/STATE.md"], "msg", runner_file=self._tree(2),
            autonomous=True, verified=False)
        self.assertEqual(self.canon.OWNER_GATE_CLEAN, out["kind"])
        self.assertIsNone(out["rc"])
        self.assertEqual([], out["files"])

    def test_the_guards_clean_code_lets_a_safe_edit_through(self):
        self.assertEqual(self.canon.OWNER_GATE_CLEAN, self._ask(0)["kind"])

    def test_the_guards_gated_code_is_a_refusal(self):
        out = self._ask(2)
        self.assertEqual(self.canon.OWNER_GATE_REFUSED, out["kind"])
        self.assertIn("GATED", out["detail"])

    def test_the_guards_tool_error_is_not_measured_not_a_refusal(self):
        """Дословно дефект ADR-869/871: 16.09 usage error был принят за GATED, и
        владельцу открыли карточку с просьбой одобрить НОЛЬ файлов."""
        out = self._ask(1)
        self.assertEqual(self.canon.OWNER_GATE_UNMEASURED, out["kind"])
        self.assertIn("usage error", out["detail"])

    def test_a_code_outside_the_guards_dictionary_is_not_measured(self):
        out = self._ask(7)
        self.assertEqual(self.canon.OWNER_GATE_UNMEASURED, out["kind"])
        self.assertIn("словаре", out["detail"])

    def test_an_absent_guard_is_a_refusal_with_a_measured_cause(self):
        """Прежние копии давали тут верный исход СЛУЧАЙНО: отсутствующий файл
        скрипта `python3` отвергает СВОИМ кодом 2, который у сторожа означает
        GATED, — «инструмента нет» приходило под видом вердикта."""
        out = self._ask(None)
        self.assertEqual(self.canon.OWNER_GATE_REFUSED, out["kind"])
        self.assertIn("НЕТ в дереве", out["detail"])
        self.assertIsNone(out["rc"], "rc есть, хотя сторожа не звали вовсе")

    def test_the_guard_comes_from_the_runner_tree_not_the_module_tree(self):
        """ADR-796: кандидат РОВНО ОДИН — дерево ЗАПУЩЕННОЙ двери."""
        out = self._ask(2)
        self.assertTrue(out["gate"].startswith(str(Path(out["gate"]).parents[1])))
        self.assertNotIn(str(REPO / "scripts"), out["gate"],
                         "читатель взял сторожа из своего дерева, а не из дерева "
                         "запущенной двери")


class ProbeIsGreenOnTheWholeContour(unittest.TestCase):
    def test_green_on_the_live_tree(self):
        status, why = _probe()
        self.assertEqual(ca.SATISFIED, status, why)

    def test_the_probe_does_not_touch_the_measured_tree(self):
        """Проба мутирует СЦЕНУ, а не дерево: байты дверей обязаны уцелеть."""
        before = {d: hashlib.md5((REPO / d).read_bytes()).hexdigest() for d in DOORS}
        _probe()
        for d in DOORS:
            self.assertEqual(before[d],
                             hashlib.md5((REPO / d).read_bytes()).hexdigest(),
                             f"проба изменила байты {d} в ИЗМЕРЯЕМОМ дереве")


class ProbeRedOnEachBrokenLeg(unittest.TestCase):
    def test_a_second_cli_with_its_own_copy_is_caught(self):
        """ТО САМОЕ состояние до правки: у второго CLI своя дословная копия
        ветки, и мутация единственной реализации до него не доходит."""
        status, why = _probe(batch_keeps_its_own_copy=True)
        self.assertEqual(ca.NOT_SATISFIED, status, why)
        self.assertIn(BATCH, why)
        self.assertIn("НЕ ДОШЛА", why)

    def test_a_third_outcome_aware_own_copy_is_caught_by_the_mutation_leg(self):
        """Своя копия, ПРОХОДЯЩАЯ ногу 5, обязана попасться ноге 2.

        Без этой сцены у ноги 2 — сердца пробы — не было бы РАЗЛИЧАЮЩЕГО
        населения вовсе: ДОСЛОВНАЯ копия конфлатит `rc=1` в код отказа и ловится
        ногой 5 РАНЬШЕ, поэтому мутация «нога 2 ничего не ломает» ВЫЖИВАЛА
        (замер 13.12). Мутация без различающей сцены выживает — урок #1202.
        """
        status, why = _probe(batch_copy_knows_the_third_outcome=True)
        self.assertEqual(ca.NOT_SATISFIED, status, why)
        self.assertIn(BATCH, why)
        self.assertIn("НЕ ДОШЛА", why,
                      "копию поймала НЕ нога 2 — значит её разрешающая сила так и "
                      "не измерена")

    def test_a_tree_without_the_single_reader_is_red(self):
        """Проба КРАСНА там, где единственного читателя нет ВОВСЕ.

        Без этого «зелена после правки» не отличалось бы от «зелена всегда»:
        проба, не видевшая настоящей поломки, — украшение. Сцена строится из
        СЕГОДНЯШНИХ байтов (у канона отнято имя читателя), а не из вершины
        истории: контроль на вершину зеленел бы только до доставки, а потом
        молча уходил бы в `skipTest`, и «не измерено» стало бы неотличимо от
        «прошло» (урок #465).
        """
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory(prefix="ogate_one_noreader_") as tmp:
            old = Path(tmp) / "tree"
            old.mkdir()
            shutil.copytree(REPO / "scripts", old / "scripts")
            for d in DOORS:
                shutil.copy2(REPO / d, old / d)
            src = (old / CANON).read_text(encoding="utf-8")
            self.assertIn("owner_gate_verdict", src,
                          "предпосылка НЕ ОБЕСПЕЧЕНА: в каноне нет имени читателя, "
                          "и отнимать нечего")
            (old / CANON).write_text(
                src.replace("owner_gate_verdict", "reader_taken_away"),
                encoding="utf-8")
            status, why = _probe(repo_root=str(old))
            self.assertEqual(ca.NOT_SATISFIED, status, why)
            self.assertIn("не ОПРЕДЕЛЯЕТ", why)
            self.assertIn("AST", why,
                          "мерка присутствия читателя обязана быть AST: имя есть "
                          "ПРЕФИКС своего переименования, и подстрока объявила бы "
                          "его живым (замер 13.12)")


    def test_the_third_outcome_sharing_the_refusal_code_is_caught(self):
        """Нога 5, ждущая у третьего исхода код ОТКАЗА, обязана покраснеть.

        Это ровно та склейка, против которой нога написана: «сторож ОТКАЗАЛ» и
        «сторож НЕ СМОГ ИЗМЕРИТЬ» делили код 3, и отказ называл причиной ту,
        которой дверь не говорила (дефект ADR-869/871). Без контроля нога
        сверялась бы со своей же зелёной строкой.
        """
        status, why = _probe(unmeasured_leg_expects_the_refusal_code=True)
        self.assertEqual(ca.NOT_SATISFIED, status, why)
        self.assertIn("делят один код", why)


class ThirdOutcomeIsDistinguishable(unittest.TestCase):
    def test_a_duplicated_anchor_is_unmeasured_not_a_finding(self):
        status, why = _probe(canonical_mutation_not_applied=True)
        self.assertEqual(ca.UNMEASURED, status, why)
        self.assertIn("не применена", why)

    def test_empty_door_population_is_unmeasured(self):
        status, why = _probe(doors=())
        self.assertEqual(ca.UNMEASURED, status, why)

    def test_a_door_absent_from_disk_is_unmeasured(self):
        status, why = _probe(doors=(CANON, "push_to_github_nonexistent.py"))
        self.assertEqual(ca.UNMEASURED, status, why)

    def test_a_population_without_the_pair_is_unmeasured(self):
        status, why = _probe(doors=(CANON,))
        self.assertEqual(ca.UNMEASURED, status, why)
        self.assertIn("тождество реализации", why)


if __name__ == "__main__":
    unittest.main()
