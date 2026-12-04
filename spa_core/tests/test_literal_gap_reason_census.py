"""Сторож класса «ПРИЧИНА ПРОБЕЛА НАБРАНА ЛИТЕРАЛОМ» (ADR-1185).

Предмет назван живым заказом владельца «Portfolio CIO» (G1142 п. 5) как НЕ
НАЧАТЫЙ: «Население класса НЕ ИЗМЕРЕНО и нулём не считается: закрыта ОДНА
строка (`gaps["rt02"]`). Сколько ещё причин пробелов в дереве набраны
литералом — отдельный замер, и он НЕ НАЧАТ.»

**Каждая проверка здесь — положительный контроль, и центральная из них
воспроизводит НАСТОЯЩУЮ находку ADR-1184** (байты `5cfd7e94a^`). Контроль
нужен не для красоты: первая редакция признака «подлежащее приезжает
вычисляемым» спрашивала «читает ли выражение ХОТЬ ЧТО-НИБУДЬ» — и ОТВЕРГЛА
известного члена, потому что он несёт маркер в самом конце выражения, а
читает раньше. Поймал это ровно контроль ниже, а не рассуждение.

FROZEN-DATE-OK: no-literal-dates — ни одной литеральной даты в файле нет;
прибор часов не спрашивает вовсе (ни `datetime`, ни `time`), поэтому бомбы
календаря у этого набора нет по построению.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
CENSUS_PATH = REPO_ROOT / "scripts" / "literal_gap_reason_census.py"
BASELINE_PATH = REPO_ROOT / "scripts" / "literal_gap_reason_baseline.json"


def _load():
    spec = importlib.util.spec_from_file_location("spa_lgr_census", CENSUS_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["spa_lgr_census"] = mod
    spec.loader.exec_module(mod)          # type: ignore[union-attr]
    return mod


def _kind(mod, source: str) -> list[str]:
    """Род КАЖДОГО носителя в одном куске исходника — ответ спрашивается ЗНАЧЕНИЕМ."""
    tree = ast.parse(source)
    chains = mod.gating_chain(tree)
    tails = mod.guard_chain_fallthroughs(tree)
    return [mod.classify(expr, chains.get(id(stmt), []), id(stmt) in tails)[0]
            for _, _, expr, stmt in mod.carriers(tree)]


class TheProberExists(unittest.TestCase):

    def test_the_prober_and_its_declaration_are_both_in_the_tree(self):
        self.assertTrue(CENSUS_PATH.is_file(), f"нет прибора: {CENSUS_PATH}")
        self.assertTrue(BASELINE_PATH.is_file(), f"нет объявления: {BASELINE_PATH}")

    def test_the_outcome_vocabulary_is_closed_and_names_the_third_outcome(self):
        mod = _load()
        self.assertIn(mod.UNMEASURED, mod.KINDS,
                      "инв. #17: «не измерено» обязано быть ОТДЕЛЬНЫМ родом")
        self.assertEqual(mod.SUBJECT_KINDS, (mod.TYPED_UNCONDITIONAL,),
                         "предмет класса — РОВНО один род; расширение словаря "
                         "предмета есть смена вопроса")


class TheKnownMemberIsFound(unittest.TestCase):
    """Положительный контроль: НАСТОЯЩАЯ находка ADR-1184, байты ДО починки."""

    def test_the_real_pre_fix_bytes_of_adr_1184_are_the_subject(self):
        mod = _load()
        got = _kind(mod, mod.KNOWN_MEMBER_SOURCE)
        self.assertEqual(got, [mod.TYPED_UNCONDITIONAL],
                         "мера потеряла единственного известного члена — она "
                         f"отвечает на СВОЙ вопрос, а не на нужный (род {got})")

    def test_the_prober_refuses_when_it_loses_the_known_member(self):
        """Контроль САМОГО контроля: потеряв члена, прибор обязан ОТКАЗАТЬ."""
        mod = _load()
        mod.UNIVERSAL_NEGATIVE_MARKERS = ()       # мера ослеплена нарочно
        ok, detail = mod.known_member_found()
        self.assertFalse(ok, "ослеплённая мера доложила, что член найден")
        self.assertTrue(detail.strip(), "отказ обязан НАЗВАТЬ причину")

    def test_the_fixed_bytes_of_adr_1184_are_no_longer_the_subject(self):
        """Обратная половина: ПОЧИНЕННАЯ форма предметом быть не должна."""
        mod = _load()
        fixed = ('from spa_core.paper_trading.regime_journal import rt02_regime_reason\n'
                 'def f(base):\n'
                 '    gaps = {}\n'
                 '    gaps["rt02"] = rt02_regime_reason(base)\n')
        self.assertNotIn(mod.TYPED_UNCONDITIONAL, _kind(mod, fixed),
                         "причина, СЧИТАННАЯ у журнала, предметом быть не может")


class TheCliRefusesWhenTheMeasureIsBlind(unittest.TestCase):
    """Вердикт КОМАНДНОЙ СТРОКИ, а не только внутренней двери.

    Мутация «потерянный известный член больше не даёт отказа» ВЫЖИЛА в прогоне 1:
    ни одна сцена не спрашивала КОД ВОЗВРАТА при ослеплённой мере — проверялась
    только `known_member_found()`. «Дверь отвечает» и «прибор ОТКАЗЫВАЕТ» — два
    разных утверждения, и первое второго не влечёт.
    """

    def _code(self, mod, blind: bool) -> int:
        import contextlib, io
        saved = mod.UNIVERSAL_NEGATIVE_MARKERS
        try:
            if blind:
                mod.UNIVERSAL_NEGATIVE_MARKERS = ()
            with contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                return mod.main(["--repo-root", str(REPO_ROOT), "--json"])
        finally:
            mod.UNIVERSAL_NEGATIVE_MARKERS = saved

    def test_a_blind_measure_makes_the_cli_exit_two(self):
        mod = _load()
        self.assertEqual(self._code(mod, blind=True), 2,
                         "ослеплённая мера обязана дать НЕ ИЗМЕРЕНО (код 2), а не "
                         "ноль: «предмет пуст» неотличимо от «мера ничего не умеет»")

    def test_a_sighted_measure_makes_the_cli_exit_one_on_a_nonempty_subject(self):
        """Обратная половина: код 2 обязан РАЗЛИЧАТЬСЯ с нормальным вердиктом."""
        mod = _load()
        self.assertEqual(self._code(mod, blind=False), 1,
                         "на живом дереве предмет НЕ ПУСТ — вердикт обязан быть 1, "
                         "иначе код 2 ни от чего не отличается")


class TheSegmentAxisDiscriminates(unittest.TestCase):
    """Ось СЕГМЕНТА, а не выражения: обе половины обязаны отвечать ПО-РАЗНОМУ."""

    def test_a_claim_outside_the_ternary_is_the_subject(self):
        mod = _load()
        source = ('def f(x):\n'
                  '    gaps = {}\n'
                  '    gaps["k"] = ("предмет есть"\n'
                  '                 + (f" ({x})" if x else " и его нет")\n'
                  '                 + " — ряда не пишет никто")\n')
        self.assertEqual(_kind(mod, source), [mod.TYPED_UNCONDITIONAL])

    def test_a_claim_inside_the_ternary_branch_is_gated(self):
        """Живой код `discovery_step.py`: ветвь выбирает ТУ САМУЮ популяцию."""
        mod = _load()
        source = ('def f(cands):\n'
                  '    out = {}\n'
                  '    out.update(reason=("" if cands else\n'
                  '               "фид опрошен, ни один пул не прошёл пороги"))\n')
        self.assertEqual(_kind(mod, source), [mod.GATED])

    def test_an_interpolating_claim_is_still_the_subject(self):
        """Мерка «есть ли интерполяция» потеряла бы известного члена."""
        mod = _load()
        source = ('def f(n):\n'
                  '    reason = f"дней {n}, а ряда не пишет никто"\n')
        self.assertEqual(_kind(mod, source), [mod.TYPED_UNCONDITIONAL])


class TheGatingAxisDiscriminates(unittest.TestCase):

    def test_a_claim_under_an_if_is_gated(self):
        mod = _load()
        source = ('def f(rows):\n'
                  '    if not rows:\n'
                  '        reason = "ни одной разобранной записи — не измерено"\n')
        self.assertEqual(_kind(mod, source), [mod.GATED])

    def test_the_same_claim_without_the_if_is_the_subject(self):
        mod = _load()
        source = ('def f(rows):\n'
                  '    reason = "ни одной разобранной записи — не измерено"\n')
        self.assertEqual(_kind(mod, source), [mod.TYPED_UNCONDITIONAL])

    def test_the_condition_of_the_if_is_not_itself_a_gate(self):
        """Условие ЕСТЬ наблюдение, а не то, что наблюдением гейтится."""
        mod = _load()
        source = ('def f(rows):\n'
                  '    if probe(reason="ни один не наблюдён"):\n'
                  '        pass\n')
        self.assertEqual(_kind(mod, source), [mod.TYPED_UNCONDITIONAL])


class TheNamedFalsePositiveFormsAreRemoved(unittest.TestCase):
    """Три рода ложного срабатывания, измеренные на живом дереве 04.12."""

    def test_a_guard_chain_fallthrough_is_not_the_subject(self):
        mod = _load()
        source = ('def f(name, before):\n'
                  '    if name not in before["a"]:\n'
                  '        return "BORN", "файла не было"\n'
                  '    if name in before["b"]:\n'
                  '        return "OK", "вызывающий был"\n'
                  '    reason = "ни одна из причин не наблюдена — противоречиво"\n')
        self.assertEqual(_kind(mod, source), [mod.FALLTHROUGH])

    def test_the_same_tail_without_a_guard_chain_is_the_subject(self):
        """Обратная половина: без сторожей выше провала не существует."""
        mod = _load()
        source = ('def f(name, before):\n'
                  '    reason = "ни одна из причин не наблюдена — противоречиво"\n')
        self.assertEqual(_kind(mod, source), [mod.TYPED_UNCONDITIONAL])

    def test_a_quoted_claim_is_not_the_subject(self):
        mod = _load()
        source = ('def f():\n'
                  '    why = "текст карточки дословно: «у ADR его нет вовсе»"\n')
        self.assertEqual(_kind(mod, source), [mod.QUOTATION])

    def test_a_claim_whose_subject_arrives_computed_is_not_the_subject(self):
        mod = _load()
        source = ('def f(names):\n'
                  '    reason = f"ни один из {names} не подошёл"\n')
        self.assertEqual(_kind(mod, source), [mod.CUT_SUBJECT])

    def test_a_claim_at_the_end_of_the_expression_is_not_cut(self):
        """Та самая ошибка первой редакции: конец ВЫРАЖЕНИЯ ≠ продолжение чтением."""
        mod = _load()
        source = ('def f(x):\n'
                  '    reason = f"метка {x}; ряда не пишет никто"\n')
        self.assertEqual(_kind(mod, source), [mod.TYPED_UNCONDITIONAL])


class TheCarrierFormsAreMeasuredNotInvented(unittest.TestCase):
    """Перепись, не знающая формы носителя, отвечает о поверхности, которой не видела."""

    def test_the_subscript_assignment_family_is_seen(self):
        """665 носителей в 140 файлах — форму первая редакция меры НЕ ВИДЕЛА."""
        mod = _load()
        source = ('def f():\n'
                  '    out = {}\n'
                  '    out["reason"] = "ряда не пишет никто"\n')
        self.assertEqual(_kind(mod, source), [mod.TYPED_UNCONDITIONAL])

    def test_a_subscript_with_a_foreign_key_is_not_a_carrier(self):
        """Обратная половина: подписка по ЧУЖОМУ ключу носителем не является."""
        mod = _load()
        source = ('def f():\n'
                  '    out = {}\n'
                  '    out["title"] = "ряда не пишет никто"\n')
        self.assertEqual(_kind(mod, source), [])

    def test_every_declared_carrier_form_is_reachable(self):
        mod = _load()
        forms = {
            'gaps[k]': 'def f():\n gaps = {}\n gaps["k"] = "не пишет никто"\n',
            'return UNMEASURED': ('UNMEASURED = "u"\n'
                                  'def f():\n return UNMEASURED, "не пишет никто"\n'),
            'dict literal': 'def f():\n return {"why": "не пишет никто"}\n',
            'kwarg': 'def f():\n return g(reason="не пишет никто")\n',
            'plain name': 'def f():\n reason = "не пишет никто"\n',
            'subscript': 'def f():\n o = {}\n o["cause"] = "не пишет никто"\n',
        }
        for name, source in forms.items():
            with self.subTest(form=name):
                self.assertEqual(len(_kind(mod, source)), 1,
                                 f"объявленная форма носителя `{name}` мере НЕ ВИДНА")


class TheNarrowVocabularyRefusesLocalClaims(unittest.TestCase):
    """Утверждение о СВОЁМ зове — не предмет: его установила та же ветка."""

    def test_a_claim_about_this_call_carries_no_marker(self):
        mod = _load()
        for text in ("байты не прочитаны", "файл не разобран",
                     "не измерено: причина названа", "пусто", "отсутствует"):
            with self.subTest(text=text):
                self.assertEqual(mod.claim_markers(text), [],
                                 f"узкий словарь принял локальное утверждение: {text!r}")

    def test_a_universal_negative_claim_carries_a_marker(self):
        mod = _load()
        for text in ("ряда не пишет никто", "ни один не наблюдён",
                     "нигде не измеряется", "не срабатывал ни разу"):
            with self.subTest(text=text):
                self.assertTrue(mod.claim_markers(text),
                                f"словарь пропустил утверждение о популяции: {text!r}")


class TheThirdOutcomeIsDistinguishable(unittest.TestCase):

    def test_an_unparsed_file_is_unmeasured_and_the_exit_code_is_nonzero(self):
        mod = _load()
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_") as d:
            root = pathlib.Path(d)
            (root / "spa_core").mkdir()
            (root / "spa_core" / "broken.py").write_text("def f(:\n", encoding="utf-8")
            census = mod.measure_surface(root, ("spa_core",))
            self.assertEqual(len(census["unmeasured"]), 1,
                             "неразобранный файл обязан быть ОТДЕЛЬНЫМ исходом")
            self.assertTrue(census["unmeasured"][0]["reason"].strip(),
                            "«не измерено» обязано НАЗВАТЬ причину")
            # Зов идёт ПО ЖИВОМУ дереву с неразобранным файлом. Первая редакция
            # сцены звала прибор ПОСЛЕ выхода из `with`, то есть по СНЯТОМУ
            # дереву, — и мутация «`unmeasured` больше не даёт кода 2» ВЫЖИЛА:
            # код 2 приходил от «дерево не читается», а путь «не измерено»
            # сцена не трогала ВОВСЕ. Предмет мутации и предмет сцены обязаны
            # совпадать по ТОЙ оси, которую мутация двигает.
            self.assertEqual(mod.summarise(census)["subject"], 0,
                             "в сцене третьего исхода предмета быть не должно — "
                             "иначе код 1 неотличим от кода 2")
            code = subprocess.run(
                [sys.executable, str(CENSUS_PATH), "--repo-root", str(root)],
                capture_output=True, text=True, timeout=120).returncode
            self.assertEqual(code, 2, "НЕ ИЗМЕРЕНО обязано дать код 2, а не 0: "
                                      "предмета в сцене нет, и без третьего исхода "
                                      "прибор ответил бы «чисто»")

    def test_a_removed_tree_is_also_code_two_and_that_is_a_different_claim(self):
        """Обратная половина: «дерева нет» и «файл не разобран» — РАЗНЫЕ причины."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_gone_") as d:
            gone = pathlib.Path(d) / "never-existed"
        done = subprocess.run(
            [sys.executable, str(CENSUS_PATH), "--repo-root", str(gone)],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 2)
        self.assertIn("НЕ ИЗМЕРЕНО", done.stdout + done.stderr,
                      "причина обязана быть НАЗВАНА, а не только код")

    def test_a_missing_root_is_named_and_not_counted_as_empty(self):
        mod = _load()
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_") as d:
            census = mod.measure_surface(pathlib.Path(d), ("spa_core", "scripts"))
            self.assertEqual(sorted(census["roots_missing"]), ["scripts", "spa_core"],
                             "отсутствующий каталог охвата обязан быть НАЗВАН")


class TheDeclarationHoldsAgainstTheLiveTree(unittest.TestCase):
    """Храповик: база может ТОЛЬКО УМЕНЬШАТЬСЯ (инв. #16)."""

    def test_the_declaration_carries_its_own_contract(self):
        declared = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        for key in ("subject", "subject_bracket", "by_kind", "known_member",
                    "coverage_boundary", "second_question_not_measured",
                    "named_false_positive_forms", "subject_members"):
            self.assertIn(key, declared, f"объявление без `{key}` есть проза")
        low, high = declared["subject_bracket"]
        self.assertLessEqual(low, high)
        self.assertEqual(high, declared["subject"],
                         "верх вилки обязан быть ЗАМЕРОМ прибора")

    def test_the_live_subject_does_not_grow_past_the_declaration(self):
        mod = _load()
        declared = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        census = mod.measure_surface(REPO_ROOT, tuple(declared["roots"]))
        stats = mod.summarise(census)
        if census["unmeasured"]:
            self.fail("НЕ ИЗМЕРЕНО: файлы не разобраны — "
                      f"{census['unmeasured'][:3]}")
        self.assertLessEqual(
            stats["subject"], declared["subject"],
            f"класс ВЫРОС: {stats['subject']} против объявленных "
            f"{declared['subject']}. Дописывать строку в объявление ЗАПРЕЩЕНО "
            f"(инв. #16) — причина пробела обязана СЧИТАТЬСЯ у того, о чём она "
            f"говорит (ADR-1185)")

    def test_the_declaration_is_not_stale_by_more_than_the_ratchet_allows(self):
        """Объявление, которому нечем состариться вместе с деревом, есть проза."""
        mod = _load()
        declared = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        census = mod.measure_surface(REPO_ROOT, tuple(declared["roots"]))
        stats = mod.summarise(census)
        self.assertGreater(stats["by_kind"][mod.GATED], 0,
                           "ни одного носителя под наблюдением — мера ослепла")
        ok, detail = mod.known_member_found()
        self.assertTrue(ok, detail)


class TheAcceptanceProbeAsksEveryHalfItClaims(unittest.TestCase):
    """Сцены САМОЙ пробы приёмки, а не только переписи.

    Прогон мутаций 1 оставил ЧЕТЫРЕ выживших мутанта (M15…M18) — и ни один не был
    дефектом кода: у пробы НЕ БЫЛО НИ ОДНОЙ сцены. «Перепись проверена» и «проба
    проверена» — разные утверждения, и зелёный набор о первом ничего не говорит
    о втором.
    """

    MEMBER = ('def f(x):\n'
              '    reason = f"метка {x}; ряда не пишет никто"\n')

    def _scene(self, tmp: pathlib.Path, *, declared: dict | None = None,
               blind_control: bool = False) -> pathlib.Path:
        """Одноразовое дерево: перепись + объявление + ОДИН слепой носитель."""
        (tmp / "scripts").mkdir(parents=True, exist_ok=True)
        (tmp / "spa_core").mkdir(parents=True, exist_ok=True)
        census = CENSUS_PATH.read_text(encoding="utf-8")
        if blind_control:
            # Контроль ослеплённой меры подменён «всегда найден» — именно это и
            # обязана поймать половина пробы, снятая мутацией M15.
            census = census.replace(
                '    got = [classify(expr, chains.get(id(stmt), []), id(stmt) in tails)[0]\n'
                '           for _, _, expr, stmt in carriers(tree)]',
                '    got = [KNOWN_MEMBER_KIND]')
        (tmp / "scripts" / "literal_gap_reason_census.py").write_text(
            census, encoding="utf-8")
        (tmp / "spa_core" / "member.py").write_text(self.MEMBER, encoding="utf-8")
        base = {
            "roots": ["spa_core", "scripts"], "subject": 1, "subject_bracket": [1, 1],
            "by_kind": {}, "known_member": {}, "coverage_boundary": "—",
            "second_question_not_measured": "—", "named_false_positive_forms": {},
            "subject_members": ["spa_core/member.py:2"],
        }
        if declared is not None:
            base.update(declared)
            for key in [k for k, v in declared.items() if v is None]:
                base.pop(key, None)
        (tmp / "scripts" / "literal_gap_reason_baseline.json").write_text(
            json.dumps(base, ensure_ascii=False), encoding="utf-8")
        return tmp

    def _probe(self, root: pathlib.Path):
        from spa_core.monitoring.card_acceptance import PROBES
        return PROBES["literal_gap_reason_class_population_named"](
            None, repo_root=str(root))

    def test_a_faithful_scene_is_satisfied(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_p_") as d:
            status, why = self._probe(self._scene(pathlib.Path(d)))
        self.assertEqual(status, "satisfied", why)

    def test_a_grown_class_is_not_satisfied(self):
        """M16: проба обязана спрашивать РОСТ класса (инв. #16)."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_p_") as d:
            root = self._scene(pathlib.Path(d),
                               declared={"subject": 0, "subject_bracket": [0, 0]})
            status, why = self._probe(root)
        self.assertEqual(status, "not_satisfied", why)
        self.assertIn("ВЫРОС", why)

    def test_a_declaration_without_its_contract_is_not_satisfied(self):
        """M17: объявление без контракта есть проза."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_p_") as d:
            root = self._scene(pathlib.Path(d),
                               declared={"coverage_boundary": None})
            status, why = self._probe(root)
        self.assertEqual(status, "not_satisfied", why)
        self.assertIn("coverage_boundary", why)

    def test_a_bracket_top_that_is_not_the_measurement_is_not_satisfied(self):
        """M18: верх вилки обязан быть ЗАМЕРОМ, а не округлением."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_p_") as d:
            root = self._scene(pathlib.Path(d),
                               declared={"subject": 1, "subject_bracket": [0, 5]})
            status, why = self._probe(root)
        self.assertEqual(status, "not_satisfied", why)
        self.assertIn("вилка", why)

    def test_a_measure_whose_blind_control_lies_is_not_satisfied(self):
        """M15: проба обязана спрашивать ОСЛЕПЛЁННУЮ меру."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_p_") as d:
            root = self._scene(pathlib.Path(d), blind_control=True)
            status, why = self._probe(root)
        self.assertEqual(status, "not_satisfied", why)
        self.assertIn("ослеплённая", why)

    def test_a_tree_without_the_prober_is_not_satisfied(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="lgr_p_") as d:
            status, why = self._probe(pathlib.Path(d))
        self.assertEqual(status, "not_satisfied", why)

    def test_the_probe_refuses_an_argument(self):
        from spa_core.monitoring.card_acceptance import PROBES
        status, why = PROBES["literal_gap_reason_class_population_named"](
            "spa_core/x.py", repo_root=str(REPO_ROOT))
        self.assertEqual(status, "unmeasured", why)


if __name__ == "__main__":
    unittest.main()
