#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПУТЬ, ПРОДОЛЖЕННЫЙ ПРЕЕМНИКОМ, И ПОТЕРЯННАЯ РАБОТА — РАЗНЫЕ УТВЕРЖДЕНИЯ.

ЗАЧЕМ. Шаг 0a (`scripts/check_undelivered_work.py`) исполняется ПЕРВЫМ в
КАЖДОМ цикле и отвечает на вопрос «есть ли работа мёртвой сессии, которой нет
на origin». Вопрос, который он задаёт на самом деле, — «встречаются ли БАЙТЫ
этого дерева в истории origin для этого пути», и у этих двух вопросов ответы
РАСХОДЯТСЯ ровно в одном месте: когда работа **доставлена**, а затем ПРЕЕМНИК
переписал тот же файл. После переписи старая формулировка строк в истории
origin не встречается НИКОГДА и не встретится впредь — и шаг 0a будет звать
её «недоставленной» до конца жизни журнала.

АВАРИЯ, ради которой прибор написан (цикл #1557, 30.12, база `74a92de7d`).
Шаг 0a открыл цикл словами «ПОДНЯТЬ 6 путей мёртвых сессий», все шесть —
объявления цикла #1552. Работа цикла #1552 была ПОДНЯТА циклом #1553 ещё за
восемь часов до этого, и подъём НАЗВАН в теле коммита дословно:

    547cc800e v1553: ADR-1366 двенадцатая ось прибора цены дверей —
              РАЗМЕР ПОРОЖДЕНИЯ + подъём мёртвого #1552 (ADR-1365)

Проверка поимённо: `docs/decisions/ADR-1365-*.md` лежит на базе ПОБАЙТНО тем
же файлом · одиннадцатая ось (`payload_name_volume`, `name_volume_verdict_for`)
в `scripts/tree_index_cost_census.py` на базе ЕСТЬ · в батарее 60 упоминаний
`name_volume` · строка `ADR-1365` в реестре решений ЕСТЬ · в журнале недели
имя `1552` встречается 17 раз. Потерянной работы не было НИ ОДНОЙ.

ПОЧЕМУ СУЩЕСТВУЮЩИЕ ОСИ ШАГА 0a ЭТОГО НЕ СКАЗАЛИ — и каждая молчала ВЕРНО:

================================  ==========================================
ось                               почему мимо
================================  ==========================================
``origin_blob_history``           байтов дерева в истории пути ДЕЙСТВИТЕЛЬНО
                                  нет: преемник увёз СВОЮ редакцию
``difference_direction``          ответила ``mixed`` — «дерево несёт 25 своих
                                  строк сверх базы». Это ПРАВДА о строках и
                                  ложь о работе: 25 «своих» строк суть
                                  ДОПЕРЕПИСОЧНАЯ формулировка тех же функций
``base_card_state``               ось ЕСТЬ и ровно для этого класса написана
                                  (авария #263), но карточка объявления —
                                  СТОЯЧИЙ приказ владельца, и она висит
                                  ``in-progress`` **3140 ч**. Терминальной
                                  она не станет никогда, значит ответить
                                  «работу довели» эта ось структурно не может
                                  ни про один современный цикл
``never_existed``                 отвечает «путь на базе не существовал
                                  вовсе» — здесь он существует
================================  ==========================================

ЧТО СПРАШИВАЕТ ЭТОТ ПРИБОР — вопрос ЧИСТО МАШИННЫЙ, без разбора прозы:
**тронула ли база этот путь ПОСЛЕ момента объявления.** Тронула ⇒ путь
ПРОДОЛЖЕН: у него есть преемник, и «моих байт в истории нет» объясняется его
переписью не хуже, чем потерей. Не тронула ⇒ путь БРОШЕН, и находка шага 0a
стои́т во весь рост — за ней действительно никто не приходил.

ЗАМЕР НА ЖИВОМ ЖУРНАЛЕ (цикл #1557, 30.12, база `74a92de7d`, 4688 записей
объявлений; поверхность — ОТНОСИТЕЛЬНЫЕ пути, абсолютные этой осью не
судятся):

=========================================  =========  =======
ось                                        путей      доля
=========================================  =========  =======
объявленных путей всего                    20909
из них АБСОЛЮТНЫХ (вне охвата)             16329
**относительных — поверхность**            **4580**
  ПРОДОЛЖЕН преемником                     **3980**  86.9 %
  БРОШЕН (преемника нет)                   **396**    8.6 %
  пути в истории базы НЕТ вовсе            **204**    4.5 %
=========================================  =========  =======

И на САМИХ находках дня: **6 из 6** — ПРОДОЛЖЕН, БРОШЕНО **0**. У каждой из
шести база приняла 4 коммита ПОСЛЕ объявления (`547cc800e`, `4bc72605c`,
`806cd3e3d`, `8754c7ab4` / `74a92de7d` у `docs/STATE.md`).

⚠️ **ЧЕГО ЭТА ОСЬ НЕ ДОКАЗЫВАЕТ, И ПОЭТОМУ НАХОДКУ ОНА НЕ СНИМАЕТ.**
«Преемник тронул путь» НЕ равно «преемник привёз ИМЕННО эту работу»: он мог
править соседнюю функцию того же файла, и кусок мёртвой сессии остался бы
потерянным. Поэтому род ``continued`` — это ПРИОРИТЕТ, а не амнистия:
находка остаётся находкой, оба числа НАЗВАНЫ, и читатель идёт смотреть diff
вместо того, чтобы поднимать файл целиком. Снимать находку здесь было бы той
же подменой, что у ``mixed``: «своё есть и база впереди ⇒ поднимать можно, но
не целиком» (ADR-1383). Противоположная ошибка хуже первой: род
``abandoned`` УСИЛИВАЕТ находку, и в этом вся польза — он называет те 8,6 %
путей, за которыми действительно не пришёл никто.

ОХВАТ — ВХОД, а не константа (урок ADR-1219): `--log` / `--data-dir`
называют журнал объявлений, `--repo-root` — дерево, у которого спрашивается
история. Умолчание ПЕЧАТАЕТСЯ.

ВЕРШИНА СПРАШИВАЕТСЯ У СЕРВЕРА (`git ls-remote`, урок ADR-1112 п. 4), дальше
читается НЕИЗМЕНЯЕМЫЙ sha; `git fetch` ЗАПРЕЩЁН — он сдвинул бы
`refs/remotes/origin/<ветка>`, на которую в том же прогоне опираются соседние
двери. СПОСОБНОСТЬ клона отвечать об истории спрашивается ЕДИНСТВЕННОЙ
дверью `check_undelivered_work.blob_history_source` (усечённый клон — ТРЕТИЙ
исход, а не ответ: § «поправка #1031» `.claude/rules/deployment.md`).

КОДЫ ВОЗВРАТА: 0 — ЗАМЕР НУЛЯ (брошенных путей нет) · 1 — предмет НАЗВАН
(есть брошенные пути) · 2 — НЕ ИЗМЕРЕНО с названной причиной.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Умолчание журнала объявлений. ВХОД его перекрывает, и выбор ПЕЧАТАЕТСЯ.
DEFAULT_LOG_REL = Path("data") / "session_changes.jsonl"

#: Рода ответа. Пять, и «не знаю» среди них РОВНО ОДИН — остальные четыре суть
#: ИЗМЕРЕННЫЕ состояния, в том числе измеренный ноль (`never`: базе путь
#: неизвестен вовсе — это не «нечем спросить», а ответ, и он находку УСИЛИВАЕТ).
CONT_CONTINUED = "continued"      # база тронула путь ПОСЛЕ объявления
CONT_ABANDONED = "abandoned"      # последнее касание базы РАНЬШЕ объявления
CONT_NEVER = "never"              # пути в истории базы НЕТ ни одной версии
CONT_OUT_OF_SCOPE = "out_of_scope"  # путь АБСОЛЮТНЫЙ — этой осью не судится
CONT_UNMEASURED = "unmeasured"    # ответа НЕТ, и причина НАЗВАНА

#: Рода, у которых ось находку шага 0a НЕ СМЯГЧАЕТ: за путём преемник не пришёл
#: (`abandoned`) либо базе путь неизвестен вовсе (`never`). Это НЕ дефект сам по
#: себе — объявленный путь без преемника штатен у законченного файла. Это
#: ПЕРЕЧЕНЬ, который читателю надо знать: находка о таком пути стои́т во весь рост.
UNSOFTENED_KINDS = (CONT_ABANDONED, CONT_NEVER)


def _git(cwd, *args: str):
    """Единственная дверь к git этого прибора — инъектируемая целиком.

    Возвращает (код, stdout, stderr). Исключение НЕ поднимается: «git не
    ответил» обязано дойти до читателя как НЕ ИЗМЕРЕНО, а не как падение.
    """
    try:
        proc = subprocess.run(["git", "-C", str(cwd), *args],
                              capture_output=True, text=True)
    except Exception as exc:                                        # noqa: BLE001
        return 128, "", f"{type(exc).__name__}: {exc}"
    return proc.returncode, proc.stdout, proc.stderr


def _import_step_0a():
    """Двери шага 0a — ИЗ ДЕРЕВА ЭТОГО ФАЙЛА, а не из того, что нашлось первым.

    `sys.path[0]` у скрипта — каталог `scripts/`, поэтому ввоз идёт по имени
    модуля оттуда же. Корень берётся от ``__file__``, а НЕ от `cwd`: иначе
    прибор, запущенный из чужого каталога, мерил бы чужим кодом — ровно класс
    ADR-796 («дерево, из которого читаются байты»).

    Неввоз — ТРЕТИЙ исход, а не падение: прибор обязан уметь сказать «СПОСОБЕН
    ли клон ответить, НЕ ИЗМЕРЕНО».
    """
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import check_undelivered_work as step0a                         # noqa: PLC0415
    return step0a


def origin_tip_sha(root, branch="main", git=_git):
    """Вершина ветки — У СЕРВЕРА, а не у локальной ссылки (урок ADR-1112 п. 4).

    Возвращает (sha или None, причина). `git fetch` не зовётся ни разу: он
    сдвинул бы `refs/remotes/origin/<ветка>` под соседними дверями того же
    прогона.
    """
    rc, out, err = git(root, "ls-remote", "origin", f"refs/heads/{branch}")
    if rc != 0:
        return None, (f"вершина НЕ ИЗМЕРЕНА: `git ls-remote origin "
                      f"refs/heads/{branch}` rc={rc} {err.strip()[:120]!r}")
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == f"refs/heads/{branch}":
            return parts[0], None
    return None, (f"вершина НЕ ИЗМЕРЕНА: сервер не назвал refs/heads/{branch} "
                  f"(вывод {out.strip()[:120]!r})")


def last_base_touch(repo, base_sha, rel, git=_git):
    """(sha, дата ISO, причина) последнего коммита базы, тронувшего путь.

    ``(None, None, None)`` — путь в истории базы НЕ ВСТРЕЧАЕТСЯ: это ИЗМЕРЕННЫЙ
    ответ, а не сбой, и смешивать его с «git не ответил» нельзя (инв. #17).
    Поэтому у неизмеримости третий элемент НЕПУСТ, а у измеренного нуля — пуст.

    База читается по НЕИЗМЕНЯЕМОЙ sha. Ссылка по ИМЕНИ здесь не читается
    никогда: её свежесть не доказана ничем (ADR-362).
    """
    rc, out, err = git(repo, "log", "-1", "--format=%H%x09%cI",
                       str(base_sha), "--", rel)
    if rc != 0:
        return None, None, (f"история пути НЕ ИЗМЕРЕНА: `git log -1 "
                            f"{str(base_sha)[:9]} -- {rel}` rc={rc} "
                            f"{err.strip()[:120]!r}")
    line = out.strip()
    if not line:
        # Пусто при коде 0 — именно ЗАМЕР: путь базе неизвестен. Читать это как
        # «не измерено» значило бы потерять самый сильный род находки.
        return None, None, None
    sha, _, when = line.partition("\t")
    if not when.strip():
        return None, None, (f"история пути НЕ ИЗМЕРЕНА: git назвал коммит "
                            f"{sha[:9]} без даты (вывод {line[:120]!r})")
    return sha.strip(), when.strip(), None


def _parse_iso(value):
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def continuation_verdict(repo, base_sha, rel, announced_at, git=_git, cache=None):
    """ПРОДОЛЖЕН ли путь преемником ПОСЛЕ объявления: (род, причина).

    Единственная дверь этого вопроса. Своей копии у гейта и у шага 0a нет —
    разойдись она с прибором, они отвечали бы разное об одном пути.

    Пять исходов, и они РАЗЛИЧИМЫ (инв. #17):

    * ``CONT_OUT_OF_SCOPE`` — путь АБСОЛЮТНЫЙ: он называет чужое дерево, а не
      путь внутри репозитория, и спрашивать о нём историю базы бессмысленно.
      Это граница ОХВАТА, а не замер пустоты за ней.
    * ``CONT_UNMEASURED`` — момент объявления не разобран либо git не ответил.
    * ``CONT_NEVER`` — пути в истории базы нет НИ ОДНОЙ версии. **ЗАМЕР**, и он
      находку УСИЛИВАЕТ: доставлено не было ничего и никогда.
    * ``CONT_CONTINUED`` — последнее касание базы СТРОГО позже объявления.
    * ``CONT_ABANDONED`` — последнее касание базы НЕ позже объявления: за путём
      после объявления не пришёл никто.

    Граница между двумя последними — СТРОГОЕ «позже». Равенство отдаётся
    ``abandoned`` НАМЕРЕННО: коммит, чья дата совпала с секундой объявления,
    преемником не является (он и есть доставка той же сессии либо её сосед), а
    ошибаться эта ось обязана в сторону НАХОДКИ, а не в сторону тишины.
    """
    text = str(rel)
    if text.startswith("/"):
        return CONT_OUT_OF_SCOPE, ("путь АБСОЛЮТНЫЙ — он называет дерево, а не "
                                   "путь внутри репозитория: историю базы этой "
                                   "осью о нём не спрашивают")
    when = _parse_iso(announced_at)
    if when is None:
        return CONT_UNMEASURED, (f"ПРОДОЛЖЕНИЕ НЕ ИЗМЕРЕНО: момент объявления "
                                 f"не разобран ({announced_at!r})")
    if not base_sha:
        return CONT_UNMEASURED, ("ПРОДОЛЖЕНИЕ НЕ ИЗМЕРЕНО: базовая вершина не "
                                 "названа sha — читать историю по ИМЕНИ ссылки "
                                 "эта дверь не станет (ADR-362)")
    #: Кэш хранит ОТВЕТ git об истории пути, а не род: род зависит ещё и от
    #: момента объявления, и подставить его из чужой записи было бы ответом о
    #: чужом моменте.
    if cache is not None and text in cache:
        sha, touched, why = cache[text]
    else:
        sha, touched, why = last_base_touch(repo, base_sha, text, git=git)
        if cache is not None:
            cache[text] = (sha, touched, why)
    if why:
        return CONT_UNMEASURED, why
    if sha is None:
        return CONT_NEVER, (f"ЗАМЕР: пути нет в истории {str(base_sha)[:9]} ни "
                            f"одной версией — доставлено не было ничего, и "
                            f"находка от этого только СИЛЬНЕЕ")
    stamp = _parse_iso(touched)
    if stamp is None:
        return CONT_UNMEASURED, (f"ПРОДОЛЖЕНИЕ НЕ ИЗМЕРЕНО: дату коммита "
                                 f"{sha[:9]} не разобрать ({touched!r})")
    if stamp > when:
        return CONT_CONTINUED, (f"путь ПРОДОЛЖЕН: база тронула его ПОСЛЕ "
                                f"объявления — {sha[:9]} от {touched}; «моих "
                                f"байт нет в истории» объясняется переписью "
                                f"преемника не хуже, чем потерей, поэтому "
                                f"смотреть надо diff, а не поднимать целиком")
    return CONT_ABANDONED, (f"путь БРОШЕН: последнее касание базы {sha[:9]} от "
                            f"{touched} — РАНЬШЕ объявления, после него за "
                            f"путём не пришёл никто")


def read_declarations(log_path):
    """(записи, число битых строк, причина). Причина непуста ⇒ НЕ ИЗМЕРЕНО."""
    path = Path(log_path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [], 0, (f"журнал объявлений НЕ ПРОЧИТАН: {path} "
                       f"({type(exc).__name__}: {exc})")
    rows, bad = [], 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(obj, dict):
            rows.append(obj)
        else:
            bad += 1
    return rows, bad, None


def census(entries, repo, base_sha, git=_git, cache=None):
    """Перепись по журналу объявлений: род у каждого объявленного пути.

    ``cache`` — общий словарь ``путь -> (sha, дата, причина)`` ОТВЕТА git, а НЕ
    готового рода: один путь объявляют десятки записей с РАЗНЫМИ моментами, и
    род у них разный, а ответ git об истории пути — ОДИН И ТОТ ЖЕ. Кэшировать
    род значило бы выдать ответ о чужом моменте (замер #1557: 4580 путей против
    1600 с небольшим различных — кэш рода ошибся бы почти на трёх тысячах).
    """
    if cache is None:
        cache = {}
    counts = {k: 0 for k in (CONT_CONTINUED, CONT_ABANDONED, CONT_NEVER,
                             CONT_OUT_OF_SCOPE, CONT_UNMEASURED)}
    unsoftened, unmeasured = [], []
    for entry in entries:
        files = entry.get("files") or []
        if not isinstance(files, (list, tuple)):
            continue
        for rel in files:
            text = str(rel)
            kind, why = continuation_verdict(repo, base_sha, text,
                                            entry.get("ts"), git=git,
                                            cache=cache)
            counts[kind] = counts.get(kind, 0) + 1
            row = {"path": text, "session": entry.get("session"),
                   "ts": entry.get("ts"), "kind": kind, "why": why}
            if kind in UNSOFTENED_KINDS:
                unsoftened.append(row)
            elif kind == CONT_UNMEASURED:
                unmeasured.append(row)
    return {"counts": counts, "unsoftened": unsoftened, "unmeasured": unmeasured,
            "base_sha": str(base_sha) if base_sha else None}


def _render(report, whence, source_why=None):
    out = [f"охват: {whence}"]
    if report.get("base_sha"):
        out.append(f"база: {report['base_sha'][:9]} (вершина СПРОШЕНА У СЕРВЕРА, "
                   f"`git fetch` не зван)")
    if source_why:
        out.append(f"клон истории: {source_why}")
    counts = report["counts"]
    total = sum(counts.values())
    scope = total - counts.get(CONT_OUT_OF_SCOPE, 0)
    out.append(f"объявленных путей: {total} · вне охвата (абсолютных): "
               f"{counts.get(CONT_OUT_OF_SCOPE, 0)} · поверхность: {scope}")

    def share(n):
        return f"{n / scope:.1%}" if scope else "—"

    out.append(f"  ПРОДОЛЖЕН преемником: {counts.get(CONT_CONTINUED, 0)} "
               f"({share(counts.get(CONT_CONTINUED, 0))}) — находку НЕ снимает, "
               f"меняет ПРИОРИТЕТ")
    out.append(f"  ось НЕ СМЯГЧАЕТ — БРОШЕН: {counts.get(CONT_ABANDONED, 0)} "
               f"({share(counts.get(CONT_ABANDONED, 0))}) · пути нет в истории "
               f"базы ВОВСЕ: {counts.get(CONT_NEVER, 0)} "
               f"({share(counts.get(CONT_NEVER, 0))}) — оба ЗАМЕР, и второй "
               f"находку УСИЛИВАЕТ")
    out.append(f"  НЕ ИЗМЕРЕНО: {counts.get(CONT_UNMEASURED, 0)} "
               f"({share(counts.get(CONT_UNMEASURED, 0))}) — нулём не считается")
    for row in report["unsoftened"][:20]:
        out.append(f"    [{row['kind']}] {row['path']} · {row['session']} · "
                   f"{row['ts']}")
        out.append(f"       {row['why']}")
    if len(report["unsoftened"]) > 20:
        out.append(f"    … и ещё {len(report['unsoftened']) - 20} пут(ь/и/ей), "
                   f"которых ось НЕ СМЯГЧАЕТ (`--json`, ключ `unsoftened`)")
    for row in report["unmeasured"][:5]:
        out.append(f"    [НЕ ИЗМЕРЕНО] {row['path']}: {row['why']}")
    if len(report["unmeasured"]) > 5:
        out.append(f"    … и ещё {len(report['unmeasured']) - 5} «не измерено» "
                   f"(`--json`, ключ `unmeasured`)")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="ПРОДОЛЖЕН ли объявленный путь преемником ПОСЛЕ объявления — "
                    "ось, которой у шага 0a не было")
    ap.add_argument("--log", default=None,
                    help="журнал объявлений; охват — ВХОД, не константа")
    ap.add_argument("--data-dir", default=None,
                    help="каталог data/, откуда брать журнал по умолчанию")
    ap.add_argument("--repo-root", default=None,
                    help="дерево, у которого спрашивается история; по умолчанию "
                         "дерево ЗАПУЩЕННОГО прибора (ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--last", type=int, default=None,
                    help="судить только последние N объявлений")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root) if args.repo_root else ROOT
    if args.log:
        log_path, whence = Path(args.log), f"журнал назван входом --log: {args.log}"
    elif args.data_dir:
        log_path = Path(args.data_dir) / "session_changes.jsonl"
        whence = f"журнал из --data-dir: {log_path}"
    else:
        log_path = root / DEFAULT_LOG_REL
        whence = f"УМОЛЧАНИЕ: журнал дерева прибора {log_path}"

    entries, bad, why = read_declarations(log_path)
    if why:
        print(f"охват: {whence}")
        print(f"НЕ ИЗМЕРЕНО: {why}")
        return 2
    if args.last is not None:
        entries = entries[-args.last:]
    if bad:
        whence += f" (битых строк {bad} — они НЕ судятся и нулём не считаются)"

    base_sha, tip_why = origin_tip_sha(root, args.branch)
    if tip_why:
        print(f"охват: {whence}")
        print(f"НЕ ИЗМЕРЕНО: {tip_why}")
        return 2

    source_why = None
    repo = str(root)
    try:
        step0a = _import_step_0a()
    except Exception as exc:                                        # noqa: BLE001
        source_why = (f"дверь выбора клона не ввезена ({type(exc).__name__}: "
                      f"{exc}) — спрошено дерево запуска {repo}, и СПОСОБНОСТЬ "
                      f"его отвечать НЕ ИЗМЕРЕНА")
    else:
        source = step0a.blob_history_source(repo, base_sha)
        if source.get("state") == "measured":
            repo = source["repo"]
            source_why = f"ОТВЕЧАЕТ {repo} (полный клон, база в нём есть)"
        else:
            print(f"охват: {whence}")
            print(f"НЕ ИЗМЕРЕНО: {source.get('reason')}")
            return 2

    report = census(entries, repo, base_sha)
    report["log"] = str(log_path)
    report["repo"] = repo
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(_render(report, whence, source_why))

    #: Перечень старше «не измерено»: он ИЗМЕРЕННЫЙ факт, и спрятать его за
    #: кодом «не измерено» значило бы потерять его у читателя `$?`. Код 1 здесь
    #: НЕ значит «дефект»: он значит «есть пути, которых ось НЕ СМЯГЧАЕТ» —
    #: ровно тот перечень, ради которого прибор и зовут.
    if report["unsoftened"]:
        return 1
    if report["counts"].get(CONT_UNMEASURED):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
