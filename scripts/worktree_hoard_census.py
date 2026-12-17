#!/usr/bin/env python3
"""scripts/worktree_hoard_census.py — «кто лежит на диске рядом с рабочими деревьями, и какая
дверь уборки его ВИДИТ?».

**Предмет.** У уборки ADR-551 ровно ДВЕ двери, и обе спрашивают не диск:

  1. `architecture/resource_policy.json` → `cleanup.disposable_dirs` — **allow-list корней и
     префиксов** (`$USER_TEMP`, `/private/tmp` + шесть имён вроде `g17_`, `gbc_run_`);
  2. `scripts/reap_stale_worktrees.py` — **РЕЕСТР git** (`git worktree list --porcelain`).

Каталог, которого нет НИ в одном allow-list-корне с нужным префиксом, И которого реестр git
НЕ НАЗЫВАЕТ, не виден ни одной из них ПО ПОСТРОЕНИЮ. Ежедневный агент
`com.spa.resource_cleanup` при этом печатает `disposable_gb: 0.0` — и это читается как «убирать
нечего», хотя отвечает на СВОЙ вопрос («назвал ли мой allow-list хоть один каталог»), а не на
нужный («что лежит на диске»).

**Замер 2026-12-17 (цикл #1468, живой Мак, прод-клон `~/Documents/SPA_Claude`):**

===========================================  ======  ==========
род                                          шт.     объём
===========================================  ======  ==========
``registered``        — реестр НАЗЫВАЕТ          96   судит уборщик
``registration_gone`` — gitdir ИСЧЕЗ            17      4.2 ГБ   ← ПРЕДМЕТ
``registration_elsewhere`` — это КОПИЯ          21      6.3 ГБ   ← ПРЕДМЕТ
``other_clone``       — реестр ЧУЖОГО клона     19   названный долг
``not_a_repo`` / ``separate_clone``          слабая ось (ВЕРХНЯЯ граница)
===========================================  ======  ==========

`SPA_worktrees` держал 34 ГБ при 74 каталогах, из которых реестр называл 20; `/private/tmp` —
23 ГБ. Свободно на томе было 76 ГБ при гейте ADR-551 «<20 ГБ ЗАБИРАЕТ измерение».

**Почему `registration_elsewhere` — самый тихий род.** Каталог, скопированный из дерева
(`cp -R`), уносит с собой файл `.git` с тем же `gitdir:`. Реестр git остаётся ОДИН-К-ОДНОМУ
(одна регистрация — один путь), а на диске таких каталогов становится семь: образец замера —
`/private/tmp/c1453anchor`, `c1453mut2`, `c1453mut4`, `c1453nb`, `c1453run`, `c1453run2`, все
шесть указывают на РЕГИСТРАЦИЮ `SPA_worktrees/c1453`. Снимет уборщик `c1453` — шесть копий
останутся на диске НАВСЕГДА, и ни один прибор о них не спросит.

**Чем это НЕ является.** Прибор только ЧИТАЕТ. Он ничего не снимает и не предлагает снять
командой: снос каталога — **предмет №3 ADR-285** (необратимое действие), и решение за
владельцем. Здесь называется СОСТОЯНИЕ и род каждого каталога — не больше.

**Исходы различимы** (инв. #17): ЗАМЕР НУЛЯ (предмет пуст, код 0) · ПРЕДМЕТ НАЗВАН (код 1) ·
**НЕ ИЗМЕРЕНО** с названной причиной (код 2). Объём, который не удалось снять, — ``None``, а
не ноль: «каталог пуст» и «размер не прочитан» обязаны быть различимы, иначе сумма тихо
занизится.

**Охват — ВХОД, а не константа** (урок ADR-1219). Умолчание ИЗМЕРЯЕТСЯ: корнями берутся
РОДИТЕЛИ зарегистрированных линкованных деревьев, то есть места, где деревья делают на самом
деле, а не список из головы. Выбор ПЕЧАТАЕТСЯ всегда.

    python3 scripts/worktree_hoard_census.py
    python3 scripts/worktree_hoard_census.py --json
    python3 scripts/worktree_hoard_census.py --root /private/tmp --repo-root /abs/clone
"""
from __future__ import annotations

import argparse
import importlib.util as _ilu
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent

#: Реестр ЭТОГО клона назвал каталог — его судит уборщик (`reap_stale_worktrees`).
KIND_REGISTERED = "registered"
#: Файл `.git` называет gitdir, которого НЕТ: регистрацию сняли, каталог остался.
KIND_REGISTRATION_GONE = "registration_gone"
#: gitdir есть, но его файл `gitdir` указывает на ДРУГОЙ каталог ⇒ перед нами КОПИЯ,
#: которую реестр git не знал ни одной секунды.
KIND_REGISTRATION_ELSEWHERE = "registration_elsewhere"
#: Каталог — зарегистрированное дерево ЧУЖОГО клона (зеркало, studio_bridge, earn-defi).
#: Долг назван, но предметом ЭТОГО замера он не является: о нём обязан спрашивать уборщик
#: ТОГО клона, а его никто не зовёт — это соседний вопрос, и выдавать его за свой нельзя.
KIND_OTHER_CLONE = "other_clone"
#: `.git` — КАТАЛОГ: отдельный репозиторий, уборщику деревьев не подсуден вовсе.
KIND_SEPARATE_CLONE = "separate_clone"
#: `.git` нет вовсе — обычный каталог. В выделенном складе это осадок, в `/private/tmp` это
#: весь мир, поэтому род СЧИТАЕТСЯ, но предметом не объявляется (ВЕРХНЯЯ граница вилки).
KIND_NOT_A_REPO = "not_a_repo"
#: Каталог назван allow-list-ом ADR-551 (корень + префикс) — его убирает `resource_guard`.
KIND_DISPOSABLE = "disposable"
#: Разобрать не вышло. Не ноль и не «чисто».
KIND_UNMEASURED = "unmeasured"

#: Рода, которых НЕ ВИДИТ НИ ОДНА дверь уборки. Перечень ЗАМКНУТ намеренно: `other_clone`
#: сюда не входит (его реестр существует, просто он чужой), `not_a_repo` не входит тоже —
#: иначе предметом стал бы весь `/private/tmp`, то есть краснота на ВЕРНОМ состоянии
#: (урок ADR-1073), и прибор научил бы пролистывать себя с первого же прогона.
SUBJECT_KINDS = (KIND_REGISTRATION_GONE, KIND_REGISTRATION_ELSEWHERE)

#: Рода, которые названы и предметом НЕ являются — верхняя граница вилки.
WEAK_KINDS = (KIND_OTHER_CLONE, KIND_SEPARATE_CLONE, KIND_NOT_A_REPO)

ALL_KINDS = (KIND_REGISTERED, KIND_DISPOSABLE) + SUBJECT_KINDS + WEAK_KINDS + (KIND_UNMEASURED,)

EXIT_ZERO_MEASURED, EXIT_SUBJECT, EXIT_UNMEASURED = 0, 1, 2


class NotMeasured(Exception):
    """Замер не состоялся. Причина обязана быть названа."""


# ── ДВЕРИ: по одной на вопрос, ни одной своей копии ───────────────────────────

def registry_door(script_dir: Path = HERE):
    """Дверь РЕЕСТРА — `reap_stale_worktrees.list_registrations`, ЕДИНСТВЕННАЯ.

    Ввоз из каталога ЗАПУЩЕННОГО скрипта (`.claude/rules/deployment.md` § «ДЕРЕВО, ИЗ
    КОТОРОГО ЧИТАЮТСЯ БАЙТЫ»), а не из `sys.path`: в живом прогоне там стои́т и прод-дерево,
    и зеркало. Своей копии разбора `git worktree list --porcelain` здесь нет и быть не
    должно — разойдись она с уборщиком, прибор называл бы «невидимым» ровно то, что уборщик
    видит, и спорить было бы нечем.
    """
    path = script_dir / "reap_stale_worktrees.py"
    try:
        spec = _ilu.spec_from_file_location("_hoard_registry_door", path)
        mod = _ilu.module_from_spec(spec)            # type: ignore[arg-type]
        spec.loader.exec_module(mod)                 # type: ignore[union-attr]
    except Exception as exc:  # noqa: BLE001
        raise NotMeasured(
            f"дверь реестра {path} не поднялась ({type(exc).__name__}: {exc}); "
            f"своей копии разбора `git worktree list` у прибора нет намеренно") from exc
    if not hasattr(mod, "list_registrations"):
        raise NotMeasured(
            f"у двери {path} нет `list_registrations` — версия двери не та, которую ждёт прибор")
    return mod


def policy_door(policy_root: Path):
    """Дверь ALLOW-LIST-а — `architecture/resource_policy.json` через `resource_guard`.

    Список корней и префиксов НЕ переписывается сюда: он ОБЪЯВЛЕН в политике ADR-551, и
    вторая копия означала бы, что прибор судит по вчерашнему allow-list-у, а уборка идёт по
    сегодняшнему. Читается ЗАЯВЛЕННЫМ читателем политики, не своим `json.load`.

    ⚠️ **Дерево политики и СУДИМЫЙ клон — РАЗНЫЕ вопросы, и первая редакция их склеила.**
    Политика читалась из `--repo-root`, то есть из клона, чей РЕЕСТР является дверью. На
    живом Маке они совпадают (уборщик судит `SPA_Claude` и запущен оттуда же), поэтому
    ошибка молчала; спроси прибор о ЧУЖОМ клоне — и он отказал бы «политика не прочитана»
    о политике, которая есть. Нашли это СОБСТВЕННЫЕ сцены: одноразовый репозиторий
    политики не несёт вовсе. Умолчание у этого вопроса РОВНО ОДНО и живёт у
    :func:`measure` (дерево ЗАПУЩЕННОГО скрипта, `.claude/rules/deployment.md`
    § «ДЕРЕВО, ИЗ КОТОРОГО ЧИТАЮТСЯ БАЙТЫ»), а выбор ПЕЧАТАЕТСЯ. Своего умолчания у
    двери НЕТ намеренно: пока оно было, мутация «умолчание двери сломано» не меняла
    НИЧЕГО — боевой путь его не достигал, то есть две копии одного умолчания жили
    рядом и одна была МЕРТВА (ЭКВИВАЛЕНТНЫЙ мутант, доказанный замером #1468).
    Корень обязателен.
    """
    root = Path(policy_root)
    sys.path.insert(0, str(root))
    try:
        from spa_core.monitoring import resource_guard as rg  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        raise NotMeasured(
            f"дверь политики (spa_core.monitoring.resource_guard из {root}) не поднялась "
            f"({type(exc).__name__}: {exc})") from exc
    finally:
        if sys.path and sys.path[0] == str(root):
            sys.path.pop(0)
    try:
        policy = rg.load_policy(root / "architecture" / "resource_policy.json")
    except Exception as exc:  # noqa: BLE001
        raise NotMeasured(f"политика ADR-551 не прочитана ({type(exc).__name__}: {exc})") from exc
    cover: List[Tuple[str, Tuple[str, ...]]] = []
    for entry in (policy.get("cleanup") or {}).get("disposable_dirs") or ():
        root = rg.expand_root(str(entry.get("root") or ""))
        if not root:
            # Корень НЕ РАЗРЕШЁН (например `$USER_TEMP` без `getconf`). Молча считать его
            # пустым значило бы объявить предметом то, что allow-list, возможно, называет.
            cover.append(("", tuple(str(p) for p in (entry.get("prefixes") or ()))))
            continue
        cover.append((os.path.realpath(root), tuple(str(p) for p in (entry.get("prefixes") or ()))))
    never = tuple(os.path.realpath(os.path.expanduser(str(p)))
                  for p in (policy.get("cleanup") or {}).get("never_touch") or ())
    return cover, never


def _du_kb(path: str, run=subprocess.run) -> Optional[int]:
    """Объём каталога в КБ. Не прочитан ⇒ ``None`` — НЕ ноль (инв. #17)."""
    try:
        r = run(["du", "-sk", path], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not (r.stdout or "").split():
        return None
    try:
        return int(r.stdout.split()[0])
    except (TypeError, ValueError):
        return None


# ── РАЗБОР ОДНОГО КАТАЛОГА ───────────────────────────────────────────────────

def classify_dir(path: str, *, registered: frozenset, cover, never) -> Dict[str, Any]:
    """Род ОДНОГО каталога. Порядок проверок — часть МЕРЫ.

    Реестр спрашивается ПЕРВЫМ: дерево, которое уборщик судит, предметом не является ни при
    каком содержимом его `.git`. Allow-list — ВТОРЫМ по той же причине. И только потом
    читается `.git`, потому что лишь у неназванного каталога вопрос «а кто его увидит»
    вообще осмыслен.

    Контракт входов: корни `cover` и `never` приходят УЖЕ разрешёнными
    (`os.path.realpath`), потому что их разрешает дверь политики. На macOS `/tmp` и
    `/private/tmp` — один каталог под двумя именами, и сравнение сырых строк дало бы
    «щита нет» там, где он есть.
    """
    real = os.path.realpath(path)
    name = os.path.basename(path.rstrip("/"))
    row: Dict[str, Any] = {"path": path, "name": name, "kind": None, "why": None,
                           "points_at": None, "size_kb": None}
    if real in registered:
        row.update(kind=KIND_REGISTERED, why="реестр ЭТОГО клона называет каталог — судит уборщик")
        return row
    if real in never:
        row.update(kind=KIND_REGISTERED, why="каталог в `never_touch` политики ADR-551 — не предмет уборки")
        return row
    for root, prefixes in cover:
        if root and os.path.dirname(real) == root and any(name.startswith(p) for p in prefixes):
            row.update(kind=KIND_DISPOSABLE,
                       why=f"allow-list ADR-551 называет корень {root} и префикс имени — убирает resource_guard")
            return row
    dotgit = os.path.join(path, ".git")
    if os.path.isdir(dotgit):
        row.update(kind=KIND_SEPARATE_CLONE, why="`.git` — КАТАЛОГ: отдельный репозиторий")
        return row
    if not os.path.isfile(dotgit):
        row.update(kind=KIND_NOT_A_REPO, why="`.git` нет вовсе — обычный каталог")
        return row
    try:
        txt = Path(dotgit).read_text(encoding="utf-8", errors="replace").strip()
    except OSError as exc:
        row.update(kind=KIND_UNMEASURED, why=f"файл `.git` не прочитан: {exc}")
        return row
    if not txt.startswith("gitdir:"):
        row.update(kind=KIND_UNMEASURED,
                   why=f"файл `.git` не в форме `gitdir: <путь>` (начало {txt[:60]!r})")
        return row
    gitdir = txt.split(":", 1)[1].strip()
    row["points_at"] = gitdir
    if not os.path.isdir(gitdir):
        row.update(kind=KIND_REGISTRATION_GONE,
                   why=f"файл `.git` называет gitdir {gitdir}, которого НЕТ: регистрацию сняли, "
                       f"каталог остался — ни реестр, ни allow-list его не видят")
        return row
    back = os.path.join(gitdir, "gitdir")
    try:
        points = Path(back).read_text(encoding="utf-8", errors="replace").strip()
    except OSError as exc:
        row.update(kind=KIND_UNMEASURED, why=f"обратная ссылка {back} не прочитана: {exc}")
        return row
    owner = os.path.dirname(points) if points.endswith("/.git") else points
    if os.path.realpath(owner) == real:
        # Регистрация указывает СЮДА, а реестр ЭТОГО клона каталог не назвал ⇒ регистрация
        # принадлежит ДРУГОМУ клону. Это НЕ наш предмет и НЕ «чисто»: уборщик того клона не
        # зовётся никем, и долг остаётся названным.
        row.update(kind=KIND_OTHER_CLONE,
                   why=f"зарегистрированное дерево ЧУЖОГО клона ({gitdir}) — уборщик ЭТОГО клона "
                       f"его не судит, а уборщик того клона не зовётся")
        return row
    row.update(kind=KIND_REGISTRATION_ELSEWHERE,
               why=f"КОПИЯ: файл `.git` указывает на регистрацию {gitdir}, а она принадлежит "
                   f"каталогу {owner} — реестр git не знал этот путь ни секунды")
    return row


# ── ЗАМЕР ────────────────────────────────────────────────────────────────────

def default_roots(regs: Sequence[Dict[str, Any]]) -> List[str]:
    """Корни ИЗМЕРЯЮТСЯ, а не берутся списком из головы: родители зарегистрированных
    ЛИНКОВАННЫХ деревьев и есть места, где деревья делают на самом деле. Главное дерево
    (`main`) исключено — его родитель это `~/Documents`, и склад туда не относится."""
    out = []
    for r in regs:
        if r.get("main"):
            continue
        parent = os.path.dirname(str(r.get("path") or "").rstrip("/"))
        if parent and parent not in out:
            out.append(parent)
    return sorted(out)


def measure(*, repo_root: Path, roots: Optional[Sequence[str]] = None,
            sizes: bool = True, script_dir: Path = HERE,
            policy_root: Optional[Path] = None) -> Dict[str, Any]:
    """Полный замер. Любая неудача ОБЩЕЙ двери — :class:`NotMeasured` с причиной."""
    reaper = registry_door(script_dir)
    regs, why = reaper.list_registrations(repo_root)
    if regs is None:
        raise NotMeasured(f"реестр git не прочитан: {why}")
    registered = frozenset(os.path.realpath(str(r["path"])) for r in regs)
    policy_tree = Path(policy_root) if policy_root else script_dir.parent
    cover, never = policy_door(policy_tree)

    declared = list(roots) if roots else default_roots(regs)
    root_choice = "ВХОД `--root`" if roots else "УМОЛЧАНИЕ: родители зарегистрированных линкованных деревьев"

    rows: List[Dict[str, Any]] = []
    unreadable_roots: List[Dict[str, str]] = []
    for root in declared:
        try:
            kids = sorted(os.listdir(root))
        except OSError as exc:
            unreadable_roots.append({"root": root, "why": f"каталог не перечислен: {exc}"})
            continue
        for k in kids:
            d = os.path.join(root, k)
            if os.path.islink(d) or not os.path.isdir(d):
                continue
            rows.append(classify_dir(d, registered=registered, cover=cover, never=never))

    if sizes:
        for row in rows:
            if row["kind"] in SUBJECT_KINDS or row["kind"] == KIND_UNMEASURED:
                row["size_kb"] = _du_kb(row["path"])

    counts = {k: 0 for k in ALL_KINDS}
    for row in rows:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1

    subject = [r for r in rows if r["kind"] in SUBJECT_KINDS]
    unmeasured_rows = [r for r in rows if r["kind"] == KIND_UNMEASURED]
    known = [r for r in subject if r["size_kb"] is not None]
    return {
        "repo_root": str(repo_root),
        "policy_root": str(policy_tree),
        "roots": declared,
        "root_choice": root_choice,
        "registrations": len(regs),
        "dirs_seen": len(rows),
        "counts": counts,
        "subject": subject,
        "unmeasured": unmeasured_rows,
        "unreadable_roots": unreadable_roots,
        "subject_kb": sum(r["size_kb"] for r in known),
        "subject_size_unmeasured": len(subject) - len(known),
        "fork_low": len(subject),
        "fork_high": len(subject) + sum(counts.get(k, 0) for k in WEAK_KINDS),
    }


def exit_code(report: Dict[str, Any]) -> int:
    """Код возврата. Ось «НЕ ИЗМЕРЕНО» СИЛЬНЕЕ оси «предмет назван»: иначе одна
    непрочитанная строка пряталась бы за найденным предметом."""
    if report["unmeasured"] or report["unreadable_roots"]:
        return EXIT_UNMEASURED
    return EXIT_SUBJECT if report["subject"] else EXIT_ZERO_MEASURED


def render(report: Dict[str, Any]) -> str:
    gb = report["subject_kb"] / 1024 / 1024
    out = [f"СКЛАД РЯДОМ С РАБОЧИМИ ДЕРЕВЬЯМИ — клон {report['repo_root']}",
           f"  политика ADR-551 читана из {report.get('policy_root')} (ВЫБОР НАПЕЧАТАН)",
           f"  охват ({len(report['roots'])} корн.): {report['root_choice']}"]
    for r in report["roots"]:
        out.append(f"      {r}")
    out.append(f"  регистраций в реестре git: {report['registrations']} · "
               f"каталогов на диске осмотрено: {report['dirs_seen']}")
    c = report["counts"]
    out.append(f"  по родам: НАЗВАН реестром {c[KIND_REGISTERED]} · allow-list ADR-551 "
               f"{c[KIND_DISPOSABLE]} · РЕГИСТРАЦИИ НЕТ {c[KIND_REGISTRATION_GONE]} · "
               f"КОПИЯ {c[KIND_REGISTRATION_ELSEWHERE]} · чужой клон {c[KIND_OTHER_CLONE]} · "
               f"отдельный клон {c[KIND_SEPARATE_CLONE]} · не репозиторий {c[KIND_NOT_A_REPO]} · "
               f"НЕ РАЗОБРАНО {c[KIND_UNMEASURED]}")
    if report["subject"]:
        size = (f"{gb:.1f} ГБ" if not report["subject_size_unmeasured"]
                else f"≥{gb:.1f} ГБ (объём не прочитан у {report['subject_size_unmeasured']})")
        out.append("")
        out.append(f"🕳 НЕ ВИДИТ НИ ОДНА ДВЕРЬ УБОРКИ ({len(report['subject'])}, {size}) — "
                   f"реестр git не называет, allow-list ADR-551 не называет:")
        for row in report["subject"]:
            mb = "НЕ ИЗМЕРЕНО" if row["size_kb"] is None else f"{row['size_kb']/1024:.0f} МБ"
            out.append(f"  [{row['kind']}] {row['path']}  ({mb})")
            out.append(f"      {row['why']}")
    else:
        out.append("")
        out.append("✅ ЗАМЕР НУЛЯ: ни одного каталога, которого не видит ни одна дверь уборки "
                   "(это ЗАМЕР, а не молчание)")
    for row in report["unmeasured"]:
        out.append(f"❓ НЕ ИЗМЕРЕНО {row['path']}: {row['why']}")
    for row in report["unreadable_roots"]:
        out.append(f"❓ НЕ ИЗМЕРЕНО корень {row['root']}: {row['why']}")
    out.append("")
    out.append(f"  ВИЛКА населения: {report['fork_low']} … {report['fork_high']} — слабые рода "
               f"(чужой клон · отдельный клон · не репозиторий) есть ВЕРХНЯЯ граница, а не находка")
    out.append("— прибор только ЧИТАЕТ: ничего не снимает и команды сноса не печатает. "
               "Снос каталога — предмет №3 ADR-285 (необратимое действие), решение владельца —")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Кто лежит на диске рядом с рабочими деревьями и какая дверь уборки его видит")
    ap.add_argument("--repo-root", default=None,
                    help="клон, чей РЕЕСТР является дверью (умолчание — главное дерево этого "
                         "клона; ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--root", action="append", default=None,
                    help="корень склада (можно повторять). Умолчание ИЗМЕРЯЕТСЯ: родители "
                         "зарегистрированных линкованных деревьев")
    ap.add_argument("--policy-root", default=None,
                    help="дерево, из которого читается политика ADR-551 (умолчание — дерево "
                         "ЗАПУЩЕННОГО скрипта; это НЕ тот же вопрос, что --repo-root)")
    ap.add_argument("--no-sizes", action="store_true", help="не спрашивать объём (быстрее)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root) if args.repo_root else HERE.parent
    try:
        report = measure(repo_root=repo_root, roots=args.root, sizes=not args.no_sizes,
                         policy_root=Path(args.policy_root) if args.policy_root else None)
    except NotMeasured as exc:
        print(f"❓ НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return EXIT_UNMEASURED
    print(json.dumps(report, ensure_ascii=False, indent=1) if args.json else render(report))
    return exit_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
