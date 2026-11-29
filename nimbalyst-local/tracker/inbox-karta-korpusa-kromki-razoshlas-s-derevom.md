---
trackerStatus:
  type: inbox
title: "Карта корпуса кромки разошлась с деревом: две пробы красны на чистом origin/main из-за edge_dcps_real_panel и edge_exogenous_lead_hedge"
status: new
source: nimbalyst
created: 2026-11-29
priority: high
twin_key: "sha256:b7b88ab7ce1239358784e3f04466883cd4cde6bfe6b47d32d2f9cb5248e0ab17"
intake_kind: task
---

## Что случилось и почему это важно

На чистом `origin/main` d1cf37749 красны ДВА теста, и ни один не про доставку цикла #1290 —
это измерено отдельным прогоном в чистом worktree `/private/tmp/spa_c1290clean` (2 failed в 10,27 с):

- `spa_core/tests/test_edge_boundary_dataflow_census.py::TestTheObserverIsNotPartOfItsOwnPopulation::test_the_census_screens_the_population_100_published`
- `spa_core/tests/test_edge_corpus_map_probe.py::TestTheProbeIsGreenOnTheWholeContour::test_the_live_tree_satisfies_the_criterion`

Причина, которую печатает сам тест: «корпус кромки разошёлся с закреплённой картой —
ПРИБАВИЛСЯ `edge_dcps_real_panel.py` → BOUNDARY USED, BUT NEVER AS A SLICE INDEX;
ПРИБАВИЛСЯ `edge_exogenous_lead_hedge.py` → BOUNDARY USED, BUT NEVER AS A SLICE INDEX».

## Что от тебя нужно

Тест сам называет единственный разрешённый путь: **перевыводить прогоном прибора и записью
в `docs/journal/` (инв. #16), а НЕ правкой числа в закреплённой карте.**

1. прогнать прибор переписи кромки и получить новую карту корпуса;
2. разобрать два пришедших модуля по роду (`BOUNDARY USED, BUT NEVER AS A SLICE INDEX` — это
   род, а не ошибка);
3. записать в журнал ЧТО и ПОЧЕМУ изменилось;
4. закрепить новую карту.

## Как понять, что готово

Оба названных теста зелены на `origin/main`, а в журнале есть запись о перевыводе карты с
названными двумя модулями.

## Что будет после

Прогон сторожей поверхности байтов перестанет нести два предсуществующих красных имени, и
дельта красного набора CI станет читаемой без оговорки «эти два — не мои».

**Чего делать НЕЛЬЗЯ:** править число в закреплённой карте, чтобы погасить падение, и
скипать тесты (инв. #16). Красный тест здесь — сигнал о дрейфе корпуса, а не помеха.
