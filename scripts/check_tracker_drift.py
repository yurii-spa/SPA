#!/usr/bin/env python3
"""Шаг 1-пред: сверка трекера рабочего дерева с `origin/main` — read-only, stdlib, без сети.

**Зачем.** `orchestrator_queue.py list` (шаг 1 протокола) читает трекер ТОГО дерева, чья копия
скрипта запущена (`spa_core/owner_queue/queue.py::TRACKER_DIR` выводится из `__file__`, cwd не
влияет). Циклы работают в изолированных worktree и пушат результат **прямо на origin** через
Contents API — хост-дерево при этом не обновляется НИКОГДА. Никто эти два набора карточек не
сверял, и очередь молча отвечала не на тот вопрос.

Измерено циклом #147 на живом входе: хост-дерево выдало **5 карточек `inbox` в статусе `new`**,
и все пять на `origin/main` уже `done`/`in-progress`, — а **7 настоящих открытых карточек не
показало вовсе**, потому что их файлов в хост-дереве нет. Очередь была неверна в обе стороны
одновременно и на 100%: показывала сделанное и прятала новое. Это ровно класс fail-OPEN, за
который проект платит с #29 (сторож честно отвечает на СВОЙ вопрос — «что лежит в этом
каталоге?» — а читается как ответ на нужный: «что ждёт работы?»).

**Что этот сторож НЕ делает.** Он ничего не переписывает и не «синхронизирует». Массовый
`git checkout origin/main -- <трекер>` запрещён по построению: он стёр бы карточки, которые
существуют ТОЛЬКО в рабочем дереве (их заводит мост ADR-066 и сами сессии). Поэтому сторож
только **измеряет и называет** расхождение, а разрешение — по классу расхождения:

* ``stale``            — файл дерева найден в ИСТОРИИ origin для этого же пути ⇒ дерево строго
                         ОТСТАЁТ (доказано, а не предположено), origin авторитетен;
* ``diverged``         — содержимого дерева в истории origin НЕТ ⇒ у дерева своя правка,
                         судить нельзя, только ручная сверка;
* ``hidden``           — карточка есть на origin, в дереве её НЕТ ⇒ задание невидимо;
* ``undelivered``      — карточка есть в дереве, на origin НЕТ ⇒ не доставлена;
* ``deleted_on_origin``— в дереве есть, на origin удалена (её содержимое в истории пути есть).

**Fail-CLOSED.** Нет git / нет ref / нечитаем каталог ⇒ вердикт «НЕ ИЗМЕРЕНО» и код 2.
Молчаливого «всё в порядке» здесь не будет.

**ОСЬ ИСТОРИИ спрашивается клону, СПОСОБНОМУ ответить** (ADR-918 · ADR-1227 · цикл #1437).
Классы `stale`/`diverged` и `deleted_on_origin`/`undelivered` делит ровно один вопрос —
«лежит ли blob дерева в истории ref для этого пути», — и на УСЕЧЁННОМ графе `rev-list` с
`log --raw` отвечают МЕНЬШЕ кодом возврата 0 и без предупреждения. Замер 14.12 на живом
входе: в прод-клоне 2307 версий блобов против 5524 в полном зеркале, и **61 из 270**
вердиктов `diverged` оказались ВЫДУМАНЫ усечением (настоящий класс — `stale`). Поэтому
клон выбирается по ОБЪЯВЛЕННОМУ порядку (:func:`pick_history_repo`), выбор ПЕЧАТАЕТСЯ, а
«способного клона нет» — ТРЕТИЙ исход (поле `history`, код возврата 2), а не тихое
доверие любому графу.

**`git fetch` НЕ вызывается** (как и в шаге 0a): сторож не ходит в сеть, он сверяется с той
копией `origin/main`, что уже есть локально, и ВСЕГДА печатает её sha — чтобы «сверено с origin»
нельзя было прочитать как «сверено с самой свежей версией origin». Закреплено тестом.

Коды возврата: **0** — расхождений нет · **1** — есть находки · **2** — не измерено.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    # Явно, а не через try/except: своя копия правила разбора карточки и есть чинимый дефект
    # (урок #145 — доска потеряла свою копию `resolve_tracker_type` и разошлась с CLI молча).
    # При вызове `python3 scripts/check_tracker_drift.py` корня репо на sys.path нет — капкан,
    # в котором #111 потерял перевод алертов в CI.
    sys.path.insert(0, str(_REPO_ROOT))

from spa_core.owner_queue.queue import TRACKER_DIR, load_card_text  # noqa: E402
# Мерка «когда с этой карточкой в последний раз что-то произошло» — ОДНА на обе копии, и
# берётся ОТТУДА, ГДЕ ЕЁ ПИШУТ (урок ADR-220: у общего решения параметр, а не второй
# экземпляр мерки). Своя копия разъехалась бы с писателем молча — ровно так уже трижды
# платили (#143–#145).
from spa_core.owner_queue.status_audit import (  # noqa: E402
    TRAIL_CAP, latest_change_at, read_trail,
)
# Имена полей захвата берём ОТТУДА, ГДЕ ИХ ПИШУТ, а не переписываем сюда: список из двух строк
# кажется безобидным для копии ровно до того дня, когда в захват добавят третье поле, и этот
# сторож молча начнёт считать захваченную карточку «разошедшейся». Проект уже дважды заплатил
# за вторую копию одного правила (#143–#145).
from check_card_claim import _CLAIM_KEYS  # noqa: E402

DEFAULT_REF = "origin/main"
TRACKER_REL = "nimbalyst-local/tracker"

# `_BOARD.md` лежит в том же каталоге, но карточкой не является: это ПРОИЗВОДНЫЙ индекс,
# который регенерируется на каждой мутации из того дерева, где выполнена команда, и потому
# расходится всегда. Считать его карточкой — значит подмешивать вечную находку к настоящим
# и приучать читателя пролистывать вывод сторожа. Его собственный дрейф — отдельная тема
# (карточка `agent-tracker-host-tree-drifts-from-origin`, раздел про доску).
_NOT_CARDS = frozenset({"_BOARD"})

# Классы находок, по возрастанию «насколько это мешает работать».
KIND_STALE = "stale"
KIND_DIVERGED = "diverged"
KIND_HIDDEN = "hidden"
KIND_UNDELIVERED = "undelivered"
KIND_DELETED = "deleted_on_origin"

# ── ПОРЯДОК ОТМЕТОК у разошедшейся карточки ──────────────────────────────────
#
# `diverged` означает ровно одно: содержимого дерева нет в истории origin. Кто из двух
# копий НОВЕЕ, из этого не следует, и до цикла #483 сторож так и говорил — одной глухой
# строкой «кто новее НЕ измерено, сверьте руками» на ВСЕ находки разом. Замер 04.09 на
# живом входе: таких карточек **132**, и совет «сверьте руками» на 132 позиции исполнить
# нельзя — это не сигнал, а шум, которым сторожа и глохнут (урок #243).
#
# При этом мерка порядка в проекте УЖЕ БЫЛА: `status_audit.latest_change_at` читает
# и след переходов (`status_trail`, его пишет наш код на каждом `set_status`), и отметку
# ответа владельца (`owner_answered_at`, её пишет бот прямо в прод-дерево мимо git).
# Её звал ОДИН потребитель — `owner_decision_pending` — и ровно для зеркального случая
# («открыто здесь, закрыто на origin»). Здесь она не звалась НИКОГДА: источник без
# потребителя, класс ADR-209.
#
# Замер того же дня: из 132 разошедшихся порядок устанавливается у **35**, и одна из них —
# настоящая недоставленная закрытость `inbox-task-portfolio-cio-dynamic-capital-alloc`
# (`done` в прод-дереве, `in-progress` на origin), ТА САМАЯ карточка, ради которой написан
# шаг 0a-голод протокола.
#
# Соглашения об исходах — те же, что у `owner_decision_pending`, и это НЕ совпадение: две
# разные мерки одного порядка разошлись бы молча.
ORDER_TREE_NEWER = "tree_newer"       # наша отметка позже — впереди дерево
ORDER_ORIGIN_NEWER = "origin_newer"   # отметка на ref позже — впереди origin
ORDER_UNMEASURED = "unmeasured"       # порядок НЕ установлен, и причина названа


# ---------------------------------------------------------------------------
# ВТОРАЯ ОСЬ порядка — след переходов, а не часы (ADR-544, цикл #757)
# ---------------------------------------------------------------------------
#
# Ось выше (`mark_order`) спрашивает «какую копию ЗАПИСАЛИ последней». Потребителю
# сторожа нужно другое: «какая копия ДАЛЬШЕ ПРОДВИНУЛАСЬ по истории карточки». Это
# соседний вопрос, и ответы расходятся — замер 2026-10-03 на живом трекере: из 157
# разошедшихся пар ось времени выдала `tree_newer` на **8**, и на всех восьми копия
# дерева стои́т в статусе, из которого НИКОГДА не уходила, а origin — в статусе,
# которого дерево НИКОГДА не достигало.
#
# Три из восьми особенно наглядны: разница отметок **68, 135 и 175 микросекунд**. Это
# не два события, а ОДНО — ответ владельца, записанный двумя писателями: копия прод-дерева
# несёт строку `status_trail`, origin-копия несёт только поле `owner_answered_at`, и
# сравнение их максимумов превращает джиттер писателя в вердикт о старшинстве. Остальные
# пять — честно более поздняя отметка дерева о СВОЁМ, более РАННЕМ переходе: позже по
# стенным часам не значит дальше по истории.
#
# Цена ложного `tree_newer` не теоретическая. Сторож говорит сессии, читающей прод-дерево:
# «твоя копия новее origin» — про карточку, решение по которой origin уже инжестировал.
# Поверив, сессия запишет `owner-done` поверх `ingested`, то есть РАСКРОЕТ записанное
# решение владельца; `set_status` этого не остановит — графа переходов у него нет вовсе
# (проверено: отказ только на `owner-accepted` и на закрытие без `evidence`).
# Ровно на этом прочтении уже построена ложная находка `inbox-dvenadtsat-otvetov-vladeltsa-stoyat-v-ow`
# (01.10): «12 ответов владельца не доехали до канона» — все двенадцать на origin `ingested`.
#
# Ось ОДНОСТОРОННЯЯ по построению, и это сказано вслух: она умеет заключить только
# `origin_newer`. Симметричного вывода («дерево впереди») из отсутствия статуса в следе
# ПРОТИВОПОЛОЖНОЙ копии сделать нельзя — следа origin-копии у нас нет в руках как
# полного, и та же ловушка «у ref следа нет ⇒ он старше» уже названа в `mark_order`.


def trail_order(tree_text: str, tree_status: str, origin_status: str) -> tuple[str, str]:
    """Порядок двух копий по СЛЕДУ ПЕРЕХОДОВ копии дерева → (вердикт, причина словами).

    Утверждение, которое ось доказывает, ровно одно и структурное:

        копия дерева НИКОГДА не была в статусе, в котором стои́т origin,
        и её собственный след это подтверждает ⇒ впереди origin.

    Три предпосылки проверяются о себе САМОЙ мерой, и каждая невыполненная даёт третий
    исход с названной причиной, а не выбор стороны наугад (инв. #17):

    * **след пуст** ⇒ НЕ ИЗМЕРЕНО: о движении копии не сказано ничего;
    * **хвост следа не объясняет текущий статус файла** ⇒ НЕ ИЗМЕРЕНО: карточку двигал
      писатель, записи не оставивший, и «чего в следе нет» перестало значить «чего не
      было». Это и есть машинная проверка полноты следа — без неё ось судила бы по
      отсутствию в заведомо дырявом журнале;
    * **окно следа заполнено** (``TRAIL_CAP``) ⇒ НЕ ИЗМЕРЕНО: ранняя история усечена
      по построению, и статус origin мог выпасть из окна;
    * **статус origin в следе ЕСТЬ** ⇒ НЕ ИЗМЕРЕНО: дерево в этом статусе было и ушло
      из него, то есть оно как раз может быть впереди. Отсутствием такое не судится.
    """
    if not tree_status or not origin_status:
        return ORDER_UNMEASURED, "у одной из копий статус не прочитан"
    if tree_status == origin_status:
        return ORDER_UNMEASURED, "статусы копий совпадают — порядок этим не устанавливается"
    trail = read_trail(tree_text)
    if not trail:
        return ORDER_UNMEASURED, "копия дерева не несёт следа переходов вовсе"
    tail = trail[-1].get("new")
    if tail != tree_status:
        return ORDER_UNMEASURED, (
            f"хвост следа ('{tail}') не объясняет текущий статус копии ('{tree_status}') — "
            f"карточку двигал писатель, записи не оставивший; отсутствие в таком следе "
            f"ничего не доказывает")
    if len(trail) >= TRAIL_CAP:
        return ORDER_UNMEASURED, (
            f"окно следа заполнено ({len(trail)} из {TRAIL_CAP}) — ранняя история усечена "
            f"по построению, статус '{origin_status}' мог выпасть из окна")
    seen = {e.get("new") for e in trail} | {e.get("old") for e in trail}
    if origin_status in seen:
        return ORDER_UNMEASURED, (
            f"копия дерева БЫЛА в статусе '{origin_status}' и ушла из него — "
            f"отсутствием такое не судится, дерево может быть впереди")
    return ORDER_ORIGIN_NEWER, (
        f"копия дерева никогда не была в '{origin_status}' (след полон и объясняет "
        f"её '{tree_status}') — впереди origin")


# ---------------------------------------------------------------------------
# БАЗИС вердикта порядка — КАКАЯ из двух мерок говорила (ADR-719, цикл #863)
# ---------------------------------------------------------------------------
#
# Находка цикла #862 (заказ G718 п. 1), закрытая здесь. Оси порядка две и они
# независимы, а до читателя очереди доезжал ОДИН вердикт: «какая из двух мерок молчит»
# читалось только из ПРОЗЫ `order_detail`, а разбор подстрокой запрещён (ADR-333).
#
# ЗАМЕР ДО ПРАВКИ (14.10, живой прод-трекер, origin/main 55eb3db5c, 787 карточек,
# расошедшихся пар 170; базис пересчитан ТОЛЬКО для замера):
#
#     вердикт `unmeasured`  112 = neither_decided 108 + axes_disagree   4
#     вердикт `tree_newer`   27 = mark_only        27
#     вердикт `origin_newer` 31 = trail_only       19 + mark_only 10 + both_agree 2
#     полей Finding, называющих ОСЬ поимённо: НИ ОДНОГО
#
# Два следствия, и оба про РЕШЕНИЯ, а не про оформление:
#
# 1. `unmeasured` несёт ДВА РАЗНЫХ состояния под одним именем — «обе оси спросили, и ни
#    одна не решила» (108, штатная тишина) и «обе решили и РАСХОДЯТСЯ» (4, тревога
#    fail-CLOSED, предмет ADR-544). Ровно тот дефект, который ADR-718 снял уровнем выше
#    («не сверяли» против «сверили и не решили») — здесь он остался НЕ СНЯТЫМ внутри
#    самого `unmeasured`.
# 2. Все **27** вердиктов `tree_newer` стоят на `mark_only` — то есть на ОДНОЙ оси, и
#    именно той, которая на 8 живых парах выдала неверный `tree_newer` из джиттера
#    писателя в 68–175 мкс (ADR-544). Сессия, читающая `origin_order=tree_newer`, не
#    может отличить «обе оси согласны» (так получены 2 вердикта) от «говорила только
#    склонная к джиттеру» (27) — а цена ложного `tree_newer` названа в ADR-544: запись
#    `owner-done` поверх `ingested`, то есть РАСКРЫТИЕ решения владельца.
#
# Базис ВЫВОДИТСЯ ИЗ ПАРЫ вердиктов в одном месте (:func:`_order_basis`) и едет готовым
# словом. Выводить его у каждого читателя значило бы столько мерок одного факта, сколько
# читателей, — ADR-220 уже про это. Пара осей едет РЯДОМ с базисом: базис отвечает «как
# добыт вердикт», пара — «что сказала каждая», и второй вопрос мельче первого.
BASIS_BOTH_AGREE = "both_agree"            # обе оси решили и СОГЛАСНЫ
BASIS_AXES_DISAGREE = "axes_disagree"      # обе решили и РАСХОДЯТСЯ — тревога ADR-544
BASIS_MARK_ONLY = "mark_only"              # решила только ось отметок
BASIS_TRAIL_ONLY = "trail_only"            # решила только ось следа переходов
BASIS_NEITHER_DECIDED = "neither_decided"  # обе СПРОШЕНЫ, ни одна не решила

#: Полный вокабуляр базиса ПРИБОРА. Нужен тем, кто проверяет свойство обходом словаря, а
#: не парой значений из головы (урок #862): пара из головы не падает от нового слова.
#: Слова читателя (`not_asked` — «ось не спрашивали вовсе») здесь НЕТ намеренно: прибор
#: его не производит никогда, и объявить его тут значило бы завести всегда мёртвое
#: значение (#810 снимал такое как ложное успокоение). Тот же довод, что у
#: `ORDER_NOT_COMPARED`, живущего у читателя.
ORDER_BASES = frozenset({BASIS_BOTH_AGREE, BASIS_AXES_DISAGREE, BASIS_MARK_ONLY,
                         BASIS_TRAIL_ONLY, BASIS_NEITHER_DECIDED})

#: Исходы, которые СЧИТАЮТСЯ ответом оси. Одно определение на весь модуль: два списка
#: «что значит решила» разъехались бы молча.
ORDER_DECIDED = frozenset({ORDER_TREE_NEWER, ORDER_ORIGIN_NEWER})


def _order_basis(by_time: str, by_trail: str) -> str:
    """Пара вердиктов осей → базис одним словом. Единственное место этого вывода."""
    time_said, trail_said = by_time in ORDER_DECIDED, by_trail in ORDER_DECIDED
    if time_said and trail_said:
        return BASIS_BOTH_AGREE if by_time == by_trail else BASIS_AXES_DISAGREE
    if time_said:
        return BASIS_MARK_ONLY
    if trail_said:
        return BASIS_TRAIL_ONLY
    return BASIS_NEITHER_DECIDED


@dataclass(frozen=True)
class OrderVerdict:
    """Вердикт порядка ВМЕСТЕ с тем, чем он добыт.

    Разделять «вердикт» и «чем добыт» по двум вызовам нельзя: мерки пришлось бы
    приложить дважды, а два экземпляра одной мерки расходятся молча (ADR-220).
    """
    verdict: str
    detail: str
    mark: str
    trail: str
    basis: str


def combined_order_axes(tree_text: str, origin_text: str,
                        tree_status: str, origin_status: str) -> OrderVerdict:
    """Две независимые оси порядка, сведённые FAIL-CLOSED, + БАЗИС вердикта.

    * обе молчат ⇒ НЕ ИЗМЕРЕНО (обе причины названы);
    * говорит одна ⇒ её вердикт;
    * говорят обе и СОГЛАСНЫ ⇒ этот вердикт;
    * говорят обе и РАСХОДЯТСЯ ⇒ **НЕ ИЗМЕРЕНО**, оба прочтения напечатаны.

    Последняя ветка — предмет ADR-544, и выбрана она сознательно. На всех **8** живых
    парах, где оси разошлись, права оказалась ось следа; закрепить это предпочтение в
    коде значило бы возвести СВОЙ разбор восьми случаев в машинное правило. Замена
    восьми уверенных и неверных `tree_newer` на восемь честных «не измерено» — уже
    всё, ради чего сторож существует; выбирать между двумя осями, которых мера не
    умеет рассудить, она не вправе.

    Сведение НЕ МЕНЯЕТСЯ этой правкой ни в одной ветке — добавляется только ответ на
    вопрос «чем вердикт добыт» (ADR-719). Проверено обратным контролем: вердикт и проза
    совпадают с прежними побайтово на всех пяти базисах.
    """
    by_time, time_why = mark_order(tree_text, origin_text)
    by_trail, trail_why = trail_order(tree_text, tree_status, origin_status)
    basis = _order_basis(by_time, by_trail)
    if basis == BASIS_BOTH_AGREE:
        verdict, detail = by_time, f"обе оси согласны: {time_why}; след: {trail_why}"
    elif basis == BASIS_AXES_DISAGREE:
        verdict, detail = ORDER_UNMEASURED, (
            f"ОСИ РАСХОДЯТСЯ, вердикта нет (fail-CLOSED). "
            f"по отметкам — {by_time}: {time_why}. по следу переходов — {by_trail}: {trail_why}")
    elif basis == BASIS_MARK_ONLY:
        verdict, detail = by_time, (
            f"по отметкам: {time_why} (след порядка не установил: {trail_why})")
    elif basis == BASIS_TRAIL_ONLY:
        verdict, detail = by_trail, (
            f"по следу переходов: {trail_why} (отметки порядка не установили: {time_why})")
    else:
        verdict, detail = ORDER_UNMEASURED, (
            f"ни одна ось не установила порядок. отметки: {time_why}. след: {trail_why}")
    return OrderVerdict(verdict=verdict, detail=detail,
                        mark=by_time, trail=by_trail, basis=basis)


def combined_order(tree_text: str, origin_text: str,
                   tree_status: str, origin_status: str) -> tuple[str, str]:
    """Прежняя форма (вердикт, причина) — тонкая обёртка над :func:`combined_order_axes`.

    Сведение живёт в ОДНОМ месте: вторая реализация «только для старых вызывающих»
    и есть тот самый молча расходящийся экземпляр мерки.
    """
    got = combined_order_axes(tree_text, origin_text, tree_status, origin_status)
    return got.verdict, got.detail


def mark_order(tree_text: str, origin_text: str) -> tuple[str, str]:
    """Порядок отметок двух копий карточки → (вердикт, причина словами).

    Одна мерка (:func:`~spa_core.owner_queue.status_audit.latest_change_at`) прикладывается
    к ОБОИМ текстам ПАРАМЕТРОМ. Исходов три, и третий обязателен: «не измерено» с названной
    причиной — самостоятельный ответ, а не молчание и не выбор стороны наугад.

    Разбор случаев, когда отметки есть не у обеих сторон:

    * **у нас отметок нет, на ref есть** ⇒ порядок УСТАНОВЛЕН, впереди origin: наша копия
      стои́т там, где родилась, а на ref карточку двигали. Ровно так же судит
      `owner_decision_pending`.
    * **у нас есть, на ref нет** ⇒ **НЕ ИЗМЕРЕНО** (fail-CLOSED). Соблазн прочитать это как
      «мы новее» велик и неверен: отсутствие следа на ref означает лишь, что ту версию писал
      код, следа не оставлявший, — а не что она старше. Замер 04.09: таких **62** из 132, то
      есть неверная догадка здесь стоила бы дороже всей остальной находки.
    * **отметок нет ни у кого** ⇒ НЕ ИЗМЕРЕНО: обе копии молчат о своём движении.
    """
    tree_at = latest_change_at(tree_text)
    origin_at = latest_change_at(origin_text)
    if tree_at is None and origin_at is None:
        return ORDER_UNMEASURED, ("ни одна из копий не несёт отметки о своём движении "
                                  "(ни следа переходов, ни ответа владельца)")
    if tree_at is None:
        return ORDER_ORIGIN_NEWER, (f"наша копия отметок о движении не несёт вовсе, а на ref "
                                    f"карточку двигали ({origin_at.isoformat()}) — "
                                    f"впереди ref")
    if origin_at is None:
        return ORDER_UNMEASURED, (f"наша копия помечена ({tree_at.isoformat()}), а копия на ref "
                                  f"отметок не несёт — это НЕ значит, что она старше: "
                                  f"её мог писать код, следа не оставлявший")
    if tree_at > origin_at:
        return ORDER_TREE_NEWER, (f"наша отметка {tree_at.isoformat()} позже отметки ref "
                                  f"{origin_at.isoformat()}")
    if tree_at < origin_at:
        return ORDER_ORIGIN_NEWER, (f"отметка ref {origin_at.isoformat()} позже нашей "
                                    f"{tree_at.isoformat()}")
    return ORDER_UNMEASURED, (f"обе отметки в один и тот же момент ({tree_at.isoformat()}) — "
                              f"порядок этим не устанавливается")


class Unmeasured(RuntimeError):
    """Сверка не выполнилась. Вердикт — «не измерено» (код 2), а не «расхождений нет»."""


# ── ПАМЯТЬ копии — сколько ЗАПИСЕЙ ЦИКЛА она несёт (ADR-715, цикл #859) ──────
#
# Ось выше спрашивает «какая копия НОВЕЕ». Это НЕ тот вопрос, который защищает
# память, и доказательство тому — авария 08.10 (ADR-714): доставка `359ce9406`
# принесла копию стоячего приказа владельца, которая была новее по отметке и
# БЕДНЕЕ на 56 записей цикла (#716…#806, 205 → 151). «Новее» и «богаче памятью» —
# две независимые величины, и из первой вторая не следует ни в какую сторону.
#
# До этой правки прибор на такой карточке печатал ровно одну строку: «кто новее —
# не измерено, нужна ручная сверка». Строка верна и бесполезна: она стои́т в общем
# списке `РАЗОШЛИСЬ` рядом с сотней карточек, у которых вся разница — сессионное
# поле захвата, и читатель пролистывает её так же, как их (урок #243 — сторожа
# глохнут шумом). А направление здесь ИЗМЕРИМО и односторонне.
#
# ЗАМЕР 13.10 на живом трекере хоста (200 находок расхождения, из них обе копии в
# руках у 187): тетрадей циклов **2**, и у обеих копия дерева строго беднее —
# `inbox-task-portfolio-cio-dynamic-capital-alloc` несёт 153 записи против 247 на
# origin (не хватает 94, обратных НЕТ НИ ОДНОЙ), `inbox-ozhivit-fidy-vne-ethereum-put-k-snyatiyu`
# — 0 против 6. Остальные 185 тетрадями не являются: записей цикла нет ни в одной
# копии. Поэтому новая ось добавляет к выводу ДВЕ названные строки, а не 185:
# цена ошибки измерена на той же популяции, что и находка (тот же порядок, что у
# `guard_cycle_record_loss`, где мера общей тетради дала бы 538 отказов из 2133).
#
# МЕРА БЕРЁТСЯ ИЗ ДВЕРИ ДОСТАВКИ, а не переписывается сюда. `push_to_github`
# решает тот же вопрос («не стираем ли мы запись цикла») у двери, и две копии
# одного правила в этом репозитории уже трижды разъезжались молча (#143–#145,
# и ровно поэтому выше ввезены `_CLAIM_KEYS` и `latest_change_at`). Прибор и
# дверь обязаны понимать под записью цикла ОДНО И ТО ЖЕ: иначе прибор назовёт
# расхождение, которого дверь не видит, и наоборот.
#
# ТРИ ИСХОДА РАЗЛИЧИМЫ (инв. #17): содержимое origin-копии не прочитано ⇒
# `records_unmeasured` с причиной, а НЕ «записи совпали» и не «тетрадь не тетрадь».
# Самое успокоительное из значений выдумывать запрещено.
MEMORY_EQUAL = "records_equal"              # набор номеров совпал — разница не в памяти
MEMORY_TREE_POORER = "tree_poorer"          # дереву не хватает записей, origin — ни одной
MEMORY_ORIGIN_POORER = "origin_poorer"      # обратное: запись дерева не доставлена
MEMORY_FORKED = "records_forked"            # каждой копии не хватает чужих записей
MEMORY_NOT_A_NOTEBOOK = "not_a_notebook"    # записей цикла нет ни в одной копии
MEMORY_UNMEASURED = "records_unmeasured"    # НЕ измерено, и причина названа

#: Вердикты, при которых память копий РАЗОШЛАСЬ и это надо назвать поимённо.
MEMORY_FINDINGS = frozenset({MEMORY_TREE_POORER, MEMORY_ORIGIN_POORER, MEMORY_FORKED})


def door_record_measure():
    """Мера записи цикла — ИЗ ДВЕРИ ДОСТАВКИ → ``(pattern, entry_headers)``.

    Не «похожая» мера и не её копия: ровно те объекты, которыми
    ``push_to_github.guard_cycle_record_loss`` отказывает доставке. Дверь не
    ввезлась ⇒ :class:`Unmeasured` с причиной; вызывающий обязан превратить это
    в третий исход, а не в «записи совпали».
    """
    try:
        import push_to_github as _door           # корень репо уже на sys.path (см. выше)
    except Exception as exc:                     # noqa: BLE001 — любой отказ ввоза двери
        raise Unmeasured(f"дверь доставки (push_to_github) не ввезена "
                         f"({type(exc).__name__}: {exc}) — мера записи цикла НЕ ИЗМЕРЕНА") from exc
    try:
        return _door.CYCLE_RECORD_RE, _door.entry_headers
    except AttributeError as exc:
        raise Unmeasured(f"у двери доставки нет меры записей цикла ({exc}) — прибор не вправе "
                         f"судить о памяти копий своей мерой") from exc


class RecordMemory(NamedTuple):
    """Вердикт оси памяти + ЧИСЛА, а не только проза.

    Числа нужны читателю отчёта (чья копия беднее и НА СКОЛЬКО) и порядку вывода:
    выпарсивать их обратно из строки значило бы завести вторую мерку одного факта.
    """
    verdict: str
    detail: str
    missing_tree: int = 0
    missing_origin: int = 0


def record_memory(tree_text: str | None, origin_text: str | None,
                  ref: str = DEFAULT_REF) -> RecordMemory:
    """Память двух копий по ЗАПИСЯМ ЦИКЛА → (вердикт, причина словами).

    Кратность значима и берётся из двери (``entry_headers`` сравнивает
    мультимножеством): пропажа одного из двух одинаково пронумерованных блоков —
    тоже пропажа записи.
    """
    try:
        pattern, headers = door_record_measure()
    except Unmeasured as exc:
        return RecordMemory(MEMORY_UNMEASURED, str(exc))
    if tree_text is None or origin_text is None:
        which = "дерева" if tree_text is None else ref
        return RecordMemory(MEMORY_UNMEASURED,
                            f"содержимое копии {which} не прочитано — «записей цикла "
                            f"столько же» сказать нечем; это не «совпало»")
    ours = headers(tree_text.encode("utf-8"), pattern)
    theirs = headers(origin_text.encode("utf-8"), pattern)
    if not ours and not theirs:
        return RecordMemory(MEMORY_NOT_A_NOTEBOOK,
                            "записей цикла нет ни в одной копии — карточка-задание, "
                            "а не тетрадь; эту ось у неё не спрашивают")
    miss_tree = _missing(theirs, ours)
    miss_origin = _missing(ours, theirs)
    counts = (f"записей: дерево {len(ours)} · {ref} {len(theirs)}")
    if miss_tree and miss_origin:
        return RecordMemory(MEMORY_FORKED,
                            f"память РАЗОШЛАСЬ в обе стороны: дереву не хватает "
                            f"{len(miss_tree)} ({_names(miss_tree)}), {ref} — "
                            f"{len(miss_origin)} ({_names(miss_origin)}); {counts}. "
                            f"Ни одна копия не является надмножеством другой — "
                            f"восстановление только ОБЪЕДИНЕНИЕМ",
                            len(miss_tree), len(miss_origin))
    if miss_tree:
        return RecordMemory(MEMORY_TREE_POORER,
                            f"дереву не хватает {len(miss_tree)} запис(и/ей) цикла "
                            f"({_names(miss_tree)}), а {ref} — НИ ОДНОЙ ⇒ копия "
                            f"дерева строго БЕДНЕЕ памятью; {counts}",
                            len(miss_tree), 0)
    if miss_origin:
        return RecordMemory(MEMORY_ORIGIN_POORER,
                            f"на {ref} не хватает {len(miss_origin)} "
                            f"запис(и/ей) цикла ({_names(miss_origin)}), а дереву — "
                            f"НИ ОДНОЙ ⇒ запись дерева не доставлена; {counts}",
                            0, len(miss_origin))
    return RecordMemory(MEMORY_EQUAL,
                        f"набор номеров записей цикла совпал ({len(ours)}) — разница двух "
                        f"копий НЕ в памяти")


def _missing(theirs: list, ours: list) -> list:
    """Чего из ``theirs`` не хватает в ``ours`` — мультимножеством, как у двери."""
    rest = list(ours)
    out = []
    for key in theirs:
        if key in rest:
            rest.remove(key)
        else:
            out.append(key)
    return out


def _names(keys: list, cap: int = 8) -> str:
    def one(key) -> str:
        raw = key.decode("utf-8", "replace") if isinstance(key, bytes) else str(key)
        return f"#{raw}"
    shown = ", ".join(one(k) for k in keys[:cap])
    return shown + (f" … и ещё {len(keys) - cap}" if len(keys) > cap else "")


@dataclass
class Finding:
    kind: str
    card_id: str
    detail: str = ""
    tree_status: str = ""
    origin_status: str = ""
    tracker_type: str = ""
    #: Порядок отметок двух копий (см. :func:`mark_order`). Заполняется только для
    #: `diverged` — это единственный класс, у которого «кто новее» и был открытым
    #: вопросом; у `stale` порядок ДОКАЗАН историей, у `hidden`/`undelivered` второй
    #: копии нет вовсе. Пустая строка означает «этот класс о порядке не спрашивают»,
    #: а не «спросили и не узнали»: второе — это `ORDER_UNMEASURED` с причиной.
    order: str = ""
    order_detail: str = ""
    #: ЧЕМ вердикт порядка добыт (ADR-719): базис одним словом из :data:`ORDER_BASES` и
    #: вердикт КАЖДОЙ из двух осей отдельно. До #863 это читалось только из прозы
    #: `order_detail`, то есть разбором подстроки, который запрещён (ADR-333). Пустая
    #: строка здесь — то же, что у `order`: «этот класс о порядке не спрашивают».
    order_basis: str = ""
    order_mark: str = ""
    order_trail: str = ""
    #: Память копий по записям цикла (см. :func:`record_memory`). Спрашивается у
    #: `diverged` и `stale` — только у них обе копии в руках. У `hidden`/`undelivered`/
    #: `deleted_on_origin` второй копии нет вовсе, и пустая строка здесь означает
    #: «эту ось у класса не спрашивают», а не «спросили и не узнали»: второе —
    #: `MEMORY_UNMEASURED` с причиной.
    memory: str = ""
    memory_detail: str = ""
    memory_missing_tree: int = 0
    memory_missing_origin: int = 0
    #: ОСЬ ИСТОРИИ пути — была ли она измерена у ЭТОЙ находки. Спрашивается у
    #: классов, которые историей и делятся (`stale`/`diverged`,
    #: `deleted_on_origin`/`undelivered`); у `hidden` второй копии в дереве нет
    #: вовсе, и пустая строка здесь означает «этот класс об истории не
    #: спрашивают», а не «спросили и не узнали»: второе — `HISTORY_UNMEASURED`
    #: с названной причиной (инв. #17).
    history: str = ""
    history_detail: str = ""

    def as_dict(self) -> dict:
        return {
            "kind": self.kind,
            "card_id": self.card_id,
            "detail": self.detail,
            "tree_status": self.tree_status,
            "origin_status": self.origin_status,
            "tracker_type": self.tracker_type,
            "order": self.order,
            "order_detail": self.order_detail,
            "order_basis": self.order_basis,
            "order_mark": self.order_mark,
            "order_trail": self.order_trail,
            "memory": self.memory,
            "memory_detail": self.memory_detail,
            "memory_missing_tree": self.memory_missing_tree,
            "memory_missing_origin": self.memory_missing_origin,
            "history": self.history,
            "history_detail": self.history_detail,
        }


@dataclass
class Report:
    ref: str
    ref_sha: str
    tracker_dir: str
    tree_count: int
    origin_count: int
    findings: list[Finding] = field(default_factory=list)
    #: КОМУ задан вопрос об истории путей — выбор ОБЪЯВЛЕН порядком и ПЕЧАТАЕТСЯ
    #: (ADR-918, § поправка #1031): «сверено с историей origin» не должно читаться
    #: как «сверено с историей ЭТОГО клона», когда клон усечён.
    #: Машинное значение исхода — `history_state`. `history_rejected` наполняется
    #: ТОЛЬКО при успехе: канонская дверь отдаёт причины отвергнутых кандидатов
    #: сообщением, и при отказе они живут в `history_detail` — своя копия обхода
    #: кандидатов была бы вторым местом вопроса, из-за которого дверь и понадобилась.
    history_repo: str = ""
    history_state: str = ""
    history_detail: str = ""
    history_rejected: tuple[tuple[str, str], ...] = ()

    def of_kind(self, kind: str) -> list[Finding]:
        return [f for f in self.findings if f.kind == kind]

    @property
    def stale_ids(self) -> set[str]:
        return {f.card_id for f in self.of_kind(KIND_STALE)}

    @property
    def memory_findings(self) -> list[Finding]:  # noqa: D401
        """Находки, у которых разошлась ПАМЯТЬ копий, — в порядке «насколько беднее»."""
        return sorted((f for f in self.findings if f.memory in MEMORY_FINDINGS),
                      key=lambda f: -(f.memory_missing_tree + f.memory_missing_origin))

    def memory_tally(self) -> dict:
        """Перепись оси памяти: сколько карточек в каждом вердикте."""
        out: dict = {}
        for f in self.findings:
            if f.memory:
                out[f.memory] = out.get(f.memory, 0) + 1
        return out

    def as_dict(self) -> dict:
        return {
            "ref": self.ref,
            "ref_sha": self.ref_sha,
            "history_repo": self.history_repo,
            "history_state": self.history_state,
            "history_detail": self.history_detail,
            "history_rejected": [{"repo": r, "reason": w} for r, w in self.history_rejected],
            "tracker_dir": self.tracker_dir,
            "tree_count": self.tree_count,
            "origin_count": self.origin_count,
            "findings": [f.as_dict() for f in self.findings],
            "memory_tally": self.memory_tally(),
        }


# ── «о КАКОМ дереве ответил прибор» — ОДНА дверь на всех читателей ────────────────
#
# Прибор мерит ТОТ каталог, который ему дали, и умолчание читателя очереди ведёт НЕ в
# дерево запущенного кода, а в ЖИВОЕ (`spa_core.owner_queue.queue._resolve_tracker_dir`
# → `live_root()`): так вопрос владельцу переживает worktree и живой бот может записать
# в него ответ (карточка-призрак 22.08). Само решение верное, а МОЛЧАНИЕ о нём — нет.
#
# ЗАМЕР 2026-11-23 (цикл #1226, ADR-1080), из worktree, байт-идентичного `origin/main`:
# читатель очереди напечатал «трекер ЭТОГО дерева РАСХОДИТСЯ … 752 карточки ЕСТЬ НА
# ORIGIN, В ДЕРЕВЕ НЕТ» — про ПРОД-копию (939 карточек против 1681). Оба утверждения о
# «этом дереве» ложны: в моём дереве карточек 1681, расхождений НОЛЬ. А совет «работайте
# из worktree от origin/main» был НЕИСПОЛНИМ — я уже был в таком worktree, и ответ от
# переноса сессии не меняется ни на карточку: меняет его `--tracker-dir`, которого совет
# не называл. Тот же замер с флагом: stderr ПУСТ, находок 0, список тот же (16).
#
# Исходы РАЗЛИЧИМЫ (инв. #17): дерево кода · ДРУГОЕ дерево · чьё — НЕ ИЗМЕРЕНО.
TREE_CODE = "tree_of_running_code"
TREE_OTHER = "tree_other_than_running_code"
TREE_UNMEASURED = "tree_unmeasured"


@dataclass(frozen=True)
class MeasuredTree:
    """Чей трекер прибор ИЗМЕРИЛ — и каким рычагом спросить другой.

    `lever` — часть ответа, а не украшение: находка без исполнимого рычага приглашает
    действие, которое ответа не меняет (ровно то, что замер #1226 и нашёл).
    """

    kind: str
    measured: str
    code_tracker: str | None
    reason: str = ""

    @property
    def lever(self) -> str:
        return f"--tracker-dir {self.code_tracker}" if self.code_tracker else ""

    def line(self) -> str:
        if self.kind == TREE_CODE:
            return f"\U0001f9ed измерен трекер ДЕРЕВА ЗАПУЩЕННОГО КОДА: {self.measured}"
        if self.kind == TREE_OTHER:
            return (f"\U0001f9ed измерен трекер ДРУГОГО дерева: {self.measured} — это "
                    f"умолчание `owner_queue.TRACKER_DIR` (живое дерево, чтобы вопрос "
                    f"владельцу пережил worktree). Трекер дерева запущенного кода — "
                    f"{self.code_tracker}; спросить ЕГО: `{self.lever}`. Перенос сессии "
                    f"в другой worktree ответ НЕ МЕНЯЕТ")
        return f"\U0001f9ed чей трекер измерен — НЕ ИЗМЕРЕНО: {self.reason}"


def measured_tree(report: "Report", *,
                  code_tracker: str | Path | None = None) -> MeasuredTree:
    """Назвать дерево, о котором прибор ответил. Не разрешилось ⇒ третий исход.

    `code_tracker` передаёт ЧИТАТЕЛЬ — вопрос «моё ли это дерево» принадлежит ему, а не
    этому модулю. Умолчания у него НЕТ намеренно, и это НЕ придирка: подставь здесь
    `_REPO_ROOT` прибора — и дверь ответила бы о дереве ПРИБОРА под видом ответа о
    дереве читателя. Мутация #1226 M10 (`_CODE_TRACKER_DIR = None` у читателя) ровно так
    и ВЫЖИЛА: на одном дереве подстановка неотличима от правды. Не назвал своё дерево
    ⇒ третий исход с причиной (инв. #17), а не догадка в любую из сторон.
    """
    if not str(report.tracker_dir or "").strip():
        return MeasuredTree(TREE_UNMEASURED, "", None,
                            "у отчёта нет каталога трекера — называть нечего")
    if code_tracker is None or not str(code_tracker).strip():
        return MeasuredTree(TREE_UNMEASURED, str(report.tracker_dir), None,
                            "спрашивающий НЕ НАЗВАЛ трекер своего дерева — сравнивать "
                            "измеренный каталог не с чем")
    code = Path(code_tracker)
    try:
        measured_p = Path(report.tracker_dir).resolve()
        code_p = Path(code).resolve()
    except OSError as exc:
        return MeasuredTree(TREE_UNMEASURED, str(report.tracker_dir), None,
                            f"путь не резолвится ({exc})")
    if measured_p == code_p:
        return MeasuredTree(TREE_CODE, str(measured_p), str(code_p))
    return MeasuredTree(TREE_OTHER, str(measured_p), str(code_p))


def _git(root: Path, args: list[str], stdin_text: str | None = None) -> tuple[int, str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, timeout=120,
            input=stdin_text,
        )
    except (OSError, subprocess.SubprocessError) as exc:  # git отсутствует / упал
        raise Unmeasured(f"git не выполнился ({' '.join(args[:2])}): {exc}") from exc
    return res.returncode, res.stdout


def _git_bytes(root: Path, args: list[str], stdin_bytes: bytes | None = None) -> tuple[int, bytes]:
    """То же, но БЕЗ декодирования. Нужен `cat-file --batch`: его заголовок объявляет размер
    в БАЙТАХ, и по декодированной строке отрезать содержимое нельзя — русская карточка весит
    больше символов, чем занимает в тексте, и разбор уехал бы на первой же кириллице."""
    try:
        res = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, timeout=120, input=stdin_bytes,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unmeasured(f"git не выполнился ({' '.join(args[:2])}): {exc}") from exc
    return res.returncode, res.stdout


def batch_blob_texts(root: Path, shas) -> dict[str, str]:
    """{blob_sha: текст} одним процессом git вместо процесса на каждый blob.

    Отсутствующий/непрочитанный blob в словарь НЕ попадает — «не измерено» здесь остаётся
    отличимым от «пусто», и решение, что с этим делать, принимает вызывающий.
    """
    wanted = [s for s in dict.fromkeys(shas) if s]
    if not wanted:
        return {}
    rc, out = _git_bytes(root, ["cat-file", "--batch"],
                         stdin_bytes=("".join(f"{s}\n" for s in wanted)).encode())
    if rc != 0:
        raise Unmeasured(f"`git cat-file --batch` вернул код {rc}")
    texts: dict[str, str] = {}
    pos = 0
    while pos < len(out):
        nl = out.find(b"\n", pos)
        if nl < 0:
            break
        parts = out[pos:nl].split()
        pos = nl + 1
        if len(parts) != 3 or parts[1] != b"blob":
            continue  # `<oid> missing` / не blob — молча не подставляем пустоту
        try:
            size = int(parts[2])
        except ValueError:
            raise Unmeasured(f"`git cat-file --batch` вернул неразбираемый размер: {parts!r}")
        texts[parts[0].decode()] = out[pos:pos + size].decode("utf-8", "replace")
        pos += size + 1  # содержимое + завершающий перевод строки
    return texts


class HistoryIndex:
    """Версии blob'а КАЖДОГО пути каталога, снятые ОДНИМ обходом истории (новые первыми).

    **Зачем.** `historical_blobs`/`historical_texts` спрашивали `git rev-list <ref> -- <путь>`
    для каждой разошедшейся карточки, и каждый такой вызов проходил историю в 1900+ коммитов:
    замер 30.08 — 84 с и 1041 процесс git на одну сверку, которую платит КАЖДЫЙ обязательный
    шаг протокола (`orchestrator_queue.py list` зовёт `analyze` всегда). Из-за этой цены живая
    доска собирается БЕЗ сверки и честно пишет «сверка НЕ ИЗМЕРЕНА» — то есть цена сторожа
    выключила сторожа.

    **Почему `-m` обязателен.** Без него `--raw` не печатает по merge-коммиту НИЧЕГО, и версия
    карточки, пришедшая мёржем, пропала бы из истории пути молча. В истории трекера на 02.09
    таких коммитов **35** из 864 — это не гипотетическая ветка. `-m` показывает merge отдельным
    diff'ом против каждого родителя; повтор одного и того же post-image снимается дедупликацией
    по (коммит, путь).

    **Fail-CLOSED.** Путь, который git отдал в кавычках (не-ASCII / спецсимвол в имени), не
    разбирается наугад — `Unmeasured` с именем строки: молча потерянная версия пути превращает
    «своя правка» в «отстаёт» и наоборот.
    """

    def __init__(self, per_path: dict[str, list[str]]):
        self._per_path = per_path

    def blobs(self, rel_path: str) -> list[str]:
        return self._per_path.get(rel_path, [])

    @classmethod
    def build(cls, root: Path, ref: str, tracker_rel: str) -> "HistoryIndex":
        rc, out = _git(root, ["-c", "core.quotePath=false", "log", "--format=%x00%H",
                              "--raw", "--no-abbrev", "--no-renames", "-m", ref,
                              "--", tracker_rel])
        if rc != 0:
            raise Unmeasured(f"`git log --raw {ref} -- {tracker_rel}` вернул код {rc}")
        per_path: dict[str, list[str]] = {}
        seen: set[tuple[str, str]] = set()
        commit = ""
        for line in out.splitlines():
            if line.startswith("\0"):
                commit = line[1:].strip()
                continue
            if not line.startswith(":"):
                continue
            meta, tab, path = line.partition("\t")
            if not tab:
                continue
            if path.startswith('"'):
                raise Unmeasured(
                    f"путь в истории отдан в кавычках и не разобран однозначно: {line!r}")
            parts = meta.split()
            if len(parts) < 3:
                continue
            status, dst = parts[-1], parts[-2]
            if status.startswith("D") or set(dst) == {"0"}:
                continue  # удаление: blob'а этого пути в этом коммите нет
            key = (commit, path)
            if key in seen:
                continue  # `-m` повторяет merge по каждому родителю — post-image один
            seen.add(key)
            per_path.setdefault(path, []).append(dst)
        return cls(per_path)


#: Исходы ОСИ ИСТОРИИ пути — три, и третий не сливается с соседним (инв. #17).
#: `measured` — клон способен и спрошен · `unmeasured` — способного клона нет
#: (усечён · git не ответил · шов не ввезён · коммита ref в клоне нет).
HISTORY_MEASURED = "measured"
HISTORY_UNMEASURED = "unmeasured"


def pick_history_repo(root: Path, ref_sha: str) -> tuple[Path, tuple[tuple[str, str], ...]]:
    """Клон, СПОСОБНЫЙ ответить об истории пути, из ОБЪЯВЛЕННОГО порядка.

    **Почему вопрос обязан быть задан, и цена ИЗМЕРЕНА.** Классы этого сторожа
    делит ровно один вопрос — «лежит ли blob дерева в истории ref для этого
    пути»: `stale` («дерево строго ОТСТАЁТ, авторитетен ref») против `diverged`
    («своя правка, судить нельзя, только ручная сверка»), и `deleted_on_origin`
    против `undelivered`. На УСЕЧЁННОМ графе `git rev-list <ref> -- <путь>` и
    `git log --raw` возвращают МЕНЬШЕ версий кодом возврата 0 и без единого
    предупреждения: граница усечения беспарентна, истории за ней нет вовсе.

    Замер 2026-12-14 (цикл #1437) на живом входе — прод-клон
    `~/Documents/SPA_Claude` (`--is-shallow-repository` = `true`) против полного
    зеркала `~/Documents/SPA_mirror`, ОДИН и тот же каталог карточек, одна и та
    же вершина `efe8a9678`:

    | ось | ответ |
    |---|---|
    | версий блобов в истории трекера | **2307** в прод-клоне против **5524** в зеркале (путей 1803/1804) |
    | вердиктов `diverged` | **270** |
    | из них ВЫДУМАНЫ усечением (в полном клоне blob в истории ЕСТЬ) | **61** (22,6 %) |
    | вердиктов `stale` | докладывалось **6**, настоящих не меньше **67** |

    Ошибка шла в ОПАСНУЮ сторону — не «пропустила», а РОДИЛА находку: 61
    карточка объявлялась требующей РУЧНОЙ сверки, будучи доказуемо просто
    отставшей копией. Это дословно класс ADR-918 («усечение не прячет дефект, а
    РОЖДАЕТ его»), применённый к очереди владельца после ADR-1227, который закрыл
    у неё ДРУГУЮ дверь (`origin_view.path_ever_on_ref`).

    **Дверь ЕДИНСТВЕННАЯ** — `origin_view.pick_history_clone` (ADR-1227): она же
    спрашивает способность швом ADR-918 и ОТДЕЛЬНО проверяет, что клон содержит
    РОВНО тот коммит, на который смотрит ref (полное зеркало, не знающее этого
    коммита, ответило бы так же уверенно и так же мимо — только о ДРУГОМ `main`).
    Своей копии здесь нет намеренно: разойдись она с дверью — этот вопрос пускал
    бы через себя ровно те клоны, из-за которых понадобился. Порядок кандидатов
    тоже НЕ своя копия: зеркало берётся дверью окружения того же модуля.

    **Выбор ПЕЧАТАЕТСЯ вызывающим** (`format_report`, `--json`): молча подставить
    чужой клон хуже ошибки — читатель не узнает, о чьём `main` ему ответили
    (§ поправка #1031 в `.claude/rules/deployment.md`).

    Возвращает `(выбранный клон, отвергнутые с причинами)`; ни один не способен
    либо шов не ввезён ⇒ :class:`Unmeasured`.
    """
    try:
        from spa_core.owner_queue.origin_view import (  # noqa: PLC0415 — ленивый ввоз: «шва нет» это НЕ ИЗМЕРЕНО
            Unmeasured as _OriginViewUnmeasured,
            _history_mirror,
            pick_history_clone,
        )
    except Exception as exc:  # noqa: BLE001 — недоступность двери НЕ есть «клон годен»
        raise Unmeasured(
            f"дверь выбора клона не ввезена ({exc}): способен ли хоть один объявленный "
            f"клон ответить об истории путей трекера, НЕ ИЗМЕРЕНО") from exc
    if not ref_sha:
        raise Unmeasured(
            "вершина ref не прочитана — спрашивать о её истории нечего; "
            "«клон годен» из непрочитанной вершины НЕ следует")
    try:
        return pick_history_clone([root, _history_mirror()], ref_sha)
    except _OriginViewUnmeasured as exc:
        raise Unmeasured(str(exc)) from exc


def repo_root_of(path: Path) -> Path:
    """Корень рабочего дерева, которому принадлежит путь. Не измерилось ⇒ Unmeasured."""
    rc, out = _git(path if path.is_dir() else path.parent, ["rev-parse", "--show-toplevel"])
    if rc != 0 or not out.strip():
        raise Unmeasured(f"путь не принадлежит git-репозиторию: {path}")
    return Path(out.strip())


def blob_sha(data: bytes) -> str:
    """git-совместимый sha1 blob'а — считаем сами, без процесса на каждый файл."""
    header = b"blob %d\0" % len(data)
    return hashlib.sha1(header + data).hexdigest()  # noqa: S324 — формат git, не криптография


def origin_snapshot(root: Path, ref: str, tracker_rel: str = TRACKER_REL) -> dict[str, str]:
    """{card_id: blob_sha} для `*.md` каталога трекера на ref. Нет ref ⇒ Unmeasured."""
    rc, _ = _git(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
    if rc != 0:
        raise Unmeasured(f"ref `{ref}` в этом репозитории не разрешается — сверять не с чем")
    rc, out = _git(root, ["ls-tree", "-r", ref, "--", tracker_rel])
    if rc != 0:
        raise Unmeasured(f"`git ls-tree {ref} -- {tracker_rel}` вернул код {rc}")
    snapshot: dict[str, str] = {}
    for line in out.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) < 3 or parts[1] != "blob" or not path.endswith(".md"):
            continue
        stem = Path(path).stem
        if stem in _NOT_CARDS:
            continue
        snapshot[stem] = parts[2]
    return snapshot


def tree_snapshot(tracker_dir: Path) -> dict[str, tuple[Path, str]]:
    """{card_id: (path, blob_sha)} для карточек рабочего дерева. Нет каталога ⇒ Unmeasured."""
    if not tracker_dir.is_dir():
        raise Unmeasured(f"каталог трекера не существует или не каталог: {tracker_dir}")
    out: dict[str, tuple[Path, str]] = {}
    for p in sorted(tracker_dir.glob("*.md")):
        if p.stem in _NOT_CARDS:
            continue
        try:
            data = p.read_bytes()
        except OSError as exc:
            raise Unmeasured(f"карточка нечитаема: {p} ({exc})") from exc
        out[p.stem] = (p, blob_sha(data))
    return out


def historical_blobs(root: Path, rel_path: str, ref: str,
                     index: "HistoryIndex | None" = None) -> set[str]:
    """Все версии blob'а этого ПУТИ в истории ref. Пусто = путь на ref не жил никогда.

    С `index` — из одного общего обхода истории каталога; без него — прежним запросом на путь
    (одиночный вызов остаётся рабочим: у него свои вызывающие и свои тесты).
    """
    if index is not None:
        return set(index.blobs(rel_path))
    rc, out = _git(root, ["rev-list", ref, "--", rel_path])
    if rc != 0:
        raise Unmeasured(f"`git rev-list {ref} -- {rel_path}` вернул код {rc}")
    commits = out.split()
    if not commits:
        return set()
    probe = "".join(f"{c}:{rel_path}\n" for c in commits)
    rc, out = _git(root, ["cat-file", "--batch-check=%(objectname) %(objecttype)"], stdin_text=probe)
    if rc != 0:
        raise Unmeasured(f"`git cat-file --batch-check` вернул код {rc}")
    shas: set[str] = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == "blob":
            shas.add(parts[0])
    return shas


# Сколько версий пути смотреть при сверке «с точностью до захвата». Не безлимит: у карточки
# с длинной историей это N процессов git на карточку. Упёрлись в потолок — вердикт остаётся
# `diverged` (не «совпало»), и причина названа: недоказанное не выдаётся за доказанное.
_HISTORY_PROBE_CAP = 40


def strip_claim_keys(text: str) -> str:
    """Убрать из frontmatter строки захвата (`claimed_by`/`claimed_at`).

    Захват — СЕССИОННАЯ пометка рабочего дерева (её пишет `check_card_claim.py claim`), а не
    содержание карточки. Без этой нормализации любая взятая карточка становится «разошедшейся»
    навсегда: её файл в дереве по построению отличается от origin, и доказать устаревание по
    сырому blob'у уже нельзя. Измерено #147: три из пяти карточек, закрытых на origin, очередь
    продолжала выдавать как `new` именно поэтому.
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return text
    out, in_fm = [lines[0]], True
    for raw in lines[1:]:
        if in_fm and raw.strip() == "---":
            in_fm = False
            out.append(raw)
            continue
        if in_fm and not raw[:1].isspace():
            key = raw.partition(":")[0].strip()
            if key in _CLAIM_KEYS:
                continue  # только ВЕРХНЕУРОВНЕВЫЕ ключи: вложенный блок не трогаем
        out.append(raw)
    return "".join(out)


def historical_texts(root: Path, rel_path: str, ref: str,
                     index: "HistoryIndex | None" = None) -> tuple[list[str], bool]:
    """Тексты версий пути на ref (новые первыми) + флаг «упёрлись в потолок»."""
    if index is not None:
        shas = index.blobs(rel_path)
        capped = len(shas) > _HISTORY_PROBE_CAP
        head = shas[:_HISTORY_PROBE_CAP]
        by_sha = batch_blob_texts(root, head)
        return [by_sha[s] for s in head if s in by_sha], capped
    rc, out = _git(root, ["rev-list", ref, "--", rel_path])
    if rc != 0:
        raise Unmeasured(f"`git rev-list {ref} -- {rel_path}` вернул код {rc}")
    commits = out.split()
    capped = len(commits) > _HISTORY_PROBE_CAP
    texts = []
    for commit in commits[:_HISTORY_PROBE_CAP]:
        rc, text = _git(root, ["show", f"{commit}:{rel_path}"])
        if rc == 0:
            texts.append(text)
    return texts, capped


def read_origin_card(root: Path, ref: str, rel_path: str, text: str | None = None):
    """Карточка в версии ref — тем же единственным парсером, что и файл на диске.

    `text` — уже добытое содержимое (см. `batch_blob_texts`): снимок каталога уже знает blob
    каждой карточки, и спрашивать его вторым процессом `git show` не за чем.
    """
    if text is None:
        rc, out = _git(root, ["show", f"{ref}:{rel_path}"])
        if rc != 0:
            raise Unmeasured(f"`git show {ref}:{rel_path}` вернул код {rc}")
        text = out
    return load_card_text(text, Path(rel_path).name)


def analyze(tracker_dir: Path | None = None, ref: str = DEFAULT_REF) -> Report:
    """Сверить трекер рабочего дерева с ref. Любая неизмеримость — Unmeasured, не «ок»."""
    tracker_dir = Path(tracker_dir) if tracker_dir is not None else Path(TRACKER_DIR)
    root = repo_root_of(tracker_dir)
    try:
        tracker_rel = tracker_dir.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise Unmeasured(f"каталог трекера вне своего репозитория: {tracker_dir}") from exc

    rc, sha_out = _git(root, ["rev-parse", ref])
    ref_sha = sha_out.strip() if rc == 0 else ""

    # ОСЬ ИСТОРИИ задаётся клону, СПОСОБНОМУ ответить, и выбор ПЕЧАТАЕТСЯ (ADR-918).
    # Сторона «дерево» остаётся у `root` всегда: карточки лежат именно там. Сторона
    # «история» — у первого полного клона объявленного порядка, и её недоступность
    # есть ТРЕТИЙ исход, а не молчаливое доверие любому графу (инв. #17).
    try:
        hist_root, hist_rejected = pick_history_repo(root, ref_sha)
        hist_state, hist_detail = HISTORY_MEASURED, ""
    except Unmeasured as exc:
        hist_root, hist_rejected = root, ()
        hist_state, hist_detail = HISTORY_UNMEASURED, str(exc)

    origin = origin_snapshot(root, ref, tracker_rel)
    tree = tree_snapshot(tracker_dir)
    report = Report(ref=ref, ref_sha=ref_sha, tracker_dir=str(tracker_dir),
                    tree_count=len(tree), origin_count=len(origin),
                    history_repo=str(hist_root) if hist_state == HISTORY_MEASURED else "",
                    history_state=hist_state, history_detail=hist_detail,
                    history_rejected=hist_rejected)

    # Один обход истории каталога на всю сверку вместо `rev-list` на каждую карточку, и один
    # `cat-file --batch` на все тексты origin вместо `git show` на каждую находку. Вердикты от
    # этого не меняются — меняется число процессов git (замер #454: 1041 → единицы).
    # История спрашивается у НЕИЗМЕНЯЕМОГО sha, а НЕ по имени ссылки (ADR-1112 п. 4):
    # выбранный клон — не обязательно тот, в котором живут карточки, и его
    # `origin/main` может смотреть на ДРУГОЙ коммит. Спроси по имени — и ответ был бы
    # о чужом `main`, причём так же уверенно. Имя `ref` остаётся только в прозе находок.
    index = (HistoryIndex.build(hist_root, ref_sha, tracker_rel)
             if hist_state == HISTORY_MEASURED else None)
    origin_texts = batch_blob_texts(root, origin.values())

    for card_id in sorted(set(tree) | set(origin)):
        rel_path = f"{tracker_rel}/{card_id}.md"
        in_tree, in_origin = card_id in tree, card_id in origin

        if in_origin and not in_tree:
            card = read_origin_card(root, ref, rel_path, origin_texts.get(origin[card_id]))
            report.findings.append(Finding(
                kind=KIND_HIDDEN, card_id=card_id,
                detail=f"есть на {ref}, в дереве файла нет — задание невидимо этому дереву",
                origin_status=card.status, tracker_type=card.tracker_type))
            continue

        path, tree_sha = tree[card_id]
        tree_text = path.read_text(encoding="utf-8")
        tree_card = load_card_text(tree_text, path.name)

        if not in_origin:
            if hist_state != HISTORY_MEASURED:
                # «Удалена на ref» и «не доставлена» делит ровно история пути. Она НЕ
                # измерена ⇒ класс остаётся консервативным, но претензия на измерение
                # снимается: иначе «пусто за границей усечения» читалось бы как
                # доказанное «пути на ref не было никогда».
                report.findings.append(Finding(
                    kind=KIND_UNDELIVERED, card_id=card_id,
                    detail=(f"есть в дереве, на {ref} нет; УДАЛЯЛАСЬ ли она там когда-либо "
                            f"— НЕ ИЗМЕРЕНО: {hist_detail}"),
                    tree_status=tree_card.status, tracker_type=tree_card.tracker_type,
                    history=HISTORY_UNMEASURED, history_detail=hist_detail))
                continue
            history = historical_blobs(hist_root, rel_path, ref_sha, index)
            if history:
                report.findings.append(Finding(
                    kind=KIND_DELETED, card_id=card_id,
                    detail=f"в дереве есть, на {ref} УДАЛЕНА (путь в истории ref жил)",
                    tree_status=tree_card.status, tracker_type=tree_card.tracker_type,
                    history=HISTORY_MEASURED))
            else:
                report.findings.append(Finding(
                    kind=KIND_UNDELIVERED, card_id=card_id,
                    detail=f"есть в дереве, на {ref} нет — карточка не доставлена",
                    tree_status=tree_card.status, tracker_type=tree_card.tracker_type,
                    history=HISTORY_MEASURED))
            continue

        if tree_sha == origin[card_id]:
            continue  # совпадает байт-в-байт — не находка

        origin_card = read_origin_card(root, ref, rel_path, origin_texts.get(origin[card_id]))
        # Память копий меряется и у `stale`, и у `diverged`: класс говорит, ОТСТАЁТ ли
        # копия дерева, и молчит о том, СКОЛЬКО записей цикла при этом не хватает
        # читателю прод-дерева. Второй из двух найденных 13.10 тетрадей — именно `stale`.
        mem = record_memory(tree_text, origin_texts.get(origin[card_id]), ref)
        if hist_state != HISTORY_MEASURED:
            # `stale` и `diverged` делит РОВНО история пути, и она НЕ измерена. Класс
            # остаётся консервативным (`diverged` зовёт на ручную сверку, а не объявляет
            # ref авторитетным), но прежняя проза утверждала «содержимого дерева НЕТ в
            # истории» — измерение, которого не было. Теперь исход НАЗВАН полем.
            report.findings.append(Finding(
                kind=KIND_DIVERGED, card_id=card_id,
                detail=(f"копии различаются; ОТСТАЁТ ли копия дерева от {ref} — НЕ ИЗМЕРЕНО: "
                        f"{hist_detail}. Судить нельзя, нужна ручная сверка"),
                tree_status=tree_card.status, origin_status=origin_card.status,
                tracker_type=origin_card.tracker_type,
                memory=mem.verdict, memory_detail=mem.detail,
                memory_missing_tree=mem.missing_tree,
                memory_missing_origin=mem.missing_origin,
                history=HISTORY_UNMEASURED, history_detail=hist_detail))
            continue
        proven, why = _proven_behind(hist_root, rel_path, ref_sha, path, tree_sha, index,
                                     ref_label=ref)
        if proven:
            report.findings.append(Finding(
                kind=KIND_STALE, card_id=card_id, detail=why,
                tree_status=tree_card.status, origin_status=origin_card.status,
                tracker_type=origin_card.tracker_type,
                memory=mem.verdict, memory_detail=mem.detail,
                memory_missing_tree=mem.missing_tree,
                memory_missing_origin=mem.missing_origin,
                history=HISTORY_MEASURED))
        else:
            # Тексты обеих копий уже в руках — порядок отметок меряется ЗДЕСЬ, без
            # второго прохода git. Цена сторожа однажды уже выключила сторожа (#454:
            # доска гоняла сверку с `--no-origin-check`, потому что та стоила 84 с),
            # и платить процессом на карточку ради этой строки нельзя.
            got = combined_order_axes(
                tree_text, origin_texts.get(origin[card_id]) or "",
                tree_card.status, origin_card.status)
            report.findings.append(Finding(
                kind=KIND_DIVERGED, card_id=card_id, detail=why,
                tree_status=tree_card.status, origin_status=origin_card.status,
                tracker_type=origin_card.tracker_type,
                order=got.verdict, order_detail=got.detail,
                order_basis=got.basis, order_mark=got.mark, order_trail=got.trail,
                memory=mem.verdict, memory_detail=mem.detail,
                memory_missing_tree=mem.missing_tree,
                memory_missing_origin=mem.missing_origin,
                history=HISTORY_MEASURED))
    return report


def _proven_behind(hist_root: Path, rel_path: str, ref: str, path: Path,
                   tree_sha: str, index: "HistoryIndex | None" = None,
                   *, ref_label: str | None = None) -> tuple[bool, str]:
    """Доказано ли, что копия дерева — ПРЕЖНЯЯ версия этого же пути на ref.

    Две ступени, обе доказательные, ни одна не «похоже старее»:
    1) сырой blob дерева найден среди версий пути на ref;
    2) он же найден ПОСЛЕ снятия сессионных полей захвата с обеих сторон.

    Не доказано — так и говорим (`diverged`), а не выбираем сторону молча.

    `hist_root` — клон, чью ИСТОРИЮ спрашивают, и он НЕ обязан совпадать с деревом
    карточек: выбирает его :func:`pick_history_repo`, потому что на усечённом графе
    обе ступени возвращают меньше версий кодом 0 и без предупреждения (ADR-918).
    Сторона «дерево» приходит отдельным параметром `path` и берётся с диска.

    `ref` — то, ЧТО СПРАШИВАЮТ (в `analyze` это неизменяемый sha, ADR-1112 п. 4);
    `ref_label` — то, ЧТО ПЕЧАТАЮТ читателю. Разделены намеренно: человеку нужно имя
    `origin/main`, а графу нельзя задавать имя, которое у выбранного клона смотрит на
    другой коммит. Не назван ⇒ печатается сам `ref`, и прежние вызывающие не меняются.
    """
    shown = ref_label or ref
    if tree_sha in historical_blobs(hist_root, rel_path, ref, index):
        return True, (f"содержимое дерева найдено в истории {shown} для этого пути ⇒ дерево "
                      f"строго ОТСТАЁТ, авторитетен {shown}")
    texts, capped = historical_texts(hist_root, rel_path, ref, index)
    tree_norm = strip_claim_keys(path.read_text(encoding="utf-8"))
    for text in texts:
        if strip_claim_keys(text) == tree_norm:
            return True, (f"содержимое дерева совпало с версией из истории {shown} С ТОЧНОСТЬЮ ДО "
                          f"полей захвата ({', '.join(_CLAIM_KEYS)}) ⇒ дерево строго ОТСТАЁТ, "
                          f"а отличие — сессионная пометка, не содержание карточки")
    tail = (f"; просмотрены только {_HISTORY_PROBE_CAP} последних версий пути — потолок зонда, "
            f"глубже НЕ измерено") if capped else ""
    return False, (f"содержимого дерева НЕТ в истории {shown} даже без полей захвата ⇒ у дерева "
                   f"своя правка; кто новее — не измерено, нужна ручная сверка{tail}")


_KIND_TITLE = {
    KIND_STALE: "УСТАРЕЛИ в дереве (origin строго новее — очередь показывает вчерашний день)",
    KIND_HIDDEN: "НЕВИДИМЫ этому дереву (есть на origin, файла нет)",
    KIND_UNDELIVERED: "НЕ ДОСТАВЛЕНЫ (есть в дереве, на origin нет)",
    KIND_DIVERGED: "РАЗОШЛИСЬ (у дерева своя правка — судить нельзя, сверять руками)",
    KIND_DELETED: "УДАЛЕНЫ на origin (в дереве ещё лежат)",
}


def format_report(report: Report) -> str:
    head = (f"Сверка трекера с {report.ref} ({report.ref_sha[:9] or '?'}); "
            f"карточек в дереве: {report.tree_count}, на {report.ref}: {report.origin_count}; "
            f"каталог: {report.tracker_dir}")
    head += "\n" + "\n".join(_history_axis_lines(report))
    if not report.findings:
        return head + "\n✅ расхождений нет."
    lines = [head]
    for kind in (KIND_STALE, KIND_HIDDEN, KIND_UNDELIVERED, KIND_DIVERGED, KIND_DELETED):
        group = report.of_kind(kind)
        if not group:
            continue
        lines.append(f"\n⚠️  {_KIND_TITLE[kind]} ({len(group)}):")
        for f in group:
            status = ""
            if f.tree_status or f.origin_status:
                status = f" [дерево: {f.tree_status or '—'} · {report.ref}: {f.origin_status or '—'}]"
            lines.append(f"  - {f.card_id}{status}")
            lines.append(f"      {f.detail}")
            if f.memory in MEMORY_FINDINGS:
                lines.append(f"      🧠 {f.memory_detail}")
    lines.extend(_memory_section(report))
    lines.append("\nЭто находки, а не декорация: очередь этого дерева отвечает не на тот вопрос.")
    return "\n".join(lines)


def _history_axis_lines(report: Report) -> list[str]:
    """КОМУ задан вопрос об истории — печатается ВСЕГДА, в том числе при успехе.

    Печатать только отказ значило бы, что в обычном прогоне читатель не узнаёт,
    о чьём `main` ему ответили; а «сверено с историей origin» на усечённом клоне
    читается как измеренное, будучи ответом о 42 % версий (замер #1437).
    Отвергнутые кандидаты называются ПОИМЁННО с причиной — иначе подстановка
    второго клона была бы молчаливой (§ поправка #1031).
    """
    out: list[str] = []
    if report.history_state == HISTORY_MEASURED:
        out.append(f"история путей спрошена у клона {report.history_repo} "
                   f"(ВЫБОР НАПЕЧАТАН, не угадан; вершина {report.ref_sha[:9] or '?'})")
    else:
        out.append(f"❓ ОСЬ ИСТОРИИ НЕ ИЗМЕРЕНА — {report.history_detail or 'причина не названа'}")
        out.append("   классы `stale`/`deleted_on_origin` этой сверкой НЕ выносятся: "
                   "пусто за границей усечения неотличимо от «пути на ref не было»")
    for repo, why in report.history_rejected:
        out.append(f"   [отвергнут] {repo} — {why}")
    return out


def _memory_section(report: Report) -> list[str]:
    """Отдельный раздел про ПАМЯТЬ копий — чтобы тетрадь не утонула в общем списке.

    Почему отдельно, а не только строкой внутри класса: находка про память — две
    позиции на двести, и в списке `РАЗОШЛИСЬ` из 185 карточек её не видно (урок
    #243 — сторожа глохнут шумом). Перепись печатается ВСЕГДА, в том числе когда
    тетрадей среди находок нет: по ней читатель отличает «память цела» от
    «мерить было нечем».
    """
    tally = report.memory_tally()
    if not tally:
        return []
    out = ["", ("🧠 ПАМЯТЬ копий (записи цикла — мера взята у двери доставки "
                "`push_to_github.CYCLE_RECORD_RE`):")]
    order = (MEMORY_TREE_POORER, MEMORY_ORIGIN_POORER, MEMORY_FORKED,
             MEMORY_EQUAL, MEMORY_NOT_A_NOTEBOOK, MEMORY_UNMEASURED)
    out.append("   " + " · ".join(f"{k} {tally[k]}" for k in order if k in tally))
    for f in report.memory_findings:
        out.append(f"   - {f.card_id}: {f.memory_detail}")
    if not report.memory_findings:
        out.append("   ✅ ни у одной тетради циклов память копий не разошлась")
    out.append("   «кто новее» и «у кого записей больше» — РАЗНЫЕ вопросы: 08.10 копия, "
               "бывшая новее по отметке, была беднее на 56 записей (ADR-714).")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tracker-dir", default=None,
                    help="каталог трекера (по умолчанию — трекер дерева этой копии скрипта)")
    ap.add_argument("--ref", default=DEFAULT_REF, help=f"с чем сверять (по умолчанию {DEFAULT_REF})")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    args = ap.parse_args(argv)

    try:
        report = analyze(args.tracker_dir, args.ref)
    except Unmeasured as exc:
        if args.json:
            print(json.dumps({"verdict": "unmeasured", "reason": str(exc)}, ensure_ascii=False))
        else:
            print(f"❓ НЕ ИЗМЕРЕНО — {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_report(report))
    if report.history_state != HISTORY_MEASURED:
        # Отчёт ПЕЧАТАЕТСЯ целиком (ни одна находка не теряется), но код возврата
        # говорит «НЕ ИЗМЕРЕНО»: классы этого сторожа делит именно история, и читатель,
        # принявший код 1 за «вот находки», прочёл бы выдуманные усечением классы.
        return 2
    return 1 if report.findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
