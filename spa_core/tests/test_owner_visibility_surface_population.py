"""Население оси поверхностей §49 `Owner visibility` спрашивается у КОДА (ADR-1191).

Предмет — замер цикла #1346 на живом прод-дереве. У переписи
(`spa_core.monitoring.owner_visibility_census`) есть третий исход, написанный
ровно для прод-дерева: `landing/` туда НЕ синхронизируется (ADR-152), поэтому
«в ЭТОМ дереве поверхностей владельца нет» и «поверхность есть и выдачу не
зовёт» — РАЗНЫЕ ответы, и склеивать их запрещено (инв. #17). Различие держалось
на том, что `docs/` вынесен из `CODE_SURFACE_DIRS`.

Склеил их ОДИН ДОКСТРИНГ. `spa_core/telegram/reports/daily.py` назвал
`/api/live/books/brief` прозой (#1299, ADR-1153), `spa_core/telegram` — каталог
КОДОВЫЙ, а принадлежность к населению решалась `endpoint in text`. Дифференциал
05.12 на сцене без `landing/src`:

* с докстрингом  → `measured=True`, `callers=[]` ⇒ проба §49 отвечает
  «поверхностей-читателей не найдено», адресат читается **NONE**, то есть ДОЛГ
  АГЕНТА;
* без него       → `measured=False`, и причина НАЗЫВАЕТ дерево и ADR-152.

Ошибка шла в ОПАСНУЮ сторону: сам критерий в дереве, несущем поверхность,
ВЫПОЛНЕН (12 предметов из 12 полем, потеряно 0). Это тот же класс, что
ADR-1188 — «вопрос, заданный ТЕКСТУ, не есть вопрос о МИРЕ».

Каждый тест ниже — положительный контроль: сцена воспроизводит настоящее
состояние, и снятие двери `endpoint_in_code` обязано его покраснить. Обратные
половины стоят рядом, потому что дверь, краснеющая только в одну сторону,
объявила бы находкой ЛЮБУЮ поверхность.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import tempfile
import unittest

from spa_core.monitoring import owner_visibility_census as ovc

# Якорь сцены. Часы — ВХОД (`now=`), и обе стороны сравнения закреплены: сами
# отметки записей выводятся ОТ ЯКОРЯ, а не набраны литералом, поэтому тест не
# умеет покраснеть от сдвига календаря.
# FROZEN-DATE-OK: injected-clock — якорь уезжает входом `now=` в
# `ovc.run_census`, а отметки записей считаются от него же в `_record`.
NOW = dt.datetime(2026, 9, 27, 12, 0, tzinfo=dt.timezone.utc)


def _record(book: str, *, hours_ago: float = 1.0) -> dict:
    """Запись журнала решений схемы `shadow-hist-v2`, все четыре предмета полем."""
    return {
        "schema": "shadow-hist-v2",
        "book_id": book,
        "decision_id": f"adr060-shadow-{book}",
        "cycle_date": "2026-09-27",
        "generated_at": (NOW - dt.timedelta(hours=hours_ago)).isoformat(),
        "policy_version": "v1.1",
        "mode": "paper",
        "verdict": "HOLD",
        "book_apy_pp": 4.11137,
        "target_apy_pp": 3.691339,
        "gain_pp": -0.420031,
        "required_gain_pp": 0.5,
        "capital_usd": 100000.0,
        "current_positions": {"aave_v3": 40000.0},
        "target_positions": {"aave_v3": 40000.0},
        "legs": [],
        "reasons": ["gain_below_band"],
        "gates": {"gain_above_band": False},
        "warnings_count": 0,
    }


#: Докстринг-упоминание в КОДОВОМ каталоге — дословная форма из
#: `spa_core/telegram/reports/daily.py` (#1299): путь стои́т внутри шапки
#: функции, а не аргументом зова.
DAILY_WITH_PROSE = '''"""Утренний отчёт владельцу."""


def _build_cio_section(ddir):
    """Секция «Portfolio CIO».

    Числа лежали в ленте решений и доходили до дашборда
    (`/api/live/books/brief`), то есть ровно форма ADR-808.
    """
    return ""
'''

#: Та же форма без пути — вторая половина дифференциала.
DAILY_WITHOUT_PROSE = DAILY_WITH_PROSE.replace("/api/live/books/brief",
                                               "<эндпоинт дашборда>")

#: Настоящая поверхность: путь встречается ДВАЖДЫ — шапка-комментарий и зов.
#: Форма снята с `landing/src/pages/admin/portfolio-summary.astro`.
ASTRO_REAL_CALLER = """---
// /api/live/books (poll ~20s) + /api/live/books/brief (phase C)
---
<script>
  try{ briefResp = await jget('/api/live/books/brief'); }catch(e){}
</script>
"""

#: Поверхность ЕСТЬ, и зова нет: путь стои́т в коде (строка-константа), но не
#: аргументом вызова. Этот исход третьим НЕ является и обязан остаться своим.
ASTRO_PRESENT_NOT_CALLING = """---
const BRIEF = '/api/live/books/brief';
---
<p>никто не зовёт</p>
"""

#: Зов, закомментированный БЛОКОМ. Ось ЗОВА читает СЫРОЙ текст (её предмет —
#: форма аргумента), поэтому читателем она этот файл НАЗОВЁТ; чистка прозы его
#: вхождение уберёт. Два ответа об одном файле обязаны быть согласованы, иначе
#: ось говорит «поверхностей в дереве нет» о дереве, которое сама же назвала
#: зовущим.
ASTRO_CALL_INSIDE_A_BLOCK_COMMENT = """---
/* старая версия опроса:
   const r = await jget('/api/live/books/brief');
*/
---
<p>нет зова</p>
"""


def _scene(root: pathlib.Path, files: dict) -> None:
    """Выложить сцену путями относительно корня (каталоги создаются сами)."""
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class TheAxisPopulationAsksCodeNotProse(unittest.TestCase):
    """Дверь `endpoint_in_code` — у каждого исхода свой контроль."""

    def test_a_docstring_mention_is_not_population(self):
        """ПРОЗА населением не делает — иначе авария #1346 вернётся."""
        in_code, why = ovc.endpoint_in_code(
            "spa_core/telegram/reports/daily.py", DAILY_WITH_PROSE,
            ovc.BRIEF_ENDPOINT)
        self.assertIs(in_code, False,
                      "путь в ДОКСТРИНГЕ объявлен кодом — третий исход закрыт")
        self.assertEqual(why, "")

    def test_a_call_argument_in_the_same_python_file_is_population(self):
        """Обратная половина: литерал-АРГУМЕНТ — код, и типом токена он от
        докстринга не отличается. Без этой половины дверь объявляла бы прозой
        ЛЮБОЙ питоновский файл."""
        both = DAILY_WITH_PROSE + (
            "\n\ndef fetch(client):\n"
            "    return client.get('/api/live/books/brief')\n")
        in_code, why = ovc.endpoint_in_code(
            "spa_core/telegram/reports/daily.py", both, ovc.BRIEF_ENDPOINT)
        self.assertIs(in_code, True, "литерал-аргумент обязан быть кодом")
        self.assertEqual(why, "")

    def test_a_python_comment_is_not_population(self):
        """`#`-комментарий — та же проза, и мерится она `tokenize`, а не
        поиском решётки: `'# не комментарий'` внутри строки им не является."""
        src = "ENDPOINT = '# /api/live/books/brief не комментарий'\n"
        commented = "# см. /api/live/books/brief\nX = 1\n"
        self.assertIs(ovc.endpoint_in_code("scripts/a.py", commented,
                                           ovc.BRIEF_ENDPOINT)[0], False)
        self.assertIs(ovc.endpoint_in_code("scripts/b.py", src,
                                           ovc.BRIEF_ENDPOINT)[0], True)

    def test_markdown_in_a_code_directory_is_never_population(self):
        """Документ зова не несёт — по той же причине, по которой `docs/`
        вынесен из `CODE_SURFACE_DIRS`. Суффикс здесь и есть вопрос."""
        in_code, why = ovc.endpoint_in_code(
            "scripts/README.md", f"зовите {ovc.BRIEF_ENDPOINT}\n",
            ovc.BRIEF_ENDPOINT)
        self.assertIs(in_code, False)
        self.assertIn("проза по построению", why)

    def test_a_markup_or_script_comment_is_not_population(self):
        """Три формы комментария страницы — все три разговор."""
        for text in (f"<!-- выдача на {ovc.BRIEF_ENDPOINT} -->\n<p>нет</p>\n",
                     f"/* брифинг: {ovc.BRIEF_ENDPOINT} */\nconst X = 1;\n",
                     f"// брифинг: {ovc.BRIEF_ENDPOINT}\nconst X = 1;\n"):
            with self.subTest(text=text.splitlines()[0]):
                self.assertIs(
                    ovc.endpoint_in_code("landing/src/p.astro", text,
                                         ovc.BRIEF_ENDPOINT)[0], False)

    def test_a_string_literal_on_a_page_is_population(self):
        """Обратная половина для страницы: литерал в коде — население."""
        self.assertIs(
            ovc.endpoint_in_code("landing/src/p.astro",
                                 ASTRO_PRESENT_NOT_CALLING,
                                 ovc.BRIEF_ENDPOINT)[0], True)

    def test_an_unparsable_python_file_is_the_third_outcome(self):
        """НЕ РАЗОБРАНО — свой исход с НАЗВАННОЙ причиной, а не «проза».

        Подставить «проза» значило бы потерять настоящую поверхность, «код» —
        восстановить аварию; оба ответа были бы выдумкой (инв. #17).
        """
        broken = f"def f(:\n    return '{ovc.BRIEF_ENDPOINT}'\n"
        in_code, why = ovc.endpoint_in_code("scripts/broken.py", broken,
                                            ovc.BRIEF_ENDPOINT)
        self.assertIsNone(in_code, "нечитаемый файл обязан быть третьим исходом")
        self.assertTrue(why.strip(), "третий исход без причины — то же молчание")
        self.assertIn("разбор", why)

    def test_absent_path_is_not_the_third_outcome(self):
        """Пути в файле нет — это измеренное НЕТ, а не «не разобрано»."""
        in_code, why = ovc.endpoint_in_code("scripts/x.py", "X = 1\n",
                                            ovc.BRIEF_ENDPOINT)
        self.assertIs(in_code, False)
        self.assertIn("нет", why)

    def test_the_door_does_not_ask_the_tree(self):
        """Дверь судит ПЕРЕДАННЫЕ байты и суффикс — дерева она не спрашивает.

        Первая редакция ADR-1191 ввозила чистку комментариев из `scripts/`, и
        ответ зависел от дерева, которого вопрос не касается: прогон 61 сторожа
        дал **17 падений** на законных минимальных контурах без `scripts/`.
        Ядровая мера, слепнущая от отсутствия чужого скрипта, — отказ хуже
        дубля, и это ИЗМЕРЕННЫЙ выбор.
        """
        import ast
        import inspect
        params = list(inspect.signature(ovc.endpoint_in_code).parameters)
        self.assertEqual(params, ["rel", "text", "endpoint"],
                         "у двери появился вход, которого её вопрос не требует")
        # Спрашивать ТЕКСТ модуля здесь нельзя: первая редакция этого теста
        # искала имя скрипта ПОДСТРОКОЙ и покраснела на абзаце, который сам
        # объясняет, почему ввоза нет — ровно тот класс, против которого
        # написан весь файл. Поэтому вопрос задаётся МЕХАНИЗМУ: есть ли в
        # модуле зов загрузчика файла по пути.
        tree = ast.parse(pathlib.Path(ovc.__file__).read_text(encoding="utf-8"))
        loaders = [n for n in ast.walk(tree)
                   if isinstance(n, ast.Call)
                   and isinstance(n.func, ast.Attribute)
                   and n.func.attr in ("spec_from_file_location", "exec_module")]
        self.assertEqual(loaders, [],
                         "ось снова ввозит дверь файлом — 17 сторожей упадут "
                         "на законных контурах без каталога `scripts/`")


class TheThirdOutcomeOfTheAxisSurvives(unittest.TestCase):
    """Сам замер оси: три исхода обязаны остаться различимы."""

    def _surfaces(self, files: dict) -> dict:
        with tempfile.TemporaryDirectory(prefix="ovc_axis_") as d:
            root = pathlib.Path(d)
            _scene(root, files)
            return ovc.measure_surfaces(root)

    def test_a_prod_shaped_tree_names_the_tree_not_a_missing_reader(self):
        """НАСТОЯЩАЯ авария #1346 в её настоящем месте.

        Сцена — прод-дерево: `landing/src` нет вовсе, а докстринг-упоминание
        есть. Ось обязана ответить «населения нет» и НАЗВАТЬ дерево; скажет
        «читателей не найдено» — вернулась авария.
        """
        s = self._surfaces({
            "spa_core/telegram/reports/daily.py": DAILY_WITH_PROSE,
            "docs/STATE.md": f"см. {ovc.BRIEF_ENDPOINT}\n",
        })
        self.assertIs(s["measured"], False,
                      "докстринг закрыл третий исход — предмет ADR-1191")
        self.assertEqual(s["code_population"], [])
        self.assertIn("В КОДЕ", s["reason"])
        self.assertIn("ADR-152", s["reason"],
                      "причина обязана назвать, из какого дерева мерить")
        self.assertIn("spa_core/telegram/reports/daily.py", s["mentions_only"],
                      "упоминание обязано быть НАЗВАНО, а не проглочено")
        # Мутация M19 (#1346) ВЫЖИЛА здесь и показала дыру СЦЕНЫ, а не кода:
        # `mentions_only` читает только ветка ИЗМЕРЕННОЙ оси, а в этой ветке
        # отчёт печатает ОДНУ строку — причину. Значит причина и есть
        # единственный носитель: молчи она об упоминаниях — читатель не узнал бы
        # о той самой прозе, которая меру и слепила.
        self.assertEqual(len(s["mentions_only"]), 2,
                         "предпосылка сцены: ровно два прозаических упоминания")
        self.assertIn(f"прозаических упоминаний: {len(s['mentions_only'])}",
                      s["reason"],
                      "причина обязана СЧИТАТЬ упоминания: в ветке НЕ ИЗМЕРЕНО "
                      "отчёт печатает только её")
        self.assertIn("spa_core/telegram/reports/daily.py", s["reason"],
                      "причина обязана НАЗВАТЬ упоминание поимённо")

    def test_the_same_tree_without_the_docstring_answers_the_same_way(self):
        """Дифференциальная половина: вердикт НЕ ЗАВИСИТ от того, написал ли
        сосед путь прозой. До ADR-1191 зависел — в этом вся находка."""
        with_prose = self._surfaces({
            "spa_core/telegram/reports/daily.py": DAILY_WITH_PROSE})
        without = self._surfaces({
            "spa_core/telegram/reports/daily.py": DAILY_WITHOUT_PROSE})
        self.assertIs(with_prose["measured"], False)
        self.assertIs(without["measured"], False)
        self.assertEqual(with_prose["code_population"],
                         without["code_population"],
                         "население оси обязано быть одинаковым: разговор о "
                         "пути поверхностью дерево не делает")

    def test_a_real_caller_is_still_found(self):
        """Обратная половина — иначе дверь объявляла бы прозой всё.

        У настоящей поверхности путь встречается ДВАЖДЫ, и один из двух —
        шапка-комментарий. Признать читателем комментарий значило бы объявить
        доставку налаженной по факту того, что о ней написали.
        """
        s = self._surfaces({
            "landing/src/pages/admin/portfolio-summary.astro": ASTRO_REAL_CALLER,
            "spa_core/telegram/reports/daily.py": DAILY_WITH_PROSE,
        })
        self.assertIs(s["measured"], True)
        self.assertEqual(
            s["callers"], ["landing/src/pages/admin/portfolio-summary.astro"])
        self.assertEqual(
            s["code_population"],
            ["landing/src/pages/admin/portfolio-summary.astro"],
            "в населении обязана остаться поверхность и только она")

    def test_a_caller_is_population_so_the_two_axes_cannot_contradict(self):
        """Файл, который ось ЗОВА назвала читателем, — население ВСЕГДА.

        Ось зова читает СЫРОЙ текст (её предмет — форма аргумента), чистка
        прозы читает текст без комментариев. Разойдись они — ось объявила бы
        «в ЭТОМ дереве поверхностей нет» о дереве, которое сама же назвала
        зовущим, то есть противоречила бы себе в одном отчёте.

        Что этот тест НЕ утверждает: что закомментированный зов — настоящий
        читатель. Ось зова считает его таковым, и это ЕЁ вопрос, не тронутый
        ADR-1191 ни байтом.
        """
        rel = "landing/src/pages/admin/portfolio-summary.astro"
        # предпосылка сцены: два вопроса об ОДНОМ файле отвечают по-разному
        self.assertIs(
            ovc.endpoint_in_code(rel, ASTRO_CALL_INSIDE_A_BLOCK_COMMENT,
                                 ovc.BRIEF_ENDPOINT)[0], False,
            "сцена бессмысленна: чистка этот зов не убирает")
        s = self._surfaces({rel: ASTRO_CALL_INSIDE_A_BLOCK_COMMENT})
        self.assertEqual(s["callers"], [rel],
                         "предпосылка: ось зова обязана назвать файл читателем")
        self.assertIs(s["measured"], True)
        self.assertEqual(s["code_population"], [rel],
                         "зовущий файл выпал из населения — оси противоречат")

    def test_surface_present_but_not_calling_is_its_own_answer(self):
        """ТРЕТИЙ исход не смеет съесть ВТОРОЙ.

        Путь стои́т в коде страницы, зова нет. Это «поверхность есть и выдачу
        не зовёт» — настоящая находка о коде, и ответ «в дереве поверхностей
        нет» подменил бы её операторской ошибкой.
        """
        s = self._surfaces({
            "landing/src/pages/admin/portfolio-summary.astro":
                ASTRO_PRESENT_NOT_CALLING})
        self.assertIs(s["measured"], True,
                      "поверхность в дереве ЕСТЬ — ось измерима")
        self.assertEqual(s["callers"], [], "зова нет, и это находка о коде")
        self.assertEqual(
            s["code_population"],
            ["landing/src/pages/admin/portfolio-summary.astro"])

    def test_a_markup_comment_alone_is_not_population(self):
        """`<!-- … -->` — комментарий разметки, и он тоже разговор."""
        s = self._surfaces({
            "landing/src/pages/admin/portfolio-summary.astro":
                f"<!-- выдача живёт на {ovc.BRIEF_ENDPOINT} -->\n<p>нет зова</p>\n"})
        self.assertIs(s["measured"], False)
        self.assertEqual(s["code_population"], [])

    def test_an_unparsable_file_blocks_the_claim_that_the_tree_is_empty(self):
        """fail-CLOSED: пока вопрос о файле НЕ РАЗОБРАН, «поверхностей нет»
        отсюда не выводится — и причина обязана назвать именно это, а не
        ADR-152."""
        s = self._surfaces({
            "scripts/broken.py": f"def f(:\n    return '{ovc.BRIEF_ENDPOINT}'\n"})
        self.assertIs(s["measured"], False)
        self.assertIn("НЕ РАЗОБРАН", s["reason"])
        self.assertIn("scripts/broken.py", s["population_unmeasured"])
        self.assertNotIn("ADR-152", s["reason"],
                         "причину «мерить из другого дерева» здесь выдать "
                         "нельзя: дерево могло поверхность нести")

    def test_the_third_outcome_reaches_the_verdict(self):
        """Число отсутствия, которое публикуется и не читается никем, до
        вердикта не доезжает — свой же класс, названный шагом 0-офис на ЭТОМ
        файле. Поэтому отчёт обязан его печатать.

        ОХВАТ утверждения назван: печатает `format_report`, и печатает он его
        на ИЗМЕРЕННОМ отчёте. У отчёта, НЕ измеренного целиком, функция выходит
        раньше по построению — там причину несёт `summary_line`, и это другая
        строка, а не эта.
        """
        with tempfile.TemporaryDirectory(prefix="ovc_verdict_") as d:
            root = pathlib.Path(d)
            _scene(root, {
                # поверхность ЕСТЬ и зовёт — значит отчёт измерим целиком
                "landing/src/pages/admin/surface.astro": ASTRO_REAL_CALLER,
                # ...и рядом файл, о котором вопрос НЕ РАЗОБРАН
                "scripts/broken.py":
                    f"def f(:\n    return '{ovc.BRIEF_ENDPOINT}'\n",
            })
            data = root / "data"
            data.mkdir(parents=True, exist_ok=True)
            for book in ovc.BOOKS:
                name = ("allocation_rationale_history.jsonl"
                        if book == "conservative"
                        else f"allocation_rationale_history_{book}.jsonl")
                (data / name).write_text(
                    json.dumps(_record(book), ensure_ascii=False) + "\n",
                    encoding="utf-8")
            report = ovc.run_census(data, now=NOW, repo_root=root)
            lines = ovc.format_report(report)
        self.assertTrue(report.get("measured"),
                        "сцена обязана быть ИЗМЕРЕННОЙ: иначе тест мерил бы "
                        "ранний выход отчёта, а не печать третьего исхода")
        self.assertIn("scripts/broken.py",
                      (report.get("surfaces") or {}).get("population_unmeasured") or {},
                      "предпосылка сцены не обеспечена: третьего исхода нет")
        text = "\n".join(lines)
        self.assertIn("НЕ РАЗОБРАНО", text)
        self.assertIn("scripts/broken.py", text)
        self.assertIn("НЕ ноль", text,
                      "третий исход обязан быть назван третьим, а не нулём")


def _measured_report(surfaces: dict) -> dict:
    """МИНИМАЛЬНЫЙ ИЗМЕРЕННЫЙ отчёт — предмет здесь ПЕЧАТЬ, а не перепись.

    Сцена ручная намеренно: ветки «поле есть и ПУСТО» и «поля НЕТ ВОВСЕ» живут
    у форматирования, и добывать их настоящей переписью значило бы мерить не
    то — у настоящей переписи `population_unmeasured` отсутствовать не может
    (producer кладёт его во все три измеренных выхода), а ранние отказы до
    этой строки не доходят вовсе.
    """
    return {"measured": True, "status": "OK", "subjects_total": 1,
            "delivered_as_field": 1, "prose_only": 0, "absent": 0,
            "subjects_unmeasured": 0, "recorded_but_not_delivered": 0,
            "books": {}, "surfaces": surfaces}


class TestPopulationDoorHasThreeNamedOutcomes(unittest.TestCase):
    """Инв. #17 у ПЕЧАТИ населения: исходов ТРИ, и каждый НАЗВАН своим словом.

    До цикла #1364 строка читала поле формой `surfaces.get(...) or {}`, и два
    исхода из трёх печатали НИЧЕГО: «разобрано всё» (поле есть, пусто) было
    неотличимо от «поля нет вовсе» (ранний отказ производителя — строки
    541…546 и 603 его не несут). Это член класса `or_falsy` храповика
    `test_absent_observation_ratchet` (координата
    `owner_visibility_census.py:921`, замер #1364 на чистом `origin/main`
    2b1828688).

    Проверки спрашивают СЛОВА исхода, а не их РАЗЛИЧИЕ: «три строки разные» —
    зелёный ответ и у мутации, снявшей ветку (урок памяти «различимость строк —
    ещё не НАЗВАННЫЙ исход»), поэтому различие проверяется ВДОБАВОК, а не
    вместо.
    """

    _MEASURED_SURFACES = {"measured": True, "endpoint": "/api/x",
                          "callers": ["a.astro"], "mentions_only": []}

    def _population_line(self, surfaces: dict) -> str:
        lines = [l for l in ovc.format_report(_measured_report(surfaces))
                 if l.startswith("[НАСЕЛЕНИЕ ОСИ]")]
        self.assertEqual(len(lines), 1,
                         f"строка населения обязана быть РОВНО одна: {lines}")
        return lines[0]

    def test_field_absent__says_NOT_MEASURED_and_names_the_field(self):
        """Исход 1: производитель поля не объявил. Молчание здесь и было
        дефектом: отсутствие наблюдения выходило наружу как ноль."""
        line = self._population_line(dict(self._MEASURED_SURFACES))
        self.assertIn("НЕ ИЗМЕРЕНО", line)
        self.assertIn("population_unmeasured", line)
        self.assertNotIn("НЕ РАЗОБРАНО 0", line)

    def test_field_empty__says_MEASURED_ZERO_not_unmeasured(self):
        """Исход 2: поле есть и пусто — «измерено и равно нулю». Назвать это
        «НЕ ИЗМЕРЕНО» значило бы соврать в другую сторону."""
        line = self._population_line(
            {**self._MEASURED_SURFACES, "population_unmeasured": {}})
        self.assertIn("НЕ РАЗОБРАНО 0", line)
        self.assertIn("измерено и равно нулю", line)
        self.assertNotIn("НЕ ИЗМЕРЕНО", line)

    def test_field_nonempty__names_the_files_and_says_it_is_not_zero(self):
        """Исход 3: есть неразобранные файлы — печатать и число, и имена."""
        line = self._population_line(
            {**self._MEASURED_SURFACES,
             "population_unmeasured": {"scripts/broken.py": "синтаксис"}})
        self.assertIn("НЕ РАЗОБРАНО 1", line)
        self.assertIn("scripts/broken.py", line)
        self.assertIn("НЕ ноль", line)

    def test_the_three_outcomes_do_not_collapse_into_each_other(self):
        """Обратная половина: три РАЗНЫЕ строки. Проверка вторична к словам
        выше — она ловит склейку, которой слова по отдельности не видят."""
        got = [
            self._population_line(dict(self._MEASURED_SURFACES)),
            self._population_line(
                {**self._MEASURED_SURFACES, "population_unmeasured": {}}),
            self._population_line(
                {**self._MEASURED_SURFACES,
                 "population_unmeasured": {"scripts/broken.py": "синтаксис"}}),
        ]
        self.assertEqual(len(set(got)), 3, got)

    def test_a_field_of_the_WRONG_KIND_is_absence_not_zero(self):
        """Мусор в поле замером не является (`observed(..., kind=dict)`):
        список вместо словаря — это «не измерено», а не «разобрано всё»."""
        line = self._population_line(
            {**self._MEASURED_SURFACES, "population_unmeasured": []})
        self.assertIn("НЕ ИЗМЕРЕНО", line)
        self.assertNotIn("НЕ РАЗОБРАНО 0", line)



if __name__ == "__main__":  # pragma: no cover
    unittest.main()
