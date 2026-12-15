"""ADR-1277: сводка шага 0a печатает РОД находки, а не их СУММУ.

Тело отчёта шага 0a (`scripts/check_undelivered_work.py`) различает ЧЕТЫРЕ рода
находки и печатает их РАЗНЫМИ разделами, потому что предписанное действие у них
ПРОТИВОПОЛОЖНОЕ: «осиротело»/«не доставлено» велят ПОДНЯТЬ руками, «только чужие
деревья»/«стухшая копия» поднимать ЗАПРЕЩАЮТ (у первого работа объявившего
доставлена и чья это байты НЕ ИЗМЕРЕНО, у второго подъём целым файлом СТЁР БЫ с
базы строки — ADR-1218).

Сводка над телом (`scripts/lib/undelivered_prefix.py`, она же ПРЕФИКС ПРОМПТА, то
есть единственное, что сессия читает до первой строки работы) печатала ОДНО число —
сумму четырёх родов — и один приказ «Поднять ЕЁ до выбора своей задачи». **Ошибка
от этого шла в ОБЕ стороны, и обе ИЗМЕРЕНЫ на живом отчёте:**

* 14.12 (#1448): тело — подъём **9**, чужой дрейф 7; шапка «16 путей … Поднять ЕЁ».
  Шесть циклов подряд (#1442…#1447) вывели из неё правило «шапка врёт счётчиком,
  поднимать нечего» — верное ДЛЯ ИХ дней — и на этот день оно дало бы ЛОЖНЫЙ НОЛЬ:
  девять строк были работой #1447, пролежавшей три часа;
* 15.12 (#1449): тело — подъём **0**, чужой дрейф **34**; шапка «34 путь(ей) …
  Поднять ЕЁ». ЛОЖНЫЙ ПРИКАЗ поднять то, чего поднимать нечего.

Инвариант #17 со стороны ЧИТАТЕЛЯ: исходы различимы у прибора и склеены в сводке.

**Каждый тест — положительный контроль, и половин у класса ДВЕ.** Сцена «только
чужой дрейф» обязана молчать о подъёме (иначе вернётся замер 15.12), а сцена
«только подъём» обязана его звать (иначе починка — глушение находки, инв. #16).
Сцены отличаются РОВНО полями рода; путь, сессия, состояние и отметка у них
побайтово одни и те же.
"""
from __future__ import annotations

import ast
import importlib.util
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_LIB = _REPO / "scripts" / "lib" / "undelivered_prefix.py"
_GUARD = _REPO / "scripts" / "check_undelivered_work.py"

#: Стем приказа читателю. Карточка-заказчик назвала критерий этим словом:
#: «прогон на сцене „только чужой дрейф“ не зовёт слово „поднять“ ни разу».
RAISE_STEM = "однять"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)      # type: ignore[arg-type]
    spec.loader.exec_module(mod)                     # type: ignore[union-attr]
    return mod


up = _load("_t1277_prefix", _LIB)

#: Поля сверх рода даны ВСЕ, какие читает печать тела: их нехватка уронила бы тест
#: на ВЕРНОМ коде, то есть была бы дефектом СЦЕНЫ, а не находкой.
_ROW = {"path": "docs/сцена.md", "session": "cycle-сцена", "state": "differs",
        "ts": "2026-12-15T00:00:00Z", "summary": "сцена рода",
        "session_state": "процесс сессии завершён", "detail": "сцена",
        "direction_detail": [], "also_declared_by": [], "declared_as": "docs/сцена.md"}

ORPHAN = dict(_ROW, foreign_only=False, within_grace=True, direction="mixed")
EXPIRED = dict(_ROW, path="docs/просрочено.md", foreign_only=False,
               within_grace=False, direction="mixed")
FOREIGN = dict(_ROW, path="docs/чужое.md", foreign_only=True,
               within_grace=True, direction="mixed")
BEHIND = dict(_ROW, path="docs/отстало.md", foreign_only=False,
              within_grace=False, direction=up.DIR_BEHIND)


def _doc(rows):
    # `pair_accounting` объявлен ЗДЕСЬ намеренно, и это НЕ ослабление (инв. #16).
    # Дверь `undelivered_prefix.pair_accounting_part` на ОТСУТСТВУЮЩИЙ раздел отвечает
    # «пары НЕ СОЧТЕНЫ» — fail-CLOSED и ВЕРНО: молчание читалось бы как «ни одна пара
    # не потеряна». Значит отчёт БЕЗ раздела описывает не «чисто», а «версия шага 0a в
    # дереве не та, которую ждёт классификатор», и сцена без него мерила бы СВОЙ
    # возраст, а не предмет (дословно замер #1449 про `memory_claims`). Сторож самого
    # класса «раздела нет ⇒ НЕ ИЗМЕРЕНО» снятию НЕ подлежит и живёт ОТДЕЛЬНО —
    # `test_step_0a_pair_accounting.py::ReachesThePrompt`.
    from spa_core.tests import _step_0a_sandbox
    return {"findings": list(rows), "orphan_registrations": [], "unmeasured": [],
            "sibling_clones": [], "memory_claims": {"outcome": "ok"},
            "pair_accounting": dict(_step_0a_sandbox.CLEAN_PAIR_ACCOUNTING)}


def _calls_to_raise(text: str) -> bool:
    return RAISE_STEM in text.lower()


class GenusDoorIsOneAndDistinct(unittest.TestCase):
    """Род существует как ДВЕРЬ, и четыре его значения РАЗЛИЧИМЫ."""

    def test_four_genera_are_distinct_values(self):
        kinds = [up.GENUS_ORPHAN, up.GENUS_EXPIRED, up.GENUS_FOREIGN, up.GENUS_BEHIND]
        self.assertEqual(len(set(kinds)), 4,
                         f"рода схлопнуты в соседний (инв. #17): {kinds}")

    def test_raise_genera_name_exactly_the_two_that_the_body_tells_to_raise(self):
        self.assertEqual(tuple(up.RAISE_GENERA), (up.GENUS_ORPHAN, up.GENUS_EXPIRED),
                         "перечень родов подъёма разошёлся с телом отчёта: приказ "
                         "«поднять» достался бы роду, которому подъём запрещён")

    def test_genus_of_follows_the_same_order_of_checks_as_the_body(self):
        # Порядок есть часть меры: `foreign_only` снимает строку с обоих разделов
        # подъёма ПЕРВЫМ. Строка-ловушка несёт ОБА признака сразу.
        trap = dict(_ROW, foreign_only=True, within_grace=True, direction="mixed")
        self.assertEqual(up.genus_of(trap), up.GENUS_FOREIGN,
                         "чужой дрейф с окном ожидания попал в род «осиротело» — "
                         "сводка позвала бы поднимать чужие байты")
        trap_behind = dict(_ROW, foreign_only=True, within_grace=False,
                           direction=up.DIR_BEHIND)
        self.assertEqual(up.genus_of(trap_behind), up.GENUS_FOREIGN,
                         "`foreign_only` обязан перебивать `direction`: тело снимает "
                         "строку с раздела «стухшая копия» именно им")

    def test_counts_name_every_genus_even_the_empty_one(self):
        counts = up.genus_counts([ORPHAN])
        self.assertEqual(set(counts), {up.GENUS_ORPHAN, up.GENUS_EXPIRED,
                                       up.GENUS_FOREIGN, up.GENUS_BEHIND},
                         "пустой род ИСЧЕЗ из счёта — «рода нет» стало неотличимо от "
                         "«род измерен и пуст» (инв. #17)")
        self.assertEqual(counts[up.GENUS_FOREIGN], 0)


class SummarySeparatesTheGenera(unittest.TestCase):
    """Обе половины класса: приказ ТОЛЬКО роду подъёма, и он не пропадает у него."""

    def test_drift_only_scene_never_calls_to_raise(self):
        """Замер 15.12: 34 строки чужого дрейфа звали поднимать. Это предмет."""
        text = up.prefix(1, _doc([FOREIGN, BEHIND]))
        self.assertFalse(_calls_to_raise(text),
                         f"сцена «ТОЛЬКО чужой дрейф» зовёт поднимать: {text!r}")
        self.assertIn("чужие деревья 1", text,
                      "расхождение исчезло из промпта вовсе — измеренный ноль слился "
                      "бы с «шаг 0a не спрашивали»")
        self.assertIn("стухшие копии 1", text)

    def test_raise_only_scene_does_call_to_raise(self):
        """Обратная половина: находку о потерянной работе гасить нельзя (инв. #16)."""
        text = up.prefix(1, _doc([ORPHAN]))
        self.assertTrue(_calls_to_raise(text),
                        f"сцена «ТОЛЬКО подъём» приказа не зовёт: {text!r}")
        self.assertIn("ПОДНЯТЬ 1 путь", text)
        self.assertIn("docs/сцена.md", text, "путь перестал называться поимённо")

    def test_expired_genus_also_calls_to_raise(self):
        text = up.prefix(1, _doc([EXPIRED]))
        self.assertTrue(_calls_to_raise(text),
                        f"род «не доставлено» потерял приказ поднять: {text!r}")

    def test_mixed_scene_names_the_genera_apart_and_never_their_sum(self):
        text = up.prefix(1, _doc([ORPHAN, FOREIGN, BEHIND]))
        self.assertIn("ПОДНЯТЬ 1 путь", text)
        self.assertIn("чужих деревьев 1", text)
        self.assertIn("стухших копий 1", text)
        self.assertNotIn("3 путь", text,
                         f"сумма родов снова напечатана числом путей: {text!r}")

    def test_the_named_list_carries_only_the_raise_genus(self):
        text = up.prefix(1, _doc([ORPHAN, FOREIGN, BEHIND]))
        self.assertNotIn("docs/чужое.md", text,
                         "чужой дрейф назван поимённо в списке «поднять» — имя пути "
                         "в такой строке есть ПРИГЛАШЕНИЕ поднять его байты")
        self.assertNotIn("docs/отстало.md", text)

    def test_one_path_declared_twice_is_counted_once(self):
        """Дедуп — часть счёта рода, и без него число в шапке врёт вверх.

        Один и тот же `(сессия, путь)` приходит из ДВУХ разделов отчёта
        (`findings` и `orphan_registrations`), и сцена подаёт его именно так.
        """
        doc = _doc([ORPHAN])
        doc["orphan_registrations"] = [dict(ORPHAN)]
        self.assertEqual(up.genus_counts(up.findings_rows(doc))[up.GENUS_ORPHAN], 1,
                         "один путь посчитан дважды — шапка завысила род подъёма")
        self.assertIn("ПОДНЯТЬ 1 путь", up.prefix(1, doc))

    def test_everything_delivered_still_keeps_the_prompt_clean(self):
        self.assertEqual(up.prefix(0, _doc([])), "",
                         "пустой набор начал засорять промпт — находка перестала бы "
                         "быть сигналом")

    def test_truncation_counts_the_raise_genus_and_not_the_sum(self):
        many = [dict(ORPHAN, path=f"docs/о{i}.md") for i in range(up.NAMED_PATHS + 2)]
        text = up.prefix(1, _doc(many + [FOREIGN]))
        self.assertIn(f"ПОДНЯТЬ {len(many)} путь", text)
        self.assertIn("ещё 2 путь(ей) НЕ ПОКАЗАНО", text,
                      "усечение посчитано по СУММЕ родов, а показан род подъёма — "
                      "два числа про разные множества")


class BodyAndSummaryShareOneDoor(unittest.TestCase):
    """Разойдись две копии предиката — спорить было бы нечем."""

    @classmethod
    def setUpClass(cls):
        cls.guard = _load("_t1277_guard", _GUARD)

    def _report(self, rows):
        rep = _doc(rows)
        rep.update({"base_ref": "main", "base_sha": "0" * 40, "entries_checked": 1,
                    "sessions_active": 0, "sessions_checked": 1, "grace_hours": 3.0,
                    "fresh": [], "stale_copies": [], "reaped": [], "nowhere": [],
                    "by_design": [], "dropped": [], "card_closed": [],
                    "card_findings": [], "deleted_on_origin": [], "on_branch": [],
                    "dead_worktrees": [], "branches_with_owner_work": [],
                    "branches_code_only": [], "unannounced": [], "checkouts": [],
                    "exit_code": 1,
                    "blob_history": {"state": "unmeasured", "reason": "сцена"}})
        return rep

    def test_body_sections_agree_with_the_summary_counts(self):
        """Числа родов в сцене РАЗНЫЕ намеренно.

        Замер #1449: при 1-1-1-1 перестановка разделов тела (мутация «orphans читает
        EXPIRED») не меняет НИ ОДНОГО заголовка — оба показывают `(1)`, и мутация
        выживает по построению. Сцена, не различающая перестановку, измеряет не род,
        а длину набора.
        """
        second_orphan = dict(ORPHAN, path="docs/второе-сиротство.md")
        rows = [ORPHAN, second_orphan, EXPIRED, FOREIGN, BEHIND]
        body = self.guard.render(self._report(rows))
        counts = up.genus_counts(up.findings_rows(_doc(rows)))
        self.assertEqual(counts, {up.GENUS_ORPHAN: 2, up.GENUS_EXPIRED: 1,
                                  up.GENUS_FOREIGN: 1, up.GENUS_BEHIND: 1})
        for header in ("ОСИРОТЕЛО, НО ОКНО НЕ ИСТЕКЛО (2)",
                       "⚠️  НЕ ДОСТАВЛЕНО (1)",
                       "РАСХОЖДЕНИЕ ТОЛЬКО В ЧУЖИХ ДЕРЕВЬЯХ (1)",
                       "СТУХШАЯ КОПИЯ, А НЕ ПОТЕРЯННАЯ РАБОТА (1)"):
            self.assertIn(header, body,
                          f"раздел тела «{header}» не сошёлся со сводкой {counts}")

    def test_the_body_keeps_no_own_copy_of_the_predicate(self):
        tree = ast.parse(_GUARD.read_text(encoding="utf-8"))
        render = next((n for n in ast.walk(tree)
                       if isinstance(n, ast.FunctionDef) and n.name == "render"), None)
        self.assertIsNotNone(render, "у тела отчёта нет `render` — мера не о том файле")
        own = [n for n in ast.walk(render)
               if isinstance(n, ast.Constant) and n.value == "foreign_only"]
        self.assertEqual(own, [], "`render` читает `foreign_only` сам — своя копия "
                                  "предиката рода (ADR-1277)")

    def test_a_tree_without_the_door_gets_a_loud_refusal_not_silence(self):
        """ИСХОД, а не форма: дерево БЕЗ `scripts/lib/` обязано получить отказ.

        Замер #1449: две прежние редакции этого теста мутанта ПЕРЕЖИВАЛИ, и обе
        ошибались одинаково — спрашивали ФОРМУ вместо исхода. Проба подстрокой
        (`'"lib" / "undelivered_prefix.py"' in src`) зеленела на мутации
        `Path.cwd() / "scripts" / "lib" / …` — подстрока в ней цела (ADR-333). Проба
        «в функции есть `raise`» зеленела на `return None` ПЕРЕД ним — узел `Raise`
        на месте, он лишь НЕДОСТИЖИМ.

        Одна сцена закрывает обе: копия тела отчёта лежит в дереве, где `scripts/lib`
        НЕТ, а текущий каталог — настоящий репозиторий. Верный код ищет дверь рядом
        с СОБОЙ и громко отказывает; `cwd`-мутант находит настоящую дверь и молчит;
        `return None`-мутант молчит тоже.
        """
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory(prefix="c1449-no-door-") as tmp:
            root = Path(tmp) / "scripts"
            root.mkdir()
            copy = root / "check_undelivered_work.py"
            shutil.copy2(_GUARD, copy)
            self.assertFalse((root / "lib").exists(),
                             "предпосылка сцены не обеспечена: в дереве-сцене ЕСТЬ "
                             "scripts/lib — судить о «двери нет» нечем")
            self.assertTrue((_REPO / "scripts" / "lib" / "undelivered_prefix.py").exists(),
                            "предпосылка сцены не обеспечена: двери нет и в настоящем "
                            "репозитории, значит `cwd`-мутант отказал бы ВЕРНО")
            lonely = _load("_t1277_guard_no_door", copy)
            with self.assertRaises(RuntimeError) as caught:
                lonely.genus_door()
        said = str(caught.exception)
        self.assertIn("НЕ ИЗМЕРЕН", said,
                      f"отказ не называет третий исход: {said!r}")
        self.assertIn("undelivered_prefix.py", said,
                      f"отказ не называет путь двери: {said!r}")


if __name__ == "__main__":
    unittest.main()
