"""Deterministic, local global search over Studio OS objects (ADR-495). No AI, no external service.
Indexes projects / decisions / tasks / research / releases / handoffs from canonical sources and returns
typed references for a substring/keyword query (e.g. "Position Passport")."""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

#: Потолок ЧИСЛА ОБЪЕКТОВ-решений в индексе. `None` = рода не урезаем, и это
#: НЕ украшение: до ADR-1201 здесь стоял литерал `600` прямо в срезе
#: `sorted(dec.glob("ADR-*.md"))[:600]`, и он МОЛЧА выбрасывал решения, не попавшие
#: в первые шестьсот ЛЕКСИКОГРАФИЧЕСКОГО порядка. Замер 2026-12-06: файлов решений
#: **1055**, в индекс входило **600**, выбрасывалось **455 (43,1 %)** — без счётчика,
#: без причины и без третьего исхода (инв. #17). `ADR-494` («canonical repository and
#: deployment policy») стои́т на позиции **634** и был невидим глобальному поиску,
#: поэтому положительный контроль `test_search_finds_cross_object_history` краснел на
#: чистом `origin/main`: тест ловил РЕАЛЬНУЮ слепоту памяти компании, а не себя.
#:
#: Значение остаётся ВЫРАЗИМЫМ нарочно — чтобы у запрета была обратная половина:
#: поставь число, и `build_index(census=…)` обязан НАЗВАТЬ урезание
#: (`dropped_by_cap`). Тишина невозможна в обе стороны.
DECISION_CAP: int | None = None

#: Рода объектов, у которых урезание ОБЪЯВЛЕНО и считается. Перечень замкнут:
#: новый род, урезанный молча, этой переписью не виден (сказано вслух).
CENSUSED_KINDS = ("decision",)


def _read(p):
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def _read_or_none(p):
    """Прочитанный текст либо `None` = НЕ ПРОЧИТАНО. Отдельное значение, а не `""`:
    пустой файл и нечитаемый файл — разные наблюдения (инв. #17), а `_read` их
    сливает и потому для переписи не годится."""
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return None


def build_index(*, census: dict | None = None) -> list[dict]:
    """Each item: {type, id, title, ref, text}. Cheap to rebuild; not persisted.

    `census` — необязательный словарь, который функция ЗАПОЛНЯЕТ замером своего же
    обхода: `{<род>: {"on_disk", "indexed", "dropped_by_cap", "unreadable", "cap"}}`.
    Три исхода различимы (инв. #17): объект в индексе · объект ВЫБРОШЕН объявленным
    потолком (число названо) · файл НЕ ПРОЧИТАН (назван отдельно и в индекс не
    попадает по ТЕЛУ, но попадает по имени — заголовок берётся из `stem`).
    Вызывающий, которому перепись не нужна, получает прежнее поведение одним
    аргументом по умолчанию.
    """
    idx: list[dict] = []
    tally: dict[str, dict] = {}
    # projects
    try:
        reg = json.loads((REPO / "data" / "studio_projects.json").read_text(encoding="utf-8"))
        for p in reg.get("projects", []):
            idx.append({"type": "project", "id": p["project_id"], "title": p["name"],
                        "ref": "data/studio_projects.json", "text": p.get("purpose", "")})
    except (OSError, ValueError, KeyError):
        pass
    # decisions (title from filename + first heading); index the INDEX rows too
    dec = REPO / "docs" / "decisions"
    if dec.exists():
        on_disk = sorted(dec.glob("ADR-*.md"))
        taken = on_disk if DECISION_CAP is None else on_disk[:DECISION_CAP]
        unreadable = 0
        for f in taken:
            t = _read_or_none(f)
            if t is None:
                unreadable += 1
                t = ""
            m = re.search(r"^#\s*(.+)$", t, re.M)
            head = m.group(1).strip() if m else f.stem
            parts = f.stem.split("-")
            idx.append({"type": "decision", "id": (parts[0] + "-" + parts[1]) if len(parts) > 1 else f.stem,
                        "title": head, "ref": f"docs/decisions/{f.name}", "text": head + " " + t[:800]})
        tally["decision"] = {"on_disk": len(on_disk), "indexed": len(taken),
                             "dropped_by_cap": len(on_disk) - len(taken),
                             "unreadable": unreadable, "cap": DECISION_CAP}
    # session reports / handoff prose (where recent concepts like "Position Passport" are described)
    rev = REPO / "docs" / "studio_shell_visual_review"
    if rev.exists():
        for f in sorted(rev.glob("*.md")):
            idx.append({"type": "report", "id": f.stem, "title": f.stem.replace("_", " "),
                        "ref": f"docs/studio_shell_visual_review/{f.name}", "text": _read(f)})
    # drafts (proposed decisions)
    dr = dec / "drafts"
    if dr.exists():
        for f in sorted(dr.glob("*.md")):
            idx.append({"type": "decision-draft", "id": f.stem, "title": f.stem,
                        "ref": f"docs/decisions/drafts/{f.name}", "text": _read(f)[:400]})
    # tasks (tracker board rows)
    board = REPO / "nimbalyst-local" / "tracker" / "_BOARD.md"
    if board.exists():
        for ln in _read(board).splitlines():
            if "inbox-" in ln or "own-" in ln or "agent-" in ln:
                idx.append({"type": "task", "id": ln.strip()[:60], "title": ln.strip()[:100],
                            "ref": "nimbalyst-local/tracker/_BOARD.md", "text": ln.strip()})
    # research
    rdir = REPO / "research"
    if rdir.exists():
        for f in sorted(rdir.glob("*.md")):
            idx.append({"type": "research", "id": f.stem, "title": f.stem,
                        "ref": f"research/{f.name}", "text": _read(f)[:400]})
    # releases (golive + changelog)
    for rel in ("PROJECT_CONTROL/11_CHANGELOG.md", "data/golive_status.json"):
        p = REPO / rel
        if p.exists():
            idx.append({"type": "release", "id": rel, "title": rel, "ref": rel, "text": _read(p)[:400]})
    # handoffs
    ho = REPO / "data" / "studio_handoffs.jsonl"
    if ho.exists():
        for ln in _read(ho).splitlines():
            if ln.strip():
                idx.append({"type": "handoff", "id": ln[:40], "title": "handoff",
                            "ref": "data/studio_handoffs.jsonl", "text": ln})
    if census is not None:
        for kind in CENSUSED_KINDS:
            # Каталога нет ⇒ это НЕ ИЗМЕРЕНО с названной причиной, а не ноль объектов:
            # «решений в репозитории ноль» и «каталог решений не прочитан» — разные
            # наблюдения, и ноль здесь был бы ответом о мире, которого обход не видел.
            census[kind] = tally.get(kind) or {
                "on_disk": None, "indexed": 0, "dropped_by_cap": None,
                "unreadable": None, "cap": DECISION_CAP,
                "unmeasured": f"каталог рода {kind!r} не прочитан: {dec}"}
    return idx


def search(query: str, *, limit: int = 20, index=None) -> list[dict]:
    q = (query or "").strip().lower()
    if not q:
        return []
    terms = [t for t in re.split(r"\s+", q) if t]
    idx = index if index is not None else build_index()
    scored = []
    for it in idx:
        hay = (str(it.get("title", "")) + " " + str(it.get("text", ""))).lower()
        score = sum(hay.count(t) for t in terms)
        # require all terms present (AND) for precision
        if all(t in hay for t in terms) and score:
            scored.append((score, it))
    scored.sort(key=lambda s: -s[0])
    return [{"type": it["type"], "id": it["id"], "title": it["title"], "ref": it["ref"], "score": sc}
            for sc, it in scored[:limit]]
