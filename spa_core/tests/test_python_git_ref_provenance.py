"""Сторож прибора ЗАКАЗА #583 (ADR-362): `origin/main` из python — кэш или сервер.

Каждый тест — положительный контроль: он воспроизводит форму, на которой прибор
УЖЕ ошибался или мог бы ошибиться молча. Проверка, никогда не видевшая настоящей
поломки, — украшение (`.claude/rules/deployment.md`).

Главный из них — :meth:`TestGating.test_shadowed_result_name_is_not_gated`.
Первая редакция прибора объявила `scripts/deploy_site_snapshot.py:120`
ДОКАЗАННО СВЕЖИМ, потому что искала `if <имя>.returncode` где угодно в функции.
Там результат `fetch` связан именем `r`, следующая строка ПЕРЕПРИСВАИВАЕТ `r`
результатом `show`, и проверка на 122-й судит о `show`. Код возврата фетча не
читает никто. Это `asked_not_gated`, выданное за `asked_and_gated`, — то есть
прибор врал в сторону «всё доказано» ровно на той ловушке, которую заказ назвал
заранее.
"""

from __future__ import annotations

import io
import json
import sys
import shutil
import tempfile
import unittest
import contextlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from python_git_ref_provenance import (          # noqa: E402
    census, subject_keys, main, ref_candidates, remote_ref, subcommand, DYN, unresolved_keys)

BASELINE = REPO / "scripts" / "python_git_ref_provenance_baseline.json"

#: Имя пробы, чей предмет — РЕАЛЬНОЕ дерево против замороженной базы.
SUBJECT_PROBE = "TestRatchet::test_real_tree_matches_the_frozen_baseline"


def derivative_note(out: str) -> str:
    """Почему красен контроль, чья ПРЕДПОСЫЛКА — зелёное реальное дерево.

    Замер 2026-11-17 (цикл #1184, выборка имён вилки CI по заказу G1033 п. 2):
    этот файл отдаёт в CI ЧЕТЫРЕ красных имени, а дефект под ними ОДИН — предмет
    храповика вырос на реальном дереве. Три из четырёх берут «реальное дерево
    сходится с базой» ПРЕДПОСЫЛКОЙ и потому красны ПО ПОСТРОЕНИЮ, пока предмет
    открыт; их `AssertionError: 0 != 3` не говорил об этом ничего, и читатель
    отчёта считал четыре дефекта вместо одного.

    Сообщение НЕ ослабляет вердикт (красный остаётся красным) — оно называет
    ПРОИСХОЖДЕНИЕ красноты, то есть отвечает на вопрос «сколько здесь дефектов».
    """
    tail = []
    for ln in out.splitlines():
        ln = ln.strip()
        if "ХРАПОВИК" in ln:
            # Перечень имён печатает проба ПРЕДМЕТА; здесь он только раздувал бы
            # отчёт CI, повторяя то же тридцать один раз на каждый производный
            # контроль. Читателю нужен СЧЁТ и ссылка на предмет.
            tail.append(ln.split(" — ")[0])
        elif "ОДНОВРЕМЕННО УШЛО" in ln:
            tail.append(ln.split(" — ")[0])
        elif "популяция предмета ПО ФАЙЛУ" in ln:
            tail.append(ln.split(": ")[0])
    return ("ПРЕДПОСЫЛКА НЕ ОБЕСПЕЧЕНА: контроль требует, чтобы РЕАЛЬНОЕ дерево "
            f"сходилось с базой, а оно не сходится — это тот же ОДИН дефект, что "
            f"у {SUBJECT_PROBE}, а не отдельный. "
            + (" | ".join(tail) if tail else "строки храповика в выводе нет"))


class Tree(unittest.TestCase):
    """Синтетическое дерево: ровно те формы, о которых идёт спор."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="c583_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def write(self, rel: str, body: str) -> Path:
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
        return p

    def rows(self, **files):
        for rel, body in files.items():
            self.write(rel.replace("__", "/") + ".py", body)
        return census(self.tmp)["rows"]

    def verdict(self, **files):
        rows = self.rows(**files)
        self.assertTrue(rows, "население пусто — форма не распознана вовсе")
        return rows[0]["verdict"]


HEAD = "import subprocess\n"


class TestGating(Tree):
    """Ось 1: прекращает ли ОТКАЗ спроса путь."""

    def test_shadowed_result_name_is_not_gated(self):
        """Имя результата ПЕРЕПРИСВОЕНО — проверка ниже судит о другом вызове.

        Ровно форма `scripts/deploy_site_snapshot.py` (строки 118/120/122), на
        которой прибор поймал сам себя. Тень имени тише, чем отсутствие
        проверки: проверка есть, она просто не про фетч."""
        self.assertEqual("asked_not_gated", self.verdict(m=HEAD + """
def look(path):
    r = subprocess.run(["git", "fetch", "-q", "origin", "main"],
                       capture_output=True)
    r = subprocess.run(["git", "show", "origin/main:x"], capture_output=True)
    if r.returncode != 0:
        return True
    return r.stdout
"""))

    def test_returncode_checked_before_rebind_is_gated(self):
        """Тот же текст, но проверка стои́т ДО переприсваивания — и это гейт.

        Обратная сторона теста выше: без неё починка могла бы просто перестать
        признавать гейты вовсе, и «предмет не растёт» означало бы «прибор ослеп»."""
        self.assertEqual("asked_and_gated", self.verdict(m=HEAD + """
def look(path):
    r = subprocess.run(["git", "fetch", "-q", "origin", "main"],
                       capture_output=True)
    if r.returncode != 0:
        return None
    r = subprocess.run(["git", "show", "origin/main:x"], capture_output=True)
    return r.stdout
"""))

    def test_unchecked_run_is_not_gated(self):
        """Результат не связан вовсе: при недоступной сети — тишина и кэш."""
        self.assertEqual("asked_not_gated", self.verdict(m=HEAD + """
def look():
    subprocess.run(["git", "fetch", "origin", "main"])
    return subprocess.run(["git", "log", "origin/main"], capture_output=True)
"""))

    def test_check_true_is_gated(self):
        self.assertEqual("asked_and_gated", self.verdict(m=HEAD + """
def look():
    subprocess.run(["git", "fetch", "origin", "main"], check=True)
    return subprocess.run(["git", "log", "origin/main"], capture_output=True)
"""))

    def test_check_output_raises_and_is_gated(self):
        self.assertEqual("asked_and_gated", self.verdict(m=HEAD + """
def look():
    subprocess.check_output(["git", "fetch", "origin", "main"])
    return subprocess.run(["git", "log", "origin/main"], capture_output=True)
"""))

    def test_checked_but_only_logged_is_not_gated(self):
        """Код возврата прочитан, но путь НЕ прерван — форма morning_work_digest."""
        self.assertEqual("asked_not_gated", self.verdict(m=HEAD + """
def look(unread):
    got = subprocess.run(["git", "fetch", "origin", "main"], capture_output=True)
    if got.returncode != 0:
        unread.append("fetch не прошёл")
    return subprocess.run(["git", "log", "origin/main"], capture_output=True)
"""))

    def test_no_updater_at_all_is_cache_only(self):
        self.assertEqual("cache_only", self.verdict(m=HEAD + """
def look():
    return subprocess.run(["git", "show", "origin/main:x"], capture_output=True)
"""))

    def test_ls_remote_is_not_an_updater(self):
        """`ls-remote` спрашивает сервер и НИЧЕГО не пишет — ссылку не освежает."""
        self.assertEqual("cache_only", self.verdict(m=HEAD + """
def look():
    subprocess.run(["git", "ls-remote", "origin", "main"], check=True)
    return subprocess.run(["git", "show", "origin/main:x"], capture_output=True)
"""))

    def test_fetch_of_another_branch_does_not_prove_this_ref(self):
        self.assertEqual("cache_only", self.verdict(m=HEAD + """
def look():
    subprocess.run(["git", "fetch", "origin", "release"], check=True)
    return subprocess.run(["git", "show", "origin/main:x"], capture_output=True)
"""))

    def test_fetch_inside_an_if_does_not_dominate(self):
        """Обновитель в теле ветвления исполнится не всегда — значит не господствует."""
        self.assertEqual("cache_only", self.verdict(m=HEAD + """
def look(net):
    if net:
        subprocess.run(["git", "fetch", "origin", "main"], check=True)
    return subprocess.run(["git", "show", "origin/main:x"], capture_output=True)
"""))


class TestCallGraph(Tree):
    """Господство считается по ГРАФУ ВЫЗОВОВ, а не по строкам."""

    def test_reader_above_the_fetch_by_lines_but_after_it_in_execution(self):
        """Ловушка №1 заказа; на ней ADR-361 поймал `code_sync_from_origin.sh`.

        Читатель стои́т ВЫШЕ обновителя по строкам и ПОЗЖЕ него по исполнению,
        потому что лежит в теле функции, зовомой после фетча."""
        self.assertEqual("asked_and_gated", self.verdict(m=HEAD + """
def read_it():
    return subprocess.run(["git", "show", "origin/main:x"], capture_output=True)


def main():
    subprocess.run(["git", "fetch", "origin", "main"], check=True)
    return read_it()
"""))

    def test_one_undominated_call_site_breaks_the_proof(self):
        """«Каждый зов господствуем» — значит КАЖДЫЙ, а не первый попавшийся."""
        self.assertEqual("cache_only", self.verdict(m=HEAD + """
def read_it():
    return subprocess.run(["git", "show", "origin/main:x"], capture_output=True)


def main():
    subprocess.run(["git", "fetch", "origin", "main"], check=True)
    return read_it()


def other():
    return read_it()
"""))


class TestDoors(Tree):
    """Дверь к git: в python зова с литералом почти нет."""

    def test_vararg_wrapper_is_a_door(self):
        """`def _git(cwd, *args)` — самая частая дверь дерева.

        Первая редакция брала параметры без `vararg` и ТЕРЯЛА
        `check_undelivered_work.py` и `adr_number.py` — двух крупнейших
        потребителей ссылки. Ошибка в сторону занижения населения."""
        rows = self.rows(m=HEAD + """
def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def look(root):
    return _git(root, "show", "origin/main:x")
""")
        self.assertEqual(1, len(rows))
        self.assertEqual("show", rows[0]["sub"])

    def test_argparse_default_reaches_the_call(self):
        """`ap.add_argument("--base", default=DEFAULT_BASE)` → `args.base`."""
        rows = self.rows(m=HEAD + """
import argparse
DEFAULT_BASE = "origin/main"


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=DEFAULT_BASE)
    args = ap.parse_args()
    return _git(".", "show", args.base + ":x")
""")
        self.assertEqual(1, len(rows), "умолчание argparse не доехало до зова")

    def test_attribute_of_a_random_object_is_not_a_namespace(self):
        """Разрешается только имя, ЗАМЕРЕННО связанное с `parse_args()`."""
        self.assertEqual([], self.rows(m=HEAD + """
import argparse


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def main(cfg):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    return _git(".", "show", cfg.base + ":x")
"""))

    def test_injected_door_parameter(self):
        """`def f(root, git=_git)` — дверь видна только в СИГНАТУРЕ."""
        rows = self.rows(m=HEAD + """
def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def look(root, base_ref="origin/main", git=_git):
    return git(root, "show", f"{base_ref}:INDEX.md")
""")
        self.assertEqual(1, len(rows))

    def test_imported_door_from_a_sibling_module(self):
        """`from check_undelivered_work import _git` — форма `adr_number.py`."""
        rows = self.rows(
            lib=HEAD + """
def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)
""",
            user="""
from lib import _git


def look(root, base_ref="origin/main", git=_git):
    return git(root, "show", f"{base_ref}:INDEX.md")
""")
        self.assertEqual(1, len(rows))
        self.assertEqual("user.py", rows[0]["file"])

    def test_param_value_inherited_from_the_caller(self):
        """Параметр БЕЗ умолчания: значение приезжает от вызывающего.

        Форма `adr_number._origin_index(root, base_ref, git=_git)`. Без этого
        прохода чтение реестра ADR — того самого, который решает, занят ли номер
        решения на origin, — терялось целиком."""
        rows = self.rows(m=HEAD + """
DEFAULT_BASE = "origin/main"


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def _origin_index(root, base_ref, git=_git):
    return git(root, "show", f"{base_ref}:INDEX.md")


def taken(root, base_ref=DEFAULT_BASE):
    return _origin_index(root, base_ref)
""")
        self.assertEqual(1, len(rows))
        self.assertEqual("show", rows[0]["sub"])

    def test_disagreeing_callers_leave_the_name_unbound(self):
        """Разные вызывающие передают разное ⇒ не связывать, а не угадывать."""
        self.assertEqual([], self.rows(m=HEAD + """
def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def read(root, base_ref):
    return _git(root, "show", f"{base_ref}:INDEX.md")


def a(root):
    return read(root, "origin/main")


def b(root):
    return read(root, "HEAD")
"""))

    def test_wrapper_call_site_is_not_counted_twice(self):
        """Обёртка над дверью лишь передаёт ссылку вниз — это ТО ЖЕ чтение."""
        rep = census(self.tmp) if False else None
        for rel, body in {"m.py": HEAD + """
def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def inner(root, base_ref="origin/main"):
    return _git(root, "show", f"{base_ref}:x")


def outer(root):
    return inner(root, "origin/main")


def outermost(root):
    return outer(root)
"""}.items():
            self.write(rel, body)
        rep = census(self.tmp)
        self.assertEqual(1, len(rep["rows"]), "одно чтение посчитано дважды")
        self.assertGreaterEqual(len(rep["outer"]), 1,
                                "внешние обёртки обязаны быть СОСЧИТАНЫ, а не "
                                "выброшены молча")

    def test_unresolvable_argument_mapping_is_unmeasured_not_clean(self):
        """`**kwargs` у зова двери: третий исход, а не тишина."""
        rows = self.rows(m=HEAD + """
def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def look(root, **kw):
    return _git(*kw["argv"])
""")
        self.assertEqual(["unmeasured"], [r["verdict"] for r in rows])


class TestRefShapes(Tree):
    """Что считается remote-tracking ссылкой, а что нет."""

    def test_a_path_with_a_slash_is_not_a_ref(self):
        self.assertIsNone(remote_ref("docs/STATE.md", {"origin"}))

    def test_unknown_remote_name_is_not_a_ref(self):
        self.assertIsNone(remote_ref("somebody/main", {"origin"}))

    def test_refs_remotes_form_needs_no_remote_list(self):
        self.assertEqual(("weird", "main"),
                         remote_ref("refs/remotes/weird/main", set()))

    def test_rev_path_and_range_forms(self):
        self.assertIn("origin/main", ref_candidates("origin/main:docs/X.md"))
        self.assertIn("origin/main", ref_candidates("HEAD..origin/main"))

    def test_subcommand_skips_dash_c_argument(self):
        """`-C <путь>` съедает следующий токен — иначе путь станет подкомандой."""
        self.assertEqual("show", subcommand(["git", "-C", "/tmp/x", "show"]))

    def test_mutating_is_tri_state(self):
        """Неразрешённая подкоманда — НЕ «не мутирует» (инвариант #17)."""
        rows = self.rows(m=HEAD + """
def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)


def look(root, sub, base_ref="origin/main"):
    return _git(root, sub, base_ref)
""")
        self.assertEqual(1, len(rows))
        self.assertIsNone(rows[0]["mutating"])


class TestRatchet(unittest.TestCase):
    """Храповик и три исхода CLI."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="c583r_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    @staticmethod
    def run_main(argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_real_tree_matches_the_frozen_baseline(self):
        rc, out, err = self.run_main(["--root", str(REPO), "--json",
                                      "--baseline", str(BASELINE)])
        self.assertEqual(0, rc, err)

    def test_missing_baseline_is_unmeasured_not_clean(self):
        rc, out, err = self.run_main(["--root", str(REPO), "--json",
                                      "--baseline", str(self.tmp / "нет.json")])
        self.assertEqual(2, rc)
        self.assertIn("НЕ ИЗМЕРЕНО", out + err)

    def test_empty_baseline_names_every_subject_call(self):
        empty = self.tmp / "empty.json"
        # Схема ОБЯЗАТЕЛЬНА (v2): без неё прибор верно отвечает НЕ ИЗМЕРЕНО, а не
        # «храповик вырос» — сравнение по разным осям личности невыразимо.
        import python_git_ref_provenance as P
        empty.write_text(json.dumps({"schema": P.BASELINE_SCHEMA, "subject": []}),
                         encoding="utf-8")
        rc, out, err = self.run_main(["--root", str(REPO), "--json",
                                      "--baseline", str(empty)])
        self.assertEqual(3, rc)
        self.assertIn("ХРАПОВИК", out + err)

    def test_tree_without_python_refuses_loudly(self):
        """Нечего мерить ⇒ код 2 с причиной, а не «чисто»."""
        (self.tmp / "пусто").mkdir()
        rc, out, err = self.run_main(["--root", str(self.tmp), "--json"])
        self.assertEqual(2, rc)
        self.assertIn("НЕ ИЗМЕРЕНО", out + err)

    def test_a_new_ungated_reader_grows_the_subject(self):
        """Положительный контроль храповика: новый зов обязан покраснить."""
        copy = self.tmp / "repo"
        (copy / "scripts").mkdir(parents=True)
        shutil.copy(REPO / "scripts" / "python_git_ref_provenance.py",
                    copy / "scripts")
        (copy / "новый.py").write_text(
            "import subprocess\n"
            "def look():\n"
            "    return subprocess.run(['git', 'show', 'origin/main:x'])\n",
            encoding="utf-8")
        rc, out, err = self.run_main(["--root", str(copy), "--json",
                                      "--baseline", str(BASELINE)])
        self.assertEqual(3, rc)
        self.assertIn("новый.py", out + err)

    def test_json_is_exactly_one_document(self):
        """`--json` печатает РОВНО один документ; человеческие строки — в stderr."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            main(["--root", str(REPO), "--json", "--baseline", str(BASELINE)])
        json.loads(out.getvalue())          # упадёт, если документов два

    def test_subject_is_the_freshness_axis_only(self):
        """Ось ЛИЧНОСТИ в предмет храповика НЕ входит — как в ADR-361.

        Личность находки с 21.09 семантическая (`файл::функция::подкоманда:ссылка`),
        поэтому ожидание записано в ней; ось `basis` по-прежнему не участвует.
        """
        rows = [{"file": "a.py", "line": 1, "func": "f", "sub": "diff",
                 "ref": "origin/main", "verdict": "asked_and_gated",
                 "basis": "by_config"},
                {"file": "b.py", "line": 2, "func": "g", "sub": "show",
                 "ref": "origin/main", "verdict": "cache_only",
                 "basis": "by_url"}]
        self.assertEqual(["b.py::g::show:origin/main"], subject_keys(rows))

    # ── четыре требования к семантической личности (решение ARB §1B) ──────────
    def _row(self, line, func="_acquire", sub="diff", ref="origin/main",
             verdict="cache_only", file="scripts/check_owner_gate.py"):
        return {"file": file, "line": line, "func": func, "sub": sub,
                "ref": ref, "verdict": verdict, "basis": "by_config"}

    def test_the_same_call_moved_by_lines_keeps_its_identity(self):
        """Главный контроль миграции: посторонний сдвиг строк НЕ рождает находку.

        Воспроизводит настоящую аварию 21.09: база несла :238 и :244, прибор нашёл
        :242 и :248, и прежний храповик объявил рост предмета на два зова, хотя
        новых зовов не появилось.
        """
        before = subject_keys([self._row(238), self._row(244, sub="show")])
        after = subject_keys([self._row(242), self._row(248, sub="show")])
        self.assertEqual(before, after, "сдвиг строк изменил личность находки")

    def test_a_new_semantic_call_gets_a_new_identity(self):
        old = subject_keys([self._row(242)])
        new = subject_keys([self._row(242), self._row(300, func="_other")])
        self.assertEqual(len(new) - len(old), 1)
        self.assertNotIn("scripts/check_owner_gate.py::_other::diff:origin/main", old)

    def test_a_deleted_call_disappears(self):
        self.assertEqual([], subject_keys([]))

    def test_changed_call_purpose_changes_the_identity(self):
        """`diff` и `show` — разные назначения, значит разные личности."""
        a = subject_keys([self._row(242, sub="diff")])
        b = subject_keys([self._row(242, sub="show")])
        self.assertNotEqual(a, b)

    def test_unresolved_calls_are_a_third_outcome_not_the_subject(self):
        """Неразобранный зов не «безопасен» и не «читает кэш» — он НЕ ИЗМЕРЕН."""
        rows = [self._row(192, func="drift", sub=None, ref=None,
                          verdict="unmeasured", file="s.py"),
                self._row(193, func="drift", sub=None, ref=None,
                          verdict="unmeasured", file="s.py")]
        self.assertEqual([], subject_keys(rows), "неразобранное попало в предмет")
        self.assertEqual(2, len(unresolved_keys(rows)),
                         "три соседних зова слиплись бы в одну личность без номера")

    def test_a_baseline_without_the_schema_is_unmeasured_not_clean(self):
        """Старая база (адреса строк) обязана давать НЕ ИЗМЕРЕНО, а не вердикт."""
        old = self.tmp / "v1.json"
        old.write_text(json.dumps({"subject": ["scripts/x.py:1"]}), encoding="utf-8")
        rc, out, err = self.run_main(["--root", str(REPO), "--json",
                                      "--baseline", str(old)])
        self.assertEqual(2, rc)
        self.assertIn("НЕ ИЗМЕРЕНО", out + err)

    def test_prescreen_does_not_change_the_answer(self):
        """Отбор модулей — ради времени, а не ради сокрытия.

        Контроль на оптимизацию: прибор отбрасывает модуль, в тексте которого нет
        ни `git`, ни `origin`. Если такой модуль всё же мог бы нести чтение,
        «быстрее» означало бы «меряем меньше и молчим об этом»."""
        import python_git_ref_provenance as P
        rep = P.census(REPO)
        self.assertGreater(rep["screened_out"], 0)
        for m in rep.get("rows", []):
            src = (REPO / m["file"]).read_text(encoding="utf-8", errors="replace")
            self.assertTrue(any(w in src for w in P.PRESCREEN),
                            f"{m['file']} прошёл бы отбор мимо")


class StarInTheTailDoesNotBlindTheHead(Tree):
    """Распаковка в ХВОСТЕ зова не делает неизвестной его ГОЛОВУ (ADR-1050).

    Замер цикла #1188 на живом дереве: из пятнадцати зовов «НЕ ИЗМЕРЕНО»
    прежняя редакция :func:`_param_map` отдавала ``None`` на ПЕРВОЙ же
    распаковке и теряла ВСЕ аргументы зова — включая те, что стоят ДО звезды и
    чья позиция определена однозначно. Два из них несли remote-tracking ссылку
    именно там (`scripts/check_undelivered_work.py::owner_work_last_touch` —
    ``git(root, "rev-list", …, f"{base_ref}..{ref}", "--", *owner_work)`` и
    `scripts/reap_stale_worktrees.py::archive` — ``git(wt, …, "diff", base_ref,
    "--", *rels)``), то есть прибор молчал о зовах, вердикт которых мог вынести.

    Каждый тест ниже — положительный контроль: он краснеет, если вернуть прежнее
    поведение, и краснеет, если «починить» его слишком широко (fail-OPEN).
    """

    #: Дверь дерева: `*args` втекает в argv — самая частая форма.
    DOOR = HEAD + """
def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)
"""

    def test_ref_before_the_star_is_measured_not_shrugged_at(self):
        """Форма `check_undelivered_work.py`: ссылка ДО распаковки ⇒ ВЕРДИКТ.

        Это тот зов, о котором прибор молчал. Красный здесь = откат ADR-1050."""
        rows = self.rows(m=self.DOOR + """
def look(root, base_ref="origin/main", ref="HEAD", paths=()):
    return git(root, "rev-list", "--max-count=1", f"{base_ref}..{ref}",
               "--", *paths)
""")
        self.assertEqual(1, len(rows), "зов со ссылкой в голове снова потерян")
        self.assertEqual("rev-list", rows[0]["sub"])
        self.assertEqual("origin/main", rows[0]["ref"])
        self.assertNotEqual("unmeasured", rows[0]["verdict"],
                            "ссылка найдена, а вердикт всё ещё не вынесен")

    def test_a_ref_that_could_only_live_in_the_tail_stays_unmeasured(self):
        """Fail-CLOSED НЕ ослаблен: в голове ссылки нет ⇒ НЕ ИЗМЕРЕНО.

        Обратная сторона той же правки. Объявить такой зов «не читателем»
        значило бы выдать незнание за чистоту: ссылка могла приехать
        распаковкой."""
        rows = self.rows(m=self.DOOR + """
def look(root, rest=()):
    return git(root, *rest)
""")
        self.assertEqual(1, len(rows))
        self.assertEqual("unmeasured", rows[0]["verdict"])
        self.assertIsNone(rows[0]["ref"])

    def test_the_reason_names_which_unpacking_and_from_which_position(self):
        """Причина называет ИМЯ распаковки и позицию, а не «*args или **kwargs».

        Прежняя строка была одна на все формы, и читатель отчёта не мог узнать,
        чинить ли ему вызов или дверь."""
        rows = self.rows(m=self.DOOR + """
def look(root, tail=()):
    return git(root, "show", *tail)
""")
        self.assertEqual(1, len(rows))
        why = rows[0]["why"]
        self.assertIn("*tail", why, f"распаковка не названа по имени: {why!r}")
        self.assertIn("позиции 2", why, f"позиция не названа: {why!r}")

    def test_both_causes_are_named_when_both_hold(self):
        """ДВЕ причины — пробел хвоста И неразрешённое значение в голове.

        Форма `scripts/cartographer/snapshot.py:192`: `sha` приходит из
        `a or f(...)` (не разрешается), а хвост распакован. Назвать одну из двух
        значило бы предложить чинить не ту половину (урок ADR-1045)."""
        rows = self.rows(m=self.DOOR + """
def resolve(root):
    return None


def look(root, sha=None, paths=()):
    sha = sha or resolve(root)
    return git(root, "ls-tree", "-r", sha, "--", *paths)
""")
        self.assertEqual(1, len(rows))
        why = rows[0]["why"]
        self.assertIn("*paths", why)
        self.assertIn("причин ДВЕ", why, f"вторая причина не названа: {why!r}")

    def test_a_fully_mapped_call_without_a_ref_is_not_in_the_population(self):
        """Третий исход отличим от двух: сопоставлено ВСЁ, ссылки нет ⇒ не зов.

        Без этого контроля «починка» могла бы объявить unmeasured ЛЮБОЙ зов
        двери, и население прибора раздулось бы шумом."""
        self.assertEqual([], self.rows(m=self.DOOR + """
def look(root):
    return git(root, "status", "--porcelain")
"""))

    def test_named_keywords_survive_a_double_star(self):
        """`**kw` не уносит с собой ЯВНО названные именованные аргументы."""
        rows = self.rows(m=self.DOOR + """
def door(cwd, ref="HEAD", **kw):
    return subprocess.run(["git", "-C", str(cwd), "show", ref],
                          capture_output=True, **kw)


def look(root, extra=None):
    return door(root, ref="origin/main", **(extra or {}))
""")
        self.assertEqual(1, len(rows))
        self.assertEqual("origin/main", rows[0]["ref"],
                         "названный аргумент потерян вместе с **kw")

    def test_the_head_is_mapped_by_position_not_by_order_of_appearance(self):
        """Голова сопоставляется ПОЗИЦИЕЙ, и значение едет в ТОТ параметр.

        Контроль на мерку самого сопоставления: если бы прибор связывал
        аргументы по порядку ПОЯВЛЕНИЯ в теле (а не по позиции), ссылка попала
        бы не в тот параметр и зов вышел бы из населения молча.

        Счёт строк здесь НЕ утверждается, и это измерено, а не осторожность:
        дверь с ТОЧНО наследуемыми параметрами даёт ДВЕ строки на одно чтение
        (своя строка `subprocess` внутри двери + зов двери снаружи) — поведение
        ПРЕД-СУЩЕСТВУЮЩЕЕ, воспроизведено на нетронутой редакции прибора
        (`HEAD:scripts/python_git_ref_provenance.py`, зов БЕЗ звезды: 2 строки).
        На живом дереве правка ADR-1050 новых двойников НЕ создала — `reads` 88
        до и 88 после. Класс назван вслух карточкой, а не замазан этим тестом."""
        # Сцена РАЗЛИЧАЮЩАЯ, и это измерено мутацией: у двери есть первый
        # параметр, который в argv НЕ втекает (`tag`). При сопоставлении «всё в
        # первый параметр» ссылка уехала бы в `tag`, тот не прошёл бы фильтр
        # `door["params"]`, и зов вышел бы в НЕ ИЗМЕРЕНО. С дверью, чей первый
        # параметр втекает в argv (`cwd` у `git(cwd, *args)`), мутация
        # «сопоставление по порядку» ВЫЖИВАЕТ: вердикт не меняется, потому что
        # токены собираются всё равно. Первая редакция этого теста так и была
        # написана — и мутация её пережила.
        rows = self.rows(m=HEAD + """
def door(tag, cwd, sub, ref, *rest):
    return subprocess.run(["git", "-C", str(cwd), sub, ref, *rest],
                          capture_output=True)


def look(root, paths=()):
    return door("audit", root, "show", "origin/main:docs/STATE.md", *paths)
""")
        outside = [r for r in rows if r["func"] == "look"]
        self.assertEqual(1, len(outside), f"зов двери снаружи потерян: {rows!r}")
        self.assertEqual("show", outside[0]["sub"])
        self.assertEqual("origin/main", outside[0]["ref"])
        self.assertNotEqual("unmeasured", outside[0]["verdict"])


if __name__ == "__main__":
    unittest.main()

class RegistryGovernance(unittest.TestCase):
    """Разделы базы С ПРИЧИНОЙ не являются автоматическим сливом.

    Замер 2026-09-21 (проверка реестра ARB §2б): прибор читал только КЛЮЧИ
    словарей `admitted_after_migration` и `unresolved` и принимал запись с ПУСТОЙ
    причиной молча — то есть любую новую находку можно было «принять», ничего не
    объяснив. Причина не достраивается и не выводится: пустая причина неотличима
    от недосмотра, поэтому исход — НЕ ИЗМЕРЕНО (код 2), а не вердикт.
    """

    def setUp(self):
        import python_git_ref_provenance as P
        self.P = P
        self.tmp = Path(tempfile.mkdtemp(prefix="reg-gov-"))
        self.real = json.loads(BASELINE.read_text(encoding="utf-8"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, doc):
        b = self.tmp / "b.json"
        b.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = self.P.main(["--root", str(REPO), "--json", "--baseline", str(b)])
        return rc, buf.getvalue()

    def test_an_intact_baseline_passes(self):
        """Положительный контроль: без него все отказы ниже истинны по построению."""
        rc, out = self._run(self.real)
        self.assertEqual(0, rc, derivative_note(out))

    def test_an_empty_admitted_reason_is_unmeasured_not_pass(self):
        doc = json.loads(json.dumps(self.real))
        doc["admitted_after_migration"]["scripts/fake.py::f::diff:origin/main"] = ""
        rc, out = self._run(doc)
        self.assertEqual(2, rc, "пустая причина принята как вердикт")
        self.assertIn("без названной причины", out)
        self.assertIn("scripts/fake.py::f::diff:origin/main", out)

    def test_an_empty_unresolved_reason_is_unmeasured_not_pass(self):
        doc = json.loads(json.dumps(self.real))
        doc["unresolved"]["scripts/fake.py::g::show:origin/main"] = "   "
        rc, out = self._run(doc)
        self.assertEqual(2, rc, "причина из пробелов принята как вердикт")
        self.assertIn("без названной причины", out)

    def test_a_non_string_reason_is_unmeasured_not_pass(self):
        doc = json.loads(json.dumps(self.real))
        doc["unresolved"]["scripts/fake.py::h::show:origin/main"] = None
        rc, _ = self._run(doc)
        self.assertEqual(2, rc)

    def test_the_instrument_never_writes_the_baseline(self):
        """Слива нет ПО ПОСТРОЕНИЮ: прибор базу только читает."""
        src = (REPO / "scripts" / "python_git_ref_provenance.py").read_text(encoding="utf-8")
        self.assertNotIn("--write", src)
        for bad in ("baseline.write_text", "bp.write_text"):
            self.assertNotIn(bad, src)


class RegistryReactsToTheCensus(unittest.TestCase):
    """Реагирует ли РЕЕСТР на новую личность — независимо от полноты цензуса.

    Вопрос узкий и потому отвечаемый: если цензус выдал новую НЕРАЗОБРАННУЮ
    личность, краснеет ли храповик и названа ли она. Цензус подменяется, потому
    что его полнота — отдельный предмет (см. запись о слепом пятне динамического
    argv), и проверять реестр через неё значило бы мерить два свойства одной
    пробой.
    """

    def setUp(self):
        import python_git_ref_provenance as P
        self.P = P
        self.real_census = P.census

    def tearDown(self):
        self.P.census = self.real_census

    def _run_with(self, extra=(), drop=()):
        real = self.real_census
        def fake(root):
            rep = real(root)
            rows = [r for r in rep["rows"] if self.P.semantic_key(r) not in drop]
            rep = dict(rep)
            rep["rows"] = rows + list(extra)
            return rep
        self.P.census = fake
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = self.P.main(["--root", str(REPO), "--json", "--baseline", str(BASELINE)])
        return rc, buf.getvalue()

    _NEW = {"file": "scripts/synthetic_probe.py", "line": 1, "func": "reader",
            "sub": None, "ref": None, "verdict": "unmeasured", "basis": "by_var",
            "mutating": False, "why": "синтетическая строка цензуса"}

    def test_a_new_unresolved_identity_turns_the_ratchet_red_and_is_named(self):
        rc, out = self._run_with(extra=[self._NEW])
        self.assertEqual(3, rc, "новая неразобранная личность не покраснила храповик")
        self.assertIn("scripts/synthetic_probe.py::reader::None:None#1", out)

    def test_removing_an_unresolved_identity_reduces_the_debt(self):
        frozen = json.loads(BASELINE.read_text(encoding="utf-8"))
        first = sorted(frozen.get("unresolved") or {})[0].rsplit("#", 1)[0]
        rc, out = self._run_with(drop={first})
        self.assertEqual(0, rc, derivative_note(out))
        self.assertIn("сократил", out, "сокращение долга не объявлено")

    def test_the_unchanged_census_is_green(self):
        """Контроль: обе сцены выше меняют вердикт, а не воспроизводят общий фон."""
        rc, out = self._run_with()
        self.assertEqual(0, rc, derivative_note(out))


class BothSidesOfTheDifferenceAreNamed(unittest.TestCase):
    """Красный ответ храповика обязан называть ОБЕ стороны разницы.

    Замер 2026-11-17 (цикл #1184, выборка имён вилки CI по заказу G1033 п. 2):
    на росте прибор возвращал 3 ДО того, как вообще вычислял ушедшие личности,
    поэтому строка «предмет ВЫРОС на N» была по построению неотличима от
    «N личностей ПЕРЕЕХАЛО» — переименована функция, выделена обёртка,
    разобралась подкоманда. На этой самой мерке прибор уже ошибался: запись
    `_migration` в его собственной базе рассказывает, как храповик объявил рост
    на ДВА зова, которых не появилось (правка выше по файлу сдвинула два
    существующих на +4 строки), и доказательством тогда послужила популяция
    предмета ПО ФАЙЛУ — добытая РУКАМИ, потому что прибор её не печатает.

    Сцены синтетические НАМЕРЕННО: реальное дерево сегодня красно ростом на 31,
    и мерить на нём «различает ли прибор перенос» значило бы мерить два свойства
    одной пробой. Вердикт (код 3) ни одна проба ниже не ослабляет — спор идёт о
    том, ЧТО ответ говорит читателю, а не о том, красен он или зелен.
    """

    def setUp(self):
        import python_git_ref_provenance as P
        self.P = P
        self.real_census = P.census
        self.tmp = Path(tempfile.mkdtemp(prefix="c1184-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.addCleanup(setattr, P, "census", self.real_census)

    @staticmethod
    def _row(file, func, sub="show", ref="origin/main", line=10):
        return {"file": file, "line": line, "func": func, "sub": sub, "ref": ref,
                "verdict": "cache_only", "basis": "by_config", "mutating": False,
                "why": "синтетическая строка сцены"}

    def _scene(self, rows):
        """Цензус подменяется ЦЕЛИКОМ: о реальном дереве сцена не спрашивает."""
        def fake(root):
            return {"root": str(root), "files": len(rows), "remotes": ["origin"],
                    "modules": len(rows), "screened_out": 0, "doors": len(rows),
                    "invocations": len(rows), "outer": [], "updaters": 0,
                    "rows": list(rows), "unread": []}
        self.P.census = fake

    def _run(self, baseline_doc):
        b = self.tmp / "b.json"
        b.write_text(json.dumps(baseline_doc, ensure_ascii=False), encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = self.P.main(["--root", str(self.tmp), "--baseline", str(b)])
        return rc, buf.getvalue()

    def _baseline(self, keys):
        return {"schema": self.P.BASELINE_SCHEMA, "subject": sorted(keys),
                "admitted_after_migration": {}, "unresolved": {}}

    def test_a_migration_is_not_read_as_growth(self):
        """ПЕРЕНОС личности: пришло столько же, сколько ушло, популяция та же.

        Форма аварии `_migration` один в один: зовы те же, изменилось ИМЯ
        функции. Прежняя редакция печатала только «ВЫРОС на 1» — то есть ровно
        то же, что на настоящем росте.
        """
        self._scene([self._row("scripts/a.py", "look_v2")])
        rc, out = self._run(self._baseline(["scripts/a.py::look::show:origin/main"]))
        self.assertEqual(3, rc, "красный вердикт ослаблен — спор был не о нём")
        self.assertIn("ОДНОВРЕМЕННО УШЛО: 1", out)
        self.assertIn("scripts/a.py::look::show:origin/main", out,
                      "ушедшая личность не названа — читатель не отличит перенос")
        self.assertIn("не изменилась НИ У ОДНОГО", out,
                      "популяция по файлу не названа, а она и есть решающая мерка")

    def test_real_growth_says_that_nothing_left(self):
        """НАСТОЯЩИЙ рост: ушло НОЛЬ, и ноль ПЕЧАТАЕТСЯ.

        Молчание про вторую сторону неотличимо от «не считали» (инв. #17), и
        именно поэтому ноль здесь произносится вслух.
        """
        self._scene([self._row("scripts/a.py", "look"),
                     self._row("scripts/b.py", "look", line=20)])
        rc, out = self._run(self._baseline(["scripts/a.py::look::show:origin/main"]))
        self.assertEqual(3, rc)
        self.assertIn("ОДНОВРЕМЕННО УШЛО: 0", out)
        self.assertIn("scripts/b.py 0→1", out,
                      "рост популяции файла не назван")
        self.assertNotIn("не изменилась НИ У ОДНОГО", out,
                         "настоящий рост объявлен переносом")

    def test_the_migration_warning_fires_only_when_the_counts_match(self):
        """Контроль предупреждения: при 2 пришедших и 1 ушедшей — не «перенос»."""
        self._scene([self._row("scripts/a.py", "look_v2"),
                     self._row("scripts/c.py", "look", line=30)])
        rc, out = self._run(self._baseline(["scripts/a.py::look::show:origin/main"]))
        self.assertEqual(3, rc)
        self.assertIn("ОДНОВРЕМЕННО УШЛО: 1", out)
        self.assertNotIn("может быть ПЕРЕНОС", out,
                         "подсказка о переносе выдана там, где счёта не сошлись")

    def test_the_json_document_carries_both_sides_too(self):
        """Машинный читатель видит то же, что человек, — иначе слепота на шаг ниже."""
        self._scene([self._row("scripts/a.py", "look_v2")])
        b = self.tmp / "b.json"
        b.write_text(json.dumps(self._baseline(
            ["scripts/a.py::look::show:origin/main"]), ensure_ascii=False),
            encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = self.P.main(["--root", str(self.tmp), "--json", "--baseline", str(b)])
        self.assertEqual(3, rc)
        doc = json.loads(out.getvalue())
        self.assertEqual(["scripts/a.py::look_v2::show:origin/main"],
                         doc["ratchet"]["new"])
        self.assertEqual(["scripts/a.py::look::show:origin/main"],
                         doc["ratchet"]["gone"])
        self.assertEqual({}, doc["ratchet"]["population_delta_by_file"],
                         "популяция файла не изменилась, а документ утверждает иное")

    def test_population_delta_is_empty_when_nothing_moved(self):
        """Прямая проба мерки: равные множества дают ПУСТУЮ разницу."""
        keys = ["scripts/a.py::look::show:origin/main",
                "scripts/b.py::look::show:origin/main"]
        self.assertEqual({}, self.P.population_delta(keys, list(keys)))

    def test_population_delta_counts_the_unresolved_tail_under_its_file(self):
        """Хвост `#N` у неразобранного зова не ломает ось файла."""
        d = self.P.population_delta([], ["scripts/a.py::f::None:None#1",
                                         "scripts/a.py::f::None:None#2"])
        self.assertEqual({"scripts/a.py": (0, 2)}, d)


class TestScanSnapshot(unittest.TestCase):
    """Ось СНИМКА РАЗБОРА (ADR-1359): перепись платит разбором, а не чтением.

    Замер 29.12 (цикл #1545), снятый ПРЕЖДЕ правки, на тени вершины
    `5e15f219f`: перепись 16,26 с, из них `ast.parse` **9,02 с** (55 %) и
    чтение 0,40 с (2,5 %). Дверь доставки ADR-1112 зовёт перепись ДВАЖДЫ, и
    между зовами меняются РОВНО уезжающие файлы.

    Главная проба здесь — :meth:`test_a_rewritten_file_is_re_read`: снимок,
    который не заметил бы перезаписи, отвечал бы «долг не вырос» на
    НЕПРОЧИТАННЫХ байтах, то есть ломал бы дверь в сторону «чисто». Остальные
    пробы — вокруг неё: без ПОПАДАНИЙ снимок пуст и контроль ВАКУУМЕН, а с
    одними попаданиями он не различил бы перезаписи вовсе.
    """

    READER = ("import subprocess\n\n\n"
              "def look(root):\n"
              "    return subprocess.run(['git', '-C', root, 'show',\n"
              "                           'origin/main'], capture_output=True)\n")
    OTHER = ("import subprocess\n\n\n"
             "def other(root):\n"
             "    return subprocess.run(['git', '-C', root, 'status'],\n"
             "                          capture_output=True)\n")

    def setUp(self):
        import python_git_ref_provenance as P
        self.P = P
        self.tmp = Path(tempfile.mkdtemp(prefix="c1545-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.write("scripts/a.py", self.READER)
        self.write("scripts/b.py", self.OTHER)

    def write(self, rel, body):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
        return p

    @staticmethod
    def keys(doc):
        return sorted(f"{r['file']}::{r['func']}::{r['sub']}:{r['ref']}"
                      for r in doc["rows"])

    # ── несущая проба: снимок НЕ ВЕРИТ ЗОВУЩЕМУ, а спрашивает диск ─────────
    def test_a_rewritten_file_is_re_read(self):
        """ПЕРЕЗАПИСАННЫЙ между переписями файл читается ЗАНОВО.

        Это форма самой двери доставки: тень вершины, затем ТА ЖЕ тень с
        уезжающими байтами. Снимок, отдавший старый разбор, объявил бы «долг
        не вырос» о байтах, которых не видел, — fail-OPEN тише красного.
        """
        with self.P.scan_cache() as cache:
            before = self.keys(self.P.census(self.tmp))
            self.write("scripts/b.py", self.READER.replace("look", "look_two"))
            after = self.keys(self.P.census(self.tmp))
        self.assertEqual(["scripts/a.py::look::show:origin/main"], before)
        self.assertEqual(["scripts/a.py::look::show:origin/main",
                          "scripts/b.py::look_two::show:origin/main"], after,
                         "снимок отдал СТАРЫЙ разбор перезаписанного файла")
        self.assertEqual(1, cache.stale,
                         "перезапись обязана быть УСТАРЕВШЕЙ записью, а не промахом")
        self.assertGreater(cache.hits, 0,
                           "ни одного ПОПАДАНИЯ — снимок пуст, контроль ВАКУУМЕН")

    def test_a_rewrite_of_the_very_same_length_is_re_read_too(self):
        """Размер СОВПАЛ, содержимое — нет: годность держит не только размер.

        Ключ из одного размера был бы fail-OPEN РОВНО здесь, и форма не
        выдуманная: переименование внутри строки той же длины — обычная правка.
        """
        same = self.READER.replace("look", "l00k")
        self.assertEqual(len(self.READER), len(same), "сцена не различает длины")
        with self.P.scan_cache() as cache:
            self.keys(self.P.census(self.tmp))
            self.write("scripts/a.py", same)
            after = self.keys(self.P.census(self.tmp))
        self.assertEqual(["scripts/a.py::l00k::show:origin/main"], after)
        self.assertEqual(1, cache.stale)

    def test_a_rewrite_that_preserved_mtime_is_re_read_by_size(self):
        """`mtime` СОХРАНЁН, содержимое — нет: годность держит не только он.

        Форма НЕ синтетическая: `git archive` ставит записям время КОММИТА, а
        `tarfile.extractall` его ВОССТАНАВЛИВАЕТ — то есть переизвлечённая тень
        приходит со СТАРЫМ `mtime` при других байтах. Ключ из одного `mtime`
        был бы fail-OPEN ровно здесь.
        """
        import os as _os
        target = self.tmp / "scripts" / "a.py"
        was = _os.stat(target)
        with self.P.scan_cache() as cache:
            self.keys(self.P.census(self.tmp))
            self.write("scripts/a.py", self.READER.replace("look", "look_wide"))
            _os.utime(target, ns=(was.st_atime_ns, was.st_mtime_ns))
            self.assertEqual(was.st_mtime_ns, _os.stat(target).st_mtime_ns,
                             "сцена не сохранила mtime — она мерит не то")
            self.assertNotEqual(was.st_size, _os.stat(target).st_size,
                                "сцена не изменила размер — различать нечем")
            after = self.keys(self.P.census(self.tmp))
        self.assertEqual(["scripts/a.py::look_wide::show:origin/main"], after,
                         "снимок поверил СОХРАНЁННОМУ mtime и отдал старый разбор")
        self.assertEqual(1, cache.stale)

    def test_a_file_rewritten_DURING_its_own_read_is_not_cached_as_fresh(self):
        """Личность снимается ДО чтения: иначе снимок заверил бы СТАРОЕ дерево.

        Сними личность ПОСЛЕ чтения — и у записи стояла бы уже НОВАЯ личность
        при СТАРОМ дереве: следующий зов ПОПАЛ бы и вернул разбор байтов,
        которых на диске нет. Ошибка обязана идти в сторону лишней работы.
        """
        target = self.tmp / "scripts" / "a.py"
        fresh = self.READER.replace("look", "look_mid")
        real_read = Path.read_text
        state = {"done": False}

        def read_then_rewrite(self_path, *a, **kw):
            got = real_read(self_path, *a, **kw)
            if Path(self_path) == target and not state["done"]:
                state["done"] = True
                target.write_text(fresh, encoding="utf-8")
            return got

        with self.P.scan_cache() as cache:
            Path.read_text = read_then_rewrite
            try:
                self.P.census(self.tmp)
            finally:
                Path.read_text = real_read
            self.assertTrue(state["done"], "сцена не переписала файл — контроль ВАКУУМЕН")
            after = self.keys(self.P.census(self.tmp))
        self.assertEqual(["scripts/a.py::look_mid::show:origin/main"], after,
                         "снимок заверил разбор байтов, которых на диске уже нет")

    def test_the_snapshot_is_reused_and_says_the_same_as_no_snapshot(self):
        """ОДИН и ТОТ ЖЕ ответ со снимком и без — и ПОПАДАНИЯ не нулевые."""
        plain = self.keys(self.P.census(self.tmp))
        with self.P.scan_cache() as cache:
            first = self.keys(self.P.census(self.tmp))
            second = self.keys(self.P.census(self.tmp))
        self.assertEqual(plain, first)
        self.assertEqual(plain, second)
        self.assertEqual(2, cache.hits, "вторая перепись обязана переиспользовать оба файла")
        self.assertEqual(2, cache.misses, "первая перепись обязана быть ПРОМАХОМ по обоим")
        self.assertEqual(0, cache.stale)

    def test_the_outcomes_are_counted_apart(self):
        """Четыре исхода РАЗЛИЧИМЫ (инв. #17): сложи их — и счёт потеряет смысл."""
        cache = self.P.ScanCache()
        self.assertEqual((0, 0, 0, 0), (cache.hits, cache.misses, cache.stale,
                                        cache.unstatable))
        self.assertIn("ПОПАДАНИЙ", cache.summary())
        self.assertIn("промахов", cache.summary())
        self.assertIn("УСТАРЕЛО", cache.summary())
        self.assertIn("НЕ ОПРОШЕН", cache.summary())

    def test_an_unstatable_path_is_counted_apart_and_is_not_a_hit(self):
        """`os.stat` отказал ⇒ о годности НЕ ИЗВЕСТНО, и запись не кладётся."""
        cache = self.P.ScanCache()
        missing = self.tmp / "scripts" / "net.py"
        self.assertIsNone(cache.identity(missing))
        self.assertEqual(1, cache.unstatable)
        kind, payload = self.P.scan_for_census(missing, "scripts/net.py", cache)
        self.assertEqual("unread", kind)
        self.assertNotIn("scripts/net.py", cache.store,
                         "запись без известной годности в снимок попасть не вправе")

    def test_without_a_snapshot_the_prober_keeps_todays_road(self):
        """Умолчание — СНИМКА НЕТ: снимок есть вход ЗОВУЩЕГО, а не поведение."""
        self.assertIsNone(self.P._SCAN_CACHE)
        kind, payload = self.P.scan_for_census(self.tmp / "scripts/a.py",
                                               "scripts/a.py")
        self.assertEqual("module", kind)
        self.assertIsNone(self.P._SCAN_CACHE)

    def test_nesting_a_second_snapshot_refuses(self):
        """Два снимка поверх одной записи = две годности, и какая ответила — НЕ ИЗМЕРЕНО."""
        with self.P.scan_cache():
            with self.assertRaises(RuntimeError):
                with self.P.scan_cache():
                    pass
        self.assertIsNone(self.P._SCAN_CACHE)

    def test_the_snapshot_is_removed_even_when_the_block_raises(self):
        """Снимок, переживший свой блок, отвечал бы о ЧУЖОМ дереве."""
        with self.assertRaises(ValueError):
            with self.P.scan_cache():
                raise ValueError("сцена")
        self.assertIsNone(self.P._SCAN_CACHE)

    def test_the_snapshot_keeps_the_tree_and_not_the_modulescan(self):
        """Хранится `(исходник, дерево)`, а НЕ :class:`ModuleScan`.

        `collect` МУТИРУЕТ `ModuleScan` (`res.enter`, `res.local`); передай его
        во второй прогон — и ответ о дереве нёс бы остатки прошлого вопроса.
        """
        with self.P.scan_cache() as cache:
            self.P.census(self.tmp)
            ident, value = cache.store["scripts/a.py"]
        kind, payload = value
        self.assertEqual("module", kind)
        src, tree = payload
        self.assertIsInstance(src, str)
        self.assertNotIsInstance(tree, self.P.ModuleScan)
        self.assertTrue(hasattr(tree, "body"), "в снимке обязано лежать ДЕРЕВО")

    def test_the_census_has_no_second_copy_of_the_read_and_parse(self):
        """Дверь чтения+разбора ОДНА, и это меряется AST, а не обещанием.

        Вторая копия означала бы, что «что прибор прочитал» зависит от того,
        чьими глазами на файл смотрят, — и снимок обходил бы одну из двух.
        """
        import ast as _ast
        src = Path(self.P.__file__).read_text(encoding="utf-8")
        fn = next(n for n in _ast.walk(_ast.parse(src))
                  if isinstance(n, _ast.FunctionDef) and n.name == "census")
        called = {n.func.attr for n in _ast.walk(fn)
                  if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Attribute)}
        called |= {n.func.id for n in _ast.walk(fn)
                   if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Name)}
        self.assertIn("scan_for_census", called,
                      "перепись обязана звать ЕДИНСТВЕННУЮ дверь чтения+разбора")
        self.assertNotIn("read_text", called, "в переписи СВОЁ чтение")
        self.assertNotIn("parse", called, "в переписи СВОЙ разбор")
