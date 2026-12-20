---
trackerStatus:
  type: inbox
title: "Четыре красных теста шага 0a на чистом origin/main: фикстура «чистого отчёта» не несёт раздела памяти"
status: done
created: 2026-12-14
kind: task
priority: high
twin_key: "sha256:5a9627706e8d1c2170be3e50c10d129c82a69a48a55e2e262408bca44f1f342a"
acceptance_probe: step_0a_prompt_guards_are_green_on_base
status_trail:
  - "2026-12-15T01:33:07.260586+00:00 new -> in-progress · queue.set_status · cycle-2718"
  - "2026-12-15T02:26:28.172187+00:00 in-progress -> done · queue.set_status/closed_by:цикл #1450 (ADR-1278)/evidence:проба step_0a_prompt_guards_are_green_on_base: not_satisfied на чистой базе 3ef9deb5 (все четыре имени поимённо) → satisfied в дереве доставки; дифференциал семьи 4 failed/544 passed → 0 failed/559 pa · cycle-2718"
intake_kind: task
---

## Что случилось и почему это важно

Замер цикла #1449, дифференциально (чистое дерево `origin/main` 359a6dbd5, байты
подопытных файлов не тронуты ни одним битом): `test_step_0a_reaches_the_prompt.py` и
`test_undelivered_receipt_render.py` дают **4 failed / 36 passed** — и дают ровно то
же самое в дереве с правками ADR-1277. Падения **ПРЕДСУЩЕСТВУЮЩИЕ**, к роду находки
отношения не имеют и этим циклом НЕ чинились.

Имена:

* `TestTheVerdictIsTranslated::test_clean_report_leaves_the_prompt_alone`
* `TestTheVerdictIsTranslated::test_non_finding_sections_are_not_sold_as_findings`
* `TestTheVerdictReachesTheSession::test_a_clean_verdict_does_not_pollute_the_prompt`
* `TestReceiptHeaderIsPrintedOncePerTree::test_a_single_verdict_tree_costs_exactly_two_lines_not_one_per_path`

Причина у первых трёх ОДНА и её называет сам вердикт: отчёт-фикстура не несёт раздела
`memory_claims`, а `undelivered_prefix.memory_part` на отсутствующий раздел отвечает
«ШАГ 0a: вердикт о ПАМЯТИ НЕ ИЗМЕРЕН (раздела нет …)». Это fail-CLOSED и ВЕРНОЕ
поведение двери (ADR-1208): молчание читалось бы как «память не врёт». Красен не код,
красна **фикстура** — она описывает «чистый отчёт» версией шага 0a, у которой раздела
ещё не было. Четвёртое падение о другом: тест ждёт «две строки на дерево», а получает
465, потому что живой каталог памяти называет **679** модулей, которых на базе нет.

Красный тест на `main` обесценивает КАЖДЫЙ следующий дифференциальный замер: «было
красно и стало красно» перестаёт быть сигналом (тот же довод, что у восьми красных
храповиков в заказе G1233 п. 4).

## Что от тебя нужно

1. Решить по КАЖДОМУ из четырёх, кто неправ — фикстура или дверь. Молча ослаблять или
   скипать ЗАПРЕЩЕНО (инв. #16): если тест устарел по делу, это правка с обоснованием
   в теле изменения и записью в журнал.
2. У первых трёх — вероятнее всего дописать фикстуре раздел `memory_claims` со
   значением `{"outcome": "ok"}`, то есть сделать «чистый отчёт» ДЕЙСТВИТЕЛЬНО чистым.
   Это НЕ ослабление: сторож «отсутствующий раздел = НЕ ИЗМЕРЕНО» обязан остаться
   ОТДЕЛЬНЫМ тестом, и его надо проверить в обе стороны.
3. У четвёртого — замерить, что именно тест утверждает о ЦЕНЕ печати, и отвечает ли
   живой каталог памяти (679 имён) на тот же вопрос.

## Как понять, что готово

`SPA_ENV=ci PYTHONHASHSEED=0 python3 -m pytest spa_core/tests/test_step_0a_reaches_the_prompt.py spa_core/tests/test_undelivered_receipt_render.py -q -p no:randomly`
на чистом origin/main даёт 0 failed, и ни один тест не ушёл в `skipped`.

## Что будет после

Дифференциальный замер шага 0a снова станет сигналом: сегодня любая правка в этой
семье читается на фоне четырёх постоянных красных имён.

## Чего этот замер НЕ закрывает

Население класса «красный тест на чистом `main`» за пределами этих двух файлов НЕ
ИЗМЕРЕНО — нулём это не считается. Пробы у карточки НЕТ намеренно: её объявляет та
сессия, что возьмёт карточку в работу (`.claude/rules/acceptance.md` п. 1).
