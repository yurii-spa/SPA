#!/usr/bin/env python3
"""Состояние Day 65 и причина доли Aave 39.7 % — предъявимо ли оно и названа ли причина.

Критерий §50 приказа владельца «Portfolio CIO»
(`inbox-task-portfolio-cio-dynamic-capital-alloc`) — дословно **«Объяснено
текущее состояние Day 65 и причины Aave 39.7%.»** До цикла #1291 мерки у него
не было: сводка `scripts/cio_dod_rollup.py` печатала «пробы нет / мерки нет»,
то есть вердикт было взять неоткуда.

Дешёвая дорога спрошена ПЕРВОЙ и ответила «пусто» — это ЗАМЕР
------------------------------------------------------------------------------
Заказ класса ADR-1133 велит ПЕРЕД тем, как объявлять критерий §50 долгом
работы, спросить дерево, нет ли уже живой пробы его предмета. Спрошено
калиброванной осью ADR-1137 (`scripts/s50_measure_candidate_census.py`, замер
#1291): **кандидатов 0**, и у ЭТОГО критерия ось не связала ни одного § ТЗ —
общих стемов с заголовками меньше двух. То есть класс ADR-1133 по этому
критерию ИСЧЕРПАН, мерку надо ПИСАТЬ, а не находить. Нулём это не считается:
связь могла быть смысловой (ровно класс промаха §6 в калибровке самой оси).

Чего ждёт владелец — сказано в §5 ТЗ, и это ДВА перечня и ТРИ вопроса
------------------------------------------------------------------------------
    Aave
    Почему Aave сейчас занимает: $40,000 · 39.7% portfolio · 2.7% APY
    Кто и когда принял решение о размере $40,000?
    Является ли $40k: hardcoded allocation; Tier allocation; initial
      allocation; maximum allocation; target allocation; historical
      allocation, который никто не пересматривает; результатом optimizer;
      чем-то другим?
    Почему при падении APY до 2.7% позиция не уменьшается?
    Cash
    Почему Cash составляет: $10,867 · 10.8%
    Является ли это: liquidity reserve; unallocated capital; failed
      deployment; policy reserve; intentional cash buffer?
    Какой target cash allocation установлен системой?

Владелец задал вопрос С ВАРИАНТАМИ ОТВЕТА. Поэтому шкалу этой меры прибор НЕ
ВЫДУМЫВАЕТ — он ЧИТАЕТ её из карточки: перечни альтернатив, их число и слова —
собственность владельца. Перечень, набранный здесь литералом, был бы ответом о
прозе автора прибора, а не о приказе (урок ADR-1139).

Носитель объяснения тоже назван ВЛАДЕЛЬЦЕМ, а не выбран прибором
------------------------------------------------------------------------------
§6 ТЗ: «До реализации подготовить документ: PORTFOLIO_CIO_AS_IS.md». Он же
обязан содержать раздел «Root cause» — «почему возможно 39.7% portfolio at
2.7% APY». Поэтому ось носителя спрашивает ИМЕННО этот документ.

Чем эта мера НЕ является (замер ширины, ADR-1070)
------------------------------------------------------------------------------
* `cio_as_is_deliverable_is_whole` (мера критерия «Выполнена диагностика
  текущей системы») судит ЦЕЛОСТНОСТЬ §6: шесть разделов владельца названы
  заголовком, якорей замера 35, ни один путь не выдуман. «Документ цел» и
  «состояние дня приказа предъявлено, причина доли названа» — РАЗНЫЕ
  утверждения, и первое ШИРЕ второго.
* `day65_risk_blocks_are_broken_down` (ADR-1139) и
  `paper_apy_formula_is_verified` (ADR-1140) стоя́т на ДРУГИХ подразделах того
  же §5 — «Risk blocks» и «Paper APY», — и у каждого свой критерий §50.
  Владелец сам развёл их строками Definition of Done, поэтому ширина делится
  его рукой, а не моей.

Четыре оси, и ни одна не выводится из другой
------------------------------------------------------------------------------
1. **ПРИТЯЗАНИЕ ПРИКАЗА** — день, протокол, сумма, доля, ставка, кэш и ОБА
   перечня альтернатив, прочитанные ИЗ КАРТОЧКИ. Контроль: другая карточка даёт
   другие числа и другие перечни.
2. **ПРЕДЪЯВИМОСТЬ СОСТОЯНИЯ** — сколько независимых артефактов дерева несут
   состояние дня приказа и СОГЛАСНЫ ли они. Исходы: согласны · СПОРЯТ (с
   дельтами и провенансом) · дня нет ни в одном · НЕ ИЗМЕРЕНО.
3. **ПРИЧИНА ДОЛИ** — по КАЖДОЙ альтернативе владельца дверь дерева отвечает
   `confirmed` · `refuted` · `no_input`. Плюс ответ на второй вопрос («почему
   не уменьшается»): вердикт дня и его названные причины.
4. **НОСИТЕЛЬ** — называет ли `PORTFOLIO_CIO_AS_IS.md` подтверждённую
   альтернативу СЛОВАМИ ВЛАДЕЛЬЦА, день и долю приказа, род кэша, target cash,
   и объявлен ли спор артефактов, если ось 2 его нашла.

Почему сравнение идёт в ДОЛЛАРАХ, а доля печатается со СВОИМ знаменателем
------------------------------------------------------------------------------
Владелец назвал и сумму ($40,000), и долю (39.7 %). Доля есть ОТНОШЕНИЕ, и у
артефактов знаменатели РАЗНЫЕ: поверхность решения несёт `capital_usd`
(номинальная база книги), кривая — `close_equity` (капитал с кэшем). Сравнивать
доли значило бы выбрать знаменатель за артефакт и приписать ему расхождение,
которого он не делал. Поэтому сходимость судится ПО СУММЕ (она однозначна), а
доля печатается рядом с НАЗВАННЫМ знаменателем.

Чего эта мера НЕ докладывает (назвать слепоту — часть замера)
------------------------------------------------------------------------------
* **ПРАВДУ о том, какая альтернатива ВЕРНА.** Прибор говорит, какие из них
  дерево подтверждает, а какие опровергает; «какой ДОЛЖНА быть доля» — предмет
  №1 ADR-285 (money-path), и прибор только ЧИТАЕТ.
* **СМЫСЛОВОЙ пересказ.** Ось 4 судит, назвал ли носитель альтернативу
  СЛОВАРЁМ ВЛАДЕЛЬЦА. Ответ теми же словами о том же — пройдёт; ответ другими
  словами о том же — НЕ пройдёт, и это НАЗВАННАЯ граница меры, а не её
  правота: владелец задал вопрос с вариантами, и ответ «вне списка» оставляет
  читателя угадывать соответствие.
* **ДЕНЬ ПРИКАЗА у ключа причины.** Ось 4 судит присутствие ключа причины
  (`gain_below_band` и родня) в носителе, а не то, что названо число ИМЕННО
  дня приказа: день и доля судятся отдельными дверьми той же оси.
* **Правоту самих артефактов.** Спор двух носителей состояния прибор НАЗЫВАЕТ
  и не решает: кто из них прав — вопрос к писателю кривой (money-path).
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

#: Дословная строка критерия §50. Сверяется пробой приёмки: без сверки «мерка
#: есть» держалось бы на ИМЕНИ модуля, а имя предмета не называет.
OWNER_CRITERION = "Объяснено текущее состояние Day 65 и причины Aave 39.7%."

#: §-ы ТЗ, из которых предмет собран: §2 (отчёт владельца с числами дня),
#: §5 (вопросы «Aave» и «Cash»), §6 (носитель объяснения).
OWNER_SECTIONS = (2, 5, 6)

ORDER_CARD_REL = (
    "nimbalyst-local/tracker/inbox-task-portfolio-cio-dynamic-capital-alloc.md"
)
#: Поверхность РЕШЕНИЯ: журнал раскладок, по записи на цикл.
SURFACE_REL = "allocation_rationale_history.jsonl"
#: Кривая КАПИТАЛА: дневные бары трека.
CURVE_REL = "equity_curve_daily.json"
#: Реестр адаптеров — отсюда берётся ТИР протокола (ось 3, дверь потолка).
REGISTRY_REL = "adapter_registry.json"
#: Носитель объяснения — назван ВЛАДЕЛЬЦЕМ в §6 ТЗ.
DELIVERABLE_REL = "docs/PORTFOLIO_CIO_AS_IS.md"
#: Канон потолков читается ИЗ ИСХОДНИКА названного дерева, а не ввозом: ввоз
#: отдал бы канон ПРОЦЕССА, и сцена с подменённым каноном была бы зелена по
#: построению (класс ADR-1127).
POLICY_SRC_REL = "spa_core/risk/policy.py"

#: Токен, которым носитель ОБЪЯВЛЯЕТ спор артефактов о дне приказа.
DISPUTE_TOKEN = "СОСТОЯНИЕ ДНЯ ПРИКАЗА ОСПОРЕНО"

#: Полцента: деньги в артефактах не мельче цента, и округление писателя
#: (`round(..., 2)`) не должно рождать фантомного расхождения.
_USD_EPS = 0.005
#: Полпроцентного пункта: доля владельца напечатана с одним знаком после
#: запятой (39.7), поэтому «стои́т на потолке» нельзя требовать точнее.
_PP_EPS = 0.5

_CRITERION_RX = re.compile(
    r"Объяснено текущее состояние Day\s*(?P<label>\d+)\s*и причины\s+"
    r"(?P<proto>[^\d\n]+?)\s*(?P<share>\d+(?:[.,]\d+)?)\s*%"
)
_REPORT_RX = re.compile(
    r"SPA Daily Report\s*[—–-]\s*Day\s*(?P<label>\d+)\s*\((?P<day>\d{4}-\d{2}-\d{2})\)"
)
_PORTFOLIO_RX = re.compile(r"^Portfolio:\s*\$(?P<usd>[\d,]+(?:\.\d+)?)\s*$",
                           re.MULTILINE)
_POSITION_RX = re.compile(
    r"^(?P<label>[A-Za-z][A-Za-z0-9 ._()/+-]*?):\s*\$(?P<usd>[\d,]+(?:\.\d+)?)\s*"
    r"\((?P<share>\d+(?:\.\d+)?)%\)\s*[—–-]\s*(?P<apy>\d+(?:\.\d+)?)%\s*APY\s*$",
    re.MULTILINE)
_CASH_RX = re.compile(
    r"^Cash:\s*\$(?P<usd>[\d,]+(?:\.\d+)?)\s*\((?P<share>\d+(?:\.\d+)?)%\)\s*$",
    re.MULTILINE)
#: Перечень владельца: строка-открыватель «Является ли …:», затем пункты, и
#: последний из них кончается вопросительным знаком.
_ENUM_OPENER_RX = re.compile(r"^Является ли[^\n]*:\s*$", re.MULTILINE)
_Q_WHO_RX = re.compile(r"Кто и когда принял решение о размере\s*\$?([\d,]+)")
_Q_SHRINK_RX = re.compile(
    r"Почему при падении APY до\s*(?P<apy>\d+(?:\.\d+)?)%\s*позиция не уменьшается")
_Q_TARGET_CASH_RX = re.compile(r"Какой target cash allocation установлен системой")

#: Ключи причин отказа, которыми писатель раскладки подписывает вердикт дня.
#: Перечень НЕ объявляется здесь: он читается из самой записи дня (`reasons`),
#: а здесь живёт только разбор ключа «ключ:значение».
_REASON_KEY_RX = re.compile(r"^(?P<key>[a-z_]+)")


class Unmeasured(RuntimeError):
    """Прибор не смог ИЗМЕРИТЬ. Отдельный исход, а не ноль и не успех (инв. #17)."""


def _default_repo_root() -> str:
    return str(Path(__file__).resolve().parents[2])


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _usd(raw) -> float:
    return float(str(raw).replace(",", "").replace("$", ""))


def _norm(text) -> str:
    """Нормализация ярлыка протокола: регистр, пробелы и подчёркивания стираются.

    `Aave V3` ↔ `aave_v3` — один протокол, названный языком отчёта и языком
    артефакта. Без нормализации притязание владельца не нашлось бы ни в одном
    артефакте, и мера ответила бы «не измерено» о верном состоянии.
    """
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


# ── Ось 1: ПРИТЯЗАНИЕ ПРИКАЗА ────────────────────────────────────────────────

def _enumerations(card_text: str) -> list:
    """Перечни вариантов ответа — ИЗ КАРТОЧКИ, в порядке появления.

    Пункт — строка, кончающаяся `;` либо `?`; перечень кончается первым
    пунктом с `?`. Перечень, набранный прибором литералом, был бы шкалой
    автора прибора, а не владельца.
    """
    lines = (card_text or "").split("\n")
    starts = [i for i, line in enumerate(lines)
              if _ENUM_OPENER_RX.match(line)]
    out = []
    for start in starts:
        items = []
        for line in lines[start + 1:]:
            item = line.strip()
            if not item:
                break
            if item.endswith(";"):
                items.append(item[:-1].strip())
                continue
            if item.endswith("?"):
                items.append(item[:-1].strip())
                break
            break
        if items:
            out.append(items)
    return out


def order_claim(card_text: str) -> dict:
    """Числа и перечни — из СЛОВ ВЛАДЕЛЬЦА, а не из литералов прибора.

    Нет хотя бы одного ⇒ `unmeasured` с названной причиной. Отдельно сверяется
    НОМЕР ДНЯ: критерий §50 говорит о `Day N`, отчёт в карточке — о `Day M`, и
    если они разошлись, прибор отвечал бы о другом дне, молча.
    """
    text = card_text or ""
    axis: dict = {"axis": "притязание приказа"}
    crit = _CRITERION_RX.search(text)
    if not crit:
        axis.update(state="unmeasured",
                    reason=("в карточке нет строки критерия §50 «Объяснено "
                            "текущее состояние Day N и причины <протокол> X%» "
                            "— предмет меры взять неоткуда"))
        return axis
    report = _REPORT_RX.search(text)
    if not report:
        axis.update(state="unmeasured",
                    reason=("в карточке нет строки «SPA Daily Report — Day N "
                            "(ГГГГ-ММ-ДД)» — дату дня приказа взять неоткуда"))
        return axis
    if report.group("label") != crit.group("label"):
        axis.update(state="unmeasured",
                    reason=("критерий §50 говорит о Day " + crit.group("label")
                            + ", а отчёт в карточке — о Day "
                            + report.group("label")
                            + ": о каком дне спрашивают, неизвестно"))
        return axis

    want_share = float(crit.group("share").replace(",", "."))
    want_proto = _norm(crit.group("proto"))
    # Критерий владельца называет протокол КОРОТКО («Aave»), а его же отчёт —
    # полным ярлыком («Aave V3»). Поэтому ярлык отчёта обязан НАЧИНАТЬСЯ с
    # имени из критерия, а различителем служит ДОЛЯ: она в критерии и в отчёте
    # одна и та же, и совпадение по обоим признакам сразу не оставляет выбора.
    # Требовать РАВЕНСТВА ярлыков значило бы ответить «не измерено» о верном
    # состоянии; брать один префикс без доли — спутать две позиции.
    matched_positions = [
        m for m in _POSITION_RX.finditer(text)
        if _norm(m.group("label")).startswith(want_proto)
        and abs(float(m.group("share")) - want_share) <= 1e-9
    ]
    if len(matched_positions) > 1:
        axis.update(state="unmeasured",
                    reason=("в отчёте владельца " + str(len(matched_positions))
                            + " позиций с именем «" + crit.group("proto").strip()
                            + "» и долей " + crit.group("share")
                            + " % — о какой спрашивает критерий, неизвестно"))
        return axis
    position = matched_positions[0] if matched_positions else None
    if position is None:
        axis.update(state="unmeasured",
                    reason=("в отчёте владельца нет строки позиции «"
                            + crit.group("proto").strip() + ": $X ("
                            + crit.group("share")
                            + "%) — Y% APY»: сумма и ставка доли, о которой "
                              "спрашивает критерий, взяты неоткуда"))
        return axis

    portfolio = _PORTFOLIO_RX.search(text)
    cash = _CASH_RX.search(text)
    if not portfolio or not cash:
        axis.update(state="unmeasured",
                    reason=("в отчёте владельца нет строки «Portfolio: $X» "
                            "либо «Cash: $Y (Z%)» — состояние дня приказа "
                            "описано не полностью"))
        return axis

    enums = _enumerations(text)
    if len(enums) < 2:
        axis.update(state="unmeasured",
                    reason=("перечней вариантов «Является ли …:» в карточке "
                            + str(len(enums)) + ", а владелец задал два (доля "
                            "и кэш) — шкалу ответа взять неоткуда"))
        return axis

    q_who = _Q_WHO_RX.search(text)
    q_shrink = _Q_SHRINK_RX.search(text)
    q_cash = _Q_TARGET_CASH_RX.search(text)
    missing = [name for name, found in (
        ("«Кто и когда принял решение о размере $X?»", q_who),
        ("«Почему при падении APY до X% позиция не уменьшается?»", q_shrink),
        ("«Какой target cash allocation установлен системой?»", q_cash),
    ) if not found]
    if missing:
        axis.update(state="unmeasured",
                    reason=("вопросов владельца нет в карточке: "
                            + " · ".join(missing)
                            + " — перечень спрашиваемого неполон"))
        return axis

    axis.update(
        state="measured",
        day=report.group("day"), day_label="Day " + crit.group("label"),
        protocol_label=position.group("label").strip(),
        protocol_key=want_proto,
        # Ключ, которым протокол зовут АРТЕФАКТЫ, берётся из ПОЛНОГО ярлыка
        # отчёта владельца («Aave V3» → `aavev3` = `aave_v3`), а не из короткого
        # имени критерия («Aave»): короткое имя есть ПРЕФИКС и совпало бы ещё с
        # `aave_arbitrum`, `aave_v3_base` и прочими — и мера приписала бы
        # притязанию чужую позицию. Префикс нужен РОВНО один раз: чтобы найти
        # строку отчёта, и там его различает доля.
        artifact_key=_norm(position.group("label")),
        share_pct=want_share,
        usd=_usd(position.group("usd")),
        apy_pct=float(position.group("apy")),
        portfolio_usd=_usd(portfolio.group("usd")),
        cash_usd=_usd(cash.group("usd")),
        cash_share_pct=float(cash.group("share")),
        share_alternatives=list(enums[0]),
        cash_alternatives=list(enums[1]),
        questions={"who_and_when": q_who.group(0),
                   "why_not_shrink": q_shrink.group(0),
                   "target_cash": q_cash.group(0)},
        shrink_apy_pct=float(q_shrink.group("apy")),
    )
    return axis


# ── Ось 2: ПРЕДЪЯВИМОСТЬ СОСТОЯНИЯ ───────────────────────────────────────────

def _surface_records(ddir: Path) -> list:
    path = ddir / SURFACE_REL
    try:
        raw = _read_text(path)
    except FileNotFoundError:
        raise Unmeasured("поверхности решения нет: " + str(path)
                         + " — состояние дня приказа предъявить нечем, и это "
                           "НЕ «решений не было»") from None
    except OSError as exc:
        raise Unmeasured("поверхность решения не прочитана: " + str(path)
                         + ": " + str(exc)) from None
    rows = []
    for line in raw.split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _curve_bars(ddir: Path) -> list:
    path = ddir / CURVE_REL
    try:
        doc = json.loads(_read_text(path))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return []
    daily = doc.get("daily") if isinstance(doc, dict) else doc
    return [bar for bar in (daily or []) if isinstance(bar, dict)]


def _carrier_cell(name: str, positions: dict, denominator, denominator_name,
                  claim: dict, provenance) -> dict:
    """Что ОДИН носитель говорит о дне приказа — и сходится ли это с притязанием.

    Сходимость судится ПО СУММЕ: доля есть отношение, и знаменатель у носителей
    РАЗНЫЙ (`capital_usd` против `close_equity`). Доля печатается рядом с
    НАЗВАННЫМ знаменателем — без имени знаменателя она была бы числом ни о чём.
    """
    key = None
    for raw in positions:
        if _norm(raw) == claim["artifact_key"]:
            key = raw
            break
    usd = None if key is None else float(positions.get(key) or 0.0)
    total = sum(float(v or 0.0) for v in positions.values())
    denom = float(denominator or 0.0)
    share = None if not denom or usd is None else round(100.0 * usd / denom, 4)
    cash = None if not denom else round(denom - total, 2)
    cell = {"carrier": name, "protocol_key_in_artifact": key,
            "usd": usd, "positions": len(positions),
            "denominator": denom, "denominator_name": denominator_name,
            "share_pct": share, "cash_usd": cash, "provenance": provenance}
    if usd is None:
        cell.update(state="contradicts",
                    reason=("протокола «" + claim["protocol_label"]
                            + "» в состоянии дня у этого носителя НЕТ вовсе"))
        return cell
    delta = usd - claim["usd"]
    cell["usd_delta"] = round(delta, 2)
    if abs(delta) <= _USD_EPS:
        cell["state"] = "matched"
    else:
        cell.update(state="contradicts",
                    reason=("носитель даёт $" + format(usd, ",.2f")
                            + " против $" + format(claim["usd"], ",.2f")
                            + " притязания (дельта $" + format(delta, ",.2f")
                            + ")"))
    return cell


def state_presentability(claim: dict, surface_rows: list, bars: list) -> dict:
    """Сколько независимых артефактов несут день приказа и согласны ли они.

    Четыре исхода различимы (инв. #17): согласны · СПОРЯТ · дня нет ни в одном
    носителе · НЕ ИЗМЕРЕНО (притязания нет — спрашивать нечего).
    """
    axis: dict = {"axis": "предъявимость состояния"}
    if claim.get("state") != "measured":
        axis.update(state="unmeasured",
                    reason="притязание приказа не прочитано — сверять нечем")
        return axis

    day = claim["day"]
    cells = []
    same_day = [r for r in surface_rows if str(r.get("cycle_date")) == day]
    if same_day:
        same_day.sort(key=lambda r: str(r.get("generated_at") or ""))
        record = same_day[-1]
        cells.append(_carrier_cell(
            "поверхность решения (" + SURFACE_REL + ")",
            dict(record.get("current_positions") or {}),
            record.get("capital_usd"), "capital_usd", claim,
            str(record.get("schema") or "—")))
        axis["day_record"] = {
            "verdict": record.get("verdict"),
            "reasons": list(record.get("reasons") or []),
            "target_positions": dict(record.get("target_positions") or {}),
            "gain_pp": record.get("gain_pp"),
            "required_gain_pp": record.get("required_gain_pp"),
            "payback_days": record.get("payback_days"),
            "generated_at": record.get("generated_at"),
        }
    bar = next((b for b in bars if str(b.get("date")) == day), None)
    if bar is not None:
        cells.append(_carrier_cell(
            "кривая капитала (" + CURVE_REL + ")",
            dict(bar.get("positions") or {}),
            bar.get("close_equity") or bar.get("equity"), "close_equity",
            claim, str(bar.get("recovered_from") or bar.get("source") or "—")))

    axis["carriers"] = cells
    if not cells:
        axis.update(state="absent",
                    reason=("дня приказа " + day + " нет ни в поверхности "
                            "решения, ни в кривой капитала — состояние "
                            "предъявить нечем"))
        return axis

    matched = [c for c in cells if c["state"] == "matched"]
    contra = [c for c in cells if c["state"] == "contradicts"]
    if contra and matched:
        axis.update(state="disputed",
                    reason=("носителей состояния " + str(len(cells))
                            + ", и они СПОРЯТ: сходятся с притязанием "
                            + str(len(matched)) + ", противоречат "
                            + str(len(contra)) + " — "
                            + " · ".join(c["carrier"] + ": " + str(c["reason"])
                                         + ", провенанс " + str(c["provenance"])
                                         for c in contra)))
        return axis
    if contra:
        axis.update(state="disputed",
                    reason=("ни один из " + str(len(cells)) + " носителей не "
                            "сходится с притязанием: "
                            + " · ".join(c["carrier"] + ": " + str(c["reason"])
                                         for c in contra)))
        return axis
    axis.update(state="agree",
                reason=("носителей состояния " + str(len(cells))
                        + ", все сходятся с притязанием по сумме"))
    return axis


# ── Ось 3: ПРИЧИНА ДОЛИ ──────────────────────────────────────────────────────

def concentration_caps_from_source(root: Path) -> dict:
    """Потолки концентрации — РАЗБОРОМ ИСХОДНИКА названного дерева, не ввозом.

    Ввоз отдал бы канон ПРОЦЕССА: сцена с подменённым исходником была бы
    зелена по построению, и мера отвечала бы о дереве, которого не видела
    (класс ADR-1127). Не разобралось ⇒ пусто, и дверь потолка скажет
    `no_input`, а не выдумает число.
    """
    path = root / POLICY_SRC_REL
    try:
        tree = ast.parse(_read_text(path))
    except (OSError, SyntaxError, ValueError) as exc:
        return {"state": "unmeasured", "source": str(path), "reason": str(exc),
                "caps": {}}
    caps = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.AnnAssign) or node.value is None:
            continue
        target = node.target
        if not isinstance(target, ast.Name):
            continue
        match = re.fullmatch(r"max_concentration_(t[0-9])", target.id)
        if not match:
            continue
        try:
            value = ast.literal_eval(node.value)
        except (ValueError, SyntaxError):
            continue
        if isinstance(value, (int, float)):
            caps[match.group(1).upper()] = round(100.0 * float(value), 4)
    return {"state": "measured" if caps else "unmeasured",
            "source": str(path), "caps": caps,
            "reason": None if caps else
            "в исходнике не нашлось ни одного `max_concentration_tN`"}


def _tier_of(registry: object, protocol_key: str):
    adapters = registry.get("adapters") if isinstance(registry, dict) else None
    if not isinstance(adapters, dict):
        adapters = registry if isinstance(registry, dict) else {}
    for raw, meta in adapters.items():
        if _norm(raw) != protocol_key:
            continue
        tier = meta.get("tier") if isinstance(meta, dict) else meta
        if tier in (1, "1", "T1"):
            return "T1"
        if tier in (2, "2", "T2"):
            return "T2"
        if tier in (3, "3", "T3"):
            return "T3"
        return None
    return None


def _hardcoded_amount(root: Path, claim: dict) -> dict:
    """Связана ли сумма притязания с ИМЕНЕМ протокола в ОДНОМ выражении кода.

    Первая редакция этой двери судила МОДУЛЬ («литерал суммы и имя протокола в
    одном файле») и ОТВЕТИЛА НЕВЕРНО на живом дереве: `40000` нашлось в пяти
    модулях аналитики, называющих `aave` где-то рядом, и дверь объявила
    «hardcoded allocation» ПОДТВЕРЖДЁННОЙ. Совпадение по файлу не есть связь:
    литерал может быть чужим порогом, примером или суммой другого протокола.

    Поэтому связь требуется СИНТАКСИЧЕСКАЯ, и форм её ровно две:

    * пара словаря — ключ-константа, нормализующаяся в имя протокола, и
      значение, равное сумме (`{"aave_v3": 40000.0}`);
    * присваивание цели, чьё ИМЯ называет протокол (`AAVE_V3_TARGET = 40000`).

    И даже СИНТАКСИЧЕСКОЙ связи НЕ ДОСТАТОЧНО, чтобы сказать «да» — это второй
    замер той же двери на живом дереве. Найденные связи оказались СЦЕНАРНЫМИ
    ФИКСТУРАМИ: `spa_core/paper_trading/pre_cutover_gate.py:293` — это
    `target = {"aave_v3": 40_000.0, "morpho_blue": 20_000.0}` внутри проверки
    готовности, то есть вход ПРИМЕРА, а не размер живой книги. Ведёт ли связь к
    раскладке дня, одной дверью не видно, и «да» здесь было бы ложной находкой.

    Поэтому дверь РАЗЛИЧАЕТ в одну сторону и ОТКАЗЫВАЕТ в другую:

    * связи нет ни одной ⇒ `refuted` — суммы литералом в коде нет, и это
      ответ на вопрос владельца;
    * связь есть ⇒ `no_input` с НАПЕЧАТАННЫМИ местами: сказать «захардкожено»
      нечем, пока не измерено, доходит ли литерал до раскладки (один хоп
      этой двери такого не видит);
    * каталога кода нет ⇒ `no_input` (это не «не захардкожено»).
    """
    want = claim["usd"]
    key = claim["artifact_key"]
    hits = []
    pkg = root / "spa_core"
    if not pkg.is_dir():
        return {"state": "no_input",
                "reason": "каталога spa_core/ в названном дереве нет"}

    def is_amount(node) -> bool:
        return (isinstance(node, ast.Constant)
                and isinstance(node.value, (int, float))
                and not isinstance(node.value, bool)
                and abs(float(node.value) - want) <= _USD_EPS)

    for path in sorted(pkg.rglob("*.py")):
        try:
            text = _read_text(path)
        except OSError:
            continue
        if key not in _norm(text):
            continue
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                for dict_key, dict_value in zip(node.keys, node.values):
                    if not isinstance(dict_key, ast.Constant):
                        continue
                    if _norm(dict_key.value) != key:
                        continue
                    if is_amount(dict_value):
                        hits.append(str(path.relative_to(root)) + ":"
                                    + str(node.lineno) + " (пара словаря)")
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) \
                    else [node.target]
                names = [t.id for t in targets if isinstance(t, ast.Name)]
                if not any(key in _norm(name) for name in names):
                    continue
                if node.value is not None and is_amount(node.value):
                    hits.append(str(path.relative_to(root)) + ":"
                                + str(node.lineno) + " (присваивание "
                                + ", ".join(names) + ")")
        if len(hits) >= 5:
            break
    if hits:
        return {"state": "no_input",
                "reason": ("синтаксическая связь «имя протокола ↔ $"
                           + format(want, ",.0f") + "» в дереве ЕСТЬ ("
                           + str(len(hits)) + " мест(а): " + ", ".join(hits)
                           + "), но доходит ли литерал до РАСКЛАДКИ дня, эта "
                             "дверь не видит — один хоп; «захардкожено» "
                             "сказать нечем")}
    return {"state": "refuted",
            "reason": ("ни одной синтаксической связи «имя протокола ↔ $"
                       + format(want, ",.0f") + "» в spa_core/ нет: ни пары "
                         "словаря, ни присваивания протоколу")}


def share_cause(claim: dict, surface_rows: list, bars: list, caps: dict,
                registry: object, root: Path) -> dict:
    """По КАЖДОЙ альтернативе владельца — `confirmed` · `refuted` · `no_input`.

    Состояние оси: `determinate`, если дерево подтверждает хотя бы одну
    альтернативу; `indeterminate`, если ни одной. «Ровно одна» требованием НЕ
    является намеренно: «maximum allocation» и «Tier allocation» у нас
    подтверждаются ОДНИМ И ТЕМ ЖЕ фактом (потолок T1 ЕСТЬ тирный и ЕСТЬ
    максимум), и правило «ровно одна» объявило бы определённую причину
    неопределённой.
    """
    axis: dict = {"axis": "причина доли"}
    if claim.get("state") != "measured":
        axis.update(state="unmeasured",
                    reason="притязание приказа не прочитано — спрашивать нечего")
        return axis

    day = claim["day"]
    upto = sorted((r for r in surface_rows
                   if str(r.get("cycle_date") or "") and
                   str(r.get("cycle_date")) <= day),
                  key=lambda r: (str(r.get("cycle_date")),
                                 str(r.get("generated_at") or "")))
    day_rows = [r for r in upto if str(r.get("cycle_date")) == day]
    if not day_rows:
        axis.update(state="unmeasured",
                    reason=("записи поверхности решения за день приказа " + day
                            + " нет — причину доли спрашивать не у чего"))
        return axis
    record = day_rows[-1]

    def amount(row, bucket="current_positions"):
        for raw, value in (row.get(bucket) or {}).items():
            if _norm(raw) == claim["artifact_key"]:
                return float(value or 0.0)
        return None

    doors = {}

    tier = _tier_of(registry, claim["artifact_key"])
    cap = (caps.get("caps") or {}).get(tier) if tier else None
    if cap is None:
        doors["cap"] = {"state": "no_input",
                        "reason": ("тир протокола или его потолок не прочитаны "
                                   "(тир " + str(tier) + ", канон "
                                   + str(caps.get("state")) + ")")}
    elif claim["share_pct"] >= cap - _PP_EPS:
        doors["cap"] = {"state": "confirmed",
                        "reason": ("доля " + format(claim["share_pct"], ".4g")
                                   + " % стои́т на потолке " + str(tier) + " "
                                   + format(cap, ".4g") + " % (канон "
                                   + str(caps.get("source")) + ")")}
    else:
        doors["cap"] = {"state": "refuted",
                        "reason": ("доля " + format(claim["share_pct"], ".4g")
                                   + " % ниже потолка " + str(tier) + " "
                                   + format(cap, ".4g") + " % на "
                                   + format(cap - claim["share_pct"], ".4g")
                                   + " пп")}

    doors["hardcoded"] = _hardcoded_amount(root, claim)

    first = next((r for r in upto if amount(r) is not None), None)
    first_usd = None if first is None else amount(first)
    if first_usd is None:
        doors["initial"] = {"state": "no_input",
                            "reason": ("протокола нет ни в одной записи "
                                       "поверхности решения до дня приказа")}
    elif abs(first_usd - claim["usd"]) <= _USD_EPS:
        doors["initial"] = {"state": "confirmed",
                            "reason": ("первая запись ("
                                       + str(first.get("cycle_date"))
                                       + ") несёт ту же сумму $"
                                       + format(first_usd, ",.0f"))}
    else:
        doors["initial"] = {"state": "refuted",
                            "reason": ("первая запись ("
                                       + str(first.get("cycle_date"))
                                       + ") несёт $" + format(first_usd, ",.0f")
                                       + ", а не $" + format(claim["usd"], ",.0f"))}

    series = [(str(r.get("cycle_date")), amount(r)) for r in upto]
    seen = [v for _, v in series if v is not None]
    changes = sum(1 for a, b in zip(seen, seen[1:]) if abs(a - b) > _USD_EPS)
    if not seen:
        doors["historical"] = {"state": "no_input",
                               "reason": "суммы протокола нет ни в одной записи"}
    elif changes == 0:
        doors["historical"] = {"state": "confirmed",
                               "reason": ("сумма не менялась ни разу в "
                                          + str(len(seen)) + " записях до дня "
                                            "приказа включительно")}
    else:
        doors["historical"] = {"state": "refuted",
                               "reason": ("сумма менялась " + str(changes)
                                          + " раз(а) в " + str(len(seen))
                                          + " записях до дня приказа — "
                                            "пересматривали")}

    target_usd = amount(record, "target_positions")
    if target_usd is None:
        doors["target"] = {"state": "no_input",
                           "reason": ("в записи дня нет цели по этому "
                                      "протоколу (`target_positions`)")}
    elif abs(target_usd - claim["usd"]) <= _USD_EPS:
        doors["target"] = {"state": "confirmed",
                           "reason": ("цель дня равна доле притязания: $"
                                      + format(target_usd, ",.0f"))}
    else:
        doors["target"] = {"state": "refuted",
                           "reason": ("цель дня — $" + format(target_usd, ",.0f")
                                      + ", а держится $"
                                      + format(claim["usd"], ",.0f")
                                      + ": разложку спрашивали, она была ДРУГОЙ")}
    doors["optimizer"] = dict(doors["target"])
    doors["optimizer"]["reason"] = ("тот же вход, что у цели: оптимизатор дня "
                                    "отвечает `target_positions` — "
                                    + str(doors["target"]["reason"]))

    named = {k: v for k, v in doors.items() if v["state"] != "no_input"}
    all_refuted = bool(named) and all(v["state"] == "refuted"
                                      for v in named.values())
    doors["other"] = {
        "state": "confirmed" if all_refuted else
                 ("refuted" if any(v["state"] == "confirmed"
                                   for v in doors.values()) else "no_input"),
        "reason": ("все названные альтернативы владельца опровергнуты — доля "
                   "«чем-то другим» и есть остаток"
                   if all_refuted else
                   "остаток не нужен: подтверждена названная альтернатива"
                   if any(v["state"] == "confirmed" for v in doors.values())
                   else "сказать нечем: ни одна альтернатива не разрешилась")}

    #: Альтернатива владельца ↔ дверь дерева. Соответствие объявлено ЗДЕСЬ и
    #: ключуется первым словом пункта владельца: перечень читается из карточки,
    #: а узнаётся по его собственному слову.
    mapping = {"hardcoded": "hardcoded", "tier": "cap", "initial": "initial",
               "maximum": "cap", "target": "target", "historical": "historical",
               "результатом": "optimizer", "optimizer": "optimizer",
               "чем-то": "other", "другим": "other"}
    alternatives = []
    unmapped = []
    for item in claim["share_alternatives"]:
        head = re.split(r"[\s,]+", item.strip().lower())[0]
        door_key = mapping.get(head)
        if door_key is None:
            unmapped.append(item)
            alternatives.append({"alternative": item, "state": "no_input",
                                 "reason": ("дверь дерева для этой "
                                            "альтернативы не объявлена")})
            continue
        door = doors[door_key]
        alternatives.append({"alternative": item, "door": door_key,
                             "state": door["state"], "reason": door["reason"]})

    confirmed = [a for a in alternatives if a["state"] == "confirmed"]
    axis["alternatives"] = alternatives
    axis["unmapped"] = unmapped
    axis["confirmed"] = [a["alternative"] for a in confirmed]

    verdict = record.get("verdict")
    reasons = list(record.get("reasons") or [])
    axis["why_not_shrink"] = {
        "state": "answered" if verdict and reasons else "unanswered",
        "verdict": verdict, "reasons": reasons,
        "reason_keys": sorted({m.group("key") for m in
                               (_REASON_KEY_RX.match(str(r)) for r in reasons)
                               if m}),
        "gain_pp": record.get("gain_pp"),
        "required_gain_pp": record.get("required_gain_pp"),
    }

    if unmapped:
        axis.update(state="unmeasured",
                    reason=("альтернатив владельца без двери дерева "
                            + str(len(unmapped)) + ": " + ", ".join(unmapped)
                            + " — молчать о них нельзя, иначе «не измерено» "
                              "стало бы «опровергнуто»"))
        return axis
    if not confirmed:
        axis.update(state="indeterminate",
                    reason=("дерево не подтверждает ни одной альтернативы "
                            "владельца: "
                            + " · ".join(a["alternative"] + " — " + a["state"]
                                         for a in alternatives)))
        return axis
    axis.update(state="determinate",
                reason=("дерево подтверждает " + str(len(confirmed))
                        + " из " + str(len(alternatives))
                        + " альтернатив владельца: "
                        + " · ".join(a["alternative"] + " (" + str(a["reason"])
                                     + ")" for a in confirmed)))
    return axis


# ── Ось 4: НОСИТЕЛЬ ──────────────────────────────────────────────────────────

def deliverable_axis(root: Path, claim: dict, cause: dict, state: dict) -> dict:
    """Называет ли носитель §6 то, о чём спрашивает владелец.

    Носитель назван ВЛАДЕЛЬЦЕМ (§6 ТЗ), а не выбран прибором. Судится
    присутствие ответа СЛОВАРЁМ ВЛАДЕЛЬЦА; пересказ другими словами эта мера
    не признаёт и говорит об этом вслух (см. докстринг модуля).
    """
    axis: dict = {"axis": "носитель"}
    path = root / DELIVERABLE_REL
    try:
        text = _read_text(path)
    except FileNotFoundError:
        axis.update(state="unmeasured",
                    reason=("носителя §6 нет в дереве замера: " + str(path)
                            + " — объяснение искать негде"))
        return axis
    except OSError as exc:
        axis.update(state="unmeasured",
                    reason="носитель §6 не прочитан: " + str(exc))
        return axis
    if claim.get("state") != "measured":
        axis.update(state="unmeasured",
                    reason="притязание приказа не прочитано — спрашивать нечего")
        return axis

    low = text.lower()
    norm = _norm(text)
    items = {}

    # День приказа носитель вправе назвать и по ISO (`2026-08-13`), и короткой
    # формой того же дня (`13.08`) — это одна и та же дата, записанная языком
    # документа. Обе формы ВЫВОДЯТСЯ из притязания, а не набраны литералом:
    # литерал ответил бы о дне автора меры, а не о дне приказа.
    year, month, day_of_month = claim["day"].split("-")
    items["день приказа назван"] = (
        claim["day"] in text or (day_of_month + "." + month) in text)
    items["доля притязания названа"] = (
        format(claim["share_pct"], ".4g") in text
        or format(claim["share_pct"], ".1f") in text)

    confirmed = cause.get("confirmed") or []
    if cause.get("state") == "unmeasured":
        items["подтверждённая альтернатива названа словарём владельца"] = None
    elif not confirmed:
        items["подтверждённая альтернатива названа словарём владельца"] = None
    else:
        items["подтверждённая альтернатива названа словарём владельца"] = any(
            _norm(alt.split(",")[0]) in norm for alt in confirmed)

    keys = (cause.get("why_not_shrink") or {}).get("reason_keys") or []
    items["механизм отказа дня назван"] = (
        any(key in low for key in keys) if keys else None)

    items["род кэша назван словарём владельца"] = any(
        _norm(alt) in norm for alt in claim["cash_alternatives"])
    items["target cash назван"] = bool(
        re.search(r"target\s+cash", low) or "целевой кэш" in low
        or "целевого кэша" in low)

    if state.get("state") == "disputed":
        items["спор носителей состояния объявлен"] = DISPUTE_TOKEN in text

    axis["items"] = items
    missing = [name for name, ok in items.items() if ok is False]
    unknown = [name for name, ok in items.items() if ok is None]
    axis["missing"] = missing
    axis["unknown"] = unknown
    if unknown:
        axis.update(state="unmeasured",
                    reason=("о " + str(len(unknown)) + " пункт(ах) носителя "
                            "сказать нечем, потому что их шкала не разрешилась "
                            "осью 3: " + ", ".join(unknown)))
        return axis
    if missing:
        axis.update(state="incomplete",
                    reason=("носитель §6 не называет: " + " · ".join(missing)))
        return axis
    axis.update(state="complete",
                reason=("носитель §6 называет все " + str(len(items))
                        + " пунктов владельца"))
    return axis


# ── Сборка ───────────────────────────────────────────────────────────────────

def census(repo_root: "str | None" = None, *,
           data_dir: "str | None" = None) -> dict:
    """Вердикт о критерии §50 по четырём осям. Три исхода различимы (инв. #17)."""
    root = Path(repo_root or _default_repo_root())
    if not root.is_dir():
        raise Unmeasured("НАЗВАННОЕ дерево не читается: " + str(root)
                         + " — молчаливый возврат к своему ответил бы о ДРУГОМ "
                           "дереве")
    ddir = Path(data_dir) if data_dir else root / "data"

    card = root / ORDER_CARD_REL
    if not card.exists():
        raise Unmeasured("карточки приказа нет в дереве замера: " + str(card)
                         + " — притязание владельца и перечни его вариантов "
                           "взять неоткуда")
    claim = order_claim(_read_text(card))

    surface = _surface_records(ddir)
    bars = _curve_bars(ddir)
    try:
        registry = json.loads(_read_text(ddir / REGISTRY_REL))
    except (OSError, ValueError):
        registry = {}
    caps = concentration_caps_from_source(root)

    state = state_presentability(claim, surface, bars)
    cause = share_cause(claim, surface, bars, caps, registry, root)
    carrier = deliverable_axis(root, claim, cause, state)

    axes = [claim, state, cause, carrier]
    unmeasured = [a["axis"] for a in axes if a["state"] == "unmeasured"]
    if unmeasured:
        verdict = "unmeasured"
    elif cause["state"] == "determinate" and carrier["state"] == "complete":
        verdict = "explained"
    else:
        verdict = "not_explained"

    return {"repo_root": str(root), "data_dir": str(ddir),
            "criterion": OWNER_CRITERION,
            "owner_sections": list(OWNER_SECTIONS),
            "deliverable": DELIVERABLE_REL,
            "caps": caps,
            "verdict": verdict, "axes": axes, "unmeasured": unmeasured}


def verdict_code(report: dict) -> int:
    """Код вердикта ОТЧЁТА. Дверь здесь, а не в ``main()``, намеренно.

    Живи шкала внутри ``main()`` — она была бы достижима только подпроцессом, и
    проба приёмки обязана была бы либо разбирать печатный вывод (он отвечает
    одинаково и на верный замер, и на сломанный прибор — ADR-333), либо держать
    ВТОРУЮ копию шкалы (ADR-220).

    0 — объяснено · 1 — НЕ объяснено · 2 — НЕ ИЗМЕРЕНО (включая незнакомый
    вердикт: молчать о нём нельзя).
    """
    verdict = (report or {}).get("verdict")
    if verdict == "explained":
        return 0
    if verdict == "not_explained":
        return 1
    return 2


def render(report: dict) -> str:
    out = []
    out.append("Состояние дня приказа и причина доли — критерий §50 «"
               + str(report.get("criterion")) + "»")
    out.append("  дерево " + str(report.get("repo_root")) + " · данные "
               + str(report.get("data_dir")))
    for axis in report.get("axes") or []:
        mark = {"measured": "✅", "agree": "✅", "determinate": "✅",
                "complete": "✅", "disputed": "🚨", "absent": "🚨",
                "indeterminate": "🚨", "incomplete": "🚨"}.get(
            str(axis.get("state")), "⚠️ ")
        out.append("  " + mark + " " + str(axis.get("axis")) + ": "
                   + str(axis.get("state")))
        if axis.get("reason"):
            out.append("       " + str(axis.get("reason")))
    out.append("ВЕРДИКТ: " + str(report.get("verdict")))
    if report.get("unmeasured"):
        out.append("  НЕ ИЗМЕРЕНО по осям: "
                   + ", ".join(report.get("unmeasured")))
    out.append("ADVISORY: прибор только ЧИТАЕТ — ни RiskPolicy, ни стоп-кран, "
               "ни аллокатор, ни живой трек, ни landing/, ни карточки им не "
               "трогаются")
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__ and __doc__.split("\n")[0])
    parser.add_argument("--repo-root", default=None,
                        help="дерево замера; умолчание ПЕЧАТАЕТСЯ")
    parser.add_argument("--data-dir", default=None,
                        help="каталог данных; из worktree живого data/ нет по "
                             "построению")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = args.repo_root
    if root is None:
        root = _default_repo_root()
        print("[дерево НЕ НАЗВАНО] умолчание: " + str(root), file=sys.stderr)

    try:
        report = census(root, data_dir=args.data_dir)
    except Unmeasured as exc:
        print("НЕ ИЗМЕРЕНО: " + str(exc), file=sys.stderr)
        return 2

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str)
          if args.json else render(report))
    # Шкала ОДНА и живёт в `verdict_code`: своя копия здесь означала бы, что
    # печатный вывод и код возврата могут разойтись молча.
    return verdict_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
