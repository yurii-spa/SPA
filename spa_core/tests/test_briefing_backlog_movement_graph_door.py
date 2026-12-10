"""Движение бэклога — вопрос об ИСТОРИИ, и граф обязан быть СПРОШЕН (ADR-1236).

Авария, воспроизведённая здесь, измерена 2026-12-10 (цикл #1403) на ОДНОЙ и той же
вершине `ce74d4ac9`, разными клонами:

| клон | достижимо от `origin/main` | `before_ref` | что печатала секция |
|---|---|---|---|
| `~/Documents/SPA_Claude` (**УСЕЧЁН**) | **5** | нет | «НЕ ИЗМЕРЕНО — на ref нет коммита старше окна» |
| `~/Documents/SPA_mirror` (полный) | **28 637** | `9536004ab` | `backlog` **124 → 125** |

Движение БЫЛО и было измеримо. Секция же печатала «не измерено» с НАЗВАННОЙ
ЛОЖНОЙ ПРИЧИНОЙ — и это хуже молчания: инв. #17 требует у «не измерено» причину
ровно затем, чтобы читатель знал, где чинить, а эта причина отправляла его думать,
что на `origin/main` истории нет. Усечение клона прятáлось за свойством
репозитория.

Соседняя секция ТОГО ЖЕ файла (`build_git_index_lag_section`) шов получила ещё
ADR-1229 — то есть починка девять дней назад оставила ВТОРОЙ САЙТ того же класса
в том же файле. Это форма «половина починки», и сторожа у неё не было.

Сцены НАСТОЯЩИЕ: репозиторий создаётся `git init -b main` (имя ветки — ВХОД сцены,
§ «GIT-ОКРУЖЕНИЕ в тестах» в `.claude/rules/deployment.md`), усечённый клон делается
настоящим `git clone --depth 1`, и способность графа спрашивается настоящей дверью
`history_completeness`. Подменяется в сценах ТОЛЬКО то, чего сценой не создать.
"""
# FROZEN-DATE-OK: дата ЕСТЬ предмет и она БЕЗОПАСНА ПО ПОСТРОЕНИЮ — сцена ставит
# коммиту «до окна» отметку `2026-01-01`, то есть точку в ПРОШЛОМ, а судит о ней
# относительное окно `--before=24 hours ago`. Дата в прошлом остаётся в прошлом при
# любом сдвиге календаря: сдвиг делает её только СТАРШЕ, а предпосылка сцены как раз
# «коммит СТАРШЕ окна». Вершина же коммитится настоящими часами, поэтому обе стороны
# сравнения двигаются вместе. Прочие даты файла (`2026-12-10`, `ce74d4ac9`) — ЗАПИСЬ
# ЗАМЕРА аварии в докстрингах, ни одно сравнение их не читает. Инъекции часов здесь
# нет и притязания на неё тоже: `injected-clock` было бы ЛОЖНОЙ причиной (ADR-897).
from __future__ import annotations

import ast
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "scripts" / "update_system_briefing.py"
_COUNTS = _ROOT / "scripts" / "tracker_counts.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str, env: dict | None = None) -> str:
    full = dict(os.environ)
    full.setdefault("GIT_CONFIG_GLOBAL", "/dev/null")
    full.setdefault("GIT_CONFIG_SYSTEM", "/dev/null")
    full["GIT_AUTHOR_NAME"] = full["GIT_COMMITTER_NAME"] = "scene"
    full["GIT_AUTHOR_EMAIL"] = full["GIT_COMMITTER_EMAIL"] = "scene@example.com"
    if env:
        full.update(env)
    res = subprocess.run(["git", *args], cwd=str(repo), capture_output=True,
                         text=True, env=full, timeout=120)
    if res.returncode != 0:
        raise AssertionError(f"сцена не обеспечила предпосылку: git {' '.join(args)} "
                             f"→ код {res.returncode}: {res.stderr.strip()[:400]}")
    return res.stdout.strip()


class _Scene:
    """Исходный репозиторий + ПОЛНЫЙ клон + НАСТОЯЩИЙ усечённый клон."""

    def __init__(self, cards_before: dict, cards_now: dict):
        self.tmp = Path(tempfile.mkdtemp(prefix="c1403scene"))
        self.src = self.tmp / "src"
        (self.src / "nimbalyst-local" / "tracker").mkdir(parents=True)
        _git(self.tmp, "init", "-b", "main", "src")

        # Коммит «до окна»: дата СТАРШЕ 24 ч, иначе `--before=24 hours ago`
        # честно не найдёт ничего и сцена проверяла бы не то.
        self._write(cards_before)
        _git(self.src, "add", "-A")
        _git(self.src, "commit", "-m", "before",
             env={"GIT_AUTHOR_DATE": "2026-01-01T00:00:00+00:00",
                  "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+00:00"})
        # Промежуточный коммит: при `--depth 1` он в усечённый клон НЕ попадёт.
        (self.src / "filler.txt").write_text("1\n", encoding="utf-8")
        _git(self.src, "add", "-A")
        _git(self.src, "commit", "-m", "filler",
             env={"GIT_AUTHOR_DATE": "2026-01-02T00:00:00+00:00",
                  "GIT_COMMITTER_DATE": "2026-01-02T00:00:00+00:00"})
        self._write(cards_now)
        # Вершина обязана быть ОТДЕЛЬНЫМ коммитом даже когда набор карточек не
        # менялся (сцена «граф полон, движения нет»): пустой `git commit` отказывает,
        # и сцена молча не обеспечила бы свою предпосылку.
        (self.src / "tip.txt").write_text("tip\n", encoding="utf-8")
        _git(self.src, "add", "-A")
        _git(self.src, "commit", "-m", "now")

        self.full = self.tmp / "full"
        _git(self.tmp, "clone", "--quiet", f"file://{self.src}", str(self.full))
        self.shallow = self.tmp / "shallow"
        _git(self.tmp, "clone", "--quiet", "--depth", "1",
             f"file://{self.src}", str(self.shallow))

    def _write(self, cards: dict) -> None:
        base = self.src / "nimbalyst-local" / "tracker"
        for name, status in cards.items():
            (base / f"{name}.md").write_text(
                f"---\ntitle: {name}\nstatus: {status}\n---\n\nтело\n",
                encoding="utf-8")

    def close(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestTheGraphIsAskedBeforeTheNumber(unittest.TestCase):
    """Положительный контроль: сцена воспроизводит аварию 10.12."""

    @classmethod
    def setUpClass(cls):
        cls.scene = _Scene(
            cards_before={"inbox-a": "new", "inbox-b": "done"},
            cards_now={"inbox-a": "new", "inbox-b": "done", "inbox-c": "new"})

    @classmethod
    def tearDownClass(cls):
        cls.scene.close()

    def setUp(self):
        self.m = _load(_SCRIPT, "briefing_c1403")

    def test_a_truncated_first_clone_does_not_swallow_the_movement(self):
        """Сердце ADR-1236: усечённый клон ПЕРВЫМ, полный ВТОРЫМ — движение ИЗМЕРЕНО.

        До правки секция спрашивала только своё дерево и печатала «НЕ ИЗМЕРЕНО».
        """
        out = self.m.build_backlog_movement_section(
            clone_order=[str(self.scene.shallow), str(self.scene.full)])
        self.assertIn("за 24 ч (от", out, f"движение не измерено:\n{out}")
        self.assertIn("новых карточек **+1**", out, out)
        self.assertNotIn("НЕ ИЗМЕРЕНО", out, out)

    def test_the_chosen_graph_is_printed_and_the_rejected_named(self):
        """Молча подставить второй клон хуже ошибки (§ поправка #1031)."""
        out = self.m.build_backlog_movement_section(
            clone_order=[str(self.scene.shallow), str(self.scene.full)])
        self.assertIn("ВЫБОР НАПЕЧАТАН", out, out)
        self.assertIn(str(self.scene.full), out, out)
        self.assertIn("отвергнуто", out, out)
        self.assertIn(str(self.scene.shallow), out, out)

    def test_the_false_cause_is_gone_when_no_clone_can_answer(self):
        """ТОЛЬКО усечённые клоны ⇒ причина НАЗВАНА и она про УСЕЧЕНИЕ, не про ref.

        Та ложная причина («на ref нет коммита старше окна») и была предметом
        ADR-1236: она утверждала о РЕПОЗИТОРИИ то, чего не мерила.
        """
        out = self.m.build_backlog_movement_section(
            clone_order=[str(self.scene.shallow)])
        self.assertIn("НЕ ИЗМЕРЕНО", out, out)
        self.assertIn("не способен ответить по графу", out, out)
        self.assertIn("УСЕЧЁН", out, out)
        self.assertNotIn("на ref нет коммита старше окна", out, out)

    def test_the_now_line_survives_an_incapable_graph(self):
        """Счёт «сейчас» — вопрос о СОДЕРЖИМОМ вершины, и на усечённом графе он верен.

        Отказать секцией целиком значило бы потерять ИЗМЕРЕННОЕ ради неизмеримого.
        """
        out = self.m.build_backlog_movement_section(
            clone_order=[str(self.scene.shallow)])
        self.assertIn("всего **3**", out, out)
        self.assertIn("очередь (new+backlog) **2**", out, out)

    def test_a_complete_graph_with_no_older_commit_is_a_MEASURED_refusal(self):
        """Третий исход: граф ПОЛОН, коммита старше окна правда нет (инв. #17).

        Он обязан быть отличим от «не смогли посмотреть», иначе две разные вещи
        печатались бы одной строкой — ровно дефект, который чинит ADR-1236.
        """
        # Сцена, у которой ВСЕ коммиты МОЛОЖЕ окна: репозиторий создан сейчас,
        # окно 24 ч ⇒ коммита старше окна правда нет. Это ИЗМЕРЕННЫЙ отказ, и он
        # обязан отличаться от «граф не способен».
        tmp = Path(tempfile.mkdtemp(prefix="c1403fresh"))
        try:
            src = tmp / "src"
            (src / "nimbalyst-local" / "tracker").mkdir(parents=True)
            (src / "nimbalyst-local" / "tracker" / "inbox-a.md").write_text(
                "---\nstatus: new\n---\n", encoding="utf-8")
            _git(tmp, "init", "-b", "main", "src")
            _git(src, "add", "-A")
            _git(src, "commit", "-m", "fresh")
            full = tmp / "full"
            _git(tmp, "clone", "--quiet", f"file://{src}", str(full))
            self.assertEqual(
                _git(full, "rev-parse", "--is-shallow-repository"), "false",
                "сцена не обеспечила предпосылку: клон обязан быть ПОЛНЫМ")

            out = self.m.build_backlog_movement_section(clone_order=[str(full)])
            self.assertIn("ИЗМЕРЕННЫЙ отказ", out, out)
            self.assertIn("ПОЛОН", out, out)
            self.assertNotIn("НЕ ИЗМЕРЕНО", out, out)
            self.assertIn("всего **1**", out, out)

            mod = _load(_COUNTS, "counts_c1403_measured_refusal")
            m = mod.movement(24, repo=str(full))
            self.assertIsNone(m["before"], m)
            self.assertIsNotNone(m["before_cause"], m)
            self.assertNotIn("история короче", m["before_cause"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_missing_capability_door_is_UNMEASURED_not_a_good_clone(self):
        """«Шва нет» — это НЕ ИЗМЕРЕНО с причиной, а не доверие любому графу."""
        out = self.m.build_backlog_movement_section(
            clone_order=[str(self.scene.shallow), str(self.scene.full)],
            capability=lambda repo: {"state": "unmeasured", "repo": repo,
                                     "reason": "дверь способности не ввезена"})
        self.assertIn("НЕ ИЗМЕРЕНО", out, out)
        self.assertIn("дверь способности не ввезена", out, out)
        self.assertNotIn("за 24 ч (от", out, out)

    def test_capability_is_asked_for_every_clone_until_one_is_complete(self):
        """Способность — ВХОД, и её спрашивают ДО счёта, а не после."""
        asked: list = []

        def spy(repo):
            asked.append(repo)
            return {"state": "shallow", "repo": repo, "reason": "сцена: УСЕЧЁН"}

        self.m.build_backlog_movement_section(
            clone_order=[str(self.scene.shallow), str(self.scene.full)],
            capability=spy)
        self.assertEqual(asked, [str(self.scene.shallow), str(self.scene.full)],
                         "порядок клонов не объявлен либо спрошен не каждый")

    def test_the_declared_default_order_is_prod_then_mirror(self):
        """Порядок ОБЪЯВЛЕН, и объявление — часть предмета.

        Прод-клон первым: вопрос про ЕГО рабочее дерево. Зеркало вторым: оно
        полное. Убери зеркало из умолчания — и на усечённом прод-клоне секция
        вернулась бы к «НЕ ИЗМЕРЕНО», то есть починка существовала бы только в
        тестах, где порядок передают руками.
        """
        asked: list = []

        def spy(repo):
            asked.append(repo)
            return {"state": "shallow", "repo": repo, "reason": "сцена: УСЕЧЁН"}

        self.m.build_backlog_movement_section(capability=spy)
        self.assertEqual(asked, [self.m.PROJECT_ROOT, self.m.MIRROR_ROOT], asked)

    def test_a_complete_graph_that_cannot_count_is_rejected_with_a_reason(self):
        """Граф НАЗВАН и полон, а счётчик не ответил — это тоже НЕ ИЗМЕРЕНО."""
        out = self.m.build_backlog_movement_section(
            clone_order=[str(self.scene.tmp / "нет-такого-клона")],
            capability=lambda repo: {"state": "complete", "repo": repo,
                                     "reachable_from_head": 1})
        self.assertIn("НЕ ИЗМЕРЕНО", out, out)
        self.assertNotIn("за 24 ч (от", out, out)


class TestTheCounterTakesTheRepoAsAnInput(unittest.TestCase):
    """Репозиторий — ВХОД, а не окружение (та же форма, что «время — вход»)."""

    @classmethod
    def setUpClass(cls):
        cls.scene = _Scene(cards_before={"inbox-a": "new"},
                           cards_now={"inbox-a": "new", "inbox-b": "new"})

    @classmethod
    def tearDownClass(cls):
        cls.scene.close()

    def setUp(self):
        self.tc = _load(_COUNTS, "counts_c1403")

    def test_the_named_clone_is_the_one_asked(self):
        """Дифференциал ОДНОЙ переменной: тот же вопрос, РАЗНЫЕ графы.

        Это и есть замер 10.12 в миниатюре — и он обязан РАЗЛИЧАТЬ, иначе
        «спросили названный клон» было бы утверждением без проверки.
        """
        full = self.tc.movement(24, repo=str(self.scene.full))
        shallow = self.tc.movement(24, repo=str(self.scene.shallow))
        self.assertIsNotNone(full["before_ref"], full)
        self.assertIsNone(shallow["before_ref"], shallow)
        self.assertEqual(full["now"], shallow["now"],
                         "счёт содержимого вершины от глубины клона НЕ зависит — "
                         "именно поэтому строка «сейчас» на усечённом графе верна")
        self.assertEqual(full["graph_asked"], str(self.scene.full))
        self.assertEqual(shallow["graph_asked"], str(self.scene.shallow))

    def test_the_default_repo_is_unchanged(self):
        """Умолчание — настоящая дверь: боевой путь не меняется ни одним зовом."""
        self.assertEqual(
            self.tc._git("rev-parse", "--show-toplevel"),
            self.tc._git("rev-parse", "--show-toplevel", repo=None))

    def test_the_cause_does_not_claim_what_it_did_not_measure(self):
        """Предмет ADR-1236 дословно: причина обязана быть НАБЛЮДЕНИЕМ."""
        shallow = self.tc.movement(24, repo=str(self.scene.shallow))
        cause = shallow["before_cause"]
        self.assertIsNotNone(cause)
        self.assertIn(str(self.scene.shallow), cause)
        self.assertNotIn("история короче", cause)
        self.assertIn("не спрашивается", cause)

    def test_the_tip_is_named_so_both_points_are_one_commit(self):
        """ADR-152: обе точки обязаны быть одной вершиной, и она НАЗВАНА."""
        full = self.tc.movement(24, repo=str(self.scene.full))
        self.assertTrue(full["tip"], full)
        # Длина короткого sha — свойство ХОСТА (`core.abbrev`), поэтому срез
        # фиксированной длины был бы той же бомбой, что литеральный pid: сверяется
        # ПРЕФИКС, а не длина.
        short = full["source"].split(" @ ", 1)[1].split(" ", 1)[0]
        self.assertTrue(full["tip"].startswith(short), (full["tip"], short))
        # И она ДЕТЕРМИНИРОВАНА: короткая форма считается в Python, а не
        # спрашивается у git. Длина сокращения — свойство ХОСТА (`core.abbrev`,
        # у git по умолчанию 7, на большом репозитории больше), и строка
        # источника, зависящая от конфига машины, есть тот же класс, что
        # литеральный pid. Эту дыру нашла ВЫЖИВШАЯ мутация M19 (замер #1403):
        # подмена среза на отдельный зов `rev-parse --short` не меняла ни одного
        # вердикта батареи из 16 — значит проверки не было вовсе.
        self.assertEqual(short, full["tip"][:9], (short, full["tip"]))


class TestOneDoorForCapability(unittest.TestCase):
    """Второй копии правила о способности графа быть не должно."""

    def test_the_section_has_no_private_shallow_probe(self):
        """Своя копия пускала бы через себя ровно те клоны, из-за которых дверь нужна."""
        tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "build_backlog_movement_section")
        body = ast.dump(fn)
        self.assertNotIn("is-shallow-repository", body,
                         "секция завела СВОЮ пробу усечения — дверь обязана быть одна")
        self.assertNotIn("history_completeness", body,
                         "дверь ввозится ОДИН раз, в `_history_capability`")
        self.assertIn("_history_capability", body,
                      "секция обязана звать ЕДИНСТВЕННУЮ дверь способности")

    def test_the_section_is_wired_into_the_briefing(self):
        """Секция, не попавшая в сборку, не существует для читателя (урок #144)."""
        src = _SCRIPT.read_text(encoding="utf-8")
        self.assertIn("build_backlog_movement_section() +", src)

    def test_the_false_cause_is_not_printable_at_all(self):
        """Та самая строка не имеет права вернуться — и это НЕ дубль сценного теста.

        Сценные проверки выше красны на чистом `origin/main` ПОДПИСЬЮ функции
        (`TypeError`), то есть отвечают «входа нет». Эта — про СОДЕРЖАНИЕ: она
        красна от самой фразы и останется красной, если кто-то вернёт её при уже
        верной подписи.

        Мерка СИНТАКСИЧЕСКАЯ, не подстрочная: берутся строковые константы ТЕЛА
        функции без докстринга. Иначе проверка краснела бы от собственного
        объяснения аварии — та самая ловушка «проба ловит упоминание в
        докстринге», найденная мутацией в цикле #1217.
        """
        tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "build_backlog_movement_section")
        body = list(fn.body)
        if (body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            body = body[1:]
        texts = [n.value for stmt in body for n in ast.walk(stmt)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        self.assertTrue(texts, "строковых констант в теле нет — мерка ничего не мерит")
        for text in texts:
            self.assertNotIn("на ref нет коммита старше окна", text,
                             "вернулась ЛОЖНАЯ причина ADR-1236: «нет коммита» — это "
                             "наблюдение о ГРАФЕ, а не свойство ref")


if __name__ == "__main__":
    unittest.main()
