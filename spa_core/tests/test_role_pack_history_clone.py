# LLM_FORBIDDEN
"""«Предок или нет» — у КАКОГО графа спрошено (цикл #1439, ADR-1269) — контроли в обе стороны.

`role_pack.revision_facts` делит «код после проверенного SHA» ровно одним вопросом
`merge-base --is-ancestor <verified> <HEAD>`, и задавался он ``root``, чьё умолчание
:data:`role_pack.CODE_REPO` — ПРОД-клон, а он УСЕЧЁН. Замер 2026-12-14 на живом входе (одна
вершина, та же дверь, два клона): у прод-HEAD **24 922** настоящих предка по полному
зеркалу, достижимо в прод-клоне **1 307**, объектами присутствуют ВСЕ 24 922 ⇒ **23 615**
вердиктов `False` там, где истина `True`, и честное «не знаю» — **0** раз.

Сцена — НАСТОЯЩИЙ git той же формы, что у живого прод-клона: `clone --depth=1` плюс
ПРИЦЕЛЬНЫЙ `fetch --depth=1 <sha>`. Форма выбрана ЗАМЕРОМ, а не удобством: клон, сделанный
ОДНИМ `--depth=1`, объекта не имеет вовсе и отвечает честным «не знаю» (код 128), поэтому на
такой сцене мутация «снять вопрос о способности» ВЫЖИЛА БЫ (урок #1438, заказ G1225 п. 12б).
Предпосылка сцены поэтому мерится ТАМ, ГДЕ ДЕРЖИТСЯ: усечённый клон обязан ответить кодом
**1**, а полный — **0**; не так ⇒ тест падает ГРОМКО, а не судит о неизмеренном.

Время сюда не входит ни одной стороной: вердикт о принадлежности коммита от календаря не
зависит, литеральных дат в файле нет.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from spa_core.studio_os.memory import role_pack as rp
from spa_core.studio_os.memory import sources as src_mod

_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def _g(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    import os
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                          env={**os.environ, **_ENV})


def _out(cwd: Path, *args: str) -> str:
    r = _g(cwd, *args)
    assert r.returncode == 0, f"git {args} → {r.returncode}: {r.stderr.strip()[:200]}"
    return r.stdout.strip()


@pytest.fixture()
def scene(tmp_path: Path):
    """upstream (8 коммитов + боковая ветка) → усечённый клон `cut` + полный клон `full`."""
    if not shutil.which("git"):
        pytest.fail("`git` не найден в PATH — сцена есть НАСТОЯЩИЙ git, подменить его нечем")
    up = tmp_path / "upstream"
    (up / "spa_core").mkdir(parents=True)
    assert _g(tmp_path, "init", "-q", "-b", "main", str(up)).returncode == 0
    for i in range(8):
        (up / "spa_core" / f"f{i}.py").write_text(str(i), encoding="utf-8")
        assert _g(up, "add", "-A").returncode == 0
        assert _g(up, "commit", "-q", "-m", f"c{i}").returncode == 0
    deep = _out(up, "rev-parse", "HEAD~6")          # НАСТОЯЩИЙ предок вершины
    tip = _out(up, "rev-parse", "HEAD")
    assert _g(up, "checkout", "-q", "-b", "side", deep).returncode == 0
    (up / "spa_core" / "side.py").write_text("side", encoding="utf-8")
    assert _g(up, "add", "-A").returncode == 0
    assert _g(up, "commit", "-q", "-m", "side").returncode == 0
    side = _out(up, "rev-parse", "HEAD")            # предком вершины НЕ является
    assert _g(up, "checkout", "-q", "main").returncode == 0

    cut, cut2, full = tmp_path / "cut", tmp_path / "cut2", tmp_path / "full"
    for dst in (cut, cut2):
        assert _g(tmp_path, "clone", "-q", "--depth=1", "-b", "main",
                  f"file://{up}", str(dst)).returncode == 0
        # ПРИЦЕЛЬНЫЙ доворот: объект ЕСТЬ, от вершины НЕДОСТИЖИМ — форма живого прод-клона
        assert _g(dst, "fetch", "-q", "--depth=1", "origin", deep).returncode == 0
    assert _g(tmp_path, "clone", "-q", "--no-single-branch", "-b", "main",
              f"file://{up}", str(full)).returncode == 0
    assert _g(full, "fetch", "-q", "origin", "side:refs/remotes/origin/side").returncode == 0

    # ПРЕДПОСЫЛКА сцены — мерится, а не предполагается
    assert _out(cut, "rev-parse", "--is-shallow-repository") == "true", "сцена не усечена"
    assert _out(full, "rev-parse", "--is-shallow-repository") == "false", "полный клон усечён"
    assert _g(cut, "cat-file", "-e", f"{deep}^{{commit}}").returncode == 0, \
        "объекта нет в усечённом клоне — это сцена ДРУГОГО (честного) исхода"
    rc_cut = _g(cut, "merge-base", "--is-ancestor", deep, tip).returncode
    assert rc_cut == 1, (f"усечённый клон ответил {rc_cut}, а не 1: выдуманного вердикта в "
                         f"сцене нет (128 = объекта нет вовсе ⇒ честное «не знаю»)")
    assert _g(full, "merge-base", "--is-ancestor", deep, tip).returncode == 0, \
        "полный клон не признал предка — сцена неверна"
    return dict(up=up, cut=cut, cut2=cut2, full=full, deep=deep, tip=tip, side=side)


def _declare(monkeypatch, second: Path) -> None:
    """ВТОРОЙ клон объявленного порядка. Подменяется ОБЪЯВЛЕНИЕ, а не дверь выбора."""
    monkeypatch.setitem(src_mod.DEFAULT_ROOTS, "spa", Path(second))


def test_a_truncated_root_no_longer_fabricates_not_an_ancestor(scene, monkeypatch):
    """ПРЕДМЕТ: предок, усечённому клону недостижимый, при способном зеркале ⇒ True."""
    _declare(monkeypatch, scene["full"])
    r = rp.revision_facts(scene["cut"], scene["deep"])
    assert r["verified_is_ancestor_of_head"] is True, (
        "усечённый граф снова объявил предка не предком — это ровно те 23 615 вердиктов "
        "из 24 922, что прод-клон выдумывал")
    assert r["history_graph_asked"] == scene["full"].name, (
        f"ВЫБОР клона не НАПЕЧАТАН: {r['history_graph_asked']!r} — молча подставить чужой "
        f"граф хуже ошибки")
    assert scene["cut"].name in (r["history_graph_note"] or ""), \
        "отвергнутый клон не НАЗВАН с причиной"
    assert r["verified_is_ancestor_unmeasured"] is None


def test_a_capable_root_is_chosen_first_without_any_mirror(scene, monkeypatch):
    """ОБРАТНАЯ половина: полный ``root`` выбирается ПЕРВЫМ, зеркало не нужно вовсе.

    Без неё мера доказывала бы лишь «зеркало подставилось» и прошла бы у двери, которая
    берёт второй клон ВСЕГДА.
    """
    _declare(monkeypatch, scene["up"] / "__no_such_clone__")
    r = rp.revision_facts(scene["full"], scene["deep"])
    assert r["verified_is_ancestor_of_head"] is True
    assert r["history_graph_asked"] == scene["full"].name
    assert r["verified_is_ancestor_unmeasured"] is None


def test_without_a_capable_clone_the_answer_is_not_measured_not_false(scene, monkeypatch):
    """ТРЕТИЙ исход: способного клона нет ⇒ ``None`` с ПРИЧИНОЙ, и никогда ``False``."""
    _declare(monkeypatch, scene["cut2"])
    r = rp.revision_facts(scene["cut"], scene["deep"])
    assert r["verified_is_ancestor_of_head"] is None, (
        "«не измерено» снова неотличимо от измеренного «не предок» (инв. #17)")
    assert r["history_graph_asked"] is None, "назван граф, которого не спрашивали"
    assert (r["verified_is_ancestor_unmeasured"] or "").strip(), \
        "третий исход есть, а ПРИЧИНЫ при нём нет — это не исход"


def test_a_real_non_ancestor_is_still_false(scene, monkeypatch):
    """НАСТОЯЩИЙ отрицательный: коммит боковой ветки при способном клоне ⇒ ``False``.

    Без него проба зеленела бы у двери, которая отвечает ``True`` всегда.
    """
    _declare(monkeypatch, scene["full"])
    r = rp.revision_facts(scene["cut"], scene["side"])
    assert r["verified_is_ancestor_of_head"] is False, (
        "дверь перестала РАЗЛИЧАТЬ: предок и не-предок получили один ответ")
    assert r["history_graph_asked"] == scene["full"].name


def test_a_sha_unknown_to_every_clone_is_not_measured(scene, monkeypatch):
    """Код 128 («коммита нет») — ТРЕТИЙ исход, а не ``False``.

    Прежняя строка `_git(...) is not None` отображала 128 в ``False``, то есть печатала
    «не измерено» вердиктом «не предок».
    """
    _declare(monkeypatch, scene["full"])
    ghost = "0" * 40
    r = rp.revision_facts(scene["cut"], ghost)
    assert r["verified_is_ancestor_of_head"] is None
    assert (r["verified_is_ancestor_unmeasured"] or "").strip()
    assert r["changed_since_verified"] == rp.UNKNOWN


def test_the_unmeasured_reason_reaches_the_reader_of_the_pack(scene, monkeypatch):
    """Третий исход обязан быть ВИДЕН в ``unknown`` пакета, а не только лежать полем."""
    _declare(monkeypatch, scene["cut2"])
    r = rp.revision_facts(scene["cut"], scene["deep"])
    assert r["verified_is_ancestor_of_head"] is None
    rendered = rp.render({
        "pack_version": rp.PACK_VERSION, "generated_at": "x", "authority": "a",
        "role": {"role_id": "architect", "current_participant": "p", "note": "n",
                 "authority_row": "row"},
        "owner_intent": {"directives": [], "roadmap_item": 1, "roadmap_text": "t"},
        "task": {k: {"text": "t"} for k, _ in rp.TOPICS}, "revision": r, "decisions": [],
        "company_read_model": rp.UNKNOWN, "inputs_sha256": {}, "credentials_dropped_lines": 0,
        "unknown": [], "not_this": "n",
    })
    assert "history_graph_asked" in rendered and "verified_is_ancestor_unmeasured" in rendered, \
        "читатель пакета не узнаёт, у какого графа спрошено и почему ответа нет"


def test_the_capability_question_goes_through_the_single_door(scene, monkeypatch):
    """Способность спрашивается ЕДИНСТВЕННОЙ дверью; шва нет ⇒ НЕ ИЗМЕРЕНО, не ``False``."""
    import spa_core.owner_queue.origin_view as ov
    assert rp._history_graph.__module__ == rp.__name__
    monkeypatch.delattr(ov, "pick_history_clone")
    _declare(monkeypatch, scene["full"])
    r = rp.revision_facts(scene["cut"], scene["deep"])
    assert r["verified_is_ancestor_of_head"] is None, \
        "двери нет, а вердикт выдан — значит дверь не несущая"
    assert "НЕ ИЗМЕРЕНО" in (r["verified_is_ancestor_unmeasured"] or "")


def test_build_carries_the_unmeasured_ancestry_into_unknown(scene, monkeypatch, tmp_path):
    """Третий исход обязан дойти до списка ``unknown`` пакета, а не осесть полем.

    Читатель пакета (и код выхода CLI) узнаёт о «не измерено» только отсюда: поле лежит в
    `revision`, а решение «контекст неполон» принимается по ``unknown``.
    """
    _declare(monkeypatch, scene["cut2"])
    root = scene["cut"]
    (root / "docs" / "evidence").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "evidence" / "H.md").write_text(
        "# Передача\n\n## 1. Цель\n\nтекст\n", encoding="utf-8")
    pack = rp.build(root, "docs/evidence/H.md", 1, verified="1" * 40)
    assert pack["revision"]["verified_is_ancestor_of_head"] is None
    hits = [u for u in pack["unknown"] if "verified_is_ancestor_of_head" in u]
    assert hits and "НЕ ИЗМЕРЕНО" in hits[0], (
        f"«не измерено» не дошло до unknown пакета: {pack['unknown']!r}")
