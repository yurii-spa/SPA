"""Deterministic repo/promotion status (ADR-494) — answers CANONICAL / CANDIDATE / PRODUCTION and the
sync state so a persistent OS never has ambiguous code ownership. Network-free by default (reads local
refs); flags when the canonical ref may be stale vs the true remote. No CI platform, just a read model."""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROD = Path.home() / "Documents" / "SPA_Claude"
MIRROR = Path.home() / "Documents" / "SPA_mirror"
CANONICAL_REF = "origin/main"


def _git(args, cwd=REPO):
    try:
        r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, timeout=15)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def _sha(ref, cwd=REPO):
    return _git(["rev-parse", ref], cwd)


def _count(range_expr, cwd=REPO):
    out = _git(["rev-list", "--count", range_expr], cwd)
    try:
        return int(out)
    except (TypeError, ValueError):
        return None


#: Объявленный ПОРЯДОК клонов для вопроса ОБ ИСТОРИИ (`ahead`/`behind`). ПЕРВЫМ — дерево-
#: КАНДИДАТ: его HEAD и есть предмет, и только оно знает коммиты, которых на origin ещё нет;
#: молча подставить вместо него чужой граф было бы хуже ошибки — читатель не узнал бы, о чьей
#: истории ему ответили (§ поправка #1031 в `.claude/rules/deployment.md`). ВТОРЫМ — полное
#: зеркало origin. Выбор ПЕЧАТАЕТСЯ полем ``history_graph_asked``.
def _history_candidates(repo=None, mirror=None):
    cands = [Path(repo or REPO).resolve()]
    full = Path(mirror or MIRROR).resolve()
    if full not in cands:
        cands.append(full)
    return cands


def _history_graph(candidate_sha, canonical_sha, repo=None, mirror=None):
    """Какой клон ВПРАВЕ считать `ahead`/`behind` — и ПОЧЕМУ он. ``(клон|None, причина)``.

    **Цена незаданного вопроса ИЗМЕРЕНА** (цикл #1440, ADR-1270). ``REPO`` — клон, из
    которого запущен этот модуль, то есть на боевом Маке ПРОД-клон, а он УСЕЧЁН
    (`rev-parse --is-shallow-repository` = `true`, 14 границ). Замер дифференциальный, на
    живом входе — 37 HEAD'ов настоящих рабочих деревьев прод-клона, одна каноническая
    вершина `46ec1d69b`, та же дверь, два клона: совпали вердикты у **10**, ВЫДУМАНЫ у
    **27**, и у **15** из них выдуман сам ЯРЛЫК — истина `BEHIND` (`ahead=0`, дерево есть
    чистый ПРЕДОК, продвигать нечего), ответ усечённого клона `DIVERGED` с ненулевым
    `ahead`. Худший случай: `ahead` **23 272** против истины **0**; `behind` упирается в
    потолок усечения **50** против истины до **20 886**. Честное «не знаю» не срабатывает
    НИ РАЗУ: `rev-list --count` на усечённом графе выходит кодом **0** и отвечает не тем,
    а прежний третий исход (`_count` → ``None``) ловил только ОТКАЗ зова.

    Способность спрашивается ОДИН раз и ЕДИНСТВЕННОЙ дверью
    :func:`spa_core.owner_queue.origin_view.pick_history_clone` (шов ADR-1227 над ADR-918).
    Концов у вопроса ДВА — кандидат и канон, — и оба передаются ТОЙ ЖЕ двери (`also`):
    клон, знающий лишь один из них, ответил бы так же уверенно и так же мимо.

    Три исхода различимы (инв. #17): клон НАЗВАН · способного нет ⇒ ``None`` с причиной ·
    двери нет в дереве ⇒ ``None`` с причиной. Числа ни в одном из них не выдаются.
    """
    try:
        from spa_core.owner_queue.origin_view import Unmeasured, pick_history_clone
    except Exception as exc:  # noqa: BLE001 — «шва нет» это НЕ ИЗМЕРЕНО
        return None, (f"дверь способности клона не ввезена ({type(exc).__name__}: {exc}): "
                      f"способен ли хоть один объявленный клон посчитать ahead/behind, "
                      f"НЕ ИЗМЕРЕНО")
    try:
        graph, rejected = pick_history_clone(_history_candidates(repo, mirror), candidate_sha,
                                             also=(canonical_sha,))
    except Unmeasured as exc:
        return None, str(exc)
    except Exception as exc:  # noqa: BLE001 — любой отказ двери есть НЕ ИЗМЕРЕНО, не число
        return None, (f"дверь способности клона не ответила "
                      f"({type(exc).__name__}: {exc}) — НЕ ИЗМЕРЕНО")
    note = " · ".join(f"{Path(r).name} — {why}" for r, why in rejected)
    return graph, (f"отвергнуты: {note}" if note
                   else "первый клон объявленного порядка способен ответить")


def _remote_sha(timeout=8, cwd=REPO):
    try:
        r = subprocess.run(["git", "ls-remote", "origin", "main"], cwd=str(cwd),
                           capture_output=True, text=True, timeout=timeout)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.split()[0]
    except Exception:
        pass
    return None


def status(check_remote: bool = False, *, repo=None, mirror_repo=None, prod=None) -> dict:
    """Клоны — ВХОДЫ, а не окружение (тот же приём, что у времени: `.claude/rules/deployment.md`).

    Умолчания — прежние константы модуля, то есть боевой путь не меняется ни одним зовом;
    приёмка подаёт СВОИ деревья и поэтому мерит ИСХОД на настоящем git, не читая живой хост.
    """
    repo = Path(repo or REPO)
    mirror_root = Path(mirror_repo or MIRROR)
    prod_root = Path(prod or PROD)
    candidate = _sha("HEAD", repo)
    branch = _git(["rev-parse", "--abbrev-ref", "HEAD"], repo)
    canonical_local = _sha(CANONICAL_REF, repo)
    production = _sha("HEAD", cwd=prod_root) if prod_root.exists() else None
    mirror = _sha("HEAD", cwd=mirror_root) if mirror_root.exists() else None
    remote = _remote_sha(cwd=repo) if check_remote else None

    # candidate vs canonical (both in this tree's object db)
    # Вершины совпали ⇒ ahead/behind равны нулю ПО ТОЖДЕСТВУ, и графа для этого не нужно:
    # это ЗАМЕР нуля (доказательство — равенство sha), а не подстановка нуля вместо ответа.
    if candidate and canonical_local and candidate == canonical_local:
        ahead, behind, cand_state, cand_why = 0, 0, "IN_SYNC", None
        graph, graph_why = None, "не спрашивался: вершина кандидата и канон — один sha"
    elif not (candidate and canonical_local):
        ahead = behind = None
        cand_state = "UNKNOWN"
        cand_why = ("не прочитан sha " + ("кандидата" if not candidate else "канона")
                    + f" ({CANONICAL_REF}) — ahead/behind НЕ ИЗМЕРЕНО")
        graph, graph_why = None, cand_why
    else:
        graph, graph_why = _history_graph(candidate, canonical_local, repo, mirror_root)
        if graph is None:
            ahead = behind = None
            cand_state, cand_why = "UNKNOWN", graph_why
        else:
            ahead = _count(f"{canonical_local}..{candidate}", cwd=graph)
            behind = _count(f"{candidate}..{canonical_local}", cwd=graph)
            if ahead is None or behind is None:
                # ОТКАЗ зова на СПОСОБНОМ клоне — третий исход, а не ноль: `behind and not
                # ahead` прочитал бы ahead=None как измеренный ноль и напечатал бы BEHIND.
                cand_state = "UNKNOWN"
                cand_why = (f"`rev-list --count` на клоне {Path(graph).name} не ответил "
                            f"({'ahead' if ahead is None else 'behind'}) — НЕ ИЗМЕРЕНО")
            else:
                cand_why = None
                if ahead and behind:
                    cand_state = "DIVERGED"
                elif ahead:
                    cand_state = "AHEAD"  # commits not on canonical → promotion possible
                elif behind:
                    cand_state = "BEHIND"
                else:
                    cand_state = "IN_SYNC"

    # production vs canonical — cross-tree; compare by SHA equality (precise ancestry needs a shared objdb)
    if production and canonical_local:
        prod_state = "IN_SYNC" if production == canonical_local else "DIVERGED_OR_STALE"
    else:
        prod_state = "UNKNOWN"

    # canonical staleness vs the true remote (only if we checked)
    canonical_stale = (remote is not None and canonical_local is not None and remote != canonical_local)

    deployment_required = bool(candidate and production and candidate != production and cand_state in ("AHEAD", "DIVERGED"))
    # «Нужен ли деплой» стои́т на cand_state, поэтому НЕ ИЗМЕРЕННЫЙ cand_state обязан быть
    # различим от измеренного «не нужен» (инв. #17): False здесь означало бы «спросили и нет».
    deployment_unmeasured = (cand_why if cand_state == "UNKNOWN"
                             and candidate and production and candidate != production else None)

    # Release-state (PROPOSED ADR-500): CANONICAL vs STAGED (on-disk, autosync target) vs ACTIVE (running).
    # production.sha above is the production git HEAD — it is NOT what is executing (the autosync checks out
    # code paths without touching HEAD), so it must never be read as ACTIVE. The `release` block is the truth.
    from spa_core.studio_os.release_state import release_state
    release = release_state(canonical_local, prod=prod_root)
    # deployment is required whenever newer code is staged than is provably active (or ACTIVE is unproven).
    deployment_required = deployment_required or release["restart_would_activate"] or release["active_sha"] == "UNKNOWN"

    return {
        "schema": "studio-os/repo-status/1",
        "policy": "ADR-494 + ADR-500(PROPOSED)",
        "canonical": {"ref": CANONICAL_REF, "sha": canonical_local, "sha_short": (canonical_local or "")[:12],
                      "stale_vs_remote": canonical_stale, "remote_sha_short": (remote or "")[:12] if remote else None},
        "candidate": {"tree": str(repo), "branch": branch, "sha": candidate, "sha_short": (candidate or "")[:12],
                      "state_vs_canonical": cand_state, "ahead": ahead, "behind": behind,
                      "state_reason": cand_why,
                      "history_graph_asked": (Path(graph).name if graph else None),
                      "history_graph_note": graph_why},
        "production": {"tree": str(prod_root), "sha": production, "sha_short": (production or "")[:12],
                       "state_vs_canonical": prod_state,
                       "warning": "git HEAD only — NOT what is executing; see `release` for STAGED/ACTIVE"},
        "release": release,
        "mirror": {"tree": str(mirror_root), "sha_short": (mirror or "")[:12] if mirror else None},
        "deployment_required": deployment_required,
        "deployment_required_unmeasured": deployment_unmeasured,
        "promotion_path": "candidate → push_to_github.py → origin/main → autosync → owner-gated restart (ADR-494)",
        "rollback": "revert the offending commit on origin/main (never force-push); restore backup + restart for a hot agent",
        "note": "Network-free unless check_remote=True. Candidate AHEAD = commits await owner-gated promotion; "
                "it is NOT a defect — it is the normal pre-promotion state.",
    }


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(status(check_remote="--remote" in sys.argv), ensure_ascii=False, indent=1))
