# -*- coding: utf-8 -*-
"""Приёмка пробы `batch_push_refuses_an_ambiguous_delivery_tree` (ADR-1265).

Предмет — ОСТАТОК находки ADR-1263 (цикл #1432): замер `--axis code` схлопнул
вилку ADR-1251 в **2…2** и назвал предмет поимённо — `push_file` (коды 11, 12)
и `batch_push` (коды 4, 6, 11, 12). Цикл #1433 (ADR-1264) закрыл ОБА кода
`push_file`; `batch_push` оставался предметом **4 из 4**, и это дверь, через
которую уезжает КАЖДЫЙ многофайловый пуш проекта.

Батарея отвечает на ОДИН вопрос: **различает** ли новая проба код 12
(`AmbiguousDeliveryTree`) у `batch_push`. Контроль идёт в ОБЕ стороны (ADR-333):

* целый контур ⇒ `satisfied`;
* дверь ПРОГЛОТИЛА код 12 ⇒ КРАСНО, и причина называет именно этот код;
* дверь отказывает ВСЕГДА, в том числе СОВПАВШИМ байтам, ⇒ КРАСНО. Без этой
  половины «проба видит отказ» было бы тавтологией;
* отказ БЕЗ напечатанных blob-ов ⇒ КРАСНО: «не тот файл» неотличимо от «файла
  нет», и перемерить отказ нечем;
* отказ ДРУГИМ родом ⇒ КРАСНО: «дверь назвала дерево» не равно «дверь упала по
  дороге»;
* **дверь судит только ПЕРВЫЙ член набора** ⇒ КРАСНО — это и есть свойство,
  которого у `push_file` нет по построению: негодный член отменяет ВЕСЬ набор,
  а не уезжает частично;
* отказ набора, НЕ НАЗЫВАЮЩИЙ неоднозначный член, ⇒ КРАСНО: читателю не
  сказано, какой из двух путей чинить;
* ответ однозначного набора без счёта уезжающего либо со счётом ЧУЖОГО
  размера ⇒ КРАСНО: «прошло» неотличимо от «ничего не взяли»;
* заглушка, в которой есть ВСЕ правильные слова и ни одного правильного
  поведения, ⇒ КРАСНО (проба не проходит подстрокой);
* пушера в дереве нет ⇒ `not_satisfied` — находка о дереве доставки;
* байты пушера не разбираются ⇒ `unmeasured` с названной причиной, и НИКОГДА
  не «прошло».

**Байты мутации «дверь проглотила код» берутся ЕДИНСТВЕННОЙ дверью прибора**
(`delivery_door_mutation_probe.apply_per_site`, ADR-1266), своей копии подписи
двери здесь НЕТ: разойдись копия с кодом — мутация «не применилась» молча, и
третий исход читался бы как «различает».

Времени в тестах нет; номеров процессов нет; имя ветки сцен объявлено входом
внутри самой пробы (`git init -b main`) — три двери хоста закрыты
(`.claude/rules/deployment.md`). Живое дерево не трогается: мутируется КОПИЯ
пушера в одноразовом каталоге.
"""
import contextlib
import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
PUSHER = _ROOT / "push_to_github.py"
TOOL = _ROOT / "scripts" / "delivery_door_mutation_probe.py"
PROBE_NAME = "batch_push_refuses_an_ambiguous_delivery_tree"
DOOR = "batch_push"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:        # pragma: no cover
        raise AssertionError(f"{path} не загружается")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        # Подмена, пережившая сцену, есть дефект, даже когда она зелена
        # (§ «СОСЕД ПО ПРОЦЕССУ» правила доставки).
        sys.modules.pop(name, None)
    return mod


def _probe():
    from spa_core.monitoring import card_acceptance
    return card_acceptance, card_acceptance.PROBES[PROBE_NAME]


class BatchPushTreeCodeProbe(unittest.TestCase):
    """Каждая сцена — одноразовая КОПИЯ пушера, живое дерево не трогается."""

    @classmethod
    def setUpClass(cls):
        if not PUSHER.is_file():                   # pragma: no cover
            raise unittest.SkipTest("пушера нет в дереве")
        cls.tool = _load(TOOL, "_c1434_ddmp")

    def _tree(self, stack, mutate=None) -> str:
        """Одноразовое дерево с КОПИЕЙ пушера; `mutate(text) -> text`."""
        tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="c1434_"))
        dst = Path(tmp) / "push_to_github.py"
        shutil.copy2(PUSHER, dst)
        if mutate is not None:
            dst.write_text(mutate(dst.read_text()), encoding="utf-8")
        return tmp

    def _ask(self, tree):
        _, fn = _probe()
        return fn(None, repo_root=tree)

    # ── проводка ───────────────────────────────────────────────────────────
    def test_the_probe_is_registered_under_its_declared_name(self):
        ca, fn = _probe()
        self.assertIn(PROBE_NAME, ca.PROBES)
        self.assertIs(ca.PROBES[PROBE_NAME], fn)

    # ── целый контур ───────────────────────────────────────────────────────
    def test_an_intact_pusher_satisfies_the_probe(self):
        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack))
        self.assertEqual("satisfied", state, why)
        # Код НАЗВАН в вердикте, и счёт обеих проходных сцен тоже: «прошло» без
        # чисел нечем перемерить.
        self.assertIn("AmbiguousDeliveryTree", why)
        self.assertIn("`count` = 1", why)
        self.assertIn("`count` = 2", why)

    # ── обратная половина: дверь ПРОГЛОТИЛА свой код ──────────────────────
    def _swallow_each_site(self, exc: str):
        """Мутация «ЭТОТ сайт не отказывает» — по одному на КАЖДЫЙ сайт рождения ``exc``.

        Единица меры двери доставки — САЙТ ОТКАЗА (ADR-1266): прежней двери
        прибора «проглотить исключение целиком» (`per_exception_mutation`) больше
        нет, её место заняли `raise_sites` + `apply_per_site`. Байты мутации
        по-прежнему берутся ЕДИНСТВЕННОЙ дверью прибора, своей копии подписи нет.
        Возвращает ``[(сайт, вердикт пробы, почему), ...]``.
        """
        import contextlib
        sites = self.tool.raise_sites(PUSHER.read_text(encoding="utf-8"), exc)
        self.assertTrue(sites, f"у {exc} в пушере нет ни одного сайта рождения — "
                               f"мутировать нечего, и это НЕ «различает»")
        out = []
        for site in sites:
            with contextlib.ExitStack() as stack:
                tree = self._tree(stack)
                applied, note = self.tool.apply_per_site(
                    Path(tree) / "push_to_github.py", DOOR, exc, site)
                # «НЕ ПРИМЕНЕНА» — третий исход, а не «не различает».
                self.assertTrue(applied, note)
                state, why = self._ask(tree)
            out.append((site, state, why))
        return out

    def _assert_some_site_turns_red(self, exc: str, code_text: str):
        rows = self._swallow_each_site(exc)
        red = [(s, w) for s, st, w in rows if st == "not_satisfied"]
        self.assertTrue(
            red, f"ни один из {len(rows)} сайт(ов) {exc}, будучи проглочен, не "
                 f"сделал пробу красной: {[(s['func'], s['ordinal'], st) for s, st, _ in rows]}")
        for _site, why in red:
            self.assertIn(code_text, why)
        # Вердикт у каждого сайта ИЗМЕРЕН: «не измерено» прошло бы мимо обоих исходов.
        for site, state, why in rows:
            self.assertIn(state, ("satisfied", "not_satisfied"),
                          f"{site['func']}#{site['ordinal']}: {why}")

    def test_swallowing_the_ambiguous_tree_code_turns_the_probe_red(self):
        """Сайт кода 12, проглоченный мутацией прибора, делает пробу красной."""
        self._assert_some_site_turns_red("AmbiguousDeliveryTree", "код 12")

    # ── обратная половина: дверь кричит на ВСЁ ─────────────────────────────
    def test_a_door_that_refuses_everything_turns_the_probe_red(self):
        """Дверь, отказывающая и СОВПАВШИМ байтам, не различает ничего."""

        def _mutate(text: str) -> str:
            # Отказ добавляется ТОЛЬКО там, где настоящая дверь ПРОШЛА: иначе
            # сцена сорвалась бы на соседней проверке (отказ без blob-ов), и
            # «кричит на всё» мерилось бы не тем клапаном.
            return text + (
                "\n\n_c1434_orig_resolve = resolve_delivery_path\n"
                "def resolve_delivery_path(file_arg, **kw):\n"
                "    out = _c1434_orig_resolve(file_arg, **kw)\n"
                "    if not Path(file_arg).is_absolute():\n"
                "        raise AmbiguousDeliveryTree(\n"
                "            'МУТАЦИЯ: дверь кричит и на СОВПАВШИЕ байты')\n"
                "    return out\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("СОВПАВШИХ", why)

    # ── обратная половина: отказ БЕЗ чисел ────────────────────────────────
    def test_a_refusal_without_the_two_blobs_turns_the_probe_red(self):
        def _mutate(text: str) -> str:
            return text + (
                "\n\ndef _tree_refusal(file_arg, rows, why):\n"
                "    return 'МУТАЦИЯ: путь `' + str(file_arg) + "
                "'` неоднозначен, а чем — молчок'\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("blob", why)

    # ── РОД отказа: «отказал» ≠ «отказал ЭТИМ кодом» ──────────────────────
    def test_a_different_exception_class_turns_the_probe_red(self):
        def _mutate(text: str) -> str:
            return text + (
                "\n\n_c1434_orig_resolve2 = resolve_delivery_path\n"
                "def resolve_delivery_path(file_arg, **kw):\n"
                "    if not Path(file_arg).is_absolute():\n"
                "        raise ValueError('МУТАЦИЯ: отказ ДРУГИМ родом')\n"
                "    return _c1434_orig_resolve2(file_arg, **kw)\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("код 12 НЕ ОТКАЗАЛ", why)
        self.assertIn("ValueError", why)

    # ── СВОЙСТВО НАБОРА: отменяется ВЕСЬ, а не негодный член ──────────────
    def test_a_door_that_judges_only_the_first_member_turns_the_probe_red(self):
        """Негодный ВТОРОЙ член обязан отменить набор целиком.

        Это ровно то, чего у `push_file` нет по построению, и ровно то, ради
        чего `batch_push` считается ОТДЕЛЬНОЙ дверью: мутация судит первый
        путь настоящей дверью, а остальные разрешает от `PROJECT_ROOT` молча —
        то есть набор уехал бы ЧАСТИЧНО, с чужими байтами внутри.
        """

        def _mutate(text: str) -> str:
            return text + (
                "\n\n_c1434_orig_rf = resolve_files\n"
                "def resolve_files(file_args):\n"
                "    out = []\n"
                "    for i, fa in enumerate(file_args):\n"
                "        if i == 0:\n"
                "            out.extend(_c1434_orig_rf([fa]))\n"
                "            continue\n"
                "        p = Path(fa) if Path(fa).is_absolute() else PROJECT_ROOT / fa\n"
                "        out.append((repo_relative_path(p), p))\n"
                "    return out\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("НАБОР из двух файлов", why)

    def test_a_door_that_refuses_any_two_file_set_turns_the_probe_red(self):
        """Дверь, отказывающая ЛЮБОМУ набору из двух, не различает ничего.

        Обратная половина к наборной отказной сцене. Мутация пропускает
        одиночные наборы и настоящий отказ по неоднозначному члену, а валится
        ровно там, где набор ОДНОЗНАЧЕН, — то есть краснеть обязана последняя
        первичная проверка, а не соседние.
        """

        def _mutate(text: str) -> str:
            return text + (
                "\n\n_c1434_orig_rf2 = resolve_files\n"
                "def resolve_files(file_args):\n"
                "    out = _c1434_orig_rf2(file_args)\n"
                "    if len(file_args) > 1:\n"
                "        raise AmbiguousDeliveryTree(\n"
                "            'МУТАЦИЯ: отказываю ЛЮБОМУ набору из двух')\n"
                "    return out\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("НАБОР из двух однозначных путей отказал", why)

    def test_a_set_refusal_that_does_not_name_its_bad_member_turns_the_probe_red(self):
        """Отказ с blob-ами, но БЕЗ имени неоднозначного пути.

        Числа на месте, поэтому одиночная сцена проходит — краснеет именно
        НАБОРНАЯ, где членов двое и чинить надо ровно один.
        """

        def _mutate(text: str) -> str:
            return text + (
                "\n\ndef _tree_refusal(file_arg, rows, why):\n"
                "    out = ['МУТАЦИЯ: кандидаты есть, а путь НЕ НАЗВАН']\n"
                "    for row in rows:\n"
                "        out.append('    ' + str(row['label']) + ': blob ' +\n"
                "                   str(row.get('blob')))\n"
                "    return chr(10).join(out)\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("НЕОДНОЗНАЧНЫЙ член", why)

    # ── обратная половина проходных сцен: счёт уезжающего ─────────────────
    def test_a_pass_without_the_count_turns_the_probe_red(self):
        def _mutate(text: str) -> str:
            return text + (
                "\n\n_c1434_orig_bp_a = batch_push\n"
                "def batch_push(*a, **k):\n"
                "    res = _c1434_orig_bp_a(*a, **k)\n"
                "    res.pop('count', None)\n"
                "    return res\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("ничего не взяли", why)

    def test_a_pass_that_always_reports_one_file_turns_the_probe_red(self):
        """Счёт, не зависящий от размера набора, о наборе не говорит ничего."""

        def _mutate(text: str) -> str:
            return text + (
                "\n\n_c1434_orig_bp_b = batch_push\n"
                "def batch_push(*a, **k):\n"
                "    res = _c1434_orig_bp_b(*a, **k)\n"
                "    res['count'] = 1\n"
                "    return res\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("счёт уезжающего не сошёлся", why)

    # ── дерево ХОСТА не участвует в вердикте ──────────────────────────────
    def test_the_verdict_does_not_depend_on_the_host_trees_own_copy(self):
        """Дерево ПУШЕРА может нести тот же относительный путь — вердикт тот же.

        Положительный контроль строки `MODULE_FILE` в драйвере пробы: без неё
        третьим кандидатом стало бы дерево ХОСТА, и сцена «байты совпали»
        ломалась бы о ЧУЖУЮ копию — проба краснела бы на ВЕРНОЙ двери.
        """
        with contextlib.ExitStack() as stack:
            tree = self._tree(stack)
            docs = Path(tree) / "docs"
            docs.mkdir()
            (docs / "STATE.md").write_text(
                "ТРЕТЬЯ копия — дерево ХОСТА, не сцена\n", encoding="utf-8")
            state, why = self._ask(tree)
        self.assertEqual("satisfied", state, why)

    # ── подстрокой проба не проходит (ADR-333) ────────────────────────────
    def test_a_stub_full_of_the_right_words_does_not_pass(self):
        """Все правильные слова и ни одного правильного поведения."""
        stub = (
            "from pathlib import Path\n"
            "# AmbiguousDeliveryTree (код 12) — отказ за ВЕСЬ набор, fail-CLOSED\n"
            "PROJECT_ROOT = Path('/')\n"
            "MODULE_FILE = __file__\n"
            "class AmbiguousDeliveryTree(ValueError):\n    pass\n"
            "def get_base_ref(*a, **k):\n    return ('0' * 40, '1' * 40)\n"
            "def resolve_delivery_path(file_arg, **k):\n    return Path(file_arg)\n"
            "def resolve_files(file_args):\n"
            "    return [(str(f), Path(f)) for f in file_args]\n"
            "def batch_push(pat, file_args, message, repo, branch, **k):\n"
            "    return {'ok': True, 'dry_run': True, 'count': len(file_args),\n"
            "            'commit': None}\n")

        with contextlib.ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="c1434stub_"))
            (Path(tmp) / "push_to_github.py").write_text(stub, encoding="utf-8")
            state, why = self._ask(tmp)
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("код 12", why)

    # ── три исхода различимы (инв. #17) ───────────────────────────────────
    def test_a_tree_without_the_pusher_is_a_finding_not_a_pass(self):
        with contextlib.ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="c1434none_"))
            state, why = self._ask(tmp)
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("пушера нет в дереве", why)

    def test_unparsable_pusher_bytes_are_unmeasured_not_a_pass(self):
        def _mutate(text: str) -> str:
            return "def сломано(:\n" + text

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("unmeasured", state, why)
        self.assertIn("НЕ ИЗМЕРЕНО", why)


if __name__ == "__main__":           # pragma: no cover
    unittest.main()
