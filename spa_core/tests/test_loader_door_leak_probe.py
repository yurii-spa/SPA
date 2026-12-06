#!/usr/bin/env python3
"""Контроль пробы приёмки `loader_door_leak_population_is_measured` (ADR-1198).

# LLM_FORBIDDEN

`.claude/rules/acceptance.md` §3: новая проба регистрируется ТОЛЬКО с тестом, где она
зелена на ЦЕЛОМ контуре и красна на КАЖДОМ порванном звене — с названным звеном, — и
где она НЕ проходит подстрокой (ADR-333).

Звенья контура, каждое со своим тестом ниже:

1. прибор называет ЧЛЕНОМ сцену в форме аварии 04.12 (цикл #1342);
2. сцена аварии обязана быть ЗЕЛЁНОЙ — зелёный сайт и есть предмет класса;
3. прибор НЕ обвиняет лечение (ту же сцену с `monkeypatch`);
4. значение без файла определения ⇒ ТРЕТИЙ исход, а не ноль (инв. #17);
5. «не измерено» доходит до ВЕРХНЕЙ границы вилки;
6. имена загрузчиков ИЗМЕРЕНЫ, а не перечислены из головы (урок ADR-1074);
7. неразобранная поверхность ⇒ `unmeasured` с названной причиной;
8. пустая поверхность ⇒ ответ о ФОРМЕ меры, и он не «чисто»;
9. неответ прибора и его невывоз ⇒ `unmeasured` с названной причиной;
10. вердикт берётся ЗНАЧЕНИЕМ: правильные слова в причине пробу не проводят;
11. значение рода `tuple`, определённое САМИМ модулем и подменённое БЕЗ возврата, ⇒
    ВЕРДИКТ `member` и вилка `1…1`, а не «род мешает» (ADR-1199, вторая дверь);
12. та же подмена под `monkeypatch` ⇒ членов НОЛЬ — обратная половина новой двери;
13. значение, сравнивающееся ПО ТОЖДЕСТВУ, ⇒ ТРЕТИЙ исход: дверь обязана СПЕРВА
    доказать, что отвечает, иначе рождает ЛОЖНОГО члена на каждом прогоне.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from spa_core.monitoring import card_acceptance as ca
from spa_core.tests import _loader_door_leak as door

PROBE_NAME = "loader_door_leak_population_is_measured"
REPO = Path(__file__).resolve().parents[2]

#: Двери снимаются ДО любой подмены: зови патченную — и помощник сцены ушёл бы в
#: рекурсию через самого себя, а прибор доложил бы это как «поверхность не
#: разобрана», то есть НЕ ИЗМЕРЕНО по ЧУЖОЙ причине.
_REAL_DIFFERENTIAL = door.differential
_REAL_SURFACE = door.measure_surface
_REAL_LOADERS = door.loader_names

_REL = "spa_core/tests/test_scene_under_measure.py"


def _run():
    return ca.PROBES[PROBE_NAME](None, repo_root=str(REPO))


class _Patched:
    """Порвать РОВНО одно звено прибора и вернуть всё на место."""

    def __init__(self, **kw):
        self.kw = kw
        self.old: dict = {}

    def __enter__(self):
        for name, value in self.kw.items():
            self.old[name] = getattr(door, name)
            setattr(door, name, value)
        return self

    def __exit__(self, *exc):
        for name, value in self.old.items():
            setattr(door, name, value)
        return False


def _report(verdict: str, *, exitstatus: int = 0, reason: str = "",
            low: int | None = None, high: int | None = None) -> dict:
    members = [_REL] if verdict == door.MEMBER else []
    unm = [_REL] if verdict == door.UNMEASURED else []
    return {
        "repo_root": str(REPO),
        "coverage": {"dirs": list(door.SURFACE_DIRS), "files": 1},
        "surface": [_REL],
        "surface_unmeasured": [],
        "results": [{"path": _REL, "verdict": verdict, "rows": [],
                     "exitstatus": exitstatus,
                     "reason": reason or "значение определено в файле СЦЕНЫ /x"}],
        "members": members,
        "unmeasured": unm,
        "subject_low": len(members) if low is None else low,
        "subject_high": len(members) + len(unm) if high is None else high,
    }


def _fake(by_scene):
    """Прибор-заглушка: отвечает по РОДУ сцены, а не по её байтам."""

    def _differential(tree, rel_paths=None, **kw):
        scene = (Path(tree) / _REL).read_text(encoding="utf-8")
        if 'monkeypatch.setattr(mod, "MARKERS"' in scene:
            kind = "tuple_cured"
        elif "monkeypatch.setattr" in scene:
            kind = "cured"
        elif "mod.ROOT = tmp_path" in scene:
            kind = "opaque"
        elif "mod.MARKERS = ()" in scene:
            kind = "tuple_leak"
        elif "mod.NONCE = object()" in scene:
            kind = "identity"
        else:
            kind = "accident"
        return by_scene[kind]

    return _differential


_WHOLE = {
    "accident": _report(door.MEMBER),
    "cured": _report(door.RESTORED),
    "opaque": _report(door.UNMEASURED),
    # Звенья 11…13 (ADR-1199) — вторая дверь: вердикт вместо РОДА значения.
    "tuple_leak": _report(door.MEMBER),
    "tuple_cured": _report(door.RESTORED),
    "identity": _report(door.UNMEASURED),
}


class TheProbeIsGreenOnTheWholeCircuit(unittest.TestCase):
    def test_the_whole_circuit_satisfies_on_the_real_prober(self):
        status, reason = _run()
        self.assertEqual(status, ca.SATISFIED, reason)
        self.assertIn("член 1", reason)
        self.assertIn("вилку 0…1", reason)
        self.assertIn("НЕ РАЗОБРАНО 0", reason)

    def test_the_circuit_is_green_on_the_stub_too(self):
        """Предпосылка остальных тестов: сама заглушка контур НЕ рвёт."""
        with _Patched(differential=_fake(_WHOLE)):
            status, reason = _run()
        self.assertEqual(status, ca.SATISFIED, reason)


class EachTornLinkIsRedWithItsName(unittest.TestCase):

    def test_a_prober_blind_to_the_accident_is_not_satisfied(self):
        """Звено 1: прибор молчит о форме аварии ⇒ он украшение, а не сторож."""
        plan = dict(_WHOLE, accident=_report(door.RESTORED))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("НЕ названа членом класса", reason)

    def test_a_red_accident_scene_is_not_the_subject_of_the_class(self):
        """Звено 2: предмет — ЗЕЛЁНЫЙ сайт; красный предъявляет падение, не класс."""
        plan = dict(_WHOLE, accident=_report(door.MEMBER, exitstatus=1))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("не ЗЕЛЁНАЯ", reason)

    def test_blaming_the_cured_scene_is_not_satisfied(self):
        """Звено 3: обвинив лечение, прибор учил бы его снимать."""
        plan = dict(_WHOLE, cured=_report(door.MEMBER))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("ПОЧИНЕННЫЙ код", reason)

    def test_an_opaque_value_folded_into_zero_is_not_satisfied(self):
        """Звено 4: «не измерено», выданное за ноль, и есть предмет инв. #17."""
        plan = dict(_WHOLE, opaque=_report(door.RESTORED))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("ТРЕТЬИМ исходом", reason)

    def test_an_unmeasured_that_never_reaches_the_upper_bound_is_not_satisfied(self):
        """Звено 5: вилка, не выросшая от «не измерено», вилкой не является."""
        plan = dict(_WHOLE, opaque=_report(door.UNMEASURED, low=0, high=0))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("ВЕРХНЕЙ границы", reason)

    def test_a_kindless_value_left_as_a_fork_is_not_satisfied(self):
        """Звено 11: РОД значения снова держит вилку вместо вердикта (ADR-1199).

        Это дословно состояние ДО #1358: вилка `0…2` замера ADR-1198 стояла на двух
        сайтах рода `tuple`, и «НЕ БОЛЬШЕ 0» было бы непрочитанным, выданным за ноль.
        """
        plan = dict(_WHOLE, tuple_leak=_report(door.UNMEASURED))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("РОД значения снова держит вилку", reason)

    def test_a_kindless_member_whose_fork_stays_open_is_not_satisfied(self):
        """Звено 11-обратное: член НАЗВАН, а вилка не сошлась — вердикта нет."""
        plan = dict(_WHOLE, tuple_leak=_report(door.MEMBER, low=1, high=2))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("НЕ сошлась в одно число", reason)

    def test_blaming_the_cured_kindless_scene_is_not_satisfied(self):
        """Звено 12: обратная половина новой двери — лечение не обвиняется."""
        plan = dict(_WHOLE, tuple_cured=_report(door.MEMBER))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("под `monkeypatch` названа кандидатом", reason)

    def test_an_uncalibrated_door_that_invents_a_member_is_not_satisfied(self):
        """Звено 13: дверь, не доказавшая, что отвечает, рождает ЛОЖНОГО члена.

        Значение, сравнивающееся ПО ТОЖДЕСТВУ, разойдётся с собою же при двух
        свежих загрузках. Прочитай это как подмену — и каждый прогон давал бы
        находку о ВЕРНОМ коде.
        """
        plan = dict(_WHOLE, identity=_report(door.MEMBER))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("ПО ТОЖДЕСТВУ", reason)

    def test_an_uncalibrated_door_that_folds_identity_into_zero_is_not_satisfied(self):
        """Звено 13-обратное: тот же вред с другой стороны — «не измерено» в ноль."""
        plan = dict(_WHOLE, identity=_report(door.RESTORED))
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("ПО ТОЖДЕСТВУ", reason)

    def test_a_hand_list_of_loaders_is_not_satisfied(self):
        """Звено 6: перечень из головы класс ПОДМЕНЯЕТ, а не сужает (ADR-1074)."""
        with _Patched(differential=_fake(_WHOLE),
                      loader_names=lambda root: frozenset({"_load_script"})):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("не ИЗМЕРЕНЫ", reason)

    def test_losing_the_known_loader_name_is_not_satisfied(self):
        """Звено 6-обратное: форма, потерявшая известного загрузчика, слепа."""
        with _Patched(differential=_fake(_WHOLE),
                      loader_names=lambda root: frozenset({"_a", "_b"})):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("не ИЗМЕРЕНЫ", reason)

    def test_a_partially_parsed_surface_is_unmeasured_not_a_verdict(self):
        """Звено 7: неразобранный файл ⇒ третий исход с НАЗВАННОЙ причиной."""
        def half(root):
            rows = _REAL_SURFACE(root)
            rows.append(door.SurfaceRow("spa_core/tests/test_broken.py",
                                        door.SURFACE_UNMEASURED,
                                        reason="файл не разобран"))
            return rows

        with _Patched(differential=_fake(_WHOLE), measure_surface=half):
            status, reason = _run()
        self.assertEqual(status, ca.UNMEASURED, reason)
        self.assertIn("не целиком", reason)

    def test_a_prober_that_raises_is_unmeasured_with_its_reason(self):
        """Звено 9: неответ прибора есть ИСХОД, а не падение пробы."""
        def boom(*a, **kw):
            raise RuntimeError("дерево под прибором исчезло")

        with _Patched(differential=boom):
            status, reason = _run()
        self.assertEqual(status, ca.UNMEASURED, reason)
        self.assertIn("не ответил", reason)
        self.assertIn("дерево под прибором исчезло", reason)

    def test_a_tree_without_the_coverage_is_unmeasured_not_a_verdict(self):
        """Звено 9-обратное: дерево БЕЗ охвата ⇒ `unmeasured`, не «не выполнено».

        Пустое дерево и дерево С тестами, но без поверхности, — РАЗНЫЕ исходы
        (инв. #17): у первого вопроса не задавали вовсе, у второго ответ есть и он
        про ФОРМУ меры.
        """
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            with _Patched(differential=_fake(_WHOLE)):
                status, reason = ca.PROBES[PROBE_NAME](None, repo_root=tmp)
        self.assertEqual(status, ca.UNMEASURED, reason)
        self.assertIn("не несёт ОХВАТА", reason)

    def test_a_tree_with_coverage_but_no_surface_is_not_satisfied(self):
        """Звено 8-обратное: охват ЕСТЬ, поверхности нет ⇒ ответ о ФОРМЕ меры."""
        rows = [door.SurfaceRow("spa_core/tests/test_x.py", door.NO_ASSIGNMENT,
                                reason="загрузчик не зовётся")]
        with _Patched(differential=_fake(_WHOLE), measure_surface=lambda root: rows):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("поверхность ПУСТА", reason)

    def test_a_prober_that_cannot_be_imported_is_unmeasured(self):
        """Звено 9: невывоз прибора ⇒ `unmeasured` с названной причиной."""
        import sys as _sys
        import spa_core.tests as _pkg
        key = "spa_core.tests._loader_door_leak"
        real = _sys.modules[key]
        try:
            # ОДНОГО `sys.modules[key] = None` не хватает: `from X import Y` сперва
            # спрашивает АТРИБУТ пакета и получает живой модуль — замер #1357.
            delattr(_pkg, "_loader_door_leak")
            _sys.modules[key] = None  # type: ignore[assignment]
            status, reason = _run()
        finally:
            _sys.modules[key] = real
            setattr(_pkg, "_loader_door_leak", real)
        self.assertEqual(status, ca.UNMEASURED, reason)
        self.assertIn("не ввезён", reason)


class TheProbeDoesNotPassBySubstring(unittest.TestCase):
    """ADR-333: правильные слова в причине прибора пробу НЕ проводят."""

    def test_right_words_with_wrong_verdicts_stay_not_satisfied(self):
        plan = dict(
            _WHOLE,
            accident=_report(door.RESTORED,
                             reason="значение определено в файле СЦЕНЫ /x — "
                                    "член класса, вилка 0…1"),
            opaque=_report(door.RESTORED,
                           reason="значение рода Path файла определения не "
                                  "называет"),
            tuple_leak=_report(door.RESTORED,
                               reason="значение рода tuple РАЗОШЛОСЬ с тем, что "
                                      "определяет сам модуль — подмена пережила "
                                      "сцену, вилка 1…1"),
        )
        with _Patched(differential=_fake(plan)):
            status, reason = _run()
        self.assertEqual(status, ca.NOT_SATISFIED, reason)
        self.assertIn("НЕ названа членом класса", reason)
        self.assertIn("ТРЕТЬИМ исходом", reason)
        self.assertIn("РОД значения снова держит вилку", reason)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
