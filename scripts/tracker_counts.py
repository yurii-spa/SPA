#!/usr/bin/env python3
"""Подсчёт карточек трекера — с ОБЯЗАТЕЛЬНЫМ указанием источника (ADR-152).

Зачем отдельный инструмент вместо `grep | wc -l`. 27.08 владелец попросил замерить,
движется ли бэклог. Замер был снят с ЛОКАЛЬНОГО дерева и показал 525 карточек, из них
237 `done`. На origin в тот же момент было 719 и 379. Разница в 142 карточки — не работа
за день, а накопленный разрыв копий: `nimbalyst-local/` не синхронизируется с origin
НИКОГДА (пишется локально, merge затёр бы незапушенное).

Вечерний замер сняли уже с origin — и сравнивать его с утренним стало нельзя. Ответа на
простой вопрос «сдвинулся ли бэклог» не получилось вовсе.

Хуже всего, что ADR-152 про ровно эту слепоту был написан ЗА НЕСКОЛЬКО ЧАСОВ ДО ЭТОГО, тем
же автором. Значит правило, которое надо помнить, не работает — работает только проверка,
которая называет свой источник сама.

Поэтому здесь нет режима «просто посчитать»: любой вывод несёт имя источника и, для
локального дерева, отставание индекса.

Использование:
    python3 scripts/tracker_counts.py              # origin (истина)
    python3 scripts/tracker_counts.py --local      # локальное дерево, с предупреждением
    python3 scripts/tracker_counts.py --at <ISO>   # состояние origin на момент времени
    python3 scripts/tracker_counts.py --json
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACKER = "nimbalyst-local/tracker"
_STATUS = re.compile(r"^status:\s*(\S+)", re.M)


def _git(*args: str, repo: str | None = None) -> str:
    """Git в НАЗВАННОМ клоне. Репозиторий — ВХОД, а не окружение (ADR-1236).

    До ADR-1236 `cwd` был жёстко `ROOT`, то есть клон, из которого запущен ЭТОТ
    файл. Для вопроса о СОДЕРЖИМОМ вершины это безразлично, а для вопроса об
    ИСТОРИИ — нет: прод-клон УСЕЧЁН (замер 10.12: от `origin/main` достижимо
    **5** коммитов против **28 637** в зеркале), и усечённый граф отвечает кодом
    возврата 0 и молча не тем. Умолчание `None` = прежний клон: боевой путь не
    меняется ни одним зовом.
    """
    r = subprocess.run(["git", *args], cwd=repo or ROOT, capture_output=True,
                       text=True, timeout=120)
    return r.stdout.strip() if r.returncode == 0 else ""


def _frontmatter_block(text: str) -> str:
    """Текст МЕЖДУ открывающим и закрывающим `---`. Пусто — frontmatter нет/не закрыт.

    Многостатусная ловушка (C5, ADR-580): `inbox-ochered-*` несёт ТРИ строки
    `status:` — одну в frontmatter и ещё по разу внутри тела (пример-цитата). Без
    этой границы `_STATUS.search()` по ВСЕМУ файлу брал первую строку, встреченную
    где угодно, и наблюдаемый статус зависел от того, в каком порядке автор карточки
    написал текст, а не от того, что реально стоит во frontmatter — ровно та
    развилка «11/12/6/4», из-за которой счётчики очереди не сходятся.
    """
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    return text[3:end] if end > 0 else ""


def _status_of(text: str) -> str:
    # `findall` + последнее совпадение — тот же порядок, что у канонического парсера
    # (`spa_core.owner_queue.queue._parse_frontmatter`): повторный top-level `status:`
    # внутри САМОГО frontmatter — это переписанное значение (словарь берёт последнее),
    # а не две разные карточки. Строго ОДНА граница, не вторая копия правила разбора.
    matches = _STATUS.findall(_frontmatter_block(text))
    return matches[-1] if matches else "нет-статуса"


def counts_local() -> tuple[collections.Counter, dict]:
    c, ids = collections.Counter(), collections.defaultdict(list)
    base = os.path.join(ROOT, TRACKER)
    for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if not name.endswith(".md") or name.startswith("_"):
            continue
        with open(os.path.join(base, name), encoding="utf-8", errors="ignore") as fh:
            st = _status_of(fh.read())
        c[st] += 1
        ids[st].append(name[:-3])
    return c, ids


def _show_many(ref: str, paths: list[str], repo: str | None = None) -> dict[str, str]:
    """Тексты многих файлов ref ОДНИМ процессом (`git cat-file --batch`).

    Раньше каждая карточка читалась своим `git show`: ~1000 процессов, 14 с на
    замер (11.09) — слишком дорого, чтобы брифинг (раз в 30 мин) спрашивал о
    движении бэклога. Файл, которого на ref нет, возвращается пустой строкой.
    """
    if not paths:
        return {}
    r = subprocess.run(["git", "cat-file", "--batch"], cwd=repo or ROOT, capture_output=True,
                       input="".join(f"{ref}:{p}\n" for p in paths).encode("utf-8"),
                       timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"git cat-file --batch: код {r.returncode}")
    out, i, res = r.stdout, 0, {}
    for p in paths:
        nl = out.index(b"\n", i)
        head = out[i:nl].decode("utf-8", "replace").split()
        i = nl + 1
        if len(head) < 3 or head[-1] == "missing":
            res[p] = ""
            continue
        size = int(head[2])
        res[p] = out[i:i + size].decode("utf-8", "replace")
        i += size + 1
    return res


def counts_ref(ref: str, repo: str | None = None) -> tuple[collections.Counter, dict]:
    files = [f for f in _git("ls-tree", "-r", "--name-only", ref, TRACKER + "/",
                             repo=repo).split()
             if f.rsplit("/", 1)[-1].endswith(".md") and not f.rsplit("/", 1)[-1].startswith("_")]
    texts = _show_many(ref, files, repo=repo)
    c, ids = collections.Counter(), collections.defaultdict(list)
    for f in files:
        name = f.rsplit("/", 1)[-1]
        st = _status_of(texts.get(f, ""))
        c[st] += 1
        ids[st].append(name[:-3])
    return c, ids


def movement(hours: int = 24, ref: str = "origin/main",
             repo: str | None = None) -> dict:
    """Сдвинулся ли бэклог за ``hours`` часов — на ОДНОМ источнике, и он назван.

    Ровно вопрос владельца 27.08 («движется ли бэклог»), на который тогда ответить
    не удалось: утренний замер был снят с локального дерева, вечерний — с origin,
    и сравнивать их было нельзя (ADR-152). Здесь обе точки — один ref в два момента.

    **``before is None`` НЕ ЗНАЧИТ «история короче» (ADR-1236).** До 10.12 здесь
    стояла ровно эта формулировка, и она была ПРИТЯЗАНИЕМ О ПОЛНОТЕ ГРАФА,
    которого эта функция не мерит. Цена ИЗМЕРЕНА дифференциально на ОДНОЙ и той
    же вершине ``ce74d4ac9``:

    | клон | достижимо от `origin/main` | `before_ref` | движение |
    |---|---|---|---|
    | `~/Documents/SPA_Claude` (**УСЕЧЁН**) | **5** | **нет** | «НЕ ИЗМЕРЕНО» |
    | `~/Documents/SPA_mirror` (полный) | **28 637** | `9536004ab` | `backlog` 124→125 |

    Значит ``before_ref`` не найден не потому, что бэклог не двигался, а потому
    что в клоне истории нет. Поэтому ответ несёт ``before_cause`` —
    НАБЛЮДЕНИЕ («git не назвал на ЭТОМ графе коммита старше окна»), а не вывод о
    причине, и ``graph_asked`` — клон, которому вопрос задан. **Полон ли этот
    граф, здесь НЕ СПРАШИВАЕТСЯ:** дверь способности ЕДИНСТВЕННАЯ (шов ADR-918
    ``history_completeness``), и спрашивает её тот, кто ВЫБИРАЕТ клон —
    ``update_system_briefing.build_backlog_movement_section``. Своя копия двери
    здесь означала бы вторую копию правила о способности графа.
    """
    # ОДИН зов, и он берёт НЕИЗМЕНЯЕМЫЙ полный sha; короткая форма считается в
    # Python, потому что её длина — свойство ХОСТА (`core.abbrev`), а не ответ
    # о вершине. Второй зов `rev-parse` здесь был и снят: он ничего не добавлял
    # к ответу. (Предмет храповика ADR-1112 при этом НЕ менялся — замер 10.12:
    # 77 зовов и до, и после, и с двумя зовами тоже. То есть «гейт покраснеет»
    # было бы ПРИТЯЗАНИЕМ, а не замером; снято потому, что зов лишний.)
    tip_full = _git("rev-parse", ref, repo=repo)
    if not tip_full:
        raise RuntimeError(f"ref {ref} не найден")
    tip = tip_full[:9]
    tip_time = _git("log", "-1", "--format=%cI", ref, repo=repo)
    now_c, _ = counts_ref(ref, repo=repo)
    old_ref = _git("rev-list", "-1", f"--before={hours} hours ago", ref, repo=repo)
    before = dict(counts_ref(old_ref, repo=repo)[0]) if old_ref else None
    return {"source": f"{ref} @ {tip} (коммит {tip_time})", "hours": hours,
            "now": dict(now_c), "before": before,
            "before_ref": old_ref[:9] if old_ref else None,
            "tip": tip_full,
            "graph_asked": repo or ROOT,
            "before_cause": None if old_ref else
            (f"git не назвал на графе `{repo or ROOT}` коммита старше окна "
             f"{hours} ч — полнота ЭТОГО графа здесь не спрашивается")}


def source_note(local: bool) -> str:
    """Строка источника. Для локального дерева ОБЯЗАНА назвать отставание."""
    if not local:
        return f"origin/main @ {_git('rev-parse', '--short', 'origin/main') or '?'}"
    behind = _git("rev-list", "--count", "HEAD..origin/main")
    if not behind:
        return ("ЛОКАЛЬНОЕ дерево · отставание НЕ ИЗМЕРЕНО — "
                "числа могут не отражать origin")
    return (f"ЛОКАЛЬНОЕ дерево · отстаёт от origin на {behind} коммит(ов) — "
            f"nimbalyst-local/ НЕ синхронизируется, числа НЕ отражают origin")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="считать локальное дерево")
    ap.add_argument("--at", help="состояние origin на момент (ISO)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if a.at:
        ref = _git("rev-list", "-1", f"--before={a.at}", "origin/main")
        if not ref:
            print(f"нет коммита origin/main до {a.at}", file=sys.stderr)
            return 1
        c, ids = counts_ref(ref)
        src = f"origin/main @ {ref[:9]} (на {a.at})"
    elif a.local:
        c, ids = counts_local()
        src = source_note(local=True)
    else:
        c, ids = counts_ref("origin/main")
        src = source_note(local=False)

    if a.json:
        print(json.dumps({"source": src, "counts": dict(c), "ids": dict(ids)},
                         ensure_ascii=False, indent=1))
        return 0

    print(f"  ИСТОЧНИК: {src}\n")
    for st, n in c.most_common():
        print(f"   {st:16s} {n:4d}")
    print(f"\n   ВСЕГО            {sum(c.values()):4d}")
    print(f"   ОЧЕРЕДЬ          {c.get('new', 0) + c.get('backlog', 0):4d}  (new + backlog)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
