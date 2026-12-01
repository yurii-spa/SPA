"""Приёмка переписи поверхностей ГЛАЗ владельца (`scripts/owner_eye_surface_census.py`).

Предмет — карточка `inbox-izmerit-naselenie-poverhnostei-glaz-vlad`, заказ G1117 п. 1
приказа владельца «Portfolio CIO». Прибор отвечает на вопрос, который ADR-1156 назвал
своей границей вслух: перечень `OWNER_EYE_SURFACES` ЗАМКНУТ, и «2 из 2» есть ответ ПРО
СПИСОК, а не про мир.

Каждая проверка здесь — сцена с ПРОТИВОПОЛОЖНЫМ соседом, и ни одна не проходит
подстрокой (ADR-333): вердикт спрашивается ЗНАЧЕНИЕМ.

Что именно сторожится, и почему каждое — настоящая авария этого проекта
=======================================================================
* **имена берутся У НОСИТЕЛЯ, а не литералом** — носитель со ДРУГИМИ именами обязан
  менять ответ переписи. Имя, набранное в приборе руками, отвечало бы о памяти автора
  (класс «мой же комментарий, НАЗЫВАЮЩИЙ ключ, сошёл за чтение ключа»);
* **контроль ставит ИЗВЕСТНЫЙ ЧЛЕН, а не вычитка** — потеряй мерка хоть одну из двух
  объявленных дверью поверхностей, и число предмета есть ответ о поверхности, которой она
  не видела (урок ADR-1074: форма, теряющая известного члена, класс не сужает, а
  ПОДМЕНЯЕТ). Такой ответ ОБЯЗАН быть отказом, а не числом;
* **проза чтением не является** — имя в докстринге, комментарии или `/* … */` шаблона
  зачтённое за чтение, уводит ошибку в сторону «доходит», то есть в сторону молчания
  сторожа (ADR-1156 п. 4 нашёл это на себе);
* **разметка мерится ИНСТРУКЦИЕЙ, а не строкой** — пульт владельца печатает число внутри
  `body += ('<h3 …>' + _stats([… 'gain_pp' …]) + …)`: разметка и чтение лежат в одной
  инструкции и в РАЗНЫХ строках. Мерка по строке потеряла бы эту поверхность, а потеря
  идёт в сторону «чисто»;
* **третий исход — НЕНУЛЕВОЙ код** (инв. #17): неразобранный кандидат и нечитаемое
  названное дерево дают 2, а не 0;
* **дверь ввозится ИЗ НАЗВАННОГО ДЕРЕВА** — ввоз по имени мерил бы дерево ЗАПУЩЕННОГО
  процесса (класс ADR-1127), и сцена «в названном дереве двери НЕТ» обязана отказать,
  хотя тот же модуль в процессе ввозится прекрасно.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys
import tempfile
import unittest

_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _load_census():
    """Прибор — ИЗ ЭТОГО дерева по пути, а не ввозом по имени пакета."""
    path = _ROOT / "scripts" / "owner_eye_surface_census.py"
    spec = importlib.util.spec_from_file_location("spa_oes_census_under_test", path)
    mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
    sys.modules["spa_oes_census_under_test"] = mod
    spec.loader.exec_module(mod)                         # type: ignore[union-attr]
    return mod


OES = _load_census()

#: Дверь ADR-1156 — настоящая, из этого дерева. Подделка здесь означала бы, что перепись
#: сверяется с моей копией разбора, а не с той дверью, из-за которой написана.
_DOOR, _DOOR_WHY = OES.load_door(_ROOT)

#: Носитель минимальной формы: предмет — ПЕРЕЧЕНЬ пар «ключ выдачи → поле журнала».
_CARRIER_TWO_NAMES = (
    "OWNER_NUMBER_FIELDS = (\n"
    "    ('out_alpha', 'journal_alpha'),\n"
    ")\n"
)
_CARRIER_ODD_NAMES = (
    "OWNER_NUMBER_FIELDS = (\n"
    "    ('zz_out_unlikely_name', 'zz_journal_unlikely_name'),\n"
    ")\n"
)


def _scene(files: dict, carrier: str = _CARRIER_TWO_NAMES) -> pathlib.Path:
    """Одноразовое дерево: носитель имён + названные файлы. Живое дерево не тронуто."""
    d = pathlib.Path(tempfile.mkdtemp(prefix="oes_scene_"))
    cp = d / OES.CARRIER_REL
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(carrier, encoding="utf-8")
    for rel, body in files.items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return d


def _measure(files: dict, carrier: str = _CARRIER_TWO_NAMES) -> dict:
    root = _scene(files, carrier)
    names, why = OES.names_from_carrier(root)
    assert names is not None, why
    return OES.measure_surface(root, _DOOR, names, scan_dirs=("spa_core", "scripts",
                                                              "landing/src"))


class TheDoorIsLoadedFromTheNamedTree(unittest.TestCase):
    """Класс ADR-1127: ввоз по имени мерил бы ЧУЖОЕ дерево."""

    def test_the_real_door_loads_from_this_tree(self):
        self.assertIsNotNone(_DOOR, _DOOR_WHY)
        for name in ("_template_code_only", "EYE_RENDERED_TEXT", "EYE_KEY_CONSUMER",
                     "carrier_word_reaches_owner", "carrier_bound_disclosure",
                     "load_carriers", "REACH_REACHES", "REACH_SILENT"):
            self.assertTrue(hasattr(_DOOR, name), f"у двери нет `{name}`")

    def test_a_named_tree_without_the_door_refuses_even_though_the_package_imports(self):
        """Противоположная сцена: модуль в процессе ввозится, в НАЗВАННОМ дереве его НЕТ."""
        from spa_core.analytics import portfolio_kpi_census as live   # noqa: F401
        with tempfile.TemporaryDirectory(prefix="oes_nodoor_") as d:
            mod, why = OES.load_door(pathlib.Path(d))
        self.assertIsNone(mod)
        self.assertIn(OES.DOOR_REL, why or "")


class NamesComeFromTheCarrierNotFromALiteral(unittest.TestCase):
    """Имя, набранное в приборе руками, отвечало бы о памяти автора, а не о дереве."""

    def test_both_halves_of_every_pair_are_taken(self):
        root = _scene({})
        names, why = OES.names_from_carrier(root)
        self.assertIsNone(why)
        self.assertEqual(names["out_keys"], ["out_alpha"])
        self.assertEqual(names["journal_keys"], ["journal_alpha"])

    def test_a_carrier_with_other_names_changes_the_answer(self):
        """Несущая проверка «спроси дерево»: тот же файл-кандидат, другой носитель."""
        reader = {"scripts/x.py": "def f(rec):\n    return rec.get('zz_out_unlikely_name')\n"}
        with_odd = _measure(reader, carrier=_CARRIER_ODD_NAMES)
        with_two = _measure(reader, carrier=_CARRIER_TWO_NAMES)
        self.assertEqual(with_odd["readers"], 1)
        self.assertEqual(with_two["readers"], 0,
                         "перепись нашла читателя имени, которого носитель не объявлял — "
                         "значит имена взяты литералом, а не у носителя")

    def test_a_carrier_that_cannot_be_read_is_a_named_cause_not_a_zero(self):
        with tempfile.TemporaryDirectory(prefix="oes_nocarrier_") as d:
            names, why = OES.names_from_carrier(pathlib.Path(d))
        self.assertIsNone(names)
        self.assertIn(OES.CARRIER_REL, why or "")

    # ⚠️ ЧЕТЫРЕ отказа носителя — ЧЕТЫРЕ отдельных теста, а не `subTest`-петля, и это
    # НЕ стиль. Замер #1305: падение внутри `subTest` выходит строкой `SUBFAILED(...)`
    # с параметром в имени, а мутационный прибор сличает НАБОР УПАВШИХ ИМЁН — такую
    # строку он не видит, и мутации 03/04/05 числились ВЫЖИВШИМИ при живом контроле
    # (проверено поодиночке: мутант 04 даёт `1 failed`, то есть контроль РАБОТАЕТ).
    # Контроль, невидимый мере, мерой не сторожится — поэтому петля разобрана.
    def _carrier_is_refused(self, bad: str, cause: str):
        """Отказ судится ВЕРДИКТОМ **И ПРИЧИНОЙ** — иначе соседняя ветвь сходит за свою.

        **Записано мутационным замером.** Прогон №2 #1305 оставил живой мутацию «03
        носитель, набранный НЕ литералами, принимается за перечень», и замер значения
        мутанта показал ПОЧЕМУ: он по-прежнему отвечает `None`, но причину выдаёт
        СОСЕДНЯЯ проверка («пуст» вместо «набрана не литералами»). Мерка, читающая один
        вердикт, объявила бы это эквивалентностью — а это ровно класс «тот же код
        возврата от СОСЕДНЕЙ ветки не есть эквивалентность»: причина названа ЧУЖАЯ, и
        починка пошла бы не туда.
        """
        root = _scene({}, carrier=bad)
        names, why = OES.names_from_carrier(root)
        self.assertIsNone(names, f"прибор принял {bad!r} за перечень имён")
        self.assertTrue((why or "").strip(), "отказ без названной причины")
        self.assertIn(cause, why,
                      f"отказ по {bad!r} назвал ЧУЖУЮ причину {why!r} — ожидалась {cause!r}")

    def test_a_carrier_whose_constant_is_computed_is_refused(self):
        self._carrier_is_refused("OWNER_NUMBER_FIELDS = _build()\n", "не является перечнем")

    def test_a_carrier_whose_element_is_not_a_pair_is_refused(self):
        self._carrier_is_refused("OWNER_NUMBER_FIELDS = (('a',),)\n", "не является парой")

    def test_a_carrier_whose_pair_is_not_literal_is_refused(self):
        self._carrier_is_refused("OWNER_NUMBER_FIELDS = ((NAME, 'b'),)\n", "не литералами")

    def test_an_empty_carrier_list_is_refused_and_not_read_as_measured(self):
        self._carrier_is_refused("OWNER_NUMBER_FIELDS = ()\n", "пуст")


class ProseIsNotAReading(unittest.TestCase):
    """Ошибка такого зачёта идёт в сторону «доходит» — то есть молчания сторожа."""

    def test_a_name_only_in_a_docstring_is_not_a_reader(self):
        got = _measure({"scripts/p.py": '"""Пишет про journal_alpha и out_alpha."""\n'
                                        "X = 1\n"})
        self.assertEqual(got["readers"], 0)
        self.assertEqual(got["human"], [])

    # Форм чтения ТРИ, и КАЖДАЯ держит известного члена ⇒ у каждой СВОЙ тест.
    # **Записано мутационным замером, а не вкусом автора.** Прогон №1 #1305 дал выживших
    # «07 форма атрибута снята» и «08 форма индекса по литералу снята»: все сцены
    # пользовались `.get()`. Петлю `subTest` здесь не держать по той же причине, что у
    # отказов носителя выше: прибор мутаций `SUBFAILED` не видит.
    def _form_is_a_reading(self, body: str, form: str):
        got = _measure({"scripts/r.py": body})
        self.assertEqual(got["readers"], 1, f"форма чтения `{form}` читателем не признана")
        self.assertEqual(got["records"]["scripts/r.py"]["names"], ["journal_alpha"])

    def test_the_subscript_form_is_a_reading(self):
        self._form_is_a_reading("def f(rec):\n    return rec['journal_alpha']\n", "subscript")

    def test_the_get_form_is_a_reading(self):
        self._form_is_a_reading("def f(rec):\n    return rec.get('journal_alpha')\n", "get")

    def test_the_attribute_form_is_a_reading(self):
        self._form_is_a_reading("def f(br):\n    return br.journal_alpha\n", "attribute")

    def test_a_name_only_in_a_python_comment_is_not_a_reader(self):
        got = _measure({"scripts/p.py": "# берём journal_alpha из записи\n"
                                        "def f(rec):\n    return rec.get('other')\n"})
        self.assertEqual(got["readers"], 0)

    def test_a_name_only_in_a_template_comment_is_not_a_reader(self):
        got = _measure({"landing/src/pages/p.astro":
                        "<div>/* печатаем journal_alpha */</div>\n"})
        self.assertEqual(got["readers"], 0,
                         "проза шаблона зачтена за чтение ключа — ошибка в сторону «доходит»")

    def test_the_same_name_in_template_CODE_is_a_reader(self):
        """Противоположный сосед той же сцены — иначе проверка тавтологична."""
        got = _measure({"landing/src/pages/p.astro":
                        "<div>{br.journal_alpha}</div>\n"})
        self.assertEqual(got["readers"], 1)
        self.assertEqual(got["human"], ["landing/src/pages/p.astro"])


class TheHumanAxisDistinguishesGlassesFromMeasures(unittest.TestCase):
    """Перепись и монитор читают то же число, чтобы его СУДИТЬ."""

    def test_a_reader_without_markup_or_an_escaper_is_measure_only(self):
        got = _measure({"spa_core/analytics/m.py":
                        "def judge(rec):\n"
                        "    v = rec.get('journal_alpha')\n"
                        "    return {'verdict': v is not None}\n"})
        self.assertEqual(got["human"], [])
        self.assertEqual(got["measure_only"], ["spa_core/analytics/m.py"])
        self.assertEqual((got["fork_low"], got["fork_high"]), (0, 0))

    def test_markup_in_the_same_statement_makes_it_glasses(self):
        got = _measure({"spa_core/telegram/r.py":
                        "def line(rec):\n"
                        "    return f\"<b>Yield gap</b> {rec.get('journal_alpha')}\"\n"})
        self.assertEqual(got["human"], ["spa_core/telegram/r.py"])
        rec = got["records"]["spa_core/telegram/r.py"]
        self.assertTrue(rec["axis_markup"])
        self.assertFalse(rec["axis_emitter"])

    def test_markup_is_measured_by_STATEMENT_not_by_LINE(self):
        """Форма пульта владельца: тег в одной строке инструкции, чтение в другой."""
        got = _measure({"scripts/cartographer/shell.py":
                        "def page(target):\n"
                        "    body = ''\n"
                        "    body += ('<h3>ЦЕЛЬ</h3>'\n"
                        "             + stats([\n"
                        "                 (pct(target.get('journal_alpha')), 'выигрыш'),\n"
                        "             ]))\n"
                        "    return body\n"})
        self.assertEqual(got["human"], ["scripts/cartographer/shell.py"],
                         "мерка по СТРОКЕ потеряла бы поверхность пульта — "
                         "потеря идёт в сторону «чисто»")

    def test_a_line_scoped_measure_would_lose_it_and_that_is_why_the_unit_is_a_statement(self):
        """Тот же текст, но тег и чтение в ОДНОЙ строке — оба ответа обязаны совпасть."""
        got = _measure({"scripts/cartographer/shell.py":
                        "def page(target):\n"
                        "    return '<h3>ЦЕЛЬ</h3>' + str(target.get('journal_alpha'))\n"})
        self.assertEqual(got["human"], ["scripts/cartographer/shell.py"])

    def test_an_escaper_without_markup_makes_it_glasses_by_the_strict_axis_only(self):
        got = _measure({"spa_core/telegram/s.py":
                        "def line(rec):\n"
                        "    return 'gap ' + _esc(rec.get('journal_alpha'))\n"})
        rec = got["records"]["spa_core/telegram/s.py"]
        self.assertFalse(rec["axis_markup"])
        self.assertTrue(rec["axis_emitter"])
        self.assertEqual(got["human"], ["spa_core/telegram/s.py"])

    def test_the_escaper_axis_follows_one_hop_through_a_local_binding(self):
        got = _measure({"spa_core/telegram/s.py":
                        "def line(rec):\n"
                        "    v = rec.get('journal_alpha')\n"
                        "    return 'gap ' + _esc(v)\n"})
        self.assertTrue(got["records"]["spa_core/telegram/s.py"]["axis_emitter"])

    def test_the_fork_is_a_fork_and_the_strict_edge_never_exceeds_the_broad_one(self):
        got = _measure({
            "spa_core/telegram/both.py":
                "def l(rec):\n    return f\"<b>{_esc(rec.get('journal_alpha'))}</b>\"\n",
            "scripts/only_markup.py":
                "def l(rec):\n    return f\"<p>{rec.get('journal_alpha')}</p>\"\n",
            "spa_core/analytics/neither.py":
                "def j(rec):\n    return rec.get('journal_alpha') is None\n",
        })
        self.assertEqual(got["fork_low"], 1)
        self.assertEqual(got["fork_high"], 2)
        self.assertLessEqual(got["fork_low"], got["fork_high"])


class TheThirdOutcomeIsNamedAndCostsANonZeroCode(unittest.TestCase):
    """Инв. #17: «не измерено» — своё слово и свой код, а не ноль."""

    def test_an_unparsable_candidate_is_unmeasured_not_measure_only(self):
        got = _measure({"scripts/broken.py":
                        "def f(rec):\n    return rec.get('journal_alpha'\n"})
        self.assertEqual(got["unmeasured"], ["scripts/broken.py"])
        self.assertEqual(got["human"], [])
        self.assertNotIn("scripts/broken.py", got["measure_only"])

    def test_a_missing_named_tree_exits_two(self):
        rc = OES.main(["--repo-root", "/nope/this/tree/does/not/exist"])
        self.assertEqual(rc, 2)

    def test_the_cli_exits_two_on_an_unmeasured_candidate_even_with_both_known_members(self):
        """Инв. #17 у КОДА ВОЗВРАТА, а не только у ярлыка записи.

        **Записано мутационным замером.** Прогон №1 #1305 дал выжившую мутацию «19 код
        возврата: НЕ ИЗМЕРЕНО даёт 0 вместо 2»: сцена с неразобранным кандидатом
        спрашивала `measure_surface`, а не `main()`, и ворота кода возврата не проходил
        никто. Сцена-различитель обязана дойти ДО них, то есть известные члены в ней
        НА МЕСТЕ — иначе отказ случится раньше, по другой причине, и проверка ответит
        о ней.
        """
        d = pathlib.Path(tempfile.mkdtemp(prefix="oes_rc2_"))
        for rel in (OES.CARRIER_REL, OES.DOOR_REL) + OES.KNOWN_MEMBERS:
            src, dst = _ROOT / rel, d / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        (d / "scripts").mkdir(parents=True, exist_ok=True)
        (d / "scripts" / "broken.py").write_text(
            "def f(rec):\n    return rec.get('gain_pp'\n", encoding="utf-8")

        names, why = OES.names_from_carrier(d)
        self.assertIsNotNone(names, why)
        surface = OES.measure_surface(d, _DOOR, names)
        ok, lost = OES.known_members_inside(surface)
        self.assertTrue(ok, f"сцена не доходит до ворот кода возврата: потерян {lost}")
        self.assertTrue(surface["unmeasured"], "сцена не содержит неизмеренного кандидата")

        self.assertEqual(OES.main(["--repo-root", str(d), "--data-dir", str(d / "data")]), 2,
                         "«НЕ ИЗМЕРЕНО» вышло кодом 0 — третий исход стал неотличим от чистого")


class TheControlIsAKnownMemberNotAProofread(unittest.TestCase):
    """Потеря известного члена ОБЯЗАНА быть отказом, а не числом (урок ADR-1074)."""

    def test_both_known_members_are_inside_the_surface_of_the_live_tree(self):
        names, why = OES.names_from_carrier(_ROOT)
        self.assertIsNotNone(names, why)
        got = OES.measure_surface(_ROOT, _DOOR, names)
        ok, lost = OES.known_members_inside(got)
        self.assertTrue(ok, f"известный член класса ПОТЕРЯН: {lost}")
        for m in OES.KNOWN_MEMBERS:
            self.assertIn(m, got["human"])

    def test_losing_a_known_member_is_reported_as_lost_and_not_as_a_clean_answer(self):
        """Противоположная сцена: поверхность без известных членов."""
        got = _measure({"spa_core/analytics/m.py":
                        "def j(rec):\n    return rec.get('journal_alpha')\n"})
        ok, lost = OES.known_members_inside(got)
        self.assertFalse(ok)
        self.assertEqual(sorted(lost), sorted(OES.KNOWN_MEMBERS))

    def test_the_cli_refuses_with_code_two_when_a_known_member_is_lost(self):
        root = _scene({"spa_core/analytics/m.py":
                       "def j(rec):\n    return rec.get('journal_alpha')\n"})
        # дверь в сцене есть — копируется ТЕМ ЖЕ пакетом, чтобы отказ был именно о
        # потерянном члене, а не о ненайденной двери (иначе сцена тавтологична).
        for rel in (OES.DOOR_REL,):
            src = _ROOT / rel
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        rc = OES.main(["--repo-root", str(root)])
        self.assertEqual(rc, 2, "потерянный известный член не стал отказом")


class TheMeasureAnswersAboutTheLiveTree(unittest.TestCase):
    """Замер живого дерева: население названо, и у найденного есть вердикт двери."""

    def test_the_population_is_a_fork_with_a_separate_unmeasured_count(self):
        names, _ = OES.names_from_carrier(_ROOT)
        got = OES.measure_surface(_ROOT, _DOOR, names)
        self.assertGreaterEqual(got["fork_high"], len(OES.KNOWN_MEMBERS))
        self.assertLessEqual(got["fork_low"], got["fork_high"])
        self.assertIsInstance(got["unmeasured"], list)
        self.assertEqual(got["readers"],
                         len(got["human"]) + len(got["measure_only"]))

    def test_every_found_surface_carries_a_named_reason(self):
        names, _ = OES.names_from_carrier(_ROOT)
        got = OES.measure_surface(_ROOT, _DOOR, names)
        for rel in got["human"] + got["measure_only"]:
            self.assertTrue((got["records"][rel].get("reason") or "").strip(),
                            f"{rel} перечислен без названной причины")


class ThePopulationProbeIsGreenOnTheWholeContourAndRedOnEveryBrokenLink(unittest.TestCase):
    """Приёмка `owner_eye_surface_population_named` (`.claude/rules/acceptance.md` п. 3).

    **Записано мутационным замером.** Прогон №1 #1305 оставил ЖИВЫМИ мутации 21…25 —
    снятие КАЖДОГО внутреннего контроля пробы, — потому что у самой пробы батареи не было
    вовсе: тесты выше судят прибор, а не меру, которая его спрашивает. Это дыра покрытия,
    а не дефект кода, и закрывается она сценами, рвущими по одному звену.
    """

    @staticmethod
    def _probe():
        from spa_core.monitoring import card_acceptance as ca
        return ca, ca.PROBES["owner_eye_surface_population_named"]

    def _tree(self, patch=None, with_known=True) -> pathlib.Path:
        """Сцена-дерево: прибор (возможно, с ОДНИМ порванным звеном), дверь, носитель."""
        d = pathlib.Path(tempfile.mkdtemp(prefix="oes_probe_tree_"))
        rels = [pathlib.Path("scripts") / "owner_eye_surface_census.py",
                pathlib.Path(OES.DOOR_REL), pathlib.Path(OES.CARRIER_REL)]
        if with_known:
            rels += [pathlib.Path(m) for m in OES.KNOWN_MEMBERS]
        for rel in rels:
            src = (_ROOT / rel).read_text(encoding="utf-8")
            if patch is not None and rel.name == "owner_eye_surface_census.py":
                patched = patch(src)
                self.assertNotEqual(patched, src, "звено не порвано — сцена тавтологична")
                src = patched
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(src, encoding="utf-8")
        return d

    def test_the_probe_is_registered_and_takes_no_argument(self):
        ca, probe = self._probe()
        st, why = probe("some-file.md", repo_root=str(_ROOT))
        self.assertEqual(st, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_green_on_the_whole_contour(self):
        ca, probe = self._probe()
        st, why = probe(None, repo_root=str(self._tree()))
        self.assertEqual(st, ca.SATISFIED, why)
        self.assertIn("вилкой", why)
        self.assertIn("известных члена ВНУТРИ", why)

    def test_red_when_the_names_stop_coming_from_the_carrier(self):
        """Звено 21: «спроси дерево». Берётся только ключ выдачи ⇒ противоположная сцена
        перестаёт различать носителей, и ответ становится о памяти автора."""
        ca, probe = self._probe()
        st, why = probe(None, repo_root=str(self._tree(lambda s: s.replace(
            '    all_names = list(dict.fromkeys(list(names["out_keys"]) + list(names["journal_keys"])))',
            '    all_names = list(dict.fromkeys(list(names["out_keys"])))'))))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ЛИТЕРАЛОМ", why)

    def test_red_when_prose_starts_counting_as_a_reading(self):
        """Звено 22: ошибка такого зачёта идёт в сторону «доходит», то есть молчания."""
        ca, probe = self._probe()
        st, why = probe(None, repo_root=str(self._tree(lambda s: s.replace(
            '    for node in ast.walk(tree):\n        if isinstance(node, ast.Subscript):',
            '    for node in ast.walk(tree):\n        if isinstance(node, ast.Constant) and node.value in wanted:\n'
            '            hits.append((str(node.value), node))\n        if isinstance(node, ast.Subscript):'))))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("докстринге", why)

    def test_red_when_the_template_comment_stripper_is_removed(self):
        """Звено 22, вторая половина: проза ШАБЛОНА — отдельный путь, и у него своя сцена."""
        ca, probe = self._probe()
        st, why = probe(None, repo_root=str(self._tree(lambda s: s.replace(
            '            code = door._template_code_only(text)', '            code = text'))))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("шаблона", why)

    def test_red_when_the_axis_stops_distinguishing_a_measure_from_the_owners_eyes(self):
        """Звено 23: перепись, объявленная поверхностью ГЛАЗ, — завышение населения."""
        ca, probe = self._probe()
        st, why = probe(None, repo_root=str(self._tree(lambda s: s.replace(
            '        if rec["axis_markup"] or rec["axis_emitter"]:',
            '        if True:'))))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ось не различает", why)

    def test_red_when_a_known_member_is_lost_from_the_live_tree(self):
        """Звено 24: число предмета стало бы ответом о поверхности, которой прибор не видел."""
        ca, probe = self._probe()
        st, why = probe(None, repo_root=str(self._tree(with_known=False)))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ПОТЕРЯН", why)

    def test_red_when_the_third_outcome_of_a_candidate_stops_being_guarded(self):
        """Звено 25: «не разобрано» становится неотличимо от «не поверхность» (инв. #17)."""
        ca, probe = self._probe()
        st, why = probe(None, repo_root=str(self._tree(lambda s: s.replace(
            '                rec.update({"outcome": UNMEASURED, "cause": "not_parsed",\n'
            '                            "reason": f"{rel} не разбирается: {exc} — чтение НЕ ИЗМЕРЕНО"})',
            '                rec.update({"outcome": MEASURE_ONLY, "names": [],\n'
            '                            "reason": f"{rel} не разбирается: {exc}"})'))))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("третьим исходом", why)

    def test_unmeasured_when_the_named_tree_has_no_instrument(self):
        ca, probe = self._probe()
        with tempfile.TemporaryDirectory(prefix="oes_noinstr_") as d:
            st, why = probe(None, repo_root=d)
        self.assertEqual(st, ca.NOT_SATISFIED)
        self.assertIn("owner_eye_surface_census.py", why)

    def test_unmeasured_when_the_named_tree_has_no_door(self):
        """Дверь ввозится ИЗ НАЗВАННОГО дерева: отсутствие её — «не измерено», не «чисто»."""
        ca, probe = self._probe()
        d = pathlib.Path(tempfile.mkdtemp(prefix="oes_nodoor2_"))
        rel = pathlib.Path("scripts") / "owner_eye_surface_census.py"
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text((_ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")
        st, why = probe(None, repo_root=str(d))
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("дверь", why.lower())


class TheReasonReachProbeIsGreenOnTheWholeContourAndRedOnEveryBrokenLink(unittest.TestCase):
    """Приёмка `owner_report_reason_reaches_the_owner` (карточка §34, `.claude/rules/acceptance.md` п. 3).

    Проба объявлена карточке `inbox-mera-dohodimosti-34-ischet-syroi-html-a` ВМЕСТО
    §50-мерки намеренно: та судит все тринадцать пунктов и шире критерия, а объявить
    ближнюю мерку прицепом = ложное усиление (заказ G1117 п. 3).

    Каждое звено рвётся ПООДИНОЧКЕ, и имя порванного звена названо: проба, зелёная при
    любом порванном звене, не мерит ничего.
    """

    @staticmethod
    def _probe():
        from spa_core.monitoring import card_acceptance as ca
        return ca, ca.PROBES["owner_report_reason_reaches_the_owner"]

    def test_the_probe_is_registered_and_takes_no_argument(self):
        ca, probe = self._probe()
        st, why = probe("some-file.md", repo_root=str(_ROOT))
        self.assertEqual(st, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_all_four_scene_controls_pass_on_the_unmutated_door(self):
        """Зелёный контур ГЕРМЕТИЧНОЙ половины: четыре сцены двери проходят ВСЕ.

        Прежняя редакция спрашивала ЖИВОЙ прод-каталог и при его отсутствии СКИПАЛАСЬ, а
        скип — не выход: «не измерено» становится неотличимо от «прошло», и в
        дифференциальном замере такой тест не краснеет и не проходит, он ИСЧЕЗАЕТ
        (урок #465). Здесь дерево одноразовое, живого `data/` в нём нет по построению,
        поэтому исход обязан быть ИМЕННО `unmeasured` — и это доказывает, что до живого
        шага дошли, то есть ни одно из четырёх звеньев сцены не порвано. Порвись любое,
        проба ответила бы `not_satisfied` РАНЬШЕ (так и мерят проверки ниже).
        """
        ca, probe = self._probe()
        d = pathlib.Path(tempfile.mkdtemp(prefix="drc_contour_"))
        rel = pathlib.Path("spa_core") / "analytics" / "daily_report_census.py"
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text((_ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")
        st, why = probe(None, repo_root=str(d), data_dir=str(d / "data"))
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertNotIn("ложное усиление", why)
        self.assertNotIn("НЕ доходит", why)

    def test_a_tree_without_the_instrument_is_unmeasured_not_satisfied(self):
        ca, probe = self._probe()
        with tempfile.TemporaryDirectory(prefix="drc_notree_") as d:
            st, why = probe(None, repo_root=d)
        self.assertEqual(st, ca.UNMEASURED)
        self.assertIn("daily_report_census.py", why)

    def test_the_data_dir_is_an_input_and_an_absent_one_is_unmeasured_with_a_cause(self):
        """Из worktree живого `data/` нет ПО ПОСТРОЕНИЮ — это «не измерено», не «не доходит»."""
        ca, probe = self._probe()
        with tempfile.TemporaryDirectory(prefix="drc_nodata_") as d:
            st, why = probe(None, repo_root=str(_ROOT), data_dir=d)
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn(d, why)

    def _with_broken_door(self, patch):
        """Сцена: прибор §34 скопирован в одноразовое дерево с ОДНИМ порванным звеном."""
        ca, probe = self._probe()
        rel = pathlib.Path("spa_core") / "analytics" / "daily_report_census.py"
        src = (_ROOT / rel).read_text(encoding="utf-8")
        broken = patch(src)
        self.assertNotEqual(broken, src, "мутация звена не применилась — сцена тавтологична")
        d = pathlib.Path(tempfile.mkdtemp(prefix="drc_broken_"))
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(broken, encoding="utf-8")
        return ca, probe(None, repo_root=str(d), data_dir=str(d / "data"))

    def test_red_when_the_visible_text_door_stops_unescaping(self):
        """Настоящая находка #1303: мера отвечает о БАЙТАХ транспорта, а не о читателе."""
        ca, (st, why) = self._with_broken_door(
            lambda s: s.replace('return _html.unescape(_MARKUP_TAG_RE.sub("", markup))',
                                'return _MARKUP_TAG_RE.sub("", markup)'))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ доходит", why)

    def test_red_when_the_visible_text_door_becomes_a_pass_through(self):
        """Дверь, ничего не делающая, рвёт ДВА звена сразу — и проба называет оба.

        Ожидание «совпали ответы обеих сторон» здесь было бы ВЫДУМАННЫМ: `raw` считается
        на сырой разметке МИМО двери, поэтому пропускающая дверь делает `through`
        таким же `False`, а не `True`. Звено «сырой текст тоже доходит» рвётся не этой
        мутацией, а поломкой `value_reaches` (проверка ниже) — и записано это замером,
        а не догадкой: первая редакция этой проверки ждала слова «СЫРЫМ» и покраснела.
        """
        ca, (st, why) = self._with_broken_door(
            lambda s: s.replace('return _html.unescape(_MARKUP_TAG_RE.sub("", markup))',
                                'return markup'))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ доходит", why)
        self.assertIn("снято как разметка", why)

    def test_red_when_absence_of_reasons_starts_reading_as_reaching(self):
        """Ложное усиление — та самая опасная сторона, о которой предупреждает карточка.

        Эта же мутация рвёт звено «тот же текст СЫРЫМ не доходит»: оно про `value_reaches`,
        а не про дверь видимого текста, и проба обязана назвать ОБА.
        """
        # Якорь обновлён циклом #1306: ветка перечня причин переехала в `reach_evidence`
        # (ADR-1159 — у оси читателя появилась вторая половина). Мутация та же и той же
        # силы — «отсутствие причин читается как доходимость»; переписано ИМЯ строки, а
        # не притязание (инв. #16, запись в `docs/journal/2026-W49.md`).
        ca, (st, why) = self._with_broken_door(
            lambda s: s.replace('        return {"reach": all(r in text for r in reasons), '
                                '"how": "composite",',
                                '        return {"reach": True, "how": "composite",'))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("ложное усиление", why)
        self.assertIn("СЫРЫМ", why)

    def test_red_when_None_stops_being_None(self):
        """Инв. #17: «отчёт не собран» обязано остаться отличимым от «пустой отчёт»."""
        ca, (st, why) = self._with_broken_door(
            lambda s: s.replace("    if markup is None:\n        return None",
                                '    if markup is None:\n        return ""'))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("инв. #17", why)

    def test_unmeasured_when_the_live_item_has_no_rendering_and_not_satisfied(self):
        """Третий исход У ЖИВОГО пункта: «рендера нет» ≠ «не доходит» ≠ «доходит».

        Сцена изолирующая: ломается ТОЛЬКО проводка `report_reach` в `measure_items`,
        а `value_reaches` цела — иначе первые четыре звена покраснели бы раньше, и
        проверка отвечала бы о них, а не о живом пункте.
        """
        # Якорь обновлён циклом #1306: проводка `report_reach` теперь идёт через
        # `reach_evidence` (ADR-1159). Мутация та же и той же силы — проводка рвётся
        # ЦЕЛИКОМ, `value_reaches` цела (инв. #16, запись в `docs/journal/2026-W49.md`).
        ca, (st, why) = self._with_broken_door(
            lambda s: s.replace('            r["report_reach"] = ev["reach"]',
                                '            r["report_reach"] = None'))
        self.assertEqual(st, ca.UNMEASURED, why)
        self.assertIn("НЕ ИЗМЕРЕНА", why)

    def test_the_probe_does_not_write_the_census_artifact(self):
        """Проба только ЧИТАЕТ: напиши она артефакт сама — его свежесть стала бы
        следствием ЗАМЕРА, и прибор отвечал бы о себе (урок ADR-1121)."""
        ca, probe = self._probe()
        d = pathlib.Path(tempfile.mkdtemp(prefix="drc_nowrite_"))
        rel = pathlib.Path("spa_core") / "analytics" / "daily_report_census.py"
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text((_ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")
        (d / "data").mkdir()
        probe(None, repo_root=str(d), data_dir=str(d / "data"))
        self.assertFalse((d / "data" / "daily_report_census.json").exists(),
                         "проба НАПИСАЛА артефакт §34 — измеритель стал производителем")

    def test_red_when_the_two_actions_swap_order(self):
        """Сущности, развёрнутые ПЕРВЫМИ, снесли бы дословное `&lt;b&gt;` как тег."""
        ca, (st, why) = self._with_broken_door(
            lambda s: s.replace('return _html.unescape(_MARKUP_TAG_RE.sub("", markup))',
                                'return _MARKUP_TAG_RE.sub("", _html.unescape(markup))'))
        self.assertEqual(st, ca.NOT_SATISFIED, why)
        self.assertIn("развёрнуты", why)


if __name__ == "__main__":          # pragma: no cover
    unittest.main()
