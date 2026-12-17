"""Сторож прибора ширины верхней границы класса ADR-1114.

Предмет — `scripts/unread_probe_form_census.py`. Он отвечает на вопрос «у
скольких членов класса ADR-1114 вердикт `no_probe` утверждением о ПРОБЕ не
является: проба либо потеряна на ДВЕРИ ВВОЗА, либо предъявлена в форме, которой
закрытый перечень форм детектора не читает».

У каждого теста здесь положительный контроль, и у ключевых — ОБРАТНАЯ
половина: форма, отличающаяся от находки РОВНО одним, обязана дать другой род.
Проба, у которой обратной половины нет, зелена по построению.

Две находки ЭТОГО цикла воспроизведены здесь как тесты, потому что обе нашёл
собственный положительный контроль прибора, а не чтение глазами:

* `test_the_assert_message_is_not_a_hand_written_operand` — первая редакция
  читала ПРОЗУ сообщения (`assertEqual(…, …, 'правило ввоза спрашивают не
  те…')`) как предъявление известного члена;
* `test_a_key_into_the_answer_is_not_a_hand_written_operand` — она же считала
  рукописным операндом ключ, которым ответ прибора ЧИТАЮТ (`doc['reason']`,
  `shown.get('reason')`), и предмет раздувался с 15 до 18 именами четырёх
  приборов.

Ось «живое дерево + известный член» у САМОГО этого прибора закрыта пробой
`test_the_live_tree_names_the_hand_verified_known_member`: она зовёт прибор на
ЖИВОМ дереве и предъявляет ему члена прямой стороны — но ИМЕНЕМ СЛОВАРЯ
(`upfc.KNOWN_UNREAD`), а НЕ литералом-путём. Литерал здесь был дефектом, а не
формой: `batteries_of` привязывает батарею к прибору ПО УПОМИНАНИЮ пути, и
названный член получал от детектора исход `has_probe` — то есть контроль
ВЫТАЛКИВАЛ из класса то, что заведён контролировать (замер #1472). Проба при
этом остаётся: без неё прибор был бы членом класса, который сам и мерит (урок
ADR-620), и предъявление живому ответу идёт через `_side_members()`.

Ни одной двери к окружению тесты не открывают: ни часов, ни pid, ни git, ни
сети, ни подпроцессов (`.claude/rules/deployment.md`, §§ про календарь,
личность процесса и git-окружение).
"""
from __future__ import annotations

import ast
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
_TOOL = REPO / "scripts" / "unread_probe_form_census.py"

#: Прибор ввозится ГОЛЫМ ИМЕНЕМ после `sys.path.insert` — НЕ загрузчиком по
#: пути, и это РЕШЕНИЕ, а не стиль. Ровно эту дверь детектор ADR-1114 читает
#: (`known_member_probe_census.subject_keys`), а `spec_from_file_location` он не
#: видит вовсе — и это предмет ADR-1291. Ввези этот прибор загрузчиком, как
#: ввозят себя 13 его кандидатов, — и он сам стал бы НОВЫМ членом класса,
#: который мерит, то есть вырастил бы красный храповик на единицу (измерено
#: этим циклом: `no_probe`, род `battery_without_probe`).
sys.path.insert(0, str(REPO / "scripts"))
import unread_probe_form_census as upfc  # noqa: E402  (после sys.path — намеренно)


dynamic_names = upfc.dynamic_binding_calls_in


@pytest.fixture(scope="module")
def door():
    mod, why = upfc.detector_door()
    if mod is None:
        pytest.fail(f"НЕ ИЗМЕРЕНО: единственная дверь разбора не ввезена: {why} — "
                    "это предпосылка батареи, а не вердикт о приборе")
    return mod


#: Прибор сцены: умолчание корня ЖИВОЕ (`REPO_ROOT` происходит от `__file__`),
#: иначе `is_live_call` не признал бы зов живым и сцена мерила бы не то.
_SUBJECT = (
    "import pathlib\n"
    "REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]\n"
    "def measure(root=None):\n"
    "    root = root or REPO_ROOT\n"
    "    return {}\n"
)

#: Шапка батареи, ввозящей прибор ОПЕРАТОРОМ — такую привязку детектор видит.
_IMPORTS = ("import pathlib\n"
            "import m\n"
            "REPO = pathlib.Path(__file__).resolve().parents[2]\n")

#: Шапка батареи, ввозящей прибор ЗАГРУЗЧИКОМ ПО ПУТИ — такой привязки детектор
#: не видит вовсе, и это единственный способ ввезти прибор-скрипт.
_LOADS = ("import importlib.util\n"
          "import pathlib\n"
          "REPO = pathlib.Path(__file__).resolve().parents[2]\n"
          "_T = REPO / 'scripts' / 'm.py'\n"
          "_s = importlib.util.spec_from_file_location('m_under_test', _T)\n"
          "m = importlib.util.module_from_spec(_s)\n"
          "_s.loader.exec_module(m)\n")


#: Шапка батареи, ввозящей прибор ПО ИМЕНИ ИЗ ПЕРЕМЕННОЙ. Такой привязки
#: статика не видит ПО ПОСТРОЕНИЮ — имя модуля не дано тексту вовсе, — и
#: поэтому именно она, а не загрузчик по пути, есть положительный контроль рода
#: `binding_not_seen` с 17.12: загрузчик по пути детектор ЧИТАЕТ с ADR-1292
#: (`binding_not_seen` 12 → 0), и прежняя сцена перестала воспроизводить род,
#: ради которого заведена. Вместе с ней жил и прежний красный: сцена ждала
#: `binding_not_seen`, а получала `item_form_unread` — то есть мерила мир,
#: которого уже нет.
_DYNAMIC = ("import importlib\n"
            "import pathlib\n"
            "REPO = pathlib.Path(__file__).resolve().parents[2]\n"
            "_NAME = 'm_under' + '_test'\n"
            "m = importlib.import_module(_NAME)\n")


def _scene(tmp_path: pathlib.Path, battery: str, subject: str = _SUBJECT):
    """Одноразовая сцена «прибор + его батарея»."""
    (tmp_path / "scripts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "spa_core" / "tests").mkdir(parents=True, exist_ok=True)
    (tmp_path / "scripts" / "m.py").write_text(subject, encoding="utf-8")
    (tmp_path / "spa_core" / "tests" / "test_m.py").write_text(battery,
                                                               encoding="utf-8")
    return tmp_path, "scripts/m.py", "spa_core/tests/test_m.py"


# ───────────────────── дверь: одна, из дерева запущенного файла ──────────────
def test_the_detector_door_is_imported_from_the_running_tree(door):
    assert door.NO_PROBE == "no_probe"
    assert upfc.RUNNING_TREE == REPO


def test_a_missing_detector_is_unmeasured_with_a_named_reason(tmp_path):
    """«Двери нет» — НЕ ИЗМЕРЕНО с причиной, а не пустой перечень форм."""
    mod, why = upfc.detector_door(running_tree=tmp_path)
    assert mod is None
    assert "детектора нет" in why


def test_a_detector_without_a_declared_door_is_unmeasured(tmp_path):
    """Пропажа ЛЮБОЙ объявленной двери = НЕ ИЗМЕРЕНО, а не «форм не нашлось»."""
    (tmp_path / "spa_core" / "monitoring").mkdir(parents=True)
    (tmp_path / upfc.DETECTOR_REL).write_text("NO_PROBE = 'no_probe'\n",
                                              encoding="utf-8")
    mod, why = upfc.detector_door(running_tree=tmp_path)
    assert mod is None
    assert "нет дверей" in why
    assert "batteries_of" in why


def test_the_declared_door_list_is_not_empty(door):
    """Перечень дверей ОБЪЯВЛЕН: пустой превратил бы отказ в тишину."""
    assert len(upfc.DETECTOR_DOORS) >= 10
    for name in upfc.DETECTOR_DOORS:
        assert hasattr(door, name), name


# ───────────────────── ДВЕРЬ ВВОЗА: первый вопрос, и он раньше формы ─────────
def test_a_loader_call_is_seen(door):
    tree = ast.parse(_LOADS)
    assert set(upfc.loader_calls_in(tree)) == {"spec_from_file_location",
                                               "module_from_spec", "exec_module"}


def test_an_import_only_battery_has_no_loader_call(door):
    """ОБРАТНАЯ половина: привязка оператором загрузчиком не является."""
    assert upfc.loader_calls_in(ast.parse(_IMPORTS)) == []


_PROBE_BODY = ("def test_x():\n"
               "    got = m.measure(REPO)\n"
               "    hand = {'scripts/a.py': 'external_read'}\n"
               "    for key, want in hand.items():\n"
               "        assert got.get(key) == want\n")


def test_a_dynamic_binding_call_is_seen():
    """Дверь перечня: зов ввоза ПО ИМЕНИ ИЗ РАНТАЙМА назван."""
    tree = ast.parse(_DYNAMIC)
    assert dynamic_names(tree) == ["import_module"]


def test_a_literal_module_name_is_not_a_dynamic_binding():
    """ОБРАТНАЯ половина — РОВНО одно отличие: имя дано ТЕКСТОМ.

    Литеральное имя статике ЧИТАЕТСЯ, и считать его невидимым значило бы
    раздувать род `binding_not_seen` на ровном месте.
    """
    literal = ("import importlib\n"
               "m = importlib.import_module('m_under_test')\n")
    assert dynamic_names(ast.parse(literal)) == []


def test_a_dynamically_bound_battery_loses_the_probe_at_the_door(tmp_path, door):
    """Привязки не видно ⇒ НИ ОДНО утверждение батареи детектору не видно.

    Имя модуля собрано В РАНТАЙМЕ, поэтому статике оно не даётся ПО
    ПОСТРОЕНИЮ — род `binding_not_seen` воспроизводится здесь не из-за пробела
    в читателе, который завтра закроют, а из-за свойства самого текста.
    """
    root, subject, battery = _scene(tmp_path, _DYNAMIC + _PROBE_BODY)
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] == upfc.BINDING_NOT_SEEN, row
    assert "import" in row["why"]


def test_a_loader_bound_battery_is_no_longer_lost_at_the_door(tmp_path, door):
    """ЗАМЕР ADR-1292, записанный как ОБРАТНАЯ половина предыдущего.

    Та же сцена с РОВНО одним отличием — прибор ввезён загрузчиком по пути, —
    и род обязан быть УЖЕ НЕ `binding_not_seen`: детектор эту дверь читает.
    Прежняя редакция теста ждала здесь `binding_not_seen` и была КРАСНОЙ на
    чистом `origin/main` (замер 17.12: `item_form_unread` против ожидаемого
    `binding_not_seen`) — чинится ожидание, а не проверка.
    """
    root, subject, battery = _scene(tmp_path, _LOADS + _PROBE_BODY)
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] != upfc.BINDING_NOT_SEEN, row
    assert row["genus"] in upfc.SUBJECT_GENERA, row


def test_an_import_bound_battery_is_not_lost_at_the_door(tmp_path, door):
    """ОБРАТНАЯ половина — РОВНО одно отличие: прибор ввезён ОПЕРАТОРОМ."""
    root, subject, battery = _scene(
        tmp_path,
        _IMPORTS +
        "def test_x():\n"
        "    got = m.measure(REPO)\n"
        "    hand = {'scripts/a.py': 'external_read'}\n"
        "    for key, want in hand.items():\n"
        "        assert got.get(key) == want\n")
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] != upfc.BINDING_NOT_SEEN, row
    assert row["genus"] == upfc.ITEM_FORM_UNREAD, row


def test_one_import_bound_battery_is_enough_to_see_the_binding(tmp_path, door):
    """Вопрос задаётся о ПРИБОРЕ, а не о батарее: видна хоть одна ⇒ не потеря."""
    root, subject, battery = _scene(
        tmp_path,
        _IMPORTS +
        "def test_x():\n"
        "    got = m.measure(REPO)\n"
        "    assert 'scripts/a.py' in got\n")
    (tmp_path / "spa_core" / "tests" / "test_loader.py").write_text(
        _LOADS + "def test_y():\n    assert m\n", encoding="utf-8")
    row = upfc.classify_subject(door, root, subject,
                                [battery, "spa_core/tests/test_loader.py"])
    assert row["genus"] != upfc.BINDING_NOT_SEEN, row


# ───────────────────── члено-подобие: признак берётся У ДЕТЕКТОРА ────────────
def test_a_path_is_member_like(door):
    assert upfc.member_like(door, "scripts/cartographer/brief.py")
    assert upfc.member_like(door, "scripts/cartographer/brief.py::REQUIRED_DIFF_KEYS")
    # ДЫРА СЦЕНЫ, найденная мутацией M05 замера #1469: путь БЕЗ косой черты
    # отличает отсечение `::` от запасного признака «в строке есть `/`».
    # Без него мутация «не резать по `::`» оставалась зелёной.
    assert upfc.member_like(door, "brief.py::REQUIRED_DIFF_KEYS")


def test_an_upper_constant_is_member_like(door):
    assert upfc.member_like(door, "SPA_PYTEST_STREAM")


def test_prose_is_not_member_like(door):
    """ОБРАТНАЯ половина: ярлык состояния именем члена не является."""
    assert not upfc.member_like(door, "external_read")
    assert not upfc.member_like(door, "не измерено")
    assert not upfc.member_like(door, 17)


# ───────────────────── СОДЕРЖИМОЕ набора, а не его имя ───────────────────────
def test_dict_keys_are_the_items_of_a_hand_written_set(door):
    node = ast.parse("{'scripts/a.py': 1, 'scripts/b.py': 2}").body[0].value
    assert upfc.collection_items(node, door) == ["scripts/a.py", "scripts/b.py"]


def test_a_collection_without_member_like_items_yields_nothing(door):
    """ОБРАТНАЯ половина: набор прозы набором известных членов не является."""
    node = ast.parse("{'external_read': 1, 'haystack': 2}").body[0].value
    assert upfc.collection_items(node, door) == []


def test_a_non_collection_yields_nothing(door):
    assert upfc.collection_items(ast.parse("f(x)").body[0].value, door) == []


def test_a_loop_over_a_hand_written_set_names_its_variable(door):
    fn = ast.parse(
        "def test_x():\n"
        "    hand = {'scripts/a.py': 'external_read'}\n"
        "    for key, want in hand.items():\n"
        "        assert got.get(key) == want\n").body[0]
    got = upfc.hand_written_loop_items(fn, door, frozenset({"got"}))
    assert "key" in got
    assert got["key"] == ["scripts/a.py"]


def test_a_loop_over_the_instruments_own_answer_is_not_hand_written(door):
    """ОБРАТНАЯ половина — РОВНО одно отличие: набор происходит ОТ ОТВЕТА.

    Сверять ответ прибора с его же ответом — известный класс дефекта
    (ADR-913), и пробой известного члена такая форма не является.
    """
    fn = ast.parse(
        "def test_x():\n"
        "    for key in got:\n"
        "        assert key\n").body[0]
    assert upfc.hand_written_loop_items(fn, door, frozenset({"got"})) == {}


def test_a_loop_mixing_the_answer_with_a_hand_written_set_is_not_hand_written(door):
    """ДЫРА СЦЕНЫ, найденная мутацией M09 замера #1469.

    Сцена выше не различала НИЧЕГО: у голого `got` набора-литерала нет вовсе,
    поэтому мутация «не спрашивать, запятнан ли источник цикла» её пережила.
    Различает СМЕШАННЫЙ источник — он называет и ответ прибора, и рукописный
    набор, — и выбор тут консервативный: смешанное считается происходящим от
    ответа, потому что сверка ответа с его же ответом есть известный класс
    дефекта (ADR-913).
    """
    fn = ast.parse(
        "def test_x():\n"
        "    hand = {'scripts/a.py': 1}\n"
        "    for key in got.get('x', hand):\n"
        "        assert key\n").body[0]
    assert upfc.hand_written_loop_items(fn, door, frozenset({"got"})) == {}


# ───────────────────── СООБЩЕНИЕ операндом не является ───────────────────────
def test_the_assert_message_is_not_a_hand_written_operand(door):
    """Находка ОБРАТНОЙ половины этого цикла, воспроизведённая дословно."""
    node = ast.parse(
        "self.assertEqual(callers, {'a', 'b'}, "
        "'правило ввоза спрашивают не те: появилась вторая дорога')"
    ).body[0].value
    claim = upfc.compared_parts(node, door)
    assert claim is not None
    texts = [n.value for n in ast.walk(claim)
             if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert "правило ввоза спрашивают не те: появилась вторая дорога" not in texts
    assert "a" in texts


def test_a_bare_assert_message_is_not_a_hand_written_operand(door):
    node = ast.parse("assert got == 1, 'пояснение словами'").body[0]
    claim = upfc.compared_parts(node, door)
    texts = [n.value for n in ast.walk(claim)
             if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert texts == []


def test_a_non_assertion_has_no_compared_part(door):
    assert upfc.compared_parts(ast.parse("print(1)").body[0], door) is None


def test_the_value_arity_is_declared_for_every_assert_method(door):
    """Арность объявлена у КАЖДОГО метода детектора: умолчание 1 режет операнд."""
    missing = sorted(set(door._ASSERT_METHODS) - set(upfc.ASSERT_VALUE_ARITY))
    assert missing == [], missing


# ───────────────────── КЛЮЧ В ОТВЕТ операндом не является ────────────────────
def test_a_key_into_the_answer_is_not_a_hand_written_operand(door):
    """Вторая находка цикла: `doc['reason']` — доступ, а не предъявление."""
    claim = ast.parse("doc['calibration_blind'] == []").body[0].value
    genus, _ = upfc.claim_genus(claim, door, frozenset({"doc"}), {}, {})
    assert genus is None


def test_the_same_access_written_as_get_is_also_not_an_operand(door):
    """Отсечь скобки и не отсечь `.get` = судить о СПОСОБЕ ЗАПИСИ."""
    claim = ast.parse("str(shown.get('reason')) in why").body[0].value
    genus, _ = upfc.claim_genus(claim, door, frozenset({"shown", "why"}), {}, {})
    assert genus is None


def test_the_same_literal_in_a_hand_written_dict_is_still_an_operand(door):
    """ОБРАТНАЯ половина: ТОТ ЖЕ литерал вне доступа к ответу — предъявление."""
    claim = ast.parse("got == {'reason': 1}").body[0].value
    genus, evidence = upfc.claim_genus(claim, door, frozenset({"got"}), {}, {})
    assert genus == upfc.UNREAD_LITERAL
    assert "reason" in evidence


def test_a_key_into_a_name_the_answer_did_not_taint_is_an_operand(door):
    """ОБРАТНАЯ половина: доступ к РУКОПИСНОМУ словарю операндом остаётся."""
    claim = ast.parse("got == hand['external_read']").body[0].value
    genus, _ = upfc.claim_genus(claim, door, frozenset({"got"}), {}, {})
    assert genus == upfc.UNREAD_LITERAL


# ───────────────────── порядок подродов: сильнейший первым ───────────────────
def test_the_loop_item_subgenus_wins_over_a_bare_literal(door):
    """Порядок подродов есть часть МЕРЫ: предъявленное ИМЯ сильнее ярлыка."""
    claim = ast.parse("got.get(key) == 'external_read'").body[0].value
    genus, evidence = upfc.claim_genus(
        claim, door, frozenset({"got"}), {"key": ["scripts/a.py"]}, {})
    assert genus == upfc.UNREAD_LOOP_ITEMS
    assert "scripts/a.py" in evidence


def test_a_foreign_declared_constant_is_a_subgenus(door):
    claim = ast.parse("kinds.get(door.UNMEASURED, 0) == 0").body[0].value
    genus, evidence = upfc.claim_genus(claim, door, frozenset({"kinds"}), {}, {})
    assert genus == upfc.UNREAD_CONSTANT
    assert "UNMEASURED" in evidence


def test_an_assertion_made_only_of_the_answer_has_no_subgenus(door):
    """ОБРАТНАЯ половина: каждый операнд из ответа ⇒ подрода НЕТ."""
    claim = ast.parse("len(got) == len(form)").body[0].value
    genus, evidence = upfc.claim_genus(
        claim, door, frozenset({"got", "form"}), {}, {})
    assert genus is None
    assert evidence == ""


# ───────────────────── разбор ОДНОГО прибора: остальные исходы ───────────────
def test_the_form_the_detector_reads_is_not_the_subject(tmp_path, door):
    """ОБРАТНАЯ половина: имя члена стои́т ЛИТЕРАЛОМ-путём — эту форму детектор
    читает сам, и назвать её «неузнанной» значило бы присвоить чужую находку."""
    root, subject, battery = _scene(
        tmp_path,
        _IMPORTS +
        "def test_x():\n"
        "    got = m.measure(REPO)\n"
        "    assert 'scripts/a.py' in got\n")
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] not in upfc.SUBJECT_GENERA, row


def test_the_declared_loop_form_the_detector_reads_is_not_the_subject(tmp_path,
                                                                     door):
    """ДЫРА СЦЕНЫ, найденная мутацией M17 замера #1469.

    Сцена выше (имя члена ЛИТЕРАЛОМ-путём) не различала НИЧЕГО: такой литерал
    и так члено-подобен, поэтому род `literal_outside_item_forms` на нём не
    срабатывает, и мутация, снявшая отсев «эту форму детектор ЧИТАЕТ», её
    пережила. Различает ВТОРАЯ читаемая форма — цикл по набору, чьё ИМЯ
    подходит под `KNOWN|DECLARED|EXPECTED|SCENES|MEMBERS`: без отсева прибор
    назвал бы её «неузнанной», то есть присвоил бы себе чужую находку.
    """
    root, subject, battery = _scene(
        tmp_path,
        _IMPORTS +
        "def test_x():\n"
        # набор объявлен ВНУТРИ теста: у модульного `ast.walk(fn)` его не
        # видит, и сцена снова не различала бы НИЧЕГО (вторая редакция этой
        # сцены, замер #1469)
        "    KNOWN = {'scripts/a.py': 1}\n"
        "    got = m.measure(REPO)\n"
        "    for key in KNOWN:\n"
        "        assert key in got\n")
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] not in upfc.SUBJECT_GENERA, row


def test_an_assertion_over_the_answer_alone_is_a_true_member(tmp_path, door):
    root, subject, battery = _scene(
        tmp_path,
        _IMPORTS +
        "def test_x():\n"
        "    got = m.measure(REPO)\n"
        "    assert len(got) == len(got)\n")
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] == upfc.TRUE_SELF_COMPARISON, row


def test_a_battery_without_a_live_call_is_a_true_member(tmp_path, door):
    root, subject, battery = _scene(
        tmp_path,
        "import tempfile\n"
        "import m\n"
        "def test_x():\n"
        "    with tempfile.TemporaryDirectory() as d:\n"
        "        got = m.measure(d)\n"
        "        assert got == {}\n")
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] == upfc.TRUE_NO_ASSERTION, row


def test_no_battery_at_all_is_unmeasured(tmp_path, door):
    root, subject, _ = _scene(tmp_path, "def test_x():\n    pass\n")
    row = upfc.classify_subject(door, root, subject, [])
    assert row["genus"] == upfc.GENUS_UNMEASURED
    assert "батареи нет" in row["why"]


def test_an_unparsable_battery_is_unmeasured_not_a_true_member(tmp_path, door):
    """Непрочитанная батарея — НЕ «пробы нет» (инв. #17)."""
    root, subject, battery = _scene(tmp_path, "def test_x(:\n")
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] == upfc.GENUS_UNMEASURED
    assert "SyntaxError" in row["why"]


def test_one_unparsable_battery_among_readable_ones_is_still_unmeasured(tmp_path,
                                                                        door):
    """ДЫРА СЦЕНЫ, найденная мутацией M18 замера #1469.

    Сцена с ОДНОЙ битой батареей не различала НИЧЕГО: раннего выхода «ни одна
    батарея не прочитана» ей хватало, и мутация, снявшая ПОЗДНЮЮ ветку
    «прочитано не всё», её пережила. Различает смешанный набор: одна батарея
    читается (и живого зова в ней нет), вторая НЕ читается — «пробы нет» о таком
    приборе утверждать нечем (инв. #17).
    """
    root, subject, battery = _scene(
        tmp_path,
        "import tempfile\n"
        "import m\n"
        "def test_x():\n"
        "    with tempfile.TemporaryDirectory() as d:\n"
        "        assert m.measure(d) == {}\n")
    broken = "spa_core/tests/test_broken.py"
    (tmp_path / broken).write_text("def test_y(:\n", encoding="utf-8")
    row = upfc.classify_subject(door, root, subject, [battery, broken])
    assert row["genus"] == upfc.GENUS_UNMEASURED, row
    assert "SyntaxError" in row["why"]


def test_an_unreadable_subject_is_unmeasured(tmp_path, door):
    root, subject, battery = _scene(tmp_path, _IMPORTS + "def test_x():\n    pass\n")
    (tmp_path / subject).unlink()
    row = upfc.classify_subject(door, root, subject, [battery])
    assert row["genus"] == upfc.GENUS_UNMEASURED
    assert "прибор не прочитан" in row["why"]


# ───────────────────── исходы и коды возврата различимы ──────────────────────
def _report(counts, unparsed=None):
    rows = []
    for genus, n in counts.items():
        rows += [{"rel": f"r{genus}{i}", "genus": genus, "why": "", "battery": None,
                  "test": None, "evidence": None} for i in range(n)]
    full = {genus: counts.get(genus, 0) for genus in upfc.ALL_GENERA}
    subject = sum(full[g] for g in upfc.SUBJECT_GENERA)
    return {"repo_root": "/x", "detector": "/d", "subject_source": "вход",
            "population": len(rows), "counts": full, "subject": subject,
            "fork": (subject, subject + full[upfc.GENUS_UNMEASURED]),
            "rows": rows, "unparsed_batteries": unparsed or {}}


def test_a_measured_zero_is_code_zero():
    assert upfc.exit_code(_report({upfc.TRUE_NO_ASSERTION: 3})) == 0


def test_a_named_subject_is_code_one():
    assert upfc.exit_code(_report({upfc.BINDING_NOT_SEEN: 2})) == 1


def test_unmeasured_without_a_subject_is_code_two():
    """Третий исход отделён: «ничего не нашли» и «не смотрели» — разное."""
    assert upfc.exit_code(_report({upfc.GENUS_UNMEASURED: 1})) == 2


def test_an_unparsable_battery_alone_is_code_two():
    assert upfc.exit_code(_report({upfc.TRUE_NO_ASSERTION: 1},
                                  {"spa_core/tests/test_q.py": "SyntaxError"})) == 2


def test_the_genus_list_is_closed_and_sums_to_the_population():
    assert set(upfc.ALL_GENERA) == set(upfc.SUBJECT_GENERA) | set(upfc.TRUE_GENERA) \
        | {upfc.GENUS_UNMEASURED}
    assert len(upfc.ALL_GENERA) == 5
    rep = _report({upfc.ITEM_FORM_UNREAD: 2, upfc.TRUE_NO_ASSERTION: 1,
                   upfc.GENUS_UNMEASURED: 1})
    assert sum(rep["counts"].values()) == rep["population"]


def test_the_genus_order_puts_the_door_before_the_form():
    """Ранняя потеря не прячется за поздней — иначе ответ был бы о форме там,
    где формы никто не спросил."""
    assert upfc.SUBJECT_GENERA.index(upfc.BINDING_NOT_SEEN) < \
        upfc.SUBJECT_GENERA.index(upfc.ITEM_FORM_UNREAD)


# ───────────────────── калибровка: известный член по обе стороны ─────────────
def _row(rel: str, genus: str) -> dict:
    """Строка отчёта о НАЗВАННОМ приборе. Имя приходит ПАРАМЕТРОМ, а не
    литералом: литерал-путь в ЭТОЙ батарее вытолкнул бы названного из класса
    (см. предупреждение у `KNOWN_BINDING_SEEN`)."""
    return {"rel": rel, "genus": genus, "why": "", "battery": None,
            "test": None, "evidence": None}


def _side_members() -> tuple[str, str]:
    """Пара «член прямой стороны · член обратной» — ИЗ САМИХ СЛОВАРЕЙ прибора."""
    (unread_rel, (unread_genus, _why)), = upfc.KNOWN_UNREAD.items()
    seen_rel = sorted(upfc.KNOWN_BINDING_SEEN)[0]
    assert unread_genus in upfc.SUBJECT_GENERA, unread_genus
    return unread_rel, seen_rel


def test_a_lost_known_member_refutes_the_form():
    unread_rel, _seen = _side_members()
    rep = _report({})
    rep["rows"] = [_row(unread_rel, upfc.TRUE_NO_ASSERTION),
                   _row(_seen, upfc.ITEM_FORM_UNREAD)]
    control = upfc.calibrate(rep)
    assert control["lost"], "потерянный известный член обязан ОПРОВЕРГАТЬ форму"
    assert unread_rel in control["lost"][0]
    assert control["vacuous"] == [], ("член В ОХВАТЕ, но с чужим родом — это "
                                     "ОПРОВЕРЖЕНИЕ, а не вакуум")


def test_a_seen_binding_called_lost_refutes_the_form():
    """ОБРАТНАЯ половина калибровки: прибор с видимой привязкой, объявленный
    потерянным на двери, тоже ОПРОВЕРГАЕТ форму."""
    unread_rel, seen_rel = _side_members()
    rep = _report({})
    rep["rows"] = [_row(seen_rel, upfc.BINDING_NOT_SEEN),
                   _row(unread_rel, upfc.KNOWN_UNREAD[unread_rel][0])]
    control = upfc.calibrate(rep)
    assert control["lost"]
    assert seen_rel in control["lost"][0]


def test_a_known_member_outside_the_scope_is_not_a_lost_member():
    """Третий исход калибровки: члена нет в ОХВАТЕ — это не потеря формы."""
    control = upfc.calibrate(_report({}))
    assert control["lost"] == []
    assert control["out_of_scope"], "член вне охвата обязан быть НАЗВАН"


# ─────────── ВАКУУМ контроля: третий исход СТОРОНЫ, и он не «чисто» ──────────
def test_a_side_without_a_single_member_in_scope_is_vacuous():
    """НАХОДКА цикла #1472: обе стороны ушли в `out_of_scope`, а прибор печатал
    ширину. Сторона без единого члена в охвате не утверждает НИЧЕГО."""
    control = upfc.calibrate(_report({}))
    assert control["vacuous"], "сторона без члена в охвате обязана быть НАЗВАНА"
    assert len(control["vacuous"]) == len(upfc.CONTROL_SIDES), control["vacuous"]
    code, lines = upfc.control_verdict(control)
    assert code == 2, "вакуумный контроль есть НЕ ИЗМЕРЕНО, а не «чисто»"
    assert any("ВАКУУМЕН" in line for line in lines), lines


def test_a_side_with_a_member_in_scope_is_not_vacuous():
    """ОБРАТНАЯ половина — РОВНО одно отличие: у КАЖДОЙ стороны член в охвате."""
    unread_rel, seen_rel = _side_members()
    rep = _report({})
    rep["rows"] = [_row(unread_rel, upfc.KNOWN_UNREAD[unread_rel][0]),
                   _row(seen_rel, upfc.ITEM_FORM_UNREAD)]
    control = upfc.calibrate(rep)
    assert control["vacuous"] == [], control["vacuous"]
    assert control["lost"] == [], control["lost"]
    assert upfc.control_verdict(control) == (0, [])


def test_one_live_side_does_not_cover_for_the_other():
    """Вакуум меряется У КАЖДОЙ стороны отдельно: целая вторая сторона
    вакуума первой НЕ возмещает — иначе контроль был бы наполовину немым."""
    unread_rel, seen_rel = _side_members()
    rep = _report({})
    rep["rows"] = [_row(seen_rel, upfc.ITEM_FORM_UNREAD)]
    control = upfc.calibrate(rep)
    assert len(control["vacuous"]) == 1, control["vacuous"]
    assert upfc.SIDE_UNREAD in control["vacuous"][0]
    assert upfc.control_verdict(control)[0] == 2


def test_the_mirror_side_vacuum_is_named_for_its_own_side():
    """ОБРАТНАЯ половина предыдущей сцены, и она нужна ОТДЕЛЬНО (замер #1473).

    Предыдущая проба держит сцену «в охвате только ОБРАТНАЯ сторона». Пока она
    стояла одна, мутация «засчитать члена прямой стороны стороне ОБРАТНОЙ»
    (`in_scope[SIDE_UNREAD] += 1` → `in_scope[SIDE_BINDING_SEEN] += 1`)
    ВЫЖИВАЛА: на той сцене мутируемая строка не исполняется вовсе — член
    прямой стороны в охват не попадает. Здесь охват зеркальный, и вакуум
    обязан быть назван у ЧУЖОЙ, обратной стороны; перепутай счётчики — и
    прибор назовёт вакуумной ту сторону, член которой как раз в охвате ЕСТЬ.
    """
    unread_rel, _seen = _side_members()
    rep = _report({})
    rep["rows"] = [_row(unread_rel, upfc.KNOWN_UNREAD[unread_rel][0])]
    control = upfc.calibrate(rep)
    assert len(control["vacuous"]) == 1, control["vacuous"]
    assert upfc.SIDE_BINDING_SEEN in control["vacuous"][0], control["vacuous"]
    assert upfc.SIDE_UNREAD not in control["vacuous"][0], (
        "вакуумной названа сторона, член которой В ОХВАТЕ — счётчики сторон "
        "перепутаны")
    assert control["lost"] == [], control["lost"]


def test_the_refuted_and_the_vacuous_causes_are_not_glued():
    """Код ОДИН (2), причины РАЗНЫЕ: склей их — и «форму опровергли» стало бы
    неотличимо от «контроля больше нет»."""
    unread_rel, seen_rel = _side_members()
    rep = _report({})
    rep["rows"] = [_row(unread_rel, upfc.TRUE_NO_ASSERTION),
                   _row(seen_rel, upfc.ITEM_FORM_UNREAD)]
    refuted = upfc.control_verdict(upfc.calibrate(rep))[1]
    vacuous = upfc.control_verdict(upfc.calibrate(_report({})))[1]
    assert any("ОПРОВЕРГНУТА" in line for line in refuted), refuted
    assert not any("ВАКУУМЕН" in line for line in refuted), refuted
    assert any("ВАКУУМЕН" in line for line in vacuous), vacuous
    assert not any("ОПРОВЕРГНУТА" in line for line in vacuous), vacuous


def test_a_retired_control_member_is_named_not_dropped():
    """Снятый член НЕ исчезает молча: у каждого НАЗВАНА причина (карточка
    `inbox-kontrol-pribora-shiriny-ostalsya-s-pusto`, п. 3)."""
    assert upfc.RETIRED_CONTROL, "снятые члены обязаны быть НАЗВАНЫ"
    for rel, reason in upfc.RETIRED_CONTROL.items():
        assert rel not in upfc.KNOWN_UNREAD, rel
        assert rel not in upfc.KNOWN_BINDING_SEEN, rel
        assert len(reason) > 80, (rel, reason)
        assert "замер" in reason or "17.12" in reason, (rel, reason)


def test_main_refuses_a_vacuous_control_instead_of_printing_the_width(
        tmp_path, capsys, door):
    """ПРОВОДКА мерится ПОВЕДЕНИЕМ, а не словом в тексте (урок #1470).

    Сцена: охват назван ВХОДОМ и НИ ОДНОГО члена контроля в нём нет — ровно то
    состояние, в котором прибор 17.12 печатал ширину «30 из 57». `main()`
    обязан вернуть 2 и число НЕ НАПЕЧАТАТЬ.
    """
    _scene(tmp_path, _IMPORTS + _PROBE_BODY)
    code = upfc.main(["--repo-root", str(tmp_path), "--subjects", "scripts/m.py"])
    text = capsys.readouterr().out
    assert code == 2, text
    assert "ВАКУУМЕН" in text, text
    assert "ВИЛКА ширины" not in text, ("ширина напечатана под вакуумным "
                                        "контролем — это и есть находка #1472")
    assert "СНЯТ РАНЕЕ" in text, "снятый член обязан быть НАЗВАН и в отказе"


def test_main_prints_the_width_when_the_control_holds(tmp_path, capsys, door):
    """ОБРАТНАЯ половина — РОВНО одно отличие: члены контроля В ОХВАТЕ.

    Без неё мутация «отказывать ВСЕГДА» прошла бы: отказ, не умеющий
    пропускать, мерой контроля не является.
    """
    unread_rel, seen_rel = _side_members()
    code = upfc.main(["--repo-root", str(REPO), "--subjects", unread_rel, seen_rel])
    text = capsys.readouterr().out
    assert "ВАКУУМЕН" not in text, text
    assert "ВИЛКА ширины" in text, text
    assert code in (0, 1), (code, text)


def test_the_battery_names_no_control_member_by_literal():
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ самоуничтожения контроля (находка #1472).

    Литерал-путь в ЭТОЙ батарее привязывает её к названному прибору
    (`batteries_of` читает УПОМИНАНИЕ), и `probes_in_battery` засчитывает ему
    ЛЮБУЮ пробу этой батареи — так член контроля получает исход `has_probe` и
    ВЫХОДИТ из класса, который заведён контролировать. Замер 17.12:
    `tier_data_name_leak.py` ушёл из класса РОВНО по этой причине — своя
    батарея давала ему 0 проб, эта 1.
    """
    tree = ast.parse(pathlib.Path(__file__).read_text(encoding="utf-8"))
    literals = {node.value for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    guarded = set(upfc.KNOWN_UNREAD) | set(upfc.KNOWN_BINDING_SEEN)
    named = sorted(rel for rel in guarded
                   if rel in literals
                   or pathlib.PurePath(rel).name in literals)
    assert named == [], ("батарея называет члена контроля литералом и тем "
                         f"выталкивает его из класса: {named}")


def test_the_known_member_declaration_carries_a_reason():
    for rel, (genus, reason) in upfc.KNOWN_UNREAD.items():
        assert genus in upfc.ALL_GENERA, rel
        assert len(reason.strip()) > 40, rel
    for rel, reason in upfc.KNOWN_BINDING_SEEN.items():
        assert len(reason.strip()) > 40, rel


def test_both_sides_of_the_control_are_non_empty():
    """Контроль с одной стороной не способен опровергнуть форму."""
    assert upfc.KNOWN_UNREAD and upfc.KNOWN_BINDING_SEEN


# ───────────────────── ЖИВОЕ дерево + ИЗВЕСТНЫЙ член ─────────────────────────
def test_the_live_tree_names_the_hand_verified_known_member(door):
    """ЖИВОЕ дерево + ИЗВЕСТНЫЙ член, предъявленный литералом-ПУТЁМ.

    Сцена в одноразовом каталоге проверяет ТУ ФОРМУ, которую автор держал в
    голове, и потому опровергнуть саму форму не способна (ADR-1040). Эта проба
    зовёт прибор на ЖИВОМ дереве и предъявляет ему члена, вычитанного руками.
    """
    unread_rel, seen_rel = _side_members()
    report = upfc.measure(repo_root=REPO, door=door,
                          subjects=[unread_rel, seen_rel])
    rows = {row["rel"]: row for row in report["rows"]}
    assert unread_rel in rows
    assert rows[unread_rel]["genus"] == upfc.KNOWN_UNREAD[unread_rel][0], rows
    assert rows[seen_rel]["genus"] != upfc.BINDING_NOT_SEEN, rows
    control = upfc.calibrate(report)
    assert control["lost"] == []
    assert control["vacuous"] == [], ("оба члена названы ВХОДОМ — вакуума быть "
                                      "не может")


def test_the_scope_is_an_input_and_the_default_is_printed(door):
    """Охват — ВХОД (ADR-1219), и выбор ПЕЧАТАЕТСЯ."""
    _unread, seen_rel = _side_members()
    report = upfc.measure(repo_root=REPO, door=door, subjects=[seen_rel])
    assert "ВХОД" in report["subject_source"]
    text = upfc.render(report, upfc.calibrate(report))
    assert report["subject_source"] in text
    assert str(REPO) in text


# ───────────────────── прибор не заводит своих копий и только ЧИТАЕТ ─────────
def _tool_tree():
    return ast.parse(_TOOL.read_text(encoding="utf-8"))


def test_the_prober_keeps_no_second_copy_of_the_detectors_forms():
    """Своя копия признака = прибор отвечал бы на СВОЙ вопрос, не на нужный."""
    assigned = {node.targets[0].id for node in ast.walk(_tool_tree())
                if isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)}
    for forbidden in ("_PATH_ITEM", "_UPPER_ITEM", "_DECLARED_SOURCE",
                      "_DECLARED_SLOT", "BATTERY_DIRS", "ITEM_FORMS",
                      "_ASSERT_METHODS"):
        assert forbidden not in assigned, forbidden
    assert "re" not in {alias.name for node in ast.walk(_tool_tree())
                        if isinstance(node, ast.Import) for alias in node.names}


def test_the_prober_only_reads():
    """Ни записи, ни подпроцесса, ни сети — ADVISORY измеряется, а не обещается."""
    tree = _tool_tree()
    called = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute):
                called.add(func.attr)
            elif isinstance(func, ast.Name):
                called.add(func.id)
    for forbidden in ("write_text", "write_bytes", "unlink", "rmtree", "mkdir",
                      "run", "Popen", "check_output", "urlopen", "replace"):
        assert forbidden not in called, forbidden
    assert "subprocess" not in {alias.name for node in ast.walk(tree)
                                if isinstance(node, ast.Import)
                                for alias in node.names}


def test_the_prober_declares_the_llm_ban():
    assert "LLM_FORBIDDEN" in _TOOL.read_text(encoding="utf-8")
