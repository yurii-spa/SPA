"""Батарея прибора `one_predicate_axis_census` (ADR-1213).

Каждая проверка рвёт РОВНО одно звено мерки и называет его; рядом стои́т
обратная половина — «нерваная сцена находкой НЕ объявляется». Сцены
синтетические: предмет мерки — ФОРМА исходника, и копия живого дерева ответила
бы о состоянии дерева, а не о мерке.

Класс, ради которого прибор написан (ADR-1212): наблюдение подписано ДВУМЯ
утверждениями — «исход не соврал» и «предел соблюдён», — а мерка задаёт ОДИН
вопрос и молчит в сторону «чисто».
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import one_predicate_axis_census as opc


def _found(source: str):
    """Все найденные пары сцены: предмет (нижняя граница) + полоса вилки."""
    doc = opc.analyse(ast.parse(source))
    return ([(i["quantity"], i["threshold"]) for i in doc["subject"]],
            [(i["quantity"], i["threshold"]) for i in doc["band"]])


#: Форма известного члена: исход в строке · объявленный предел · измеренная
#: величина · печать рядом · сравнения НЕТ.
MEMBER = '''
LIMIT_S = 0.001

def trace(*, limit_s: float = LIMIT_S):
    t0 = clock()
    return {"outcome": "ok", "limit_s": limit_s, "wall_s": round(clock() - t0, 6)}

def report(row):
    return f"предел {row['limit_s']} с · стена {row['wall_s']} с"
'''


class TestTheKnownMemberIsFound(unittest.TestCase):

    def test_the_member_form_is_a_subject(self):
        """Положительный контроль: форма ADR-1212 до починки — НАХОДКА."""
        subject, band = _found(MEMBER)
        self.assertEqual(subject, [("wall_s", "limit_s")],
                         f"известный член класса потерян: предмет={subject} вилка={band}")

    def test_adding_the_second_predicate_removes_the_member(self):
        """Обратная половина: ВТОРОЙ предикат снимает находку.

        Это и есть «мерка различает починку»: без этой проверки прибор мог бы
        объявлять находкой любую пару и выглядеть работающим.
        """
        fixed = MEMBER + '''
def classify(row):
    wall, limit = row.get("wall_s"), row.get("limit_s")
    return "honoured" if wall <= limit else "blown"
'''
        subject, band = _found(fixed)
        self.assertEqual((subject, band), ([], []),
                         "пара сведена сравнением, а мерка всё равно объявляет находку")

    def test_a_ratio_comparison_also_counts_as_judging(self):
        """`wall / limit > 1.0` — законное суждение ОТНОШЕНИЕМ на одной стороне."""
        fixed = MEMBER + '''
def classify(row):
    return "blown" if row["wall_s"] / row["limit_s"] > 1.0 else "honoured"
'''
        subject, band = _found(fixed)
        self.assertEqual((subject, band), ([], []),
                         "сведение отношением на ОДНОЙ стороне суждением не зачлось")

    def test_the_shipped_calibration_refuses_when_the_member_is_lost(self):
        """Калибровка — не записка: она ОТКАЗЫВАЕТ, а не предупреждает."""
        ok, lines = opc.self_check()
        self.assertTrue(ok, f"калибровка прибора красна: {lines}")
        self.assertTrue(any("известный член найден" in ln for ln in lines), lines)

    def test_a_failed_calibration_stops_the_verdict_and_prints_no_numbers(self):
        """Отказ калибровки ГЕЙТИТ вердикт, а не печатается рядом с числами.

        Без этого звена прибор, потерявший известного члена, всё равно объявил бы
        «предмет N» — и это был бы ответ О СЕБЕ, выданный за ответ о мире.
        """
        saved = opc.self_check
        try:
            opc.self_check = lambda: (False, ["калибровка: подменена сценой"])
            code, lines, doc = opc.verdict(Path(opc.__file__).resolve().parents[1])
        finally:
            opc.self_check = saved
        self.assertEqual(code, opc.EXIT_UNMEASURED)
        self.assertEqual(doc["verdict"], opc._V_UNMEASURED)
        self.assertEqual(doc["nature"], "calibration_lost")
        self.assertNotIn("ПРЕДМЕТ", "\n".join(lines),
                         "числа напечатаны при потерянной калибровке")

    def test_a_blind_measure_says_so_and_does_not_blame_the_fix(self):
        """ПРИЧИНА отказа называется ВЕРНО: «слепа» ≠ «не различает починку».

        Вердикт у двух звеньев один и тот же, а причины РАЗНЫЕ, и подмена
        причины при верном вердикте — ровно то, что пережило первый мутационный
        прогон #1373. Поэтому сверяется и вердикт, и причина.
        """
        saved = opc._SCENE_BEFORE
        try:
            opc._SCENE_BEFORE = "X = 1\n"
            ok, lines = opc.self_check()
        finally:
            opc._SCENE_BEFORE = saved
        text = "\n".join(lines)
        self.assertFalse(ok, text)
        self.assertIn("известный член класса", text)
        self.assertNotIn("починка ADR-1212 мерку не двигает", text,
                         "слепой мерке приписана ДРУГАЯ болезнь — причина подменена "
                         "при верном вердикте")


class TestEachLinkIsLoadBearing(unittest.TestCase):
    """Рвём по одному звену: находка обязана ИСЧЕЗАТЬ, а не остаться."""

    def test_without_an_outcome_key_the_dict_is_a_scene_not_an_observation(self):
        """Звено 1: словарь БЕЗ исхода — сцена, и пары с порогом у неё нет.

        Снято этим звеном: у известного члена словарь сцены нёс
        `switch_interval_s` рядом с четырьмя пределами — ЧЕТЫРЕ ложные пары.
        """
        scene = MEMBER.replace('"outcome": "ok", ', "")
        subject, band = _found(scene)
        self.assertEqual((subject, band), ([], []),
                         "словарь без ключа исхода принят за строку наблюдения")

    def test_a_threshold_segment_is_not_a_substring(self):
        """Звено 2: `capital_usd` содержит `cap` ПОДСТРОКОЙ и порогом не является.

        На этой форме первая редакция оси дала ложную пару
        `turnover_usd × capital_usd` — ошибку в сторону НАХОДКИ.
        """
        self.assertFalse(opc.is_threshold("capital_usd"))
        self.assertTrue(opc.is_threshold("busy_limit_s"))
        self.assertTrue(opc.is_threshold("max_age_hours"))
        scene = '''
def trace():
    return {"outcome": "ok", "capital_usd": 1.0, "turnover_usd": sum(x)}

def report(row):
    return f"{row['capital_usd']} / {row['turnover_usd']}"
'''
        subject, band = _found(scene)
        self.assertEqual((subject, band), ([], []),
                         "подстрока `cap` внутри `capital_usd` зачтена за порог")

    def test_a_threshold_that_is_computed_is_not_a_declared_threshold(self):
        """Звено 3: счёт порогом не является — `timeout_n` это СЧЁТ таймаутов."""
        scene = '''
def trace(rows):
    return {"outcome": "ok", "timeout_n": sum(1 for r in rows), "wait_n": len(rows)}

def report(row):
    return f"таймаутов {row['timeout_n']} из {row['wait_n']}"
'''
        subject, band = _found(scene)
        self.assertEqual((subject, band), ([], []),
                         "вычисленный счёт принят за ОБЪЯВЛЕННЫЙ порог")

    def test_a_quantity_that_is_a_passthrough_is_not_a_measurement(self):
        """Звено 4: пронос объявленного входа величиной НАБЛЮДЕНИЯ не является."""
        scene = '''
LIMIT_S = 0.001
BUSY_S = 0.05

def trace(*, limit_s: float = LIMIT_S, busy_s: float = BUSY_S):
    return {"outcome": "ok", "limit_s": limit_s, "busy_s": busy_s}

def report(row):
    return f"предел {row['limit_s']} с · занят {row['busy_s']} с"
'''
        subject, band = _found(scene)
        self.assertEqual((subject, band), ([], []),
                         "пронос входа сцены принят за измеренную величину")

    def test_units_must_match(self):
        """Звено 5: несоизмеримые числа никто и не собирался сравнивать."""
        scene = '''
LIMIT_S = 0.001

def trace(*, limit_s: float = LIMIT_S):
    return {"outcome": "ok", "limit_s": limit_s, "size_bytes": len(blob)}

def report(row):
    return f"предел {row['limit_s']} с · размер {row['size_bytes']} Б"
'''
        subject, band = _found(scene)
        self.assertEqual((subject, band), ([], []),
                         "пара РАЗНЫХ единиц объявлена находкой")

    def test_the_pair_must_be_printed(self):
        """Звено 6: не напечатанная пара вреда читателю не наносит.

        Предмет класса — «число ПЕЧАТАЕТСЯ и в вердикт не входит». Поле, которое
        никому не показано, есть другой класс (мёртвое поле), и мерить его этой
        дверью значило бы подменить предмет.
        """
        scene = MEMBER.replace(
            '''def report(row):
    return f"предел {row['limit_s']} с · стена {row['wall_s']} с"''',
            "def report(row):\n    return str(row)")
        subject, band = _found(scene)
        self.assertEqual((subject, band), ([], []),
                         "пара без печати объявлена находкой")

    def test_a_container_is_not_a_binding(self):
        """Звено 7: контейнер привязкой НЕ является.

        Авария 2026-08-04 (`.claude/rules/deployment.md`) имеет ровно эту форму:
        `doc = {"wall_s": …}` рядом с `doc["outcome"] == "ok"`. Считать «RHS
        содержит ключ» происхождением значило бы зачесть ЛЮБОЕ сравнение по
        такому словарю за суждение о паре — и класс замолчал бы целиком.
        """
        scene = MEMBER + '''
def judge(rows):
    doc = {"wall_s": rows[0]["wall_s"], "limit_s": rows[0]["limit_s"]}
    out = doc
    return out["outcome"] == "ok"
'''
        subject, _ = _found(scene)
        self.assertEqual(subject, [("wall_s", "limit_s")],
                         "сравнение по СЛОВАРЮ зачтено за суждение о паре — "
                         "контейнер принят за привязку")

    def test_a_container_inside_a_call_is_not_a_binding_either(self):
        """Звено 7-бис: контейнер НЕ становится привязкой и внутри зова.

        Отдельная сцена, потому что охранник здесь ДРУГОЙ: внешний RHS —
        `merge({...})`, то есть `ast.Call`, и проверка «RHS есть контейнерный
        литерал» его НЕ отсекает. Отсекает обход, не заходящий в контейнеры, и
        без него `pack` получил бы и величину, и порог, после чего
        `pack["outcome"] == "ok"` зачлось бы суждением о паре.
        """
        scene = MEMBER + '''
def judge(row):
    pack = merge({"wall_s": row["wall_s"], "limit_s": row["limit_s"]})
    return pack["outcome"] == "ok"
'''
        subject, _ = _found(scene)
        self.assertEqual(subject, [("wall_s", "limit_s")],
                         "контейнер ВНУТРИ зова принят за привязку — сравнение по "
                         "словарю зачлось суждением о паре")

    def test_the_row_value_binding_closes_a_differently_spelled_comparison(self):
        """Звено 8: ключ СВЯЗАН с именами своего выражения-значения (один хоп).

        Без этого хопа форма `{"age_hours": round(age_h, 3)}` рядом со
        сравнением `age_h <= max_age_h` читалась бы НЕсравнённой — ложная
        находка, то есть зов к правке ВЕРНОГО кода
        (`spa_core/paper_trading/cycle_reporting.py`).
        """
        scene = '''
MAX_AGE_H = 36.0

def freshness(path, *, max_age_h: float = MAX_AGE_H):
    age_h = elapsed(path)
    return {"status": "fresh" if age_h <= max_age_h else "stale",
            "age_hours": round(age_h, 3), "max_age_hours": max_age_h}

def report(row):
    return f"возраст {row['age_hours']} ч при пределе {row['max_age_hours']} ч"
'''
        subject, band = _found(scene)
        self.assertEqual((subject, band), ([], []),
                         "сравнение по-другому НАЗВАННЫХ имён не зачлось — "
                         "связка ключа со своим выражением не работает")


class TestTheUnitVocabularyIsReadLongestFirst(unittest.TestCase):
    """Две сцены на `unit_of`, и каждая закрывает свою выжившую мутацию.

    Первый прогон мутаций #1374 оставил их обе живыми: ни одна проверка не
    спрашивала `unit_of` НАПРЯМУЮ, а через `analyse` разница не проявлялась.
    Это были дыры СЦЕН, а не избыточный код — выжившую мутацию записывают и
    закрывают сценой, а не замазывают.
    """

    def test_a_key_that_is_only_a_unit_has_no_unit(self):
        """Охранник длины: `_s` — не «величина в секундах», а пустое имя.

        Без охранника имя `_s` получает единицу `_s` и пустое ОСТАВШЕЕСЯ имя:
        ключ, который есть только единица, стал бы полноправным участником пары.
        """
        self.assertIsNone(opc.unit_of("_s"))
        self.assertIsNone(opc.unit_of("_hours"))
        self.assertEqual(opc.unit_of("wall_s"), "_s")

    def test_the_longest_matching_unit_wins(self):
        """Порядок обхода: самая ДЛИННАЯ единица сначала.

        Словарь единиц — модульная константа, поэтому сцена его ИНЪЕКТИРУЕТ: на
        сегодняшнем словаре ни одна единица не является суффиксом другой (замер
        ниже), и без инъекции порядок был бы инертен, то есть мутация
        эквивалентна. Инъекция делает утверждение проверяемым ВПЕРЁД: добавят
        перекрывающуюся единицу — порядок станет несущим, и сцена это увидит.
        """
        saved = opc.UNITS
        try:
            opc.UNITS = ("_x", "_a_x")
            self.assertEqual(opc.unit_of("cost_a_x"), "_a_x",
                             "короткая единица выиграла у длинной — порядок обхода "
                             "перевёрнут, и основа имени обрезана не там")
        finally:
            opc.UNITS = saved

    def test_todays_vocabulary_has_no_overlapping_units_and_that_is_measured(self):
        """Замер, на котором стои́т эквивалентность порядка на СЕГОДНЯШНЕМ словаре.

        Утверждение «порядок сегодня инертен» ИЗМЕРЕНО, а не заявлено: пар, где
        одна единица есть суффикс другой, РОВНО НОЛЬ. Станет не ноль — сцена
        выше начнёт ловить настоящую разницу, а не инъектированную.
        """
        overlapping = [(a, b) for a in opc.UNITS for b in opc.UNITS
                       if a != b and a.endswith(b)]
        self.assertEqual(overlapping, [], (
            "единицы перекрылись — порядок обхода стал НЕСУЩИМ на живом словаре, "
            "и утверждение об эквивалентности порядка больше не верно"))


class TestTheTwoBoundsAreDistinguished(unittest.TestCase):

    def test_printing_in_different_statements_lands_in_the_band_not_the_subject(self):
        """Печать в РАЗНЫХ выражениях — ВЕРХНЯЯ граница, а не предмет.

        Пара, названная самим ADR-1212 (`wall_s` × `limit_s` у известного
        члена), лежит именно здесь: её печать стои́т в другой ветке `if/else`.
        Объявить такую форму НЕ-находкой значило бы потерять названного члена.
        """
        scene = '''
LIMIT_S = 0.001

def trace(*, limit_s: float = LIMIT_S):
    t0 = clock()
    return {"outcome": "ok", "limit_s": limit_s, "wall_s": round(clock() - t0, 6)}

def report(row, shim):
    if shim:
        line = f"предел {row['limit_s']} с"
    else:
        line = f"стена {row['wall_s']} с"
    return line
'''
        subject, band = _found(scene)
        self.assertEqual(subject, [], f"пара с РАЗДЕЛЁННОЙ печатью попала в предмет: {subject}")
        self.assertEqual(band, [("wall_s", "limit_s")],
                         "пара с раздельной печатью потеряна вовсе — вилка не открылась")

    def test_the_report_prints_both_bounds_and_never_a_single_number(self):
        """Вилка ПЕЧАТАЕТСЯ: одно число выдало бы неизвестное за ноль."""
        doc = {"roots": ["scripts"], "repo": "/t", "surface": ["a.py", "b.py"],
               "subject": [{"path": "a.py", "quantity": "wall_s",
                            "threshold": "limit_s", "printed_together_at": 7}],
               "band": [{"path": "b.py", "quantity": "age_hours",
                         "threshold": "max_age_hours", "quantity_printed_at": 3,
                         "threshold_printed_at": 9}],
               "unmeasured": []}
        text = "\n".join(opc.report_lines(doc))
        self.assertIn("ВИЛКА 1…2", text)
        self.assertIn("scripts", text, "охват не напечатан — «предмет N» был бы "
                                       "ответом об охвате, а не о мире")
        self.assertIn("НЕ ДОКЛАДЫВАЕТ", text)


class TestTheThirdOutcomeIsItsOwnValue(unittest.TestCase):

    def test_an_unparsable_file_is_unmeasured_and_not_a_clean_pass(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "scripts").mkdir()
            (repo / "scripts" / "broken.py").write_text("def f(:\n", encoding="utf-8")
            doc = opc.surface(repo, ("scripts",))
        natures = [i["nature"] for i in doc["unmeasured"]]
        self.assertIn("not_parsed", natures, doc["unmeasured"])
        self.assertIn("broken.py", "\n".join(i["path"] for i in doc["unmeasured"]))

    def test_a_file_that_cannot_be_read_is_unmeasured_with_its_own_nature(self):
        """`not_read` — СВОЙ род, а не разновидность `not_parsed`.

        Сцена — каталог с именем `*.py`: обход его находит, а чтение падает
        `IsADirectoryError` (потомок `OSError`). Права на файл сценой не
        годятся: под привилегированным пользователем `chmod 000` не мешает
        читать, и тест отвечал бы о том, кто его запустил.
        """
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "scripts").mkdir()
            (repo / "scripts" / "not_a_file.py").mkdir()
            doc = opc.surface(repo, ("scripts",))
        natures = [i["nature"] for i in doc["unmeasured"]]
        self.assertIn("not_read", natures, doc["unmeasured"])
        self.assertNotIn("not_parsed", natures,
                         "нечитаемое выдано за неразобранное — два РАЗНЫХ третьих "
                         "исхода слились в один, и причина перестала быть верной")

    def test_a_missing_surface_root_is_unmeasured_with_a_named_reason(self):
        with TemporaryDirectory() as tmp:
            doc = opc.surface(Path(tmp), ("scripts",))
        natures = [i["nature"] for i in doc["unmeasured"]]
        self.assertIn("no_surface_root", natures, doc["unmeasured"])
        self.assertTrue(all(i["reason"] for i in doc["unmeasured"]),
                        "причина третьего исхода не названа")

    def test_one_missing_root_beside_a_present_one_is_named_by_itself(self):
        """РАЗЛИЧАЮЩАЯ сцена: пропавший корень НАЗЫВАЕТСЯ поимённо.

        Сцена «ни одного корня нет» этого звена не проверяет: там срабатывает
        общий отказ «поверхность не обойдена», и ответ выглядит тем же. Чтобы
        звено стало несущим, один корень обязан БЫТЬ, а другой — пропасть; тогда
        молчание про второй видно, и «измерено по одному корню» перестаёт
        выдаваться за «измерено по обоим».
        """
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "scripts").mkdir()
            (repo / "scripts" / "quiet.py").write_text("X = 1\n", encoding="utf-8")
            doc = opc.surface(repo, ("scripts", "no_such_dir"))
        named = {i["path"] for i in doc["unmeasured"]}
        self.assertIn("no_such_dir", named, (
            "пропавший корень охвата молча пропущен: охват сузился, а читатель "
            f"об этом не узнал — {doc['unmeasured']}"))

    def test_every_nature_is_declared_by_the_producer(self):
        """Род живёт У ПРОИЗВОДИТЕЛЯ: род, сверенный сам с собой, — тавтология."""
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "scripts").mkdir()
            (repo / "scripts" / "broken.py").write_text("def f(:\n", encoding="utf-8")
            doc = opc.surface(repo, ("scripts", "no_such_dir"))
        for item in doc["unmeasured"]:
            self.assertIn(item["nature"], opc.UNMEASURED_NATURES, item)

    def test_unmeasured_alone_still_refuses_with_code_two(self):
        """Чистая поверхность + непрочитанный файл ≠ «чисто»."""
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "scripts").mkdir()
            (repo / "scripts" / "broken.py").write_text("def f(:\n", encoding="utf-8")
            code, _, doc = opc.verdict(repo, ("scripts",))
        self.assertEqual(code, opc.EXIT_UNMEASURED)
        self.assertEqual(doc["subject"], [])

    def test_an_empty_but_readable_surface_is_a_measured_zero(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "scripts").mkdir()
            (repo / "scripts" / "quiet.py").write_text("X = 1\n", encoding="utf-8")
            code, lines, doc = opc.verdict(repo, ("scripts",))
        self.assertEqual(code, opc.EXIT_NONE)
        self.assertEqual(doc["verdict"], opc._V_NONE)
        self.assertIn("ИЗМЕРЕННЫЙ ноль", "\n".join(lines))


class TestTheDoorIsSingle(unittest.TestCase):

    def test_the_cli_and_the_office_step_read_the_same_door(self):
        """Своего `surface` у читателя нет: второй путь расходился бы МОЛЧА."""
        source = Path(opc.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        callers = {n.func.id for n in ast.walk(tree)
                   if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                   and n.func.id == "surface"}
        self.assertEqual(callers, {"surface"})
        inside_verdict = [n for n in ast.walk(tree)
                          if isinstance(n, ast.FunctionDef) and n.name == "verdict"]
        self.assertEqual(len(inside_verdict), 1)
        self.assertTrue(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                            and n.func.id == "surface"
                            for n in ast.walk(inside_verdict[0])),
                        "дверь вердикта не зовёт перепись — читатели разойдутся")

    def test_main_returns_the_verdict_code_and_never_swallows_it(self):
        code = opc.main(["--repo-root", str(Path(opc.__file__).resolve().parents[1]),
                         "--json"])
        self.assertIn(code, (opc.EXIT_NONE, opc.EXIT_FOUND, opc.EXIT_UNMEASURED))

    def test_a_named_tree_that_cannot_be_read_is_code_two_not_silence(self):
        self.assertEqual(opc.main(["--repo-root", "/no/such/tree/at/all"]),
                         opc.EXIT_UNMEASURED)


# ── ось 2 (ADR-1216): доезжает ли РЕЗУЛЬТАТ сравнения до ВЕРДИКТА ──────────

def _reach(consumer: str):
    """Сцена с объявленным ПОТРЕБИТЕЛЕМ результата сравнения.

    Все сцены этой группы отличаются друг от друга РОВНО ОДНИМ входом —
    потребителем, — потому что строятся подстановкой в ОДИН шаблон. «Различаются
    одним входом» здесь свойство построения, а не обещание в докстринге.
    """
    source = (
        "LIMIT_S = 0.002\n"
        "\n"
        "def trace(*, limit_s: float = LIMIT_S):\n"
        "    t0 = clock()\n"
        "    row = {'outcome': 'ok', 'limit_s': limit_s,\n"
        "           'wall_s': round(clock() - t0, 6)}\n"
        f"    {consumer}\n"
        "    return row\n")
    doc = opc.analyse(ast.parse(source))
    return ([(i["quantity"], i["threshold"]) for i in doc["unreached"]],
            [(i["quantity"], i["threshold"]) for i in doc["unreached_band"]],
            [(i["quantity"], i["threshold"]) for i in doc["lenient_only"]],
            doc["reach_unmeasured"])


class TestTheVerdictReachabilityAxis(unittest.TestCase):
    """Пара СВЕДЕНА сравнением — и это ещё не значит, что вердикт о нём знает."""

    def test_a_discarded_comparison_is_the_lower_border(self):
        low, high, _, unknown = _reach("row['wall_s'] <= row['limit_s']")
        self.assertEqual(low, [("wall_s", "limit_s")])
        self.assertEqual(high, [])
        self.assertEqual(unknown, [])

    def test_a_comparison_bound_to_a_name_nobody_reads_is_the_lower_border(self):
        """Имя, которое никто не читает, — тот же отброшенный результат."""
        low, high, _, _ = _reach("ok_unused = row['wall_s'] <= row['limit_s']")
        self.assertEqual(low, [("wall_s", "limit_s")])
        self.assertEqual(high, [])

    def test_a_comparison_that_only_gates_a_print_is_the_upper_border(self):
        low, high, _, _ = _reach(
            "if row['wall_s'] <= row['limit_s']:\n"
            "        show(f\"уложился в {row['limit_s']} с\")")
        self.assertEqual(low, [])
        self.assertEqual(high, [("wall_s", "limit_s")])

    def test_a_comparison_printed_in_an_f_string_is_the_upper_border(self):
        low, high, _, _ = _reach(
            "show(f\"уложился: {row['wall_s'] <= row['limit_s']}\")")
        self.assertEqual(low, [])
        self.assertEqual(high, [("wall_s", "limit_s")])

    def test_a_comparison_in_the_outcome_value_is_no_finding(self):
        low, high, lenient, _ = _reach(
            "row['outcome'] = row['wall_s'] <= row['limit_s']")
        self.assertEqual((low, high, lenient), ([], [], []))

    def test_a_comparison_gating_a_return_is_no_finding(self):
        """ПОЧИНЕННАЯ форма ADR-1212: ветка несёт вердикт."""
        low, high, lenient, _ = _reach(
            "if row['wall_s'] <= row['limit_s']:\n"
            "        return 'honoured'")
        self.assertEqual((low, high, lenient), ([], [], []))

    def test_a_comparison_in_a_ternary_is_judged_by_its_consumer(self):
        """Тернарник — ЗНАЧЕНИЕ: решает тот, кто его потребляет, а не он сам."""
        clean = _reach(
            "row['outcome'] = 'ok' if row['wall_s'] <= row['limit_s'] else 'blown'")
        self.assertEqual((clean[0], clean[1]), ([], []))
        dirty = _reach(
            "label_unused = 'ok' if row['wall_s'] <= row['limit_s'] else 'blown'")
        self.assertEqual(dirty[0], [("wall_s", "limit_s")])

    def test_a_comparison_returned_outright_is_no_finding(self):
        """`return величина <= порог` — функция ОТДАЁТ суждение наверх."""
        low, high, lenient, _ = _reach("return row['wall_s'] <= row['limit_s']")
        self.assertEqual((low, high, lenient), ([], [], []))

    def test_a_comparison_inside_an_assert_is_no_finding(self):
        """`assert` — вердикт fail-CLOSED, а не отброшенный результат."""
        low, high, lenient, _ = _reach("assert row['wall_s'] <= row['limit_s']")
        self.assertEqual((low, high, lenient), ([], [], []))

    def test_a_comparison_handed_to_a_call_is_the_upper_border_not_the_subject(self):
        """Зов МОГ бы оказаться вердиктом: ошибка идёт в сторону «ЧИСТО»."""
        low, high, _, _ = _reach("judge(row['wall_s'] <= row['limit_s'])")
        self.assertEqual(low, [])
        self.assertEqual(high, [("wall_s", "limit_s")])

    def test_a_verdict_reached_through_a_chain_longer_than_one_hop_is_no_finding(self):
        """Срез НАЗАД идёт до НЕПОДВИЖНОЙ ТОЧКИ, а не один проход.

        Сцена различающая: присваивания стоя́т в ОБРАТНОМ порядке, поэтому за один
        проход набор имён вердикта доходит лишь до середины цепи, и сравнение
        объявляется находкой. Мутация «один проход вместо неподвижной точки»
        ВЫЖИЛА на первом прогоне — эквивалентной она НЕ является: равенство
        держалось на том, что у моих сцен цепь была короткой, а не на построении.
        """
        source = ("LIMIT_S = 0.002\n"
                  "\n"
                  "def trace(*, limit_s: float = LIMIT_S):\n"
                  "    t0 = clock()\n"
                  "    row = {'outcome': label_a, 'limit_s': limit_s,\n"
                  "           'wall_s': round(clock() - t0, 6)}\n"
                  "    inner_c = row['wall_s'] <= row['limit_s']\n"
                  "    mid_b = inner_c\n"
                  "    label_a = mid_b\n"
                  "    return row\n")
        doc = opc.analyse(ast.parse(source))
        self.assertEqual((doc["unreached"], doc["unreached_band"],
                          doc["lenient_only"], doc["reach_unmeasured"]),
                         ([], [], [], []))

    def test_the_first_axis_stays_silent_whenever_a_comparison_exists(self):
        """Оси не перепутаны: «сравнения нет ВОВСЕ» — вопрос ДРУГОЙ."""
        for consumer in ("row['wall_s'] <= row['limit_s']",
                         "row['outcome'] = row['wall_s'] <= row['limit_s']"):
            source = ("LIMIT_S = 0.002\n"
                      "\n"
                      "def trace(*, limit_s: float = LIMIT_S):\n"
                      "    t0 = clock()\n"
                      "    row = {'outcome': 'ok', 'limit_s': limit_s,\n"
                      "           'wall_s': round(clock() - t0, 6)}\n"
                      f"    {consumer}\n"
                      "    return row\n")
            doc = opc.analyse(ast.parse(source))
            self.assertEqual((doc["subject"], doc["band"]), ([], []), consumer)


class TestTheGenerosityOfTheMeasureIsMeasured(unittest.TestCase):
    """Имена вердикта берутся по ВСЕМУ модулю, и щедрость этого ИЗМЕРЕНА."""

    _SOURCE = (
        "LIMIT_S = 0.002\n"
        "\n"
        "def other():\n"
        "    return {'outcome': verdict_bag, 'limit_s': LIMIT_S,\n"
        "            'wall_s': round(clock(), 6)}\n"
        "\n"
        "def trace(*, limit_s: float = LIMIT_S):\n"
        "    t0 = clock()\n"
        "    row = {'ok': 'yes', 'limit_s': limit_s,\n"
        "           'wall_s': round(clock() - t0, 6)}\n"
        "    if row['wall_s'] <= row['limit_s']:\n"
        "        verdict_bag = 'honoured'\n"
        "    return verdict_bag\n")

    def test_a_pair_clean_only_by_a_foreign_function_name_is_named(self):
        doc = opc.analyse(ast.parse(self._SOURCE))
        named = [(i["quantity"], i["threshold"]) for i in doc["lenient_only"]]
        self.assertEqual(named, [("wall_s", "limit_s")])
        self.assertEqual((doc["unreached"], doc["unreached_band"]), ([], []))

    def test_the_generosity_number_is_printed(self):
        """Ноль, молча выданный за точное число, — тот же класс наизнанку."""
        doc = opc.surface(Path(opc.__file__).resolve().parents[1])
        text = "\n".join(opc.report_lines(doc))
        self.assertIn("ЩЕДРОСТЬ МЕРКИ ИЗМЕРЕНА", text)
        self.assertIn(str(len(doc["lenient_only"])), text)


class TestTheSecondAxisReachesTheVerdictCode(unittest.TestCase):

    def test_a_tree_whose_only_finding_is_the_second_axis_is_code_one(self):
        """Иначе ось меряется и молчит кодом возврата — отказ без читателя."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts" / "m.py").write_text(
                "LIMIT_S = 0.002\n"
                "\n"
                "def trace(*, limit_s: float = LIMIT_S):\n"
                "    t0 = clock()\n"
                "    row = {'outcome': 'ok', 'limit_s': limit_s,\n"
                "           'wall_s': round(clock() - t0, 6)}\n"
                "    row['wall_s'] <= row['limit_s']\n"
                "    return row\n", encoding="utf-8")
            code, lines, doc = opc.verdict(root, ("scripts",))
        self.assertEqual(code, opc.EXIT_FOUND)
        self.assertEqual(len(doc["unreached"]), 1)
        self.assertEqual((doc["subject"], doc["band"]), ([], []))
        self.assertTrue(any("ОСЬ 2" in ln for ln in lines))

    def test_the_third_outcome_of_the_axis_has_a_declared_nature(self):
        self.assertIn("reach_not_resolved", opc.UNMEASURED_NATURES)
        self.assertEqual(len(set(opc.REACHES)), 3)


if __name__ == "__main__":
    unittest.main()
