"""Сторож ADR-1206: перепись ДОЛИ ХРОНИКИ доходит до ИНДЕКСА КАРТОЧЕК.

Предмет — `scripts/tracker_chronicle_share_census.py` (ADR-1066 / заказ CIO G1055 п. 3):
прибор отвечает, у каких карточек хроника вытеснила содержание, и со дня рождения 19.11
его не звал НИКТО. Храповик `test_unwired_scripts_ratchet` числил его сиротой — одним из
семи ПРИБОРОВ ЗАМЕРА, чей ответ цикл печатал в журнал и больше не читал.

**Положительный контроль у класса ЕСТЬ, и он живой:** на `origin/main` 07.12 перепись
находила РОВНО ОДНУ карточку-тетрадь (`inbox-task-portfolio-cio-dynamic-capital-alloc.md`,
60,7 % хроники, 109 880 символов), и этот ответ не доходил ни до одного читателя.

Каждая проверка здесь рвёт ОДНО звено и называет его:

| звено | проверка |
|---|---|
| зов у сборки доски | `test_the_board_names_a_notebook_card` |
| ЗНАЧЕНИЕ `tracker_dir` — тот каталог, что разобрала доска | `test_the_reader_names_the_tracker_it_parsed` |
| пороги ВВЕЗЕНЫ у прибора, а не набраны копией | `test_the_thresholds_come_from_the_prober` |
| отказ прибора НЕ роняет сборку доски | `test_a_broken_prober_does_not_break_the_board` |
| три исхода различимы (инв. #17) | `test_not_asked_is_distinguishable_from_an_empty_class` |
| раздел НЕ кормит сверку статусов (ADR-1060) | `test_the_section_does_not_feed_the_status_map` |

Обратные половины обязательны: раздел, называющий тетрадью любую карточку, красил бы
честную работу — поэтому рядом стоят сцены «доля высока, но карточка читается» и
«карточка тяжела, а хроники в ней нет».

Литеральных дат здесь нет: время доски — вход (`render_board(cards, now=...)`).
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
BUILDER = REPO_ROOT / "scripts" / "build_tracker_board.py"
PROBER = REPO_ROOT / "scripts" / "tracker_chronicle_share_census.py"
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import tracker_chronicle_share_census as prober  # noqa: E402

_HEAD = ('---\ntrackerStatus:\n  type: inbox\ntitle: "сцена"\n'
         "status: new\n---\n")

#: Зов двери переписи у сборщика — дословно, и его замена на литерал. Сцена
#: «ввоз есть, зова нет» обязана оставаться РАЗБИРАЕМЫМ Python: иначе проба
#: ответит «исходник не разобран» (`unmeasured`) и о зове не скажет ничего.
_CALL = """        chronicle = chronicle_census(str(REPO), CHRONICLE_SHARE_FLOOR,
                                     CHRONICLE_CHARS_CEILING,
                                     tracker_dir=str(tracker))"""
_CALL_STRIPPED = ('        chronicle = {"measured": False, '
                  '"reason": "сцена"}')


def _load_builder():
    """Сборщик грузится ИЗ СВОЕГО дерева по абсолютному пути — он же предмет."""
    spec = importlib.util.spec_from_file_location("_board_under_test_1206", BUILDER)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tracker(tmp: pathlib.Path, cards: dict) -> pathlib.Path:
    tracker = tmp / "tracker"
    tracker.mkdir(parents=True, exist_ok=True)
    for name, body in cards.items():
        (tracker / name).write_text(body, encoding="utf-8")
    return tracker


def _notebook(filler_chars: int = 40000, records: int = 1) -> str:
    """Карточка-тетрадь: записи цикла выше ОБЕИХ осей."""
    body = _HEAD + "содержание\n\n"
    for i in range(records):
        body += f"## Цикл #{9000 + i} (сцена)\n" + "х" * (filler_chars // records) + "\n\n"
    return body


def _build(builder, tracker: pathlib.Path) -> str:
    code = builder.main(["--tracker-dir", str(tracker), "--no-origin-check"])
    assert code == 0, f"сборка доски ответила {code}"
    return (tracker / "_BOARD.md").read_text(encoding="utf-8")


def _section(builder, board: str) -> str:
    """Текст раздела тетрадей. Отсутствие раздела — ПУСТАЯ строка, а не исключение."""
    if builder.CHRONICLE_HEADING not in board:
        return ""
    return board.split(builder.CHRONICLE_HEADING)[-1].split("\n## ")[0]


class TheAnswerReachesTheIndex(unittest.TestCase):
    """Зов есть, и его ответ ВИДЕН читателю доски."""

    def setUp(self):
        self.builder = _load_builder()

    def test_the_board_names_a_notebook_card(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tracker = _tracker(pathlib.Path(tmp), {
                "inbox-notebook.md": _notebook(),
                "inbox-plain.md": _HEAD + "короткая карточка\n",
            })
            section = _section(self.builder, _build(self.builder, tracker))
        self.assertIn("inbox-notebook.md", section,
                      "доска не назвала тетрадь: ответ прибора не доходит до читателя")
        self.assertNotIn("inbox-plain.md", section,
                         "доска назвала тетрадью обычную карточку — раздел красит "
                         "честную работу")

    def test_a_card_with_a_high_share_but_readable_is_not_named(self):
        """Обратная половина: ОДНА ось класса не образует."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tracker = _tracker(pathlib.Path(tmp), {
                # доля хроники ~99 %, но файл читается за один приём
                "inbox-short-but-chronicle.md": _notebook(filler_chars=2000),
            })
            section = _section(self.builder, _build(self.builder, tracker))
        self.assertNotIn("inbox-short-but-chronicle.md", section)
        self.assertIn("Класс ПУСТ", section)

    def test_a_heavy_card_without_any_chronicle_is_not_named(self):
        """Вторая обратная половина: вес без хроники тетрадью не является."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tracker = _tracker(pathlib.Path(tmp), {
                "inbox-heavy.md": _HEAD + "у" * 50000 + "\n",
            })
            section = _section(self.builder, _build(self.builder, tracker))
        self.assertNotIn("inbox-heavy.md", section)
        self.assertIn("Класс ПУСТ", section)


class TheNamedTreeIsTheParsedTree(unittest.TestCase):
    """Имя двери без её ЗНАЧЕНИЯ — половина вопроса (урок ADR-1205 п. 3)."""

    def setUp(self):
        self.builder = _load_builder()

    def test_the_reader_names_the_tracker_it_parsed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tracker = _tracker(pathlib.Path(tmp), {"inbox-notebook.md": _notebook()})
            section = _section(self.builder, _build(self.builder, tracker))
        self.assertIn(str(tracker), section,
                      "доска напечатала НЕ тот каталог, который разобрала: две строки "
                      "одного прогона отвечали бы о разных носителях (класс ADR-1081)")
        self.assertNotIn(str(REPO_ROOT / "nimbalyst-local" / "tracker"), section)

    def test_the_prober_keeps_its_default_tree_without_the_input(self):
        """Боевой путь не меняется: без входа перепись мерит <root>/nimbalyst-local."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            tracker = root / "nimbalyst-local" / "tracker"
            tracker.mkdir(parents=True)
            (tracker / "inbox-plain.md").write_text(_HEAD + "тело\n", encoding="utf-8")
            report = prober.census(str(root), 0.5, 30000)
        self.assertEqual(report["tracker_dir"], str(tracker))

    def test_the_thresholds_come_from_the_prober(self):
        """Своя копия порога разошлась бы с прибором молча.

        Мерка — ПРОИСХОЖДЕНИЕ имени, а не совпадение значения: равные числа у
        двух мест правды равны ровно до первой правки одного из них. `assertIs`
        здесь ответил бы о ИНТЕРНИРОВАНИИ float, то есть ни о чём.
        """
        import ast
        self.assertEqual(self.builder.CHRONICLE_SHARE_FLOOR, prober.DEFAULT_SHARE_FLOOR)
        self.assertEqual(self.builder.CHRONICLE_CHARS_CEILING,
                         prober.DEFAULT_CHARS_CEILING)
        tree = ast.parse(BUILDER.read_text(encoding="utf-8"))
        imported, assigned = set(), set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.ImportFrom)
                    and node.module == "scripts.tracker_chronicle_share_census"):
                imported |= {a.asname or a.name for a in node.names}
            # И `Assign`, и `AnnAssign`: аннотированное присваивание читателю
            # `ast.Assign` НЕ ВИДНО, и своя копия прошла бы мимо мерки.
            if isinstance(node, ast.Assign):
                assigned |= {t.id for t in node.targets if isinstance(t, ast.Name)}
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                assigned.add(node.target.id)
        for name in ("CHRONICLE_SHARE_FLOOR", "CHRONICLE_CHARS_CEILING"):
            self.assertIn(name, imported,
                          f"{name} не ВВЕЗЕНО у прибора — порог набран на месте")
            self.assertNotIn(name, assigned,
                             f"у доски появилась СВОЯ копия {name} — второе место правды")


class ThreeOutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17: измерено · НЕ ИЗМЕРЕНО с причиной · вопрос НЕ ЗАДАН."""

    def setUp(self):
        self.builder = _load_builder()

    def test_an_empty_class_is_a_measured_zero(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tracker = _tracker(pathlib.Path(tmp), {"inbox-plain.md": _HEAD + "тело\n"})
            section = _section(self.builder, _build(self.builder, tracker))
        self.assertIn("Класс ПУСТ", section)
        self.assertNotIn("НЕ ИЗМЕРЕНО:", section)

    def test_not_asked_is_distinguishable_from_an_empty_class(self):
        asked = "\n".join(self.builder.chronicle_section(
            {"measured": True, "share_floor": 0.5, "chars_ceiling": 30000,
             "tracker_dir": "/x", "population": 1, "with_records": 0,
             "not_applicable": 1, "unmeasured": [], "members": []}))
        not_asked = "\n".join(self.builder.chronicle_section(None))
        self.assertIn("Класс ПУСТ", asked)
        self.assertIn("ВОПРОС НЕ ЗАДАН", not_asked)
        self.assertNotIn("Класс ПУСТ", not_asked,
                         "«не спрашивали» читалось бы как измеренный ноль")

    def test_an_unmeasured_prober_names_its_cause(self):
        text = "\n".join(self.builder.chronicle_section(
            {"measured": False, "reason": "дверь записи цикла не ввезена"}))
        self.assertIn("НЕ ИЗМЕРЕНО", text)
        self.assertIn("дверь записи цикла не ввезена", text)
        self.assertNotIn("Класс ПУСТ", text)

    def test_a_broken_prober_does_not_break_the_board(self):
        """Сборка доски стои́т на пути КАЖДОЙ мутации карточки (`orchestrator_queue`):
        падение раздела заперло бы очередь, поэтому отказ прибора — СТРОКА, а не крах.
        """
        import tempfile
        for exc in (prober.NotMeasured("двери нет"), ValueError("что угодно")):
            with self.subTest(exc=type(exc).__name__):
                builder = _load_builder()

                def boom(*a, **k):
                    raise exc
                builder.chronicle_census = boom
                with tempfile.TemporaryDirectory() as tmp:
                    tracker = _tracker(pathlib.Path(tmp),
                                       {"inbox-notebook.md": _notebook()})
                    board = _build(builder, tracker)
                section = _section(builder, board)
                self.assertIn("НЕ ИЗМЕРЕНО", section)
                self.assertIn("inbox-notebook.md", board,
                              "доска не собралась вовсе — отказ раздела уронил индекс")


class TheSectionDoesNotFeedTheStatusMap(unittest.TestCase):
    """Положительный контроль гейта ADR-1060: раздел — не строка статуса."""

    def setUp(self):
        self.builder = _load_builder()

    def test_the_section_does_not_feed_the_status_map(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tracker = _tracker(pathlib.Path(tmp), {
                "inbox-notebook.md": _notebook(),
                "inbox-plain.md": _HEAD + "тело\n",
            })
            board = _build(self.builder, tracker)
        # Разбор ВСЕЙ доски этот дефект НЕ ЛОВИТ, и это измерено: мутация, сделавшая
        # заголовок раздела `### · …`, прошла мимо такой проверки — статус карточки
        # ПЕРЕЗАПИСЫВАЛСЯ её настоящим разделом ниже. Поэтому раздел разбирается
        # ОТДЕЛЬНО: `board_status_map` обязана не увидеть в нём НИ ОДНОЙ карточки.
        alone = self.builder.CHRONICLE_HEADING + _section(self.builder, board)
        self.assertEqual(self.builder.board_status_map(alone), {},
                         "строка раздела тетрадей читается как статус карточки: гейт "
                         "доставки (ADR-1060) судил бы о ней по разделу")
        said = self.builder.board_status_map(board)
        self.assertEqual(said.get("inbox-notebook.md"), "new",
                         "статус карточки на доске подменён")
        self.assertEqual(self.builder.board_drift(tracker, origin_check=False), [],
                         "доска разошлась с карточками: раздел тетрадей обязан быть "
                         "невидим для сверки статусов")


class TheProberIsNoLongerAnOrphan(unittest.TestCase):
    """Храповик неподключённых скриптов — и НЕ дописыванием в базу (инв. #16)."""

    def test_the_prober_is_wired_and_not_written_into_the_baseline(self):
        from spa_core.tests._unwired import unwired_scripts
        base = json.loads((REPO_ROOT / "spa_core" / "tests"
                           / "unwired_scripts_baseline.json").read_text(encoding="utf-8"))
        baseline = set(base.get("scripts", ())) | set(
            base.get("revealed_by_stricter_detector", {}))
        stem = "tracker_chronicle_share_census"
        self.assertNotIn(stem, baseline,
                         "имя дописано в базу храповика — ложное усиление (инв. #16)")
        self.assertNotIn(stem, set(unwired_scripts(str(REPO_ROOT))),
                         "храповик всё ещё числит прибор сиротой: вызывающего нет")


class TheProbeHasBothHalves(unittest.TestCase):
    """Проба приёмки красна на дереве БЕЗ зова и зелена на дереве С ним."""

    def test_the_probe_is_satisfied_here_and_not_satisfied_without_the_call(self):
        import shutil
        import tempfile
        from spa_core.monitoring.card_acceptance import PROBES
        probe = PROBES["chronicle_share_reaches_the_card_index"]
        self.assertEqual(probe(None, repo_root=str(REPO_ROOT))[0], "satisfied")
        with tempfile.TemporaryDirectory() as tmp:
            fake = pathlib.Path(tmp) / "tree"
            for rel in ("scripts", "spa_core/monitoring", "spa_core/tests",
                        "nimbalyst-local/tracker"):
                (fake / rel).mkdir(parents=True, exist_ok=True)
            shutil.copy2(PROBER, fake / "scripts" / PROBER.name)
            # дерево БЕЗ зова: у сборщика снят ввоз двери переписи
            src = BUILDER.read_text(encoding="utf-8")
            start = src.index("from scripts.tracker_chronicle_share_census import")
            end = src.index(")", start) + 1
            (fake / "scripts" / BUILDER.name).write_text(
                src[:start] + src[end:], encoding="utf-8")
            state, reason = probe(None, repo_root=str(fake))
        self.assertEqual(state, "not_satisfied", reason)
        self.assertIn("не ввозит", reason)

    def _tree_with_patched_builder(self, tmp: str, patch) -> str:
        """Одноразовое дерево, у которого ПРАВЛЕН только сборщик доски."""
        import shutil
        fake = pathlib.Path(tmp) / "tree"
        for rel in ("scripts", "spa_core/monitoring", "spa_core/tests",
                    "nimbalyst-local/tracker"):
            (fake / rel).mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROBER, fake / "scripts" / PROBER.name)
        shutil.copy2(REPO_ROOT / "spa_core" / "tests"
                     / "unwired_scripts_baseline.json",
                     fake / "spa_core" / "tests" / "unwired_scripts_baseline.json")
        (fake / "scripts" / BUILDER.name).write_text(
            patch(BUILDER.read_text(encoding="utf-8")), encoding="utf-8")
        return str(fake)

    def test_the_probe_refuses_a_call_that_names_the_tree_and_passes_another(self):
        """Сцена мутации «имя двери есть, ЗНАЧЕНИЕ другое» — ровно урок ADR-1205 п. 3.

        Без этой сцены мутация, снимающая у пробы сверку ПАРИТЕТА, выживает: по
        именам ключей зов остаётся правильным.
        """
        import tempfile
        from spa_core.monitoring.card_acceptance import PROBES
        probe = PROBES["chronicle_share_reaches_the_card_index"]
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with_patched_builder(
                tmp, lambda src: src.replace(
                    "tracker_dir=str(tracker))",
                    'tracker_dir=str(REPO / "nimbalyst-local" / "tracker"))'))
            state, reason = probe(None, repo_root=root)
        self.assertEqual(state, "not_satisfied", reason)
        self.assertIn("ЗНАЧЕНИЕ другое", reason)

    def test_the_probe_refuses_a_call_whose_answer_is_not_printed(self):
        """Сцена «прибор зовут, а ответ не печатают»: без неё мутация, снимающая у
        пробы проверку ИСХОДА, выживает — зов на месте, а читатель не видит ничего.
        """
        import tempfile
        from spa_core.monitoring.card_acceptance import PROBES
        probe = PROBES["chronicle_share_reaches_the_card_index"]
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with_patched_builder(
                tmp, lambda src: src.replace(
                    "    lines.extend(chronicle_section(chronicle))\n", "", 1))
            state, reason = probe(None, repo_root=root)
        self.assertEqual(state, "not_satisfied", reason)
        self.assertIn("нет раздела тетрадей", reason)

    def test_the_probe_refuses_a_section_that_does_not_name_the_notebook(self):
        """Сцена «раздел ЕСТЬ, а тетради в нём НЕТ».

        Без неё мутация «проба не смотрит, НАЗВАНА ли тетрадь» ВЫЖИВАЕТ, и это
        измерено: сцена «ответ не печатают» отказывает РАНЬШЕ, на пустом разделе,
        то есть судит ЧУЖУЮ ветку (урок «отказ за чужим ранним `return` мутацией
        не судится»).
        """
        import tempfile
        from spa_core.monitoring.card_acceptance import PROBES
        probe = PROBES["chronicle_share_reaches_the_card_index"]
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with_patched_builder(
                tmp, lambda src: src.replace(
                    "`{row['card']}`", "(имя карточки снято сценой)", 1))
            state, reason = probe(None, repo_root=root)
        self.assertEqual(state, "not_satisfied", reason)
        self.assertIn("не назвала тетрадь", reason)

    def test_the_probe_refuses_an_import_without_a_call(self):
        """Сцена мутации «подстрока вместо зова»: детектор храповика гасится голым
        `import`, и мерка по тексту зачла бы это ложное усиление (урок ADR-1202).
        """
        import tempfile
        from spa_core.monitoring.card_acceptance import PROBES
        probe = PROBES["chronicle_share_reaches_the_card_index"]
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree_with_patched_builder(
                tmp, lambda src: src.replace(_CALL, _CALL_STRIPPED, 1))
            state, reason = probe(None, repo_root=root)
        self.assertEqual(state, "not_satisfied", reason)
        self.assertIn("зовов двери замера у читателя 0", reason)


if __name__ == "__main__":
    unittest.main()
