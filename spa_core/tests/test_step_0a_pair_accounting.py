#!/usr/bin/env python3
"""Шаг 0a обязан назвать РОД у КАЖДОЙ разобранной пары «сессия × путь».

**Замер 2026-12-14 (цикл #1444).** Тридцать одна пара «сессия × путь» не давала
записи НИ В ОДНОМ вместилище отчёта шага 0a: не краснела, не уходила в «не
измерено», не становилась свидетелем. Механизм одного такого места нашёлся
15.12 ЧТЕНИЕМ КОДА (ADR-1282, пост-петлевой фильтр тени), и ровно это —
предмет: бухгалтерии у шага 0a не было ни одной, поэтому исчезновение пары
находилось задним числом, а не прогоном.

**Остаток, названный самим ADR-1282 и закрываемый здесь:** исход `DELIVERED` не
клал пару ни в один раздел ВОВСЕ, то есть «пара разобрана и доставлена» было
НЕОТЛИЧИМО от «пары не было». Это инв. #17 дословно: измерено · измерено и
равно нулю · не измерено обязаны быть различимы.

**Замеры на живом журнале и на НАСТОЯЩИХ байтах отчёта.** Число здесь —
замер С ДАТОЙ И ЦИКЛОМ, а не константа: журнал растёт, и перепечатать чужую
цифру как свою значило бы повторить дефект, против которого набор написан.

* **#1457 (15.12):** срез по умолчанию — пар 90 · названо 90 · НЕ НАЗВАНО 0 ·
  доставленных 13; срез 250 записей — 1282 · 1282 · 0 · 123;
* **#1458 (15.12, доставка):** срез по умолчанию — пар **84** · названо **84** ·
  НЕ НАЗВАНО **0** · доставленных **11**; вместилищ прочитано из отчёта **8**;
* **положительный контроль ПРОВОДКИ на тех же байтах:** отчёт БЕЗ раздела
  доставленных — названо 0, НЕ НАЗВАНО столько же, сколько вошло. Ноль измерен,
  а не слеп;
* **положительный контроль на живом журнале (#1458):** со снятой строкой
  `pair["rel"] = rel` тот же срез даёт **84 · 63 · 21** — строка несущая, и
  мутация, её снявшая, эквивалентной НЕ является.

Население за пределами среза НЕ ИЗМЕРЕНО и нулём это не считается.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import unittest
from datetime import datetime, timezone

REPO = pathlib.Path(__file__).resolve().parents[2]
TOOL = REPO / "scripts" / "check_undelivered_work.py"
PREFIX = REPO / "scripts" / "lib" / "undelivered_prefix.py"

# FROZEN-DATE-OK: injected-clock — `now=NOW` уезжает входом в `build_report`, а
# отметки записей сцен считаются ОТ ЭТОГО ЖЕ якоря; стенных часов ни одна сцена не
# спрашивает (`.claude/rules/deployment.md` § «Время в тестах», приём №1).
NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


STEP0A = _load(TOOL, "_t_step0a_pairs")
PFX = _load(PREFIX, "_t_step0a_pairs_prefix")

SESSION, OTHER = "cycle-34686", "cycle-99867"
RAW = "/private/tmp/spa_c1444/docs/STATE.md"
REL = "docs/STATE.md"


def pair(session=SESSION, raw=RAW, rel=REL):
    return {"session": session, "raw": raw, "rel": rel}


def row(session=SESSION, path=RAW, witnesses=(), **extra):
    r = {"session": session, "path": path, "also_declared_by": list(witnesses)}
    r.update(extra)
    return r


class PairAccountingDoor(unittest.TestCase):
    """Дверь `pair_accounting` — ЗНАЧЕНИЕ, а не форма записи."""

    def _ask(self, entered, report):
        got = STEP0A.pair_accounting(entered, report)
        self.assertIsInstance(got, dict)
        if got.get("state") == STEP0A.PAIR_MEASURED:
            # «Учтено + неучтено» равно входу ПО ПОСТРОЕНИЮ. Мера, теряющая пару,
            # воспроизводила бы предмет сторожа внутри себя.
            self.assertEqual(got["accounted"] + len(got["unaccounted"]), len(entered),
                             "пара ИСЧЕЗЛА в самой бухгалтерии")
        return got

    def test_an_unnamed_pair_is_named_with_session_path_and_cause(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ — дословная форма остатка ADR-1282."""
        got = self._ask([pair()], {"findings": [], "unmeasured": []})
        self.assertEqual(len(got["unaccounted"]), 1)
        only = got["unaccounted"][0]
        self.assertEqual(only["session"], SESSION, "пара есть, автора нет")
        self.assertEqual(only["path"], RAW, "«о чём она» прочитать нечем")
        self.assertTrue(str(only.get("reason") or "").strip(),
                        "«не измерено» без причины неотличимо от «измерено и пусто»")

    def test_a_named_pair_is_accounted(self):
        """ОБРАТНАЯ ПОЛОВИНА, и она обязана ЧТО-ТО увидеть."""
        got = self._ask([pair()], {"findings": [row()]})
        self.assertEqual(got["unaccounted"], [],
                         "дверь числит неучтённой каждую пару — «находка» была бы всегда")
        self.assertEqual(got["accounted"], 1)

    def test_a_witness_closes_the_pair(self):
        """Свидетель `also_declared_by` — такое же называние пары."""
        got = self._ask([pair()], {"findings": [row(session=OTHER, witnesses=[SESSION])]})
        self.assertEqual(got["unaccounted"], [],
                         "каждая вторая запись о пути читалась бы как потерянная")

    def test_the_resolved_and_the_declared_form_are_one_pair(self):
        """Вместилища хранят путь то как объявлен, то как разрешён."""
        self.assertEqual(self._ask([pair()], {"findings": [row(path=REL)]})["unaccounted"], [])
        self.assertEqual(
            self._ask([pair()], {"findings": [row(path=REL, declared_as=RAW)]})["unaccounted"],
            [])

    def test_a_row_naming_the_pair_only_by_its_resolved_path_still_closes_it(self):
        """РАЗЛИЧАЮЩАЯ сцена: у строки `path` — ТРЕТЬЯ форма, своя пара в `rel`.

        Так выглядит свёртка двойника по ярлыку (`/tmp` ↔ `/private/tmp`): строка
        квитанции хранит СЫРУЮ форму ПЕРВОГО объявителя, а второй объявил другую,
        и единственное, что их связывает, — разрешённый путь. Сцена, где `path`
        строки уже совпадает с одной из форм пары, этого не различает ВООБЩЕ, и
        мутация «читать только `path`» на ней ВЫЖИВАЕТ (замер #1457).
        """
        twin = "/tmp/spa_c1444/docs/STATE.md"      # вторая сырая форма ТОГО ЖЕ файла
        self.assertNotEqual(twin, RAW, "«двойник» равен RAW — сцена не различает ничего")
        got = self._ask([pair(raw=twin, rel=REL)],
                        {"reaped": [row(path=RAW, rel=REL)]})
        self.assertEqual(got["unaccounted"], [],
                         "строка называет пару РАЗРЕШЁННЫМ путём, а бухгалтерия читает "
                         "только `path` — свёрнутый двойник числится потерянным")

    def test_a_row_naming_the_pair_only_by_its_declared_form_still_closes_it(self):
        """РАЗЛИЧАЮЩАЯ сцена для `declared_as`: `path` строки — третья форма."""
        got = self._ask([pair(raw=RAW, rel=None)],
                        {"dropped": [row(path=REL, declared_as=RAW)]})
        self.assertEqual(got["unaccounted"], [],
                         "строка называет пару ОБЪЯВЛЕННОЙ формой, а бухгалтерия её "
                         "не читает")

    def test_containers_are_read_from_the_report_not_declared(self):
        """Перечень-константа устарел бы молча на первом же новом разделе."""
        got = self._ask([pair()], {"findings": [], "razdel_zavtrashnego_dnya": [row()]})
        self.assertEqual(got["unaccounted"], [])
        self.assertIn("razdel_zavtrashnego_dnya", got["containers"],
                      "вместилище зачтено, но не НАЗВАНО — читатель не узнает, кто закрыл пару")

    def test_a_foreign_session_does_not_close_the_pair(self):
        """Личность сессии значима: иначе замер #1444 прочёлся бы как ноль."""
        got = self._ask([pair()], {"findings": [row(session=OTHER)]})
        self.assertEqual(len(got["unaccounted"]), 1)

    def test_a_row_without_a_session_does_not_close_anybody(self):
        """Строка без автора (`session: None`) чужую пару не закрывает."""
        got = self._ask([pair()], {"unmeasured": [{"session": None, "path": RAW,
                                                   "reason": "общая причина"}]})
        self.assertEqual(len(got["unaccounted"]), 1)

    def test_the_accounting_section_is_not_its_own_container(self):
        """Собственный раздел бухгалтерии пару НЕ закрывает — иначе мера заверяла бы
        сама себя: назвала пару потерянной и этим же её «учла».

        Сцена подаёт раздел СПИСКОМ строк намеренно. Дверь читает только списки, и
        словарь (та форма, в которой раздел живёт у `build_report`) она пропустила бы
        и без отсева — на словаре мутация «отсев снят» ВЫЖИВАЕТ, то есть такая сцена
        не различает ничего (замер #1457). Дверь публичная и вправе получить любой
        отчёт, поэтому отсев держится именно этой сценой.
        """
        report = {"findings": [], STEP0A.PAIR_ACCOUNTING_KEY: [row()]}
        self.assertEqual(len(self._ask([pair()], report)["unaccounted"]), 1,
                         "пара закрыта СОБСТВЕННОЙ строкой бухгалтерии — мера стала "
                         "тавтологией")

    def test_a_non_dict_report_is_the_third_outcome_with_a_cause(self):
        for bad in (None, [], "отчёт"):
            got = STEP0A.pair_accounting([pair()], bad)
            self.assertEqual(got["state"], STEP0A.PAIR_UNMEASURED, repr(bad))
            self.assertTrue(str(got.get("reason") or "").strip(), repr(bad))

    def test_a_non_list_of_pairs_is_the_third_outcome_with_a_cause(self):
        got = STEP0A.pair_accounting(None, {"findings": []})
        self.assertEqual(got["state"], STEP0A.PAIR_UNMEASURED)
        self.assertTrue(str(got.get("reason") or "").strip())

    def test_a_malformed_pair_is_named_not_dropped(self):
        """Запись пары, которая не словарь, — находка с причиной, а не пропуск."""
        got = self._ask(["не словарь"], {"findings": []})
        self.assertEqual(len(got["unaccounted"]), 1)
        self.assertTrue(str(got["unaccounted"][0].get("reason") or "").strip())


class WiredIntoTheRealReport(unittest.TestCase):
    """ПРОВОДКА: регистрация стои́т в петле, а не только в докстринге."""

    #: Личность сессии для сцены ПРОВОДКИ: `build_report` измеряет активность по pid
    #: из идентификатора, и форма `cycle-<N>` без ярлыка работника даёт «активность не
    #: измерена», то есть сцена не доходила бы до петли по файлам вовсе. Номер взят
    #: заведомо мёртвым ВХОДОМ (`ps` сцены отвечает «нет такого процесса»), а не
    #: угадан у живой ОС — `.claude/rules/deployment.md` § «ЛИЧНОСТЬ ПРОЦЕССА», приём №1.
    DEAD = "pid999998"

    @staticmethod
    def _git(delivered=True):
        def git(root, *args):
            a = list(args)
            if a[:1] == ["rev-parse"]:
                return 0, "a" * 40 + "\n", ""
            if a[:1] == ["cat-file"]:
                return (0, "", "") if delivered else (1, "", "fatal: not found")
            if a[:1] == ["worktree"]:
                return 0, f"worktree {root}\nHEAD {'a' * 40}\n", ""
            if a[:1] == ["ls-remote"]:
                return 0, "", ""
            return 0, "", ""
        return git

    def _report(self, tmp, raw, delivered=True):
        entry = {"session": self.DEAD, "ts": "2026-12-10T00:00:00Z",
                 "files": [raw], "summary": "сцена проводки"}
        return STEP0A.build_report(
            entries=[entry], root=tmp, base_ref="origin/main", self_session="pid999999",
            ps=lambda pid: (1, ""), git=self._git(delivered), now=NOW,
            memory_prober=lambda *a, **k: {"outcome": "ok"})

    def test_a_delivered_pair_gets_a_genus_instead_of_silence(self):
        """Предмет карточки: до этой работы исход `DELIVERED` молчал."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="spa_pairs_") as tmp:
            target = pathlib.Path(tmp) / REL
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("содержимое\n", encoding="utf-8")
            rep = self._report(tmp, REL)
        names = [r["path"] for r in rep[STEP0A.DELIVERED_KEY]]
        self.assertIn(REL, names, "доставленная пара не названа ни одним разделом")
        acc = rep[STEP0A.PAIR_ACCOUNTING_KEY]
        self.assertEqual(acc["state"], STEP0A.PAIR_MEASURED)
        self.assertEqual(acc["entered"], 1, "пара не зарегистрирована НА ВХОДЕ петли")
        self.assertEqual(acc["unaccounted"], [])

    def test_an_absolute_declaration_is_matched_to_its_resolved_form(self):
        """`raw` ≠ `rel`: объявляют АБСОЛЮТНЫМ путём, раздел хранит РАЗРЕШЁННЫЙ.

        Сцена различающая намеренно: там, где объявленная и разрешённая формы
        совпадают, снятие `pair["rel"] = rel` не меняло бы НИЧЕГО, и мутация
        выжила бы при зелёном наборе (урок «мутация без различающей сцены»).
        """
        import tempfile
        with tempfile.TemporaryDirectory(prefix="spa_pairs_") as tmp:
            target = pathlib.Path(tmp) / REL
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("содержимое\n", encoding="utf-8")
            rep = self._report(tmp, str(target))      # АБСОЛЮТНЫЙ путь в объявлении
        acc = rep[STEP0A.PAIR_ACCOUNTING_KEY]
        self.assertEqual(acc["entered"], 1)
        self.assertEqual(acc["unaccounted"], [],
                         "объявленная форма пути не сведена с разрешённой: пара названа "
                         "разделом и всё равно числится потерянной")

    def test_the_accounting_sees_a_loss_on_the_real_report(self):
        """Положительный контроль ПРОВОДКИ: снимем раздел — пара обязана всплыть.

        Без этого «неучтённых 0» на живом журнале было бы ответом слепой меры.
        """
        import tempfile
        with tempfile.TemporaryDirectory(prefix="spa_pairs_") as tmp:
            target = pathlib.Path(tmp) / REL
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("содержимое\n", encoding="utf-8")
            rep = self._report(tmp, REL)
        entered = [{"session": r["session"], "raw": r.get("declared_as"), "rel": r["path"]}
                   for r in rep[STEP0A.DELIVERED_KEY]]
        self.assertTrue(entered, "сцена ничего не доставила — мерить нечего")
        blind = {k: v for k, v in rep.items() if k != STEP0A.DELIVERED_KEY}
        got = STEP0A.pair_accounting(entered, blind)
        self.assertEqual(len(got["unaccounted"]), len(entered),
                         "мера НЕ ВИДИТ потерю: её ноль ничего не утверждает")

    def test_a_container_that_stores_only_the_resolved_path_still_closes_the_pair(self):
        """ШЕСТЬ живых вместилищ из восьми хранят ТОЛЬКО разрешённый путь.

        Замер на живом отчёте (цикл #1458, срез по умолчанию): `declared_as`
        несут `delivered` (11 строк из 11) и `findings` (23 из 23); `card_closed`,
        `dropped`, `shadowed`, `stale_copies`, `unannounced` и `unmeasured` —
        **ни одной строки из 172**, у них один `path` = `rel`. Поэтому
        сцена-сосед, где пара попадает в раздел, несущий и объявленную форму,
        НЕ РАЗЛИЧАЕТ ничего: пара закрывается по `raw`, и
        снятие `pair["rel"] = rel` переживает весь набор (мутация #18 первого
        прогона ВЫЖИЛА при 28 зелёных).

        **Выживание эквивалентностью НЕ БЫЛО, и это измерено на живом журнале:**
        с тем же снятием строка отчёта даёт `разобрано 84 · названо 63 · НЕ
        НАЗВАНО 21` против `84 · 84 · 0` на целых байтах. Сцена воспроизводит ту
        же форму вместилища в одноразовом дереве, а не ждёт журнала.

        Подмена живёт в контекстном менеджере и возвращается (урок ADR-1075 про
        соседа по процессу): дверь, пережившая сцену, глушит чужой контроль.
        """
        import tempfile
        from unittest import mock
        real = STEP0A.pairs_named_by_report

        def only_resolved(report):
            """Вместилище, хранящее ОДИН разрешённый путь — форма пяти живых."""
            if not isinstance(report, dict):
                return real(report)
            thin = {}
            for key, rows in report.items():
                if isinstance(rows, list):
                    thin[key] = [{k: v for k, v in r.items() if k != "declared_as"}
                                 if isinstance(r, dict) else r for r in rows]
                else:
                    thin[key] = rows
            return real(thin)

        with tempfile.TemporaryDirectory(prefix="spa_pairs_") as tmp:
            target = pathlib.Path(tmp) / REL
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("содержимое\n", encoding="utf-8")
            plain = self._report(tmp, str(target))       # АБСОЛЮТНЫЙ путь в объявлении
            with mock.patch.object(STEP0A, "pairs_named_by_report", only_resolved):
                thinned = self._report(tmp, str(target))
        # ОБРАТНАЯ ПОЛОВИНА: сцена обязана что-то УВИДЕТЬ, иначе «ничего не
        # сломалось» означало бы «нечего было ломать» (урок о половине, которая
        # не увидела ничего).
        rows = plain[STEP0A.DELIVERED_KEY]
        self.assertTrue(rows, "сцена ничего не доставила — вместилища нет вовсе")
        self.assertNotEqual(rows[0].get("declared_as"), rows[0].get("path"),
                            "объявленная и разрешённая формы совпали: сцена не "
                            "различает снятие `pair['rel'] = rel` вовсе")
        acc = thinned[STEP0A.PAIR_ACCOUNTING_KEY]
        self.assertEqual(acc["entered"], 1)
        self.assertEqual(acc["unaccounted"], [],
                         "вместилище назвало пару РАЗРЕШЁННЫМ путём, а разрешённой "
                         "формы в паре нет: пара названа отчётом и всё равно "
                         "числится потерянной")
        # И сама подмена снята: дверь вернулась к своей реализации.
        self.assertIs(STEP0A.pairs_named_by_report, real)

    def test_an_unaccounted_pair_does_not_move_the_exit_code(self):
        """Тот же вопрос, что у соседа, но на сцене, где неучтённая пара ЕСТЬ.

        Сосед `test_the_accounting_does_not_move_the_exit_code` утверждает
        ОТСУТСТВИЕ влияния на сцене с НУЛЁМ неучтённых — и потому зелен даже
        без двери вовсе (замер #1458: он единственный из 28 проходил на чистой
        базе). Мутация «бухгалтерия держит код возврата» его пережила: условие
        `if unaccounted` на такой сцене ложно, и ветка не исполняется ни разу.

        Неучтённую пару в живом отчёте взять негде — после этой работы её не
        производит ни одна ветка, и это ровно тот ноль, который мы и хотели.
        Поэтому сцена ослепляет ЕДИНСТВЕННУЮ дверь чтения вместилищ: все пары
        становятся неучтёнными, и вопрос «трогает ли это код возврата» получает
        сцену, на которой ответ различим.
        """
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory(prefix="spa_pairs_") as tmp:
            target = pathlib.Path(tmp) / REL
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("содержимое\n", encoding="utf-8")
            with mock.patch.object(STEP0A, "pairs_named_by_report",
                                   lambda report: set()):
                rep = self._report(tmp, REL)
        acc = rep[STEP0A.PAIR_ACCOUNTING_KEY]
        self.assertEqual(len(acc["unaccounted"]), 1,
                         "сцена не произвела неучтённой пары — мерить нечего")
        self.assertEqual(rep["exit_code"], 0,
                         "дефект МЕРЫ покрасил код возврата: «отчёт потерял пару» "
                         "и «работа недоставлена» слиты в одно утверждение "
                         "(дефект ADR-1277 на новом месте)")

    def test_both_sections_are_declared_before_the_earliest_return(self):
        """Отсутствие раздела читатель обязан понять как «пары не считали»."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="spa_pairs_") as tmp:
            early = STEP0A.build_report(
                entries=[], root=tmp, base_ref="refs/heads/no-such-base",
                self_session="pid999999", ps=lambda pid: (1, ""),
                git=lambda root, *a: (1, "", "fatal: not a valid object name"),
                now=NOW, memory_prober=lambda *a, **k: {"outcome": "ok"})
        self.assertEqual(early["exit_code"], 2, "сцена раннего возврата не воспроизведена")
        self.assertIn(STEP0A.DELIVERED_KEY, early)
        self.assertIn(STEP0A.PAIR_ACCOUNTING_KEY, early)
        self.assertEqual(early[STEP0A.PAIR_ACCOUNTING_KEY]["state"], STEP0A.PAIR_UNMEASURED)
        self.assertTrue(str(early[STEP0A.PAIR_ACCOUNTING_KEY].get("reason") or "").strip())

    def test_the_accounting_does_not_move_the_exit_code(self):
        """«Отчёт потерял пару» и «работа недоставлена» — РАЗНЫЕ утверждения."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="spa_pairs_") as tmp:
            target = pathlib.Path(tmp) / REL
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("содержимое\n", encoding="utf-8")
            rep = self._report(tmp, REL)
        self.assertEqual(rep["exit_code"], 0,
                         "доставленная пара, получив РОД, покрасила код возврата")


class RenderNamesThePairs(unittest.TestCase):
    """Человеческий отчёт печатает бухгалтерию ВСЕГДА, включая измеренный ноль."""

    @staticmethod
    def _base(**over):
        rep = {"base_ref": "origin/main", "base_sha": "a" * 40, "entries_checked": 1,
               "sessions_active": 0, "sessions_checked": 1, "grace_hours": 6,
               "findings": [], "card_findings": [], "fresh": [], "stale_copies": [],
               "reaped": [], "nowhere": [], "by_design": [], "dropped": [],
               "card_closed": [], "deleted_on_origin": [], "on_branch": [],
               "shadowed": [], "branches_with_owner_work": [], "branches_code_only": [],
               "unmeasured": [], "dead_worktrees": [], "orphan_registrations": [],
               "unannounced": [], "checkouts": [], "exit_code": 0,
               "blob_history": {"state": "measured", "repo": "/x", "base_sha": "a" * 40,
                                "rejected": []},
               "memory_claims": {"outcome": "ok"},
               STEP0A.DELIVERED_KEY: [],
               STEP0A.PAIR_ACCOUNTING_KEY: {"state": "measured", "entered": 0,
                                            "accounted": 0, "unaccounted": [],
                                            "containers": [], "reason": None}}
        rep.update(over)
        return rep

    def test_a_measured_zero_is_printed(self):
        out = STEP0A.render(self._base())
        self.assertIn("БУХГАЛТЕРИЯ ПАР", out,
                      "измеренный ноль не напечатан — он слился бы с «пары не считали»")

    def test_the_marker_is_not_borrowed_from_the_receipt_block(self):
        """Маркер 🧾 принадлежит блоку квитанций снятых деревьев, и соседние сцены
        выбирают СВОЮ строку по нему (`ln.startswith("🧾")`). Второй владелец маркера
        перехватывал бы чужую строку — и это был бы дефект ЭТОЙ работы, а не их."""
        for rep in (self._base(),
                    self._base(**{STEP0A.PAIR_ACCOUNTING_KEY: {
                        "state": "unmeasured", "entered": None, "accounted": None,
                        "unaccounted": [], "containers": [], "reason": "почему-то"}})):
            mine = [ln for ln in STEP0A.render(rep).splitlines()
                    if "«сессия × путь»" in ln]
            self.assertTrue(mine, "строки бухгалтерии в отчёте нет вовсе")
            for ln in mine:
                self.assertFalse(ln.startswith("🧾"),
                                 f"занят чужой маркер блока квитанций: {ln}")

    def test_an_unaccounted_pair_is_printed_by_name(self):
        out = STEP0A.render(self._base(**{
            STEP0A.PAIR_ACCOUNTING_KEY: {"state": "measured", "entered": 1, "accounted": 0,
                                         "unaccounted": [{"session": SESSION, "path": RAW,
                                                          "rel": REL, "reason": "причина"}],
                                         "containers": [], "reason": None}}))
        self.assertIn(RAW, out)
        self.assertIn(SESSION, out, "пара напечатана без автора")

    def test_the_third_outcome_is_printed_with_its_cause(self):
        out = STEP0A.render(self._base(**{
            STEP0A.PAIR_ACCOUNTING_KEY: {"state": "unmeasured", "entered": None,
                                         "accounted": None, "unaccounted": [],
                                         "containers": [], "reason": "журнал не прочитан"}}))
        self.assertIn("НЕ СОЧТЕНЫ", out)
        self.assertIn("журнал не прочитан", out, "третий исход напечатан без причины")


class ReachesThePrompt(unittest.TestCase):
    """Находка без читателя внутри цикла — тишина (ADR-526)."""

    def test_a_measured_zero_keeps_the_prompt_clean(self):
        self.assertEqual(PFX.pair_accounting_part(
            {"pair_accounting": {"state": "measured", "unaccounted": []}}), "")

    def test_unaccounted_pairs_reach_the_prompt_by_name(self):
        line = PFX.pair_accounting_part({"pair_accounting": {
            "state": "measured",
            "unaccounted": [{"session": SESSION, "path": RAW, "reason": "r"}]}})
        self.assertIn(RAW, line)
        self.assertIn(SESSION, line)

    def test_a_missing_section_renders_as_not_counted(self):
        """Молчание читалось бы как «ни одна пара не потеряна» — fail-OPEN."""
        line = PFX.pair_accounting_part({})
        self.assertIn("НЕ СОЧТЕНЫ", line)
        self.assertIn("раздела нет", line, "причина не названа")

    def test_an_unknown_state_is_not_silence(self):
        line = PFX.pair_accounting_part({"pair_accounting": {"state": "ladno",
                                                            "reason": "почему-то"}})
        self.assertIn("НЕ СОЧТЕНЫ", line)
        self.assertIn("ladno", line, "незнакомый исход выдан за вердикт")

    def test_a_missing_pair_section_does_not_blind_the_whole_step(self):
        """Раздел не в `FINDING_SECTIONS`: его отсутствие гасит вердикт О ПАРАХ,
        а НЕ вердикт о потерянной работе (дословно довод ADR-1208)."""
        self.assertNotIn(PFX.PAIR_SECTION, PFX.FINDING_SECTIONS)
        doc = {"findings": [{"session": SESSION, "path": REL, "state": "absent"}],
               "orphan_registrations": [], "unmeasured": [], "sibling_clones": [],
               "memory_claims": {"outcome": "ok"}}
        got = PFX.prefix(1, doc)
        self.assertIn("ПОДНЯТЬ", got, "вердикт о работе погашен отсутствием раздела о парах")
        self.assertIn("НЕ СОЧТЕНЫ", got, "про пары не сказано ничего")

    def test_the_pair_line_is_a_separate_kind_from_the_raise_order(self):
        """Склеить «мера потеряла пару» с «поднять работу» значило бы вернуть
        дефект ADR-1277 на новом месте."""
        doc = {"findings": [], "orphan_registrations": [], "unmeasured": [],
               "sibling_clones": [], "memory_claims": {"outcome": "ok"},
               "pair_accounting": {"state": "measured",
                                   "unaccounted": [{"session": SESSION, "path": RAW,
                                                    "reason": "r"}]}}
        got = PFX.prefix(0, doc)
        self.assertIn("БЕЗ РОДА", got)
        self.assertNotIn("ПОДНЯТЬ", got, "дефект меры выдан за приказ поднять работу")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
