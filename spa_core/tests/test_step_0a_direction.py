"""Ось НАПРАВЛЕНИЯ расхождения у шага 0a (ADR-1218).

# FROZEN-DATE-OK: injected-clock — якорь `NOW` уезжает `build_report(now=...)` аргументом, и
# отметка самого объявления вычисляется ОТ него же (`_ts`), то есть закреплены ОБЕ стороны
# сравнения свежести. Стенных часов ни одна сцена не спрашивает.

Предмет — вопрос, которого у вердикта `differs` не было: В КАКУЮ СТОРОНУ рабочая копия
расходится с базой. Вердикт верен в обе стороны одинаково, а предписанное им действие
(«сверить руками и поднять») для ОТСТАВШЕЙ копии разрушительно: подъём целым файлом увёз бы
на базу версию без строк, которые там уже есть. Замер #1383 — 12 находок «НЕ ДОСТАВЛЕНО» из
12 оказались отставшими деревьями; прежние замеры того же класса: 3 из 3 (#1308), 2 из 5
(#1317).

Каждая проверка — положительный контроль на живой аварии либо её обратная половина:

* `test_behind_tree_gets_its_own_kind` — сама авария;
* `test_ahead_tree_is_not_softened` — ОБРАТНАЯ половина: настоящая потеря работы остаётся
  находкой, и ни одна буква раздела «НЕ ДОСТАВЛЕНО» не смягчена;
* `test_mixed_tree_stays_undelivered` — своё есть И база впереди: поднимать есть что, но не
  целым файлом, и перевес числа строк мерой НЕ является;
* `test_tip_identity_answers_without_reading_lines` — приём #1309, он же обратный контроль на
  самую опасную ошибку оси: правка-УДАЛЕНИЕ, сделанная НА вершине, есть работа ВПЕРЕДИ;
* `test_unmeasured_direction_is_named`, `test_equal_line_sets_are_unmeasured` — третий исход
  (инв. #17): «не измерено» не выдаётся ни за «отстал», ни за «впереди»;
* `test_one_tree_with_own_text_cancels_behind` — fail-CLOSED по НАБОРУ деревьев;
* `test_render_prints_behind_in_its_own_section`, `test_render_prints_stale_copies` — находка
  не исчезает: у обоих родов СВОЙ раздел (ведро `stale_copies` не печаталось НИКОГДА);
* `test_behind_still_holds_a_non_zero_exit_code` — код возврата не обнуляется молча.
"""
import importlib.util
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None,
    reason="нужен настоящий git: ось сравнивает рабочую копию с базовым ref "
           "(условный skipif — на машине с git тесты выполняются)",
)

NOW = datetime(2026, 12, 8, 20, 0, tzinfo=timezone.utc)
BASE = "main"
REL = "docs/f.md"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def guard():
    return _load("_test_step_0a_direction_reader", "scripts/check_undelivered_work.py")


def _ts(hours_ago):
    """Отметка объявления, вычисленная ОТ якоря сцены, а не от стенных часов."""
    return (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dead(pid):
    """Инъекция живости: `rc=1` — процесса нет. Литерального pid у сцены нет вовсе."""
    return 1, ""


def _git(cwd, *args):
    p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    assert p.returncode == 0, f"git {' '.join(args)} → {p.returncode}: {p.stderr}"
    return p.stdout.strip()


class Scene:
    """Одноразовый репозиторий: две ревизии одного файла и рабочая копия по заказу.

    Имя ветки ОБЪЯВЛЕНО (`git init -b main`): умолчание `init.defaultBranch` — свойство
    ХОСТА, и сцена, назвавшая потом `main`, была бы зелена здесь и красна на раннере
    (`.claude/rules/deployment.md` § GIT-ОКРУЖЕНИЕ).
    """

    def __init__(self, guard, tmp, base_lines, first_lines=("L1", "L2", "L3")):
        self.guard = guard
        self.root = Path(tmp)
        self.root.mkdir(parents=True, exist_ok=True)
        _git(self.root, "init", "-b", BASE)
        _git(self.root, "config", "user.email", "scene@example.invalid")
        _git(self.root, "config", "user.name", "scene")
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        self.write(first_lines)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-m", "первая ревизия")
        self.first = _git(self.root, "rev-parse", "HEAD")
        self.write(base_lines)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-m", "база ушла вперёд")
        self.tip = _git(self.root, "rev-parse", "HEAD")

    def write(self, lines):
        (self.root / REL).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return self

    def stand_on_first(self):
        """Дерево встаёт на СТАРУЮ вершину — ровно состояние брошенного worktree."""
        _git(self.root, "checkout", "--detach", self.first)
        return self

    def report(self, hours_ago=20.0):
        entry = {"ts": _ts(hours_ago), "session": "cycle-scene", "summary": "сцена",
                 "files": [str(self.root / REL)],
                 "session_pid": 4242, "session_pid_start": _ts(hours_ago + 1)}
        return self.guard.build_report(
            entries=[entry], root=str(self.root), base_ref=BASE,
            self_session="cycle-probe", ps=_dead, now=NOW,
            memory_dir=str(self.root / "памяти-нет"))

    def finding(self, report):
        rows = [f for f in report["findings"] if f["path"] == REL]
        assert len(rows) == 1, f"ожидалась одна находка по {REL}, пришло {len(rows)}: {rows}"
        return rows[0]


def test_behind_tree_gets_its_own_kind(guard, tmp_path):
    """Старая ревизия + локальная правка, база далеко впереди ⇒ род «отстал».

    Авария #1383: такая находка стояла в разделе «НЕ ДОСТАВЛЕНО» с предписанием «сверить
    руками и поднять», а подъём стёр бы с базы строки, которых в дереве нет.
    """
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4", "L5", "L6"])
    scene.stand_on_first().write(["L1", "L2"])
    row = scene.finding(scene.report())
    assert row["direction"] == guard.DIR_BEHIND
    assert "ОТСТАЛО" in row["direction_detail"]


def test_ahead_tree_is_not_softened(guard, tmp_path):
    """ОБРАТНАЯ половина: дерево ВПЕРЕДИ ⇒ находка прежняя, род «впереди».

    Ответь ось «отстал» и здесь — она прятала бы настоящую потерю работы, то есть была бы
    хуже своего отсутствия.
    """
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3"], first_lines=("L1",))
    scene.write(["L1", "L2", "L3", "СВОЯ СТРОКА"])
    report = scene.report()
    row = scene.finding(report)
    assert row["direction"] == guard.DIR_AHEAD
    text = guard.render(report)
    assert "НЕ ДОСТАВЛЕНО" in text
    assert "СТУХШАЯ КОПИЯ" not in text


def test_mixed_tree_stays_undelivered(guard, tmp_path):
    """Своё есть И база впереди ⇒ находка ОСТАЁТСЯ, перевес строк мерой не является."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4", "L5"])
    scene.stand_on_first().write(["L1", "СВОЯ СТРОКА"])
    report = scene.report()
    assert scene.finding(report)["direction"] == guard.DIR_MIXED
    text = guard.render(report)
    assert "НЕ ДОСТАВЛЕНО" in text
    assert "СТУХШАЯ КОПИЯ" not in text


def test_tip_identity_answers_without_reading_lines(guard, tmp_path):
    """Дерево НА вершине базы отстать не может — даже когда его правка УДАЛЯЕТ строки."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4"])
    scene.write(["L1"])
    kind, why = guard.difference_direction(
        str(scene.root), REL, str(scene.root), BASE, base_sha=scene.tip)
    assert kind == guard.DIR_AHEAD
    assert "НА вершине" in why
    # Цена пробы измерена здесь же: тот же набор строк в дереве, которое НЕ на вершине,
    # читается как отставание — то есть ответ о вершине и есть всё различие. Сцена вторая:
    # `git checkout --detach` отказался бы поверх незакоммиченной правки.
    other = Scene(guard, tmp_path / "вторая-сцена", base_lines=["L1", "L2", "L3", "L4"])
    other.stand_on_first().write(["L1"])
    blind, _ = guard.difference_direction(
        str(other.root), REL, str(other.root), BASE, base_sha=other.tip)
    assert blind == guard.DIR_BEHIND


def test_unmeasured_direction_is_named(guard, tmp_path):
    """Байты базы не отданы ⇒ НЕ ИЗМЕРЕНО с причиной, а не «отстал» и не «впереди»."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2"])
    scene.stand_on_first().write(["L1", "СВОЯ"])

    def broken_git(cwd, *args, **kw):
        if args[:1] == ("show",):
            return 128, "", "fatal: сцена: содержимое базы не отдаётся"
        return guard._git(cwd, *args, **kw)

    kind, why = guard.difference_direction(
        str(scene.root), REL, str(scene.root), BASE, base_sha=scene.tip, git=broken_git)
    assert kind == guard.DIR_UNMEASURED
    assert "НЕ ИЗМЕРЕНО" in why


def test_missing_tree_file_is_unmeasured(guard, tmp_path):
    """Файла в дереве нет ⇒ третий исход, а не «своих строк нет» (то есть не «отстал»)."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2"])
    kind, why = guard.difference_direction(
        str(scene.root / "нет-такого-дерева"), REL, str(scene.root), BASE,
        base_sha=scene.tip)
    assert kind == guard.DIR_UNMEASURED
    assert "НЕ ИЗМЕРЕНО" in why


def test_equal_line_sets_are_unmeasured(guard, tmp_path):
    """Различие только в порядке строк ⇒ направление по строкам НЕ определяется."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3"], first_lines=("L1",))
    scene.stand_on_first().write(["L3", "L2", "L1"])
    kind, why = guard.difference_direction(
        str(scene.root), REL, str(scene.root), BASE, base_sha=scene.tip)
    assert kind == guard.DIR_UNMEASURED
    assert "порядке" in why


def test_one_tree_with_own_text_cancels_behind(guard, tmp_path):
    """Одно дерево со своим текстом снимает «отстал» по всему набору (fail-CLOSED)."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4"])
    scene.stand_on_first().write(["L1"])
    other = tmp_path / "другое-дерево"
    (other / "docs").mkdir(parents=True)
    (other / REL).write_text("L1\nСВОЁ\n", encoding="utf-8")
    kind, why = guard.trees_direction(
        [str(scene.root), str(other)], REL, str(scene.root), BASE, base_sha=scene.tip)
    assert kind != guard.DIR_BEHIND
    assert "своё несут 1" in why


def test_all_trees_behind_is_behind(guard, tmp_path):
    """И обратная половина того же набора: отстали ВСЕ ⇒ род «отстал», число строк названо."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4"])
    scene.stand_on_first().write(["L1"])
    other = tmp_path / "второе-дерево"
    (other / "docs").mkdir(parents=True)
    (other / REL).write_text("L2\n", encoding="utf-8")
    kind, why = guard.trees_direction(
        [str(scene.root), str(other)], REL, str(scene.root), BASE, base_sha=scene.tip)
    assert kind == guard.DIR_BEHIND
    assert "ВСЕ 2" in why


def test_render_prints_behind_in_its_own_section(guard, tmp_path):
    """Находка не исчезает: у рода «отстал» СВОЙ раздел, и он не «НЕ ДОСТАВЛЕНО»."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4", "L5"])
    scene.stand_on_first().write(["L1"])
    text = guard.render(scene.report())
    assert "СТУХШАЯ КОПИЯ" in text
    assert REL in text
    assert "НЕ ДОСТАВЛЕНО" not in text.split("СТУХШАЯ КОПИЯ")[0]


def test_render_prints_stale_copies(guard, tmp_path):
    """Ведро `stale_copies` печатается: до #1383 находка исчезала из отчёта молча.

    Сцена настоящая: рабочая копия в точности равна ПЕРВОЙ ревизии, то есть её блоб истории
    пути известен, и вердикт выносит та же ветка прибора, что и в живом прогоне.
    """
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4", "L5"],
                  first_lines=("L1", "L2", "L3"))
    scene.write(["L1", "L2", "L3"])
    report = scene.report()
    assert report["stale_copies"], "сцена не произвела копии из истории — проверять нечего"
    text = guard.render(report)
    assert "КОПИЯ ИЗ ИСТОРИИ" in text
    assert REL in text


def test_behind_still_holds_a_non_zero_exit_code(guard, tmp_path):
    """Код возврата не обнуляется молча: дрейф дерева — состояние, а не тишина."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4", "L5"])
    scene.stand_on_first().write(["L1"])
    report = scene.report()
    assert scene.finding(report)["direction"] == guard.DIR_BEHIND
    assert report["exit_code"] != 0


def test_identical_bytes_are_not_called_unmeasured(guard, tmp_path):
    """Побайтно равное содержимое ⇒ род «совпадает», а НЕ «различие только в порядке».

    Замер 08.12: на двух путях цикла #1381 ось в первой редакции отвечала «наборы строк
    совпадают, различие в порядке либо пробелах» о байтах, которые РАВНЫ. Утверждение было
    ложным; в боевом пути такому дереву вопрос не задаётся (спрашиваются только
    расходящиеся), но мера, лгущая вне своего пути, — всё равно мера, которая лжёт.
    """
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3"], first_lines=("L1",))
    scene.stand_on_first().write(["L1", "L2", "L3"])
    kind, why = guard.difference_direction(
        str(scene.root), REL, str(scene.root), BASE, base_sha=scene.tip)
    assert kind == guard.DIR_SAME
    assert "СОВПАДАЕТ" in why


def test_a_matching_tree_does_not_cancel_behind(guard, tmp_path):
    """Дерево, совпадающее с базой, из агрегата вычитается и «отстал» не снимает."""
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4"])
    scene.stand_on_first().write(["L1"])
    twin = tmp_path / "дерево-как-база"
    (twin / "docs").mkdir(parents=True)
    (twin / REL).write_text("L1\nL2\nL3\nL4\n", encoding="utf-8")
    kind, why = guard.trees_direction(
        [str(scene.root), str(twin)], REL, str(scene.root), BASE, base_sha=scene.tip)
    assert kind == guard.DIR_BEHIND
    assert "ОТСТАЛО" in why


def test_behind_within_grace_also_leaves_the_orphan_section(guard, tmp_path):
    """Отставшая копия СВЕЖЕГО объявления тоже уходит в свой раздел, а не в «ОСИРОТЕЛО».

    Разделов подъёма ДВА («ОСИРОТЕЛО, НО ОКНО НЕ ИСТЕКЛО» и «НЕ ДОСТАВЛЕНО»), и ось обязана
    выводить отставшее из ОБОИХ. Сцены на второй не было, и мутация фильтра `orphans`
    пережила первый мутационный прогон #1383 — дыра СЦЕНЫ, а не кода (её и записали).
    """
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3", "L4", "L5"])
    scene.stand_on_first().write(["L1"])
    report = scene.report(hours_ago=1.0)        # внутри окна ожидания (grace 3ч)
    row = scene.finding(report)
    assert row["within_grace"] is True, "сцена не попала в окно — проверять нечего"
    assert row["direction"] == guard.DIR_BEHIND
    text = guard.render(report)
    assert "СТУХШАЯ КОПИЯ" in text
    assert "ОСИРОТЕЛО" not in text


def test_content_of_the_base_is_read_by_sha_not_by_ref_name(guard, tmp_path):
    """Без НЕИЗМЕНЯЕМОЙ sha дверь содержимое базы не читает — и говорит это вслух.

    Ссылка по ИМЕНИ (`origin/main`) разрешается тем `.git/config`, в котором исполнится зов,
    и свежесть её не доказана ничем (ADR-362, 13-я дверь доставки). Проверка — положительный
    контроль на то, что ось не завела 81-й зов такого рода: замер 08.12 на чистом
    `origin/main` даёт 80, и первая редакция оси давала 81.
    """
    scene = Scene(guard, tmp_path, base_lines=["L1", "L2", "L3"], first_lines=("L1",))
    scene.stand_on_first().write(["L1"])
    kind, why = guard.difference_direction(
        str(scene.root), REL, str(scene.root), BASE, base_sha=None)
    assert kind == guard.DIR_UNMEASURED
    assert "не названа sha" in why
    # И обратная половина: с названной вершиной та же сцена отвечает по существу.
    kind2, _ = guard.difference_direction(
        str(scene.root), REL, str(scene.root), BASE, base_sha=scene.tip)
    assert kind2 == guard.DIR_BEHIND
