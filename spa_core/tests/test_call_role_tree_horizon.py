"""ГОРИЗОНТ двери роли ЗОВА — ВХОД, и умолчание НАЗВАНО (ADR-1297).

ADR-1296 дал двери роли ЗОВА третий исход и оставил ВЕРХ ВИЛКИ — 84 зова на
неразобранной позиции. Замер #1478 назвал причину: цепь родителей строилась от
САМОГО ЗОВА, и **65 из 84** упирались не в код, а в ГОРИЗОНТ читателя. Роль
СТРОИТЕЛЯ пути решается ВЫШЕ зова: цепь
`tool = os.path.join(root, rel); subprocess.run([…, tool])` целиком лежит за
горизонтом, а ветка `ast.Assign` самой двери была для ЭТОГО читателя
НЕДОСТИЖИМА по грамматике — оттого и «не разобрано».

Каждая проверка здесь — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ одного звена: порви звено, и
краснеет ровно она. Обратная половина предъявляется той же сценой: вход НЕ
НАЗВАН ⇒ третий исход, вход НАЗВАН ⇒ ответ, и это два разных утверждения об
одних и тех же байтах.

Время, pid, сеть и подпроцессы здесь не участвуют вовсе: сцены — исходный текст,
разбираемый `ast`.
"""
from __future__ import annotations

import ast
import os
import pathlib
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_REL = "scripts/demo_prober.py"
_PATHS = frozenset({_REL, "demo_prober.py"})
_REPO = pathlib.Path(__file__).resolve().parents[2]

#: Честная цепь: строитель пути → имя → бегун. Роль решается ВЫШЕ зова `join`.
_HONEST = (f'import os, subprocess, sys\n'
           f'tool = os.path.join(root, "{_REL}")\n'
           f'subprocess.run([sys.executable, tool])\n')
#: Та же форма, но имя идёт ТОЛЬКО в утверждение — упоминание, не инструмент.
_DATA = (f'import os\n'
         f'tool = os.path.join(root, "{_REL}")\n'
         f'self.assertIn(tool, rows)\n')


def _call(source: str, tail: str) -> ast.Call:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            got = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else "")
            if got == tail:
                return node
    raise AssertionError(f"сцена не собрана: зова `{tail}` в ней нет")


def _pair(source: str, tail: str):
    """Зов и его ДЕРЕВО — горизонт нельзя назвать, не удержав дерево."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            got = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else "")
            if got == tail:
                return node, tree
    raise AssertionError(f"сцена не собрана: зова `{tail}` в ней нет")


class TheHorizonOfTheCallRoleDoorIsAnInput(unittest.TestCase):
    """Обе половины: вход НЕ НАЗВАН ⇒ третий исход · НАЗВАН ⇒ ответ."""

    def test_an_unnamed_horizon_leaves_the_path_builder_unread(self):
        role, why = kmp.instrument_call_role(
            _call(_HONEST, "join"), set(), set(), _PATHS)
        self.assertEqual(kmp.ROLE_UNREAD, role, why)

    def test_an_unnamed_horizon_says_so_in_the_reason(self):
        """Без приписки «не измерено» неотличимо от «измерено и пусто» (инв. #17)."""
        _role, why = kmp.instrument_call_role(
            _call(_HONEST, "join"), set(), set(), _PATHS)
        self.assertIn(kmp.HORIZON_UNNAMED, why)
        self.assertIn(kmp.HORIZON_EXHAUSTED, why)

    def test_a_named_horizon_resolves_the_honest_chain_to_a_tool(self):
        call, tree = _pair(_HONEST, "join")
        role, why = kmp.instrument_call_role(
            call, set(), set(), _PATHS, scope=tree,
            par=kmp._role_parents(tree))
        self.assertEqual(kmp.ROLE_TOOL, role, why)

    def test_a_named_horizon_resolves_an_assertion_only_path_to_a_mention(self):
        """Вход разрешает вилку в ОБЕ стороны — иначе это не замер, а сдвиг."""
        call, tree = _pair(_DATA, "join")
        role, why = kmp.instrument_call_role(
            call, set(), set(), _PATHS, scope=tree,
            par=kmp._role_parents(tree))
        self.assertEqual(kmp.ROLE_MENTION, role, why)

    def test_the_named_horizon_does_not_change_an_already_decided_role(self):
        """Решённое горизонтом-зовом не переигрывается: бегун остаётся бегуном."""
        source = (f'import subprocess, sys\n'
                  f'subprocess.run([sys.executable, "{_REL}"])\n')
        call, tree = _pair(source, "run")
        blind, _ = kmp.instrument_call_role(call, set(), set(), _PATHS)
        named, why = kmp.instrument_call_role(
            call, set(), set(), _PATHS, scope=tree, par=kmp._role_parents(tree))
        self.assertEqual(kmp.ROLE_TOOL, blind)
        self.assertEqual(kmp.ROLE_TOOL, named, why)

    def test_a_named_horizon_without_the_call_is_its_own_third_outcome(self):
        """Молчаливый откат ответил бы о горизонте, которого никто не называл."""
        other = ast.parse("x = 1\n")
        role, why = kmp.instrument_call_role(
            _call(_HONEST, "join"), set(), set(), _PATHS,
            scope=other, par=kmp._role_parents(other))
        self.assertEqual(kmp.ROLE_UNREAD, role, why)
        self.assertEqual(kmp.HORIZON_MISSES_THE_CALL, why)

    def test_an_exhausted_horizon_under_a_container_fails_closed(self):
        """До #1478 здесь стоял `ROLE_MENTION` — fail-OPEN ровно в ту сторону,
        против которой написан инв. #17: контейнер пересекает и
        `subprocess.run([sys.executable, <путь>])`, а бегун стои́т ВЫШЕ."""
        source = f'import os\nos.path.join(root, *[ "{_REL}" ])\n'
        role, why = kmp.instrument_call_role(
            _call(source, "join"), set(), set(), _PATHS)
        self.assertEqual(kmp.ROLE_UNREAD, role, why)
        self.assertIn(kmp.HORIZON_EXHAUSTED_IN_CONTAINER, why)

    def test_the_reason_of_a_foreign_call_is_not_blamed_on_the_horizon(self):
        """Приписка идёт ТОЛЬКО причинам горизонта: «аргумент чужого зова»
        неразобран по СВОЕЙ причине, и назвать его горизонтом значило бы
        обещать починку, которой вход не даёт (замер #1478: 19 из 84)."""
        source = f'_load("{_REL}")\n'
        role, why = kmp.instrument_call_role(
            _call(source, "_load"), set(), set(), _PATHS)
        self.assertEqual(kmp.ROLE_UNREAD, role, why)
        self.assertNotIn(kmp.HORIZON_UNNAMED, why)


class TheMapIsACacheOfTheNamedHorizonNotTheHorizon(unittest.TestCase):
    """`par` без `scope` НЕ ПРИНИМАЕТСЯ — иначе вышла бы неразличимость.

    Карта родителей ДЕРЕВА при неназванном горизонте везёт цепь ВЫШЕ зова, а
    причина остаётся причиной НЕназванного горизонта: поведение названного
    горизонта под вывеской неназванного (инв. #17).
    """

    def test_a_tree_map_without_a_named_scope_does_not_move_the_verdict(self):
        call, tree = _pair(_HONEST, "join")
        par = kmp._role_parents(tree)
        bare, bare_why = kmp.instrument_call_role(call, set(), set(), _PATHS)
        sneaky, sneaky_why = kmp.instrument_call_role(
            call, set(), set(), _PATHS, par=par)
        self.assertEqual(bare, sneaky, sneaky_why)
        self.assertEqual(bare_why, sneaky_why)
        self.assertEqual(kmp.ROLE_UNREAD, sneaky)
        self.assertIn(kmp.HORIZON_UNNAMED, sneaky_why)

    def test_the_map_is_accepted_as_a_cache_when_the_scope_is_named(self):
        """Обратная половина: с НАЗВАННЫМ горизонтом карта принимается и даёт
        тот же ответ, что и построенная дверью самостоятельно."""
        call, tree = _pair(_HONEST, "join")
        with_cache, _ = kmp.instrument_call_role(
            call, set(), set(), _PATHS, scope=tree, par=kmp._role_parents(tree))
        without_cache, why = kmp.instrument_call_role(
            call, set(), set(), _PATHS, scope=tree)
        self.assertEqual(kmp.ROLE_TOOL, with_cache)
        self.assertEqual(with_cache, without_cache, why)


class TheWrapperForwardsTheHorizonItDoesNotInventOne(unittest.TestCase):
    """Второе умолчание на один вопрос = два ответа под одним словом (#274)."""

    def test_the_wrapper_keeps_the_builder_bound_when_the_horizon_is_unnamed(self):
        self.assertTrue(kmp.is_instrument_call(
            _call(_HONEST, "join"), set(), set(), _PATHS))

    def test_the_wrapper_passes_the_named_horizon_through(self):
        call, tree = _pair(_DATA, "join")
        par = kmp._role_parents(tree)
        self.assertTrue(kmp.is_instrument_call(call, set(), set(), _PATHS))
        self.assertFalse(kmp.is_instrument_call(
            call, set(), set(), _PATHS, scope=tree, par=par))

    def test_the_wrapper_holds_no_copy_of_the_parse(self):
        tree = ast.parse((_REPO / "spa_core" / "monitoring"
                          / "known_member_probe_census.py").read_text(
                              encoding="utf-8"))
        fn = next(node for node in ast.walk(tree)
                  if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.name == "is_instrument_call")
        forwarded = False
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            got = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else "")
            if got == "instrument_call_role":
                forwarded = "scope" in {kw.arg for kw in node.keywords}
        self.assertTrue(forwarded,
                        "обёртка не пробрасывает горизонт в дверь роли")


class TheReadersNameTheHorizon(unittest.TestCase):
    """Вход без читателя — тишина: отказ, которого никто не спрашивает."""

    @staticmethod
    def _names_horizon(path: pathlib.Path, fn_name: str, callee_tail: str) -> bool:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        fn = next((node for node in ast.walk(tree)
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and node.name == fn_name), None)
        if fn is None:
            return False
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            got = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else "")
            if got == callee_tail and "scope" in {
                    kw.arg for kw in node.keywords}:
                return True
        return False

    def test_the_helper_seeder_names_the_horizon(self):
        self.assertTrue(self._names_horizon(
            _REPO / "spa_core/monitoring/known_member_probe_census.py",
            "_helpers_reaching_instrument", "is_instrument_call"))

    def test_the_battery_probe_reader_names_the_horizon(self):
        self.assertTrue(self._names_horizon(
            _REPO / "spa_core/monitoring/known_member_probe_census.py",
            "probes_in_battery", "_tainted_by_live_answer"))

    def test_the_candidate_root_census_names_the_horizon(self):
        self.assertTrue(self._names_horizon(
            _REPO / "spa_core/monitoring/probe_candidate_root_census.py",
            "sites_of_test", "is_instrument_call"))

    def test_the_population_prober_names_the_horizon(self):
        self.assertTrue(self._names_horizon(
            _REPO / "scripts/instrument_call_role_census.py",
            "measure", "instrument_call_role"))


class TheHorizonArithmeticHoldsItsIdentities(unittest.TestCase):
    """Ось горизонта — АРИФМЕТИКА, и у неё обязан быть свой убийца.

    Без тождеств прибор мог бы печатать любое число: «разрешил 27» и «вилка
    была 29 … 113» суть ВЫВОДИ́МЫЕ величины, а не отдельные наблюдения.
    """

    @staticmethod
    def _axis(*args):
        import importlib.util
        import sys as _sys
        path = _REPO / "scripts" / "instrument_call_role_census.py"
        spec = importlib.util.spec_from_file_location("spa_icr_axis", path)
        mod = importlib.util.module_from_spec(spec)
        _sys.modules["spa_icr_axis"] = mod
        spec.loader.exec_module(mod)
        return mod.horizon_axis(*args)

    def test_resolved_total_is_the_sum_of_its_two_genera(self):
        axis = self._axis(31, 57, 25, 2, 84, 65)
        self.assertEqual(27, axis["resolved_total"])

    def test_a_resolved_mention_came_into_the_subject_so_the_blind_count_is_lower(self):
        """Упоминание, разрешённое горизонтом, без него в предмете НЕ БЫЛО."""
        axis = self._axis(31, 57, 25, 2, 84, 65)
        self.assertEqual(29, axis["blind_subject_count"])

    def test_both_forks_are_subject_plus_unread(self):
        """Одно тождество на обе вилки: верх = предмет + неразобранное."""
        axis = self._axis(31, 57, 25, 2, 84, 65)
        self.assertEqual(88, axis["fork_top"])
        self.assertEqual(113, axis["blind_fork_top"])

    def test_a_zero_resolution_keeps_both_forks_equal(self):
        """Обратная половина: горизонт не разрешил ничего ⇒ вилки СОВПАДАЮТ,
        и это ЗАМЕР нуля, а не отсутствие оси."""
        axis = self._axis(31, 84, 0, 0, 84, 65)
        self.assertEqual(0, axis["resolved_total"])
        self.assertEqual(axis["fork_top"], axis["blind_fork_top"])
        self.assertEqual(31, axis["blind_subject_count"])


class ThePopulationIsTheDifferenceOfTwoHorizons(unittest.TestCase):
    """Живое дерево, ОДИН объявленный прибор — быстрая сцена для тождества.

    Население класса есть РАЗНИЦА двух ответов одной двери, и у разницы есть
    тождество: всё, что горизонт-зов оставил неразобранным, либо осталось
    неразобранным, либо РАЗРЕШЕНО названным горизонтом. Без него прибор мог бы
    объявить населением любой зов — в том числе уже решённый.
    """

    @classmethod
    def setUpClass(cls):
        import importlib.util
        import sys as _sys
        path = _REPO / "scripts" / "instrument_call_role_census.py"
        spec = importlib.util.spec_from_file_location("spa_icr_live", path)
        mod = importlib.util.module_from_spec(spec)
        _sys.modules["spa_icr_live"] = mod
        spec.loader.exec_module(mod)
        cls.report = mod.measure(
            _REPO, subjects=["scripts/consume_office_reports.py"])

    def test_the_blind_unread_splits_into_still_unread_and_resolved(self):
        r = self.report
        hz = r["horizon"]
        self.assertEqual(hz["blind_unread"],
                         r["roles"][kmp.ROLE_UNREAD] + hz["resolved_total"],
                         "населением объявлен зов, которого горизонт-зов не "
                         "оставлял неразобранным")

    def test_the_resolved_set_is_not_the_whole_call_set(self):
        """Обратная половина: разрешённое — ПОДМНОЖЕСТВО, а не весь набор."""
        r = self.report
        self.assertLess(r["horizon"]["resolved_total"], r["calls"])

    def test_every_resolved_row_names_its_blind_reason(self):
        """Выигрыш названного горизонта обязан быть ПРИПИСАН горизонту.

        ⚠️ ПРАВКА ТЕСТА НАМЕРЕННАЯ (инв. #16, цикл #1481, ADR-1300), и она
        РАСШИРЯЕТ перечень причин, а не снимает проверку. До ADR-1300 у горизонта
        было РОВНО ОДНО действие — подъём по цепи родителей выше зова, — и
        слепая причина любой разрешённой строки несла `HORIZON_UNNAMED`. С
        ADR-1300 у него появилось ВТОРОЕ: карта горизонта есть единственное, чем
        видно ТЕЛО помощника, поэтому без названного горизонта поток параметра
        слеп по СВОЕЙ причине (`PARAM_HOP_NO_DEF`) — замер #1481: 8 строк из 34
        разрешены именно так. Перечень ЗАКРЫТ: строка, разрешённая горизонтом по
        причине ВНЕ его, по-прежнему краснит контроль.
        """
        supplied = (kmp.HORIZON_UNNAMED, kmp.PARAM_HOP_NO_DEF)
        for row in self.report["horizon_rows"]:
            self.assertTrue(any(why in row["blind_why"] for why in supplied),
                            row)
            self.assertNotEqual(kmp.ROLE_UNREAD, row["role"], row)


class TheProbeReadsTheDoorNotTheState(unittest.TestCase):
    """Проба приёмки объявлена и зелена на ПОЧИНЕННОЙ двери."""

    def test_the_probe_is_registered_and_satisfied_here(self):
        from spa_core.monitoring import card_acceptance as ca
        self.assertIn("the_role_doors_horizon_is_an_input", ca.PROBES)
        verdict, why = ca.PROBES["the_role_doors_horizon_is_an_input"](
            None, repo_root=str(_REPO))
        self.assertEqual(ca.SATISFIED, verdict, why)

    def test_the_probe_refuses_an_argument_as_a_third_outcome(self):
        from spa_core.monitoring import card_acceptance as ca
        verdict, why = ca.PROBES["the_role_doors_horizon_is_an_input"](
            "some/file.py", repo_root=str(_REPO))
        self.assertEqual(ca.UNMEASURED, verdict, why)

    def test_the_probe_names_a_missing_door_rather_than_passing(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="horizon_probe_") as tmp:
            from spa_core.monitoring import card_acceptance as ca
            verdict, why = ca.PROBES["the_role_doors_horizon_is_an_input"](
                None, repo_root=tmp)
            self.assertEqual(ca.NOT_SATISFIED, verdict, why)
            self.assertIn("детектора нет", why)


class TheProbeRedsOnEachBrokenLink(unittest.TestCase):
    """ОБРАТНАЯ ПОЛОВИНА пробы: на КАЖДОМ порванном звене она краснеет.

    Проба, зелёная только на починенной двери, доказывает лишь то, что дверь
    сегодня цела. Сцена даёт ей одноразовое дерево с ОДНИМ названным разрывом и
    требует `not_satisfied` — иначе мутация, снявшая внутреннюю проверку пробы,
    выжила бы при всех зелёных (урок #1385/#1407: мутация без РАЗЛИЧАЮЩЕЙ сцены
    выживает).
    """

    #: Разрыв → (файл, якорь, подмена). Якорь обязан быть УНИКАЛЕН в файле.
    BREAKS = {
        "горизонт принят и ПРОИГНОРИРОВАН": (
            "spa_core/monitoring/known_member_probe_census.py",
            "    horizon: ast.AST = call if scope is None else scope",
            "    horizon: ast.AST = call"),
        "третий исход ПЕРЕСТАЛ называть горизонт": (
            "spa_core/monitoring/known_member_probe_census.py",
            '                return ROLE_UNREAD, f"{why} — {HORIZON_UNNAMED}"',
            "                return ROLE_UNREAD, why"),
        "горизонт без зова молча откатывается": (
            "spa_core/monitoring/known_member_probe_census.py",
            "    elif call not in par:\n        return ROLE_UNREAD, HORIZON_MISSES_THE_CALL",
            "    elif False:\n        return ROLE_UNREAD, HORIZON_MISSES_THE_CALL"),
        "обёртка НЕ пробрасывает горизонт": (
            "spa_core/monitoring/known_member_probe_census.py",
            ("    return instrument_call_role(call, mods, funcs, path_strs,\n"
             "                                scope=scope, par=par)[0] != ROLE_MENTION"),
            "    return instrument_call_role(call, mods, funcs, path_strs)[0] != ROLE_MENTION"),
        # Разрыв, РАЗЛИЧАЮЩИЙ направления: инструмент по-прежнему разрешается,
        # а УПОМИНАНИЕ — нет. Без него мутация, снявшая у пробы требование
        # «вход разрешает вилку и ВНИЗ», выживает при всех зелёных (замер
        # первого прогона #1478: M17 ВЫЖИЛА).
        # ⚠️ ЯКОРЬ ПЕРЕПИСАН #1480. Прежняя его редакция
        # (`return ROLE_MENTION if saw_claim else None`) в ДОСТАВЛЕННОЙ двери не
        # существует ни одной строкой — форма жила в дереве `c1478`, а на
        # `origin/main` приехала другая. Поэтому шестой разрыв был ИНЕРТЕН: сцена
        # не собиралась, и `main` нёс красный подтест с 18.12 (замер #1480 на
        # чистой вершине 92624ad9b: `1 failed, 29 passed, 5 subtests`). Это
        # ПОЧИНКА ФИКСТУРЫ, а не ослабление: разрыв тот же — названный горизонт
        # перестаёт разрешать УПОМИНАНИЕ, — и он снова КРАСНИТ пробу.
        "названный горизонт перестал разрешать УПОМИНАНИЕ": (
            "spa_core/monitoring/known_member_probe_census.py",
            "    if saw_claim:\n        return ROLE_MENTION, \"\"",
            "    if False:\n        return ROLE_MENTION, \"\""),
        "прибор населения НЕ называет горизонт": (
            "scripts/instrument_call_role_census.py",
            ("                role, why = mod.instrument_call_role(\n"
             "                    call, mods, funcs, path_strs, scope=tree, par=par)"),
            ("                role, why = mod.instrument_call_role(\n"
             "                    call, mods, funcs, path_strs)")),
    }

    #: Файлы, без которых пробе нечего читать. Копируются ЦЕЛИКОМ — проба
    #: спрашивает дерево, а не отдельный модуль.
    NEEDED = (
        "spa_core/monitoring/known_member_probe_census.py",
        "scripts/instrument_call_role_census.py",
    )

    def _scene(self, rel: str, old: str, new: str) -> str:
        import shutil
        import tempfile
        root = tempfile.mkdtemp(prefix="horizon_break_")
        self.addCleanup(shutil.rmtree, root, True)
        for name in self.NEEDED:
            dst = os.path.join(root, name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(str(_REPO / name), dst)
        target = pathlib.Path(root) / rel
        src = target.read_text(encoding="utf-8")
        self.assertEqual(1, src.count(old),
                         f"якорь разрыва не уникален в {rel} — сцена не собрана")
        target.write_text(src.replace(old, new), encoding="utf-8")
        return root

    def test_the_scene_itself_is_green_before_any_break(self):
        """КАНАРЕЙКА: проба читает ДЕРЕВО СЦЕНЫ, а не репозиторий.

        Без неё «краснеет на разрыве» было бы неотличимо от «краснеет на любом
        одноразовом дереве».
        """
        from spa_core.monitoring import card_acceptance as ca
        root = self._scene(self.NEEDED[0], "ROLE_TOOL = \"tool\"",
                           "ROLE_TOOL = \"tool\"")
        verdict, why = ca.PROBES["the_role_doors_horizon_is_an_input"](
            None, repo_root=root)
        self.assertEqual(ca.SATISFIED, verdict, why)

    def test_every_broken_link_turns_the_probe_red(self):
        from spa_core.monitoring import card_acceptance as ca
        for label, (rel, old, new) in sorted(self.BREAKS.items()):
            with self.subTest(разрыв=label):
                root = self._scene(rel, old, new)
                verdict, why = ca.PROBES["the_role_doors_horizon_is_an_input"](
                    None, repo_root=root)
                self.assertEqual(ca.NOT_SATISFIED, verdict,
                                 f"разрыв «{label}» пробу НЕ покраснел: {why}")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
