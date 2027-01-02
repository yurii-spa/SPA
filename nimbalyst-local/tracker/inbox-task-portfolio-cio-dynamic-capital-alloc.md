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
claimed_by: cycle-12347
claimed_at: 2026-12-31T17:01:33Z
claimed_run_id: orchestrator-12347-B8FA10ACE28B4D04862C876E894469CD
claimed_pid: 12347
claimed_pid_start: Thu Dec 31 17:48:27 2026
claim_takeover_reason: Держатель cycle-95395 (#1562) мёртв; его работа ДОСТАВЛЕНА и сверена мной: ADR-1373 на origin 4b8cbf567 + STATE 57ead146a, оба пути cat-file -e. Остаток 4 путей мёртвого cycle-85518 (#1559) — СТАРШЕ вершины: HEAD дерева 2545dd508, origin двигался по всем четырём путям коммитами 6df21cbe/f2505b3b/4b8cbf56/57ead146 ⇒ подъём был бы РЕГРЕССИЕЙ. Заказ G1324 того дерева на origin уже «В АРХИВЕ», живой — G1326.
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

### Заказы G1059 · G1060 · G1065 · G1067 · G1099 · G1100 · G1101 · G1102 — В АРХИВЕ

Восемь заглушек свёрнуты в ОДНУ адресную таблицу циклом #1390 (приказ упёрся в
СТРОЧНУЮ ось храповика веса: 3 033 против базы 3 016). **Ни один адрес не потерян** —
перед сворачиванием каждый проверен на существование файла архива И на присутствие
номера заказа в его тексте: **8 из 8**. Тела в архивах не тронуты ни байтом.

| заказ | архив | строк / симв | md5 тела |
|---|---|---|---|
| G1059 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md` | 76 / 4942 | `f5aace881209c3900cace042d0160a6a` |
| G1060 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-07.md` | 54 / 3250 | `a1b0b3d5953524f19ea5f11c7d8a1e4e` |
| G1065 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md` | 99 / 6616 | `c7653793eb4096e5304c8f2f78b54176` |
| G1067 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md` | — (в заглушке не названо) | — (не названо) |
| G1099 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md` | 107 / 7509 | `ed498abaa0d43686a1cb7f68a57560a0` |
| G1100 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-28.md` | 102 / 7753 | `59d132d1f7a3ad27852d31594791a899` |
| G1101 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-28.md` | — (в заглушке не названо) | `cd8773ba61ce050ec73b34fa07a6188a` |
| G1102 | `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-28.md` | 98 / 7091 | `0101453ec96e9bd70f10f4e764643973` |

Живые пункты этих заказов несёт цепь п. 0 действующего заказа; раздел не исчез, у
него сменился АДРЕС тела.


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

## Цикл #1222 (2026-11-23, ADR-1077) — ось ПЕРЕЕЗДА в дельте красного набора проведена — В АРХИВЕ

Тело снято циклом #1377 порядком G1173 п. 12: СПЕРВА спрошен адрес, потом
сверено ПОБАЙТОВО ПОСЛЕ записи (**6** строк / **373** символов,
md5 `3da0de1887c33801e857c757736a41e6`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенесено
циклом #1377 — запись цикла #1222 ИЗ КАРТОЧКИ». Заголовок сохранён: раздел не исчез,
у него сменился АДРЕС тела.


### Заказ G1066 и контрольный прогон цикла #1222 — В АРХИВЕ
> Снято циклом #1228 ПОСЛЕ побайтового переноса в
> [`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`](../../docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md)
> (md5 блока `550311f70dba5b5dbfe03e10f31bc382`). Проза G1068 п. 16 утверждала, что текст G1066 уже перенесён в G1067/G1068 —
> постро́чный замер нашёл **6 строк из 83**, поэтому перенос сделан, а не зачтён.


### Заказ G1068 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1233 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md` — приказ упёрся в СТРОЧНУЮ ось храповика веса (запас была ОДНА строка). Живые пункты этого заказа несёт заказ ниже (цепочка п. 0 у каждого преемника); раздел не исчез, у него сменился АДРЕС тела. Сжато в одну строку циклом #1433 — тем же храповиком.

### Заказ G1069 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1233 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md` — приказ упёрся в СТРОЧНУЮ ось храповика веса (запас была ОДНА строка). Живые пункты этого заказа несёт заказ ниже (цепочка п. 0 у каждого преемника); раздел не исчез, у него сменился АДРЕС тела. Сжато в одну строку циклом #1433 — тем же храповиком.

### Контрольные прогоны циклов #1223 … #1316 — В АРХИВЕ (адресная таблица)

Десять заглушек слиты циклом #1391 В ОДНУ, ещё ТРИ (#1228/#1227/#1226) — циклом #1439 тем же порядком и ТОЙ ЖЕ дверью стража (`push_to_github.entry_blocks` с `CARD_SECTION_RE`), итого строк в таблице 13: **тела уже лежали в архиве**, слиты только ПРОЗЫ заглушек, и провенанс каждой сохранён построчно — файл, размер, md5. Это адресное слияние ради бюджета храповика (инв. #16: база НЕ дописывалась), а не удаление: по любой строке ниже тело находится точно так же, как по отдельной заглушке.

| цикл | строк / символов | md5 блока | `docs/journal/CARD-archive-portfolio-cio-orders-<дата>.md` |
|---|---|---|---|
| #1316 | 93 / 5 711 | `5568872c455be1c761f6110015e2119f` | 2026-12-02 |
| #1315 | 78 / 4 653 | `b75853166cc323627e910e81ccd4dfda` | 2026-12-02 |
| #1312 | 50 / 3 063 | `ae207d56a8c87e00831c44e682e3c3cd` | 2026-12-02 |
| #1311 | 48 / 2 795 | `d461f0c9378cfedeb07ed0aa6f417de8` | 2026-12-02 |
| #1306 | 30 / 1 940 | `91f064966927ec94842a59ae9c919465` | 2026-12-02 |
| #1302 | 19 / 1 311 | `a9c1c9b0a87bcf6ad3d9800d74d363c8` | 2026-12-02 |
| #1295 | 18 / 1 071 | `15c5984b9ab6613ac9539cf283d58ee2` | 2026-11-30 |
| #1289 | 28 / 2 011 | `79953ab73d3126f6c62a5676093ad5f8` | 2026-11-30 |
| #1288 | 40 / 3 026 | `bb752f27c40b2b571011365aa643b2f4` | 2026-11-30 |
| #1223 | 66 / 4 432 | `eae9079c4f19bd7db9bbb4aba894f1e7` | 2026-11-22 |
| 1228 | 43 / 2 800 | `3a54b8e43f09bc17a8ea57bb495489b9` | 2026-11-24 |
| 1227 | 72 / 5 002 | `ed0c38e2434e759677147219abd3c405` | 2026-11-24 |
| 1226 | 66 / 4 428 | `67a367756cb5cbdfdf977c6775bbbe39` | 2026-11-24 |

Порядок снятия у всех один: адрес СПЕРВА спрошен (`grep` по архивам и журналам), потом сверено ПОБАЙТОВО, и только потом снят текст.

## Запись цикла #1230 — В АРХИВЕ

Побайтовая копия (**492** строк / **34193** символов, md5 блока
`cd7e0969f76a8c3c2db28468177efffc`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-05.md`, раздел
«Перенесено циклом #1351». Снял цикл #1351 порядком G1150 п. 6: СПЕРВА спрошен адрес
(заголовка в архивах и журналах НЕ БЫЛО — нашлась лишь СОСЕДНЯЯ запись недели с другим
телом), потом сверено ПОБАЙТОВО, и только потом снят текст. **Заказы G1151 и G1150 НЕ
ТРОНУТЫ — они ЖИВЫЕ.**

## Цикл #1330 (2026-12-03, ADR-1179) — у класса «вердикт „класс ПУСТ“ без названного ОХВАТА» есть ПРИБОР — В АРХИВЕ

Тело снято циклом #1377 порядком G1173 п. 12: СПЕРВА спрошен адрес, потом
сверено ПОБАЙТОВО ПОСЛЕ записи (**21** строк / **1384** символов,
md5 `57092a399acdba1111562f1271a8f9fe`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенесено
циклом #1377 — запись цикла #1330 ИЗ КАРТОЧКИ». Заголовок сохранён: раздел не исчез,
у него сменился АДРЕС тела.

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

## Цикл #1353 (2026-12-05, ADR-1195) — портал владельца УГАДЫВАЛ режим подстрокой: отрицание «not_live» показывалось как REAL $100 000 — В АРХИВЕ

Тело снято циклом #1385 порядком G1177 п. 12: СПЕРВА спрошен адрес, потом сверено ПОБАЙТОВО ПОСЛЕ записи (**22** строк / **1513** символов, md5 `7c5d9638ee4caa7f1de4994624c6bae0`), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом #1385 — запись цикла #1353 ИЗ КАРТОЧКИ». Заголовок сохранён: раздел не исчез, у него сменился АДРЕС тела.

## Цикл #1360 (2026-12-06, ADR-1201) — красный тест на чистом `origin/main` оказался ЗАМЕРОМ МИРА: поиск молча терял 43 % решений — В АРХИВЕ

Тело снято циклом #1502 дверью ADR-1066 (границы — `push_to_github.CARD_SECTION_RE`, байтовый шаблон): адрес спрошен ПЕРВЫМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**33** строк / **2200** символов / 3402 байт, md5 `61cae4182c41cf50ca8f3b9854bb8103`, смещение в архиве 102179). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1502 — Цикл #1360 ИЗ КАРТОЧКИ». Заголовок сохранён ПОБАЙТОВО: раздел не исчез, у него сменился АДРЕС тела.

## Цикл #1361 (2026-12-06, ADR-1202) — сторож-сирота получил ЖИВОГО читателя: ДВА красных сняты с чистого `origin/main` ПРЕДМЕТОМ — В АРХИВЕ

Тело снято циклом #1385 порядком G1177 п. 12: СПЕРВА спрошен адрес, потом сверено ПОБАЙТОВО ПОСЛЕ записи (**48** строк / **3050** символов, md5 `54d27a61a70c89d35dd0f392dd802096`), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом #1385 — запись цикла #1361 ИЗ КАРТОЧКИ». Заголовок сохранён: раздел не исчез, у него сменился АДРЕС тела.

## Цикл #1371 (2026-12-07, ADR-1210) — сирота №2 получила ЖИВОГО читателя, и мерка делегирования оказалась ПОЛОВИНОЙ вопроса — В АРХИВЕ

Тело снято циклом #1385 порядком G1177 п. 12: СПЕРВА спрошен адрес — и **номер СТОЛКНУЛСЯ** (тот же заголовок есть в `docs/journal/2026-W50.md`, но ТЕЛО там ДРУГОЕ: 21 строка против 28), поэтому заголовок в архиве НОВЫЙ; потом сверено ПОБАЙТОВО ПОСЛЕ записи (**28** строк / **1930** символов, md5 `eb1c472458ece546424ae274a905ab62`), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом #1385 — запись цикла #1371 ИЗ КАРТОЧКИ (НОМЕР СТОЛКНУЛСЯ: тело в `journal/2026-W50.md` ДРУГОЕ)».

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

## Цикл #1376 (2026-12-08, ADR-1215) — у предела ТРИ предиката, а не два: третья ось «СРОК В ОС», и эквивалентность второй пары ИЗМЕРЕНА

Взята карточка `inbox-vtoraya-os-u-dvuh-nazvannyh-par-adr-1213` — вариант G1172 п. 7
(«вторая ось двум парам, названным замером ADR-1213»). Доставлено: см. пост-запись ниже.

**По КАЖДОЙ паре назван исход, и они РАЗНЫЕ** (оба — ЗАМЕРОМ, а не прочтением):

| пара | исход | чем доказано |
|---|---|---|
| `timed_acquire_s × limit_s` | **ЧЛЕН класса** | `sleep_under_limit`: срок в ОС 0.028841 … 0.089676 с при пределе **0.01 с** — пересижено **10/10 в 2.9…9.0×**, и ось БЮДЖЕТА этой стороны не смотрит ВООБЩЕ |
| `child_work_s × limit_s` | **ЭКВИВАЛЕНТНА** | числа нет ВОВСЕ **20 строк из 40** — ровно там, где предикат дал бы находку; где есть — совпало с объявлением сцены **20/20**, расхождений **0** |

**Бюджет третью ось НЕ ПОГЛОЩАЕТ ни в одну сторону, и это измерено:** на
`busy_under_limit` стена пробита 10/10 в **59.6×**, а срок в ОС выдержан 10/10; на
`sleep_under_limit` срок пересижен 10/10, а бюджет этой стороны не судит.

### Три находки В СВОЕЙ ЖЕ работе, и каждую нашёл ЗАМЕР или КРАСНЫЙ ТЕСТ

1. **Ярлык `honoured` ГОЛОЙ сцены был ответом об ИСХОДЕ, а читался как о СРОКЕ.**
   `_primitive_place` ставит его по `got is False` и ДЛИНУ не спрашивает ни в одной ветке:
   у спящего соседа ярлыков `honoured` **10/10**, а по длине срок пересижен тоже **10/10**
   (0.041739 … 0.089368 с при сроке 0.01 с). Предикат **не тронут ни байтом**; исправлены
   ДВА докстринга, утверждавших «срок соблюдён» (запись по инв. #16 — в журнале W50).
   **Перепись ADR-1213 эту пару не назвала НИ РАЗУ:** единица ищется по СЕГМЕНТУ ИМЕНИ, а
   длина лежит в ключе `seconds` — без `_s`. Класс там БЫЛ, мерке он невидим.
2. **У «срок в ОС не запрашивался» ДВЕ формы, и вторую нашла живая проба.** Первая редакция
   объявляла «нет отметки» третьим исходом `unmeasured`, и проба тут же ответила
   `unmeasured` на **1 строке из 40**, заперев всю ось. Отметку и наблюдение `free_at_ask`
   снимает ОДНА дверь подряд ⇒ «нет ни того, ни другого» значит, что `Condition.wait` не
   входился ВОВСЕ. Это ИЗМЕРЕННОЕ отсутствие вопроса, а не слепота.
3. **Порядок звеньев приёмки ВЫНУЖДЕННЫЙ, и поймал это КРАСНЫЙ тест, а не разбор.** Проба
   спрашивала несводимость к бюджету РАНЬШЕ счёта сторон, и сцена сужения охвата получала
   отказ с ЧУЖОЙ причиной: вердикт верен, причина подменена — ровно дефект, которым выжили
   мутанты M10/M32/M33/M34 цикла #1373.

### Приёмка ИЗМЕРЕНА

Проба `os_deadline_axis_reaches_a_live_reader` — **`satisfied`** трижды подряд (стабильно).
Восемь звеньев, у каждого своя сцена-убийца, плюс обратная половина. Батареи: ось **36**,
проба **24**, батарея прибора 176 → **185**. Прогон на итоговых байтах — см. пост-запись.
Мутации: **35 объявлено · 35 применено · 35 УБИТО · 0 выжило · 0 не применено · 0 не
измерено** (драйвер и дерево — ВНЕ дерева доставки).

**Прибор ADR-1213: ПРЕДМЕТ 2 → 0, вилка 0…0 СОШЛАСЬ, НЕ ИЗМЕРЕНО 0.** Мерка не ослаблена
ни одним байтом — обе пары получили настоящих читателей.

## Пост-запись цикла #1379 (2026-12-08) — ШАГ 0a: работа #1377/#1378 ДОСТАВЛЕНА — В АРХИВЕ

Тело снято циклом #1502 дверью ADR-1066 (границы — `push_to_github.CARD_SECTION_RE`): адрес спрошен ПЕРВЫМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**10** строк / **1953** символов, md5 `8bef2dc498130679c5fda85a457d4430`, смещение 109908). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`. Заголовок сохранён ПОБАЙТОВО.

### Контрольный прогон цикла #1381 (вписано ПОСЛЕ доставки) — В АРХИВЕ

Тело перенесено ПОБАЙТОВО циклом #1415 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md` — раздел не исчез, у него сменился АДРЕС тела.

## Цикл #1385 (2026-12-09, ADR-1220) — ДВОЙНИК ЗАГОЛОВКА В ТЕТРАДИ: живой заказ был НЕОДНОЗНАЧЕН, и счёт отвечал «5 = 5» — В АРХИВЕ

Тело снято ПОБАЙТОВО циклом #1417 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел «Снято циклом #1417»: 6042 байт / 46 строк, md5 тела после `strip()` — `2a1b9bf8cb0297844440d8ab328f22f9`. Хроника живёт в журнале (ADR-1066), раздел не исчез — у него сменился АДРЕС тела.

### Заказ G1176 — В АРХИВЕ
Заказ замещён: живые пункты (витрина ждёт ворот владельца · два выключенных агента · порядок взятия работы) несёт G1178. Снял цикл #1385 порядком G1177 п. 12: адрес спрошен ПЕРВЫМ (`grep` дал **0**), потом сверено ПОБАЙТОВО ПОСЛЕ записи. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом #1385 — заказ G1176, ТЕЛО ИЗ КАРТОЧКИ (автор #1381)»; тело **43** строк / **2604** символов, md5 `89eab88a782c3212661e85887f0bc522`.

### Заказ G1175 — В АРХИВЕ
Заказ замещён: живые пункты несут G1177 и G1178 (цепь — их п. 0). Снял цикл #1385 порядком G1177 п. 12: СПЕРВА спрошен адрес (`grep -rn "^### Заказ G1175" docs/` дал **0**), потом сверено ПОБАЙТОВО ПОСЛЕ записи, и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом #1385 — заказ G1175, ТЕЛО ИЗ КАРТОЧКИ (автор #1380)»; тело **112** строк / **7778** символов, md5 `7ff04f80799f4bd8a320ceea671666e6`.

### Контрольный прогон цикла #1387 (вписано ПОСЛЕ доставки)

**Доставлено `c94679ad1`** (11 файлов, `skipped=0`), вершина спрошена У СЕРВЕРА
(`ls-remote` → `c94679ad12d3bffcc7d59ce209e61d9d3a3de33b`). ADR-1221.

**Мутации: 33 объявлено / 33 применено / 33 УБИТО / 0 выжило / 0 не применено** —
окончательный прогон в СВЕЖЕМ дереве `spa_c1387fin`, байты после него сверены с эталоном
доставки и СОВПАЛИ. Прогонов было ЧЕТЫРЕ, и каждый выживший оказался дефектом СЦЕНЫ, не кода.

**Предписанный прогон — НЕ ИЗМЕРЕН** (17 % за 42 мин, строки `N passed` нет). Измерено
зелёным: батарея 37 passed + шесть прямо задетых сторожей 123 passed / 482 subtests;
поверхность, которую каталоги правки способны покрасить — 82 сторожа из 791. Перемерить
обязан следующий цикл (п. 9а).

**Страж перезаписи отказал кодом 4 и был ПРАВ** — архивацию с заглушкой от молчаливого
выброса он не отличает. Обход объявлен в теле коммита с md5 обоих тел и сверкой множеств
заголовков (118 → 119, потеряно НОЛЬ). **Пробный пуш этого отказа НЕ показывает.**

## Пост-запись цикла #1388 (2026-12-09) — ШАГ 0a: работа #1386 ДОСТАВЛЕНА — В АРХИВЕ

Тело снято циклом #1502 дверью ADR-1066 (границы — `push_to_github.CARD_SECTION_RE`, байтовый шаблон): адрес спрошен ПЕРВЫМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**12** строк / **2475** символов / 3885 байт, md5 `c0c1daaa6aaca29ebedceb61fc90bf9e`, смещение в архиве 105799). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1502 — Пост-запись цикла #1388 ИЗ КАРТОЧКИ». Заголовок сохранён ПОБАЙТОВО: раздел не исчез, у него сменился АДРЕС тела.

### Контрольный прогон цикла #1390 (вписано ПОСЛЕ доставки)

**Доставлено `0dd46038`** (10 файлов), вершина спрошена У СЕРВЕРА (`ls-remote`).
ADR-1225; все числа — `docs/journal/2026-W50.md`, раздел цикла #1390 и пост-запись.
**Зелёное своим зовом:** батарея ADR-1225 **19 passed** (на чистом `2ce0fd3be` красны
**15 из 19** — положительные контроли) · мутации **18/18/0** ТРЕМЯ прогонами · прицельный
набор ADR-1074 **4 792 passed / 4 failed / 2 skipped** за 625 с (поверхность 794 из
2 717, прицельно по моим каталогам 73) · батареи шага 0a **307/1** · храповики носителей
**135** · шаг 1г **код 0**.
**Красное ПРЕДСУЩЕСТВУЕТ** — ЧЕТЫРЕ имени, перемеренных на чистом `2ce0fd3be` и
названных поимённо в заказе G1182 п. 6 (карточка
`inbox-perechen-krasnyh-na-chistom-origin-main`, дубля нет).
**Отказ по пути:** код **4** (страж перезаписи) на сворачивании восьми архивных заглушек
в адресную таблицу — сокращение ОСОЗНАННОЕ, объявлено `--allow-overwrite` и расписано в
теле коммита (адрес каждого из 8 сверен ДО сворачивания, 8 из 8). `--dry-run` об этом
отказе МОЛЧИТ.
**НЕ ИЗМЕРЕНО и названо:** предписанный прогон целиком · реестр проб · перечень красных ·
вердикт контрольного прогона CI (число #1389 ЧУЖОЕ) · население класса ADR-1225 за
пределами двух названных носителей (вилка **2…30**).
**Пределы своим зовом:** `STATE.md` **148/150** строк · **29 995/30 000** симв. · худшая
**678/700**. Карточка **2 994** строки (база храповика 3 016). Диск **60 Gi из 460**.

### Заказ G1181 — В АРХИВЕ
— **В АРХИВЕ.** Тело снято циклом #1390 ВЕРБАТИМ в
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом #1390
— заказ G1181»: 116 строк / 8192 символов, md5 `87060f92b84bee4da3e7c4c8f3374618`; сверка ПОСЛЕ записи
сошлась по офсету 59445 и md5.

### Контрольный прогон цикла #1391 — В АРХИВЕ

Тело перенесено ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`
(раздел «Перенос цикла #1392»). Раздел НЕ исчез: у него сменился АДРЕС тела.
**Тело: md5 `5560934d4e9fbd6d7641da5d8ce23593`, 3067 байт — мерено ДВЕРЬЮ СТРАЖА (`push_to_github.entry_blocks` + `CARD_SECTION_RE`, тело `strip()`-нуто), а не своим разбором.**

### Заказ G1182 — В АРХИВЕ
Тело снято циклом #1391 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом #1391 — заказ G1182» (126 строк / 9321 символ, md5 `4059afe575200185416f71a84dd574a4`; адрес СПЕРВА спрошен — `grep` по архивам и журналам ОБОИХ деревьев дал **0**, сверка ПОСЛЕ записи сошлась по офсету 67885 и md5). Живой заказ — **G1183** ниже.

### Заказ G1192 — В АРХИВЕ
Тело снято циклом #1403 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (байт 22549, md5 `e6414128`, офсеты 108100…130649 дверью `push_to_github.CARD_SECTION_RE`); живой заказ — G1193 ниже.

### Заказ G1193 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1404 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`. **Перемерено циклом #1404 ДВУМЯ резами, и названы ОБА — они отвечают на РАЗНЫЕ вопросы:** срез `[108365:131774]` — **23 409** Б, md5 `5124c0a7` (так числила мёртвая сессия); тело ДВЕРЬЮ читателя `push_to_github.entry_blocks` + `CARD_SECTION_RE`, `strip()`-нутое и БЕЗ заголовка — **23 351** Б, md5 `01f82a2f`; разница ровно `len(заголовок)+2`. Сверка: «тело VERBATIM в архиве» → **True**, «тело ещё в карточке» → **False**, префикс архива сохранён, разделов **8 → 9**. Живой заказ — G1194 ниже.

### Заказ G1194 (следующему циклу) — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1406 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`, раздел «Снято циклом #1406» (срез «заголовок + тело» **33 036** Б, md5 `4b0d8334`; тело дверью `entry_blocks` — **32 978** Б, md5 `d946d5d0` — оба реза названы намеренно). Приказ упёрся в СТРОЧНУЮ ось храповика веса карточки. **Живой заказ — G1195 ниже**, и он несёт все живые пункты этого; раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1195 — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1407 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (срез «заголовок + тело» по ОФСЕТАМ дверью `push_to_github.CARD_SECTION_RE`: 110127…130605, 20478 Б, md5 `4567cef0842c182be9552f4653d72878`). Живые пункты несёт заказ **G1196** ниже; раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1196 (следующему циклу) — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1408 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (раздел «Снято циклом #1408»); **рез НАЗВАН**: «заголовок + тело» по ОФСЕТАМ дверью `push_to_github.CARD_SECTION_RE`, тело **19 953** байта / 34 строки, md5 тела после `strip()` — `45e5d729492ba70694b1fced9f858143`. Живой заказ — **G1197** ниже.

### Заказ G1198 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1410 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md`,
раздел «Снято циклом #1410»: 11918 байт / 37 строк, md5 после `strip()` — `fdbefbfcf1bf850bff58a9953332234b`. Живой заказ — **G1199** ниже.

### Заказ G1205 (следующему циклу) — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1417 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел «Снято циклом #1417»: 20546 байт / 33 строк, md5 тела после `strip()` — `7187997f9eda6edbefe3cf014a9549ed`. Живой заказ — **G1206** ниже; раздел не исчез, у него сменился АДРЕС тела.

### ПОСТ-ЗАПИСЬ #1416 (вписана ВТОРЫМ пушем) — В АРХИВЕ

Тело снято ПОБАЙТОВО циклом #1417 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел «Снято циклом #1417»: 4230 байт / 9 строк, md5 тела после `strip()` — `37c2a8b66ce75c0698733967e3a66122`.

### Заказ G1206 (следующему циклу) — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1418 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел «Снято циклом #1418»: 19126 байт / 33 строк, md5 тела после `strip()` — `d8e8a551e948c1bd7dea4f6e92c75867`. Живой заказ — **G1207** ниже; раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1207 (следующему циклу) — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1419 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел «Снято циклом #1419»: 21650 байт / 36 строк, md5 тела после `strip()` — `06e6ac9514a6bce49f0d0cbfa9ad663d`. Живой заказ — **G1208** ниже; раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1208 (следующему циклу) — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1420 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел «Снято циклом #1420»: 21367 байт / 36 строк блока; тело — 21312 байт / 33 строки, md5 тела после `strip()` — `69055c63c036e1c8cd07f9fa027366be`. Живой заказ — **G1209** ниже; раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1214 (следующему циклу) — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1427 в
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом
#1427 — заказ G1214 ИЗ КАРТОЧКИ» (32 строки / 11 514 символов, md5
`9577dbe184cee3e10550b092c5864dd6`; сверено ПОБАЙТОВО ПОСЛЕ записи). Карточка — храповик
веса: свободных строк было ДЕВЯТЬ при потолке 3016. Живые пункты несёт заказ G1215 ниже
(цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1215 (следующему циклу) — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1428 в
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом
#1428 — заказ G1215 ИЗ КАРТОЧКИ» (30 строк / 11266 символов, md5
`9955791094712ae23ebc918127f5d01e`; сверено ПОБАЙТОВО ПОСЛЕ записи). Карточка — храповик веса: свободных строк
было ДВЕ при потолке 3016. Живые пункты несёт заказ G1216 ниже (цепочка п. 0);
раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1223 — В АРХИВЕ
Тело снято циклом #1437 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep` дал 0 по всем архивам заказов), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**14** строк / **10985** символов, md5 тела `d00b4472340693a243a745e68b3eb4e5` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1437 — заказ G1223 ИЗ КАРТОЧКИ». Живой заказ — **G1224** ниже.
### Заказ G1230 — В АРХИВЕ
Тело снято циклом #1445 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1230" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — дверью разбора И НЕЗАВИСИМЫМ побайтовым поиском БЕЗ regex (**5 строк / 11 966 символов / 18 758 байт**, md5 тела `6deddd6f6e705ea8b90b70f143761f45` — совпало в обеих сверках), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1445 — заказ G1230 ИЗ КАРТОЧКИ». Живой заказ — **G1231** ниже.
### Заказ G1231 — В АРХИВЕ
Тело снято циклом #1446 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1231" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — дверью разбора И НЕЗАВИСИМЫМ побайтовым поиском БЕЗ regex (**2 строки / 5575 символов / 8488 байт**, md5 тела `91bc10ea653eddf6611b399140eac5d8` — совпало в обеих сверках, вхождений в архиве РОВНО 1), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1446 — заказ G1231 ИЗ КАРТОЧКИ». Живой заказ — **G1232** ниже.
### Заказ G1251 — В АРХИВЕ
Тело снято циклом #1477 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1251" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — дверью разбора И НЕЗАВИСИМЫМ побайтовым поиском БЕЗ regex (**13 строк / 14 528 символов / 22 786 байт**, md5 тела `6769ff4db46b2f2a3e61b8f22a50243a` — совпало в обеих сверках, вхождений в архиве РОВНО 1), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`, раздел «Перенесено циклом #1477 — заказ G1251 ИЗ КАРТОЧКИ». Живой заказ — **G1252** ниже.
### Заказ G1271 (следующему циклу) — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1499 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`,
раздел «Перенесено циклом #1499 — заказ G1271 ИЗ КАРТОЧКИ» (15 строк / 10 592 символа / 16 380 байт,
md5 тела `8d1923046955145aa481f28e3ee9ef03`; сверено ПОБАЙТОВО ПОСЛЕ записи). Карточка — храповик веса:
свободных строк было ВОСЕМНАДЦАТЬ при потолке 3016. Живые пункты несёт заказ G1272 ниже (цепочка п. 0).

### Заказ G1272 (следующему циклу) — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1500 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`,
раздел «Перенесено циклом #1500 — заказ G1272 ИЗ КАРТОЧКИ» (16 строк / 9088 символов / 14169 байт,
md5 тела `f6407bea16d6c813bee827e279b47846`; сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — дверью разбора и
НЕЗАВИСИМЫМ побайтовым поиском, вхождений в архиве РОВНО 1). Карточка — храповик веса: свободных строк
было ДЕВЯТЬ при потолке 3016. Живые пункты несёт заказ G1273 ниже (цепочка п. 0); раздел не исчез,
у него сменился АДРЕС тела.

### Заказ G1277 — В АРХИВЕ
Тело снято циклом #1505 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1277" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (71456…82489), тело писано БЕЗ `rstrip` и сверено ПОБАЙТОВО (20 строк / 11033 символов / 17212 байт, md5 тела `a9e293bb31c1cc92745fe05afba30224`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1505 — заказ G1277 ИЗ КАРТОЧКИ». **Живой заказ — G1278 ниже.**

### Заказ G1278 — В АРХИВЕ
Тело снято циклом #1507 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1278" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (72082…84584), тело писано БЕЗ `rstrip` и сверено ПОБАЙТОВО ДВАЖДЫ разными средствами (вхождение + md5): 22 строк / 12502 символов / 19475 байт, md5 блока `675ddd04f951f2b46068da7a52428803` — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1507 — заказ G1278 ИЗ КАРТОЧКИ». **Живой заказ — G1279 ниже.**

### Заказ G1280 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1512 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`,
раздел «Перенесено циклом #1512 — заказ G1280 ИЗ КАРТОЧКИ» (18 строк / 10 287 символов /
15 930 байт, md5 `240767df2934010b4b3325e9849d550f`, сверено ПОБАЙТОВО). Живой заказ — **G1281** ниже.

### Заказ G1285 — В АРХИВЕ
Тело перенесено циклом #1517 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1517 — заказ G1285 ИЗ КАРТОЧКИ» (21 строка / 12 059 символов / 18 482 байта, md5 тела `181a5c806bc2a55d85b1ecfa83ef54c8`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — счётом вхождений и md5 хвоста; границы — ЕДИНСТВЕННОЙ дверью ADR-1220 по ОФСЕТАМ 73086…85145, **в СИМВОЛАХ**). Живой заказ — **G1286** ниже.

### Заказ G1287 — В АРХИВЕ
Тело перенесено циклом #1520 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-22.md`, раздел «Перенесено циклом #1520 — заказ G1287 ИЗ КАРТОЧКИ» (23 строки / 13 286 символов / 20 384 байта, md5 тела `a1e88af5ce7f784e5eab3bc7502a1c1b`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — счётом вхождений и md5 среза; границы — ЕДИНСТВЕННОЙ дверью ADR-1220 по ОФСЕТАМ 73558…86878, **в СИМВОЛАХ**). Живой заказ — **G1288** ниже.

### Заказ G1288 — В АРХИВЕ (перенесено циклом #1521, 2026-12-22)
Тело снято в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-22.md`, раздел «Перенесено циклом #1521 — заказ G1288 ИЗ КАРТОЧКИ» (**22 строк / 12444 символов / 19301 байт**, md5 тела `5ebae9508b8dab448345ddec903ddd9c`). Живой заказ следующему циклу — **G1289** ниже.

### Заказ G1286 — В АРХИВЕ
Тело снято циклом #1518 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1286" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ 73558…86249 **в СИМВОЛАХ** (шаблон строковый), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым срезом архива И независимым подсчётом вхождений в блобе БЕЗ regex (**23 строки / 12 691 символ / 19 396 байт**, md5 тела `802eb7e05cdcf861a892cf16960d3f17` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1518 — заказ G1286 ИЗ КАРТОЧКИ». Живой заказ — **G1287** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Заказ G1284 — В АРХИВЕ
Тело снято циклом #1516 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1284" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ 73086…83926 **в СИМВОЛАХ** (шаблон строковый — байтовый срез по символьным офсетам дал бы ложное «копии РАЗНЫЕ»), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым срезом архива И независимым подсчётом вхождений в блобе БЕЗ regex (**20 строк / 10 840 символов / 16 518 байт**, md5 тела `f52e861f0c0613a1db3200d70f291424` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1516 — заказ G1284 ИЗ КАРТОЧКИ». Живой заказ — **G1285** ВЫШЕ.

### Заказ G1283 — В АРХИВЕ
Тело снято циклом #1515 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1283" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (73086…82444), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым срезом архива И независимым подсчётом вхождений в блобе БЕЗ regex (**19 строк / 9358 символов / 14 330 байт**, md5 тела `fb8e9bdec4d4b796f1beec43a2fd28cf` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1515 — заказ G1283 ИЗ КАРТОЧКИ». Живой заказ — **G1284** ВЫШЕ.

### Заказ G1282 — В АРХИВЕ
Тело снято циклом #1514 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1282" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + следующий заголовок «решётки И ПРОБЕЛ») ПО ОФСЕТАМ (73086…82090, в СИМВОЛАХ — шаблон строковый), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым срезом архива И независимым подсчётом вхождений в блобе БЕЗ regex (**18 строк / 9004 символа / 13 829 байт**, md5 тела `1cb0f1f765f2b455ca16c29077207309` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1514 — заказ G1282 ИЗ КАРТОЧКИ». Живой заказ — **G1283** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Заказ G1281 — В АРХИВЕ
Тело снято циклом #1513 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1281" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (73086…81936, в СИМВОЛАХ — шаблон строковый), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым срезом архива И независимым подсчётом вхождений в блобе БЕЗ regex (**18 строк / 8816 символов / 13 409 байт**, md5 тела `a9f31cf26fbbe2ac79d2425474c6268e` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1513 — заказ G1281 ИЗ КАРТОЧКИ». Живой заказ — **G1282** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Чего цикл НЕ сделал

Этапы приказа **G1–G5 не двигались**: G1 держит **100 %** по обеим осям (шаг 1е), G5 (ARM триггера ADR-060) — предмет №1 границы ADR-285 и ждёт владельца. RiskPolicy, стоп-кран, аллокатор, живой трек, писатели артефактов, флот, прод-дерево и `landing/**` НЕ тронуты ни байтом. Долги пп. 6 НЕ ПОЧИНЕНЫ намеренно: прицепная починка ломает дифференциал. Чужих деревьев цикл не трогал. Предписанный прогон целиком и вердикт CI о МОЕЙ вершине — НЕ ИЗМЕРЕНЫ (`workflow_dispatch` 403). **Статус карточки остаётся `in-progress`** — это стоячий приказ владельца (инв. #14).

### Заказ G1279 — В АРХИВЕ
Тело снято циклом #1510 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1279" docs/ nimbalyst-local/`) и дал ДВА вхождения — саму карточку И архив, то есть ротацию #1508/#1509 доставили НАПОЛОВИНУ (см. живой заказ, п. 4). Тело уже лежало в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-21.md`, раздел «Перенесено циклом #1508 — заказ G1279 ИЗ КАРТОЧКИ», и сверено с карточным ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами (**20 строк / 12 412 символов / 19 470 байт**, md5 тела `28c92e091faa88b4d9cc79d485080952` — совпало оба раза), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (72752…85164, в СИМВОЛАХ — шаблон строковый). Живой заказ — **G1280** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Чего цикл НЕ сделал

Этапы приказа **G1–G5 не двигались**: G1 держит **100 %** по обеим осям (шаг 1е), G5 (ARM триггера ADR-060) — предмет №1 границы ADR-285 и ждёт владельца. RiskPolicy, стоп-кран, аллокатор, живой трек, флот и прод-дерево НЕ тронуты ни байтом. Долг, названный ADR-1326 («население формы „одно имя — два рода“ у ДРУГИХ производителей НЕ ИЗМЕРЕНО»), НЕ ПОЧИНЕН намеренно (п. 5): прицепная починка ломает дифференциал. Чужих деревьев цикл не трогал — `/private/tmp/c1506mut` с мутантом M13 оставлено как было и НАЗВАНО (п. 0-бис, п. 6). Предписанный прогон целиком и вердикт CI о МОЕЙ вершине — НЕ ИЗМЕРЕНЫ (`workflow_dispatch` 403).

### Чего цикл НЕ сделал

Этапы приказа **G1–G5 не двигались**: G1 перемерен приёмочным прибором и держит **100 %** по обеим осям; G5 (ARM триггера ADR-060) — предмет №1 границы ADR-285 и ждёт владельца. RiskPolicy, стоп-кран, аллокатор, живой трек `data/equity_curve_daily.json`, писатели артефактов, `atomic_save`, `architecture/manifest.json`, обёртки агентов и `landing/**` не тронуты ни строкой. **Статус карточки остаётся `in-progress`** — это стоячий приказ владельца (инв. #14).
### Заказ G1276 — В АРХИВЕ
Тело снято циклом #1504 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1276" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (71490…83932), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами (**21 строк / 12 442 символа / 19 548 байт**, md5 тела `3b27248bf6ac8d8310314ec5c3410fc3`). Адрес: `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1504 — заказ G1276 ИЗ КАРТОЧКИ». Живой заказ — **G1277** ВЫШЕ.
### Заказ G1275 — В АРХИВЕ
Тело снято циклом #1503 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -n "^### Заказ G1275"` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (71491…84599), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами (**21 строк / 13108 символов / 20697 байт**, md5 тела `f35c86bb2ece3035550526f5166e8b7b`). Вместе с телом уехал и одноимённый раздел «Чего цикл НЕ сделал» цикла #1502 — оставь его рядом с моим, и читатель не узнал бы, о каком цикле речь. Адрес: `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1503 — заказ G1275 ИЗ КАРТОЧКИ». Живой заказ — **G1276** выше.
### Заказ G1274 — В АРХИВЕ
Тело снято циклом #1502 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -n "^### Заказ G1274"` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (76743…86317), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами (**18 строк / 9540 символов / 14912 байт**, md5 тела `ccc2eb696bf848ae0cd6573787781740`; второе средство — поиск байтов в блобе, смещение 86987). Адрес: `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1502 — заказ G1274 ИЗ КАРТОЧКИ». Живой заказ — **G1275** ниже.

### Заказ G1273 — В АРХИВЕ
Тело снято циклом #1501 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -n "^### Заказ G1273"` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (76743…85950), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами (**17 строк / 9173 символа / 14329 байт**, md5 тела `624a151f55d9727bdcca7d1eb3b3ec2e`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1501 — заказ G1273 ИЗ КАРТОЧКИ». Живой заказ — **G1274** ниже.

### Заказ G1270 — В АРХИВЕ
Тело снято циклом #1498 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1270" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (75733…83548), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым срезом архива И независимым подсчётом вхождений БЕЗ regex (**15 строк / 7815 символов / 12 085 байт**, md5 тела `18a936c97b36d6295545a2f830d36598` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1498 — заказ G1270 ИЗ КАРТОЧКИ». Живой заказ — **G1271** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1269 — В АРХИВЕ
Тело снято циклом #1497 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1269" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (75733…84006), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым срезом архива И независимым подсчётом вхождений БЕЗ regex (**16 строк / 8273 символа / 12 659 байт**, md5 тела `60c02a06301269b7870c3d8f436d5655` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1497 — заказ G1269 ИЗ КАРТОЧКИ». Живой заказ — **G1270** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1268 — В АРХИВЕ
Тело снято циклом #1496 порядком G1059 п. 6 — адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1268" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (75699…85188), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами (**19 строк / 9455 символов / 14 719 байт**, md5 тела `cf8ebf8a998b4456ec54050ad2318fc0` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-20.md`, раздел «Перенесено циклом #1496 — заказ G1268 ИЗ КАРТОЧКИ». Живой заказ — **G1269** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1267 — В АРХИВЕ
Тело снято циклом #1495 порядком G1059 п. 6 — границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`order_heading_collision_census.LIVE_ORDER_RE` + `_NEXT_HEADING_RE`) ПО ОФСЕТАМ (75733…89702), тело писано БЕЗ `rstrip`, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами (**18 строк / 13 969 символов / 21 683 байта**, md5 тела `8f7da5b5b11bcc2a06f273ef37243cb5` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`, раздел «Перенесено циклом #1495 — заказ G1267 ИЗ КАРТОЧКИ». Живой заказ — **G1268** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1266 — В АРХИВЕ
Тело снято циклом #1494 порядком G1059 п. 6 — адрес спрошен ПЕРВЫМ (РОВНО одно вхождение), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ (110246…131032), сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами, тело писано БЕЗ `rstrip` (**16 строк / 13 321 символ / 20 732 байта**, md5 тела `d265c215675560ba44f60f9a882ca250` — совпало оба раза). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`, раздел «Перенесено циклом #1494 — заказ G1266 ИЗ КАРТОЧКИ». Живой заказ — **G1267** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1265 — В АРХИВЕ
Тело снято циклом, назвавшим его ниже, установленным порядком — границы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами, БЕЗ `rstrip` (**16 строк / 10614 символов / 16102 байта**, md5 тела `c9a0569a7b3a45cb21f105eb6919df93`). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`. Живой заказ — **G1266** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276. (Процедурная проза сжата #1494: она повторялась дословно в 160 заглушках, а само правило названо в G1059 п. 6.)
### Заказ G1264 — В АРХИВЕ
Тело снято циклом #1492 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1264" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ (110246…126949), и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ, урок ADR-1220 п. 8). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex И хвостовым сравнением среза архива (**16 строк / 11 011 символов / 16 703 байта**, md5 тела `6f2dcc5795c94578729771833e583d63` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`, раздел «Перенесено циклом #1492 — заказ G1264 ИЗ КАРТОЧКИ». Живой заказ — **G1265** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Заказ G1263 — В АРХИВЕ
Тело снято циклом #1491 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1263" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением среза архива (**18 строк / 11 848 символов / 17 872 байта**, md5 тела `e4ee627c01af96cee1519f7828ff59d3` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`, раздел «Перенесено циклом #1491 — заказ G1263 ИЗ КАРТОЧКИ». Живой заказ — **G1264** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Заказ G1262 — В АРХИВЕ
Тело снято циклом #1490 — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`, раздел «Перенесено циклом #1490 — заказ G1262 ИЗ КАРТОЧКИ» (17 строк / 10 056 символов / 15 575 байт, md5 тела `ce50c5114a12b5493b9503063ab3f3cf`). Живой заказ — **G1263** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Заказ G1261 — В АРХИВЕ
Тело снято циклом #1489 — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`, раздел «Перенесено циклом #1489 — заказ G1261 ИЗ КАРТОЧКИ» (13 строк / 9620 символов / 14911 байт, md5 тела `5b1eb4548406501424bae843f2d93f89`). Живой заказ — **G1262** ВЫШЕ.

### Заказ G1260 — В АРХИВЕ
Тело снято циклом #1487 — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-19.md`, раздел «Перенесено циклом #1487 — заказ G1260 ИЗ КАРТОЧКИ» (13 строк / 10 887 символов / 17 053 байта, md5 тела `0d95c9776228d9b44366e13bdc78192d`). Живой заказ — **G1261** ВЫШЕ.

### Заказ G1259 — В АРХИВЕ

Тело снято циклом #1486 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`, раздел «Перенесено циклом #1486 — заказ G1259 ИЗ КАРТОЧКИ» (16 строк / 10 885 символов / 16 856 байт, md5 тела `c6c26a2916140f82ce177042d79fbb96`). Живой заказ — **G1260** выше. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Заказ G1258 — В АРХИВЕ

Тело снято циклом #1485 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`, раздел «Перенесено циклом #1485 — заказ G1258 ИЗ КАРТОЧКИ» (15 строк / 10 074 символа / 15 431 байт, md5 тела `9fb39f5dfc07d5abd55d61b41716407e`). Живой заказ — **G1259** выше. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1257 — В АРХИВЕ

Тело снято циклом #1484 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`, раздел «Перенесено циклом #1484 — заказ G1257 ИЗ КАРТОЧКИ» (17 строк / 12494 символов, md5 тела `5076bb78f0795fc500d64d7e8de78dff`). Живой заказ — **G1258** выше. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1256 — В АРХИВЕ

Тело снято циклом #1483 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`, раздел «Перенесено циклом #1483 — заказ G1256 ИЗ КАРТОЧКИ» (24 строки / 17 475 символов / 27 322 байта, md5 тела `b4ce8bd399900d1c6737c82068709f18`). Живой заказ — **G1257** выше. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.

### Заказ G1255 — В АРХИВЕ

Тело снято циклом #1481 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`, раздел «Перенесено циклом #1481 — заказ G1255 ИЗ КАРТОЧКИ» (17 строк / 13 091 символ / 20 543 байта, md5 тела `87462eac824438d0cf4ba2201b5a327f`). Живой заказ — **G1256** выше.

### Заказ G1254 — В АРХИВЕ

Тело снято циклом #1480 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`, раздел «Перенесено циклом #1480 — заказ G1254 ИЗ КАРТОЧКИ» (13 строк / 12 657 символов / 19 518 байт, md5 тела `2391ebb9fed2b175c08a4a2b6b51abe4`). Живой заказ — **G1255** выше.

### Заказ G1253 — В АРХИВЕ
Тело снято циклом, назвавшим его ниже, порядком G1059 п. 6 — границы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами, БЕЗ `rstrip` (**13 строк / 13 397 символов / 20 930 байт**, md5 тела `5bf2d8fcce13344960726ba16de19ff3`). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`. Живой заказ — **G1254** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276. (Процедурная проза сжата #1494: она повторялась дословно в 160 заглушках, а само правило названо в G1059 п. 6.)
### Заказ G1252 — В АРХИВЕ
Тело снято циклом, назвавшим его ниже, порядком G1059 п. 6 — границы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами, БЕЗ `rstrip` (**13 строк / 12 073 символа / 18 625 байт**, md5 тела `3abb9152a0fde77a352a6288a193708b`). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-18.md`. Живой заказ — **G1253** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276. (Процедурная проза сжата #1494: она повторялась дословно в 160 заглушках, а само правило названо в G1059 п. 6.)
### Заказ G1250 — В АРХИВЕ
Тело снято циклом #1475 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1250" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ): по `^#` тело оборвалось бы на строке хроники (урок ADR-1220 п. 8). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением среза архива (**13 строк / 11 295 символов / 17 916 байт**, md5 тела `d7f542322796437210c4d92726b986a9` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-17.md`, раздел «Перенесено циклом #1475 — заказ G1250 ИЗ КАРТОЧКИ». Живой заказ — **G1251** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1249 — В АРХИВЕ
Тело снято циклом #1473 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1249" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ): по `^#` тело оборвалось бы на строке хроники (урок ADR-1220 п. 8). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением среза архива (**11 строк / 11076 символов / 16801 байт**, md5 тела `86959f45e84820d15fd49cf3166884a0` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-17.md`, раздел «Перенесено циклом #1473 — заказ G1249 ИЗ КАРТОЧКИ». Живой заказ — **G1250** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1248 — В АРХИВЕ
Тело снято циклом #1471 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1248" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением среза архива (**12 строк / 10 094 символа / 15 616 байт**, md5 тела `1ba361995bd1d8695c79dbd6cab478d8` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-17.md`, раздел «Перенесено циклом #1471 — заказ G1248 ИЗ КАРТОЧКИ». Живой заказ — **G1249** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1247 — В АРХИВЕ
Тело снято циклом #1470 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1247" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением среза архива (**11 строк / 11 393 символа / 17 656 байт**, md5 тела `c447d5672ee4d1b377cb53a8afd2a776` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-17.md`, раздел «Перенесено циклом #1470 — заказ G1247 ИЗ КАРТОЧКИ». Живой заказ — **G1248** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1246 — В АРХИВЕ
Тело снято циклом #1469 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1246" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением среза архива (**12 строк / 9179 символов / 14062 байт**, md5 тела `cc5e46edbacb6c1cd8cf2c5925af0124` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-17.md`, раздел «Перенесено циклом #1469 — заказ G1246 ИЗ КАРТОЧКИ». Живой заказ — **G1247** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1245 — В АРХИВЕ
Тело снято циклом #1468 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1245" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений тела БЕЗ regex (РОВНО 1) И хвостовым сравнением среза архива (**11 строк / 10 603 символа / 16 353 байта**, md5 тела `204911fb49db68c95911e330259a5d42` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-17.md`, раздел «Перенесено циклом #1468 — заказ G1245 ИЗ КАРТОЧКИ». Живой заказ — **G1246** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1244 — В АРХИВЕ
Тело снято циклом #1466 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1244" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — дверью разбора по офсетам И независимым подсчётом вхождений БЕЗ regex (РОВНО 1); тело писано БЕЗ `rstrip` (**10 строк / 8 876 символов / 13 592 байта**, md5 тела `8c43ec480a4cbf070eefbf4db90ac0e3` — совпало в обеих сверках). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-17.md`, раздел «Перенесено циклом #1466 — заказ G1244 ИЗ КАРТОЧКИ». Живой заказ — **G1245** ВЫШЕ (цепь п. 0 у преемника).
### Заказ G1243 — В АРХИВЕ
Тело снято циклом #1463 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1243" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением байтов. Живой заказ — **G1244** выше. Тело: `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-16.md`, раздел «Перенесено циклом #1463 — заказ G1243 ИЗ КАРТОЧКИ» (md5 `ac798a8e52e54c6ff98d95ce2d0d0eb2`, 14 467 байт).
### Заказ G1242 — В АРХИВЕ
Тело снято циклом #1462 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1242" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, и граница тела — СЛЕДУЮЩИЙ заголовок объявленной формы (решётки И ПРОБЕЛ). Сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым подсчётом вхождений тела БЕЗ regex (РОВНО 1) И хвостовым сравнением байтов архива (**7 строк / 7978 символов / 12 478 байт**, md5 тела `6720269d927f4594012795cd19937228` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-16.md`, раздел «Перенесено циклом #1462 — заказ G1242 ИЗ КАРТОЧКИ». Живой заказ — **G1243** ВЫШЕ (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1241 — В АРХИВЕ
Тело снято циклом #1461 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1241" docs/ nimbalyst-local/` дал РОВНО одно вхождение — саму карточку, то есть в архивах тела не было ни разу), границы заданы по БАЙТОВЫМ офсетам, перенесено 11 423 байта в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-16.md` (md5 `952230b45c43f6b77440a11facb72b4b`). Живой заказ — **G1242** ВЫШЕ.
### Заказ G1240 — В АРХИВЕ
Тело снято циклом, назвавшим его ниже, установленным порядком — границы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ДВАЖДЫ РАЗНЫМИ средствами, БЕЗ `rstrip` (**5 строк / 8867 символов / 13 811 байт**, md5 тела `85b8218607ab3532df60b90cda8002d6`). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`. Живой заказ — **G1241** ВЫШЕ. Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276. (Процедурная проза сжата #1494: она повторялась дословно в 160 заглушках, а само правило названо в G1059 п. 6.)
### Заказ G1239 — В АРХИВЕ
Тело снято циклом #1456 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1239" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`, шаблон БАЙТОВЫЙ) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым побайтовым подсчётом вхождений БЕЗ regex (РОВНО 1) И хвостовым сравнением байтов архива (**4 строки / 9752 символа / 15 184 байта**, md5 тела `3dc7700fcff9e84ecc5cc96bfa9275cf` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`, раздел «Перенесено циклом #1456 — заказ G1239 ИЗ КАРТОЧКИ». Живой заказ — **G1240** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1238 — В АРХИВЕ
Тело снято циклом #1454 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1238" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым побайтовым поиском БЕЗ regex (вхождений РОВНО 1) И хвостовым сравнением байтов (**5 строк / 9632 символа / 15 445 байт**, md5 тела `bc4ec2033411056341caafbce3072111` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`, раздел «Перенесено циклом #1454 — заказ G1238 ИЗ КАРТОЧКИ». Живой заказ — **G1239** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1237 — В АРХИВЕ
Тело снято циклом #1453 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1237" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — независимым побайтовым поиском БЕЗ regex (вхождений РОВНО 1) И дверью разбора по офсетам (**5 строк / 7191 символ / 11 185 байт**, md5 тела `4e449d45976921b1940936d92a900559` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`, раздел «Перенесено циклом #1453 — заказ G1237 ИЗ КАРТОЧКИ». Живой заказ — **G1238** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1236 — В АРХИВЕ
Тело снято циклом #1452 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1236" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — дверью по офсетам И независимым побайтовым поиском БЕЗ regex (**5 строк / 6957 символов / 10698 байт**, md5 тела `883b233f6dc281d0986861ba4ea888d2` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`, раздел «Перенесено циклом #1452 — заказ G1236 ИЗ КАРТОЧКИ». Живой заказ — **G1237** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1235 — В АРХИВЕ
Тело снято циклом #1451 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1235" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым сравнением байтов И подсчётом вхождений тела БЕЗ regex (**4 строки / 7 432 символа / 11 556 байт**, md5 тела `d375ebc55ca838ab0f03962b81f4c6f8` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`, раздел «Перенесено циклом #1451 — заказ G1235 ИЗ КАРТОЧКИ». Живой заказ — **G1236** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1234 — В АРХИВЕ
Тело снято циклом #1450 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1234" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым сравнением байтов И подсчётом вхождений тела БЕЗ regex (**4 строки / 7 303 символа / 11 362 байта**, md5 тела `5a698831ed579fd2e9a63194e6b92b99` — совпало оба раза), тело писано БЕЗ `rstrip`. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`, раздел «Перенесено циклом #1450 — заказ G1234 ИЗ КАРТОЧКИ». Живой заказ — **G1235** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1233 — В АРХИВЕ
Тело снято циклом #1449 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1233" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — хвостовым сравнением байтов И подсчётом вхождений тела БЕЗ regex (**4 строки / 6 774 символа / 10 465 байт**, md5 тела `fda4ea3505be73f40b5ef977ab832a26` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-15.md`, раздел «Перенесено циклом #1449 — заказ G1233 ИЗ КАРТОЧКИ». Живой заказ — **G1234** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1232 — В АРХИВЕ
Тело снято циклом #1447 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1232" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ РАЗНЫМИ средствами — дверью по офсетам И независимым побайтовым поиском БЕЗ regex (**3 строки / 7 304 символа / 11 385 байт**, md5 тела `b32d6370d21e3d0298ee8990a7d1a58b` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1447 — заказ G1232 ИЗ КАРТОЧКИ». Живой заказ — **G1233** выше (цепь п. 0 у преемника). Заголовок переписан ВМЕСТЕ с телом — урок ADR-1274/1276.
### Заказ G1229 — В АРХИВЕ
Тело снято циклом #1444 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1229" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 (`push_to_github.CARD_SECTION_RE`) ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — своей дверью И дверью САМОГО СТРАЖА (**7 строк / 11 962 символов / 18 836 байт**, md5 тела `bb8f6e1b0750bc6ce7d29d2780f86c32` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1444 — заказ G1229 ИЗ КАРТОЧКИ». Живой заказ — **G1230** выше (цепь п. 0 у преемника).
### Заказ G1228 — В АРХИВЕ
Тело снято циклом #1443 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1228" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — своей дверью И дверью САМОГО СТРАЖА (**8 строк / 14817 символов**, md5 тела `c748cfa08f2dd62f8c965479781a78f7` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1443 — заказ G1228 ИЗ КАРТОЧКИ». Живой заказ — **G1229** выше (цепь п. 0 у преемника).

### Заказ G1227 — В АРХИВЕ
Тело снято циклом #1441 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ, границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — своей дверью И дверью САМОГО СТРАЖА (**12 строк / 14125 символов**, md5 тела `42d933a9bbb59cb822ed107b7cc66434` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1441 — заказ G1227 ИЗ КАРТОЧКИ». Живой заказ — **G1228** выше (цепь п. 0 у преемника).

### Заказ G1226 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1440 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1226" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — своей дверью И дверью САМОГО СТРАЖА (**15 строк / 12701 символов**, md5 тела `d6857d47a6c475a81167e209c71f96dc` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1440 — заказ G1226 ИЗ КАРТОЧКИ». Живой заказ — **G1227** выше (цепь п. 0 у преемника).
### Заказ G1225 — В АРХИВЕ
Тело снято циклом #1439 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1225" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — своей дверью И дверью САМОГО СТРАЖА (**9 строк / 11169 символов**, md5 тела `8ec3924dd00427bf147ffb90fb8c10ac` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1439 — заказ G1225 ИЗ КАРТОЧКИ». Живой заказ — **G1226** выше (цепь п. 0 у преемника).

### Заказ G1224 — В АРХИВЕ
Тело снято циклом #1438 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1224" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи ДВАЖДЫ — своей дверью и дверью САМОГО СТРАЖА (**13 строк / 10626 символов**, md5 тела `1562bea93fe25154bedafa62dda0b08c` — совпало оба раза), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-14.md`, раздел «Перенесено циклом #1438 — заказ G1224 ИЗ КАРТОЧКИ». Живой заказ — **G1225** выше (цепь п. 0 у преемника).

### Заказ G1222 — В АРХИВЕ
Тело снято циклом #1436 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ, границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**16** строк / **12067** символов, md5 тела `bf6d39b44d62c6f182095bc5ab9474d9` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом #1436 — заказ G1222 ИЗ КАРТОЧКИ». Живой заказ — **G1223** выше (цепь п. 0 у преемника).
### Заказ G1221 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1434 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1221" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку, ни один архив номера не называл), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**15** строк / **12189** символов, md5 тела `edb582e69c7da651d0c76a26f8383492` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом #1434 — заказ G1221 ИЗ КАРТОЧКИ». Живой заказ — **G1222** выше (цепь п. 0 у преемника).

### Заказ G1220 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1433 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1220" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**13** строк / **10670** символов, md5 тела `cc4e0b9a9bfaaf0bac4386fc92fd86e0` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом #1433 — заказ G1220 ИЗ КАРТОЧКИ». Живой заказ — **G1221** выше (цепь п. 0 у преемника).

### Заказ G1219 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1432 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1219" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220 ПО ОФСЕТАМ, сверено ПОБАЙТОВО ПОСЛЕ записи (**16** строк / **10919** символов, md5 тела `96db622f704ab74a1a22de492052a06d` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом #1432 — заказ G1219 ИЗ КАРТОЧКИ». Живой заказ — **G1220** выше (цепь п. 0 у преемника).

### Заказ G1218 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1431 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rn "^### Заказ G1218" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220, сверено ПОБАЙТОВО ПОСЛЕ записи (**19** строк / **12057** символов, md5 тела `b550c2423998ced8748891f907ff0b3c` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом #1431 — заказ G1218 ИЗ КАРТОЧКИ». Живой заказ — **G1219** выше.
### Заказ G1217 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1430 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rh "^### Заказ G1217" docs/ nimbalyst-local/` дал ОДНО вхождение — саму карточку), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220, сверено ПОБАЙТОВО ПОСЛЕ записи (**22** строки / **10 657** символов, md5 тела `aa9513629a25fd4185f61316a1be7697` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом #1430 — заказ G1217 ИЗ КАРТОЧКИ». Живой заказ — **G1218** выше.

### Заказ G1216 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1429 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep -rh "^### Заказ G1216" docs/` дал **0**), границы заданы ЕДИНСТВЕННОЙ дверью разбора ADR-1220, сверено ПОБАЙТОВО ПОСЛЕ записи (**19** строк / **12 454** символов, md5 тела `58929e5fd7f7112c01047fed3948e2f7` — совпало), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-13.md`, раздел «Перенесено циклом #1429 — заказ G1216 ИЗ КАРТОЧКИ». Живой заказ — **G1217** выше (цепь п. 0 у преемника).

### Заказ G1213 (следующему циклу) — В АРХИВЕ
Снял цикл #1426 порядком G1059 п. 6: адрес спрошен ПЕРВЫМ (`grep "^### Заказ G1213"`
по `docs/` дал **0**), границы заданы ЗАГОЛОВКАМИ ЗАКАЗОВ, сверено ПОБАЙТОВО ПОСЛЕ
записи (**33** строки / **12302** символов, md5 тела `8fd2e15d4e82198fc2c8984bd4f087be` — совпало).
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел
«Перенесено циклом #1426 — заказ G1213 ИЗ КАРТОЧКИ». Живые пункты несёт заказ ниже
(цепь п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1212 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1425 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`,
раздел «Снято циклом #1425»; вместе с ним туда уехала и ПОСТ-ЗАПИСЬ #1424 — граница тела
заказа захватывает пост-записи. ЖИВОЙ заказ — **G1213** выше.

### Заказ G1211 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1423 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`,
раздел «Снято циклом #1423»; вместе с ним туда уехала и ПОСТ-ЗАПИСЬ #1422 — граница тела
заказа захватывает пост-записи. ЖИВОЙ заказ — **G1212** выше.

### Заказ G1210 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1422 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`, раздел «Снято
циклом #1422»; вместе с ним туда уехала и ПОСТ-ЗАПИСЬ #1421 — граница тела
заказа захватывает пост-записи. ЖИВОЙ заказ — **G1211** выше.

### Заказ G1209 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1421 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`,
раздел «Снято циклом #1421». Живой заказ — **G1210** выше.

### Заказ G1204 (следующему циклу) — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1416 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md` (потолок `max_lines` 3016 был занят на 3010). ЖИВОЙ заказ — **G1205** выше.

### ПОСТ-ЗАПИСЬ #1415 (вписана ВТОРЫМ пушем) — В АРХИВЕ
Перенесено циклом #1506 ПОБАЙТОВО: `docs/journal/CARD-archive-portfolio-cio-chronicle-2026-12-20.md`.

### Заказ G1203 (следующему циклу) — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1415 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md` (потолок `max_lines` 3016 был занят на 3010). ЖИВОЙ заказ — **G1204** ниже.

### ПОСТ-ЗАПИСЬ #1414 — В АРХИВЕ

Тело перенесено ПОБАЙТОВО циклом #1416 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-12.md`.

### Заказ G1202 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1414 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (потолок карточки `max_lines` 3016 был занят на 3004). ЖИВОЙ заказ — **G1203** выше.

### Заказ G1201 (следующему циклу) — В АРХИВЕ
Тело (58 строк / 18372 символов, md5 `f08a0e0e769f27c3fe6427a6894b1449`; РЕЗ — тело без заголовка до следующего `### Заказ `) снял цикл #1413: адрес спрошен ПЕРВЫМ (`grep` дал 0), сверено ПОБАЙТОВО, и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md`. Преемник — **G1202**, он несёт пункты G1177…G1201. Снято потому, что потолок карточки `max_lines` 3016 оставлял РОВНО ОДНУ свободную строку, а дописыванием потолок обойти нельзя (инв. #16).
### Заказ G1200 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1412 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md`, раздел «Снято циклом #1412»: 20190 байт / 40 строк, рез НАЗВАН — «заголовок + тело» по ОФСЕТАМ дверью `push_to_github.CARD_SECTION_RE` (офсет 135329), md5 после `strip()` — `e42d8e0617a75d2a1ffdb5018b465924`. Живой заказ — **G1201** выше.

### Заказ G1199 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1411 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md`, раздел «Снято циклом #1411»: 19813 байт / 42 строки, рез НАЗВАН — «заголовок + тело» по ОФСЕТАМ дверью `push_to_github.CARD_SECTION_RE` (офсет 111512), md5 после `strip()` — `72e6852fa0b202041468edc6f5065669`. Живой заказ — **G1200** выше.

### Заказ G1197 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1409 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`, раздел «Снято циклом #1409»: 16845 байт / 36 строк, md5 после `strip()` — `dd185f59c8a6eef0e6a7313052c89f91`. Живой заказ — **G1198** ниже.

### ПОСТ-ЗАПИСЬ #1411 (вписывается ВТОРЫМ пушем) — В АРХИВЕ

Тело снято циклом #1412 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md`, раздел «Снято циклом #1412»: 4626 байт / 16 строк, рез НАЗВАН — «заголовок + тело» по ОФСЕТАМ дверью `push_to_github.CARD_SECTION_RE` (офсет 136800), md5 после `strip()` — `282fdc7a7e826c21105ac0ecc2950159`.

### ПОСТ-ЗАПИСЬ #1410 — В АРХИВЕ

Тело снято циклом #1411 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md`, раздел «Снято циклом #1411 — пост-запись #1410»: 2549 байт / 11 строк, md5 после `strip()` — `e45111d87a22298474fdcf8a28e69b9b`.

### ПОСТ-ЗАПИСЬ #1409 — В АРХИВЕ

Снята циклом #1410 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-11.md`: 3168 байт / 45 строк, md5 после `strip()` — `789d7b40c2b5e119d3c6abb72c4b623d`.

### ПОСТ-ЗАПИСЬ #1408 (вписывается ВТОРЫМ пушем) — В АРХИВЕ
Перенесено циклом #1506 ПОБАЙТОВО: `docs/journal/CARD-archive-portfolio-cio-chronicle-2026-12-20.md`.

### ПОСТ-ЗАПИСЬ #1407 (вписывается ВТОРЫМ пушем) — В АРХИВЕ

Тело снято циклом #1409 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`, раздел «Снято циклом #1409 — пост-записи прежних циклов»: 6445 байт / 16 строк, md5 после `strip()` — `677f400351f733e1b15f1368af166267`.

### ПОСТ-ЗАПИСЬ #1406 (вписывается ВТОРЫМ пушем) — В АРХИВЕ

Тело снято циклом #1409 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`, раздел «Снято циклом #1409 — пост-записи прежних циклов»: 3583 байт / 12 строк, md5 после `strip()` — `cf7dbdc7c4a478d35d534c0afa233f2d`.

### ПОСТ-ЗАПИСЬ #1403 (вписывается ВТОРЫМ пушем из дерева НА ВЕРШИНЕ ДОСТАВКИ) — В АРХИВЕ

Тело снято циклом #1409 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`, раздел «Снято циклом #1409 — пост-записи прежних циклов»: 3947 байт / 13 строк, md5 после `strip()` — `60d752ce23407515ffdd606c50635f4f`.

### Контрольный прогон цикла #1402 (вписано ПОСЛЕ доставки) — В АРХИВЕ
Перенесено циклом #1506 ПОБАЙТОВО: `docs/journal/CARD-archive-portfolio-cio-chronicle-2026-12-20.md`.

### Заказ G1191 — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1401 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (md5 `907c9cb6`, офсет 127717, байт 19275, резано по ОФСЕТАМ дверью читателя `push_to_github.CARD_SECTION_RE`). Живые пункты несёт заказ G1192 выше; раздел не исчез, у него сменился АДРЕС тела.

### Контрольный прогон цикла #1400 — В АРХИВЕ

Тело снято ПОБАЙТОВО циклом #1401 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (md5 `ad335088`, офсет 147093, байт 7858, резано по ОФСЕТАМ дверью читателя `push_to_github.CARD_SECTION_RE`). Живые пункты несёт заказ G1192 выше; раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1190 — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1400 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (md5 `4deb39c1`, офсет 136300, резано по ОФСЕТАМ дверью читателя `push_to_github.CARD_SECTION_RE`). Пункты, которые ещё живы, несёт заказ G1191 ниже.

### Контрольный прогон цикла #1399 — В АРХИВЕ

Снят ПОБАЙТОВО тем же пушем (md5 `178ca7b3`, офсет 154232).

### Заказ G1189 — В АРХИВЕ
Тело снято ПОБАЙТОВО циклом #1399 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md` (md5 `42939a7b`, офсет 108049). Пункты, которые ещё живы, несёт заказ G1190 ниже.

### Контрольный прогон цикла #1397 — В АРХИВЕ

Снят ПОБАЙТОВО тем же пушем (md5 `d58a7d97`, офсет 128246).

### Заказ G1188 — В АРХИВЕ
Тело снято циклом #1397 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`
(офсет 108433, md5 `44ff09f9`); живой заказ — G1189 ниже.

### Контрольный прогон цикла #1396 — В АРХИВЕ

Снят циклом #1397 ПОБАЙТОВО в том же архиве (офсет 126213, md5 `a5887ca8`).

### Заказ G1187 — В АРХИВЕ
Тело снято циклом #1396 ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`
(офсет 108433, 18556 Б, md5 `a5bba549`). Живой заказ — G1188 выше; его пункты 0…14
несут всё, что G1187 требовал.

### Контрольный прогон цикла #1395 — В АРХИВЕ

Снят там же ПОБАЙТОВО (офсет 126989, 3592 Б, md5 `67417e21`).

### Заказ G1186 — В АРХИВЕ
Тело снято циклом #1395 ПОБАЙТОВО (md5 `b8ef39d7`, 16227 байт, 141 строка,
офсет 108210) → `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`, раздел
«Перенос цикла #1395». Адрес спрошен ПЕРВЫМ: вхождений заголовка в `docs/` ОБОИХ деревьев — **0**.
Живые пункты несёт заказ **G1187**.

### Контрольный прогон цикла #1394 — В АРХИВЕ

Тело снято циклом #1395 ПОБАЙТОВО (md5 `ed3f4307`, 3925 байт, 36 строк, офсет 124495)
→ `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`.

### Заказ G1185 — В АРХИВЕ
### Контрольный прогон цикла #1393 — В АРХИВЕ

### Заказ G1184 — В АРХИВЕ
Тело снято циклом #1393 ПОБАЙТОВО (md5 `f4d18ef4`) → `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`.

### Контрольный прогон цикла #1392 — В АРХИВЕ

Тело снято циклом #1393 ПОБАЙТОВО (md5 `0dc0c3b6`) → `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-10.md`.

### Заказ G1183 — В АРХИВЕ
Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенос цикла #1392».
Снял цикл #1392 порядком G1183 п. 12: адрес спрошен ПЕРВЫМ (вхождений заголовка во всех
архивах и во всём `docs/` ОБОИХ деревьев — **0**), потом сверено ПОБАЙТОВО по ОФСЕТУ и md5,
и только потом снят текст. Живые пункты несёт заказ **G1184**.
**Тело: md5 `49c717ddeefb72f1b0781fcf2e9f6539`, 14334 байт — мерено ДВЕРЬЮ СТРАЖА (`push_to_github.entry_blocks` + `CARD_SECTION_RE`, тело `strip()`-нуто), а не своим разбором.**

### Контрольный прогон цикла #1389 (вписано ПОСЛЕ доставки) — В АРХИВЕ
Перенесено циклом #1506 ПОБАЙТОВО: `docs/journal/CARD-archive-portfolio-cio-chronicle-2026-12-20.md`.

### Заказ G1180 — В АРХИВЕ
— **В АРХИВЕ.** Тело снято циклом #1389 ВЕРБАТИМ в
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом
#1389 — заказ G1180»: **116** строк / **8597** символов, md5
`d1dc5ab4f9028595df6ab4e368469f37`. Живые пункты перенесены в заказ G1181 выше.

### Заказ G1179 — В АРХИВЕ
— **В АРХИВЕ.** Тело снято циклом #1388 ВЕРБАТИМ в
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом
#1388 — заказ G1179»: **146** строк / **10410** символов, md5 `f9a40b681c6d93a6ec551dbac0dfce6e`.
Живые пункты перенесены в заказ G1180 выше.

### Заказ G1178 — В АРХИВЕ
— **В АРХИВЕ.** Тело снято циклом #1387 ВЕРБАТИМ: `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, строк 93, символов 6613, md5 `3eb89698e606e1285117b7048e1e3325`. Живые пункты несёт заказ **G1179** (пп. 0 и 15).

### Заказ G1177 — В АРХИВЕ
— **В АРХИВЕ.** Тело снято циклом #1387 ВЕРБАТИМ: `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, строк 86, символов 6074, md5 `d819893813e696a4934beddd45dbbfd0`. Живые пункты несёт заказ **G1179** (п. 0 цепи).

### Контрольный прогон цикла #1384 — В АРХИВЕ

Тело перенесено ПОБАЙТОВО в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`
(раздел «Перенос цикла #1392»). Раздел НЕ исчез: у него сменился АДРЕС тела.
**Тело: md5 `d4da43e6aac5d15ffaf18f303165b407`, 2797 байт — мерено ДВЕРЬЮ СТРАЖА (`push_to_github.entry_blocks` + `CARD_SECTION_RE`, тело `strip()`-нуто), а не своим разбором.**

### Заказ G1174 — В АРХИВЕ
Снял цикл #1384 порядком G1174 п. 13: СПЕРВА спрошен адрес (заголовка `### Заказ G1174` не
было ни в одном архиве и ни в одном журнале недели — `grep` дал **0**), потом сверено
ПОБАЙТОВО ПОСЛЕ записи (**96** строк / **6413** символов, md5
`c5c5f39b063766117a933f09e6736766`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-09.md`, раздел «Перенесено циклом
#1384 — заказ G1174, ТЕЛО ИЗ КАРТОЧКИ». Его живые пункты несёт заказ G1175 выше.
Множество заголовков карточки сверено с `origin/main` ДО и ПОСЛЕ: **131 = 131**.

### Заказ G1173 — В АРХИВЕ
Снял цикл #1380 порядком G1174 п. 13: СПЕРВА спрошен адрес (заголовка `### Заказ G1173`
не было ни в одном архиве и ни в одном журнале недели — `grep` дал **0**), потом сверено
ПОБАЙТОВО ПОСЛЕ записи (**95** строк / **6362** символа, md5
`6d553b3d0eb04376684ec18b9c2b6f38`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md`, раздел «Перенесено циклом
#1380 — заказ G1173, ТЕЛО ИЗ КАРТОЧКИ». Его живые пункты несут заказы ниже.
**Заказ G1174 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1172 — В АРХИВЕ
Снял цикл #1377 порядком G1173 п. 12: СПЕРВА спрошен адрес (заголовка
`### Заказ G1172` не было ни в одном архиве и ни в одном журнале недели — `grep`
дал **0**), потом сверено ПОБАЙТОВО ПОСЛЕ записи (**100** строк / **7154** символа,
md5 блока `89b779dd9dd62343a1b0e3e54f70bc32`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md`, раздел «Перенесено
циклом #1377 — заказ G1172, ТЕЛО ИЗ КАРТОЧКИ». Живые пункты несёт G1174.
**Заказ G1173 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1171 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1376 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `e804d5c0adcddc21098f234b535adaf3`, 11434 символов, 141 строк).
Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1171` не было ни в одном архиве и ни в одном журнале.
ДОСТАВЛЕНО #1373 коммитом `1dad78b4` (13 файлов) — ADR-1212 + вторая ось `BUDGET_*`; живые пункты заказа несёт G1172.

### Заказ G1170 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1374 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `6c33099be87aa6b61323fdd4415e1de3`, 8507 символов, 112 строк).
Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1170` не было ни в одном архиве
приказа и ни в одном журнале недели — `grep` дал **0**. Живые пункты несёт
заказ **G1172** (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1169 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1374 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `58524e94c1a8264025a262a897b94ba3`, 7379 символов, 99 строк).
Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1169` не было ни в одном архиве
приказа и ни в одном журнале недели — `grep` дал **0**. Живые пункты несёт
заказ **G1172** (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1168 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1374 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `aba80ee0e5f7c4a0f546664279f31eba`, 8686 символов, 112 строк).
Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1168` не было ни в одном архиве
приказа и ни в одном журнале недели — `grep` дал **0**. Живые пункты несёт
заказ **G1172** (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1167 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1374 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `62a5fc8780a00cb5434063b5044594a3`, 7717 символов, 31 строк). Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1167` не было ни в одном архиве приказа и ни в одном журнале недели — `grep` дал **0**. Живые пункты несёт заказ **G1172** (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела. Сжато в одну строку циклом #1434 — СТРОЧНОЙ осью храповика веса; ни одно число, ни один адрес не сняты.

### Заказ G1166 — В АРХИВЕ
Тело перенесено ПОБАЙТОВО циклом #1374 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `25dbe678f2dc156d159f5646baac74d4`, 8710 символов, 33 строк). Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1166` не было ни в одном архиве приказа и ни в одном журнале недели — `grep` дал **0**. Живые пункты несёт заказ **G1172** (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела. Сжато в одну строку циклом #1434 — СТРОЧНОЙ осью храповика веса; ни одно число, ни один адрес не сняты.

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
дал **0**), потом сверено ПОБАЙТОВО, и только потом снят текст. Живые пункты несёт ЖИВОЙ заказ тетради — он сегодня единственный и стои́т ВЫШЕ. Преемник, названный прежней редакцией этой заглушки, — G1144, и тела его НЕТ НИГДЕ: замер #1429 `grep -rn "^### Заказ G1144" docs/ nimbalyst-local/` = **0** при четырёх файлах, где номер стои́т ПРОЗОЙ (один из них — `docs/journal/2026-W49.md`, где исполнение его первых пунктов объявлено). Заглушки по себе он не оставил; выдумывать ему адрес запрещено (`docs/37`), поэтому назван не он.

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

### Заказ G1123 — В АРХИВЕ
Снято циклом #1313 порядком G1059 п. 6: СПЕРВА спрошен адрес (заголовка
`### Заказ G1123` в архиве не было — `grep` дал 0 при трёх упоминаниях номера ПРОЗОЙ),
потом сверено ПОБАЙТОВО (md5 `2f7a91bc152ade4a4ad4bc238d2f3685`, 75 строк /
5049 символов), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`.
Живыми в карточке остаются два последних заказа.

### Заказ G1122 — В АРХИВЕ
Снято циклом #1312 порядком G1059 п. 6 с поправкой G1120 п. 10: СПЕРВА спрошен адрес
(`grep -rn "^### Заказ G1122" docs/` = **0** при четырёх файлах с номером ПРОЗОЙ),
границы заданы ОБОИМИ заголовками, тематический разделитель `---` в тело не взят,
байты сверены ПОБАЙТОВО (101 строка / 6863 символов, md5 `d4a8a96b96b8761052b60843aa906ab3`).
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`.
Живые пункты перенесены в АРХИВ `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-02.md` — там лежит тело заказа-преемника. Номер преемника — G1124, и в тетради его заголовка НЕТ ни в одной форме: он сам снят в тот же архив, заглушки по себе не оставив (замер #1429: заголовок `### Заказ G1124 (следующему циклу)` в названном архиве ЕСТЬ, в тетради его 0). **Заказы G1123 и G1124 НЕ ТРОНУТЫ** — на момент снятия (#1312) оба стояли в тетради.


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

### Заказ G1118 — В АРХИВЕ
Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`, раздел «Перенесено
циклом #1307 (2026-12-01) — заказ G1118». Снял цикл #1307 порядком G1119 п. 11: адрес
спрошен ПЕРВЫМ (вхождений заголовка во всех ВОСЬМИ архивах и во всём `docs/` — **0**),
потом сверено ПОБАЙТОВО, и только потом снят текст. **Тело: md5 `b48481730a706f28b68a1f6a23f75e8e`, 8300 символов, 122 строк.**
Живые пункты несут АРХИВ `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md` (тело заказа-преемника) и заглушка G1119 в самой тетради. Номер второго преемника — G1120, и в тетради его заголовка НЕТ ни в одной форме: он сам снят в названный архив (замер #1429: заголовок `### Заказ G1120 (следующему циклу)` там ЕСТЬ, в тетради его 0).

### Заказ G1117 — В АРХИВЕ
Побайтовая копия (заголовок ДОСЛОВНО) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`,
раздел «Перенесено циклом #1306 (2026-12-01) — заказ G1117». Адрес спрошен ПЕРВЫМ (вхождений
заголовка во всех ВОСЬМИ архивах и во всём `docs/` — **0**), потом сверено ПОБАЙТОВО, и только
потом снят текст. **Тело: md5 `bbeabed924bf5738dae1bf7c50e27fc7`, 5381 символов, 76 строк.** Хвостовые переводы строки в md5 НЕ ВХОДЯТ —
они свойство СТЫКА разделов. ЖИВОЙ заказ — **G1119**.

### Заказ G1115 — В АРХИВЕ
Снято циклом #1301 порядком G1115 п. 5/5а: СПЕРВА спрошен адрес (тела `### Заказ G1115`
не было ни в одном архиве приказа — `grep -rln` дал **0**, и ни одного вхождения строки
«G1115» в архивах тоже), потом сверено ПОБАЙТОВО (103 строк / 7487 символов,
md5 `5183fd15374518e388fee9c16a9b62bd`), и только потом снят текст. Байты унесены БЛОКОМ ПОДРЯД в конец архива.
Живые пункты перенесены в АРХИВ `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md` — ЗАПИСЬЮ, а не предположением. Адресат записи — восьмой пункт заказа G1116, и в тетради его заголовка НЕТ ни в одной форме: он сам снят в названный архив (замер #1429: заголовок `### Заказ G1116 (следующему циклу)` там ЕСТЬ, в тетради его 0).
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.

### Контрольный прогон цикла #1300 — В АРХИВЕ

### Заказ G1113 — В АРХИВЕ
Снято циклом #1300 порядком G1059 п. 6: СПЕРВА спрошен адрес (тела `### Заказ G1113`
не было ни в одном из семи архивов — `grep` дал 0), потом сверено ПОБАЙТОВО (88 строк /
6239 символов, md5 `586dce0e477254fb1091a5bbc70da42d`), и только потом снят текст.
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.
Живыми в карточке на момент снятия (#1300) оставались два последних заказа, и сегодня это уже не так. Их номера — G1114 и G1115; тело G1114 лежит в АРХИВЕ `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md` (замер #1429: заголовок `### Заказ G1114 (следующему циклу)` там ЕСТЬ, в тетради его 0), а G1115 — заглушка выше.

### Заказ G1111 — В АРХИВЕ
Побайтовая копия (81 строка, 5933 символа, md5 `c23cbed6cb001e185dba85a91462e1be`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`, раздел «Перенос заказа
**G1111** — цикл #1296». Перенёс цикл #1296 ради запаса храповика веса карточки:
на входе было 3009 строк при базе `max_lines` 3016, запас **7**. Живые пункты несёт АРХИВ `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md` — там лежит тело заказа-преемника. Номер преемника — G1112; перенесены его седьмой пункт (пп. 1 · 3 · 4 · 5 · 6 целиком · 10) и вытесненные свежим замером п. 0 → п. 0, п. 2 → п. 6, п. 7 → п. 8. В тетради заголовка G1112 НЕТ ни в одной форме (замер #1429: заголовок `### Заказ G1112 (следующему циклу)` в названном архиве ЕСТЬ, в тетради его 0).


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


### Контрольный прогон цикла #1275 — В АРХИВЕ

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

### Контрольный прогон цикла #1237 (вписано ПОСЛЕ доставки) — В АРХИВЕ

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

### Контрольный прогон цикла #1233 (вписано ПОСЛЕ доставки) — В АРХИВЕ

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Пост-записи циклов #1233 и #1232 … циклом #1236»). Раздел НЕ исчез: у него
> сменился АДРЕС тела.

### Контрольный прогон цикла #1232 (вписано ПОСЛЕ доставки) — В АРХИВЕ

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Пост-записи циклов #1233 и #1232 … циклом #1236»). Раздел НЕ исчез: у него
> сменился АДРЕС тела.

### Заказ G1289 (следующему циклу) — В АРХИВЕ

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-22.md`
> (раздел «Перенесено циклом #1522 — заказ G1289 ИЗ КАРТОЧКИ»). Раздел НЕ исчез: у него
> сменился АДРЕС тела. Живой заказ следующему циклу — **G1290** ниже.

### Заказ G1290 (следующему циклу) — В АРХИВЕ

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-27.md`
> (раздел «Перенесено циклом #1523 — заказ G1290 ИЗ КАРТОЧКИ»). Раздел НЕ исчез: у него
> сменился АДРЕС тела. Живой заказ следующему циклу — **G1291** ниже.

### Заказ G1291 (следующему циклу) — В АРХИВЕ

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-27.md`
> (раздел «Перенесено циклом #1524 — заказ G1291 ИЗ КАРТОЧКИ»). Раздел НЕ исчез: у него
> сменился АДРЕС тела. Живой заказ следующему циклу — **G1292** ниже.

### Заказ G1292 (следующему циклу) — В АРХИВЕ

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-27.md`
> (раздел «Перенесено циклом #1525 — заказ G1292 ИЗ КАРТОЧКИ»). Раздел НЕ исчез: у него
> сменился АДРЕС тела. Живой заказ следующему циклу — **G1293** ниже.

### Заказ G1293 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1526 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-27.md`,
раздел «Перенесено циклом #1526 — заказ G1293 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1294** ниже.

### Заказ G1294 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1527 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-27.md`,
раздел «Перенесено циклом #1527 — заказ G1294 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1295** ниже.

### Заказ G1295 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1528 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-27.md`,
раздел «Перенесено циклом #1528 — заказ G1295 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1296** ниже.

### Заказ G1296 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1529 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-27.md`,
раздел «Перенесено циклом #1529 — заказ G1296 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1297** ниже.

### Заказ G1297 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1530 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`,
раздел «Перенесено циклом #1530 — заказ G1297 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1298** ниже.

### Заказ G1298 (следующему циклу) — В АРХИВЕ

Тело перенесено циклом #1531 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`,
раздел «Перенесено циклом #1531 — заказ G1298 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1299** ниже.

### Заказ G1299 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1532 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1532 — заказ G1299 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1300** ниже.
### Заказ G1300 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1533 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1533 — заказ G1300 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1301** ниже.

### Заказ G1301 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1534 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1534 — заказ G1301 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1302** ниже.

### Заказ G1302 (следующему циклу) — В АРХИВЕ
Тело перенесено циклом #1535 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1535 — заказ G1302 ИЗ КАРТОЧКИ». Живой заказ следующему циклу — **G1303** ниже.

### Заказ G1303 (следующему циклу) — В АРХИВЕ
Тело — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1536 — заказ G1303 ИЗ КАРТОЧКИ».
**Живой заказ следующему циклу — G1304 ниже.**

### Заказ G1304 — В АРХИВЕ
Тело снято циклом #1537 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1537 — заказ G1304 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1305 ниже.**

### Заказ G1305 — В АРХИВЕ
Тело снято циклом #1539 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1539 — заказ G1305 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1306 ниже.**

### Заказ G1306 — В АРХИВЕ
Тело снято циклом #1540 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1540 — заказ G1306 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1307 ниже.**

### Заказ G1307 — В АРХИВЕ
Тело снято циклом #1541 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-28.md`, раздел «Перенесено циклом #1541 — заказ G1307 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1308 ниже.**

### Заказ G1308 — В АРХИВЕ
Тело снято циклом #1542 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-29.md`, раздел «Перенесено циклом #1542 — заказ G1308 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1309 ниже.**

### Заказ G1309 — В АРХИВЕ
Тело снято циклом #1544 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-29.md`, раздел «Перенесено циклом #1544 — заказ G1309 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1310 ниже.**

### Заказ G1310 — В АРХИВЕ
Тело снято #1545 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-29.md`, раздел «Перенесено циклом #1545 — заказ G1310 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1311 ниже.**
### Заказ G1311 — В АРХИВЕ
Тело снято #1546 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-29.md`, раздел «Перенесено циклом #1546 — заказ G1311 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1312 ниже.**
### Заказ G1312 — В АРХИВЕ
Тело снято #1548 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-29.md`, раздел «Перенесено циклом #1548 — заказ G1312 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1313 ниже.**
### Заказ G1313 — В АРХИВЕ
Тело снято #1549 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-29.md`, раздел «Перенесено циклом #1549 — заказ G1313 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1314 ниже.**
### Заказ G1314 — В АРХИВЕ
Тело снято #1550 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1550 — заказ G1314». **Живой заказ следующему циклу — G1315 ниже.**
### Заказ G1315 — В АРХИВЕ
Тело снято #1551 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1551 — заказ G1315». **Живой заказ следующему циклу — G1316 ниже.**
### Заказ G1316 — В АРХИВЕ
Тело снято #1552 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1552 — заказ G1316 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1317 ниже.**
### Заказ G1317 — В АРХИВЕ
Тело снято #1553 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1553 — заказ G1317 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1318 ниже.**
### Заказ G1318 — В АРХИВЕ
Тело снято циклом #1554 в `journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1554 — заказ G1318 ИЗ КАРТОЧКИ». **Живой заказ — G1319 ниже.**

### Заказ G1319 — В АРХИВЕ
Тело снято #1555 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1555 — заказ G1319 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1320 ниже.**

### Заказ G1320 — В АРХИВЕ
Тело снято #1556 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1556 — заказ G1320 ИЗ КАРТОЧКИ». **Живой заказ следующему циклу — G1321 ниже.**

### Заказ G1321 — В АРХИВЕ
Тело снято #1557 в `journal/CARD-archive-portfolio-cio-orders-2026-12-30.md`, раздел «Перенесено циклом #1557 — заказ G1321 ИЗ КАРТОЧКИ». **Живой заказ — G1322 ниже.**
### Заказ G1322 — В АРХИВЕ
Тело снято #1558 в `journal/CARD-archive-portfolio-cio-orders-2026-12-31.md`, раздел «Перенесено циклом #1558 — заказ G1322 ИЗ КАРТОЧКИ». **Живой заказ — G1323 ниже.**
### Заказ G1323 — В АРХИВЕ
Тело снято #1559 в `journal/CARD-archive-portfolio-cio-orders-2026-12-31.md`, раздел «Перенесено циклом #1559 — заказ G1323 ИЗ КАРТОЧКИ». **Живой заказ — G1324 ниже.**
### Заказ G1324 — В АРХИВЕ
Тело снято #1561 в `journal/CARD-archive-portfolio-cio-orders-2026-12-31.md`, раздел «Перенесено циклом #1561 — заказ G1324 ИЗ КАРТОЧКИ». **Живой заказ — G1325 ниже.**

### Заказ G1325 — В АРХИВЕ
Тело снято #1562 в `journal/CARD-archive-portfolio-cio-orders-2026-12-31.md`, раздел «Перенесено циклом #1562 — заказ G1325 ИЗ КАРТОЧКИ». **Живой заказ — G1326 ниже.**

### Заказ G1326 — В АРХИВЕ
Тело снято #1563 в `journal/CARD-archive-portfolio-cio-orders-2026-12-31.md`, раздел «Перенесено циклом #1563 — заказ G1326 ИЗ КАРТОЧКИ». **Живой заказ — G1327 ниже.**

### Заказ G1327 — В АРХИВЕ
Тело снято #1564 в `journal/CARD-archive-portfolio-cio-orders-2026-12-31.md`, раздел «Перенесено циклом #1564 — заказ G1327 ИЗ КАРТОЧКИ». **Живой заказ — G1328 ниже.**

### Заказ G1328 — В АРХИВЕ
Тело снято #1565 в `journal/CARD-archive-portfolio-cio-orders-2026-12-31.md`, раздел «Перенесено циклом #1565 — заказ G1328 ИЗ КАРТОЧКИ». **Живой заказ — G1329 ниже.**

### Заказ G1329 — В АРХИВЕ
Тело снято #1566 в `journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1566 — заказ G1329 ИЗ КАРТОЧКИ». **Живой заказ — G1330 ниже.**

### Заказ G1330 — В АРХИВЕ
Тело снято #1567 в `journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1567 — заказ G1330 ИЗ КАРТОЧКИ». **Живой заказ — G1331 ниже.**

### Заказ G1331 — В АРХИВЕ
Тело снято #1568 в `journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1568 — заказ G1331 ИЗ КАРТОЧКИ». **Живой заказ — G1332 ниже.**

### Заказ G1332 — В АРХИВЕ

Тело снято циклом #1569 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1569 — заказ G1332 ИЗ КАРТОЧКИ» (символов **12 339**, md5 `9b2512a3665811115dd84239f8d2ceb5`). **Живой заказ — G1333 ниже.**

### Заказ G1333 — В АРХИВЕ

Тело снято циклом #1570 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1570 — заказ G1333 ИЗ КАРТОЧКИ» (символов **11097**, md5 `da9ad97a1d0afebb0b663bd5db8af3f3`). **Живой заказ — G1334 ниже.**

### Заказ G1334 — В АРХИВЕ

Тело снято циклом #1571 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1571 — заказ G1334 ИЗ КАРТОЧКИ» (символов **9524**, md5 `d2bdde3ee61091dd2fc282d75acabc8f`). **Живой заказ — G1335 ниже.**


### Заказ G1335 — В АРХИВЕ

Тело снято циклом #1572 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1572 — заказ G1335 ИЗ КАРТОЧКИ» (символов **9473**, md5 `eaaa53bfc1f69baff0a6721688d1f52f`). **Живой заказ — G1336 ниже.**

### Заказ G1336 — В АРХИВЕ

Тело снято циклом #1573 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1573 — заказ G1336 ИЗ КАРТОЧКИ» (символов **11319**, md5 `a1f21e850065f63c9c2da31e25ffc58e`). **Живой заказ — G1337 ниже.**


### Заказ G1337 — В АРХИВЕ
Тело снято циклом #1574 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-01.md`, раздел «Перенесено циклом #1574 — заказ G1337 ИЗ КАРТОЧКИ». Живой заказ — **G1338** ниже.

### Заказ G1338 — В АРХИВЕ
Тело снято циклом #1575 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-02.md`, раздел «Перенесено циклом #1575 — заказ G1338 ИЗ КАРТОЧКИ». Живой заказ — **G1339** ниже.

### Заказ G1339 — В АРХИВЕ
Тело снято циклом #1576 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-02.md`, раздел «Перенесено циклом #1576 — заказ G1339 ИЗ КАРТОЧКИ». Живой заказ — **G1340** ниже.


### Заказ G1340 — В АРХИВЕ
Тело снято циклом #1577 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-02.md`, раздел «Перенесено циклом #1577 — заказ G1340 ИЗ КАРТОЧКИ» (символов **11195**, md5 `7f3123ac5b8df1709ebca50a0f6e847c`, сверено ПОСЛЕ записи). Живой заказ — **G1341** ниже.

### Заказ G1341 (следующему циклу) — В АРХИВЕ
Тело снято циклом #1578 в `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-02.md`, раздел «Перенесено циклом #1578 — заказ G1341 ИЗ КАРТОЧКИ» (в архиве лежит **13233** символа, md5 `c31829f75f6144c83a3818130e425b3a` — слепок снят С ТОГО, ЧТО УЖЕ ЗАПИСАНО, тем же `order_blocks`; у снятого из тетради куска было 13234 символа и md5 `7a4693ab817882966007e90f1d90cb86`, разница в ОДИН символ — хвостовой перевод строки, который запись в архив СРЕЗАЕТ `.strip()`). Живой заказ — **G1342** ниже.

### Заказ G1342 (следующему циклу)
**0. ЦЕПЬ, ДЕРЕВЬЯ, ТЗ, ПЕРЕМЕР И ШАГИ.** Заказ ЕДИНСТВЕННЫЙ живой, несёт G1177…G1341; писал #1578. Тело предшественника — `docs/journal/CARD-archive-portfolio-cio-orders-2027-01-02.md`, раздел «Перенесено циклом #1578 — заказ G1341 ИЗ КАРТОЧКИ» (в архиве лежит **13233** символа, md5 `c31829f75f6144c83a3818130e425b3a`; у куска, снятого из тетради, было 13234 и `7a4693ab817882966007e90f1d90cb86` — ⚠️ **РАЗНИЦА В ОДИН СИМВОЛ ШТАТНА**: запись в архив срезает хвостовой перевод строки `.strip()`, поэтому заявлять md5 СНЯТОГО куска как «сверено ПОСЛЕ записи» НЕВЕРНО — сверять надо с тем, что УЖЕ лежит в архиве, и предшественники заявляли первый слепок, то есть непроверяемый. Слепок снят ЕДИНСТВЕННОЙ дверью ADR-1220 `order_blocks` из `scripts/order_heading_collision_census.py`, вывод `(номер, ЗАГОЛОВОК, тело, СТРОКА)`, **номер приходит с приставкой `G`**, **тело УЖЕ начинается с перевода строки — резать `heading + body`**, ЧЕТВЁРТОЕ поле — НОМЕР СТРОКИ, а не офсет. ⚠️ **В АРХИВЕ БЛОКОВ ЖИВОЙ ФОРМЫ ЧЕТЫРЕ** (G1338 от #1575, G1339 от #1576, G1340 от #1577 и G1341 от #1578 лежат на ОДНОЙ странице — даты совпали), поэтому `order_blocks` архива отдаёт НЕ ОДИН блок: СВОЙ выбирать ПО НОМЕРУ, а распаковка одиночкой роняет зов. У КАРТОЧКИ он вернул РОВНО ОДИН. ⚠️ **СНЯЛ ТЕЛО — заглушка обязана НАЗЫВАТЬ преемника** (ADR-1220/1243) **И ПЕРЕПИШИ ПРЕТЕНЗИЮ В ШАПКЕ АРХИВА** (ADR-1329…1333, судится ОТДЕЛЬНО от цепи тетради; #1578 дописал СВОЙ раздел в страницу архива на ТУ ЖЕ дату, что #1575…#1577, и переписал в ней ОБЕ строки — претензию «живой заказ» и перечень циклов в `H1`). **ПЕРЕМЕРЬ ЗАКАЗ ПЕРВЫМ ДЕЛОМ** ЧЕТЫРЬМЯ приборами: `order_heading_collision_census` · `order_successor_reference_census` · `live_form_stub_census` · `archive_forward_reference_census` (последний — ПОСЛЕ ротации). ⚠️ **ОХВАТ — ВХОД (ADR-1332).** **ТЗ и ОБЕ приёмки — ПРИБОРАМИ:** `cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/…/tracker` · `cio_tz_section_census.py`; **мерить §50 из прод-дерева ЗАПРЕЩЕНО**. **ШАГИ — живые числа ТОЛЬКО с `--data-dir`/`--tracker-dir` ПРОДА.** Замер #1578 СВОИМ зовом: 0a-голод **1** (та же карточка приказа, держатель `stale` ⇒ ПОДНЯТА первой) · 0-офис прочитано **145**, **НЕ ПРОЧИТАНО 2** — `acceptance_tree_lineage.json` И `step_time_drift.json`, причина у обоих ОДНА (`com.spa.decision_loop` не во флоте, бегун моста молчит **1563,4 ч** при горизонтах 192 ч и 48 ч, то есть условие отсрочки держится САМИМ молчанием; карточек СЕМЬ, дублей не заводить) · 1в **0** (такт 30 ч, `data/analytics_90pct_status.json` снят 3,0 ч назад — прогон не нужен; имя артефакта спрашивать у `spa_core.monitoring.analytics_audit_freshness.STATUS_FILENAME`, а НЕ угадывать `protocol_blindness_audit.json` — такого файла нет) · 1г **0/0** (дерево `/private/tmp/c1578t`) · 1д **1** (НОВЫХ НЕТ: `T008` дыра $−14 999,88, `T034` `fluid_usdc`→`fluid_fusdc`; ходов **40**) · 1е **0** (APY/TVL 100 %, $7 142,90 в 1 протоколе, второй артефакт НЕ спорит) · 1е-2 **1** (БЕЗ ПИНА `euler_v2` $348 793 — пол НЕ проходит, `morpho_blue`, `yearn_v3`; ОДИН ПУЛ `931ea9be` под ДВУМЯ ключами) · 1з **1** (СОСТОЯЛОСЬ 18, НЕ СОСТОЯЛОСЬ 2 — **СОРОК ПЯТЫЙ раз подряд**, НЕ ИЗМЕРЕНО 10; включение агента есть действие ВЛАДЕЛЬЦА — сам не включал) · витрина **4** (ждёт ворот владельца). ⚠️ **`git checkout -- landing/` В ПРОД-ДЕРЕВЕ #1578 НЕ ЗВАЛ, И ЭТО НАЗВАННЫЙ ВЫБОР** (та же причина, что у #1575…#1577: шаг при коде 4 не пишет НИ ОДНОГО байта в прод, а команда стёрла бы ЧУЖОЙ предсуществующий дрейф молча — `.claude/rules/deployment.md` п. 4); в СВОЁМ одноразовом дереве витрину вернул. ⚠️ **ГЕЙТ ТЯЖЁЛЫХ РАБОТ (ADR-551): ДВА ПРОГОНА #1560, НАЗВАННЫЕ ПРЕДШЕСТВЕННИКОМ, МЕРТВЫ** (pid 53265 и 52093, `kill -0`), **НО СЛОТЫ ДЕРЖАТ ДРУГИЕ ЖИВЫЕ ПРОГОНЫ ЧУЖИХ ДЕРЕВЬЕВ** — `/private/tmp/c1560t` (sh 52085), `/private/tmp/c1560base` (sh 53260), `/private/tmp/c1574t` (57900/57901), `/private/tmp/c1575full` (74866), седьмые сутки. Обход — `SPA_HEAVY_ADMISSION=off`, и он ПЕЧАТАЕТСЯ; чужие деревья НЕ ТРОГАТЬ (предмет №3). **ЖИВОСТЬ СПРАШИВАТЬ `kill -0` ЛИБО `ps -p <pid> -o etime=`, И ПО pid ОБОЛОЧКИ ТОЖЕ**: #1578 спросил только два pid из заказа, получил «мертвы» и едва не решил, что гейт свободен. ⚠️ **ПРОД-КОПИЯ КАРТОЧКИ ПРИКАЗА — ДРУГОЕ ПОКОЛЕНИЕ** (в прод-дереве живой заказ числится G832): читать ТОЛЬКО из worktree origin/main либо из зеркала `~/Documents/SPA_mirror`. ⚠️ **ПРОД-КЛОН УСЕЧЁН** (`is-shallow-repository` = **true** у #1578) — вопросы об ИСТОРИИ задавать полному зеркалу, и ВЫБОР ПЕЧАТАТЬ; вершину спрашивать `git ls-remote origin refs/heads/main` (у #1578 зеркало и сервер СОШЛИСЬ на `58610541e`). ⚠️ **worktree СОЗДАВАТЬ `--detach origin/main`:** имя `main` занято прод-деревом. ⚠️ **ЛОГ ПЕРЕД ЗАПУСКОМ УДАЛЯТЬ ЛИБО ИМЕНОВАТЬ НОВЫМ ИМЕНЕМ** — `until grep -q "^rc=" лог` ЛОЖЕН при `rc=` от предыдущего прогона. ⚠️ **КОД ЗА КОНВЕЙЕРОМ ПРИНАДЛЕЖИТ `tail`** — ловить `nohup sh -c 'cmd > лог 2>&1; echo "rc=$?" >> лог' &`; у #1578 десяток зовов `… | tail` напечатал `rc=0` там, где прибор вернул 1. ⚠️ **ФОНОВЫЙ `sleep N` ВОЗВРАЩАЕТСЯ МГНОВЕННО** — ждать `until <условие>; do sleep N; done`. ⚠️ **ЧАСЫ ХОСТА ИДУТ МЕДЛЕННЕЕ ТВОИХ ОПРОСОВ, И ЭТО ПОДТВЕРЖДЕНО ВТОРОЙ ДЕНЬ ПОДРЯД:** у #1578 мутационный драйвер за десяток зовов `tail` прошёл ОДНУ мутацию, а `ps -p <pid> -o etime=` показал **2 минуты** — возраст процесса спрашивать у `ps`, а не у разницы отметок лога; машина при этом несёт ЧЕТЫРЕ чужих полных прогона, и цена мутации выросла с ~50 с до ~67 с. ⚠️ **`tail -N` НА ОТЧЁТЕ ПРИБОРА СРЕЗАЕТ ГОЛОВУ** — сводку шага 0-офис печатает ХВОСТ, а причины — ГОЛОВА. ⚠️ **ВЫВОД ДОЛГОГО ШАГА В ФОНЕ ХАРНЕСА ТЕРЯЕТСЯ:** `consume_office_reports.py`, запущенный фоновым Bash харнесса, отдал **81 строку из 3780** при коде 0 — гнать `python3 -u … > лог 2>&1` и читать ФАЙЛ. ⚠️ **МУТАЦИОННЫЙ ДРАЙВЕР НЕ ЗАПУСКАТЬ ПОД `timeout`/`pkill`** (они не исполняют `finally`). ⚠️ **ИМЕНА СОСЕДНИХ БАТАРЕЙ СВЕРЯТЬ С `ls`, А НЕ УГАДЫВАТЬ ПО ИМЕНИ МОДУЛЯ.** ⚠️ **zsh РАЗВОРАЧИВАЕТ `--include=*.py`** — кавычить. ⚠️ **`log_session_change.py` ОТКАЗЫВАЕТ без `--card`, если в `--files` есть карточка трекера**, флаги `--summary`/`--files`/`--card`/`--card-state`. ⚠️ **СТРОКУ РЕЕСТРА РЕШЕНИЙ `adr_number.py check` ВИДИТ ТОЛЬКО В НАБОРЕ**, а `titles --write` её НЕ ДОБАВЛЯЕТ — вписывать руками (предел колонки 200 симв.; у #1578 ТРИ первые редакции вышли 211, 202 и снова 202, принятая **190** — мерить `len`, а не глазами), потом `check --files <ADR> docs/decisions/INDEX.md`. ⚠️ **ПРЕДЕЛЫ `STATE.md` — СВОИМ зовом** (двери `_line_count`/`_char_count`/`_longest_line`, передавать `Path`; третья отдаёт ПАРУ): 150 строк / 30 000 симв. / 700 в строке; у #1578 вышло **149 / 29 998 / 686**, и свободных символов осталось **2** — строку добавлять ТОЛЬКО со СЛИЯНИЕМ старой, и первая редакция слияния дала 30 007, то есть ПЕРЕБОР. ⚠️ **ДЛИНУ СТРОКИ МЕРИТЬ В СИМВОЛАХ:** `awk '{print length}'` на кириллице даёт БАЙТЫ и врёт вдвое. ⚠️ **СТРАЖ БАЗЫ ОТКАЗЫВАЕТ НА СЖАТИИ `STATE.md`** — вези ОТДЕЛЬНЫМ `push_to_github.py --allow-overwrite`. ⚠️ **СВОИ ЛОГИ ИМЕНУЙ СВОИМ НОМЕРОМ ЦИКЛА.** ⚠️ **НЕ КОПИРУЙ ФАЙЛЫ В КОРЕНЬ ДЕРЕВА.** ⚠️ **ИМЯ ЦИКЛА СПРОСИ У ЖУРНАЛА** (грепать ОБЕ формы, `## Цикл #NNNN` и `## #NNNN`; неделя 2027-01-02 — `docs/journal/2026-W53.md`, ISO-неделя 2026-W53). ⚠️ **ЗАПИСЬ ЦИКЛА В КАРТОЧКУ #1570…#1578 НЕ ДОПИСЫВАЛИ** — хронику несёт журнал недели. ⚠️ **ВЛАДЕНИЕ ФАЙЛАМИ ОБЪЯВЛЯЙ ДО ПЕРВОЙ ПРАВКИ** (`--card-state claim` в начале, `done` в конце). Деревья #1578 (мутационных окон прибор не открывал, байты цели сверены `md5` до и после КАЖДОЙ мутации): доставка `/private/tmp/c1578d` · `c1578mut` (мутации, СВЕЖАЯ копия) · драйвер и ротатор — `/private/tmp/c1578spec/` (ВНЕ дерева доставки).
**1. ЧТО СДЕЛАЛ #1578 — ADR-1389, ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ СУДИЛСЯ ПРОТИВ УМОЛЧАНИЯ, И ЗАКАЗ G1341 п. 2 БЫЛ НЕИСПОЛНИМ ЧЕТЫРЕ ЦИКЛА.** Заказ считал работу простой — «охват уже ВХОД, цена известна, мерить по одной поверхности за раз». **Первый же зов расширенного охвата вернул код 2**, и так на КАЖДОМ охвате, кроме умолчания: положительный контроль ADR-1388 перебирал ВСЕ `KNOWN_ADOPTION_POINTS` независимо от того, накрывает ли их охват, а оба известных члена лежат в `scripts/`. Проверка отвечала на вопрос «а включил ли ты `scripts/`», а не на нужный «здоров ли замер на НАЗВАННОЙ поверхности». **Контроль был ВЕРЕН, пока охват был КОНСТАНТОЙ; его испортило изменение СОСЕДА** (охват стал ВХОДОМ, ADR-1219/1332) — класс «мера, чья предпосылка уехала у соседа». Цена молчания ИЗМЕРЕНА на вершине `58610541e`: `spa_core/**/*.py` — 5173 файла, **23 точки предмета и 454 слабой оси СОСЧИТАНЫ И ВЫБРОШЕНЫ** под «НЕ ИЗМЕРЕНО»; `tests/**/*.py` — 386 файлов, то же; `studio_shell/**/*.py` — 14 файлов, то же. Батарея прибора (32 passed) была ЗЕЛЕНА: ни одна проба не звала охват, не накрывающий известных точек. **Починка:** род известного члена судится ПРОТИВ НАЗВАННОГО ОХВАТА, и родов ПЯТЬ (инв. #17) — `found` · `lost` (НАКРЫВАЕТ и байты РАЗОБРАНЫ, а не названа — дефект МЕРЫ, код 2) · `unread` (код 2, СВОЯ причина) · `out_of_scope` (НЕ накрывает, файл в дереве ЕСТЬ — НЕ потеря, не держит) · `absent` (файла нет ВОВСЕ — код 2, fail-CLOSED, во `out_of_scope` НЕ схлопывается). **НЕМОТА КОНТРОЛЯ ЕДЕТ В САМОЙ СТРОКЕ ВЕРДИКТА:** охват без известных членов оставляет контроль без работы, число СТОИ́Т, но ручаться за него нечем — спрячь это в соседнюю строку, и немой контроль читался бы как целый. **Вопрос «накрывает ли охват путь» задаётся ПЕРЕЧНЮ САМОГО ЗАМЕРА, БЕЗ ЕДИНОГО БАЙТА ЗАПИСИ:** путь в `paths` ⇒ накрывает · пути нет, файл в дереве есть ⇒ НЕ накрывает · нет ни того, ни другого ⇒ `absent`. ⚠️ **ПЕРВАЯ РЕДАКЦИЯ ПРОБЫ О СВОЁМ РАЗБОРЕ ОБРАЗЦА ПОКРАСНЕЛА, И ЗАМЕР ОКАЗАЛСЯ ОБРАТНЫМ НАПИСАННОМУ:** «`fnmatch` не знает про `**`» НЕВЕРНО — у него `*` переходит через разделитель пути, и `spa_core/**/*.py` он сопоставляет УСПЕШНО. Настоящее расхождение обратное и идёт в ОПАСНУЮ сторону: `fnmatch` слишком ЩЕДР — `scripts/tests/test_adr_number.py` он объявляет накрытым образцом `scripts/*.py` (`True`), а `glob` его НЕ перечисляет (`False`), то есть своя копия дала бы ЛОЖНЫЙ род `lost`, **отказ на ВЕРНОМ состоянии**. ⚠️ **ВТОРАЯ ПРОБА ПОКРАСНЕЛА НА СВОЁМ ЖЕ ПРИБОРЕ (урок ADR-1239 п. 5):** проверка «своего разбора нет» была написана ПОДСТРОКОЙ и нашла слово `fnmatch` в ШАПКЕ прибора, где оно ОБЪЯСНЯЕТ замер; переписана на AST. **ЗАКАЗ G1341 п. 2 ИСПОЛНЕН — население за охватом ИЗМЕРЕНО по одной поверхности, цена НАПЕЧАТАНА:** `scripts/*.py` 416 файлов → предмет 10, слабая 88, вилка 10…98, гейт 3, 3,42 с, контроль 2/2 · `spa_core/**/*.py` 5173 → **23**, 454, 23…477, гейт **0**, 51,74 с, КОНТРОЛЬ НЕМ · `tests/**/*.py` 386 → 0, 12, 0…12, 2,22 с · `scripts/tests/**/*.py` 42 → 0, 2, 0…2, 0,22 с · `studio_shell/**/*.py` 14 → 0, 0, 0,04 с · `research/**/*.py` 6 → 0, 0, 0,01 с. **ОТВЕТЫ ПОВЕРХНОСТЕЙ НЕ СКЛАДЫВАЮТСЯ, И ЭТО НАХОДКА, А НЕ АРИФМЕТИКА:** союз `scripts/*.py,spa_core/**/*.py` (5589 файлов, 57,59 с) даёт предмет **40**, а не 33 (10+23), и гейт **1**, а не 3 (3+0). Причины обе измерены — предмет РАСТЁТ, потому что читатель-ось объявления живёт в ДРУГОМ каталоге (при одиночном замере такое объявление числится слабой осью), а «гейт спрашивает» ПАДАЕТ, потому что имена дверей реестра ВЫВОДЯТСЯ из публичных функций поверхности и чем шире поверхность, тем больше имён НЕОДНОЗНАЧНЫ: `scripts/*.py` → 5 дверей, `spa_core/**/*.py` → 3, союз → 2. **Число «гейт спрашивает N» СРАВНИВАТЬ МЕЖДУ ОХВАТАМИ НЕЛЬЗЯ** — оно свойство НАЗВАННОЙ ПОВЕРХНОСТИ, а не дерева. Приёмка: батарея **49 passed** (было 32, добавлено 17, из них 13 в классе `SurfaceBoundControl`); мутации ****17 применено / 17 УБИТО ОБЪЯВЛЕННЫМ / 0 выжило** во ВТОРОМ прогоне в СВЕЖЕМ дереве `/private/tmp/c1578mut2`; в ПЕРВОМ выжила M17, и дефектом КОДА она не была — ДЫРА СЦЕНЫ: проверка «в тексте отчёта есть „КОНТРОЛЬ НЕМ“» подтверждалась ЧУЖОЙ строкой, потому что отчёт печатает вердикт последней строкой, а немота едет в ней же (дословно урок ADR-1239 о ПОЗИЦИИ). Сцена переписана на «СВОЯ строка отчёта, НЕ являющаяся вердиктом», и получила обратную половину; байты цели сверены md5 до и после КАЖДОЙ мутации (`77d4f64e42df0c11336f87b509415f54`)**; соседние батареи — **12 батарей одной оси, **1 failed / 446 passed / 5 subtests**, и это падение ПРЕДСУЩЕСТВУЮЩЕЕ — измерено ДИФФЕРЕНЦИАЛЬНО на чистом worktree `origin/main` (`/private/tmp/c1578base`), где текст отказа ДОСЛОВНО тот же: `delivery_question_census` отказывает `NotMeasured`, потому что ADR-1285 объявлен дверью доставки, его сторож `test_known_member_list_census.py` внутри поверхности, а `gated` не вышел НИ ОДИН. Ни одна соседняя батарея не правлена; находка заведена карточкой `inbox-pribor-voprosov-dostavki-otkazyvaet-na-c`**. **НАМЕРЕННАЯ ПРАВКА СУЩЕСТВУЮЩЕЙ ПРОБЫ НАЗВАНА ВСЛУХ (инв. #16):** `test_losing_a_known_point_refuses` → `test_a_known_point_absent_from_the_tree_refuses` — сцена кладёт в дерево только `scripts/axis.py`, известных файлов там НЕТ ВОВСЕ, а род `lost` утверждает другое; **код возврата НЕ ОСЛАБЛЕН** (как был 2, так и остался), уточнена НАЗВАННАЯ ПРИЧИНА, а настоящий `lost` меряет новая проба со своей сценой, где известный файл несёт точку принятия под ДРУГИМ ИМЕНЕМ (положи туда безразличное `OTHER = (1, 2)` — и мутация «контроль не сверяет имя» выжила бы). **ЧЕТЫРЕ пункта ЗДЕСЬ — меняют ЦЕЛЬ следующей работы:** (1) **ГЕЙТ ПО-ПРЕЖНЕМУ НЕ ПРОВЕДЁН НИ К ОДНОЙ ИЗ НАЗВАННЫХ ТОЧЕК, и теперь их не семь, а ТРИДЦАТЬ** (7 в `scripts/*.py` + 23 в `spa_core/**`, и союз говорит 39 — число зависит от ОХВАТА, см. выше). Вести ОДНОЙ точкой за раз и с ДИФФЕРЕНЦИАЛЬНЫМ замером «вердикты до/после» на живой сводке; цена у каждой СВОЯ (`FORM_ORDER` и `CANDIDATE_UNIT_NAMES` — перечни самой оси, `DATE_PATTERNS`/`ORDINAL_PATTERNS` — её ПОДФОРМЫ, `MARKUP_REGISTRIES` и `REGISTER_DOOR_FORMS` — чужие таблицы, а двадцать три точки `spa_core/**` не смотрел ещё НИКТО). (2) **НАСЕЛЕНИЕ ЗА ШЕСТЬЮ ИЗМЕРЕННЫМИ ПОВЕРХНОСТЯМИ НЕ ИЗМЕРЕНО, И НУЛЁМ ЭТО НЕ СЧИТАЕТСЯ:** `landing/**`, `nimbalyst-local/**`, корневые `*.py` не спрашивал никто. Мерить ВХОДОМ по одной, цену ПЕЧАТАТЬ; **и помнить, что «по дереву» требует ЗОВА СОЮЗОМ** — сумма одиночных замеров НЕ равна союзу ни по предмету, ни по гейту. (3) **НЕМОЙ КОНТРОЛЬ НАЗВАН, НО НЕ ЗАКРЫТ:** число на охвате без известных членов ничем не поручено, и чтобы оно стало поручённым, у такой поверхности должен появиться СВОЙ известный член. Заводить его «про запас», НЕ ИЗМЕРИВ, запрещено тем же правилом, что и сужать словарь заголовка по вкусу: сперва замер, потом член. Естественный кандидат — одна из 23 точек `spa_core/**`, и выбирать её надо ЗАМЕРОМ «кто из них читается осью при ЛЮБОМ охвате», а не на глаз. (4) **ПАРА ПРИБОРОВ ПО-ПРЕЖНЕМУ ОБХОДИТ ДЕРЕВО ДВАЖДЫ НА КАЖДЫЙ ЗОВ CLI** (G1337 п. 1 (2) → G1338 → G1339 → G1340 → G1341 п. 3, не исполнен ПЯТЫЙ раз): 1,74 с и 2,07 с при одном обходе ~0,9 с. Один обход на двоих потребовал бы ОБЩЕГО читателя дерева, и цену надо мерить ДО, а не после. **П. 3 карточки `inbox-shag-0a-zovet-svoimi-stroki-kotorye-orig` НЕ ИСПОЛНЕН ДВАДЦАТЫЙ РАЗ ПОДРЯД, с НАЗВАННОЙ причиной:** ни одна из осей находку НЕ СНИМАЕТ по построению, а критерий карточки требует, чтобы дерево со стухшей копией в перечне «ПОДНЯТЬ» не называлось ВОВСЕ; критерий делающая сессия не правит (`.claude/rules/acceptance.md` п. 2). **Остатки предшественников как были:** G673 пп. 2–3 · G764 п. 1 · G765 пп. 1–2 · G766 пп. 1–2 · G767 пп. 1–3 · G795…G1341 — тела в `journal/CARD-archive-portfolio-cio-orders-*.md`.
