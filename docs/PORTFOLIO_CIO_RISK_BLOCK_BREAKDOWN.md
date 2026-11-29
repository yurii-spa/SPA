# PORTFOLIO_CIO_RISK_BLOCK_BREAKDOWN — разбор блокировок RiskPolicy по девяти полям владельца

> **СГЕНЕРИРОВАН ЗАМЕРОМ, руками не набран.** Источник — `data/risk_policy_blocks.json` и `data/apy_series_daily.json`; генератор — `python3 -m spa_core.analytics.risk_block_breakdown_census --emit`.
> Правь генератор, а не этот файл: девятьсот клеток, набранных руками, были бы прозой о журнале, а не его разбором.

Критерий §50 приказа «Portfolio CIO»: **«Разобраны 9 risk_policy_blocks.»**. Девять полей на каждую блокировку названы владельцем в §5 ТЗ (подраздел «Risk blocks»).

## ПОПУЛЯЦИЯ ПРИКАЗА УТРАЧЕНА

Владелец назвал предметом **9 блокировок** за **Day 65 (2026-08-13)** — числа прочитаны из его же отчёта в карточке приказа, а не набраны здесь.

**Этого дня в журнале НЕТ.** дня приказа 2026-08-13 в журнале НЕТ: самая ранняя выжившая запись 2026-08-19, кольцевой буфер risk_policy_blocks.json держит последние 100 событий (писатель risk_gate._record_policy_block) — девять блокировок Day 65 разобрать НЕЧЕМ

Поэтому разбор ниже сделан по **выжившей** популяции, и это ДРУГАЯ популяция: сто событий за тринадцать дней против девяти за один. Подстановка объявлена здесь нарочно — документ, молча разобравший другую популяцию, выдавал бы её за популяцию приказа.

Выжившая популяция: **100** событий, 2026-08-19 … 2026-09-20 (13 дней).

Источник этого замера НАЗВАН: `/Users/yuriikulieshov/Documents/SPA_Claude/data` — разбор читается вместе со своим каталогом данных, иначе «сто событий» было бы утверждением ни об одном из существующих деревьев.

## Девять полей владельца — что журнал несёт

| поле владельца | записано | выведено | НЕ НАБЛЮДАЕМО |
|---|---:|---:|---:|
| timestamp | 100 | 0 | 0 |
| proposed action | 0 | 100 | 0 |
| source | 0 | 100 | 0 |
| destination | 0 | 100 | 0 |
| amount | 0 | 100 | 0 |
| rule that blocked | 0 | 100 | 0 |
| reason | 100 | 0 | 0 |
| whether block was correct | 0 | 100 | 0 |
| economic consequence | 0 | 96 | 4 |

Поля, производимые у КАЖДОГО события: timestamp, proposed action, source, destination, amount, rule that blocked, reason, whether block was correct.
Поля, не производимые НИ У ОДНОГО: —.

## ВЕРДИКТ О RISK POLICY

Последний вопрос §5 — «блокирует ли Risk Policy потенциально разумные portfolio reallocations». из 100 блокировок цена хода наблюдаема у 96; из них ход улучшал доходность у 47, ухудшал у 49, не менял у 0; РАЗЛИЧНЫХ ходов 16 (улучшавших 7).

Упущенная годовая доходность, сумма ПО СОБЫТИЯМ: **$5354.66** в год при 16 различных ходах (7 улучшавших).

Чего этот вердикт НЕ отвечает: признак один — знак разницы ставок; цена хода, устойчивость ставки и риск этим признаком НЕ судятся (§17, §19, §22 — другие вопросы). И сумма упущенного взята ПО СОБЫТИЯМ: один и тот же ход предлагается каждый цикл заново, поэтому сумма есть верхняя граница по событиям, а ценой для портфеля НЕ является.

## Разбор по событиям

### 2026-08-19T21:42:45.140022+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-19T21:42:45.140022+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.2544; destination_apy_pct=4.5687; spread_pp=0.3143; moved_usd=35000.0; foregone_usd_per_year=110.01 |

### 2026-08-19T21:56:19.407033+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-19T21:56:19.407033+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.2544; destination_apy_pct=4.5687; spread_pp=0.3143; moved_usd=35000.0; foregone_usd_per_year=110.01 |

### 2026-08-19T23:26:31.171134+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-19T23:26:31.171134+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.2544; destination_apy_pct=4.5687; spread_pp=0.3143; moved_usd=35000.0; foregone_usd_per_year=110.01 |

### 2026-08-19T23:43:38.378343+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-19T23:43:38.378343+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.2544; destination_apy_pct=4.5687; spread_pp=0.3143; moved_usd=35000.0; foregone_usd_per_year=110.01 |

### 2026-08-20T01:09:54.380579+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T01:09:54.380579+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | maple, morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 65000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.8592; destination_apy_pct=4.5711; spread_pp=-0.2882; moved_usd=60000.0; foregone_usd_per_year=-172.91 |

### 2026-08-20T02:21:33.843982+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T02:21:33.843982+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T02:25:49.527492+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T02:25:49.527492+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T02:35:04.559457+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T02:35:04.559457+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T02:39:54.344132+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T02:39:54.344132+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T04:05:11.122750+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T04:05:11.122750+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T04:16:02.188296+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T04:16:02.188296+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T04:17:01.661400+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T04:17:01.661400+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T04:18:39.396073+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T04:18:39.396073+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T04:22:44.435880+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T04:22:44.435880+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T05:33:06.504457+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T05:33:06.504457+00:00 |
| proposed action | decrease=['compound_v3', 'maple']; increase=['aave_v3', 'morpho_blue'] |
| source | compound_v3, maple |
| destination | aave_v3, morpho_blue |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.9018; destination_apy_pct=4.6105; spread_pp=-0.2914; moved_usd=30000.0; foregone_usd_per_year=-87.41 |

### 2026-08-20T05:49:03.023726+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T05:49:03.023726+00:00 |
| proposed action | decrease=['compound_v3', 'maple']; increase=['aave_v3', 'morpho_blue'] |
| source | compound_v3, maple |
| destination | aave_v3, morpho_blue |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.9018; destination_apy_pct=4.6105; spread_pp=-0.2914; moved_usd=30000.0; foregone_usd_per_year=-87.41 |

### 2026-08-20T06:00:11.087520+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T06:00:11.087520+00:00 |
| proposed action | decrease=['compound_v3', 'maple']; increase=['aave_v3', 'morpho_blue'] |
| source | compound_v3, maple |
| destination | aave_v3, morpho_blue |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.9018; destination_apy_pct=4.6105; spread_pp=-0.2914; moved_usd=30000.0; foregone_usd_per_year=-87.41 |

### 2026-08-20T07:06:56.815356+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T07:06:56.815356+00:00 |
| proposed action | decrease=['maple']; increase=['compound_v3', 'morpho_blue'] |
| source | maple |
| destination | compound_v3, morpho_blue |
| amount | 25000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.8039; destination_apy_pct=4.9291; spread_pp=0.1252; moved_usd=20000.0; foregone_usd_per_year=25.03 |

### 2026-08-20T07:32:02.505830+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T07:32:02.505830+00:00 |
| proposed action | decrease=['maple']; increase=['compound_v3', 'morpho_blue'] |
| source | maple |
| destination | compound_v3, morpho_blue |
| amount | 25000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.8039; destination_apy_pct=4.9291; spread_pp=0.1252; moved_usd=20000.0; foregone_usd_per_year=25.03 |

### 2026-08-20T08:55:07.750577+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T08:55:07.750577+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T10:24:29.238690+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T10:24:29.238690+00:00 |
| proposed action | decrease=['maple']; increase=['compound_v3', 'morpho_blue'] |
| source | maple |
| destination | compound_v3, morpho_blue |
| amount | 25000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.8039; destination_apy_pct=4.9291; spread_pp=0.1252; moved_usd=20000.0; foregone_usd_per_year=25.03 |

### 2026-08-20T10:35:13.665537+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T10:35:13.665537+00:00 |
| proposed action | decrease=['maple']; increase=['compound_v3', 'morpho_blue'] |
| source | maple |
| destination | compound_v3, morpho_blue |
| amount | 25000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.8039; destination_apy_pct=4.9291; spread_pp=0.1252; moved_usd=20000.0; foregone_usd_per_year=25.03 |

### 2026-08-20T10:51:22.028863+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T10:51:22.028863+00:00 |
| proposed action | decrease=['maple']; increase=['compound_v3', 'morpho_blue'] |
| source | maple |
| destination | compound_v3, morpho_blue |
| amount | 25000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.8039; destination_apy_pct=4.9291; spread_pp=0.1252; moved_usd=20000.0; foregone_usd_per_year=25.03 |

### 2026-08-20T12:06:33.381106+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T12:06:33.381106+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T12:17:22.556446+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T12:17:22.556446+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T12:35:17.998041+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T12:35:17.998041+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T13:57:51.075382+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T13:57:51.075382+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T14:12:16.554303+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T14:12:16.554303+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T14:32:12.609270+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T14:32:12.609270+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T16:02:17.315390+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T16:02:17.315390+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T17:27:05.073570+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T17:27:05.073570+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T17:35:13.474932+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T17:35:13.474932+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T19:16:35.831690+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T19:16:35.831690+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T22:14:36.866844+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T22:14:36.866844+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-20T23:54:08.595237+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-20T23:54:08.595237+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | maple, morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 50000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.85; destination_apy_pct=5.0134; spread_pp=0.1634; moved_usd=45000.0; foregone_usd_per_year=73.52 |

### 2026-08-21T01:32:21.914405+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T01:32:21.914405+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | maple, morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 65000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3412; destination_apy_pct=3.307; spread_pp=-1.0342; moved_usd=60000.0; foregone_usd_per_year=-620.49 |

### 2026-08-21T01:41:01.367720+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T01:41:01.367720+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | maple, morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 65000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3412; destination_apy_pct=3.307; spread_pp=-1.0342; moved_usd=60000.0; foregone_usd_per_year=-620.49 |

### 2026-08-21T01:55:49.257153+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T01:55:49.257153+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | maple, morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 65000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3412; destination_apy_pct=3.307; spread_pp=-1.0342; moved_usd=60000.0; foregone_usd_per_year=-620.49 |

### 2026-08-21T02:21:52.157104+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T02:21:52.157104+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | maple, morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 65000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3412; destination_apy_pct=3.307; spread_pp=-1.0342; moved_usd=60000.0; foregone_usd_per_year=-620.49 |

### 2026-08-21T03:02:07.743156+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T03:02:07.743156+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | maple, morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 65000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3412; destination_apy_pct=3.307; spread_pp=-1.0342; moved_usd=60000.0; foregone_usd_per_year=-620.49 |

### 2026-08-21T04:12:23.790863+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T04:12:23.790863+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | maple, morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 65000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3412; destination_apy_pct=3.307; spread_pp=-1.0342; moved_usd=60000.0; foregone_usd_per_year=-620.49 |

### 2026-08-21T04:38:11.181511+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T04:38:11.181511+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.3212; spread_pp=-0.7854; moved_usd=40000.0; foregone_usd_per_year=-314.16 |

### 2026-08-21T06:00:11.671458+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T06:00:11.671458+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.3212; spread_pp=-0.7854; moved_usd=40000.0; foregone_usd_per_year=-314.16 |

### 2026-08-21T06:05:16.171679+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T06:05:16.171679+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.3212; spread_pp=-0.7854; moved_usd=40000.0; foregone_usd_per_year=-314.16 |

### 2026-08-21T07:21:40.730929+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T07:21:40.730929+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T07:26:13.276029+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T07:26:13.276029+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T08:35:31.161406+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T08:35:31.161406+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T08:55:58.318185+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T08:55:58.318185+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T10:22:48.021441+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T10:22:48.021441+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T11:00:17.173495+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T11:00:17.173495+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T11:28:59.590645+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T11:28:59.590645+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T11:46:49.583550+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T11:46:49.583550+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T13:18:32.829171+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T13:18:32.829171+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-21T13:27:57.972947+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-21T13:27:57.972947+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['compound_v3', 'morpho_blue'] |
| source | morpho_steakhouse |
| destination | compound_v3, morpho_blue |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1066; destination_apy_pct=3.5315; spread_pp=-0.5751; moved_usd=35000.0; foregone_usd_per_year=-201.28 |

### 2026-08-22T00:27:19.633471+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-22T00:27:19.633471+00:00 |
| proposed action | decrease=['compound_v3', 'maple', 'morpho_steakhouse']; increase=['aave_v3'] |
| source | compound_v3, maple, morpho_steakhouse |
| destination | aave_v3 |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3636; destination_apy_pct=3.2526; spread_pp=-1.111; moved_usd=35000.0; foregone_usd_per_year=-388.84 |

### 2026-08-22T01:01:59.710256+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-22T01:01:59.710256+00:00 |
| proposed action | decrease=['compound_v3', 'maple', 'morpho_steakhouse']; increase=['aave_v3'] |
| source | compound_v3, maple, morpho_steakhouse |
| destination | aave_v3 |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.3636; destination_apy_pct=3.2526; spread_pp=-1.111; moved_usd=35000.0; foregone_usd_per_year=-388.84 |

### 2026-08-22T01:55:39.387006+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-22T01:55:39.387006+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3 |
| amount | 15000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8523; destination_apy_pct=3.2526; spread_pp=-0.5997; moved_usd=10000.0; foregone_usd_per_year=-59.97 |

### 2026-08-22T02:07:45.875863+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-22T02:07:45.875863+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3 |
| amount | 15000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8523; destination_apy_pct=3.2526; spread_pp=-0.5997; moved_usd=10000.0; foregone_usd_per_year=-59.97 |

### 2026-08-22T02:23:35.045286+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-22T02:23:35.045286+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3 |
| amount | 15000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8523; destination_apy_pct=3.2526; spread_pp=-0.5997; moved_usd=10000.0; foregone_usd_per_year=-59.97 |

### 2026-08-22T02:32:38.280602+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-22T02:32:38.280602+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3 |
| amount | 15000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8523; destination_apy_pct=3.2526; spread_pp=-0.5997; moved_usd=10000.0; foregone_usd_per_year=-59.97 |

### 2026-08-23T00:38:07.728512+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-23T00:38:07.728512+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1227; destination_apy_pct=3.3797; spread_pp=-0.743; moved_usd=40000.0; foregone_usd_per_year=-297.2 |

### 2026-08-23T00:57:43.436374+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-23T00:57:43.436374+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1227; destination_apy_pct=3.3797; spread_pp=-0.743; moved_usd=40000.0; foregone_usd_per_year=-297.2 |

### 2026-08-23T01:26:59.733580+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-23T01:26:59.733580+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1227; destination_apy_pct=3.3797; spread_pp=-0.743; moved_usd=40000.0; foregone_usd_per_year=-297.2 |

### 2026-08-23T01:53:34.786880+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-23T01:53:34.786880+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1227; destination_apy_pct=3.3797; spread_pp=-0.743; moved_usd=40000.0; foregone_usd_per_year=-297.2 |

### 2026-08-23T02:17:04.167806+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-23T02:17:04.167806+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1227; destination_apy_pct=3.3797; spread_pp=-0.743; moved_usd=40000.0; foregone_usd_per_year=-297.2 |

### 2026-08-23T02:24:49.077351+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-23T02:24:49.077351+00:00 |
| proposed action | decrease=['morpho_steakhouse']; increase=['aave_v3', 'compound_v3'] |
| source | morpho_steakhouse |
| destination | aave_v3, compound_v3 |
| amount | 45000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.1227; destination_apy_pct=3.3797; spread_pp=-0.743; moved_usd=40000.0; foregone_usd_per_year=-297.2 |

### 2026-08-24T03:29:16.153660+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T03:29:16.153660+00:00 |
| proposed action | decrease=['spark_susds']; increase=['compound_v3'] |
| source | spark_susds |
| destination | compound_v3 |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (compound_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.9053; destination_apy_pct=6.7125; spread_pp=2.8072; moved_usd=5000.0; foregone_usd_per_year=140.36 |

### 2026-08-24T16:38:07.660162+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T16:38:07.660162+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.9053; destination_apy_pct=4.1807; spread_pp=0.2754; moved_usd=5000.0; foregone_usd_per_year=13.77 |

### 2026-08-24T17:43:26.798569+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T17:43:26.798569+00:00 |
| proposed action | decrease=['morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 15000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.043; destination_apy_pct=4.1179; spread_pp=0.0749; moved_usd=10000.0; foregone_usd_per_year=7.49 |

### 2026-08-24T19:01:06.812740+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T19:01:06.812740+00:00 |
| proposed action | decrease=['morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 15000.0 |
| rule that blocked | single-chain concentration limit |
| reason | aave_v3: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (aave_v3@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.043; destination_apy_pct=4.1179; spread_pp=0.0749; moved_usd=10000.0; foregone_usd_per_year=7.49 |

### 2026-08-24T20:49:18.455370+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T20:49:18.455370+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.9053; destination_apy_pct=4.1807; spread_pp=0.2754; moved_usd=5000.0; foregone_usd_per_year=13.77 |

### 2026-08-24T20:55:19.538830+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T20:55:19.538830+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.9053; destination_apy_pct=4.1807; spread_pp=0.2754; moved_usd=5000.0; foregone_usd_per_year=13.77 |

### 2026-08-24T22:30:45.015235+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T22:30:45.015235+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.9053; destination_apy_pct=4.1807; spread_pp=0.2754; moved_usd=5000.0; foregone_usd_per_year=13.77 |

### 2026-08-24T22:49:27.200270+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-24T22:49:27.200270+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.9053; destination_apy_pct=4.1807; spread_pp=0.2754; moved_usd=5000.0; foregone_usd_per_year=13.77 |

### 2026-08-25T00:16:42.907690+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T00:16:42.907690+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8447; destination_apy_pct=4.1946; spread_pp=0.3499; moved_usd=5000.0; foregone_usd_per_year=17.5 |

### 2026-08-25T01:48:18.391354+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T01:48:18.391354+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | maple, morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.5653; destination_apy_pct=3.3996; spread_pp=-1.1657; moved_usd=30000.0; foregone_usd_per_year=-349.72 |

### 2026-08-25T02:16:49.735416+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T02:16:49.735416+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | maple, morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.5653; destination_apy_pct=3.3996; spread_pp=-1.1657; moved_usd=30000.0; foregone_usd_per_year=-349.72 |

### 2026-08-25T02:21:36.011882+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T02:21:36.011882+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8447; destination_apy_pct=4.1946; spread_pp=0.3499; moved_usd=5000.0; foregone_usd_per_year=17.5 |

### 2026-08-25T02:37:48.641086+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T02:37:48.641086+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | maple, morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.5653; destination_apy_pct=3.3996; spread_pp=-1.1657; moved_usd=30000.0; foregone_usd_per_year=-349.72 |

### 2026-08-25T02:41:02.999608+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T02:41:02.999608+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | maple, morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.5653; destination_apy_pct=3.3996; spread_pp=-1.1657; moved_usd=30000.0; foregone_usd_per_year=-349.72 |

### 2026-08-25T04:19:26.404357+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T04:19:26.404357+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | maple, morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.5653; destination_apy_pct=3.3996; spread_pp=-1.1657; moved_usd=30000.0; foregone_usd_per_year=-349.72 |

### 2026-08-25T05:53:21.654475+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T05:53:21.654475+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | maple, morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.5653; destination_apy_pct=3.3996; spread_pp=-1.1657; moved_usd=30000.0; foregone_usd_per_year=-349.72 |

### 2026-08-25T06:00:13.241914+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T06:00:13.241914+00:00 |
| proposed action | decrease=['maple', 'morpho_steakhouse', 'spark_susds']; increase=['aave_v3'] |
| source | maple, morpho_steakhouse, spark_susds |
| destination | aave_v3 |
| amount | 35000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.5653; destination_apy_pct=3.3996; spread_pp=-1.1657; moved_usd=30000.0; foregone_usd_per_year=-349.72 |

### 2026-08-25T07:22:00.623504+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T07:22:00.623504+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8447; destination_apy_pct=4.1946; spread_pp=0.3499; moved_usd=5000.0; foregone_usd_per_year=17.5 |

### 2026-08-25T07:40:53.100765+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T07:40:53.100765+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8447; destination_apy_pct=4.1946; spread_pp=0.3499; moved_usd=5000.0; foregone_usd_per_year=17.5 |

### 2026-08-25T09:07:18.212532+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T09:07:18.212532+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8447; destination_apy_pct=4.1946; spread_pp=0.3499; moved_usd=5000.0; foregone_usd_per_year=17.5 |

### 2026-08-25T09:20:52.270764+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T09:20:52.270764+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8447; destination_apy_pct=4.1946; spread_pp=0.3499; moved_usd=5000.0; foregone_usd_per_year=17.5 |

### 2026-08-25T09:27:32.458034+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-25T09:27:32.458034+00:00 |
| proposed action | decrease=['spark_susds']; increase=['morpho_blue'] |
| source | spark_susds |
| destination | morpho_blue |
| amount | 10000.0 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_steakhouse: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (morpho_steakhouse@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=3.8447; destination_apy_pct=4.1946; spread_pp=0.3499; moved_usd=5000.0; foregone_usd_per_year=17.5 |

### 2026-08-26T06:00:15.303809+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-26T06:00:15.303809+00:00 |
| proposed action | decrease=['compound_v3', 'maple', 'morpho_steakhouse']; increase=['aave_v3'] |
| source | compound_v3, maple, morpho_steakhouse |
| destination | aave_v3 |
| amount | 40000.0 |
| rule that blocked | single-chain concentration limit |
| reason | pendle: Chain concentration on ethereum after trade 95.0% exceeds single-chain limit 90.0% |
| whether block was correct | confirmed (pendle@ethereum 95.0% vs 90.0% → confirmed) |
| economic consequence | source_apy_pct=4.6184; destination_apy_pct=3.3082; spread_pp=-1.3102; moved_usd=35000.0; foregone_usd_per_year=-458.56 |

### 2026-08-28T03:26:30.463183+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-28T03:26:30.463183+00:00 |
| proposed action | decrease=['aave_v3', 'maple', 'pendle']; increase=['compound_v3'] |
| source | aave_v3, maple, pendle |
| destination | compound_v3 |
| amount | 4210.53 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (compound_v3@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | НЕ НАБЛЮДАЕМО — живой ставки за 2026-08-28 нет у участников ['pendle'] — упущенная доходность НЕ НАБЛЮДАЕМА (пропуски серии не интерполируются) |

### 2026-08-28T04:54:35.798668+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-28T04:54:35.798668+00:00 |
| proposed action | decrease=['aave_v3', 'maple', 'pendle']; increase=['compound_v3'] |
| source | aave_v3, maple, pendle |
| destination | compound_v3 |
| amount | 4210.53 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (compound_v3@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | НЕ НАБЛЮДАЕМО — живой ставки за 2026-08-28 нет у участников ['pendle'] — упущенная доходность НЕ НАБЛЮДАЕМА (пропуски серии не интерполируются) |

### 2026-08-28T06:00:08.871131+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-28T06:00:08.871131+00:00 |
| proposed action | decrease=['aave_v3', 'maple', 'pendle']; increase=['compound_v3'] |
| source | aave_v3, maple, pendle |
| destination | compound_v3 |
| amount | 4210.53 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (compound_v3@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | НЕ НАБЛЮДАЕМО — живой ставки за 2026-08-28 нет у участников ['pendle'] — упущенная доходность НЕ НАБЛЮДАЕМА (пропуски серии не интерполируются) |

### 2026-08-29T04:38:24.937324+00:00

| поле | значение |
|---|---|
| timestamp | 2026-08-29T04:38:24.937324+00:00 |
| proposed action | decrease=['aave_v3', 'compound_v3', 'pendle']; increase=['maple'] |
| source | aave_v3, compound_v3, pendle |
| destination | maple |
| amount | 3947.37 |
| rule that blocked | single-chain concentration limit |
| reason | compound_v3: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (compound_v3@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | НЕ НАБЛЮДАЕМО — живой ставки за 2026-08-29 нет у участников ['pendle'] — упущенная доходность НЕ НАБЛЮДАЕМА (пропуски серии не интерполируются) |

### 2026-09-18T06:00:18.252564+00:00

| поле | значение |
|---|---|
| timestamp | 2026-09-18T06:00:18.252564+00:00 |
| proposed action | decrease=['compound_v3', 'fluid_fusdc', 'maple', 'morpho_blue_base']; increase=['aave_v3', 'morpho_blue'] |
| source | compound_v3, fluid_fusdc, maple, morpho_blue_base |
| destination | aave_v3, morpho_blue |
| amount | 47105.27 |
| rule that blocked | single-chain concentration limit |
| reason | morpho_blue: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (morpho_blue@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | source_apy_pct=4.4236; destination_apy_pct=3.8905; spread_pp=-0.5331; moved_usd=47105.27; foregone_usd_per_year=-251.1 |

### 2026-09-19T03:52:21.309208+00:00

| поле | значение |
|---|---|
| timestamp | 2026-09-19T03:52:21.309208+00:00 |
| proposed action | decrease=['compound_v3', 'fluid_fusdc', 'maple', 'morpho_blue_base']; increase=['aave_v3'] |
| source | compound_v3, fluid_fusdc, maple, morpho_blue_base |
| destination | aave_v3 |
| amount | 32894.74 |
| rule that blocked | single-chain concentration limit |
| reason | maple: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (maple@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | source_apy_pct=4.2885; destination_apy_pct=3.6158; spread_pp=-0.6727; moved_usd=32894.74; foregone_usd_per_year=-221.29 |

### 2026-09-19T03:57:55.344703+00:00

| поле | значение |
|---|---|
| timestamp | 2026-09-19T03:57:55.344703+00:00 |
| proposed action | decrease=['compound_v3', 'fluid_fusdc', 'maple', 'morpho_blue_base']; increase=['aave_v3'] |
| source | compound_v3, fluid_fusdc, maple, morpho_blue_base |
| destination | aave_v3 |
| amount | 32894.74 |
| rule that blocked | single-chain concentration limit |
| reason | maple: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (maple@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | source_apy_pct=4.2885; destination_apy_pct=3.6158; spread_pp=-0.6727; moved_usd=32894.74; foregone_usd_per_year=-221.29 |

### 2026-09-19T05:27:44.211949+00:00

| поле | значение |
|---|---|
| timestamp | 2026-09-19T05:27:44.211949+00:00 |
| proposed action | decrease=['compound_v3', 'fluid_fusdc', 'maple', 'morpho_blue_base']; increase=['aave_v3'] |
| source | compound_v3, fluid_fusdc, maple, morpho_blue_base |
| destination | aave_v3 |
| amount | 32894.74 |
| rule that blocked | single-chain concentration limit |
| reason | maple: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (maple@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | source_apy_pct=4.2885; destination_apy_pct=3.6158; spread_pp=-0.6727; moved_usd=32894.74; foregone_usd_per_year=-221.29 |

### 2026-09-19T05:56:57.719890+00:00

| поле | значение |
|---|---|
| timestamp | 2026-09-19T05:56:57.719890+00:00 |
| proposed action | decrease=['compound_v3', 'fluid_fusdc', 'maple', 'morpho_blue_base']; increase=['aave_v3'] |
| source | compound_v3, fluid_fusdc, maple, morpho_blue_base |
| destination | aave_v3 |
| amount | 32894.74 |
| rule that blocked | single-chain concentration limit |
| reason | maple: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (maple@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | source_apy_pct=4.2885; destination_apy_pct=3.6158; spread_pp=-0.6727; moved_usd=32894.74; foregone_usd_per_year=-221.29 |

### 2026-09-19T06:00:16.215074+00:00

| поле | значение |
|---|---|
| timestamp | 2026-09-19T06:00:16.215074+00:00 |
| proposed action | decrease=['compound_v3', 'fluid_fusdc', 'maple', 'morpho_blue_base']; increase=['aave_v3'] |
| source | compound_v3, fluid_fusdc, maple, morpho_blue_base |
| destination | aave_v3 |
| amount | 32894.74 |
| rule that blocked | single-chain concentration limit |
| reason | maple: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (maple@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | source_apy_pct=4.2885; destination_apy_pct=3.6158; spread_pp=-0.6727; moved_usd=32894.74; foregone_usd_per_year=-221.29 |

### 2026-09-20T06:00:15.156961+00:00

| поле | значение |
|---|---|
| timestamp | 2026-09-20T06:00:15.156961+00:00 |
| proposed action | decrease=['compound_v3', 'fluid_fusdc', 'maple', 'morpho_blue_base']; increase=['aave_v3'] |
| source | compound_v3, fluid_fusdc, maple, morpho_blue_base |
| destination | aave_v3 |
| amount | 32894.74 |
| rule that blocked | single-chain concentration limit |
| reason | maple: Chain concentration on ethereum after trade 90.0% exceeds single-chain limit 90.0% |
| whether block was correct | not_confirmed_by_record (maple@ethereum 90.0% vs 90.0% → not_confirmed_by_record) |
| economic consequence | source_apy_pct=4.3176; destination_apy_pct=12.9066; spread_pp=8.589; moved_usd=32894.74; foregone_usd_per_year=2825.34 |

