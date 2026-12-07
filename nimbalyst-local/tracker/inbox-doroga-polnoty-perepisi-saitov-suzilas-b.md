---
trackerStatus:
  type: inbox
title: "Дорога полноты переписи сайтов сузилась: белый список расширений держал РЕКОЛЛ-дорогу"
status: done
created: 2026-12-06
twin_key: "sha256:3d3c288c19c4711bb8604fe6e937ab3e59f77607dcc12722603d25109a7d24be"
acceptance_probe: recall_road_is_not_gated_by_a_suffix_whitelist
status_trail:
  - "2026-12-06T19:59:18.287294+00:00 new -> in-progress · queue.set_status · cycle-13708"
  - "2026-12-06T20:09:44.788741+00:00 in-progress -> done · queue.set_status/closed_by:cycle-13708/evidence:проба recall_road_is_not_gated_by_a_suffix_whitelist даёт satisfied у ЖИВОГО читателя (spa_core.monitoring.card_acceptance, зов этого цикла); на чистом origin/main 3f5234694 тест test_the_precise_road · cycle-13708"
---

## Что случилось и почему это важно

Прибор `subject_population_census` мерит население сторожей ДВУМЯ дорогами: точной (A, по AST) и полнотной (B, по форме зова). Утверждение приёмки — A обязана быть ПОДМНОЖЕСТВОМ B. На чистом origin/main A нашла сайт, которого B не видит, и тест красный.

Причина: отбор файлов у дороги B стоит на БЕЛОМ СПИСКЕ расширений исходника (`_SOURCE_SUFFIXES`), а у дороги A суффиксов нет вовсе — она судит по пометке чтения. Файл читает `styles.css` и `app.js`; ни одного из этих расширений в списке нет. Это ТРЕТИЙ случай того же класса: тот же комментарий в коде записывает, как 15.09 (ADR-395) в список дописали `.astro` по той же причине.

Белый список у РЕКОЛЛ-дороги ошибается в сторону СУЖЕНИЯ — то есть в опасную: знаменатель молча занижается, и находит это только утверждение A ⊆ B, уже красным на main.

## Что от тебя нужно

Ничего — работа агентская, не owner-gated (прибор только читает, денежного пути не касается).

## Как понять, что готово

`spa_core/tests/test_subject_population_census.py::PopulationCompletenessIsASeparateAssertion::test_the_precise_road_is_a_subset_of_the_recall_road` зелёный на чистом origin/main, и `residue_unmeasured` остался 0.

## Что будет после

Отбор файлов дороги B спрашивает ТУ ЖЕ дверь, что дорога A, а объявленная граница («артефакт — данные, а вопрос о тексте кода») переезжает из молчаливого гейта в НАЗВАННУЮ причину остатка.
