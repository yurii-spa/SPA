#!/usr/bin/env python3
"""consume_office_reports.py — обязательный шаг цикла оркестратора (ADR-066, Фаза 2).

Читает В КОНТЕКСТ сессии всё, что конституция (architecture/manifest.json)
объявила потребляемым оркестратором: продукты инвест-офиса, отчёт сторожа
соответствия, системный брифинг. Для каждого УСПЕШНО прочитанного артефакта
пишет квитанцию потребления (consumer = "orchestrator_protocol").

Честность:
  - отсутствующий/нечитаемый файл печатается как «❌ НЕ ПРОЧИТАН» и квитанцию
    НЕ получает;
  - отсутствующее поле печатается как «НЕ ИЗМЕРЕНО», НИКОГДА как `None`:
    `None` в выводе читается глазом как «пусто, всё в порядке» — это ровно
    fail-OPEN, сторож молчит утвердительно;
  - у КАЖДОГО артефакта печатается возраст: рекомендация 19-часовой давности
    и рекомендация свежая — разные вещи, и решает это читатель, а не выжимка;
  - скрипт информационный: пока офис ИЗМЕРЕН, exit 0 — красные строки в выводе
    это сигналы ОРКЕСТРАТОРУ действовать (карточки), а не коды выхода;
  - исключение — exit 3 «офис НЕ ИЗМЕРЕН»: в этом дереве нет НИ ОДНОГО
    артефакта офиса (типично — запуск из git-worktree, где они в `.gitignore`).
    Это не состояние офиса, а невозможность его измерить, и печатается ОДНОЙ
    строкой: прежний вывод давал двадцать «❌ НЕ ПРОЧИТАН» под подписью
    «действовать (карточки)» и звал завести двадцать карточек о мёртвом
    инвест-офисе, который жив (цикл #207). Читать чужие артефакты явно —
    `--data-dir <прод>/data`, и вывод НАЗЫВАЕТ, чьи они;
  - ведом манифестом: новый consumer_required-продукт с потребителем
    "orchestrator_protocol" автоматически попадает в этот шаг без правки кода.

LLM_FORBIDDEN (детерминированный экстрактор; выводами занимается сессия).
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import ast
import collections
import contextlib
import datetime as dt
import json
import os
import pathlib
import re
import subprocess
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, REPO_ROOT)

CONSUMER = "orchestrator_protocol"

# Порог, с которого возраст артефакта проговаривается вслух. Это МЕТКА ПЕЧАТИ,
# а не гейт: политика свежести офиса живёт в `investment_os/health.py` и здесь
# не дублируется. Смысл метки — 19.4 ч и 0.2 ч не должны выглядеть одинаково.
STALE_HOURS = 24.0

_UNMEASURED = "НЕ ИЗМЕРЕНО"

# ── ЦЕНА СЕГМЕНТОВ ШАГА 0-ОФИС (ADR-926, заказ G913 п. 3) ────────────────────
#
# Вопрос, на который отвечает этот аппарат: **из чего складывается такт шага
# 0-офис**. Четыре наблюдения цены подряд — 1022 · 1086 · ≥960 · 1120,3 с, —
# и три из четырёх снимались СЕКУНДОМЕРОМ СНАРУЖИ, который по построению не
# умеет назвать СОСТАВ: он видит только итог. Семплирующий зонд цикла #1038
# назвал состав за 60 с и нашёл главное: **30 из 37 семплов (≈81 %, ≈910 с) —
# СОБСТВЕННЫЕ переписи этого шага**, а не пробы приёмки внутри `audit()`
# (7 из 37, ≈19 %; их цену назвал ADR-925 внутри `card_acceptance`).
# Крупнейший одиночный вклад — `membership_reach_census`, 11 из 37 (≈330 с).
#
# Поэтому цена снимается ЗДЕСЬ, у каждого сегмента, а не чужим зондом и не
# секундомером: зонд надо не забыть запустить, а секундомер четыре раза подряд
# не смог ответить на вопрос, ради которого его брали.
#
# Часы МОНОТОННЫЕ намеренно: стенные прыгают от NTP, и отрицательная «цена»
# выглядела бы как находка о проводке (тот же выбор, что у ADR-925).

# Порог, выше которого сегмент НАЗЫВАЕТСЯ поимённо. Не вкус: шаг печатает 87 %
# своих строк за первые 6 с, а остаток такта — ~1016 с (замеры #1034/#1036/
# #1037), то есть предмет вопроса живёт в десятках секунд и выше. Порог общий с
# `card_acceptance.PROBE_PRICE_LOUD_S` намеренно: одно и то же слово «дорого» в
# двух отчётах одного шага обязано значить одно и то же.
CENSUS_PRICE_LOUD_S = 30.0


class SegmentLedger:
    """Журнал цены сегментов одного прогона шага 0-офис.

    Часы — ВХОД, а не окружение (`.claude/rules/deployment.md`, приём №1):
    тест передаёт свои и закрепляет обе стороны сравнения, боевой путь берёт
    `time.monotonic`.

    `seconds is None` — ТРЕТИЙ ИСХОД (инв. #17): сегмент НАЧАЛСЯ и не
    завершился. Нулём это не считается и «бесплатно» не читается.
    """

    def __init__(self, clock=None):
        self._clock = clock or time.monotonic
        self.rows: list[dict] = []
        self._t_open = self._clock()

    @contextlib.contextmanager
    def timed(self, name: str, *, kind: str = "census"):
        row = {"segment": name, "kind": kind, "seconds": None, "raised": None}
        self.rows.append(row)
        t0 = self._clock()
        try:
            yield row
        except BaseException as exc:  # noqa: BLE001 — цена падения тоже цена
            row["seconds"] = round(self._clock() - t0, 1)
            row["raised"] = type(exc).__name__
            raise
        else:
            row["seconds"] = round(self._clock() - t0, 1)

    def elapsed(self) -> float:
        """Полный такт шага с момента создания журнала."""
        return round(self._clock() - self._t_open, 1)


def _is_timed_with(node: ast.stmt) -> bool:
    """`with _SEG.timed(...)` — и только он. Проверка по ФОРМЕ ВЫЗОВА, а не по
    подстроке (ADR-333): комментарий со словом `timed` обёрткой не является."""
    if not isinstance(node, ast.With):
        return False
    for item in node.items:
        call = item.context_expr
        if (isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == "timed"
                and isinstance(call.func.value, ast.Name)
                and call.func.value.id == "_SEG"):
            return True
    return False


def census_block_census(path: str | None = None) -> dict | None:
    """Сколько переписей ОБЪЯВЛЕНО в `main()` и сколько из них обёрнуто часами.

    Число берётся ПАРИТЕТОМ С ИСХОДНИКОМ (AST своего же файла), а не литералом
    рядом: литерал был бы меркой, которой сторож мерит сам себя, — ровно тот
    дефект, который измерен у счётных потолков (`CALLER_SUPPLIED_MAX` приехал
    на `main` в дерево, где замер уже был другим).

    Объявлением считается ЛЮБОЙ `try`-блок внутри `main()` — такую форму имеет
    каждая перепись этого шага. Новая перепись, добавленная без часов, попадает
    в `unclocked` НОМЕРОМ СТРОКИ и обязана быть названа вслух, а не пропущена
    молча.

    **Глубина обхода — не вкус, а закрытая слепота.** Первая редакция считала
    только `try` на ВЕРХНЕМ уровне тела `main()`, и у такой мерки была дыра
    ровно в ту сторону, против которой она написана: перепись, завёрнутая в
    любой другой блок (`if True:`, `for`, чужой `with`), выпадала из обоих
    списков — ни «обёрнута», ни «без часов», а просто ИСЧЕЗАЛА из знаменателя.
    Мутация «заменить обёртку часов на `if True:`» пережила бы такую мерку
    молча. Теперь обход идёт по всему телу, а «обёрнута» значит «у блока ЕСТЬ
    предок-обёртка `with _SEG.timed(...)`».

    `None` — разобрать не вышло (третий исход, инв. #17): «объявлений нет» и
    «не прочитали исходник» не одно и то же.
    """
    path = path or os.path.abspath(__file__)
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except Exception:  # noqa: BLE001
        return None
    for node in tree.body:
        if not (isinstance(node, ast.FunctionDef) and node.name == "main"):
            continue
        clocked, unclocked = [], []

        def _walk(stmts, under: bool) -> None:
            for st in stmts:
                here = under or _is_timed_with(st)
                if isinstance(st, ast.Try):
                    (clocked if here else unclocked).append(st.lineno)
                for field in ("body", "orelse", "finalbody"):
                    _walk(getattr(st, field, []) or [], here)
                for handler in getattr(st, "handlers", []) or []:
                    _walk(handler.body or [], here)

        _walk(node.body, False)
        clocked.sort()
        unclocked.sort()
        return {"path": path, "declared": len(clocked) + len(unclocked),
                "clocked": clocked, "unclocked": unclocked}
    return None


def segment_price_lines(ledger: SegmentLedger, *,
                        blocks: dict | None = None) -> list[str]:
    """Строки о ЦЕНЕ сегментов шага 0-офис.

    Три исхода различимы (инв. #17):

    * **измерено** — цена названа у каждого сегмента, напечатан итог, остаток
      такта и поимённо всё, что дороже `CENSUS_PRICE_LOUD_S`;
    * **измерено и ни один не дорог** — итог напечатан, и сказано ВСЛУХ, что
      порога не достиг ни один (молчание здесь читалось бы как «цену не мерили»);
    * **НЕ ИЗМЕРЕНО** с названной причиной — журнал пуст, либо у сегментов нет
      цены вовсе. Смешанный случай тоже назван обоими числами: итог по тем, у
      кого цена есть, И число тех, у кого её нет.

    ОСТАТОК ТАКТА печатается отдельным слагаемым и не прячется: сумма названных
    сегментов меньше полного такта, и выдать первую за второй значило бы
    объявить такт разложенным, когда разложена его часть.
    """
    rows = list(ledger.rows)
    total_tact = ledger.elapsed()
    if not rows:
        return [f"   [{_UNMEASURED}] цена сегментов: журнал пуст — ни один "
                f"сегмент не обёрнут часами. Это НЕ «шаг бесплатен»"]
    priced = [r for r in rows if isinstance(r.get("seconds"), (int, float))]
    blind = len(rows) - len(priced)
    if not priced:
        return [f"   [{_UNMEASURED}] цена сегментов: начато {len(rows)}, "
                f"цены нет НИ У ОДНОГО (ни один не завершился). Это НЕ «бесплатно»"]
    named = sum(float(r["seconds"]) for r in priced)
    head = (f"   цена сегментов шага: названо {named:.1f} с по {len(priced)} "
            f"сегмент{'у' if len(priced) == 1 else 'ам'} из полного такта "
            f"{total_tact:.1f} с")
    if blind:
        head += (f" · БЕЗ ЦЕНЫ ещё {blind} (начат и не завершён — "
                 f"{_UNMEASURED}, не ноль)")
    out = [head]
    rest = total_tact - named
    if rest < 0.05:
        # Сказать это ВСЛУХ обязательно: молчание о нулевом остатке неотличимо
        # от «остаток не считали», а это разные утверждения (инв. #17).
        out.append("   остаток такта вне названных сегментов: 0.0 с — "
                   "такт разложен ПОЛНОСТЬЮ")
    else:
        out.append(f"   остаток такта вне названных сегментов: {rest:.1f} с "
                   f"({(100.0 * rest / total_tact) if total_tact else 0.0:.0f} %) — "
                   f"это НЕ «ничего»: разложена ЧАСТЬ такта, а не весь")
    if blocks is None:
        out.append(f"   [{_UNMEASURED}] сколько переписей ОБЪЯВЛЕНО в `main()` — "
                   f"исходник не разобран; «все обёрнуты» не утверждается")
    elif blocks.get("unclocked"):
        where = ", ".join(f"стр. {n}" for n in blocks["unclocked"])
        out.append(f"   ⚠️ переписей объявлено {blocks.get('declared')}, БЕЗ ЧАСОВ "
                   f"{len(blocks['unclocked'])} ({where}) — их цена "
                   f"{_UNMEASURED}, и это НЕ ноль")
    else:
        n = blocks.get("declared") or 0
        word = ("объявленная перепись" if n % 10 == 1 and n % 100 != 11
                else "объявленных переписей")
        out.append(f"   часами обёрнуты ВСЕ {n} {word} `main()`")
    loud = sorted((r for r in priced if float(r["seconds"]) >= CENSUS_PRICE_LOUD_S),
                  key=lambda r: -float(r["seconds"]))
    if not loud:
        out.append(f"   ни один сегмент не достиг {CENSUS_PRICE_LOUD_S:.0f} с — "
                   f"хвост такта складывается НЕ из названных сегментов")
        return out
    for r in loud:
        share = 100.0 * float(r["seconds"]) / total_tact if total_tact else 0.0
        mark = f" · ПАДЕНИЕ {r['raised']}" if r.get("raised") else ""
        out.append(f"   ⏱ {float(r['seconds']):.1f} с ({share:.0f} % такта) · "
                   f"{r['segment']}{mark}")
    return out


# Исходы §42 (`cio_kill_switch_controls`). Имена держатся здесь строками, а не
# импортом из модуля-производителя: шаг 0-офис читает ОТЧЁТ, а не код, и должен
# печатать его и тогда, когда производитель из этого дерева не импортируется.
_PRESENT, _CONFLATED, _ABSENT = "PRESENT", "CONFLATED", "ABSENT"
_UNCHECKED_KEY = "UNCHECKED"
# Исходы §41 (`cio_auto_execution_limits`). `_ABSENT` и `_UNCHECKED_KEY` общие с
# §42 намеренно: одно и то же слово в двух отчётах обязано значить одно и то же.
_BINDING, _LITERAL, _DECLARED_INERT = "BINDING", "LITERAL", "DECLARED_INERT"

# ЧТО каждая именованная ветка читает у производителя — объявлено ДАННЫМИ, а не
# спрятано в теле ветки, и сверяется с настоящим артефактом на каждом прогоне.
#
# Почему так, а не «проверить ветки глазами». Класс «ветка читает поля, которых
# производитель не пишет» рецидивировал в ЭТОМ файле трижды подряд:
#   * `findings_bridge` — читала файл `findings_bridge.json` и `counts.opened/
#     pending`, которых нет ни у одного производителя (починено циклом #170);
#   * `house_view_gap` — читала `overall` / `counts.critical` / `findings`, а
#     производитель пишет `gaps` / `counts.warn|info|unchecked`, и обязательный
#     шаг печатал «вердикт: None» при ДВУХ реальных расхождениях (#176);
#   * `_health` — читала `stale` / `failing` / `unknown` на верхнем уровне, где
#     их нет: протухший аналитик не был бы назван вовсе (найдено тем же замером).
# Каждый раз это находили вручную и по одной ветке. Объявленная схема + строка
# «СХЕМА РАЗОШЛАСЬ» переводят проверку из «посмотреть внимательно» в измерение,
# которое само краснеет на живых файлах в тот цикл, когда производитель уехал.
#
# Путь с точкой — вложенное поле (`house_view.overall_posture`): у house_view
# всё интересное лежит на втором уровне, и проверка только верхнего уровня
# пропустила бы ровно тот дрейф, ради которого она заведена.
_READ_SCHEMA: dict[str, tuple[str, ...]] = {
    "chief_investment.json": ("house_view.overall_posture", "house_view.conflicts",
                              "house_view.top_opportunities"),
    "_health.json": ("overall", "counts.total", "counts.healthy", "counts.stale",
                     "counts.missing", "counts.unknown_or_corrupt", "analysts"),
    # `shared_read_lever` (ADR-1202) объявлен ЗДЕСЬ намеренно: это и есть
    # проводка сироты `shared_read_door_leverage` к читателю. Чтение, не
    # объявленное схемой, — ровно тот класс, ради которого схема заведена; а
    # пока производитель не отработал с пришедшим кодом, `_schema_gap` сам
    # скажет «исходник новее артефакта» и находкой это не объявит.
    "architecture_conformance.json": ("overall", "counts.critical", "counts.warn",
                                      "counts.aged", "counts.unchecked", "findings",
                                      "shared_read_lever"),
    "house_view_gap.json": ("gaps", "unchecked", "counts.warn", "counts.info",
                            "counts.unchecked"),
    # `censuses` (#524) читает НЕ выжимка этого артефакта, а вердикт об
    # ОТСУТСТВИИ соседнего (`_absent_verdict`): состав ступени переписей — это
    # ответ на вопрос «а бегун вообще пробовал?». Объявлен здесь по общему
    # правилу — чтение, не объявленное схемой, и есть тот класс, ради которого
    # схема заведена. Сегодня он даст «отчёт СТАРОГО ОБРАЗЦА (не находка)», и
    # это правильный ответ: производитель ключ пишет, отчёт произведён раньше.
    "findings_bridge_report.json": ("created", "closed", "deferred", "waiting_hysteresis",
                                    "escalated", "sources_unread", "open_cards", "delivery",
                                    "owner_answer_delivery", "censuses"),
    "loop_retro.json": ("findings", "outcomes_completeness"),
    # Перечень вымерен ПО ВЕТКЕ выжимки, а не по файлу: у артефакта
    # семнадцать верхних ключей, читается десять.
    # ADR-855 (цикл #973): три блока урезания ЧИТАЛИСЬ и не были объявлены —
    # `live_trim_census` с #969 (ADR-850), `trim_shape_census` с #972 (ADR-854),
    # `trim_admissibility_census` появился сейчас. Необъявленный блок молча
    # становится `None` в строке, которую читает оркестратор, и тревоги
    # «СХЕМА РАЗОШЛАСЬ» по нему нет. База храповика при этом НЕ дописана —
    # класс уменьшился на три (инв. #16).
    # ADR-859 (цикл #976): `trim_optimum_census` объявлен В ТОТ ЖЕ ПУШ, которым
    # прибор появился, — именно затем, чтобы не повторить класс выше (три блока
    # читались и были необъявлены три цикла подряд).
    "shadow_trigger_evaluation.json": ("status", "ready_to_arm", "observation_days",
                                      "counts.act", "criteria", "arming_blockade",
                                      "trial_grant_reach", "admissible_size_reach",
                                      "live_trim_census", "trim_shape_census",
                                      "trim_admissibility_census",
                                      "trim_optimum_census",
    # ADR-861 (цикл #978): `trim_size_edge_census` объявлен В ТОТ ЖЕ ПУШ, что и
    # прибор, — тем же порядком, что завёл ADR-859, и ровно затем, чтобы не
    # повторить класс «блок читается и не объявлен» (три цикла подряд до #973).
                                      "trim_size_edge_census"),
    # ADR-526, заказ G86 п. 4. `fails` объявлен вместе с `n_fails` намеренно:
    # число без перечня не говорит, ЧТО именно расходится, а перечень без числа
    # не отличает «нашли ноль» от «поле не пишется».
    # `api_age_h` объявлен вместе с остальными (цикл #742b): ветка выжимки читает
    # ИМЕННО его («снимок …ч · API …ч»), а в перечне его не было — необъявленное
    # чтение не прикрыто тревогой «СХЕМА РАЗОШЛАСЬ» и молча стало бы `None` в
    # строке, которую читает оркестратор. Перечень вымерен по ветке, не по файлу:
    # у артефакта 37 верхних ключей, объявлять надо то, что РЕАЛЬНО читается.
    "site_freshness_report.json": ("ok", "n_fails", "fails", "snapshot_age_h",
                                   "api_age_h", "stale_48h", "site_as_of"),
    # ADR-642, заказ владельца G105 п. 1 — ПЕРВЫЙ из пяти непрочитанных
    # производителей находок, названных ADR-526 поимённо. Перечень ВЫМЕРЕН у
    # производителя (`summarize()` в `spa_core/monitoring/artifact_freshness.py`),
    # а не списан с живого файла: у отчёта десять верхних ключей, объявлять надо
    # то, что РЕАЛЬНО читает ветка.
    # `n_unchecked` объявлен рядом с `n_stale` НАМЕРЕННО: производитель различает
    # три исхода (`FRESH` · `STALE`/`MISSING` · `UNCHECKED` — отметки времени нет
    # вовсе), и ветка, печатающая одно «протухло N», слила бы «измерено и равно
    # нулю» с «не измерено» (инв. #17) у сторожа, чей единственный предмет —
    # наблюдение свежести.
    # `n_artifacts` — ЗНАМЕНАТЕЛЬ: «4 протухло» без него читается как «4 на весь
    # флот», тогда как реестр свежести ведёт 14 артефактов против 221 пары
    # «агент → артефакт» в конституции. Число без знаменателя неоспоримо.
    "artifact_freshness.json": ("any_stale", "n_stale", "n_unchecked",
                                "n_artifacts", "stale"),
    # ADR-643, заказ владельца G143 п. 1 (хвост ADR-642) — ВТОРОЙ из перечня
    # непрочитанных производителей находок ADR-526. Перечень ВЫМЕРЕН у
    # производителя (`run_watchdog()` в `spa_core/monitoring/watchdog.py`,
    # сборка `report` на строке 346), а не списан с живого файла: у отчёта
    # двенадцать верхних ключей, объявлять надо то, что РЕАЛЬНО читает ветка.
    # Четыре счётчика объявлены ВМЕСТЕ, и это не подача:
    #   * `failures` — та самая находка, из-за которой заказ назвал артефакт;
    #   * `unchecked` — ТРЕТИЙ ИСХОД производителя (`launchctl list` не измерен),
    #     и он у этого сторожа не теоретический: сам docstring watchdog.py
    #     запрещает читать неизмеренный launchd как «страж не загружен». Ветка
    #     без него слила бы «измерено и равно нулю» с «не измерено» (инв. #17);
    #   * `actions` — вмешательство ЕСТЬ находка: `healthy` определён у
    #     производителя как `not actions and not failures and not unchecked`,
    #     поэтому ветка, печатающая одни `failures`, назвала бы спокойным цикл,
    #     в котором план самолечения дважды поднимали из мёртвых;
    #   * `guardians` — ЗНАМЕНАТЕЛЬ: «отказов 0» без числа стражей не имеет
    #     масштаба, а стражей у этого сторожа ровно два (`GUARDIANS`), то есть
    #     один отказ есть половина плана самолечения, а не «один из многих».
    # `alerts_attempted`/`alerts_delivered`/`alerts_undelivered`/
    # `alerts_delivery_unmeasured` — трёхзначность ДОСТАВКИ, которую
    # производитель завёл собственным разбором: отказанный политикой push
    # («владельца предупредили») раньше списывался как доставленный. Находка,
    # о которой владелец не узнал, внутри цикла обязана звучать иначе, чем
    # доставленная.
    "watchdog_status.json": ("healthy", "failures", "unchecked", "actions",
                             "guardians", "alerts_attempted", "alerts_delivered",
                             "alerts_undelivered", "alerts_delivery_unmeasured",
                             "stale_minutes_threshold"),
    # ADR-644, заказ владельца G144 п. 1 (хвост ADR-643) — ТРЕТИЙ из перечня
    # непрочитанных производителей находок ADR-526, и предпоследний в нём.
    # Перечень ВЫМЕРЕН у производителя (`run()` в
    # `spa_core/monitoring/tracker_status_sentinel.py`, сборка `report`), а не
    # списан с живого файла: у отчёта тринадцать верхних ключей, объявлять надо
    # то, что РЕАЛЬНО читает ветка.
    #   * `critical` — та самая находка, из-за которой заказ назвал артефакт:
    #     «неатрибутированный уход из `needs-owner`» означает, что вопрос
    #     владельцу исчез из очереди, не будучи закрытым владельцем (авария
    #     09.08, инв. #14);
    #   * `warn` — вторая тяжесть: переход объяснён никем, но вопрос владельца
    #     не терялся. Ветка, печатающая одни `critical`, назвала бы спокойным
    #     трекер, в котором статусы переписал неизвестный писатель;
    #   * `unchecked` — ТРЕТИЙ ИСХОД производителя, и он у ЭТОГО сторожа
    #     основной по построению: нет предыдущего снимка ⇒ переходы измерить
    #     не с чем вовсе, и `critical: 0` тогда значит «не смотрели», а не
    #     «чисто». Производитель сам поднимает вердикт до `UNCHECKED`
    #     (fail-CLOSED), и ветка без этого ключа слила бы «измерено и равно
    #     нулю» с «не измерено» (инв. #17) у сторожа, чей предмет — САМО
    #     наблюдение переходов;
    #   * `unattributed` — поимённо: какая карточка и из какого статуса в какой
    #     ушла. Счётчик без имён не даёт разобрать находку, а разбирать её
    #     обязан цикл;
    #   * `cards_seen` и `transitions` — ДВА ЗНАМЕНАТЕЛЯ, и они разные.
    #     «критических 1» без числа ПЕРЕХОДОВ не имеет масштаба (один из одного
    #     или один из сорока — разные вещи), а число переходов без числа
    #     КАРТОЧЕК не отличает тихий трекер от непрочитанного каталога: замер
    #     08.10 — 762 карточки при 0 переходов;
    #   * `vanished` — карточка пропала из трекера ЦЕЛИКОМ. Производитель не
    #     считает её ни в `transitions`, ни в `findings`, и собственная печать
    #     сторожа (`_print`) её не выводит ВОВСЕ — то есть полное исчезновение
    #     вопроса владельцу сегодня не доезжает ни до одного читателя. Это
    #     тяжелее любого перехода: у перехода хотя бы остаётся карточка.
    # `appeared` намеренно НЕ объявлен: рождение карточек — штатный рост
    # очереди, а объявлять как читаемое то, что ветка не печатает, и есть тот
    # самый второй дом (ADR-513) — расхождение с производителем тогда меряется
    # о поле, которое никому не нужно.
    "tracker_status_sentinel.json": ("verdict", "critical", "warn", "unchecked",
                                     "unattributed", "cards_seen", "transitions",
                                     "vanished"),
    # ADR-645, заказ владельца G145 п. 1 (хвост ADR-644) — ПОСЛЕДНИЙ из перечня
    # непрочитанных производителей находок ADR-526, и заказ сам предупредил, что
    # замер пункт ПОВЕРНЁТ. Так и вышло: перечень называл
    # `data/uptime_prev_state.json`, а это служебное состояние ПИСАТЕЛЯ
    # (дедуп-отметки тревог; единственный его законный читатель — сам писатель
    # на следующем такте, и объявить его потребителем значило бы завести цикл
    # `producer == consumer`). Непрочитанным оказался ОТЧЁТ агента —
    # `data/uptime_status.json`, которого не было в `artifacts[]` конституции
    # ВООБЩЕ, то есть шаг 0-офис его не открывал ни разу.
    #
    # Перечень ВЫМЕРЕН у производителя (`run_all_checks()` в
    # `spa_core/monitoring/uptime_monitor.py`, сборка `result`), а не списан с
    # живого файла: у отчёта ровно три верхних ключа, и все три читаются.
    #   * `all_ok` — вердикт производителя. Объявлен ВМЕСТЕ со знаменателями
    #     ниже намеренно: он посчитан НЕ по всем проверкам (см. `checks`), и
    #     печатать его одного значило бы выдать «всё хорошо» о населении,
    #     которое читатель не видел;
    #   * `ts` — отметка времени производства. Это ЕДИНСТВЕННАЯ отметка файла
    #     (`generated_at` производитель не пишет вовсе) И она в ЭПОХЕ, а не в
    #     ISO — поэтому у артефакта есть и строка `_TS_FIELD`, и строка
    #     `_TS_UNIT`; обе вымерены у производителя, см. комментарии там;
    #   * `checks` — сами проверки, 23 штуки на замер 08.10. Находка живёт
    #     ИМЕННО здесь и поимённо: `running: false` у launchd-агента и
    #     `ok: false` у не-launchd проверки. Вложенные ключи (`running`, `ok`,
    #     `method`, `error`, `age_seconds`, `stale_hours`) в перечень
    #     путями НЕ вносятся, и это ЗАМЕР, а не недосмотр: набор ключей
    #     `checks` ДИНАМИЧЕСКИЙ (одно имя на каждую наблюдаемую службу,
    #     `LAUNCHD_SERVICES`), поэтому путь `checks.launchd_weekly_backup`
    #     краснел бы от переименования службы, а не от дрейфа схемы — то есть
    #     сторож сообщал бы о другом событии, чем называется.
    "uptime_status.json": ("all_ok", "ts", "checks"),
    # ADR-240. `should_rebalance` объявлен НАМЕРЕННО рядом с `verdict` и
    # `unmeasured`: до цикла #500 файл нёс ТОЛЬКО первое поле, и `false` в нём
    # читалось как «повода нет», хотя все пять проверок отвечали из пустоты.
    "rebalance_trigger.json": ("should_rebalance", "triggered", "unmeasured",
                               "verdict", "checks", "checked_at"),
    # ADR-806. `closure_drift.tracker` объявлен ОТДЕЛЬНЫМ ключом рядом с
    # `closure_drift`: оси у них разные (журнал моста против знаменателя
    # очереди), и замер #929 — 0 находок по первой при 41 по второй. Отсутствие
    # ключа — вопрос объявленной схемы, а не своей строки читателя: своя строка
    # краснела бы на здоровом контуре каждый цикл до следующего такта
    # производителя (ложная тревога, снятая #248).
    "loop_health.json": ("open_cards", "recurrences_total", "cards_fate",
                         "latency_finding_to_card", "latency_card_to_close",
                         "note", "closure_drift", "closure_drift.tracker"),
    "code_sync_status.json": ("timestamp", "result", "detail", "origin_main",
                             "files_changed", "retired_instructions", "retired_code"),
    "adapter_feed_divergence.json": ("overall", "counts.critical", "counts.warn",
                                     "counts.info", "counts.unchecked", "findings",
                                     "unchecked", "compared_protocols",
                                     "history.status", "history.by_key",
                                     "history.blind_snapshots", "history.window_truncated"),
    "apy_composition.json": ("overall", "counts.critical", "counts.warn",
                            "counts.unchecked", "observed_adapters", "findings",
                            "unchecked", "book_note", "history.status",
                            "history.by_adapter", "history.covered_days",
                            "history.window_truncated", "history.blind_snapshots"),
    "pool_identity_collision.json": ("overall", "counts.critical", "counts.warn",
                                    "counts.info", "counts.unchecked", "keys_compared",
                                    "collisions", "unreachable_refusals", "findings",
                                    "unchecked"),
    # §49 ТЗ CIO. `runs` объявлен НАМЕРЕННО рядом с вердиктом: «воспроизводимо»
    # на 3 прогонах и на 100 — разной силы утверждение, и отчёт, не называющий
    # число, читался бы как дословный опыт владельца, которым он не является.
    "decision_reproducibility.json": ("overall", "counts.critical", "counts.warn",
                                      "counts.info", "counts.unchecked", "runs",
                                      "subjects_measured", "measurements",
                                      "findings", "unchecked"),
    # §12/§49 ТЗ CIO. `unmeasured_capital_pct` объявлен рядом с вердиктом
    # НАМЕРЕННО: разбавление считается делением на TVL, и доля книги, стоящей на
    # литеральном знаменателе, — не деталь, а граница применимости всего отчёта.
    "marginal_apy_at_size.json": ("overall", "counts.critical", "counts.warn",
                                  "counts.info", "counts.unchecked",
                                  "unmeasured_capital_pct", "measurements",
                                  "policy_bound", "scale_ceiling", "findings",
                                  "unchecked"),
    # §49 ТЗ CIO «Costs». `substitution` объявлена рядом с вердиктом НАМЕРЕННО:
    # сам по себе вердикт «CRITICAL» не говорит, В КАКУЮ СТОРОНУ ошибается
    # стоимость, а сторона здесь и есть смысл — заряженная дороже наблюдённой
    # держит книгу неподвижной, то есть ровно та жалоба, с которой начато ТЗ.
    "rebalance_cost_evidence.json": ("overall", "counts.critical", "counts.warn",
                                     "counts.info", "counts.unchecked",
                                     "charged", "substitution", "slippage_check",
                                     "findings", "unchecked"),
    # §49 ТЗ CIO «Forecast accuracy». `population` объявлена рядом с вердиктом
    # НАМЕРЕННО: калибровка, снятая на одном полностью сверенном дне, и она же
    # на тридцати — утверждения разной силы, а вердикт «CRITICAL»/«WARN» их не
    # различает. `gate_relation` — по той же причине, что `substitution` у
    # соседа: сама величина ошибки ничего не решает, решает её отношение к
    # зазору, которым проходит гейт.
    "apy_forecast_accuracy.json": ("overall", "counts.critical", "counts.warn",
                                   "counts.info", "counts.unchecked",
                                   "population", "magnitude", "gate_relation",
                                   "sign_disagreements", "findings", "unchecked"),
    # §38 ТЗ CIO «Historical replay». `population` объявлена рядом с вердиктом по
    # той же причине, что у соседа: прогон, снятый на семи общих днях, и он же на
    # тридцати — утверждения разной силы. `columns` — обе колонки стоимости:
    # вывод, живущий только на заряженном газе, ADR-243 уже опроверг.
    "cio_shadow_replay.json": ("overall", "counts.critical", "counts.warn",
                               "counts.info", "counts.unchecked", "population",
                               "columns", "comparison", "false_rebalances",
                               "missed_opportunities", "findings", "unchecked"),
    # §43 ТЗ CIO «Audit trail». `owner_fields` объявлено рядом с вердиктом
    # намеренно: вопрос владельца — не «сколько находок», а «на какие из ДЕВЯТИ
    # его полей отвечают данные». `identity` — потому что вопрос поставлен через
    # ход, и join по неоднозначному имени отвечает двумя ходами сразу.
    # `reproducibility` (ADR-989) — первая строка §43 «каждое решение должно
    # быть воспроизводимо»: равна ли исполненная книга записанному решению и
    # сколько ступеней цикла переписывают цель, не оставляя записи в трейле.
    "decision_audit_trail.json": ("overall", "counts.critical", "counts.warn",
                                  "counts.info", "counts.unchecked", "population",
                                  "owner_fields", "identity", "snapshot_id_probe",
                                  "reproducibility", "findings", "unchecked"),
    # §47 ТЗ CIO «Failure modes». `tally` объявлен рядом с вердиктом намеренно:
    # вопрос владельца — не «сколько находок», а «на скольких из ДЕСЯТИ
    # названных им деградаций путь решения отказывает». `probes` — потому что
    # «частично» и «отказывает» в отчёте о fail-safe читаются одинаково, а
    # значат разное.
    # ADR-992 (вторая ось §47): ``post_gate`` объявлен рядом с десятью пробами
    # НАМЕРЕННО — артефакт без него читается «ось не измерена», а не «отказ
    # пережил всё» (инв. #17).
    "cio_failure_modes.json": ("overall", "counts.critical", "counts.warn",
                               "counts.info", "counts.unchecked",
                               "conditions_total", "tally", "probes",
                               "thresholds_provenance", "findings", "unchecked",
                               "post_gate"),
    # §44 ТЗ CIO «Explainability». `tally` рядом с вердиктом по той же причине,
    # что у соседа: вопрос владельца — не «сколько находок», а «сколько из
    # ВОСЬМИ названных им фактов объяснение произносит». `control` в схеме
    # обязателен: без пройденного контроля счёт «произносится 2» означает не
    # неполноту объяснения, а неисправность измерителя, и читать его как
    # находку нельзя.
    "cio_explainability.json": ("overall", "counts.critical", "counts.warn",
                                "counts.info", "counts.unchecked",
                                "facts_total", "tally", "control",
                                "subject_book", "books", "explanation_layer",
                                "executed_move",
                                "findings", "unchecked"),
    # §42 ТЗ CIO «Kill switch». `tally` рядом с вердиктом по той же причине,
    # что у соседей: вопрос владельца — не «сколько находок», а «сколько из ТРЁХ
    # названных им органов остановки у него есть». `control` обязателен: без
    # пройденного контроля «есть 1 из 3» означает не нехватку органов, а
    # неисправность измерителя. `separability` отдельно — это ВТОРОЕ требование
    # §42, и слить его с первым значит потерять половину вопроса.
    "cio_kill_switch_controls.json": ("overall", "counts.critical", "counts.warn",
                                      "counts.info", "counts.unchecked",
                                      "controls_total", "tally", "control",
                                      "owner_channel", "controls",
                                      "decision_layer_under_door",
                                      "separability",
                                      # ADR-988: аварийный выход под тримом ADR-850 и
                                      # кандидат органа PAUSE AUTO EXECUTION (взвод).
                                      "trim_under_door",
                                      "pause_auto_execution_candidate",
                                      "findings", "unchecked"),
    # §41 ТЗ CIO «Auto-execution limits». `tally` рядом с вердиктом по той же
    # причине, что у §42: вопрос владельца — не «сколько находок», а «сколько
    # из ДВЕНАДЦАТИ названных им ограничений реально стои́т на пути решения».
    # `control` обязателен: без пройденного контроля «нет 6 из 12» означает не
    # нехватку лимитов, а неисправность измерителя. `surfaces` объявлены рядом
    # НАМЕРЕННО — ограничение может связывать на одной поверхности решения и
    # молчать на другой, и отчёт, не назвавший поверхность, отвечает верно на
    # не тот вопрос.
    "cio_auto_execution_limits.json": ("overall", "counts.critical", "counts.warn",
                                       "counts.info", "counts.unchecked",
                                       "limits_total", "tally", "control",
                                       "surfaces", "declared_policy_fields",
                                       "limits", "findings", "unchecked"),
    # Остаток ADR-250: КТО ЕЩЁ производит цель. `control` в схеме обязателен —
    # без пройденного контроля «принял нарушающую цель» означает не отсутствие
    # ограничения, а неисправность пробы. `live_books` объявлены рядом с
    # вердиктом намеренно: они отвечают на вопрос, теория это или сегодняшнее
    # состояние, и без них отчёт читается как рассуждение о коде.
    "cio_target_producers.json": ("overall", "counts.critical", "counts.warn",
                                  "counts.info", "counts.unchecked", "control",
                                  "enumeration", "producers", "live_books",
                                  "matrix", "findings", "unchecked"),
    # §45 «Architecture constraints». `control` в схеме обязателен по той же
    # причине, что у соседей: без пройденного контроля «концентрации нет»
    # означает не разделение слоёв, а слепую пробу. `llm` объявлен рядом
    # НАМЕРЕННО — достижимость двери и слепота её сторожа отвечают на РАЗНЫЕ
    # вопросы, и отчёт, назвавший только первое, читается как приговор там, где
    # владелец LLM прямо разрешает (explanation layer).
    "cio_architecture_constraints.json": ("overall", "counts.critical",
                                          "counts.warn", "counts.info",
                                          "counts.unchecked", "control",
                                          "responsibilities_declared",
                                          "layers_declared", "concentration",
                                          "llm", "modules_parsed",
                                          "findings", "unchecked"),
    # §46. `stages_declared` объявлен рядом с замером НАМЕРЕННО: без него
    # «ступеней 10/10» нечем прочитать — не видно, ЧТО именно объявлено
    # эквивалентом, и устаревшее объявление стало бы неотличимо от здорового.
    # ADR-991 (третья ось §46): скрытые ступени и порядок. ``rewriters_unmeasured_edges``
    # объявлен рядом со счётом скрытых НАМЕРЕННО — «скрытых 0» при неизмеренном стыке
    # читалось бы как чистота (инв. #17).
    "cio_component_map.json": ("overall", "counts.critical", "counts.warn",
                               "counts.info", "counts.unchecked",
                               "positive_control", "stages_declared", "stages",
                               "stages_present", "stages_total", "edges",
                               "edges_wired", "edges_total", "orchestrators",
                               "hidden_stages", "hidden_stage_sites",
                               "rewriters_unmeasured_edges", "stage_order",
                               "order_inversions", "stages_off_path",
                               "findings"),
    # §48. `knobs` объявлен рядом со счётом НАМЕРЕННО: «ослаблено 1» нечем
    # прочитать без того, КАКОЕ поле и с какого значения — а «не менялось 11»
    # без состава неотличимо от молчания прибора.
    # §5 ТЗ CIO, последняя ступень цепи. `subject` объявлен рядом с вердиктом
    # НАМЕРЕННО: «ступень молчит» и «верифицировать нечего» — разные состояния,
    # и без предмета вторая строка читалась бы как поломка там, где её нет.
    "cio_post_trade_verification.json": ("overall", "counts.critical",
                                         "counts.warn", "counts.info",
                                         "counts.unchecked", "positive_control",
                                         "subject", "stage", "inputs", "content",
                                         "findings"),
    # Заказ #517: существует ли НЕЗАВИСИМОЕ наблюдение исхода книги. `verdict`
    # объявлен рядом со счётчиками намеренно: «независимых 0» и «кандидатов 0» —
    # РАЗНЫЕ состояния, и без списка кандидатов первое читалось бы как «в дереве
    # ничего нет», что измеренно неверно.
    "cio_outcome_independence.json": ("overall", "counts.critical", "counts.warn",
                                      "counts.info", "counts.unchecked",
                                      "positive_control", "verdict", "book",
                                      "identity", "candidates",
                                      "per_candidate_verdict", "findings"),
    # Заказ #518/#519: доходит ли подставленное число до решения о капитале.
    # `measurement.census` объявлен рядом с находками намеренно — население и
    # достижимость это РАЗНЫЕ ответы, и отчёт, назвавший только первое, отвечает
    # верно не на тот вопрос (ловушка 3 заказа).
    "cio_substitution_census.json": ("overall", "counts.critical", "counts.warn",
                                     "counts.info", "counts.unchecked",
                                     "positive_control", "measurement", "findings"),
    # Заказ G5 (ADR-271). `gate_attribution` и `lookahead_control` объявлены
    # рядом с находками намеренно: «какой гейт отказал» и «чей вход его
    # связывает» — РАЗНЫЕ ответы, и отчёт, назвавший только первый, адресует
    # владельца не к той ручке.
    "shadow_blockade_attribution.json": ("status", "named_blockers",
                                         "binding_cause", "material_days",
                                         "gate_attribution", "target_instability",
                                         "lookahead_control", "findings"),
    # Заказ #534. `determinism` и `injection_doors` объявлены рядом с находками
    # намеренно: замер маржи ничего не стои́т, если производитель недетерминирован
    # или возмущение до него не доходит, — и молчать об этих двух опорах значило бы
    # подать число как факт, не назвав, на чём оно держится.
    "target_stability.json": ("status", "determinism", "injection_doors",
                              "capital_on_noise_decided_usd", "protocols",
                              "unmeasured", "findings"),
    # Заказ #535. `by_yardstick` и `identity_census` объявлены рядом с находками
    # НАМЕРЕННО. Первый несёт ОБА ярлыка — букву заказа («разрыв в пределах
    # маржи») и ярлык, на который она заменена; отчёт, назвавший один, читался
    # бы как ответ на другой вопрос. Второй — ловушка заказа: тождество пула
    # (ADR-227) и ничья ранжирования разные предметы, и слив их в одну строку
    # закрыл бы вопрос ссылкой на чужую находку.
    "ranking_tie_census.json": ("status", "quantum_pp", "tie_break",
                                "universe_size", "pairs_examined",
                                "by_yardstick", "identity_census",
                                "adjacent_pairs", "capital_moved_by_tie_flips_usd",
                                "unmeasured", "findings"),
    # Заказ #536. `coverage_independence` и `day_axis_control` объявлены рядом
    # с находками НАМЕРЕННО. Первый — ЕДИНСТВЕННАЯ опора прибора: журнал несёт
    # 4–6 ставок в день против 14 ранжируемых, и право реконструировать день
    # держится на том, что счёт от покрытия не зависит; отчёт без него подавал
    # бы серии как измеренные, не сказав, чем они обеспечены. Второй ловит
    # прибор, повторивший снимок одного дня столько раз, сколько в журнале
    # строк. `not_measured_by_design` — то, что замер НЕ мерил (соседство и ход
    # капитала по дням): без этой строки молчание про пару читалось бы как
    # «пара не ничья».
    "ranking_tie_persistence.json": ("status", "quantum_pp",
                                     "coverage_independence", "day_axis_control",
                                     "journal_days", "journal_coverage",
                                     "census_pairs", "pairs", "counts_by_class",
                                     "analytic_vs_measured",
                                     "not_measured_by_design",
                                     "unmeasured", "findings"),
    # Заказ #539 (ADR-290). `criterion` и `readers` объявлены рядом с находками
    # НАМЕРЕННО, и каждый закрывает свой способ соврать. Первый несёт ПРИЧИНУ
    # отсечения, названную мутацией, вместе с её отрицательным контролем:
    # отчёт, показавший одну щель без причины, читался бы как «журнал сломан»,
    # тогда как писатель честно пишет книгу. Второй несёт НАПРАВЛЕНИЕ сдвига у
    # каждого потребителя — без него «вердикт изменился» неотличимо от
    # «потребитель сломается», а это ровно та подмена, на которой первая
    # редакция прибора изготовила ложную находку про четверых.
    # `not_measured_by_design` — то, что замер НЕ мерил (ставки прошлого для
    # непрофинансированных ключей): без этой строки расширенный журнал читался
    # бы как реконструкция истории, чем он не является.
    "decision_journal_coverage.json": ("status", "writer", "determinism",
                                       "ranked", "ranked_live", "gap",
                                       "never_written", "criterion", "readers",
                                       "not_measured_by_design", "findings"),
    # Заказ #540. `capability` объявлено В СХЕМЕ намеренно и рядом с `replay`:
    # без него отрицательный ответ («ни один вердикт не перевернулся») читается
    # как результат, тогда как он вакуумен, пока не показано, что переворот был
    # ДОСТИЖИМ. `live_path` и `replay` — две поверхности с противоположными
    # ответами, и обе обязаны быть на виду: одна названная вместо двух — верный
    # ответ не на тот вопрос. `prior_claim` в схеме потому, что находка прибора
    # есть ОПРОВЕРЖЕНИЕ уже доставленного утверждения, и молча пересматривать
    # чужой вердикт нельзя.
    "decision_record_verdict_sensitivity.json": ("status", "journal_rows",
                                                 "live_path", "replay",
                                                 "capability",
                                                 "rate_spread_observed",
                                                 "prior_claim", "findings"),
    # Заказ #541. `population` и `hit_rate_interval` в схеме обязательны: без
    # них строка «hit_rate = 1.0» читается как свойство МИРА, а не как число,
    # посчитанное на 43 % окна. `parity_control` — потому что при непройденном
    # паритете все остальные числа недействительны, и молчать об этом нельзя.
    # Заказ #586. `answer` и `degraded_days` в схеме обязательны: без них артефакт
    # выродится в одну долю, а заказ спрашивал ПОИМЁННО — на скольких днях
    # знаменателя капитал стоял на наблюдённом и какие дни выпали. `tvl_axis` —
    # потому что молчание про вторую ось читалось бы как «обе сошлись», ровно та
    # подмена, которую ADR-364 нашёл у `feed_coverage.live_pct`.
    "capital_observability_history.json": ("status", "journal_rows", "population",
                                           "axis", "tvl_axis", "answer",
                                           "denominator", "degraded_days",
                                           "provenance_cross_check",
                                           "what_it_does_not_prove", "findings"),
    # Заказ #587/G6. `population` и `per_day` — потому что ответ ПОИМЁННЫЙ: заказ
    # спрашивал не среднюю долю, а на КАКОМ дне ненаблюдённая нога несла весь ход,
    # а на каком — округление. `cross_axis` обязателен: без него «8 отказов» рядом с
    # «3 деградировавшими днями» соседа читается как ошибка одного из двух чисел.
    "unobserved_turnover_dependence.json": ("status", "population", "answer", "axis",
                                            "per_day", "cross_axis", "denominator",
                                            "what_it_does_not_prove", "findings"),
    # Заказ #590/G7. `answer` и `per_day` — потому что ответ ПОИМЁННЫЙ: развилка
    # приказа («наша строка кода или POLLED_ADAPTERS») решается не средней долей, а
    # тем, у КАКОГО дня рычаг лежит у владельца. `twin_keys` обязателен: без него
    # класс `key_mismatch` читается как догадка по виду имени, а он взят у двойной
    # записи. `what_it_does_not_prove` — потому что три класса из четырёх ПОТОЛОК.
    "unobserved_leg_remedy_class.json": ("status", "population", "answer", "per_day",
                                         "twin_keys", "polled_adapters",
                                         "what_it_does_not_prove", "findings"),
    # Заказ #591/G8. `answer` — потому что предмет ответа есть МОЩНОСТЬ знаменателя,
    # и без неё строки сценариев читаются как четыре независимых числа. `scenarios`
    # обязателен целиком: рычаги в ДНЯХ не складываются, и один сценарий без соседей
    # назвал бы цену рычага, которой у него в одиночку нет. Контроли (`canonical_parity`,
    # `capability_control`) — потому что знаменатель тут отбирается ЧУЖИМ правилом, и
    # молчание о сверке с ним неотличимо от сверки, которая не велась.
    "hit_rate_denominator_recovery.json": ("status", "population", "answer", "scenarios",
                                           "canonical_parity", "capability_control",
                                           "levers_are_not_additive",
                                           "writer_verdict_sensitivity",
                                           "what_it_does_not_prove", "findings"),
    # `order_sensitivity` обязателен наравне с ответом: раскладка держится на
    # ОБЪЯВЛЕННОМ порядке цены набора там, где минимальные наборы несравнимы, и
    # доля без цены этого соглашения читается как наблюдение. `per_day` — потому
    # что смена класса есть утверждение о КОНКРЕТНОМ дне, и доля без поимённого
    # перечня не проверяема читателем.
    "remedy_class_single_forward_day.json": ("status", "population", "answer",
                                             "order_sensitivity", "per_day",
                                             "what_it_does_not_prove", "findings"),
    # `answer` и `per_day` обязательны по той же причине, что у соседа: доля без
    # поимённого перечня дней читателем не проверяема. `population` — потому что
    # ответ делится на ТРИ, а не на два (материал · доказанная пустота · не
    # измерено), и счёт исходов пары есть единственное место, где видно, не ушла
    # ли часть предмета в третий исход молча (инв. #17).
    "writer_universe_lever_floor.json": ("status", "population", "answer",
                                         "series_window", "per_day",
                                         "what_it_does_not_prove", "findings"),
    # `per_protocol` обязателен: заказ #597 требует ответа ПОИМЁННО, и доля без
    # перечня имён читателем не проверяема. `book` — потому что цена молчания
    # спрашивается у КНИГИ, а не у списка опрашиваемых, и это разные населения.
    # `admission_rule` — потолок: пустой класс обязан быть ИЗМЕРЕННЫМ нулём.
    "polled_never_observed_census.json": ("status", "population", "answer",
                                          "series_window", "per_protocol",
                                          "book", "admission_rule",
                                          "what_it_does_not_prove", "findings"),
    # `per_leg` обязателен: заказ #598 требует ответа ПОИМЁННО по держащим ногам,
    # а число без имён читателем не проверяемо. `sufficiency_control` — потому что
    # именно он отличает замер от правдоподобного списка держащих.
    "silent_leg_day_price.json": ("status", "population", "subjects", "per_leg",
                                  "answer", "sufficiency_control",
                                  "what_it_does_not_prove", "findings"),
    # `ladder` и `repair_queue` обязательны: заказ #599 требует ответа ТРЕМЯ
    # ступенями и поимённой очередью починок, а одна доля без них читается как
    # план работ. `route_parity` — потому что именно он отличает сведение от
    # арифметики по кругу.
    "criterion_population_floor.json": ("status", "population", "ladder",
                                        "repair_queue", "route_parity", "answer",
                                        "what_it_does_not_prove", "findings"),
    # `gate` и `widening_capability` обязательны: заказ #600 требует ответа ДВУМЯ
    # границами и вердиктом порога на каждой, а нулевая ширина без контроля
    # способности разойтись есть вакуум, а не измеренный ноль.
    "criterion_value_interval.json": ("status", "answer", "gate", "ladder_parity",
                                      "provenance_control", "widening_capability",
                                      "what_it_does_not_prove", "findings"),
    # Заказ #601/G15. `bounds` и `widening_control` обязательны по той же причине,
    # что и у соседа: ответ даётся ДВУМЯ границами, а нулевая ширина без контроля
    # способности разойтись есть вакуум, а не измеренный ноль.
    "act_day_recovery.json": ("overall", "reason", "journal", "bounds", "criterion",
                              "days", "unit_parity", "widening_control",
                              "what_it_does_not_prove"),
    # Заказ #602/G16. `readers` и `act_bounds` обязательны: без первого ответ
    # вырождается в «ключ переименован», а вся находка в том, что починка
    # писателя до критерия НЕ ДОХОДИТ; без второго нет обеих границ.
    "run_identity_key_price.json": ("overall", "reason", "journal", "key_probe",
                                    "migration", "readers", "act_bounds",
                                    "what_it_does_not_prove"),
    # Заказ #603/G17. `heirs` обязателен: без поимённого перечня ответ
    # вырождается в «17 из 20», а вся находка в том, КТО именно раздувается;
    # `whose_outcomes` — вторая половина заказа, и её отсутствие обязано читаться
    # как «не измерено», а не как пустота.
    "heir_all_rows_price.json": ("status", "headline", "stand", "heirs",
                                 "heir_outcomes", "whose_outcomes",
                                 "what_it_does_not_prove"),
    # Заказ #605/G18. Обязательные ключи названы поимённо, потому что ответ
    # состоит из ТРЁХ разных: `values`/`value_outcomes` — что раздувается,
    # `forms` — есть ли форма (и НУЛЕВОЙ КОНТРОЛЬ среди них), `capacity` и
    # `returns_today` — сколько ACT-дней возвращается СЕГОДНЯ и сколько при
    # починенном писателе. Схлопнуть их в один заголовок значило бы продать
    # ёмкость за сегодняшний ноль. `fix_site` — где правку делать, чтобы
    # «отдельно от остальных» осталось правдой.
    "judge_alone_price.json": ("status", "headline", "journal", "values",
                               "value_outcomes", "forms", "returns_today",
                               "capacity", "fix_site", "what_it_does_not_prove"),
    # Заказ #606/G19. Ключи названы поимённо, потому что ответ состоит из ЧЕТЫРЁХ
    # разных: `blocked_days` — население и доля КАПИТАЛА (не оборота), `protocols` —
    # кто даёт причину поимённо, `remedy` — чем это чинится (то самое слово
    # «адаптеров», которое заказ принял, а прибор проверяет), и ДВА числа возврата:
    # `returns_today` (ноль) и `capacity` (десять). Схлопнуть их в один заголовок
    # значило бы продать ёмкость за сегодняшний ноль — либо, наоборот, выдать
    # сегодняшний ноль за приговор рычагу. `sentinel_control` обязателен: без него
    # безразличие ответа к подставленной ставке осталось бы ЗАЯВЛЕНИЕМ.
    "adapter_repair_price.json": ("status", "headline", "journal", "blocked_days",
                                  "protocols", "remedy", "returns_today",
                                  "capacity", "sentinel_control",
                                  "what_it_does_not_prove"),
    # Заказ #607/G20. Ключи названы поимённо, потому что ответ состоит из ТРЁХ
    # разных и ни один не выводится из другого: `gate_subsets` — перебор всех
    # состояний гейтов (а), `decomposition` — счёт на слагаемые (б),
    # `differential` — ACT-дни под каждым входом (в). Схлопнуть их в заголовок
    # значило бы продать «ни одно состояние не закрывает» за «дело в цене» или
    # наоборот. `differential` несёт внутри себя контроль чувствительности: без
    # него ноль ACT-дней был бы неотличим от неподключённого рычага.
    "criterion_sign_price.json": ("status", "headline", "journal", "gate_subsets",
                                  "decomposition", "differential", "findings",
                                  "what_it_does_not_prove"),
    # `composition` — состав цены поимённо (а); `benefit_drift` — основание дней с
    # отрицательной выгодой (б); `cost_level_sweep` — ACT-дни под каждым уровнем
    # цены (в). Схлопнуть их в заголовок значило бы продать «цена есть выход
    # модели» за «цена велика» или наоборот. `cost_level_sweep` несёт внутри себя
    # контроль чувствительности: без него ноль ACT-дней неотличим от уровня,
    # который до судьи не доходит.
    "move_cost_composition_price.json": ("status", "headline", "journal",
                                         "chains_source", "observed_cost_bps",
                                         "composition", "benefit_drift",
                                         "cost_level_sweep", "findings",
                                         "what_it_does_not_prove"),
    # Заказ #609/G22. `zero_is_absent` перечислен ОТДЕЛЬНО от контрфакта
    # намеренно: он отвечает не на вопрос заказа, а на вопрос о САМОМ судье,
    # и свернуть его в контрфакт значило бы потерять находку при первом же
    # отказе контрфакта.
    "swap_existence_price.json": ("status", "headline", "journal",
                                  "cash_asset_source", "asset_resolution",
                                  "existence", "provenance", "counterfactual",
                                  "zero_is_absent", "findings",
                                  "what_it_does_not_prove"),
    # Заказ #610/G23. `occurrence` перечислен ОТДЕЛЬНО от `zero_vs_absent`
    # намеренно: перепись класса и его ЛАТЕНТНОСТЬ — разные утверждения, и
    # свернуть второе в первое значило бы потерять «дошло до решения 0» —
    # единственное, что отделяет найденный дефект от идущего вреда.
    "asset_registry_gap_price.json": ("status", "headline", "journal",
                                      "registry_divergence", "entry_paths",
                                      "unresolved_keys", "blinded_turnover",
                                      "judge_fields", "zero_vs_absent",
                                      "occurrence", "findings",
                                      "what_it_does_not_prove"),
    "hit_rate_selection_bias.json": ("status", "journal_rows", "population",
                                     "hit_rate_as_is", "hit_rate_interval",
                                     "axis_a_horizon", "axis_b_cost",
                                     "axis_c_selection", "combined",
                                     "parity_control", "direction_is_uniform",
                                     "findings"),
    # Заказ #541. `population` и `scenarios` в схеме обязательны: без них строка
    # «G1 поднял 0 дней» читается как «G1 не нужен», тогда как честное чтение —
    # «блокируют ДРУГИЕ ноги, и вот они». `capability_control` — потому что ноль
    # без доказанной способности дать не-ноль вакуум, а не ответ.
    "g1_verdict_recoverability.json": ("status", "journal_rows", "population",
                                       "grant_sets", "scenarios",
                                       "blocking_legs", "parity_control",
                                       "capability_control",
                                       "derivation_cross_check", "findings"),
    # Заказ #543. `attribution` и `per_day` в схеме обязательны: заказ прямо
    # потребовал ответ «по дням и по причинам поимённо, а не одной долей», и
    # артефакт без этих ключей отвечал бы долей. `parity_control` — потому что
    # без сошедшегося паритета классифицированы не те ноги.
    "unevidenced_leg_causes.json": ("status", "journal_rows", "population",
                                    "attribution", "class_counts", "per_day",
                                    "scenarios", "parity_control",
                                    "derivation_cross_check", "findings"),
    # Заказ #546. `pairs` в схеме обязателен по той же причине, что `attribution`
    # у соседа: ответ «проводка или значение» без перечня пар выродится в долю.
    # `wiring_source`/`observation_source` — потому что оба ответа суть
    # утверждения О НОСИТЕЛЕ (объявленная на origin дорога · ОДНОСТОРОННИЙ журнал
    # расхождений), и артефакт без границ носителя читался бы как замер флота и
    # как «фид молчал». `none_coerced_to_empty_control` — потому что без него
    # третий исход неотличим от нуля.
    "leg_provenance_split.json": ("status", "journal_rows", "population",
                                  "class_counts", "pairs", "by_leg",
                                  "wiring_source", "observation_source",
                                  "none_coerced_to_empty_control", "findings"),
    # Заказ #549. `population` и `class_counts` обязательны по той же причине,
    # что у соседа: ответ «минута решает» без населения выродится в лозунг.
    # `movement` — потому что вердикт про вердикт стои́т на РАЗМАХЕ, и без него
    # читателю нечем проверить claim. `sensitivity` отдельно от `movement`
    # намеренно: «двинулось» и «двинулось БОЛЬШЕ МАРЖИ» — разные утверждения,
    # и склеив их мы бы объявили любое мигание решающим цель.
    "snapshot_minute_sensitivity.json": ("status", "journal_rows", "population",
                                         "class_counts", "movement",
                                         "sensitivity", "losses", "findings"),
    # Заказ #550/#551. `population` обязательно по той же причине, что у соседа:
    # ответ «запись видит один снимок» без населения выродится в лозунг. `days`
    # отдельно — потому что вердикт стои́т на ПОИМЁННОМ разборе дня (какой прогон
    # опознан, каким он был по счёту), и артефакт без него нечем перепроверить.
    # `does_not_report` в схеме обязателен намеренно: главный отказ прибора —
    # «сколько теневых целей затёрто, НЕ ИЗМЕРЕНО» — и артефакт, потерявший это
    # поле, читался бы как «затёрто ноль».
    "decision_record_run_identity.json": ("status", "journal_rows", "population",
                                          "days", "findings", "does_not_report"),
    # Заказ #552. `exposure` в схеме обязателен: ответ «что теряет hit_rate» без
    # НАСЕЛЕНИЯ знаменателя выродится в лозунг. `reconstruction_control` — потому
    # что слой движения входа стои́т на реконструкции книги, и артефакт, потерявший
    # её контроль, читался бы как измеренный. `third_outcomes` — потому что главный
    # отказ прибора («вердикты стёртых прогонов не измерены и неизмеримы») есть его
    # ГЛАВНЫЙ результат, и запись без этого поля читалась бы как «потеряно ноль».
    "day_replacement_verdict_loss.json": ("status", "journal_rows", "exposure",
                                          "reconstruction_control",
                                          "subject_distinctness", "days",
                                          "findings", "third_outcomes",
                                          "does_not_report"),
    # Заказ #554. `coverage` в схеме обязателен потому, что ПЕРВЫЙ результат
    # заказа — что носитель РЕАЛЬНО покрывает; артефакт без него выродился бы в
    # долю движения, снятую с чужого населения. `movement_outside_denominator`
    # — потому что это население ДРУГОЕ, и запись, потерявшая эту оговорку,
    # читалась бы как замер знаменателя. `kind_control` — потому что покрытие
    # без совпадения РОДА величин не даёт права на подстановку, и наоборот.
    # `substitution_trap` — потому что запрет на подстановку ряда по дням есть
    # ЗАМЕР, и артефакт без него цитировал бы ADR вместо измерения.
    # `third_outcomes` — главный результат прибора: «не измерено» на N парах;
    # запись без этого поля читалась бы как «не двигалось нигде».
    "intraday_rate_input_movement.json": ("status", "journal_rows", "carrier",
                                          "coverage",
                                          "movement_outside_denominator",
                                          "kind_control", "substitution_trap",
                                          "findings", "third_outcomes",
                                          "does_not_report"),
    # Заказ #555. `run_axis` в схеме обязателен потому, что это единственное,
    # что у трейла ЕСТЬ, и запись, потерявшая его, читалась бы как «носитель
    # ни при чём». `quantity` — потому что это ОТВЕТ на заказ: величины в
    # записи нет, и артефакт без этого поля выродился бы в долю покрытия по
    # запасной поверхности. `censoring` и `resolution` — два запрета,
    # НЕЗАВИСИМЫХ от покрытия: без них читатель решит, что дело в частоте
    # опроса и чинится вперёд. `run_axis_join` — потому что предмет следующего
    # заказа обязан быть виден, а не выведен. `third_outcomes` — главный
    # результат: «не измерено» на N парах; запись без него читалась бы как
    # «не двигалось нигде».
    "audit_trail_rate_input_coverage.json": ("status", "journal_rows", "carrier",
                                             "run_axis", "quantity", "coverage",
                                             "censoring", "resolution",
                                             "run_axis_join", "findings",
                                             "third_outcomes",
                                             "does_not_report"),
    # Заказ #556. `axis_candidates` в схеме обязателен ПЕРВЫМ по существу: на
    # нём стои́т всё остальное, и сам заказ промахнулся именно здесь — назвал ось
    # числом, а число принадлежало другому полю записи.
    # `what_the_stitch_cannot_remove` обязателен потому, что заказ потребовал
    # сказать оговорку ПРЕЖДЕ доли: запись без неё читалась бы как ответ на
    # вопрос о втором входе. `error_rate` — своя цена ошибки правила, включая
    # `out_of_sample_runs`: запас, выведенный из тех же наблюдений, которые
    # правило судит, есть свойство снимка. `transfer_to_denominator` — то, что
    # сшивка РЕАЛЬНО покупает; без него «сшивка состоялась» прочтётся как
    # «второй вход измерим».
    "run_axis_time_stitch.json": ("status", "axis_candidates",
                                  "what_the_stitch_cannot_remove",
                                  "forward_direction", "reverse_direction",
                                  "error_rate", "transfer_to_denominator",
                                  "findings", "does_not_report"),
    # Заказ #557. `independence` в схеме обязателен: без него «16 наблюдений вне
    # носителя» прочтётся как показание второго свидетеля, а свидетель, названный
    # заказом, замером оказался ТЕМ ЖЕ. `run_axis` и `comparable_axis` обязаны
    # стоять порознь: число наблюдений и число пригодных к сравнению — разные
    # величины, и заказ прямо потребовал сказать это прежде, чем называть разницу.
    # Заказ #564 (ADR-327). `stage_ratchet` в схеме ОБЯЗАТЕЛЕН: без него блок,
    # ради которого прибор и стои́т (сколько переписей ступени реально под
    # храповиком контракта), уехал бы к читателю необъявленным — ровно класс A
    # из ADR-325, и тревога «СХЕМА РАЗОШЛАСЬ» его бы не увидела. `consumers`
    # обязателен по той же причине: население по классам и есть первый результат
    # заказа, а не украшение отчёта.
    "census_consumer_census.json": ("status", "counts", "callees", "consumers",
                                    "stage_ratchet", "findings"),
    # Заказ #565. `population` и `blindness` объявлены ОБА и намеренно: население
    # — первый результат заказа, а слепота из него НЕ выводится («строит
    # регуляркой» ≠ «слеп»). Объявить только одно значило бы оставить второе вне
    # тревоги «СХЕМА РАЗОШЛАСЬ» — ровно дефект ADR-325. `other_forms` обязателен
    # тоже: прочие способы получить население считаются ПОРОЗНЬ, и их пропажа из
    # отчёта читалась бы как «их нет».
    "subject_population_census.json": ("status", "counts", "population",
                                       "blindness", "other_forms", "findings",
                                       "advisory"),
    # Заказ #567. `population` — первый результат заказа; `truncation` — ответ
    # на вторую его половину, и из населения он НЕ выводится (литерал, крывший
    # структуру до конца, обрывом не является). `haystack_kinds` объявлен
    # намеренно: им отделяется ловушка №1 («assertIn по списку ключей — не
    # дефект»), и пропажа его из отчёта читалась бы как «такого рода нет».
    "substring_structure_assertions.json": ("status", "counts", "population",
                                            "truncation", "haystack_kinds",
                                            "findings", "advisory"),
    # Заказ #568. `name_sign_vs_measure` объявлен намеренно: им МЕРЯЕТСЯ
    # названная заказом ловушка (признак-по-имени против замера), и пропажа
    # этого ключа из отчёта означала бы, что ловушка снова только пересказана.
    "haystack_origin_census.json": ("status", "counts", "split",
                                    "name_sign_vs_measure", "findings",
                                    "advisory"),
    # Заказ G35 п. 5 (ADR-411). `counts.denominator_of_finding` объявлен
    # НАМЕРЕННО рядом с числителем: знаменатель этой переписи уже вчетверо
    # уже населения (81 из 1447), и отчёт, потерявший его, прочёлся бы как
    # «58 из 1447» — вчетверо слабее правды, ровно та ошибка, которую автор
    # прибора нашёл у себя ДО доставки. `counts.readers_measured` и
    # `counts.unmeasured_causes` — по инв. #17: непозванный читатель обязан
    # быть причиной, а не нулём. `counts.candidate_field_strength` обязателен
    # потому, что сила свидетельства здесь ДЛИНА, а не частота, и перечень
    # полей у читателя УКОРОЧЕН — порядок без длины стал бы утверждением
    # наоборот.
    # `invoked_by` объявлен ЧИТАЕМЫМ (заказ G36 п. 1, ADR-412): звавшего печатает
    # ветка отрисовки, и объявление здесь — единственное, что покраснеет, если
    # проводку признака у производителя однажды снимут. `generated_by` рядом НЕ
    # объявлен намеренно: это константа с именем модуля, она не наблюдение.
    # `counts.day_axis` объявлен ЧИТАЕМЫМ (заказ G113 п. 2, ADR-692): «ряд ли
    # это» печатает та же ветка отрисовки, и объявление здесь — единственное,
    # что покраснеет, если раздел у производителя однажды снимут.
    "list_identity_census.json": ("status", "reason", "invoked_by",
                                  "counts.lists_total",
                                  "counts.outcomes", "counts.singletons",
                                  "counts.scalar_lists_multi",
                                  "counts.denominator_of_finding",
                                  "counts.candidate_fields_outside",
                                  "counts.candidate_field_strength",
                                  "counts.finding_rows",
                                  "counts.truncated_readers",
                                  "counts.unmeasured_causes",
                                  "counts.day_axis",
                                  # `counts.candidate_kind` объявлен ЧИТАЕМЫМ
                                  # (заказ G113 п. 1, ADR-693): РОД кандидата —
                                  # третье число рядом с населением и длиной, и
                                  # печатает его та же ветка отрисовки.
                                  # Объявление здесь — единственное, что
                                  # покраснеет, если раздел у производителя
                                  # однажды снимут: без него перепись отвечала
                                  # бы на вопрос заказа молчанием.
                                  "counts.candidate_kind",
                                  # `counts.candidate_reader_axis` объявлен
                                  # ЧИТАЕМЫМ (заказ G114 пп. 1, 2, ADR-694):
                                  # число РАЗНЫХ ЧИТАТЕЛЕЙ поправляет ровно то
                                  # население, которое печатается строкой выше,
                                  # и отдельного читателя у этой поправки нет.
                                  # Объявление — единственное, что покраснеет,
                                  # если раздел у производителя однажды снимут.
                                  "counts.candidate_reader_axis",
                                  # `counts.candidate_denominator` объявлен
                                  # ЧИТАЕМЫМ (заказ G115 п. 3, ADR-695):
                                  # население, напечатанное строкой выше,
                                  # считано по спискам, где поле ГОДНО, а не
                                  # где оно ЕСТЬ, и разница — единственное
                                  # число, которое говорит, не узко ли мерило
                                  # ADR-503. Объявление здесь — то, что
                                  # покраснеет, если раздел у производителя
                                  # однажды снимут: без него перепись отвечала
                                  # бы на вопрос заказа молчанием, а население
                                  # читалось бы как замер без оговорки.
                                  "counts.candidate_denominator",
                                  # `counts.finding_address` объявлен ЧИТАЕМЫМ
                                  # (заказ G115 п. 1, ADR-696): решение о
                                  # дописывании ИМЕНИ принимается по числам
                                  # выше, а этот раздел отвечает, при чём тут
                                  # имя вообще — часть находок отказана
                                  # свойством глобальной координаты, а не поля,
                                  # и адрес места их разрешает без всякого
                                  # населения. Объявление здесь — то, что
                                  # покраснеет, если раздел у производителя
                                  # однажды снимут: без него перепись отвечала
                                  # бы на вопрос заказа молчанием.
                                  "counts.finding_address",
                                  # `counts.constant_operand` объявлен ЧИТАЕМЫМ
                                  # (заказ G115 п. 2, ADR-697): ось РОДА строкой
                                  # выше печатает вердикт о коде, и читатель
                                  # вправе знать ЦЕНУ её слепоты — сколько мест
                                  # вида «постоянная ⊕ значение» ось не видит
                                  # вовсе и задето ли ими хоть одно имя, о
                                  # котором идёт спор. Объявление здесь — то,
                                  # что покраснеет, если раздел у производителя
                                  # однажды снимут: без него население читалось
                                  # бы как ноль, а решение «не расширять ось»
                                  # осталось бы без числа, которым оно принято.
                                  "counts.constant_operand",
                                  "counts.readers_measured", "advisory"),
    # Заказ G37 п. 2 (ADR-414). `invoked_by` объявлен ЧИТАЕМЫМ по тому же
    # доводу, что у соседа: наблюдение 25.09 идёт ИМЕННО по `entry`, и это
    # объявление — единственное, что покраснеет, если проводку признака у
    # производителя однажды снимут. `counts` обязателен целиком: у ответа
    # числитель (`rest_on_import_bound_door`) без знаменателя (`python_branch`)
    # и без «не приведено» (`unmeasured`, инв. #17) читался бы как доля, тогда
    # как это три разных наблюдения. `unmeasured_causes` — потому что
    # непозванный читатель обязан быть ПРИЧИНОЙ, а не нулём.
    # `doors_that_rewrite_the_answer` объявлен рядом с `doors_free_to_close`
    # намеренно: цена закрытия двери и её отсутствие — разные утверждения, и
    # артефакт, несущий только второе, прочёлся бы как «закрывать всё даром».
    # (ADR-843, заказ G842 п. 2) Перепись измеримости оси РАБОТНИКА. `invoked_by`
    # объявлен ЧИТАЕМЫМ по тому же доводу, что у соседа ниже: это единственное
    # поле, которое покраснеет, если проводку однажды снимут и отметку снова
    # начнёт ставить рука цикла. `env_readable` / `env_blind` / `rows_total`
    # объявлены все три: числитель без знаменателя читался бы как доля, а это
    # три разных наблюдения. `axis_measurable` — вопрос «слепа ли ось целиком»,
    # и ответ на него НЕ выводится из доли: 0 читаемых строк и 7.8 % — разные
    # состояния. `findings` — потому что находка обязана доехать до читателя
    # ПРИЧИНОЙ, а не числом; `status` отличает «измерено и чисто» от находки.
    "worker_axis_census.json": ("status", "invoked_by", "rows_total",
                                "env_readable", "env_blind", "readable_share",
                                "blind_by_class", "axis_measurable", "runs",
                                "findings", "advisory"),
    # (ADR-845, заказ G843 п. 2) Вердикт КОНТРОЛЬНОГО прогона CI — единственная
    # достижимая приёмка полного набора (ADR-844). `verdict` и `conclusion`
    # объявлены ОБА намеренно: `conclusion` вердиктом не является (`failure` стоял
    # у 20 прогонов из 20, а вердикт был `RED` 17 раз и `INCOMPLETE` 3), и
    # артефакт, несущий только второе, прочёлся бы как вердикт. `measured_sha` и
    # `head_sha` — тоже ОБА: у 2 прогонов из 20 они расходятся, и тогда верный
    # вердикт относится к ДРУГОМУ коммиту. `verdict_age_h` рядом с
    # `stale_after_h` — число без порога не отвечает «свеж ли он», а порог без
    # числа не отвечает ни на что. `invoked_by` — единственное поле, которое
    # покраснеет, если проводку однажды снимут и прибор снова начнёт звать рука.
    "ci_control_verdict.json": ("status", "invoked_by", "branch", "verdict",
                                "verdict_age_h", "stale_after_h", "measured_sha",
                                "head_sha", "run", "failed", "shards",
                                "not_obtained", "incomplete_reasons", "totals",
                                "env", "runs_scanned", "in_progress",
                                "findings", "advisory"),
    # (ADR-896) `kind` и `control` стоят РЯДОМ намеренно: род подорожания без
    # контроля среды не решается вовсе, и документ, несущий только первое,
    # прочёлся бы как вердикт. `base`/`later` — ОБА, потому что ответ есть
    # утверждение о ПАРЕ прогонов, и назвать один значило бы не назвать пару.
    "step_time_drift.json": ("status", "invoked_by", "verdict", "kind", "base",
                             "later", "control", "drift", "findings", "applied"),
    "python_reader_clock_doors.json": ("status", "invoked_by", "counts",
                                       "import_bound_doors", "other_doors",
                                       "run_provenance", "provenance_unmeasured",
                                       "doors_that_rewrite_the_answer",
                                       "doors_free_to_close",
                                       "door_price_unmeasured",
                                       "control_arm", "reverse_direction",
                                       "unmeasured_causes", "advisory"),
    # Заказ G39 п. 3 (ADR-415). Перепись гейтов такта. `counts` несёт корзины,
    # `scanned` — размер входа: тождество учёта (`scanned == разобрано +
    # unreadable`) и есть то, что не даёт молча уронить файл. `unreadable`
    # объявлен рядом намеренно — третий исход обязан доехать до читателя, иначе
    # «не разобрали» стало бы неотличимо от «гейта нет».
    # `surface_outside_name_rule` — ширина слепоты правила имени: без неё
    # «нашли одного» прочлось бы как «он один и есть».
    "tact_gate_census.json": ("status", "invoked_by", "counts", "scanned",
                              "rows", "unreadable", "population_rule",
                              "surface_outside_name_rule",
                              "what_it_does_not_prove"),
    # Заказ G41 п. 1 (ADR-417). `classified` объявлено рядом со `scanned` не для
    # красоты: тождество `scanned == classified + unreadable` и есть обещание,
    # что вход нельзя уронить молча, и читатель обязан видеть обе половины.
    # `renamed_copy_surface` — доказанный МИНИМУМ переименованных копий: без
    # него «нашли 14» прочлось бы как «их четырнадцать».
    # Заказ G43 (ADR-419) дописал сюда три поля, и каждое отрисовывается:
    # `remedy_counts` — формы починки (их читает строка [ФОРМА ПОЧИНКИ],
    # заведена #635 и в схему тогда НЕ внесена — дрейф был бы молчаливым);
    # `findings_on_books` — сколько пар осталось на учёте, без него «стало
    # меньше» прочлось бы как «нашлось меньше»; `probe` — покрытие журнала
    # зонда, где протухшая запись возвращает пару НА учёт.
    "rule_second_copy_census.json": ("status", "invoked_by", "counts", "scanned",
                                     "classified", "guards", "executors", "rows",
                                     "unreadable", "population_rule",
                                     "renamed_copy_surface", "remedy_counts",
                                     "findings_on_books", "probe",
                                     # Заказ G99 п. 2 (ADR-572) — ПОДДАННЫЙ
                                     # каждого числа ряда. Объявлен
                                     # обязательным по той же причине: без
                                     # ключа исчезновение шага из артефакта
                                     # прошло бы молча, а «находок 0» стало бы
                                     # неотличимо от «шага нет».
                                     "subject_of_a_series_number",
                                     # Заказ G99 п. 1 (ADR-568) — ПОПРАВКА К
                                     # ЗНАМЕНАТЕЛЮ ряда. Объявлена
                                     # обязательной: без неё исчезновение шага
                                     # из артефакта прошло бы молча, а числа
                                     # ряда снова делились бы на непоправленное
                                     # население.
                                     "sequence_members_of_the_whole_population",
                                     "what_it_does_not_prove"),
    # Заказ G44 п. 1 (ADR-420). `roles` в схеме обязателен: без него «входов
    # 432» прочлось бы как «столько перечней осмотрено», тогда как в население
    # входят только две роли из четырёх. `empty_reachable_without_edit` — та же
    # причина, что у `renamed_copy_surface` у соседа: он отделяет «пустота
    # достижима из дерева без каталога» от «пустоту надо вписать руками».
    "vacuous_guard_census.json": ("status", "invoked_by", "counts", "roles",
                                  "rows", "guards", "inputs", "unreadable",
                                  "empty_reachable_without_edit",
                                  "door_inside_consumer_loop",
                                  "vacuous_and_reachable", "probe_ledger",
                                  "what_it_does_not_prove"),
    # Заказ G764 п. 2 (ADR-765). `books` в схеме обязателен: без него «пустых
    # 1452 из 1588» прочлось бы как свойство всей тени, тогда как у conservative
    # пустых 4 из 138, а весь вес лежит на двух рукавных книгах — и причина у
    # него своя (цель приходит уже решённой книгой дня). `unreadable` — потому
    # что непрочитанная лента есть ТРЕТИЙ исход, а не ноль пустых записей.
    "vacuous_advice_census.json": ("status", "invoked_by", "books", "findings",
                                   "books_measured", "records_total",
                                   "vacuous_records", "unreadable",
                                   "what_it_does_not_prove"),
    # Заказ G765 п. 3 (ADR-766). `factor` и `population` в схеме обязательны:
    # «находок 0» без них прочлось бы как свойство всех читателей, тогда как
    # вердикт выносится ровно на той плотности, которую стенд воспроизвёл, и
    # ровно по тому населению, которое перепись успела позвать. `tally` и
    # `needs_reading` — затем, чтобы «чисто» и «чувствителен, но единицу не
    # назвал» не слились в одно: второе есть перечень к ЧТЕНИЮ, а не зачёт.
    "ledger_day_unit_census.json": ("status", "factor", "population", "tally",
                                    "findings", "needs_reading", "books",
                                    "unmeasured_causes",
                                    "what_it_does_not_prove"),
    # Карточка inbox-u-pribora-perepisi-razborov-lenty-net-ch (ADR-785). `conditions`
    # в схеме ОБЯЗАТЕЛЕН, и это не формальность: `parse_s` есть ВРЕМЯ, и ADR-784
    # измерил цену — 15 суток запаса на спокойной машине против 0 под нагрузкой при
    # темпе, не изменившемся на 0,3 %. Артефакт без условий замера прочёлся бы как
    # утверждение о ЛЕНТЕ там, где это утверждение о МОМЕНТЕ ЗАМЕРА. `rows` — потому
    # что главное число прибора (СРОК до пробоя бюджета) живёт у члена, а не в сводке:
    # «находок 0» без строк не отличить от «ленты не смотрели». `unmeasured` рядом с
    # `findings` — третий исход обязан доехать до читателя отдельным значением
    # (инв. #17), иначе слепой член сольётся с чистым.
    "ledger_parse_census.json": ("status", "generated_at", "conditions", "rows",
                                 "findings", "population", "unmeasured",
                                 "advisory"),
    # Заказ G787 п. 1 (ADR-793). `rows` обязателен: главное число прибора (доля
    # ответа, зависящая от записей старше окна) живёт у члена лестницы, и «находок
    # 0» без строк не отличить от «окон не мерили». `one_day_dependent_share_pct` и
    # `safe_window_days` — ровно те два значения, ради которых прибор написан, и
    # второе обязано доехать СВОИМ значением: `null` значит «безопасного окна НЕТ
    # НИ ОДНОГО», а не «ноль суток» (инв. #17). `baseline` — потому что доля без
    # знаменателя есть доля неизвестно чего.
    "ledger_window_dependency.json": ("status", "generated_at", "ledger", "baseline",
                                      "rows", "one_day_dependent_share_pct",
                                      "safe_window_days", "findings", "advisory"),
    # Заказ G793 п. 1 (ADR-794). `cheapest_opener` в схеме обязателен и обязан
    # доехать СВОИМ значением: `null` значит «НИ ОДИН объявленный рецепт не
    # открыл окна», а не «рецептов не было» (инв. #17). `rows` — потому что
    # цена без лестницы рецептов есть цена неизвестно чего, а разность соседних
    # строк и есть цена ОДНОГО вида записи.
    "ledger_resnapshot_price.json": ("status", "generated_at", "ledger", "baseline",
                                     "rows", "cheapest_opener",
                                     "cheapest_added_mb_per_day",
                                     "cheapest_safe_window_days", "findings",
                                     "advisory"),
    # Заказ G800 п. 2 (ADR-801). `population` обязателен и обязан доехать СВОИМ
    # значением: `null` значит «списков не считали вовсе» (лента не прочитана или
    # сцена не воспроизвела живую вершину), а не «списков ноль» — инв. #17.
    # `carriers` и `unmeasured_lists` — ровно те два перечня, ради которых прибор
    # написан: первый есть возврат класса ADR-799, второй — часть ответа, пробой
    # не покрытая. `unexercised_declarations` в схеме потому, что это ТРЕТИЙ исход
    # объявления (не задействовано ≠ не защищает), и схема, его потерявшая, унесла
    # бы вместе с ним сам запрет сливать два состояния в находку.
    # `invoked_by` (заказ G801 п. 2) объявлен НАРАВНЕ с `generated_at`: отметка
    # говорит КОГДА, запись о звавшем — КТО, и без второй первая не отвечает на
    # вопрос «принадлежит ли прогон ступени моста» ни при каком своём значении
    # (ADR-411). Артефакт образца `/1` этого поля не несёт — и сторож схемы
    # обязан сказать об этом вслух, а не прочитать молчание как ответ.
    "answer_list_order.json": ("status", "generated_at", "invoked_by", "entries",
                               "population", "permutations", "lists", "carriers",
                               "unmeasured_lists", "findings",
                               "unexercised_declarations", "unmeasured_reason"),
    # Заказ G92 п. 2 (ADR-543). `stage_population` в схеме обязателен: без него
    # «зелёных по построению 1» прочлось бы как «во всём наборе один», тогда как
    # население СТУПЕНИ урезано до одного файла проб, а полный замер стои́т часа
    # и зовётся рукой. `decisions_reached` и `noise_control` — по той же причине:
    # замер без них неотличим от замера, ничего не вычислившего.
    "green_by_construction_census.json": ("status", "counts", "rows",
                                          "test_files", "stage_population",
                                          "decisions_total", "decisions_reached",
                                          "forced_runs", "noise_control"),
    # Заказ G93 п. 2 (ADR-545). `trees_measured` в схеме обязателен: «место
    # приёмки решает у 6 критериев» без перечня измеренных деревьев не значит
    # ничего — вердикт дифференциальный, и население дифференциала есть часть
    # ответа. `acceptance_tree` обязателен по той же причине: отсутствие поля
    # прочлось бы как «дерева нет», тогда как это ДВА разных исхода (названо
    # одно дерево · счёт равный, старшинство НЕ ИЗМЕРЕНО).
    "acceptance_tree_capability.json": ("status", "counts", "rows",
                                        "trees_measured", "acceptance_tree",
                                        "answered_by_tree", "findings"),
    # ADR-918. `repo_root` и `repo_history` в схеме ОБЯЗАТЕЛЬНЫ: вердикт о
    # происхождении коммита есть утверждение о КОНКРЕТНОМ клоне, и усечённый
    # клон отвечает на него неверно МОЛЧА (замер #1031: прод-клон держит 252
    # коммита из 28 011). Отсутствие поля прочлось бы как «спросили у полной
    # истории», то есть ровно как та ложь, против которой прибор написан.
    "acceptance_tree_lineage.json": ("status", "counts", "rows", "repo_root",
                                     "repo_history", "trees_declared",
                                     "measure_carriers", "invoked_by",
                                     "findings"),
    # ADR-923. `lineage_repo` в схеме ОБЯЗАТЕЛЕН по той же причине, что
    # `repo_root` у соседа выше: «коммита нет в полном клоне» есть утверждение о
    # КОНКРЕТНОМ клоне, и усечённый отвечает на него неверно МОЛЧА (замер #1036:
    # из 40 кандидатов усечённого прод-клона ЛОЖНЫХ 21). Без поля отчёт
    # прочёлся бы как ответ полной истории. `fresh_base_lag_max` обязателен,
    # потому что «свежих 0» при пороге 0 и при пороге 100 — РАЗНЫЕ утверждения.
    # `flight_tally` обязателен с ADR-924: «в полёте 0» при НЕЗАДАННОМ третьем
    # вопросе и при заданном — РАЗНЫЕ утверждения, и без поля читатель не
    # отличит «спросили и улик нет» от «не спрашивали вовсе».
    "orphan_sweep.json": ("state", "tally", "rows", "lineage_repo",
                          "lineage_rejected", "fresh_base_lag_max",
                          "invoked_by", "candidates", "flight_tally"),
    # Заказ G93 п. 3 (ADR-547). `tact_floor_hours` в схеме обязателен: ТАЛЛИ
    # без такта-пола читается как вердикт о сегодняшнем мире, а он вердикт о
    # мире НА МОМЕНТ прогона — и момент этот обязан иметь срок. `verdict` и
    # `callers_calling` обязательны по той же причине: «сводку зовут» и «сводку
    # зовут в её такте» суть разные положения дел, и отсутствие поля прочлось
    # бы как первое.
    "s49_tally_tact.json": ("status", "tally", "population", "tact_floor_hours",
                            "tact_floor_set_by", "callers_calling", "verdict",
                            "tally_cost_s", "findings"),
    # Заказ G982 п. 1 (ADR-994): §49 ВТОРОЙ осью — свежа ли ПОВЕРХНОСТЬ, с которой
    # читают приёмку. `input_counts` и `producers` в схеме обязательны: без них
    # «сводка протухла» не отличимо от «один вход опоздал»; `drift` обязателен —
    # «живая не снята» (UNCHECKED) и «живая совпала» суть разные положения дел.
    # ADR-995 (G983 п. 1): `writers` обязателен — «рук нет» и «канал не прочитан»
    # суть разные положения дел, и без поля они неразличимы.
    "s49_surface_freshness.json": ("schema", "overall", "counts.critical", "counts.warn",
                                   "counts.info", "counts.unchecked", "population",
                                   "inputs", "input_counts", "producers",
                                   "fleet_measured", "writers", "tally", "drift", "findings"),
    # Заказ G94 (ADR-549). `unmeasured_causes` в схеме ОБЯЗАТЕЛЕН: «выдерживаем
    # 64» без причин неизмеренных читалось бы как «у остальных всё хорошо», тогда
    # как у 120 артефактов такт не наблюдён ВОВСЕ, и чинится это разным у каждой
    # причины. `verdict` обязателен по той же причине, `window_hours` — потому
    # что окно короче срока делает «нарушений нет» верным ПО ПОСТРОЕНИЮ.
    # `cadence_axis_tally` ОБЯЗАТЕЛЕН с ADR-813 (имя — с ADR-1326: под `cadence_axis`
    # СТРОКА несёт ВЕРДИКТ оси, и одно имя на два рода не давало читателю узнать,
    # что он получил): без него «НЕ выдерживаем 139» читается
    # как 139 недостижимых сроков, а замер 25.10 насчитал таких 69 — у остальных
    # 70 такт срок ДЕРЖИТ и нарушил его один разрыв. Чинятся они разным, и
    # слияние этих двух состояний в одно число и есть то, чем сторож учил себя
    # игнорировать.
    "slo_keepability.json": ("status", "tally", "population", "verdict",
                             "unmeasured_causes", "schedule_axis_tally",
                             "cadence_axis_tally",
                             "window_hours", "findings"),
    # Заказ G94 п. 3 (ADR-550). `places` в схеме ОБЯЗАТЕЛЕН: «прозой 228 из 246»
    # без разбивки по местам читалось бы как одна дыра, тогда как цена у «поле
    # обходится» (заполнить) и «поля нет» (объявить) РАЗНАЯ — за это слияние уже
    # платил ADR-506. `kinds_without_a_prose_parser` обязателен потому, что род
    # привязки без единого читателя и есть ответ на вторую половину заказа;
    # `reader_tally` — потому, что без него асимметрия мерок прозы и поля
    # (разбор против ключа) в контекст не попадает вовсе.
    "prose_binding_census.json": ("status", "population", "on_prose", "places",
                                  "by_kind", "kinds_without_a_prose_parser",
                                  "reader_tally", "verdict", "findings"),
    # Заказ G96 п. 2 (ADR-508). `counts_batteries` обязателен ОТДЕЛЬНО от
    # `counts`: головной ответ заказа — про род «батарея мутаций», и одно
    # число по всему дереву прочлось бы как ответ про батареи, тогда как
    # шесть седьмых населения — простые правщики источника. `undecidable` и
    # `unreadable` обязательны потому, что без них третий исход (членство или
    # разбор НЕ ИЗМЕРЕНЫ) в контекст не попадает вовсе и «находок ноль»
    # становится неотличимо от «искали не той формой».
    "mutation_application_census.json": ("status", "answer", "counts",
                                         "counts_batteries", "sites",
                                         "undecidable", "unreadable", "findings"),
    # Заказ G45 п. 1 (ADR-421). `places` в схеме обязателен по той же причине,
    # что `roles` у соседа: «входов 52» без него прочлось бы как «столько
    # перечней в дереве», тогда как осмотрено 445 мест и 195 из них с
    # НЕВЫЧИСЛЕННЫМ путём — третий исход, а не ноль. `absent_here` отделяет
    # сегодняшнее состояние дерева от латентного риска.
    "call_sourced_input_census.json": ("status", "invoked_by", "doors",
                                       "places", "rows", "guards", "inputs",
                                       "findings", "absent_here", "latent",
                                       "sites_seen", "unresolved_share",
                                       "unreadable", "tree",
                                       "what_it_does_not_prove"),
    # Заказ G49 п. 2 (ADR-427). `runner` в схеме обязателен: без него «вызовов
    # 17» прочлось бы как свойство дерева, тогда как это свойство ОДНОЙ
    # проводки, и её умолчание бюджета решает, у кого перечень режется.
    # `wrapper_depth_exceeded` — по той же причине, что `places` у соседа: он
    # называет ширину слепоты правила глубины, чтобы «не нашли» не читалось
    # как «нет».
    "truncated_input_census.json": ("status", "invoked_by", "runner", "counts",
                                    "rows", "scanned", "call_sites",
                                    "unreadable", "wrapper_depth_exceeded",
                                    "population_rule",
                                    "what_it_does_not_prove"),
    # Заказ G50 п. 2 (ADR-428). `cut_sides` в схеме обязателен: у своей руки
    # сторона разреза — ПОЛЕ вызова, и без неё «срезов 35» прочлось бы как
    # свойство одной проводки. `popen_sites` и `parse_slices` — по той же
    # причине, что `wrapper_depth_exceeded` у соседа: они называют ширину
    # объявленной слепоты, чтобы «не нашли» не читалось как «нет».
    "hand_truncation_census.json": ("status", "invoked_by", "runner", "counts",
                                    "cut_sides", "rows", "scanned",
                                    "call_sites", "unreadable", "popen_sites",
                                    "parse_slices", "uncaptured_sites",
                                    "population_rule",
                                    "what_it_does_not_prove"),
    # Заказ G46 п. 2 (ADR-424). `by_reason` в схеме обязателен: без него
    # «остаток 148» прочлось бы как однородная куча, тогда как причин восемь и
    # они РАЗНОЙ природы — параметр решает зовущий (межпроцедурный разбор),
    # имя ввезено (значение в другом модуле), форма выражения. `by_place`
    # обязателен по той же причине: вычисленный путь, легший в ФИКСТУРУ,
    # входом сторожа не является и население переписи не поднимает.
    "unresolved_path_census.json": ("status", "invoked_by", "unresolved",
                                    "resolved_by_tightening", "still_unresolved",
                                    "by_extension", "by_place", "by_reason",
                                    "marginal_contribution",
                                    "ornament_extensions",
                                    "new_repo_population", "rows", "sites_seen",
                                    "unreadable", "tree",
                                    "what_it_does_not_prove"),
    # Заказ G98 п. 1 (ADR-565). `would_raise_today` и `rides_in_the_record_only`
    # объявлены ОБА и по отдельности намеренно: это ДВА РАЗНЫХ утверждения
    # («писатель незнакомый класс впустил» и «значение едет в записи, а
    # счётчик его не видел»), и слить их в одно число значило бы напечатать
    # выдуманную находку — ровно ту, которую сняла арифметика замера 05.10
    # (189 «падений», которых не было). `record_routes` обязателен по той же
    # причине: без него «не измерено» у дороги записи неотличимо от «чисто».
    # Заказ G103 п. 1 (ADR-594). `refuted_silently` и `refuted_loudly`
    # объявлены ОБА и по отдельности намеренно: у молчаливого опровержения
    # (сосед по label отвечает, кустодиан зелёный) и у громкого (кустодиан
    # краснеет сам) РАЗНОЕ лекарство, и сумма их прячет ровно то, что заказ
    # просил найти. `operand_age_hours` обязателен, потому что ответ есть
    # утверждение о мгновении, когда кустодиан скачивал страницу.
    "declared_source_live_parity.json": (
        "status", "invoked_by", "order", "population", "recorded_probes",
        "outcomes", "label_outcomes", "refuted", "refuted_silently",
        "refuted_loudly", "ambiguous_duplicate_ids",
        "record_names_a_source_the_registry_no_longer_declares",
        "operand_age_hours", "rows", "what_it_does_not_prove"),
    # Заказ G103 п. 2 (ADR-620). Обязательны ОБА числа вреда по отдельности
    # («нигде в дереве» и «только своя сцена») — слить их значило бы потерять,
    # что у второго подтверждение ЕСТЬ и оно поддельное, — И остаток
    # `origin_unresolved`, который в класс НЕ зачтён: молчание о нём читалось
    # бы как чистота.
    "foreign_markup_reader_census.json": (
        "status", "invoked_by", "order", "population", "foreign_population",
        "judged", "unsupported", "refuted", "echoed_by_own_scene",
        "origin_unresolved", "parity_outcomes", "identity_outcomes",
        "loudness_outcomes", "behind_a_module_level_skip",
        "enumerators_out_of_class", "oracle_own_scene_files_excluded",
        "readers", "refuted_rows", "rows", "what_it_does_not_prove"),
    "unknown_class_in_the_artifact.json": (
        "status", "invoked_by", "order", "population",
        "published_population", "outcomes", "unmeasured_reasons",
        "record_routes", "would_raise_today", "rides_in_the_record_only",
        "artifact_constant_is_not_the_address", "oldest_artifact_hours",
        "search_globs", "rows", "what_it_does_not_prove"),
    # Заказ G98 п. 2 (ADR-566). `do_not_sum` и `premise_of_the_order`
    # объявлены ОТДЕЛЬНО от `cross` намеренно: первое — ПРЯМОЙ запрет заказа
    # («складывать два незнания в одно нельзя»), второе — ОПРОВЕРЖЕНИЕ
    # предпосылки самого заказа замером. Выжимка без них напечатала бы
    # клетки и потеряла оба утверждения, ради которых шаг и написан.
    # `neighbour_age_hours` обязателен по той же причине, что у соседа:
    # паритет сверяет СЕГОДНЯШНЕЕ дерево с ВЧЕРАШНИМ замером, и без возраста
    # «сошлось» неотличимо от «сошлось с позавчерашним числом».
    "reachability_of_the_rest.json": (
        "status", "invoked_by", "order", "population",
        "asked_by_the_neighbour", "the_rest", "cross",
        "reader_axis_over_the_rest", "writer_axis_over_the_rest",
        "premise_of_the_order", "do_not_sum", "neighbour_age_hours",
        "named_rows", "blind"),
    # Критерий §49 `Anti-churn` приказа CIO (ADR-480). `blind_spot_demonstrated`
    # объявлен ОТДЕЛЬНО от `status` намеренно: статус говорит про НАСТОЯЩЕЕ
    # (есть ли свежий возврат), слепота гистерезиса — про ПОСТРОЕНИЕ, и она не
    # гаснет от того, что книга неделю стояла. Слить их значило бы позволить
    # тишине погасить структурное утверждение.
    "book_oscillation_census.json": ("status", "criterion", "journal", "policy",
                                     "aliases", "alias_seams", "returns",
                                     "counts", "blind_spot_demonstrated",
                                     "recent", "invisible", "visible",
                                     "turnover_usd_disjoint",
                                     "materiality_usd", "book_scale_usd"),
    # Критерий §49 `Economics` приказа CIO (ADR-484). `cash_explanation`
    # объявлена ОТДЕЛЬНО от `status` намеренно: статус судит НАСТОЯЩЕЕ (есть ли
    # находка на свежей дате), а ось объяснения кэша — утверждение о том, по
    # какой книге объяснение вообще считается, и оно не гаснет от тихого дня.
    "keep_dominance_census.json": ("status", "criterion", "policy", "books",
                                   "findings", "unmeasured_records",
                                   "unroutable_journals", "cash_explanation",
                                   "findings_material", "dominated_by_keep",
                                   "net_negative_missed_by_gate",
                                   "net_negative_caught_by_gate",
                                   "net_gate_unchecked", "fresh_findings",
                                   "records_unmeasured", "dedeployed_usd_max",
                                   "horizon_days"),
    # Критерий §49 `Pre-trade safety` приказа CIO (ADR-487). `freshness_judgeable`
    # объявлен ОТДЕЛЬНО от `status` намеренно: статус судит, было ли второе
    # наблюдение входов, а эта ось говорит, ЕСТЬ ЛИ ЧЕМ судить чрезмерную
    # старость — допуска свежести владелец не объявлял, и «нечем судить» не
    # имеет права выглядеть как «вход свеж».
    "pre_trade_recheck_census.json": ("status", "criterion", "policy",
                                      "findings", "unmeasured_records",
                                      "freshness_judgeable", "tolerance_s",
                                      "executions", "executions_measurable",
                                      "no_recheck", "recheck_present",
                                      "stale_beyond_tolerance",
                                      "records_unmeasured", "ttl_declared_count",
                                      "window_s_min", "window_s_median",
                                      "window_s_max", "freshest_execution",
                                      "gate_readers", "identity",
                                      "chain_rows", "unparsable_lines"),
    # Критерий §49 `Owner visibility` приказа CIO (ADR-488). `books` объявлен
    # отдельно от сводных счётчиков намеренно: сводка говорит СКОЛЬКО предметов
    # не доехало, а действовать можно только по имени книги и предмета.
    # Заказ G38 п. 3 (ADR-498): цена класса «две сессии на одном предмете».
    # `price` и `receipts` объявлены отдельно намеренно: первое говорит, сколько
    # класс уже стоил, второе — почему его никто не остановил, и подменять одно
    # другим запрещено.
    # `doors` и `instruction_doors` объявлены ОТДЕЛЬНО от `receipts` намеренно
    # (заказ G110 п. 2, ADR-681): `receipts` печатает ОДНО число «без
    # квитанции», а оно меряет ДВЕРЬ объявления, не вопрос «спрашивали ли
    # сторожа». Снять их из схемы значило бы позволить производителю перестать
    # разводить двери молча — и заголовочное число снова читалось бы как
    # обвинение сессий в том, что предписывает промпт.
    "duplicate_subject_census.json": ("status", "measured", "order", "base_ref",
                                      "price", "receipts", "doors",
                                      "instruction_doors", "guard_wiring",
                                      "journal"),
    # Заказ G109 п. 2 (ADR-534, измерен ADR-678): виден ли ДВЕРИ предмет захвата
    # — НОМЕР ЗАКАЗА, а не путь карточки. `door` и `population` объявлены
    # отдельно намеренно: первое говорит, есть ли у класса рычаг, второе —
    # сколько он стоил, и подменять одно другим запрещено. Предмет НЕ тот же,
    # что у соседа выше: тот меряет цену в КООРДИНАТАХ.
    "order_subject_census.json": ("status", "measured", "order", "base_ref",
                                  "door", "population", "journal"),
    # Заказ G109 п. 1 (ADR-534, измерен ADR-679): переживает ли ЗАПИСЬ прогона
    # отмену. `door`, `survival` и `price` объявлены ОТДЕЛЬНО намеренно: первое
    # говорит, покрывает ли условие шага путь отмены, второе — чего это стоило в
    # прогонах, третье — чего стоила бы правка в секундах. Подменять одно другим
    # запрещено: именно на подмене цены доводом запрет `always()` и держался.
    "record_survival_census.json": ("status", "measured", "order", "population",
                                    "door", "survival", "price", "outcomes",
                                    "accounting"),
    # Заказ G88 п. 1 (ADR-535): у кого квитанция read-only проверки окажется
    # ЧИТАТЕЛЕМ. Четыре оси объявлены ОТДЕЛЬНО намеренно: «след», «читатель
    # вердикта», «читатель квитанции» и «цена наивного канала» — четыре разных
    # утверждения, и подменять одно другим запрещено (ровно та подмена, на
    # которой заказ стоял двадцать один заказ подряд).
    "claim_guard_receipt_readers.json": ("status", "measured", "order", "applied",
                                        "trace", "verdict_readers",
                                        "receipt_reader", "naive_channel"),
    # Заказ G110 п. 3 (ADR-682): согласны ли ДВЕРИ ЧАСОВ одного поля между собой.
    # Три оси объявлены ОТДЕЛЬНО намеренно: «какие формы принимает каждая дверь»,
    # «кто производит форму записи» и «своя копия формата или взята у двери» —
    # три разных утверждения. Подменять одно другим запрещено: ровно на подмене
    # «равенство литералов = связанность» согласие дверей и держалось.
    "announce_clock_door_census.json": ("status", "measured", "order", "applied",
                                        "answer", "doors", "writers", "binding"),
    # Заказ G110 п. 1 (ADR-684). Перечень взят у ПРОИЗВОДИТЕЛЯ (`build_report`),
    # а не придуман: три оси объявлены ОТДЕЛЬНО, потому что «видит ли читатель
    # канал», «что читатель требует от квитанции» и «во что канал обходится у
    # двери» — три разных утверждения, и подменять одно другим запрещено.
    "receipt_channel_cost.json": ("status", "measured", "order", "applied",
                                  "reader", "reader_field", "answer",
                                  "visibility", "contract", "door"),
    # Заказ G111 п. 1 (ADR-685). Перечень взят у ПРОИЗВОДИТЕЛЯ (`build_report`),
    # а не придуман: ПОЛЬЗА ветви (`benefit`, число соседа ADR-536), её ВРЕД
    # (`harm`, перепроигрывание журнала) и вердикт настоящей ДВЕРИ (`door`) —
    # три разных утверждения, и подменять одно другим запрещено; `cross_check`
    # объявлен отдельно, потому что он отвечает на четвёртый вопрос — «читают ли
    # оба прибора одно население».
    "foreign_done_cost.json": ("status", "measured", "order", "applied",
                               "population", "benefit", "harm", "cross_check",
                               "door"),
    # ADR-686 (заказ G111 п. 2). Перечень взят у ПРОИЗВОДИТЕЛЯ (`build_report`),
    # а не придуман: `causes` несёт доли по ПРИЧИНАМ и по ПИСАТЕЛЮ, `cross_check`
    # объявлен отдельно, потому что отвечает на другой вопрос — «читают ли оба
    # прибора одно население».
    "empty_release_causes.json": ("status", "measured", "order", "applied",
                                  "population", "causes", "cross_check"),
    # ADR-687 (заказ G111 п. 3). Перечень взят у ПРОИЗВОДИТЕЛЯ (`build_report`), а не
    # придуман: `doors` несёт исходы по дверям и по ПРИЧИНАМ «не измерено», `spans` —
    # распределение и атрибуцию, `ladder` — ступени, `sources` — чем именно спрашивали.
    # Четыре раздела объявлены ОТДЕЛЬНО, потому что отвечают на разные вопросы, и
    # подменять один другим запрещено.
    "unannounced_span.json": ("status", "measured", "order", "applied",
                              "population", "doors", "spans", "ladder", "sources"),
    # ADR-688 (заказ G112 п. 1). Разделы объявлены ОТДЕЛЬНО, потому что отвечают на
    # разные вопросы: `doors` — проба и цена КАЖДОЙ двери (включая слепую), `chosen` —
    # какую выбрал прибор, `effective` — какой ступень пойдёт ФАКТИЧЕСКИ, `false_zero` —
    # сколько потерянных координат слепая дверь ПРЯЧЕТ, `declaration` — прочитано ли
    # объявление вообще. Склеить «выбрана» с «фактическая» значило бы потерять случай
    # «объявление не доехало», ровно тот, который и был живым замером.
    "history_door_price.json": ("status", "measured", "order", "applied",
                                "declaration", "doors", "chosen", "effective",
                                "false_zero"),
    # Перечень взят у ПРОИЗВОДИТЕЛЯ (`build_report`), а не придуман: `population` —
    # население по причине конца, `observation` — окно наблюдения (аптайм, объявление
    # системной уборки), `survival` — род числа у каждого дерева, `remaining_window` —
    # вердикт об остатке (НАМЕРЕННО не число), `silent_loss` — такт потери без следа.
    # Склеить `remaining_window` с `silent_loss` значило бы потерять различие «остаток
    # назвать нечем» и «деревья теряются» — это два разных вреда.
    "tree_lifetime_census.json": ("status", "measured", "order", "applied",
                                  "population", "observation", "survival",
                                  "remaining_window", "silent_loss"),
    # Заказ G112 п. 3 (ADR-538), измерен ADR-690. Поля объявлены ПО ПРОИЗВОДИТЕЛЮ:
    # `named_case` — названный заказом случай (и лежит ли он в том же каталоге),
    # `axes` — цена каждой оси ПОРОЗНЬ, `verdict` — ответ на сам заказ. Склеить
    # `axes` с `verdict` значило бы потерять различие «что стоит каждая ось» и
    # «что из этого следует»: первое замер, второе решение.
    "kin_breadth_price.json": ("status", "measured", "order", "reason",
                               "population", "named_case", "axes", "verdict"),
    # Заказ G113 п. 3 (ADR-539, измерен ADR-691). Перечень взят у ПРОИЗВОДИТЕЛЯ,
    # а не придуман: `tally` — счёты трёх исходов, `share_pct` — доли с НАЗВАННЫМ
    # знаменателем, `admitted_names` — что ось говорит про принятые имена,
    # `named_cases` — перемер двух случаев, проверенных ADR-539 человеком.
    # Склеить `tally` с `share_pct` значило бы потерять различие «сколько» и
    # «из скольких»: доля без знаменателя и есть напечатанное число.
    "weak_axis_mapping_origin.json": ("status", "measured", "order", "reason",
                                      "population", "tally", "share_pct",
                                      "admitted_names", "named_cases", "verdict"),
    # ADR-683 (карточка `inbox-ofis-zovet-artefakt-prochitannym-vholost`):
    # у этого артефакта не было НИ ОДНОЙ из трёх строк реестра, поэтому его
    # числа печатала отдельная секция хвоста, а реестр звал файл «ПРОЧИТАН
    # ВХОЛОСТУЮ» и не писал квитанцию. Перечень взят у ПРОИЗВОДИТЕЛЯ
    # (`build_report`), а не придуман: ключа `status`/`measured` этот отчёт не
    # несёт вовсе — объявить их значило бы выдумать расхождение схемы.
    "artifact_stamp_clock_doors.json": ("adr", "order", "applied", "counts",
                                        "rows", "population", "findings_total",
                                        "unmeasured_total", "arms"),
    # Заказ G88 п. 2 (ADR-536): кто и когда ЗАКРЫВАЕТ захват. Четыре оси объявлены
    # ОТДЕЛЬНО намеренно: «кто закрывает», «когда закрывает», «почему остался
    # открытым» и «чего стоил бы срок» — четыре разных утверждения, и подменять
    # одно другим запрещено (на такой подмене заказ стоял двадцать один заказ).
    "claim_release_census.json": ("status", "measured", "order", "applied",
                                  "population", "writers", "latency",
                                  "open_claims", "expiry_ladder"),
    "owner_visibility_census.json": ("status", "criterion", "books",
                                     "books_unreadable", "subjects_total",
                                     "delivered_as_field", "prose_only",
                                     "absent", "subjects_unmeasured",
                                     "recorded_but_not_delivered",
                                     # ADR-489: последний шаг до владельца. Поле,
                                     # доехавшее до выдачи и не читаемое ни одной
                                     # поверхностью, — отдельный исход: обе прежние
                                     # оси на нём зелены.
                                     "delivered_but_not_rendered",
                                     "fields_not_rendered",
                                     "surfaces", "surface_fields",
                                     "neighbour_rates"),
    # Критерий §49 `Risk` приказа CIO (ADR-486). `gate_binding` объявлен ОТДЕЛЬНО
    # от `counts` намеренно: сводный вердикт честно говорит «не определено», когда
    # копии ярлыка спорят, а деньги связывает то, что прочёл ГЕЙТ, и утопить это в
    # оговорке значило бы ответить не на тот вопрос.
    "policy_binding_census.json": ("status", "criterion", "journal", "thresholds",
                                   "threshold_birth", "label_sources", "gate_reads",
                                   "label_disagreement", "tier_unknown", "counts",
                                   "gate_binding", "states", "present",
                                   "latest_violation", "what_it_does_not_prove"),
    # Критерий §49 `Persistence` приказа CIO (ADR-485). `blind_spot_demonstrated`
    # объявлен ОТДЕЛЬНО от `status` по той же причине, что у соседа: статус
    # говорит про НАСТОЯЩЕЕ (есть ли свежий ход с умершим преимуществом), а
    # слепота — про ПОСТРОЕНИЕ (ручки про устойчивость нет ни одной, цены хода
    # в записи нет), и от тишины книги она не гаснет.
    "gain_persistence_census.json": ("status", "criterion", "journal", "series",
                                     "policy", "aliases", "alias_seams", "items",
                                     "counts", "blind_spot_demonstrated",
                                     "blind_spot", "dead", "recent_dead",
                                     "unmeasured", "recent_unmeasured",
                                     "negative_at_move", "oscillation_overlap",
                                     "materiality_usd", "book_scale_usd"),
    "rate_observation_census.json": ("status", "independence", "run_axis",
                                     "comparable_axis", "mechanism",
                                     "outside_denominator", "counts",
                                     "findings", "advisory"),
    # Заказ #544. `per_pair` в схеме обязателен по той же причине, что
    # `attribution` у соседа: ответ «чем закрываема дыра» без перечня пар
    # выродится в долю. `series_provenance_exposure` — потому что наличие
    # материала и его ПРОБА суть разные величины, и артефакт, несущий только
    # первую, читался бы как «починка дешёвая».
    # Заказ #545. `orders` в схеме обязателен: заказ потребовал ОБА порядка
    # снятия стен, и артефакт с одним отвечал бы на «что блокирует сегодня».
    # `expansion_ceiling` — потому что «стена связывает» и «предложенное
    # расширение её снимет» суть РАЗНЫЕ утверждения, и артефакт, несущий только
    # первое, читался бы как приказ править писателя.
    "arming_wall_order.json": ("status", "material_days", "orders",
                               "branch_verdict", "expansion_ceiling",
                               "what_it_does_not_prove", "findings"),
    "journal_backfill_material.json": ("status", "pairs_cut_by_transcription",
                                       "material", "per_pair",
                                       "protocols_without_material",
                                       "series_provenance_exposure",
                                       "what_it_does_not_prove", "findings"),
    # ADR-309 (ответ владельца «Вариант Б»). `grade` в схеме ОБЯЗАТЕЛЕН: без
    # метки пробы артефакт читался бы как «ставки восстановлены», а условие
    # владельца ровно в том, чтобы дописанное никогда не выдавалось за живое.
    # `per_pair` обязателен по той же причине, что у соседа: отказ по паре —
    # именованный исход, а не пропущенная строка.
    "journal_population_backfill.json": ("status", "grade", "owner_answer",
                                         "plan", "per_pair", "counts",
                                         "values_planned", "days_touched",
                                         "what_it_does_not_prove", "findings"),
    "cio_policy_change_procedure.json": ("overall", "counts.critical",
                                         "counts.warn", "counts.info",
                                         "counts.unchecked", "positive_control",
                                         "knobs", "knobs_total", "knobs_relaxed",
                                         "knobs_added", "knobs_unchanged",
                                         "proposals", "homes", "findings",
                                         # ADR-993: вторая ось §48 — обход отказа
                                         # СТУПЕНЬЮ на живых записях; артефакт
                                         # без неё читается «ось не измерена»
                                         "bypass_by_stage"),
    "evidence_staleness.json": ("overall", "action", "reason", "counts.fresh",
                                "counts.soft_stale", "counts.hard_stale",
                                "counts.unknown_age", "counts.unchecked",
                                "usd.fresh", "usd.soft_stale", "usd.hard_stale",
                                "usd.unknown_age", "usd.total", "protocols",
                                "to_derisk", "unchecked", "ladder.soft_stale_h",
                                "ladder.hard_stale_h"),
    "capital_evidence_coverage.json": ("verdict", "verdict_live_track", "population",
                                       "all_books.verdict", "all_books.coverage_pct",
                                       "all_books.books_measured", "all_books.books_unmeasured",
                                       "books",
                                       "capital_coverage_pct", "target_pct",
                                       "baseline_pct", "deployed_usd", "usd.evidenced",
                                       "usd.literal", "usd.unmeasured", "by_protocol",
                                       "adapters_live_pct", "divergence_pp", "unchecked",
                                       "history.status", "history.covered_days",
                                       "history.window_truncated", "history.books_measured",
                                       "history.books_unmeasured", "history.coverage_pct_min",
                                       "history.coverage_pct_max"),
}

# Отметка времени в шапке md-артефакта: `Auto-updated: **2026-08-09 05:44 UTC**`.
_MD_TS_RE = re.compile(r"(20\d\d-\d\d-\d\d)[ T](\d\d:\d\d)(?::\d\d)?\s*UTC")


# КТО пишет каждый артефакт — объявлено данными и СВЕРЕНО тестом с исходником
# (`test_declared_schema_matches_the_live_producer`), а не взято на веру.
#
# Зачем производитель вообще нужен проверке схемы. До #248 «поля нет в файле»
# печаталось как «производитель его не пишет» — два РАЗНЫХ утверждения:
# артефакт, произведённый ДО доставки ключа, не может его содержать, и назвать
# это расхождением значит позвать сессию завести карточку на ИСПРАВНОЕ
# состояние. Живой замер 15.08 17:0xZ: `owner_answer_delivery` приехал с ADR-086
# в 16:0xZ, отчёт моста на диске — от 13:03Z, и обязательный шаг напечатал
# «СХЕМА РАЗОШЛАСЬ … читаем НЕ ТОТ файл» о полностью здоровом контуре. Ровно то
# же было в #204/#205 с блоком `debt`; автор #235 капкан уже НАЗВАЛ и обошёл
# руками (поле `house_view` сознательно не внесено в `_READ_SCHEMA`) — то есть
# обход был, а проверки не было, и следующий добавленный ключ повторял аварию.
# Вторая половина цены: настоящее расхождение печаталось ТЕМИ ЖЕ словами, что
# ложное, — читатель учится игнорировать строку, и сигнал теряется.
_PRODUCER: dict[str, str] = {
    "chief_investment.json": "spa_core/investment_os/agents/chief_investment.py",
    "site_freshness_report.json": "scripts/site_freshness_monitor.py",
    "artifact_freshness.json": "spa_core/monitoring/artifact_freshness.py",
    "watchdog_status.json": "spa_core/monitoring/watchdog.py",
    "tracker_status_sentinel.json": "spa_core/monitoring/tracker_status_sentinel.py",
    "uptime_status.json": "spa_core/monitoring/uptime_monitor.py",
    "_health.json": "spa_core/investment_os/health.py",
    "architecture_conformance.json": "spa_core/monitoring/architecture_conformance.py",
    "house_view_gap.json": "spa_core/monitoring/house_view_gap.py",
    "findings_bridge_report.json": "spa_core/monitoring/findings_bridge.py",
    "loop_retro.json": "spa_core/monitoring/loop_retro.py",
    "loop_health.json": "spa_core/monitoring/loop_health.py",
    "adapter_feed_divergence.json": "spa_core/monitoring/adapter_feed_divergence.py",
    "capital_evidence_coverage.json": "spa_core/monitoring/capital_evidence_coverage.py",
    "pool_identity_collision.json": "spa_core/monitoring/pool_identity_collision.py",
    "decision_reproducibility.json": "spa_core/monitoring/decision_reproducibility.py",
    "marginal_apy_at_size.json": "spa_core/monitoring/marginal_apy_at_size.py",
    "rebalance_cost_evidence.json": "spa_core/monitoring/rebalance_cost_evidence.py",
    "apy_forecast_accuracy.json": "spa_core/monitoring/apy_forecast_accuracy.py",
    "cio_shadow_replay.json": "spa_core/monitoring/cio_shadow_replay.py",
    "decision_audit_trail.json": "spa_core/monitoring/decision_audit_trail.py",
    "cio_failure_modes.json": "spa_core/monitoring/cio_failure_modes.py",
    "cio_explainability.json": "spa_core/monitoring/cio_explainability.py",
    "cio_kill_switch_controls.json": "spa_core/monitoring/cio_kill_switch_controls.py",
    "cio_auto_execution_limits.json": "spa_core/monitoring/cio_auto_execution_limits.py",
    "cio_target_producers.json": "spa_core/monitoring/cio_target_producers.py",
    "cio_architecture_constraints.json": "spa_core/monitoring/cio_architecture_constraints.py",
    "cio_component_map.json": "spa_core/monitoring/cio_component_map.py",
    "cio_policy_change_procedure.json": "spa_core/monitoring/cio_policy_change_procedure.py",
    "cio_post_trade_verification.json": "spa_core/monitoring/cio_post_trade_verification.py",
    "cio_outcome_independence.json": "spa_core/monitoring/cio_outcome_independence.py",
    "cio_substitution_census.json": "spa_core/monitoring/cio_substitution_census.py",
    "shadow_blockade_attribution.json": "spa_core/monitoring/shadow_blockade_attribution.py",
    # Писатель — модуль, а запускатель — `com.spa.daily_cycle` (конституция,
    # SLO 26 ч). Объявлено циклом #966: до него ветка этого артефакта читала
    # ШЕСТЬ полей, не объявив ни одного, и «блока нет» печаталось безусловно —
    # ровно тот класс, ради которого схема и `_absent_verdict` заведены.
    "shadow_trigger_evaluation.json": "spa_core/paper_trading/shadow_trigger_eval.py",
    "target_stability.json": "spa_core/monitoring/target_stability.py",
    "ranking_tie_census.json": "spa_core/monitoring/ranking_tie_census.py",
    "ranking_tie_persistence.json": "spa_core/monitoring/ranking_tie_persistence.py",
    "decision_journal_coverage.json": "spa_core/monitoring/decision_journal_coverage.py",
    "decision_record_verdict_sensitivity.json":
        "spa_core/monitoring/decision_record_verdict_sensitivity.py",
    "hit_rate_selection_bias.json":
        "spa_core/monitoring/hit_rate_selection_bias.py",
    "capital_observability_history.json":
        "spa_core/monitoring/capital_observability_history.py",
    "unobserved_turnover_dependence.json":
        "spa_core/monitoring/unobserved_turnover_dependence.py",
    "unobserved_leg_remedy_class.json":
        "spa_core/monitoring/unobserved_leg_remedy_class.py",
    "hit_rate_denominator_recovery.json":
        "spa_core/monitoring/hit_rate_denominator_recovery.py",
    "remedy_class_single_forward_day.json":
        "spa_core/monitoring/remedy_class_single_forward_day.py",
    "writer_universe_lever_floor.json":
        "spa_core/monitoring/writer_universe_lever_floor.py",
    "polled_never_observed_census.json":
        "spa_core/monitoring/polled_never_observed_census.py",
    "silent_leg_day_price.json":
        "spa_core/monitoring/silent_leg_day_price.py",
    "criterion_population_floor.json":
        "spa_core/monitoring/criterion_population_floor.py",
    "criterion_value_interval.json":
        "spa_core/monitoring/criterion_value_interval.py",
    "act_day_recovery.json":
        "spa_core/monitoring/act_day_recovery.py",
    "run_identity_key_price.json":
        "spa_core/monitoring/run_identity_key_price.py",
    "heir_all_rows_price.json":
        "spa_core/monitoring/heir_all_rows_price.py",
    "judge_alone_price.json":
        "spa_core/monitoring/judge_alone_price.py",
    "adapter_repair_price.json":
        "spa_core/monitoring/adapter_repair_price.py",
    "criterion_sign_price.json":
        "spa_core/monitoring/criterion_sign_price.py",
    "move_cost_composition_price.json":
        "spa_core/monitoring/move_cost_composition_price.py",
    "swap_existence_price.json":
        "spa_core/monitoring/swap_existence_price.py",
    "asset_registry_gap_price.json":
        "spa_core/monitoring/asset_registry_gap_price.py",
    "g1_verdict_recoverability.json":
        "spa_core/monitoring/g1_verdict_recoverability.py",
    "unevidenced_leg_causes.json":
        "spa_core/monitoring/unevidenced_leg_causes.py",
    "journal_backfill_material.json":
        "spa_core/monitoring/journal_backfill_material.py",
    "arming_wall_order.json":
        "spa_core/monitoring/arming_wall_order.py",
    "journal_population_backfill.json":
        "spa_core/monitoring/journal_population_backfill.py",
    "leg_provenance_split.json":
        "spa_core/monitoring/leg_provenance_split.py",
    "snapshot_minute_sensitivity.json":
        "spa_core/monitoring/snapshot_minute_sensitivity.py",
    "decision_record_run_identity.json":
        "spa_core/monitoring/decision_record_run_identity.py",
    "day_replacement_verdict_loss.json":
        "spa_core/monitoring/day_replacement_verdict_loss.py",
    "intraday_rate_input_movement.json":
        "spa_core/monitoring/intraday_rate_input_movement.py",
    "audit_trail_rate_input_coverage.json":
        "spa_core/monitoring/audit_trail_rate_input_coverage.py",
    "run_axis_time_stitch.json":
        "spa_core/monitoring/run_axis_time_stitch.py",
    "rate_observation_census.json":
        "spa_core/monitoring/rate_observation_census.py",
    "census_consumer_census.json":
        "spa_core/monitoring/census_consumer_census.py",
    "subject_population_census.json":
        "spa_core/monitoring/subject_population_census.py",
    "substring_structure_assertions.json":
        "spa_core/monitoring/substring_structure_assertions.py",
    "haystack_origin_census.json":
        "spa_core/monitoring/haystack_origin_census.py",
    "list_identity_census.json":
        "spa_core/monitoring/list_identity_census.py",
    "worker_axis_census.json":
        "scripts/worker_axis_census.py",
    "ci_control_verdict.json":
        "scripts/ci_control_verdict.py",
    "step_time_drift.json":
        "scripts/step_time_drift_run.py",
    "python_reader_clock_doors.json":
        "spa_core/monitoring/python_reader_clock_doors.py",
    "tact_gate_census.json":
        "spa_core/monitoring/tact_gate_census.py",
    "rule_second_copy_census.json":
        "spa_core/monitoring/rule_second_copy_census.py",
    "vacuous_guard_census.json":
        "spa_core/monitoring/vacuous_guard_census.py",
    "vacuous_advice_census.json":
        "spa_core/monitoring/vacuous_advice_census.py",
    "ledger_day_unit_census.json":
        "spa_core/monitoring/ledger_day_unit_census.py",
    "ledger_parse_census.json":
        "spa_core/monitoring/ledger_parse_census.py",
    "ledger_window_dependency.json":
        "spa_core/monitoring/ledger_window_dependency_census.py",
    "ledger_resnapshot_price.json":
        "spa_core/monitoring/ledger_resnapshot_price_census.py",
    "answer_list_order.json":
        "spa_core/monitoring/answer_list_order_census.py",
    "green_by_construction_census.json":
        "spa_core/monitoring/green_by_construction_census.py",
    "acceptance_tree_capability.json":
        "spa_core/monitoring/acceptance_tree_capability.py",
    "acceptance_tree_lineage.json":
        "spa_core/monitoring/acceptance_tree_lineage.py",
    "orphan_sweep.json":
        "spa_core/monitoring/orphan_sweep.py",
    "s49_tally_tact.json":
        "spa_core/monitoring/s49_tally_tact.py",
    "s49_surface_freshness.json":
        "spa_core/monitoring/s49_surface_freshness.py",
    "slo_keepability.json":
        "spa_core/monitoring/slo_keepability.py",
    "prose_binding_census.json":
        "spa_core/monitoring/prose_binding_census.py",
    "mutation_application_census.json":
        "spa_core/monitoring/mutation_application_census.py",
    "call_sourced_input_census.json":
        "spa_core/monitoring/call_sourced_input_census.py",
    "truncated_input_census.json":
        "spa_core/monitoring/truncated_input_census.py",
    "hand_truncation_census.json":
        "spa_core/monitoring/hand_truncation_census.py",
    "unresolved_path_census.json":
        "spa_core/monitoring/unresolved_path_census.py",
    "unknown_class_in_the_artifact.json":
        "spa_core/monitoring/unknown_class_in_the_artifact.py",
    "reachability_of_the_rest.json":
        "spa_core/monitoring/reachability_of_the_rest.py",
    "declared_source_live_parity.json":
        "spa_core/monitoring/declared_source_live_parity.py",
    "foreign_markup_reader_census.json":
        "spa_core/monitoring/foreign_markup_reader_census.py",
    "book_oscillation_census.json":
        "spa_core/monitoring/book_oscillation_census.py",
    "keep_dominance_census.json":
        "spa_core/monitoring/keep_dominance_census.py",
    "policy_binding_census.json":
        "spa_core/monitoring/policy_binding_census.py",
    "gain_persistence_census.json":
        "spa_core/monitoring/gain_persistence_census.py",
    "pre_trade_recheck_census.json":
        "spa_core/monitoring/pre_trade_recheck_census.py",
    "owner_visibility_census.json":
        "spa_core/monitoring/owner_visibility_census.py",
    "duplicate_subject_census.json":
        "spa_core/monitoring/duplicate_subject_census.py",
    "order_subject_census.json":
        "spa_core/monitoring/order_subject_census.py",
    "record_survival_census.json":
        "spa_core/monitoring/record_survival_census.py",
    "claim_guard_receipt_readers.json":
        "spa_core/monitoring/claim_guard_receipt_readers.py",
    "announce_clock_door_census.json":
        "spa_core/monitoring/announce_clock_door_census.py",
    "receipt_channel_cost.json":
        "spa_core/monitoring/receipt_channel_cost.py",
    "foreign_done_cost.json":
        "spa_core/monitoring/foreign_done_cost.py",
    "empty_release_causes.json":
        "spa_core/monitoring/empty_release_causes.py",
    "unannounced_span.json":
        "spa_core/monitoring/unannounced_span.py",
    "history_door_price.json":
        "spa_core/monitoring/history_door_price.py",
    "tree_lifetime_census.json":
        "spa_core/monitoring/tree_lifetime_census.py",
    "kin_breadth_price.json":
        "spa_core/monitoring/kin_breadth_price.py",
    "weak_axis_mapping_origin.json":
        "spa_core/monitoring/weak_axis_mapping_origin.py",
    "artifact_stamp_clock_doors.json":
        "spa_core/monitoring/artifact_stamp_clock_doors.py",
    "claim_release_census.json":
        "spa_core/monitoring/claim_release_census.py",
    "evidence_staleness.json": "spa_core/monitoring/evidence_staleness_monitor.py",
    "apy_composition.json": "spa_core/monitoring/apy_composition.py",
    "rebalance_trigger.json": "spa_core/paper_trading/rebalance_trigger.py",
    # Единственный производитель-СКРИПТ. Ключи он всё-таки пишет питоном —
    # heredoc'ом внутри shell, — поэтому сверка схемы здесь настоящая, а не
    # «неприменима»: разбирает встроенный питон (`_embedded_python`), а не
    # ищет имя ключа подстрокой по shell-тексту.
    "code_sync_status.json": "scripts/code_sync_from_origin.sh",
    # Внесён циклом #528 по замеру, а не по симметрии: ПЯТЬ красных печатей
    # шага («в отчёте нет блока origin_queue / branch_queue / accepted /
    # closed_on_origin_open_here / channel_buttons») спрашивали о судьбе блока,
    # а спросить было НЕ У КОГО — производителя артефакта здесь не значилось,
    # и третий исход («допишет сам») был недостижим ПО ПОСТРОЕНИЮ. Все пять
    # ключей — литералы этого модуля (сверено, по одному вхождению на ключ).
    # На `_schema_drift` строка не влияет: у артефакта нет объявления в
    # `_READ_SCHEMA`, и сверка схемы выходит раньше.
    "owner_decision_pending.json": "spa_core/monitoring/owner_decision_pending.py",
}


# ЧЕМ производитель называет собственное время. Умолчание — `generated_at`;
# отклонения объявляются здесь ДАННЫМИ, а не угадываются перебором ключей.
#
# ЗАЧЕМ. Артефакт, у которого возраст «НЕ ИЗМЕРЕН» ПО ПОСТРОЕНИЮ, — необратимое
# «не измерено» (класс #267): никакое состояние системы не сделает строку
# измеренной, а объявленный в манифесте `slo_hours` становится украшением —
# протухший артефакт неотличим от свежего. Живой замер #467: `code_sync_status.json`
# пишет `timestamp`, и первая же его печать дала «производитель не пишет
# generated_at» при отчёте возрастом шесть минут.
#
# Перебирать «ну хоть какое-нибудь похожее поле» ЗАПРЕЩЕНО намеренно: угаданное
# поле может означать не время производства, а что-то своё, и тогда возраст
# станет уверенно НЕВЕРНЫМ — хуже, чем честно неизмеренным. Здесь только то,
# что сверено с исходником производителя (тест `test_ts_field_matches_producer`).
_TS_FIELD: dict[str, str] = {
    # Свой отметчик времени: слой триггеров пишет `checked_at` (ADR-031).
    # Без этой строки возраст артефакта был бы «НЕ ИЗМЕРЕН» по построению.
    "rebalance_trigger.json": "checked_at",
    "code_sync_status.json": "timestamp",
    # Кустодиан сайта пишет `ts` (ADR-YL-011 / ADR-475). Без этой строки возраст
    # его отчёта был бы «НЕ ИЗМЕРЕН» по построению — и объявление артефакта в
    # офисе стало бы ровно тем украшением, против которого написан заказ G86 п. 4.
    "site_freshness_report.json": "ts",
    # Сторож-над-сторожами пишет `ts` (ADR-643, заказ G143 п. 1). Без этой
    # строки возраст был бы «НЕ ИЗМЕРЕН» ПО ПОСТРОЕНИЮ — то есть шаг 0-офис
    # печатал бы третий исход о величине, которую производитель исправно
    # пишет. Ложное «не измерено» ничуть не лучше ложного нуля: оно учит
    # читателя не верить именно той строке, ради которой всё и объявлено.
    "watchdog_status.json": "ts",
    # Про `tracker_status_sentinel.json` строки здесь НЕТ, и это ЗАМЕР, а не
    # забывчивость (ADR-644, заказ G144 п. 1). Производитель пишет отметку в
    # `generated_at` — ровно то поле, которое `_produced_at` берёт умолчанием,
    # поэтому строка была бы ВТОРЫМ ДОМОМ той же величины (урок ADR-513): два
    # объявления об одном поле расходятся молча, а выигрыша нет ни на грош.
    # Предыдущие три шага этого ряда (ADR-642/643) строку ставили, потому что
    # их производители пишут `ts` и `generated_at` у них нет вовсе; здесь
    # спрошен ПРОИЗВОДИТЕЛЬ, а не предыдущий шаг ряда.
    #
    # Монитор доступности пишет `ts` (ADR-645, заказ G145 п. 1), и
    # `generated_at` у него нет ни одного — то есть без этой строки возраст был
    # бы «НЕ ИЗМЕРЕН» ПО ПОСТРОЕНИЮ. Производитель спрошен тем же порядком, что
    # и у трёх предыдущих шагов ряда: `run_all_checks()` собирает
    # `result = {"all_ok": …, "ts": ts_now, "checks": …}`.
    "uptime_status.json": "ts",
}

#: В каких ЕДИНИЦАХ записана отметка времени. Вопрос ОТДЕЛЬНЫЙ от `_TS_FIELD`
#: («какое поле»), и до ADR-645 его не задавал никто, потому что все объявленные
#: производители писали ISO-строку.
#:
#: Зачем понадобилось. `uptime_monitor.run_all_checks()` пишет `ts = time.time()`
#: — секунды эпохи, а `_parse_ts` разбирает только ISO. Объявить одно поле и
#: промолчать о единице значило бы получить «возраст НЕ ИЗМЕРЕН: ts не разобран
#: (1791432752.24)» на отчёте, которому четыре минуты, — ложный третий исход о
#: величине, которую производитель исправно пишет каждые 300 с. Урок ADR-643
#: сказан дословно: ложное «не измерено» ничуть не лучше ложного нуля.
#:
#: Почему не «разбирать похожее на число везде»: число в поле времени может
#: означать не время (например `20261008` — это дата, записанная целым, и в
#: эпохе она значила бы 1970 год). Поэтому единица ОБЪЯВЛЕНА поимённо и сверена
#: с исходником производителя (тест `test_ts_unit_matches_producer` доказывает
#: AST-ом, что значение ключа происходит от `time.time()`), а разбор эпохи вне
#: объявленного окна правдоподобия отказывает ТРЕТЬИМ ИСХОДОМ, а не считает
#: уверенно неверный возраст.
_TS_UNIT: dict[str, str] = {
    "uptime_status.json": "epoch_seconds",
}

#: Окно правдоподобия для секунд эпохи: 2001-09-09 … 5138-11-16. Границы здесь
#: не для красоты — они и есть защита от «числа, которое не время»: любое
#: календарное число вида `20261008` или счётчик вида `42` окажутся ВНЕ окна и
#: получат честное «не разобран», а не уверенный возраст в полвека.
_EPOCH_MIN, _EPOCH_MAX = 1_000_000_000.0, 100_000_000_000.0


def _produced_at(name: str, data):
    """Отметка времени производства — по объявлению, иначе `generated_at`."""
    if not isinstance(data, dict):
        return None
    return data.get(_TS_FIELD.get(name, "generated_at"))


# О ЧЁМ вынесен вердикт — предмет проверки, в отличие от `_PRODUCER` (кто её
# написал). Два разных вопроса, и до цикла #337 задавался только первый.
#
# Замер #337, живой. 21.08 07:44Z решение ADR-104 сменило в конституции такт
# `com.spa.io_chief_investment` (`interval:86400s → interval:300s`). В прод-дерево
# `architecture/` правка доехала в 19:21Z, а последний отчёт сторожа был
# произведён в 16:19Z — и обязательный шаг 0-офис три часа печатал
# `вердикт: OK (critical=0 warn=0 aged=0 unchecked=0)`. Строка была ПРАВДОЙ о
# прежней конституции и НЕИЗМЕРЕННОСТЬЮ о текущей; отличить одно от другого
# читателю было нечем. Возраст отчёта (5.1ч) на этот вопрос не отвечает: он
# меряет, давно ли сторож ходил, а не сменился ли под ним ПРЕДМЕТ.
#
# Ровно тот же класс, что #222 закрыл для `house_view_gap` (сверка судила по
# снимкам разных тактов) и #235 — для дом-вью (один бюджет на producers с
# тактами в два порядка). Правило класса: зелёный ответ сторожа на СВОЙ вопрос
# никогда не есть ответ на нужный.
#
# Объявлять сюда только то, что действительно измеримо и действительно является
# предметом: артефакт, «предмет» которого — живая система (`data/*`), сюда НЕ
# годится, иначе каждая запись цикла давала бы находку, и строка обесценится.
#
# Второй вход — замер цикла #471 (03.09), ADR-220. Отчёт моста, произведённый
# в 11:46:08Z, печатал по двум карточкам «перенести правку автоматически нечем;
# сделать это вручную из worktree на origin/main». В 16:04:31Z коммит 3425bd28
# (ADR-219) научил перенос везти ровно этот случай — перемерено в 17:2xZ:
# `rebase_card()` строит кандидата для ОБЕИХ. То есть обязательный шаг звал
# человека делать руками то, что машина уже умеет, и отличить «нечем» от «есть
# чем» читателю было НЕЧЕМ. Предмет здесь — не карточки (живое состояние, его
# объявлять сюда нельзя), а САМ РЕШАТЕЛЬ: `card_delivery` — единственный, кто
# отвечает «переносим» или «переносить нечем», и оба отказа отчёта (доставка
# карточек и доставка следа ответа владельца) приходят из него.
_SUBJECT: dict[str, tuple[str, ...]] = {
    "architecture_conformance.json": ("architecture/manifest.json",),
    "findings_bridge_report.json": ("spa_core/monitoring/card_delivery.py",),
}


def _basename(path) -> str:
    """Имя файла карточки для строки отчёта: путь целиком не читаем, а имя — адрес."""
    return os.path.basename(str(path or "")) or "(без имени)"


def _sha256(path: str) -> str | None:
    import hashlib
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        return None


#: ЕЩЁ НЕ ДОЛЖЕН БЫЛ ПЕРЕМЕРИТЬ — третий исход смены предмета (#527).
#: Не «всё хорошо» и не находка: знание отстаёт, и это ОЖИДАЕМОЕ состояние,
#: которое снимет следующий такт производителя.
_NOT_DUE = "ЕЩЁ НЕ ДОЛЖЕН БЫЛ ПЕРЕМЕРИТЬ"


def office_targets(manifest: dict, consumer: str = CONSUMER) -> list[str]:
    """ЧТО офис обязан прочитать — по конституции, а не по списку в голове.

    Вынесено в своё имя заказом G698 п. 3: перечень нужен не только `main()`,
    но и переписи дверей объявления (`spa_core/tests/_office_declaration_doors.py`),
    а второй копии правила отбора здесь быть не должно — разошлись бы молча,
    и перепись мерила бы НЕ ТОТ операнд, которым работает шаг (урок ADR-502).
    """
    return [a["path"] for a in manifest.get("artifacts", [])
            if a.get("status") == "active" and consumer in (a.get("consumers") or [])]


def _producer_tick_hours(name: str, root: str) -> tuple[float | None, str]:
    """Как часто производитель `data/<name>` ОБЯЗАН перемерять свой предмет.

    Возвращает `(часы, чем измерено)`. `None` — такт НЕ ИЗМЕРЕН, и вторым
    элементом идёт причина ИМЕННО та, что случилась: их ПЯТЬ, и они разные
    (манифест не прочитан · артефакта нет в `artifacts[]` · имя объявлено в
    `artifacts[]` НЕСКОЛЬКО раз и какое из них читает офис, сказать нечем ·
    его производителя нет в `agents[]` · расписание в такт не переводится).
    Одна общая причина «не смог» соврала бы читателю о том, где именно
    оборвалось объявление.

    Адрес артефакта берётся у САМОЙ конституции, а не склеивается из имени:
    офис зовёт артефакт базовым именем файла, а объявляет его конституция
    путём, и совпадают они не всегда (см. замер в теле). Быстрый путь
    `data/<имя>` оставлен первым — там, где он попадает, ответ тот же,
    и платить обходом перечня незачем.

    Разбор строки расписания берётся у
    `architecture_conformance.producer_tick_hours` — второго определения того
    же понятия здесь заводить нельзя (правило «одно имя — один объект»).
    Признак ОБЪЯВЛЕННЫЙ, а не выведенный: и `artifacts[].producer`, и
    `agents[].schedule` пишет генератор конституции, а не эта проверка.
    """
    from spa_core.monitoring.architecture_conformance import producer_tick_hours

    mpath = os.path.join(root, "architecture", "manifest.json")
    try:
        with open(mpath, encoding="utf-8") as fh:
            manifest = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        return None, f"конституция не прочитана ({type(exc).__name__})"
    if not isinstance(manifest, dict):
        return None, "конституция не разобрана как объект"
    arts = [a for a in (manifest.get("artifacts") or []) if isinstance(a, dict)]
    rel = f"data/{name}"
    art = next((a for a in arts if a.get("path") == rel), None)
    if art is None:
        # Объявление ЕСТЬ, а адрес у него свой: офис зовёт артефакт ИМЕНЕМ
        # файла (`_READ_SCHEMA`, `_PRODUCER`, `_TS_FIELD` — все ключи
        # базовые), а конституция объявляет его ПУТЁМ, и 13 из 133
        # артефактов офиса лежат не в `data/`, а глубже
        # (`data/investment_os/*.json` — двенадцать, `docs/SYSTEM_BRIEFING.md`
        # — тринадцатый). Склейка `f"data/{name}"` для всех тринадцати
        # отвечала «не объявлен в `artifacts[]` конституции» — причину ЛОЖНУЮ:
        # объявление в конституции есть, такт его производителя объявлен
        # (замер 12.10, заказ G698 п. 3: после разрешения по объявленному
        # пути такт измерим у 13 из 13 — от 0.5 ч у брифинга до 24 ч у
        # аналитиков `io_*`), и третий исход здесь был не «нечем измерить», а
        # «искал не по тому адресу» — ровно инвариант #17 наизнанку, да ещё с
        # обвинением конституции в пробеле, которого у неё нет.
        same = [a for a in arts
                if os.path.basename(str(a.get("path") or "")) == name]
        if len(same) > 1:
            # Неоднозначность — СВОЙ третий исход, а не выбор первого.
            # В конституции сегодня одно такое имя (`latest.json`:
            # `data/investment_cio/` и `data/capital_shadow/`), и офис его не
            # читает — но угадать «наверное этот» значило бы вернуть на то же
            # место уверенно неверный ответ вместо честно неизмеренного.
            where = ", ".join(sorted(str(a.get("path")) for a in same))
            return None, (f"имя {name} объявлено в `artifacts[]` конституции "
                          f"{len(same)} раз(а) ({where}) — какое из объявлений "
                          f"читает офис, сказать нечем")
        if len(same) == 1:
            art = same[0]
            rel = str(art.get("path"))
    if art is None:
        return None, f"{rel} не объявлен в `artifacts[]` конституции"
    label = art.get("producer")
    if not label:
        return None, f"у {rel} в конституции не объявлен производитель"
    agent = next((a for a in (manifest.get("agents") or [])
                  if isinstance(a, dict) and a.get("label") == label), None)
    if agent is None:
        return None, f"производителя {label} нет в `agents[]` конституции"
    tick = producer_tick_hours(agent.get("schedule"))
    if tick is None:
        return None, (f"расписание {label} ({agent.get('schedule')!r}) в такт "
                      f"не переводится")
    return tick, f"schedule {label} = {agent.get('schedule')}"


def _drift_is_a_finding(name: str, *, root: str, art_ts, now) -> tuple[bool, str]:
    """Предмет сменился — это находка (карточка) или ожидаемое отставание?

    Утверждение «про ТЕКУЩИЙ предмет не измерено ничего» ВЕРНО всегда, и
    строка о нём остаётся. Вопрос здесь ДРУГОЙ и решается отдельно: обязан ли
    читатель ДЕЙСТВОВАТЬ. До #527 ответ был один — «находка (карточка)» — при
    ЛЮБОМ расхождении, и 08.09 обязательный шаг говорил это об ИСПРАВНОМ
    контуре: отчёт `architecture_conformance` произведён 06:54Z (возраст 5.0ч)
    при такте производителя `interval:21600s` = 6ч, то есть он ещё не должен
    был отработать, и следующий такт снял бы строку сам.

    Ровно тот же класс, что ADR-261/262 закрыли для ОТСУТСТВИЯ артефакта
    («файла нет» — находка только после того, как производитель отработал).
    Форму контроля там применили к своему поводу и не перенесли на СМЕНУ
    ПРЕДМЕТА — третий случай урока #519 подряд, поэтому перенос сделан на ОБЕ
    ветки `_subject_drift` сразу, а не на ту, на которой нашлось.

    Три исхода:

    * такт объявлен и ещё НЕ прошёл ⇒ **не находка**, `⏳ ЕЩЁ НЕ ДОЛЖЕН БЫЛ
      ПЕРЕМЕРИТЬ`; исход не вечен — он закрывается следующим прогоном
      производителя САМ, без правки кода и без записи в базу;
    * такт объявлен и ПРОШЁЛ ⇒ **находка**: производитель просрочил перемер,
      сам строку уже не снимет;
    * такта нет или вердикт нечем датировать ⇒ **находка** с названной
      причиной. «Не смог измерить» не есть «всё хорошо» (fail-CLOSED,
      инвариант 2), и направление тут важнее: молчание здесь было бы
      fail-OPEN, тише красной строки и потому опаснее.
    """
    if art_ts is None:
        return True, (f"вердикт нечем датировать ({_UNMEASURED}), поэтому "
                      f"сказать, перемерит ли производитель предмет сам, НЕЧЕМ.")
    tick, why = _producer_tick_hours(name, root)
    if tick is None:
        return True, (f"такт производителя {_UNMEASURED} — {why}; перемерит "
                      f"ли он предмет сам, сказать нечем.")
    age_h = (now - art_ts).total_seconds() / 3600.0
    if age_h < tick:
        due = art_ts + dt.timedelta(hours=tick)
        return False, (f"такт {tick:.1f}ч ({why}), отчёту {age_h:.1f}ч — "
                       f"следующий такт ~{due:%Y-%m-%d %H:%M}Z перемерит "
                       f"предмет и снимет строку сам. Нужен ответ раньше — "
                       f"прогнать сторожа руками.")
    return True, (f"производитель ПРОСРОЧИЛ перемер — такт {tick:.1f}ч ({why}), "
                  f"отчёту {age_h:.1f}ч, сам он строку уже не снимет. "
                  f"Прогнать сторожа руками.")


def _finding_mark(is_finding: bool) -> str:
    """Значок красной строки — ОДИН дом на весь шаг.

    Значок и есть то, по чему читатель отличает «действовать» от «к сведению»
    (подпись шага: «Красные строки выше = действовать (карточки)»). Второй его
    копии не заводится намеренно: разойтись две копии могут молча, и цену этого
    #527 уже заплатил внутри одной функции (см. `_drift_words`).
    """
    return "⚠️" if is_finding else "⏳"


def _drift_words(is_finding: bool) -> tuple[str, str]:
    """Значок и слова классификации — ОДНО следствие одного вердикта.

    Первая редакция #527 держала их в двух местах: значок выводился из
    возвращённого `bool`, а слова «Это находка (карточка)» лежали внутри
    строки-причины. Батарея мутаций тут же нашла цену: подмена вердикта на
    `False` у ДВУХ дверей незнания (такт не измерен · вердикт нечем датировать)
    меняла только значок, текст продолжал звать заводить карточку, и ни один
    тест не краснел. Направление вреда — fail-OPEN («не измерено» → «безопасно»),
    то есть тише красной строки и потому опаснее.
    """
    if is_finding:
        return _finding_mark(True), "Это находка (карточка), а не деталь:"
    return _finding_mark(False), f"{_NOT_DUE} — это НЕ находка, карточка НЕ нужна:"


def _block_absent_is_a_finding(name: str, key: str, *, root: str,
                               art_ts, now) -> tuple[bool, str]:
    """Блока нет в отчёте — это находка или производитель ещё не отработал?

    ЧЕТВЁРТЫЙ случай урока #519 подряд, и на этот раз спрошенный обо ВСЁМ
    классе сразу, а не о поводе (заказ цикла #527). Форму контроля ставили
    ADR-261 (файла нет на диске), ADR-262 (второй читатель того же) и ADR-264
    (предмет сменился) — каждый раз ровно там, где нашлось. Перепись красных
    печатей шага 0-офис (49 штук) показала, что тем же свойством обладают ещё
    **тринадцать**: «в отчёте нет блока X (отчёт старого образца)». Ни одна из
    тринадцати не спрашивала производителя ни о чём — все печатали `⚠️`
    безусловно, и пять из них при этом ПРОТИВОРЕЧИЛИ соседней строке того же
    прогона (`_schema_drift` объявляет тот же ключ и отвечает о нём иначе).

    Утверждение «блока нет, значит про это НЕ ИЗМЕРЕНО ничего» верно всегда и
    остаётся. Вопрос здесь другой: обязан ли читатель ДЕЙСТВОВАТЬ.

    Четыре исхода, и различающий признак ОБЪЯВЛЕН, а не выведен:

    * ключа нет в исходнике производителя (`_PRODUCER` + разбор AST) ⇒
      **находка**: сколько бы производитель ни отработал, блок не появится —
      выжимка читает поле, которого никто не пишет;
    * ключ производитель пишет, а его такт (`artifacts[].producer` +
      `agents[].schedule` конституции) ещё НЕ прошёл ⇒ **не находка**:
      следующий прогон допишет блок сам. Исход не вечен — он закрывается
      прогоном производителя, без правки кода и без записи в базу;
    * ключ пишет, а такт ПРОШЁЛ ⇒ **находка**: производитель просрочил, сам
      он блок уже не допишет;
    * производитель не объявлен / исходник не разобран / такта нет / отчёт
      нечем датировать ⇒ **находка** с названной причиной (fail-CLOSED,
      инвариант 2). Молчание здесь было бы fail-OPEN — тише красной строки и
      потому опаснее.

    Второй копии понятия «такт производителя» не заводится: ответ на вопрос
    «отработал ли он» берётся у `_drift_is_a_finding` (ADR-264), который берёт
    его у `architecture_conformance.producer_tick_hours`.
    """
    rel = _PRODUCER.get(name)
    if rel is None:
        return True, (f"производитель артефакта не объявлен в `_PRODUCER` — "
                      f"допишет ли он блок сам, сказать НЕЧЕМ.")
    keys = _source_keys(os.path.join(root, rel))
    if keys is None:
        return True, (f"исходник производителя {rel} не прочитан/не разобран — "
                      f"пишет ли он этот ключ вообще, сказать НЕЧЕМ.")
    leaf = key.split(".")[-1]
    if leaf not in keys:
        return True, (f"производитель {rel} этот ключ НЕ ПИШЕТ (в исходнике его "
                      f"нет) — сколько бы он ни отработал, блок не появится: "
                      f"выжимка читает поле, которого никто не пишет.")
    # Отчёт МОЛОЖЕ кода ⇒ производитель уже отработал с этим кодом и блока не
    # написал; следующий такт его тоже не напишет, и ждать нечего. Форма —
    # ветка 3 ADR-261 («бегун отработал ПОСЛЕ прихода кода»), перенесённая
    # сюда, а не выдуманная заново. Без неё две строки ОДНОГО прогона
    # противоречили бы друг другу: `_schema_drift` называл бы это
    # расхождением, а строка ниже обещала бы, что «допишется само».
    src_ts = _mtime(os.path.join(root, rel))
    if art_ts is not None and src_ts is not None and art_ts >= src_ts:
        return True, (f"производитель {rel} ключ пишет (правлен "
                      f"{src_ts:%Y-%m-%d %H:%M}Z), а отчёт произведён ПОЗЖЕ "
                      f"({art_ts:%Y-%m-%d %H:%M}Z) и блока не несёт — значит "
                      f"производитель уже отработал с этим кодом и не написал "
                      f"его; следующий такт не изменит ничего.")
    is_finding, why = _drift_is_a_finding(name, root=root, art_ts=art_ts, now=now)
    if is_finding:
        return True, f"производитель {rel} ключ пишет, но {why}"
    return False, f"производитель {rel} ключ пишет; {why}"


def _absent_block(name: str, data, key: str, *, root: str | None,
                  now) -> tuple[str, str]:
    """Значок и хвост-причина строки «в отчёте нет блока <key>».

    ОДНО следствие одного вердикта (урок #527): значок берётся из
    `_finding_mark`, слова — из той же пары, и разойтись им негде.
    """
    is_finding, why = _block_absent_is_a_finding(
        name, key, root=root or REPO_ROOT,
        art_ts=_produced_moment(name, data), now=now)
    return _finding_mark(is_finding), why


#: Выбор клона для вопроса о РЕДАКЦИИ — один раз за прогон, не 133 раза.
#: `history_completeness` считает достижимые коммиты (`rev-list --count`), и на
#: 28 011 коммитах зеркала это не та цена, которую можно платить на каждый
#: артефакт. Кэш держит и НАЗВАННУЮ причину отказа, и признак «уже сказано»:
#: причина обязана прозвучать ОДИН раз и громко, а не 133 раза подряд.
_EDITION_PICK: list = []


def _edition_repo():
    """`(клон, причина-отказа, уже-говорили)` — ВЫБРАННЫЙ клон для вопроса о редакции."""
    if not _EDITION_PICK:
        try:
            from spa_core.monitoring import artifact_edition as _ae
            repo, _rejected = _ae.pick_lineage_repo(
                [REPO_ROOT, _ae.MIRROR_DEFAULT])
            _EDITION_PICK.append({"repo": repo, "reason": None, "told": False})
        except Exception as exc:  # noqa: BLE001 — любой отказ есть ТРЕТИЙ исход
            _EDITION_PICK.append(
                {"repo": None, "told": False,
                 "reason": f"{type(exc).__name__}: {exc}"})
    return _EDITION_PICK[0]


def _producer_edition(name: str, data, *, now: dt.datetime | None = None) -> list[str]:
    """Той ли РЕДАКЦИЕЙ производителя вынесен вывод, что лежит в дереве.

    Сосед `_subject_drift` спрашивает, не сменился ли ПРЕДМЕТ проверки; здесь —
    не сменился ли сам ПРИБОР. Оси разные, и вторая до цикла #1158 не
    спрашивалась НИ У ОДНОГО артефакта, хотя производитель объявлен у 133
    (предмет объявлен у 2).

    Авария, ради которой строка добавлена: `cio_architecture_constraints.json`
    от 29.10 печатал CRITICAL «сторож инварианта #3 видит только импорт SDK»,
    а ADR-969 починил этот замер 09.11 — одиннадцатью днями ПОЗЖЕ. Находка
    осталась напечатанной, будучи уже неверной, под напутствием офиса «красные
    строки выше = действовать». Положительный контроль #1158: подсаженная в
    `spa_core/risk/` дверь-подпроцесс ЛОВИТСЯ (код возврата 1).

    Решение живёт в :mod:`spa_core.monitoring.artifact_edition`; здесь — только
    огранка в строки офиса, как у `_absent_verdict` (ADR-525).
    """
    producer = _PRODUCER.get(name)
    if not producer:
        return []
    pick = _edition_repo()
    if pick["repo"] is None:
        if pick["told"]:
            return []
        pick["told"] = True
        return [f"   ⚠️ РЕДАКЦИЯ ПРОИЗВОДИТЕЛЕЙ {_UNMEASURED} (один раз на "
                f"прогон): {pick['reason']}"]
    from spa_core.monitoring import artifact_edition as _ae
    return _ae.edition_line(_ae.verdict(
        name, producer, produced_at=_produced_moment(name, data),
        repo=pick["repo"]))


def _subject_drift(name: str, data, *, root: str | None = None,
                   now: dt.datetime | None = None) -> list[str]:
    """Менялся ли ПРЕДМЕТ проверки после того, как вердикт был вынесен.

    Четыре исхода, и они РАЗНЫЕ (четвёртый добавлен #527):
      * предмет с тех пор не менялся ⇒ молчим (вердикт актуален);
      * предмет изменился, а производитель ПРОСРОЧИЛ свой такт ⇒ находка:
        вердикт вынесен о ПРЕЖНЕЙ конституции, сам он уже не обновится;
      * предмет изменился, но такт производителя ЕЩЁ НЕ ПРОШЁЛ ⇒ строка
        остаётся (знание правда отстаёт), но это НЕ находка и карточка не
        нужна: следующий такт снимет её сам. Кто из двух — решает
        `_drift_is_a_finding` по ОБЪЯВЛЕННОМУ расписанию, а не по догадке;
      * предмет или отметка времени не читаются ⇒ «НЕ ИЗМЕРЕНО» вслух
        (fail-CLOSED, инвариант 2), а не молчание.

    Основание сравнения — СОДЕРЖИМОЕ (`sha256` из блока `inputs` отчёта), и
    только при его отсутствии — `mtime`. Перезапись файла байт-в-байт двигает
    mtime, а генератор манифеста идемпотентен по построению: судить по одному
    mtime значило бы печатать находку на каждой холостой перегенерации.
    Основание НАЗЫВАЕТСЯ в самой строке — иначе «сошлось по хэшу» и «сошлось,
    потому что мерить было нечем» выглядят одинаково.
    """
    subjects = _SUBJECT.get(name)
    if not subjects:
        return []
    root = root or REPO_ROOT
    art_ts = _produced_moment(name, data)
    recorded = {r.get("path"): r for r in (data.get("inputs") or [])
                if isinstance(r, dict)}
    lines: list[str] = []
    for rel in subjects:
        path = os.path.join(root, rel)
        prev = recorded.get(rel)
        now_sha = _sha256(path)
        if now_sha is None:
            lines.append(f"   ⚠️ предмет проверки {_UNMEASURED}: {rel} не прочитан — "
                         f"о чём именно вынесен вердикт, сказать нечем.")
            continue
        if isinstance(prev, dict) and prev.get("sha256"):
            if prev["sha256"] == now_sha:
                continue
            is_finding, why = _drift_is_a_finding(name, root=root,
                                                  art_ts=art_ts, now=now)
            mark, verdict = _drift_words(is_finding)
            lines.append(
                f"   {mark} ВЕРДИКТ О ПРЕЖНЕМ ПРЕДМЕТЕ: "
                f"{rel} изменился ПОСЛЕ замера "
                f"(сверка по содержимому: отчёт мерил {prev['sha256'][:12]}, "
                f"сейчас {now_sha[:12]}) — про ТЕКУЩИЙ {rel} не измерено ничего. "
                f"{verdict} {why}")
            continue
        # Старый отчёт без `inputs` — судим по mtime и говорим это вслух.
        try:
            mtime = dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc)
        except OSError:
            mtime = None
        if art_ts is None or mtime is None:
            why = ("у отчёта нет разобранного generated_at" if art_ts is None
                   else f"у {rel} не измерено время правки")
            lines.append(f"   ⚠️ предмет проверки {_UNMEASURED}: {why}; "
                         f"отчёт старого образца (без блока `inputs`) — "
                         f"сверить по содержимому нечем.")
        elif mtime > art_ts:
            # Тот же вопрос о такте, что и у сверки по содержимому: форма
            # контроля переносится на ВЕСЬ класс, а не на ту ветку, где нашлась
            # (урок #519). Собственный дефект ЭТОЙ ветки при этом остаётся и
            # назван вслух ниже: mtime меряет ДРУГОЙ признак, и свежий
            # worktree (все файлы датированы чекаутом) даёт её всегда.
            is_finding, why = _drift_is_a_finding(name, root=root,
                                                  art_ts=art_ts, now=now)
            mark, verdict = _drift_words(is_finding)
            lines.append(
                f"   {mark} ВЕРДИКТ О ПРЕЖНЕМ ПРЕДМЕТЕ: "
                f"{rel} правлен "
                f"{mtime:%Y-%m-%d %H:%M}Z, отчёт произведён "
                f"{art_ts:%Y-%m-%d %H:%M}Z — про ТЕКУЩИЙ {rel} не измерено "
                f"ничего. Сверка по mtime (отчёт старого образца, без `inputs`): "
                f"холостая перегенерация тем же содержимым даёт ту же строку. "
                f"{verdict} {why}")
    return lines


def _has_path(data, path: str) -> bool:
    """Есть ли (возможно вложенное) поле `a.b.c` — именно ЕСТЬ, а не истинно."""
    cur = data
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False
        cur = cur[part]
    return True


#: Heredoc с питоном внутри shell-производителя: `python3 - <<'PYEOF' … PYEOF`.
#: Метка произвольная, закрывающая строка — та же метка с начала строки.
_PY_HEREDOC_RE = re.compile(
    r"""^(?P<cmd>[^\n]*?)"""
    r"""<<[-]?\s*['"]?(?P<tag>[A-Za-z_][A-Za-z0-9_]*)['"]?\s*\n"""
    r"""(?P<body>.*?)\n(?P=tag)\s*$""",
    re.S | re.M)

#: `ИМЯ=значение` в shell — чтобы узнать питон, спрятанный за переменной.
_SH_ASSIGN_RE = re.compile(r"^\s*(?P<var>[A-Za-z_][A-Za-z0-9_]*)=(?P<val>\S+)",
                           re.M)
_PYTHON_RE = re.compile(r"\bpython[0-9.]*\b")


def _python_vars(text: str) -> set:
    """Переменные скрипта, значение которых — питон (`PYTHON=/…/python3`)."""
    return {m.group("var") for m in _SH_ASSIGN_RE.finditer(text)
            if _PYTHON_RE.search(m.group("val"))}


def _launches_python(cmd: str, pyvars: set) -> bool:
    """Зовёт ли эта команда питон — прямо или через переменную скрипта.

    Прямое имя (`python3 - <<'PY'`) и переменная (`"$PYTHON" - <<'PYEOF'`) —
    один и тот же способ запуска; различать их значило бы объявить настоящего
    производителя неизмеримым по форме записи. Живой замер: именно так и
    устроен `code_sync_from_origin.sh` (`PYTHON=/…/python3`, затем `"$PYTHON"`).
    """
    if _PYTHON_RE.search(cmd):
        return True
    return any(re.search(r"\$\{?" + re.escape(v) + r"\b", cmd) for v in pyvars)


def _embedded_python(text: str) -> list:
    """Куски питона внутри shell-исходника — те, что действительно разбираются.

    ЗАЧЕМ. `_source_keys` спрашивала у `ast` весь файл целиком, поэтому у
    производителя-СКРИПТА (`scripts/code_sync_from_origin.sh`) сверка схемы
    отвечала `SyntaxError` ⇒ `None` ⇒ громкое «не измерено» на КАЖДОМ прогоне.
    Это честно, но бесполезно: строка «не измерено», которая не может стать
    измеренной ни при каком состоянии системы, — шум, а не сторож (тот же урок,
    что у необратимого `UNCHECKED`, #267).

    Мерить тут ЕСТЬ что: артефакт `data/code_sync_status.json` пишет питон,
    встроенный в скрипт heredoc'ом, и имена ключей — обычные питоновские
    литералы. Разбираем именно их, а НЕ ищем имя ключа подстрокой по всему
    shell-тексту: подстрока зачла бы упоминание в комментарии за проводку —
    капкан #227, из-за которого объяснение «этого тут нет» молча снимало вопрос.

    Граница названа честно и меряется КОМАНДОЙ, а не разбором. Первая редакция
    брала любой heredoc, который питон сумел разобрать, — и это оказалось ложным
    признаком: тело обычного текстового heredoc'а вида ``retired_instructions``
    разбирается как валидное выражение-имя, то есть произвольный shell-текст
    выдавал бы себя за исходник производителя. Признаком служит СТРОКА ЗАПУСКА:
    heredoc берётся, только если его открывает команда, зовущая `python`.
    Разбор остаётся вторым ситом (не разобралось ⇒ не наш кусок). Если
    питоновских кусков не нашлось вовсе, вызывающий получает пустой список и
    обязан сказать «НЕ ИЗМЕРЕНО» — не «пусто».
    """
    out = []
    pyvars = _python_vars(text)
    for m in _PY_HEREDOC_RE.finditer(text):
        if not _launches_python(m.group("cmd"), pyvars):
            continue                # heredoc не питона — не наш кусок
        body = m.group("body")
        try:
            ast.parse(body)
        except (SyntaxError, ValueError):
            continue                # объявлен питоном, но не разбирается
        out.append(body)
    return out


def _source_keys(path: str):
    """Строковые литералы исходника — или None, если измерить нечем.

    Докстринги и голые строки-выражения ИСКЛЮЧЕНЫ намеренно: капкан #227 —
    там сканер зачёл упоминание в комментарии за проводку, и комментарий,
    объяснявший «этого тут нет», молча снимал вопрос навсегда. Здесь та же
    ошибка дала бы «производитель ключ пишет» по одному лишь абзацу докстринга,
    в котором ключ назван (а он назван — в `owner_answer_delivery.py` именно
    так). None ⇒ «не измерено», НИКОГДА не «в порядке».
    """
    try:
        text = _read_text(path)
    except OSError:
        return None
    sources = [text] if not path.endswith(".sh") else _embedded_python(text)
    if not sources:
        return None                 # bash без python-heredoc — измерять нечем
    keys: set = set()
    for src in sources:
        try:
            tree = ast.parse(src)
        except (SyntaxError, ValueError):
            return None             # разобрать не смогли ⇒ НЕ ИЗМЕРЕНО, а не «пусто»
        bare = {id(n.value) for n in ast.walk(tree)
                if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
        keys |= {n.value for n in ast.walk(tree)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)
                 and id(n) not in bare}
    return keys


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _mtime(path: str):
    """Время правки файла в UTC — или None, если спросить нечем (fail-CLOSED)."""
    try:
        return dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc)
    except OSError:
        return None


def _schema_drift(name: str, data, *, root: str | None = None) -> list[str]:
    """Поля, которые ветка читает, а производитель не пишет — вслух.

    Три РАЗНЫХ ответа вместо одного (см. комментарий к `_PRODUCER`):
      * ключа нет в исходнике производителя ⇒ РАСХОЖДЕНИЕ (находка, карточка);
      * ключ есть, отчёт произведён ПОЗЖЕ кода ⇒ тоже РАСХОЖДЕНИЕ, и раньше
        этот случай не отличался от следующего вовсе;
      * ключ есть, отчёт произведён РАНЬШЕ кода ⇒ отчёт старого образца, ждём
        такта производителя — печатается, но находкой НЕ объявляется;
      * производитель не объявлен / не найден / не разобран / у отчёта нет
        `generated_at` ⇒ «НЕ ИЗМЕРЕНО» громко, как и было (fail-CLOSED).
    Обе стороны сравнения НАЗЫВАЮТСЯ в самой строке (#222): судить о возрасте
    молча — то же самое, что не судить.
    """
    missing = [p for p in _READ_SCHEMA.get(name, ()) if not _has_path(data, p)]
    if not missing:
        return []
    root = root or REPO_ROOT
    rel = _PRODUCER.get(name)
    src = os.path.join(root, rel) if rel else None
    keys = _source_keys(src) if src else None
    mtime = _mtime(src) if src else None
    art_ts = _produced_moment(name, data)

    if rel is None:
        why = "производитель не объявлен в _PRODUCER"
    elif keys is None:
        why = f"исходник производителя {rel} не прочитан/не разобран"
    elif mtime is None:
        why = f"у исходника производителя {rel} не измерено время правки"
    else:
        why = None

    never: list[str] = []
    newer: list[str] = []
    old: list[str] = []
    unmeasured: list[str] = []
    for p in missing:
        leaf = p.split(".")[-1]
        if why is not None:
            unmeasured.append(p)
        elif leaf not in keys:
            never.append(p)
        elif art_ts is None:
            unmeasured.append(p)
        elif art_ts < mtime:
            old.append(p)
        else:
            newer.append(p)

    def _bits() -> str:
        bits = []
        if rel:
            bits.append(f"производитель {rel}")
        if mtime is not None:
            bits.append(f"правлен {mtime:%Y-%m-%d %H:%M}Z")
        if art_ts is not None:
            bits.append(f"отчёт {art_ts:%Y-%m-%d %H:%M}Z")
        return f" ({' · '.join(bits)})" if bits else ""

    lines: list[str] = []
    # ДВЕ разные причины расхождения — ДВА разных текста (цикл #528). Прежняя
    # редакция сливала их в один список и печатала обоим одну фразу
    # «производитель не пишет X». Для второй причины эта фраза — прямая
    # НЕПРАВДА, и неправда, которую тот же код только что измерил: ветка `else`
    # достижима ровно тогда, когда `leaf in keys`, то есть когда производитель
    # ключ ПИШЕТ. Замер 08.09 на живом `loop_retro.json` (ключ снят из копии
    # отчёта): строка обвиняла производителя в том, чего он не делал, при
    # литерале `"outcomes_completeness"` в его же исходнике на строке 272.
    # Тот же класс, что урок #527 (значок и слова из двух источников), только
    # здесь разошлись измеренная причина и названная.
    if never:
        lines.append("   ⚠️ СХЕМА РАЗОШЛАСЬ: производитель не пишет "
                     + ", ".join(never) + _bits()
                     + " — выжимка ниже читает НЕ ТОТ файл. Это находка (карточка), а не деталь.")
    if newer:
        lines.append("   ⚠️ СХЕМА РАЗОШЛАСЬ: производитель ПИШЕТ "
                     + ", ".join(newer) + _bits()
                     + ", но отчёт произведён ПОЗЖЕ его правки и этих полей не несёт —"
                     + " старым образцом это не объясняется. Это находка (карточка), а не деталь.")
    if old:
        lines.append("   ℹ️ отчёт СТАРОГО ОБРАЗЦА (не находка): " + ", ".join(old)
                     + f" — производитель {rel} их пишет (правлен "
                     + f"{mtime:%Y-%m-%d %H:%M}Z), а отчёт произведён РАНЬШЕ "
                     + f"({art_ts:%Y-%m-%d %H:%M}Z); ждём следующего такта производителя.")
    if unmeasured:
        reason = why or "у отчёта нет разобранного generated_at"
        lines.append(f"   ⚠️ расхождение схемы {_UNMEASURED}: " + ", ".join(unmeasured)
                     + f" — {reason}; отличить старый образец от расхождения нечем.")
    return lines


def _num(container, key):
    """Счётчик или явное «НЕ ИЗМЕРЕНО».

    Отсутствующий счётчик — это НЕ ноль, а неизмеренная величина (fail-CLOSED).
    """
    if not isinstance(container, dict) or key not in container:
        return _UNMEASURED
    v = container.get(key)
    return _UNMEASURED if v is None else v


#: Что в отчёте монитора доступности есть утверждение об ИЗМЕРИТЕЛЕ, а не о
#: системе. Перечень короткий и каждая строка — ЗАМЕР, а не догадка: гасить
#: находку нельзя (сенсор может и не врать), но и молчать о известной причине
#: нельзя — цикл погонится за фантомом, а потом перестанет верить всей ветке.
_UPTIME_SENSOR_CAVEATS: dict[str, str] = {
    "git_push": ("мерится возраст ЛОКАЛЬНОГО git-индекса, а доставка идёт в "
                 "origin через API, минуя индекс (CLAUDE.md §1, ADR-152) — "
                 "отставание здесь ШТАТНО и не означает, что не пушили"),
    "cycle_freshness": ("порог производителя STALE_CYCLE_HOURS = 2.0 ч против "
                        "такта дневного цикла calendar:08:00 (раз в сутки) — "
                        "проверка может быть зелёной 2 ч из 24 ПО ПОСТРОЕНИЮ, "
                        "поэтому её `ok=false` почти не несёт сведений; порог "
                        "и такт разошлись, и это предмет отдельной карточки"),
}


def _uptime_detail(key: str, chk: dict) -> str:
    """Почему проверка монитора доступности в таком исходе — словами производителя.

    Ни одно число не подставляется: отсутствующее поле печатается как
    «НЕ ИЗМЕРЕНО», потому что «возраст 0м» и «возраста нет» — разные
    утверждения (инв. #17), и первое из них здесь читалось бы как «только что».
    """
    method = chk.get("method") or _UNMEASURED
    if method == "output_file_age":
        age, mx = chk.get("age_seconds"), chk.get("max_age")
        age_s = f"{age / 60:.0f}м" if isinstance(age, (int, float)) else _UNMEASURED
        mx_s = f"{mx / 60:.0f}м" if isinstance(mx, (int, float)) else _UNMEASURED
        return f"файл {chk.get('file') or _UNMEASURED} возрастом {age_s} при потолке {mx_s}"
    if method in ("no_output_file", "output_file_missing"):
        exit_code = chk.get("last_exit")
        tail = "" if exit_code is None else f", последний код выхода {exit_code}"
        return f"файла вывода нет ({chk.get('file') or 'файл не назван'}){tail}"
    if method == "tcp_port":
        return f"порт {chk.get('port') or _UNMEASURED}"
    if not key.startswith("launchd_"):
        stale = chk.get("stale_hours")
        if isinstance(stale, (int, float)):
            return f"отстал на {stale:.1f}ч"
        if chk.get("error"):
            return str(chk["error"])[:160]
        return f"метод {method}"
    return str(chk.get("error") or f"метод {method}")[:160]


def _parse_ts(value, *, unit: str = "iso8601"):
    """Отметка времени → момент. Единица приходит ОБЪЯВЛЕНИЕМ, не угадывается.

    `unit="epoch_seconds"` берётся только у артефактов, перечисленных в
    `_TS_UNIT` (единица сверена с исходником производителя). Угадывать единицу
    по виду значения ЗАПРЕЩЕНО тем же доводом, которым запрещено угадывать поле:
    число, не являющееся временем, дало бы уверенно НЕВЕРНЫЙ возраст — хуже,
    чем честно неизмеренный.
    """
    if unit == "epoch_seconds":
        # Отдельной двери для `bool` здесь НЕТ, и это ЗАМЕР, а не недосмотр:
        # `isinstance(True, int)` в питоне истинно, но `True` есть 1.0, то есть
        # он отвергается ОКНОМ ниже. Проверка типа на `bool` не меняла вердикт
        # ни на одном входе — а ворот, не меняющий вердикт, снимается потом
        # молча, потому что его снятие ничем не наблюдаемо.
        if not isinstance(value, (int, float)):
            return None
        if not (_EPOCH_MIN <= float(value) < _EPOCH_MAX):
            return None
        return dt.datetime.fromtimestamp(float(value), dt.timezone.utc)
    try:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


def _produced_moment(name: str, data):
    """Момент производства артефакта — одно место, где единица берётся по объявлению.

    Единица спрашивается ЗДЕСЬ, а не у каждого вызывающего: четыре места,
    самостоятельно заглядывающие в `_TS_UNIT`, разошлись бы молча, и один и тот
    же `ts` читался бы в одном месте как время, а в другом как мусор — ровно тот
    второй дом величины, против которого написан ADR-513.
    """
    return _parse_ts(_produced_at(name, data), unit=_TS_UNIT.get(name, "iso8601"))


def _age_line(ts_value, now: dt.datetime, *, field: str = "generated_at",
              unit: str = "iso8601") -> str:
    """Возраст артефакта — безусловно, для КАЖДОГО артефакта.

    Отдельная строка, а не свойство generic-ветки: до #176 возраст печатался
    только тем артефактам, у которых не нашлось именованной ветки, и самый
    важный из них — house_view — ехал в контекст оркестратора без единого
    признака возраста (замер: 19.4 ч, и три «возможности» в нём были дофиксовые).
    """
    if ts_value is None:
        return f"   ⚠️ возраст НЕ ИЗМЕРЕН: производитель не пишет {field}"
    parsed = _parse_ts(ts_value, unit=unit)
    if parsed is None:
        return f"   ⚠️ возраст НЕ ИЗМЕРЕН: {field} не разобран ({ts_value!r})"
    hours = (now - parsed).total_seconds() / 3600.0
    mark = "  ⚠️ старше суток" if hours >= STALE_HOURS else ""
    # У отметки в эпохе рядом печатается ЧЕЛОВЕЧЕСКИЙ вид: «ts: 1791432752.24»
    # не позволяет читателю ни проверить возраст, ни заметить подмену файла, а
    # прятать сырое значение нельзя — именно оно лежит в артефакте.
    shown = (f"{ts_value} = {parsed:%Y-%m-%dT%H:%M:%S}Z"
             if unit == "epoch_seconds" else f"{ts_value}")
    return f"   {field}: {shown} (возраст {hours:.1f}ч){mark}"


def _summarize_json(path: str, data, *, now: dt.datetime | None = None,
                    root: str | None = None,
                    artifact_root: str | None = None) -> list[str]:
    """Компактная выжимка известных офисных файлов; generic — для остальных.

    Два разных корня, и это не педантизм. `root` — где искать ИСХОДНИК
    производителя (сверка схемы); `artifact_root` — дерево, ЧЕЙ артефакт мы
    сейчас читаем, и значит единственное место, где лежит ПРЕДМЕТ, о котором
    вынесен вердикт. В режиме `--data-dir` (читаем офис прода из worktree) они
    расходятся: сверить прод-отчёт с манифестом СВОЕГО дерева — значит выдумать
    расхождение там, где его нет, ровно тем же способом, каким #267 выдумывал
    «дрейф механики» из границы синхронизации. По умолчанию совпадают.
    """
    name = os.path.basename(path)
    if not isinstance(data, dict):
        return [f"   (не-dict JSON, {type(data).__name__})"]
    now = now or dt.datetime.now(dt.timezone.utc)
    head: list[str] = _schema_drift(name, data, root=root)
    head.append(_age_line(_produced_at(name, data), now,
                          field=_TS_FIELD.get(name, "generated_at"),
                          unit=_TS_UNIT.get(name, "iso8601")))
    # ПОСЛЕ возраста и ДО вердикта: читатель должен узнать, что предмет сменился,
    # раньше, чем прочтёт вердикт о нём.
    head.extend(_subject_drift(name, data, root=(artifact_root or root), now=now))
    # Та же логика места, что у соседа выше, но ось ДРУГАЯ: он про смену
    # ПРЕДМЕТА, этот — про смену самого ПРИБОРА (цикл #1158).
    head.extend(_producer_edition(name, data, now=now))
    out: list[str] = []
    if name == "chief_investment.json":
        hv = data.get("house_view") or {}
        out.append(f"   постура: {hv.get('overall_posture')}")
        for c in (hv.get("conflicts") or [])[:3]:
            out.append(f"   конфликт: {c}")
        for o in (hv.get("top_opportunities") or [])[:3]:
            v = o.get("value") or {}
            out.append(f"   возможность: {v.get('protocol')} {v.get('apy_pct')}% "
                       f"(evidence {o.get('evidence_level')})")
    elif name == "site_freshness_report.json":
        # Site Custodian (ADR-YL-011, ADR-475). Заказ владельца G86 п. 4: у находки
        # `PUBLISHER_STUCK` внутри цикла читателя не было ВОВСЕ — отчёт доходил до
        # человека тревогой в Телеграм и красной джобой, а шаг 0-офис его не читал.
        # Объявление стало законным только после замера писателя (ADR-526): агент
        # `com.spa.site_freshness` загружен с 09.09, такт 6 ч, артефакт наблюдался
        # свежим. До того объявление дало бы вечный красный, чинимый лишь деплоем.
        codes = collections.Counter(
            (f or {}).get("code") for f in (data.get("fails") or []))
        out.append(f"   вердикт: {'OK' if data.get('ok') else 'ЕСТЬ РАСХОЖДЕНИЯ'} "
                   f"(n_fails {_num(data, 'n_fails')})")
        for code, n in sorted(codes.items()):
            sample = next((f.get("detail") for f in (data.get("fails") or [])
                           if (f or {}).get("code") == code), "")
            out.append(f"   {code} ×{n}: {str(sample)[:160]}")
        out.append(f"   снимок {_num(data, 'snapshot_age_h')}ч · API "
                   f"{_num(data, 'api_age_h')}ч · сайт as-of {data.get('site_as_of')} · "
                   f"два прогона подряд протухшими: {data.get('stale_48h')}")
    elif name == "artifact_freshness.json":
        # Реестр свежести артефактов (ADR-642, заказ владельца G105 п. 1; хвост
        # ADR-526). Собственная находка этого сторожа внутри цикла читателя не
        # имела ВОВСЕ: `any_stale` уходил тревогой в Телеграм и больше никуда —
        # то есть сторож, чей единственный предмет «что обязано оставаться
        # свежим», доезжал до оркестратора молча. Замер 07.10 на живом дереве:
        # 4 протухших из 14, старшему (`rates_desk_rate_surface`) 2481 ч = 103
        # суток, и ни один цикл этого не произнёс.
        #
        # Три числа печатаются ВМЕСТЕ и это не подача. `n_stale` без `n_artifacts`
        # не имеет знаменателя; `n_unchecked` — третий исход производителя
        # (`UNCHECKED`: у артефакта не добыть отметку времени), и без него
        # «протухло 0» читалось бы как «всё свежо» на реестре, который ничего не
        # смог измерить (инв. #17).
        stale = [r for r in (data.get("stale") or []) if isinstance(r, dict)]
        verdict = "ПРОТУХШИЕ ЕСТЬ" if data.get("any_stale") else "все свежи"
        out.append(f"   вердикт: {verdict} ({_num(data, 'n_stale')} из "
                   f"{_num(data, 'n_artifacts')}) · без отметки времени: "
                   f"{_num(data, 'n_unchecked')}")
        # MISSING вперёд STALE: у пропавшего артефакта возраста нет вовсе, и
        # сортировка по возрасту задвинула бы самый тяжёлый исход в хвост.
        order = sorted(stale, key=lambda r: (r.get("age_hours") is not None,
                                             -(r.get("age_hours") or 0.0)))
        for r in order[:8]:
            age = r.get("age_hours")
            age_txt = f"{age:.0f}ч" if isinstance(age, (int, float)) else _UNMEASURED
            out.append(f"   {r.get('status')}: {r.get('name')} — {age_txt} при сроке "
                       f"{_num(r, 'max_age_hours')}ч (производитель "
                       f"{r.get('producer')}, срок из {r.get('budget_source')})")
        if len(order) > 8:
            # Умолчание об усечении превратило бы перечень в «вот и всё».
            out.append(f"   …и ещё {len(order) - 8} протухших не напечатано")
    elif name == "watchdog_status.json":
        # Сторож-над-сторожами (ADR-643, заказ владельца G143 п. 1; хвост
        # ADR-642/ADR-526). ЗАЧЕМ ЭТА ВЕТКА: без неё артефакт читается
        # ВХОЛОСТУЮ — файл открыт, ресит не пишется, и в контекст оркестратора
        # не попадает ни одно число. Предмет здесь особый: `com.spa.watchdog` —
        # ПОСЛЕДНЕЕ звено плана самолечения, единственный, кто спрашивает, живы
        # ли сами `self_heal` и `threat_reactor`. Его собственная находка
        # доезжала только тревогой в Телеграм, причём ПОД ПОТОЛКОМ ЗАЩИТЫ ОТ
        # ФЛУДА (`FLOOD_WINDOW` = 1 ч на стража): устойчиво мёртвый страж
        # производит одну тревогу в час и больше ничего, а внутри цикла не
        # звучал вовсе. Иными словами, план самолечения мог лежать, и ни один
        # цикл не обязан был об этом узнать.
        guardians = data.get("guardians")
        guardians = guardians if isinstance(guardians, dict) else {}
        failures = [str(x) for x in (data.get("failures") or [])]
        unchecked = [str(x) for x in (data.get("unchecked") or [])]
        actions = [str(x) for x in (data.get("actions") or [])]
        # ЗНАМЕНАТЕЛЬ в той же строке, что числители: стражей ровно два, и
        # «отказов 1» без этого читается как «один из многих», тогда как это
        # половина плана самолечения. Пустой `guardians` — сам третий исход:
        # знаменателя нет, и выдавать его за ноль нельзя.
        denom = len(guardians) if guardians else None
        denom_txt = str(denom) if denom is not None else _UNMEASURED
        verdict = "ПЛАН САМОЛЕЧЕНИЯ ЦЕЛ" if data.get("healthy") else "ЕСТЬ НАХОДКА"
        out.append(f"   вердикт: {verdict} · стражей {denom_txt} · отказов "
                   f"{len(failures)} · вмешательств {len(actions)} · "
                   f"не измерено {len(unchecked)}")
        # Порядок строк — порядок тяжести исхода, а не порядок словаря.
        # НЕ ИЗМЕРЕНО печатается ПЕРВЫМ и БЕЗ возраста: у стража, чей launchd не
        # измерен, числа нет вовсе, и сортировка по возрасту задвинула бы самый
        # тяжёлый исход в хвост (урок ADR-642 про MISSING).
        def _rank(item):
            label, st = item
            st = st if isinstance(st, dict) else {}
            if st.get("unchecked") is not None or st.get("loaded") is None:
                return 0
            if st.get("loaded") is False:
                return 1
            if st.get("stale"):
                return 2
            return 3
        for label, st in sorted(guardians.items(), key=_rank):
            st = st if isinstance(st, dict) else {}
            age = st.get("status_age_min")
            # Возраст `None` означает «отметки времени у стража не добыть» —
            # это НЕ ноль и не «свежо»; подстановка числа здесь и была бы
            # ровно тем дефектом, против которого писан инв. #17.
            age_txt = (f"{age:.1f}мин" if isinstance(age, (int, float))
                       and not isinstance(age, bool) else _UNMEASURED)
            if st.get("unchecked") is not None or st.get("loaded") is None:
                out.append(f"   {_UNMEASURED}: {label} — launchd не измерен, "
                           f"действий не предпринято (пульс {age_txt})")
                continue
            if st.get("loaded") is False:
                where = "НЕ ЗАГРУЖЕН ВО ФЛОТЕ"
            elif st.get("stale"):
                where = (f"пульс протух ({age_txt} при пороге "
                         f"{_num(data, 'stale_minutes_threshold')}мин)")
            else:
                where = f"жив, пульс {age_txt}"
            act = st.get("action")
            alert = st.get("alert")
            tail = f" · вмешательство: {act}" if act else ""
            tail += f" · тревога: {alert}" if alert else ""
            out.append(f"   {label} — {where}{tail}")
        for f in failures[:4]:
            out.append(f"   ОТКАЗ ПОЧИНКИ: {f[:160]}")
        if len(failures) > 4:
            out.append(f"   …и ещё {len(failures) - 4} отказов не напечатано")
        # Доставка печатается ТОЛЬКО когда тревогу вообще пытались слать: при
        # целом плане посылать нечего, и строка «доставлено 0» читалась бы как
        # находка. А вот попытка, которая НЕ дошла, обязана звучать иначе, чем
        # дошедшая, — иначе «владельца предупредили» остаётся предположением.
        attempted = [str(x) for x in (data.get("alerts_attempted") or [])]
        if attempted:
            undelivered = [str(x) for x in (data.get("alerts_undelivered") or [])]
            dl_unmeasured = [str(x) for x in
                             (data.get("alerts_delivery_unmeasured") or [])]
            out.append(f"   тревога владельцу: попыток {len(attempted)} · "
                       f"доставлено {len(data.get('alerts_delivered') or [])} · "
                       f"отказано политикой {len(undelivered)} · "
                       f"{_UNMEASURED} {len(dl_unmeasured)}")
            if undelivered or dl_unmeasured:
                out.append("   ⚠️ о находке выше владелец НЕ узнал по названным "
                           "адресам: " + ", ".join(undelivered + dl_unmeasured))
    elif name == "tracker_status_sentinel.json":
        # Сторож переходов статусов трекера (ADR-644, заказ G144 п. 1; хвост
        # ADR-643/ADR-526). ЗАЧЕМ ЭТА ВЕТКА: без неё артефакт не объявлен вовсе
        # и его находка не доезжает до цикла НИКАК. Предмет — авария 09.08
        # (карточка `inbox-statusy-kartochek-vladeltsa-perepisalis`): три
        # карточки owner-gate сменили `status:` сами, живой вопрос владельцу
        # стал `ingested` — то есть закрылся БЕЗ ОТВЕТА ВЛАДЕЛЬЦА и исчез из
        # очереди `needs-owner`. Сторож написан ровно против этого и с тех пор
        # исправно пишет отчёт — который внутри цикла не читал никто.
        unattributed = [f for f in (data.get("unattributed") or [])
                        if isinstance(f, dict)]
        unchecked = [str(x) for x in (data.get("unchecked") or [])]
        vanished = [str(x) for x in (data.get("vanished") or [])]
        # ДВА ЗНАМЕНАТЕЛЯ в строке вердикта, и они отвечают на разные вопросы:
        # `переходов` даёт масштаб находке, `карточек` отличает тихий трекер от
        # НЕПРОЧИТАННОГО каталога. Отсутствующий счётчик — третий исход, а не
        # ноль: `_num` возвращает «НЕ ИЗМЕРЕНО» (fail-CLOSED).
        verdict_raw = str(data.get("verdict") or "")
        if verdict_raw == "UNCHECKED":
            verdict = f"{_UNMEASURED} (fail-CLOSED у производителя)"
        elif verdict_raw == "FINDINGS":
            verdict = "ЕСТЬ НЕАТРИБУТИРОВАННЫЕ ПЕРЕХОДЫ"
        elif verdict_raw == "OK":
            verdict = "все переходы объяснены"
        else:
            verdict = f"{_UNMEASURED} (вердикт производителя не разобран)"
        out.append(f"   вердикт: {verdict} · карточек "
                   f"{_num(data, 'cards_seen')} · переходов "
                   f"{_num(data, 'transitions')} · критических "
                   f"{_num(data, 'critical')} · подозрительных "
                   f"{_num(data, 'warn')} · не измерено {len(unchecked)}")
        # НЕ ИЗМЕРЕНО печатается ПЕРВЫМ. У ЭТОГО сторожа третий исход не
        # теоретический и не редкий: нет предыдущего снимка ⇒ переходы мерить
        # не с чем ВООБЩЕ, и «критических 0» тогда значит «не смотрели». Задвинь
        # эти строки в хвост — и самый тяжёлый исход читался бы как примечание.
        for u in unchecked[:4]:
            out.append(f"   [{_UNMEASURED}] {u[:200]}")
        if len(unchecked) > 4:
            out.append(f"   …и ещё {len(unchecked) - 4} неизмеренных не напечатано")
        # Пропавшая карточка ЦЕЛИКОМ — тяжелее любого перехода, и производитель
        # не считает её ни в `transitions`, ни в находках, а его собственная
        # печать не выводит `vanished` ВОВСЕ. Поэтому она идёт сразу за третьим
        # исходом, а не в конце: у перехода хотя бы остаётся карточка.
        for v in vanished[:6]:
            out.append(f"   ПРОПАЛА КАРТОЧКА ЦЕЛИКОМ: {v}")
        if len(vanished) > 6:
            out.append(f"   …и ещё {len(vanished) - 6} пропавших не напечатано")
        # Порядок находок — порядок ТЯЖЕСТИ, а не порядок списка: CRITICAL
        # («вопрос владельца выбыл из очереди, не будучи закрытым») вперёд WARN.
        # Производитель кладёт их в один список в алфавитном порядке карточек,
        # поэтому без сортировки тяжёлая находка оказывалась бы где попало.
        for f in sorted(unattributed,
                        key=lambda r: 0 if r.get("severity") == "CRITICAL" else 1)[:6]:
            detail = str(f.get("detail") or f.get("reason") or "")
            out.append(f"   [{f.get('severity')}] {f.get('card')}: "
                       f"{f.get('from')} -> {f.get('to')} — НЕАТРИБУТИРОВАН "
                       f"({detail[:160]})")
            if f.get("writer"):
                out.append(f"      ближайшая запись журнала: "
                           f"{str(f['writer'])[:160]}")
        if len(unattributed) > 6:
            out.append(f"   …и ещё {len(unattributed) - 6} находок не напечатано")
    elif name == "uptime_status.json":
        # Монитор доступности 24/7 (ADR-645, заказ G145 п. 1; хвост
        # ADR-644/ADR-526 — ПОСЛЕДНИЙ из перечня). ЗАЧЕМ ЭТА ВЕТКА: артефакта
        # не было в `artifacts[]` ВООБЩЕ, то есть шаг 0-офис не открывал его ни
        # разу. Находка доезжала только тревогой в Телеграм, и только про
        # ПЕРЕХОД running→down (`_process_agent_alerts`): устойчиво лежащая
        # служба тревогу уже не производит, а внутри цикла не звучала вовсе.
        # Замер 08.10 на живом дереве: `all_ok=false`, ШЕСТЬ launchd-служб
        # лежат, `cycle_freshness` протух на 22.2 ч — и ни одна из этих строк
        # до сегодня в цикл не попадала.
        checks = data.get("checks")
        if not isinstance(checks, dict) or not checks:
            # Третий исход ЦЕЛИКОМ: без `checks` вердикт `all_ok` не о чем —
            # печатать его одного значило бы выдать «всё хорошо» о пустоте.
            out.append(f"   {_UNMEASURED}: производитель не положил в `checks` "
                       f"ни одной проверки — `all_ok` при этом не о чём, и "
                       f"читать его как состояние системы нельзя")
        else:
            # Исходы РАЗВЕДЕНЫ по тому, как их судит САМ производитель:
            # launchd-проверка отвечает `running`, остальные — `ok`, и
            # `running is None` значит «судить не по чему» (производитель
            # исключает такую проверку из `all_ok` явно). Слить None с False
            # значило бы выдать отсутствие наблюдения за аварией, а слить его с
            # True — за спокойствие; инв. #17 требует третьего значения.
            down, unchecked, judged = [], [], 0
            for key in sorted(checks):
                chk = checks[key]
                if not isinstance(chk, dict):
                    unchecked.append((key, f"проверка не-словарь ({type(chk).__name__})"))
                    continue
                verdict_key = "running" if key.startswith("launchd_") else "ok"
                if verdict_key not in chk or chk[verdict_key] is None:
                    unchecked.append((key, _uptime_detail(key, chk)))
                    continue
                judged += 1
                if not chk[verdict_key]:
                    down.append((key, _uptime_detail(key, chk)))
            # ДВА ЗНАМЕНАТЕЛЯ, и они отвечают на РАЗНЫЕ вопросы. `проверок`
            # даёт масштаб находке («6 лежит» из шести или из двадцати трёх —
            # разные вещи). `судимых` — население, по которому производитель
            # ВООБЩЕ считал `all_ok`: оно меньше на число неизмеренных, и без
            # этого числа `all_ok=true` читался бы как «все живы», хотя
            # означает «все, о ком было чем судить».
            flag = data.get("all_ok")
            verdict = ("все судимые проверки прошли" if flag is True
                       else "ЕСТЬ ЛЕЖАЩИЕ СЛУЖБЫ" if flag is False
                       else f"{_UNMEASURED} (производитель не написал `all_ok`)")
            out.append(f"   вердикт: {verdict} · проверок {len(checks)} · "
                       f"судимых {judged} · лежит {len(down)} · "
                       f"не измерено {len(unchecked)}")
            # НЕ ИЗМЕРЕНО печатается ПЕРВЫМ, и у ЭТОГО производителя причина
            # прямая: он исключает такую проверку из `all_ok` САМ, то есть
            # «всё хорошо» о ней не говорит РОВНО НИЧЕГО. Задвинь эти строки в
            # хвост — и агент, о котором нечем судить, читался бы как живой.
            for key, why in unchecked[:6]:
                out.append(f"   [{_UNMEASURED}] {key}: {why} — `all_ok` об этой "
                           f"службе не говорит ничего")
            if len(unchecked) > 6:
                out.append(f"   …и ещё {len(unchecked) - 6} неизмеренных не напечатано")
            # Порядок — порядок ТЯЖЕСТИ, а не порядок словаря производителя:
            # `checks` собирается в порядке `LAUNCHD_SERVICES`, поэтому без
            # сортировки лежащая служба оказывалась бы где попало среди живых.
            for key, why in down[:10]:
                out.append(f"   [CRITICAL] {key}: НЕ РАБОТАЕТ — {why}")
            if len(down) > 10:
                out.append(f"   …и ещё {len(down) - 10} лежащих служб не напечатано")
            # Оговорка про ИЗМЕРИТЕЛЬ, а не про систему. Без неё цикл погнался
            # бы за фантомом: доставка идёт в origin через API, минуя локальный
            # индекс (CLAUDE.md, ADR-152), поэтому `git_push` честно мерит
            # ВОЗРАСТ ЛОКАЛЬНОГО индекса и его `ok=false` — утверждение о
            # сенсоре. Гасить находку нельзя (сенсор мог бы и не врать), но и
            # молчать о известной причине — значит ронять доверие ко всей ветке.
            named = [k for k, _ in down if k in _UPTIME_SENSOR_CAVEATS]
            for key in named:
                out.append(f"      оговорка об ИЗМЕРИТЕЛЕ {key}: "
                           f"{_UPTIME_SENSOR_CAVEATS[key]}")
    elif name == "_health.json":
        # Схема ВЫМЕРЕНА по производителю (`investment_os/health.py`): счётчики
        # лежат в `counts`, а строки аналитиков — в `analysts`. Прежняя ветка
        # читала `stale`/`failing`/`unknown` на верхнем уровне: ни одного такого
        # поля нет, поэтому «протух аналитик» шаг 0-офис не сказал бы НИКОГДА —
        # печаталась одна строка «статус офиса», и она читалась как весь ответ.
        c = data.get("counts") or {}
        out.append(f"   статус офиса: {data.get('overall') or data.get('status')}")
        out.append(f"   аналитики: всего {_num(c, 'total')} · здоровы {_num(c, 'healthy')} · "
                   f"протухли {_num(c, 'stale')} · нет файла {_num(c, 'missing')} · "
                   f"нечитаемы {_num(c, 'unknown_or_corrupt')}")
        # ДОМ-ВЬЮ отдельной строкой (#235): «здоровы 11» читалось как ответ про офис
        # целиком, тогда как судим мы каждый цикл именно по дом-вью. Поле НЕ внесено в
        # `_READ_SCHEMA` СОЗНАТЕЛЬНО: производитель дневной, и до его следующего такта
        # живой файл поля не имеет — требование обязательности выдало бы ложную находку
        # «СХЕМА РАЗОШЛАСЬ» на верном состоянии. Нет поля ⇒ честное «не измерено».
        hv = data.get("house_view")
        if isinstance(hv, dict):
            age_h = hv.get("age_s")
            age_txt = f"{age_h / 3600:.1f}ч" if isinstance(age_h, (int, float)) else _UNMEASURED
            max_h = hv.get("max_age_s")
            max_txt = f"{max_h / 3600:.0f}ч" if isinstance(max_h, (int, float)) else _UNMEASURED
            mark = "" if hv.get("status") == "FRESH" else "⚠️ "
            # ПРОИСХОЖДЕНИЕ срока годности (#340). Молчим, когда он ПРОЧИТАН из конституции
            # флота, и говорим вслух, когда это откат на литерал: до #340 срок был списан
            # рукой с такта 16.08, решение владельца ADR-104 сменило такт 21.08, и строка
            # «дом-вью FRESH при сроке 30ч» свидетельствовала В ПОЛЬЗУ здоровья артефакта,
            # который по действующей конституции протух. Число без источника неоспоримо.
            src = hv.get("budget_source")
            src_txt = ("" if src in ("manifest_slo", None)
                       else f" · срок НЕ из конституции ({src}: {hv.get('budget_why', '')})")
            out.append(f"   {mark}дом-вью ({hv.get('agent')}): {hv.get('status')} · "
                       f"возраст {age_txt} при сроке годности {max_txt}{src_txt}")
        else:
            out.append(f"   дом-вью: {_UNMEASURED} (поля `house_view` нет — "
                       f"производитель ещё не переписал файл)")
        for a in (data.get("analysts") or []):
            if not isinstance(a, dict):
                continue
            if a.get("present") and a.get("fresh") and a.get("status") == "ok":
                continue
            out.append(f"   ⚠️ аналитик {a.get('agent')}: present={a.get('present')} "
                       f"fresh={a.get('fresh')} status={a.get('status')}")
    elif name == "architecture_conformance.json":
        c = data.get("counts") or {}
        out.append(f"   вердикт: {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"aged={_num(c, 'aged')} unchecked={_num(c, 'unchecked')})")
        for f in (data.get("findings") or [])[:8]:
            out.append(f"   [{f.get('severity')}] {f.get('message')}")
        if (data.get("findings") or [])[8:]:
            out.append(f"   … ещё {len(data['findings']) - 8} наход(ок) в отчёте")
        # ПРИЧИНА «не измерено» — не декорация: до цикла #236 счётчик
        # `unchecked=1` печатался голым числом, и читателю шага 0 приходилось
        # лезть в JSON руками, чтобы узнать, ЧТО именно не измерено.
        for u in (data.get("unchecked") or [])[:4]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u.get('check')}: {u.get('reason')}")
        # Пробел в контракте, а не находка (ADR-158 · ADR-164 п.2): срок
        # годности назначают две роли, и «не сошлись» ⇒ поле пустое. В шаг 0
        # это выносится ОТДЕЛЬНОЙ строкой потому, что до цикла #426 состояние
        # было немым насквозь: ни находки, ни `unchecked`, ни счётчика — и
        # активный артефакт, протухший на сорок суток, читался как исправный.
        for u in (data.get("slo_unassigned") or [])[:6]:
            age = ("файла нет на диске" if not u.get("exists")
                   else f"наблюдённый возраст {u.get('observed_age_h')}ч")
            out.append(f"   [СРОК НЕ НАЗНАЧЕН] {u.get('path')} "
                       f"(производитель {u.get('producer')}): свежесть НЕ "
                       f"ИЗМЕРЕНА, {age} — назначить обязаны две роли (ADR-158)")
        for p in (data.get("mechanics_from_ref") or [])[:4]:
            out.append(f"   [измерено с {p.get('ref')}] {p.get('label')}: "
                       f"{p.get('plist')} — в прод-дереве файла нет, "
                       f"{'сошлось' if p.get('agrees') else 'РАСХОДИТСЯ'}")
        # Рычаг общей двери ЧТЕНИЯ (ADR-1202). Печать идёт ТОЙ ЖЕ дверью, что у
        # производителя (`format_shared_read_lever`), а не своей копией: две
        # копии разошлись бы в том, какой исход как звучит, и «НЕ ИЗМЕРЕНО» у
        # одного читателя стало бы «пусто» у другого. Ввоз не состоялся ⇒ это
        # САМОСТОЯТЕЛЬНЫЙ третий исход с названной причиной, а не тишина.
        try:
            from spa_core.monitoring.architecture_conformance import (
                format_shared_read_lever as _fmt_lever)
        except Exception as exc:                 # noqa: BLE001 — причина НАЗЫВАЕТСЯ
            out.append(f"   [РЫЧАГ ЧТЕНИЯ] НЕ ИЗМЕРЕНО: дверь печати не "
                       f"ввезена ({exc!r})")
        else:
            out.append("   " + _fmt_lever(data.get("shared_read_lever")))
    elif name == "code_sync_status.json":
        # ЗАЧЕМ ЭТА ВЕТКА. Поле `retired_instructions` (ADR-214, цикл #458)
        # писалось и не читалось НИКЕМ — писатель без потребителя, зеркало
        # ADR-209. Смысл поля прямой: `git checkout <ref> -- <путь>` НЕ удаляет,
        # поэтому правило, снятое владельцем на origin, продолжает лежать в
        # прод-дереве и управлять агентами, которые читают его ПЕРЕД работой
        # (CLAUDE.md §5). Молчание тут неотличимо от «всё в порядке».
        #
        # Население класса на день заведения читателя — НОЛЬ (03.09: `CLAUDE.md`
        # и все пять `.claude/rules/*.md` в прод-дереве побайтово совпадают с
        # origin). Сказано вслух намеренно: читатель заводится на предмет,
        # которого сейчас нет, и это не повод считать его лишним — он и нужен
        # ровно к тому дню, когда владелец правило снимет. Обратная сторона
        # (совпало ⇒ тишина) закреплена отдельным тестом, иначе «нечего
        # называть» неотличимо от «называть разучились».
        #
        # `_SUBJECT` здесь СОЗНАТЕЛЬНО не объявлен: предмет этого вердикта —
        # живое дерево, а не git-файл; объявить его значило бы давать находку
        # на каждую запись цикла (см. комментарий к `_SUBJECT`).
        result = data.get("result")
        out.append(f"   синхронизация кода с origin: {result}"
                     f" · origin_main {str(data.get('origin_main') or '?')[:9]}"
                     f" · файлов сменилось {_num(data, 'files_changed')}")
        if result not in (None, "SYNCED", "IN_SYNC"):
            out.append(f"   ⚠️  последняя синхронизация НЕ удалась: "
                         f"{data.get('detail') or 'причина не названа'} — дерево "
                         f"работает на ПРЕЖНЕМ коде")
        retired = data.get("retired_instructions")
        if retired is None:
            out.append(f"   [{_UNMEASURED}] снятые инструкции: поля нет в отчёте — "
                         f"сказать, не действует ли в дереве отменённое правило, НЕЧЕМ")
        elif retired:
            out.append(f"   🔴 ИНСТРУКЦИЙ, КОТОРЫХ НА origin БОЛЬШЕ НЕТ, а в дереве "
                         f"лежат: {len(retired)} — их продолжают читать ПЕРЕД работой, "
                         f"хотя владелец их снял (`git checkout` не удаляет):")
            for f in retired:
                out.append(f"      ! {f}")
            out.append(f"      удаление из прод-дерева — действие владельца "
                         f"(.claude/rules/deployment.md §6), сторож только НАЗЫВАЕТ")
        else:
            out.append("   снятых инструкций нет: состав `CLAUDE.md` + "
                         "`.claude/rules/` в дереве совпадает с origin")
        # Та же ветка про КОД (цикл #482). Отдельной строкой, а не припиской к
        # инструкциям, потому что это разные предметы и разная починка: снятое
        # правило продолжает УПРАВЛЯТЬ агентами, а снятый код лежит и числится
        # вечным дрейфом — из-за него синк каждые 10 минут снимал архив всего
        # кода (1300 архивов, 70 ГБ в /tmp на 04.09). Население класса в день
        # заведения строки — 13 (у инструкций тогда же было 0).
        retired_code = data.get("retired_code")
        if retired_code is None:
            out.append(f"   [{_UNMEASURED}] снятый код: поля нет в отчёте — сказать, "
                         f"не лежит ли в дереве код, удалённый на origin, НЕЧЕМ")
        elif retired_code:
            out.append(f"   🔴 КОДА, КОТОРОГО НА origin БОЛЬШЕ НЕТ, а в дереве лежит: "
                         f"{len(retired_code)} — чекаут его не удалит никогда, поэтому "
                         f"дрейфом он больше НЕ считается (иначе синк не сходится вечно):")
            for f in retired_code:
                out.append(f"      ! {f}")
            out.append(f"      удаление из прод-дерева — действие владельца "
                         f"(.claude/rules/deployment.md §6), сторож только НАЗЫВАЕТ")
        else:
            out.append("   снятого кода нет: всё, что расходится с origin, "
                         "чекаут способен свести")
    elif name == "adapter_feed_divergence.json":
        # Сверка ДВУХ артефактов адаптеров об одном протоколе (ADR-060 D6).
        # Рода расхождений печатаются РАЗНЫМИ словами намеренно: «оба фида
        # наблюдают и не сходятся» (инвариант 2, fail-CLOSED) и «одна сторона
        # подставила литерал, потому что не наблюдала» — разные аварии с разной
        # починкой, и одинаковая формулировка увела бы починку не туда.
        c = data.get("counts") or {}
        findings = data.get("findings") or []
        out.append(f"   сверка двух фидов адаптеров: {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')}); "
                   f"протоколов сверено: {len(data.get('compared_protocols') or [])}")
        # Слово «не измерено» у этого производителя живёт в ДВУХ контейнерах:
        # общий на всю сверку (`unchecked`, ниже) и ПОАГЕНТНЫЙ — находка с
        # `severity: UNCHECKED`. Счётчик `counts.unchecked` складывает оба, и
        # вердикт всей сверки поднимается до UNCHECKED от любого из них
        # (`adapter_feed_divergence.run`: `if counts["unchecked"]` — первым, то
        # есть ВЫШЕ CRITICAL). Печатался же только первый: фильтр находок стоял
        # на `("CRITICAL", "WARN")`. Замер 31.08 (цикл #445) на живом артефакте:
        # `overall: UNCHECKED`, `counts.unchecked: 1`, список `unchecked` ПУСТ,
        # и единственная причина вердикта — `pendle: доходность не измерена` —
        # не звучала в обязательном шаге ни словом. `pendle` — это 20 % книги и
        # дословно тот протокол, ради которого модуль написан (его docstring).
        # Класс — тот же, что чинили в #236 для `architecture_conformance`
        # (голое число вместо причины) и в #426 для `slo_unassigned`: починка
        # была сделана ОДИН раз для ОДНОГО контейнера и не доехала до второго.
        # Порядок печати повторяет ранжирование самого производителя: «не
        # измерено» идёт первым, потому что первым же поднимает вердикт.
        by_sev: dict[str, list] = {}
        for x in findings:
            if isinstance(x, dict):
                by_sev.setdefault(str(x.get("severity") or _UNMEASURED), []).append(x)
        unchecked_f = by_sev.pop("UNCHECKED", [])
        for f in unchecked_f[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {f.get('message')}")
        if unchecked_f[6:]:
            out.append(f"   … ещё {len(unchecked_f) - 6} находк(и) «не измерено» в отчёте")
        loud = by_sev.pop("CRITICAL", []) + by_sev.pop("WARN", [])
        for f in loud[:8]:
            out.append(f"   [{f.get('severity')}] {f.get('message')}")
        if loud[8:]:
            out.append(f"   … ещё {len(loud) - 8} наход(ок) CRITICAL/WARN в отчёте")
        # INFO-строки (расхождение ПРОВЕНАНСА TVL) не печатаются поимённо: их
        # шесть каждый день, состояние уже названо и решено (ADR-053), и вынос
        # их в обязательный шаг научил бы читателя пролистывать весь блок.
        # Это осознанная агрегация, а не пропуск: число звучит.
        info_n = len(by_sev.pop("INFO", []))
        if info_n:
            out.append(f"   … и {info_n} INFO-строк(и) о провенансе TVL "
                       f"(константа против живого — состояние названо, ADR-053)")
        # ПАМЯТЬ (ADR-206): один снимок отвечает «расходятся ли СЕЙЧАС», и до
        # 01.09 другого ответа не было вовсе — отчёт перезаписывался, и «мигает
        # или живёт» решалось тем, кто случайно посмотрел в нужную секунду
        # (замер карточки: 27.08 1.69 пп → через 4 ч сошлись → 31.08 6.04 пп со
        # СМЕНОЙ ЗНАКА). Здесь звучит рецидив, а не мгновение.
        # Блока `history` НЕТ — здесь молчим НАМЕРЕННО. Ответ на «почему его нет»
        # даёт `_schema_gap` по объявлению в `_READ_SCHEMA`, и только он умеет
        # отличить «производитель его не пишет» (расхождение) от «отчёт написан
        # ДО доставки ключа» (ждём такта). Собственная строка здесь повторила бы
        # аварию #248: находка о полностью здоровом контуре теми же словами, что
        # настоящая, — и читатель перестаёт верить обеим.
        hist = data.get("history")
        if isinstance(hist, dict) and hist.get("status") != "OK":
            out.append(f"   [НЕ ИЗМЕРЕНО] память расхождений: "
                       f"{hist.get('reason') or _UNMEASURED} — это НЕ «расхождений не было»")
        elif isinstance(hist, dict):
            rows = hist.get("by_key") or {}
            trunc = (" ⚠️ окно обрезано возрастом журнала: покрыто "
                     f"{hist.get('covered_days')} сут из {hist.get('window_days')}"
                     if hist.get("window_truncated") else "")
            if rows:
                out.append(f"   память за {hist.get('window_days')} сут: "
                           f"{len(rows)} род(а/ов) расхождений{trunc}")
                for row in sorted(rows.values(),
                                  key=lambda r: -(r.get("snapshots_diverged") or 0))[:4]:
                    out.append(f"      ↺ {row.get('protocol')}/{row.get('kind')}: "
                               f"разошлись на {row.get('snapshots_diverged')} снимк(е/ах), "
                               f"разница пп {row.get('delta_pp_min')}…{row.get('delta_pp_max')} "
                               f"(медиана {row.get('delta_pp_median')}), последний раз "
                               f"{row.get('last_seen')}")
            else:
                out.append(f"   память за {hist.get('window_days')} сут: расхождений не "
                           f"записано{trunc}")
            if hist.get("blind_snapshots"):
                out.append(f"   [НЕ ИЗМЕРЕНО] снимков, о которых сторож отказался судить: "
                           f"{hist.get('blind_snapshots')} — «расхождений нет» о них не "
                           f"сказано, сказано «судить было нечем»")
        # Остаток — тяжесть, о которой эта ветка не знает. Немой `continue`
        # здесь и был бы рецидивом: разбор обязан быть ИСЧЕРПЫВАЮЩИМ, иначе
        # новый род находки у производителя молча исчезнет из единственного
        # обязательного читателя (у этого артефакта другого нет — мост
        # `findings_bridge` его находки не собирает вовсе).
        for sev in sorted(by_sev):
            for f in by_sev[sev][:4]:
                out.append(f"   [{sev}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:4]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
    elif name == "apy_composition.json":
        # Из чего ставка СОСТОИТ (ADR-230). Два рода печатаются разными словами
        # намеренно: «ставка держится на раздаче токена» и «пул выбран сегодняшним
        # порядком TVL» — разные предметы с разной починкой, и одинаковая
        # формулировка увела бы её не туда. «Не измерено» идёт ПЕРВЫМ, потому что
        # первым же поднимает вердикт у производителя.
        c = data.get("counts") or {}
        out.append(f"   состав ставок адаптеров: {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"unchecked={_num(c, 'unchecked')}); ключей с наблюдением этого "
                   f"прогона: {len(data.get('observed_adapters') or [])}")
        for line in (data.get("unchecked") or []):
            out.append(f"   [НЕ ИЗМЕРЕНО] {line}")
        for f in (data.get("findings") or []):
            out.append(f"   [{f.get('severity') or _UNMEASURED}] "
                       f"{f.get('message') or _UNMEASURED}")
        if data.get("book_note"):
            out.append(f"   ℹ️ книга не прочитана ({data['book_note']}) — находки НЕ "
                       f"поднимались до CRITICAL; это ограничение, а не зачёт")
        hist = data.get("history") or {}
        if hist.get("status") != "OK":
            out.append(f"   память состава: {_UNMEASURED} — "
                       f"{hist.get('reason') or 'причина не названа'}")
        else:
            changed = {k: v for k, v in (hist.get("by_adapter") or {}).items()
                       if v.get("winner_changes")}
            trunc = (" ⚠️ окно обрезано возрастом журнала"
                     if hist.get("window_truncated") else "")
            if changed:
                out.append(f"   память: победитель хинта менялся у "
                           f"{len(changed)} ключ(а/ей) за {hist.get('covered_days')} сут"
                           f"{trunc}")
                for k, v in changed.items():
                    out.append(f"      ↺ {k}: смен {v['winner_changes']}, разных пулов "
                               f"{v['distinct_pools']}, ставка "
                               f"{v['apy_min']}…{v['apy_max']}")
            if hist.get("blind_snapshots"):
                out.append(f"   [СЛЕПОТА] снимков со строкой «не измерено»: "
                           f"{hist['blind_snapshots']} — это НЕ «состав сходился»")
    elif name == "decision_reproducibility.json":
        # Вопрос §49 ТЗ CIO: один снимок, N процессов — тот же ли ответ. Число
        # прогонов печатается ВСЕГДА и рядом с вердиктом: «воспроизводимо на 3»
        # и «воспроизводимо на 100» — разные утверждения, и умолчание 3 не смеет
        # читаться как дословный опыт владельца.
        c = data.get("counts") or {}
        out.append(f"   воспроизводимость расчёта: {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')}); "
                   f"прогонов на снимок: {data.get('runs') or _UNMEASURED}")
        for m in (data.get("measurements") or []):
            if not isinstance(m, dict):
                continue
            v = m.get("verdict") or _UNMEASURED
            if v == "UNCHECKED":
                out.append(f"   [НЕ ИЗМЕРЕНО] {m.get('key')}: {m.get('reason')}")
            elif v != "OK":
                out.append(f"   [{v}] {m.get('key')}: {m.get('distinct_outputs')} "
                           f"разных ответа(ов) на {m.get('runs_completed')} прогонах "
                           f"ОДНОГО снимка")
                for d in (m.get("differences") or [])[:3]:
                    out.append(f"      {d}")
        for f in (data.get("findings") or []):
            if isinstance(f, dict) and f.get("severity") in ("WARN", "INFO"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        out.append("   ADVISORY: капитал по этому вердикту НЕ двигается — замер идёт "
                   "в песочнице (копия снимка), живое data/ не меняется")
    elif name == "marginal_apy_at_size.json":
        # §12 ТЗ CIO: «если vault показывает 8% APY, это не означает, что $40k
        # можно разместить под 8%». Ответ «учитывается ли» — НЕТ, целевая функция
        # линейна по ставке. Печатаем не только сегодняшнюю ошибку (она мала), но
        # и ГРАНИЦУ, которую держит сама политика, и капитал, на котором граница
        # догоняет требуемую выгоду перекладки: сегодняшняя малость — свойство
        # масштаба, а не свойство расчёта, и читаться как «вопрос закрыт» она не
        # должна.
        c = data.get("counts") or {}
        out.append(f"   влияние нашего размера на ставку: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        upct = data.get("unmeasured_capital_pct")
        if upct:
            out.append(f"   [СЛЕПОТА] {upct} % развёрнутого капитала стоит в пулах с "
                       f"ЛИТЕРАЛЬНЫМ TVL — знаменателя разбавления там нет")
        b = data.get("policy_bound") or {}
        if b:
            out.append(f"   граница политики: позиция ${b.get('position_usd', 0):,.0f} "
                       f"в пуле на TVL-floor ${b.get('tvl_floor_usd', 0):,.0f} ⇒ доля "
                       f"{b.get('worst_case_share_pct')} %, приведённая ошибка "
                       f"{b.get('worst_case_error_pp_blended')} пп")
        sc = data.get("scale_ceiling") or {}
        if sc.get("capital_usd_at_crossing"):
            out.append(f"   потолок масштаба: приведённая ошибка догоняет требуемую "
                       f"выгоду {sc.get('min_gain_pp')} пп при капитале "
                       f"${sc['capital_usd_at_crossing']:,.0f}")
        elif sc.get("reason"):
            out.append(f"   потолок масштаба: {_UNMEASURED} — {sc['reason']}")
        for f in (data.get("findings") or []):
            if isinstance(f, dict) and f.get("severity") in ("CRITICAL", "WARN"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: целевая функция оптимизатора НЕ трогается — правка "
                   "ранжирующего числа money-path, решение владельца")
    elif name == "rebalance_cost_evidence.json":
        # §49 ТЗ CIO «Costs». Печатаем не только вердикт, но и РАЗЛОЖЕНИЕ и
        # СТОРОНУ ошибки: «стоимость учитывается» — правда, но она заряжается
        # тремя литералами, а газ при этом наблюдается живьём в той же единице.
        # Заряженная дороже наблюдённой означает ложные отказы перекладки, то
        # есть неподвижную книгу — ровно ту жалобу, с которой начато ТЗ.
        c = data.get("counts") or {}
        out.append(f"   стоимость перекладки в решении: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        ch = data.get("charged") or {}
        if ch:
            out.append(f"   заряжено ${ch.get('total_usd', 0):,.2f} = газ "
                       f"${ch.get('gas_usd', 0):,.2f} + слиппедж "
                       f"${ch.get('slippage_usd', 0):,.2f} + мост "
                       f"${ch.get('bridge_usd', 0):,.2f}"
                       + ("" if ch.get("consistent") else
                          "  ⚠️ разложение РАЗОШЛОСЬ с `_move_cost_usd`"))
        s = data.get("substitution") or {}
        if s:
            out.append(f"   газ: заряжено ${s.get('gas_usd_charged', 0):,.2f} против "
                       f"наблюдённых ${s.get('gas_usd_observed', 0):.4f} "
                       f"(×{s.get('gas_ratio_charged_over_observed')})")
            out.append(f"   payback {s.get('payback_days_charged')} → "
                       f"{s.get('payback_days_on_observed_gas')} дн. при горизонте "
                       f"{s.get('max_payback_days')}; зазор гейта "
                       f"×{s.get('gate_flip_margin')}; вердикт переворачивается: "
                       f"{s.get('verdict_would_flip')}")
            band = s.get("false_refusal_band_days")
            if band:
                out.append(f"   [СЛЕПОТА] полоса ложного отказа: при заряженном "
                           f"payback от {band[0]} до {band[1]} дн. решение говорит "
                           f"HOLD на стоимости, которой цепь не берёт")
        elif not (data.get("unchecked") or []):
            out.append(f"   подстановка наблюдённого газа: {_UNMEASURED}")
        for f in (data.get("findings") or []):
            if isinstance(f, dict) and f.get("severity") in ("CRITICAL", "WARN"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: `_move_cost_usd` и пороги демпфера НЕ трогаются — "
                   "подстановка наблюдённого газа меняет гейт, решающий о движении "
                   "капитала, это money-path и решение владельца")
    elif name == "apy_forecast_accuracy.json":
        # §49 ТЗ CIO «Forecast accuracy». Печатаем ТРИ разных ответа, потому что
        # это три разных утверждения и одно не заменяет другого: (1) на какой
        # популяции вообще снята калибровка, (2) насколько прогноз врёт по
        # величине и КУДА, (3) хватает ли этой ошибки, чтобы перевернуть гейт.
        # Один только вердикт читался бы как «прогноз проверен», тогда как
        # полностью сверенных дней может быть один на всю историю.
        c = data.get("counts") or {}
        out.append(f"   точность прогноза перекладки: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        pop = data.get("population") or {}
        if pop:
            out.append(f"   популяция: наблюдено {pop.get('days_observed')} дн., "
                       f"сверено {pop.get('scoreable')}, существенных "
                       f"{pop.get('band_material')}, ПОЛНОСТЬЮ сверено "
                       f"{pop.get('fully_checked')} (горизонт "
                       f"{pop.get('horizon_days')} дн.)")
        mag = data.get("magnitude") or {}
        if mag.get("n"):
            out.append(f"   обещано/вышло на {mag['n']} существенных дн.: "
                       f"{mag.get('min')}…{mag.get('max')} при медиане "
                       f"{mag.get('median')}")
        elif mag.get("reason"):
            out.append(f"   обещано/вышло: {_UNMEASURED} — {mag['reason']}")
        g = data.get("gate_relation") or {}
        if g.get("tightest_gate_margin"):
            out.append(f"   худшее завышение ×{g.get('worst_ratio_observed')} против "
                       f"самого узкого зазора гейта ×{g.get('tightest_gate_margin')} "
                       f"({g.get('margin_consumed_pct')} % зазора); гейт "
                       f"переворачивается: {g.get('error_exceeds_margin')}")
        for d in (data.get("sign_disagreements") or [])[:3]:
            out.append(f"   [СТОРОНА] {d.get('cycle_date')}: обещано "
                       f"{d.get('claimed_usd_per_day')} $/дн., вышло "
                       f"{d.get('realised_usd_per_day')} $/дн. — прогноз и факт "
                       f"разошлись ЗНАКОМ")
        for f in (data.get("findings") or []):
            if isinstance(f, dict) and f.get("severity") in ("CRITICAL", "WARN"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: прогноз и гейты `gain_above_band` / "
                   "`payback_within_horizon` НЕ трогаются — подстройка прогноза "
                   "меняет решение о движении капитала, это money-path")
    elif name == "cio_shadow_replay.json":
        # §38 ТЗ CIO «Historical replay». Печатаем ТРИ руки в ДВУХ колонках
        # стоимости, а не один «лучший» ответ: вопрос ТЗ — не «какая доходность
        # выше», а «улучшился ли risk-adjusted realized NET return», и разница
        # между валовой и чистой доходностью здесь и есть весь предмет.
        c = data.get("counts") or {}
        out.append(f"   исторический прогон CIO-тени: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        pop = data.get("population") or {}
        if pop:
            out.append(f"   популяция: наблюдено {pop.get('days_observed')} дн., "
                       f"общих сверенных {pop.get('common_scored_days')} из "
                       f"{pop.get('day_pairs')}; вердикты {pop.get('verdicts')}")
        for column, block in (data.get("comparison") or {}).items():
            if not isinstance(block, dict):
                continue
            if block.get("verdict"):
                out.append(f"   [{column}] {_UNMEASURED} — {block.get('reason')}")
                continue
            net = block.get("net_apy_pct") or {}
            out.append(f"   [{column}] чистая APY: книга {net.get('current')} % · "
                       f"тень {net.get('cio_hold')} % · оптимум {net.get('cio_opt')} % "
                       f"⇒ лучшая рука {block.get('best_net_arm')}; валовые "
                       f"расходятся на {block.get('gross_spread_pp')} пп")
        fr = data.get("false_rebalances") or {}
        if fr.get("checked"):
            out.append(f"   ложных перекладок {fr.get('false')} из "
                       f"{fr.get('checked')} проверяемых (не окупаются за "
                       f"{fr.get('max_payback_days')} дн.); не сверено "
                       f"{fr.get('unchecked')}")
        elif fr.get("verdict"):
            out.append(f"   ложные перекладки: {_UNMEASURED} — {fr.get('reason')}")
        for f in (data.get("findings") or []):
            if isinstance(f, dict) and f.get("severity") in ("CRITICAL", "WARN"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: прогон НИЧЕГО не двигает — порог оборота, "
                   "стоимость хода и гейты ADR-060 остаются как есть; правка по "
                   "его итогам money-path и решение владельца")
    elif name == "cio_failure_modes.json":
        # §47 ТЗ CIO «Failure modes». Печатаем ПОКРЫТИЕ, а не число находок:
        # вопрос ТЗ — «на скольких из десяти названных деградаций система НЕ
        # перекладывает книгу», и «отказывает на 3 из 10» с «5 находок»
        # читаются совершенно по-разному.
        c = data.get("counts") or {}
        t = data.get("tally") or {}
        total = data.get("conditions_total")
        out.append(f"   отказ пути решения на деградации входа: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if t:
            out.append(f"   из {total} названных владельцем деградаций: "
                       f"отказывает {t.get('REFUSES')} · частично "
                       f"{t.get('PARTIAL')} · НЕ отказывает {t.get('PROCEEDS')} · "
                       f"не измерено {t.get('UNCHECKED')}")
        for pr in (data.get("probes") or []):
            if pr.get("outcome") in ("PROCEEDS", "PARTIAL"):
                out.append(f"   [{pr['outcome']}] «{pr.get('owner_wording')}» — "
                           f"{pr.get('detail')}")
        for f in (data.get("findings") or []):
            if f.get("severity") in ("CRITICAL", "WARN"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        # Вторая ось (ADR-992): переживает ли отказ гейта шесть скрытых ступеней
        # ADR-991 на пути к записи цели. Печатается ИМЕННОЙ веткой: артефакт схемы
        # v1 оси не несёт — тогда строка говорит «не измерено», а не «пережил».
        pg = data.get("post_gate")
        if isinstance(pg, dict):
            t2 = pg.get("tally") or {}
            out.append(f"   отказ гейта на пути к записи (ADR-992): "
                       f"{pg.get('verdict') or _UNMEASURED} — сцен {_num(t2, 'total')}: "
                       f"переживает {_num(t2, 'SURVIVES')} · ОТМЕНЁН {_num(t2, 'UNDONE')} · "
                       f"не измерено {_num(t2, 'UNMEASURED')}")
            for sc in (pg.get("scenes") or []):
                if sc.get("outcome") == "UNDONE":
                    out.append(f"   [UNDONE] «{sc.get('title')}» — ступень "
                               f"{', '.join(sc.get('undone_by') or [])}: {sc.get('detail')}"[:400])
                elif sc.get("outcome") == "UNMEASURED":
                    out.append(f"   [НЕ ИЗМЕРЕНО] «{sc.get('title')}»: "
                               f"{sc.get('unmeasured_reason') or 'причина не названа'}"[:300])
                elif sc.get("record_divergence"):
                    out.append(f"   [WARN] «{sc.get('title')}» — запись несёт свежий капитал без "
                               f"одобрения первого гейта: {sc.get('fresh_beyond_gate_usd')}"[:400])
            od = pg.get("order") or {}
            if od.get("verdict") != "measured":
                out.append(f"   [НЕ ИЗМЕРЕНО] порядок ступеней после гейта: "
                           f"{od.get('reason') or 'причина не названа'}"[:300])
        else:
            out.append("   [НЕ ИЗМЕРЕНО] вторая ось §47 (отказ гейта на пути к записи, "
                       "ADR-992): артефакт схемы v1, оси в нём нет — перемерить прибором")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: ни одна дверь этим замером не строится — "
                   "добавить отказ в путь решения значит изменить путь, по "
                   "которому двигается капитал, это решение владельца")
    elif name == "cio_explainability.json":
        # §44 ТЗ CIO «Explainability». Печатаем СОСТАВ объяснения, а не число
        # находок: вопрос ТЗ — «сколько из восьми названных владельцем фактов
        # система произносит о своём решении», и «произносит 2 из 8» с «5
        # находок» читаются совершенно по-разному. Отдельной строкой — разрез
        # SILENT/ABSENT: «измерено, но молчим» чинится предложением, «не
        # считает никто» — измерителем, и путать их дорого.
        c = data.get("counts") or {}
        t = data.get("tally") or {}
        ctrl = data.get("control") or {}
        out.append(f"   состав объяснения владельцу: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            out.append(f"   [НЕ ИЗМЕРЕНО] положительный контроль не пройден — "
                       f"{ctrl.get('reason') or 'причина не названа'}; счёт по "
                       f"фактам не читать")
        elif t:
            out.append(f"   книга «{data.get('subject_book')}»: из "
                       f"{data.get('facts_total')} фактов владельца "
                       f"произносится {t.get('SPOKEN')} · измерено, но молчим "
                       f"{t.get('SILENT')} · не считает никто {t.get('ABSENT')} "
                       f"· объяснять нечего {t.get('UNCHECKED')}")
        layer = data.get("explanation_layer") or {}
        if layer:
            out.append(f"   читатели объяснения: "
                       f"{', '.join(layer.get('consumers') or []) or 'НЕТ НИ ОДНОГО'}"
                       f" · в ежедневном отчёте: "
                       f"{'да' if layer.get('in_daily_channel') else 'НЕТ'}")
        # Ось ADR-990: о ТОМ ли ходе фраза. Печатается именной веткой, а не
        # числом находок: «HOLD во фразе в 11 из 11 дней с ходом» и «одна
        # CRITICAL» читаются совершенно по-разному. Артефакт прежней версии
        # раздела не несёт — это «НЕ ИЗМЕРЕНО — до ADR-990», а не «чисто».
        axis = data.get("executed_move")
        if not isinstance(axis, dict):
            out.append("   о том ли ходе объяснение (ADR-990): НЕ ИЗМЕРЕНО — "
                       "артефакт до ADR-990, раздела `executed_move` нет")
        elif axis.get("status") != "measured":
            out.append(f"   [НЕ ИЗМЕРЕНО] о том ли ходе объяснение (ADR-990): "
                       f"{axis.get('reason') or 'причина не названа'}")
        else:
            d = axis.get("days") or {}
            h = axis.get("held_book") or {}
            latest = axis.get("latest") or {}
            out.append(f"   о том ли ходе объяснение (ADR-990): дней тени "
                       f"{_num(axis, 'shadow_days')}, с исполненным ходом "
                       f"{_num(axis, 'days_with_executed_moves')}, из них HOLD во фразе "
                       f"{_num(d, 'hold_while_book_moved')} · другой ход "
                       f"{_num(d, 'different_move')} · ход не исполнен "
                       f"{_num(d, 'move_not_executed')} · «держит» расходится с трейлом у "
                       f"{_num(h, 'differs')} · сегодня: {latest.get('status') or _UNMEASURED}")
        for f in (data.get("findings") or []):
            if f.get("severity") in ("CRITICAL", "WARN"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: ни одно предложение во фразу владельцу этим "
                   "замером не дописывается — что система говорит о движении "
                   "денег, решает владелец")
    elif name == "cio_kill_switch_controls.json":
        # §42 ТЗ CIO «Kill switch». Печатаем СОСТАВ органов остановки, а не
        # число находок: вопрос ТЗ — «сколько из трёх названных владельцем
        # ручек у него есть и что каждая делает», и «есть 1 из 3, одна подменена»
        # с «4 находки» читаются совершенно по-разному. Отдельной строкой —
        # отделимость: это ВТОРОЕ требование §42, у него свой ответ.
        c = data.get("counts") or {}
        t = data.get("tally") or {}
        ctrl = data.get("control") or {}
        out.append(f"   органы остановки у владельца: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            out.append(f"   [НЕ ИЗМЕРЕНО] положительный контроль не пройден — "
                       f"{ctrl.get('reason') or 'причина не названа'}; счёт по "
                       f"органам не читать")
        else:
            out.append(f"   из {data.get('controls_total')} названных владельцем: "
                       f"есть {t.get(_PRESENT)} · подменены другим эффектом "
                       f"{t.get(_CONFLATED)} · отсутствуют {t.get(_ABSENT)} · "
                       f"не измерено {t.get(_UNCHECKED_KEY)}")
            for ctl in (data.get("controls") or []):
                if ctl.get("outcome") in (_CONFLATED, _ABSENT):
                    out.append(f"   [{ctl['outcome']}] «{ctl.get('owner_wording')}» — "
                               f"{ctl.get('detail')}")
            sep = data.get("separability") or {}
            out.append(f"   остановка без остановки наблюдения: "
                       f"{sep.get('verdict') or _UNMEASURED} — {sep.get('reason')}")
            # ADR-988: две оси, которых артефакт до #1105 не знал. Отсутствие
            # ключа — артефакт снят прибором ПРЕЖНЕЙ версии, и это печатается
            # как «не измерено», а не пропускается молча.
            trim = data.get("trim_under_door")
            if isinstance(trim, dict):
                out.append(f"   аварийный выход под тримом ADR-850: "
                           f"{trim.get('verdict') or _UNMEASURED} — "
                           f"{trim.get('detail') or trim.get('unchecked_reason')}")
            else:
                out.append("   аварийный выход под тримом ADR-850: НЕ ИЗМЕРЕНО — "
                           "артефакт снят прибором без этой оси (до ADR-988)")
            cand = data.get("pause_auto_execution_candidate")
            if isinstance(cand, dict):
                out.append(f"   кандидат органа PAUSE AUTO EXECUTION "
                           f"({cand.get('candidate')}): "
                           f"{cand.get('verdict') or _UNMEASURED} — "
                           f"{cand.get('detail') or cand.get('unchecked_reason')}")
            else:
                out.append("   кандидат органа PAUSE AUTO EXECUTION: НЕ ИЗМЕРЕНО — "
                           "артефакт снят прибором без этой оси (до ADR-988)")
        for f in (data.get("findings") or []):
            if f.get("severity") in ("CRITICAL", "WARN"):
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: ни один орган остановки этим замером не "
                   "строится — дать владельцу ручку, меняющую движение денег, "
                   "это решение владельца")
    elif name == "cio_auto_execution_limits.json":
        # §41 ТЗ CIO «Auto-execution limits». Печатаем СОСТАВ ограничений и
        # ПОВЕРХНОСТЬ, на которой каждое связывает, а не число находок: «нет 6
        # из 12, у 2 порог зашит в коде» и «12 находок» читаются совершенно
        # по-разному. Отдельной строкой — полусвязанные: ограничение, которое
        # работает у того, кто ПРЕДЛАГАЕТ, и молчит у того, кто ДОПУСКАЕТ, в
        # сводке «есть/нет» неотличимо от полностью работающего.
        c = data.get("counts") or {}
        t = data.get("tally") or {}
        ctrl = data.get("control") or {}
        out.append(f"   ограничения auto-execution: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            out.append(f"   [НЕ ИЗМЕРЕНО] положительный контроль не пройден — "
                       f"{ctrl.get('reason') or 'причина не названа'}; счёт по "
                       f"ограничениям не читать")
        else:
            out.append(f"   из {data.get('limits_total')} названных владельцем: "
                       f"связывают с ручкой владельца {t.get(_BINDING)} · порог "
                       f"зашит в коде {t.get(_LITERAL)} · объявлены, но не "
                       f"спрашиваются {t.get(_DECLARED_INERT)} · отсутствуют "
                       f"{t.get(_ABSENT)} · не измерено {t.get(_UNCHECKED_KEY)}")
            for lim in (data.get("limits") or []):
                if lim.get("outcome") in (_DECLARED_INERT, _ABSENT, _LITERAL):
                    out.append(f"   [{lim['outcome']}] «{lim.get('owner_wording')}» "
                               f"— {lim.get('detail')}")
                for gap in (lim.get("gaps") or []):
                    out.append(f"   [ПОЛОВИНА] «{lim.get('owner_wording')}» на "
                               f"`{gap.get('surface')}`: {gap.get('gap')}")
        for f in (data.get("findings") or []):
            if f.get("severity") == "CRITICAL":
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: ни один порог этим замером не меняется и ни "
                   "одно недостающее ограничение не строится — это money-path "
                   "и решение владельца")
    elif name == "cio_target_producers.json":
        # Остаток ADR-250. Печатаем ПОИМЁННО производителей, у которых
        # ограничение не стои́т, и СОСТАВ живых книг — а не число находок:
        # «у двух производителей из пяти не стои́т ни одно из трёх» и «6 находок»
        # читаются совершенно по-разному. Живые книги идут отдельной строкой
        # потому, что именно они отличают теорию от сегодняшнего состояния.
        c = data.get("counts") or {}
        ctrl = data.get("control") or {}
        out.append(f"   производители цели: {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            out.append(f"   [НЕ ИЗМЕРЕНО] положительный контроль не пройден — "
                       f"{ctrl.get('reason') or 'причина не названа'}; счёт по "
                       f"производителям не читать")
        else:
            silent: dict = {}
            for row in (data.get("matrix") or []):
                if row.get("outcome") == "SILENT":
                    silent.setdefault(row["producer"], []).append(
                        row.get("owner_wording"))
            out.append(f"   производителей цели {len(data.get('producers') or [])}; "
                       f"принимают нарушающую цель хотя бы по одному "
                       f"ограничению владельца: {len(silent)}")
            for producer, wordings in sorted(silent.items()):
                out.append(f"   [SILENT] {producer} — не стои́т: "
                           + "; ".join(f"«{w}»" for w in wordings))
        for book in (data.get("live_books") or []):
            if book.get("unchecked"):
                out.append(f"   [НЕ ИЗМЕРЕНО] книга {book.get('artifact')}: "
                           f"{book['unchecked']}")
            elif book.get("over_declared_cap"):
                out.append(f"   [СОСТОЯНИЕ] книга {book.get('artifact')} держит "
                           f"СЕГОДНЯ {book.get('t3_share'):.1%} в T3 при "
                           f"объявленном потолке "
                           f"{book.get('t3_declared_cap'):.0%} — разрыв не "
                           f"теоретический")
        for f in (data.get("findings") or []):
            if f.get("severity") == "CRITICAL":
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: недостающее ограничение этим замером НЕ "
                   "строится и ни один порог не меняется — это money-path и "
                   "решение владельца")
    elif name == "cio_component_map.json":
        # §46 ТЗ CIO. Два ответа порознь, потому что вопросов в §46 два:
        # «есть ли эквивалент» (чтобы не строить второй) и «несёт ли цепь ход».
        # Печатать только первое значило бы отчитаться «карта построена» о
        # ступени, чей продукт никто не читает.
        c = data.get("counts") or {}
        ctrl = data.get("positive_control") or {}
        out.append(f"   карта компонентов (§46): {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            failed = [k for k, v in (ctrl.get("checks") or {}).items() if not v]
            out.append("   [НЕ ИЗМЕРЕНО] положительный контроль не пройден "
                       f"({', '.join(failed) or 'причина не названа'}) — счёт "
                       "по §46 не читать")
        else:
            out.append(f"   эквивалент есть у {data.get('stages_present')} из "
                       f"{data.get('stages_total')} ступеней владельца; "
                       f"стыков несут ход {data.get('edges_wired')} из "
                       f"{data.get('edges_total')}")
            for e in (data.get("edges") or []):
                if e.get("verdict") in ("ONE_WAY", "DEAD_END", "UNCHECKED"):
                    out.append(f"   [{e['verdict']}] {e.get('from_name')} → "
                               f"{e.get('to_name')}: {e.get('note') or ''}"[:400])
            # Третья ось (ADR-991). Печатаются ТРИ числа порознь: скрытые ступени ·
            # стыки, где переписчиков не измерили · инверсии порядка. Схема v1 этой
            # оси не несёт — тогда строка говорит «ось не измерена», а не «ноль».
            if "hidden_stages" in data:
                hidden = data.get("hidden_stages") or []
                out.append(f"   скрытых ступеней на носителе: {len(hidden)} "
                           f"(площадок {_num(data, 'hidden_stage_sites')}; стыков с НЕ "
                           f"ИЗМЕРЕННЫМИ переписчиками "
                           f"{_num(data, 'rewriters_unmeasured_edges')})"
                           + (f": {', '.join(hidden)}" if hidden else ""))
                out.append(f"   инверсий порядка против карты владельца: "
                           f"{_num(data, 'order_inversions')} · ступеней вне сквозного "
                           f"пути: {_num(data, 'stages_off_path')}")
                for rel, od in (data.get("stage_order") or {}).items():
                    if od.get("verdict") == "measured":
                        out.append(f"   живой порядок ({rel}, корень `{od.get('root')}`): "
                                   f"{' → '.join(od.get('live_order') or [])}"[:400])
                    else:
                        out.append(f"   [НЕ ИЗМЕРЕНО] порядок ({rel}): "
                                   f"{od.get('reason') or 'причина не названа'}"[:300])
            else:
                out.append("   [НЕ ИЗМЕРЕНО] третья ось §46 (скрытые ступени · порядок): "
                           "артефакт схемы v1, оси в нём нет — перемерить прибором")
        for f in (data.get("findings") or [])[:6]:
            out.append(f"   [{(f.get('severity') or '').upper()}] {f.get('text')}"[:400])
        out.append("   ADVISORY: разорванный стык этим замером НЕ соединяется и "
                   "ни одна ступень не переносится — это money-path и решение "
                   "владельца")
    elif name == "cio_outcome_independence.json":
        # Заказ #517. Печатается СНАЧАЛА вердикт, потом ПОЧЕМУ: ответ «не
        # существует» верен, но его обоснование и есть содержание — оно говорит
        # владельцу, что ступень нельзя оживить правкой кода.
        c = data.get("counts") or {}
        ctrl = data.get("positive_control") or {}
        cands = data.get("candidates") or []
        per = data.get("per_candidate_verdict") or []
        ident = data.get("identity") or {}
        out.append(f"   независимое наблюдение исхода книги: "
                   f"{data.get('verdict') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            out.append("   [НЕ ИЗМЕРЕНО] положительный контроль не прошёл — "
                       "вердикту ниже верить нельзя")
        indep = sum(1 for v in per if v.get("independent"))
        out.append(f"   кандидатов {len(cands)}, независимых {indep}; личность "
                   f"нашего счёта задана: {'да' if ident.get('configured') else 'НЕТ'}")
        for f in (data.get("findings") or [])[:6]:
            out.append(f"   [{(f.get('severity') or '').upper()}] {f.get('text')}"[:400])
        out.append("   ADVISORY: ничего не соединено; оживить сверку нельзя правкой "
                   "кода — нужны наблюдатель вне `spa_core/execution/` и реальный "
                   "капитал на цепи, оба решения владельца")
    elif name == "shadow_blockade_attribution.json":
        # Заказ G5 (ADR-271). Порядок строк — порядок вопроса: сперва КОГО
        # назвала блокада, затем ЧЕЙ вход его связывает, и только потом причина
        # выше по течению. Владелец, увидев одно имя гейта, пошёл бы крутить
        # бюджет — ручку, которая на 11 из 21 дня не при чём.
        from spa_core.monitoring.shadow_blockade_attribution import format_report
        out.extend(format_report(data))
    elif name == "target_stability.json":
        # Заказ #534. Порядок строк — порядок вопроса: сперва ДЕТЕРМИНИЗМ
        # производителя и полнота возмущения (без них маржа не число, а
        # украшение), затем сколько КАПИТАЛА стои́т на марже меньше собственного
        # хода ставки, и только потом поимённые строки.
        from spa_core.monitoring.target_stability import format_report
        out.extend(format_report(data))
    elif name == "ranking_tie_census.json":
        # Заказ #535. Порядок строк — порядок вопроса: сперва КВАНТ ранжируемой
        # ставки и тай-брейк (перепись ничьих ничего не стои́т, если возмущение
        # идёт ниже кванта — так и вышло в первой редакции прибора), затем ДВА
        # ярлыка рядом, и только потом поимённые пары.
        from spa_core.monitoring.ranking_tie_census import format_report
        out.extend(format_report(data))
    elif name == "ranking_tie_persistence.json":
        # Заказ #536. Порядок строк — порядок вопроса: сперва ОПОРА («покрытие
        # журнала не меняет измеряемого») и КОНТРОЛЬ ОСИ ДНЕЙ, без которых
        # «серия» не число, а украшение; затем сама серия; и только в конце —
        # что замер НЕ мерил. Последнее стои́т в отчёте намеренно: владелец,
        # увидев одни серии, прочёл бы молчание про пару как «она не ничья».
        from spa_core.monitoring.ranking_tie_persistence import format_report
        out.extend(format_report(data))
    elif name == "decision_journal_coverage.json":
        # Заказ #539. Порядок строк — порядок вопроса: сперва ЩЕЛЬ («держит N,
        # пишет M») и ПРИЧИНА отсечения, затем поимённо каждый потребитель с
        # НАПРАВЛЕНИЕМ сдвига, и только потом находки. Направление стои́т в
        # отчёте намеренно: владелец, увидев «вердикт изменился» без счётчика
        # покрытия, прочёл бы цену потолка как поломку потребителя.
        from spa_core.monitoring.decision_journal_coverage import format_report
        out.extend(format_report(data))
    elif name == "decision_record_verdict_sensitivity.json":
        # Заказ #540. Порядок строк — порядок вопроса: сперва ДВЕ ПОВЕРХНОСТИ
        # (живой путь вердикта и путь реплея), затем КОНТРОЛЬ СПОСОБНОСТИ, и
        # только потом находки. Контроль стои́т ВЫШЕ находок намеренно: владелец,
        # увидев «ни один вердикт не перевернулся» без него, прочёл бы вакуум
        # как доказательство, что расширение записи безопасно.
        from spa_core.monitoring.decision_record_verdict_sensitivity import (
            format_report as _drvs_report,
        )
        out.extend(_drvs_report(data))
    elif name == "hit_rate_selection_bias.json":
        # Заказ #541. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ (на
        # каком подмножестве окна вообще посчитан hit_rate), затем ИНТЕРВАЛ и
        # положение порога взвода в нём, затем ТРИ ОСИ со своими контролями, и
        # только потом находки. Контроли стоят ВЫШЕ находок намеренно: владелец,
        # увидев «ось A не двигает ни одного исхода» без доказанной способности
        # перевернуть день, прочёл бы вакуум как доказательство отсутствия
        # смещения.
        from spa_core.monitoring.hit_rate_selection_bias import (
            format_report as _hrsb_report,
        )
        out.extend(_hrsb_report(data))
    elif name == "g1_verdict_recoverability.json":
        # Заказ #541. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ (сколько
        # дней журнала вообще без вердикта и сколько из них восстановимы в
        # принципе), затем ОТВЕТ В ДНЯХ по каждому чтению «G1 закрыт», затем
        # блокирующие ноги с их классом, и только потом контроли и находки.
        # Ключи печатаются рядом с днями намеренно: заказ прямо назвал подмену
        # «сколько ключей добавится» вместо «сколько дней получат вердикт».
        from spa_core.monitoring.g1_verdict_recoverability import (
            format_report as _g1vr_report,
        )
        out.extend(_g1vr_report(data))
    elif name == "capital_observability_history.json":
        # Заказ #586. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ и ОСЬ
        # (какая из двух вообще меряется), потом ответ по знаменателю, потом дни
        # поимённо, и только потом вердикт. Ось идёт ВТОРОЙ строкой намеренно:
        # читатель, увидевший «100 %» без неё, прочтёт это как обе оси сразу.
        from spa_core.monitoring.capital_observability_history import (
            format_report as _coh_report,
        )
        out.extend(_coh_report(data))
    elif name == "unobserved_turnover_dependence.json":
        # Заказ #587/G6. Порядок строк — порядок вопроса: население отказов, потом
        # ОТВЕТ по всем дням, потом дни ПОИМЁННО с границами доли, и только потом
        # вердикт соразмерности. Поимённость здесь не украшение: заказ просил
        # различить два отказа, а средняя доля их снова склеила бы.
        from spa_core.monitoring.unobserved_turnover_dependence import (
            format_report as _utd_report,
        )
        out.extend(_utd_report(data))
    elif name == "unobserved_leg_remedy_class.json":
        # Заказ #590/G7. Порядок строк — порядок вопроса: сперва ОТВЕТ в долларах
        # (сколько поднимает наш код, сколько не поднимает), сразу за ним СТАТУС
        # ЧИСЛА, потому что складывать доказанное с потолком нельзя, и лишь потом
        # рычаги и дни поимённо. Строка про близнецов идёт до находки: без неё
        # `key_mismatch` читается как догадка по виду имени.
        from spa_core.monitoring.unobserved_leg_remedy_class import (
            format_report as _ulrc_report,
        )
        out.extend(_ulrc_report(data))
    elif name == "hit_rate_denominator_recovery.json":
        # Заказ #591/G8. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ (сколько
        # дней в знаменателе сегодня и сколько восстановимо в принципе), затем
        # сценарии рычагов В ДНЯХ, и только потом контроли и находки. Сверка с
        # каноническим знаменателем идёт ДО находок намеренно: число, отобранное не
        # тем правилом, не становится правдой оттого, что красиво напечатано.
        from spa_core.monitoring.hit_rate_denominator_recovery import (
            format_report as _hrdr_report,
        )
        out.extend(_hrdr_report(data))
    elif name == "remedy_class_single_forward_day.json":
        # Заказ #592/G9. Порядок строк — порядок вопроса: сперва СКОЛЬКО долларов
        # сменили класс, затем ВЕРДИКТ раскладке (подтверждена или смещена), затем
        # рычаги поимённо со сдвигом у каждого, и только потом цена соглашения о
        # дешевизне набора. Строка про несравнимые наборы идёт ПОСЛЕ чисел, но
        # ДО опоры намеренно: читатель, увидевший её первой, примет весь замер за
        # спорный, а он спорен ровно на трёх днях из восьми.
        from spa_core.monitoring.remedy_class_single_forward_day import (
            format_report as _rcsfd_report,
        )
        out.extend(_rcsfd_report(data))
    elif name == "writer_universe_lever_floor.json":
        # Заказ #596/G10. Порядок строк — порядок вопроса: сперва ОТВЕТ в
        # долларах (сколько подпёрто материалом, сколько доказанно нет), сразу за
        # ним СТАТУС ЧИСЛА — потому что доказательство здесь одностороннее, и
        # читатель, взявший первую долю за «поднято», переоценит починку ровно
        # вдвое. Счёт исходов пары идёт ДО поимённых дней: он отвечает на вопрос
        # «не ушло ли что-то в третий исход», а дни — уже на вопрос «где».
        from spa_core.monitoring.writer_universe_lever_floor import (
            format_report as _wulf_report,
        )
        out.extend(_wulf_report(data))
    elif name == "polled_never_observed_census.json":
        # Заказ #597/G11. Порядок строк — порядок вопроса: сперва ОТВЕТ (сколько
        # молчащих и сколько на них денег), сразу за ним СТАТУС ЧИСЛА — вывод
        # односторонний, и читатель, взявший «точки есть» за эвиденс, переоценит
        # наблюдённость. Счёт исходов идёт ДО имён: он отвечает, не ушла ли часть
        # населения в третий исход, а имена — уже на вопрос «кто именно».
        from spa_core.monitoring.polled_never_observed_census import (
            format_report as _pnc_report,
        )
        out.extend(_pnc_report(data))
    elif name == "silent_leg_day_price.json":
        # Заказ #598/G12. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ и кто
        # субъект, затем цена ноги ТРЕМЯ числами (поднимает в одиночку · держит
        # вторая нога · рычаг владельца), и только потом контроли. Три числа не
        # сливаются намеренно: в первых двух работа наша, в третьем её у нас нет.
        from spa_core.monitoring.silent_leg_day_price import (
            format_report as _sldp_report,
        )
        out.extend(_sldp_report(data))
    elif name == "criterion_population_floor.json":
        # Заказ #599/G13. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ, затем
        # ЛЕСТНИЦА из трёх знаменателей (потолок · пол по материалу · пол нашего
        # кода), затем очередь починок ДВУМЯ числами на каждый рычаг, и только
        # потом контроли. Ступени не сливаются намеренно: у них разные владельцы
        # рычага, и одна доля их не различает.
        from spa_core.monitoring.criterion_population_floor import (
            format_report as _cpf_report,
        )
        out.extend(_cpf_report(data))
    elif name == "criterion_value_interval.json":
        # Заказ #600/G14. Порядок строк — порядок вопроса: сперва ОБЕ границы одной
        # строкой (разнеси их — и читатель унесёт ту, что ближе к началу), затем
        # вердикт порога на каждой из них, и только потом контроли. Середины между
        # границами нет ни одной, и это сказано вслух отдельной строкой.
        from spa_core.monitoring.criterion_value_interval import (
            format_report as _cvi_report,
        )
        out.extend(_cvi_report(data))
    elif name == "act_day_recovery.json":
        # Заказ #601/G15. Порядок строк — порядок вопроса: сперва ОТВЕТ (есть ли
        # рычаг и чей он), затем сколько ACT несёт журнал, затем ОБЕ границы одной
        # строкой, и только потом дни поимённо с названной блокирующей ногой.
        # Границы одной строкой намеренно: разнеси их — и читатель унесёт ту, что
        # ближе к началу, а вся суть ответа в том, что они значат РАЗНОЕ.
        from spa_core.monitoring.act_day_recovery import (
            format_report as _adr_report,
        )
        out.extend(_adr_report(data))
    elif name == "run_identity_key_price.json":
        # Заказ #602/G16. Порядок строк — порядок вопроса: ОТВЕТ, затем ключ,
        # затем цена миграции по каждому кандидату, затем читатели (и каждый
        # схлопывающий — ПОИМЁННО: заказ спрашивал «кто сломается», а ответ
        # строже вопроса — они не ломаются, а молча схлопывают), и только потом
        # обе границы ACT-дней одной строкой.
        from spa_core.monitoring.run_identity_key_price import (
            format_report as _rikp_report,
        )
        out.extend(_rikp_report(data))
    elif name == "heir_all_rows_price.json":
        # Заказ #603/G17. Порядок строк — порядок вопроса: сперва СТЕНД (на чём
        # мерили), затем счёт исходов, затем КАЖДЫЙ наследник поимённо — «стало
        # иначе» и «стало вернее» заказ прямо запретил сливать, и различить их
        # можно только по имени, — и лишь потом вторая половина заказа.
        from spa_core.monitoring.heir_all_rows_price import (
            format_report as _harp_report,
        )
        out.extend(_harp_report(data))
    elif name == "judge_alone_price.json":
        # Заказ #605/G18. Порядок строк — порядок вопроса: сперва ЖУРНАЛ (на чём
        # мерили и сколько дней вообще несут вторую строку), затем (а) величины
        # поимённо, затем (б) формы ВМЕСТЕ с нулевым контролем, и только потом
        # (в) два числа возврата — сегодняшнее и ёмкость. Сегодняшнее идёт ПЕРЕД
        # ёмкостью намеренно: читатель, увидевший «15 ACT-дней» первым, прочтёт
        # это как обещание, а сегодня возвращается ноль.
        from spa_core.monitoring.judge_alone_price import (
            format_report as _jap_report,
        )
        out.extend(_jap_report(data))
    elif name == "adapter_repair_price.json":
        # Заказ #606/G19. Порядок строк — порядок вопроса: (а) население и КАПИТАЛ,
        # (б) протоколы с рычагом у каждого, (в) сначала СЕГОДНЯШНЕЕ чтение и лишь
        # потом ёмкость. Сегодняшнее идёт первым намеренно: читатель, увидевший
        # «+10 ACT-дней» раньше нуля, прочтёт ёмкость как обещание. Контроль
        # сентинелов печатается последним, но печатается ВСЕГДА: он единственное,
        # что отличает измеренный ответ от выдуманного.
        from spa_core.monitoring.adapter_repair_price import (
            format_report as _arp_report,
        )
        out.extend(_arp_report(data))
    elif name == "criterion_sign_price.json":
        # Заказ #607/G20. Порядок строк — порядок вопроса: (а) перебор состояний
        # гейтов, (б) разложение счёта, (в) дифференциал по каждому входу. Контроль
        # чувствительности печатается ПОСЛЕ дифференциала и ВСЕГДА: ноль ACT-дней,
        # не сопровождённый доказательством, что ответ вообще способен измениться,
        # неотличим от рычага, который до судьи не доходит.
        from spa_core.monitoring.criterion_sign_price import (
            format_report as _csp_report,
        )
        out.extend(_csp_report(data))
    elif name == "move_cost_composition_price.json":
        # Заказ #608/G21. Порядок строк — порядок вопроса: (а) воспроизведение
        # записанной цены и её состав, (б) основание дней с отрицательной выгодой,
        # (в) сметание уровней цены. Источник карты сетей печатается отдельной
        # строкой и ВСЕГДА: состав цены восстановлен по СЕГОДНЯШНЕЙ карте, и
        # читатель обязан видеть это рядом с числами, а не в шапке модуля.
        from spa_core.monitoring.move_cost_composition_price import (
            format_report as _mcc_report,
        )
        out.extend(_mcc_report(data))
    elif name == "swap_existence_price.json":
        # Заказ #609/G22. Порядок строк — порядок вопроса: (а) сколько потока
        # МЕНЯЕТ актив, (б) провенанс константы, (в) контрфакт. Строка «ноль
        # против отсутствия» стои́т ПЕРЕД контрфактом намеренно: она объясняет,
        # почему уровень «цена ноль» контролем быть не может, — без неё читатель
        # решит, что прибор просто не догадался его взять.
        from spa_core.monitoring.swap_existence_price import (
            format_report as _sep_report,
        )
        out.extend(_sep_report(data))
    elif name == "asset_registry_gap_price.json":
        # Заказ #610/G23. Порядок строк — порядок вопроса: (а) сколько долларов
        # ослеплено и ПОЧЕМУ реестры разошлись, (б) перепись полей судьи. Строка
        # латентности идёт ПОСЛЕ переписи намеренно: без неё читатель примет
        # двадцать координат за двадцать идущих аварий, а они латентны.
        from spa_core.monitoring.asset_registry_gap_price import (
            format_report as _argp_report,
        )
        out.extend(_argp_report(data))
    elif name == "unevidenced_leg_causes.json":
        # Заказ #543. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ (сколько
        # дней потеряли вердикт именно из-за неоценённой ноги), затем КЛАССЫ
        # причин, затем цена каждого класса В ДНЯХ и поимённый перечень дней, и
        # только потом контроли и находки. Доля печатается ПОСЛЕ перечня
        # намеренно: заказ прямо запретил отвечать одной долей.
        from spa_core.monitoring.unevidenced_leg_causes import (
            format_report as _ulc_report,
        )
        out.extend(_ulc_report(data))
    elif name == "leg_provenance_split.json":
        # Заказ #546. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ, потом
        # ОБА НОСИТЕЛЯ вместе с их границами (история git — про объявленную
        # дорогу; журнал расхождений — односторонний и с окном), и только потом
        # классы и дни. Носители идут ПЕРЕД числами намеренно: читатель,
        # увидевший «проводка не объясняет ничего» первой строкой, прочтёт это
        # как замер того, что исполнял флот, — чего прибор не утверждает.
        from spa_core.monitoring.leg_provenance_split import (
            format_report as _lps_report,
        )
        out.extend(_lps_report(data))
    elif name == "snapshot_minute_sensitivity.json":
        # Заказ #549. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ (сколько
        # пар вообще имеют два снимка), потом мигание, и только потом вердикт про
        # ЦЕЛЬ. Население идёт ПЕРВЫМ намеренно: читатель, увидевший «минута
        # решает цель» первой строкой, прочтёт это как замер всего портфеля, —
        # а носитель покрывает пять повторяющихся адаптеров, и его молчание об
        # остальных прибор называет третьим исходом, а не нулём.
        from spa_core.monitoring.snapshot_minute_sensitivity import (
            format_report as _sms_report,
        )
        out.extend(_sms_report(data))
    elif name == "decision_record_run_identity.json":
        # Заказ #550/#551. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ
        # (сколько дней вообще опознано по прогону), потом положение выжившего
        # прогона и знак отметки, и только потом ответы. Население идёт ПЕРВЫМ
        # намеренно: читатель, увидевший «в журнал не попало N прогонов» первой
        # строкой, прочтёт это как замер всего журнала, — а носитель прогонов
        # покрывает 19 дней из 36, и его молчание об остальных прибор называет
        # третьим исходом, а не нулём.
        from spa_core.monitoring.decision_record_run_identity import (
            format_report as _drri_report,
        )
        out.extend(_drri_report(data))
    elif name == "day_replacement_verdict_loss.json":
        # Заказ #552. Порядок строк — порядок вопроса: сперва ЭКСПОЗИЦИЯ
        # знаменателя hit_rate (на скольких прогонах стои́т каждый scored-день),
        # и только потом движение входа. Экспозиция идёт ПЕРВОЙ намеренно:
        # читатель, увидевший первой строкой «вход двигался на N днях», прочтёт
        # это как замер всего журнала, — а носитель прогонов покрывает часть дней,
        # и его молчание об остальных прибор называет третьим исходом, а не покоем.
        from spa_core.monitoring.day_replacement_verdict_loss import (
            format_report as _drvl_report,
        )
        out.extend(_drvl_report(data))
    elif name == "intraday_rate_input_movement.json":
        # Заказ #554. Порядок строк — порядок заказа дословно: сперва ПОКРЫТИЕ
        # («что носитель реально покрывает»), и только потом движение ставки.
        # Порядок не косметика: читатель, увидевший первой строкой «ставка
        # двигалась на N парах», прочтёт это как замер знаменателя hit_rate —
        # а население там ДРУГОЕ, и прибор говорит об этом раньше, чем называет
        # долю.
        from spa_core.monitoring.intraday_rate_input_movement import (
            format_report as _irim_report,
        )
        out.extend(_irim_report(data))
    elif name == "audit_trail_rate_input_coverage.json":
        # Заказ #555. Порядок строк — порядок вопроса: сперва ОСЬ ПРОГОНОВ (то,
        # что у трейла есть и чего не хватило предыдущему кандидату), и СРАЗУ за
        # ней ВЕЛИЧИНА. Порядок не косметика и закреплён тестом: читатель,
        # увидевший «трейл касается 7 дней знаменателя» и не увидевший следующей
        # строки, прочтёт это как «семь дней рассужены» — а рассужено ноль,
        # потому что ставки запись не несёт вовсе.
        from spa_core.monitoring.audit_trail_rate_input_coverage import (
            format_report as _atric_report,
        )
        out.extend(_atric_report(data))
    elif name == "run_axis_time_stitch.json":
        # Заказ #556. Порядок строк — порядок вопроса, и здесь он обязателен
        # дважды. Сперва ОСЬ (какое поле ею выбрано замером): ось, названная
        # числом, не названа вовсе, и без этой строки читатель не узнает, что
        # правило состоятельно на одном поле записи и пусто на другом. Затем —
        # ОГОВОРКА, и только потом ДОЛЯ: заказ прямо потребовал сказать, чего
        # сшивка не снимает, прежде чем называть долю, иначе «11 из 11
        # однозначных» прочтётся как «второй вход измерим», а переносит сшивка
        # на знаменатель ноль дней. Порядок закреплён тестом.
        from spa_core.monitoring.run_axis_time_stitch import (
            format_report as _rats_report,
        )
        out.extend(_rats_report(data))
    elif name == "rate_observation_census.json":
        # Заказ #557. Порядок строк — порядок вопроса, и здесь он обязателен
        # трижды. Сперва НЕЗАВИСИМОСТЬ источника: показание кандидата, который
        # оказался тем же писателем, не есть второе показание. Затем ОТВЕТ про
        # дни, которых носитель касается (третий исход заказа), и лишь потом —
        # ПРИГОДНОСТЬ к сравнению ПЕРЕД любой разницей: десять наблюдений дня и
        # ноль сравнимых пар совместимы, и читатель обязан узнать это раньше,
        # чем увидит размах. Контроль на несвязанном населении идёт последним:
        # «переписчик теряет прогоны» первой строкой прочлось бы как замер
        # знаменателя. Порядок закреплён тестом.
        from spa_core.monitoring.rate_observation_census import (
            format_report as _roc_report,
        )
        out.extend(_roc_report(data))
    elif name == "census_consumer_census.json":
        # Заказ #564. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ по
        # классам (заказ прямо потребовал его первым результатом), затем
        # согласие о значении `root`, и лишь потом — третий исход про зов
        # через переменную. Третий исход идёт ПОСЛЕ намеренно: «72 места не
        # измерены» первой строкой прочлось бы как замер потребителей, а это
        # прямо противоположное утверждение — что часть населения посмотреть
        # не удалось. Порядок закреплён тестом.
        from spa_core.monitoring.census_consumer_census import (
            format_report as _ccc_report,
        )
        out.extend(_ccc_report(data))
    elif name == "subject_population_census.json":
        # Заказ #565. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ (заказ
        # потребовал его первым результатом), потом РОЛЬ (список субъектов
        # против запрета — разные предметы), и лишь потом слепота. Слепота
        # первой строкой прочлась бы как доля от всего набора, а она — доля от
        # роли `coverage`. Порядок закреплён тестом.
        from spa_core.monitoring.subject_population_census import (
            format_report as _spc_report,
        )
        out.extend(_spc_report(data))
    elif name == "substring_structure_assertions.json":
        # Заказ #567. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ (заказ
        # потребовал его первым результатом), затем замер обрыва, и только потом
        # граница замера. Граница идёт ПОСЛЕ намеренно: читатель, увидевший «ещё
        # 91 утверждение» первой строкой, прочтёт это как население — чего замер
        # не утверждает и прямо называет неизмеренным.
        from spa_core.monitoring.substring_structure_assertions import (
            format_report as _ssa_report,
        )
        out.extend(_ssa_report(data))
    elif name == "haystack_origin_census.json":
        # Заказ #568. Порядок строк — порядок вопроса, и первая строка НЕ доля:
        # сперва утверждение «путь не свернулся ≠ соседа нет в репозитории»
        # (заказ потребовал сказать это ПРЕЖДЕ любой доли), затем разделение,
        # и только потом ловушка признака-по-имени.
        from spa_core.monitoring.haystack_origin_census import (
            format_report as _hoc_report,
        )
        out.extend(_hoc_report(data))
    elif name == "list_identity_census.json":
        # Заказ G35 п. 5 (ADR-411). ЗАЧЕМ ЭТА ВЕТКА: без неё артефакт, даже
        # объявленный в конституции, читается ВХОЛОСТУЮ (`_HOLLOW_MARK`) —
        # файл открылся, ресит не пишется, и в контекст оркестратора не
        # попадает ни одно число. Отрисовка делегируется производителю
        # (`format_report`), а не переписывается здесь: вторая копия правила
        # отрисовки — тот самый класс, который эта же семья ловит у читателей.
        # Порядок строк — порядок вопроса: знаменатель ПЕРЕД числителем,
        # непозванные читатели причиной, и только потом перечень находок
        # (укороченный, с явной строкой об укорочении).
        # Форма ввоза — ОДНОСТРОЧНАЯ намеренно (замер этого цикла). Сторож
        # `test_declared_producer_is_reachable::test_it_subsumes_the_hand_written_list`
        # мерит достижимость производителей, ВЫРЕЗАЯ ввозы двух объявленных форм;
        # многострочный ввоз в скобках ни одной из них не является, и мой
        # производитель оставался «импортированным» после мутации — то есть
        # проверка накрывала его ложно. Скобочная форма у соседей — их дело,
        # а здесь она сделала бы сторожа слепым ровно к этому артефакту.
        from spa_core.monitoring.list_identity_census import format_report
        out.extend(format_report(data))
    elif name == "worker_axis_census.json":
        # (ADR-843, заказ G842 п. 2) ЗАЧЕМ ЭТА ВЕТКА: без неё артефакт читается
        # ВХОЛОСТУЮ (`_HOLLOW_MARK`) — файл открылся, квитанция не пишется, и в
        # контекст оркестратора не попадает ни одно число. Тот же класс, что
        # закрыт у соседей ниже, и тот же довод: правило отрисовки делегируется
        # ПРОИЗВОДИТЕЛЮ, а не переписывается здесь — вторая копия расходится с
        # первой молча (ADR-220).
        # Производитель живёт в `scripts/`, а это НЕ пакет, поэтому путь к нему
        # добавляется в `sys.path` — ровно так же, как это уже делает ветка
        # `forbidden_reach_census` ниже в этом же файле. Форма ввоза
        # ОДНОСТРОЧНАЯ намеренно: сторож достижимости
        # (`test_declared_producer_is_reachable`) вырезает ввозы двух объявленных
        # форм, и скобочная многострочная ни одной из них не является (замер #627).
        sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))
        from worker_axis_census import format_report as _wac_report
        out.extend(_wac_report(data))
    elif name == "ci_control_verdict.json":
        # (ADR-845, заказ G843 п. 2) ЗАЧЕМ ЭТА ВЕТКА: без неё артефакт читается
        # ВХОЛОСТУЮ (`_HOLLOW_MARK`) — файл открылся, квитанция не пишется, и в
        # контекст оркестратора не попадает ни одно число, то есть вердикт набора
        # снова некому спросить. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ, а
        # не переписывается здесь: вторая копия расходится с первой молча (ADR-220).
        # Производитель живёт в `scripts/` — это НЕ пакет, поэтому путь к нему
        # добавляется в `sys.path`, ровно как у соседа выше. Форма ввоза
        # ОДНОСТРОЧНАЯ намеренно: сторож достижимости
        # (`test_declared_producer_is_reachable`) вырезает ввозы двух объявленных
        # форм, и скобочная многострочная ни одной из них не является (замер #627).
        sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))
        from ci_control_verdict import format_report as _ccv_report
        out.extend(_ccv_report(data))
    elif name == "step_time_drift.json":
        # (ADR-896, заказ G891 п. 7) ЗАЧЕМ ЭТА ВЕТКА: без неё артефакт читается
        # ВХОЛОСТУЮ (`_HOLLOW_MARK`) — файл открылся, квитанция не пишется, и в
        # контекст оркестратора не попадает ни одно число, то есть «подорожал ли
        # шаг» снова некому спросить. Тот же класс, что у соседа выше, и то же
        # лекарство: правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ, а не
        # переписывается здесь — вторая копия расходится с первой молча
        # (ADR-220). Производитель живёт в `scripts/` — это НЕ пакет, поэтому
        # путь добавляется в `sys.path`, ровно как у двух соседей. Форма ввоза
        # ОДНОСТРОЧНАЯ намеренно: сторож достижимости
        # (`test_declared_producer_is_reachable`) вырезает ввозы двух
        # объявленных форм, и скобочная многострочная ни одной из них не
        # является (замер #627).
        sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))
        from step_time_drift_run import format_report as _std_report
        out.extend(_std_report(data))
    elif name == "python_reader_clock_doors.json":
        # Заказ G37 п. 2 (ADR-414). ЗАЧЕМ ЭТА ВЕТКА: без неё артефакт читается
        # ВХОЛОСТУЮ (`_HOLLOW_MARK`) — файл открылся, ресит не пишется, и в
        # контекст оркестратора не попадает ни одно число. Тот же класс, что
        # закрыт у соседа заказом G35 п. 5, и тот же довод: отрисовка
        # делегируется ПРОИЗВОДИТЕЛЮ, а не переписывается здесь — вторая копия
        # правила отрисовки расходится с первой молча.
        # Форма ввоза ОДНОСТРОЧНАЯ намеренно: сторож достижимости
        # (`test_declared_producer_is_reachable`) вырезает ввозы двух
        # объявленных форм, и скобочная многострочная ни одной из них не
        # является — мой производитель остался бы «импортированным» после
        # мутации, то есть проверка накрывала бы его ложно (замер #627).
        from spa_core.monitoring.python_reader_clock_doors import format_report as _prcd_report
        out.extend(_prcd_report(data))
    elif name == "tact_gate_census.json":
        # Заказ G39 п. 3 (ADR-415). Без этой ветки артефакт читается ВХОЛОСТУЮ
        # (`_HOLLOW_MARK`): файл открыт, а в контекст оркестратора не попадает
        # ни одно число — тот же класс, что закрыт у двух соседей выше. Правило
        # отрисовки делегируется ПРОИЗВОДИТЕЛЮ: вторая его копия здесь
        # расходилась бы с первой молча (ADR-220) — то есть была бы ровно тем
        # дефектом, который эта перепись и меряет.
        # Форма ввоза ОДНОСТРОЧНАЯ намеренно: сторож достижимости
        # (`test_declared_producer_is_reachable`) вырезает ввозы двух объявленных
        # форм, и скобочная многострочная ни одной из них не является (замер #627).
        from spa_core.monitoring.tact_gate_census import format_report as _tgc_report
        out.extend(_tgc_report(data))
    elif name == "rule_second_copy_census.json":
        # Заказ G41 п. 1 (ADR-417). Без этой ветки артефакт читается ВХОЛОСТУЮ:
        # файл открыт, а в контекст оркестратора не попадает ни одно число.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ — вторая копия здесь
        # была бы ровно тем дефектом, который эта перепись и меряет (ADR-220).
        # Форма ввоза ОДНОСТРОЧНАЯ намеренно: сторож достижимости вырезает
        # ввозы двух объявленных форм, скобочная многострочная — ни одна из них.
        from spa_core.monitoring.rule_second_copy_census import format_report as _rsc_report
        out.extend(_rsc_report(data))
    elif name == "green_by_construction_census.json":
        # Заказ G92 п. 2 (ADR-543). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # файл открыт, а в контекст не попадает ни одно число. Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм, скобочная многострочная — ни одна).
        from spa_core.monitoring.green_by_construction_census import format_report as _gbc_report
        out.extend(_gbc_report(data))
    elif name == "acceptance_tree_capability.json":
        # Заказ G93 п. 2 (ADR-545). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # файл открыт, а в контекст не попадает ни одно число, и именно так
        # одиннадцать циклов подряд называли §49 «не измеренным», не узнав, что
        # слепота принадлежит ДЕРЕВУ. Правило отрисовки делегируется
        # ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы
        # двух объявленных форм, скобочная многострочная — ни одна из них).
        from spa_core.monitoring.acceptance_tree_capability import format_report as _atc_report
        out.extend(_atc_report(data))
    elif name == "acceptance_tree_lineage.json":
        # ADR-918. Без этой ветки артефакт читается ВХОЛОСТУЮ — файл открыт, а в
        # контекст не попадает ни одно число, и место приёмки §49 так и осталось
        # бы «объявленным»: каталог на диске есть, читателя нет ни одного.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм, скобочная
        # многострочная — ни одна из них).
        from spa_core.monitoring.acceptance_tree_lineage import format_report as _atl_report
        out.extend(_atl_report(data))
    elif name == "orphan_sweep.json":
        # ADR-923. Без этой ветки артефакт читается ВХОЛОСТУЮ, и перепись сирот
        # снова держалась бы на том, что кто-то набрал команду руками — а ручная
        # форма ОТРАВЛЕНА клоном, в котором её только и запускают (из 40
        # кандидатов усечённого прод-клона 21 ложный, молча и кодом 0).
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм, скобочная
        # многострочная — ни одна из них).
        from spa_core.monitoring.orphan_sweep import format_report as _osw_report
        out.extend(_osw_report(data))
    elif name == "s49_surface_freshness.json":
        # Заказ G982 п. 1 (ADR-994). Без этой ветки артефакт читается ВХОЛОСТУЮ,
        # и вопрос «вердикт на поверхности — о сегодняшнем мире или о прошлом»
        # снова остаётся без ответа: сводка §49 печаталась 14 дней как
        # сегодняшняя при выключенном производителе. Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм, скобочная многострочная — ни
        # одна из них).
        from spa_core.monitoring.s49_surface_freshness import format_report as _ssf_report
        out.extend(_ssf_report(data))
    elif name == "s49_tally_tact.json":
        # Заказ G93 п. 3 (ADR-547). Без этой ветки артефакт читается ВХОЛОСТУЮ, и
        # ТАЛЛИ §49 — единственное число, которого приказ владельца просит прямо, —
        # снова не доходит ни до кого. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ;
        # ввоз ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы двух объявленных
        # форм, скобочная многострочная — ни одна из них).
        from spa_core.monitoring.s49_tally_tact import format_report as _stt_report
        out.extend(_stt_report(data))
    elif name == "slo_keepability.json":
        # Заказ G94 (ADR-549). Без этой ветки артефакт читается ВХОЛОСТУЮ, и
        # вопрос «а выдерживает ли производитель объявленный срок» снова
        # остаётся без ответа — ровно так три критерия приёмки владельца
        # простояли «НЕ ИЗМЕРЕНО» на недостижимом сроке. Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм, скобочная многострочная — ни
        # одна из них).
        from spa_core.monitoring.slo_keepability import format_report as _slok_report
        out.extend(_slok_report(data))
    elif name == "prose_binding_census.json":
        # Заказ G94 п. 3 (ADR-550). Без этой ветки артефакт читается ВХОЛОСТУЮ,
        # и вопрос «читает ли прозу конституции хоть кто-нибудь» остаётся без
        # ответа ровно так, как сама проза остаётся без читателя. Правило
        # отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож
        # достижимости вырезает ввозы двух объявленных форм, скобочная
        # многострочная — ни одна из них).
        from spa_core.monitoring.prose_binding_census import format_report as _pbc_report
        out.extend(_pbc_report(data))
    elif name == "mutation_application_census.json":
        # Заказ G96 п. 2 (ADR-508). Без этой ветки артефакт читается ВХОЛОСТУЮ,
        # и вопрос «лжёт ли батарея о своём покрытии» остаётся без ответа ровно
        # так, как сама подмена остаётся без вопроса о якоре. Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм, скобочная многострочная — ни
        # одна из них).
        from spa_core.monitoring.mutation_application_census import format_report as _mac_report
        out.extend(_mac_report(data))
    elif name == "vacuous_guard_census.json":
        # Заказ G44 п. 1 (ADR-420). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # ровно тот дефект, который перепись и меряет: файл открыт, а в контекст
        # не попадает ни одно число. Правило отрисовки делегируется
        # ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы
        # двух объявленных форм, скобочная многострочная — ни одна из них).
        from spa_core.monitoring.vacuous_guard_census import format_report as _vgc_report
        out.extend(_vgc_report(data))
    elif name == "vacuous_advice_census.json":
        # Заказ G764 п. 2 (ADR-765). Без этой ветки артефакт читается ВХОЛОСТУЮ,
        # и это было бы ровно тем дефектом, который перепись измеряет: она про
        # исход, не доехавший до читателя. Правило отрисовки делегируется
        # ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ.
        from spa_core.monitoring.vacuous_advice_census import format_report as _vac_report
        # ADR-823: `format_report` этого производителя отдаёт ОДНУ СТРОКУ (его
        # CLI её печатает `print`-ом), а `out.extend(<строка>)` раскладывает
        # строку ПОСИМВОЛЬНО — замер 26.10 на живом выводе шага 0-офис: **731**
        # одиночная буква столбиком вместо отчёта. Канал был, сообщения не
        # было, и ни один сторож об этом не сказал: он честно отвечал, что
        # артефакт ПРОЧИТАН. Чиним ЗДЕСЬ, а не у производителя: вернуть из
        # `format_report` список значило бы сломать его собственный CLI,
        # который печатает ровно одну сводку.
        out.extend(str(_vac_report(data)).splitlines())
    elif name == "ledger_parse_census.json":
        # Карточка inbox-u-pribora-perepisi-razborov-lenty-net-ch (ADR-785). Без этой
        # ветки артефакт читался бы ВХОЛОСТУЮ: файл открыт, а в контекст не попадает
        # ни одно число — ровно тот класс «прибор без читателя», которым этот прибор
        # и болел пять ADR подряд. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ
        # (вторая копия разошлась бы с первой молча); ввоз ОДНОСТРОЧНЫЙ.
        from spa_core.monitoring.ledger_parse_census import format_report as _lpc_report
        out.extend(_lpc_report(data))
    elif name == "ledger_window_dependency.json":
        # Заказ G787 п. 1 (ADR-793). Без этой ветки артефакт читался бы ВХОЛОСТУЮ:
        # файл открыт, а в контекст не попадает ни доля, ни вердикт «безопасного
        # окна нет». Прибор написан ровно потому, что соседний прожил пять ADR без
        # читателя, — повторить это им же было бы комично. Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ.
        from spa_core.monitoring.ledger_window_dependency_census import format_report as _lwd_report
        out.extend(_lwd_report(data))
    elif name == "ledger_resnapshot_price.json":
        # Заказ G793 п. 1 (ADR-794). Без этой ветки артефакт читался бы ВХОЛОСТУЮ:
        # файл открыт, а в контекст не попадает ни цена рецепта, ни вердикт «ни
        # один не открыл окна». Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ
        # (вторая копия разошлась бы с первой молча); ввоз ОДНОСТРОЧНЫЙ.
        from spa_core.monitoring.ledger_resnapshot_price_census import format_report as _rpc_report
        out.extend(_rpc_report(data))
    elif name == "answer_list_order.json":
        # Заказ G800 п. 2 (ADR-801). Без этой ветки артефакт читался бы ВХОЛОСТУЮ:
        # файл открыт, а в контекст не попадает ни население списков, ни перечень
        # носителей класса ADR-799 — то есть прибор остался бы ровно там, где
        # ADR-800 его и застал («находка без читателя», класс ADR-345). Правило
        # отрисовки делегируется ПРОИЗВОДИТЕЛЮ (вторая копия разошлась бы с первой
        # молча); ввоз ОДНОСТРОЧНЫЙ.
        from spa_core.monitoring.answer_list_order_census import format_report as _alo_report
        out.extend(_alo_report(data))
    elif name == "ledger_day_unit_census.json":
        # Заказ G765 п. 3 (ADR-766). Без этой ветки артефакт читается ВХОЛОСТУЮ:
        # файл открыт, а в контекст не попадает ни одно число — ровно тот класс
        # «прибор без читателя», которым этот проект платит чаще всего. Правило
        # отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ.
        from spa_core.monitoring.ledger_day_unit_census import format_report as _ldu_report
        out.extend(_ldu_report(data))
    elif name == "duplicate_subject_census.json":
        # Заказ G38 п. 3 (ADR-498). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # файл открыт, а в контекст не попадает ни одно число. Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм, скобочная многострочная — ни одна).
        from spa_core.monitoring.duplicate_subject_census import format_report as _dsc_report
        out.extend(_dsc_report(data))
    elif name == "order_subject_census.json":
        # Заказ G109 п. 2 (ADR-534). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла, ровно тот дефект, что ловит сам
        # заказ. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.order_subject_census import format_report as _osc_report
        out.extend(_osc_report(data))
    elif name == "record_survival_census.json":
        # Заказ G109 п. 1 (ADR-534). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла, ровно тот дефект, что ловит сам
        # заказ. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.record_survival_census import format_report as _rsc_report
        out.extend(_rsc_report(data))
    elif name == "announce_clock_door_census.json":
        # Заказ G110 п. 3 (ADR-682). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.announce_clock_door_census import format_report as _acdc_report
        out.extend(_acdc_report(data))
    elif name == "receipt_channel_cost.json":
        # Заказ G110 п. 1 (ADR-684). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526/ADR-683). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.receipt_channel_cost import format_report as _rcc_report
        out.extend(_rcc_report(data))
    elif name == "foreign_done_cost.json":
        # Заказ G111 п. 1 (ADR-685). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526/ADR-683). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.foreign_done_cost import format_report as _fdc_report
        out.extend(_fdc_report(data))
    elif name == "empty_release_causes.json":
        # Заказ G111 п. 2 (ADR-686). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526/ADR-683). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.empty_release_causes import format_report as _erc_report
        out.extend(_erc_report(data))
    elif name == "unannounced_span.json":
        # Заказ G111 п. 3 (ADR-687). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526/ADR-683). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.unannounced_span import format_report as _uas_report
        out.extend(_uas_report(data))
    elif name == "history_door_price.json":
        # Заказ G112 п. 1 (ADR-688). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526/ADR-683). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.history_door_price import format_report as _hdp_report
        out.extend(_hdp_report(data))
    elif name == "tree_lifetime_census.json":
        # Заказ G112 п. 2 (ADR-538) + G688 п. 4. Без этой ветки артефакт читается
        # ВХОЛОСТУЮ — находка без читателя внутри цикла (ADR-526/ADR-683). Правило
        # отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож
        # достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.tree_lifetime_census import format_report as _tlc_report
        out.extend(_tlc_report(data))
    elif name == "kin_breadth_price.json":
        # Заказ G112 п. 3 (ADR-538). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526/ADR-683). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.kin_breadth_price import format_report as _kbp_report
        out.extend(_kbp_report(data))
    elif name == "weak_axis_mapping_origin.json":
        # Заказ G113 п. 3 (ADR-539). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # находка без читателя внутри цикла (ADR-526/ADR-683). Правило отрисовки
        # делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости
        # вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.weak_axis_mapping_origin import format_report as _wamo_report
        out.extend(_wamo_report(data))
    elif name == "artifact_stamp_clock_doors.json":
        # Заказ G97 п. 3 (ADR-562), сведение дорог к одной — ADR-683. Без этой
        # ветки артефакт читается ВХОЛОСТУЮ, и это был НАСТОЯЩИЙ замер, а не
        # гипотеза: числа печатала отдельная секция хвоста шага, реестр про неё
        # не знал, квитанция не писалась, и один и тот же счёт «ВХОЛОСТУЮ 1»
        # значил и вред, и порядок. Правило отрисовки делегируется
        # ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы
        # двух объявленных форм).
        from spa_core.monitoring.artifact_stamp_clock_doors import format_report as _ascd_report
        out.extend(_ascd_report(data, now=now))
    elif name == "claim_guard_receipt_readers.json":
        # Заказ G88 п. 1 (ADR-535). Без этой ветки артефакт читается ВХОЛОСТУЮ —
        # и это был бы тот же дефект, что ловит сам заказ: находка без читателя
        # внутри цикла. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз
        # ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.claim_guard_receipt_readers import format_report as _cgr_report
        out.extend(_cgr_report(data))
    elif name == "claim_release_census.json":
        # Заказ G88 п. 2 (ADR-536). Без этой ветки артефакт читается ВХОЛОСТУЮ — и это
        # был бы тот же дефект, что ловит сам заказ: находка без читателя внутри цикла.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож
        # достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.claim_release_census import format_report as _crc_report
        out.extend(_crc_report(data))
    elif name == "call_sourced_input_census.json":
        # Заказ G45 п. 1 (ADR-421). Без этой ветки артефакт читается ВХОЛОСТУЮ.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.call_sourced_input_census import format_report as _csi_report
        out.extend(_csi_report(data))
    elif name == "truncated_input_census.json":
        # Заказ G49 п. 2 (ADR-427). Без этой ветки артефакт читается ВХОЛОСТУЮ.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.truncated_input_census import format_report as _tic_report
        out.extend(_tic_report(data))
    elif name == "hand_truncation_census.json":
        # Заказ G50 п. 2 (ADR-428). Без этой ветки артефакт читается ВХОЛОСТУЮ.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.hand_truncation_census import format_report as _htc_report
        out.extend(_htc_report(data))
    elif name == "unresolved_path_census.json":
        # Заказ G46 п. 2 (ADR-424). Без этой ветки артефакт читается ВХОЛОСТУЮ.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.unresolved_path_census import format_report as _upc_report
        out.extend(_upc_report(data))
    elif name == "unknown_class_in_the_artifact.json":
        # Заказ G98 п. 1 (ADR-565). Без этой ветки артефакт читается ВХОЛОСТУЮ.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.unknown_class_in_the_artifact import format_report as _ucia_report
        out.extend(_ucia_report(data))
    elif name == "reachability_of_the_rest.json":
        # Заказ G98 п. 2 (ADR-566). Без этой ветки артефакт читается ВХОЛОСТУЮ.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.reachability_of_the_rest import format_report as _ror_report
        out.extend(_ror_report(data))
    elif name == "declared_source_live_parity.json":
        # Заказ G103 п. 1 (ADR-594). Без этой ветки артефакт читается ВХОЛОСТУЮ.
        # Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ
        # (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.declared_source_live_parity import format_report as _dslp_report
        out.extend(_dslp_report(data))
    elif name == "foreign_markup_reader_census.json":
        # Заказ G103 п. 2 (ADR-620). Без этой ветки артефакт читается
        # ВХОЛОСТУЮ. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз
        # ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы двух форм).
        from spa_core.monitoring.foreign_markup_reader_census import format_report as _fmrc_report
        out.extend(_fmrc_report(data))
    elif name == "book_oscillation_census.json":
        # Критерий §49 `Anti-churn` приказа CIO (ADR-480). Без этой ветки
        # артефакт читается ВХОЛОСТУЮ. Правило отрисовки делегируется
        # ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ (сторож достижимости вырезает
        # ввозы двух объявленных форм).
        from spa_core.monitoring.book_oscillation_census import format_report as _boc_report
        out.extend(_boc_report(data))
    elif name == "keep_dominance_census.json":
        # Критерий §49 `Economics` приказа CIO (ADR-484). Без этой ветки артефакт
        # читается ВХОЛОСТУЮ. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз
        # ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.keep_dominance_census import format_report as _kdc_report
        out.extend(_kdc_report(data))
    elif name == "policy_binding_census.json":
        # Критерий §49 `Risk` приказа CIO (ADR-486). Без этой ветки артефакт
        # читается ВХОЛОСТУЮ. Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ;
        # ввоз ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы двух форм).
        from spa_core.monitoring.policy_binding_census import format_report as _pbc_report
        out.extend(_pbc_report(data))
    elif name == "gain_persistence_census.json":
        # Критерий §49 `Persistence` приказа CIO (ADR-485). Без этой ветки
        # артефакт читается ВХОЛОСТУЮ (дефект `tier_curator`: отчёт три месяца
        # писался в никуда). Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз
        # ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.gain_persistence_census import format_report as _gpc_report
        out.extend(_gpc_report(data))
    elif name == "pre_trade_recheck_census.json":
        # Критерий §49 `Pre-trade safety` приказа CIO (ADR-487). Без этой ветки
        # артефакт читается ВХОЛОСТУЮ (дефект `tier_curator`: отчёт три месяца
        # писался в никуда). Правило отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз
        # ОДНОСТРОЧНЫЙ (сторож достижимости вырезает ввозы двух объявленных форм).
        from spa_core.monitoring.pre_trade_recheck_census import format_report as _ptr_report
        out.extend(_ptr_report(data))
    elif name == "owner_visibility_census.json":
        # Критерий §49 `Owner visibility` приказа CIO (ADR-488). Без этой ветки
        # артефакт читается ВХОЛОСТУЮ, и это было бы тем самым дефектом, который
        # прибор измеряет: он про число, не доехавшее до читателя. Правило
        # отрисовки делегируется ПРОИЗВОДИТЕЛЮ; ввоз ОДНОСТРОЧНЫЙ.
        from spa_core.monitoring.owner_visibility_census import format_report as _ovc_report
        out.extend(_ovc_report(data))
    elif name == "arming_wall_order.json":
        # Заказ #545. Порядок строк — порядок вопроса: сперва ОБА порядка снятия
        # стен с числами освобождённых дней, потом вердикт ветки, и только потом
        # потолок расширения. Потолок идёт ПОСЛЕ намеренно: читатель, увидевший
        # «внутри потолка N пар» первой строкой, прочтёт это как «расширение
        # починит» — чего замер не утверждает и прямо называет третьим исходом.
        from spa_core.monitoring.arming_wall_order import (
            format_report as _awo_report,
        )
        out.extend(_awo_report(data))
    elif name == "journal_backfill_material.json":
        # Заказ #544. Сперва НАЛИЧИЕ материала (по парам, поимённо), и только
        # потом его ПРОБА. Порядок не косметика: владелец, увидевший «40 из 41»
        # без следующей строки, прочёл бы «дыра закрывается задним числом» —
        # чего замер не утверждает и прямо говорит в `what_it_does_not_prove`.
        from spa_core.monitoring.journal_backfill_material import (
            format_report as _jbm_report,
        )
        out.extend(_jbm_report(data))
    elif name == "journal_population_backfill.json":
        # ADR-309. Порядок строк — порядок условия владельца: сперва ПЛАН с
        # меткой пробы, потом именованные отказы, и только потом строка о том,
        # что дописанное сегодня не читает никто. Метка идёт в ПЕРВОЙ строке
        # намеренно: читатель, увидевший «39 значений дописано» без неё,
        # прочтёт это как «ставки восстановлены», чего замер не утверждает.
        from spa_core.monitoring.journal_population_backfill import (
            format_report as _jpb_report,
        )
        out.extend(_jpb_report(data))
    elif name == "cio_substitution_census.json":
        # Заказ #518/#519. Порядок строк — порядок вопроса: сперва НАСЕЛЕНИЕ
        # (и прямо сказано, что оно не ответ), затем ДОСТИЖИМОСТЬ двумя
        # каналами, и только потом находки. Владелец, увидев одно население,
        # прочёл бы «в дереве 513 дефектов», чего замер не утверждает.
        c = data.get("counts") or {}
        ctrl = data.get("positive_control") or {}
        meas = data.get("measurement") or {}
        cen = meas.get("census") or {}
        clo = meas.get("closure") or {}
        reach = meas.get("reachable") or {}
        out.append(f"   подстановка вместо отказа: {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            out.append("   [НЕ ИЗМЕРЕНО] положительный контроль не прошёл — "
                       "числам ниже верить нельзя")
        out.append(f"   перепись: {cen.get('substitutions', _UNMEASURED)} подстановок "
                   f"в {cen.get('files', _UNMEASURED)} файлах, констант с объявляющим "
                   f"именем {cen.get('constants', _UNMEASURED)} — это НАСЕЛЕНИЕ, не находка")
        out.append(f"   достижимо от решения: {len(reach.get('substitutions') or [])} "
                   f"подстанов(ка/ки/ок) и {len(reach.get('constants') or [])} констант(а/ы) "
                   f"(замыкание {clo.get('import_modules', _UNMEASURED)} импортом + "
                   f"{clo.get('artifact_modules', _UNMEASURED)} артефактом)")
        for f in (data.get("findings") or []):
            sev = (f.get("severity") or "").upper()
            if sev in ("CRITICAL", "UNCHECKED"):
                out.append(f"   [{sev}] {f.get('text')}"[:400])
        out.append("   ADVISORY: ни одна подстановка этим замером НЕ удалена и ни один "
                   "вызов не изменён — правка любого найденного места это money-path "
                   "и решение владельца")
    elif name == "cio_post_trade_verification.json":
        # §5 ТЗ CIO, ступень `post-trade verification`. Печатаются ТРИ ответа
        # порознь, потому что они и есть три разных вопроса: есть ли предмет ·
        # подают ли ступени наблюдённый исход · про ту ли книгу её последнее
        # слово. Предмет идёт ПЕРВЫМ намеренно: «верифицировать нечего» —
        # полный и честный ответ, и остальные строки при нём не находки.
        c = data.get("counts") or {}
        ctrl = data.get("positive_control") or {}
        subj = data.get("subject") or {}
        inp = data.get("inputs") or {}
        icounts = inp.get("counts") or {}
        out.append(f"   сверка исполненного (§5): {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            failed = [x.get("name") for x in (ctrl.get("checks") or [])
                      if not x.get("passed")]
            out.append("   [НЕ ИЗМЕРЕНО] положительный контроль не пройден "
                       f"({', '.join(filter(None, failed)) or 'причина не названа'}) "
                       "— счёт по §5 не читать")
        else:
            out.append(f"   предмет: {subj.get('verdict') or _UNMEASURED} — "
                       f"ходов книги {subj.get('moves')}, последний "
                       f"{subj.get('last_move') or 'нет'}")
            out.append(f"   вызовов сверки вне тестов {inp.get('sites_production')}: "
                       f"с наблюдённым исходом {icounts.get('OBSERVED')}, "
                       f"из своей же цели {icounts.get('DERIVED_FROM_TARGET')}, "
                       f"не разобрано {icounts.get('UNCHECKED')}")
        for f in (data.get("findings") or [])[:6]:
            out.append(f"   [{(f.get('severity') or '').upper()}] {f.get('text')}"[:400])
        out.append("   ADVISORY: ступени НЕ подаётся фактический исход этим "
                   "замером — соединение стыка это money-path и решение владельца")
    elif name == "cio_policy_change_procedure.json":
        # §48 ТЗ CIO. Печатаются ДВА ответа порознь, потому что требование
        # владельца из двух половин: «не ослаблять молча» (что изменилось и в
        # какую сторону) и «сформировать proposal» (находят ли решение по тому
        # пути, который называет инструкция). Ослабление с достижимым решением
        # находкой не является — иначе строка кричала бы о выполненной процедуре.
        c = data.get("counts") or {}
        ctrl = data.get("positive_control") or {}
        relaxed = data.get("knobs_relaxed") or []
        out.append(f"   правки Risk Policy (§48): {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            failed = [x.get("name") for x in (ctrl.get("checks") or [])
                      if not x.get("passed")]
            out.append("   [НЕ ИЗМЕРЕНО] положительный контроль не пройден "
                       f"({', '.join(filter(None, failed)) or 'причина не названа'}) "
                       "— счёт по §48 не читать")
        else:
            out.append(f"   против снимка v1.0: ослаблено {len(relaxed)}"
                       f"{' (' + ', '.join(relaxed) + ')' if relaxed else ''}, "
                       f"добавлено {len(data.get('knobs_added') or [])}, "
                       f"не менялось {data.get('knobs_unchanged')} из "
                       f"{data.get('knobs_total')}")
        for f in (data.get("findings") or [])[:6]:
            out.append(f"   [{(f.get('severity') or '').upper()}] {f.get('text')}"[:400])
        # Вторая ось (ADR-993): отказ RiskPolicy обходят СТУПЕНЬЮ, не порогом —
        # на ЖИВЫХ записях §43. Печатается ИМЕННОЙ веткой: артефакт схемы v1 оси
        # не несёт, и тогда строка говорит «не измерено», а не «обходов нет».
        bp = data.get("bypass_by_stage")
        if isinstance(bp, dict) and bp.get("verdict") == "measured":
            tr = bp.get("trail") or {}
            w = tr.get("window") or {}
            rj = tr.get("rejudged_within_chain") or {}
            out.append(f"   обход отказа ступенью (ADR-993, с {bp.get('since')}): цепочек "
                       f"{_num(w, 'chains')} · отказов первого гейта {_num(w, 'refused')} · "
                       f"из них ИСПОЛНЕНО {len(w.get('refused_then_executed') or [])} · "
                       f"исполнений {_num(w, 'executions')}, со свежим капиталом сверх гейта "
                       f"{len(w.get('executions_fresh_beyond_gate') or [])} "
                       f"(${_num(w, 'fresh_beyond_gate_usd')}) · переспрос в трейле: "
                       f"{rj.get('verdict') or _UNMEASURED}")
            for rec in (w.get("executions_fresh_beyond_gate") or [])[:4]:
                out.append(f"   [СВЕРХ ГЕЙТА] {rec.get('trade_id')} {str(rec.get('timestamp'))[:10]}: "
                           f"${rec.get('fresh_beyond_gate_usd')} по {rec.get('beyond_by_protocol')}; "
                           f"введены без суда {rec.get('introduced_unjudged')}"[:300])
            sh = bp.get("shadow") or {}
            for book, b in sorted(sh.items()):
                if not isinstance(b, dict):
                    continue
                if b.get("verdict") != "measured":
                    out.append(f"   [НЕ ИЗМЕРЕНО] теневой журнал «{book}»: {b.get('reason')}"[:300])
                    continue
                out.append(f"   тень «{book}»: тримов {_num(b, 'trims')}, переспросов RiskPolicy "
                           f"{_num(b, 'rejudged')} (одобрена {_num(b, 'rejudged_approved')}), на днях с "
                           f"ходом {_num(b, 'trims_on_act_days')}, «отказ → одобрение» в один день "
                           f"{len(b.get('refusal_to_approval_same_day') or [])}")
            vl = bp.get("version_labels") or {}
            if vl.get("verdict") == "measured" and vl.get("undeclared"):
                out.append(f"   [WARN] подписи версии политики на записях {vl.get('undeclared')} "
                           f"против объявленной `{vl.get('declared')}`")
        elif isinstance(bp, dict):
            out.append(f"   [НЕ ИЗМЕРЕНО] вторая ось §48 (обход отказа ступенью, ADR-993): "
                       f"{bp.get('reason') or 'причина не названа'}"[:300])
        else:
            out.append("   [НЕ ИЗМЕРЕНО] вторая ось §48 (обход отказа ступенью, ADR-993): "
                       "артефакт схемы v1, оси в нём нет — перемерить прибором с --data-dir")
        out.append("   ADVISORY: ни один порог этим замером НЕ меняется и ни одно "
                   "решение не переносится — правка порога это money-path и "
                   "решение владельца")
    elif name == "cio_architecture_constraints.json":
        # §45 ТЗ CIO. Печатаем ДВА ответа порознь — концентрацию и LLM, — потому
        # что владелец назвал их в одном пункте, а нарушаются они независимо.
        # Достижимость LLM печатается ВМЕСТЕ с каналом: путь через уведомление
        # владельца это explanation layer, который владелец разрешает, и строка
        # без канала читалась бы как нарушение там, где его нет.
        c = data.get("counts") or {}
        ctrl = data.get("control") or {}
        out.append(f"   разделение слоёв (§45): {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        if not ctrl.get("passed"):
            out.append(f"   [НЕ ИЗМЕРЕНО] положительный контроль не пройден — "
                       f"{ctrl.get('reason') or 'причина не названа'}; счёт по "
                       f"§45 не читать")
        else:
            conc = data.get("concentration") or {}
            out.append(f"   концентрация: максимум {conc.get('max')} из "
                       f"{conc.get('of')} ответственностей в ОДНОМ модуле; "
                       f"совмещают чтение рынка и подпись "
                       f"{len(conc.get('market_and_sign') or [])}")
            for row in (conc.get("modules") or []):
                if (row.get("count") or 0) >= 4:
                    out.append(f"   [МОНОЛИТ] {row.get('module')} "
                               f"({row.get('layer') or '—'}): "
                               + ", ".join(row.get("responsibilities") or []))
            llm = data.get("llm") or {}
            doors = llm.get("doors") or []
            out.append(f"   дверей к LLM в дереве: {len(doors)} — "
                       + (", ".join(f"{d['module']} [{d['kind']}]" for d in doors)
                          or "ни одной"))
            if not llm.get("reach_measured"):
                out.append(f"   [НЕ ИЗМЕРЕНО] достижимость двери LLM: "
                           f"{llm.get('reach_reason')}")
            else:
                for layer, row in (llm.get("by_layer") or {}).items():
                    hits = row.get("modules_reaching") or 0
                    if not hits:
                        continue
                    channel = ("через канал объяснения владельцу"
                               if row.get("through_explanation_channel")
                               else "НЕ через канал объяснения")
                    out.append(f"   · {layer}: достижим у {hits} модул(я/ей), "
                               f"{channel}")
            guard = llm.get("guard") or {}
            if not guard.get("measured"):
                out.append(f"   [НЕ ИЗМЕРЕНО] слепота сторожа инварианта #3: "
                           f"{guard.get('reason')}")
        for f in (data.get("findings") or []):
            if f.get("severity") == "CRITICAL":
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: ответственности этим замером НЕ разносятся и "
                   "сторож НЕ расширяется — это money-path и решение владельца")
    elif name == "decision_audit_trail.json":
        # §43 ТЗ CIO «Audit trail». Печатаем ДЕВЯТЬ полей владельца поимённо, а
        # не одно число находок: вопрос ТЗ — «через месяц ответить ЧЕРЕЗ ДАННЫЕ»,
        # и «6 из 9 не восстановимы» и «6 находок» читаются совершенно по-разному.
        c = data.get("counts") or {}
        out.append(f"   объяснимость прошлой перекладки по данным: "
                   f"{data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')})")
        pop = data.get("population") or {}
        if pop:
            out.append(f"   перекладок в трейле {pop.get('moves')} "
                       f"({pop.get('oldest_move_date')}…{pop.get('newest_move_date')}); "
                       f"объяснимы ПОЛНОСТЬЮ {pop.get('fully_answerable')}; старше "
                       f"месяца {pop.get('moves_older_than_owner_horizon')}")
        fields = data.get("owner_fields") or {}
        if fields:
            answering = [v.get("owner_wording") for v in fields.values()
                         if isinstance(v, dict)
                         and (v.get("counts") or {}).get("present") == pop.get("moves")]
            out.append(f"   девять полей §43: отвечают данными {len(answering)} из "
                       f"{len(fields)} — " + (", ".join(answering) or "ни одного"))
            for key, v in fields.items():
                if not isinstance(v, dict):
                    continue
                cc = v.get("counts") or {}
                if cc.get("present"):
                    continue
                out.append(f"   · {v.get('owner_wording')}: нет вовсе {cc.get('absent')}, "
                           f"частично {cc.get('partial')}, не измерено "
                           f"{cc.get('unmeasured')} — {v.get('detail')}")
        ident = data.get("identity") or {}
        if ident.get("reused_ids"):
            out.append(f"   тождество хода: {ident.get('reused_ids')} из "
                       f"{ident.get('distinct_ids')} значений trade_id названы больше "
                       f"одного раза — join по имени хода отвечает не одним ходом")
        probe = data.get("snapshot_id_probe") or {}
        if probe.get("measured") and not probe.get("content_addressed"):
            out.append("   snapshot_id адресует ПРОГОН, а не содержимое снимка "
                       "(опыт: два вызова производителя на одном входе разошлись)")
        # ADR-989: ось «решение ↔ исполнено». Отсутствие ключа — артефакт снят
        # прибором ПРЕЖНЕЙ версии, и это печатается как «не измерено», а не
        # пропускается молча.
        repro = data.get("reproducibility")
        gap = repro.get("decision_execution_gap") if isinstance(repro, dict) else None
        if isinstance(gap, dict):
            out.append(f"   решение ↔ исполнено (§43 «воспроизводимо», ADR-989): совпали "
                       f"{_num(gap, 'consistent')} · объяснены {_num(gap, 'explained')} · "
                       f"РАСХОДЯТСЯ без записи причины {_num(gap, 'unexplained')} · не измерено "
                       f"{_num(gap, 'unmeasured')} из {_num(gap, 'moves')}")
        else:
            out.append("   решение ↔ исполнено (§43 «воспроизводимо»): НЕ ИЗМЕРЕНО — "
                       "артефакт снят прибором без этой оси (до ADR-989)")
        steps = repro.get("rewrite_steps") if isinstance(repro, dict) else None
        if isinstance(steps, dict) and steps.get("measured"):
            reaches = steps.get("trim_record_reaches_trail")
            reaches_txt = ("да" if reaches is True else "НЕТ — едет к другому носителю"
                           if reaches is False else "записи трима в цикле не найдено")
            out.append(f"   ступеней цикла, переписывающих цель между записью решения и записью "
                       f"хода: {_num(steps, 'rewrites')}; из них видны трейлу полем цели: "
                       f"{_num(steps, 'target_bearing_events_between')}; запись трима ADR-850 "
                       f"доходит до трейла: {reaches_txt}")
        elif isinstance(steps, dict):
            out.append(f"   ступени между решением и ходом: НЕ ИЗМЕРЕНО — {steps.get('reason')}")
        stage = repro.get("stage_in_trail") if isinstance(repro, dict) else None
        if isinstance(stage, dict) and stage.get("measured"):
            out.append(f"   стадия/взвод в цепочке хода (ADR-986): несут {_num(stage, 'carrying')} "
                       f"из {_num(stage, 'moves')} цепочек")
        elif isinstance(stage, dict):
            out.append("   стадия/взвод в цепочке хода: НЕ ИЗМЕРЕНО — словарь полей не ввезён")
        for f in (data.get("findings") or []):
            if isinstance(f, dict) and f.get("severity") == "CRITICAL":
                out.append(f"   [{f['severity']}] {f.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        out.append("   ADVISORY: схема трейла НЕ трогается — дописать поле в запись "
                   "решения значит изменить путь движения капитала, это money-path")
    elif name == "pool_identity_collision.json":
        # ДВА ключа — ОДИН контракт. Потолок концентрации считает ключи разными
        # предметами риска; если они ранжируются на одном пуле DeFiLlama, книга
        # берёт удвоенную долю одного контракта, а КАЖДЫЙ потолок при этом
        # честно доложит, что не нарушен. Пин («не запинен, потому что коллизия
        # известна») тождества не отменяет: незапиненный ключ по-прежнему
        # резолвится, ранжируется и финансируется — «не измерен», а не «не
        # подвержен».
        c = data.get("counts") or {}
        out.append(f"   тождество пулов: {data.get('overall') or _UNMEASURED} "
                   f"(critical={_num(c, 'critical')} warn={_num(c, 'warn')} "
                   f"info={_num(c, 'info')} unchecked={_num(c, 'unchecked')}); "
                   f"ключей сверено: {len(data.get('keys_compared') or [])}")
        for col in (data.get("collisions") or []):
            if isinstance(col, dict):
                out.append(f"   [{col.get('severity')}] {col.get('message')}")
        # Отказ реестра, до которого не доходит исполнение. INFO-строки
        # («расходится, но ветка достижима — отказ состоится») поимённо не
        # печатаются: их восемь, вреда сегодня нет, и вынос их сюда научил бы
        # читателя пролистывать блок. Число звучит — это агрегация, не пропуск.
        loud = [u for u in (data.get("unreachable_refusals") or [])
                if isinstance(u, dict) and u.get("severity") in ("CRITICAL", "WARN")]
        for u in loud[:6]:
            out.append(f"   [{u.get('severity')}] {u.get('message')}")
        quiet = len(data.get("unreachable_refusals") or []) - len(loud)
        if quiet > 0:
            out.append(f"   … и {quiet} INFO-строк(и): реестр и класс адаптера объявляют "
                       f"отказ по-разному, но ключ не опрашивается ⇒ отказ состоится")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
    elif name == "evidence_staleness.json":
        # Лестница ADR-167 на ЖИВОЙ книге. Читается как «сколько наших денег
        # система ещё ВИДИТ». Три вещи звучат отдельно, потому что это три
        # разных события с разными правильными реакциями:
        #   MASS_BLINDNESS — ослепли ВСЕ разом ⇒ это НАША поломка, а не рынок:
        #     чинить фид, капитал не трогать (эвакуация по своей же аварии хуже);
        #   де-риск НАЗВАН — протокол невидим > 168 ч; исполнение money-path и
        #     owner-gated, поэтому строка зовёт к карточке, а не к правке;
        #   БЕЗ ЧАСОВ — у ключа нет отметки наблюдения вовсе, и лестница его не
        #     видит ПО ПОСТРОЕНИЮ (сокращать по незнанию возраста — угадывание).
        #     Эти деньги не станут видимы и после подключения money-path-ноги.
        c = data.get("counts") or {}
        u = data.get("usd") or {}
        out.append(f"   устаревание наблюдения (ADR-167): "
                   f"{data.get('overall') or _UNMEASURED} · действие "
                   f"{data.get('action') or _UNMEASURED} — свежих {_num(c, 'fresh')} "
                   f"мягких {_num(c, 'soft_stale')} жёстких {_num(c, 'hard_stale')} "
                   f"без часов {_num(c, 'unknown_age')}")
        if data.get("action") == "MASS_BLINDNESS":
            out.append(f"   [ТРЕВОГА] {data.get('reason')}")
            out.append("   капитал НЕ трогаем намеренно: ослепли все разом ⇒ "
                       "симптом НАШЕЙ поломки, чинить фид (ADR-167)")
        for r in (data.get("to_derisk") or [])[:6]:
            if isinstance(r, dict):
                out.append(f"   [ДЕ-РИСК НАЗВАН] {r.get('protocol')}: "
                           f"${r.get('held_usd', 0):,.0f} — {r.get('reason')}")
        if data.get("to_derisk"):
            out.append("   исполнение — money-path, owner-gated: карточка "
                       "`agent-derisk-po-slepote-podklyuchit-k-rebalansu`")
        if _num(c, "unknown_age"):
            names = ", ".join(sorted(
                str(r.get("protocol")) for r in (data.get("protocols") or [])
                if isinstance(r, dict) and r.get("stage") == "UNKNOWN_AGE"))
            out.append(f"   [БЕЗ ЧАСОВ] ${u.get('unknown_age', 0):,.0f} стоит на ключах "
                       f"без отметки наблюдения ({names}) — лестница их не видит "
                       f"ПО ПОСТРОЕНИЮ")
        for line in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {line}")
    elif name == "capital_evidence_coverage.json":
        # Приёмка §5 ТЗ владельца «Portfolio CIO»: какая доля НАШИХ ДЕНЕГ стоит
        # на наблюдении. До ADR-226 у числа не было производителя вовсе — его
        # выводили руками 02.08 (25 %), 19.08 и 04.09 (100 %), и приёмкой оно
        # быть не могло: то, что каждый раз считают заново, не краснеет.
        #
        # Число-ДВОЙНИК печатается рядом НАМЕРЕННО. `feed_coverage.live_pct`
        # читается как ответ и им не является: он считает АДАПТЕРЫ вселенной,
        # приёмка — ДОЛЛАРЫ развёрнутой книги. На 04.09 оба равны 100 %, и
        # именно поэтому подмену легко не заметить — расхождение в пп говорит
        # вслух, насколько два вопроса разошлись сегодня.
        usd = data.get("usd") or {}
        hist = data.get("history")
        out.append(f"   доля КАПИТАЛА, ранжированного по наблюдённым числам: "
                   f"{_num(data, 'capital_coverage_pct')}% (цель {_num(data, 'target_pct')}%, "
                   f"было {_num(data, 'baseline_pct')}% на 02.08) — вердикт "
                   f"{data.get('verdict_live_track') or data.get('verdict') or _UNMEASURED}"
                   f" · популяция: {data.get('population') or _UNMEASURED}")
        # ВСЕ книги (ADR-231). До цикла #490 строка выше была единственной, и
        # «100 %» читалось как ответ про весь капитал, будучи ответом про книгу
        # живого трека: рукава Balanced/Aggressive держали $200 778 на литералах
        # и в знаменатель не входили вовсе.
        agg = data.get("all_books") or {}
        if agg:
            measured = agg.get("books_measured") or []
            declared = agg.get("books_declared") or []
            out.append(f"   ВСЕ КНИГИ ({len(measured)} из {len(declared)} померены): "
                       f"покрытие {_num(agg, 'coverage_pct')}% — вердикт "
                       f"{agg.get('verdict') or _UNMEASURED}")
            for rec in (data.get("books") or []):
                if not isinstance(rec, dict):
                    continue
                busd = rec.get("usd") or {}
                out.append(f"   · {rec.get('book')}: {_num(rec, 'coverage_pct')}% из "
                           f"${_num(rec, 'deployed_usd')} (литералом ${_num(busd, 'literal')}"
                           f" · НЕ ИЗМЕРЕНО ${_num(busd, 'unmeasured')}) — "
                           f"{rec.get('verdict') or _UNMEASURED}")
                for row in (rec.get("by_protocol") or [])[:6]:
                    if isinstance(row, dict) and row.get("message"):
                        tag = _UNMEASURED if row.get("bucket") == "unmeasured" else "WARN"
                        out.append(f"       [{tag}] {row.get('message')}")
                for u in (rec.get("unchecked") or [])[:3]:
                    out.append(f"       [{_UNMEASURED}] {u}")
        out.append(f"   развёрнуто ${_num(data, 'deployed_usd')}: наблюдением "
                   f"${_num(usd, 'evidenced')} · помеченным литералом "
                   f"${_num(usd, 'literal')} · НЕ ИЗМЕРЕНО ${_num(usd, 'unmeasured')}")
        alp = data.get("adapters_live_pct")
        out.append(f"   рядом: живых АДАПТЕРОВ вселенной "
                   f"{alp if alp is not None else _UNMEASURED}% — это ДРУГОЙ вопрос "
                   f"(расхождение {_num(data, 'divergence_pp')} пп)")
        # Доллар без провенанса называется ПОИМЁННО и с причиной: «не 100 %» не
        # говорит, ЧТО чинить, а именно это и есть предмет гэпа G1.
        for row in (data.get("by_protocol") or []):
            if isinstance(row, dict) and row.get("message"):
                tag = _UNMEASURED if row.get("bucket") == "unmeasured" else "WARN"
                out.append(f"   [{tag}] {row.get('message')}")
        for u in (data.get("unchecked") or [])[:6]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u}")
        # ТРЕНД, а не мгновение: ТЗ спрашивает «стало ли лучше и держится ли».
        # Окно считается по РАЗНЫМ книгам, а не по прогонам сторожа, и обрезка
        # окна возрастом журнала говорится вслух — «100 % за 30 суток» по
        # двухдневному журналу это ненаблюдение, а не хорошая новость.
        if isinstance(hist, dict) and hist.get("status") != "OK":
            out.append(f"   [НЕ ИЗМЕРЕНО] память покрытия: "
                       f"{hist.get('reason') or _UNMEASURED} — это НЕ «покрытие держалось»")
        elif isinstance(hist, dict):
            trunc = (" ⚠️ окно обрезано возрастом журнала: покрыто "
                     f"{hist.get('covered_days')} сут из {hist.get('window_days')}"
                     if hist.get("window_truncated") else "")
            out.append(f"   память: книг измерено {hist.get('books_measured')}, "
                       f"покрытие {hist.get('coverage_pct_min')}…"
                       f"{hist.get('coverage_pct_max')} %{trunc}")
            if hist.get("books_unmeasured"):
                out.append(f"   [НЕ ИЗМЕРЕНО] книг без числа покрытия: "
                           f"{hist.get('books_unmeasured')} — ряд с дырами и ряд без "
                           f"дыр это разные новости")
    elif name == "house_view_gap.json":
        # Схема ВЫМЕРЕНА по производителю (`monitoring/house_view_gap.py`):
        # расхождения лежат в `gaps`, счётчики — `warn`/`info`/`unchecked`.
        # Прежняя ветка читала `overall`/`counts.critical`/`findings` — ни одного
        # такого поля производитель не пишет, и обязательный шаг печатал
        # «вердикт: None (critical=None …)» при ДВУХ реальных расхождениях.
        # «None» глазом читается как «пусто, всё в порядке» — тот же fail-OPEN,
        # что уже разбирали соседней веткой в этом же файле.
        c = data.get("counts") or {}
        gaps = data.get("gaps") or []
        out.append(f"   расхождений house_view↔факт: {len(gaps)} "
                   f"(warn={_num(c, 'warn')} info={_num(c, 'info')} "
                   f"unchecked={_num(c, 'unchecked')})")
        for g in gaps[:8]:
            out.append(f"   [{g.get('severity')}] {g.get('message')}")
        if gaps[8:]:
            out.append(f"   … ещё {len(gaps) - 8} расхожден(ий) в отчёте")
        for u in (data.get("unchecked") or [])[:4]:
            out.append(f"   [НЕ ИЗМЕРЕНО] {u.get('check')}: {u.get('reason')}")
    elif name == "findings_bridge_report.json":
        # Имя и схема ВЫМЕРЕНЫ по производителю (`findings_bridge.REPORT_REL`),
        # а не по памяти: ветка звалась `findings_bridge.json` и читала поля
        # `counts.opened/pending` — такого файла нет ни у одного производителя,
        # такой схемы нет ни в одном отчёте. Ветка была мёртвой, и обязательный
        # шаг 0-офис печатал по мосту одну строку `generated_at`, хотя манифест
        # требует «deferred читать ОБЯЗАТЕЛЬНО». Тот же класс, что #144: правка
        # детали при мёртвой проводке зелёная и бесполезная.
        out.append(f"   мост находка→карточка: создано {len(data.get('created') or [])} · "
                   f"закрыто {len(data.get('closed') or [])} · отложено "
                   f"{len(data.get('deferred') or [])} · ждут гистерезиса "
                   f"{len(data.get('waiting_hysteresis') or [])} · "
                   f"открытых карточек {_num(data, 'open_cards')}")
        for f in (data.get("created") or [])[:5]:
            out.append(f"   + [{f.get('severity')}] карточка {f.get('card')}")
        for k in (data.get("deferred") or [])[:5]:
            out.append(f"   ⚠️ ОТЛОЖЕНО rate-limit'ом (карточки НЕТ): {k}")
        for k in (data.get("escalated") or [])[:5]:
            out.append(f"   ⬆️ эскалация WARN→CRITICAL: {k}")
        # Гистерезис ЗАКРЫТИЯ (ADR-161): находка пропала, но ряд молчаливых
        # прогонов ещё не набран. Печатать обязательно — иначе шаг 0-офис
        # показывает «мост ничего не закрыл» там, где мост ЖДЁТ подтверждения,
        # и это ровно та болезнь, которую ADR-161 лечит ВНУТРИ моста: молчаливый
        # порог неотличим от бездействия. Клауза дописывается ТОЛЬКО при >0 и
        # ключ НЕ внесён в `_READ_SCHEMA` намеренно — отчёты, написанные до
        # ADR-161, законно его не имеют, и требовать его значило бы поднять
        # «СХЕМА РАЗОШЛАСЬ» на собственной доставке.
        closing = data.get("closing_hysteresis") or []
        if closing:
            out.append(f"   ⏳ ждут ЗАКРЫТИЯ по гистерезису: {len(closing)} — находка пропала, "
                       f"но ряд молчаливых прогонов не набран (молчание одного прогона не есть починка)")
            for c in closing[:5]:
                out.append(f"      {os.path.basename(str(c.get('card') or '?'))}: "
                           f"{c.get('absent_count')}/{c.get('required')} прогон(а) подряд")
        for src in (data.get("sources_unread") or []):
            out.append(f"   [ИСТОЧНИК НЕ ПРОЧИТАН] {src}")
        # Доставка карточек на origin: `needs-owner` вне origin для очереди
        # владельца не существует, поэтому провал доставки — находка, а не деталь.
        d = data.get("delivery") or {}
        if d:
            st = d.get("status")
            if st in ("DELIVERED", "IDLE"):
                # «Наша правка уже на origin» названо ОТДЕЛЬНО от «доставлено»:
                # иначе прогон, где везти было нечего потому, что всё уже там,
                # читается как прогон, где везти было нечего вообще (#268).
                covered = len(d.get("covered_by_origin") or [])
                # «Origin пришёл к тому же исходу раньше нас» — ТРЕТЬЕ основание
                # «везти нечего», и названо оно отдельно от второго: там origin
                # содержит нашу запись, здесь он записал тот же переход СВОЕЙ
                # строкой (наше закрытие оказалось повторным). Схлопнув их, шаг
                # 0-офис перестал бы отличать «мы отстали» от «мы сделали дважды».
                outcome = len(d.get("same_outcome_on_origin") or [])
                # ЧЕТВЁРТОЕ основание, и мера у него СЛАБЕЕ: на origin лежит
                # каждая наша строка тела, но ни одного порядкосохраняющего
                # вложения нет (ручное сведение переплело наш текст с чужим,
                # замер #985). Печатается отдельно и со словом «слабая мера»:
                # выдать слабое доказательство за строгое — тот же дефект, что
                # схлопнуть «уже на origin» с «доставлено».
                unordered = len(d.get("body_lines_on_origin_unordered") or [])
                out.append(f"   доставка карточек: {st} ({len(d.get('delivered') or [])} на origin"
                           + (f"; уже на origin, origin ушёл вперёд: {covered}" if covered else "")
                           + (f"; origin закрыл раньше нас (повторное закрытие): {outcome}"
                              if outcome else "")
                           + (f"; строки тела все на origin, порядок не наш "
                              f"(слабая мера): {unordered}" if unordered else "")
                           + ")")
            else:
                out.append(f"   ⚠️ ДОСТАВКА КАРТОЧЕК {st}: {d.get('reason')} "
                           f"(пыталось {len(d.get('attempted') or [])})")
            # Долг доставки (ADR-081) — ОТДЕЛЬНАЯ строка, а не хвост статуса.
            # Статус говорит про ЭТОТ прогон, долг — про то, чего на origin нет
            # до сих пор; 12.08 схлопывание этих двух вопросов в один означало,
            # что через два часа `IDLE` покажет зелёную строку при трёх
            # недоставленных карточках, и потеря исчезнет из поля зрения.
            debt = d.get("debt")
            if debt is None:
                mark, why = _absent_block(name, data, "debt", root=root, now=now)
                out.append(f"   {mark} долг доставки НЕ ИЗМЕРЕН: в квитанции нет блока "
                           f"debt (ADR-081) — {why}")
            elif debt.get("unmeasured"):
                out.append(f"   ⚠️ долг доставки НЕ ИЗМЕРЕН: {debt['unmeasured']}")
            elif debt.get("count"):
                age = debt.get("oldest_hours")
                age_s = f"старшему {age}ч" if age is not None else "возраст не датируется"
                out.append(f"   ⚠️ ДОЛГ ДОСТАВКИ: {debt['count']} карточк(и) НЕ на origin "
                           f"({age_s}) — поедут следующим прогоном")
                after = debt.get("stale_after")
                for p in (debt.get("stale") or [])[:5]:
                    out.append(f"   ⛔ не рассасывается повтором "
                               f"(≥{after if after is not None else '?'} попыток), "
                               f"нужен человек: {p}")
                for dr in (debt.get("dropped") or [])[:5]:
                    out.append(f"   ⚠️ снято с долга: {dr.get('path')} — {dr.get('reason')}")
        else:
            mark, why = _absent_block(name, data, "delivery", root=root, now=now)
            out.append(f"   {mark} доставка карточек НЕ ИЗМЕРЕНА: в отчёте нет блока "
                       f"delivery — {why}")
        # Доставка СЛЕДА решения владельца (ADR-086) — отдельный вопрос от доставки
        # карточек: мост везёт то, что создал сам, а ответ владельца пишет БОТ, и
        # мост его не создавал никогда. Замер #247: 2 из 9 ответов не были в git
        # ни минуты (с 08.08). Молчание здесь читалось бы как «след на origin».
        oad = data.get("owner_answer_delivery")
        if oad is None:
            mark, why = _absent_block(name, data, "owner_answer_delivery",
                                      root=root, now=now)
            out.append(f"   {mark} след решения владельца НЕ ИЗМЕРЕН: в отчёте нет "
                       f"блока owner_answer_delivery (ADR-086) — {why}")
        else:
            ost = oad.get("status")
            if ost == "DELIVERED":
                out.append(f"   след решения владельца: доставлен "
                           f"{len(oad.get('delivered') or [])} → origin "
                           f"(коммит {oad.get('commit')})")
            elif ost == "IDLE":
                out.append(f"   след решения владельца: весь на origin "
                           f"({len(oad.get('already_on_origin') or [])} карточк(и))")
            else:
                out.append(f"   ⚠️ СЛЕД РЕШЕНИЯ ВЛАДЕЛЬЦА {ost}: {oad.get('reason')} "
                           f"(недоставлено {len(oad.get('pending') or [])})")
            for c in (oad.get("conflicts") or [])[:5]:
                out.append(f"   ⛔ ДВА РАЗНЫХ ОТВЕТА ВЛАДЕЛЬЦА, нужен человек: "
                           f"{c.get('card')} — {c.get('reason')}")
            # Третий исход (цикл #419): расходились, и владелец УЖЕ решил — origin
            # называет вытесненный ответ поимённо. Не ⛔ (звать некого) и не
            # молчание: невидимое вытеснение ничем не отличалось бы от того, что
            # сторож просто перестал смотреть на это поле.
            for s in (oad.get("superseded") or [])[:5]:
                out.append(f"   ↩︎ ответ ВЫТЕСНЕН более поздним, человек не нужен: "
                           f"{s.get('card')} — {s.get('reason')}")
            # Четвёртый исход (цикл #429): выбор владельца ОДИН, разошлись канал и
            # отметка. Не ⛔ — стороны выбирать не надо, спора о решении нет; но и
            # не молчание: 30.08 ровно половина «нужен человек» была об этом, и
            # настоящий спор тонул среди ложных.
            for pv in (oad.get("provenance") or [])[:5]:
                out.append(f"   ≈ тот же ВЫБОР владельца, разный провенанс "
                           f"(человек не нужен): {pv.get('card')} — {pv.get('reason')}")
            # Пятый исход (цикл #437): на origin `owner_choice` стоит, а автора у
            # него нет ни одного — его написал агент. Не ⛔ «два ответа владельца»:
            # ответ владельца ровно ОДИН, и звать его выбирать между собой и
            # агентской записью нельзя — этого он разрешить не может. Но и не
            # молчание: запись на origin НЕВЕРНА, чинить её надо.
            for ua in (oad.get("unattributed") or [])[:5]:
                out.append(f"   ✍︎ на origin owner_choice БЕЗ АВТОРА (не второй ответ "
                           f"владельца — запись без автора; чинить ЗАПИСЬ, не спрашивать "
                           f"владельца): {ua.get('card')} — {ua.get('reason')}")
            for u in (oad.get("unmeasured") or [])[:5]:
                out.append(f"   ⚠️ след НЕ ИЗМЕРЕН: {u.get('card')} — {u.get('reason')}")
    elif name == "loop_retro.json":
        # До этой ветки ретро печаталось как «(пусто)»: generic-ветка ищет
        # status/reason, а у ретро их нет — и ЕГО НАХОДКИ не показывались вовсе.
        # Мост их читает, но обязательный шаг цикла молчал о них, то есть
        # артефакт числился прочитанным, а прочитанного в нём не было ничего.
        fnd = data.get("findings")
        if not isinstance(fnd, list):
            mark, why = _absent_block(name, data, "findings", root=root, now=now)
            out.append(f"   {mark} находки ретро {_UNMEASURED}: в отчёте нет списка "
                       f"findings — {why}")
        else:
            out.append(f"   находок ретро: {len(fnd)}")
            for f in fnd[:5]:
                if isinstance(f, dict):
                    out.append(f"   [{f.get('severity') or _UNMEASURED}] "
                               f"{str(f.get('message') or f.get('key'))[:160]}")
            if len(fnd) > 5:
                out.append(f"   … ещё {len(fnd) - 5} (полный список — data/loop_retro.json)")
        # Полнота архива исходов — СУЖДЕНИЕ, а не возраст (#235: возраст решает
        # читатель, а суждение обязан вынести производитель). Возрастной бюджет
        # того же файла живёт в architecture_conformance и отвечает на свой вопрос.
        comp = data.get("outcomes_completeness")
        if not isinstance(comp, dict):
            mark, why = _absent_block(name, data, "outcomes_completeness",
                                      root=root, now=now)
            out.append(f"   {mark} полнота архива исходов {_UNMEASURED}: в отчёте нет "
                       f"блока outcomes_completeness — {why}")
        elif not comp.get("measured"):
            out.append(f"   ⚠️ полнота архива исходов {_UNMEASURED}: {comp.get('reason')}")
        elif comp.get("missing_days"):
            out.append(f"   🔴 архив исходов НЕПОЛОН: {comp.get('reason')}")
        else:
            out.append(f"   архив исходов полон: {_num(comp, 'expected_days')} закрыт(ых) "
                       f"evidenced-дн(я/ей) с якоря {comp.get('anchor_date')}, дыр нет")
    elif name == "loop_health.json":
        # СИБЛИНГ loop_retro.json, и та же авария — на файле, который её уже
        # объяснил. Ветка ретро заведена со словами «до неё ретро печаталось
        # как (пусто)»; пульс той же петли остался в generic-ветке, а она ищет
        # status/overall/posture/reason/summary, которых loop_health не пишет
        # ни одного. Живой замер 2026-08-28 03:2xZ: артефакт нёс recurrences
        # 3, cards_fate.unreadable 4 и card→close max 66.01ч, обязательный шаг
        # напечатал про него «(пусто)» и засчитал в «прочитано 22, не
        # прочитано 0». Артефакт объявлен в конституции с потребителем
        # `orchestrator` — то есть читать его ОБЯЗАНЫ, а прочитанного в нём не
        # было ничего.
        #
        # Что печатаем и почему именно это (порядок — по цене ошибки):
        #   * `unreadable` — статус карточки НЕ ИЗМЕРЕН: третий исход, который
        #     нельзя складывать ни с «взята», ни с «лежит» (иначе неизмеренное
        #     читается как благополучие);
        #   * `recurrences_total` — производитель сам называет рецидив
        #     СИСТЕМНОЙ причиной, а не случайностью;
        #   * `new` — карточки моста, которые никто не взял: это и есть пульс;
        #   * `note` производителя — его собственная оговорка «медианы по n<5
        #     не интерпретировать»; без неё числа читаются увереннее, чем их
        #     написал автор.
        fate = data.get("cards_fate")
        if not isinstance(fate, dict):
            mark, why = _absent_block(name, data, "cards_fate", root=root, now=now)
            out.append(f"   {mark} судьба карточек петли {_UNMEASURED}: в отчёте нет "
                       f"блока cards_fate — {why}")
        else:
            out.append(f"   петля ADR-066: открытых карточек {_num(data, 'open_cards')} · "
                       f"не взято {_num(fate, 'new')} · в работе {_num(fate, 'in_progress')} · "
                       f"закрыто человеком {_num(fate, 'done_by_human')} · "
                       f"автозакрыто {_num(fate, 'auto_closed')}")
            # Три строки — три РАЗНЫХ утверждения (#421). Раньше они были одной:
            # `unreadable` копил и «статуса не отдали», и «статус есть, но не из
            # перечисления», и живой замер 29.08 показал, что ВСЕ четыре карточки
            # были второго рода (`ingested`) — то есть шаг четвёртые сутки звал
            # разбирать слепое пятно, которого не было. Имена печатаются всегда:
            # число без имён — строка, по которой действовать нечем.
            if fate.get("other_status"):
                named = data.get("cards_other_status")
                tail = (" — " + " · ".join(f"{_basename(c.get('card'))} ({c.get('status')})"
                                           for c in named[:4])
                        if isinstance(named, list) and named else
                        f" — КАКИЕ именно, {_UNMEASURED}: в отчёте нет cards_other_status")
                out.append(f"   ℹ️ {fate['other_status']} карточк(и) моста живут в статусе "
                           f"ВНЕ перечисления петли (прочитаны, но это не new/in-progress/"
                           f"done){tail}")
            if fate.get("unreadable"):
                named = data.get("cards_unreadable")
                tail = (" — " + " · ".join(_basename(c.get("card")) for c in named[:4])
                        if isinstance(named, list) and named else
                        f" — КАКИЕ именно, {_UNMEASURED}: в отчёте нет cards_unreadable")
                out.append(f"   ⚠️ статус {fate['unreadable']} карточк(и) моста "
                           f"{_UNMEASURED}: статуса не отдали вовсе — это НЕ «взята», "
                           f"НЕ «лежит» и НЕ «закрыта»{tail}")
        rec = data.get("recurrences_total")
        if rec is None:
            mark, why = _absent_block(name, data, "recurrences_total", root=root, now=now)
            out.append(f"   {mark} рецидивы {_UNMEASURED}: в отчёте нет "
                       f"recurrences_total — {why}")
        elif rec:
            # Настоящее время — только для живых. Замер 29.08: из 4 рецидивов 2
            # закрыты и молчат с 25–26.08, а строка кричала о всех четырёх как о
            # сегодняшнем событии. Счётчик `recurrences` не стареет никогда, и
            # такая строка перестаёт быть сигналом ровно потому, что верна всегда.
            live = data.get("recurrence_liveness")
            if not isinstance(live, dict):
                out.append(f"   🔴 РЕЦИДИВ: {rec} находк(а/и) ВЕРНУЛИСЬ после закрытия — "
                           "по производителю это системная причина, а не случайность")
                mark, why = _absent_block(name, data, "recurrence_liveness",
                                          root=root, now=now)
                out.append(f"      {mark} живой рецидив от исторического {_UNMEASURED}: "
                           f"в отчёте нет recurrence_liveness — {why}")
            elif live.get("live"):
                hist = (f" · ещё {live['historical']} исторических (закрыты и молчат "
                        f"с {str(live.get('historical_last_seen') or '')[:10]})"
                        if live.get("historical") else "")
                out.append(f"   🔴 РЕЦИДИВ ЖИВОЙ: {live['live']} находк(а/и) вернулись и "
                           f"СЕЙЧАС на доске{hist} — по производителю это системная "
                           f"причина, а не случайность")
            else:
                out.append(f"   ℹ️ рецидивов на доске СЕЙЧАС нет; {live.get('historical')} "
                           f"исторических (последний раз "
                           f"{str(live.get('historical_last_seen') or 'НЕ ИЗМЕРЕНО')[:10]}) — "
                           f"запись остаётся, требования к действию сегодня нет")
            # Голое число объявляло причину системной и не называло НИ ОДНОЙ
            # находки: действовать по такой строке нечем, и она возвращалась
            # каждый цикл нетронутой. Производитель теперь называет класс и
            # ключи (loop_health._recurrence_detail) — печатаем их, а если полей
            # нет (отчёт старого образца), говорим это вслух, а не молчим.
            by_class = data.get("recurrences_by_class")
            recurring = data.get("recurring_findings")
            if not isinstance(by_class, dict) or not isinstance(recurring, list):
                absent = ("recurrences_by_class" if not isinstance(by_class, dict)
                          else "recurring_findings")
                mark, why = _absent_block(name, data, absent, root=root, now=now)
                out.append(f"      {mark} ЧТО именно вернулось {_UNMEASURED}: в отчёте "
                           f"нет recurring_findings/recurrences_by_class — "
                           f"действовать по этой строке нечем; {why}")
            else:
                if len(by_class) == 1:
                    cls, n = next(iter(by_class.items()))
                    out.append(f"      причина ОДНА, а не пять: весь рецидив из класса "
                               f"`{cls}` ({n}) — чинить класс, а не находки поштучно")
                else:
                    out.append("      по классам: " + " · ".join(
                        f"`{c}` {n}" for c, n in list(by_class.items())[:4]))
                uncarded = [r for r in recurring if not r.get("carded")]
                if uncarded:
                    out.append(f"      🔴 вернулись и карточки СЕЙЧАС НЕТ ({len(uncarded)}): "
                               + " · ".join(f"{r.get('key')} ×{r.get('recurrences')}"
                                            for r in uncarded[:4]))
                for r in recurring[:4]:
                    out.append(f"      - {r.get('key')} ×{r.get('recurrences')} "
                               f"(статус {r.get('status')}, карточка "
                               f"{'есть' if r.get('carded') else 'НЕТ'})")
        for key, label in (("latency_finding_to_card", "находка→карточка"),
                           ("latency_card_to_close", "карточка→закрытие")):
            lat = data.get(key)
            if not isinstance(lat, dict):
                mark, why = _absent_block(name, data, key, root=root, now=now)
                out.append(f"   {mark} латентность {label} {_UNMEASURED}: в отчёте нет "
                           f"{key} — {why}")
            elif not lat.get("n"):
                out.append(f"   латентность {label}: измерять нечего (n=0)")
            else:
                out.append(f"   латентность {label}: медиана {lat.get('median_h')}ч · "
                           f"максимум {lat.get('max_h')}ч (n={lat.get('n')})")
        if data.get("note"):
            out.append(f"   оговорка производителя: {str(data['note'])[:160]}")
        # Пятый исход судьбы карточки: мост закрыл её в ПРОДЕ, а на `origin/main`
        # она осталась открытой — и закрытие наверх не возвращается ничем
        # (bridge_closure_drift). `cards_fate` про это не знает по построению:
        # он читает диск ЭТОГО дерева, а очередь по протоколу §3.4 читается из
        # worktree на origin. Цена измерена #480: карточку, снятую 25 дней назад,
        # цикл взял как открытую работу и дошёл до правды только через два
        # gitignored-артефакта. Молчание тут читалось бы как «расхождений нет».
        #
        # Отсутствие блока эта ветка НЕ комментирует СОЗНАТЕЛЬНО. На него уже
        # отвечает объявленная схема (`_READ_SCHEMA` + `_PRODUCER`), и отвечает
        # точнее: она различает «производитель ключа не пишет» и «артефакт
        # произведён РАНЬШЕ доставки ключа». Своя строка здесь означала бы
        # красное на здоровом контуре в каждый цикл до следующего такта
        # производителя — ровно та ложная тревога, которую сняли в #248.
        drift = data.get("closure_drift")
        if isinstance(drift, dict) and drift.get("verdict") == "unmeasured":
            out.append(f"   ⚠️ закрытия моста против origin/main {_UNMEASURED}: "
                       f"{drift.get('unmeasured_reason')}")
        elif isinstance(drift, dict) and drift.get("open_on_origin"):
            rows = drift["open_on_origin"]
            out.append(f"   🔴 ЗАКРЫТО В ПРОДЕ, ОТКРЫТО НА origin/main: "
                       f"{len(rows)} карточк(и) моста — очередь предъявляет циклам "
                       f"работу, снятую ранее (сверено с {str(drift.get('ref_sha'))[:9]})")
            for row in rows[:4]:
                out.append(f"      - {row.get('card_id')} (`{row.get('origin_status')}` "
                           f"наверху, ключ {row.get('key')}, закрыта "
                           f"{str(row.get('closed_at') or _UNMEASURED)[:10]})")
        elif isinstance(drift, dict):
            absent = drift.get("absent_on_origin") or []
            tail = (f" · на origin/main нет вовсе: {len(absent)} (направление "
                    f"РОЖДЕНИЯ, своя карточка)" if absent else "")
            out.append(f"   закрытия моста сверены с origin/main "
                       f"({str(drift.get('ref_sha') or _UNMEASURED)[:9]}): "
                       f"{_num(drift, 'checked')} закрыт(ых), сошлось "
                       f"{_num(drift, 'agreed')}{tail}")
        # Вторая ось того же предмета — ЗНАМЕНАТЕЛЬ (ADR-806, цикл #929). Строка
        # отдельная и печатается ВСЕГДА, в том числе когда ось журнала выше
        # зелена: замер #929 — 0 находок по журналу при 41 по знаменателю, и
        # пересечение осей ПУСТО. Прочитать зелень журнала как ответ про очередь
        # и есть та подмена, ради которой ось заведена.
        #
        # Отсутствие блока эта ветка НЕ комментирует СОЗНАТЕЛЬНО — по той же
        # причине, что и родительский блок выше: на него отвечает объявленная
        # схема (`_READ_SCHEMA` + `_PRODUCER`), и отвечает точнее, различая
        # «производитель ключа не пишет» и «артефакт произведён РАНЬШЕ доставки
        # ключа». Своя строка здесь означала бы красное на здоровом контуре в
        # каждый цикл до следующего такта производителя — ровно та ложная
        # тревога, которую сняли в #248 (её и поймали два теста при первой
        # редакции этой правки).
        tracker = (drift or {}).get("tracker") if isinstance(drift, dict) else None
        if not isinstance(tracker, dict):
            pass
        elif tracker.get("verdict") == "unmeasured":
            out.append(f"   ⚠️ знаменатель закрытий {_UNMEASURED}: "
                       f"{tracker.get('unmeasured_reason')}")
        elif tracker.get("open_on_ref"):
            rows = tracker["open_on_ref"]
            out.append(f"   🔴 ЗАКРЫТО В ДЕРЕВЕ, ОТКРЫТО НА origin/main: "
                       f"{len(rows)} карточк(и) — очередь предъявляет циклам работу, "
                       f"снятую ранее; закрывал НЕ ТОЛЬКО мост, поэтому ось журнала "
                       f"выше о них молчит (сверено с "
                       f"{str(tracker.get('ref_sha'))[:9]}, знаменатель "
                       f"{_num(tracker, 'checked')})")
            for row in rows[:4]:
                out.append(f"      - {row.get('card_id')}: в дереве "
                           f"`{row.get('tree_status')}`, на origin "
                           f"`{row.get('ref_status')}`")
            if len(rows) > 4:
                out.append(f"      … и ещё {len(rows) - 4} (полный список — "
                           f"`python3 -m spa_core.monitoring.bridge_closure_drift`)")
        else:
            unread = len(tracker.get("unreadable") or [])
            out.append(f"   знаменатель закрытий сверен с origin/main "
                       f"({str(tracker.get('ref_sha') or _UNMEASURED)[:9]}): "
                       f"{_num(tracker, 'checked')} терминальных в дереве, сошлось "
                       f"{_num(tracker, 'agreed')}"
                       + (f" · без разбираемого status: {unread}" if unread else ""))
    elif name == "owner_decision_pending.json":
        out.append(f"   статус: {data.get('status')}")
        if data.get("reason"):
            out.append(f"   {str(data['reason'])[:160]}")
        # Полнота очереди: видит ли это дерево ВСЕ вопросы владельца (цикл #270).
        # Отдельной строкой и всегда, по той же причине, что и кнопки ниже: `reason`
        # обрезается до 160 символов, а именно в хвосте стоят идентификаторы карточек,
        # ради которых строка и написана. Молчание тут читалось бы как «очередь полна» —
        # 17.08 ровно так и потерялся `own-34` (needs-owner на origin, файла в проде нет).
        gap = data.get("origin_queue")
        if not isinstance(gap, dict):
            mark, why = _absent_block(name, data, "origin_queue", root=root, now=now)
            out.append(f"   {mark} полнота очереди НЕ ИЗМЕРЕНА: в отчёте нет блока "
                       f"origin_queue — {why}")
        elif not gap.get("measured"):
            out.append(f"   ⚠️ полнота очереди НЕ ИЗМЕРЕНА: {gap.get('reason')}")
        elif gap.get("count"):
            # Исход печатается ПОИМЁННО у каждой карточки (цикл #439). До него строка
            # говорила «файла в дереве нет» про любую находку — а с #439 их три, и
            # чинятся они по-разному: файла нет · в дереве ДРУГОЙ текст (кнопка
            # владельца ответит под чужим вопросом) · ответ пережил свой вопрос.
            _kind_words = {"absent": "файла в дереве нет",
                           "differs": "в дереве ДРУГОЙ текст",
                           "answer_outlived_question": "ответ пережил свой вопрос"}
            names = ", ".join(
                f"{c.get('card_id')} [{_kind_words.get(str(c.get('kind')), c.get('kind') or 'исход не назван')}]"
                for c in (gap.get("hidden") or []))
            out.append(f"   ⚠️ очередь дерева НЕПОЛНА: {gap['count']} вопрос(ов) владельцу "
                       f"есть на {gap.get('ref')} ({str(gap.get('ref_sha'))[:9]}) и до "
                       # «в редакции origin»: карточка `differs` из дерева ДОХОДИТ, но со
                       # старым текстом — «НЕ доходят» без оговорки было про неё ложью (16.10)
                       f"владельца из этого дерева НЕ доходят в редакции origin — {names}")
        else:
            out.append(f"   очередь полна: живые вопросы владельца достижимы из дерева "
                       f"({gap.get('ref')} {str(gap.get('ref_sha'))[:9]})")
        # Третье плечо той же полноты (#351): вопрос владельцу, живущий ТОЛЬКО на
        # ВЕТКЕ. Его не видит ни строка выше (сверяет дерево с `origin/main`), ни
        # отправитель. Печатаем ВСЕГДА и сразу после неё: рядом эти две строки
        # означают «очередь измерена с обеих сторон», а строка выше в одиночку
        # читалась как утверждение о полноте, замера под которым не было.
        bgap = data.get("branch_queue")
        if not isinstance(bgap, dict):
            mark, why = _absent_block(name, data, "branch_queue", root=root, now=now)
            out.append(f"   {mark} вопросы на ВЕТКАХ НЕ ИЗМЕРЕНЫ: в отчёте нет блока "
                       f"branch_queue — {why}")
        elif not bgap.get("measured"):
            out.append(f"   ⚠️ вопросы на ВЕТКАХ НЕ ИЗМЕРЕНЫ: {bgap.get('reason')}")
        else:
            unread = bgap.get("unreadable") or []
            tail = (f"; НЕ ПРОЧИТАНО веток: {len(unread)}" if unread else "")
            if bgap.get("count"):
                names = ", ".join(
                    f"{c.get('card_id')} ({', '.join(c.get('branches') or [])})"
                    for c in (bgap.get("cards") or [])[:3])
                more = (f" (и ещё {bgap['count'] - 3})" if bgap["count"] > 3 else "")
                out.append(f"   ⚠️ вопросов владельцу ТОЛЬКО НА ВЕТКЕ: {bgap['count']} "
                           f"— ни задать, ни закрыть (веток прочитано "
                           f"{bgap.get('branches_read')}){tail}: {names}{more}")
            else:
                out.append(f"   вопросов, живущих только на ветке, нет "
                           f"(веток прочитано {bgap.get('branches_read')}){tail}")
            # Третий исход рядом с «потеряно» и «убрано с базы»: карточку прочитали
            # при разборе ветки и осознанно решили не везти. Печатается ОТДЕЛЬНОЙ
            # строкой и с основанием — «решено не везти» без автора закрыло бы что
            # угодно, а невидимое основание проверить нечем (карточка
            # `inbox-storozh-voprosy-vladeltsa-na-vetke-ne-zn`).
            dropped = bgap.get("dropped") or []
            if dropped:
                names = "; ".join(
                    f"{d.get('card_id')} — {d.get('by')}, {d.get('date')}: {d.get('reason')}"
                    for d in dropped[:3] if isinstance(d, dict))
                more = (f" (и ещё {len(dropped) - 3})" if len(dropped) > 3 else "")
                out.append(f"   🚮 прочитано и осознанно НЕ везём: {len(dropped)} — "
                           f"это РЕШЕНИЕ, а не потеря: {names}{more}")
            # Брак реестра решений — находка о САМОМ реестре. Молчать нельзя: строка
            # с меткой, которую сторож не принял, означает, что автор решение записал,
            # а система его не увидела, и обе стороны считают, что всё в порядке.
            issues = bgap.get("declaration_issues") or []
            if issues:
                names = "; ".join(f"{i.get('where')} — {i.get('reason')}"
                                  for i in issues[:3] if isinstance(i, dict))
                more = (f" (и ещё {len(issues) - 3})" if len(issues) > 3 else "")
                out.append(f"   ⚠️ реестр «не везём» с браком: {len(issues)} — "
                           f"объявлением НЕ считается, карточка остаётся потерей: "
                           f"{names}{more}")
        # Дрейф прод↔origin (цикл #273): отправленная карточка закрыта на origin, а
        # файла в прод-дереве нет. НЕ находка — но и не молчание: до #273 такие
        # строки неделю держали сторожа в WARNING как «не измерено», и именно ради
        # объяснения они оттуда ушли. Объяснение, которого не видно, ничего не стоит.
        closed = data.get("closed_on_origin")
        if isinstance(closed, list) and closed:
            names = ", ".join(f"{c.get('card_id')} (`{c.get('origin_status')}`)"
                              for c in closed if isinstance(c, dict))
            out.append(f"   дрейф прод↔origin: {len(closed)} отправленн(ая/ых) карточк(а/и) "
                       f"ЗАКРЫТЫ на origin, файла в прод-дереве нет — {names}")
        # Принятые поручения (#350): владелец нажал «Принято — беру в работу», и
        # карточка ОСТАЛАСЬ открытой, потому что «принято» — это обещание, а не
        # исполнение. Читатель у обещания ровно один — этот шаг; молчание здесь
        # вернуло бы ровно ту потерю, ради которой статус и заведён.
        # Блока нет вовсе ⇒ говорим «НЕ ИЗМЕРЕНО»: отчёт старого образца не имеет
        # права выглядеть как «принятых поручений нет».
        if "accepted" not in data:
            mark, why = _absent_block(name, data, "accepted", root=root, now=now)
            out.append(f"   {mark} принятые поручения НЕ ИЗМЕРЕНЫ: в отчёте нет блока "
                       f"accepted — {why}")
        else:
            accepted = data.get("accepted")
            accepted = accepted if isinstance(accepted, list) else []
            if accepted:
                names = ", ".join(
                    f"{c.get('card_id')} (принято {str(c.get('accepted_at') or 'когда — не записано')[:19]})"
                    for c in accepted if isinstance(c, dict))
                out.append(f"   ⚠️ принято владельцем, НЕ ИСПОЛНЕНО: {len(accepted)} "
                           f"поручени(е/я) ждут агента — {names}")
            else:
                out.append("   принятых и неисполненных поручений нет")
        # Дрейф прод↔origin ВТОРОГО рода (#472): карточка ЗДЕСЬ открыта, а на origin
        # закрыта и закрыта позже нашего последнего движения. Печатаем ВСЕГДА — и
        # находку, и «не измерено»: молчание об этой оси и есть тот дефект, ради
        # которого строка заведена (шаг 0-офис 2.6 ч заказывал сделанную работу).
        drift_here = data.get("closed_on_origin_open_here")
        if not isinstance(drift_here, dict):
            mark, why = _absent_block(name, data, "closed_on_origin_open_here",
                                      root=root, now=now)
            out.append(f"   {mark} закрытые на origin, открытые здесь, НЕ ИЗМЕРЕНЫ: в "
                       f"отчёте нет блока closed_on_origin_open_here — {why}")
        elif not drift_here.get("measured"):
            out.append("   ⚠️ закрыты ли на origin открытые здесь карточки — НЕ ИЗМЕРЕНО: "
                       f"{drift_here.get('reason', 'причина не названа')}")
        else:
            drifted = drift_here.get("drift") or []
            if drifted:
                names = ", ".join(
                    f"{d.get('card_id')} (`{d.get('origin_status')}` на origin "
                    f"с {str(d.get('origin_change_at') or 'когда — не записано')[:19]})"
                    for d in drifted if isinstance(d, dict))
                out.append(
                    f"   дрейф прод↔origin: {len(drifted)} карточк(а/и) открыт(а/ы) в этом "
                    f"дереве, а на origin УЖЕ ЗАКРЫТ(а/ы) — {names}. Это НЕ поручение и НЕ "
                    f"вопрос владельцу: работа сделана, устарела прод-копия "
                    f"(`nimbalyst-local/` в прод не возит никто)")
            else:
                out.append("   открытых здесь карточек, закрытых на origin, нет")
        accepted_origin = data.get("accepted_on_origin")
        if isinstance(accepted_origin, list) and accepted_origin:
            names = ", ".join(str(c.get("card_id")) for c in accepted_origin
                              if isinstance(c, dict))
            out.append(f"   дрейф прод↔origin: {len(accepted_origin)} принят(ое/ых) "
                       f"поручени(е/я) есть на origin, файла в прод-дереве нет — {names}")
        # Канал: уезжали ли владельцу сообщения с вариантами БЕЗ кнопок (жалоба 14.08).
        # Печатаем ОТДЕЛЬНОЙ строкой и всегда: молчание про этот вопрос читалось бы как
        # «кнопки в порядке», а до цикла #229 он был неизмерим по построению.
        ch = data.get("channel_buttons")
        if not isinstance(ch, dict):
            mark, why = _absent_block(name, data, "channel_buttons", root=root, now=now)
            out.append(f"   {mark} кнопки в канале НЕ ИЗМЕРЕНЫ: в отчёте нет блока "
                       f"channel_buttons — {why}")
        elif not ch.get("measured"):
            out.append(f"   ⚠️ кнопки в канале НЕ ИЗМЕРЕНЫ: {ch.get('reason')}")
        else:
            # Импорт локальный и защищённый: обязательный шаг 0-офис не имеет права
            # упасть из-за строчки оформления — упавший шаг это НЕ прочитанный офис.
            try:
                from spa_core.telegram.buttonless_audit import summary_line

                line = summary_line(ch)
            except Exception as exc:  # noqa: BLE001
                line = (f"⚠️ кнопки в канале НЕ ИЗМЕРЕНЫ: строку не собрать ({exc})")
            out.append(f"   {line}")
    elif name == "rebalance_trigger.json":
        # ADR-240. Generic-ветка печатала бы отсюда ОДНО слово — и слова этого
        # у файла нет вовсе (`status`/`overall`/`posture` он не пишет), то есть
        # артефакт уходил бы в «пустую» строку. Но главное не оформление:
        # `should_rebalance: false` при непустом `unmeasured` означает «повода
        # не нашли ТАМ, ГДЕ СМОТРЕЛИ», и это НЕ «повода нет».
        verdict = data.get("verdict")
        fired = data.get("triggered") or []
        unmeasured = data.get("unmeasured")
        mark = {"REBALANCE": "🔁", "UNCHECKED": "❓"}.get(str(verdict), "✅")
        out.append(f"   {mark} триггеры ребаланса (ADR-031): {verdict or 'ПОЛЕ НЕ НАЙДЕНО'}"
                   f" · сработали: {', '.join(fired) or '—'}")
        if unmeasured is None:
            out.append("   [СЛЕПОТА] поля `unmeasured` нет — файл писан до ADR-240: "
                       "`should_rebalance` там не отличает «повода нет» от «не смотрели»")
        elif unmeasured:
            out.append(f"   [НЕ ИЗМЕРЕНО] {len(unmeasured)} проверк(и) из 5 без входа: "
                       f"{', '.join(str(x) for x in unmeasured)}")
        for key, entry in sorted((data.get("checks") or {}).items()):
            if not isinstance(entry, dict):
                continue
            if entry.get("measured") is False:
                out.append(f"   · {key.upper()}: НЕ ИЗМЕРЕНО — "
                           f"{entry.get('unmeasured_reason') or 'причина не названа'}")
            elif entry.get("triggered"):
                out.append(f"   · {key.upper()}: сработал")
        srcs = data.get("inputs")
        if isinstance(srcs, dict) and srcs:
            out.append("   входы названы: "
                       + " · ".join(f"{k}={v}" for k, v in sorted(srcs.items())))
        out.append("   ADVISORY: капитал по этому вердикту НЕ двигается — живой ход "
                   "решают аллокатор + ADR-060 + демпфер ADR-168")
    elif name == "shadow_trigger_evaluation.json":
        # До цикла #487 этот артефакт попадал в generic-ветку и говорил ровно одно
        # слово — `NOT_READY`. Слово верное и бесполезное: оно одинаково звучит на
        # «копим дни» и на «взвод недостижим никаким ожиданием», а это два разных
        # ответа, и второй требует решения владельца.
        out.append(f"   статус: {data.get('status')} (готов к взводу: "
                   f"{'да' if data.get('ready_to_arm') else 'нет'}) · "
                   f"дней наблюдения {data.get('observation_days')} · "
                   f"ACT {(data.get('counts') or {}).get('act')}")
        for c in (data.get("criteria") or []):
            if c.get("status") != "PASS":
                out.append(f"   [{c.get('status')}] критерий {c.get('criterion')} "
                           f"{c.get('threshold')} (факт: {c.get('actual')})")
        try:
            from spa_core.paper_trading.shadow_trigger_eval import (
                format_blockade, format_trial_reach,
            )

            from spa_core.paper_trading.admissible_size import (
                format_admissible_reach,
            )

            from spa_core.paper_trading.admissible_trim import (
                format_live_trim,
                format_live_trim_cost,
            )

            from spa_core.paper_trading.trim_shape import format_trim_shape

            from spa_core.paper_trading.trim_admissibility import (
                format_trim_admissibility,
            )

            from spa_core.paper_trading.trim_optimum import format_trim_optimum

            from spa_core.paper_trading.trim_size_edge import (
                format_trim_size_edge,
            )

            blockade_lines = (
                format_blockade(data.get("arming_blockade"))
                + format_trial_reach(data.get("trial_grant_reach"))
                + format_admissible_reach(data.get("admissible_size_reach"))
                # ADR-850: четвёртая строка отвечает не «что было бы», а «что
                # живой шаг СДЕЛАЛ» — единственная, по которой видно молчащую
                # проводку.
                + format_live_trim(data.get("live_trim_census"))
                # ADR-853: пятая строка отвечает «чего урезание СТОИЛО» —
                # цена ОДНОГО И ТОГО ЖЕ предложения до и после трима. До неё
                # «ход только МЕНЬШЕ ⇒ консервативнее» было верно по РИСКУ и
                # НЕ ИЗМЕРЕНО по ОКУПАЕМОСТИ.
                + format_live_trim_cost(data.get("live_trim_census"))
                # ADR-854: шестая строка отвечает «стоит ли формы РАЗЛИЧАТЬ» —
                # пропорциональная интерполяция против подмножества при одном
                # потолке и одном движении кэша. Население здесь другое по
                # построению: любое записанное предложение выше потолка, а не
                # только то, до которого дошла живая проводка.
                + format_trim_shape(data.get("trim_shape_census"))
                # ADR-855: седьмая строка отвечает «пустит ли книгу формы
                # риск-политика». Без неё приз шестой строки читается как
                # разрешение его взять, а на живом дне 28.10 книга лучшей
                # формы отказана потолком на ГРУППУ T2.
                + format_trim_admissibility(
                    data.get("trim_admissibility_census"))
                # ADR-859: восьмая строка отвечает «есть ли ДОПУСТИМАЯ книга
                # ЛУЧШЕ жадной». Без неё седьмая читается как «лучшее, что
                # разрешено», а замер 29.10 говорит иное: против лучшей
                # допустимой прежней формы медиана окупаемости 112.43 → 78.28
                # дн., и в горизонт 30 дн. попадает 20 записей против 15.
                + format_trim_optimum(data.get("trim_optimum_census"))
                # ADR-861: девятая строка отвечает «оптимален ли сам КРАЙ
                # отрезка размеров». Без неё восьмая читается как «лучшее
                # допустимое», тогда как ADR-859 назвал край ПРИЧИНОЙ 2 своей
                # нижней границы. Замер 29.10: медиана 75.13 → 74.30 дн., скан
                # строго лучше на 8 из 87, в горизонт 30 дн. 22 → 22 — цена
                # причины РЕАЛЬНА и МАЛА, и ACT она не открывает.
                + format_trim_size_edge(data.get("trim_size_edge_census")))
        except Exception as exc:  # noqa: BLE001
            # Тот же приём, что у кнопок ниже: обязательный шаг 0-офис не имеет
            # права упасть из-за строчки оформления — упавший шаг это НЕ
            # прочитанный офис.
            blockade_lines = [f"Достижимость взвода: ⚠️ НЕ ИЗМЕРЕНА ({exc})"]
        out.extend(f"   {line}" for line in blockade_lines)
    else:
        status = data.get("status") or data.get("overall") or data.get("posture")
        if status is not None:
            out.append(f"   статус: {status}")
        reason = data.get("reason") or data.get("summary")
        if reason:
            out.append(f"   {str(reason)[:160]}")
    return head + (out or [
        f"{_HOLLOW_MARK}: ни ветки в `_summarize_json`, ни строки в "
        "`_READ_SCHEMA`, а generic-ветка не нашла ни `status`/`overall`/"
        "`posture`, ни `reason`/`summary`. Прочитано НИЧЕГО — это НЕ «пусто, "
        "всё в порядке» и НЕ «в файле ничего нет»: файл разобран не был."])


# Пустой разбор — ТРЕТИЙ исход, а не «прочитано». Четвёртый рецидив класса в этом
# файле (findings_bridge · house_view_gap · _health · loop_retro) прожил дольше
# всех остальных именно потому, что «(пусто)» ЗАСЧИТЫВАЛОСЬ в «прочитано»: 28.08
# шаг напечатал про `data/loop_health.json` «(пусто)», написал за него КВИТАНЦИЮ
# потребления и подвёл итог «прочитано 22, не прочитано 0» — при том, что в
# артефакте лежали 3 рецидива и 4 карточки со статусом «не измерено». Квитанция —
# это утверждение «я это прочитал», и на ней стоит проверка B3 сторожа
# архитектуры; правило самого модуля квитанций сказано прямо: «ресит пишется
# ТОЛЬКО после фактического успешного чтения — иначе B3 превращается в театр».
# Разобрать было нечем ⇒ читать было нечего ⇒ квитанции нет, и в итоге стоит
# отдельное число. Молчаливым «прочитано» этот исход больше не притворяется.
_HOLLOW_MARK = "   ⚠️ РАЗОБРАТЬ НЕЧЕМ"


def _summarize_md(full: str, *, now: dt.datetime | None = None) -> list[str]:
    now = now or dt.datetime.now(dt.timezone.utc)
    try:
        with open(full, encoding="utf-8") as f:
            head = [ln.rstrip() for _, ln in zip(range(12), f)]
    except Exception as e:  # noqa: BLE001
        return [f"   (md не прочитан: {e})"]
    stamp = None
    for ln in head:
        m = _MD_TS_RE.search(ln)
        if m:
            stamp = f"{m.group(1)}T{m.group(2)}:00+00:00"
            break
    body = ["   " + ln for ln in head if ln.strip()][:6]
    return [_age_line(stamp, now)] + body


def _resolve(rel: str, *, root: str, data_dir: str | None) -> str:
    """Куда смотреть за артефактом `rel`.

    Без `--data-dir` — как раньше, относительно `--root`.

    С `--data-dir` читается офис ТОГО дерева — целиком, включая
    `docs/SYSTEM_BRIEFING.md`. Первая редакция оставляла брифинг при своём
    дереве («это разные вопросы»), и замер показал, чем это кончается: из
    worktree выходило «прочитано 21, не прочитано 0», где 20 артефактов свежие
    (прод, минуты-часы), а брифинг — git-копия возрастом **1047.7 ч**, и оба
    слагаемых лежали под одним итогом. Смешанная свежесть под одним вердиктом —
    ровно тот дефект, против которого заведена эта правка, только тише.

    Манифест НЕ отсюда: конституция принадлежит дереву, которое проверяем
    (`--root`), а не тому, чьи артефакты читаем.
    """
    if data_dir:
        return os.path.join(os.path.dirname(data_dir), rel)
    return os.path.join(root, rel)


def _main_worktree(root: str) -> str | None:
    """Главное рабочее дерево — ПЕРВАЯ запись `git worktree list` (правило #234).

    Guard'ится целиком: обязательный шаг 0-офис не имеет права упасть из-за
    подсказки в тексте ошибки. Нет git / не репозиторий / что угодно ⇒ None,
    и вызывающий честно скажет «не измерено» вместо выдуманного пути.
    """
    try:
        import subprocess

        out = subprocess.run(["git", "-C", root, "worktree", "list"],
                             capture_output=True, text=True, timeout=10)
        if out.returncode != 0:
            return None
        first = (out.stdout.splitlines() or [""])[0].strip()
        path = first.split(" ")[0] if first else ""
        return path or None
    except Exception:  # noqa: BLE001
        return None


#: Кто ЗАПУСКАЕТ производителя. Отличается от `_PRODUCER` (кто пишет файл):
#: два десятка переписей не имеют своего launchd-агента — их ступенью прогоняет
#: мост находок, и вопрос «отработал ли производитель» адресуется именно ему.
#: Артефакт бегуна назван здесь, чтобы у вопроса был ОДИН ответ данными.
_RUNNER_REPORT = "findings_bridge_report.json"


def _absent_verdict(rel: str, *, root: str, data_dir: str | None,
                    now: dt.datetime) -> tuple[bool, list[str]]:
    """Артефакта нет на диске — это находка или производитель ещё не отработал?

    Два состояния, до #524 неразличимые и печатавшиеся ОДНИМ текстом
    «❌ НЕ ПРОЧИТАН · файла нет на диске» под подписью «красные строки выше =
    действовать (карточки)»:

    * производитель отработал и файла не оставил — **находка**;
    * производитель приехал в дерево ПОСЛЕ последнего прогона своего бегуна —
      исправный контур, ответ будет на следующем прогоне.

    Живой замер 2026-09-08 (цикл #524): `cio_substitution_census.py` доставлен
    пушем в 07:42 и лёг в прод-дерево синком в 09:51; `com.spa.decision_loop`,
    который его зовёт, последний раз отработал в **07:05:59Z**. Обязательный шаг
    напечатал находку об исправном модуле — в песочнице он отрабатывает,
    `positive_control.passed` истинно. Тот же класс, что #248: там его закрыли
    для ПОЛЕЙ схемы («артефакт, произведённый ДО доставки ключа, не может его
    содержать»), а для самого СУЩЕСТВОВАНИЯ артефакта — нет.

    Различающий признак — **объявленный**, а не выведенный: мост записывает
    состав ступени переписей в `censuses.attempted` своего отчёта
    (`findings_bridge.CENSUS_STAGE`). Дата файла нужна только там, где
    объявления ещё нет, и ровно затем, чтобы третий исход не стал вечным:

    1. перепись НАЗВАНА в `attempted`, артефакта нет ⇒ **находка** (и причина,
       если бегун её записал в `censuses.skipped`);
    2. не названа, а отчёт бегуна СТАРШЕ производителя в дереве ⇒ «ЕЩЁ НЕ
       ПРОИЗВОДИЛСЯ» — третий исход, закрываемый следующим прогоном;
    3. не названа, а отчёт бегуна МОЛОЖЕ производителя ⇒ **находка**: код в
       дереве лежит, бегун после его прихода отработал и ступени не позвал —
       ровно форма ADR-259 (объявленный артефакт без производящего вызова);
    4. бегуна спросить нечем (нет отчёта, нет производителя в карте, файл
       производителя не найден) ⇒ прежнее поведение, **находка**. Молчать здесь
       нельзя: «не смог измерить» не есть «всё хорошо».

    ПОПРАВКА ЦИКЛА #525 — решение вынесено в
    `spa_core/monitoring/artifact_absence.py`, ОДНО на обоих читателей вопроса.
    Здесь остаётся только огранка в строки офиса. Перенос был не копированием:
    он замерил прежнюю реализацию и нашёл в ней две дыры, обе — от приёма
    «вывести вместо того, чтобы спросить объявление»:

    * **имя ступени выводилось** из имени файла модуля, а мост её ОБЪЯВЛЯЕТ.
      Для `data/evidence_staleness.json` эти имена разные (`evidence_staleness`
      против `evidence_staleness_monitor`), и ветка 1 не срабатывала НИКОГДА:
      реально провалившаяся перепись с записанной причиной уходила в ветку дат
      и при недавно правленом модуле объявлялась «ещё не производился» —
      **fail-OPEN**, направление опаснее ложной находки. То же у `outcomes`;
    * **бегун подставлялся чужой:** отчёт МОСТА сравнивался с датой модуля для
      любого артефакта карты, включая пять, которых мост не запускает вовсе
      (`architecture_conformance.json`, `chief_investment.json`, `_health.json`,
      `code_sync_status.json`, `rebalance_trigger.json`). Теперь такой артефакт
      получает честное `НЕ ИЗМЕРЕНО` и остаётся находкой.

    Возвращает `(находка?, строки)`.
    """
    from spa_core.monitoring import artifact_absence as _aa

    v = _aa.verdict(rel, root=root, data_dir=data_dir, now=now)
    plain = ["   файла нет на диске"]

    if v.kind == _aa.NOT_YET:
        # ЧЕМ мерили — часть ответа, а не подробность: `run_started_at` это
        # старт процесса бегуна, `generated_at` — начало его последней фазы
        # (ADR-536, цикл #750). Молча назвать второе «прогоном» значило бы
        # повторить ту же подмену момента, только в тексте офиса.
        _clock = ("процесс стартовал" if v.clock_field == "run_started_at"
                  else "мост начался (старт процесса НЕ ИЗМЕРЕН)")
        # ЧЕЙ приход поздний — часть ответа (ADR-812). Производитель и файл,
        # несущий ВЫЗОВ ступени, приезжают не всегда вместе, и назвать
        # «производителя» там, где ждут вызывающего, значило бы отправить
        # читателя смотреть не тот файл.
        _late = (f"несущий вызов {v.carrier}" if v.carrier
                 and v.carrier != v.module else f"производитель {v.module}")
        return False, [
            f"   ⏳ ЕЩЁ НЕ ПРОИЗВОДИЛСЯ (это НЕ находка): {_late} "
            f"лежит в дереве {v.module_age_h:.1f}ч, а у его бегуна "
            f"({_RUNNER_REPORT}) {_clock} "
            f"{v.runner_ran_at} — ДО его прихода.",
            f"   Ответ будет на следующем прогоне бегуна. Если и тогда файла "
            f"не появится, строка станет находкой сама.",
        ]
    if v.kind == _aa.DEFERRAL_OUTLIVED_THE_RUNNER:
        # Следующий шаг у этой находки НЕ тот, что у соседних: вписывать нечего
        # и исполнение искать негде — бегуна просто НЕТ. Пока он молчит, строка
        # про этот артефакт говорила «это НЕ находка», и молчание само себя
        # оправдывало (ADR-1053).
        return True, plain + [
            f"   {v.reason}",
            f"   отсрочка НЕ продлевается: пока бегун молчит, условие отсрочки "
            f"выполняется само, и ответа не будет НИКОГДА. Поднять бегуна "
            f"({_aa.RUNNER_REPORT_REL}) либо вывести ступень карточкой — "
            f"ждать такта бессмысленно",
        ]
    if v.kind == _aa.UNMEASURED_NO_HORIZON:
        return True, plain + [
            f"   {v.reason}",
            f"   объявить `slo_hours` этого артефакта в "
            f"{_aa.MANIFEST_REL} — без срока «ответ будет позже» нечем "
            f"опровергнуть, и отсрочка бессрочна",
        ]
    if v.kind == _aa.ATTEMPTED_AND_ABSENT:
        tail = ([f"   причина пропуска (записана бегуном): {v.skip_reason}"]
                if v.skip_reason else
                [f"   бегун ступень звал и о пропуске НЕ сообщил — файла всё "
                 f"равно нет"])
        return True, plain + [f"   {v.reason}"] + tail
    if v.kind == _aa.CALL_PRESENT_NOT_ATTEMPTED:
        # Следующий шаг у этой находки ДРУГОЙ, чем у соседней «вызова нет»:
        # вписывать нечего, искать надо почему присутствующий вызов не
        # исполнился. Поэтому исход назван отдельно, а не слит в ADR-259.
        return True, plain + [
            f"   {v.reason}",
            f"   вписывать вызов НЕ нужно — он есть; искать, почему он не "
            f"исполнился (ветка проглотила исключение? ступень за условием?)",
        ]
    return True, plain + [f"   {v.reason}"]


# Доказательство ПИСАТЕЛЯ против вывезенной git-ом КОНСТАНТЫ (ADR-875).
#
# Присутствие файла наблюдением НЕ является. `data/` объявлен в `CLAUDE.md`
# как «runtime-only в .gitignore, ЧАСТЬ owner-gated tracked», и вторая
# половина этой фразы и была дырой: git-tracked артефакт лежит в ЛЮБОМ
# worktree потому, что его туда выложил `git checkout`, а не потому, что его
# написал живой флот. Замер цикла #993 на свежем дереве от origin/main: из 142
# целей офиса присутствуют 2, и обе git-tracked ⇒ прежний признак «хоть один
# есть» объявлял дерево производящим и отдавал 140 ложных «НЕ ПРОЧИТАН» под
# подписью «действовать (карточки)» — ровно авария #207, только в семь раз
# крупнее. Это метка «живое» на КОНСТАНТЕ, дословный класс ADR-126.
_WRITER_YES = "writer"            # untracked либо расходится с HEAD
_WRITER_CONST = "constant"        # tracked и равен HEAD — вывезен git-ом
_WRITER_UNMEASURED = "unmeasured"  # git не ответил; НЕ выдаём за ответ


def _git_lines(args: list[str], *, cwd: str) -> list[str] | None:
    """Строки вывода git либо None — «не измерено», а не пустой список.

    Пустой список и неответ обязаны быть различимы (инв. #17): пустой `git
    ls-files` значит «ни один путь не отслеживается», а упавший git — «про
    отслеживание НЕ ИЗВЕСТНО», и свести их значило бы выдать неизвестное за
    ноль.
    """
    try:
        res = subprocess.run(["git"] + args, cwd=cwd, capture_output=True,
                             text=True, timeout=60)
    except Exception:                                          # noqa: BLE001
        return None
    if res.returncode != 0:
        return None
    return [ln for ln in res.stdout.splitlines() if ln.strip()]


def _writer_evidence(present: list[str], *, tree: str) -> dict[str, str]:
    """Для каждого присутствующего артефакта — откуда он в дереве взялся.

    Спрашивается ДВУМЯ пакетными зовами, а не зовом на файл: целей офиса 142,
    и в прод-дереве присутствуют почти все — 142 процесса git превратили бы
    советующий шаг в минутную паузу.

    Три исхода РАЗЛИЧИМЫ и ни один не подставляется вместо другого. Неответ
    git трактуется как `_WRITER_YES` — осознанно, fail-CLOSED в сторону ШУМА:
    обратное умолчание заставило бы сторожа срабатывать на дереве, про которое
    ничего не известно, и ГЛОТАТЬ настоящие пропажи, а это хуже исходной
    аварии (ложная тишина тише ложной находки).
    """
    if not present:
        return {}
    tracked = _git_lines(["ls-files", "-z", "--"] + present, cwd=tree)
    if tracked is None:
        return {rel: _WRITER_UNMEASURED for rel in present}
    tracked_set = set()
    for ln in tracked:
        tracked_set.update(x for x in ln.split("\0") if x)
    # Расхождение с HEAD — тоже доказательство писателя: tracked-артефакт,
    # который флот ПЕРЕПИСАЛ, несёт наблюдение, а не константу.
    changed = _git_lines(["diff", "--name-only", "-z", "HEAD", "--"] + present,
                         cwd=tree)
    if changed is None:
        changed_set: set[str] | None = None
    else:
        changed_set = set()
        for ln in changed:
            changed_set.update(x for x in ln.split("\0") if x)
    out: dict[str, str] = {}
    for rel in present:
        if rel not in tracked_set:
            out[rel] = _WRITER_YES          # untracked ⇒ его писал кто-то
        elif changed_set is None:
            out[rel] = _WRITER_UNMEASURED   # tracked, но «правлен ли» не спросить
        elif rel in changed_set:
            out[rel] = _WRITER_YES          # tracked и ПЕРЕПИСАН ⇒ писатель был
        else:
            out[rel] = _WRITER_CONST        # tracked и равен HEAD ⇒ константа
    return out


def _office_absent_wholesale(targets: list[str], *, root: str,
                             data_dir: str | None) -> list[str] | None:
    """НИ ОДНОГО артефакта офиса в этом дереве — это ОДНА находка, а не двадцать.

    Почему это отдельная ветка, а не «пусть каждый файл скажет за себя».
    Артефакты офиса пишет ЖИВОЙ флот в прод-дерево, и они в `.gitignore`;
    в git-worktree их нет ПО ПОСТРОЕНИЮ. Прежний вывод давал оттуда двадцать
    строк «❌ НЕ ПРОЧИТАН · файла нет на диске» и подпись «красные строки выше =
    действовать (карточки)». Форма — полноценная находка, текст — прямое
    требование действовать; добросовестная сессия, работающая по §3.4 в
    изолированном worktree, заводит двадцать карточек о мёртвом инвест-офисе,
    которого нет (замер цикла #207 — ровно этот вывод первым же прогоном).

    Разделяющий признак ИЗМЕРЕН, а не угадан: в worktree каталог `data/` есть
    (326 файлов, git-tracked), нет именно РАНТАЙМНЫХ артефактов офиса — поэтому
    признак «нет каталога data/» не годится.

    **Поправка ADR-875 (цикл #993).** Не годится и признак «ни один из целевых
    артефактов не СУЩЕСТВУЕТ»: часть `data/` git-tracked (так объявлено в
    `CLAUDE.md`), и такой артефакт лежит в ЛЮБОМ worktree по построению. Замер
    на свежем дереве от `origin/main`: присутствуют 2 цели из 142, и обе
    git-tracked ⇒ прежний признак объявлял дерево производящим и возвращал
    аварию #207 в семикратном размере — 140 строк «❌ НЕ ПРОЧИТАН» под подписью
    «действовать (карточки)». Признак теперь — **доказательство ПИСАТЕЛЯ**
    (`_writer_evidence`): untracked либо расходящийся с HEAD артефакт писал
    кто-то, tracked и равный HEAD — вывез `git checkout`. Хоть один СВИДЕТЕЛЬ ⇒
    дерево производящее, и пропажа соседа это НАСТОЯЩАЯ находка, её печатаем
    как прежде, по одной строке на артефакт.

    Возвращает строки вердикта либо None (обычный ход).
    """
    data_targets = [t for t in targets if t.startswith("data/")]
    if not data_targets:
        return None
    present = [t for t in data_targets
               if os.path.exists(_resolve(t, root=root, data_dir=data_dir))]
    # Вопрос НЕ «существует ли путь», а «есть ли доказательство ПИСАТЕЛЯ»
    # (ADR-875). Спрашивается у того дерева, чьи артефакты мы читаем: с
    # `--data-dir` это чужое (обычно прод) дерево, без него — своё.
    tree = os.path.dirname(os.path.abspath(data_dir)) if data_dir else root
    evidence = _writer_evidence(present, tree=tree)
    witnesses = [r for r in present if evidence.get(r) != _WRITER_CONST]
    if witnesses:
        return None
    where = data_dir or os.path.join(root, "data")
    # Присутствующие-но-константы НАЗЫВАЮТСЯ поимённо: без этого вердикт
    # «ни одного артефакта нет» противоречил бы `ls` и читался бы как ошибка
    # прибора. Их присутствие — факт, оно просто не является наблюдением.
    const_clause = ([
        f"   ПРИСУТСТВУЮТ, но наблюдением НЕ являются ({len(present)}): "
        + ", ".join(sorted(present)),
        "   — они git-tracked и равны HEAD, то есть их выложил `git checkout`, "
        "а не написал флот. Присутствие файла наблюдением не является.",
    ] if present else [])
    main_tree = _main_worktree(root)
    # НЕ подставлять сюда REPO_ROOT: он вычисляется от расположения САМОГО
    # скрипта, то есть из worktree указывает на worktree — совет «гоняйте из
    # прод-дерева (<этот же worktree>)» это выдуманный путь. Либо называем
    # главное дерево по правилу #234 (первая запись `git worktree list`), либо
    # не называем никакого.
    how = (f"гонять шаг 0-офис из ПРОД-дерева ({main_tree}) либо передать "
           f"--data-dir {os.path.join(main_tree, 'data')}"
           if main_tree else
           "гонять шаг 0-офис из ПРОД-дерева (того, куда пишет флот) либо "
           "передать --data-dir <прод>/data; какое дерево главное — здесь НЕ "
           "измерено (`git worktree list` недоступен), путь не выдумываю")
    return [
        f"⚠️ ОФИС НЕ ИЗМЕРЕН: ни один из {len(data_targets)} артефактов офиса "
        f"в этом дереве ({where}) не несёт доказательства ПИСАТЕЛЯ.",
        "   Это ОДНА находка, а не "
        f"{len(data_targets) - len(present)}: артефакты пишет живой флот в "
        "прод-дерево, они в `.gitignore`, и в git-worktree их нет по "
        "построению.",
    ] + const_clause + [
        "   Карточек о «мёртвом инвест-офисе» по этому выводу заводить НЕЛЬЗЯ — "
        "офис не опровергнут, он не измерен.",
        f"   Что сделать: {how}.",
    ]


def _mandate_lines(now: dt.datetime) -> list[str]:
    """Строки о действующем мандате автономии — или честное «не измерено».

    Fail-CLOSED: если модуль не читается (старое дерево, битый импорт), это НЕ
    повод молча продолжать широко. Печатаем УЗКИЙ протокол и называем причину —
    неизмеренная широта полномочий обязана читаться как отсутствие широты.
    """
    try:
        from spa_core.governance.autonomy_mandate import summary_lines
    except Exception as e:  # noqa: BLE001
        return [
            f"⏹ мандат автономии: НЕ ИЗМЕРЕН ({type(e).__name__}: {e})",
            "   режим цикла: ОДНА безопасная задача за цикл (базовый протокол) — "
            "неизмеренная широта полномочий читается как её отсутствие",
        ]
    return summary_lines(now=now)


def main(argv=None, *, now: dt.datetime | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=REPO_ROOT)
    ap.add_argument("--data-dir", default=None,
                    help="читать артефакты офиса из ЧУЖОГО дерева (обычно прод): "
                         "<прод>/data. Квитанции потребления уезжают туда же — "
                         "иначе сторож B3 доложит «офис не читают» на прочитанный офис")
    ap.add_argument("--consumer", default=CONSUMER)
    ap.add_argument("--no-receipts", action="store_true",
                    help="только чтение/печать, без квитанций (для проверок)")
    args = ap.parse_args(argv)
    now = now or dt.datetime.now(dt.timezone.utc)

    # Журнал цены сегментов открывается ПЕРВЫМ делом (ADR-926, заказ G913 п. 3):
    # полный такт шага мерится от входа в `main()`, иначе «остаток такта» молча
    # не включал бы то, что шаг сделал до первого сегмента, и сумма названных
    # сегментов выглядела бы полнее, чем она есть.
    _SEG = SegmentLedger()

    # ── Ширина собственных полномочий — ПЕРВОЙ строкой шага (ADR-101) ────────
    # Печатается ДО манифеста намеренно: «как мне сегодня работать» не должно
    # зависеть от того, читаются ли артефакты офиса. При `return 1` (нет
    # манифеста) и `return 3` (офис не измерить из этого дерева) ответ всё
    # равно уже произнесён. До ADR-101 срок мандата не знал никто: ADR-078
    # истёк 19.08, и вопрос о продлении задал ЦИКЛ РУКАМИ в последний день.
    for _ln in _mandate_lines(now):
        print(_ln)
    print()

    from spa_core.monitoring.consumption_receipts import write_receipt

    manifest_path = os.path.join(args.root, "architecture", "manifest.json")
    with _SEG.timed("чтение манифеста конституции (ADR-066)"):
        try:
            manifest = json.load(open(manifest_path))
        except Exception as e:  # noqa: BLE001
            print(f"❌ манифест не прочитан ({manifest_path}): {e} — шаг НЕ выполнен")
            return 1

    targets = office_targets(manifest, args.consumer)
    if not targets:
        print(f"❌ в манифесте нет active-артефактов с потребителем {args.consumer!r} — "
              f"проверить конституцию")
        return 1

    # Куда пишутся квитанции: они отвечают на вопрос «офис ЧИТАЮТ?» (B3), поэтому
    # обязаны лечь в то дерево, чьи артефакты прочитаны. Квитанция о прод-офисе,
    # осевшая в одноразовом worktree, исчезнет вместе с ним, и сторож честно
    # доложит «не читают» про прочитанное — fail-OPEN наизнанку.
    data_dir = os.path.abspath(args.data_dir) if args.data_dir else None
    receipt_root = os.path.dirname(data_dir) if data_dir else args.root

    print(f"— офис и сторожа → контекст оркестратора ({len(targets)} артефактов) —")
    if data_dir:
        print(f"— артефакты офиса читаются ИЗ ЧУЖОГО ДЕРЕВА: {data_dir} "
              f"(квитанции туда же: {receipt_root}) —")

    absent = _office_absent_wholesale(targets, root=args.root, data_dir=data_dir)
    if absent is not None:
        for ln in absent:
            print(ln)
        print("— итог: офис НЕ ИЗМЕРЕН (0 прочитано). Это НЕ «всё хорошо» и НЕ "
              "находка о состоянии офиса — измерять нечем из этого дерева. —")
        return 3

    consumed = failed = hollow = 0
    not_yet = 0
    with _SEG.timed("чтение артефактов офиса в контекст (ADR-066)", kind="read"):
        for rel in sorted(targets):
            full = _resolve(rel, root=args.root, data_dir=data_dir)
            lines: list[str]
            ok = False
            pending = False
            if not os.path.exists(full):
                # Пропажа соседа при живых соседях — НЕ автоматически находка
                # (#524). Различает `_absent_verdict`, и различает объявлением
                # бегуна, а не догадкой.
                is_finding, lines = _absent_verdict(rel, root=args.root,
                                                    data_dir=data_dir, now=now)
                pending = not is_finding
            elif rel.endswith(".json"):
                try:
                    lines = _summarize_json(rel, json.load(open(full)), now=now,
                                            artifact_root=receipt_root)
                    ok = True
                except Exception as e:  # noqa: BLE001
                    lines = [f"   JSON не прочитан: {e}"]
            else:
                lines = _summarize_md(full, now=now)
                ok = bool(lines) and not any(
                    ln.startswith("   (md не прочитан") for ln in lines)
            if ok and any(ln.startswith(_HOLLOW_MARK) for ln in lines):
                # Ресит НЕ пишется: см. `_HOLLOW_MARK`. Файл открылся и разобрался
                # как JSON — но прочитано из него не было ничего, и утверждать
                # обратное значит кормить проверку B3 собственным эхом.
                mark = "⚠️ ПРОЧИТАН ВХОЛОСТУЮ (ресит НЕ пишется)"
                hollow += 1
            elif ok:
                receipted = True if args.no_receipts else write_receipt(
                    rel, args.consumer, root=receipt_root)
                mark = "✅" if receipted else "⚠️ (ресит НЕ записан)"
                consumed += 1
            elif pending:
                # Третий исход, и он ОТДЕЛЬНОЕ слагаемое итога: складывать его с
                # «прочитано» значило бы объявить измеренным то, чего никто не
                # мерил, а с «не прочитано» — вернуть ту самую ложную находку.
                mark = "⏳ ЕЩЁ НЕ ПРОИЗВОДИЛСЯ"
                not_yet += 1
            else:
                mark = "❌ НЕ ПРОЧИТАН"
                failed += 1
            print(f"{mark} {rel}")
            for ln in lines:
                print(ln)
    # ── критерии открытых карточек (ADR-208) ────────────────────────────────
    # Печатается ДО итоговой строки намеренно: «красные строки выше = действовать»
    # обязано покрывать и эту находку. Карточка, чей собственный критерий уже
    # выполнен, — единственный класс, которого не видит НИ мост (у ручной карточки
    # нет `finding_key`), НИ петля: её находил только тот, кто случайно брал
    # карточку в работу и перемерял (замер #450: 3 из 6).
    print()
    # Деревья этих ДВУХ соседних разделов — ВХОДЫ, и объявление у них ОДНО.
    # Вынесено из тела `try` намеренно: вторая копия тех же двух выражений
    # разошлась бы МОЛЧА, и строка одного раздела отвечала бы о другом дереве,
    # чем строка соседнего — ровно тот класс, который ADR-1081 нашёл внутри
    # одного раздела (статусы из `receipt_root`, числа из дерева МОДУЛЯ).
    _tracker = os.path.join(receipt_root, "nimbalyst-local", "tracker")
    # Дерево ЧИСЕЛ — ТО ЖЕ, из которого взяты статусы (ADR-1081). До правки
    # #1227 вход `data_dir` не передавался ВООБЩЕ: статусы читались из
    # `receipt_root`, а числа — из дерева МОДУЛЯ, и строка раздела молча
    # склеивала два носителя. Замер #1227 на прод-трекере: из 54 открытых
    # карточек с объявленной пробой 47 стояли ровно на этом расхождении.
    _cards_ddir = data_dir or os.path.join(receipt_root, "data")
    with _SEG.timed("критерии открытых карточек (ADR-208)"):
        try:
            from spa_core.monitoring import card_acceptance
            for _ln in card_acceptance.report_lines(
                    card_acceptance.audit(_tracker, data_dir=_cards_ddir)):
                print(_ln)
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— критерии открытых карточек —")
            print(f"   [{_UNMEASURED}] сверка критериев не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── двери к дереву у ВСЕГО реестра проб (ADR-1177) ──────────────────────
    # Вопрос СВОЙ и к соседу выше не сводится. Сосед считает деревья у строк
    # ОТКРЫТЫХ карточек (знаменатель — сегодняшняя очередь, ~54); этот — у
    # ВСЕГО реестра проб (207), то есть отвечает о реестре, а не о том, какие
    # карточки сегодня открыты. Прибор был СИРОТОЙ храповика
    # `test_unwired_scripts_ratchet` с 03.12 (ADR-1177 его написал, звать было
    # некому), и ответа его не читал никто.
    #
    # Деревья передаются ВСЕ ТРИ и это несущая половина проводки, а не
    # аккуратность: перепись, которой деревья НЕ НАЗВАЛИ, отвечает «дерево
    # МОДУЛЯ» у 138 проб из 208 и о названном дереве не говорит НИЧЕГО (замер
    # #1365 на доставляемых байтах: без имён `module_tree` 138 · `no_door` 70;
    # с именами `named` 60 · `other_door` 78 · `no_door` 70). Зов без имён был
    # бы проводкой, читающей вхолостую.
    #
    # Числа `no_door` и `other_door` — НАЗВАННОЕ СОСТОЯНИЕ, а не находка: они
    # давние, вердикта шага не двигают ни одним слагаемым, и `WARN` на них был
    # бы краснотой на ВЕРНОМ состоянии, запирающей чужую починку (урок
    # ADR-1073). Находкой у переписи считается ровно `unmeasured` — проба, чьё
    # дерево назвать нечем; таких сегодня 0.
    with _SEG.timed("двери к дереву у реестра проб (ADR-1177)"):
        try:
            from scripts.probe_numbers_door_census import (
                census as _doors_census,
                report as _doors_report,
            )
            for _ln in _doors_report(_doors_census(
                    data_dir=_cards_ddir, repo_root=receipt_root,
                    tracker_dir=_tracker)):
                print(_ln)
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— двери к дереву у реестра проб (ADR-1177) —")
            print(f"   [{_UNMEASURED}] перепись дверей не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── причина объявленного исключения ПЕРЕМЕРЯЕТСЯ? (ADR-1120 → ADR-1210) ──
    # Вопрос СВОЙ и к двум соседям выше не сводится. Сосед ADR-208 спрашивает
    # КРИТЕРИИ открытых карточек, сосед ADR-1177 — ДВЕРИ К ДЕРЕВУ у реестра
    # проб; этот спрашивает БАЗЫ ИСКЛЮЧЕНИЙ сторожей: несёт ли строка базы
    # причину, и ПЕРЕМЕРЯЕТ ли эту причину хоть один сторож дерева. «Слово
    # вместо замера» — ровно тот класс, который правила проекта запрещают
    # дописывать (инв. #16), и у него не было ни одного живого читателя.
    #
    # Хозяин выбран по ПРЕДМЕТУ, а не по удобству: шаг 0-офис — единственный
    # живой читатель СЕМЬИ переписей сторожей (вырожденные сторожа G44 п. 1,
    # architecture_conformance, двери реестра проб), и база исключений есть
    # вход-перечень сторожа, то есть тот же предмет на один слой ниже. Прибор
    # был СИРОТОЙ храповика `test_unwired_scripts_ratchet` с 27.11 (ADR-1120
    # его написал, звать было некому), и ответа его не читал НИКТО.
    #
    # Долгого дочернего прогона у прибора НЕТ (чистый AST, без сети, без
    # подпроцессов) — поэтому он НЕ обязан жить на шаге 1г, единственном, кто
    # вправе поднять дочерний прогон (ADR-933/1209). Цена ИЗМЕРЕНА
    # секундомером: ~48 с на такт шага (~1000…1500 с), и она названа строкой
    # цены сегментов ниже, а не оценкой здесь.
    #
    # Дерево НАЗЫВАЕТСЯ входом и ПЕЧАТАЕТСЯ прибором (§ поправка #1031
    # `.claude/rules/deployment.md`): и базы, и сторожа — КОД, поэтому берётся
    # дерево, которым исполняется шаг (`args.root`), а не `receipt_root`;
    # умолчание прибора указывало бы на дерево ЕГО ФАЙЛА, то есть молча
    # отвечало бы о другом носителе (урок ADR-559/1081).
    #
    # Находкой считается ровно ПРЕДМЕТ (причина у строки есть, перемерять
    # некому) и сломанный контроль известных членов. `НЕ РАЗОБРАНО` печатается
    # СВОИМ словом и красным не считается: это названная граница меры, и `WARN`
    # на ней был бы краснотой на ВЕРНОМ состоянии, запирающей чужую починку
    # (урок ADR-1073). Сегодня предмет 0, вилка 0…11.
    with _SEG.timed("причина объявленного исключения перемеряется? (ADR-1120)"):
        try:
            from scripts.declared_exclusion_remeasure_census import (
                census as _dex_census,
                report as _dex_report,
            )
            _dex_root = pathlib.Path(args.root).resolve()
            # ДВЕ двери прибора, и обе зовутся по одному разу: `census` —
            # замер, `report` — вердикт о нём. Второй зов `report` на тех же
            # вердиктах был бы вторым ответом о одном замере, то есть местом,
            # где две печати могут разойтись.
            _dex_lines = _dex_report(*_dex_census(_dex_root), _dex_root)
            print(f"— {_dex_lines[0]} —")
            for _ln in _dex_lines[1:]:
                print(_ln)
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— причина объявленного исключения перемеряется? (ADR-1120) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── пересобираемо ли объявление меры класса ADR-1127? (ADR-1130 → ADR-1211) ──
    # Вопрос СВОЙ и к соседу выше не сводится. Сосед ADR-1120 спрашивает БАЗЫ
    # ИСКЛЮЧЕНИЙ сторожей («несёт ли строка причину и перемеряет ли её кто-то»),
    # этот — ОБЪЯВЛЕНИЕ меры целиком: есть ли на диске файл-ожидание, который
    # ПЕРЕСОБИРАЕТ инструмент. Это и есть вопрос о возможности ОДНОЙ двери
    # доставки вместо гейта на каждую меру (направление 1 карточки
    # `inbox-naselenie-mer-bez-voprosa-pri-dostavke-2`), и ответ на него —
    # РАСПРЕДЕЛЕНИЕ предмета, а не одно число.
    #
    # Хозяин выбран по ПРЕДМЕТУ: шаг 0-офис — единственный живой читатель семьи
    # переписей сторожей (вырожденные сторожа G44 п. 1, двери реестра проб,
    # базы исключений ADR-1120), а пересобираемость объявления есть тот же
    # предмет на слой глубже. Прибор был СИРОТОЙ храповика
    # `test_unwired_scripts_ratchet` с 28.11: ADR-1130 его написал, звать было
    # некому, и ответа его не читал НИКТО — поэтому девять дней никто не мог
    # узнать, что прибор ОТКАЗЫВАЕТ (реестр вырос на три двери, контроль о них
    # молчал). Отказ fail-CLOSED без читателя неотличим от молчания.
    #
    # Долгого дочернего прогона у прибора НЕТ (AST + один `git ls-files`, без
    # сети) — поэтому шаг 1г, единственный, кто вправе поднять дочерний прогон
    # (ADR-933/1209), ему не нужен. Цена ИЗМЕРЕНА секундомером: 48,2 с, и она
    # названа строкой цены сегментов ниже, а не оценкой здесь.
    #
    # Дерево НАЗЫВАЕТСЯ входом (§ поправка #1031 `.claude/rules/deployment.md`):
    # и сторожа, и инструменты — КОД, поэтому берётся дерево, которым исполняется
    # шаг (`args.root`); умолчание прибора указало бы на дерево ЕГО ФАЙЛА, то
    # есть молча ответило бы о другом носителе (урок ADR-559/1081).
    #
    # Находкой считается ровно ПРЕДМЕТ (мера, которой общая дверь не накрывает).
    # Это СОСТОЯНИЕ, а не регрессия цикла: сегодня 56 из 264, вилка 56…176.
    with _SEG.timed("пересобираемо ли объявление меры класса ADR-1127 (ADR-1130)"):
        try:
            from scripts.rebuildable_declaration_census import verdict as _rdc_verdict
            _rdc_root = pathlib.Path(args.root).resolve()
            # ОДНА дверь вердикта на оба читателя (ADR-1211): своего `measure`
            # и своего `render` у шага нет — второй путь был бы местом, где
            # печать CLI и печать шага расходятся молча.
            _rdc_code, _rdc_lines, _ = _rdc_verdict(_rdc_root)
            print(f"— {_rdc_lines[0]} —")
            for _ln in _rdc_lines[1:]:
                print(_ln)
            if _rdc_code == 2:
                print(f"   [{_UNMEASURED}] вердикт не снят — причина названа строкой выше")
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— пересобираемо ли объявление меры класса ADR-1127 (ADR-1130) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── уложился ли ограниченный зов в свой предел? (ADR-1017 → ADR-1212) ───
    # Вопрос СВОЙ и к соседям не сводится. `_run_bounded` аналитического
    # агрегатора ограничен сроком, и у этого срока ДВА разных вопроса:
    # «соврал ли исход» (`ok` при превышении — предмет ADR-1015) и «уложился ли
    # зов в предел» (предмет ADR-1212). Второй до 07.12 не задавал НИКТО, и цена
    # этого измерена: прибор выходил `COUNTDOWN_UNMEASURED` + код 2, а в его же
    # печати стояло «предел 0.001 с · start() 0.012440 … 0.082721 с», то есть
    # бюджет пробит в 12…83× на 10 из 10 строк. Число ПЕЧАТАЛОСЬ и не входило ни
    # в один вердикт.
    #
    # Хозяин выбран по ПРЕДМЕТУ: шаг 0-офис — единственный живой читатель семьи
    # приборов, мерящих СВОИ же сторожа и пределы (вырожденные сторожа, двери
    # реестра проб, базы исключений ADR-1120, пересобираемость объявления
    # ADR-1211), а «уложился ли ограниченный зов» есть тот же предмет на слой
    # ниже: именно этим сроком офис ограничивает своих аналитиков.
    #
    # Прибор был ПОСЛЕДНЕЙ сиротой храповика `test_unwired_scripts_ratchet`
    # (ADR-1017 его написал 11.11, звать было некому): карточка
    # `inbox-poslednyaya-sirota-hrapovika-pribor-otsc` назвала три исхода, и
    # выбран первый — живой читатель, ЗНАЯ, что первая ось на этом хосте отвечает
    # «НЕ ИЗМЕРЕНО». Со второй осью этот выбор перестал быть выбором в пользу
    # тишины: читатель получает НАЗВАННУЮ находку плюс НАЗВАННЫЙ неснятый вопрос.
    #
    # Долгого ДОЧЕРНЕГО прогона у прибора НЕТ (свои потоки, ни одного
    # подпроцесса, ни сети, ни диска) — поэтому шаг 1г, единственный, кто вправе
    # поднять дочерний прогон (ADR-933/1209), ему не нужен. Цена ИЗМЕРЕНА
    # секундомером: 11 с, и она названа строкой цены сегментов ниже.
    #
    # Дерева прибор не берёт ВХОДОМ намеренно: его предмет — не файлы, а ЭТА
    # МАШИНА и её планировщик, и «дерево» на такой вопрос не отвечает вовсе.
    #
    # Находка — СОСТОЯНИЕ хоста, а не регрессия цикла.
    with _SEG.timed("уложился ли ограниченный зов в свой предел (ADR-1017 → ADR-1212)"):
        try:
            from scripts.bounded_countdown_probe import verdict as _bcp_verdict
            # ОДНА дверь вердикта на оба читателя (ADR-1211): своего `measure` и
            # своей печати у шага нет — второй путь был бы местом, где печать CLI
            # и печать шага расходятся молча.
            _bcp_code, _bcp_lines, _ = _bcp_verdict([])
            print("— уложился ли ограниченный зов в свой предел "
                  "(ADR-1017 → ADR-1212) —")
            for _ln in _bcp_lines:
                print(f"   {_ln}")
            if _bcp_code == 2:
                # «Пара осей» здесь стояла до 08.12: с ADR-1215 осей ТРИ плюс перемер
                # эквивалентности, и число в тексте читателя обязано сойтись с числом
                # вопросов — иначе шаг называет снятым то, чего не спрашивал.
                print(f"   [{_UNMEASURED}] снят НЕ ВЕСЬ набор осей — причина названа "
                      f"строкой выше; это честный третий исход, а не провал прибора")
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— уложился ли ограниченный зов в свой предел "
                  "(ADR-1017 → ADR-1212) —")
            print(f"   [{_UNMEASURED}] замер не выполнен: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── мерка с ОДНИМ предикатом там, где их ДВА (ADR-1212 → ADR-1213) ─────
    # Вопрос СВОЙ и к соседу выше не сводится, хотя родился из него. Сосед
    # спрашивает ОДИН прибор: уложился ли ЕГО ограниченный зов в предел. Этот
    # спрашивает ВСЁ ДЕРЕВО: сколько ЕЩЁ мерок печатают величину рядом с её
    # объявленным порогом и не сводят их ни одним сравнением.
    #
    # ADR-1212 закрыл ОДНУ дверь и сказал вслух: население класса за пределами
    # того прибора НЕ ИЗМЕРЕНО, нулём это не считается (карточка
    # `inbox-izmerit-naselenie-klassa-odin-predikat-na`). ADR-1213 его измерил.
    #
    # Хозяин выбран по ПРЕДМЕТУ: шаг 0-офис — единственный живой читатель семьи
    # приборов, мерящих СВОИ ЖЕ мерки (вырожденные сторожа, двери реестра проб,
    # базы исключений ADR-1120, пересобираемость объявления ADR-1211, предел
    # ограниченного зова ADR-1212). «Сколько мерок задают один вопрос вместо
    # двух» есть тот же предмет на шаг шире.
    #
    # Опасность класса в том, что он молчит в сторону «чисто»: мерка с одним
    # предикатом не краснеет, и красного теста у класса нет ни одного. Поэтому
    # находится он ЗАМЕРОМ, и замер обязан кому-то докладывать.
    #
    # Долгого ДОЧЕРНЕГО прогона у прибора НЕТ (чистый разбор AST, ни сети, ни
    # подпроцессов), поэтому шаг 1г ему не нужен. Цена ИЗМЕРЕНА секундомером:
    # 8.4 с, и она названа строкой цены сегментов ниже.
    #
    # Находка — СОСТОЯНИЕ дерева, а не регрессия цикла. Найденное — КАНДИДАТЫ:
    # осмысленность сравнения прибор не судит и говорит это вслух.
    with _SEG.timed("мерка с ОДНИМ предикатом там, где их ДВА (ADR-1213)"):
        try:
            from scripts.one_predicate_axis_census import verdict as _opc_verdict
            # ОДНА дверь вердикта на оба читателя (ADR-1211): своей переписи и
            # своей печати у шага нет — второй путь был бы местом, где печать CLI
            # и печать шага расходятся молча.
            # Дерево — КОДА, а не данных: предмет мерки есть ФОРМА исходника.
            # Берётся дерево ЗАПУЩЕННОГО шага (`REPO_ROOT`), и прибор это
            # дерево ПЕЧАТАЕТ сам — молча подставить чужое хуже ошибки.
            _opc_code, _opc_lines, _ = _opc_verdict(REPO_ROOT)
            print("— мерка с ОДНИМ предикатом там, где их ДВА (ADR-1213) —")
            for _ln in _opc_lines:
                print(f"   {_ln}")
            if _opc_code == 2:
                print(f"   [{_UNMEASURED}] вердикт о населении класса не снят — "
                      f"причина названа строкой выше")
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— мерка с ОДНИМ предикатом там, где их ДВА (ADR-1213) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── величина БЕЗ единицы в ИМЕНИ: что мерке ADR-1213 невидимо (ADR-1217) ─
    # Сосед выше спрашивает «сведены ли величина и порог одним предикатом», и
    # пару он узнаёт по СЕГМЕНТУ ИМЕНИ: единица обязана стоять в имени ключа.
    # Решение верное (на подстроке `capital_usd` давал ложную пару), но у него
    # есть обратная сторона, которую тот прибор НАЗЫВАЕТ вслух своей же строкой
    # «НЕ ДОКЛАДЫВАЕТ … величина, у которой единицы в ИМЕНИ нет вовсе»:
    # такая величина ему не видна ПО ПОСТРОЕНИЮ, и население этого класса было
    # НЕ ИЗМЕРЕНО (карточка `inbox-izmerit-naselenie-klassa-velichina-bez-e`).
    #
    # Известный член найден замером 08.12 прямо в предмете ADR-1215: `seconds`
    # рядом с `limit_s` у `scripts/bounded_countdown_probe.py::primitive_control`.
    # Дверь там закрыта — но закрыта РУКАМИ читателя, а не находкой прибора.
    #
    # Хозяин тот же и по той же причине: класс молчит в сторону «чисто»,
    # красного теста у него нет ни одного, находится он ЗАМЕРОМ — а замер
    # обязан кому-то докладывать (урок ADR-1211: отказ fail-CLOSED БЕЗ ЧИТАТЕЛЯ
    # есть тишина). Долгого дочернего прогона у прибора нет (чистый разбор AST),
    # поэтому шаг 1г ему не нужен; цена ИЗМЕРЕНА секундомером — 9.6 с.
    #
    # Печать — ЕДИНСТВЕННОЙ дверью `report_lines` прибора: своей у шага нет, иначе
    # печать CLI и печать шага расходились бы молча.
    with _SEG.timed("величина БЕЗ единицы в ИМЕНИ (ADR-1217)"):
        try:
            from scripts.unnamed_unit_quantity_census import (
                SURFACE_ROOTS as _uuq_roots,
                verdict as _uuq_verdict,
            )
            # Дерево — КОДА, а не данных: предмет мерки есть ФОРМА исходника.
            # Берётся дерево ЗАПУЩЕННОГО шага, и прибор его ПЕЧАТАЕТ сам.
            _uuq_code, _uuq_lines, _ = _uuq_verdict(REPO_ROOT, _uuq_roots)
            for _ln in _uuq_lines:
                print(f"   {_ln}")
            if _uuq_code == 2:
                print(f"   [{_UNMEASURED}] вердикт о населении класса не снят — "
                      f"причина названа строкой выше")
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— величина БЕЗ единицы в ИМЕНИ (ADR-1217) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── пины против гейта финансирования (ADR-236) ──────────────────────────
    # Проводка при рождении. Состояние СТОЯЧЕЕ и молчаливое: запинённый ключ,
    # которого нет в снимке оркестратора, гейт отклоняет как
    # `TVL unverified (missing)` при любом пине и любом живом TVL, то есть
    # решение владельца о смысле ключа невидимо тому, кто решает о деньгах.
    # Дёшево — два файла, без сети и без прогона аллокатора.
    with _SEG.timed("пины против гейта финансирования (ADR-236)"):
        try:
            from scripts.measure_pin_placement_effect import (
                gate_visibility_report_lines as _pin_lines,
                pins_invisible_to_the_gate as _pins_vs_gate,
            )
            _pin_ddir = data_dir or os.path.join(receipt_root, "data")
            for _ln in _pin_lines(_pins_vs_gate(_pin_ddir)):
                print(_ln)
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— пины против гейта финансирования (ADR-236) —")
            print(f"   [{_UNMEASURED}] сверка не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── власть пина у гейта финансирования (ADR-520) ────────────────────────
    # Второй вопрос к тому же месту, и он НЕ следует из первого: сосед выше
    # отвечает, ВИДЕН ли запинённый ключ производителю, по которому решается
    # финансирование. Присутствие имени не означает, что производитель наблюдал
    # ТОТ пул, который пин объявил. Замер 30.09: `aave_v3` и `morpho_blue_base`
    # видны и судятся по ДРУГИМ пулам, `compound_v3` виден и не назвал пула
    # вовсе — $55 000 из $95 000 развёрнутых. Оба артефакта при этом зелены.
    with _SEG.timed("власть пина у гейта финансирования (ADR-520)"):
        try:
            from scripts.pin_identity_authority_census import (
                census as _pin_authority,
                report_lines as _pin_authority_lines,
            )
            _auth_ddir = data_dir or os.path.join(receipt_root, "data")
            for _ln in _pin_authority_lines(_pin_authority(_auth_ddir)):
                print(_ln)
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— власть пина у гейта финансирования (ADR-520) —")
            print(f"   [{_UNMEASURED}] сверка не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── операнд «предыдущий прогон» из git-tracked артефакта (ADR-524, заказ G86 п. 3) ──
    # Вопрос СВОЙ и ни к одному из соседей не сводится: те спрашивают о ПИНАХ и о
    # деньгах, этот — о том, кто кладёт артефакт в дерево, которое сторож прочтёт в CI.
    # Авария ADR-475: половина стоп-крана кустодиана читала `prev_report.stale_48h` из
    # git-tracked файла, обратно его не коммитил никто, и второй операнд «двух прогонов
    # подряд» был константой от 4 июля — ветка молчала 83 дня. Секция краснеет ровно
    # тогда, когда в дереве появляется НОВЫЙ сторож этого класса.
    #
    # Секция несёт ЧЕТЫРЕ оси, и складывать их числа нельзя — у них разные единицы:
    #   · главная (G86 п. 3, ADR-524) — пары «читатель × свой артефакт», достижимые из CI;
    #   · хостовая (G104 п. 2, ADR-621) — те же пары на рабочей машине: заметил бы
    #     читатель подмену операнда закоммиченным каноном;
    #   · артефактная (G104 п. 3, ADR-622) — git-tracked ФАЙЛЫ: у скольких вообще нет
    #     объявленного писателя, то есть для скольких закоммиченная копия есть константа
    #     в любом дереве, которое производителя не запускало.
    #   · перекрёстная (G104 п. 1, ADR-623) — пары «читает и НЕ пишет»: сторож, читающий
    #     прошлый вывод ЧУЖОГО производителя. Односторонность главной оси, названную
    #     ADR-524 вслух; с главной осью население не пересекается по построению.
    with _SEG.timed("операнд «предыдущий прогон» из git-tracked артефакта (ADR-524, "
                    "заказ G86 п. 3)"):
        try:
            from spa_core.monitoring.prior_run_operand_census import (
                measure as _prior_measure,
                format_report as _prior_report,
            )
            print("— операнд «предыдущий прогон» из git-tracked артефакта (ADR-524) —")
            print("   " + _prior_report(_prior_measure(receipt_root)).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— операнд «предыдущий прогон» из git-tracked артефакта (ADR-524) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── находка без читателя внутри цикла (ADR-526, заказ G86 п. 4) ────────
    # Вопрос СВОЙ и к соседу ADR-524 не сводится: тот спрашивает, ЧТО читает
    # сторож (прошлый прогон или константу), этот — читает ли произведённую
    # находку хоть КТО-НИБУДЬ. Авария заказа: кустодиан пишет отчёт каждые 6 ч,
    # а шаг 0-офис его не читал — находка `PUBLISHER_STUCK` доходила только
    # тревогой и красной джобой, то есть мимо цикла. Ноги в объявленном
    # порядке: сначала ПИСАТЕЛЬ (наблюдением, а не объявлением), потом читатель.
    with _SEG.timed("находка без читателя внутри цикла (ADR-526, заказ G86 п. 4)"):
        try:
            from spa_core.monitoring.finding_reader_census import (
                measure as _reader_measure,
                format_report as _reader_report,
            )
            print("— находка без читателя внутри цикла (ADR-526) —")
            _rc = _reader_measure(receipt_root,
                                  data_dir=data_dir or os.path.join(receipt_root, "data"),
                                  now=now)
            print("   " + _reader_report(_rc).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— находка без читателя внутри цикла (ADR-526) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── переживают ли имена упавших тестов раннер (ADR-528, заказ G87 п. 1) ──
    # Вопрос СВОЙ и к соседям не сводится: ADR-524 спрашивает, ЧТО читает сторож,
    # ADR-526 — читает ли находку хоть кто-нибудь, а этот — существует ли ещё
    # то, что читать. Авария заказа: шаг `spa_core/tests/` снят на 94 %, полный
    # перечень из 61 упавшего имени лежал в `reports/stream-spa_core.jsonl`
    # внутри раннера и был уничтожен вместе с ним; в логе осталось 20. Ноги в
    # объявленном порядке: сначала ПИСАТЕЛЬ (покидает ли запись раннер), и только
    # потом читатель — на мёртвой записи перепись читателей отвечала бы мимо.
    with _SEG.timed("переживают ли имена упавших тестов раннер (ADR-528, заказ G87 п. "
                    "1)"):
        try:
            from spa_core.monitoring.failed_name_survival_census import (
                measure as _names_measure,
                format_report as _names_report,
            )
            print("— имена упавших тестов переживают раннер (ADR-528) —")
            print("   " + _names_report(_names_measure(receipt_root)).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— имена упавших тестов переживают раннер (ADR-528) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── односторонность правила принадлежности §49 (ADR-529, заказ G87 п. 2) ──
    # Вопрос СВОЙ и к соседям не сводится: ADR-528 спрашивает, существует ли ещё
    # запись об упавших тестах, а этот — ВХОДИТ ли упавший тест в население, об
    # исходе которого вердикт вообще говорит. ADR-491 назвал односторонность
    # вслух («тест, трогающий поверхность через промежуточный помощник, в
    # население не попадёт») и не посчитал её; заказ требует числа. Секция
    # краснеет ровно тогда, когда в дереве появляется новая дорога через
    # помощника — то есть когда вердикт §49 становится ещё слабее, чем звучит.
    # Документ соседа считается ОДИН раз и передаётся вниз (ADR-674): граф
    # импортов дерева стои́т ~40 с, а шаг 0-офис уже выходит за собственный
    # предел 180 с (карточка `inbox-shag-0-ofis-idet-5-minut-pri-predele-180`).
    # Платить за один и тот же граф дважды значило бы ухудшить измеренный срок
    # ради удобства кода.
    _reach_doc = None
    with _SEG.timed("односторонность правила принадлежности §49 (ADR-529, заказ G87 п. "
                    "2)"):
        try:
            from spa_core.monitoring.membership_reach_census import (
                measure as _reach_measure,
                format_report as _reach_report,
            )
            _reach_doc = _reach_measure(receipt_root)
            print("— односторонность правила принадлежности §49 (ADR-529) —")
            print("   " + _reach_report(_reach_doc).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— односторонность правила принадлежности §49 (ADR-529) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── тот же вопрос — ДРУГОМУ правилу принадлежности (заказ G107 п. 3) ──
    # §49 решает «входит ли тест в область» по одному своему импорту, и это
    # измерено выше. Ровно так же устроены сторожа запрещённых импортов
    # (инв. #3 и #4): область — пять каталогов, нарушение — ПРЯМОЙ импорт в
    # самом файле. Цена ошибки здесь не «вердикт звучит шире замера», а
    # ПРОПУЩЕННОЕ нарушение инварианта, поэтому перепись читается каждый цикл:
    # новая дорога через помощника обязана быть названа в тот же день.
    with _SEG.timed("тот же вопрос — ДРУГОМУ правилу принадлежности (заказ G107 п. 3)"):
        try:
            sys.path.insert(0, os.path.join(receipt_root, "scripts"))
            from forbidden_reach_census import (
                measure as _forbidden_measure,
                format_report as _forbidden_report,
            )
            print("— правило, видящее только прямой импорт (ADR-529 → заказ G107 п. 3) —")
            print("   " + _forbidden_report(_forbidden_measure(receipt_root)).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— правило, видящее только прямой импорт (ADR-529 → заказ G107 п. 3) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── меняет ли расширение населения вердикт §49 (заказ G107 п. 1) ──
    # Вопрос СВОЙ и к двум соседям выше не сводится. ADR-529 спрашивает, СКОЛЬКО
    # дорог правило не видит, и на этом кончается: что стало с дорогой в прогоне,
    # он не знает. ADR-528 спрашивает, переживает ли ЗАПИСЬ раннер. Здесь третий
    # вопрос: стои́т ли за найденной дорогой настоящая ПОЛОМКА, то есть слепота
    # правила есть вред или только свойство. Секция краснеет ровно тогда, когда
    # вердикт §49 у какой-нибудь поверхности держится на слепоте правила.
    # Записи прогона на хосте не держит никто (заказы G106/G150) — тогда секция
    # честно говорит «НЕ ИЗМЕРЕНО» с НАЗВАННОЙ причиной и графа не строит вовсе.
    with _SEG.timed("меняет ли расширение населения вердикт §49 (заказ G107 п. 1)"):
        try:
            from spa_core.monitoring.verdict_population_shift import (
                measure as _shift_measure,
                format_report as _shift_report,
            )
            print("— меняет ли расширение населения вердикт §49 (заказ G107 п. 1) —")
            print("   " + _shift_report(_shift_measure(receipt_root)).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— меняет ли расширение населения вердикт §49 (заказ G107 п. 1) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── дорога есть достижимость, а не ИСПОЛНЕНИЕ (ADR-674, заказ G107 п. 2) ──
    # Вопрос СВОЙ и к трём соседям выше не сводится. ADR-529 спрашивает, сколько
    # дорог правило §49 не видит (односторонность в сторону ЗАНИЖЕНИЯ). ADR-673
    # спрашивает, что стало с этими дорогами в ПРОГОНЕ. Здесь — обратная
    # односторонность, которую ADR-529 назвал вслух и не посчитал: дорога есть
    # достижимость, а не исполнение. Мерится У ТЕСТА (какие имена он ЗОВЁТ), а
    # не у графа: граф отвечает «исполнилась бы дуга при импорте», и это другой
    # вопрос. Секция краснеет ровно тогда, когда в дереве появляется находка,
    # за которой зова нет ВОВСЕ, — то есть когда дорога §49 оказывается
    # достижимостью без исполнения. Цена «ввоз исполняет тело модуля» требует
    # ВТОРОГО графа и здесь НЕ спрашивается: такт шага 0-офис дороже ответа,
    # а не спрошенная ось говорит это вслух (`not_asked`), а не нулём.
    with _SEG.timed("дорога есть достижимость, а не ИСПОЛНЕНИЕ (ADR-674, заказ G107 п. "
                    "2)"):
        try:
            from spa_core.monitoring.helper_execution_census import (
                measure as _exec_measure,
                format_report as _exec_report,
            )
            print("— дорога есть достижимость, а не исполнение (заказ G107 п. 2) —")
            # Находки соседа подаются ВХОДОМ, если он их уже посчитал: тогда эта
            # секция стои́т разбор тест-файлов, а не второй граф. Не посчитал ⇒
            # считаем сами, и это НАЗВАНО входом, а не умолчанием.
            print("   " + _exec_report(_exec_measure(
                receipt_root, reach_doc=_reach_doc)).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— дорога есть достижимость, а не исполнение (заказ G107 п. 2) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── кто спрашивает «та ли это книга» (ADR-561, заказ G97 п. 2) ──
    # Вопрос СВОЙ и к соседям не сводится: ADR-526 спрашивает, читает ли находку
    # хоть кто-нибудь, ADR-559 — ЧЬЯ мера произвела вердикт пробы, а этот — о
    # ТОМ ЛИ ДЕРЕВЕ вердикт вообще. Прибор, восстановивший книгу из журнала
    # ходов, одинаково молчит у успокоившейся системы, у замороженного канона
    # `data/` и у книги, двигавшейся МИМО записи; различает их только сверка со
    # стоящей книгой. Читателя тут нет АРТЕФАКТА по построению: род вердикта
    # есть свойство КОДА — у него нет такта и нет срока годности, поэтому ни
    # ступени моста, ни `slo_hours` ему не положено (та же развилка, что у
    # ADR-559). Секция краснеет ровно тогда, когда в дереве появляется НОВЫЙ
    # прибор, судящий о настоящем по журналу и никем не спрошенный.
    with _SEG.timed("кто спрашивает «та ли это книга» (ADR-561, заказ G97 п. 2)"):
        try:
            from spa_core.monitoring.judged_state_identity_census import (
                measure as _identity_measure,
                format_report as _identity_report,
            )
            print("— кто спрашивает «та ли это книга» (ADR-561) —")
            # Дерево НЕ `receipt_root`, и это намеренно (урок ADR-559): предмет —
            # КОД, поэтому мерить надо то дерево, из которого прибор исполняется.
            # `receipt_root` при `--data-dir` указывает на ПРОД-дерево, и ответ стал
            # бы «приборы одного дерева × приёмка другого» — ровно та развилка, из-за
            # которой сводка §49 читает род по `card_acceptance.__file__`.
            print("   " + _identity_report(
                _identity_measure()).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— кто спрашивает «та ли это книга» (ADR-561) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── вторая дорога отрисовки ADR-562 СНЯТА (ADR-683) ────────────────────
    # Здесь стояла отдельная секция, звавшая `office_section` производителя
    # напрямую. Она печатала числа `data/artifact_stamp_clock_doors.json` — и
    # ровно поэтому реестр артефактов, который про эту дорогу не знал, звал тот
    # же файл «⚠️ ПРОЧИТАН ВХОЛОСТУЮ (ресит НЕ пишется)» в ТОМ ЖЕ прогоне.
    # Теперь дорога ОДНА: поимённая ветка `_summarize_json` + `_READ_SCHEMA` +
    # `_PRODUCER`, как у всех соседей-переписей. Квитанция пишется там, где
    # напечатано число, и единица счётчика «ВХОЛОСТУЮ» снова значит ровно вред.
    # Возраст и просрочку такта печатает та же ветка (`format_report`);
    # «производился ли артефакт вообще» отвечает `_absent_verdict` по
    # объявлению ступени моста (`findings_bridge.CENSUS_STAGE`), а не по дате
    # файла, — то есть различение «не мерил никто» / «ещё не отработал»
    # не потеряно, а передано тому, кто умеет его объявить.

    # ── порог сенсора против ТАКТА предмета (ADR-646, заказ G146 п. 2) ──
    # Вопрос СВОЙ, и к соседям он не сводится. Ряд ADR-526…645 спрашивал, читает
    # ли находку хоть кто-нибудь; ADR-562 — правда ли ВОЗРАСТ артефакта; этот —
    # способен ли вердикт сторожа вообще что-то значить. Сторож, чей порог
    # свежести объявлен МЕНЬШЕ такта писателя, красен между двумя исправными
    # прогонами: он прочитан, но его нечем отличить от тика часов, и читатель
    # выучивает эту строку пропускать. Молчащий сторож и всегда-красный гасятся
    # ОДИНАКОВО, а второй при этом выглядит работающим.
    #
    # Читателя-АРТЕФАКТА тут нет по построению (та же развилка, что у ADR-559 и
    # ADR-561): предмет — КОД и ОБЪЯВЛЕНИЯ конституции, у них нет такта и нет
    # срока годности, поэтому ни ступени моста, ни `slo_hours` этой секции не
    # положено. Секция краснеет ровно тогда, когда в дереве появляется НОВЫЙ
    # порог ниже такта своего предмета.
    with _SEG.timed("порог сенсора против ТАКТА предмета (ADR-646, заказ G146 п. 2)"):
        try:
            from spa_core.monitoring.sensor_tact_census import (
                measure as _tact_measure,
                format_report as _tact_report,
            )
            print("— порог сенсора против такта предмета (ADR-646) —")
            # Дерево — то, из которого исполняется прибор, а НЕ `receipt_root`:
            # предмет здесь код, и ответ «приборы одного дерева × конституция
            # другого» был бы вердиктом ни о чём (урок ADR-559).
            print("   " + _tact_report(_tact_measure()).replace("\n", "\n   "))
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— порог сенсора против такта предмета (ADR-646) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # Население класса ADR-851 (ADR-856, заказ G855 п. 4). Вопрос секции —
    # НЕ «работает ли прибор», а «различает ли дерево „шага не звали“ от
    # „замера нуля“». У класса есть ЭТАЛОН, и он здесь ЗАПУСКАЕТСЯ на двух
    # сценах, отличающихся РОВНО полем: сломайся он опять — секция покраснеет
    # в тот же день, а не через два месяца.
    #
    # Читателя-АРТЕФАКТА тут нет по построению — ровно та же развилка, что у
    # соседней секции выше: предмет есть КОД, у него нет такта и нет срока
    # годности. Поэтому ни ступени моста, ни `slo_hours` секции не положено.
    with _SEG.timed("различает ли дерево «шага не звали» от «замера нуля» (ADR-856)"):
        try:
            from spa_core.monitoring.additive_field_reader_census import (
                run_census as _afc_census,
                format_report as _afc_report,
            )
            print("— читатель аддитивного поля: население класса ADR-851 (ADR-856) —")
            # Дерево — то, из которого исполняется прибор, а НЕ `receipt_root`:
            # предмет здесь код (урок ADR-559, та же причина, что у секции выше).
            for _line in _afc_report(_afc_census()):
                print(f"   {_line}")
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— читатель аддитивного поля: население класса ADR-851 (ADR-856) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # Провенанс претензии о контрольном прогоне CI (ADR-1124, заказ G1097
    # п. 10 ← G1096 п. 6). Вопрос секции — НЕ «красен ли CI», а «можно ли
    # перемерить то, что о нём сказали владельцу»: претензия с числом или
    # родом падения и БЕЗ номера прогона неопровержима по построению, и ни
    # один сторож о ней ничего не скажет.
    #
    # Два дерева РАЗНЫЕ намеренно. Announce-лог — ДАННЫЕ, поэтому берётся из
    # `data_dir` (из worktree живого лога нет по построению). Канонический
    # читатель — КОД, поэтому берётся из дерева, которым исполняется шаг, а
    # не из `receipt_root`: иначе вердикт был бы «претензии одного дерева ×
    # читатель другого», то есть ответ ни о чём (урок ADR-559).
    with _SEG.timed("можно ли перемерить претензию о прогоне CI (ADR-1124)"):
        try:
            from spa_core.monitoring.ci_claim_provenance import (
                run_census as _cicp_census,
                format_report as _cicp_report,
            )
            print("— провенанс претензии о контрольном прогоне CI (ADR-1124) —")
            _cicp_ddir = data_dir or os.path.join(receipt_root, "data")
            # Дерево КОНТЕНТА называется ЯВНО (ADR-1125): носители 2–4 —
            # карточки трекера, `docs/journal/**` и производитель утренней
            # сводки, — живут в дереве, а не в `data/`, и прод-дерево
            # расходится с origin ПО ПОСТРОЕНИЮ. Умолчание дало бы тот же
            # путь молча, и читатель не узнал бы, о чьём носителе ответ:
            # население, снятое здесь, есть свойство ЭТОГО дерева, а не
            # проекта (§ поправка #1031 `.claude/rules/deployment.md`).
            # Цена оси ИЗМЕРЕНА: +2,6 с к такту (0,18 с против 2,75 с).
            for _line in _cicp_report(_cicp_census(
                    data_dir=_cicp_ddir, repo_root=args.root,
                    carrier_root=args.root, ask_canonical=True)):
                print(f"   {_line}")
        except Exception as _exc:  # noqa: BLE001 — молчание здесь = fail-OPEN
            print("— провенанс претензии о контрольном прогоне CI (ADR-1124) —")
            print(f"   [{_UNMEASURED}] перепись не выполнена: "
                  f"{type(_exc).__name__}: {_exc}")
    print()

    # ── цена сегментов этого прогона (ADR-926, заказ G913 п. 3) ─────────────
    # Печатается ДО итоговой строки намеренно: «из чего складывается такт» —
    # находка о САМОМ ШАГЕ, и следующая сессия обязана прочитать её там же, где
    # читает остальные находки, а не искать секундомер. Число ОБЪЯВЛЕННЫХ
    # переписей берётся паритетом с исходником (AST), а не литералом.
    for _ln in segment_price_lines(_SEG, blocks=census_block_census()):
        print(_ln)
    print()

    # Клауза о вхолостую ДОПИСЫВАЕТСЯ, а не переписывает итог: в здоровом
    # состоянии (hollow=0) строка та же, что и была, — соседние тесты сверяют её
    # дословно, и ослаблять их ради нового счётчика было бы нечестно.
    hollow_clause = (f", ⚠️ ВХОЛОСТУЮ {hollow} (разобрать нечем, ресит не "
                     f"записан — артефакт объявлен читаемым, а прочитано "
                     f"ничего)" if hollow else "")
    # Ровно та же осторожность, что и с «вхолостую»: клауза ДОПИСЫВАЕТСЯ, в
    # здоровом состоянии (not_yet=0) итоговая строка побайтово прежняя.
    pending_clause = (f", ⏳ ЕЩЁ НЕ ПРОИЗВОДИЛСЯ {not_yet} (производитель в "
                      f"дереве новее последнего прогона своего бегуна — это НЕ "
                      f"находка и НЕ прочитанное)" if not_yet else "")
    print(f"— итог: прочитано {consumed}{hollow_clause}{pending_clause}, "
          f"не прочитано {failed}. "
          f"Красные строки выше = действовать (карточки), это не декорация. —")
    return 0


if __name__ == "__main__":
    sys.exit(main())
