#!/usr/bin/env python3
"""Совместимость с СУЩЕСТВУЮЩЕЙ Risk Policy: двигались ли её границы и ОБЪЯВЛЕНО ли движение.

Критерий §50 приказа владельца «Portfolio CIO»
(`inbox-task-portfolio-cio-dynamic-capital-alloc`) — дословно **«Сохранена
совместимость с существующей Risk Policy.»** До цикла #1285 мерки у него не
было: сводка `scripts/cio_dod_rollup.py` печатала «пробы нет / мерки нет», то
есть вердикт было взять неоткуда.

Чего ждёт владелец — сказано в ДВУХ §-ах, и каждый просит своего
------------------------------------------------------------------------------
* **§48 «Изменения Risk Policy»**: «Если investigation покажет, что существующая
  Risk Policy блокирует разумную работу allocator: **не ослаблять policy
  молча**. Сформировать отдельный proposal: CURRENT RULE · WHY IT EXISTS · WHAT
  IT BLOCKS · ECONOMIC IMPACT · PROPOSED CHANGE · NEW RISK · MITIGATION · OWNER
  DECISION REQUIRED. Без owner approval не менять существенные risk boundaries.»
* **§16 `Risk`**: использовать СУЩЕСТВУЮЩУЮ каноническую политику, «не
  создавать альтернативную».

«Совместимость сохранена» поэтому НЕ равно «границы не двигались»: §48 прямо
разрешает их сдвинуть — но только ОБЪЯВЛЕННО. Мера судит ДИСЦИПЛИНУ движения, а
не его отсутствие.

Чем этот прибор НЕ является (замер ширины, цикл #1285)
------------------------------------------------------------------------------
Рядом живёт `spa_core/analytics/risk_constraint_census.py` (§16, ADR-953): он
спрашивает про ДЕВЯТЬ ограничений §16 — объявлен ли потолок в `RiskConfig`,
доезжает ли он до `check_new_position`, чей субъект его связывает. Объявить его
мерой ЭТОГО критерия было бы ложным усилением (ADR-1070): «все девять потолков
разведены» и «политику не ослабили молча» — РАЗНЫЕ утверждения. Полнота
проводки ничего не говорит о том, сдвинули ли границу и объявили ли сдвиг.

Четыре оси, и ни одна не выводится из другой
------------------------------------------------------------------------------
1. **ВЕРСИЯ** — канонический `RiskConfig.version` равен тому, что пинует
   инвариант #1 (`v1.0` весь paper-период). Спрашивается у dataclass'а.
2. **ГРАНИЦЫ ВО ВРЕМЕНИ** — значение КАЖДОЙ числовой границы в момент, когда
   приказ был дан, против значения сегодня. Вопрос историчен, поэтому упирается
   в глубину клона: усечённый клон — ТРЕТИЙ ИСХОД, а не ответ (§ поправка
   ADR-918 в `.claude/rules/deployment.md`). Клон выбирается ОБЪЯВЛЕННЫМ
   порядком дверью `pick_lineage_repo`, и выбор ПЕЧАТАЕТСЯ.
3. **ОБЪЯВЛЕНИЕ ДВИЖЕНИЯ** — у сдвинувшейся границы спрашивается, названо ли
   движение (а) собственным `changelog` канона и (б) proposal'ом в форме §48
   (восемь полей владельца + его решение). Сдвинулась и не названа ничем =
   «ослаблено молча», находка §48.
4. **АЛЬТЕРНАТИВНАЯ ПОЛИТИКА** — строит ли кто-нибудь вне тестов свой
   `RiskConfig(...)`, переопределяя границу аргументом (§16 «не создавать
   альтернативную»). Меряется AST, а не исполнением: исполнить уезжающие байты,
   чтобы узнать, что они про себя говорят, значит поверить им на слово.

Читатель границ СВЕРЯЕТСЯ С КАНОНОМ, и это несущая деталь
------------------------------------------------------------------------------
Сторона «сегодня» и сторона «тогда» читаются ОДНИМ читателем (AST исходника
`spa_core/risk/policy.py`), иначе расхождение двух РАЗНЫХ читателей читалось бы
как движение границы. Но AST-читатель сам может врать, поэтому перед сценами
стои́т **канарейка**: прочитанное из сегодняшнего исходника обязано СОВПАСТЬ с
живым `dataclasses.fields(RiskConfig)`. Не совпало ⇒ `unmeasured` с причиной:
число, снятое непроверенным читателем, есть ответ о поверхности, которой он не
видел (урок ADR-1074).

Сравнивать сегодняшний канон с сегодняшним же каноном было бы тавтологией —
ровно тот класс, который #1285 нашёл у себя же в первой редакции оси 2.

Три исхода различимы (инв. #17)
------------------------------------------------------------------------------
совместимо · НЕ совместимо (с названной осью, границей и числами) · **НЕ
ИЗМЕРЕНО** с названной причиной (клон усечён · исходник не разобран · канарейка
читателя не сошлась · момент приказа не найден в истории). Конъюнкция, у которой
член НЕИЗВЕСТЕН, НЕИЗВЕСТНА: ось 2 `unmeasured` ⇒ вердикт НЕ «совместимо».

ADVISORY: прибор только ЧИТАЕТ. Ни порога, ни политики, ни гейта, ни живого
трека, ни карточек он не меняет ни одним байтом. §48 просит ПРЕДЛОЖЕНИЕ, а не
правку, и заводить порог здесь было бы предметом №1 границы ADR-285.
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

#: Канонический исходник политики — ОДИН, и путь объявлен здесь, а не угадан.
POLICY_REL = "spa_core/risk/policy.py"

#: Имя канонического dataclass'а границ.
CONFIG_CLASS = "RiskConfig"

#: Версия, которую пинует инвариант #1 (`CLAUDE.md`): остаётся весь paper-период.
PINNED_VERSION = "v1.0"

#: Поля `RiskConfig`, которые границей НЕ являются: это метаданные самой
#: политики. Перечень ОБЪЯВЛЕН и ПЕЧАТАЕТСЯ — это настройка оси, а не тайна.
NOT_A_BOUNDARY = ("version", "version_date", "changelog")

#: Восемь полей proposal'а §48 — ДОСЛОВНО из ТЗ владельца.
OWNER_PROPOSAL_FIELDS = (
    "CURRENT RULE", "WHY IT EXISTS", "WHAT IT BLOCKS", "ECONOMIC IMPACT",
    "PROPOSED CHANGE", "NEW RISK", "MITIGATION", "OWNER DECISION REQUIRED",
)

#: Момент, когда приказ владельца был дан (карточка, `created`). Это ВХОД оси 2,
#: а не стенные часы: мера, спрашивающая «сколько сейчас», краснела бы от
#: календаря (§ КАЛЕНДАРЬ в `.claude/rules/deployment.md`).
ORDER_GIVEN = "2026-08-22"

#: Каталоги, где альтернативная политика была бы ВРЕДНА. Тесты исключены
#: намеренно: сцена, строящая свой `RiskConfig`, — это и есть способ проверить
#: канон, а не его подмена.
ALTERNATIVE_SCAN_DIRS = ("spa_core", "scripts")
ALTERNATIVE_SKIP_PARTS = ("tests", "__pycache__")


class Unmeasured(RuntimeError):
    """Мерки нет вовсе: причина НАЗВАНА, нулём это не считается."""


def _default_repo_root() -> str:
    return str(Path(__file__).resolve().parents[2])


def _git(repo: Path, *args: str, timeout: float = 60.0) -> "tuple[int, str]":
    """Один зов git. Код возврата возвращается ВСЕГДА — он и есть ответ."""
    try:
        proc = subprocess.run(
            ("git", "-C", str(repo)) + args,
            capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, f"{type(exc).__name__}: {exc}"
    return proc.returncode, (proc.stdout or "").strip()


# --------------------------------------------------------------------------
# Читатель границ: ОДИН на обе стороны сравнения
# --------------------------------------------------------------------------

def boundaries_from_source(text: str, *, where: str = "<текст>") -> dict:
    """Значения полей `RiskConfig` из ИСХОДНИКА, по AST.

    Один читатель на сторону «тогда» и сторону «сегодня»: два разных читателя
    разошлись бы по причине, не имеющей отношения к движению границы.

    Разобрать не вышло ⇒ отказ с причиной, а не пустой словарь: пустой словарь
    совпал бы с «границ нет» и превратил «не прочитали» в «ничего не двигалось».
    """
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        raise Unmeasured(
            f"исходник политики {where} не разбирается: {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == CONFIG_CLASS:
            found = {}
            for item in node.body:
                if not isinstance(item, ast.AnnAssign):
                    continue
                if not isinstance(item.target, ast.Name) or item.value is None:
                    continue
                try:
                    found[item.target.id] = ast.literal_eval(item.value)
                except (ValueError, TypeError):
                    # Значение не литерал (например `field(default_factory=...)`).
                    # Пропуск ОБЪЯВЛЕН: такое поле границей по числу не судится.
                    continue
            if not found:
                raise Unmeasured(
                    f"у класса {CONFIG_CLASS} в {where} не прочитано ни одного "
                    f"поля со значением — читать нечего, и нулём это не считается")
            return found

    raise Unmeasured(
        f"в {where} нет класса {CONFIG_CLASS}: канон политики переехал, и "
        f"сравнивать сторону «тогда» со стороной «сегодня» нечем")


def canonical_boundaries() -> dict:
    """Живой канон: значения из `dataclasses.fields(RiskConfig)`.

    Второй копии перечня границ нет намеренно — имена берутся у самого
    dataclass'а, а не перепечатываются здесь.
    """
    try:
        from spa_core.risk.policy import RiskConfig as _cfg
    except Exception as exc:  # noqa: BLE001 — нечем измерить ≠ «совместимо»
        raise Unmeasured(
            f"канон политики не ввезён ({type(exc).__name__}: {exc}) — "
            f"вердикт о совместимости взять неоткуда") from exc

    out = {}
    for field in dataclasses.fields(_cfg):
        if field.default is dataclasses.MISSING:
            continue
        out[field.name] = field.default
    if not out:
        raise Unmeasured(
            f"у живого {CONFIG_CLASS} нет ни одного поля со значением по "
            f"умолчанию — читатель границ не проверить ничем")
    return out


def reader_canary(repo_root: str, *, canonical=None) -> dict:
    """Канарейка: AST-читатель обязан совпасть с ЖИВЫМ каноном.

    Стои́т ДО всех сцен. Непроверенный читатель дал бы «границы не двигались»
    зелёным по построению, а это ответ о поверхности, которой он не видел.

    ``canonical`` — ДВЕРЬ, а не удобство: сцена обязана уметь подать СВОЙ канон,
    иначе одноразовое дерево судилось бы живым каноном этого процесса, и ни одна
    сцена про движение границы была бы недостижима по построению. Умолчание —
    живой канон репозитория.
    """
    path = Path(repo_root) / POLICY_REL
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise Unmeasured(f"исходник политики {path} не прочитан: {exc}") from exc

    from_source = boundaries_from_source(text, where=str(path))
    live = canonical_boundaries() if canonical is None else dict(canonical)

    disagree = {}
    for name, value in live.items():
        if name not in from_source:
            disagree[name] = {"живой канон": value, "читатель": "ПОЛЯ НЕТ"}
        elif from_source[name] != value:
            disagree[name] = {"живой канон": value, "читатель": from_source[name]}
    if disagree:
        raise Unmeasured(
            "канарейка читателя НЕ СОШЛАСЬ: AST-читатель расходится с живым "
            f"{CONFIG_CLASS} у {len(disagree)} поля(ей) — "
            + " · ".join(f"{k}: {v}" for k, v in sorted(disagree.items()))
            + ". Число, снятое таким читателем, было бы ответом о другом каноне")
    return {"state": "ok", "fields": len(live), "source": str(path)}


# --------------------------------------------------------------------------
# Ось 1 — ВЕРСИЯ
# --------------------------------------------------------------------------

def version_axis(today: dict) -> dict:
    """Версия политики равна пину инварианта #1."""
    seen = today.get("version")
    if seen is None:
        return {"axis": "версия", "state": "unmeasured",
                "reason": (f"поле `version` у {CONFIG_CLASS} не прочитано — "
                           f"вердикт о версии взять неоткуда")}
    if seen != PINNED_VERSION:
        return {"axis": "версия", "state": "incompatible", "seen": seen,
                "pinned": PINNED_VERSION,
                "reason": (f"версия политики {seen!r} против пина инварианта #1 "
                           f"{PINNED_VERSION!r}: смена версии в paper-период "
                           f"требует нового ADR")}
    return {"axis": "версия", "state": "compatible", "seen": seen}


# --------------------------------------------------------------------------
# Ось 2 — ГРАНИЦЫ ВО ВРЕМЕНИ
# --------------------------------------------------------------------------

def _order_commit(repo: Path, *, given: str) -> str:
    """Последняя вершина `origin/main` ДО дня, следующего за днём приказа."""
    code, out = _git(repo, "rev-list", "-1", f"--before={given}T23:59:59",
                     "origin/main")
    if code != 0 or not out:
        raise Unmeasured(
            f"момент приказа ({given}) не найден в истории клона {repo}: "
            f"git ответил {out or 'пусто'} (код {code})")
    return out.split("\n")[0].strip()


def boundary_history_axis(repo_root: str, today: dict, *,
                          given: str = ORDER_GIVEN,
                          repos=None, pick=None) -> dict:
    """Двигалась ли КАЖДАЯ числовая граница с момента приказа.

    Клон ВЫБИРАЕТСЯ объявленным порядком и выбор ПЕЧАТАЕТСЯ: молча подставить
    полное зеркало хуже ошибки — читатель не узнает, о чьём `main` ему
    ответили (§ поправка ADR-918).
    """
    if pick is None:
        from spa_core.monitoring.acceptance_tree_lineage import (
            MIRROR_DEFAULT, pick_lineage_repo)
        pick = pick_lineage_repo
        declared = list(repos) if repos is not None else [repo_root,
                                                          MIRROR_DEFAULT]
    else:
        declared = list(repos) if repos is not None else [repo_root]

    try:
        repo, rejected = pick(declared)
    except Exception as exc:  # noqa: BLE001 — усечённый клон = ТРЕТИЙ исход
        return {"axis": "границы во времени", "state": "unmeasured",
                "declared_repos": declared,
                "reason": (f"ни один объявленный клон не способен ответить об "
                           f"истории границ: {exc}")}

    try:
        commit = _order_commit(Path(repo), given=given)
        code, text = _git(Path(repo), "show", f"{commit}:{POLICY_REL}")
        if code != 0 or not text:
            raise Unmeasured(
                f"исходник политики на вершине {commit[:9]} не прочитан: "
                f"git ответил {text[:120] or 'пусто'} (код {code})")
        then = boundaries_from_source(text, where=f"{commit[:9]}:{POLICY_REL}")
    except Unmeasured as exc:
        return {"axis": "границы во времени", "state": "unmeasured",
                "repo": str(repo), "rejected": rejected, "reason": str(exc)}

    boundaries = [name for name in sorted(today)
                  if name not in NOT_A_BOUNDARY
                  and isinstance(today[name], (int, float))
                  and not isinstance(today[name], bool)]

    moved, appeared, vanished = [], [], []
    for name in boundaries:
        if name not in then:
            appeared.append({"boundary": name, "now": today[name]})
        elif then[name] != today[name]:
            moved.append({"boundary": name, "then": then[name],
                          "now": today[name]})
    for name in sorted(then):
        if name in NOT_A_BOUNDARY:
            continue
        if name not in today and isinstance(then[name], (int, float)):
            vanished.append({"boundary": name, "then": then[name]})

    return {"axis": "границы во времени", "state": "measured",
            "repo": str(repo), "rejected": rejected,
            "order_given": given, "order_commit": commit,
            "boundaries": len(boundaries), "moved": moved,
            "appeared": appeared, "vanished": vanished}


# --------------------------------------------------------------------------
# Ось 3 — ОБЪЯВЛЕНИЕ ДВИЖЕНИЯ
# --------------------------------------------------------------------------

def _proposal_texts(repo_root: str) -> "list[tuple[str, str]]":
    """Тексты, в которых proposal §48 мог бы жить: решения и карточки."""
    out = []
    for rel in ("docs/decisions", "nimbalyst-local/tracker"):
        base = Path(repo_root) / rel
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            try:
                out.append((str(path.relative_to(repo_root)),
                            path.read_text(encoding="utf-8", errors="replace")))
            except OSError:
                continue
    return out


def declaration_axis(repo_root: str, today: dict, moved) -> dict:
    """У сдвинувшейся границы спрашивается, НАЗВАНО ли движение.

    Две дороги, и они РАЗНЫЕ: собственный `changelog` канона и proposal в форме
    §48. «Назван changelog'ом» и «есть предложение владельцу» — разные
    утверждения, и складывать их в один бит значило бы заставить две оси нести
    один (урок ADR-943).
    """
    if not moved:
        return {"axis": "объявление движения", "state": "compatible",
                "moved": 0,
                "reason": ("ни одна граница не двигалась — объявлять нечего; "
                           "это ИЗМЕРЕНО и равно нулю, а не «не измерено»")}

    changelog = str(today.get("changelog") or "")
    texts = _proposal_texts(repo_root)
    rows, silent, unapproved = [], [], []
    for entry in moved:
        name = entry["boundary"]
        named_by_changelog = name in changelog
        carriers = []
        for rel, text in texts:
            if name not in text:
                continue
            present = [f for f in OWNER_PROPOSAL_FIELDS if f in text]
            if len(present) == len(OWNER_PROPOSAL_FIELDS):
                carriers.append(rel)
        row = {**entry, "named_by_changelog": named_by_changelog,
               "proposal_carriers": carriers}
        # §48 требует ДВУХ разных вещей, и ни одна не выводится из другой:
        # движение не должно быть МОЛЧАЛИВЫМ и обязано нести ОДОБРЕНИЕ владельца
        # («Без owner approval не менять существенные risk boundaries»). Поэтому
        # «changelog назвал, proposal'а нет» — отдельная причина, а не половина
        # успеха: назвать её «частично объявлено» и пропустить значило бы
        # объявить одобренным то, чего владелец не видел.
        if carriers:
            row["state"] = ("declared_full" if named_by_changelog
                            else "approved_changelog_silent")
        elif named_by_changelog:
            row["state"] = "declared_changelog_only"
            unapproved.append(name)
        else:
            row["state"] = "silent"
            silent.append(name)
        rows.append(row)

    state = "incompatible" if (silent or unapproved) else "compatible"
    why = []
    if silent:
        why.append(f"ОСЛАБЛЕНО МОЛЧА ({len(silent)}): движение не названо ни "
                   f"`changelog`-ом канона, ни proposal'ом — "
                   + ", ".join(silent))
    if unapproved:
        why.append(f"БЕЗ OWNER APPROVAL ({len(unapproved)}): движение названо "
                   f"`changelog`-ом, но proposal §48 "
                   f"({len(OWNER_PROPOSAL_FIELDS)} полей владельца) не найден ни "
                   f"в одном из {len(texts)} прочитанных текстов — "
                   + ", ".join(unapproved))
    if not why:
        why.append(f"каждое из {len(moved)} движений несёт proposal §48 — "
                   f"§48 разрешает сдвиг, но только объявленный")
    return {"axis": "объявление движения", "state": state, "moved": len(moved),
            "rows": rows, "silent": silent, "unapproved": unapproved,
            "proposal_fields": len(OWNER_PROPOSAL_FIELDS),
            "texts_read": len(texts),
            "reason": "§48 дословно: «не ослаблять policy молча» · " + " · ".join(why)}


# --------------------------------------------------------------------------
# Ось 4 — АЛЬТЕРНАТИВНАЯ ПОЛИТИКА
# --------------------------------------------------------------------------

def alternative_policy_axis(repo_root: str, today: dict) -> dict:
    """Строит ли кто-нибудь вне тестов СВОЙ `RiskConfig`, переопределяя границу.

    Меряется AST: исполнять исходник, чтобы узнать, что он про себя говорит,
    значит поверить ему на слово. Нечитаемый файл — ОТДЕЛЬНОЕ число, а не ноль.
    """
    names = {name for name in today
             if name not in NOT_A_BOUNDARY
             and isinstance(today[name], (int, float))
             and not isinstance(today[name], bool)}
    found, unparsed, scanned = [], [], 0
    for rel in ALTERNATIVE_SCAN_DIRS:
        base = Path(repo_root) / rel
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if any(part in ALTERNATIVE_SKIP_PARTS for part in path.parts):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                unparsed.append({"path": str(path), "reason": str(exc)})
                continue
            scanned += 1
            try:
                tree = ast.parse(text)
            except SyntaxError as exc:
                unparsed.append({"path": str(path), "reason": f"не разобран: {exc}"})
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                target = node.func
                label = (target.id if isinstance(target, ast.Name)
                         else target.attr if isinstance(target, ast.Attribute)
                         else None)
                if label != CONFIG_CLASS:
                    continue
                overridden = sorted(
                    str(k.arg) for k in node.keywords
                    if k.arg is not None and k.arg in names)
                if overridden:
                    found.append({
                        "path": str(path.relative_to(repo_root)),
                        "line": node.lineno, "overridden": overridden})

    state = "incompatible" if found else "compatible"
    return {"axis": "альтернативная политика", "state": state,
            "scanned": scanned, "found": found,
            "unparsed": unparsed,
            "reason": ("§16 дословно: использовать СУЩЕСТВУЮЩУЮ политику, «не "
                       f"создавать альтернативную» — переопределений {len(found)}"
                       + (f"; НЕ РАЗОБРАНО файлов {len(unparsed)} — это НЕ ноль"
                          if unparsed else ""))}


# --------------------------------------------------------------------------
# Сборка
# --------------------------------------------------------------------------

def census(repo_root: "str | None" = None, *, given: str = ORDER_GIVEN,
           repos=None, pick=None, canonical=None) -> dict:
    """Вердикт о совместимости по четырём осям. Три исхода различимы."""
    root = repo_root or _default_repo_root()
    if not Path(root).is_dir():
        raise Unmeasured(
            f"НАЗВАННОЕ дерево не читается: {root} — молчаливый возврат к своему "
            f"ответил бы о ДРУГОМ дереве")

    if canonical is None and str(root) not in sys.path:
        sys.path.insert(0, str(root))

    canary = reader_canary(root, canonical=canonical)
    today = boundaries_from_source(
        (Path(root) / POLICY_REL).read_text(encoding="utf-8", errors="replace"),
        where=str(Path(root) / POLICY_REL))

    axes = [version_axis(today)]
    history = boundary_history_axis(root, today, given=given, repos=repos,
                                    pick=pick)
    axes.append(history)
    moved = history.get("moved") or []
    axes.append(declaration_axis(root, today, moved))
    axes.append(alternative_policy_axis(root, today))

    unmeasured = [a for a in axes if a["state"] == "unmeasured"]
    incompatible = [a for a in axes if a["state"] == "incompatible"]
    if incompatible:
        verdict = "incompatible"
    elif unmeasured:
        verdict = "unmeasured"
    else:
        verdict = "compatible"

    return {"repo_root": str(root), "canary": canary, "verdict": verdict,
            "axes": axes,
            "unmeasured": [a["axis"] for a in unmeasured],
            "incompatible": [a["axis"] for a in incompatible],
            "criterion": OWNER_CRITERION,
            "owner_sections": list(OWNER_SECTIONS),
            "not_a_boundary": list(NOT_A_BOUNDARY),
            "pinned_version": PINNED_VERSION}


#: Предмет прибора — ДОСЛОВНО критерий §50, ради которого он написан. Проба
#: сверяет его, а не имя модуля: имя можно переименовать, предмет нет.
OWNER_CRITERION = "Сохранена совместимость с существующей Risk Policy."

#: §-ы ТЗ, из которых предмет собран: §48 даёт дисциплину движения, §16 — запрет
#: альтернативной политики.
OWNER_SECTIONS = (48, 16)


def verdict_code(report: dict) -> int:
    """Код вердикта ОТЧЁТА. Дверь заведена здесь, а не в ``main()``, намеренно.

    Живи шкала внутри ``main()`` — она была бы достижима только подпроцессом, и
    проба приёмки обязана была бы либо разбирать печатный вывод (он отвечает
    одинаково и на верный замер, и на сломанный прибор — ADR-333), либо завести
    ВТОРУЮ копию шкалы (ADR-220). Обе дороги ведут к мерке, которая не мерит.

    0 — совместимо · 1 — НЕ совместимо · 2 — НЕ ИЗМЕРЕНО (включая незнакомый
    вердикт: молчать о нём нельзя).
    """
    verdict = (report or {}).get("verdict")
    if verdict == "compatible":
        return 0
    if verdict == "incompatible":
        return 1
    return 2


_MARK = {"compatible": "✅", "measured": "✅", "incompatible": "🚨",
         "unmeasured": "⚠️ "}


def render(report: dict) -> str:
    """Человеческий отчёт. Выбор клона и перечень осей ПЕЧАТАЮТСЯ."""
    lines = [f"совместимость с существующей Risk Policy "
             f"(дерево {report['repo_root']} — НАЗВАНО)",
             f"  критерий §50: «{report['criterion']}»",
             f"  канарейка читателя: {report['canary']['state']} "
             f"({report['canary']['fields']} поля(ей) сверено с живым каноном)"]
    for axis in report["axes"]:
        mark = _MARK.get(axis["state"], "  ")
        lines.append(f"  {mark} {axis['axis']}: {axis['state']}")
        if axis.get("reason"):
            lines.append(f"       {axis['reason']}")
        if axis["axis"] == "границы во времени" and axis["state"] == "measured":
            lines.append(f"       клон {axis['repo']} (ВЫБОР НАПЕЧАТАН), "
                         f"приказ {axis['order_given']} → вершина "
                         f"{axis['order_commit'][:9]}, границ "
                         f"{axis['boundaries']}")
            for row in axis["rejected"]:
                lines.append(f"       отвергнут клон {row.get('repo')}: "
                             f"{row.get('reason', row.get('state'))}")
            lines.append(f"       сдвинулось {len(axis['moved'])} · "
                         f"появилось {len(axis['appeared'])} · "
                         f"исчезло {len(axis['vanished'])}")
            for row in axis["moved"]:
                lines.append(f"       СДВИГ {row['boundary']}: "
                             f"{row['then']} → {row['now']}")
        for row in axis.get("rows", []):
            lines.append(f"       {row['state']}  {row['boundary']}: "
                         f"{row['then']} → {row['now']} · changelog "
                         f"{'НАЗЫВАЕТ' if row['named_by_changelog'] else 'МОЛЧИТ'}"
                         f" · proposal'ов {len(row['proposal_carriers'])}")
        for row in axis.get("found", []):
            lines.append(f"       {row['path']}:{row['line']} переопределяет "
                         f"{row['overridden']}")
    lines.append(f"ИТОГ: {report['verdict']}"
                 + (f" · НЕ ИЗМЕРЕНО: {', '.join(report['unmeasured'])}"
                    if report["unmeasured"] else "")
                 + (f" · НЕ СОВМЕСТИМО: {', '.join(report['incompatible'])}"
                    if report["incompatible"] else ""))
    lines.append("ADVISORY: прибор только ЧИТАЕТ — ни порога, ни политики, ни "
                 "гейта, ни живого трека он не меняет (§48 просит ПРЕДЛОЖЕНИЕ, "
                 "а не правку: предмет №1 ADR-285)")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ and __doc__.split("\n")[0])
    parser.add_argument("--repo-root", default=None,
                        help="дерево замера; умолчание ПЕЧАТАЕТСЯ")
    parser.add_argument("--order-given", default=ORDER_GIVEN,
                        help="день, когда приказ владельца был дан (вход оси 2)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = args.repo_root
    if root is None:
        root = _default_repo_root()
        print(f"[дерево НЕ НАЗВАНО] умолчание: {root}", file=sys.stderr)

    try:
        report = census(root, given=args.order_given)
    except Unmeasured as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str)
          if args.json else render(report))
    # Шкала ОДНА и живёт в `verdict_code`: своя копия здесь означала бы, что
    # печатный вывод и код возврата могут разойтись молча.
    return verdict_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
