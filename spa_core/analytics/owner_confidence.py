#!/usr/bin/env python3
"""owner_confidence.py — ПРОИЗВОДИТЕЛЬ пункта §34 ТЗ «Portfolio CIO»: ``Confidence``.

Зачем модуль существует
=======================
ТЗ «Portfolio CIO», §34 «Daily Report», перечисляет тринадцать пунктов утреннего
отчёта. Владелец просит в них строку ``Confidence: HIGH``. Прибор §34
(``spa_core/analytics/daily_report_census.py``) про этот пункт отвечал
``absent`` — и отвечал ВЕРНО: «уровня уверенности нет; ближайшее —
``gates.target_fully_evidenced`` и ``apy_unevidenced`` (все ли ставки цели
доказаны), но слово ``Confidence`` и его шкалу никто не производит».

Так и было: ДА/НЕТ про входы — не уверенность и не её шкала. Этот модуль
производит слово, называя ПОВОДЫ, из которых оно собрано, и шкалу, по которой
собрано. Карточка предмета — ``inbox-dva-punkta-otcheta-cio-nikto-ne-schitaet``,
заказ G1131 п. 3.

Чего модуль НЕ делает
=====================
Он **ADVISORY и только ЧИТАЕТ**: ни одной позиции не двигает, ни одного порога
RiskPolicy не называет своим, в ``data/`` не пишет, запись решения не правит —
её пишет денежный путь (предмет №1 ADR-285). Он не является второй RiskPolicy и
не гейтит ничего.

Своих чисел у него нет ни одного: все поводы читаются из долей, которые запись
решения УЖЕ несёт (:data:`CONFIDENCE_GROUNDS` — ключ каждого названного повода).
Третьего места для чисел он не создаёт (``.claude/rules/site-numbers.md``).

Почему поводы именно эти
========================
Взяты те и только те, которые (а) ИЗМЕРИМЫ из записи решения и (б) говорят о
ДОВЕРИИ к сегодняшнему выводу, а не о самом выводе. Гейты экономики
(``gain_above_band``, ``payback_within_horizon``) сюда НЕ входят намеренно:
``KEEP`` из-за выгоды ниже полосы — это уверенный ``KEEP``, и считать его
поводом к низкой уверенности значило бы смешать «какое решение» с «насколько
ему верить».

Поводы НЕ независимы между собой (ground ``target_fully_evidenced`` и ground
``rates_all_evidenced`` смотрят на пересекающиеся населения ставок), и правило
ниже считает ПОВОДЫ, а не независимые события. Это названный выбор, а не оценка
вероятности: совпавшие поводы двигают слово ВНИЗ, то есть в сторону
осторожности.

То, чего модуль не видит, названо ПОИМЁННО (:data:`NOT_MEASURED_SIDES`) — а не
подразумевается нулём (инв. #17). Слово есть ответ о перечисленных поводах, а
не об уверенности целиком, и читатель обязан это видеть.

Правило шкалы — АГЕНТА, и это сказано вслух
===========================================
Владелец своей шкалы не называл: в §34 стои́т пример ``Confidence: HIGH`` и
больше ничего. Карточка предмета прямо предлагает ему заменить правило своим.
Поэтому :data:`CONFIDENCE_SCALE` объявлена ОДНИМ замкнутым перечнем — тот же
порядок и та же причина, что у правила оклика ADR-1173.

Правило монотонно и ошибается в сторону НИЖЕ:

* повод сработал ⇒ слово не может быть выше, чем при несработавшем;
* повод НЕ ИЗМЕРЕН ⇒ ``HIGH`` недостижимо (неизвестный повод не читается как
  чистый);
* ВСЕ поводы не измерены ⇒ ответа НЕТ (``kind == "unmeasured"``), а не ``LOW``:
  «уверенность низкая» и «уверенность не измерена» — разные утверждения о мире
  (инв. #17), и подменить второе первым значило бы напечатать владельцу вывод,
  которого никто не делал.

stdlib only, never raises.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

__all__ = [
    "CONFIDENCE_GROUNDS", "CONFIDENCE_WORDS", "CONFIDENCE_SCALE",
    "NOT_MEASURED_SIDES", "confidence_of_the_day",
]

_MEASURED = "measured"
_UNMEASURED = "unmeasured"

#: Состояние ОДНОГО повода. Три значения, и третье — самостоятельное (инв. #17):
#: «повод чист» · «повод сработал» · «повод НЕ ИЗМЕРЕН».
CLEAN = "clean"
FLAGGED = "flagged"
UNKNOWN = "unknown"

#: Повод → слово владельца. Перечень ЗАМКНУТ: добавление повода есть утверждение
#: «эту сторону доверия запись решения показывает», и сторож требует для него
#: сцену в ОБЕ стороны (чист · сработал) плюс сцену «ключа нет».
CONFIDENCE_GROUNDS: Tuple[Tuple[str, str], ...] = (
    ("target_fully_evidenced", "цель целиком на доказанных ставках"),
    ("rates_all_evidenced", "ставки без доказательства"),
    ("policy_approved", "политика одобрила предложение"),
    ("cost_measured", "стоимость перекладки измерена, а не оценена"),
    ("no_warnings", "предупреждений у записи нет"),
)

#: Слова владельца. Словарь ЗАМКНУТ и взят из §34 ТЗ дословно (``Confidence: HIGH``);
#: читатель носителя (``daily_report_census.ITEM_SPEC['Confidence']['vocabulary']``)
#: сверяет ответ производителя с ЭТИМ перечнем, и слово вне перечня есть НЕ ИЗМЕРЕНО
#: с названной причиной, а не «пункт произведён».
CONFIDENCE_WORDS: Tuple[str, ...] = ("HIGH", "MEDIUM", "LOW")

#: Шкала — ПРАВИЛО АГЕНТА (см. докстринг модуля), объявленное одним перечнем:
#: (слово, сколько поводов сработало минимум, сколько НЕ ИЗМЕРЕНО минимум).
#: Читается СВЕРХУ ВНИЗ, первое подошедшее правило и даёт слово; порядок есть
#: несущая часть объявления, потому что он и выражает монотонность.
CONFIDENCE_SCALE: Tuple[Tuple[str, int, int], ...] = (
    ("LOW", 2, 0),      # сработало два повода и больше — независимо от неизмеренных
    ("MEDIUM", 1, 0),   # сработал ровно один
    ("MEDIUM", 0, 1),   # не сработал ни один, но хоть один НЕ ИЗМЕРЕН
    ("HIGH", 0, 0),     # все поводы измерены и чисты
)

#: Стороны уверенности, которых запись решения НЕ показывает, — названы ПОИМЁННО.
#: Нулём их отсутствие не считается: слово есть ответ о :data:`CONFIDENCE_GROUNDS`,
#: а не об уверенности целиком.
NOT_MEASURED_SIDES: Tuple[str, ...] = (
    "точность прогноза ставки (сбылась ли прошлая цель) — в записи решения её нет",
    "стойкость преимущества — пункт §34 «Expected persistence» без производителя",
    "расхождение фидов между собой по одной ставке — в записи решения его нет",
    "возраст ставок: `apy_as_of` в записи есть, а порога «ставка устарела» владелец "
    "не называл — сравнивать не с чем",
)


def _ground_target_fully_evidenced(record: Dict[str, Any]) -> Tuple[str, str]:
    gates = record.get("gates")
    if not isinstance(gates, dict) or "target_fully_evidenced" not in gates:
        return UNKNOWN, "гейта `target_fully_evidenced` в записи нет"
    value = gates.get("target_fully_evidenced")
    if value is True:
        return CLEAN, "все ставки цели доказаны"
    if value is False:
        return FLAGGED, "не все ставки цели доказаны"
    # Ни True, ни False — это НЕ «нет»: гейт объявлен значением, которого словарь
    # гейтов не предусматривает, и прочитать его как чистый значило бы угадать.
    return UNKNOWN, f"гейт `target_fully_evidenced` не да/нет: {value!r}"


def _ground_rates_all_evidenced(record: Dict[str, Any]) -> Tuple[str, str]:
    unevidenced = record.get("apy_unevidenced")
    if not isinstance(unevidenced, list):
        return UNKNOWN, ("`apy_unevidenced` в записи не перечень: "
                         f"{type(unevidenced).__name__}")
    if not unevidenced:
        return CLEAN, "ставок без доказательства нет"
    return FLAGGED, f"ставок без доказательства {len(unevidenced)}"


def _trim_part(record: Dict[str, Any], part: str) -> Optional[Dict[str, Any]]:
    trim = record.get("admissible_trim")
    inner = trim.get(part) if isinstance(trim, dict) else None
    return inner if isinstance(inner, dict) else None


def _ground_policy_approved(record: Dict[str, Any]) -> Tuple[str, str]:
    policy = _trim_part(record, "policy")
    if policy is None or "approved" not in policy:
        return UNKNOWN, "`admissible_trim.policy.approved` в записи нет"
    value = policy.get("approved")
    if value is True:
        return CLEAN, "политика одобрила урезанное предложение"
    if value is False:
        return FLAGGED, "политика ОТКАЗАЛА предложению"
    return UNKNOWN, f"`policy.approved` не да/нет: {value!r}"


def _ground_cost_measured(record: Dict[str, Any]) -> Tuple[str, str]:
    cost = _trim_part(record, "cost")
    if cost is None or "kind" not in cost:
        return UNKNOWN, "`admissible_trim.cost.kind` в записи нет"
    kind = cost.get("kind")
    if kind == _MEASURED:
        return CLEAN, "стоимость перекладки ИЗМЕРЕНА"
    return FLAGGED, f"стоимость перекладки не измерена, а «{kind}»"


def _ground_no_warnings(record: Dict[str, Any]) -> Tuple[str, str]:
    count = record.get("warnings_count")
    if not isinstance(count, int) or isinstance(count, bool):
        return UNKNOWN, f"`warnings_count` в записи не целое: {count!r}"
    if count == 0:
        # «Измерено и равно нулю» — ОТВЕТ, а не отсутствие ответа (инв. #17).
        return CLEAN, "предупреждений нет (измерено и равно нулю)"
    return FLAGGED, f"предупреждений {count}"


#: Повод → читатель. Таблица ЗАМКНУТА по :data:`CONFIDENCE_GROUNDS`: повод без
#: читателя есть НЕ ИЗМЕРЕНО с названной причиной, а не молчаливо чистый повод.
_READERS: Dict[str, Any] = {
    "target_fully_evidenced": _ground_target_fully_evidenced,
    "rates_all_evidenced": _ground_rates_all_evidenced,
    "policy_approved": _ground_policy_approved,
    "cost_measured": _ground_cost_measured,
    "no_warnings": _ground_no_warnings,
}


def _word(flagged: int, unknown: int,
          scale: Sequence[Tuple[str, int, int]] = CONFIDENCE_SCALE) -> Optional[str]:
    """Слово по объявленной шкале. ``None`` — шкала не назвала ни одного правила.

    Правило читается СВЕРХУ ВНИЗ, первое подошедшее даёт слово. Последняя строка
    :data:`CONFIDENCE_SCALE` подходит ЛЮБОЙ паре, поэтому на боевом перечне
    ``None`` не возвращается никогда — и ветка всё равно несущая: шкала есть
    ОБЪЯВЛЕНИЕ, её правят, и правка, уронившая последнюю строку, обязана дать
    «НЕ ИЗМЕРЕНО», а не самую оптимистичную подстановку из возможных. Поэтому
    перечень — ВХОД (умолчание боевое), и контроль ветки не требует подмены
    модульного атрибута.
    """
    for word, min_flagged, min_unknown in scale:
        if flagged >= min_flagged and unknown >= min_unknown:
            return word
    return None


def confidence_of_the_day(
        record: object, *,
        scale: Sequence[Tuple[str, int, int]] = CONFIDENCE_SCALE,
        readers: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """§34 ТЗ «Portfolio CIO», пункт ``Confidence`` — ЕДИНСТВЕННАЯ дверь.

    Её читают ОБА потребителя: писатель CIO-секции утреннего отчёта
    (``spa_core/telegram/reports/daily.py``) и прибор §34
    (``daily_report_census.ITEM_SPEC['Confidence']['derived']``). Собери слово
    писатель сам — у вывода появилось бы второе место, и прибор сверял бы
    доходимость со ВТОРЫМ написанием одного ответа (ровно предмет ADR-774 в
    другом слое).

    Выдача — контракт ``daily_report_census.DERIVED_MEASURED`` в его словесной
    половине: ``kind`` · ``word`` · ``reason``; плюс улика, по которой слово
    перемеряется, — ``grounds`` (все поводы со состоянием и причиной),
    ``flagged``, ``unknown``, ``scale``, ``not_measured``.

    Три исхода (инв. #17):

    * ``kind == "measured"`` — ``word`` из :data:`CONFIDENCE_WORDS`, и у каждого
      повода напечатано своё состояние;
    * ``kind == "measured"`` с ``flagged == 0`` — «измерено и поводов НЕТ», то
      есть ОТВЕТ (``HIGH``), а не молчание;
    * ``kind == "unmeasured"`` — причина НАЗВАНА: записи нет · ВСЕ поводы не
      измерены · шкала не назвала правила для пришедшей пары.

    ``scale`` и ``readers`` — ВХОДЫ с боевыми умолчаниями: обе ветки «объявление
    урезали» проверяются подачей другого перечня, а не подменой модульного
    атрибута, которая пережила бы сцену и навредила СОСЕДУ по процессу
    (``.claude/rules/deployment.md`` § «СОСЕД ПО ПРОЦЕССУ»).

    Never raises.
    """
    base: Dict[str, Any] = {
        "word": None, "grounds": [], "flagged": [], "unknown": [],
        "scale": [list(row) for row in scale],
        "not_measured": list(NOT_MEASURED_SIDES),
        "rule_owner": ("правило шкалы — АГЕНТСКОЕ (владелец своего не называл), "
                       "он вправе заменить его своим"),
    }
    if not isinstance(record, dict):
        return {**base, "kind": _UNMEASURED,
                "reason": "записи решения нет — поводов не прочитать"}

    table = _READERS if readers is None else readers
    words = dict(CONFIDENCE_GROUNDS)
    grounds: List[Dict[str, Any]] = []
    flagged: List[str] = []
    unknown: List[str] = []
    for key, owner_word in CONFIDENCE_GROUNDS:
        reader = table.get(key)
        if reader is None:
            # Повод объявлен и читателя не имеет: это НЕ ИЗМЕРЕНО с названной
            # причиной. Пропустить его значило бы молча сократить перечень, по
            # которому собрано слово, — и слово соврало бы о своей опоре.
            state, detail = UNKNOWN, "повод объявлен, а читателя у него нет"
        else:
            state, detail = reader(record)
        grounds.append({"key": key, "owner_word": owner_word, "state": state,
                        "detail": detail})
        if state == FLAGGED:
            flagged.append(key)
        elif state == UNKNOWN:
            unknown.append(key)

    out = {**base, "grounds": grounds, "flagged": flagged, "unknown": unknown}
    if len(unknown) == len(CONFIDENCE_GROUNDS):
        return {**out, "kind": _UNMEASURED,
                "reason": ("ни один из объявленных поводов не измерим: "
                           + ", ".join(words[k] for k in unknown))}
    word = _word(len(flagged), len(unknown), scale)
    if word is None:
        return {**out, "kind": _UNMEASURED,
                "reason": (f"шкала не назвала правила для пары «сработало "
                           f"{len(flagged)}, НЕ ИЗМЕРЕНО {len(unknown)}» — слово "
                           f"выдумывать запрещено")}
    tail = ("; НЕ ИЗМЕРЕНЫ поводы: " + ", ".join(words[k] for k in unknown)) if unknown else ""
    body = (("сработало: " + ", ".join(words[k] for k in flagged)) if flagged
            else "ни один объявленный повод не сработал")
    return {**out, "kind": _MEASURED, "word": word, "reason": body + tail}


def _print(doc: Dict[str, Any]) -> None:
    print(f"«Confidence»: {doc['kind']} — {doc.get('word') or 'НЕ ИЗМЕРЕНО'}; "
          f"{doc['reason']}")
    for row in doc["grounds"]:
        print(f"  {row['state']:<7} {row['owner_word']}: {row['detail']}")
    print(f"  сторон уверенности ВНЕ замера: {len(doc['not_measured'])} (названы)")
    for side in doc["not_measured"]:
        print(f"    · {side}")
    print("ADVISORY: только ЧИТАЕТ — записи решения, порогов RiskPolicy, позиций и "
          "data/ не трогает; " + doc["rule_owner"])


def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse
    import json
    import os

    ap = argparse.ArgumentParser(
        description="§34 ТЗ «Portfolio CIO»: слово `Confidence` по ПОСЛЕДНЕЙ записи "
                    "решения — поводы, шкала и то, чего мера не видит")
    ap.add_argument("--data-dir", default=None,
                    help="каталог живого состояния (из worktree его НЕТ по построению — "
                         "передавать прод-дерево)")
    ns = ap.parse_args(list(argv) if argv is not None else None)
    base = ns.data_dir or os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
    path = os.path.join(base, "allocation_rationale_history.jsonl")
    print(f"каталог данных: {base} (ВЫБОР НАПЕЧАТАН, не угадан)")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            rows = [line for line in fh if line.strip()]
    except OSError as exc:
        print(f"НЕ ИЗМЕРЕНО: лента решений не прочитана: {exc}")
        return 2
    if not rows:
        print("НЕ ИЗМЕРЕНО: лента решений пуста — последней записи нет")
        return 2
    try:
        record = json.loads(rows[-1])
    except ValueError as exc:
        print(f"НЕ ИЗМЕРЕНО: последняя запись ленты не разобрана: {exc}")
        return 2
    doc = confidence_of_the_day(record)
    _print(doc)
    return 0 if doc["kind"] == _MEASURED else 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
