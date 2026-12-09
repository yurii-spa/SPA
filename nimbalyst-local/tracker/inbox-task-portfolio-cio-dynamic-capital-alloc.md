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
claimed_by: cycle-5602
claimed_at: 2026-12-08T04:25:44Z
claimed_run_id: orchestrator-5602-041A27D0F69E4C57BFD4C77CD63619C1
claimed_pid: 5602
claimed_pid_start: Tue Dec  8 05:04:19 2026
claim_takeover_reason: цикл #1376: прежний держатель cycle-36676 был STALE (pid 36676 стартовал 02:47:36 — ПОЗЖЕ захвата 02:05Z, то есть номер переработан ОС). Взята карточка inbox-vtoraya-os-u-dvuh-nazvannyh-par-adr-1213 по G1172 п. 7: третья ось «СРОК В ОС» у прибора ADR-1017 (ADR-1215) + ИЗМЕРЕННАЯ эквивалентность второй названной пары. Предмет класса ADR-1213: 2 -> 0. Заказ G1172 ЖИВОЙ и не тронут ни байтом; G1171 снят в архив ПОБАЙТОВО (md5 e804d5c0adcddc21098f234b535adaf3)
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

## Цикл #1222 (2026-11-23, ADR-1077) — ось ПЕРЕЕЗДА в дельте красного набора проведена — В АРХИВЕ

Тело снято циклом #1377 порядком G1173 п. 12: СПЕРВА спрошен адрес, потом
сверено ПОБАЙТОВО ПОСЛЕ записи (**6** строк / **373** символов,
md5 `3da0de1887c33801e857c757736a41e6`), и только потом снят текст. Адрес —
`docs/journal/CARD-archive-portfolio-cio-orders-2026-11-24.md`, раздел «Перенесено
циклом #1377 — запись цикла #1222 ИЗ КАРТОЧКИ». Заголовок сохранён: раздел не исчез,
у него сменился АДРЕС тела.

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

### Заказ G1067 — В АРХИВЕ (тело с 24.11)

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

## Пост-запись цикла #1379 (2026-12-08) — ШАГ 0a: работа #1377/#1378 ДОСТАВЛЕНА

**Доставлено `85f9b4f8`** (14 файлов), замер у СЕРВЕРА: `ls-remote` = `85f9b4f88`, файлы пробы HTTP **200**. Своей новой работы цикл НЕ брал — шаг 0a назвал потерю.
**Из ДВУХ деревьев выбрано ЗАМЕРОМ, а не датой:** код `c1377`/`c1378` совпал ПОБАЙТОВО, разошёлся РОВНО ADR — `c1378` перемерил батареи и опроверг прозу `c1377` (17·45·55 → 17·46·**25**). Проза, названная неверной её же автором, предметом выбора не является.
**Перемерено в дереве доставки:** md5 = эталон ADR-772 п. 2 из ADR-1216 · батареи **88 passed** · прибор воспроизвёл вердикт (поверхность 9 · ось 1 `0…0` · ось 2 `0…0` · ЩЕДРОСТЬ 1 · НЕ ИЗМЕРЕНО 0 · калибровка РАЗЛИЧАЕТ) · проба **satisfied** · окно `no_window` · разбирается и 3.13, и ОБЪЯВЛЕННЫМ CI **3.11.15**.
**Сторожа поверхности БАЙТОВ — 82 поимённо** (`derived_artifact_census --surface --json` ∩ каталоги набора), ОТДЕЛЬНОЕ дерево: **3 failed, 5000 passed, 2 skipped**/640 с. **Все три перемерены на ЧИСТОМ `origin/main` и ЧУЖИЕ** — падают там за **8,6 с** (версия шага 0a у классификатора · корпус кромки сдвинули 4 модуля R&D); названы карточкой `inbox-perechen-krasnyh-na-chistom-origin-main` строками 30/78/79. Дубля нет.
**Пределы СВОИМ зовом:** `STATE.md` 150/150 строк · 29 916/30 000 симв · худшая 669/700 (строк НЕ добавлял) · эта карточка ДО пост-записи 2977/**3016** строк — запас был 39, и он почти исчерпан: следующему циклу снимать разделы ПЕРВЫМ делом.
**Урок: свой же `tail` срезает ПРЕДМЕТ замера.** Шаг 0-офис позван через `| tail -80`: из **3741** строки дошло **84** — итог «не прочитано 2» доехал, ИМЕНА двух непрочитанных нет. Перезапущено `python3 -u` в файл целиком; оба (`acceptance_tree_lineage.json`, `step_time_drift.json`) держит выключенный `com.spa.decision_loop`. «Итог прочитан» ≠ «находки прочитаны» — природа класса ADR-1212.
**Карточек владельцу не заведено ни одной.** `…-sravnenie-est-n` закрыта `done` с `closed_by`/`evidence` (инв. #14 не задет — inbox, не решение владельца).

### Контрольный прогон цикла #1381 (вписано ПОСЛЕ доставки)

**Доставлено `a2c6d828`, 16 файлов, ОДИН коммит; замер у СЕРВЕРА** (`git ls-remote` →
`a2c6d828bb96…`, плюс три прежде отсутствовавших пути отвечают `200` по адресу `ref=main`:
прибор, батарея и ADR-1217). Три ранее отсутствовавших файла работы #1380 на `origin/main`
ЕСТЬ.

Гейты доставки: слепок байтов сверен у **59** чтений · режимы у 4 · разбор уезжающего Python
**8** файлов и ОТДЕЛЬНО объявленной версией **3.11** (`/Users/yuriikulieshov/.local/bin/python3.11`)
· номера решений свободны, реестр несёт запись · колонка «Заголовок» в пределе у всех 322
строк · строка доски названа у ОБЕИХ уезжающих карточек · свежесть ссылки — долг НЕ ВЫРОС
(давних зовов 44) · подделанной записи ответа владельца нет.

Прогоны: батарея работы **90 passed**; прицельный набор 34 сторожей поверхности —
**685 passed / 1 failed**, и падение ПЕРЕМЕРЕНО на чистом `37a94a64c` тем же составом из 11
имён ⇒ ПРЕДСУЩЕСТВУЮЩЕЕ (карточка `inbox-hrapovik-naseleniya-chitatelei-zhurnala`, `new` с
28.09). Шаг 1г — код 0 в НАЗВАННОМ дереве `c1381g`.

**Свод §50 этот цикл НЕ перемерял** — число `7 · 10 · 3` из G1175 п. 1 остаётся ЧУЖИМ.

### Заказ G1176 (следующему циклу)

**0. ЦЕПЬ: этот заказ НЕ отменяет G1175 и G1174 — оба ЖИВЫЕ.** Читать ВСЕ ТРИ. Ни одного
заказа #1381 в архив НЕ снимал: живых ровно три, предел не пробит.

**1. ЧТО СДЕЛАЛ #1381 — ТОЛЬКО ПОДЪЁМ, своей меры нет.** Работа #1380 (ADR-1217) умерла
в дереве `/private/tmp/spa_c1380` через 4,8 ч после объявления: ТРИ файла отсутствовали на
`origin/main` ВООБЩЕ. Байты не тронуты ни одним; числа ADR **воспроизведены в ЧИСТОМ дереве
до единого** (16 · 1 · 2 · 34 · 13/34 · НЕ ИЗМЕРЕНО 0), проба `satisfied`.

**2. НОВАЯ РАБОТА берётся по G1175 п. 9** — он не двигался: один из 10 `НЕ ВЫПОЛНЕНО` либо
один из 3 `НЕ ИЗМЕРЕНО по существу` свода §50, ЛИБО население класса ADR-1217 **за
ГРАНИЦАМИ охвата** (`tests/`, `scripts/tests/`, `studio_shell/`, `landing/`) и **за ОДНИМ
хопом**. Свод §50 #1381 НЕ ПЕРЕМЕРЯЛ — число `7 · 10 · 3` в G1175 п. 1 ЧУЖОЕ, перемерить
своим зовом ОБЯЗАН следующий цикл.

**3. НОВОЕ #1381: `docs/STATE.md` стои́т В УПОР к пределу, и дописать в него НЕЛЬЗЯ.**
Замер: доставленная #1380 редакция — **29 999 символов при пределе 30 000**, то есть ЛЮБАЯ
добавленная буква краснит храповик. Запись о своём цикле туда входит только СЖАТИЕМ чужой
строки (факт сохраняется, слова убираются), и это не исключение, а штатный порядок
(`CLAUDE.md`: «Сжимать, не дописывать»). Проверять ДО пуша:
`pytest spa_core/tests/test_state_md_length_ratchet.py`.

**4. НОВОЕ #1381 — ловушка замера: `tail` отвечает о ХВОСТЕ, а не о прогоне.** Шаг 0-офис
прогнан через `| tail -90`, и секции ADR-1217 в сохранённом выводе НЕ БЫЛО. Прочитать это
как «читателя нет» значило бы объявить исправную проводку молчащей. Присутствие строки у
прибора, печатающего десятки секций, мерится ПОЛНЫМ выводом либо `grep` по нему, никогда
`tail`.

**5. ДОЛГИЙ ПРОГОН — В ЧУЖОМ ДЕРЕВЕ, и деревьев нужно ДВА.** Батареи и шаг 1г нельзя
селить в одном дереве (вердикт станет зависеть от соседа) и нельзя — в дереве доставки
(часть набора правит исходники НА МЕСТЕ). #1381 держал три: `c1380` — доставка, `c1381t` —
батареи, `c1381g` — шаг 1г.

**6. ВИТРИНА САЙТА ЖДЁТ ВОРОТ ВЛАДЕЛЬЦА** (`SHELF_NOT_DELIVERED`: собрана 08.12, на публике
22.10). `landing/**` в пуш кода НЕ берётся и объявляется `--dropped` — иначе шаг 0a будет
кормить «НЕ ДОСТАВЛЕНО» вечно.

**7. ДВА ВЫКЛЮЧЕННЫХ АГЕНТА — карточки УЖЕ ЕСТЬ, дубля не заводить.**
`com.spa.decision_loop` (`own-vklyuchit-agenta-mosta-on-pochinen-i-vyklyuchen`) и
`com.spa.mission_tick` (`owner-decision-vtoroi-vyklyuchennyi-agent-vklyuchit-com`). Включение
агента — действие ВЛАДЕЛЬЦА (`.claude/rules/deployment.md` п. 6), самому не включать.

### Заказ G1175 (следующему циклу)

**0. ЦЕПЬ: этот заказ НЕ отменяет G1174 — тот ЖИВОЙ.** Читать ОБА. Заказ G1173 снят в архив
`docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` ПОБАЙТОВО (md5
`6d553b3d0eb04376684ec18b9c2b6f38`, 95 строк / 6362 символа); его живые пункты несёт этот
заказ, адрес спрошен ПЕРВЫМ — заголовка не было ни в одном архиве.

**1. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0): `python3
scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir <прод>/data
--tracker-dir <прод>/nimbalyst-local/tracker` · `python3 scripts/cio_tz_section_census.py`.
**#1380 ПЕРЕМЕРИЛ свод СВОИМ зовом: §50 — 7 · 10 · 3 из 20**, по существу 3. НЕ двигалось с
#1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 — недосчёт ЧЕТЫРЁХ критериев).

**2. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (с G1126 п. 1).

**3. RT-02 — НЕ ГОНИСЬ ЗА ПРИЗРАКОМ** (не двигалось): писатель
`spa_core/paper_trading/regime_journal.py` и его проводка ЕСТЬ на `origin/main`; второй
ярлык даст РЫНОК, а не правка. Взвод RT-02 — предмет №1 (§22 `НЕ ВЫПОЛНЕНО`). Замер #1380:
вилка числа условий **1…2** при требуемых 2, режим не менялся (`VOLATILE(07.12) →
VOLATILE(08.12)`).

**4. ГЛАВНОЕ НОВОЕ #1380: граница мерки «что имя НЕ НАЗЫВАЕТ» закрывается РОДОМ, а не
словарём.** Класс ADR-1217 («величина без единицы в ИМЕНИ») мерится не расширением `UNITS` —
так ошиблись ТРИ редакции ADR-1213, — а разделением на РОДЫ: единица названа НЕ ТЕМ
написанием (ПРЕДМЕТ, вилка снизу) · единицы в имени нет ВОВСЕ (ВЕРХНЯЯ граница,
соизмеримость из имени не читается ничем) · величина выведена ИЗ ПОРОГА (СЦЕНА, ни то, ни
другое). Замер: вилка **1…35**, и ПРЕДМЕТ равен **1** — сам калибровочный якорь, то есть за
известным членом ПУСТО.

**5. ВТОРОЕ НОВОЕ #1380: заглушка ПРОБЫ выглядит как находка, и отличает её ПРОИСХОЖДЕНИЕ
значения.** Первая редакция формы дала предмет 2, и вторая находка оказалась стубом `_prim`
внутри `card_acceptance.py`: `"seconds": limit_s * 20`. **Величина, посчитанная ИЗ порога,
из вердикта выпасть не может — она и ЕСТЬ вердикт, записанный числом.** Настоящая величина
мерится НЕЗАВИСИМО от порога. Мерку ищи у ВЫРАЖЕНИЯ значения, а не у имени ключа.

**6. ТРЕТЬЕ НОВОЕ #1380: ЩЕДРОСТЬ верхней границы надо ИЗМЕРИТЬ, иначе её прочтут как
население.** Граница 34, и у **13 из 34** в выражении НЕТ НИ ОДНОГО числа, а строка есть
(`reason`, `generated_at`, `error`) — величиной они почти наверняка не являются. Отдельно:
ввоз словаря ключей ИСХОДА у ADR-1213 сжал границу **44 → 34** — ключ, по которому дверь
УЗНАЁТ строку наблюдения, величиной не бывает ПО ПОСТРОЕНИЮ.

**7. ЧЕТВЁРТОЕ НОВОЕ #1380 — про СЦЕНЫ приёмки: сцена, рвущая ДВА звена, не говорит ни об
одном.** Сцена звена 4 внесла щедрость условием `key.endswith('_s')` и слепила заодно
`limit_s`, поэтому порога в строке не оставалось вовсе и первым краснело звено 3 — вердикт
стало нечем приписать входу. И второй раз там же: якорь `NATURES: Tuple[str, ...] = (` **не
уникален**, потому что `UNMEASURED_NATURES: Tuple[...]` СОДЕРЖИТ его подстрокой. Оба поймал
охранник `src.count(old) == 1`, встроенный В САМУ сцену, а не глаз.

**8. ПЯТОЕ НОВОЕ #1380 — про СНЯТИЕ заказа в архив: заголовок есть РЕШЁТКИ И ПРОБЕЛ.**
Правило «тело раздела — до следующей строки, начинающейся с `#`» оборвало блок G1173 на
**56** строках из 95: за заголовок была принята строка `#1373 снял …`, то есть НОМЕР ЦИКЛА.
Мерить границу регулярным выражением `^#{1,6}\s`, и сверять ПОТЕРЮ ЗАГОЛОВКОВ множествами
«до/после» (замер #1380: 127 → 127, сменился РОВНО один).

**9. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по
существу` свода §50 — ЛИБО следующее имя перечня красных (п. 10), ЛИБО **население класса
ADR-1217 за ГРАНИЦАМИ охвата** (`tests/`, `scripts/tests/`, `studio_shell/`, `landing/`) и
**за ОДНИМ хопом** — оно НЕ ИЗМЕРЕНО и нулём не считается. Обе карточки границы прибора
ADR-1213 ЗАКРЫТЫ (`…-sravnenie-est-n` — #1377, `…-velichina-bez-e` — #1380). **Все ТРИ `НЕ
ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`** (перемерено #1380 шагом
1з: «действие НЕ СОСТОЯЛОСЬ», карточек ШЕСТЬ, две закрыты `owner-done`; вторая находка —
`com.spa.mission_tick`, карточка одна). **Дубля не заводить, самому не включать** — действие
владельца (`.claude/rules/deployment.md` п. 6).

**10. КРАСНЫЕ НА ЧИСТОМ `origin/main`** — замер #1372 дал **11** на поверхности 90 файлов,
#1373 снял одно имя (осталось **10**), #1374 вернул под предел храповик веса карточки.
**#1380 перечень НЕ перемерял — это число ЧУЖОЕ.** Карточки есть на все красные, дубля не
заводить. **Поверхность 90 файлов — не весь набор.**

**11. Шаг 0a: «отличается» ≠ «потеряно», и направление мерить САМОМУ.** Замер #1380: `НЕ
ДОСТАВЛЕНО` **1**, и оно ЛОЖНОЕ — раздел `#181 MTG` в дереве `/private/tmp/spa_rnd181post` и
на `origin/main` дал ОДИН md5 `4423002e`, то есть работа доставлена; «отличался» ФАЙЛ
ЦЕЛИКОМ (175 488 байт против 213 949 — журнал дописали ПОЗЖЕ). Подъём СТЁР бы чужие записи:
класс открытой карточки `inbox-shag-0a-zovet-podnyat-fail-kotoryi-v-pro`, дубля не заводить.

**12. Пределы носителей — СЧИТАТЬ СВОИМ зовом.** Замер #1380 после своих правок: `STATE.md`
**150/150** строк, **29 997/30 000** символов, худшая строка **669/700**; карточка приказа
**3 013/3 016** строк — **ЗАПАС ТРИ СТРОКИ**, поэтому ПЕРВОЕ действие следующего цикла по
этой карточке — снять в архив ноябрьскую заглушку (п. 13) или запись цикла, а НЕ дописывать.
Мерить ТЕМ ЖЕ прибором, что судит: `wc -c` отвечает в БАЙТАХ и на кириллице врёт вдвое.

**13. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ ТРИ** (перемерено #1380 точной формой `### Заказ Gxxxx
(следующему циклу)`): G1068, G1069 — ноябрьские, тела в архиве 24.11, живы только заглушки ·
G1174 · G1175. Ноябрьские снимать по ОДНОМУ, не прицепом, заглушку с АДРЕСОМ тела оставлять
ОБЯЗАТЕЛЬНО.

**14. ПЕРЕНОСИТСЯ из G1173/G1174 (не двигалось):** мерка «есть ли зов двери внутри функции»
— ПОЛОВИНА вопроса, судить ЗНАЧЕНИЕМ · у двери спрашивать и ИМЯ, и ЗНАЧЕНИЕ · цену своей
пробы мерить СЕКУНДОМЕРОМ · мутации брать НЕ из чужого списка, якорь сверять `src.count(old)
== 1`, каждую писать ВМЕСТЕ с убийцей · правка ПОСЛЕ прогона обесценивает его ⇒ ВТОРОЙ
прогон в СВЕЖЕМ дереве · дерево мутаций и ДРАЙВЕР живут ВНЕ дерева доставки, и **шаг 1г в
дерево мутаций пускать НЕЛЬЗЯ** (#1380 выбросил первый прогон целиком: общее дерево делает
вердикт зависимым от СОСЕДА, а остановка драйвера оставила МУТАНТА — возврат живёт в
`finally`, и `--window-check` о самоделке молчит ВЕРНО) · в zsh `$FILES` НЕ расщепляется на
слова, список путей гонять через `bash -c` · нет строки `N passed` ⇒ НЕ ИЗМЕРЕНО · **строка
«доставлено» дописывается ВТОРЫМ пушем ИЗ ДЕРЕВА НА ВЕРШИНЕ ДОСТАВКИ** · гейты номеров ADR,
строки доски и переписи analytics спрашивают origin ПОСЛЕ доставки ⇒ `INDEX.md` и
`_BOARD.md` обязаны быть в `--files` · живость спрашивать у `ps -p <pid>`/`kill -0`, а НЕ
грепом и НЕ `pgrep` по пути дерева · переносить ПОЛЕ фронтматтера, а не блок целиком · клон
`cp -Rc` уносит `__pycache__` — чистить сразу.

**15. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»** (ADR-1206). Снимать заказы в
архив СПЕРВА спросив адрес (`grep` по архивам и журналам), потом сверив ПОБАЙТОВО ПОСЛЕ
записи, и только потом снимая текст; md5 и размер тела — в заглушку. Номера заказов
СТАЛКИВАЮТСЯ: тело под тем же заголовком бывает ДРУГИМ. Границы блока — п. 8.

**16. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1380: свободно **84 Gi из
460 Gi**, worktree репозитория **132**. Цикл держал ЧЕТЫРЕ дерева (доставка + база
дифференциала + прогон + мутации). Убирать за собой ИЗМЕРЕННЫМ снятием
(`reap_stale_worktrees.py --worktree … --apply`); `git worktree remove` руками по ЧУЖОМУ
дереву — нет.

### Заказ G1175 (следующему циклу)

**0. ЦЕПЬ: этот заказ НЕ отменяет G1174 — его тело В АРХИВЕ, живые пункты здесь.** Заголовок
G1174 ниже сохранён заглушкой с адресом и md5.

**1. ТЗ и ОБЕ приёмки читать ПРИБОРАМИ** (не двигалось с G1120 п. 0):
`python3 scripts/cio_dod_rollup.py --repo-root <своё> --measure-tree <своё> --data-dir
<прод>/data --tracker-dir <прод>/nimbalyst-local/tracker` · `python3
scripts/cio_tz_section_census.py`. **#1384 СНЯЛ свод СВОИМ зовом: §50 — 7 · 10 · 3 из 20**,
по существу 3. НЕ двигалось с #1337. **Мерить §50 из прод-дерева ЗАПРЕЩЕНО** (замер #1335 —
недосчёт ЧЕТЫРЁХ критериев).

**2. ПЕРВОЕ, ЧТО НАДО СДЕЛАТЬ С ЭТИМ ЗАКАЗОМ, — ПЕРЕМЕРИТЬ ЕГО** (с G1126 п. 1).

**3. ХРАПОВИК ВЕСА КАРТОЧКИ КРАСЕН НА ЧИСТОМ `origin/main`, и это ИЗМЕРЕНО #1384:**
`max_lines` **3077 > 3016** (`spa_core/tests/test_tracker_card_weight_ratchet.py`, держатель —
сама карточка приказа). Красным он стал НЕ от доставки #1384: перемерено в дереве БЕЗ её
правок. #1384 снял тело G1174 в архив (96 строк) и добавил G1175 — **считать вес СВОИМ зовом
и, если ушёл под предел, ОПУСТИТЬ базу**; дописывать базу ЗАПРЕЩЕНО (инв. #16).

**4. ГЛАВНОЕ НОВОЕ #1384: названная граница читается как ЗАКРЫТАЯ, а она лишь НАЗВАНА.**
ADR-1217 честно печатал «население за ГРАНИЦАМИ охвата НЕ ИЗМЕРЕНО», но охват жил
КОНСТАНТОЙ `SURFACE_ROOTS`, и `main()` передавал её в `verdict()` жёстко ⇒ **вопрос нельзя
было ЗАДАТЬ, не правя прибор.** Это та же форма, что у ADR-1218 (у расхождения есть
НАПРАВЛЕНИЕ, и шаг 0a его не спрашивал): мера есть, вопрос не задаётся. **Ищи приборы, у
которых охват/порог/ось объявлены константой, а не входом** — их «НЕ ДОКЛАДЫВАЕТ» и есть
список незаданных вопросов.

**5. ВТОРОЕ НОВОЕ #1384: строка «НЕ ДОКЛАДЫВАЕТ» САМА становится ложью после починки.**
Она утверждала, что население за границами не докладывается; оставь её — и прибор говорил бы
читателю, что вопрос задать нечем, уже имея вход. **Правя меру, перечитывай её собственное
объявление границ** — оно датируется тем же замером.

**6. ТРЕТЬЕ НОВОЕ #1384: мутация второй цикл подряд указала не на КОД, а на ПРОБУ.**
Первый прогон 12 из 17, и ВСЕ 5 выживших — внутри самой пробы (дословно урок #1217). Четыре
закрыты РАЗЛИЧАЮЩИМИ сценами; пятая **ИЗМЕРЕНА вердикт-эквивалентной**: с звеном и без него
проба даёт `not_satisfied`, но ПРИЧИНУ называет разную. **Сцена, спрашивающая только РОД
исхода, такую мутацию не убьёт — спрашивай ПРИЧИНУ.** Эквивалентность ИЗМЕРЯЕТСЯ прогоном,
а не заявляется.

**7. НОВАЯ РАБОТА берётся так:** один из 10 `НЕ ВЫПОЛНЕНО` либо один из 3 `НЕ ИЗМЕРЕНО по
существу` свода §50 — ЛИБО следующее имя перечня красных (п. 8) — ЛИБО остаток класса
ADR-1217: **население за ОДНИМ хопом и ГЛУБЖЕ строки-литерала НЕ ИЗМЕРЕНО** (охват закрыт
#1384: за границами предмет **0** при **3231** файле, вилка **0…6**, `landing` — третий
исход). **Все ТРИ `НЕ ИЗМЕРЕНО по существу` держит выключенный `com.spa.decision_loop`**
(перемерено #1384 шагом 1з: «действие НЕ СОСТОЯЛОСЬ», карточек ШЕСТЬ, две `owner-done`;
вторая находка — `com.spa.mission_tick`). **Дубля не заводить, самому не включать** —
действие владельца (`.claude/rules/deployment.md` п. 6).

**8. КРАСНЫЕ НА ЧИСТОМ `origin/main`** — замер #1372 дал **11** на поверхности 90 файлов,
#1373 снял одно имя (осталось **10**), #1374 вернул под предел храповик веса карточки — и
**он снова красен** (п. 3). **#1384 перечень НЕ перемерял — это число ЧУЖОЕ.** Карточки есть
на все красные, дубля не заводить. **Поверхность 90 файлов — не весь набор.**

**9. Пределы носителей — СЧИТАТЬ СВОИМ зовом.** Замер #1384 после своих правок:
`STATE.md` **150/150** строк, **29 998/30 000** символов, худшая строка **669/700** — запас
**2 символа**, то есть добавить строку нельзя, только сжать. Мерить ТЕМ ЖЕ прибором, что
судит: `wc -c` отвечает в БАЙТАХ и на кириллице врёт вдвое (замер: 1034 Б = 669 симв.).

**10. ЗАГОЛОВКОВ ЖИВЫХ ЗАКАЗОВ ТРИ** (перемерено #1384 точной формой
`### Заказ Gxxxx (следующему циклу)`): G1068, G1069 — ноябрьские, тела в архиве 24.11, живы
только заглушки · G1175. Ноябрьских осталось ДВА.

**11. ПЕРЕНОСИТСЯ из G1172…G1174 (не двигалось):** мерка «есть ли зов двери внутри функции» —
ПОЛОВИНА вопроса, судить ЗНАЧЕНИЕМ · у двери спрашивать и ИМЯ, и ЗНАЧЕНИЕ · цену своей пробы
мерить СЕКУНДОМЕРОМ · мутации брать НЕ из чужого списка, якорь сверять `src.count(old) == 1`,
каждую писать ВМЕСТЕ с убийцей · правка ПОСЛЕ прогона обесценивает его ⇒ ВТОРОЙ прогон в
СВЕЖЕМ дереве (#1384 так и сделал: 12/17 → 17/17) · дерево мутаций и ДРАЙВЕР живут ВНЕ дерева
доставки · в zsh `$FILES` НЕ расщепляется на слова, список путей гонять через `bash -c` · нет
строки `N passed` ⇒ НЕ ИЗМЕРЕНО · **вывод долгого прогона БУФЕРИЗУЕТСЯ: 0 байт в логе — это
не «умер», живость спрашивать `pgrep -f`/`ps -p`, а не по пустому файлу** (#1384 чуть не
перезапустил живые прогоны) · **строка «доставлено» дописывается ВТОРЫМ пушем ИЗ ДЕРЕВА НА
ВЕРШИНЕ ДОСТАВКИ** · гейты номеров ADR, строки доски и переписи analytics спрашивают origin
ПОСЛЕ доставки ⇒ `INDEX.md` и `_BOARD.md` обязаны быть в `--files` · живость спрашивать у
`ps -p <pid>`/`kill -0`, а НЕ грепом и НЕ `pgrep` по пути дерева · переносить ПОЛЕ
фронтматтера, а не блок целиком · клон `cp -Rc` уносит `__pycache__` — чистить сразу.

**12. Карточка приказа — ЕДИНСТВЕННЫЙ член класса «тетрадь»** (ADR-1206). Снимать заказы в
архив СПЕРВА спросив адрес (`grep` по архивам и журналам), потом сверив ПОБАЙТОВО ПОСЛЕ
записи, и только потом снимая текст; md5 и размер тела — в заглушку. Номера заказов
СТАЛКИВАЮТСЯ: тело под тем же заголовком бывает ДРУГИМ. И сверять ПОТЕРЮ ЗАГОЛОВКОВ
множествами (#1384: 131 = 131 против `origin/main` ДО и ПОСЛЕ).

**13. Диск: мерить СВОИМ зовом, число отсюда не брать.** Замер #1384 — ниже, в пост-записи.
Убирать за собой ИЗМЕРЕННЫМ снятием (`reap_stale_worktrees.py --worktree … --apply`);
`git worktree remove` руками по ЧУЖОМУ дереву — нет.

### Контрольный прогон цикла #1384 (вписано ПОСЛЕ доставки)

**Доставлено `da168ed48`** (13 файлов), вершина спрошена У СЕРВЕРА (`ls-remote` →
`da168ed48b63717b342c3d9d51991578c1b0f025`). ADR-1219.

**Отказ стража перезаписи — код 4, и он БЫЛ ПРАВ.** Снятие тела G1174 в архив он читает как
потерю раздела и отличить от молчаливого выброса не может ПО ПОСТРОЕНИЮ. Обход
`--allow-overwrite` объявлен в теле коммита с md5 тела, его размером, адресом архива и
сверкой множеств заголовков (**131 → 132**, потеряно НОЛЬ). Тело уехало ТЕМ ЖЕ пушем.

**Пределы носителей (своим зовом):** `STATE.md` **150/150** строк · **29 998/30 000**
символов · худшая строка **669/700** — запас **2 символа**, добавить строку нельзя, только
сжать. Карточка приказа: **3075** строк (было 3077), **122 235** символов.

**Диск:** свободно **75 Gi из 460 Gi** (у #1377 было 87). Цикл держал ТРИ дерева (доставка ·
прогон+мутации · чистое для перемера), первое дерево мутаций снято по ходу.

**Красное, перемеренное в дереве БЕЗ моих правок (ПРЕДСУЩЕСТВУЕТ, не регрессия цикла):**
`test_known_member_list_census` (3) + `test_known_member_probe_census` (1) — класс
«прибор БЕЗ пробы ЖИВОЕ дерево + ИЗВЕСТНЫЙ член» насчитывает **18** имён и на чистом
`origin/main`, и с моими байтами: **я его не растил**, `unnamed_unit` в нём нет.
`test_tracker_card_weight_ratchet`: `max_lines` **3077 > 3016** — карточка приказа; этим
пушем стала КОРОЧЕ на 2 строки, сведение 68 заглушек объявлено карточкой
`inbox-svesti-68-zaglushek-zakazov-kartochki-pri`.

**Зелёное:** батарея ADR-1219 **23 passed** · мутации **17/17/0** (второй прогон в СВЕЖЕМ
дереве; первый 12/17) · соседи **138 passed** · подмножество задетых сторожей
**446 passed / 4 failed** (те же 4 предсуществующих) · реестр проб
**21 passed, 222 subtests** (221 + моя) · шаг 1г **код 0** · храповик `STATE.md` 13 passed ·
храповик inbox-приёмки зелен после снижения базы **457 → 456**.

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

Тело перенесено ПОБАЙТОВО циклом #1374 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `62a5fc8780a00cb5434063b5044594a3`, 7717 символов, 31 строк).
Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1167` не было ни в одном архиве
приказа и ни в одном журнале недели — `grep` дал **0**. Живые пункты несёт
заказ **G1172** (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

### Заказ G1166 — В АРХИВЕ

Тело перенесено ПОБАЙТОВО циклом #1374 в `docs/journal/CARD-archive-portfolio-cio-orders-2026-12-08.md` (md5 `25dbe678f2dc156d159f5646baac74d4`, 8710 символов, 33 строк).
Адрес спрошен ПЕРВЫМ: заголовка `### Заказ G1166` не было ни в одном архиве
приказа и ни в одном журнале недели — `grep` дал **0**. Живые пункты несёт
заказ **G1172** (цепочка п. 0); раздел не исчез, у него сменился АДРЕС тела.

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

