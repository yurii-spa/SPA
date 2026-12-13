"""Сторож переписи «гейт доставки по оси КОДА ОТКАЗА» (ADR-1251).

Каждая проверка здесь — положительный контроль: она воспроизводит либо настоящую
находку замера 2026-12-12, либо дефект МЕРКИ, найденный на самом приборе в цикле
#1419. Проверка, никогда не видевшая настоящей поломки, — украшение
(`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»).

Два дефекта меры, найденные ПРИБОРОМ НА СЕБЕ и закреплённые ниже:

1. **Коды возврата batch-CLI не разрешались**, потому что он ввозит их не
   `from X import`, а присваиванием атрибута динамически загруженного модуля
   (`BYTES_DRIFT_EXIT = _root_push.BYTES_DRIFT_EXIT`). Первая редакция прибора
   ответила «НЕ ИЗМЕРЕНО» о **32 площадках из 37** — честно по своей мерке и мимо
   по предмету: ровно тот класс, против которого написана вся перепись.
2. **`try`-тело batch-CLI не называло ни одной функции**, потому что гейты
   ввезены той же формой: `except ToolchainMismatch` разрешался в «кто отказал,
   НЕ ИЗМЕРЕНО».

`FROZEN-DATE-OK: no-clock — у переписи нет понятия свежести: она разбирает AST
байтов и ни одного вопроса о времени не задаёт.`
"""

from __future__ import annotations

import ast
import sys
import textwrap
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import delivery_gate_exit_code_census as cen  # noqa: E402
import delivery_door_probe_census as name_axis  # noqa: E402


# ─────────────────────────── сцены ────────────────────────────────────────────

REGISTRY_SRC = '''
"""Одноразовый реестр проб."""


def probe_names_the_gate(workspace=None):
    return {"satisfied": True, "why": enforce_delivery_thing.__name__}


def probe_raises_the_cli(workspace=None):
    import subprocess
    subprocess.run(["python3", "push_to_github.py", "--dry-run"])
    return {"satisfied": True}


PROBES = {
    "gate_is_named": probe_names_the_gate,
    "cli_is_raised": probe_raises_the_cli,
}
'''

PUSHER_SRC = '''
"""Одноразовый пушер: по одному гейту каждой формы разрешения."""
import sys

THING_EXIT = 31
OUTSIDE_EXIT = 32
VERDICT_EXIT = 33


class ThingRefused(Exception):
    pass


class OutsideRefused(Exception):
    pass


def enforce_delivery_thing(files):
    raise ThingRefused("нет")


def enforce_outside_the_family(files):
    raise OutsideRefused("нет")


def verdict_of_something(files):
    return {"kind": "refused"}


def main(argv=None):
    files = []
    try:
        enforce_delivery_thing(files)
    except ThingRefused:
        sys.exit(THING_EXIT)
    try:
        enforce_outside_the_family(files)
    except OutsideRefused:
        sys.exit(OUTSIDE_EXIT)
    v = verdict_of_something(files)
    if v["kind"] == "refused":
        sys.exit(VERDICT_EXIT)
    sys.exit(0)
'''


def _scene_plain(tmp: Path) -> Path:
    """Дерево с ОДНИМ пушером: три гейта, три формы разрешения."""
    (tmp / "push_to_github.py").write_text(PUSHER_SRC, encoding="utf-8")
    reg = tmp / "spa_core" / "monitoring"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / "card_acceptance.py").write_text(REGISTRY_SRC, encoding="utf-8")
    return tmp


def _scene_with_attribute_import(tmp: Path) -> Path:
    """Дерево, где ВТОРОЙ CLI ввозит гейты и коды ТРЕТЬЕЙ формой.

    Это дословная форма настоящего `push_to_github_batch.py`, и именно она была
    невидима первой редакции прибора.
    """
    _scene_plain(tmp)
    batch = textwrap.dedent('''
        """Одноразовый batch-CLI: реализация ОДНА, ввезена по ФАЙЛУ."""
        import sys
        import importlib.util as _ilu
        from pathlib import Path

        _spec = _ilu.spec_from_file_location(
            "_root", Path(__file__).resolve().parent / "push_to_github.py")
        _root_push = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_root_push)

        enforce_delivery_thing = _root_push.enforce_delivery_thing
        ThingRefused = _root_push.ThingRefused
        THING_EXIT = _root_push.THING_EXIT


        def main(argv=None):
            try:
                enforce_delivery_thing([])
            except ThingRefused:
                sys.exit(THING_EXIT)
            sys.exit(0)
        ''').lstrip()
    (tmp / "push_to_github_batch.py").write_text(batch, encoding="utf-8")
    return tmp


def _census(tmp: Path, clis, **kw):
    return cen.census(tmp, clis, "spa_core/monitoring/card_acceptance.py",
                      kw.pop("non_gate_codes", cen.DEFAULT_NON_GATE_CODES),
                      kw.pop("hops", 1),
                      kw.pop("prefixes", ("enforce_delivery_",)))


# ─────────────────────────── ось: что вообще считается гейтом ─────────────────

class ExitCodeAxisFindsEveryForm(unittest.TestCase):
    """Три формы разрешения отказавшего — и ни одна не теряется."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="c1419_scene_"))
        _scene_plain(self.tmp)

    def test_all_three_resolution_forms_name_their_gate(self):
        res = _census(self.tmp, ["push_to_github.py"])
        named = {r["gate"]: r for r in res["gates"]}
        self.assertIn("enforce_delivery_thing", named, "форма A (except) не разрешена")
        self.assertIn("enforce_outside_the_family", named,
                      "форма A у гейта ВНЕ семьи имён не разрешена")
        self.assertIn("verdict_of_something", named,
                      "форма B (if по значению от зова) не разрешена")
        self.assertEqual([], res["unmeasured_sites"],
                         "на разрешимой сцене НЕ ИЗМЕРЕНО быть не должно")

    def test_the_name_axis_is_blind_to_the_gate_outside_the_family(self):
        """НАСТОЯЩАЯ находка замера, в миниатюре: гейт есть, имя не той семьи."""
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertIn("enforce_outside_the_family", res["blind_to_name_axis"])
        self.assertIn("verdict_of_something", res["blind_to_name_axis"])
        self.assertNotIn("enforce_delivery_thing", res["blind_to_name_axis"],
                         "дверь СВОЕЙ семьи находкой быть не может")
        self.assertEqual(cen.EXIT_FINDINGS, cen.verdict_exit_code(res))

    def test_a_non_gate_code_stays_in_the_output_as_its_own_kind(self):
        """Площадка успеха не выбрасывается молча: род НАЗВАН."""
        res = _census(self.tmp, ["push_to_github.py"])
        kinds = {s["role"] for s in res["sites"]}
        self.assertIn("not_a_gate", kinds,
                      "код 0 обязан остаться в выдаче родом `not_a_gate` — молча "
                      "выброшенная площадка неотличима от неразобранной")
        self.assertTrue(all(s["detail"] for s in res["sites"]
                            if s["role"] == "not_a_gate"),
                        "у площадки, объявленной НЕ гейтом, обязана быть ПРИЧИНА")

    def test_widening_the_declared_non_gate_codes_moves_a_gate_out(self):
        """Коды «не гейт» — ВХОД: расширение меняет знаменатель, и это видно."""
        wide = _census(self.tmp, ["push_to_github.py"],
                       non_gate_codes=(0, 1, 2, 31))
        self.assertNotIn("enforce_delivery_thing",
                         [r["gate"] for r in wide["gates"]])
        narrow = _census(self.tmp, ["push_to_github.py"])
        self.assertIn("enforce_delivery_thing",
                      [r["gate"] for r in narrow["gates"]])


# ─────────────────── дефект меры №1: третья форма ввоза ──────────────────────

class ImportedGatesAndCodesResolve(unittest.TestCase):
    """Дефект, который прибор нашёл НА СЕБЕ: ввоз атрибутом модуля."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="c1419_attr_"))
        _scene_with_attribute_import(self.tmp)

    def test_the_batch_cli_resolves_its_imported_code_and_gate(self):
        res = _census(self.tmp, ["push_to_github.py", "push_to_github_batch.py"])
        self.assertEqual([], res["unmeasured_sites"],
                         "коды и гейты, ввезённые атрибутом модуля, обязаны "
                         "разрешаться: иначе второй CLI выглядит дверью без гейтов")
        batch = [s for s in res["sites"] if s["cli"] == "push_to_github_batch.py"]
        self.assertTrue(batch, "площадки второго CLI не найдены вовсе")
        gate_sites = [s for s in batch if s["role"] == "gate"]
        self.assertTrue(gate_sites, "ни одна площадка второго CLI не разрешилась")
        self.assertEqual({"enforce_delivery_thing"},
                         {s["gate"] for s in gate_sites})
        self.assertEqual({31}, {s["code"] for s in gate_sites},
                         "код возврата ввезённой константы прочитан неверно")

    def test_a_renamed_import_resolves_to_the_origin_name(self):
        """`local = mod.other` разрешается по имени В ИСТОЧНИКЕ, не по локальному."""
        batch = self.tmp / "push_to_github_batch.py"
        src = batch.read_text(encoding="utf-8")
        src = src.replace("THING_EXIT = _root_push.THING_EXIT",
                          "LOCAL_EXIT = _root_push.THING_EXIT")
        src = src.replace("sys.exit(THING_EXIT)", "sys.exit(LOCAL_EXIT)")
        batch.write_text(src, encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py", "push_to_github_batch.py"])
        self.assertEqual([], res["unmeasured_sites"],
                         "переименование при ввозе обязано разрешаться по имени "
                         "в ИСТОЧНИКЕ, а не по локальному")

    def test_an_unreadable_imported_source_is_unmeasured_not_silence(self):
        (self.tmp / "push_to_github.py").write_text("def main(:\n", encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py", "push_to_github_batch.py"])
        self.assertEqual(cen.EXIT_UNMEASURED, cen.verdict_exit_code(res))
        self.assertTrue(res["unmeasured"], "нечитаемый вход обязан быть НАЗВАН")

    def test_a_broken_import_is_named_even_when_every_site_resolves(self):
        """Нечитаемый ВВЕЗЁННЫЙ модуль называется САМ, а не через свой CLI.

        Дыра сцены, найденная мутацией M03: в сцене выше ломался тот же файл,
        который ОДНОВРЕМЕННО стои́т в списке CLI, поэтому «НЕ ИЗМЕРЕНО» приходило
        от разбора CLI, а не от ввоза, и мутация «проглотить причину ввоза»
        ВЫЖИВАЛА. Здесь ломается модуль, которого в списке CLI НЕТ, а все
        площадки отказа разрешаются — значит назвать его может ТОЛЬКО ветка ввоза.
        """
        (self.tmp / "side_module.py").write_text("def broken(:\n", encoding="utf-8")
        cli = textwrap.dedent('''
            """CLI, который ввозит из СЛОМАННОГО модуля, но сам цел."""
            import sys
            import importlib.util as _ilu
            from pathlib import Path

            _spec = _ilu.spec_from_file_location(
                "_side", Path(__file__).resolve().parent / "side_module.py")
            _side = _ilu.module_from_spec(_spec)
            _spec.loader.exec_module(_side)

            helper = _side.broken


            class LocalRefused(Exception):
                pass


            def enforce_delivery_local(files):
                raise LocalRefused("нет")


            def main(argv=None):
                try:
                    enforce_delivery_local([])
                except LocalRefused:
                    sys.exit(41)
                sys.exit(0)
            ''').lstrip()
        (self.tmp / "push_to_github_side.py").write_text(cli, encoding="utf-8")
        res = _census(self.tmp, ["push_to_github_side.py"])
        self.assertEqual([], res["unmeasured_sites"],
                         "все площадки этой сцены разрешимы — значит причина "
                         "может прийти ТОЛЬКО от ввоза")
        self.assertTrue(any("ввозит из" in w for w in res["unmeasured"]),
                        "нечитаемый ввезённый модуль проглочен: «не прочитали» "
                        "стало неотличимо от «там ничего нет»")
        self.assertEqual(cen.EXIT_UNMEASURED, cen.verdict_exit_code(res))


# ─────────────────── третий исход и его отличимость ──────────────────────────

class ThirdOutcomeIsDistinguishable(unittest.TestCase):

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="c1419_third_"))
        _scene_plain(self.tmp)

    def test_an_unresolvable_site_is_unmeasured_with_a_named_reason(self):
        pusher = self.tmp / "push_to_github.py"
        src = pusher.read_text(encoding="utf-8")
        # Площадка отказа вне `except` и вне `if` по значению от зова.
        src = src.replace("    sys.exit(0)\n",
                          "    if len(files) > 99:\n        sys.exit(34)\n"
                          "    sys.exit(0)\n")
        pusher.write_text(src, encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertEqual(cen.EXIT_UNMEASURED, cen.verdict_exit_code(res),
                         "НЕ ИЗМЕРЕНО обязано быть СИЛЬНЕЕ находки")
        unm = res["unmeasured_sites"]
        self.assertTrue(unm)
        self.assertTrue(all(s["detail"] for s in unm),
                        "у каждого НЕ ИЗМЕРЕНО обязана быть НАЗВАННАЯ причина")

    def test_an_unresolvable_exit_code_name_is_unmeasured_with_its_reason(self):
        """Имя кода, которого нет НИГДЕ, — третий исход, а не выброшенная площадка.

        Дыра сцены, найденная мутацией M05: соседняя сцена подаёт код ЛИТЕРАЛОМ,
        поэтому ветка «имя не разрешилось» ею не проходится вовсе, и мутация
        «выбросить такую площадку молча» ВЫЖИВАЛА. Разные причины НЕ ИЗМЕРЕНО
        требуют разных сцен — третий исход, слитый с соседним, иглой по РОДУ не
        ловится, спрашивать надо ПРИЧИНУ.
        """
        pusher = self.tmp / "push_to_github.py"
        src = pusher.read_text(encoding="utf-8")
        src = src.replace("        sys.exit(THING_EXIT)\n",
                          "        sys.exit(NOWHERE_DECLARED_EXIT)\n")
        pusher.write_text(src, encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertEqual(cen.EXIT_UNMEASURED, cen.verdict_exit_code(res))
        reasons = [s["detail"] for s in res["unmeasured_sites"]]
        self.assertTrue(any("код возврата не прочитан" in r for r in reasons),
                        f"причина НЕ ИЗМЕРЕНО не названа или подменена: {reasons}")
        self.assertTrue(any("NOWHERE_DECLARED_EXIT" in r for r in reasons),
                        "в причине не назван САМ нерешённый код — читатель не "
                        "узнает, какую площадку перемерять")

    def test_a_missing_main_is_unmeasured_not_an_empty_surface(self):
        (self.tmp / "push_to_github.py").write_text("x = 1\n", encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertEqual(cen.EXIT_UNMEASURED, cen.verdict_exit_code(res))
        self.assertTrue(any("main" in w for w in res["unmeasured"]))

    def test_an_unreadable_registry_is_unmeasured_not_every_gate_unprobed(self):
        """Нечитаемый реестр НЕ делает предметом ВСЕ гейты (fail-CLOSED)."""
        (self.tmp / "spa_core" / "monitoring" / "card_acceptance.py").write_text(
            "PROBES = not_a_dict\n", encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertEqual(cen.EXIT_UNMEASURED, cen.verdict_exit_code(res))
        self.assertTrue(res["unmeasured"])

    def test_a_container_holding_a_call_is_not_a_binding(self):
        """Контейнер привязкой НЕ является — дословно урок `_injected_clock`.

        `d = {"k": verdict_of_something(f)}` рядом с `if d:` означает, что
        значение теста НЕ ПРОИСХОДИТ от зова: оно лежит рядом с ним. Считать
        такую форму привязкой значило бы назвать отказавшего по соседству, то
        есть выдать догадку за разрешение.
        """
        pusher = self.tmp / "push_to_github.py"
        src = pusher.read_text(encoding="utf-8")
        src = src.replace(
            '    v = verdict_of_something(files)\n'
            '    if v["kind"] == "refused":\n'
            '        sys.exit(VERDICT_EXIT)\n',
            '    d = {"k": verdict_of_something(files)}\n'
            '    if d:\n'
            '        sys.exit(VERDICT_EXIT)\n')
        pusher.write_text(src, encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertNotIn("verdict_of_something",
                         [r["gate"] for r in res["gates"]],
                         "контейнер зачтён за привязку: отказавший НАЗВАН по "
                         "соседству, а не разрешён")
        self.assertEqual(cen.EXIT_UNMEASURED, cen.verdict_exit_code(res),
                         "неразрешённая площадка обязана дать НЕ ИЗМЕРЕНО")

    def test_a_cli_wide_probe_does_not_become_a_finding(self):
        """Проба поднимает путь CLI ⇒ ТРЕТИЙ исход, а не завышенная находка."""
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertEqual([], res["subject"],
                         "на сцене, где проба поднимает путь CLI, ПРЕДМЕТ обязан "
                         "быть пуст: иначе находка ЗАВЫШЕНА (ось ADR-1242)")
        self.assertTrue(res["cli_wide"], "третий исход потерян")

    def test_without_any_cli_raising_probe_the_gate_becomes_the_subject(self):
        """Обратная половина: нет ни одной поднимающей пробы ⇒ ПРЕДМЕТ непуст."""
        reg = self.tmp / "spa_core" / "monitoring" / "card_acceptance.py"
        src = reg.read_text(encoding="utf-8")
        src = src.replace('"push_to_github.py", "--dry-run"', '"true"')
        reg.write_text(src, encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertIn("enforce_outside_the_family", res["subject"])
        self.assertEqual(cen.EXIT_FINDINGS, cen.verdict_exit_code(res))


# ─────────────────── единственная дверь разбора реестра ──────────────────────

class RegistryDoorIsImportedNotCopied(unittest.TestCase):
    """Разбор реестра ввезён из переписи ADR-1245, а не скопирован."""

    def test_the_registry_door_is_the_very_same_object(self):
        # «Та же ли реализация» отвечает ТОЛЬКО `is`: сверка имён
        # (`__qualname__`) пережила бы мутанта со своей `def` того же имени.
        self.assertIs(cen.registry_probes, name_axis.registry_probes)
        self.assertIs(cen.probe_reach, name_axis.probe_reach)
        self.assertIs(cen.door_surface, name_axis.door_surface)

    def test_the_census_has_no_private_registry_parser(self):
        """Своего разбора `PROBES` у переписи нет — меряется AST, не подстрокой."""
        src = (SCRIPTS / "delivery_gate_exit_code_census.py").read_text(
            encoding="utf-8")
        tree = ast.parse(src)
        own = {n.name for n in tree.body
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertNotIn("registry_probes", own,
                         "своя копия разбора реестра = перепись пускает через себя "
                         "ровно те гейты, из-за которых понадобилась")
        self.assertNotIn("probe_reach", own)
        literals = {n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertNotIn("PROBES", literals,
                         "имя реестра обязано приходить из ввезённой двери, а не "
                         "жить второй копией в литерале")


# ───────── УПОМИНАНИЕ имени — не покрытие (ADR-1257) ─────────────────────────

OUTSIDE_GUARD_SRC = '''
"""Одноразовый пушер с ВНЕШНИМ гейтом: отказ приходит кодом подпроцесса."""
import os
import subprocess
import sys

OUTSIDE_GUARD_EXIT = 34


def main(argv=None):
    _guard = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "scripts", "outside_guard.py")
    _rc = subprocess.run([sys.executable, _guard, "--files"]).returncode
    if _rc != 0:
        sys.exit(OUTSIDE_GUARD_EXIT)
    sys.exit(0)
'''

#: Проба, которая ТОЛЬКО УПОМИНАЕТ имя внешнего гейта строкой — дословная форма
#: настоящей находки 2026-12-12: имя лежит в МУТАЦИОННОЙ СПЕЦИФИКАЦИИ прибора
#: покрытия, а не в замере поведения гейта.
MENTIONING_REGISTRY_SRC = '''
"""Одноразовый реестр: одна проба поднимает CLI, вторая лишь УПОМИНАЕТ гейт."""


def probe_raises_the_cli(workspace=None):
    import subprocess
    subprocess.run(["python3", "push_to_github.py", "--dry-run"])
    return {"satisfied": True}


def probe_only_mentions_the_outside_guard(workspace=None):
    spec = {"outside_guard.py": ("scripts/outside_guard.py",
                                 "if report:", "if True:")}
    return {"satisfied": True, "spec": sorted(spec)}


PROBES = {
    "cli_is_raised": probe_raises_the_cli,
    "guard_is_only_mentioned": probe_only_mentions_the_outside_guard,
}
'''


def _scene_external_gate(tmp: Path, *, mention: bool) -> Path:
    """Дерево с ВНЕШНИМ гейтом и реестром, который его УПОМИНАЕТ (или нет)."""
    (tmp / "push_to_github.py").write_text(OUTSIDE_GUARD_SRC, encoding="utf-8")
    reg = tmp / "spa_core" / "monitoring"
    reg.mkdir(parents=True, exist_ok=True)
    src = MENTIONING_REGISTRY_SRC
    if not mention:
        # Обратная половина: ТОТ ЖЕ реестр без единого упоминания имени гейта.
        src = src.replace('"outside_guard.py": ("scripts/outside_guard.py",',
                          '"nothing_at_all": ("scripts/nothing_at_all.py",')
    (reg / "card_acceptance.py").write_text(src, encoding="utf-8")
    return tmp


class AMentionIsNotCoverage(unittest.TestCase):
    """Положительный контроль настоящей находки 2026-12-12 (ADR-1257).

    Перепись ПОВЫШАЛА ТРЕТИЙ РОД улики («имя УПОМЯНУТО литералом») до
    `НАЗВАН пробой` — но ТОЛЬКО у ВНЕШНЕГО гейта. Собственная докстрина
    детектора (`_cli_literals`) объявляет свою грубость безопасной ровно
    потому, что «лишнее совпадение уводит дверь в НЕ ИЗМЕРЕНО»; у внешнего
    гейта это повышение разворачивало ошибку в сторону «ЧИСТО».

    Цена на живых байтах: внешний owner-gate сайта — предмет №2 границы
    ADR-285 — читался покрытым, потому что цикл #1425 взял его в МУТАЦИОННУЮ
    СПЕЦИФИКАЦИЮ прибора покрытия. Прибор обелил свой же предмет.
    """

    def setUp(self):
        import shutil
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="adr1257_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _res(self, *, mention: bool):
        _scene_external_gate(self.tmp, mention=mention)
        return _census(self.tmp, ["push_to_github.py"])

    def _row(self, res):
        return next(r for r in res["gates"] if r["gate"] == "outside_guard.py")

    def test_a_literal_mention_is_its_own_kind_and_not_coverage(self):
        res = self._res(mention=True)
        row = self._row(res)
        self.assertEqual(cen.LITERAL_ONLY, row["verdict"],
                         "упоминание имени зачтено за покрытие: грубый детектор "
                         "ТРЕТЬЕГО РОДА снова ошибается в сторону «ЧИСТО»")
        self.assertEqual([], row["probes"],
                         "у рода «лишь упомянуто» не может быть НАЗЫВАЮЩЕЙ пробы")
        self.assertEqual(["guard_is_only_mentioned"], row["mentions"],
                         "упомянувшая проба обязана быть НАЗВАНА — иначе читатель "
                         "не узнает, откуда взялась улика")
        self.assertIn("outside_guard.py", res["named_by_literal_only"])

    def test_the_mentioned_gate_stays_in_the_fork_for_the_mutation_prober(self):
        """Вилка отдаётся прибору ОДНИМ перечнем: своя копия разошлась бы."""
        res = self._res(mention=True)
        self.assertIn("outside_guard.py", res["cli_wide"],
                      "дверь выпала из вилки: мутационному прибору (ADR-1246) "
                      "её больше не предъявят, и предмет станет невидим")
        self.assertEqual([], res["subject"],
                         "вилка — не находка: путь CLI проба поднимает")

    def test_without_the_mention_the_same_gate_is_cli_wide(self):
        """ОБРАТНАЯ половина: роды РАЗЛИЧИМЫ, а не слиты в один.

        Слей их — и починка «улику перестали считать покрытием» читалась бы
        как нерешённая, а находка утонула бы среди обычных вилочных дверей.
        """
        res = self._res(mention=False)
        row = self._row(res)
        self.assertEqual(cen.CLI_WIDE, row["verdict"])
        self.assertEqual([], row["mentions"])
        self.assertEqual([], res["named_by_literal_only"])
        self.assertIn("outside_guard.py", res["cli_wide"])

    def test_a_mention_alone_does_not_collapse_the_subject(self):
        """Нет поднимающей пробы ⇒ ПРЕДМЕТ, и упоминание его не снимает.

        Вилку схлопывает мутация по пути `main()`; нечего поднимать — нечего и
        мерить, поэтому упоминание имени обязано остаться бессильным.
        """
        _scene_external_gate(self.tmp, mention=True)
        reg = self.tmp / "spa_core" / "monitoring" / "card_acceptance.py"
        reg.write_text(reg.read_text(encoding="utf-8").replace(
            '"push_to_github.py", "--dry-run"', '"true"'), encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        self.assertIn("outside_guard.py", res["subject"])
        self.assertEqual([], res["named_by_literal_only"])

    def test_the_report_names_the_source_of_the_evidence(self):
        """Читатель обязан увидеть РОД и ИСТОЧНИК улики, а не галочку.

        Вердикт, не доехавший до печати, — тот же молчащий сторож: 12.12 строка
        отчёта несла `✅ … ← проба …`, и именно её читал цикл.
        """
        res = self._res(mention=True)
        text = cen.render(res)
        line = next(ln for ln in text.splitlines()
                    if "outside_guard.py" in ln and "код" in ln)
        self.assertNotIn("✅", line,
                         "внешний гейт напечатан покрытым — читатель снова "
                         "прочтёт галочку вместо вилки")
        self.assertIn("guard_is_only_mentioned", line,
                      "упомянувшая проба не НАЗВАНА в отчёте: улика без "
                      "источника неотличима от замера поведения")
        self.assertIn("УПОМЯНУТО", line)

    def test_the_same_evidence_on_an_internal_door_was_never_coverage(self):
        """Асимметрия, из которой родился дефект, ИЗМЕРЕНА и снята.

        У ВНУТРЕННЕЙ двери литеральное упоминание её имени никогда не давало
        `НАЗВАН` — оно давало вилку. Теперь у внешнего гейта тот же род улики
        даёт тот же род вердикта.
        """
        _scene_plain(self.tmp)
        reg = self.tmp / "spa_core" / "monitoring" / "card_acceptance.py"
        src = reg.read_text(encoding="utf-8").replace(
            'return {"satisfied": True, "why": enforce_delivery_thing.__name__}',
            'return {"satisfied": True, "why": "enforce_outside_the_family"}')
        reg.write_text(src, encoding="utf-8")
        res = _census(self.tmp, ["push_to_github.py"])
        row = next(r for r in res["gates"]
                   if r["gate"] == "enforce_outside_the_family")
        self.assertEqual(cen.CLI_WIDE, row["verdict"])
        self.assertIn("enforce_outside_the_family", res["cli_wide"])


# ─────────────────── живое дерево: находка воспроизводится ───────────────────


#: Сцена ADR-1258: имя внешнего гейта приходит СИЛЬНОЙ формой улики —
#: строковой константой АРГУМЕНТОМ ЗОВА (`_named_targets` принимает именно её,
#: как измеренную форму `getattr(mod, "<дверь>")`). У гейта-ФУНКЦИИ это
#: законное покрытие; у внешнего гейта имя есть имя ФАЙЛА, совпасть по
#: `ast.Name`/`ast.Attribute` оно не может НИКОГДА, и повышение такой улики
#: до `НАЗВАН` уводит дверь из ВИЛКИ — то есть снимает мутацию, единственное,
#: что её покрытие мерит.
CALL_ARG_REGISTRY_SRC = '''
"""Одноразовый реестр: проба поднимает CLI И называет гейт АРГУМЕНТОМ ЗОВА."""


def probe_raises_the_cli(workspace=None):
    import subprocess
    subprocess.run(["python3", "push_to_github.py", "--dry-run"])
    return {"satisfied": True}


def probe_names_the_guard_as_a_call_argument(workspace=None):
    table = {"outside_guard.py": ("scripts/outside_guard.py", "if report:", "if True:")}
    row = table.get("outside_guard.py")
    return {"satisfied": True, "row": row}


PROBES = {
    "cli_is_raised": probe_raises_the_cli,
    "guard_named_as_call_arg": probe_names_the_guard_as_a_call_argument,
}
'''


class AFileNameIsNeverAStrongClue(unittest.TestCase):
    """Положительный контроль находки 2026-12-13 (ADR-1258).

    Отчёт ОБЪЯВЛЯЛ строкой «граница ОСИ: внешний гейт НЕ МОЖЕТ получить
    `НАЗВАН` ни при какой пробе» — и тут же её нарушал. Цена ровно та же, что у
    ADR-1257: дверь уходит из ВИЛКИ, и мутационный прибор, единственный, кто её
    покрытие МЕРИТ, перестаёт её мутировать вовсе. Живой случай: проба
    `delivery_door_refuses_an_autonomous_gated_site_push`, которая внешний
    owner-gate действительно ЗАПУСКАЕТ, подняла его в `НАЗВАН` зовом
    `MUTATIONS.get("check_owner_gate.py")` — улика-литерал, к запуску
    отношения не имеющая, и вилка упала 4 → 3.

    Тут меряется ИСХОД на сцене, а не текст переписи: у гейта-ФУНКЦИИ ТА ЖЕ
    форма улики обязана остаться покрытием — иначе «починка» снесла бы законный
    род вместе с незаконным.
    """

    def setUp(self):
        import shutil
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="adr1258_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "push_to_github.py").write_text(OUTSIDE_GUARD_SRC, encoding="utf-8")
        reg = self.tmp / "spa_core" / "monitoring"
        reg.mkdir(parents=True, exist_ok=True)
        (reg / "card_acceptance.py").write_text(CALL_ARG_REGISTRY_SRC, encoding="utf-8")
        self.res = _census(self.tmp, ["push_to_github.py"])

    def _row(self, gate: str):
        return next(r for r in self.res["gates"] if r["gate"] == gate)

    def test_the_call_argument_form_does_not_cover_an_external_gate(self):
        row = self._row("outside_guard.py")
        self.assertEqual("external", row["kind"])
        self.assertNotEqual(cen.NAMED, row["verdict"],
                            "имя ФАЙЛА повышено до сильной улики: по `ast.Name` оно "
                            "совпасть не может, значит улика пришла из литерала")
        self.assertEqual(cen.LITERAL_ONLY, row["verdict"])

    def test_the_external_gate_stays_in_the_fork_for_the_mutation(self):
        self.assertIn("outside_guard.py", self.res["cli_wide"],
                      "дверь выпала из вилки — мутационный прибор её не увидит, и "
                      "покрытие осталось бы неизмеренным под видом галочки")
        self.assertIn("outside_guard.py", self.res["named_by_literal_only"])

    def test_the_source_of_the_evidence_is_still_named(self):
        """Улика без источника — галочка. Понижение рода не смеет её прятать."""
        row = self._row("outside_guard.py")
        self.assertIn("guard_named_as_call_arg", row["mentions"],
                      "понизили род и потеряли ИМЯ пробы — читатель не сможет "
                      "перемерить")
        self.assertEqual([], row["probes"])

    def test_a_function_gate_keeps_the_same_form_as_coverage(self):
        """ОБРАТНАЯ половина, и она НЕ ПУСТАЯ (урок #1202/#1217: мутация без
        РАЗЛИЧАЮЩЕЙ сцены выживает, а проверка без населения ЗЕЛЕНЕЕТ зря).

        Понижение привязано к ИМЕНИ, НЕ являющемуся идентификатором Python, а не
        к роду строки. Поэтому сцена берёт пушер с настоящими гейтами-ФУНКЦИЯМИ
        и ту же форму улики — строковую константу аргументом зова: гейт-функция
        обязана остаться `НАЗВАН`. Первая редакция этой проверки собирала сцену
        из пушера БЕЗ функций вовсе, получала `function rows: []` и проходила
        ПУСТОТОЙ — то есть не измеряла ничего.
        """
        import tempfile
        with tempfile.TemporaryDirectory(prefix="adr1258_fn_") as d:
            tmp = Path(d)
            (tmp / "push_to_github.py").write_text(PUSHER_SRC, encoding="utf-8")
            reg = tmp / "spa_core" / "monitoring"
            reg.mkdir(parents=True, exist_ok=True)
            (reg / "card_acceptance.py").write_text(
                CALL_ARG_REGISTRY_SRC.replace("outside_guard.py",
                                              "enforce_delivery_thing"),
                encoding="utf-8")
            res = _census(tmp, ["push_to_github.py"])
            fn_rows = [r for r in res["gates"] if r["kind"] == "function"]
            self.assertTrue(fn_rows, "сцена без гейтов-функций: обратная половина "
                                     "прошла бы ПУСТОТОЙ, ничего не измерив")
            row = next(r for r in fn_rows if r["gate"] == "enforce_delivery_thing")
            self.assertEqual(
                cen.NAMED, row["verdict"],
                f"гейт-функция с уликой-аргументом зова перестала быть НАЗВАННОЙ "
                f"({row['verdict']}) — понижение привязалось к роду строки вместо "
                f"имени-не-идентификатора, и законный род снесён вместе с незаконным")
            self.assertIn("guard_named_as_call_arg", row["probes"])

class LiveTreeReproducesTheFinding(unittest.TestCase):
    """Замер 2026-12-12 на настоящем пушере — он и есть предмет ADR-1251."""

    @classmethod
    def setUpClass(cls):
        cls.res = cen.census(REPO_ROOT, list(cen.DEFAULT_CLIS),
                             cen.DEFAULT_REGISTRY,
                             cen.DEFAULT_NON_GATE_CODES, 1,
                             cen.DEFAULT_DOOR_PREFIXES)

    def test_the_exit_code_axis_sees_more_gates_than_the_name_axis(self):
        self.assertGreater(len(self.res["gates"]),
                           len(self.res["name_axis_doors"]),
                           "если ось кода отказа видит НЕ БОЛЬШЕ оси имени, то "
                           "предмет ADR-1251 исчез — перемерить, а не править тест")

    def test_the_publication_gate_is_blind_to_every_name_family(self):
        """`publication_gate_verdict` — гейт без функции в семье имён."""
        blind = set(self.res["blind_to_name_axis"]) | set(self.res["blind_external"])
        self.assertIn("publication_gate_verdict", blind)

    def test_the_live_owner_gate_is_an_internal_reader_now(self):
        """ПЕРЕМЕРЕНО 2026-12-13 (цикл #1428): внешнего гейта на оси кода больше НЕТ.

        Прежняя редакция этих двух проверок утверждала о живом дереве, что
        сайтовый owner-gate — ПОДПРОЦЕСС без функции в пушере вовсе, и что по
        этой оси он `LITERAL_ONLY`. Оба утверждения были ВЕРНЫ до 13.12 и
        перестали быть верны не потому, что ось ослабили, а потому, что
        ИЗМЕНИЛСЯ ПРЕДМЕТ: интерлок жил ДВУМЯ ДОСЛОВНЫМИ КОПИЯМИ внутри `main()`
        каждой двери и сведён в ОДНУ реализацию `owner_gate_verdict` (порядок
        ADR-871 у соседних ворот публикации; карточка
        `inbox-interlok-owner-gate-zhivet-dvumya-doslov`). Площадка отказа в
        `main()` теперь зовёт функцию, и ось кода честно ключует её функцией.

        Инвариант #16 соблюдён: правка теста идёт ПОСЛЕ замера, а не вместо него.
        Прежний докстринг велел «перемерить мутацией, а не править тест» — это и
        сделано: мутация `MUTATIONS["owner_gate_verdict"]` (fail-OPEN) применена к
        дереву, и ОБЕ пробы СМЕНИЛИ вердикт — `owner_gate_interlock_is_one_implementation`
        `satisfied → unmeasured` (база не поднялась), а
        `delivery_door_refuses_an_autonomous_gated_site_push` `satisfied →
        not_satisfied` (дверь пропустила gated-правку). То есть дверь не ВЫПАЛА
        ИЗ СЧЁТА, а стала ИЗМЕРЕННОЙ — именно та разница, о которой предупреждает
        п. 3а заказа G1215: «предмет 0…2» сошёлся бы и от выпадения двери.
        """
        gates = {r["gate"]: r for r in self.res["gates"]}
        self.assertIn("owner_gate_verdict", gates,
                      "читателя интерлока нет на оси кода — либо он снова живёт "
                      "копиями строк внутри `main()`, либо площадка отказа ушла")
        row = gates["owner_gate_verdict"]
        self.assertEqual("function", row["kind"])
        self.assertLessEqual({3, 25}, set(row["codes"]),
                             "у читателя пропал код отказа либо код третьего "
                             "исхода — «сторож ОТКАЗАЛ» и «сторож НЕ ОТВЕТИЛ» "
                             "снова делили бы один код (дефект ADR-869/871)")
        self.assertNotIn("check_owner_gate.py", gates,
                         "внешняя площадка отказа вернулась — значит рядом с "
                         "единственным читателем снова живёт СВОЙ зов сторожа")

    def test_the_live_reader_is_named_and_the_claim_is_falsifiable(self):
        """✅ у читателя обязано быть ПОДКРЕПЛЕНО мутацией, а не только уликой-именем.

        Сильная улика покрытия по этой оси — имя функции в теле пробы, и у
        функции-гейта строковая константа АРГУМЕНТОМ ЗОВА тоже считается
        измеренной формой (ADR-1258). Сама по себе она отвечает на вопрос «проба
        НАЗЫВАЕТ дверь», а НЕ «проба её РАЗЛИЧАЕТ» — на второй отвечает только
        мутация. Поэтому тест требует ОБОИХ: и ✅ на оси, и строку в таблице
        мутаций прибора ADR-1246, без которой претензию нечем опровергнуть.
        """
        import importlib.util as ilu
        row = next(r for r in self.res["gates"]
                   if r["gate"] == "owner_gate_verdict")
        self.assertEqual(cen.NAMED, row["verdict"])
        self.assertIn("owner_gate_interlock_is_one_implementation", row["probes"],
                      "✅ без НАЗВАННОЙ пробы — улика без источника")
        tool = REPO_ROOT / "scripts" / "delivery_door_mutation_probe.py"
        spec = ilu.spec_from_file_location("_ddmp_census_battery", tool)
        mod = ilu.module_from_spec(spec)
        sys.modules[spec.name] = mod
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.modules.pop(spec.name, None)
        self.assertIn("owner_gate_verdict", mod.MUTATIONS,
                      "дверь ✅, а мутации у неё нет — претензию покрытия нечем "
                      "опровергнуть, и ложная галочка стоит того, что работу не "
                      "сделает НИКТО (урок ADR-1257)")

    def test_the_live_surface_has_no_unmeasured_site(self):
        """На живых байтах третий исход ПУСТ — и это ЗАМЕР, а не предположение."""
        self.assertEqual([], self.res["unmeasured_sites"],
                         "НЕ ИЗМЕРЕНО на живом дереве: ответ о числе гейтов дан "
                         "о поверхности, которой прибор не видел")
        self.assertEqual([], self.res["unmeasured"])

    def test_every_gate_carries_at_least_one_refusal_code(self):
        for row in self.res["gates"]:
            self.assertTrue(row["codes"],
                            f"гейт {row['gate']} без кода отказа — ось не та")


if __name__ == "__main__":
    unittest.main()
