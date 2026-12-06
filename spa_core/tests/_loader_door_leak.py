"""Прибор класса «подмена, пережившая сцену» у модулей ЗАГРУЗЧИКА (ADR-1198).

# LLM_FORBIDDEN

**Предмет.** `.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ» (ADR-1075) знает класс:
тест ставит атрибут модуля ПРЯМЫМ присваиванием без возврата, подмена живёт до конца
процесса и глушит положительный контроль у СОСЕДА по шарду. Мерка у класса была ровно
одна — `spa_core/tests/_hermetic_launchd.direct_door_assignments`, и она спрашивает
атрибуты ОДНОГО перечня, двери launchd. Правило само говорит вслух: население за её
пределами **НЕ ИЗМЕРЕНО**, и нулём это не считается.

04.12 (цикл #1342) член класса нашёлся у ДРУГОЙ двери и был ЗЕЛЁНЫМ:
`spa_core/tests/test_argv_substring_identity_class.py` ставил
`mod.classify_command = substring_classify`, где `mod` взят загрузчиком
`spa_core/tests/_ps_column_width._load_script` — тот кладёт модуль в
`sys.modules["_pscw_<имя>"]`, значит подмена ЖИВЁТ там после сцены, а снимает её лишь
СЛЕДУЮЩИЙ зов загрузчика. Зелёным сайт был ПО ПОСТРОЕНИЮ: финальная проверка спрашивала
ВЕРДИКТ двери, а вердикт возвращается прежним и после утёкшей подмены — загрузчик
пересобирает модуль. Вопрос «вернулась ли подмена» вердиктом двери не задаётся ВОВСЕ.

**Поэтому этот прибор спрашивает `sys.modules` ПОСЛЕ сцены, а не вердикт двери.**

Две оси, и они отвечают на разные вопросы:

* **ПОВЕРХНОСТЬ** (`measure_surface`, статически) — тест-файлы, где значение, происходящее
  от зова ЗАГРУЗЧИКА, получает присваивание атрибута. Имена загрузчиков не перечислены из
  головы, а ИЗМЕРЕНЫ (`loader_names`): функция считается загрузчиком, когда в её теле есть
  и `module_from_spec`, и запись в `sys.modules`. Происхождение имени прослеживается до
  неподвижной точки (как в `spa_core/tests/_injected_clock`), поэтому псевдоним
  `m = mod` поверхности не теряет.
* **ПРЕДМЕТ** (`differential`, настоящим прогоном) — тот сайт, у которого подмена
  ПЕРЕЖИЛА сцену. Прогон идёт по ОДНОМУ файлу за раз (иначе лик неатрибутируем), и после
  сессии плагин спрашивает у `sys.modules` каждый атрибут, который поверхность назвала.

Три исхода различимы (инв. #17): `member` · `restored` · `unmeasured` с НАЗВАННОЙ
причиной. Самый частый род «не измерено» назван вслух: у значения рода `Path`, `str`,
`dict` файла определения НЕТ, поэтому «подмена это или настоящее значение» такому
значению не задать — оно идёт в ВЕРХНЮЮ границу вилки, а не в ноль.

**Чего прибор НЕ закрывает.** Он видит ОДИН хоп: присваивание за общим помощником
числится вне поверхности (та же граница, что у сторожа претензии `injected-clock` и у
переписи `derived_artifact_census`). Правило «ключ не разрешается точечным путём от корня
репозитория» не отличает модуль, положенный в `sys.modules` ЗАГРУЗЧИКОМ, от модуля,
импортированного после того, как сцена положила его каталог в `sys.path` — граница
НАЗВАНА, и ошибается она в сторону НАХОДКИ, а не «чисто». Чинить найденное скопом
ЗАПРЕЩЕНО: у каждой сцены свой предмет, и правка без обратной половины гасит тот
контроль, ради которого сцена написана.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

#: Каталоги, чьи тест-файлы составляют ОХВАТ поверхности. Это ЗАМЕР охвата, а не выбор
#: прибора: ровно эти три каталога перечисляет предписанный прогон (`CLAUDE.md`).
SURFACE_DIRS: tuple[str, ...] = ("spa_core/tests", "tests", "scripts/tests")

#: Формы файлов охвата. `_*.py` входят потому, что носитель аварии #1342 —
#: `_ps_column_width.py`, то есть ПОМОЩНИК, а не `test_*.py`.
SURFACE_GLOBS: tuple[str, ...] = ("test_*.py", "_*.py")

#: Признак загрузчика: оба маркера в теле ОДНОЙ функции. `module_from_spec` создаёт
#: модуль, запись в `sys.modules` делает его переживающим сцену; по одному маркеру
#: вопрос не решается.
LOADER_MARKERS: tuple[str, ...] = ("module_from_spec", "modules")

IN_SURFACE = "in_surface"
NO_ASSIGNMENT = "no_assignment"
SURFACE_UNMEASURED = "surface_unmeasured"

MEMBER = "member"
RESTORED = "restored"
UNMEASURED = "unmeasured"

_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class SurfaceRow:
    """Одна строка поверхности: файл, его род и НАЗВАННЫЕ сайты присваивания."""

    path: str
    surface: str
    sites: list[tuple[int, str]] = field(default_factory=list)
    reason: str = ""

    @property
    def attrs(self) -> list[str]:
        return sorted({a for _, a in self.sites})


def _iter_surface_files(repo_root: Path) -> list[Path]:
    out: list[Path] = []
    for d in SURFACE_DIRS:
        base = repo_root / d
        if not base.is_dir():
            continue
        for g in SURFACE_GLOBS:
            out.extend(sorted(base.glob(g)))
    return sorted(set(out))


def _func_is_loader(node: ast.AST) -> bool:
    dumped = ast.dump(node)
    return all(m in dumped for m in LOADER_MARKERS)


def loader_names(repo_root: Any) -> frozenset[str]:
    """Имена функций-ЗАГРУЗЧИКОВ, ИЗМЕРЕННЫЕ по дереву, а не перечисленные из головы.

    Загрузчик — функция, в теле которой есть и `module_from_spec`, и запись в
    `sys.modules`. Список из головы терял бы родню `_load_script` (замер 06.12: таких
    функций в дереве **39**, и самая населённая зовётся просто `_load`).
    """
    root = Path(repo_root).resolve()
    names: set[str] = set()
    for p in _iter_surface_files(root):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _func_is_loader(node):
                names.add(node.name)
    return frozenset(names)


def _callee_name(call: ast.Call) -> str | None:
    f = call.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


def denoting_names(tree: ast.AST, loaders: Iterable[str]) -> set[str]:
    """Имена, чьё значение происходит от зова загрузчика — до НЕПОДВИЖНОЙ ТОЧКИ.

    Псевдоним (`m = mod`) есть то же значение, поэтому обход повторяется, пока набор
    растёт. Контейнер происхождением НЕ является (дословно урок `_injected_clock`):
    `d = {"mod": mod}` имени `d` загрузчиком не делает.
    """
    loaders = frozenset(loaders)
    names: set[str] = set()
    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if not isinstance(target, ast.Name) or target.id in names:
                continue
            value = node.value
            hit = False
            if isinstance(value, ast.Call) and _callee_name(value) in loaders:
                hit = True
            elif isinstance(value, ast.Name) and value.id in names:
                hit = True
            if hit:
                names.add(target.id)
                changed = True
    return names


def measure_surface(repo_root: Any) -> list[SurfaceRow]:
    """Поверхность класса: по строке на КАЖДЫЙ файл охвата, с НАЗВАННЫМ родом."""
    root = Path(repo_root).resolve()
    loaders = loader_names(root)
    rows: list[SurfaceRow] = []
    for p in _iter_surface_files(root):
        rel = str(p.relative_to(root))
        try:
            src = p.read_text(encoding="utf-8")
        except OSError as exc:
            rows.append(SurfaceRow(rel, SURFACE_UNMEASURED,
                                   reason=f"файл не прочитан: {exc}"))
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError as exc:
            rows.append(SurfaceRow(rel, SURFACE_UNMEASURED,
                                   reason=f"файл не разобран: {exc}"))
            continue
        names = denoting_names(tree, loaders)
        if not names:
            rows.append(SurfaceRow(rel, NO_ASSIGNMENT,
                                   reason="значений от зова загрузчика в файле нет"))
            continue
        sites: list[tuple[int, str]] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if (isinstance(target, ast.Attribute)
                        and isinstance(target.value, ast.Name)
                        and target.value.id in names):
                    sites.append((node.lineno, target.attr))
        if sites:
            rows.append(SurfaceRow(rel, IN_SURFACE, sites=sorted(sites)))
        else:
            rows.append(SurfaceRow(rel, NO_ASSIGNMENT,
                                   reason="загрузчик зовётся, атрибут прямым "
                                          "присваиванием не ставится"))
    return rows


#: Плагин, который и задаёт вопрос «пережила ли подмена сцену». Живёт строкой, а не
#: файлом в дереве, потому что ответ нужен в ЧУЖОМ процессе: вопрос этот про `sys.modules`
#: ТОГО прогона, а не про своё окружение.
PLUGIN_SRC = r'''
import inspect
import json
import os
import sys

_OUT = os.environ["SPA_LOADER_LEAK_OUT"]
_ROOT = os.path.realpath(os.environ["SPA_LOADER_LEAK_ROOT"])
_ATTRS = frozenset(json.loads(os.environ.get("SPA_LOADER_LEAK_ATTRS", "[]")))
_SCENES = set()


def pytest_collection_modifyitems(session, config, items):
    for it in items:
        try:
            _SCENES.add(os.path.realpath(str(it.fspath)))
        except Exception:
            pass


def _origin(value):
    try:
        if inspect.ismodule(value):
            f = getattr(value, "__file__", None)
            return os.path.realpath(f) if f else None
        if inspect.isfunction(value) or inspect.ismethod(value):
            fn = getattr(value, "__func__", value)
            return os.path.realpath(fn.__code__.co_filename)
        if inspect.isclass(value):
            return os.path.realpath(inspect.getfile(value))
        inner = getattr(value, "func", None) or getattr(value, "__wrapped__", None)
        if inspect.isfunction(inner):
            return os.path.realpath(inner.__code__.co_filename)
    except Exception:
        return None
    return None


def _loader_made(key, mod):
    if "." in key:
        return False
    f = getattr(mod, "__file__", None)
    if not f:
        return False
    try:
        real = os.path.realpath(f)
    except Exception:
        return False
    if not real.startswith(_ROOT + os.sep):
        return False
    for cand in (os.path.join(_ROOT, key + ".py"),
                 os.path.join(_ROOT, key, "__init__.py")):
        if real == os.path.realpath(cand):
            return False
    return True


def pytest_sessionfinish(session, exitstatus):
    rows = []
    for key, mod in list(sys.modules.items()):
        try:
            if not _loader_made(key, mod):
                continue
        except Exception:
            continue
        for attr in sorted(_ATTRS):
            if not hasattr(mod, attr):
                continue
            value = getattr(mod, attr)
            origin = _origin(value)
            if origin is None:
                rows.append({"module": key, "attr": attr, "verdict": "unmeasured",
                             "reason": "значение рода %s файла определения не называет"
                                       % type(value).__name__})
            elif origin in _SCENES:
                rows.append({"module": key, "attr": attr, "verdict": "member",
                             "reason": "значение определено в файле СЦЕНЫ %s" % origin})
            else:
                rows.append({"module": key, "attr": attr, "verdict": "restored",
                             "reason": origin})
    payload = {"rows": rows, "exitstatus": int(exitstatus),
               "scenes": sorted(_SCENES)}
    with open(_OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
'''


def _run_one(repo_root: Path, rel: str, attrs: Sequence[str], *,
             plugin_dir: Path, timeout_s: int) -> dict:
    out = plugin_dir / ("leak_%s.json" % rel.replace("/", "_"))
    env = dict(os.environ)
    env.update({
        "SPA_LOADER_LEAK_OUT": str(out),
        "SPA_LOADER_LEAK_ROOT": str(repo_root),
        "SPA_LOADER_LEAK_ATTRS": json.dumps(sorted(attrs)),
        "PYTHONPATH": os.pathsep.join([str(plugin_dir), str(repo_root)]),
        "SPA_ENV": "ci",
        "PYTHONHASHSEED": "0",
    })
    cmd = [sys.executable, "-m", "pytest", rel, "-q", "-p", "no:randomly",
           "-p", "spa_loader_leakwatch", "--no-header", "-p", "no:cacheprovider"]
    try:
        proc = subprocess.run(cmd, cwd=str(repo_root), env=env, timeout=timeout_s,
                              capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return {"path": rel, "verdict": UNMEASURED,
                "reason": f"прогон не кончился за {timeout_s} с — вопрос «пережила ли "
                          f"подмена сцену» не задан ни разу"}
    if not out.exists():
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
        return {"path": rel, "verdict": UNMEASURED,
                "reason": "плагин не отдал ответа (код прогона "
                          f"{proc.returncode}): {' | '.join(tail)}"}
    try:
        payload = json.loads(out.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"path": rel, "verdict": UNMEASURED,
                "reason": f"ответ плагина не прочитан: {exc}"}
    rows = payload.get("rows") or []
    members = [r for r in rows if r.get("verdict") == MEMBER]
    unmeasured = [r for r in rows if r.get("verdict") == UNMEASURED]
    if members:
        verdict = MEMBER
    elif unmeasured:
        verdict = UNMEASURED
    else:
        verdict = RESTORED
    return {"path": rel, "verdict": verdict, "rows": rows,
            "exitstatus": payload.get("exitstatus"),
            "reason": "; ".join(r["reason"] for r in (members or unmeasured)) or "подмен, переживших сцену, нет"}


def differential(repo_root: Any, rel_paths: Sequence[str] | None = None, *,
                 workdir: Any = None, timeout_s: int = 600,
                 attrs_by_path: dict[str, Sequence[str]] | None = None) -> dict:
    """ПРЕДМЕТ класса: у кого подмена ПЕРЕЖИЛА сцену — настоящим прогоном.

    `rel_paths` не названы ⇒ берётся вся поверхность. `attrs_by_path` не назван ⇒
    атрибуты берутся у поверхности этого же дерева.
    """
    root = Path(repo_root).resolve()
    surface = measure_surface(root)
    by_path = {r.path: r for r in surface}
    if rel_paths is None:
        rel_paths = [r.path for r in surface if r.surface == IN_SURFACE]
    tmp: tempfile.TemporaryDirectory | None = None
    if workdir is None:
        tmp = tempfile.TemporaryDirectory(prefix="spa_loader_leak_")
        plugin_dir = Path(tmp.name)
    else:
        plugin_dir = Path(workdir)
        plugin_dir.mkdir(parents=True, exist_ok=True)
    try:
        (plugin_dir / "spa_loader_leakwatch.py").write_text(PLUGIN_SRC, encoding="utf-8")
        results: list[dict] = []
        for rel in rel_paths:
            attrs = (list(attrs_by_path[rel]) if attrs_by_path and rel in attrs_by_path
                     else (by_path[rel].attrs if rel in by_path else []))
            if not attrs:
                results.append({"path": rel, "verdict": UNMEASURED,
                                "reason": "поверхность не назвала ни одного атрибута — "
                                          "спрашивать у `sys.modules` нечего"})
                continue
            results.append(_run_one(root, rel, attrs, plugin_dir=plugin_dir,
                                    timeout_s=timeout_s))
    finally:
        if tmp is not None:
            tmp.cleanup()
    members = [r["path"] for r in results if r["verdict"] == MEMBER]
    unmeasured = [r["path"] for r in results if r["verdict"] == UNMEASURED]
    return {
        "repo_root": str(root),
        "coverage": {"dirs": list(SURFACE_DIRS), "files": len(surface)},
        "surface": [r.path for r in surface if r.surface == IN_SURFACE],
        "surface_unmeasured": [r.path for r in surface
                               if r.surface == SURFACE_UNMEASURED],
        "results": results,
        "members": sorted(members),
        "unmeasured": sorted(unmeasured),
        "subject_low": len(members),
        "subject_high": len(members) + len(unmeasured),
    }


def format_report(report: dict) -> str:
    cov = report["coverage"]
    lines = [
        "Население класса «подмена, пережившая сцену» у модулей ЗАГРУЗЧИКА (ADR-1198):",
        f"  дерево: {report['repo_root']} (НАЗВАНО входом)",
        f"  ОХВАТ: {cov['files']} файл(ов) в каталогах {', '.join(cov['dirs'])} "
        f"(формы {', '.join(SURFACE_GLOBS)})",
        f"  ПОВЕРХНОСТЬ (прямое присваивание атрибуту loader-модуля): "
        f"{len(report['surface'])} файл(ов)",
    ]
    if report["surface_unmeasured"]:
        lines.append(f"  [НЕ ИЗМЕРЕНО] поверхность не разобрана у "
                     f"{len(report['surface_unmeasured'])}: "
                     f"{', '.join(report['surface_unmeasured'][:5])}")
    lines.append(
        f"  ПРЕДМЕТ (вилка): НЕ МЕНЬШЕ {report['subject_low']} и НЕ БОЛЬШЕ "
        f"{report['subject_high']} — одно число выдало бы неизвестное за ноль")
    for path in report["members"]:
        row = next(r for r in report["results"] if r["path"] == path)
        lines.append(f"  🚨 ЧЛЕН  {path}: {row['reason']}")
    for path in report["unmeasured"]:
        row = next(r for r in report["results"] if r["path"] == path)
        lines.append(f"  [НЕ ИЗМЕРЕНО] {path}: {row['reason']}")
    lines.append("  граница меры: ОДИН хоп — присваивание за общим помощником вне "
                 "поверхности; ключ, разрешимый точечным путём, loader-модулем не "
                 "считается, и модуль, чей каталог сцена положила в `sys.path`, этим "
                 "правилом от loader-модуля НЕ отличается (ошибка в сторону находки)")
    lines.append("  ADVISORY: прибор только ЧИТАЕТ и ЗОВЁТ прогон — ни одного теста он "
                 "не правит; чинить найденное скопом ЗАПРЕЩЕНО")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None,
                    help="дерево, о котором выносится вердикт (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface", action="store_true", help="только поверхность")
    ap.add_argument("--differential", action="store_true",
                    help="предмет: прогон поверхности с вопросом к sys.modules")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.repo_root:
        root = Path(args.repo_root).resolve()
        named = True
    else:
        root = _ROOT
        named = False
    if not root.is_dir():
        print(f"НЕ ИЗМЕРЕНО: названное дерево не читается: {root}", file=sys.stderr)
        return 2
    if not named:
        print(f"дерево НЕ НАЗВАНО входом — взято умолчание {root}", file=sys.stderr)

    if args.surface or not args.differential:
        rows = measure_surface(root)
        if args.json:
            print(json.dumps([r.__dict__ for r in rows], ensure_ascii=False, indent=2))
        else:
            in_surface = [r for r in rows if r.surface == IN_SURFACE]
            unm = [r for r in rows if r.surface == SURFACE_UNMEASURED]
            print(f"охват {len(rows)} файл(ов) · поверхность {len(in_surface)} · "
                  f"НЕ РАЗОБРАНО {len(unm)} · загрузчиков измерено "
                  f"{len(loader_names(root))}")
            for r in in_surface:
                print(f"  {r.path}: {r.attrs}")
            for r in unm:
                print(f"  [НЕ ИЗМЕРЕНО] {r.path}: {r.reason}")
        return 1 if any(r.surface == SURFACE_UNMEASURED for r in rows) else 0

    report = differential(root, timeout_s=args.timeout)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_report(report))
    if report["members"]:
        return 1
    if report["unmeasured"] or report["surface_unmeasured"]:
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
