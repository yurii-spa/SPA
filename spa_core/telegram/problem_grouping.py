"""spa_core/telegram/problem_grouping.py — одна тревога на Problem, эскалация слышна.

**Зачем.** `system_critical` уходил в `push_policy` БЕЗ `dedup_key`: один толчок на вход
в CRITICAL и тишина, пока класс «плох». Сводное состояние CRITICAL непрерывно неделями
(замер 27.12: с 12.12 без единого выхода), поэтому НОВАЯ критическая проверка внутри
этого окна до владельца не доходила вовсе, а Problem в сообщении не назван.

**Что здесь.** Чистые функции, ни одной отправки и ни одной записи:

* :func:`plan` — что делать с тревогой: ``push`` (добавилось критическое, Problem
  открыта повторно либо выросла тяжесть), ``keep`` (то же самое — тишина) или
  ``rekey`` (набор УСТОЙЧИВО сузился — молча запомнить меньший набор, чтобы ВОЗВРАТ
  ушедшей проверки снова был слышен).
* :func:`group_block` — блок «Problem · с какого дня · сколько раз · карточка».
* :func:`changes` — что добавилось и что ушло относительно прошлой тревоги.

**Три ошибки первой редакции (spa-telegram-action-03), исправленные здесь.**

1. Снижение тяжести Problem (CRITICAL → WARNING) меняло отпечаток эпизода и слалось как
   эскалация. Теперь тяжесть — РАНГ, и новым считается только рост.
2. При сужении набора ключ оставался прежним НАВСЕГДА, поэтому проверка, ушедшая и
   вернувшаяся через неделю внутри того же плохого эпизода, молчала — потерянная
   эскалация. Теперь устойчивое сужение (два прогона подряд) запоминается молча.
3. Частичное выздоровление не называлось нигде. Теперь оно названо строкой «ушло» в
   следующей тревоге; отдельного сообщения по-прежнему нет — RESOLVED только при полном
   выходе из CRITICAL, как было.

Срочные ключи (`kill_switch`, `depeg_held`, …) сюда не приходят. Сбой здесь не имеет
права заглушить тревогу — вызывающий обязан при исключении слать по-старому.
"""
from __future__ import annotations

import html
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

STATUS_OPEN = "OPEN"

#: Сколько Problem назвать поимённо; остальные СЧИТАЮТСЯ и число печатается.
MAX_NAMED = 5

ACTION_PUSH, ACTION_KEEP, ACTION_REKEY = "push", "keep", "rekey"

_IDS, _EPISODES = "ids=", "problems="
_RANK = {"CRITICAL": 2, "WARNING": 1}


def _clean(text: object) -> str:
    """Запятая, точка с запятой и ``@`` — разделители ключа; чужой символ не должен
    ломать разбор молча."""
    return str(text or "").replace(",", "_").replace(";", "_").replace("@", "_")


def episode_of(problem: dict) -> Tuple[str, int]:
    """(эпизод, ранг тяжести). Эпизод — id + момент повторного открытия, а если его не
    было — первое наблюдение. Дрейф счётчиков эпизод не меняет."""
    pid = _clean(problem.get("problem_id"))
    since = _clean(problem.get("reopened_at") or problem.get("first_seen"))
    return f"{pid}@{since}", _RANK.get(str(problem.get("severity") or "").upper(), 0)


def open_problems(problem_records: Optional[dict], sources: Sequence[str]) -> List[dict]:
    """Открытые Problem названных источников, в стабильном порядке."""
    if not isinstance(problem_records, dict):
        return []
    out = [p for p in problem_records.values()
           if isinstance(p, dict) and p.get("status") == STATUS_OPEN
           and p.get("problem_id") and p.get("source") in sources]
    return sorted(out, key=lambda p: (str(p.get("first_seen") or ""), str(p["problem_id"])))


def parse_key(key: Optional[str]) -> Optional[Tuple[Set[str], Dict[str, int]]]:
    """Разобрать ключ СВОЕГО формата в (проверки, {эпизод: ранг}). Чужой либо пустой
    ⇒ None (третий исход)."""
    if not key or not isinstance(key, str) or not key.startswith(_IDS) or ";" not in key:
        return None
    ids_part, _, ep_part = key.partition(";")
    if not ep_part.startswith(_EPISODES):
        return None
    ids = {x for x in ids_part[len(_IDS):].split(",") if x}
    eps: Dict[str, int] = {}
    for item in ep_part[len(_EPISODES):].split(","):
        if not item:
            continue
        ep, _, rank = item.rpartition("@")
        if not ep or not rank.isdigit():
            return None
        eps[ep] = max(eps.get(ep, 0), int(rank))
    return ids, eps


def render_key(ids: Iterable[str], episodes: Dict[str, int]) -> str:
    eps = ",".join(f"{ep}@{rank}" for ep, rank in sorted(episodes.items()))
    return f"{_IDS}{','.join(sorted(set(ids)))};{_EPISODES}{eps}"


def _current(critical_ids: Iterable[str], problems: Sequence[dict]) -> Tuple[Set[str], Dict[str, int]]:
    ids = {_clean(i) for i in critical_ids if i}
    eps: Dict[str, int] = {}
    for p in problems:
        ep, rank = episode_of(p)
        eps[ep] = max(eps.get(ep, 0), rank)
    return ids, eps


def plan(critical_ids: Iterable[str], problems: Sequence[dict], previous_key: Optional[str],
         previous_run_ids: Optional[Iterable[str]] = None) -> Tuple[Optional[str], str]:
    """(ключ дедупа, действие).

    * критических нет ⇒ ``(None, keep)``: тревожить нечем, RESOLVED шлёт вызывающий;
    * прежний ключ чужого формата (в т.ч. пусто до первого выката) ⇒ ``push`` — один
      ожидаемый повтор на выкате, как у ``agent_health_critical``;
    * добавилась проверка, появился эпизод либо вырос ранг ⇒ новый ключ, ``push``;
    * набор тот же ⇒ прежний ключ, ``keep``;
    * набор сузился: если критические проверки ПРОШЛОГО прогона равны нынешним (сужение
      держится второй прогон) ⇒ меньший ключ, ``rekey`` (запомнить МОЛЧА); иначе
      прежний ключ, ``keep`` — однопрогонный провал не забывается и возврат не звучит.
    """
    ids, eps = _current(critical_ids, problems)
    if not ids:
        return None, ACTION_KEEP
    fresh = render_key(ids, eps)
    prev = parse_key(previous_key)
    if prev is None:
        return fresh, ACTION_PUSH
    prev_ids, prev_eps = prev
    grew = bool(ids - prev_ids) or any(rank > prev_eps.get(ep, -1) for ep, rank in eps.items())
    if grew:
        return fresh, ACTION_PUSH
    if fresh == previous_key:
        return previous_key, ACTION_KEEP
    settled = previous_run_ids is not None and {_clean(i) for i in previous_run_ids if i} == ids
    if settled:
        return fresh, ACTION_REKEY
    return previous_key, ACTION_KEEP


def changes(critical_ids: Iterable[str], problems: Sequence[dict],
            previous_key: Optional[str]) -> Tuple[List[str], List[str]]:
    """(добавилось, ушло) относительно прежнего ключа — для тела сообщения."""
    prev = parse_key(previous_key)
    if prev is None:
        return [], []
    ids, eps = _current(critical_ids, problems)
    prev_ids, prev_eps = prev
    added = sorted(ids - prev_ids)
    for p in problems:
        ep, rank = episode_of(p)
        if ep not in prev_eps:
            added.append(f"Problem {p['problem_id']}"
                         + (" (открыта повторно)" if p.get("reopened_at") else ""))
        elif rank > prev_eps[ep]:
            added.append(f"Problem {p['problem_id']} (тяжесть выросла)")
    gone = sorted(prev_ids - ids)
    gone += [f"Problem {ep.split('@', 1)[0]}" for ep in sorted(set(prev_eps) - set(eps))]
    return added, gone


def _card_name(problem: dict) -> str:
    raw = str(problem.get("card_path") or "")
    name = raw.replace("\\", "/").rsplit("/", 1)[-1]
    return name or "карточки нет"


def group_block(problems: Sequence[dict], *, max_named: int = MAX_NAMED) -> str:
    """Блок тела: по одной строке на problem_id. Пусто ⇒ пустая строка."""
    if not problems:
        return ""
    lines = ["<b>Это уже известные Problem (повтор, не новое):</b>"]
    for p in problems[:max_named]:
        since = str(p.get("reopened_at") or p.get("first_seen") or "")[:10] or "дата не записана"
        seen = p.get("occurrences")
        seen_txt = f"{seen} набл." if isinstance(seen, int) else "счёт не записан"
        mark = "повторно с" if p.get("reopened_at") else "с"
        # Идентификатор и ссылка — данные из файлов: в HTML-сообщение идут экранированными.
        # Ссылка «безопасная»: только ИМЯ файла карточки в трекере — ни пути на диске,
        # ни адреса в сети, ни имени машины.
        lines.append(f"• <code>{html.escape(str(p['problem_id']))}</code> — {mark} "
                     f"{html.escape(since)}, {seen_txt}, карточка: "
                     f"<code>{html.escape(_card_name(p))}</code>")
    if len(problems) > max_named:
        lines.append(f"…и ещё {len(problems) - max_named}")
    return "\n".join(lines)
