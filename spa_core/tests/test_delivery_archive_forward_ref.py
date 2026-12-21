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
        #: ⚠️ Страница сцены ПЕРЕИМЕНОВАНА 21.12 (ADR-1332), и это НЕ
        #: ослабление: прежняя `docs/journal/2026-W99-scene.md` лежала ВНЕ
        #: охвата, пока охватом была одна константа `ARCHIVE_GLOB`, а с
        #: расширением умолчания до измеренной поверхности недельный журнал
        #: стал ПРЕДМЕТОМ — то есть тест честно покраснел на ВЕРНОМ новом
        #: поведении. Вопрос теста («набор без страницы охвата судится как
        #: ничто») не тронут ни байтом; сменился лишь путь, которым он
        #: задаётся. Запись об изменении — `docs/journal/2026-W51.md`, цикл
        #: #1515 (инв. #16).
        scene = _Scene()
        try:
            paths = scene.deliver(**{"docs/research/RS-scene-1332.md":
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


#: Страница НЕДЕЛЬНОГО ЖУРНАЛА — член ИЗМЕРЕННОЙ поверхности (ADR-1332),
#: которого прежний охват гейта (`ARCHIVE_GLOB`) не видел ПО ПОСТРОЕНИЮ.
WEEK_REL = "docs/journal/2026-W51.md"
WEEK_CLEAN = (
    "# Журнал недели (сцена ADR-1332)\n\n"
    "## Цикл #1511\n"
    "Ротация доставлена целиком. Живой заказ — **G1280** в карточке.\n"
)
#: Та же страница с ссылкой ВПЕРЁД в пустоту: номера нет НИГДЕ.
WEEK_DANGLING = (
    WEEK_CLEAN
    + "\n## Цикл #1512\n"
      "Тело снято в архив. Живой заказ — **G1999** в карточке.\n"
)


class TheSubjectScopeIsAnInput(_GateCase):
    """ADR-1332: охват ПРЕДМЕТА у двери — ВХОД, а не КОНСТАНТА.

    До 21.12 гейт читал `mod.ARCHIVE_GLOB`, то есть ОДИН образец. Замер #1514
    (заказ G1283 п. 4) назвал население ЗА этим охватом: 65 претензий
    объявленной формы, которых в момент доставки не судил НИКТО. Цена
    расширения ИЗМЕРЕНА #1515 тем же гейтом на том же наборе: претензий
    41 → 96, страниц вершины 30 → 61, СТОЯЧИХ находок 0, о ПРОШЛОМ 3 → 4
    (названный долг, доставку не держит).
    """

    def test_the_default_scope_is_derived_from_the_measured_surface(self):
        """Второй НАБРАННОЙ копии охвата нет: умолчание ПРОИЗВОДНО.

        Первый член поверхности обязан быть САМИМ `ARCHIVE_GLOB` — иначе та
        же строка жила бы в двух местах и расходилась бы молча (урок ADR-1329
        о своей копии правила), а проверка равенства здесь ловит ровно это.
        """
        c = census()
        self.assertEqual(c.SURFACE_GLOBS[0], c.ARCHIVE_GLOB)
        #: РАВЕНСТВО СТРОК вторую копию не ловит: набранный рядом литерал
        #: равен имени до байта и сверку ПЕРЕЖИВАЕТ. Копия измеряется AST-ом
        #: — сколько раз литерал охвата вообще НАБРАН в приборе (урок
        #: «имя функции есть ПРЕФИКС её переименования»: мерить присутствие,
        #: а не совпадение).
        literals = [n for n in ast.walk(ast.parse(
            CENSUS.read_text(encoding="utf-8")))
            if isinstance(n, ast.Constant) and n.value == c.ARCHIVE_GLOB]
        self.assertEqual(len(literals), 1,
                         "литерал охвата НАБРАН дважды — это второе правило")
        #: Умолчание гейта — ПОДМНОЖЕСТВО измеренной поверхности, и разница с
        #: ней ОБЪЯВЛЕНА поимённо, а не получается случайно.
        self.assertTrue(set(c.GATE_DEFAULT_GLOBS) <= set(c.SURFACE_GLOBS))
        self.assertEqual(
            sorted(set(c.SURFACE_GLOBS) - set(c.GATE_DEFAULT_GLOBS)),
            sorted(c.PRICED_OUT_OF_GATE_DEFAULT))
        #: Выведенный по цене член НЕ ПОТЕРЯН: прибор его по-прежнему мерит.
        for g in c.PRICED_OUT_OF_GATE_DEFAULT:
            self.assertIn(g, c.SURFACE_GLOBS)
        #: И умолчание гейта ШИРЕ прежней константы — иначе ADR-1332 не сделал
        #: бы ничего, и все сцены ниже были бы зелены на ПРЕЖНЕМ коде.
        self.assertGreater(len(c.GATE_DEFAULT_GLOBS), 1)
        self.assertIn(c.ARCHIVE_GLOB, c.GATE_DEFAULT_GLOBS)

    def test_a_dangling_claim_in_a_week_journal_is_growth(self):
        """НЕСУЩАЯ сцена: предмет расширился, и дверь это ВИДИТ.

        Страница недельного журнала лежала на origin ЧИСТОЙ, доставка приносит
        в неё ссылку вперёд в пустоту. Прежний охват об этой странице не знал
        вовсе — обратную половину утверждает сцена НИЖЕ.
        """
        scene = _Scene(extra={WEEK_REL: WEEK_CLEAN})
        try:
            with self.assertRaises(
                    self.p.DeliveryGrowsArchiveForwardRefs) as cm:
                self._call(scene.deliver(**{WEEK_REL: WEEK_DANGLING}))
            head = str(cm.exception).split("\n")[0]
            self.assertIn("### Заказ G1999", head, f"голова отказа: {head}")
            self.assertIn(WEEK_REL, head, f"голова отказа: {head}")
        finally:
            scene.close()

    def test_the_old_constant_scope_is_blind_to_the_same_page(self):
        """ОБРАТНАЯ половина: вход сужает охват, и слепота ВОСПРОИЗВОДИТСЯ.

        Без неё «дверь отказала» не утверждало бы НИЧЕГО об охвате: отказ мог
        бы приходить и на прежней константе. Эта сцена и есть замер того, что
        ADR-1332 изменил — она зелена ТОЛЬКО если охват действительно ВХОД.
        """
        scene = _Scene(extra={WEEK_REL: WEEK_CLEAN})
        try:
            verdicts = self._call(scene.deliver(**{WEEK_REL: WEEK_DANGLING}),
                                  scope=ARCHIVE_GLOB)
            self.assertEqual(verdicts, [])
            self.assertIn("судить нечего",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()

    def test_the_gate_default_is_exactly_the_probers_gate_default(self):
        """Умолчание ГЕЙТА и `GATE_DEFAULT_GLOBS` — ОДНО И ТО ЖЕ множество.

        Сцена роста ниже краснеет и на «умолчание расширено ДАЛЬШЕ, чем
        посчитана цена», и на «умолчание сужено», но НЕ РАЗЛИЧАЕТ их: она
        спрашивает исход, а не состав. Здесь спрашивается СОСТАВ — иначе
        мутация «брать всю поверхность вместо умолчания» убивалась бы чужим
        тестом (замер #1515: M02 «УБИТА НЕ ТЕМ»), то есть о ней никто бы не
        утверждал.
        """
        import contextlib
        import io
        c = census()
        scene = _Scene()
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self._call(scene.deliver(archive=ARCHIVE_BEFORE))
            line = next(ln for ln in buf.getvalue().splitlines()
                        if "охват предмета" in ln)
            printed = line.split(":", 1)[1].strip()
            self.assertEqual(printed, ",".join(c.GATE_DEFAULT_GLOBS), line)
        finally:
            scene.close()

    def test_a_standing_finding_under_another_glob_head_is_not_read_as_growth(
            self):
        """Сторона «ДО» собирается по ГОЛОВАМ ВСЕХ образцов, а не первого.

        Голова `docs/journal/` накрывает ДВА образца умолчания сразу, поэтому
        сцена с недельным журналом не различает «перечислены все головы» от
        «только первая» (замер #1515: M08/M09 так и ВЫЖИЛИ). Различает её
        страница под ЧУЖОЙ головой: давняя находка в `.claude/rules/` обязана
        приехать в сторону «до» и остаться ДОЛГОМ. Потеряй гейт эту голову —
        страницы не стало бы ни в «до», ни в «после», и давняя находка либо
        исчезла бы вовсе, либо приехала бы РОСТОМ, то есть отказом на ВЕРНОМ
        состоянии (урок ADR-1073).
        """
        rules_rel = ".claude/rules/scene-1332.md"
        rules_text = ("# Правило (сцена ADR-1332)\n\n"
                      "Живой заказ — **G1777** в карточке.\n")
        scene = _Scene(extra={rules_rel: rules_text})
        try:
            verdicts = self._call(scene.deliver(
                archive=ARCHIVE_BEFORE + "\nДописана строка.\n"))
            kinds = {(v["state"], v.get("page")) for v in verdicts}
            self.assertIn(("debt", rules_rel), kinds, verdicts)
            self.assertNotIn("grown", {v["state"] for v in verdicts}, verdicts)
        finally:
            scene.close()

    def test_the_scope_choice_is_printed_both_ways(self):
        """ВЫБОР ПЕЧАТАЕТСЯ: «умолчание» и «вход» РАЗЛИЧИМЫ в выводе.

        Молча подставить охват хуже ошибки — читатель не узнает, о чьих
        страницах ему ответили (урок поправки #1031 о выборе клона).
        """
        import contextlib
        import io
        scene = _Scene(extra={WEEK_REL: WEEK_CLEAN})
        try:
            printed = {}
            for label, kw in (("умолчание", {}),
                              ("вход", {"scope": ARCHIVE_GLOB})):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    self._call(scene.deliver(archive=ARCHIVE_BEFORE), **kw)
                printed[label] = buf.getvalue()
                self.assertIn(f"охват предмета ({label})", printed[label],
                              printed[label])
            self.assertNotEqual(printed["умолчание"], printed["вход"])
        finally:
            scene.close()

    def test_a_scope_naming_no_pattern_is_unmeasured_not_the_default(self):
        """Вход без образца — НЕ ИЗМЕРЕНО с причиной, а не возврат к умолчанию.

        Доказывается ИСХОДОМ, а не словом: на той же сцене умолчание ОТКАЗЫВАЕТ
        (сцена выше), поэтому молчаливый возврат к нему дал бы здесь отказ.
        Вердикт `unmeasured` доставку не держит — тот же названный выбор, что
        у десятой…двадцать первой двери.
        """
        scene = _Scene(extra={WEEK_REL: WEEK_CLEAN})
        try:
            verdicts = self._call(scene.deliver(**{WEEK_REL: WEEK_DANGLING}),
                                  scope=" , ,")
            self.assertEqual([v["state"] for v in verdicts], ["unmeasured"])
            self.assertIn("не назвала НИ ОДНОГО образца",
                          verdicts[0]["reason"])
            self.assertIn("НЕ ИЗМЕРЕНО",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()

    def test_the_universe_is_the_union_over_every_pattern(self):
        """Предмет — ОБЪЕДИНЕНИЕ образцов, и дедуплицированное.

        Мутация «брать только первый образец» краснеет ПЕРВОЙ половиной,
        мутация «читать страницу на каждый подошедший образец» — ВТОРОЙ:
        претензии удвоились бы, и `claims` вышло бы 2 вместо 1.
        """
        p = self.p
        globs = ("docs/journal/CARD-archive-*.md", "docs/journal/2026-W*.md")
        self.assertTrue(p._forward_scope_match_any(ARCHIVE_REL, globs))
        self.assertTrue(p._forward_scope_match_any(WEEK_REL, globs))
        self.assertFalse(p._forward_scope_match_any("docs/STATE.md", globs))
        scene = _Scene(extra={WEEK_REL: WEEK_CLEAN})
        try:
            #: Страница подходит ОБОИМ образцам набора — читаться обязана ОДИН
            #: раз. `claims` у чистой недели ровно одна.
            verdicts = self._call(
                scene.deliver(**{WEEK_REL: WEEK_CLEAN}),
                scope="docs/journal/2026-W*.md,docs/journal/2026-W5*.md")
            self.assertEqual([v["state"] for v in verdicts], ["clean"])
            self.assertEqual(verdicts[0]["claims"], 1, verdicts)
        finally:
            scene.close()

    @staticmethod
    def _claims(c, root, scope) -> int:
        """Число претензий ОБЪЯВЛЕННОЙ формы, снятое зовом CLI прибора."""
        import contextlib
        import io
        import json as _json
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c.main(["--repo-root", str(root), "--json",
                    "--archive-glob", scope])
        return _json.loads(buf.getvalue())["claims"]

    def test_the_prober_reads_an_overlapping_page_once(self):
        """У ПРИБОРА своя дедупликация, и у неё своя сцена.

        Сцена гейта выше дедуплицирует страницы МНОЖЕСТВОМ по построению,
        поэтому мутация «читать страницу на каждый подошедший образец» в
        ПРИБОРЕ ею не убивается: претензии удвоились бы в ЗАМЕРЕ, а не в
        вердикте доставки. Меряется исходом — числом претензий.
        """
        c = census()
        root = Path(tempfile.mkdtemp(prefix="probe1332_"))
        try:
            page = root / "docs" / "journal" / "2026-W51.md"
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(WEEK_CLEAN, encoding="utf-8")
            card = root / NOTEBOOK_REL
            card.parent.mkdir(parents=True, exist_ok=True)
            card.write_text(CARD_LIVE_1280, encoding="utf-8")
            one = self._claims(c, root, "docs/journal/2026-W*.md")
            two = self._claims(
                c, root, "docs/journal/2026-W*.md,docs/journal/2026-W5*.md")
            #: Утверждается ЧИСЛО, а не код возврата: коды совпали бы и при
            #: удвоенных претензиях, то есть были бы тавтологией.
            self.assertEqual(one, 1, "сцена не обеспечила предпосылку")
            self.assertEqual(two, one)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_prober_covers_every_pattern_not_just_the_first(self):
        """У прибора предмет — ОБЪЕДИНЕНИЕ, и образцы бьют по РАЗНЫМ страницам.

        Сцена перекрытия выше оба образца наводит на ОДНУ страницу, поэтому
        мутация «брать только первый образец» её ПЕРЕЖИВАЛА (замер #1515:
        M17). Здесь страницы РАЗНЫЕ, и предмет обязан собрать обе.
        """
        c = census()
        root = Path(tempfile.mkdtemp(prefix="probe1332b_"))
        try:
            for rel, text in ((("docs/journal/2026-W51.md"), WEEK_CLEAN),
                              (".claude/rules/scene-1332.md",
                               "# Правило\n\nЖивой заказ — **G1280** в "
                               "карточке.\n")):
                page = root / rel
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_text(text, encoding="utf-8")
            card = root / NOTEBOOK_REL
            card.parent.mkdir(parents=True, exist_ok=True)
            card.write_text(CARD_LIVE_1280, encoding="utf-8")
            first = self._claims(c, root, "docs/journal/2026-W*.md")
            both = self._claims(
                c, root, "docs/journal/2026-W*.md,.claude/rules/*.md")
            self.assertEqual(first, 1, "сцена не обеспечила предпосылку")
            self.assertEqual(both, 2, "предмет собрал не все образцы")
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_prober_cli_refuses_a_scope_naming_no_pattern(self):
        """У CLI прибора третий исход — КОД 2, а не тихое умолчание.

        `parse_scope` проверяется отдельно, но проводка CLI — своё
        утверждение: мутация «неразобранный охват молча становится
        умолчанием» пережила проверку самой двери (замер #1515: M18).
        """
        c = census()
        root = Path(tempfile.mkdtemp(prefix="probe1332c_"))
        try:
            card = root / NOTEBOOK_REL
            card.parent.mkdir(parents=True, exist_ok=True)
            card.write_text(CARD_LIVE_1280, encoding="utf-8")
            import contextlib
            import io
            for empty in ("", " , ,"):
                buf, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(buf), \
                        contextlib.redirect_stderr(err):
                    code = c.main(["--repo-root", str(root), "--json",
                                   "--archive-glob", empty])
                self.assertEqual(code, 2, f"охват {empty!r}: код {code}")
                self.assertIn("НЕ ИЗМЕРЕНО", err.getvalue())
                self.assertEqual(buf.getvalue(), "",
                                 "вердикт напечатан там, где не измерено")
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_prober_parses_the_scope_through_the_same_single_door(self):
        """Один образец без запятой — кортеж из одного: расширение СТРОГОЕ."""
        c = census()
        self.assertEqual(c.parse_scope(ARCHIVE_GLOB), ((ARCHIVE_GLOB,), None))
        self.assertEqual(c.parse_scope("a/*.md, b/*.md")[0],
                         ("a/*.md", "b/*.md"))
        for empty in ("", "  ", ",", " , ,", None):
            globs, why = c.parse_scope(empty)
            self.assertIsNone(globs, empty)
            self.assertTrue(why)

    def test_the_gate_does_not_parse_the_scope_itself(self):
        """Разбор охвата у двери — ЕДИНСТВЕННЫЙ, прибора. Меряется AST.

        Вопрос «есть ли у двери своя копия разбора» разрешим AST-ом; вопрос
        «встречается ли запятая» — нет: запятые стоя́т в прозе отказа.
        """
        fn = next(
            n for n in ast.walk(ast.parse(PUSHER.read_text(encoding="utf-8")))
            if isinstance(n, ast.FunctionDef)
            and n.name == "enforce_delivery_archive_forward_reference")
        splits = [n for n in ast.walk(fn)
                  if isinstance(n, ast.Call)
                  and isinstance(n.func, ast.Attribute)
                  and n.func.attr == "split"]
        self.assertEqual(splits, [], "у двери своя копия разбора охвата")
        attrs = {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
        self.assertIn("parse_scope", attrs)
        self.assertIn("GATE_DEFAULT_GLOBS", attrs)


if __name__ == "__main__":
    unittest.main()


# ══════════════════════════════════════════════════════════════════════════════
# ADR-1333 — ВЕРШИНА ЧИТАЕТСЯ ОДНИМ ЗОВОМ, а не страницей за зов
# ══════════════════════════════════════════════════════════════════════════════
# ЗАЧЕМ. ADR-1332 сделал охват предмета ВХОДОМ и тут же вывел из умолчания
# `docs/decisions/*.md` — ПО ЦЕНЕ: вершина читалась ПО СТРАНИЦЕ ЗА ЗОВ, по ДВА
# подпроцесса на путь (`cat-file -e` про существование, `cat-file blob` про
# содержимое), и на 1250 страницах это стоило десятки секунд КАЖДОГО пуша. То
# есть ОХВАТ МЕРЫ покупался ценой ЧТЕНИЯ, а не наоборот.
#
# ЦЕНА ИЗМЕРЕНА секундомером ОДНОЙ двери на чистом `origin/main` (`6205e2c85`),
# тем же гейтом и тем же набором доставки:
#
#     охват                      ДО         ПОСЛЕ
#     умолчание (61 страница)    4,00 с     1,98 с
#     поверхность (1250)        40,32 с     3,09 с
#
# ВЕРДИКТ при этом тот же до строки (давних находок 4, претензий без названного
# адреса 46) — починка сменила ЦЕНУ, а не ОТВЕТ, и ровно это утверждают сцены
# ниже. Член `docs/decisions/*.md` ВОЗВРАЩЁН в умолчание гейта.

#: Страница РЕШЕНИЯ — член, ВЫВЕДЕННЫЙ из умолчания #1515 и ВОЗВРАЩЁННЫЙ #1516.
DECISION_REL = "docs/decisions/ADR-0001-scene-1333.md"
DECISION_CLEAN = (
    "# ADR-0001 — сцена ADR-1333\n\n"
    "Ротация доставлена целиком. Живой заказ — **G1280** в карточке.\n"
)
DECISION_DANGLING = (
    "# ADR-0001 — сцена ADR-1333\n\n"
    "Тело снято в архив. Живой заказ — **G1998** в карточке.\n"
)


class TheTipIsReadInOneCall(_GateCase):
    """Зовов git на ЧТЕНИЕ вершины — РОВНО ОДИН, сколько бы ни было страниц.

    Мерка — РУНТАЙМНАЯ, а не «в коде нет цикла»: счётчик на единственной двери
    :func:`_cat_file_batch`. Утверждение «ровно один» на сцене из одной
    страницы не значит ничего (один зов там и у поштучного чтения), поэтому у
    сцены есть ВТОРАЯ половина — та же проверка при БОЛЬШЕМ числе страниц.
    Растёт число зовов вместе со страницами ⇒ чтение снова поштучное.
    """

    def _count(self, scene, paths, **kw):
        calls = {"n": 0, "asked": []}
        real = self.p._cat_file_batch

        def counting(revpaths, cwd, *a, **kwargs):
            calls["n"] += 1
            calls["asked"].extend(revpaths)
            return real(revpaths, cwd, *a, **kwargs)

        self.p._cat_file_batch = counting
        try:
            self._call(paths, **kw)
        finally:
            self.p._cat_file_batch = real
        return calls

    def test_one_page_one_call(self):
        scene = _Scene()
        try:
            got = self._count(scene, scene.deliver(archive=ARCHIVE_BEFORE))
            self.assertEqual(got["n"], 1, f"зовов git: {got['n']}")
        finally:
            scene.close()

    def test_many_pages_still_one_call(self):
        """ОБРАТНАЯ половина: страниц больше — зов по-прежнему ОДИН.

        Без неё «ровно один» было бы свойством СЦЕНЫ, а не кода: на одной
        странице поштучное чтение даёт тот же единственный зов, и мутация
        «вернуть зов на страницу» пережила бы проверку выше.
        """
        extra = {f"docs/journal/CARD-archive-scene-1333-{i}.md":
                 f"# архив {i}\n\nЖивой заказ — **G1280** в карточке.\n"
                 for i in range(12)}
        scene = _Scene(extra=extra)
        try:
            got = self._count(scene, scene.deliver(archive=ARCHIVE_BEFORE))
            self.assertEqual(got["n"], 1,
                             f"зовов git {got['n']} при 13+ страницах — "
                             f"чтение снова поштучное")
            #: И зов обязан СПРОСИТЬ про все страницы, а не про первую: один
            #: зов о ОДНОЙ странице был бы той же поштучностью с другой
            #: стороны — просто молчащей о остальных.
            for rel in extra:
                self.assertTrue(any(rp.endswith(f":{rel}")
                                    for rp in got["asked"]),
                                f"про {rel} вершину не спросили вовсе")
            self.assertTrue(any(rp.endswith(f":{NOTEBOOK_REL}")
                                for rp in got["asked"]),
                            "тетрадь спрошена ОТДЕЛЬНЫМ зовом, а не этим")
        finally:
            scene.close()


class TheBatchDoorKeepsTheThreeOutcomes(unittest.TestCase):
    """Исходы те же, что были до ADR-1333, и их ТРИ (инв. #17).

    Сцена — НАСТОЯЩЕЕ git-дерево, а не подмена `subprocess`: вопрос «что
    отвечает git» нельзя задать своей фантазии о его ответе.
    """

    @classmethod
    def setUpClass(cls):
        cls.p = pusher()
        cls.dir = Path(tempfile.mkdtemp(prefix="batch1333_"))
        subprocess.run(["git", "init", "-b", SCENE_BRANCH, str(cls.dir)],
                       check=True, capture_output=True)
        (cls.dir / "docs").mkdir()
        (cls.dir / "docs" / "page.md").write_text("страница\n",
                                                  encoding="utf-8")
        #: Блоб, чьё СОДЕРЖИМОЕ выглядит заголовком ответа `cat-file --batch`.
        #: Мерка «найти следующий перевод строки» на нём ответила бы о ТЕКСТЕ,
        #: а не о границе объекта.
        (cls.dir / "docs" / "liar.md").write_bytes(
            b"%s blob 999999\n\xd0\xbd\xd0\xb5 \xd0\xb7\xd0\xb0\xd0\xb3\n"
            % (b"a" * 40))
        for cmd in (("config", "user.email", "s@spa"),
                    ("config", "user.name", "s"), ("add", "-A"),
                    ("commit", "-m", "сцена")):
            subprocess.run(["git", "-C", str(cls.dir), *cmd], check=True,
                           capture_output=True)
        cls.sha = subprocess.run(
            ["git", "-C", str(cls.dir), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True).stdout.strip()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_a_present_blob_is_read_byte_exact(self):
        """Байты пакета обязаны СОВПАСТЬ с байтами поштучного чтения.

        Это и есть положительный контроль самой замены: «быстрее» без «то же
        самое» было бы отчётом о СВОЁМ вопросе.
        """
        got = self.p.cards_on_origin(["docs/page.md"], self.dir, self.sha)
        raw, whence, why = got["docs/page.md"]
        single = subprocess.run(
            ["git", "-C", str(self.dir), "cat-file", "blob",
             f"{self.sha}:docs/page.md"], capture_output=True, check=True)
        self.assertIsNone(why)
        self.assertEqual(raw, single.stdout)
        self.assertIn("лежит в", whence)

    def test_the_body_is_cut_by_declared_size_not_by_a_separator(self):
        """Блоб, прикинувшийся заголовком ответа, читается ТОЧНО.

        Положительный контроль разбора по размеру: порежь поток по первому
        переводу строки — и эта страница «кончится» на своей первой строке, а
        остаток уедет соседу.
        """
        rels = ["docs/liar.md", "docs/page.md"]
        got = self.p.cards_on_origin(rels, self.dir, self.sha)
        for rel in rels:
            single = subprocess.run(
                ["git", "-C", str(self.dir), "cat-file", "blob",
                 f"{self.sha}:{rel}"], capture_output=True, check=True)
            self.assertIsNone(got[rel][2], rel)
            self.assertEqual(got[rel][0], single.stdout, rel)

    def test_an_absent_path_is_a_measurement_not_a_failure(self):
        got = self.p.cards_on_origin(["docs/нет.md"], self.dir, self.sha)
        raw, whence, why = got["docs/нет.md"]
        self.assertEqual(raw, b"", "«пути НЕТ» обязан быть ЗАМЕРОМ, не сбоем")
        self.assertIsNone(why)
        self.assertIn("карточка НОВАЯ", whence)

    def test_a_non_blob_object_is_unmeasured_with_a_named_reason(self):
        """Каталог по пути страницы — причина, а не ответ.

        Предшественник звал `cat-file blob` и на дереве ПАДАЛ; сохраняем ровно
        это, иначе двоичное тело каталога прошло бы в разбор как текст.
        """
        got = self.p.cards_on_origin(["docs"], self.dir, self.sha)
        raw, whence, why = got["docs"]
        self.assertIsNone(raw)
        self.assertIsNone(whence)
        self.assertIn("блобом не является", why or "")

    def test_a_broken_call_is_unmeasured_for_every_path(self):
        """git не ответил ⇒ вердикта о НАБОРЕ нет вовсе (fail-CLOSED).

        Частично разобранный поток дал бы «пути НЕТ» там, где поток просто
        оборвался, — то есть превратил бы «не измерено» в ЗАМЕР.
        """
        nowhere = self.dir / "нет-такого-каталога"
        got = self.p.cards_on_origin(["docs/page.md", "docs/liar.md"],
                                     nowhere, self.sha)
        self.assertEqual(len(got), 2)
        for rel, (raw, whence, why) in got.items():
            self.assertIsNone(raw, rel)
            self.assertTrue(why, f"{rel}: причина не названа")
            self.assertIn("НЕ ПРОЧИТАНА", why, rel)

    def test_a_path_with_a_newline_is_its_own_outcome(self):
        """Такой путь спросить НЕЧЕМ: вход `--batch` разделён переводами строк.

        Молчаливый пропуск превратил бы «не спросили» в «пути нет».
        """
        got = self.p.cards_on_origin(["docs/page.md", "docs/зло\nпуть.md"],
                                     self.dir, self.sha)
        self.assertIsNone(got["docs/page.md"][0],
                          "вердикта о НАБОРЕ быть не может")
        self.assertIn("перевод строки", got["docs/page.md"][2] or "")

    def test_a_body_shorter_than_its_declared_size_is_refused(self):
        """Поток, усечённый на ПОСЛЕДНЕМ теле, счётом ответов НЕ ловится.

        Дыру нашла мутация M05 цикла #1516, а не рассуждение: снятая проверка
        `len(body) != size` ПЕРЕЖИЛА первый прогон, потому что ни одна сцена
        не давала короткого тела при СОВПАВШЕМ счёте. Оборвись поток раньше —
        следующий заголовок не разберётся или ответов станет меньше запросов;
        оборвись он на последнем — ответ ОДИН на ОДИН запрос, и укороченные
        байты уехали бы в разбор как ПОЛНАЯ страница, молча.
        """
        real = subprocess.run

        class _Cut:
            returncode = 0
            stderr = b""
            #: объявлено 40 Б, прислано 5 — ровно форма обрыва на последнем теле
            stdout = b"%s blob 40\nshort" % (b"a" * 40)

        def cut(args, *a, **kw):
            if "cat-file" in args and "--batch" in args:
                return _Cut()
            return real(args, *a, **kw)

        self.p.subprocess.run = cut
        try:
            got = self.p.cards_on_origin(["docs/page.md"], self.dir, self.sha)
        finally:
            self.p.subprocess.run = real
        raw, _whence, why = got["docs/page.md"]
        self.assertIsNone(raw, "усечённое тело выдано за полную страницу")
        self.assertIn("прочитано", why or "")
        self.assertIn("НЕ ПРОЧИТАНА", why or "")

    def test_fewer_answers_than_requests_is_refused(self):
        """Соответствие «ответ ↔ путь» держится ПОРЯДКОМ — и страхуется счётом.

        Сдвиг на один приписал бы байты одной страницы другой, и выглядело бы
        это как обычное чтение. Сцена подменяет ЕДИНСТВЕННУЮ дверь к git —
        своей фантазии об ответе здесь ровно столько, сколько нужно, чтобы
        поток оказался КОРОЧЕ запроса.
        """
        real = subprocess.run

        class _Short:
            returncode = 0
            stderr = b""
            stdout = (b"%s blob 9\n%s\n" % (b"a" * 40, b"strokaaa"))

        def short(args, *a, **kw):
            if "cat-file" in args and "--batch" in args:
                return _Short()
            return real(args, *a, **kw)

        self.p.subprocess.run = short
        try:
            got = self.p.cards_on_origin(["docs/page.md", "docs/liar.md"],
                                         self.dir, self.sha)
        finally:
            self.p.subprocess.run = real
        for rel, (raw, _whence, why) in got.items():
            self.assertIsNone(raw, rel)
            self.assertIn("держится ПОРЯДКОМ", why or "", rel)


class ThereIsOnlyOneReadImplementation(unittest.TestCase):
    """У `card_on_origin` своей реализации чтения НЕТ ни одной строки.

    Две копии одного чтения суть ДВА правила: правка одной делает меру
    внутренне противоречивой МОЛЧА (находка мутации #1511, ADR-1330 п. 4).
    """

    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse(PUSHER.read_text(encoding="utf-8"))

    def _fn(self, name):
        return next(n for n in ast.walk(self.tree)
                    if isinstance(n, ast.FunctionDef) and n.name == name)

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

    def test_card_on_origin_delegates_and_spawns_nothing(self):
        calls = self._calls(self._fn("card_on_origin"))
        self.assertIn("cards_on_origin", calls,
                      "одиночная дверь обязана ЗВАТЬ пакетную")
        for forbidden in ("run", "_git_bytes", "check_output", "Popen"):
            self.assertNotIn(forbidden, calls,
                             f"у одиночной двери своё чтение: {forbidden}")

    def test_the_plural_door_spawns_nothing_either(self):
        calls = self._calls(self._fn("cards_on_origin"))
        self.assertIn("_cat_file_batch", calls)
        for forbidden in ("run", "_git_bytes", "check_output", "Popen"):
            self.assertNotIn(forbidden, calls, forbidden)

    def test_exactly_one_site_spawns_cat_file_batch(self):
        """Второй зов `cat-file --batch`, набранный рядом, краснит сцену.

        Мерка — ПРИСУТСТВИЕ литерала в AST, а не совпадение строк: набранная
        рядом копия равна имени до байта и сверку равенством ПЕРЕЖИЛА БЫ.
        """
        sites = []
        for fn in ast.walk(self.tree):
            if not isinstance(fn, ast.FunctionDef):
                continue
            for node in ast.walk(fn):
                if not isinstance(node, ast.Call):
                    continue
                args = [a.value for a in getattr(node, "args", [])
                        if isinstance(a, ast.Constant)]
                lists = [e.value for a in getattr(node, "args", [])
                         if isinstance(a, (ast.List, ast.Tuple))
                         for e in a.elts if isinstance(e, ast.Constant)]
                if "--batch" in args + lists:
                    sites.append(fn.name)
        self.assertEqual(sites, ["_cat_file_batch"],
                         f"зовов `--batch` больше одного: {sites}")

    def test_both_doors_see_the_same_object(self):
        b = _load(BATCH, "_batch_1333")
        self.assertIs(b.cards_on_origin, b._root_push.cards_on_origin)
        self.assertIs(b.card_on_origin, b._root_push.card_on_origin)


class ThePricedOutMemberIsBackInTheGateDefault(_GateCase):
    """ADR-1333: цена кончилась ⇒ член ВОЗВРАЩЁН, и дверь его ВИДИТ."""

    def test_the_priced_out_list_is_empty_by_measurement(self):
        c = census()
        self.assertEqual(c.PRICED_OUT_OF_GATE_DEFAULT, (),
                         "вывод члена по цене обязан быть ПУСТ после ADR-1333")
        self.assertEqual(tuple(c.GATE_DEFAULT_GLOBS), tuple(c.SURFACE_GLOBS),
                         "умолчание гейта обязано накрыть ВСЮ поверхность")

    def test_the_default_stays_a_derivation_and_not_a_second_typed_list(self):
        """Механизм вывода НЕ СНЯТ: `GATE_DEFAULT_GLOBS` остаётся ПРОИЗВОДНЫМ.

        Равенство множеств сегодня — ЗАМЕР, а не тождество: набери умолчание
        вторым списком — и оно разойдётся с поверхностью молча, когда цена
        снова заставит кого-то вывести член.
        """
        node = next(n for n in ast.walk(ast.parse(
            CENSUS.read_text(encoding="utf-8")))
            if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "GATE_DEFAULT_GLOBS"
                    for t in n.targets))
        names = {x.id for x in ast.walk(node.value)
                 if isinstance(x, ast.Name)}
        self.assertIn("SURFACE_GLOBS", names,
                      "умолчание набрано вторым списком, а не выведено")
        self.assertIn("PRICED_OUT_OF_GATE_DEFAULT", names,
                      "вычитание снято — вывести член станет нечем")
        self.assertEqual([c for c in ast.walk(node.value)
                          if isinstance(c, ast.Constant)], [],
                         "в умолчании набран литерал охвата")

    def test_a_dangling_claim_in_a_decision_page_is_growth(self):
        """НЕСУЩАЯ сцена возврата: страница РЕШЕНИЯ судится умолчанием.

        До ADR-1333 этот член был выведен по цене, и дверь молчала бы здесь
        ВЕРНО. Обратную половину утверждает сцена НИЖЕ.
        """
        scene = _Scene(extra={DECISION_REL: DECISION_CLEAN})
        try:
            with self.assertRaises(
                    self.p.DeliveryGrowsArchiveForwardRefs) as cm:
                self._call(scene.deliver(**{DECISION_REL: DECISION_DANGLING}))
            head = str(cm.exception).split("\n")[0]
            self.assertIn("### Заказ G1998", head, f"голова отказа: {head}")
            self.assertIn(DECISION_REL, head, f"голова отказа: {head}")
        finally:
            scene.close()

    def test_the_same_page_is_invisible_under_the_previous_default(self):
        """ОБРАТНАЯ половина: прежнее умолчание этой страницы НЕ ВИДЕЛО.

        Без неё «дверь отказала» не утверждало бы ничего о ВОЗВРАТЕ члена:
        отказ мог бы приходить и на прежнем умолчании. Прежнее умолчание
        собирается ИЗ ПРИБОРА вычитанием того самого члена — своей копии
        списка сцена не набирает.
        """
        c = census()
        previous = ",".join(g for g in c.SURFACE_GLOBS
                            if g != "docs/decisions/*.md")
        scene = _Scene(extra={DECISION_REL: DECISION_CLEAN})
        try:
            verdicts = self._call(
                scene.deliver(**{DECISION_REL: DECISION_DANGLING}),
                scope=previous)
            self.assertEqual(verdicts, [])
            self.assertIn("судить нечего",
                          self.p.delivery_archive_forward_summary())
        finally:
            scene.close()
