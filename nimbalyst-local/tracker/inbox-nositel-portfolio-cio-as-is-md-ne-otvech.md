---
trackerStatus:
  type: inbox
title: Носитель PORTFOLIO_CIO_AS_IS.md не отвечает на вопросы §5 про Day 65 словарём владельца
status: done
source: nimbalyst
created: 2026-11-29
acceptance_probe: day65_state_and_share_cause_are_explained
twin_key: "sha256:ae6e04d82a62e81b5dd42d7e1eb1db4ee4f553c80b94e71d1d1d37276fca7e40"
status_trail:
  - "2026-12-02T06:03:01.872125+00:00 new -> in-progress · queue.set_status · cycle-84870"
  - "2026-12-02T06:13:30.246675+00:00 in-progress -> done · queue.set_status/closed_by:cycle-1317/evidence:прибор day65_state_explanation_census: ось «носитель» incomplete → complete (все 7 пунктов владельца), вердикт not_explained → explained; сводка §50 на живом data/ 5-13-2 → 6-12-2; ADR-1168 · cycle-84870"
---

## Что случилось

Критерий §50 приказа «Portfolio CIO» — «Объяснено текущее состояние Day 65 и причины
Aave 39.7%» — получил машинную меру (ADR-1145, проба
`day65_state_and_share_cause_are_explained`). Мера отвечает **`not_satisfied`**, и находка
не в структуре документа, а в содержании ответа.

§5 ТЗ задаёт вопрос **с вариантами ответа**: «Является ли $40k: hardcoded allocation; Tier
allocation; initial allocation; maximum allocation; target allocation; historical
allocation, который никто не пересматривает; результатом optimizer; чем-то другим?» — и
такой же перечень для кэша, плюс три открытых вопроса («кто и когда принял решение о
размере $40 000», «почему при падении APY до 2.7 % позиция не уменьшается», «какой target
cash allocation установлен системой»).

**Дерево на эти вопросы отвечает, а носитель `docs/PORTFOLIO_CIO_AS_IS.md` — нет.**

Замер:

- доля 39.7 % стои́т ровно на потолке T1 40 % (`max_concentration_t1`) ⇒ подтверждены
  альтернативы `Tier allocation` и `maximum allocation`;
- цель ТОГО дня была **$5 000**, а не $40 000 ⇒ `target allocation` и `результатом
  optimizer` опровергнуты;
- сумма менялась 5 раз за 8 дней до приказа ⇒ `historical allocation, который никто не
  пересматривает` опровергнут; первая запись несла $5 000 ⇒ `initial allocation` опровергнут;
- вопрос «почему не уменьшается» запись того дня отвечает дословно: `verdict HOLD`,
  `gain_pp 0.603` против `required_gain_pp 0.75`, `payback_days 41.16`, и семь названных
  причин (`reversal_of_recent_move`, `positions_below_min_hold`, `gain_below_band`,
  `payback_too_long`, `cooldown_active`, `move_turnover_over_budget:40.0%>15%`,
  `week_turnover_over_budget`).

Носитель §6 не называет ни подтверждённой альтернативы словарём владельца, ни рода кэша из
его перечня, ни target cash. Он объясняет СЕГОДНЯШНИЙ `compound_v3` 40 % @ 3.2210 % и
объявляет корнем «улучшения на 0.5 пп в допущенном множестве просто НЕ СУЩЕСТВУЕТ». Для дня
приказа это **не так**: улучшение 0.603 пп существовало и было отказано полосой 0.75 пп,
бюджетом оборота 15 % и cooldown. Подстановка «сегодня вместо 13.08» в документе объявлена
(§2.1), а подстановка ПРИЧИНЫ — нет.

## Что сделать

Дописать в `docs/PORTFOLIO_CIO_AS_IS.md` раздел про день приказа, который отвечает на
вопросы §5 **словами владельца**: назвать подтверждённую альтернативу из его перечня, род
кэша из его перечня, target cash системы, механизм отказа того дня с его числами, и
объявить расхождение носителей состояния (токен `СОСТОЯНИЕ ДНЯ ПРИКАЗА ОСПОРЕНО`, см.
карточку владельца `owner-decision-dva-faila-sporyat-chto-bylo-v-portfele-1`).

Работа документационная: RiskPolicy, стоп-кран, аллокатор, живой трек и `landing/` не
трогаются. Ответ «кто и когда принял решение о размере $40 000» мерой не судится — её
граница названа в ADR-1145 — но ответить на него стои́т тем же разделом.

## Как понять, что готово

`python3 -m spa_core.monitoring.card_acceptance` (либо прямо прибор
`python3 spa_core/analytics/day65_state_explanation_census.py --repo-root <дерево>
--data-dir <прод>/data`) перестаёт называть носителя `incomplete`: пункты «подтверждённая
альтернатива названа словарём владельца», «род кэша назван словарём владельца», «target cash
назван» уходят из `missing`.
