# -*- coding: utf-8 -*-
"""Двадцать первая дверь доставки (ADR-1330) — ССЫЛКА ВПЕРЁД ИЗ АРХИВА.

Авария, которую воспроизводит батарея (21.12, цикл #1511 → найдено #1512,
записано в заказ G1281 п. 5): мёртвая сессия сняла тело заказа в архив,
дописала архиву «живой заказ — **G1280** в карточке» и УМЕРЛА, не написав
``### Заказ G1280`` НИГДЕ. Ротация доставлена НАПОЛОВИНУ, и молчали ВСЕ
соседи: пин байтов (ADR-774) сверил ту же претензию с ней же, гейт разбора
(ADR-886/1200) молчал верно (`*.md` не объявлял себя Python), двойник
заголовка (ADR-1220) судит КРАТНОСТЬ и ТЕЛО, цепь преемников (ADR-1243)
смотрит ТОЛЬКО внутрь тетради, а у этой претензии концы в РАЗНЫХ файлах.
Счёт заголовков тоже молчит: заголовок становится заглушкой, итог не
меняется.

Класс ИЗМЕРЕН прибором ADR-1329 (замер 21.12 на `origin/main`: претензий
объявленной формы 37, слабая ось 478, адресат на месте 23, СТОЯЧИХ находок 0,
записей о ПРОШЛОМ 3, адрес НЕ НАЗВАН 7). Чего у класса не было — ВОПРОСА В
МОМЕНТ ДОСТАВКИ: он находился ПРОГОНОМ прибора, то есть ПОСЛЕ пуша. Ровно ту
же разницу закрывали ADR-889, ADR-1060, ADR-1073, ADR-1112, ADR-1220,
ADR-1239 и ADR-1243.

Времени в тестах нет; номеров процессов нет; имя ветки одноразовой сцены
объявлено входом (``git init -b main``) — три двери хоста закрыты
(`.claude/rules/deployment.md`). Живое дерево не трогается: сцены живут в
одноразовом каталоге.
"""
import ast
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parents[2]
PUSHER = _ROOT / "push_to_github.py"
BATCH = _ROOT / "push_to_github_batch.py"
CENSUS = _ROOT / "scripts" / "archive_forward_reference_census.py"

#: Имя ветки сцены — ВХОД, а не умолчание хоста: `init.defaultBranch` на
#: `ubuntu-latest` даёт `master`, на Маке `main`, и фикстура, назвавшая потом
#: `origin/main`, была бы зелена здесь и красна там.
SCENE_BRANCH = "main"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"не ввезён: {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pusher():
    return _load(PUSHER, "_pusher_1330")


def census():
    return _load(CENSUS, "_census_1330")


#: Охват и адрес тетради объявляет САМ прибор — батарея их не выдумывает,
#: иначе сцена судила бы о множестве, которого дверь не видит.
_C = census()
ARCHIVE_GLOB = _C.ARCHIVE_GLOB
NOTEBOOK_REL = _C.NOTEBOOK_REL
ARCHIVE_REL = "docs/journal/CARD-archive-scene-1330.md"
ARCHIVE_TWO_REL = "docs/journal/CARD-archive-scene-1330-second.md"

#: Тетрадь, где живой заказ — G1280, а G1279 ушёл в заглушку. Формулировки
#: дословно с живой карточки, а не выдуманы.
CARD_LIVE_1280 = (
    "---\nstatus: in-progress\n---\n\n"
    "# TASK — Portfolio CIO (сцена ADR-1330)\n\n"
    "### Заказ G1280 (следующему циклу)\n"
    "**1. ТЗ и приёмки читать ПРИБОРАМИ.**\n\n"
    "### Заказ G1279 — В АРХИВЕ\n"
    "Тело снято циклом #1510. Живой заказ — **G1280** ВЫШЕ.\n"
)

#: Та же тетрадь ПОСЛЕ половины ротации: тело G1280 снято, преемник НЕ написан.
CARD_ORPHANED = (
    "---\nstatus: in-progress\n---\n\n"
    "# TASK — Portfolio CIO (сцена ADR-1330)\n\n"
    "### Заказ G1280 — В АРХИВЕ\n"
    "Тело снято циклом #1511. Живой заказ — **G1281** в карточке.\n\n"
    "### Заказ G1279 — В АРХИВЕ\n"
    "Тело снято циклом #1510. Живой заказ — **G1280** ВЫШЕ.\n"
)

#: Тетрадь ПОСЛЕ целой ротации: преемник написан.
CARD_LIVE_1281 = (
    "---\nstatus: in-progress\n---\n\n"
    "# TASK — Portfolio CIO (сцена ADR-1330)\n\n"
    "### Заказ G1281 (следующему циклу)\n"
    "**1. ТЗ и приёмки читать ПРИБОРАМИ.**\n\n"
    "### Заказ G1280 — В АРХИВЕ\n"
    "Тело снято циклом #1511. Живой заказ — **G1281** в карточке.\n\n"
    "### Заказ G1279 — В АРХИВЕ\n"
    "Тело снято циклом #1510. Живой заказ — **G1280** ВЫШЕ.\n"
)

#: Архив ДО: ссылается на G1280, и G1280 в тетради ЕСТЬ.
ARCHIVE_BEFORE = (
    "# Архив заказов (сцена ADR-1330)\n\n"
    "### Перенесено циклом #1510 — заказ G1279 ИЗ КАРТОЧКИ\n"
    "Тело заказа. Живой заказ — **G1280** в карточке.\n"
)

#: Архив ПОСЛЕ половины ротации — дословная форма аварии 21.12: архив
#: объявляет преемника, которого НЕ НАПИСАЛИ НИГДЕ.
ARCHIVE_HALF = (
    ARCHIVE_BEFORE
    + "\n### Перенесено циклом #1511 — заказ G1280 ИЗ КАРТОЧКИ\n"
      "Тело заказа. Живой заказ — **G1281** в карточке.\n"
)


class TheSceneIsRealBeforeAnythingIsJudged(unittest.TestCase):
    """Предпосылка батареи ИЗМЕРЕНА прибором, а не объявлена прозой."""

    def setUp(self):
        self.m = census()
        self.door, why = self.m._successor_door(CENSUS.parent)
        self.assertIsNotNone(self.door, why)

    def _v(self, archive_text, card_text):
        allnum, live = self.m.headings(card_text, self.door)
        return self.m.verdict([(ARCHIVE_REL, archive_text, None)],
                              (allnum, live), door=self.door)

    def test_the_before_side_leads_where_it_points(self):
        v = self._v(ARCHIVE_BEFORE, CARD_LIVE_1280)
        self.assertEqual(v["dangling"], [])
        self.assertEqual(v["misaddressed"], [])
        self.assertEqual(v["claims"], 1)

    def test_the_half_rotation_is_a_dangling_reference(self):
        """Дословная форма аварии 21.12: номера нет НИГДЕ."""
        v = self._v(ARCHIVE_HALF, CARD_ORPHANED)
        self.assertEqual([r["number"] for r in v["dangling"]], ["G1281"])

    def test_the_whole_rotation_is_not_a_finding(self):
        """Иначе дверь краснела бы на ВЕРНОЙ работе каждого цикла."""
        v = self._v(ARCHIVE_HALF, CARD_LIVE_1281)
        self.assertEqual(v["dangling"], [])
        self.assertEqual(v["misaddressed"], [])


class _Scene:
    """Одноразовая сцена: remote несёт сторону «ДО», дерево — доставку."""

    def __init__(self, archive_text: Optional[str] = ARCHIVE_BEFORE,
                 card_text: Optional[str] = CARD_LIVE_1280,
                 archive_rel: str = ARCHIVE_REL,
                 card_rel: str = NOTEBOOK_REL,
                 extra: Optional[dict] = None):
        self.dir = Path(tempfile.mkdtemp(prefix="scene1330_"))
        self.remote = self.dir / "remote.git"
        self.work = self.dir / "work"
        self.archive_rel, self.card_rel = archive_rel, card_rel
        subprocess.run(["git", "init", "--bare", "-b", SCENE_BRANCH,
                        str(self.remote)], check=True, capture_output=True)
        subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(self.work)],
                       check=True, capture_output=True)
        for rel, text in list((extra or {}).items()) + [
                (archive_rel, archive_text), (card_rel, card_text)]:
            if text is None:
                continue
            self._write(rel, text)
        (self.work / "README.md").write_text("сцена\n", encoding="utf-8")
        self._git("config", "user.email", "scene@spa")
        self._git("config", "user.name", "scene")
        self._git("add", "-A")
        self._git("commit", "-m", "сцена: вселенная ДО доставки")
        self._git("remote", "add", "origin", str(self.remote))
        self._git("push", "-u", "origin", SCENE_BRANCH)

    def _write(self, rel, text):
        path = self.work / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8")
        return path

    def _git(self, *args):
        return subprocess.run(["git", "-C", str(self.work), *args], check=True,
                              capture_output=True)

    def deliver(self, **pages) -> list:
        """``deliver(archive=…, card=…)`` → абсолютные пути уезжающих страниц."""
        out = []
        for which, text in pages.items():
            rel = {"archive": self.archive_rel,
                   "card": self.card_rel}.get(which, which)
            out.append(str(self._write(rel, text)))
        return out

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class _GateCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()

    def _call(self, paths, runner=None, **kw):
        return self.p.enforce_delivery_archive_forward_reference(
            paths if isinstance(paths, list) else [paths],
            runner_file=runner or str(PUSHER), branch=SCENE_BRANCH, **kw)


class TheDoorIsDifferential(_GateCase):
    """Отказ только на РОСТЕ: три давних находки чужую починку не запирают."""

    def test_the_half_rotation_is_refused_and_named_in_the_head(self):
        """Имя архива и НОМЕР обязаны стоять В ГОЛОВЕ отказа.

        Проверка «подстрока есть где-нибудь в тексте» была бы тавтологией:
        отказ сам РАССКАЗЫВАЕТ про аварию 21.12 и называет G1280 в прозе —
        урок #1407 (мутация, спрятавшая токен в голове, пережила бы её).
        """
        scene = _Scene()
        try:
            with self.assertRaises(
                    self.p.DeliveryGrowsArchiveForwardRefs) as cm:
                self._call(scene.deliver(archive=ARCHIVE_HALF))
            head = str(cm.exception).split("\n")[0]
            self.assertIn("G1281", head, f"голова отказа: {head}")
            #: Номер обязан стоять в СТРУКТУРНОЙ части головы, а не только
            #: внутри процитированного предложения: прибор режет предложение
            #: до 160 символов, и у длинной претензии номер из цитаты ВЫПАЛ
            #: БЫ. Без этой строки мутация «номер скрыт в обоих местах»
            #: выживала за счёт цитаты (замер 21.12, M15).
            self.assertIn("### Заказ G1281", head, f"голова отказа: {head}")
            self.assertIn("CARD-archive-scene-1330.md", head,
                          f"голова отказа: {head}")
            self.assertIn("--allow-archive-forward-ref", str(cm.exception))
        finally:
            scene.close()

    def test_both_halves_in_one_push_pass(self):
        """Несущая половина: ротация, довезённая ЦЕЛИКОМ, не находка."""
        scene = _Scene()
        try:
            verdicts = self._call(scene.deliver(archive=ARCHIVE_HALF,
                                                card=CARD_LIVE_1281))
            self.assertEqual([v["state"] for v in verdicts], ["clean"])
            self.assertIn("ведёт туда, куда послали",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()

    def test_a_preexisting_finding_is_named_and_does_not_block(self):
        scene = _Scene(archive_text=ARCHIVE_HALF, card_text=CARD_ORPHANED)
        try:
            verdicts = self._call(scene.deliver(
                archive=ARCHIVE_HALF + "\nДописана строка, обрыв НЕ мой.\n"))
            states = {v["state"] for v in verdicts}
            self.assertIn("debt", states)
            self.assertNotIn("grown", states)
            self.assertIn("не этой доставки",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()

    def test_a_fix_passes_and_is_named_clean(self):
        scene = _Scene(archive_text=ARCHIVE_HALF, card_text=CARD_ORPHANED)
        try:
            verdicts = self._call(scene.deliver(card=CARD_LIVE_1281))
            self.assertEqual([v["state"] for v in verdicts], ["clean"])
        finally:
            scene.close()

    def test_a_brand_new_archive_with_a_dangling_claim_is_growth(self):
        """Страницы на origin НЕТ — она рождается судимой доставкой."""
        scene = _Scene(archive_text=None)
        try:
            with self.assertRaises(self.p.DeliveryGrowsArchiveForwardRefs):
                self._call(scene.deliver(archive=ARCHIVE_HALF))
        finally:
            scene.close()


class TheTwoEndsLiveInDifferentFiles(_GateCase):
    """Предмет двери: концы претензии в РАЗНЫХ файлах — потому соседи слепы."""

    def test_removing_the_heading_an_archive_points_at_is_growth(self):
        """Доставлена ОДНА тетрадь, а сломался указатель В АРХИВЕ.

        Ровно эта сцена отличает двадцать первую дверь от девятнадцатой
        (ADR-1243): та смотрит ТОЛЬКО внутрь тетради и о претензии, живущей в
        архиве, не знает ничего.
        """
        scene = _Scene()
        try:
            without = CARD_LIVE_1280.replace(
                "### Заказ G1280 (следующему циклу)\n"
                "**1. ТЗ и приёмки читать ПРИБОРАМИ.**\n\n", "")
            self.assertNotIn("G1280 (следующему циклу)", without)
            with self.assertRaises(
                    self.p.DeliveryGrowsArchiveForwardRefs) as cm:
                self._call(scene.deliver(card=without))
            self.assertIn("G1280", str(cm.exception).split("\n")[0])
        finally:
            scene.close()

    def test_the_nineteenth_door_is_silent_on_the_same_bytes(self):
        """Положительный контроль ОТЛИЧИЯ: сосед молчит, и молчит ВЕРНО."""
        scene = _Scene()
        try:
            without = CARD_LIVE_1280.replace(
                "### Заказ G1280 (следующему циклу)\n"
                "**1. ТЗ и приёмки читать ПРИБОРАМИ.**\n\n", "")
            paths = scene.deliver(card=without)
            #: Девятнадцатая дверь судит ЗАГЛУШКУ, назвавшую преемника; здесь
            #: заглушка G1279 называет G1280, которого в тетради уже нет, —
            #: то есть сосед эту ПОЛОВИНУ видит. Предмет различия в другом:
            #: претензию, живущую В АРХИВЕ, он не видит ВООБЩЕ, и сцена ниже
            #: это и меряет — тетрадь цела, сломан только архив.
            whole = _Scene()
            try:
                arch_paths = whole.deliver(archive=ARCHIVE_HALF)
                neighbour = self.p.enforce_delivery_order_successor_exists(
                    arch_paths, runner_file=str(PUSHER), branch=SCENE_BRANCH)
                self.assertEqual(
                    neighbour, [],
                    "сосед обязан МОЛЧАТЬ: в наборе нет карточек трекера")
                with self.assertRaises(
                        self.p.DeliveryGrowsArchiveForwardRefs):
                    self._call(arch_paths)
            finally:
                whole.close()
            self.assertTrue(paths)
        finally:
            scene.close()


class TheIdentityIsThePairPageAndNumber(_GateCase):
    """Тождество находки — ПАРА «страница + номер», и альтернативы ошибаются."""

    def test_a_moved_claim_at_the_same_pair_is_not_growth(self):
        """НОМЕР СТРОКИ мерой не является: архив дописывают каждым циклом."""
        scene = _Scene(archive_text=ARCHIVE_HALF, card_text=CARD_ORPHANED)
        try:
            moved = ("# Архив заказов (сцена ADR-1330)\n\n"
                     "## Новый большой раздел\n\nМного новых строк.\n\n"
                     "ещё строка\n\nещё строка\n\n"
                     + ARCHIVE_HALF.split("\n\n", 1)[1])
            verdicts = self._call(scene.deliver(archive=moved))
            self.assertNotIn("grown", {v["state"] for v in verdicts})
        finally:
            scene.close()

    def test_the_same_page_lying_about_a_DIFFERENT_number_is_growth(self):
        """Иначе «перестал врать про G1281, зато соврал про G1290» прошло бы."""
        scene = _Scene(archive_text=ARCHIVE_HALF, card_text=CARD_ORPHANED)
        try:
            other = ARCHIVE_HALF.replace("— **G1281** в карточке",
                                         "— **G1290** в карточке")
            self.assertNotEqual(other, ARCHIVE_HALF, "сцена не сменила номер")
            with self.assertRaises(
                    self.p.DeliveryGrowsArchiveForwardRefs) as cm:
                self._call(scene.deliver(archive=other))
            self.assertIn("G1290", str(cm.exception).split("\n")[0])
        finally:
            scene.close()

    def test_a_second_claim_about_the_same_pair_is_not_a_second_finding(self):
        """Второе предложение о ТОМ ЖЕ номере — тот же один указатель."""
        scene = _Scene(archive_text=ARCHIVE_HALF, card_text=CARD_ORPHANED)
        try:
            twice = ARCHIVE_HALF + "\nИ ещё раз: живой заказ — **G1281** в карточке.\n"
            verdicts = self._call(scene.deliver(archive=twice))
            self.assertNotIn("grown", {v["state"] for v in verdicts})
        finally:
            scene.close()

    def test_the_same_number_dangling_on_a_NEW_page_is_growth(self):
        """Личность несёт и СТРАНИЦУ: иначе вторая врущая страница прошла бы.

        Тождество «только номер» объявило бы новый архив, повторивший ту же
        ложь, давним долгом — и доставка пронесла бы ВТОРОЙ сломанный
        указатель под видом первого.
        """
        scene = _Scene(archive_text=ARCHIVE_HALF, card_text=CARD_ORPHANED)
        try:
            twin = ("# Второй архив (сцена ADR-1330)\n\n"
                    "### Перенесено циклом #1511 — заказ G1280 ИЗ КАРТОЧКИ\n"
                    "Тело заказа. Живой заказ — **G1281** в карточке.\n")
            with self.assertRaises(
                    self.p.DeliveryGrowsArchiveForwardRefs) as cm:
                self._call(scene.deliver(**{ARCHIVE_TWO_REL: twin}))
            head = str(cm.exception).split("\n")[0]
            self.assertIn("second.md", head, f"голова отказа: {head}")
        finally:
            scene.close()

    def test_a_claim_sent_to_the_WRONG_place_is_growth_too(self):
        """Род `misaddressed` — тоже РОСТ, и своей сценой, а не соседней.

        Без неё мутация «судить только `dangling`» пережила бы батарею:
        номер СУЩЕСТВУЕТ, но не там, куда послали, — читатель идёт по адресу
        и не находит его.
        """
        scene = _Scene()
        try:
            wrong = (ARCHIVE_BEFORE
                     + "\nЖивой заказ — **G1280** ВЫШЕ, в этом же архиве.\n")
            with self.assertRaises(
                    self.p.DeliveryGrowsArchiveForwardRefs) as cm:
                self._call(scene.deliver(archive=wrong))
            head = str(cm.exception).split("\n")[0]
            self.assertIn("НЕВЕРНОМУ адресу", head, f"голова отказа: {head}")
            self.assertIn("G1280", head, f"голова отказа: {head}")
        finally:
            scene.close()

    def test_a_half_fix_that_only_changes_the_kind_is_not_growth(self):
        """РОД в тождество НЕ входит — иначе отказ пришёл бы на УЛУЧШЕНИИ.

        `dangling` («номера нет НИГДЕ») → `misaddressed` («номер есть, но в
        соседнем архиве») есть ПОЛОВИНА починки. Включи род в тождество — и
        она читалась бы как НОВАЯ находка.
        """
        scene = _Scene(archive_text=ARCHIVE_HALF, card_text=CARD_ORPHANED)
        try:
            second = ("# Второй архив (сцена ADR-1330)\n\n"
                      "### Заказ G1281 — В АРХИВЕ\nТело лежит здесь.\n")
            verdicts = self._call(
                scene.deliver(archive=ARCHIVE_HALF, **{ARCHIVE_TWO_REL: second}))
            states = {v["state"] for v in verdicts}
            self.assertIn("debt", states, f"состояния: {states}")
            self.assertNotIn("grown", states, f"состояния: {states}")
            kinds = {v.get("kind") for v in verdicts if v["state"] == "debt"}
            self.assertIn("misaddressed", kinds,
                          "род обязан СМЕНИТЬСЯ, иначе сцена тавтологична")
        finally:
            scene.close()


class TheSubjectIsChosenByBytesAndDeclaredScope(_GateCase):

    def test_a_set_without_archive_or_notebook_is_judged_as_nothing(self):
        scene = _Scene()
        try:
            paths = scene.deliver(**{"docs/journal/2026-W99-scene.md":
                                     "# обычная страница\n"})
            self.assertEqual(self._call(paths), [])
            self.assertIn("судить нечего",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()

    def test_a_second_notebook_is_named_unmeasured_not_judged(self):
        """Охват ADR-1329 объявляет ОДНУ тетрадь — и это граница ОХВАТА."""
        scene = _Scene()
        try:
            other = "nimbalyst-local/tracker/inbox-other-notebook.md"
            verdicts = self._call(scene.deliver(**{other: CARD_LIVE_1280}))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("граница ОХВАТА", verdicts[0]["reason"])
        finally:
            scene.close()

    def test_a_page_outside_the_delivery_tree_is_unmeasured_not_judged(self):
        """Корень ЕСТЬ, а страница лежит ВНЕ него — своя ветка, своя причина.

        Без этой сцены мутация «ветку `inside` снять» ВЫЖИВАЛА (замер 21.12,
        M22): в дереве БЕЗ git её подменяла соседняя ветка «вершина не
        спрошена», и редундантность читалась как достаточность. Здесь вершина
        СПРОШЕНА — и неуместный путь обязан получить СВОЙ отказ в измерении,
        а не поехать в разбор с выдуманным относительным путём.
        """
        scene = _Scene()
        outside = Path(tempfile.mkdtemp(prefix="fwdoutside1330_"))
        try:
            stray = outside / "docs" / "journal" / "CARD-archive-stray.md"
            stray.parent.mkdir(parents=True, exist_ok=True)
            stray.write_text(ARCHIVE_HALF, encoding="utf-8")
            paths = scene.deliver(archive=ARCHIVE_BEFORE) + [str(stray)]
            verdicts = self._call(paths)
            reasons = [v.get("reason", "") for v in verdicts
                       if v["state"] == "unmeasured"]
            self.assertTrue(
                any("не лежит внутри дерева" in r for r in reasons),
                f"состояния: {[(v['state'], v.get('reason')) for v in verdicts]}")
        finally:
            shutil.rmtree(outside, ignore_errors=True)
            scene.close()

    def test_the_generated_board_is_not_the_subject(self):
        scene = _Scene()
        try:
            self.assertEqual(
                self._call(scene.deliver(
                    **{"nimbalyst-local/tracker/_BOARD.md": CARD_LIVE_1280})),
                [])
        finally:
            scene.close()

    def test_the_gate_reads_the_same_scope_as_the_prober(self):
        """Положительный контроль против ДРЕЙФА двух чтений одного охвата.

        Гейт читает объявленный `glob` `fnmatch`-ем (по дереву GIT `Path.glob`
        ходить не умеет), прибор — `Path.glob`-ом. Что оба чтения дают ОДНО
        множество, меряется НА НАСТОЯЩЕМ дереве, а не утверждается прозой.
        """
        p = self.p
        by_prober = {str(x.relative_to(_ROOT))
                     for x in _ROOT.glob(ARCHIVE_GLOB)}
        self.assertTrue(by_prober, "в дереве нет ни одного архива охвата")
        for rel in sorted(by_prober):
            self.assertTrue(p._forward_scope_match(rel, ARCHIVE_GLOB), rel)
        #: Последний случай — РАЗЛИЧАЮЩИЙ, и без него мутация «охват без
        #: счёта компонент» ВЫЖИВАЛА (замер 21.12, M1): у первых четырёх
        #: `fnmatch` и `Path.glob` отвечают ОДИНАКОВО, потому что мешает
        #: буквальная голова `docs/journal/CARD-archive-`. Расходятся они
        #: ровно там, где `*` обязан НЕ переходить через `/`.
        for rel in ("docs/journal/2026-W52.md",
                    "docs/journal/sub/CARD-archive-x.md",
                    "docs/CARD-archive-x.md",
                    "docs/journal/CARD-archive-x.txt",
                    "docs/journal/CARD-archive-a/b.md"):
            self.assertNotIn(rel, by_prober)
            self.assertFalse(p._forward_scope_match(rel, ARCHIVE_GLOB), rel)

    def test_the_literal_head_of_the_scope_is_the_directory_to_list(self):
        p = self.p
        self.assertEqual(p._forward_glob_prefix(ARCHIVE_GLOB),
                         "docs/journal/")
        self.assertEqual(p._forward_glob_prefix("*.md"), "")
        self.assertEqual(p._forward_glob_prefix("a/b*/c-*.md"), "a/")


class AbsentObservationIsItsOwnOutcome(_GateCase):
    """Инв. #17: «не измерено» доставку НЕ держит и «чисто» не значит."""

    def test_a_missing_census_is_unmeasured_with_a_reason(self):
        tmp = Path(tempfile.mkdtemp(prefix="fwdgate1330a_"))
        scene = _Scene()
        try:
            shutil.copy2(PUSHER, tmp / PUSHER.name)      # прибора НЕ копируем
            verdicts = self._call(scene.deliver(archive=ARCHIVE_HALF),
                                  runner=str(tmp / PUSHER.name))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("НЕ ИЗМЕРЕНЫ", verdicts[0]["reason"])
        finally:
            scene.close()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_census_without_the_parse_names_is_unmeasured(self):
        tmp = Path(tempfile.mkdtemp(prefix="fwdgate1330b_"))
        scene = _Scene()
        try:
            shutil.copy2(PUSHER, tmp / PUSHER.name)
            (tmp / "scripts").mkdir()
            (tmp / "scripts" / CENSUS.name).write_text("# пусто\n",
                                                       encoding="utf-8")
            verdicts = self._call(scene.deliver(archive=ARCHIVE_HALF),
                                  runner=str(tmp / PUSHER.name))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("verdict", verdicts[0]["reason"])
        finally:
            scene.close()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_undecodable_delivered_bytes_are_unmeasured_not_clean(self):
        scene = _Scene()
        try:
            verdicts = self._call(scene.deliver(
                archive=ARCHIVE_HALF.encode("utf-8") + b"\xff\xfe\x00"))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("не декодируются", verdicts[0]["reason"])
        finally:
            scene.close()

    def test_a_tree_without_git_is_unmeasured_not_growth(self):
        tmp = Path(tempfile.mkdtemp(prefix="fwdgate1330c_"))
        try:
            path = tmp / ARCHIVE_REL
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(ARCHIVE_HALF, encoding="utf-8")
            verdicts = self._call([str(path)])
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_repo_without_the_origin_ref_is_unmeasured_not_growth(self):
        tmp = Path(tempfile.mkdtemp(prefix="fwdgate1330d_"))
        try:
            work = tmp / "work"
            subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(work)],
                           check=True, capture_output=True)
            path = work / ARCHIVE_REL
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(ARCHIVE_HALF, encoding="utf-8")
            subprocess.run(["git", "-C", str(work), "add", "-A"], check=True,
                           capture_output=True)
            verdicts = self._call([str(path)])
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("НЕ ИЗМЕРЕНО",
                          self.p.delivery_archive_forward_summary())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_universe_without_a_single_archive_is_unmeasured_not_clean(self):
        """«Архивов НОЛЬ» — НЕ «ссылок нет»: судить претензии НЕГДЕ.

        Ноль архивов в вершине сам по себе есть ЗАМЕР (`ls-tree` ответил), и
        дверь обязана отличать его от сбоя чтения. Но если архивов нет и в
        уезжающем наборе, то вселенная ПУСТА — и вот это уже «не измерено»:
        «чисто» тут значило бы, что претензии разобраны, а их негде было
        искать. Разницу называет САМ прибор.
        """
        scene = _Scene(archive_text=None, card_text=CARD_ORPHANED)
        try:
            verdicts = self._call(scene.deliver(card=CARD_ORPHANED))
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("архив", verdicts[0]["reason"])
            self.assertIn("НЕ ИЗМЕРЕНО",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()

    def test_the_summary_tells_apart_never_called_from_nothing_to_judge(self):
        self.p._ARCHIVE_FORWARD_VERDICTS.clear()
        self.p._ARCHIVE_FORWARD_GATE["called"] = False
        self.assertIn("не зван НИ РАЗУ",
                      self.p.delivery_archive_forward_summary())
        self.p._ARCHIVE_FORWARD_GATE["called"] = True
        self.assertIn("в наборе нет",
                      self.p.delivery_archive_forward_summary())

    def test_claims_without_a_named_address_ride_in_the_summary(self):
        """Иначе «НЕ УХУДШЕНА» молча значило бы «всё разобрано»."""
        scene = _Scene()
        try:
            vague = (ARCHIVE_BEFORE
                     + "\nЖивой заказ — **G1288**, искать по заголовку.\n")
            self._call(scene.deliver(archive=vague))
            self.assertIn("без названного адреса",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()


class TheOverrideIsNamedAndDoesNotBlock(_GateCase):

    def test_the_override_names_itself(self):
        scene = _Scene()
        try:
            verdicts = self._call(scene.deliver(archive=ARCHIVE_HALF),
                                  allow=True)
            self.assertIn("grown", {v["state"] for v in verdicts})
        finally:
            scene.close()


class OneImplementationTwoDoors(unittest.TestCase):

    def test_the_batch_cli_imports_the_same_object(self):
        """Вопрос «та же ли реализация» отвечает ТОЛЬКО `is` (урок #1385).

        Сверка ИМЁН (`__qualname__`) мутанта со своей `def` того же имени
        ПЕРЕЖИЛА БЫ, а сверка с НАШЕЙ копией канона краснела бы на ВЕРНОМ
        коде: два независимых ввоза одного файла дают РАЗНЫЕ объекты.
        """
        b = _load(BATCH, "_batch_1330")
        self.assertIs(b.enforce_delivery_archive_forward_reference,
                      b._root_push.enforce_delivery_archive_forward_reference)
        self.assertIs(b.DeliveryGrowsArchiveForwardRefs,
                      b._root_push.DeliveryGrowsArchiveForwardRefs)
        self.assertEqual(b.ARCHIVE_FORWARD_EXIT,
                         b._root_push.ARCHIVE_FORWARD_EXIT)
        src = BATCH.read_text(encoding="utf-8")
        own = [n.name for n in ast.walk(ast.parse(src))
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == "enforce_delivery_archive_forward_reference"]
        self.assertEqual(own, [], "у batch-CLI своей реализации быть не может")
        self.assertIn("_root_push.enforce_delivery_archive_forward_reference",
                      src, "batch-CLI обязан ВВЕЗТИ дверь канона")

    def test_the_exit_code_is_its_own(self):
        p = pusher()
        self.assertEqual(p.ARCHIVE_FORWARD_EXIT, 27)
        others = {name: getattr(p, name) for name in dir(p)
                  if name.endswith("_EXIT")
                  and name != "ARCHIVE_FORWARD_EXIT"
                  and isinstance(getattr(p, name), int)}
        self.assertNotIn(27, others.values(),
                         f"код 27 занят ещё кем-то: {others}")

    def test_both_doors_wire_the_gate_and_its_exit(self):
        for path in (PUSHER, BATCH):
            src = path.read_text(encoding="utf-8")
            self.assertIn("enforce_delivery_archive_forward_reference(", src,
                          f"{path.name}: дверь не позвана")
            self.assertIn("ARCHIVE_FORWARD_EXIT", src,
                          f"{path.name}: код выхода не проведён")
            self.assertIn("SPA_PUSH_ALLOW_ARCHIVE_FORWARD_REF", src,
                          f"{path.name}: обход не объявлен")


class TheGateItselfKeepsTheHouseRules(unittest.TestCase):
    """Правила, которые дверь обязана соблюдать САМА. Меряется AST."""

    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse(PUSHER.read_text(encoding="utf-8"))
        cls.fn = next(
            n for n in ast.walk(cls.tree)
            if isinstance(n, ast.FunctionDef)
            and n.name == "enforce_delivery_archive_forward_reference")

    def _calls(self, fn):
        out = []
        for node in ast.walk(fn):
            if isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Name):
                    out.append(f.id)
                elif isinstance(f, ast.Attribute):
                    out.append(f.attr)
        return out

    def test_the_gate_never_goes_to_git_itself(self):
        """Вершина спрашивается у СЕРВЕРА чужой дверью; `fetch` ЗАПРЕЩЁН.

        Вопрос «ходит ли дверь к git САМА» разрешим AST-ом, а вопрос
        «встречается ли слово `origin/`» — нет: оно стои́т в прозе отказа,
        где ОБЪЯСНЯЕТ меру (урок ADR-1239 п. 5).
        """
        calls = self._calls(self.fn)
        self.assertNotIn("run", calls, "дверь зовёт subprocess САМА")
        self.assertNotIn("check_output", calls)
        self.assertIn("origin_tip_sha", calls,
                      "вершина обязана спрашиваться у СЕРВЕРА")

    def test_the_bytes_come_only_through_the_single_door(self):
        """Своего чтения уезжающих байтов у двери нет НИ ОДНОГО (ADR-774)."""
        calls = self._calls(self.fn)
        self.assertIn("read_delivery_bytes", calls)
        for forbidden in ("read_bytes", "read_text", "open"):
            self.assertNotIn(forbidden, calls,
                             f"дверь читает байты мимо канона: {forbidden}")

    def test_the_parse_comes_only_from_the_prober(self):
        """Своей копии разбора у двери нет: правило ошибалось ТРИЖДЫ."""
        src = PUSHER.read_text(encoding="utf-8")
        start = src.index("ARCHIVE_FORWARD_EXIT = 27")
        end = src.index("def guard_card_section_loss")
        block = src[start:end]
        for own in ("CLAIM_RE", "CARD_ADDRESS_RE", "SELF_ADDRESS_RE",
                    "LIVE_ORDER_RE", "ANY_ORDER_RE"):
            self.assertNotIn(f"{own} = ", block,
                             f"у двери своя копия разбора: {own}")
        self.assertIn("ARCHIVE_FORWARD_CENSUS_REL", block)


if __name__ == "__main__":
    unittest.main()
