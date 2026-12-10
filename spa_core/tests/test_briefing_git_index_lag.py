"""Брифинг обязан называть отставание git-индекса и указывать на зеркало (ADR-152).

Авария 27.08, воспроизведённая дважды за час. Сессия честно доложила владельцу
«последний ADR — 078», тогда как на origin их **129** — включая ADR-125 о старте
трёх пакетов, о котором владелец и спрашивал. Сессия не проглядела: у неё физически
не было файла. Индекс рабочего дерева отставал на **1139** коммитов.

Отставание — ШТАТНОЕ свойство, а не поломка: пуши уходят в origin напрямую через API
и локального индекса не касаются, а синхронизация возит только `spa_core/`, `scripts/`,
`tests/`, `architecture/`. `docs/` и `nimbalyst-local/` не возятся НИКОГДА и не должны —
они пишутся локально, и merge затёр бы незапушенное.

Поэтому лечение — не синхронизация рабочего дерева (она опасна и всё равно не принесла
бы `docs/`), а отдельное read-only зеркало плюс **видимая строка**: сессия должна узнать
о своей слепоте раньше, чем начнёт рассуждать по устаревшим документам.
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from unittest import mock

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "update_system_briefing.py"


def _mod():
    spec = importlib.util.spec_from_file_location("briefing", str(_SCRIPT))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class TestLagIsSurfaced(unittest.TestCase):

    def setUp(self):
        self.m = _mod()

    def test_the_section_names_the_lag_and_the_mirror(self):
        out = self.m.build_git_index_lag_section()
        self.assertIn("Git index vs origin", out)
        self.assertIn("отстаёт от origin/main", out)

    def test_it_is_wired_into_the_briefing(self):
        """Секция, не попавшая в сборку, не существует для читателя (урок #144)."""
        src = _SCRIPT.read_text(encoding="utf-8")
        self.assertIn("build_git_index_lag_section() +", src,
                      "секция обязана вызываться в main(), а не только существовать")

    def test_lag_is_called_normal_not_an_alarm(self):
        """Ложная тревога учит выключать проверку — отставание штатно."""
        out = self.m.build_git_index_lag_section()
        self.assertIn("штатно", out)


class TestPositiveControls(unittest.TestCase):
    """Проверка обязана краснеть на настоящих поломках, а не только зеленеть."""

    def setUp(self):
        self.m = _mod()

    def test_a_missing_mirror_is_reported_as_missing(self):
        """Сердце ADR-152: без зеркала сверяться НЕ С ЧЕМ, и это надо сказать."""
        with mock.patch.object(self.m.os.path, "isdir", return_value=False):
            out = self.m.build_git_index_lag_section()
        self.assertIn("отсутствует", out)
        self.assertIn("устаревш", out)

    def test_unmeasurable_lag_is_UNCHECKED_not_zero(self):
        """«Не смогли посмотреть» ≠ «отставания нет» (инвариант #17)."""
        with mock.patch.object(self.m.subprocess, "run",
                               side_effect=OSError("git недоступен")):
            out = self.m.build_git_index_lag_section()
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertNotIn("отстаёт от origin/main на **0**", out)

    def test_the_measured_number_comes_from_git_not_a_literal(self):
        """Иначе строка показывала бы одно и то же навсегда.

        ИЗМЕНЕНО ADR-1229 (инв. #16 (а) — обоснование в теле правки): утверждение
        теста не тронуто ни на букву, добавлен ВХОД. Прежняя редакция подменяла
        `subprocess.run` целиком, а подменяется он НА МОДУЛЕ, то есть и у двери
        способности клона — та честно получала «4242» вместо `true`/`false` и
        отвечала «НЕ ИЗМЕРЕНО». Тест при этом спрашивал не о способности, а о
        происхождении числа, и покраснел бы на ВЕРНОМ поведении. Способность —
        ВХОД (`capability=`), и тогда вопрос «число от git или литерал» задаётся
        один, а не вместе с чужим.
        """
        fake = mock.Mock(returncode=0, stdout="4242\n")
        with mock.patch.object(self.m.subprocess, "run", return_value=fake):
            out = self.m.build_git_index_lag_section(
                capability=lambda repo: {"state": "complete", "repo": repo,
                                         "reachable_from_head": 28621},
                clone_order=["/complete/clone"])
        self.assertIn("**4242**", out)


if __name__ == "__main__":
    unittest.main()


def _complete(reachable=28621):
    """Дверь способности, отвечающая «клон ПОЛОН» — ВХОД сцены, не окружение."""
    return lambda repo: {"state": "complete", "repo": repo,
                         "reachable_from_head": reachable}


def _shallow(reason="клон УСЕЧЁН (shallow): от HEAD достижимо 443 коммит(ов)"):
    return lambda repo: {"state": "shallow", "repo": repo, "reason": reason}


class TestTheGraphIsAskedWhetherItCanAnswer(unittest.TestCase):
    """ADR-1229 — тринадцатый… нет, ПЯТЫЙ носитель класса ADR-1226/1227/1228.

    Вопрос «насколько дерево отстало» есть вопрос об ИСТОРИИ: `rev-list --count`
    считает коммиты ПО ГРАФУ. Прод-клон `~/Documents/SPA_Claude` УСЕЧЁН (30 границ
    в `.git/shallow`), и на таком графе команда отвечает кодом возврата 0 и числом,
    ограниченным не отставанием, а глубиной клона.

    **Замер 2026-12-10, ОДНА и та же пара вершин, РАЗНЫЕ клоны:**

    | клон | ответ | достижимо от `origin/main` |
    |---|---|---|
    | прод-клон (УСЕЧЁН) | **11** | **11** |
    | `~/Documents/SPA_mirror` (полный) | **3703** | **28 621** |

    Два числа первой строки РАВНЫ не случайно: усечённый клон не может назвать
    отставание больше того, сколько истории в нём есть вовсе.

    И ошибка шла в ОПАСНУЮ сторону: живой брифинг печатал «**11** коммит(ов) — это
    штатно», журнал W36 тем же кодом на ещё не усечённом клоне печатал **1576**.
    Отставание выросло, число упало в 143 раза — до величины, которую сессия читает
    как «можно рассуждать по локальным `docs/`», то есть ровно против ADR-152.

    Шесть проверок выше были ЗЕЛЁНЫМИ всё это время. Каждая отвечала на свой
    вопрос, и ни одна — на нужный.
    """

    def setUp(self):
        self.m = _mod()

    def test_a_shallow_graph_yields_UNMEASURED_and_never_a_number(self):
        """Сердце ADR-1229 и положительный контроль живой аварии.

        Единственный объявленный клон усечён ⇒ числа быть НЕ ДОЛЖНО: число «11»
        и было ответом усечённого графа.

        **Клон называется СУЩЕСТВУЮЩИЙ, и это несущая половина сцены.** Первая
        редакция подавала выдуманный путь `/shallow/only`, и мутация «способность
        не спрашивается вовсе» эту сцену ПЕРЕЖИВАЛА: отказ приходил ниже, от
        проверки наличия вершины в несуществующем каталоге. Сцена была зелена и
        мерила ДРУГОЕ звено (тот же класс, что «ранний отказ ВЫШЕ переписывает
        сцену НИЖЕ», только отказ ниже). Теперь единственное, что способно
        отказать на этом пути, — дверь способности.
        """
        out = self.m.build_git_index_lag_section(
            capability=_shallow(), clone_order=[self.m.PROJECT_ROOT])
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertNotIn("отстаёт от origin/main на **", out)
        self.assertIn(self.m.PROJECT_ROOT, out,
                      "неспособный клон обязан быть НАЗВАН, а не просто отвергнут")

    def test_the_declared_order_prefers_the_first_capable_clone_and_prints_the_choice(self):
        """Молча подставить второй клон хуже ошибки (§ поправка #1031)."""
        seen = []

        def cap(repo):
            seen.append(repo)
            return (_shallow()(repo) if repo == "/shallow/first"
                    else _complete()(repo))

        fake = mock.Mock(returncode=0, stdout="3703\n")
        with mock.patch.object(self.m.subprocess, "run", return_value=fake):
            out = self.m.build_git_index_lag_section(
                capability=cap, clone_order=["/shallow/first", "/full/second"])
        self.assertEqual(seen, ["/shallow/first", "/full/second"],
                         "порядок ОБЪЯВЛЕН: спрашивать надо в нём")
        self.assertIn("**3703**", out)
        self.assertIn("ВЫБОР НАПЕЧАТАН", out)
        self.assertIn("/full/second", out, "выбранный граф обязан быть НАЗВАН")
        self.assertIn("/shallow/first", out, "отвергнутый обязан быть НАЗВАН")

    def test_a_missing_seam_is_UNMEASURED_not_trust_in_any_graph(self):
        """«Шва нет» — третий исход с причиной, а не молчаливое доверие графу."""
        # Клон СУЩЕСТВУЮЩИЙ по той же причине, что и у сцены выше: иначе отказ
        # пришёл бы от проверки наличия вершины, а не от отсутствия шва.
        out = self.m.build_git_index_lag_section(
            capability=lambda repo: {"state": "unmeasured", "repo": repo,
                                     "reason": "дверь способности клона не ввезена"},
            clone_order=[self.m.PROJECT_ROOT])
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertIn("не ввезена", out)
        self.assertNotIn("отстаёт от origin/main на **", out)

    def test_the_capability_door_is_the_imported_seam_not_a_local_copy(self):
        """Своя копия пускала бы через себя ровно те клоны, из-за которых нужна."""
        src = _SCRIPT.read_text(encoding="utf-8")
        self.assertIn(
            "from spa_core.monitoring.acceptance_tree_lineage import history_completeness",
            src, "дверь способности обязана быть ВВЕЗЕНА, а не переписана")
        self.assertNotIn("--is-shallow-repository", src,
                         "своего разбора усечённости здесь быть не должно")

    def test_a_full_clone_that_lacks_our_tip_is_UNMEASURED_not_a_count(self):
        """Полнота графа и наличие НАШЕЙ вершины — РАЗНЫЕ вопросы.

        Прод-дерево могло уехать локальным коммитом, которого в зеркале нет:
        `rev-list` тогда ответил бы об ином, а не о нас.
        """
        def run(args, **kw):
            if args[1] == "cat-file":
                return mock.Mock(returncode=1, stdout="")
            return mock.Mock(returncode=0, stdout="deadbeefcafe\n")

        with mock.patch.object(self.m.subprocess, "run", side_effect=run):
            out = self.m.build_git_index_lag_section(
                capability=_complete(), clone_order=["/full/but/foreign"])
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertIn("в нём НЕТ", out)
        self.assertNotIn("отстаёт от origin/main на **", out)

    def test_the_tip_presence_is_asked_by_RETURN_CODE_not_by_output(self):
        """`cat-file -e` на успехе МОЛЧИТ (урок ADR-1112 п. 4).

        Пустой вывод при коде 0 обязан читаться как «объект ЕСТЬ»; прочти его как
        «пусто ⇒ нет» — и починка превратилась бы в вечное НЕ ИЗМЕРЕНО.
        """
        def run(args, **kw):
            if args[1] == "cat-file":
                return mock.Mock(returncode=0, stdout="")      # успех МОЛЧИТ
            if args[1] == "rev-list":
                return mock.Mock(returncode=0, stdout="3703\n")
            return mock.Mock(returncode=0, stdout="deadbeefcafe\n")

        with mock.patch.object(self.m.subprocess, "run", side_effect=run):
            out = self.m.build_git_index_lag_section(
                capability=_complete(), clone_order=["/full/clone"])
        self.assertIn("**3703**", out)

    def test_the_tip_is_resolved_once_in_the_production_clone(self):
        """`HEAD` в чужом клоне означал бы ДРУГУЮ вершину (урок ADR-1112 п. 4)."""
        calls = []

        def run(args, **kw):
            calls.append((tuple(args), kw.get("cwd")))
            if args[1] == "cat-file":
                return mock.Mock(returncode=0, stdout="")
            if args[1] == "rev-list":
                return mock.Mock(returncode=0, stdout="3703\n")
            return mock.Mock(returncode=0, stdout="deadbeefcafe\n")

        with mock.patch.object(self.m.subprocess, "run", side_effect=run):
            self.m.build_git_index_lag_section(
                capability=_complete(), clone_order=["/full/clone"])
        tips = [c for c in calls if c[0][:3] == ("git", "rev-parse", "HEAD")]
        self.assertEqual([c[1] for c in tips], [self.m.PROJECT_ROOT],
                         "вершину спрашивают РОВНО один раз и РОВНО у прод-клона")
        counts = [c for c in calls if c[0][1] == "rev-list"]
        self.assertTrue(counts, "счёт отставания обязан идти через rev-list")
        self.assertEqual(counts[0][1], "/full/clone",
                         "считать обязан ВЫБРАННЫЙ граф, а не прод-клон")
        self.assertIn("deadbeefcafe..origin/main", counts[0][0],
                      "диапазон обязан идти от НЕИЗМЕНЯЕМОГО sha прод-вершины")

    def test_an_unreadable_tip_is_not_read_as_a_zero_lag(self):
        """Инв. #17: «вершину не назвали» ≠ «отставания нет».

        **Сверяется и ПРИЧИНА, а не только род исхода** — иначе мутация «падение
        git читается как пустая строка» эту сцену переживала: `head_sha=""` тоже
        ложно, вердикт тоже «НЕ ИЗМЕРЕНО», но причина печаталась чужая («ни один
        клон не способен»), то есть вина возлагалась на графы при исправных
        графах. Это ровно класс ADR-1221: вердикт честен, а причина при нём
        выдумана.
        """
        with mock.patch.object(self.m.subprocess, "run",
                               side_effect=OSError("git недоступен")):
            out = self.m.build_git_index_lag_section(capability=_complete())
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertNotIn("отстаёт от origin/main на **0**", out)
        self.assertIn("git не назвал вершину", out,
                      "причина обязана назвать НЕПРОЧИТАННУЮ ВЕРШИНУ, а не клоны")

    def test_an_exception_while_asking_for_the_tip_object_is_not_a_yes(self):
        """`cat-file` УПАЛ — это НЕ «объект есть».

        Дверь кода возврата обязана отдать «не измерено» (`None`), а не 0:
        иначе полный, но чужой клон объявлялся бы держащим нашу вершину, и
        `rev-list` печатал бы число о ДРУГОМ графе. Сцена различающая: вершина
        разрешается успешно, падает РОВНО вопрос о её наличии.
        """
        def run(args, **kw):
            if args[1] == "cat-file":
                raise OSError("git упал ровно здесь")
            if args[1] == "rev-list":
                return mock.Mock(returncode=0, stdout="3703\n")
            return mock.Mock(returncode=0, stdout="deadbeefcafe\n")

        with mock.patch.object(self.m.subprocess, "run", side_effect=run):
            out = self.m.build_git_index_lag_section(
                capability=_complete(), clone_order=["/full/clone"])
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertNotIn("**3703**", out)
        self.assertIn("в нём НЕТ", out)

    def test_a_present_mirror_with_an_unreadable_tip_is_not_called_absent(self):
        """Третий исход у САМОЙ строки зеркала (инв. #17).

        «Зеркала нет» и «зеркало есть, вершину не прочли» — РАЗНЫЕ наблюдения, и
        первое сказало бы сессии, что сверяться не с чем, когда сверяться есть с чем.
        """
        def run(args, **kw):
            if kw.get("cwd") == self.m.MIRROR_ROOT:
                return mock.Mock(returncode=128, stdout="")
            if args[1] == "cat-file":
                return mock.Mock(returncode=0, stdout="")
            if args[1] == "rev-list":
                return mock.Mock(returncode=0, stdout="3703\n")
            return mock.Mock(returncode=0, stdout="deadbeefcafe\n")

        with mock.patch.object(self.m.os.path, "isdir", return_value=True):
            with mock.patch.object(self.m.subprocess, "run", side_effect=run):
                out = self.m.build_git_index_lag_section(
                    capability=_complete(), clone_order=["/full/clone"])
        self.assertIn("вершина", out)
        self.assertIn("НЕ ИЗМЕРЕНА", out)
        self.assertNotIn("**отсутствует**", out)


class TestTheCapabilityDoorItself(unittest.TestCase):
    """Сцены для `_history_capability` — на НАСТОЯЩИХ клонах, созданных сценой.

    Про глубину клона нельзя спросить «вообще»: это свойство КОНКРЕТНОГО клона, и
    спросить его у клона, в котором идёт прогон, значило бы отдать вердикт теста
    хосту (§ «GIT-ОКРУЖЕНИЕ в тестах» в `.claude/rules/deployment.md`: на
    `ubuntu-latest` умолчание `fetch-depth` — **1**). Поэтому сцена создаёт оба
    клона сама, и имя ветки — ВХОД `git init -b`, а не `init.defaultBranch` хоста.
    """

    @staticmethod
    def _git(*args, cwd):
        import subprocess as sp
        r = sp.run(["git", *args], cwd=str(cwd), capture_output=True, text=True,
                   timeout=60)
        if r.returncode != 0:
            raise AssertionError(
                "предпосылка сцены НЕ ОБЕСПЕЧЕНА: git {} в {} вышел {}: {}".format(
                    " ".join(args), cwd, r.returncode, r.stderr.strip()))
        return r.stdout.strip()

    def setUp(self):
        self.m = _mod()

    def test_a_complete_clone_is_called_complete(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            full = Path(td) / "full"
            full.mkdir()
            self._git("init", "-b", "main", cwd=full)
            self._git("-c", "user.email=t@t", "-c", "user.name=t",
                      "commit", "--allow-empty", "-m", "one", cwd=full)
            got = self.m._history_capability(str(full))
        self.assertEqual(got["state"], "complete")
        self.assertEqual(got["repo"], str(full))

    def test_a_shallow_clone_is_called_shallow_and_carries_its_reason(self):
        """Положительный контроль НАСТОЯЩЕЙ аварии: именно такой клон врал числом."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            full = Path(td) / "full"
            full.mkdir()
            self._git("init", "-b", "main", cwd=full)
            for i in range(3):
                self._git("-c", "user.email=t@t", "-c", "user.name=t",
                          "commit", "--allow-empty", "-m", "c{}".format(i), cwd=full)
            shallow = Path(td) / "shallow"
            self._git("clone", "--depth", "1", "-b", "main",
                      "file://{}".format(full), str(shallow), cwd=td)
            got = self.m._history_capability(str(shallow))
        self.assertEqual(got["state"], "shallow",
                         "усечённый клон, объявленный полным, и есть предмет ADR-1229")
        self.assertIn("reason", got)
        self.assertNotIn("reachable_from_head", got,
                         "у неспособного клона числа быть не должно — его и печатали")

    def test_a_broken_seam_import_is_UNMEASURED_with_a_named_cause(self):
        """Отсутствие шва — третий исход, а не доверие любому графу."""
        import builtins
        real = builtins.__import__

        def boom(name, *a, **kw):
            if name == "spa_core.monitoring.acceptance_tree_lineage":
                raise ImportError("шва нет")
            return real(name, *a, **kw)

        with mock.patch.object(builtins, "__import__", side_effect=boom):
            got = self.m._history_capability("/anything")
        self.assertEqual(got["state"], "unmeasured")
        self.assertIn("не ввезена", got["reason"])
