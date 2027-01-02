#!/usr/bin/env python3
"""scripts/lib/problem_queue_prefix.py — очередь Problem-карточек ДОХОДИТ ДО СЕССИИ.

**Зачем.** `problem_store` (ADR-580 §C6) заводит на повторяющийся сбой запись в
`data/problems.json` и ОДНУ карточку `agent-task` в `backlog`. Замер 24.12 и 27.12: ни
разбор входящих, ни сторож голода, ни пульт, ни протокол эту карточку не называют, и
сессия её не берёт — она читает только PROMPT. Тот же класс, что у шагов 0a-ГОЛОД и 0a.

**Что прибор делает.** Читает реестр и карточки, выбирает ОДНУ карточку по ЗАМКНУТОМУ
правилу и печатает префикс промпта. Модель ничего не выбирает: правило здесь.

**Режимы (`--mode`) — решение владельца, умолчание НИЧЕГО не меняет:**

* ``off``    — префикс всегда пуст. Обёртка при этом прибор даже не зовёт.
* ``free``   — префикс только в СВОБОДНОМ цикле: сторож голода измерил «голода нет»
  (код 0) и пульт ничего не выдал. Префикс СОВЕЩАТЕЛЬНЫЙ: «если явных заданий нет».
  Действующие приоритеты не трогаются.
* ``every4`` — то же, что ``free``, ПЛЮС каждый четвёртый завершённый цикл — СЛОТ
  ПРОБЛЕМ: карточка берётся первой, даже если приказ владельца голодает. Приказ не
  теряется: он назван и уходит следующему циклу. Пульт слот НЕ перебивает никогда.

**Счётчик слота.** Число записей `label == orchestrator` с `cause == ok` в журнале
запусков. Запуск, оборванный до работы (`auth_expired`, таймаут), счёт не двигает —
слот не сгорает на мёртвом цикле.

**Правило выбора (замкнуто).** Кандидат — запись со статусом ``OPEN``, у которой
карточка СУЩЕСТВУЕТ и стоит в ``backlog``. Порядок: ``CRITICAL`` раньше прочих, затем
старшая по ``first_seen``, затем ``problem_id``. Карточка в ``blocked`` /
``needs-owner`` / ``in-progress`` / ``done`` кандидатом НЕ является: её уже кто-то
держит либо она ждёт владельца. Так очередь сама проходит мимо сбоев, лекарство от
которых вне полномочий исполнителя.

**Чей статус карточки.** Сессия цикла работает в дереве, снятом с origin, а реестр и
этот прибор — в прод-дереве, куда трекер с origin не синхронизируется. Замер 27.12:
карточка сбоя оркестратора на origin `done` (закрыта 24.11), в прод-дереве — `backlog`
с 14.10. Поэтому статус спрашивается У ORIGIN (`--ref`, умолчание `origin/main`), как
это делает сторож голода. Карточка, которой на origin НЕТ (заведена реестром и не
доставлена), кандидатом не является: сессия её не увидит. Такие СЧИТАЮТСЯ и число
печатается в префиксе. Ref не прочитан ⇒ «НЕ ИЗМЕРЕН». `--ref ""` — читать дерево
(сцены тестов).

**Три исхода различимы (инв. #17).** кандидат есть ⇒ назван поимённо · кандидатов нет
⇒ префикс ПУСТ · реестр не прочитан ⇒ «НЕ ИЗМЕРЕН» с причиной (только там, где префикс
вообще полагался: в слоте либо в свободном цикле).

Прибор только ЧИТАЕТ. Всегда выходит нулём: ненулевой код обёртка прочла бы как свою
поломку. Причины молчания печатаются в stderr — он уходит в лог обёртки.

    python3 scripts/lib/problem_queue_prefix.py --mode free \\
        --problems data/problems.json --tracker-dir nimbalyst-local/tracker \\
        --ledger data/claude_runs.jsonl --starve-rc 0 --cockpit-card ""
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

MODE_OFF, MODE_FREE, MODE_EVERY4 = "off", "free", "every4"
MODES = (MODE_OFF, MODE_FREE, MODE_EVERY4)

#: Каждый какой завершённый цикл — слот проблем в режиме ``every4``.
SLOT_PERIOD = 4

#: Коды сторожа голода: 0 — измерено, голода нет; 3 — находка (ADR-347).
STARVE_CLEAR, STARVE_FOUND = 0, 3

STATUS_OPEN = "OPEN"
CARD_READY = "backlog"

#: Сколько пропущенных записей назвать поимённо в stderr.
NAMED_SKIPS = 6


class NotMeasured(Exception):
    """Источник не прочитан — третий исход, не «очередь пуста»."""


def load_problems(path: Path) -> Dict[str, dict]:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise NotMeasured(f"нет {path}") from exc
    except (OSError, ValueError) as exc:
        raise NotMeasured(f"{path} не прочитан: {exc}") from exc
    problems = doc.get("problems") if isinstance(doc, dict) else None
    if not isinstance(problems, dict):
        raise NotMeasured(f"в {path} нет словаря problems")
    return {str(k): v for k, v in problems.items() if isinstance(v, dict)}


#: Исходы чтения статуса карточки.
READ_OK, READ_ABSENT, READ_UNMEASURED = "measured", "absent", "unmeasured"

#: Закрытая карточка: кандидат ТОЛЬКО когда её Problem открыта повторно.
CARD_DONE = "done"

#: Где карточки лежат относительно корня репозитория (для чтения у ref).
TRACKER_REL = "nimbalyst-local/tracker"

GIT_TIMEOUT_S = 20


def status_from_text(text: str) -> Optional[str]:
    """Статус из YAML-шапки карточки. Строка в теле ничего не значит."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.startswith("status:"):
            return line.split(":", 1)[1].strip().strip("'\"") or None
    return None


def tree_reader(tracker_dir: Path) -> Callable[[str], Tuple[Optional[str], str]]:
    """Читатель статуса из каталога на диске (сцены; режим `--ref ""`)."""
    def read(name: str) -> Tuple[Optional[str], str]:
        card = Path(tracker_dir) / name
        if not card.is_file():
            return None, READ_ABSENT
        try:
            return status_from_text(card.read_text(encoding="utf-8", errors="replace")), READ_OK
        except OSError:
            return None, READ_UNMEASURED
    return read


def ref_reader(repo_root: Path, ref: str) -> Callable[[str], Tuple[Optional[str], str]]:
    """Читатель статуса у git-ref. Только `rev-parse`/`cat-file`/`show` — ничего не пишет.
    Ref не разрешается ⇒ КАЖДАЯ карточка «не измерена» (а не «отсутствует»)."""
    def git(*args: str) -> Tuple[int, str]:
        try:
            proc = subprocess.run(["git", "-C", str(repo_root), *args], capture_output=True,
                                  text=True, timeout=GIT_TIMEOUT_S)
            return proc.returncode, proc.stdout
        except Exception:  # noqa: BLE001 — нет git / таймаут: третий исход, не «нет карточки»
            return 255, ""
    ref_ok = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")[0] == 0

    def read(name: str) -> Tuple[Optional[str], str]:
        if not ref_ok:
            return None, READ_UNMEASURED
        spec = f"{ref}:{TRACKER_REL}/{name}"
        if git("cat-file", "-e", spec)[0] != 0:
            return None, READ_ABSENT
        rc, out = git("show", spec)
        if rc != 0:
            return None, READ_UNMEASURED
        return status_from_text(out), READ_OK
    return read


def card_status(card: Path) -> Optional[str]:
    """Статус из YAML-шапки карточки НА ДИСКЕ. Строка в теле ничего не значит."""
    try:
        lines = card.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.startswith("status:"):
            return line.split(":", 1)[1].strip().strip("'\"") or None
    return None


def resolve_card(card_path: Any, tracker_dir: Path) -> Optional[Path]:
    """Карточка ищется по ИМЕНИ в названном каталоге, а не по записанному пути:
    реестр хранит путь прод-дерева, а цикл работает в своём."""
    if not card_path:
        return None
    name = Path(str(card_path)).name
    if not name.endswith(".md"):
        name += ".md"
    card = Path(tracker_dir) / name
    return card if card.is_file() else None


def count_completed_cycles(ledger: Path) -> int:
    """Завершённые циклы оркестратора. Нечитаемая строка пропускается и счёт не
    двигает; нечитаемый файл — NotMeasured (слот не назначаем наугад)."""
    try:
        text = Path(ledger).read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError as exc:
        raise NotMeasured(f"нет {ledger}") from exc
    except OSError as exc:
        raise NotMeasured(f"{ledger} не прочитан: {exc}") from exc
    n = 0
    for line in text.splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("label") == "orchestrator" and rec.get("cause") == "ok":
            n += 1
    return n


def is_slot(completed: int) -> bool:
    return completed > 0 and completed % SLOT_PERIOD == 0


def card_name(card_path: Any) -> Optional[str]:
    if not card_path:
        return None
    name = Path(str(card_path)).name
    return name if name.endswith(".md") else name + ".md"


def select(problems: Dict[str, dict], tracker_dir: Path,
           reader: Optional[Callable[[str], Tuple[Optional[str], str]]] = None,
           ) -> Tuple[Optional[dict], List[str]]:
    """(выбранная запись с ключом ``card``, причины пропуска остальных OPEN).

    ``reader`` отвечает (статус, исход чтения) по ИМЕНИ карточки; умолчание — дерево.
    Причина пропуска начинается с метки исхода — по ней считается недоставленное."""
    read = reader or tree_reader(tracker_dir)
    ready: List[dict] = []
    skipped: List[str] = []
    for key, p in problems.items():
        if p.get("status") != STATUS_OPEN:
            continue
        pid = str(p.get("problem_id") or key)
        name = card_name(p.get("card_path"))
        if name is None:
            skipped.append(f"{READ_ABSENT}: {pid}: у записи нет карточки")
            continue
        st, state = read(name)
        if state == READ_ABSENT:
            skipped.append(f"{READ_ABSENT}: {pid}: карточки {name} нет там, где читает сессия")
            continue
        if state != READ_OK:
            skipped.append(f"{READ_UNMEASURED}: {pid}: статус {name} не прочитан")
            continue
        # Problem открыта ПОВТОРНО, а карточка осталась `done` (замер 22–27.12): работы по
        # открытой Problem нет ни у кого. Такая карточка — кандидат, и префикс велит
        # первым делом вернуть её в backlog. В `done` этот прибор не ведёт никогда.
        stale_done = st == CARD_DONE and bool(p.get("reopened_at"))
        if st != CARD_READY and not stale_done:
            skipped.append(f"busy: {pid}: карточка {name} в статусе {st or 'не назван'}")
            continue
        ready.append({"problem_id": pid, "card": name, "stale_done": stale_done,
                      "severity": str(p.get("severity") or ""),
                      "first_seen": str(p.get("first_seen") or ""),
                      "occurrences": p.get("occurrences")})
    ready.sort(key=lambda r: (r["severity"] != "CRITICAL", r["first_seen"] or "9", r["problem_id"]))
    return (ready[0] if ready else None), skipped


def _to_int(raw: Any) -> Optional[int]:
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return None


def build_prefix(*, mode: str, problems_path: Path, tracker_dir: Path, ledger: Path,
                 starve_rc: Any, cockpit_card: str,
                 reader: Optional[Callable[[str], Tuple[Optional[str], str]]] = None,
                 ) -> Tuple[str, List[str]]:
    """(префикс, заметки для лога). Чистая функция от названных входов."""
    notes: List[str] = []
    if mode not in MODES:
        return "", [f"режим {mode!r} не объявлен — молчу (объявлены: {', '.join(MODES)})"]
    if mode == MODE_OFF:
        return "", ["режим off"]
    if (cockpit_card or "").strip():
        return "", ["пульт выдал запись — очередь проблем в этом цикле не называется"]

    rc = _to_int(starve_rc)
    free = rc == STARVE_CLEAR
    slot = False
    if mode == MODE_EVERY4:
        try:
            completed = count_completed_cycles(ledger)
            slot = is_slot(completed)
            notes.append(f"завершённых циклов {completed}, слот={'да' if slot else 'нет'}")
        except NotMeasured as exc:
            notes.append(f"счёт циклов НЕ ИЗМЕРЕН ({exc}) — слот не назначен")
    if not slot and not free:
        notes.append(f"цикл не свободен (код сторожа голода {starve_rc!r}) — молчу")
        return "", notes

    try:
        problems = load_problems(problems_path)
    except NotMeasured as exc:
        return (f"ШАГ 0a-ПРОБЛЕМЫ НЕ ИЗМЕРЕН: {exc}. Это НЕ «повторяющихся сбоев нет» — "
                f"очередь Problem-карточек спросить было нечем. "), notes

    chosen, skipped = select(problems, tracker_dir, reader)
    for s in skipped[:NAMED_SKIPS]:
        notes.append("пропуск — " + s)
    if len(skipped) > NAMED_SKIPS:
        notes.append(f"…и ещё {len(skipped) - NAMED_SKIPS} пропуск(ов)")
    unmeasured = sum(1 for s in skipped if s.startswith(READ_UNMEASURED + ":"))
    absent = sum(1 for s in skipped if s.startswith(READ_ABSENT + ":"))
    tail = (f"Ещё {absent} Problem-карточ(ка/ек) НЕ ДОСТАВЛЕНЫ туда, где читает сессия "
            f"(есть в реестре, нет на origin) — в хронике назови это число. " if absent else "")
    if chosen is None:
        if unmeasured:
            return (f"ШАГ 0a-ПРОБЛЕМЫ НЕ ИЗМЕРЕН: статус {unmeasured} карточ(ки/ек) не прочитан "
                    f"(ref не разрешён либо git не ответил). Это НЕ «очередь пуста». " + tail), notes
        notes.append("кандидатов нет")
        return tail, notes

    what = (f"карточка nimbalyst-local/tracker/{chosen['card']} "
            f"(problem_id {chosen['problem_id']}, проба problem_absent:{chosen['problem_id']})")
    rules = ("Порядок: захват шагом 0b; причина через problem_store.record_rca; лекарство вне "
             "разрешённого списка => найди УЖЕ открытую needs-owner карточку о том же предмете и "
             "впиши её имя, вторую НЕ заводи и владельца повторно НЕ уведомляй; Problem-карточка "
             "=> blocked, НЕ done. В хронике назови problem_id и исход. ")
    if slot:
        head = (f"ШАГ 0a-ПРОБЛЕМЫ — СЛОТ (решение владельца, режим every4): в ЭТОМ цикле первой "
                f"берётся {what}. Этот префикс в этом и ТОЛЬКО этом цикле старше шага 0a-ГОЛОД: "
                f"голодающий приказ назови в хронике и оставь следующему циклу. ")
    else:
        head = (f"ШАГ 0a-ПРОБЛЕМЫ — цикл свободен: если после шагов (1)-(2) явных заданий нет, "
                f"раньше прочего backlog берётся {what}. Приказы владельца и очередь этот префикс "
                f"НЕ опережает. ")
    if chosen.get("stale_done"):
        head += ("ВНИМАНИЕ: Problem открыта ПОВТОРНО, а эта карточка стоит done — первым делом "
                 "верни её в backlog (done→backlog), прежнюю запись о закрытии НЕ стирай. ")
    return head + rules + tail, notes


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Префикс промпта: очередь Problem-карточек")
    ap.add_argument("--mode", default=MODE_OFF)
    ap.add_argument("--problems", required=True)
    ap.add_argument("--tracker-dir", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--repo-root", default="")
    ap.add_argument("--ref", default="origin/main",
                    help='git-ref, у которого читается статус карточки; "" — читать дерево')
    ap.add_argument("--starve-rc", default="")
    ap.add_argument("--cockpit-card", default="")
    try:
        args = ap.parse_args(argv)
        reader = None
        if args.ref and args.mode in (MODE_FREE, MODE_EVERY4):
            root = Path(args.repo_root) if args.repo_root else Path(args.tracker_dir).resolve().parents[1]
            reader = ref_reader(root, args.ref)
        prefix, notes = build_prefix(reader=reader,
            mode=args.mode, problems_path=Path(args.problems), tracker_dir=Path(args.tracker_dir),
            ledger=Path(args.ledger), starve_rc=args.starve_rc, cockpit_card=args.cockpit_card)
    except SystemExit:
        # argparse вышел сам: для обёртки это «НЕ ИЗМЕРЕН», а не тишина и не её поломка.
        sys.stdout.write("ШАГ 0a-ПРОБЛЕМЫ НЕ ИЗМЕРЕН: прибор вызван с неразобранными аргументами. ")
        return 0
    except Exception as exc:  # noqa: BLE001 — молчание читалось бы как «сбоев нет»
        sys.stdout.write(f"ШАГ 0a-ПРОБЛЕМЫ НЕ ИЗМЕРЕН: прибор упал ({type(exc).__name__}: {exc}). ")
        return 0
    for n in notes:
        print("problem-queue: " + n, file=sys.stderr)
    sys.stdout.write(prefix)
    return 0


if __name__ == "__main__":
    sys.exit(main())
