"""Разбор входящих — отдельно от исполнения (ADR-154 §3). Детерминированный отчёт, БЕЗ правки карточек.

Замер 27.10 (origin/main): inbox-карточек `new` — 311, из них без приоритета 270 (в замере ADR-154
было 85). Разбор `new` (тип · готовность к исполнению · дубли) жил шагом 1 протокола СЕССИИ и
проигрывал исполнению тот же слот — разбирать было некому. Здесь разбор — дешёвый детерминированный
шаг ДО сессии в том же часовом цикле: он ничего не пишет в карточки (массовая правка трекера при
конкурентных писателях запрещена), а кладёт отчёт `data/inbox_triage.json` и одну строку сводки.

Что считает:
* ``kind`` — РОД ЗАПИСИ, объявленный ключом ``intake_kind`` (словарь :data:`KINDS_RU`), иначе
  ``UNKNOWN`` — «род НЕ ОБЪЯВЛЕН», то есть не измерено, а не «карточка неправильная» (инв. #17);
* ``ready`` — у карточки объявлена проверка результата (`acceptance_probe` или «проба: …» в тексте) —
  её можно брать в исполнение; без проверки работа не начинается (правило приёмки);
* ``dup_groups`` — карточки с одинаковым нормализованным заголовком (кандидаты в дубли — решает
  человек или сессия, отчёт ничего не сливает);
* ``age_days`` — от `created`/`submitted_at`; нет даты ⇒ ``None`` (не измерено), не ноль.

Почему отчёт НАЗЫВАЕТ дерево, в котором мерил (ADR-914, замер цикла #1027). Шаг цикла зовут
с ``--tracker-dir`` ПРОД-дерева (``scripts/agent_orchestrator.sh``, ``REPO_ROOT`` — константа), а
прод-копия трекера дрейфует от ``origin`` по построению: пуши идут в origin через API, минуя
индекс. Замер 04.11: inbox-карточек на ``origin/main`` **881**, в прод-дереве **349** (541 в проде
НЕТ вовсе); ``new`` — **342** против **40**. Строка сводки печатала «new 40, род записи НЕ ОБЪЯВЛЕН
4» и читалась как утверждение О ПРОЕКТЕ. Хуже: все ЧЕТЫРЕ названных карточки род ОБЪЯВЛЯЮТ
(``intake_kind: task``) — на ``origin/main``; прод-копии застали их до объявления. То есть находка
была свойством ДЕРЕВА ЧТЕНИЯ, а не производителя карточек, и опровергала собственный заказ
(G904 п. 8: «поле не пишет ПРОИЗВОДИТЕЛЬ»).

Отчёт поэтому несёт ``tracker`` — путь, в котором мерено, и ``cards_total`` (все ``inbox-*`` любого
статуса) рядом с ``new_total``: знаменатель обязан быть виден, иначе доля «объявлен / не объявлен»
говорит о подмножестве, не называя его. Третий исход различим (инв. #17): каталога нет ⇒
``cards_total = None`` и ``tracker_unmeasured`` с причиной, а не ноль. Дерево это делает ВИДИМЫМ, а
не верным: указать шаг на worktree от ``origin/main`` — отдельное решение с ценой (своё дерево на
каждый цикл), и здесь оно не принимается.

Почему у рода ОДИН ключ и ни одного запасного (ADR-873, замер #990/#991). Строка читалась
``fm.get("intake_kind") or fm.get("type") or "UNKNOWN"``, и запасной ключ отвечал НЕ НА ТОТ
вопрос: ``type`` верхним уровнем несут 43 карточки из 1534, и все 43 значения — ТРЕКЕРНЫЙ тип
(`inbox` · `agent-task` · `owner-decision`), а ось называется «род записи: задача · идея ·
замечание · непонятно». На origin/main из 328 карточек `new` четыре получали таким путём род
`inbox` — род, которого у них никто не объявлял. Подставленный род хуже отсутствующего: он
неотличим от объявленного, и «не измерено» молча становится «измерено».
# LLM_FORBIDDEN
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

SCHEMA = "inbox-triage/4"  # /4 — ось origin несёт РОД·приоритет·готовность (ADR-1231)

#: Словарь рода записи — ОДИН на всю систему и живёт ЗДЕСЬ, у читателя оси.
#: Писатели (`telegram/inbox_intake.py`, `studio_os/mission_intake.py`) берут свои меню
#: ПОДМНОЖЕСТВОМ отсюда, а не собственной копией: до ADR-873 копий было три, и расходились
#: они ровно на третьем исходе — у писателей был `note`, у читателя (докстринг) «непонятно»,
#: и объявить «непонятно» не мог никто.
KINDS_RU = {"task": "задача", "idea": "идея", "note": "замечание", "unclear": "непонятно"}
KINDS = tuple(KINDS_RU)

#: Род НЕ ОБЪЯВЛЕН. Это третий исход (инв. #17), а не род и не ошибка карточки.
KIND_UNDECLARED = "UNKNOWN"
#: Род объявлен значением ВНЕ словаря: тоже не род — но и не «не объявлен», поэтому у него
#: свой счётчик. Писатель такое значение не пропускает; попасть оно может только правкой руками.
KIND_INVALID = "INVALID"
#: Ось «а что на origin» — ТРИ исхода, и каждый своё слово (инв. #17).
#: ``NOT_ASKED`` отличим от обоих остальных НАМЕРЕННО: библиотечный ``triage()`` ось не
#: задаёт по умолчанию (она стои́т git-вызовов и делает ответ зависимым от хоста), а шаг
#: цикла задаёт её всегда. «Не спрашивали» и «спросили, расхождений нет» — разные
#: утверждения, и слить их значило бы выдать тишину за измеренный ноль.
ORIGIN_NOT_ASKED = "not_asked"
ORIGIN_MEASURED = "measured"
ORIGIN_UNMEASURED = "unmeasured"
ORIGIN_VERDICTS = (ORIGIN_NOT_ASKED, ORIGIN_MEASURED, ORIGIN_UNMEASURED)

#: Поля оси, считающие РОД · приоритет · готовность на населении ref (ADR-1231).
#: Объявлены ОДНИМ перечнем, чтобы «не измерено» у них не разъехалось с «не измерено»
#: у счётных полей: ноль здесь означал бы «на ref род объявлен у всех», то есть ответ,
#: ПРОТИВОПОЛОЖНЫЙ наблюдению (инв. #17).
ORIGIN_AXES_FIELDS = ("origin_new_rows", "origin_kind_counts", "origin_kind_declared",
                      "origin_kind_invalid", "origin_kind_unknown",
                      "origin_no_priority", "origin_ready", "origin_row_reader_spat")
ORIGIN_AXES_UNMEASURED = {f: None for f in ORIGIN_AXES_FIELDS}

#: Статусы, при которых карточка на origin УЖЕ закрыта. Список свой, а не «всё, что не
#: new»: `in-progress`, `blocked` и `needs-owner` открыты, и считать их закрытыми значило
#: бы прятать живую работу под видом фантома — ошибка в сторону «чисто».
TERMINAL_STATUSES = frozenset({
    "done", "owner-done", "owner-accepted", "ingested", "cancelled", "dropped",
})

#: С чем сверяется ось. Локальная копия ref; ``git fetch`` отсюда не зовётся никогда —
#: это свойство двери `origin_view`, и второй копии плумбинга здесь НЕТ по построению.
ORIGIN_REF = "origin/main"

_PROBE_RE = re.compile(r"(?im)(?:^|[\s(])(?:проба|probe)\s*:\s*`?[A-Za-z0-9_]+")


def _fm(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not text.startswith("---"):
        return out
    end = text.find("\n---", 3)
    for line in text[3:end if end > 0 else len(text)].splitlines():
        if ":" in line and not line.startswith((" ", "\t", "-")):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _norm_title(t: str) -> str:
    t = re.sub(r"[\W_]+", " ", (t or "").lower(), flags=re.U)
    return re.sub(r"\s+", " ", t).strip()


def _date(v: Optional[str]) -> Optional[datetime]:
    if not v:
        return None
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00")[:25])
    except ValueError:
        try:
            d = datetime.strptime(v[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def declared_kind(fm: Dict[str, str]) -> str:
    """Род записи по frontmatter: один из :data:`KINDS`, либо ``UNKNOWN``, либо ``INVALID``.

    Дверь ОДНА — её же зовёт писатель (`queue.set_intake_kind`), чтобы «что считается
    объявленным родом» не разъехалось между тем, кто пишет, и тем, кто считает.
    """
    raw = (fm.get("intake_kind") or "").strip()
    if not raw:
        return KIND_UNDECLARED
    return raw if raw in KINDS_RU else KIND_INVALID


def declared_ready(fm: Dict[str, str], text: str) -> bool:
    """Объявлена ли у карточки проверка результата (поле `acceptance_probe` либо «проба: …»).

    Дверь ОДНА на оба населения — дерево и ref (ADR-1231). Предикат жил строкой внутри
    цикла по дереву, и ось origin своей копии не имела вовсе: написать её второй раз
    значило бы сравнивать два населения ДВУМЯ мерками, а расхождение такой пары
    неотличимо от находки о карточках.
    """
    return bool(fm.get("acceptance_probe") or _PROBE_RE.search(text))


def row_for(card_name: str, text: str, *, now: datetime) -> Optional[Dict]:
    """Строка разбора ОДНОЙ карточки по её тексту. ``None`` ⇒ статус не ``new``.

    **Дверь ОДНА, и это несущая половина ADR-1231.** До него строку собирал цикл по
    ДЕРЕВУ, а ось origin считала только КАРТОЧКИ (`origin_new_total`, невидимые,
    фантомы) — род записи, приоритет и готовность оставались прод-только. Замер 10.12
    (цикл #1396, ref `21e317b68`, дверь производителя):

    | ось | прод-дерево (его читает КАЖДЫЙ цикл) | `origin/main` |
    |---|---|---|
    | `new` | 55 | **444** |
    | род НЕ ОБЪЯВЛЕН | **3** | **392** |
    | без приоритета | 40 | **342** |
    | готовы к исполнению | **0** | **5** |

    Недоучёт рода — **в 130 раз** и в сторону «почти всё разобрано». У готовности
    ошибка идёт в ДРУГУЮ сторону и опаснее: «готовы 0» читается как «брать нечего»,
    и пять объявивших пробу карточек ref не видит никто.

    Статус читается ТЕМ ЖЕ `_fm`, что и остальные поля строки: ось дополнительно
    сверяет своё население с населением двери `origin_view` и СПОР называет вслух
    (`origin_row_reader_spat`), а не выбирает одно из двух чисел молча.
    """
    fm = _fm(text)
    if fm.get("status") != "new":
        return None
    created = _date(fm.get("submitted_at") or fm.get("created"))
    return {"card": card_name, "title": fm.get("title") or Path(card_name).stem,
            "kind": declared_kind(fm),
            "ready": declared_ready(fm, text),
            "priority": fm.get("priority") or None,
            "age_days": round((now - created).total_seconds() / 86400.0, 1)
            if created else None}


def axes_of(rows: List[Dict]) -> Dict:
    """Счётчики РОДА, приоритета и готовности по строкам разбора. Одна свёртка на оба населения.

    Зовётся и для дерева, и для ref (ADR-1231). Вторая копия свёртки разошлась бы с
    первой ровно на третьем исходе — на `UNKNOWN`/`INVALID`, то есть там, где счёт и
    нужен; и тогда «стало лучше» снова нечем было бы поверить.
    """
    kind_counts = {k: sum(r["kind"] == k for r in rows) for k in KINDS}
    return {"new_total": len(rows), "kind_counts": kind_counts,
            "kind_declared": sum(kind_counts.values()),
            "kind_invalid": sum(r["kind"] == KIND_INVALID for r in rows),
            "kind_unknown": sum(r["kind"] == KIND_UNDECLARED for r in rows),
            "no_priority": sum(r["priority"] is None for r in rows),
            "ready": sum(bool(r["ready"]) for r in rows)}


def _tracker_provenance(tracker_dir: Path) -> tuple:
    """ГДЕ мерено и СКОЛЬКО там inbox-карточек ВСЕГО. Три исхода (инв. #17).

    Возвращает ``(путь, cards_total, причина_НЕ_ИЗМЕРЕНО)``. Каталога нет или он не
    читается ⇒ ``cards_total is None`` и причина названа: ноль здесь совпал бы с
    «карточек нет вовсе», то есть выдал бы ненаблюдение за наблюдение.

    Путь отдаётся РАЗРЕШЁННЫМ (``resolve``): шаг зовут относительным путём от
    ``REPO_ROOT``, и без разрешения отчёт назвал бы не то дерево, в котором мерил.
    """
    try:
        d = Path(tracker_dir).resolve()
    except OSError as exc:
        return str(tracker_dir), None, f"путь не разрешается: {exc}"
    if not d.is_dir():
        return str(d), None, "каталога трекера нет"
    try:
        return str(d), sum(1 for _ in d.glob("inbox-*.md")), None
    except OSError as exc:
        return str(d), None, f"каталог не перечисляется: {exc}"


def origin_axis(tracker_dir: Path, rows: List[Dict], *, now: datetime,
                ref: str = ORIGIN_REF) -> Dict:
    """Ось «а что об этих же карточках говорит `origin`». Три исхода, ни одного числа без них.

    **Зачем.** `new N` этого отчёта — утверждение о ТОМ ДЕРЕВЕ, которое дали шагу, а
    прод-копия `nimbalyst-local/tracker/` дрейфует от `origin` по построению: автосинк
    возит `spa_core/`·`scripts/`·`tests/` и очередь не возит никто. ADR-914 сделал ДЕРЕВО
    видимым (`tracker`, `cards_total`) — и этого мало: читатель видит, где мерено, и всё
    равно не знает, НАСКОЛЬКО это мимо. Замер 08.12.2026 (цикл #1375, origin `279dd1b5f`):

    | где мерено | inbox-карточек | `new` | род НЕ ОБЪЯВЛЕН |
    |---|---|---|---|
    | прод-дерево (его читает КАЖДЫЙ цикл) | 370 | **55** | **3** |
    | `origin/main` (worktree на вершине) | 1055 | **442** | **390** |

    **Число неверно в ОБЕ стороны сразу, и это главное.** Прежняя карточка (ADR-851)
    назвала одну: занижение. Вторая половина опаснее, потому что ошибается в сторону
    РАБОТЫ: из 55 строк, которые отчёт зовёт `new`, на `origin` **16** уже `done` —
    сессия, взявшая такую, делает сделанное. Ровно это и случилось #1354→#1355.

    **Дверь ОДНА и чужая** — `spa_core.owner_queue.origin_view`: `repo_root_of`,
    `ref_sha`, `snapshot`, `read_cards`. Своего `git` здесь нет ни одного вызова, и
    разбор карточки тоже не свой (`origin_view.read_cards` → `queue.load_card_text`):
    вторая копия read-through и была бы тем же классом, что находка (карточка, п. 2).
    Здесь живёт только АЛГЕБРА МНОЖЕСТВ над ответом двери, и живёт она здесь потому,
    что оси нужен ЗНАМЕНАТЕЛЬ (`origin_new_total`), которого готовый `hidden_cards`
    вернуть не может по построению: он отдаёт разность, а не население ref.

    Сети ось не касается — `origin_view` не зовёт `fetch` никогда, поэтому ответ дан о
    ТОЙ копии `origin`, что уже лежит локально, и её sha ПЕЧАТАЕТСЯ. Отстала локальная
    копия ref — ответ дан О НЕЙ, и прочитать его как «сверено со свежайшим origin»
    нельзя: sha назван.

    Возвращает поля отчёта. Три исхода (инв. #17):

    * сверка состоялась ⇒ ``origin_axis == ORIGIN_MEASURED`` и ВСЕ числа, включая нули —
      ноль здесь ИЗМЕРЕН и отличим от «не спрашивали»;
    * сверка не выполнилась (не git-репозиторий, ref не разрешается, карточка на ref не
      разобралась) ⇒ ``ORIGIN_UNMEASURED`` и причина СЛОВАМИ, а числа ``None``. Нули
      здесь совпали бы с «дерево видит всё», то есть с противоположным ответом;
    * ось не задавали ⇒ ``ORIGIN_NOT_ASKED`` (зовущий не передал ref), и это тоже не нули.

    Ось НИЧЕГО не правит: ни карточек, ни статусов, ни дерева (массовая правка трекера при
    конкурентных писателях запрещена, а `checkout origin/main -- трекер` стёр бы карточки,
    живущие только в рабочем дереве).
    """
    from spa_core.owner_queue import origin_view

    def unmeasured(why: str) -> Dict:
        return {"origin_axis": ORIGIN_UNMEASURED, "origin_ref": ref,
                "origin_ref_sha": None, "origin_unmeasured": why,
                "origin_cards_total": None, "origin_new_total": None,
                "origin_invisible_total": None, "origin_invisible_new": None,
                "origin_phantom_new": None, "origin_phantom_cards": None,
                **ORIGIN_AXES_UNMEASURED}

    tdir = Path(tracker_dir)
    if not tdir.is_dir():
        return unmeasured(f"каталога очереди нет или это не каталог: {tdir}")
    try:
        root = origin_view.repo_root_of(tdir)
        rel = tdir.resolve().relative_to(root.resolve()).as_posix()
        sha = origin_view.ref_sha(root, ref)
        blobs = origin_view.snapshot(root, ref, rel)
        # ОДИН пакет текстов на ДВА вопроса: статус карточки (дверь `cards_from_texts`)
        # и её frontmatter (дверь `row_for` ниже). Два отдельных чтения были бы двумя
        # процессами git по одним байтам, а между ними ref мог бы сдвинуться.
        texts = origin_view.read_texts(
            root, {cid: b for cid, b in blobs.items() if cid.startswith("inbox-")})
        on_ref = origin_view.cards_from_texts(texts)
    except origin_view.Unmeasured as exc:
        return unmeasured(str(exc))
    except ValueError as exc:
        return unmeasured(f"каталог очереди вне своего репозитория: {exc}")
    except OSError as exc:
        return unmeasured(f"каталог очереди не читается: {exc}")

    try:
        in_tree = {q.stem for q in tdir.glob("*.md")}
    except OSError as exc:
        return unmeasured(f"каталог очереди не перечисляется: {exc}")
    local_new = {r["card"][:-3] if str(r["card"]).endswith(".md") else str(r["card"])
                 for r in rows}
    hidden = [c for c in on_ref if c.card_id not in in_tree]
    phantom = sorted(c.card_id for c in on_ref
                     if c.card_id in local_new and c.status in TERMINAL_STATUSES)
    on_ref_new = sum(c.status == "new" for c in on_ref)

    # РОД · приоритет · готовность НА НАСЕЛЕНИИ REF — теми же дверями, что у дерева
    # (ADR-1231). Без них счётные поля выше отвечали «карточек мимо 703», а соседняя
    # фраза той же строки говорила «род НЕ ОБЪЯВЛЕН 3» о дереве — и читалась как
    # утверждение о проекте.
    ref_rows = [r for r in (row_for(f"{cid}.md", text, now=now)
                            for cid, text in sorted(texts.items())) if r is not None]
    ref_axes = axes_of(ref_rows)
    # Население `new` спрашивают ДВЕ двери — `_fm` (строка разбора) и
    # `queue.load_card_text` (счётные поля). Разойдись они, числа ниже говорили бы о
    # ДРУГОМ населении, чем `origin_new_total`; молчаливый выбор одной из двух и есть
    # тот класс, против которого написана вся ось, поэтому спор НАЗЫВАЕТСЯ.
    spat = None if ref_axes["new_total"] == on_ref_new else (
        f"две двери дали РАЗНОЕ население `new` на ref: строка разбора "
        f"{ref_axes['new_total']}, разбор карточки {on_ref_new} — числа рода, "
        f"приоритета и готовности ниже про ПЕРВОЕ население")
    return {"origin_axis": ORIGIN_MEASURED, "origin_ref": ref, "origin_ref_sha": sha,
            "origin_unmeasured": None,
            "origin_cards_total": len(on_ref),
            "origin_new_total": on_ref_new,
            "origin_invisible_total": len(hidden),
            "origin_invisible_new": sum(c.status == "new" for c in hidden),
            "origin_phantom_new": len(phantom), "origin_phantom_cards": phantom,
            "origin_new_rows": ref_axes["new_total"],
            "origin_kind_counts": ref_axes["kind_counts"],
            "origin_kind_declared": ref_axes["kind_declared"],
            "origin_kind_invalid": ref_axes["kind_invalid"],
            "origin_kind_unknown": ref_axes["kind_unknown"],
            "origin_no_priority": ref_axes["no_priority"],
            "origin_ready": ref_axes["ready"],
            "origin_row_reader_spat": spat}


def triage(tracker_dir: Path, *, now: Optional[datetime] = None,
           origin_ref: Optional[str] = None) -> Dict:
    """Отчёт разбора. ``origin_ref`` — ось «а что на origin»; ``None`` = ось НЕ ЗАДАНА.

    Умолчание «не задана» выбрано НАМЕРЕННО и названо вслух: ось стои́т git-вызовов и
    делает ответ зависимым от того, лежит ли рядом репозиторий, а библиотечный
    ``triage()`` зовут и на одноразовых каталогах, где сверять не с чем. Шаг цикла
    (:func:`main`) задаёт ось ВСЕГДА и печатает свой выбор. «Ось не задавали» при этом
    отличимо от «спросили, расхождений нет»: первое — ``ORIGIN_NOT_ASKED``, второе —
    ``ORIGIN_MEASURED`` с нулями, и нули там ИЗМЕРЕНЫ.
    """
    now = now or datetime.now(timezone.utc)
    rows: List[Dict] = []
    by_title = defaultdict(list)
    tracker, cards_total, tracker_unmeasured = _tracker_provenance(tracker_dir)
    for p in sorted(Path(tracker_dir).glob("inbox-*.md")):
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        # Строка собирается ЕДИНСТВЕННОЙ дверью `row_for` — той же, которой ось
        # считает население ref (ADR-1231). Копия предиката здесь означала бы, что
        # два населения сравниваются двумя мерками.
        row = row_for(p.name, text, now=now)
        if row is None:
            continue
        rows.append(row)
        by_title[_norm_title(row["title"])].append(p.name)
    dups = sorted([sorted(v) for k, v in by_title.items() if k and len(v) > 1], key=len, reverse=True)
    ages = [r["age_days"] for r in rows if r["age_days"] is not None]
    return {"schema": SCHEMA, "generated_at": now.isoformat(),
            # ГДЕ мерено и СКОЛЬКО там карточек всего: без этих двух полей `new_total`
            # читается как утверждение о проекте, а оно про одно дерево (ADR-914).
            "tracker": tracker, "cards_total": cards_total,
            "tracker_unmeasured": tracker_unmeasured,
            # ТРИ исхода оси рода различимы и каждый несёт своё число (инв. #17):
            # объявлен (`kind_counts`) · объявлен значением вне словаря (`kind_invalid`) ·
            # НЕ объявлен (`kind_unknown` — не измерено). Свёртка — та же `axes_of`,
            # которой ось считает ref: одно правило счёта на оба населения.
            **axes_of(rows),
            "age_unmeasured": len(rows) - len(ages), "oldest_days": max(ages) if ages else None,
            "dup_groups": dups, "rows": rows,
            # Ось «а что на origin»: без неё `new_total` читается как утверждение о
            # ПРОЕКТЕ, хотя оно про одно дерево — и мимо в ОБЕ стороны сразу (ADR-1214).
            # С ADR-1231 ось несёт и РОД · приоритет · готовность населения ref.
            **(origin_axis(Path(tracker_dir), rows, now=now, ref=origin_ref) if origin_ref
               else {"origin_axis": ORIGIN_NOT_ASKED, "origin_ref": None,
                     "origin_ref_sha": None, "origin_unmeasured": None,
                     "origin_cards_total": None, "origin_new_total": None,
                     "origin_invisible_total": None, "origin_invisible_new": None,
                     "origin_phantom_new": None, "origin_phantom_cards": None,
                     **ORIGIN_AXES_UNMEASURED})}


def summary_line(rep: Dict) -> str:
    """Одна строка сводки шага 0a.

    Про род записи строка говорит ТРИ числа, а не одно: «тип не объявлен N» читался как N
    недосмотров, тогда как до ADR-873 писателя у оси не было вовсе и N равнялось населению
    по построению — ложная ПОЛНОТА. Объявленный род печатается раскладкой, иначе «стало
    лучше» снова нечем поверить.

    Отчёт без счётчиков рода — ЧЕТВЁРТЫЙ исход строки («НЕ ИЗМЕРЕН»), а не нули: пустота
    вместо отсутствия наблюдения и есть то, что запрещает инв. #17.
    """
    counts = rep.get("kind_counts")
    declared = rep.get("kind_declared")
    unknown = rep.get("kind_unknown")
    if counts is None or declared is None or unknown is None:
        # Отчёт БЕЗ счётчиков рода (старая схема `inbox-triage/1`, обрезанный артефакт) —
        # это «НЕ ИЗМЕРЕНО», а не «объявлен 0». Написать здесь `rep.get(…) or {}` значило бы
        # подставить пустоту вместо отсутствия наблюдения — инв. #17 наизнанку в строке,
        # написанной ПРОТИВ этого же дефекта (сторож `test_absent_observation_ratchet`
        # поймал её на первом же прогоне, #991).
        kind = "род записи: НЕ ИЗМЕРЕН (отчёт не несёт счётчиков рода)"
    else:
        shown = ", ".join(f"{KINDS_RU[k]} {counts[k]}" for k in KINDS if counts.get(k))
        kind = (f"род записи: объявлен {declared}"
                + (f" ({shown})" if shown else "")
                + f", НЕ ОБЪЯВЛЕН {unknown}")
        if rep.get("kind_invalid"):
            kind += f", вне словаря {rep['kind_invalid']}"
    return (f"РАЗБОР ВХОДЯЩИХ (детерминированный, до сессии): new {rep['new_total']}, готовы к исполнению "
            f"(объявлена проверка) {rep['ready']}, без приоритета {rep['no_priority']}, {kind}"
            f", групп-кандидатов в дубли {len(rep['dup_groups'])}; {tracker_line(rep)}"
            f" {origin_line(rep)}"
            f" отчёт data/inbox_triage.json. ")


def origin_line(rep: Dict) -> str:
    """ОДНА фраза про ось origin. ЧЕТЫРЕ исхода, и ни одного числа без своего исхода.

    Фраза несёт ОБА числа (карточка, п. 3): локальное `new` уже напечатано строкой выше,
    поэтому здесь печатается то, чего локальному числу НЕ ВИДНО — сколько открытых
    карточек ref отсутствует в дереве и сколько «новых» строк на ref уже закрыты. Одно
    число без второго и есть тот дефект, ради которого ось написана: читатель снова
    увидел бы одну величину и принял её за полную.

    Отчёт без поля оси (старая схема `inbox-triage/2`, обрезанный артефакт) — это «ось НЕ
    СПРАШИВАЛИ», а не нули: подставить здесь ноль значило бы сказать «дерево видит всё»,
    то есть ответ, ПРОТИВОПОЛОЖНЫЙ наблюдению (тот же урок, что у `tracker_line`).
    """
    verdict = rep.get("origin_axis")
    if verdict is None:
        return "ось origin НЕ СПРАШИВАЛИ (отчёт старой схемы);"
    if verdict == ORIGIN_NOT_ASKED:
        return "ось origin НЕ ЗАДАНА (ref не передан) — число выше только об этом дереве;"
    if verdict == ORIGIN_UNMEASURED:
        why = rep.get("origin_unmeasured") or "причина не названа"
        return f"ось origin НЕ ИЗМЕРЕНА ({why}) — это не «расхождений нет»;"
    if verdict != ORIGIN_MEASURED:
        return f"ось origin: исход {verdict!r} вне словаря {list(ORIGIN_VERDICTS)};"
    inv_new = rep.get("origin_invisible_new")
    inv_all = rep.get("origin_invisible_total")
    phantom = rep.get("origin_phantom_new")
    on_ref = rep.get("origin_new_total")
    if inv_new is None or inv_all is None or phantom is None or on_ref is None:
        # Исход говорит «измерено», а числа нет ни одного — это не ноль, а СПОР отчёта
        # с самим собой, и называть его надо вслух (инв. #17).
        return ("ось origin объявлена ИЗМЕРЕННОЙ, а числа отчёт не несёт — "
                "это СПОР отчёта с собой, не ноль;")
    sha = (rep.get("origin_ref_sha") or "")[:9] or "sha НЕ НАЗВАН"
    ref = rep.get("origin_ref") or "ref НЕ НАЗВАН"
    if not inv_all and not phantom:
        return (f"ось origin ИЗМЕРЕНА и РАВНА ({ref} {sha}): невидимых дереву 0, "
                f"фантомных «new» 0, на ref `new` {on_ref} — ноль здесь ИЗМЕРЕН;"
                f" {origin_axes_phrase(rep)}")
    return (f"ось origin ИЗМЕРЕНА ({ref} {sha}) и число выше мимо в ОБЕ стороны: "
            f"на ref `new` {on_ref}, дереву НЕ ВИДНО {inv_all} карточ(ка/ки/ек) ref "
            f"(из них открытых {inv_new}), а из показанных «new» на ref уже закрыты "
            f"{phantom}; {origin_axes_phrase(rep)}")


def origin_axes_phrase(rep: Dict) -> str:
    """ОДНА фраза про РОД · приоритет · готовность НА REF (ADR-1231). Исходы различимы.

    **Зачем отдельная фраза.** Счётные поля оси (ADR-1214) отвечали «карточек мимо
    703», а соседняя фраза той же строки говорила «род записи: НЕ ОБЪЯВЛЕН 3» — и это
    число про ДЕРЕВО читалось как утверждение о проекте. Замер 10.12 (цикл #1396, ref
    `21e317b68`): род НЕ ОБЪЯВЛЕН в дереве **3**, на ref **392** — недоучёт в **130
    раз** в сторону «почти всё разобрано»; без приоритета **40** против **342**;
    готовых **0** против **5**, и у готовности ошибка идёт в ДРУГУЮ сторону — «брать
    нечего» при пяти объявивших пробу карточках ref.

    Исходы (инв. #17): отчёт схемы ≤3 поля не несёт вовсе ⇒ «НЕ ИЗМЕРЕНЫ» с причиной
    (ноль сказал бы «на ref род объявлен у всех» — ответ ПРОТИВОПОЛОЖНЫЙ наблюдению) ·
    поля есть ⇒ числа, и рядом ДРЕВЕСНОЕ число, иначе «392» не с чем сравнить ·
    две двери разошлись в населении `new` ⇒ СПОР назван вслух, а не замазан.
    """
    unknown = rep.get("origin_kind_unknown")
    no_prio = rep.get("origin_no_priority")
    ready = rep.get("origin_ready")
    rows = rep.get("origin_new_rows")
    if unknown is None or no_prio is None or ready is None or rows is None:
        return ("РОД · приоритет · готовность на ref НЕ ИЗМЕРЕНЫ (отчёт схемы без этих "
                "полей) — это не нули;")
    spat = rep.get("origin_row_reader_spat")
    tail = f" ⚠️ {spat};" if spat else ";"
    return (f"а РОД · приоритет · готовность на ref (население `new` {rows}) тоже мимо: "
            f"род НЕ ОБЪЯВЛЕН {unknown} против {rep.get('kind_unknown')} в дереве, "
            f"без приоритета {no_prio} против {rep.get('no_priority')}, готовы к "
            f"исполнению {ready} против {rep.get('ready')}{tail}")


def tracker_line(rep: Dict) -> str:
    """ОДНА фраза о том, ГДЕ мерено и каков знаменатель. Четыре исхода различимы.

    Отчёт старой схемы поля не несёт вовсе — тогда это «дерево НЕ НАЗВАНО», а не
    подстановка прод-пути: подставить известный ответ значило бы утверждать о дереве,
    которого замер не видел (инв. #17, тот же урок, что у `summary_line` выше).
    """
    if "tracker" not in rep:
        return "дерево замера НЕ НАЗВАНО (отчёт старой схемы);"
    why = rep.get("tracker_unmeasured")
    if why:
        return f"мерено в {rep['tracker']}, карточек ВСЕГО НЕ ИЗМЕРЕНО ({why});"
    total = rep.get("cards_total")
    if total is None:
        return f"мерено в {rep['tracker']}, карточек ВСЕГО НЕ ИЗМЕРЕНО (причина не названа);"
    return (f"мерено в {rep['tracker']} — inbox-карточек там ВСЕГО {total}, "
            f"и это утверждение ОБ ЭТОМ дереве, не о проекте;")


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Разбор входящих: отчёт без правки карточек")
    ap.add_argument("--tracker-dir", required=True)
    ap.add_argument("--out", required=True)
    # Ось origin — ВХОД шага, а не окружение, и её ОТКЛЮЧЕНИЕ печатается: шаг цикла
    # спрашивает её всегда, а дерево без репозитория (песочница, чистая установка)
    # получает честное «НЕ ИЗМЕРЕНО» с причиной, а не нули.
    ap.add_argument("--ref", default=ORIGIN_REF,
                    help=f"с чем сверять ось origin (умолчание {ORIGIN_REF}); "
                         f"локальная копия ref, git fetch не зовётся")
    ap.add_argument("--no-origin", action="store_true",
                    help="не спрашивать ось origin вовсе (исход `not_asked`, не нули)")
    a = ap.parse_args(argv)
    from spa_core.utils.atomic import atomic_save
    try:
        rep = triage(Path(a.tracker_dir), origin_ref=None if a.no_origin else a.ref)
        atomic_save(rep, a.out)
    except Exception as exc:  # noqa: BLE001 — отчёт не смеет уронить цикл; говорит вслух
        print(f"РАЗБОР ВХОДЯЩИХ НЕ ИЗМЕРЕН ({type(exc).__name__}: {exc}). ", end="")
        return 2
    print(summary_line(rep), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
