"""НАПРАВЛЕНИЕ вхождения у ФАЙЛОВОЙ двери в двери роли зова (ADR-1302).

Предмет — четвёртая ось двери `path_literal_role`: путь прибора ИСТОЧНИКОМ
настоящих байтов (`shutil.copy2(<прибор>, сцена)`) против пути как МЕСТА, куда
сцена пишет СВОЮ заглушку (`open(<путь в сцене>, "w")`). До ADR-1302 обе формы
лежали среди СТРОИТЕЛЕЙ пути, и обе падали в третий исход ПО ПОЗИЦИИ —
«вхождение внутри FunctionDef» (замер #1483: 7 позиций) либо «имя привязано,
путь его использования не разобран» (9 из 19).

**Каждая сцена здесь — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, и у каждой есть ОБРАТНАЯ
половина:** сцена, различающая ровно одно утверждение, и соседняя, где то же
утверждение ЛОЖНО. Сцена без обратной половины мутацию не убивает — она её
переживает (урок #1202/#1217/#1385/#1407).

**Две ловушки, пойманные ЗАМЕРОМ на себе в этом же цикле, закреплены сценами:**

* приёмник КОПИИ третьим исходом, а не «местом записи» — у копии ИСТОЧНИК ЕСТЬ,
  и он мог прийти ИМЕНЕМ (`shutil.copyfile(_TOOL, сцена/"x.py")`): первая
  редакция снимала привязку ДВУХ живых пар;
* `DIR_SINK` У ИМЕНИ третьим исходом, а не упоминанием — у имени вхождений
  МНОГО, и одно из них о прочих не говорит: первая редакция снимала привязку
  ПЯТНАДЦАТИ живых пар.

# FROZEN-DATE-OK: нет ни одной даты — предмет батареи есть РАЗБОР ДЕРЕВА.
"""
from __future__ import annotations

import ast
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

REL = "scripts/thing_census.py"
PATHS = frozenset({REL, "thing_census.py"})


def _role(src: str, *, which: str = REL) -> tuple[str, str]:
    """Роль ПЕРВОГО вхождения литерала `which` в разобранном источнике."""
    tree = ast.parse(src)
    par = kmp._role_parents(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and node.value == which:
            return kmp.path_literal_role(tree, par, node)
    raise AssertionError(f"литерала {which!r} в сцене нет — сцена не о том")


def _call_and_node(src: str, *, name: str | None = None):
    """Зов файловой двери и узел вхождения: литерал либо ИМЯ `name`."""
    tree = ast.parse(src)
    par = kmp._role_parents(tree)
    node = None
    for item in ast.walk(tree):
        if name is None:
            if isinstance(item, ast.Constant) and item.value in PATHS:
                node = item
                break
        elif isinstance(item, ast.Name) and item.id == name \
                and isinstance(item.ctx, ast.Load):
            node = item
            break
    assert node is not None, "узла вхождения в сцене нет"
    cur: ast.AST = node
    while True:
        up = par.get(cur)
        if up is None:
            raise AssertionError("файловой двери над вхождением нет")
        if isinstance(up, ast.Call):
            return up, node
        cur = up


class TheDoorIsOneObject(unittest.TestCase):
    """Дверь ОДНА на оба сайта разбора, и перечень причин — ОДНО имя."""

    def test_the_direction_door_is_imported_not_copied(self):
        self.assertTrue(callable(kmp.file_door_direction))
        src = (kmp.__file__ and open(kmp.__file__, encoding="utf-8").read()) or ""
        tree = ast.parse(src)
        callers = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            for sub in ast.walk(node)
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name)
            and sub.func.id == "file_door_direction"
        }
        self.assertEqual(
            callers, {"path_literal_role", "_role_of_name"},
            "вопрос о направлении обязан задаваться ОБОИМИ сайтами разбора "
            f"и ровно ими, а зовут его {sorted(callers)}: своя копия у второго "
            "есть «половина починки, оставившая второй сайт» (ADR-1300)")

    def test_both_readers_share_one_closed_list_of_causes(self):
        """Перечень причин третьего исхода читается ОДНИМ именем.

        Обратная половина — ниже: сцена `erase` доходит до вызывающего ЧЕРЕЗ
        цепь имён, то есть через ВТОРОГО читателя перечня. Разойдись копии —
        она покраснеет.
        """
        self.assertIn(kmp.FILE_DOOR_ERASED, kmp.FILE_DOOR_UNREAD_WHYS)
        self.assertIn(kmp.FILE_DOOR_COPY_SINK, kmp.FILE_DOOR_UNREAD_WHYS)
        self.assertIn(kmp.FILE_DOOR_SINK_AT_NAME, kmp.FILE_DOOR_UNREAD_WHYS)
        self.assertNotIn(kmp.FILE_SINK_WHY, kmp.FILE_DOOR_UNREAD_WHYS,
                         "`DIR_SINK` у ЛИТЕРАЛА — ОТВЕТ, а не третий исход")

    def test_file_door_tails_do_not_collide_with_the_other_kinds(self):
        """Файловая дверь спрашивается ПЕРВОЙ — значит её тайлы обязаны быть
        чужими бегунам и утверждениям, иначе она отняла бы у них вердикт."""
        self.assertEqual(kmp.FILE_DOOR_CALLS & kmp.RUNNER_CALLS, frozenset())
        self.assertEqual(kmp.FILE_DOOR_CALLS & kmp.CONTENT_CALLS, frozenset())
        self.assertEqual(kmp.FILE_DOOR_CALLS & kmp.TRAVERSAL_CALLS, frozenset())
        self.assertEqual(kmp.FILE_DOOR_CALLS & kmp._ASSERT_METHODS, frozenset())
        self.assertEqual(
            kmp.FILE_DOOR_CALLS & kmp.BUILDER_CALLS, frozenset({"open"}),
            "единственное НАМЕРЕННОЕ пересечение — `open`: на ЧТЕНИИ он "
            "строитель, и цепь через `with … as fh` разбирается ПРАВИЛЬНО")
        self.assertTrue(kmp.FILE_DOOR_COPY and kmp.FILE_DOOR_SINK
                        and kmp.FILE_DOOR_ERASE and kmp.FILE_DOOR_MODE,
                        "перечень рода ПУСТ — вопрос не задаётся ни разу")


class SourceIsTheInstrument(unittest.TestCase):
    """ИСТОЧНИК настоящих байтов — инструмент; обратная половина рядом."""

    def test_copy_source_literal_is_a_tool(self):
        role, why = _role(
            "import shutil\n"
            "def scene(root):\n"
            f"    shutil.copy2('{REL}', root / 'x.py')\n")
        self.assertEqual(role, kmp.ROLE_TOOL, why)
        self.assertIn(kmp.FILE_SOURCE_WHY, why)

    def test_copy_source_under_a_builder_is_still_a_tool(self):
        """Слот спрашивается ПОДДЕРЕВОМ: путь под строителем — тот же слот."""
        role, why = _role(
            "import os, shutil\n"
            "def scene(repo, root):\n"
            f"    shutil.copy(os.path.join(repo, '{REL}'), root / 'x.py')\n")
        self.assertEqual(role, kmp.ROLE_TOOL, why)

    def test_copy_source_by_keyword_is_a_tool(self):
        role, why = _role(
            "import shutil\n"
            "def scene(root):\n"
            f"    shutil.copy2(src='{REL}', dst=root / 'x.py')\n")
        self.assertEqual(role, kmp.ROLE_TOOL, why)

    def test_the_sink_slot_of_a_copy_is_NOT_a_tool(self):
        """ОБРАТНАЯ половина: тот же зов, вхождение в ДРУГОМ слоте."""
        role, why = _role(
            "import shutil\n"
            "def scene(tool, root):\n"
            f"    shutil.copyfile(tool, root / '{REL}')\n")
        self.assertEqual(role, kmp.ROLE_UNREAD, why)
        self.assertIn(kmp.FILE_DOOR_COPY_SINK, why)

    def test_the_sink_slot_of_a_copy_is_NOT_a_mention_either(self):
        """Вторая обратная половина, и она — ЦЕНА первой редакции.

        Сказать про приёмник «байтов прибора тут нет» значило бы СНЯТЬ привязку
        батареи, которая вносит НАСТОЯЩИЙ прибор именем: ровно это сняло две
        живые пары в замере #1483.
        """
        role, _ = _role(
            "import shutil\n"
            "def scene(tool, root):\n"
            f"    shutil.copyfile(tool, root / '{REL}')\n")
        self.assertNotEqual(role, kmp.ROLE_MENTION)


class SinkIsAPlace(unittest.TestCase):
    """МЕСТО записи — упоминание: байтов прибора в нём нет ни одного."""

    def test_open_for_writing_is_a_mention(self):
        role, why = _role(
            "import os\n"
            "def scene(tmp):\n"
            f"    with open(os.path.join(tmp, '{REL}'), 'w') as fh:\n"
            "        fh.write('STUB')\n")
        self.assertEqual(role, kmp.ROLE_MENTION, why)
        self.assertIn(kmp.FILE_SINK_WHY, why)

    def test_open_for_reading_is_left_to_the_previous_parse(self):
        """ОБРАТНАЯ половина режима: чтение дверь НЕ забирает.

        Цепь `with open(<путь>) as fh` → `fh.read()` → утверждение разбирается
        ADR-1298, и забрать её направлением значило бы заменить ВЕРНЫЙ ответ
        ответом о другом вопросе.
        """
        role, why = _role(
            "import os\n"
            "def scene(self, repo):\n"
            f"    with open(os.path.join(repo, '{REL}')) as fh:\n"
            "        self.assertIn('x', fh.read())\n")
        self.assertEqual(role, kmp.ROLE_MENTION, why)
        self.assertIn("утверждение", why,
                      "вердикт обязан прийти ИЗ ЦЕПИ, а не от направления")
        self.assertNotIn(kmp.FILE_SINK_WHY, why)

    def test_every_write_mode_letter_is_a_sink_not_just_w(self):
        """Режимов записи ЧЕТЫРЕ буквы, и сцена на одну `w` мутацию переживает.

        `"a"` (дозапись), `"x"` (создание) и `"+"` (чтение-запись) — такое же
        МЕСТО, куда сцена пишет свои байты, как и `"w"`; мерка, знающая одну
        букву, объявила бы дозапись чтением.
        """
        for mode in ("a", "x", "r+", "w+b"):
            with self.subTest(mode=mode):
                role, why = _role(
                    "import os\n"
                    "def scene(tmp):\n"
                    f"    open(os.path.join(tmp, '{REL}'), '{mode}').close()\n")
                self.assertEqual(role, kmp.ROLE_MENTION, f"{mode}: {why}")
                self.assertIn(kmp.FILE_SINK_WHY, why)

    def test_explicit_read_mode_is_also_left_alone(self):
        """ОБЪЯВЛЕННЫЙ режим чтения — ОТДЕЛЬНАЯ ветка от «режим не назван».

        Мутационный прогон #1483 поймал это на СЕБЕ: мутация «ЧТЕНИЕ объявлено
        местом записи» правит ветку ЯВНОГО режима, а соседний тест подаёт
        `open(<путь>)` БЕЗ режима, то есть бьёт в ДРУГОЙ `return` — объявленный
        убийца был ЗЕЛЁН, а красным вышел этот. «Убита НЕ ТЕМ» есть дефект
        ОБЪЯВЛЕНИЯ, и без ВТОРОЙ мерки он читался бы как успех.
        """
        role, why = _role(
            "import os\n"
            "def scene(self, repo):\n"
            f"    with open(os.path.join(repo, '{REL}'), 'rb') as fh:\n"
            "        self.assertIn(b'x', fh.read())\n")
        self.assertEqual(role, kmp.ROLE_MENTION, why)
        self.assertNotIn(kmp.FILE_SINK_WHY, why)

    def test_path_open_method_form_reads_the_mode_from_slot_zero(self):
        """У метода `Path.open` режим стои́т ПЕРВЫМ аргументом, а не вторым.

        Спросить слот вслепую значило бы прочитать ПУТЬ как режим.
        """
        call, node = _call_and_node(
            "import pathlib\n"
            "def scene(tmp):\n"
            f"    (tmp / '{REL}').open('w').write('STUB')\n")
        direction, why = kmp.file_door_direction(call, node)
        self.assertEqual(direction, kmp.DIR_SINK, why)

    def test_path_open_method_form_for_reading_is_left_alone(self):
        call, node = _call_and_node(
            "import pathlib\n"
            "def scene(repo):\n"
            f"    (repo / '{REL}').open('r').read()\n")
        direction, why = kmp.file_door_direction(call, node)
        self.assertIsNone(direction)
        self.assertEqual(why, "", "«вопрос не задан» несёт ПУСТУЮ причину")

    def test_write_text_receiver_is_a_mention(self):
        role, why = _role(
            "def scene(root):\n"
            f"    (root / '{REL}').write_text('STUB', encoding='utf-8')\n")
        self.assertEqual(role, kmp.ROLE_MENTION, why)
        self.assertIn(kmp.FILE_SINK_WHY, why)

    def test_write_text_content_slot_is_the_third_outcome(self):
        """ОБРАТНАЯ половина записи: путь лежит в СОДЕРЖИМОМ, не приёмником."""
        role, why = _role(
            "def scene(root):\n"
            f"    (root / 'note.md').write_text('{REL}')\n")
        self.assertEqual(role, kmp.ROLE_UNREAD, why)
        self.assertIn(kmp.FILE_DOOR_SLOT_UNREAD, why)


class TheThirdOutcomeIsNamed(unittest.TestCase):
    """Третий исход НАЗЫВАЕТ причину, а не позицию в теле функции."""

    def test_erase_has_no_direction_and_says_so(self):
        role, why = _role(
            "import os\n"
            "def scene(circuit):\n"
            f"    os.remove(circuit / '{REL}')\n")
        self.assertEqual(role, kmp.ROLE_UNREAD, why)
        self.assertIn(kmp.FILE_DOOR_ERASED, why)
        self.assertNotIn("FunctionDef", why,
                         "причина ПОЗИЦИИ вместо причины НАПРАВЛЕНИЯ")

    def test_a_non_literal_mode_is_unmeasured_not_a_direction(self):
        role, why = _role(
            "import os\n"
            "def scene(tmp, mode):\n"
            f"    open(os.path.join(tmp, '{REL}'), mode).close()\n")
        self.assertEqual(role, kmp.ROLE_UNREAD, why)
        self.assertIn(kmp.FILE_DOOR_MODE_UNREAD, why)

    def test_bytes_at_a_file_door_say_nothing_about_the_path(self):
        """Дословный близнец `CONTENT_AT_RUNNER`: к двери пришли БАЙТЫ."""
        role, why = _role(
            "import pathlib\n"
            "def scene(repo, root):\n"
            f"    (root / 'copy.py').write_text((repo / '{REL}').read_text())\n")
        self.assertEqual(role, kmp.ROLE_UNREAD, why)
        self.assertIn(kmp.CONTENT_AT_FILE_DOOR, why)

    def test_the_named_cause_survives_the_name_chain(self):
        """Причина доезжает до вызывающего ЧЕРЕЗ цепь имён, а не теряется."""
        role, why = _role(
            "import os\n"
            "def scene(circuit):\n"
            f"    victim = os.path.join(circuit, '{REL}')\n"
            "    os.remove(victim)\n")
        self.assertEqual(role, kmp.ROLE_UNREAD, why)
        self.assertIn(kmp.FILE_DOOR_ERASED, why)

    def test_a_name_reaching_a_sink_is_the_third_outcome_not_a_mention(self):
        """ЦЕНА второй ловушки #1483: у имени вхождений МНОГО.

        Здесь имя идёт И в запись сцены, И в чтение НАСТОЯЩИХ байтов прибора.
        Объяви первое упоминанием — и привязка живой батареи СНИМАЕТСЯ.
        """
        role, why = _role(
            "import os, pathlib\n"
            f"REL = os.path.join('scripts', 'thing_census.py')\n"
            "def write(box):\n"
            "    (pathlib.Path(box) / REL).write_text('STUB')\n"
            "def read(repo):\n"
            "    return (repo / REL).read_text()\n",
            which="scripts")
        self.assertEqual(role, kmp.ROLE_UNREAD, why)
        self.assertIn(kmp.FILE_DOOR_SINK_AT_NAME, why)

    def test_a_name_reaching_a_copy_source_is_still_a_tool(self):
        """ОБРАТНАЯ половина предыдущей: ИСТОЧНИК у имени вердикт ДАЁТ."""
        role, why = _role(
            "import os, shutil\n"
            f"OFFICE = os.path.join('scripts', 'thing_census.py')\n"
            "def scene(root):\n"
            "    shutil.copy2(OFFICE, root / 'x.py')\n",
            which="scripts")
        self.assertEqual(role, kmp.ROLE_TOOL, why)


class TheDoorDoesNotAnswerWhereItIsNotAsked(unittest.TestCase):
    """«Вопрос не задан» и «задан, ответа нет» — РАЗНЫЕ наблюдения."""

    def test_a_foreign_call_gets_no_direction(self):
        call, node = _call_and_node(
            "def scene(root):\n"
            f"    helper('{REL}', root)\n")
        direction, why = kmp.file_door_direction(call, node)
        self.assertIsNone(direction)
        self.assertEqual(why, "")

    def test_a_runner_keeps_its_verdict(self):
        """Бегун дверью не задет: иначе четвёртая ось отняла бы у него ответ."""
        role, why = _role(
            "import subprocess, sys\n"
            "def scene(root):\n"
            f"    subprocess.run([sys.executable, '{REL}'])\n")
        self.assertEqual(role, kmp.ROLE_TOOL, why)
        self.assertIn("бегун", why)

    def test_an_assertion_keeps_its_verdict(self):
        role, why = _role(
            "def scene(self, rows):\n"
            f"    self.assertIn('{REL}', rows)\n")
        self.assertEqual(role, kmp.ROLE_MENTION, why)
        self.assertIn("утверждения", why)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
