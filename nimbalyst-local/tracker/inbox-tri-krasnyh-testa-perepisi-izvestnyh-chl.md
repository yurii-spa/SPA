---
trackerStatus:
  type: inbox
title: Три красных теста переписи известных членов на чистом main
status: done
source: nimbalyst
created: 2026-12-15
twin_key: "sha256:27fcf6dce5a3ae8432668c466baf8f1cf8b5a7ce59438f46831c3e4cd6017882"
acceptance_probe: known_member_list_completeness_is_asked
status_trail:
  - "2026-12-15T04:15:07.593718+00:00 new -> in-progress · queue.set_status · cycle-61412"
  - "2026-12-15T04:51:40.927219+00:00 in-progress -> done · queue.set_status/closed_by:cycle-61412 (#1451)/evidence:проба known_member_list_completeness_is_asked: not_satisfied ДО работы (11 имён) → satisfied ПОСЛЕ ('приговорены все 25 кандидатов реестра, членов 4, НЕ членов 21'); батарея test_known_member_list_cen · cycle-61412"
---

## Что случилось и почему это важно

На чистом `origin/main` три теста краснеют сами по себе, без всякой правки:
`spa_core/tests/test_known_member_list_census.py` — `test_the_live_declaration_is_complete_today`,
`test_the_card_probe_is_registered_and_satisfied`, `test_the_live_tree_has_every_candidate_sentenced`.
Красный тест на чистой базе обесценивает КАЖДЫЙ дифференциал: сессия, сверяя «до» и «после»,
видит красноту и не знает, своя она или чужая (тот же класс, что закрыл ADR-1278).

Причин ДВЕ, и обе — ровно та болезнь, которую этот прибор и стережёт: закрытый перечень отстал
от мира. (1) Объявление `KNOWN_MEMBERS_SOURCE` в `scripts/derived_artifact_census.py` не вынесло
приговора ОДИННАДЦАТИ кандидатам реестра решений (ADR-1130, 1200, 1239, 1243, 1244, 1245, 1246,
1250, 1256, 1263, 1266). (2) Приговор `ADJUDICATED` в `scripts/known_member_list_census.py` не
вынесен кандидату `scripts/edge_track_validity_budgeted.py::FIXTURE_BOOKS`, пришедшему на
поверхность.

## Что от тебя нужно

Ничего. Это задание агенту, не вопрос владельцу.

## Как понять, что готово

`known_member_list_completeness_is_asked` = `satisfied`, и файл
`spa_core/tests/test_known_member_list_census.py` зелен целиком на той же вершине.

## Что будет после

Дифференциал соседних прогонов снова отвечает о МОЕЙ доставке, а не о чужом долге.
