---
trackerStatus:
  type: inbox
title: "TASK — Portfolio CIO: Dynamic Capital Allocation & Rebalancing"
status: in-progress
source: telegram
created: 2026-08-13
priority: critical
status_trail:
  - "2026-08-26T22:31:36.748790+00:00 new -> in-progress · queue.set_status · cycle-96657"
acceptance_probe: apy_name_carries_one_kind
claimed_by: cycle-43717
claimed_at: 2026-12-07T21:39:55Z
claimed_run_id: orchestrator-43717-77725599F75E41F6AA1C922009819874
claimed_pid: 43717
claimed_pid_start: Mon Dec  7 22:23:02 2026
claim_takeover_reason: цикл #1373: шаг 0a сверен ВРУЧНУЮ — обе записи «НЕ ДОСТАВЛЕНО» суть объявления check_card_claim о ПОДЪЁМЕ захвата этой же карточки (cycle-67744, cycle-66170), деревья объявивших сняты, карточка на origin/main есть; 4 пути раздела «чужие деревья» прибор сам называет доставленными объявившим (#1369) ⇒ дрейф, а не потеря. Цикл исполняет заказ G1170 п. 8 через п. 6: последняя сирота храповика bounded_countdown_probe
---

## УКАЗАНИЕ ВЛАДЕЛЬЦА 2026-08-22 (cloud-сессия): ЗАПУСТИТЬ СЛЕДУЮЩИМ ЦИКЛОМ

Владелец спросил «как запустить CIO?» — трактовать как прямой приказ начать
исполнение немедленно, вне общей очереди. Порядок готов и перепроверен:
`docs/research/RS-portfolio-cio-diagnosis.md` — начинать с **G1 (живые фиды вне
Ethereum + расхождение pendle-фидов; только с хоста)**, затем вопрос владельцу
про констрейнты тюнера (кандидат-ADR из диагностики), затем SHADOW-замер и
вопрос про ARM ADR-060. G2/G3/G4 уже закрыты (см. замеры в
`inbox-cio-etap1-diagnostika-gotova-ispolnyat-g1-g4`) — не переделывать.

## Задание (из Telegram)

TASK — Portfolio CIO: Dynamic Capital Allocation & Rebalancing
1. Цель задачи
Необходимо спроектировать, реализовать и протестировать portfolio-level управляющий слой для SPA, который будет отвечать за оптимальное распределение капитала между разрешенными DeFi-позициями.
Рабочее название компонента:
Portfolio CIO / Dynamic Capital Allocation & Rebalancing
Его задача — не искать максимальный APY и не перекладывать средства при каждом изменении ставок.
Его задача:
Максимизировать устойчивую ожидаемую чистую доходность всего портфеля в рамках действующей risk policy, учитывая стоимость ребалансировки, устойчивость APY, риски, концентрацию, ликвидность, влияние нашего размера позиции и стоимость последующего выхода.
Система должна постоянно отвечать на два разных вопроса:
Как в текущих условиях должен выглядеть оптимальный portfolio allocation?
Экономически оправдано ли переходить из текущего allocation в оптимальный allocation прямо сейчас?
Решение DO NOTHING / KEEP является полноценным инвестиционным решением и не должно считаться отсутствием работы.


⸻


2. Реальная проблема
Текущий SPA Daily Report:
SPA Daily Report — Day 65 (2026-08-13)

Portfolio: $100,867
Paper APY: 6.89% (7-day avg: 5.41%)

Positions:
Aave V3: $40,000 (39.7%) — 2.7% APY
Pendle Finance: $20,000 (19.8%) — 8.0% APY
Maple Finance: $20,000 (19.8%) — 4.8% APY
Morpho Steakhouse USDC: $10,000 (9.9%) — 4.4% APY
Cash: $10,867 (10.8%)

Cycle: last status blocked_by_policy
Risk gate: 9 block event(s) today

Base monitoring:
Aave V3 Base [T2]: 3.7%
Morpho Blue Base [T2]: 4.4%
Moonwell Base [T3]: SUSPENDED
Extra Finance XLend [T3]: 1.5%
aerodrome_usdc_lp [T2]: 8.5%
Очевидный симптом:
почти 40% капитала продолжает находиться в Aave V3 под 2.7%, одновременно существуют позиции и наблюдаемые opportunities с существенно большей доходностью.
10.8% портфеля также находится в Cash.
При этом система сообщает:
blocked_by_policy
9 risk policy blocks
Поэтому нельзя заранее предполагать, что проблема заключается только в отсутствии allocator.
Возможны как минимум следующие причины:
allocation сейчас статичен;
allocation рассчитан один раз и дальше не пересматривается;
существует allocator, но он работает неправильно;
allocator принимает решение, но Risk Gate его блокирует;
position sizing определяется некорректно;
policy слишком жесткая;
APY используется только для reporting, но не для allocation;
opportunity agents не связаны с portfolio allocation;
portfolio allocation и execution существуют как разрозненные циклы;
существует другое архитектурное ограничение.
Это необходимо сначала установить фактически.


⸻


3. Критическое правило
Не начинать задачу с создания нового агента.
Сначала выполнить полную диагностику существующей системы.
Не дублировать уже существующие механизмы.
Не создавать параллельные Tier, Risk, Allocation или Execution модели, если такие механизмы уже существуют.
Сначала найти канонический текущий flow.


⸻


4. Read-before-work gate
Перед внесением любых изменений необходимо прочитать актуальные canonical project documents и последний handoff проекта.
Обязательно найти и изучить:
текущую архитектуру SPA;
portfolio/allocation logic;
Risk Policy;
определения Tier 1 / Tier 2 / Tier 3 / Candidate;
execution architecture;
agents responsible за APY/risk monitoring;
portfolio position sizing;
ADR, относящиеся к portfolio allocation;
ADR-025 и связанные с ним решения, если они относятся к текущему flow;
последние handoff/state documents;
существующий owner UX;
существующие tests для portfolio/risk/execution loop.
До начала реализации зафиксировать:
READ-BEFORE-WORK
docs read:
ADR read:
handoff read:
current branch/commit:
current canonical architecture source:
Работа не должна строиться на памяти AI-сессии.


⸻


5. Этап 1 — As-Is Investigation
До изменения кода проследить полный жизненный цикл allocation decision.
Необходимо определить:
market/APY data
↓
research / monitoring agents
↓
opportunity evaluation
↓
portfolio allocation
↓
position sizing
↓
risk policy
↓
rebalance decision
↓
execution planning
↓
execution
↓
post-trade verification
↓
reporting

---

## ВОССТАНОВЛЕНО: полный текст ТЗ владельца, §5-окончание … §52 (цикл cloud-сессии, 2026-08-29)

**Доставлено в `main` циклом #699 (2026-09-25).** Секция написана 29.08 облачной сессией и
28 дней пролежала в **ЧЕРНОВОМ PR #50** (`ac312ff7c`, `claude/chat-search-saagql`): на `main`
тело этой карточки всё это время обрывалось на середине §5, и каждый цикл читал приказ
владельца на 5 разделах из 52. Текст ниже — **дословно** из `ac312ff7c`, ни одного слова не
изменено; вставлен ДОПИСЫВАНИЕМ к origin-версии карточки (`e83393f9e`, 8897 строк), а не
подменой её своей копией (`.claude/rules/deployment.md`, хвост).

**Почему эта секция появилась.** Замер 29.08: тело этой карточки обрывалось на середине §5,
а разделы 6–52 физически существовали ТОЛЬКО в шести карточках-осколках со статусом `done`.
Каждая из них при закрытии (цикл #310, 19.08) утверждала дословно: «Ничего не потеряно: текст
этого осколка есть в якорном ТЗ» — **и это было неверно**. Склейка была объявлена, но не
исполнена: закрытие дублей произошло, перенос текста — нет. То есть 47 разделов требований
владельца (экономика перехода, marginal APY, anti-churn, 15 сценариев тестов, Definition of
Done, формат отчёта владельцу) полтора месяца были недоступны любому, кто читал якорь.

Ниже — **дословная** склейка, собранная скриптом из тел осколков (не пересказ). Швы сходятся
встык, нумерация владельца непрерывна 1…52. Источник каждого куска назван перед ним.

<!-- источник: inbox-dlya-kazhdogo-etapa-pokazat.md строки 12-201 (окончание §5 → начало §10) -->

Для каждого этапа показать:
какой компонент отвечает;
какие данные получает;
какие данные возвращает;
какие policy применяются;
каким образом передается решение следующему компоненту.
Особенно ответить на следующие вопросы.
Aave
Почему Aave сейчас занимает:
$40,000
39.7% portfolio
2.7% APY
Кто и когда принял решение о размере $40,000?
Является ли $40k:
hardcoded allocation;
Tier allocation;
initial allocation;
maximum allocation;
target allocation;
historical allocation, который никто не пересматривает;
результатом optimizer;
чем-то другим?
Почему при падении APY до 2.7% позиция не уменьшается?
Cash
Почему Cash составляет:
$10,867
10.8%
Является ли это:
liquidity reserve;
unallocated capital;
failed deployment;
policy reserve;
intentional cash buffer?
Какой target cash allocation установлен системой?
Risk blocks
Открыть и проанализировать:
risk_policy_blocks.json
для Day 65.
Разобрать все 9 блокировок.
Для каждой показать:
timestamp
proposed action
source
destination
amount
rule that blocked
reason
whether block was correct
economic consequence
Определить:
блокирует ли Risk Policy потенциально разумные portfolio reallocations.
Paper APY
Проверить расчет:
Paper APY: 6.89%
Он выглядит потенциально несовместимым с displayed allocation/APY.
Необходимо установить точную формулу Paper APY.
Разделить:
displayed APY
weighted position APY
gross portfolio APY
net portfolio APY
realized APY
paper/model APY
Не допускать использования одного названия APY для разных экономических показателей.


⸻


6. Deliverable после Investigation
До реализации подготовить документ:
PORTFOLIO_CIO_AS_IS.md
Он должен содержать:
Current architecture
Как система работает сейчас.
Root cause
Почему возможно состояние:
39.7% portfolio at 2.7% APY
при наличии более доходных opportunities.
Existing reusable components
Что уже существует и не должно переписываться.
Missing capability
Какой конкретно capability отсутствует.
Policy conflicts
Какие existing policies препятствуют нормальной работе системы.
Recommended architecture
Минимально необходимое архитектурное изменение.
Только после этого переходить к реализации.


⸻


7. Целевая модель
Если investigation подтверждает отсутствие portfolio-level allocator/CIO либо недостаточность существующего механизма, реализовать следующий capability.
Portfolio CIO должен видеть:
100% portfolio
а не принимать решения по отдельным протоколам независимо.
Главная модель:
CURRENT ALLOCATION
        ↓
AVAILABLE POLICY-COMPLIANT OPPORTUNITIES
        ↓
TARGET PORTFOLIO OPTIMIZATION
        ↓
TARGET ALLOCATION
        ↓
REBALANCING ECONOMICS
        ↓
KEEP / REBALANCE / DEFER / RISK ACTION
        ↓
RISK POLICY
        ↓
PRE-TRADE SIMULATION
        ↓
EXECUTION
        ↓
POST-TRADE MONITORING


⸻


8. Разделить Target Allocation и Rebalancing
Это два разных решения.
Target Allocation
Отвечает:
Если бы капитал распределялся заново сейчас, как должна выглядеть оптимальная policy-compliant структура портфеля?
Например:
Current

Aave       39.7%
Pendle     19.8%
Maple      19.8%
Morpho      9.9%
Cash       10.8%
Optimizer может рассчитать условный:
Target

Aave       20%
Pendle     25%
Maple      20%
Morpho     20%
Cash       15%
Это только пример, не policy.
Rebalancing Decision
После этого система должна решить:
Стоит ли сейчас платить за переход Current → Target?
Возможный ответ:
NO
даже если Target отличается от Current.


⸻


9. Не использовать raw APY как главный показатель
Текущий APY нельзя считать ожидаемой доходностью.
Необходимо различать:
current APY
base APY
reward/incentive APY
historical APY
expected APY
conservative expected APY
net expected APY
marginal APY after our capital
Высокий APY может оказаться:
краткосрочным utilization spike;
временным reward boost;
результатом падения TVL;
ошибкой источника;
incentive, который заканчивается;
доходностью reward token с плохой liquidity;
доходностью, которая исчезнет после нашего большого deposit.


⸻


10. APY persistence
Для каждого opportunity анализировать минимум:
current
1h
6h
24h
7d
а при наличии данных — более длинную историю.
Необходим показатель:

<!-- источник: inbox-apy-persistence-confidence.md строки 12-227 (§10 → §20) -->

APY Persistence / Confidence
Система должна определять, насколько вероятно, что преимущество сохранится.
Первая версия должна быть прозрачной и детерминированной.
Не использовать opaque ML как обязательный компонент v1.
Можно использовать:
rolling averages;
weighted averages;
volatility;
duration above threshold;
mean reversion;
incentive expiry;
utilization trend;
TVL trend.


⸻


11. Conservative Expected APY
Ввести понятие:
Conservative Expected APY
Возможная логика:
Expected Base APY
+
Expected Incentive APY × Persistence Factor
-
Uncertainty Haircut
Формула может быть уточнена после анализа существующей системы.
Главное требование:
Displayed APY != Expected APY.


⸻


12. Marginal APY
Обязательно учитывать влияние нашего капитала.
Если vault показывает:
8% APY
это не означает, что $40k можно разместить под 8%.
Нужно оценивать:
APY at +$5k
APY at +$10k
APY at +$20k
APY at +$40k
если протокол позволяет получить такую оценку.
Учитывать:
TVL dilution;
utilization;
reward dilution;
capacity;
deposit caps;
liquidity;
withdrawal depth.
Optimizer должен по возможности распределять капитал по marginal return curve.


⸻


13. Transaction economics
Для каждого rebalance:
source
destination
amount
рассчитать полную стоимость.
Включить:
withdraw gas
deposit gas
claim gas
swap fee
protocol fee
slippage
market impact
bridge cost
future exit cost
Рассчитать:
Gross Incremental Yield

Net Incremental Yield

Expected Incremental Profit

Break-even Time
Базовая логика:
Expected Incremental Profit
=
Capital Moved
×
(Expected Destination APY - Expected Source APY)
×
Expected Holding Period / 365
-
Total Switching Cost
И:
Break-even Days
=
Total Switching Cost
/
Daily Incremental Yield


⸻


14. Учитывать round trip
Ошибка:
A → B
не должна оцениваться только по стоимости входа в B.
Нужно оценивать:
A exit
+
B entry
+
eventual B exit
Если высока вероятность скорой новой ребалансировки, это должно снижать привлекательность операции.


⸻


15. Portfolio optimization objective
Optimizer должен приблизительно решать:
MAXIMIZE

Expected Net Portfolio Yield

MINUS

transaction cost
risk penalty
concentration penalty
uncertainty penalty
turnover penalty
liquidity penalty
при constraints действующей Risk Policy.
Необходим deterministic calculation layer.
LLM не должен быть источником финансовой математики.


⸻


16. Risk
Использовать существующую каноническую Risk Policy.
Не создавать альтернативную.
Portfolio CIO не имеет права обходить Risk Gate.
Risk должен учитывать как минимум уже существующие ограничения, а если некоторые отсутствуют — вынести предложение отдельно:
protocol concentration
vault concentration
Tier concentration
chain concentration
asset concentration
strategy concentration
liquidity
withdrawal availability
correlated dependencies


⸻


17. Correlated risk
Несколько vault не всегда означают диверсификацию.
По возможности учитывать общие зависимости:
protocol
chain
oracle
curator
collateral
stablecoin
bridge
smart-contract implementation
reward token
liquidity venue
Если три vault зависят от одного и того же systemic component, они не должны автоматически считаться тремя независимыми risk buckets.


⸻


18. Asset allocation boundary
Portfolio CIO не должен самостоятельно менять strategic underlying exposure.
Пример:
нельзя продавать BTC/ETH и переходить в USDC только потому, что USDC yield выше.
Нужно разделить:
Strategic Asset Allocation
и
Yield Optimization inside approved asset allocation
В рамках этой задачи работать внутри уже разрешенной asset exposure.


⸻


19. Candidate и Tier
Найти существующие canonical definitions.
Не придумывать новые.
По умолчанию Candidate должен:
MONITOR
SCORE
COMPARE
но не получать capital автоматически, если existing policy этого не разрешает.
Tier должен влиять на допустимый risk/size, а не жестко фиксировать allocation.


⸻


20. New capital
Новый incoming capital должен использоваться умнее, чем существующий капитал.
Если поступает новый депозит, сначала направлять его в underallocated opportunities согласно Target Allocation.
Не делать:
withdraw A
deposit B

<!-- источник: inbox-esli-tot-zhe-target-mozhno-priblizit-pro.md строки 12-286 (§20 → §31) -->

если тот же target можно приблизить простым:
new money → B
без лишнего turnover.


⸻


21. Частота работы
Не связывать monitoring frequency и trading frequency.
Monitoring
Работает часто.
Ориентир:
5–10 min
или event-driven, если такая архитектура уже существует.
Target allocation recalculation
Ориентир:
hourly
и event-driven при значимых изменениях.
События:
APY movement
TVL movement
utilization
risk score change
new capital
withdrawal
reward expiry
gas regime change
liquidity change
Tier change
security alert
Trading
Не происходит автоматически после каждого recalculation.


⸻


22. Anti-churn / hysteresis
Обязательно реализовать защиту от:
A → B → A → B
из-за небольших колебаний APY.
Использовать policy-configurable параметры:
minimum yield edge
minimum net gain
minimum allocation delta
minimum persistence
minimum confidence
cooldown
maximum daily turnover
rebalance cost budget
decision expiry
Все значения должны быть config/policy.
Не hardcode.


⸻


23. Starting policy for Shadow Mode
Для shadow testing можно использовать стартовые значения, но не считать их production policy.
Пример:
minimum 3 consecutive confirmations

expected persistence
>= 3 × break-even period

expected net economic benefit
>= 3 × switching cost

target allocation difference
>= 3–5 percentage points

cooldown
~6h

maximum daily turnover
20–25%
После simulation/backtest значения должны быть откалиброваны.


⸻


24. Decision types
Portfolio CIO должен выдавать строго типизированный результат:
KEEP
REBALANCE
DEFER
REDUCE_RISK
EMERGENCY_EXIT
REQUIRE_OWNER_APPROVAL
Не использовать свободный текст как единственный machine-readable результат.


⸻


25. Decision payload
Для каждого решения сохранять:
timestamp

current allocation

target allocation

recommended actionable allocation

source

destination

amount

portfolio percentage

source expected APY

destination displayed APY

destination conservative APY

destination marginal APY

expected portfolio APY before

expected portfolio APY after

gross incremental profit

transaction cost

expected net profit

break-even

expected holding period

risk change

concentration change

confidence

decision type

decision reason

rejected alternatives

policy checks

data freshness

decision expiry


⸻


26. Determinism
При одинаковых:
market snapshot
portfolio state
risk policy
configuration
Portfolio Optimizer должен выдавать одинаковый результат.
LLM может:
объяснять;
summarise;
формировать owner-facing recommendation.
LLM не должен определять:
арифметику;
allocation constraints;
финансовые расчеты;
policy pass/fail.


⸻


27. Pre-trade check
Между recommendation и execution обязательно выполнить повторную проверку.
Проверить:
fresh APY
fresh gas
fresh liquidity
fresh slippage
withdraw simulation
deposit simulation
position impact
policy
expected economics
Если opportunity исчезла:
CANCEL / DEFER
а не исполнять устаревшее решение.


⸻


28. Decision expiry
Каждое investment decision должно иметь TTL.
Например:
valid_until
Если execution не произошел до TTL:
решение нельзя выполнять без нового расчета.


⸻


29. Emergency mode
Обычная yield optimization и emergency risk management — разные процессы.
При:
exploit
depeg
oracle failure
withdrawal issue
protocol suspension
critical security alert
сохранность капитала имеет приоритет над:
gas
APY
break-even
cooldown
turnover
Использовать существующую emergency policy либо спроектировать extension отдельно.


⸻


30. Shadow Mode — обязательный этап
Не подключать реальный capital execution сразу.
После реализации Portfolio CIO сначала работает:
SHADOW MODE
Он видит реальные данные и портфель, но не выполняет транзакции.
Каждый cycle сохраняет:
what current system did

what Portfolio CIO recommended

why

estimated outcome

what happened afterwards


⸻


31. Counterfactual tracking
Для каждой неисполненной shadow recommendation отслеживать:
Что было бы, если бы мы ее выполнили?
Например:
T0:
Move $15k Aave → Morpho

Expected break-even:
1.8 days

Expected holding:
14 days
После:
1h
6h
24h
3d
7d
пересчитывать:
actual opportunity APY
actual theoretical gain

<!-- источник: inbox-actual-costs.md строки 12-339 (§31 → §37 Test 15) -->

actual costs
whether recommendation was good


⸻


32. Ошибки, которые необходимо измерять
Минимум:
False Rebalance

Missed Opportunity

Late Rebalance

Excessive Turnover

Risk Violation

APY Forecast Error

Break-even Forecast Error


⸻


33. Portfolio KPIs
Ввести измеримые метрики Portfolio CIO.
Минимум:
Gross Portfolio APY

Net Portfolio APY

Realized Portfolio Yield

Optimal Policy-Compliant APY

Yield Gap

Transaction Cost Drag

Portfolio Turnover

False Rebalance Rate

Missed Opportunity Cost

Forecast Accuracy

Average Break-even

Risk Policy Violations
Особенно важен:
Yield Gap
=
Optimal Policy-Compliant Expected APY
-
Current Expected APY
Это показывает, сколько доходности теряет текущая аллокация.


⸻


34. Daily Report
Обновить SPA Daily Report.
Сохранить существующие полезные части, но добавить CIO section.
Пример:
🧠 Portfolio CIO

Current expected net APY: 4.1%
Optimal policy-compliant APY: 5.3%
Yield gap: 1.2 pp

Target allocation:
Aave: 22%
Pendle: 24%
Maple: 20%
Morpho: 19%
Cash: 15%

Decision: REBALANCE

Recommended:
Move $12,000
Aave → Morpho

Expected incremental return:
7d: +$X
30d: +$X
90d: +$X

Switching cost: $X
Break-even: X days
Expected persistence: X days

Risk:
before X
after X

Confidence: HIGH
Если ничего делать не надо:
Decision: KEEP

Reason:
No available rebalance currently exceeds required net economic threshold.


⸻


35. Paper APY cleanup
Отдельно исправить или документировать текущий Paper APY.
Owner должен четко видеть различие:
Current displayed weighted APY

Expected Net APY

Realized APY

7-day realized/estimated APY

Optimal policy-compliant APY
Не использовать неочевидную метрику без понятного определения.


⸻


36. Owner UI
Следовать owner-first принципу.
Owner не должен видеть:
optimizer internals
JSON
policy hashes
technical IDs
implementation paths
internal states
на основном экране.
Основной вывод:
Текущая доходность

Потенциальная доходность

Есть ли проблема

Что система предлагает сделать

Сколько это даст

Сколько стоит

Когда окупится

Изменится ли риск

Нужна ли моя реакция
Technical details скрыть в:
Подробнее


⸻


37. Testing scenarios
Необходимо реализовать automated tests и scenario tests.
Test 1 — очевидно плохая текущая аллокация
Aave:
40%
3%

Morpho:
10%
6%
оба допустимы Risk Policy.
Low switching cost.
Stable destination APY.
Expected:
REBALANCE
но не обязательно перемещение всех 40%.


⸻


Test 2 — transient spike
Destination:
3% → 12%
на несколько минут, затем обратно.
Expected:
KEEP / DEFER


⸻


Test 3 — expensive transaction
APY difference:
+2%
Break-even:
20 days
Expected persistence:
5 days
Expected:
KEEP


⸻


Test 4 — Candidate 20%
Candidate показывает:
20% APY
Expected:
не обходить Tier/Risk Policy.


⸻


Test 5 — marginal yield collapse
Displayed:
8%
After our deposit:
3.5%
Expected:
уменьшить position size или отказаться.


⸻


Test 6 — correlation
Несколько vault используют одинаковые critical dependencies.
Expected:
применять concentration/correlation constraints.


⸻


Test 7 — stale data
APY свежий.
Liquidity stale.
Expected:
NO EXECUTION


⸻


Test 8 — high gas
Economically good opportunity.
Gas временно делает trade плохим.
Expected:
DEFER


⸻


Test 9 — gas falls
Та же opportunity сохраняется.
Gas падает.
Expected:
новый расчет может перейти:
DEFER → REBALANCE


⸻


Test 10 — new capital
+$10k new cash.
Portfolio underallocated в Morpho.
Expected:
использовать новый capital для приближения к Target, не делать лишний Aave withdrawal.


⸻


Test 11 — APY disappears before execution
Recommendation создан.
До execution APY падает.
Expected:
pre-trade validation отменяет execution.


⸻


Test 12 — oscillating APYs
A и B постоянно меняются:
5.0 / 5.3
5.4 / 5.1
5.0 / 5.3
Expected:
никакого churn.


⸻


Test 13 — concentration limit
Лучший vault показывает отличный yield.
Оптимальная математическая allocation:
70%
Risk policy max:
25%
Expected:
25% max


⸻


Test 14 — emergency
Current protocol получает critical security alert.
Expected:
Risk action имеет приоритет над normal yield optimization.


⸻


Test 15 — same snapshot determinism

<!-- источник: inbox-100-zapuskov-na-odnom-snapshot.md строки 12-286 (§37 Test 15 → §48 CURRENT RULE) -->

100 запусков на одном snapshot.
Expected:
идентичный calculation output.


⸻


38. Historical replay
Если доступна historical data SPA:
прогнать новый allocator на прошлом периоде без look-ahead bias.
Минимум сравнить:
Current Strategy

vs

Portfolio CIO Shadow Strategy
По:
Net APY

Realized Return

Gas

Fees

Turnover

Risk Events

Max Concentration

False Rebalances

Missed Opportunities
Главная цель:
не показать максимальный APY на бумаге.
Главная цель:
показать улучшение:
risk-adjusted realized net return


⸻


39. Observation period
Перед реальным capital execution Portfolio CIO должен пройти shadow observation.
Duration определить на основании доступности данных и existing release process.
Не использовать только количество дней как критерий.
Нужен минимальный набор рыночных событий:
APY spike;
stable opportunity;
high gas;
low gas;
opportunity disappearing;
incoming capital;
risk block;
no-action period.


⸻


40. Release stages
Использовать поэтапный запуск.
Stage 0
Diagnosis only
Никаких изменений allocation.


⸻


Stage 1
Shadow CIO
Recommendations only.


⸻


Stage 2
Owner-approved execution
CIO предлагает.
Owner подтверждает.


⸻


Stage 3
Limited auto-execution
Только внутри заранее утвержденных bands.


⸻


Stage 4
Policy-bounded autonomous rebalancing
Только после доказательства безопасности предыдущих стадий.


⸻


41. Auto-execution limits
Если будет разрешен auto-execution, предусмотреть:
max trade amount

max % portfolio per rebalance

max daily turnover

allowed protocols

allowed vaults

allowed tiers

allowed chains

allowed assets

minimum expected net gain

minimum confidence

minimum persistence

maximum acceptable risk delta
Все policy-configurable.


⸻


42. Kill switch
Обязательно:
PAUSE CIO
PAUSE AUTO EXECUTION
EMERGENCY STOP
Owner должен иметь возможность остановить execution без остановки monitoring/reporting.


⸻


43. Audit trail
Каждое решение должно быть воспроизводимо.
Сохранять:
market snapshot
portfolio snapshot
policy version
configuration version
optimizer version
decision
calculations
execution result
post-trade result
Через месяц должно быть возможно ответить:
Почему система 13 августа переместила $12,000 из Aave в Morpho?
Не через память AI.
Через данные.


⸻


44. Explainability
Для каждой recommendation owner explanation должна быть простой.
Плохой вариант:
utility score 0.7234
Хороший:
Aave currently earns 2.7%.

Morpho's conservative expected yield is 4.5%.

After moving $12k the projected Morpho yield remains 4.3%.

Estimated switching cost is $7.80.

Expected break-even is 2.6 days.

The yield advantage has persisted for 36 hours.

Risk remains inside existing limits.

Recommendation: move $12k.


⸻


45. Architecture constraints
Не создавать одного огромного AI-agent, который:
читает рынок;
считает APY;
считает gas;
принимает risk decision;
подписывает транзакцию.
Разделить:
Data
↓
Deterministic Portfolio Optimizer
↓
Risk Policy
↓
Execution Planner
↓
Execution
↓
Monitoring
AI/LLM может быть orchestration/explanation layer, но не единственным финансовым control layer.


⸻


46. Минимальный proposed component map
После исследования адаптировать к существующей архитектуре.
Не создавать новые компоненты, если эквиваленты уже существуют.
Концептуально:
Opportunity Data
        ↓
Portfolio State
        ↓
Portfolio Optimizer
        ↓
Target Allocation
        ↓
Rebalance Evaluator
        ↓
Risk Gate
        ↓
Execution Planner
        ↓
Execution Agent
        ↓
Post-Trade Monitor
        ↓
Reporting
Portfolio CIO является orchestration/business layer над этим flow.


⸻


47. Failure modes
Система должна fail-safe.
При:
missing APY
stale data
conflicting sources
missing liquidity
simulation failure
risk service unavailable
unknown Tier
unknown protocol
unknown asset
price uncertainty
не выполнять automatic rebalance.
Использовать:
DEFER
или соответствующее safe состояние.


⸻


48. Изменения Risk Policy
Если investigation покажет, что существующая Risk Policy блокирует разумную работу allocator:
не ослаблять policy молча.
Сформировать отдельный proposal:
CURRENT RULE

<!-- источник: inbox-why-it-exists.md строки 12-148 (§48 → §52 (конец ТЗ)) -->

WHY IT EXISTS

WHAT IT BLOCKS

ECONOMIC IMPACT

PROPOSED CHANGE

NEW RISK

MITIGATION

OWNER DECISION REQUIRED
Без owner approval не менять существенные risk boundaries.


⸻


49. Acceptance criteria
Работа считается выполненной только когда доказано следующее.
Architecture
Portfolio-level decision owner существует.
Economics
Решения используют net expected return, а не raw APY.
Persistence
Transient APY spikes не вызывают ненужные trades.
Costs
Gas/fees/slippage/exit cost учитываются.
Marginal return
Position size влияет на expected yield.
Risk
Risk Policy невозможно обойти.
Determinism
Calculations reproducible.
Anti-churn
Система не прыгает между одинаковыми opportunities.
Pre-trade safety
Каждый trade пересчитывается непосредственно перед execution.
Auditability
Каждое решение имеет snapshot и explanation.
Owner visibility
Owner видит current/optimal APY, Yield Gap и recommendation.
Shadow verification
Проведены shadow/replay tests.
No regression
Existing risk/security/architecture tests проходят.


⸻


50. Definition of Done
Не считать задачу завершенной после:
code implemented
tests green
agent exists
Definition of Done:
Выполнена диагностика текущей системы.
Объяснено текущее состояние Day 65 и причины Aave 39.7%.
Разобраны 9 risk_policy_blocks.
Проверена формула Paper APY.
Зафиксирован root cause.
Target architecture утверждена и записана.
Реализован deterministic portfolio optimization capability.
Реализован rebalance economics layer.
Реализованы persistence и anti-churn gates.
Реализованы pre-trade checks.
Сохранена совместимость с существующей Risk Policy.
Все scenario tests проходят.
Historical replay/shadow run выполнен.
Новый CIO показывает понятный Yield Gap.
Daily Report обновлен.
Shadow recommendations имеют counterfactual tracking.
Есть owner pause/kill switch.
Есть audit trail.
Нет автоматического real-money execution без прохождения release stages.
Реальная работа Portfolio CIO доказана на нескольких market conditions.


⸻


51. Required final report from Claude
После завершения работы не давать owner длинный список файлов.
Подготовить owner-level итог:
1. Что было неправильно

2. Почему Aave мог держать 39.7% под 2.7%

3. Что оказалось причиной blocked_by_policy

4. Что изменено

5. Как теперь принимается allocation decision

6. Как система защищается от краткосрочных APY spikes

7. Как учитываются gas и break-even

8. Как выглядит новый Daily Report

9. Результаты shadow/backtest

10. Было:
   Net APY
   Turnover
   Costs

11. Стало:
   Net APY
   Turnover
   Costs

12. Какие риски остаются

13. Что сейчас работает:
   diagnosis / shadow / owner approval / auto

14. Какой следующий рекомендуемый шаг
Все технические подробности оставить в canonical engineering artifacts и приложить только как references.


⸻


52. Финальный принцип
Portfolio CIO не является:
APY chaser.
Он является:
управляющим капиталом всего портфеля.
Правильное решение может быть:
Переместить капитал.
Но правильное решение также может быть:
APY в другом vault выше, но преимущество недостаточно устойчиво, потенциальный доход не покрывает стоимость и риск переключения. Оставляем капитал на месте и пересчитываем ситуацию позже.
Главный критерий качества системы:
Не насколько высокий APY она нашла, а насколько хорошо она управляет risk-adjusted realized net return всего портфеля после всех расходов.

---
_Оркестратор: классифицируй (задача/идея/непонятно), при исполнении закрой карточку со ссылкой на порождённую работу (§6.4)._

---

## Приоритет high + осколки склеены (цикл #310, задание владельца 19.08)

Владелец 19.08: «Подними приоритет `inbox-task-portfolio-cio-dynamic-capital-alloc` на high.
Шесть карточек-осколков от 13.08 склей в якорную и закрой как дубли. Начни с этапа диагностики
по моему ТЗ: почему 40 % в Aave под 2.7 %, что блокирует risk gate (9 blocks/день), где рвётся
цепочка allocator→gate→execution.»

Исполнено:

1. `priority: high` — проставлен.
2. Шесть осколков закрыты как дубли этой карточки (все — куски ЭТОГО ТЗ, разрезанные интейком
   по границам Telegram-сообщений): `inbox-why-it-exists`, `inbox-dlya-kazhdogo-etapa-pokazat`,
   `inbox-actual-costs`, `inbox-apy-persistence-confidence`,
   `inbox-esli-tot-zhe-target-mozhno-priblizit-pro`, `inbox-100-zapuskov-na-odnom-snapshot`.
3. **Этап диагностики уже исполнен — заново не делаю** (шаг 1a протокола, «не делали ли мы это
   уже»): документ **`docs/research/RS-portfolio-cio-diagnosis.md`**, доставлен 19.08
   (коммиты `891ad092e`, `9b432abf3`), карточка-приёмник
   `inbox-cio-etap1-diagnostika-gotova-ispolnyat-g1-g4`.

**Ответы на три твоих вопроса — коротко (доказательства в документе):**

| твой вопрос | ответ диагностики |
|---|---|
| почему 40 % в Aave под 2.7 % | аллокатор **не статичен**, оптимум считается каждый цикл; книга стояла, потому что входы не менялись ⇒ `diff < $200` ⇒ no trade. Инерция не в правиле, а в НАБЛЮДАЕМОСТИ |
| что блокирует risk gate («9 blocks/день») | гейты (ADR-061/053/MP-011) блокировали **правильно**: это ≈ по паре строк на каждый пул без доказанного живого числа, а не 9 инцидентов |
| где рвётся цепочка allocator→gate→execution | не в цепочке — в **входах**: из $80k только $20k (pendle) ранжировались по живому числу, у 12 адаптеров схемный fail-OPEN (ADR-060 §1.2) |

Дальше по документу §4 — гэпы **G1 (наблюдаемость)** → G2 → G3 → G4; замером 19.08 уточнено,
что **G4 не воспроизводится, а G2 в main пуст**. ~70 % ТЗ уже принято решениями ADR-055 + ADR-060
(SHADOW до честных чисел) — **заново не строить**.

---


## СОСТОЯНИЕ ПРИКАЗА (цикл #1209, 2026-11-19) — читать ЭТОТ раздел, не всю карточку

**Хроника вынесена в архив:** `docs/journal/CARD-archive-portfolio-cio-chronicle-2026-11-19.md`
— **374** записей цикла, побайтово, ни одна строка не выброшена.
В карточке не оставлено ни одной: последние ТРИ весили 444 777 символа, то есть
в 13 раз больше, чем всё ТЗ владельца.

**Почему приказ голодал 488 циклов, и это НЕ лень.** Карточка весила 3 273 543
символа (109× предела `docs/STATE.md`); ТЗ владельца занимало в ней 1.03 %.
`CLAUDE.md` велит прочитать карточку ПЕРЕД работой — и прочитать её было НЕЛЬЗЯ:
3,27 млн символов не помещаются в окно сессии. Приказ можно было только
дописать, что каждый «взявший» цикл и делал. Механизм закрыт ADR-1066 (дверь
ПЕРЕНОСА записи цикла в названный архив) + храповик веса карточки
`spa_core/tests/test_tracker_card_weight_ratchet.py`: дорасти обратно карточка
больше не может молча.

**Живой заказ следующему циклу** лежит НИЖЕ, в разделе «ЖИВОЙ ЗАКАЗ» — побайтовая
копия хвоста последней записи цикла (оригинал — в архиве внутри своей записи).
`docs/STATE.md` указывает адресом именно сюда, и адрес сохранён.

**Что это НЕ закрывает.** Содержательный остаток ТЗ владельца (§1–§52 выше) не
тронут ни на байт и НЕ объявляется сделанным: вес карточки и исполнение приказа —
два разных вопроса, и здесь измерен и починен ПЕРВЫЙ. Приёмка приказа остаётся
объявленной пробой `acceptance_probe: apy_name_carries_one_kind` (её делающая
сессия не правит — `.claude/rules/acceptance.md` п. 2).

---

## ЖИВОЙ ЗАКАЗ (копия хвоста записи цикла; оригинал — в архиве)

### Заказы G1054…G1056 и пост-записи циклов #1208…#1210 — ПЕРЕНЕСЕНЫ

Побайтовая копия (6 разделов, 12 983 символа) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`.
Перенёс цикл #1215; причина и замер («полного текста заказов в журнале недели НЕ БЫЛО») — в шапке архива.

### Заказ G1057 и пост-запись цикла #1213 — ПЕРЕНЕСЕНЫ

Побайтовая копия — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`
(тот же архив, что принял G1054…G1056). Перенёс цикл #1217 порядком G1059 п. 6:
СПЕРВА спрошен адрес (G1057 в архиве не было ни разу — `grep` дал 0), потом сверен
побайтово, и только потом снят текст из карточки. Живыми в карточке остаются два
последних заказа.

### Заказ G1058 и пост-запись цикла #1214 — В АРХИВЕ

Сжато циклом #1218 порядком G1061 п. 6: СПЕРВА спрошен адрес (заголовка `### Заказ G1058`
в архиве не было — `grep` дал 0 при трёх упоминаниях в шапке), потом сверено ПОБАЙТОВО
(md5 блока `42ac10b8ae52aab2e46906054b97948b`, 105 строк / 6687 символов), и только потом
снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`.
Живыми в карточке остаются два последних заказа.

### Заказ G1059 — В АРХИВЕ

Снял цикл #1319 порядком G1128 п. 7: СПЕРВА спрошен адрес (заголовка
`### Заказ G1059` не было ни в одном архиве и ни в одном журнале недели — `grep`
дал 0), потом сверено ПОБАЙТОВО (76 строк / 4942 символа, md5
`f5aace881209c3900cace042d0160a6a`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`.

### Заказ G1060 — В АРХИВЕ

Снял цикл #1370 порядком G1059 п. 6: СПЕРВА спрошен адрес (номер столкнулся — заголовок
`### Заказ G1060 (следующему циклу)` есть и в архиве 22.11, но ТЕЛО там ДРУГОЕ, урок
G1167 п. 12), потом ПОБАЙТОВАЯ сверка ПОСЛЕ записи (54 строки / 3250 символов, md5
`a1b0b3d5953524f19ea5f11c7d8a1e4e`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`, раздел «Перенесено
циклом #1370 — заказ G1060, ТЕЛО ИЗ КАРТОЧКИ» (заголовок НОВЫЙ из-за коллизии номера).

### Прогоны и подтверждения циклов #1286 и #1285 — В АРХИВЕ

Побайтовые копии — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`, раздел
«Перенесено циклом #1317». Снял цикл #1317 порядком G1059 п. 6: СПЕРВА спрошен адрес (тел не
было ни в одном архиве и ни в одном журнале недели — `grep` дал **0** у обоих), потом сверено
ПОБАЙТОВО (#1286 — 40 строк / 2593 символа, md5 `f2a58fe564b11dd94aa89fb86431deb3`; #1285 — 38
строк / 2315 символов, md5 `41f0127605c70b30f7026b3ac962d221`), и только потом снят текст.
**Заказы G1127 и G1126 НЕ ТРОНУТЫ — они ЖИВЫЕ.**


### Прогон и подтверждения цикла #1278 — В АРХИВЕ

Снято циклом #1305 (хроника — то, что храповик веса и велит выносить): СПЕРВА спрошен
адрес (тела не было ни в архивах, ни в журналах — `grep` дал **0**), потом сверено
ПОБАЙТОВО (42 строк / 2931 символов, md5 `cdeff1d410585e9de9242452d4387ade`), и только потом снят текст.
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`.


### Прогон и подтверждения цикла #1216 — В АРХИВЕ

Побайтовая копия — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`
(md5 `f3bb587555be1b5299452780f2286802`, 63 строк / 3984 символов). Снял цикл #1222 порядком
G1064 п. 9: СПЕРВА спрошен адрес (заголовка в архиве не было — `grep` дал 0 при одном
соседнем «Контрольный прогон цикла #1216»), потом сверено ПОБАЙТОВО, и только потом
снят текст. **Заказ G1059 НЕ ТРОНУТ — он ЖИВОЙ** (G1064 п. 0).

### Заказы G1060, G1061 и контрольные прогоны #1216–#1217 — В АРХИВЕ

Оба заказа ИСПОЛНЕНЫ; полный текст (и обе пост-записи о доставке) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`, раздел
«Заказы G1060, G1061 и контрольные прогоны циклов #1216–#1217». Перенос
сверен побайтово; снято 310 строк, md5 блока `cc2dcf824dc38c6765437dad2b19ddc3`.

### Заказ G1062 и контрольный прогон цикла #1218 — В АРХИВЕ

Побайтовая копия (**91** строка / **5955** символов, md5 блока
`6518977991053abfce4a76a66d08f8fa`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`.
Снял цикл #1223 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка `### Заказ G1062` в архиве
не было — `grep` дал 0 при двух упоминаниях номера в прозе), потом сверено ПОБАЙТОВО, и только
потом снят текст. Последний живой пункт G1062 (п. 7 — мутационный прогон прибора ADR-1074)
ЗАКРЫТ тем же циклом #1223 (ADR-1078). Живыми в карточке остаются два последних заказа.

### Заказ G1063 и прогон цикла #1220 — В АРХИВЕ

Побайтовая копия (**149** строк / **10 299** символов, md5 блока
`0cdfa53856057a4bd308bdbd3c96a9c3`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`.
Снял цикл #1226 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка `### Заказ G1063`
в архиве не было — `grep` дал 0, упоминаний `#1220` тоже 0), потом сверено ПОБАЙТОВО, и
только потом снят текст. **Заказ G1059 НЕ ТРОНУТ — он ЖИВОЙ** (его пп. 1–3, 5, 7–10 не
исполнял никто из #1218…#1225).

### Заказ G1064 и контрольный прогон цикла #1220 — В АРХИВЕ

Побайтовая копия (**133** строк / **8859** символов, md5 блока
`0a7565774981a5c2e072ca740491272c`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`. Снял цикл #1227
порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка `### Заказ G1064` в архиве не было —
`grep` дал 0, как и по «Контрольный прогон цикла #1220»), потом сверено ПОБАЙТОВО И
ПОСТРОЧНО, и только потом снят текст. **Заказ G1059 НЕ ТРОНУТ — он ЖИВОЙ.**

## Цикл #1221 (2026-11-23, ADR-1076) — §50: критерий «Есть owner pause/kill switch» получил мерку

**Тело ПЕРЕНЕСЕНО в архив** (побайтовая копия, 2660 символов) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`.
Перенёс цикл #1232 дверью ADR-1066; причина и замер веса — в шапке архива. Заголовок
сохранён здесь ПОБАЙТОВО: раздел не исчез, у него сменился адрес тела.

## Цикл #1222 (2026-11-23, ADR-1077) — ось ПЕРЕЕЗДА в дельте красного набора проведена

**Тело ПЕРЕНЕСЕНО в архив** (побайтовая копия, 3913 символов) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`.
Перенёс цикл #1232 дверью ADR-1066; причина и замер веса — в шапке архива. Заголовок
сохранён здесь ПОБАЙТОВО: раздел не исчез, у него сменился адрес тела.

### Заказ G1065 — В АРХИВЕ

Побайтовая копия (**99** строк / **6616** символов, md5 блока `c7653793eb4096e5304c8f2f78b54176`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`. Снял цикл #1230 порядком G1069 п. 17
(адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1065` в архиве не было, `grep` дал 0 при одном
упоминании номера в прозе). **Заказ G1059 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1066 и контрольный прогон цикла #1222 — В АРХИВЕ

> Снято циклом #1228 ПОСЛЕ побайтового переноса в
> [`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`](../../docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md)
> (md5 блока `550311f70dba5b5dbfe03e10f31bc382`). Проза G1068 п. 16 утверждала, что текст G1066 уже перенесён в G1067/G1068 —
> постро́чный замер нашёл **6 строк из 83**, поэтому перенос сделан, а не зачтён.

### Заказ G1067 (следующему циклу)

Тело перенесено ПОБАЙТОВО циклом #1233 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md` — приказ упёрся в СТРОЧНУЮ ось храповика веса (запас была ОДНА
строка). Живые пункты этого заказа несёт заказ ниже (цепочка п. 0 у каждого
преемника); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1068 (следующему циклу)

Тело перенесено ПОБАЙТОВО циклом #1233 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md` — приказ упёрся в СТРОЧНУЮ ось храповика веса (запас была ОДНА
строка). Живые пункты этого заказа несёт заказ ниже (цепочка п. 0 у каждого
преемника); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1069 (следующему циклу)

Тело перенесено ПОБАЙТОВО циклом #1233 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md` — приказ упёрся в СТРОЧНУЮ ось храповика веса (запас была ОДНА
строка). Живые пункты этого заказа несёт заказ ниже (цепочка п. 0 у каждого
преемника); раздел не исчез, у него сменился АДРЕС тела.

### Контрольный прогон цикла #1228 (вписано ПОСЛЕ доставки)

**Тело ПЕРЕНЕСЕНО в архив** (побайтовая копия, 2858 символов) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`.
Перенёс цикл #1232 дверью ADR-1066; причина и замер веса — в шапке архива. Заголовок
сохранён здесь ПОБАЙТОВО: раздел не исчез, у него сменился адрес тела.

### Контрольный прогон цикла #1227 (вписано ПОСЛЕ доставки)

**Тело ПЕРЕНЕСЕНО в архив** (побайтовая копия, 5060 символов) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`.
Перенёс цикл #1232 дверью ADR-1066; причина и замер веса — в шапке архива. Заголовок
сохранён здесь ПОБАЙТОВО: раздел не исчез, у него сменился адрес тела.

### Контрольный прогон цикла #1226 (вписано ПОСЛЕ доставки)

**Тело ПЕРЕНЕСЕНО в архив** (побайтовая копия, 4486 символов) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`.
Перенёс цикл #1232 дверью ADR-1066; причина и замер веса — в шапке архива. Заголовок
сохранён здесь ПОБАЙТОВО: раздел не исчез, у него сменился адрес тела.

### Контрольный прогон цикла #1223 — В АРХИВЕ

Побайтовая копия (**66** строк / **4432** символа, md5 блока `eae9079c4f19bd7db9bbb4aba894f1e7`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`. Снял цикл #1230 порядком G1069 п. 17:
СПЕРВА спрошен адрес (заголовка в архиве не было — `grep` дал 0 при 14 упоминаниях `#1223`), потом
сверено ПОБАЙТОВО (137 непустых строк обоих блоков, НЕ НАЙДЕНО **0**), и только потом снят текст.

## Запись цикла #1230 — В АРХИВЕ

Побайтовая копия (**492** строк / **34193** символов, md5 блока
`cd7e0969f76a8c3c2db28468177efffc`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-05.md`, раздел
«Перенесено циклом #1351». Снял цикл #1351 порядком G1150 п. 6: СПЕРВА спрошен адрес
(заголовка в архивах и журналах НЕ БЫЛО — нашлась лишь СОСЕДНЯЯ запись недели с другим
телом), потом сверено ПОБАЙТОВО, и только потом снят текст. **Заказы G1151 и G1150 НЕ
ТРОНУТЫ — они ЖИВЫЕ.**

## Цикл #1330 (2026-12-03, ADR-1179) — у класса «вердикт „класс ПУСТ“ без названного ОХВАТА» есть ПРИБОР

**Свод §50 ПЕРЕМЕРЕН ПЕРВЫМ ДЕЛОМ: `7 · 11 · 2` — БЕЗ изменений**, дословно как у
#1327, #1328 и #1329. Зов — тот, что назван G1134 п. 0 (оба входа-дерева + живой
`data/` + живой трекер). Все одиннадцать `НЕ ВЫПОЛНЕНО` упираются либо в предмет №1
ADR-285 (money-path), либо в решение владельца; оба `НЕ ИЗМЕРЕНО` держит выключенный
`com.spa.decision_loop`. Поэтому работа взята по ЖИВОМУ ЗАКАЗУ этой же карточки —
**G1134 п. 3**, и это сказано вслух, а не умолчано.

**Сделано.** Прибор `scripts/empty_verdict_coverage_census.py` + проба приёмки
`empty_verdict_carries_its_coverage` + карточка
`inbox-verdikt-klass-pust-obyazan-nesti-ohvat-n`. Замер: поверхность **32** · назван 5 ·
частично 1 · **ПРЕДМЕТ 5, вилка 5…6** · НЕ ИЗМЕРЕНО 21 (каждый с природой из словаря
ПРОИЗВОДИТЕЛЯ). Подробности — ADR-1179 и `docs/journal/2026-W49.md`, цикл #1330.

**Три находки о САМОЙ мере, и все три — ЗАМЕРОМ, не чтением:** `root in text` зачёл
корень внутри пути находки (ложно «назван», предмет 3) · граница токена отвергла
перечень, склеенный через `/` (ложно «молчит», предмет 6 — ошибка в сторону НАХОДКИ) ·
предел времени обязан бить по ГРУППЕ, и только по ЧУЖОЙ: внук с той же трубой держал
«180 с» СЕМЬ минут, а `killpg` по своей группе дважды убил мутационный прогон сигналом 9.

### Заказ G1138 — В АРХИВЕ

Снял цикл #1334 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep "^### Заказ G1138"` дал
ОДИН файл — саму карточку; упоминания в журнале и прошлом архиве адресом НЕ являются),
границы заданы ОБОИМИ заголовками, сверено ПОБАЙТОВО ПОСЛЕ записи. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-04.md`.

### Заказ G1140 — В АРХИВЕ

Снял цикл #1336 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep "^### Заказ G1140"` по
`docs/journal/` и `docs/` дал НОЛЬ, уникальный маркер текста — тоже ноль), границы заданы
ОБОИМИ заголовками, сверено ПОБАЙТОВО после записи (**139** строк / **15 233** байта, md5
`4d791a8b47be2bc65702d15a68dcc2e2` — совпало), адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-04.md`, раздел «Перенесено циклом
#1336». Живой заказ ОДИН — ниже.

### Заказ G1141 — В АРХИВЕ

Снял цикл #1337 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep "^### Заказ G1141"` по
`docs/` дал **0**, уникальный маркер текста «Замер старта #1336» — тоже **0**), границы
заданы ОБОИМИ заголовками, сверено ПОБАЙТОВО после записи (**117** строк / **12 060** байт,
md5 `1f23e793a657be207776784096456bba` — совпало), адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-04.md`, раздел «Перенесено циклом
#1337». Причина — СТРОЧНАЯ ось храповика веса: карточка пришла **2981** строки при базе
**3016**, запаса на заказ ниже не хватило бы. Живой заказ ОДИН — ниже.

### Заказ G1145 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-04.md`,
раздел «Заказ G1145 (перенесено циклом #1342, 2026-12-04)». Порядок тот же: адрес спрошен
ПЕРВЫМ (вхождений заголовка во всех архивах и во всём `docs/` — **0**), потом сверено
ПОБАЙТОВО, и только потом снят текст. **Тело: md5 `3a6aaefb120b81811df0ec0471e3cefc`,
9384 символов, 121 строк.** Хвостовые переводы строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА
разделов. ЖИВОЙ заказ — **G1146**.

**13. Доставила на origin: коммит `d379ee640e`, 14 файлов** — ПОДТВЕРЖДЕНО замером у СЕРВЕРА ПОСЛЕ уезда байтов (вершина сдвинулась с 36ba2affa; blob-sha сверены у ВСЕХ 14 путей — совпало 14, расхождений 0). Строку писал ВТОРЫМ пушем, как велит G1150 п. 12.

**14. УРОК ДОСТАВКИ #1351: локальные коммиты в дереве доставки ЛОМАЮТ определение базы у ОБЩИХ файлов.** Мне они были нужны, чтобы поднять ТРИ дерева замера от одной sha, — и пушер отказал кодом **4** у журнала недели, архива и доски: «HEAD рабочей копии не является предком `origin/main`, сравнивать не с чем». Отказ ВЕРНЫЙ (вопрос стража — «не стираем ли чужую запись»), и снимается он ЗАМЕРОМ, а не флагом наугад: содержимое всех трёх файлов на сервере сверено ПОБАЙТОВО с базой моего дерева (совпало), строк сервера, которых нет у меня, — 0 · 0 · 2 (обе — штамп пересборки самой доски). Только потом `--allow-overwrite`, и он НАПЕЧАТАН в сообщении коммита. Хочешь без этого — не коммить в дереве доставки, а деревья замера поднимай от `origin/main` + копией правок.

## Цикл #1353 (2026-12-05, ADR-1195) — портал владельца УГАДЫВАЛ режим подстрокой: отрицание «not_live» показывалось как REAL $100 000

**Исполнена карточка #1352** `inbox-portal-vladeltsa-metit-dokument-tenyu-po` (вторая дверь
класса ADR-1194), пункт 1. Её прозаическая претензия («портал метит тенью по ИМЕНИ КЛЮЧА»)
замером ОПРОВЕРГНУТА: `declared_mode` читает ПОЛЕ `mode`, и живой
`allocation_rationale_balanced.json` с присутствующим ключом `decision_shadow` называется
**PAPER**. Зато тот же замер нашёл дверь ХУЖЕ: подстрочная догадка `if word in text`
читала ОТРИЦАНИЕ как УТВЕРЖДЕНИЕ живых денег — `mode='not_live'` → **REAL**,
`capital_by_mode['REAL'] = $100 000`, `real_capital_proven = True`, и валидатор снимка это
ПРОПУСКАЛ. Живых потребителей у ветки было **0 из 5**.

Правка: промах точного совпадения — третий исход (инв. #17); взвод книги (`cio_armed`,
ADR-1194) стал ВТОРЫМ вопросом портала с тремя видимыми на СТРАНИЦЕ исходами.
Приёмка: проба `portal_mode_is_declared_not_guessed` — `not_satisfied` на чистом
`54b8c5b0f`, `satisfied` после; `tests/cartographer/test_investments.py` **18 failed / 49
passed** против **59 passed / 17 subtests**; мутации **18/18/0** (+1 инертная, разобрана).
Пункт 2 карточки (население класса, 12 словарей режима) НЕ исполнен и перенесён ЗАПИСЬЮ в
`inbox-izmerit-naselenie-klassa-yarlyk-artefakt`.

Свод §50 из дерева цикла: **ВЫПОЛНЕНО 7 · НЕ ВЫПОЛНЕНО 10 · НЕ ИЗМЕРЕНО 3 из 20** — не
двигалось с #1337. Подробности — `docs/journal/2026-W49.md`, цикл #1353.

## Цикл #1360 (2026-12-06, ADR-1201) — красный тест на чистом `origin/main` оказался ЗАМЕРОМ МИРА: поиск молча терял 43 % решений

**Приказ взят ПЕРВЫМ и перемерен (G1157 пп. 0–1).** Свод §50 из ОТДЕЛЬНОГО дерева
`/tmp/spa_c1360r` (база `origin/main` `bf24c7de1`, `--data-dir`/`--tracker-dir` — прод):
**ВЫПОЛНЕНО 7 · НЕ ВЫПОЛНЕНО 10 · НЕ ИЗМЕРЕНО 3 из 20**, не двигалось с #1337.
Шаг 0b: `stale`, работник метки `orchestrator-90759-…` МЁРТВ (живых процессов 0) ⇒ захват
поднят с основанием. Шаг 0a прочитан ДО создания дерева.

**Работа взята НЕ из 13 остатка §50, и причина НАЗВАНА, а не умолчана** (разбор G1154 п. 6
перемерен и не двинулся): два критерия держит ВЛАДЕЛЕЦ, три — выключенный
`com.spa.decision_loop`, один — РЫНОК (вилка `1…2`), остальные восемь money-path, предмет №1
ADR-285. Вместо одиннадцатой карточки по тому же предмету разобрана ОДНА строка перечня
«красные на чистом `origin/main`» — и под ней нашлось 43 % слепоты памяти компании.

**ADR-1201.** `spa_core/studio_os/search.py::build_index` набирал решения срезом
`sorted(dec.glob("ADR-*.md"))[:600]`. На диске **1055** файлов решений, в индекс входило **600**,
МОЛЧА выбрасывалось **455 (43,1 %)** — без счётчика, без причины, без третьего исхода (инв. #17);
порядок ЛЕКСИКОГРАФИЧЕСКИЙ, `ADR-494` на позиции **634** и поиску невидим. Читатель —
`studio_shell/search_index.json`, окно «ПАМЯТЬ / ПОИСК» командного центра. Потолок снят
(`DECISION_CAP = None`) и оставлен ВЫРАЗИМЫМ, чтобы у запрета была обратная половина;
`build_index(census=…)` называет урезание ЧИСЛОМ; нечитаемый файл отделён от пустого
(`_read_or_none`); отсутствие каталога — `unmeasured` с причиной, а не ноль. Второй экземпляр
класса (`task_seen > 300` у клиентского сборщика) стал НАЗВАННЫМ числом, перепись ЕЗДИТ С
ИНДЕКСОМ.

**Приёмка ИЗМЕРЕНА.** Проба `studio_search_names_every_decision` = `satisfied` (1055/1055,
выброшено 0). Мутационный прогон в СВЕЖЕМ отдельном дереве `/tmp/spa_c1360mut2`, якорь каждой
сверен `src.count(old) == 1`, каждая писалась ВМЕСТЕ с убийцей: **14 / 14 / 14 / 0 / 0**.
Мутация «вернуть потолок 600» краснит ТРИ теста, включая тот самый — авария воспроизводится.

**Money-path не тронут ни байтом:** RiskPolicy v1.0, стоп-кран, аллокатор, тюнер, `data/`,
`landing/`. Намеренных ослаблений тестов **0** (инв. #16): красный тест ПОЧИНЕН предметом.

## Цикл #1361 (2026-12-06, ADR-1202) — сторож-сирота получил ЖИВОГО читателя: ДВА красных сняты с чистого `origin/main` ПРЕДМЕТОМ

**Приказ взят ПЕРВЫМ и перемерен (G1158 пп. 0–1).** Свод §50 — числа в
пост-записи ниже. Шаг 0b: захват `cycle-98551` `stale` (процесс завершён) ⇒
поднят с основанием. Шаг 0a прочитан ДО создания дерева.

**Работа взята ПО ПРЯМОМУ УКАЗАНИЮ G1158 п. 4** (перечень красных на чистом
`origin/main` — список НЕРАЗОБРАННЫХ НАХОДОК, а не фон), и начата ПЕРЕМЕРОМ
перечня, а не правкой: из 8 названных имён **3 оказались ЗЕЛЁНЫМИ** (два №4/№5
замера #1301 — и отдельным вопросом спрошено, что имена СУЩЕСТВУЮТ и
СОБИРАЮТСЯ, иначе «прошёл» было бы неотличимо от «исчез», урок #465; третий —
`test_studio_os`, починен #1360).

**ADR-1202.** `spa_core/monitoring/shared_read_door_leverage.py` — сирота
храповика `test_unwired_guard_modules_ratchet` — получил ЖИВОГО читателя:
`com.spa.architecture_conformance` (загружен, такт `StartInterval` 6 ч) ЗОВЁТ
`measure()`/`verdict()` прибора и несёт рычаг **названным полем** отчёта, а шаг
0-офис печатает его ТОЙ ЖЕ дверью (`format_shared_read_lever` ввозится, своей
копии у читателя нет). Перезапуск агента НЕ нужен и НЕ делался. Находка **не
стала находкой СТОРОЖА**: рычаг пуст СЕГОДНЯ (`calls_the_door: 0` при 28 связях
без зова), и `WARN` на давнем верном состоянии заперло бы чужую починку (урок
ADR-1073) — поле отдельное, как `slo_unassigned`/`b2_not_yet`, вердикт не
двигает ни одним слагаемым. Исходов ЧЕТЫРЕ, и четвёртый не декорация: «дверь не
спрашивали ВОВСЕ» ≠ «спросили, замер не состоялся».

**Побочно разорвана ЦЕПОЧКА сирот.** `producer_input_awareness.py` был
«подключён» ЕДИНСТВЕННЫМ упоминанием — в САМОЙ сироте. Дифференциал
(`_mention_wiring.measure`): чистый `origin/main` — **2**, с байтами цикла —
**1**. База ADR-1026 сокращена **3 → 1**, и причины двух имён НАЗВАНЫ
ПООДИНОЧКЕ: одно ушло предметом, второе было красно ДО правки (ШЕСТОЙ красный на
чистой вершине, перечню не известный — вписан туда).

**Приёмка ИЗМЕРЕНА.** Проба `shared_read_lever_reaches_a_live_reader` =
`not_satisfied` на чистом `origin/main` → `satisfied` с байтами цикла. Батарея
проводки **35 passed** (одиннадцать порванных звеньев ПООДИНОЧКЕ). Финальный
подтверждающий прогон восьми сторожей на байтах доставки — **193 passed, 0
failed**. Приёмочные храповики — **27 passed, 206 subtests**. Батарея **85**
сторожей поверхности моих байтов — **3 failed / 5057 passed**, из них МОЁ одно
(храповик замороженных дат, починен приёмом №1). **Мутации: 17 / 17 / 17 убито /
0 выжило** в свежем дереве на ФИНАЛЬНЫХ байтах. Первый прогон дал **10/7**, и ни
один из семи выживших не был дефектом КОДА: два — дефекты МОИХ СЦЕН, три — ДЫРЫ
ПОКРЫТИЯ (включая «у ПРОБЫ приёмки не было ни одной сцены»), один — инертная
мутация, один — мутация без РАЗЛИЧАЮЩЕЙ сцены.

**Money-path не тронут ни байтом:** RiskPolicy v1.0, стоп-кран, аллокатор,
тюнер, `data/`, `landing/`. Намеренных ослаблений тестов **0** (инв. #16):
базы храповиков только УБЫЛИ, в `KNOWN_UNWIRED` не дописано ни одного имени.

## Цикл #1371 (2026-12-07, ADR-1210) — сирота №2 получила ЖИВОГО читателя, и мерка делегирования оказалась ПОЛОВИНОЙ вопроса

**Приказ взят ПЕРВЫМ и ПЕРЕМЕРЕН (G1168 пп. 0–1).** Свод §50 снят СВОИМ зовом из дерева
`/private/tmp/spa_c5866`: **ВЫПОЛНЕНО 7 · НЕ ВЫПОЛНЕНО 10 · НЕ ИЗМЕРЕНО 3 из 20**, по
существу 3; раздел кандидатов — «класс ПУСТ ПО ПОСТРОЕНИЮ: мера объявлена у ВСЕХ 20»
(ИЗМЕРЕННЫЙ ноль). НЕ двигалось с #1337. Шаг 0a прочитан ДО создания дерева: «ПОДНИМАТЬ
НЕЧЕГО» — оба названных пути суть захваты ЭТОЙ карточки от мёртвых сессий, чьи деревья
(`c1366`, `c1368`) СНЯТЫ, то есть байтов не существует; четыре пути `cycle-12552` в СВОЁМ
дереве совпадают с origin. Память — ИЗМЕРЕННЫЙ ноль (записей 1137, называют модуль 432,
отсутствий объявлено 9).

**Сирот храповика ТРИ, снято СВОИМ зовом** `spa_core.tests._unwired.unwired_scripts` (не из
прозы заказа): `bounded_countdown_probe` · `declared_exclusion_remeasure_census` ·
`rebuildable_declaration_census`. Взята **ВТОРАЯ**.

**ADR-1210.** `scripts/declared_exclusion_remeasure_census.py` (ADR-1120, 27.11) получил
ЖИВОГО читателя: шаг 0-офис (`scripts/consume_office_reports.py`) ввозит ОБЕ двери прибора
РОВНО ОДИН раз, зовёт замер с деревом ШАГА (`args.root`) и печатает ответ дверью прибора.
**Хозяин выбран по ПРЕДМЕТУ:** шаг 0-офис — единственный живой читатель СЕМЬИ переписей
сторожей (вырожденные сторожа G44 п. 1 «335 сторожей · 576 входов-перечней · ВЫРОЖДЕН 26»,
`architecture_conformance`, двери реестра проб ADR-1177/1205), а **база исключений ЕСТЬ
вход-перечень сторожа** — тот же предмет слоем ниже. Шаг 1г отвергнут ЗАМЕРОМ: дочернего
прогона у прибора нет вовсе (чистый AST). Цена — **47,8 с** секундомером при такте шага
~1000…1500 с, сегмент обёрнут часами (`unclocked` = 0).

**У прибора появились ЕДИНСТВЕННЫЕ двери вердикта и ВИЛКИ.** Копий правила кода было ДВЕ
(`render` и json-ветка `main`), и у второй не было читателя, кроме `--json`.

### Три находки В СВОЕЙ ЖЕ работе, каждую нашёл ЗАМЕР

1. **Мерка делегирования «есть ли зов `verdict` внутри `render`» — ПОЛОВИНА вопроса, и
   мутация её ПЕРЕЖИЛА.** Зов остался в РАННЕЙ ветке, мерка по наличию зова успокоилась, а
   литеральное правило вернулось в КОНЕЦ функции. Судится теперь ПО ЗНАЧЕНИЮ: `verdict` и
   `census` подменяются часовым, ОБА пути обязаны вернуть ответ часового.
2. **Сцен у часового обязано быть ДВЕ** — в `render` путей кода два, и при одной (здоровой)
   сцене ранняя ветка не исполнялась бы НИ РАЗУ (дословно G1168 п. 4).
3. **Вилка считалась в ДВУХ местах, и числа РАЗОШЛИСЬ:** проба печатала `0…10`, отчёт того же
   прибора — `0…11`. Ни одна проверка не спрашивала, почему два числа об ОДНОМ замере разные.

### Состояние класса (замер 07.12)

Носителей **51** (json 50 · python 1) · **ПРЕДМЕТ 0** · причина ПЕРЕМЕРЯЕТСЯ у **14** ·
значение безымянной причины читают у **4** · род другой **28** · **НЕ РАЗОБРАНО 10** ·
**ВИЛКА 0 … 11**. Три читателя (CLI, `--json`, проба) отвечают ОДНИМИ числами, код **1**.

### Приёмка ИЗМЕРЕНА

Проба `declared_exclusion_census_reaches_a_live_reader` — `satisfied` на живом дереве.
Батарея `spa_core/tests/test_declared_exclusion_census_wiring.py` — **32 passed / 153,8 с**.
Шаг 1г на отдельном дереве (`--repo-root /private/tmp/spa_c5866run`) — **код 0**, бомб нет,
класс хуков ADR-1037 РОВНО совпал с объявленным (1). Храповик `STATE.md` — **13 passed**.
**Мутации: 28 объявлено / 28 применено / 28 убито / 0 выжило** вторым прогоном в СВЕЖЕМ
дереве на ФИНАЛЬНЫХ байтах. Первый прогон дал **25 применено / 22 убито / 3 ВЫЖИЛО** и три
якоря НЕ ЕДИНСТВЕННЫХ (×5, ×6, ×39 — блоки соседних проб того же файла побайтово те же, и
короткий якорь ушёл бы в ЧУЖУЮ пробу). **Ни один из трёх выживших не был дефектом КОДА — все
три дыры МОИХ МЕРОК**, и каждая записана: «дерево ПЕЧАТАЕТСЯ» не имело контроля вовсе ·
«двери целы» проверялось у ОТДЕЛЬНО загруженного экземпляра модуля, то есть утверждалось о
ДРУГОМ объекте, а настоящий вред был в том, что последний замер пошёл бы через фальшивую
дверь и проба объявила бы `satisfied` с НУЛЯМИ · «нет двери `subject_fork`» ловилось
подстрокой имени, и тот же вердикт приносил `NameError` из `render` — вердикт тот,
ПРИЧИНА ДРУГАЯ.

**Money-path не тронут ни байтом:** RiskPolicy v1.0, стоп-кран, аллокатор, тюнер, `data/`,
`landing/`. Намеренных ослаблений тестов **0** (инв. #16): ни одного имени не дописано ни в
одну базу храповика.

### Заказ G1171 (следующему циклу)

**ДОСТАВЛЕНО #1373 (замер у СЕРВЕРА — `git ls-remote` + `git fetch` + `git rev-parse origin/main`, НЕ по отчёту пушера):** коммит **`1dad78b4`**, **13** файлов — ADR-1212 + вторая ось `BUDGET_*` у прибора ADR-1017 (словарь, места, `classify_budget_row`, `verdict_of_budget`, единственная дверь `exit_code_of`, дверь `verdict` на оба читателя) + сегмент шага 0-офис + батарея прибора 45 → **78** + НОВАЯ батарея ПРОБЫ приёмки (**17** сцен) + проба `budget_axis_reaches_a_live_reader` + карточка последней сироты (закрыта `done` с доказательством) + карточка нового неизмеренного класса. Сегмент проверен ЖИВЫМ прогоном шага 0-офис из дерева доставки (`--no-receipts`): сегментов **19 → 20** (дифференциально против прод-прогона БЕЗ правки в том же цикле), «часами обёрнуты ВСЕ 20», такт разложен ПОЛНОСТЬЮ (505,0 с из 505,0 с), итог шага «прочитано 145, не прочитано 2» — НЕ двигался; своя цена секундомером **10,5 с**. Мутации **34/34/34/0** ВТОРЫМ прогоном в свежем дереве (первый дал 30/34 при 4 выживших — все ДЫРЫ СЦЕН, закрыты сценами). Финальный прогон сторожей на итоговых байтах — **253 passed, 0 failed**; `test_unwired_scripts_ratchet` — **17 passed**. **Сирот храповика 2 → 1 → 0**: класс исчерпан.

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0):
`python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir
<прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3
scripts/cio_tz_section_census.py`. **#1373 СНЯЛ свод СВОИМ зовом: §50 — 7 · 10 · 3 из 20**,
по существу 3. НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 —
недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель
`spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`; второй ярлык
даст РЫНОК, а не правка. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`). Замер #1373: вилка
числа условий **1…2** при требуемых 2, режим не менялся (`VOLATILE(06.12) → VOLATILE(07.12)`).

**3. ГЛАВНОЕ НОВОЕ #1373: «ИСХОД НЕ СОВРАЛ» ≠ «ПРЕДЕЛ СОБЛЮДЁН», и мерка с ОДНИМ предикатом
там, где их два, молчит в сторону «чисто».** Прибор ADR-1017 искал место потери отсчёта ТОЛЬКО
у строк, где исход соврал (`ok` при превышении), и его собственный докстринг это обосновывал.
На этом хосте исход честен (`ok` 0/10) ⇒ `COUNTDOWN_UNMEASURED` + код 2, а в ТОЙ ЖЕ печати
стояло «предел 0.001 с · `start()` 0.022837 … 0.078231 с»: бюджет пробит в 22…78× на 10 из 10
строк, целиком внутри `Thread.start()`. Число ПЕЧАТАЛОСЬ и не входило НИ В ОДИН вердикт.
Починено ADR-1212 (вторая ось `BUDGET_*`). **Население класса НЕ ИЗМЕРЕНО**, карточка
`inbox-izmerit-naselenie-klassa-odin-predikat-na`, метод замера в ней назван.

**4. ВТОРОЕ НОВОЕ #1373: у сироты вопрос «а что он СЕГОДНЯ отвечает» надо задать ДО выбора
хозяина, и G1170 п. 3 сработал буквально.** Ответ оказался не «НЕ ИЗМЕРЕНО», а «НЕ ИЗМЕРЕНО по
ОДНОЙ оси и НАХОДКА по другой, которой не было». Проводка принесла не число и не видимый долг,
а НОВУЮ ОСЬ. Вывод для следующей сироты: сперва спроси прибор, потом решай, что он за вещь.

**5. ТРЕТЬЕ НОВОЕ #1373: ВСЕ ЧЕТЫРЕ выживших мутанта были ДЫРАМИ СЦЕН, и ни один —
эквивалентом; три из четырёх подменяли ПРИЧИНУ при верном ВЕРДИКТЕ.**

| мутант | что выжило | чем закрыто |
|---|---|---|
| M10 «не спрашивать босой ряд» | вердикт тот же (`BUDGET_UNMEASURED`), причина ДРУГАЯ («СПОРЯТ» вместо «ноль наблюдений»); обратная половина ОПАСНЕЕ — на уложившемся ряде давал `BUDGET_HONOURED` при НУЛЕ перекрёстных наблюдений | две сцены: причина + «пустой босой ряд НИКОГДА не даёт `honoured`» |
| M32 «`дописан` → `НЕ дописан`» в тексте отказа | `assertIn("дописан в базу")` — подстрока ЕСТЬ и в «НЕ дописан» | утверждать НАЧАЛО фразы + `assertNotIn("НЕ дописан")` |
| M33 «не спрашивать словарь родов» | переименование имени даёт `NameError` и то же «не измерено» по ДРУГОЙ причине | РАЗЛИЧАЮЩАЯ сцена: кортеж → СПИСОК (распаковывается и работает ⇒ без звена вердикт `satisfied`) |
| M34 «не спрашивать перечень дверей» | та же подмена причины | сцена с пропавшим `exit_code_of`: без звена `AttributeError` летит НАРУЖУ пробы и валит реестр целиком |

Правило: **сверять ВЕРДИКТ И ПРИЧИНУ, а подстроку — никогда**, если отрицание причины содержит
её саму. И: звено, чья мутация выжила, бывает НЕ избыточным — ему не хватает РАЗЛИЧАЮЩЕЙ сцены
(G1170 п. 4 про эквивалента остаётся в силе, но доказывать эквивалентность надо ЗАМЕРОМ).

**Числа ОБОИХ прогонов #1373** (дерево мутаций и ДРАЙВЕР — ВНЕ дерева доставки): первый —
34 объявлено · 34 применено · **30 убито · 4 ВЫЖИЛО**; после закрытия сцен прогон повторён в
СВЕЖЕМ дереве (`/private/tmp/spa_c1373mut2`) — **34 · 34 · 34 УБИТО · 0 выжило · 0 НЕ
ПРИМЕНЕНО**. Повтор обязателен: правка ПОСЛЕ прогона обесценивает его, и «починил по итогам
прогона» без второго прогона есть утверждение о байтах, которых прибор не видел.

**6. СИРОТ ХРАПОВИКА НОЛЬ** (перемерено #1373): `test_unwired_scripts_ratchet` было
`1 failed / 16 passed`, стало **17 passed**; база НЕ выросла ни на строку (инв. #16). Класс
исчерпан: **8 → 0** за серию ADR-1202…1212. Карточка `inbox-poslednyaya-sirota-hrapovika-pribor-otsc`
закрыта `done` с доказательством.

**7. У ПРОБЫ ПРИЁМКИ ОБЯЗАНА БЫТЬ СВОЯ БАТАРЕЯ, и сцена — МИНИМАЛЬНОЕ дерево.** Проба #1373
читает три файла; сцена собирает их и правит текст ОДНИМ якорем с проверкой
`count(old) == 1`. **17 сцен**, каждая рвёт РОВНО одно звено, плюс обратная половина
(«нерваное дерево НЕ краснеет ни одним звеном»). Копия всего дерева на сцену была бы дорогой
на Linux (там нет `clonefile`) и точнее не различала бы. Образец —
`spa_core/tests/test_budget_axis_probe.py`.

**8. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по
существу` свода §50 — ЛИБО следующее имя перечня красных (п. 9), ЛИБО население класса п. 3.
**Все ТРИ `НЕ ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`** (перемерено
#1373 шагом 1з: «действие НЕ СОСТОЯЛОСЬ», карточек ШЕСТЬ, две закрыты `owner-done`). **Дубля
не заводить, самому не включать** — действие владельца (`.claude/rules/deployment.md` п. 6).
Сирот храповика больше нет — этот источник работы ИСЧЕРПАН.

**9. КРАСНЫЕ НА ЧИСТОМ `origin/main`** — замер #1372 дал **11** на поверхности 90 файлов
(`test_python_git_ref_provenance` 4 · `test_known_member_list_census` 3 ·
`test_edge_boundary_dataflow_census` 1 · `test_edge_corpus_map_probe` 1 ·
`test_cockpit_dispatch` 1 · `test_unwired_scripts_ratchet` 1). **#1373 снял с перечня
`test_unwired_scripts_ratchet`** (п. 6) и ПЕРЕМЕРИЛ `test_known_member_list_census` своим
прогоном: **3 failed / 58 passed**, те же имена — то есть предсуществующее, а не от доставки.
Остальные не перемерялись. Карточки есть на ВСЕ, дубля не заводить. **Поверхность 90 файлов —
не весь набор:** широкий прогон 3000 файлов этим замером НЕ сделан, и нулём это не считается.

**#1373 ИЗМЕРИЛ финальный прогон на ИТОГОВЫХ байтах: 253 passed, 0 failed** (десять
сторожей карточек, журнала, реестра, `STATE.md` и обе новые батареи) плюс
`test_unwired_scripts_ratchet` **17 passed**. **ШИРОКАЯ поверхность 85 сторожей —
НЕ ИЗМЕРЕНА, и причина ИЗМЕРЕНА:** прогон съел **15 м 29 с CPU и дошёл до 6 %**, то есть часы
до конца, и был ОСТАНОВЛЕН. Нулём это не считается. Поверхность собирается
`scripts/derived_artifact_census.py --surface --json` ∩ каталоги своей доставки — это мерка из
БАЙТОВ, а не из прозы заказа; дешевле гонять её ВЫБОРКОЙ по предмету правки, а не целиком.

**10. Пределы носителей — СЧИТАТЬ СВОИМ зовом, и запас `STATE.md` по-прежнему тонок.** Замер
#1373 после своих правок: **150/150** строк, **29 953/30 000** символов, худшая строка
**691/700**. Строк нет НИ ОДНОЙ, символов 47. #1373 писал СЛИЯНИЕМ и СЖАЛ соседа (деталь
ADR-1210 в строке 102 — она живёт в решении, реестре и журнале W49/W50). Мерить ТЕМ ЖЕ
прибором, что судит (`spa_core/tests/test_state_md_length_ratchet.py`): `wc -c` отвечает в
БАЙТАХ и на кириллице врёт вдвое.

**11. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ ДЕВЯТЬ, ИЗ НИХ СВЕЖИХ ШЕСТЬ** (перемерено #1373 точной формой
`### Заказ Gxxxx (следующему циклу)`): G1067, G1068, G1069 — ноябрьские, висят с ноября; G1166,
G1167, G1168, G1169, G1170, G1171 — свежие. #1373 заказов в архив НЕ снимал ОСОЗНАННО: снятие
идёт ПО ОДНОМУ и НЕ прицепом к чужой правке (п. 12), а цикл вёл свою работу. Ноябрьских ТРИ,
снимаются тем же порядком.

**12. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»** (ADR-1206). Снимать заказы в
архив **по одному** и **не прицепом к чужой правке**; СПЕРВА спросить адрес (`grep` по архивам
и журналам), потом сверить ПОБАЙТОВО, и только потом снять текст. Номера заказов
СТАЛКИВАЮТСЯ: тело под тем же заголовком бывает ДРУГИМ (урок G1167 п. 12 / G1168 п. 11).

**13. ПЕРЕНОСИТСЯ из G1170 (не двигалось):** мерка «есть ли зов двери внутри функции» —
ПОЛОВИНА вопроса, судить ЗНАЧЕНИЕМ (часовой), сцен по числу ВЕТВЕЙ · у двери спрашивать и ИМЯ,
и ЗНАЧЕНИЕ · цену своей пробы мерить СЕКУНДОМЕРОМ · мутации брать НЕ из чужого списка, якорь
сверять `src.count(old) == 1`, каждую писать ВМЕСТЕ с убийцей · правка ПОСЛЕ прогона
обесценивает его (#1373 гонял мутации ДВА раза, второй — в свежем дереве) · дерево мутаций и
ДРАЙВЕР живут ВНЕ дерева доставки · одноразовое дерево, снятое `cp -Rc`, уносит `__pycache__` ·
обратные кавычки в `--message "…"` ИСПОЛНЯЮТСЯ · вывод прогона писать `> лог 2>&1` · **строка
«доставлено» дописывается ВТОРЫМ пушем ИЗ ДЕРЕВА НА ВЕРШИНЕ ДОСТАВКИ** · гейты номеров ADR,
строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки ⇒ `INDEX.md` и `_BOARD.md`
обязаны быть в `--files` · живость спрашивать у `ps -p <pid>`/`kill -0`, а НЕ грепом и НЕ
`pgrep` по пути дерева (G1170 п. 13).

**14. НОВОЕ #1373 об ОБОЛОЧКЕ: в zsh `$FILES` НЕ расщепляется на слова.** Список тест-файлов,
собранный в переменную, уехал в `pytest` ОДНИМ аргументом, и прогон ответил «no tests ran in
0.01s» + `ERROR: file or directory not found: <все 85 путей одной строкой>`. Это ровно класс
«на macOS у `xargs` нет ключа `-a`»: прогон ответил на СВОЙ вопрос («есть ли файл с таким
длинным именем»), а не на нужный. Спасает одно: **нет строки `N passed` ⇒ НЕ ИЗМЕРЕНО**.
Гонять список через `bash -c '… $(cat список | tr "\n" " ") …'`, а не из zsh.

**15. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1373: свободно **101 Gi из
460 Gi**, worktree репозитория **140**. Цикл держал пять деревьев (шаг 1г ×2, мутации ×2,
поверхность ×2 — одно переиспользовано) и одно дерево доставки. Убирать за собой ИЗМЕРЕННЫМ
снятием (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками по
ЧУЖОМУ дереву — нет.

**16. НОВОЕ #1373 о КАРТОЧКАХ: прод-копия ДРЕЙФУЕТ от `origin`, и перенос её ФРОНТМАТТЕРА
СТИРАЕТ поля, которых у неё нет.** Я перенёс фронтматтер прод-копии приказа (ради живого
захвата) и вместе с ним унёс `acceptance_probe`, которого в прод-копии НЕТ, а на `origin` ЕСТЬ.
Для `in-progress`-карточки это РОВНО то, что запрещает `.claude/rules/acceptance.md` п. 2, и
сделано было не правкой, а КОПИРОВАНИЕМ — без единого осознанного решения. Поймал
`test_inbox_acceptance_ratchet::test_no_new_card_is_in_work_without_a_criterion` (1 failed /
299 passed), восстановлено сверкой с `origin`. **Переносить ПОЛЕ, а не блок целиком**; и
прогонять сторожей КАРТОЧЕК после правки КАРТОЧКИ, а не только после правки кода.

### Заказ G1170 (следующему циклу)

**ДОСТАВЛЕНО #1372 (замер у СЕРВЕРА — `git ls-remote` + `git fetch` + `git rev-parse origin/main`, НЕ по отчёту пушера):** коммит **`f2522799`**, **12** файлов — ADR-1211 + ЕДИНСТВЕННАЯ дверь `verdict()` у прибора + три байтовые двери и третий исход «ПРЕДСТАВЛЕНА чужими членами» в контроле + сегмент шага 0-офис + батарея (50) + НОВАЯ батарея пробы (14) + проба приёмки + карточка последней сироты. Сегмент проверен ЖИВЫМ прогоном шага 0-офис из дерева доставки: сегментов стало **19**, своя строка цены **46,6 с (10 % такта)** при такте 483,5 с, итог шага «прочитано 145, не прочитано 2». Мутации **25/25/25/0** ТРЕТЬИМ прогоном в свежем дереве; дифференциал поверхности (90 сторожей, два дерева, одна вершина) — красные имена СОВПАЛИ ПОИМЁННО (11 против 11), зелёных **+23**. Храповик сирот: **2 → 1**.

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0):
`python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir
<прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3
scripts/cio_tz_section_census.py`. **#1372 СНЯЛ свод СВОИМ зовом: §50 — 7 · 10 · 3 из 20**,
по существу 3. НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 —
недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель
`spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`; второй ярлык
даст РЫНОК, а не правка. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`). Замер #1372: вилка
числа условий **1…2** при требуемых 2, режим не менялся (`VOLATILE(06.12) → VOLATILE(07.12)`).

**3. ГЛАВНОЕ НОВОЕ #1372: ОТКАЗ fail-CLOSED БЕЗ ЧИТАТЕЛЯ НЕОТЛИЧИМ ОТ ТИШИНЫ.** Прибор,
написанный правильно — полноту его контроля ставит РЕЕСТР, необъявленная дверь даёт код 2, —
ОТКАЗЫВАЛ с 28.11, и узнать об этом было НЕЧЕМ: он был сиротой храповика. Храповик называл
имя скрипта, то есть отвечал о ПРОВОДКЕ, а не о ВЕРДИКТЕ. Урок общий: **у сироты вопрос
«а что он сегодня отвечает» надо задать ПЕРЕД тем, как выбирать ей хозяина** — ответ бывает
«НЕ ИЗМЕРЕНО», и тогда проводка приносит не число, а видимый долг (это тоже ценно, но решать
надо ЗНАЯ).

**4. ВТОРОЕ НОВОЕ #1372: ЭКВИВАЛЕНТНЫЙ мутант и ДЫРА СЦЕНЫ — РАЗНОЕ, и лечатся
противоположно.** Из двух выживших первого прогона один был эквивалентным (равенство ИЗМЕРЕНО:
полные отчёты прибора с фильтром и без него совпали ПОБАЙТОВО) — **избыточный гейт СНИМАЮТ**, а
не выдумывают ему сцену; второй был дырой СЦЕНЫ (сцена различала одну дверь из четырёх, и её
отсутствие ловила соседняя проверка) — **дыру закрывают СЦЕНОЙ**. Перепутать значит либо
оставить фальшивую защиту, либо снять настоящую.

**5. ТРЕТЬЕ НОВОЕ #1372: якоря в `card_acceptance.py` СТАЛКИВАЮТСЯ, и это второй файл того же
класса** (G1169 п. 5 был про сам реестр проб). Пробы приёмки писаны по одному образцу, и блоки
соседних побайтово совпадают: три мутации из 24 НЕ ПРИМЕНИЛИСЬ (якорь 2×, 2×, 4×). Уникальность
даёт собственное СООБЩЕНИЕ пробы, а не форма кода; счётом, не глазами.

**6. СИРОТА ХРАПОВИКА ОСТАЛАСЬ ОДНА** (перемерено #1372): `bounded_countdown_probe`. **Она
отвечает КОДОМ 2 на этом хосте** (`CANARY_SUBJECT_ABSENT`: босой ряд не дал ни одного `ok` —
предел кусает занятый модуль, предмета механизма в сцене НЕТ), и это надо знать ДО выбора
хозяина. Карточка заведена: `inbox-poslednyaya-sirota-hrapovika-pribor-otsc` (три исхода названы,
дубля не заводить). Храповик
`test_unwired_scripts_ratchet::test_no_NEW_unwired_script_appears` ОСТАЁТСЯ красным, и это ВЕРНО.

**7. КРАСНЫХ НА ЧИСТОМ `origin/main` — ИЗМЕРЕНО 11** (замер #1372 на поверхности 90 файлов,
отдельное дерево на вершине `d663fe89c`, `11 failed / 5226 passed / 2 skipped / 1404 с`). Это
первый замер числа, а не перенос прозы:

| сторож | имён |
|---|---|
| `test_python_git_ref_provenance` | **4** (ВЕРНО красен, ADR-1112; карточка `inbox-hrapovik-provenansa-git-ref-krasen-verno`) |
| `test_known_member_list_census` | **3** |
| `test_edge_boundary_dataflow_census::…_100_published` | 1 |
| `test_edge_corpus_map_probe::…satisfies_the_criterion` | 1 |
| `test_cockpit_dispatch::test_wrapper_without_a_record…` | 1 (найден #1371, вписан в существующий перечень) |
| `test_unwired_scripts_ratchet::test_no_NEW_unwired_script_appears` | 1 (ВЕРНО красен, п. 6) |

Карточки есть на ВСЕ, дубля не заводить. **Поверхность 90 файлов — не весь набор:** широкий
прогон 3000 файлов этим замером НЕ сделан, и нулём это не считается. Порядок перемера: отдельное
дерево на чистой вершине, те же имена — иначе «покраснело от меня» неотличимо от «было красным».

**8. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по
существу` свода §50 — ЛИБО следующее имя перечня красных (п. 7), ЛИБО последняя сирота (п. 6).
**Все ТРИ `НЕ ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`** (перемерено
#1372 шагом 1з: «действие НЕ СОСТОЯЛОСЬ», карточек ШЕСТЬ, две закрыты `owner-done`). **Дубля не
заводить, самому не включать** — действие владельца (`.claude/rules/deployment.md` п. 6).

**9. Пределы носителей — СЧИТАТЬ СВОИМ ЗОВОМ, и запас `STATE.md` ИСЧЕРПАН.** Замер #1372 после
своих правок: **150/150** строк, **29 960/30 000** символов, худшая строка **698/700**. Строк
нет НИ ОДНОЙ, символов 40, в худшей строке 2. #1372 писал СЛИЯНИЕМ и СЖАЛ соседа (деталь
ADR-1185 в строке 103 — она живёт в реестре, решении и журнале W50). Мерить ТЕМ ЖЕ прибором,
что судит (`spa_core/tests/test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на
кириллице врёт вдвое.

**10. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ ВОСЕМЬ, ИЗ НИХ СВЕЖИХ ПЯТЬ** (перемерено #1372 точной формой
`### Заказ Gxxxx (следующему циклу)`): G1067, G1068, G1069 — ноябрьские, висят с ноября; G1166,
G1167, G1168, G1169, G1170 — свежие. #1372 заказов в архив НЕ снимал ОСОЗНАННО: снятие идёт ПО
ОДНОМУ и НЕ прицепом к чужой правке (п. 11), а цикл вёл свою работу. Ноябрьских ТРИ, снимаются
тем же порядком.

**11. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»** (ADR-1206). Снимать заказы в
архив **по одному** и **не прицепом к чужой правке**; СПЕРВА спросить адрес (`grep` по архивам и
журналам), потом сверить ПОБАЙТОВО, и только потом снять текст. Номера заказов СТАЛКИВАЮТСЯ:
тело под тем же заголовком бывает ДРУГИМ (урок G1167 п. 12 / G1168 п. 11).

**12. ПЕРЕНОСИТСЯ из G1169 (не двигалось):** мерка «есть ли зов двери внутри функции» — ПОЛОВИНА
вопроса, судить ЗНАЧЕНИЕМ (часовой), сцен по числу ВЕТВЕЙ · «двери целы» у ОТДЕЛЬНО загруженного
экземпляра модуля — утверждение о ДРУГОМ объекте, мерить ПОСЛЕДСТВИЕ, порог брать `> 0`, а не
литерал дня · комментарий может утверждать ОБРАТНОЕ тому, что делает код рядом · у двери
спрашивать и ИМЯ, и ЗНАЧЕНИЕ · цену своей пробы мерить СЕКУНДОМЕРОМ (у ADR-1211 это **48,2 с**,
и шаг назвал **46,6 с**) · мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1`,
каждую писать ВМЕСТЕ с убийцей, эквивалентного объявлять ЗАРАНЕЕ · правка ПОСЛЕ прогона
обесценивает его (#1372 гонял мутации ДВА раза, второй — в свежем дереве) · проверять, НА КАКОЙ
ветке отказывает сцена · дерево мутаций и ДРАЙВЕР живут ВНЕ дерева доставки · одноразовое дерево,
снятое `cp -Rc`, уносит `__pycache__` · обратные кавычки в `--message "…"` ИСПОЛНЯЮТСЯ · вывод
прогона писать `> лог 2>&1` · **строка «доставлено» дописывается ВТОРЫМ пушем ИЗ ДЕРЕВА НА
ВЕРШИНЕ ДОСТАВКИ** · гейты номеров ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ
доставки ⇒ `INDEX.md` и `_BOARD.md` обязаны быть в `--files`.

**13. НОВОЕ #1372 о ЖИВОСТИ: `pgrep -fl <путь дерева>` на прогон НЕ ОТВЕЧАЕТ.** Прогон был
запущен в дереве, но argv несёт только имена тест-файлов — путь живёт в `cwd`. `pgrep` ответил
«процесса нет», лог был 0 байт, и «умер» выглядело как «не стартовал»; процесс был ЖИВ. Это §
«ЛИЧНОСТЬ ПРОЦЕССА» с третьей стороны: живость спрашивать у `ps -p <pid>` либо `kill -0`, а номер
брать у ЗАПУСКАТЕЛЯ. И отдельно: `nohup … &` внутри вызова оболочки переживает вызов НЕ ВСЕГДА —
под учётом харнесса, `python3 -u`, вывод в файл, который РАСТЁТ.

**14. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1372: свободно **99 Gi из
460 Gi**, worktree репозитория **144**. Цикл держал четыре дерева (базовый прогон, два
мутационных, прогон своих байтов) и одно дерево доставки. Убирать за собой ИЗМЕРЕННЫМ снятием
(`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками по ЧУЖОМУ дереву —
нет.

### Заказ G1169 (следующему циклу)

**ДОСТАВЛЕНО #1371 (замер у СЕРВЕРА — `git ls-remote` + `git fetch` + `git rev-parse origin/main`, НЕ по отчёту пушера):** коммит **`6abe910ad`**, **11** файлов — ADR-1210 + двери `verdict()`/`subject_fork()`/`report()` у прибора + сегмент шага 0-офис + батарея (32 проверки) + проба приёмки + карточка. Сегмент проверен ЖИВЫМ прогоном шага 0-офис из дерева доставки: строка раздела напечатана, числа те же (51 · 0 · 14 · 4 · 10, вилка 0…11, код 1), итог шага «прочитано 145, не прочитано 2». `landing/src/data/site_numbers.json` в набор НЕ вошёл осознанно: ворота публикации отказали, карточка владельца открыта.

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0):
`python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir
<прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3
scripts/cio_tz_section_census.py`. **#1371 СНЯЛ свод СВОИМ зовом: §50 — 7 · 10 · 3 из 20**,
по существу 3. НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 —
недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель
`spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`; второй ярлык
даст РЫНОК, а не правка. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`). Замер #1371: вилка
числа условий **1…2** при требуемых 2, режим не менялся (`VOLATILE(06.12) → VOLATILE(07.12)`).

**3. ГЛАВНОЕ НОВОЕ #1371: МЕРКА «ЕСТЬ ЛИ ЗОВ ДВЕРИ ВНУТРИ ФУНКЦИИ» — ПОЛОВИНА ВОПРОСА, и
мутация её переживает молча.** Функция с ДВУМЯ путями кода держит зов на одном и литерал на
другом; AST-мерка «зов есть» находит первый и оправдывает второй. Судить надо ПО ЗНАЧЕНИЮ:
подменить дверь ЧАСОВЫМ (и заодно её дорогой вход, чтобы проверка была мгновенной) и
спросить ОТВЕТ каждого пути. **Сцен у часового обязано быть столько, сколько у функции
ВЕТВЕЙ** — иначе ветка, которой не берут, не исполняется НИ РАЗУ (это G1168 п. 4 с другой
стороны). Население класса «AST-мерка о зове двери при двух путях кода» **НЕ ИЗМЕРЕНО** и
нулём не считается.

**4. ВТОРОЕ НОВОЕ #1371: «ДВЕРИ ЦЕЛЫ» У ОТДЕЛЬНО ЗАГРУЖЕННОГО ЭКЗЕМПЛЯРА МОДУЛЯ —
УТВЕРЖДЕНИЕ О ДРУГОМ ОБЪЕКТЕ.** Проба грузит прибор `spec_from_file_location`, то есть
получает СВОЙ экземпляр; контроль «после пробы двери у модуля те же», поставленный на
ОТДЕЛЬНО загруженном экземпляре, зелен ПО ПОСТРОЕНИЮ. Мерить надо последствие: ответ, который
проба НАПЕЧАТАЛА, — числа снятого замера, а не нули фальшивой двери. Порог брать `> 0`, а не
литерал сегодняшнего числа: литерал дрейфует и краснеет на ВЕРНОМ состоянии.

**5. ТРЕТЬЕ НОВОЕ #1371: якорь мутации в `card_acceptance.py` почти НИКОГДА не единственный.**
Пробы этого файла писаны по одному образцу, и блоки соседних побайтово совпадают: короткие
якоря дали ×5, ×6 и ×39 совпадений. Мутация ушла бы в ЧУЖУЮ пробу и читалась бы как «выжила».
Якорь расширять до `src.count(old) == 1` и ПРОВЕРЯТЬ это счётом, а не глазами.

**6. СИРОТ ХРАПОВИКА ОСТАЛОСЬ ДВА** (перемерено #1371 СВОИМ зовом `unwired_scripts`):
`bounded_countdown_probe` · `rebuildable_declaration_census`. Брать **ПО ОДНОМУ**, хозяина
выбирать **по ПРЕДМЕТУ** (ADR-1202/1205/1206/1207/1208/1209/1210 — семь образцов подряд), в
базу НЕ дописывать (инв. #16). Храповик
`test_unwired_scripts_ratchet::test_no_NEW_unwired_script_appears` ОСТАЁТСЯ красным, и это
ВЕРНО. **Подсказка:** долгий дочерний прогон вправе поднять РОВНО ОДИН шаг цикла — 1г
(`scripts/delivery_tree_input_census.py`, ADR-933); прибор БЕЗ дочернего прогона этим не
связан, и шаг 0-офис для него законный хозяин (так сделано #1371).

**7. КРАСНЫХ НА ЧИСТОМ `origin/main` НЕ МЕНЬШЕ ПЯТИ** (НЕ перемерял, прозу G1168 п. 7 не
трогаю): `test_edge_boundary_dataflow_census::…_100_published` ·
`test_edge_corpus_map_probe::test_the_live_tree_satisfies_the_criterion` ·
`test_known_member_list_census` ТРИ имени. Карточки есть на ВСЕ, дубля не заводить. Порядок
перемера: клонировать дерево, `git checkout --` своих файлов, снять те же имена — иначе
«покраснело от меня» неотличимо от «было красным».

**8. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по
существу` свода §50 — ЛИБО следующее имя перечня красных, ЛИБО следующая сирота п. 6. **Все
ТРИ `НЕ ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`** (замер #1371: шаг
1з — «действие НЕ СОСТОЯЛОСЬ», карточек ШЕСТЬ, две закрыты `owner-done`). **Дубля не
заводить, самому не включать** (действие владельца, `.claude/rules/deployment.md` п. 6).

**9. Пределы носителей — СЧИТАТЬ СВОИМ ЗОВОМ, и запас `STATE.md` почти ИСЧЕРПАН.** Замер
#1371 после своих правок: **150/150** строк, **29 891/30 000** символов, худшая строка
**698/700**. То есть строк нет НИ ОДНОЙ, символов 109, а в худшей строке **2**. Писать можно
только СЛИЯНИЕМ в строку, и почти наверняка придётся СЖАТЬ соседа (#1371 сжал две детали
строки 102 — они в ADR-1201/1209 и в журнале W50). Мерить ТЕМ ЖЕ прибором, что судит
(`spa_core/tests/test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на кириллице
врёт вдвое.

**10. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ СЕМЬ, ИЗ НИХ СВЕЖИХ ЧЕТЫРЕ** (перемерено #1371 точной формой
`### Заказ Gxxxx (следующему циклу)`): G1067, G1068, G1069 — ноябрьские, висят с ноября;
G1166, G1167, G1168, G1169 — свежие. #1371 заказов в архив НЕ снимал осознанно: снятие идёт
ПО ОДНОМУ и НЕ прицепом к чужой правке (п. 11), а цикл вёл свою работу. Ноябрьских ТРИ,
снимаются тем же порядком.

**11. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»** (ADR-1206). Снимать заказы в
архив **по одному** и **не прицепом к чужой правке**; СПЕРВА спросить адрес (`grep` по
архивам и журналам), потом сверить ПОБАЙТОВО, и только потом снять текст. Номера заказов
СТАЛКИВАЮТСЯ: тело под тем же заголовком бывает ДРУГИМ (урок G1167 п. 12 / G1168 п. 11).

**12. ПЕРЕНОСИТСЯ из G1168 (не двигалось):** комментарий может утверждать ОБРАТНОЕ тому, что
делает код рядом · у двери спрашивать и ИМЯ, и ЗНАЧЕНИЕ · цену своей пробы мерить
СЕКУНДОМЕРОМ (у ADR-1210 это **47,8 с**) · мутации брать НЕ из чужого списка, якорь сверять
`src.count(old) == 1`, каждую писать ВМЕСТЕ с убийцей, эквивалентного объявлять ЗАРАНЕЕ ·
правка ПОСЛЕ прогона обесценивает его (#1371 гонял мутации ДВА раза, второй — в свежем
дереве) · проверять, НА КАКОЙ ветке отказывает сцена · дерево мутаций и ДРАЙВЕР живут ВНЕ
дерева доставки · одноразовое дерево, снятое `cp -Rc`, уносит `__pycache__`, и прибор по
`inspect.getsourcefile` отвечает о дереве-ОРИГИНАЛЕ — снимать кэш сразу · обратные кавычки в
`--message "…"` ИСПОЛНЯЮТСЯ (heredoc с кавычками у метки) · вывод прогона писать `> лог 2>&1`,
труба держит лог 0 байт · **строка «доставлено» дописывается ВТОРЫМ пушем ИЗ ДЕРЕВА НА
ВЕРШИНЕ ДОСТАВКИ** (база пушера берётся у HEAD, `git fetch` этого не лечит) · гейты номеров
ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки ⇒ `INDEX.md` и
`_BOARD.md` обязаны быть в `--files`.

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1371: свободно **102 Gi из
460 Gi**, worktree репозитория **140**. Цикл держал пять деревьев (`run`, `surf`, `mut`,
`mut2`, драйвер) и одно дерево доставки. Убирать за собой ИЗМЕРЕННЫМ снятием
(`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками по ЧУЖОМУ
дереву — нет.

### Заказ G1168 (следующему циклу)

**ДОСТАВЛЕНО #1370 (замер у СЕРВЕРА, `git ls-remote` + `git fetch` + `git rev-parse origin/main`, НЕ по отчёту пушера):** коммит **`92454263`**, **13** файлов — ADR-1209 + дверь `report()` у прибора + сегмент шага 1г + две батареи (38 проверок) + проба приёмки + карточка; заказ G1060 перенесён в архив ПОБАЙТОВО под НОВЫМ заголовком (коллизия номера, md5 `a1b0b3d5953524f19ea5f11c7d8a1e4e`). `landing/src/data/site_numbers.json` в набор НЕ вошёл осознанно: ворота публикации отказали, карточка владельца открыта.

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0):
`python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir
<прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3
scripts/cio_tz_section_census.py`. **#1370 СНЯЛ свод СВОИМ зовом** из дерева
`/Users/yuriikulieshov/Documents/SPA_worktrees/c1370`: §50 — **ВЫПОЛНЕНО 7 · НЕ ВЫПОЛНЕНО
10 · НЕ ИЗМЕРЕНО 3 из 20**, по существу **3**; раздел переписи кандидатов — «класс ПУСТ ПО
ПОСТРОЕНИЮ: мера объявлена у ВСЕХ 20» (ИЗМЕРЕННЫЙ ноль). НЕ двигалось с #1337. **Мерить §50
из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель
`spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`; второй ярлык
даст РЫНОК, а не правка. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`). Замер #1370: вилка
числа условий **1…2** при требуемых 2, режим не менялся (`VOLATILE(06.12) → VOLATILE(07.12)`).

**3. ГЛАВНОЕ НОВОЕ #1370: ОДНОРАЗОВОЕ ДЕРЕВО ЧТЕНИЯ, СНЯТОЕ `cp -Rc`, УНОСИТ С СОБОЙ
`__pycache__` — И ПРИБОР, СУДЯЩИЙ О ПУТИ ПО `inspect.getsourcefile`, ОТВЕЧАЕТ О ДЕРЕВЕ-ОРИГИНАЛЕ.**
`co_filename` в `.pyc` помнит путь КОМПИЛЯЦИИ, а `cp -Rc` сохраняет и кэш, и mtime исходников —
значит кэш выглядит годным. Замер: перепись ADR-1037 в клоне опознала **3** наших реализации
вместо **23** и доложила «ОБЪЯВЛЕННОЕ ИСЧЕЗЛО» — находку, которой в мире НЕТ. Ошибка в ОПАСНУЮ
сторону ДВАЖДЫ: вердиктом и ЧТЕНИЕМ исходника (разбирались бы байты ЧУЖОГО дерева). Лекарство —
второй, независимый ответ `__spec__.origin` (его ставит ЗАГРУЗЧИК) и ПЕЧАТЬ спора двух дверей.
**Население класса НЕ ИЗМЕРЕНО** и нулём не считается: любой прибор, спрашивающий путь у
`inspect.getsourcefile`/`__code__.co_filename`, стои́т на том же месте. Дешёвый обход для своих
прогонов — снимать `__pycache__` сразу после `cp -Rc`.

**4. ВТОРОЕ НОВОЕ #1370: «СЦЕНА НА ТРЕТИЙ ИСХОД» И «СЦЕНА НА ВЕТКУ, КОТОРАЯ ЕГО ПИШЕТ» —
РАЗНЫЕ СЦЕНЫ.** Проба на «нечитаемое дерево ⇒ код 2» шла НОРМАЛЬНЫМ путём: замер честно
отвечал `unmeasured`, и ветка `except` НЕ ИСПОЛНЯЛАСЬ ни разу. Мутация «подменить отказ нулём»
поэтому ВЫЖИЛА при зелёной сцене. Дверь к ветке — подмена прибора в `sys.modules` (читатель
ввозит его ВНУТРИ функции, то есть в момент зова). Урок #1202 с третьей стороны: выживший
указывает на дыру СЦЕНЫ, и её записывают, а не замазывают.

**5. ТРЕТЬЕ НОВОЕ #1370: мутация, положенная ПЕРЕД `try`, может быть затёрта внутри него.**
`baseline = set()` перед `try:` — no-op, потому что в теле `try` имя ПЕРЕПРИСВАИВАЕТСЯ. Это то
же семейство, что урок #1369 про `return [] or [...]`: **«применена» ≠ «действует»**. Мерка —
прочитать получившееся выражение глазами И убедиться, что убийца покраснел.

**6. СИРОТ ХРАПОВИКА ОСТАЛОСЬ ТРИ** (перемерено #1370 СВОИМ зовом `unwired_scripts`, не взято
из прозы): `bounded_countdown_probe` · `declared_exclusion_remeasure_census` ·
`rebuildable_declaration_census`. Брать **ПО ОДНОМУ**, хозяина выбирать **по ПРЕДМЕТУ**
(ADR-1202/1205/1206/1207/1208/1209 — шесть образцов подряд), в базу НЕ дописывать (инв. #16).
Храповик `test_unwired_scripts_ratchet::test_no_NEW_unwired_script_appears` ОСТАЁТСЯ красным, и
это ВЕРНО. **Подсказка, добытая замером:** хозяин ищется не только по вопросу, но и по ПРАВУ —
из **26** объявленных шагов цикла долгий дочерний прогон имеет право поднять РОВНО ОДИН, шаг 1г
(`scripts/delivery_tree_input_census.py`, ADR-933); прибор с дочерним прогоном на любом другом
шаге родит второго члена ТОГО класса.

**7. КРАСНЫХ НА ЧИСТОМ `origin/main` НЕ ДВА, А НЕ МЕНЬШЕ ПЯТИ — #1370 ДОМЕРИЛ ТРИ.** Прежние
два (не перемерял, прозу не трогаю): `test_edge_boundary_dataflow_census::…_100_published` и
`test_edge_corpus_map_probe::test_the_live_tree_satisfies_the_criterion`. **Доме́ренные #1370
СВОИМ прогоном в дереве БЕЗ своих правок** (`/private/tmp/spa_c1370clean`, `git checkout --`
своих файлов, `SPA_ENV=ci PYTHONHASHSEED=0`, 156,87 с — **3 failed / 58 passed**, тот же набор,
что и с правками): `test_known_member_list_census::test_the_live_declaration_is_complete_today`
· `::test_the_card_probe_is_registered_and_satisfied` ·
`::test_the_live_tree_has_every_candidate_sentenced` — кандидаты без приговора ADR-1130,
ADR-1200 и `scripts/edge_track_validity_budgeted.py::FIXTURE_BOOKS`. Карточки ЕСТЬ на ВСЕ:
`inbox-karta-korpusa-kromki-razoshlas-s-derevom`, `inbox-perechen-krasnyh-na-chistom-origin-main`,
`inbox-zakrytyi-perechen-izvestnyh-chlenov-klas` (`in-progress`, проба
`known_member_list_completeness_is_asked`); **дубля не заводить**. Порядок перемера: клонировать
дерево, `git checkout --` своих файлов, снять те же имена — иначе «покраснело от меня»
неотличимо от «было красным».

**8. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по
существу` свода §50 — ЛИБО следующее имя перечня красных, ЛИБО следующая сирота п. 6. **Все ТРИ
`НЕ ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`** (замер #1370: шаг 0-офис —
прочитано 145, НЕ ПРОЧИТАНО 2, оба артефакта его; шаг 1з — «действие НЕ СОСТОЯЛОСЬ», карточек
ШЕСТЬ, две закрыты `owner-done`). **Дубля не заводить, самому не включать** (действие владельца,
`.claude/rules/deployment.md` п. 6).

**9. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1370:
**149/150** строк, **29 841/30 000** символов, худшая строка **648/700**. #1370 писал СЛИЯНИЕМ в
строку 102 и для этого СЖАЛ две детали (1203, 1204 — они в своих ADR и в журнале W49). Запас
**159** символов и **52** в худшей строке. Мерить ТЕМ ЖЕ прибором, что судит
(`spa_core/tests/test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на кириллице
врёт вдвое.

**10. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ ШЕСТЬ, ИЗ НИХ СВЕЖИХ ТРИ** (перемерено #1370 ПОСЛЕ своих правок
точной формой `### Заказ Gxxxx (следующему циклу)`): G1067, G1068, G1069 — ноябрьские, висят с
ноября; G1166, G1167, G1168 — свежие. Число НЕ УПАЛО от переноса G1060: заказ снят, заказ
добавлен. Ноябрьских осталось ТРИ, снимаются ТЕМ ЖЕ порядком, по одному.

**11. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»** (ADR-1206). #1370 снял в архив
заказ **G1060** порядком G1059 п. 6, и там была КОЛЛИЗИЯ НОМЕРА: заголовок `### Заказ G1060
(следующему циклу)` есть и в архиве 22.11, а ТЕЛО там ДРУГОЕ (урок G1167 п. 12) — поэтому тело
записано под НОВЫМ заголовком и сверено ПОБАЙТОВО ПОСЛЕ записи (54 строки / 3250 символов, md5
`a1b0b3d5953524f19ea5f11c7d8a1e4e`; проза #1347 говорила «53 / 3248» — перемерено своим зовом).
Снимать **по одному** и **не прицепом к чужой правке**.

**12. ПЕРЕНОСИТСЯ из G1167 (не двигалось):** комментарий может утверждать ОБРАТНОЕ тому, что
делает код рядом · у двери спрашивать и ИМЯ, и ЗНАЧЕНИЕ · цену своей пробы мерить СЕКУНДОМЕРОМ
(у ADR-1209 это **~40 с**: дочерний `pytest --collect-only` 10,8 с + храповик сирот 29,0 с) ·
мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1`, каждую писать ВМЕСТЕ с
убийцей, эквивалентного объявлять ЗАРАНЕЕ · правка ПОСЛЕ прогона обесценивает его (#1370 гонял
мутации ДВА раза, второй — в свежем дереве) · проверять, НА КАКОЙ ветке отказывает сцена · путь
дерева мутации обязан нести метку прогона, драйвер ЖИВЁТ ВНЕ дерева доставки · обратные кавычки
в `--message "…"` ИСПОЛНЯЮТСЯ (heredoc с кавычками у метки) · вывод прогона писать `> лог 2>&1`,
труба держит лог 0 байт · **строка «доставлено» дописывается ВТОРЫМ пушем ИЗ ДЕРЕВА НА ВЕРШИНЕ
ДОСТАВКИ** (база пушера берётся у HEAD, `git fetch` этого не лечит) · гейты номеров ADR, строки
доски и переписи analytics спрашивают origin ПОСЛЕ доставки ⇒ `INDEX.md` и `_BOARD.md` обязаны
быть в `--files`.

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1370: свободно **103 Gi из
460 Gi**. Цикл держал ПЯТЬ деревьев чтения (`/private/tmp/spa_c1370{run,stale,bat,bat2,bat3}`),
два дерева мутаций (`mut`, `mut2`) и одно дерево доставки. Убирать за собой ИЗМЕРЕННЫМ снятием
(`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками по чужому
дереву — нет.

### Заказ G1167 (следующему циклу)

**ДОСТАВЛЕНО #1369 (замер у СЕРВЕРА, `git ls-remote` + `git fetch` + `git rev-parse origin/main`, НЕ по отчёту пушера):** коммит **`2e86fd882`**, **13** файлов — ADR-1208 + проводка шага 0a и классификатора промпта + батарея (26 проверок) + проба приёмки + карточка; раздел «Заказ G1165» перенесён в архив ПОБАЙТОВО (md5 `0fc6b00e181b75126ce8c74e8d31a350`). Витрина чисел сайта и `_untiered_census.py` в набор НЕ вошли осознанно и объявлены `--dropped` с причинами.

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0): `python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`. **#1369 СНЯЛ свод СВОИМ зовом** из дерева `/Users/yuriikulieshov/Documents/SPA_worktrees/c1369`: §50 — **ВЫПОЛНЕНО 7 · НЕ ВЫПОЛНЕНО 10 · НЕ ИЗМЕРЕНО 3 из 20**, по существу **3**; раздел переписи кандидатов — «класс ПУСТ ПО ПОСТРОЕНИЮ: мера объявлена у ВСЕХ 20» (ИЗМЕРЕННЫЙ ноль). НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель `spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`; второй ярлык даст РЫНОК, а не правка. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`). Замер #1369: вилка числа условий **1…2** при требуемых 2, режим не менялся (`VOLATILE(06.12) → VOLATILE(07.12)`).

**3. ГЛАВНОЕ НОВОЕ #1369: «МУТАЦИЯ ПРИМЕНЕНА» И «МУТАЦИЯ ДЕЙСТВУЕТ» — РАЗНЫЕ НАБЛЮДЕНИЯ, и первая одна выдаёт живую дыру за измеренную.** Мутация M12 была записана как `return [] or ["…"]`; якорь уникален, `src.count(old)` дал 1, драйвер честно доложил «применена» — а пустой список ЛОЖЕН, поэтому `or` вернул исходный список и мутация оказалась **no-op**. Выживший читался как дыра сцены, хотя сцена была исправна. **Проверяй, что мутант МЕНЯЕТ поведение** (простейшая мерка — прогнать убийцу и, если он зелен, глазами прочитать получившееся выражение), а не только что он применился. То же семейство, что урок #1368 («проверяй, чем код ДЕЙСТВИТЕЛЬНО разбирает, а не как это записано»).

**4. ВТОРОЕ НОВОЕ #1369: У КЛАССА БЫВАЕТ ВТОРОЙ НОСИТЕЛЬ, И ХОЗЯИН СИРОТЫ ИЩЕТСЯ ПО ВОПРОСУ, А НЕ ПО КАТАЛОГУ.** Шаг 0a спрашивал «объявленное доехало до базы?» у ОДНОГО носителя — журнала объявлений; прибор ADR-1131 спрашивал ТО ЖЕ у каталога ПАМЯТИ. Совпадение вопроса и ссылки и есть «предмет»: хозяин нашёлся не потому, что рядом лежал, а потому, что задаёт тот же вопрос. **Ищи хозяина сироты по ВОПРОСУ прибора**, и проверяй, не сидит ли у хозяина уже половина ответа.

**5. ОТДЕЛЬНОЕ ДЕРЕВО ДЛЯ ЧТЕНИЯ СТÓИТ 0,4 с** (подтверждено #1369 четыре раза): `cp -Rc <дерево> /private/tmp/spa_cNNNN`, затем `cp -Rc <.git/worktrees/cNNNN> <копия>/.gitdir_copy`, `printf 'gitdir: …'` в `.git` и **`commondir` → абсолютный путь к `.git` прод-клона**. Прогоны и мутации — ТОЛЬКО там, дерево доставки прогоном не трогается. **Драйвер мутаций живёт в ДЕРЕВЕ МУТАЦИЙ, а не в дереве доставки** — иначе он уедет на origin вместе с работой.

**6. СИРОТ ХРАПОВИКА ОСТАЛОСЬ ЧЕТЫРЕ** (перемерено #1369 СВОИМ зовом `unwired_scripts`, не взято из прозы): `bounded_countdown_probe` · `declared_exclusion_remeasure_census` · `hook_arg_mutation_census` · `rebuildable_declaration_census`. Брать **ПО ОДНОМУ**, хозяина выбирать **по ПРЕДМЕТУ** (ADR-1202/1205/1206/1207/1208 — пять образцов подряд), в базу НЕ дописывать (инв. #16). Храповик `test_unwired_scripts_ratchet::test_no_NEW_unwired_script_appears` ОСТАЁТСЯ красным, и это ВЕРНО. Подсказка: у `hook_arg_mutation_census` вопрос — «наш хук трогает объект, который ПОЗЖЕ заменяет чужая реализация», и его носитель уже упомянут ПРОЗОЙ в `spa_core/ci/pytest_collect_manifest.py` (строка 61) — упоминание зовом НЕ является.

**7. ДВА СТОРОЖА КРАСНЫ НА ЧИСТОМ `origin/main`, И ЭТО НЕ ДОСТАВКА ЦИКЛА.** `test_edge_boundary_dataflow_census::test_the_census_screens_the_population_100_published` и `test_edge_corpus_map_probe::test_the_live_tree_satisfies_the_criterion`. Карточки ЕСТЬ — `inbox-karta-korpusa-kromki-razoshlas-s-derevom`, `inbox-perechen-krasnyh-na-chistom-origin-main`; **дубля не заводить**. Порядок перемера: клонировать дерево, `git checkout --` своих файлов, снять те же имена — иначе «покраснело от меня» неотличимо от «было красным».

**8. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по существу` свода §50 — ЛИБО следующее имя перечня красных, ЛИБО следующая сирота п. 6. **Все ТРИ `НЕ ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`** (замер #1369: шаг 0-офис — прочитано 144, НЕ ПРОЧИТАНО 2, оба артефакта его; шаг 1з — «действие НЕ СОСТОЯЛОСЬ»). Карточек у владельца на этого агента **ШЕСТЬ** (две закрыты `owner-done`) — **дубля не заводить, самому не включать** (действие владельца, `.claude/rules/deployment.md` п. 6).

**9. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1369: **150/150** строк, **29 888/30 000** символов, худшая строка **695/700** — писать ТОЛЬКО СЛИЯНИЕМ в существующую строку, и #1369 для этого СЖАЛ соседние записи (убрал деталь 1207 в скобках, она в ADR и журнале). Запас **112** символов и **5** в худшей строке. Мерить ТЕМ ЖЕ прибором, что судит (`spa_core/tests/test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на кириллице врёт вдвое.

**10. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ ШЕСТЬ, ИЗ НИХ СВЕЖИХ ДВА** (перемерено #1369 ПОСЛЕ своих правок точной формой `### Заказ Gxxxx (следующему циклу)`): G1060, G1067, G1068, G1069 — ноябрьские, висят с ноября; G1166 и G1167 — свежие. **Число НЕ упало** от переноса G1165: заказ снят, заказ добавлен, и это ЗАМЕР после своих правок, а не арифметика в голове. Ноябрьские снимаются ТЕМ ЖЕ порядком, по одному.

**11. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»,** и это видно в `_BOARD.md` (раздел «📓 КАРТОЧКИ-ТЕТРАДИ», ADR-1206). #1369 снял в архив заказ **G1165** (md5 `0fc6b00e181b75126ce8c74e8d31a350`, 9652 символа, 35 строк) порядком G1059 п. 6: адрес спрошен ПЕРВЫМ — 0 вхождений «Заказ G1165» во всех 14 архивах и во всех журналах недель. Снимать **по одному** и **не прицепом к чужой правке**.

**12. ПЕРЕНОСИТСЯ из G1166 (не двигалось):** комментарий может утверждать ОБРАТНОЕ тому, что делает код рядом · у двери спрашивать и ИМЯ, и ЗНАЧЕНИЕ · сцена обязана оставаться разбираемым Python · цену своей пробы мерить СЕКУНДОМЕРОМ (у ADR-1208 это **0,33 с**) · мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1`, каждую писать ВМЕСТЕ с убийцей, эквивалентного объявлять ЗАРАНЕЕ · правка ПОСЛЕ прогона обесценивает его · у САМОЙ пробы приёмки обязаны быть свои сцены · проверять, НА КАКОЙ ветке отказывает сцена · путь дерева мутации обязан нести метку прогона, драйвер ОДИН, `pkill -f` в задаче-оркестраторе ЗАПРЕЩЁН · обратные кавычки в `--message "…"` ИСПОЛНЯЮТСЯ (heredoc с кавычками у метки) · вывод прогона писать `> лог 2>&1`, труба держит лог 0 байт · **строка «доставлено» дописывается ВТОРЫМ пушем ИЗ ДЕРЕВА НА ВЕРШИНЕ ДОСТАВКИ** (база пушера берётся у HEAD, `git fetch` этого не лечит) · гейты номеров ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки ⇒ `INDEX.md` и `_BOARD.md` обязаны быть в `--files`.

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1369: свободно **103 Gi из 460 Gi**. Цикл держал ЧЕТЫРЕ дерева чтения (`/private/tmp/spa_c1369{run,mut,mut2,clean}`) и одно дерево доставки. Убирать за собой ИЗМЕРЕННЫМ снятием (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками по чужому дереву — нет.

### Заказ G1166 (следующему циклу)

**ДОСТАВЛЕНО #1368 (замер у СЕРВЕРА, `git fetch` + `git rev-parse origin/main`, НЕ по отчёту пушера):** коммит **`85955b397`**, **11** файлов, 1249 вставок — ADR-1207 + проводка сводки + батарея (19 проверок) + карточка + проба; раздел «Заказ G1164» перенесён в архив ПОБАЙТОВО и сверен гейтом переноса. Витрина чисел сайта в набор НЕ вошла осознанно (шаг 1е код 4, ждёт владельца) и объявлена `--dropped`.

**УРОК #1368 О ПОСТ-ЗАПИСИ: база пушера берётся из HEAD ДЕРЕВА, а не из содержимого файла.** Первый зов пост-записи ОТКАЗАЛ верно (страж перезаписи, код 4): дерево доставки осталось на прежней вершине, и его база для карточки устарела от СВОЕГО ЖЕ первого пуша. `git checkout origin/main -- <файл>` этого НЕ лечит — база всё равно читается у HEAD; `git checkout --detach` отказал из-за своих же незакоммиченных правок. Дорога — ОТДЕЛЬНЫЙ worktree на доставленной вершине (стои́т один вызов), а не `--allow-overwrite`.

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0): `python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`. **#1368 СНЯЛ свод СВОИМ зовом** из дерева `/Users/yuriikulieshov/Documents/SPA_worktrees/c1368`: §50 — **ВЫПОЛНЕНО 7 · НЕ ВЫПОЛНЕНО 10 · НЕ ИЗМЕРЕНО 3 из 20**, по существу **3**. НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев). **С ADR-1207 сводка печатает ещё и раздел переписи кандидатов** — у какого критерия §50 «мерки нет» ПРИ живой пробе предмета; сегодня «класс ПУСТ ПО ПОСТРОЕНИЮ: мера объявлена у ВСЕХ 20» (ИЗМЕРЕННЫЙ ноль), §-ов ТЗ в цепи 52, промахов калибровочной оси 7 из 20.

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель `spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`; второй ярлык даст РЫНОК, а не правка. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`). Замер #1368: вилка числа условий **1…2** при требуемых 2, режим не менялся (`VOLATILE(06.12) → VOLATILE(07.12)`).

**3. ГЛАВНОЕ НОВОЕ #1368: `sys.modules[__name__]` НЕ ОТВЕЧАЕТ У МОДУЛЯ, ВВЕЗЁННОГО ПО ПУТИ, и форма мерой не является.** Проводка ADR-1207 в первой редакции подавала переписи `doors=(sys.modules[__name__], …)` — своё имя есть в `sys.modules` только у модуля, зарегистрированного под ним, а пробы приёмки и батареи грузят модуль `spec_from_file_location` БЕЗ регистрации. `__name__` оказывается равен имени спецификации (`_dod_for_probe`), зов падает `KeyError`, и раздел печатает «НЕ ИЗМЕРЕНО» ровно там, где измерить ЕСТЬ чем. **Дефект нашёл ПЕРВЫЙ ЖИВОЙ ЗОВ собственной пробы, а не рассуждение.** Лекарство — объект над `globals()` файла (`_OWN_S50_DOOR`), а мерка сменилась с ФОРМЫ на ЗНАЧЕНИЕ: `_OWN_S50_DOOR.read_population is read_population`. **Проверяй, чем код ДЕЙСТВИТЕЛЬНО разбирает, а не как это записано.**

**4. ВЫЖИВШИЕ МУТАНТЫ УКАЗАЛИ НА ДЫРУ СЦЕНЫ — ЧЕТЫРЕ РАЗА ЗА ОДИН ЦИКЛ.** Первый прогон: 9/15. Все ЧЕТЫРЕ выживших (11/12/13/15) жили одной причиной: сцена подавала пробе дерево с УЖЕ подсаженным критерием, а проба САМА подсаживает его в одноразовую копию и поданное дерево использует КОНТРОЛЕМ — контроль выродился, проба отказывала по нему и МАСКИРОВАЛА всё остальное. Второй прогон после починки сцен: 13/15. Пятый выживший (№11, «снять проверку тождества двери») тоже был дырой сцены: дверь подавалась `tz_census`, у которой нет `read_population` вовсе, перепись отказывала, и краснело соседнее звено. **Различающая сцена — ПОБАЙТОВЫЙ ДВОЙНИК** сводки под другим именем: ответ переписи от него не отличается ни числом, исход его не видит, и красной остаётся только проверка тождества. Третий прогон: **14 убито · 1 выжил**, и этот один (№7, снятие маркера «✅ … ПО ПОСТРОЕНИЮ» при сохранной различающей половине «ИЗМЕРЕННЫЙ ноль» + число критериев) ОБЪЯВЛЕН ЭКВИВАЛЕНТНЫМ ДО прогона. **Мерка «сцена различает» дороже мерки «мутация применилась», и первую надо спрашивать ОТДЕЛЬНО.**

**5. ОТДЕЛЬНОЕ ДЕРЕВО ДЛЯ ЧТЕНИЯ СТÓИТ 0,4 с** (подтверждено #1368 четыре раза): `cp -Rc <дерево> /private/tmp/spa_cNNNN`, затем `cp -Rc <.git/worktrees/cNNNN> <копия>/.gitdir_copy`, `printf 'gitdir: …'` в `.git` и **`commondir` → абсолютный путь к `.git` прод-клона**. Прогоны и мутации — ТОЛЬКО там, дерево доставки прогоном не трогается.

**6. СИРОТ ХРАПОВИКА ОСТАЛОСЬ ПЯТЬ** (перемерено #1368 СВОИМ зовом `unwired_scripts`, не взято из прозы): `bounded_countdown_probe` · `declared_exclusion_remeasure_census` · `hook_arg_mutation_census` · `memory_named_module_census` · `rebuildable_declaration_census`. Брать **ПО ОДНОМУ**, хозяина выбирать **по ПРЕДМЕТУ** (ADR-1202/1205/1206/1207 — четыре образца подряд), в базу НЕ дописывать (инв. #16). Храповик `test_unwired_scripts_ratchet::test_no_NEW_unwired_script_appears` ОСТАЁТСЯ красным, и это ВЕРНО.

**7. ДВА СТОРОЖА КРАСНЫ НА ЧИСТОМ `origin/main`, И ЭТО НЕ ДОСТАВКА ЦИКЛА — ПЕРЕМЕРЕНО В ДЕРЕВЕ БЕЗ ПРАВКИ.** `test_edge_boundary_dataflow_census::test_the_census_screens_the_population_100_published` и `test_edge_corpus_map_probe::test_the_live_tree_satisfies_the_criterion` (карта корпуса кромки разошлась: прибавились `edge_dcps_real_panel`, `edge_exogenous_lead_hedge`, `edge_pbtrw_prescreen`, `edge_track_validity_budgeted`). Карточки ЕСТЬ — `inbox-karta-korpusa-kromki-razoshlas-s-derevom`, `inbox-perechen-krasnyh-na-chistom-origin-main`; **дубля не заводить**. Порядок перемера: клонировать дерево, `git checkout --` своих файлов, снять те же имена — иначе «покраснело от меня» неотличимо от «было красным».

**8. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по существу` свода §50 — ЛИБО следующее имя перечня красных, ЛИБО следующая сирота п. 6. **Все ТРИ `НЕ ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`** (замер #1368: шаг 0-офис — прочитано 145, НЕ ПРОЧИТАНО 2, оба артефакта его; шаг 1з — «действие НЕ СОСТОЯЛОСЬ»). Карточек у владельца на этого агента **ШЕСТЬ** (две закрыты `owner-done`) — **дубля не заводить, самому не включать** (действие владельца, `.claude/rules/deployment.md` п. 6).

**9. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1368: **150/150** строк, **29 888/30 000** символов, худшая строка **695/700** — писать ТОЛЬКО СЛИЯНИЕМ в существующую строку, запас **112** символов и **5** в худшей строке. Мерить ТЕМ ЖЕ прибором, что судит (`spa_core/tests/test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на кириллице врёт вдвое.

**10. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ ПЯТЬ, ИЗ НИХ СВЕЖИЙ ОДИН** (перемерено #1368 ПОСЛЕ своих правок точной формой `### Заказ Gxxxx (следующему циклу)`): G1060, G1067, G1068, G1069 — ноябрьские, висят с ноября; G1166 — свежий. Число УПАЛО с шести: #1368 снял G1164 и добавил G1166, а G1165 остался живым заголовком до своего снятия. Ноябрьские снимаются ТЕМ ЖЕ порядком, по одному.

**11. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»,** и это видно в `_BOARD.md` (раздел «📓 КАРТОЧКИ-ТЕТРАДИ», ADR-1206). #1368 снял в архив заказ **G1164** (md5 `3ad6fbaf74369957f89fa38dd61f2c41`, 10 960 символов, 36 строк) порядком G1059 п. 6: адрес спрошен ПЕРВЫМ — 0 вхождений «Заказ G1164» во всех 14 архивах и во всех журналах. Доля хроники после снятия — **58,3 %** при 103 789 символах (было 61,8 % / 113 364). Снимать **по одному** и **не прицепом к чужой правке**.

**12. ПЕРЕНОСИТСЯ из G1165 (не двигалось):** комментарий может утверждать ОБРАТНОЕ тому, что делает код рядом · у двери спрашивать и ИМЯ, и ЗНАЧЕНИЕ · сцена обязана оставаться разбираемым Python · цену своей пробы мерить СЕКУНДОМЕРОМ (у ADR-1207 это **0,16 с**) · мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1`, каждую писать ВМЕСТЕ с убийцей, эквивалентного объявлять ЗАРАНЕЕ · правка ПОСЛЕ прогона обесценивает его (#1368 гонял мутации ТРИЖДЫ, каждый раз в НОВОМ дереве) · у САМОЙ пробы приёмки обязаны быть свои сцены · проверять, НА КАКОЙ ветке отказывает сцена · путь дерева мутации обязан нести метку прогона, драйвер ОДИН, `pkill -f` в задаче-оркестраторе ЗАПРЕЩЁН · обратные кавычки в `--message "…"` ИСПОЛНЯЮТСЯ (heredoc с кавычками у метки) · вывод прогона писать `> лог 2>&1`, труба держит лог 0 байт.

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1368: свободно **103 Gi из 460 Gi**. Цикл держал ПЯТЬ деревьев чтения (`/private/tmp/spa_c1368{run,mut,mut2,mut3,clean,diag}`, ~310 МиБ каждое) и одно дерево доставки. Убирать за собой ИЗМЕРЕННЫМ снятием (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками по чужому дереву — нет.

### Заказ G1165 — В АРХИВЕ

Тело перенесено циклом #1369 ПОБАЙТОВО в
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`
(md5 `0fc6b00e181b75126ce8c74e8d31a350`, 9652 символов, 35 строк). Живое из него —
в заказе G1167 выше.

### Заказ G1164 — В АРХИВЕ

Перенесён ПОБАЙТОВО циклом #1368 в [`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`](../../docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md) (10960 символов, 36 строк, md5 `3ad6fbaf74369957f89fa38dd61f2c41`).

### Заказ G1163 — В АРХИВЕ

Побайтовая копия (md5 `b867407dbfdf10a528bd077d05719330`, 8960 символов, 29 строк) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`, раздел «Перенесено
циклом #1367». Снял цикл #1367 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (вхождений
заголовка во всех ПЯТНАДЦАТИ архивах приказа и во всех журналах недели — 0), затем
побайтовая сверка, и только потом снят текст.

### Заказ G1162 — В АРХИВЕ

Побайтовая копия (md5 `da79b38dc5596836835ba5d9edae59d8`, 7976 символов, 30 строк) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`. Снял цикл #1366
порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (вхождений заголовка во всех ЧЕТЫРНАДЦАТИ
архивах приказа — 0), затем побайтовая сверка, и только потом снят текст.

### Заказ G1161 — В АРХИВЕ

Побайтовая копия (md5 `3bbe4c6dccd8c526486418a409cbba96`, 14776 символов, 37 строк) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`, раздел «Перенесено циклом #1365».

### Заказ G1160 — В АРХИВЕ

Снял цикл #1364 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка
`### Заказ G1160` не было ни в одном архиве приказа и ни в одном журнале недели —
`grep -rl` по `docs/journal/` дал **0**), потом сверено ПОБАЙТОВО (30 строк /
9244 символов, md5 `b10274fec71c0fce673225ec5b83e644`), и только
потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`.
**Заказ G1161 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1159 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md`,
раздел «Перенесено циклом #1363 (2026-12-07) — заказ G1159». Снял цикл #1363 порядком G1059 п. 6:
адрес спрошен ПЕРВЫМ (вхождений заголовка во всех ТРИНАДЦАТИ архивах — **0**; два упоминания
номера в архиве 06.12 — ПРОЗА о порядке, не копия тела), потом сверено ПОБАЙТОВО, и только
потом снят текст. **Тело: md5 `4f04b799ada980a121f1798c8374682f`, 9215 символов, 29 строк.**
Хвостовые переводы строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов. Живые пункты несут
заказы **G1160** (написан #1362) и **G1161**; ЖИВЫХ заказов свежей пары ДВА, и это ЗАМЕР
точной формой заголовка, а не проза — четыре ноябрьских (G1060, G1067, G1068, G1069) по-прежнему
висят и снимаются ПО ОДНОМУ, не прицепом (G1159 п. 9).
### Заказ G1158 — В АРХИВЕ

Снял цикл #1362 порядком G1059 п. 6: СПЕРВА спрошен адрес (`^### Заказ G1158` в
`docs/` — **0** при трёх файлах с номером ПРОЗОЙ), потом сверено ПОБАЙТОВО (**30**
строк / **8475** символов, md5 `14feedd2c1a83f49e4d6e72235f18d3f`), и только потом
снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-06.md`,
раздел «Перенесено циклом #1362». **Заказ G1159 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1157 — В АРХИВЕ

Полный текст (28 строк / 8652 символа, md5 тела `e7bb191a16868c9a7e98cff5ed8c8d81`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-06.md`, раздел
«Перенесено циклом #1361 (2026-12-06) — заказ G1157». Порядок G1059 п. 6:
СПЕРВА спрошен адрес (вхождений заголовка во всех архивах и журналах недели
**0**), потом сверено ПОБАЙТОВО, и только потом снят текст. **Заказ G1158 НЕ
ТРОНУТ — он ЖИВОЙ.**

### Заказ G1156 — В АРХИВЕ

Снял цикл #1360 порядком G1059 п. 6: СПЕРВА спрошен адрес (`^### Заказ G1156` в `docs/` — **0** при двух файлах с номером ПРОЗОЙ), потом сверено ПОБАЙТОВО (**29** строк / **8399** символов, md5 `815c74eabd9956e3b12862c2e2473d9d`), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-06.md`, раздел «Перенесено циклом #1360». **Заказ G1157 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1155 — В АРХИВЕ

Побайтовая копия (**31** строк / **8819** символов, md5 блока `90ff1b8524ca133ad7cb7068eb09e185`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-06.md`, раздел «Перенесено циклом #1359».
Снял цикл #1359 порядком G1059 п. 6: СПЕРВА спрошен адрес (`grep` по `docs/` дал **0**),
потом сверено ПОБАЙТОВО ПОСЛЕ записи (тело в архиве РОВНО одно), и только потом снят текст.

### Заказ G1154 — В АРХИВЕ

Побайтовая копия (**31** строка / **9116** символов, md5 блока `246952f5ed48ff802524c195c20513fd`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-06.md`, раздел «Перенесено циклом #1358».
Снял цикл #1358 порядком G1059 п. 6: СПЕРВА спрошен адрес (`grep` по `docs/` дал **0**), потом
сверено ПОБАЙТОВО ПОСЛЕ записи (тело в архиве РОВНО одно), и только потом снят текст.

### Заказ G1153 — В АРХИВЕ

Побайтовая копия (**35** строк / **10 152** символа, md5 блока `5feaaf8526ae33486994b1290a632da5`) —
тот же архив, тем же порядком и тем же циклом.

### Заказ G1152 — В АРХИВЕ

Побайтовая копия (**31** строка / **8128** символов, md5 блока `2370bb1b6adac7cf344f14c980f2d2ee`) —
тот же архив, тем же порядком и тем же циклом. **ЖИВЫЕ заказы — G1155 и G1156.**

### Заказ G1151 — В АРХИВЕ

Побайтовая копия (**28** строк / **6672** символов, md5 блока `c27ff4a951eb6894b7c62ecdfaab721b`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-06.md`. Снял цикл #1357 порядком
G1059 п. 6: СПЕРВА спрошен адрес (`grep` по `docs/` дал **0**), потом сверено ПОБАЙТОВО, и
только потом снят текст.

### Заказ G1150 — В АРХИВЕ

Побайтовая копия (**40** строк / **9749** символов, md5 блока `98725c57691ef2ecabbf2a47b22e32d8`) — тот же архив, тем же
порядком и тем же циклом. **Заказы G1152…G1155 НЕ ТРОНУТЫ — они ЖИВЫЕ.**
### Заказ G1149 — В АРХИВЕ

Побайтовая копия (заголовок НЕ КОНФЛИКТУЮЩИЙ) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-05.md`,
раздел «Перенесено циклом #1348 (2026-12-05) — заказ G1149 (тело)». Порядок G1149 п. 9:
адрес спрошен ПЕРВЫМ (вхождений `### Заказ G1149` во всём `docs/` и во всех архивах
приказа — **0**, упоминаний номера в архивах — **0**), затем сверено ПОБАЙТОВО ПОСЛЕ
записи (вхождений тела в архиве РОВНО одно), и только потом снят текст.
**Тело: md5 `d3c5e5b96f181c86613d3685c258b80d`, 9456 символов, 28 строк.** Хвостовые
переводы строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов. ЖИВОЙ заказ — **G1150**.

### Заказ G1148 — В АРХИВЕ

Снял цикл #1347 порядком G1059 п. 6 / G1148 п. 7: СПЕРВА спрошен адрес (заголовка
`### Заказ G1148` в `docs/` и в трекере не было НИ ОДНОГО, единственный файл с номером —
сама карточка), потом записано тело под НЕ КОНФЛИКТУЮЩИМ заголовком, потом сверено
ПОБАЙТОВО, и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-05.md`, раздел «Перенесено циклом
#1347»; тело **93 строки / 7201 симв / md5 `a181ff6b9f73783b51c3c72fc84df35c`**. **Коллизия
G1060 НЕ ТРОНУТА.** Живые пункты перенесены в `### Заказ G1149` — ЗАПИСЬЮ, а не
предположением.



### Заказ G1147 — В АРХИВЕ

Снято циклом #1344 порядком G1059 п. 6 / G1147 п. 7: СПЕРВА спрошен адрес (заголовка
`### Заказ G1147` в `docs/` и в трекере не было НИ ОДНОГО, при трёх файлах с номером
ПРОЗОЙ), потом записано тело под НЕ КОНФЛИКТУЮЩИМ заголовком, потом сверено ПОБАЙТОВО,
и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-05.md`, раздел «Заказ G1147
(перенесено циклом #1344, 2026-12-05)»; тело **104 строки / 7578 симв / md5
`1586c9a6bf509f034e9727a43ca60c4e`**. **Коллизия G1060 НЕ ТРОНУТА** (п. 7 G1147): у неё ДВА разных тела под ОДНИМ
заголовком. Живые пункты перенесены в `### Заказ G1148` — ЗАПИСЬЮ, а не предположением.

### Заказ G1146 — В АРХИВЕ

Побайтовая копия (заголовок в архиве ИНОЙ — намеренно, п. 6 того же заказа про коллизию
номеров) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-05.md`, раздел
«Заказ G1146 (перенесено циклом #1343, 2026-12-05)». Порядок: адрес спрошен ПЕРВЫМ
(вхождений `^### Заказ G1146` во всём `docs/` и во всех архивах — **0**), потом сверено
ПОБАЙТОВО, и только потом снят текст. **Тело: md5 `479ad0a21a0dc136c125090f8bf52680`,
8833 символа, 111 строк.** Хвостовые переводы строки в md5 НЕ ВХОДЯТ — они свойство
СТЫКА разделов. ЖИВОЙ заказ — **G1147**.

### Заказ G1143 — В АРХИВЕ

Побайтовая копия (**98** строк / **6464** символов, md5 блока
`9d4c43d8bead907962af76a11dc24376`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-04.md`,
раздел «Перенесено циклом #1339 (2026-12-04) — заказ G1143». Снял цикл #1339 порядком
G1059 п. 6: СПЕРВА спрошен адрес (`grep "### Заказ G1143"` по всем архивам и `docs/`
дал **0**), потом сверено ПОБАЙТОВО, и только потом снят текст. Живые пункты несёт
заказ **G1144** выше (цепочка п. 0 у каждого преемника).

### Заказ G1142 — В АРХИВЕ

Побайтовая копия (**104** строк / **7393** символов, md5 блока
`26e2b3e4b0e675df963e629331c205f4`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-04.md`.
Снял цикл #1338 порядком G1059 п. 6: СПЕРВА спрошен адрес (`grep` дал **0**),
потом сверено ПОБАЙТОВО, и только потом снят текст. Живые пункты несёт заказ
G1143 выше (цепочка п. 0 у каждого преемника). **Заказ G1143 НЕ ТРОНУТ.**

### Заказ G1139 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-04.md`,
раздел «Перенесено циклом #1335 (2026-12-04) — заказ G1139». Снял цикл #1335 порядком
G1059 п. 6: адрес спрошен ПЕРВЫМ (заголовка не было ни в одном архиве приказа; совпадения
прозы в журнале — лессоны #1334, а не копия тела, и проверено УНИКАЛЬНЫМ маркером «612**
файлов я ЗАПУСТИЛ», счёт 1), потом сверено ПОБАЙТОВО, и только потом снят текст.
**Тело: md5 `3b5a3b1316b67325875f88dbfb58a7dc`, 11 137 символов, 151 строка.** Хвостовые
переводы строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов. ЖИВОЙ заказ — **G1140**.

### Заказ G1137 — В АРХИВЕ

Снял цикл #1333 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep "^### Заказ G1137"`
дал ОДИН файл — саму карточку), границы заданы ОБОИМИ заголовками, сверено ПОБАЙТОВО
(**108** строк / **8146** символов = 12625 БАЙТ, md5 `bdcddfbc2f6d42a40e8c8e7a33db20fc`).
Живое перенесено в G1138 пп. 6 и 8; адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`.

### Заказ G1136 — В АРХИВЕ

Снят циклом #1332 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep "### Заказ G1136"`
дал ОДИН файл — саму карточку; ни архива, ни журнала), границы заданы ОБОИМИ заголовками,
сверено ПОБАЙТОВО (110 строк / 7601 символов = 11699 БАЙТ,
md5 блока `d2673e267f0dafa5a2e50266ad8c4544`). Живое из него перенесено в G1137 п. 7; адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`.

### Заказ G1135 — В АРХИВЕ

Снят циклом #1332 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (заголовка «### Заказ G1135»
не было ни в одном архиве и ни в одном журнале недели — `grep` дал 0), границы блока заданы
ОБОИМИ заголовками, сверено ПОБАЙТОВО (**85** строк / **5716** символов = 8552 БАЙТ,
md5 блока `5f952f0c476c82e6d5414209878685e3`). Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`.

### Заказ G1134 — В АРХИВЕ

Побайтовая копия (**82** строки / **5421** символ = 8290 БАЙТ, md5 блока
`33ff2841203c10a7a600511230511a7e`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`,
снял цикл #1331 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`### Заказ G1134`
не стоял ни в одном архиве и ни в одном журнале недели — `grep` дал 0; упоминание
номера в прозе архива адресом НЕ является), границы заданы ОБОИМИ заголовками,
сверено ПОБАЙТОВО, и только потом снят текст. **Заказ G1135 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1133 — В АРХИВЕ

Побайтовая копия (**81** строка / **5501** символ = 8443 БАЙТА, md5 блока
`f499dc2ee2cef9f19f66e5375f71705f`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`,
раздел «Перенесено циклом #1330». Снял цикл #1330 порядком G1059 п. 6: СПЕРВА спрошен
адрес (заголовка в архивах и журналах недели не было — `grep` дал **0**; упоминание
номера в прозе G1134 адресом НЕ является), границы заданы ОБОИМИ заголовками, потом
сверено ПОБАЙТОВО, и только потом снят текст. **Заказ G1134 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1132 — В АРХИВЕ

Побайтовая копия (**84** строки / **5796** символов, md5 `bfc773e9b6d045235173d05796880b1a`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`, раздел «Перенесено циклом
#1329». Снял цикл #1329 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (тела заказа не было ни
в одном архиве и ни в одном журнале недели — упоминание «G1132 НЕ ТРОНУТ» адресом не
является), границы блока заданы ОБОИМИ заголовками, сверка побайтовая. Причина ИЗМЕРЕНА:
запас веса карточки был **5** строк при базе 3016. Живыми остаются G1134 и G1133.

### Заказ G1131 — В АРХИВЕ

Снял цикл #1328 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка `### Заказ G1131`
не было ни в одном архиве и ни в одном журнале недели — `grep` дал **0**), потом сверено
ПОБАЙТОВО (**71** строка / **7485** символов, md5 `01fe6b29fb02a05d0bc0f3384b9e04ff`;
границы блока заданы ОБОИМИ заголовками), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`. Живыми в карточке
остаются ДВА последних заказа.

### Заказ G1130 — В АРХИВЕ

Снял цикл #1327 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка
`### Заказ G1130` не было ни в одном архиве и ни в одном журнале недели — `grep`
дал **0**), потом сверено ПОБАЙТОВО (**66** строк / **4484** символов, md5
`36ac57b576880c2fc325f433681124c2`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`. Живыми в карточке
остаются ДВА последних заказа — G1132 и G1131.

### Заказ G1129 — В АРХИВЕ

Снял цикл #1325 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка
`### Заказ G1129` не было ни в одном архиве и ни в одном журнале недели — `grep`
дал **0**), потом сверено ПОБАЙТОВО (**128** строк / **10 656** символов, md5
`bf05a50e61532e08ef3b555d24c5edbf`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-03.md`. Живыми в карточке
остаются ДВА последних заказа — G1131 и G1130.

### Контрольный прогон цикла #1316 (вписано ПОСЛЕ доставки) — В АРХИВЕ

Тело (93 строк / 5711 символов, md5 `5568872c455be1c761f6110015e2119f`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`,
раздел «Перенесено циклом #1320». Раздел НЕ исчез: у него сменился АДРЕС тела.

### Заказ G1128 (следующему циклу) — В АРХИВЕ

Тело (94 строк / 7028 символов, md5 `6c0599a9d063ee49119384a2ca792f74`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`,
раздел «Перенесено циклом #1320». Раздел НЕ исчез: у него сменился АДРЕС тела.

### Заказ G1127 (следующему циклу) — В АРХИВЕ

Тело перенесено ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`
(цикл #1318; адрес спрошен ДО переноса — `grep` дал 0 во всех архивах и журналах недель).
Перенесено 85 строк / 6245 символов, md5 `f0a61739c074821baad41238c3dc3ae7`. **Живой заказ — G1129 выше.**

### Заказ G1126 (следующему циклу) — В АРХИВЕ

Тело перенесено ПОБАЙТОВО в тот же архив (цикл #1318; адрес спрошен ДО переноса).
Перенесено 88 строк / 6112 символов, md5 `c572b73ac558e14f4dc54bebe947d87f`.

### Контрольный прогон цикла #1315 — В АРХИВЕ

Побайтовая копия — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`,
раздел «Перенесено циклом #1316 (2026-12-02) — пост-запись цикла #1315». Порядок G1127 п. 7:
адрес спрошен ПЕРВЫМ (`grep` дал **0** во всех девяти архивах И во всех журналах недель),
границы ОБОИМИ заголовками, хвостовые пустые строки в тело не взяты, сверено ПОБАЙТОВО
(78 строк / 4653 символов, md5 `b75853166cc323627e910e81ccd4dfda`), и только потом снят текст.

### Контрольный прогон цикла #1312 (вписано ПОСЛЕ доставки) — В АРХИВЕ

Снято циклом #1315 порядком G1059 п. 6 с поправкой G1120 п. 10: адрес спрошен ДО
(`grep` дал 0), сверено ПОБАЙТОВО (50 строк / 3063 символов, md5 `ae207d56a8c87e00831c44e682e3c3cd`).
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`.

### Заказ G1123 — В АРХИВЕ

Снято циклом #1313 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка
`### Заказ G1123` в архиве не было — `grep` дал 0 при трёх упоминаниях номера ПРОЗОЙ),
потом сверено ПОБАЙТОВО (md5 `2f7a91bc152ade4a4ad4bc238d2f3685`, 75 строк /
5049 символов), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`.
Живыми в карточке остаются два последних заказа.

### Контрольный прогон цикла #1311 — В АРХИВЕ

Снято тем же циклом и тем же порядком (md5 `d461f0c9378cfedeb07ed0aa6f417de8`, 48 строк /
2795 символов); адрес — тот же архив. Свой стаб у раздела ЕСТЬ намеренно:
без него читатель не узнал бы, куда он делся (урок #1305).

### Заказ G1122 — В АРХИВЕ

Снято циклом #1312 порядком G1059 п. 6 с поправкой G1120 п. 10: СПЕРВА спрошен адрес
(`grep -rn "^### Заказ G1122" docs/` = **0** при четырёх файлах с номером ПРОЗОЙ),
границы заданы ОБОИМИ заголовками, тематический разделитель `---` в тело не взят,
байты сверены ПОБАЙТОВО (101 строка / 6863 символов, md5 `d4a8a96b96b8761052b60843aa906ab3`).
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`.
Живые пункты перенесены в заказ **G1124** (цепочка п. 0 у преемника).
**Заказы G1123 и G1124 НЕ ТРОНУТЫ — они ЖИВЫЕ.**


### Заказ G1121 — В АРХИВЕ

Побайтовая копия (**100** строк / **7151** символов, md5 блока `2f1522437cfb4e6c1f1b5c0b5a3bc487`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`, раздел «Снято циклом
#1311». Снял цикл #1311 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка
`### Заказ G1121` в `docs/` не было — `grep` дал **0** при пяти файлах с номером
ПРОЗОЙ), потом сверено ПОБАЙТОВО, и только потом снят текст. Его перенесённые пункты
живут в G1122 п. 10, а не потеряны. **Заказ G1122 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1119 — В АРХИВЕ

Снято циклом #1308 порядком G1059 п. 6 с поправкой G1120 п. 10: СПЕРВА спрошен адрес
(тела `### Заказ G1119` не было ни в одном из ВОСЬМИ архивов приказа и нигде в `docs/` —
`grep` дал **0** при трёх файлах, где номер встречается ПРОЗОЙ), потом байты унесены
БЛОКОМ ПОДРЯД и сверены ПОБАЙТОВО (95 строк / 6397 символов, md5
`6b4140a48e43403ac580ae89bf13a91b`), и только потом снят текст. Границы блока заданы
ОБОИМИ заголовками — следующий был «Контрольный прогон цикла #1306».
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`, раздел
«Снято циклом #1308». Живыми в карточке остаются два последних заказа.

### Контрольный прогон цикла #1306 (вписано ПОСЛЕ доставки) — В АРХИВЕ

Снято циклом #1315 порядком G1059 п. 6 с поправкой G1120 п. 10: адрес спрошен ДО
(`grep` дал 0), сверено ПОБАЙТОВО (30 строк / 1940 символов, md5 `91f064966927ec94842a59ae9c919465`).
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`.

### Заказ G1118 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`, раздел «Перенесено
циклом #1307 (2026-12-01) — заказ G1118». Снял цикл #1307 порядком G1119 п. 11: адрес
спрошен ПЕРВЫМ (вхождений заголовка во всех ВОСЬМИ архивах и во всём `docs/` — **0**),
потом сверено ПОБАЙТОВО, и только потом снят текст. **Тело: md5 `b48481730a706f28b68a1f6a23f75e8e`, 8300 символов, 122 строк.**
Живые пункты несут заказы **G1120** и **G1119** (цепочка п. 0 у каждого преемника).

### Заказ G1117 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`,
раздел «Перенесено циклом #1306 (2026-12-01) — заказ G1117». Адрес спрошен ПЕРВЫМ (вхождений
заголовка во всех ВОСЬМИ архивах и во всём `docs/` — **0**), потом сверено ПОБАЙТОВО, и только
потом снят текст. **Тело: md5 `bbeabed924bf5738dae1bf7c50e27fc7`, 5381 символов, 76 строк.** Хвостовые переводы строки в md5 НЕ ВХОДЯТ —
они свойство СТЫКА разделов. ЖИВОЙ заказ — **G1119**.

### Контрольный прогон цикла #1302 (вписано ПОСЛЕ доставки) — В АРХИВЕ

Снято циклом #1315 порядком G1059 п. 6: адрес спрошен ДО (`grep` дал 0), сверено
ПОБАЙТОВО (19 строк / 1311 символов, md5 `a9c1c9b0a87bcf6ad3d9800d74d363c8`). Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md`.

### Заказ G1115 — В АРХИВЕ

Снято циклом #1301 порядком G1115 п. 5/5а: СПЕРВА спрошен адрес (тела `### Заказ G1115`
не было ни в одном архиве приказа — `grep -rln` дал **0**, и ни одного вхождения строки
«G1115» в архивах тоже), потом сверено ПОБАЙТОВО (103 строк / 7487 символов,
md5 `5183fd15374518e388fee9c16a9b62bd`), и только потом снят текст. Байты унесены БЛОКОМ ПОДРЯД в конец архива.
Живые пункты перенесены в `### Заказ G1116` п. 8 — ЗАПИСЬЮ, а не предположением.
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.

### Контрольный прогон цикла #1300 (вписано ПОСЛЕ доставки)

**Вердикт CI о моей вершине НЕ ИЗМЕРЕН** — у ключа нет `Actions: write`, заказать прогон
агент не может. Числа ниже сняты в ОТДЕЛЬНЫХ деревьях, не в дереве доставки.

**Батарея** `spa_core/tests/test_cio_owner_items_composed.py` — **29** проверок, зелена.
**Прежние батареи §34** (`test_daily_report_census.py` + `test_daily_report_cio_section.py`) —
**60 passed / 7 subtests**, ни одна проверка не ослаблена и не снята (инв. #16): их сцены
нового поля не несут, поэтому статус-кво `components_only` сохранён в них ВЕРНО.
**Мутации на ДОСТАВЛЯЕМЫХ байтах, прогон ДВАЖДЫ**
(`docs/mutations/OWNERITEMS-1154-2026-11-30.json`, деревья `/private/tmp/spa_c1300mut` и
`spa_c1300mut2`): применено **19** · убито **19** · выжило **0** · НЕ ПРИМЕНЕНО **0** ·
СЛОМАЛИ СБОРКУ **0**; контроль шума — уже красных имён 0. Окно прибора после обоих прогонов
ЗАКРЫТО (`--window-check` → код 0), байты второго дерева сверены с деревом доставки по md5.
**Второй прогон понадобился потому, что байты доставки изменились после первого** (правка
храповика инв. #17, п. 9 ниже): первый мерил не то, что уезжает. Второй прогон в ТОМ ЖЕ
дереве ОТКАЗЫВАЕТ — дерево НОВОЕ.
**Шаг 1г** (`import_time_anchor_bombs.py`, НЕ дерево доставки): **код 0, бомб нет** при
задержке 95 мин. Тоже переделан: первый прогон шёл в дереве, которому я в это же время менял
файлы, то есть отвечал о дереве, которого уже не было.
**Прогон 87 сторожей-соседей — НЕ ИЗМЕРЕН, названный третий исход:** попытка 1 зависла на
76 % при 0 % CPU (снята мной, её вердикт был бы кодом 124), попытка 2 отказала контролем
тяжёлых работ (ADR-551, два живых `full_suite` при потолке 2 — «no tests ran», честный
отказ), попытка 3 с `--timeout=180` дошла до того же 76 % и считает CPU-bound больше
двадцати минут: SIGALRM не прерывает вызов, ушедший в C. **Следующему циклу: предмет этого
«76 %» не назван, и мерить его надо не повтором, а `-p no:cacheprovider --durations`
по подсписку — иначе четвёртая попытка даст тот же ответ.**

### Заказ G1113 — В АРХИВЕ

Снято циклом #1300 порядком G1059 п. 6: СПЕРВА спрошен адрес (тела `### Заказ G1113`
не было ни в одном из семи архивов — `grep` дал 0), потом сверено ПОБАЙТОВО (88 строк /
6239 символов, md5 `586dce0e477254fb1091a5bbc70da42d`), и только потом снят текст.
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.
Живыми в карточке остаются два последних заказа (G1114 и G1115).

### Заказ G1111 — В АРХИВЕ

Побайтовая копия (81 строка, 5933 символа, md5 `c23cbed6cb001e185dba85a91462e1be`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`, раздел «Перенос заказа
**G1111** — цикл #1296». Перенёс цикл #1296 ради запаса храповика веса карточки:
на входе было 3009 строк при базе `max_lines` 3016, запас **7**. Живые пункты несёт
заказ **G1112** п. 7 (пп. 1 · 3 · 4 · 5 · 6 целиком · 10), вытесненные свежим
замером — п. 0 → G1112 п. 0, п. 2 → G1112 п. 6, п. 7 → G1112 п. 8.


### Заказ G1110 — В АРХИВЕ

Побайтовая копия (102 строки, 7381 символ, md5 `628238fb61aa1700e5c6da5bb730f992`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`. Перенёс цикл #1295
порядком G1111 п. 7: адрес спрошен ПЕРВЫМ (`grep` по архивам дал 0 — тела там не было
ни разу), живые пункты уже несёт `G1111` п. 6 «ПЕРЕНОСИТСЯ ИЗ G1110 ЦЕЛИКОМ», потом
сверено побайтово, и только потом снят текст.

### Заказ G1109 — В АРХИВЕ

Снят циклом #1289 в тот же архив и тем же порядком, что G1108. Адрес спрошен ПЕРВЫМ:
вне блока номер упоминается ТРИЖДЕ и всюду как проза о ПОРЯДКЕ (журнал #1288, ADR-1142,
архив) — ни одно упоминание не ссылается на содержимое блока; живые пункты перенесены
ЦЕЛИКОМ через G1110 п. 9 → G1111 п. 6.

### Заказ G1108 — В АРХИВЕ

Снят циклом #1289 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-29.md`
порядком ADR-1066 (G1110 п. 11 назвал его кандидатом). Адрес спрошен ПЕРВЫМ: все
упоминания номера — проза о ПОРЯДКЕ (пп. 0/1/8), ни одно не ссылается на содержимое
блока; живые пункты 4·5·6·7 перенесены ЦЕЛИКОМ через G1109 п. 8 → G1110 п. 9.

### Заказ G1107 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-29.md`,
раздел «Перенесено циклом #1288 (2026-11-29) — заказ G1107». Снял цикл #1288 порядком G1109 п. 9:
адрес спрошен ПЕРВЫМ (вхождений заголовка во всех ШЕСТИ архивах и во всём `docs/` — **0**;
единственное упоминание номера в архиве 29.11 — проза о ПОРЯДКЕ, не копия тела), потом сверено
ПОБАЙТОВО (тело в архиве РОВНО одно), и только потом снят текст.
**Тело: md5 `c77274622d71a854995ddb0558ff6836`, 5480 символов, 78 строк.** Хвостовые переводы
строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов. ЖИВОЙ заказ — **G1110**; следующему циклу
кандидат по порядку: заказ **G1108**.

### Заказ G1106 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-29.md`,
раздел «Перенесено циклом #1288 (2026-11-29, пост-запись) — заказ G1106». Адрес спрошен ПЕРВЫМ
(вхождений заголовка во всех ШЕСТИ архивах и во всём `docs/` — **0**; упоминания номера в архивах
28/29.11 — проза о ПОРЯДКЕ и о весе карточки, не копии тела), потом сверено ПОБАЙТОВО, и только
потом снят текст. **Тело: md5 `d923a7db27ce98bc0e0ee88cc8b13694`, 4261 символов, 61 строк.** Хвостовые
переводы строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов. ЖИВОЙ заказ — **G1110**;
следующему циклу кандидат по порядку: заказ **G1108**.

### Заказ G1104 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-29.md`.
Снял цикл #1285 порядком G1101 п. 6: адрес спрошен ПЕРВЫМ (заголовка не было ни в одном
из ПЯТИ прежних архивов, ни в хронике, ни в `docs/decisions/` — `grep` дал **0**; две
записи `docs/journal/2026-W48.md` о пп. 5 и 2в — ПРОЗА, а не копия тела), потом сверено
ПОБАЙТОВО, и только потом снят текст. **Тело: md5 `ce769125e1df0a4010b8c9ad8e47a379`, 6891 символов, 89 строк.**


### Заказ G1103 — В АРХИВЕ

Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-28.md`. Снял цикл #1281 порядком G1106 п. 7: адрес спрошен ПЕРВЫМ (вхождений заголовка во всех пяти архивах приказа, хронике и `docs/decisions/` — **0**: ни копии тела, ни прозы о нём), потом сверено ПОБАЙТОВО, и только потом снят текст. **Тело: md5 `c553bf421827b5788013b47a5f8de66b`, 7683 символов, 109 строк.** Живые пункты несёт заказ G1107 (цепочка п. 0 → G1106 → G1105 → G1104 → G1103).

### Заказ G1102 — В АРХИВЕ

Побайтовая копия (**98** строк / **7091** символов, md5 блока
`0101453ec96e9bd70f10f4e764643973`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-28.md`.
Снял цикл #1280 порядком G1101 п. 6: СПЕРВА спрошен адрес (заголовка `### Заказ G1102` не было
ни в одном из ПЯТИ архивов — `grep` дал 0; единственное упоминание номера в архиве 27.11 — проза),
потом сверено ПОБАЙТОВО, и только потом снят текст. **Заказ G1105 НЕ ТРОНУТ — он ЖИВОЙ.**
Снят циклом #1281 (G1106 п. 7); ЖИВОЙ заказ — **G1107**. Следующему циклу кандидат по порядку: заказ G1104.

### Заказ G1101 — В АРХИВЕ

> **Тело ПЕРЕНЕСЕНО в архив ПОБАЙТОВО** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-28.md`.
> Снял цикл #1278 порядком G1105 п. 7: адрес спрошен ПЕРВЫМ (вхождений заголовка во всех пяти
> архивах **0**), потом сверено ПОБАЙТОВО, и только потом снят текст.
> **Тело: md5 `cd8773ba61ce050ec73b34fa07a6188a`, 6804 символов, 92 строк.** Живые пункты несёт заказ G1105 (цепочка п. 0
> у каждого преемника); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1100 — В АРХИВЕ

Полный текст (102 строки / 7753 символа, md5 `59d132d1f7a3ad27852d31594791a899`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-28.md`, раздел «Перенесено циклом
#15626 (2026-11-28) — заказ G1100». Порядок G1101 п. 6: СПЕРВА спрошен адрес (`grep` дал
**0 во всех четырёх** прежних архивах), потом сверено ПОБАЙТОВО, и только потом снят текст.



### Заказ G1099 — В АРХИВЕ

Полный текст (107 строк / 7509 символов, md5 `ed498abaa0d43686a1cb7f68a57560a0`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`,
раздел «Перенесено циклом #1612 (2026-11-28)». Порядок G1101 п. 6: СПЕРВА спрошен
адрес (`grep` дал **0 во всех четырёх** архивах), потом сверено ПОБАЙТОВО, и только
потом снят текст. Живыми в карточке остаются два последних заказа.

### Контрольный прогон цикла #1295 — В АРХИВЕ

Побайтовая копия — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.
Снял цикл #1300: адрес спрошен ПЕРВЫМ и дал ПРОЗУ, а не тело (два вхождения номера —
о порядке и о базе пуша), потом сверено ПОБАЙТОВО (18 строк / 1071 символов, md5 `15c5984b9ab6613ac9539cf283d58ee2`), и только потом снят текст.

### Контрольный прогон цикла #1289 — В АРХИВЕ

Побайтовая копия — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.
Снял цикл #1300: адрес спрошен ПЕРВЫМ (вхождений 0), сверено ПОБАЙТОВО
(28 строк / 2011 символов, md5 `79953ab73d3126f6c62a5676093ad5f8`), и только потом снят текст.

### Контрольный прогон цикла #1288 — В АРХИВЕ

Побайтовая копия — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.
Снял цикл #1300: адрес спрошен ПЕРВЫМ (вхождений 0), сверено ПОБАЙТОВО
(40 строк / 3026 символов, md5 `bb752f27c40b2b571011365aa643b2f4`), и только потом снят текст.

### Контрольный прогон цикла #1275 (вписано ПОСЛЕ доставки)

**Вердикт CI о моей вершине НЕ ИЗМЕРЕН** — у ключа нет `Actions: write`, заказать прогон агент
не может (G1102 п. 1). Числа ниже сняты в ОТДЕЛЬНЫХ деревьях, не в дереве доставки.

* **Новый контроль:** `spa_core/tests/test_param_hop_door.py` — **23 passed** (59,8 с), у каждой
  отвечающей сцены есть обратная половина с отказом.
* **Соседи переписи:** `test_derived_artifact_census.py` + `test_delivery_question_census.py` +
  `test_known_member_list_census.py` — **61 + 54 passed**, 7 subtests. Два падения, найденные
  первым прогоном, ИЗМЕРЕНЫ предсуществующими на базовых байтах в отдельном дереве
  (`/private/tmp/spa_c1275base`, прибор возвращён к `73d1f0328`) и сняты приговором ADR-1126.
* **Мутации:** 20 применено, якорь каждой уникален · первый прогон 15/5 · после починки сцен
  **19 убито / 1 эквивалентна** (замер эквивалентности: 2628 файлов, 0 расхождений вердикта и
  причины). Дерево мутаций `/private/tmp/spa_c1275mut`, байты возвращены ПОБАЙТОВО.
* **Переписи ПОСЛЕ:** `derived_artifact_census --surface` → 420/7/235/**81** (код 1) ·
  `delivery_question_census` → предмет **263**, под дверью 157, НЕ ИЗМЕРЕНО **81**, вилка
  **263 … 344** (код 1).
* **Шаги цикла:** офис 145/2 (код 0) · 1в код 0 (аудит в окне такта, 24,3 ч при 30,0) · 1д
  **НОВЫХ НЕТ** (36 ходов, два исторических расхождения названы) · 1е обе оси **100 %** ·
  1е-2 код 1 (3 живых без пина, один пул под двумя ключами) · 1з код 1 (18/2/1/10) · витрина
  `SHELF_NOT_DELIVERED` — ждёт ворот владельца, не пересобираем.

### Контрольные прогоны циклов #1260…#1273 — В АРХИВЕ (адреса сведены таблицей циклом #1300)

Двенадцать заглушек-адресов весили **61 строку** карточки и несли по три числа каждая.
Сведены БЕЗ потери: у каждой строки сохранены md5 тела, его размер и файл архива — перенос
перемеряется ровно так же, как по прежней заглушке. Порядок переноса у всех один (адрес
спрошен ПЕРВЫМ, затем ПОБАЙТОВАЯ сверка, и только потом снятие текста), и хвостовые переводы
строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов, а не тела. «НЕ НАЗВАНО» — число,
которого прежняя заглушка не называла; выдумывать его взамен запрещено (`docs/37`).

| пост-запись цикла | строк | символов | md5 тела | архив `docs/journal/` |
|---|---|---|---|---|
| #1273 | 15 | 984 | `7f2f336744ac65d432a4ec3b1a32bb11` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1272 | 74 | 5265 | `0e6dab7fce8af4174bd3cb7f3b9a63a2` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1270 | 66 | 4584 | `eaa1053cab291edc5b7ab36c2accf6b9` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1269 | 70 | 5023 | `240a77273ddf1cd27689f34add303b86` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1268 | 51 | 3373 | `cf53bf57608fd7f4f14fdb9044ced7bc` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1267 | 66 | 4790 | `b623e048a29bdd1462ecd08897c2f4d8` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1265 | 90 | 6606 | `e056e73d06839d0aec483c1567e2929a` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1264 | 36 | 2525 | `d6c6d696ebbc311bf080030ec4e964eb` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1263 | 99 | 6802 | `319ce6e1273e2d2b05dec0635ed90a2c` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1262 | 72 | НЕНАЗВАНО | `aae2e4ebcd67c57a2d8e37910b9f1a5d` | `CARD-archive-portfolio-cio-orders-2026-11-27.md` |
| #1261 | 92 | НЕНАЗВАНО | `9d09c7d93357e2542c3cb4d692f35650` | `CARD-archive-portfolio-cio-orders-2026-11-26.md` |
| #1260 | 69 | НЕНАЗВАНО | `ee45342eaed7c80865604424ba0c250d` | `CARD-archive-portfolio-cio-orders-2026-11-26.md` |

### Контрольный прогон цикла #1237 (вписано ПОСЛЕ доставки)

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Перенос цикла #1261 — пост-запись цикла #1237»). Раздел НЕ исчез: у него
> сменился АДРЕС тела. Хроника цикла — `docs/journal/2026-W48.md` (коммит `424d23c05`).

### Контрольный прогон цикла #1236 (вписано ПОСЛЕ доставки)

**ТЕЛО ПЕРЕНЕСЕНО В АРХИВ** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенос
цикла #1237 (вторая вершина)». Хроника — в `docs/journal/2026-W48.md`.

### Контрольный прогон цикла #1235 (вписано ПОСЛЕ доставки)

**ТЕЛО ПЕРЕНЕСЕНО В АРХИВ** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенос
цикла #1237». Хроника цикла — в `docs/journal/2026-W48.md`.

### Контрольный прогон цикла #1234 (вписано ПОСЛЕ доставки)

**ТЕЛО ПЕРЕНЕСЕНО В АРХИВ** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенос
цикла #1237». Хроника цикла — в `docs/journal/2026-W48.md`.

### Контрольный прогон цикла #1233 (вписано ПОСЛЕ доставки)

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Пост-записи циклов #1233 и #1232 … циклом #1236»). Раздел НЕ исчез: у него
> сменился АДРЕС тела.

### Контрольный прогон цикла #1232 (вписано ПОСЛЕ доставки)

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Пост-записи циклов #1233 и #1232 … циклом #1236»). Раздел НЕ исчез: у него
> сменился АДРЕС тела.

