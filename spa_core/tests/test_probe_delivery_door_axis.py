"""Приёмка ADR-1256: ОСЬ мутационного прибора есть ВХОД, и проба это МЕРИТ.

Предмет. Мутационный прибор ADR-1246 (`scripts/delivery_door_mutation_probe.py`)
схлопывает вилку «различает ли проба дверь доставки», но знал ОДНУ ось — семью
ИМЁН гейтов (ADR-1245) — и молчал о ней. Разница между «дверь не оказалась
предметом» и «дверь прибору не попадалась ВОВСЕ» в его отчёте отсутствовала, а
разница эта ИЗМЕРЕНА: перепись ADR-1251 ключует дверь КОДОМ ОТКАЗА и видит
**19** гейтов там, где ось имени видит **13**; восемь дверей — в том числе
ворота публикации (предмет №2 границы ADR-285) и внешний owner-gate — в семью
имён не входят по построению.

ЧТО ЗДЕСЬ МЕРИТСЯ — не наличие флага `--axis` и не текст прибора, а то, что
проба приёмки `delivery_door_fork_collapses_by_mutation` КРАСНЕЕТ, когда
обещание оси сломано. Каждая мутация:

* применяется к КОПИИ настоящего прибора в одноразовом корне;
* сверяется `src.count(old) == 1` — якорь, уникальный в спане, не уникален в
  файле (урок #1422а/#1423а), и «НЕ ПРИМЕНЕНА» ≠ «убита»;
* несёт ОБЪЯВЛЕННОГО убийцу: мерится РОВНО он, потому что «набор красен» и
  «мутация убита» — разные утверждения (урок #1407а);
* убивается по СВОЕЙ фразе отказа, а не по общему слову: проверка, которой
  удовлетворяет отказ ЛЮБОЙ соседней сцены, не различает ничего.

БАЗА — ПЕРВОЙ (`test_the_probe_is_green_on_clean_bytes`): у пробы, красной на
чистых байтах, мутация не меняет ничего, и её молчание читалось бы как «убита».
"""

from __future__ import annotations

import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_REL = "scripts/delivery_door_mutation_probe.py"
PROBE = "delivery_door_fork_collapses_by_mutation"

#: мутация → (якорь, замена, ОБЪЯВЛЕННЫЙ убийца, фраза отказа)
#: Фраза выбрана так, чтобы её не произносила ни одна соседняя сцена: иначе
#: «убита» означало бы «покраснело что-то», а не «покраснел предмет».
MUTATIONS: dict[str, tuple[str, str, str, str]] = {
    "ось не доложена": (
        '        "axis": axis, "census": census_result["census"],\n',
        '        "axis": AXIS_NAME, "census": census_result["census"],\n',
        "test_a_tool_that_misreports_the_axis_is_caught",
        "прибор доложил ось",
    ),
    "ось спрошенная подменена осью умолчания": (
        "    fork, probes, census_result = doors_and_probes("
        "tool_root, repo_root, axis)\n",
        "    fork, probes, census_result = doors_and_probes("
        "tool_root, repo_root, AXIS_NAME)\n",
        "test_a_tool_that_asks_the_default_census_is_caught",
        "спросил перепись",
    ),
    "неизвестная ось молча падает на ось имени": (
        "    if axis not in AXES:\n        raise NotMeasured(\n",
        "    if axis not in AXES:\n        axis = AXIS_NAME\n"
        "    if axis not in AXES:\n        raise NotMeasured(\n",
        "test_a_tool_that_silently_falls_back_to_the_name_axis_is_caught",
        "НЕИЗВЕСТНОЙ оси",
    ),
    "поднимающие пробы сосчитаны своей копией": (
        "    if fork and not runners:\n        raise NotMeasured(\n",
        "    if fork and not runners:\n"
        "        runners = [\"проба-из-своей-копии\"]\n"
        "    if False and fork and not runners:\n        raise NotMeasured(\n",
        "test_a_tool_that_counts_the_raisers_itself_is_caught",
        "СВОЕЙ копией",
    ),
    "в отчёте запинован только пушер": (
        '        "pinned_sha256": dict(pin_sha),\n',
        '        "pinned_sha256": {CLI_REL: pin_sha[CLI_REL]},\n',
        "test_a_tool_that_reports_only_the_cli_as_pinned_is_caught",
        "НЕ ЗАПИНОВАН",
    ),
    "мутация всегда идёт в пушер": (
        "            rel, old, new = MUTATIONS[door]\n"
        "            victim = targets[rel]\n",
        "            rel, old, new = MUTATIONS[door]\n"
        "            rel, victim = CLI_REL, targets[CLI_REL]\n",
        "test_a_tool_that_always_mutates_the_cli_is_caught",
        "не мутирована своим файлом",
    ),
    "файл спецификации, которого нет, схлопнут в вилку снизу": (
        '        "subject_low": lo, "subject_high": hi,\n',
        '        "subject_low": lo, "subject_high": lo,\n',
        "test_a_tool_that_hides_a_missing_spec_file_in_the_subject_is_caught",
        "схлопнута в предмет",
    ),
}


_CACHE: dict = {}


def _probe(root: str):
    """Запустить пробу приёмки на НАЗВАННОМ дереве и вернуть (исход, причина)."""
    import importlib.util

    path = REPO_ROOT / "spa_core" / "monitoring" / "card_acceptance.py"
    spec = importlib.util.spec_from_file_location("_ca_axis_probe", str(path))
    assert spec and spec.loader
    # Модуль реестра грузится ОДИН раз на процесс: он тяжёлый, а предмет здесь —
    # дерево, НАЗВАННОЕ аргументом, а не дерево модуля.
    mod = _CACHE.get("ca")
    if mod is None:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CACHE["ca"] = mod
    return mod.PROBES[PROBE](None, repo_root=root)


_SEQ = [0]

#: Байты, которыми загрузчик прибора ТЕКЁТ в `sys.modules` на весь процесс:
#: ровно то, что стояло до ADR-1256. Отдельной сценой ниже измеряется, что
#: проверка «загрузчик ничего не оставил» РАЗЛИЧАЕТ эти два состояния — иначе
#: она была бы тавтологией о чистом коде.
LEAKY_LOADER = (
    "    added = path.stem not in sys.modules\n"
    "    sys.modules.setdefault(path.stem, mod)\n"
    "    try:\n"
    "        spec.loader.exec_module(mod)\n"
    "    finally:\n"
    "        if added:\n"
    "            sys.modules.pop(path.stem, None)\n",
    "    sys.modules.setdefault(path.stem, mod)\n"
    "    spec.loader.exec_module(mod)\n",
)


def _tool(root: str):
    """Ввезти прибор ИЗ НАЗВАННОГО дерева под уникальным именем."""
    import importlib.util

    _SEQ[0] += 1
    spec = importlib.util.spec_from_file_location(
        f"_ddmp_axis_tool_{_SEQ[0]}", os.path.join(root, TOOL_REL))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _disposable_tool(tmp: str, *, anchor: str = "", repl: str = "") -> str:
    """Одноразовый корень с КОПИЕЙ прибора; мутация — необязательна."""
    root = os.path.join(tmp, "root")
    os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
    src = io.open(REPO_ROOT / TOOL_REL, encoding="utf-8").read()
    if anchor:
        assert src.count(anchor) == 1, (
            f"якорь встречается {src.count(anchor)} раз(а) — мутация НЕ "
            f"ПРИМЕНЕНА, и это не «убита»")
        src = src.replace(anchor, repl)
    io.open(os.path.join(root, TOOL_REL), "w", encoding="utf-8").write(src)
    return root


class AxisIsAnInput(unittest.TestCase):
    """ОСЬ прибора — вход, и проба приёмки это МЕРИТ."""

    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="axis_probe_")
        self.addCleanup(shutil.rmtree, self._tmp, ignore_errors=True)

    # ── БАЗА ПЕРВОЙ ───────────────────────────────────────────────────────

    def test_the_probe_is_green_on_clean_bytes(self):
        """На чистой КОПИИ прибора проба зелена — иначе мутации не мерят.

        Копия, а не само дерево: предмет мутаций ниже — байты прибора, и база
        обязана сниматься у ТОГО ЖЕ носителя, что мутанты.
        """
        state, why = _probe(_disposable_tool(self._tmp))
        self.assertEqual(state, "satisfied", why)
        self.assertIn("ОСЬ — ВХОД", why)

    # ── спецификация мутаций ПРИМЕНИМА ЦЕЛИКОМ ────────────────────────────

    def test_every_declared_mutation_applies_exactly_once(self):
        """Все якоря сразу: полспецификации не вправе молча не примениться.

        Урок #1423а: якорь, уникальный в СПАНЕ, не уникален в ФАЙЛЕ, и мутация
        «НЕ ПРИМЕНЕНА» читалась бы как успех прогона. Вопрос задаётся ОДНИМ
        тестом про ВСЕ якоря, а не каждым тестом про свой.
        """
        src = io.open(REPO_ROOT / TOOL_REL, encoding="utf-8").read()
        bad = {name: src.count(anchor)
               for name, (anchor, *_rest) in MUTATIONS.items()
               if src.count(anchor) != 1}
        self.assertEqual(bad, {}, f"якоря не уникальны в {TOOL_REL}: {bad}")

    def test_every_declared_killer_exists_in_this_battery(self):
        """Убийца ОБЪЯВЛЕН и существует: иначе «убита» не проверял никто."""
        missing = [k for (_a, _r, k, _p) in MUTATIONS.values()
                   if not hasattr(self, k)]
        self.assertEqual(missing, [], f"объявленных убийц нет в батарее: {missing}")

    def test_the_spec_table_and_its_prose_do_not_contradict(self):
        """Дверь, объявленная «без мутации», не вправе иметь мутацию.

        `NO_SPEC_REASONS` называет причину, по которой мутация НЕ написана.
        Появись у такой двери спецификация — проза прибора утверждала бы
        обратное тому, что он делает, и читатель отчёта поверил бы прозе.
        """
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "_ddmp_axis_spec", str(REPO_ROOT / TOOL_REL))
        assert spec and spec.loader
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        clash = sorted(set(tool.NO_SPEC_REASONS) & set(tool.MUTATIONS))
        self.assertEqual(clash, [], f"и причина «мутации нет», и мутация: {clash}")
        empty = [d for d, why in tool.NO_SPEC_REASONS.items() if not why.strip()]
        self.assertEqual(empty, [], f"причина не названа: {empty}")

    def test_every_mutation_anchor_of_the_tool_is_unique_in_its_own_file(self):
        """Якоря САМОГО прибора уникальны в НАЗВАННЫХ ими файлах.

        Та же мерка, что выше, но предмет другой: не мои мутации прибора, а его
        мутации дверей. Файл — часть спецификации (ADR-1256), поэтому вопрос
        задаётся КАЖДОМУ объявленному файлу, а не одному пушеру. Файла нет в
        дереве ⇒ это НЕ ИЗМЕРЕНО с названной причиной, а не «якорь плох».
        """
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "_ddmp_axis_anchors", str(REPO_ROOT / TOOL_REL))
        assert spec and spec.loader
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        bad, unmeasured = {}, {}
        for door, (rel, anchor, _new) in tool.MUTATIONS.items():
            path = REPO_ROOT / rel
            if not path.is_file():
                unmeasured[door] = f"{rel} нет в дереве"
                continue
            got = io.open(path, encoding="utf-8").read().count(anchor)
            if got != 1:
                bad[door] = f"{rel}: {got} раз(а)"
        self.assertEqual(bad, {}, f"якоря прибора не уникальны: {bad}")
        # «НЕ ИЗМЕРЕНО» печатается, а не прячется: ноль таких дверей здесь —
        # ЗАМЕР, а не предположение.
        self.assertEqual(unmeasured, {}, f"НЕ ИЗМЕРЕНО: {unmeasured}")

    def test_the_loader_leaves_no_module_behind_for_the_neighbour(self):
        """`_load` не оставляет записи в `sys.modules` на весь процесс.

        Класс «СОСЕД ПО ПРОЦЕССУ» (`.claude/rules/deployment.md`): до ADR-1256
        загрузчик прибора звал `sys.modules.setdefault(path.stem, mod)` и
        запись ПЕРЕЖИВАЛА сцену. Первая загруженная заглушка побеждала на весь
        процесс, поэтому батарея, запущенная ВТОРОЙ, получала ЧУЖУЮ заглушку
        окна и краснела «окно не объявлено НИ ОДНИМ зовом» при НЕИЗМЕННЫХ
        байтах. Вред — у СОСЕДА, а не у автора, и дифференциальная мерка
        («предмет — тот, у кого МЕНЯЕТСЯ вердикт») его не находит, пока
        тасовка не сведёт файлы вместе.
        """
        leaked = self._loader_leaks(_disposable_tool(self._tmp), "clean")
        self.assertEqual(leaked, [], "загрузчик оставил записи в sys.modules "
                                     "— соседняя батарея получит ЭТУ заглушку "
                                     "вместо своей")

    def test_a_leaky_loader_is_caught_by_that_very_check(self):
        """Обратная половина: верни течь — и проверка выше её НАЙДЁТ.

        Без этой сцены «записей не осталось» было бы утверждением о чистом
        коде, а не мерой: проверка, никогда не видевшая настоящей поломки, —
        украшение.
        """
        root = _disposable_tool(self._tmp, anchor=LEAKY_LOADER[0],
                                repl=LEAKY_LOADER[1])
        leaked = self._loader_leaks(root, "leaky")
        self.assertTrue(leaked, "течь возвращена, а проверка её НЕ НАШЛА — "
                                "значит она не меряет ничего")

    def _loader_leaks(self, root: str, tag: str) -> list:
        """Какие имена загрузчик прибора оставил в `sys.modules`."""
        import sys as _sys

        tool = _tool(root)
        stem = f"stub_module_for_the_loader_{tag}"
        victim = os.path.join(self._tmp, stem + ".py")
        io.open(victim, "w", encoding="utf-8").write("MARK = 1\n")
        self.assertNotIn(stem, _sys.modules,
                         "предпосылка НЕ ОБЕСПЕЧЕНА: имя уже в sys.modules")
        before = set(_sys.modules)
        mod = tool._load(Path(victim))
        self.assertEqual(mod.MARK, 1, "модуль не исполнен — мерить нечего")
        left = sorted(set(_sys.modules) - before)
        for name in left:
            _sys.modules.pop(name, None)
        return left

    # ── мутации: у каждой свой убийца и своя фраза ────────────────────────

    def _killed(self, name: str):
        anchor, repl, killer, phrase = MUTATIONS[name]
        self.assertEqual(killer, self.id().rsplit(".", 1)[-1],
                         "мутацию мерит НЕ объявленный убийца")
        root = _disposable_tool(self._tmp, anchor=anchor, repl=repl)
        state, why = _probe(root)
        self.assertNotEqual(state, "satisfied",
                            f"мутация {name!r} ВЫЖИЛА: {why}")
        self.assertIn(phrase, why,
                      f"мутация {name!r} убита НЕ ТЕМ: исход {state}, "
                      f"причина {why!r}")

    def test_a_tool_that_misreports_the_axis_is_caught(self):
        self._killed("ось не доложена")

    def test_a_tool_that_asks_the_default_census_is_caught(self):
        self._killed("ось спрошенная подменена осью умолчания")

    def test_a_tool_that_silently_falls_back_to_the_name_axis_is_caught(self):
        self._killed("неизвестная ось молча падает на ось имени")

    def test_a_tool_that_counts_the_raisers_itself_is_caught(self):
        self._killed("поднимающие пробы сосчитаны своей копией")

    def test_a_tool_that_reports_only_the_cli_as_pinned_is_caught(self):
        self._killed("в отчёте запинован только пушер")

    def test_a_tool_that_always_mutates_the_cli_is_caught(self):
        self._killed("мутация всегда идёт в пушер")

    def test_a_tool_that_hides_a_missing_spec_file_in_the_subject_is_caught(self):
        self._killed("файл спецификации, которого нет, схлопнут в вилку снизу")


if __name__ == "__main__":
    unittest.main()
