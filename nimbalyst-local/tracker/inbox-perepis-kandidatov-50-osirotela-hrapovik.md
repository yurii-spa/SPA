---
trackerStatus:
  type: inbox
title: "Перепись кандидатов §50 осиротела: храповик числит её одной из шести"
status: done
created: 2026-12-07
acceptance_probe: s50_candidate_census_reaches_the_rollup
twin_key: "sha256:ea3ba79b877f4488c58115f8c7a74feb73a2f16a9f2916cde0b7dd7309101514"
status_trail:
  - "2026-12-07T10:12:58.048197+00:00 new -> in-progress · queue.set_status · cycle-66170"
  - "2026-12-07T10:37:13.168359+00:00 in-progress -> done · queue.set_status/closed_by:cycle-66170/evidence:проба s50_candidate_census_reaches_the_rollup даёт satisfied у ЖИВОГО читателя (spa_core.monitoring.card_acceptance, зов этого цикла, 0.16 с); на чистом origin/main (блоб сводки 57b14e8ce) not_satisfi · cycle-66170"
---

## Что случилось и почему это важно

Храповик `test_unwired_scripts_ratchet::test_no_NEW_unwired_script_appears` красен
на чистом `origin/main` и называет **ШЕСТЬ** приборов замера без вызывающего. Класс
однороден и это НЕ мёртвый код: цикл писал прибор, печатал его ответ в журнал цикла и
больше не звал — после чего ответ не читал НИКТО, и следующее изменение класса
становилось неотличимо от накопленного.

Взят **ОДИН** — `scripts/s50_measure_candidate_census.py` (ADR-1137, цикл #1284).
Прибор отвечает, у какого критерия §50 приказа владельца «мерки нет» ПРИ уже живой
пробе его предмета, то есть долг равен ОДНОЙ строке объявления, а не работе. Со дня
рождения 29.11 его не звал никто.

**Хозяин выбран по ПРЕДМЕТУ, а не по удобству:** вопрос прибора — о НАСЕЛЕНИИ §50, и
живой читатель этого населения в проекте один — `scripts/cio_dod_rollup.py`, сводка §50,
которую стоячий приказ владельца велит звать КАЖДЫМ циклом. Сам прибор на это и
указывает: его строка «НЕ ДОКЛАДЫВАЕТ … выполнен ли критерий (это
scripts/cio_dod_rollup.py)» называет будущего хозяина по имени.

## Что от тебя нужно

Ничего — работа агентская, не owner-gated: оба прибора только ЧИТАЮТ, денежного пути,
RiskPolicy, стоп-крана, живого трека и `landing/**` не касаются.

## Как понять, что готово

Проба `s50_candidate_census_reaches_the_rollup` даёт `satisfied` у ЖИВОГО читателя
(`spa_core.monitoring.card_acceptance`), а на чистом `origin/main` — `not_satisfied`;
детектор храповика перестаёт числить прибор сиротой (подопечных 6 → 5).

## Что будет после

Остальные ПЯТЬ сирот берутся ПО ОДНОМУ тем же порядком (заказ CIO G1165 п. 9):
`bounded_countdown_probe` · `declared_exclusion_remeasure_census` ·
`hook_arg_mutation_census` · `memory_named_module_census` ·
`rebuildable_declaration_census`. Храповик при этом остаётся красным, и это ВЕРНО —
дописывать имена в базу запрещено (инв. #16).
