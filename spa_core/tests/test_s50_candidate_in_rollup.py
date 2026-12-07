"""Батарея ADR-1207: перепись КАНДИДАТОВ §50 доходит до сводки §50.

Каждая проверка здесь — положительный контроль НАСТОЯЩЕЙ поломки, а не
украшение (`.claude/rules/deployment.md`, «Проверка сторожа сторожей»):

* :class:`TheDoorIsThisFilesParse` воспроизводит дефект, найденный первым же
  живым зовом пробы в цикле #1368: ``sys.modules[__name__]`` отвечает только у
  модуля, зарегистрированного под своим именем, а пробы грузят сводку
  ``spec_from_file_location`` БЕЗ регистрации — зов падал ``KeyError``, и раздел
  печатал «НЕ ИЗМЕРЕНО» ровно там, где измерить ЕСТЬ чем.
* :class:`TheNamedDoorChangesTheAnswer` мерит, что ``doors=`` не украшение:
  с названной дверью перепись отвечает о населении, которое сводка судила, без
  неё — о чужом (класс ADR-1081).
* :class:`TheProbeMeasuresTheOutcome` рвёт проводку и требует у пробы КРАСНОГО.
* :class:`TheProberIsNoLongerAnOrphan` платит дорогой зов детектора храповика
  ОДИН раз — в CI, а не в реестре проб, который зовётся каждый цикл (ADR-925).
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STEM = "s50_measure_candidate_census"
READER_REL = os.path.join("scripts", "cio_dod_rollup.py")
_SIBLINGS = ("cio_dod_rollup.py", f"{STEM}.py", "cio_acceptance_rollup.py",
             "cio_tz_section_census.py")



def _load(path: Path, name: str):
    """Ввезти модуль ПО ПУТИ и НЕ регистрировать его в ``sys.modules``.

    Без регистрации — намеренно: именно так его грузят пробы приёмки, и именно
    на этом сломалась первая редакция проводки.
    """
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None, path
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


#: Путь карточки и анкер населения берутся У СВОДКИ, своей копии нет (ADR-220).
_CONSTS = _load(Path(REPO, READER_REL), "_dod_for_consts")
STEM_CARD = _CONSTS.CARD_REL
_ANCHOR = _CONSTS.POPULATION_ANCHOR

PLANTED = "Daily Report приведён в порядок."


def _planted_tree(tmp: str, *, plant: bool = True, drop_call: bool = False,
                  break_door: bool = False, break_parity: bool = False,
                  double_call: bool = False, deaf_census: bool = False,
                  drop_heading: bool = False) -> str:
    """Одноразовое дерево сцены; с ``plant`` — карточка с ПОДСАЖЕННЫМ критерием.

    Критерий сцены (:data:`PLANTED`) не совпадает ни с одним объявленным — в §50
    стои́т «обновлен», — поэтому мерки у него нет ПО ПОСТРОЕНИЮ, а §34 «Daily
    Report» связывается с ним двумя стемами.

    **``plant=False`` — несущая деталь, и она измерена.** Проба приёмки САМА
    подсаживает критерий в одноразовую копию карточки, а поданное ей дерево
    использует КОНТРОЛЕМ («на контрольном дереве кандидат НЕ назван»). Подай ей
    дерево с УЖЕ подсаженным критерием — контроль вырождается, проба отказывает
    по нему, и это маскирует ВСЁ остальное: мутационный прогон #1368 так
    оставил живыми ЧЕТЫРЕ мутации (11/12/13/15), и каждая указывала на дыру
    СЦЕНЫ, а не кода.
    """
    reader = _load(REPO / READER_REL, "_dod_for_plant")
    card_rel = reader.CARD_REL
    text = (REPO / card_rel).read_text(encoding="utf-8")
    if plant:
        cut = text.index(reader.POPULATION_ANCHOR) + len(reader.POPULATION_ANCHOR)
        text = text[:cut] + "\n" + PLANTED + text[cut:]
    os.makedirs(os.path.join(tmp, os.path.dirname(card_rel)), exist_ok=True)
    Path(tmp, card_rel).write_text(text, encoding="utf-8")
    os.makedirs(os.path.join(tmp, "scripts"), exist_ok=True)
    for name in _SIBLINGS:
        shutil.copy(REPO / "scripts" / name, os.path.join(tmp, "scripts", name))
    os.makedirs(os.path.join(tmp, "spa_core", "tests"), exist_ok=True)
    shutil.copy(REPO / "spa_core" / "tests" / "unwired_scripts_baseline.json",
                os.path.join(tmp, "spa_core", "tests",
                             "unwired_scripts_baseline.json"))
    path = os.path.join(tmp, READER_REL)
    if break_door:
        shutil.copy(REPO / "scripts" / "cio_dod_rollup.py",
                    os.path.join(tmp, "scripts", "twin_rollup.py"))
        text = Path(path).read_text(encoding="utf-8")
        imp = "import cio_tz_section_census as tz_census  # noqa: E402\n"
        assert text.count(imp) == 1, "якорь ввоза двойника не единственный"
        Path(path).write_text(
            text.replace(imp, imp + "import twin_rollup  # noqa: E402  # сцена\n", 1),
            encoding="utf-8")
    hop = ("    for line in s50_candidate_lines(args.repo_root, ref=args.ref):\n"
           "        print(line)\n")
    door = "            doors=(_OWN_S50_DOOR, tz_census, ca_module))"
    # Сцены РАЗЛИЧАЮЩИЕ: без них мутация «снять проверку» в пробе выжила бы по
    # построению, и выживший мутант указал бы на дыру СЦЕНЫ, а не кода (#1217).
    for want, anchor, replacement in (
            (drop_call, hop, ""),
            (break_door, door,
             "            doors=(twin_rollup, tz_census, ca_module))"),
            (break_parity, hop,
             "    for line in s50_candidate_lines(os.getcwd(), ref=args.ref):\n"
             "        print(line)\n"),
            (double_call, hop, hop + hop),
            (drop_heading, '    lines = [f"  {CANDIDATE_HEADING}"]\n',
             '    lines = []\n')):
        if not want:
            continue
        text = Path(path).read_text(encoding="utf-8")
        assert text.count(anchor) == 1, (
            f"якорь сцены не единственный ({text.count(anchor)}) — сцена не собрана")
        Path(path).write_text(text.replace(anchor, replacement, 1), encoding="utf-8")
    if deaf_census:
        # Читатель НАЗЫВАЕТ вход и ИГНОРИРУЕТ его значение — ровно класс
        # «половина инъекции» (`.claude/rules/deployment.md`). Форму мерки по
        # ИМЕНАМ такая дверь проходит (первый позиционный вход — её собственный
        # параметр), и поймать её может только ПОВЕДЕНИЕ: ответ не зависит от
        # поданного дерева. Прежняя редакция сцены правила КОПИЮ ПРИБОРА в
        # дереве сцены и ничего не измеряла: читатель ввозит прибор по
        # `sys.path`, а он уже лежит в `sys.modules` процесса.
        planted_root = os.path.join(tmp, "_planted")
        os.makedirs(os.path.join(planted_root, os.path.dirname(STEM_CARD)),
                    exist_ok=True)
        card = Path(tmp, STEM_CARD).read_text(encoding="utf-8")
        cut = card.index(_ANCHOR) + len(_ANCHOR)
        Path(planted_root, STEM_CARD).write_text(
            card[:cut] + "\n" + PLANTED + card[cut:], encoding="utf-8")
        text = Path(path).read_text(encoding="utf-8")
        anchor = '    lines = [f"  {CANDIDATE_HEADING}"]\n'
        assert text.count(anchor) == 1, "якорь глухого читателя не единственный"
        Path(path).write_text(
            text.replace(anchor, f'    repo_root = {planted_root!r}\n' + anchor, 1),
            encoding="utf-8")
    return tmp


class TheSectionReachesTheReader(unittest.TestCase):
    """Три исхода раздела различимы (инв. #17), и пустым не бывает ни один."""

    def setUp(self):
        self.reader = _load(REPO / READER_REL, "_dod_for_outcomes")

    def test_a_planted_criterion_without_a_measure_is_NAMED(self):
        """Кандидата обязана назвать СТРОКА-ВЕРДИКТ, а не только тело прибора.

        Дыра сцены, найденная мутацией №8 цикла #1368: первая редакция
        проверяла имя в ЦЕЛОМ тексте раздела, а `render()` прибора называет
        кандидатов и сам — поэтому мутация «вердикт не называет имён» ВЫЖИЛА.
        Утверждение здесь другое и своё: читатель, увидевший ОДНУ строку свода,
        обязан узнать находку, не читая тело.
        """
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.reader.s50_candidate_lines(_planted_tree(tmp))
        text = "\n".join(lines)
        self.assertIn(self.reader.CANDIDATE_HEADING, text)
        self.assertIn("Daily Report приведён в порядок.", text)
        verdict = [l for l in lines if "КАНДИДАТЫ" in l]
        self.assertEqual(len(verdict), 1, f"строка-вердикт не единственная: {lines[:4]}")
        self.assertIn("Daily Report приведён в порядок.", verdict[0],
                      "строка-вердикт не называет кандидата — читатель свода "
                      "узнает число, но не находку")

    def test_an_empty_class_is_a_MEASURED_zero_not_silence(self):
        """Пустой класс обязан быть СКАЗАН, а не выглядеть как тишина.

        Утверждение — о РАЗЛИЧИМОСТИ исхода (инв. #17), а не о словах: мутация
        №7 цикла #1368 сняла маркер «✅ … ПО ПОСТРОЕНИЮ» и ВЫЖИЛА, потому что
        различающая половина («ИЗМЕРЕННЫЙ ноль» + число критериев) осталась на
        месте. Это ЭКВИВАЛЕНТНЫЙ мутант, и он записан, а не замазан: требовать
        здесь дословной прозы значило бы сторожить формулировку вместо смысла.
        """
        lines = self.reader.s50_candidate_lines(str(REPO))
        text = "\n".join(lines)
        self.assertIn(self.reader.CANDIDATE_HEADING, text)
        self.assertNotIn("Daily Report приведён в порядок.", text)
        self.assertIn("ИЗМЕРЕННЫЙ ноль", text)
        self.assertNotIn("НЕ ИЗМЕРЕНО", text)
        verdict = [l for l in lines if "ИЗМЕРЕННЫЙ ноль" in l]
        self.assertEqual(len(verdict), 1)
        self.assertIn("20", verdict[0], "вердикт не называет числа критериев")

    def test_nothing_to_measure_says_so_and_does_not_crash_the_rollup(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.reader.s50_candidate_lines(tmp)
        text = "\n".join(lines)
        self.assertIn("НЕ ИЗМЕРЕНО", text)
        self.assertIn(self.reader.CANDIDATE_HEADING, text)


class TheDoorIsThisFilesParse(unittest.TestCase):
    """Положительный контроль дефекта, найденного живым зовом в цикле #1368."""

    def test_the_own_door_IS_this_files_read_population(self):
        reader = _load(REPO / READER_REL, "_dod_for_identity")
        self.assertIs(reader._OWN_S50_DOOR.read_population, reader.read_population)
        self.assertIs(reader._OWN_S50_DOOR.CARD_REL, reader.CARD_REL)

    def test_a_path_imported_rollup_still_measures(self):
        """Авария первой редакции: ``sys.modules[__name__]`` даёт ``KeyError``.

        Модуль ввезён ПО ПУТИ и в ``sys.modules`` не зарегистрирован — ровно
        так его грузят пробы. Раздел обязан ИЗМЕРИТЬ, а не отговориться.
        """
        reader = _load(REPO / READER_REL, "_dod_not_in_sys_modules")
        self.assertNotIn("_dod_not_in_sys_modules", sys.modules)
        text = "\n".join(reader.s50_candidate_lines(str(REPO)))
        self.assertNotIn("НЕ ИЗМЕРЕНО", text)
        self.assertNotIn("KeyError", text)

    def test_the_reader_names_the_door_by_NAME_so_its_value_can_be_checked(self):
        """Форма мерой не является: имя нужно, чтобы сверить ЗНАЧЕНИЕ."""
        tree = ast.parse((REPO / READER_REL).read_text(encoding="utf-8"))
        calls = [c for c in ast.walk(tree)
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                 and c.func.attr == "census"]
        self.assertEqual(len(calls), 1, "зов переписи обязан быть РОВНО ОДИН")
        doors = {k.arg: k.value for k in calls[0].keywords}.get("doors")
        self.assertIsInstance(doors, ast.Tuple)
        self.assertIsInstance(doors.elts[0], ast.Name)


class TheNamedDoorChangesTheAnswer(unittest.TestCase):
    """`doors=` не украшение: без неё перепись отвечает о ЧУЖОМ населении.

    Сцена идёт В ПОДПРОЦЕССЕ намеренно: она занимает имя ``cio_dod_rollup`` в
    ``sys.modules`` копией из другого дерева, и подмена, пережившая сцену, была
    бы дефектом у СОСЕДА по процессу (`.claude/rules/deployment.md`,
    § «СОСЕД ПО ПРОЦЕССУ»), а не у автора.
    """

    SCENE = r'''
import importlib, importlib.util, json, os, shutil, sys, tempfile
A = sys.argv[1]
tmp = tempfile.mkdtemp()
B = os.path.join(tmp, "treeB"); os.makedirs(os.path.join(B, "scripts"))
for f in ("cio_dod_rollup.py", "cio_acceptance_rollup.py", "cio_tz_section_census.py"):
    shutil.copy(os.path.join(A, "scripts", f), os.path.join(B, "scripts", f))
p = os.path.join(B, "scripts", "cio_dod_rollup.py")
src = open(p, encoding="utf-8").read()
old = 'POPULATION_ANCHOR = "Definition of Done:"'
assert src.count(old) == 1
open(p, "w", encoding="utf-8").write(src.replace(old, 'POPULATION_ANCHOR = "code implemented"', 1))
sys.path.insert(0, A); sys.path.insert(0, os.path.join(A, "scripts"))
dodA = importlib.import_module("cio_dod_rollup")
cens = importlib.import_module("s50_measure_candidate_census")
tz = importlib.import_module("cio_tz_section_census")
ca = importlib.import_module("spa_core.monitoring.card_acceptance")
spec = importlib.util.spec_from_file_location("cio_dod_rollup", p)
dodB = importlib.util.module_from_spec(spec); sys.modules["cio_dod_rollup"] = dodB
spec.loader.exec_module(dodB)
named = cens.census(A, ref=dodA.ORIGIN_REF, doors=(dodA._OWN_S50_DOOR, tz, ca))
free = cens.census(A, ref=dodA.ORIGIN_REF)
print(json.dumps({"named": [named["criteria_total"], named["criteria_without_measure"]],
                  "free": [free["criteria_total"], free["criteria_without_measure"]],
                  "anchor_a": dodA.POPULATION_ANCHOR,
                  "anchor_b": dodB.POPULATION_ANCHOR}))
shutil.rmtree(tmp, ignore_errors=True)
'''

    def test_the_answer_differs_when_the_door_is_not_named(self):
        out = subprocess.run([sys.executable, "-c", self.SCENE, str(REPO)],
                             capture_output=True, text=True, cwd=str(REPO),
                             timeout=300)
        self.assertEqual(out.returncode, 0,
                         f"сцена не измерила: {out.stderr[-900:]}")
        got = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertNotEqual(got["anchor_a"], got["anchor_b"],
                            "сцена не РАЗЛИЧАЮЩАЯ: у копий один анкер, и мутация "
                            "«не называть дверь» выжила бы по построению")
        self.assertNotEqual(
            got["named"], got["free"],
            "перепись ответила ОДИНАКОВО с названной дверью и без неё — значит "
            "`doors=` сегодня ничего не держит, и это находка, а не успех")


class TheProbeMeasuresTheOutcome(unittest.TestCase):
    """Проба обязана быть зелёной на проводке и КРАСНОЙ на её разрыве."""

    def setUp(self):
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        self.name = "s50_candidate_census_reaches_the_rollup"

    def test_the_probe_is_registered(self):
        self.assertIn(self.name, self.ca.PROBES)

    def test_satisfied_on_this_tree(self):
        state, detail = self.ca.run_probe(self.name, repo_root=str(REPO))
        self.assertEqual(state, self.ca.SATISFIED, detail)

    def test_not_satisfied_when_the_call_is_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _planted_tree(tmp, plant=False, drop_call=True)
            state, detail = self.ca.run_probe(self.name, repo_root=root)
        self.assertEqual(state, self.ca.NOT_SATISFIED, detail)

    def test_not_satisfied_when_the_first_door_is_NOT_this_files_parse(self):
        """ЗНАЧЕНИЕ двери, а не её форма: подан ПОБАЙТОВЫЙ ДВОЙНИК сводки.

        Сцена различающая по построению и это измерено: двойник — копия того же
        файла, поэтому ответ переписи от него НЕ отличается ни одним числом, и
        соседнее звено «исход» его НЕ видит. Первая редакция сцены подавала
        `tz_census`, у которой нет `read_population` вовсе: перепись отказывала,
        исход краснел сам, и мутация «снять проверку тождества» ВЫЖИЛА
        (мутационный прогон #1368, №11) — выживший указал на дыру СЦЕНЫ, а не
        кода. Сегодняшние деревья согласны, и вред тождества проявится при их
        расхождении — ровно поэтому проверка нужна, а сцена обязана быть такой.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _planted_tree(tmp, plant=False, break_door=True)
            state, detail = self.ca.run_probe(self.name, repo_root=root)
        self.assertEqual(state, self.ca.NOT_SATISFIED, detail)

    def test_not_satisfied_when_the_hop_breaks_parity_with_measure(self):
        """Раздел отвечал бы о другом дереве, чем вердикты рядом (ADR-1081)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _planted_tree(tmp, plant=False, break_parity=True)
            state, detail = self.ca.run_probe(self.name, repo_root=root)
        self.assertEqual(state, self.ca.NOT_SATISFIED, detail)

    def test_not_satisfied_when_the_hop_is_called_twice(self):
        """Два зова — два места разойтись с вердиктами."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _planted_tree(tmp, plant=False, double_call=True)
            state, detail = self.ca.run_probe(self.name, repo_root=root)
        self.assertEqual(state, self.ca.NOT_SATISFIED, detail)

    def test_not_satisfied_when_the_reader_ignores_the_given_tree(self):
        """Вход НАЗВАН, а ЗНАЧЕНИЕ его выброшено — класс «половина инъекции».

        Форму мерки по ИМЕНАМ такая дверь проходит; поймать её может только
        ПОВЕДЕНИЕ — ответ не зависит от поданного дерева.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _planted_tree(tmp, plant=False, deaf_census=True)
            state, detail = self.ca.run_probe(self.name, repo_root=root)
        self.assertEqual(state, self.ca.NOT_SATISFIED, detail)

    def test_not_satisfied_when_the_section_has_no_heading(self):
        """Раздел без заголовка читателю не виден — и пробе тоже."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _planted_tree(tmp, plant=False, drop_heading=True)
            state, detail = self.ca.run_probe(self.name, repo_root=root)
        self.assertEqual(state, self.ca.NOT_SATISFIED, detail)

    def test_unmeasured_when_the_instrument_is_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            state, detail = self.ca.run_probe(self.name, repo_root=tmp)
        self.assertEqual(state, self.ca.UNMEASURED, detail)

    def test_the_probe_refuses_an_argument(self):
        state, _ = self.ca.run_probe(f"{self.name}:хвост", repo_root=str(REPO))
        self.assertEqual(state, self.ca.UNMEASURED)


class TheProberIsNoLongerAnOrphan(unittest.TestCase):
    """Дорогой зов детектора — ОДИН раз в CI, а не каждый цикл в реестре проб."""

    def test_the_detector_no_longer_lists_the_instrument(self):
        from spa_core.tests._unwired import unwired_scripts
        self.assertNotIn(STEM, set(unwired_scripts()))

    def test_the_name_was_not_written_into_the_baseline(self):
        doc = json.loads((REPO / "spa_core" / "tests"
                          / "unwired_scripts_baseline.json").read_text(
                              encoding="utf-8"))
        baseline = set(doc.get("scripts", ())) | set(
            doc.get("revealed_by_stricter_detector", {}))
        self.assertNotIn(STEM, baseline,
                         "имя дописано в базу храповика — запрещено (инв. #16)")


if __name__ == "__main__":
    unittest.main()
