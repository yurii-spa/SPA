"""Сторож ADR-1340: тринадцатая дверь не платит за файлы, которых прибор НЕ ЧИТАЕТ.

Каждая проба — положительный контроль: она воспроизводит состояние, на котором
дверь уже платила молча (`.claude/rules/deployment.md`).

ЗАМЕР, из-за которого решение принято (цикл #1524, вершина `b15ddafe0`): у
`enforce_delivery_ref_provenance` цена складывалась из ДВУХ извлечений тени и
ДВУХ переписей, и доли их РАЗНЫЕ — переписи **92,8 %**, извлечения **7,2 %**
(15,571 с против 1,204 с на зов). При этом прибор читает НЕ все `*.py`: его
собственная дверь поверхности пропускает `/tests/`, `/test_` и прочее, то есть
**2756 файлов из 6091**. Уезжающий `test_*.py` вердикт изменить НЕ МОЖЕТ — и это
ИЗМЕРЕНО в ОБЕ стороны (:class:`OffSurfaceCannotChangeTheVerdict`), — а дверь
платила за него полную цену.

⚠️ Долг G1291 п. 10 ПЕРВЫЙ назвал починкой «сложить в одну извлечённую тень с
наложением уезжающих байтов поверх КОПИИ — честное вдвое». Перемер ОПРОВЕРГ обе
половины этой формулы, и проба :meth:`CopyWasMeasuredWorse.test_the_copy_is_not
_the_fix` держит отказ от неё: чтения идут от ПЕРЕПИСЕЙ, а не от извлечений
(`git archive`/`tar` — подпроцессы, в процессе двери не открывающие НИ ОДНОГО
файла), поэтому «вдвое» к ним не относится вовсе; а копия дерева ИЗМЕРЕНА
МЕДЛЕННЕЕ переизвлечения (`cp -al` 1,42 с против 1,04 с, по три пробы) и в виде
`shutil.copytree` добавила бы ~2756 ЧТЕНИЙ, то есть ухудшила бы РОВНО ту ось,
ради которой долг назван.
"""

from __future__ import annotations

import ast
import unittest
import importlib.util as ilu
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

#: Дверь доставки грузится ПО ПУТИ, а не импортом по имени: в дереве два файла
#: `push_to_github.py` (корень и тонкий шим в `scripts/`), и импорт по имени
#: отдал бы тот, чьё имя короче набрать, — знакомый класс (цикл #274).
_spec = ilu.spec_from_file_location("_p2g_for_surface", REPO / "push_to_github.py")
P2G = ilu.module_from_spec(_spec)
_spec.loader.exec_module(P2G)

PROBER_REL = "scripts/python_git_ref_provenance.py"
_pspec = ilu.spec_from_file_location("_prober_for_surface", REPO / PROBER_REL)
PROBER = ilu.module_from_spec(_pspec)
_pspec.loader.exec_module(PROBER)


def _reset_gate():
    P2G._REF_PROVENANCE_VERDICTS.clear()
    P2G._REF_PROVENANCE_GATE["called"] = False


def _reset_pin():
    """Пин возвращается к ИСХОДНОЙ форме, а не очищается.

    `_DELIVERY_PIN.clear()` снёс бы сами КЛЮЧИ, и `pin_delivery_bytes` упал бы
    `KeyError: 'taken'` — то есть уборка сцены ломала бы СЛЕДУЮЩУЮ сцену. Это
    ровно класс § «СОСЕД ПО ПРОЦЕССУ»: вред у соседа, а не у автора.
    """
    P2G._DELIVERY_PIN.update({"taken": False, "at": None, "digests": {},
                              "unreadable": {}, "modes": {},
                              "mode_unreadable": {}, "allow_drift": False})


class SurfaceDoorIsSingle(unittest.TestCase):
    """Правило поверхности живёт в ОДНОМ месте, и это меряется структурно."""

    def test_the_prober_offers_the_door(self):
        self.assertTrue(callable(getattr(PROBER, "on_surface", None)),
                        "прибор обязан предъявить дверь `on_surface`: без неё "
                        "гейт спрашивал бы поверхность СВОЕЙ копией правила")

    def test_python_files_asks_the_door_instead_of_repeating_it(self):
        """`python_files` ЗОВЁТ дверь, а не повторяет её тело.

        Вопрос структурный и разрешим только так: «в теле есть нужные строки»
        ошибается в обе стороны, а две копии правила разошлись бы молча — гейт
        пропускал бы мимо себя ровно те пути, из-за которых он написан.
        """
        tree = ast.parse((REPO / PROBER_REL).read_text("utf-8"))
        fn = next((n for n in ast.walk(tree)
                   if isinstance(n, ast.FunctionDef) and n.name == "python_files"),
                  None)
        self.assertIsNotNone(fn, "в приборе нет `python_files`")
        calls = {c.func.id for c in ast.walk(fn)
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        self.assertIn("on_surface", calls,
                      "`python_files` обязан ЗВАТЬ `on_surface`")
        # Обратная половина: тело правила из `python_files` обязано УЙТИ.
        src = ast.dump(fn)
        self.assertNotIn("SKIP_PARTS", src,
                         "правило поверхности осталось ВТОРОЙ копией внутри "
                         "`python_files` — одно правило, одна копия")

    def test_the_door_answers_both_ways(self):
        """Обе стороны ответа ИЗМЕРЕНЫ, иначе дверь могла бы врать в одну.

        ⚠️ У КАЖДОГО отрицательного примера назван ЕДИНСТВЕННЫЙ отсекающий его
        признак, и это несущее свойство сцены. Первая редакция брала
        `spa_core/tests/test_x.py` и подобные — их отсекают СРАЗУ ДВА правила
        (каталог `/tests/` и префикс имени), поэтому мутации «забыть
        каталожное правило» (M12/M14) ПЕРЕЖИЛИ прогон: ни один пример не
        зависел от него ОДНОГО. Переопределённый пример не различает ничего.
        """
        for rel in ("spa_core/risk/policy.py", "push_to_github.py",
                    "scripts/python_git_ref_provenance.py",
                    "spa_core/analytics/_untiered_census.py"):
            self.assertTrue(PROBER.on_surface(rel),
                            f"{rel} обязан быть НА поверхности")

        # (признак, пример, который отсекает ТОЛЬКО он)
        only = (
            ("каталог `/tests/`", "spa_core/tests/helper.py"),
            ("каталог `/test_`", "spa_core/test_fixtures/data_loader.py"),
            ("суффикс `_test.py`", "spa_core/analytics/thing_test.py"),
            ("каталог `node_modules`", "landing/node_modules/pkg/mod.py"),
            ("каталог `/build/`", "build/generated/mod.py"),
        )
        for why, rel in only:
            self.assertFalse(PROBER.on_surface(rel),
                             f"{rel} обязан быть ВНЕ поверхности ({why})")

    def test_the_door_and_the_walk_agree_on_a_real_tree(self):
        """Поверхность обхода РОВНО совпадает с ответами двери — на дереве.

        Это контроль самого рефактора: правило переехало, и совпадение здесь
        отвечает «переехало, а не изменилось».
        """
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rels = ["pkg/live.py", "pkg/tests/helper.py", "pkg/test_thing.py",
                    "pkg/thing_test.py", "deep/a/b/mod.py", "build/gen.py"]
            for rel in rels:
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("x = 1\n", "utf-8")
            walked = {r for _, r in PROBER.python_files(root)}
            asked = {r for r in rels if PROBER.on_surface(r)}
            self.assertEqual(walked, asked,
                             "обход и дверь разошлись — значит правил ДВА")


class OffSurfaceCannotChangeTheVerdict(unittest.TestCase):
    """Претензия «файл вне поверхности вердикт не меняет» ИЗМЕРЕНА, не выведена."""

    #: Зов, читающий ссылку БЕЗ доказанной свежести — предмет прибора (ADR-362).
    POISON = ("import subprocess\n"
              "def reads_the_ref():\n"
              "    return subprocess.run(['git', 'rev-parse', 'origin/main'])\n")

    def _verdict(self, root: Path, baseline: Path):
        new, why = P2G._ratchet_verdict(PROBER, root, baseline)
        self.assertIsNotNone(new, f"прибор вердикта не вынес: {why}")
        return new

    def test_the_same_bytes_move_the_verdict_only_on_surface(self):
        """ОДИН и тот же ядовитый байт: в `test_*.py` — ноль, в модуле — находка.

        Обе половины в одной пробе НАМЕРЕННО: порознь каждая зелена и при
        сломанной двери (одна не находит ничего всегда, другая — всегда).
        """
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "shadow"
            (root / "pkg").mkdir(parents=True)
            (root / "pkg" / "__init__.py").write_text("", "utf-8")
            base = Path(td) / "baseline.json"
            base.write_text(json.dumps({
                "schema": PROBER.BASELINE_SCHEMA, "subject": [],
                "admitted_after_migration": {}, "unresolved": {}}), "utf-8")

            clean = self._verdict(root, base)

            # Имя БЕЗ префикса `test_`: отсекает его ТОЛЬКО каталожное
            # правило. С именем `test_poison.py` мутация «SKIP_PARTS потерял
            # /tests/» (M17) ВЫЖИВАЛА — файл оставался вне поверхности по
            # ВТОРОМУ признаку, и сцена о первом ничего не говорила.
            off = root / "pkg" / "tests" / "poison_helper.py"
            off.parent.mkdir(parents=True, exist_ok=True)
            off.write_text(self.POISON, "utf-8")
            self.assertEqual(self._verdict(root, base), clean,
                             "файл ВНЕ поверхности изменил вердикт — тогда "
                             "короткое замыкание двери было бы неверно")
            off.unlink()

            on = root / "pkg" / "poison_live.py"
            on.write_text(self.POISON, "utf-8")
            after = self._verdict(root, base)
            self.assertNotEqual(after, clean,
                                "тот же байт НА поверхности вердикт не сдвинул "
                                "— значит мера слепа в обе стороны, и зелёная "
                                "первая половина ничего не доказывает")
            self.assertTrue(any("poison_live.py" in k for k in after - clean),
                            f"находка не названа по имени файла: {after - clean}")


class GateShortCircuitsOffSurface(unittest.TestCase):
    """Исходы РАЗЛИЧИМЫ (инв. #17): судить нечего ≠ чисто ≠ НЕ ИЗМЕРЕНО."""

    def setUp(self):
        _reset_gate()
        _reset_pin()
        self.addCleanup(_reset_gate)
        self.addCleanup(_reset_pin)

    def _no_tree_touched(self):
        """Любое касание тени в короткозамкнутом пути — дефект: за него и платили."""
        def boom(*a, **k):                                      # pragma: no cover
            raise AssertionError("тень бралась, хотя судить нечего")
        orig = P2G.origin_python_shadow
        P2G.origin_python_shadow = boom
        self.addCleanup(lambda: setattr(P2G, "origin_python_shadow", orig))

    def test_all_off_surface_costs_no_tree_at_all(self):
        self._no_tree_touched()
        fs = [str(REPO / "spa_core/tests/test_delivery_ref_provenance_gate.py")]
        P2G.pin_delivery_bytes(fs)
        self.addCleanup(_reset_pin)
        out = P2G.enforce_delivery_ref_provenance(
            fs, runner_file=str(REPO / "push_to_github.py"))
        self.assertEqual([v["state"] for v in out], ["off_surface"])
        self.assertIn("судить нечего", P2G.delivery_ref_provenance_summary())

    def test_a_prober_without_the_door_is_refused_at_the_import(self):
        """Негодный прибор отсекается ОДИН раз — там, где его ввозят.

        ⚠️ Первая редакция держала эту проверку ВТОРОЙ сетью внутри самой
        двери (`callable(surface_door)`), и проба приёмки #1524 её покраснила:
        такая сеть ловила заодно `mod is None` и докладывала «у прибора нет
        одной двери» там, где прибора не было ВОВСЕ — два разных состояния под
        одной причиной. Плюс две сети на одно утверждение означают, что мутация
        любой из них выживает. Поэтому `on_surface` стои́т в перечне
        обязательных дверей :func:`_provenance_prober`, и спрашивается там.
        """
        import tempfile
        # ⚠️ ПРАВКА СЦЕНЫ, цикл #1545 (ADR-1359), обоснование В ТЕЛЕ (инв. #16).
        # Перечень обязательных дверей прибора ВЫРОС на `scan_cache` — снимок
        # разбора, под которым дверь берёт ОБЕ стороны дифференциала. Сцена
        # называет «всё, кроме проверяемой двери», и без нового имени её
        # ОБРАТНАЯ половина («дверь дописана ⇒ прибор ПРИНЯТ») падала на
        # НЕДОСТАЧЕ ДРУГОЙ двери — то есть проба перестала бы мерить своё
        # утверждение. Проверка при этом УСИЛЕНА, а не ослаблена: требуемых
        # дверей стало шесть вместо пяти, и предмет пробы (`on_surface`) не
        # тронут ни байтом.
        BASE = ("BASELINE_SCHEMA = 'x'\n"
                "def main(argv=None): return 0\n"
                "def census(root): return {}\n"
                "def subject_keys(rows): return []\n"
                "def unresolved_keys(rows): return []\n"
                "import contextlib\n"
                "@contextlib.contextmanager\n"
                "def scan_cache():\n    yield None\n")
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td)
            (fake / "scripts").mkdir()
            (fake / "push_to_github.py").write_text("", "utf-8")
            stub = fake / "scripts" / "python_git_ref_provenance.py"

            # Подделка несёт ВСЕ прежние двери и не несёт ТОЛЬКО новой: иначе
            # проба зеленела бы от любой другой недостачи.
            stub.write_text(BASE, "utf-8")
            mod, why = P2G._provenance_prober(str(fake / "push_to_github.py"))
            self.assertIsNone(mod, "негодный прибор ввезён как годный")
            self.assertIn("on_surface", why,
                          f"причина не называет недостающую дверь: {why!r}")

            # Обратная половина: дверь дописана — и тот же прибор ПРИНЯТ. Без
            # неё проба зелена и у ввоза, отвергающего вообще всё.
            stub.write_text(BASE + "def on_surface(rel): return True\n", "utf-8")
            mod2, why2 = P2G._provenance_prober(str(fake / "push_to_github.py"))
            self.assertIsNotNone(mod2, f"годный прибор отвергнут: {why2}")

    def test_the_import_door_still_names_a_missing_prober_itself(self):
        """«Прибора нет вовсе» остаётся СВОЕЙ причиной, а не чужой.

        Проба приёмки тринадцатой двери требует, чтобы отказ НАЗЫВАЛ прибор;
        вторая сеть внутри гейта отвечала на это за него и тем самым прятала
        снятие первой. Здесь утверждается, что причина про отсутствие прибора
        приходит ИЗ ВВОЗА и говорит про ВВОЗ.
        """
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td)
            (fake / "push_to_github.py").write_text("", "utf-8")
            mod, why = P2G._provenance_prober(str(fake / "push_to_github.py"))
            self.assertIsNone(mod)
            self.assertIn("не ввезён", why, f"причина не про ВВОЗ: {why!r}")
            self.assertIn(PROBER_REL.rsplit("/", 1)[-1], why,
                          "причина не называет сам прибор")

    def test_a_raising_door_is_unmeasured_not_off_surface(self):
        """Отказ двери — третий исход, а не «вне поверхности»."""
        self._no_tree_touched()

        class _Angry:
            @staticmethod
            def on_surface(rel):
                raise RuntimeError("правило поверхности не прочитано")
        orig = P2G._provenance_prober
        P2G._provenance_prober = lambda rf: (_Angry(), None)
        self.addCleanup(lambda: setattr(P2G, "_provenance_prober", orig))

        fs = [str(REPO / "spa_core/tests/test_delivery_ref_provenance_gate.py")]
        P2G.pin_delivery_bytes(fs)
        self.addCleanup(_reset_pin)
        out = P2G.enforce_delivery_ref_provenance(
            fs, runner_file=str(REPO / "push_to_github.py"))
        self.assertEqual([v["state"] for v in out], ["unmeasured"])
        self.assertIn("отказала", out[0]["reason"],
                      f"причина не про ОТКАЗ двери: {out[0]['reason']!r}")
        self.assertNotIn("нет двери", out[0]["reason"],
                         "отказ живой двери доложен как её отсутствие")

    def test_one_on_surface_file_keeps_the_full_measurement(self):
        """Хоть один файл НА поверхности ⇒ тень берётся. Иначе гейт ослеп бы.

        Обратная половина короткого замыкания: без неё мутация «всегда
        замыкать» пережила бы весь класс выше.
        """
        taken = []
        orig = P2G.origin_python_shadow
        P2G.origin_python_shadow = lambda root, sha, dest: (
            taken.append(dest) or (None, "сцена дальше тени не идёт"))
        self.addCleanup(lambda: setattr(P2G, "origin_python_shadow", orig))

        fs = [str(REPO / "spa_core/tests/test_delivery_ref_provenance_gate.py"),
              str(REPO / PROBER_REL)]
        P2G.pin_delivery_bytes(fs)
        self.addCleanup(_reset_pin)
        out = P2G.enforce_delivery_ref_provenance(
            fs, runner_file=str(REPO / "push_to_github.py"))
        self.assertEqual(len(taken), 1,
                         "при файле НА поверхности тень обязана браться")
        self.assertEqual([v["state"] for v in out], ["unmeasured"])


class TheShadowIsExtractedOnce(unittest.TestCase):
    """Одна тень вместо двух — и порядок «чистый вердикт ДО наложения» несущий."""

    def setUp(self):
        _reset_gate()
        _reset_pin()
        self.addCleanup(_reset_gate)
        self.addCleanup(_reset_pin)

    def test_exactly_one_extraction_and_the_clean_side_comes_first(self):
        import tempfile
        shadows, seen = [], []

        def fake_shadow(root, sha, dest):
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "pkg").mkdir(parents=True, exist_ok=True)
            (dest / "pkg" / "__init__.py").write_bytes(b"")
            shadows.append(dest)
            return dest, None

        def fake_verdict(mod, root, baseline):
            # Снимок ТОГО, что лежит в тени В МОМЕНТ зова переписи. Вопрос
            # «успели ли наложить» разрешим только так: сверять после прогона
            # нечего — тень к тому времени одна и уже с байтами.
            seen.append(sorted(p.name for p in Path(root).rglob("*.py")))
            return set(), None

        orig_s, orig_v = P2G.origin_python_shadow, P2G._ratchet_verdict
        P2G.origin_python_shadow, P2G._ratchet_verdict = fake_shadow, fake_verdict
        self.addCleanup(lambda: setattr(P2G, "origin_python_shadow", orig_s))
        self.addCleanup(lambda: setattr(P2G, "_ratchet_verdict", orig_v))

        fs = [str(REPO / PROBER_REL)]
        P2G.pin_delivery_bytes(fs)
        self.addCleanup(_reset_pin)
        out = P2G.enforce_delivery_ref_provenance(
            fs, runner_file=str(REPO / "push_to_github.py"))

        self.assertEqual(len(shadows), 1,
                         f"тень извлечена {len(shadows)} раз(а), а не один")
        self.assertEqual(len(seen), 2, "сторон сравнения обязано быть две")
        self.assertNotIn("python_git_ref_provenance.py", seen[0],
                         "ПЕРВАЯ перепись увидела уже НАЛОЖЕННЫЕ байты — "
                         "дифференциал схлопнулся: обе стороны об одном дереве")
        self.assertIn("python_git_ref_provenance.py", seen[1],
                      "ВТОРАЯ перепись наложенных байтов НЕ увидела — тогда "
                      "дверь сравнивает чистую тень сама с собой")
        self.assertTrue(out, "вердикт не вынесен вовсе")


class CopyWasMeasuredWorse(unittest.TestCase):
    """Отказ от «копии дерева» — ЗАМЕР, и он записан, чтобы его не переоткрыли."""

    def test_the_copy_is_not_the_fix(self):
        """Дверь не вправе клонировать тень: это медленнее И дороже по чтениям.

        Замер #1524 на 6091 файле: `cp -al` 1,446/1,402/1,415 с против
        `git archive`+`tar` 1,390/0,939/0,790 с; `shutil.copytree` добавил бы
        ~2756 чтений к оси, ради которой долг и назван. Проба сторожит ФОРМУ:
        клонирующий зов в теле двери — возврат опровергнутой починки.
        """
        tree = ast.parse((REPO / "push_to_github.py").read_text("utf-8"))
        fn = next((n for n in ast.walk(tree)
                   if isinstance(n, ast.FunctionDef)
                   and n.name == "enforce_delivery_ref_provenance"), None)
        self.assertIsNotNone(fn, "двери `enforce_delivery_ref_provenance` нет")
        banned = {"copytree", "copy2", "copyfile"}
        found = {c.func.attr for c in ast.walk(fn)
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                 and c.func.attr in banned}
        self.assertEqual(found, set(),
                         f"дверь клонирует тень ({sorted(found)}) — починка, "
                         f"ИЗМЕРЕННАЯ худшей по обеим осям")


class TheSummaryKeepsTheOutcomesApart(unittest.TestCase):
    """Четыре «пусто» — четыре РАЗНЫЕ строки, иначе читатель склеит их."""

    def setUp(self):
        _reset_gate()
        _reset_pin()
        self.addCleanup(_reset_gate)
        self.addCleanup(_reset_pin)

    def test_each_empty_has_its_own_sentence(self):
        said = {}

        _reset_gate()
        said["не зван"] = P2G.delivery_ref_provenance_summary()

        _reset_gate()
        P2G._REF_PROVENANCE_GATE["called"] = True
        said["py нет"] = P2G.delivery_ref_provenance_summary()

        _reset_gate()
        P2G._REF_PROVENANCE_GATE["called"] = True
        P2G._REF_PROVENANCE_VERDICTS.append(
            {"state": "off_surface", "files": 3, "rels": []})
        said["вне поверхности"] = P2G.delivery_ref_provenance_summary()

        _reset_gate()
        P2G._REF_PROVENANCE_GATE["called"] = True
        P2G._REF_PROVENANCE_VERDICTS.append(
            {"state": "debt", "debt": 44, "whence": "x", "files": 1})
        said["долг не вырос"] = P2G.delivery_ref_provenance_summary()

        self.assertEqual(len(set(said.values())), 4,
                         f"исходы склеились в одну строку: {said}")
        self.assertIn("вне поверхности", said["вне поверхности"])
        self.assertIn("3", said["вне поверхности"])


if __name__ == "__main__":                                      # pragma: no cover
    unittest.main()
