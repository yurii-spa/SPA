"""ADR-1235 · перепись класса ADR-1225…1234 обязана отличать argv от СЛОВАРЯ меры.

Авария, по которой написана батарея (замер 2026-12-10, цикл #1401, чистый
`origin/main` `998f111df`). `shallow_clone_door_census` искал подкоманду истории
`ast.walk`-ом по ВСЕМУ поддереву аргументов зова, то есть отвечал на вопрос
«встречается ли слово где-нибудь внутри аргументов», а не «передаёт ли этот зов
такую подкоманду git». Строка

    next((t for t in tokens if t in MUTATORS or t in
          ("rev-parse", "show", "cat-file", "merge-base", "log", …)), door_sub)

в `scripts/python_git_ref_provenance.py` объявила этот файл НОСИТЕЛЕМ класса —
а он git не запускает тут вовсе: литерал стои́т СЛОВАРЁМ статического разбора.

**Ошибка шла в сторону НАХОДКИ, и это дороже тишины.** `subject` печатался 27
против истинных 26, а ложным носителем оказался ПРИБОР, которым гейт ADR-1112
судит КАЖДУЮ доставку (код 20): следующая сессия, выбирая работу «по читателю»,
пришла бы ставить шов способности клона в дверь доставки на выдуманной
предпосылке — ровно урок ADR-1180 «член бывает ЛОЖНЫМ, и ошибка в сторону
находки зовёт правку ВЕРНОГО кода».

Каждая проверка ниже — положительный контроль одной половины правки, и у каждой
есть ОБРАТНАЯ: мерка, которая просто перестала видеть сравнения, была бы
ослаблением (инв. #16), поэтому сцены доказывают и то, что argv по-прежнему
находится — включая контейнер, распаковку и понимание списка.
"""
# FROZEN-DATE-OK: injected-clock — дат в предмете нет вовсе: перепись статическая,
# разбирает AST и о свежести не судит ни одним зовом.
from __future__ import annotations

import ast
import importlib.util
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROBER = REPO_ROOT / "scripts" / "shallow_clone_door_census.py"


def _load():
    spec = importlib.util.spec_from_file_location("_sc_census_argv", PROBER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SC = _load()


def _inspect(tmp: Path, name: str, src: str) -> dict:
    p = tmp / name
    p.write_text(src, encoding="utf-8")
    return SC.inspect_file(p, name)


def _census(tmp: Path, files: dict[str, str], known=()) -> dict:
    root = tmp / "surface"
    root.mkdir(exist_ok=True)
    for name, src in files.items():
        (root / name).write_text(src, encoding="utf-8")
    return SC.run_census(tmp, ("surface",), known=known)


# ── сцена, воспроизводящая аварию дословно ──────────────────────────────────

VOCAB_NEXT = '''
MUTATORS = {"checkout"}


def subcommand(tokens, door_sub=None):
    return next((t for t in tokens if t in MUTATORS or t in
                 ("rev-parse", "show", "cat-file", "merge-base", "log",
                  "diff", "ls-tree", "rev-list")), door_sub)
'''

VOCAB_EQ = '''
import ast


def one_door(node):
    args = [a for a in node.args if isinstance(a, ast.Constant)]
    return any(a.value == "log" for a in args) and any(
        isinstance(a, ast.Constant) and a.value == "--raw" for a in node.args)
'''

ARGV_PLAIN = '''
import subprocess


def ahead(root, base):
    return subprocess.run(["git", "-C", root, "rev-list", "--count",
                           f"{base}..HEAD"], capture_output=True)
'''

ARGV_SPLAT = '''
import subprocess

BASE = ["git", "-C", "."]


def ancestor(a, b):
    return subprocess.run([*BASE, "merge-base", "--is-ancestor", a, b])
'''

# Понимание списка стои́т ВНУТРИ аргументов зова намеренно: собранный в локальную
# переменную argv перепись не видела и ДО правки (она разбирает ОДИН зов), и сцена
# на такой форме отвечала бы о давней границе прибора, а не о предмете ADR-1235.
ARGV_COMPREHENSION = '''
import subprocess


def ahead(root, flags):
    return subprocess.run(["git", "-C", root]
                          + [t for t in ("rev-list", "--count")]
                          + list(flags))
'''

NO_QUESTION = '''
import subprocess


def tip(root):
    return subprocess.run(["git", "-C", root, "ls-remote", "origin"])
'''

# Словарь СЛАБОЙ оси: `tag` живёт в WEAK_SUBCOMMANDS, и именно в этой форме он был
# найден на настоящей поверхности (`tests/test_dead_code_elimination.py`). Сцена
# нужна отдельно от строгой: мерка, спрашивающая словарь ТОЛЬКО строгой осью,
# молча вернула бы слабый словарь в вопросы.
VOCAB_WEAK = '''
def has_fixme(result):
    return any(t["tag"] == "FIXME" for t in result)
'''

# argv, переданный ИМЕНОВАННЫМ аргументом: `subprocess.run(args=[...])` — та же
# передача, и потеря `keywords` вывела бы такую форму из поверхности целиком.
ARGV_KEYWORD = '''
import subprocess


def ahead(root, base):
    return subprocess.run(args=["git", "-C", root, "rev-list", "--count", base])
'''


class ArgvVersusVocabulary(unittest.TestCase):
    """Литерал, стоящий СРАВНИВАЕМЫМ значением, — не вопрос к git."""

    def setUp(self):
        self.tmp = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))

    # ── половина 1: словарь НЕ является вопросом ────────────────────────────

    def test_the_real_incident_line_is_not_a_question(self):
        """Дословная форма из `python_git_ref_provenance.py` — не носитель."""
        info = _inspect(self.tmp, "vocab_next.py", VOCAB_NEXT)
        self.assertEqual(info["strict"], [], "словарь зачтён вопросом — авария 10.12")
        self.assertEqual(info["weak"], [])
        self.assertTrue(info["vocabulary"],
                        "литерал отброшен МОЛЧА: «посмотрели и это не вопрос» стало "
                        "неотличимо от «не посмотрели» (инв. #17)")
        self.assertTrue(any(v.startswith("merge-base:") for v in info["vocabulary"]),
                        info["vocabulary"])

    def test_equality_comparator_is_not_a_question(self):
        """`a.value == "log"` — сравнение, а не argv (второй измеренный сайт)."""
        info = _inspect(self.tmp, "vocab_eq.py", VOCAB_EQ)
        self.assertEqual(info["strict"], [])
        self.assertEqual(info["weak"], [])
        self.assertTrue(any(v.startswith("log") for v in info["vocabulary"]),
                        info["vocabulary"])

    def test_the_scene_discriminates_the_same_literal_in_argv(self):
        """ОБРАТНАЯ половина: та же подкоманда ЭЛЕМЕНТОМ argv — носитель.

        Без этой проверки сцена выше зеленела бы и на мере, которая перестала
        видеть `merge-base` вообще, то есть на ослаблении (инв. #16).
        """
        info = _inspect(self.tmp, "argv_plain.py", ARGV_PLAIN)
        self.assertTrue(any(s.startswith("rev-list:") for s in info["strict"]),
                        info["strict"])
        self.assertEqual(info["vocabulary"], [])

    # ── половина 2: argv по-прежнему находится во ВСЕХ формах ───────────────

    def test_splat_container_stays_argv(self):
        info = _inspect(self.tmp, "argv_splat.py", ARGV_SPLAT)
        self.assertTrue(any(s.startswith("merge-base:") for s in info["strict"]),
                        info["strict"])

    def test_comprehension_building_argv_stays_argv(self):
        """Граница УЗКАЯ: исключается сравнение, а НЕ спуск в понимание списка.

        Запрети спуск в генераторы целиком — и argv, собранный пониманием, ушёл бы
        в «вопроса нет»: ослабление под видом точности.
        """
        info = _inspect(self.tmp, "argv_comp.py", ARGV_COMPREHENSION)
        self.assertTrue(any(s.startswith("rev-list:") for s in info["strict"]),
                        info["strict"])

    def test_a_weak_subcommand_in_a_comparison_is_also_dropped(self):
        """Словарь слабой оси отбрасывается ТОЖЕ и называется."""
        info = _inspect(self.tmp, "vocab_weak.py", VOCAB_WEAK)
        self.assertEqual(info["strict"], [])
        self.assertEqual(info["weak"], [])
        self.assertTrue(any(v.startswith("tag:") for v in info["vocabulary"]),
                        info["vocabulary"])

    def test_argv_passed_as_a_keyword_is_still_argv(self):
        info = _inspect(self.tmp, "argv_kw.py", ARGV_KEYWORD)
        self.assertTrue(any(s.startswith("rev-list:") for s in info["strict"]),
                        info["strict"])

    def test_a_file_without_the_question_has_a_measured_empty_vocabulary(self):
        info = _inspect(self.tmp, "no_q.py", NO_QUESTION)
        self.assertEqual(info["strict"], [])
        self.assertEqual(info["vocabulary"], [])

    # ── единственная дверь литералов ────────────────────────────────────────

    def test_literals_is_a_thin_wrapper_over_the_single_door(self):
        """`_literals` обязан быть ПОЛОВИНОЙ `_split_literals`, а не своей копией.

        Разойдись они — часть переписи судила бы argv, часть всё поддерево, и
        вернулся бы предмет этого самого решения на новом месте.
        """
        tree = ast.parse(ARGV_PLAIN + VOCAB_NEXT)
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        self.assertTrue(calls)
        for call in calls:
            argv, vocab = SC._split_literals(call)
            self.assertEqual(SC._literals(call), argv)
            self.assertNotIn(None, (argv, vocab))

    def test_capability_claim_is_not_granted_by_a_comparison(self):
        """Способность СПРОШЕНА зовом, а не сравнением со строкой флага.

        **Сцена переписана после мутационного прогона #1401, и это была ДЫРА СЦЕНЫ,
        а не эквивалентность.** Первая редакция писала сравнение рядом с зовом
        (`bool(tok) and tok == "--is-shallow-repository"`), и литерал не попадал в
        аргументы НИ ОДНОГО зова — мутация «вернуть полный обход в
        `_capability_asked`» ПЕРЕЖИЛА все 15 проверок. Различает форму только
        сравнение ВНУТРИ аргументов зова: предпосылку пробы надо ставить там, где
        она держится.
        """
        claim = ('def f(tokens):\n'
                 '    return any(t == "--is-shallow-repository" for t in tokens)\n')
        self.assertEqual(_inspect(self.tmp, "claim_cmp.py", claim)["capability"], [])
        real = ('import subprocess\n\n\n'
                'def f(root):\n'
                '    return subprocess.run(["git", "-C", root,\n'
                '                           "--is-shallow-repository"])\n')
        self.assertEqual(_inspect(self.tmp, "claim_argv.py", real)["capability"],
                         ["--is-shallow-repository"])

    # ── перепись целиком: вердикт, вилка и ГОЛОС отброшенного ───────────────

    def test_vocabulary_only_file_is_not_a_subject_of_the_census(self):
        rep = _census(self.tmp, {"vocab_next.py": VOCAB_NEXT,
                                 "argv_plain.py": ARGV_PLAIN})
        states = {e["path"]: e["state"] for e in rep["entries"]}
        self.assertEqual(states["surface/vocab_next.py"], "no_question")
        self.assertEqual(states["surface/argv_plain.py"], "subject")
        self.assertEqual(rep["population"]["low"], 1,
                         "нижняя граница вилки выросла на ЛОЖНОГО носителя")

    def test_the_dropped_site_is_named_by_the_reader(self):
        rep = _census(self.tmp, {"vocab_next.py": VOCAB_NEXT})
        self.assertEqual(len(rep["vocabulary_dropped"]), 1, rep["vocabulary_dropped"])
        out = SC.render(rep)
        self.assertIn("СЛОВАРЬ меры", out)
        self.assertIn("vocab_next.py", out,
                      "отброшенный сайт не доходит до ГЛАЗ: отказ без читателя есть "
                      "тишина")

    def test_a_measured_zero_of_dropped_sites_says_so_out_loud(self):
        rep = _census(self.tmp, {"argv_plain.py": ARGV_PLAIN})
        self.assertEqual(rep["vocabulary_dropped"], [])
        self.assertIn("ИЗМЕРЕННЫЙ ноль", SC.render(rep))

    def test_a_known_member_seen_only_through_vocabulary_is_a_refusal(self):
        """Контроль САМОЙ правки: сузив мерку, нельзя потерять известного члена.

        Сцена подаёт объявленным членом файл, у которого вопрос ТОЛЬКО словарный,
        — перепись обязана ОТКАЗАТЬ (`Unmeasured`), а не ответить о классе.
        """
        with self.assertRaises(SC.Unmeasured) as ctx:
            _census(self.tmp, {"vocab_next.py": VOCAB_NEXT},
                    known=("surface/vocab_next.py",))
        self.assertIn("потеряла известного члена", str(ctx.exception))

    def test_the_four_declared_members_are_still_seen_on_the_real_tree(self):
        """И на НАСТОЯЩЕЙ поверхности правка не теряет ни одного из четырёх."""
        rep = SC.run_census(REPO_ROOT, ("scripts", "spa_core"))
        seen = {e["path"]: e["state"] for e in rep["entries"]}
        for member in SC.KNOWN_MEMBERS:
            if member in rep["known_absent"]:
                continue
            self.assertIn(seen.get(member), ("subject", "guarded"), member)


if __name__ == "__main__":
    unittest.main()
