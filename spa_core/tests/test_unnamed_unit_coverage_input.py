"""ADR-1219: охват прибора ADR-1217 — ВХОД, и корень БЕЗ питона — третий исход.

Каждый тест здесь — положительный контроль одного из двух дефектов, найденных
замером 09.12 в `scripts/unnamed_unit_quantity_census.py`:

1. **охват был КОНСТАНТОЙ** `SURFACE_ROOTS`, и `main()` передавал её в
   `verdict()` жёстко — вопрос «а что ЗА охватом» нельзя было ЗАДАТЬ, не правя
   прибор, а молчание читалось как «там ничего нет»;
2. **корень, который СУЩЕСТВУЕТ и не несёт ни одного `*.py`, давал РОВНО тот же
   ноль**, что корень, осмотренный целиком (`landing/` 0 файлов против
   `scripts/tests/` 42 и `studio_shell/` 14) — «измерено и равно нулю» было
   неотличимо от «мерить было нечем» (инв. #17).

Сцены строятся СВОИМИ байтами в одноразовом дереве: спросить калибровку самого
прибора значило бы сверить прибор с собой (класс ADR-913). Литеральных дат и
литеральных pid здесь нет — у класса нет понятия свежести, и часы не нужны.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CENSUS_REL = os.path.join("scripts", "unnamed_unit_quantity_census.py")
DOOR_REL = os.path.join("scripts", "one_predicate_axis_census.py")

KNOWN_MEMBER_FILE = (
    "LIMIT_S = 0.01\n"
    "\n"
    "def control(*, work_s: float, limit_s: float = LIMIT_S):\n"
    "    t0 = clock()\n"
    "    got = lock.acquire(True, limit_s)\n"
    "    seconds = clock() - t0\n"
    "    return {'work_s': work_s, 'limit_s': limit_s,\n"
    "            'got': bool(got), 'seconds': round(seconds, 6)}\n")

PLAIN_FILE = "def plain(name: str) -> str:\n    return name.strip()\n"


def _load(path: str, name: str = "_uuq_under_test"):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, path
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CoverageIsAnInput(unittest.TestCase):
    """Охват спрашивается ВХОДОМ, и выбор ПЕЧАТАЕТСЯ."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.uuq = _load(str(REPO / CENSUS_REL))
        cls.scene = tempfile.mkdtemp(prefix="uuq_coverage_test_")
        os.makedirs(os.path.join(cls.scene, "scripts"), exist_ok=True)
        shutil.copyfile(str(REPO / DOOR_REL), os.path.join(cls.scene, DOOR_REL))
        for rel, body in (("alpha/mod.py", KNOWN_MEMBER_FILE),
                          ("scanned_zero/plain.py", PLAIN_FILE)):
            target = os.path.join(cls.scene, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(body)
        os.makedirs(os.path.join(cls.scene, "empty_root"), exist_ok=True)
        with open(os.path.join(cls.scene, "empty_root", "notes.txt"), "w",
                  encoding="utf-8") as fh:
            fh.write("ни одного питоновского файла\n")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.scene, ignore_errors=True)

    def test_named_coverage_reaches_verdict_by_value(self) -> None:
        """Назван охват — мерит ИМЕННО его. «Флаг есть» есть ПОЛОВИНА вопроса."""
        _, _, doc = self.uuq.verdict(self.scene, ("alpha",))
        self.assertEqual(list(doc["surface_roots"]), ["alpha"])
        self.assertTrue(doc["subject"],
                        "известный член класса под названным охватом не найден — "
                        "охват назван, а мерит прибор не его")

    def test_cli_passes_the_named_root_through(self) -> None:
        """Вход `--surface-root` доезжает от CLI до документа замера."""
        import json
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = self.uuq.main(["--repo-root", self.scene,
                                  "--surface-root", "alpha", "--json"])
        doc = json.loads(buf.getvalue())
        self.assertEqual(list(doc["surface_roots"]), ["alpha"])
        self.assertEqual(code, self.uuq.EXIT_FOUND)

    def test_cli_without_the_flag_keeps_the_declared_default(self) -> None:
        """Без входа охват — ОБЪЯВЛЕННОЕ умолчание, а не пустота."""
        import json
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.uuq.main(["--repo-root", self.scene, "--json"])
        doc = json.loads(buf.getvalue())
        self.assertEqual(tuple(doc["surface_roots"]), self.uuq.SURFACE_ROOTS)

    def test_the_choice_of_coverage_is_printed_either_way(self) -> None:
        """Умолчание и названный охват печатаются РАЗНО — иначе выбор молчит."""
        _, named_lines, _ = self.uuq.verdict(self.scene, ("alpha",))
        _, default_lines, _ = self.uuq.verdict(self.scene, self.uuq.SURFACE_ROOTS)
        self.assertTrue(any("НАЗВАН входом" in line for line in named_lines))
        self.assertTrue(any("УМОЛЧАНИЕ" in line for line in default_lines))
        self.assertFalse(any("УМОЛЧАНИЕ" in line for line in named_lines),
                         "названный охват напечатан как умолчание")

    def test_calibration_holds_under_a_named_coverage(self) -> None:
        """Форма, теряющая известного члена, класс ПОДМЕНЯЕТ (урок G1172 п. 5)."""
        for roots in (("alpha",), ("scanned_zero",), ("empty_root",)):
            with self.subTest(roots=roots):
                _, _, doc = self.uuq.verdict(self.scene, roots)
                self.assertTrue(doc["calibration"]["ok"], doc["calibration"])


class ThreeOutcomesAreDistinguishable(unittest.TestCase):
    """Положительный контроль инв. #17: ОДИН ноль находок, РАЗНЫЕ исходы."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.uuq = _load(str(REPO / CENSUS_REL))
        cls.scene = tempfile.mkdtemp(prefix="uuq_outcomes_test_")
        os.makedirs(os.path.join(cls.scene, "scripts"), exist_ok=True)
        shutil.copyfile(str(REPO / DOOR_REL), os.path.join(cls.scene, DOOR_REL))
        target = os.path.join(cls.scene, "scanned_zero", "plain.py")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(PLAIN_FILE)
        os.makedirs(os.path.join(cls.scene, "empty_root"), exist_ok=True)
        with open(os.path.join(cls.scene, "empty_root", "notes.txt"), "w",
                  encoding="utf-8") as fh:
            fh.write("нет питона\n")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.scene, ignore_errors=True)

    def test_scanned_root_with_no_findings_is_a_measured_zero(self) -> None:
        code, _, doc = self.uuq.verdict(self.scene, ("scanned_zero",))
        self.assertEqual(code, self.uuq.EXIT_NONE)
        self.assertEqual(doc["unmeasured"], [],
                         "осмотренный корень объявлен неизмеренным — измеренный "
                         "ноль выдан за «мерить нечем»")
        self.assertEqual(doc["scanned_per_root"]["scanned_zero"], 1)

    def test_root_without_python_files_is_the_third_outcome(self) -> None:
        code, _, doc = self.uuq.verdict(self.scene, ("empty_root",))
        natures = {row["nature"] for row in doc["unmeasured"]}
        self.assertIn("no_python_files", natures)
        self.assertEqual(code, self.uuq.EXIT_UNMEASURED)
        self.assertEqual(doc["scanned_per_root"]["empty_root"], 0)

    def test_the_two_zeroes_do_not_share_a_code(self) -> None:
        """Сцены отличаются РОВНО ОДНИМ входом: есть ли в корне `*.py`."""
        code_scanned, _, _ = self.uuq.verdict(self.scene, ("scanned_zero",))
        code_empty, _, _ = self.uuq.verdict(self.scene, ("empty_root",))
        self.assertNotEqual(code_scanned, code_empty,
                            "осмотренный ноль и «мерить нечем» дали один код — "
                            "ровно подмена, против которой написан инв. #17")

    def test_a_missing_root_keeps_its_own_nature(self) -> None:
        """«Корня нет» и «корень без питона» — РАЗНЫЕ причины, не одна."""
        _, _, doc = self.uuq.verdict(self.scene, ("nowhere",))
        natures = {row["nature"] for row in doc["unmeasured"]}
        self.assertIn("no_surface_root", natures)
        self.assertNotIn("no_python_files", natures)

    def test_the_nature_is_declared_by_the_producer(self) -> None:
        self.assertIn("no_python_files", self.uuq.UNMEASURED_NATURES)

    def test_scanned_total_is_the_sum_over_roots(self) -> None:
        _, _, doc = self.uuq.verdict(self.scene,
                                     ("scanned_zero", "empty_root"))
        self.assertEqual(doc["scanned_total"],
                         sum(doc["scanned_per_root"].values()))


class TheProbeRedensOnABrokenProducer(unittest.TestCase):
    """Проба приёмки обязана КРАСНЕТЬ на починке, снятой с прибора."""

    def setUp(self) -> None:
        self.scene = tempfile.mkdtemp(prefix="uuq_probe_control_")
        os.makedirs(os.path.join(self.scene, "scripts"), exist_ok=True)
        shutil.copyfile(str(REPO / DOOR_REL), os.path.join(self.scene, DOOR_REL))
        self.census = os.path.join(self.scene, CENSUS_REL)
        shutil.copyfile(str(REPO / CENSUS_REL), self.census)

    def tearDown(self) -> None:
        shutil.rmtree(self.scene, ignore_errors=True)

    def _probe(self):
        from spa_core.monitoring import card_acceptance as ca
        return ca.PROBES["unnamed_unit_coverage_is_an_input"](
            None, repo_root=self.scene)

    def _rewrite(self, old: str, new: str) -> None:
        src = Path(self.census).read_text(encoding="utf-8")
        self.assertEqual(src.count(old), 1,
                         "якорь мутации не УНИКАЛЕН — правка ушла бы не туда")
        Path(self.census).write_text(src.replace(old, new), encoding="utf-8")

    def test_probe_is_satisfied_on_the_delivered_producer(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        status, why = self._probe()
        self.assertEqual(status, ca.SATISFIED, why)

    def test_probe_redens_when_the_empty_root_outcome_is_removed(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite('for rel in surface_roots if scanned.get(rel) == 0)',
                      'for rel in surface_roots if False)')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)

    def test_probe_redens_when_the_nature_is_undeclared(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite('"no_surface_root", "no_python_files",',
                      '"no_surface_root",')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)

    def test_probe_redens_when_the_named_coverage_is_ignored(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite(
            '    roots = tuple(args.surface_root) if args.surface_root '
            'else SURFACE_ROOTS',
            '    roots = SURFACE_ROOTS')
        # CLI мутирован, но `verdict` по-прежнему честен — проба судит ЗНАЧЕНИЕ
        # у двери, которую зовёт сама, поэтому здесь она остаётся зелёной, и
        # этот тест закрепляет ГРАНИЦУ пробы, а не её слепоту.
        status, _ = self._probe()
        self.assertEqual(status, ca.SATISFIED)
        import io
        import contextlib
        import json
        mutated = _load(self.census, "_uuq_mutated_cli")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mutated.main(["--repo-root", self.scene,
                          "--surface-root", "scripts", "--json"])
        doc = json.loads(buf.getvalue())
        self.assertEqual(tuple(doc["surface_roots"]), mutated.SURFACE_ROOTS,
                         "мутация CLI не применилась — сцена ничего не доказала")

    def test_probe_redens_when_the_scan_count_is_dropped(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite('"scanned_per_root": scanned,', '"scanned_per_root": {},')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)

    def test_probe_redens_when_unmeasured_stops_changing_the_code(self) -> None:
        """РАЗЛИЧАЮЩАЯ сцена: природа НАЗВАНА, а код у обоих нулей ОДИН.

        Без неё снятие сравнения кодов в самой пробе проходило бы насквозь —
        проверка природы ловила бы мутацию прибора и за него, и за себя. Дыру
        покрытия своей же пробы находит мутация, а не перечитывание (урок
        G1174 п. 6).
        """
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite('''        doc["verdict"] = _V_UNMEASURED
        return EXIT_UNMEASURED''',
                      '''        doc["verdict"] = _V_UNMEASURED
        return EXIT_NONE''')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)

    def test_probe_redens_on_a_wrong_nature_for_the_empty_root(self) -> None:
        """Природа судится СВОИМ звеном, а не кодом возврата за компанию.

        Сцена РАЗЛИЧАЮЩАЯ: код у пустого корня остаётся «не измерено», то есть
        сравнение кодов молчит — красным обязана быть именно проверка рода.
        """
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite('{"nature": "no_python_files", "file": rel,',
                      '{"nature": "no_surface_root", "file": rel,')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("третьего исхода", why)

    def test_probe_redens_when_verdict_ignores_the_named_coverage(self) -> None:
        """Вход судится ЗНАЧЕНИЕМ у двери, которую проба зовёт сама."""
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite(
            '"tree": root, "surface_roots": list(surface_roots),\n'
            '           "scanned_per_root": scanned,',
            '"tree": root, "surface_roots": list(SURFACE_ROOTS),\n'
            '           "scanned_per_root": scanned,')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("не доехал", why)

    def test_probe_names_lost_calibration_as_the_cause(self) -> None:
        """Мутация звена калибровки ВЕРДИКТ не меняет — меняет ПРИЧИНУ.

        Замер 09.12: с звеном и без него проба одинаково даёт `not_satisfied`,
        но без него называет «известный член не найден» вместо «калибровка
        потеряна». Вердикт-эквивалентная мутация, различающая ПРИЧИНУ, —
        поэтому сцена спрашивает причину, а не только род исхода.
        """
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite('    cal = calibrate(door)',
                      '    cal = {"ok": False, "reason": "сцена контроля"}')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("калибровка", why.lower())

    def test_probe_redens_when_the_choice_is_printed_as_one_word(self) -> None:
        """Выбор охвата, напечатанный ОДНИМ словом на оба случая, — не выбор."""
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite(
            '("УМОЛЧАНИЕ" if default else "НАЗВАН входом --surface-root")',
            '("НАЗВАН входом --surface-root")')
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ ПЕЧАТАЕТСЯ раздельно", why)

    def test_probe_redens_when_a_scanned_root_is_called_unmeasured(self) -> None:
        """Обратная сторона инв. #17: ОСМОТРЕННЫЙ корень объявлен неизмеренным."""
        from spa_core.monitoring import card_acceptance as ca
        self._rewrite("for rel in surface_roots if scanned.get(rel) == 0)",
                      "for rel in surface_roots if scanned.get(rel) >= 0)")
        status, why = self._probe()
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("НЕИЗМЕРЕННЫМ", why)

    def test_probe_is_unmeasured_without_the_producer(self) -> None:
        from spa_core.monitoring import card_acceptance as ca
        os.remove(self.census)
        status, why = self._probe()
        self.assertEqual(status, ca.UNMEASURED, why)


if __name__ == "__main__":
    unittest.main()
