#!/usr/bin/env python3
"""spa_core/utils/tree_clone.py — ЕДИНСТВЕННАЯ дверь к дешёвой копии каталога (ADR-1171).

ЗАЧЕМ. Один вопрос — «сделай копию каталога дёшево» — задавали ТРИ разные реализации,
и обращались они с флагом `-c` (clonefile, copy-on-write APFS) ТРЕМЯ разными способами:

| сайт | что делал с `-c` | исход на GNU `cp` раннера |
|---|---|---|
| `monitoring/green_by_construction_census._make_copy` | `rc != 0` ⇒ `shutil.copytree` | работает |
| `monitoring/edition_cause.refresh_sandbox_data` | петля `["-Rc"], ["-R"]` | работает |
| `tests/test_reach_door_evidence_census` (ДВА сайта) | `check=True`, отхода НЕТ | **падает** |

Флаг `-c` есть у BSD/macOS `cp` и ОТСУТСТВУЕТ у GNU `cp`, на котором идёт CI
(`ubuntu-latest`). Замер: контрольный прогон **46798083534** на `0c5890578` —
`failed=110`, и **КРУПНЕЙШАЯ причина ×14** это
``subprocess.CalledProcessError: Command '['cp', '-Rc', '…/spa_core/analytics', …]'``.
Четырнадцать сторожей в CI не мерили СВОЙ предмет вовсе: они умирали на ПРЕДПОСЫЛКЕ
сцены. Красный сторож не сторожит ничего — следующее нарушение его класса было бы
неотличимо от уже накопленного.

Это тот же класс, что `.claude/rules/deployment.md` § «GIT-ОКРУЖЕНИЕ в тестах»: дверь,
через которую в вердикт попадает свойство ХОСТА. Автор мерил на Маке, где зелено ПО
ПОСТРОЕНИЮ, а на раннере тот же байт отвечает иначе.

ПОЧЕМУ СПОСОБНОСТЬ — ВХОД, А НЕ ОКРУЖЕНИЕ. Порядок предпочтения тот же, что у времени и
у номера процесса (`.claude/rules/deployment.md`): величина, от которой зависит вердикт,
принимается ПАРАМЕТРОМ (`supports=`), а умолчание `None` спрашивает настоящую машину.
Иначе ветвь «клона нет» на Маке недостижима ПО ПОСТРОЕНИЮ — то есть ровно та ветвь,
из-за которой дверь понадобилась, осталась бы без контроля на машине автора.

ПОЧЕМУ ОТХОДА ПО КОДУ ВОЗВРАТА ЗДЕСЬ НЕТ. У рабочего `cp -Rc` ненулевой код значит ЛИБО
«флага нет», ЛИБО настоящую беду (нет места, нет прав, пропал источник), и подстановка
первого вместо второго ПРЯЧЕТ вторую — дословный урок `pyflakes`
(`.claude/rules/deployment.md` § про pid): «код возврата рабочего прогона на вопрос
„инструмент есть?“ не отвечает». Поэтому способность спрашивается ОТДЕЛЬНЫМ дешёвым
вопросом на одноразовой крошке, а провал УЖЕ ВЫБРАННОГО способа есть ОТКАЗ с причиной.
Прежние две реализации отходили на `copytree` при ЛЮБОМ ненулевом коде, то есть
переполненный диск выглядел у них как «эта ФС не умеет клонировать».

ТРИ ИСХОДА РАЗЛИЧИМЫ (инв. #17):

* ``CLONEFILE`` — скопировано клоном copy-on-write (дёшево);
* ``PLAIN`` — скопировано обычным копированием (способности нет, и это НАЗВАНО);
* отказ ``TreeCloneRefused`` — копии НЕТ, причина названа. «Не скопировано» никогда не
  выдаётся за «скопировано», и наоборот.

ВЫБОР ПЕЧАТАЕТСЯ. Выдача несёт `method` и `capability` (`measured` — спросили машину ·
`named` — способность назвали входом): молча подставить способ хуже ошибки — читатель не
узнает, какой ценой снят его замер (тот же порядок, что выбор клона в § поправке #1031).

ЧЕГО ЭТА ДВЕРЬ НЕ ЗАКРЫВАЕТ. Она не меняет обращения с символическими ссылками: как и
`cp -R`, ссылка остаётся ссылкой (`symlinks=True`). Открытая карточка
`inbox-ubityi-progon-perepisi-ostavlyaet-mutant` — про ДРУГОЙ предмет (форсированный
исходник пишется СКВОЗЬ ссылку), и эта дверь его не решает и не ухудшает. Население
класса «мера, чей вердикт зависит от флага `cp`» за пределами флага `-c` НЕ ИЗМЕРЕНО, и
нулём это не считается: закрыт один флаг.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

#: Скопировано клоном copy-on-write (`cp -Rc`, APFS: 2,1 ГиБ за доли секунды).
CLONEFILE = "clonefile"
#: Скопировано обычным копированием — способности клонировать у машины нет.
PLAIN = "plain"

#: Крошка, на которой задаётся ОТДЕЛЬНЫЙ вопрос «умеет ли `cp` флаг `-c`».
_PROBE_FILE = "spa_tree_clone_probe"


class TreeCloneRefused(RuntimeError):
    """Копии НЕТ, и причина названа. Третий исход, а не ноль и не успех."""

    def __init__(self, reason: str, *, method: str | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.method = method


def supports_clonefile(*, timeout: float = 60.0) -> bool:
    """Умеет ли `cp` ЭТОЙ машины флаг `-c` (клон copy-on-write).

    Вопрос задаётся на одноразовой крошке в одном файле, а НЕ по коду возврата рабочего
    прогона: см. «ПОЧЕМУ ОТХОДА ПО КОДУ ВОЗВРАТА ЗДЕСЬ НЕТ» в шапке модуля. Крошка
    гарантирует, что ненулевой код говорит о ФЛАГЕ, а не о размере, правах или месте.
    """
    with tempfile.TemporaryDirectory(prefix="spa_clone_probe_") as box:
        src = Path(box) / _PROBE_FILE
        src.write_text("x", encoding="utf-8")
        dst = Path(box) / (_PROBE_FILE + ".clone")
        try:
            proc = subprocess.run(["cp", "-c", str(src), str(dst)],
                                  capture_output=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            return False
        return proc.returncode == 0 and dst.exists()


def clone_tree(src: str | os.PathLike, dst: str | os.PathLike, *,
               supports: Optional[bool] = None,
               timeout: float = 1800.0) -> dict:
    """Скопировать каталог `src` в НЕСУЩЕСТВУЮЩИЙ `dst`. Вернуть ОПИСАНИЕ выбора.

    `supports` — способность машины клонировать: `None` спрашивает настоящую машину,
    `True`/`False` НАЗЫВАЮТ её входом (так обе ветви мерятся на ЛЮБОМ хосте, см. шапку).

    `dst` обязан не существовать: у `cp -Rc src dst` при СУЩЕСТВУЮЩЕМ `dst` смысл
    другой — копия ложится внутрь как `dst/basename(src)`, и один контракт на два
    смысла был бы ровно тем молчаливым расхождением, против которого дверь написана.
    Удаление цели — дело зовущего: стирать за него значило бы делать дверь разрушительной.
    """
    src_p, dst_p = Path(src), Path(dst)
    if not src_p.is_dir():
        raise TreeCloneRefused(f"источник не читается как каталог: {src_p}")
    if dst_p.exists():
        raise TreeCloneRefused(
            f"цель уже существует, а смысл копии при этом ДРУГОЙ (легла бы внутрь): {dst_p}")

    if supports is None:
        capability, able = "measured", supports_clonefile()
    else:
        capability, able = "named", bool(supports)

    if able:
        try:
            proc = subprocess.run(["cp", "-Rc", str(src_p), str(dst_p)],
                                  capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as exc:
            raise TreeCloneRefused(f"клон не сделан: {exc}", method=CLONEFILE) from exc
        if proc.returncode != 0:
            raise TreeCloneRefused(
                f"клон не сделан: cp -Rc вышел {proc.returncode}: "
                f"{(proc.stderr or '').strip()[-200:]}", method=CLONEFILE)
        return {"method": CLONEFILE, "capability": capability,
                "src": str(src_p), "dst": str(dst_p), "reason": None}

    try:
        shutil.copytree(src_p, dst_p, symlinks=True)
    except (OSError, shutil.Error) as exc:
        raise TreeCloneRefused(f"копия не сделана: {exc}", method=PLAIN) from exc
    return {"method": PLAIN, "capability": capability,
            "src": str(src_p), "dst": str(dst_p), "reason": None}


def describe(doc: dict) -> str:
    """Строка выбора — чтобы цена замера была НАПЕЧАТАНА, а не угадана читателем."""
    how = {CLONEFILE: "клон copy-on-write", PLAIN: "обычное копирование"}.get(
        doc.get("method"), "НЕ ИЗМЕРЕНО")
    why = {"measured": "способность спрошена у машины",
           "named": "способность НАЗВАНА входом"}.get(doc.get("capability"), "источник способности не назван")
    return f"[клон дерева] {how} ({why}): {doc.get('src')} → {doc.get('dst')}"
