#!/usr/bin/env python3
"""Перепись ADR-1225 числила носителем ВВОЗЯЩЕГО дверь, которая спрашивает САМА (ADR-1242).

**Авария, воспроизводимая сценами этого файла.** `scripts/shallow_clone_door_census.py`
мерит население класса «вопрос об истории задан клону, способность которого не спрошена»,
и живой заказ владельца (`inbox-task-portfolio-cio-dynamic-capital-alloc`) предлагает этот
класс следующей работой, называя вилку населения. Нижняя граница вилки — род `subject`,
то есть ДОКАЗАННЫЙ долг.

Доказанным он не был. Файл, у которого СВОЕГО вопроса об истории нет вовсе, а есть только
ВВОЗ двери (`from spa_core.owner_queue.origin_view import branch_only_cards`), становился
`subject`, если сам не спрашивал способность клона, — **даже когда ввезённая дверь
спрашивает её внутри себя**. Замер цикла #1410 на чистой вершине: `subject` **26**, из них
**8** были носителями ТОЛЬКО из-за хопа, и у **7** дверь способность спрашивает. Нижняя
граница была завышена на семь.

Цена ошибки не в счёте. Спросить способность на стороне ввозящего, когда её спрашивает
сама дверь, — это ВТОРОЙ гейт на одно утверждение, то есть ровно избыточность, которую
ADR-1237 измерил и СНЯЛ (`q.resolve()`: пока гейтов было два, мутация любого одного
выживала, и ни одна сцена не могла их различить ПО ПОСТРОЕНИЮ). Перепись приглашала
починку, которая была бы дефектом.

**Мерка обязана быть ПОФУНКЦИОНАЛЬНОЙ, и это тоже замер.** Грубый вопрос «встречается ли
признак способности в МОДУЛЕ двери» на том же дереве объявляет дверь спрашивающей у СЕМИ
ввозящих, пофункциональный — у ЧЕТЫРЁХ. Три разницы (`run_deployment_drift_monitor`,
`check_deployment_drift`, `histories_intersect`) способность на пути ввезённого имени не
доказывают: у первых двух признак передаётся ЗНАЧЕНИЕМ (`capability=_history_capability`),
у третьей приезжает готовым фактом (`a["shallow"]` построен раньше чужой функцией).
Модульная мерка объявила бы их чистыми и этим СПРЯТАЛА бы долг — ошибка в ОПАСНУЮ сторону,
та же подмена «модуль вместо функции», которую перепись уже чинила у `_asking_functions`.

**И ровно тут первая редакция поправки ошиблась в ОПАСНУЮ сторону — нашёл это не разбор,
а положительный контроль пробы приёмки.** Она снимала ввозящего с нижней границы, если
признак способности есть в МОДУЛЕ двери где угодно. У класса есть живой член такой формы:
`check_undelivered_work.origin_blob_history` спрашивает способность ТОЛЬКО когда зовущий
передал измеренный `source=`, а при `source=None` ведёт себя «ПРЕЖНИМ поведением байт в
байт». Сцена `test_removing_the_seam_from_the_second_carrier_redens` снимает шов у
ОБЪЯВЛЕННОГО члена `scripts/check_memory_in_git.py` — и модульная мерка объявила бы его
не-носителем, то есть перепись спрятала бы доказанный долг у собственного члена.

Поэтому снимает с нижней границы ТОЛЬКО пофункционально доказанное делегирование
(`delegated`, 4 файла), а слабый признак модуля НЕ СНИМАЕТ ничего и лишь НАЗЫВАЕТ слабое
место находки (`hops_weak_door`, 3 носителя): у них способность и правда приезжает
значением либо готовым фактом, то есть находка ЗАВЫШЕНА, но различить это статикой одного
хопа нечем, а из двух ошибок выбирается та, что не прячет долг (инв. #2). Замер #1410:
вилка **26…136 → 22…136** — верхняя граница не сдвинулась ни на одного.

**Отдельная сцена — на дефект, найденный в САМОЙ поправке.** Первая её редакция ставила
новые роды ПЕРЕД собственным швом файла, и три файла, которые способность спрашивают сами
(ввоз `pick_lineage_repo` и есть её спрос), уехали из `guarded` в ВЕРХНЮЮ границу: вилка
выросла 136 → 139. Поправка, раздувающая верхнюю границу, — такая же ложь о классе, как
завышенная нижняя.
"""

import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBER = REPO / "scripts" / "shallow_clone_door_census.py"


def _load():
    spec = importlib.util.spec_from_file_location("_hop_delegation_probe", PROBER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CENSUS = _load()

#: Дверь, которая спрашивает ИСТОРИЮ и спрашивает СПОСОБНОСТЬ в том же теле.
DOOR_GUARDED = (
    "import subprocess\n"
    "def walk(base):\n"
    "    shallow = subprocess.run(['git', 'rev-parse', '--is-shallow-repository'],\n"
    "                             capture_output=True, text=True).stdout\n"
    "    if shallow.strip() == 'true':\n"
    "        return None\n"
    "    return subprocess.run(['git', 'rev-list', '--count', base],\n"
    "                          capture_output=True, text=True).stdout\n"
)

#: Та же дверь БЕЗ спроса способности — ввозящий наследует слепоту.
DOOR_BLIND = (
    "import subprocess\n"
    "def walk(base):\n"
    "    return subprocess.run(['git', 'rev-list', '--count', base],\n"
    "                          capture_output=True, text=True).stdout\n"
)

#: Дверь, у которой способность спрашивает ДРУГАЯ функция, а ввозят `walk`.
#: Модульная мерка сказала бы «спрашивает», пофункциональная — НЕ ДОКАЗАНО.
DOOR_CAPABILITY_ELSEWHERE = (
    "import subprocess\n"
    "def probe_capability(root):\n"
    "    return subprocess.run(['git', 'rev-parse', '--is-shallow-repository'],\n"
    "                          capture_output=True, text=True).stdout\n"
    "def walk(base):\n"
    "    return subprocess.run(['git', 'rev-list', '--count', base],\n"
    "                          capture_output=True, text=True).stdout\n"
)

#: Дверь, упоминающая признак ТОЛЬКО в докстринге. Спросом это не является (ADR-333).
DOOR_MENTIONS_IN_DOCSTRING = (
    "import subprocess\n"
    "def walk(base):\n"
    '    """Способность клона тут только НАЗВАНА: history_completeness."""\n'
    "    return subprocess.run(['git', 'rev-list', '--count', base],\n"
    "                          capture_output=True, text=True).stdout\n"
)

#: Дверь, чья функция зовёт ЛОКАЛЬНОГО помощника со спросом способности: делегирование
#: внутри модуля прослеживается до неподвижной точки.
DOOR_GUARDED_VIA_HELPER = (
    "import subprocess\n"
    "def _capable(root):\n"
    "    return subprocess.run(['git', 'rev-parse', '--is-shallow-repository'],\n"
    "                          capture_output=True, text=True).stdout\n"
    "def walk(base):\n"
    "    if _capable(base) == 'true':\n"
    "        return None\n"
    "    return subprocess.run(['git', 'rev-list', '--count', base],\n"
    "                          capture_output=True, text=True).stdout\n"
)

#: Дверь, объявившая способность ВВОЗОМ на уровне модуля, но НИ ОДНА её функция её не
#: спрашивает. Модульный вопрос отвечает «есть», пофункциональный — «нет»: ровно та
#: форма, на которой эти два вопроса РАСХОДЯТСЯ. На живом дереве таких файлов НОЛЬ
#: (замер #1410: 5533 файла, расхождений 0), и это ИЗМЕРЕННЫЙ ноль, а не невозможность —
#: без этой сцены подмена одного вопроса другим ПЕРЕЖИВАЛА мутационный прогон.
DOOR_CAPABILITY_IMPORTED_BUT_UNUSED = (
    "import subprocess\n"
    "from spa_core.monitoring.acceptance_tree_lineage import history_completeness\n"
    "def walk(base):\n"
    "    return subprocess.run(['git', 'rev-list', '--count', base],\n"
    "                          capture_output=True, text=True).stdout\n"
)

#: Ввозящий БЕЗ собственного вопроса об истории и БЕЗ собственного спроса способности.
IMPORTER = (
    "from door import walk\n"
    "def use(base):\n"
    "    return walk(base)\n"
)

#: Ввозящий, который спрашивает способность САМ. Его род решает СОБСТВЕННЫЙ шов.
IMPORTER_WITH_OWN_SEAM = (
    "import subprocess\n"
    "from door import walk\n"
    "def use(base):\n"
    "    subprocess.run(['git', 'rev-parse', '--is-shallow-repository'])\n"
    "    return walk(base)\n"
)

#: Ввозящий, закрывающий хоп измеренным `source=` — прежний шов ADR-1225.
IMPORTER_WITH_SOURCE = (
    "from door import walk\n"
    "def use(base, source):\n"
    "    return walk(base, source=source)\n"
)


def _tree(root: Path, files: dict) -> None:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        io.open(p, "w", encoding="utf-8").write(body)


class Scene(unittest.TestCase):
    """Одноразовое дерево с ОДНИМ корнем поверхности `scripts`."""

    def build(self, door: str, importer: str, **extra) -> dict:
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        home = Path(box.name) / "tree"
        files = {"scripts/door.py": door, "scripts/importer.py": importer}
        files.update(extra)
        _tree(home, files)
        self.home = home
        return CENSUS.run_census(home, ("scripts",), known=())

    def verdict(self, report: dict, rel: str) -> str:
        return {e["path"]: e["state"] for e in report["entries"]}[rel]

    def entry(self, report: dict, rel: str) -> dict:
        return {e["path"]: e for e in report["entries"]}[rel]


class DoorAsksForItself(Scene):
    """Дверь спрашивает способность САМА ⇒ ввозящий не носитель НИЖНЕЙ границы."""

    def test_the_importer_is_not_a_subject(self):
        report = self.build(DOOR_GUARDED, IMPORTER)
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "delegated")

    def test_the_named_hop_says_which_door_carries_the_claim(self):
        report = self.build(DOOR_GUARDED, IMPORTER)
        entry = self.entry(report, "scripts/importer.py")
        self.assertEqual(entry["hops_delegated"], ["door.walk"])
        self.assertEqual(entry["hops"], [],
                         "открытых хопов у делегирующего не остаётся")

    def test_the_importer_left_the_lower_bound_but_not_the_upper(self):
        """Несущее свойство поправки: чистым не объявлен НИ ОДИН файл."""
        report = self.build(DOOR_GUARDED, IMPORTER)
        counts = report["counts"]
        pop = report["population"]
        self.assertEqual(counts.get("subject", 0), 0, "дверь сама спрашивает")
        self.assertEqual(counts.get("delegated", 0), 1)
        self.assertEqual(pop["low"], 0)
        self.assertGreaterEqual(pop["high"], 1,
                                "делегирующий обязан остаться в ВЕРХНЕЙ границе")

    def test_delegation_inside_the_door_is_traced_to_a_fixed_point(self):
        report = self.build(DOOR_GUARDED_VIA_HELPER, IMPORTER)
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "delegated")


class DoorDoesNotAsk(Scene):
    """ОБРАТНАЯ половина: дверь слепа ⇒ ввозящий остаётся носителем."""

    def test_the_importer_stays_a_subject(self):
        report = self.build(DOOR_BLIND, IMPORTER)
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "subject")

    def test_the_lower_bound_counts_both_the_door_and_the_importer(self):
        report = self.build(DOOR_BLIND, IMPORTER)
        self.assertEqual(report["population"]["low"], 2,
                         "и дверь, и ввозящий слепы — оба в НИЖНЕЙ границе")

    def test_a_capability_named_only_in_a_docstring_is_not_an_ask(self):
        """Мерка подстрокой пустила бы хоп: запрет ADR-333, и он проверяется."""
        report = self.build(DOOR_MENTIONS_IN_DOCSTRING, IMPORTER)
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "subject")


class CapabilityElsewhereInTheDoorModule(Scene):
    """Признак в МОДУЛЕ двери НЕ СНИМАЕТ ввозящего — он только НАЗЫВАЕТ слабое место.

    Эти сцены — положительный контроль НАПРАВЛЕНИЯ ошибки. Снять ввозящего по
    модульному признаку было бы fail-OPEN, и у класса есть живой член ровно такой
    формы: `check_undelivered_work.origin_blob_history` спрашивает способность ТОЛЬКО
    когда зовущий передал измеренный `source=`, а при `source=None` работает «ПРЕЖНИМ
    поведением байт в байт». Снятый шов у объявленного члена
    `scripts/check_memory_in_git.py` модульная мерка объявила бы не-носителем.
    """

    def test_the_importer_stays_a_subject(self):
        report = self.build(DOOR_CAPABILITY_ELSEWHERE, IMPORTER)
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "subject")

    def test_the_weak_signal_is_named_at_the_finding(self):
        report = self.build(DOOR_CAPABILITY_ELSEWHERE, IMPORTER)
        entry = self.entry(report, "scripts/importer.py")
        self.assertEqual(entry["hops_weak_door"], ["door.walk"])
        self.assertEqual(entry["hops_delegated"], [],
                         "модульный признак делегированием не является")
        self.assertEqual(entry["hops"], ["door.walk"],
                         "хоп остаётся ОТКРЫТЫМ — находка не снята")

    def test_the_reader_is_told_the_finding_may_be_inflated(self):
        """Назвать слабое место обязан САМ отчёт, иначе осторожность нечем проверить."""
        report = self.build(DOOR_CAPABILITY_ELSEWHERE, IMPORTER)
        text = CENSUS.render(report)
        self.assertIn("ПРИЗНАК В МОДУЛЕ ДВЕРИ ЕСТЬ", text)
        self.assertIn("door.walk", text)
        self.assertIn("ЗАВЫШЕНА", text)

    def test_it_stays_inside_the_lower_bound(self):
        report = self.build(DOOR_CAPABILITY_ELSEWHERE, IMPORTER)
        self.assertEqual(report["counts"].get("subject", 0), 1)
        self.assertEqual(report["counts"].get("delegated", 0), 0)
        self.assertEqual(report["population"]["low"], 1,
                         "из двух ошибок выбирается та, что НЕ ПРЯЧЕТ долг")

    def test_a_door_that_only_imports_the_marker_still_raises_the_weak_signal(self):
        """Два вопроса о двери РАСХОДЯТСЯ именно здесь — и слабый признак обязан быть.

        Подмени модульный вопрос пофункциональным, и на этой форме слабый признак
        ИСЧЕЗНЕТ молча: дверь объявила способность ввозом, а ни одна её функция её не
        спрашивает. На живом дереве таких файлов ноль (ИЗМЕРЕНО), поэтому сцену надо
        строить — иначе подмена переживает прогон, что и случилось у первой редакции
        спецификации мутаций (M11).
        """
        report = self.build(DOOR_CAPABILITY_IMPORTED_BUT_UNUSED, IMPORTER)
        entry = self.entry(report, "scripts/importer.py")
        self.assertEqual(entry["state"], "subject")
        self.assertEqual(entry["hops_weak_door"], ["door.walk"],
                         "слабый признак берётся МОДУЛЬНЫМ вопросом, а не "
                         "пофункциональным — иначе эта форма молчит")

    def test_the_two_questions_about_the_door_really_disagree_here(self):
        """Положительный контроль САМОЙ сцены: без расхождения она ничего не различает."""
        import ast
        tree = ast.parse(DOOR_CAPABILITY_IMPORTED_BUT_UNUSED)
        self.assertTrue(CENSUS._capability_asked(tree), "модульный вопрос: ЕСТЬ")
        self.assertEqual(CENSUS._capability_functions(tree), set(),
                         "пофункциональный вопрос: ни одна функция не спрашивает")

    def test_the_module_wide_measure_would_have_said_the_door_asks(self):
        """Положительный контроль ВЫБОРА мерки: грубая ответила бы «спрашивает».

        Без этой сцены пофункциональный разбор был бы украшением: она показывает, что
        модульный вопрос и пофункциональный на ОДНИХ байтах дают РАЗНЫЕ ответы, и что
        первый — в сторону «чисто», то есть тише красного.
        """
        import ast
        tree = ast.parse(DOOR_CAPABILITY_ELSEWHERE)
        self.assertTrue(CENSUS._capability_asked(tree),
                        "модульный вопрос: признак в модуле ЕСТЬ")
        self.assertNotIn("walk", CENSUS._capability_functions(tree),
                         "пофункциональный: на пути ввезённого имени НЕ ДОКАЗАН")
        self.assertIn("probe_capability", CENSUS._capability_functions(tree),
                      "а у своей функции — доказан: мерка не слепа вообще")


class TheImportersOwnSeamWins(Scene):
    """Дефект, найденный в САМОЙ поправке: новый род не вправе съесть `guarded`."""

    def test_an_importer_that_asks_capability_itself_stays_guarded(self):
        report = self.build(DOOR_GUARDED, IMPORTER_WITH_OWN_SEAM)
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "guarded")

    def test_such_an_importer_is_in_neither_bound(self):
        report = self.build(DOOR_GUARDED, IMPORTER_WITH_OWN_SEAM)
        self.assertEqual(report["counts"].get("delegated", 0), 0,
                         "свой шов старше рассуждения о хопе")
        self.assertEqual(report["population"]["low"], 0)
        self.assertEqual(report["population"]["high"], 0,
                         "вилка не раздувается вверх от поправки")

    def test_the_source_seam_still_closes_the_hop(self):
        """Прежний шов ADR-1225 поправкой не тронут."""
        report = self.build(DOOR_BLIND, IMPORTER_WITH_SOURCE)
        entry = self.entry(report, "scripts/importer.py")
        self.assertEqual(entry["state"], "guarded")
        self.assertEqual(entry["hops_closed"], ["door.walk"])


class KnownMemberControl(Scene):
    """Объявленный член, уехавший в делегирование, — НЕ потеря мерки."""

    def test_a_known_member_seen_as_delegated_does_not_refuse(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        home = Path(box.name) / "tree"
        _tree(home, {"scripts/door.py": DOOR_GUARDED, "scripts/importer.py": IMPORTER})
        report = CENSUS.run_census(home, ("scripts",), known=("scripts/importer.py",))
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "delegated")

    def test_a_known_member_whose_door_guards_conditionally_stays_a_subject(self):
        """Форма второго носителя ADR-1225 — и она обязана остаться находкой."""
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        home = Path(box.name) / "tree"
        _tree(home, {"scripts/door.py": DOOR_CAPABILITY_ELSEWHERE,
                     "scripts/importer.py": IMPORTER})
        report = CENSUS.run_census(home, ("scripts",), known=("scripts/importer.py",))
        self.assertEqual(self.verdict(report, "scripts/importer.py"), "subject")
        self.assertEqual(report["population"]["low"], 1)

    def test_a_member_that_truly_vanished_still_refuses(self):
        """Зубы контроля сохранены: не увиденный носителем член даёт ОТКАЗ."""
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        home = Path(box.name) / "tree"
        _tree(home, {"scripts/door.py": DOOR_GUARDED,
                     "scripts/quiet.py": "VALUE = 1\n"})
        with self.assertRaises(CENSUS.Unmeasured) as caught:
            CENSUS.run_census(home, ("scripts",), known=("scripts/quiet.py",))
        self.assertIn("потеряла известного члена", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
