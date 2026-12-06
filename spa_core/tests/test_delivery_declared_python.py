"""Батарея ВТОРОЙ половины седьмой двери доставки (ADR-1200).

Каждый тест здесь — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ одного звена, и каждое звено
рвётся в ОДНОРАЗОВОЙ сцене на НАСТОЯЩЕЙ двери пушера: «проверка, никогда не
видевшая настоящей поломки, — украшение» (`.claude/rules/deployment.md`).

Авария, которую воспроизводит набор, ИЗМЕРЕНА: 28.11 `card_acceptance.py`
уехал на `main` с f-строкой PEP 701 (законна с 3.12), локальный 3.13 её
принял, объявленный воркфлоу раннер 3.11 — отверг, и весь реестр проб приёмки
на `main` не импортировался ВООБЩЕ. Гейт ADR-886 при этом отвечал
«компилируется» — ВЕРНО про СВОЙ интерпретатор и мимо предмета.

ВТОРОЙ интерпретатор для этих тестов НЕ ТРЕБУЕТСЯ намеренно: его наличие —
свойство ХОСТА, и тест, стоящий на нём, краснел бы на машине без него
(дословно урок § «ЛИЧНОСТЬ ПРОЦЕССА в тестах»). Дверь спрашивает ТОТ
интерпретатор, который НАШЛА, — поэтому сцена подменяет НАХОДКУ, а исход на
настоящем 3.11 мерит проба приёмки
`delivery_asks_the_declared_python_not_mine`.
"""
import ast
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUSHER = ROOT / "push_to_github.py"


def _load_pusher():
    """Пушер грузится ТОЙ ЖЕ формой, которой грузит настоящий загрузчик.

    Запись в `sys.modules` обязательна: модуль, разрешающий себя через
    `sys.modules[__name__]`, без неё падает `AttributeError` — урок ADR-1199,
    где отказ МЕРЫ выдавался за свойство измеряемого.
    """
    spec = importlib.util.spec_from_file_location("_t_ptg_declared", PUSHER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_t_ptg_declared"] = mod
    spec.loader.exec_module(mod)
    return mod


def _workflows(scene: Path, *values: str) -> Path:
    """Сцена объявления: каталог воркфлоу со своими `python-version`."""
    wf = scene / "wf"
    wf.mkdir(parents=True, exist_ok=True)
    for i, val in enumerate(values):
        (wf / f"w{i}.yml").write_text(
            "jobs:\n  t:\n    steps:\n      - uses: actions/setup-python@v5\n"
            f"        with:\n          python-version: {val}\n",
            encoding="utf-8")
    return wf


def _shim(scene: Path, name: str, body: str) -> str:
    """Поддельный «интерпретатор»: сцена подменяет НАХОДКУ, а не версию хоста."""
    p = scene / name
    p.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(p)


class DeclaredVersionIsMeasuredNotHardcoded(unittest.TestCase):
    """Версия берётся У ВОРКФЛОУ, и три исхода различимы (инв. #17)."""

    def setUp(self):
        self.ptg = _load_pusher()

    def test_literal_declaration_is_read(self):
        with tempfile.TemporaryDirectory() as td:
            wf = _workflows(Path(td), "'3.11'")
            got = self.ptg.declared_ci_python_version(str(wf))
        self.assertEqual(got["state"], "declared")
        self.assertEqual(got["version"], (3, 11))
        self.assertIn((3, 11), got["seen"], got)
        self.assertIn("САМАЯ СТАРАЯ", got["provenance"],
                      "провенанс не называет ПРАВИЛО выбора")

    def test_the_oldest_of_several_declarations_wins(self):
        """«Самая новая» пропустила бы РОВНО аварию 28.11.

        `test.yml` объявляет матрицу `['3.11', '3.12']`: под 3.12 та f-строка
        законна, под 3.11 — нет. Байты обязаны разбираться у КАЖДОГО
        объявленного раннера, поэтому вопрос задаётся САМОМУ СТРОГОМУ.
        """
        with tempfile.TemporaryDirectory() as td:
            wf = _workflows(Path(td), "'3.13'", "['3.11', '3.12']")
            got = self.ptg.declared_ci_python_version(str(wf))
        self.assertEqual(got["version"], (3, 11), got)

    def test_indirection_is_not_a_version(self):
        """`${{ matrix.python-version }}` — не версия, а указание на неё.

        Считать индирекцию объявлением значило бы выдумать число там, где его
        нет; сама матрица объявлена другой строкой и в перечень попадёт.
        """
        with tempfile.TemporaryDirectory() as td:
            # Сцена НЕСЁТ версию-литерал ВНУТРИ выражения: без этого мутация
            # «снять отсев индирекции» ВЫЖИВАЕТ, потому что
            # `${{ matrix.python-version }}` не содержит `\d+\.\d+` вовсе и
            # отсеивается регуляркой литерала, а не этим отсевом (замер #1359,
            # дефект МОЕЙ мерки, а не кода).
            wf = _workflows(Path(td), "${{ matrix.py || '3.9' }}")
            got = self.ptg.declared_ci_python_version(str(wf))
        self.assertEqual(got["state"], "unmeasured", got)
        self.assertIsNone(got["version"])
        self.assertTrue(got["reason"])

    def test_no_declaration_is_a_named_third_outcome(self):
        with tempfile.TemporaryDirectory() as td:
            wf = _workflows(Path(td))
            got = self.ptg.declared_ci_python_version(str(wf))
        self.assertEqual(got["state"], "unmeasured", got)
        self.assertTrue(got["reason"], "третий исход без причины — молчание")

    def test_unreadable_directory_is_a_named_third_outcome(self):
        """Каталога нет ⇒ «НЕ ИЗМЕРЕНО» с причиной, а не умолчание-литерал."""
        with tempfile.TemporaryDirectory() as td:
            got = self.ptg.declared_ci_python_version(str(Path(td) / "нет"))
        self.assertEqual(got["state"], "unmeasured", got)
        self.assertTrue(got["reason"])
        self.assertIsNone(got["version"])

    def test_the_live_tree_declares_a_version(self):
        """Обратная сторона: на ЖИВОМ дереве объявление ЕСТЬ и оно читается.

        Без этого звена все предыдущие были бы зелены и у двери, которая не
        умеет читать ничего (замер 06.12: воркфлоу объявляют 3.11).
        """
        got = self.ptg.declared_ci_python_version()
        self.assertEqual(got["state"], "declared", got)
        self.assertIsNotNone(got["version"])


class InterpreterVersionIsAskedOfItNotOfItsName(unittest.TestCase):
    """Версия спрашивается У интерпретатора: имя файла — претензия, не замер."""

    def setUp(self):
        self.ptg = _load_pusher()

    def test_own_version_is_found(self):
        got = self.ptg.find_declared_interpreter(sys.version_info[:2])
        self.assertEqual(got["state"], "found", got)
        self.assertTrue(got["path"])

    def test_absent_version_is_a_named_third_outcome(self):
        got = self.ptg.find_declared_interpreter((3, 2))
        self.assertEqual(got["state"], "unmeasured", got)
        self.assertIsNone(got["path"])
        self.assertTrue(got["reason"])
        self.assertGreater(got["asked"], 0, "никого не спросили — это не замер")

    def test_a_name_that_lies_about_its_version_is_rejected(self):
        """Шим `python3.99`, докладывающий 3.13, версией 3.99 НЕ признаётся.

        Положительный контроль ровно на подмену «имя вместо замера»: поверь
        дверь имени — и она звала бы на вопрос о 3.99 интерпретатор 3.13.
        """
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            _shim(scene, "python3.99", 'echo "3 13"\n')
            old = os.environ.get("PATH", "")
            os.environ["PATH"] = f"{scene}{os.pathsep}{old}"
            try:
                got = self.ptg.find_declared_interpreter((3, 99))
            finally:
                os.environ["PATH"] = old
        self.assertEqual(got["state"], "unmeasured", got)
        self.assertIsNone(got["path"])

    def test_a_name_that_tells_the_truth_is_accepted(self):
        """Обратная сторона: шим, докладывающий 3.99, ПРИНИМАЕТСЯ как 3.99.

        Без неё предыдущий тест был бы зелен и у двери, которая отвергает
        ВСЕХ, то есть не умеет находить ничего.
        """
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            _shim(scene, "python3.99", 'echo "3 99"\n')
            old = os.environ.get("PATH", "")
            os.environ["PATH"] = f"{scene}{os.pathsep}{old}"
            try:
                got = self.ptg.find_declared_interpreter((3, 99))
            finally:
                os.environ["PATH"] = old
        self.assertEqual(got["state"], "found", got)


class TheDoorRefusesWhatTheDeclaredVersionRejects(unittest.TestCase):
    """Четыре исхода двери, и каждый рвётся своей сценой."""

    def setUp(self):
        self.ptg = _load_pusher()
        self.addCleanup(self.ptg.reset_delivery_pin)

    def _pin(self, scene: Path, src: str = "x = 1\n") -> Path:
        tgt = scene / "cand.py"
        tgt.write_text(src, encoding="utf-8")
        self.ptg.reset_delivery_pin()
        self.ptg.pin_delivery_bytes([str(tgt)])
        return tgt

    def _with_found(self, exe: str):
        """Подменить НАХОДКУ интерпретатора, а не версию хоста.

        Возврат обязателен и идёт через `addCleanup`: подмена, пережившая
        сцену, — дефект даже когда она зелена (ADR-1075, § «СОСЕД ПО
        ПРОЦЕССУ»).
        """
        real = self.ptg.find_declared_interpreter
        self.ptg.find_declared_interpreter = lambda v: {
            "path": exe, "state": "found", "reason": "", "asked": 1}
        self.addCleanup(setattr, self.ptg, "find_declared_interpreter", real)

    def test_refuses_bytes_the_declared_interpreter_rejects(self):
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            # Версия сцены выбрана ТАК, чтобы её не было в НЕИЗМЕНЯЕМОМ
            # рассказе отказа про аварию 28.11: с `'3.11'` мутация «убрать
            # объявленную версию из текста» ВЫЖИВАЛА, потому что «раннер 3.11
            # отверг» стои́т в тексте литералом (замер #1359, дефект МОЕЙ
            # мерки — совпавшая подстрока не есть измеренная претензия).
            wf = _workflows(scene, "'3.7'")
            # Шим ведёт себя как интерпретатор, который эти байты отверг.
            exe = _shim(scene, "pyshim", 'echo \'{"%s": "SyntaxError: f-string"}\'\n'
                        % str(scene / "cand.py"))
            self._with_found(exe)
            tgt = self._pin(scene)
            with self.assertRaises(self.ptg.DeliveredBytesAreNotPython) as cm:
                self.ptg.enforce_delivery_compiles([str(tgt)],
                                                   workflows_dir=str(wf))
        said = str(cm.exception)
        self.assertIn("cand.py", said)
        self.assertIn("3.7", said, "отказ не называет ОБЪЯВЛЕННУЮ версию")

    def test_does_not_refuse_what_the_declared_interpreter_accepts(self):
        """Обратная сторона: иначе критерий был бы выполнен и у двери,
        которая отказывает ВСЕГДА."""
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene, "'3.11'")
            exe = _shim(scene, "pyshim", 'echo \'{"%s": null}\'\n'
                        % str(scene / "cand.py"))
            self._with_found(exe)
            tgt = self._pin(scene)
            verdicts = self.ptg.enforce_delivery_compiles(
                [str(tgt)], workflows_dir=str(wf))
        self.assertEqual([v["state"] for v in verdicts], ["compiles"])
        self.assertEqual([v["state"] for v in self.ptg._DECLARED_VERDICTS],
                         ["parses"])

    def test_absent_interpreter_does_not_hold_delivery(self):
        """Интерпретатора объявленной версии нет ⇒ третий исход, НЕ отказ.

        Отказ здесь был бы краснотой на ВЕРНОМ состоянии и запер бы доставку
        КОДА на любом дереве без этой версии (урок ADR-1073).
        """
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene, "'3.2'")
            tgt = self._pin(scene)
            verdicts = self.ptg.enforce_delivery_compiles(
                [str(tgt)], workflows_dir=str(wf))
        self.assertEqual([v["state"] for v in verdicts], ["compiles"])
        states = [v["state"] for v in self.ptg._DECLARED_VERDICTS]
        self.assertEqual(states, ["unmeasured"], self.ptg._DECLARED_VERDICTS)
        self.assertTrue(self.ptg._DECLARED_VERDICTS[0]["reason"])

    def test_undeclared_version_does_not_hold_delivery(self):
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene)
            tgt = self._pin(scene)
            self.ptg.enforce_delivery_compiles([str(tgt)],
                                               workflows_dir=str(wf))
        states = [v["state"] for v in self.ptg._DECLARED_VERDICTS]
        self.assertEqual(states, ["unmeasured"])

    def test_a_silent_interpreter_is_unmeasured_not_clean(self):
        """Интерпретатор не ответил ⇒ «НЕ ИЗМЕРЕНО», а не «разбирается».

        Это дословный урок `pyflakes` (§ про pid): отсутствие ответа
        инструмента — самостоятельный исход, а не ноль и не успех.
        """
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene, "'3.11'")
            exe = _shim(scene, "pyshim", "exit 3\n")
            self._with_found(exe)
            tgt = self._pin(scene)
            self.ptg.enforce_delivery_compiles([str(tgt)],
                                               workflows_dir=str(wf))
        states = [v["state"] for v in self.ptg._DECLARED_VERDICTS]
        self.assertEqual(states, ["unmeasured"], self.ptg._DECLARED_VERDICTS)
        self.assertIn("3", self.ptg._DECLARED_VERDICTS[0]["reason"])

    def test_named_bypass_turns_refusal_into_a_warning(self):
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene, "'3.11'")
            exe = _shim(scene, "pyshim", 'echo \'{"%s": "SyntaxError: x"}\'\n'
                        % str(scene / "cand.py"))
            self._with_found(exe)
            tgt = self._pin(scene)
            self.ptg.enforce_delivery_compiles([str(tgt)], allow=True,
                                               workflows_dir=str(wf))
        states = [v["state"] for v in self.ptg._DECLARED_VERDICTS]
        self.assertEqual(states, ["not_declared_python"])

    def test_the_four_outcomes_do_not_collapse_into_one_line(self):
        """Склеенные исходы и есть fail-OPEN, который тише красного отказа."""
        lines = set()
        real_finder = self.ptg.find_declared_interpreter
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            ok = _shim(scene, "ok", 'echo \'{"%s": null}\'\n'
                       % str(scene / "cand.py"))
            bad = _shim(scene, "bad", 'echo \'{"%s": "SyntaxError: x"}\'\n'
                        % str(scene / "cand.py"))

            wf = _workflows(scene, "'3.11'")
            self._with_found(ok)
            tgt = self._pin(scene)
            self.ptg.enforce_delivery_compiles([str(tgt)], workflows_dir=str(wf))
            lines.add(self.ptg.delivery_declared_python_summary())

            self.ptg.find_declared_interpreter = lambda v: {
                "path": bad, "state": "found", "reason": "", "asked": 1}
            self._pin(scene)
            self.ptg.enforce_delivery_compiles([str(tgt)], allow=True,
                                               workflows_dir=str(wf))
            lines.add(self.ptg.delivery_declared_python_summary())

            # ТРЕТИЙ и ЧЕТВЁРТЫЙ исходы спрашиваются у НАСТОЯЩЕЙ находки:
            # оставь здесь подменённый шим — и «интерпретатора нет» было бы
            # измерено на двери, которая находит его всегда.
            self.ptg.find_declared_interpreter = real_finder
            wf_absent = _workflows(scene / "a", "'3.2'")
            self._pin(scene)
            self.ptg.enforce_delivery_compiles([str(tgt)],
                                               workflows_dir=str(wf_absent))
            lines.add(self.ptg.delivery_declared_python_summary())

            wf_none = _workflows(scene / "b")
            self._pin(scene)
            self.ptg.enforce_delivery_compiles([str(tgt)],
                                               workflows_dir=str(wf_none))
            lines.add(self.ptg.delivery_declared_python_summary())
        self.assertEqual(len(lines), 4, lines)
        # Различимость строк — ещё не ответ: мутация «снять ветку
        # unmeasured» оставляла ЧЕТЫРЕ разные строки, и две из них читались
        # как «сверено» (замер #1359, дефект МОЕЙ мерки). Исход обязан
        # НАЗВАТЬ себя словом.
        unmeasured_said = [ln for ln in lines if "НЕ ИЗМЕРЕНО" in ln]
        self.assertEqual(len(unmeasured_said), 2, lines)
        self.assertEqual(len([ln for ln in lines if "НЕ РАЗБИРАЕТСЯ" in ln]), 1,
                         lines)
        self.assertEqual(len([ln for ln in lines
                              if "сверено" in ln and "НЕ ИЗМЕРЕНО" not in ln]),
                         1, lines)

    def test_not_asked_is_distinguishable_from_nothing_to_judge(self):
        """«Вопрос не зван» и «звали, а `*.py` не было» — РАЗНЫЕ строки."""
        self.ptg._DECLARED_VERDICTS.clear()
        self.ptg._DECLARED_GATE.update({"called": False, "version": None,
                                        "exe": None, "provenance": ""})
        never = self.ptg.delivery_declared_python_summary()
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene, "'3.11'")
            only_md = scene / "a.md"
            only_md.write_text("# x\n", encoding="utf-8")
            self.ptg.reset_delivery_pin()
            self.ptg.pin_delivery_bytes([str(only_md)])
            self.ptg.enforce_delivery_compiles([str(only_md)],
                                               workflows_dir=str(wf))
        nothing = self.ptg.delivery_declared_python_summary()
        self.assertNotEqual(never, nothing)


class TheLocalAxisIsNotWeakened(unittest.TestCase):
    """ADR-886 не тронут ни байтом: локальный отказ остаётся отказом."""

    def setUp(self):
        self.ptg = _load_pusher()
        self.addCleanup(self.ptg.reset_delivery_pin)

    def test_locally_broken_bytes_still_refuse(self):
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene, "'3.11'")
            tgt = scene / "cand.py"
            tgt.write_text('s = "не закрытая строка\n', encoding="utf-8")
            self.ptg.reset_delivery_pin()
            self.ptg.pin_delivery_bytes([str(tgt)])
            with self.assertRaises(self.ptg.DeliveredBytesAreNotPython):
                self.ptg.enforce_delivery_compiles([str(tgt)],
                                                   workflows_dir=str(wf))
            # Вторая половина при локальном отказе честно НЕ ЗВАНА, а не
            # «сверена на прошлом наборе».
            self.assertFalse(self.ptg._DECLARED_GATE["called"])
            self.assertEqual(self.ptg._DECLARED_VERDICTS, [])

    def test_stale_verdicts_do_not_survive_a_later_refusal(self):
        """Положительный контроль сброса: зелёный зов, затем локальный отказ.

        Без сброса на входе перечень предыдущего зова читался бы как
        сегодняшний — «не зван» стало бы неотличимо от «сверено».
        """
        with tempfile.TemporaryDirectory() as td:
            scene = Path(td)
            wf = _workflows(scene, f"'{sys.version_info[0]}.{sys.version_info[1]}'")
            good = scene / "good.py"
            good.write_text("x = 1\n", encoding="utf-8")
            self.ptg.reset_delivery_pin()
            self.ptg.pin_delivery_bytes([str(good)])
            self.ptg.enforce_delivery_compiles([str(good)],
                                               workflows_dir=str(wf))
            self.assertTrue(self.ptg._DECLARED_VERDICTS)

            bad = scene / "bad.py"
            bad.write_text("def (:\n", encoding="utf-8")
            self.ptg.reset_delivery_pin()
            self.ptg.pin_delivery_bytes([str(bad)])
            with self.assertRaises(self.ptg.DeliveredBytesAreNotPython):
                self.ptg.enforce_delivery_compiles([str(bad)],
                                                   workflows_dir=str(wf))
        self.assertEqual(self.ptg._DECLARED_VERDICTS, [])
        self.assertFalse(self.ptg._DECLARED_GATE["called"])


class BytesComeFromTheSingleDoor(unittest.TestCase):
    """Своего чтения у новой оси НЕТ — иначе вернулся бы предмет ADR-774."""

    def test_no_raw_read_bytes_in_the_new_axis(self):
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        names = ("enforce_delivery_parses_under_declared_python",
                 "_parses_under", "declared_ci_python_version",
                 "find_declared_interpreter")
        funcs = {n.name: n for n in ast.walk(tree)
                 if isinstance(n, ast.FunctionDef)}
        missing = [n for n in names if n not in funcs]
        self.assertFalse(missing, f"мерить замкнутость нечем: нет {missing}")
        for name in names:
            raw = [c for c in ast.walk(funcs[name])
                   if isinstance(c, ast.Call)
                   and isinstance(c.func, ast.Attribute)
                   and c.func.attr == "read_bytes"]
            self.assertEqual(raw, [], f"{name} читает байты МИМО двери")

    def test_the_axis_is_wired_into_the_door(self):
        """Ось без вызывающего — ровно тот класс, против которого правило."""
        tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        door = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                and n.name == "enforce_delivery_compiles"]
        self.assertEqual(len(door), 1)
        calls = [c.func.id for c in ast.walk(door[0])
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)]
        self.assertIn("enforce_delivery_parses_under_declared_python", calls)

    def test_every_handler_name_resolves(self):
        """`except <Имя>`, которого в модуле нет, превращает отказ в NameError.

        Урок #1217: такая форма — «половина починки, оставившая второй сайт»,
        и ловится она только проверкой РАЗРЕШИМОСТИ имён обработчиков.
        Встроенные имена считаются разрешающимися — первая редакция этой мерки
        в #1217 назвала `Exception` пропавшим, и дефект был У МЕРКИ.
        """
        import builtins
        src = PUSHER.read_text(encoding="utf-8")
        tree = ast.parse(src)
        defined = {n.name for n in ast.walk(tree)
                   if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        defined |= {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign)
                    for t in n.targets if isinstance(t, ast.Name)}
        defined |= {a.asname or a.name.split(".")[0] for n in ast.walk(tree)
                    if isinstance(n, (ast.Import, ast.ImportFrom))
                    for a in n.names}
        defined |= set(dir(builtins))
        unresolved = sorted({
            part.id for n in ast.walk(tree)
            if isinstance(n, ast.ExceptHandler) and n.type is not None
            for part in ast.walk(n.type)
            if isinstance(part, ast.Name) and part.id not in defined})
        self.assertEqual(unresolved, [],
                         f"имена обработчиков не разрешаются: {unresolved}")


class TheRuleNamesThisDoor(unittest.TestCase):
    """Правило доставки обязано называть ось: дверь без правила — фольклор."""

    def test_deployment_rule_names_the_declared_version_axis(self):
        rule = ROOT / ".claude" / "rules" / "deployment.md"
        text = rule.read_text(encoding="utf-8")
        self.assertIn("ADR-1200", text)
        self.assertIn("enforce_delivery_parses_under_declared_python", text)



class TheProbeItselfDiscriminates(unittest.TestCase):
    """У ПРОБЫ приёмки обязаны быть СВОИ сцены (урок #1217).

    Проба — такой же прибор, как и дверь: её мутация ничем не отличается от
    мутации кода, и «26 зелёных тестов прибора» о ней не говорят НИЧЕГО.
    Каждое звено рвётся в ОДНОРАЗОВОЙ КОПИИ настоящего дерева (`cp -Rc`,
    clonefile — копия 11 тысяч файлов стои́т ~1 с).
    """

    @staticmethod
    def _clone(td: str) -> Path:
        dst = Path(td) / "tree"
        got = subprocess.run(["cp", "-Rc", str(ROOT), str(dst)],
                             capture_output=True, text=True, timeout=600)
        if got.returncode != 0:  # pragma: no cover - предпосылка ХОСТА
            raise unittest.SkipTest(f"cp -Rc не сработал: {got.stderr[:200]}")
        return dst

    @staticmethod
    def _ask(tree: Path) -> tuple:
        """Спросить пробу ИЗ КОПИИ, а не из своего дерева."""
        prog = (
            "import importlib.util,sys,json\n"
            "spec=importlib.util.spec_from_file_location("
            "'ca_scene', sys.argv[1])\n"
            "mod=importlib.util.module_from_spec(spec)\n"
            "sys.modules['ca_scene']=mod\n"
            "sys.path.insert(0, sys.argv[2])\n"
            "spec.loader.exec_module(mod)\n"
            "st,why=mod.PROBES['delivery_asks_the_declared_python_not_mine'](None)\n"
            "print('@@'+json.dumps([st,why]))\n")
        got = subprocess.run(
            [sys.executable, "-c", prog,
             str(tree / "spa_core" / "monitoring" / "card_acceptance.py"),
             str(tree)],
            capture_output=True, text=True, timeout=1800)
        for line in (got.stdout or "").splitlines():
            if line.startswith("@@"):
                return tuple(json.loads(line[2:]))
        raise AssertionError(
            f"проба не ответила: код {got.returncode}; "
            f"stderr={(got.stderr or '')[-400:]}")

    def test_the_probe_is_green_on_the_real_tree(self):
        """Обратная сторона всех сцен ниже: на НЕтронутом дереве проба зелена.

        Без неё «проба краснеет на порванном звене» было бы зелено и у пробы,
        которая краснеет ВСЕГДА.
        """
        with tempfile.TemporaryDirectory() as td:
            tree = self._clone(td)
            st, why = self._ask(tree)
        self.assertIn(st, ("satisfied", "unmeasured"), why)
        if st == "unmeasured":
            self.assertIn("интерпретатор", why,
                          "третий исход пробы обязан назвать ПРЕДПОСЫЛКУ хоста")

    def test_the_probe_reddens_when_the_door_is_gone(self):
        with tempfile.TemporaryDirectory() as td:
            tree = self._clone(td)
            p = tree / "push_to_github.py"
            src = p.read_text(encoding="utf-8")
            src = src.replace("def declared_ci_python_version(",
                              "def _removed_declared_ci_python_version(", 1)
            p.write_text(src, encoding="utf-8")
            st, why = self._ask(tree)
        self.assertEqual(st, "not_satisfied", why)
        self.assertIn("declared_ci_python_version", why)

    def test_the_probe_reddens_when_the_door_does_not_refuse(self):
        """Дверь, которая НЕ отказывает, обязана краснить пробу.

        Это главное звено: проба, зелёная у двери без отказа, измеряет
        наличие функции, а не ИСХОД (ADR-333).
        """
        with tempfile.TemporaryDirectory() as td:
            tree = self._clone(td)
            p = tree / "push_to_github.py"
            src = p.read_text(encoding="utf-8")
            old = '    if offenders:\n        ver = _DECLARED_GATE["version"]\n'
            self.assertEqual(src.count(old), 1, "якорь мутации НЕ УНИКАЛЕН")
            src = src.replace(old, '    if False:\n        ver = _DECLARED_GATE["version"]\n', 1)
            p.write_text(src, encoding="utf-8")
            st, why = self._ask(tree)
        self.assertEqual(st, "not_satisfied", why)

    def test_the_probe_reddens_when_absence_becomes_a_refusal(self):
        """Отсутствие интерпретатора, ставшее отказом, обязано краснить пробу.

        Обратное направление: дверь, отказывающая на ВЕРНОМ состоянии, заперла
        бы доставку на любом дереве без объявленной версии (урок ADR-1073).
        """
        with tempfile.TemporaryDirectory() as td:
            tree = self._clone(td)
            p = tree / "push_to_github.py"
            src = p.read_text(encoding="utf-8")
            old = ('        if found["state"] != "found":\n'
                   '            for key in payload:\n')
            self.assertEqual(src.count(old), 1, "якорь мутации НЕ УНИКАЛЕН")
            src = src.replace(
                old,
                '        if found["state"] != "found":\n'
                '            raise DeliveredBytesAreNotPython("мутация: '
                'отсутствие интерпретатора стало отказом")\n'
                '            for key in payload:\n', 1)
            p.write_text(src, encoding="utf-8")
            st, why = self._ask(tree)
        self.assertEqual(st, "not_satisfied", why)


class ThePopulationProbeDiscriminates(unittest.TestCase):
    """Контроль в ОБЕ стороны у пробы населения (ADR-1200, вторая половина).

    Проба зелена на НЕтронутом дереве и КРАСНА, как только в дереве завёлся
    файл, непонятный ОБЪЯВЛЕННОЙ версии. Без обратной стороны критерий был бы
    выполнен и у пробы, которая не умеет находить ничего.
    """

    @staticmethod
    def _ask(tree: Path) -> tuple:
        prog = (
            "import importlib.util,sys,json\n"
            "spec=importlib.util.spec_from_file_location('ca_pop', sys.argv[1])\n"
            "mod=importlib.util.module_from_spec(spec)\n"
            "sys.modules['ca_pop']=mod\n"
            "sys.path.insert(0, sys.argv[2])\n"
            "spec.loader.exec_module(mod)\n"
            "st,why=mod.PROBES['tree_parses_under_the_declared_python'](sys.argv[2])\n"
            "print('@@'+json.dumps([st,why]))\n")
        got = subprocess.run(
            [sys.executable, "-c", prog,
             str(tree / "spa_core" / "monitoring" / "card_acceptance.py"),
             str(tree)],
            capture_output=True, text=True, timeout=1800)
        for line in (got.stdout or "").splitlines():
            if line.startswith("@@"):
                return tuple(json.loads(line[2:]))
        raise AssertionError(
            f"проба не ответила: код {got.returncode}; "
            f"stderr={(got.stderr or '')[-400:]}")

    @staticmethod
    def _clone(td: str) -> Path:
        dst = Path(td) / "tree"
        got = subprocess.run(["cp", "-Rc", str(ROOT), str(dst)],
                             capture_output=True, text=True, timeout=600)
        if got.returncode != 0:  # pragma: no cover - предпосылка ХОСТА
            raise unittest.SkipTest(f"cp -Rc не сработал: {got.stderr[:200]}")
        return dst

    def test_green_on_the_untouched_tree(self):
        with tempfile.TemporaryDirectory() as td:
            st, why = self._ask(self._clone(td))
        self.assertIn(st, ("satisfied", "unmeasured"), why)
        if st == "unmeasured":
            self.assertTrue(why, "третий исход без причины — молчание")

    def test_red_when_a_member_appears_in_the_tree(self):
        """Файл, законный на 3.12+ и НЕзаконный на объявленной версии.

        Форма — ДОСЛОВНАЯ форма аварии 28.11 (перенос строки внутри `{...}`
        f-строки). Если объявленная версия её ПРИНИМАЕТ, звено не о чем —
        тогда исход `unmeasured` с названной причиной, а не ложное «зелено».
        """
        with tempfile.TemporaryDirectory() as td:
            tree = self._clone(td)
            member = tree / "spa_core" / "_c1359_member.py"
            member.write_text('x = 1\ns = f"{\n    x\n}"\n', encoding="utf-8")
            self.addCleanup(lambda: member.exists() and member.unlink())
            st, why = self._ask(tree)
        if st == "unmeasured":
            self.skipTest(f"предпосылка не обеспечена: {why}")
        self.assertEqual(st, "not_satisfied", why)
        self.assertIn("_c1359_member.py", why,
                      "проба не НАЗВАЛА найденный файл")

if __name__ == "__main__":
    unittest.main()
