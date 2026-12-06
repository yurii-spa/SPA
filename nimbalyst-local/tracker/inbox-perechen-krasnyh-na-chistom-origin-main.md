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

## Замер цикла #1361 (2026-12-06, чистый `origin/main` `31bf55b8c`) — ВСЕ названные имена перемерены ПООДИНОЧКЕ, и две строки перечня ОКАЗАЛИСЬ ЗЕЛЁНЫМИ

Перемерено не «по своей поверхности», а **по именам, которые перечень уже
называет** — ровно то, чего он просил в п. 1, но для НАЗВАННОГО подмножества.
Дерево отдельное (`/private/tmp/spa_c1361clean`), байтов цикла в нём нет.

| имя | вердикт 06.12 | было |
|---|---|---|
| `test_unwired_guard_modules_ratchet::test_no_new_guard_module_is_left_unwired` | **1 failed** | красно |
| `test_unwired_scripts_ratchet::TestRatchet::test_no_NEW_unwired_script_appears` | **1 failed** (173 с) | красно |
| `test_subject_population_census::test_the_precise_road_is_a_subset_of_the_recall_road` | **1 failed** | красно |
| `test_green_by_construction_census::test_whole_contour_separates_the_three_outcomes` | **ЗЕЛЁН** | №4 перечня |
| `test_green_by_construction_census::test_a_test_that_VANISHES_under_force_…` | **ЗЕЛЁН** | №5 перечня |
| `test_edge_corpus_map_probe::test_the_live_tree_satisfies_the_criterion` | **1 failed** | красно (#1338) |
| `test_edge_boundary_dataflow_census::test_the_census_screens_the_population_100_published` | **1 failed** | красно (#1338) |
| `test_studio_os::test_search_finds_cross_object_history` | **ЗЕЛЁН** | починен #1360, ADR-1201 |

**«Зелёный» здесь — ЗАМЕР, а не исчезновение.** У №4 и №5 отдельным вопросом
спрошено, существуют ли имена вовсе: оба объявлены в файле (строки 245 и 264) и
**СОБИРАЮТСЯ** `pytest --collect-only`. Без этого вопроса «тест прошёл» было бы
неотличимо от «тест переименовали и он ИСЧЕЗ» — урок #465, и именно он делает
«34 passed» ответом, а не тишиной. Пункт 3 перечня («разобрать №4 и №5 — у них
карточки нет вовсе») закрыт этим замером: разбирать нечего, они зелены.

### ШЕСТОЕ имя, которого перечень не знал

`test_mention_wiring_census::TestTheLiveTree::test_a_fixed_member_leaves_the_declared_set`
— **1 failed на чистом `origin/main`**: `edition_remeasure.py` перестал быть
членом класса «проводка упоминанием сироты», а объявленное население ADR-1026
его всё ещё называет. Сторож требует УМЕНЬШИТЬ базу (она может только убывать),
то есть краснота верная и лекарство он называет сам.

Снято циклом #1361 вместе с `producer_input_awareness.py` (последнее ушло
ПРЕДМЕТОМ — ADR-1202, сирота `shared_read_door_leverage` получила живого
читателя, и цепочка разорвалась у корня). База сокращена **3 → 1**, причины двух
имён названы ПООДИНОЧКЕ, дописывания в базу не было ни одного.

### Итог для ведения перечня

Красных, НАЗВАННЫХ и ОСТАВШИХСЯ после #1361 — **четыре**:
`test_unwired_scripts_ratchet` · `test_subject_population_census` ·
`test_edge_corpus_map_probe` · `test_edge_boundary_dataflow_census`. Последние
два — предмет ЧУЖОГО цикла (корпус кромки не перевыведен), и лекарство оба
сторожа называют сами. **Число 4 — про НАЗВАННЫЕ имена, а не про набор:**
полного перемера набора не было и здесь, нулём остальное не считается (инв. #17).

## Замер цикла #1338 (2026-12-04, вершина `f626233c8`) — ТРИ имени, и ДВА из них родила САМА эта вершина

Прогнаны **71** сторож байтовой поверхности доставки #1338
(`scripts/derived_artifact_census.py --surface`, пересечение с каталогами моей доставки):
**3 failed · 4766 passed · 1 skipped**, сводка в логе ЕСТЬ (без строки `N passed` вердикт
был бы НЕ ИЗМЕРЕН). Все три перемерены в ОТДЕЛЬНОМ дереве на ЧИСТОМ `f626233c8`
(`c1338base`, без байтов #1338) и красны ТАМ ЖЕ — то есть ПРЕДСУЩЕСТВУЮЩЕ, а не от
доставки:

| имя | причина, как её называет сам сторож |
|---|---|
| `test_edge_corpus_map_probe.py::test_the_live_tree_satisfies_the_criterion` | «корпус кромки разошёлся с закреплённой картой»: ПРИБАВИЛИСЬ `edge_dcps_real_panel.py`, `edge_exogenous_lead_hedge.py`, `edge_pbtrw_prescreen.py`, `edge_track_validity_budgeted.py` |
| `test_edge_boundary_dataflow_census.py::test_the_census_screens_the_population_100_published` | «корпус кромки сдвинулся», те же имена в диффе |
| `test_studio_os.py::test_search_finds_cross_object_history` | `assert any(...)` — кросс-объектная история поиска не находится |

**Находка о ПРОИСХОЖДЕНИИ, а не только о цвете.** Первые два краснеют на модулях, которые
ввезла САМА вершина `f626233c8` («novel-edge: #179 TVB — УСЛОВНО-СТРУКТУРНЫЙ») — то есть
цикл кромки доставил модули и НЕ ПЕРЕВЫВЕЛ закреплённую карту корпуса, хотя оба сторожа
прямо говорят, чем это чинится: «перевыведение — прогоном `spd.section1_census` по корпусу
плюс запись в journal (инв. #16), а НЕ правка числа до зелёного». Правку делает НЕ эта
сессия: предмет чужой, а сторож называет своё лекарство сам.

**Чего замер НЕ говорит.** 71 сторож — это поверхность МОИХ байтов, не весь набор;
остальные **НЕ ИЗМЕРЕНЫ**, и нулём это не считается. Вердикт CI о вершине тоже НЕ ИЗМЕРЕН
(`workflow_dispatch` 403, `owner-decision-novomu-klyuchu-github-ne-hvataet-odnogo` —
дубля не заводить).
