#!/usr/bin/env python3
"""Шаг 0a («объявил → доставил?») обязан ДОЙТИ ДО СЕССИИ, а не только существовать.

**Замер 2026-11-29 (цикл #1288, ADR-1142).** `scripts/check_undelivered_work.py`
объявлен ОБЯЗАТЕЛЬНЫМ в `docs/ORCHESTRATOR_PROTOCOL.md` («Шаг 0a … ОБЯЗАТЕЛЬНО, до
выбора задачи»), доставлен, покрыт тестами и отвечает ВЕРНО — а в
`scripts/agent_orchestrator.sh`, то есть в ТЕКСТЕ, который сессия исполняет, не был
назван вовсе. Мест объявления шага цикла два, и по шагу 0a они РАСХОДИЛИСЬ.

Цена в тот день: НЕДОСТАВЛЕННОЙ лежала работа ДВУХ мёртвых сессий сразу —
`cycle-26651` (#1287, мера §50 «Проверена формула Paper APY», 12 файлов) и
`cycle-43938` (#1282, мера §50 «deterministic portfolio optimization»). Шаг 0a называл
обе поимённо и выходил кодом 2; спрашивать его было некому.

**Что здесь проверяется, и почему двумя разными способами.**

* ПЕРЕВОД пары (код, отчёт) в префикс промпта — прямым вызовом
  `scripts/lib/undelivered_prefix.py`. Дёшево и различительно: сцена рвёт РОВНО одно
  звено, требует СВОЮ причину и ЗАПРЕЩАЕТ чужую.
* ПРОВОДКА — прогоном САМОЙ обёртки в песочнице. У сторожа тесты были, падение было в
  том, что его никто не звал: одна снятая точка вызова оставила бы весь перевод
  зелёным (тот же довод, что в `test_owner_order_starvation_wiring`).

**Сердце батареи — `test_a_finding_survives_exit_code_two`.** У шага 0a код 2 («что-то
не измерено») ПЕРЕБИВАЕТ код 1 («есть находки»), и 29.11 он вышел двойкой, НЕСЯ 17
находок. Классификатор, который судит по коду, назвал бы это «НЕ ИЗМЕРЕНО» — то есть
подменил бы найденную потерянную работу третьим исходом. На таком классификаторе этот
тест краснеет.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_LIB = _REPO / "scripts" / "lib" / "undelivered_prefix.py"
_WRAPPER = _REPO / "scripts" / "agent_orchestrator.sh"
_GUARD_REL = "scripts/check_undelivered_work.py"

#: Команда полного отчёта — ЛИТЕРАЛОМ, а не ввозом `up.FULL_REPORT_CMD`.
#: Мутация M15 («команда исчезла из префикса») ВЫЖИЛА на первой редакции батареи ровно
#: потому, что сцена читала проверяемую константу: мутант делал её пустой строкой, и
#: `assertIn("", out)` проходило всегда. Сцена, чей ожидаемый результат вычислен ИЗ
#: предмета проверки, тавтологична — записано, а не замазано.
_FULL_REPORT_CMD_LITERAL = "python3 scripts/check_undelivered_work.py"

#: Порог показа путей — ЛИТЕРАЛОМ, по той же причине (см. `test_truncation_is_named`).
_NAMED_PATHS_LITERAL = 8

sys.path.insert(0, str(_REPO / "scripts" / "lib"))
sys.path.insert(0, str(_REPO / "scripts"))
import undelivered_prefix as up  # noqa: E402  (ввоз из scripts/lib — тот же код, что в обёртке)

from spa_core.tests import _step_0a_sandbox  # noqa: E402
from spa_core.tests._freshness import ts as _ts  # noqa: E402


# ───────────────────────────── отчёты сцен ─────────────────────────────
#: Форма строки находки шага 0a, снятая с настоящего отчёта 29.11.
#:
#: **Отметка времени — ОТНОСИТЕЛЬНАЯ** (`ts(hours_ago=2.1)` — измеренный возраст
#: объявления той сессии), а не литеральная ISO-дата, хотя классификатор поля `ts`
#: не читает вовсе. Приём №2 правила `.claude/rules/deployment.md` (§ «Время в
#: тестах»): рядом с литеральной датой в этом файле стоя́т слова `fresh` и
#: `age_hours` — имена РАЗДЕЛОВ отчёта шага 0a, которые сцена обязана называть
#: дословно, — и храповик замороженных дат верно считает такую пару бомбой. Выйти
#: из класса относительной отметкой дешевле и честнее, чем пометкой-исключением:
#: дата у этой сцены предметом НЕ является, её место — в ADR-1142 и в журнале.
_REAL_FINDING = {
    "session": "cycle-26651", "ts": _ts(hours_ago=2.1),
    "path": "spa_core/analytics/paper_apy_formula_census.py", "state": "absent",
    "detail": "на origin/main файла нет, но он ЛЕЖИТ в: /private/tmp/spa_c1287",
    "session_state": "долгоживущий процесс сессии pid26651 завершился",
}


def _report(**over):
    """Отчёт шага 0a в форме СЕГОДНЯШНЕГО сторожа, а не вчерашнего.

    Разделы `memory_claims` и `pair_accounting` берутся из песочницы ОДНИМ значением
    (`CLEAN_MEMORY_CLAIMS` / `CLEAN_PAIR_ACCOUNTING`),
    а не повторяется здесь: разойдись две копии, «чистый отчёт» у батареи и у проводки
    значил бы РАЗНОЕ, и спорить было бы нечем. Почему раздел обязан быть назван —
    в докстринге самой константы: его отсутствие есть fail-CLOSED «НЕ ИЗМЕРЕНО»
    (ADR-1208), а не чистота, и сцена без него мерила свой возраст.
    """
    doc = {"findings": [], "orphan_registrations": [], "unmeasured": [],
           "sibling_clones": [],
           "memory_claims": dict(_step_0a_sandbox.CLEAN_MEMORY_CLAIMS),
           "pair_accounting": dict(_step_0a_sandbox.CLEAN_PAIR_ACCOUNTING)}
    doc.update(over)
    return doc


def _classify(rc, doc, *, raw=None, path=None):
    """Префикс, который обёртка получит. Зовётся ПОДСТАВЛЯЕМЫЙ CLI, а не функция:
    так проверяется и разбор аргументов, и то, что код возврата классификатора 0."""
    argv = [sys.executable, str(_LIB), "--rc", str(rc)]
    if path is not None:
        argv += ["--report", str(path)]
        payload = ""
    else:
        payload = raw if raw is not None else json.dumps(doc, ensure_ascii=False)
    proc = subprocess.run(argv, input=payload, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, (
        "классификатор вышел НЕнулевым кодом — обёртка прочла бы это как свою поломку "
        f"и промпт остался бы без префикса: rc={proc.returncode} err={proc.stderr[-400:]}")
    return proc.stdout


class TestTheVerdictIsTranslated(unittest.TestCase):
    """Перевод пары (код, отчёт) в префикс. Каждая сцена рвёт РОВНО одно звено."""

    def test_a_finding_is_named_by_path(self):
        out = _classify(1, _report(findings=[_REAL_FINDING]))
        self.assertIn("spa_core/analytics/paper_apy_formula_census.py", out,
                      f"недоставленный путь не назван: {out!r}")
        self.assertIn("НЕДОСТАВЛЕННАЯ РАБОТА", out)
        self.assertIn("cycle-26651", out, "сессия-владелец работы не названа")

    def test_a_finding_survives_exit_code_two(self):
        """СЕРДЦЕ: код 2 перебивает 1, и находка обязана выжить всё равно.

        На классификаторе, судящем по КОДУ, здесь будет «НЕ ИЗМЕРЕНО» вместо
        названного пути — ровно подмена находки третьим исходом.
        """
        out = _classify(2, _report(findings=[_REAL_FINDING],
                                   unmeasured=[{"reason": "дерево снято"}]))
        self.assertIn("spa_core/analytics/paper_apy_formula_census.py", out,
                      f"находка подменена третьим исходом при коде 2: {out!r}")
        self.assertIn("НЕДОСТАВЛЕННАЯ РАБОТА", out)
        self.assertIn("НЕ ИЗМЕРЕНО", out, "второй исход потерян: он тоже обязан быть сказан")

    def test_clean_report_leaves_the_prompt_alone(self):
        self.assertEqual("", _classify(0, _report()),
                         "чистый вердикт засоряет промпт — находка перестанет быть сигналом")

    def test_unmeasured_only_is_not_sold_as_a_finding(self):
        out = _classify(2, _report(unmeasured=[{"reason": "git недоступен"}]))
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertIn("git недоступен", out, "причина не доехала до промпта")
        self.assertNotIn("НЕДОСТАВЛЕННАЯ РАБОТА", out,
                         "«не измерено» выдано за найденную потерянную работу")

    def test_unmeasured_is_never_zero_washed(self):
        """Ноль строк «НЕ ИЗМЕРЕНО» и наличие их — РАЗНЫЕ исходы (инв. #17)."""
        with_rows = _classify(2, _report(findings=[_REAL_FINDING],
                                         unmeasured=[{"reason": "x"}]))
        without = _classify(1, _report(findings=[_REAL_FINDING]))
        self.assertIn("НЕ ИЗМЕРЕНО", with_rows)
        self.assertNotIn("НЕ ИЗМЕРЕНО", without,
                         "пустое «не измерено» напечатано как находка третьего исхода")

    def test_sibling_clone_rows_are_counted_apart(self):
        """Журнал объявлений у каждого клона СВОЙ — складывать числа нельзя."""
        out = _classify(2, _report(
            unmeasured=[{"reason": "своё дерево: путь снят"}],
            sibling_clones=[{"root": "/Users/x/SPA_mirror", "state": "measured",
                             "findings": [], "unmeasured": [{"reason": "у клона: снято"},
                                                             {"reason": "у клона: снято"}]}]))
        self.assertIn("1 в своём дереве", out, f"своё число не названо: {out!r}")
        self.assertIn("2 у чужих", out, f"число чужого клона не названо: {out!r}")

    def test_an_unmeasured_sibling_clone_counts(self):
        out = _classify(2, _report(sibling_clones=[
            {"root": "/Users/x/SPA_mirror", "state": "unmeasured",
             "reason": "журнала нет"}]))
        self.assertIn("НЕ ИЗМЕРЕНО", out)
        self.assertIn("SPA_mirror", out, "нечитаемый клон не назван по имени")

    def test_truncation_is_named(self):
        """Размер сцены — ЛИТЕРАЛ, а не `up.NAMED_PATHS`.

        Сцена, чей размер вычислен ОТ проверяемой константы, тавтологична: подними
        порог вдвое — и `range(N + 5)` по-прежнему даст ровно 5 скрытых путей,
        утверждение останется верным, а предел никто не проверит. Поэтому порог
        сверяется ОТДЕЛЬНЫМ утверждением с объявленным числом.
        """
        self.assertEqual(_NAMED_PATHS_LITERAL, up.NAMED_PATHS,
                         "порог показа путей разошёлся с литералом сцены")
        rows = [dict(_REAL_FINDING, path=f"p{i}.py")
                for i in range(_NAMED_PATHS_LITERAL + 5)]
        out = _classify(1, _report(findings=rows))
        self.assertIn("ещё 5 путь(ей) НЕ ПОКАЗАНО", out,
                      f"усечение списка не названо — молча обрезанный список учит "
                      f"пролистывать раздел: {out!r}")
        self.assertIn(_FULL_REPORT_CMD_LITERAL, out,
                      "команда полного отчёта не названа — читать отчёт нечем")
        self.assertEqual(_FULL_REPORT_CMD_LITERAL, up.FULL_REPORT_CMD,
                         "константа команды разошлась с литералом сцены: сцена, читающая\n                         предмет проверки, тавтологична (мутация M15)")

    def test_non_finding_sections_are_not_sold_as_findings(self):
        """У `nowhere` / `dropped` / `fresh` / `deleted_on_origin` своя названная причина.

        Протащить их в промпт значило бы научить сессию пролистывать раздел целиком —
        ровно тот механизм, которым сторожа глохнут (замер #243: 90 % раздела «НЕ
        ДОСТАВЛЕНО» были именами, не существовавшими нигде).
        """
        out = _classify(1, _report(
            nowhere=[dict(_REAL_FINDING, path="scripts/never_existed.py")],
            dropped=[dict(_REAL_FINDING, path="landing/src/data/site_numbers.json")],
            fresh=[{"session": "cycle-1", "age_hours": 0.2, "files": 1}],
            deleted_on_origin=[dict(_REAL_FINDING, path="__init__.py")]))
        self.assertEqual("", out, f"не-находки выданы за находки: {out!r}")


class TestTheThirdOutcomeIsReachable(unittest.TestCase):
    """«Не измерено» обязано быть ДОСТИЖИМО для самых частых поломок."""

    def test_a_traceback_instead_of_json_is_unmeasured(self):
        out = _classify(1, None, raw="Traceback (most recent call last):\n  File ...\n")
        self.assertIn("НЕ ИЗМЕРЕН", out)
        self.assertIn("Traceback", out, "причина не доехала — сессия не узнает, что сломалось")
        self.assertNotIn("НЕДОСТАВЛЕННАЯ РАБОТА", out,
                         "крах сторожа предъявлен сессии как его находка (урок ADR-347)")

    def test_an_empty_report_is_not_a_clean_verdict(self):
        out = _classify(0, None, raw="")
        self.assertIn("НЕ ИЗМЕРЕН", out,
                      "пустой отчёт прочитан как «всё доставлено» — тот самый fail-OPEN")
        self.assertNotEqual("", out)

    def test_a_missing_report_names_the_path(self):
        out = _classify(127, None, path="/tmp/spa-net-takogo-faila-1288.json")
        self.assertIn("НЕ ИЗМЕРЕН", out)
        self.assertIn("spa-net-takogo-faila-1288.json", out)

    def test_a_non_numeric_exit_code_is_unmeasured(self):
        out = _classify("", _report(findings=[_REAL_FINDING]))
        self.assertIn("НЕ ИЗМЕРЕН", out,
                      "нечисловой код возврата проглочен — классифицировать было нечем")

    def test_a_report_without_the_findings_section_is_unmeasured(self):
        """Отчёт ДРУГОЙ версии шага 0a — это не «находок нет».

        Прод-дерево отстаёт от origin по построению, поэтому перекос версий обязан
        падать в безопасную сторону.
        """
        out = _classify(0, None, raw=json.dumps({"unmeasured": []}))
        self.assertIn("НЕ ИЗМЕРЕН", out, f"отсутствие раздела прочитано как ноль: {out!r}")
        self.assertIn("findings", out, "какого раздела не хватает — не названо")

    def test_a_json_list_is_not_a_report(self):
        out = _classify(0, None, raw="[]")
        self.assertIn("НЕ ИЗМЕРЕН", out)


# ───────────────────────────── проводка ─────────────────────────────

def _sandbox(tmp_path: Path, *, report=None, exit_code=0, guard_body=None,
             install_step_0a=True):
    """Копия обёртки, указывающая на песочницу; возвращает (обёртка, файл промпта)."""
    root = tmp_path / "repo"
    (root / "scripts" / "lib").mkdir(parents=True)
    shutil.copy2(_REPO / "scripts" / "lib" / "starvation_verdict.sh",
                 root / "scripts" / "lib" / "starvation_verdict.sh")
    shutil.copy2(_REPO / "scripts" / "claude_run_with_timeout.py",
                 root / "scripts" / "claude_run_with_timeout.py")
    starve = root / "scripts" / "check_owner_order_starvation.py"
    starve.write_text("print('\\u2705 голодающих приказов не найдено')\n", encoding="utf-8")
    if install_step_0a:
        _step_0a_sandbox.install(root, report=report, exit_code=exit_code,
                                 guard_body=guard_body)
    else:
        # Классификатор всё равно кладём: сцена про ОТСУТСТВИЕ СТОРОЖА, а не про
        # отсутствие классификатора — иначе она не различала бы, чего именно не хватило.
        shutil.copy2(_LIB, root / "scripts" / "lib" / "undelivered_prefix.py")

    prompt_file = tmp_path / "prompt.txt"
    fake = tmp_path / "fake_claude.sh"
    fake.write_text(f"#!/bin/bash\nprintf '%s' \"$2\" > {prompt_file}\nexit 0\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)

    src = _WRAPPER.read_text(encoding="utf-8")
    src = re.sub(r'^REPO_ROOT=.*$', f'REPO_ROOT="{root}"', src, count=1, flags=re.M)
    src = re.sub(r'^PYTHON=.*$', f'PYTHON="{sys.executable}"', src, count=1, flags=re.M)
    src = re.sub(r'^CLAUDE_BIN=.*$', f'CLAUDE_BIN="{fake}"', src, count=1, flags=re.M)
    w = tmp_path / "wrapper.sh"
    w.write_text(src, encoding="utf-8")
    w.chmod(w.stat().st_mode | stat.S_IEXEC)
    return w, prompt_file


def _run_wrapper(wrapper: Path, tmp_path: Path):
    env = dict(os.environ)
    env["SPA_ORCHESTRATOR_ARMED"] = "1"
    env["SPA_ORCHESTRATOR_LOG_SUFFIX"] = "_test_step0a_" + tmp_path.name
    return subprocess.run(["/bin/bash", str(wrapper)], env=env,
                          capture_output=True, text=True, timeout=300)


class TestTheWiringIsDeclared(unittest.TestCase):
    """Статически: обёртка НАЗЫВАЕТ шаг 0a, и префикс попадает в промпт."""

    def setUp(self):
        self.src = _WRAPPER.read_text(encoding="utf-8")

    def test_the_wrapper_names_the_guard_and_the_classifier(self):
        self.assertIn(_GUARD_REL, self.src,
                      "обёртка не называет шаг 0a — класс ADR-1142 вернулся")
        self.assertIn("scripts/lib/undelivered_prefix.py", self.src,
                      "обёртка не называет классификатор вердикта шага 0a")

    def test_the_prefix_is_interpolated_into_the_prompt(self):
        """Строка в логе до сессии не доходит — цикл в лог не смотрит."""
        m = re.search(r'^PROMPT="(.*)$', self.src, re.M)
        self.assertIsNotNone(m, "строка сборки промпта не найдена")
        self.assertIn("${UNDELIVERED_PREFIX}", m.group(1),
                      "префикс шага 0a в промпт не подставлен — вердикт до сессии не дойдёт")

    def test_the_starvation_prefix_still_comes_first(self):
        """Шаг 0a-ГОЛОД объявлен «исполняется ПЕРВЫМ» — порядок префиксов это держит."""
        m = re.search(r'^PROMPT="(.*)$', self.src, re.M)
        self.assertIsNotNone(m, "строка сборки промпта не найдена")
        head = m.group(1)
        self.assertIn("${STARVE_PREFIX}", head, "префикс голодания из промпта исчез")
        self.assertIn("${UNDELIVERED_PREFIX}", head, "префикс шага 0a в промпт не подставлен")
        self.assertLess(head.index("${STARVE_PREFIX}"), head.index("${UNDELIVERED_PREFIX}"),
                        "префикс шага 0a встал ПЕРЕД голоданием — порядок приказа нарушен")

    def test_the_mktemp_template_survives_gnu_coreutils(self):
        """`mktemp -t name` без X'ов на GNU — отказ, путь пуст, префикс исчезает молча.

        CI идёт на `ubuntu-latest`, то есть именно на GNU coreutils.
        """
        m = re.search(r'^UNDELIVERED_JSON="\$\(mktemp ([^)]*)\)"', self.src, re.M)
        self.assertIsNotNone(m, "строка mktemp шага 0a не найдена")
        self.assertIn("XXX", m.group(1),
                      f"шаблон mktemp без XXX — на GNU даст отказ: {m.group(1)!r}")

    def test_both_declaration_places_name_step_0a(self):
        """Класс ADR-1142 сам: документ и ПРОМПТ обязаны называть шаг 0a ОБА."""
        from delivery_tree_input_census import declared_steps, DECLARATION_PLACES
        places = declared_steps(_REPO).get(_GUARD_REL, [])
        for p in DECLARATION_PLACES:
            self.assertIn(p, places,
                          f"шаг 0a не назван в {p}: места объявления разошлись — "
                          f"ровно предмет ADR-1142")


class TestTheVerdictReachesTheSession(unittest.TestCase):
    """Прогон САМОЙ обёртки: вердикт шага 0a обязан оказаться в промпте."""

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory(prefix="spa_c1288_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _prompt(self, **kw) -> str:
        w, pf = _sandbox(self.tmp, **kw)
        proc = _run_wrapper(w, self.tmp)
        self.assertTrue(pf.exists(),
                        f"обёртка не дошла до сессии: rc={proc.returncode} "
                        f"out={proc.stdout[-600:]} err={proc.stderr[-600:]}")
        return pf.read_text(encoding="utf-8")

    def test_a_finding_reaches_the_prompt(self):
        prompt = self._prompt(report=_step_0a_sandbox.FINDING_REPORT, exit_code=1)
        self.assertIn("spa_core/analytics/paper_apy_formula_census.py", prompt,
                      "находка шага 0a до сессии НЕ дошла — предмет ADR-1142")
        self.assertIn("НЕДОСТАВЛЕННАЯ РАБОТА", prompt)

    def test_a_clean_verdict_does_not_pollute_the_prompt(self):
        prompt = self._prompt(report=_step_0a_sandbox.CLEAN_REPORT, exit_code=0)
        self.assertTrue(prompt.startswith("Ты — оркестратор SPA"),
                        f"чистый вердикт шага 0a засорил промпт: {prompt[:300]!r}")

    def test_a_missing_guard_is_named_unmeasured_not_silence(self):
        prompt = self._prompt(install_step_0a=False)
        self.assertIn("ШАГ 0a НЕ ИЗМЕРЕН", prompt,
                      "сторожа нет, а промпт молчит — молчание читается как "
                      "«всё доставлено»")
        self.assertIn(_GUARD_REL.split("/")[-1], prompt, "чего не хватило — не названо")

    def test_a_crashed_guard_is_not_sold_as_a_finding(self):
        """Урок ADR-347, применённый к шагу 0a: крах сторожа ≠ его вердикт."""
        crash = ("#!/usr/bin/env python3\n"
                 "import sys\n"
                 "print('Traceback (most recent call last):', file=sys.stderr)\n"
                 "print(\"ModuleNotFoundError: No module named 'spa_core'\", file=sys.stderr)\n"
                 "sys.exit(1)\n")
        prompt = self._prompt(guard_body=crash)
        self.assertIn("ШАГ 0a НЕ ИЗМЕРЕН", prompt)
        self.assertNotIn("НЕДОСТАВЛЕННАЯ РАБОТА", prompt,
                         "крах сторожа предъявлен сессии как найденная потерянная работа")


if __name__ == "__main__":
    unittest.main()
