"""ОБЛАСТЬ имени у двери роли — трал был ШИРЕ своего предмета (ADR-1299).

ADR-1298 закрыл половину «трал КОРОЧЕ предмета»: цепь имён шла ровно одно
звено. Эта батарея закрывает ЗЕРКАЛЬНУЮ половину — трал ШИРЕ предмета: имя
разрешалось во ВСЁМ модуле, то есть ответ о переменной одной функции брался из
утверждения, стоящего в ДРУГОЙ.

Замер на вершине `92624ad9b` (`scripts/instrument_call_role_census.py`, свой
зов): имя `office` привязано в ТРЁХ разных функциях
`spa_core/tests/test_helper_execution_census.py` (724 · 757 · 1177), в
утверждение идёт РОВНО ОДНО (757, `self.assertNotIn(…, source)`), а дверь
отвечала «имя office идёт только в утверждение» про ВСЕ ТРИ. Вердикт верен для
одного и ВЫДУМАН для двух.

**Цена выдумки ИЗМЕРЕНА, и она не косметическая.** `batteries_of` снимает
привязку по `ROLE_MENTION` (ADR-1295), поэтому ложное упоминание ОТРИЦАЕТ
настоящую пару «прибор × батарея»: дифференциальный замер одной этой правкой —
пары **752 → 759**, зовы **163 → 170**. Семь пар и семь зовов не существовали
для переписи населения, и ни один сторож об этом не говорил.

Второй предмет — ДВЕ недостающие формы привязки. Перечень `_role_bound_names`
был ЗАКРЫТ на четырёх формах, а замер несёт шестую и пятую: `for x in …` и
`… for x in …`. **Итерация РАЗВОРАЧИВАЕТ контейнер, присваивание — нет**, и
именно поэтому правило «КОНТЕЙНЕР ПРИВЯЗКОЙ НЕ ЯВЛЯЕТСЯ» на неё не
распространяется: `rows = [<путь>]` даёт имени СПИСОК, `for rel in (<путь>,)`
даёт имени ПУТЬ.

Третий — род ПЕРЕЧИСЛЯЮЩЕГО зова. `ast.walk(tree)` нёс значение дальше, но
рода у него не было, и трал умирал на «чужом зове». Род назван ОТДЕЛЬНО от
читателя байтов намеренно: перечислитель признак содержимого НЕ СТАВИТ, а
НАСЛЕДУЕТ — элемент `ast.walk(tree)` есть содержимое, элемент `Path(x).walk()`
есть путь, и хвост имени об этом не свидетельствует.

Каждая проверка — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ одного звена: порви звено, и краснеет
ровно она. Обратные половины предъявляются своими сценами: область НЕ сужает
ответ там, где имя действительно приходит в утверждение СВОЕЙ функции, а
итерация НЕ отменяет правила о контейнере.

Время, pid, сеть и подпроцессы здесь не участвуют вовсе: сцены — исходный
текст, разбираемый `ast`.
"""
from __future__ import annotations

import ast
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_REL = "scripts/demo_prober.py"
_PATHS = frozenset({_REL, "demo_prober.py"})

#: ФОРМА АВАРИИ 18.12 дословно: одно имя, ДВЕ функции, утверждение в ЧУЖОЙ.
#: В функции `a` путь уходит в разбор и перечисление (ответа там нет), в
#: функции `b` одноимённая переменная идёт в утверждение. Трал без области
#: отвечал про `a` утверждением из `b`.
_TWO_FUNCTIONS = (f'import ast, pathlib\n'
                  f'def a():\n'
                  f'    office = pathlib.Path("{_REL}")\n'
                  f'    tree = ast.parse(office.read_text())\n'
                  f'    return tree\n'
                  f'def b(self):\n'
                  f'    office = pathlib.Path("other.py")\n'
                  f'    self.assertIn("field", office.read_text())\n')
#: ОБРАТНАЯ ПОЛОВИНА области: имя приходит в утверждение СВОЕЙ функции.
#: Область обязана оставить такой ответ упоминанием, иначе «сузили» означало бы
#: «ослепили».
_SAME_FUNCTION = (f'import pathlib\n'
                  f'def a(self):\n'
                  f'    office = pathlib.Path("{_REL}")\n'
                  f'    self.assertIn("field", office.read_text())\n')
#: ОБРАТНАЯ ПОЛОВИНА области, вторая сторона: имя МОДУЛЬНОГО уровня. Его
#: область — модуль целиком, и сузить её до функции значило бы потерять
#: `OFFICE = os.path.join(...)` у самого частого носителя.
_MODULE_LEVEL = (f'import os\n'
                 f'OFFICE = os.path.join(root, "{_REL}")\n'
                 f'def a(self):\n'
                 f'    self.assertIn("field", open(OFFICE).read())\n')
#: ПЯТАЯ форма привязки: `for x in …`. ⚠️ **БЕЗ КОНТЕЙНЕРА НАМЕРЕННО.** Первая
#: редакция сцены была `for rel in ("<путь>", …)`, и она НИЧЕГО НЕ РАЗЛИЧАЛА:
#: мутация, снявшая `ast.For` из перечня привязок, ВЫЖИЛА при зелёном тесте —
#: литерал там доходил до утверждения ДРУГОЙ ветвью («имя держит КОНТЕЙНЕР, а
#: не путь»), и цель `for` в ответе не участвовала вовсе. Здесь строитель стои́т
#: ПРЯМО под `for`, поэтому цель цикла — ЕДИНСТВЕННАЯ дорога к утверждению.
_FOR_TARGET = (f'import os\n'
               f'def a(self):\n'
               f'    for ch in os.path.join(root, "{_REL}"):\n'
               f'        self.assertIn("field", ch)\n')
#: ШЕСТАЯ форма: `… for x in …` внутри выражения, и тоже БЕЗ контейнера. Итог
#: разбора никуда не присваивается НАМЕРЕННО: присвой его — и ответ пришёл бы
#: через `ast.Assign`, то есть по СОСЕДНЕЙ форме, а мутация опять выжила бы.
_COMPREHENSION = (f'import os\n'
                  f'def a(self):\n'
                  f'    [self.assertIn("field", c)\n'
                  f'     for c in os.path.join(root, "{_REL}")]\n')
#: ОБРАТНАЯ ПОЛОВИНА форм итерации, вторая сторона: контейнер ПОД `for` его
#: по-прежнему пересекает, и ответ приходит ДРУГОЙ ветвью. Сцена оставлена,
#: чтобы «сделали различающей» не превратилось в «отняли прежний ответ».
_FOR_OVER_CONTAINER = (f'import pathlib\n'
                       f'def a(self):\n'
                       f'    for rel in ("{_REL}", "other.py"):\n'
                       f'        self.assertIn("field", pathlib.Path(rel).read_text())\n')
#: ОБЛАСТЬ НАСЛЕДНИКА: путь привязан на МОДУЛЬНОМ уровне, а наследник цепи
#: (`src`) — внутри функции `a`, где он никуда не приходит. Одноимённая
#: переменная функции `b` идёт в утверждение. Без области НАСЛЕДНИКА трал
#: отвечал бы про `src` функции `a` утверждением функции `b`.
_HEIR_IN_ANOTHER_SCOPE = (f'import ast, os\n'
                          f'OFFICE = os.path.join(root, "{_REL}")\n'
                          f'def a():\n'
                          f'    src = open(OFFICE).read()\n'
                          f'    tree = ast.parse(src)\n'
                          f'    return tree\n'
                          f'def b(self):\n'
                          f'    src = "other"\n'
                          f'    self.assertIn("field", src)\n')
#: ОБРАТНАЯ ПОЛОВИНА форм итерации: присваивание контейнер НЕ разворачивает.
#: `rows` держит СПИСОК, а не путь, и ответ обязан остаться «имя держит
#: КОНТЕЙНЕР» — иначе итерация оправдала бы носителя ADR-1294.
_CONTAINER_ASSIGN = (f'import os\n'
                     f'def a(self):\n'
                     f'    rows = [os.path.join(root, "{_REL}")]\n'
                     f'    self.assertIn("field", rows)\n')
#: РОД ПЕРЕЧИСЛИТЕЛЯ: `ast.walk` несёт значение дальше. Цепь длиной ЧЕТЫРЕ:
#: путь → байты → дерево → перечисление → имя узла → утверждение.
_TRAVERSAL = (f'import ast, pathlib\n'
              f'def a(self):\n'
              f'    tree = ast.parse(pathlib.Path("{_REL}").read_text())\n'
              f'    for node in ast.walk(tree):\n'
              f'        self.assertIn("field", node)\n')
#: ОБРАТНАЯ ПОЛОВИНА рода перечислителя: он НАСЛЕДУЕТ род, а не ставит его.
#: Над перечислением ПУТЕЙ стои́т бегун ⇒ путь ЕСТЬ инструмент. Объяви
#: перечислитель читателем байтов — и здесь пришло бы «байты у бегуна», то есть
#: НЕ ИЗМЕРЕНО вместо измеренного инструмента.
_TRAVERSAL_OF_PATHS = (f'import pathlib, subprocess, sys\n'
                       f'def a():\n'
                       f'    for p in pathlib.Path("{_REL}").walk():\n'
                       f'        subprocess.run([sys.executable, p])\n')


#: Цепь имён к БЕГУНУ внутри ОДНОЙ функции — область её не трогает.
_TO_RUNNER_CHAIN = (f'import os, subprocess, sys\n'
                    f'def t():\n'
                    f'    tool = os.path.join(root, "{_REL}")\n'
                    f'    copy = tool\n'
                    f'    subprocess.run([sys.executable, copy])\n')


def _role(source: str, tail: str) -> tuple[str, str]:
    """Роль зова при НАЗВАННОМ горизонте — иначе мерился бы ADR-1297."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            got = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else "")
            if got == tail:
                return kmp.instrument_call_role(
                    node, set(), set(), _PATHS,
                    scope=tree, par=kmp._role_parents(tree))
    raise AssertionError(f"сцена не собрана: зова `{tail}` в ней нет")


class TheNameIsResolvedInItsOwnScope(unittest.TestCase):
    """Предмет ADR-1299: трал искал загрузки имени во ВСЁМ модуле."""

    def test_a_claim_in_another_function_does_not_answer_for_this_name(self):
        """Форма аварии 18.12: `office` в двух функциях, утверждение в чужой.

        До ADR-1299 дверь отвечала `mention` и снимала привязку пары — то есть
        ОТРИЦАЛА настоящую пару вердиктом, которого никто не мерил.
        """
        role, why = _role(_TWO_FUNCTIONS, "Path")
        self.assertEqual(
            role, kmp.ROLE_UNREAD,
            f"утверждение ЧУЖОЙ функции по-прежнему отвечает за это имя: "
            f"{role} ({why})")

    def test_a_claim_in_the_same_function_still_answers(self):
        """ОБРАТНАЯ ПОЛОВИНА: сузить область ≠ ослепить дверь."""
        role, why = _role(_SAME_FUNCTION, "Path")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"область съела СВОЁ утверждение: {role} ({why})")

    def test_the_heir_of_a_chain_is_resolved_in_ITS_OWN_scope(self):
        """ОБЛАСТЬ НАСЛЕДНИКА, а не только первого имени.

        ДЫРА СЦЕН, найденная первым мутационным прогоном #1480: мутация, отдавшая
        наследнику область ПРЕДКА (`_role_of_name(tree, …)` вместо
        `scopes.get(heir, tree)`), ВЫЖИЛА при всех зелёных — ни одна сцена не
        подавала цепь, у которой наследник привязан в ДРУГОЙ области, чем её
        начало. Здесь путь привязан на модульном уровне, наследник `src` — внутри
        `a` (и никуда не приходит), а одноимённая переменная `b` идёт в
        утверждение.
        """
        role, why = _role(_HEIR_IN_ANOTHER_SCOPE, "join")
        self.assertEqual(
            role, kmp.ROLE_UNREAD,
            f"наследник цепи разрешён в ЧУЖОЙ области: {role} ({why})")

    def test_a_module_level_name_keeps_the_module_as_its_scope(self):
        """ОБРАТНАЯ ПОЛОВИНА, вторая сторона: `OFFICE = join(...)` наверху.

        РАЗЛИЧАЮЩАЯ сцена: привяжи область к функции безусловно — и самый
        частый носитель (модульная константа) ушёл бы в третий исход.
        """
        role, why = _role(_MODULE_LEVEL, "join")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"модульное имя потеряло свою область: {role} ({why})")

    def test_the_scope_door_stops_at_a_function(self):
        """Сама дверь области: ближайшая функция, а не корень дерева."""
        tree = ast.parse(_TWO_FUNCTIONS)
        par = kmp._role_parents(tree)
        inner = next(n for n in ast.walk(tree)
                     if isinstance(n, ast.Constant) and n.value == _REL)
        scope = kmp._role_scope(par, inner, tree)
        self.assertIsInstance(scope, ast.FunctionDef)
        self.assertEqual(scope.name, "a")

    def test_the_scope_door_returns_the_module_for_a_top_level_binding(self):
        """Третий исход области не выдуман: наверху областью ЕСТЬ модуль."""
        tree = ast.parse(_MODULE_LEVEL)
        par = kmp._role_parents(tree)
        top = next(n for n in ast.walk(tree)
                   if isinstance(n, ast.Constant) and n.value == _REL)
        self.assertIsInstance(kmp._role_scope(par, top, tree), ast.Module)


    def test_the_scope_never_outgrows_the_named_horizon(self):
        """Область ограничена горизонтом ADR-1297, и это ПОЛОЖИТЕЛЬНЫЙ контроль
        на починку чужого контроля.

        Первая редакция #1480 считала область из карты родителей безусловно — и
        ТИХО ЧИНИЛА порванный горизонт: проба `the_role_doors_horizon_is_an_input`
        на разрыве «горизонт принят и ПРОИГНОРИРОВАН» переставала краснеть.
        Сужение, снимающее чужой положительный контроль, есть ослабление под
        видом починки.
        """
        tree = ast.parse(_SAME_FUNCTION)
        par = kmp._role_parents(tree)
        literal = next(n for n in ast.walk(tree)
                       if isinstance(n, ast.Constant) and n.value == _REL)
        call = par[literal]
        self.assertIsInstance(call, ast.Call)
        self.assertIs(kmp._role_scope(par, literal, call), call,
                      "область переросла названный горизонт — порванный "
                      "горизонт чинился бы молча")


class IterationUnwrapsTheContainer(unittest.TestCase):
    """Пятая и шестая формы привязки, и правило о контейнере ЦЕЛО."""

    def test_a_for_target_receives_the_path(self):
        """РАЗЛИЧАЮЩАЯ сцена: строитель ПРЯМО под `for`, контейнера нет.

        Причина утверждается вместе с ролью: без неё сцена зеленела бы и тогда,
        когда ответ приходит ветвью контейнера, а цель `for` не участвует.
        """
        role, why = _role(_FOR_TARGET, "join")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"цель `for` не получила путь: {role} ({why})")
        self.assertIn("ch", why, f"ответ пришёл НЕ через цель цикла: {why}")

    def test_a_comprehension_target_receives_the_path(self):
        """РАЗЛИЧАЮЩАЯ сцена формы `ast.comprehension`: итог разбора никуда не
        присваивается, иначе ответ пришёл бы по соседней форме `ast.Assign`."""
        role, why = _role(_COMPREHENSION, "join")
        self.assertEqual(role, kmp.ROLE_MENTION,
                         f"цель включения не получила путь: {role} ({why})")
        self.assertIn("c", why, f"ответ пришёл НЕ через цель включения: {why}")

    def test_a_container_under_a_for_is_still_crossed(self):
        """ОБРАТНАЯ ПОЛОВИНА: прежний ответ ветвью контейнера НЕ отнят."""
        role, why = _role(_FOR_OVER_CONTAINER, "Path")
        self.assertEqual(role, kmp.ROLE_MENTION, f"{role} ({why})")

    def test_an_assignment_does_not_unwrap_the_container(self):
        """ОБРАТНАЯ ПОЛОВИНА: `rows = [<путь>]` держит СПИСОК, а не путь."""
        role, why = _role(_CONTAINER_ASSIGN, "join")
        self.assertEqual(role, kmp.ROLE_MENTION, f"{role} ({why})")
        self.assertIn("КОНТЕЙНЕР", why,
                      f"контейнер перестал быть названным: {why}")

    def test_every_declared_binding_node_is_handled_by_the_name_door(self):
        """ОДНА дверь на два читателя: тип в перечне, которого `_role_bound_names`
        не разбирает, есть форма, про которую подъём спросит, а имён не узнает.

        Перечень берётся ИЗ двери (`_ROLE_BINDINGS`), а не набирается здесь:
        свой список означал бы сверку меры с самой собой.
        """
        scenes = {
            ast.Assign: ast.parse("x = 1").body[0],
            ast.AnnAssign: ast.parse("x: int = 1").body[0],
            ast.NamedExpr: ast.parse("(y := 1)").body[0].value,
            ast.withitem: ast.parse("with open(p) as fh:\n    pass").body[0].items[0],
            ast.For: ast.parse("for r in q:\n    pass").body[0],
            ast.AsyncFor: ast.parse(
                "async def f():\n    async for r in q:\n        pass").body[0].body[0],
            ast.comprehension: ast.parse("[p for p in q]").body[0].value.generators[0],
        }
        self.assertEqual(set(kmp._ROLE_BINDINGS), set(scenes),
                         "перечень привязок разошёлся со сценами — сцена не "
                         "предъявлена для КАЖДОГО объявленного типа")
        for kind in kmp._ROLE_BINDINGS:
            with self.subTest(form=kind.__name__):
                self.assertTrue(kmp._role_bound_names(scenes[kind]),
                                f"форма {kind.__name__} перечнем НЕ читается")


class TheTraversalCallCarriesTheValue(unittest.TestCase):
    """Род перечисляющего зова: НАСЛЕДУЕТ род, а не объявляет его."""

    def test_a_traversal_is_its_own_kind(self):
        tree = ast.parse("import ast\nast.walk(t)\n")
        call = next(n for n in ast.walk(tree) if isinstance(n, ast.Call))
        self.assertEqual(kmp._role_call_kind(call), "traverse")

    def test_a_chain_through_a_traversal_reaches_the_claim(self):
        """Цепь длиной ЧЕТЫРЕ: путь → байты → дерево → узел → утверждение."""
        role, why = _role(_TRAVERSAL, "Path")
        self.assertEqual(
            role, kmp.ROLE_MENTION,
            f"перечисление по-прежнему обрывает трал: {role} ({why})")

    def test_a_traversal_of_paths_under_a_runner_stays_an_instrument(self):
        """ОБРАТНАЯ ПОЛОВИНА: перечислитель рода НЕ ставит.

        Объяви его читателем байтов — и здесь пришло бы «СОДЕРЖИМОЕ пути
        пришло к бегуну», то есть НЕ ИЗМЕРЕНО вместо измеренного инструмента.
        """
        role, why = _role(_TRAVERSAL_OF_PATHS, "Path")
        self.assertEqual(
            role, kmp.ROLE_TOOL,
            f"перечисление ПУТЕЙ объявлено содержимым: {role} ({why})")

    def test_the_traversal_vocabulary_does_not_overlap_the_readers(self):
        """Перечни НЕ ПЕРЕСЕКАЮТСЯ — иначе один хвост имел бы два рода, и
        вердикт зависел бы от порядка веток, а не от предмета."""
        self.assertFalse(kmp.TRAVERSAL_CALLS & kmp.CONTENT_CALLS)
        self.assertFalse(kmp.TRAVERSAL_CALLS & kmp.BUILDER_CALLS)
        self.assertFalse(kmp.TRAVERSAL_CALLS & kmp.RUNNER_CALLS)


class TheMeasuredPriceOfTheScope(unittest.TestCase):
    """Цена правки ИЗМЕРЕНА, а не объявлена: направление не переворачивается."""

    def test_no_scene_turns_a_runner_chain_into_a_mention(self):
        """Ни одна из трёх правок не отнимает ИНСТРУМЕНТ.

        Замер #1480 на 170 зовах: `tool` 72 → 72, в обратную сторону
        (разобранное → НЕ РАЗОБРАНО) сдвинулся РОВНО ОДИН зов, и он сдвинулся
        ВЕРНО — его прежнее упоминание было выдумано именно этой коллизией
        имён (`tree` в двух функциях `test_new_capital_census.py`, 140 и 618,
        разбирающих РАЗНЫЕ файлы).
        """
        for scene, tail in ((_TO_RUNNER_CHAIN, "join"),
                            (_TRAVERSAL_OF_PATHS, "Path")):
            with self.subTest(tail=tail):
                role, why = _role(scene, tail)
                self.assertEqual(role, kmp.ROLE_TOOL, f"{role} ({why})")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
