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

### Заказ G1154 (следующему циклу)

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ, и прибор с входом-деревом спрашивать ДВАЖДЫ** (не двигалось с G1120 п. 0): `python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`. **#1356 снял свод** из дерева `c1356` (база `origin/main` 6a992fff5): §50 — **7 · 10 · 3**, НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель `spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`, а свидетель §50 читает ПРОД-артефакт дневного цикла (08:00). «Производитель доставлен» ≠ «артефакт пересобран». Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`).

**3. ГЛАВНОЕ НОВОЕ: класс «ярлык спорит с поведением» ИЗМЕРЕН на ВТОРОЙ поверхности (ADR-1197) — предмет ВИЛКА `0…7` при охвате 1928 против 764 у канонической двери.** Членов НОЛЬ; вилку держит ровно НЕ СПРОШЕННОЕ — 7 артефактов поимённо, шесть из них больше предела `SCAN_MAX_BYTES`, объявленного САМИМ каноном. Перемерять: `python3 -m spa_core.analytics.label_surface_census --repo-root <своё> --data-dir <прод>/data`. **Поднимать предел у себя ЗАПРЕЩЕНО:** предел объявлен каноном, и обойдя его, прибор мерил бы поверхность, которой канон не видит, под видом его слепоты. Честная дорога к этим семи — отдельное решение о ЧТЕНИИ БОЛЬШИХ журналов (потоковое), и это новая работа, а не правка этой меры.

**4. ГРАНИЦА ADR-1197 НАЗВАНА, и нулём она не считается:** поверхность — каталог `data/` целиком, формы — только `*.json` и `*.jsonl`. Артефакты ВНЕ `data/` (`architecture/*.json`, `logs/`, `landing/src/data/`) НЕ спрашивались ни разу; `*.md`, `*.yaml`, `*.db` не спрашивались тоже — у каждого свой разборщик, и выдумывать их значило бы завести меру, отвечающую «я не умею» под видом «чисто».

**5. G1153 п. 3 ПЕРЕМЕРЕН, и ответ НЕ ПРО ПРОВОДКУ.** Предмет ADR-1196 всё ещё `1…1`: артефакт `allocation_rationale.json` снят 05.12 в 07:00, писателя починил ADR-1194 в 20:52, а дневной цикл идёт в 08:00 местного — на момент замера (06:33) он ещё не шёл. Член уйдёт САМ; правки кода не нужно ни одной. **Перемерь и ЗАПИШИ результат: если член ещё стоит ПОСЛЕ прошедшего дневного цикла — это находка о ПРОВОДКЕ писателя, и она новая.**

**6. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по существу` свода §50. **Замер #1356 называет поимённо, что из этих 13 НЕ закрывается работой агента:** `target_architecture_is_recorded_and_approved` и `release_stage_is_declared_and_matches_behaviour` держит ВЛАДЕЛЕЦ (карточки есть, дублей не заводить); `shadow_verification_replay_was_conducted` и `auditability_decision_carries_snapshot_and_explanation` держит ВЫКЛЮЧЕННЫЙ `com.spa.decision_loop` (карточка `own-vklyuchit-agenta-mosta-on-pochinen-i-vyklyuchen`); `cio_work_is_proven_across_market_conditions` — **ВИЛКА 1…2 при требуемых 2**, и второй однозначный режимный ярлык даст РЫНОК, а не правка (ADR-1181: `STABLE` обоюден по построению). Остаётся восемь, и **все восемь — money-path**: `owner_has_the_three_stop_organs` (эффект `/pause` — `ALL_CASH` вместо `HOLD_ONLY`, карточка `owner-decision-knopka-pauza-ne-stavit-na-pauzu-ona-prod` уже `ingested`) · `paper_apy_formula_is_verified` (три двери, три выражения; каноном воспроизводится 105 из 191 — сведение дверей МЕНЯЛО БЫ числа трека) · `deterministic_portfolio_optimization_is_implemented` · `rebalance_economics_layer_is_implemented` · `persistence_and_anti_churn_gates_are_implemented` · `pre_trade_checks_are_implemented` · `owner_scenes_pass_and_discriminate` · `cio_yield_gap_is_shown_and_intelligible` (род числа `lower_bound_of_declared`, и «каким быть оптимуму» — решение владельца). **Вывод, который стóит записать: §50 не двигается не потому, что циклы не работают, а потому, что остаток предмета за границей ADR-285 — это материал для ОДНОГО вопроса владельцу пакетом, а не для десяти карточек.**

**7. УРОК #1356, самый дорогой: выжившая мутация — почти всегда дыра СЦЕНЫ.** Первый прогон: 30/29/22/**7 выжило**, и дефектом КОДА не был НИ ОДИН. Шесть — отсутствующие сцены (поле глубже своего потолка · файл, пропущенный каноном СВОИМ списком · файл больше предела канона · ЧЕСТНЫЙ ярлык, который money-path тоже читает · обратная половина у ПРОБЫ, а не у прибора · различающая сцена для перечня против числа), седьмая — НЕДОСТИЖИМА и записана ЭКВИВАЛЕНТНОЙ. Это четвёртый случай подряд (#1202, #1217, #1355, #1356).

**8. УРОК #1356: «ЭКВИВАЛЕНТНА» надо мерить ТЕМ, ЧТО мутировано.** Мой измеритель эквивалентности сверял вывод ПРИБОРА — и для мутации ПРОБЫ это ТАВТОЛОГИЯ (вывод прибора мутация пробы не меняет по построению). Так «проба не сверяет ширину поверхности» получила штамп «ЭКВИВАЛЕНТНА (ИЗМЕРЕНО)», будучи просто непокрытой. Чинено: у пробы спрашивается ВЕРДИКТ ПРОБЫ. Побочно нашлось, на чём ДЕЙСТВИТЕЛЬНО держится та проверка: не на «шире», что следует из непустых осей, а на ЧИСЛЕ КАНОНА — прибор, переставший его печатать, сравнивать не даёт.

**9. УРОК #1356: избыточный гейт НЕ обставляют сценой, его СНИМАЮТ.** Гейтов разности было ДВА (своя ось «канон увидел бы» и сверка с ПОЛЯМИ канона), и мутация, снимающая любой ОДИН, выживала. Своя ось была ВТОРОЙ КОПИЕЙ канонического обхода — снята; гейтит ответ самого канона, ось только НАЗЫВАЕТ. Побочно родился ОТДЕЛЬНЫЙ исход `canon_missed_its_own` (поле на поверхности канона, им не снятое): это улика о КАНОНЕ, и растворять её в осях слепоты было бы подменой предмета. Замер: **0**, и это ЗАМЕР нуля.

**10. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1356: **150/150** строк, **29 758/30 000** символов, худшая **622/700** — писать ТОЛЬКО СЛИЯНИЕМ (я слил #1355 и #1356 в строку 102, ужав её 656 → 565). Мерить ТЕМ ЖЕ прибором, что судит (`test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на кириллице врёт вдвое.

**11. §49 `Owner visibility` — критерий ВЫПОЛНЕН, и это заказ ОПЕРАТОРУ** (не двигалось): сводку звать `--measure-tree` дерева, которое НЕСЁТ `landing/`. Карточка — `inbox-svodka-49-sprashivaet-poverhnost-vladelt`, дубля не заводить.

**12. ПЕРЕНОСИТСЯ (не двигалось):** мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1`, **и сверять его ПОСЛЕ каждой своей правки** (#1356: одна мутация вышла «НЕ ПРИМЕНЕНА 0 вхожд.», потому что я переписал проверяемую строку между прогонами) · **правка ПОСЛЕ прогона обесценивает его — нужен НОВЫЙ прогон в СВЕЖЕМ дереве**, а базу сверять ЧИСЛОМ тестов · перечень красных на чистом `origin/main` ведётся ПРОЗОЙ (`inbox-perechen-krasnyh-na-chistom-origin-main`) · ЗАКАЗ прогона CI не измерен (`workflow_dispatch` **403**, карточка есть, **дубля не заводить**) · долг ADR-362 (**80**) · `inbox-poverhnost-resheniya-shtampuet-tvl-live` (#1356: ТО ЖЕ — живое без пина **3**, пул `931ea9be` под ДВУМЯ ключами, `tvl_floor_unverified` ПУСТО) · витрина чисел сайта ждёт владельца (шаг 1е-3 код 4 — руками не пушить, объявлять `--dropped`) · шаг 1з **18 · 2 · 1 · 10** · офис **145 / 2**, НЕ ПРОЧИТАНЫ те же два, причина чужая · шаг 1д **НОВЫХ НЕТ** (37 ходов) · шаг 1е обе оси **100 %** · **ПУТЬ ДЕРЕВА ЕСТЬ ПРИЗНАК СЕССИИ** — шаг 0a читать ДО создания worktree · **гейты номеров ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки** — реестр и `_BOARD.md` обязаны быть в `--files` · **новый публичный модуль `spa_core/analytics/` ⇒ `audit_untiered_analytics.py --emit-markup` ИЗ ДЕРЕВА, где модуль уже лежит** (иначе пушер откажет кодом 19) · шаг 0-офис из worktree звать с `--data-dir <прод>/data` · **`orchestrator_queue.py create` принимает `--tracker-dir`** — создавать карточку СРАЗУ в своё дерево, иначе она уедет в прод-дерево и не попадёт в пуш · **строка «доставлено» дописывается ВТОРЫМ пушем**, правит её ТОЛЬКО сессия, чей пуш уехал.

**14. Доставила на origin: коммит `c2f07be9`, 13 файлов** — ПОДТВЕРЖДЕНО замером у СЕРВЕРА ПОСЛЕ уезда байтов (вершина `main` сдвинулась `6a992fff5` → `c2f07be90c977050`; blob-sha сверены у ВСЕХ 13 путей через Contents API — совпало **13**, расхождений **0**). Строка писана ВТОРЫМ пушем, из дерева, основанного на ВЕРШИНЕ доставки, без своих коммитов и без флагов обхода. Три предупреждения пушера о провенансе базы разобраны поимённо, все потери строк НАМЕРЕННЫЕ: строка 102 `STATE.md` заменена СЛИЯНИЕМ #1355 и #1356 (656 → 565 символов) · `AUDIT_GENERATED_AT` / `ON_DISK 797` / разбивка замера у переписи analytics (пересобрана прибором `--emit-markup` — иначе пушер отказал бы кодом 19 на НОВОМ публичном модуле) · штампы и счётчики пересборки доски.

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** **Убрать за собой ИЗМЕРЕННЫМ снятием** (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками ЗАПРЕЩЁН. Деревья #1356: `SPA_worktrees/c1356` (доставка) · `/tmp/spa_c1356mut`…`mut3` (ТРИ мутационных прогона) · `/tmp/spa_c1356anc` (шаг 1г) · `/tmp/spa_c1356g` (батарея сторожей).

### Заказ G1153 (следующему циклу)

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ, и прибор с входом-деревом спрашивать ДВАЖДЫ** (не двигалось с G1120 п. 0): `python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`. **#1355 снял свод** из дерева `c1355` (база `origin/main` 4d5a1755f): §50 — **7 · 10 · 3**, НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель `spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`, а свидетель §50 читает ПРОД-артефакт дневного цикла (08:00). «Производитель доставлен» ≠ «артефакт пересобран»; критерий сдвинет прогон цикла, и лишь когда отметок станет ДВЕ. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`).

**3. ГЛАВНОЕ НОВОЕ: население класса «ярлык артефакта спорит с тем, что артефакт ДЕЛАЕТ» ИЗМЕРЕНО — предмет 1…1 (ADR-1196), и класс закрывается САМ.** Единственный член — `allocation_rationale.json` (`mode='shadow'` + записка «no position was changed by it», а `rebalance_trigger.py` берёт его `decision_shadow.legs` ЗА ЦЕЛЬ). Ось ПРИЧИНЫ: `writer_newer_than_artifact` — писателя починил ADR-1194 05.12 в 20:52, артефакт снят в 07:00. **Перемерь прибором: `python3 -m spa_core.analytics.label_behaviour_census --repo-root <своё> --data-dir <прод>/data`. Если дневной цикл прошёл, предмет обязан стать 0…0, и правки кода не нужно ни одной.** Не стал ⇒ это находка о ПРОВОДКЕ писателя, а не о ярлыке.

**4. ГЛАВНОЕ НОВОЕ: карточка предыдущего цикла того же приказа может быть ОПРОВЕРГНУТА заме́ром, и это нормальный исход, а не конфликт.** `inbox-tretya-dver-klassa-yarlyk-sporit-s-poved` (#1354) называла `shadow_trigger_evaluation.json` третьей дверью класса и двух читателей на money-path. Прибор: читателей **НОЛЬ** — `shadow_trigger_eval.py` его ПИСАТЕЛЬ, а `cycle_runner.py` называет имя в `PRODUCES`, то есть в манифесте ПРОИЗВОДИМОГО. Ярлык ЧЕСТЕН, переподписывать нечего; карточка закрыта `done` с заме́ром, **дубля не заводить**. Урок G1152 п. 6 подтверждён на ВТОРОМ случае подряд.

**5. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по существу` свода §50. **Новых карточек этот цикл НЕ ЗАВОДИЛ** — обе, что были, закрыты пробами. Отдельно НАЗВАНО и НЕ ИЗМЕРЕНО: класс «ярлык спорит с поведением» закрыт только на поверхности **`data/*.json` на глубине двери оси C** — артефакты вне `data/`, не-JSON и вложенные глубже НЕ спрашивались ни разу, и нулём это не считается.

**6. УРОК #1355, самый дорогой: мера может ошибаться в ОБЕ стороны, и обе ошибки нашлись ДО доставки — разными приборами.** (а) В сторону НАХОДКИ: первая редакция судила ярлык ТОЛЬКО по значению и объявила членами четыре артефакта с `execution_mode='read_only_simulation'` — ярлык там ЧЕСТЕН, он отвечает о КАНАЛЕ исполнения, а не о силе вердикта записи. **Четыре находки из пяти были дефектом МЕРЫ и звали правку ВЕРНОГО кода**; нашёл это глазами разбор МАТЕРИАЛА (38 полей, 13 ключей), а не рассуждение. (б) В сторону ЧИСТО: вычитание модулей-ПИСАТЕЛЕЙ из читателей прятало модуль, который артефакт и пишет, и читает обратно; нашла это МУТАЦИЯ, выжившая без различающей сцены. **Спрашивай у роли КЛЮЧА, а не только у значения, и проверяй ОБА направления ошибки.**

**7. УРОК #1355: порог «известная дверь внутри ПРЕДМЕТА» краснеет на ВЕРНОМ состоянии.** Предмет НЕМОНОТОНЕН: починка двери ВЫВОДИТ её из предмета, и `allocation_rationale_balanced.json` (дверь ADR-1195) членом уже НЕ является. Прося такой порог, карточка просила пол на немонотонной величине. Правильное условие отказа — **ВИДИМОСТЬ** двери на поверхности прибора, а вердикт по ней ПЕЧАТАЕТСЯ. И отдельно (инв. #17): «артефакта нет в каталоге» ≠ «артефакт лежит, а ярлыка прибор не нашёл» — первое есть ответ о КАТАЛОГЕ (`unmeasured`), второе слепота (ОТКАЗ).

**8. УРОК #1355 о мутационном прогоне, и он троекратный.** (1) Прогон привязан к БАЙТАМ: тест-файл скопировали в дерево мутаций ДО дописанных сцен, база дала «23 passed» против 34, и пять «выживших» были ответом о СТАРЫХ БАЙТАХ. **Сверяй базу прогона с базой дерева доставки ЧИСЛОМ тестов, а не наличием файла.** (2) «НЕ ПРИМЕНЕНА» (`src.count != 1`) ≠ «убита» — якорь сдвигает твоя же починка. (3) Мутация выживает **ЭКВИВАЛЕНТНОСТЬЮ РОДА**: без аргумента проба падала внутри, и `run_probe` давала тот же `unmeasured` — род совпал, НАЗВАННАЯ причина исчезла. Усиливай ТЕСТ (проверять причину, а не только род), а не замазывай мутацию. Итог: **27 · 27 · 27 · 0**, прогонов было ЧЕТЫРЕ, все записаны в `docs/mutations/ADR-1196-2026-12-06.json`.

**9. §49 `Owner visibility` — критерий ВЫПОЛНЕН, и это заказ ОПЕРАТОРУ** (не двигалось, G1152 п. 9): сводку звать `--measure-tree` дерева, которое НЕСЁТ `landing/`; прод-дерево поверхности не несёт ПО ПОСТРОЕНИЮ (ADR-152). Карточка — `inbox-svodka-49-sprashivaet-poverhnost-vladelt`, дубля не заводить.

**10. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1355: **150/150** строк, **29 849/30 000** символов, худшая **656/700** — писать ТОЛЬКО СЛИЯНИЕМ (я ужал строку 102 с 698 до 656, вписав ADR-1196 БЕЗ новой строки; первая редакция вышла 788 символов, и предел СТРОКИ ударил раньше предела файла). Мерить ТЕМ ЖЕ прибором, что судит (`test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на кириллице врёт вдвое. Карточка приказа — мерить своим зовом; потолок держит `agent-audit-2026-08-02-fix-tracks.md`.

**11. ПЕРЕНОСИТСЯ (не двигалось):** мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1` · **правка ПОСЛЕ мутационного прогона обесценивает его — нужен НОВЫЙ прогон** · перечень красных на чистом `origin/main` ведётся ПРОЗОЙ (`inbox-perechen-krasnyh-na-chistom-origin-main`) · ЗАКАЗ прогона CI не измерен (`workflow_dispatch` **403**; `owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo`, **дубля не заводить**) · `НЕ ВЫПОЛНЕНО` у владельца (`owner-decision-sistema-ne-govorit-na-kakoi-stupeni-vypu`, `owner-decision-kakuyu-stupen-zapuska-cio-obyavit-sovetn`) · долг ADR-362 (**80**) · `inbox-poverhnost-resheniya-shtampuet-tvl-live` (#1355: ТО ЖЕ — живое без пина **3**, пул `931ea9be` под ДВУМЯ ключами, `tvl_floor_unverified` ПУСТО) · витрина чисел сайта ждёт владельца (шаг 1е-3 код 4 — руками не пушить, объявлять `--dropped`) · шаг 1з **18 · 2 · 1 · 10**, карточки у обоих выключенных агентов ЕСТЬ, **дублей не заводить**, САМОМУ не включать · офис **145 / 2**, причина чужая и та же · шаг 1д **НОВЫХ НЕТ** (37 ходов) · шаг 1е обе оси **100 %** (спор `yearn_v3` ×16,8 назван) · **ПУТЬ ДЕРЕВА ЕСТЬ ПРИЗНАК СЕССИИ** — шаг 0a читать ДО создания worktree · **гейты номеров ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки** — реестр и `_BOARD.md` обязаны быть в `--files` · шаг 0-офис из worktree звать с `--data-dir <прод>/data` · **создание карточки из worktree уезжает В ПРОД-дерево** — скопировать её в своё дерево и добавить в `--files` · **`orchestrator_queue.py` разрешает ОТНОСИТЕЛЬНЫЙ путь от СВОЕГО дерева** (#1355: карточки, которой на origin нет, в worktree нет тоже — поднимать копированием из прод-дерева, иначе `ERROR: No such file`) · **закрытие `done` требует `--closed-by` И `--evidence`** (ADR-146/551) · **строка «доставлено» дописывается ВТОРЫМ пушем**, правит её ТОЛЬКО сессия, чей пуш уехал.

**12. Поверхность сторожей считать из БАЙТОВ, и ответ есть ВИЛКА.** `derived_artifact_census.py --surface --json` ∩ каталоги доставки (`spa_core/analytics`, `spa_core/monitoring`, `spa_core/tests`, `docs`, `docs/decisions`, `docs/journal`, `docs/mutations`, `nimbalyst-local/tracker`): адресно задевающих **53**, перечисляющих КОРЕНЬ — ещё 339, то есть **53 … 392**.

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер старта #1355 — **145 ГБ** свободно при пороге 20. **Убрать за собой ИЗМЕРЕННЫМ снятием** (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками ЗАПРЕЩЁН. Деревья #1355: `SPA_worktrees/c1355` (доставка) · `/tmp/spa_c1355anc` (шаг 1г) · `/tmp/spa_c1355mut`…`mut4` (ЧЕТЫРЕ мутационных прогона) · `/tmp/spa_c1355g` (батарея сторожей).

**14. Доставила на origin: коммит `90744c69`, 14 файлов** — ПОДТВЕРЖДЕНО замером у СЕРВЕРА ПОСЛЕ уезда байтов (`git ls-remote`: вершина сдвинулась с `4d5a1755f`; blob-sha сверены у ВСЕХ 14 путей через Contents API — совпало **14**, расхождений **0**). Строка писана ВТОРЫМ пушем, из дерева, основанного на ВЕРШИНЕ доставки, без своих коммитов и без флагов обхода. Пять предупреждений пушера о провенансе базы разобраны поимённо, все потери строк НАМЕРЕННЫЕ: два `return {"kind": UNMEASURED…}` переехали в ВЫНЕСЕННУЮ дверь `declaration_fields` (рефактор ADR-1196) · `AUDIT_GENERATED_AT` / `ON_DISK 796→797` / разбивка замера у переписи analytics (пересобрана прибором `--emit-markup`) · строка 102 `STATE.md` заменена СЛИЯНИЕМ (698 → 656 символов) · `status: new → done` у закрытой карточки · штампы и счётчики пересборки доски.

**15. УРОК ДОСТАВКИ #1355: две батареи pytest в СОСЕДНИХ деревьях виснут, а надмножество одно — проходит.** Большая батарея (58 файлов, дерево `spa_c1355g`) дошла до сводки за **24:27** и дала `4 failed / 1545 passed / 2 skipped`. Прицельный набор из ДЕВЯТИ файлов — ПОДМНОЖЕСТВО той же батареи — в соседнем дереве `spa_c1355g2` висел и умер по `timeout` (код 124) ДВАЖДЫ, оба раза пока большая батарея шла рядом. «Висит» было свойством СОСЕДСТВА, а не набора: сводки нет ⇒ НЕ ИЗМЕРЕНО, и перемерять надо ПООДИНОЧКЕ, а не толковать молчание. Одно действие — одно ожидание.

**16. УРОК ДОСТАВКИ #1355: пост-записи нужен `git fetch`, и без него дерево вершины доставки НЕ СОЗДАТЬ.** Пуши идут в origin через API, поэтому коммита доставки в локальном (УСЕЧЁННОМ) клоне нет вовсе, и `git worktree add <sha>` падает. Лечится `git fetch --depth=1 origin main` ПЕРЕД созданием дерева пост-записи. Второй пуш из ДЕРЕВА ДОСТАВКИ вместо нового дерева этого не обходит: страж перезаписи зовёт мой же первый пуш чужим и даёт код 4.

### Заказ G1152 (следующему циклу)

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ, и прибор с входом-деревом спрашивать ДВАЖДЫ** (не двигалось с G1120 п. 0): `python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`. **#1353 снял свод** из дерева `c1353` (база `origin/main` 54b8c5b0f): §50 — **7 · 10 · 3**, НЕ двигалось с #1337; ADR-1194 его не флипнул, как #1352 и предупреждал. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель `spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`, а свидетель §50 читает ПРОД-артефакт дневного цикла (08:00). «Производитель доставлен» ≠ «артефакт пересобран»; критерий сдвинет прогон цикла, и лишь когда отметок станет ДВЕ. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`).

**3. ГЛАВНОЕ НОВОЕ: цикл предыдущего ЗАКАЗА НЕ ОСТАВИЛ, и это проверяется одной командой.** #1352 доставил ADR-1194 и карточку приказа НЕ ТРОГАЛ (`git log --oneline -3 -- <карточка>` ⇒ вершины #1351). Живым заказом остался **G1151**. Не ищи заказ по номеру цикла — спроси ИСТОРИЮ ФАЙЛА, иначе примешь чужой заказ за свой либо решишь, что заказа нет вовсе.

**4. ГЛАВНОЕ НОВОЕ: класс «опознание предмета подстрокой» НЕ закрыт — закрыта его поверхность `argv`.** Перепись ADR-1188 объявила «членов 0, вилка 0…0», и это верно ПРО СВОЮ поверхность (командные строки). #1353 (ADR-1195) нашёл дверь того же класса в СЛОВАРЕ СЛОВ: портал владельца угадывал режим по `if word in text`, и `mode='not_live'` давало владельцу `REAL $100 000` при `real_capital_proven=True` — отрицание читалось утверждением ЖИВЫХ ДЕНЕГ, а валидатор снимка это пропускал (REAL «доказан» ТЕМ ЖЕ промахом, что его выдумал). **Вывод для следующего цикла: «класс закрыт» — утверждение О ПОВЕРХНОСТИ, а не о мире.** Где ещё словарь слов отвечает на вопрос о мире — НЕ ИЗМЕРЕНО.

**5. НОВАЯ РАБОТА берётся так:** карточка `inbox-izmerit-naselenie-klassa-yarlyk-artefakt` (население класса «ярлык артефакта спорит с тем, что артефакт делает»; закрыты 2 двери из неизвестного числа при **12** словарях режима) ЛИБО один из 10 `НЕ ВЫПОЛНЕНО` / 3 `НЕ ИЗМЕРЕНО по существу` свода §50. Карточка `inbox-portal-vladeltsa-metit-dokument-tenyu-po` ЗАКРЫТА пробой `portal_mode_is_declared_not_guessed`, дубля не заводить.

**6. УРОК #1353: претензия в прозе карточки может быть верна по НАПРАВЛЕНИЮ и неверна по МЕХАНИЗМУ.** Карточка #1352 говорила «портал метит тенью по ИМЕНИ КЛЮЧА». Прибор на живых данных ответил иначе: `declared_mode` читает ПОЛЕ `mode`, имён ключей не перечисляет вовсе, и документ с `mode='paper'` при присутствующем ключе `decision_shadow` называется **PAPER**. Починка «по прозе» уехала бы не в то место. Спрашивай ПРИБОР, даже когда карточку завёл предыдущий цикл того же приказа.

**7. УРОК #1353: порядок звеньев пробы решает, что она увидит.** Первая редакция спрашивала о наличии ВТОРОЙ двери первым делом — и на чистом `origin/main` отвечала «НЕ ИЗМЕРЕНО: нет двери», ЗАСЛОНЯЯ настоящий дефект. **«Нечем измерить» обязано стоять ПОСЛЕ того, что измерить ЕСТЬ чем**; закреплено мутацией (№12 спецификации).

**8. УРОК #1353: мутация может ВЫЖИТЬ ответом О СЕБЕ.** №14 первого прогона вставляла МЁРТВУЮ переменную — инертна, ничего не меняла. Это не дыра покрытия и не эквивалентный мутант, а дефект МЕРЫ: записывай инертной и переписывай действующей. Итог после переписи: **18 применено · 18 убито · 0 выжило · 1 инертная** (`docs/mutations/ADR-1195-2026-12-05.json`). md5 пяти файлов после прогона сверены с деревом доставки — 5 из 5.

**9. §49 `Owner visibility` — критерий ВЫПОЛНЕН, и это заказ ОПЕРАТОРУ** (не двигалось, G1151 п. 7): сводку звать `--measure-tree` дерева, которое НЕСЁТ `landing/`; прод-дерево поверхности не несёт ПО ПОСТРОЕНИЮ (ADR-152). Карточка — `inbox-svodka-49-sprashivaet-poverhnost-vladelt`, дубля не заводить.

**10. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1353: **150/150** строк, **29 891/30 000** символов, худшая **698/700** — писать ТОЛЬКО СЛИЯНИЕМ (я ужал строку 102 и вписал новый факт БЕЗ новой строки; первая редакция вышла 852 символа и предел СТРОКИ ударил раньше предела файла). Мерить ТЕМ ЖЕ прибором, что судит (`test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и на кириллице врёт вдвое. Карточка приказа — **2532** строки при потолке **3015**, который держит `agent-audit-2026-08-02-fix-tracks.md`; запас **483** строки, ИЗМЕРЕН.

**11. ПЕРЕНОСИТСЯ (не двигалось):** мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1` · **правка ПОСЛЕ мутационного прогона обесценивает его — нужен НОВЫЙ прогон** · перечень красных на чистом `origin/main` ведётся ПРОЗОЙ (`inbox-perechen-krasnyh-na-chistom-origin-main`; #1353 добавляет замер на `54b8c5b0f`: красны ТРИ — `test_studio_os.py::test_search_finds_cross_object_history`, `test_edge_boundary_dataflow_census.py::...test_the_census_screens_the_population_100_published`, `test_edge_corpus_map_probe.py::...test_the_live_tree_satisfies_the_criterion`) · ЗАКАЗ прогона CI не измерен (`workflow_dispatch` **403**; `owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo`, **дубля не заводить**) · `НЕ ВЫПОЛНЕНО` у владельца (`owner-decision-sistema-ne-govorit-na-kakoi-stupeni-vypu`, `owner-decision-kakuyu-stupen-zapuska-cio-obyavit-sovetn`) · долг ADR-362 (**80**) · `inbox-poverhnost-resheniya-shtampuet-tvl-live` (#1353: ТО ЖЕ — живое без пина **3**, пул `931ea9be` под ДВУМЯ ключами, `tvl_floor_unverified` ПУСТО) · витрина чисел сайта ждёт владельца (шаг 1е-3 код 4 — руками не пушить) · шаг 1з **18 · 2 · 1 · 10**, карточки у обоих выключенных агентов ЕСТЬ, **дублей не заводить**, САМОМУ не включать · офис **145 / 2**, причина чужая и та же · шаг 1д **НОВЫХ НЕТ** (37 ходов) · шаг 1е обе оси **100 %** (спор `yearn_v3` ×16,8 назван) · **ПУТЬ ДЕРЕВА ЕСТЬ ПРИЗНАК СЕССИИ** — шаг 0a читать ДО создания worktree · **гейты номеров ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки** — реестр и `_BOARD.md` обязаны быть в `--files` · шаг 0-офис из worktree звать с `--data-dir <прод>/data` · **создание карточки из worktree уезжает В ПРОД-дерево** (`orchestrator_queue.py create` сам это печатает) — скопировать её в своё дерево и добавить в `--files`, иначе она не уедет на origin · **строка «доставлено» дописывается ВТОРЫМ пушем**, правит её ТОЛЬКО сессия, чей пуш уехал.

**12. Поверхность сторожей считать из БАЙТОВ, и ответ есть ВИЛКА.** `derived_artifact_census.py --surface --json` ∩ каталоги доставки (`scripts/cartographer`, `spa_core/monitoring`, `spa_core/tests`, `tests/cartographer`, `docs`, `docs/decisions`, `docs/journal`, `nimbalyst-local/tracker`): адресно задевающих **83**, перечисляющих КОРЕНЬ — ещё **698**, то есть **83 … 781**. Прогнаны 83: **3 failed / 5028 passed / 2 skipped**, все три перемерены на чистом дереве и красны там же, относимых к моим байтам **0**.

**14. Доставила на origin: коммит `a3a7d8f3`, 14 файлов** — ПОДТВЕРЖДЕНО замером у СЕРВЕРА ПОСЛЕ уезда байтов (вершина сдвинулась с `54b8c5b0f`; blob-sha сверены у ВСЕХ 14 путей — совпало 14, расхождений 0). Строку писал ВТОРЫМ пушем, из дерева, основанного на ВЕРШИНЕ доставки, без своих коммитов и без флагов обхода. Пять предупреждений о провенансе базы разобраны поимённо: все потери строк НАМЕРЕННЫЕ (снятая подстрочная ветка — предмет ADR-1195, прежний заголовок таблицы портала, сжатая строка 102 STATE под храповик 700 символов, `status: new → done`, штампы пересборки доски).

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер старта #1353 — **79 ГБ** свободно при пороге 20. **Убрать за собой ИЗМЕРЕННЫМ снятием** (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками ЗАПРЕЩЁН. Деревья #1353: `SPA_worktrees/c1353` (доставка) · `/tmp/spa_c1353base` (дифференциал) · `/tmp/spa_c1353mut` (мутации, шаг 1г, батарея) · `/tmp/spa_c1353scene` (сцена сквозного замера).

### Заказ G1151 (следующему циклу)

**0. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ, и прибор с входом-деревом спрашивать ДВАЖДЫ** (не двигалось с G1120 п. 0): `python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`. **#1351 оба СНЯЛ** из дерева `c1351` (база `origin/main` 36ba2affa): свод §50 — **7 · 10 · 3**, НЕ двигалось с #1337; ТЗ по §-ам — без адреса **8**, мерка объявлена у 20 из 20. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**1. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (не двигалось с G1126 п. 1).

**2. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель `spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`, а свидетель §50 читает ПРОД-артефакт дневного цикла (08:00). «Производитель доставлен» ≠ «артефакт пересобран»; критерий сдвинет прогон цикла, и лишь когда отметок станет ДВЕ. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`).

**3. ГЛАВНОЕ НОВОЕ: класс ADR-1188 ЗАКРЫТ ПОЛНОСТЬЮ — членов 0, вилка 0…0, проба `satisfied`.** ADR-1193 снял последнюю дверь (`director_report.count_claude_sessions`): счёт headless-сессий считал всякого, кто вызов лишь ЦИТИРУЕТ, и завышал загрузку студии; исключение обёртки ПО ИМЕНИ снято как НЕДОСТИЖИМОЕ. Образцов починки класса теперь ПЯТЬ и все РАЗНЫЕ: ADR-1189 (ЯДРО + ПОЗИЦИЯ аргумента `-m`) · ADR-1190 (НЕСОМОЕ отброшено) · ADR-1191 (ПРИНАДЛЕЖНОСТЬ текста, `ast`) · ADR-1192 (ПОЗИЦИЯ СКРИПТА) · **ADR-1193 (ПРИНАДЛЕЖНОСТЬ ФЛАГА)**. Карточка `inbox-opoznanie-predmeta-podstrokoi-komandnoi` закрыта ПРОБОЙ, не прозой. **Новой работы по этому классу НЕТ** — следующая работа по приказу берётся из свода §50 (один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по существу`), а не отсюда.

**4. УРОК #1351, который стоил полчаса и обязан быть прочитан ДО следующей двери: дверь, спрятанная в КОНСТАНТУ, невидима переписи — а значит, и мере класса.** Перепись ADR-1032 видит argv только как список-литерал В АРГУМЕНТЕ зова; объяви его `_DOOR = ["ps", …]` — и прибор доложит «дверь объявлена, а зова в дереве НЕТ». Зов стои́т ЛИТЕРАЛОМ в месте вызова, имя двери для отчёта — СТРОКОЙ (форма `call_provenance._DOOR_PS`).

**5. УРОК #1351: «членов 0» при НЕЗАМКНУТОЙ вилке — подмена неизвестного нулём, и проба это ловит.** Сразу после починки вышло «членов 0, вилка 0…1», а проба осталась `not_satisfied`: верхнюю границу держал замороженный субъект, чья сцена была НЕ ИЗМЕРЕНА и ДО правки. Субъект, на котором вердикт двери равен вердикту чужой головы, дифференциалом не является ВООБЩЕ — настоящий снимок `ps` есть ТАБЛИЦА, и субъектом обязана быть она, а не одна строка.

**6. УРОК #1351: мутационное МЫШЛЕНИЕ нашло ДВЕ дыры сцен ДО прогона** (воспроизводимый приём #1348 п. 5): нечем убить оказалось строку не своей формы и перестановку полей отчёта, у которых в сцене были РАВНЫЕ числа (1 и 1). Равные числа в сцене не различают поля, которые она проверяет. Прогон: **19 применено · 18 убито · 1 ВЫЖИЛА**, и выжившая **ЭКВИВАЛЕНТНА по ИЗМЕРЕНИЮ** (полный отчёт прибора с мутацией и без — идентичен: счётчики, вилка и вердикт КАЖДОЙ из 10 дверей, расхождений 0).

**7. §49 `Owner visibility` — критерий ВЫПОЛНЕН, и это заказ ОПЕРАТОРУ** (не двигалось, G1150 п. 8): сводку звать `--measure-tree` дерева, которое НЕСЁТ `landing/`; прод-дерево поверхности не несёт ПО ПОСТРОЕНИЮ (ADR-152). Карточка — `inbox-svodka-49-sprashivaet-poverhnost-vladelt`, дубля не заводить.

**8. Пределы носителей — считать СВОИМ зовом, числа отсюда не брать.** `STATE.md` после #1351: **150/150** строк, **29 874/30 000** символов, худшая **681/700** — писать ТОЛЬКО СЛИЯНИЕМ (я ужал строку 102 с 698 до 681, чтобы вписать новый факт БЕЗ новой строки). Мерить ТЕМ ЖЕ прибором, что судит (`test_state_md_length_ratchet.py`): `wc -c` отвечает в БАЙТАХ и в кириллице врёт вдвое. Карточка приказа — мерить своим зовом, потолок держит `agent-audit-2026-08-02-fix-tracks.md`.

**9. НОВОЕ поле отчёта пока НИКТО НЕ ПОКАЗЫВАЕТ владельцу.** `claude_sessions_unmeasured` доходит до `rep` (проводка проверена), но ни Telegram-сводка, ни `mission_control.studio.sessions` его не рендерят. Это НЕ находка о моей правке, а названный долг: «значение есть» ≠ «владелец его видит».

**10. ПЕРЕНОСИТСЯ (не двигалось):** мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1` · **правка ПОСЛЕ мутационного прогона обесценивает его — нужен НОВЫЙ прогон** · перечень красных на чистом `origin/main` ведётся ПРОЗОЙ (`inbox-perechen-krasnyh-na-chistom-origin-main`; #1351 добавляет замер: `test_studio_os.py::test_search_finds_cross_object_history` красен и на 36ba2affa) · ЗАКАЗ прогона CI не измерен (`workflow_dispatch` **403**; `owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo`, **дубля не заводить**) · `НЕ ВЫПОЛНЕНО` у владельца (`owner-decision-sistema-ne-govorit-na-kakoi-stupeni-vypu`) · долг ADR-362 (**80**) · `inbox-poverhnost-resheniya-shtampuet-tvl-live` (#1351: ТО ЖЕ — живое без пина **3**, пул `931ea9be` под ДВУМЯ ключами, `tvl_floor_unverified` ПУСТО) · витрина чисел сайта ждёт владельца (шаг 1е-3 — руками не пушить, объявлять `--dropped`) · шаг 1з **18 · 2 · 1 · 10**, карточки у обоих выключенных агентов ЕСТЬ, **дублей не заводить**, САМОМУ не включать · офис **145 / 2**, причина чужая и та же · шаг 1д **НОВЫХ НЕТ** (37 ходов) · `inbox-podmena-perezhivshaya-stsenu-u-modulei-z` — население НЕ измерено · **ПУТЬ ДЕРЕВА ЕСТЬ ПРИЗНАК СЕССИИ** — шаг 0a читать ДО создания worktree · **гейты номеров ADR, строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки** — реестр и `_BOARD.md` обязаны быть в `--files` · шаг 0-офис из worktree звать с `--data-dir <прод>/data` · **живость прогона спрашивать у СВОЕГО pid** (`kill -0`), а НЕ `ps | grep` · **строка «доставлено» дописывается ВТОРЫМ пушем** (G1150 п. 12): правит её ТОЛЬКО сессия, чей пуш уехал.

**11. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер старта #1351 — **80 ГБ** свободно при пороге 20. **Убрать за собой ИЗМЕРЕННЫМ снятием** (`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками ЗАПРЕЩЁН. Деревья #1351: `SPA_worktrees/c1351` (доставка) · `spa_c1351g` (34 сторожа поверхности) · `spa_c1351anc` (шаг 1г) · `spa_c1351mut` (мутации и замер эквивалентности).

**12. Поверхность сторожей считать из БАЙТОВ, и ответ есть ВИЛКА.** `derived_artifact_census.py --surface --json` ∩ каталоги доставки (`spa_core/studio_os`, `spa_core/tests`, `docs`, `docs/decisions`, `nimbalyst-local/tracker`): адресно задевающих **34**, перечисляющих КОРЕНЬ — ещё **362**, то есть **34 … 378**. Прогнаны 34.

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

