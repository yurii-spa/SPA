# -*- coding: utf-8 -*-
"""Приёмка пробы `push_file_refuses_both_of_its_delivery_codes` (ADR-1264).

Предмет — находка ADR-1263 (цикл #1432): замер `--axis code` схлопнул вилку
ADR-1251 в **2…2** и назвал предмет поимённо — `batch_push` (коды 4, 6, 11, 12)
и `push_file` (11, 12). Утверждение замера: сломай любую из этих дверей в
fail-OPEN — и ни одна из 243 зарегистрированных проб вердикта не сменит.

Батарея отвечает на ОДИН вопрос: **различает** ли новая проба оба кода
`push_file`. Контроль идёт в ОБЕ стороны (ADR-333):

* целый контур ⇒ `satisfied`;
* дверь ПРОГЛОТИЛА код 12 (`AmbiguousDeliveryTree`) ⇒ КРАСНО, и причина
  называет именно этот код;
* дверь ПРОГЛОТИЛА код 11 (`DeliveryBytesDrifted`) ⇒ КРАСНО;
* дверь отказывает ВСЕГДА ⇒ КРАСНО. Без этой половины «проба видит отказ» было
  бы тавтологией: дверь, кричащая на всё, не различает ничего;
* отказ БЕЗ напечатанных чисел ⇒ КРАСНО: «не тот файл» неотличимо от «файла
  нет», и перемерить отказ нечем;
* заглушка, в которой есть ВСЕ правильные слова и ни одного правильного
  поведения, ⇒ КРАСНО (проба не проходит подстрокой);
* пушера в дереве нет ⇒ `not_satisfied` — находка о дереве доставки;
* байты пушера не разбираются ⇒ `unmeasured` с названной причиной, и НИКОГДА
  не «прошло».

**Байты мутации берутся ЕДИНСТВЕННОЙ дверью прибора**
(`delivery_door_mutation_probe.apply_per_site`, ADR-1266), своей копии подписи
двери здесь НЕТ: разойдись копия с кодом — мутация «не применилась» молча, и
третий исход читался бы как «различает» (граница названа в карточке
`inbox-shest-kodov-otkaza-dostavki-batch-push-p`).

Времени в тестах нет; номеров процессов нет; имя ветки сцен объявлено входом
внутри самой пробы (`git init -b main`) — три двери хоста закрыты
(`.claude/rules/deployment.md`). Живое дерево не трогается: мутируется КОПИЯ
пушера в одноразовом каталоге.
"""
import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
PUSHER = _ROOT / "push_to_github.py"
TOOL = _ROOT / "scripts" / "delivery_door_mutation_probe.py"
PROBE_NAME = "push_file_refuses_both_of_its_delivery_codes"
DOOR = "push_file"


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


class PushFileCodeProbe(unittest.TestCase):
    """Каждая сцена — одноразовая КОПИЯ пушера, живое дерево не трогается."""

    @classmethod
    def setUpClass(cls):
        if not PUSHER.is_file():                   # pragma: no cover
            raise unittest.SkipTest("пушера нет в дереве")
        cls.tool = _load(TOOL, "_c1433_ddmp")

    def _tree(self, stack, mutate=None) -> str:
        """Одноразовое дерево с КОПИЕЙ пушера; `mutate(text) -> text`."""
        tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="c1433_"))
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
        import contextlib
        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack))
        self.assertEqual("satisfied", state, why)
        # Оба кода НАЗВАНЫ в вердикте: «прошло» без имён нечем перемерить.
        self.assertIn("AmbiguousDeliveryTree", why)
        self.assertIn("DeliveryBytesDrifted", why)

    # ── обратная половина: дверь проглотила РОВНО один код ─────────────────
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
        self._assert_some_site_turns_red("AmbiguousDeliveryTree", "код 12")

    def test_swallowing_the_bytes_drift_code_turns_the_probe_red(self):
        self._assert_some_site_turns_red("DeliveryBytesDrifted", "код 11")

    def test_the_verdict_does_not_depend_on_the_host_trees_own_copy(self):
        """Дерево ПУШЕРА может нести тот же относительный путь — вердикт тот же.

        Сцена закрывает ДЫРУ, найденную мутационным прогоном #1433: мутация
        «не подменять `MODULE_FILE`» ВЫЖИВАЛА, потому что во всех прежних
        сценах пушер лежал в ПУСТОМ каталоге и третий кандидат не появлялся ни
        разу. В реестре же проба зовётся с `repo_root` НАСТОЯЩЕГО дерева, где
        `docs/STATE.md` ЕСТЬ, — и без подмены сцена «байты совпали» ломалась бы
        о ЧУЖУЮ копию, то есть проба краснела бы на ВЕРНОЙ двери.
        """
        import contextlib
        with contextlib.ExitStack() as stack:
            tree = self._tree(stack)
            docs = Path(tree) / "docs"
            docs.mkdir()
            (docs / "STATE.md").write_text(
                "ТРЕТЬЯ копия — дерево ХОСТА, не сцена\n", encoding="utf-8")
            state, why = self._ask(tree)
        self.assertEqual("satisfied", state, why)

    # ── обратная половина: дверь кричит на ВСЁ ─────────────────────────────
    def test_a_door_that_refuses_everything_turns_the_probe_red(self):
        """Дверь, отказывающая и СОВПАВШИМ байтам, не различает ничего.

        Переопределение дописывается в КОНЕЦ модуля и перекрывает прежнее
        имя — якорь при этом не нужен вовсе, то есть сцена не зависит ни от
        одной подписи пушера.
        """
        import contextlib

        def _mutate(text: str) -> str:
            # Отказ добавляется ТОЛЬКО там, где настоящая дверь ПРОШЛА: иначе
            # сцена сорвалась бы на соседней проверке (отказ без blob-ов), и
            # «кричит на всё» мерилось бы не тем клапаном.
            return text + (
                "\n\n_c1433_orig_resolve = resolve_delivery_path\n"
                "def resolve_delivery_path(file_arg, **kw):\n"
                "    out = _c1433_orig_resolve(file_arg, **kw)\n"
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
        import contextlib

        def _mutate(text: str) -> str:
            return text + (
                "\n\ndef _tree_refusal(file_arg, rows, why):\n"
                "    return 'МУТАЦИЯ: отказ без единого числа'\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("blob", why)

    def test_a_drift_refusal_without_both_digests_turns_the_probe_red(self):
        import contextlib

        def _mutate(text: str) -> str:
            return text + (
                "\n\ndef _refuse_drift(key, note):\n"
                "    raise DeliveryBytesDrifted('МУТАЦИЯ: разошлось, а чем — молчок')\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("слепков", why)

    # ── РОД отказа: «отказал» ≠ «отказал ЭТИМ кодом» ──────────────────────
    def test_a_different_exception_class_for_the_tree_code_turns_the_probe_red(self):
        """Отказ ДРУГИМ родом на вопрос о коде 12 не отвечает.

        Без этой сцены проба, принимающая ЛЮБОЕ исключение, прошла бы — и
        «дверь назвала дерево» стало бы неотличимо от «дверь упала по дороге».
        """
        import contextlib

        def _mutate(text: str) -> str:
            return text + (
                "\n\n_c1433_orig_resolve2 = resolve_delivery_path\n"
                "def resolve_delivery_path(file_arg, **kw):\n"
                "    if not Path(file_arg).is_absolute():\n"
                "        raise ValueError('МУТАЦИЯ: отказ ДРУГИМ родом')\n"
                "    return _c1433_orig_resolve2(file_arg, **kw)\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("код 12 НЕ ОТКАЗАЛ", why)
        self.assertIn("ValueError", why)

    def test_a_different_exception_class_for_the_drift_code_turns_the_probe_red(self):
        import contextlib

        def _mutate(text: str) -> str:
            return text + (
                "\n\ndef _refuse_drift(key, note):\n"
                "    raise ValueError('МУТАЦИЯ: разошлось, но род ДРУГОЙ')\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("код 11 НЕ ОТКАЗАЛ", why)
        self.assertIn("ValueError", why)

    def test_a_drift_door_that_refuses_untouched_bytes_turns_the_probe_red(self):
        """Сверка со слепком, кричащая и на НЕТРОНУТЫЕ байты, не различает ничего.

        Отказ добавляется ПОСЛЕ настоящего читателя: на подменённых байтах
        отвечает он сам (со своими слепками), поэтому сцена мерит именно
        обратную половину, а не соседний клапан.
        """
        import contextlib

        def _mutate(text: str) -> str:
            return text + (
                "\n\n_c1433_orig_rdb = read_delivery_bytes\n"
                "def read_delivery_bytes(abs_path):\n"
                "    data = _c1433_orig_rdb(abs_path)\n"
                "    if _DELIVERY_PIN['taken']:\n"
                "        raise DeliveryBytesDrifted(\n"
                "            'МУТАЦИЯ: кричу и на НЕТРОНУТЫЕ байты')\n"
                "    return data\n")

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("НЕТРОНУТЫХ", why)

    # ── подстрокой проба не проходит (ADR-333) ────────────────────────────
    def test_a_stub_full_of_the_right_words_does_not_pass(self):
        """Все правильные слова и ни одного правильного поведения.

        Заглушка НАЗЫВАЕТ оба исключения, печатает их имена в прозе и даже
        отдаёт blob-и — а отказа не делает ни одного. Проба, прошедшая такую
        заглушку, мерила бы текст, а не исход.
        """
        import contextlib
        stub = (
            "from pathlib import Path\n"
            "# AmbiguousDeliveryTree (код 12) · DeliveryBytesDrifted (код 11)\n"
            "PROJECT_ROOT = Path('/')\n"
            "MODULE_FILE = __file__\n"
            "class AmbiguousDeliveryTree(ValueError):\n    pass\n"
            "class DeliveryBytesDrifted(RuntimeError):\n    pass\n"
            "def get_file_sha(*a, **k):\n    return None\n"
            "def pin_delivery_bytes(file_args, **k):\n    return {'taken': True}\n"
            "def resolve_delivery_path(file_arg, **k):\n    return Path(file_arg)\n"
            "def push_file(pat, local_path, message, repo, **k):\n"
            "    return {'ok': True, 'path': str(local_path), 'action': 'create'}\n")

        with contextlib.ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="c1433stub_"))
            (Path(tmp) / "push_to_github.py").write_text(stub, encoding="utf-8")
            state, why = self._ask(tmp)
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("код 12", why)

    # ── три исхода различимы (инв. #17) ───────────────────────────────────
    def test_a_tree_without_the_pusher_is_a_finding_not_a_pass(self):
        import contextlib
        with contextlib.ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="c1433none_"))
            state, why = self._ask(tmp)
        self.assertEqual("not_satisfied", state, why)
        self.assertIn("пушера нет в дереве", why)

    def test_unparsable_pusher_bytes_are_unmeasured_not_a_pass(self):
        import contextlib

        def _mutate(text: str) -> str:
            return "def сломано(:\n" + text

        with contextlib.ExitStack() as stack:
            state, why = self._ask(self._tree(stack, _mutate))
        self.assertEqual("unmeasured", state, why)
        self.assertIn("НЕ ИЗМЕРЕНО", why)


if __name__ == "__main__":           # pragma: no cover
    unittest.main()
