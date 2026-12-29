#!/usr/bin/env python3
"""
push_to_github.py — универсальный пуш файлов в GitHub.
Читает PAT из переменной окружения GITHUB_PAT, файла ~/.spa_pat
или macOS Keychain (сервис GITHUB_PAT_SPA).
НЕ содержит hardcoded secrets.

ДОСТАВКА (что уезжает и как):
  * ОДИН файл  → Contents API, один PUT = один коммит (как было);
  * НЕСКОЛЬКО  → Git Data API (blobs → tree → commit → ref): весь набор
    приземляется ОДНИМ коммитом. Contents API принимает по одному файлу за
    вызов, поэтому раньше набор из N взаимозависимых файлов давал N коммитов
    и промежуточные состояния `main` были КРАСНЫМИ (карточка
    `agent-push-batch-per-file-commits`). Git Data API недоступен → честный
    отказ; файлы НЕ дошлются по одному молча.
  * неизменённые файлы пропускаются на обоих путях (пустых коммитов нет);
  * режим (x-бит) существующего файла сохраняется — снятый x-бит с
    bash-обёртки launchd = агент exit-78 (инвариант #12);
  * СТРАЖ ПЕРЕЗАПИСИ: если на remote путь изменился после базы рабочей копии,
    пуш либо накладывает нашу добавку на свежий remote (чистое дописывание),
    либо ОТКАЗЫВАЕТ — чужая правка не стирается молча (карточка
    `agent-shared-doc-whole-file-push-overwrites`). Осознанная перезапись —
    флаг `--allow-overwrite` / `SPA_PUSH_ALLOW_OVERWRITE=1`.

Использование:
  # Positional files (новый стиль):
  python3 scripts/push_to_github.py --repo yurii-spa/SPA --pat "$PAT" file1.py file2.py

  # --files флаг (старый стиль):
  python3 scripts/push_to_github.py --files file1.py file2.py --message "feat: описание"

  # --file одиночный (старый стиль):
  python3 scripts/push_to_github.py --file path/to/file.py --message "feat: описание"
"""
import os
import re
import sys
import json
import base64
import hashlib
import argparse
import fnmatch
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

REPO = "yurii-spa/SPA"
API_BASE = "https://api.github.com"
PROJECT_ROOT = Path("/Users/yuriikulieshov/Documents/SPA_Claude")

#: Путь ЭТОГО файла, снятый на импорте. Нужен читателям, которых стенды соседних
#: сюит зовут с подменённым `__file__` (`monkeypatch.setattr(mod, "__file__", ...)`):
#: подменённое значение верно отвечает на вопрос «из какого дерева запущен инструмент
#: доставки» и НЕ отвечает на вопрос «где лежит read-only сторож, которого можно
#: позвать». Это два разных вопроса, и путать их — ровно класс «сторож отвечает не на
#: тот вопрос».
MODULE_FILE = os.path.abspath(__file__)

# Режимы записей дерева. Git различает обычный файл и исполняемый; в этом репо
# 27 файлов — 100755, и среди них bash-обёртки launchd (`scripts/auto_push.sh`,
# `scripts/install_agents.sh`, …). Потерянный x-бит = агент падает exit-78
# (инвариант #12), поэтому режим существующего файла НИКОГДА не выдумывается.
BLOB_MODE = "100644"
EXEC_MODE = "100755"


class RepoPathError(ValueError):
    """Локальный путь не удалось отобразить в путь ВНУТРИ целевого репозитория.

    Раньше этот случай молча превращался в ``local.name`` — файл уезжал в КОРЕНЬ
    репо под своим basename, а инструмент печатал ``OK`` с настоящей sha
    (цикл #40: 6 файлов из worktree легли в корень). Теперь это жёсткая ошибка:
    fail-CLOSED, инвариант #2 — лучше отказать, чем доставить не туда.
    """


def _git_out(args: list, cwd) -> Optional[str]:
    """Один `git -C <cwd> <args>`; None на любой сбой (нет git / не репо / ошибка).

    Никогда не бросает: отсутствие git в PATH (launchd-окружение autopush!) —
    штатный сценарий, вызывающий код падает обратно на PROJECT_ROOT.
    """
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args],
                           capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


def _common_git_dir(start) -> Optional[Path]:
    """Разрешённый *общий* .git-каталог репозитория, содержащего ``start``.

    Все linked worktrees одного репозитория делят ОДИН common dir, поэтому это
    точный признак «тот же самый репозиторий», а не «просто какой-то git-репо».
    """
    out = _git_out(["rev-parse", "--git-common-dir"], start)
    if not out:
        return None
    p = Path(out)
    if not p.is_absolute():          # git отдаёт ".git" относительно cwd
        p = Path(start) / p
    try:
        return p.resolve()
    except OSError:
        return None


def repo_relative_path(local: Path, project_root: Optional[Path] = None) -> str:
    """Путь файла ВНУТРИ репозитория. Fail-CLOSED: никогда не возвращает basename.

    Корень определяется ПО ФАКТУ (`git rev-parse --show-toplevel`), а не по
    константе — поэтому файл из изолированного worktree (`/tmp/spa_wt_*/...`),
    в котором протокол оркестратора ОБЯЗЫВАЕТ работать (§3.4), релятивизируется
    правильно. Порядок:

      1. worktree/checkout, содержащий файл, принадлежит ТОМУ ЖЕ репозиторию,
         что и ``project_root`` (сверка по common git dir) → путь от его toplevel;
      2. иначе (git недоступен / не репо / сверку не провести) → путь от
         ``project_root``, как было исторически;
      3. иначе → :class:`RepoPathError`.

    Чужой репозиторий и путь вне любого репо дают ошибку, а не догадку.
    ``project_root=None`` берёт модульный :data:`PROJECT_ROOT` в момент ВЫЗОВА
    (а не в момент определения функции) — иначе константу нельзя подменить в тестах.
    """
    if project_root is None:
        project_root = PROJECT_ROOT
    local_res = Path(local).resolve()
    root_res = Path(project_root).resolve()

    parent = Path(local).parent
    top = _git_out(["rev-parse", "--show-toplevel"], parent) if parent.exists() else None
    if top:
        mine, theirs = _common_git_dir(parent), _common_git_dir(project_root)
        if mine is not None and theirs is not None and mine == theirs:
            try:
                return str(local_res.relative_to(Path(top).resolve()))
            except ValueError:
                pass  # ниже — попытка от project_root, затем честная ошибка

    try:
        return str(local_res.relative_to(root_res))
    except ValueError:
        raise RepoPathError(
            f"не могу определить путь внутри репозитория для {local}: путь вне "
            f"{project_root} и не принадлежит рабочей копии ЭТОГО же репозитория. "
            f"Пуш отменён (fail-CLOSED) — раньше здесь молча бралось имя файла и "
            f"файл уезжал в КОРЕНЬ репо. Передай путь внутри {project_root} либо "
            f"сделай worktree через `git worktree add`."
        )


# ── СВЕРКА ИНСТРУМЕНТА ДОСТАВКИ (карточка `agent-host-pusher-copy-is-stale`) ──
# Файлы этого репозитория, которые ВМЕСТЕ образуют доставку: пушер, batch-CLI,
# шим и owner-gate сайта. Копии всех пяти лежат в КАЖДОМ рабочем дереве, а
# протокол оркестратора ОБЯЗЫВАЕТ работать в изолированном worktree (§3.4) —
# значит «какую копию я сейчас запустил» перестаёт быть риторическим вопросом.
# `scripts/delta_mutation_run.py` добавлен циклом #889 (заказ G772 п. 3): с ADR-772
# пушер ЗОВЁТ его подпроцессом как читателя окна мутационного прибора, причём ищет
# копию в трёх местах по порядку. Копия из чужого дерева может быть старше формата
# записи — и тогда одна дверь доставки отказывает, а другая пропускает мутанта, то есть
# ровно тот класс, против которого окно и написано. Это РАСШИРЕНИЕ реестра, а не замена:
# сверяется больше файлов, ни один не снят.
TOOLCHAIN_FILES = (
    "push_to_github.py",
    "push_to_github_batch.py",
    "scripts/push_to_github.py",
    "scripts/safe_site_push.py",
    "scripts/check_owner_gate.py",
    "scripts/delta_mutation_run.py",
)


class ToolchainMismatch(RuntimeError):
    """Запущенный инструмент доставки НЕ тот, что лежит в дереве отправляемых файлов.

    Измерено 2026-07-31 (цикл #53 → #59): копия пушера в хост-репо отстала на
    574 строки и не содержала `batch_push` вовсе, поэтому сессия, вызвавшая
    пушер СТРОКОЙ ИЗ `CLAUDE.md` (`python3 push_to_github.py --files ...`),
    получала до-#49 доставку — набор лёг на `main` ВОСЕМЬЮ коммитами вместо
    одного, и промежуточные состояния `main` могли быть красными. Хост-дерево
    дрейфует от `origin` ПО ПОСТРОЕНИЮ (пуши идут прямо в origin через API),
    поэтому разовая синхронизация лечит симптом, а не причину.

    Отказ — fail-CLOSED (инвариант #2): доставить не тем инструментом хуже, чем
    не доставить и получить внятную причину.
    """


def _tree_top(path) -> Optional[Path]:
    """Toplevel рабочего дерева, которому принадлежит путь (или None)."""
    parent = Path(path).parent
    if not parent.exists():
        return None
    top = _git_out(["rev-parse", "--show-toplevel"], parent)
    return Path(top).resolve() if top else None


def toolchain_verdict(runner_file, file_args: list) -> dict:
    """Сверить инструмент доставки, который РАБОТАЕТ, с копией в дереве файлов.

    Возвращает ``{"mismatch": [...], "unchecked": [...], "runner_top": Path|None,
    "trees": [Path, ...]}``. Ничего не печатает и не пушит — решение принимает
    вызывающий (:func:`enforce_delivery_toolchain`).

    Устройство измерения:

    * файлы из ТОГО ЖЕ дерева, что и запущенный пушер, сверять не с чем —
      расхождение невозможно по построению (``trees`` тогда пуст);
    * для каждого ЧУЖОГО дерева сверяются побайтово все файлы
      :data:`TOOLCHAIN_FILES`, существующие в ОБОИХ деревьях;
    * файл есть только с одной стороны / дерево не определяется / файл нечитаем
      → это **не измерено**, а не «совпало»: попадает в ``unchecked``
      вербатим-причиной. Молчаливого «всё в порядке» о непроверенном здесь нет
      (класс дефектов #29/#31/#35–#38/#40), но и отказа тоже — отказ только по
      ИЗМЕРЕННОМУ расхождению.
    """
    out: dict = {"mismatch": [], "unchecked": [], "runner_top": None, "trees": []}
    runner_top = _tree_top(runner_file)
    if runner_top is None:
        out["unchecked"].append(
            f"рабочее дерево запущенного пушера не определяется ({runner_file}) — "
            f"git недоступен или это не рабочая копия")
        return out
    out["runner_top"] = runner_top

    tops: list = []
    for f in file_args:
        top = _tree_top(f)
        if top is None:
            out["unchecked"].append(f"дерево файла не определяется: {f}")
            continue
        if top != runner_top and top not in tops:
            tops.append(top)
    out["trees"] = tops

    for top in tops:
        for rel in TOOLCHAIN_FILES:
            mine, theirs = runner_top / rel, top / rel
            if not mine.exists() or not theirs.exists():
                missing = mine if not mine.exists() else theirs
                out["unchecked"].append(f"{rel}: нечего сравнивать — нет {missing}")
                continue
            try:
                a, b = mine.read_bytes(), theirs.read_bytes()
            except OSError as e:
                out["unchecked"].append(f"{rel}: нечитаем ({e})")
                continue
            if a != b:
                out["mismatch"].append({
                    "rel": rel,
                    "runner": str(mine), "runner_sha": git_blob_sha(a),
                    "runner_lines": a.count(b"\n"),
                    "tree": str(theirs), "tree_sha": git_blob_sha(b),
                    "tree_lines": b.count(b"\n"),
                })
    return out


def enforce_delivery_toolchain(file_args: list, allow: bool = False,
                               runner_file: Optional[str] = None) -> dict:
    """Отказать, если запущенный инструмент доставки разошёлся с деревом файлов.

    Печатает в stderr и бросает :class:`ToolchainMismatch` при ИЗМЕРЕННОМ
    расхождении; «не измерено» печатается честной строкой и пуш продолжается
    (см. :func:`toolchain_verdict`). ``allow=True`` — осознанное продолжение.
    """
    verdict = toolchain_verdict(runner_file or __file__, file_args)
    if verdict["unchecked"] and verdict["trees"]:
        print("сверка инструмента доставки: НЕ ИЗМЕРЕНО "
              f"({len(verdict['unchecked'])}): " + "; ".join(verdict["unchecked"][:3]),
              file=sys.stderr)
    if not verdict["mismatch"]:
        return verdict

    lines = [
        "",
        "ОТКАЗ (сверка инструмента доставки): работает копия из "
        f"{verdict['runner_top']}, а файлы едут из "
        + ", ".join(str(t) for t in verdict["trees"]) + " — и инструмент там ДРУГОЙ:",
    ]
    for m in verdict["mismatch"]:
        lines.append(
            f"  · {m['rel']}: {m['runner']} ({m['runner_lines']} строк, "
            f"{m['runner_sha'][:8]}) ≠ {m['tree']} ({m['tree_lines']} строк, "
            f"{m['tree_sha'][:8]})")
    tree = verdict["trees"][0]
    lines += [
        "Зови инструмент ИЗ ТОГО ЖЕ дерева, которое ты собрал и протестировал:",
        f'  python3 {tree}/push_to_github.py --files <абс. пути> --message "..."',
        "Так цикл #53 доставил набор ВОСЕМЬЮ коммитами вместо одного: копия в "
        "хост-репо отстала на 574 строки и не знала batch-пути (карточка "
        "`agent-host-pusher-copy-is-stale`).",
        "Осознанно продолжить: --allow-toolchain-mismatch (или "
        "SPA_PUSH_ALLOW_TOOLCHAIN_MISMATCH=1).",
    ]
    msg = "\n".join(lines)
    if allow:
        print(msg + "\n(продолжаю: расхождение разрешено явно)", file=sys.stderr)
        return verdict
    print(msg, file=sys.stderr)
    raise ToolchainMismatch(msg)


def get_pat() -> str:
    """Читает PAT (никогда из hardcode).

    Порядок поиска:
      1. macOS Keychain (сервис GITHUB_PAT_SPA)
      2. Переменная окружения GITHUB_PAT_SPA
      3. Переменная окружения SPA_GITHUB_PAT
      4. Файл ~/.github_pat или рядом со скриптом
    """
    # 1. macOS Keychain
    try:
        result = subprocess.run(
            ["security", "find-generic-password", "-s", "GITHUB_PAT_SPA", "-w"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            pat = result.stdout.strip()
            if pat:
                return pat
    except Exception:
        pass

    # 2–3. Переменные окружения
    for env_var in ("GITHUB_PAT_SPA", "SPA_GITHUB_PAT", "GITHUB_PAT"):
        pat = os.environ.get(env_var, "").strip()
        if pat:
            return pat

    # 4. Файл — ТОЛЬКО вне дерева репозитория (ADR-275, инвариант #7).
    #
    # `PROJECT_ROOT / ".github_pat"` из этого списка УБРАН. Секрет внутри рабочего дерева —
    # это не «файл с правами 600», это файл, который однажды уже раздали в локальную сеть:
    # 30.08 `com.spa.dashboard` поднял `http.server` на всех интерфейсах в корне репозитория
    # и отдавал листинг вместе с `.git/` и `.github_pat` (ADR-187; режим 600 не защищает —
    # сервер работает от того же пользователя). Сервер с тех пор слушает петлю, но пока
    # ЧТЕНИЕ секрета из дерева остаётся штатным путём, у файла есть причина там лежать.
    # Замер 09.09: файл `.github_pat` (24 байта, 13.06) в корне прод-дерева жив, а `~/.github_pat`
    # не существует вовсе — то есть единственным читателем внутридеревного пути был этот список.
    # Порядок Keychain → окружение → файл вне дерева сохранён полностью.
    for pat_file in [
        Path.home() / ".github_pat",
        Path.home() / ".spa_pat",
    ]:
        if pat_file.exists():
            pat = pat_file.read_text().strip()
            if pat:
                return pat

    raise RuntimeError(
        "PAT не найден в Keychain (GITHUB_PAT_SPA).\n"
        "Добавь PAT командой:\n"
        "  security add-generic-password -s GITHUB_PAT_SPA -a yurii-spa -w ghp_ТОКЕН\n"
        "Или через setup_pat.sh:\n"
        "  bash scripts/setup_pat.sh ghp_ТОКЕН\n"
    )


def git_blob_sha(content: bytes) -> str:
    """Вычисляет git blob SHA-1 для байтов файла.

    Это в точности тот же хеш, что GitHub возвращает в поле ``sha`` Contents API
    (git хеширует blob как ``"blob <len>\\0" + content``). Детерминированно,
    stdlib-only. Позволяет сравнить локальное содержимое с тем, что уже лежит
    на remote, БЕЗ скачивания файла — и пропустить пуш, если они идентичны.
    """
    header = f"blob {len(content)}\0".encode()
    return hashlib.sha1(header + content).hexdigest()


# ══════════════════════════════════════════════════════════════════════════════
# СЛЕПОК ОТПРАВЛЯЕМЫХ БАЙТОВ (ADR-774, заказ G772 п. 4)
#
# У доставки не было своего окна. Пушер сверяет инструмент доставки (ADR-053 →
# `enforce_delivery_toolchain`) и окно мутационного прибора (ADR-772 →
# `enforce_no_delivered_mutant`), но ни один из этих вопросов не про САМИ
# уезжающие байты: оба отвечают в момент T1, а байты читаются с диска в момент
# T2 > T1, и между T1 и T2 файл волен измениться.
#
# ЗАМЕР ДО РАБОТЫ (цикл #890, набор из 10 файлов, живой origin):
#   * каждый путь читается с диска НЕЗАВИСИМО ДВА раза — `split_unchanged`
#     (решение «изменился ли») и `build_entries` (байты, которые уедут);
#   * окно «первый гейт → чтение отправляемых байтов» = 1.48 с у первого файла
#     и 5.96 с у последнего, и оно растёт ЛИНЕЙНО по числу файлов: на каждый
#     файл идёт свой GET (`get_file_sha`), а потом ещё свой GET у стража;
#   * положительный контроль с заглушённой сетью: гейт окна ответил «окна нет»
#     (верно в T1), прибор открыл окно сразу после него — пушер вышел **0**,
#     напечатал «OK: 1 коммит» и отдал байты, которых НЕ СУДИЛ НИ ОДИН ГЕЙТ.
#     Цели того прибора — `risk/policy.py` и `governance/kill_switch.py`
#     (замер #889), то есть money-path.
#
# Лечение — не «ещё один гейт», а ПИН: слепок снимается ОДИН раз, в момент
# решения «отправляю это» (первым делом в `main()`, до всех гейтов), и КАЖДОЕ
# последующее чтение отправляемых байтов идёт через ОДНУ дверь
# :func:`read_delivery_bytes`, которая сверяет прочитанное со слепком.
# Расхождение — отказ fail-CLOSED (инв. #2), а не предупреждение: «доставили НЕ
# ТО» хуже, чем «не доставили и назвали причину».
#
# Три исхода, как велит инв. #17, и они РАЗЛИЧИМЫ:
#   * слепок снят и совпал          → доставка измерена;
#   * слепок снят и РАЗОШЁЛСЯ       → `DeliveryBytesDrifted`, код 11;
#   * слепок НЕ СНЯТ (библиотечный  → `unmeasured` с названной причиной,
#     вызов `batch_push` минуя CLI)   записывается и печатается, а не молчит.
# Четвёртый случай — путь, которого в слепке НЕТ вовсе: набор изменился ПОСЛЕ
# пина, и это тоже отказ, а не «не измерено»: пин брался по тому же списку.
# ══════════════════════════════════════════════════════════════════════════════

BYTES_DRIFT_EXIT = 11


class DeliveryBytesDrifted(RuntimeError):
    """Байты на диске разошлись со слепком, снятым в момент решения «отправляю это».

    Это НЕ «не доставили»: это «гейты судили одни байты, а уехать собрались
    другие». Направление ошибки выбрано осознанно — отказ, а не доставка под
    зелёной печатью чужого вопроса.
    """


class DeliveryModeDrifted(DeliveryBytesDrifted):
    """РЕЖИМ файла на диске разошёлся со слепком момента «отправляю это».

    Подкласс, а не собственный код возврата, — выбор осознанный: авария ОДНА
    (гейты судили одно состояние файла, уехать собралось другое), и окно у неё
    одно. Разных кодов было бы два у одной причины, и вызывающий, поймавший
    `DeliveryBytesDrifted`, пропустил бы вторую ось МОЛЧА. Ось названа в
    сообщении, а не в числе.

    **Зачем вторая ось вообще.** До ADR-776 слепок нёс только СОДЕРЖИМОЕ, а
    режим записи дерева `tree_entry_mode` спрашивал у диска ОТДЕЛЬНЫМ, более
    поздним чтением (`os.access(..., os.X_OK)`), и для НОВОГО пути x-бит в
    слепок не входил вовсе. Замер (цикл #892, заказ G774 п. 3): пин снят с
    исполняемого файла, x-бит снят ПОСЛЕ пина — пушер отдал `100644`, а дверь
    байтов отчиталась «сверено», потому что байты и правда не менялись. Класс
    дословно тот, которым флот платил 2026-08-04: режим `100644` у обёртки
    launchd обесточил 67 из 69 агентов на пять часов, и ни один сторож об этом
    не сказал (`.claude/rules/deployment.md`, п. 3 «права файлов — часть
    доставки»).
    """


#: Слепок набора. Живёт на модуле намеренно: двери доставки две
#: (`push_to_github.py` и `push_to_github_batch.py`, второй ИМПОРТИРУЕТ первый),
#: читателей байтов четыре, и протаскивать пин параметром через четыре подписи
#: значило бы развести «половину инъекции» — ровно ту бомбу, про которую
#: `.claude/rules/deployment.md` (урок #453). Store один, и он один на обе двери.
_DELIVERY_PIN: dict = {
    "taken": False,       # снимали ли слепок вообще
    "at": None,           # когда (ISO, для сообщения об отказе)
    "digests": {},        # abs_path (str) → git-blob-sha1 на момент пина
    "unreadable": {},     # abs_path (str) → причина, по которой слепок не снят
    "modes": {},          # abs_path (str) → режим записи дерева на момент пина
    "mode_unreadable": {},# abs_path (str) → причина, по которой режим не снят
    "allow_drift": False, # осознанное согласие автора, снятое в момент пина
}

#: Вердикты читателя: каждое чтение отправляемых байтов оставляет след.
#: Пустой список при непустой доставке сам по себе есть находка (читателя не
#: позвали), и её видно тесту проводки.
_PIN_VERDICTS: list = []

#: Вердикты второй оси — РЕЖИМА файла (x-бит). Список ОТДЕЛЬНЫЙ намеренно:
#: смешай их, и «сверено у 16 чтений» перестало бы отвечать на вопрос «а режим
#: кто сверял» — число выросло бы от второй оси, а молчание первой стало бы
#: невидимым (инв. #17: у каждого производителя числа свои три исхода).
_MODE_VERDICTS: list = []


def reset_delivery_pin() -> None:
    """Снять слепок (для тестов и повторных прогонов в одном процессе)."""
    _DELIVERY_PIN.update({"taken": False, "at": None, "digests": {},
                          "unreadable": {}, "modes": {},
                          "mode_unreadable": {}, "allow_drift": False})
    _PIN_VERDICTS.clear()
    _MODE_VERDICTS.clear()
    _SYNTAX_VERDICTS.clear()
    _SYNTAX_GATE["called"] = False
    _TREE_VERDICTS.clear()


# ══════════════════════════════════════════════════════════════════════════════
# ДЕРЕВО, ИЗ КОТОРОГО ЧИТАЮТСЯ БАЙТЫ, ОБЯЗАНО БЫТЬ НАЗВАНО (ADR-796)
#
# Пин выше закрыл окно «гейт судил одни байты, а уехали другие». Эта дверь
# отвечает на вопрос, который стоит ДО него и которого до ADR-796 не задавал
# никто: байты КАКОГО ФАЙЛА мы вообще взяли. Относительный путь разрешался от
# константы :data:`PROJECT_ROOT`, то есть от ПРОД-дерева, а не от дерева, которое
# сессия собрала и протестировала, и у этого умолчания две РАЗНЫЕ судьбы:
#
#   * файла по такому пути в проде НЕТ  → `FileNotFoundError`, громкий отказ;
#   * файл по такому пути в проде ЕСТЬ  → читаются ЕГО байты, и не печатается
#                                         ни одного предупреждения.
#
# Замер цикла #918 (живой пушер, `--dry-run`): из шестнадцати объявленных
# относительными путями файлов семь в прод-дереве отсутствовали и честно
# покраснели, а восьмой — `docs/STATE.md` — там ЕСТЬ, и слепок записал про него
# blob ПРОД-копии (`0fcb13322791`) вместо байтов рабочего дерева
# (`b29ddbf48aba`, именно они и уехали потом на origin). Прод-копия `STATE.md`
# дрейфует от origin ⇒ доставка относительным путём увезла бы на `main`
# локальный дрейф прод-дерева вместо работы цикла, МОЛЧА и с кодом возврата 0.
# Спасло ровно то, что семь путей из шестнадцати в прод-дереве не существовали.
#
# Защита от подмены байтов (ADR-774) этого НЕ ловит по построению: она пинует
# байты ТОГО ЖЕ неверного файла, и сверка их ПОДТВЕРЖДАЕТ — «сверять одно и то
# же с самим собой» уже знакомый класс.
#
# Три исхода, как велит инв. #17, и они РАЗЛИЧИМЫ:
#   * дерево ОДНО (каталог вызова и есть прод-корень) → путь прежний, молча;
#   * деревья разные, файл найден в ОДНОМ из них      → он и читается, дерево
#                                                       НАЗВАНО вслух;
#   * деревья разные, и выбор достался бы умолчанию   → `AmbiguousDeliveryTree`,
#     (файл только в проде ЛИБО байты расходятся)       код 12, с печатью ВСЕХ
#                                                       кандидатов и их blob-ов.
# Четвёртый случай — байты кандидатов СОВПАЛИ: это «измерено и равно», и оно
# печатается, а не молчит, иначе «не спрашивали» было бы неотличимо от
# «спросили и расхождения нет».
#
# Осознанный обход — `--allow-prod-root-relative`
# (`SPA_PUSH_ALLOW_PROD_ROOT_RELATIVE=1`): «да, я имею в виду ПРОД-дерево». Он
# ПЕЧАТАЕТСЯ, как и все прочие обходы этого инструмента.
# ══════════════════════════════════════════════════════════════════════════════

DELIVERY_TREE_EXIT = 12


class AmbiguousDeliveryTree(ValueError):
    """Относительный путь, у которого дерево-источник досталось бы умолчанию.

    Это НЕ «файл не найден» и НЕ «байты подменили»: это «я не знаю, байты какого
    файла ты имеешь в виду, и молча выбирать прод-дерево не стану». Направление
    ошибки выбрано осознанно — отказ, а не доставка чужих байтов под кодом 0.
    """


#: Объявленное согласие читать относительные пути от ПРОД-дерева. Живёт на
#: модуле по той же причине, что и :data:`_DELIVERY_PIN`: дверей доставки две,
#: читателей пути три, и протаскивать согласие параметром через три подписи
#: значило бы развести «половину инъекции» — ровно ту бомбу, про которую
#: `.claude/rules/deployment.md` (урок #453).
_ALLOW_PROD_ROOT_RELATIVE: bool = False

#: Вердикты этой двери: по записи на КАЖДЫЙ разрешённый относительный путь.
#: Нужны тесту проводки и затем, чтобы один и тот же вердикт не печатался трижды
#: (пин, `resolve_files`, `push_file` спрашивают один и тот же путь).
_TREE_VERDICTS: list = []


def declare_prod_root_relative(allow: bool) -> None:
    """Объявить согласие читать относительные пути от ПРОД-дерева."""
    global _ALLOW_PROD_ROOT_RELATIVE
    _ALLOW_PROD_ROOT_RELATIVE = bool(allow)


def reset_delivery_tree_verdicts() -> None:
    """Забыть вердикты двери (для тестов и повторных прогонов в одном процессе)."""
    _TREE_VERDICTS.clear()


def _candidate_trees(project_root, runner_tree, cwd) -> list:
    """`[(ярлык, дерево)]` без повторов. ПРОД-дерево ПЕРВЫМ: оно и есть умолчание.

    Повторы снимаются по `resolve()`, а не по строке: `/tmp` и `/private/tmp` на
    macOS — одно дерево, и считать их двумя значило бы печатать расхождение там,
    где его нет.
    """
    out, seen = [], set()
    for label, tree in (("ПРОД-дерево", project_root),
                        ("дерево пушера", runner_tree),
                        ("каталог вызова", cwd)):
        if tree is None:
            continue
        try:
            key = str(Path(tree).resolve())
        except OSError:
            key = str(tree)
        if key in seen:
            continue
        seen.add(key)
        out.append((label, Path(tree)))
    return out


def _blob_or_unmeasured(path) -> str:
    """git-blob-sha файла либо «НЕ ИЗМЕРЕНО: причина» — третий исход (инв. #17).

    Нечитаемый кандидат не получает ни пустой строки, ни совпадения с соседом:
    и то, и другое превратило бы «не прочитали» в «расхождения нет».
    """
    try:
        return git_blob_sha(Path(path).read_bytes())
    except OSError as exc:
        return f"НЕ ИЗМЕРЕНО: {type(exc).__name__}"


def _tree_verdict(file_arg: str, verdict: str, text: str) -> None:
    """Записать вердикт двери и напечатать его ОДИН раз на (путь, вердикт)."""
    key = (str(file_arg), verdict)
    first = key not in {(v["file_arg"], v["verdict"]) for v in _TREE_VERDICTS}
    _TREE_VERDICTS.append({"file_arg": str(file_arg), "verdict": verdict, "text": text})
    if first:
        print(f"  {text}")


def _tree_refusal(file_arg, rows: list, why: str) -> str:
    """Текст отказа: ВСЕ кандидаты, их blob-ы и настоящее лекарство."""
    lines = [f"дерево-источник относительного пути `{file_arg}` досталось бы УМОЛЧАНИЮ "
             f"(`PROJECT_ROOT` = ПРОД-дерево): {why}. Доставка отменена ДО ЛЮБОЙ записи "
             f"(fail-CLOSED, инв. #2, ADR-796). Кандидаты:"]
    for row in rows:
        if row["exists"]:
            lines.append(f"    {row['label']}: {row['path']} — blob {row['blob']}")
        else:
            lines.append(f"    {row['label']}: {row['path']} — файла НЕТ")
    lines.append("  Что делать: объявить АБСОЛЮТНЫЙ путь того дерева, которое ты собрал "
                 "и протестировал (CLAUDE.md: «пуш — ABSOLUTE пути»). Если ты "
                 "действительно имеешь в виду прод-дерево — сказать это вслух: "
                 "`--allow-prod-root-relative` (или "
                 "`SPA_PUSH_ALLOW_PROD_ROOT_RELATIVE=1`).")
    return "\n".join(lines)


def resolve_delivery_path(file_arg, *, project_root=None, runner_tree=None,
                          cwd=None, allow_prod_root=None) -> Path:
    """Абсолютный путь отправляемого файла — с НАЗВАННЫМ деревом-источником.

    ОДНА дверь на всех трёх читателей пути (:func:`_delivery_abs`,
    :func:`resolve_files`, :func:`push_file`). Разойдись они — пин лёг бы на один
    файл, а уехал бы другой, то есть вернулся бы предмет ADR-774 с другой стороны.

    Абсолютный путь не трогается НИ БИТОМ: он уже назвал своё дерево сам, и
    именно этого требует `CLAUDE.md`. Относительный путь судится по трём
    кандидатам — прод-дерево (умолчание), дерево запущенного пушера
    (:data:`MODULE_FILE`) и каталог вызова; `project_root=None` читает
    :data:`PROJECT_ROOT` в момент ВЫЗОВА, иначе константу нельзя подменить в тестах.
    """
    local = Path(file_arg)
    if local.is_absolute():
        return local

    if project_root is None:
        project_root = PROJECT_ROOT
    if runner_tree is None:
        runner_tree = Path(MODULE_FILE).parent
    if cwd is None:
        try:
            cwd = Path.cwd()
        except OSError:
            cwd = None
    if allow_prod_root is None:
        allow_prod_root = _ALLOW_PROD_ROOT_RELATIVE

    trees = _candidate_trees(project_root, runner_tree, cwd)
    prod_path = Path(trees[0][1]) / local
    if len(trees) == 1:
        # Каталог вызова И есть прод-корень (штатный autopush из launchd):
        # спрашивать нечего, поведение прежнее до бита.
        return prod_path

    rows = []
    for label, tree in trees:
        cand = Path(tree) / local
        try:
            exists = cand.is_file()
        except OSError:
            exists = False
        rows.append({"label": label, "path": cand, "exists": exists,
                     "blob": _blob_or_unmeasured(cand) if exists else None})

    existing = [r for r in rows if r["exists"]]
    if not existing:
        # Ни в одном дереве файла нет: про это внятнее отказывают читатели ниже
        # по стеку («Файл не найден»), и подменять их отказ своим значило бы
        # сделать громкий случай тише.
        return prod_path

    uniq = {}
    for row in existing:
        try:
            key = str(row["path"].resolve())
        except OSError:
            key = str(row["path"])
        uniq.setdefault(key, row)

    if len(uniq) == 1:
        only = next(iter(uniq.values()))
        if only["label"] != "ПРОД-дерево":
            _tree_verdict(file_arg, "named",
                          f"дерево НАЗВАНО: `{file_arg}` прочитан из "
                          f"{only['label']} ({only['path']}), blob "
                          f"{only['blob'][:12]}; в прод-дереве файла нет")
            return only["path"]
        if not allow_prod_root:
            raise AmbiguousDeliveryTree(_tree_refusal(
                file_arg, rows,
                "файл есть ТОЛЬКО в прод-дереве, а позвали из другого дерева"))
        _tree_verdict(file_arg, "declared_prod",
                      f"ОБХОД ОБЪЯВЛЕН (--allow-prod-root-relative): `{file_arg}` "
                      f"читается из ПРОД-дерева ({only['path']}), blob "
                      f"{only['blob'][:12]}, хотя позвали из другого дерева")
        return only["path"]

    blobs = [r["blob"] for r in existing]
    agreed = (len(set(blobs)) == 1
              and not blobs[0].startswith("НЕ ИЗМЕРЕНО"))
    if agreed:
        chosen = existing[0]
        _tree_verdict(file_arg, "agreed",
                      f"деревьев {len(uniq)}, байты СОВПАЛИ (blob "
                      f"{blobs[0][:12]}) — `{file_arg}` читается из "
                      f"{chosen['label']} ({chosen['path']})")
        return chosen["path"]

    if not allow_prod_root:
        raise AmbiguousDeliveryTree(_tree_refusal(
            file_arg, rows,
            "один и тот же путь указывает на РАЗНЫЕ байты в разных деревьях"))
    _tree_verdict(file_arg, "declared_prod",
                  f"ОБХОД ОБЪЯВЛЕН (--allow-prod-root-relative): `{file_arg}` "
                  f"читается из ПРОД-дерева ({prod_path}), хотя байты кандидатов "
                  f"РАСХОДЯТСЯ")
    return prod_path


def _delivery_abs(file_arg) -> str:
    """Абсолютный путь ровно по тем же правилам, что :func:`resolve_files`.

    Общая нормализация обязательна: разойдись она — пин лёг бы на один ключ, а
    читатель спросил бы другой, и сторож тихо перестал бы существовать
    (`unmeasured` на каждом файле выглядел бы свойством окружения).
    """
    return str(resolve_delivery_path(file_arg))


def pin_delivery_bytes(file_args: list, allow_drift: bool = False,
                       runner_file: Optional[str] = None) -> dict:
    """Снять слепок отправляемых байтов. Зовётся ПЕРВЫМ, до всех гейтов.

    Печатает манифест — по строке на файл. Это не украшение: именно эти числа
    доставляющая сессия выписывает в ADR, и до ADR-774 она считала их руками
    (`md5` после пуша), то есть ПОСЛЕ момента, о котором утверждала.

    Повторный вызов слепок НЕ ПЕРЕСНИМАЕТ: пересъёмка стёрла бы наблюдение,
    ради которого пин и берётся, — и сделала бы «подменили байты между двумя
    пинами» невидимым. Второй вызов честно говорит, что слепок уже снят.

    Нечитаемый файл слепка не получает, но и отказа тут НЕ вызывает: про
    отсутствующий файл внятнее отказывает :func:`resolve_files` ниже по стеку.
    Причина записывается, и читатель назовёт её третьим исходом.
    """
    if _DELIVERY_PIN["taken"]:
        print(f"  слепок байтов уже снят ({_DELIVERY_PIN['at']}, "
              f"файлов {len(_DELIVERY_PIN['digests'])}) — не переснимаю")
        return dict(_DELIVERY_PIN)

    digests, unreadable = {}, {}
    modes, mode_unreadable = {}, {}
    for fa in file_args:
        key = _delivery_abs(fa)
        try:
            digests[key] = git_blob_sha(Path(key).read_bytes())
        except OSError as e:
            unreadable[key] = f"{type(e).__name__}: {e}"
        # РЕЖИМ снимается в ТОТ ЖЕ такт, что и байты, и тем же предикатом, что
        # стоял в `tree_entry_mode` (`os.access(..., os.X_OK)`) — направление
        # не меняется, меняется МОМЕНТ замера. `os.access` на отсутствующем
        # пути отвечает `False`, то есть молча дал бы `100644`: поэтому режим
        # записывается только у пути, который СУЩЕСТВУЕТ, а у остального —
        # названная причина (инв. #17).
        try:
            if not Path(key).exists():
                raise FileNotFoundError(f"пути нет: {key}")
            modes[key] = EXEC_MODE if os.access(key, os.X_OK) else BLOB_MODE
        except OSError as e:
            mode_unreadable[key] = f"{type(e).__name__}: {e}"

    _DELIVERY_PIN.update({
        "taken": True,
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "digests": digests,
        "unreadable": unreadable,
        "modes": modes,
        "mode_unreadable": mode_unreadable,
        "allow_drift": bool(allow_drift),
    })
    _PIN_VERDICTS.clear()
    _MODE_VERDICTS.clear()

    set_digest = hashlib.sha1(
        "".join(f"{k}:{v}" for k, v in sorted(digests.items())).encode()
    ).hexdigest() if digests else None

    print(f"  слепок байтов снят: файлов {len(digests)}"
          f"{f', НЕ ПРОЧИТАНО {len(unreadable)}' if unreadable else ''}"
          f"{f', слепок набора {set_digest[:12]}' if set_digest else ''}")
    for key in sorted(digests):
        print(f"    {digests[key][:12]}  {_display_path(key)}"
              f"{'  (exec)' if modes.get(key) == EXEC_MODE else ''}")
    for key in sorted(unreadable):
        print(f"    НЕ ИЗМЕРЕНО   {_display_path(key)} — {unreadable[key]}")
    for key in sorted(mode_unreadable):
        if key not in unreadable:
            print(f"    РЕЖИМ НЕ ИЗМЕРЕН  {_display_path(key)} — "
                  f"{mode_unreadable[key]}")
    if allow_drift:
        print("    ⚠️  --allow-bytes-drift: расхождение байтов со слепком "
              "будет НАЗВАНО, но доставку не остановит")
    return dict(_DELIVERY_PIN)


def _display_path(abs_path: str) -> str:
    """Короткое имя для печати: путь внутри репо, если он определим."""
    try:
        return repo_relative_path(Path(abs_path))
    except Exception:
        return abs_path


def read_delivery_bytes(abs_path) -> bytes:
    """ЕДИНСТВЕННАЯ дверь к байтам, которые уезжают. Сверяет их со слепком.

    Все четыре прежних чтения (`push_file`, `create_blob`, `split_unchanged`,
    `build_entries`) шли мимо друг друга: один и тот же путь читался с диска
    дважды за пуш, с разбросом 0.90…3.87 с (замер #890), и решение об
    идемпотентности принималось по ОДНОМУ чтению, а уезжало содержимое ДРУГОГО.
    Теперь читатель один, и у него есть, с чем сравнить.
    """
    key = str(abs_path if isinstance(abs_path, Path) else Path(abs_path))
    data = Path(key).read_bytes()

    if not _DELIVERY_PIN["taken"]:
        # Третий исход: слепка нет, значит сверять НЕ С ЧЕМ. Это не «чисто».
        _PIN_VERDICTS.append({"path": key, "state": "unmeasured",
                              "reason": "слепок байтов не снимался: "
                                        "`pin_delivery_bytes` не зван"})
        return data

    pinned = _DELIVERY_PIN["digests"].get(key)
    if pinned is None:
        reason = _DELIVERY_PIN["unreadable"].get(key)
        note = (f"в момент пина файл НЕ ПРОЧИТАН ({reason})" if reason else
                "пути НЕТ в слепке — набор изменился ПОСЛЕ момента решения "
                "«отправляю это»")
        _PIN_VERDICTS.append({"path": key, "state": "mismatch", "reason": note})
        _refuse_drift(key, note)
        return data

    actual = git_blob_sha(data)
    if actual != pinned:
        note = (f"слепок {pinned[:12]} ≠ диск {actual[:12]} "
                f"(снят {_DELIVERY_PIN['at']})")
        _PIN_VERDICTS.append({"path": key, "state": "mismatch", "reason": note})
        _refuse_drift(key, note)
        return data

    _PIN_VERDICTS.append({"path": key, "state": "match", "sha": actual})
    return data


def _refuse_drift(key: str, note: str) -> None:
    """Отказ fail-CLOSED, либо НАЗВАННЫЙ обход. Молчания нет ни в одной ветке."""
    if _DELIVERY_PIN["allow_drift"]:
        print(f"  ⚠️  байты разошлись со слепком, но обход объявлен "
              f"(--allow-bytes-drift): {_display_path(key)} — {note}")
        return
    raise DeliveryBytesDrifted(
        f"байты {_display_path(key)} разошлись со слепком, снятым в момент "
        f"решения «отправляю это»: {note}.\n"
        f"Это значит, что ВСЕ гейты этого пуша (инструмент доставки, окно "
        f"мутационного прибора, номера ADR, запись ответа владельца, запись "
        f"изменения, owner-gate сайта) судили ДРУГИЕ байты — те, что уехали "
        f"бы, не судил никто.\n"
        f"Что делать: понять, кто пишет в этот файл (соседняя сессия? "
        f"регенератор `_BOARD.md`? мутационный прибор — "
        f"`python3 scripts/delta_mutation_run.py --window-check`?), и "
        f"повторить пуш на устоявшемся дереве.\n"
        f"Осознанно продолжить: --allow-bytes-drift (или "
        f"SPA_PUSH_ALLOW_BYTES_DRIFT=1) — тогда расхождение будет НАЗВАНО, "
        f"но доставку не остановит.")


def read_delivery_mode(abs_path) -> str:
    """ЕДИНСТВЕННАЯ дверь к РЕЖИМУ файла, который уезжает. Сверяет со слепком.

    Возвращает режим записи дерева git (`100755`/`100644`) и оставляет след в
    :data:`_MODE_VERDICTS`. Три исхода различимы (инв. #17):

    * слепок снят и режим совпал → доставка измерена по второй оси;
    * слепок снят и режим РАЗОШЁЛСЯ → :class:`DeliveryModeDrifted` (fail-CLOSED),
      либо НАЗВАННЫЙ обход при `--allow-bytes-drift`;
    * слепок НЕ СНЯТ (библиотечный вызов `batch_push` минуя CLI) → `unmeasured`
      с причиной: отказывать здесь было бы неверно, а молчать — значило бы
      сделать «не измерено» неотличимым от «сверено».

    Возвращается режим С ДИСКА, а не из слепка, — ровно как дверь байтов
    отдаёт байты с диска: задача двери НАЗВАТЬ расхождение, а не подменить
    наблюдение. При совпадении это одно и то же число; при объявленном обходе
    уезжает то, что автор объявил, что готов отдать.
    """
    key = str(abs_path if isinstance(abs_path, Path) else Path(abs_path))
    actual = EXEC_MODE if os.access(key, os.X_OK) else BLOB_MODE

    if not _DELIVERY_PIN["taken"]:
        _MODE_VERDICTS.append({"path": key, "state": "unmeasured",
                               "reason": "слепок не снимался: "
                                         "`pin_delivery_bytes` не зван"})
        return actual

    pinned = _DELIVERY_PIN["modes"].get(key)
    if pinned is None:
        reason = _DELIVERY_PIN["mode_unreadable"].get(key)
        note = (f"в момент пина режим НЕ ИЗМЕРЕН ({reason})" if reason else
                "пути НЕТ в слепке режимов — набор изменился ПОСЛЕ момента "
                "решения «отправляю это»")
        _MODE_VERDICTS.append({"path": key, "state": "mismatch", "reason": note})
        _refuse_mode_drift(key, note)
        return actual

    if actual != pinned:
        note = (f"слепок {pinned} ≠ диск {actual} (снят {_DELIVERY_PIN['at']})")
        _MODE_VERDICTS.append({"path": key, "state": "mismatch", "reason": note})
        _refuse_mode_drift(key, note)
        return actual

    _MODE_VERDICTS.append({"path": key, "state": "match", "mode": actual})
    return actual


def _refuse_mode_drift(key: str, note: str) -> None:
    """Отказ fail-CLOSED по второй оси, либо НАЗВАННЫЙ обход. Молчания нет."""
    if _DELIVERY_PIN["allow_drift"]:
        print(f"  ⚠️  РЕЖИМ разошёлся со слепком, но обход объявлен "
              f"(--allow-bytes-drift): {_display_path(key)} — {note}")
        return
    raise DeliveryModeDrifted(
        f"РЕЖИМ {_display_path(key)} разошёлся со слепком, снятым в момент "
        f"решения «отправляю это»: {note}.\n"
        f"Байты при этом могли не меняться — поэтому дверь байтов молчит, и до "
        f"ADR-776 молчало ВСЁ: x-бит измерялся отдельным, более поздним "
        f"чтением диска.\n"
        f"Чем это кончается: режим `100644` у обёртки, которую запускает "
        f"launchd, означает мёртвого агента (exit 126) и не виден ни по одному "
        f"пульсу — 2026-08-04 так обесточило 67 из 69 агентов на пять часов "
        f"(`.claude/rules/deployment.md`, п. 3).\n"
        f"Что делать: вернуть права (`chmod +x`) либо понять, кто их снял "
        f"(синхронизация дерева? чужая сессия?), и повторить пуш.\n"
        f"Осознанно продолжить: --allow-bytes-drift (или "
        f"SPA_PUSH_ALLOW_BYTES_DRIFT=1) — тогда расхождение будет НАЗВАНО, "
        f"но доставку не остановит.")


def delivery_mode_summary() -> str:
    """Одна строка итога по второй оси. Своя строка, а не слагаемое первой."""
    if not _MODE_VERDICTS:
        return "слепок режимов: читателя не позвали НИ РАЗУ"
    states = {}
    for v in _MODE_VERDICTS:
        states[v["state"]] = states.get(v["state"], 0) + 1
    if states.get("mismatch"):
        return (f"слепок режимов: РАСХОЖДЕНИЙ {states['mismatch']} "
                f"(обход объявлен)")
    if states.get("unmeasured"):
        return (f"слепок режимов: НЕ ИЗМЕРЕНО у {states['unmeasured']} "
                f"чтени(я/й) — слепок не снимался")
    return f"слепок режимов сверен у {states.get('match', 0)} чтени(я/й)"


def delivery_pin_summary() -> str:
    """Одна строка итога для вывода пуша. «Не измерено» видно, а не молчит."""
    if not _PIN_VERDICTS:
        return "слепок байтов: читателя не позвали НИ РАЗУ"
    states = {}
    for v in _PIN_VERDICTS:
        states[v["state"]] = states.get(v["state"], 0) + 1
    if states.get("mismatch"):
        return (f"слепок байтов: РАСХОЖДЕНИЙ {states['mismatch']} "
                f"(обход объявлен)")
    if states.get("unmeasured"):
        return (f"слепок байтов: НЕ ИЗМЕРЕНО у {states['unmeasured']} чтени(я/й) "
                f"— слепок не снимался")
    return f"слепок байтов сверен у {states.get('match', 0)} чтени(я/й)"


# ══════════════════════════════════════════════════════════════════════════════
# ТРЕТЬЯ ОСЬ ТОГО ЖЕ ПИНА: А ЭТИ БАЙТЫ ВООБЩЕ PYTHON? (ADR-886)
#
# Пин выше отвечает «те ли это байты» (ADR-774), дверь режима — «тот ли это
# x-бит» (ADR-776), дверь дерева — «байты КАКОГО файла» (ADR-796). Ни один из
# трёх вопросов не про то, ЯВЛЯЕТСЯ ли уезжающее содержимое кодом.
#
# АВАРИЯ, КОТОРУЮ ЭТА ОСЬ ВОСПРОИЗВОДИТ (цикл #1000, ADR-885). Коммит
# `f4612d8e9` увёз на `main` `spa_core/monitoring/card_acceptance.py`,
# СЛОМАННЫЙ СИНТАКСИЧЕСКИ: `unterminated string literal` на строке 10658. Файл
# не импортируется ВОВСЕ — вместе с ним на `main` умер весь реестр проб
# приёмки. Причина измерена: файл в дереве доставки переписал не мутационный
# прибор, а ТЕСТ (`spa_core/tests/test_green_by_construction_census.py`
# инструментирует исходники НА МЕСТЕ, перепись ADR-543; в испорченной копии
# 1065 вставок `_GBC_REC`), и строка вышла битой наложением двух перезаписей.
#
# ТРИ СУЩЕСТВУЮЩИХ СТОРОЖА ОТВЕТИЛИ ВЕРНО И МИМО:
#
#   * окно мутационного прибора (`--window-check`, ADR-772) → «ОКНА НЕТ», код 0.
#     Запись `.mutation_window/window.json` есть только у `delta_mutation_run.py`;
#     у инструментирующего ТЕСТА её нет ПО ПОСТРОЕНИЮ;
#   * слепок байтов (ADR-774) → «сверено у 28 чтений». Он пинует байты ТОГО ЖЕ
#     файла и сверил испорченные с испорченными — сверять одно с самим собой
#     уже знакомый класс;
#   * дерево доставки названо (ADR-796) → названо ВЕРНО. Испорчено было именно
#     названное дерево.
#
# Этот вопрос НЕ ДУБЛИРУЕТ пин: пин отвечает «байты не подменились», а эта ось —
# «байты вообще являются Python». У аварии #1000 пин был зелёным и правдивым.
#
# Три исхода, как велит инв. #17, и они РАЗЛИЧИМЫ:
#   * компилируется                    → доставка измерена по третьей оси;
#   * НЕ компилируется                 → `DeliveredBytesAreNotPython`, код 15,
#                                        с именем файла, строкой и причиной;
#   * слепок байтов НЕ ПРОЧИТАН        → `unmeasured` с НАЗВАННОЙ причиной.
#     (файла нет / не читается)          Отказывать здесь было бы неверно: про
#                                        отсутствующий файл внятнее отказывает
#                                        `resolve_files` ниже по стеку
#                                        («Файл не найден»), и два отказа на
#                                        одно наблюдение спорили бы именами.
#                                        МОЛЧАТЬ тоже нельзя — тогда «не
#                                        измерено» стало бы неотличимо от
#                                        «компилируется».
#
# ЧЕГО ЭТА ОСЬ НЕ ЗАКРЫВАЕТ, и это сказано вслух:
#   * вопрос задаётся только тому, кто ОБЪЯВИЛ себя Python (`*.py`). Сломанный
#     JSON, YAML или Astro этой дверью не судится — у каждого языка свой
#     разборщик, и выдумывать их здесь значило бы завести ещё одну меру,
#     которая отвечает «я не умею» под видом «чисто»;
#   * «компилируется» НЕ значит «работает»: `compile()` не исполняет модуль и
#     об импортах не знает. Это ответ на вопрос «байты являются кодом», а не на
#     вопрос «код верен» — последний остаётся у предписанного прогона;
#   * библиотечный вызов `batch_push` минуя CLI гейта не проходит (как и все
#     соседние гейты этой семьи — сверка инструмента, окно прибора, номера
#     ADR). Это видно: итог третьей оси печатается рядом с первыми двумя и в
#     таком вызове честно говорит «гейт не зван».
# ══════════════════════════════════════════════════════════════════════════════

NOT_PYTHON_EXIT = 15


class DeliveredBytesAreNotPython(RuntimeError):
    """Уезжающий `*.py` не разбирается интерпретатором.

    Это НЕ «тесты не прошли» и НЕ «байты подменились»: это «того, что уезжает,
    интерпретатор не примет вообще». Направление ошибки выбрано осознанно —
    отказ, а не доставка под зелёной печатью трёх чужих вопросов.
    """


#: Вердикты третьей оси. Список ОТДЕЛЬНЫЙ от `_PIN_VERDICTS` намеренно: смешай
#: их, и «сверено у 28 чтений» перестало бы отвечать на вопрос «а компиляцию
#: кто спрашивал» (тот же довод, что у `_MODE_VERDICTS`).
_SYNTAX_VERDICTS: list = []

#: БЫЛ ЛИ ГЕЙТ ЗВАН — отдельное наблюдение, и список вердиктов на этот вопрос
#: НЕ отвечает. ПОПРАВКА того же цикла #1001, найденная чтением своего же
#: вывода: пуш из двух `.md` печатал «гейт не зван НИ РАЗУ», хотя гейт был
#: ЗВАН и судить ему было нечего. Два РАЗНЫХ состояния под одной строкой —
#: ровно тот класс, против которого написан ADR-886; «пустой перечень» значит
#: либо «не спрашивали», либо «спросили, и Python в наборе не было».
_SYNTAX_GATE: dict = {"called": False}


def _syntax_reason(exc: BaseException) -> str:
    """Причина отказа одной строкой: сообщение + МЕСТО, если оно известно."""
    if isinstance(exc, SyntaxError) and exc.lineno:
        where = f"строка {exc.lineno}"
        if exc.offset:
            where += f", столбец {exc.offset}"
        return f"{type(exc).__name__}: {exc.msg} ({where})"
    return f"{type(exc).__name__}: {exc}"


def enforce_delivery_compiles(file_args: list, allow: bool = False,
                              workflows_dir: str | None = None) -> list:
    """Третья ось пина: уезжающий `*.py` обязан разбираться интерпретатором.

    Байты берутся ЕДИНСТВЕННОЙ дверью :func:`read_delivery_bytes` — то есть
    судится ровно то содержимое, которое уедет, и оно же сверено со слепком.
    Читать файл своим `read_bytes` здесь было бы ровно тем дефектом, против
    которого написан ADR-774: гейт судил бы ОДНО чтение, а уехало бы ДРУГОЕ.

    Возвращает перечень вердиктов (по одному на `*.py`). Отказ fail-CLOSED,
    либо НАЗВАННЫЙ обход `--allow-not-python`: молчания нет ни в одной ветке.
    """
    _SYNTAX_VERDICTS.clear()
    _SYNTAX_GATE["called"] = True
    # ВТОРАЯ половина оси сбрасывается ЗДЕСЬ, а не только в своей
    # функции: локальный отказ ниже поднимает исключение и до неё не
    # доходит, а вердикты ПРЕДЫДУЩЕГО зова остались бы в перечне и
    # читались бы как сегодняшние — «не зван» стало бы неотличимо от
    # «сверено на прошлом наборе» (инв. #17).
    _DECLARED_VERDICTS.clear()
    _DECLARED_GATE.update({"called": False, "version": None,
                           "exe": None, "provenance": ""})
    payload: dict = {}
    for fa in file_args:
        key = _delivery_abs(fa)
        if not key.endswith(".py"):
            # Вопрос задаётся только тому, кто объявил себя Python. Прочие
            # расширения — не «прошли», а «не спрашивали», и в итоге они
            # считаются отдельно, чтобы число «сверено» не росло от молчания.
            continue
        try:
            data = read_delivery_bytes(key)
        except OSError as e:
            _SYNTAX_VERDICTS.append({
                "path": key, "state": "unmeasured",
                "reason": f"байты не прочитаны ({type(e).__name__}: {e})"})
            continue
        try:
            compile(data, key, "exec")
        except (SyntaxError, ValueError) as e:
            # ЗАМЕР (цикл #1001, python 3.13.11): нулевой байт в исходнике
            # приходит `SyntaxError`-ом («source code string cannot contain
            # null bytes»), а НЕ `ValueError`. Первая редакция этого
            # комментария утверждала обратное, и выживший мутант №9
            # спецификации ADR-886 нашёл именно ложную посылку, а не дыру
            # покрытия: снятие `ValueError` на этом интерпретаторе не меняет
            # НИ ОДНОГО наблюдаемого исхода.
            # `ValueError` оставлен НАМЕРЕННО и как ЗАЩИТНАЯ ветка: `compile()`
            # документирован как поднимающий его на исходнике с нулевыми
            # байтами, и ветки хватает, чтобы такой файл был отклонён под
            # именем «уезжающее не является Python», а не улетел
            # необработанным исключением с кодом 1 («пушер сломался»).
            # Претензии «эта ветка измерена» здесь НЕТ — она защитная.
            _SYNTAX_VERDICTS.append({"path": key, "state": "not_python",
                                     "reason": _syntax_reason(e)})
        else:
            _SYNTAX_VERDICTS.append({"path": key, "state": "compiles"})
            # Байты для ВТОРОЙ половины оси (ADR-1200) берутся ЗДЕСЬ — у
            # той же единственной двери и в том же проходе. Своё чтение
            # вернуло бы предмет ADR-774 на новом месте.
            payload[key] = data

    print(f"  {delivery_syntax_summary()}")
    for v in _SYNTAX_VERDICTS:
        if v["state"] == "not_python":
            print(f"    НЕ PYTHON     {_display_path(v['path'])} — {v['reason']}")
        elif v["state"] == "unmeasured":
            print(f"    НЕ ИЗМЕРЕНО   {_display_path(v['path'])} — {v['reason']}")

    offenders = [v for v in _SYNTAX_VERDICTS if v["state"] == "not_python"]
    if offenders and allow:
        print("    ⚠️  --allow-not-python: уезжающий файл не разбирается "
              "интерпретатором, это НАЗВАНО, но доставку не остановит")
        return list(_SYNTAX_VERDICTS)
    if offenders:
        names = "; ".join(f"{_display_path(v['path'])} — {v['reason']}"
                          for v in offenders)
        raise DeliveredBytesAreNotPython(
            f"уезжающий Python не разбирается интерпретатором: {names}.\n"
            f"Пин байтов при этом ЗЕЛЁН и правдив — он отвечает «байты не "
            f"подменились», а не «байты являются кодом»: 2026-11-01 коммит "
            f"f4612d8e9 так увёз на main card_acceptance.py с unterminated "
            f"string literal, и вместе с ним умер весь реестр проб приёмки.\n"
            f"Что делать: спросить, КТО переписал файл в дереве доставки — "
            f"мутационный прибор (`python3 scripts/delta_mutation_run.py "
            f"--window-check`) или ПРОГОН, инструментирующий исходники на "
            f"месте (`spa_core/tests/test_green_by_construction_census.py`, "
            f"вставки `_GBC_REC`; `pgrep -f <дерево>` назовёт живой pytest), — "
            f"вернуть байты и повторить пуш.\n"
            f"Осознанно продолжить: --allow-not-python (или "
            f"SPA_PUSH_ALLOW_NOT_PYTHON=1) — тогда отказ станет НАЗВАННЫМ "
            f"предупреждением. Это почти никогда не то, что нужно: файл, "
            f"который не разбирается, не импортируется ВООБЩЕ.")

    # ВТОРАЯ половина оси (ADR-1200): тот же вопрос, но заданный тому, КТО
    # этот код исполнит. Зовётся ПОСЛЕ локального разбора намеренно:
    # локальный отказ дешевле и не требует второго процесса, а байты,
    # которые не разбираются НИГДЕ, незачем везти чужому интерпретатору.
    enforce_delivery_parses_under_declared_python(
        payload, allow=allow, workflows_dir=workflows_dir)
    return list(_SYNTAX_VERDICTS)


def delivery_syntax_summary() -> str:
    """Одна строка итога по третьей оси. Своя строка, а не слагаемое первой.

    Пустой перечень вердиктов НЕ ЕСТЬ один исход: он значит либо «гейта не
    звали» (библиотечный вызов `batch_push` минуя CLI), либо «звали, и `*.py`
    в наборе не было». Склеить их — тот же дефект, что и склеить «не измерено»
    со «сверено»: читатель увидел бы «не зван» у работающего гейта и пошёл бы
    искать несуществующую поломку проводки.
    """
    if not _SYNTAX_VERDICTS:
        if _SYNTAX_GATE["called"]:
            return ("разбор уезжающего Python: в наборе нет ни одного `*.py` — "
                    "судить нечего")
        return "разбор уезжающего Python: гейт не зван НИ РАЗУ"
    states: dict = {}
    for v in _SYNTAX_VERDICTS:
        states[v["state"]] = states.get(v["state"], 0) + 1
    if states.get("not_python"):
        return (f"разбор уезжающего Python: НЕ РАЗБИРАЕТСЯ "
                f"{states['not_python']} файл(ов)")
    if states.get("unmeasured"):
        return (f"разбор уезжающего Python: НЕ ИЗМЕРЕНО у "
                f"{states['unmeasured']} файл(ов) — байты не прочитаны")
    return (f"разбор уезжающего Python: сверено {states.get('compiles', 0)} "
            f"файл(ов)")


# ══════════════════════════════════════════════════════════════════════════════
# ВТОРАЯ ПОЛОВИНА СЕДЬМОЙ ОСИ: «КОМПИЛИРУЕТСЯ» — У КОГО ИМЕННО (ADR-1200)
#
# ЗАЧЕМ. Ось выше (ADR-886) спрашивает `compile()` ТЕМ интерпретатором, которым
# запущен пушер. Это ответ на вопрос «компилируется на МОЁМ python», а не на
# нужный «компилируется на python, которым это ИСПОЛНЯТ». Разница измерена и
# стоила `main` красного прогона:
#
#   замер 28.11 (цикл #1278, ADR-1133): `spa_core/monitoring/card_acceptance.py`
#   на `bf747728c` НЕ компилируется интерпретатором 3.9.6 (`SyntaxError`,
#   строка 18745) и компилируется локальным 3.13.11. Форма — f-строка с
#   переносом внутри `{...}`, законная только с 3.12 (PEP 701). Воркфлоу CI
#   объявляют `python-version: '3.11'` в ДЕСЯТИ файлах, раннер 3.11.18 файл
#   отверг — и класс нашёлся ПОЗЖЕ доставки: прогоном CI и утренним аудитом.
#   Весь реестр проб приёмки на `main` при этом не импортировался ВООБЩЕ.
#
# ПОЧЕМУ СОСЕДИ МОЛЧАЛИ, и каждый — ВЕРНО:
#   * ось ADR-886 → «компилируется», и это ПРАВДА про её интерпретатор;
#   * слепок байтов (ADR-774) → «сверено»: байты не подменились;
#   * дерево названо (ADR-796) → названо верно.
#
# ТРИ ЧЕСТНЫХ ОТВЕТА на вопрос «каким интерпретатором», и у каждого цена
# (разбор карточки `inbox-geit-dostavki-sprashivaet-moi-python-a-n`):
#   1. локальный — сегодняшний дефект;
#   2. самый старый на машине (здесь 3.9.6 — аварию поймал бы) — но 3.9
#      отвергает законный `match` (3.10+), то есть сторож краснел бы на ВЕРНОМ
#      состоянии;
#   3. ОБЪЯВЛЕННАЯ версия — верно по ПРЕДМЕТУ: вопрос задаётся тому, кто этот
#      код исполнит. Выбран он.
#
# `ast.parse(..., feature_version=(3, 11))` на этот вопрос НЕ отвечает —
# проверено замером 28.11: флаг не трогает токенизатор, а авария 28.11 была
# именно токенизаторной. Поэтому спрашивается НАСТОЯЩИЙ интерпретатор
# объявленной версии, отдельным процессом.
#
# ОСЬ ADR-886 ПРИ ЭТОМ НЕ ТРОНУТА НИ БАЙТОМ, и это несущая половина решения:
# локальный `compile()` по-прежнему ОТКАЗЫВАЕТ (код 15). Замени его на
# объявленную версию — и на дереве без этого интерпретатора дверь перестала бы
# держать доставку вовсе, то есть ослабление вышло бы под видом починки
# (инв. #16).
#
# ЧЕТЫРЕ ИСХОДА, и они РАЗЛИЧИМЫ (инв. #17):
#   * разбирается объявленной версией        → ось измерена;
#   * НЕ разбирается                         → `DeliveredBytesAreNotPython`,
#                                              код 15, с файлом, причиной,
#                                              объявленной версией и путём
#                                              интерпретатора;
#   * версия НЕ ОБЪЯВЛЕНА воркфлоу           → `unmeasured` с причиной,
#                                              доставку НЕ держит;
#   * интерпретатора этой версии НЕТ         → `unmeasured` с причиной,
#                                              доставку НЕ держит.
#
# ПОСЛЕДНИЕ ДВА НЕ ДЕРЖАТ ДОСТАВКУ, и это НАЗВАННЫЙ выбор — тот же, что у
# десятой (ADR-1060) и одиннадцатой (ADR-1073) двери: отказ остановил бы
# доставку КОДА из-за того, что на ЭТОЙ машине нет чужого интерпретатора,
# ничего не измерив. Молчать тоже нельзя — тогда «не измерено» стало бы
# неотличимо от «сверено».
#
# ЧЕГО ЭТА ОСЬ НЕ ЗАКРЫВАЕТ, и это сказано вслух:
#   * «разбирается» НЕ значит «работает»: `compile()` модуль не исполняет;
#   * версия берётся ИЗ ВОРКФЛОУ дерева ЗАПУЩЕННОГО пушера, и ВЫБОР
#     ПЕЧАТАЕТСЯ. Доставка, меняющая САМИ воркфлоу, судится их НОВОЙ версией
#     только если пушер запущен из того же дерева — «объявление поменяли в
#     наборе» эта дверь не ловит;
#   * ПАТЧ-версия не спрашивается вовсе: грамматика — свойство `major.minor`,
#     а 3.11.18 против 3.11.9 для вопроса «разбирается ли» неразличимы;
#   * вопрос задаётся только тому, кто объявил себя Python (`*.py`) — граница
#     та же, что у оси ADR-886.
# ══════════════════════════════════════════════════════════════════════════════

#: Вердикты ВТОРОЙ половины седьмой оси. Список ОТДЕЛЬНЫЙ от `_SYNTAX_VERDICTS`
#: намеренно: смешай их, и «сверено N файлов» перестало бы отвечать на вопрос
#: «а КТО это сверил» — ровно тот дефект, против которого ось написана.
_DECLARED_VERDICTS: list = []

#: Был ли ЗВАН вопрос об объявленной версии — отдельное наблюдение. Пустой
#: перечень вердиктов значит либо «не звали», либо «звали, и `*.py` не было».
_DECLARED_GATE: dict = {"called": False, "version": None, "exe": None,
                        "provenance": ""}

#: Где живут объявления CI в дереве ЗАПУЩЕННОГО пушера. Не константа пути, а
#: умолчание входа: сцена называет своё дерево воркфлоу сама.
_WORKFLOWS_SUBDIR = ".github/workflows"

#: Форма объявления версии в воркфлоу GitHub Actions.
_PY_VERSION_RE = re.compile(r"python-version\s*:\s*(?P<val>.+)")

#: Версия внутри значения: `'3.11'`, `"3.11"`, `3.11`, `['3.11', '3.12']`.
_PY_LITERAL_RE = re.compile(r"(?P<maj>\d+)\.(?P<min>\d+)")


def declared_ci_python_version(workflows_dir: str | None = None) -> dict:
    """ЕДИНСТВЕННАЯ дверь: какую версию python ОБЪЯВЛЯЮТ воркфлоу CI.

    Берётся САМАЯ СТАРАЯ из объявленных: уезжающие байты обязаны разбираться у
    КАЖДОГО объявленного раннера, а не у самого снисходительного. «Самая новая»
    пропустила бы ровно аварию 28.11 — `test.yml` объявляет матрицу
    `['3.11', '3.12']`, и под 3.12 та f-строка законна.

    Три исхода (инв. #17): версия ИЗМЕРЕНА · объявления НЕТ ни в одном файле ·
    каталог не прочитан. Последние два — `unmeasured` с НАЗВАННОЙ причиной, а
    не умолчание: подставь здесь литерал, и дверь начала бы отвечать о версии,
    которой никто не объявлял.
    """
    where = Path(workflows_dir) if workflows_dir else \
        Path(__file__).resolve().parent / _WORKFLOWS_SUBDIR
    try:
        files = sorted(p for p in where.iterdir() if p.suffix in (".yml", ".yaml"))
    except OSError as e:
        return {"version": None, "state": "unmeasured",
                "reason": f"каталог воркфлоу не прочитан: {where} "
                          f"({type(e).__name__}: {e})",
                "provenance": str(where), "seen": []}
    seen: list = []
    unread = 0
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            unread += 1
            continue
        for m in _PY_VERSION_RE.finditer(text):
            val = m.group("val")
            if "${{" in val:
                # Непрямое объявление (`${{ matrix.python-version }}`): сама
                # матрица объявлена ДРУГОЙ строкой того же файла и уже попадёт
                # в перечень. Считать индирекцию версией значило бы выдумать
                # число там, где его нет.
                continue
            for lit in _PY_LITERAL_RE.finditer(val):
                seen.append((int(lit.group("maj")), int(lit.group("min"))))
    if not seen:
        tail = f"; файлов не прочитано {unread}" if unread else ""
        return {"version": None, "state": "unmeasured",
                "reason": f"ни один воркфлоу в {where} не объявляет "
                          f"`python-version` литералом (файлов {len(files)}"
                          f"{tail})",
                "provenance": str(where), "seen": []}
    oldest = min(seen)
    return {"version": oldest, "state": "declared",
            "reason": "",
            "provenance": f"{where} · файлов {len(files)} · объявлений "
                          f"{len(seen)} · РАЗНЫХ версий "
                          f"{len(set(seen))} · САМАЯ СТАРАЯ выбрана",
            "seen": sorted(set(seen))}


def find_declared_interpreter(version) -> dict:
    """Есть ли на машине интерпретатор ОБЪЯВЛЕННОЙ версии, и какой именно.

    Версия спрашивается У САМОГО интерпретатора (`sys.version_info`), а НЕ у
    имени файла: `python3.11` в имени — это претензия, а не замер (дословно
    урок § «ЛИЧНОСТЬ ПРОЦЕССА в тестах»). Патч-версия не спрашивается: для
    вопроса «разбирается ли» грамматика есть свойство `major.minor`.

    Три исхода: найден · ни один кандидат не ответил этой версией · спросить
    было нечего. Два последних — `unmeasured` с НАЗВАННОЙ причиной.
    """
    if not version:
        return {"path": None, "state": "unmeasured",
                "reason": "версия не названа — спрашивать нечего", "asked": 0}
    maj, minr = version
    cands = [f"python{maj}.{minr}", f"python{maj}", "python",
             f"/usr/bin/python{maj}.{minr}", f"/usr/bin/python{maj}",
             f"/usr/local/bin/python{maj}.{minr}",
             f"/opt/homebrew/bin/python{maj}.{minr}", sys.executable]
    asked = 0
    tried: list = []
    for c in cands:
        exe = c if os.path.isabs(c) else (shutil.which(c) or "")
        if not exe or exe in tried:
            continue
        tried.append(exe)
        asked += 1
        try:
            got = subprocess.run(
                [exe, "-c", "import sys;print(sys.version_info[0],"
                            "sys.version_info[1])"],
                capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            continue
        if got.returncode != 0:
            continue
        try:
            a, b = got.stdout.split()[:2]
            if (int(a), int(b)) == (maj, minr):
                return {"path": exe, "state": "found", "reason": "",
                        "asked": asked}
        except (ValueError, IndexError):
            continue
    return {"path": None, "state": "unmeasured",
            "reason": f"интерпретатора {maj}.{minr} на машине нет: спрошено "
                      f"{asked} кандидат(ов), ни один не ответил этой версией "
                      f"(версию спрашивали У НЕГО, а не у имени файла)",
            "asked": asked}


def _parses_under(exe: str, payload: dict) -> dict:
    """Спросить НАСТОЯЩИЙ интерпретатор: разбирает ли он эти байты.

    Байты уходят ребёнку через stdin в base64 — не через повторное чтение
    файла: читать файл заново значило бы судить ДРУГОЕ содержимое, а не то,
    что уедет (ровно предмет ADR-774). Один процесс на весь набор.
    """
    program = (
        "import base64,json,sys\n"
        "data=json.loads(sys.stdin.read())\n"
        "out={}\n"
        "for k,v in data.items():\n"
        "    try:\n"
        "        compile(base64.b64decode(v),k,'exec')\n"
        "        out[k]=None\n"
        "    except SyntaxError as e:\n"
        "        out[k]='%s: %s (строка %s)'%(type(e).__name__,e.msg,e.lineno)\n"
        "    except Exception as e:\n"
        "        out[k]='%s: %s'%(type(e).__name__,e)\n"
        "print(json.dumps(out))\n")
    wire = {k: base64.b64encode(v).decode("ascii") for k, v in payload.items()}
    try:
        got = subprocess.run([exe, "-c", program], input=json.dumps(wire),
                             capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        return {"state": "unmeasured",
                "reason": f"интерпретатор не ответил: {type(e).__name__}: {e}"}
    if got.returncode != 0:
        return {"state": "unmeasured",
                "reason": f"интерпретатор вышел кодом {got.returncode}: "
                          f"{(got.stderr or '').strip()[:200]}"}
    try:
        return {"state": "answered", "per_file": json.loads(got.stdout)}
    except (ValueError, TypeError) as e:
        return {"state": "unmeasured",
                "reason": f"ответ интерпретатора не разобран: "
                          f"{type(e).__name__}: {e}"}


def enforce_delivery_parses_under_declared_python(
        payload: dict, allow: bool = False,
        workflows_dir: str | None = None) -> list:
    """Вторая половина седьмой оси: байты обязаны разбираться ОБЪЯВЛЕННОЙ
    версией python, а не той, которой запущен пушер.

    `payload` — уже прочитанные ЕДИНСТВЕННОЙ дверью :func:`read_delivery_bytes`
    байты (`путь → bytes`). Своего чтения здесь нет НАМЕРЕННО: ось ADR-886
    их уже взяла, и второе чтение вернуло бы предмет ADR-774 на новом месте.
    """
    _DECLARED_VERDICTS.clear()
    _DECLARED_GATE.update({"called": True, "version": None, "exe": None,
                           "provenance": ""})
    decl = declared_ci_python_version(workflows_dir)
    _DECLARED_GATE["version"] = decl["version"]
    _DECLARED_GATE["provenance"] = decl["provenance"]
    if decl["state"] != "declared":
        for key in payload:
            _DECLARED_VERDICTS.append({"path": key, "state": "unmeasured",
                                       "reason": decl["reason"]})
    else:
        found = find_declared_interpreter(decl["version"])
        _DECLARED_GATE["exe"] = found["path"]
        if found["state"] != "found":
            for key in payload:
                _DECLARED_VERDICTS.append({"path": key, "state": "unmeasured",
                                           "reason": found["reason"]})
        elif payload:
            answer = _parses_under(found["path"], payload)
            if answer["state"] != "answered":
                for key in payload:
                    _DECLARED_VERDICTS.append({"path": key,
                                               "state": "unmeasured",
                                               "reason": answer["reason"]})
            else:
                per = answer["per_file"]
                for key in payload:
                    if key not in per:
                        _DECLARED_VERDICTS.append({
                            "path": key, "state": "unmeasured",
                            "reason": "интерпретатор не ответил об этом файле"})
                    elif per[key] is None:
                        _DECLARED_VERDICTS.append({"path": key,
                                                   "state": "parses"})
                    else:
                        _DECLARED_VERDICTS.append({"path": key,
                                                   "state": "not_declared_python",
                                                   "reason": per[key]})

    print(f"  {delivery_declared_python_summary()}")
    for v in _DECLARED_VERDICTS:
        if v["state"] == "not_declared_python":
            print(f"    НЕ PYTHON {_DECLARED_GATE['version'][0]}."
                  f"{_DECLARED_GATE['version'][1]}  "
                  f"{_display_path(v['path'])} — {v['reason']}")
        elif v["state"] == "unmeasured":
            print(f"    НЕ ИЗМЕРЕНО   {_display_path(v['path'])} — "
                  f"{v['reason']}")

    offenders = [v for v in _DECLARED_VERDICTS
                 if v["state"] == "not_declared_python"]
    if offenders and allow:
        print("    ⚠️  --allow-not-python: уезжающий файл не разбирается "
              "ОБЪЯВЛЕННОЙ версией python, это НАЗВАНО, но доставку не "
              "остановит")
        return list(_DECLARED_VERDICTS)
    if offenders:
        ver = _DECLARED_GATE["version"]
        names = "; ".join(f"{_display_path(v['path'])} — {v['reason']}"
                          for v in offenders)
        raise DeliveredBytesAreNotPython(
            f"уезжающий Python не разбирается ОБЪЯВЛЕННОЙ версией "
            f"{ver[0]}.{ver[1]}: {names}.\n"
            f"Локальный интерпретатор {sys.version_info[0]}."
            f"{sys.version_info[1]} эти байты ПРИНЯЛ, и это не спор: вопрос "
            f"задан тому, кто код ИСПОЛНИТ. Объявление: "
            f"{_DECLARED_GATE['provenance']}; спрошенный интерпретатор: "
            f"{_DECLARED_GATE['exe']}.\n"
            f"Так 28.11 уехал card_acceptance.py с f-строкой PEP 701 "
            f"(законна с 3.12): локальный 3.13 принял, раннер 3.11 отверг, и "
            f"весь реестр проб приёмки на main не импортировался ВООБЩЕ.\n"
            f"Что делать: переписать конструкцию так, чтобы её принимала "
            f"ОБЪЯВЛЕННАЯ версия (у f-строк — вынести выражение из `{{...}}` в "
            f"переменную), и повторить пуш.\n"
            f"Осознанно продолжить: --allow-not-python (или "
            f"SPA_PUSH_ALLOW_NOT_PYTHON=1) — тогда отказ станет НАЗВАННЫМ "
            f"предупреждением.")
    return list(_DECLARED_VERDICTS)


def delivery_declared_python_summary() -> str:
    """Одна строка итога по ВТОРОЙ половине седьмой оси. Своя, а не слагаемое.

    Четыре исхода обязаны дать ЧЕТЫРЕ разные строки: склей их, и «не измерено»
    стало бы неотличимо от «сверено» (инв. #17) — а это и есть fail-OPEN,
    который тише красного отказа.
    """
    if not _DECLARED_VERDICTS:
        if _DECLARED_GATE["called"]:
            return ("разбор ОБЪЯВЛЕННОЙ версией python: в наборе нет ни одного "
                    "`*.py` — судить нечего")
        return "разбор ОБЪЯВЛЕННОЙ версией python: вопрос не зван НИ РАЗУ"
    ver = _DECLARED_GATE["version"]
    label = f"{ver[0]}.{ver[1]}" if ver else "НЕ ОБЪЯВЛЕНА"
    states: dict = {}
    for v in _DECLARED_VERDICTS:
        states[v["state"]] = states.get(v["state"], 0) + 1
    if states.get("not_declared_python"):
        return (f"разбор ОБЪЯВЛЕННОЙ версией python {label}: НЕ РАЗБИРАЕТСЯ "
                f"{states['not_declared_python']} файл(ов)")
    if states.get("unmeasured"):
        why = "объявления версии нет" if ver is None else \
            f"интерпретатора {label} нет либо он не ответил"
        return (f"разбор ОБЪЯВЛЕННОЙ версией python: НЕ ИЗМЕРЕНО у "
                f"{states['unmeasured']} файл(ов) — {why}")
    return (f"разбор ОБЪЯВЛЕННОЙ версией python {label}: сверено "
            f"{states.get('parses', 0)} файл(ов) интерпретатором "
            f"{_DECLARED_GATE['exe']}")


# ══════════════════════════════════════════════════════════════════════════════
# ЧЕТВЁРТАЯ ОСЬ ПИНА: КОЛОНКА «ЗАГОЛОВОК» РЕЕСТРА РЕШЕНИЙ (ADR-889)
#
# ЗАЧЕМ. ADR-838 поставил предел на колонку (200 символов), ADR-840 убрал
# состояние (675 толстых строк → 0) и назвал прибору выход: один вызов
# `python3 scripts/adr_number.py titles --write` берёт заголовок из `H1` файла
# решения. Сторож у класса ЕСТЬ — `spa_core/tests/test_adr_index_titles.py`.
# Чего не было — ВОПРОСА В МОМЕНТ ДОСТАВКИ, и цена этого ИЗМЕРЕНА на живой
# истории: из 38 строк, добавленных в реестр после ADR-840 (замер 01.11 по
# зеркалу, 39 коммитов `docs/decisions/INDEX.md`), ЧЕТЫРЕ были толстыми В
# МОМЕНТ ДОБАВЛЕНИЯ — ADR-853 (205), ADR-854 (365), ADR-886 (201), ADR-887
# (283). Каждая уехала на `main` МОЛЧА и красила там чужой прогон до тех пор,
# пока следующий цикл не позовёт прибор руками; два из четырёх так и ждали
# двое суток (заказ G886 п. 2 назвал их «самым дешёвым из девяти красных»).
#
# ПОЧЕМУ ИМЕННО ЗДЕСЬ. Это пятый член семейства «доставка не спрашивает»
# (`.claude/rules/deployment.md`): окно прибора · окно доставки · дерево байтов
# · байты не Python — и теперь строка реестра. Все предыдущие сторожа отвечают
# верно и мимо: пин сверяет байты С САМИМИ СОБОЙ (толстая строка не
# подменилась), гейт разбора судит только `*.py` (`INDEX.md` им не Python), а
# интерлок номеров спрашивает об УНИКАЛЬНОСТИ номера, а не о длине заголовка.
#
# ОДНА ДВЕРЬ РАЗБОРА. Колонку парсит `scripts/adr_number.py::register_title_rows`
# и ничто больше — ровно потому, что ВТОРОЙ разбор у этого реестра уже был и
# ЗАНИЖАЛ длину: `\|` внутри ячейки наивный `split("|")` считает разделителем,
# и у `ADR-831` он отвечал 163 символа против 2 089 канонических (замер ADR-840).
# Своя копия правила здесь означала бы, что гейт пускает через предел ровно те
# строки, из-за которых предел и понадобился.
#
# ТРИ ИСХОДА РАЗЛИЧИМЫ (инв. #17): в пределе · ТОЛСТАЯ (отказ, код 16, с
# номером, длиной и строкой файла) · НЕ ИЗМЕРЕНО с названной причиной (байты не
# прочитаны · не декодируются · разбор не ввезён · ни одной строки в объявленной
# форме). Пустой перечень вердиктов тоже НЕ один исход: «гейта не звали» и
# «звали, а реестра в наборе не было» — разные состояния, и слить их значило бы
# показать «не зван» у исправной проводки (поправка цикла #1001 к ADR-886).
# ══════════════════════════════════════════════════════════════════════════════

FAT_ADR_TITLE_EXIT = 16

#: Путь реестра решений ОТНОСИТЕЛЬНО корня дерева. Вопрос задаётся ТОЛЬКО ему:
#: «колонка заголовка» есть свойство ЭТОЙ таблицы, и спрашивать его у любого
#: markdown значило бы выдумать колонку там, где её нет.
#:
#: С ADR-1046 реестр СОСТАВНОЙ, и частей ДВЕ: живая и архивная. Обе — та же таблица
#: с той же шапкой, поэтому предел колонки касается обеих. Спросить одну живую
#: значило бы, что перенос строки в архив выносит её из-под гейта МОЛЧА — ровно тот
#: класс, против которого гейт написан (ADR-889: вопрос не задавался в момент
#: доставки вовсе, и четыре толстые строки уехали на main).
ADR_REGISTER_REL = "docs/decisions/INDEX.md"
ADR_REGISTER_ARCHIVE_REL = "docs/decisions/INDEX-ARCHIVE.md"
ADR_REGISTER_PARTS = (ADR_REGISTER_REL, ADR_REGISTER_ARCHIVE_REL)


class DeliveredAdrTitleIsFat(RuntimeError):
    """Уезжающий реестр решений несёт заголовок длиннее объявленного предела.

    Отдельный тип (а не общий ``RuntimeError``), чтобы `main()` отличил эту
    находку от «пушер сломался» и вышел СВОИМ кодом: отказ здесь означает, что
    починка известна и стоит один вызов прибора, а не разбирательство.
    """


#: Вердикты четвёртой оси. Список ОТДЕЛЬНЫЙ от `_SYNTAX_VERDICTS` и
#: `_PIN_VERDICTS` намеренно, по тому же доводу, что у них: смешай — и «сверено
#: у N чтений» перестало бы отвечать на вопрос «а колонку кто спрашивал».
_ADR_TITLE_VERDICTS: list = []

#: БЫЛ ЛИ ГЕЙТ ЗВАН — отдельное наблюдение; перечень вердиктов на этот вопрос
#: не отвечает (см. `_SYNTAX_GATE` и поправку цикла #1001).
_ADR_TITLE_GATE: dict = {"called": False}


def _register_parser(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННУЮ дверь разбора строки реестра (ADR-840).

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI, а не из `PROJECT_ROOT`: по
    ADR-796 дерево доставки обязано быть НАЗВАННЫМ, и инструмент, судящий
    байты, приходит оттуда же, откуда пришёл сам судья. `runner_file` — тот же
    приём и тот же довод, что у :func:`enforce_adr_numbers`: batch-CLI обязан
    мерить СВОЁ дерево, а не дерево модуля, который он загрузил.

    Возвращает ``(модуль, None)`` либо ``(None, причина)`` — третий исход у
    ввоза СВОЙ, потому что «прибора нет» и «реестр чист» это разные ответы.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / "scripts" / "adr_number.py"
    try:
        spec = _ilu.spec_from_file_location("_adr_number_for_title_gate", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"{path} не ввезён ({type(exc).__name__}: {exc}) — "
                      f"разбор колонки НЕ ИЗМЕРЕН")
    for need in ("register_title_rows", "TITLE_MAX_CHARS"):
        if not hasattr(mod, need):
            return None, (f"{path} не несёт `{need}` — единственной двери "
                          f"разбора нет, свою здесь заводить ЗАПРЕЩЕНО")
    return mod, None


def enforce_delivery_adr_titles(file_args: list, allow: bool = False,
                                runner_file: Optional[str] = None) -> list:
    """Уезжающая часть реестра решений обязана держать предел колонки.

    Частей ДВЕ (`ADR_REGISTER_PARTS`, ADR-1046) и вопрос один: судится та из них,
    которая уезжает этим пушем.

    Байты берутся ЕДИНСТВЕННОЙ дверью :func:`read_delivery_bytes`: судится
    ровно то содержимое, которое уедет, и оно же сверено со слепком. Своё
    чтение здесь было бы ровно дефектом ADR-774 — гейт судил бы ОДНО чтение, а
    уехало бы ДРУГОЕ.

    Возвращает перечень вердиктов. Отказ fail-CLOSED либо НАЗВАННЫЙ обход
    ``--allow-fat-adr-title``: молчания нет ни в одной ветке.
    """
    _ADR_TITLE_VERDICTS.clear()
    _ADR_TITLE_GATE["called"] = True
    for fa in file_args:
        key = _delivery_abs(fa)
        if not any(key.replace(os.sep, "/").endswith(rel)
                   for rel in ADR_REGISTER_PARTS):
            # Не реестр — это «не спрашивали», а не «прошёл»: иначе число
            # «сверено» росло бы от молчания соседних файлов набора.
            continue
        try:
            data = read_delivery_bytes(key)
        except OSError as e:
            _ADR_TITLE_VERDICTS.append({
                "path": key, "state": "unmeasured",
                "reason": f"байты не прочитаны ({type(e).__name__}: {e})"})
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as e:
            _ADR_TITLE_VERDICTS.append({
                "path": key, "state": "unmeasured",
                "reason": f"байты не декодируются как UTF-8 ({e})"})
            continue
        mod, why = _register_parser(runner_file)
        if mod is None:
            _ADR_TITLE_VERDICTS.append({"path": key, "state": "unmeasured",
                                        "reason": why})
            continue
        rows = mod.register_title_rows(text)
        if not rows:
            # Fail-CLOSED: ни одной строки в объявленной форме ⇒ неизвестно,
            # какая ячейка является заголовком. «Толстых нет» здесь было бы
            # утверждением о замере, которого не было.
            _ADR_TITLE_VERDICTS.append({
                "path": key, "state": "unmeasured",
                "reason": "ни одной строки в объявленной форме "
                          "`| ADR | Заголовок | Статус | Файл |` — "
                          "колонка заголовка НЕ ИЗМЕРЕНА"})
            continue
        limit = mod.TITLE_MAX_CHARS
        fat = [{"key": k, "chars": len(t), "row": n}
               for k, t, n in rows if len(t) > limit]
        _ADR_TITLE_VERDICTS.append({
            "path": key, "state": "fat" if fat else "within_limit",
            "limit": limit, "rows": len(rows), "fat": fat})

    print(f"  {delivery_adr_title_summary()}")
    for v in _ADR_TITLE_VERDICTS:
        if v["state"] == "fat":
            for f in v["fat"]:
                print(f"    ТОЛСТАЯ СТРОКА ADR-{f['key']} — {f['chars']} "
                      f"символов при пределе {v['limit']} "
                      f"({_display_path(v['path'])}:{f['row']})")
        elif v["state"] == "unmeasured":
            print(f"    НЕ ИЗМЕРЕНО   {_display_path(v['path'])} — "
                  f"{v['reason']}")

    offenders = [v for v in _ADR_TITLE_VERDICTS if v["state"] == "fat"]
    if offenders and allow:
        print("    ⚠️  --allow-fat-adr-title: заголовок строки реестра длиннее "
              "предела, это НАЗВАНО, но доставку не остановит")
        return list(_ADR_TITLE_VERDICTS)
    if offenders:
        names = "; ".join(
            f"ADR-{f['key']} ({f['chars']} символов, строка {f['row']})"
            for v in offenders for f in v["fat"])
        raise DeliveredAdrTitleIsFat(
            f"колонка «Заголовок» уезжающего реестра длиннее предела: "
            f"{names}.\n"
            f"Пин байтов при этом ЗЕЛЁН и правдив — он отвечает «байты не "
            f"подменились», а не «строка является заголовком»; гейт разбора "
            f"молчит верно — `INDEX.md` не Python; интерлок номеров спрашивает "
            f"об УНИКАЛЬНОСТИ номера, а не о длине.\n"
            f"ЗАМЕР, из-за которого гейт появился: из 38 строк, добавленных в "
            f"реестр после ADR-840, ЧЕТЫРЕ были толстыми в момент добавления "
            f"(ADR-853 · 854 · 886 · 887) — каждая уехала молча и красила "
            f"`test_adr_index_titles` на `main` до прихода следующего цикла.\n"
            f"Что делать: `python3 scripts/adr_number.py titles --write` — "
            f"прибор возьмёт заголовок из `H1` файла решения, перепишет РОВНО "
            f"ячейку заголовка и повторит пуш. Правь прибором, а не руками: "
            f"наивный разбор `|` занижает длину (у ADR-831 — 163 против 2 089).\n"
            f"Осознанно продолжить: --allow-fat-adr-title (или "
            f"SPA_PUSH_ALLOW_FAT_ADR_TITLE=1) — тогда отказ станет НАЗВАННЫМ "
            f"предупреждением, а красный тест уедет на `main` вместе с байтами.")
    return list(_ADR_TITLE_VERDICTS)


def delivery_adr_title_summary() -> str:
    """Одна строка итога по четвёртой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов `batch_push` минуя CLI), либо «звали, и реестра в
    наборе не было». Склеить их — тот же дефект, что склеить «не измерено» со
    «сверено».
    """
    if not _ADR_TITLE_VERDICTS:
        if _ADR_TITLE_GATE["called"]:
            return ("колонка «Заголовок» реестра: реестра в наборе нет — "
                    "судить нечего")
        return "колонка «Заголовок» реестра: гейт не зван НИ РАЗУ"
    states: dict = {}
    for v in _ADR_TITLE_VERDICTS:
        states[v["state"]] = states.get(v["state"], 0) + 1
    if states.get("fat"):
        fat_rows = sum(len(v["fat"]) for v in _ADR_TITLE_VERDICTS
                       if v["state"] == "fat")
        return (f"колонка «Заголовок» реестра: ТОЛСТЫХ строк {fat_rows} — "
                f"предел нарушен")
    if states.get("unmeasured"):
        return (f"колонка «Заголовок» реестра: НЕ ИЗМЕРЕНО у "
                f"{states['unmeasured']} файл(ов)")
    measured = [v for v in _ADR_TITLE_VERDICTS if v["state"] == "within_limit"]
    rows = sum(v["rows"] for v in measured)
    return (f"колонка «Заголовок» реестра: в пределе "
            f"{measured[0]['limit'] if measured else '?'} символов все "
            f"{rows} строк(и)")


# ══════════════════════════════════════════════════════════════════════════════
# СВЕРКА ДОСТАВЛЕННОГО
#
# ЗАЧЕМ (карточка `agent-pusher-does-not-verify-what-it-delivered`, найдено
# циклом #99). Пушер печатал `OK … pushed=N, skipped=0`, ни разу не сверив, что
# на remote легли именно наши байты: побайтовую проверку делала ДИСЦИПЛИНА
# вызывающего (`git show origin/main:<файл> | cmp - <файл>` вручную после пуша).
# Дубль хвоста `docs/journal/2026-W32.md` в цикле #95 поймала именно она —
# убери сверку из протокола, и порча уехала бы в общую память проекта под
# зелёным `OK`. Это ровно класс #29/#31/#35–#38/#40: утверждение об измерении,
# которого не было. Живые вызывающие (`com.spa.autopush` → `auto_push.sh`,
# дневной цикл, кастодиан сайта) в момент запуска никто не смотрит.
#
# ЧЕМ СВЕРЯЕМ И ПОЧЕМУ ИМЕННО ТАК. Второго GET после записи здесь НЕТ —
# намеренно. Contents API согласован в конечном счёте (тот же эффект уже
# измерен на refs, см. `_read_ref_with_404_retry`: только что созданная ветка
# отвечала 404), поэтому чтение сразу после PUT могло бы вернуть ПРЕЖНЕЕ
# содержимое ⇒ ложный красный на ровном месте, то есть тихо вставшая доставка —
# ровно та цена, от которой карточка и предостерегает. Вместо этого сверяем
# sha, которую вернул САМ ответ на нашу запись:
#   * PUT   `/contents/{path}`      → `content.sha`   (push_file)
#   * POST  `/git/blobs`            → `sha`           (create_blob_from_bytes)
#   * PATCH `/git/refs/heads/{br}`  → `object.sha`    (update_ref)
# Это ответ на нашу операцию, а не отдельное чтение: ни задержки согласованности,
# ни ретраев, ни лишних запросов — стоимость сверки РОВНО НОЛЬ дополнительных
# обращений к API на любом батче.
#
# ТРИ ИСХОДА, и «не измерено» НЕ выдаётся за совпадение (инвариант #2):
#   match      — sha ответа == git-blob-SHA отправленного;
#   mismatch   — обе sha прочитаны и РАЗНЫЕ → честный FAIL. Не «warning»:
#                предупреждение, которое никто не читает, — это fail-OPEN;
#   unmeasured — sha в ответе нет либо она не 40-hex → печатается явной строкой
#                (как ноты `guard_overwrite`) и доставку НЕ блокирует.
# ══════════════════════════════════════════════════════════════════════════════


class DeliveryUnverified(RuntimeError):
    """Доставленное не совпало с отправленным — доставка объявляется неуспешной.

    Отдельный тип (а не общий ``RuntimeError``), чтобы вызывающий мог отличить
    «не смогли доставить» от «доставили НЕ ТО»: второе означает, что на remote
    уже лежит чужое/испорченное содержимое по нашему пути, и следующий шаг —
    смотреть remote, а не повторять пуш.
    """


def _is_sha40(value) -> bool:
    """Строка ли это полной git-sha (40 hex). Всё остальное — «не измерено»."""
    if not isinstance(value, str) or len(value) != 40:
        return False
    return all(c in "0123456789abcdef" for c in value.lower())


def verify_sha_delivery(expected_sha: str, returned_sha, what: str) -> dict:
    """Сверить sha из ответа API с ожидаемой. Вернуть вердикт (не бросает).

    Возвращает ``{"state": "match"|"mismatch"|"unmeasured", "what", "expected",
    "returned", "note"}``. Решение (FAIL / печать строки) принимает вызывающий:
    у Contents API и Git Data API разная цена ошибки, а формулировка вердикта
    обязана быть одна — близнец такой же арифметики уже оставлял CI красным
    (цикл #37) и рассылал файлы в корень репо (цикл #40).
    """
    if not _is_sha40(returned_sha):
        return {"state": "unmeasured", "what": what,
                "expected": expected_sha, "returned": returned_sha,
                "note": (f"НЕ ИЗМЕРЕНО: {what} — в ответе API нет пригодной sha "
                         f"({returned_sha!r}), сверить доставленное не с чем; "
                         f"доставку не блокирую")}
    if returned_sha.lower() != expected_sha.lower():
        return {"state": "mismatch", "what": what,
                "expected": expected_sha, "returned": returned_sha,
                "note": (f"ДОСТАВЛЕНО НЕ ТО: {what} — отправляли {expected_sha[:8]}, "
                         f"а remote подтвердил {returned_sha[:8]}")}
    return {"state": "match", "what": what,
            "expected": expected_sha, "returned": returned_sha, "note": ""}


def verify_blob_delivery(sent: bytes, returned_sha, what: str) -> dict:
    """То же для содержимого: ожидаемое — git-blob-SHA ОТПРАВЛЕННЫХ байтов.

    Важно, что сверяются именно отправленные байты, а не файл с диска: страж
    перезаписи (`guard_overwrite`) может отправить «свежий remote + наш хвост»,
    и сверка с файлом краснела бы каждый раз, когда пере-база сработала по делу.
    """
    return verify_sha_delivery(git_blob_sha(sent), returned_sha, what)


def get_file_sha(pat: str, repo: str, repo_path: str, branch: str = "main") -> Optional[str]:
    """Возвращает SHA файла на GitHub (на указанной ветке)."""
    import urllib.request
    url = f"{API_BASE}/repos/{repo}/contents/{repo_path}?ref={branch}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read())
            return data.get("sha")
    except Exception:
        return None


# ══════════════════════════════════════════════════════════════════════════════
# ЧТЕНИЕ БОЛЬШИХ ФАЙЛОВ: Contents API молчит про тело >1 МБ — Blob API не молчит
#
# ЗАЧЕМ (владелец, цикл это не менял — фиксирую решение). Contents API
# (`GET /repos/{repo}/contents/{path}`) отдаёт `content` ТОЛЬКО для файлов
# ≤1 МБ; для больших он честно называет `sha` и размер, но поле `content`
# отсутствует. `get_file_content` раньше читал ИМЕННО этот эндпоинт и на
# отсутствии `content` возвращал `None` — а стражи общей тетради
# (`guard_entry_loss`) трактуют `None` при известной `sha` как «содержимое
# remote НЕ ПРОЧИТАНО», и отказывают НАВСЕГДА: `docs/decisions/INDEX.md` уже
# 1.6 МБ, и любой пуш в него не проходил иначе как `--allow-overwrite`
# (который владелец запретил как обход, а не как решение).
#
# ЧТО ДЕЛАЕМ. Тот же ответ Contents API, где нет `content`, УЖЕ называет `sha`
# пути на запрошенном `ref` — это git-blob-SHA, и blob — контент-адресуемый
# объект: по данной sha ВСЕГДА лежат одни и те же байты (иначе это другая sha).
# Поэтому читать содержимое ПО SHA (`GET /repos/{repo}/git/blobs/{sha}`, тот же
# base64, лимит 100 МБ) не подвержено гонке «ветка сдвинулась между чтениями» —
# блоб не движется, в отличие от пути на ветке. Любой вызывающий, у которого
# ОЖИДАЕМАЯ sha уже на руках (её он сам прочитал раньше и с ней же сравнивает
# результат — все три внутренних вызывающих `get_file_content` таковы), обязан
# передать её через `expected_sha`: тогда функция НЕ перечитывает Contents API
# заново под `ref=branch` (та самая гонка, от которой и защищается вся эта
# цепочка стражей), а идёт прямиком в Blob API за БАЙТАМИ ТОЙ ЖЕ sha, что уже
# зафиксирована. Расхождение между sha, которую назвал более ранний Contents-
# API читатель, и sha, которую сейчас отдаёт тот же путь, — отдельный класс
# (remote сдвинулся) и этой функции не касается: здесь либо байты нужной sha
# получены и проверены, либо — честный `None`.
# ══════════════════════════════════════════════════════════════════════════════


class RemoteBlobUnavailable(RuntimeError):
    """Прочитать blob по известной SHA надёжно не вышло — ``None`` НЕ значит «безопасно».

    Сеть/404/не-base64/обрыв декодирования — всё сюда; отдельный тип, чтобы
    вызывающий (при желании) отличал «не прочитано» от «прочитано другое»
    (:class:`RemoteBlobShaMismatch`), а не угадывал по строке сообщения.
    """


class RemoteBlobShaMismatch(RemoteBlobUnavailable):
    """Байты, пришедшие по SHA, хешируются в ДРУГУЮ sha — доверять им нельзя.

    Если это вообще происходит (прокси, обрезанный ответ, подмена кодирования),
    то «просто доставить, что пришло» было бы ровно тем самым fail-OPEN, против
    которого написан весь блок «СВЕРКА ДОСТАВЛЕННОГО» выше.
    """


def get_blob_bytes(pat: str, repo: str, blob_sha: str) -> bytes:
    """Прочитать содержимое blob'а НАПРЯМУЮ по его SHA (Git Blob API, до 100 МБ).

    Контент-адресуемо: нет вопроса «актуально ли», потому что sha ЕСТЬ
    содержимое (другое содержимое — другая sha). Проверка `git_blob_sha(bytes)
    == blob_sha` — не формальность: она ловит ровно те случаи, где сервер
    вернул не то, о чём спросили (усечённый ответ, не-base64, 404 на самом деле
    пришедший как пустое тело и т.п.), и превращает их в громкий отказ, а не в
    молчаливое «похоже, сработало».

    Бросает :class:`RemoteBlobUnavailable` (или её подкласс
    :class:`RemoteBlobShaMismatch`) на ЛЮБОМ сбое — ``None``/«безопасно» эта
    функция никогда не возвращает: решение «что считать безопасным» остаётся
    за вызывающим (как и везде в этом файле).
    """
    if not _is_sha40(blob_sha):
        raise RemoteBlobUnavailable(
            f"blob sha не похожа на git-sha (40 hex): {blob_sha!r}")
    try:
        data = _api(pat, "GET", f"/repos/{repo}/git/blobs/{blob_sha}")
    except Exception as e:  # noqa: BLE001 — сетевой/HTTP сбой, см. докстрока
        raise RemoteBlobUnavailable(
            f"blob {blob_sha[:8]} не прочитан: {type(e).__name__}: {e}") from e
    if data.get("encoding") != "base64" or not isinstance(data.get("content"), str):
        raise RemoteBlobUnavailable(
            f"blob {blob_sha[:8]}: ответ без пригодного base64 content "
            f"(encoding={data.get('encoding')!r})")
    try:
        content = base64.b64decode(data["content"])
    except Exception as e:  # noqa: BLE001 — не-base64/обрезанная строка
        raise RemoteBlobUnavailable(
            f"blob {blob_sha[:8]}: content не декодировался как base64: "
            f"{type(e).__name__}: {e}") from e
    actual = git_blob_sha(content)
    if actual.lower() != blob_sha.lower():
        raise RemoteBlobShaMismatch(
            f"blob {blob_sha[:8]}: прочитанные байты хешируются в {actual[:8]} "
            f"— НЕ в запрошенную sha. Remote прислал не то; доверять нельзя.")
    return content


def get_file_content(pat: str, repo: str, repo_path: str, branch: str = "main",
                     expected_sha: Optional[str] = None) -> Optional[bytes]:
    """Содержимое файла на GitHub. None — если прочитать не удалось.

    Нужно для пере-базы дописывания (см. :func:`rebase_append`), для стражей
    общей тетради (:func:`guard_entry_loss` и соседи) и для строгого режима
    `--expected-base` (:func:`guard_overwrite`, параметр `strict_base`): во
    всех трёх свежий remote нужен БАЙТАМИ, а не только его sha. (P2-2
    независимого ревью: формулировка исправлена — раньше заявлялась лишь
    первая из этих трёх причин, неверно уже на момент появления второй.)

    ``expected_sha`` — пин вызывающего, у которого sha уже на руках (прочитана
    РАНЬШЕ и с ней же сравнивается результат). Передан → путь на ``branch`` НЕ
    перечитывается заново: идём прямиком в :func:`get_blob_bytes` за байтами
    именно этой sha (контент-адресуемо, гонки «ветка сдвинулась между
    чтениями» здесь нет по построению). Не передан (обратная совместимость для
    вызывающих, которым нечем пинить) — старое поведение: один GET Contents
    API по ``ref=branch``; если он не отдал `content` (типично файлы >1 МБ —
    это было дырой, из-за которой `docs/decisions/INDEX.md`, 1.6 МБ, не
    проходил стража общей тетради НИКАК иначе как `--allow-overwrite`), тот же
    ответ уже назвал СВОЮ sha — читаем по ней же через :func:`get_blob_bytes`.

    Любой сбой (сеть, не-40-hex sha, несовпадение хеша) → ``None``, как и
    раньше: вызывающие уже fail-CLOSE'ятся на ``None`` там, где это важно
    (`guard_entry_loss` отказывает, если remote sha ЕСТЬ, а байт — нет).
    """
    if expected_sha is not None:
        try:
            return get_blob_bytes(pat, repo, expected_sha)
        except RemoteBlobUnavailable:
            return None

    url = f"{API_BASE}/repos/{repo}/contents/{repo_path}?ref={branch}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read())
    except Exception:
        return None
    if data.get("encoding") == "base64" and isinstance(data.get("content"), str):
        try:
            return base64.b64decode(data["content"])
        except Exception:
            return None
    # `content` отсутствует — типично файл >1 МБ. Тот же ответ уже назвал sha
    # пути на этом ref; читаем её же через Blob API, не угадывая и не пропуская.
    blob_sha = data.get("sha")
    if not _is_sha40(blob_sha):
        return None
    try:
        return get_blob_bytes(pat, repo, blob_sha)
    except RemoteBlobUnavailable:
        return None


# ══════════════════════════════════════════════════════════════════════════════
# СТРАЖ ПЕРЕЗАПИСИ: доставка целыми файлами ≠ право стереть чужую правку
#
# ЗАЧЕМ (карточка `agent-shared-doc-whole-file-push-overwrites`, найдено #50):
# пушер отправляет СОДЕРЖИМОЕ файла и коммитит поверх текущего `main` — слияния
# нет. Для файлов, которые ДОПИСЫВАЮТ (недельный журнал, `docs/STATE.md`,
# `_BOARD.md`), это «последний писатель побеждает»: сессия с более старой базой
# молча сносит запись той, что успела запушить раньше. Протокол ОБЯЗЫВАЕТ
# каждый цикл дописывать ровно эти файлы (§«Шаг 3 — обновить память»), то есть
# пересечение неизбежно в КАЖДОМ цикле, а поймать потерю нечем: шаг 0b на общие
# документы работать не может (иначе занята любая карточка), шаг 0a увидит
# расхождение только СЛЕДУЮЩИМ циклом и без атрибуции, а пушер честно скажет
# `OK` — он доставил ровно то, что ему дали.
#
# ЧТО ДЕЛАЕМ. Перед PUT сравниваем ТРИ версии: база рабочей копии (`HEAD:<путь>`)
# · наша локальная · та, что сейчас на remote.
#   * remote == база                 → терять нечего, пуш как раньше;
#   * обе стороны — чистое ДОПИСЫВАНИЕ → наша добавка накладывается на свежий
#     remote (пере-база), обе записи выживают;
#   * иначе                          → ОТКАЗ (fail-CLOSED, инвариант #2).
# Содержимое «по смыслу» не сливается никогда — только дописывание либо отказ.
#
# ГРАНИЦА ПРИМЕНИМОСТИ измеряется, а не предполагается: база достоверна лишь
# если HEAD рабочей копии — предок ветки доставки (`refs/remotes/origin/<ветка>`).
# Так страж включается ровно в изолированных worktree протокола (§3.4) и НЕ
# трогает исторические пути доставки: autopush и дневной цикл пушат из хост-репо,
# который висит на своей ветке (на 30.07 — `env-setup-v3`, 23 441 коммит от
# `origin/main`) ⇒ база не устанавливается ⇒ поведение прежнее.
# ══════════════════════════════════════════════════════════════════════════════

DIVERGENCE_SAFE = "safe"
DIVERGENCE_DIVERGED = "diverged"
DIVERGENCE_UNMEASURED = "unmeasured"


class DivergenceRefused(RuntimeError):
    """Пуш стёр бы правку, которой нет в нашей базе. Отказ вместо перезаписи."""


def _git_rc(args: list, cwd) -> Optional[int]:
    """Код возврата `git -C <cwd> <args>`; None — git вообще не запустился."""
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args],
                           capture_output=True, timeout=10)
    except Exception:
        return None
    return r.returncode


def _git_bytes(args: list, cwd) -> Optional[bytes]:
    """stdout как БАЙТЫ (`cat-file blob` бинарно-безопасен); None на любом сбое."""
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args],
                           capture_output=True, timeout=10)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    return r.stdout


# ══════════════════════════════════════════════════════════════════════════════
# СПОСОБЕН ЛИ КЛОН ОТВЕТИТЬ — у стража перезаписи этого вопроса не было (ADR-1232)
# ══════════════════════════════════════════════════════════════════════════════
# ЗАЧЕМ. :func:`base_version` ниже спрашивает
# `merge-base --is-ancestor HEAD refs/remotes/origin/<ветка>` и ОТРИЦАТЕЛЬНЫЙ
# ответ принимает за ответ. На усечённом графе это не ответ: «не предок» там
# НЕОТЛИЧИМО от «предок, которого здесь нет», и git об этом молчит — код
# возврата тот же (`.claude/rules/deployment.md`, § поправка #1031 к
# «GIT-ОКРУЖЕНИЮ», ADR-918).
#
# ЦЕНА ИЗМЕРЕНА (цикл #1397, живой прод-клон против полного зеркала). Прод-клон
# `~/Documents/SPA_Claude` УСЕЧЁН, и от его `refs/remotes/origin/main` достижим
# РОВНО ОДИН коммит. Дерево на ПРЕДЫДУЩЕЙ вершине (`d43ef265`, настоящий предок
# `800a82c30`): усечённый клон — rc=1 («не предок»), полное зеркало — rc=0
# («предок»). Ответ был НЕВЕРЕН, а причина при нём ВЫДУМАНА: «копия не основана
# на ветке доставки» — про worktree, сделанный ровно от этой ветки.
#
# И ошибка идёт в ДВЕ стороны сразу:
#   * у КОДА `DIVERGENCE_UNMEASURED` — это нота, пуш идёт, и страж перезаписи
#     МОЛЧА слепнет (fail-OPEN тише красного отказа, поэтому опаснее);
#   * у ОБЩЕЙ ПАМЯТИ (:data:`SHARED_MEMORY_DOCS`) это отказ — верный, но с
#     ложной причиной, и совет при нём НЕИСПОЛНИМ: «пушить из копии, основанной
#     на ветке доставки» уже выполнен. Единственным рычагом остаётся
#     `--allow-overwrite`, то есть СНЯТИЕ стража. Ложная причина приглашает
#     ровно то действие, против которого страж и написан.
#
# ЧТО ДЕЛАЕМ. Способность клона спрашивается ЕДИНСТВЕННОЙ дверью ADR-918
# (`spa_core.monitoring.acceptance_tree_lineage.history_completeness`, своей
# копии нет) и ТОЛЬКО на ОТРИЦАТЕЛЬНОМ ответе: положительный ответ верен и на
# усечённом графе — наличие пути ДОКАЗЫВАЕТ предка, усечение выдумать его не
# может. Спроси способность на обоих ответах — и каждый пуш общей памяти из
# любого усечённого worktree стал бы отказом, то есть «починка» запретила бы
# доставку (краснота на ВЕРНОМ состоянии, урок ADR-1073).
#
# ВЕРДИКТ НЕ МЕНЯЕТСЯ НИ У ОДНОГО ИСХОДА: все роды ниже остаются
# `unmeasured`, поэтому поведение стража (отказ общей памяти, нота коду)
# прежнее до байта. Меняются РОД и ПРИЧИНА — различимые значения вместо одной
# слитой строки (инв. #17).
# ══════════════════════════════════════════════════════════════════════════════

#: Почему базу установить НЕЧЕМ. Роды РАЗЛИЧИМЫ (инв. #17): слитая строка
#: делала «клон не способен ответить» неотличимым от «копия не с той ветки», а
#: лечатся эти два ПРОТИВОПОЛОЖНО.
BASE_UNMEASURED_NO_TREE = "no_tree"
BASE_UNMEASURED_NO_GIT = "no_git"
BASE_UNMEASURED_REF_UNRESOLVED = "ref_unresolved"
BASE_UNMEASURED_OFF_BRANCH = "off_branch"
BASE_UNMEASURED_SHALLOW = "shallow_clone"
BASE_UNMEASURED_CAPABILITY = "capability_unmeasured"

#: Роды, в которых отрицательный ответ графа ОТВЕТОМ не является.
BASE_UNMEASURED_GRAPH_KINDS = (BASE_UNMEASURED_SHALLOW, BASE_UNMEASURED_CAPABILITY)


def ancestry_answerable(parent) -> dict:
    """Способен ли клон дать ОТРИЦАТЕЛЬНЫЙ ответ об истории (ADR-918 / ADR-1232).

    Дверь ОДНА и ввезена из дерева ЗАПУЩЕННОГО CLI (ADR-796): своя копия
    разошлась бы с прибором класса и пускала бы через себя ровно те клоны,
    из-за которых понадобилась.

    Три исхода различимы: клон ПОЛНЫЙ · клон УСЕЧЁН · способность НЕ ИЗМЕРЕНА
    (прибор не ввезён, упал либо ответил непонятным). Третий во «полный» не
    схлопывается: подстановка «полный» вернула бы ложную причину, подстановка
    «усечён» объявила бы находку, которой никто не видел.
    """
    try:
        from spa_core.monitoring.acceptance_tree_lineage import history_completeness
    except BaseException as exc:  # noqa: BLE001 — нечем измерить ≠ «клон полный»
        return {"state": "unmeasured",
                "reason": (f"прибор способности клона не ввозится: "
                           f"{type(exc).__name__}: {exc}")}
    try:
        verdict = history_completeness(Path(parent))
    except BaseException as exc:  # noqa: BLE001 — упавший прибор это «не измерено»
        return {"state": "unmeasured",
                "reason": (f"прибор способности клона упал: "
                           f"{type(exc).__name__}: {exc}")}
    if (not isinstance(verdict, dict)
            or verdict.get("state") not in ("complete", "shallow", "unmeasured")):
        return {"state": "unmeasured",
                "reason": (f"прибор способности клона вернул непонятное: "
                           f"{verdict!r} — вердикта брать неоткуда")}
    return verdict


def _base_shape(doc: dict, detail: bool):
    """Одна форма ответа в две: dict для рода, 3-кортеж для давних читателей."""
    return doc if detail else (doc["state"], doc["blob"], doc["reason"])


def base_version_detail(abs_path, repo_path: str, branch: str = "main") -> dict:
    """То же, что :func:`base_version`, но с РОДОМ причины, когда базы нет.

    ``{"state": ..., "blob": ..., "reason": ..., "kind": ...}``; ``kind`` — один
    из ``BASE_UNMEASURED_*`` при ``state == "unmeasured"`` и ``None`` иначе.
    Реализация ОДНА и живёт в :func:`base_version`; здесь только переходник.

    **ПОЧЕМУ реализация осталась в `base_version`, а не переехала сюда.**
    Личность чтения ссылки, которую мерит храповик ADR-1112, — это
    ``<файл>::<функция>::<команда>:<ссылка>``, и ИМЯ ФУНКЦИИ входит в неё.
    Перенеси зов `merge-base` в новую функцию — и для гейта свежести ссылки это
    НОВЫЙ непроверенный зов: замер #1397 на живом пушере дал `ОТКАЗ … доставка
    ДОБАВЛЯЕТ 1 зов` (код 20), хотя дифференциал по базе показал ПЕРЕЕЗД — одна
    личность ушла, та же пришла, чистый ноль. Обойти это
    `--allow-ungated-ref-read` значило бы записать переезд как новый долг;
    дешевле и честнее оставить зов там, где он был.
    """
    return base_version(abs_path, repo_path, branch, _detail=True)


def base_version(abs_path, repo_path: str, branch: str = "main",
                 *, _detail: bool = False):
    """Версия пути в БАЗЕ рабочей копии → ``(state, blob_bytes, reason)``.

    ``state``:
      * ``"measured"``       — база прочитана, ``blob_bytes`` заполнен;
      * ``"absent_in_base"`` — база достоверна, но этого пути в ней НЕТ (новый файл);
      * ``"unmeasured"``     — базу установить нечем (нет git / не рабочая копия /
        ссылка не разрешается / HEAD не является её предком / **граф клона не
        способен это сказать**). Это НЕ «всё в порядке».

    РОД причины отдаёт :func:`base_version_detail` (``kind``). Арность этой
    двери и её читатели не менялись; ``_detail`` — внутренний вход переходника.
    """
    parent = Path(abs_path).parent
    if not parent.exists():
        return _base_shape({"state": "unmeasured", "blob": None,
                            "kind": BASE_UNMEASURED_NO_TREE,
                            "reason": f"каталога {parent} нет"}, _detail)
    if _git_out(["rev-parse", "--verify", "HEAD"], parent) is None:
        return _base_shape({"state": "unmeasured", "blob": None,
                            "kind": BASE_UNMEASURED_NO_GIT,
                            "reason": "git недоступен или это не рабочая копия git"},
                           _detail)
    ref = f"refs/remotes/origin/{branch}"
    rc = _git_rc(["merge-base", "--is-ancestor", "HEAD", ref], parent)
    if rc is None:
        return _base_shape({"state": "unmeasured", "blob": None,
                            "kind": BASE_UNMEASURED_NO_GIT,
                            "reason": "git не запустился"}, _detail)
    # КОД этого ОДНОГО зова различает три исхода, и второго чтения ссылки здесь
    # НЕТ намеренно: `rev-parse --verify <ref>` был бы НОВЫМ чтением
    # `origin/<ветка>` по имени и нарастил бы долг ADR-1112 (замер #1397: 77 → 78,
    # собственный гейт пушера отказал бы кодом 20). Коды измерены на настоящем
    # git: 0 — предок · 1 — ссылка ЕСТЬ и HEAD ей не предок · 128 — git не
    # разрешил ссылку или объект.
    if rc not in (0, 1):
        return _base_shape({"state": "unmeasured", "blob": None,
                            "kind": BASE_UNMEASURED_REF_UNRESOLVED,
                            "reason": (f"git не разрешил {ref} либо HEAD (код {rc}) — "
                                       f"сравнивать не с чем; «ссылка не разрешается» "
                                       f"и «HEAD не предок» это РАЗНЫЕ ответы, и "
                                       f"склеивать их значило бы назвать причину, "
                                       f"которой не мерили")}, _detail)
    if rc != 0:
        # ОТРИЦАТЕЛЬНЫЙ ответ — и только здесь он требует способного графа.
        cap = ancestry_answerable(parent)
        cap_state = cap.get("state")
        if cap_state == "shallow":
            return _base_shape({"state": "unmeasured", "blob": None,
                                "kind": BASE_UNMEASURED_SHALLOW,
                                "reason": (
                                    f"базу НЕ ИЗМЕРИТЬ: {cap.get('reason')}. Ответ "
                                    f"«HEAD не предок {ref}» на усечённом графе "
                                    f"ОТВЕТОМ не является, поэтому это НЕ «копия не "
                                    f"с той ветки». Починка — углубить граф (`git "
                                    f"fetch --unshallow origin {branch}` либо "
                                    f"`--deepen <N>`), а НЕ `--allow-overwrite`: он "
                                    f"базу не измеряет, он СНИМАЕТ стража")}, _detail)
        if cap_state == "complete":
            return _base_shape({"state": "unmeasured", "blob": None,
                                "kind": BASE_UNMEASURED_OFF_BRANCH,
                                "reason": (
                                    f"HEAD рабочей копии не является предком {ref} — "
                                    f"копия не основана на ветке доставки, сравнивать "
                                    f"не с чем (клон ПОЛНЫЙ, отрицательный ответ "
                                    f"ИЗМЕРЕН)")}, _detail)
        return _base_shape({"state": "unmeasured", "blob": None,
                            "kind": BASE_UNMEASURED_CAPABILITY,
                            "reason": (
                                f"HEAD не назван предком {ref}, а способность клона "
                                f"ответить НЕ ИЗМЕРЕНА: {cap.get('reason')} — «не "
                                f"предок» и «граф не способен сказать» этим клоном "
                                f"не различаются")}, _detail)
    blob = _git_bytes(["cat-file", "blob", f"HEAD:{repo_path}"], parent)
    if blob is None:
        return _base_shape({"state": "absent_in_base", "blob": None, "kind": None,
                            "reason": f"пути {repo_path} нет в базовом коммите"},
                           _detail)
    return _base_shape({"state": "measured", "blob": blob, "kind": None,
                        "reason": ""}, _detail)


def divergence_verdict(abs_path, repo_path: str, remote_sha: Optional[str],
                       branch: str = "main") -> dict:
    """Что случится с ЧУЖИМИ правками, если запушить наш файл как есть."""
    detail = base_version_detail(abs_path, repo_path, branch)
    state, base, reason = detail["state"], detail["blob"], detail["reason"]
    if state == "unmeasured":
        # `base_kind` — различимое ЗНАЧЕНИЕ рода (инв. #17), а не разбор строки
        # причины: «клон не способен ответить» и «копия не с той ветки» лечатся
        # ПРОТИВОПОЛОЖНО, и читатель обязан их различать не глазами.
        return {"state": DIVERGENCE_UNMEASURED, "reason": reason, "base": None,
                "base_kind": detail["kind"]}
    if state == "absent_in_base":
        if remote_sha is None:
            return {"state": DIVERGENCE_SAFE, "base": None,
                    "reason": "файла нет ни в базе, ни на remote — он новый"}
        return {"state": DIVERGENCE_DIVERGED, "base": None,
                "reason": (f"пути нет в базе рабочей копии, но на remote он ЕСТЬ "
                           f"(sha {remote_sha[:8]}) — его завёл кто-то другой")}
    if remote_sha is None:
        # sha=None у get_file_sha значит и «нового файла нет», и «сеть отвалилась»,
        # и «файл удалили» — различить нельзя, поэтому «не измерено», а не «ок».
        return {"state": DIVERGENCE_UNMEASURED, "base": base,
                "reason": "sha файла на remote не прочитан — сравнивать не с чем"}
    base_sha = git_blob_sha(base)
    if base_sha == remote_sha:
        return {"state": DIVERGENCE_SAFE, "base": base,
                "reason": "remote совпадает с базой рабочей копии — терять нечего"}
    return {"state": DIVERGENCE_DIVERGED, "base": base,
            "reason": (f"содержимое {repo_path} на remote изменилось после нашей базы "
                       f"(база {base_sha[:8]} → remote {remote_sha[:8]}): наша копия "
                       f"стёрла бы чужую правку")}


def rebase_append(base: Optional[bytes], local: Optional[bytes],
                  remote: Optional[bytes]) -> Optional[bytes]:
    """Наложить НАШУ добавку на свежий remote. ``None`` — если это не дописывание.

    Дописывание распознаётся побайтово: и наша версия, и версия remote начинаются
    с общей базы. Тогда результат = remote + наш хвост, и обе записи выживают.
    Любая правка в СЕРЕДИНЕ (так меняется `docs/STATE.md`) ломает префикс — и
    функция честно отдаёт ``None``, чтобы вызывающий отказал. Слияния «по смыслу»
    здесь нет и быть не должно (карточка прямо это исключает).

    **Хвост считается от самого длинного ИЗВЕСТНОГО префикса, а не от базы**
    (карточка `agent-task-povtornoe-dopisyvanie-faila-v-odnom-tsik`, цикл #95).
    ``base`` — это git HEAD рабочего дерева, и за цикл он не двигается. Поэтому
    цикл, дописавший файл ВТОРОЙ раз (протокол требует и то и другое: §3.4
    изолированный worktree + «Шаг 3 — обновить память»), получал::

        base = B · remote = B+S1 (наш же первый пуш) · local = B+S1+S2
        tail = local[len(B):] = S1+S2   ⇒   remote+tail = B+S1+S1+S2

    Оба ``startswith(base)`` выполнены ⇒ отказа не было: расхождение считалось
    БЕЗОПАСНЫМ «чистым дописыванием», и пушер печатал ``OK … skipped=0`` о
    результате, которого не проверял. Измерено на `docs/journal/2026-W32.md`
    в цикле #95 (секция уехала на origin дважды).
    """
    if base is None or local is None or remote is None:
        return None
    if not local.startswith(base) or not remote.startswith(base):
        return None

    # Наша версия уже СОДЕРЖИТ всё, что лежит на remote (типовой случай: remote —
    # это наш же первый пуш этого цикла). Доливать нечего и не нужно ничего
    # склеивать: результат — ровно local. Проверка идёт ДО расчёта хвоста, иначе
    # вырожденный случай local == remote дал бы «пустой хвост» ⇒ ложный отказ.
    if local.startswith(remote):
        return local

    tail = local[len(_common_prefix_at_line_boundary(base, local, remote)):]
    if not tail:
        return None
    return remote + tail


def _common_prefix_at_line_boundary(base: bytes, local: bytes, remote: bytes) -> bytes:
    """Общий префикс ``local`` и ``remote``, обрезанный по границе СТРОКИ.

    Никогда не короче ``base`` (оба аргумента с него начинаются) — поэтому в
    худшем случае поведение ровно прежнее: хвост от базы. Длиннее базы он
    становится там, где между нашими двумя пушами дописала ЧУЖАЯ сессия: тогда
    ``remote = B+S1+X``, ``local = B+S1+S2``, общий префикс = ``B+S1``, и на
    remote накладывается только S2 — S1 не дублируется, а X не теряется.

    Обрезка по ``\\n`` обязательна и не косметическая: две РАЗНЫЕ записи легко
    совпадают первыми байтами (``### Цикл #98`` / ``### Цикл #99``), и «умный»
    побайтовый префикс склеил бы их в мусор посреди строки. Границей может быть
    только конец строки; не нашли её — откатываемся к базе (fail-CLOSED).
    """
    limit = min(len(local), len(remote))
    i = len(base)
    while i < limit and local[i] == remote[i]:
        i += 1
    cut = local.rfind(b"\n", len(base), i)
    if cut == -1:
        return base
    return local[:cut + 1]


# ══════════════════════════════════════════════════════════════════════════════
# ЗАПИСЬ, КОТОРАЯ ЕСТЬ НА REMOTE, НЕ ИСЧЕЗАЕТ МОЛЧА
#
# ЗАЧЕМ (карточка `inbox-zhurnal-tsiklov-molcha-teryaet-zapisi-pr`, замер #139):
# страж перезаписи выше отвечает на вопрос «не сотру ли я чужую правку», и
# отвечает честно — но ТОЛЬКО там, где у него есть база (`base_version`). Где
# базы нет, вердикт `DIVERGENCE_UNMEASURED` печатает ноту и пуш ПРОПУСКАЕТ:
# направление выбрано намеренно, чтобы не остановить autopush и дневной цикл,
# которые пушат из хост-репо. Цена этого решения измерена по истории самих
# файлов (проход по `git log`, набор записей на каждом коммите, разность):
#
#   docs/journal/2026-W31.md  3 события,  33 записи
#   docs/journal/2026-W32.md  4 события,  19 записей
#   docs/STATE.md             5 событий, 16 записей
#   ─────────────────────────────────────────────────
#   ИТОГО 12 событий на 277 переходов (4.3%), 68 стёртых записей
#
# Все 12 — ПОСЛЕ того, как страж перезаписи появился (41af9d987, 2026-07-31), и
# ни одно не сопровождалось отказом: пушер печатал `OK`, потому что доставил
# ровно то, что ему дали. Инвариант #16 требует, чтобы обоснование намеренной
# правки теста жило в журнале, — пропавшая запись делает его непроверяемым
# задним числом, а `CLAUDE.md` §4 («не записано — работа НЕ завершена») из
# гарантии превращается в пожелание.
#
# ЧТО ДЕЛАЕМ. Проверка НЕ ТРЕБУЕТ БАЗЫ и потому работает ровно там, где страж
# перезаписи слеп: сравниваем ЗАГОЛОВКИ ЗАПИСЕЙ на remote с теми, что в
# отправляемом содержимом. Запись с remote пропала ⇒ отказ (fail-CLOSED,
# инвариант #2). Осознанное сокращение — `--allow-overwrite`, как и раньше:
# решение остаётся возможным, но перестаёт быть умолчанием.
#
# ГРАНИЦЫ, измеренные а не предположенные:
#   * УРОВЕНЬ ЗАПИСИ, а не любой строки. Подзаголовки (`### Проверка`) — тело
#     записи; на них проверка даёт 9 лишних срабатываний из 155 переходов
#     только по журналам (замерено), а построчная сверка — 88 из 122 на
#     `STATE.md`. Обе отвергнуты замером, а не вкусом.
#   * НЕ ловит удаление ТЕЛА записи: `a3c015f05` снёс 1729 строк `STATE.md`,
#     не тронув ни одного заголовка, и остаётся невидимым. Это честная граница,
#     а не недосмотр: «запись не исчезает» ≠ «содержимое не теряется».
#   * Только объявленные ниже документы-«общие тетради». Всё прочее (код,
#     карточки, `_BOARD.md` — он пересобирается целиком) не трогаем.
#   * ПЕРЕИМЕНОВАНИЕ заголовка — не потеря (уточнение цикла #154 по замеру
#     #150). Если тело записи совпало с remote побайтово, запись на месте, как
#     бы ни изменился её заголовок: отказа нет, но случай НАЗЫВАЕТСЯ нотой.
#     Отказ остаётся за настоящей потерей содержимого —
#     см. `classify_missing_entries`.
#   * Список находок — по ВСЕМ отправляемым файлам, а не до первого сбойного:
#     решение «обходить или нет» принимают по этому списку, и список короче
#     правды опаснее отсутствия списка (см. `build_entries`).
# ══════════════════════════════════════════════════════════════════════════════

#: Документы, которые ДОПИСЫВАЮТ все сессии подряд (протокол §«Шаг 3»).
# Архивная часть реестра (ADR-1046) входит в КАЖДЫЙ из трёх наборов ниже по той же
# причине, по которой в них входит живая: с 17.11 в ней лежат 745 решений из 895, то
# есть БОЛЬШАЯ ЧАСТЬ памяти реестра. Оставить её вне наборов значило бы, что
# архивирование вынесло эту память из-под всех трёх стражей молча — и пропажа 745
# строк не краснела бы нигде.
APPEND_ONLY_DOCS = ("docs/STATE.md", "docs/decisions/INDEX.md",
                    "docs/decisions/INDEX-ARCHIVE.md")
APPEND_ONLY_PREFIXES = ("docs/journal/",)

#: Заголовок ЗАПИСИ: `## …` в журнале и блок-цитата `> **…` в `docs/STATE.md`.
ENTRY_HEADER_RE = re.compile(rb"^(?:##[ \t]+\S.*|>[ \t]*\*\*.+)$", re.M)

# ── реестр решений: запись — СТРОКА ТАБЛИЦЫ, а не заголовок ──────────────────
#
# `docs/decisions/INDEX.md` — общая тетрадь ровно в том же смысле, что `STATE.md`
# и журнал: каждый цикл дописывает в неё строку, и параллельных писателей у неё
# столько же. Но её запись выглядит иначе — `| ADR-NNN | … |`, — и потому
# `ENTRY_HEADER_RE` не видел её вовсе: пропажа строки реестра пропажей записи для
# стража не была.
#
# ЗАМЕР (цикл #459, по всей истории файла — 143 коммита): строки реестра
# исчезали в 7 коммитах, каждый раз при параллельных писателях, и каждый раз их
# возвращал СЛЕДУЮЩИЙ цикл через час-полтора — то есть реестр врал ровно столько
# времени. Поимённо: ADR-102/103/104 (дважды, 21.08), ADR-116, ADR-117, ADR-118
# (22.08), ADR-125 (23.08), ADR-145 (26.08).
#
# Восьмой случай — `ADR-074 (проект)` 08.08 — НЕ авария: черновая строка была
# заменена принятой намеренно («два файла одного ADR в разных статусах ломают
# реестр»). Поэтому тождество записи здесь — НОМЕР ADR, а не текст ячейки
# целиком: иначе страж краснел бы на штатное превращение черновика в решение.
#
#: Документы, чья запись опознаётся строкой таблицы реестра.
REGISTRY_DOCS = ("docs/decisions/INDEX.md", "docs/decisions/INDEX-ARCHIVE.md")

#: Строка реестра. Тождество записи — номер (`ADR-197`, `ADR-YL-011`,
#: `ADR-OWN-2026-07`, `ADR-TEST`), а не вся ячейка: правка описания записи не
#: трогает, удаление строки — трогает.
REGISTRY_ROW_RE = re.compile(
    rb"^\|[ \t]*\**[ \t]*(?P<id>ADR(?:-[A-Za-z0-9]+)+)[^|]*\|", re.M)


def entry_pattern(repo_path: str):
    """Чем в ЭТОМ файле опознаётся запись. Реестр — строкой, остальные — заголовком."""
    return REGISTRY_ROW_RE if repo_path in REGISTRY_DOCS else ENTRY_HEADER_RE


def _entry_key(match) -> bytes:
    """Тождество записи: именованная группа `id`, если она есть, иначе всё совпадение."""
    if "id" in match.re.groupindex:
        return match.group("id").strip()
    return match.group(0).strip()


class EntryLossRefused(DivergenceRefused):
    """Пуш стёр бы запись, которая есть на remote. Отказ вместо тихой потери."""


def is_append_only_doc(repo_path: str) -> bool:
    """Общая тетрадь, у которой запись — единица смысла (а не просто текст)."""
    if repo_path in APPEND_ONLY_DOCS:
        return True
    return (any(repo_path.startswith(p) for p in APPEND_ONLY_PREFIXES)
            and repo_path.endswith(".md"))


# ══════════════════════════════════════════════════════════════════════════════
# ПРАВИЛА (`.claude/rules/`): ИСЧЕЗНОВЕНИЕ РАЗДЕЛА = ОТКАЗ
#
# ЗАЧЕМ. Замер цикла #453 (02.09): `.claude/rules/deployment.md` потерял 104
# строки от ОДНОЙ доставки — `ba66e1bd3` (30.08) принёс свой пункт 8 поверх
# УСТАРЕВШЕЙ копии файла и унёс с собой всё, что добавили после неё: разделы
# «Четыре вопроса — четыре разных сторожа» (файл откатился к редакции «Три
# вопроса»), «Долгоживущий агент держит код с момента старта», запрет проверять
# долгожителя запуском и «ЛИЧНОСТЬ ПРОЦЕССА в тестах». Шесть дней этих правил
# не существовало, при том что карточка, `docs/STATE.md` и журнал хором
# утверждали «класс закрыт ПРАВИЛОМ». Пропажу нашёл НЕ сторож, а случайность:
# правило понадобилось процитировать, и его не оказалось на месте.
#
# Ни один существующий механизм на этот вопрос не отвечал: у `docs/STATE.md`
# есть храповик длины, у `docs/decisions/INDEX.md` — `guard_entry_loss`, а у
# правил не было ничего. Цена ошибки здесь ВЫШЕ, чем у журнала: правило читают
# ПЕРЕД тем, как трогать прод (CLAUDE.md §5), и стёртое правило не краснеет —
# оно просто перестаёт существовать.
#
# ЧТО ДЕЛАЕМ. Единица смысла правила — РАЗДЕЛ (`##`/`###`). Уезжающая копия, в
# которой раздела с origin больше нет, — отказ у единственной двери доставки.
# Логика «пропажа или переименование» НЕ дублируется: это тот же
# `classify_missing_entries`, которому передан другой разделитель.
#
# ЦЕНА ОШИБКИ, ИЗМЕРЕННАЯ А НЕ ПРЕДПОЛОЖЕННАЯ (вся история `.claude/rules/`,
# 16 коммитов, где файл существовал и в родителе): отказов 3 — `ba66e1bd3`
# (настоящая авария, 4 раздела) и ДВА законных переписывания одного и того же
# заголовка вместе с телом (`7ed5b3da4`, `2828e2ac5`: «Три вопроса» → «Четыре
# вопроса»). Переименование, при котором изменились И заголовок, И тело,
# неотличимо от пропажи ПО ПОСТРОЕНИЮ — поэтому оно не гасится молча, а
# РАЗРЕШАЕТСЯ человеком: отказ называет и пропавшие разделы, и появившиеся
# взамен, и рост/усадку файла в строках. Этих трёх улик хватает, чтобы отличить
# переименование от потери одним взглядом; осознанное сокращение — как и везде
# у пушера, `--allow-overwrite`.
#
# ПОДЪЁМ #467: сама плоскость параметра здесь БОЛЬШЕ НЕ ВВОДИТСЯ. Пока работа
# #456 лежала в мёртвом дереве, цикл #459 завёл `pattern=` у тех же четырёх
# функций (реестр решений — строка таблицы) и вдобавок `_entry_key`. Принесённый
# сюда патч подменил бы это своей копией с `pattern=None` — ровно та авария,
# против которой пишется этот сторож. Взято только НОВОЕ.
# ══════════════════════════════════════════════════════════════════════════════

#: Файлы правил, которые сессия обязана прочитать ПЕРЕД работой в области.
RULES_PREFIXES = (".claude/rules/",)

#: Конституция проекта. Сторож #456 закрыл `.claude/rules/`, а её — нет, и класс
#: повторился ровно на ней: `e1044b907` (27.08) принёс свою правку поверх УСТАРЕВШЕЙ
#: копии и унёс ИНВАРИАНТ #17 («отсутствие наблюдения — отдельное значение», решение
#: владельца ADR-129). Шестнадцать суток инвариант, который сторожит храповик, не
#: существовал в файле, который сессии читают первым, — и за этот срок класс вырос
#: со 192 мест до 325 (замер 11.09, ADR-344).
CONSTITUTION_DOC = "CLAUDE.md"

#: Единица смысла ПРАВИЛА — раздел. `#` не берём: это заголовок всего файла.
RULES_SECTION_RE = re.compile(rb"^#{2,3}[ \t]+\S.*$", re.M)

#: У конституции единиц ДВЕ: раздел и НУМЕРОВАННЫЙ ИНВАРИАНТ. Пропал именно инвариант —
#: заголовки при этом уцелели, и сторож по одним разделам молчал бы и на ней.
CONSTITUTION_ENTRY_RE = re.compile(
    rb"^(?:#{2,3}[ \t]+\S.*|\d{1,2}\.[ \t]+\*\*.*)$", re.M)


class RulesSectionLossRefused(DivergenceRefused):
    """Пуш стёр бы раздел правила, который есть на remote."""


def is_rules_doc(repo_path: str) -> bool:
    """Файл ПРАВИЛ: `.claude/rules/*.md` либо сама конституция `CLAUDE.md`."""
    if repo_path == CONSTITUTION_DOC:
        return True
    return (any(repo_path.startswith(p) for p in RULES_PREFIXES)
            and repo_path.endswith(".md"))


def rules_entry_pattern(repo_path: str):
    """Чем в этом файле правил опознаётся единица смысла (раздел / инвариант)."""
    return (CONSTITUTION_ENTRY_RE if repo_path == CONSTITUTION_DOC
            else RULES_SECTION_RE)


def guard_rules_section_loss(repo_path: str, remote_bytes: Optional[bytes],
                             content_bytes: bytes, remote_sha: Optional[str],
                             allow_overwrite: bool = False) -> str:
    """Отказать, если пуш стирает раздел правила. Возвращает ноту (может быть пустой).

    Порядок — тот же fail-CLOSED, что у :func:`guard_entry_loss`: не правило /
    явное ``--allow-overwrite`` / файла на remote нет ⇒ терять нечего; файл на
    remote ЕСТЬ, а содержимое не прочитано ⇒ это не «всё в порядке», а
    неизмеренная потеря.
    """
    if allow_overwrite or not is_rules_doc(repo_path):
        return ""
    if remote_sha is None:
        return ""                    # файла на remote нет — терять нечего
    if remote_bytes is None:
        raise RulesSectionLossRefused(
            f"{repo_path}: содержимое на remote НЕ ПРОЧИТАНО (sha {remote_sha[:8]} "
            f"есть), а это файл правил — значит нельзя сказать, не стираем ли мы "
            f"чужой раздел. Пуш отменён (fail-CLOSED, инвариант #2).\n"
            f"Что делать: повторить (Contents API не отдаёт содержимое файлов "
            f">1 МБ); осознанное сокращение — `--allow-overwrite`.")

    _pat = rules_entry_pattern(repo_path)
    lost, renamed = classify_missing_entries(remote_bytes, content_bytes, _pat)
    if not lost:
        if renamed:
            pairs = ", ".join(f"{a.decode('utf-8', 'replace')} → "
                              f"{b.decode('utf-8', 'replace')}" for a, b in renamed)
            return (f"ℹ️  {repo_path}: раздел(ы) переименованы, тело уцелело "
                    f"побайтово — {pairs}")
        return ""

    # Улики для человека: что пропало, что появилось взамен, куда поехал объём.
    appeared = [h for h in entry_headers(content_bytes, _pat)
                if h not in entry_headers(remote_bytes, _pat)]
    delta = content_bytes.count(b"\n") - remote_bytes.count(b"\n")
    named = "\n".join(f"  ! {h.decode('utf-8', 'replace')}" for h in lost)
    new_named = ("\n".join(f"  + {h.decode('utf-8', 'replace')}" for h in appeared)
                 or "  (ни одного)")
    raise RulesSectionLossRefused(
        f"{repo_path}: пуш стёр бы {len(lost)} раздел(ов) правила, которые есть "
        f"на remote (sha {remote_sha[:8]}):\n{named}\n"
        f"Появилось взамен:\n{new_named}\n"
        f"Объём файла: {delta:+d} строк(и) НЕТТО к remote.\n"
        f"Так 30.08 `ba66e1bd3` унёс 104 строки `.claude/rules/deployment.md`, а "
        f"27.08 `e1044b907` — инвариант #17 из `CLAUDE.md` (16 суток его не было) — "
        f"доставка принесла свой раздел поверх УСТАРЕВШЕЙ копии, и шесть дней "
        f"в обоих случаях доставка принесла своё поверх УСТАРЕВШЕЙ копии. "
        f"Пуш отменён (fail-CLOSED, инвариант #2).\n"
        f"Что делать: перечитать файл со свежего origin, перенести свою правку "
        f"на него (дописывать ПОВЕРХ origin-версии, а не подменять своей копией) "
        f"и запушить снова. Если раздел убирается ОСОЗНАННО — `--allow-overwrite`, "
        f"и напиши в теле коммита, что именно и почему снято.")


# ══════════════════════════════════════════════════════════════════════════════
# КАРТОЧКА-ТЕТРАДЬ ЦИКЛОВ: ЗАПИСЬ ЦИКЛА НЕ ИСЧЕЗАЕТ МОЛЧА (цикл #858)
#
# ЗАЧЕМ. Стоячий приказ владельца живёт ОДНИМ файлом карточки, и каждый цикл
# дописывает в него запись о своей работе: `nimbalyst-local/tracker/
# inbox-task-portfolio-cio-dynamic-capital-alloc.md` несёт 190 таких записей и
# весит 1,22 МиБ. По ним судят, что вообще сделано по приказу, — ровно так же,
# как по `docs/STATE.md` и журналу (CLAUDE.md §4: «не записано — работа НЕ
# считается завершённой»).
#
# ЗАМЕР (цикл #858; вся история трекера: 1302 карточки, 2133 перехода
# «родитель → ребёнок», где файл существовал в обоих):
#   * `359ce9406` (08.10.2026) принёс свою копию приказа ПОВЕРХ УСТАРЕВШЕЙ и унёс
#     8586 строк (129 вставок ⇒ −8457 НЕТТО): записей было 205, осталось
#     151 — **56 записей циклов**
#     (#716…#806). Сообщение коммита о них не говорит ни слова: автор их не
#     удалял, он их НЕ ВИДЕЛ. Пять суток спустя (замер 13.10) #716, #717, #720 и
#     остальные 53 в файле ОТСУТСТВУЮТ — потеря не восполнена никем.
#   * `af88d6bfc` (25.09.2026) тем же способом унёс 9 записей (#684…#690); их
#     вернул следующий цикл, и ровно поэтому класс остался незамеченным.
#
# Ни одна проверка у двери доставки об этом не сказала. Охраняемых классов было
# три — общая тетрадь (`is_append_only_doc`), файл правил (`is_rules_doc`) и
# имена в коде (`guard_name_loss`), — а карточки исключены НАМЕРЕННО («Всё
# прочее (код, карточки, `_BOARD.md` — он пересобирается целиком) не трогаем»,
# замер #139). Решение было верным для карточки-ЗАДАНИЯ и неверным для
# карточки-ТЕТРАДИ, а отличает их не имя файла, а СОДЕРЖИМОЕ.
#
# ЕДИНИЦА СМЫСЛА — ЗАПИСЬ ЦИКЛА, ТОЖДЕСТВО — НОМЕР. Форма ИЗМЕРЕНА, а не
# придумана (перепись 13.10: 19 карточек, 219 записей): `## Цикл #N` — 193,
# `## ЦИКЛ #N` — 26; уровень заголовка `##` у 205, `###` у 14 (старая редакция
# записей, #515…#527 и #815…#828 — тоже настоящие записи, поэтому уровень берём
# `#{2,4}`). Номер — тождество намеренно: заголовок записи переписывают (дата,
# номер ADR, название заказа), а номер цикла не меняется никогда.
#
# ПОЧЕМУ НЕ СТАРАЯ МЕРА. Цена ошибки обеих мер измерена на ОДНОЙ популяции (те
# же 2133 перехода):
#   * `ENTRY_HEADER_RE` (мера общей тетради — любой `##`) даёт **538 отказов**,
#     то есть каждый четвёртый переход: у карточек штатно переписывают тело,
#     меняются `## Что сделать` и `## Как понять, что готово`, а `_BOARD.md`
#     пересобирается целиком. Сторож, кричащий 538 раз, выключают.
#   * запись цикла даёт **2 отказа**, и это РОВНО две аварии выше. Ложных ноль.
#   Тот же выбор и по той же причине, что «уровень записи, а не любой строки» у
#   общей тетради: мера отвергнута ЗАМЕРОМ, а не вкусом.
#
# ГРАНИЦА, НАЗВАННАЯ ВСЛУХ. Членство в классе решает СОДЕРЖИМОЕ, а не список
# имён: у карточки без записей цикла записей нет, и сторож о ней молчит по
# построению (19 тетрадей из 1302 карточек на 13.10) — поимённый список пришлось
# бы помнить, а новый стоячий приказ в него никто не допишет. Отсюда ровно один
# слепой угол, и он НАЗВАН: если remote НЕ ПРОЧИТАН и в НАШЕЙ копии записей тоже
# нет, то тетрадь это или нет — сказать нечем; это «НЕ ИЗМЕРЕНО» с причиной
# (инв. #17), а не «чисто». Как только запись есть хоть у одной копии, исход
# бинарен: remote прочитан — считаем потерю; не прочитан — отказ.
#
# ЧЕГО ЭТОТ СТОРОЖ НЕ ДЕЛАЕТ. `scripts/check_tracker_drift.py` (#147) меряет
# расхождение КОПИИ дерева с origin и его классы (`stale`/`diverged`/…) — он
# существовал и 08.10, и расхождение прод-копии приказа называл. Но он прибор, а
# не ДВЕРЬ: назвать расхождение и не дать доставке стереть записи — два разных
# действия, и второго не делал никто.
# ══════════════════════════════════════════════════════════════════════════════

#: Карточки трекера. Тетрадью циклов карточку делает СОДЕРЖИМОЕ, а не имя.
TRACKER_PREFIXES = ("nimbalyst-local/tracker/",)

#: Запись цикла; тождество записи — НОМЕР (`858`), а не текст заголовка.
CYCLE_RECORD_RE = re.compile(
    "^#{2,4}[ \t]*(?:ЦИКЛ|Цикл|цикл)[ \t]*#(?P<id>\\d+)".encode("utf-8"), re.M)


class CycleRecordLossRefused(DivergenceRefused):
    """Пуш стёр бы запись цикла, которая есть на remote."""


def is_tracker_card(repo_path: str) -> bool:
    """Карточка трекера (`nimbalyst-local/tracker/*.md`)."""
    return (any(repo_path.startswith(p) for p in TRACKER_PREFIXES)
            and repo_path.endswith(".md"))


# ══════════════════════════════════════════════════════════════════════════════
# ТРЕТИЙ ИСХОД У ЗАПИСИ ЦИКЛА: ПЕРЕНЕСЕНА В НАЗВАННЫЙ АРХИВ (цикл #1209, ADR-1066)
#
# ЗАЧЕМ. `guard_cycle_record_loss` (#858, ADR-714) закрыл настоящую аварию: две
# доставки принесли свою копию приказа владельца ПОВЕРХ устаревшей и молча унесли
# 56 и 9 записей цикла. Сторож прав, и его мера верна.
#
# У этой меры есть ЦЕНА, и она измерена на том же файле, ради которого сторож
# написан. Замер 2026-11-19 на `origin/main`:
#
#   | ось | приказ `inbox-task-portfolio-cio-dynamic-capital-alloc` |
#   |---|---|
#   | байт | 5 090 431 |
#   | СИМВОЛОВ | 3 273 543 — это 109× предела `docs/STATE.md` (30 000, ADR-837) |
#   | строк | 49 764 |
#   | записей цикла | 266 |
#   | ТЗ ВЛАДЕЛЬЦА (всё до первой записи) | 33 622 символа = **1.03 %** файла |
#   | хроника циклов | **98.97 %** файла |
#
# Приказ `critical` простоял `in-progress` 2152 часа, и мимо прошло 488 циклов.
# Причина механическая, а не ленивая: `CLAUDE.md` велит прочитать карточку ПЕРЕД
# работой, а 3,27 млн символов не помещаются в окно сессии ВОВСЕ. То есть приказ
# владельца нельзя было прочитать — его можно было только дописать, и каждый
# цикл, который его «брал», дописывал ещё одну запись.
#
# ПОЧЕМУ СТОРОЖ ЭТОГО НЕ ВИДИТ. Он спрашивает «не исчезла ли запись», и это НЕ
# вопрос «можно ли файл прочитать». Единственный выход, который он называет, —
# `--allow-overwrite`, то есть снятие проверки ЦЕЛИКОМ: под ним «записи снял
# сознательно и положил в архив» неотличимо от «принёс устаревшую копию и унёс
# 56 записей». Ровно эта неразличимость и есть предмет инварианта #17.
#
# ЧТО ДЕЛАЕМ. Третий исход рядом с «на месте» и «потеряна»: запись ПЕРЕНЕСЕНА —
# снята с карточки И доказанно лежит в архиве, который уезжает ЭТИМ ЖЕ пушем.
#
# ДОКАЗАТЕЛЬСТВО — ТЕЛО, А НЕ ЗАГОЛОВОК. Заголовок `## Цикл #716` подделывается
# одной строкой, и дверь, верящая ему, разрешила бы ровно ту потерю, против
# которой написана: достаточно было бы положить рядом файл из 266 строк-заголовков
# без единой буквы содержимого. Поэтому тело каждой перенесённой записи сверяется
# с remote ПОБАЙТОВО — той же мерой `entry_blocks`, которой сторож уже отличает
# ПЕРЕИМЕНОВАНИЕ от исчезновения. Это не ослабление: отказ по-прежнему наступает
# всегда, когда содержимое записи исчезает. Сужается ровно тот случай, где
# содержимое доказанно на месте, — и он всё равно НАЗЫВАЕТСЯ (нота, не молчание).
#
# ВОПРОС ИМЕННО ПРО «УЕЗЖАЕТ ЭТИМ ПУШЕМ», как у `board_after_delivery` (ADR-1060):
# архив, пересобранный в рабочем дереве и НЕ включённый в `--files`, на origin не
# попадает, и записи, снятые с карточки, исчезли бы НАСОВСЕМ. Спроси дерево — и
# дверь открывалась бы ровно в том случае, ради которого закрыта.
#
# АРХИВ — НЕ КАРТОЧКА. Под `nimbalyst-local/tracker/` его подобрал бы и генератор
# доски, и сам `is_tracker_card`: архив стал бы тетрадью, которую надо охранять,
# и класс воспроизвёлся бы на шаг в сторону. Поэтому архив живёт в `docs/journal/`
# — там же, где по ADR-837 лежат снимки `docs/STATE.md`, снятые по той же причине
# и тем же способом («ни одна строка не выброшена»).
# ══════════════════════════════════════════════════════════════════════════════

#: Куда разрешено переносить хронику. `docs/journal/` — тот же адрес, что у
#: снимков `STATE.md` (ADR-837); он же файл ОБЩЕЙ ПАМЯТИ, поэтому неизмеримая
#: база для него сама по себе отказ (`is_shared_memory_doc`).
CHRONICLE_ARCHIVE_PREFIXES = ("docs/journal/",)

#: Слепок записей, уезжающих в архив ЭТИМ пушем. `taken=False` ⇒ перенос НЕ
#: ИЗМЕРЕН, и это НЕ «переноса нет»: библиотечный вызов `batch_push` минуя CLI
#: пина не снимает, и отказ там был бы неверен, а молчание сделало бы «не
#: измерено» неотличимым от «сверено».
#: Хранятся БАЙТЫ архивов, а не предпосчитанные блоки: родов записи у карточки
#: ДВА (запись цикла и раздел — `guard_content_loss` зовёт обе проверки), и пин,
#: знающий только один род, закрыл бы одну ось и оставил вторую отказывать на
#: той же самой правке. Замер этого цикла: дверь переноса по записи цикла
#: прошла, а сторож РАЗДЕЛОВ отказал на 2098 разделах — половина починки.
_RELOCATION_PIN: dict = {"taken": False, "archives": {}, "unmeasured": [], "sources": {}}


def is_chronicle_archive(repo_path: str) -> bool:
    """Файл-архив хроники (`docs/journal/*.md`). Строго по префиксу."""
    return (any(repo_path.startswith(p) for p in CHRONICLE_ARCHIVE_PREFIXES)
            and repo_path.endswith(".md"))


def pin_relocated_records(file_args: list) -> dict:
    """Снять слепок записей цикла, уезжающих в АРХИВ этим пушем. Печатает итог.

    Зовётся из `main()` сразу за :func:`pin_delivery_bytes` — то есть байты
    архива берутся ЕДИНСТВЕННОЙ дверью :func:`read_delivery_bytes` (ADR-774) и
    сверены со слепком. Своего чтения здесь нет намеренно: оно вернуло бы
    предмет ADR-774 на новом месте (сверить «тот же файл» с самим собой).

    Повторный вызов слепок НЕ ПЕРЕСНИМАЕТ — по той же причине, что у пина байтов.
    """
    if _RELOCATION_PIN["taken"]:
        print(f"  слепок переноса уже снят (записей "
              f"{len(_RELOCATION_PIN['blocks'])}) — не переснимаю")
        return dict(_RELOCATION_PIN)

    archives, unmeasured, sources = {}, [], {}
    for fa in file_args:
        key = _delivery_abs(fa)
        try:
            rel = repo_relative_path(Path(key))
        except Exception as e:
            unmeasured.append(f"{key}: путь внутри репо не определён ({e})")
            continue
        if not is_chronicle_archive(rel):
            continue
        try:
            raw = read_delivery_bytes(key)
        except OSError as e:
            unmeasured.append(f"{rel}: байты архива НЕ ПРОЧИТАНЫ "
                              f"({type(e).__name__}: {e})")
            continue
        archives[rel] = raw
        sources[rel] = len(entry_headers(raw, CYCLE_RECORD_RE))

    _RELOCATION_PIN.update({"taken": True, "archives": archives,
                            "unmeasured": unmeasured, "sources": sources})
    if archives or unmeasured:
        total = sum(sources.values())
        print(f"  слепок переноса снят: архивов в наборе {len(archives)}, "
              f"записей цикла в них {total}"
              f"{f', НЕ ИЗМЕРЕНО {len(unmeasured)}' if unmeasured else ''}")
        for rel in sorted(sources):
            print(f"    {sources[rel]:5d} запис(ь/и)  {rel}")
        for why in unmeasured:
            print(f"    НЕ ИЗМЕРЕНО   {why}")
    return dict(_RELOCATION_PIN)


def relocated_records(pattern=CYCLE_RECORD_RE) -> tuple:
    """ЕДИНСТВЕННАЯ дверь к слепку переноса → ``(блоки | None, причины)``.

    ``pattern`` — чем опознаётся единица смысла У СПРАШИВАЮЩЕГО: запись цикла
    (:data:`CYCLE_RECORD_RE`) у тетради, РАЗДЕЛ (:data:`CARD_SECTION_RE`) у
    карточки. Родов два, потому что `guard_content_loss` зовёт обе проверки на
    одном файле, и дверь, умеющая один род, починила бы ровно половину.

    ``None`` — слепок не снимался, то есть перенос НЕ ИЗМЕРЕН; сторож в этом
    случае ведёт себя РОВНО как до этой правки (fail-CLOSED по-прежнему).
    """
    if not _RELOCATION_PIN["taken"]:
        return None, ["слепок переноса не снимался: `pin_relocated_records` не зван"]
    blocks = []
    for raw in _RELOCATION_PIN["archives"].values():
        blocks.extend(entry_blocks(raw, pattern))
    return blocks, list(_RELOCATION_PIN["unmeasured"])


def classify_relocated_entries(remote_bytes: Optional[bytes], lost: list,
                               relocated_blocks: list,
                               pattern=CYCLE_RECORD_RE) -> tuple:
    # `pattern` обязан совпадать с тем, которым получен `lost` И `relocated_blocks`:
    # смешать рода значило бы искать раздел среди записей цикла и честно не найти.
    """``(всё ещё потеряно, перенесено)`` — у перенесённой тело совпало ПОБАЙТОВО.

    Кратность значима ровно так же, как в :func:`classify_missing_entries`: две
    записи с одним номером и один архивный двойник — это перенос ОДНОЙ и потеря
    ДРУГОЙ. Поэтому и пул remote, и пул архива РАСХОДУЮТСЯ.

    **Пустое тело берётся — но ТОЛЬКО под тем же заголовком, и это измеренная
    поправка, а не послабление.** У соседа (`classify_missing_entries`) пустота
    исключена потому, что он ищет тело под ДРУГИМ заголовком: там «совпало»
    означало бы «переименовано», и пустое тело совпало бы с чем угодно. Здесь
    заголовок и есть тождество, и вопрос другой: «лежит ли ЭТА запись в архиве».

    Замер цикла #1209 на живом пуше: при запрете на пустоту **32** раздела из
    2098 остались «потерянными», хотя демонстрируемо лежат в архиве, — это
    записи, у которых сразу за заголовком идёт ПОДзаголовок, то есть тело
    раздела пусто ПО ПОСТРОЕНИЮ. Запрет давал ложную потерю на ровном месте.

    Подделку при этом держит РАВЕНСТВО, а не запрет: архив из одних заголовков
    несёт пустые тела, а настоящие записи — непустые, и пустое с непустым не
    совпадает (сцена `test_archive_of_bare_headers_is_not_a_proof`). Запись,
    чьё тело пусто и в remote, и в архиве, содержимого не несёт вовсе — терять
    в ней нечего, и это сказано вслух.
    """
    pool: dict = {}
    for header, body in entry_blocks(remote_bytes, pattern):
        pool.setdefault(header, []).append(body)
    archive: dict = {}
    for header, body in relocated_blocks:
        archive.setdefault(header, []).append(body)

    still_lost, moved = [], []
    for header in lost:
        bodies = pool.get(header) or []
        cands = archive.get(header) or []
        hit = None
        for i, body in enumerate(bodies):
            if body in cands:
                hit = (i, body)
                break
        if hit is None:
            still_lost.append(header)
        else:
            i, body = hit
            bodies.pop(i)
            cands.remove(body)
            moved.append(header)
    return still_lost, moved


def guard_cycle_record_loss(repo_path: str, remote_bytes: Optional[bytes],
                            content_bytes: bytes, remote_sha: Optional[str],
                            allow_overwrite: bool = False) -> str:
    """Отказать, если пуш стирает запись цикла с remote. Возвращает ноту.

    Исходов ТРИ, и они различимы (инв. #17): запись на месте · запись ПЕРЕНЕСЕНА
    в архив, уезжающий этим же пушем (тело сверено с remote ПОБАЙТОВО — см.
    :func:`classify_relocated_entries`) · запись ПОТЕРЯНА, и это отказ. Слепок
    переноса не снимался ⇒ перенос НЕ ИЗМЕРЕН, и поведение РОВНО как до ADR-1066.

    Порядок — тот же fail-CLOSED, что у :func:`guard_entry_loss` и
    :func:`guard_rules_section_loss`, с одним отличием, вытекающим из того, что
    членство в классе решает содержимое: «remote не прочитан» здесь ведёт к
    отказу ТОЛЬКО когда тетрадь доказана НАШЕЙ копией, а иначе — к названному
    третьему исходу (см. «ГРАНИЦА, НАЗВАННАЯ ВСЛУХ» выше).
    """
    if allow_overwrite or not is_tracker_card(repo_path):
        return ""
    if remote_sha is None:
        return ""                    # файла на remote нет — терять нечего
    if remote_bytes is None:
        ours = entry_headers(content_bytes, CYCLE_RECORD_RE)
        if not ours:
            return (f"⚠️  потеря записей цикла в {repo_path} НЕ ИЗМЕРЕНА: содержимое "
                    f"remote не прочитано (sha {remote_sha[:8]} есть), а в НАШЕЙ копии "
                    f"записей цикла нет — тетрадь это или карточка-задание, сказать "
                    f"нечем. Это не «чисто».")
        raise CycleRecordLossRefused(
            f"{repo_path}: содержимое на remote НЕ ПРОЧИТАНО (sha {remote_sha[:8]} "
            f"есть), а наша копия несёт {len(ours)} запис(ь/и) цикла — значит это "
            f"тетрадь, и нельзя сказать, не стираем ли мы чужую запись. Пуш отменён "
            f"(fail-CLOSED, инвариант #2).\n"
            f"Что делать: повторить (Contents API не отдаёт тело файлов >1 МБ, тело "
            f"берётся Blob API); осознанное сокращение — `--allow-overwrite`.")

    lost, renamed = classify_missing_entries(remote_bytes, content_bytes,
                                             CYCLE_RECORD_RE)

    # ТРЕТИЙ ИСХОД (ADR-1066): запись снята с карточки И доказанно уезжает в
    # архив ЭТИМ ЖЕ пушем. Доказательство — ТЕЛО, а не заголовок.
    moved_note, moved_unmeasured = "", []
    if lost:
        blocks, why = relocated_records()
        moved_unmeasured = why
        if blocks is not None:
            lost, moved = classify_relocated_entries(remote_bytes, lost, blocks)
            if moved:
                nums_m = sorted(moved, key=lambda b: int(b))
                shown_m = ", ".join(f"#{n.decode('ascii', 'replace')}"
                                    for n in nums_m[:12])
                more_m = (f" … и ещё {len(nums_m) - 12}"
                          if len(nums_m) > 12 else "")
                moved_note = (
                    f"\U0001F4E6 {repo_path}: записей ПЕРЕНЕСЕНО в архив, "
                    f"уезжающий этим же пушем — {len(nums_m)} (тело каждой "
                    f"сверено с remote ПОБАЙТОВО, потери нет): "
                    f"{shown_m}{more_m}")

    # Перенумерация записи НАЗЫВАЕТСЯ, а не молчит: тело совпало с remote
    # побайтово, терять нечего — но номер цикла у записи изменился, и это
    # ровно та улика, по которой потом ищут, кто что сделал.
    renamed_note = ""
    if renamed:
        pairs = ", ".join(f"#{a.decode('ascii', 'replace')} → "
                          f"#{b.decode('ascii', 'replace')}" for a, b in renamed[:8])
        more_r = f" … и ещё {len(renamed) - 8}" if len(renamed) > 8 else ""
        renamed_note = (f"🔢 {repo_path}: записей перенумеровано — {len(renamed)} "
                        f"(тело каждой совпало с remote побайтово, потери нет): "
                        f"{pairs}{more_r}")
    if not lost:
        return "\n".join(x for x in (renamed_note, moved_note) if x)

    nums = sorted(lost, key=lambda b: int(b))
    shown = ", ".join(f"#{n.decode('ascii', 'replace')}" for n in nums[:12])
    more = f" … и ещё {len(nums) - 12}" if len(nums) > 12 else ""
    appeared = [h for h in entry_headers(content_bytes, CYCLE_RECORD_RE)
                if h not in entry_headers(remote_bytes, CYCLE_RECORD_RE)]
    new_named = (", ".join(f"#{h.decode('ascii', 'replace')}" for h in appeared[:12])
                 or "(ни одной)")
    delta = content_bytes.count(b"\n") - remote_bytes.count(b"\n")
    tail = "".join(f"\n{x}" for x in (renamed_note, moved_note) if x)
    if moved_unmeasured:
        tail += ("\n\u26a0\ufe0f  перенос записей НЕ ИЗМЕРЕН полностью: "
                 + "; ".join(moved_unmeasured))
    raise CycleRecordLossRefused(
        f"{repo_path}: пуш стёр бы {len(nums)} запис(ь/и) ЦИКЛА, которые есть на "
        f"remote (sha {remote_sha[:8]}) и которых нет в отправляемом содержимом:\n"
        f"  ! {shown}{more}\n"
        f"  + появилось взамен: {new_named}\n"
        f"  объём файла: {delta:+d} строк(и) НЕТТО к remote.\n"
        f"Так 08.10 `359ce9406` унёс 56 записей приказа владельца (8586 удалений, "
        f"−8457 НЕТТО, записей 205 → 151), и пять суток спустя их не вернул "
        f"никто; 25.09 `af88d6bfc` тем же способом унёс 9. "
        f"Пуш отменён (fail-CLOSED, инвариант #2).\n"
        f"Что делать: перечитать {repo_path} со свежего origin, перенести свою "
        f"запись на него (дописывать ПОВЕРХ origin-версии, а не подменять своей "
        f"копией) и запушить снова; осознанное сокращение — `--allow-overwrite`, "
        f"и напиши в теле коммита, что именно и почему снято.{tail}")


# ══════════════════════════════════════════════════════════════════════════════
# КАРТОЧКА БЕЗ ЗАПИСЕЙ ЦИКЛА: ЕДИНИЦА СМЫСЛА — РАЗДЕЛ (цикл #874, ADR-729)
#
# ЗАЧЕМ. `guard_cycle_record_loss` (#858) закрыл карточки-тетради: единица смысла
# там — ЗАПИСЬ ЦИКЛА, и тождество у неё НОМЕР. Цикл #873 назвал остаток вслух
# («живая копия карточки короче origin — сторожа нет», заказ G728) и ошибся в
# ЛЕТТЕРЕ: сторож есть и на названном файле ОТКАЗЫВАЕТ. Замер #874 поправил
# утверждение и нашёл, что ошибка была в МАСШТАБЕ:
#
#   * прод-дерево против origin, 15.10: карточек РАЗЛИЧАЕТСЯ 195, из них живая
#     копия КОРОЧЕ origin — 103. Существующий сторож видит 2, МОЛЧИТ на 101:
#     записи цикла есть только у двух карточек из ста трёх;
#   * вся история трекера (157 пар, где карточка существовала и в родителе,
#     сгенерированная доска исключена): доставка стирала РАЗДЕЛЫ в 14 парах.
#     Семь из них — настоящая потеря (тела пропавших разделов в детской копии
#     нет), и существующий сторож видел ОДНУ из семи (`359ce9406`, 08.10).
#     Шесть молчащих — все на карточках ВЛАДЕЛЬЦА (`owner-decision-*`),
#     коммит `2427751a6` (07.10, «owner cards reconciled prod→origin»), и
#     содержимое их на origin ОТСУТСТВУЕТ ПО СЕЙ ДЕНЬ: у
#     `…-petli-com-spa-tier1-2` исчезли «ЗАМЕР цикла #466 (читать перед
#     ответом)», «Исполнено (интерактивная сессия 2026-09-03)», «ЗАМЕР цикла
#     #470» и «Отчёт об исполнении (цикл #512)» — 114 строк → 39.
#
# ЧТО ДЕЛАЕМ. Карточке даётся ВТОРАЯ единица смысла — РАЗДЕЛ, как у `CLAUDE.md`
# их две (раздел и нумерованный инвариант). Реализация не дублируется: это тот
# же `classify_missing_entries`, которому передан другой разделитель.
#
# ПОЧЕМУ ОТКАЗ ТРЕБУЕТ ДВУХ УЛИК, А НЕ ОДНОЙ. Заголовок раздела карточки живой:
# `### Что осталось по ТЗ (обновлено этим циклом)` → `(обновлено циклом #820)` —
# переписывание заголовка ВМЕСТЕ с телом неотличимо от пропажи ПО ПОСТРОЕНИЮ
# (тот же довод, что у `guard_rules_section_loss`). Но у правил такая правка
# случается раз в месяц, а у стоячего приказа — КАЖДЫЙ ЦИКЛ, и отказ на ней
# означал бы `--allow-overwrite` ежедневно, то есть лазейку под рукой — ровно
# то, на чём рухнул `5fb2ab5a`. Поэтому отказ наступает, когда к пропаже
# раздела прибавляется ВТОРАЯ улика: тетрадь стала КОРОЧЕ (НЕТТО строк < 0).
# «Раздел пропал, а тетрадь выросла» не замолчано — оно НАЗВАНО нотой (инв. #17).
#
# ЦЕНА ПРАВИЛА, ИЗМЕРЕННАЯ А НЕ ПРЕДПОЛОЖЕННАЯ (те же 157 пар истории):
# отказов 7 — и все семь настоящая потеря, ложных нет ни одного; нот 7 — пять
# на стоячем приказе (переписан заголовок «Что осталось по ТЗ», файл вырос на
# +27…+109 строк) и две на карточках владельца, где прозу ответа заменила
# МАШИННАЯ запись (`## Ответ владельца (кнопкой в чате)` → `## Решение
# владельца`, файл вырос на +7).
#
# СГЕНЕРИРОВАННАЯ ДОСКА ИСКЛЮЧЕНА, И ИСКЛЮЧЕНИЕ НЕ СНИМАЕТ НИ ОДНОГО ОТКАЗА.
# `_BOARD.md` — производный индекс (`scripts/build_tracker_board.py`), и в его
# заголовках стои́т ЖИВОЙ СЧЁТЧИК: `## 📥 Inbox …  (726)` → `(727)`, то есть
# тождество заголовка нестабильно по построению. Замер: из 118 пар доски правило
# дало бы 52 ноты и НОЛЬ отказов (ни одна перегенерация не теряла раздел при
# усадке файла). Исключение убирает 52 ноты на каждой перегенерации и не
# трогает ни одного отказа; имя доски сверяется с генератором тестом
# `test_card_section_loss_probe.py`, а не живёт здесь второй копией молча.
# ══════════════════════════════════════════════════════════════════════════════

#: Единица смысла карточки, у которой записей цикла нет: РАЗДЕЛ (`##`…`####`).
CARD_SECTION_RE = re.compile(rb"^#{2,4}[ \t]+\S.*$", re.M)

#: Производные индексы трекера: не тетрадь, а проекция карточек (см. блок выше).
GENERATED_TRACKER_DOCS = ("_BOARD.md",)


class CardSectionLossRefused(DivergenceRefused):
    """Пуш стёр бы раздел карточки, который есть на remote, И укоротил её."""


def is_generated_tracker_doc(repo_path: str) -> bool:
    """Производный индекс трекера (регенерится из карточек, памяти своей нет)."""
    return (is_tracker_card(repo_path)
            and os.path.basename(repo_path) in GENERATED_TRACKER_DOCS)


# ══════════════════════════════════════════════════════════════════════════════
# НАЗОВЁТ ЛИ ДОСКА УЕЗЖАЮЩУЮ КАРТОЧКУ — ДЕСЯТАЯ ДВЕРЬ ТОГО ЖЕ СЕМЕЙСТВА
#
# Девять дверей выше (`.claude/rules/deployment.md`): КАЛЕНДАРЬ · НОМЕР ПРОЦЕССА ·
# GIT-ОКРУЖЕНИЕ · ОКНО МУТАЦИОННОГО ПРИБОРА · ОКНО ДОСТАВКИ · ДЕРЕВО, ИЗ КОТОРОГО
# ЧИТАЮТСЯ БАЙТЫ · БАЙТЫ, КОТОРЫЕ НЕ ЯВЛЯЮТСЯ КОДОМ · СТРОКА РЕЕСТРА РЕШЕНИЙ ·
# ИНЪЕКЦИЯ ЧАСОВ ЗА ГРАНИЦЕЙ ПОДПРОЦЕССА. Десятая стои́т там же, у доставки:
# **уезжающая карточка может не иметь строки на доске очереди.**
#
# `nimbalyst-local/tracker/_BOARD.md` — тот файл, который `CLAUDE.md` велит КАЖДОЙ
# сессии читать ПЕРВЫМ («ЕДИНЫЙ ОБЗОР всех карточек одним взглядом … Читать ЕГО
# первым, не открывая 56 файлов»). Карточка без строки на доске для читателя не
# существует: он открывает индекс, видит 1659 карточек и не узнаёт о 1660-й.
#
# ЗАМЕР, из-за которого гейт появился (цикл #1202, полный клон-зеркало, 400 вершин
# `origin/main`, трогавших карточки; вопрос задан ЕДИНСТВЕННОЙ дверью разбора
# `build_tracker_board.board_status_map`):
#   * **47 вершин** несли карточку, которой на доске НЕТ строки (ось от origin
#     не зависит), и текущая вершина `4d656a541` — одна из них;
#   * 0 вершин несли строку доски без карточки;
#   * расхождение СТАТУСА — НЕ ИЗМЕРЕНО (зависит от origin того дня, а временный
#     каталог не репозиторий), затронуто 23 вершины.
# Цена последней: `test_tracker_board_matches_cards::test_live_board_matches_live_cards`
# покраснел на `main` и пришёл в красный набор CI прогона 44434382029 ОДНИМ именем —
# единственным пришедшим, о котором прогон вынес вердикт.
#
# ПОЧЕМУ НИ ОДИН СОСЕД ЭТОГО НЕ ЛОВИТ:
#   * слепок байтов (ADR-774) пинует байты ТОЙ ЖЕ карточки — он отвечает «байты не
#     подменились», а не «доска её называет»;
#   * гейт разбора (ADR-886) молчит ВЕРНО — карточка не объявляла себя Python;
#   * гейт колонки реестра (ADR-889) спрашивает `docs/decisions/INDEX.md`, про
#     трекер не знает ничего;
#   * `guard_card_section_loss` рядом судит ПОТЕРЮ разделов карточки, а не её
#     присутствие в индексе.
#
# ЧЕГО ЭТОТ ГЕЙТ НЕ ДЕЛАЕТ. Он спрашивает РОВНО ось 1 замера — «есть ли строка
# вообще». Ось «строка есть, но статус на ней другой» он НЕ судит намеренно:
# статус доски разрешается против origin (`resolve_against_origin`), и ответ на
# него зависит от origin того дня — в замере выше эта ось честно осталась НЕ
# ИЗМЕРЕННОЙ. Выдать её за измеренную значило бы ровно тот дефект, против
# которого написано всё семейство.
# ══════════════════════════════════════════════════════════════════════════════

#: Доска очереди ОТНОСИТЕЛЬНО корня дерева. Вопрос задаётся только карточкам
#: трекера: «строка индекса» есть свойство ЭТОЙ проекции, и спрашивать её у
#: любого markdown значило бы выдумать индекс там, где его нет.
BOARD_REL = "nimbalyst-local/tracker/_BOARD.md"

CARDLESS_BOARD_EXIT = 17

#: ОСЬ 2 той же проекции (ADR-1062). Свой код, а не слагаемое кода 17: «строки
#: нет вовсе» и «строка есть, но статус на ней другой» — РАЗНЫЕ утверждения о
#: индексе, и читатель кода возврата обязан их различать. Починка у обеих одна,
#: но вердикт — нет.
STALE_BOARD_STATUS_EXIT = 18

#: Перепись оси 2 ОТНОСИТЕЛЬНО корня дерева. Своей копии замера у гейта НЕТ: числа
#: читаются у ПРИБОРА, который их мерит (`POPULATION`), потому что число,
#: перепечатанное рядом с прибором, перестаёт быть замером и становится
#: константой — ровно тот дефект, за который проект уже платил
#: («~3,3 % фактических» в шестнадцати местах при треке 5,3 %).
BOARD_STATUS_CENSUS_REL = "scripts/board_status_axis_census.py"


def board_status_population(runner_file: Optional[str] = None) -> tuple:
    """Замер населения оси 2 → ``(словарь, None)`` либо ``(None, причина)``.

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI — тот же приём и тот же довод, что у
    :func:`_board_parser` (ADR-796): число, которым судья объясняет свой отказ,
    приходит оттуда же, откуда пришёл сам судья.

    Третий исход СВОЙ (инв. #17): «прибора нет» и «население ноль» — разные
    ответы, и отказ обязан сказать, что замер ему недоступен, а не промолчать
    числом по умолчанию.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / BOARD_STATUS_CENSUS_REL
    try:
        spec = _ilu.spec_from_file_location("_board_status_census_for_gate", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"{path} не ввезён ({type(exc).__name__}: {exc}) — замер "
                      f"населения оси 2 НЕ ИЗМЕРЕН")
    pop = getattr(mod, "POPULATION", None)
    if not isinstance(pop, dict) or "disagree" not in pop:
        return None, (f"{path} не несёт замера `POPULATION` — у отказа нет числа, "
                      f"и выдумывать его здесь ЗАПРЕЩЕНО")
    return pop, None


class DeliveredCardHasNoBoardRow(RuntimeError):
    """Уезжающую карточку доска, которую оставит этот пуш, не называет.

    Отдельный тип (а не общий ``RuntimeError``), чтобы `main()` отличил находку
    от «пушер сломался» и вышел СВОИМ кодом: починка известна и стоит один
    вызов прибора.
    """


class DeliveredCardBoardStatusDiffers(RuntimeError):
    """Строка на доске ЕСТЬ, но статус на ней не тот, что у уезжающей карточки.

    Замер 2026-11-19 (цикл #1204, полное зеркало — прод-клон УСЕЧЁН и на вопрос
    об истории пути отвечать не способен; ВСЯ история `origin/main`: 1925 вершин,
    тронувших очередь, 3797 пар «вершина × карточка»): **287** пар в **141**
    вершине против 2764 согласий. Направление однородно — доска говорила
    `new`/`needs-owner`/`backlog` о карточке, которая сама объявляла
    `done`/`ingested`. То есть индекс, который `CLAUDE.md` велит читать ПЕРВЫМ,
    РАЗДУВАЛ очередь: читатель видел работу незакрытой, а **110 пар из 287**
    числили её за ВЛАДЕЛЬЦЕМ, когда владелец уже ответил. Ровно тот же дефект,
    что замер #436 (30.08) нашёл у `resolve_against_origin`: доска объявляла
    «ждёт владельца: 25», из них 23 на origin уже `ingested`.

    **Почему вопрос разрешим без угадывания.** `resolve_against_origin`
    переписывает статус ТОЛЬКО у `stale` — карточки, чьи байты найдены в ИСТОРИИ
    origin для её же пути. Байты, которые сессия доставляет, становятся вершиной
    origin этим же пушем, то есть свежайшие по построению. Единственное
    состояние, где доска несла бы статус origin законно, — возврат к дословно
    прежним байтам; в замере он встретился **НОЛЬ** раз на всех 3797 парах
    (`revert_shaped: 0`). Премиса ПРОВЕРЕНА, а не принята.
    """


#: Вердикты десятой оси. Список ОТДЕЛЬНЫЙ от соседних намеренно, по тому же
#: доводу, что у них: смешай — и «сверено у N чтений» перестало бы отвечать на
#: вопрос «а доску кто спрашивал».
_BOARD_ROW_VERDICTS: list = []

#: БЫЛ ЛИ ГЕЙТ ЗВАН — отдельное наблюдение; перечень вердиктов на этот вопрос не
#: отвечает (библиотечный вызов `batch_push` минуя CLI против «звали, и карточек
#: в наборе не было»).
_BOARD_ROW_GATE: dict = {"called": False}


def _board_parser(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННУЮ дверь разбора доски (`board_status_map`).

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI, а не из `PROJECT_ROOT`: тот же
    приём и тот же довод, что у :func:`_register_parser` — инструмент, судящий
    байты, приходит оттуда же, откуда пришёл сам судья (ADR-796).

    Своей копии разбора здесь нет НАМЕРЕННО: разойдись она с генератором — гейт
    пускал бы через себя ровно те строки, из-за которых он и понадобился.

    Возвращает ``(модуль, None)`` либо ``(None, причина)`` — третий исход у
    ввоза СВОЙ, потому что «прибора нет» и «строка есть» это разные ответы.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / "scripts" / "build_tracker_board.py"
    try:
        spec = _ilu.spec_from_file_location("_board_for_row_gate", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"{path} не ввезён ({type(exc).__name__}: {exc}) — "
                      f"строка доски НЕ ИЗМЕРЕНА")
    if not hasattr(mod, "board_status_map"):
        return None, (f"{path} не несёт `board_status_map` — единственной двери "
                      f"разбора нет, свою здесь заводить ЗАПРЕЩЕНО")
    return mod, None


def _card_status_of(mod, raw: bytes) -> tuple:
    """Статус УЕЗЖАЮЩЕЙ карточки её же дверью → ``(статус, причина)`` (ADR-1062).

    Спрашивается ТА ЖЕ дверь `card_status`, которой сборка доски и читает статус
    (`build_tracker_board.card_dict`). Своя копия правила «как читается статус»
    означала бы, что гейт считает согласием то, что генератор считает
    расхождением, — то есть пропускает ровно тот класс, ради которого написан.

    Три исхода различимы (инв. #17): статус ПРОЧИТАН · двери нет (мерка не
    ввезена) · байты не декодируются либо поля `status:` нет вовсе. Последние два
    суть `unmeasured` с НАЗВАННОЙ причиной, а не «статус совпал».
    """
    if not hasattr(mod, "card_status"):
        return None, ("прибор разбора не несёт двери `card_status` — чем "
                      "карточка объявляет свой статус, спросить НЕЧЕМ; своя "
                      "копия правила здесь ЗАПРЕЩЕНА (ADR-1062)")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, f"байты уезжающей карточки не декодируются как UTF-8 ({exc})"
    said = mod.card_status(text)
    if said is None:
        return None, ("у уезжающей карточки нет поля `status:` вовсе — доске "
                      "нечего подтверждать, и «совпало» здесь было бы "
                      "утверждением о замере, которого не было")
    return said, None


def board_after_delivery(file_args: list, branch: str = "main") -> tuple:
    """Доска, которую ЭТОТ пуш оставит на origin → ``(байты, откуда, причина)``.

    Вопрос именно про ПОСЛЕ, а не про «доску в дереве»: доска, пересобранная в
    рабочем дереве и НЕ включённая в `--files`, на origin не попадает, и строка
    остаётся ненапечатанной. Спроси дерево — и гейт зеленел бы ровно в том
    случае, ради которого написан.

    Два источника, и они исчерпывающие:
      * доска УЕЗЖАЕТ этим пушем ⇒ её уезжающие байты (дверь
        :func:`read_delivery_bytes` — то же чтение, что сверено со слепком);
      * доска НЕ уезжает ⇒ на origin останется та, что там лежит; читается
        локальной ссылкой ``origin/<branch>``, и ВЫБОР ПЕЧАТАЕТСЯ (ADR-918:
        молча подставить чужой граф хуже ошибки).
    """
    for fa in file_args:
        key = _delivery_abs(fa)
        if key.replace(os.sep, "/").endswith(BOARD_REL):
            try:
                return read_delivery_bytes(key), f"уезжает этим пушем", None
            except OSError as e:
                return None, None, (f"байты уезжающей доски не прочитаны "
                                    f"({type(e).__name__}: {e})")
    cwd = None
    for fa in file_args:
        parent = Path(_delivery_abs(fa)).parent
        if parent.exists():
            cwd = parent
            break
    if cwd is None:
        return None, None, "ни у одного файла набора нет существующего каталога"
    ref = f"origin/{branch}"
    sha = _git_out(["rev-parse", "--verify", ref], cwd)
    if sha is None:
        return None, None, (f"ссылка `{ref}` не прочитана (git недоступен либо "
                            f"это не рабочая копия) — доска origin НЕ ИЗМЕРЕНА")
    raw = _git_bytes(["cat-file", "blob", f"{ref}:{BOARD_REL}"], cwd)
    if raw is None:
        return None, None, (f"доски `{BOARD_REL}` нет в `{ref}` ({sha[:9]}) либо "
                            f"она не прочитана — строка НЕ ИЗМЕРЕНА")
    return raw, f"лежит на `{ref}` ({sha[:9]}), этим пушем не меняется", None


def enforce_delivery_board_row(file_args: list, allow: bool = False,
                               runner_file: Optional[str] = None,
                               branch: str = "main",
                               allow_stale_status: bool = False) -> list:
    """Доска, которую оставит этот пуш, обязана НАЗЫВАТЬ каждую уезжающую карточку.

    Возвращает перечень вердиктов. Отказ fail-CLOSED либо НАЗВАННЫЙ обход
    ``--allow-cardless-board``: молчания нет ни в одной ветке.

    Три исхода различимы (инв. #17): строка ЕСТЬ · строки НЕТ (отказ, с именем
    карточки и командой починки) · НЕ ИЗМЕРЕНО с названной причиной. Последний
    доставку НЕ останавливает, и это НАЗВАННЫЙ выбор: сбой git или нечитаемая
    доска остановили бы доставку КОДА, ничего не измерив, а класс при этом
    по-прежнему краснит `main` живым сторожем. Молчанием это не является —
    причина печатается строкой.
    """
    _BOARD_ROW_VERDICTS.clear()
    _BOARD_ROW_GATE["called"] = True
    cards = []
    for fa in file_args:
        key = _delivery_abs(fa)
        rel = key.replace(os.sep, "/")
        if not any(f"/{p}" in rel or rel.startswith(p)
                   for p in TRACKER_PREFIXES):
            continue
        if not rel.endswith(".md"):
            continue
        if os.path.basename(rel) in GENERATED_TRACKER_DOCS:
            continue                      # сама доска строки о себе не несёт
        cards.append(key)
    if not cards:
        print(f"  {delivery_board_row_summary()}")
        return list(_BOARD_ROW_VERDICTS)

    raw, whence, why = board_after_delivery(file_args, branch=branch)
    mod, parser_why = _board_parser(runner_file)
    for key in cards:
        if raw is None:
            _BOARD_ROW_VERDICTS.append({"path": key, "state": "unmeasured",
                                        "reason": why})
            continue
        if mod is None:
            _BOARD_ROW_VERDICTS.append({"path": key, "state": "unmeasured",
                                        "reason": parser_why})
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            _BOARD_ROW_VERDICTS.append({
                "path": key, "state": "unmeasured",
                "reason": f"байты доски не декодируются как UTF-8 ({e})"})
            continue
        rows = mod.board_status_map(text)
        if not rows:
            # Ни одной строки в объявленной форме ⇒ неизвестно, какая строка
            # является строкой карточки. «Строки нет» здесь было бы утверждением
            # о замере, которого не было, и дало бы отказ по КАЖДОЙ карточке
            # набора от одного непонятого файла.
            _BOARD_ROW_VERDICTS.append({
                "path": key, "state": "unmeasured", "whence": whence,
                "reason": "доска не несёт НИ ОДНОЙ строки в объявленной форме "
                          "`### · <статус>` + `- … · \\`<файл>\\`` — индекс НЕ "
                          "ИЗМЕРЕН"})
            continue
        name = os.path.basename(key)
        if name not in rows:
            _BOARD_ROW_VERDICTS.append({
                "path": key, "state": "absent", "card": name,
                "whence": whence, "rows": len(rows), "said": None})
            continue
        # ── ОСЬ 2 (ADR-1062): строка ЕСТЬ — тот ли на ней СТАТУС ───────────────
        # Вопрос разрешим без угадывания ровно потому, что байты карточки
        # становятся вершиной origin ЭТИМ ЖЕ пушем: по сроку они свежайшие по
        # построению, и `resolve_against_origin` (который переписывает статус
        # ТОЛЬКО у `stale` — карточки, чьё содержимое найдено в ИСТОРИИ origin для
        # её же пути) их бы не переписал. Премиса ПРОВЕРЕНА, а не принята: в
        # замере случай «байты карточки дословно равны прежней версии того же
        # пути» встретился НОЛЬ раз на ВСЕХ 3797 парах истории
        # (`revert_shaped: 0`, scripts/board_status_axis_census.py).
        said_by_board = rows[name]
        try:
            card_raw = read_delivery_bytes(key)
        except OSError as e:
            _BOARD_ROW_VERDICTS.append({
                "path": key, "state": "unmeasured", "card": name,
                "whence": whence,
                "reason": (f"байты уезжающей карточки не прочитаны "
                           f"({type(e).__name__}: {e}) — статус на доске "
                           f"подтверждать НЕЧЕМ")})
            continue
        said_by_card, why_status = _card_status_of(mod, card_raw)
        if said_by_card is None:
            _BOARD_ROW_VERDICTS.append({
                "path": key, "state": "unmeasured", "card": name,
                "whence": whence, "rows": len(rows), "reason": why_status})
            continue
        _BOARD_ROW_VERDICTS.append({
            "path": key,
            "state": "named" if said_by_board.strip() == said_by_card
                     else "status_differs",
            "card": name, "whence": whence, "rows": len(rows),
            "said": said_by_board, "card_says": said_by_card})

    print(f"  {delivery_board_row_summary()}")
    for v in _BOARD_ROW_VERDICTS:
        if v["state"] == "absent":
            print(f"    НЕТ СТРОКИ НА ДОСКЕ  {v['card']} — доска ({v['whence']}) "
                  f"называет {v['rows']} карточек, этой среди них нет")
        elif v["state"] == "status_differs":
            print(f"    СТАТУС НА ДОСКЕ ДРУГОЙ  {v['card']} — карточка говорит "
                  f"`{v['card_says']}`, доска ({v['whence']}) говорит "
                  f"`{v['said']}`")
        elif v["state"] == "unmeasured":
            print(f"    НЕ ИЗМЕРЕНО   {_display_path(v['path'])} — "
                  f"{v['reason']}")

    stale = [v for v in _BOARD_ROW_VERDICTS if v["state"] == "status_differs"]
    offenders = [v for v in _BOARD_ROW_VERDICTS if v["state"] == "absent"]
    if offenders and allow:
        print("    ⚠️  --allow-cardless-board: доска уезжающую карточку не "
              "называет, это НАЗВАНО, но доставку не остановит")
        return list(_BOARD_ROW_VERDICTS)
    if offenders:
        names = "; ".join(v["card"] for v in offenders)
        raise DeliveredCardHasNoBoardRow(
            f"доска, которую оставит этот пуш, уезжающую карточку НЕ называет: "
            f"{names}.\n"
            f"Доска взята оттуда, где она окажется после доставки: "
            f"{offenders[0]['whence']}.\n"
            f"Пин байтов при этом ЗЕЛЁН и правдив — он отвечает «байты карточки "
            f"не подменились», а не «индекс её называет»; гейт разбора молчит "
            f"верно (карточка не Python); гейт колонки реестра спрашивает "
            f"`docs/decisions/INDEX.md` и про трекер не знает ничего.\n"
            f"ЗАМЕР, из-за которого гейт появился: из 400 вершин `origin/main`, "
            f"трогавших карточки, 47 несли карточку без строки на доске — и "
            f"доска есть тот файл, который `CLAUDE.md` велит читать ПЕРВЫМ, то "
            f"есть карточка без строки для читателя не существует.\n"
            f"Что делать: `python3 scripts/build_tracker_board.py` — прибор "
            f"пересоберёт доску из карточек; ДОБАВЬ `{BOARD_REL}` в набор "
            f"доставки и повтори пуш. Правь доску прибором, а не руками, и НЕ "
            f"правь статусы карточек под доску (инв. #14).\n"
            f"Осознанно продолжить: --allow-cardless-board (или "
            f"SPA_PUSH_ALLOW_CARDLESS_BOARD=1) — тогда отказ станет НАЗВАННЫМ "
            f"предупреждением, а красный тест уедет на `main` вместе с карточкой.")
    # ── ОСЬ 2 судится ПОСЛЕ оси 1 намеренно ───────────────────────────────────
    # «Строки нет вовсе» — утверждение сильнее, чем «статус на ней другой», и
    # сложись они в один вердикт, ответ ADR-1060 перестал бы быть различимым.
    if stale and allow_stale_status:
        print("    ⚠️  --allow-stale-board-status: доска несёт о уезжающей "
              "карточке ДРУГОЙ статус, это НАЗВАНО, но доставку не остановит")
        return list(_BOARD_ROW_VERDICTS)
    if stale:
        names = "; ".join(f"{v['card']} (карточка `{v['card_says']}` ← доска "
                          f"`{v['said']}`)" for v in stale)
        raise DeliveredCardBoardStatusDiffers(
            f"доска, которую оставит этот пуш, несёт о уезжающей карточке "
            f"ДРУГОЙ статус: {names}.\n"
            f"Доска взята оттуда, где она окажется после доставки: "
            f"{stale[0]['whence']}.\n"
            f"Строка о карточке ЕСТЬ — ось ADR-1060 зелена и правдива, она "
            f"отвечает «индекс её называет», а не «называет верно». Пин байтов "
            f"тоже зелён: он сверил байты карточки с собой же.\n"
            f"{_board_status_measurement_line(runner_file)}\n"
            f"Что делать: `python3 scripts/build_tracker_board.py` — прибор "
            f"пересоберёт доску из карточек; ДОБАВЬ `{BOARD_REL}` в набор "
            f"доставки и повтори пуш. Правь доску прибором, а не руками, и НЕ "
            f"правь статус карточки под доску (инв. #14): под доску правят "
            f"доску.\n"
            f"Осознанно продолжить: --allow-stale-board-status (или "
            f"SPA_PUSH_ALLOW_STALE_BOARD_STATUS=1) — тогда отказ станет "
            f"НАЗВАННЫМ предупреждением.")
    return list(_BOARD_ROW_VERDICTS)


def _board_status_measurement_line(runner_file: Optional[str] = None) -> str:
    """Строка отказа с ЗАМЕРОМ оси 2 — либо честное «замер недоступен».

    Числа берутся у прибора (:func:`board_status_population`). Недоступен ⇒ так и
    печатаем: отказ остаётся в силе (он про ЭТУ доставку, а не про историю), но
    выдуманного числа в нём не будет.
    """
    pop, why = board_status_population(runner_file)
    if pop is None:
        return (f"ЗАМЕР, из-за которого ось появилась, СЕЙЧАС НЕ ПРОЧИТАН: {why}. "
                f"Отказ это не отменяет — он про ЭТУ доставку, а не про историю.")
    return (
        f"ЗАМЕР, из-за которого ось появилась ({pop.get('measured_at')}, "
        f"{pop.get('window')}: {pop.get('vertices_scanned')} вершин, "
        f"{pop.get('pairs_measured')} пар): {pop.get('disagree')} пар(ы) в "
        f"{pop.get('disagree_vertices')} вершинах против {pop.get('agree')} "
        f"согласий, и направление однородно — доска говорила `new`/`needs-owner`/"
        f"`backlog` о карточке, которая сама объявляла `done`/`ingested`. Индекс "
        f"РАЗДУВАЛ очередь тому читателю, которого `CLAUDE.md` посылает к нему "
        f"первым; у {pop.get('claimed_for_owner')} пар он при этом числил за "
        f"ВЛАДЕЛЬЦЕМ работу, на которую владелец уже ответил — тот же дефект, "
        f"что замер #436. Перемерить: "
        f"`python3 {BOARD_STATUS_CENSUS_REL} --limit 0`.")


def delivery_board_row_summary() -> str:
    """Одна строка итога по десятой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и карточек в наборе не было».
    Склеить их — тот же дефект, что склеить «не измерено» со «сверено».
    """
    if not _BOARD_ROW_VERDICTS:
        if _BOARD_ROW_GATE["called"]:
            return "строка доски: карточек трекера в наборе нет — судить нечего"
        return "строка доски: гейт не зван НИ РАЗУ"
    states: dict = {}
    for v in _BOARD_ROW_VERDICTS:
        states[v["state"]] = states.get(v["state"], 0) + 1
    if states.get("absent"):
        return (f"строка доски: НЕ НАЗВАНО карточек {states['absent']} — "
                f"индекс очереди разошёлся бы с очередью")
    if states.get("status_differs"):
        return (f"строка доски: СТАТУС ДРУГОЙ у {states['status_differs']} "
                f"карточк(и/ах) — индекс назвал бы их, но соврал бы о состоянии")
    if states.get("unmeasured"):
        return (f"строка доски: НЕ ИЗМЕРЕНО у {states['unmeasured']} "
                f"карточк(и/ах)")
    return (f"строка доски: названы все {states.get('named', 0)} уезжающих "
            f"карточк(и/ах)")


# ══════════════════════════════════════════════════════════════════════════════
# ОДИННАДЦАТАЯ ДВЕРЬ СЕМЕЙСТВА (ADR-1073): ПРОИЗВОДНАЯ ПЕРЕПИСЬ, КОТОРАЯ НЕ
# НАЗЫВАЕТ МОДУЛЬ, УЕЗЖАЮЩИЙ РЯДОМ С НЕЙ.
#
# Десятая дверь (ADR-1060) спрашивает доску очереди: называет ли индекс карточку,
# уезжающую этим пушем. Одиннадцатая — ровно тот же вопрос, заданный ДРУГОЙ
# производной проекции: перепись `spa_core/analytics/_untiered_census.py`
# объявляет себя «СГЕНЕРИРОВАН ЗАМЕРОМ, руками не набран» и держит знаменатель
# метрики «% работающего слоя». Модуль, которого нет ни в реестре тиров, ни в
# переписи, для метрики НЕ СУЩЕСТВУЕТ — ровно исходный дефект ADR-165.
#
# ЗАМЕР, из-за которого дверь появилась (цикл #1217, полное зеркало — прод-клон
# усечён и на этот вопрос отвечать не способен): с рождения переписи 29.08
# (`a2c412ab3`) по 23.11 на `origin/main` **31** вершина добавила публичный
# модуль аналитики, и **31 из 31** увезла перепись, которая добавленный модуль
# НЕ НАЗЫВАЕТ. Каждая красила `main` живым сторожем
# (`test_census_covers_every_untiered_module_on_disk`) до прихода цикла, который
# перегенерирует перепись.
#
# ДЕШЁВАЯ ОСЬ ЗДЕСЬ ВРЁТ В СТОРОНУ «ЧИСТО», и это измерено: «тронул ли коммит
# перепись» отвечает «да» у ТРЁХ вершин из 31 — а у ВСЕХ ТРЁХ перепись своего же
# нового модуля не называет (`7de16e9c0`, `8d86a4663`, `ab1b92b05`). Генератор
# был позван, но в дереве, где нового модуля ещё не было; «перепись в наборе» и
# «перепись названа» — РАЗНЫЕ утверждения, и первое выдало бы безопасным ровно
# тот случай, из-за которого дверь понадобилась.
#
# Соседи молчат, и молчат ВЕРНО: пин байтов (ADR-774) сверяет байты переписи с
# ними же самими; гейт разбора (ADR-886) подтверждает, что перепись
# КОМПИЛИРУЕТСЯ — она компилируется; колонка реестра (ADR-889) спрашивает
# `docs/decisions/INDEX.md`; строка доски (ADR-1060) спрашивает трекер.
# ══════════════════════════════════════════════════════════════════════════════

#: Перепись ОТНОСИТЕЛЬНО корня дерева. Вопрос задаётся только публичным модулям
#: пакета аналитики: «имя в переписи» есть свойство ЭТОЙ проекции.
CENSUS_REL = "spa_core/analytics/_untiered_census.py"

UNCENSUSED_MODULE_EXIT = 19

_CENSUS_NAME_VERDICTS: list = []
_CENSUS_NAME_GATE: dict = {"called": False}


class DeliveredModuleIsNotInTheCensus(RuntimeError):
    """Уезжающий НОВЫЙ модуль аналитики не назван переписью, которую оставит пуш."""


def _census_parser(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННЫЕ двери разбора переписи → ``(модуль, причина)``.

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI, а не из `PROJECT_ROOT`: тот же
    приём и тот же довод, что у :func:`_board_parser` — инструмент, судящий
    байты, приходит оттуда же, откуда пришёл сам судья (ADR-796).

    Своей копии разбора здесь нет НАМЕРЕННО, и копий требовалось бы ДВЕ: «путь →
    имя переписи» и «байты → названные имена». Разойдись любая с генератором —
    гейт пускал бы через себя ровно те имена, из-за которых он и понадобился.
    Обе двери живут в `scripts/audit_untiered_analytics.py`, рядом с писателем.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / "scripts" / "audit_untiered_analytics.py"
    try:
        spec = _ilu.spec_from_file_location("_census_for_name_gate", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"{path} не ввезён ({type(exc).__name__}: {exc}) — имя в "
                      f"переписи НЕ ИЗМЕРЕНО")
    for door in ("census_key_for_path", "census_names_from_source"):
        if not hasattr(mod, door):
            return None, (f"{path} не несёт двери `{door}` — единственной двери "
                          f"разбора нет, свою здесь заводить ЗАПРЕЩЕНО")
    return mod, None


def census_after_delivery(file_args: list, branch: str = "main") -> tuple:
    """Перепись, которую ЭТОТ пуш оставит на origin → ``(байты, откуда, причина)``.

    Вопрос именно про ПОСЛЕ, а не про «перепись в дереве»: перепись,
    перегенерированная в рабочем дереве и НЕ включённая в `--files`, на origin не
    попадает, и имя остаётся ненапечатанным. Спроси дерево — и гейт зеленел бы
    ровно в том случае, ради которого написан (так и вышло у всех трёх вершин,
    что генератор звали).

    Два источника, и они исчерпывающие — те же, что у :func:`board_after_delivery`:
    перепись УЕЗЖАЕТ этим пушем ⇒ её уезжающие байты единственной дверью
    :func:`read_delivery_bytes`; не уезжает ⇒ локальная ссылка ``origin/<branch>``,
    и ВЫБОР ПЕЧАТАЕТСЯ (ADR-918: молча подставить чужой граф хуже ошибки).
    """
    for fa in file_args:
        key = _delivery_abs(fa)
        if key.replace(os.sep, "/").endswith(CENSUS_REL):
            try:
                return read_delivery_bytes(key), "уезжает этим пушем", None
            except OSError as e:
                return None, None, (f"байты уезжающей переписи не прочитаны "
                                    f"({type(e).__name__}: {e})")
    cwd = None
    for fa in file_args:
        parent = Path(_delivery_abs(fa)).parent
        if parent.exists():
            cwd = parent
            break
    if cwd is None:
        return None, None, "ни у одного файла набора нет существующего каталога"
    ref = f"origin/{branch}"
    sha = _git_out(["rev-parse", "--verify", ref], cwd)
    if sha is None:
        return None, None, (f"ссылка `{ref}` не прочитана (git недоступен либо "
                            f"это не рабочая копия) — перепись origin НЕ ИЗМЕРЕНА")
    raw = _git_bytes(["cat-file", "blob", f"{ref}:{CENSUS_REL}"], cwd)
    if raw is None:
        return None, None, (f"переписи `{CENSUS_REL}` нет в `{ref}` ({sha[:9]}) "
                            f"либо она не прочитана — имя НЕ ИЗМЕРЕНО")
    return raw, f"лежит на `{ref}` ({sha[:9]}), этим пушем не меняется", None


def _module_is_new_on_origin(abs_path: str, rel: str,
                             branch: str = "main") -> tuple:
    """Добавляет ли доставка ЭТОТ путь впервые → ``(новый?, причина)``.

    Почему вопрос вообще задаётся. Перепись, устаревшая про модуль, который на
    origin лежит давно, — тоже правда, но НЕ ЭТОЙ доставки: отказать по ней
    значило бы запереть чужую починку из-за долга, который этот пуш не создавал,
    то есть покраснеть на ВЕРНОМ состоянии. Поэтому отказ — только за модуль,
    который доставка ДОБАВЛЯЕТ; про давний долг гейт говорит вслух отдельным
    вердиктом и доставку не держит.

    Третий исход СВОЙ (инв. #17): git недоступен ⇒ `(None, причина)`, а не
    «новый» и не «давний». Угадать здесь нельзя ни в одну сторону: «новый» дал бы
    отказ по неизмеренному, «давний» — молчание о предмете двери.
    """
    cwd = Path(abs_path).parent
    if not cwd.exists():
        return None, f"каталога `{cwd}` нет — новизна пути НЕ ИЗМЕРЕНА"
    ref = f"origin/{branch}"
    if _git_out(["rev-parse", "--verify", ref], cwd) is None:
        return None, (f"ссылка `{ref}` не прочитана — новизна пути "
                      f"`{rel}` НЕ ИЗМЕРЕНА")
    probe = _git_out(["cat-file", "-t", f"{ref}:{rel}"], cwd)
    return (probe is None), None


def enforce_delivery_census_names(file_args: list, allow: bool = False,
                                  runner_file: Optional[str] = None,
                                  branch: str = "main") -> list:
    """Перепись, которую оставит этот пуш, обязана НАЗЫВАТЬ каждый новый модуль.

    Возвращает перечень вердиктов. Отказ fail-CLOSED либо НАЗВАННЫЙ обход
    ``--allow-uncensused-module``: молчания нет ни в одной ветке.

    Исходы различимы (инв. #17): имя ЕСТЬ · имени НЕТ у НОВОГО модуля (отказ, с
    именем, источником переписи и командой починки) · имени нет у ДАВНЕГО модуля
    (названный долг, доставку не держит) · НЕ ИЗМЕРЕНО с названной причиной.
    Последний доставку НЕ останавливает, и это НАЗВАННЫЙ выбор — тот же, что у
    десятой двери: сбой git или нечитаемая перепись остановили бы доставку КОДА,
    ничего не измерив, а класс при этом по-прежнему краснит `main` живым
    сторожем. Молчанием это не является — причина печатается строкой.
    """
    _CENSUS_NAME_VERDICTS.clear()
    _CENSUS_NAME_GATE["called"] = True
    mod, parser_why = _census_parser(runner_file)

    # Какие ИМЕНА переписи уезжают этим набором — спрашиваем у ЕДИНСТВЕННОЙ двери
    # «путь → имя». Своя проверка «лежит ли путь в пакете» означала бы второе
    # правило принадлежности рядом с генераторским.
    candidates = []
    for fa in file_args:
        key = _delivery_abs(fa)
        rel = key.replace(os.sep, "/")
        if CENSUS_REL in rel:
            # Сама перепись себя не называет. Ветка ИЗБЫТОЧНА по замеру, и это
            # сказано вслух: `census_key_for_path` отсеивает её и так (имя
            # начинается с `_`), поэтому мутация «снять этот отсев» поведения не
            # меняет и ВЫЖИВАЕТ — мутант ЭКВИВАЛЕНТНЫЙ, а не дыра покрытия
            # (проверено: дверь вернула `None` на этом пути). Оставлена
            # намеренно: она объявляет намерение прямо здесь и удержит гейт,
            # если правило приватных имён у двери однажды изменится.
            continue
        idx = rel.find("spa_core/analytics/")
        if idx < 0:
            continue
        if mod is None:
            candidates.append((key, rel[idx:], None))
            continue
        name = mod.census_key_for_path(rel[idx:])
        if name is None:
            continue
        candidates.append((key, rel[idx:], name))

    if not candidates:
        print(f"  {delivery_census_name_summary()}")
        return list(_CENSUS_NAME_VERDICTS)

    if mod is None:
        for key, rel, _ in candidates:
            _CENSUS_NAME_VERDICTS.append({"path": key, "state": "unmeasured",
                                          "reason": parser_why})
        print(f"  {delivery_census_name_summary()}")
        for v in _CENSUS_NAME_VERDICTS:
            print(f"    НЕ ИЗМЕРЕНО   {_display_path(v['path'])} — {v['reason']}")
        return list(_CENSUS_NAME_VERDICTS)

    raw, whence, why = census_after_delivery(file_args, branch=branch)
    names = None
    names_why = why
    if raw is not None:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            names_why = f"байты переписи не декодируются как UTF-8 ({e})"
        else:
            names, names_why = mod.census_names_from_source(text)

    for key, rel, name in candidates:
        if names is None:
            _CENSUS_NAME_VERDICTS.append({"path": key, "state": "unmeasured",
                                          "module": name, "reason": names_why})
            continue
        if name in names:
            _CENSUS_NAME_VERDICTS.append({"path": key, "state": "named",
                                          "module": name, "whence": whence,
                                          "names": len(names)})
            continue
        is_new, new_why = _module_is_new_on_origin(key, rel, branch=branch)
        if is_new is None:
            _CENSUS_NAME_VERDICTS.append({"path": key, "state": "unmeasured",
                                          "module": name, "reason": new_why})
            continue
        _CENSUS_NAME_VERDICTS.append({
            "path": key, "module": name, "whence": whence, "names": len(names),
            "state": "absent" if is_new else "pre_existing"})

    print(f"  {delivery_census_name_summary()}")
    for v in _CENSUS_NAME_VERDICTS:
        if v["state"] == "absent":
            print(f"    НЕТ В ПЕРЕПИСИ  {v['module']} — перепись "
                  f"({v['whence']}) называет {v['names']} модул(ей), этого среди "
                  f"них нет, а путь доставка ДОБАВЛЯЕТ")
        elif v["state"] == "pre_existing":
            print(f"    ДАВНИЙ ДОЛГ     {v['module']} — перепись "
                  f"({v['whence']}) его не называет, но путь на origin уже есть: "
                  f"долг не этой доставки, отказа нет")
        elif v["state"] == "unmeasured":
            print(f"    НЕ ИЗМЕРЕНО   {_display_path(v['path'])} — {v['reason']}")

    offenders = [v for v in _CENSUS_NAME_VERDICTS if v["state"] == "absent"]
    if offenders and allow:
        print("    ⚠️  --allow-uncensused-module: перепись уезжающий новый модуль "
              "не называет, это НАЗВАНО, но доставку не остановит")
        return list(_CENSUS_NAME_VERDICTS)
    if offenders:
        mods = "; ".join(v["module"] for v in offenders)
        raise DeliveredModuleIsNotInTheCensus(
            f"перепись, которую оставит этот пуш, уезжающий НОВЫЙ модуль "
            f"аналитики НЕ называет: {mods}.\n"
            f"Перепись взята оттуда, где она окажется после доставки: "
            f"{offenders[0]['whence']}.\n"
            f"Пин байтов при этом ЗЕЛЁН и правдив — он отвечает «байты переписи "
            f"не подменились», а не «перепись называет модуль»; гейт разбора "
            f"молчит верно (перепись компилируется); колонка реестра спрашивает "
            f"`docs/decisions/INDEX.md`, строка доски — трекер.\n"
            f"ЗАМЕР, из-за которого гейт появился: с рождения переписи 29.08 по "
            f"23.11 из 31 вершины `origin/main`, добавившей публичный модуль "
            f"аналитики, перепись не называла добавленный модуль у 31 — и у ВСЕХ "
            f"ТРЁХ, что генератор ЗВАЛИ, тоже: его звали в дереве, где нового "
            f"модуля ещё не было.\n"
            f"Что делать: `python3 scripts/audit_untiered_analytics.py "
            f"--emit-markup` — прибор перемерит перепись ИЗ ДЕРЕВА, где модуль "
            f"уже лежит; ДОБАВЬ `{CENSUS_REL}` в набор доставки и повтори пуш. "
            f"Правь перепись прибором, а не руками: она объявляет себя "
            f"сгенерированной замером.\n"
            f"Модуль вошёл в ТИР реестра, и потому переписи называть его НЕ "
            f"должна (`test_every_censused_name_is_really_untiered`)? Тогда это "
            f"осознанный обход.\n"
            f"Осознанно продолжить: --allow-uncensused-module (или "
            f"SPA_PUSH_ALLOW_UNCENSUSED_MODULE=1) — тогда отказ станет НАЗВАННЫМ "
            f"предупреждением, а красный тест уедет на `main` вместе с модулем.")
    return list(_CENSUS_NAME_VERDICTS)


def delivery_census_name_summary() -> str:
    """Одна строка итога по одиннадцатой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и модулей аналитики в наборе не
    было». Склеить их — тот же дефект, что склеить «не измерено» со «сверено».
    """
    if not _CENSUS_NAME_VERDICTS:
        if _CENSUS_NAME_GATE["called"]:
            return "имя в переписи: модулей аналитики в наборе нет — судить нечего"
        return "имя в переписи: гейт не зван НИ РАЗУ"
    states: dict = {}
    for v in _CENSUS_NAME_VERDICTS:
        states[v["state"]] = states.get(v["state"], 0) + 1
    if states.get("absent"):
        return (f"имя в переписи: НЕ НАЗВАНО новых модулей {states['absent']} — "
                f"знаменатель метрики их не увидит")
    if states.get("unmeasured"):
        return (f"имя в переписи: НЕ ИЗМЕРЕНО у {states['unmeasured']} "
                f"модул(я/ей)")
    if states.get("pre_existing"):
        return (f"имя в переписи: ДАВНИЙ ДОЛГ у {states['pre_existing']} "
                f"модул(я/ей) — не этой доставки")
    return (f"имя в переписи: названы все {states.get('named', 0)} уезжающих "
            f"модул(ь/я/ей)")


# ── ТРИНАДЦАТАЯ ДВЕРЬ СЕМЕЙСТВА (ADR-1112) ───────────────────────────────────
# Вопрос: РАСТИТ ли эта доставка долг чтений `origin/<ветка>`, чья свежесть не
# доказана (храповик ADR-362)? Соседи по семейству спрашивают про уезжающие
# БАЙТЫ (пин, ADR-774), про их ДЕРЕВО (ADR-796), про РАЗБИРАЕМОСТЬ (ADR-886),
# про производные индексы — реестр решений (ADR-889), доску очереди (ADR-1060),
# перепись аналитики (ADR-1073). Ни один из них не знает, что уезжающий `*.py`
# может ДОБАВИТЬ зов, читающий устаревший кэш ссылки вместо ответа сервера.
#
# ЗАМЕР, из-за которого дверь появилась (2026-11-26, цикл #1258): база храповика
# `scripts/python_git_ref_provenance_baseline.json` не менялась с 2026-09-22
# (вершина 54da6223e), а предмет на `origin/main` вырос с **50** личностей до
# **80** (+30, ушло 0), неразобранные зовы — с 6 до 18 (+14, ушло 2). Сторож
# ЕСТЬ и красит `main` четырьмя именами с 17.11, но он отвечает на вопрос «дерево
# расходится с базой», а НЕ на вопрос «твоя доставка сделала его хуже»: на
# непустом предмете вердикт БИНАРЕН, и новый зов неотличим от прежних тридцати.
UNGATED_REF_READ_EXIT = 20

#: Прибор и его база — ЕДИНСТВЕННЫЕ двери разбора. Свою здесь заводить нельзя:
#: правило принятия базы у прибора непростое (схема, разделы С ПРИЧИНОЙ), и
#: вторая копия означала бы, что гейт пускает через себя ровно то, из-за чего
#: понадобился.
PROVENANCE_PROBER_REL = "scripts/python_git_ref_provenance.py"
PROVENANCE_BASELINE_REL = "scripts/python_git_ref_provenance_baseline.json"

_REF_PROVENANCE_VERDICTS: list = []
_REF_PROVENANCE_GATE: dict = {"called": False}


class DeliveryGrowsUngatedRefReads(RuntimeError):
    """Доставка добавляет чтение ссылки, свежесть которой не доказана."""


def _provenance_prober(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННЫЕ двери прибора ADR-362 → ``(модуль, причина)``.

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI (ADR-796), как у соседей: судья и
    его инструмент приходят из одного дерева, иначе «что уедет» и «чем мерено»
    разошлись бы молча.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / PROVENANCE_PROBER_REL
    try:
        spec = _ilu.spec_from_file_location("_provenance_for_ref_gate", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"{path} не ввезён ({type(exc).__name__}: {exc}) — рост "
                      f"долга непроверенных чтений НЕ ИЗМЕРЕН")
    for door in ("main", "census", "subject_keys", "unresolved_keys",
                 "BASELINE_SCHEMA", "on_surface", "scan_cache"):
        if not hasattr(mod, door):
            return None, (f"{path} не несёт двери `{door}` — единственной двери "
                          f"разбора нет, свою здесь заводить ЗАПРЕЩЕНО")
    return mod, None


def provenance_baseline_after_delivery(file_args: list, branch: str = "main",
                                       dest: Optional[Path] = None,
                                       sha: Optional[str] = None) -> tuple:
    """База храповика, которую ЭТОТ пуш оставит на origin → ``(путь, откуда, причина)``.

    Вопрос про ПОСЛЕ, а не про базу в дереве: база, перезамороженная в рабочей
    копии и НЕ включённая в ``--files``, на origin не попадёт, и сторож там
    по-прежнему будет судить по старой. Спроси дерево — и гейт зеленел бы ровно
    в том случае, ради которого написан (тот же довод, что у ADR-1060/1073).

    Источников два и они исчерпывающие: база УЕЗЖАЕТ в наборе ⇒ её байты
    ЕДИНСТВЕННОЙ дверью :func:`read_delivery_bytes`; не уезжает ⇒ версия с
    ``origin/<branch>``. ВЫБОР ПЕЧАТАЕТСЯ вызывающим (ADR-918: молча подставить
    чужой граф хуже ошибки).
    """
    for fa in file_args:
        key = _delivery_abs(fa)
        if key.replace(os.sep, "/").endswith(PROVENANCE_BASELINE_REL):
            try:
                raw = read_delivery_bytes(key)
            except OSError as e:
                return None, None, (f"байты уезжающей базы храповика не "
                                    f"прочитаны ({type(e).__name__}: {e})")
            if dest is None:
                return None, None, "некуда положить уезжающую базу храповика"
            dest.write_bytes(raw)
            return dest, "уезжает этим пушем", None

    root, why = _delivery_repo_root(file_args)
    if root is None:
        return None, None, why
    if not sha:
        return None, None, ("вершина origin не названа — базу храповика взять "
                            "неоткуда; читать ссылку по ИМЕНИ здесь запрещено")
    raw = _git_bytes(["cat-file", "blob", f"{sha}:{PROVENANCE_BASELINE_REL}"],
                     root)
    if raw is None:
        return None, None, (f"базы `{PROVENANCE_BASELINE_REL}` нет в вершине "
                            f"{sha[:9]} либо она не прочитана — НЕ ИЗМЕРЕНО")
    if dest is None:
        return None, None, "некуда положить базу храповика с origin"
    dest.write_bytes(raw)
    return dest, f"лежит в вершине {sha[:9]}, этим пушем не меняется", None


def _delivery_repo_root(file_args: list) -> tuple:
    """Корень рабочей копии, из которой уезжают байты → ``(Path|None, причина)``.

    Спрашивается у git тем же путём, которым дверь ADR-796 уже назвала дерево
    КАЖДОГО файла: корень нужен, чтобы спросить `origin/<ветка>` у ТОГО ЖЕ
    графа, а не у случайного.
    """
    for fa in file_args:
        parent = Path(_delivery_abs(fa)).parent
        if not parent.exists():
            continue
        top = _git_out(["rev-parse", "--show-toplevel"], parent)
        if top:
            return Path(top), None
    return None, ("ни у одного файла набора не определён корень рабочей копии "
                  "git — сторона «до доставки» НЕ ИЗМЕРЕНА")


def origin_tip_sha(root, branch: str = "main") -> tuple:
    """Вершина `origin/<branch>` ПО ОТВЕТУ СЕРВЕРА → ``(sha|None, откуда, причина)``.

    Эта дверь — ответ двери на СВОЙ ЖЕ предмет, и он найден не рассуждением:
    первая редакция гейта спрашивала `origin/<branch>` ПО ИМЕНИ (`archive`,
    `cat-file`, `rev-parse`), и сама же покраснела на себе — три новых зова,
    читающих кэш, в двери, которая такие зовы и ловит. Положительный контроль на
    живом приборе, а не в тесте.

    Почему именно `ls-remote`, а не `fetch`:

    * `fetch` СДВИНУЛ БЫ ссылку `refs/remotes/origin/<branch>`, на которую в том
      же прогоне опираются соседние гейты (интерлок номеров ADR, строка доски,
      страж перезаписи). Гейт, меняющий ответ соседям, хуже гейта, молчащего о
      себе;
    * `ls-remote` ничего не пишет и отвечает ИМЕННО сервер. Его код возврата
      ГЕЙТИТ путь: сеть недоступна ⇒ третий исход с названной причиной, а не
      молчаливый возврат к кэшу (инв. #17).

    Полученный sha — НЕИЗМЕНЯЕМЫЙ объект, поэтому дальше ни одна ссылка по имени
    не читается вовсе: вопрос о свежести у `archive <sha>` не возникает.
    """
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-remote", "origin",
                            f"refs/heads/{branch}"],
                           capture_output=True, text=True, timeout=60)
    except Exception as exc:                                        # noqa: BLE001
        return None, None, (f"`git ls-remote` не запустился "
                            f"({type(exc).__name__}: {exc}) — вершина origin "
                            f"НЕ ИЗМЕРЕНА")
    if r.returncode != 0:
        tail = (r.stderr or "").strip().splitlines()
        return None, None, (f"`git ls-remote origin` отказал (код "
                            f"{r.returncode}: {tail[-1][:160] if tail else 'без текста'}) "
                            f"— вершина origin НЕ ИЗМЕРЕНА; читать кэш вместо "
                            f"ответа сервера здесь ЗАПРЕЩЕНО: это предмет этой "
                            f"самой двери")
    line = (r.stdout or "").strip().splitlines()
    if not line:
        return None, None, (f"сервер не назвал `refs/heads/{branch}` — вершина "
                            f"origin НЕ ИЗМЕРЕНА")
    sha = line[0].split()[0]
    if len(sha) != 40 or not all(c in "0123456789abcdef" for c in sha):
        return None, None, f"ответ сервера не похож на sha: {line[0][:80]!r}"
    # Объект обязан БЫТЬ в клоне: архив набирается из него, а не из сети. Нет ⇒
    # третий исход. `fetch` здесь не делается намеренно (см. докстринг).
    # ВАЖНО: спрашивается КОД ВОЗВРАТА, а не вывод. `_git_out` отдаёт None и на
    # успехе (`cat-file -e` ничего не печатает), поэтому «пусто» там означало бы
    # «объекта нет» — ровно подмена «не измерено» вердиктом.
    probe = subprocess.run(["git", "-C", str(root), "cat-file", "-e",
                            f"{sha}^{{commit}}"], capture_output=True)
    if probe.returncode != 0:
        return None, None, (f"сервер назвал вершину {sha[:9]}, но этого "
                            f"объекта в клоне НЕТ — тень origin НЕ ИЗМЕРЕНА "
                            f"(`git fetch` здесь не делается: он сдвинул бы "
                            f"ссылку, на которую в том же прогоне опираются "
                            f"соседние гейты)")
    return sha, f"спрошена у СЕРВЕРА (`ls-remote`): {sha[:9]}", None


def _rel_within(root, abs_path) -> Optional[str]:
    """Путь ОТНОСИТЕЛЬНО дерева доставки, либо ``None`` → ``"a/b.py"``.

    Своя функция, а не :func:`repo_relative_path`: тот якорится на
    ``PROJECT_ROOT``, то есть на ПРОД-дереве, и для файла из одноразового
    дерева ответил бы про чужой корень — ровно класс ADR-796 на шаг ниже.
    Разделитель всегда ``/``: в тень байты кладутся по тому же имени, под
    которым их назвал `git archive`.
    """
    try:
        rel = Path(abs_path).resolve().relative_to(Path(root).resolve())
    except Exception:                                               # noqa: BLE001
        return None
    return str(rel).replace(os.sep, "/")


def origin_python_shadow(root: Path, sha: str, dest: Path) -> tuple:
    """Дерево ТОЛЬКО из `*.py` версии `origin/<branch>` → ``(Path|None, причина)``.

    Почему тень набирается из git, а НЕ копированием рабочего дерева: обе
    стороны сравнения обязаны стоять на одном основании, а рабочее дерево несёт
    ещё и незакоммиченное и недоставляемое. Тогда «до» и «после» отличались бы
    не только моей доставкой, и рост приписывался бы ей ошибочно — в любую из
    двух сторон.

    Берутся только `*.py`, потому что перепись прибора читает только их
    (:func:`python_files`): тащить `data/` значило бы заплатить гигабайтами за
    файлы, которых мера не касается.
    """
    dest.mkdir(parents=True, exist_ok=True)
    try:
        arch = subprocess.run(["git", "-C", str(root), "archive", sha,
                               "--", "*.py"],
                              capture_output=True, timeout=180)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"`git archive {sha[:9]}` не запустился "
                      f"({type(exc).__name__}: {exc})")
    if arch.returncode != 0:
        tail = (arch.stderr or b"").decode("utf-8", "replace").strip()[:200]
        return None, (f"`git archive {sha[:9]}` отказал "
                      f"(код {arch.returncode}: {tail or 'без текста'})")
    try:
        untar = subprocess.run(["tar", "-x", "-C", str(dest)],
                               input=arch.stdout, capture_output=True,
                               timeout=180)
    except Exception as exc:                                        # noqa: BLE001
        return None, f"tar не запустился ({type(exc).__name__}: {exc})"
    if untar.returncode != 0:
        tail = (untar.stderr or b"").decode("utf-8", "replace").strip()[:200]
        return None, f"tar отказал (код {untar.returncode}: {tail})"
    if not any(dest.rglob("*.py")):
        return None, (f"в тени вершины {sha[:9]} не оказалось ни одного `*.py` "
                      f"— мерить нечего; это НЕ «чисто»")
    return dest, None


def _ratchet_verdict(mod, root: Path, baseline: Path) -> tuple:
    """Вердикт храповика о дереве ``root`` → ``(новые_личности, причина)``.

    Зовётся ЕДИНСТВЕННАЯ дверь прибора — его собственный ``main``. Это не
    удобство: правило принятия базы (схема, разделы с НАЗВАННОЙ причиной) живёт
    там, и своя копия тут означала бы второе правило рядом с первым.
    """
    import io as _io
    import contextlib as _ctx

    out, err = _io.StringIO(), _io.StringIO()
    try:
        with _ctx.redirect_stdout(out), _ctx.redirect_stderr(err):
            rc = mod.main(["--root", str(root), "--json",
                           "--baseline", str(baseline)])
    except SystemExit as e:                                         # noqa: PERF203
        return None, f"прибор вышел через SystemExit({e.code}) вместо вердикта"
    except Exception as exc:                                        # noqa: BLE001
        return None, f"прибор упал ({type(exc).__name__}: {exc})"
    try:
        doc = json.loads(out.getvalue())
    except Exception as exc:                                        # noqa: BLE001
        return None, f"вывод прибора не разобран как JSON ({exc})"
    if doc.get("ratchet") is None:
        why = doc.get("unmeasured") or (err.getvalue().strip().splitlines() or
                                        ["причина не напечатана"])[-1]
        return None, f"прибор вердикта храповика не вынес (код {rc}): {why[:220]}"
    return set(doc["ratchet"]["new"]), None


def enforce_delivery_ref_provenance(file_args: list, allow: bool = False,
                                    runner_file: Optional[str] = None,
                                    branch: str = "main") -> list:
    """Доставка не вправе ДОБАВИТЬ зов, читающий ссылку недоказанной свежести.

    Мерка дифференциальная, и это несущая половина: предмет на `origin/main`
    НЕПУСТ (80 личностей замером 26.11), поэтому «дерево расходится с базой»
    ответом о МОЕЙ доставке не является — им отвечает только разница между
    тенью `origin/<branch>` ДО и той же тенью с уезжающими байтами.

    Исходы различимы (инв. #17): НЕ РАСТИТ · РАСТИТ (отказ, с личностями зовов) ·
    СУДИТЬ НЕЧЕГО (`off_surface`: `*.py` в наборе ЕСТЬ, но прибор их не читает
    ПО ПОСТРОЕНИЮ — тень не бралась вовсе, ADR-1340) ·
    ДАВНИЙ ДОЛГ (предмет непуст и до доставки — называется, доставку НЕ держит,
    иначе отказ запер бы чужую починку из-за чужого долга) · НЕ ИЗМЕРЕНО с
    названной причиной. Последний доставку НЕ останавливает, и это НАЗВАННЫЙ
    выбор, тот же, что у десятой и одиннадцатой двери: сбой git или нечитаемая
    база остановили бы доставку КОДА, ничего не измерив, а класс при этом
    по-прежнему краснит `main` живым сторожем. Молчанием это не является —
    причина печатается строкой.
    """
    import shutil as _shutil
    import tempfile as _tmp

    _REF_PROVENANCE_VERDICTS.clear()
    _REF_PROVENANCE_GATE["called"] = True

    # Судятся только `*.py`: перепись прибора читает их и ничего больше, поэтому
    # файл другого рода изменить вердикт НЕ МОЖЕТ. Это не экономия, а граница
    # предмета — и она же короткое замыкание для набора без кода.
    delivered_py = []
    for fa in file_args:
        key = _delivery_abs(fa)
        if key.replace(os.sep, "/").endswith(".py"):
            delivered_py.append(key)
    if not delivered_py:
        print(f"  {delivery_ref_provenance_summary()}")
        return list(_REF_PROVENANCE_VERDICTS)

    def _unmeasured(reason):
        _REF_PROVENANCE_VERDICTS.append({"state": "unmeasured",
                                         "reason": reason})
        print(f"  {delivery_ref_provenance_summary()}")
        print(f"    НЕ ИЗМЕРЕНО   {reason}")
        return list(_REF_PROVENANCE_VERDICTS)

    mod, parser_why = _provenance_prober(runner_file)
    if mod is None:
        return _unmeasured(parser_why)

    root, root_why = _delivery_repo_root(file_args)
    if root is None:
        return _unmeasured(root_why)

    # ── «а судить-то есть что?» — вопрос ОТДЕЛЬНЫЙ и задаётся ДО вершины ─────
    # Прибор читает НЕ все `*.py`: `/tests/`, `/test_`, `node_modules` и прочее
    # он пропускает ПО ПОСТРОЕНИЮ. Уезжающий файл вне его поверхности вердикт
    # изменить НЕ МОЖЕТ, поэтому две переписи по 2756 файлов за него — цена,
    # которую набор не объясняет (замер #1524: переписи суть 92,8 % цены двери,
    # извлечения — 7,2 %).
    #
    # Правило поверхности СПРАШИВАЕТСЯ У ПРИБОРА (`on_surface`), своей копии
    # здесь нет НИ ОДНОЙ: вторая копия означала бы, что гейт пропускает мимо
    # себя ровно те пути, из-за которых он написан.
    #
    # ⚠️ «ГОДНЫЙ ЛИ ПРИБОР» СПРАШИВАЕТСЯ РОВНО ОДИН РАЗ — в
    # :func:`_provenance_prober`, где `on_surface` стои́т в перечне обязательных
    # дверей рядом с `main` и `census`. Своей проверки `callable` здесь НЕТ
    # НАМЕРЕННО, и это находка пробы приёмки #1524: такая проверка ловила
    # `mod is None` ВТОРОЙ сетью и докладывала «у прибора нет одной двери» там,
    # где прибора не было ВОВСЕ — два разных состояния под одной причиной. Две
    # сети на одно утверждение означают ещё и то, что мутация любой из них
    # выживает (урок «избыточный гейт СНИМАЮТ»).
    rels, on_surface_keys = {}, []
    for key in delivered_py:
        rel = _rel_within(root, key)
        if rel is None:
            return _unmeasured(
                f"путь {_display_path(key)} не лежит внутри дерева {root} — "
                f"куда его положить в тени origin, НЕ ИЗМЕРЕНО")
        rels[key] = rel
        try:
            if mod.on_surface(rel):
                on_surface_keys.append(key)
        except Exception as exc:                                # noqa: BLE001
            # ⚠️ ОТКАЗ ПРИБОРА и НАШ СОБСТВЕННЫЙ дефект — РАЗНЫЕ вещи, и
            # склеить их тут особенно легко. Проба приёмки #1524 поймала
            # именно это: со снятой проверкой `rel is None` сюда приходил
            # `None`, дверь падала, и `except` одевал НАШУ поломку в «прибор
            # отказал, поверхность НЕ ИЗМЕРЕНА» — то есть второй сетью прятал
            # снятие первой. Путь не-строка ⇒ поднимаем ГРОМКО: это не третий
            # исход, а отказ, и он обязан дойти до читателя как отказ.
            if not isinstance(rel, str):
                raise
            return _unmeasured(
                f"дверь `on_surface` прибора отказала на {rel!r} "
                f"({type(exc).__name__}: {exc}) — поверхность НЕ ИЗМЕРЕНА")

    if not on_surface_keys:
        _REF_PROVENANCE_VERDICTS.append({
            "state": "off_surface", "files": len(delivered_py),
            "rels": sorted(rels.values())})
        print(f"  {delivery_ref_provenance_summary()}")
        print(f"    СУДИТЬ НЕЧЕГО  ни один из {len(delivered_py)} уезжающих "
              f"`*.py` не на поверхности прибора "
              f"({PROVENANCE_PROBER_REL}::on_surface) — вердикт изменить они "
              f"не могут, и две переписи за них были бы ценой без вопроса")
        return list(_REF_PROVENANCE_VERDICTS)

    sha, sha_whence, sha_why = origin_tip_sha(root, branch)
    if sha is None:
        return _unmeasured(sha_why)

    work = Path(_tmp.mkdtemp(prefix="refprov1112_"))
    try:
        base_path, whence, base_why = provenance_baseline_after_delivery(
            file_args, branch=branch, dest=work / "baseline.json", sha=sha)
        if base_path is None:
            return _unmeasured(base_why)

        # Тень извлекается РОВНО ОДИН РАЗ, и обе стороны снимаются с неё же:
        # сначала вердикт ЧИСТОЙ тени, затем на неё накладываются уезжающие
        # байты и снимается второй. Вторая `git archive`+`tar` была ценой без
        # вопроса — тот же sha даёт те же байты.
        #
        # ⚠️ Почему НЕ копией дерева (как читался долг G1291 п. 10): замер #1524
        # на 6091 файле говорит ПРОТИВ копии — `cp -al` 1,42 с против 1,04 с у
        # переизвлечения (по 3 пробы), а `shutil.copytree` добавил бы ~2756
        # ЧТЕНИЙ, то есть ухудшил бы РОВНО ту ось, ради которой долг назван.
        #
        # ⚠️ Между наложением и `finally` тень держит байты, которых никто не
        # писал (класс § «ОКНО МУТАЦИОННОГО ПРИБОРА»). Это приемлемо здесь и
        # только здесь: тень — приватный `mkdtemp`, деревом доставки она не
        # является ни на одном пути, прочитать её может лишь этот гейт, и
        # снимается она в `finally` целиком.
        shadow, why = origin_python_shadow(root, sha, work / "shadow")
        if shadow is None:
            return _unmeasured(why)

        # ⚠️ ОБЕ стороны снимаются ПОД ОДНИМ снимком разбора (ADR-1359).
        # Замер 29.12 ПРЕЖДЕ правки: перепись 16,26 с, из них `ast.parse`
        # **9,02 с** (55 %) и чтение 0,40 с (2,5 %) — а дверь зовёт перепись
        # ДВАЖДЫ, и между зовами меняются РОВНО уезжающие файлы. Снимок
        # годность записи спрашивает У ДИСКА (`os.stat`), а не у нас: «забыл
        # объявить» было бы fail-OPEN — «долг не вырос» на непрочитанных
        # байтах. Своего снимка здесь НЕТ НИ ОДНОЙ строки, дверь ОДНА и живёт
        # у прибора (`scan_cache`), как и всё правило разбора.
        with mod.scan_cache() as scans:
            new_before, why = _ratchet_verdict(mod, shadow, base_path)
            if new_before is None:
                return _unmeasured(f"сторона «до доставки»: {why}")

        # Уезжающие байты кладутся в тень ЕДИНСТВЕННОЙ дверью к ним: своё чтение
        # с диска вернуло бы предмет ADR-774 на новом месте — гейт судил бы одни
        # байты, а уехали бы другие. Порядок «сначала вердикт чистой тени, потом
        # наложение» НЕСУЩИЙ: переставь их — и обе стороны снялись бы с одного
        # состояния, то есть дифференциал схлопнулся бы в вечное «не растит».
            placed = []
            for key in delivered_py:
                dst = shadow / rels[key]
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(read_delivery_bytes(key))
                placed.append(rels[key])

            new_after, why = _ratchet_verdict(mod, shadow, base_path)
            if new_after is None:
                return _unmeasured(f"сторона «после доставки»: {why}")
            scan_note = scans.summary()
    finally:
        _shutil.rmtree(work, ignore_errors=True)

    grown = sorted(new_after - new_before)
    debt = sorted(new_before)
    for key in grown:
        _REF_PROVENANCE_VERDICTS.append({"state": "grown", "identity": key,
                                         "whence": whence})
    if not grown:
        _REF_PROVENANCE_VERDICTS.append({
            "state": "debt" if debt else "clean", "debt": len(debt),
            "whence": whence, "files": len(placed)})

    print(f"  {delivery_ref_provenance_summary()}")
    print(f"    вершина origin {sha_whence}; база храповика: {whence}; "
          f"уезжающих `*.py` {len(placed)}")
    print(f"    {scan_note}")
    for key in grown:
        print(f"    РАСТИТ ДОЛГ   {key}")
    if debt:
        print(f"    ДАВНИЙ ДОЛГ   {len(debt)} личност(ь/и) читают ссылку "
              f"недоказанной свежести и ДО этой доставки — долг не её, "
              f"отказа по нему нет")

    if grown and allow:
        print("    ⚠️  --allow-ungated-ref-read: доставка растит долг "
              "непроверенных чтений, это НАЗВАНО, но доставку не остановит")
        return list(_REF_PROVENANCE_VERDICTS)
    if grown:
        raise DeliveryGrowsUngatedRefReads(
            f"доставка ДОБАВЛЯЕТ {len(grown)} зов(ов), читающих "
            f"`origin/{branch}` без доказанной свежести: " + "; ".join(grown)
            + f".\nМерено дифференциально: тень вершины {sha[:9]} только из "
              f"`*.py` против той же тени с уезжающими байтами; вершина "
              f"{sha_whence}; база храповика — {whence}.\n"
              f"Соседи молчат ВЕРНО: пин байтов отвечает «байты не "
              f"подменились», гейт разбора — «файл компилируется», колонка "
              f"реестра спрашивает `docs/decisions/INDEX.md`, строка доски — "
              f"трекер, перепись — пакет аналитики. Ни один не знает о "
              f"свежести ссылки.\n"
              f"ЗАМЕР, из-за которого дверь появилась: база заморожена "
              f"2026-09-22, а предмет на `origin/main` к 26.11 вырос с 50 "
              f"личностей до 80 (неразобранных 6 → 18) — и сторож краснит "
              f"`main` четырьмя именами с 17.11, потому что на непустом "
              f"предмете его вердикт БИНАРЕН и нового зова от прежних тридцати "
              f"не отличает.\n"
              f"Что делать: либо доказать свежесть (освежить ссылку и ГЕЙТИТЬ "
              f"код возврата обновителя на пути зова — отказ обязан путь "
              f"ПРЕКРАЩАТЬ), либо спросить sha у того же ответа сервера, "
              f"который доставка уже получила. Личность могла и ПЕРЕЕХАТЬ "
              f"(переименование функции, выделение обёртки) — тогда это не "
              f"рост, и то же число уйдёт из базы; проверить одним зовом: "
              f"`python3 {PROVENANCE_PROBER_REL} --root <дерево> --baseline "
              f"{PROVENANCE_BASELINE_REL}`.\n"
              f"Осознанный обход — `--allow-ungated-ref-read` "
              f"(`SPA_PUSH_ALLOW_UNGATED_REF_READ=1`).")
    return list(_REF_PROVENANCE_VERDICTS)


def delivery_ref_provenance_summary() -> str:
    """Одна строка итога по тринадцатой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и `*.py` в наборе не было».
    Склеить их — тот же дефект, что склеить «не измерено» со «сверено».

    ⚠️ И `off_surface` — ТРЕТЬЕ «судить нечего», а не четвёртое «чисто»:
    `*.py` в наборе ЕСТЬ, но прибор их не читает ПО ПОСТРОЕНИЮ. Слей его с
    «долг не вырос» — и строка утверждала бы, что дверь что-то измерила, тогда
    как она не открывала тени вовсе.
    """
    if not _REF_PROVENANCE_VERDICTS:
        if _REF_PROVENANCE_GATE["called"]:
            return ("свежесть ссылки: `*.py` в наборе нет — судить нечего "
                    "(перепись прибора читает только их)")
        return "свежесть ссылки: гейт не зван НИ РАЗУ"
    grown = [v for v in _REF_PROVENANCE_VERDICTS if v["state"] == "grown"]
    if grown:
        return (f"свежесть ссылки: доставка РАСТИТ долг на {len(grown)} "
                f"зов(ов) — сторож покраснеет на `main`")
    unmeasured = [v for v in _REF_PROVENANCE_VERDICTS
                  if v["state"] == "unmeasured"]
    if unmeasured:
        return (f"свежесть ссылки: НЕ ИЗМЕРЕНО ({len(unmeasured)} причин(а)) — "
                f"доставку не держит, но и «чисто» это не значит")
    off = [v for v in _REF_PROVENANCE_VERDICTS if v["state"] == "off_surface"]
    if off:
        return (f"свежесть ссылки: судить нечего — все {off[0]['files']} "
                f"уезжающих `*.py` вне поверхности прибора (тень не бралась)")
    debt = [v for v in _REF_PROVENANCE_VERDICTS if v["state"] == "debt"]
    if debt:
        return (f"свежесть ссылки: долг НЕ ВЫРОС (давних зовов "
                f"{debt[0]['debt']}, они не этой доставки)")
    return "свежесть ссылки: долг не вырос, и давнего долга нет"


# ══════════════════════════════════════════════════════════════════════════════
# ЧЕТЫРНАДЦАТАЯ ДВЕРЬ СЕМЕЙСТВА (ADR-1126) — ПРЕТЕНЗИЯ О ПРОГОНЕ CI БЕЗ СВОЕЙ
# ЛИЧНОСТИ. Тринадцать дверей выше спрашивают уезжающие БАЙТЫ: тот ли это код,
# то ли дерево, компилируется ли он, называет ли его индекс. Четырнадцатая
# спрашивает уезжающий ТЕКСТ: претензия «CI RED 140 имён» без номера прогона
# перемерить НЕЧЕМ, и следующий цикл чинит то, чего нет.
#
# ЗАМЕР, из-за которого дверь появилась (ADR-1124/1125, циклы #1270/#1271):
# аудит доложил владельцу «RED 140 имён, худший — f-string SyntaxError ×26»,
# тогда как канонический читатель на том же дне даёт **84**, а причина худшего
# файла — `Timeout from pytest-timeout` в `setUpModule`; класс f-string измерен
# в НОЛЬ. Население класса у всех четырёх носителей: трекер 0 из 133 · журналы
# **5 из 429** · announce 9 из 69 · утренняя сводка НЕ ИЗМЕРЕНА (своего текста
# на диск не кладёт). Для аудита 90 % форма претензии переписана у ПРОИЗВОДИТЕЛЯ
# (ADR-1124), а для ЖУРНАЛЬНОЙ записи цикла — нет: правило то же, и его не
# исполнял никто. Прозой оно стояло три заказа подряд.
#
# ПОЧЕМУ СОСЕДИ МОЛЧАТ, И КАЖДЫЙ — ВЕРНО:
#   · слепок байтов (ADR-774) «сверено» — он отвечает «байты не подменились», а
#     не «претензия называет свой прогон»: сверил безличную претензию с нею же;
#   · гейт разбора (ADR-886) молчит ВЕРНО — `*.md` не объявлял себя Python;
#   · колонка реестра (ADR-889) спрашивает `docs/decisions/INDEX.md`;
#   · строка доски (ADR-1060) спрашивает присутствие карточки в индексе, а не
#     содержание её текста;
#   · перепись (ADR-1073) спрашивает пакет аналитики;
#   · свежесть ссылки (ADR-1112) судит только `*.py`.
CI_CLAIM_IDENTITY_EXIT = 21

#: Прибор ADR-1124/1125 — ЕДИНСТВЕННАЯ дверь разбора претензии. Своей копии
#: здесь нет и быть не может: правило «что есть претензия» непростое (маркер,
#: граница сегмента по `;`, ось цитаты markdown с вставкой кода, оградой и
#: блок-цитатой, отличение ДЛИТЕЛЬНОСТИ красноты от СЧЁТА упавших), и вторая
#: копия означала бы, что гейт пускает через себя ровно те претензии, из-за
#: которых понадобился. Первая редакция ADR-1125 уже поймала этот класс на
#: самой себе: свой обход у announce-лога дал ЛОЖНЫЙ ноль рядом с 61 и 22.
CI_CLAIM_PROBER_REL = "spa_core/monitoring/ci_claim_provenance.py"

_CI_CLAIM_VERDICTS: list = []
_CI_CLAIM_GATE: dict = {"called": False}


class DeliveryGrowsUnfalsifiableCiClaims(RuntimeError):
    """Доставка добавляет претензию о прогоне CI, не называющую свой прогон."""


def _ci_claim_prober(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННЫЕ двери прибора ADR-1125 → ``(модуль, причина)``.

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI (ADR-796), как у соседей: судья и
    его инструмент приходят из одного дерева, иначе «что уедет» и «чем мерено»
    разошлись бы молча. Ввоз — по ПУТИ, а не `import spa_core…`: модуль
    прод-дерева оказался бы в `sys.modules` раньше, и дверь судила бы чужими
    байтами.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / CI_CLAIM_PROBER_REL
    try:
        spec = _ilu.spec_from_file_location("_ci_claim_for_delivery_gate", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"{path} не ввезён ({type(exc).__name__}: {exc}) — "
                      f"перемеряемость уезжающих претензий НЕ ИЗМЕРЕНА")
    for door in ("markdown_records", "carrier_census", "CARRIER_PATHS",
                 "FINDING_KINDS", "QUOTATION_UNDECIDED"):
        if not hasattr(mod, door):
            return None, (f"{path} не несёт двери `{door}` — единственной двери "
                          f"разбора нет, свою здесь заводить ЗАПРЕЩЕНО")
    return mod, None


def ci_claim_carrier_of(mod, rel: str) -> Optional[str]:
    """Носитель, которому принадлежит путь ``rel``, либо ``None``.

    Перечень носителей берётся у ПРИБОРА (``CARRIER_PATHS``), а не литералом
    здесь. Причина та же, что у разбора: добавь прибор пятый markdown-носитель —
    и дверь обязана начать судить его САМА, без правки пушера. Свой литерал
    означал бы, что гейт охраняет не то население, которое меряет сторож.
    """
    import fnmatch as _fn

    norm = (rel or "").replace(os.sep, "/")
    for carrier, spec in (mod.CARRIER_PATHS or {}).items():
        try:
            folder, mask = spec
        except Exception:                                           # noqa: BLE001
            continue
        folder = folder.rstrip("/") + "/"
        if not norm.startswith(folder):
            continue
        tail = norm[len(folder):]
        # Подкаталог НЕ входит: прибор перечисляет носителя `base.glob(mask)`,
        # то есть НЕ рекурсивно, и это ЗАМЕР его охвата, а не описка (та же
        # граница, что `glob` против `rglob` у храповика ADR-897). Разойдись
        # дверь с прибором — она судила бы файл, которого сторож не читает, и
        # «что мерено» с «что охраняется» расползлись бы молча. `fnmatch` сам
        # этого не различает: его `*` накрывает и `/`.
        if "/" in tail:
            continue
        if _fn.fnmatch(tail, mask):
            return carrier
    return None


def _ci_claims_of_text(mod, carrier: str, text: str) -> tuple:
    """Претензии ОДНОГО текста → ``(предмет, не_разобрано, причина)``.

    Оба списка — личности, а НЕ номера строк: номер съезжает от любой вставки
    выше, и дверь, опознающая претензию по строке, объявила бы ростом сдвиг
    чужого абзаца. Личность — сам сегмент претензии, схлопнутый по пробелам;
    повторы считаются МНОЖЕСТВОМ С КРАТНОСТЬЮ, иначе вторая такая же претензия
    уехала бы бесплатно.

    ``предмет`` — находки прибора (его ``FINDING_KINDS``, не мой литерал).
    ``не_разобрано`` — претензии, у которых ось цитаты НЕ ОТВЕТИЛА: это ВЕРХНИЙ
    край вилки, и в отказ он не идёт (инв. #17), но и в ноль не схлопывается.
    """
    try:
        records = mod.markdown_records(text)
    except Exception as exc:                                        # noqa: BLE001
        return None, None, f"разбор текста упал ({type(exc).__name__}: {exc})"
    try:
        doc = mod.carrier_census(carrier, records=records, markup=True, files=1)
    except Exception as exc:                                        # noqa: BLE001
        return None, None, f"перепись носителя упала ({type(exc).__name__}: {exc})"

    def _identity(row):
        return " ".join((row.get("segment") or "").split())

    subject = [_identity(c) for c in (doc.get("findings") or [])]
    undecided = [_identity(c) for c in (doc.get("claims") or [])
                 if c.get("kind") == mod.QUOTATION_UNDECIDED]
    return subject, undecided, ""


def _tip_blob_texts(root, sha: str, rels: list, sha_whence: str = "") -> dict:
    """Текст МНОГИХ путей в вершине origin → ``{путь: (текст|None, причина)}``.

    Своего чтения git у этой двери НЕТ ни одной строки: она спрашивает
    :func:`cards_on_origin`, то есть ЕДИНСТВЕННУЮ пакетную дверь ADR-1333, и
    добавляет к её ответу РОВНО одно — декодирование в текст. Так — потому что
    вторая копия чтения означала бы ДВА правила на одно утверждение, и правка
    одного из них делала бы меру внутренне противоречивой МОЛЧА (урок мутации
    #1511, ADR-1330 п. 4).

    **Почему пакетом, а не страницей за зов (ADR-1335).** Предшественница этой
    двери спрашивала КАЖДУЮ страницу ДВУМЯ подпроцессами — `ls-tree` про
    существование и `cat-file blob` про содержимое, — и замер прибора
    `scripts/origin_tip_read_census.py` на `origin/main` `c03d1f135` назвал её
    худшей в семье дверей доставки: **56 порождений на 28 страниц = 2,00 на
    страницу**, единственная дверь с ДВОЙНОЙ ценой. Цена эта не врала, она
    была медленной — и ровно такую цену 21-я дверь уже перестала платить
    (ADR-1333), а пакетная дверь к тому дню существовала и ждала читателя.

    **Три исхода остаются различимы** (инв. #17) и приходят от соседа
    неизменными: путь ЕСТЬ и прочитан · пути в вершине НЕТ (``""`` с пустой
    причиной — файл НОВЫЙ, и это ЗАМЕР, а не сбой) · НЕ ПРОЧИТАН (``None`` с
    названной причиной). Склей последние два — и давний долг чужой страницы
    прочёлся бы как рост МОЕЙ доставки, то есть отказ пришёл бы на ВЕРНОМ
    состоянии.

    Декодирование — БЕЗ подстановки символов: `errors="replace"` дал бы разбор
    КАЛЕКИ, а вердикт о нём читался бы как вердикт о странице.
    """
    out = {}
    for rel, (raw, _whence, why) in cards_on_origin(list(rels), root, sha,
                                                    sha_whence).items():
        if raw is None:
            out[rel] = (None, why or (f"версия `{rel}` в вершине {sha[:9]} НЕ "
                                      f"ПРОЧИТАНА — сторона «до доставки» НЕ "
                                      f"ИЗМЕРЕНА"))
            continue
        if raw == b"":
            # Пути в вершине НЕТ — файл НОВЫЙ. Претензий «до» ноль, и это
            # ЗАМЕР, а не отсутствие замера: вопрос задан и ответ получен.
            out[rel] = ("", "")
            continue
        try:
            out[rel] = (raw.decode("utf-8"), "")
        except UnicodeDecodeError as exc:
            out[rel] = (None, (f"версия `{rel}` в вершине {sha[:9]} не "
                               f"декодируется ({exc}) — сторона «до доставки» "
                               f"НЕ ИЗМЕРЕНА"))
    return out


def _tip_blob_text(root, sha: str, rel: str) -> tuple:
    """Текст ОДНОГО пути в вершине origin → ``(текст|None, причина)``.

    Реализации своей НЕТ ни одной строки — спрашивает :func:`_tip_blob_texts`
    об одном пути, ровно как :func:`card_on_origin` спрашивает
    :func:`cards_on_origin`. Сторона «до доставки» берётся ИЗ GIT, а не с
    диска: рабочее дерево несёт ещё и незакоммиченное и недоставляемое, и
    тогда «до» с «после» отличались бы не только моей доставкой (урок
    ADR-1112 п. 3).
    """
    return _tip_blob_texts(root, sha, [rel])[rel]


def enforce_delivery_ci_claim_identity(file_args: list, allow: bool = False,
                                       runner_file: Optional[str] = None,
                                       branch: str = "main") -> list:
    """Доставка не вправе ДОБАВИТЬ претензию о CI, не называющую свой прогон.

    Мерка ДИФФЕРЕНЦИАЛЬНАЯ, и это несущая половина. Предмет на `origin/main`
    НЕПУСТ (журналы 5 из 429 замером 27.11), поэтому порог «претензий без
    личности быть не должно» запер бы доставку чужого долга — краснота на
    ВЕРНОМ состоянии, ровно урок ADR-1073. Судится разница: версия файла в
    вершине `origin/<branch>` против уезжающих байтов того же пути.

    Исходы различимы (инв. #17): НЕ РАСТИТ · РАСТИТ (отказ, с текстом
    претензии) · ДАВНИЙ ДОЛГ (предмет непуст и до доставки — называется,
    доставку НЕ держит) · НЕ ИЗМЕРЕНО с названной причиной. Последний доставку
    НЕ останавливает, и это НАЗВАННЫЙ выбор, тот же, что у десятой,
    одиннадцатой и тринадцатой двери: сбой git остановил бы доставку КОДА,
    ничего не измерив, а причина при этом ПЕЧАТАЕТСЯ строкой.

    Отдельным числом идёт РОСТ «оси цитаты НЕ ОТВЕТИЛА»: такая претензия в
    отказ не идёт (о ней не известно, цитата она или нет), но и нулём не
    считается — иначе разметка стала бы дорогой мимо двери.
    """
    from collections import Counter

    _CI_CLAIM_VERDICTS.clear()
    _CI_CLAIM_GATE["called"] = True

    def _say():
        print(f"  {delivery_ci_claim_summary()}")

    def _unmeasured(reason):
        _CI_CLAIM_VERDICTS.append({"state": "unmeasured", "reason": reason})
        _say()
        print(f"    НЕ ИЗМЕРЕНО   {reason}")
        return list(_CI_CLAIM_VERDICTS)

    mod, parser_why = _ci_claim_prober(runner_file)
    if mod is None:
        return _unmeasured(parser_why)

    root, root_why = _delivery_repo_root(file_args)

    # Поверхность: уезжающие файлы, принадлежащие markdown-носителям ПРИБОРА.
    # Набор без них — короткое замыкание: файл другого рода изменить вердикт НЕ
    # МОЖЕТ, и это граница предмета, а не экономия.
    surface = []
    for fa in file_args:
        key = _delivery_abs(fa)
        rel = _rel_within(root, key) if root is not None else None
        if rel is None:
            rel = _display_path(key).replace(os.sep, "/")
        carrier = ci_claim_carrier_of(mod, rel)
        if carrier is not None:
            surface.append((key, rel, carrier))
    if not surface:
        _say()
        return list(_CI_CLAIM_VERDICTS)

    if root is None:
        return _unmeasured(root_why)

    sha, sha_whence, sha_why = origin_tip_sha(root, branch)
    if sha is None:
        return _unmeasured(sha_why)

    # Вершина читается ОДНИМ зовом на ВЕСЬ набор, а не страницей за зов
    # (ADR-1335): замер прибора `scripts/origin_tip_read_census.py` назвал эту
    # дверь худшей в семье — 2,00 порождения на страницу. Чтение стои́т ВЫШЕ
    # цикла намеренно: внутри цикла пакетная дверь спрашивалась бы об одном
    # пути за раз, то есть пакет выродился бы обратно в страницу за зов.
    before_by_rel = _tip_blob_texts(root, sha, [rel for _k, rel, _c in surface],
                                    sha_whence)

    grown: list = []
    grown_undecided: list = []
    debt = 0
    judged = 0
    for key, rel, carrier in surface:
        before_text, why = before_by_rel[rel]
        if before_text is None:
            _CI_CLAIM_VERDICTS.append({"state": "unmeasured", "reason": why,
                                       "path": rel})
            continue
        try:
            after_text = read_delivery_bytes(key).decode("utf-8")
        except UnicodeDecodeError as exc:
            _CI_CLAIM_VERDICTS.append({
                "state": "unmeasured", "path": rel,
                "reason": (f"уезжающие байты `{rel}` не декодируются как "
                           f"UTF-8 ({exc}) — претензии НЕ ИЗМЕРЕНЫ")})
            continue
        except OSError as exc:
            _CI_CLAIM_VERDICTS.append({
                "state": "unmeasured", "path": rel,
                "reason": (f"байты `{rel}` не прочитаны "
                           f"({type(exc).__name__}: {exc})")})
            continue

        before, before_undecided, why = _ci_claims_of_text(mod, carrier,
                                                           before_text)
        if before is None:
            _CI_CLAIM_VERDICTS.append({
                "state": "unmeasured", "path": rel,
                "reason": f"сторона «до доставки» ({rel}): {why}"})
            continue
        after, after_undecided, why = _ci_claims_of_text(mod, carrier,
                                                        after_text)
        if after is None:
            _CI_CLAIM_VERDICTS.append({
                "state": "unmeasured", "path": rel,
                "reason": f"сторона «после доставки» ({rel}): {why}"})
            continue

        judged += 1
        debt += len(before)
        # Множество с КРАТНОСТЬЮ: вторая копия той же претензии есть второй
        # член класса, а не повтор уже известного.
        for ident in sorted((Counter(after) - Counter(before)).elements()):
            grown.append({"path": rel, "carrier": carrier, "claim": ident})
        for ident in sorted((Counter(after_undecided)
                             - Counter(before_undecided)).elements()):
            grown_undecided.append({"path": rel, "carrier": carrier,
                                    "claim": ident})

    for row in grown:
        _CI_CLAIM_VERDICTS.append({"state": "grown", **row})
    for row in grown_undecided:
        _CI_CLAIM_VERDICTS.append({"state": "grown_undecided", **row})
    if not grown and judged:
        _CI_CLAIM_VERDICTS.append({
            "state": "debt" if debt else "clean", "debt": debt,
            "files": judged, "whence": sha_whence})
    # `judged == 0` ⇒ строки «чисто» НЕТ, и это дефект, найденный собственной
    # сценой уже ПОСЛЕ первого мутационного прогона: при нечитаемых байтах
    # вердикты выходили `['unmeasured', 'clean']`, то есть «сверено» стояло
    # рядом с «не измерено» на одном и том же файле. «Чисто» означает
    # «измерено и роста нет»; без единого суждённого файла его говорить нельзя
    # (инв. #17). Ответом в этом случае служат сами строки `unmeasured`.

    _say()
    print(f"    вершина origin {sha_whence}; уезжающих файлов носителей "
          f"{len(surface)}, из них СУЖДЕНО {judged}")
    for row in grown:
        print(f"    РАСТИТ   {row['path']}: {row['claim'][:150]}")
    for row in grown_undecided:
        print(f"    НЕ ИЗМЕРЕНО (ось цитаты не ответила)   {row['path']}: "
              f"{row['claim'][:120]}")
    if debt:
        print(f"    ДАВНИЙ ДОЛГ   {debt} претензи(я/и) без своего прогона "
              f"лежат в этих файлах и ДО доставки — долг не её, отказа по "
              f"нему нет")

    if grown and allow:
        print("    ⚠️  --allow-unfalsifiable-ci-claim: доставка добавляет "
              "претензию без своего прогона, это НАЗВАНО, но доставку не "
              "остановит")
        return list(_CI_CLAIM_VERDICTS)
    if grown:
        shown = "; ".join(f"{r['path']}: {r['claim'][:180]}" for r in grown[:4])
        raise DeliveryGrowsUnfalsifiableCiClaims(
            f"доставка ДОБАВЛЯЕТ {len(grown)} претензи(ю/и) о прогоне CI, не "
            f"называющ(ую/их) свой прогон: {shown}"
            + (f" … и ещё {len(grown) - 4}" if len(grown) > 4 else "")
            + f".\nМерено дифференциально: версия пути в вершине {sha[:9]} "
              f"против уезжающих байтов того же пути; вершина {sha_whence}. "
              f"Личность — САМ сегмент претензии, а не номер строки: сдвиг "
              f"чужого абзаца ростом не является.\n"
              f"Соседи молчат ВЕРНО: пин байтов отвечает «байты не "
              f"подменились» (он сверил безличную претензию с нею же), гейт "
              f"разбора — `*.md` не объявлял себя Python, колонка реестра "
              f"спрашивает `docs/decisions/INDEX.md`, строка доски — "
              f"присутствие карточки в индексе, перепись — пакет аналитики, "
              f"свежесть ссылки — только `*.py`.\n"
              f"ЗАМЕР, из-за которого дверь появилась: аудит доложил владельцу "
              f"«RED 140 имён, худший — f-string SyntaxError ×26», а "
              f"канонический читатель на том же дне даёт 84, и причина худшего "
              f"файла — таймаут в `setUpModule`; класс f-string измерен в НОЛЬ "
              f"(ADR-1124). Население у носителей: журналы 5 из 429, трекер 0 "
              f"из 133, announce 9 из 69 (ADR-1125).\n"
              f"Что делать: назвать прогон В СВОЁМ сегменте претензии "
              f"(10…12 знаков), а число и род взять у "
              f"`scripts/ci_control_verdict.py`. Прогон не заказывался ⇒ так и "
              f"написать («вердикт CI НЕ ИЗМЕРЕН»), без числа: число без "
              f"прогона и есть предмет этой двери. Перемерить свой текст "
              f"одним зовом: `python3 -m spa_core.monitoring.ci_claim_provenance "
              f"--carrier-root <дерево>`.\n"
              f"Осознанный обход — `--allow-unfalsifiable-ci-claim` "
              f"(`SPA_PUSH_ALLOW_UNFALSIFIABLE_CI_CLAIM=1`).")
    return list(_CI_CLAIM_VERDICTS)


def delivery_ci_claim_summary() -> str:
    """Одна строка итога по четырнадцатой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и файлов носителей в наборе не
    было». Склеить их — тот же дефект, что склеить «не измерено» со «сверено».
    """
    if not _CI_CLAIM_VERDICTS:
        if _CI_CLAIM_GATE["called"]:
            return ("личность претензии о CI: файлов носителей в наборе нет — "
                    "судить нечего")
        return "личность претензии о CI: гейт не зван НИ РАЗУ"
    grown = [v for v in _CI_CLAIM_VERDICTS if v["state"] == "grown"]
    if grown:
        return (f"личность претензии о CI: доставка ДОБАВЛЯЕТ {len(grown)} "
                f"претензи(ю/и) без своего прогона — перемерить их нечем")
    unmeasured = [v for v in _CI_CLAIM_VERDICTS if v["state"] == "unmeasured"]
    undecided = [v for v in _CI_CLAIM_VERDICTS
                 if v["state"] == "grown_undecided"]
    if unmeasured or undecided:
        return (f"личность претензии о CI: НЕ ИЗМЕРЕНО "
                f"({len(unmeasured)} причин(а), ось цитаты молчит у "
                f"{len(undecided)}) — доставку не держит, но и «чисто» это не "
                f"значит")
    debt = [v for v in _CI_CLAIM_VERDICTS if v["state"] == "debt"]
    if debt:
        return (f"личность претензии о CI: НЕ РАСТИТ (давних претензий без "
                f"прогона {debt[0]['debt']}, они не этой доставки)")
    return "личность претензии о CI: не растит, и давнего долга нет"


# ══════════════════════════════════════════════════════════════════════════════
# ПЯТНАДЦАТАЯ ДВЕРЬ СЕМЕЙСТВА (ADR-1220) — ДВОЙНИК ЗАГОЛОВКА В ТЕТРАДИ.
# Четырнадцать дверей выше спрашивают: тот ли это код · то ли дерево ·
# компилируется ли он · у ЧЬЕГО интерпретатора · называет ли его индекс,
# перепись, колонка реестра, строка доски · доказана ли свежесть ссылки ·
# называет ли претензия свой прогон. Пятнадцатая спрашивает про уезжающий
# ТЕКСТ ТЕТРАДИ иное: ОДНОЗНАЧЕН ли живой заказ, который следующий цикл найдёт
# в ней `grep`-ом.
#
# ЗАМЕР, из-за которого дверь появилась (цикл #1385, чистый `origin/main`
# `94a7f7156`, карточка приказа не тронута ни байтом): заголовков объявленной
# формы `### Заказ G<номер> (следующему циклу)` — ПЯТЬ, РАЗНЫХ номеров — ЧЕТЫРЕ,
# и под `### Заказ G1175 (следующему циклу)` лежат ДВА РАЗНЫХ тела (112 и 87
# строк, md5 `23c25a7a…` против `3ff18f59…`). Внёс двойника `da168ed48` (цикл
# #1384), у его предшественника `3d70150e8` двойников НОЛЬ. Заказ при этом сам
# велит следующему циклу «ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ
# ЕГО», и этот вопрос стал неразрешимым: ответ зависит от того, какое вхождение
# читатель возьмёт первым.
#
# СЧЁТ ЗАГОЛОВКОВ НА ЭТОТ ВОПРОС НЕ ОТВЕЧАЕТ, и это ИЗМЕРЕНО: 5 до правки и 5
# после. Тот же пуш превратил заголовок `G1174` в заглушку (`— В АРХИВЕ`,
# объявленной формы она не держит) и добавил ВТОРОЙ `G1175` — итог совпал,
# `5 = 5`. Сверка МНОЖЕСТВАМИ слепа к двойнику ПО ПОСТРОЕНИЮ: множество его
# схлопывает.
#
# ПОЧЕМУ МОЛЧАЛИ СОСЕДИ, И КАЖДЫЙ — ВЕРНО:
#   · `guard_card_section_loss` (ADR-729) спрашивает ПОТЕРЮ — какие заголовки
#     есть на remote и отсутствуют в уезжающей копии. Двойник не убирает НИ
#     ОДНОГО, поэтому проверка молчит; это её граница, а не её дефект;
#   · `guard_cycle_record_loss` (ADR-1066) судит ЗАПИСИ ЦИКЛА, не заказы;
#   · слепок байтов (ADR-774) «сверено» — он отвечает «байты не подменились», а
#     не «заголовок однозначен»: сверил двойника с ним же;
#   · гейт разбора (ADR-886/1200) молчит ВЕРНО — `*.md` не объявлял себя Python;
#   · колонка реестра (ADR-889) · строка доски (ADR-1060) · перепись (ADR-1073)
#     спрашивают ДРУГИЕ проекции и о тетради не знают ничего;
#   · храповик веса карточки (ADR-1066) мерит ЦЕНУ ЧТЕНИЯ, а не однозначность.
ORDER_HEADING_AMBIGUITY_EXIT = 22

#: Прибор ADR-1220 — ЕДИНСТВЕННАЯ дверь разбора заказов. Своей копии здесь нет
#: намеренно: правило «что есть живой заказ» непростое (точная форма заголовка,
#: заглушка снятого заказа формы НЕ держит, граница тела — РЕШЁТКИ И ПРОБЕЛ, а
#: не просто решётка, иначе тело обрывается на номере цикла `#1384`). Разойдись
#: копия с прибором — гейт пускал бы через себя ровно те двойники, из-за
#: которых понадобился.
ORDER_CENSUS_REL = "scripts/order_heading_collision_census.py"

_ORDER_HEADING_VERDICTS: list = []
_ORDER_HEADING_GATE: dict = {"called": False}


class DeliveryGrowsAmbiguousOrderHeadings(RuntimeError):
    """Доставка делает живой заказ тетради неоднозначным."""


def _order_census(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННУЮ дверь разбора заказов → ``(модуль, причина)``.

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI (ADR-796), как у соседей: судья и
    его инструмент приходят из одного дерева, иначе «что уедет» и «чем мерено»
    разошлись бы молча.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / ORDER_CENSUS_REL
    try:
        spec = _ilu.spec_from_file_location("_order_census_for_gate", path)
        if spec is None or spec.loader is None:
            return None, (f"прибор заказов `{ORDER_CENSUS_REL}` не ввезён из "
                          f"{base} — однозначность НЕ ИЗМЕРЕНА")
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        return None, (f"прибор заказов `{ORDER_CENSUS_REL}` не ввезён "
                      f"({type(e).__name__}: {e}) — однозначность НЕ ИЗМЕРЕНА")
    if not hasattr(mod, "verdict") or not hasattr(mod, "LIVE_ORDER_RE"):
        return None, (f"прибор `{ORDER_CENSUS_REL}` ввезён, но двери разбора "
                      f"(`verdict` / `LIVE_ORDER_RE`) в нём НЕТ — "
                      f"однозначность НЕ ИЗМЕРЕНА")
    return mod, None


#: Ответ `git cat-file --batch` на ЗАПРОС, которого в дереве вершины нет.
#: Значение-страж, а не ``None`` и не ``b""``: «пути НЕТ» есть ЗАМЕР, и
#: смешать его с «не прочитано» значило бы выдать чужой давний долг за рост
#: МОЕЙ доставки (урок ADR-1112 п. 4, он же ADR-1220 п. 6).
_BATCH_MISSING = object()


def _cat_file_batch(revpaths: list, cwd, timeout: int = 300) -> tuple:
    """МНОГО объектов вершины за ОДИН зов git → ``(словарь, причина|None)``.

    Словарь: ``{"<sha>:<путь>": байты | _BATCH_MISSING}``. Причина не ``None``
    ⇒ вердикта о НАБОРЕ нет вовсе (fail-CLOSED): частично разобранный поток
    дал бы «пути НЕТ» там, где поток просто оборвался.

    **Зачем дверь вообще.** До ADR-1333 вершина читалась ПО СТРАНИЦЕ ЗА ЗОВ —
    два подпроцесса на путь (`cat-file -e` про существование и `cat-file blob`
    про содержимое). На охвате `SURFACE_GLOBS` это 1250 страниц = 2500
    порождений процесса, и цена ИЗМЕРЕНА секундомером одной двери на чистом
    `origin/main` (`6205e2c85`): умолчание гейта **4,00 с**, полная поверхность
    **40,32 с**. Из-за этих 36 секунд `docs/decisions/*.md` и был ВЫВЕДЕН из
    умолчания 21-й двери (ADR-1332, `PRICED_OUT_OF_GATE_DEFAULT`) — то есть
    цена покупалась ОХВАТОМ меры, а не наоборот.

    **Разбор идёт ПО ОБЪЯВЛЕННОМУ РАЗМЕРУ, а не поиском разделителя.**
    Содержимое блоба двоично и вправе нести любую строку — в том числе такую,
    которая выглядит заголовком ответа. Мерка «найти следующий перевод строки»
    на блобе с переводами строк отвечает на вопрос «как выглядит текст», а не
    «где кончается объект» (дословно урок § «ОКНО МУТАЦИОННОГО ПРИБОРА» п. 6:
    живость спрашивали у ТЕКСТОВОГО ФОРМАТА).

    **Порядок ответов есть КОНТРАКТ git** (по запросу на строку входа, в том же
    порядке), и найденный объект своего пути НЕ называет — заголовок несёт
    только `<oid> <тип> <размер>`. Поэтому соответствие держится порядком, а
    страховка у него ОДНА и ГРУБАЯ: ответов обязано быть РОВНО столько же,
    сколько запросов. Разошлось ⇒ причина названа, вердикта нет (сдвиг на один
    приписал бы байты одной страницы другой — ошибка в ОПАСНУЮ сторону, потому
    что выглядела бы как обычное чтение).

    **Путь с переводом строки спрашивать НЕЧЕМ:** вход `--batch` разделён
    переводами строк, и такой путь расщепился бы на два запроса. Это третий
    исход с названной причиной, а не молчаливый пропуск.
    """
    bad = [rp for rp in revpaths if "\n" in rp or "\r" in rp]
    if bad:
        return None, (f"запрос несёт перевод строки ({bad[0]!r}) — вход "
                      f"`git cat-file --batch` разделён переводами строк, "
                      f"такой путь спросить НЕЧЕМ: НЕ ИЗМЕРЕНО")
    if not revpaths:
        return {}, None
    payload = ("\n".join(revpaths) + "\n").encode("utf-8")
    try:
        r = subprocess.run(["git", "-C", str(cwd), "cat-file", "--batch"],
                           input=payload, capture_output=True, timeout=timeout)
    except Exception as exc:                                        # noqa: BLE001
        return None, (f"`git cat-file --batch` не запустился "
                      f"({type(exc).__name__}: {exc}) — вершина НЕ ПРОЧИТАНА")
    if r.returncode != 0:
        tail = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        return None, (f"`git cat-file --batch` отказал (код {r.returncode}: "
                      f"{tail[-1][:160] if tail else 'без текста'}) — вершина "
                      f"НЕ ПРОЧИТАНА")
    out, pos, answers = r.stdout, 0, []
    while pos < len(out):
        nl = out.find(b"\n", pos)
        if nl < 0:
            return None, (f"поток `cat-file --batch` оборвался на заголовке "
                          f"ответа №{len(answers) + 1} — вершина НЕ ПРОЧИТАНА")
        head = out[pos:nl]
        pos = nl + 1
        parts = head.split(b" ")
        if parts[-1] == b"missing":
            answers.append(_BATCH_MISSING)
            continue
        if len(parts) != 3:
            return None, (f"заголовок ответа №{len(answers) + 1} не разобран "
                          f"({head[:120]!r}) — вершина НЕ ПРОЧИТАНА")
        kind = parts[1]
        try:
            size = int(parts[2])
        except ValueError:
            return None, (f"размер в заголовке ответа №{len(answers) + 1} не "
                          f"число ({head[:120]!r}) — вершина НЕ ПРОЧИТАНА")
        body = out[pos:pos + size]
        if len(body) != size:
            return None, (f"объявлено {size} Б, прочитано {len(body)} Б в "
                          f"ответе №{len(answers) + 1} — вершина НЕ ПРОЧИТАНА")
        pos += size + 1                      # за телом git ставит перевод строки
        #: `cat-file blob` у предшественника ТРЕБОВАЛ блоб и падал на дереве;
        #: сохраняем ровно это: каталог по пути файла — не ответ, а причина.
        answers.append(body if kind == b"blob" else None)
    if len(answers) != len(revpaths):
        return None, (f"запросов {len(revpaths)}, ответов {len(answers)} — "
                      f"соответствие «ответ ↔ путь» держится ПОРЯДКОМ, и при "
                      f"расхождении байты одной страницы легли бы на другую: "
                      f"НЕ ИЗМЕРЕНО")
    return dict(zip(revpaths, answers)), None


def cards_on_origin(repo_rels: list, cwd, sha: str,
                    sha_whence: str = "") -> dict:
    """Копии МНОГИХ путей в ВЕРШИНЕ origin за ОДИН зов git.

    ``{путь: (байты | None, откуда, причина)}`` — та же тройка, что у
    :func:`card_on_origin`, и та же, что была до ADR-1333: ПУТЬ ЕСТЬ и прочитан
    · пути НЕТ (``b""``, карточка НОВАЯ — ЗАМЕР, а не сбой) · объект НЕ
    ПРОЧИТАН (``None`` с названной причиной).

    Вершина приходит ГОТОВОЙ и спрошена у СЕРВЕРА (:func:`origin_tip_sha`), а
    существование самого объекта вершины там же и гейтится кодом возврата
    `cat-file -e <sha>^{commit}` — поэтому ответ ``missing`` здесь означает
    РОВНО «пути нет в дереве вершины», а не «вершины нет в клоне». Склей эти
    два — и отсутствие объекта читалось бы как «все карточки НОВЫЕ», то есть
    сторона «до» схлопнулась бы в пустоту МОЛЧА.
    """
    where = f"вершина {sha[:9]}" + (f" ({sha_whence})" if sha_whence else "")
    rels = list(dict.fromkeys(repo_rels))
    found, why = _cat_file_batch([f"{sha}:{rel}" for rel in rels], cwd)
    if found is None:
        return {rel: (None, None, why) for rel in rels}
    out = {}
    for rel in rels:
        got = found.get(f"{sha}:{rel}")
        if got is _BATCH_MISSING:
            out[rel] = (b"", f"{where}: пути НЕТ — карточка НОВАЯ", None)
        elif got is None:
            out[rel] = (None, None, (f"объект `{sha[:9]}:{rel}` есть, но "
                                     f"блобом не является — сторона «до "
                                     f"доставки» НЕ ИЗМЕРЕНА"))
        else:
            out[rel] = (got, f"лежит в {where}", None)
    return out


def card_on_origin(repo_rel: str, cwd, sha: str,
                   sha_whence: str = "") -> tuple:
    """Копия пути в ВЕРШИНЕ origin → ``(байты | None, откуда, причина)``.

    **Вершина приходит ГОТОВОЙ и спрошена у СЕРВЕРА** (`ls-remote`, дверь
    :func:`origin_tip_sha`), а дальше читается НЕИЗМЕНЯЕМЫЙ sha: ни одной
    ссылки ПО ИМЕНИ эта дверь не читает вовсе. Так — потому что первая её
    редакция читала `origin/<branch>` по имени (`rev-parse`, `cat-file`) и
    ПОКРАСНЕЛА у тринадцатой двери (ADR-1112) на СВОЁМ авторе: «доставка
    ДОБАВЛЯЕТ 2 зов(а), читающих `origin/main` без доказанной свежести».
    Обход тут был бы худшим ответом — он узаконил бы класс внутри меры.
    `git fetch` ЗАПРЕЩЁН по той же причине, что у соседа: он сдвинул бы
    `refs/remotes/origin/<ветка>`, на которую в том же прогоне опираются
    интерлок номеров ADR, строка доски и страж перезаписи.

    Существование спрашивается КОДОМ ВОЗВРАТА `cat-file -e`, а не выводом: на
    успехе он МОЛЧИТ, и «пусто ⇒ объекта нет» было бы подменой «не измерено»
    вердиктом (урок ADR-1112 п. 4). Поэтому исходов ТРИ, а не два: путь в
    вершине ЕСТЬ и прочитан · пути там НЕТ (карточка НОВАЯ — сторона «до»
    ПУСТА, и это ЗАМЕР, а не сбой) · объект НЕ ПРОЧИТАН (`unmeasured`).
    Склей последние два — и давний долг чужой карточки читался бы как рост
    МОЕЙ доставки, то есть отказ пришёл бы на ВЕРНОМ состоянии.

    Реализации у этой двери СВОЕЙ НЕТ ни одной строки: она спрашивает
    :func:`cards_on_origin` об одном пути. Так — потому что вторая копия
    чтения означала бы ДВА правила на одно утверждение, и правка одного из них
    делала бы меру внутренне противоречивой МОЛЧА (находка мутации #1511,
    ADR-1330 п. 4: «два объявления одного тождества суть ДВА правила»).
    """
    return cards_on_origin([repo_rel], cwd, sha, sha_whence)[repo_rel]


def _order_verdict(mod, raw: bytes, source: str) -> tuple:
    """``(вердикт прибора | None, причина)``; разбор — ЕДИНСТВЕННОЙ дверью.

    Байты декодируются РОВНО ОДИН раз и БЕЗ подстановки символов: `errors=
    "replace"` дал бы разбор КАЛЕКИ, а вердикт о нём читался бы как вердикт о
    тетради. Нечитаемые байты — НЕ пустой вердикт, а названная причина.
    """
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return None, f"байты {source} не декодируются как UTF-8 ({e})"
    return mod.verdict(text, source=source), None


def _ambiguous_numbers(v: dict) -> set:
    """Номера с РАЗНЫМИ телами. Пустой вердикт — штатный НОЛЬ, не «не измерено».

    Для СТОРОНЫ «ДО» отсутствие заголовков есть штатный ноль (заказов там ещё
    нет), и путать его с «не измерено» нельзя: предмет двери — ТОЛЬКО тот
    текст, который заказы НЕСЁТ, и он опознан по уезжающим БАЙТАМ, а не по
    имени файла.
    """
    if not v.get("headings"):
        return set()
    return {row["number"] for row in v["ambiguous"]}


def enforce_delivery_order_heading_unique(file_args: list, allow: bool = False,
                                          runner_file: Optional[str] = None,
                                          branch: str = "main") -> list:
    """Живой заказ тетради, который оставит этот пуш, обязан быть ОДНОЗНАЧЕН.

    Предмет опознаётся по уезжающим БАЙТАМ, а не по имени файла: судится любая
    карточка трекера, чей текст несёт хотя бы один заголовок объявленной формы.
    Список путей здесь был бы той же ошибкой, что константа охвата у прибора
    ADR-1217 (ADR-1219): вопрос «а в другой тетради?» нельзя было бы задать.

    Мерка ДИФФЕРЕНЦИАЛЬНАЯ, и это несущая половина: двойник может уже лежать на
    `origin` (замер 09.12: ровно так и было), поэтому порог «двойников нет»
    запер бы ЧУЖУЮ починку краснотой на ВЕРНОМ состоянии — урок ADR-1073.
    Судится разница: номера с разными телами в уезжающих байтах против тех же
    номеров в копии ТОГО ЖЕ пути на `origin/<branch>`.

    Исходы различимы (инв. #17): ОДНОЗНАЧНО · ДОСТАВКА ДЕЛАЕТ НЕОДНОЗНАЧНЫМ
    (отказ, с номером, строками и md5 обоих тел) · ДАВНИЙ ДВОЙНИК (назван,
    доставку НЕ держит) · НЕ ИЗМЕРЕНО с названной причиной (доставку не
    держит — тот же названный выбор, что у десятой…четырнадцатой двери: сбой
    git остановил бы доставку КОДА, ничего не измерив).
    """
    _ORDER_HEADING_VERDICTS.clear()
    _ORDER_HEADING_GATE["called"] = True

    cards = []
    for fa in file_args:
        key = _delivery_abs(fa)
        rel = key.replace(os.sep, "/")
        if not any(f"/{p}" in rel or rel.startswith(p)
                   for p in TRACKER_PREFIXES):
            continue
        if not rel.endswith(".md"):
            continue
        if os.path.basename(rel) in GENERATED_TRACKER_DOCS:
            continue                      # производный индекс заказов не несёт
        cards.append(key)
    if not cards:
        print(f"  {delivery_order_heading_summary()}")
        return list(_ORDER_HEADING_VERDICTS)

    mod, parser_why = _order_census(runner_file)
    if mod is None:
        _ORDER_HEADING_VERDICTS.append({"state": "unmeasured",
                                        "reason": parser_why})
        print(f"  {delivery_order_heading_summary()}")
        print(f"    НЕ ИЗМЕРЕНО   {parser_why}")
        return list(_ORDER_HEADING_VERDICTS)

    root, root_why = _delivery_repo_root(file_args)
    #: Вершина СПРАШИВАЕТСЯ У СЕРВЕРА и дальше читается НЕИЗМЕНЯЕМЫМ sha
    #: (ADR-1112 п. 4): ссылку по имени эта дверь не читает ни разу.
    tip = tip_whence = None
    tip_why = root_why
    if root is not None:
        tip, tip_whence, tip_why = origin_tip_sha(root, branch)

    grown_rows, debt_rows, unmeasured_rows = [], [], []
    for key in cards:
        name = os.path.basename(key)
        try:
            mine = read_delivery_bytes(key)
        except OSError as e:
            unmeasured_rows.append({
                "state": "unmeasured", "card": name,
                "reason": (f"байты уезжающей карточки не прочитаны "
                           f"({type(e).__name__}: {e})")})
            continue
        v_after, why = _order_verdict(mod, mine, f"уезжающая {name}")
        if v_after is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": why})
            continue
        if not v_after.get("headings"):
            continue                      # заказов не несёт — не предмет двери
        after = _ambiguous_numbers(v_after)
        if root is None or tip is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": tip_why})
            continue
        rel = _rel_within(root, key)
        if rel is None:
            unmeasured_rows.append({
                "state": "unmeasured", "card": name,
                "reason": (f"путь {_display_path(key)} не лежит внутри дерева "
                           f"{root} — копию на origin спросить НЕЧЕМ")})
            continue
        raw, whence, why = card_on_origin(rel, root, tip, tip_whence or "")
        if raw is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": why})
            continue
        v_before, why = _order_verdict(mod, raw, f"origin {name}")
        if v_before is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": f"сторона «до доставки»: {why}"})
            continue
        before = _ambiguous_numbers(v_before)
        for number in sorted(after - before):
            row = next(r for r in v_after["ambiguous"]
                       if r["number"] == number)
            grown_rows.append({"state": "grown", "card": name,
                               "number": number, "whence": whence,
                               "occurrences": row["occurrences"]})
        for number in sorted(after & before):
            debt_rows.append({"state": "debt", "card": name,
                              "number": number, "whence": whence})
        if not (after - before) and not (after & before):
            debt_rows.append({"state": "clean", "card": name,
                              "whence": whence,
                              "orders": v_after["headings"]})

    _ORDER_HEADING_VERDICTS.extend(grown_rows + debt_rows + unmeasured_rows)
    print(f"  {delivery_order_heading_summary()}")
    for row in unmeasured_rows:
        print(f"    НЕ ИЗМЕРЕНО   {row['card']}: {row['reason']}")
    for row in debt_rows:
        if row["state"] == "clean":
            print(f"    ОДНОЗНАЧНО    {row['card']}: заказов "
                  f"{row['orders']}, двойников с разными телами нет "
                  f"({row['whence']})")
        else:
            print(f"    ДАВНИЙ ДВОЙНИК {row['card']}: {row['number']} уже "
                  f"неоднозначен на origin — долг не этой доставки, отказа "
                  f"по нему нет")
    for row in grown_rows:
        where = " · ".join(f"строка {h['line']} (тело {h['lines']} строк, "
                           f"md5 {h['md5'][:8]})" for h in row["occurrences"])
        print(f"    ДЕЛАЕТ ДВОЙНИКА {row['card']}: {row['number']} — {where}")

    if grown_rows and allow:
        print("    ⚠️  --allow-colliding-order-heading: доставка делает живой "
              "заказ неоднозначным, это НАЗВАНО, но доставку не остановит")
        return list(_ORDER_HEADING_VERDICTS)
    if grown_rows:
        first = grown_rows[0]
        where = "\n".join(
            f"    · строка {h['line']}: тело {h['lines']} строк, "
            f"{h['chars']} симв., md5 {h['md5']}"
            for h in first["occurrences"])
        raise DeliveryGrowsAmbiguousOrderHeadings(
            f"{first['card']}: пуш оставил бы на origin "
            f"{len(grown_rows)} заголов(ок/ка) живого заказа с ДВУМЯ РАЗНЫМИ "
            f"телами — первый `{first['number']}`:\n{where}\n"
            f"Мерено дифференциально: уезжающие байты против копии того же "
            f"пути в ВЕРШИНЕ origin/{branch}, спрошенной у СЕРВЕРА "
            f"({first['whence']}); двойник, уже лежащий там, отказа НЕ "
            f"вызывает.\n"
            f"Почему это дефект, а не косметика: живой заказ следующий цикл "
            f"ищет `grep`-ом по этому заголовку, и сам заказ велит ему "
            f"«ПЕРВОЕ — ПЕРЕМЕРИТЬ ЕГО». Под двойником вопрос неразрешим: "
            f"ответ зависит от того, какое вхождение прочитано первым.\n"
            f"Соседи молчат ВЕРНО: `guard_card_section_loss` спрашивает "
            f"ПОТЕРЮ раздела (двойник не убирает ни одного), пин байтов — "
            f"«байты не подменились», гейт разбора — «это не Python», "
            f"колонка реестра, строка доски и перепись — другие проекции. "
            f"СЧЁТ заголовков тоже молчит: 09.12 он дал `5 = 5`, потому что "
            f"тем же пушем один заголовок ушёл в заглушку, а двойник пришёл.\n"
            f"Что делать: дать новому заказу СЛЕДУЮЩИЙ СВОБОДНЫЙ номер "
            f"(проверить одним зовом: `python3 {ORDER_CENSUS_REL}`), а не "
            f"повторять чужой; тела заказов при этом не сливать — у каждого "
            f"свой адрес.\n"
            f"Осознанный обход — `--allow-colliding-order-heading` "
            f"(`SPA_PUSH_ALLOW_COLLIDING_ORDER_HEADING=1`).")
    return list(_ORDER_HEADING_VERDICTS)


def delivery_order_heading_summary() -> str:
    """Одна строка итога по пятнадцатой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и карточек в наборе не было»,
    либо «карточки были, и заказов ни одна не несёт». Склеить их — тот же
    дефект, что склеить «не измерено» со «сверено».
    """
    if not _ORDER_HEADING_VERDICTS:
        if _ORDER_HEADING_GATE["called"]:
            return ("однозначность заказа: карточек с заказами в наборе нет — "
                    "судить нечего")
        return "однозначность заказа: гейт не зван НИ РАЗУ"
    grown = [v for v in _ORDER_HEADING_VERDICTS if v["state"] == "grown"]
    if grown:
        return (f"однозначность заказа: доставка ДЕЛАЕТ неоднозначными "
                f"{len(grown)} заголов(ок/ка) — следующий цикл не узнает, "
                f"какой заказ живой")
    unmeasured = [v for v in _ORDER_HEADING_VERDICTS
                  if v["state"] == "unmeasured"]
    if unmeasured:
        return (f"однозначность заказа: НЕ ИЗМЕРЕНО ({len(unmeasured)} "
                f"причин(а)) — доставку не держит, но и «чисто» это не значит")
    debt = [v for v in _ORDER_HEADING_VERDICTS if v["state"] == "debt"]
    if debt:
        return (f"однозначность заказа: НЕ УХУДШЕНА (давних двойников "
                f"{len(debt)}, они не этой доставки)")
    return "однозначность заказа: живой заказ ОДНОЗНАЧЕН"


# ── ШЕСТНАДЦАТАЯ ДВЕРЬ: ЗАГЛУШКА В ПОЗИЦИИ ДОКАЗАТЕЛЬСТВА (ADR-1239) ─────────
#
# Пятнадцать дверей выше спрашивают: тот ли ИНТЕРПРЕТАТОР · то ли ДЕРЕВО · те ли
# БАЙТЫ · Python ли это · в пределе ли колонка реестра · называет ли карточку
# доска · называет ли модуль перепись · не растит ли доставка чтений `origin` без
# доказанной свежести · однозначен ли живой заказ. Шестнадцатая стои́т там же, у
# доставки, и до ADR-1239 её не охранял никто: **уезжающая страница может нести
# ЗАГЛУШКУ в позиции доказательства.**
#
# Авария — находка цикла #1406 (ADR-1238). `docs/journal/2026-W50.md` объявлял
# строкой «**Мутационный прогон #1405 — полный лог**», открывал блок, и в блоке
# стояла ОДИНОКАЯ строка-заглушка `MUTLOG_PLACEHOLDER`: сессия умерла, не дописав
# её. На этом логе стояла ВСЯ приёмка ADR-1237 («объявлено 17 мутаций»), а дерево
# `c1405mut2` при этом держало МУТАНТА — прогон прервался посередине.
#
# ПОЧЕМУ ЭТО ПРЕДМЕТ ИНВ. #17, А НЕ ОПЕЧАТКА. Три исхода «измерено · измерено и
# равно нулю · НЕ ИЗМЕРЕНО» обязаны быть различимы у любого производителя числа.
# Заглушка — ЧЕТВЁРТОЕ состояние, и выглядит оно как ПЕРВОЕ: читатель видит блок
# там, где ждёт лог, и прозу, которая называет блок полным. Молчание было бы
# честнее — пустой блок спросили бы, а заглушка ОТВЕЧАЕТ.
#
# ЧТО УЖЕ БЫЛО И ЧЕГО НЕ БЫЛО. Класс закрыт ХРАПОВИКОМ с 10.12
# (`spa_core/tests/test_evidence_placeholder_ratchet.py`, база 0), то есть
# находится ПРОГОНОМ. Вопроса в миг ДОСТАВКИ у него не было — дословно та же
# разница, которую закрывали ADR-889 (колонка реестра), ADR-1060 (строка доски),
# ADR-1073 (перепись), ADR-1112 (свежесть ссылки) и ADR-1220 (двойник заказа): у
# каждого класса СТОРОЖ был, а цена отсутствия вопроса при доставке каждый раз
# измерялась коммитами на `main`.
#
# ПОЧЕМУ МОЛЧАЛИ СОСЕДИ, И КАЖДЫЙ — ВЕРНО:
#   · слепок байтов (ADR-774) «сверено» — он отвечает «байты не подменились», а
#     не «в блоке лежит лог»: сверил заглушку с ней же;
#   · гейт разбора (ADR-886/1200) молчит ВЕРНО — `*.md` не объявлял себя Python;
#   · `guard_card_section_loss` (ADR-729) спрашивает ПОТЕРЮ раздела; заглушка не
#     убирает НИ ОДНОГО, она ЗАПОЛНЯЕТ пустое место;
#   · `guard_cycle_record_loss` (ADR-1066) судит ЗАПИСИ ЦИКЛА, а не блоки улик;
#   · колонка реестра (ADR-889) · строка доски (ADR-1060) · перепись (ADR-1073) ·
#     однозначность заказа (ADR-1220) спрашивают ДРУГИЕ проекции.
EVIDENCE_PLACEHOLDER_EXIT = 23

#: Дверь ADR-1238 — ЕДИНСТВЕННАЯ дверь разбора заглушек. Своей копии здесь нет
#: намеренно: правило «что есть заглушка в позиции доказательства» непростое
#: (судится строка, ВСЯ содержательная часть которой есть токен-заглушка;
#: упоминание заглушки ВНУТРИ фразы предметом НЕ является, иначе рассказ о классе
#: краснил бы сторожа класса). Разойдись копия с дверью — гейт пускал бы через
#: себя ровно те заглушки, из-за которых понадобился.
EVIDENCE_PLACEHOLDER_DOOR_REL = "spa_core/tests/_evidence_placeholder.py"

#: Охват ОБЪЯВЛЕН: страницы, которые читает человек как доказательство. Население
#: класса за его пределами (трекер вне `*.md`, `architecture/*.json`, докстринги
#: `*.py`) НЕ ИЗМЕРЕНО — нулём это не считается (ADR-1238, «чего не закрыл»).
EVIDENCE_PLACEHOLDER_SUFFIX = ".md"

_EVIDENCE_PLACEHOLDER_VERDICTS: list = []
_EVIDENCE_PLACEHOLDER_GATE: dict = {"called": False}


class DeliveryGrowsEvidencePlaceholders(RuntimeError):
    """Доставка добавляет заглушку в позицию доказательства."""


def _placeholder_door(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННУЮ дверь разбора заглушек → ``(модуль, причина)``.

    Дверь берётся из дерева ЗАПУЩЕННОГО CLI (ADR-796), как у соседей: судья и его
    инструмент приходят из одного дерева, иначе «что уедет» и «чем мерено»
    разошлись бы молча.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / EVIDENCE_PLACEHOLDER_DOOR_REL
    try:
        spec = _ilu.spec_from_file_location("_evidence_placeholder_for_gate",
                                            path)
        if spec is None or spec.loader is None:
            return None, (f"дверь заглушек `{EVIDENCE_PLACEHOLDER_DOOR_REL}` не "
                          f"ввезена из {base} — заглушки НЕ ИЗМЕРЕНЫ")
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        return None, (f"дверь заглушек `{EVIDENCE_PLACEHOLDER_DOOR_REL}` не "
                      f"ввезена ({type(e).__name__}: {e}) — заглушки НЕ "
                      f"ИЗМЕРЕНЫ")
    if not hasattr(mod, "is_placeholder_line"):
        return None, (f"дверь `{EVIDENCE_PLACEHOLDER_DOOR_REL}` ввезена, но "
                      f"разбора (`is_placeholder_line`) в ней НЕТ — заглушки "
                      f"НЕ ИЗМЕРЕНЫ")
    return mod, None


def _placeholder_tally(mod, raw: bytes, source: str) -> tuple:
    """``(Counter токен→кратность, строки находок | None, причина)``.

    КРАТНОСТЬ, а не множество и не номер строки, и у обеих альтернатив ошибка
    своя (урок ADR-1222): множество слепо к ВТОРОЙ заглушке того же токена, а
    номер строки назвал бы РОСТОМ обычный переезд текста. Байты декодируются
    РОВНО ОДИН раз и БЕЗ подстановки символов: `errors="replace"` дал бы разбор
    КАЛЕКИ, а вердикт о нём читался бы как вердикт о странице.
    """
    from collections import Counter

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return None, None, f"байты {source} не декодируются как UTF-8 ({e})"
    tally: "Counter[str]" = Counter()
    rows = []
    for i, line in enumerate(text.split("\n"), 1):
        if mod.is_placeholder_line(line):
            token = line.strip()
            tally[token] += 1
            rows.append({"token": token, "line": i})
    return tally, rows, None


def enforce_delivery_no_evidence_placeholder(
        file_args: list, allow: bool = False,
        runner_file: Optional[str] = None, branch: str = "main") -> list:
    """Доставка не вправе ДОБАВИТЬ заглушку в позицию доказательства.

    Предмет опознаётся по уезжающим БАЙТАМ, а не по имени файла: судится любая
    уезжающая страница `*.md`, чей текст несёт строку-заглушку. Список путей
    здесь был бы той же ошибкой, что константа охвата у прибора ADR-1217
    (ADR-1219): вопрос «а в другом журнале?» нельзя было бы задать. Охват
    `*.md` при этом ОБЪЯВЛЕН, и население за его пределами НЕ ИЗМЕРЕНО — это
    граница ОХВАТА, а не замер его пустоты.

    Мерка ДИФФЕРЕНЦИАЛЬНАЯ, и это несущая половина: заглушка чужого цикла может
    уже лежать на `origin`, поэтому порог «заглушек нет» запер бы ЧУЖУЮ починку
    краснотой на ВЕРНОМ состоянии — урок ADR-1073. Судится разница: кратность
    токенов в уезжающих байтах против той же кратности в копии ТОГО ЖЕ пути на
    `origin/<branch>`.

    Исходы различимы (инв. #17): ЧИСТО · ДОСТАВКА РАСТИТ (отказ, с токеном,
    файлом и номерами строк) · ДАВНЯЯ ЗАГЛУШКА (названа, доставку НЕ держит) ·
    НЕ ИЗМЕРЕНО с названной причиной (доставку не держит — тот же названный
    выбор, что у десятой…пятнадцатой двери: сбой git остановил бы доставку КОДА,
    ничего не измерив).
    """
    _EVIDENCE_PLACEHOLDER_VERDICTS.clear()
    _EVIDENCE_PLACEHOLDER_GATE["called"] = True

    pages = []
    for fa in file_args:
        key = _delivery_abs(fa)
        if key.replace(os.sep, "/").endswith(EVIDENCE_PLACEHOLDER_SUFFIX):
            pages.append(key)
    if not pages:
        print(f"  {delivery_evidence_placeholder_summary()}")
        return list(_EVIDENCE_PLACEHOLDER_VERDICTS)

    mod, parser_why = _placeholder_door(runner_file)
    if mod is None:
        _EVIDENCE_PLACEHOLDER_VERDICTS.append({"state": "unmeasured",
                                               "reason": parser_why})
        print(f"  {delivery_evidence_placeholder_summary()}")
        print(f"    НЕ ИЗМЕРЕНО   {parser_why}")
        return list(_EVIDENCE_PLACEHOLDER_VERDICTS)

    root, root_why = _delivery_repo_root(file_args)
    #: Вершина СПРАШИВАЕТСЯ У СЕРВЕРА и дальше читается НЕИЗМЕНЯЕМЫМ sha
    #: (ADR-1112 п. 4): ссылку по имени эта дверь не читает ни разу, и `git
    #: fetch` здесь ЗАПРЕЩЁН — он сдвинул бы `refs/remotes/origin/<ветка>`, на
    #: которую в том же прогоне опираются соседние гейты.
    tip = tip_whence = None
    tip_why = root_why
    if root is not None:
        tip, tip_whence, tip_why = origin_tip_sha(root, branch)

    grown_rows, debt_rows, unmeasured_rows = [], [], []
    for key in pages:
        name = os.path.basename(key)
        try:
            mine = read_delivery_bytes(key)
        except OSError as e:
            unmeasured_rows.append({
                "state": "unmeasured", "page": name,
                "reason": (f"байты уезжающей страницы не прочитаны "
                           f"({type(e).__name__}: {e})")})
            continue
        after, rows_after, why = _placeholder_tally(mod, mine,
                                                    f"уезжающая {name}")
        if after is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": why})
            continue
        if not after:
            continue                     # заглушек не несёт — не предмет двери
        #: `root is None` сюда НЕ пишется, и это не упущение: `tip` получает
        #: значение ТОЛЬКО когда корень найден, поэтому «корня нет» всегда
        #: означает «вершины нет», а причина в обоих случаях ОДНА
        #: (`tip_why = root_why`). Мутация, добавляющая этот член, ВЫЖИЛА на
        #: полном наборе — то есть он ИЗБЫТОЧНЫЙ ГЕЙТ, и равенство ИЗМЕРЕНО
        #: (32 passed и с ним, и без него). Правило: такой член СНИМАЮТ.
        if tip is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": tip_why})
            continue
        rel = _rel_within(root, key)
        if rel is None:
            unmeasured_rows.append({
                "state": "unmeasured", "page": name,
                "reason": (f"путь {_display_path(key)} не лежит внутри дерева "
                           f"{root} — копию на origin спросить НЕЧЕМ")})
            continue
        raw, whence, why = card_on_origin(rel, root, tip, tip_whence or "")
        if raw is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": why})
            continue
        before, _rows_before, why = _placeholder_tally(mod, raw,
                                                       f"origin {name}")
        if before is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": f"сторона «до доставки»: {why}"})
            continue
        for token in sorted(after):
            delta = after[token] - before.get(token, 0)
            lines = [r["line"] for r in rows_after if r["token"] == token]
            if delta > 0:
                grown_rows.append({"state": "grown", "page": name, "rel": rel,
                                   "token": token, "delta": delta,
                                   "before": before.get(token, 0),
                                   "after": after[token], "lines": lines,
                                   "whence": whence})
            else:
                debt_rows.append({"state": "debt", "page": name, "rel": rel,
                                  "token": token, "after": after[token],
                                  "before": before.get(token, 0),
                                  "lines": lines, "whence": whence})

    #: Страница, у которой заглушек НЕТ в уезжающих байтах, предметом двери не
    #: является и вердикта не получает — кроме случая, когда она их УБРАЛА: такую
    #: доставку надо НАЗВАТЬ чистой, иначе «починка» и «не судили» склеятся.
    if pages and not (grown_rows or debt_rows or unmeasured_rows):
        _EVIDENCE_PLACEHOLDER_VERDICTS.append(
            {"state": "clean", "pages": len(pages)})
    _EVIDENCE_PLACEHOLDER_VERDICTS.extend(grown_rows + debt_rows
                                          + unmeasured_rows)
    print(f"  {delivery_evidence_placeholder_summary()}")
    for row in unmeasured_rows:
        print(f"    НЕ ИЗМЕРЕНО   {row['page']}: {row['reason']}")
    for row in debt_rows:
        print(f"    ДАВНЯЯ ЗАГЛУШКА {row['page']}: `{row['token']}` ×"
              f"{row['after']} (на origin ×{row['before']}) — долг не этой "
              f"доставки, отказа по нему нет")
    for row in grown_rows:
        print(f"    РАСТИТ ЗАГЛУШКУ {row['page']}: `{row['token']}` "
              f"×{row['before']} → ×{row['after']}, строки "
              f"{', '.join(str(n) for n in row['lines'])}")

    if grown_rows and allow:
        print("    ⚠️  --allow-evidence-placeholder: доставка добавляет "
              "заглушку в позицию доказательства, это НАЗВАНО, но доставку не "
              "остановит")
        return list(_EVIDENCE_PLACEHOLDER_VERDICTS)
    if grown_rows:
        first = grown_rows[0]
        where = "\n".join(
            f"    · строка {n}: `{first['token']}`" for n in first["lines"])
        raise DeliveryGrowsEvidencePlaceholders(
            f"{first['rel']}: пуш оставил бы на origin "
            f"{len(grown_rows)} токен(а/ов)-заглушк(и/у) в позиции "
            f"доказательства — первый `{first['token']}` "
            f"×{first['before']} → ×{first['after']}:\n{where}\n"
            f"Мерено дифференциально: уезжающие байты против копии того же "
            f"пути в ВЕРШИНЕ origin/{branch}, спрошенной у СЕРВЕРА "
            f"({first['whence']}); заглушка, уже лежащая там, отказа НЕ "
            f"вызывает.\n"
            f"Почему это дефект, а не косметика: заглушка есть ЧЕТВЁРТОЕ "
            f"состояние числа, и выглядит оно как ПЕРВОЕ (инв. #17). 10.12 "
            f"именно так на приёмке ADR-1237 стоял «полный лог» мутаций, "
            f"которого не существовало: сессия умерла, не дописав блок, и "
            f"следующий цикл прочёл заглушку как ответ. Молчание честнее — "
            f"пустой блок спросили бы.\n"
            f"Соседи молчат ВЕРНО: пин байтов (ADR-774) — «байты не "
            f"подменились», гейт разбора (ADR-886/1200) — «это не Python», "
            f"`guard_card_section_loss` — «раздел не потерян» (заглушка "
            f"ЗАПОЛНЯЕТ, а не убирает), колонка реестра, строка доски, "
            f"перепись и однозначность заказа — другие проекции.\n"
            f"Что делать: дописать блок настоящим логом или числом — ЛИБО "
            f"убрать блок вместе с прозой, которая называет его полным. "
            f"Проверить одним зовом: `python3 -m pytest "
            f"spa_core/tests/test_evidence_placeholder_ratchet.py -q`.\n"
            f"Осознанный обход — `--allow-evidence-placeholder` "
            f"(`SPA_PUSH_ALLOW_EVIDENCE_PLACEHOLDER=1`).")
    return list(_EVIDENCE_PLACEHOLDER_VERDICTS)


def delivery_evidence_placeholder_summary() -> str:
    """Одна строка итога по шестнадцатой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и страниц в наборе не было».
    Склеить их — тот же дефект, что склеить «не измерено» со «сверено».
    """
    if not _EVIDENCE_PLACEHOLDER_VERDICTS:
        if _EVIDENCE_PLACEHOLDER_GATE["called"]:
            return (f"заглушка в доказательстве: страниц "
                    f"`*{EVIDENCE_PLACEHOLDER_SUFFIX}` в наборе нет — "
                    f"судить нечего")
        return "заглушка в доказательстве: гейт не зван НИ РАЗУ"
    grown = [v for v in _EVIDENCE_PLACEHOLDER_VERDICTS
             if v["state"] == "grown"]
    if grown:
        return (f"заглушка в доказательстве: доставка РАСТИТ "
                f"{len(grown)} токен(а/ов) — следующий цикл прочтёт заглушку "
                f"как ответ")
    unmeasured = [v for v in _EVIDENCE_PLACEHOLDER_VERDICTS
                  if v["state"] == "unmeasured"]
    if unmeasured:
        return (f"заглушка в доказательстве: НЕ ИЗМЕРЕНО ({len(unmeasured)} "
                f"причин(а)) — доставку не держит, но и «чисто» это не значит")
    debt = [v for v in _EVIDENCE_PLACEHOLDER_VERDICTS if v["state"] == "debt"]
    if debt:
        return (f"заглушка в доказательстве: НЕ УХУДШЕНА (давних заглушек "
                f"{len(debt)}, они не этой доставки)")
    return "заглушка в доказательстве: нет ни одной в уезжающих байтах"


# ─── СЕМНАДЦАТАЯ ОСЬ ТОГО ЖЕ ВОПРОСА: ЗАГЛУШКА ВНУТРИ ПРОЗЫ (ADR-1283) ───────
# Шестнадцатая ось выше судит строку, ВСЯ содержательная часть которой есть
# токен-заглушка, и предел объявляет сама. 15.12 у формы «заглушка ВНУТРИ прозы»
# появился ПЕРВЫЙ ИЗМЕРЕННЫЙ ЧЛЕН, и пришёл он из почти-аварии на пути к `main`:
# мёртвый цикл #1454 оставил в строке приёмки заказа подстановочную переменную
# вместо числа мутаций. Дверь молчала ДВАЖДЫ — строка не есть токен целиком, и
# сам токен не совпадает ни с одним из пяти `PLACEHOLDER_MARKS`. Нашёл заглушку
# ЧЕЛОВЕК при чтении, а не гейт.
#
# ОСЬ СВОЯ И ПРОВЕНАНСНАЯ: «счёт пяти токенов внутри прозы» ПРОПУСТИЛ БЫ первого
# измеренного члена. Спрашивается, кто ПРОИЗВОДИТ значение: в позиции
# доказательства стои́т ЗАГЛАВНОЕ ИМЯ, которого НЕ ПРОИЗВОДИТ НИЧТО В СИСТЕМЕ.
# Вердикт `RED`/`OK`/`SATISFIED` производит КОД и потому он в словаре дерева.
#
# Соседи молчат, и каждый ВЕРНО:
#   · шестнадцатая ось (ADR-1239) — строка не есть токен целиком;
#   · пин байтов (ADR-774) — «байты не подменились»: сверил заглушку с ней же;
#   · гейт разбора (ADR-886/1200) — `*.md` не объявлял себя Python;
#   · потеря раздела (ADR-729) — заглушка ЗАПОЛНЯЕТ, а не убирает;
#   · колонка реестра · строка доски · перепись · однозначность заказа ·
#     существование преемника — другие проекции.
PROSE_PLACEHOLDER_EXIT = 26

#: Прибор переписи — ЕДИНСТВЕННОЕ место, где объявлен ОХВАТ вопроса «кто
#: производит это значение». Гейт его ВВОЗИТ, а не повторяет: разойдись копии —
#: прибор мерил бы один охват, а дверь гейтила другой, и расхождение двух ответов
#: об одном классе было бы невидимо (тот же класс, что `ADAPTER_REGISTRY` в трёх
#: лицах). Он же — настоящий ЧИТАТЕЛЬ прибора: «отказ fail-CLOSED БЕЗ ЧИТАТЕЛЯ
#: есть ТИШИНА», и храповик `test_unwired_scripts_ratchet` этот вопрос задаёт.
PROSE_CENSUS_REL = "scripts/prose_placeholder_census.py"


def _prose_census(runner_file: Optional[str] = None):
    """``(модуль прибора, причина)`` — прибор из дерева ЗАПУЩЕННОГО CLI (ADR-796)."""
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / PROSE_CENSUS_REL
    try:
        spec = _ilu.spec_from_file_location("_prose_census_for_gate", path)
        if spec is None or spec.loader is None:
            return None, (f"прибор переписи `{PROSE_CENSUS_REL}` не ввезён из "
                          f"{base} — охват вопроса НЕ ОБЪЯВЛЕН")
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        return None, (f"прибор переписи `{PROSE_CENSUS_REL}` не ввезён "
                      f"({type(e).__name__}: {e}) — охват вопроса НЕ ОБЪЯВЛЕН")
    if not hasattr(mod, "DEFAULT_CODE_ROOTS"):
        return None, (f"прибор `{PROSE_CENSUS_REL}` ввезён, но охвата "
                      f"(`DEFAULT_CODE_ROOTS`) в нём НЕТ — спрашивать нечего")
    return mod, None

_PROSE_PLACEHOLDER_VERDICTS: list = []
_PROSE_PLACEHOLDER_GATE: dict = {"called": False}


class DeliveryGrowsProsePlaceholders(RuntimeError):
    """Доставка добавляет заглушку ВНУТРИ ПРОЗЫ."""


def _prose_vocab_state(produced) -> str:
    """Одна строка о СОСТОЯНИИ ленивого словаря. ОДНА дверь на оба читателя.

    Исходы РАЗЛИЧИМЫ (инв. #17): НЕ СПРОШЕН (у набора не нашлось ни одного
    вопроса о членстве — это ЗАМЕР, а не «пусто») · спрошен и собран (имён
    столько-то, вопросов столько-то) · спрошен и ПУСТ (причина НАЗВАНА дверью).
    Размер несобранного словаря не печатается НИКОГДА: ноль здесь читался бы как
    «система не производит ни одного имени».
    """
    if not produced.materialised:
        return ("НЕ СПРОШЕН — у набора не нашлось ни одного вопроса о членстве "
                "(дерево не читалось; ЗАМЕР, а не «словарь пуст»)")
    why = produced.empty_reason()
    if why:
        return f"ПУСТ — {why}"
    return f"собран, имён {len(produced)}, вопросов о членстве {produced.asked}"


def _prose_placeholder_tally(mod, raw: bytes, source: str, produced) -> tuple:
    """``(Counter токен→кратность, строки находок | None, причина)``.

    КРАТНОСТЬ, а не множество и не номер строки — обе альтернативы ошибаются, и
    каждая в свою сторону (урок ADR-1222). Байты декодируются РОВНО ОДИН раз и
    БЕЗ подстановки символов: `errors="replace"` дал бы разбор КАЛЕКИ.
    """
    from collections import Counter

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return None, None, f"байты {source} не декодируются как UTF-8 ({e})"
    rows_subject, _weak = mod.prose_placeholder_rows(text, produced)
    tally: "Counter[str]" = Counter()
    rows = []
    for row in rows_subject:
        tally[row["token"]] += 1
        rows.append({"token": row["token"], "line": row["line"]})
    return tally, rows, None


def enforce_delivery_no_prose_placeholder(
        file_args: list, allow: bool = False,
        runner_file: Optional[str] = None, branch: str = "main") -> list:
    """Доставка не вправе ДОБАВИТЬ заглушку ВНУТРИ ПРОЗЫ.

    Предмет опознаётся уезжающими БАЙТАМИ, а не именем файла; охват `*.md`
    ОБЪЯВЛЕН, и население за ним НЕ ИЗМЕРЕНО — это граница ОХВАТА, а не замер
    его пустоты. Разбор — ЕДИНСТВЕННОЙ дверью `_evidence_placeholder.py`
    (своей копии нет: разойдись она с прибором переписи — гейт пускал бы через
    себя ровно те заглушки, из-за которых понадобился).

    Мерка ДИФФЕРЕНЦИАЛЬНАЯ, и это несущая половина: замер 15.12 дал на
    `origin/main` предмет **10** давних имён, поэтому порог «предмета нет» запер
    бы ЧУЖУЮ починку краснотой на ВЕРНОМ состоянии (урок ADR-1073). Давний
    предмет НАЗЫВАЕТСЯ и доставку НЕ держит.

    Исходы различимы (инв. #17): ЧИСТО · РАСТИТ (отказ, с токеном, файлом и
    номерами строк) · ДАВНИЙ ПРЕДМЕТ (назван, не держит) · НЕ ИЗМЕРЕНО с
    названной причиной (не держит — тот же названный выбор, что у
    десятой…семнадцатой двери).

    **Вершина читается ОДНИМ зовом на весь набор (ADR-1336).** До этого она
    читалась ПО СТРАНИЦЕ ЗА ЗОВ, и прибор `scripts/origin_tip_read_census.py`
    на `origin/main` `9feaa2bf4` назвал эту дверь ЕДИНСТВЕННЫМ оставшимся
    предметом класса — 4 порождения процесса на 4 страницы. Пакетная дверь
    (`cards_on_origin`, ADR-1333) к тому дню существовала и ждала читателя;
    своей реализации чтения git у гейта нет ни одной строки.
    """
    _PROSE_PLACEHOLDER_VERDICTS.clear()
    _PROSE_PLACEHOLDER_GATE["called"] = True

    pages = []
    for fa in file_args:
        key = _delivery_abs(fa)
        if key.replace(os.sep, "/").endswith(EVIDENCE_PLACEHOLDER_SUFFIX):
            pages.append(key)
    if not pages:
        print(f"  {delivery_prose_placeholder_summary()}")
        return list(_PROSE_PLACEHOLDER_VERDICTS)

    #: «Годен ли прибор» спрашивается РОВНО ОДИН РАЗ, ТАМ, ГДЕ ЕГО ВВОЗЯТ
    #: (урок ADR-1340 п. 8: вторая сеть на одно утверждение прячет снятие
    #: первой и делает мутацию любой из них выживающей). Имя недостающей двери
    #: НАЗЫВАЕТСЯ: «оси нет» и «ленивого словаря нет» — разные починки.
    mod, parser_why = _placeholder_door(runner_file)
    missing = [] if mod is None else [
        a for a in ("prose_placeholder_rows", "LazyCodeVocabulary")
        if not hasattr(mod, a)]
    if mod is None or missing:
        why = parser_why or (f"дверь `{EVIDENCE_PLACEHOLDER_DOOR_REL}` ввезена, "
                             f"но семнадцатой оси "
                             f"({', '.join('`%s`' % a for a in missing)}) в "
                             f"ней НЕТ — заглушки внутри прозы НЕ ИЗМЕРЕНЫ")
        _PROSE_PLACEHOLDER_VERDICTS.append({"state": "unmeasured",
                                            "reason": why})
        print(f"  {delivery_prose_placeholder_summary()}")
        print(f"    НЕ ИЗМЕРЕНО   {why}")
        return list(_PROSE_PLACEHOLDER_VERDICTS)

    #: Словарь «кто производит значение» берётся из дерева ЗАПУЩЕННОГО CLI
    #: (ADR-796) — тем же порядком, что и сама дверь разбора, и он ЛЕНИВ
    #: (ADR-1341): собирается ТОЛЬКО если у набора нашёлся хоть один вопрос о
    #: членстве. Замер #1525 на нагрузке формы ЦИКЛА: строк слабой оси 98,
    #: вопросов к словарю НОЛЬ — каждая отсеялась РАНЬШЕ (ограждённый блок или
    #: форма ссылки на запись), а словарь собирался всё равно: 24 641 имя и
    #: 5650 открытий ВНЕ набора на КАЖДОМ зове гейта. Своей копии правила
    #: сборки у гейта нет ни одной строки; охват по-прежнему объявлен ПРИБОРОМ.
    base = Path(os.path.abspath(runner_file or __file__)).parent
    prober, prober_why = _prose_census(runner_file)
    if prober is None:
        _PROSE_PLACEHOLDER_VERDICTS.append({"state": "unmeasured",
                                            "reason": prober_why})
        print(f"  {delivery_prose_placeholder_summary()}")
        print(f"    НЕ ИЗМЕРЕНО   {prober_why}")
        return list(_PROSE_PLACEHOLDER_VERDICTS)
    produced = mod.LazyCodeVocabulary(
        [base / r for r in prober.DEFAULT_CODE_ROOTS])

    root, root_why = _delivery_repo_root(file_args)
    #: Вершина СПРАШИВАЕТСЯ У СЕРВЕРА и дальше читается НЕИЗМЕНЯЕМЫМ sha
    #: (ADR-1112 п. 4): ссылку по имени эта дверь не читает ни разу, и `git
    #: fetch` здесь ЗАПРЕЩЁН — он сдвинул бы ссылку, на которую в том же
    #: прогоне опираются соседние гейты.
    tip = tip_whence = None
    tip_why = root_why
    if root is not None:
        tip, tip_whence, tip_why = origin_tip_sha(root, branch)

    grown_rows, debt_rows, unmeasured_rows = [], [], []
    #: ФАЗА 1 — всё, что к вершине НЕ ходит: уезжающие байты, КРАТНОСТЬ токенов
    #: и путь внутри дерева. Ни одного вопроса к вершине здесь нет НАМЕРЕННО:
    #: пока он стоя́л внутри этого цикла, дверь платила порождение процесса за
    #: КАЖДУЮ страницу — замер `scripts/origin_tip_read_census.py` на
    #: `origin/main` `9feaa2bf4` назвал её ЕДИНСТВЕННЫМ оставшимся предметом
    #: класса: 4 порождения на 4 страницы.
    judged = []
    for key in pages:
        name = os.path.basename(key)
        try:
            mine = read_delivery_bytes(key)
        except OSError as e:
            unmeasured_rows.append({
                "state": "unmeasured", "page": name,
                "reason": (f"байты уезжающей страницы не прочитаны "
                           f"({type(e).__name__}: {e})")})
            continue
        after, rows_after, why = _prose_placeholder_tally(
            mod, mine, f"уезжающая {name}", produced)
        if after is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": why})
            continue
        if not after:
            continue                     # предмета не несёт — не дело двери
        if tip is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": tip_why})
            continue
        rel = _rel_within(root, key)
        if rel is None:
            unmeasured_rows.append({
                "state": "unmeasured", "page": name,
                "reason": (f"путь {_display_path(key)} не лежит внутри дерева "
                           f"{root} — копию на origin спросить НЕЧЕМ")})
            continue
        judged.append((name, rel, after, rows_after))

    #: ФАЗА 2 — вершина читается ОДНИМ зовом на ВЕСЬ набор, и зов стои́т ВЫШЕ
    #: цикла. Пакетная дверь, позванная об одном пути за раз, стои́т РОВНО
    #: столько же, сколько страница за зов, — и выглядит при этом пакетной,
    #: поэтому меряется МЕСТО зова, а не его имя (урок ADR-1335 п. 4). Своего
    #: чтения git у гейта нет ни одной строки: ЕДИНСТВЕННАЯ пакетная дверь
    #: ADR-1333 отдаёт те же ТРИ исхода, что отдавала однопутевая, — путь ЕСТЬ
    #: и прочитан · пути НЕТ (``b""``, страница НОВАЯ: это ЗАМЕР, а не сбой) ·
    #: НЕ ПРОЧИТАН (``None`` с названной причиной).
    #: Пустой `judged` вершину не спрашивает вовсе, и это НЕ экономия: при
    #: наборе без предмета вне git-дерева `tip` остаётся `None`, а пакетная
    #: дверь печатает `sha[:9]` ДО всякой проверки — зов на пустом наборе уронил
    #: бы дверь `TypeError`-ом там, где судить нечего.
    before_by_rel = cards_on_origin([rel for _n, rel, _a, _r in judged],
                                    root, tip, tip_whence or "") if judged else {}

    #: ФАЗА 3 — сравнение КРАТНОСТЕЙ: множество слепо ко ВТОРОЙ копии того же
    #: токена, номер строки назвал бы ростом обычный переезд текста (ADR-1222).
    for name, rel, after, rows_after in judged:
        raw, whence, why = before_by_rel[rel]
        if raw is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": why})
            continue
        before, _rows_before, why = _prose_placeholder_tally(
            mod, raw, f"origin {name}", produced)
        if before is None:
            unmeasured_rows.append({"state": "unmeasured", "page": name,
                                    "reason": f"сторона «до доставки»: {why}"})
            continue
        for token in sorted(after):
            delta = after[token] - before.get(token, 0)
            lines = [r["line"] for r in rows_after if r["token"] == token]
            if delta > 0:
                grown_rows.append({"state": "grown", "page": name, "rel": rel,
                                   "token": token, "delta": delta,
                                   "before": before.get(token, 0),
                                   "after": after[token], "lines": lines,
                                   "whence": whence})
            else:
                debt_rows.append({"state": "debt", "page": name, "rel": rel,
                                  "token": token, "after": after[token],
                                  "before": before.get(token, 0),
                                  "lines": lines, "whence": whence})

    #: ПУСТОЙ словарь есть НЕ ИЗМЕРЕНО, и вопрос о нём задаётся РОВНО ОДИН РАЗ,
    #: ПОСЛЕ всех фаз — потому что словарь ЛЕНИВ, и до первого вопроса о
    #: членстве он не собран вовсе. «НЕ СОБРАН» и «ПУСТ» — РАЗНЫЕ исходы
    #: (инв. #17): первый значит «у набора вопросов к словарю не было» (ЗАМЕР),
    #: второй — «мерить нечем». На пустом словаре КАЖДЫЙ кандидат стал бы
    #: предметом, то есть дверь отказала бы на ВЕРНОМ состоянии (урок
    #: ADR-1073), поэтому вердикты фаз в этом случае ОТБРАСЫВАЮТСЯ целиком, а
    #: не дополняются причиной. Правило пустоты живёт у двери (`empty_reason`),
    #: своей копии здесь нет.
    vocab_why = produced.empty_reason()
    if vocab_why is not None:
        grown_rows, debt_rows = [], []
        unmeasured_rows = [{"state": "unmeasured", "page": "—",
                            "reason": vocab_why}]

    #: Страница без предмета вердикта не получает — кроме случая, когда она его
    #: УБРАЛА: такую доставку надо НАЗВАТЬ чистой, иначе «починка» и «не судили»
    #: склеятся.
    if pages and not (grown_rows or debt_rows or unmeasured_rows):
        _PROSE_PLACEHOLDER_VERDICTS.append(
            {"state": "clean", "pages": len(pages)})
    _PROSE_PLACEHOLDER_VERDICTS.extend(grown_rows + debt_rows
                                       + unmeasured_rows)
    print(f"  {delivery_prose_placeholder_summary()}")
    #: ВЫБОР ПЕЧАТАЕТСЯ: читатель обязан узнать, СПРАШИВАЛИ ли словарь вообще, —
    #: «вопросов не было» и «спросили, имя нашлось» одинаково дают «чисто», а
    #: цена у них разная на три порядка.
    print(f"    словарь кода: {_prose_vocab_state(produced)}")
    for row in unmeasured_rows:
        print(f"    НЕ ИЗМЕРЕНО   {row['page']}: {row['reason']}")
    for row in debt_rows:
        print(f"    ДАВНИЙ ПРЕДМЕТ {row['page']}: `{row['token']}` ×"
              f"{row['after']} (на origin ×{row['before']}) — долг не этой "
              f"доставки, отказа по нему нет")
    for row in grown_rows:
        print(f"    РАСТИТ ЗАГЛУШКУ В ПРОЗЕ {row['page']}: `{row['token']}` "
              f"×{row['before']} → ×{row['after']}, строки "
              f"{', '.join(str(n) for n in row['lines'])}")

    if grown_rows and allow:
        print("    ⚠️  --allow-prose-placeholder: доставка добавляет заглушку "
              "внутри прозы, это НАЗВАНО, но доставку не остановит")
        return list(_PROSE_PLACEHOLDER_VERDICTS)
    if grown_rows:
        first = grown_rows[0]
        where = "\n".join(
            f"    · строка {n}: `{first['token']}`" for n in first["lines"])
        raise DeliveryGrowsProsePlaceholders(
            f"`{first['token']}` в {first['rel']}: пуш оставил бы на origin "
            f"{len(grown_rows)} ЗАГЛУШК(У/И) ВНУТРИ ПРОЗЫ — первая "
            f"`{first['token']}` ×{first['before']} → ×{first['after']}:\n"
            f"{where}\n"
            f"Мерено дифференциально: уезжающие байты против копии того же "
            f"пути в ВЕРШИНЕ origin/{branch}, спрошенной у СЕРВЕРА "
            f"({first['whence']}); предмет, уже лежащий там, отказа НЕ "
            f"вызывает.\n"
            f"Ось: в позиции доказательства стои́т ЗАГЛАВНОЕ ИМЯ, которого НЕ "
            f"ПРОИЗВОДИТ НИЧТО В СИСТЕМЕ ({_prose_vocab_state(produced)}). "
            f"Вердикт системы (`RED`, `OK`), ссылка на "
            f"запись (`G1232`) и ЦИТАТА улики в ограждённом блоке предметом НЕ "
            f"являются и отказа не вызывают.\n"
            f"Почему это дефект, а не косметика: заглушка есть ЧЕТВЁРТОЕ "
            f"состояние числа, и выглядит оно как ПЕРВОЕ (инв. #17). 15.12 так "
            f"в строке приёмки заказа стояло «Мутации — <подстановка>» вместо "
            f"числа: сессия умерла, не дописав его, и нашёл заглушку ЧЕЛОВЕК "
            f"при чтении, а не гейт. Шестнадцатая ось молчит ВЕРНО — строка не "
            f"есть токен целиком.\n"
            f"Что делать: дописать ЗАМЕР вместо имени — ЛИБО, если имя и есть "
            f"ответ, увести строку в ограждённый блок цитаты. Перемерить одним "
            f"зовом: `python3 scripts/prose_placeholder_census.py "
            f"--repo-root <своё>`.\n"
            f"Осознанный обход — `--allow-prose-placeholder` "
            f"(`SPA_PUSH_ALLOW_PROSE_PLACEHOLDER=1`).")
    return list(_PROSE_PLACEHOLDER_VERDICTS)


def delivery_prose_placeholder_summary() -> str:
    """Одна строка итога по семнадцатой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и страниц в наборе не было».
    """
    if not _PROSE_PLACEHOLDER_VERDICTS:
        if _PROSE_PLACEHOLDER_GATE["called"]:
            return (f"заглушка внутри прозы: страниц "
                    f"`*{EVIDENCE_PLACEHOLDER_SUFFIX}` в наборе нет — судить "
                    f"нечего")
        return "заглушка внутри прозы: гейт не зван НИ РАЗУ"
    grown = [v for v in _PROSE_PLACEHOLDER_VERDICTS if v["state"] == "grown"]
    if grown:
        return (f"заглушка внутри прозы: доставка РАСТИТ {len(grown)} "
                f"токен(а/ов) — следующий цикл прочтёт имя как замер")
    unmeasured = [v for v in _PROSE_PLACEHOLDER_VERDICTS
                  if v["state"] == "unmeasured"]
    if unmeasured:
        return (f"заглушка внутри прозы: НЕ ИЗМЕРЕНО ({len(unmeasured)} "
                f"причин(а)) — доставку не держит, но и «чисто» это не значит")
    debt = [v for v in _PROSE_PLACEHOLDER_VERDICTS if v["state"] == "debt"]
    if debt:
        return (f"заглушка внутри прозы: НЕ УХУДШЕНА (давних предметов "
                f"{len(debt)}, они не этой доставки)")
    return "заглушка внутри прозы: нет ни одной в уезжающих байтах"


DANGLING_SUCCESSOR_EXIT = 24

#: Прибор ADR-1243 — ЕДИНСТВЕННАЯ дверь разбора цепи преемников. Своей копии
#: здесь нет НАМЕРЕННО: правило непростое (что есть заголовок заказа ВООБЩЕ ·
#: где кончается тело · что есть ПРИТЯЗАНИЕ на преемника · где граница
#: предложения, и звёздочки после точки в неё входят). Разойдись копия с
#: прибором — гейт пускал бы через себя ровно те висячие ссылки, из-за которых
#: понадобился.
SUCCESSOR_CENSUS_REL = "scripts/order_successor_reference_census.py"

_SUCCESSOR_VERDICTS: list = []
_SUCCESSOR_GATE: dict = {"called": False}


class DeliveryGrowsDanglingSuccessors(RuntimeError):
    """Доставка обрывает цепь преемников тетради."""


def _successor_census(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННУЮ дверь разбора цепи преемников → ``(модуль, причина)``.

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI (ADR-796), как у соседей: судья и
    его инструмент приходят из одного дерева, иначе «что уедет» и «чем мерено»
    разошлись бы молча.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / SUCCESSOR_CENSUS_REL
    try:
        spec = _ilu.spec_from_file_location("_successor_census_for_gate", path)
        if spec is None or spec.loader is None:
            return None, (f"прибор цепи `{SUCCESSOR_CENSUS_REL}` не ввезён из "
                          f"{base} — цепь преемников НЕ ИЗМЕРЕНА")
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        return None, (f"прибор цепи `{SUCCESSOR_CENSUS_REL}` не ввезён "
                      f"({type(e).__name__}: {e}) — цепь преемников НЕ "
                      f"ИЗМЕРЕНА")
    for attr in ("verdict", "_order_door", "has_findings"):
        if not hasattr(mod, attr):
            return None, (f"прибор `{SUCCESSOR_CENSUS_REL}` ввезён, но двери "
                          f"разбора (`{attr}`) в нём НЕТ — цепь преемников НЕ "
                          f"ИЗМЕРЕНА")
    return mod, None


def _successor_verdict(mod, raw: bytes, source: str) -> tuple:
    """``(вердикт прибора | None, причина)``; разбор — ЕДИНСТВЕННОЙ дверью.

    Байты декодируются РОВНО ОДИН раз и БЕЗ подстановки символов: `errors=
    "replace"` дал бы разбор КАЛЕКИ, а вердикт о нём читался бы как вердикт о
    тетради. Дверь разбора ЗАГОЛОВКОВ прибор добывает сам из своего каталога —
    гейт её не выдумывает и не подменяет.
    """
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return None, f"байты {source} не декодируются как UTF-8 ({e})"
    door, door_why = mod._order_door(
        Path(os.path.abspath(mod.__file__)).parent)
    if door is None:
        return None, door_why
    return mod.verdict(text, source=source, door=door), None


def _dangling_pairs(v: dict) -> set:
    """``{(заглушка, названный преемник)}`` — пары с ОБОРВАННОЙ ссылкой.

    Тождество — ПАРА, а не номер строки и не кратность упоминания, и у каждой
    альтернативы ошибка своя. Номер строки назвал бы РОСТОМ обычный переезд
    текста (тетрадь переезжает каждым архивированием). Кратность здесь ничего
    не добавляет: второе упоминание ТОЙ ЖЕ пары есть тот же один оборванный
    указатель, а не второй, — и в этом отличие от двери ADR-1239, где второй
    токен есть второй неотвеченный блок. Пара же несёт личность ОБОИХ концов,
    поэтому «G1118 перестала врать про G1120, зато соврала про G1121» видно.
    """
    return {(row["number"], miss) for row in v["dangling"]
            for miss in row["missing"]}


def enforce_delivery_order_successor_exists(
        file_args: list, allow: bool = False,
        runner_file: Optional[str] = None, branch: str = "main") -> list:
    """Заглушка снятого заказа не вправе ссылаться на преемника, которого НЕТ.

    Предмет опознаётся по уезжающим БАЙТАМ, а не по имени файла: судится любая
    карточка трекера, чей текст несёт хотя бы один заголовок `### Заказ
    G<номер>`. Список путей здесь был бы той же ошибкой, что константа охвата
    у прибора ADR-1217 (ADR-1219): вопрос «а в другой тетради?» нельзя было бы
    задать.

    Мерка ДИФФЕРЕНЦИАЛЬНАЯ, и это несущая половина: замер 11.12 на чистом
    `origin/main` нашёл в тетради ШЕСТЬ висячих ссылок, поэтому порог «висячих
    нет» запер бы ЧУЖУЮ починку краснотой на ВЕРНОМ состоянии — урок ADR-1073.
    Судится разница: пары «заглушка → ненайденный преемник» в уезжающих байтах
    против тех же пар в копии ТОГО ЖЕ пути на `origin/<branch>`.

    Осей ДВЕ, и вторая не схлопывается в первую: тетрадь может остаться БЕЗ
    ЕДИНОГО живого заказа — ровно то, что сессия #1404 доставила на origin.
    Висячая ссылка и сиротство случились в тот день вместе, но осиротеть
    тетрадь может и от заглушки, которая преемника не называет вовсе.

    Исходы различимы (инв. #17): ЦЕПЬ ЦЕЛА · ДОСТАВКА ОБРЫВАЕТ (отказ, с
    заглушкой, названным преемником и строкой) · ДАВНИЙ ОБРЫВ (назван,
    доставку НЕ держит) · НЕ ИЗМЕРЕНО с названной причиной (доставку не
    держит — тот же названный выбор, что у десятой…шестнадцатой двери: сбой
    git остановил бы доставку КОДА, ничего не измерив).
    """
    _SUCCESSOR_VERDICTS.clear()
    _SUCCESSOR_GATE["called"] = True

    cards = []
    for fa in file_args:
        key = _delivery_abs(fa)
        rel = key.replace(os.sep, "/")
        if not any(f"/{p}" in rel or rel.startswith(p)
                   for p in TRACKER_PREFIXES):
            continue
        if not rel.endswith(".md"):
            continue
        if os.path.basename(rel) in GENERATED_TRACKER_DOCS:
            continue                      # производный индекс цепи заказов не несёт
        cards.append(key)
    if not cards:
        print(f"  {delivery_order_successor_summary()}")
        return list(_SUCCESSOR_VERDICTS)

    mod, parser_why = _successor_census(runner_file)
    if mod is None:
        _SUCCESSOR_VERDICTS.append({"state": "unmeasured",
                                    "reason": parser_why})
        print(f"  {delivery_order_successor_summary()}")
        print(f"    НЕ ИЗМЕРЕНО   {parser_why}")
        return list(_SUCCESSOR_VERDICTS)

    root, root_why = _delivery_repo_root(file_args)
    #: Вершина СПРАШИВАЕТСЯ У СЕРВЕРА и дальше читается НЕИЗМЕНЯЕМЫМ sha
    #: (ADR-1112 п. 4): ссылку по имени эта дверь не читает ни разу, и `git
    #: fetch` здесь ЗАПРЕЩЁН — он сдвинул бы `refs/remotes/origin/<ветка>`, на
    #: которую в том же прогоне опираются соседние гейты.
    tip = tip_whence = None
    tip_why = root_why
    if root is not None:
        tip, tip_whence, tip_why = origin_tip_sha(root, branch)

    grown_rows, debt_rows, unmeasured_rows, no_orders, judged = \
        [], [], [], [], []
    for key in cards:
        name = os.path.basename(key)
        try:
            mine = read_delivery_bytes(key)
        except OSError as e:
            unmeasured_rows.append({
                "state": "unmeasured", "card": name,
                "reason": (f"байты уезжающей карточки не прочитаны "
                           f"({type(e).__name__}: {e})")})
            continue
        after, why = _successor_verdict(mod, mine, f"уезжающая {name}")
        if after is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": why})
            continue
        #: «Заказов не несёт» — СВОЙ исход, а не «цепь цела»: обычная карточка
        #: трекера тетрадью не является, и объявить её цепь целой значило бы
        #: сказать о замере, которого не было (инв. #17).
        if after.get("headings") in (None, 0):
            no_orders.append({"state": "no_orders", "card": name})
            continue
        judged.append(name)
        if tip is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": tip_why})
            continue
        rel = _rel_within(root, key)
        if rel is None:
            unmeasured_rows.append({
                "state": "unmeasured", "card": name,
                "reason": (f"путь {_display_path(key)} не лежит внутри дерева "
                           f"{root} — копию на origin спросить НЕЧЕМ")})
            continue
        raw, whence, why = card_on_origin(rel, root, tip, tip_whence or "")
        if raw is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": why})
            continue
        before, why = _successor_verdict(mod, raw, f"origin {name}")
        if before is None:
            unmeasured_rows.append({"state": "unmeasured", "card": name,
                                    "reason": f"сторона «до доставки»: {why}"})
            continue
        was, now = _dangling_pairs(before), _dangling_pairs(after)
        for stub, miss in sorted(now):
            row = next(r for r in after["dangling"] if r["number"] == stub)
            payload = {"card": name, "rel": rel, "stub": stub,
                       "successor": miss, "line": row["line"],
                       "whence": whence}
            if (stub, miss) in was:
                debt_rows.append({"state": "debt", **payload})
            else:
                grown_rows.append({"state": "grown", **payload})
        #: Сиротство судится ТОЛЬКО как РОСТ: тетрадь, пришедшая осиротевшей,
        #: есть чужой долг, и отказ по нему запер бы починку — ту самую, что
        #: пишет новый живой заказ.
        if after["orphaned"]:
            payload = {"card": name, "rel": rel, "stub": None,
                       "successor": None, "line": None, "whence": whence}
            if before.get("orphaned"):
                debt_rows.append({"state": "debt_orphaned", **payload})
            else:
                grown_rows.append({"state": "orphaned", **payload})

    #: Карточка, у которой обрывов НЕТ, вердикта не получает — кроме случая,
    #: когда их не стало: такую доставку надо НАЗВАТЬ чистой, иначе «починка» и
    #: «не судили» склеятся.
    if judged and not (grown_rows or debt_rows or unmeasured_rows):
        _SUCCESSOR_VERDICTS.append({"state": "clean", "cards": len(judged)})
    _SUCCESSOR_VERDICTS.extend(grown_rows + debt_rows + unmeasured_rows
                               + no_orders)
    print(f"  {delivery_order_successor_summary()}")
    for row in no_orders:
        print(f"    НЕ ТЕТРАДЬ    {row['card']}: заголовков заказа не несёт — "
              f"судить нечего, и «цепь цела» о ней НЕ сказано")
    for row in unmeasured_rows:
        print(f"    НЕ ИЗМЕРЕНО   {row['card']}: {row['reason']}")
    for row in debt_rows:
        if row["state"] == "debt_orphaned":
            print(f"    ДАВНЕЕ СИРОТСТВО {row['card']}: живого заказа не было "
                  f"и на origin — долг не этой доставки, отказа по нему нет")
        else:
            print(f"    ДАВНИЙ ОБРЫВ  {row['card']}: {row['stub']} → "
                  f"{row['successor']} (так же и на origin) — долг не этой "
                  f"доставки, отказа по нему нет")
    for row in grown_rows:
        if row["state"] == "orphaned":
            print(f"    ОСИРОТИТ      {row['card']}: на origin живой заказ "
                  f"ЕСТЬ, а в уезжающих байтах — НИ ОДНОГО")
        else:
            print(f"    ОБРЫВАЕТ ЦЕПЬ {row['card']}: заглушка {row['stub']} "
                  f"(строка {row['line']}) называет преемника "
                  f"{row['successor']}, которого в тетради НЕТ")

    if grown_rows and allow:
        print("    ⚠️  --allow-dangling-successor: доставка обрывает цепь "
              "преемников, это НАЗВАНО, но доставку не остановит")
        return list(_SUCCESSOR_VERDICTS)
    if grown_rows:
        first = grown_rows[0]
        if first["state"] == "orphaned":
            what = (f"{first['rel']}: пуш оставил бы тетрадь БЕЗ ЕДИНОГО "
                    f"живого заказа — заголовка формы `### Заказ G<номер> "
                    f"(следующему циклу)` в уезжающих байтах НЕТ ни одного, "
                    f"а на origin он ЕСТЬ")
        else:
            what = (f"{first['rel']}: пуш оставил бы на origin "
                    f"{len(grown_rows)} оборванн(ую/ых) ссылк(у/и) на "
                    f"преемника — первая: заглушка {first['stub']} (строка "
                    f"{first['line']}) называет {first['successor']}, "
                    f"а заголовка `### Заказ {first['successor']}` в тетради "
                    f"НЕТ ни в одной форме")
        raise DeliveryGrowsDanglingSuccessors(
            f"{what}\n"
            f"Мерено дифференциально: уезжающие байты против копии того же "
            f"пути в ВЕРШИНЕ origin/{branch}, спрошенной у СЕРВЕРА "
            f"({first['whence']}); обрыв, уже лежащий там, отказа НЕ "
            f"вызывает (замер 11.12 — их ШЕСТЬ).\n"
            f"Почему это дефект, а не косметика: по этой ссылке следующий цикл "
            f"и находит, что ему делать. 10.12 мёртвая сессия сняла тело "
            f"заказа в архив и НЕ НАПИСАЛА замену: заглушка G1193 объявляла "
            f"«живой заказ — G1194 ниже», `grep` по G1194 давал НОЛЬ, и "
            f"карточка приказа осталась без единого живого заказа.\n"
            f"Соседи молчат ВЕРНО: прибор ADR-1220 судит КРАТНОСТЬ и ТЕЛО, а "
            f"не СУЩЕСТВОВАНИЕ адресата; `guard_card_section_loss` — «раздел "
            f"не потерян» (у него сменился АДРЕС); пин байтов (ADR-774) — "
            f"«байты не подменились»; заглушка в доказательстве (ADR-1239), "
            f"колонка реестра, строка доски и перепись — другие проекции. И "
            f"СЧЁТ заголовков тоже молчит: заголовок становится заглушкой, "
            f"итог не меняется.\n"
            f"Что делать: написать преемника заголовком объявленной формы — "
            f"ЛИБО убрать из заглушки ссылку на того, кого нет. Проверить "
            f"одним зовом: `python3 scripts/"
            f"order_successor_reference_census.py --card <тетрадь>`.\n"
            f"Осознанный обход — `--allow-dangling-successor` "
            f"(`SPA_PUSH_ALLOW_DANGLING_SUCCESSOR=1`).")
    return list(_SUCCESSOR_VERDICTS)


def delivery_order_successor_summary() -> str:
    """Одна строка итога по семнадцатой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и карточек трекера в наборе не
    было». Склеить их — тот же дефект, что склеить «не измерено» со «сверено».
    """
    if not _SUCCESSOR_VERDICTS:
        if _SUCCESSOR_GATE["called"]:
            return ("цепь преемников: карточек трекера в наборе нет — судить "
                    "нечего")
        return "цепь преемников: гейт не зван НИ РАЗУ"
    if all(v["state"] == "no_orders" for v in _SUCCESSOR_VERDICTS):
        return (f"цепь преемников: карточки в наборе есть "
                f"({len(_SUCCESSOR_VERDICTS)}), но заказов не несёт ни одна — "
                f"судить нечего")
    grown = [v for v in _SUCCESSOR_VERDICTS
             if v["state"] in ("grown", "orphaned")]
    if grown:
        return (f"цепь преемников: доставка ОБРЫВАЕТ {len(grown)} — следующий "
                f"цикл не найдёт, что ему делать")
    unmeasured = [v for v in _SUCCESSOR_VERDICTS
                  if v["state"] == "unmeasured"]
    if unmeasured:
        return (f"цепь преемников: НЕ ИЗМЕРЕНО ({len(unmeasured)} причин(а)) "
                f"— доставку не держит, но и «чисто» это не значит")
    debt = [v for v in _SUCCESSOR_VERDICTS
            if v["state"] in ("debt", "debt_orphaned")]
    if debt:
        return (f"цепь преемников: НЕ УХУДШЕНА (давних обрывов {len(debt)}, "
                f"они не этой доставки)")
    return "цепь преемников: цела в уезжающих байтах"


# ── ДВАДЦАТЬ ПЕРВАЯ ДВЕРЬ СЕМЕЙСТВА: ССЫЛКА ВПЕРЁД ИЗ АРХИВА (ADR-1330) ──────
ARCHIVE_FORWARD_EXIT = 27

#: Прибор ADR-1329 — ЕДИНСТВЕННАЯ дверь разбора ссылок ВПЕРЁД. Своей копии
#: здесь нет НАМЕРЕННО: правило непростое (что есть ПРЕТЕНЗИЯ объявленной формы ·
#: где её АДРЕС · что есть ЦИТАТА формы · чем «висячая» отличается от «не тот
#: адрес»), и у прибора оно уже ошибалось ТРИЖДЫ в РАЗНЫЕ стороны (ADR-1329
#: п. 4). Разойдись копия с прибором — гейт пускал бы через себя ровно те
#: ссылки, из-за которых понадобился.
ARCHIVE_FORWARD_CENSUS_REL = "scripts/archive_forward_reference_census.py"

_ARCHIVE_FORWARD_VERDICTS: list = []
_ARCHIVE_FORWARD_GATE: dict = {"called": False}


class DeliveryGrowsArchiveForwardRefs(RuntimeError):
    """Доставка оставила бы на origin ссылку ВПЕРЁД, ведущую в пустоту."""


def _archive_forward_census(runner_file: Optional[str] = None):
    """Ввозит ЕДИНСТВЕННУЮ дверь разбора ссылок вперёд → ``(модуль, причина)``.

    Прибор берётся из дерева ЗАПУЩЕННОГО CLI (ADR-796), как у соседей: судья и
    его инструмент приходят из одного дерева, иначе «что уедет» и «чем мерено»
    разошлись бы молча.
    """
    import importlib.util as _ilu

    base = Path(os.path.abspath(runner_file or __file__)).parent
    path = base / ARCHIVE_FORWARD_CENSUS_REL
    try:
        spec = _ilu.spec_from_file_location("_archive_forward_for_gate", path)
        if spec is None or spec.loader is None:
            return None, (f"прибор ссылок вперёд `{ARCHIVE_FORWARD_CENSUS_REL}`"
                          f" не ввезён из {base} — ссылки вперёд НЕ ИЗМЕРЕНЫ")
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:                        # noqa: BLE001 — причина важнее
        return None, (f"прибор ссылок вперёд `{ARCHIVE_FORWARD_CENSUS_REL}` не "
                      f"ввезён ({type(e).__name__}: {e}) — ссылки вперёд НЕ "
                      f"ИЗМЕРЕНЫ")
    for attr in ("verdict", "headings", "_successor_door", "ARCHIVE_GLOB",
                 "NOTEBOOK_REL"):
        if not hasattr(mod, attr):
            return None, (f"прибор `{ARCHIVE_FORWARD_CENSUS_REL}` ввезён, но "
                          f"двери разбора (`{attr}`) в нём НЕТ — ссылки вперёд "
                          f"НЕ ИЗМЕРЕНЫ")
    return mod, None


def _forward_decode(raw: bytes, source: str) -> tuple:
    """``(текст | None, причина)``. Декодирование РОВНО ОДИН раз и БЕЗ подстановки.

    `errors="replace"` дал бы разбор КАЛЕКИ, а вердикт о нём читался бы как
    вердикт о странице. Нечитаемые байты — НЕ пустой текст, а названная
    причина (инв. #17): пустой текст прошёл бы разбор и дал «претензий 0».
    """
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError as e:
        return None, f"байты {source} не декодируются как UTF-8 ({e})"


def _forward_key(row: dict) -> tuple:
    """ЕДИНСТВЕННАЯ дверь тождества находки → ``(страница, номер)``.

    Своей копии у классификации нет НАМЕРЕННО, и это находка МУТАЦИИ M4 (замер
    21.12): пока правило жило в ДВУХ местах — здесь и строкой
    `if (row["archive"], row["number"]) in was` — мутация, сменившая тождество в
    ОДНОМ из них, делала дверь внутренне противоречивой: `was` собиралось по
    одному правилу, а принадлежность спрашивалась по другому. Мутант при этом
    ВЫЖИВАЛ у объявленного убийцы, потому что отказ всё равно приходил — но по
    НЕВЕРНОЙ причине. Два объявления одного правила суть два правила.
    """
    return (row["archive"], row["number"])


def _forward_finding_keys(v: dict) -> set:
    """``{(архив, номер)}`` — ссылки вперёд, ведущие НЕ ТУДА.

    Тождество — ПАРА «страница + номер», и у каждой альтернативы ошибка своя.
    **Номер строки** назвал бы РОСТОМ обычный переезд текста: архив дописывают
    каждым циклом, и все ссылки ниже съезжают. **Кратность** здесь ничего не
    добавляет — второе предложение о ТОМ ЖЕ номере в ТОМ ЖЕ архиве есть тот же
    один сломанный указатель, а не второй (в отличие от двери ADR-1239, где
    второй токен есть второй неотвеченный блок).

    **РОД в тождество НЕ входит, и это НАЗВАННЫЙ выбор.** Включи его — и
    починка наполовину (`dangling` → `misaddressed`: номер нашёлся, но в
    соседнем архиве) читалась бы как НОВАЯ находка, то есть отказ пришёл бы на
    УЛУЧШЕНИИ. Ошибаться эта мерка обязана в сторону «не держать чужую
    починку» (урок ADR-1073), а не в сторону лишнего отказа.
    """
    return {_forward_key(row)
            for row in v["dangling"] + v["misaddressed"]}


def _forward_tail(abs_path: str, *patterns: str) -> str:
    """Хвост пути длиной в число компонент одного из ОБЪЯВЛЕННЫХ образцов.

    Нужен ровно там, где корень дерева НЕ ОПРЕДЕЛЁН (git в дереве нет): без
    него страница, которая ПО ИМЕНИ есть архив охвата, молча выпадала бы из
    предмета, и «судить нечего» подменило бы «НЕ ИЗМЕРЕНО» (инв. #17, замер
    21.12 — дефект первой редакции двери, найденный собственной сценой).
    Ни один образец не подошёл ⇒ путь отдаётся целиком: угадывать длину
    хвоста хуже, чем назвать то, что есть.
    """
    parts = abs_path.replace(os.sep, "/").strip("/").split("/")
    for pattern in patterns:
        depth = pattern.count("/") + 1
        if len(parts) < depth:
            continue
        tail = "/".join(parts[-depth:])
        if _forward_scope_match(tail, pattern) or tail == pattern:
            return tail
    return abs_path.replace(os.sep, "/")


def _forward_scope_match_any(rel: str, globs) -> bool:
    """Подошёл ли путь ХОТЯ БЫ ОДНОМУ образцу ОХВАТА (ADR-1332).

    Охват у гейта — НАБОР образцов, а не один: до ADR-1332 он был константой
    `ARCHIVE_GLOB`, и 66 претензий объявленной формы (замер #1515: всего 107
    против 41 в прежнем охвате) не судил в момент доставки НИКТО. «Хотя бы
    один» — не послабление: член охвата добавляет СТРАНИЦЫ в предмет, а не
    снимает их, поэтому любое ИЛИ здесь только расширяет судимое.
    """
    return any(_forward_scope_match(rel, g) for g in globs)


def _forward_scope_match(rel: str, glob: str) -> bool:
    """Лежит ли относительный путь в ОБЪЯВЛЕННОМ охвате прибора ADR-1329.

    Охват объявлен прибором как `glob` для `Path.glob`, а здесь судится дерево
    GIT — объект, по которому `Path.glob` ходить не умеет. Поэтому выражение
    читается `fnmatch`-ем, а условие «число компонент совпало» воспроизводит
    ровно то свойство `Path.glob`, которого у `fnmatch` нет: `*` НЕ переходит
    через `/`. Это ЧТЕНИЕ чужого охвата, а не второе правило охвата — что
    оба чтения дают одно и то же множество, меряется положительным контролем
    на НАСТОЯЩЕМ дереве (`test_delivery_archive_forward_ref.py`), а не
    утверждается прозой.
    """
    return (fnmatch.fnmatchcase(rel, glob)
            and rel.count("/") == glob.count("/"))


def _forward_glob_prefix(glob: str) -> str:
    """Буквальная голова охвата — каталог, который достаточно перечислить.

    `git ls-tree` подстановку в pathspec НЕ выполняет (замер 21.12: с
    `docs/journal/CARD-archive-*.md` он молча отдал ПУСТО, и гейт объявил «НЕ
    ИЗМЕРЕНО» там, где архивов тридцать). Поэтому перечисляется каталог, а
    отбор идёт :func:`_forward_scope_match`-ем. Головы нет ⇒ перечисляется
    всё дерево: это дороже, но честнее, чем выдумать каталог.
    """
    head = []
    for part in glob.split("/")[:-1]:
        if any(ch in part for ch in "*?["):
            break
        head.append(part)
    return "/".join(head) + "/" if head else ""


def _forward_origin_archives(root, globs, tip: str) -> tuple:
    """``([относительные пути], причина)`` — архивы охвата в ВЕРШИНЕ origin.

    Спрашивается у НЕИЗМЕНЯЕМОГО sha, уже спрошенного у СЕРВЕРА (ADR-1112
    п. 4): ни одной ссылки ПО ИМЕНИ эта дверь не читает, и `git fetch` здесь
    ЗАПРЕЩЁН — он сдвинул бы `refs/remotes/origin/<ветка>`, на которую в том же
    прогоне опираются соседние гейты.

    Пустой список — НЕ «архивов нет»: он значит, что охват не нашёл ни одного
    члена, и вопрос «что здесь ЯВЛЯЕТСЯ архивом» остаётся НЕ ИЗМЕРЕННЫМ. Ровно
    поэтому отдаётся причина, а не `[]` молча.
    """
    #: Головы ВСЕХ образцов охвата (ADR-1332). Перечисляется объединение: один
    #: `ls-tree` на каталог-голову, а отбор идёт `_forward_scope_match_any`-ем.
    #: Пустая голова хотя бы у одного образца (`docs/STATE.md` головы не имеет
    #: вовсе) означает перечисление всего дерева — дороже, но честнее, чем
    #: выдумать каталог.
    prefixes = []
    for g in globs:
        p = _forward_glob_prefix(g)
        if p == "":
            prefixes = []
            break
        if p not in prefixes:
            prefixes.append(p)
    cmd = ["ls-tree", "-r", "--name-only", tip]
    if prefixes:
        cmd += ["--"] + prefixes
    raw = _git_bytes(cmd, root)
    if raw is None:
        return None, (f"перечень архивов охвата `{','.join(globs)}` в вершине "
                      f"{tip[:9]} НЕ ПРОЧИТАН — сторона «до доставки» НЕ "
                      f"ИЗМЕРЕНА")
    names = [line for line in raw.decode("utf-8", "replace").splitlines()
             if line.strip() and _forward_scope_match_any(line.strip(), globs)]
    #: Перечень ПУСТ — это ЗАМЕР НУЛЯ, а не сбой: `ls-tree` ответил, и в
    #: вершине архивов охвата действительно нет. Объявить это «не измерено»
    #: значило бы пропустить РОВНО тот случай, ради которого дверь написана, —
    #: архив, РОЖДАЮЩИЙСЯ этой доставкой и уже врущий (сцена
    #: `test_a_brand_new_archive_with_a_dangling_claim_is_growth`). Сбой
    #: чтения — ветка ВЫШЕ, и у неё своя причина.
    return sorted(names), None


def _forward_scope_candidates(file_args: list) -> list:
    """`*.md`-пути набора, которые МОГЛИ БЫ оказаться в охвате.

    Грубая мерка НАМЕРЕННО: она нужна ровно для одного вопроса — «молчать ли,
    когда прибор не ввезён». Точный охват объявляет сам прибор, и подменять
    его своей копией здесь значило бы завести вторую копию правила.
    """
    out = []
    for fa in file_args:
        rel = _delivery_abs(fa).replace(os.sep, "/")
        if rel.endswith(".md"):
            out.append(rel)
    return out


def enforce_delivery_archive_forward_reference(
        file_args: list, allow: bool = False,
        runner_file: Optional[str] = None, branch: str = "main",
        scope: Optional[str] = None) -> list:
    """Ссылка ВПЕРЁД из архива не вправе вести в пустоту ПОСЛЕ этого пуша.

    Девятнадцатая дверь (ADR-1243) судит цепь ВНУТРИ тетради: заглушка назвала
    преемника, которого в тетради нет. Эта судит ОБРАТНОЕ направление —
    претензию, написанную В АРХИВЕ про то, где лежит живой заказ («живой заказ
    — **G1281** в карточке»), и у неё ДВА конца в РАЗНЫХ файлах, поэтому ни
    один сосед её не видит ПО ПОСТРОЕНИЮ.

    Авария 21.12 (ADR-1329): мёртвая сессия сняла тело заказа в архив, дописала
    архиву «живой заказ — G1280 в карточке» и УМЕРЛА, не написав G1280 нигде.
    Ротация доставлена НАПОЛОВИНУ, а молчали ВСЕ: пин байтов (ADR-774) сверил
    ту же претензию с ней же, гейт разбора (ADR-886/1200) молчал верно (`*.md`
    не объявлял себя Python), двойник заголовка (ADR-1220) судит КРАТНОСТЬ,
    цепь преемников (ADR-1243) смотрит ТОЛЬКО внутрь тетради, а счёт
    заголовков не меняется вовсе. Класс находился ПРОГОНОМ прибора — ровно та
    разница, которую закрывали ADR-889, ADR-1060, ADR-1073, ADR-1112, ADR-1220
    и ADR-1239.

    **Вопрос — про origin ПОСЛЕ доставки, а НЕ про дерево, и это несущая
    половина.** У претензии два конца в РАЗНЫХ файлах, поэтому «починено в
    рабочем дереве» ничего не значит: архив, пересобранный рядом и НЕ
    включённый в `--files`, на origin не попадёт. Вселенная разрешения
    собирается так: архивы охвата и тетрадь берутся из ВЕРШИНЫ origin, а те из
    них, что УЕЗЖАЮТ в наборе, подменяются уезжающими БАЙТАМИ (ЕДИНСТВЕННОЙ
    дверью `read_delivery_bytes`, ADR-774 — своего чтения нет ни одного).

    **Мерка ДИФФЕРЕНЦИАЛЬНАЯ.** Замер 21.12 на чистом `origin/main` нашёл ТРИ
    записи «о ПРОШЛОМ НЕ ТОТ АДРЕС» и СЕМЬ претензий без названного адреса,
    поэтому порог «находок нет» запер бы ЧУЖУЮ починку краснотой на ВЕРНОМ
    состоянии (урок ADR-1073). Давняя находка НАЗЫВАЕТСЯ и доставку НЕ держит.

    **Исходы различимы** (инв. #17): ВЕДЁТ КУДА ПОСЛАЛИ · ДОСТАВКА РАСТИТ
    (отказ, с архивом, номером, строкой и предложением) · ДАВНЯЯ НАХОДКА
    (названа, не держит) · НЕ ИЗМЕРЕНО с названной причиной (не держит — тот
    же названный выбор, что у десятой…девятнадцатой двери: сбой git остановил
    бы доставку КОДА, ничего не измерив). Отдельно различимы «судить нечего»
    (ни архива, ни тетради в наборе) и «судили, чисто».

    **ОХВАТ ПРЕДМЕТА — ВХОД, а не КОНСТАНТА (ADR-1332).** До 21.12 гейт читал
    `mod.ARCHIVE_GLOB`, то есть ОДИН образец, и 66 претензий объявленной формы
    за этим охватом не судил в момент доставки НИКТО (замер #1514, заказ G1283
    п. 4: `docs/journal/2026-W*.md` 51 · `docs/decisions/*.md` 11 ·
    `.claude/rules/*.md` 3 · `docs/STATE.md` ЗАМЕР НУЛЯ). ADR-1331 сделал
    входом ВСЕЛЕННУЮ РАЗРЕШЕНИЯ — другой вопрос того же прибора; ПРЕДМЕТ
    остался константой. Цена расширения ИЗМЕРЕНА #1515 и названа в ADR-1332:
    претензий 41 → **107**, страниц 30 → **1250**, СТОЯЧИХ находок **0** (то
    есть ни одного нового отказа сегодня), о ПРОШЛОМ 3 → **4** — названный
    долг, доставку НЕ держащий (мерка ДИФФЕРЕНЦИАЛЬНАЯ, урок ADR-1073).
    Умолчание — `mod.GATE_DEFAULT_GLOBS`, ПРОИЗВОДНОЕ от `SURFACE_GLOBS`
    (первый член — САМ `ARCHIVE_GLOB`, второй копии строки нет) вычитанием
    `PRICED_OUT_OF_GATE_DEFAULT`: `docs/decisions/*.md` приносит 11 претензий
    и НОЛЬ находок, а гейт дорожает 4,4 с → 30,6 с (61 → 1250 страниц
    вершины) — цена НАЗВАНА у самого списка, член остаётся доступен входом.
    Вход — `--archive-forward-scope`
    (`SPA_PUSH_ARCHIVE_FORWARD_SCOPE`), и **ВЫБОР ПЕЧАТАЕТСЯ**: молча
    подставить охват хуже ошибки — читатель не узнает, о чьих страницах ему
    ответили. Разбор — ЕДИНСТВЕННОЙ дверью `mod.parse_scope`, своей копии нет
    ни одной; вход, не назвавший НИ ОДНОГО образца, — **НЕ ИЗМЕРЕНО** с
    причиной, а не молчаливый возврат к умолчанию.
    """
    _ARCHIVE_FORWARD_VERDICTS.clear()
    _ARCHIVE_FORWARD_GATE["called"] = True

    mod, parser_why = _archive_forward_census(runner_file)
    if mod is None:
        #: Прибора нет ⇒ даже «что есть архив» спросить НЕЧЕМ. Короткое
        #: замыкание «в наборе нет архивов» здесь было бы подменой: охват
        #: объявляет сам прибор, и без него молчание неотличимо от чистоты.
        if _forward_scope_candidates(file_args):
            _ARCHIVE_FORWARD_VERDICTS.append({"state": "unmeasured",
                                              "reason": parser_why})
            print(f"  {delivery_archive_forward_summary()}")
            print(f"    НЕ ИЗМЕРЕНО   {parser_why}")
        else:
            print(f"  {delivery_archive_forward_summary()}")
        return list(_ARCHIVE_FORWARD_VERDICTS)

    #: ОХВАТ — ВХОД (ADR-1332), и ВЫБОР ПЕЧАТАЕТСЯ. Разбор ЕДИНСТВЕННОЙ дверью
    #: прибора: своя копия означала бы, что гейт судит ДРУГОЕ множество
    #: страниц, чем прибор, которым его велено перемерять.
    if scope is None:
        globs = tuple(mod.GATE_DEFAULT_GLOBS)
        scope_whence = "умолчание"
    else:
        globs, scope_why = mod.parse_scope(scope)
        scope_whence = "вход"
        if globs is None:
            _ARCHIVE_FORWARD_VERDICTS.append({"state": "unmeasured",
                                              "reason": scope_why})
            print(f"  {delivery_archive_forward_summary()}")
            print(f"    НЕ ИЗМЕРЕНО   {scope_why}")
            return list(_ARCHIVE_FORWARD_VERDICTS)
    print(f"  охват предмета ({scope_whence}): {','.join(globs)}")
    notebook_rel = mod.NOTEBOOK_REL
    root, root_why = _delivery_repo_root(file_args)

    #: Кто из набора участвует в разрешении. Архив опознаётся ОБЪЯВЛЕННЫМ
    #: охватом прибора (это граница ОХВАТА, а не замер пустоты за ним),
    #: тетрадь — уезжающими БАЙТАМИ: список путей был бы той же ошибкой, что
    #: константа охвата у прибора ADR-1217 (ADR-1219).
    mine: dict = {}
    archives_mine, notebook_mine, extra_notebooks = [], None, []
    unmeasured_rows: list = []
    for fa in file_args:
        key = _delivery_abs(fa)
        rel = _rel_within(root, key) if root is not None else None
        inside = rel is not None
        if rel is None:
            #: Корня нет ⇒ относительного пути нет, но предмет опознать надо:
            #: иначе дерево без git молча выпадало бы из охвата с вердиктом
            #: «судить нечего» вместо «НЕ ИЗМЕРЕНО».
            rel = _forward_tail(key, *globs, notebook_rel)
        if not rel.endswith(".md"):
            continue
        is_archive = _forward_scope_match_any(rel, globs)
        is_tracker = any(f"/{p}" in rel or rel.startswith(p)
                         for p in TRACKER_PREFIXES) and \
            os.path.basename(rel) not in GENERATED_TRACKER_DOCS
        if not (is_archive or is_tracker):
            continue
        try:
            raw = read_delivery_bytes(key)
        except OSError as e:
            if is_archive or rel == notebook_rel:
                unmeasured_rows.append({
                    "state": "unmeasured", "page": rel,
                    "reason": (f"байты уезжающей страницы не прочитаны "
                               f"({type(e).__name__}: {e})")})
            continue
        text, why = _forward_decode(raw, f"уезжающая {rel}")
        if text is None:
            if is_archive or rel == notebook_rel:
                unmeasured_rows.append({"state": "unmeasured", "page": rel,
                                        "reason": why})
            continue
        if not inside and (is_archive or rel == notebook_rel):
            unmeasured_rows.append({
                "state": "unmeasured", "page": rel,
                "reason": (f"путь {_display_path(key)} не лежит внутри дерева "
                           f"доставки ({root_why or 'корень не определён'}) — "
                           f"сторону «до доставки» спросить НЕЧЕМ")})
            continue
        mine[rel] = text
        if is_archive:
            archives_mine.append(rel)
        elif rel == notebook_rel:
            notebook_mine = rel
        else:
            #: Вторая тетрадь: охват ADR-1329 объявляет ОДНУ, и судить по
            #: чужой значило бы выдумать охват, которого прибор не объявлял.
            #: Тетрадь ли она — решают БАЙТЫ, а дверь разбора ввозится ниже,
            #: поэтому здесь только КАНДИДАТ.
            extra_notebooks.append(rel)

    if not (archives_mine or notebook_mine or extra_notebooks
            or unmeasured_rows):
        print(f"  {delivery_archive_forward_summary()}")
        return list(_ARCHIVE_FORWARD_VERDICTS)

    door, door_why = mod._successor_door(
        Path(os.path.abspath(mod.__file__)).parent)
    if door is None:
        unmeasured_rows.append({"state": "unmeasured", "page": None,
                                "reason": door_why})
        _ARCHIVE_FORWARD_VERDICTS.extend(unmeasured_rows)
        print(f"  {delivery_archive_forward_summary()}")
        for row in unmeasured_rows:
            print(f"    НЕ ИЗМЕРЕНО   {row['reason']}")
        return list(_ARCHIVE_FORWARD_VERDICTS)

    #: Вторая тетрадь признаётся тетрадью только по БАЙТАМ (несёт ли заголовки
    #: заказа), и дверь для этого вопроса уже есть — своей копии нет.
    extra = [rel for rel in extra_notebooks if mod.headings(mine[rel], door)[0]]
    for rel in extra:
        unmeasured_rows.append({
            "state": "unmeasured", "page": rel,
            "reason": (f"{rel} несёт заголовки заказа, но охват ADR-1329 "
                       f"объявляет ОДНУ тетрадь ({notebook_rel}) — ссылки "
                       f"вперёд НА ЭТУ тетрадь НЕ ИЗМЕРЕНЫ (граница ОХВАТА, "
                       f"а не замер пустоты)")})

    if not (archives_mine or notebook_mine):
        _ARCHIVE_FORWARD_VERDICTS.extend(unmeasured_rows)
        print(f"  {delivery_archive_forward_summary()}")
        for row in unmeasured_rows:
            print(f"    НЕ ИЗМЕРЕНО   {row['reason']}")
        return list(_ARCHIVE_FORWARD_VERDICTS)

    #: Вершина СПРАШИВАЕТСЯ У СЕРВЕРА и дальше читается НЕИЗМЕНЯЕМЫМ sha.
    tip = tip_whence = None
    tip_why = root_why
    if root is not None:
        tip, tip_whence, tip_why = origin_tip_sha(root, branch)
    if tip is None:
        unmeasured_rows.append({"state": "unmeasured", "page": None,
                                "reason": tip_why})
        _ARCHIVE_FORWARD_VERDICTS.extend(unmeasured_rows)
        print(f"  {delivery_archive_forward_summary()}")
        for row in unmeasured_rows:
            print(f"    НЕ ИЗМЕРЕНО   {row['reason']}")
        return list(_ARCHIVE_FORWARD_VERDICTS)

    origin_names, names_why = _forward_origin_archives(root, globs,
                                                       tip)
    if origin_names is None:
        #: Перечень НЕ ПРОЧИТАН ⇒ вселенная НЕПОЛНА: номер, лежащий в
        #: непрочитанном архиве, назвали бы «нет НИГДЕ». Поэтому причина
        #: названа, а вердикт о классе не выдаётся.
        unmeasured_rows.append({"state": "unmeasured", "page": None,
                                "reason": names_why})
        _ARCHIVE_FORWARD_VERDICTS.extend(unmeasured_rows)
        print(f"  {delivery_archive_forward_summary()}")
        for row in unmeasured_rows:
            print(f"    НЕ ИЗМЕРЕНО   {row['reason']}")
        return list(_ARCHIVE_FORWARD_VERDICTS)

    #: Страница, которой на origin ЕЩЁ НЕТ, — штатный член стороны «после»:
    #: новый архив рождается ровно той доставкой, что судится.
    universe = sorted(set(origin_names) | set(archives_mine))
    #: ВЕРШИНА ЧИТАЕТСЯ ОДНИМ ЗОВОМ (ADR-1333), а не страницей за зов. До этого
    #: гейт порождал по ДВА подпроцесса на путь, и на полной поверхности
    #: (1250 страниц) стоил 40,32 с против 4,00 с на умолчании — ровно из-за
    #: этих секунд `docs/decisions/*.md` и был выведен из умолчания ADR-1332.
    #: Тетрадь спрашивается ТЕМ ЖЕ зовом: вопрос один, и дробить его значило бы
    #: оставить себе второй секундомер там, где нужен ответ.
    tip_pages = cards_on_origin([r for r in universe if r in origin_names]
                                + [notebook_rel], root, tip, tip_whence or "")
    before_pages, after_pages = [], []
    for rel in universe:
        origin_text = origin_why = None
        if rel in origin_names:
            raw, _whence, why = tip_pages[rel]
            if raw is None:
                origin_why = why
            else:
                origin_text, origin_why = _forward_decode(raw,
                                                          f"origin {rel}")
            before_pages.append((rel, origin_text, origin_why))
        #: Страница, которой на origin ЕЩЁ НЕТ, в сторону «до» не попадает
        #: ВОВСЕ, а не лежит там пустой: пустой текст прошёл бы разбор и дал
        #: «претензий 0», то есть превратил бы «страницы не было» в ЗАМЕР
        #: (инв. #17). Новый архив рождается ровно той доставкой, что судится.
        if rel in mine:
            after_pages.append((rel, mine[rel], None))
        else:
            after_pages.append((rel, origin_text, origin_why))

    card_before = card_after = None
    card_before_why = card_after_why = None
    raw, _whence, why = tip_pages[notebook_rel]
    if raw is None:
        card_before_why = card_after_why = why
    elif raw == b"":
        card_before_why = card_after_why = (
            f"тетради {notebook_rel} в вершине {tip[:9]} НЕТ — сторона «до» "
            f"ПУСТА (ЗАМЕР, а не сбой)")
    else:
        text, decode_why = _forward_decode(raw, f"origin {notebook_rel}")
        if text is None:
            card_before_why = card_after_why = decode_why
        else:
            allnum, live = mod.headings(text, door)
            if allnum:
                card_before = (allnum, live)
            else:
                card_before_why = (f"в тетради {notebook_rel} на origin ни "
                                   f"одного заголовка заказа — что ЯВЛЯЕТСЯ "
                                   f"заказом, НЕ ИЗМЕРЕНО")
    if notebook_mine is not None:
        allnum, live = mod.headings(mine[notebook_mine], door)
        if allnum:
            card_after, card_after_why = (allnum, live), None
        else:
            card_after = None
            card_after_why = (f"в уезжающей тетради {notebook_rel} ни одного "
                              f"заголовка заказа — что ЯВЛЯЕТСЯ заказом, НЕ "
                              f"ИЗМЕРЕНО")
    else:
        card_after, card_after_why = card_before, card_before_why

    before = mod.verdict(before_pages, card_before, door=door,
                         card_why=card_before_why)
    after = mod.verdict(after_pages, card_after, door=door,
                        card_why=card_after_why)
    was, now = _forward_finding_keys(before), _forward_finding_keys(after)

    grown_rows, debt_rows = [], []
    for row in after["dangling"] + after["misaddressed"]:
        payload = {"page": row["archive"], "number": row["number"],
                   "line": row["line"], "sentence": row["sentence"],
                   "kind": "dangling" if "found_at" not in row
                           else "misaddressed",
                   "found_at": row.get("found_at"),
                   "address": row["address"], "whence": tip_whence or "",
                   "standing": bool(row.get("standing"))}
        if _forward_key(row) in was:
            debt_rows.append({"state": "debt", **payload})
        else:
            grown_rows.append({"state": "grown", **payload})

    #: Причины «не измерено» САМОГО прибора (нечитаемая страница вселенной,
    #: тетрадь без заголовков) — не наши, но и не чужие: молча их проглотить
    #: значило бы выдать неполную вселенную за полную.
    for why in after.get("unmeasured", []):
        unmeasured_rows.append({"state": "unmeasured", "page": None,
                                "reason": f"прибор: {why}"})
    #: Претензия, у которой АДРЕС не назван, не судится ни одной осью — и это
    #: НЕ ноль. Число едет В САМОМ ИТОГЕ, а не отдельной строкой, которую легко
    #: не прочесть: иначе «НЕ УХУДШЕНА» молча значило бы «всё разобрано».
    unnamed = len(after.get("address_unnamed", []))
    if not (grown_rows or debt_rows or unmeasured_rows):
        _ARCHIVE_FORWARD_VERDICTS.append({
            "state": "clean", "pages": len(after_pages),
            "claims": after["claims"], "address_unnamed": unnamed})
    else:
        for row in grown_rows + debt_rows:
            row["address_unnamed"] = unnamed
    _ARCHIVE_FORWARD_VERDICTS.extend(grown_rows + debt_rows + unmeasured_rows)

    print(f"  {delivery_archive_forward_summary()}")
    for row in unmeasured_rows:
        print(f"    НЕ ИЗМЕРЕНО   {row['reason']}")
    for row in debt_rows:
        print(f"    ДАВНЯЯ ССЫЛКА {row['page']}: {row['number']} ведёт не туда "
              f"и на origin — долг не этой доставки, отказа по нему нет")
    for row in grown_rows:
        if row["kind"] == "dangling":
            print(f"    ВЕДЁТ В ПУСТОТУ {row['page']} (строка {row['line']}) "
                  f"называет {row['number']}, а заголовка `### Заказ "
                  f"{row['number']}` НЕТ НИГДЕ в охвате ни в одной форме")
        else:
            print(f"    НЕ ТОТ АДРЕС  {row['page']} (строка {row['line']}) "
                  f"посылает за {row['number']} не туда — заголовок лежит в: "
                  f"{', '.join(row['found_at'] or [])}")

    if grown_rows and allow:
        print("    ⚠️  --allow-archive-forward-ref: доставка растит ссылку "
              "вперёд, ведущую не туда, это НАЗВАНО, но доставку не остановит")
        return list(_ARCHIVE_FORWARD_VERDICTS)
    if grown_rows:
        first = grown_rows[0]
        if first["kind"] == "dangling":
            what = (f"{first['page']}: пуш оставил бы на origin "
                    f"{len(grown_rows)} ссылк(у/и) вперёд, ведущ(ую/их) в "
                    f"ПУСТОТУ — первая: строка {first['line']} называет "
                    f"{first['number']}, а заголовка `### Заказ "
                    f"{first['number']}` нет НИ В ОДНОМ архиве охвата и НЕ в "
                    f"тетради: «{first['sentence']}»")
        else:
            what = (f"{first['page']}: пуш оставил бы на origin "
                    f"{len(grown_rows)} ссылк(у/и) вперёд по НЕВЕРНОМУ адресу "
                    f"— первая: строка {first['line']} посылает за "
                    f"{first['number']} "
                    f"{'в тетрадь' if first['address'] == 'card' else 'в тот же архив'},"
                    f" а заголовок лежит в: "
                    f"{', '.join(first['found_at'] or [])}")
        raise DeliveryGrowsArchiveForwardRefs(
            f"{what}\n"
            f"Мерено дифференциально: вселенная «архивы охвата + тетрадь» "
            f"из ВЕРШИНЫ origin/{branch}, спрошенной у СЕРВЕРА "
            f"({first['whence']}), с подменой уезжающими байтами; находка, "
            f"уже лежащая там, отказа НЕ вызывает (замер 21.12 — их ТРИ).\n"
            f"Почему это дефект, а не косметика: по этой ссылке следующий цикл "
            f"и находит живой заказ. 21.12 мёртвая сессия сняла тело заказа в "
            f"архив, дописала архиву «живой заказ — G1280 в карточке» и "
            f"умерла, не написав G1280 НИГДЕ: ротация доставлена НАПОЛОВИНУ, "
            f"и ни один сосед об этом не сказал.\n"
            f"Соседи молчат ВЕРНО: пин байтов (ADR-774) сверил ту же "
            f"претензию с ней же; гейт разбора (ADR-886/1200) — `*.md` не "
            f"объявлял себя Python; двойник заголовка (ADR-1220) судит "
            f"КРАТНОСТЬ и ТЕЛО; цепь преемников (ADR-1243) смотрит ТОЛЬКО "
            f"внутрь тетради, а у этой претензии концы в РАЗНЫХ файлах; "
            f"колонка реестра, строка доски, перепись и заглушка в "
            f"доказательстве — другие проекции. И СЧЁТ заголовков молчит: "
            f"заголовок становится заглушкой, итог не меняется.\n"
            f"Что делать: довезти ОБЕ половины ротации ОДНИМ пушем — "
            f"заголовок преемника в тетради И архив, который на него "
            f"ссылается. Проверить одним зовом: `python3 scripts/"
            f"archive_forward_reference_census.py --repo-root <своё>`.\n"
            f"Осознанный обход — `--allow-archive-forward-ref` "
            f"(`SPA_PUSH_ALLOW_ARCHIVE_FORWARD_REF=1`).")
    return list(_ARCHIVE_FORWARD_VERDICTS)


def delivery_archive_forward_summary() -> str:
    """Одна строка итога по двадцать первой оси. Своя строка, а не слагаемое чужой.

    Пустой перечень НЕ ЕСТЬ один исход: он значит либо «гейта не звали»
    (библиотечный вызов минуя CLI), либо «звали, и ни архива, ни тетради в
    наборе не было». Склеить их — тот же дефект, что склеить «не измерено» со
    «сверено».
    """
    if not _ARCHIVE_FORWARD_VERDICTS:
        if _ARCHIVE_FORWARD_GATE["called"]:
            return ("ссылка вперёд из архива: ни архива охвата, ни тетради в "
                    "наборе нет — судить нечего")
        return "ссылка вперёд из архива: гейт не зван НИ РАЗУ"
    unnamed = max((v.get("address_unnamed") or 0)
                  for v in _ARCHIVE_FORWARD_VERDICTS)
    tail = (f"; претензий без названного адреса {unnamed} — НЕ ИЗМЕРЕНЫ"
            if unnamed else "")
    grown = [v for v in _ARCHIVE_FORWARD_VERDICTS if v["state"] == "grown"]
    if grown:
        return (f"ссылка вперёд из архива: доставка РАСТИТ {len(grown)} — "
                f"следующий цикл пойдёт по ней в пустоту{tail}")
    unmeasured = [v for v in _ARCHIVE_FORWARD_VERDICTS
                  if v["state"] == "unmeasured"]
    if unmeasured:
        return (f"ссылка вперёд из архива: НЕ ИЗМЕРЕНО "
                f"({len(unmeasured)} причин(а)) — доставку не держит, но и "
                f"«чисто» это не значит")
    debt = [v for v in _ARCHIVE_FORWARD_VERDICTS if v["state"] == "debt"]
    if debt:
        return (f"ссылка вперёд из архива: НЕ УХУДШЕНА (давних находок "
                f"{len(debt)}, они не этой доставки){tail}")
    clean = _ARCHIVE_FORWARD_VERDICTS[0]
    return (f"ссылка вперёд из архива: каждая ведёт туда, куда послали "
            f"(страниц {clean.get('pages', 0)}, претензий "
            f"{clean.get('claims', 0)}){tail}")



def guard_card_section_loss(repo_path: str, remote_bytes: Optional[bytes],
                            content_bytes: bytes, remote_sha: Optional[str],
                            allow_overwrite: bool = False) -> str:
    """Отказать, если пуш стирает раздел карточки И укорачивает её. Возвращает ноту.

    Порядок fail-CLOSED тот же, что у соседей, с одним названным отличием в
    ветке «содержимое remote НЕ ПРОЧИТАНО»: у записей цикла наша копия сама
    доказывает, что файл — тетрадь, поэтому там отказ. Разделы есть у КАЖДОЙ
    карточки, и отказ по этой ветке остановил бы доставку любой карточки от
    одного неудачного чтения, ничего не измерив. Исход здесь — НАЗВАННОЕ «не
    измерено» (инв. #17), а тетради при том же чтении по-прежнему защищает
    :func:`guard_cycle_record_loss`.
    """
    if allow_overwrite or not is_tracker_card(repo_path):
        return ""
    if is_generated_tracker_doc(repo_path):
        return ""                        # производный индекс — памяти своей нет
    if remote_sha is None:
        return ""                        # файла на remote нет — терять нечего
    if remote_bytes is None:
        return (f"⚠️  потеря разделов карточки {repo_path} НЕ ИЗМЕРЕНА: содержимое "
                f"remote не прочитано (sha {remote_sha[:8]} есть). Это не «чисто»; "
                f"записи цикла при этом чтении мерит отдельная проверка.")

    lost, renamed = classify_missing_entries(remote_bytes, content_bytes,
                                             CARD_SECTION_RE)

    # ТРЕТИЙ ИСХОД (ADR-1066), тот же и той же дверью, но по роду РАЗДЕЛ. Без
    # этого починка была бы ПОЛОВИНОЙ: замер цикла #1209 — дверь по записи цикла
    # пропустила сжатие приказа владельца, а эта проверка отказала на 2098
    # разделах той же правки, потому что каждый `###` внутри снятой записи для
    # неё тоже раздел.
    moved_note, moved_unmeasured = "", []
    if lost:
        blocks, why = relocated_records(CARD_SECTION_RE)
        moved_unmeasured = why
        if blocks is not None:
            lost, moved = classify_relocated_entries(remote_bytes, lost, blocks,
                                                     CARD_SECTION_RE)
            if moved:
                shown_m = "; ".join(f"«{h.decode('utf-8', 'replace')}»"
                                    for h in moved[:4])
                more_m = f" … и ещё {len(moved) - 4}" if len(moved) > 4 else ""
                moved_note = (f"\U0001F4E6 {repo_path}: разделов ПЕРЕНЕСЕНО в архив, "
                              f"уезжающий этим же пушем — {len(moved)} (тело каждого "
                              f"сверено с remote ПОБАЙТОВО, потери нет): "
                              f"{shown_m}{more_m}")
    # Ветка «терять нечего» СОХРАНЕНА ДОСЛОВНО: на её трёх строках стои́т якорь
    # зарегистрированной пробы `delivery_door_refuses_card_section_loss`
    # (`test_card_section_loss_probe.py`, звено «сторож говорит о потере, когда
    # терять нечего»). Переписать её красивее значило бы снять контроль со
    # ЗВЕНА, а не улучшить код, — поэтому перенос обрабатывается ВОКРУГ неё.
    # Ноты при этом СКЛАДЫВАЮТСЯ: переименование и перенос — два РАЗНЫХ
    # наблюдения, и потеря любого из них есть потеря улики.
    if not lost and moved_note and not renamed:
        return moved_note
    if not lost:
        if not renamed:
            return ""
        pairs = ", ".join(f"«{a.decode('utf-8', 'replace')}» → "
                          f"«{b.decode('utf-8', 'replace')}»" for a, b in renamed[:4])
        more = f" … и ещё {len(renamed) - 4}" if len(renamed) > 4 else ""
        return (f"🔢 {repo_path}: разделов переименовано — {len(renamed)} (тело каждого "
                f"совпало с remote побайтово, потери нет): {pairs}{more}"
                + (f"\n{moved_note}" if moved_note else ""))

    delta = content_bytes.count(b"\n") - remote_bytes.count(b"\n")
    shown = "; ".join(f"«{h.decode('utf-8', 'replace')}»" for h in lost[:6])
    more = f" … и ещё {len(lost) - 6}" if len(lost) > 6 else ""
    appeared = [h for h in entry_headers(content_bytes, CARD_SECTION_RE)
                if h not in entry_headers(remote_bytes, CARD_SECTION_RE)]
    new_named = ("; ".join(f"«{h.decode('utf-8', 'replace')}»" for h in appeared[:6])
                 or "(ни одного)")
    if delta >= 0:
        # ВТОРОЙ улики нет: тетрадь не укоротилась. Это чаще всего переписанный
        # заголовок (замер: 7 случаев в истории, 5 из них на стоячем приказе) —
        # но «чаще всего» не есть «всегда», поэтому исход НАЗЫВАЕТСЯ.
        return (f"🔎 {repo_path}: разделов с remote (sha {remote_sha[:8]}) не найдено в "
                f"отправляемой копии — {len(lost)}, при этом файл ВЫРОС на {delta:+d} "
                f"строк(и). Похоже на переписанный заголовок, а не на потерю, и потому "
                f"не блокирует; сверь глазами:\n"
                f"  ! {shown}{more}\n"
                f"  + появилось взамен: {new_named}")
    raise CardSectionLossRefused(
        f"{repo_path}: пуш стёр бы {len(lost)} раздел(ов) карточки, которые есть на "
        f"remote (sha {remote_sha[:8]}), и укоротил её на {delta:+d} строк(и):\n"
        f"  ! разделы: {shown}{more}\n"
        f"  + появилось взамен: {new_named}\n"
        f"Так 07.10 `2427751a6` унёс разделы с ШЕСТИ карточек ВЛАДЕЛЬЦА (у "
        f"`…-petli-com-spa-tier1-2` — замер цикла #466 «читать перед ответом», "
        f"«Исполнено», замер #470 и отчёт #512; 114 строк → 39), и на origin их нет "
        f"по сей день. Пуш отменён (fail-CLOSED, инвариант #2).\n"
        f"Что делать: перечитать {repo_path} со свежего origin, перенести свою правку "
        f"НА НЕГО (дописывать поверх origin-версии, а не подменять своей копией) и "
        f"запушить снова; осознанное сокращение — `--allow-overwrite`, и напиши в теле "
        f"коммита, что именно и почему снято."
        + ("".join(f"\n{x}" for x in (moved_note,) if x))
        + (("\n\u26a0\ufe0f  перенос разделов НЕ ИЗМЕРЕН полностью: "
            + "; ".join(moved_unmeasured)) if moved_unmeasured else ""))


def guard_content_loss(repo_path: str, remote_bytes: Optional[bytes],
                       content_bytes: bytes, remote_sha: Optional[str],
                       allow_overwrite: bool = False) -> str:
    """Одна дверь для проверок «наш пуш стирает чужое содержимое».

    Диспетчер, а не четвёртая реализация: у общей тетради единица смысла — ЗАПИСЬ
    (:func:`guard_entry_loss`), у файла правил — РАЗДЕЛ
    (:func:`guard_rules_section_loss`), у карточки-тетради циклов — ЗАПИСЬ ЦИКЛА
    (:func:`guard_cycle_record_loss`, цикл #858), а у карточки БЕЗ записей цикла —
    РАЗДЕЛ (:func:`guard_card_section_loss`, цикл #874: записи цикла есть у 2
    карточек из 103, у которых живая копия короче origin). Файл может
    принадлежать РАЗНЫМ классам сразу — карточка-тетрадь мерится и записью цикла,
    и разделом, — и вызываются все: молчание проверки, которой файл не по адресу,
    стоит ноль, а забытый вызов у новой двери — ровно тот способ, которым сторож
    перестаёт существовать, оставаясь в коде.
    """
    notes = [guard_entry_loss(repo_path, remote_bytes, content_bytes, remote_sha,
                              allow_overwrite=allow_overwrite),
             guard_rules_section_loss(repo_path, remote_bytes, content_bytes,
                                      remote_sha, allow_overwrite=allow_overwrite),
             guard_cycle_record_loss(repo_path, remote_bytes, content_bytes,
                                     remote_sha, allow_overwrite=allow_overwrite),
             guard_card_section_loss(repo_path, remote_bytes, content_bytes,
                                     remote_sha, allow_overwrite=allow_overwrite)]
    return "\n".join(n for n in notes if n)


# ══════════════════════════════════════════════════════════════════════════════
# ОБЩАЯ ПАМЯТЬ: НЕИЗМЕРИМАЯ БАЗА = ОТКАЗ (решение владельца ADR-070 п.7)
#
# ЗАЧЕМ. Страж перезаписи выше по умолчанию НЕ блокирует `DIVERGENCE_UNMEASURED`
# — и это осознанный выбор: базу можно установить только для копии, основанной
# на ветке доставки, а исторические пути доставки (autopush, дневной цикл,
# кастодиан сайта) пушат из хост-репо. Останавливать их ради неприменимой к ним
# проверки нельзя.
#
# Но у этого выбора есть цена, и она не одинакова для всех файлов. Проверка
# записей (`guard_entry_loss`) закрывает неизмеренный путь лишь ЧАСТИЧНО — по
# своей объявленной границе она ловит исчезновение ЗАГОЛОВКА записи и НЕ ловит
# удаление её ТЕЛА (`a3c015f05` снёс 1729 строк `docs/STATE.md`, не тронув ни
# одного заголовка, и остался невидимым). Для трёх файлов общей памяти этой
# частичной защиты мало: по ним потом судят, что вообще было сделано, а
# `CLAUDE.md` §4 («не записано — работа НЕ завершена») и инвариант #16
# (обоснование правки теста живёт в журнале) опираются на них как на
# доказательство. Стёртая память делает оба непроверяемыми задним числом.
#
# ЧТО ДЕЛАЕМ. Для `docs/STATE.md`, `docs/journal/*.md` и `_BOARD.md` неизмеримая
# база — сама по себе ОТКАЗ (fail-CLOSED, инвариант #2), а не нота. Владелец
# выбрал «точечный» вариант сознательно: **остальное как есть**, поэтому набор
# перечислен поимённо и не расширяется «на всякий случай».
#
# ГРАНИЦЫ, измеренные а не предположенные (замер цикла #151):
#   * Ни один автоматический пушер этих трёх путей не отправляет: `push_v*.sh`,
#     autopush и дневной цикл трогают `CURRENT_STATE.md` (ДРУГОЙ файл, не в
#     наборе), сайт и данные. Пишут в общую память только циклы оркестратора —
#     а они по протоколу §3.4 работают из worktree от `origin/main`, где база
#     измерима и этот отказ невозможен по построению.
#   * Хост-репо на момент правки ТОЖЕ даёт измеримую базу (HEAD — предок
#     `origin/main`), хотя комментарий выше описывает состояние 30.07, когда оно
#     сидело на своей ветке. Проверка от этого не зависит: она смотрит на факт,
#     а не на предположение о том, кто её вызвал.
#   * Набор НАМЕРЕННО шире `APPEND_ONLY_DOCS`: `_BOARD.md` пересобирается
#     целиком, поэтому исчезновение записи для него нормально (проверка записей
#     его не трогает и трогать не должна) — но запушить его поверх чужой доски,
#     не зная базы, всё равно нельзя.
# ══════════════════════════════════════════════════════════════════════════════

#: Общая память проекта: по этим файлам судят, что было сделано.
#: `docs/decisions/INDEX.md` — единственный индекс, по которому находят ADR:
#: потерянная строка не ломает ни один тест сразу (файл решения на месте), но
#: делает решение ненаходимым, а `check_memory_in_git --links` покраснеет у
#: СЛЕДУЮЩЕГО цикла — причиной в чужом пуше (цикл #459).
SHARED_MEMORY_DOCS = ("docs/STATE.md", "nimbalyst-local/tracker/_BOARD.md",
                      "docs/decisions/INDEX.md",
                      "docs/decisions/INDEX-ARCHIVE.md")
SHARED_MEMORY_PREFIXES = ("docs/journal/",)


class UnmeasuredBaseRefused(DivergenceRefused):
    """Общая память, а базу пуша установить нечем. Отказ вместо слепой записи."""


def is_shared_memory_doc(repo_path: str) -> bool:
    """Файл общей памяти (ADR-070 п.7). Строго по списку — «остальное как есть»."""
    if repo_path in SHARED_MEMORY_DOCS:
        return True
    return (any(repo_path.startswith(p) for p in SHARED_MEMORY_PREFIXES)
            and repo_path.endswith(".md"))


def entry_headers(blob: Optional[bytes], pattern=ENTRY_HEADER_RE) -> list:
    """Заголовки записей в порядке появления. ``None`` → пустой список.

    Кратность значима: одинаковые заголовки в разных записях встречаются, и
    пропажа ОДНОГО из двух — тоже пропажа записи. Поэтому сравнение идёт
    мультимножеством, а не множеством.

    ``pattern`` — чем опознаётся запись в конкретном файле (:func:`entry_pattern`).
    Умолчание оставлено прежним намеренно: вызывающие, которым файл безразличен,
    продолжают получать поведение до этой правки.
    """
    if not blob:
        return []
    return [_entry_key(m) for m in pattern.finditer(blob)]


def entry_blocks(blob: Optional[bytes], pattern=ENTRY_HEADER_RE) -> list:
    """``[(заголовок, тело)]`` в порядке появления; тело — до следующего заголовка.

    Нужно затем, чтобы отличить ПЕРЕИМЕНОВАНИЕ записи от её ИСЧЕЗНОВЕНИЯ: по
    одному заголовку эти два случая неразличимы, а последствия у них разные.
    Тело нормализуется ``strip()`` — пустые строки вокруг записи её содержимым
    не являются и прятать потерю не могут.
    """
    if not blob:
        return []
    heads = list(pattern.finditer(blob))
    out = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(blob)
        out.append((_entry_key(m), blob[m.end():end].strip()))
    return out


def classify_missing_entries(remote: Optional[bytes], ours: Optional[bytes],
                            pattern=ENTRY_HEADER_RE) -> tuple:
    """``(потеряно, переименовано)`` — записи remote, чьего заголовка у нас нет.

    Замер цикла #150: доставка отказала на двух строках `2026-W29.md`, которые
    НЕ исчезали — цикл дописал к их заголовкам номер цикла, а тела совпали с
    remote побайтово. Страж сравнивал только ТЕКСТ заголовка, поэтому
    переименование читалось как потеря.

    Две фазы, и порядок между ними значим:

    1. гасим по ЗАГОЛОВКУ, с кратностью (два одинаковых заголовка и один
       уцелевший — это потеря, и она обязана остаться потерей);
    2. у оставшихся смотрим ТЕЛО: если ровно то же тело лежит под другим,
       ещё не сопоставленным заголовком — запись на месте, это переименование.
       Пустое тело в кандидаты не берётся: оно совпало бы с чем угодно.

    Это НЕ ослабление проверки: отказ по-прежнему наступает всегда, когда
    исчезает содержимое записи. Сужается ровно тот случай, где содержимое
    доказанно на месте, — и он всё равно НАЗЫВАЕТСЯ (нота, а не молчание).
    """
    theirs = entry_blocks(remote, pattern)
    unmatched_mine = entry_blocks(ours, pattern)

    only_on_remote = []
    for header, body in theirs:
        for j, (h2, _) in enumerate(unmatched_mine):
            if h2 == header:
                unmatched_mine.pop(j)      # кратность: гасим ровно одно вхождение
                break
        else:
            only_on_remote.append((header, body))

    lost, renamed = [], []
    for header, body in only_on_remote:
        match = None
        if body:
            for j, (h2, b2) in enumerate(unmatched_mine):
                if b2 == body:
                    match = h2
                    unmatched_mine.pop(j)
                    break
        if match is None:
            lost.append(header)
        else:
            renamed.append((header, match))
    return lost, renamed


def dropped_entries(remote: Optional[bytes], ours: Optional[bytes],
                    pattern=ENTRY_HEADER_RE) -> list:
    """Записи, которые есть на remote и которых НЕ будет после нашего пуша.

    Переименование заголовка при побайтово уцелевшем теле сюда НЕ попадает —
    см. :func:`classify_missing_entries`.
    """
    return classify_missing_entries(remote, ours, pattern)[0]


def guard_entry_loss(repo_path: str, remote_bytes: Optional[bytes],
                     content_bytes: bytes, remote_sha: Optional[str],
                     allow_overwrite: bool = False) -> str:
    """Отказать, если пуш стирает запись с remote. Возвращает ноту (может быть пустой).

    Порядок проверок — fail-CLOSED:
      * не общая тетрадь / явное `--allow-overwrite` / файла на remote нет → нечего терять;
      * содержимое remote не прочитано, хотя файл там ЕСТЬ → это НЕ «всё в порядке»,
        а неизмеренная потеря: отказ (Contents API молчит про файлы >1 МБ, и
        именно на таком молчании потеря и осталась бы незамеченной).
    """
    if allow_overwrite or not is_append_only_doc(repo_path):
        return ""
    if remote_sha is None:
        return ""                    # файла на remote нет — терять нечего
    if remote_bytes is None:
        raise EntryLossRefused(
            f"{repo_path}: содержимое на remote НЕ ПРОЧИТАНО (sha {remote_sha[:8]} есть), "
            f"а это общая тетрадь — значит нельзя сказать, не стираем ли мы чужую "
            f"запись. Пуш отменён (fail-CLOSED, инвариант #2).\n"
            f"Что делать: повторить (Contents API не отдаёт содержимое файлов >1 МБ); "
            f"осознанная перезапись — `--allow-overwrite`.")

    lost, renamed = classify_missing_entries(remote_bytes, content_bytes,
                                             entry_pattern(repo_path))

    # Переименование НАЗЫВАЕТСЯ отдельным классом, а не молчит: тело записи на
    # месте побайтово, терять нечего — но заголовок общей тетради всё-таки
    # изменился, и увидеть это автор доставки обязан.
    renamed_note = ""
    if renamed:
        pairs = "\n".join(
            f"    - {a.decode('utf-8', 'replace')[:70]}  →  {b.decode('utf-8', 'replace')[:70]}"
            for a, b in renamed[:8])
        more_r = f"\n    … и ещё {len(renamed) - 8}" if len(renamed) > 8 else ""
        renamed_note = (f"🔤 {repo_path}: переименовано заголовков — {len(renamed)} "
                        f"(тело каждой записи совпало с remote побайтово, потери нет):\n"
                        f"{pairs}{more_r}")

    if not lost:
        return renamed_note

    shown = "\n".join(f"    - {h.decode('utf-8', 'replace')[:110]}" for h in lost[:8])
    more = f"\n    … и ещё {len(lost) - 8}" if len(lost) > 8 else ""
    tail = f"\n{renamed_note}" if renamed_note else ""
    raise EntryLossRefused(
        f"{repo_path}: пуш стёр бы {len(lost)} запис(ь/и), которые есть на "
        f"remote и которых нет в отправляемом содержимом:\n{shown}{more}\n"
        f"Так за неделю молча пропало 12 раз (замер #139) — пушер печатал OK, "
        f"потому что доставлял ровно то, что ему дали. Пуш отменён (fail-CLOSED).\n"
        f"Что делать: перечитать {repo_path} со свежего origin, перенести свою "
        f"запись на него и запушить снова; осознанное сокращение — `--allow-overwrite`.{tail}")


class NameLossRefused(Exception):
    """Пуш унёс бы имя, которого НЕТ в базе автора: он его не удалял, он его не видел."""


class StaleBaseRefused(Exception):
    """База опровергнута замером: копия согласуется не с HEAD, а с его предком."""



def guard_name_loss(pat: str, repo: str, branch: str, repo_path: str,
                    base_bytes: Optional[bytes],
                    local_bytes: bytes, remote_sha: Optional[str],
                    allow_name_loss: bool = False) -> str:
    """Назвать (и при измеренной базе — отказать), если пуш теряет ИМЕНА в коде.

    Дополняет, а не заменяет, стражей потери разделов: те смотрят на документы и
    меряют РАЗДЕЛЫ, этот смотрит на ``.py`` и меряет ЗНАЧИМЫЕ ИМЕНА (импорты,
    определения верхнего уровня, элементы реестров-констант). Авария 12.09
    опознаётся по имени модуля `haystack_origin_census`: на remote оно встречалось
    девять раз, в пушенной копии — ноль.

    **Отказ включается только там, где база ИЗМЕРЕНА** — то есть в worktree
    протокола. Исторические пути доставки (autopush, дневной цикл, кастодиан сайта)
    пушат из хост-репо, где базы нет; для них исход — НАЗВАННОЕ предупреждение, а не
    блокировка. Направление то же, что у :func:`guard_overwrite`, и по той же
    причине: остановить живую доставку ради проверки, неприменимой к ней по
    построению, — это домен владельца, а не автономной правки.
    """
    # ⚠️ РАСШИРЕНО 12.09 (ADR-351) на скрипты оболочки. Прежде здесь стоял только
    # `.py`, и ровно поэтому мой же пуш 5fb2ab5a молча откатил правку ADR-347 в
    # `scripts/agent_orchestrator.sh`: имя `STARVE_LIB` было на remote и исчезло в
    # пушенной копии, а страж на `.sh` не смотрел вовсе. Второй случай класса за сутки
    # и первый — в оболочке.
    from spa_core.monitoring.delivery_name_loss import SHELL_SUFFIXES as _SH
    if not (repo_path.endswith(".py") or repo_path.endswith(_SH)):
        return ""
    if remote_sha is None:
        return ""                       # файла на remote нет — терять нечего
    if base_bytes is None:
        # Без базы «я удалил» и «я не видел» неразличимы ПО ПОСТРОЕНИЮ — то есть
        # ровно то, ради чего прибор и написан, померить нечем. Сказать об этом
        # надо (инв. #17: «не измерено» не выдаётся за «чисто»), а вот ПЛАТИТЬ за
        # это сетью не надо: содержимое remote ответа всё равно не даст. Замер
        # 12.09: без этой ветки каждый пуш `.py` из хост-репо (autopush, дневной
        # цикл, кастодиан сайта — у всех база неизмерима) делал лишний GET.
        return (f"⚠️  потеря имён в {repo_path} НЕ ИЗМЕРЕНА: базы рабочей копии нет, "
                f"«я удалил» и «я не видел» неразличимы. Это не «чисто».")
    from spa_core.monitoring.delivery_name_loss import (
        classify_loss, refusal_text, NEVER_SEEN_BY_AUTHOR)

    # Содержимое remote читается ОТДЕЛЬНЫМ вопросом, и провал этого чтения —
    # третий исход с названной причиной, а не падение доставки: сеть моргнула —
    # это «нечем померить», а не «терять нечего» (инв. #17).
    try:
        remote_bytes = get_file_content(pat, repo, repo_path, branch,
                                        expected_sha=remote_sha)
    except Exception as e:  # noqa: BLE001 — страж не смеет валить доставку
        return (f"⚠️  потеря имён в {repo_path} НЕ ИЗМЕРЕНА: содержимое remote не "
                f"прочитано ({type(e).__name__}). Это не «чисто».")
    verdict = classify_loss(base_bytes, local_bytes, remote_bytes)
    note = refusal_text(repo_path, verdict)
    if not note:
        return ""
    if verdict.get(NEVER_SEEN_BY_AUTHOR) and not allow_name_loss:
        raise NameLossRefused(
            f"{note}\nПуш отменён (fail-CLOSED, инвариант #2). Осознанная потеря — "
            f"`--allow-name-loss`; `--allow-overwrite` её НЕ снимает намеренно: "
            f"«я согласен перезаписать remote» и «я согласен потерять то, чего не "
            f"видел» — разные согласия.")
    return note


def guard_stale_base(repo_path: str, abs_path, local_bytes: bytes,
                     allow_stale_base: bool = False) -> str:
    """Согласуется ли копия с HEAD — или с его ПРЕДКОМ (ADR-353).

    Отвечает на вопрос, которого не задаёт `divergence_verdict`: он меряет, что
    лежит в базе, и молча принимает, что копия из этой базы и пришла. Замер —
    в :mod:`spa_core.monitoring.push_base_provenance`; здесь только решение.

    `--allow-overwrite` этот отказ НЕ снимает намеренно, ровно по доводу
    `guard_name_loss`: «я согласен перезаписать remote» и «я согласен отдать
    строки, которых не видел» — разные согласия. Обвал `5fb2ab5a` произошёл
    ИМЕННО потому, что общая лазейка была под рукой.
    """
    try:
        from spa_core.monitoring.push_base_provenance import (
            BASED_ON_OLDER, base_provenance, describe)
    except Exception as e:  # noqa: BLE001 — страж не смеет валить доставку
        return (f"⚠️  провенанс базы {repo_path} НЕ ИЗМЕРЕН: прибор не "
                f"импортировался ({type(e).__name__}). Это не «чисто».")
    result = base_provenance(Path(abs_path).parent, repo_path, local_bytes)
    note = describe(result, repo_path)
    if result["verdict"] == BASED_ON_OLDER and not allow_stale_base:
        raise StaleBaseRefused(
            f"{note}\nПуш отменён (fail-CLOSED, инвариант #2). Перечитай файл со "
            f"свежего origin и перенеси на него свою правку — НЕ двигай HEAD, "
            f"пока страж не замолчит: `git reset --mixed` меняет вердикт, не "
            f"меняя копию. Осознанная отдача — `--allow-stale-base`; "
            f"`--allow-overwrite` её НЕ снимает намеренно.")
    return note


def guard_overwrite(pat: str, repo: str, branch: str, repo_path: str, abs_path,
                    local_bytes: bytes, remote_sha: Optional[str],
                    allow_overwrite: bool = False,
                    strict_unmeasured: bool = False,
                    allow_name_loss: bool = False,
                    allow_stale_base: bool = False,
                    strict_base: bool = False) -> tuple:
    """``(content_to_push, note)``; :class:`DivergenceRefused` — если пушить нельзя.

    «Не измерено» по умолчанию НЕ блокирует — но и не выдаётся за «всё в порядке»:
    печатается явная строка «расхождение НЕ ИЗМЕРЕНО» с причиной. Направление
    выбрано намеренно и по измерению, а не из осторожности: базу можно установить
    только для копии, основанной на ветке доставки, а исторические пути доставки
    (autopush, дневной цикл, кастодиан сайта) пушат из ХОСТ-репо, который сидит на
    своей ветке. Блокировать их значило бы остановить живую доставку ради проверки,
    которая для них неприменима по построению — это домен владельца, не автономной
    правки. Защита действует там, где база ЕСТЬ, — в worktree протокола (§3.4).

    ``strict_unmeasured=True`` — явный опт-ин вызывающего: «работаю только там, где
    перезапись отслеживается». Ни от какой переменной окружения не зависит, чтобы
    поведение пушера не менялось от того, кто его запустил.

    ``strict_base=True`` — режим `--expected-base` (owner decision по независимому
    ревью `ddc680757`, P0-1). ``remote_sha`` в этом режиме — sha из ПИНОВАННОГО
    дерева (:func:`assert_expected_base`/:func:`remote_tree_modes`), а не живое
    чтение ветки (контракт (b)). Любое состояние КРОМЕ ``DIVERGENCE_SAFE`` —
    немедленный :class:`BaseDriftRefused`, ДО `guard_name_loss` и ДО попытки
    `rebase_append`: owner-политика «STOP-on-drift, NO auto-rebase» не допускает
    ре-базу даже для чистого дописывания (контракт (c)) и не допускает «база не
    измерена, но сойдёт» (UNMEASURED тоже СТОП). `--allow-overwrite` этот отказ
    НЕ снимает — согласия разные, тот же принцип, что у `guard_name_loss`.
    """
    verdict = divergence_verdict(abs_path, repo_path, remote_sha, branch)
    state = verdict["state"]

    if strict_base and state != DIVERGENCE_SAFE:
        raise BaseDriftRefused(
            f"{repo_path}: строгий режим (`--expected-base`) допускает ТОЛЬКО точное "
            f"совпадение с пинованной базой — состояние «{state}» ({verdict['reason']}) "
            f"этому не удовлетворяет. Ни ре-база, ни перезапись здесь не делаются "
            f"НИКОГДА (владелец: remote bytes must match the EXACT expected origin "
            f"commit). STOP (fail-CLOSED, инвариант #2); `--allow-overwrite` это не "
            f"снимает.\n"
            f"Что делать: перечитать кандидата со свежего origin и повторить с новым "
            f"`--expected-base`.")

    if state == DIVERGENCE_SAFE:
        # remote == база ⇒ содержимое remote у нас уже на руках, сеть не нужна.
        # Проверять всё равно надо: «чужого тут нет» не значит «своего не теряем»
        # (`f35ff96ed` уронил запись `STATE.md` ровно на этом пути).
        # Потеря ИМЁН (#570) здесь объявлялась невозможной ПО ПОСТРОЕНИЮ: база и
        # есть remote, поэтому всё, чего нет в нашей копии, автор видел и убрал
        # сам. **Посылка опровергнута замером (#573).** «Автор видел» здесь —
        # синоним «лежит в HEAD», а `git reset --mixed origin/main` двигает HEAD,
        # НЕ трогая рабочее дерево: после него база говорит «origin», копия
        # автора старше, и одна команда снимает ОБА стража сразу. Воспроизведено
        # на настоящем репозитории: вердикт `safe`, нота ПУСТАЯ, строка чужой
        # сессии стёрта молча (ADR-353; обвалы `6322d0d56` и `5fb2ab5a`).
        note = guard_content_loss(repo_path, verdict.get("base"), local_bytes,
                                  remote_sha, allow_overwrite=allow_overwrite)
        base_note = guard_stale_base(repo_path, abs_path, local_bytes,
                                     allow_stale_base=allow_stale_base)
        return local_bytes, ("\n".join(x for x in (note, base_note) if x))

    # Заказ #570 (ADR-346). Проверки потери СОДЕРЖИМОГО выше включены только для
    # документов (`is_rules_doc` / `is_append_only_doc`), поэтому о КОДЕ страж не
    # говорил ничего — и 12.09 пуш унёс из моста находок 20 строк проводки ADR-343,
    # доставленной 42 минутами раньше. Разделение трёхстороннее: имя, которого нет
    # и в БАЗЕ автора, он не удалял — он его не видел.
    name_note = guard_name_loss(pat, repo, branch, repo_path,
                                verdict.get("base"), local_bytes, remote_sha,
                                allow_name_loss=allow_name_loss)

    if state == DIVERGENCE_UNMEASURED:
        note = f"⚠️  расхождение НЕ ИЗМЕРЕНО для {repo_path}: {verdict['reason']}"
        if strict_unmeasured and not allow_overwrite:
            raise DivergenceRefused(
                f"{note}\nВызывающий потребовал измеримой базы (strict_unmeasured): "
                f"без неё перезапись чужой правки не отслеживается. "
                f"Пуш отменён (fail-CLOSED).")
        # ЗДЕСЬ И БЫЛА ДЫРА: базы нет ⇒ раньше уходило как есть. Проверка записей
        # базы не требует — только содержимого remote, и берёт его сама.
        watched = (is_append_only_doc(repo_path) or is_rules_doc(repo_path)
                   or is_tracker_card(repo_path))
        if not allow_overwrite and watched and remote_sha is not None:
            entry_note = guard_content_loss(repo_path,
                                            get_file_content(pat, repo, repo_path, branch,
                                                             expected_sha=remote_sha),
                                            local_bytes, remote_sha,
                                            allow_overwrite=allow_overwrite)
            if entry_note:
                note = f"{note}\n{entry_note}"
        # Общая память (ADR-070 п.7). Стоит ПОСЛЕ проверки записей намеренно: обе
        # ведут к отказу, но та называет пропадающие записи поимённо — более
        # полезное сообщение должно побеждать. Сюда доходит то, что она пропустила
        # (потеря ТЕЛА записи — её объявленная граница) и `_BOARD.md`, которого она
        # не касается вовсе.
        if not allow_overwrite and is_shared_memory_doc(repo_path):
            # СОВЕТ ЗАВИСИТ ОТ РОДА (ADR-1232). Прежний был ОДИН на все роды и
            # на усечённом клоне НЕИСПОЛНИМ: копия УЖЕ сделана от ветки
            # доставки, graph просто не способен это сказать, — и единственным
            # рычагом оставался `--allow-overwrite`, то есть снятие стража.
            if verdict.get("base_kind") in BASE_UNMEASURED_GRAPH_KINDS:
                todo = (f"Что делать: дать клону СПОСОБНОСТЬ ответить — "
                        f"`git fetch --unshallow origin {branch}` (либо "
                        f"`--deepen <N>` до общего предка) и запушить снова. "
                        f"Копия уже основана на ветке доставки, менять её НЕ "
                        f"надо. `--allow-overwrite` здесь НЕ починка: он не "
                        f"измеряет базу, а СНИМАЕТ стража с общей памяти.")
            else:
                todo = (f"Что делать: пушить общую память из рабочей копии, "
                        f"основанной на ветке доставки (протокол §3.4 — worktree "
                        f"от `origin/{branch}`), перенеся свою запись на свежее "
                        f"содержимое; осознанная перезапись — `--allow-overwrite`.")
            raise UnmeasuredBaseRefused(
                f"{note}\n{repo_path} — общая память проекта, а базу пуша "
                f"установить нечем: сказать, не стираем ли мы чужую запись, "
                f"НЕЧЕМ. Пуш отменён (fail-CLOSED, инвариант #2, решение "
                f"владельца ADR-070 п.7).\n{todo}")
        return local_bytes, (f"{note}\n{name_note}" if name_note else note)

    # DIVERGENCE_DIVERGED
    if allow_overwrite:
        # `--allow-overwrite` снимает отказ, но НЕ немоту: что именно уезжает под
        # нож, автор обязан прочитать. Ровно этой строки не хватило 12.09.
        over = (f"⚠️  ПЕРЕЗАПИСЬ РАЗРЕШЕНА ЯВНО для {repo_path}: "
                f"{verdict['reason']}")
        return local_bytes, (f"{over}\n{name_note}" if name_note else over)

    remote_bytes = get_file_content(pat, repo, repo_path, branch, expected_sha=remote_sha)
    rebased = rebase_append(verdict.get("base"), local_bytes, remote_bytes)
    if rebased is not None:
        # Пере-база сохраняет remote целиком ПО ПОСТРОЕНИЮ (remote — префикс
        # результата). Проверка здесь бесплатна (remote уже прочитан) и стоит
        # ровно затем, чтобы регрессия `rebase_append` не проехала молча.
        entry_note = guard_content_loss(repo_path, remote_bytes, rebased, remote_sha,
                                        allow_overwrite=allow_overwrite)
        rebase_note = (f"🔀 пере-база {repo_path}: наша добавка наложена на свежее "
                       f"содержимое remote (обе записи сохранены)")
        return rebased, (f"{rebase_note}\n{entry_note}" if entry_note else rebase_note)

    raise DivergenceRefused(
        f"{verdict['reason']}.\n"
        f"Чистым дописыванием это не разрешается (правка в середине файла либо "
        f"содержимое remote не прочитано), а сливать по смыслу пушер не будет. "
        f"Пуш отменён (fail-CLOSED, инвариант #2).\n"
        f"Что делать: перечитать {repo_path} со свежего `origin/{branch}`, перенести "
        f"свою правку на него и запушить снова; осознанная перезапись — "
        f"`--allow-overwrite`.")


def push_file(pat: str, local_path: str, message: str, repo: str, dry_run: bool = False,
              branch: str = "main", _stale_retries: int = 2,
              allow_overwrite: bool = False,
              allow_name_loss: bool = False,
              allow_stale_base: bool = False,
              expected_base: Optional[str] = None) -> dict:
    """Пушит один файл через GitHub Contents API.

    409 stale-sha auto-retry: если параллельный писатель обновил файл между нашим
    get_file_sha и PUT, GitHub вернёт 409 (sha не совпадает с HEAD). Тогда мы
    заново читаем актуальный remote sha и повторяем PUT — до ``_stale_retries`` раз.
    Детерминированно, fail-safe (исчерпали ретраи → честный FAIL). Это УМОЛЧАНИЕ, и
    оно НЕ меняется этой правкой: автономные циклы полагаются на него.

    ``expected_base`` — строгий режим `--expected-base`. Эта функция НЕ пушит его
    сама: см. :func:`_push_file_via_batch`, в который она целиком делегирует, когда
    ``expected_base`` задан (независимый ревью, раунд 2, P1-NEW — читай там, ПОЧЕМУ
    Contents API для этого не годится). Умолчание (``None``) не меняет НИ БИТА
    поведения ниже.
    """
    import urllib.request
    import urllib.error

    # Дерево-источник НАЗВАНО, а не досталось умолчанию (ADR-796): одна дверь на
    # всех трёх читателей пути, иначе пин лёг бы на один файл, а уехал бы другой.
    local = resolve_delivery_path(local_path)
    if not local.exists():
        return {"ok": False, "error": f"Файл не найден: {local_path}", "path": local_path}

    # Путь внутри репо. Fail-CLOSED: не удалось определить → честный FAIL,
    # а НЕ basename в корень репо (см. repo_relative_path).
    try:
        repo_path = repo_relative_path(local)
    except RepoPathError as e:
        return {"ok": False, "error": str(e), "path": local_path}

    if expected_base is not None:
        return _push_file_via_batch(pat, local, message, repo, branch, dry_run,
                                    allow_overwrite, allow_name_loss, allow_stale_base,
                                    expected_base, repo_path)

    local_bytes = read_delivery_bytes(local)
    local_blob_sha = git_blob_sha(local_bytes)

    if dry_run:
        sha = get_file_sha(pat, repo, repo_path, branch)
        if sha is not None and sha == local_blob_sha:
            return {"ok": True, "dry_run": True, "path": repo_path, "action": "skip"}
        action = "update" if sha else "create"
        return {"ok": True, "dry_run": True, "path": repo_path, "action": action,
                "divergence": divergence_verdict(local, repo_path, sha, branch)["state"]}

    sha = get_file_sha(pat, repo, repo_path, branch)

    # Idempotency guard (fail-CLOSED): пропускаем PUT, только если remote SHA
    # ТОЧНО совпадает с локальным git-blob-SHA. Любая неопределённость
    # (sha=None из-за сетевой ошибки/нового файла) → пушим как обычно, чтобы
    # реальные изменения никогда не потерялись. Идентичный контент → no-op PUT
    # создаёт пустой коммит в Contents API — именно его мы и устраняем.
    if sha is not None and sha == local_blob_sha:
        return {"ok": True, "skipped": True, "path": repo_path, "sha": sha[:8]}

    # Страж перезаписи: доставка целыми файлами не даёт права стереть чужую
    # правку. Либо пуш безопасен, либо наша добавка ложится на свежий remote,
    # либо честный отказ (см. guard_overwrite).
    try:
        content_bytes, note = guard_overwrite(
            pat, repo, branch, repo_path, local, local_bytes, sha,
            allow_overwrite=allow_overwrite, allow_name_loss=allow_name_loss,
            allow_stale_base=allow_stale_base)
    except DivergenceRefused as e:
        return {"ok": False, "error": str(e), "path": repo_path, "diverged": True}
    except NameLossRefused as e:
        return {"ok": False, "error": str(e), "path": repo_path, "name_loss": True}
    except StaleBaseRefused as e:
        return {"ok": False, "error": str(e), "path": repo_path, "stale_base": True}
    if note:
        print(f"  {note}")
    content_b64 = base64.b64encode(content_bytes).decode()

    payload: dict = {
        "message": message,
        "content": content_b64,
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha

    url = f"{API_BASE}/repos/{repo}/contents/{repo_path}"
    data_bytes = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data_bytes, method="PUT", headers={
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read())
            # Сверка доставленного: `content.sha` — ответ на НАШУ запись, а не
            # отдельное чтение (см. блок «СВЕРКА ДОСТАВЛЕННОГО»). Ноль лишних
            # запросов, никакой задержки согласованности.
            returned_sha = (result.get("content") or {}).get("sha")
            verdict = verify_blob_delivery(content_bytes, returned_sha, repo_path)
            if verdict["state"] == "mismatch":
                return {"ok": False, "error": verdict["note"], "path": repo_path,
                        "verified": "mismatch"}
            if verdict["state"] == "unmeasured":
                print(f"  {verdict['note']}")
            sha_short = (returned_sha or "")[:8]
            return {"ok": True, "path": repo_path, "sha": sha_short,
                    "verified": verdict["state"]}
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        if e.code in (429, 403) and "rate limit" in body.lower():
            print(f"  Rate limit — ждём 60с...")
            time.sleep(60)
            return push_file(pat, local_path, message, repo, dry_run, branch,
                             _stale_retries, allow_overwrite,
                             allow_name_loss=allow_name_loss,
                             allow_stale_base=allow_stale_base)
        # 409 stale-sha: параллельный писатель сдвинул HEAD. Перечитываем свежий
        # remote sha и повторяем PUT (bounded). 422 тоже может означать рассинхрон
        # sha ("does not match") — обрабатываем так же. ЭТО УМОЛЧАНИЕ, не трогается.
        if (e.code == 409 or (e.code == 422 and "sha" in body.lower())) and _stale_retries > 0:
            print(f"  409 stale-sha — перечитываю remote sha и повторяю ({_stale_retries} осталось)...")
            time.sleep(0.5)
            return push_file(pat, local_path, message, repo, dry_run, branch,
                             _stale_retries - 1, allow_overwrite,
                             allow_name_loss=allow_name_loss,
                             allow_stale_base=allow_stale_base)
        return {"ok": False, "error": f"HTTP {e.code}: {body[:300]}", "path": repo_path}
    except Exception as e:
        return {"ok": False, "error": str(e), "path": repo_path}


# ══════════════════════════════════════════════════════════════════════════════
# СТРОГИЙ РЕЖИМ, ОДИН ФАЙЛ: ПОЧЕМУ Contents API НЕ ГОДИТСЯ (ревью, раунд 2, P1-NEW)
#
# Независимый ре-ревью `86eefa152` нашёл дырку, которую фейки не ловят: Contents
# API PUT пинует только sha САМОГО ФАЙЛА (поле `sha` в payload — для optimistic
# concurrency ПУТИ), а НЕ родительский коммит. GitHub коммитит PUT на ЛЮБОЙ
# ТЕКУЩИЙ HEAD в момент записи. Если между `assert_expected_base` (раньше) и
# самим PUT (позже) параллельный писатель (autopush, дневной цикл — оба РЕАЛЬНО
# существуют) закоммитил ДРУГИЕ пути, PUT пройдёт БЕЗ 409/422 — и наш коммит
# приземлится на родителе ≠ `--expected-base`, без единого STOP. Окно узкое
# (секунды), но владелец просил «remote bytes must match the EXACT expected
# origin commit», а не «почти наверняка».
#
# `batch_push` этой дыры не имеет (ре-ревью прошёл её трассировкой до конца):
# `create_commit(parent=pinned_base)` + `update_ref(force=False)` — PATCH,
# который GitHub примет ТОЛЬКО если pinned_base — ТЕКУЩИЙ родитель; иначе
# 422 «not a fast forward», и строгий режим уже ловит это как STOP. Поэтому
# строгий single-file ВСЕГДА идёт через `batch_push` (работает и на одном
# файле) — не как CLI-костыль, а на уровне самой функции, чтобы ЛЮБОЙ
# вызывающий `push_file(..., expected_base=...)` получал эту гарантию, а не
# только путь через `main()`.
# ══════════════════════════════════════════════════════════════════════════════


def _push_file_via_batch(pat: str, local: Path, message: str, repo: str, branch: str,
                         dry_run: bool, allow_overwrite: bool, allow_name_loss: bool,
                         allow_stale_base: bool, expected_base: str, repo_path: str) -> dict:
    """Строгий `push_file` — под капотом `batch_push([один файл])`. См. блок выше.

    Форма ответа — КОНТРАКТ `push_file` (``path``, не ``files``/``count``), чтобы
    вызывающие (CLI-цикл в ``main()``, тесты) не знали, что внутри — batch. Это
    же даёт P2 бесплатно: ``batch_push`` зовёт :func:`assert_expected_base` ДО
    своей ``dry_run``-ветки, поэтому `--dry-run --expected-base` ТОЖЕ сверяет
    живой HEAD, а не просто печатает намерение.
    """
    try:
        result = batch_push(pat, [str(local)], message, repo, branch, dry_run=dry_run,
                            allow_overwrite=allow_overwrite, allow_name_loss=allow_name_loss,
                            allow_stale_base=allow_stale_base, expected_base=expected_base)
    except DivergenceRefused as e:
        # Покрывает BaseDriftRefused / RemoteMovedDuringRead / ExpectedBaseNotExact
        # и любой другой подкласс — единый контракт ответа для всех STOP'ов.
        return {"ok": False, "error": str(e), "path": repo_path, "diverged": True}
    except NameLossRefused as e:
        return {"ok": False, "error": str(e), "path": repo_path, "name_loss": True}
    except StaleBaseRefused as e:
        return {"ok": False, "error": str(e), "path": repo_path, "stale_base": True}
    except DeliveryUnverified as e:
        return {"ok": False, "error": str(e), "path": repo_path, "verified": "mismatch"}
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        return {"ok": False, "error": f"HTTP {e.code}: {body[:300]}", "path": repo_path}
    except Exception as e:  # noqa: BLE001 — честный FAIL, как и у остального push_file
        return {"ok": False, "error": str(e), "path": repo_path}

    if dry_run:
        base_commit = result.get("base_commit") or ""
        # `action` — КОНТРАКТ `push_file`-формы (ре-ревью, раунд 3, P2-NEW):
        # `main()` печатает `r['action']` безусловно для ЛЮБОГО `dry_run=True`
        # ответа; без этого поля строгий `--dry-run --expected-base` с ВЕРНОЙ
        # sha падал `KeyError` на валидном вводе — та самая находка.
        return {"ok": True, "dry_run": True, "path": repo_path,
                "action": (f"would commit on pinned base {base_commit[:8]}"
                           if base_commit else "would commit (strict, pin unresolved)"),
                "base_commit": result.get("base_commit")}
    if not result.get("count"):
        return {"ok": True, "skipped": True, "path": repo_path}
    commit_sha = result.get("commit") or ""
    # P3 (ре-ревью, раунд 3, инвариант #17): «сверено» — заявление об ИЗМЕРЕНИИ,
    # не умолчание. `batch_push` называет СВОЙ агрегированный вердикт
    # (`result["verified"]`) — match ТОЛЬКО если КАЖДАЯ sha (blob'ы + ref) была
    # measurable и совпала; иначе "unmeasured". Жёстко писать "match" здесь
    # значило бы ровно то «не измерено, выданное за безопасно», против которого
    # написан блок «СВЕРКА ДОСТАВЛЕННОГО» выше в файле.
    return {"ok": True, "path": repo_path, "sha": commit_sha[:8],
           "verified": result.get("verified", "unmeasured")}


# ══════════════════════════════════════════════════════════════════════════════
# Git Data API: N файлов = ОДИН коммит
#
# ЗАЧЕМ (карточка `agent-push-batch-per-file-commits`, найдено циклом #48):
# Contents API принимает по ОДНОМУ файлу за вызов, поэтому набор из N
# взаимозависимых файлов приземлялся N последовательными коммитами — и
# промежуточные состояния дерева НЕСОГЛАСОВАНЫ. Измерено на реальных прогонах
# Actions: из пяти коммитов одного пуша ДВА промежуточных дали `SPA Tests` /
# `SPA CI` = failure (тесты уже на `main`, а правки, которые они проверяют, —
# ещё нет). Регулярный «нормальный» красный main учит игнорировать сигнал
# (инвариант #16), ломает `git bisect` и отправляет следующую сессию искать
# несуществующий дефект (ровно этим занимался цикл #47).
#
# Реализация ОДНА на оба CLI: `push_to_github_batch.py` импортирует эти функции
# отсюда, своих копий не держит (близнец такой же логики — механизм, которым
# цикл #37 оставил CI красным, а цикл #40 разослал файлы в корень репо).
# ══════════════════════════════════════════════════════════════════════════════


class TreeModeError(RuntimeError):
    """Режим (x-бит) файла, уже лежащего на remote, определить не удалось.

    Fail-CLOSED: молча поставить `100644` значит СНЯТЬ исполняемый бит с
    bash-обёртки launchd — агент после такого падает exit-78 (инвариант #12),
    и увидеть это можно только по мёртвому агенту. Лучше отказать в пуше.
    """


def _api(pat: str, method: str, path: str, payload: Optional[dict] = None) -> dict:
    """Один вызов GitHub API. Бросает urllib.error.HTTPError (с телом) на ошибке."""
    url = f"{API_BASE}{path}"
    data_bytes = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data_bytes, method=method, headers={
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(req) as resp:
        body = resp.read()
        return json.loads(body) if body else {}


# Чтение ТОЛЬКО ЧТО созданного ref'а может ответить 404: refs-API GitHub
# согласован в конечном счёте, и ветка, созданная секунду назад через
# `POST /git/refs`, ещё не видна точечному `GET /git/ref/heads/<branch>`.
# Наблюдалось дважды на противоположных операциях (цикл #81, карточка
# `agent-checkpoint-tool-crashes-on-first-use`): после POST — 404 на чтении
# созданной ветки; после DELETE — удалённая ветка ещё в списке.
#
# Цена была ровно обратна назначению инструмента: ПЕРВЫЙ чекпойнт сессии падал
# трейсбеком (`push_checkpoint` создаёт ветку, затем `batch_push` читает её
# базу), то есть страховка от смерти сессии не срабатывала именно там, где
# сессии и умирают — между «сделал» и «доставил» (циклы #79 и #80 подряд).
_REF_404_RETRIES = 3
_REF_404_BACKOFF = (0.5, 1.0, 2.0)


def _read_ref_with_404_retry(pat: str, repo: str, branch: str, sleep=None) -> dict:
    """Прочитать ref ветки, пережив «ещё не виден» после создания.

    404 — единственный код, который ретраится (и только он): ветка могла быть
    создана мгновение назад. Ретраев конечное число; исчерпав их, функция
    ПРОБРАСЫВАЕТ тот же `HTTPError` — «не смог прочитать ref» не превращается в
    «ветки нет» и не даёт пушу поехать от неверной базы (fail-CLOSED, инв. #2).
    Любой другой код (403/409/500) и обрыв сети бросаются СРАЗУ, без ретраев:
    недоступность API обязана валить команду.

    Отдельной функцией (а не телом цикла внутри `get_base_ref`), чтобы выход
    был только через `return` или `raise`: вариант с `ref = None` до цикла
    давал mypy `dict | None is not indexable` — то есть тип допускал ровно ту
    «базу из ниоткуда», которую здесь и запрещаем.

    `sleep` инъецируется тестами — сеть и часы в тестах не трогаются.
    """
    _sleep = sleep if sleep is not None else time.sleep
    for attempt in range(_REF_404_RETRIES + 1):
        try:
            return _api(pat, "GET", f"/repos/{repo}/git/ref/heads/{branch}")
        except urllib.error.HTTPError as e:
            if e.code != 404 or attempt == _REF_404_RETRIES:
                raise
            delay = _REF_404_BACKOFF[min(attempt, len(_REF_404_BACKOFF) - 1)]
            print(f"  ref heads/{branch}: HTTP 404 (попытка {attempt + 1}/"
                  f"{_REF_404_RETRIES + 1}) — свежесозданный ref мог быть ещё не "
                  f"виден, повтор через {delay}с")
            _sleep(delay)
    raise AssertionError("недостижимо: цикл выходит только через return или raise")


def get_base_ref(pat: str, repo: str, branch: str, sleep=None) -> tuple:
    """Шаги 1-2: вернуть (base_commit_sha, base_tree_sha)."""
    ref = _read_ref_with_404_retry(pat, repo, branch, sleep)
    base_commit_sha = str(ref["object"]["sha"])
    commit = _api(pat, "GET", f"/repos/{repo}/git/commits/{base_commit_sha}")
    base_tree_sha = str(commit["tree"]["sha"])
    return base_commit_sha, base_tree_sha


# ══════════════════════════════════════════════════════════════════════════════
# СТРОГИЙ РЕЖИМ (`--expected-base`): STOP-on-drift БЕЗ авто-ребейза (owner decision)
#
# Независимый ревью `ddc680757` (CHANGES_REQUIRED, P0-1/P1-1/P1-2/P2-1) нашёл, что
# фикс >1 МБ по дороге НОВО включил авто-ребейз для `docs/decisions/INDEX.md`
# (раньше DIVERGED на файле >1 МБ не могла дотянуться до `rebase_append` — байт не
# было; теперь байты есть, и пере-база для append-only документов пошла САМА).
# Это противоречит владельческой политике «STOP-on-drift, NO auto-rebase, remote
# bytes must match the EXACT expected origin commit» — но ТОЛЬКО для вызывающих,
# которые эту гарантию ПРОСЯТ явно. Автономные циклы полагаются на СЕГОДНЯШНЕЕ
# поведение (rebase_append / 409-ребилд) и его менять НЕЛЬЗЯ — поэтому гарантия
# добавляется КАК РЕЖИМ (``--expected-base`` / параметр функций), а не как новое
# умолчание: без него ничего не поменялось ни байтом.
#
# КОНТРАКТ строгого режима (все пункты — STOP, а не нота, и не снимаются
# `--allow-overwrite`: «согласен перезаписать» и «согласен работать не с тем
# коммитом, который назвал» — разные согласия, тот же принцип, что у
# `guard_name_loss`/`guard_stale_base`):
#   (a) живой HEAD ветки ОБЯЗАН совпасть с `--expected-base` ДО единой записи;
#   (b) сравнения стража идут БАЙТАМИ пинованного дерева, а не живым чтением ветки;
#   (c) любая расходимость (DIVERGED) — отказ, `rebase_append` не вызывается НИКОГДА,
#       даже если расходимость — чистое дописывание;
#   (d) 409/422 при обновлении ref — отказ, без пересборки на свежей базе;
#   (e) сбой живого чтения sha для пути, который ЕСТЬ в пинованном дереве, и
#       живая sha для пути, которого НЕТ в неусечённом пинованном дереве, —
#       тоже отказ (`assert_base_tree_matches(..., strict=True)`).
# ══════════════════════════════════════════════════════════════════════════════


class BaseDriftRefused(DivergenceRefused):
    """Строгий режим (`--expected-base`): живой origin не ТОЧНО то, что ожидали.

    Покрывает все STOP'ы контракта выше, КРОМЕ расхождения конкретного файла
    (у него свой, более прицельный класс — :class:`RemoteMovedDuringRead`, тот
    же, что уже стерёг дрейф дерева при обычном пуше). `--allow-overwrite` этот
    отказ НЕ снимает: согласие «перезаписать» не равно согласию «работать не с
    тем коммитом, который назвал явно».
    """


class ExpectedBaseNotExact(BaseDriftRefused):
    """`--expected-base` обязан быть ПОЛНОЙ 40-символьной hex sha (ре-ревью, P2).

    GitHub сам принимает укороченные sha (от 4 hex), но владелец просил РОВНО
    «remote bytes must match the EXACT expected origin commit» — короткий
    префикс технически может совпасть, а «технически совпало» и «точный
    коммит, который я назвал» — разные утверждения. Отказ ЗДЕСЬ, до единого
    сетевого вызова: форма входа проверяется раньше качества сети.
    """


def _sha_matches_expected(live_sha: str, expected: str) -> bool:
    """Совпадает ли живая sha с ``expected`` ТОЧНО (полных 40 hex, регистр не важен).

    Вызывается ТОЛЬКО после :func:`assert_expected_base`'s формальной проверки
    (``expected`` уже гарантированно полная sha) — префиксное сравнение здесь
    НЕ ведётся намеренно (ре-ревью, P2): «точный коммит» не допускает «похоже
    совпало».
    """
    live = (live_sha or "").strip().lower()
    exp = (expected or "").strip().lower()
    return bool(live) and bool(exp) and live == exp


def assert_expected_base(pat: str, repo: str, branch: str, expected_base: str) -> tuple:
    """Строгий режим, пункт (a): живой HEAD ОБЯЗАН совпасть с ``expected_base``.

    Вызывается ПЕРВЫМ, до единого запроса на запись (:func:`push_file` /
    :func:`batch_push`). Возвращает ``(base_commit_sha, base_tree_sha)`` — тот
    же пин, которым дальше пользуются и страж, и сборка дерева: несовпадение
    с ``expected_base`` — отказ ЗДЕСЬ, а не где-то в середине доставки.

    Форма входа проверяется ДО сети (ре-ревью, P2): короче полной 40-hex sha —
    :class:`ExpectedBaseNotExact`, именованный отказ, а не молчаливое «похоже
    совпало» и не растворение в общем «HEAD не совпал».
    """
    if not _is_sha40(expected_base):
        raise ExpectedBaseNotExact(
            f"`--expected-base` обязан быть ПОЛНОЙ 40-символьной hex sha, получено "
            f"{expected_base!r} ({len(expected_base or '')} символ(ов)). Короткие "
            f"префиксы GitHub принимает, владелец просил ТОЧНЫЙ коммит — сократить "
            f"до «похоже совпало» здесь не вариант. Пуш отменён ДО единого сетевого "
            f"вызова.\n"
            f"Что делать: передать полную sha (`git rev-parse <ref>`).")
    base_commit_sha, base_tree_sha = get_base_ref(pat, repo, branch)
    if not _sha_matches_expected(base_commit_sha, expected_base):
        raise BaseDriftRefused(
            f"`--expected-base {expected_base}` НЕ совпадает с живым HEAD "
            f"{branch} ({base_commit_sha[:8]}…) — origin сдвинулся с момента "
            f"подготовки кандидата. Пуш отменён ДО ЛЮБОЙ записи (STOP-on-drift, "
            f"строгий режим, fail-CLOSED, инвариант #2); ре-база/пересборка "
            f"здесь не делается НИКОГДА.\n"
            f"Что делать: перечитать кандидата со свежего origin и повторить с "
            f"новым `--expected-base`.")
    return base_commit_sha, base_tree_sha


def resolve_files(file_args: list) -> list:
    """Преобразовать пути в [(repo_relative_path, abs_path)]. Бросает на отсутствующий файл."""
    resolved = []
    for fa in file_args:
        local = resolve_delivery_path(fa)        # дерево НАЗВАНО (ADR-796)
        if not local.exists():
            raise RuntimeError(f"Файл не найден: {fa}")
        if not local.is_file():
            raise RuntimeError(f"Не файл (директории не поддерживаются): {fa}")
        try:
            repo_path = repo_relative_path(local)
        except RepoPathError as e:
            raise RuntimeError(str(e))   # fail-CLOSED: весь батч не уезжает
        resolved.append((repo_path, local))
    return resolved


def remote_tree_modes(pat: str, repo: str, tree_sha: str) -> tuple:
    """Карта `путь → режим` и `путь → blob-sha` ПИНОВАННОГО дерева.

    Вернуть ``(modes, shas, truncated)``. Один рекурсивный GET на всё дерево,
    адресованное ``tree_sha`` — объект контент-адресуемый, поэтому результат не
    плывёт между вызовами (в отличие от чтения пути на МЕНЯЮЩЕЙСЯ ветке).
    GitHub усекает ответ на очень больших деревьях и честно помечает это флагом
    ``truncated`` — тогда карта неполная, и ОТСУТСТВИЕ пути в ней уже НЕ значит
    «файла на remote нет» (см. :func:`tree_entry_mode`, который в этом случае
    отказывает, а не угадывает; и :func:`assert_base_tree_matches` — то же
    правило для ``shas``).

    ``shas`` — sha пути РОВНО в этом дереве (т.е. в БАЗЕ, на которой строится
    новый коммит), а не на живой ветке. Нужна проверке дрейфа: `split_unchanged`
    читает sha каждого файла через Contents API по `ref=<branch>` — это МОГЛО
    произойти позже, чем был пинован `tree_sha`, и если между этими двумя
    чтениями кто-то запушил commit в наш же путь, две sha разойдутся. Карта
    режимов этого не поймала бы (режим файла, не задетого чужим пушем, обычно
    не меняется) — поэтому shas собраны ОТДЕЛЬНО, из того же ответа.
    """
    data = _api(pat, "GET", f"/repos/{repo}/git/trees/{tree_sha}?recursive=1")
    blobs = [e for e in data.get("tree", [])
             if e.get("type") == "blob" and e.get("path")]
    modes = {e["path"]: e["mode"] for e in blobs if e.get("mode")}
    shas = {e["path"]: e["sha"] for e in blobs if e.get("sha")}
    return modes, shas, bool(data.get("truncated"))


def tree_entry_mode(repo_path: str, abs_path: Path, modes: dict, truncated: bool) -> str:
    """Режим записи дерева для файла.

    - файл уже есть на remote → его СОБСТВЕННЫЙ режим (x-бит сохраняется);
    - карта полная и пути в ней нет → файл новый, режим по правилу git:
      исполняемый локально → ``100755``, иначе ``100644``;
    - карта усечена и пути в ней нет → существование НЕ ИЗМЕРЕНО →
      :class:`TreeModeError` (fail-CLOSED, не догадка).

    Локальный режим берётся ТОЛЬКО через :func:`read_delivery_mode` — ту же
    единственную дверь, что у байтов, и по той же причине (ADR-776, заказ
    G774 п. 3): до неё здесь стоял прямой `os.access`, то есть ОТДЕЛЬНОЕ и
    более ПОЗДНЕЕ чтение диска, чем слепок. Для НОВОГО пути x-бит в слепок не
    входил вовсе, и снятый после пина x-бит уезжал как `100644` молча — под
    зелёной печатью двери байтов, которой нечего было сказать: содержимое-то
    не менялось.
    """
    existing = modes.get(repo_path)
    if existing:
        return str(existing)
    if truncated:
        raise TreeModeError(
            f"дерево ветки пришло усечённым (GitHub `truncated: true`), и для "
            f"{repo_path} режим файла не измерен: если файл на remote исполняемый, "
            f"пуш снял бы x-бит молча. Пуш отменён (fail-CLOSED)."
        )
    return read_delivery_mode(abs_path)


class RemoteMovedDuringRead(DivergenceRefused):
    """SHA пути с живой ветки не совпала с SHA того же пути в пинованной базе.

    `batch_push` пинует базу ОДИН раз (`get_base_ref`), а затем читает sha
    каждого изменённого файла ОТДЕЛЬНО через Contents API на `ref=<branch>`
    (:func:`split_unchanged`) — то есть на МЕНЯЮЩЕЙСЯ ветке, и между этими двумя
    чтениями могло пройти время (сетевые раунд-трипы по N файлам). Если в это
    окно кто-то запушил коммит ровно в наш путь, две sha расходятся: та, что
    пойдёт в стража перезаписи (из живого чтения), — уже НЕ та, что на самом
    деле лежит в дереве, на которое встанет новый коммит.

    Fail-CLOSED, БЕЗ ре-базы: продолжать здесь означало бы сверять потерю
    записей не с тем деревом, на которое ляжет коммит, — то есть измерять не
    тот вопрос и доложить «измерено» о том, что не измерялось (инвариант #17).
    """


def assert_base_tree_matches(changed: list, base_tree_shas: dict,
                             truncated: bool, base_tree_sha: str,
                             strict: bool = False) -> None:
    """Отказать, если sha живого чтения расходится с sha в ПИНОВАННОЙ базе.

    ``changed`` — тройки ``(repo_path, abs_path, remote_sha)`` от
    :func:`split_unchanged` (``remote_sha`` — живое чтение, может быть
    ``None``: новый файл либо сбой чтения — другой класс, не этот). Путь,
    отсутствующий в ``base_tree_shas`` при НЕусечённом дереве, — просто новый
    относительно базы (появился ПОСЛЕ неё) — не расхождение. Усечённое дерево
    честно НЕ судит отсутствующие пути (как и :func:`tree_entry_mode`): для
    них вопрос «совпадает ли» не измерен, а не «совпадает».

    ``strict=True`` (строгий режим `--expected-base`, независимый ревью
    P2-1) — та же проверка, но без послаблений, которые по умолчанию
    намеренно пропускают: `remote_sha is None` при ПРИСУТСТВУЮЩЕМ пути в базе
    (живое чтение провалилось — молчание про это было бы «не измерено, выданное
    за безопасно», инвариант #17), путь ЕСТЬ живьём, но ОТСУТСТВУЕТ в
    НЕусечённом пинованном дереве (появился ПОСЛЕ пина — тоже дрейф), и
    усечённое дерево само по себе (присутствие НЕ ИЗМЕРЕНО ни в одну сторону).
    В обычном режиме (``strict=False``) поведение — ПРЕЖНЕЕ, без единого бита
    отличия: все три новых случая просто `continue`, как и раньше.
    """
    for repo_path, _abs, remote_sha in changed:
        pinned = base_tree_shas.get(repo_path)
        if remote_sha is None:
            if strict and pinned is not None:
                raise RemoteMovedDuringRead(
                    f"{repo_path}: живое чтение sha ПРОВАЛИЛОСЬ (None), а путь ЕСТЬ в "
                    f"пинованной базе {base_tree_sha[:8]} ({pinned[:8]}) — подтвердить "
                    f"совпадение нечем. Строгий режим (`--expected-base`) не допускает "
                    f"«не измерено ⇒ пропустить»: это неизмеренное, а не безопасное "
                    f"(инвариант #17). STOP (fail-CLOSED).")
            continue
        if pinned is None:
            if truncated:
                if strict:
                    raise RemoteMovedDuringRead(
                        f"{repo_path}: пинованное дерево {base_tree_sha[:8]} пришло "
                        f"УСЕЧЁННЫМ — присутствие пути в базе НЕ ИЗМЕРЕНО ни в одну "
                        f"сторону. Строгий режим отказывает на неизмеренном, а не "
                        f"пропускает его. STOP (fail-CLOSED).")
                continue   # усечение — не измерено, не повод отказывать в обычном режиме
            if strict:
                raise RemoteMovedDuringRead(
                    f"{repo_path}: живая sha ЕСТЬ ({remote_sha[:8]}), а пути НЕТ в "
                    f"пинованной НЕусечённой базе {base_tree_sha[:8]} — файл появился "
                    f"НА remote ПОСЛЕ пина. Строгий режим это считает дрейфом. "
                    f"STOP (fail-CLOSED).")
            continue   # путь новее базы — не повод отказывать в обычном режиме
        if pinned != remote_sha:
            raise RemoteMovedDuringRead(
                f"{repo_path}: sha живого чтения ({remote_sha[:8]}) не совпадает с sha "
                f"того же пути в пинованной базе {base_tree_sha[:8]} ({pinned[:8]}) — "
                f"remote сдвинулся МЕЖДУ чтением базы и чтением файла. Пуш отменён "
                f"(STOP-on-drift, fail-CLOSED, инвариант #2); ре-база здесь не делается — "
                f"продолжать значило бы сверять потерю записей не с тем деревом, на "
                f"которое встанет новый коммит.\n"
                f"Что делать: повторить пуш — новое чтение базы подхватит текущее "
                f"состояние целиком.")


def create_blob_from_bytes(pat: str, repo: str, data: bytes,
                           verify_sink: Optional[list] = None) -> str:
    """Шаг 3: создать blob из БАЙТОВ (base64, безопасно для бинарных и текстовых).

    Отдельно от :func:`create_blob`, потому что пере-база дописывания (страж
    перезаписи) отправляет не содержимое файла с диска, а «свежий remote + наш
    хвост»; читать это обратно из файла было бы неоткуда.

    ``verify_sink`` — необязательный собиратель вердиктов (ре-ревью, раунд 3,
    P3/инв. #17): если передан, вердикт ДОБАВЛЯЕТСЯ в него (вызывающий —
    :func:`batch_push` — агрегирует по всем blob'ам + ref в ОДНО «match» /
    «unmeasured», а не притворяется «match» по умолчанию). Не передан (как у
    всех прежних вызывающих) — поведение прежнее, печать и всё.
    """
    blob = _api(pat, "POST", f"/repos/{repo}/git/blobs",
                {"content": base64.b64encode(data).decode(), "encoding": "base64"})
    # Сверка ЗДЕСЬ, а не после коммита: blob — первое звено цепочки
    # (blob → tree → commit → ref), и расхождение на нём означает, что дерево
    # соберётся из НЕ НАШЕГО содержимого. Ветка ещё не сдвинута ⇒ отказ здесь
    # ничего не оставляет на remote наполовину (fail-CLOSED).
    verdict = verify_blob_delivery(data, blob.get("sha"), "blob")
    if verdict["state"] == "mismatch":
        raise DeliveryUnverified(verdict["note"])
    if verdict["state"] == "unmeasured":
        print(f"  {verdict['note']}")
    if verify_sink is not None:
        verify_sink.append(verdict)
    return str(blob["sha"])


def create_blob(pat: str, repo: str, abs_path: Path) -> str:
    """Шаг 3: создать blob из файла (base64, безопасно для бинарных и текстовых)."""
    return create_blob_from_bytes(pat, repo, read_delivery_bytes(abs_path))


def create_tree(pat: str, repo: str, base_tree_sha: str, entries: list) -> str:
    """Шаг 4: новое дерево = base_tree + по записи на файл."""
    tree = _api(pat, "POST", f"/repos/{repo}/git/trees",
                {"base_tree": base_tree_sha, "tree": entries})
    return str(tree["sha"])


def create_commit(pat: str, repo: str, message: str, tree_sha: str, parent_sha: str) -> str:
    """Шаг 5: один коммит со всеми изменениями."""
    commit = _api(pat, "POST", f"/repos/{repo}/git/commits",
                  {"message": message, "tree": tree_sha, "parents": [parent_sha]})
    return str(commit["sha"])


def update_ref(pat: str, repo: str, branch: str, commit_sha: str, force: bool = False,
               verify_sink: Optional[list] = None) -> dict:
    """Шаг 6: переместить ветку на новый коммит.

    Ответ PATCH — авторитетное состояние ref'а ПОСЛЕ нашей операции. Если он
    указывает не на наш коммит, ветку увёл кто-то другой, и `OK: 1 коммит …`
    было бы неправдой: файлы на `main` не появились. Сверка здесь замыкает
    цепочку доставки (blob → tree → commit → ref) и стоит ноль запросов.

    ``verify_sink`` — см. :func:`create_blob_from_bytes`: тот же собиратель,
    тот же контракт (не передан → поведение прежнее).
    """
    ref = _api(pat, "PATCH", f"/repos/{repo}/git/refs/heads/{branch}",
               {"sha": commit_sha, "force": force})
    verdict = verify_sha_delivery(commit_sha, (ref.get("object") or {}).get("sha"),
                                  f"ветка {branch}")
    if verdict["state"] == "mismatch":
        raise DeliveryUnverified(verdict["note"])
    if verdict["state"] == "unmeasured":
        print(f"  {verdict['note']}")
    if verify_sink is not None:
        verify_sink.append(verdict)
    return ref


def split_unchanged(pat: str, repo: str, branch: str, files: list) -> tuple:
    """Разделить [(repo_path, abs)] на (changed, unchanged) по git-blob-SHA.

    Та же идемпотентность, что у :func:`push_file`, и с тем же направлением
    ошибки: пропускаем ТОЛЬКО при точном совпадении remote sha с локальным
    blob-SHA; любая неопределённость (sha=None — новый файл ИЛИ сетевая
    ошибка) → файл считается изменённым и уезжает. Реальные правки не теряются.

    ``changed`` — тройки ``(repo_path, abs_path, remote_sha)``: sha remote нужен
    стражу перезаписи ниже, и второй раз за ним в сеть ходить незачем
    (``remote_sha`` может быть ``None`` — новый файл либо сбой чтения).
    """
    changed, unchanged = [], []
    for repo_path, abs_path in files:
        local_sha = git_blob_sha(read_delivery_bytes(abs_path))
        remote_sha = get_file_sha(pat, repo, repo_path, branch)
        if remote_sha is not None and remote_sha == local_sha:
            unchanged.append((repo_path, abs_path, remote_sha))
        else:
            changed.append((repo_path, abs_path, remote_sha))
    return changed, unchanged


def build_entries(pat: str, repo: str, branch: str, changed: list,
                  modes: dict, truncated: bool, allow_overwrite: bool = False,
                  allow_name_loss: bool = False,
                  allow_stale_base: bool = False,
                  strict_base: bool = False, tree_shas: Optional[dict] = None,
                  verify_sink: Optional[list] = None) -> list:
    """``changed`` → записи дерева, каждая через стража перезаписи.

    Отдельной функцией, потому что на ретрае «база сдвинулась» (HTTP 409/422)
    записи надо собрать ЗАНОВО: свежая база могла получить чужую правку ровно в
    наших путях, и повторное использование старых blob'ов молча стёрло бы её —
    тот же дефект, что и в основном пути, только этажом ниже.
    :class:`DivergenceRefused` роняет ВЕСЬ батч (fail-CLOSED, как resolve_files).

    Сначала через стража проходят ВСЕ файлы, и только потом создаются blob'ы.
    Раньше отказ на первом же файле обрывал цикл — и сообщение об отказе, по
    которому человек решает «обходить или нет», перечисляло находки только до
    первого сбойного файла (замер цикла #150: переименование в `2026-W29.md`
    названо, такое же в `2026-W31.md` — нет). Список короче правды хуже, чем
    отсутствие списка: он выглядит полным. Побочно уходят и blob'ы-сироты,
    которые старый порядок успевал создать до отказа.

    ``strict_base=True`` (режим `--expected-base`, контракт (b)) — страж получает
    sha из ``tree_shas`` (ПИНОВАННОЕ дерево), а не живую ``remote_sha`` из
    ``changed``: к этому моменту обе уже СВЕРЕНЫ (:func:`assert_base_tree_matches`
    выше по стеку), так что замена не теряет информации, а делает сравнение
    стража однозначно привязанным к пинованному коммиту, а не к ветке.
    """
    guarded, failures = [], []
    for repo_path, abs_path, remote_sha in changed:
        guard_sha = (tree_shas or {}).get(repo_path) if strict_base else remote_sha
        try:
            content, note = guard_overwrite(pat, repo, branch, repo_path, abs_path,
                                            read_delivery_bytes(abs_path), guard_sha,
                                            allow_overwrite=allow_overwrite,
                                            allow_name_loss=allow_name_loss,
                                            allow_stale_base=allow_stale_base,
                                            strict_base=strict_base)
        except (DivergenceRefused, NameLossRefused, StaleBaseRefused) as e:
            failures.append((repo_path, e))
            continue
        guarded.append((repo_path, abs_path, content, note))

    if len(failures) == 1:
        raise failures[0][1]          # один файл — сообщение стража дословно
    if failures:
        joined = "\n\n".join(f"[{i}/{len(failures)}] {e}"
                             for i, (_, e) in enumerate(failures, 1))
        cls = type(failures[0][1])
        if any(type(e) is not cls for _, e in failures):
            cls = DivergenceRefused   # разные причины — общий, не самый узкий класс
        raise cls(
            f"пуш отменён целиком: файлов с находкой — {len(failures)} из "
            f"{len(changed)} ({', '.join(p for p, _ in failures)}). Батч — один "
            f"коммит, поэтому решение принимается по ПОЛНОМУ списку:\n\n{joined}")

    entries = []
    for repo_path, abs_path, content, note in guarded:
        mode = tree_entry_mode(repo_path, abs_path, modes, truncated)
        if note:
            print(f"  {note}")
        blob_sha = create_blob_from_bytes(pat, repo, content, verify_sink=verify_sink)
        print(f"  blob {blob_sha[:8]}  {repo_path}"
              f"{'  (exec)' if mode == EXEC_MODE else ''}")
        entries.append({"path": repo_path, "mode": mode, "type": "blob", "sha": blob_sha})
    return entries


def batch_push(pat: str, file_args: list, message: str, repo: str, branch: str,
               dry_run: bool = False, allow_overwrite: bool = False,
               allow_name_loss: bool = False,
               allow_stale_base: bool = False,
               expected_base: Optional[str] = None) -> dict:
    """Собрать N файлов в ОДИН коммит через Git Data API.

    Порядок: разрешить пути (fail-CLOSED) → отсеять неизменённые → страж
    перезаписи → blobs → tree (с сохранением режимов) → commit → move ref.
    Ничего не изменилось → коммита НЕТ вовсе (пустые коммиты не создаются).
    Это УМОЛЧАНИЕ, и оно НЕ меняется этой правкой: автономные циклы полагаются
    на 409/422-пересборку.

    ``expected_base`` — строгий режим `--expected-base` (owner decision по
    независимому ревью `ddc680757`): живой HEAD ``branch`` ОБЯЗАН совпасть с
    ним ДО единой записи (пункт (a)); страж сравнивает байты ПИНОВАННОГО
    дерева (пункт (b)); 409/422 при обновлении ref — STOP, без пересборки
    (пункт (d)); расхождение (DIVERGED) — STOP, без `rebase_append` (пункт
    (c)). Умолчание (``None``) не меняет НИ БИТА поведения выше.
    """
    files = resolve_files(file_args)

    # Шаги 1-2: база. Строгий режим пинует её с проверкой (a) ДО сети ниже;
    # обычный режим — прежним путём, без единого бита отличия.
    if expected_base is not None:
        base_commit_sha, base_tree_sha = assert_expected_base(pat, repo, branch, expected_base)
    else:
        base_commit_sha, base_tree_sha = get_base_ref(pat, repo, branch)
    print(f"  base commit: {base_commit_sha[:8]}  base tree: {base_tree_sha[:8]}")

    if dry_run:
        print(f"DRY RUN — закоммитил бы {len(files)} файл(ов) ОДНИМ коммитом:")
        for repo_path, _ in files:
            print(f"    + {repo_path}")
        return {"ok": True, "dry_run": True, "count": len(files),
                "base_commit": base_commit_sha}

    changed, unchanged = split_unchanged(pat, repo, branch, files)
    for repo_path, _, remote_sha in unchanged:
        print(f"  SKIP {repo_path} (unchanged, sha: {remote_sha[:8]})")
    if not changed:
        print("  всё содержимое уже на remote — коммит не создаётся")
        return {"ok": True, "count": 0, "commit": None, "skipped": len(unchanged),
                "files": [], "skipped_files": [p for p, _, _ in unchanged]}

    modes, tree_shas, truncated = remote_tree_modes(pat, repo, base_tree_sha)
    # STOP-on-drift: sha живого чтения (`split_unchanged`, Contents API на
    # МЕНЯЮЩЕЙСЯ ветке) обязана совпадать с sha того же пути в ПИНОВАННОЙ базе
    # (`base_tree_sha`, прочитана раньше и больше не читается заново). Разошлись
    # → между двумя чтениями remote сдвинулся — отказ, без ре-базы. В строгом
    # режиме (пункт (e)) граница шире: провал живого чтения известного пути и
    # появление пути ПОСЛЕ пина — тоже отказ (а не «не измерено — пропустить»).
    strict_base = expected_base is not None
    assert_base_tree_matches(changed, tree_shas, truncated, base_tree_sha, strict=strict_base)

    # Шаг 3: blobs (+ режим существующего файла сохраняется как есть,
    # + страж перезаписи: чужая правка не стирается молча). Строгий режим,
    # пункт (b): страж сравнивает с sha ИЗ ПИНОВАННОГО дерева, не с живой.
    #
    # `verify_sink` (ре-ревью, раунд 3, P3/инв. #17): каждый blob и финальный
    # ref добавляют СВОЙ вердикт («match»/«unmeasured» — «mismatch» уже поднял
    # бы исключение выше). Итог — в возвращаемом `"verified"`, который дальше
    # читает `_push_file_via_batch`: «match» только если ВСЁ было измеримо и
    # совпало, иначе «unmeasured» — три исхода, не два (инвариант #17).
    verify_sink: list = []
    entries = build_entries(pat, repo, branch, changed, modes, truncated,
                            allow_overwrite, allow_name_loss, allow_stale_base,
                            strict_base=strict_base, tree_shas=tree_shas,
                            verify_sink=verify_sink)

    # Шаг 4: tree
    new_tree_sha = create_tree(pat, repo, base_tree_sha, entries)
    print(f"  tree {new_tree_sha[:8]}")

    # Шаг 5: commit
    new_commit_sha = create_commit(pat, repo, message, new_tree_sha, base_commit_sha)
    print(f"  commit {new_commit_sha[:8]}")

    # Шаг 6: move ref, с одним ретраем на устаревшую базу.
    # Коды: 409 (conflict) И 422 — GitHub отвечает именно 422 «Update is not a
    # fast forward», когда параллельный писатель сдвинул ветку между нашим
    # чтением базы и PATCH (в этом репо такой писатель есть: autopush + дневной
    # цикл). Ветка только на 409 не срабатывала бы на реальном коде ошибки.
    try:
        update_ref(pat, repo, branch, new_commit_sha, verify_sink=verify_sink)
    except urllib.error.HTTPError as e:
        if expected_base is not None and e.code in (409, 422):
            # Строгий режим, пункт (d): origin сдвинулся ПОСЛЕ `--expected-base` —
            # ровно то, что строгий режим обещал поймать. STOP, без пересборки:
            # «попробовать снова на свежей базе» было бы ре-базой под другим именем.
            raise BaseDriftRefused(
                f"HTTP {e.code} при обновлении ref — origin сдвинулся ПОСЛЕ "
                f"`--expected-base {expected_base}` (не fast-forward). Строгий "
                f"режим не пересобирает и не ретраит. STOP (fail-CLOSED, "
                f"инвариант #2).\n"
                f"Что делать: перечитать кандидата со свежего origin и повторить "
                f"с новым `--expected-base`.") from e
        if e.code in (409, 422):
            body = e.read().decode(errors="replace")
            print(f"  HTTP {e.code} stale ref: {body[:200]} — пересобираю на свежей базе...")
            # Пересобираем коммит поверх свежего HEAD (база сдвинулась). Режимы
            # перечитываем на СВЕЖЕМ дереве: параллельный писатель мог менять и их.
            fresh_base_commit, fresh_base_tree = get_base_ref(pat, repo, branch)
            fresh_modes, fresh_tree_shas, fresh_truncated = remote_tree_modes(
                pat, repo, fresh_base_tree)
            # Содержимое пересобираем ТОЖЕ: параллельный писатель мог тронуть
            # наши пути, и старые blob'ы стёрли бы его правку (страж внутри).
            fresh_changed = [(rp, ap, get_file_sha(pat, repo, rp, branch))
                             for rp, ap, _ in changed]
            # Тот же STOP-on-drift и на пересборке: свежая база только что
            # пинована, а sha файлов — живое чтение сразу после неё; разошлись →
            # remote сдвинулся СНОВА в этом же узком окне — отказ, без ре-базы.
            assert_base_tree_matches(fresh_changed, fresh_tree_shas,
                                     fresh_truncated, fresh_base_tree)
            # Согласия автора обязаны пережить ПОВТОР. Прежде здесь ехал один
            # `allow_overwrite`, а `allow_name_loss` молча возвращался к умолчанию —
            # «половина инъекции» (#573). Направление было безопасным (страж
            # становился строже, а не мягче), поэтому аварии отсюда не случилось;
            # но путь этот — ровно тот, где рядом пишет параллельная сессия.
            #
            # Свежий `verify_sink`: вердикты ПЕРВОЙ попытки — про blob'ы-сироты,
            # которые в финальное дерево не попали; мешать их с вердиктами
            # ПРИЗЕМЛИВШЕГОСЯ коммита значило бы судить не о том, что доехало.
            verify_sink = []
            entries = build_entries(pat, repo, branch, fresh_changed,
                                    fresh_modes, fresh_truncated, allow_overwrite,
                                    allow_name_loss, allow_stale_base,
                                    verify_sink=verify_sink)
            new_tree_sha = create_tree(pat, repo, fresh_base_tree, entries)
            new_commit_sha = create_commit(pat, repo, message, new_tree_sha, fresh_base_commit)
            print(f"  recommit {new_commit_sha[:8]} (parent {fresh_base_commit[:8]})")
            update_ref(pat, repo, branch, new_commit_sha, verify_sink=verify_sink)
        else:
            raise

    # Агрегат — "match" ТОЛЬКО если каждый вердикт в sink'е "match"; пустой
    # sink (теоретически невозможен здесь — хотя бы один blob и ref всегда
    # есть, раз `changed` не пуст) честно читается как "unmeasured", а не
    # как "match по умолчанию".
    verified = ("match" if verify_sink and all(v["state"] == "match" for v in verify_sink)
               else "unmeasured")

    return {"ok": True, "count": len(changed), "commit": new_commit_sha,
            "tree": new_tree_sha, "skipped": len(unchanged),
            "files": [p for p, _, _ in changed],
            "skipped_files": [p for p, _, _ in unchanged],
            "verified": verified}


ADR_INTERLOCK_EXIT = 7


class AdrNumberCollision(Exception):
    """Набор доставки берёт номер ADR, который уже занят другим решением."""


def enforce_adr_numbers(all_files: list, allow: bool = False,
                        runner_file: Optional[str] = None) -> bool:
    """Отказать, если уезжающие решения сталкиваются номерами. ОДНА реализация на ВСЕ CLI.

    Возвращает True, если интерлок отработал и претензий нет; False — если в наборе
    решений нет вовсе (сторожу нечего сказать). Бросает :class:`AdrNumberCollision`
    при находке; ``allow=True`` — осознанное продолжение (печатается, не молчит).

    **Почему функция, а не блок в `main()`.** До 2026-08-27 интерлок жил строками ВНУТРИ
    `push_to_github.py::main()`, а `push_to_github_batch.py::main()` — drop-in CLI на ту же
    `batch_push`, под которым стоит `safe_site_push.py`, — этих строк не имел. Замер
    (сухой прогон, один и тот же набор, origin/main `48c26e30f`): корневой CLI даёт
    ОТКАЗ rc=7, batch-CLI печатает «DRY OK: 1 файл попал бы в 1 коммит» и rc=0. Через
    эту дверь 26.08 и уехал второй `ADR-145`: `ADR-145-pr-ci-liveness-guard` приземлился
    в 20:35:47Z, `ADR-145-orchestrator-two-concurrent-cycles` — в 23:15:36Z, и с этого
    момента `main` красный (`test_adr_number_allocator.py`, два падения).

    Файл `push_to_github_batch.py` в собственной шапке объясняет, что реализация доставки
    у обоих CLI ОДНА, «поэтому x-бит и идемпотентность нельзя починить в одном пушере и
    забыть в другом». Ровно это и произошло — с проверкой, а не с доставкой: правило
    соблюдали для функций и не соблюдали для интерлоков. Поэтому здесь не «добавлена
    вторая копия блока», а вынесена одна реализация, и обе двери зовут её.

    Отбор `docs/decisions/ADR-` — ТРИГГЕР (пуш без решений интерлок не трогает), а порция
    сторожу отдаётся полная: см. :func:`adr_interlock_payload`.
    """
    adr = [f for f in all_files
           if "docs/decisions/ADR-" in str(f).replace("\\", "/")]
    if not adr:
        return False

    base = os.path.dirname(os.path.abspath(runner_file or __file__))
    guard = os.path.join(base, "scripts", "adr_number.py")
    if not os.path.isfile(guard):
        msg = (f"ОТКАЗ (номера ADR): сторож {guard} не найден — столкновение номеров "
               f"НЕ измерено, а решения в наборе есть (fail-CLOSED). "
               f"Осознанно продолжить: --allow-adr-collision.")
        if allow:
            print(msg + "\n(продолжаю: столкновение номеров разрешено явно)", file=sys.stderr)
            return True
        print(msg, file=sys.stderr)
        raise AdrNumberCollision(msg)

    rc = subprocess.run([sys.executable, guard, "check",
                         "--files", *adr_interlock_payload(all_files)]).returncode
    if rc == 0:
        return True

    msg = (f"ОТКАЗ (номера ADR, rc={rc}): набор не доставлен. Свободный номер — "
           f"`python3 scripts/adr_number.py next`; осознанно продолжить — "
           f"--allow-adr-collision (или SPA_PUSH_ALLOW_ADR_COLLISION=1).")
    if allow:
        print(msg + "\n(продолжаю: столкновение номеров разрешено явно)", file=sys.stderr)
        return True
    print(msg, file=sys.stderr)
    raise AdrNumberCollision(msg)


OWNER_CHOICE_INTERLOCK_EXIT = 8
CHANGE_EVIDENCE_EXIT = 9
MUTATION_WINDOW_EXIT = 10

#: Коды возврата доставки, которыми «ДВЕРЬ ОТКАЗАЛА» отличается от «ДВЕРЬ НЕ ОТВЕТИЛА»
#: (ADR-871, починка находок 1–3 переписи ADR-870). До него оба исхода делили один код
#: — 3 у ворот публикации, 8 у записи ответа владельца, — и отказ называл ПРИЧИНОЙ ту,
#: которой дверь не говорила: «нужно одобрение владельца» на «ворота не ответили» и
#: «подделка записи» на «подделку измерить нечем». Инвариант #2 цел в обоих исходах
#: (отказ fail-CLOSED), различимой становится ПРИЧИНА (инв. #17).
PUBLICATION_GATE_EXIT = 3
PUBLICATION_GATE_UNMEASURED_EXIT = 13
OWNER_CHOICE_UNMEASURED_EXIT = 14

#: Третий исход ВНЕШНЕГО owner-gate сайта. Прежние две копии ветки сводили «сторож
#: ОТКАЗАЛ» (его rc=2) и «сторож НЕ СМОГ ИЗМЕРИТЬ» (его rc=1, куда входит и usage
#: error) в ОДИН код 3 с ОДНОЙ причиной — «нужна карточка владельцу». Это дословно
#: дефект ADR-869/871 у соседней двери, и цена его измерена не нами: 16.09
#: `safe_site_push` принял usage error за GATED и открыл владельцу карточку с
#: просьбой одобрить НОЛЬ файлов. Отказ fail-CLOSED в обоих исходах, различима
#: ПРИЧИНА (инв. #17).
OWNER_GATE_UNMEASURED_EXIT = 25


class DeliveredMutant(RuntimeError):
    """Уезжающий файл лежит под ОТКРЫТЫМ окном мутационного прибора.

    Мутант — это НЕ опечатка и не черновик: это осознанная порча кода на время
    замера, синтаксически верная и по виду неотличимая от кода. Цикл #887 едва не
    доставил такого: сессия #886 умерла внутри окна `scripts/delta_mutation_run.py`,
    её дерево осталось держать `PARTITION_REFUSED` вместо `PARTITION_UNCLASSIFIED`
    (мутация №3 её же спецификации — дословно тот fail-OPEN, против которого было
    написано решение), а следующий цикл наследует работу из ОБЪЯВЛЕННОГО дерева по
    умолчанию. Опознать мутанта удалось только потому, что в ADR был записан md5
    эталона; без этой записи он уехал бы молча.

    Отказ fail-CLOSED (инв. #2): путь наверх — `delta_mutation_run.py --window-restore`,
    а осознанный обход печатается, а не молчит.
    """


def mutation_window_verdict(all_files: list, runner_file: Optional[str] = None) -> dict:
    """Спросить у ЧИТАТЕЛЯ ОКНА про каждое дерево, из которого едут файлы.

    Возвращает ``{"findings": [...], "unmeasured": [...], "trees": {top: rc}}``.
    Ничего не печатает и не решает — решает :func:`enforce_no_delivered_mutant`.

    **Своей копии правила здесь НЕТ намеренно.** Вопрос «держит ли дерево мутанта»
    умеет отвечать один объект — `window_state` в самом приборе, — и пушер зовёт его
    тем же способом, которым зовёт сторожа номеров ADR: подпроцессом рядом с
    ЗАПУЩЕННЫМ CLI. Вторая копия сверки разошлась бы с прибором при первой же правке
    формата записи, и тогда одна дверь отказывала бы, а другая пропускала — ровно то,
    что 26.08 пропустило второй `ADR-145`.

    Третий исход первокласный: сторожа нет на месте / запись окна не читается ⇒
    ``unmeasured``, и это НЕ «чисто».
    """
    out: dict = {"findings": [], "unmeasured": [], "trees": {}, "reader": None}
    by_tree: dict = {}
    for f in all_files:
        top = _tree_top(f)
        if top is None:
            out["unmeasured"].append(f"дерево файла не определяется: {f}")
            continue
        by_tree.setdefault(str(top), []).append(str(Path(f).resolve()))

    # Читатель ищется в ТРЁХ местах по порядку, и порядок назван: рядом с ЗАПУЩЕННЫМ
    # CLI (как сторож номеров ADR) · рядом с файлом ЭТОГО модуля, снятым на импорте
    # (`__file__` подменяют стенды соседних сюит, поэтому константа, а не атрибут) ·
    # в дереве самих доставляемых файлов. Любая копия отвечает об одном и том же:
    # читатель только ЧИТАЕТ запись окна и ничего не чинит, а расхождение копий
    # инструмента ДОСТАВКИ судит сверка выше (`enforce_delivery_toolchain`).
    # Не нашлось НИ ОДНОЙ ⇒ третий исход, а не тихий пропуск.
    candidates = [os.path.dirname(os.path.abspath(runner_file or __file__)),
                  os.path.dirname(MODULE_FILE)] + sorted(by_tree)
    guard = None
    for base in candidates:
        probe = os.path.join(base, "scripts", "delta_mutation_run.py")
        if os.path.isfile(probe):
            guard = probe
            break
    if guard is None:
        out["unmeasured"].append(
            "читателя окна нет ни в одном из деревьев ("
            + ", ".join(candidates) + ") — держит ли дерево мутанта, НЕ ИЗМЕРЕНО")
        return out
    out["reader"] = guard

    for top, files in sorted(by_tree.items()):
        proc = subprocess.run(
            [sys.executable, guard, "--window-check", "--repo-root", top,
             "--json", "--files", *files],
            capture_output=True, text=True)
        out["trees"][top] = proc.returncode
        try:
            doc = json.loads(proc.stdout or "{}")
        except json.JSONDecodeError:
            doc = {}
        detail = doc.get("detail") or (proc.stderr or proc.stdout or "").strip()
        if proc.returncode == 0:
            continue
        if proc.returncode == 1:
            out["findings"].append({"tree": top, "state": doc.get("state"),
                                    "detail": detail,
                                    "touching": doc.get("touching") or []})
        else:
            out["unmeasured"].append(
                f"{top}: читатель окна вернул {proc.returncode} — {detail}")
    return out


def enforce_no_delivered_mutant(all_files: list, allow: bool = False,
                                runner_file: Optional[str] = None) -> dict:
    """Отказать, если набор доставки лежит под открытым окном прибора. ОДНА реализация.

    Бросает :class:`DeliveredMutant` при ИЗМЕРЕННОЙ находке и при «НЕ ИЗМЕРЕНО»
    (fail-CLOSED: доставить мутанта хуже, чем не доставить и получить причину).
    ``allow=True`` — осознанное продолжение, и оно ПЕЧАТАЕТСЯ.
    """
    verdict = mutation_window_verdict(all_files, runner_file=runner_file)
    if not verdict["findings"] and not verdict["unmeasured"]:
        return verdict

    lines = [""]
    for f in verdict["findings"]:
        lines.append(f"ОТКАЗ (окно мутационного прибора): дерево {f['tree']} — "
                     f"{f['state']}: {f['detail']}")
    for u in verdict["unmeasured"]:
        lines.append(f"ОТКАЗ (окно мутационного прибора) НЕ ИЗМЕРЕНО: {u}")
    lines += [
        "Так цикл #886 оставил в своём дереве мутанта (`PARTITION_REFUSED` вместо "
        "`PARTITION_UNCLASSIFIED`), а цикл #887 едва его не доставил: мутант "
        "синтаксически верен и от кода на вид неотличим.",
        "Путь наверх: python3 scripts/delta_mutation_run.py --window-restore "
        "--repo-root <дерево>",
        "Осознанно продолжить: --allow-open-mutation-window (или "
        "SPA_PUSH_ALLOW_OPEN_MUTATION_WINDOW=1).",
    ]
    msg = "\n".join(lines)
    if allow:
        print(msg + "\n(продолжаю: доставка из дерева под окном разрешена явно)",
              file=sys.stderr)
        return verdict
    print(msg, file=sys.stderr)
    raise DeliveredMutant(msg)


class ChangeEvidenceMissing(Exception):
    """Набор удаляет значимую функцию без записи изменения (ADR-537)."""


def enforce_change_evidence(all_files: list, message: str, allow_unmeasured: bool = False,
                            runner_file: Optional[str] = None) -> bool:
    """Значимое удаление уезжает только со ссылкой на запись изменения. ОДНА реализация на ВСЕ CLI.

    Требование владельца 02.10: «существующая функция не должна исчезать только потому, что
    новая сессия не понимает, зачем её когда-то сделали». Сторож — `scripts/check_change_evidence.py`
    рядом с ЗАПУЩЕННЫМ CLI: он находит значимые удаления (функции денежного пути и статуса,
    маршруты API, публичные элементы сайта) и требует `Change-Record: <path>#<id>` в сообщении
    коммита с записью, где перечислено КАЖДОЕ удаление. Отказ (rc=1) снимается только записью —
    флага обхода нет намеренно. «НЕ ИЗМЕРЕНО» (rc=2) — отказ fail-CLOSED, осознанно продолжить
    можно `--allow-change-evidence-unmeasured` (печатается, не молчит). Возвращает True, если
    сторож отработал; бросает :class:`ChangeEvidenceMissing` при отказе.
    """
    # ТРИГГЕР, как у интерлока номеров ADR: набор без файлов из зоны сторожа его не трогает.
    _scope = ("landing/src/", "spa_core/paper_trading/", "spa_core/defi_engine/", "spa_core/risk/",
              "spa_core/governance/", "spa_core/api/", "spa_core/studio_os/memory/",
              "scripts/generate_track_snapshot.py", "scripts/build_site_numbers.py",
              "scripts/build_site_constitution.py", "scripts/check_owner_gate.py", "scripts/safe_site_push.py",
              "push_to_github.py", "push_to_github_batch.py")
    files = [os.path.abspath(f) for f in all_files]
    if not any(any(z in f.replace("\\", "/") for z in _scope) for f in files):
        return False
    base = os.path.dirname(os.path.abspath(runner_file or __file__))
    guard = os.path.join(base, "scripts", "check_change_evidence.py")
    if not os.path.isfile(guard):
        msg = (f"ОТКАЗ (запись изменения): сторож {guard} не найден — удаления НЕ измерены "
               f"(fail-CLOSED). Осознанно продолжить: --allow-change-evidence-unmeasured.")
        if allow_unmeasured:
            print(msg + "\n(продолжаю: неизмеренность разрешена явно)", file=sys.stderr)
            return True
        print(msg, file=sys.stderr)
        raise ChangeEvidenceMissing(msg)
    rc = subprocess.run([sys.executable, guard, "--files", *files, "--message", message or ""]).returncode
    if rc == 0:
        return True
    if rc == 2 and allow_unmeasured:
        print("(продолжаю: удаления НЕ измерены, разрешено явно --allow-change-evidence-unmeasured)",
              file=sys.stderr)
        return True
    msg = (f"ОТКАЗ (запись изменения, rc={rc}): набор не доставлен. Значимое удаление требует "
           f"`Change-Record: <path>#<id>` в сообщении и записи ```change-record (см. "
           f"scripts/check_change_evidence.py).")
    print(msg, file=sys.stderr)
    raise ChangeEvidenceMissing(msg)


class OwnerChoiceUnattributed(Exception):
    """Набор доставки пишет ответ владельца, под которым никто не подписан."""


class OwnerChoiceUnmeasured(OwnerChoiceUnattributed):
    """Подпись под ответом владельца НЕ ИЗМЕРЕНА — это не то же, что её отсутствие.

    Подкласс, а не самостоятельное исключение, выбран намеренно: отказ один и тот же
    (fail-CLOSED, инв. #2), и каждый, кто ловил :class:`OwnerChoiceUnattributed`,
    продолжает ловить оба исхода — старый вызывающий не станет вдруг пропускать
    неизмеренное. Различается ПРИЧИНА: своё сообщение и свой код возврата
    (:data:`OWNER_CHOICE_UNMEASURED_EXIT`), потому что «нашли безымянную запись» и
    «измерить нечем» чинятся РАЗНЫМИ действиями (ADR-871, инв. #17).
    """


def enforce_owner_choice_authorship(all_files: list, allow: bool = False,
                                    runner_file: Optional[str] = None) -> bool:
    """Отказать, если пуш ставит ``owner_choice`` без единого признака авторства.

    Возвращает True — интерлок отработал и претензий нет; False — карточек в наборе нет
    вовсе (сторожу нечего сказать). Бросает :class:`OwnerChoiceUnattributed` при находке;
    ``allow=True`` — осознанное продолжение (печатается, не молчит).

    **Зачем именно ЗДЕСЬ (цикл #439, карточка `inbox-agent-mozhet-napisat-owner-choice-otvet`).**
    ``owner_choice`` — запись ОТВЕТА ВЛАДЕЛЬЦА, и до сих пор написать в неё мог кто угодно.
    2026-08-29 сессия одним коммитом (``765363a8e``) поставила ``status: ingested`` и
    ``owner_choice: "2"`` карточке, которая стояла в ``needs-owner`` с пустым полем —
    владелец ответил кнопкой на 6 ч 20 мин ПОЗЖЕ и ответил **1**. Проза того же коммита
    говорит «Выбран вариант 1». Дальше обязательный шаг 0-офис прогон за прогоном звал
    человека разрешить спор, которого не было.

    **Двери посчитаны, а не выбраны.** В рантайме поле пишет ровно один модуль —
    ``spa_core/owner_queue/owner_answer.py``; ``queue.set_status`` трогает только строку
    ``status:``, остальные упоминания — чтение. Заслон на API был бы сторожем у двери, в
    которую никто не ходит. Авария прошла через ПУШ, значит проверка стоит на пуше.

    **Реализация одна, дверей две** — как у интерлока номеров ADR (см.
    :func:`enforce_adr_numbers`): ``push_to_github_batch.py`` зовёт эту же функцию, потому
    что 26.08 вторая дверь уже пропустила то, что первая отклоняла.

    Отбор карточек — ТРИГГЕР (пуш без карточек интерлок не будит), но порция сторожу
    отдаётся ПОЛНАЯ: тот же довод, что у :func:`adr_interlock_payload` — фильтровать
    вход за сторожа значит однажды скрыть от него нужный файл.
    """
    cards = [f for f in all_files
             if "nimbalyst-local/tracker/" in str(f).replace("\\", "/")
             and str(f).endswith(".md")]
    if not cards:
        return False

    base = os.path.dirname(os.path.abspath(runner_file or __file__))
    guard = os.path.join(base, "scripts", "check_owner_choice_authorship.py")
    if not os.path.isfile(guard):
        msg = (f"ОТКАЗ (запись ответа владельца): сторож {guard} не найден — подделку "
               f"записи измерить нечем, а карточки в наборе есть (fail-CLOSED). "
               f"Осознанно продолжить: --allow-owner-choice-write.")
        if allow:
            print(msg + "\n(продолжаю: запись owner_choice разрешена явно)", file=sys.stderr)
            return True
        print(msg, file=sys.stderr)
        # ВТОРОЙ САЙТ ТОГО ЖЕ КЛАССА, что ADR-871 закрыл ниже (замер #1423, ADR-1255).
        # Эта ветка — «измерить НЕЧЕМ» (сторожа в дереве нет), и своя проза у неё
        # была с самого начала; а ТИП она бросала базовый, то есть CLI выходил кодом
        # OWNER_CHOICE_INTERLOCK_EXIT (8) — кодом НАХОДКИ. Единственное, чем «нашли
        # безымянную запись» машинно отличается от «подделку измерить нечем», — это
        # код возврата, и здесь он был слит (инв. #17). Проза различала, код — нет.
        # Ослаблением это не является: отказ остаётся fail-CLOSED, а
        # `OwnerChoiceUnmeasured` — ПОДКЛАСС, поэтому каждый, кто ловил базовый,
        # продолжает ловить и этот исход; меняется РОВНО названная причина.
        raise OwnerChoiceUnmeasured(msg)

    rc = subprocess.run([sys.executable, guard, "--root", base,
                         "--files", *[str(f) for f in all_files]]).returncode
    # Словарь сторожа объявлен В КОДЕ: `CLEAN, FINDING, UNMEASURED = 0, 1, 2`
    # (`scripts/check_owner_choice_authorship.py`). Исходов ТРИ, и до ADR-871 читатель
    # знал два: любое ненулевое число он называл ПОДДЕЛКОЙ записи ответа владельца —
    # в том числе тогда, когда сторож сказал «измерить нечем». Отказ был верным
    # (fail-CLOSED), ПРИЧИНА — нет, а по причине чинят.
    if rc == 0:
        return True

    if rc == 1:
        msg = (f"ОТКАЗ (запись ответа владельца, rc={rc}): НАХОДКА — набор не доставлен. "
               f"Ответ владельца пишет ТОЛЬКО владелец — кнопкой, через "
               f"`owner_answer.record_owner_answer` (инвариант #14). Безымянное значение на "
               f"origin чинится названным маршрутом "
               f"(`spa_core/owner_queue/owner_answer.repair_unattributed_choice`), а не правкой "
               f"файла руками; осознанно продолжить — --allow-owner-choice-write "
               f"(или SPA_PUSH_ALLOW_OWNER_CHOICE_WRITE=1).")
        if allow:
            print(msg + "\n(продолжаю: запись owner_choice разрешена явно)", file=sys.stderr)
            return True
        print(msg, file=sys.stderr)
        raise OwnerChoiceUnattributed(msg)

    if rc == 2:
        why = "сторож ответил «НЕ ИЗМЕРЕНО» своим кодом"
    else:
        why = (f"сторож ответил кодом {rc}, которого нет в его словаре "
               f"(CLEAN, FINDING, UNMEASURED = 0, 1, 2)")
    msg = (f"ОТКАЗ (запись ответа владельца, rc={rc}): НЕ ИЗМЕРЕНО — {why}. Про подделку "
           f"записи НЕ СКАЗАНО НИЧЕГО: отказ здесь fail-CLOSED именно потому, что "
           f"наблюдения нет (инв. #2), а не потому, что найдена безымянная запись. "
           f"Сперва разобрать, почему сторож не смог измерить (чаще всего — не читается "
           f"карточка или дерево), и только потом судить о наборе; осознанно продолжить — "
           f"--allow-owner-choice-write (или SPA_PUSH_ALLOW_OWNER_CHOICE_WRITE=1).")
    if allow:
        print(msg + "\n(продолжаю: запись owner_choice разрешена явно)", file=sys.stderr)
        return True
    print(msg, file=sys.stderr)
    raise OwnerChoiceUnmeasured(msg)


#: Исходы ЧИТАТЕЛЯ ворот публикации. Перечень ЗАКРЫТ и третий исход ПЕРВОКЛАССНЫЙ:
#: «ворота отказали» и «ворота не ответили» чинятся разными действиями — первое ждёт
#: кнопки владельца, второе ждёт разбора, почему гейт не смог измерить (инв. #17).
PUB_GATE_CLEAN = "clean"
PUB_GATE_REFUSED = "refused"
PUB_GATE_UNMEASURED = "unmeasured"


def publication_gate_verdict(all_files: list, runner_file: Optional[str] = None) -> dict:
    """Спросить у ВОРОТ ПУБЛИКАЦИИ про витрину чисел сайта в наборе (ADR-630).

    Возвращает ``{"kind": …, "rc": int|None, "shelf": str|None, "gate": str|None,
    "detail": str}``. Ничего не печатает и ничего не решает — решает вызывающий CLI.

    **Читатель ОДИН, а дверей было две (ADR-871, находки 1–2 переписи ADR-870).**
    Эта ветка жила ДВУМЯ ДОСЛОВНЫМИ КОПИЯМИ — в `push_to_github.py::main` и в
    `push_to_github_batch.py::main`, — и обе копии сводили исходы одинаково:
    ``if _vrc != 0`` ⇒ код 3 и печать «витрина уезжает только через
    `safe_site_push.py` с одобрением владельца». На исходе «ворота НЕ ОТВЕТИЛИ» это
    ВЕРНЫЙ отказ с НЕВЕРНОЙ причиной: владельца звали подписать витрину, которой
    никто не мерил, — дословно дефект ADR-869, найденный у соседней двери.
    Две копии чинить по отдельности значило бы однажды их развести (26.08 вторая
    дверь уже пропустила то, что первая отклоняла, — см. :func:`enforce_adr_numbers`),
    поэтому реализация сведена в ОДНУ, и batch-CLI зовёт её же.

    **Словарь берётся у двери, а не из памяти читателя:** `scripts/verify_publication.py`
    объявляет `PASS, FAIL, NOT_MEASURED = 0, 1, 2`. Код вне словаря — тоже «не
    измерено», со своей причиной: дверь, ответившая незнакомым числом, не сказала ни
    «отказываю», ни «пропускаю».
    """
    out: dict = {"kind": PUB_GATE_CLEAN, "rc": None, "shelf": None, "gate": None,
                 "detail": "витрины чисел сайта в наборе нет — ворота не о чем спрашивать"}
    shelf = [str(f) for f in all_files
             if str(f).replace("\\", "/").endswith("landing/src/data/site_numbers.json")]
    if not shelf:
        return out
    out["shelf"] = shelf[0]

    # Порядок поиска двери тот же, что у читателя окна (:func:`mutation_window_verdict`):
    # рядом с ЗАПУЩЕННЫМ CLI · рядом с файлом этого модуля, снятым на импорте. Двери нет
    # ни там, ни там ⇒ ТРЕТИЙ исход, а не тихий пропуск: витрина публичных чисел уезжает
    # только через измеренные ворота.
    candidates = [os.path.dirname(os.path.abspath(runner_file or __file__)),
                  os.path.dirname(MODULE_FILE)]
    gate = None
    for base in candidates:
        probe = os.path.join(base, "scripts", "verify_publication.py")
        if os.path.isfile(probe):
            gate = probe
            break
    if gate is None:
        out.update(kind=PUB_GATE_UNMEASURED, detail=(
            "ворот публикации нет ни в одном из деревьев (" + ", ".join(candidates)
            + ") — одобрена ли витрина, НЕ ИЗМЕРЕНО"))
        return out
    out["gate"] = gate

    rc = subprocess.run([sys.executable, gate, "--shelf", shelf[0], "--pages", "",
                         "--find-approval"]).returncode
    out["rc"] = rc
    if rc == 0:
        out["detail"] = "ворота ответили PASS: витрина одобрена владельцем"
        return out
    if rc == 1:
        out.update(kind=PUB_GATE_REFUSED, detail=(
            "ворота ОТКАЗАЛИ (FAIL): одобрения владельца на эту витрину нет"))
        return out
    if rc == 2:
        out.update(kind=PUB_GATE_UNMEASURED, detail=(
            "ворота ответили «НЕ ИЗМЕРЕНО» своим кодом — про одобрение витрины НЕ "
            "СКАЗАНО НИЧЕГО"))
        return out
    out.update(kind=PUB_GATE_UNMEASURED, detail=(
        f"ворота ответили кодом {rc}, которого нет в их словаре "
        f"(PASS, FAIL, NOT_MEASURED = 0, 1, 2) — ни отказа, ни пропуска"))
    return out


#: Исходы ЧИТАТЕЛЯ ВНЕШНЕГО owner-gate сайта. Перечень ЗАКРЫТ, и третий исход
#: ПЕРВОКЛАССНЫЙ по той же причине, что у ворот публикации выше: «сторож ОТКАЗАЛ»
#: ждёт кнопки владельца, «сторож НЕ ОТВЕТИЛ» ждёт разбора, почему он не смог
#: измерить, — и чинятся они разными действиями (инв. #17).
OWNER_GATE_CLEAN = "clean"
OWNER_GATE_REFUSED = "refused"
OWNER_GATE_UNMEASURED = "unmeasured"

#: Словарь кодов берётся У САМОГО сторожа, а не из памяти читателя:
#: `scripts/check_owner_gate.py` объявляет его своей строкой — «Exit: 0 clean ·
#: 2 owner-gated violation(s) · 1 tool/IO error (INCLUDING a usage error —
#: argparse's default exit code 2 is the GATED code…)». Цена путаницы ИЗМЕРЕНА и
#: не наша: 16.09 `safe_site_push` принял usage error за GATED, не нашёл находок в
#: общем отчёте и открыл владельцу карточку с просьбой одобрить НОЛЬ файлов.
OWNER_GATE_RC_CLEAN = 0
OWNER_GATE_RC_TOOL_ERROR = 1
OWNER_GATE_RC_GATED = 2


def owner_gate_verdict(all_files: list, message: str, runner_file: Optional[str] = None,
                       autonomous: Optional[bool] = None,
                       verified: Optional[bool] = None) -> dict:
    """Спросить у ВНЕШНЕГО owner-gate про файлы сайта в наборе (ADR-OWN-2026-07).

    Возвращает ``{"kind": …, "rc": int|None, "gate": str|None, "files": list[str],
    "detail": str}``. Ничего не печатает и ничего не решает — решает вызывающий CLI,
    ровно как у соседних ворот публикации (:func:`publication_gate_verdict`).

    **Читатель ОДИН, а дверей было две.** Эта ветка жила ДВУМЯ ДОСЛОВНЫМИ КОПИЯМИ —
    в `push_to_github.py::main` и в `push_to_github_batch.py::main`, — и каждая сама
    собирала путь к сторожу, сама звала его подпроцессом и сама отказывала кодом 3.
    Соседние ворота публикации стояли там же двумя копиями и были сведены в один
    читатель решением ADR-871 — ровно потому, что две копии однажды разводят: 26.08
    вторая дверь пропустила то, что первая отклоняла (см. :func:`enforce_adr_numbers`).
    Обоснование ADR-871 распространяется на owner-gate дословно, и предмет здесь тот
    же, что у соседа, — №2 границы ADR-285 (публичные числа доходности, нейминг
    тиров, legal-формулировки). Вопрос «та же ли реализация» отвечает ТОЛЬКО ``is``:
    сверка имён пережила бы мутанта, завёдшего свою ``def`` с тем же именем.

    **Сторож берётся из дерева ЗАПУЩЕННОЙ двери, и кандидат РОВНО ОДИН** (ADR-796).
    Прежняя пара копий складывала путь от ``os.path.dirname(os.path.abspath(__file__))``,
    и это верно: сторож разрешает пути от СВОЕГО дерева и судит diff против
    ``origin/main`` ЭТОГО дерева. Добавить сюда второго кандидата (каталог вызова,
    прод-дерево) значило бы открыть ровно ту дверь, которую нога 5 пробы
    `delivery_door_refuses_an_autonomous_gated_site_push` мерит обратной половиной:
    «чистая» обманка рядом с вызовом законом не становится.

    **Сторожа нет в дереве ⇒ ОТКАЗ, а не «не измерено»**, и это НАЗВАННЫЙ выбор, а не
    упущение. Поведение прежних копий тут совпадало с нужным СЛУЧАЙНО: отсутствующий
    файл скрипта `python3` отвергает СВОИМ кодом 2, который у сторожа означает GATED,
    — то есть «инструмента нет» приходило к читателю под видом вердикта. Исход тот же
    (fail-CLOSED, код 3), причина теперь ИЗМЕРЕНА, а не совпала.

    Контекст — ВХОД, а не только окружение: ``autonomous``/``verified`` по умолчанию
    читаются из ``SPA_AUTONOMOUS``/``SPA_SITE_PUSH_VERIFIED``, но передаются и прямо —
    иначе сцена пробы судила бы о своём окружении (`.claude/rules/deployment.md`,
    приём №1 «время — вход, а не окружение»).
    """
    out: dict = {"kind": OWNER_GATE_CLEAN, "rc": None, "gate": None, "files": [],
                 "detail": "интерлок owner-gate неприменим"}
    if autonomous is None:
        autonomous = os.environ.get("SPA_AUTONOMOUS") == "1"
    if verified is None:
        verified = os.environ.get("SPA_SITE_PUSH_VERIFIED") == "1"
    if not autonomous:
        out["detail"] = ("контекст НЕ автономный (SPA_AUTONOMOUS≠1): интерлок охраняет "
                         "авто-шип, а не руку владельца или детерминированного "
                         "custodian — им он не задаётся вовсе")
        return out
    if verified:
        out["detail"] = ("набор уже прошёл сторожа через `scripts/safe_site_push.py` "
                         "(SPA_SITE_PUSH_VERIFIED=1) — второй отказ на том же "
                         "утверждении запер бы ЕДИНСТВЕННУЮ законную дорогу сайта в live")
        return out
    site = [str(f) for f in all_files if "landing/" in str(f).replace("\\", "/")]
    if not site:
        out["detail"] = "файлов `landing/**` в наборе нет — сторожа не о чем спрашивать"
        return out
    out["files"] = site

    base = os.path.dirname(os.path.abspath(runner_file or __file__))
    gate = os.path.join(base, "scripts", "check_owner_gate.py")
    if not os.path.isfile(gate):
        out.update(kind=OWNER_GATE_REFUSED, detail=(
            f"сторожа НЕТ в дереве запущенной двери ({gate}) — про owner-gated класс "
            f"в этих {len(site)} файл(ах) сайта не сказано НИЧЕГО, и автономный пуш "
            f"предмета №2 границы ADR-285 на неизмеренном не уезжает (fail-CLOSED)"))
        return out
    out["gate"] = gate

    rc = subprocess.run([sys.executable, gate, "--diff-mode", "files",
                         "--files", *site, "--commit-message", message]).returncode
    out["rc"] = rc
    if rc == OWNER_GATE_RC_CLEAN:
        out["detail"] = (f"сторож ответил CLEAN: owner-gated классов в {len(site)} "
                         f"файл(ах) сайта нет — безопасная правка уезжает сама")
        return out
    if rc == OWNER_GATE_RC_GATED:
        out.update(kind=OWNER_GATE_REFUSED, detail=(
            f"сторож ОТКАЗАЛ (GATED, rc={rc}): набор несёт owner-gated класс — "
            f"автономный пуш сайта идёт только через `scripts/safe_site_push.py` → "
            f"карточка владельцу"))
        return out
    if rc == OWNER_GATE_RC_TOOL_ERROR:
        out.update(kind=OWNER_GATE_UNMEASURED, detail=(
            f"сторож ответил «ошибка инструмента» своим кодом (rc={rc}; у него это "
            f"ВКЛЮЧАЕТ usage error): про owner-gated класс НЕ СКАЗАНО НИЧЕГО — звать "
            f"владельца одобрять неизмеренное нельзя, сперва разобрать, почему сторож "
            f"не смог измерить"))
        return out
    out.update(kind=OWNER_GATE_UNMEASURED, detail=(
        f"сторож ответил кодом {rc}, которого нет в его словаре (CLEAN, TOOL_ERROR, "
        f"GATED = 0, 1, 2) — ни отказа, ни пропуска"))
    return out


def adr_interlock_payload(all_files):
    """Что именно ПОКАЗАТЬ сторожу номеров ADR: ВЕСЬ набор доставки, а не одни решения.

    Отбор `docs/decisions/ADR-*` — это ТРИГГЕР («есть ли в наборе решения»), и он остаётся
    узким: пуш без решений интерлок не трогает. А вот ПОРЦИЯ, отдаваемая сторожу, обязана
    быть полной, потому что вопрос сторожа — «что будет на origin ПОСЛЕ этого пуша», и
    ответ на него зависит от файлов, решениями не являющихся. Прежде всего от
    `docs/decisions/INDEX.md`: он уезжает тем же пушем, но под фильтр не подходил, сторож
    его не видел и читал реестр С ORIGIN — где строки нового решения ещё нет по построению.

    Замер 09.08 (карточка `inbox-strazh-adr-nomerov-lozhno-krasneet-ne-vi`): честная пара
    (ADR-078 + INDEX.md) получала «в INDEX.md нет ни одной строки ADR-078» и rc=7, хотя
    строка есть; ПРЯМОЙ вызов сторожа с той же парой давал 0 находок. Сессия обошла отказ
    флагом — а сторож, который краснеет на верную работу, обходят каждый раз, и тогда он не
    поймает настоящее столкновение (`.claude/rules/deployment.md`).

    Гипотеза карточки (сторожу передают АБСОЛЮТНЫЕ пути, и сравнение с `INDEX_REL` не
    срабатывает) замером ОПРОВЕРГНУТА: `check_push` приводит пути к relpath от корня, и с
    абсолютной парой он зелёный. Дефект был не в сторо́же, а в проводке к нему.

    Сам сторож к лишним файлам готов: набор без решений он возвращает пустым (`check_push`
    → `([], [])`), поэтому полная порция ничего не расширяет — она лишь перестаёт скрывать.
    """
    return [str(f) for f in all_files]


def main():
    parser = argparse.ArgumentParser(
        description="Пуш файлов в GitHub без hardcoded PAT",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    # Новый стиль: positional file args
    parser.add_argument("files_pos", nargs="*", metavar="FILE", help="Файлы для пуша (positional)")
    # Старый стиль
    parser.add_argument("--file", help="Один файл (старый стиль)")
    parser.add_argument("--files", nargs="+", help="Несколько файлов (старый стиль)")
    # Общие опции
    parser.add_argument("--message", "-m", default=None, help="Commit message (авто-генерируется если не указан)")
    parser.add_argument("--repo", default=REPO, help=f"Репо (default: {REPO})")
    parser.add_argument("--branch", default="main", help="Целевая ветка (default: main)")
    parser.add_argument("--expected-base",
                        help="СТРОГИЙ режим (owner decision, независимые ревью ddc680757/86eefa152): "
                             "ПОЛНАЯ 40-hex sha коммита (короче — отказ, именованный, до сети), "
                             "который живой HEAD --branch ОБЯЗАН совпасть с ДО единой записи. "
                             "Один файл в этом режиме ВСЕГДА идёт через Git Data API (как батч) — "
                             "Contents API не пинует родителя. STOP-on-drift без авто-ребейза — "
                             "расхождение, 409/422 и неизмеренный live-sha ВСЕ становятся "
                             "отказом, а не попыткой подстроиться; --dry-run тоже сверяет живой "
                             "HEAD. Не передан (умолчание) → поведение НЕ МЕНЯЕТСЯ: прежний "
                             "rebase_append/409-пересборка, на которые полагаются "
                             "автономные циклы. `--allow-overwrite` эти отказы НЕ снимает.")
    parser.add_argument("--dry-run", action="store_true", help="Проверить без пуша")
    parser.add_argument("--pat", help="GitHub PAT (переопределяет Keychain/env/файл)")
    parser.add_argument("--allow-overwrite", action="store_true",
                        help="ОСОЗНАННО стереть правку, появившуюся на remote после нашей базы "
                             "(по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-name-loss", action="store_true",
                        help="ОСОЗНАННО потерять имя, которого НЕТ в базе рабочей копии "
                             "(то есть которое автор не удалял, а не видел). "
                             "`--allow-overwrite` этого не снимает — согласия разные")
    parser.add_argument("--allow-stale-base", action="store_true",
                        help="ОСОЗНАННО отдать строки, которых нет в копии, хотя замер говорит,\n"
                             "что копия основана на ПРЕДКЕ HEAD, а не на HEAD. "
                             "`--allow-overwrite` этого не снимает — согласия разные")
    parser.add_argument("--allow-toolchain-mismatch", action="store_true",
                        help="ОСОЗНАННО пушить инструментом, который разошёлся с копией в дереве "
                             "отправляемых файлов (по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-owner-choice-write", action="store_true",
                        help="ОСОЗНАННО доставить карточку, ставящую owner_choice без единого "
                             "признака авторства (по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-change-evidence-unmeasured", action="store_true",
                        help="ОСОЗНАННО доставить набор, удаления в котором НЕ ИЗМЕРЕНЫ (git/база "
                             "недоступны). Отказ из-за удаления БЕЗ записи этим не снимается")
    parser.add_argument("--allow-bytes-drift", action="store_true",
                        help="ОСОЗНАННО доставить байты, разошедшиеся со слепком, "
                             "снятым в момент решения «отправляю это» (по умолчанию "
                             "такой пуш отклоняется: все гейты судили бы ДРУГИЕ байты)")
    parser.add_argument("--allow-not-python", action="store_true",
                        help="ОСОЗНАННО доставить *.py, который НЕ РАЗБИРАЕТСЯ "
                             "интерпретатором (по умолчанию такой пуш отклоняется: "
                             "01.11 так уехал card_acceptance.py с unterminated "
                             "string literal, и реестр проб приёмки умер целиком)")
    parser.add_argument("--allow-open-mutation-window", action="store_true",
                        help="ОСОЗНАННО доставить файл из дерева, где открыто окно "
                             "мутационного прибора (по умолчанию такой пуш отклоняется: "
                             "в дереве может лежать мутант, неотличимый от кода)")
    parser.add_argument("--allow-prod-root-relative", action="store_true",
                        help="ОСОЗНАННО читать ОТНОСИТЕЛЬНЫЕ пути от ПРОД-дерева "
                             "(/Users/yuriikulieshov/Documents/SPA_Claude), даже когда "
                             "позвали из другого дерева; по умолчанию такой путь "
                             "ОТКЛОНЯЕТСЯ с печатью всех кандидатов (ADR-796)")
    parser.add_argument("--allow-adr-collision", action="store_true",
                        help="ОСОЗНАННО доставить решение под номером, уже занятым на origin, "
                             "или вне реестра INDEX.md (по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-fat-adr-title", action="store_true",
                        help="ОСОЗНАННО доставить реестр решений, у которого колонка "
                             "«Заголовок» длиннее предела (по умолчанию такой пуш "
                             "отклоняется: толстая строка молча красит "
                             "test_adr_index_titles на main, а починка стои́т один "
                             "вызов `adr_number.py titles --write`)")
    parser.add_argument("--allow-stale-board-status", action="store_true",
                        help="ОСОЗНАННО доставить карточку трекера, о которой доска "
                             "`_BOARD.md` несёт ДРУГОЙ статус (ось 2, ADR-1062; по "
                             "умолчанию такой пуш отклоняется: замер 400 вершин дал "
                             "59 пар, и доска РАЗДУВАЛА очередь — говорила `new`/"
                             "`needs-owner` о карточке, объявлявшей `done`)")
    parser.add_argument("--allow-cardless-board", action="store_true",
                        help="ОСОЗНАННО доставить карточку трекера, которую доска "
                             "`_BOARD.md` не называет (по умолчанию такой пуш "
                             "отклоняется: карточка без строки для читателя индекса "
                             "не существует, а починка стои́т один вызов "
                             "`build_tracker_board.py` + доска в наборе)")
    parser.add_argument("--allow-uncensused-module", action="store_true",
                        help="ОСОЗНАННО доставить НОВЫЙ публичный модуль "
                             "`spa_core/analytics/`, которого перепись "
                             "`_untiered_census.py` не называет (по умолчанию "
                             "такой пуш отклоняется: для знаменателя метрики "
                             "модуль вне реестра И вне переписи не существует, а "
                             "починка стои́т один вызов "
                             "`audit_untiered_analytics.py --emit-markup` + "
                             "перепись в наборе)")
    parser.add_argument("--allow-ungated-ref-read", action="store_true",
                        help="ОСОЗНАННО доставить `*.py`, добавляющий чтение "
                             "`origin/<ветка>`, свежесть которой не доказана "
                             "(по умолчанию такой пуш отклоняется: он растит "
                             "предмет храповика ADR-362 и красит сторожа на "
                             "`main`; долг, существовавший ДО доставки, отказа "
                             "не вызывает)")
    parser.add_argument("--allow-unfalsifiable-ci-claim", action="store_true",
                        help="ОСОЗНАННО доставить файл носителя (карточка "
                             "трекера, `docs/journal/*.md`), добавляющий "
                             "претензию о прогоне CI, которая своего прогона "
                             "НЕ называет (по умолчанию такой пуш отклоняется: "
                             "перемерить такую претензию нечем, и следующий "
                             "цикл чинит то, чего нет — ADR-1124/1125; долг, "
                             "существовавший ДО доставки, отказа не вызывает)")
    parser.add_argument("--allow-prose-placeholder", action="store_true",
                        help="ОСОЗНАННО доставить страницу `*.md`, которая "
                             "ДОБАВЛЯЕТ заглушку ВНУТРИ ПРОЗЫ — ЗАГЛАВНОЕ "
                             "имя в позиции доказательства, которого не "
                             "производит ничто в системе (по умолчанию "
                             "такой пуш отклоняется: ADR-1283; давний "
                             "предмет, вердикт системы, ссылка на запись и "
                             "цитата улики в ограждённом блоке отказа НЕ "
                             "вызывают)")
    parser.add_argument("--allow-evidence-placeholder", action="store_true",
                        help="ОСОЗНАННО доставить страницу, которая ДОБАВЛЯЕТ "
                             "токен-заглушку в позицию доказательства (по "
                             "умолчанию такой пуш отклоняется: заглушка есть "
                             "ЧЕТВЁРТОЕ состояние числа и выглядит как первое, "
                             "поэтому следующий цикл читает её как ответ — "
                             "ADR-1239; заглушка, уже лежащая на origin, "
                             "отказа не вызывает)")
    parser.add_argument("--allow-colliding-order-heading", action="store_true",
                        help="ОСОЗНАННО доставить карточку-тетрадь, у которой "
                             "ДВА РАЗНЫХ тела лежат под ОДНИМ заголовком "
                             "живого заказа (по умолчанию такой пуш "
                             "отклоняется: следующий цикл ищет живой заказ "
                             "`grep`-ом по этому заголовку и не узнает, какой "
                             "из двух читать — ADR-1220; двойник, уже лежащий "
                             "на origin, отказа не вызывает)")
    parser.add_argument("--allow-dangling-successor", action="store_true",
                        help="ОСОЗНАННО доставить карточку-тетрадь, в которой "
                             "заглушка снятого заказа ссылается на преемника, "
                             "которого в тетради НЕТ, либо которая остаётся "
                             "БЕЗ ЕДИНОГО живого заказа (по умолчанию такой "
                             "пуш отклоняется: по этой ссылке следующий цикл "
                             "и находит, что ему делать — ADR-1243; обрыв, "
                             "уже лежащий на origin, отказа не вызывает)")
    parser.add_argument("--allow-archive-forward-ref", action="store_true",
                        help="ОСОЗНАННО доставить страницу, у которой ссылка "
                             "ВПЕРЁД из архива ведёт в пустоту либо по "
                             "неверному адресу (по умолчанию такой пуш "
                             "отклоняется: по этой ссылке следующий цикл и "
                             "находит живой заказ — ADR-1330; находка, уже "
                             "лежащая на origin, отказа не вызывает)")
    parser.add_argument("--archive-forward-scope", default=None,
                        help="ОХВАТ ПРЕДМЕТА двадцать первой двери "
                             "(ADR-1332): образцы через запятую. Умолчание — "
                             "ИЗМЕРЕННАЯ поверхность "
                             "`archive_forward_reference_census.SURFACE_GLOBS`"
                             " (ВЫБОР ПЕЧАТАЕТСЯ). Вход, не назвавший ни "
                             "одного образца, даёт НЕ ИЗМЕРЕНО с причиной, а "
                             "не возврат к умолчанию")
    args = parser.parse_args()

    allow_overwrite = bool(args.allow_overwrite) or \
        os.environ.get("SPA_PUSH_ALLOW_OVERWRITE") == "1"
    allow_name_loss = bool(args.allow_name_loss) or \
        os.environ.get("SPA_PUSH_ALLOW_NAME_LOSS") == "1"
    allow_stale_base = bool(args.allow_stale_base) or \
        os.environ.get("SPA_PUSH_ALLOW_STALE_BASE") == "1"
    allow_toolchain = bool(args.allow_toolchain_mismatch) or \
        os.environ.get("SPA_PUSH_ALLOW_TOOLCHAIN_MISMATCH") == "1"
    allow_adr = bool(args.allow_adr_collision) or \
        os.environ.get("SPA_PUSH_ALLOW_ADR_COLLISION") == "1"
    allow_open_window = bool(args.allow_open_mutation_window) or \
        os.environ.get("SPA_PUSH_ALLOW_OPEN_MUTATION_WINDOW") == "1"
    allow_bytes_drift = bool(args.allow_bytes_drift) or \
        os.environ.get("SPA_PUSH_ALLOW_BYTES_DRIFT") == "1"
    allow_not_python = bool(args.allow_not_python) or \
        os.environ.get("SPA_PUSH_ALLOW_NOT_PYTHON") == "1"
    allow_fat_title = bool(args.allow_fat_adr_title) or \
        os.environ.get("SPA_PUSH_ALLOW_FAT_ADR_TITLE") == "1"
    allow_cardless_board = bool(args.allow_cardless_board) or \
        os.environ.get("SPA_PUSH_ALLOW_CARDLESS_BOARD") == "1"
    allow_stale_board_status = bool(args.allow_stale_board_status) or \
        os.environ.get("SPA_PUSH_ALLOW_STALE_BOARD_STATUS") == "1"
    allow_uncensused_module = bool(args.allow_uncensused_module) or \
        os.environ.get("SPA_PUSH_ALLOW_UNCENSUSED_MODULE") == "1"
    allow_ungated_ref_read = bool(args.allow_ungated_ref_read) or \
        os.environ.get("SPA_PUSH_ALLOW_UNGATED_REF_READ") == "1"
    allow_unfalsifiable_ci_claim = bool(args.allow_unfalsifiable_ci_claim) or \
        os.environ.get("SPA_PUSH_ALLOW_UNFALSIFIABLE_CI_CLAIM") == "1"
    allow_colliding_order = bool(args.allow_colliding_order_heading) or \
        os.environ.get("SPA_PUSH_ALLOW_COLLIDING_ORDER_HEADING") == "1"
    allow_evidence_placeholder = bool(args.allow_evidence_placeholder) or \
        os.environ.get("SPA_PUSH_ALLOW_EVIDENCE_PLACEHOLDER") == "1"
    allow_dangling_successor = bool(args.allow_dangling_successor) or \
        os.environ.get("SPA_PUSH_ALLOW_DANGLING_SUCCESSOR") == "1"
    allow_archive_forward_ref = bool(args.allow_archive_forward_ref) or \
        os.environ.get("SPA_PUSH_ALLOW_ARCHIVE_FORWARD_REF") == "1"
    #: Охват предмета 21-й двери: флаг СТАРШЕ переменной окружения (тот же
    #: порядок, что у всех обходов выше), `None` = ИЗМЕРЕННОЕ умолчание.
    archive_forward_scope = args.archive_forward_scope or \
        os.environ.get("SPA_PUSH_ARCHIVE_FORWARD_SCOPE") or None
    allow_owner_choice = bool(args.allow_owner_choice_write) or \
        os.environ.get("SPA_PUSH_ALLOW_OWNER_CHOICE_WRITE") == "1"
    allow_ce_unmeasured = bool(args.allow_change_evidence_unmeasured) or \
        os.environ.get("SPA_PUSH_ALLOW_CHANGE_EVIDENCE_UNMEASURED") == "1"
    # Объявляется ДО пина намеренно: пин спрашивает БАЙТЫ, а значит обязан уже
    # знать, байты какого файла он берёт. Согласие, прочитанное после пина,
    # опоздало бы на то самое наблюдение, ради которого пин и снимается.
    declare_prod_root_relative(
        bool(args.allow_prod_root_relative)
        or os.environ.get("SPA_PUSH_ALLOW_PROD_ROOT_RELATIVE") == "1")

    # Собираем все файлы из всех источников
    all_files: list = []
    if args.files_pos:
        all_files.extend(args.files_pos)
    if args.file:
        all_files.append(args.file)
    if args.files:
        all_files.extend(args.files)

    if not all_files:
        parser.error("Укажи файлы (positional) или --file / --files")

    # Авто-сообщение если не указано
    message = args.message or f"chore: push {len(all_files)} file(s) via push_to_github.py"

    # ── СЛЕПОК ОТПРАВЛЯЕМЫХ БАЙТОВ (ADR-774) — ПЕРВЫМ, до ВСЕХ гейтов ───────
    # Порядок здесь не вкусовой: смысл пина в том, чтобы каждый гейт ниже судил
    # ровно те байты, которые потом уедут. Снятый ПОСЛЕ любого гейта слепок
    # оставил бы этому гейту своё окно, то есть воспроизвёл бы предмет ADR-774
    # на один шаг короче. Идёт и в `--dry-run`: превью обязано показывать тот
    # же манифест и тот же отказ, что настоящий пуш.
    # Дверь «дерево НАЗВАНО» (ADR-796) отказывает ЗДЕСЬ, внутри пина, а не
    # отдельным гейтом перед ним: вопрос «байты какого файла» стоит ДО вопроса
    # «те ли это байты», и пин, снятый с чужого файла, подтвердил бы подмену.
    try:
        pin_delivery_bytes(all_files, allow_drift=allow_bytes_drift)
    except AmbiguousDeliveryTree as e:
        print(f"\nОТКАЗ (дерево доставки не названо): {e}", file=sys.stderr)
        sys.exit(DELIVERY_TREE_EXIT)

    # ── СЛЕПОК ПЕРЕНОСА (ADR-1066) — сразу за пином байтов ───────────────────
    # Порядок не вкусовой: архив читается ЕДИНСТВЕННОЙ дверью
    # `read_delivery_bytes`, а она сверяет прочитанное со слепком, то есть до
    # пина отвечать ещё нечем. Зовётся ОБЕИМИ дверями доставки и в `--dry-run`:
    # превью обязано показывать тот же перенос и тот же отказ, что настоящий
    # пуш. Реализация одна, дверей две.
    pin_relocated_records(all_files)

    # ── А ЭТИ БАЙТЫ ВООБЩЕ PYTHON? (ADR-886) — сразу за пином, до всех гейтов ─
    # Порядок здесь тоже не вкусовой. Вопрос «являются ли байты кодом» стоит
    # РАНЬШЕ каждого вопроса о том, что именно этот код делает: сверка
    # инструмента доставки, окно прибора, номера ADR, запись ответа владельца и
    # owner-gate сайта судят СМЫСЛ уезжающего, а смысла у неразбираемых байтов
    # нет вовсе. Байты берутся дверью `read_delivery_bytes`, то есть сверяются
    # со слепком тем же чтением — своего чтения у гейта нет намеренно (ADR-774).
    # Идёт и в `--dry-run`: превью обязано показывать тот же отказ.
    try:
        enforce_delivery_compiles(all_files, allow=allow_not_python)
    except DeliveredBytesAreNotPython as e:
        print(f"\nОТКАЗ (уезжающее не является Python): {e}", file=sys.stderr)
        sys.exit(NOT_PYTHON_EXIT)
    except DeliveryBytesDrifted as e:
        # Дверь байтов отказала внутри третьей оси: это ЕЁ отказ и её код, а не
        # «не Python». Подменить имя здесь значило бы потерять ответ ADR-774.
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── СВЕРКА ИНСТРУМЕНТА ДОСТАВКИ — ДО owner-gate и до сети ────────────────
    # Стоит первой намеренно: owner-gate ниже зовёт `check_owner_gate.py`,
    # лежащий РЯДОМ с запущенным пушером, поэтому устаревший инструмент — это
    # ещё и устаревший гейт. Проверка идёт и в `--dry-run`: превью обязано
    # показывать тот же отказ, что и настоящий пуш.
    try:
        enforce_delivery_toolchain(all_files, allow=allow_toolchain)
    except ToolchainMismatch:
        sys.exit(5)

    # ── ОКНО МУТАЦИОННОГО ПРИБОРА (ADR-772) — до сети, для ЛЮБОГО контекста ──────
    # Стоит сразу за сверкой инструмента: оба вопроса об ОДНОМ — «те ли это байты,
    # которые автор собрал и протестировал». Сверка отвечает про инструмент доставки,
    # этот гейт — про сам уезжающий код. Идёт и в --dry-run: превью обязано показывать
    # тот же отказ, что настоящий пуш. Реализация ОДНА, её же зовёт batch-CLI.
    try:
        enforce_no_delivered_mutant(all_files, allow=allow_open_window)
    except DeliveredMutant:
        sys.exit(MUTATION_WINDOW_EXIT)

    # ── ИНТЕРЛОК НОМЕРОВ ADR — до сети, для ЛЮБОГО контекста ─────────────────────
    # Номер решения выбирается взглядом на каталог в НАЧАЛЕ работы, а приземляется через
    # час-два: 2026-08-08 две пары сессий столкнулись на ADR-073 и ADR-076 за один день.
    # Единственный момент, когда занятость номера ещё можно измерить и уже поздно не стало,
    # — этот. Здесь же ловится «решение уехало вне реестра»: сейчас это краснит main тестом
    # test_live_registry_of_decisions_is_intact уже ПОСЛЕ приземления, то есть по чужим следам.
    # Гейт судит ТОЛЬКО уезжающие решения (пуш без docs/decisions/ его не замечает), поэтому
    # предсуществующий дубль ADR-067 не запирает посторонние доставки. Не привязан к
    # SPA_AUTONOMOUS: столкновение номеров — объективное измерение, а не суждение владельца,
    # и attended-сессии сталкивались ровно так же.
    # Реализация — ОДНА (`enforce_adr_numbers`), её же зовёт push_to_github_batch.py:
    # блок строками жил здесь и только здесь, а вторая дверь пропускала столкновения.
    try:
        enforce_adr_numbers(all_files, allow=allow_adr)
    except AdrNumberCollision:
        sys.exit(ADR_INTERLOCK_EXIT)

    # ── КОЛОНКА «ЗАГОЛОВОК» РЕЕСТРА (ADR-889) — сразу за интерлоком номеров ──────
    # Порядок не вкусовой: оба гейта судят ОДИН файл `docs/decisions/INDEX.md`, и
    # вопросы у них разные — «номер свободен и строка в реестре есть» против
    # «вторая ячейка этой строки есть ЗАГОЛОВОК, а не пересказ». Интерлок номеров
    # отвечает на первый верно и о длине не знает ничего, поэтому четыре толстые
    # строки (ADR-853 · 854 · 886 · 887) прошли через него молча. Гейт идёт и в
    # `--dry-run`: превью обязано показывать тот же отказ. Реализация ОДНА, её же
    # зовёт batch-CLI — иначе вторая дверь доставки пропускала бы класс целиком.
    try:
        enforce_delivery_adr_titles(all_files, allow=allow_fat_title)
    except DeliveredAdrTitleIsFat as e:
        print(f"\nОТКАЗ (заголовок строки реестра длиннее предела): {e}",
              file=sys.stderr)
        sys.exit(FAT_ADR_TITLE_EXIT)
    except DeliveryBytesDrifted as e:
        # Дверь байтов отказала внутри четвёртой оси: это ЕЁ отказ и её код, а не
        # «толстый заголовок». Подменить имя здесь значило бы потерять ответ ADR-774.
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НАЗОВЁТ ЛИ ДОСКА УЕЗЖАЮЩУЮ КАРТОЧКУ (ADR-1060) — за колонкой реестра ────
    # Порядок не вкусовой: оба гейта судят ПРОИЗВОДНЫЙ ИНДЕКС, который читает
    # человек, — реестр решений и доску очереди. Вопросы разные («вторая ячейка
    # строки есть заголовок» против «строка о карточке вообще есть»), и сосед о
    # трекере не знает ничего. Гейт идёт и в `--dry-run`: превью обязано
    # показывать тот же отказ. Реализация ОДНА, её же зовёт batch-CLI — иначе
    # вторая дверь доставки пропускала бы класс целиком.
    try:
        enforce_delivery_board_row(
            all_files, allow=allow_cardless_board,
            allow_stale_status=allow_stale_board_status)
    except DeliveredCardHasNoBoardRow as e:
        print(f"\nОТКАЗ (доска не называет уезжающую карточку): {e}",
              file=sys.stderr)
        sys.exit(CARDLESS_BOARD_EXIT)
    except DeliveredCardBoardStatusDiffers as e:
        # Свой код, а не 17: читатель обязан отличить «строки нет» от «статус
        # на ней другой» — это РАЗНЫЕ утверждения об индексе (ADR-1062).
        print(f"\nОТКАЗ (доска несёт о уезжающей карточке другой статус): {e}",
              file=sys.stderr)
        sys.exit(STALE_BOARD_STATUS_EXIT)
    except DeliveryBytesDrifted as e:
        # Дверь байтов отказала внутри десятой оси: это ЕЁ отказ и её код, а не
        # «нет строки на доске». Подменить имя здесь значило бы потерять ответ
        # ADR-774.
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НАЗОВЁТ ЛИ ПЕРЕПИСЬ УЕЗЖАЮЩИЙ МОДУЛЬ (ADR-1073) — за строкой доски ──────
    # Третий сосед того же рода: оба гейта выше судят ПРОИЗВОДНЫЙ ИНДЕКС, который
    # читает человек (реестр решений, доска очереди), этот — производную ПЕРЕПИСЬ,
    # от которой считается знаменатель метрики. Вопрос другой («имя модуля в
    # переписи» против «строка о карточке»), и ни один сосед о пакете аналитики не
    # знает ничего. Гейт идёт и в `--dry-run`: превью обязано показывать тот же
    # отказ. Реализация ОДНА, её же зовёт batch-CLI — иначе вторая дверь доставки
    # пропускала бы класс целиком.
    try:
        enforce_delivery_census_names(all_files, allow=allow_uncensused_module,
                                      runner_file=__file__)
    except DeliveredModuleIsNotInTheCensus as e:
        print(f"\nОТКАЗ (перепись не называет уезжающий модуль): {e}",
              file=sys.stderr)
        sys.exit(UNCENSUSED_MODULE_EXIT)
    except DeliveryBytesDrifted as e:
        # Дверь байтов отказала внутри одиннадцатой оси: это ЕЁ отказ и её код.
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── РАСТИТ ЛИ ДОСТАВКА ДОЛГ НЕПРОВЕРЕННЫХ ЧТЕНИЙ ССЫЛКИ (ADR-1112) ──────────
    # Четвёртый сосед того же рода, и спрашивает он не индекс и не перепись, а
    # СВЕЖЕСТЬ ссылки, которую уезжающий код читает. Мерка дифференциальная:
    # предмет на `origin/main` непуст, поэтому «дерево расходится с базой» о ЭТОЙ
    # доставке не говорит ничего. Гейт идёт и в `--dry-run`: превью обязано
    # показывать тот же отказ. Реализация ОДНА, её же зовёт batch-CLI.
    try:
        enforce_delivery_ref_provenance(all_files, allow=allow_ungated_ref_read,
                                        runner_file=__file__)
    except DeliveryGrowsUngatedRefReads as e:
        print(f"\nОТКАЗ (доставка растит долг непроверенных чтений): {e}",
              file=sys.stderr)
        sys.exit(UNGATED_REF_READ_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── ДОБАВЛЯЕТ ЛИ ДОСТАВКА ПРЕТЕНЗИЮ О CI БЕЗ СВОЕГО ПРОГОНА (ADR-1126) ──────
    # Пятый сосед того же рода, и спрашивает он уезжающий ТЕКСТ, а не байты кода:
    # «CI RED 140 имён» без номера прогона перемерить нечем, и следующий цикл
    # чинит то, чего нет. Мерка дифференциальная: предмет на `origin/main` непуст
    # (журналы 5 из 429), поэтому порог «претензий без личности нет» запер бы
    # чужой долг. Гейт идёт и в `--dry-run`: превью обязано показывать тот же
    # отказ. Реализация ОДНА, её же зовёт batch-CLI.
    try:
        enforce_delivery_ci_claim_identity(
            all_files, allow=allow_unfalsifiable_ci_claim, runner_file=__file__)
    except DeliveryGrowsUnfalsifiableCiClaims as e:
        print(f"\nОТКАЗ (претензия о прогоне CI без своей личности): {e}",
              file=sys.stderr)
        sys.exit(CI_CLAIM_IDENTITY_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── ОДНОЗНАЧЕН ЛИ ЖИВОЙ ЗАКАЗ ТЕТРАДИ, КОТОРЫЙ ОСТАВИТ ЭТОТ ПУШ (ADR-1220) ──
    # Шестой сосед того же рода. Спрашивает он не байты кода и не претензию о
    # прогоне, а ОДНОЗНАЧНОСТЬ заголовка, по которому следующий цикл находит
    # живой заказ: 09.12 под `### Заказ G1175 (следующему циклу)` лежали ДВА
    # РАЗНЫХ тела, и СЧЁТ заголовков отвечал `5 = 5`. Мерка дифференциальная:
    # двойник уже лежал на origin, поэтому порог «двойников нет» запер бы чужую
    # починку. Гейт идёт и в `--dry-run`: превью обязано показывать тот же
    # отказ. Реализация ОДНА, её же зовёт batch-CLI.
    try:
        enforce_delivery_order_heading_unique(
            all_files, allow=allow_colliding_order, runner_file=__file__)
    except DeliveryGrowsAmbiguousOrderHeadings as e:
        print(f"\nОТКАЗ (доставка делает живой заказ неоднозначным): {e}",
              file=sys.stderr)
        sys.exit(ORDER_HEADING_AMBIGUITY_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ РАСТИТ ЛИ ЭТОТ ПУШ ЗАГЛУШКИ В ПОЗИЦИИ ДОКАЗАТЕЛЬСТВА (ADR-1239) ────
    # Седьмой сосед того же рода и шестнадцатая дверь семейства. Спрашивает он
    # не байты кода, не претензию о прогоне и не однозначность заголовка, а
    # ЕСТЬ ЛИ В БЛОКЕ УЛИКИ сама улика: 10.12 под строкой «полный лог» лежала
    # ОДИНОКАЯ строка-заглушка, и на этом логе стояла ВСЯ приёмка ADR-1237.
    # Мерка дифференциальная: заглушка чужого цикла может уже лежать на origin,
    # поэтому порог «заглушек нет» запер бы чужую починку (урок ADR-1073).
    # Гейт идёт и в `--dry-run`: превью обязано показывать тот же отказ.
    # Реализация ОДНА, её же зовёт batch-CLI.
    try:
        enforce_delivery_no_evidence_placeholder(
            all_files, allow=allow_evidence_placeholder, runner_file=__file__)
    except DeliveryGrowsEvidencePlaceholders as e:
        print(f"\nОТКАЗ (доставка растит заглушку в позиции доказательства): "
              f"{e}", file=sys.stderr)
        sys.exit(EVIDENCE_PLACEHOLDER_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ РАСТИТ ЛИ ЭТОТ ПУШ ЗАГЛУШКУ ВНУТРИ ПРОЗЫ (ADR-1283) ───────────────
    # Семнадцатая ОСЬ того же вопроса, что шестнадцатая дверь, и своя дверь
    # семейства. Шестнадцатая судит строку, ВСЮ состоящую из токена, и предел
    # объявляет сама; 15.12 у формы «заглушка ВНУТРИ прозы» появился первый
    # измеренный член — подстановочная переменная вместо числа мутаций в строке
    # приёмки заказа, найденная ЧЕЛОВЕКОМ, а не гейтом. Ось своя и
    # ПРОВЕНАНСНАЯ: в позиции доказательства стои́т имя, которого не производит
    # ничто в системе. Мерка дифференциальная — давний предмет НАЗЫВАЕТСЯ.
    allow_prose_placeholder = bool(
        getattr(args, "allow_prose_placeholder", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_PROSE_PLACEHOLDER") == "1"
    try:
        enforce_delivery_no_prose_placeholder(
            all_files, allow=allow_prose_placeholder, runner_file=__file__)
    except DeliveryGrowsProsePlaceholders as e:
        print(f"\nОТКАЗ (доставка растит заглушку внутри прозы): {e}",
              file=sys.stderr)
        sys.exit(PROSE_PLACEHOLDER_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ ОБРЫВАЕТ ЛИ ЭТОТ ПУШ ЦЕПЬ ПРЕЕМНИКОВ ТЕТРАДИ (ADR-1243) ───────────
    # Восьмой сосед того же рода и семнадцатая дверь семейства. Спрашивает он
    # не байты кода, не претензию о прогоне, не однозначность заголовка и не
    # улику в блоке, а СУЩЕСТВОВАНИЕ АДРЕСАТА ССЫЛКИ: 10.12 заглушка G1193
    # объявляла «живой заказ — G1194 ниже», а `### Заказ G1194` в карточке не
    # существовало, и карточка приказа уехала на origin без единого живого
    # заказа. Прибор ADR-1220 вышел тогда кодом 0 и был ПРАВ — он судит
    # КРАТНОСТЬ и ТЕЛО, а не существование адресата. Мерка дифференциальная:
    # замер 11.12 нашёл на чистом origin ШЕСТЬ висячих ссылок, поэтому порог
    # «висячих нет» запер бы чужую починку (урок ADR-1073). Гейт идёт и в
    # `--dry-run`: превью обязано показывать тот же отказ. Реализация ОДНА,
    # её же зовёт batch-CLI.
    try:
        enforce_delivery_order_successor_exists(
            all_files, allow=allow_dangling_successor, runner_file=__file__)
    except DeliveryGrowsDanglingSuccessors as e:
        print(f"\nОТКАЗ (доставка обрывает цепь преемников тетради): {e}",
              file=sys.stderr)
        sys.exit(DANGLING_SUCCESSOR_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ ВЕДЁТ ЛИ ССЫЛКА ВПЕРЁД ИЗ АРХИВА В ПУСТОТУ (ADR-1330) ─────────────
    # Двадцать первая дверь семейства и ОБРАТНОЕ направление к соседу выше: та
    # судит цепь ВНУТРИ тетради, эта — претензию, написанную В АРХИВЕ про то,
    # где лежит живой заказ. У претензии ДВА конца в РАЗНЫХ файлах, поэтому ни
    # один сосед её не видит по построению: 21.12 мёртвая сессия дописала
    # архиву «живой заказ — G1280 в карточке» и умерла, не написав G1280
    # НИГДЕ. Вопрос — про origin ПОСЛЕ доставки, а не про дерево: архив,
    # пересобранный рядом и не включённый в `--files`, туда не попадёт. Мерка
    # дифференциальная (замер 21.12 — ТРИ давних находки на чистом origin).
    # Гейт идёт и в `--dry-run`: превью обязано показывать тот же отказ.
    # Реализация ОДНА, её же зовёт batch-CLI.
    try:
        enforce_delivery_archive_forward_reference(
            all_files, allow=allow_archive_forward_ref, runner_file=__file__,
            scope=archive_forward_scope)
    except DeliveryGrowsArchiveForwardRefs as e:
        print(f"\nОТКАЗ (доставка растит ссылку вперёд в пустоту): {e}",
              file=sys.stderr)
        sys.exit(ARCHIVE_FORWARD_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── ИНТЕРЛОК ЗАПИСИ ОТВЕТА ВЛАДЕЛЬЦА — до сети, для ЛЮБОГО контекста ─────────
    # `owner_choice` — запись ОТВЕТА ВЛАДЕЛЬЦА, и до цикла #439 написать в неё мог кто
    # угодно: 2026-08-29 коммит 765363a8e поставил `owner_choice: "2"` карточке, где
    # владелец ещё не отвечал (он ответил кнопкой 1 на 6 ч 20 мин позже). Единственная
    # дверь, через которую ручная правка попадает на origin, — этот пуш. Не привязан к
    # SPA_AUTONOMOUS: подпись именем владельца одинаково неверна в любом контексте, и
    # аварию совершила attended-сессия. Реализация ОДНА, её же зовёт batch-CLI.
    try:
        enforce_owner_choice_authorship(all_files, allow=allow_owner_choice)
    except OwnerChoiceUnmeasured:
        # ПЕРВЫМ, потому что это ПОДКЛАСС: поймай сперва базовый — и «не измерено»
        # навсегда уедет под кодом находки, то есть класс ADR-869 вернётся на выходе
        # из той же функции, из которой его только что убрали.
        sys.exit(OWNER_CHOICE_UNMEASURED_EXIT)
    except OwnerChoiceUnattributed:
        sys.exit(OWNER_CHOICE_INTERLOCK_EXIT)

    # ── ИНТЕРЛОК ЗАПИСИ ИЗМЕНЕНИЯ (ADR-537) — до сети, для ЛЮБОГО контекста ─────────
    # Значимое удаление (функция денежного пути/статуса, маршрут API, публичный элемент сайта)
    # уезжает только со ссылкой на запись изменения. Реализация одна, её же зовёт batch-CLI.
    try:
        enforce_change_evidence(all_files, message, allow_unmeasured=allow_ce_unmeasured)
    except ChangeEvidenceMissing:
        sys.exit(CHANGE_EVIDENCE_EXIT)

    # ── OWNER-GATE INTERLOCK (ADR-OWN-2026-07) — autonomous context ONLY ──────────
    # In the autonomous orchestrator (SPA_AUTONOMOUS=1) any push touching landing/ MUST
    # have passed the owner-gate guard via scripts/safe_site_push.py (which sets
    # SPA_SITE_PUSH_VERIFIED=1). If not, re-run the guard here and FAIL CLOSED. Attended
    # sessions and the deterministic custodian run WITHOUT SPA_AUTONOMOUS → unaffected.
    # ── PUBLICATION GATE (ADR-630) — ANY context: the shelf of public numbers never leaves unverified.
    #    safe_site_push.py runs the same gate and marks SPA_SITE_PUSH_VERIFIED=1; a direct push is checked here.
    if not args.dry_run and os.environ.get("SPA_SITE_PUSH_VERIFIED") != "1":
        _pub = publication_gate_verdict(all_files, runner_file=__file__)
        if _pub["kind"] == PUB_GATE_REFUSED:
            print(f"BLOCKED (publication gate REFUSED, rc={_pub['rc']}): {_pub['detail']}. "
                  f"The site-numbers shelf goes public only through "
                  f"scripts/safe_site_push.py with an owner approval. Not pushing.",
                  file=sys.stderr)
            sys.exit(PUBLICATION_GATE_EXIT)
        if _pub["kind"] == PUB_GATE_UNMEASURED:
            print(f"BLOCKED (publication gate NOT MEASURED, rc={_pub['rc']}): "
                  f"{_pub['detail']}. Про одобрение витрины НЕ сказано ничего — звать "
                  f"владельца подписывать неизмеренное нельзя, сперва разобрать, почему "
                  f"ворота не ответили. Not pushing.", file=sys.stderr)
            sys.exit(PUBLICATION_GATE_UNMEASURED_EXIT)

    # Своей КОПИИ этой ветки здесь больше нет (карточка
    # `inbox-interlok-owner-gate-zhivet-dvumya-doslov`, тот же порядок, что ADR-871 у
    # ворот публикации выше): читатель внешнего owner-gate ОДИН на оба CLI —
    # `owner_gate_verdict`. Контекст (автономность, метка `safe_site_push.py`) и путь к
    # сторожу живут ВНУТРИ читателя; CLI решает только КОД ВОЗВРАТА.
    if not args.dry_run:
        _og = owner_gate_verdict(all_files, message, runner_file=__file__)
        if _og["kind"] == OWNER_GATE_REFUSED:
            print(f"BLOCKED (owner-gate REFUSED, rc={_og['rc']}): {_og['detail']}. "
                  f"Autonomous site push must go through scripts/safe_site_push.py → "
                  f"owner card. Not pushing.", file=sys.stderr)
            sys.exit(3)
        if _og["kind"] == OWNER_GATE_UNMEASURED:
            print(f"BLOCKED (owner-gate NOT MEASURED, rc={_og['rc']}): {_og['detail']}. "
                  f"Not pushing.", file=sys.stderr)
            sys.exit(OWNER_GATE_UNMEASURED_EXIT)

    # PAT
    if args.pat and args.pat.strip():
        pat = args.pat.strip()
    else:
        try:
            pat = get_pat()
        except RuntimeError as e:
            print(str(e))
            sys.exit(2)

    if args.dry_run:
        print(f"DRY RUN — репо: {args.repo}, ветка: {args.branch}, файлов: {len(all_files)}")
        if len(all_files) > 1:
            print("  (реальный пуш уложил бы изменённые файлы в ОДИН коммит)")
    else:
        print(f"Пушу {len(all_files)} файл(ов) в {args.repo} ({args.branch})...")

    # ── НАБОР ФАЙЛОВ = ОДИН КОММИТ ───────────────────────────────────────────
    # Contents API берёт по одному файлу за вызов ⇒ N взаимозависимых файлов
    # приземлялись N коммитами, и промежуточные состояния `main` были красными
    # (измерено на реальных прогонах Actions, цикл #48). Набор уезжает атомарно.
    # Одиночный файл — прежним путём: один PUT = один коммит, менять нечего.
    # Отката «дошлю по одному» НЕТ по требованию карточки: Git Data API
    # недоступен → честный отказ, а не тихий возврат к рваной доставке.
    if len(all_files) > 1 and not args.dry_run:
        try:
            result = batch_push(pat, all_files, message, args.repo, args.branch,
                                allow_overwrite=allow_overwrite,
                                allow_name_loss=allow_name_loss,
                                allow_stale_base=allow_stale_base,
                                expected_base=args.expected_base)
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            print(f"\nFAIL HTTP {e.code}: {body[:500]}")
            print("Файлы НЕ досылались по одному: рваный набор на main — то, "
                  "что этот путь и устраняет (fail-CLOSED).", file=sys.stderr)
            sys.exit(1)
        except AmbiguousDeliveryTree as e:
            # Сюда попадает только библиотечный путь (пин выше уже спросил то же
            # самое): свой код возврата нужен, чтобы «не то дерево» не читалось
            # как сетевой сбой.
            print(f"\nОТКАЗ (дерево доставки не названо): {e}", file=sys.stderr)
            sys.exit(DELIVERY_TREE_EXIT)
        except DivergenceRefused as e:
            print(f"\nОТКАЗ (страж перезаписи): {e}", file=sys.stderr)
            sys.exit(4)
        except DeliveryUnverified as e:
            # Отдельно от общего FAIL: это не «не доставили», а «доставили НЕ ТО».
            # Следующий шаг — смотреть remote, а не повторять пуш вслепую.
            print(f"\nОТКАЗ (сверка доставленного): {e}", file=sys.stderr)
            sys.exit(6)
        except DeliveryBytesDrifted as e:
            # Тоже «не доставили», но причина своя и путь наверх свой: смотреть
            # надо не remote, а ПИШУЩЕГО в наш файл. Свой код возврата именно
            # поэтому — общий 1 отправил бы читателя не туда.
            axis = ("РЕЖИМА файла" if isinstance(e, DeliveryModeDrifted)
                    else "отправляемых байтов")
            print(f"\nОТКАЗ (слепок {axis}): {e}", file=sys.stderr)
            sys.exit(BYTES_DRIFT_EXIT)
        except Exception as e:
            print(f"\nFAIL: {e}")
            print("Файлы НЕ досылались по одному: рваный набор на main — то, "
                  "что этот путь и устраняет (fail-CLOSED).", file=sys.stderr)
            sys.exit(1)
        if result["count"] == 0:
            print(f"\nOK: {result['skipped']} файл(ов) уже на remote — коммита не потребовалось")
        else:
            print(f"\nOK: 1 коммит {result['commit'][:8]} — {result['count']} файл(ов) "
                  f"(skipped={result['skipped']})")
        print(f"  {delivery_pin_summary()}")
        print(f"  {delivery_mode_summary()}")
        print(f"  {delivery_syntax_summary()}")
        sys.exit(0)

    results = []
    for f in all_files:
        # Отказ слепка роняет ВЕСЬ проход, а не один файл: «половина набора
        # уехала, половина нет» — ровно то рваное состояние, которое батч-путь
        # и устраняет. Перехват здесь, а не внутри `push_file`: форма ответа
        # `push_file` — контракт, и прятать отказ в поле `error` значило бы
        # сделать его неотличимым от сетевого сбоя.
        try:
            r = push_file(pat, f, message, args.repo, dry_run=args.dry_run, branch=args.branch,
                          allow_overwrite=allow_overwrite, allow_name_loss=allow_name_loss,
                          allow_stale_base=allow_stale_base, expected_base=args.expected_base)
        except AmbiguousDeliveryTree as e:
            print(f"\nОТКАЗ (дерево доставки не названо): {e}", file=sys.stderr)
            sys.exit(DELIVERY_TREE_EXIT)
        except DeliveryBytesDrifted as e:
            axis = ("РЕЖИМА файла" if isinstance(e, DeliveryModeDrifted)
                    else "отправляемых байтов")
            print(f"\nОТКАЗ (слепок {axis}): {e}", file=sys.stderr)
            sys.exit(BYTES_DRIFT_EXIT)
        results.append(r)
        if r.get("ok"):
            if r.get("dry_run"):
                print(f"  {r['path']} → {r.get('action', '(план не назван)')}")
            elif r.get("skipped"):
                print(f"  SKIP {r['path']} (unchanged, sha: {r.get('sha', '?')})")
            else:
                # «сверено» видно в строке файла, а «не измерено» — не молчание:
                # OK без пометки означает, что remote подтвердил наши байты.
                mark = "" if r.get("verified") == "match" else "  [сверка НЕ ИЗМЕРЕНА]"
                print(f"  OK {r['path']} (sha: {r.get('sha', '?')}){mark}")
        else:
            print(f"  FAIL {r.get('path', f)}: {r.get('error', '?')}")
        time.sleep(0.3)  # avoid rate limit

    failed = [r for r in results if not r.get("ok")]
    skipped = [r for r in results if r.get("ok") and r.get("skipped")]
    pushed = [r for r in results if r.get("ok") and not r.get("skipped") and not r.get("dry_run")]
    if failed:
        print(f"\nFAIL: {len(failed)}/{len(results)}")
        sys.exit(1)
    else:
        # Итог не имеет права быть «зелёнее» замеров: если хоть у одного файла
        # сверку сделать не удалось, это стоит в той же строке, что и `OK`.
        unverified = [r for r in pushed if r.get("verified") != "match"]
        tail = f", сверка НЕ ИЗМЕРЕНА у {len(unverified)}" if unverified else ""
        print(f"\nOK: {len(results)} файл(ов) (pushed={len(pushed)}, "
              f"skipped={len(skipped)}{tail})")
        print(f"  {delivery_pin_summary()}")
        print(f"  {delivery_mode_summary()}")
        print(f"  {delivery_syntax_summary()}")
        sys.exit(0)


if __name__ == "__main__":
    main()
