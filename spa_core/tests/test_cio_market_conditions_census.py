#!/usr/bin/env python3
"""Контроль меры §50 «Реальная работа CIO доказана на нескольких market conditions».

Приёмка устроена по `.claude/rules/acceptance.md` п. 3: проба зелена на ЦЕЛОМ
контуре и красна на КАЖДОМ порванном звене — с НАЗВАННЫМ звеном, — и она не
проходит ПОДСТРОКОЙ (ADR-333: печатный вывод отвечает одинаково и на верный
замер, и на сломанный прибор).

Сцены одноразовые: ни один тест не читает живое `data/` и ни один не правит
дерево доставки.

# FROZEN-DATE-OK: day-keys — прибор НЕ судит о свежести НИ ОДНОЙ осью: сравнения
# с «сейчас» в модуле нет ни одного, часов он не спрашивает вовсе. Даты здесь —
# КЛЮЧИ дня, по которым запись решения соединяется с ярлыком условия, то есть
# сама дата и есть предмет (п. 3 порядка предпочтения в
# `.claude/rules/deployment.md`). Претензию `injected-clock` файл НЕ заявляет
# намеренно: инъектировать нечего, и заявить её значило бы соврать сторожу.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from spa_core.analytics import cio_market_conditions_census as cen

#: Дословный критерий §50 — он же привязка пробы к приказу.
CRITERION = "Реальная работа Portfolio CIO доказана на нескольких market conditions."

REGIME_SRC = '''class MarketRegimeDetector:
    REGIME_STABLE: str = "STABLE"
    REGIME_HIGH_YIELD: str = "HIGH_YIELD"
    REGIME_COMPRESSED: str = "COMPRESSED_YIELD"
    REGIME_VOLATILE: str = "VOLATILE"
'''

POSTURE_SRC = '''_RANK = {"GREEN": 0, "NEUTRAL": 1, "STABLE": 1, "YELLOW": 2, "RED": 3}
'''


def _tree(root: Path, *, regime: str | None = REGIME_SRC,
          posture: str | None = POSTURE_SRC) -> Path:
    """Одноразовое дерево с ДВУМЯ словарями ярлыка на их объявленных местах."""
    if regime is not None:
        path = root / cen.REGIME_VOCAB_SOURCE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(regime, encoding="utf-8")
    if posture is not None:
        path = root / cen.POSTURE_VOCAB_SOURCE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(posture, encoding="utf-8")
    return root


def _decisions(data: Path, rows_by_log: dict[str, list[dict]]) -> Path:
    data.mkdir(parents=True, exist_ok=True)
    for name, rows in rows_by_log.items():
        (data / name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
            encoding="utf-8")
    return data


def _labels(data: Path, by_day: dict[str, str], *, flat: bool = True) -> None:
    """Поденный носитель ярлыка. `flat` — ключ С ТОЧКОЙ ВНУТРИ, как у архива."""
    path = data / cen.DAILY_LABEL_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for day, label in by_day.items():
        fields = ({cen.DAILY_LABEL_FIELD: label} if flat
                  else {"house_view": {"regime": label}})
        lines.append(json.dumps({"agent": "chief_investment", "date": day,
                                 "fields": fields}, ensure_ascii=False))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _row(day: str, **extra) -> dict:
    row = {"cycle_date": day, "mode": "paper", "verdict": "HOLD"}
    row.update(extra)
    return row


class VocabularyDoors(unittest.TestCase):
    """Оба словаря читаются РАЗБОРОМ названного дерева, а не ввозом (ADR-1127)."""

    def test_regime_vocabulary_is_parsed_from_the_named_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp))
            got = cen.declared_regime_vocabulary(root)
        self.assertEqual(got["state"], "parsed")
        self.assertEqual(got["labels"],
                         ["COMPRESSED_YIELD", "HIGH_YIELD", "STABLE", "VOLATILE"])

    def test_posture_vocabulary_is_parsed_from_the_named_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp))
            got = cen.declared_posture_vocabulary(root)
        self.assertEqual(got["state"], "parsed")
        self.assertIn("GREEN", got["labels"])
        self.assertIn("STABLE", got["labels"])

    def test_the_vocabulary_is_read_from_THIS_tree_and_not_from_the_process(self):
        """Звено: дерево — ВХОД. Своё дерево несёт ДРУГОЙ словарь, и виден он."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp), regime='X = 1\nREGIME_ONLY_HERE: str = "ONLY_HERE"\n')
            got = cen.declared_regime_vocabulary(root)
        self.assertEqual(got["labels"], ["ONLY_HERE"])
        self.assertNotIn("STABLE", got["labels"])

    def test_absent_regime_source_is_unmeasured_with_the_link_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = cen.declared_regime_vocabulary(_tree(Path(tmp), regime=None))
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertIn("словарь режима", got["reason"])
        self.assertIn(cen.REGIME_VOCAB_SOURCE, got["reason"])

    def test_unparseable_regime_source_is_unmeasured_not_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = cen.declared_regime_vocabulary(
                _tree(Path(tmp), regime='REGIME_X: str = "(\n'))
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertIn("не разбирается", got["reason"])

    def test_a_source_without_regime_attributes_is_unmeasured_not_an_empty_set(self):
        """Пустой словарь — НЕ ответ: пустота сделала бы любой ярлык чужим."""
        with tempfile.TemporaryDirectory() as tmp:
            got = cen.declared_regime_vocabulary(
                _tree(Path(tmp), regime="SOMETHING_ELSE = 1\n"))
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertEqual(got["labels"], [])
        self.assertIn(cen.REGIME_ATTR_PREFIX, got["reason"])

    def test_absent_posture_source_is_unmeasured_with_the_link_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = cen.declared_posture_vocabulary(_tree(Path(tmp), posture=None))
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertIn("словарь постуры", got["reason"])


class LabelKind(unittest.TestCase):
    """Родов ярлыка ТРИ, потому что словари ПЕРЕСЕКАЮТСЯ на `STABLE`."""

    def test_a_label_in_both_vocabularies_is_ambiguous_and_not_a_regime(self):
        self.assertEqual(
            cen.classify_label("STABLE", ["STABLE", "VOLATILE"], ["STABLE", "GREEN"]),
            "ambiguous")

    def test_a_label_only_in_the_regime_scale_is_unambiguous(self):
        self.assertEqual(
            cen.classify_label("VOLATILE", ["STABLE", "VOLATILE"], ["STABLE"]),
            "regime_only")

    def test_a_posture_label_is_not_a_market_condition(self):
        self.assertEqual(
            cen.classify_label("GREEN", ["STABLE"], ["STABLE", "GREEN"]),
            "posture_only")

    def test_a_label_in_neither_scale_is_unknown_and_not_silently_a_condition(self):
        self.assertEqual(cen.classify_label("ZZZ", ["STABLE"], ["GREEN"]), "unknown")


class RealWorkHalf(unittest.TestCase):
    """«РЕАЛЬНАЯ работа» мерится РОДОМ ЗАПИСИ, а не наличием строки."""

    def test_days_are_counted_across_the_three_declared_books(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = _decisions(Path(tmp) / "data", {
                cen.DECISION_LOGS[0]: [_row("2026-08-06")],
                cen.DECISION_LOGS[1]: [_row("2026-08-07")],
                cen.DECISION_LOGS[2]: [_row("2026-08-07"), _row("2026-08-08")],
            })
            got = cen.real_decision_days(data)
        self.assertEqual(got["state"], "measured")
        self.assertEqual(sorted(got["days"]), ["2026-08-06", "2026-08-07", "2026-08-08"])
        self.assertEqual(got["rows"], 4)

    def test_a_backtest_row_is_not_real_work_and_is_counted_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = _decisions(Path(tmp) / "data", {
                cen.DECISION_LOGS[0]: [_row("2026-08-06", mode="backtest"),
                                       _row("2026-08-07")],
            })
            got = cen.real_decision_days(data)
        self.assertEqual(sorted(got["days"]), ["2026-08-07"])
        self.assertEqual(got["not_real_rows"], 1)

    def test_an_absent_mode_is_a_third_outcome_and_is_named_by_its_own_number(self):
        """Инв. #17: «род не назван» ≠ «бэктест» и ≠ «реальная работа»."""
        with tempfile.TemporaryDirectory() as tmp:
            data = _decisions(Path(tmp) / "data", {
                cen.DECISION_LOGS[0]: [{"cycle_date": "2026-08-06", "verdict": "HOLD"}],
            })
            got = cen.real_decision_days(data)
        self.assertEqual(got["mode_absent_rows"], 1)
        self.assertEqual(got["not_real_rows"], 0)

    def test_absent_logs_are_unmeasured_with_the_link_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = cen.real_decision_days(Path(tmp) / "data")
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertIn("ни один журнал решений не прочитан", got["reason"])

    def test_rows_without_a_day_are_unmeasured_not_zero_days(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = _decisions(Path(tmp) / "data",
                              {cen.DECISION_LOGS[0]: [{"mode": "paper"}]})
            got = cen.real_decision_days(data)
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertIn("cycle_date", got["reason"])

    def test_unparsed_lines_are_counted_and_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir(parents=True)
            (data / cen.DECISION_LOGS[0]).write_text(
                json.dumps(_row("2026-08-06")) + "\nне json\n", encoding="utf-8")
            got = cen.real_decision_days(data)
        self.assertEqual(got["unparsed"], 1)


class DailyLabelDoor(unittest.TestCase):
    """Ключ поденного носителя несёт ТОЧКУ ВНУТРИ — и это положительный контроль."""

    def test_a_flat_key_with_a_dot_inside_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir(parents=True)
            _labels(data, {"2026-08-06": "STABLE"}, flat=True)
            got = cen.daily_labels(data)
        self.assertEqual(got["state"], "measured")
        self.assertEqual(got["by_day"], {"2026-08-06": "STABLE"})

    def test_a_nested_key_of_the_same_name_is_read_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir(parents=True)
            _labels(data, {"2026-08-06": "VOLATILE"}, flat=False)
            got = cen.daily_labels(data)
        self.assertEqual(got["by_day"], {"2026-08-06": "VOLATILE"})

    def test_absent_carrier_is_unmeasured_with_the_link_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = cen.daily_labels(Path(tmp) / "data")
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertIn("поденный носитель", got["reason"])

    def test_a_carrier_without_the_field_is_unmeasured_not_zero_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            (data / "investment_os").mkdir(parents=True)
            (data / cen.DAILY_LABEL_LOG).write_text(
                json.dumps({"date": "2026-08-06", "fields": {"other": 1}}) + "\n",
                encoding="utf-8")
            got = cen.daily_labels(data)
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertEqual(got["label_absent_rows"], 1)


class TriggerWitness(unittest.TestCase):
    """ВТОРОЙ свидетель читается ПОЛЕМ поверхности решения, а не прозой."""

    def test_the_surface_field_is_read_verbatim(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir(parents=True)
            (data / cen.TRIGGER_SURFACE).write_text(json.dumps(
                {"checks": {"rt02": {"measured": False,
                                     "unmeasured_reason": "истории нет"}}}),
                encoding="utf-8")
            got = cen.trigger_witness(data)
        self.assertEqual(got["state"], "measured")
        self.assertIs(got["measured"], False)
        self.assertEqual(got["unmeasured_reason"], "истории нет")

    def test_a_surface_without_rt02_is_unmeasured_with_the_link_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir(parents=True)
            (data / cen.TRIGGER_SURFACE).write_text(json.dumps({"checks": {}}),
                                                    encoding="utf-8")
            got = cen.trigger_witness(data)
        self.assertEqual(got["state"], cen.UNMEASURED)
        self.assertIn("rt02", got["reason"])

    def test_the_witness_never_moves_the_verdict(self):
        """Второй вопрос ВНЕ вердикта: без свидетеля вердикт тот же."""
        with tempfile.TemporaryDirectory() as tmp:
            root, data = _two_conditions(Path(tmp))
            with_witness = (data / cen.TRIGGER_SURFACE)
            with_witness.write_text(json.dumps(
                {"checks": {"rt02": {"measured": True}}}), encoding="utf-8")
            a = cen.verdict_code(cen.census(repo_root=str(root), data_dir=str(data)))
            with_witness.unlink()
            b = cen.verdict_code(cen.census(repo_root=str(root), data_dir=str(data)))
        self.assertEqual((a, b), (0, 0))


def _two_conditions(tmp: Path) -> tuple[Path, Path]:
    """ЦЕЛЫЙ контур: два ОДНОЗНАЧНО режимных условия на днях реальной работы."""
    root = _tree(tmp / "repo")
    data = _decisions(tmp / "repo" / "data", {
        cen.DECISION_LOGS[0]: [_row("2026-08-06"), _row("2026-08-07")]})
    _labels(data, {"2026-08-06": "VOLATILE", "2026-08-07": "HIGH_YIELD"})
    return root, data


class Verdict(unittest.TestCase):
    """Три исхода РАЗЛИЧИМЫ, и порог не трогается ни в одну сторону."""

    def test_two_unambiguous_conditions_satisfy_the_criterion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = _two_conditions(Path(tmp))
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        self.assertEqual(doc["verdict"], cen.SATISFIED)
        self.assertEqual(cen.verdict_code(doc), 0)
        self.assertEqual(doc["criterion"], CRITERION)

    def test_one_condition_does_not_satisfy_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp) / "repo")
            data = _decisions(Path(tmp) / "repo" / "data", {
                cen.DECISION_LOGS[0]: [_row("2026-08-06"), _row("2026-08-07")]})
            _labels(data, {"2026-08-06": "VOLATILE", "2026-08-07": "VOLATILE"})
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        self.assertEqual(cen.verdict_code(doc), 1)

    def test_posture_labels_alone_do_not_satisfy_it(self):
        """ПОЛОЖИТЕЛЬНЫЙ контроль столкновения шкал: четыре ярлыка, условий НОЛЬ."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp) / "repo")
            days = ["2026-08-06", "2026-08-07", "2026-08-08", "2026-08-09"]
            data = _decisions(Path(tmp) / "repo" / "data",
                              {cen.DECISION_LOGS[0]: [_row(d) for d in days]})
            _labels(data, dict(zip(days, ["GREEN", "YELLOW", "RED", "NEUTRAL"])))
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        cond = doc["halves"][1]
        self.assertEqual((cond["lower"], cond["upper"]), (0, 0))
        self.assertEqual(cen.verdict_code(doc), 1)
        self.assertEqual(set(cond["refused"]), {"GREEN", "YELLOW", "RED", "NEUTRAL"})

    def test_an_ambiguous_label_alone_keeps_the_fork_below_the_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp) / "repo")
            days = ["2026-08-06", "2026-08-07"]
            data = _decisions(Path(tmp) / "repo" / "data",
                              {cen.DECISION_LOGS[0]: [_row(d) for d in days]})
            _labels(data, dict(zip(days, ["STABLE", "GREEN"])))
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        cond = doc["halves"][1]
        self.assertEqual((cond["lower"], cond["upper"]), (0, 1))
        self.assertEqual(cen.verdict_code(doc), 1)

    def test_a_fork_straddling_the_threshold_is_unmeasured_not_a_finding(self):
        """lower=1, upper=2 — ответ зависел бы от шкалы, которой у ярлыка нет."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp) / "repo")
            days = ["2026-08-06", "2026-08-07"]
            data = _decisions(Path(tmp) / "repo" / "data",
                              {cen.DECISION_LOGS[0]: [_row(d) for d in days]})
            _labels(data, dict(zip(days, ["VOLATILE", "STABLE"])))
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        cond = doc["halves"][1]
        self.assertEqual((cond["lower"], cond["upper"]), (1, 2))
        self.assertEqual(cen.verdict_code(doc), 2)
        self.assertTrue(any("ПЕРЕСЕКАЕТ порог" in u for u in doc["unmeasured"]))

    def test_the_record_naming_the_condition_itself_is_preferred(self):
        """Условие, названное САМОЙ записью решения, сильнее чужого ярлыка дня."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp) / "repo")
            data = _decisions(Path(tmp) / "repo" / "data", {
                cen.DECISION_LOGS[0]: [_row("2026-08-06", regime="VOLATILE"),
                                       _row("2026-08-07", regime="HIGH_YIELD")]})
            _labels(data, {"2026-08-06": "GREEN", "2026-08-07": "GREEN"})
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        self.assertEqual(cen.verdict_code(doc), 0)

    def test_a_broken_vocabulary_is_unmeasured_and_never_a_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = _two_conditions(Path(tmp))
            (root / cen.REGIME_VOCAB_SOURCE).unlink()
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        self.assertEqual(cen.verdict_code(doc), 2)
        self.assertTrue(doc["unmeasured"])

    def test_absent_decision_logs_are_unmeasured_and_never_a_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp) / "repo")
            doc = cen.census(repo_root=str(root), data_dir=str(Path(tmp) / "nope"))
        self.assertEqual(cen.verdict_code(doc), 2)

    def test_an_unmeasured_verdict_always_NAMES_its_reason(self):
        """Инв. #17: «не измерено» без причины неотличимо от «не спрашивали».

        Половина может стать неизмеримой из-за СОСЕДА (условия нечему
        приписать, когда дней реальной работы нет), и тогда её причина —
        единственная, которая у отчёта есть. Потеряв её, отчёт сказал бы «НЕ
        ИЗМЕРЕНО: прибор не назвал причины» — исход без причины.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _tree(Path(tmp) / "repo")
            doc = cen.census(repo_root=str(root), data_dir=str(Path(tmp) / "nope"))
        self.assertEqual(cen.verdict_code(doc), 2)
        self.assertTrue(doc["unmeasured"],
                        "вердикт «не измерено» уехал БЕЗ НАЗВАННОЙ причины")
        for half in doc["halves"]:
            if half["state"] != cen.UNMEASURED:
                continue
            self.assertIn(str(half["reason"]).strip(), doc["unmeasured"],
                          f"причина половины {half['axis']!r} в отчёт не дошла")
        self.assertNotIn("прибор не назвал причины", cen.format_report(doc))

    def test_an_unknown_verdict_is_unmeasured_and_not_satisfied(self):
        self.assertEqual(cen.verdict_code({"verdict": "что-то ещё"}), 2)
        self.assertEqual(cen.verdict_code({}), 2)
        self.assertEqual(cen.verdict_code(None), 2)

    def test_the_default_tree_and_data_are_printed_as_defaults(self):
        doc = cen.census()
        self.assertFalse(doc["repo_root_named"])
        self.assertFalse(doc["data_dir_named"])
        report = cen.format_report(doc)
        self.assertIn("УМОЛЧАНИЕ прибора", report)

    def test_the_second_question_never_enters_the_verdict(self):
        """РАЗНОСТЬ поведения: один вердикт записей вердикта критерия не меняет."""
        with tempfile.TemporaryDirectory() as tmp:
            root, data = _two_conditions(Path(tmp))
            doc = cen.census(repo_root=str(root), data_dir=str(data))
        self.assertEqual(doc["second_question"]["distinct_verdicts"], 1)
        self.assertEqual(cen.verdict_code(doc), 0)


class ProberWritesNothing(unittest.TestCase):
    """ADVISORY: прибор только ЧИТАЕТ."""

    def test_no_file_in_the_data_dir_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = _two_conditions(Path(tmp))
            before = {p: p.read_bytes() for p in sorted(data.rglob("*"))
                      if p.is_file()}
            cen.census(repo_root=str(root), data_dir=str(data))
            after = {p: p.read_bytes() for p in sorted(data.rglob("*"))
                     if p.is_file()}
        self.assertEqual(before, after)


class ProbeReadsTheProber(unittest.TestCase):
    """Проба ПЕРЕНОСИТ вердикт прибора и своего правила не имеет ни одного."""

    def setUp(self):
        from spa_core.monitoring import card_acceptance as ca
        self.ca = ca
        self.name = "cio_work_is_proven_across_market_conditions"
        self.addCleanup(self._restore)
        self._saved_mod = sys.modules.get(ca.MARKET_CONDITIONS_CENSUS_MODULE)
        import spa_core.analytics as pkg
        self._pkg = pkg
        self._saved_attr = getattr(pkg, "cio_market_conditions_census", None)

    def _restore(self):
        mod_name = self.ca.MARKET_CONDITIONS_CENSUS_MODULE
        if self._saved_mod is None:
            sys.modules.pop(mod_name, None)
        else:
            sys.modules[mod_name] = self._saved_mod
        if self._saved_attr is None:
            if hasattr(self._pkg, "cio_market_conditions_census"):
                delattr(self._pkg, "cio_market_conditions_census")
        else:
            setattr(self._pkg, "cio_market_conditions_census", self._saved_attr)

    def _install(self, stub):
        """ОБЕ двери: `sys.modules` И атрибут пакета (урок ADR-1144)."""
        sys.modules[self.ca.MARKET_CONDITIONS_CENSUS_MODULE] = stub
        setattr(self._pkg, "cio_market_conditions_census", stub)

    @staticmethod
    def _stub(**over):
        import types
        stub = types.ModuleType("stub_market_conditions")
        doc = {"criterion": CRITERION, "verdict": cen.SATISFIED,
               "halves": [{"axis": "РЕАЛЬНАЯ РАБОТА", "state": "complete",
                           "reason": "r"},
                          {"axis": "НЕСКОЛЬКО MARKET CONDITIONS",
                           "state": "complete", "reason": "c"}],
               "second_question": {}, "unmeasured": [], "vocabularies": {}}
        doc.update(over.pop("doc", {}))
        stub.seen = {}

        def _census(**kw):
            stub.seen.update(kw)
            return doc
        stub.census = over.pop("census", _census)
        stub.verdict_code = over.pop("verdict_code", lambda d: 0)
        for key, value in over.items():
            setattr(stub, key, value)
        return stub

    def test_the_probe_is_registered_and_declares_the_s50_criterion(self):
        self.assertIn(self.name, self.ca.PROBES)
        self.assertEqual(self.ca.probes_by_s50_criterion().get(CRITERION),
                         [self.name])

    def test_the_criterion_is_declared_verbatim_by_both_sides(self):
        self.assertEqual(self.ca.MARKET_CONDITIONS_CRITERION, CRITERION)
        self.assertEqual(cen.OWNER_CRITERION, CRITERION)

    def test_both_trees_are_declared_inputs_and_reach_the_prober(self):
        """Полдела инъекции — та же бомба: вход обязан ДОЙТИ до прибора."""
        self.assertEqual(self.ca.probe_tree_inputs(self.name),
                         ("repo_root", "data_dir"))
        stub = self._stub()
        self._install(stub)
        self.ca.run_probe(self.name, repo_root="/tree/x", data_dir="/data/y")
        self.assertEqual(stub.seen, {"repo_root": "/tree/x", "data_dir": "/data/y"})

    def test_the_verdict_follows_the_prober_code_and_not_the_report_text(self):
        """ADR-333: отчёт говорит «satisfied», код говорит 1 — верит КОДУ."""
        doc = {"criterion": CRITERION, "verdict": "satisfied — всё отлично",
               "halves": [{"axis": "РЕАЛЬНАЯ РАБОТА", "state": "complete",
                           "reason": "satisfied"},
                          {"axis": "НЕСКОЛЬКО MARKET CONDITIONS",
                           "state": "absent", "reason": "satisfied"}],
               "second_question": {}, "unmeasured": [], "vocabularies": {}}
        self._install(self._stub(doc=doc, verdict_code=lambda d: 1))
        verdict, _ = self.ca.run_probe(self.name)
        self.assertEqual(verdict, self.ca.NOT_SATISFIED)

    def test_each_prober_code_maps_to_its_own_outcome(self):
        for code, expected in ((0, self.ca.SATISFIED), (1, self.ca.NOT_SATISFIED),
                               (2, self.ca.UNMEASURED), (7, self.ca.UNMEASURED)):
            with self.subTest(code=code):
                self._install(self._stub(verdict_code=lambda d, c=code: c))
                verdict, _ = self.ca.run_probe(self.name)
                self.assertEqual(verdict, expected)

    def test_a_prober_without_the_verdict_door_is_refused_BEFORE_it_is_run(self):
        """Отказ структурный, и ПОРЯДОК несущий, а не косметический.

        Снятая проверка двери даёт тот же исход `unmeasured` (`AttributeError`
        несёт имя двери сам), поэтому вердиктом эту мутацию не различить —
        различает ПОРЯДОК: прибор с неполным набором дверей не должен
        проработать СВОЮ работу прежде, чем ему откажут. Поэтому сцена
        спрашивает, позвали ли `census()` вообще.
        """
        stub = self._stub()
        del stub.verdict_code
        self._install(stub)
        verdict, detail = self.ca.run_probe(self.name, repo_root="/tree/x")
        self.assertEqual(verdict, self.ca.UNMEASURED)
        self.assertIn("verdict_code", detail)
        self.assertEqual(stub.seen, {},
                         "прибор без двери вердикта всё равно был ЗАПУЩЕН — "
                         "структурный отказ опоздал")
        self.assertIn("не несёт", detail)

    def test_a_prober_without_the_census_door_is_unmeasured(self):
        stub = self._stub()
        del stub.census
        self._install(stub)
        verdict, detail = self.ca.run_probe(self.name)
        self.assertEqual(verdict, self.ca.UNMEASURED)
        self.assertIn("census", detail)
        self.assertIn("не несёт", detail)

    def test_a_prober_naming_another_subject_is_unmeasured_not_satisfied(self):
        self._install(self._stub(doc={"criterion": "что-то другое"}))
        verdict, detail = self.ca.run_probe(self.name)
        self.assertEqual(verdict, self.ca.UNMEASURED)
        self.assertIn("привязка не сходится", detail)

    def test_a_falling_prober_is_unmeasured_not_a_finding(self):
        def _boom(**kw):
            raise RuntimeError("прибор упал")
        self._install(self._stub(census=_boom))
        verdict, detail = self.ca.run_probe(self.name)
        self.assertEqual(verdict, self.ca.UNMEASURED)
        self.assertIn("упал", detail)

    def test_a_prober_returning_not_a_report_is_unmeasured(self):
        self._install(self._stub(census=lambda **kw: ["не отчёт"]))
        verdict, detail = self.ca.run_probe(self.name)
        self.assertEqual(verdict, self.ca.UNMEASURED)
        self.assertIn("list", detail)

    def test_an_absent_prober_is_unmeasured_with_the_module_named(self):
        """Дверь ввоза — ИСКАТЕЛЬ, а не `builtins.__import__`.

        `importlib.import_module` до `builtins.__import__` не доходит, и первая
        редакция этой сцены была ЗЕЛЕНА по чужой причине: модуль уже лежал в
        `sys.modules`, ввоз удавался, и «прибора нет» не изображалось ВОВСЕ —
        ровно класс ADR-1127, только внутри процесса.
        """
        mod_name = self.ca.MARKET_CONDITIONS_CENSUS_MODULE

        class _Deny:
            @staticmethod
            def find_spec(name, path=None, target=None):
                if name == mod_name:
                    raise ImportError(f"нет такого модуля: {name}")
                return None

        sys.modules.pop(mod_name, None)
        sys.meta_path.insert(0, _Deny)
        self.addCleanup(lambda: sys.meta_path.remove(_Deny)
                        if _Deny in sys.meta_path else None)
        verdict, detail = self.ca.run_probe(self.name)
        self.assertEqual(verdict, self.ca.UNMEASURED)
        self.assertIn(mod_name, detail)
        self.assertIn("не ввозится", detail)


class OrderCardBinding(unittest.TestCase):
    """Критерий существует в приказе ДОСЛОВНО — иначе мера не о приказе."""

    def test_the_criterion_is_in_the_order_card_verbatim(self):
        root = Path(__file__).resolve().parents[2]
        card = root / cen.ORDER_CARD_REL
        # Скип здесь был бы ровно той подменой, против которой написано правило:
        # «не измерено» стало бы неотличимо от «прошло» (урок #465). Карточка
        # git-tracked и есть в каждом дереве — её отсутствие это ГРОМКИЙ отказ.
        self.assertTrue(card.exists(),
                        f"карточки приказа нет: {card} — привязку меры к приказу "
                        f"измерить нечем, и молчать об этом нельзя")
        self.assertIn(CRITERION, card.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
