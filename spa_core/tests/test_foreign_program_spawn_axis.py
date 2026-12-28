# -*- coding: utf-8 -*-
"""ЧУЖАЯ ПРОГРАММА СУДИТСЯ ПО ПЕРЕДАННОМУ, А НЕ ПО ИМЕНИ (ADR-1345).

Батарея — положительный контроль в ОБЕ стороны у каждого утверждения двери
``tree_index_cost_census.foreign_spawn_observe``. Проверка, никогда не видевшая
настоящей поломки, — украшение (`.claude/rules/deployment.md`, § «Проверка
сторожа сторожей»), поэтому у каждого рода здесь стои́т и сцена, его
ВЫЗЫВАЮЩАЯ, и сцена, его ОТРИЦАЮЩАЯ.

Предмет, ради которого дверь написана (замер 28.12, цикл #1529, умолчание
нагрузки соседа-прибора): **5** порождений у **3** дверей доставки уходили в
``unparsed`` ПО ОДНОМУ ЛИШЬ ИМЕНИ программы — `ref_provenance` → ``tar`` ×1,
`enforce_delivery_compiles` и `enforce_delivery_parses_under_declared_python`
→ ``python3.11`` ×2 каждая. Обе питоновы двери на осях ЧТЕНИЯ и ОБХОДА —
«ПОСТОЯННАЯ МЕЛОЧЬ», и держала их в ВИЛКЕ предмета 7…9 РОВНО эта немота.

Время здесь не предмет, pid тоже: ни одна сцена не спрашивает ни календарь, ни
живость процесса, ни сеть — argv подаётся СПИСКОМ, а переданная программа
СТРОКОЙ. Ни одного процесса батарея не порождает.
"""
from __future__ import annotations

import ast
import importlib.util
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_DOOR = _ROOT / "scripts" / "tree_index_cost_census.py"
_NEIGHBOUR = _ROOT / "scripts" / "origin_tip_read_census.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_C = _load(_DOOR, "_ticc_for_foreign_spawn")

#: Программа, которую ДОСТАВКА в самом деле передаёт интерпретатору 3.11
#: (замер 28.12 — снят СПИОНИВАНИЕМ `subprocess.Popen.__init__` на живых
#: дверях, а не переписан из кода): байты приезжают через `stdin`, операнда-
#: каталога у неё нет ни одного.
_REAL_COMPILE_PROGRAM = (
    "import base64,json,sys\n"
    "data=json.loads(sys.stdin.read())\n"
    "out={}\n"
    "for k,v in data.items():\n"
    "    try:\n"
    "        compile(base64.b64decode(v),k,'exec')\n"
    "        out[k]=None\n"
    "    except SyntaxError as e:\n"
    "        out[k]='%s: %s'%(type(e).__name__,e.msg)\n"
    "print(json.dumps(out))\n"
)

_REAL_VERSION_PROGRAM = (
    "import sys;print(sys.version_info[0],sys.version_info[1])")


class TarIsJudgedByItsFlags(unittest.TestCase):
    """``tar`` перечисляет АРХИВ, и ключ распаковки — предмет вопроса."""

    def test_unpacking_tar_enumerates(self):
        for flag in sorted(_C.UNPACKING_TAR_FLAGS):
            with self.subTest(flag=flag):
                kind, why = _C.foreign_spawn_observe(
                    ["tar", flag, "-C", "/tmp/shadow"])
                self.assertEqual("enum", kind, why)
                self.assertIn("архив", why)

    def test_the_unpacking_flags_are_declared_HERE_not_read_from_the_code(self):
        """ШИРИНА перечня судится ОБЪЯВЛЕНИЕМ батареи, а не зовом перечня.

        Сцена выше (`test_unpacking_tar_enumerates`) перебирает
        ``UNPACKING_TAR_FLAGS`` ИЗ КОДА, и этого НЕ ХВАТАЕТ: мутация, изъявшая
        `-t`, изымает вместе с ним и сцену — контроль ВАКУУМЕН и уничтожает сам
        себя (дословная находка ADR-1294). Это ИЗМЕРЕНО, а не предположено:
        мутационный прогон #1529 назвал M10 ВЫЖИВШЕЙ при 17 убитых, и дефект
        был У СЦЕНЫ. Перечень поэтому НАБРАН здесь, и равенство множеств
        краснеет в ОБЕ стороны — и на изъятии ключа, и на дописанном.
        """
        self.assertEqual(
            {"-x", "--extract", "--get", "-t", "--list"},
            set(_C.UNPACKING_TAR_FLAGS),
            "перечень ключей распаковки разошёлся с объявлением батареи")

    def test_the_enumerating_calls_are_declared_HERE_too(self):
        """Та же ВАКУУМНОСТЬ грозит и перечню перечисляющих зовов."""
        self.assertEqual(
            {"rglob", "glob", "iglob", "walk", "scandir", "listdir",
             "iterdir"},
            set(_C.CHILD_ENUM_CALLS),
            "перечень перечисляющих зовов разошёлся с объявлением батареи")

    def test_the_real_delivery_argv_is_the_scene(self):
        #: Дословный argv живой двери `ref_provenance` (замер 28.12).
        kind, why = _C.foreign_spawn_observe(
            ["tar", "-x", "-C", "/var/folders/x/T/refprov1112_x/shadow"])
        self.assertEqual("enum", kind, why)

    def test_tar_without_an_unpacking_flag_is_not_judged(self):
        """ОБРАТНАЯ половина: `tar`, который НЕ распаковывает, остаётся НЕМ.

        Объявить его точечным значило бы выдумать замер — ровно та ошибка «в
        сторону чисто», против которой написано всё семейство.
        """
        kind, why = _C.foreign_spawn_observe(
            ["tar", "-c", "-f", "/tmp/a.tar", "/tmp/dir"])
        self.assertEqual("unparsed", kind, why)
        self.assertIn("без ключа распаковки", why)

    def test_the_tar_family_is_named_not_guessed(self):
        for prog in ("tar", "gtar", "bsdtar"):
            with self.subTest(prog=prog):
                self.assertEqual(
                    "enum", _C.foreign_spawn_observe([prog, "-x"])[0])


class APythonChildIsJudgedByTheProgramItWasHanded(unittest.TestCase):
    """Род берётся у ТЕКСТА в argv, а не у имени интерпретатора."""

    def test_the_real_compile_program_is_point(self):
        kind, why = _C.foreign_spawn_observe(
            ["/Users/y/.local/bin/python3.11", "-c", _REAL_COMPILE_PROGRAM])
        self.assertEqual("point", kind, why)
        self.assertIn("перечисляющих зовов в ней НЕТ", why)

    def test_the_real_version_program_is_point(self):
        kind, why = _C.foreign_spawn_observe(
            ["/Users/y/.local/bin/python3.11", "-c", _REAL_VERSION_PROGRAM])
        self.assertEqual("point", kind, why)

    def test_a_handed_program_that_walks_the_tree_enumerates(self):
        """ОБРАТНАЯ половина, и она НЕСУЩАЯ.

        Форма «любой `python -c` точечен» отвергнута именно этой сценой:
        переданная программа вправе обойти дерево сама, и тогда зов
        перечисляет НЕ ХУЖЕ `git ls-tree`.
        """
        for call, text in (
                ("rglob", "import pathlib\n"
                          "list(pathlib.Path('.').rglob('*.py'))\n"),
                ("walk", "import os\nfor a,b,c in os.walk('.'):\n    pass\n"),
                ("listdir", "import os\nprint(os.listdir('.'))\n"),
                ("glob", "import glob\nprint(glob.glob('*.py'))\n"),
                ("scandir", "import os\nlist(os.scandir('.'))\n"),
                ("iterdir", "import pathlib\n"
                            "list(pathlib.Path('.').iterdir())\n"),
        ):
            with self.subTest(call=call):
                kind, why = _C.foreign_spawn_observe(["python3", "-c", text])
                self.assertEqual("enum", kind, why)
                self.assertIn(call, why)

    def test_both_call_forms_are_read_not_just_the_dotted_one(self):
        """`os.walk(...)` и голый `walk(...)` — ДВЕ формы зова, и обе предмет.

        Сцена нужна по построению: все остальные перечисляющие зовы батареи
        записаны ТОЧКОЙ (`os.walk`, `glob.glob`, `pathlib.Path(...).rglob`), и
        мера, читающая только `ast.Attribute`, прошла бы их все и ослепла
        РОВНО на импортированном имени. Обратная половина — ниже: имя из
        перечня, стоя́щее НЕ в позиции зова, находкой не является.
        """
        kind, why = _C.foreign_spawn_observe(
            ["python3", "-c", "from os import walk\nwalk('.')\n"])
        self.assertEqual("enum", kind, why)
        self.assertIn("walk", why)

    def test_a_bare_name_from_the_list_is_not_a_call(self):
        """ОБРАТНАЯ половина: упоминание имени зовом НЕ является."""
        kind, why = _C.foreign_spawn_observe(
            ["python3", "-c", "walk = 1\nprint('scandir', walk)\n"])
        self.assertEqual("point", kind, why)

    def test_a_handed_program_that_does_not_parse_is_unmeasured(self):
        kind, why = _C.foreign_spawn_observe(["python3", "-c", "def ("])
        self.assertEqual("unparsed", kind, why)
        self.assertIn("не разбирается", why)

    def test_a_python_without_minus_c_is_unmeasured(self):
        """`python -m pytest` переданной программы в argv не несёт.

        ⚠️ **ОЖИДАНИЕ ПЕРЕСТАВЛЕНО НАМЕРЕННО, #1531 (инв. #16, обе половины).**
        Проба требовала причину «без ключа `-c`» и была КРАСНА на чистом
        `origin/main` 57505916d (замер в дереве `c1531meas` с ИСХОДНЫМИ
        байтами). Красна она ВЕРНО по форме и НЕВЕРНО по предмету: ADR-1346
        (#1530) РЕШИЛ, что у каждого рода передачи причина СВОЯ, и общую
        ложную «судить нечего / без ключа `-c`» заменил на именующую род
        (`-c` — текст, `-m` — имя модуля, путь — имя файла). Предмет пробы
        («`-m` программы в argv не несёт ⇒ `unparsed`») не тронут; переставлен
        ТОЛЬКО названный повод, и переставлен В СТОРОНУ УСИЛЕНИЯ — требуется
        род, НАЗВАННЫЙ поимённо, плюс отсутствие прежней общей формулировки.
        Половина починки, оставившая чужое ожидание, — тот же класс, что
        `except <Имя>`, которого в модуле нет (ADR-1073, урок о приёмке).
        """
        kind, why = _C.foreign_spawn_observe(["python3", "-m", "pytest"])
        self.assertEqual("unparsed", kind, why)
        #: Причина обязана НАЗВАТЬ род передачи, а не отговориться общим «нечего».
        self.assertIn("`-m`", why)
        self.assertIn("другой род передачи", why)
        self.assertNotIn("без ключа `-c`", why)

    def test_the_first_minus_c_is_the_one_read(self):
        """Интерпретатор исполняет ПЕРВЫЙ `-c`; мера обязана читать ТОТ ЖЕ.

        Это ЗАМЕР у самого интерпретатора, а не догадка (28.12:
        `python3 -c 'print("FIRST ran")' -c 'print("SECOND ran")'` печатает
        РОВНО `FIRST ran`). Обе стороны подаются сценой, и они ПРОТИВОПОЛОЖНЫ:
        обход в ПЕРВОМ тексте есть находка, обход во ВТОРОМ — строка `sys.argv`,
        которую никто не исполнял.
        """
        walk = "import os\nos.walk('.')\n"
        self.assertEqual("enum", _C.foreign_spawn_observe(
            ["python3", "-c", walk, "-c", "pass"])[0])
        self.assertEqual("point", _C.foreign_spawn_observe(
            ["python3", "-c", "pass", "-c", walk])[0])

    def test_the_interpreter_name_is_recognised_by_shape(self):
        for prog in ("python", "python3", "python3.11", "python3.13",
                     "pythonw", "/usr/bin/python3.9"):
            with self.subTest(prog=prog):
                self.assertEqual(
                    "point",
                    _C.foreign_spawn_observe([prog, "-c", "pass"])[0], prog)

    def test_the_name_gates_how_the_operand_is_read(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ на то, зачем перечню имён вообще быть.

        `sh -c "ls"` тоже несёт `-c`, и текст `ls` РАЗБИРАЕТСЯ как Python
        (имя-выражение) — то есть «перечисляющих зовов нет» было бы ЛОЖНЫМ
        ответом о процессе, который перечисляет каталог. Имя программы ничего
        не решает о РОДЕ, но решает, КАК читать операнд.
        """
        self.assertIsNotNone(ast.parse("ls"), "сцена потеряла смысл: "
                                              "текст `ls` обязан разбираться")
        kind, why = _C.foreign_spawn_observe(["sh", "-c", "ls"])
        self.assertEqual("unparsed", kind, why)
        self.assertNotIn("перечисляющих зовов в ней НЕТ", why)


class TheThirdOutcomeSurvives(unittest.TestCase):
    """Сузилось НАСЕЛЕНИЕ `unparsed`, а не сам исход (инв. #17)."""

    def test_an_undeclared_program_is_still_unmeasured(self):
        for prog in ("curl", "rsync", "awk", "./whatever"):
            with self.subTest(prog=prog):
                kind, why = _C.foreign_spawn_observe([prog, "-x"])
                self.assertEqual("unparsed", kind, why)
                self.assertIn("не объявлена ни одним перечнем", why)

    def test_the_reason_names_what_IS_declared(self):
        _k, why = _C.foreign_spawn_observe(["curl", "https://example"])
        for named in ("git", "tar", "Python"):
            self.assertIn(named, why)

    def test_unparsed_still_turns_the_spawn_verdict_into_unmeasured(self):
        """Третий исход обязан по-прежнему ОСТАНАВЛИВАТЬ вердикт оси."""
        kind, why = _C.spawn_verdict_for(
            enum_full=0, enum_half=0, unparsed=1, pages_full=65,
            pages_half=33, min_enum=1, state="ok")
        self.assertEqual("unmeasured", kind)
        self.assertIn("НЕ РАЗОБРАНО", why)

    def test_zero_enumerating_calls_is_a_measurement_not_a_blank(self):
        """ЗАМЕР НУЛЯ и НЕ РАЗОБРАНО различимы у самой двери разбора."""
        calls, why = _C.enumerating_calls_in("pass")
        self.assertEqual([], calls)
        self.assertEqual("", why)
        calls, why = _C.enumerating_calls_in("def (")
        self.assertIsNone(calls, "битая программа обязана дать НЕ РАЗОБРАНО, "
                                 "а не пустой список")
        self.assertTrue(why)


class TheDoorIsTheOnlyOne(unittest.TestCase):
    """Своей копии правила у `spawn_observe` нет ни одной строки."""

    def test_spawn_observe_delegates_to_the_single_door(self):
        src = _DOOR.read_text(encoding="utf-8")
        tree = ast.parse(src)
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "spawn_observe")
        called = {c.func.id for c in ast.walk(fn)
                  if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        self.assertIn("foreign_spawn_observe", called,
                      "дверь обязана ЗВАТЬСЯ, а не повторяться")

    def test_spawn_observe_keeps_no_copy_of_the_foreign_rule(self):
        """Мерится AST: перечни чужой программы в её теле не упоминаются."""
        src = _DOOR.read_text(encoding="utf-8")
        fn = next(n for n in ast.walk(ast.parse(src))
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "spawn_observe")
        names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
        for forbidden in ("UNPACKING_TAR_FLAGS", "CHILD_ENUM_CALLS",
                          "_PYTHON_PROGRAM_RE"):
            self.assertNotIn(forbidden, names,
                             f"{forbidden} — вторая копия правила у соседа")

    def test_git_is_still_judged_by_the_neighbours_parser(self):
        """Делегирование `git` не тронуто: оба рода на месте."""
        nb = _load(_NEIGHBOUR, "_otc_for_foreign_spawn")
        self.assertEqual(
            ("enum", "git ls-tree"),
            _C.spawn_observe(["git", "ls-tree", "-r", "HEAD"],
                             nb._git_subcommand))
        self.assertEqual(
            ("point", "git rev-parse"),
            _C.spawn_observe(["git", "rev-parse", "HEAD"],
                             nb._git_subcommand))
        kind, why = _C.spawn_observe(["git", "bisect"], nb._git_subcommand)
        self.assertEqual("unparsed", kind, why)

    def test_a_foreign_program_reaches_the_door_through_spawn_observe(self):
        """ПРОВОДКА: род чужой программы доезжает до читателя оси."""
        nb = _load(_NEIGHBOUR, "_otc_wiring_for_foreign_spawn")
        self.assertEqual(
            "enum",
            _C.spawn_observe(["tar", "-x", "-C", "/tmp/s"],
                             nb._git_subcommand)[0])
        self.assertEqual(
            "point",
            _C.spawn_observe(["python3.11", "-c", _REAL_COMPILE_PROGRAM],
                             nb._git_subcommand)[0])

    def test_malformed_argv_is_still_refused_before_the_foreign_door(self):
        """Пустой и неперечислимый argv судятся ВЫШЕ — это не чужая программа."""
        nb = _load(_NEIGHBOUR, "_otc_argv_for_foreign_spawn")
        kind, why = _C.spawn_observe([], nb._git_subcommand)
        self.assertEqual("unparsed", kind)
        self.assertIn("пустой argv", why)
        kind, why = _C.spawn_observe(object(), nb._git_subcommand)
        self.assertEqual("unparsed", kind)
        self.assertIn("не перечислим", why)


if __name__ == "__main__":
    unittest.main()
