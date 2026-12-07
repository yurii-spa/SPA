"""Приёмка ПРОБЫ `recall_road_is_not_gated_by_a_suffix_whitelist` (ADR-1203).

`.claude/rules/acceptance.md` п. 3: новая проба регистрируется в `PROBES`
только с тестом, где она зелёная на ЦЕЛОМ контуре и красная на КАЖДОМ
порванном звене — с НАЗВАННЫМ звеном, — и где она НЕ проходит подстрокой
(ADR-333). Каждая сцена ниже рвёт РОВНО ОДНО звено и называет его.

**Почему звенья рвутся подменой модуля, а не правкой дерева.** Проба зовёт
`from spa_core.monitoring import subject_population_census` в МОМЕНТ зова,
поэтому сцена вправе подставить в `sys.modules` настоящий модуль, собранный из
ПРАВЛЕНЫХ байтов прибора: это тот же код, исполняемый по-настоящему, а не
заглушка, отвечающая словом. Подмена живёт в `addCleanup` и сцену НЕ
переживает — урок ADR-1075 («сосед по процессу»): подмена без возврата глушит
контроль у соседа, и вред её виден не автору.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import importlib
import sys
import types
import unittest
from pathlib import Path

from spa_core.monitoring import card_acceptance as CA

_MODNAME = "spa_core.monitoring.subject_population_census"
_PROBE_NAME = "recall_road_is_not_gated_by_a_suffix_whitelist"
_SOURCE = Path(
    importlib.import_module(_MODNAME).__file__ or ""  # type: ignore[arg-type]
).read_text(encoding="utf-8")

#: Единственное условие отбора файлов дороги B на вершине ADR-1203.
_GATE = "        if not reads:\n            continue"


def _module_from(src: str) -> types.ModuleType:
    """Настоящий модуль из правленых байтов — не заглушка."""
    mod = types.ModuleType(_MODNAME)
    mod.__file__ = str(importlib.import_module(_MODNAME).__file__)
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)  # noqa: S102
    return mod


class TheProbeMeasuresTheOutcome(unittest.TestCase):

    def _probe(self):
        return CA.PROBES[_PROBE_NAME]

    def _install(self, mod: types.ModuleType) -> None:
        """Подставить прибор ДВУМЯ дверями; возврат обеспечен обеим.

        **Дверей ровно две, и `sys.modules` — НЕ та, которой ходит проба.**
        Первая редакция этой сцены правила только `sys.modules`, и ВСЕ семь
        порванных звеньев отвечали `satisfied`: `from spa_core.monitoring
        import subject_population_census` разрешается через АТРИБУТ пакета, а
        он по-прежнему указывал на настоящий модуль. Это ровно «половина
        инъекции» — подменён ПРОИЗВОДНЫЙ вид, а не дверь, которой ходит
        проверяемый код, — и нашли её контроли, а не чтение глазами.
        """
        pkg = importlib.import_module("spa_core.monitoring")
        real_mod = sys.modules.get(_MODNAME)
        real_attr = getattr(pkg, "subject_population_census", None)
        sys.modules[_MODNAME] = mod
        setattr(pkg, "subject_population_census", mod)

        def _restore() -> None:
            if real_mod is None:
                sys.modules.pop(_MODNAME, None)
            else:
                sys.modules[_MODNAME] = real_mod
            if real_attr is None:
                if hasattr(pkg, "subject_population_census"):
                    delattr(pkg, "subject_population_census")
            else:
                setattr(pkg, "subject_population_census", real_attr)

        self.addCleanup(_restore)

    def _with(self, src: str):
        """Подставить прибор из правленых байтов; возврат обеспечен."""
        self._install(_module_from(src))

    def _patch(self, old: str, new: str) -> str:
        """Якорь обязан быть УНИКАЛЕН, иначе правка уедет в чужое место."""
        self.assertEqual(1, _SOURCE.count(old),
                         f"якорь сцены не уникален: {old!r}")
        return _SOURCE.replace(old, new)

    # ─────────────── целый контур ───────────────

    def test_the_whole_circuit_is_satisfied(self) -> None:
        verdict, why = self._probe()(None)
        self.assertEqual(CA.SATISFIED, verdict, why)
        self.assertIn("не сужена", why)

    # ─────────── звено 1: белый список расширений ───────────

    def test_a_suffix_whitelist_in_the_file_gate_is_caught(self) -> None:
        """Порванное звено: отбор файлов B спрашивает расширение.

        Это авария 06.12 дословно, и `.zzz` сцены пробы ни в одном списке
        быть не может — поэтому контроль не стареет.
        """
        self._with(self._patch(_GATE, (
            "        _SUF = ('.py', '.sh', '.md')\n"
            "        if not (reads and any(s in src for s in _SUF)):\n"
            "            continue")))
        verdict, why = self._probe()(None)
        self.assertEqual(CA.NOT_SATISFIED, verdict, why)
        self.assertIn("УЖЕ точной", why)
        self.assertIn(".zzz", why, "звено не названо: какое расширение вскрыло сужение")

    def test_a_whitelist_under_a_new_name_is_caught_too(self) -> None:
        """То же звено под ДРУГИМ именем: проба судит ИСХОД, не имя."""
        src = self._patch(
            '_CALL_FORM = re.compile(r"\\.(findall|finditer)\\s*\\(")',
            '_CALL_FORM = re.compile(r"\\.(findall|finditer)\\s*\\(")\n'
            "_WHATEVER = ('.py', '.md')")
        self.assertEqual(1, src.count(_GATE))
        self._with(src.replace(_GATE, (
            "        if not (reads and any(s in src for s in _WHATEVER)):\n"
            "            continue")))
        verdict, why = self._probe()(None)
        self.assertEqual(CA.NOT_SATISFIED, verdict, why)
        self.assertIn("УЖЕ точной", why)

    # ─────────── звено 2: дверь чтения ───────────

    def test_removing_the_read_door_is_caught(self) -> None:
        """Обратная сторона. Без неё критерий выполнил бы прибор, берущий ВСЁ."""
        self._with(self._patch(
            '        reads = any(f".{r}(" in src or f".{r}()" in src'
            ' for r in _SOURCE_READS)',
            "        reads = True"))
        verdict, why = self._probe()(None)
        self.assertEqual(CA.NOT_SATISFIED, verdict, why)
        self.assertIn("не читает НИЧЕГО", why)

    # ─────────── звено 3: названная причина остатка ───────────

    def test_a_silent_residue_reason_is_caught(self) -> None:
        """Граница данных обязана быть НАЗВАНА, а не промолчать (инв. #17)."""
        self._with(self._patch(
            '            return "стог НЕ происходит от чтения исходника соседа'
            ' (литерал, артефакт, вывод команды)"',
            "            return None"))
        verdict, why = self._probe()(None)
        self.assertEqual(CA.NOT_SATISFIED, verdict, why)
        self.assertIn("без НАЗВАННОЙ причины", why)

    # ─────────── третий исход ───────────

    def test_a_prober_without_a_door_is_unmeasured_not_unsatisfied(self) -> None:
        """Двери нет ⇒ `unmeasured` с причиной, а не «не выполнено».

        Склеить эти два исхода значило бы выдать «спросить нечем» за
        измеренную находку (инв. #17).
        """
        self._with(self._patch("def _residue_reason(", "def _residue_reason_RENAMED("))
        verdict, why = self._probe()(None)
        self.assertEqual(CA.UNMEASURED, verdict, why)
        self.assertIn("_residue_reason", why, "не названа отсутствующая дверь")

    def test_an_unimportable_prober_is_unmeasured(self) -> None:
        """Прибор не ввозится ⇒ тот же третий исход, со СВОЕЙ причиной."""
        self._install(types.ModuleType(_MODNAME))  # модуль без НИ ОДНОЙ двери
        verdict, why = self._probe()(None)
        self.assertEqual(CA.UNMEASURED, verdict, why)
        self.assertIn("forward_sites", why)

    # ─────────── не подстрокой (ADR-333) ───────────

    def test_the_probe_does_not_pass_on_words(self) -> None:
        """Прибор, чей ТЕКСТ несёт все нужные слова, а поведение порвано.

        Без этой сцены проба могла бы зеленеть от комментария — ровно тот
        дефект, который этот цикл нашёл в СВОЕЙ ЖЕ первой редакции
        структурного теста (`assertNotIn` по исходнику покраснел на
        собственном комментарии).
        """
        src = self._patch(_GATE, (
            "        # полнотная дорога не сужена, белый список расширений снят,\n"
            "        # дверь чтения стои́т, причина остатка НАЗВАНА, `.zzz` виден\n"
            "        _SUF = ('.py',)\n"
            "        if not (reads and any(s in src for s in _SUF)):\n"
            "            continue"))
        self._with(src)
        verdict, why = self._probe()(None)
        self.assertEqual(CA.NOT_SATISFIED, verdict, why)

    # ─────────── подмена не переживает сцену (ADR-1075) ───────────

    def test_the_substitution_does_not_outlive_the_scene(self) -> None:
        """Контроль проводки самих сцен: иначе вред достаётся СОСЕДУ.

        Спрашиваются ОБЕ двери подмены — и `sys.modules`, и атрибут пакета:
        забытый возврат ВТОРОЙ и был дефектом первой редакции сцен, и по
        одной двери он не виден (ADR-1075).
        """
        pkg = importlib.import_module("spa_core.monitoring")
        self.assertIs(sys.modules.get(_MODNAME), importlib.import_module(_MODNAME),
                      "в `sys.modules` остался прибор чужой сцены")
        self.assertIs(getattr(pkg, "subject_population_census"),
                      importlib.import_module(_MODNAME),
                      "в АТРИБУТЕ пакета остался прибор чужой сцены")
        verdict, _ = self._probe()(None)
        self.assertEqual(CA.SATISFIED, verdict)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
