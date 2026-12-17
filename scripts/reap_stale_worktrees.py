#!/usr/bin/env python3
"""scripts/reap_stale_worktrees.py — «этот /tmp-worktree ещё держит работу, или это осадок?».

**Зачем.** Шаг 0a (`scripts/check_undelivered_work.py`) обязателен каждый цикл и обязан
читаться. К 14.08 он выдавал 6–7 одинаковых строк «НЕ ДОСТАВЛЕНО» цикл за циклом, и все они
указывали на `/tmp`-деревья мёртвых сессий (`git worktree list` — 70 регистраций, старейшая от
цикла #189). Работа при этом была доставлена: `docs/STATE.md` из дерева #227 «нет в истории
origin» ровно потому, что цикл #228 переписал файл ПОСЛЕ него. Сторож прав по своему контракту
и отвечает не на тот вопрос, который читают. Это тот самый механизм, которым сторожа глохнут:
следующая сессия учится пролистывать раздел, и настоящая находка проедет вместе с осадком
(класс «сторож отвечает не на тот вопрос», #146–#176).

**Чинится ПРИЧИНА — мёртвые деревья, а не проверка.** Сторож не ослабляется и не сужается:
здесь нет ни одной правки в `check_undelivered_work.py`.

**Правило снятия (все условия — И, иначе дерево ОСТАЁТСЯ):**

1. Это **линкованное** дерево, а не главное. Главное рабочее дерево не снимается никогда —
   и «главное» здесь берётся из порядка `git worktree list --porcelain` (главное первым),
   а НЕ из `--root`. До #234 щит сравнивал с `--root`, то есть с деревом, ОТКУДА запущен
   прогон: из worktree щит доставался одноразовому дереву сессии, а прод шёл в кандидаты
   на общих основаниях. Дерево самого прогона тоже не снимается — это второй, отдельный щит.
2. **Сессия молчит:** ни одного объявления в `data/session_changes.jsonl` про пути внутри
   этого дерева за окно ожидания, И ни одного файла в дереве, изменённого за то же окно
   (`--grace-hours`, по умолчанию 24). Не удалось прочитать журнал/файлы ⇒ дерево остаётся.
3. **Git в дереве отвечает.** `rev-parse` / `diff` / `status` дали ошибку ⇒ дерево остаётся
   как `unmeasured`, код возврата 2 (fail-CLOSED).
4. **Каждый непустой путь дерева объяснён.** По каждому пути, где содержимое дерева расходится
   с базой (`origin/main`), выносится вердикт:
   - ``delivered`` — точный blob этого содержимого ЕСТЬ в истории базы для этого пути. Пуш
     идёт прямо в origin через API, локально работа так и остаётся незакоммиченной правкой,
     поэтому «незакоммичено» ≠ «не доставлено»;
   - ``superseded`` — содержимого в истории нет, НО база продвинулась по этому пути после
     HEAD дерева (есть коммит, трогающий путь, не достижимый из HEAD). Перед нами промежуточное
     состояние уже перекрытой работы;
   - ``unique`` — содержимого в истории нет И база по этому пути с HEAD дерева не двигалась.
     Здесь может лежать НЕДОСТАВЛЕННАЯ работа ⇒ дерево остаётся, путь называется вслух;
   - ``absent`` — файла на базе нет вовсе. Всегда ``unique``-класс: отсутствие на базе
     самодостаточно;
   - ``not_in_tree`` — **пути нет на диске ЭТОГО дерева, а на базе он есть** (цикл #377).
     Шестое имя, и появилось оно потому, что до него отсутствие файла дочитывалось до
     ``unique`` МОЛЧА: `_blob_sha` у несуществующего пути возвращает ``None``, ветка
     ``delivered`` закрыта условием ``sha is not None``, база по пути не двигалась — и
     вердикт выходил вывернутым наизнанку, «здесь может лежать НЕДОСТАВЛЕННАЯ работа» о
     пути, которого в дереве НЕТ, а на базе он ЕСТЬ. Терять нечему.

     Замер #376 (воспроизведён #377 целиком, от `git init` до вердикта): состояние приходит
     из СТАНДАРТНОГО хода протокола — страж перезаписи пушера отбивает пуш, лечение по
     `CLAUDE.md` — перенести правку на свежий origin и переставить HEAD
     (`git reset --mixed origin/main`), после чего HEAD перечисляет чужие пути, которых
     дерево никогда не выкладывало. Чем аккуратнее сессия соблюдает протокол, тем вернее
     упрётся в неснимаемое дерево — а неснимаемые `/tmp`-дерева и есть тот механизм, которым
     шаг 0a обзаводится вечными жителями раздела «НЕ ДОСТАВЛЕНО» (класс #243/#354).

     **Имя выбирает ЗАМЕР, а не догадка о происхождении состояния** — ``_never_materialised``
     спрашивает stat-запись индекса (`git ls-files --debug`): нули в `ino`/`ctime` значат, что
     файл в индекс попал из дерева коммита и на диске его тут не было НИ РАЗУ. Настоящее
     удаление выложенного файла (тоже возможная работа сессии) несёт живые `ino`/`ctime` и
     по-прежнему судится как ``unique`` — послабления нет. Не измерили ⇒ судим строже,
     как раньше;
   - ``dropped`` — **«решено НЕ везти, вот почему»** (цикл #354). Пятое имя, и оно не
     смягчение, а недостающее слово: разбор, кончившийся отказом доставлять (дубль уже
     отвеченного вопроса, черновик, отменённая находка), — частый и ПРАВИЛЬНЫЙ исход, а
     сказать о нём было нечем. Замер #353: карточка-дубль из `/private/tmp/spa_rnd73`, шаг 1a
     дал `DONE`, везти её значило второй раз спросить отвеченное (шторм повторов, ADR-084) —
     и дерево стало неснимаемым НАВСЕГДА, а шаг 0a получил вечного жителя раздела
     «НЕ ДОСТАВЛЕНО». Постоянный житель там приучает пролистывать весь раздел, и настоящая
     находка проедет вместе с ним — ровно механизм, которым глохнут сторожа.

     **Признак берётся ТОЛЬКО из явного объявления с причиной** — `log_session_change.py
     --dropped ПУТЬ ПРИЧИНА`. Молчание вердикта не даёт: иначе им закрыли бы что угодно.
     Перекрываются РОВНО отрицательные вердикты (`unique`/`absent`), исходный сохраняется в
     `was`, причина печатается вслух и ложится в квитанцию рядом с архивом. Путь из отчёта
     не ИСЧЕЗАЕТ ни здесь, ни на шаге 0a: у решения есть автор, и оно должно быть видно.
     Fail-CLOSED цел — путь без объявления судится байт-в-байт как раньше.

   **Работа дерева — это ещё и его КОММИТЫ (цикл #294).** До #294 «работой» считалось
   пересечение «изменено в дереве» (`git diff HEAD`) и «расходится с базой» (`git diff <база>`).
   Файл, закоммиченный в дереве локально (save-point commit — сессии делают его перед
   верификацией, и пушер такой коммит отбивает) в `git diff HEAD` не попадает ПО ПОСТРОЕНИЮ:
   он уже в HEAD. Значит он не входил в пофайловый вердикт, не копировался в архив и не
   попадал в квитанцию — дерево снималось, а работа исчезала молча и без следа. Теперь пути
   коммитов `<база>..HEAD` считаются работой наравне с правкой и судятся тем же
   ``classify_path``.

   Замер перед починкой (45 живых деревьев, 2026-08-18): 10 держали коммиты, недостижимые с
   базы, и НИ ОДНО не было защищено ИМИ — каждое уцелело по постороннему неотслеживаемому
   файлу (`.claude/settings.local.json`). Это рецидив #234: «уцелел по совпадению, а не по
   правилу», и совпадение перестаёт работать ровно тогда, когда постороннего файла нет.

   Расхождение бывает и НЕСОПОСТАВИМЫМ (у части деревьев общего предка с базой нет вовсе:
   23 283 коммита сверх неё). Пофайловый вердикт там не осмыслен и стоил бы тысяч вызовов
   git, поэтому выше ``COMMITTED_PATHS_CAP`` дерево остаётся БЕЗ перечисления путей, с
   названным числом коммитов. Отказ — тот же fail-CLOSED: сомнение всегда в пользу KEEP.

   **База сначала ЧИТАЕТСЯ, и только потом судит (цикл #283).** Пуш идёт прямо в origin через
   API, локальный `refs/remotes/origin/main` при этом НЕ двигается — а уборщик его никогда не
   обновлял. Значит собственную только что доставленную работу он не мог увидеть по построению:
   замер на живом дереве #282 — файл карточки, байт-в-байт равный `origin/main`, объявлен
   ``unique`` («здесь может лежать НЕДОСТАВЛЕННАЯ работа»), и тот же вердикт стал ``delivered``
   после одного `git fetch`, без единой правки содержимого. Каждый цикл пушит из дерева, поэтому
   ложный отказ был не редкой невезухой, а нормой — и именно на нём стояла уборка, а осадок
   `/tmp/spa_c*` потом травил шаг 0a чужими «находками».

   Направление ошибки у устаревшей базы ОДНО и это важно: история только растёт, поэтому
   несвежий ref способен спрятать уже случившуюся доставку, но не выдумать её. Значит
   ``delivered``/``superseded`` остаются верны и на старой базе (это положительные
   свидетельства), а неверными делаются ровно отрицательные — ``unique``/``absent``. Отсюда
   лечение: базовый ref обновляется перед вердиктом, а если обновить НЕ УДАЛОСЬ (нет сети,
   `--no-fetch`), отрицательные вердикты больше не выдаются за недоставленную работу — дерево
   остаётся как ``unmeasured`` с НАЗВАННОЙ причиной «база не прочитана». Отказ тот же (снятия
   нет), но он перестал врать о причине; положительные вердикты при этом судят как раньше.
5. **Перед снятием — архив.** Правка (`git diff <база>`) и копии неотслеживаемых файлов
   уезжают в `~/SPA_backups/worktree_reap/<имя>-<штамп>/` вместе с `manifest.json`. Работа не
   уничтожается, а перестаёт числиться рабочим деревом; восстановление — `git apply`.

**Общее состояние сессий живёт в ГЛАВНОМ дереве (#234).** Журнал объявлений и квитанция
снятия лежат в `data/`, а `data/` в `.gitignore` ⇒ в worktree их нет и не будет. Без `--root`
корнем берётся главное дерево (`git worktree list`), поэтому инструмент работает оттуда,
откуда его зовут по протоколу §3.4 — из изолированного worktree. Явный `--root`/`--log`
остаётся главнее. Отказ «журнал не прочитан» НЕ ослаблен: он по-прежнему отменяет снятие
целиком (fail-CLOSED), просто перестал срабатывать на пустом месте.

**`data/` из вопроса исключён — явно и вслух.** Живой цикл переписывает десятки `data/*.json`
в КАЖДОМ чекауте, где его запускали; это не работа сессии, а её след, и `CLAUDE.md` запрещает
возить `data/` доставкой. Исключение печатается в отчёте (количеством), а не молчит.

**Мёртвые регистрации** (`git worktree list` пометил `prunable`, каталога нет) — отдельный
класс: содержимого нет, мерить нечего, снимаются `git worktree prune`.

По умолчанию — сухой прогон (ничего не удаляется). Снятие — только `--apply`.

**`--worktree <путь>` — «я закончил, сними МОЁ дерево» (цикл #257).** Правило выше отвечает на
вопрос «дерево мёртвое?» — и для сессии, которая только что доставила работу и убирает за
собой, ответ ВСЕГДА «нет»: её объявление свежее, файлы изменены минуту назад (п. 2). То есть
измеренного способа убрать за собой не существовало, а `git worktree remove` руками оставляет
объявленные пути БЕЗ квитанции — и шаг 0a пишет о них «доставку измерить нечем» с кодом 2
НАВСЕГДА. Живой замер 16.08: дерево `/tmp/spa_c256` снято своей же сессией, работа лежит на
`origin/main` (HEAD `2adf5de8a`), а шаг 0a выдал **12 строк «НЕ ИЗМЕРЕНО» и код 2** — ровно тот
класс «необратимое „не измерено“ морит очередь», против которого писалась квитанция.

Явный режим снимает ТОЛЬКО п. 2 — признаки «сессия молчит». Их заменяет прямое утверждение
владельца дерева: он назвал дерево сам, и «жив ли тут кто-то» больше не гипотеза. Всё
остальное — щиты п. 1, ответ git п. 3, пофайловый вердикт п. 4 и архив+квитанция п. 5 — те же
самые, тем же кодом: **недоставленное по-прежнему ОТМЕНЯЕТ снятие**. Проверка «сессия молчит»
не ослабляется и не переписывается — обычный (подметающий) прогон её выполняет байт-в-байт как
раньше; появился второй вход, а не поблажка в старом.

Коды возврата: **0** — всё измерено; **1** — есть деревья, которые остаются с недоставленным
(`unique`); **2** — что-то измерить не удалось (перебивает 1).

    python3 scripts/reap_stale_worktrees.py                  # что снялось бы и почему
    python3 scripts/reap_stale_worktrees.py --json
    python3 scripts/reap_stale_worktrees.py --apply          # архив + снятие
    python3 scripts/reap_stale_worktrees.py --worktree /tmp/spa_cNNN           # сухой прогон
    python3 scripts/reap_stale_worktrees.py --worktree /tmp/spa_cNNN --apply   # убрать за собой
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

# ADR-1000: скрипт зовётся ПО ПУТИ (sys.path[0] — его каталог), а дверь песочницы живёт в spa_core.
_SPA_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _SPA_REPO_ROOT not in sys.path:
    sys.path.insert(0, _SPA_REPO_ROOT)

# Одно определение на репозиторий: «где живёт общее состояние сессий». Свою копию этого
# ответа заводить нельзя — два определения разойдутся, а вопрос буквально один и тот же
# (цикл #54 решил его для шага 0a, цикл #234 переносит сюда ИМПОРТОМ, не копией).
from check_undelivered_work import main_worktree  # noqa: E402

DEFAULT_BASE = "origin/main"
DEFAULT_GRACE_HOURS = 24.0
# Каталоги, чьё расхождение с базой не является работой сессии (см. докстринг).
CHURN_PREFIXES = ("data/",)
# Точечные пути с ИЗМЕРЕННЫМ писателем — их переписывает прогон тестов в любом чекауте, где
# его запускали (цикл #225 назвал ровно эти три, карточка `agent-test-run-dirties-tracked-fixtures`
# держит починку писателя). Список ЗАКРЫТЫЙ и поимённый: расширять его, чтобы «дерево наконец
# снялось», — то же самое, что гасить сторожа. Отсеянное считается и печатается.
CHURN_PATHS = frozenset({
    "spa_core/data/reward_harvesting_log.json",
    "spa_core/data/token_emission_log.json",
    "spa_core/database/spa.db",
})
ARCHIVE_ROOT = Path.home() / "SPA_backups" / "worktree_reap"
# Сколько путей коммитов дерева судить пофайлово. Выше потолка дерево ОСТАЁТСЯ без разбора:
# столько путей бывает только у дерева с несопоставимой историей (замер 18.08: у 9 из 45
# живых деревьев общего предка с базой нет вовсе), а там пофайловый вердикт не осмыслен и
# стоил бы тысяч вызовов git. Потолок ослабить снятие НЕ может: он выбирает между «KEEP с
# перечислением путей» и «KEEP с числом коммитов», REAP за ним не стоит ни при каком значении.
COMMITTED_PATHS_CAP = 200

#: Клоны-кандидаты на вопрос «сколько коммитов у дерева сверх базы», когда СВОЙ клон
#: усечён и ответить не способен (ADR-1240). Порядок ОБЪЯВЛЕН, а ВЫБОР ПЕЧАТАЕТСЯ: молча
#: подставить чужой граф хуже ошибки — читатель не узнает, о чьём `main` ему ответили
#: (§ «поправка #1031», `.claude/rules/deployment.md`). Зеркало источников на Маке
#: (ADR-152) — ПОЛНЫЙ клон, и это здесь его СВОЙСТВО, а не удобство: прод-клон и КАЖДЫЙ
#: его worktree усечены по построению.
LINEAGE_MIRRORS_DEFAULT = (str(Path.home() / "Documents" / "SPA_mirror"),)

DELIVERED, SUPERSEDED, UNIQUE, ABSENT = "delivered", "superseded", "unique", "absent"
# Пятый вердикт по пути — «решено НЕ везти, вот почему» (цикл #354, карточка
# `inbox-uborschik-ne-znaet-slova-namerenno-ne-dostavleno`). См. п. 4a шапки: он НЕ ослабляет
# `unique`/`absent`, а даёт им единственный измеримый выход — объявление с причиной.
DROPPED = "dropped"
# Шестой вердикт — «этого пути дерево НИКОГДА не выкладывало» (цикл #377, карточка
# `inbox-uborschik-zovet-nedostavlennoi-rabotoi-otsutstvuyuschii-fail`). См. п. 4б шапки.
NOT_IN_TREE = "not_in_tree"
REAP, KEEP, UNMEASURED, PRUNABLE = "reap", "keep", "unmeasured", "prunable"


class Committed(tuple):
    """Тройка ``(коммиты, пути, причина)``, несущая ещё и НАЗВАННЫЙ источник ответа.

    Подкласс `tuple` взят намеренно: пятнадцать сцен закалки ADR-1234 спрашивают эту
    функцию ровно тройкой (`== (0, [], None)`, распаковка в три имени), и менять их форму
    РАДИ новой оси значило бы переписывать проверки под правку — тот же порядок, что запрет
    гасить сторожа (инв. #16). Равенство с обычной тройкой при этом сохраняется побайтово,
    а читателю, которому нужен ВЫБОР клона, он доступен полем ``source`` (и словарём через
    :func:`measure_committed`).
    """

    def __new__(cls, commits, paths, reason, source=None):
        self = super().__new__(cls, (commits, paths, reason))
        self.source = source
        return self


class PathHistory(frozenset):
    """Версии пути в истории базы: МНОЖЕСТВО blob-хешей + НАЗВАННЫЙ источник ответа.

    Подкласс `frozenset` — тот же выбор и та же причина, что у :class:`Committed`: зовущий
    спрашивает это «множеством» (`sha in history`), и менять его форму ради новой оси
    значило бы переписывать проверки под правку.

    **Три исхода РАЗЛИЧИМЫ, и это несущая половина ADR-1241** (инв. #17):

    * ``state="measured"`` — история прочитана, ``source["repo"]`` НАЗВАН. Пустое множество
      при этом есть ЗАМЕР («версий у пути в базе нет»), а не отговорка;
    * ``state="unmeasured"`` — прочитать не удалось, ``reason`` НАЗВАНА, и множество пустое
      ТОЛЬКО потому, что ответа нет. Зовущий обязан смотреть на ``state``, а не на длину:
      до ADR-1241 «истории нет» и «клон не способен ответить» были неотличимы ровно здесь.

    Отдельным значением (а не `None`) исход нужен затем, чтобы ПРИЧИНА доезжала до
    читателя: `None` её не несёт по построению, и предыдущая редакция теряла её молча.
    """

    def __new__(cls, blobs, state="measured", reason=None, source=None):
        self = super().__new__(cls, blobs or ())
        self.state = state
        self.reason = reason
        self.source = source or {}
        return self


def _git(cwd, *args: str):
    """(rc, stdout, stderr). Никогда не бросает — «git не отработал» это тоже измерение."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args],
                           capture_output=True, text=True, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", f"git недоступен: {exc}"
    return p.returncode, p.stdout, p.stderr


def _blob_sha(path):
    """git-хеш содержимого файла, посчитанный локально (без вызова git)."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None
    h = hashlib.sha1()
    h.update(b"blob %d\0" % len(data))
    h.update(data)
    return h.hexdigest()


def list_registrations(root, git=_git):
    """([{path, prunable, reason}], причина-если-не-разрешилось).

    Разбор `git worktree list --porcelain`. Мёртвая регистрация (git сам сказал `prunable`)
    отделяется от живого дерева: это вердикт самого git о СВОЁМ реестре, содержимого там нет."""
    rc, out, err = git(root, "worktree", "list", "--porcelain")
    if rc != 0:
        return None, f"`git worktree list` завершился rc={rc}: {err.strip()[:200]!r}"

    regs, path, prunable = [], None, None

    def flush():
        if path is None:
            return
        regs.append({"path": str(path),
                     "prunable": prunable is not None,
                     "reason": (prunable or "").strip() or None,
                     "exists": path.is_dir(),
                     # `git worktree list --porcelain` перечисляет ГЛАВНОЕ дерево первым
                     # (документированный порядок) и делает это одинаково, откуда бы его ни
                     # звали. Признак берётся отсюда, а не из `--root`: см. `inspect`.
                     "main": not regs})

    for line in out.splitlines():
        if line.startswith("worktree "):
            flush()
            path, prunable = Path(line.split(" ", 1)[1].strip()), None
        elif line == "prunable" or line.startswith("prunable "):
            prunable = line[len("prunable"):]
    flush()
    return regs, None


def recent_declarations(log_path, grace_hours, now=None):
    """({корни объявленных путей, объявленные свежее окна}, причина-если-не-прочитано).

    Свежее объявление — единственный признак, по которому чужая работа видна ДО того, как
    в дереве что-то изменится (сессия могла объявить владение авансом)."""
    now = now or datetime.now(timezone.utc)
    path = Path(log_path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"журнал объявлений не прочитан ({path}): {exc}"
    fresh = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue                      # битую строку журнала разбирает шаг 0a, не мы
        ts = obj.get("ts") or ""
        try:
            when = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if (now - when).total_seconds() <= grace_hours * 3600:
            fresh.extend(str(f) for f in (obj.get("files") or []))
    return fresh, None


def _path_forms(path):
    """Все написания одного пути: `/tmp/x` и `/private/tmp/x` на macOS — один каталог."""
    p = str(path)
    return {p, p.replace("/private/tmp/", "/tmp/", 1), p.replace("/tmp/", "/private/tmp/", 1)}


def dropped_declarations(log_path):
    """({каждое написание пути: объявление}, причина-если-не-прочитано).

    **Окна здесь нет намеренно.** «Сессия ещё работает» — утверждение о НАСТОЯЩЕМ, оно
    протухает, поэтому у объявления владения окно есть. «Решено не доставлять» — утверждение о
    ПРОШЛОМ: разбор состоялся, у него есть автор, причина и дата, и через сутки он не
    перестаёт быть верным. Дай ему окно — и находка вернулась бы ровно тем вечным жителем
    раздела «НЕ ДОСТАВЛЕНО», против которого правка и написана.

    Признак берётся ТОЛЬКО из явного поля `dropped` записи журнала (пишет
    `log_session_change.py --dropped ПУТЬ ПРИЧИНА`, причина обязательна). Молчание вердикта
    не даёт: путь без объявления судится как раньше, `unique`/`absent` не ослаблены ни на йоту."""
    path = Path(log_path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"журнал объявлений не прочитан ({path}): {exc}"
    out = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue                      # битую строку журнала разбирает шаг 0a, не мы
        for row in obj.get("dropped") or ():
            declared, reason = str(row.get("path") or "").strip(), str(row.get("reason") or "").strip()
            if not declared or not reason:
                # Писатель такую пару не пропускает; если она всё же в журнале (правка руками,
                # старая схема) — вердикта она не даёт. Fail-CLOSED.
                continue
            decl = {"path": declared, "reason": reason, "session": obj.get("session"),
                    "ts": obj.get("ts"), "card": obj.get("card")}
            for form in _path_forms(declared):
                out[form] = decl                 # последнее объявление о пути главнее
    return out, None


def _declared_inside(wt_path, fresh_files):
    """Свежие объявления, чьи пути лежат внутри этого дерева."""
    prefix = str(Path(wt_path)) + os.sep
    hits = []
    for f in fresh_files:
        # /private/tmp и /tmp — один каталог на macOS; сравниваем оба написания.
        for cand in {f, f.replace("/private/tmp/", "/tmp/", 1), f.replace("/tmp/", "/private/tmp/", 1)}:
            if cand.startswith(prefix):
                hits.append(f)
                break
    return sorted(set(hits))


def newest_mtime(wt_path, grace_hours, now_ts=None, skip=(".git", "data", "__pycache__")):
    """(есть ли файл свежее окна, причина-если-не-измерено).

    Обход с ранним выходом: первый же свежий файл отвечает на вопрос. `data/` и `.git`
    пропускаются — их пишет не сессия (живой цикл и сам git)."""
    now_ts = now_ts if now_ts is not None else time.time()
    cutoff = now_ts - grace_hours * 3600
    try:
        for dirpath, dirnames, filenames in os.walk(wt_path):
            dirnames[:] = [d for d in dirnames if d not in skip]
            for name in filenames:
                try:
                    if os.stat(os.path.join(dirpath, name)).st_mtime > cutoff:
                        return True, None
                except OSError:
                    continue              # исчезнувший файл не делает дерево свежим
    except OSError as exc:
        return None, f"обход дерева не удался: {exc}"
    return False, None


def refresh_base(root, base_ref, git=_git):
    """Прочитать базовый ref у remote ПЕРЕД вердиктом. (прочитана?, объяснение).

    Единственная сетевая операция инструмента, и она обязана быть именно здесь: доставка идёт
    в origin через API, локальный remote-tracking ref от этого не двигается, поэтому без
    обновления уборщик судит доставку по снимку неизвестной давности. Refspec задан явно
    (`+refs/heads/<branch>:refs/remotes/<remote>/<branch>`), а не оставлен на усмотрение
    настроек remote: нам нужно обновление ИМЕННО той ссылки, по которой потом считается вердикт,
    а не только `FETCH_HEAD`.

    Неудача — не авария и не повод угадывать: возвращается «не прочитана» с причиной, и
    отрицательные вердикты по путям выше становятся `unmeasured`, а не «недоставленной работой»."""
    remote, sep, branch = base_ref.partition("/")
    if not sep or not remote or not branch:
        return False, (f"база {base_ref!r} не вида <remote>/<branch> — обновить её нечем, "
                       f"вердикт считался бы по локальному снимку неизвестной давности")
    refspec = f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}"
    rc, _, err = git(root, "fetch", "--quiet", remote, refspec)
    if rc != 0:
        return False, (f"`git fetch {remote} {refspec}` rc={rc} {err.strip()[:160]!r}")
    return True, f"база {base_ref} прочитана перед вердиктом (`git fetch {remote} {branch}`)"


def _base_moved_since(root, base_ref, head, rel, git=_git):
    """Продвинулась ли база по этому пути ПОСЛЕ HEAD дерева. None — не измерено."""
    rc, out, _ = git(root, "log", "--format=%H", f"{head}..{base_ref}", "--", rel)
    if rc != 0:
        return None
    return bool(out.strip())


_LS_FILES_INO = re.compile(r"^\s*dev:\s*(\d+)\s+ino:\s*(\d+)\s*$", re.M)
_LS_FILES_CTIME = re.compile(r"^\s*ctime:\s*(\d+):(\d+)\s*$", re.M)


def _never_materialised(wt_path, rel, git=_git):
    """Выкладывало ли ЭТО дерево путь на диск хоть раз. True — никогда, None — не измерено.

    Спрашивается ИНДЕКС, а не догадка о том, как дерево пришло в текущее состояние. Git
    хранит в индексе stat-запись каждого файла (`dev`/`ino`/`ctime`/`size`) и заполняет её
    ровно тогда, когда САМ трогает файл на диске — при выкладке (`checkout`, `reset --hard`)
    или при `add`. Запись, попавшая в индекс из дерева коммита без выкладки (`reset --mixed`
    на свежий `origin/main` — предписанное протоколом лечение отбитого пуша), несёт нули:
    `dev: 0  ino: 0`, `ctime: 0:0`. Отличие прямое и однозначное:

    | как путь попал в индекс | ino | ctime | что это значит |
    |---|---|---|---|
    | `git reset --mixed` на базу с чужим путём | 0 | 0:0 | файла тут НИКОГДА не было |
    | выложен и потом удалён сессией | ≠0 | ≠0 | удаление — возможная работа дерева |

    Пустой файл сюда не проваливается: у него ноль в `size`, но `ino`/`ctime` настоящие.
    Не разобрали вывод / путь не в индексе / git не ответил ⇒ ``None`` (fail-CLOSED: зовущий
    судит как раньше, то есть строже)."""
    rc, out, _ = git(wt_path, "ls-files", "--debug", "--", rel)
    if rc != 0 or not out.strip():
        return None
    m_ino, m_ctime = _LS_FILES_INO.search(out), _LS_FILES_CTIME.search(out)
    if not m_ino or not m_ctime:
        return None
    return (int(m_ino.group(2)) == 0
            and int(m_ctime.group(1)) == 0 and int(m_ctime.group(2)) == 0)


def classify_path(root, base_ref, head, wt_path, rel, git=_git,
                  capability=None, lineage=None, mirrors=LINEAGE_MIRRORS_DEFAULT):
    """(вердикт, объяснение) для одного расходящегося пути дерева.

    ``capability``/``lineage``/``mirrors`` уезжают в :func:`_origin_blob_history` (ADR-1241):
    история пути на усечённом клоне есть НИЖНЯЯ ГРАНИЦА, и у двери есть названный полный
    клон. `None` означает «настоящая дверь» — умолчания живут в одном месте, у самой двери,
    а не копией в каждом зовущем."""
    door = {"mirrors": mirrors}
    if capability is not None:
        door["capability"] = capability
    if lineage is not None:
        door["lineage"] = lineage
    rc, _, _ = git(root, "cat-file", "-e", f"{base_ref}:{rel}")
    if rc != 0:
        return ABSENT, f"на {base_ref} файла нет вовсе"

    # ТРЕТИЙ вопрос — «а лежит ли путь на диске?» (цикл #377). Без него отсутствие файла
    # дочитывалось до `unique` МОЛЧА: `_blob_sha` у несуществующего пути даёт None, ветка
    # `delivered` закрыта условием `sha is not None`, база по пути не двигалась (HEAD только
    # что переставлен НА неё) — и вердикт выходил вывернутым наизнанку: «здесь может лежать
    # НЕДОСТАВЛЕННАЯ работа» о пути, которого в дереве нет, а на базе он ЕСТЬ. Терять нечему.
    if not os.path.lexists(os.path.join(wt_path, rel)):
        never = _never_materialised(wt_path, rel, git=git)
        if never:
            return NOT_IN_TREE, (f"пути нет на диске дерева, на {base_ref} он есть, "
                                 f"а в индексе у него нулевая stat-запись — дерево его "
                                 f"никогда не выкладывало, терять нечего")
        # never is False ⇒ файл ТУТ БЫЛ и его удалили: удаление — возможная работа, судим
        # как раньше. never is None ⇒ не измерено, и тем более судим как раньше (строже).

    sha = _blob_sha(Path(wt_path) / rel)
    history = _origin_blob_history(root, base_ref, rel, git=git, want=sha, **door)
    # Судится СОСТОЯНИЕ, а не длина: пустая ИЗМЕРЕННАЯ история («версий у пути в базе нет»)
    # и «клон не способен ответить» до ADR-1241 были неотличимы ровно здесь, и второе молча
    # читалось как первое — то есть как «содержимого в истории нет».
    if history.state != "measured":
        return None, (history.reason
                      or f"историю {base_ref} по пути прочитать не удалось")
    if sha is not None and sha in history:
        src = history.source or {}
        where = src.get("answered_by")
        named = (f", история прочитана в НАЗВАННОМ полном клоне {where} по sha "
                 f"{str(src.get('base_sha') or '')[:9]}… (свой клон усечён и дал "
                 f"{src.get('own_lower_bound')} верси(ю/и/й) — НИЖНЯЯ граница)"
                 if where else f", история прочитана в своём клоне {src.get('repo')}")
        return DELIVERED, f"точное содержимое есть в истории {base_ref}{named}"

    moved = _base_moved_since(root, base_ref, head, rel, git=git)
    if moved is None:
        return None, f"движение {base_ref} по пути измерить не удалось"
    # ГДЕ искали — часть отрицательного вердикта, а не украшение: «содержимого в истории
    # нет» звучит одинаково и после слепого усечённого клона, и после названного полного,
    # а стои́т за этими словами РАЗНОЕ (ADR-1241).
    src = history.source or {}
    asked = (f" (история прочитана в НАЗВАННОМ полном клоне {src['answered_by']}, "
             f"верси(я/и/й) {src.get('versions')}; свой усечённый клон давал "
             f"{src.get('own_lower_bound')})" if src.get("answered_by") else
             f" (история прочитана в своём клоне {src.get('repo')}, верси(я/и/й) "
             f"{len(history)})")
    if moved:
        return SUPERSEDED, (f"содержимого в истории нет, но {base_ref} двигался по пути "
                            f"после HEAD дерева{asked}")
    return UNIQUE, (f"содержимого нет в истории {base_ref}, и база по пути не двигалась "
                    f"с HEAD дерева{asked}")


def work_paths(wt_path, base_ref, git=_git):
    """(пути с работой, МНОЖЕСТВО отсеянных churn-путей, причина-если-не-измерено).

    Отсеянное возвращается множеством, а не числом: с #294 к правке добавляются пути
    коммитов дерева, churn среди них тот же самый, и два числа сложить без двойного счёта
    нельзя — пересечение у множеств видно, у счётчиков нет.

    Работа = пересечение «изменено в дереве» и «расходится с базой» (иначе заброшенное дерево
    на старом коммите расходится с origin в сотнях нетронутых файлов) ПЛЮС неотслеживаемые
    файлы, которых `git diff` не видит по построению."""
    rc, dirty, err = git(wt_path, "-c", "core.quotepath=false", "diff", "--name-only", "HEAD")
    if rc != 0:
        return None, 0, f"`git diff HEAD` rc={rc} {err.strip()[:120]!r}"
    rc, vs_base, err = git(wt_path, "-c", "core.quotepath=false", "diff", "--name-only", base_ref)
    if rc != 0:
        return None, 0, f"`git diff {base_ref}` rc={rc} {err.strip()[:120]!r}"
    rc, status, err = git(wt_path, "-c", "core.quotepath=false", "status", "--porcelain",
                          "--untracked-files=normal")
    if rc != 0:
        return None, 0, f"`git status` rc={rc} {err.strip()[:120]!r}"

    paths = ({ln for ln in dirty.split("\n") if ln} & {ln for ln in vs_base.split("\n") if ln})
    untracked = {ln[3:].strip() for ln in status.splitlines() if ln.startswith("??")}
    # Неотслеживаемый КАТАЛОГ git схлопывает в одну строку — разворачиваем в файлы.
    expanded = set()
    for u in untracked:
        full = Path(wt_path) / u
        if full.is_dir():
            for f in full.rglob("*"):
                if f.is_file():
                    expanded.add(str(f.relative_to(wt_path)))
        else:
            expanded.add(u)
    paths |= expanded

    churn = {p for p in paths if p.startswith(CHURN_PREFIXES) or p in CHURN_PATHS}
    return sorted(paths - churn), churn, None


def graph_capability(root):
    """Способен ли клон перечислить предков — ЕДИНСТВЕННОЙ дверью (ADR-918 через ADR-1233).

    Своего вопроса здесь нет намеренно: `rev-parse --is-shallow-repository`, набранный
    на месте, был бы ВТОРОЙ копией двери, и разойдись она с
    :func:`spa_core.monitoring.push_base_provenance._clone_can_enumerate` — уборщик пускал
    бы через себя ровно те графы, из-за которых дверь понадобилась (порядок ADR-1232 п. 3).
    Обёртка эта УЖЕ закалена #1399: она различает «дверь не ввезена», «дверь не ответила»,
    «дверь вернула не тот род» и «род назван, а причина — нет».

    Этот ввоз — не копия вопроса, а ТОНКИЙ ввоз: уборщик живёт в `scripts/`, зовётся по
    пути и обязан не падать, если `spa_core` в этом дереве не импортируется (тот же порядок,
    что у двери песочницы ADR-1000 ниже)."""
    try:
        from spa_core.monitoring.push_base_provenance import _clone_can_enumerate
    except Exception as exc:  # noqa: BLE001 — уборщик не смеет падать на импорте
        return {"state": "unmeasured",
                "reason": (f"обёртка двери ADR-918 `_clone_can_enumerate` не ввезена "
                           f"({type(exc).__name__}: {exc}) — способность клона перечислить "
                           f"предков НЕ ИЗМЕРЕНА")}
    return _clone_can_enumerate(Path(root))


def lineage_source(candidates, base_sha, head_sha, git=_git, capability=graph_capability):
    """КАКОЙ клон вправе ответить «сколько коммитов у дерева сверх базы» — ЗАМЕР, а не умолчание.

    Усечённый клон на этот вопрос отвечать НЕ СПОСОБЕН, и до ADR-1240 уборщик на этом
    останавливался: ``unmeasured``, дерево ОСТАЁТСЯ. Отказ верен (ADR-1234), но он же и есть
    половина ТУПИКА — деревья мёртвых сессий копятся по построению, потому что прод-клон и
    каждый его worktree усечены ВСЕГДА. Шов ADR-918 (`history_completeness`) у шага 0a уже
    спрашивает ПОЛНОЕ зеркало и ПЕЧАТАЕТ выбор; здесь — тот же шов у уборщика.

    Исходы РАЗЛИЧИМЫ (инв. #17):

    * ``state="measured"`` — клон НАЗВАН (``repo``), он ПОЛНЫЙ, и ОБА коммита в нём ЕСТЬ;
    * ``state="unmeasured"`` — ни один объявленный клон ответить не может, и причина
      НАЗВАНА (``reason``), каждый отвергнутый кандидат — со своей.

    **Условие строго УЖЕ, чем «первый полный клон».** Нужен не просто полный клон, а тот,
    у которого есть ИМЕННО ЭТА база и ИМЕННО ЭТА вершина дерева: зеркало отстаёт — штатное
    состояние (ADR-152), а вершина дерева мёртвой сессии может не существовать нигде, кроме
    её собственного клона. Принять ответ «первого полного» значило бы спросить родословную
    у клона, которому один из двух коммитов неизвестен вовсе. Поэтому
    :func:`~spa_core.monitoring.acceptance_tree_lineage.pick_lineage_repo` здесь НЕ зовётся,
    а измеряющая часть не дублируется ни строкой: она ввезена — ``capability`` та же дверь,
    что у :func:`graph_capability` (своей копии правила «усечён ли клон» здесь нет).

    **Наличие коммита спрашивается КОДОМ ВОЗВРАТА** ``cat-file -e``, а не выводом: на успехе
    он МОЛЧИТ, и «пусто ⇒ объекта нет» было бы подменой «не измерено» вердиктом (урок
    ADR-1112 п. 4). ``git fetch`` здесь ЗАПРЕЩЁН: он сдвинул бы ссылки, на которые в том же
    прогоне опираются `refresh_base` и пофайловый вердикт.

    ``head_sha=None`` — ОБЪЯВЛЕНИЕ «в этом вопросе вершины дерева нет» (ADR-1241). Такой
    вопрос есть: история ПУТИ в базе спрашивается от одной только базы, вершина дерева в
    него не входит ни одним концом. Требовать её значило бы отказать по признаку, которого
    у вопроса нет. А вот ПУСТАЯ строка остаётся отказом: она означает «вершина
    подразумевалась и не разрешилась в sha», то есть ровно тот случай, ради которого отказ
    и написан. Два состояния РАЗЛИЧИМЫ, и склеивать их нельзя: `None` — свойство вопроса,
    `""` — провал замера.

    ``candidates``/``capability``/``git`` — входы для сцен: настоящие двери остаются
    умолчанием, подставить их в бою нечем.
    """
    if not base_sha:
        return {"state": "unmeasured", "repo": None, "rejected": [],
                "reason": ("база не названа НЕИЗМЕНЯЕМОЙ sha — спрашивать чужой клон по "
                           "ИМЕНИ ссылки эта дверь не станет (урок ADR-1112 п. 4: имя у "
                           "чужого клона значит другое)")}
    if head_sha is not None and not head_sha:
        return {"state": "unmeasured", "repo": None, "rejected": [],
                "reason": ("вершина дерева ПОДРАЗУМЕВАЛАСЬ и не названа НЕИЗМЕНЯЕМОЙ sha — "
                           "спрашивать чужой клон по ИМЕНИ ссылки эта дверь не станет "
                           "(урок ADR-1112 п. 4); объявить отсутствие вершины в вопросе "
                           "можно только явным `None`, а не пустой строкой")}
    rejected = []
    for cand in [str(c) for c in (candidates or ())]:
        if not Path(cand).exists():
            rejected.append({"repo": cand, "state": "absent",
                             "reason": f"клона нет на диске: {cand}"})
            continue
        try:
            verdict = capability(cand) or {}
        except Exception as exc:                                     # noqa: BLE001
            rejected.append({"repo": cand, "state": "unmeasured",
                             "reason": (f"способность клона не измерена "
                                        f"({type(exc).__name__}: {exc})")})
            continue
        if not isinstance(verdict, dict) or verdict.get("state") != "complete":
            rejected.append({"repo": cand,
                             "state": (verdict.get("state")
                                       if isinstance(verdict, dict) else None) or "unmeasured",
                             "reason": ((verdict.get("reason")
                                         if isinstance(verdict, dict) else None)
                                        or "способность клона назвать нечем")})
            continue
        absent = []
        wanted = ([(base_sha, "базы")]
                  + ([(head_sha, "вершины дерева")] if head_sha is not None else []))
        for sha, what in wanted:
            rc, _, err = git(cand, "cat-file", "-e", f"{sha}^{{commit}}")
            if rc != 0:
                tail = f" {err.strip()[:80]!r}" if (err or "").strip() else ""
                absent.append(f"{what} {str(sha)[:9]} (`cat-file -e` rc={rc}{tail})")
        if absent:
            rejected.append({"repo": cand, "state": "commit_absent",
                             "reason": (f"клон ПОЛНЫЙ, но в нём НЕТ " + " и ".join(absent)
                                        + " — про ЭТУ пару коммитов он не знает ничего")})
            continue
        return {"state": "measured", "repo": cand, "rejected": rejected, "reason": None}
    return {"state": "unmeasured", "repo": None, "rejected": rejected,
            "reason": ("ни один объявленный клон не способен ответить о коммитах дерева"
                       + ((": " + " · ".join(f"{r['repo']} — {r['reason']}"
                                             for r in rejected)) if rejected
                          else " — объявленных кандидатов нет"))}


def _raw_blobs(out):
    """blob-хеши из вывода `git log --raw --no-abbrev`. Разбор ОДИН на оба клона.

    Своей копии разбора у чужого клона нет намеренно: разойдись она со своим — дверь
    пускала бы через себя ровно те версии, из-за которых понадобилась."""
    shas = set()
    for line in (out or "").splitlines():
        if line.startswith(":"):
            parts = line.split()
            if len(parts) >= 4:
                shas.add(parts[3])
    return shas


#: Память ОДНОГО прогона: «какой клон вправе отвечать об истории ПУТИ» и «что он ответил
#: про этот путь». Это НЕ ускорение ради ускорения, а ответ на цену, которую ADR-1225 назвал
#: НЕ ИЗМЕРЕННОЙ: замер #1409 на живом флоте (173 регистрации, 1858 пофайловых вердиктов) —
#: отрицательных путей **1029**, а РАЗНЫХ путей среди них **335**, то есть две трети вопросов
#: были повторами, и вопрос «кто отвечает» повторялся все 1029 раз при неизменном ответе.
#:
#: **Кэшировать можно потому, что ключ НЕИЗМЕНЯЕМ.** Ответ чужого клона запоминается по
#: `(клон, sha базы, путь)` — sha есть содержимое, а не имя: сдвинься база, и ключ станет
#: другим, а не ответ. Решение «кто отвечает» — по `(своё дерево, база, объявленные клоны)`:
#: смени любой из трёх, и это другой вопрос. Ключ, не включающий `mirrors`, склеил бы «полный
#: клон не назван» с «назван» — ровно та ошибка, которую ловит сцена дифференциала.
_HISTORY_SOURCE_MEMO: dict = {}
_FOREIGN_HISTORY_MEMO: dict = {}


def _origin_blob_history(root, base_ref, rel, git=_git, want=None,
                         capability=graph_capability, lineage=lineage_source,
                         mirrors=LINEAGE_MIRRORS_DEFAULT, memo=None):
    """Версии пути в истории базы — :class:`PathHistory` (НИКОГДА не `None`).

    **Вторая дверь усечения в этом файле, и до ADR-1241 она не охранялась ничем.** ADR-1240
    закрыл первую — «сколько у дерева своих коммитов». Эта спрашивала историю ПУТИ в СВОЁМ
    клоне и вопроса «а способен ли он ответить» не задавала НИ ОДНОГО: `git log` на
    усечённом графе отвечает кодом 0 и без единого предупреждения.

    Замер 2026-12-11 (цикл #1409, живые клоны, путь `scripts/reap_stale_worktrees.py`,
    ссылка `origin/main`): прод-клон (усечён) — **2** версии, `~/Documents/SPA_mirror`
    (полный) — **10**. Восемь из десяти исторических блобов усечённому клону не видны, то
    есть содержимое, которое В ИСТОРИИ ЕСТЬ, получало вердикт `unique` («содержимого нет в
    истории базы») и дерево ОСТАВАЛОСЬ.

    **Ошибка однонаправленна, и на этом стои́т вся экономия вопроса.** Усечение способно
    ТОЛЬКО СКРЫТЬ версию, но не ВЫДУМАТЬ её: найденный в своём клоне blob доказывает
    «содержимое в истории базы есть» на любом графе. Поэтому чужой клон спрашивается ТОЛЬКО
    когда искомого blob'а в своём клоне НЕ НАШЛОСЬ — дословно тот же порядок, что у
    ``count == 0`` в :func:`committed_paths`. Спроси безусловно — и каждый путь каждого
    дерева прод-клона платил бы за вопрос, ответ на который уже есть.

    ``want`` — blob-хеш, который зовущий ищет (`None`, когда искать нечего: пути на диске
    дерева нет). При ``want is None`` чужой клон не спрашивается вовсе и это ПЕЧАТАЕТСЯ:
    членство `None` ложно при любой истории, и вердикт от неё не зависит ни одним исходом.

    **ВЫБОР клона ПЕЧАТАЕТСЯ** (``source["repo"]``, `source["answered_by"]`): молча
    подставить чужой граф хуже ошибки — читатель не узнает, о чьём `main` ему ответили
    (§ «поправка #1031», `.claude/rules/deployment.md`). Своё число остаётся рядом
    НИЖНЕЙ границей (``own_lower_bound``): у этой двери усечение ЗАНИЖАЕТ ответ, а у
    :func:`committed_paths` — завышает, и назвать род границы обязана сама мера.

    ``git fetch`` здесь ЗАПРЕЩЁН (урок ADR-1112 п. 4): он сдвинул бы ссылки, на которые в
    том же прогоне опираются :func:`refresh_base` и :func:`_base_moved_since`. Чужой клон
    спрашивается по НЕИЗМЕНЯЕМОЙ sha базы — `origin/main` у него значит ДРУГОЕ.

    ``memo`` — память прогона (см. ``_HISTORY_SOURCE_MEMO`` выше); `None` = общая на процесс,
    свой словарь — для сцен, которым нужна изоляция. Память НЕ ВПРАВЕ менять ответ: ключи
    включают всё, от чего ответ зависит, и это закреплено дифференциальной сценой.
    """
    src_memo, far_memo = ((_HISTORY_SOURCE_MEMO, _FOREIGN_HISTORY_MEMO) if memo is None
                          else (memo.setdefault("source", {}), memo.setdefault("far", {})))
    rc, out, err = git(root, "log", "--format=%H", "--raw", "--no-abbrev", "--no-renames",
                       base_ref, "--", rel)
    if rc != 0:
        return PathHistory((), state="unmeasured",
                           reason=(f"`git log --raw {base_ref} -- {rel}` в своём клоне "
                                   f"rc={rc} {err.strip()[:120]!r}"),
                           source={"state": "not_asked", "repo": None,
                                   "reason": ("своё дерево не ответило — чужой клон "
                                              "не спрашивался")})
    own = _raw_blobs(out)

    if want is not None and want in own:
        return PathHistory(own, source={
            "state": "not_asked", "repo": str(root), "own": True, "versions": len(own),
            "reason": ("искомый blob найден в СВОЁМ клоне — усечение способно СКРЫТЬ "
                       "версию, но не ВЫДУМАТЬ, поэтому чужой клон спрашивать незачем")})

    graph = capability(root)
    if not isinstance(graph, dict) or graph.get("state") not in (
            "complete", "shallow", "unmeasured"):
        return PathHistory((), state="unmeasured",
                           reason=(f"способность клона перечислить предков НЕ ИЗМЕРЕНА: "
                                   f"дверь вернула не тот род ответа ({graph!r}) — а значит "
                                   f"«версий {len(own)}» может быть рождено недостачей "
                                   f"графа, а не историей базы"),
                           source={"state": "not_asked", "repo": None,
                                   "reason": ("род ответа своей двери не опознан — "
                                              "спрашивать чужой клон на этом основании "
                                              "нельзя")})
    if graph["state"] == "complete":
        return PathHistory(own, source={"state": "measured", "repo": str(root), "own": True,
                                        "versions": len(own), "reason": None})

    why = str(graph.get("reason") or "").strip() or f"род {graph['state']!r} без причины"
    if want is None:
        # Искать нечего ⇒ история ни на один вердикт не влияет, и платить за чужой клон
        # незачем. Но исход НАЗЫВАЕТСЯ: «не спрашивали» и «спросили и не смогли» — разные
        # состояния, и склеить их значило бы завести здесь молчание (инв. #17).
        return PathHistory(own, source={
            "state": "not_asked", "repo": str(root), "own": True, "versions": len(own),
            "shallow": why,
            "reason": ("искомого blob нет вовсе (пути нет на диске дерева) — членство "
                       "ложно при любой истории, вердикт от неё не зависит")})

    # «Кто вправе отвечать» — вопрос о ТРЁХ входах, а не о пути, поэтому он задаётся ОДИН
    # раз на прогон. Ключ несёт все три: смени своё дерево, базу или объявленные клоны — и
    # это другой вопрос, а не другой ответ на тот же.
    skey = (str(root), base_ref, tuple(str(c) for c in (mirrors or ())))
    decided = src_memo.get(skey)
    if decided is None:
        rc, base_out, base_err = git(root, "rev-parse", f"{base_ref}^{{commit}}")
        base_sha = (base_out or "").strip()
        if rc != 0 or not base_sha:
            decided = {"state": "no_sha", "rc": rc,
                       "err": (base_err or "").strip()[:60]}
        else:
            decided = {"state": "asked", "base_sha": base_sha,
                       "source": lineage(mirrors, base_sha, None, git=git,
                                         capability=capability)}
        src_memo[skey] = decided

    if decided["state"] == "no_sha":
        return PathHistory((), state="unmeasured",
                           reason=(f"история {base_ref} по пути НЕ ИЗМЕРЕНА: {why}. И "
                                   f"спросить полный клон нечем — своё дерево не разрешило "
                                   f"{base_ref} в sha (`rev-parse` rc={decided['rc']} "
                                   f"{decided['err']!r})"),
                           source={"state": "unmeasured", "repo": None, "rejected": [],
                                   "reason": "sha базы не разрешилась в своём клоне"})
    base_sha, source = decided["base_sha"], decided["source"]
    if not isinstance(source, dict) or source.get("state") != "measured":
        tail = ((source.get("reason") or "причина не названа")
                if isinstance(source, dict) else f"дверь вернула {source!r}")
        return PathHistory((), state="unmeasured",
                           reason=(f"история {base_ref} по пути НЕ ИЗМЕРЕНА: {why}. Свой "
                                   f"клон назвал {len(own)} верси(ю/и/й), но на усечённом "
                                   f"графе это НИЖНЯЯ ГРАНИЦА, а не замер — усечение "
                                   f"способно только СКРЫТЬ версию (замер #1409: 2 против "
                                   f"10 в полном зеркале), поэтому «содержимого в истории "
                                   f"нет» отсюда НЕ СЛЕДУЕТ. Полный клон спрошен и ответить "
                                   f"не может: {tail}. Довезти граф: "
                                   f"`git -C {root} fetch --unshallow` либо назвать полный "
                                   f"клон флагом `--lineage-repo`"),
                           source=(source if isinstance(source, dict)
                                   else {"state": "unmeasured", "repo": None,
                                         "rejected": [],
                                         "reason": f"дверь выбора клона вернула {source!r}"}))

    repo = source["repo"]
    # Ответ чужого клона запоминается по НЕИЗМЕНЯЕМОМУ ключу `(клон, sha базы, путь)`:
    # замер #1409 — 1029 отрицательных путей на флоте, а РАЗНЫХ среди них 335.
    fkey = (str(repo), base_sha, rel)
    answer = far_memo.get(fkey)
    if answer is None:
        rc, far, far_err = git(repo, "log", "--format=%H", "--raw", "--no-abbrev",
                               "--no-renames", base_sha, "--", rel)
        answer = (rc, _raw_blobs(far) if rc == 0 else None,
                  (far_err or "").strip()[:120])
        far_memo[fkey] = answer
    rc, far_blobs, far_err = answer
    if rc != 0:
        return PathHistory((), state="unmeasured",
                           reason=(f"история {base_ref} по пути НЕ ИЗМЕРЕНА: свой клон "
                                   f"усечён ({why}), а НАЗВАННЫЙ полный клон {repo} не "
                                   f"ответил: `git log --raw {base_sha[:9]}… -- {rel}` "
                                   f"rc={rc} {far_err!r}"),
                           source={**source, "state": "unmeasured",
                                   "reason": (f"клон {repo} назван, но не ответил на "
                                              f"`git log --raw`")})
    merged = own | far_blobs
    return PathHistory(merged, source={**source, "answered_by": repo,
                                       "versions": len(merged),
                                       "own_lower_bound": len(own),
                                       "base_sha": base_sha, "shallow": why})


def committed_paths(wt_path, base_ref, git=_git, capability=graph_capability,
                    lineage=lineage_source, mirrors=LINEAGE_MIRRORS_DEFAULT):
    """(число коммитов сверх базы, пути этих коммитов, причина-если-не-измерено).

    Отвечает на вопрос, которого у уборщика не было до #294: «а не лежит ли работа дерева
    в его СОБСТВЕННЫХ коммитах?». `git diff HEAD` на него не отвечает по построению —
    закоммиченное с HEAD не расходится.

    ``<база>..HEAD`` намеренно взят как разность множеств, а не через `merge-base`: общего
    предка у дерева с базой может не быть вовсе, и тогда `merge-base` возвращает ПУСТО.
    Пустая подстановка в диапазон даёт `..HEAD`, то есть `HEAD..HEAD` — ровно ноль, и замер
    «коммитов сверх базы нет» получается на дереве, где их 23 283. Этот ложный ноль был
    получен живьём при разборе карточки и стоил бы всей починки, будь он принят на веру.

    **А вот НЕНУЛЕВОЙ ответ усечённый клон РОЖДАЕТ сам (ADR-1234, класс ADR-1225…1233).**
    Прод-клон и КАЖДЫЙ его worktree усечены, и `base..HEAD` на обрезанном графе исключает
    из обхода только ту часть предков базы, которая в клоне ЕСТЬ. Замер 2026-12-10 (цикл
    #1400, живые деревья, тот же зов этой функции):

    ======================================  ==========================  ====================
    дерево                                  здесь, в усечённом клоне    полное зеркало
    ======================================  ==========================  ====================
    ``SPA_worktrees/c1042`` (`1caf7130c`)    **267** коммитов, 10187 п.  **0**
    ``/private/tmp/c1397clean`` (`800a82c30`) **1** коммит, 11333 пути   **0**
    ``SPA_worktrees/c1400`` (вершина базы)   0                           0
    ======================================  ==========================  ====================

    Оба дерева — обычные ПРЕДКИ `origin/main`, своих коммитов у них НЕТ ни одного, а
    уборщик докладывал «здесь может лежать НЕДОСТАВЛЕННАЯ работа: коммитов сверх
    origin/main — 267, затронутых путей — 10187 (больше потолка 200)» и дерево ОСТАВЛЯЛ.
    Ошибка идёт в ту же сторону, что у всего класса: усечение не прячет дефект, а РОЖДАЕТ
    его, кодом возврата 0 и без единого предупреждения.

    **Ошибка ОДНОНАПРАВЛЕННА, и поэтому ноль остаётся ЗАМЕРОМ даже на усечении.**
    `rev-list base..HEAD` обходит от HEAD, вычитая достижимое от базы; недостача графа
    может только НЕДОвычесть, то есть ответ ≥ истины. Значит ``0`` на усечённом клоне
    доказывает истинный ноль (ему некуда расти вниз), а любое ``N > 0`` есть лишь ВЕРХНЯЯ
    ГРАНИЦА. Дверь поэтому зовётся ТОЛЬКО с ненулевого пути: спроси её на нуле — и каждое
    дерево прод-клона стало бы «НЕ ИЗМЕРЕНО» ни за что (дословно порядок
    ``_clone_can_enumerate``, «дверь зовут только с отрицательного пути»).

    Исходы различимы (инв. #17): ИЗМЕРЕНО · ИЗМЕРЕНО И РАВНО НУЛЮ · НЕ ИЗМЕРЕНО с
    названной причиной (усечение · git не ответил · дверь не ввезена). Вердикт при этом НЕ
    СДВИНУТ в сторону снятия: и прежний ``KEEP``, и новый ``unmeasured`` — ОТКАЗ, дерево
    остаётся; разнятся имя причины и код возврата (2, fail-CLOSED). Поднимать глубину клона
    ВМЕСТО шва запрещено — это лечит симптом на одной машине.

    **ЧЕГО ЗДЕСЬ НЕ ХВАТАЛО ДО ADR-1240: усечение закрывало не только ответ, но и ВЫХОД.**
    Отказ выше верен, а деревья мёртвых сессий копятся по построению — прод-клон и КАЖДЫЙ
    его worktree усечены ВСЕГДА, поэтому КАЖДОЕ дерево с ненулевым `base..HEAD` получало
    ``unmeasured`` и оставалось. Замер #1407: уборщик так отказал на деревьях #1406, диск
    18 Gi из 460, `git worktree list` — 168 регистраций. Шов для этого УЖЕ существовал
    (ADR-918) и уборщику не был ввезён: если СВОЙ клон ответить не способен, тот же вопрос
    задаётся ОБЪЯВЛЕННОМУ полному клону по НЕИЗМЕНЯЕМЫМ sha (:func:`lineage_source`), и
    ВЫБОР клона ПЕЧАТАЕТСЯ. Поднимать глубину прод-клона ВМЕСТО шва запрещено — это лечит
    симптом на одной машине и оставляет прибор, который верит любому графу.

    **Чужой клон спрашивается по sha, а не по имени ссылки.** `origin/main` в зеркале и
    `origin/main` в прод-клоне — РАЗНЫЕ вершины (зеркало отстаёт или опережает — штатное
    состояние, ADR-152), и вопрос «сколько коммитов сверх базы» по имени получил бы ответ о
    ЧУЖОЙ базе. Обе sha разрешаются в СВОЁМ клоне (он их знает: одна его вершина, вторая —
    его база) и предъявляются чужому как условие допуска.

    Исходы различимы (инв. #17) и их ЧЕТЫРЕ: ИЗМЕРЕНО в своём клоне · ИЗМЕРЕНО И РАВНО НУЛЮ
    (без единого вопроса к чужому клону — ноль на усечении ДОКАЗЫВАЕТ истинный ноль) ·
    ИЗМЕРЕНО в НАЗВАННОМ полном клоне · НЕ ИЗМЕРЕНО с названной причиной (усечение и ни
    одного способного клона · git не ответил · дверь не ввезена · sha не разрешились).
    Вердикт при этом НЕ СДВИНУТ в сторону снятия НИ ОДНИМ значением: снятие по-прежнему
    решает пофайловый вердикт, а эта дверь отвечает только «есть ли у дерева свои коммиты».

    ``capability``/``lineage``/``mirrors`` — входы для сцен: ТОТ ЖЕ порядок, что у ``git``.
    Настоящие двери остаются умолчанием, подставить их в бою нечем."""
    done = Committed

    rc, out, err = git(wt_path, "rev-list", "--count", f"{base_ref}..HEAD")
    if rc != 0:
        return done(None, None,
                    f"`git rev-list --count {base_ref}..HEAD` rc={rc} {err.strip()[:120]!r}",
                    {"state": "not_asked", "repo": None, "rejected": [],
                     "reason": "своё дерево не ответило — чужой клон не спрашивался"})
    try:
        count = int(out.strip())
    except ValueError:
        return done(None, None,
                    (f"`git rev-list --count {base_ref}..HEAD` вернул не число: "
                     f"{out.strip()[:60]!r}"),
                    {"state": "not_asked", "repo": None, "rejected": [],
                     "reason": "своё дерево ответило не числом — чужой клон не спрашивался"})
    if count == 0:
        # Дверь не зовётся ВОВСЕ: ноль на усечённом графе доказывает истинный ноль (ошибка
        # однонаправленна, ему некуда расти вниз). Спроси здесь — и каждое дерево прод-клона
        # платило бы за вопрос, ответ на который уже есть.
        return done(0, [], None,
                    {"state": "not_asked", "repo": None, "rejected": [],
                     "reason": ("коммитов сверх базы ноль — на усечённом графе это ДОКАЗЫВАЕТ "
                                "истинный ноль, чужой клон спрашивать незачем")})
    graph = capability(wt_path)
    if not isinstance(graph, dict) or graph.get("state") not in (
            "complete", "shallow", "unmeasured"):
        return done(None, None,
                    (f"способность клона перечислить предков НЕ ИЗМЕРЕНА: дверь "
                     f"вернула не тот род ответа ({graph!r}) — а значит "
                     f"`{base_ref}..HEAD` = {count} может быть рождено недостачей "
                     f"графа, а не работой дерева"),
                    {"state": "not_asked", "repo": None, "rejected": [],
                     "reason": ("род ответа своей двери не опознан — спрашивать чужой клон "
                                "на этом основании нельзя")})
    if graph["state"] != "complete":
        why = str(graph.get("reason") or "").strip() or f"род {graph['state']!r} без причины"
        shas, missing = {}, []
        for what, rev in (("base", f"{base_ref}^{{commit}}"), ("head", "HEAD^{commit}")):
            src_rc, src_out, src_err = git(wt_path, "rev-parse", rev)
            value = (src_out or "").strip()
            if src_rc != 0 or not value:
                missing.append(f"{rev} (`rev-parse` rc={src_rc} {src_err.strip()[:60]!r})")
            shas[what] = value
        if missing:
            return done(None, None,
                        (f"коммитов сверх {base_ref} НЕ ИЗМЕРЕНО: {why}. И спросить полный "
                         f"клон нечем — своё дерево не разрешило в sha: "
                         + " · ".join(missing)),
                        {"state": "unmeasured", "repo": None, "rejected": [],
                         "reason": "sha базы или вершины не разрешились в своём клоне"})
        source = lineage(mirrors, shas["base"], shas["head"], git=git, capability=capability)
        if not isinstance(source, dict) or source.get("state") != "measured":
            tail = ((source.get("reason") or "причина не названа")
                    if isinstance(source, dict) else f"дверь вернула {source!r}")
            return done(None, None,
                        (f"коммитов сверх {base_ref} НЕ ИЗМЕРЕНО: {why}. "
                         f"`rev-list {base_ref}..HEAD` ответил {count}, но на недостающем "
                         f"графе это ВЕРХНЯЯ ГРАНИЦА, а не замер — вычитается только та "
                         f"часть предков базы, которая в клоне ЕСТЬ, поэтому ответ может "
                         f"быть только ЗАВЫШЕН (замер #1400: дерево-предок давало 267 при "
                         f"истинном 0). Молчание уборщика тут НЕ означает «работа есть». "
                         f"Полный клон спрошен и ответить не может: {tail}. Довезти граф: "
                         f"`git -C {wt_path} fetch --unshallow` либо назвать полный клон "
                         f"флагом `--lineage-repo`"),
                        (source if isinstance(source, dict)
                         else {"state": "unmeasured", "repo": None, "rejected": [],
                               "reason": f"дверь выбора клона вернула {source!r}"}))
        return _committed_in(source["repo"], shas["base"], shas["head"], base_ref,
                             wt_path, count, graph, source, git=git, done=done)
    rc, names, err = git(wt_path, "-c", "core.quotepath=false", "log", "--format=",
                         "--name-only", f"{base_ref}..HEAD")
    if rc != 0:
        return done(count, None,
                    f"`git log --name-only {base_ref}..HEAD` rc={rc} {err.strip()[:120]!r}",
                    {"state": "measured", "repo": str(wt_path), "rejected": [],
                     "reason": None, "own": True})
    return done(count, sorted({ln for ln in names.split("\n") if ln}), None,
                {"state": "measured", "repo": str(wt_path), "rejected": [],
                 "reason": None, "own": True})


def _committed_in(repo, base_sha, head_sha, base_ref, wt_path, own_count, graph, source,
                  git=_git, done=None):
    """Тот же вопрос, заданный НАЗВАННОМУ полному клону по НЕИЗМЕНЯЕМЫМ sha.

    Число своего усечённого клона (``own_count``) при этом НЕ отбрасывается молча: оно
    печатается рядом как ВЕРХНЯЯ ГРАНИЦА, чтобы читатель видел, насколько усечение
    завышало ответ (замер #1400: 267 против истинного 0). Два числа у одного вопроса —
    это не спор артефактов, а названная разница меры: своё — граница, чужое — замер.
    """
    rng = f"{base_sha}..{head_sha}"
    rc, out, err = git(repo, "rev-list", "--count", rng)
    if rc != 0:
        return done(None, None,
                    (f"коммитов сверх {base_ref} НЕ ИЗМЕРЕНО: свой клон усечён ("
                     f"{str(graph.get('reason') or '')[:80]}), а НАЗВАННЫЙ полный клон "
                     f"{repo} не ответил: `rev-list --count {rng[:21]}…` rc={rc} "
                     f"{err.strip()[:120]!r}"),
                    {**source, "state": "unmeasured",
                     "reason": f"клон {repo} назван, но не ответил на `rev-list`"})
    try:
        count = int(out.strip())
    except ValueError:
        return done(None, None,
                    (f"коммитов сверх {base_ref} НЕ ИЗМЕРЕНО: НАЗВАННЫЙ полный клон {repo} "
                     f"вернул не число: {out.strip()[:60]!r}"),
                    {**source, "state": "unmeasured",
                     "reason": f"клон {repo} ответил не числом"})
    answered = {**source, "answered_by": repo, "commits": count,
                "own_upper_bound": own_count, "range": rng}
    if count == 0:
        return done(0, [], None, answered)
    rc, names, err = git(repo, "-c", "core.quotepath=false", "log", "--format=",
                         "--name-only", rng)
    if rc != 0:
        return done(count, None,
                    (f"НАЗВАННЫЙ полный клон {repo} назвал {count} коммит(ов) сверх базы, "
                     f"но путей не отдал: `git log --name-only` rc={rc} "
                     f"{err.strip()[:120]!r}"),
                    answered)
    return done(count, sorted({ln for ln in names.split("\n") if ln}), None, answered)


def measure_committed(wt_path, base_ref, **kw):
    """Тот же ответ СЛОВАРЁМ — для читателя, которому нужен ИСТОЧНИК, а не только тройка.

    Своего вопроса к git здесь нет ни одного: реализация ОДНА и живёт в
    :func:`committed_paths`. Переходник отдельной функцией, а не наоборот, — выбор с
    ИЗМЕРЕННОЙ причиной: храповик свежести ссылок (ADR-1112) опознаёт чтение как
    ``<файл>::<функция>::<команда>:<ссылка>``, поэтому ПЕРЕНОС существующего зова
    `rev-list origin/main..HEAD` в функцию с новым именем читается гейтом доставки как РОСТ
    долга — замер #1408: предмет 77 → 77, а личностей ПРИШЛО 2 и УШЛО 2, то есть переезд
    неотличим от нового долга, и обход `--allow-ungated-ref-read` вписал бы переезд в базу
    как новый долг (то есть соврал бы в неё). Реализация поэтому осталась под ПРЕЖНИМ
    именем — дословно порядок цикла #1397.
    """
    out = committed_paths(wt_path, base_ref, **kw)
    commits, paths, reason = out
    return {"commits": commits, "paths": paths, "reason": reason,
            "source": getattr(out, "source", None)}

def inspect(root, reg, base_ref, fresh_files, grace_hours, git=_git, now_ts=None,
            explicit=False, base_read=(True, ""), dropped=None,
            mirrors=LINEAGE_MIRRORS_DEFAULT):
    """Вердикт по одной регистрации: reap / keep / unmeasured / prunable + причины.

    ``base_read`` — ИЗМЕРЕННЫЙ результат `refresh_base` парой (прочитана?, объяснение). По
    умолчанию «прочитана»: этим входом пользуются прямые вызовы в тестах, где база создаётся
    локально и обновлять её не у кого. Сборщики отчёта передают сюда настоящий замер. Значение
    влияет РОВНО на отрицательные вердикты по путям (`unique`/`absent`) и не способно привести
    к снятию лишнего дерева ни при каком значении: оба исхода — отказ, разнятся только имя
    причины и код возврата.

    ``dropped`` — прочитанные объявления «решено НЕ доставлять» (`dropped_declarations`).
    Пустое/`None` = прежнее поведение байт-в-байт: ни один путь не смягчается.

    ``explicit=True`` — дерево названо владельцем поимённо (`--worktree`, «я закончил»).
    Снимаются РОВНО признаки «сессия молчит» (свежее объявление и свежий mtime): они отвечают
    на вопрос «жив ли тут кто-то», а в явном режиме на него ответила сама сессия. Оба признака
    всё равно ИЗМЕРЯЮТСЯ и печатаются — чтобы в отчёте было видно, что именно перевесило
    прямое указание. Гарантия «недоставленное не будет похоронено» держится не ими, а
    пофайловым вердиктом ниже, и он в явном режиме тот же самый."""
    wt = reg["path"]
    out = {"path": wt, "verdict": None, "reasons": [], "paths": [], "churn": 0, "head": None,
           "unpushed_commits": None, "explicit": bool(explicit)}

    if reg["prunable"] or not reg["exists"]:
        out["verdict"] = PRUNABLE
        out["reasons"].append(reg["reason"] or "каталога нет, регистрация осталась")
        return out

    # ДВА щита, а не один, и оба измеряются независимо от `--root`.
    #
    # До #234 щит был один и звучал как «главное рабочее дерево», а сравнивал с `--root` —
    # деревом, ОТКУДА запущен прогон. Из worktree (а §3.4 велит работать именно там) это
    # выдавало щит одноразовому дереву сессии, тогда как ПРОД шёл в кандидаты на общих
    # основаниях: замер 14.08 — прод уцелел только благодаря случайному свежему объявлению,
    # то есть по совпадению, а не по правилу. Классический «сторож отвечает не на тот вопрос».
    if reg.get("main"):
        out["verdict"] = KEEP
        out["reasons"].append("главное рабочее дерево — не снимается никогда")
        return out

    if Path(wt).resolve() == Path(root).resolve():
        out["verdict"] = KEEP
        out["reasons"].append("дерево этого прогона — не снимается (пилить сук под собой)")
        return out

    declared = _declared_inside(wt, fresh_files)
    if declared and not explicit:
        out["verdict"] = KEEP
        out["reasons"].append(f"свежее объявление владения ({len(declared)} путей, окно {grace_hours:g}ч)")
        return out

    recent, why = newest_mtime(wt, grace_hours, now_ts=now_ts)
    if recent is None:
        # «Обход дерева не удался» — это НЕ признак занятости, а неизмеримость, и явный режим
        # её не отменяет: снимать дерево, которое не читается, нельзя ни по чьей просьбе.
        out["verdict"] = UNMEASURED
        out["reasons"].append(why)
        return out
    if recent and not explicit:
        out["verdict"] = KEEP
        out["reasons"].append(f"в дереве есть файл, изменённый за последние {grace_hours:g}ч")
        return out

    if explicit:
        # Измерено и НАЗВАНО, а не пропущено молча: читатель отчёта видит, что перевесило.
        out["reasons"].append(
            "явное снятие своего дерева: признаки занятости измерены и перекрыты указанием "
            f"владельца дерева (свежих объявлений внутри: {len(declared)}; файл свежее "
            f"{grace_hours:g}ч: {'да' if recent else 'нет'}). Вердикт по путям — обычный")

    rc, head, err = git(wt, "rev-parse", "HEAD")
    if rc != 0:
        out["verdict"] = UNMEASURED
        out["reasons"].append(f"`rev-parse HEAD` rc={rc} {err.strip()[:120]!r}")
        return out
    out["head"] = head.strip()

    paths, churn, why = work_paths(wt, base_ref, git=git)
    if paths is None:
        out["verdict"] = UNMEASURED
        out["reasons"].append(why)
        return out
    out["churn"] = len(churn)

    # Работа дерева — не только его ПРАВКА, но и его КОММИТЫ (#294).
    measured = committed_paths(wt, base_ref, git=git, mirrors=mirrors)
    commits, committed, why = measured
    out["unpushed_commits"] = commits
    out["lineage_source"] = measured.source
    # ВЫБОР клона ПЕЧАТАЕТСЯ, а не угадывается (§ «поправка #1031»): читатель обязан
    # узнать, о чьём графе ему ответили. Молчит строка только там, где выбора НЕ БЫЛО —
    # при нуле коммитов чужой клон не спрашивался ни разу, и объявлять выбор было бы
    # рассказом о вопросе, которого никто не задавал.
    src_note = measured.source or {}
    if src_note.get("answered_by"):
        out["reasons"].append(
            f"коммиты сверх {base_ref} измерены в НАЗВАННОМ полном клоне "
            f"{src_note['answered_by']} по sha ({src_note.get('range', '?')[:21]}…): "
            f"{src_note.get('commits')}; свой клон усечён и давал ВЕРХНЮЮ ГРАНИЦУ "
            f"{src_note.get('own_upper_bound')}"
            + (f"; отвергнуты: "
               + " · ".join(f"{r['repo']} — {r['reason']}"
                            for r in (src_note.get('rejected') or []))
               if src_note.get("rejected") else ""))
    if commits is None or committed is None:
        out["verdict"] = UNMEASURED
        out["reasons"].append(why)
        return out
    if commits:
        committed_churn = {p for p in committed
                           if p.startswith(CHURN_PREFIXES) or p in CHURN_PATHS}
        out["churn"] = len(churn | committed_churn)
        extra = (set(committed) - committed_churn) - set(paths)
        if len(extra) > COMMITTED_PATHS_CAP:
            # Несопоставимая история: судить пофайлово нечего и незачем. Дерево ОСТАЁТСЯ.
            out["verdict"] = KEEP
            out["reasons"].append(
                f"здесь может лежать НЕДОСТАВЛЕННАЯ работа: коммитов сверх {base_ref} — "
                f"{commits}, затронутых путей — {len(extra)} (больше потолка "
                f"{COMMITTED_PATHS_CAP}, пофайловый вердикт не выносится)")
            return out
        # Пути коммитов идут в ОБЩИЙ пофайловый вердикт, а не в отдельную ветку: если всё
        # содержимое коммита уже есть в истории базы (``delivered``), работа доставлена —
        # неважно, коммитом она лежала или правкой, — и дерево снимается как раньше. KEEP
        # даёт ровно недоставленное (``unique``/``absent``), и теперь оно наконец видно.
        paths = sorted(set(paths) | extra)

    verdicts = []
    for rel in paths:
        state, why = classify_path(root, base_ref, out["head"], wt, rel, git=git,
                                   mirrors=mirrors)
        verdicts.append({"path": rel, "state": state, "why": why})
    out["paths"] = verdicts

    # Пятый вердикт: путь, который сессия ОБЪЯВИЛА намеренно недоставленным (#354).
    #
    # Порядок важен и он именно такой: сперва путь судится обычным `classify_path`, и только
    # ОТРИЦАТЕЛЬНЫЙ вердикт (`unique`/`absent`) может быть перекрыт объявлением. Положительные
    # (`delivered`/`superseded`) не трогаются: они и так не держат дерево, а перекрыть их
    # значило бы дать объявлению власть над ИЗМЕРЕНИЕМ вместо власти над РЕШЕНИЕМ. Исходный
    # вердикт сохраняется в `was` — «дерево снялось потому, что кто-то так решил» обязано быть
    # проверяемым задним числом, а не раствориться в слове `dropped`.
    dropped_here = []
    for v in verdicts:
        if v["state"] not in (UNIQUE, ABSENT):
            continue
        decl = None
        for form in _path_forms(Path(wt) / v["path"]):
            decl = (dropped or {}).get(form)
            if decl:
                break
        if not decl:
            continue
        v["was"], v["state"] = v["state"], DROPPED
        v["dropped"] = decl
        v["why"] = (f"объявлено НАМЕРЕННО не доставленным ({v['was']}): {decl['reason']} "
                    f"[сессия {decl.get('session')}, {decl.get('ts')}"
                    + (f", карточка {decl['card']}" if decl.get("card") else "") + "]")
        dropped_here.append(v)

    if any(v["state"] is None for v in verdicts):
        out["verdict"] = UNMEASURED
        out["reasons"].append("часть путей измерить не удалось: "
                              + "; ".join(f"{v['path']} — {v['why']}"
                                          for v in verdicts if v["state"] is None))
        return out

    risky = [v for v in verdicts if v["state"] in (UNIQUE, ABSENT)]
    if risky:
        named = (", ".join(f"{v['path']} ({v['state']})" for v in risky[:10])
                 + ("" if len(risky) <= 10 else f" и ещё {len(risky) - 10}"))
        base_ok, base_why = base_read
        if not base_ok:
            # Отрицательный вердикт держится на утверждении «этого нет на базе», а базу мы в
            # этом прогоне не прочитали. Отказ остаётся (снятия нет), но называется своей
            # причиной: выдать «не спросили origin» за «недоставленную работу» — ровно та
            # ложь, ради которой цикл #282 каждый раз чинил уборку руками.
            out["verdict"] = UNMEASURED
            out["reasons"].append(
                f"база {base_ref} не прочитана ({base_why}) — «недоставлено» от «не спросили "
                f"origin» неотличимо, пути НЕ объявляются недоставленными: " + named)
            return out
        out["verdict"] = KEEP
        out["reasons"].append("здесь может лежать НЕДОСТАВЛЕННАЯ работа: " + named)
        return out

    out["verdict"] = REAP
    kinds = {}
    for v in verdicts:
        kinds[v["state"]] = kinds.get(v["state"], 0) + 1
    out["reasons"].append(
        "сессия молчит ≥ окна; работа объяснена вся: "
        + (", ".join(f"{k} {n}" for k, n in sorted(kinds.items())) if kinds else "правок нет")
        + (f"; отсеяно churn-путей: {churn}" if churn else ""))
    # Решение печатается ВСЛУХ, а не прячется за словом `dropped` в счётчике: у «не везём»
    # есть автор и причина, и читатель отчёта обязан их видеть, иначе признак станет тихой
    # кнопкой «снять что угодно».
    for v in dropped_here:
        out["reasons"].append(f"    🚮 НАМЕРЕННО НЕ ДОСТАВЛЕНО: {v['path']} — {v['why']}")
    return out


def archive(wt, base_ref, verdicts, archive_root=ARCHIVE_ROOT, git=_git, stamp=None):
    """Сохранить правку дерева ДО снятия. Возвращает (путь архива, причина-если-не-удалось)."""
    stamp = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = Path(archive_root) / f"{Path(wt).name}-{stamp}"
    try:
        dest.mkdir(parents=True, exist_ok=True)
        rels = [v["path"] for v in verdicts]
        if rels:
            rc, patch, err = git(wt, "-c", "core.quotepath=false", "diff", base_ref, "--", *rels)
            if rc != 0:
                return None, f"`git diff {base_ref}` для архива rc={rc} {err.strip()[:120]!r}"
            (dest / "changes.patch").write_text(patch, encoding="utf-8")
        for v in verdicts:
            src = Path(wt) / v["path"]
            if src.is_file():
                copy_to = dest / "files" / v["path"]
                copy_to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, copy_to)
        (dest / "manifest.json").write_text(json.dumps(
            {"worktree": str(wt), "base": base_ref, "archived_at": stamp, "paths": verdicts},
            ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        return None, f"архив не записан ({dest}): {exc}"
    return str(dest), None


def reap(root, wt, git=_git):
    """`git worktree remove --force`. (успех, объяснение)."""
    rc, _, err = git(root, "worktree", "remove", "--force", str(wt))
    if rc != 0:
        return False, f"`git worktree remove` rc={rc} {err.strip()[:160]!r}"
    return True, "снято"


def record_reap(root, wt, base_ref, verdicts, churn, archive_dest, ledger=None, stamp=None,
                head=None, unpushed_commits=None):
    """Квитанция снятия — `data/worktree_reap_log.jsonl`. (путь журнала, причина-если-не-записано).

    **Без неё уборка меняет шило на мыло.** Шаг 0a про объявленный путь внутри исчезнувшего
    дерева говорит «рабочее дерево удалено вместе с объявленным путём — доставку измерить
    нечем» (код 2). То есть снятие само превращает разбираемую находку в НЕОБРАТИМОЕ «не
    измерено» — ровно тот класс, которым уже морили очередь. Квитанция несёт ИЗМЕРЕНИЕ,
    сделанное тогда, когда дерево ещё существовало: пофайловый вердикт и путь архива.
    Сторож от этого строже, а не слабее: пропуск даётся ровно тем путям, которые названы
    поимённо как `delivered`/`superseded`.

    ``head`` и ``unpushed_commits`` (#294) — то, чем полноту квитанции можно проверить ЗАДНИМ
    числом. До #294 в квитанции не было ни того, ни другого: у всех 142 записей поле `head`
    отсутствовало, и «в дереве этого пути не было» приходилось принимать на слово. Теперь у
    шага 0a есть, что спросить у самой записи."""
    ledger = Path(ledger) if ledger else Path(root) / "data" / "worktree_reap_log.jsonl"
    row = {"ts": stamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "worktree": str(wt), "base": base_ref, "archive": archive_dest,
           "churn_paths": churn, "head": head, "unpushed_commits": unpushed_commits,
           "paths": {v["path"]: v["state"] for v in verdicts}}
    # ПРИЧИНА ложится рядом с архивом (#354). Без неё квитанция знает слово `dropped`, но не
    # знает, кто и почему так решил, — а шаг 0a читает эту запись годы спустя, когда дерева
    # уже нет: «намеренно не доставлено» без причины там неотличимо от порчи квитанции.
    dropped_rows = {v["path"]: v.get("dropped") for v in verdicts if v.get("state") == DROPPED}
    if dropped_rows:
        row["dropped"] = {p: d for p, d in dropped_rows.items() if d}
    try:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with ledger.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as exc:
        return None, f"квитанция снятия не записана ({ledger}): {exc}"
    return str(ledger), None


def build_report(root, base_ref, log_path, grace_hours, git=_git, now=None, now_ts=None,
                 base_read=None, mirrors=LINEAGE_MIRRORS_DEFAULT):
    regs, why = list_registrations(root, git=git)
    if base_read is None:
        base_read = refresh_base(root, base_ref, git=git)
    dropped, _why_dropped = dropped_declarations(log_path)
    report = {"root": str(root), "base": base_ref, "grace_hours": grace_hours,
              "trees": [], "unmeasured_reasons": [],
              "dropped_declared": len({d["path"] for d in (dropped or {}).values()}),
              "base_read": bool(base_read[0]), "base_read_why": base_read[1]}
    if regs is None:
        report["unmeasured_reasons"].append(why)
        return report

    fresh, why = recent_declarations(log_path, grace_hours, now=now)
    if fresh is None:
        # Журнал не прочитан ⇒ «сессия молчит» доказать нечем ⇒ не снимаем НИЧЕГО.
        report["unmeasured_reasons"].append(why + " — снятие не выполняется (fail-CLOSED)")
        fresh = None

    for reg in regs:
        if fresh is None and not (reg["prunable"] or not reg["exists"]):
            report["trees"].append({"path": reg["path"], "verdict": UNMEASURED,
                                    "reasons": ["журнал объявлений не прочитан — занятость дерева не измерена"],
                                    "paths": [], "churn": 0, "head": None,
                                    "unpushed_commits": None})
            continue
        report["trees"].append(inspect(root, reg, base_ref, fresh or [], grace_hours,
                                       git=git, now_ts=now_ts, base_read=base_read,
                                       dropped=dropped, mirrors=mirrors))
    return report


def _same_path(a, b) -> bool:
    """`/tmp` и `/private/tmp` на macOS — один каталог; сравниваем разрешённые пути."""
    try:
        return os.path.realpath(str(a)) == os.path.realpath(str(b))
    except OSError:
        return str(a) == str(b)


def build_self_report(root, base_ref, target, log_path, grace_hours, git=_git, now=None,
                      now_ts=None, cwd=None, base_read=None, mirrors=LINEAGE_MIRRORS_DEFAULT):
    """Отчёт по ОДНОМУ дереву, названному владельцем (`--worktree`).

    Не «ещё один уборщик», а тот же самый: регистрация ищется в `git worktree list`, вердикт
    выносит та же `inspect`. Отдельны здесь ровно два отказа, которых у подметающего прогона
    быть не может по построению:

    - **дерево не зарегистрировано** — просьба про каталог, которого git рабочим деревом не
      считает. Мерить нечего, снимать нечего, молчать нельзя ⇒ `unmeasured` (код 2);
    - **прогон идёт ИЗНУТРИ снимаемого дерева** — `git worktree remove` вынет каталог из-под
      собственного `cwd`, и всё, что сессия сделает следующей командой, произойдёт в
      несуществующем месте. Отказ с указанием, откуда звать (главное дерево).

    Журнал объявлений читается и здесь: он не решает исход (п. 2 снят), но число свежих
    объявлений внутри дерева печатается — «что перевесило» обязано быть видно."""
    if base_read is None:
        base_read = refresh_base(root, base_ref, git=git)
    dropped, _why_dropped = dropped_declarations(log_path)
    report = {"root": str(root), "base": base_ref, "grace_hours": grace_hours,
              "trees": [], "unmeasured_reasons": [], "explicit_target": str(target),
              "dropped_declared": len({d["path"] for d in (dropped or {}).values()}),
              "base_read": bool(base_read[0]), "base_read_why": base_read[1]}

    regs, why = list_registrations(root, git=git)
    if regs is None:
        report["unmeasured_reasons"].append(why)
        return report

    reg = next((r for r in regs if _same_path(r["path"], target)), None)
    if reg is None:
        report["unmeasured_reasons"].append(
            f"{target} — git не считает этот каталог рабочим деревом этого репозитория "
            f"(`git worktree list` его не называет); снятие не выполняется (fail-CLOSED)")
        return report

    if reg.get("main"):
        # Щит «главное дерево не снимается никогда» (#234) не зависит ни от режима, ни от
        # того, откуда запущен прогон: прод — это не тот случай, где важно, где твой `cwd`.
        # Проверка «изнутри» стоит ПОСЛЕ него намеренно: иначе просьба про прод из самого
        # прода отвечала бы «перезапустись оттуда-то» вместо «этого не будет никогда».
        report["trees"].append(inspect(root, reg, base_ref, [], grace_hours, git=git,
                                       now_ts=now_ts, explicit=True, base_read=base_read,
                                       dropped=dropped, mirrors=mirrors))
        return report

    here = Path(cwd) if cwd is not None else Path.cwd()
    try:
        inside = _same_path(here, reg["path"]) or str(here.resolve()).startswith(
            os.path.realpath(reg["path"]).rstrip("/") + os.sep)
    except OSError:
        inside = False
    if inside:
        report["unmeasured_reasons"].append(
            f"прогон идёт изнутри снимаемого дерева ({here}) — снятие вынуло бы каталог "
            f"из-под собственного cwd; запусти из главного дерева: cd {root}")
        return report

    fresh, why = recent_declarations(log_path, grace_hours, now=now)
    if fresh is None:
        # Журнал не читается ⇒ печатать «что перевесило» нечем. Исход это не решает (п. 2 в
        # явном режиме снят), но неизмеренность называется вслух, как везде.
        report["unmeasured_reasons"].append(why + " — число свежих объявлений внутри дерева "
                                                  "не измерено (на вердикт не влияет)")
        fresh = []

    report["trees"].append(inspect(root, reg, base_ref, fresh, grace_hours, git=git,
                                   now_ts=now_ts, explicit=True, base_read=base_read,
                                   dropped=dropped, mirrors=mirrors))
    return report


#: Ключ отчёта, под которым живёт вердикт о СКЛАДЕ (ADR-1290). Ключ есть ВСЕГДА, когда
#: отчёт прошёл через :func:`attach_hoard`: «ключа нет» и «измерено и пусто» читатель обязан
#: различать (инв. #17), и на этом различии стои́т вывод «склада нет» против «склад НЕ
#: СПРАШИВАЛИ».
HOARD_KEY = "hoard"


def hoard_door(script_dir=None):
    """Дверь СКЛАДА — `worktree_hoard_census`, ЕДИНСТВЕННАЯ, из каталога ЗАПУЩЕННОГО скрипта.

    Уборщик спрашивает РЕЕСТР git, то есть отвечает на вопрос «что знает реестр». Каталог,
    которого реестр не назвал, он не видит ПО ПОСТРОЕНИЮ, и его `keep/reap/prunable` читается
    как полный счёт склада, не являясь им (ADR-1290). Прибор склада — отдельный файл, и
    своей копии разбора `.git`-файла здесь нет: разойдись она — уборщик называл бы
    невидимым ровно то, что сам видит.
    """
    import importlib.util as _ilu
    path = Path(script_dir or Path(__file__).resolve().parent) / "worktree_hoard_census.py"
    spec = _ilu.spec_from_file_location("_reaper_hoard_door", path)
    mod = _ilu.module_from_spec(spec)            # type: ignore[arg-type]
    spec.loader.exec_module(mod)                 # type: ignore[union-attr]
    for name in ("measure", "render", "SUBJECT_KINDS"):
        if not hasattr(mod, name):
            raise RuntimeError(f"у двери склада {path} нет `{name}` — версия двери не та")
    return mod


def attach_hoard(report, *, script_dir=None, door=hoard_door, sizes=True):
    """Привязать к отчёту вердикт о складе. ТРИ исхода различимы (инв. #17).

    **Отказ двери уборку НЕ останавливает, и это НАЗВАННЫЙ выбор** — тот же, что у
    десятой…семнадцатой двери доставки. Уборщик работает на живом флоте с `--apply`;
    громкий отказ из-за отсутствующего соседнего файла остановил бы ЕЖЕДНЕВНУЮ уборку,
    ничего при этом не измерив, то есть лечил бы тишину тишиной подороже. Причина
    печатается строкой, и `НЕ ИЗМЕРЕНО` никогда не выдаётся за «склада нет».

    Код возврата уборщика ЭТОТ вердикт не трогает ни в одну сторону — тоже названный
    выбор: починка склада есть СНОС каталога, предмет №3 ADR-285, и держать ежедневного
    агента в коде 1 на состоянии, которое он не вправе чинить, значило бы завести
    красноту на ВЕРНОМ состоянии (урок ADR-1073).
    """
    try:
        mod = door(script_dir)
        measured = mod.measure(repo_root=Path(report["root"]), sizes=sizes)
    except Exception as exc:  # noqa: BLE001
        report[HOARD_KEY] = {"state": UNMEASURED,
                             "reason": f"{type(exc).__name__}: {exc}"}
        return report
    report[HOARD_KEY] = {"state": "measured", "reason": None, "census": measured}
    return report


def render(report) -> str:
    if report.get("explicit_target"):
        lines = [f"Явное снятие своего дерева {report['explicit_target']} "
                 f"(база {report['base']}); признаки «сессия молчит» сняты запросом, "
                 f"вердикт по путям — обычный"]
    else:
        lines = [f"Уборка рабочих деревьев (база {report['base']}, окно {report['grace_hours']:g}ч); "
                 f"регистраций: {len(report['trees'])}"]
    # Чем мерили — печатается ВСЕГДА, а не только когда не получилось: «доставлено?» без
    # свежести базы читается как ответ на вопрос, которого никто не задавал (цикл #283).
    if "base_read" in report:
        mark = "✅" if report["base_read"] else "⚠️"
        lines.append(f"  {mark} {report['base_read_why']}")
    by = {}
    for t in report["trees"]:
        by.setdefault(t["verdict"], []).append(t)

    def block(key, title):
        rows = by.get(key) or []
        if not rows:
            return
        lines.append("")
        lines.append(f"{title} ({len(rows)}):")
        for t in rows:
            lines.append(f"  {t['path']}")
            for r in t["reasons"]:
                lines.append(f"      {r}")

    block(REAP, "🧹 СНИМАЕТСЯ — работа объяснена вся")
    block(PRUNABLE, "🗑  МЁРТВАЯ РЕГИСТРАЦИЯ — каталога нет, мерить нечего (git worktree prune)")
    block(KEEP, "🛑 ОСТАЁТСЯ")
    block(UNMEASURED, "❓ НЕ ИЗМЕРЕНО — молчаливого «всё в порядке» здесь не будет")

    for r in report["unmeasured_reasons"]:
        lines.append(f"❓ {r}")

    # СКЛАД (ADR-1290): блоки выше считают РЕГИСТРАЦИИ, а на диске рядом лежат каталоги,
    # которых реестр не называет. Без этой строки `keep/reap/prunable` читается как полный
    # счёт склада и им не является.
    hoard = report.get(HOARD_KEY)
    if hoard is None:
        lines.append("")
        lines.append("❓ СКЛАД НЕ СПРОШЕН: вердикт о каталогах, которых реестр git не "
                     "называет, к отчёту не привязан (`attach_hoard`) — это НЕ «склада нет»")
    elif hoard.get("state") == UNMEASURED:
        lines.append("")
        lines.append(f"❓ СКЛАД НЕ ИЗМЕРЕН: {hoard.get('reason') or 'причина не названа'} — "
                     "уборка от этого не останавливается (названный выбор ADR-1290), "
                     "но «не измерено» за «склада нет» не выдаётся")
    else:
        lines.append("")
        lines.append(mod_render_hoard(hoard["census"]))
    return "\n".join(lines)


def mod_render_hoard(census):
    """Печать вердикта о складе — ЕДИНСТВЕННОЙ дверью прибора, своей копии текста нет."""
    try:
        return hoard_door().render(census)
    except Exception as exc:  # noqa: BLE001
        return (f"❓ СКЛАД ИЗМЕРЕН, НО НЕ НАПЕЧАТАН: дверь печати не поднялась "
                f"({type(exc).__name__}: {exc})")


def exit_code(report) -> int:
    if report["unmeasured_reasons"] or any(t["verdict"] == UNMEASURED for t in report["trees"]):
        return 2
    if any(t["verdict"] == KEEP and any("НЕДОСТАВЛЕННАЯ" in r for r in t["reasons"])
           for t in report["trees"]):
        return 1
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Снятие мёртвых рабочих деревьев по правилу (причина осадка шага 0a)")
    ap.add_argument("--root", default=None,
                    help="рабочее дерево прогона (по умолчанию — ГЛАВНОЕ дерево репозитория, "
                         "потому что общее состояние сессий живёт только там)")
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--log", default=None, help="журнал объявлений (по умолчанию data/session_changes.jsonl в --root)")
    ap.add_argument("--grace-hours", type=float, default=DEFAULT_GRACE_HOURS)
    ap.add_argument("--apply", action="store_true", help="архивировать и снять (по умолчанию — сухой прогон)")
    ap.add_argument("--worktree", default=None,
                    help="«я закончил, сними МОЁ дерево»: измерить и снять ОДНО названное "
                         "дерево. Снимает только признаки «сессия молчит» (её называет сам "
                         "запрос); недоставленное по-прежнему отменяет снятие")
    ap.add_argument("--no-fetch", action="store_true",
                    help="не читать базовый ref у remote (офлайн). Вердикт от этого не "
                         "становится мягче: пути, которых «нет на базе», больше не выдаются "
                         "за недоставленную работу, а называются неизмеренными (код 2)")
    ap.add_argument("--lineage-repo", action="append", default=None,
                    help="полный клон-кандидат на вопрос «сколько коммитов у дерева сверх "
                         "базы», когда СВОЙ клон усечён (можно повторять). Умолчание — "
                         f"{', '.join(LINEAGE_MIRRORS_DEFAULT)}; УСЕЧЁННЫЙ кандидат и "
                         "кандидат без этой пары коммитов ОТВЕРГАЮТСЯ с причиной, а ВЫБОР "
                         "ПЕЧАТАЕТСЯ (ADR-1240)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    mirrors = tuple(args.lineage_repo) if args.lineage_repo else LINEAGE_MIRRORS_DEFAULT

    # `data/` в `.gitignore` ⇒ внутри worktree ни журнала объявлений, ни квитанции снятия НЕТ
    # и не будет: чтение даёт честный отказ (fail-CLOSED), а запись квитанции легла бы в
    # одноразовое дерево и исчезла вместе с ним — то самое «шило на мыло», от которого
    # квитанция и защищает. Поэтому по умолчанию корнем берётся ГЛАВНОЕ дерево. Явный
    # `--root` остаётся главнее: он и есть способ спросить про другое дерево.
    root_note = None
    if args.root:
        root = Path(args.root)
    else:
        resolved, why = main_worktree(ROOT)
        root = resolved or ROOT
        if resolved is None:
            # Не разрешилось ⇒ прежнее поведение (путь относительно этого файла). Молчаливым
            # «всё в порядке» это не станет: из worktree журнал не прочитается и снятие
            # не выполнится — отказ, а не пустой список кандидатов.
            root_note = f"главное рабочее дерево не определено ({why}) — корнем взят {ROOT}"

    from spa_core.utils.live_paths import refuse_if_sandbox_leaks  # ADR-1000: дверь песочницы, транш 1
    refuse_if_sandbox_leaks(root, who="reap_stale_worktrees")
    log_path = args.log or (root / "data" / "session_changes.jsonl")
    if args.no_fetch:
        base_read = (False, "запрошен офлайн-прогон (`--no-fetch`)")
    elif root_note:
        # Главное дерево не разрешилось ⇒ прогон уже отказал (код 2). Ходить за этим в сеть
        # незачем, и тесты не должны дёргать настоящий remote просто потому, что проверяют
        # соседний отказ.
        base_read = (False, f"база не читалась: {root_note}")
    else:
        base_read = refresh_base(root, args.base)
    if args.worktree:
        report = build_self_report(root, args.base, args.worktree, log_path, args.grace_hours,
                                   base_read=base_read, mirrors=mirrors)
    else:
        report = build_report(root, args.base, log_path, args.grace_hours, base_read=base_read,
                              mirrors=mirrors)
    if root_note:
        report["unmeasured_reasons"].append(root_note)

    # Склад спрашивается ДО `--apply`: вопрос «чего мой вердикт НЕ покрывает» задаётся о ТОМ
    # ЖЕ состоянии, о котором вердикт вынесен. После снятия регистрация исчезает, и копия
    # (`registration_elsewhere`) молча переехала бы в род «регистрации нет» — ответ был бы
    # о последствии прогона, а не о состоянии, которое прогон застал.
    attach_hoard(report)

    if args.apply:
        for t in report["trees"]:
            if t["verdict"] == REAP:
                dest, why = archive(t["path"], args.base, t["paths"])
                if dest is None:
                    t["verdict"] = UNMEASURED
                    t["reasons"].append(f"{why} — снятие ОТМЕНЕНО (архив обязателен)")
                    continue
                # Квитанция пишется ДО снятия: дерева не станет, а измерение обязано пережить
                # его (иначе шаг 0a получит необратимое «нечем измерить»).
                ledger, why = record_reap(root, t["path"], args.base, t["paths"], t["churn"],
                                          dest, head=t.get("head"),
                                          unpushed_commits=t.get("unpushed_commits"))
                if ledger is None:
                    t["verdict"] = UNMEASURED
                    t["reasons"].append(f"{why} — снятие ОТМЕНЕНО (квитанция обязательна)")
                    continue
                ok, msg = reap(root, t["path"])
                t["archived"] = dest
                t["removed"] = ok
                t["reasons"].append(f"архив: {dest}; квитанция: {ledger}; {msg}")
                if not ok:
                    t["verdict"] = UNMEASURED
        if any(t["verdict"] == PRUNABLE for t in report["trees"]):
            rc, _, err = _git(root, "worktree", "prune")
            report["pruned"] = (rc == 0)
            if rc != 0:
                report["unmeasured_reasons"].append(f"`git worktree prune` rc={rc}: {err.strip()[:160]!r}")

    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return exit_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
