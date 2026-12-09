"""ADR-1227 — вопрос об ИСТОРИИ пути задаётся клону, СПОСОБНОМУ ответить.

Положительный контроль у каждой проверки — воспроизведение настоящей аварии
2026-12-09 (цикл #1392, живое прод-дерево). `git log <ref> -- <путь>` на усечённом
графе возвращает ПУСТО кодом возврата **0** и без предупреждения: граница усечения
беспарентна, истории за ней нет вовсе. `origin_view.path_ever_on_ref` выдавал это
«пусто» за ИЗМЕРЕННОЕ «пути никогда не было», и читатель
`owner_decision_pending._scan_branch_queue` докладывал **6** потерянных вопросов
владельца, из которых ОДИН был фантомом — собственный тест-зонд
`owner-decision-test-prizrak-ne-rozhdaetsya`, снятый с `main` коммитом `029627b46`.
Корзина «снято намеренно» стояла при этом на **0**: на усечённом клоне признак
`ever_on_base` был мёртв ЦЕЛИКОМ.

Имя ветки в сценах объявлено ВХОДОМ (`git init -b`) — § «GIT-ОКРУЖЕНИЕ в тестах»
`.claude/rules/deployment.md`: `init.defaultBranch` у хоста не объявлен, и Apple Git
даёт `main`, а git на `ubuntu-latest` — `master`.
"""
from __future__ import annotations

import ast
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spa_core.owner_queue import origin_view as ov  # noqa: E402

BRANCH = "main"
REL = "nimbalyst-local/tracker"
CARD = "owner-decision-prizrak"
CARD_TEXT = ("---\ntracker: owner-decision\nstatus: needs-owner\n---\n\n"
             "# Вопрос владельцу\n")


def _run(*args: str, cwd: Path) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} в {cwd}: {p.stderr.strip()}")
    return p.stdout


def _full_repo(tmp: Path) -> Path:
    """Полный клон: карточка ПОЯВИЛАСЬ и была СНЯТА, затем ещё коммиты."""
    repo = tmp / "origin"
    (repo / REL).mkdir(parents=True)
    _run("init", "-b", BRANCH, cwd=repo)
    _run("config", "user.email", "t@t", cwd=repo)
    _run("config", "user.name", "t", cwd=repo)
    (repo / "README.md").write_text("x\n", encoding="utf-8")
    # git пустых каталогов не хранит, а `_locate` без каталога очереди отказывает:
    # сцена умерла бы РАНЬШЕ предмета (ранний отказ ВЫШЕ переписывает сцену НИЖЕ).
    (repo / REL / ".keep").write_text("", encoding="utf-8")
    _run("add", "-A", cwd=repo)
    _run("commit", "-m", "base", cwd=repo)
    card = repo / REL / f"{CARD}.md"
    card.write_text(CARD_TEXT, encoding="utf-8")
    _run("add", "-A", cwd=repo)
    _run("commit", "-m", "карточка пришла", cwd=repo)
    card.unlink()
    _run("add", "-A", cwd=repo)
    _run("commit", "-m", "карточка снята НАМЕРЕННО", cwd=repo)
    for i in range(3):  # коммиты поверх, чтобы глубина 1 отрезала историю карточки
        (repo / f"f{i}.txt").write_text(f"{i}\n", encoding="utf-8")
        _run("add", "-A", cwd=repo)
        _run("commit", "-m", f"later {i}", cwd=repo)
    return repo


def _shallow_clone(tmp: Path, origin: Path) -> Path:
    dest = tmp / "shallow"
    _run("clone", "--depth=1", "--no-local", f"file://{origin}", str(dest), cwd=tmp)
    return dest


def _full_clone(tmp: Path, origin: Path) -> Path:
    dest = tmp / "full"
    _run("clone", "--no-local", f"file://{origin}", str(dest), cwd=tmp)
    return dest


class ShallowCloneCannotAnswerAboutHistory(unittest.TestCase):
    """Авария воспроизводится, и дверь её ловит. Обе половины на одной сцене."""

    @classmethod
    def setUpClass(cls) -> None:
        import tempfile
        cls._tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls._tmp.name)
        cls.origin = _full_repo(tmp)
        cls.shallow = _shallow_clone(tmp, cls.origin)
        cls.full = _full_clone(tmp, cls.origin)
        cls.path = f"{REL}/{CARD}.md"
        cls.base = _run("rev-parse", "--verify", f"origin/{BRANCH}^{{commit}}",
                        cwd=cls.full).strip()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_the_bomb_is_real_git_answers_empty_with_code_zero(self) -> None:
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ сцены: без него проверка ниже ничего не значит."""
        p = subprocess.run(["git", "-C", str(self.shallow), "log", "--format=%H",
                            "-1", f"origin/{BRANCH}", "--", self.path],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0,
                         "сцена не воспроизводит аварию: git на усечённом клоне обязан "
                         "выйти УСПЕШНО — именно успех и делал ответ невидимым")
        self.assertEqual(p.stdout.strip(), "",
                         "сцена не воспроизводит аварию: усечённый клон обязан отдать "
                         "ПУСТО про путь, чья история за границей усечения")
        self.assertTrue(subprocess.run(
            ["git", "-C", str(self.full), "log", "--format=%H", "-1",
             f"origin/{BRANCH}", "--", self.path],
            capture_output=True, text=True).stdout.strip(),
            "обратная половина сцены мертва: полный клон ОБЯЗАН видеть историю пути")

    def test_the_door_refuses_instead_of_answering_never(self) -> None:
        with self.assertRaises(ov.Unmeasured) as ctx:
            ov.path_ever_on_ref(self.shallow, f"origin/{BRANCH}", self.path)
        why = str(ctx.exception)
        self.assertIn("УСЕЧЁН", why, "отказ без НАЗВАННОЙ причины — та же тишина")
        self.assertIn(str(self.shallow), why, "причина обязана назвать КЛОН")

    def test_the_door_still_answers_on_a_capable_clone(self) -> None:
        """Обратная половина: починка не превратила дверь в вечный отказ."""
        self.assertIs(ov.path_ever_on_ref(self.full, f"origin/{BRANCH}", self.path), True,
                      "путь БЫЛ на ref и снят — полный клон обязан сказать True")
        self.assertIs(ov.path_ever_on_ref(self.full, f"origin/{BRANCH}",
                                          f"{REL}/nikogda-ne-bylo.md"), False,
                      "измеренное «не было» обязано остаться ОТВЕТОМ, а не отказом")

    def test_choice_prefers_the_declared_order_and_names_the_rejected(self) -> None:
        repo, rejected = ov.pick_history_clone([self.shallow, self.full], self.base)
        self.assertEqual(repo, self.full, "выбран обязан быть СПОСОБНЫЙ клон")
        self.assertEqual([r for r, _ in rejected], [str(self.shallow)],
                         "отвергнутый кандидат обязан быть НАЗВАН, а не проглочен")
        self.assertIn("УСЕЧЁН", rejected[0][1])
        first, rej_first = ov.pick_history_clone([self.full, self.shallow], self.base)
        self.assertEqual((first, rej_first), (self.full, ()),
                         "порядок ОБЪЯВЛЕН: способный первый кандидат берётся сразу")

    def test_choice_refuses_when_no_candidate_can_answer(self) -> None:
        with self.assertRaises(ov.Unmeasured) as ctx:
            ov.pick_history_clone([self.shallow, Path("/nope/absent")], self.base)
        why = str(ctx.exception)
        self.assertIn("УСЕЧЁН", why)
        self.assertIn("нет на диске", why,
                      "у КАЖДОГО отвергнутого своя причина: «усечён» и «нет вовсе» — "
                      "разные состояния, склейка прячет одно из них")

    def test_a_missing_seam_is_unmeasured_not_trust_in_any_graph(self) -> None:
        """Шва нет ⇒ третий исход. Подстановка «клон годен» вернула бы аварию."""
        import unittest.mock as mock
        with mock.patch.dict(sys.modules,
                             {"spa_core.monitoring.acceptance_tree_lineage": object()}):
            with self.assertRaises(ov.Unmeasured) as ctx:
                ov.path_ever_on_ref(self.full, f"origin/{BRANCH}", self.path)
            self.assertIn("не ввезена", str(ctx.exception),
                          "причина обязана назвать ИМЕННО отсутствие двери")
            with self.assertRaises(ov.Unmeasured) as ctx2:
                ov.pick_history_clone([self.full], self.base)
            self.assertIn("не ввезена", str(ctx2.exception))

    def test_a_full_clone_without_the_base_commit_is_rejected_too(self) -> None:
        """Способность — ДВА вопроса, и второй из первого не следует.

        Вопрос задаётся НЕИЗМЕНЯЕМОМУ sha, а не ссылке по имени (ADR-1112 п. 4):
        новое чтение `origin/<ветка>` по имени было бы ростом долга непроверенных
        чтений, и живой гейт доставки отказал первой редакции именно за это.
        """
        absent = "0" * 40  # коммита с таким sha нет ни в одном клоне
        with self.assertRaises(ov.Unmeasured) as ctx:
            ov.pick_history_clone([self.full], absent)
        why = str(ctx.exception)
        self.assertIn("НЕТ", why, "полный клон без базового коммита ответил бы «не было» "
                                  "так же уверенно и так же мимо — только о ДРУГОМ main")
        self.assertIn(absent[:12], why, "причина обязана назвать КОММИТ")


class BranchScanAsksTheCapableCloneEndToEnd(unittest.TestCase):
    """РАЗЛИЧАЮЩАЯ сцена для ПРОВОДКИ: карточка, бывшая на базе, против никогда не бывшей.

    Без неё мутации «спрашивать канонический клон» и «объявить исход измеренным»
    выживают, ничего не меняя: сцена, у которой обе карточки одинаковы, мутацию не
    различает (урок циклов #1202 / #1217 / #1385).
    """

    WAS = "owner-decision-byla-i-snyata"
    NEVER = "owner-decision-nikogda-ne-byla"

    @classmethod
    def setUpClass(cls) -> None:
        import tempfile
        cls._tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls._tmp.name)
        origin = tmp / "origin"
        (origin / REL).mkdir(parents=True)
        _run("init", "-b", BRANCH, cwd=origin)
        _run("config", "user.email", "t@t", cwd=origin)
        _run("config", "user.name", "t", cwd=origin)
        (origin / "README.md").write_text("x\n", encoding="utf-8")
        # Каталог очереди обязан СУЩЕСТВОВАТЬ на вершине базы: git пустых каталогов
        # не хранит, а `_locate` без каталога отказывает — сцена умерла бы раньше
        # предмета (ранний отказ ВЫШЕ переписывает сцену НИЖЕ).
        (origin / REL / ".keep").write_text("", encoding="utf-8")
        _run("add", "-A", cwd=origin)
        _run("commit", "-m", "base", cwd=origin)
        was = origin / REL / f"{cls.WAS}.md"
        was.write_text(CARD_TEXT, encoding="utf-8")
        _run("add", "-A", cwd=origin)
        _run("commit", "-m", "карточка пришла на базу", cwd=origin)
        was.unlink()
        _run("add", "-A", cwd=origin)
        _run("commit", "-m", "и снята НАМЕРЕННО", cwd=origin)
        _run("checkout", "-b", "feature", cwd=origin)
        was.write_text(CARD_TEXT, encoding="utf-8")
        (origin / REL / f"{cls.NEVER}.md").write_text(CARD_TEXT, encoding="utf-8")
        _run("add", "-A", cwd=origin)
        _run("commit", "-m", "обе карточки на ветке", cwd=origin)
        _run("checkout", BRANCH, cwd=origin)
        for i in range(3):  # глубина 1 обязана отрезать историю карточки WAS
            (origin / f"f{i}.txt").write_text(f"{i}\n", encoding="utf-8")
            _run("add", "-A", cwd=origin)
            _run("commit", "-m", f"later {i}", cwd=origin)
        cls.origin = origin
        cls.shallow = tmp / "canon"
        _run("clone", "--depth=1", "--no-single-branch", "--no-local",
             f"file://{origin}", str(cls.shallow), cwd=tmp)
        cls.mirror = tmp / "mirror"
        _run("clone", "--no-local", f"file://{origin}", str(cls.mirror), cwd=tmp)
        cls.tracker = cls.shallow / REL

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _scan(self):
        return ov.branch_only_cards(self.tracker, base_ref=f"origin/{BRANCH}",
                                    namespace="refs/remotes/origin")

    def test_the_scene_discriminates_at_all(self) -> None:
        """Контроль сцены: канонический клон УСЕЧЁН, зеркало ПОЛНОЕ, обе карточки найдены."""
        self.assertEqual(_run("rev-parse", "--is-shallow-repository",
                              cwd=self.shallow).strip(), "true")
        self.assertEqual(_run("rev-parse", "--is-shallow-repository",
                              cwd=self.mirror).strip(), "false")
        import os
        os.environ[ov.HISTORY_MIRROR_ENV] = str(self.mirror)
        try:
            ids = {c.card_id for c in self._scan().cards}
        finally:
            os.environ.pop(ov.HISTORY_MIRROR_ENV, None)
        self.assertEqual(ids, {self.WAS, self.NEVER},
                         "сцена мертва: обе карточки обязаны найтись только на ветке")

    def test_capable_mirror_restores_the_distinction(self) -> None:
        import os
        os.environ[ov.HISTORY_MIRROR_ENV] = str(self.mirror)
        try:
            scan = self._scan()
        finally:
            os.environ.pop(ov.HISTORY_MIRROR_ENV, None)
        by = {c.card_id: c for c in scan.cards}
        self.assertEqual(scan.history_repo, str(self.mirror),
                         "историю обязан отвечать СПОСОБНЫЙ клон, и выбор ПЕЧАТАЕТСЯ")
        # Пути сверяются РАЗРЕШЁННЫМИ: на macOS `/var` — ссылка на `/private/var`,
        # и корень приходит из `git rev-parse --show-toplevel`, то есть настоящим.
        self.assertEqual([str(Path(r).resolve()) for r, _ in scan.history_rejected],
                         [str(self.shallow.resolve())],
                         "отвергнутый канонический клон обязан быть НАЗВАН")
        self.assertIs(by[self.WAS].ever_on_base, True,
                      "карточка БЫЛА на базе и снята намеренно — это НЕ потеря")
        self.assertIs(by[self.WAS].ever_on_base_measured, True)
        self.assertIs(by[self.NEVER].ever_on_base, False,
                      "карточка не была на базе НИ МИНУТЫ — это потеря, и она ИЗМЕРЕНА")
        self.assertIs(by[self.NEVER].ever_on_base_measured, True)
        self.assertEqual(scan.unreadable, (),
                         "способный клон ответил — нечитаемых быть не должно")

    def test_without_a_capable_clone_every_card_is_unmeasured_with_a_reason(self) -> None:
        """Обратная половина: зеркала нет ⇒ третий исход, а не уверенное «не было»."""
        import os
        os.environ[ov.HISTORY_MIRROR_ENV] = str(Path(self._tmp.name) / "net-takogo")
        try:
            scan = self._scan()
        finally:
            os.environ.pop(ov.HISTORY_MIRROR_ENV, None)
        self.assertIsNone(scan.history_repo,
                          "способного клона нет — выдумывать его запрещено")
        self.assertTrue(all(not c.ever_on_base_measured for c in scan.cards),
                        "усечённый клон обязан дать НЕ ИЗМЕРЕНО у КАЖДОЙ карточки")
        self.assertEqual(len(scan.unreadable), len(scan.cards),
                         "у каждой неизмеренной карточки обязана быть СВОЯ причина")
        why = " ".join(r for _, r in scan.unreadable)
        self.assertIn("УСЕЧЁН", why)
        self.assertIn("нет на диске", why,
                      "обе причины обязаны дойти: «усечён» и «зеркала нет» — разные")


class ACapableCanonicalCloneIsAskedFirst(unittest.TestCase):
    """Порядок ОБЪЯВЛЕН: о своём `main` отвечает свой клон, пока он способен.

    Без этой сцены мутация «спрашивать зеркало первым» ЭКВИВАЛЕНТНА — в сцене с
    усечённым каноном оба порядка выбирают зеркало. Свойство же существенное:
    зеркало может отставать, и отвечать о ЧУЖОМ `main`, имея свой, нельзя.
    """

    @classmethod
    def setUpClass(cls) -> None:
        import tempfile
        cls._tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls._tmp.name)
        cls.origin = _full_repo(tmp)
        cls.canon = _full_clone(tmp, cls.origin)          # канон ПОЛНЫЙ
        cls.mirror = _shallow_clone(tmp, cls.origin)      # зеркало усечено нарочно
        cls.tracker = cls.canon / REL

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_canonical_clone_answers_when_it_can(self) -> None:
        import os
        os.environ[ov.HISTORY_MIRROR_ENV] = str(self.mirror)
        try:
            scan = ov.branch_only_cards(self.tracker, base_ref=f"origin/{BRANCH}",
                                        namespace="refs/remotes/origin")
        finally:
            os.environ.pop(ov.HISTORY_MIRROR_ENV, None)
        self.assertEqual(Path(scan.history_repo).resolve(), self.canon.resolve(),
                         "способный канонический клон обязан отвечать САМ: иначе "
                         "ответ пришёл бы о чужом main, и молча")
        self.assertEqual(scan.history_rejected, (),
                         "отвергать некого — канон ответил первым")


class ALaggingMirrorIsRejectedBecauseItWouldAnswerAboutAnotherMain(unittest.TestCase):
    """Зеркало ПОЛНОЕ, но базового коммита в нём НЕТ — спрашивать его бессмысленно.

    РАЗЛИЧАЮЩАЯ сцена для второго вопроса способности. Без неё мутация «передать
    ИМЯ ссылки вместо неизменяемого sha» ЭКВИВАЛЕНТНА: когда `origin/main` в обоих
    клонах указывает на один коммит, ответ не меняется. Здесь зеркало отстало, и
    по ИМЕНИ оно разрешило бы СВОЙ `origin/main` — то есть ответило бы о ДРУГОМ
    `main`, молча. По sha оно ОТВЕРГАЕТСЯ с названной причиной.
    """

    @classmethod
    def setUpClass(cls) -> None:
        import tempfile
        cls._tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls._tmp.name)
        origin = tmp / "origin"
        (origin / REL).mkdir(parents=True)
        _run("init", "-b", BRANCH, cwd=origin)
        _run("config", "user.email", "t@t", cwd=origin)
        _run("config", "user.name", "t", cwd=origin)
        (origin / "README.md").write_text("x\n", encoding="utf-8")
        (origin / REL / ".keep").write_text("", encoding="utf-8")
        _run("add", "-A", cwd=origin)
        _run("commit", "-m", "base", cwd=origin)
        _run("checkout", "-b", "feature", cwd=origin)
        (origin / REL / "owner-decision-tolko-na-vetke.md").write_text(CARD_TEXT, encoding="utf-8")
        _run("add", "-A", cwd=origin)
        _run("commit", "-m", "карточка только на ветке", cwd=origin)
        _run("checkout", BRANCH, cwd=origin)
        # зеркало снимается СЕЙЧАС — и потому НЕ СОДЕРЖИТ коммитов, пришедших ниже
        cls.mirror = tmp / "mirror"
        _run("clone", "--no-local", f"file://{origin}", str(cls.mirror), cwd=tmp)
        for i in range(3):
            (origin / f"f{i}.txt").write_text(f"{i}\n", encoding="utf-8")
            _run("add", "-A", cwd=origin)
            _run("commit", "-m", f"позже зеркала {i}", cwd=origin)
        cls.canon = tmp / "canon"
        _run("clone", "--depth=1", "--no-single-branch", "--no-local",
             f"file://{origin}", str(cls.canon), cwd=tmp)
        cls.tracker = cls.canon / REL
        cls.base = _run("rev-parse", "--verify", f"origin/{BRANCH}^{{commit}}",
                        cwd=cls.canon).strip()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_the_scene_discriminates_at_all(self) -> None:
        """Контроль: зеркало ПОЛНОЕ, но базового коммита в нём НЕТ, а имя — есть."""
        self.assertEqual(_run("rev-parse", "--is-shallow-repository",
                              cwd=self.mirror).strip(), "false",
                         "зеркало обязано пройти ПЕРВЫЙ вопрос способности")
        import subprocess as sp
        self.assertNotEqual(sp.run(["git", "-C", str(self.mirror), "cat-file", "-e",
                                    f"{self.base}^{{commit}}"],
                                   capture_output=True).returncode, 0,
                            "сцена мертва: зеркало не должно СОДЕРЖАТЬ базовый коммит")
        self.assertEqual(sp.run(["git", "-C", str(self.mirror), "rev-parse", "--verify",
                                 "--quiet", f"origin/{BRANCH}"],
                                capture_output=True).returncode, 0,
                         "сцена мертва: по ИМЕНИ зеркало обязано отвечать — именно этим "
                         "мутация «передать имя» и жила бы")

    def test_sha_rejects_it_and_the_reason_names_the_commit(self) -> None:
        with self.assertRaises(ov.Unmeasured) as ctx:
            ov.pick_history_clone([self.mirror], self.base)
        why = str(ctx.exception)
        self.assertIn("НЕТ", why)
        self.assertIn("ДРУГОМ main", why,
                      "причина обязана назвать ВРЕД, а не только факт")

    def test_the_scan_calls_it_unmeasured_rather_than_answering_about_another_main(self) -> None:
        import os
        os.environ[ov.HISTORY_MIRROR_ENV] = str(self.mirror)
        try:
            scan = ov.branch_only_cards(self.tracker, base_ref=f"origin/{BRANCH}",
                                        namespace="refs/remotes/origin")
        finally:
            os.environ.pop(ov.HISTORY_MIRROR_ENV, None)
        self.assertTrue(scan.cards, "сцена мертва: карточка на ветке обязана найтись")
        self.assertIsNone(scan.history_repo,
                          "ни канон (усечён), ни отставшее зеркало (нет коммита) "
                          "отвечать не способны — выдумывать клон запрещено")
        self.assertTrue(all(not c.ever_on_base_measured for c in scan.cards),
                        "ответ о ЧУЖОМ main хуже отсутствия ответа: обязано быть "
                        "НЕ ИЗМЕРЕНО")
        self.assertIn("НЕТ", " ".join(r for _, r in scan.unreadable))


class TheCapabilityDoorIsSingle(unittest.TestCase):
    """Своей копии вопроса о способности у `origin_view` нет — меряется AST."""

    def test_origin_view_imports_the_seam_and_does_not_reimplement_it(self) -> None:
        src = (ROOT / "spa_core/owner_queue/origin_view.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        # Судится КАЖДОЕ СВЯЗЫВАНИЕ имени, а не файл целиком. Первая редакция
        # спрашивала `a.name` и собирала ОБЪЕДИНЕНИЕ мест ввоза — мутация
        # «подменить ОДНУ из двух дверей псевдонимом»
        # (`from …call_provenance import call_provenance as history_completeness`)
        # её ПЕРЕЖИЛА: второе место ввоза держало ответ верным. Это ровно подмена
        # «файл/модуль» вместо «зов/связывание», названная заказом G1183 п. 4.
        sites = [(n.module, a.asname or a.name)
                 for n in ast.walk(tree)
                 if isinstance(n, ast.ImportFrom) and n.module
                 for a in n.names]
        bound = {mod for mod, name in sites if name == "history_completeness"}
        self.assertEqual(bound, {"spa_core.monitoring.acceptance_tree_lineage"},
                         "дверь способности обязана быть ЕДИНСТВЕННОЙ (шов ADR-918): "
                         "своя копия пускала бы через себя ровно те клоны, из-за "
                         "которых вопрос и понадобился")
        self.assertGreaterEqual(
            sum(1 for _, name in sites if name == "history_completeness"), 2,
            "вопрос о способности задают ДВЕ двери (путь и выбор клона) — "
            "исчезновение места ввоза обязано быть видно, а не схлопнуться в множество")
        literals = [n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and "--is-shallow-repository" in n.value]
        self.assertEqual(literals, [],
                         "подстрока запрещена, но здесь судится ЛИТЕРАЛ подкоманды: "
                         f"свой зов git найден {len(literals)} раз(а)")


class TheReaderSeparatesUnmeasuredFromLost(unittest.TestCase):
    """`False` из-за усечения не имеет права сидеть в числе ПОТЕРЯННЫХ."""

    def test_branch_card_defaults_to_measured(self) -> None:
        card = ov.BranchCard(card_id="x", tracker_type="owner-decision",
                             status="needs-owner", title="t", branches=("b",),
                             ever_on_base=False)
        self.assertIs(card.ever_on_base_measured, True,
                      "умолчание обязано остаться «измерено»: иначе каждый прежний "
                      "вызывающий молча переехал бы в НЕ ИЗМЕРЕНО")

    def test_unmeasured_card_leaves_count_and_keeps_its_reason(self) -> None:
        from spa_core.monitoring import owner_decision_pending as odp

        scan = ov.BranchScan(
            base_ref="origin/main", base_sha="deadbee", branches_read=("b",),
            unreadable=(("origin/main:fantom", "клон УСЕЧЁН (shallow)"),),
            cards=(
                ov.BranchCard(card_id="fantom", tracker_type="owner-decision",
                              status="needs-owner", title="ф", branches=("b",),
                              ever_on_base=False, ever_on_base_measured=False),
                ov.BranchCard(card_id="poterya", tracker_type="owner-decision",
                              status="needs-owner", title="п", branches=("b",),
                              ever_on_base=False),
            ),
            history_repo="/mirror", history_rejected=(("/prod", "УСЕЧЁН"),))

        import unittest.mock as mock
        with mock.patch.object(ov, "branch_only_cards", lambda *a, **k: scan):
            out = odp._scan_branch_queue(Path("/tmp/nonexistent-tracker"))

        self.assertEqual(out["count"], 1, "в ПОТЕРЯННЫХ обязана остаться только "
                                         "карточка с ИЗМЕРЕННЫМ отсутствием")
        self.assertEqual([c["card_id"] for c in out["cards"]], ["poterya"])
        self.assertEqual(out["history_unmeasured_count"], 1)
        self.assertEqual(out["history_unmeasured"][0]["card_id"], "fantom")
        self.assertIn("УСЕЧЁН", out["history_unmeasured"][0]["reason"],
                      "третий исход без причины СЛОВАМИ — это тишина с номером")
        self.assertEqual(out["history_repo"], "/mirror",
                         "о чьём main ответили — обязано быть НАПЕЧАТАНО")
        self.assertEqual(out["history_repo_rejected"],
                         [{"repo": "/prod", "reason": "УСЕЧЁН"}])

    def test_measured_absence_is_still_a_finding(self) -> None:
        """Обратная половина: починка не погасила настоящую потерю."""
        from spa_core.monitoring import owner_decision_pending as odp

        scan = ov.BranchScan(
            base_ref="origin/main", base_sha="deadbee", branches_read=("b",),
            unreadable=(), cards=(
                ov.BranchCard(card_id="poterya", tracker_type="owner-decision",
                              status="needs-owner", title="п", branches=("b",),
                              ever_on_base=False),),
            history_repo="/mirror")
        import unittest.mock as mock
        with mock.patch.object(ov, "branch_only_cards", lambda *a, **k: scan):
            out = odp._scan_branch_queue(Path("/tmp/nonexistent-tracker"))
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["history_unmeasured_count"], 0,
                         "ноль ИЗМЕРЕННЫЙ обязан остаться нулём, а не стать вилкой")


if __name__ == "__main__":
    unittest.main()
