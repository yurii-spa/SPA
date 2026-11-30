---
trackerStatus:
  type: inbox
title: "Перечень красных на чистом origin/main ведётся прозой заказа, а не замером: названо два, измерено не меньше пяти"
status: new
source: nimbalyst
created: 2026-11-30
priority: medium
twin_key: "sha256:aa19b1bb5ca7f72cd672c077d6691103c309c269737fcbf0f40dc9f9ceb1acef"
---

## Что измерено (цикл #1301, 30.11)

Заказ приказа CIO (G1115 п. 7) третий цикл несёт строку **«ДВА храповика красны на чистом
`origin/main`»** и в архиве называет их по именам — `test_unwired_guard_modules_ratchet` и
`test_unwired_scripts_ratchet`. Это число **ПРОЗА ЗАКАЗА, а не замер набора**, и сегодня
оно неверно.

Замер сделан дифференциально, в ОТДЕЛЬНОМ дереве на ЧИСТОМ `origin/main` `32f6d44c9`
(`/private/tmp/spa_c1301base`), то есть это состояние origin, а не чьей-то сборки.
Красных имён **НЕ МЕНЬШЕ ПЯТИ в ЧЕТЫРЁХ файлах**:

| # | имя | названо заказом? | карточка |
|---|---|---|---|
| 1 | `test_unwired_guard_modules_ratchet::test_no_new_guard_module_is_left_unwired` | да | — |
| 2 | `test_unwired_scripts_ratchet::TestRatchet::test_no_NEW_unwired_script_appears` | да | — |
| 3 | `test_subject_population_census::test_the_precise_road_is_a_subset_of_the_recall_road` | **нет** | есть, но НОСИТЕЛЬ СМЕНИЛСЯ |
| 4 | `test_green_by_construction_census::test_whole_contour_separates_the_three_outcomes` | **нет** | не найдена |
| 5 | `test_green_by_construction_census::test_a_test_that_VANISHES_under_force_is_named_so_and_not_counted_as_a_kill` | **нет** | не найдена |

### Носитель №3 СМЕНИЛСЯ, а карточка этого не знает

`inbox-dva-krasnyh-na-main-naselenie-perepisei-razoshlos.md` (цикл #595, 13.09) называет
восемь сайтов в `test_astro_attribute_interpolation.py:48…91`. Сегодня точная дорога видит
**один** сайт и **другой файл** — `spa_core/tests/test_mission_ui_design_v3.py:21`. Класс
жив, адрес переехал: карточка, читаемая по адресу из её текста, отправила бы чинить файл,
которого в предмете больше нет.

### Почему это «не просто известные красные»

Пока тест красный, он **не сторожит ничего**: следующее нарушение его класса неотличимо от
уже накопленного. Цена этого уже платилась — за строкой «известный красный `main`» три
месяца пряталась авария ADR-376.

## Чего этот замер НЕ говорит

**Число 5 — НИЖНЯЯ ГРАНИЦА, и это сказано вслух.** Прогнаны только те сторожа, которые
лежат на БАЙТОВОЙ поверхности доставки цикла #1301 (11 файлов из 379, названных
`scripts/derived_artifact_census.py --surface`); остальные **НЕ ИЗМЕРЕНЫ**, и нулём это не
считается (инв. #17). Вердикт CI о вершине тоже НЕ ИЗМЕРЕН — у ключа GitHub нет
`Actions: write` (`owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo`, дубля не
заводить).

Дописывать имена в базы этих храповиков **ЗАПРЕЩЕНО** (инв. #16) — чинить предмет.

## Что сделать

1. Перемерить набор красных на чистом `origin/main` ЦЕЛИКОМ, а не по своей поверхности, и
   опубликовать его ОДНИМ списком имён, который ведёт ЗАМЕР, а не проза заказа.
2. Поправить адрес носителя в карточке `inbox-dva-krasnyh-na-main-naselenie-perepisei-razoshlos`
   (это делает НЕ тот цикл, который её читает — `.claude/rules/acceptance.md` п. 2).
3. Разобрать №4 и №5 — у них карточки нет вовсе.
