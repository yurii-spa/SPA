"""Шаг 0a в песочнице обёртки — ОДНА копия правила на все песочницы.

С ADR-1142 `scripts/agent_orchestrator.sh` зовёт шаг 0a
(`scripts/check_undelivered_work.py`) и переводит его вердикт в префикс промпта
классификатором `scripts/lib/undelivered_prefix.py`. Значит КАЖДАЯ песочница, которая
прогоняет обёртку целиком, обязана этих двух участников отражать — иначе она проверяет
обёртку, которой нет (дословно тот довод, которым в `test_owner_order_starvation_wiring`
в песочницу добавлен `claude_run_with_timeout.py`).

**Почему заглушка у СТОРОЖА и настоящий код у КЛАССИФИКАТОРА.** Песочница подменяет
сторожа затем, чтобы задать пару (код, отчёт) — настоящий шаг 0a полез бы за журналом
объявлений ЖИВОГО дерева и отвечал бы о нём, то есть тест судил бы о состоянии машины.
Решение же по этой паре обязан принимать ДОСТАВЛЯЕМЫЙ код, поэтому классификатор
копируется настоящим: подставь и его — и префикс стал бы свойством заглушки.

**Почему помощник один, а не по копии в каждом тест-файле.** Две копии одного правила
расходятся молча (ADR-220): песочница, забывшая обновиться, снова начала бы проверять
обёртку, которой нет, и зеленела бы при этом.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import stat
from typing import Any, Dict, Optional

_REPO = pathlib.Path(__file__).resolve().parents[2]

#: Отчёт «всё измерено и всё доставлено». На нём классификатор обязан вернуть ПУСТОЙ
#: префикс — промпт не засоряется, и соседние тесты про чистый промпт остаются верны.
#: ⚠️ `memory_claims` объявлен ЗДЕСЬ намеренно, и это НЕ ослабление (инв. #16).
#: Дверь `undelivered_prefix.memory_part` (ADR-1208) на ОТСУТСТВУЮЩИЙ раздел отвечает
#: «вердикт о ПАМЯТИ НЕ ИЗМЕРЕН» — fail-CLOSED и ВЕРНО: молчание читалось бы как
#: «память не врёт». Поэтому отчёт БЕЗ раздела описывает не «чисто», а «версия шага 0a
#: в дереве не та, которую ждёт классификатор», и сцена, назвавшая такой отчёт чистым,
#: мерила СВОЙ возраст, а не предмет (замер #1449: три падения из четырёх — ровно это).
#: Сторож самого класса «раздела нет ⇒ НЕ ИЗМЕРЕНО» снятию НЕ подлежит и живёт
#: ОТДЕЛЬНО — `test_memory_claim_in_step0a.py::test_a_missing_section_renders_as_not_measured`
#: и `::test_a_missing_memory_section_does_not_blind_the_whole_step`; его присутствие и
#: зелень мерит проба `step_0a_prompt_guards_are_green_on_base` (ADR-1278).
CLEAN_MEMORY_CLAIMS: Dict[str, Any] = {"outcome": "ok"}

#: Бухгалтерия пар «сессия × путь» в состоянии «измерено, неучтённых НЕТ».
#: ⚠️ Объявлена ЗДЕСЬ по той же причине, что `memory_claims`, и это НЕ ослабление
#: (инв. #16): дверь `undelivered_prefix.pair_accounting_part` на ОТСУТСТВУЮЩИЙ раздел
#: отвечает «пары НЕ СОЧТЕНЫ» — fail-CLOSED и ВЕРНО, потому что молчание читалось бы
#: как «ни одна пара не потеряна». Отчёт БЕЗ раздела описывает не «чисто», а «версия
#: шага 0a в дереве не та, которую ждёт классификатор».
CLEAN_PAIR_ACCOUNTING: Dict[str, Any] = {
    "state": "measured", "entered": 0, "accounted": 0, "unaccounted": [],
    "containers": [], "reason": None,
}

CLEAN_REPORT: Dict[str, Any] = {
    "findings": [], "orphan_registrations": [], "unmeasured": [], "sibling_clones": [],
    "memory_claims": dict(CLEAN_MEMORY_CLAIMS),
    "pair_accounting": dict(CLEAN_PAIR_ACCOUNTING),
}

#: Отчёт с НАСТОЯЩЕЙ недоставленной работой — форма замера 29.11 (цикл #1288).
FINDING_REPORT: Dict[str, Any] = {
    "findings": [{"session": "cycle-26651", "ts": "2026-11-29T06:51:42Z",
                  "path": "spa_core/analytics/paper_apy_formula_census.py",
                  "state": "absent",
                  "detail": "на origin/main файла нет, но он ЛЕЖИТ в /private/tmp/spa_c1287"}],
    "orphan_registrations": [], "unmeasured": [], "sibling_clones": [],
    "memory_claims": dict(CLEAN_MEMORY_CLAIMS),
    "pair_accounting": dict(CLEAN_PAIR_ACCOUNTING),
}


def install(root: pathlib.Path, report: Optional[Dict[str, Any]] = None,
            exit_code: int = 0, guard_body: Optional[str] = None) -> None:
    """Положить в песочницу `root` участников шага 0a, как их зовёт обёртка.

    `report` / `exit_code` задают, что ответит заглушка сторожа. `guard_body` —
    полностью свой текст заглушки (для сцен «сторож упал», «сторожа нет вовсе»:
    последнюю делает НЕвызов этой функции).
    """
    (root / "scripts" / "lib").mkdir(parents=True, exist_ok=True)
    # Классификатор — НАСТОЯЩИЙ: он и есть доставляемый код.
    shutil.copy2(_REPO / "scripts" / "lib" / "undelivered_prefix.py",
                 root / "scripts" / "lib" / "undelivered_prefix.py")
    guard = root / "scripts" / "check_undelivered_work.py"
    if guard_body is None:
        payload = json.dumps(CLEAN_REPORT if report is None else report, ensure_ascii=False)
        guard_body = (
            "#!/usr/bin/env python3\n"
            "import sys\n"
            f"sys.stdout.write({payload!r})\n"
            f"sys.exit({exit_code})\n"
        )
    guard.write_text(guard_body, encoding="utf-8")
    guard.chmod(guard.stat().st_mode | stat.S_IEXEC)
