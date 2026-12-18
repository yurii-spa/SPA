"""ЦЕПЬ ЗНАЧЕНИЯ у двери роли — трал идёт дальше ВТОРОЙ привязки (ADR-1298).

ADR-1297 назвал ГОРИЗОНТ двери входом и разрешил 27 позиций из 84. Замер #1479
СВОИМ зовом прибора населения на доставленной вершине: инструмент 72 ·
УПОМИНАНИЕ 31 · НЕ РАЗОБРАНО **64** (вилка 31…95), и внутри остатка **19**
позиций несли причину `вхождение внутри FunctionDef`, а **15** —
`имя привязано, путь его использования не разобран`. Разбор причин назвал ОДНУ
форму на обе: трал по ИМЕНИ шёл РОВНО ОДНО звено, а самая частая цепь батареи
длиной ТРИ —

    path = os.path.join(root, rel)      # первое звено
    with open(path, encoding="utf-8") as fh:   # ВТОРОЕ: `with … as` не читалось
        src = fh.read()                 # ТРЕТЬЕ: байты уехали в новое имя
    self.assertIn("…", src)             # ответ лежал ЗДЕСЬ

— и ответ выносился после первого звена.

Вторая половина решения — РОД зова. `read_text` лежал среди СТРОИТЕЛЕЙ пути,
поэтому `subprocess.run(p.read_text())` объявлялся запуском ПУТИ: fail-OPEN
ровно в сторону «инструмент», то есть в сторону привязки, которой нет. Строитель
несёт ПУТЬ, читатель — БАЙТЫ, и бегун над ними означает РАЗНОЕ.

Каждая проверка здесь — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ одного звена: порви звено, и
краснеет ровно она. Обратная половина предъявляется той же сценой — цепь к
БЕГУНУ остаётся инструментом, цепь в УТВЕРЖДЕНИЕ становится упоминанием, и это
два разных утверждения об одних и тех же байтах.

Время, pid, сеть и подпроцессы здесь не участвуют вовсе: сцены — исходный текст,
разбираемый `ast`.
"""
from __future__ import annotations

import ast
import pathlib
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_REL = "scripts/demo_prober.py"
_PATHS = frozenset({_REL, "demo_prober.py"})
_DOOR = (pathlib.Path(__file__).resolve().parents[1]
         / "monitoring" / "known_member_probe_census.py")

#: ТРИ звена: строитель пути → `with … as` → байты → утверждение.
_THREE_LINKS = (f'import os\n'
                f'def t(self):\n'
                f'    path = os.path.join(root, "{_REL}")\n'
                f'    with open(path, encoding="utf-8") as fh:\n'
                f'        src = fh.read()\n'
                f'    self.assertIn("field", src)\n')
#: ДВА звена имени, и внизу БЕГУН — направление не должно перевернуться.
_TO_RUNNER = (f'import os, subprocess, sys\n'
              f'def t():\n'
              f'    tool = os.path.join(root, "{_REL}")\n'
              f'    copy = tool\n'
              f'    subprocess.run([sys.executable, copy])\n')
#: СОДЕРЖИМОЕ пути, пришедшее к бегуну: это НЕ запуск пути.
_CONTENT_AT_RUNNER = (f'import pathlib, subprocess\n'
                      f'def t():\n'
                      f'    src = pathlib.Path("{_REL}").read_text()\n'
                      f'    subprocess.run(src)\n')
#: `with … as` БЕЗ промежуточного имени — звено, которого не было вовсе.
_WITH_ONLY = (f'def t(self):\n'
              f'    with open("{_REL}") as fh:\n'
              f'        self.assertIn("field", fh.read())\n')
#: Цепь ДЛИННЕЕ предела: пять имён до утверждения.
_OVER_LIMIT = (f'import os\n'
               f'def t(self):\n'
               f'    a = os.path.join(root, "{_REL}")\n'
               f'    b = a\n'
               f'    c = b\n'
               f'    d = c\n'
               f'    e = d\n'
               f'    self.assertIn("field", e)\n')
#: Цепь, ЗАМКНУТАЯ на себя: ответ обязан прийти, а не кончиться рекурсией.
_LOOPED = (f'import os\n'
           f'def t(self):\n'
           f'    x = os.path.join(root, "{_REL}")\n'
           f'    x = str(x)\n'
           f'    self.assertIn("field", x)\n')


def _pair(source: str, tail: str):
    """Зов и его ДЕРЕВО: горизонт нельзя назвать, не удержав дерево."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            got = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else "")
            if got == tail:
                return node, tree
    raise AssertionError(f"сцена не собрана: зова `{tail}` в ней нет")


def _role(source: str, tail: str) -> tuple[str, str]:
    """Роль зова при НАЗВАННОМ горизонте — иначе мерился бы ADR-1297."""
    call, tree = _pair(source, tail)
    return kmp.instrument_call_role(call, set(), set(), _PATHS,
                                    scope=tree, par=kmp._role_parents(tree))


class TheValueChainIsFollowedPastTheSecondBinding(unittest.TestCase):
    """Предмет ADR-1298: трал по ИМЕНИ шёл ровно одно звено."""

    def test_a_three_link_chain_into_a_claim_is_a_mention(self):
        """Самая частая цепь батареи: путь → `with … as` → байты → утверждение.

        До ADR-1298 эта форма была ТРЕТЬИМ ИСХОДОМ, и именно она несла 19
        позиций `вхождение внутри FunctionDef` замера #1479.
        """
        role, why = _role(_THREE_LINKS, "join")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"цепь из трёх звеньев не дотралена: {role} ({why})")

    def test_a_chain_of_two_names_into_a_runner_stays_an_instrument(self):
        """ОБРАТНАЯ ПОЛОВИНА: трал не переворачивает направление.

        Мера, разрешающая вилку только ВНИЗ (всё в упоминание), объявила бы
        упоминанием честный запуск — и была бы хуже третьего исхода.
        """
        role, why = _role(_TO_RUNNER, "join")
        self.assertEqual(role, kmp.ROLE_TOOL,
                         f"цепь к бегуну перестала быть инструментом: {role} ({why})")

    def test_a_with_binding_alone_is_read(self):
        """`with open(<путь>) as fh` БЕЗ промежуточного имени.

        РАЗЛИЧАЮЩАЯ сцена формы `ast.withitem`: в сцене из трёх звеньев есть
        ещё и `ast.Assign`, поэтому перечень форм, урезанный до присваивания,
        отвечал бы там верно по СОСЕДНЕЙ форме.
        """
        role, why = _role(_WITH_ONLY, "open")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"`with … as` по-прежнему не читается: {role} ({why})")

    def test_a_walrus_binding_is_read(self):
        """РАЗЛИЧАЮЩАЯ сцена формы `ast.NamedExpr`: привязка ВНУТРИ выражения.

        Без неё мутация, снявшая морж из перечня форм, выживала бы при всех
        зелёных — у формы не было бы убийцы вовсе (урок «мутация, которой негде
        взять убийцу, есть ДЫРА СЦЕН»).
        """
        role, why = _role(f'import os\n'
                          f'def t(self):\n'
                          f'    if (path := os.path.join(root, "{_REL}")):\n'
                          f'        self.assertIn("field", path)\n', "join")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"морж не читается как привязка: {role} ({why})")

    def test_the_chain_limit_is_a_named_third_outcome(self):
        """Цепь длиннее предела — НЕ «данное» и НЕ «никуда не пришла».

        Ветка достижима ТОЛЬКО сценой: на вершине 18.12 её население — НОЛЬ,
        и без этой сцены предел был бы мёртвой веткой (урок #1470).
        """
        role, why = _role(_OVER_LIMIT, "join")
        self.assertEqual(role, kmp.ROLE_UNREAD,
                         f"исчерпанный предел склеен с ответом: {role} ({why})")
        self.assertEqual(why, kmp.NAME_CHAIN_EXHAUSTED,
                         f"предел НЕ НАЗВАН в причине: {why!r} — «не измерено» "
                         "неотличимо от «разобрано и никуда не пришло» (инв. #17)")

    def test_a_chain_that_goes_nowhere_keeps_its_own_reason(self):
        """РАЗЛИЧАЮЩАЯ сцена к предыдущей: цепь КОРОТКАЯ и никуда не пришла.

        Обе причины — третий исход, и склей их, починку «а куда же всё-таки
        пришло значение» искали бы не там.
        """
        role, why = _role(f'import os\n'
                          f'def t():\n'
                          f'    path = os.path.join(root, "{_REL}")\n'
                          f'    foreign(path)\n', "join")
        self.assertEqual(role, kmp.ROLE_UNREAD, f"роль {role} ({why})")
        self.assertEqual(why, kmp.NAME_CHAIN_NOWHERE,
                         f"короткая цепь объявлена исчерпанной пределом: {why!r}")

    def test_a_looped_chain_answers_instead_of_recursing(self):
        """`x = str(x)` — имя наследует само себя. Ответ обязан прийти."""
        role, why = _role(_LOOPED, "join")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"замкнутая цепь потеряла ответ: {role} ({why})")


class ContentIsNotThePath(unittest.TestCase):
    """Вторая половина ADR-1298: строитель несёт ПУТЬ, читатель — БАЙТЫ."""

    def test_content_reaching_a_runner_is_not_a_launch_of_the_path(self):
        """Закрытый fail-OPEN: `subprocess.run(p.read_text())`.

        До ADR-1298 `read_text` лежал среди строителей пути, и бегун над ним
        давал `ROLE_TOOL` — то есть привязку, которой нет.
        """
        role, why = _role(_CONTENT_AT_RUNNER, "Path")
        self.assertEqual(role, kmp.ROLE_UNREAD,
                         f"содержимое у бегуна снова объявлено запуском пути: "
                         f"{role} ({why})")
        self.assertEqual(why, kmp.CONTENT_AT_RUNNER,
                         f"состояние НЕ НАЗВАНО: {why!r}")

    def test_content_reaching_a_runner_without_a_name_is_named_too(self):
        """РАЗЛИЧАЮЩАЯ сцена: тот же вопрос БЕЗ промежуточного имени.

        Причина живёт в ДВУХ местах — у трала по имени и у подъёма от литерала;
        почини одно, и второе осталось бы открытым (урок «половина починки»).
        """
        role, why = _role(f'import pathlib, subprocess\n'
                          f'def t():\n'
                          f'    subprocess.run(pathlib.Path("{_REL}").read_text())\n',
                          "Path")
        self.assertEqual(role, kmp.ROLE_UNREAD, f"роль {role} ({why})")
        self.assertIn(kmp.CONTENT_AT_RUNNER, why,
                      f"состояние НЕ НАЗВАНО у подъёма от литерала: {why!r}")

    def test_content_crossed_inside_the_chain_is_carried_to_the_heir(self):
        """Байты пересечены НА ВТОРОМ звене, а бегун стои́т на ТРЕТЬЕМ.

        РАЗЛИЧАЮЩАЯ сцена признака содержимого У НАСЛЕДНИКА: в сценах выше
        пересечение случается в подъёме от ЛИТЕРАЛА и уезжает параметром, а
        здесь — внутри трала по имени, и наследник обязан получить признак
        вместе с именем. Без этой сцены мутация, роняющая признак при передаче
        наследнику, ВЫЖИЛА во втором прогоне #1479 при всех зелёных.
        """
        role, why = _role(f'import os, subprocess\n'
                          f'def t():\n'
                          f'    path = os.path.join(root, "{_REL}")\n'
                          f'    src = open(path).read()\n'
                          f'    subprocess.run(src)\n', "join")
        self.assertEqual(role, kmp.ROLE_UNREAD,
                         f"признак содержимого потерян при передаче наследнику: "
                         f"{role} ({why}) — путь объявлен запущенным по БАЙТАМ")
        self.assertEqual(why, kmp.CONTENT_AT_RUNNER,
                         f"состояние НЕ НАЗВАНО у наследника цепи: {why!r}")

    def test_a_path_builder_under_a_runner_is_still_an_instrument(self):
        """ОБРАТНАЯ ПОЛОВИНА рода: строитель пути бегуну по-прежнему инструмент.

        Мера, объявившая читателем ВСЁ, что несёт значение дальше, погасила бы
        и честный запуск.
        """
        role, why = _role(f'import os, subprocess, sys\n'
                          f'def t():\n'
                          f'    subprocess.run([sys.executable,\n'
                          f'                    os.path.join(root, "{_REL}")])\n',
                          "join")
        self.assertEqual(role, kmp.ROLE_TOOL, f"роль {role} ({why})")

    def test_the_two_rods_are_declared_apart(self):
        """Роды НЕ ПЕРЕСЕКАЮТСЯ: один хвост не может быть и тем, и другим.

        Пересечение означало бы, что ответ зависит от ПОРЯДКА проверок внутри
        `_role_call_kind`, а не от объявленного рода.
        """
        self.assertEqual(kmp.CONTENT_CALLS & kmp.BUILDER_CALLS, frozenset(),
                         "перечни родов пересекаются — род решает порядок кода")
        self.assertTrue(kmp.CONTENT_CALLS, "перечень читателей ПУСТ")

    def test_the_kind_door_answers_content_by_call_not_by_substring(self):
        """Род спрашивается ЗОВОМ двери, а не поиском слова в тексте."""
        self.assertEqual(
            kmp._role_call_kind(ast.parse("p.read_text()").body[0].value),
            "content")
        self.assertEqual(
            kmp._role_call_kind(ast.parse("os.path.join(a, b)").body[0].value),
            "builder")


class TheDoorIsStillSingle(unittest.TestCase):
    """Один вопрос — одна дверь: копия вернула бы урок цикла #274."""

    def test_the_bound_names_door_is_asked_by_both_readers(self):
        """Формы привязки перечисляет ОДНА дверь `_role_bound_names`.

        Меряется AST: слово `withitem` встречается и в прозе этого модуля, и
        подстрочная мерка зеленела бы на комментарии.
        """
        tree = ast.parse(_DOOR.read_text(encoding="utf-8"))
        askers = set()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name) \
                        and inner.func.id == "_role_bound_names":
                    askers.add(node.name)
        self.assertEqual(askers, {"_role_of_name", "path_literal_role"},
                         f"дверь форм привязки зовут {sorted(askers)} — перечень "
                         "читателей разошёлся с объявленным")

    def test_no_reader_rebuilds_the_target_list_on_its_own(self):
        """Своя сборка `targets` у читателя роли — это ВТОРАЯ дверь.

        Положительный контроль: до ADR-1298 `path_literal_role` собирал
        `targets` сам, и формы `ast.NamedExpr`/`ast.withitem` ему были не
        видны ВОВСЕ.
        """
        tree = ast.parse(_DOOR.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                    or node.name not in ("path_literal_role", "_role_of_name"):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Attribute) and inner.attr == "targets":
                    raise AssertionError(
                        f"{node.name} собирает перечень привязок САМ "
                        f"(строка {inner.lineno}) — один вопрос, две двери")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
