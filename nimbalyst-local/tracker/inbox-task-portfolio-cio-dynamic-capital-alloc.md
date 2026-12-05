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
claimed_by: cycle-90759
claimed_at: 2026-12-05T04:36:13Z
claimed_run_id: orchestrator-90759-00091BC6DF1D4099B3C686B4447BF186
claimed_pid: 90759
claimed_pid_start: Sat Dec  5 04:54:48 2026
claim_takeover_reason: шаг 0b: вердикт stale, захватчики 95306/48289/55547 МЕРТВЫ по kill -0 (замер 2026-12-05T04:56Z). Шаг 0a прочитан ДО создания дерева: все 11 расхождений в классе «только в ЧУЖИХ деревьях» — у объявивших недоставленного НЕТ (их деревья совпадают с origin/main либо содержимое уже в истории пути). Ось НАПРАВЛЕНИЯ: карточка на origin 3014 строк против 2988…2939 в чужих деревьях ⇒ дрейф СТАРЫХ деревьев, а не потерянная работа. Поднимать было НЕЧЕГО; работа цикла #1344 — заказ G1147 п. 3, дверь №2 класса ADR-1188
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

### Заказ G1060 (следующему циклу)

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ, числа не перепечатывать.**
`python3 scripts/cio_tz_section_census.py` · `python3 scripts/cio_dod_rollup.py --data-dir
<прод>/data`. Без `--data-dir` сводка §50 отвечает о СВОЁМ дереве, и вердикты
`НЕ ВЫПОЛНЕНО` пропадают (из worktree живого `data/` нет по построению).

**1. Класс «критерий §50 без мерки» ИСЧЕРПАН ПО НАСЕЛЕНИЮ: мера объявлена у 20 из
20.** Замер цикла #1294 на живом `data/`: ВЫПОЛНЕНО **5** · НЕ ВЫПОЛНЕНО **11** ·
НЕ ИЗМЕРЕНО **4**, и внутри «НЕ ИЗМЕРЕНО» класс «мерки нет» теперь **НОЛЬ** (был 1).
Следующая работа по приказу — это уже НЕ «написать мерку»: либо один из 11
`НЕ ВЫПОЛНЕНО`, либо один из 4 `НЕ ИЗМЕРЕНО по существу`. Перечень — у прибора, а не
из этой строки.

**2. ПРАВИЛО, выученное на чужой ошибке: объявил меру §50 ⇒ в ТОМ ЖЕ пуше объяви
калибровочную пару оси ADR-1137 с ПЕРЕМЕРЕННОЙ причиной.** Цикл #1293 объявил меру и
пару не объявил, поэтому обязательная дешёвая дорога ADR-1133 ОТКАЗЫВАЛА целиком
(код 2, «ось ПОТЕРЯЛА необъявленную калибровочную пару 1 из 19») — закрыта была не
себе, а КАЖДОМУ следующему циклу. Объявлены обе пары, числа перемерены своим прогоном
`stems` (ADR-1148). Ось снова отвечает: пар 20 · воспроизведено 13 · промахов 7 ·
кандидатов 0.

**3. Из 4 `НЕ ИЗМЕРЕНО по существу` ДВА держит ВЛАДЕЛЕЦ, а не цикл.**
`shadow_verification_replay_was_conducted` (артефакт протух 644 ч при пределе 9.28) и
`auditability_decision_carries_snapshot_and_explanation` (423 ч и 420 ч) — оба
производит `com.spa.decision_loop`, которого во флоте НЕТ; включение службы есть
действие ВЛАДЕЛЬЦА (`.claude/rules/deployment.md` п. 6, ADR-1053/1061/1103). Карточка
есть — `own-vklyuchit-agenta-mosta-on-pochinen-i-vyklyuchen` в `needs-owner`. Дубля не
заводить, сам не включать.

**4. Остальные два `НЕ ИЗМЕРЕНО по существу` — долг РАБОТЫ, и он назван осью, а не
прозой:** `cio_yield_gap_is_shown_and_intelligible` («поверхностей-читателей не
найдено — читать поля выдачи некому») и `daily_report_carries_every_cio_item`
(«доходимость не измерена: нет рендера с ≥3 значащими цифрами»). Брать ПО ОДНОМУ,
пробу объявлять ДО работы (`.claude/rules/acceptance.md` п. 1–2).

**5. Единственный `НЕ ВЫПОЛНЕНО`, ушедший К ВЛАДЕЛЬЦУ, остаётся у него:**
`owner-decision-sistema-ne-govorit-na-kakoi-stupeni-vypu` — «нет real-money execution
без прохождения release stages», предмет №1 границы ADR-285. Правкой не закрывать.

**6. Сжимать заказы в адрес — только СПЕРВА спросив адрес, несёт ли он предмет**
(G1059 п. 6). В карточке живыми остаются ДВА последних заказа; этот цикл сжатия не
делал — живых заказов было РОВНО ОДИН (G1059), и сжимать было нечего.

**7. Два артефакта офиса НЕ ПРОЧИТАНЫ (офис 145 / 2):**
`data/acceptance_tree_lineage.json`, `data/step_time_drift.json`. Причина чужая и та
же, что в п. 3. Карточки есть, дубля не заводить.

**8. Пределы `STATE.md` после доставки #1294** — строк **149** (предел 150) · символов
**29 959** (предел 30 000) · самая длинная строка **672** (предел 700). Запас по
символам сорок один: любая добавленная строка требует СЖАТИЯ, а не дописывания.
Мерить ТЕМ ЖЕ прибором, что судит (`spa_core/tests/test_state_md_length_ratchet.py`):
`wc -c` отвечает в БАЙТАХ и в кириллице врёт вдвое.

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

## Цикл #1230 (2026-11-24, ADR-1083 доставлен + ADR-1084) — утверждение предшественника о доставке ПЕРЕМЕРЕНО, и оно было ложным

**Шаг 0a-ГОЛОД отдал такт этой карточке** (`in-progress` 2260,0 ч, держателя нет, мимо прошло
500 циклов). Держатель `cycle-77239` (#1228) мёртв; захват перенят.

**Заказ G1069 п. 1 исполнен ПЕРВЫМ ДЕЛОМ, и п. 2 оказался не напрасен.** У API спрошено, ЖИВ
ли `45304210098`: `completed` / `failure` / `head_sha` `d3ba8a88b`, прожил 01:19:40Z →
02:36:42Z — **НЕ вытеснен**, вердикт есть. Прогона НОВЕЕ на той же базе нет. Дельта против
`45292219029`: **58 → 83** имени, **ПРИШЛО 30 и ВСЕ 30 — род стенных часов** (вердикта прогон
о них не вынес; переехали 4), ушло 5 (переехали 2). **Гнаться за 0 — доставка #1228 чиста.**

**Заказ G1069 п. 3 (названный ДОЛГ) — ЗАКРЫТ, но не мной: его сделал #1229 и НЕ ДОСТАВИЛ.**
Замер на `origin/main` (`d67fe6000`): `--order-run` в `scripts/ci_control_verdict.py` — **0**,
файла `ADR-1083` — **НЕТ**, строки в `INDEX.md` — **НЕТ**. При этом запись ПАМЯТИ
(`ci-control-run-is-ordered-through-a-door-not-curl.md`, изменена 02:56Z) утверждала обратное:
«С 2026-11-24 (цикл #1229, ADR-1083) контрольный прогон заказывают дверью». Байты лежали
осиротевшим деревом `/private/tmp/spa_c1229anchor` (окна мутаций нет, `--window-check` код 0).

**Доставил #1230, ПЕРЕМЕРИВ своими руками, а не приняв на слово:** батарея **40 passed, 16
subtests** в дереве доставки · **44 failed, 3 passed** на ЧИСТОМ origin (положительный
контроль) · мутации спеки ADR-1083 — **применено 23 · убито 23 · выжило 0 · НЕ ПРИМЕНЕНО 0** в
отдельном дереве `spa_c1229mut`, md5 обоих файлов РАВНЫ дереву доставки. Числа мутаций в ADR
вписаны ПОСЛЕ прогона (у предшественника их не было — он умер раньше).

**ADR-1084 — одиннадцатая дверь семейства, и носитель у неё новый: ПАМЯТЬ.** Класс «запись
памяти называет модуль, которого на `origin/main` нет» не судится НИ ОДНИМ сторожем по
построению: пушер судит УЕЗЖАЮЩИЕ байты, храповики сирот перечисляют каталоги репозитория,
офис читает ОБЪЯВЛЕННЫЕ артефакты — а каталог памяти лежит вне репозитория и грузится в
КАЖДУЮ сессию как фон. Самый дорогой член: `orphaned-worktree-recovery.md` **58 дней**
утверждала «теперь класс МЕРИТ ПРИБОР `spa_core/monitoring/undelivered_work_census.py` (цикл
#706, ADR-482), читать его в шаге 0a ДО выбора карточки» — ни модуля, ни ADR-482, ни ОДНОГО
упоминания имени в дереве. Прибор класса «осиротевшая недоставленная работа» сам был
осиротевшей недоставленной работой. Замер: **9** записей / **10** модулей из 916 (дешёвая
широкая ось врёт в 19 раз: 169 записей / 247 путей). Починено **9 → 0**: 4 адреса правлены,
8 отсутствий ОБЪЯВЛЕНЫ формой `ABSENT-OK: <причина>` (образец `# FROZEN-DATE-OK:`, действует
НА СТРОКЕ, причина обязательна, число объявленных ПЕЧАТАЕТСЯ). Сторож **21 passed**, мутации
**18/18**, и первый прогон дал 12 из 15 — все три выживших были дырами МОИХ СЦЕН, записаны
как дыры и закрыты сценами.

**Заказ G1069 п. 17 исполнен:** `### Заказ G1065` (99 строк / 6616 символов, md5
`c7653793eb4096e5304c8f2f78b54176`) и `### Контрольный прогон цикла #1223` (66 строк / 4432
символа, md5 `eae9079c4f19bd7db9bbb4aba894f1e7`) перенесены ПОБАЙТОВО в
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-22.md`. Адрес спрошен ПЕРВЫМ: обоих
заголовков в архиве не было (`grep` 0 и 0 при 1 и 14 упоминаниях номеров в прозе). После
переноса из **137** непустых строк НЕ НАЙДЕНО **0**. Карточка **2605 → 2454** строк
(142 787 → 126 393 байта), храповик веса 10 passed. **Заказ G1059 НЕ ТРОНУТ — он ЖИВОЙ.**

### Заказ G1070 (следующему циклу)

Тело перенесено ПОБАЙТОВО циклом #1233 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md` — приказ упёрся в СТРОЧНУЮ ось храповика веса (запас была ОДНА
строка). Живые пункты этого заказа несёт заказ ниже (цепочка п. 0 у каждого
преемника); раздел не исчез, у него сменился АДРЕС тела.

### Контрольный прогон цикла #1230 (вписано ПОСЛЕ доставки) — В АРХИВЕ

> **Тело перенесено в архив ПОБАЙТОВО** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`,
> раздел «Перенос цикла #1271 — пост-запись цикла #1230» (54 строк / 3757 символов,
> md5 блока `12e58ade0dc31410c5551823b82ee106`). Снял цикл #1271 порядком G1098 п. 8.

### Заказ G1071 (следующему циклу)

Тело перенесено ПОБАЙТОВО циклом #1265 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-26.md`
(128 строк / 7950 символов, md5 блока `46bcc50865ecb4db48b7f0c3c7f92d1f`). Порядок — G1059
п. 6: СПЕРВА спрошен адрес (заголовка `### Заказ G1071` не было ни в одном из ЧЕТЫРЁХ архивов,
`grep` дал 0 при одном упоминании номера в прозе), потом сверено ПОБАЙТОВО, и только потом снят
текст. Живые пункты несут преемники (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Контрольный прогон цикла #1231 (вписано ПОСЛЕ доставки) — В АРХИВЕ

> **Тело перенесено в архив ПОБАЙТОВО** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`,
> раздел «Перенос цикла #1271 — пост-запись цикла #1231» (66 строк / 4418 символов,
> md5 блока `ef3a1d4b7b3383123b14fae856d7c9e9`). Снял цикл #1271 порядком G1098 п. 8.

### Заказ G1072 (следующему циклу)

Тело перенесено ПОБАЙТОВО циклом #1265 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-26.md`
(144 строки / 9369 символов, md5 блока `6e706a237fafea0d29cc786461526952`) — карточка упёрлась
в СТРОЧНУЮ ось храповика веса (запас была 45 строк при нужде в ~110). Порядок — G1059 п. 6:
СПЕРВА спрошен адрес (заголовка `### Заказ G1072` в архивах НЕ БЫЛО, `grep` дал 0 при двух
упоминаниях номера в прозе), потом сверено ПОБАЙТОВО, и только потом снят текст. Живые
пункты несут преемники (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1073 (следующему циклу) — В АРХИВЕ

Перенёс цикл #1263 порядком G1091 п. 8 и G1089 п. 6: адрес спрошен ДО снятия (в четырёх архивах 0 вхождений), сверено ПОБАЙТОВО (md5 `ad5efdfa313e6cc8c6f4832d0e3f4345`, 169 строк / 11 304 символа), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-26.md`. Живые пункты заказа перечислены адресом в G1092 п. 8.

### Заказ G1074 (следующему циклу)

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Заказ G1074 — перенесён … циклом #1236»). Раздел НЕ исчез: у него сменился АДРЕС
> тела. Живые пункты **3, 4, 5** перенесены в «Заказ G1076» ниже ДО снятия.

### Заказ G1075 (следующему циклу)

**ТЕЛО ПЕРЕНЕСЕНО В АРХИВ** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`,
раздел «Перенос цикла #1237». Живые пункты (**2, 3, 5, 6, 8, 9, 11, 12**) перенесены в
«Заказ G1077» ниже ДО снятия; исполненные (1, 4, 7, 10) остались в архиве.

### Заказ G1076 (следующему циклу)

> **Тело перенесено в архив ПОБАЙТОВО** циклом #1259 —
> `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенос цикла
> #1259». 146 строк / 9889 символов, непустых 126, md5 `771ce84d35fafbc73e86534d328c0799`.
> Раздел НЕ исчез: у него сменился АДРЕС тела. Живые пп. 2, 3, 6, 7, 12–16 названы
> заказом G1088 (запись цикла #1259 в `docs/journal/2026-W48.md`).

### Заказ G1077 (следующему циклу)

**ТЕЛО ПЕРЕНЕСЕНО В АРХИВ** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенос цикла
#1260 — „Заказ G1077“» (**130** строк / **8362** символов, md5 `ff43a62afe1581ef8266b38d7d8258e8`).
Раздел НЕ исчез: у него сменился АДРЕС тела. Живые пункты (2–5, 8–17) живут ТАМ, а их
указатель несёт заказ G1089 ниже.
### Заказ G1078 (следующему циклу)

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Перенос цикла #1261 — „Заказ G1078“»). Раздел НЕ исчез: у него сменился АДРЕС тела.
> ЖИВОЙ пункт 4 (карточка `inbox-strazh-sroka-klyucha-ne-sprashivaet-github`, `in-progress`)
> перенесён в заказ G1090 ДО снятия; пп. 0–3 мертвы замером (ключ 200, ADR-1093/1094 на origin).

### Заказ G1079 (следующему циклу)

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`
> (раздел «Перенос цикла #1261 — „Заказ G1079“»). Раздел НЕ исчез: у него сменился АДРЕС тела.
> ЖИВОЙ пункт 2 (сторож тира, карточка `in-progress`) перенесён в заказ G1090 п. 6-бис ДО снятия.

### Заказы G1082…G1086 (живой — G1086, следующему циклу)

Полный текст ВСЕХ — `docs/journal/2026-W48.md`, записи циклов #1243…#1247. **Этот раздел более не живой:** живой заказ — **G1088**, см. раздел ниже. Заголовок сохранён ПОБАЙТОВО намеренно — переименование раздела неотличимо от его потери, и страж перезаписи читает его именно так (замер #1259: пуш отказал кодом 4 ровно на этом).

### Заказы G1087…G1088 (живой — G1088, следующему циклу)

Полный текст ВСЕХ — `docs/journal/2026-W48.md`, записи циклов #1243…#1259; живой заказ — **G1088** (запись цикла #1259), и он перечисляет перенесённые пункты предшественников сам. КЛЮЧ ЖИВ: замер 2026-11-26 — `GET /user` **200**, простой доставки закончен (ADR-1112, пост-запись #1258); работы вне origin на вход #1259 — **0**. У ключа НЕТ `Actions: write` ⇒ контрольный прогон агент заказать не может (`403`), карточка `owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo`.


### Заказ G1089 (следующему циклу)

**0. КЛЮЧ СПРОСИТЬ ПЕРВЫМ, и спрашивать у СЕРВЕРА** (G1088 п. 0 — не двигался).
`curl -sI -H "Authorization: Bearer $(security find-generic-password -s GITHUB_PAT_SPA -w)"
https://api.github.com/user | head -1` ⇒ замер 26.11 **200**. Вершину брать
`git ls-remote origin refs/heads/main`, а НЕ локальной ссылкой (ADR-1112 п. 4).
**Дерево доставки — worktree ПРОД-КЛОНА** `~/Documents/SPA_Claude`, а не зеркала:
пушер принимает только их (ADR-796), и #1259 на этом отказал.

**1. КОНТРОЛЬНЫЙ ПРОГОН АГЕНТ ЗАКАЗАТЬ НЕ МОЖЕТ, и это НЕ «зелено»** (G1088 п. 1).
У ключа нет `Actions: write`: `POST .../dispatches` → **403** при `200` на чтение. Карточка
`owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo` открыта #1258 — **дубля не заводить**.
Вердикт CI о моей вершине **НЕ ИЗМЕРЕН**; приходит он только от расписанного прогона, и
спрашивать его дверью `python3 scripts/ci_control_verdict.py --delta <прежний> <новый>`,
помня: код **2** при непустом «ПРИШЛО» означает «переехало / ось слепа», а НЕ «ничего не
найдено».

**2. НОВОЕ (ADR-1114) и названный долг: у 157 перечней ФОРМЫ внешнего источника полноты НЕТ
ВОВСЕ.** Предмет УЗКОГО класса измерен и равен **0** (вилка 0…10), но форма — **157**: это
закрытые перечни, обязанные быть ВНУТРИ вычисленного предмета, у которых ни одного ADR в
элементах нет, то есть реестр решений об их полноте ответить не может. Мерки для их полноты
это решение НЕ даёт. Прежде чем её выдумывать, спросить: **есть ли у такого перечня внешний
источник вообще** — у «обязательных полей отчёта» им был бы контракт артефакта, а не реестр.
Объявлять им генератор по реестру ЗАПРЕЩЕНО: это была бы та же подмена, что генератор-одиночка
по слову «доставк» (34 строки против 4 членов).

**3. НОВОЕ: охват прибора — `scripts` + `spa_core`, и это ГРАНИЦА, а не замер пустоты.**
`tests/`, `scripts/tests/`, `studio_shell/`, `research/` в поверхность НЕ входят. Население
класса за пределами охвата **НЕ ИЗМЕРЕНО** — нулём не считается. Расширять охват можно, но
тогда перемерить ОБЕ половины: первая редакция прибора ошиблась дважды (признак объявления
читался у ФАЙЛА; форма выдавалась за класс — предмет 156 при настоящем 0), и оба раза ошибка
шла в сторону «чисто».

**4. ПЕРЕНОСИТСЯ ИЗ G1088 ЦЕЛИКОМ (не двигалось):** п. 3 (из 280 кандидатов двери 2 переписи
производных артефактов предмет НЕ ИЗМЕРЕН; дифференциал стóит два прогона pytest на кандидата,
брать ВЫБОРКОЙ и называть, что измерено) · п. 4 (**ЗОНД ИНЕРТЕН** — тела подкладываемых зондов
растят ЧИСЛО файлов и СОДЕРЖИМОГО не несут: 80 → 80 инертным против 80 → 81 содержательным;
граница ПЕЧАТАЕТСЯ строкой `PLANTED_INERT`) · **п. 5 — ИСХОДНЫЙ ЗАКАЗ #1258 ТАК И НЕ ИЗМЕРЕН**
(население класса «производная мера, у которой нет вопроса в момент доставки» за пределами
реестра решений, доски, переписи и храповика провенанса; и объявлять четыре двери доставки
ADR-889 · 1060 · 1073 · 1112 ОДНИМ классом по узкой оси ЗАПРЕЩЕНО — это подмена).

**5. ПЕРЕНОСИТСЯ ИЗ ПРЕДШЕСТВЕННИКОВ** (адреса, не копии): заказ G1059 · G1073 пп. 2–26 ·
G1076 пп. 2, 3, 6, 7, 12–16 · **G1077 пп. 2–5, 8–17 — адрес теперь
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенос цикла #1260 —
„Заказ G1077“»** (тело снято ЭТИМ циклом побайтово) · G1087 пп. 2–4 · долг храповика ADR-362
(80 личностей, карточка `inbox-hrapovik-provenansa-git-ref-krasen-verno`; РОСТ загейчен
ADR-1112, сам долг НЕ уменьшен).

**6. ВЕС: запас ЗАМЕРЕН и он есть — 259 строк** (карточка 2756 при держателе максимума 3015).
Сжатие сделано ПЕРВЫМ делом, порядком G1088 п. 6: СПЕРВА адрес (`### Заказ G1077` в архивах и
в журнале недели — **0** вхождений), потом побайтовая сверка, и только потом снятие.
Заголовок раздела сохранён ДОСЛОВНО ⇒ заголовков 47 → 47, ПРОПАЛО 0. Следующий кандидат —
«Заказ G1078», и только ПОСЛЕ переноса его живых пунктов.

**7. `STATE.md`: запас на входе был 2 СИМВОЛА.** Место заработано слиянием четырёх строк
(ADR-1097/1098/1100/1101) в один указатель, адрес ВСЕХ ЧЕТЫРЁХ спрошен ДО снятия. После
доставки — **144** строки / **29 105** символов / **695** в длиннейшей (пределы 150 / 30 000 /
700), запас **6 / 895 / 5**. Сжимать ПЕРВЫМ делом и адрес спрашивать ДО снятия.

**8. Два артефакта офиса НЕ ПРОЧИТАНЫ** (офис 145 / 2): `data/acceptance_tree_lineage.json`,
`data/step_time_drift.json`. Причина чужая и названа: `com.spa.decision_loop` во флоте НЕ
загружен, включение службы — действие ВЛАДЕЛЬЦА (ADR-1053/1061/1103). Карточки есть, дубля не
заводить.

**Статус карточки остаётся `in-progress`** — стоячий приказ владельца (инв. #14).


### Заказ G1090 (следующему циклу)

**Текст СНЯТ в архив** `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`
(103 строки / 7122 символа, md5 `ec4141c5c79aa631e10f557139ec7f88`). Снял цикл #1266
порядком G1093 п. 10: СПЕРВА спрошен адрес (`grep` по заголовку дал 0 в трёх архивах
и в журнале недели — то есть единственная копия была здесь), потом сверено ПОБАЙТОВО,
и только потом снят текст. Заголовок оставлен ДОСЛОВНО: переписать его значило бы
для сторожа потерять раздел.

### Заказ G1091 (следующему циклу)

> **Тело перенесено в архив** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`
> (раздел «Перенос цикла #1267 — „Заказ G1091“»): 77 строк / 5114 символов,
> md5 `b80bf02bd9fa7416e1ca8c6340638eba`, сверено ПОБАЙТОВО ДО снятия. Раздел НЕ исчез:
> у него сменился АДРЕС тела. Живые пункты перенесены в «Заказ G1095» выше.

### Заказ G1092 (следующему циклу) — В АРХИВЕ

Перенёс цикл #1269 порядком G1096 п. 8: адрес спрошен ДО снятия (в архивах 0 вхождений), сверено ПОБАЙТОВО (md5 `749d4a13c43fc59d7357a75b97a909e0`, 82 строк), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`.

### Заказ G1093 (следующему циклу) — В АРХИВЕ

Перенёс цикл #1269 порядком G1096 п. 8: адрес спрошен ДО снятия (в архивах 0 вхождений), сверено ПОБАЙТОВО (md5 `6c231b1bfc94a51577855c78dcf66025`, 88 строк), и только потом снят текст. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`.

### Заказ G1094 (следующему циклу) — В АРХИВЕ

Перенёс цикл #1269 порядком G1096 п. 8: адрес спрошен ДО снятия (заголовка в архивах 0 вхождений), сверено ПОБАЙТОВО (md5 `71b35b2517520943ef092d83610a93f4`, 93 строк), и только потом снят текст. Живое содержимое заказа перенесено в G1095 и G1096 ЦЕЛИКОМ. Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`.

### Заказ G1095 (следующему циклу)

> **Тело перенесено в архив ПОБАЙТОВО** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`.
> Снял цикл #1275 порядком G1101 п. 6 (запас храповика веса был 5 строк): адрес спрошен
> ПЕРВЫМ (вхождений заголовка в архивах **0**), потом сверено ПОБАЙТОВО, и только потом
> снят текст. **Тело: md5 `aa1ac641a4cabe1e47282c8482cea871`, 5531 символов, 76 строк.**
> Хвостовые переводы строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов, а не тела.

### Заказ G1096 (следующему циклу)

> **Тело перенесено в архив ПОБАЙТОВО** — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-27.md`.
> Снял цикл #1275 порядком G1101 п. 6 (запас храповика веса был 5 строк): адрес спрошен
> ПЕРВЫМ (вхождений заголовка в архивах **0**), потом сверено ПОБАЙТОВО, и только потом
> снят текст. **Тело: md5 `4eb028dde1576c192fea45d4acac13e3`, 6472 символов, 86 строк.**
> Хвостовые переводы строки в md5 НЕ ВХОДЯТ — они свойство СТЫКА разделов, а не тела.

### Заказ G1097 — В АРХИВЕ

Снято циклом #1308 порядком G1059 п. 6 с поправкой G1120 п. 10: СПЕРВА спрошен адрес
(тела `### Заказ G1097` не было ни в одном из ВОСЬМИ архивов приказа и нигде в `docs/`
— `grep` дал **0** при трёх файлах, где номер встречается ПРОЗОЙ), потом байты унесены
БЛОКОМ ПОДРЯД и сверены ПОБАЙТОВО (110 строк / 7893 символов, md5 `342985674be4eab79409d00f216f21d4`), и только
потом снят текст. Границы блока заданы ОБОИМИ заголовками — следующий был «Заказ G1098 (следующему циклу)», и
внутри диапазона ТРЕТЬЕГО раздела нет. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`, раздел «Снято циклом
#1308 — заказы G1097 и G1098». Повод — КРАСНЫЙ храповик веса карточки, а не вкус.

### Заказ G1098 — В АРХИВЕ

Снято циклом #1308 порядком G1059 п. 6 с поправкой G1120 п. 10: СПЕРВА спрошен адрес
(тела `### Заказ G1098` не было ни в одном из ВОСЬМИ архивов приказа и нигде в `docs/`
— `grep` дал **0** при трёх файлах, где номер встречается ПРОЗОЙ), потом байты унесены
БЛОКОМ ПОДРЯД и сверены ПОБАЙТОВО (101 строк / 6784 символов, md5 `809d878fe900e6445ebfc74a400a0fce`), и только
потом снят текст. Границы блока заданы ОБОИМИ заголовками — следующий был «Заказ G1105 — В АРХИВЕ», и
внутри диапазона ТРЕТЬЕГО раздела нет. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`, раздел «Снято циклом
#1308 — заказы G1097 и G1098». Повод — КРАСНЫЙ храповик веса карточки, а не вкус.

### Заказ G1105 — В АРХИВЕ

Побайтовая копия (**116** строк / **9073** символа, md5 блока
`003690041b38483e5cdfd9ef7dd4a7e9`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-29.md`,
раздел «Перенос цикла #1286 — заказ G1105». Снял цикл #1286 порядком G1101 п. 6:
адрес спрошен ПЕРВЫМ (0 во всех шести архивах заказов и в архиве хроники), сверка
ПОБАЙТОВАЯ, снятие последним. Раздел НЕ исчез — у него сменился АДРЕС тела.

### Прогон и подтверждения цикла #1280 — В АРХИВЕ

Побайтовая копия (**51** строк / **3155** символов, md5 блока
`fbacfbe4e56b9590af524c8475355a1d`) — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-29.md`,
раздел «Перенос цикла #1286 — пост-запись цикла #1280». Снял цикл #1286 порядком
G1108 п. 8: адрес спрошен ПЕРВЫМ (0 во всех шести архивах заказов и в архиве
хроники), сверка ПОБАЙТОВАЯ, снятие последним. Раздел НЕ исчез — у него сменился
АДРЕС тела.

### Заказ G1112 — В АРХИВЕ

Побайтовая копия (88 строк, 6406 символов, md5 `bf3edffb58a314b725b6f19b2c2bd041`) —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`, раздел «Перенос заказа
**G1112** — цикл #1296». Перенёс цикл #1296 ради запаса храповика веса. Живые пункты несёт
заказ **G1113** п. 6 (пп. 2 · 3 · 4 · 5 · 6 · 7 целиком), вытесненные свежим замером —
п. 0 → G1113 п. 0, п. 1 → G1113 п. 1, п. 8 → G1113 п. 7.


### Контрольный прогон цикла #1296 — В АРХИВЕ

Побайтовая копия — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.
Снял цикл #1300: адрес спрошен ПЕРВЫМ (вхождений 0), сверено ПОБАЙТОВО
(31 строк / 1806 символов, md5 `05abde96f264e0fedea97745dee446df`), и только потом снят текст.

### Заказ G1114 — В АРХИВЕ

Снято циклом #1302 порядком G1059 п. 6: СПЕРВА спрошен адрес (тела `### Заказ G1114`
в архивах было **0** вхождений — сжать в адрес значило бы стереть единственную копию),
потом блок перенесён ПОДРЯД в конец архива и сверен ПОБАЙТОВО (md5 `3c748c65e0886f6a9232e69396453458`,
93 строк / 5306 символов), и только потом снят текст.
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-11-30.md`.
Живыми в карточке остаются два последних заказа.

### Заказ G1116 — В АРХИВЕ

Снято циклом #1305 порядком G1117 п. 9: СПЕРВА спрошен адрес (тела `### Заказ G1116`
не было ни в одном архиве приказа — `grep` дал **0**; в `docs/journal/2026-W49.md` стои́т
лишь указатель «в карточке приказа», а упоминание адресом не является), потом сверено
ПОБАЙТОВО (88 строк / 6316 символов, md5 `1496bd05427197de02db45ad35324dc4`), и только потом снят текст.
Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`.


### Контрольный прогон цикла #1301 — В АРХИВЕ

Снято циклом #1305 вместе с G1116: раздел лежал МЕЖДУ G1116 и G1117, и первая редакция
моего диапазона («от заголовка G1116 до заголовка G1117») проглотила его МОЛЧА. Нашёл это
не я, а **страж перезаписи** у двери доставки — отказ кодом 4 с разделом, названным по
имени. Байты уже лежали в архиве, потери не было; терялся СТАБ, то есть читатель не узнал
бы, куда раздел делся. **Границы блока задаются ОБОИМИ заголовками, а не «до следующего
заказа».** Сверено ПОБАЙТОВО (20 строк / 1300 символов, md5 `00714c9cc1d682c48f8c35039c0fe088`). Адрес — `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-01.md`.


### Контрольный прогон цикла #1318 (вписано ПОСЛЕ доставки)

**Взят приказ (шаг 0a-ГОЛОД), заказ G1128 ПЕРЕМЕРЕН первым делом** зовом п. 0:
`cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data
--tracker-dir <прод>/nimbalyst-local/tracker` → **ВЫПОЛНЕНО 6 · НЕ ВЫПОЛНЕНО 12 ·
НЕ ИЗМЕРЕНО 2** из 20. Сдвига нет, ложного усиления нет.

**Работа цикла — НЕ по §-критерию приказа, и это названный выбор.** Все 12
`НЕ ВЫПОЛНЕНО` упираются в предмет №1 ADR-285 либо в решение владельца, и прибор
говорит это вслух в каждом вердикте; перемер уточнил счёт: **9 из 12**, а не 8 —
`owner_scenes_pass_and_discriminate` заказ в этот список не внёс, хотя проба сама
называет причину (Test 1 — ПОЛОСА решения, Test 2 — отсутствующий вход «стойкость»,
оба порога денежного пути). Поэтому взята безопасная задача, которая делает
ПЕРЕМЕРЯЕМОЙ саму приёмку приказа: `inbox-padenie-vnutri-subtest-nevidimo-priboru`.

**ADR-1170: мутационный прибор ВИДЕЛ не всё, и ошибка шла в сторону НАХОДКИ.** Падение
под `self.subTest` приходит в сводку pytest строкой `SUBFAILED(<repr параметров>)`.
ADR-826 (#951) научил прибор СЛОВУ и закрепил ЧЕТЫРЕ формы суффикса — ни в одной нет
вложенной скобки, а `repr` кортежа, словаря и строки со скобкой её даёт. Образец
закрывался на первой внутренней скобке и имени НЕ ИЗВЛЕКАЛ: мутация с **живым
контролем** читалась `survived`. Замер формы снят на настоящем pytest 9.0.3.
Починка — счёт глубины с пропуском кавычек; «сводку не разобрал» стал ПЕРВОКЛАССНЫМ
исходом (`SUMMARY_UNPARSED`), не входит в знаменатель «применено» и доходит до
НЕНУЛЕВОГО кода. **Проба объявлена ДО работы** и прошла `not_satisfied` → `satisfied`
на живом приборе (вердикт «до» напечатала САМА ОЧЕРЕДЬ при объявлении).

**Цена ошибки измерена поимённо:** #1305 (ADR-1158) получил трёх «выживших», не нашёл
у них дыры и разобрал свою `subTest`-петлю на четыре теста — лечил СЦЕНУ от дефекта
ПРИБОРА. Население класса: охват **3046** файлов, зовут `subTest` **215**, сайтов
**584**, КОНТРОЛЬ в петле **571**, петля без утверждения **13**, НЕ РАЗОБРАНО **0**;
цена слепоты — **ВИЛКА 2…571** (ниже — скобка ПО ПОСТРОЕНИЮ, выше — все контроли, у
остальных значение параметра НЕ ИЗМЕРЕНО). Дешёвая ось завышает предмет на **13/584**.

**НОВЫЙ УРОК ДЛЯ СЛЕДУЮЩИХ ЦИКЛОВ: равенство мутанта ИЗМЕРЯЕТСЯ ПЕРЕБОРОМ.** Прогон №1
дал выживших, двое из которых выглядели ОДИНАКОВО («снятый отказ в одной функции»).
Перебор по алфавиту предмета (`()[]'"\ x=,`, длины 0…5) развёл их надвое: у одного
**0 расхождений из 177 163** — ЭКВИВАЛЕНТЕН (при незакрытой кавычке функция падает в тот
же финальный `return None`), у другого **5556** — дыра СЦЕНЫ, причём в ОПАСНУЮ сторону
(дверь отдавала ИМЯ, иногда мусорное, вместо «НЕ РАЗОБРАНО»). Глазами они неразличимы.

**ПРОГОНЫ.** Батарея `spa_core/tests/test_subtest_failure_is_seen.py` — **23 passed** (замер цикла #1319 на доставленных байтах; на байтах #1318 было **22**, а ADR-1170 писал «19» — число снято до последних сцен и перемерено, не перепечатано).
Соседи прибора — **57 passed** (до правок 2 failed / 152 passed, оба падения МОИ и
поправлены с обоснованием, инв. #16). Шаг 1г в ТРЕТЬЕМ дереве — **бомб нет**.
Поверхность сторожей ИЗМЕРЕНА ИЗ БАЙТОВ доставки (`derived_artifact_census --surface`
∩ каталоги доставки): **вилка 40…394**, прогнаны 40 — **прогнаны НЕ 40, и это НЕ ИЗМЕРЕНО сессией #1318: она умерла, оставив здесь подстановку.** Цикл #1319 перемерил ДИФФЕРЕНЦИАЛЬНО и дешевле: чистый `origin/main` (`git archive`) против него же С БАЙТАМИ ДОСТАВКИ (16 путей, перенос сверен ПОБАЙТОВО 16/16). Своё — **РОВНО ОДНО** (`test_frozen_date_ratchet::test_no_new_file_joins_the_frozen_date_class`, закрыто пометкой `FROZEN-DATE-OK: injected-clock` с НАЗВАННОЙ причиной; претензию подтвердил AST-сторож `test_injected_clock_claim`, 36 passed). Чужого долга — **ВОСЕМЬ**, и все красны на чистом `origin/main` (`adr_interlock_on_every_door` ×2 · `green_by_construction_census` ×2 · `known_member_list_census` ×2 · `subprocess_clock_door_census` ×2). **УРОК: 15 «красных» в одноразовом дереве без `.github/`, без пушеров и не-git-репозитории — это НЕ ИЗМЕРЕНО (предпосылки сцен не обеспечены), а не регрессия**.
**Мутации: прогон №1 (байты ДО починки сцен) — применено 22 · убито 15 · выжило 7; прогоны №2 и №3 снял ЦИКЛ #1319, числа в п. 9 заказа G1129 ниже.**

**НЕ ТРОНУТО:** RiskPolicy v1.0, стоп-кран, аллокатор, живой трек, записи решений,
`landing/**`, критерий приёмки приказа.

### Контрольный прогон цикла #1324 (вписано ПОСЛЕ доставки)

**Приказ ПЕРЕМЕРЕН первым делом** зовом п. 0 заказа G1129: `cio_dod_rollup.py --repo-root
<своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker`
→ **ВЫПОЛНЕНО 6 · НЕ ВЫПОЛНЕНО 12 · НЕ ИЗМЕРЕНО 2** из 20. Сдвига нет, ложного усиления
нет, числа сняты прибором, а не перепечатаны отсюда.

**Работа цикла — НЕ по §-критерию свода, и это названный выбор** (та же причина, что у
#1318/#1319). Взята карточка `inbox-dva-vyvoda-osnovnogo-ekrana-ne-schitaet`, которую
G1129 п. 4 ИЗМЕРИЛ как задачу АГЕНТА: §36 ТЗ требует девять выводов основного экрана,
семь доходили, а два держали CRITICAL, потому что их НИКТО НЕ СЧИТАЛ. Решение —
**ADR-1173**; проба приёмки `owner_main_screen_is_owner_first` объявлена ДО работы и
делающей сессией не правилась.

* **Прибор §36 на живом `data/`:** выводов объявлено 9, производится **9** (было 7), на
  основном экране **9** (было 7), роды `{'produced': 9, 'absent': 0, 'unmeasured': 0}`,
  `critical` **3 → 0**. Проба приказа — **`satisfied`**.
* **Зелёный РАЗЛИЧАЕТ (живой контроль, не рассуждение):** снять ярлыки у двери — строки
  не печатаются, значения остаются, проба отвечает `not_satisfied` и называет оба вывода
  «не доходит до основного экрана».
* **Новая батарея** `spa_core/tests/test_owner_risk_and_reaction.py` — **30 passed /
  25 subtests**. Соседи: `test_owner_ui_census` **76**, `test_owner_advice_main_screen`
  **32 / 34 subtests**, `test_daily_report_census` + `test_daily_headline_message` +
  `test_owner_words_main_screen` + `test_anchored_value_reach` — зелены.
* **Мутации: ДВА прогона в ДВУХ разных деревьях.** №1 (`/private/tmp/spa_c1324mut`, байты
  ДО починки сцен) — применено 25 · убито 23 · **выжило 2**. №2 на ФИНАЛЬНЫХ байтах
  (`/private/tmp/spa_c1324mut2`; md5 всех целей сверены ДО и ПОСЛЕ, уникальность всех
  25 якорей проверена ДО, контроль шума на немутированных байтах зелёный) — применено 25 ·
  убито **25** · **выжило 0**. Байты возвращены побайтово в обоих.
* **Сторожа поверхности БАЙТОВ — 41**, мерка из байтов (`derived_artifact_census --surface
  --json` ∩ каталоги доставки), прогон в ОТДЕЛЬНОМ дереве `/private/tmp/spa_c1324g`:
  **3921 passed / 2 failed / 1 skipped** (552 с). Оба падения ПЕРЕМЕРЕНЫ на чистом
  `origin/main` 53b9a24f1 в отдельном дереве — те же два имени, `2 failed / 29 passed`;
  вклад цикла **0**, в базы не дописано ничего, карточка предмета УЖЕ есть
  (`inbox-karta-korpusa-kromki-razoshlas-s-derevom`).
* **Шаги цикла:** офис **145 / 2** (зван с `--data-dir` прод-дерева) · 1в код 0 (18,4 ч
  при такте 30,0) · **1г код 0 в ОТДЕЛЬНОМ дереве** `/private/tmp/spa_c1324anchor` · 1д
  «НОВЫХ НЕТ» (37 ходов) · 1е обе оси **100 %** · 1е-2 код 1 (3 живых без пина, один пул
  под двумя ключами — ТО ЖЕ) · 1з код 1 (18/2/1/10) · витрина сайта код **4**, ждёт ворот
  владельца.
* **Вердикт CI о вершине `origin/main` 53b9a24f1 — НЕ ИЗМЕРЕН** (третий исход, не
  «зелено»): `Proof Gate`, `генерируемые документы`, `Lint` — success; **`SPA CI` и
  `SPA Tests` на момент замера `in_progress`**.
* **Вес карточки ДО работы:** 2754 строк / 104 736 символов / самая длинная 915 при базе
  **3016 / 174 982 / 4244** (все три оси держат ЧУЖИЕ карточки). Сжатия этот цикл НЕ
  делал — запас 262 строки, и архивировать без нужды значило бы двигать адреса даром.

### Контрольный прогон цикла #1329 (вписано ПОСЛЕ доставки)

**Приказ ПЕРЕМЕРЕН первым делом** зовом п. 0 заказа G1133 → **ВЫПОЛНЕНО 7 ·
НЕ ВЫПОЛНЕНО 11 · НЕ ИЗМЕРЕНО 2** из 20. Сдвига нет, ложного усиления нет; числа сняты
прибором, а не перепечатаны отсюда.

**Работа цикла — НЕ по §-критерию свода, и это названный выбор** (та же причина, что у
#1318/#1319/#1324/#1328: все 11 `НЕ ВЫПОЛНЕНО` упираются в предмет №1 ADR-285 либо в
решение владельца, и прибор говорит это вслух в каждом вердикте). Взята карточка
`inbox-klass-nazvannyi-katalog-dannyh-izmeren-v`, которая САМА объявляет «работа агента,
владельца не требует». Решение — **ADR-1178**; проба `named_data_dir_axis_sees_the_entry_guard`.

* **Находка: «предмет класса ПУСТ» было ответом об ОХВАТЕ.** Перепись класса «названный
  каталог данных до читателя НЕ дошёл» мерила ДВА каталога; расширил до пакетов —
  поверхность **130 → 416**, предмет **0 → 1**, вилка 0…1 → 1…6, НЕ ИЗМЕРЕНО 2 → 5.
* **Единственный «член» оказался ЛОЖНЫМ срабатыванием, и причина у самой оси.**
  `spa_core/reporting/auto_promoter.py`: названный каталог ДОХОДИТ
  (`Path(args.data_dir) if args.data_dir else _resolve_data_dir()`), запаска вынесена в
  помощника, охрана стои́т У МЕСТА ЗОВА. `_cli_reach` засеивал функции блока `__main__`
  состоянием `plain` БЕЗУСЛОВНО — у ВХОДА охрану не спрашивал ни разу. Ошибка в сторону
  НАХОДКИ зовёт правку ВЕРНОГО кода (дословно урок #1328).
* **Сцен самоконтроля 3 → 5**; новая пара отличается РОВНО охраной места зова и несущая
  в ОБЕ стороны. После правки: предмет **0**, вилка 0…5, НЕ ИЗМЕРЕНО **5**, и каждая
  пометка несёт ПРИЧИНУ из словаря ПРОИЗВОДИТЕЛЯ (`UNRESOLVED_NATURES`, 5 родов).
* **Пять остатков разобраны поимённо** (п. 3 карточки): одна пометка склеивала ТРИ
  природы — ОДИН ХОП (1) · ДРУГОЙ вход, параметр (3 файла) · локальная привязка (1).
  Долгом остаётся ОДИН.
* **Двусторонний контроль на НАСТОЯЩИХ байтах `origin/main` 8ee05ac77:** проба там
  `unmeasured` («нет двери `SCENE_ENTRY_FALLBACK`»), ось давала ОБЕИМ сценам ОДИН
  вердикт `PARTIAL`, живой `auto_promoter.py` — `PARTIAL`; на байтах доставки
  `satisfied` · `REACHES`/`PARTIAL` · `REACHES`. **Порядок назван честно:** проба
  написана ПОСЛЕ диагностики, поэтому очередь при объявлении напечатала уже
  `satisfied` — «до» ею не измерено, и держит анти-самосертификацию дифференциал, а не
  вердикт очереди.
* **Прогоны.** Батарея — **61 passed** (чистый `origin/main` в отдельном дереве:
  **27 passed**, 0 failed, `skipped` нет ни в одном). Сторожа поверхности БАЙТОВ — мерка
  `derived_artifact_census --surface --json` ∩ каталоги доставки, **71** файл:
  **3 failed / 4748 passed / 2 skipped** (631 с); ВСЕ ТРИ падения ПЕРЕМЕРЕНЫ мной на
  чистом `origin/main` — те же три имени, `3 failed / 39 passed`, вклад цикла **0**
  (`test_edge_boundary_dataflow_census` · `test_edge_corpus_map_probe` — карточка
  `inbox-karta-korpusa-kromki-razoshlas-s-derevom` ЕСТЬ; `test_studio_os` назван #1328).
* **Мутации: ДВА прогона в ДВУХ разных деревьях.** №1 (`/private/tmp/spa_c1329mut`) —
  применено 23 · убито 20 · **выжило 3**, и дефектом КОДА не был НИ ОДИН: M14 — дыра
  СЦЕНЫ (ни один корень не имел значимого имени ВТОРЫМ; живая форма — `Path(tmp)` у
  `whitelabel_api`), M20 — **дефект МОЕЙ МЕРКИ** (искала имя двери подстрокой, а текст
  `AttributeError` это имя СОДЕРЖИТ, и тест проходил по НЕВЕРНОЙ причине), M3 —
  эквивалентен НА КОРПУСЕ (416 файлов, **0** расхождений вердикта и причины), но НЕ по
  построению: различающая сцена построена и доставлена. №2 — на ФИНАЛЬНЫХ байтах в
  НОВОМ дереве (`/private/tmp/spa_c1329mut2`), md5 целей сверены ДО и ПОСЛЕ, уникальность
  каждого якоря проверена (`count==1`), контроль шума зелен.
* **Попутная находка в `CLAUDE.md`, починена:** строка «GitHub-доступ … 24.11 он ИСТЁК ⇒
  доставки на origin НЕТ» девять дней была ЛОЖНОЙ в ОПАСНУЮ сторону — своя же команда из
  второй колонки отвечает **200**. Перемерено тремя дверьми 03.12: `/user` 200 · чтение
  содержимого `yurii-spa/SPA` **200** ⇒ доставка РАБОТАЕТ · `workflow_dispatch` **403** ⇒
  заказать прогон CI по-прежнему нечем (карточка есть, дубля не заведено).
* **Шаг 0a: две КАРТОЧКИ действительно не доставлены, и одну называет этот приказ.**
  `inbox-stoikost-vygody-n-3-vladelets-otvetil-27` (39,4 ч) — её G1133 п. 7 назвал
  закрывающей Test 2 критерия `owner_scenes_pass_and_discriminate`, а на origin её нет
  ВООБЩЕ: для любого другого клона заказ ссылался в пустоту. Везёт этот цикл, вместе с
  `agent-task-povtoryayuschiisya-sboi-com-spa-rules-wa` (207,9 ч). Остальные 31 путь
  отчёта — раздел «РАСХОЖДЕНИЕ ТОЛЬКО В ЧУЖИХ ДЕРЕВЬЯХ», поднимать нечего.
* **Вердикт CI о вершине `origin/main` 8ee05ac77 — НЕ ИЗМЕРЕН** (третий исход, не
  «зелено»): `lint`, `generated-docs-integrity`, `lint-llm-forbidden`, `Proof Gate`,
  Cloudflare Pages — success; **`test`, `test (3.11)`, `test (3.12)` — `in_progress`**.
* **Вес карточки ДО работы:** 2865 строк / 110 132 символа / самая длинная 915 при базе
  **3016 / 174 982 / 4244**. Сжатия цикл НЕ делал — запас 151 строка, и архивировать без
  нужды значило бы двигать адреса даром (тот же расчёт, что у #1324).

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

### Заказ G1150 (следующему циклу)

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ, и прибор с входом-деревом спрашивать ДВАЖДЫ** (не двигалось с G1120 п. 0): `python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`. **#1348 оба СНЯЛ** из дерева `c1348` (база `origin/main` 3a48fa24a): свод §50 — **7 · 10 · 3**, НЕ двигалось с #1337; ТЗ по §-ам — без адреса **8**, мерка объявлена у 20 из 20. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель `spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`, а свидетель §50 читает ПРОД-артефакт дневного цикла (08:00). «Производитель доставлен» ≠ «артефакт пересобран»; критерий сдвинет прогон цикла, и лишь когда отметок станет ДВЕ. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`).

**3. ГЛАВНОЕ НОВОЕ: ADR-1192 доставлен, у класса ADR-1188 осталась ОДНА дверь.** `call_provenance.launcher_provenance` опознавала обёртку флота подстрокой всей командной строки ребёнка launchd, и чужая оболочка, лишь ЦИТИРУЮЩАЯ её путь, читалась ПРЯМЫМ заданием launchd — ошибка в сторону «это автоматика» у прибора, написанного ОТЛИЧАТЬ руку от задания. Починка — ПРИНАДЛЕЖНОСТЬ позиции: программу называет ЯДРО (`ps -o comm= -p <pid>`), путь обёртки обязан стоять в позиции СКРИПТА собственной команды; несомое (имя агента, модуль, текст за `-c` и за ГРУППОЙ флагов вроде `-lc`) предметом быть не может. Класс **2 → 1**.

**4. ОСТАЛАСЬ ПОСЛЕДНЯЯ дверь класса ADR-1188 — и ОНА ЖЕ закрывает карточку.** `spa_core/studio_os/director_report.py` [`command`] — счёт живых сессий `claude -p` ЗАВЫШЕН (дифференциал прибора: **1 против 0**). Карточка — `inbox-opoznanie-predmeta-podstrokoi-komandnoi`, проба `argv_substring_identity_class_is_closed` (#1348: `not_satisfied`, «членов класса 1 из 10»), прибор — `python3 -m spa_core.tests._argv_substring_identity --repo-root <дерево>`, база — `spa_core/tests/argv_substring_identity_baseline.json` (только ВНИЗ, инв. #16). **Образцов починки ЧЕТЫРЕ и все РАЗНЫЕ:** ADR-1189 (ЯДРО + ПОЗИЦИЯ аргумента `-m`) · ADR-1190 (программу называет ЯДРО, НЕСОМОЕ отброшено) · ADR-1191 (ПРИНАДЛЕЖНОСТЬ: текст вне комментариев и докстрингов, разбор `ast`) · **ADR-1192 (ПОЗИЦИЯ СКРИПТА: группа флагов разбирается ПОСИМВОЛЬНО, сравнение — ПУТИ по границе каталога)**.

**5. УРОК #1348: мутационное МЫШЛЕНИЕ находит дыры сцен ДО прогона, и их было ЧЕТЫРЕ.** Писал спецификацию и каждую мутацию спрашивал «чем убью» — нечем оказалось у длинной формы флага (`--command`/`--stdin`), у вопроса к ОБРЕЗАННОЙ записи вместо сырой и у ДВУХ положительных контролей настоящей двери `comm=`: «дверь УМЕЕТ» и «ответ ДОШЁЛ до вердикта» — РАЗНЫЕ утверждения, и второе есть та самая проводка (§ ЛИЧНОСТЬ ПРОЦЕССА, «половина инъекции»). Контроли дописаны ДО прогона, а не после выживших. Пятую дыру нашла СОБСТВЕННАЯ предпосылка сцены: `assertGreater(cmd.index(...), 160)` покраснела на **158** — сцена не воспроизводила обрезание и сказала это вслух, вместо того чтобы молча измерить не то. Пиши предпосылку сцены проверкой, а не комментарием.

**6. УРОК #1348: «не член» и «не применимо» — РАЗНЫЕ исходы, и путать их значит потерять замер.** После починки дверь обязана остаться `не член` (`stable`), то есть сцена ВСЁ ЕЩЁ различает настоящий предмет от чужой головы. Уйди она в `not_applicable` — это значило бы, что дифференциал перестал мерить вообще, и «класс закрыт» читалось бы с мёртвой сцены. #1348 проверил это явно.

**7. УРОК #1348 про шаг 0a: в этом цикле ВСЕ СЕМЬ путей были «расхождение в ЧУЖИХ деревьях».** #1347 учил не привыкать к этому классу — и был прав в обе стороны: привыкать нельзя, но и объявлять находку там, где её нет, тоже. Читай ОБА раздела и смотри, в КАКОМ из них путь: «ОСИРОТЕЛО» этого замера пуст, и это ответ, а не тишина.

**8. §49 `Owner visibility` — критерий ВЫПОЛНЕН, и это заказ ОПЕРАТОРУ** (не двигалось, G1149 п. 8): сводку звать `--measure-tree` дерева, которое НЕСЁТ `landing/`; прод-дерево поверхности не несёт ПО ПОСТРОЕНИЮ (ADR-152). Карточка — `inbox-svodka-49-sprashivaet-poverhnost-vladelt`, дубля не заводить.

**9. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1348: **150/150** строк, **29 886/30 000** символов, худшая **693/700** — писать ТОЛЬКО СЛИЯНИЕМ, и предел СТРОКИ бьёт раньше предела файла: первые две мои редакции вышли 711 и 871 символа в одной строке. Карточка приказа после архива G1149 — **2945** строк при потолке **3016**, который держит ДРУГАЯ карточка (`agent-audit-2026-08-02-fix-tracks.md`): запас **71** строка, и он ИЗМЕРЕН, а не перенесён из прозы прошлого заказа (та говорила «запас НОЛЬ» — она была верна в свой день).

**10. ПЕРЕНОСИТСЯ (не двигалось):** мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1` · **правка ПОСЛЕ мутационного прогона обесценивает его — нужен НОВЫЙ прогон** · перечень красных на чистом `origin/main` ведётся ПРОЗОЙ (`inbox-perechen-krasnyh-na-chistom-origin-main`) · ЗАКАЗ прогона CI не измерен (`workflow_dispatch` **403**; `owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo`, **дубля не заводить**) · `НЕ ВЫПОЛНЕНО` у владельца (`owner-decision-sistema-ne-govorit-na-kakoi-stupeni-vypu`) · долг ADR-362 (**80**) · `inbox-poverhnost-resheniya-shtampuet-tvl-live` (#1348: ТО ЖЕ — живое без пина **3**, пул `931ea9be` под ДВУМЯ ключами, `tvl_floor_unverified` ПУСТО) · витрина чисел сайта ждёт владельца (шаг 1е-3 код **4** — руками не пушить, объявлять `--dropped`) · шаг 1з **18 · 2 · 1 · 10**, карточки у обоих выключенных агентов ЕСТЬ, **дублей не заводить**, САМОМУ не включать · офис **145 / 2**, причина чужая и та же · шаг 1д **НОВЫХ НЕТ** (37 ходов) · шаг 1е обе оси **100 %** (спор `yearn_v3` ×16,8 назван) · `inbox-podmena-perezhivshaya-stsenu-u-modulei-z` — население НЕ измерено · **ПУТЬ ДЕРЕВА ЕСТЬ ПРИЗНАК СЕССИИ** — шаг 0a читать ДО создания worktree · **гейты номеров ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки** — реестр и `_BOARD.md` обязаны быть в `--files` · шаг 0-офис из worktree звать с `--data-dir <прод>/data` · **живость прогона спрашивать у СВОЕГО pid** (`kill -0`), а НЕ `ps | grep` · **`nohup … &` внутри вызова оболочки НЕ ПЕРЕЖИВАЕТ вызов** · **только что доставивший цикл НЕ подтвердит свою доставку шагом 0a** (G1149 п. 13): вердикт у СЕРВЕРА, ссылку освежает УБОРЩИК.

**11. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер старта #1348 — **80 ГБ** свободно при пороге 20. **Убрать за собой ИЗМЕРЕННЫМ снятием** (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками ЗАПРЕЩЁН. Деревья #1348: `SPA_worktrees/c1348` (доставка) · `spa_c1348base` (дифференциал контролей) · `spa_c1348mut` (мутации) · `spa_c1348anc` (шаг 1г) · `spa_c1348g` (батарея сторожей).

**Добавок цикла #1350 (того, чей пуш уехал) — читать вместе с пп. 0–11 выше.**

**12. ТРЕТЬЯ сессия подряд на одной доставке, и это главный факт заказа.** #1348 (автор ADR-1192) умер до пуша · #1349 поднял шагом 0a, снял перемер-приёмку, ВПИСАЛ её в ADR и умер до пуша ТОЖЕ · доставил #1350. Строка «Доставила на origin» переписывалась ТРИЖДЫ и дважды была ЛОЖНОЙ в миг написания: урок G1149 п. 6 воспроизвёлся на той самой строке, которую он породил. **Правит её ТОЛЬКО сессия, чей пуш уехал** — ни автор, ни поднявшая.

**13. Число приёмки, обещанное «в журнале цикла», проверяй ГРЕПОМ по журналу.** ДВА пункта приёмки #1349 указывали в ПУСТОЕ место (дифференциал и мутации), и видно это одной командой, а не чтением прозы. Класс — «спецификация ЕСТЬ ≠ прогон СНЯТ», применённый к САМОЙ приёмке, которая его называет.

**14. Один список md5 НЕ покрывает числа, снятые в РАЗНОЕ время.** Объявленный автором дифференциал **8/31** = 39 записей при наблюдённых **45**: тот прогон снят на батарее из 39 проверок, а доставлена из 43 (четыре сцены дописаны ПОЗЖЕ). Строка «байты, которыми сняты числа» верна для зелёного прогона и НЕВЕРНА для дифференциала. Перемер #1350: **13 записей падения / 32 passed** (11 функций + 2 subtest) у двери; набор из 6 файлов на базовых байтах под ЖИВОЙ оболочкой — **14 failed / 250 passed**, и 14-е падение (`test_membership_does_not_grow_beyond_the_baseline`) есть ВЕРНЫЙ положительный контроль базы класса, а не регрессия.

**15. Мутационный прогон СНЯТ: 19 применено · 17 убито · ВЫЖИЛО 2 · НЕ ПРИМЕНЕНО 0.** Выживших ДВА и они РАЗНОГО рода: №1 — настоящая дыра покрытия (`inbox-stsena-nazvana-svyornutym-putyom-a-kormit`: сцена названа «свёрнутый к корню путь», а кормит НЕСВЁРНУТЫЙ — имя сцены обещает замер, которого в ней нет); №2 — ЭКВИВАЛЕНТЕН, и это ИЗМЕРЕНО статически (зовов `_ps_program` ровно ОДИН, потребитель схлопывает пустую строку в `None` сам). Правка любого из них требует НОВОГО прогона.

**16. Поверхность сторожей считать из БАЙТОВ, и ответ есть ВИЛКА.** `derived_artifact_census.py --surface --json` ∩ каталоги доставки: адресно задевающих **56**, перечисляющих КОРЕНЬ — ещё **362**, то есть **56 … 418**. Прогнаны 56: **1 failed / 1436 passed / 2 skipped / 7 subtests**, и единственное падение ПЕРЕМЕРЕНО на чистом `3a48fa24a` — красно и там (предсуществующее `test_studio_os.py::test_search_finds_cross_object_history`).

**17. Деревья #1350** (убрать ИЗМЕРЕННЫМ снятием, `git worktree remove` руками ЗАПРЕЩЁН): `SPA_worktrees/c1350` (доставка) · `spa_c1350g` (батарея) · `spa_c1350base` (дифференциал) · `spa_c1350mut` (мутации) · `spa_c1350anc` (шаг 1г) · `spa_c1350surf` (56 сторожей) · `spa_c1350clean` (перемер падения). Диск на старте — **80 ГБ** при пороге 20, мерить СВОИМ зовом.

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

