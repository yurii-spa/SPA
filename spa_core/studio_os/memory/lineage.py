"""Lineage — IDEA → RFC/research → DECISION → TASK → IMPLEMENTATION → TEST/EVIDENCE → RELEASE → OUTCOME.

Derived on demand from identifiers that ALREADY exist (no mass migration of history):
    decision      the ADR file (docs/decisions/ or the Bridge's docs/adr/)
    idea          docs/ideas notes and the ADR's own «Context» that name an owner directive / idea
    tasks         tracker cards whose text cites the ADR id
    implementation commits on origin/main (full mirror clone) or the Bridge repo whose message cites it
    tests         test files touched by those commits
    release       SPA: on origin/main ⇒ delivered; in the production tree ⇒ the code sync's origin_main
                  contains it. Bridge: release tags containing the commit.
    outcome       later journal entries citing it; SUPERSEDED/REJECTED from the truth layer
Each link carries an origin: EXPLICIT (the id is written in the linked record) or HEURISTIC (a name
match). The older overlay `spa_core.studio_os.links` (ADR-497) is merged in when a record exists.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from . import sources as src

#: the production code sync's own record of which origin/main the prod tree carries (an environment door —
#: injectable so a test never reads the host's production state)
SYNC_STATUS = Path.home() / "Documents" / "SPA_Claude" / "data" / "code_sync_status.json"


def _sync_status_path() -> Path:
    return Path(os.environ.get("SPA_MEMORY_SYNC_STATUS") or SYNC_STATUS)


def _git(repo: Path, *args: str, timeout: float = 20.0) -> Optional[str]:
    try:
        p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def _history_capability(repo: Path) -> Dict:
    """Способен ли клон `repo` отвечать на вопрос об ИСТОРИИ — спрашивается ПЕРВЫМ (ADR-1228).

    Три вопроса родословной ниже суть вопросы об истории: `git log <ref> --grep=<ADR>`
    (чем решение реализовано), `merge-base --is-ancestor` (доехало ли оно до прод-дерева)
    и `tag --contains` (в каком релизе Bridge). **На усечённом графе все три отвечают
    кодом возврата 0 и молча не тем:** граница усечения считается беспарентной, истории
    за ней нет вовсе.

    Корень здесь — ДВЕРЬ ОКРУЖЕНИЯ (`SPA_MEMORY_ROOT_SPA`, :func:`sources.roots`), а не
    константа: умолчание `~/Documents/SPA_mirror` полное, но подмена переменной
    переворачивала ответы МОЛЧА, и никакой сторож этого не говорил.

    Цена ИЗМЕРЕНА дифференциально 2026-12-09 (цикл #1393; одни и те же байты, РАЗНЫЕ
    корни — полное зеркало против worktree прод-клона, который УСЕЧЁН: достижимо 9
    коммитов против 28 619):

    | предмет | полное зеркало | усечённый корень |
    |---|---|---|
    | `ADR-1220` | 1 коммит · `delivered_to_origin_main=True` · `in_production_tree=True` | **0 коммитов · «no commit cites this decision — release UNKNOWN»** |
    | `ADR-1176` | 1 коммит · 3 теста · доставлено | **0 · 0 · release UNKNOWN** |
    | `ADR-918`  | **7** коммитов · **11** тестов | **1 · 1**, и ответ НЕПУСТ — то есть похож на верный |

    Третья строка опаснее первых двух: пустой ответ хотя бы странен, а непустой не
    вызывает вопросов вовсе. И читатель у этой лжи самый дорогой из возможных —
    `assembler.assemble()`, то есть память компании, которую `CLAUDE.md` велит
    спрашивать КАЖДОЙ сессии: ДОСТАВЛЕННОЕ решение читается как нереализованное.

    Дверь способности ЕДИНСТВЕННАЯ — шов ADR-918
    (:func:`spa_core.monitoring.acceptance_tree_lineage.history_completeness`). Своей
    копии здесь нет намеренно: разойдись она со швом — родословная пускала бы через себя
    ровно те клоны, из-за которых дверь понадобилась. Ввоз ленивый (`memory` не зависит
    от `monitoring` на импорте), и **отсутствие шва — тоже НЕ ИЗМЕРЕНО с названной
    причиной**, а не молчаливый возврат к доверию любому графу.

    Клон при этом НЕ ПОДМЕНЯЕТСЯ: подставить зеркало вместо названного корня значило бы
    ответить о родословной ДРУГОГО репозитория, не сказав об этом, — хуже ошибки
    (§ поправка #1031 в `.claude/rules/deployment.md`). Выбор корня ПЕЧАТАЕТСЯ в любом
    исходе, включая «измерено и клон полон».

    Три исхода различимы (инв. #17): клон ПОЛНЫЙ · клон УСЕЧЁН (или git не ответил) ·
    шов НЕ ВВЕЗЁН — и последние два несут причину.
    """
    try:
        from spa_core.monitoring.acceptance_tree_lineage import history_completeness
    except Exception as exc:  # noqa: BLE001 — «шва нет» это НЕ ИЗМЕРЕНО, не «клон годен»
        return {"state": "unmeasured", "repo": str(repo),
                "reason": (f"дверь способности клона не ввезена ({exc}): способен ли {repo} "
                           f"ответить об истории решения, НЕ ИЗМЕРЕНО")}
    verdict = history_completeness(repo)
    state = verdict.get("state")
    if state == "complete":
        return {"state": "complete", "repo": str(repo),
                "reachable_from_head": verdict.get("reachable_from_head")}
    return {"state": "shallow" if state == "shallow" else "unmeasured", "repo": str(repo),
            "reason": (f"{verdict.get('reason') or state}. "
                       f"`git log --grep` и `merge-base --is-ancestor` на таком графе "
                       f"ответили бы ПУСТО кодом 0, и «решение не реализовано» стало бы "
                       f"неотличимо от «коммиты за границей усечения»")}


def _find_decision(adr: str) -> Optional[Dict]:
    rs = src.roots()
    for root, rel in (("spa", "docs/decisions"), ("bridge", "docs/adr")):
        d = rs[root] / rel
        if not d.is_dir():
            continue
        for p in sorted(d.glob(f"{adr}-*.md")) + sorted(d.glob(f"{adr}.md")):
            return {"repo": root, "path": f"{rel}/{p.name}", "file": p}
    return None


def _mentions(root: str, pattern: str, needle: str, limit: int = 12) -> List[Dict]:
    base = src.roots()[root]
    out = []
    if not base.is_dir():
        return out
    rx = re.compile(re.escape(needle) + r"(?![\w.])")
    for p in sorted(base.glob(pattern)):
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = rx.search(t)
        if m:
            line = t[max(0, t.rfind("\n", 0, m.start()) + 1): t.find("\n", m.end()) if t.find("\n", m.end()) > 0 else None]
            out.append({"ref": f"{root}:{p.relative_to(base).as_posix()}", "excerpt": line.strip()[:200],
                        "origin": "EXPLICIT"})
            if len(out) >= limit:
                break
    return out


def lineage(adr: str) -> Dict:
    adr = adr.strip().upper()
    rs = src.roots()
    dec = _find_decision(adr)
    if dec is None:
        return {"subject": adr, "found": False, "status": "UNKNOWN",
                "note": "no decision file with this id in docs/decisions/ or the Bridge docs/adr/"}
    text = dec["file"].read_text(encoding="utf-8", errors="replace")
    from .truth import status_of_text
    out: Dict = {"subject": adr, "found": True,
                 "decision": {"ref": f"{dec['repo']}:{dec['path']}", "title": (re.search(r"^#\s*(.+)$", text, re.M) or [None, adr])[1],
                              "status": status_of_text(text) or "UNKNOWN", "origin": "EXPLICIT"}}
    ctx = re.search(r"(?is)##\s*(?:context|контекст)\s*\n(.{0,900})", text)
    directive = re.search(r"(?i)(owner directive[^.\n]{0,160}|решени[ея] владельца[^.\n]{0,160}|приказ[^.\n]{0,120})", text)
    out["idea"] = {"origin_text": directive.group(1).strip() if directive else None,
                   "context_excerpt": ctx.group(1).strip()[:500] if ctx else None,
                   "ideas": _mentions("spa", "docs/ideas/*.md", adr, 5),
                   "origin": "EXPLICIT" if directive else "UNKNOWN"}
    out["tasks"] = _mentions("spa", "nimbalyst-local/tracker/*.md", adr, 10)
    repo = rs[dec["repo"]]
    # Способность клона спрашивается ПЕРВЫМ, и ответ ПЕЧАТАЕТСЯ всегда (ADR-1228).
    # Вопросы выше — файловые, они измерены и при усечённом графе; три вопроса ниже — об
    # ИСТОРИИ, и на усечённом графе они отвечают пусто кодом 0.
    hist = _history_capability(repo)
    out["history"] = hist
    if hist["state"] != "complete":
        out["implementation"] = None          # None = наблюдения НЕТ, не «коммитов ноль»
        out["tests"] = None
        out["release"] = {"state": "unmeasured", "reason": hist["reason"]}
        out["outcome"] = {"journal": _mentions("spa", "docs/journal/2026-W*.md", adr, 6),
                          "status": out["decision"]["status"]}
        _merge_overlay(out, adr)
        return out
    log = _git(repo, "log", "--all" if dec["repo"] == "bridge" else "origin/main", f"--grep={adr}",
               "--format=%H|%cI|%s", "-n", "30") or ""
    commits = []
    for line in log.splitlines():
        h, d, s = (line.split("|", 2) + ["", ""])[:3]
        files = (_git(repo, "show", "--name-only", "--format=", h) or "").split()
        commits.append({"commit": h[:12], "date": d, "subject": s[:160], "files": len(files),
                        "tests": [f for f in files if "/tests/" in f or f.startswith("tests/")][:8],
                        "origin": "EXPLICIT"})
    out["implementation"] = commits
    out["tests"] = sorted({t for c in commits for t in c["tests"]})
    rel: Dict = {}
    if dec["repo"] == "spa" and commits:
        rel["delivered_to_origin_main"] = True
        try:
            sync = json.loads(_sync_status_path().read_text())
            synced = sync.get("origin_main")
            first = commits[-1]["commit"]
            anc = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", first, synced],
                                 capture_output=True).returncode == 0 if synced else None
            rel["in_production_tree"] = anc
            rel["production_sync"] = (synced or "")[:12]
        except (OSError, ValueError):
            rel["in_production_tree"] = None
    if dec["repo"] == "bridge" and commits:
        tags = _git(repo, "tag", "--contains", commits[-1]["commit"]) or ""
        rel["release_tags"] = [t for t in tags.split() if t.startswith("b")][:6]
    out["release"] = rel or {"note": "no commit cites this decision — release UNKNOWN"}
    outcome = _mentions("spa", "docs/journal/2026-W*.md", adr, 6)
    out["outcome"] = {"journal": outcome, "status": out["decision"]["status"]}
    _merge_overlay(out, adr)
    return out


def _merge_overlay(out: Dict, adr: str) -> None:
    """The older ADR-497 link overlay, when a record exists. Optional evidence — never authority."""
    try:
        from spa_core.studio_os.links import all_links
        overlay = {k: v for k, v in all_links().items() if adr in json.dumps(v)}
        if overlay:
            out["overlay_ADR_497"] = overlay
    except Exception:  # noqa: BLE001 — the overlay is optional evidence
        pass


def render(l: Dict) -> str:
    if not l.get("found"):
        return f"{l['subject']}: UNKNOWN — {l.get('note')}"
    L = [f"{l['subject']} — {l['decision']['title']} [{l['decision']['status']}] ({l['decision']['ref']})"]
    i = l["idea"]
    L.append("idea/origin: " + (i["origin_text"] or "UNKNOWN") + (f"; ideas: {[x['ref'] for x in i['ideas']]}" if i["ideas"] else ""))
    L.append(f"tasks: {len(l['tasks'])} card(s)" + (": " + ", ".join(t['ref'].split('/')[-1] for t in l['tasks'][:4]) if l["tasks"] else ""))
    # «НЕ ИЗМЕРЕНО» обязано звучать иначе, чем «ноль» (инв. #17): `None` здесь не
    # форматируется как пустой список, а называет причину — иначе усечённый клон
    # читался бы как «решение не реализовано». Выбор корня печатается всегда.
    hist = l.get("history") or {}
    if hist:
        L.append("history: " + (f"клон ПОЛНЫЙ {hist.get('repo')} "
                                f"(достижимо {hist.get('reachable_from_head')} коммит(ов))"
                                if hist.get("state") == "complete"
                                else f"НЕ ИЗМЕРЕНО — {hist.get('reason')}"))
    if l["implementation"] is None:
        L.append("implementation: НЕ ИЗМЕРЕНО (история клона недоступна)")
        L.append("tests: НЕ ИЗМЕРЕНО (история клона недоступна)")
    else:
        L.append(f"implementation: {len(l['implementation'])} commit(s)" +
                 (": " + ", ".join(f"{c['commit']} {c['date'][:10]}" for c in l["implementation"][:4]) if l["implementation"] else ""))
        L.append(f"tests: {', '.join(l['tests'][:5]) or 'none found'}")
    L.append(f"release: {l['release']}")
    L.append(f"outcome: {len(l['outcome']['journal'])} journal mention(s); status {l['outcome']['status']}")
    return "\n".join(L)
